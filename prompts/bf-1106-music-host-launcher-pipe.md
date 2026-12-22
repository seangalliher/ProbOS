# BF-1106 (#2231): the music host client states its bound for a worker that stops its output behind CPython's venv launcher, and the end-of-output test runs on a direct interpreter

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 (v3, the round 1 repair: findings 1 to 6 of `review-bf1106-r1`; v4, round 2 repair: finding 1 of `review-bf1106-r2`, the Q-4 sentence on the request write)
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python, no probe. **Owning issue:** #2231 (BF-1106). The authored part of each commit body ends with `Refs #2029.`, `Refs #2228.`, `Refs #2231.` (`#2231` last); only the repository's standing attribution trailer follows them.
**Base:** main `88e5c6dffb65eca886855e0afd0d0a390555ca2b`, read in `G:\tmp\main-read-88e5c6dff`. `src/probos/audio/expressive/host_client.py` and `tests/test_ad1378_s0_host_client.py` are byte-identical between that commit and this draft worktree's HEAD `862ea38d3` (`git diff --stat 862ea38d3 88e5c6dff -- <both>`: empty). Main has since moved to `cc8f277e0`, which touches no file of this item except the trackers (orchestrator's check); Q-K1 and Q-K2 insert on their anchors, which do not move.
**Number:** BF-1106, from #2231. No new AD.
**Decision:** (ii). Made here (section 2), under the consult `s6launcher` (2026-12-22, #2228 comment 7945664380), which placed the repair in the client or the test, not the gate venv recipe.
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR.
**Estimated size:** 1 docstring paragraph (product, no behaviour change), 1 operator-doc paragraph, 1 test constant, 1 test line changed, 1 test added (with its `process_timing` mark).
**Estimated tests:** 1 new, 1 changed, none removed: `tests/test_ad1378_s0_host_client.py` goes from 78 collected to 79.
**Text:** all new text is ASCII. No added prose line of the product, test, doc, tracker, commit or PR text holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches (eleven words in five groups, any case; read the list there).

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a probe is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

The client learns that a worker stopped its output only from end of file on the worker's stdout: `_Worker._read` (`host_client.py:321-332`) returns at `if not raw: return` (`:327-328`), then `_finish` (`:364-375`) reaps within `_REAP_S` (`:58`, 2 s) and kills (`_reap`, `:377-385`). On Windows CPython's venv launcher (the 262,144-byte `Scripts\python.exe` of a `python -m venv` or `uv sync` venv) keeps its own copy of the pipe's write end while the base interpreter runs (it duplicates the standard handles as inheritable and starts the interpreter with them: CPython `PC/launcher.c`, `run_child`), so a worker that closes fd 1 and keeps running gives no end of file until the process tree ends (issue #2231 table: 6.05 s, the child's whole life, against 0.05 s behind uv's 46,592-byte launcher and 0.02 s from the base interpreter).

The pin `tests/test_ad1378_s0_host_client.py::test_a_worker_that_closes_its_output_but_keeps_running_is_killed` (`:967-972`) runs the rogue plan `close_stdout` (`:172-174`: `os.close(1)`, `time.sleep(3600)`) under `sys.executable` (the harness default, `:303`) and waits `WAIT_S` = 30 s (`:50`) for `describe()`. `HELLO_TIMEOUT_S` is 90 s (`:45`), so behind CPython's launcher the test's own wait ends first: red at 33-34 s, deterministic, in the scratch venv of `bf-1037-s6`; the other 77 tests of the file pass there.

What is true for such a worker today, behind that launcher (read, `host_client.py`, base lines):

| Call | What stops it | Where |
|---|---|---|
| `describe`, `play`, `probe` before the hello | `_ready` waits `HELLO_TIMEOUT_S` on the start (the hello is written inside the start job, so its write is inside that wait), then `_abandon` kills | `:681-688`, `:742`, `:853-861` |
| `exchange` | `HELLO_TIMEOUT_S` on the start, on the write and on the reply; each kills | `:577-593` (write `:587`) |
| `probe` after the hello | `HELLO_TIMEOUT_S` from the moment its request line is written, then kill | `:662-667` |
| `play` after the hello | its deadline `phrase.total_s + RENDER_MARGIN_S` from the moment its line is written, then `_interrupt`: `stop` (written untimed), `STOP_GRACE_S`, kill | `:635`, `:641-642`, `:897-917` (stop write `:910`) |
| `health` | answers `False` after `HEALTH_TIMEOUT_S` from the moment its line is written; kills nothing | `:545-564` (write `:557`, `:561-563`) |
| `describe` after the hello | answers the cached hello until some call kills the worker | `:502-509`, `:705-706` |

The deadlines in that table are limits on the wait for a reply. The write of a request line goes through `_written` (`:874-879`, `asyncio.shield(write)`, no timeout); only `exchange` times its write. A worker that also stops reading its input can therefore hold a probe, a play or `health` before its deadline starts, and a play's `stop` before its grace starts. That untimed write predates this item (the `_interrupt` note on #1989 comment 7948987155) and is carried by one follow-up (section 11).

That is exactly the bound the client already gives a worker that hangs with its output held (the `silent` plan, pinned by `test_hello_timeout_kills_the_worker_and_the_next_call_respawns`, `:941-964`, in every venv). Each kill reaches the process the client started, which behind CPython's launcher is the launcher. The launcher runs the interpreter in a job object it creates with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (CPython 3.12 `PC/launcher.c`, `run_child`), and the job's only handle is the launcher's, so the launcher's end ends the interpreter too. That is read from CPython's source; probe P4 (section 5, window E) observes it on `SCRATCH`; no test of this file can pin it (D7).

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | (i) or (ii) | **(ii).** No change inside the client can see a grandchild close its handle while the launcher holds a duplicate of the same pipe: Windows reports end of file only when every write handle is gone (CPython #82388). Every design that would give (i) changes what the client runs or how it talks to the worker (rejected below). The bound for such a worker is already the one for a hung worker (section 1 table): every wait for a reply ends at its deadline, and each deadline's kill of CPython's launcher ends its job, the interpreter with it (section 1; P4). The request write before that wait has no deadline outside `exchange`; that limit is written down here and carried by the follow-up, not repaired. The supported install makes the worker's venv with `uv venv` (`scripts/musichost-fetch.ps1:66`), whose launcher showed end of file in 0.05 s. So the end-of-output path is a fast path, and the stated guarantee for a worker behind CPython's launcher is the waiting call's reply deadline. |
| D2 | The pin | `test_a_worker_that_closes_its_output_but_keeps_running_is_killed` runs on `DIRECT_PYTHON = getattr(sys, "_base_executable", sys.executable)`, the form three sibling AD-1378 test files already use (`test_ad1378_s1_listener.py:41`, `test_ad1378_s2_wire_hearing.py:51`, `test_ad1378_s1_hearing_tool.py:85`). It then pins the reader's end-of-output path in every venv, CPython-launcher ones included, and goes red under a reader that ignores the end (mutant M1). Consequence accepted: this node no longer runs `sys.executable`; the rogue is stdlib-only (`:67`), so the base interpreter runs it. |
| D3 | The written bound | A new test, `test_a_worker_that_closes_its_output_is_stopped_by_the_hello_deadline_at_the_latest`, runs the same plan on `sys.executable` with `HELLO_TIMEOUT_S` patched to 6 s (the silent test's value, `:945`): `host_unavailable`, the process the client started ends, and the client's shutdown call returns within `WAIT_S` (timed on the test's own thread, D6). It accepts either path (the reader's or the deadline's), so it is green in every venv; behind CPython's launcher it is the only test that runs this plan through the launcher, and it pins that the hello deadline ends the call and kills the process the client started (mutants M2, M3) and that the reader then lets go of the pipe (M1). It does not pin that the interpreter behind the launcher ends (D7). It carries `@pytest.mark.process_timing` with a literal reason naming its bounds (BF-1030, `docs/development/engineering-principles.md:56`): a real child must start and be stopped inside the 6 s deadline, inside the 30 s waits. Hence 78 to 79. The file's 78 existing tests carry no such mark; that is outside this item. |
| D4 | Where the limit is written | The module docstring of `host_client.py` (the client's contract text) and one paragraph in `docs/architecture/expressive-output.md` after the `python_path` default (`:67`), for the operator who configures the interpreter. Both say the deadlines limit the wait for a reply, not the request write, and that `exchange` alone times its write. No code line of the client changes. |
| D5 | `_REAP_S` in the new test | Left at its 2 s default: on a direct interpreter the reader path ends in about 2.7 s, inside the 6 s deadline; on a loaded host either path passes. |
| D6 | How the shutdown check is bounded (finding 1) | **Inline and timed:** `client.close()` on the test's own thread, `time.monotonic()` around it, `assert took < WAIT_S`. A reader that returns late (M1: 60 s) fails the assertion with the measured time; a reader that never returns meets the per-test timeout (180 s, `pyproject.toml:203`), which on Windows is pytest-timeout's thread method: a stack dump of every thread, then `os._exit(1)` (`pytest_timeout.py:6-7`, `:505-542`, the standing venv's copy), so neither the interpreter's exit-time join of the executor threads nor the fixture's second `close` (which returns through `_closed`) can hang the run. Inline `close()` in an async test is the file's existing form (`:1036-1037` base, two inline calls). On POSIX the timeout's signal method fails the test instead, and a reader that never returns can still hold the exit there, as for every inline `close()` in this file; no launcher exists there. Rejected: the daemon closer (it bounds the assertion, not the exit: the reviewer's finding); dropping the check (M1 is then detected by NODE only, and NEW no longer shows that the pipe is let go behind the launcher). |
| D7 | The whole-tree fact (finding 2) | **Carried outside the repository by probe P4, and stated in the texts only as an observation about CPython's launcher.** `host.procs[0]` is the launcher on `SCRATCH` (`Host.spy`, `:277-289`), the rogue logs no pid and has already shut fd 1, so neither the end of output nor `procs[0].wait` tells the worker's end from its survival. The texts now claim of the test only what it pins (the process the client started ends; the shutdown call returns); the docstring states the job-object fact with its source (`PC/launcher.c`, `run_child`), and P4 observes it. Rejected: a process-tree snapshot in the test (psutil is not a dependency: `pyproject.toml` names it nowhere; adding one is outside this item); a pid in the rogue's log (lifts the "May not" on the rogue for a fact CPython's own source settles). |

Heavier designs rejected (each one line):
- **Run the base interpreter with `__PYVENV_LAUNCHER__` set** (the bpo-38905 workaround): a private CPython variable, and it changes what the client starts under every operator interpreter (uv's launcher, conda, pyenv-win shims), which the constraints forbid.
- **A health watchdog that kills a worker silent past `HEALTH_TIMEOUT_S`:** a new background task and a new kill under every interpreter; it detects silence, which the deadlines already bound, not the closed output.
- **A reply channel the worker creates (socket or named pipe):** a transport change across `scripts/musichost_worker.py`, the double and the client, for a fault no real worker has shown.
- **`PROC_THREAD_ATTRIBUTE_HANDLE_LIST` or `close_fds`:** the launcher must inherit stdout to hand it on, and it keeps its own copy; limiting inheritance cannot remove that copy.
- **Swap the gate venv's launcher:** rejected by `s6launcher` (it hides the fault from every fresh venv).
- **Skip the node where `sys.executable` is such a launcher:** leaves the reader's path unpinned in those venvs; `DIRECT_PYTHON` runs it everywhere.
- **Time `_written` inside this item:** an executable change to four call paths and a new kill; it belongs to the follow-up (section 11), which owns its own tests.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token.

**Interpreters and environment (every row below).** Commands run from the build worktree root (the scratch worktree root for mutants). The standing venv's editable install points at `D:\ProbOS\src` (`d:\ProbOS\.venv\Lib\site-packages\__editable__.probos-0.1.0.pth:1`), so every pytest run here first sets the tree's own `src` on `PYTHONPATH`: `$env:PYTHONPATH = (Resolve-Path .\src).Path` (as the gate does, `scripts/run_test_gate.py:942`, `:951-952`). Names:
- `STANDING` = `d:/ProbOS/.venv/Scripts/python.exe` (uv's launcher; the control)
- `SCRATCH` = `G:\probos-scratch\bf-1106\venv\Scripts\python.exe` (the Captain's lock-synced `uv sync --locked` venv; CPython's launcher; never the standing venv)
- `UVDEMO` = `G:\tmp\run-bf1037s6-probes\launcher-demo\Scripts\python.exe`, `CPDEMO` = `G:\tmp\run-bf1037s6-probes\sync-demo\venv\Scripts\python.exe`, `BASE` = `C:\Users\seang\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\python.exe`

0. **C0, the contract.** Subject: `Build prompt for the music host client's bound behind the venv launcher (#2231)`. Path: `prompts/bf-1106-music-host-launcher-pipe.md`.
1. **Window A (at C0, about 3 minutes; quiet host, one process at a time):** probes P1 to P3 (section 5), then rows W1 and W2 (section 5). Unchanged from v2; round 1's results stand under the campaign rule (section 5).
2. **C1, the change.** Apply Q-1 to Q-4. Run F1 (section 7), then **Window B** (rows W3 to W6, about 4 minutes). Subject: `The music host client states its bound for a worker that stops its output behind the venv launcher; its end-of-output test runs on the base interpreter (#2231)`. Body: the cause (CPython's venv launcher holds the worker's stdout pipe, so the end of file comes only with the tree's end); decision (ii); the deadlines are reply-wait limits once the request line is written; the changed node and the new node (marked `process_timing`); no client code line changes. Paths: `src/probos/audio/expressive/host_client.py`, `tests/test_ad1378_s0_host_client.py`, `docs/architecture/expressive-output.md`.
3. **Windows C and D (mutants, section 6; about 5 minutes each),** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1106\mut`, removed afterwards; the build worktree's `git status --porcelain` is then empty.
4. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: the music host client's bound behind the venv launcher (#2231)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
5. **Window E (probe P4, section 5; about 1 minute; quiet host):** any time after C0 and before the PR; it reads no repository file. Its result goes in the PR body (section 10).
6. **Diff Reviewer round 3 (a delta of the delta, section 8)** over the delta from the round-2 candidate (staged tree `88d6b0ae495468d24cc48ee06367f7eecd6cf5ff`): the Q-4 paragraph and the C1 message. Then the gate (section 7), then the PR (section 10).

**May not:** change any code line of `host_client.py` (Q-1 is docstring only); edit any other test of `tests/test_ad1378_s0_host_client.py`, the harness (`Host`, `:259-345`) or the rogue (`:66-190`); touch `tests/test_run_test_gate.py`, `docs/development/gate-flake-record.json` (BF-1105's files) or `src/probos/cognitive/swe_harness/` (AD-1332 S2); touch the standing venv or `uv.lock`; add a dependency.

**Hard stops (to the Architect):**
- A Q block's SEARCH does not match exactly once; Q-K1's or Q-K2's anchor does not match exactly once after normalising line endings.
- P1: in `SCRATCH` or `CPDEMO`, `base` equals `executable`, or is not `BASE` (D2 rests on it).
- P3: `SCRATCH`'s probe sees the end in under 1 s (it is then not CPython's launcher, and W1/W3 prove nothing), or its `python.exe` is not 262,144 bytes.
- P4 on `SCRATCH`: not exactly one child, the child's path is not `BASE`, or the child is alive 10 s after the launcher's kill (the docstring's job-object sentence is then false, and an orphaned worker is a defect of its own).
- A W row or a mutant cell whose result differs from sections 5 and 6.
- A focused test red outside the two nodes, or the file not at 79 collected after C1.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope: a test repair, one new test and written text; no control, gate, authority or approval rule changes; no behaviour of the client changes under any interpreter. The written bound describes what the code already does, its untimed write included; it weakens no security, governance or audit control.
- **Licence posture.** No new dependency, no change to `pyproject.toml` or `uv.lock`. The music host's GPL boundary (`tools/musichost/venv` holds pedalboard; `scripts/musichost-fetch.ps1:4`, `:79`) is unchanged: the client still starts the operator's interpreter and imports nothing from it; `DIRECT_PYTHON` runs only the stdlib rogue; P4's child is a stdlib one-liner. Nothing crosses the OSS/commercial boundary.

## 5. Checks: probes and the red-before/green-after rows

**Probe files** (new, outside the repository, never committed). `G:\probos-scratch\bf-1106\probes\which.py`:

```python
import sys

print("executable", sys.executable)
print("base", getattr(sys, "_base_executable", None))
try:
    import probos.audio.expressive.host_client as module
except ImportError as exc:
    print("host_client not importable:", type(exc).__name__)
else:
    print("host_client", module.__file__)
```

`G:\probos-scratch\bf-1106\probes\tree.py` (P4: does the interpreter behind a venv launcher end when the launcher is killed?):

```python
import ctypes
import subprocess
import sys
import threading
import time
from ctypes import wintypes

CHILD = "import os, time\nos.close(1)\ntime.sleep(3600)\n"  # the two steps of the rogue's close_stdout plan
SYNCHRONIZE = 0x00100000
PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WAIT_OBJECT_0 = 0
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel32.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)


def children(pid: int) -> list[list[str]]:
    query = (
        f"Get-CimInstance Win32_Process -Filter 'ParentProcessId={pid}' | "
        "ForEach-Object { \"$($_.ProcessId)|$($_.ExecutablePath)\" }"
    )
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", query], capture_output=True, text=True, timeout=60,
    ).stdout
    return [line.strip().split("|", 1) for line in out.splitlines() if "|" in line]


def one(python: str) -> bool:
    proc = subprocess.Popen(
        [python, "-I", "-c", CHILD], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    eof = threading.Event()

    def drain() -> None:
        proc.stdout.read()
        eof.set()

    threading.Thread(target=drain, daemon=True).start()
    found: list[list[str]] = []
    until = time.monotonic() + 15.0
    while not found and time.monotonic() < until:
        found = children(proc.pid)
        if not found:
            time.sleep(0.5)
    print(python)
    print("  launcher pid", proc.pid, "children", found)
    if len(found) != 1:
        proc.kill()
        print("  RESULT unexpected child count")
        return False
    child = int(found[0][0])
    handle = kernel32.OpenProcess(SYNCHRONIZE | PROCESS_TERMINATE | PROCESS_QUERY_LIMITED_INFORMATION, False, child)
    if not handle:
        proc.kill()
        print("  RESULT OpenProcess failed, error", ctypes.get_last_error())
        return False
    time.sleep(2.0)
    print("  eof before the kill", eof.is_set())
    print("  child alive before the kill", kernel32.WaitForSingleObject(handle, 0) != WAIT_OBJECT_0)
    started = time.monotonic()
    proc.kill()
    proc.wait(timeout=10)
    ended = kernel32.WaitForSingleObject(handle, 10000) == WAIT_OBJECT_0
    print(f"  child ended {ended} after {time.monotonic() - started:.2f} s")
    eof.wait(10.0)
    print("  eof after the kill", eof.is_set())
    if not ended:
        kernel32.TerminateProcess(handle, 1)  # leave no orphan behind the probe
    kernel32.CloseHandle(handle)
    print("  RESULT", "ended" if ended else "SURVIVED")
    return ended


if __name__ == "__main__":
    results = [one(python) for python in sys.argv[1:]]
    sys.exit(0 if all(results) else 1)
```

| Probe | Command | Expected |
|---|---|---|
| P1 | `<I> G:\probos-scratch\bf-1106\probes\which.py` for each I in `UVDEMO`, `CPDEMO`, `BASE` (no `PYTHONPATH`), then `STANDING` and `SCRATCH` (with `PYTHONPATH` set) | `UVDEMO`, `CPDEMO`, `STANDING`, `SCRATCH`: `executable` is the venv's own `Scripts\python.exe`, `base` is `BASE`. `BASE`: both are `BASE`. `host_client` not importable in the three demo interpreters; in `STANDING` and `SCRATCH` it is the build worktree's `src\probos\audio\expressive\host_client.py`. |
| P2 | `BASE -I G:\tmp\run-bf1037s6-probes\eof_probe2.py UVDEMO CPDEMO BASE` | `UVDEMO` and `BASE` under 1 s; `CPDEMO` about 6 s (the issue's table). |
| P3 | `BASE -I G:\tmp\run-bf1037s6-probes\eof_probe2.py SCRATCH STANDING`, and `(Get-Item G:\probos-scratch\bf-1106\venv\Scripts\python.exe).Length` | `SCRATCH` about 6 s; `STANDING` under 1 s; length 262144. |
| P4 (window E) | `BASE -I G:\probos-scratch\bf-1106\probes\tree.py SCRATCH STANDING` | exit 0. **P4a, `SCRATCH`:** one child, its path `BASE` (any case); `eof before the kill False`; `child alive before the kill True`; `child ended True` under 2 s; `eof after the kill True`; `RESULT ended`. **P4b, `STANDING`** (the control, uv's launcher): one child, its path `BASE`; `eof before the kill True`; `child alive before the kill True`; `child ended True`; `eof after the kill True`; `RESULT ended`. A P4b difference other than `RESULT` is reported in the PR body, not a hard stop. |

`NODE` = `tests/test_ad1378_s0_host_client.py::test_a_worker_that_closes_its_output_but_keeps_running_is_killed`; `NEW` = `tests/test_ad1378_s0_host_client.py::test_a_worker_that_closes_its_output_is_stopped_by_the_hello_deadline_at_the_latest`; `FILE` = `tests/test_ad1378_s0_host_client.py`. Every run: `-q -n 0`.

| Row | Tree | Command | Expected |
|---|---|---|---|
| W1 | C0 | `SCRATCH -m pytest "NODE" -q -n 0` | **red**: 1 failed, `TimeoutError` from the test's `asyncio.wait_for`, about 33-34 s (the `bf-1037-s6` failure) |
| W2 | C0 | `STANDING -m pytest "NODE" -q -n 0` | green: 1 passed, under 5 s |
| W3 | C1 | `SCRATCH -m pytest "NODE" "NEW" -q -n 0 --durations=2 --durations-min=0` | **green**: 2 passed; `NODE` call under 5 s; `NEW` call about 6-9 s (the deadline path, behind the launcher) |
| W4 | C1 | `STANDING -m pytest "NODE" "NEW" -q -n 0 --durations=2 --durations-min=0` | green: 2 passed; `NEW` call about 2-4 s (the reader path) |
| W5 | C1 | `SCRATCH -m pytest FILE -q -n 0` | 79 passed |
| W6 | C1 | `STANDING -m pytest FILE -q -n 0` | 79 passed |
| W7 | C1 | `STANDING -m pytest "NEW" -q -n 0 -m process_timing` | 1 passed (the mark is read: the node is selected by it) |

**Campaign of record:** record the C1 tree id, the sha256 of `src/probos/audio/expressive/host_client.py` and `tests/test_ad1378_s0_host_client.py`, and the results of sections 5 and 6. A later Builder whose two files match does not repeat them; if `host_client.py` differs, rerun M1 to M3; if only the test file differs, rerun W3 to W7 and M1. v3 changes both files against round 1 (docstring text; the new test's mark, docstring and shutdown check, the Q-2 comment), so window B (W3 to W7, F1) and windows C and D rerun; window A (P1 to P3, W1, W2) reads neither changed text and stands; window E is new. v4 changes neither file against the round-2 candidate (only the Q-4 docs paragraph and the C1 message change), so nothing of windows B (W3 to W7), C, D or E repeats: each runs once, on the round-2 candidate (windows C and D may still be pending there), and counts for v4. Only F1 reruns (it holds `test_ad1378_s0_smoke.py:571-579`, which reads `expressive-output.md`); no tracker entry changes, so no ledger check repeats.

## 6. Mutation table (scratch worktree of C1 at `G:\probos-scratch\bf-1106\mut`; each mutant alone, then reverted)

Each mutant is a literal replacement in the scratch `src/probos/audio/expressive/host_client.py` that must match exactly once (the script asserts the count before writing); run P1's `which.py` with the scratch `PYTHONPATH` first: `host_client` must resolve under `G:\probos-scratch\bf-1106\mut\src`. The mutants' SEARCH texts are code lines, which Q-1 does not touch.

- **M1, the reader ignores the end for 60 s** (`:327-328`): `            if not raw:\n                return\n` becomes `            if not raw:\n                time.sleep(60.0)\n                return\n`.
- **M2, the hello deadline kills nothing** (`:861`): `            worker.kill("killed", "no hello within the limit")` becomes `            pass  # mutant M2`.
- **M3, `_ready` ignores `HELLO_TIMEOUT_S`** (`:685`): `timeout=HELLO_TIMEOUT_S)` in `        done, _ = await asyncio.wait({waiter}, timeout=HELLO_TIMEOUT_S)` becomes `timeout=90.0)`.

`SILENT` = `tests/test_ad1378_s0_host_client.py::test_hello_timeout_kills_the_worker_and_the_next_call_respawns`. Command per mutant and venv: `<V> -m pytest "NODE" "NEW" [ "SILENT" ] -q -n 0` (M1 without `SILENT`: its 60 s reader holds an executor thread and adds a minute for nothing measured). Window C uses `SCRATCH`, window D `STANDING`.

| Mutant | SCRATCH: NODE / NEW / SILENT | STANDING: NODE / NEW / SILENT | Detected |
|---|---|---|---|
| none (C1) | green / green / green | green / green / green | reference |
| M1 | **red** (wait_for at 30 s) / **red** (`the shutdown call took` about 60 s; test about 66 s) / not run | **red** (wait_for at 30 s) / **red** (`the shutdown call took` about 54 s; test about 61 s) / not run | yes, by NODE in every venv (the pin D2 asks for), and by NEW's timed shutdown check |
| M2 | green / **red** (`procs[0].wait` `TimeoutExpired`, about 36 s) / **red** | green / green / **red** | yes: by NEW behind the launcher, by SILENT everywhere |
| M3 | green / **red** (wait_for at 30 s) / **red** | green / green / **red** | yes: by NEW behind the launcher, by SILENT everywhere |

All 3 detected. Changed from v2: only the M1 / NEW cells (the closer thread's `did not return` at about 36 s becomes the inline check's `took` at about 54-60 s, in both venvs). **Expected survivors, not hard stops:** NEW under M2 and M3 in `STANDING` (its reader path ends the call before the deadline; that is D3's design, and SILENT holds the deadline there), and NODE under M2 and M3 (it never reaches the deadline). No cell meets the 180 s per-test timeout. Durations: M1 about 130 s (NODE about 61 s with its teardown, NEW about 61-66 s), M2 about 75 s, M3 about 65 s per venv; each window about 5 minutes. The node timeout is 180 s (`pyproject.toml:203`).

## 7. Focused commands, gate

From the build worktree root, `STANDING`, `PYTHONPATH` set as in section 3:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1378_s0_host_client.py "tests/test_ad1378_s0_smoke.py::test_every_place_that_shows_an_intent_command_shows_the_backslash_escaped_form" tests/test_bf892_spawn_env_guard.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_file_write_census.py tests/test_bf1030_process_timing_marker.py -q -n 0` (the file; the one test that reads `expressive-output.md`, `test_ad1378_s0_smoke.py:571-579`; the three censuses that name `host_client.py`; the marker guard, which reads every mark's reason, `test_bf1030_process_timing_marker.py:100-112`). Expected 192 passed (round 1's 181 plus the guard's 11: three tests, seven planted cases, one scan test). Also `--collect-only -q tests/test_ad1378_s0_host_client.py`: 79.
- **F2 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

**Gate (main session):** one full canonical broad gate on the standing venv, `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1106 --receipt logs/gates/bf-1106.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Broad-gate currency** applies (`.github/agents/orchestrator.agent.md:176`); **Selected gate status** reads "not in effect" (`:181`). W5 is the CPython-launcher evidence; the gate itself does not need the scratch venv. The new mark moves NEW into the nightly's serial pass (`scripts/run_test_gate.py:1425`); a per-change gate without `--serial-process-timing` runs it in its parallel run.

## 8. Review brief (GPT Diff Reviewer, round 3: a delta of the delta)

Round 3 reviews the delta from the round-2 candidate (staged tree `88d6b0ae495468d24cc48ee06367f7eecd6cf5ff`): the last sentence of the Q-4 paragraph in `docs/architecture/expressive-output.md` and the prepared C1 commit message, plus the contract's own text (C0). `host_client.py`, the test file and the trackers do not change. Neither artifact is a shared contract (the smoke test reads the docs page only for `--intent` text), so the delta rule applies.

"Item #2231, round 3 (a delta of the delta). Round 2 confirmed round 1's findings 1, 2, 4, 5 and 6 and found two text defects; confirm each is gone and nothing new came with the repair. (1) docs/architecture/expressive-output.md, the paragraph after the python_path defaults, its last sentence: it calls the deadlines reply-wait limits, names exchange as the one call that also times its request write (host_client.py, exchange, the write's .result(timeout=HELLO_TIMEOUT_S)), and names the calls whose write goes through _written without a timeout (health, a play, a probe and the stop that follows a play: _written's four callers in health, _play, _probe and _interrupt), with nothing claimed that the code does not do; the hello row needs no qualification (the hello is written inside _ready's wait). Check that the paragraph agrees in substance with the module docstring's last paragraph, which round 2 accepted. (2) The prepared C1 commit message: its body says the deadlines are reply-wait limits once the request line is written, with exchange also timing its write, and makes no whole-call guarantee; it still ends with Refs #2029., Refs #2228., Refs #2231., then only the attribution trailer. Not checked in round 2, check now: that the changed sentence renders as intended (balanced backticks, one paragraph, no list or heading syntax), and that the contract's D4 sentence and section 5's campaign note describe v4 as it is. Unchanged and out of scope: every line of host_client.py and of tests/test_ad1378_s0_host_client.py (byte for byte the round-2 candidate's), the rest of the docs page, the trackers. All added text ASCII; no added prose line holds the three banned stems; commit text holds none of gen_ad_ledger.py's status words. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

Consumers for round 3: the docs site (`mkdocs.yml:80`) and `test_ad1378_s0_smoke.py:571-579` (F1). The list below is round 2's, kept for the gate.

Round 2's brief, kept for the record (staged tree `fc92af5b4a8864f5c7fd80f413a8b9a6efc84ad2` as base):

"Item #2231, round 2 (delta). Round 1 found six defects; confirm each is gone and nothing new came with the repair. (1) The new test's shutdown check: client.close() now runs on the test's own thread, timed, assert took < WAIT_S; confirm a reader that returns late fails the assertion, a reader that never returns meets pytest-timeout's thread method on Windows (stack dump, os._exit) rather than an exit-time join, and no daemon thread or second close is relied on. (2) The whole-tree claim: confirm D3, the new test's docstring and the Q-1 paragraph claim of the test only that the process the client started ends and the shutdown call returns; the job-object sentence in the docstring matches CPython 3.12 PC/launcher.c run_child (CreateJobObject, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE) and probe P4's output in the PR body. (3) The deadlines: confirm the docstring paragraph, the docs paragraph and section 1's table call them reply-wait limits counted from the written request line, name exchange as the one call that times its write, and make no whole-call guarantee; check against health, _play, _probe, _interrupt and _written. (4) The new test carries @pytest.mark.process_timing with a literal, non-empty reason naming its bounds (tests/test_bf1030_process_timing_marker.py accepts it); no other test gained or lost a mark. (5) Each commit body ends with Refs #2029., Refs #2228., Refs #2231. (6) The DIRECT_PYTHON comment says the base interpreter makes the test independent of the launcher and claims no exclusivity. Not checked in round 1, check now: that the hello write sits inside _ready's wait (it is written in the _start job) so the hello row needs no qualification; that the 'Time _written' rejection and the follow-up text in section 11 describe the code as it is. Unchanged and out of scope: every executable line of host_client.py, Host, the rogue, every other test. Delta files and ranges: host_client.py module docstring (the paragraph after the protocol-violation paragraph); tests/test_ad1378_s0_host_client.py, the DIRECT_PYTHON comment after THREAD_PREFIX and the new test after the end-of-output node; docs/architecture/expressive-output.md, the paragraph after the python_path defaults; PROGRESS.md and DECISIONS.md top entries. All added text ASCII; no added prose line holds the three banned stems; tracker and commit text hold none of gen_ad_ledger.py's status words; tracker headings start with #2231. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:**
- **pytest and the gate** (79 nodes in the file; `--dist=loadfile`, `pyproject.toml:209`, keeps the file on one worker; the serial pass reads the new mark).
- **The marker guard** (`tests/test_bf1030_process_timing_marker.py:100-112`: every reason literal and non-empty; `PLACED <= found`, a subset, so an added mark is accepted).
- **The censuses that name `host_client.py`** (`tests/fixtures/ad1346_effect_census.py:133`, `tests/fixtures/ad1346_file_write_census.py:207`, `tests/test_bf892_spawn_env_guard.py:87`): keyed by qualname; a docstring adds no call (F1 runs them).
- **The docs site** (`mkdocs.yml:80` lists `architecture/expressive-output.md`) and `test_ad1378_s0_smoke.py:571-579`.
- **The ledger** (`scripts/gen_ad_ledger.py:213-217`).

## 9. Implementation

### Q-1: `src/probos/audio/expressive/host_client.py` (base `:13-16`, the end of the module docstring; commit C1)

SEARCH:
```python
Nothing the worker sends is trusted. A line that is not one JSON object naming a request in flight, or a reply that fails
``decode_reply``, is a protocol violation: it is logged (a short ``repr`` of the line at most), the worker is killed, and the
call answers ``host_failed`` (``host_unavailable`` during the hello).
"""
```
REPLACE:
```python
Nothing the worker sends is trusted. A line that is not one JSON object naming a request in flight, or a reply that fails
``decode_reply``, is a protocol violation: it is logged (a short ``repr`` of the line at most), the worker is killed, and the
call answers ``host_failed`` (``host_unavailable`` during the hello).

A worker that stops its output (BF-1106, #2231). The reader learns it from the end of file on the worker's stdout, reaps the
worker within ``_REAP_S`` and kills it if it still runs. On Windows, when the interpreter is CPython's venv launcher (the
``python.exe`` of a venv made by ``python -m venv`` or ``uv sync``), the launcher holds its own copy of that pipe until the
worker's process ends, so a worker that shuts its output and keeps running gives no end of file. It is then a silent
worker, stopped by the deadline of the call waiting for its reply: ``HELLO_TIMEOUT_S`` for a hello or an ``exchange``, and
for a probe once its request line is written; for a play, once its line is written, ``phrase.total_s + RENDER_MARGIN_S``,
then the ``stop`` and ``STOP_GRACE_S``. Each deadline kills the process the client started, here the launcher; CPython's
launcher runs the interpreter in a job object that ends it when the launcher ends (``PC/launcher.c``, ``run_child``).
Until then ``health`` answers ``False`` after ``HEALTH_TIMEOUT_S`` once its line is written, and ``describe`` answers the
cached hello, as for a worker that hangs. These deadlines limit the wait for a reply, not the write of the request line,
which has no deadline of its own (``exchange`` alone times it): a worker that also stops reading its input can hold a
probe, a play or ``health`` before its deadline starts, and a play's ``stop`` before its grace starts.
``scripts/musichost-fetch.ps1`` makes its venv with ``uv venv``, whose launcher does not hold the pipe.
"""
```

### Q-2: `tests/test_ad1378_s0_host_client.py` (base `:50-53`, the constants; commit C1)

SEARCH:
```python
WAIT_S = 30.0
PREMISE_S = 10.0
CLOCK_TOL_S = 0.1  # a timeout can only lengthen a call; a lower bound on it allows for the clock's tick, never for a delay
THREAD_PREFIX = "probos-music"
```
REPLACE:
```python
WAIT_S = 30.0
PREMISE_S = 10.0
CLOCK_TOL_S = 0.1  # a timeout can only lengthen a call; a lower bound on it allows for the clock's tick, never for a delay
THREAD_PREFIX = "probos-music"
# BF-1106 (#2231): the base interpreter, so a test that runs on it does not depend on the launcher in front of it. On
# Windows the python.exe of a venv made by ``python -m venv`` or ``uv sync`` is CPython's venv launcher, which holds its
# own copy of the worker's output pipe until the worker's process ends. tests/test_ad1378_s1_listener.py names it the same way.
DIRECT_PYTHON = getattr(sys, "_base_executable", sys.executable)
```

### Q-3: `tests/test_ad1378_s0_host_client.py` (base `:967-972`, the node, and the new test after it; commit C1)

SEARCH:
```python
@pytest.mark.asyncio
async def test_a_worker_that_closes_its_output_but_keeps_running_is_killed(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "_REAP_S", 0.2)
    refusal = await asyncio.wait_for(host.client(plan={"hello": "close_stdout"}).describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)
```
REPLACE:
```python
@pytest.mark.asyncio
async def test_a_worker_that_closes_its_output_but_keeps_running_is_killed(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "_REAP_S", 0.2)
    client = host.client(plan={"hello": "close_stdout"}, python_path=DIRECT_PYTHON)  # BF-1106: no launcher holds the pipe
    refusal = await asyncio.wait_for(client.describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)


@pytest.mark.process_timing(
    reason="BF-1106 (#2231): a real worker must start and be stopped inside the 6 s hello deadline, and its process must end and the shutdown call return inside the test's 30 s waits"
)
@pytest.mark.asyncio
async def test_a_worker_that_closes_its_output_is_stopped_by_the_hello_deadline_at_the_latest(
    host: Host, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1106 (#2231): the bound the client states for such a worker, on the interpreter the suite runs under.

    Behind CPython's venv launcher the end of output does not come while the worker runs, and the hello deadline stops it;
    on a direct interpreter, or behind uv's launcher, the end comes first and the reader stops it. Either way the call
    answers ``host_unavailable``, the process the client started ends, and the client's shutdown call returns within the
    test's wait, which it does only once nothing holds the worker's output pipe. Behind a launcher that process is the
    launcher; whether the interpreter behind it ends too is the launcher's own affair (its job object), not shown here."""
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 6.0)  # 10 times a 0.6 s launch, as in the hello-timeout test above
    client = host.client(plan={"hello": "close_stdout"})  # sys.executable, whichever kind of interpreter it is
    refusal = await asyncio.wait_for(client.describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)
    # on this thread: a reader that never returns meets the per-test timeout, not the interpreter's exit
    started = time.monotonic()
    client.close()
    took = time.monotonic() - started
    assert took < WAIT_S, f"the shutdown call took {took:.1f} s: something held the worker's output pipe"
```

The fixture's own `close` at teardown (`:351-352`) returns at once for this client (`close` is idempotent, `:609-611`). `time` is already imported (`:27`); `threading` is no longer used by the new test (it stays imported for the file's other tests, `:26`).

### Q-4: `docs/architecture/expressive-output.md` (base `:66-69`; commit C1)

SEARCH:
```markdown

The other `music` settings keep their defaults: `python_path: tools/musichost/venv/Scripts/python`, `host_config_path: tools/musichost/host.json`, `max_phrase_seconds: 45`. Relative paths anchor to the ProbOS install root, not the working directory.

## Operator steps, in short
```
REPLACE:
```markdown

The other `music` settings keep their defaults: `python_path: tools/musichost/venv/Scripts/python`, `host_config_path: tools/musichost/host.json`, `max_phrase_seconds: 45`. Relative paths anchor to the ProbOS install root, not the working directory.

On Windows, make that venv with `uv venv`, as `scripts/musichost-fetch.ps1` does. The `python.exe` of a venv made by `python -m venv` or `uv sync` is CPython's venv launcher, which holds its own copy of the worker's output pipe: a worker that stops its output but keeps running is then stopped by the deadline of the call waiting for its reply (90 s for the hello) instead of within seconds. Those deadlines limit the wait for a reply. Only `exchange` also times the write of its request; for a probe, a play, the `stop` that follows a play and a health check the write has no limit of its own, so a worker that also stops reading its input can hold those calls for longer (BF-1106, #2231).

## Operator steps, in short
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2231 (YYYY-MM-DD), BF-1106 -- the music host client states its bound for a worker that stops its output behind CPython's venv launcher, and its end-of-output test runs on the base interpreter.**
- **Cause.** The client sees that a worker stopped its output only from end of file on the worker's stdout. On Windows the `python.exe` of a `python -m venv` or `uv sync` venv is CPython's venv launcher, which holds its own copy of that pipe until the process tree ends, so the end-of-output pin test in `tests/test_ad1378_s0_host_client.py` waited out its own 30 s in the scratch venv of `bf-1037-s6` (33-34 s, every run).
- **Change.** Decision (ii): such a worker is stopped by the deadline of the call waiting for its reply, as a hung worker is (90 s for the hello), and the module docstring and `docs/architecture/expressive-output.md` say so, with the limit that a request write has no deadline of its own outside `exchange`; no code line of the client changes. The test runs on `sys._base_executable`, and a new test, marked `process_timing`, runs the same worker on the suite's own interpreter with a 6 s hello deadline and times the shutdown call (the file holds 79 tests). Contract `prompts/bf-1106-music-host-launcher-pipe.md`.
- **The Captain sees.** The node passes in a venv made by `uv sync`; an operator who makes the music host venv by hand learns why a stopped worker can take 90 s to be noticed.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading `## Era V`, an em dash, `Civilization (Phases 31-36)`; the tail occurs once in `DECISIONS.md`, at `:11` on main `88e5c6dff`, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2231 -- BF-1106: end of file on a worker's pipe is a fast path; the waiting call's reply deadline is the bound (YYYY-MM-DD, #2231)
- **The rule.** A supervised worker that stops its output but keeps running is bounded by the deadline of the call waiting for its reply, not by the end of file: on Windows a launcher between the client and the worker (CPython's venv launcher) holds the pipe until the tree ends. A test of the end-of-file path runs on a direct interpreter (`sys._base_executable`); a second test holds the deadline bound on the interpreter the suite runs under.
- **Why.** The pin failed deterministically in a venv made by `uv sync` and passed in the standing `uv venv` venv (#2231). No change inside the client sees a grandchild shut a handle the launcher also holds; every design that would (a private CPython variable, a watchdog, a new transport) changes what the client runs or says to the worker for a fault no real worker has shown.
- **Limits.** The music host client only; no code line changes. The deadlines limit the wait for a reply; the request write has no deadline of its own outside `exchange`, carried by a follow-up. The hearing listener relies on the end of file the same way and its tests already run on the base interpreter.

```

## 10. PR body paragraph

> **BF-1106 (#2231): the music host client's bound for a worker that stops its output behind the venv launcher.** On Windows the `python.exe` of a `python -m venv` or `uv sync` venv is CPython's venv launcher, which holds the worker's stdout pipe until the process tree ends, so the client's end-of-file path does not fire and the end-of-output test failed deterministically in such a venv (33-34 s). Decision (ii): the waiting call's reply deadline is the stated bound for such a worker, as for a hung one (90 s for the hello); the module docstring and `docs/architecture/expressive-output.md` say so, together with the limit that a request write has no deadline of its own outside `exchange` (a follow-up carries it), and no code line of the client changes. The end-of-output test runs on the base interpreter, as three sibling AD-1378 test files do, and a new test, marked `process_timing`, runs the same worker on the suite's interpreter with a 6 s hello deadline and checks that the process the client started ends and that the shutdown call returns within 30 s. Probe P4: killing CPython's launcher ended the interpreter behind it in <P4a seconds> s (its job object, `PC/launcher.c` `run_child`); uv's launcher, the control, the same in <P4b seconds> s. Red before and green after in a lock-synced `uv sync` venv; green in the standing venv; three client mutants each detected. Refs #2029. Refs #2228. Refs #2231.

(The orchestrator puts P4's two measured times in place of the two `<...>` markers.)

## 11. What this does not change

- Every executable line of `host_client.py`: `_read`, `_finish`, `_reap`, the deadlines, `_written`, `_launch` and the interpreter it starts.
- The harness (`Host`), the rogue, the double and every other test of the file (their missing `process_timing` marks included); `scripts/musichost_worker.py`; `scripts/musichost-fetch.ps1`.
- `src/probos/audio/hearing/listener.py` (its `_reap`, `:150-162`, has the same reliance; its tests run on the base interpreter; no recorded failure).
- The gate venv recipe and `scripts/run_test_gate.py`.
- `docs/development/gate-flake-record.json`: the weekly check will see this node red in `bf-1037-s6` and green in its rerun; that update (outside this item) records the pair with issue 2231.
- **Shared files:** `PROGRESS.md`, `DECISIONS.md` and the ledger pair, by top insertion on the two anchors; regenerate the pair after any merge, never hand-merge.
- **The untimed request write: one follow-up item** for the wave's consolidated follow-up (the orchestrator files it; text in the answer to `bf1106r1`). Reach injected-only; the smallest repair gives `_written` the caller's deadline and a kill on its expiry.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#2231`, so `scripts/gen_ad_ledger.py` reads neither as an entry head (`:213-217`: after the leading markup, `:128`, is stripped, a head starts with `AD-` or `BF-`). No line of either entry starts with an `AD-` or `BF-` token after its markup. No roadmap row (as BF-1105). No new AD.

## 13. Acceptance criteria

- [ ] P1 to P3 as section 5 states (Window A); W1 red and W2 green at C0.
- [ ] C1: Q-1 to Q-4 applied; no executable line of `host_client.py` differs (`git diff` of that file adds lines only inside the module docstring, after base `:15`); F1 green (192 passed); 79 collected.
- [ ] W3 to W7 as section 5 states; M1 to M3 as section 6 states; the campaign recorded with the C1 tree id and the two files' sha256.
- [ ] P4 as section 5 states (window E), its two times in the PR body.
- [ ] The new test carries `@pytest.mark.process_timing(reason="...")` with a literal reason; no other test's marks change.
- [ ] F2 green; `gen_ad_ledger.py --check` current.
- [ ] Both nodes pass in the item's one full canonical broad gate at the lane's worker count.
- [ ] No other file under `src/`, `scripts/` or `tests/` changed; `DECISIONS.md` after C2 equals the base with the Q-K2 entry inserted after `:12` and nothing else changed.
- [ ] The Q-4 paragraph names `exchange` as the one call that also times its request write, and names a probe, a play, the `stop` that follows a play and a health check as the calls whose write has no limit of its own.
- [ ] Each commit body ends with `Refs #2029.`, `Refs #2228.`, `Refs #2231.`, then only the attribution trailer.
- [ ] All added text ASCII; no added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** No production behaviour change (docstring and doc only). Tests: the changed node keeps its property and loses only the interpreter premise; the new test covers the bound on both paths with a boundary (the patched deadline) and a timed liveness check (the shutdown call returns within `WAIT_S`), and carries the BF-1030 mark its wall-clock bounds require; no shared mutable state (monkeypatch, per-test `tmp_path`); order-independent; no thread left behind on the green path. `sys._base_executable` is a private CPython attribute: accepted, as the repository's existing form for exactly this purpose (three sibling test files and `scripts/select_tests.py:2651-2652`, `:2664`; `multiprocessing` uses it on Windows), with the `getattr` fallback those files use. No new helper, no cross-module private access in product code, no new dependency. The written text claims no more than the code and P4 show (finding 3: reply-wait limits; finding 2: the tree fact as a CPython source fact plus a probe).

**Counts for the build script:** 6 `Q-` headings (Q-1, Q-2, Q-3, Q-4, Q-K1, Q-K2), in that document order, and 6 SEARCH/REPLACE blocks; no new repository file. Paths per commit: C0 1 (the contract); C1 3 (`src/probos/audio/expressive/host_client.py`, `tests/test_ad1378_s0_host_client.py`, `docs/architecture/expressive-output.md`); C2 4 (`PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Tests in the file: 78 to 79 (1 new, 1 changed). Probe files: 2 new (`which.py`, `tree.py`) and 1 reused (`eof_probe2.py`); probes 4 (P1 to P4; P4 has two parts, P4a and P4b); rows 7 (W1 to W7); mutants 3 (M1 to M3), 2 venvs each. Changed from v2: Q-1, Q-2, Q-3, Q-4, Q-K1 and Q-K2 REPLACE texts (every SEARCH is unchanged). Changed from v3: the Q-4 REPLACE text only (its last sentence); every SEARCH and every other REPLACE is unchanged.

## 14. Verified Against Codebase (2026-12-22; main `88e5c6dff` as read in `G:\tmp\main-read-88e5c6dff`, this worktree's identical copies, and the round-1 candidate in `G:\tmp\bld-bf1106`, whose `host_client.py` lines sit 10 below base after the docstring)

```
src/probos/audio/expressive/host_client.py:13-16     the docstring's last paragraph and closing quotes (Q-1's SEARCH)
host_client.py:45,47,48,58                           HELLO_TIMEOUT_S = 90.0; STOP_GRACE_S = 3.0; HEALTH_TIMEOUT_S = 5.0; _REAP_S = 2.0
host_client.py:262-270                               read_replies: _read, then _finish in finally
host_client.py:321-332                               _read: readline; "if not raw:" :327 (one occurrence), "return" :328
host_client.py:364-385                               _finish -> _reap; _reap kills "closed its output but kept running" :381
host_client.py:502-509,705-706                       describe returns the cached hello of a live worker
host_client.py:545-564                               health: write :557 (await self._written), reply :558 HEALTH_TIMEOUT_S; None -> False; no kill
                                                     (candidate :555-574, write :567)
host_client.py:577-593                               exchange: start.result(timeout=HELLO_TIMEOUT_S) :579, _abandon :583;
                                                     write .result(timeout=HELLO_TIMEOUT_S) :587; reply :588, kill :592 (candidate :589-603)
host_client.py:600-607,609-611,625                   close: joins the reader, unbounded if the pipe stays held; idempotent; shutdown(wait=True)
                                                     (candidate :610-636, shutdown :635)
host_client.py:635,641-642,646-649                   play deadline; _written then _reply(deadline) (candidate :651-652); None -> _interrupt
host_client.py:662-667                               probe: _written then _reply(HELLO_TIMEOUT_S) (candidate :672-673), then kill
host_client.py:681-688                               _ready: asyncio.wait(timeout=HELLO_TIMEOUT_S) :685 (one occurrence) -> _abandon
host_client.py:735-742                               _start (executor job): encode_request("hello") :742 (candidate :745-752)
host_client.py:756-782                               _launch: [python, "-I", script, ...], stdin/stdout PIPE, stderr file, trusted_command_env
host_client.py:853-861                               _abandon: worker.kill("killed", "no hello within the limit") :861 (one occurrence)
host_client.py:874-879                               _written: await asyncio.shield(write), no timeout (candidate :884-889)
host_client.py:897-917                               _interrupt: wait write STOP_GRACE_S :907, stop _written :910 (untimed), STOP_GRACE_S :911, kill
                                                     (candidate :917,920,921,927)
tests/test_ad1378_s0_host_client.py:24,26,27         import sys, threading, time
test_ad1378_s0_host_client.py:50-53                  WAIT_S, PREMISE_S, CLOCK_TOL_S, THREAD_PREFIX (Q-2's SEARCH)
test_ad1378_s0_host_client.py:66-67,172-174          ROGUE_SOURCE imports json, os, sys, threading, time only; close_stdout: os.close(1), sleep(3600)
                                                     (candidate :176-178)
test_ad1378_s0_host_client.py:268-269,277-289,303    harness widens STOP_GRACE_S/HEALTH_TIMEOUT_S; Host.spy records the Popen (procs); python_path default sys.executable
test_ad1378_s0_host_client.py:347-352                fixture closes every client at teardown
test_ad1378_s0_host_client.py:941-964                the silent hello-timeout test; HELLO_TIMEOUT_S 6.0 at :945; procs[0].wait at :960
test_ad1378_s0_host_client.py:967-972                the node (Q-3's SEARCH)
test_ad1378_s0_host_client.py:1036-1037              inline client.close(); client.close() in an async test (candidate :1040-1041)
test_ad1378_s0_host_client.py                        62 test functions (Grep count), 7 parametrize marks; 78 collected (measured by the orchestrator)
G:\tmp\bld-bf1106 test file :54-57, :971-998          round-1 DIRECT_PYTHON comment and the closer-thread version of the new test (replaced by v3)
tests/test_ad1378_s1_listener.py:5-6,41              the base-interpreter form and its reason
tests/test_ad1378_s2_wire_hearing.py:51; tests/test_ad1378_s1_hearing_tool.py:85   the same form
tests/test_ad1378_s1_e2e.py:180-182                  sibling process_timing(reason="AD-1378 S1 (#1935): ...") literal form
tests/test_bf1030_process_timing_marker.py:100-112   every mark's reason checked; PLACED <= found (subset)
tests/test_bf1030_process_timing_marker.py:123-162   seven planted cases (parametrized) and one scan test: 11 tests with :100,:109,:115
docs/development/engineering-principles.md:56        BF-1030: a wall-clock-bound test carries process_timing with a literal reason
pyproject.toml:203,214                               timeout = 180; the process_timing marker's registration text
d:\ProbOS\.venv\Lib\site-packages\pytest_timeout.py:6-7,505-542   no SIGALRM -> thread method: dump stacks, os._exit(1)
scripts/run_test_gate.py:123,1425                    _SERIAL_MARKER = "process_timing"; the nightly's split by the mark
scripts/select_tests.py:2651-2652,2664               the supervisor runs on sys._base_executable
src/probos/config_models/experience.py:872           music python_path default tools/musichost/venv/Scripts/python
src/probos/startup/finalize.py:279                   MusicHostClient(python_path=cfg.python_path, ...)
scripts/musichost-fetch.ps1:4,66,79                  "a venv ... made by uv"; uv venv --python 3.12; the probos-import refusal
docs/architecture/expressive-output.md:66-69         blank, the python_path paragraph, blank, "## Operator steps, in short" (Q-4's SEARCH)
tests/test_ad1378_s0_smoke.py:571-579                reads expressive-output.md; checks only --intent text
mkdocs.yml:80                                        Expressive Output page
src/probos/audio/hearing/listener.py:150-162         the listener's _reap
d:\ProbOS\.venv\Lib\site-packages\__editable__.probos-0.1.0.pth:1   D:\ProbOS\src
d:\ProbOS\.venv\pyvenv.cfg:1,3                       home = ...\cpython-3.12-windows-x86_64-none; uv = 0.10.9
G:\tmp\run-bf1037s6-probes\eof_probe2.py:12,18       the child dup2s the null device over fd 1; Popen [python, "-I", "-c", CHILD]
scripts/run_test_gate.py:942,951-952                 the gate puts the tree's src on PYTHONPATH
scripts/gen_ad_ledger.py:128,132-138,213-217         _LEADING_MARKUP_RE; _STATUS_PATTERNS; entry heads start AD-/BF-
PROGRESS.md:1-3                                      # ProbOS Progress / blank / **BF-1037 S6 ...
DECISIONS.md:11-13                                   the Era V heading (its ASCII tail occurs once); blank; ### #2029 S6 -- BF-1037 ...
.github/agents/orchestrator.agent.md:176,181         Broad-gate currency; Selected gate status: not in effect
pyproject.toml:9,203,209                             requires-python >=3.12; timeout = 180; addopts -n 16 --dist=loadfile
G:\tmp\bld-bf1106b host_client.py (round-2 candidate, read for v4):
  :559,:571-572                                      health: await self._written(...) then _reply(..., HEALTH_TIMEOUT_S)
  :580,:593,:601-602                                 exchange: start, write and reply each .result(timeout=HELLO_TIMEOUT_S)
  :644,:655-656                                      _play: await self._written(worker, write) then _reply(..., deadline)
  :668,:676                                          _probe: await self._written(...)
  :888-893                                           _written: await asyncio.shield(write), no timeout
  :911,:921,:924-925                                 _interrupt: wait the play's write STOP_GRACE_S; stop through _written (untimed); STOP_GRACE_S
G:\tmp\bld-bf1106b docs/architecture/expressive-output.md:69   the round-2 paragraph (Q-4's REPLACE before v4)
CPython 3.12 PC/launcher.c, run_child                CreateJobObject; LimitFlags |= JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK;
                                                     STARTF_USESTDHANDLES; CreateProcessW(..., TRUE, ...); std handles duplicated inheritable
```

## 15. Absence Verified (2026-12-22)

```
A1  CLAIM: nothing pins the changed node's name or the file's test count
    RUN:   Grep "closes_its_output|test_ad1378_s0_host_client" over tests/**, scripts/**, gate-flake-record.json, pyproject.toml, .github/workflows/*
    FOUND: test_ad1378_s0_host_client.py:968 (the node); gate-flake-record.json:628,:659 (two other nodes of the file)
    HOLDS: yes

A2  CLAIM: no test reads host_client.py's text by line, or its docstring
    RUN:   Grep "host_client\.py|host_client\.__doc__|hc\.__doc__|getsource\(hc" in tests/
    FOUND: ad1346_effect_census.py:133, ad1346_file_write_census.py:207, test_bf892_spawn_env_guard.py:87 (qualname keys);
           test_ad1346_admission_file_write_census.py:172 (comment); test_ad1378_s1_boundaries.py:58 (file name)
    RUN:   Grep "host_client\.py:\d|host_client\.py#L" over tests/**, scripts/**, src/**, docs/architecture/**, config/**
    FOUND: none
    HOLDS: yes

A3  CLAIM: the new names collide with nothing in the test file
    RUN:   Grep "DIRECT_PYTHON|_base_executable|stopped_by_the_hello_deadline" in tests/test_ad1378_s0_host_client.py
    FOUND: none
    HOLDS: yes

A4  CLAIM: no BF-1106 or #2231 text and no contract exist on main
    RUN:   Grep "BF-1106|#2231" in DECISIONS.md, PROGRESS.md, tests/*.py, src/probos/audio/**, docs/development/roadmap.md; Glob prompts/bf-1106*
    FOUND: none
    HOLDS: yes

A5  CLAIM: no product or test text documents the launcher limit today
    RUN:   Grep "launcher" in src/probos/audio/ and in tests/test_ad1378_s0_host_client.py
    FOUND: none
    HOLDS: yes

A6  CLAIM: health kills nothing on its timeout
    RUN:   Read host_client.py:545-564
    FOUND: the None branch logs and returns False; the function has no kill call
    HOLDS: yes

A7  CLAIM: the Captain's checkout holds no music host venv to measure
    RUN:   Glob Scripts/python*.exe and pyvenv.cfg under d:/ProbOS/tools/musichost/venv
    FOUND: the directory does not exist
    HOLDS: yes (the uv-launcher claim for that venv rests on the measured uv venv kind, not on that venv)

A8  CLAIM: _written has no timeout, and exchange is the only call that times its request write
    RUN:   Grep "_written|shutdown\(|def health|def exchange|def _probe|def _interrupt" in the candidate host_client.py; Read :540-700, :880-930
    FOUND: _written callers :567 (health), :651 (play), :672 (probe), :920 (stop); _written :884-889 awaits asyncio.shield(write) only;
           exchange writes through self._executor.submit(worker.write, line).result(timeout=HELLO_TIMEOUT_S) :597
    HOLDS: yes

A9  CLAIM: psutil is not a dependency
    RUN:   Grep "psutil" in pyproject.toml (candidate)
    FOUND: none
    HOLDS: yes

A10 CLAIM: no pytest-timeout method is configured, so Windows uses the thread method
    RUN:   Grep "timeout" in pyproject.toml; Grep "os\._exit|SIGALRM" in the standing venv's pytest_timeout.py
    FOUND: pyproject.toml:113,171 (the dependency), :203 (timeout = 180), :214 (the marker text); no timeout_method;
           pytest_timeout.py:6-7 "If the platform supports SIGALRM ... otherwise os._exit(1)", :26 HAVE_SIGALRM, :542 os._exit(1)
    HOLDS: yes
```

**Not verified (no execution while drafting):** the values of `sys._base_executable` in each interpreter (P1 measures them; D2 rests on `SCRATCH` reporting `BASE`); that killing CPython's launcher ends the base interpreter (read from CPython 3.12's `PC/launcher.c`, the `main`-branch copy of which was not fetched; P4 measures it on `SCRATCH`); that `Get-CimInstance` reports the launcher's child with its `ExecutablePath` (P4 prints what it sees; a count other than one is a hard stop for P4a); that uv 0.10.9's launcher releases its copy of the pipe (measured behaviour in #2231; its source not read); that a base interpreter started from a CPython-launcher venv, which inherits `__PYVENV_LAUNCHER__`, runs the stdlib rogue as one process (W3 and W5 measure it); the M1 / NEW timings (54-60 s) are derived from M1's 60 s sleep and the deadline, not measured. The sha256 of this contract was not computed (no hashing command under the bridge).

## 16. Prior Art and Blind Spots

- **Internal.** The three AD-1378 test files that already run on `sys._base_executable` for a launcher reason (`test_ad1378_s1_listener.py:5-6`); `scripts/select_tests.py:2651-2652` (AD-1391 S2b, the supervisor on the base interpreter so no launcher starts first); BF-918 (stderr to a file) and BF-1035 (the bounded release) in the same client; BF-1030 (the `process_timing` mark); the consult `s6launcher`.
- **External** (date used 2026-12-22). CPython issue [#82388](https://github.com/python/cpython/issues/82388): a Windows pipe gives end of file only when every write handle is closed; absorbed as the reason (i) has no in-client form. CPython 3.12 [`PC/launcher.c`](https://github.com/python/cpython/blob/3.12/PC/launcher.c), `run_child`: the launcher duplicates the standard handles as inheritable and runs the interpreter in a job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; absorbed as the source of both the held pipe and the tree's end on a kill (P4 observes the second). [bpo-38905](https://www.python.org/pipermail/python-bugs-list/2021-March/472022.html): `__PYVENV_LAUNCHER__` plus the base executable as a workaround; rejected for the client (private variable; changes what runs). [bpo-35797](https://mail.python.org/archives/list/docs@python.org/thread/2M5I2GK2634IALVTE2RR4SPJGZ2DDZGK): the venv launcher in front of `multiprocessing`, which runs the base executable on Windows; the precedent for `DIRECT_PYTHON`. uv's Windows crate ([job.rs](https://docs.rs/crate/uv-windows/0.0.45/source/src/job.rs)): its wrappers also use a kill-on-close job object; P4b is its control. Microsoft's [job object documentation](https://learn.microsoft.com/windows/win32/procthread/job-objects): closing the last handle of a kill-on-close job ends its processes. `docs/research/reference-projects.md` lists no project on venv launchers or pipe inheritance; none examined, none overdue for this topic.
- **Blind spots, each decided.** (1) POSIX: a venv's `bin/python` is a symlink, no launcher; `DIRECT_PYTHON` is the base interpreter there and the rogue is stdlib-only: unaffected. On POSIX the per-test timeout uses its signal method, so a reader that never returns in NEW can still hold the interpreter's exit, as for every inline `close()` of the file (D6). (2) The hearing listener's `_reap` (`listener.py:150-162`) has the same reliance: considered, out of scope (no recorded failure; its tests already avoid the launcher). (3) `describe` keeps answering the cached hello of such a worker until a call kills it: written down in Q-1, unchanged, as for a hung worker. (4) The untimed request write (`_written`, `:874-879`) under stdin back-pressure: written down in Q-1 and Q-4 as a limit, carried by the follow-up (section 11), not repaired here. (5) `pythonw.exe` behind the same launcher: not used by the client (`_launch` starts `python_path`). (6) The job's `JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK`: a process the worker itself starts could leave the job; the music host worker starts none for its pipe, and the rogue starts none: considered, no effect here.
