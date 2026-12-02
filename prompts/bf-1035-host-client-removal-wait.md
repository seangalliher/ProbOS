# BF-1035 (#2006): the music host client waits for a killed worker to end before it removes the worker's directory

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01

**Files in the repository:** `prompts/bf-1035-host-client-removal-wait.md`. One slice, the third item of batch B2b of #1968 (Architect ruling 2026-12-01 15:20Z, after B2b's first live night went red on this issue's node): built on B2b's frozen head and gated by B2b's live night; C1 follows.
**Status:** ready to build. **Owning issue:** #2006 (BF-1035, already allocated in its title; no other number is allocated here). Commit and PR text say `Refs #2006`. They must not contain the release words `fix`, `close` or `resolve`, even inside another word (`closed`, `fixture`, `prefix`), so they do not name the two failing tests (both names contain `close`).
**What it builds:** a bounded wait for the killed worker's end in `_Worker.release()` before the directory removal, and three test cases that model a slow end without sleeping. The hearing listener is not changed (section 2, *The listener*).
**Base:** `045de54d152a6c8dde970cde2eb7614c2d4b75c4` (tree `98f5c8f80bbe57fab603d05f4de2df382046ffcd`), batch B2b's frozen head C2 on its branch (`main` is `172546e0`). The Builder starts now, on that branch. Blobs at the base:
- `src/probos/audio/expressive/host_client.py` `1344aeaa0c956c32aa8dcf068aa3213d2a876bb8` (P-1 to P-3)
- `tests/test_ad1378_s0_host_client.py` `b8a54e3606015d5d9784204a0689c995ba8fc82f` (P-4 to P-6)
- `PROGRESS.md` `4272e0f84101b79cd408f88270da2f08c8df0b4c`, `DECISIONS.md` `f551c372ddfbfa6761234a9df3b9baab110e0b49` (P-7, P-8; B2b's entries included).
- `src/probos/audio/hearing/listener.py` `d53530482c79c7b629b1ef66caf94a8b531d06d0`: read, not edited.
- `docs/development/gate-flake-record.json` `b5bf2e52d56eeaeb3081e71c0cbae1622faeab6b`: edited by section 10 as this item's second commit, before the batch gate (R-1 to R-3 match its lines 3, 253-259 and 282-288).

**Estimated tests:** 2 new functions in `tests/test_ad1378_s0_host_client.py`, **3 collected** (one parametrized twice). The file goes from 75 collected (every full gate in `family-rate.txt` that collected it reports `passed= 75`) to **78**. No existing test changes.
**Line endings:** all four edited files are `i/lf w/crlf`. The blocks are LF, so match after normalising. ASCII only.

---

## 1. Problem

The music host client starts one worker per host, with a private directory from `tempfile.mkdtemp(prefix="probos-musichost-")` (`host_client.py:711`) that holds the worker's `stderr.log` (`:713`, handed to `Popen` at `:714-720`). When the worker is stopped, `_Worker.release()` (`:257-277`) kills it if it runs (`:263-267`), then waits `_REAP_S = 2.0` s for it (`:58`, `:269`) and ignores a `TimeoutExpired` (`:270-271`). It closes stdin and the stderr file (`:272-276`) and calls `_remove_directory` (`:277`). That function retries `shutil.rmtree` `_REMOVE_TRIES = 10` times, `_REMOVE_PAUSE_S = 0.05` s apart (`:59-60`, `:279-285`), and then logs `AD-1378: the music host's directory %s could not be removed` (`:286`). Nothing removes the directory later: the client's only `rmtree` calls are `:282` and `:725` (the failed-launch path).

On Windows, `TerminateProcess` (what `Popen.kill()` calls) returns before the process has finished ending, and the process keeps `stderr.log` open until it has. Under many concurrent process starts and ends, a killed worker took longer than 2.0 + 0.5 s to end. In `churn.py`'s 64-spawner runs (`churn-results.txt`), 126 of 1253 waits passed 2 s, and the worst removal was 7.6 s *after* a 2.0 s wait, so about 9.6 s from the kill. No directory of `churn.py`'s light child stayed held once its process had ended (`exited-but-held>500ms` 0 in every run). The real worker's did, for up to about 1.8 s, which section 8's first run showed (section 2, *The removal retries*). The two tests of #2006 stop the client while a worker is spawning (`tests/test_ad1378_s0_host_client.py:1264-1288`, assert `:1286`) or while its reader is queued (`:1292-1317`, assert `:1315`), and assert `host.temp_dirs() == []`. Each failed once in a full gate at 8 workers on tree `8a3c78ed`. Beside 8 `churn.py` spawners they failed in 11 of 20 runs, and alone in 0 of 10 (`real-tests-under-churn.txt`).

Both failing paths reach `release()` through `_Worker.discard()` (`:248-255`): the spawn test through `_launch`'s `if closed:` branch (`:734-736`), the queued-reader test through `_retire`'s `reader.cancel()` branch (`:871-873`). So each gets one 2.0 s wait.

## 2. Solution

**The wait.** In `release()`, `self.proc.wait(timeout=_REAP_S)` becomes `self.proc.wait(timeout=_END_WAIT_S)`, with a new module constant `_END_WAIT_S = 15.0`. If the wait times out, a warning names the pid and the bound. Then the streams close and the removal retries run, now `_REMOVE_TRIES = 100` x 0.05 s, at least 5 s (*The removal retries*, below). After a timeout the retries still run and the directory may be left; the existing warning then names it. This is one wait, not a poll loop. On Windows `Popen.wait(timeout)` is `WaitForSingleObject` on the process handle (CPython `Lib/subprocess.py:1582-1590` in the venv's interpreter), so it returns the moment the process ends and costs nothing in the normal case. Microsoft's documentation prescribes exactly this: wait on the handle after `TerminateProcess` before touching what the process held (section 16).

**The bound: 15 s.** It must exceed the worst kill-to-removable time measured, about 9.6 s (the 2.0 s wait plus the 7.6 s removal, `churn-results.txt`, first heavy run). 15 s leaves about 55% headroom over that worst case, which came from 64 concurrent spawners. At 8 spawners, the load of the two gate failures, the worst kill-to-exit was 1.28 s. **Owner:** `host_client.py`, as a private module constant beside `_REAP_S`, with the measurement in its comment. It is not configuration: it bounds an operating-system teardown, not an operator choice, and its neighbours (`_REAP_S`, `_REMOVE_TRIES`) are module constants too. `_REAP_S` keeps its other three uses: `_reap`'s two waits (`:346`, `:350`) and `_retire`'s reader patience `_REAP_S * 3` (`:875`). Two tests patch `_REAP_S` (`:967`, `:1033`), and their meaning is unchanged.

**The removal retries: at least 5 s (amended 2026-12-01, after section 8's first run).** On the first candidate (`_REMOVE_TRIES = 10`) the proof failed 16 of 30 runs (`after-repair\`). Every failure had `poll()` = 1 and no `did not end within` warning. A diagnostic run (`diag-holders.log`, 24 events in 39 runs) found the worker ended in every event. The Windows Restart Manager named the dead worker's own pid as the holder of `stderr.log` in 17 of them. The directory became removable 0.015 s to 1.313 s after the retries gave up (median 0.22 s), so up to about 1.8 s after `Popen.wait` returned. `churn.py`'s child never showed this hold because it is lighter than the real worker (section 8). So `_REMOVE_TRIES` goes from 10 to 100 at the same 0.05 s pause: at least 5 s, about 2.75 times the longest hold measured. 2 s (40 tries) left 2 of 30 runs failing, so the tail reaches past the 24 events seen; 5 s passed 30 of 30 (experiments E1 to E3). The budget is a floor, because each failed `rmtree` adds its own time. It is a count, not a deadline, so the unit tests model it without a clock. The 15 s wait stays. It is the exact signal for a slow end (this load produced 1 to 5 waits over 2 s per 2,370 samples, and 64 spawners reached 9.6 s), and it costs nothing when the worker ends promptly. E3 (a 2 s wait with 5 s of retries) passed only because this load rarely produces a slow end. Whether the hold is the kernel finishing the process's teardown or a filter driver opening the closed file, the cure is the same: retry the removal, bounded, until it succeeds.

**What the callers wait for now.** `release()` runs from `discard()` (`:255`), the reader's `_finish` (`:342`) and `_retire` (`:878`). `discard()` runs from `_launch` (`:735`, an executor job) and `_retire` (`:872`). `_retire` runs only from `close()` (`:557`). `close()`'s only production caller is `_close_music_host` (`startup/shutdown.py:127-139`), called at `:1703` inside `async def shutdown` (`:908`), **on the event loop thread**. When a killed worker ends promptly (every normal case, and every case at 8 spawners), nothing changes. A killed worker that is slow to end costs time on one of two paths (amended in round 1, F1, and round 2).

*Its output pipe closes* (the reader reaches EOF and runs `_finish`). `close()` spends up to 1.0 + 1.0 s in `_retire` (`:865-866`, `SHUTDOWN_WAIT_S`). The reader then spends up to 2 x `_REAP_S` in `_reap` (`:344-352`), plus `_END_WAIT_S` and at least 5 s of removal retries in `release`. `close()` joins it through `reader.result` (`:875`) and `self._executor.shutdown(wait=True)` (`:563`). The total is about **26 s, against about 8.5 s today**. On the queued-reader path, where `reader.cancel()` succeeds and `discard` runs on the closing thread, it is about 22 s against 4.5 s.

*Its output pipe stays open* (termination incomplete; the reader blocked in `_read`). `reader.result` times out after `_REAP_S * 3` = 6 s, and `_retire`'s own `release()` (`:878`) waits up to `_END_WAIT_S` plus the retries. So `close()` reaches `executor.shutdown(wait=True)` after up to about 28 s (10.5 s today). That join then waits until the pipe closes, **with no bound, before and after this change**. The Diff Reviewer's real-pipe probe in round 1 showed it still blocked at the join and returning only when the child ended. That join is pre-existing and not changed here (section 9 step 4).

A bound stated for `close` holds only on the first path. A worker that ended promptly, with its directory held by something else (a scanner, an Explorer window), now costs about 5 s instead of 0.5 s before the warning. On either path a worker that never ends leaves its directory, today and after this change. The shutdown is already outside its budget in that case today: `runtime.stop()` runs under a 10 s `asyncio.wait_for` (`__main__.py:1062`). Moving `_close_music_host` off the loop is "considered, deferred" (section 16).

**The listener: not changed here; left to the AD-1378 lane, with the reason recorded.** `hearing/listener.py` has the same loop (`_remove_directory`, `:112-121`, `_REMOVE_TRIES = 10`, `_REMOVE_PAUSE_S = 0.05`, `:55-56`). Its `_release` (`:151-172`) waits through `_reap` (`:136-148`, two waits of `_REAP_S = 2.0`, `:54`), so its budget is about 4.5 s, still under the 9.6 s measured. Three facts keep it out of this slice:
1. `_release` is called **on the event loop** at `listener.py:263`, inside `async def _listen` (`:256`), when a kill or close lands during the spawn. A 15 s wait there would hold the loop. The repair first needs that call moved to the executor, a design change in the lane's module, not the one-line bound.
2. No gate failure or flake-record entry names a listener test. The candidate record mentions the listener only in the two #2006 mechanism texts.
3. The speech lane's open branch `feat/ad-1378-s2-lesson-loop-20261129` (tip `74317502`) edits `listener.py`. Its hunks are the module docstring, the imports, `_Run`/`_recording_matches`, `listen` and `_on_line` (`git diff HEAD feat/ad-1378-s2-lesson-loop-20261129 -- src/probos/audio/hearing/listener.py`). That branch is mid-flight in the same functions' neighbourhood. It edits `host_client.py` only in its imports, dataclasses, `_play_outcome`, `play` and `_play`, none of which this slice touches, so this slice merges into that branch without a textual conflict.

The orchestrator records this on #2006 and offers the listener item to the lane (section 9, step 4).

**No shared helper, and no reuse of `remove_workdir`.** The repair is one changed wait call, and a shared `audio/` helper for one call site would be speculative. It belongs to the listener's repair if that lane wants one. `probos.execution.isolation.remove_workdir` (`isolation.py:371-416`, alias `:423`) is rejected on the merits, not on layering: `host_client.py:41` already imports `probos.execution.command_env`, so the `audio -> execution` edge exists. It waits blind, retrying the *removal* on a sleep backoff of 0.2 s to 2.0 s (about 9 s), while the cause is a process still ending, for which the handle wait is the exact signal. It would also sleep about 9 s in the case where the process never ends, and its warnings name a "sandbox workdir" (`:401-416`).

**Heavier designs rejected:**
- *A poll loop with `time.sleep`.* `Popen.wait(timeout)` already returns at the end, and a loop adds a granularity and a second clock.
- *Raising `_REAP_S` itself to 15.* It also sets `_reap`'s two waits and `_retire`'s reader patience (x3 = 45 s), which would lengthen the never-ends case to about 2 + 3 x 15 s, and it would change what the tests at `:967` and `:1033` patch.
- *Configuration in `config.py`.* No operator has a reason to choose it, and a wrong value only reintroduces the leak.
- *A later sweeper for left directories.* It treats the symptom, needs its own lifecycle, and the wait with the removal retries covers every end and hold measured.
- *One deadline for the wait and the retries* (round 2). A worker that ends late would spend the hold's budget: a 14 s end plus a 1.8 s hold fails inside 15 s. It also needs a clock in the tests.
- *Opening `stderr.log` with delete sharing, or moving the directory aside* (round 2). Python's `open` cannot ask for delete sharing, so this needs `_winapi.CreateFile` and `msvcrt` on a Windows-only path. It does not help when the holder is not the worker (7 of 24 events named none). A directory with an open file in it usually cannot be renamed.
- *Removing the directory after `close` returns, off the closing path* (round 2). This is a sweeper's lifecycle again, and `close` promises that nothing is left when it returns.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On batch B2b's branch at C2, apply P-1 to P-6 with P-2a. In round 2, on the staged candidate, apply only the round-2 deltas: B150 to B158. Each SEARCH occurs once (section 14). |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7). |
| 4 | Builder | Apply P-7 and P-8, regenerate the ledger pair (section 5, Section 3), run `git diff --cached --stat`, and commit with explicit paths, subject `the music host client waits for a killed worker to end before it removes its directory (Refs #2006)` (no `BF-` token in the subject: the orchestrator's ledger rule; the body's first line names BF-1035); whoever makes the commit captures its id at once (section 10, `<R8>`). |
| 5 | Orchestrator | Focused check on the frozen candidate, then the Diff Reviewer (section 11). |
| 6 | Orchestrator | The churn proof (section 8) on the frozen candidate head, before the gate. |
| 7 | Orchestrator | Section 10 (the record) as this item's second commit, its delta reviewed; then merge `main`, run batch B2b's gate (section 9), push the batch's one PR. |
| 8 | Orchestrator | After the merge: section 9 step 4 (the comments and #2006's closure). |

## 4. Builder: may and may not

**May:** wrap lines; adjust comments and docstrings, keeping their facts; order the new tests within the new block.
**May not:** edit `listener.py`, `docs/development/gate-flake-record.json` or any existing test; change `_REAP_S`, `_REMOVE_PAUSE_S`, `_remove_directory`'s loop or the text of the `could not be removed` warning, or set `_REMOVE_TRIES` to anything but P-1's 100; add an import to `host_client.py`; add a `time.sleep` to any new test; stage with `git add -A`. A SEARCH that does not match once is a hard stop.

## 5. Implementation

### Section 1: the bound and the wait (`src/probos/audio/expressive/host_client.py`)

**P-1** (the constant)

SEARCH:
```
_REAP_S = 2.0
_REMOVE_TRIES = 10
_REMOVE_PAUSE_S = 0.05
```
REPLACE:
```
_REAP_S = 2.0
# BF-1035 (#2006): how long ``_Worker.release`` waits for a killed worker to end before it removes the worker's directory.
# Windows holds the worker's stderr file until the process has finished ending, and under many concurrent process starts
# and ends that took up to about 9.6 s from the kill (a 2.0 s wait, then 7.6 s of removal retries; churn.py, 2026-12-01).
_END_WAIT_S = 15.0
# BF-1035: the removal retries, at least 100 x 0.05 s = 5 s. A real worker's stderr file can stay held after
# ``Popen.wait`` has returned: up to about 1.8 s under 8 concurrent spawners (2 s of retries failed 2 of 30 runs,
# 5 s passed 30 of 30; 2026-12-01).
_REMOVE_TRIES = 100
_REMOVE_PAUSE_S = 0.05
```

**P-2** (`_Worker.release`)

SEARCH:
```
    def release(self) -> None:
        """Kill the process if it runs, close its input and stderr file, remove its directory. Idempotent."""
        with self._lock:
            if self._released:
                return
            self._released = True
        if self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass
        try:
            self.proc.wait(timeout=_REAP_S)
        except subprocess.TimeoutExpired:
            pass
        for stream in (self._stdin, self.stderr):
```
REPLACE:
```
    def release(self) -> None:
        """Kill the process if it runs, close its input and stderr file, remove its directory. Idempotent.

        BF-1035: the directory is removed once the process has ended, waited for up to ``_END_WAIT_S`` (``Popen.wait``
        returns the moment it ends), then retried for at least 5 s (``_REMOVE_TRIES``), because Windows can hold the
        stderr file for a while after the end. Past the bound a warning names the process, the retries still run, and
        the directory may be left; the retries' warning then names it.
        """
        with self._lock:
            if self._released:
                return
            self._released = True
        if self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass
        try:
            self.proc.wait(timeout=_END_WAIT_S)
        except subprocess.TimeoutExpired:
            logger.warning(
                "AD-1378: the music host (pid %d) did not end within %g s of its kill; its directory may be left",
                self.proc.pid, _END_WAIT_S,
            )
        for stream in (self._stdin, self.stderr):
```

**P-2a** (`_remove_directory`'s docstring; round 2)

SEARCH:
```
        """Remove the private directory; Windows can hold a killed process's stderr file for a moment, so retry briefly."""
```
REPLACE:
```
        """Remove the private directory; retry for at least 5 s, as Windows can hold an ended process's files."""
```

**P-3** (`close`'s docstring states the new cost and the join that has no bound)

SEARCH:
```
        Synchronous (it blocks for about that long), idempotent, and never raises.
```
REPLACE:
```
        Synchronous (it blocks for about that long; a killed worker that is slow to end adds up to ``_REAP_S * 3``
        for its reader, ``_END_WAIT_S`` for its end and at least 5 s of removal retries: BF-1035), idempotent, and
        never raises. Its last step joins the reader thread, which leaves only once the worker's output pipe has
        closed; if the pipe stays open, that join has no bound, as before BF-1035.
```

### Section 2: the tests (`tests/test_ad1378_s0_host_client.py`)

**P-4** (imports)

SEARCH:
```
import importlib.util
import json
import logging
import os
import subprocess
```
REPLACE:
```
import importlib.util
import io
import json
import logging
import os
import shutil
import subprocess
```

**P-5**

SEARCH:
```
from types import ModuleType
```
REPLACE:
```
from types import ModuleType, SimpleNamespace
```

**P-6** (the new block, appended after the last test)

SEARCH:
```
        assert await asyncio.wait_for(task, WAIT_S) == HostRefusal("host_unavailable", hc._CLOSED)
        assert host.temp_dirs() == [] and _music_threads() == []
    finally:
        await _wind_down(task, closer, gate)
```
REPLACE:
```
        assert await asyncio.wait_for(task, WAIT_S) == HostRefusal("host_unavailable", hc._CLOSED)
        assert host.temp_dirs() == [] and _music_threads() == []
    finally:
        await _wind_down(task, closer, gate)


# --------------------------------------------------------------------------- #
# BF-1035 (#2006): a killed worker that is slow to end
# --------------------------------------------------------------------------- #
class _SlowToEnd:
    """A ``Popen`` stand-in whose process ends ``end_after_s`` seconds of waiting after it is killed.

    The time is modelled, so no test sleeps: ``wait`` returns at once, ending the process when its timeout reaches the
    end and raising ``TimeoutExpired`` when it does not. ``timeouts`` records every wait's timeout.
    """

    pid = 4242

    def __init__(self, end_after_s: float) -> None:
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO()
        self.end_after_s = end_after_s
        self.waited_s = 0.0
        self.timeouts: list[float | None] = []
        self.returncode: int | None = None

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        pass  # the end is modelled by ``wait``

    def wait(self, timeout: float | None = None) -> int:
        self.timeouts.append(timeout)
        if self.returncode is None:
            remaining = self.end_after_s - self.waited_s
            if timeout is not None and timeout < remaining:
                self.waited_s += timeout
                raise subprocess.TimeoutExpired("slow-to-end", timeout)
            self.waited_s = self.end_after_s
            self.returncode = 1  # what Popen.kill() leaves on Windows
        return self.returncode


class _HeldDirectory:
    """``hc.shutil`` and ``hc.time`` for one worker's directory, held the way Windows holds it.

    The directory cannot be removed while ``proc`` has not ended (its stderr file is held), nor by the first
    ``held_after_end`` removals after the end. Pauses are recorded, not slept. Any other path or thread gets the real
    functions.
    """

    def __init__(self, proc: _SlowToEnd, directory: Path, held_after_end: int) -> None:
        self.proc = proc
        self.directory = directory
        self.held_after_end = held_after_end
        self.thread = threading.current_thread()
        self.before_end = 0  # removals tried while the process had not ended
        self.after_end = 0
        self.pauses: list[float] = []

    def rmtree(self, path: Path, ignore_errors: bool = False) -> None:
        if Path(path) != self.directory or threading.current_thread() is not self.thread:
            shutil.rmtree(path, ignore_errors=ignore_errors)
            return
        if self.proc.returncode is None:
            self.before_end += 1
            return
        self.after_end += 1
        if self.after_end > self.held_after_end:
            shutil.rmtree(path)

    def sleep(self, seconds: float) -> None:
        if threading.current_thread() is self.thread:
            self.pauses.append(seconds)
        else:
            time.sleep(seconds)


def _slow_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end_after_s: float, held_after_end: int = 0,
) -> tuple[Any, _SlowToEnd, _HeldDirectory]:
    """A real ``_Worker`` over a ``_SlowToEnd`` process, with a real directory and an open stderr file inside it."""
    directory = tmp_path / "probos-musichost-slow"
    directory.mkdir()
    stderr = (directory / "stderr.log").open("wb")
    proc = _SlowToEnd(end_after_s)
    held = _HeldDirectory(proc, directory, held_after_end)
    monkeypatch.setattr(hc, "shutil", SimpleNamespace(rmtree=held.rmtree))
    monkeypatch.setattr(hc, "time", SimpleNamespace(sleep=held.sleep))
    return hc._Worker(proc, directory, stderr), proc, held  # type: ignore[arg-type]


@pytest.mark.parametrize("end_after_s", [3.0, 9.6])
def test_a_killed_worker_slow_to_end_leaves_no_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, end_after_s: float,
) -> None:
    """``discard``, which both stop paths of #2006 reach, waits for the end and only then removes the directory.

    3.0 s is #2006's double; 9.6 s is the worst end measured from the kill (a 2.0 s wait, then 7.6 s of removal
    retries; churn.py, 2026-12-01). After the end the directory stays held for 37 removals (1.85 s of pauses), just
    over the longest hold measured with the real worker (about 1.8 s, 2026-12-01), so the retries must outlast it.
    """
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    worker, proc, held = _slow_worker(tmp_path, monkeypatch, end_after_s, held_after_end=37)
    worker.discard()
    assert proc.returncode == 1 and held.before_end == 0, "a removal was tried before the process had ended"
    assert held.after_end == 38 and held.pauses == [0.05] * 37
    assert not worker.directory.exists()
    assert _warnings(caplog) == []


def test_a_killed_worker_that_does_not_end_within_the_bound_is_left_with_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Past the 15 s bound the client stops waiting: the 100 retries run, the directory stays, two warnings say why."""
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    worker, proc, held = _slow_worker(tmp_path, monkeypatch, 60.0)
    worker.discard()
    assert proc.timeouts == [15.0]  # one bounded wait: not the 2 s reap, not an unbounded wait
    assert proc.returncode is None and worker.directory.exists()
    assert held.before_end == 100 and held.pauses == [0.05] * 100
    warnings = _warnings(caplog)
    assert len(warnings) == 2, warnings
    assert "(pid 4242) did not end within 15 s" in warnings[0]
    assert "could not be removed" in warnings[1] and str(worker.directory) in warnings[1]
```

**Why each new test fails on the base (read, not run):** at the base `release` calls `wait(timeout=2.0)` (`:269`).
- *Both parametrized cases:* the double's end (3.0 s or 9.6 s) lies past 2.0, so `TimeoutExpired` is swallowed, and all 10 removals run while `returncode is None`. `held.before_end == 10` and `proc.returncode is None` fail the first assert.
- *The bound test:* `proc.timeouts == [2.0]` fails its first assert, and only one warning is logged.

**Why the patches are safe:** `hc.shutil` is used only at `:282` and `:725`, and `hc.time` at runtime only at `:285`. `clock=time.monotonic` (`:423`) is bound when the function is defined. Both are module attributes that monkeypatch restores. The tests construct no `MusicHostClient`, and any other thread or path goes to the real functions.

### Section 3: tracking (`PROGRESS.md`, `DECISIONS.md`) and the ledger

**P-7** (`PROGRESS.md`: a new entry after AD-1378 S1's, before BF-1008 batch H's heading)

SEARCH:
```
**BF-1008 batch H (2026-11-29), #1881 -- desktop/: Node 22.12 or newer declared, electron-builder removed, then get-windows 9.3.0 -> 10.0.0 and electron 30.5.1 -> 45.5.0, each major version alone, then vite 6.4.4 -> 6.4.6 in the lock; #1881 stays open.**
```
REPLACE:
```
**BF-1035 (2026-12-01), #2006 -- the music host client waits for a killed worker to end before it removes the worker's directory.**
- **Change.** `_Worker.release` (`src/probos/audio/expressive/host_client.py`) waits up to 15 s (`_END_WAIT_S`) for a killed worker to end, then retries removing its private directory for at least 5 s (`_REMOVE_TRIES` 10 -> 100, 0.05 s apart). Past the bound it warns, naming the process; the retries still run, and the directory may be left (the existing warning then names it). Before, it waited 2.0 s and retried for about 0.5 s. Under many concurrent process starts and ends, Windows took longer to end a killed process (about 9.6 s at worst, measured). Even after the end it held the real worker's stderr file for up to about 1.8 s. So the directory was left behind, and two of the client's stop tests failed in full gates. New tests model a worker that ends 3.0 s or 9.6 s after its kill and stays held for 37 removals after that, and one that does not end within the bound; none sleeps. The hearing listener's similar loop is left to the AD-1378 lane (DECISIONS). Contract `prompts/bf-1035-host-client-removal-wait.md`.

**BF-1008 batch H (2026-11-29), #1881 -- desktop/: Node 22.12 or newer declared, electron-builder removed, then get-windows 9.3.0 -> 10.0.0 and electron 30.5.1 -> 45.5.0, each major version alone, then vite 6.4.4 -> 6.4.6 in the lock; #1881 stays open.**
```

**P-8** (`DECISIONS.md`: a new section before BF-1008 batch H's)

SEARCH:
```
### BF-1008 batch H -- desktop/: Node 22.12 or newer, electron-builder removed, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, and vite 6.4.6 (2026-11-29, #1881)
```
REPLACE:
```
### BF-1035 -- the music host client waits for a killed worker to end before it removes the worker's directory (2026-12-01, #2006)

- *Scope.* `src/probos/audio/expressive/host_client.py` (`_END_WAIT_S`, `_REMOVE_TRIES` from 10 to 100, `_Worker.release`, the docstrings of `_remove_directory` and `close`) and `tests/test_ad1378_s0_host_client.py`. Contract `prompts/bf-1035-host-client-removal-wait.md`.
- *Wait on the process, then on the removal.* `TerminateProcess` returns before the process has ended, and the worker's stderr file stays held until it has. `Popen.wait` waits on the process handle and returns the moment it ends. So `release` waits up to 15 s, above the worst end measured (about 9.6 s from the kill under 64 concurrent spawners, `churn.py`). Even after the end, the real worker's stderr file stayed held for up to about 1.8 s under 8 spawners, and the first candidate's 10 x 0.05 s retries failed 16 of 30 runs. So the retries run 100 x 0.05 s, at least 5 s (2 s failed 2 of 30 runs; 5 s passed 30 of 30). Rejected:
  - `execution.isolation.remove_workdir`: a blind sleep backoff on the removal, and warnings that name the sandbox.
  - A poll loop.
  - Raising `_REAP_S`: it also sets the reader's reap and patience.
  - One deadline for the wait and the retries: a slow end would spend the hold's budget.
  - Delete sharing on the stderr file: a Windows-only path, and holders other than the worker remain.
  - Removing the directory after `close` returns: it needs its own lifecycle.
- *Cost.* Only when a killed worker is slow to end, or its directory stays held. When the worker's output pipe closes, `close` blocks up to about 26 s instead of 8.5 s; shutdown calls it on the event loop. If the reader was still queued, it is 22 s instead of 4.5 s. If the worker never ends, the directory may be left, and the warnings name the process and the directory. When the pipe stays open, `close` reaches its final `executor.shutdown(wait=True)` after up to about 28 s instead of 10.5 s. That join then waits for the reader with no bound, before and after this change. The join is pre-existing, not changed here, and recorded on #1968 and #2006. A directory held by something other than the worker costs about 5 s instead of 0.5 s before the warning.
- *The hearing listener is not changed.* `listener.py` retries the same way after a 2 x 2.0 s reap, about 4.5 s, also under the 9.6 s measured. Its `_release` is also called on the event loop (`listener.py:263`), so a longer wait there needs that call moved off the loop first. That is a change to the AD-1378 lane's module, which its open branch is editing, and no gate has failed on it. It is offered to that lane on #2006 and #1935.
- *Reversal.* Revert the commit.

### BF-1008 batch H -- desktop/: Node 22.12 or newer, electron-builder removed, then get-windows 10.0.0 and electron 45.5.0, one major version per slice, and vite 6.4.6 (2026-11-29, #1881)
```

**The AD ledger pair** is regenerated, never hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`; then the same with `--check` (exit 0); then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move, all derived (amended in round 1, F4): the snapshot's `captured_at`, `head` and `subject_count`, and the report's `git log` row that repeats them; the `PROGRESS.md:<line>` references below P-7, shifted by its three lines (the two `head-shaped line yielded no AD/BF token` diagnostics, 1949 and 1955, become 1952 and 1958); and, because the generator counts P-8's DECISIONS heading as shipped evidence for BF-1035, the report's BF ceiling row (`BF-1031 | BF-1032 | BF-1031` becomes `BF-1035 | BF-1036 | BF-1035`), the BF `shipped` count (648 to 649) and shipped list (`1035` appended), and the BF unaccounted list (373 to 376: `1032-1034` appended). None is hand-edited. Anything else is a hard stop. `docs/development/roadmap.md`: none (no BF-103x row exists there; precedent).

## 6. Tests (named) and the focused command

| Test | Property | Kills (at least) |
|---|---|---|
| `test_a_killed_worker_slow_to_end_leaves_no_directory[3.0]` | a worker ending 3.0 s after its kill leaves no directory; nothing is removed before the end; the retries outlast a hold of 37 removals after it | M1, M4, M6a, M6c, M7, M9, M10 |
| `test_a_killed_worker_slow_to_end_leaves_no_directory[9.6]` | the same at the worst end measured | M1, M2, M4, M6a, M6c, M7, M9, M10 |
| `test_a_killed_worker_that_does_not_end_within_the_bound_is_left_with_a_warning` | one wait of exactly 15 s; then 100 retries 0.05 s apart; the directory stays; two warnings, pid and path | M1 to M8 (with M6a and M6b), M11, M12 |

The two tests of #2006 (`:1264`, `:1292`) stay as they are. Their proof under load is section 8.

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1378_s0_host_client.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s1_hearing_tool.py tests/test_ad1346_admission_file_write_census.py -q -n 0 -p no:randomly
```
Expected: all pass; `tests/test_ad1378_s0_host_client.py` collects 78. The synth and hearing tool files are the client's other test consumers (`MusicHostClient(` at `test_ad1378_s0_synth_tool.py:684,999,1184`, `test_ad1378_s1_hearing_tool.py:977`). The census pins `rmtree` and `open` counts per source file (`test_ad1346_admission_file_write_census.py:170-176`); this slice adds neither, so its numbers stay. After P-7 and P-8, also `tests/test_ad1184_ad_ledger.py` (section 5, Section 3).

## 7. Mutation rows

Not run by the Architect. Mutate `src/probos/audio/expressive/host_client.py` in place (keep a `.mutbak`), run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1378_s0_host_client.py -k "slow_to_end or within_the_bound" -q -n 0 -p no:randomly`, and restore. Record the sha256 of `host_client.py` and of the test file first; that is the one campaign of record. Round 2 changes a constant in `host_client.py` and three numbers in the test file. The round-1 campaign is superseded, and the whole table reruns once as the new campaign of record. A repair round that changes either file reruns the rows that touch it. A change confined to docstrings and comments, proven by comparing each file's AST with docstrings removed, touches no row and reruns none. Each row is killed by at least the named tests.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| BF1035-M0 | none | all three pass |
| BF1035-M1 | `_END_WAIT_S = 15.0` becomes `_END_WAIT_S = 2.0` (the old budget) | both `slow_to_end` cases (`before_end == 10`); `within_the_bound` (`timeouts == [2.0]`) |
| BF1035-M2 | `_END_WAIT_S = 15.0` becomes `_END_WAIT_S = 9.0` (under the worst end measured) | `slow_to_end[9.6]`; `within_the_bound` |
| BF1035-M3 | `_END_WAIT_S = 15.0` becomes `_END_WAIT_S = 30.0` | `within_the_bound` (`timeouts == [30.0]`, warning text) |
| BF1035-M4 | in `release`, `timeout=_END_WAIT_S` becomes `timeout=_REAP_S` (the base's shape) | both `slow_to_end` cases; `within_the_bound` |
| BF1035-M5 | in `release`, `self.proc.wait(timeout=_END_WAIT_S)` becomes `self.proc.wait()` (unbounded) | `within_the_bound` (`timeouts == [None]`; the double ends at 60 s, so the directory goes and no warning is logged) |
| BF1035-M6a | `_REMOVE_TRIES = 100` becomes `_REMOVE_TRIES = 10` (the first candidate's budget, which failed section 8) | both `slow_to_end` cases (`after_end == 10`, directory left); `within_the_bound` (`before_end == 10`) |
| BF1035-M6b | `_REMOVE_TRIES = 100` becomes `_REMOVE_TRIES = 200` | `within_the_bound` (`before_end == 200`) |
| BF1035-M6c | `_REMOVE_TRIES = 100` becomes `_REMOVE_TRIES = 37` (one try short of the modelled hold of 1.85 s, just over the 1.8 s measured) | both `slow_to_end` cases (`after_end == 37`, directory left, a warning) |
| BF1035-M7 | `_REMOVE_PAUSE_S = 0.05` becomes `_REMOVE_PAUSE_S = 0.0` | both `slow_to_end` cases (`pauses == [0.0] * 37`); `within_the_bound` |
| BF1035-M8 | the new `logger.warning(... did not end within ...)` call becomes `pass` | `within_the_bound` (one warning, not two) |
| BF1035-M9 | in `release`, move `self._remove_directory()` before the `try:` that waits | both `slow_to_end` cases (`before_end > 0`) |
| BF1035-M10 | delete the final `self._remove_directory()` call in `release` | both `slow_to_end` cases (directory left) |
| BF1035-M11 | delete the `could not be removed` warning (`_remove_directory`'s last line) | `within_the_bound` |
| BF1035-M12 | the `except subprocess.TimeoutExpired:` body becomes `raise` | `within_the_bound` (raises out of `discard`) |
| BF1035-C1 (control) | M4 together with the test's `[3.0, 9.6]` changed to `[1.5, 1.5]` | **the two `slow_to_end` cases are expected to survive; `within_the_bound` fails** (amended in round 1: it pins the 15 s bound, `proc.timeouts == [15.0]` at the test file's `:1434`, whatever the parameters). With an end inside 2.0 s the base's shape passes the `slow_to_end` cases, so the double's delay above `_REAP_S` is what makes them discriminate. Restore both after. |

## 8. The proof under load (the orchestrator runs it)

**When:** on the frozen candidate head, after the Diff Reviewer's last round and before the broad gate. Not while any gate or the nightly holds the gate lock, and not near 01:00 local. It writes nothing into the worktree (`-p no:cacheprovider`; `__pycache__` is ignored), so `git status --porcelain` stays empty.

**Commands** (PowerShell, from the batch worktree's root; `churn.py` is the copy kept at `D:\ProbOS\logs\evidence\bf-1035\churn.py`; the load is the one in `real-tests-under-churn.txt`: 4 processes x 2 threads = 8 spawners, TEMP on `G:`):
```powershell
$wt  = (Get-Location).Path
$py  = 'D:\ProbOS\.venv\Scripts\python.exe'
$ev  = 'D:\ProbOS\logs\evidence\bf-1035'
$out = Join-Path $ev 'after-repair-2'
New-Item -ItemType Directory -Force $out, 'G:\tmp\bf1035-temp' | Out-Null
git rev-parse HEAD | Set-Content (Join-Path $out 'head.txt')
$churn = 1..4 | ForEach-Object {
  Start-Process -FilePath $py -ArgumentList '-I', (Join-Path $ev 'churn.py'), "G:\tmp\churn\after2-$_", '1500', '2' `
    -RedirectStandardOutput (Join-Path $out "churn-$_.json") -RedirectStandardError (Join-Path $out "churn-$_.err") -PassThru -NoNewWindow
}
Start-Sleep -Seconds 5
$env:TEMP = 'G:\tmp\bf1035-temp'; $env:TMP = $env:TEMP; $env:PYTHONPATH = Join-Path $wt 'src'
$rows = foreach ($i in 1..30) {
  $log = Join-Path $out ('iter-{0:d2}.txt' -f $i)
  & $py -m pytest tests/test_ad1378_s0_host_client.py -k "close_while" -q -n 0 -p no:randomly -p no:cacheprovider --tb=line *> $log
  [pscustomobject]@{ iteration = $i; exit = $LASTEXITCODE; churn_alive = @($churn | Where-Object { -not $_.HasExited }).Count; at = (Get-Date).ToUniversalTime().ToString('o') }
}
$rows | ConvertTo-Json | Set-Content (Join-Path $out 'iterations.json')
$churn | Wait-Process
```
`-k "close_while"` selects exactly the two tests of #2006, as in the original reproduction (each iteration runs both).

**Accept, all four:**
1. `iterations.json` has 30 rows, and every `exit` is 0 (30 in a row; before the repair, 11 of 20 runs failed under this load, and the first candidate, `_REMOVE_TRIES = 10`, failed 16 of 30).
2. Every row's `churn_alive` is 4, so the load ran through every iteration.
3. Each `churn-<n>.json` holds one JSON line with `samples` > 0, and the four `wait_over_500ms` values sum above 0, so the load did slow process ends (before: 98 of 480 at this load).
4. For information only: the number of `iter-*.txt` holding `did not end within` (expected 0; the worst end at this load was 1.28 s).

**A failure means:**
- A failing `exit` whose log shows the `temp_dirs() == []` assert and `did not end within 15 s`: the bound does not hold on this host at this load. **Hard stop for the Architect**, with the log and the churn lines.
- The same assert without that warning: a directory stayed held after its process had ended for longer than the 5 s of retries. The first candidate's 0.5 s failed this way, 16 of 30; the longest hold measured is about 1.8 s. **Hard stop for the Architect**, with the log, the churn lines and the hold times from `diag_holders.py`, applied in a scratch worktree (never on the candidate). BF-1035 then leaves batch B2b, and the night does not run with it.
- Any other failure text: normal triage, not this mechanism. Read the recorded failure line before adopting any cause.
- A `churn_alive` below 4: the proof is void, not failed. Rerun it with a longer churn duration.

**Evidence:** `D:\ProbOS\logs\evidence\bf-1035\after-repair-2\` (`head.txt`, `iterations.json`, `iter-01.txt` to `iter-30.txt`, `churn-1.json` to `churn-4.json` and their `.err`). It sits beside the before-repair evidence and beside `after-repair\`, the first candidate's failed run (16 of 30, kept). The orchestrator posts the counts and the four churn lines on #2006.

**What the proof shows and does not show (amended 2026-12-01).** It shows the two tests of #2006, with the real worker, passing 30 runs in a row under 8 concurrent spawners. Its churn child (`python -I -c`, 20 KB to stderr, then sleep) is lighter than the real worker, which imports the worker module. So the churn lines' `exited_but_held_over_500ms` measure the light child's hold after the end, which was 0, and say nothing about the real worker's, which reached about 1.8 s (`diag-holders.log`). The proof does not show the real worker's hold at 64 spawners. Nor does it show a worker that takes seconds to end: E3, with a 2 s wait, passed 30 of 30, so this load rarely produces one. The experiments E1 to E3 (`experiments\`) are supporting evidence, not the proof: they pin no head or tree and record no `churn_alive`. `diag_holders.py` stays in the evidence directory as the triage tool for this failure shape and is not added to the repository.

## 9. Gate and completion

1. **Broad gate: batch B2b's live night** (`prompts/ad-1391-s4b-nightly-run-stage.md` section 8 step 1; label `nightly-<run_id>`, flagged), after section 8 here passed and section 10 is committed. Workers only by that section's commit-charge thresholds; avoiding this issue's tests is not a reason for a lower count. No separate `bf-1035` gate: the flag changes only the mode of the marked nodes, and neither file of this repair is among them.
2. **What the orchestrator measures after the gate**, from its artefacts:
   - (a) the receipt, green;
   - (b) both nodes of #2006 listed in the run's `<stem>.passed.jsonl`;
   - (c) in the gate's log, the number of `AD-1378: the music host's directory` ... `could not be removed` lines and of `did not end within` lines. Expected 0 and 0. A nonzero count with (b) holding is reported on #2006 as information, not a stop.
   The run counts toward #1967's window under its rule.
3. **Push** batch B2b's one PR, body `Refs #1968` and `Refs #2006` (no release words in its title, body or commits; section header).
4. **After the merge**, the orchestrator:
   - comments on #2006 with the merge commit, section 8's counts and the gate's (b) and (c);
   - comments on #1935 (and #2006) with the listener item (section 2, *The listener*): its budget is about 4.5 s against the 9.6 s measured, and its repair needs `listener.py:263`'s `_release` moved off the event loop first;
   - files a new issue for the listener item if the lane does not take it on #1935. Filing it is in the envelope (a found defect in another lane's module).
   - records the pre-existing join in `close` that has no bound (section 2: `executor.shutdown(wait=True)` waits for a reader blocked on a pipe that stays open; P2, injected-only, not a regression of this slice) as an unticked item in #1968's status comment and on #2006; its repair is separate work.
   - closes #2006 after the merge, with the record and these measurements linked (section 10 landed in the same PR); the PR's text closes nothing.

## 10. The record: this item's second commit (the orchestrator applies it; no redraft)

**Decision (amended 2026-12-01, batch B2b): this item's second commit, before the batch gate.** The reasons below for a follow-up no longer hold, because the record is on this branch at a known blob (header) and the Builder's commit exists before the gate. Kept for the history:
- The record file holds the two #2006 entries only from B2b on, so its blob at this slice's base is unknown, and a section against it could not be pinned.
- The commit to name exists only once the Builder has committed.
- The class does not change the reopen rule (`watch.rule` reopens #1967 for any listed test, whatever its class), so the time between the merge and the edit changes no watch outcome.
- Precedent: the record's own rule has "the next pull request that lands this record" write `after_commit`.

It lands as its own commit in batch B2b, after the Builder's commit and before the batch gate, subject `the flake record names the repair of #2006's two tests (Refs #2006)` (no `BF-` token in the subject, as for commit 1; the body names BF-1035).

**Placeholders:**
- `<R8>`: the first 8 hex of BF-1035's commit 1 (the repair) on the batch branch, captured with `git rev-parse --short=8 HEAD` immediately after that commit is made (amended in round 1, F3). Its subject carries no `BF-` token (section 3 step 4), so no `--grep` on the subject finds it. The PR merges with a merge commit (never squash or rebase the branch), so the id holds on `main`.
- `<D>`: the follow-up's date (YYYY-MM-DD).

**Against the record at C2** (blob `b5bf2e52`, header): its lines 3, 253-259 and 282-288 are the SEARCH texts. If any SEARCH does not match once, stop and ask the Architect; do not adapt the hunks.

**R-1** (the queued-reader entry; JSON as the writer formats it: `json.dumps(record, indent=2, ensure_ascii=False)`)

SEARCH:
```
      "nodeid": "tests/test_ad1378_s0_host_client.py::test_close_while_the_reader_is_still_queued_leaves_nothing_running",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 2006,
      "mechanism": "The music host client (src/probos/audio/expressive/host_client.py, AD-1378 S0) gives a killed worker 2.0 s to end (_REAP_S, line 269) and then retries removing its private directory 10 times, 0.05 s apart (lines 279-286). Under many concurrent process starts and ends Windows takes longer, the directory stays and nothing removes it later, so the test's assert that no directory is left fails (its assert at line 1315; the log shows 'the music host did not exit when asked (TimeoutError)' and then 'could not be removed'). Seen once at 8 workers on tree 8a3c78ed (the other two runs of that tree passed it); reproduced without any change of that tree: the real tests failed in 11 of 20 runs beside 8 concurrent process spawners and in none of 10 runs alone. The same retry loop is in src/probos/audio/hearing/listener.py (lines 112-121). Filed as #2006; the repair direction is to wait for the process to end, up to a bound above the 7.6 s worst case measured, before the removal retries.",
```
REPLACE:
```
      "nodeid": "tests/test_ad1378_s0_host_client.py::test_close_while_the_reader_is_still_queued_leaves_nothing_running",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "<R8>"
      ],
      "issue": 2006,
      "mechanism": "The music host client (src/probos/audio/expressive/host_client.py, AD-1378 S0) gives a killed worker 2.0 s to end (_REAP_S, line 269) and then retries removing its private directory 10 times, 0.05 s apart (lines 279-286). Under many concurrent process starts and ends Windows takes longer, the directory stays and nothing removes it later, so the test's assert that no directory is left fails (its assert at line 1315; the log shows 'the music host did not exit when asked (TimeoutError)' and then 'could not be removed'). Seen once at 8 workers on tree 8a3c78ed (the other two runs of that tree passed it); reproduced without any change of that tree: the real tests failed in 11 of 20 runs beside 8 concurrent process spawners and in none of 10 runs alone. The same retry loop is in src/probos/audio/hearing/listener.py (lines 112-121). Filed as #2006. <R8> (BF-1035) waits up to 15 s for the killed worker to end, then retries the removal for at least 5 s (the real worker's stderr file stayed held up to about 1.8 s after it had ended); the two tests then passed 30 runs in a row beside 8 concurrent process spawners.",
```

**R-2** (the spawn entry)

SEARCH:
```
      "nodeid": "tests/test_ad1378_s0_host_client.py::test_close_while_the_worker_is_being_spawned_leaves_nothing_running",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 2006,
      "mechanism": "The music host client (src/probos/audio/expressive/host_client.py, AD-1378 S0) gives a killed worker 2.0 s to end (_REAP_S, line 269) and then retries removing its private directory 10 times, 0.05 s apart (lines 279-286). Under many concurrent process starts and ends Windows takes longer, the directory stays and nothing removes it later, so the test's assert that no directory is left fails (its assert at line 1286: the worker had ended, poll() was 1, and its directory was still there). Seen once at 8 workers on tree 8a3c78ed (the other two runs of that tree passed it); reproduced without any change of that tree: the real tests failed in 11 of 20 runs beside 8 concurrent process spawners and in none of 10 runs alone. The same retry loop is in src/probos/audio/hearing/listener.py (lines 112-121). Filed as #2006; the repair direction is to wait for the process to end, up to a bound above the 7.6 s worst case measured, before the removal retries.",
```
REPLACE:
```
      "nodeid": "tests/test_ad1378_s0_host_client.py::test_close_while_the_worker_is_being_spawned_leaves_nothing_running",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "<R8>"
      ],
      "issue": 2006,
      "mechanism": "The music host client (src/probos/audio/expressive/host_client.py, AD-1378 S0) gives a killed worker 2.0 s to end (_REAP_S, line 269) and then retries removing its private directory 10 times, 0.05 s apart (lines 279-286). Under many concurrent process starts and ends Windows takes longer, the directory stays and nothing removes it later, so the test's assert that no directory is left fails (its assert at line 1286: the worker had ended, poll() was 1, and its directory was still there). Seen once at 8 workers on tree 8a3c78ed (the other two runs of that tree passed it); reproduced without any change of that tree: the real tests failed in 11 of 20 runs beside 8 concurrent process spawners and in none of 10 runs alone. The same retry loop is in src/probos/audio/hearing/listener.py (lines 112-121). Filed as #2006. <R8> (BF-1035) waits up to 15 s for the killed worker to end, then retries the removal for at least 5 s (the real worker's stderr file stayed held up to about 1.8 s after it had ended); the two tests then passed 30 runs in a row beside 8 concurrent process spawners.",
```

**R-3** (only if `<D>` is not the date already there)

SEARCH:
```
  "last_reviewed": "2026-12-01",
```
REPLACE:
```
  "last_reviewed": "<D>",
```

**What else, and what not:**
- **`watch.after_commit`: unchanged**, with one exception. The window counts from the last #1967 repair, and BF-1035 repairs #2006's entries. The exception: `after_commit` is `null` when the follow-up is drafted *because one of these two nodes reopened #1967*. BF-1035 is then the repair of that reopen, so set it to BF-1035's **merge commit** on `main`, in full (40 hex; `_OBJECT_ID` at `scripts/gate_flake_record.py:45` refuses a short id).
- **Validity:**
  - class A with `marked: false` implies `fixed` (`expected_status`; `gate_flake_record.py:146-151`);
  - class A needs a non-empty `repaired_by` (`:158-159`);
  - one string per item (`:156-157`).
- **The pin in `tests/test_bf1030_flake_record.py`:** the committed-record test (`:336-346`) pins the entry and evidence counts and the format. R-1 to R-3 add no entry and no pair, so whatever B2b sets there stays; no test edit.
- **Checks before that commit:** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py -q -n 0`.
- **Ledger:** no `PROGRESS.md` or `DECISIONS.md` hunk, so no ledger step.
- **#2006** closes after batch B2b's PR merges, with the record linked (section 9 step 4).

## 11. Diff Reviewer: properties to verify

- **(a) Removal follows the end.** In `release`, the directory removal starts only after `self.proc.wait(timeout=_END_WAIT_S)` has returned or timed out. The wait is one bounded call, `_END_WAIT_S = 15.0`. `_REAP_S` and its uses at `_reap` and `_retire` are unchanged.
- **(a2) The removal budget.** `_REMOVE_TRIES = 100`, `_REMOVE_PAUSE_S = 0.05` and `_remove_directory`'s loop and warning text are otherwise unchanged; 5 s covers the 1.8 s hold measured after the end (section 2).
- **(b) The bound's failure path degrades.** A timeout is caught and logs one warning with the pid and the bound. The streams are still closed, and the removal retries still run. Past them, the existing warning names the directory. `release` raises nothing new, and the `_released` guard is unchanged.
- **(c) No new effect.** No import, no new `rmtree`, `open` or `unlink` call in `host_client.py`, so the file-write census holds. `listener.py` and `startup/shutdown.py` are untouched; commit 1 leaves the flake record untouched, and only section 10's second commit edits it.
- **(d) The tests.** Each new test fails at the base (section 5, *Why each new test fails*). They sleep nowhere. The patches replace only `hc.shutil` and `hc.time`, are restored by monkeypatch, and hand any other path or thread to the real functions. The two tests of #2006 are unchanged.
- **(e) The stated cost is right.** `close`'s docstring and DECISIONS give the bounded waits on the EOF path: about 26 s against 8.5 s, and 22 s against 4.5 s with a queued reader. They say that, when the pipe stays open, `close` reaches the final `executor.shutdown(wait=True)` after about 28 s and that join has no bound, before and after (section 2). Check against `:563`, `:865-866`, `:875`, `:878` and `:344-352`. The join itself is pre-existing and out of scope (section 9 step 4).

Consumers that must accept it: `startup/shutdown.py::_close_music_host` (synchronous, on the event loop), the reader thread (`_finish`), `_launch`'s closed branch, the client's other test files (section 6), and the speech lane's branch, which merges `main` later.

## 12. What this does NOT change

- `hearing/listener.py` (section 2).
- `_reap`, `_retire`'s 6 s reader patience (`:875`) and its `reader did not stop in time` warning. Under a slow end that warning can appear while the reader is still inside `release`; `close` then joins the reader through `executor.shutdown(wait=True)` (`:563`), so nothing is left running; if the worker's output pipe stays open, that join has no bound, before and after this change (section 2).
- `SHUTDOWN_WAIT_S`, the restart budget, the protocol and the worker script.
- `startup/shutdown.py` (calling `close` off the loop is deferred, section 16).
- `execution/isolation.py`.
- The flake record in commit 1 (section 10 edits it in this item's second commit, in the same PR).
- Any standing order or configuration.

## 13. Acceptance criteria

1. P-1 to P-8 each match once on batch B2b's branch at C2 (section 3 step 1); the ledger regenerates with `--check` exit 0 and `tests/test_ad1184_ad_ledger.py` passes.
2. The focused command passes; the host client file collects 78.
3. BF1035-M1 to M12 (with M6a, M6b and M6c) are killed in one campaign run on the round-2 files (section 7). Under C1, the two `slow_to_end` cases survive and `within_the_bound` fails. A later repair confined to docstrings and comments reruns no row (section 7).
4. Section 8's proof accepts: 30 of 30, the load alive throughout, and the load measured.
5. Batch B2b's live night is green and accepted (S4b2 section 8), and section 9 step 2's measurements are reported.
6. Section 11's properties hold.
7. Section 10 is applied as this item's second commit, after commit 1 and before batch B2b's gate, and its delta is reviewed (section 3 step 7).
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-12-01, at `172546e0`)

| Claim | Command | Hit |
|---|---|---|
| blobs, tree, line endings | `git rev-parse HEAD HEAD^{tree} HEAD:<file>`; `git ls-files --eol` | as in the header; all `i/lf w/crlf` |
| the constants | grep `_REAP_S\|_REMOVE` in `host_client.py` | `:58` `_REAP_S = 2.0`, `:59` `_REMOVE_TRIES = 10`, `:60` `_REMOVE_PAUSE_S = 0.05` |
| `_REAP_S`'s other uses | same grep | `:346`, `:350` (`_reap`), `:875` (`reader.result(timeout=_REAP_S * 3)`) |
| `release` and `_remove_directory` | read `:248-286` | kill if running `:263-267`; `wait(timeout=_REAP_S)` `:269`; `TimeoutExpired: pass` `:270-271`; closes `:272-276`; retries `:281-285`; warning `:286` |
| who calls `release` and `discard` | grep `release\(\|discard\(` | `release`: `:255` (discard), `:342` (`_finish`), `:878` (`_retire`); `discard`: `:735` (`_launch`), `:872` (`_retire`) |
| the directory's creation and other removal | read `:708-728` | `mkdtemp(prefix="probos-musichost-")` `:711`; `stderr.log` `:713`; `rmtree` `:725` on a failed launch |
| `close` and `_retire` | read `:541-564`, `:859-878` | docstring `:545`; `_retire` `:557`; `executor.shutdown(wait=True, ...)` `:563`; `SHUTDOWN_WAIT_S` waits `:865-866`; warning `:868`; reader patience `:875` |
| `_reap` | read `:344-352` | two `wait(timeout=_REAP_S)` with a kill between |
| `close` on the event loop | grep `music_host` in `startup/shutdown.py`; grep `^async def \|^def ` | `_close_music_host` `:127-139` calls `client.close()` `:137`; called `:1703` inside `async def shutdown` `:908` |
| the shutdown budget | read `__main__.py:1059-1066` | `await asyncio.wait_for(runtime.stop(), timeout=10)` |
| `Popen.wait` on Windows | grep `WaitForSingleObject` in the venv interpreter's `Lib/subprocess.py` (home from `D:\ProbOS\.venv\pyvenv.cfg`) | `:1582-1590`, `_winapi.WaitForSingleObject(self._handle, timeout_millis)` |
| the two tests of #2006 | read `tests/test_ad1378_s0_host_client.py:1263-1317` | spawn test asserts `:1286`; queued test asserts `:1315` |
| the harness | read `:257-351`, `:366-384` | `temp_dirs` `:336-337`; `host` fixture closes every client `:345-350`; `_warnings` `:383-384` |
| tests that patch `_REAP_S` | grep `_REAP_S` in `tests/` | `:967` (0.2), `:1033` (20.0); none elsewhere |
| the census | read `test_ad1346_admission_file_write_census.py:164-176`; `tests/fixtures/ad1346_file_write_census.py:206` | rmtree and open counted per file; host client "rmtree +2, open +1" |
| the listener | read `listener.py:54-56`, `:112-172`, `:243-335` | same retry loop `:112-121`; `_release` `:151-172` reaps via `_reap` `:164`; `_release` on the loop `:263` inside `async def _listen` `:256`; `close` removes without a wait `:243-254` |
| the speech lane's branch | `git branch --list feat/ad-1378-s2-lesson-loop-20261129 -v`; `git diff HEAD feat/ad-1378-s2-lesson-loop-20261129 -- <both files>` | tip `74317502`; hunks named in section 2; none at `host_client.py:58-60`, `:257-277`, `:545` |
| `remove_workdir` | read `isolation.py:371-423` | 8 attempts, 0.2 s to 2.0 s backoff, sandbox warnings; alias `:423` |
| `audio -> execution` already imported | read `host_client.py:41` | `from probos.execution.command_env import trusted_command_env` |
| the record's rules | read `scripts/gate_flake_record.py:38-46`, `:135-188`; `tests/test_bf1030_flake_record.py:336-346` | `STATUSES`, `CLASSES`, `_OBJECT_ID` 40 or 64 hex; implied status; `repaired_by` for A and C; counts and format pinned |
| tracker anchors | count `^\*\*BF-1008 batch H (2026-11-29)` in `PROGRESS.md` and `^### BF-1008 batch H -- desktop` in `DECISIONS.md` | 1 and 1 (`PROGRESS.md:10`, `DECISIONS.md:25`) |
| file's collected count | `family-rate.txt` | `file passed= 75` in every full gate that collected it |

**Each SEARCH occurs exactly once at the base:**
- P-1: `^_REAP_S = 2.0` matches `host_client.py:58` only, and the three lines are contiguous (`:58-60`).
- P-2: `def release(self) -> None:` matches `:257` only. The block's `self.proc.wait(timeout=_REAP_S)` line (12 spaces, no `return`) is `:269`; `:346` and `:350` start with `return`.
- P-3: `Synchronous (it blocks for about that long)` matches `:545` only.
- P-4: `^import importlib\.util` matches `:17`, and `:17-21` is the block.
- P-5: `^from types import ModuleType` matches `:28` only.
- P-6: `_wind_down(task, closer, gate)` matches `:1317` only, the file's last line (1317 lines). The block's first line also occurs at `:1285`, but the four-line block is unique.
- P-7 and P-8: the anchor counts above.
- R-1 and R-2: each nodeid occurs once in the candidate (`:253`, `:282`). R-3: `"last_reviewed"` at `:3`.

## 15. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| nothing removes a left directory later | grep `rmtree` in `host_client.py` | `:282`, `:725` | yes |
| no test pins the retry constants, the warning text or `_END_WAIT_S` | grep `_REAP_S\|_REMOVE_TRIES\|_REMOVE_PAUSE_S\|_remove_directory\|could not be removed\|_END_WAIT_S` in `tests/` | `_REAP_S` at `:967`, `:1033`; the census fixture's prose at `ad1346_file_write_census.py:206`; the listener census comment `test_ad1346_admission_file_write_census.py:173`; unrelated `_remove_directory_link` helpers | yes |
| `_END_WAIT_S` and the new warning do not exist yet | grep `_END_WAIT_S\|did not end within` in `host_client.py` | none | yes |
| no other test constructs a `_Worker` | grep `_Worker\(\|hc\._Worker` in `tests/` | only `monkeypatch.setattr(hc._Worker, ...)` in this file; other `_Worker()` hits are unrelated classes in `test_ad1192_*`, `test_ad1327_*` | yes |
| the test file has no `shutil`, `io` or `SimpleNamespace` yet | grep `shutil\|\bio\b\|SimpleNamespace` in the test file | none | yes |
| the architecture page states no wait | grep `blocks\|_REAP_S\|release` in `docs/architecture/expressive-output.md` | none | yes |
| no listener test is in the record | grep `s1_listener\|hearing` in the candidate record | 2, both in the #2006 mechanism texts | yes |
| the roadmap has no BF-103x rows | grep `BF-103[0-5]` in `docs/development/roadmap.md` | none | yes |
| the speech branch does not edit the host client test | `git diff --stat HEAD feat/ad-1378-s2-lesson-loop-20261129 -- <src files> tests/test_ad1378_s0_host_client.py tests/test_ad1378_s1_listener.py` | two src files only | yes |

**Not verified:**
- that the tests pass, that the rows die and that C1 survives (no pytest in a drafting call);
- section 8's proof;
- that `main` still merges pull requests with merge commits (section 10's `<R8>`). This rests on `PROGRESS.md:22`, where the S1b2 probe replays first-parent `Merge pull request #` merges; `git log` was not run for it here;
- B2b's landed record text (section 10 stops if it differs).

`scripts/ad_ceiling.py` was not run: no number is allocated here (BF-1035 is in #2006's title).

**Round 2 verified (2026-12-01, candidate tree `ed1a3bc9` on C0g `73288fdd`, Read and Grep):**
- `host_client.py:62-64`: `_END_WAIT_S = 15.0`, `_REMOVE_TRIES = 10`, `_REMOVE_PAUSE_S = 0.05`.
- `:264-265`: `release`'s BF-1035 docstring.
- `:291`: `_remove_directory`'s docstring; `:292-297`: its loop and warning.
- `:556-557`: `close`'s docstring.
- Test file: `:1409` the parametrize, `:1419` `held_after_end=2`, `:1422` the `after_end == 3` assert, `:1436` the `before_end == 10` assert.
- `experiments\e1-tries100\` holds only `churn-*` and `iter-*` files: no `head.txt` and no `iterations.json`.

Not verified by the Architect: the proof counts, `diag-holders.log` and E1 to E3 (the orchestrator's first-hand report).

## 16. Prior Art and Blind Spots

**Prior art** (searched 2026-12-01, one search):
- **Absorbed: Microsoft's `TerminateProcess` documentation.** Termination is asynchronous: the call starts it and returns, and a caller that must be sure waits on the process handle ([learn.microsoft.com](https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess)).
- **Absorbed: Raymond Chen, "Why can't I delete a file immediately after terminating the process that has the file open?"** (The Old New Thing, 2012-03-29). The handle is signalled only when termination is complete, the prescribed fix is a bounded `WaitForSingleObject` before the delete, and an expired wait must be handled because the file may still be open ([devblogs.microsoft.com](https://devblogs.microsoft.com/oldnewthing/20120329-00/?p=7973)). This slice is that pattern, with the expired wait leaving the directory and warning.
- **Absorbed (round 2): a Go issue on files still locked after the handle was signalled** ([golang.org/issue/25965](https://golang.org/issue/25965)). Section 8's first run confirmed it for the real worker: holds up to about 1.8 s after `Popen.wait` returned. The churn measurement that seemed to contradict it used a lighter child. The removal retries now cover it, at least 5 s.
- **Absorbed in part (round 2): CPython's `test.support.os_helper._waitfor`** ([os_helper.py](https://github.com/python/cpython/blob/main/Lib/test/support/os_helper.py)). On Windows it polls for a removed path with a backoff from 1 ms, about 1 s in total, then warns "delete still pending". Its pattern, retry and then warn, is ours. Its 1 s budget is not, because the hold measured here reached about 1.8 s.
- `docs/research/reference-projects.md` (checked 2026-12-01): no listed project concerns Windows process teardown. No row was examined or updated.
- Internal: `execution/isolation.py`'s BF-788 and BF-840 budget (section 2, rejected for this cause).

**Blind spots:**
1. **Shutdown on the event loop.** `close` grows from about 8.5 s to about 26 s when a killed worker never ends but its output pipe closes, for example a plug-in stuck in an audio driver call. When the pipe stays open, the executor join after it has no bound, before and after this change (section 2). That case already overruns `runtime.stop()`'s 10 s budget today. *Considered, deferred:* `_close_music_host` through `asyncio.to_thread`. It changes the shutdown order for every lane and is not needed to settle #2006.
2. **Executor threads.** A reader inside a slow `release` holds one of the two `probos-music` threads for up to about 20 s. A respawn's `_start` uses the other and returns after writing the hello (`:688-692`), so the new reader waits at most that long, inside the 90 s hello.
3. **The misleading reader warning** (section 12): benign, and logged beside the new warning, which names the real cause.
4. **Other platforms.** `Popen.kill` is `SIGKILL` and an open file does not block removal, so the wait returns at once and behaviour is unchanged.
5. **The listener** carries the same exposure until its lane repairs it (section 2; the orchestrator offers it, section 9).
6. **The double models the end by time spent waiting, not by wall clock.** It proves the order and the bound. The real-time half is section 8, not a unit test, by design.
7. **A directory held by something other than the worker** (a scanner, an Explorer window) now costs about 5 s per release instead of 0.5 s before the warning (round 2). It is accepted: it happens only on a removal that would have failed anyway.

## 17. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `172546e0`. Not run: pytest, the mutation rows, section 8, any script.
- **Round 1 (2026-12-01, Diff Reviewer `gpt-6.1-sol`): BLOCKED, four text findings.** Candidate tree `ed1a3bc9` on C0g `73288fdd`. Focused check: 330 passed. Properties (a) to (d) held. M1 to M12 were all killed; under C1 only the `slow_to_end` cases survived.
  - F1 (P2): the cost read as a general maximum; the join that has no bound when the pipe stays open was not stated.
  - F2 (P3): "left" should read "may be left".
  - F3 (P3): the `<R8>` lookup by `--grep` could not match.
  - F4 (P3): the ledger allowance omitted the derived BF moves.
  - The text repairs, B120 to B142, were not applied because section 8 then failed.
- **Section 8, first run (2026-12-01): NOT ACCEPTED, 16 of 30** (base: 11 of 20). Every failure had `poll()` = 1 and no `did not end within`, with the load alive throughout. A diagnostic found the real worker's stderr file held 0.015 s to 1.313 s past the 0.5 s of retries, often by the dead worker's own pid. Experiments: E1 (100 tries) failed 0 of 30, E2 (40 tries) 2 of 30, E3 (2 s wait, 100 tries) 0 of 30.
- **Round 2 (2026-12-01, `claude-architect`, read-only consult): `Design: suspect`.** The premise that removal can follow `Popen.wait` came from a lighter churn child. Kept: the 15 s wait. Changed: `_REMOVE_TRIES` from 10 to 100 (at least 5 s, about 2.75 times the 1.8 s hold) and the tests' hold to 37 removals. Added: mutation row M6c. Rejected: one deadline, delete sharing, move-aside and off-path removal (section 2). Blocks B143 to B181 carry forward B126 to B134 (not B135), B136 to B138 and B140, and supersede B120 to B125, B135, B139, B141 and B142. The campaign reruns in full; section 8 reruns into `after-repair-2`; the Diff Reviewer reviews the delta. Batch B2b's order (option D) is unchanged.
