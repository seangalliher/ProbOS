# BF-1046 (#2088): the concurrent-probe test reads a release file it cannot open yet as not released yet

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1046a), saved by the orchestrator
**Status:** Ready to build from main after the Bridge alert wave merges, in one batch with BF-1045 (#2087): one gate, one PR, its own commit and review. Re-verify the anchors in "Check again at build time".
**Number:** BF-1046 (#2088), already allocated.
**Dependencies:** none in code. BF-1045's six files and this item's file are disjoint.
**Estimated tests:** 3 new test functions in `tests/test_ad1328_s1_shell_oracle.py` (2 Windows-only, 1 on every host; each marked `process_timing`, D8); 1 existing test's argv gains one argument.

---

## 1. Problem

`test_probes_started_at_once_each_leave_their_record` starts 8 `_RELEASED_PROBE` children per round. Each child polls `os.path.exists(release_file)` and then calls `open(release_file)` once (`tests/test_ad1328_s1_shell_oracle.py:554-559`). The parent publishes the file with `os.replace` (`_publish`, :584-588). On night 1 (2026-12-05, `testmap-census-pass-1.log:909`), child r0p7's open raised `PermissionError: [Errno 13] Permission denied` on `...\round0\barrier\release` (`File "<string>", line 13`). The test's assertion at :668-671 failed, and the capture recorded no map. #2088 records the same shape failing 75 of 32,000 opens under `python.exe` with TEMP on `C:`.

## 2. Solution

- The child's wait and read become one loop that calls `open()`. FileNotFoundError and PermissionError each read as not released yet.
- After a PermissionError, the child exits with the error on stderr once its new sixth argument `read_s` has passed since its first PermissionError.
- After either error, the child exits once its `wait_s` deadline has passed, as before.
- The parent passes `_RELEASE_READ_S` (5.0) as `read_s`, through `_released_probe_command`.
- Three tests pin the loop's three exits.

Rejected:
- Moving the nightly's TEMP to another volume. It hides the race, `G:` is specific to this host, and it adds a variable on the night that tests BF-1045.
- Folding this into BF-1045, whose contract lists this file as unchanged.
- Retrying the parent's `_publish`. Night 1's error is in the child (`<string>`), not the parent.

## 3. Decisions

- **D1, the open is the wait.** The `exists()` poll is deleted, so the child calls `open()` and no separate existence check. `read_by` is set at the first PermissionError and is not reset by a later one.
- **D2, the retry runs on every platform.** CPython's `open()` reported night 1's error with errno 13 and no winerror, so the child does not filter on winerror. On POSIX a PermissionError still ends the child after `read_s`, with the error on stderr.
- **D3, the argv lives in one helper.** `_released_probe_command` returns the argv in the order `sys.argv[1:7]` unpacks. The existing test's argv equals the base argv plus `"5.0"`.
- **D4, the test's directory stands in for a holder.** On Windows, `open()` of a directory raises PermissionError errno 13, so T1 and T2 stand a directory at the release path. T1 and T2 skip off Windows; T3 runs everywhere.
- **D5, one sleep remains.** T1 sleeps `_UNREADABLE_HOLD_S` (0.5 s) after the last ready file, because the child writes nothing at its first refused `open()`. A child that reaches its `open()` only after the publish still passes. The mutant kills marked "T1" need at least one child to have reached its `open()` within that sleep. T2 also kills each of them, and T2 has no such dependency.
- **D6.** The child's `import os` is deleted; after D1 nothing in the child uses it.
- **D7, T1 has no read bound shorter than its deadline.** T1 passes `read_s` = `_PROBE_WAIT_S`, its `wait_s`, so each child's `read_by` is set after its deadline. A T1 child that meets only refusals, for however long the ready files take within `_PROBE_READY_S`, exits at its `wait_s` deadline, the exit a round-test child that is never released takes. T2 pins the read bound (0.5 s).
- **D8, the three tests are marked `process_timing` (review round 1, 2026-12-06; from the reviewer's P2, no design choice: the repo's standard names the case).** Each waits on real children inside a wall-clock bound (ready within `_PROBE_READY_S`, exit within `_PROBE_FINISH_S`), which is the case the marker names (`pyproject.toml` markers; Testing Standards, BF-1030). The mark carries a literal `reason=`, as `tests/test_bf1030_process_timing_marker.py` requires. The AD-1391 nightly's wrapper and its capture run marked tests in a serial pass; a per-change gate and CI run them in place. The existing test keeps no mark: its body is unchanged here.

## Section 1: `tests/test_ad1328_s1_shell_oracle.py`

(Working tree CRLF, index LF. Line numbers are approximate hints at `3c9766dd`.)

### 1a. Module docstring (approximately :15-16)

SEARCH:
```
* ``test_probes_started_at_once_each_leave_their_record``: probes released at one instant against one log path each
  leave their record (#1820 bf-983 F1: each probe appends to its own ``<log>.<pid>``).
```
REPLACE:
```
* ``test_probes_started_at_once_each_leave_their_record``: probes released at one instant against one log path each
  leave their record (#1820 bf-983 F1: each probe appends to its own ``<log>.<pid>``);
* the released-probe child (BF-1046, #2088): on Windows, a release path whose open() raises PermissionError reads as
  not released yet, and one that keeps raising it ends the child after its read argument, or at its own deadline if
  that comes first; on every host, a child whose release never appears ends at its own deadline.
```

### 1b. The comment above `_RELEASED_PROBE` (approximately :543-544)

SEARCH:
```
# raises once stdin is closed. A child released as "abort", or not released within its wait argument, exits by itself
# whatever its process tree; the spin is capped at 1 s, so nothing depends on perf_counter() agreeing across processes.
```
REPLACE:
```
# raises once stdin is closed. A child released as "abort", not released within its wait argument, or refused the
# release file's open() with PermissionError past its read argument (BF-1046), exits by itself whatever its process
# tree; the spin is capped at 1 s, so nothing depends on perf_counter() agreeing across processes.
```

### 1c. The child script (approximately :546-559)

SEARCH:
```
import os
import runpy
import sys
import time

probe, tag, ready, release_file, wait_s = sys.argv[1:6]
deadline = time.monotonic() + float(wait_s)
open(ready, "w").close()
while not os.path.exists(release_file):
    if time.monotonic() > deadline:
        sys.exit(f"probe {tag}: not released within {wait_s} s")
    time.sleep(0.001)
with open(release_file, encoding="ascii") as handle:
    instant = handle.read()
```
REPLACE:
```
import runpy
import sys
import time

probe, tag, ready, release_file, wait_s, read_s = sys.argv[1:7]
deadline = time.monotonic() + float(wait_s)
open(ready, "w").close()
# BF-1046 (#2088): FileNotFoundError and PermissionError (night 1: Windows, the file just renamed into place) read as
# not released yet. After a PermissionError the child exits once read_s has passed since its first one; after either,
# once its deadline (wait_s from its start) has passed.
read_by = None
while True:
    try:
        with open(release_file, encoding="ascii") as handle:
            instant = handle.read()
        break
    except FileNotFoundError:
        pass
    except PermissionError as error:
        if read_by is None:
            read_by = time.monotonic() + float(read_s)
        if time.monotonic() > read_by:
            sys.exit(f"probe {tag}: release file unreadable for {read_s} s: {error!r}")
    if time.monotonic() > deadline:
        sys.exit(f"probe {tag}: not released within {wait_s} s")
    time.sleep(0.001)
```

### 1d. The read constant (approximately :579-580)

SEARCH:
```
_PROBE_FINISH_S = 10.0
_PROBE_REAP_S = 5.0
```
REPLACE:
```
_PROBE_FINISH_S = 10.0
# BF-1046: the child's read argument. A child whose open() of the release file keeps raising PermissionError exits at
# its first refusal after _RELEASE_READ_S from the first one; the value is below _PROBE_FINISH_S.
_RELEASE_READ_S = 5.0
_PROBE_REAP_S = 5.0
```

### 1e. `_released_probe_command` (after `_abandon`, approximately :613-617)

SEARCH:
```
        except Exception:  # noqa: BLE001 -- swallowed per child: raising here would replace the failure being reported
            pass


def test_probes_started_at_once_each_leave_their_record(tmp_path: Path) -> None:
```
REPLACE:
```
        except Exception:  # noqa: BLE001 -- swallowed per child: raising here would replace the failure being reported
            pass


def _released_probe_command(
    probe: Path, tag: str, ready: Path, release_file: Path, *, wait_s: float = _PROBE_WAIT_S,
    read_s: float = _RELEASE_READ_S,
) -> list[str]:
    """The argv of one ``_RELEASED_PROBE`` child, in the order its ``sys.argv[1:7]`` unpacks."""
    return [
        sys.executable, "-c", _RELEASED_PROBE, str(probe), tag, str(ready), str(release_file), str(wait_s), str(read_s),
    ]


def test_probes_started_at_once_each_leave_their_record(tmp_path: Path) -> None:
```

### 1f. The existing test's argv (approximately :638-639)

SEARCH:
```
                    [sys.executable, "-c", _RELEASED_PROBE, str(_PROBE_PATH), tag, str(barrier / f"ready.{tag}"),
                     str(release_file), str(_PROBE_WAIT_S)],
```
REPLACE:
```
                    _released_probe_command(_PROBE_PATH, tag, barrier / f"ready.{tag}", release_file),
```

### 1g. The three tests (after the existing test, approximately :680-684)

SEARCH:
```
            f"round {round_number}: {len(observed)} records from {len(tags)} probes released at one instant: {observed!r}"
        )


@pytest.mark.parametrize("row_id", ["P11", "P17"])
```
REPLACE:
```
            f"round {round_number}: {len(observed)} records from {len(tags)} probes released at one instant: {observed!r}"
        )


# BF-1046 (#2088): on Windows, open() of a directory raises PermissionError with errno 13, the error night 1's probe
# raised on its release file, so these tests stand a directory at the release path to make it unreadable.
_WINDOWS_ONLY = pytest.mark.skipif(
    sys.platform != "win32", reason="open() of a directory raises PermissionError on Windows only"
)
# The probe these tests release: it writes ran.<tag> in its working directory.
_TOUCH_PROBE = 'import sys\nopen(f"ran.{sys.argv[1]}", "w").close()\n'
# The child writes no file at its first refused open(), so the test cannot wait for it: after the last ready file it
# sleeps this long while the directory stands. A child that reaches its open() only after the publish still passes.
_UNREADABLE_HOLD_S = 0.5


def _exited(
    barrier: Path, tags: Sequence[str], children: Sequence[subprocess.Popen[bytes]]
) -> list[tuple[str, int, str]]:
    """``(tag, returncode, stderr tail)`` for each child whose ``poll()`` returns a code."""
    return [
        (tag, child.returncode, _probe_stderr(barrier, tag))
        for tag, child in zip(tags, children) if child.poll() is not None
    ]


def _spawn_released(
    root: Path,
    release_file: Path,
    tags: Sequence[str],
    children: list[subprocess.Popen[bytes]],
    sinks: list[Any],
    *,
    wait_s: float,
    read_s: float,
) -> None:
    """Writes ``_TOUCH_PROBE`` to ``root``, starts one ``_RELEASED_PROBE`` child per tag with ``root`` as its working
    directory, appends each child to ``children`` and its stderr file to ``sinks`` (the caller ends both in its
    ``finally``), and returns once every ready file exists in ``release_file``'s directory. Fails, naming each exited
    child's returncode and stderr, when a child has exited while a ready file is missing, or when one is still missing
    after ``_PROBE_READY_S``."""
    barrier = release_file.parent
    probe = root / "touch_probe.py"
    probe.write_text(_TOUCH_PROBE, encoding="ascii")
    for tag in tags:
        sinks.append(open(barrier / f"stderr.{tag}", "wb"))
        children.append(subprocess.Popen(
            _released_probe_command(probe, tag, barrier / f"ready.{tag}", release_file, wait_s=wait_s, read_s=read_s),
            cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=sinks[-1],
        ))
    ready_by = time.monotonic() + _PROBE_READY_S
    while missing := [tag for tag in tags if not (barrier / f"ready.{tag}").exists()]:
        exited = _exited(barrier, tags, children)
        assert not exited, f"premise: a probe exited while a ready file was missing: {exited}"
        assert time.monotonic() < ready_by, f"premise: probes not ready within {_PROBE_READY_S:g} s: {missing}"
        time.sleep(0.005)


@_WINDOWS_ONLY
@pytest.mark.process_timing(
    reason="8 real children must be ready within 20 s after the last spawn and exit within 10 s of their release"
)
def test_a_release_briefly_unreadable_still_releases_every_probe(tmp_path: Path) -> None:
    """BF-1046 (#2088): ``_CONCURRENT_PROBES`` children start while a directory stands at the release path. Once every
    ready file exists and ``_UNREADABLE_HOLD_S`` has passed, the test asserts every child is still running, removes the
    directory and publishes the release. Every child exits 0 within ``_PROBE_FINISH_S`` and every probe writes its
    marker. Each child's ``read_s`` is ``_PROBE_WAIT_S``, its ``wait_s``: its ``read_by`` is set after its deadline,
    so a child that meets only refusals exits at that deadline and no shorter read bound applies. On the base source
    a child whose first open() comes while the directory stands exits 1 with PermissionError, and the premise
    assertion names its returncode and stderr."""
    release_file = tmp_path / "barrier" / "release"
    release_file.mkdir(parents=True)
    barrier = release_file.parent
    tags = [f"p{index}" for index in range(_CONCURRENT_PROBES)]
    children: list[subprocess.Popen[bytes]] = []
    sinks: list[Any] = []
    try:
        _spawn_released(tmp_path, release_file, tags, children, sinks, wait_s=_PROBE_WAIT_S, read_s=_PROBE_WAIT_S)
        time.sleep(_UNREADABLE_HOLD_S)
        exited = _exited(barrier, tags, children)
        assert not exited, f"premise: a probe exited while its release path was unreadable: {exited}"
        release_file.rmdir()
        _publish(release_file, repr(time.perf_counter() + _RELEASE_LEAD_S))
        finish_by = time.monotonic() + _PROBE_FINISH_S
        for tag, child in zip(tags, children):
            try:
                child.wait(timeout=max(0.0, finish_by - time.monotonic()))
            except subprocess.TimeoutExpired:
                raise AssertionError(f"probe {tag} did not exit within {_PROBE_FINISH_S:g} s of its release") from None
    finally:
        try:
            _abandon(children, release_file)
        finally:
            for sink in sinks:
                sink.close()
    failed = [(tag, code, stderr) for tag, code, stderr in _exited(barrier, tags, children) if code]
    assert not failed, f"a probe failed after its release: {failed}"
    ran = sorted(path.name for path in tmp_path.glob("ran.*"))
    assert ran == sorted(f"ran.{tag}" for tag in tags), f"one marker per probe, {len(tags)} probes: {ran}"


@_WINDOWS_ONLY
@pytest.mark.process_timing(
    reason="a real child must be ready within 20 s after its spawn and exit within 10 s of its ready file being seen"
)
def test_a_release_that_stays_unreadable_ends_the_probe(tmp_path: Path) -> None:
    """BF-1046 (#2088): one child starts with ``read_s`` 0.5 and ``wait_s`` 20 while a directory stands at the release
    path for the whole test. The child exits within ``_PROBE_FINISH_S`` of its ready file being seen, non-zero, with
    "unreadable for 0.5 s" and PermissionError on stderr, and its probe writes no marker. On the base source the
    child exits 1 with a PermissionError traceback that lacks "unreadable"."""
    release_file = tmp_path / "barrier" / "release"
    release_file.mkdir(parents=True)
    children: list[subprocess.Popen[bytes]] = []
    sinks: list[Any] = []
    try:
        _spawn_released(tmp_path, release_file, ["p0"], children, sinks, wait_s=20.0, read_s=0.5)
        try:
            children[0].wait(timeout=_PROBE_FINISH_S)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"the probe was still running {_PROBE_FINISH_S:g} s after it was ready") from None
    finally:
        try:
            _abandon(children, release_file)
        finally:
            for sink in sinks:
                sink.close()
    stderr = _probe_stderr(release_file.parent, "p0")
    assert children[0].returncode != 0 and "unreadable for 0.5 s" in stderr and "PermissionError" in stderr, (
        f"returncode {children[0].returncode}, stderr {stderr!r}"
    )
    assert not (tmp_path / "ran.p0").exists(), "the probe ran without a release"


@pytest.mark.process_timing(
    reason="a real child must be ready within 20 s after its spawn and exit within 10 s of its ready file being seen"
)
def test_a_probe_never_released_ends_by_its_own_deadline(tmp_path: Path) -> None:
    """BF-1046 (#2088), on every host: one child starts with ``wait_s`` 0.5 and no file at the release path. It exits
    within ``_PROBE_FINISH_S`` of its ready file being seen, non-zero, with "not released within 0.5 s" on stderr, and
    its probe writes no marker. The base source passes too: the test pins the deadline and the absent-file wait that
    the BF-1046 loop keeps."""
    barrier = tmp_path / "barrier"
    barrier.mkdir()
    release_file = barrier / "release"
    children: list[subprocess.Popen[bytes]] = []
    sinks: list[Any] = []
    try:
        _spawn_released(tmp_path, release_file, ["p0"], children, sinks, wait_s=0.5, read_s=_RELEASE_READ_S)
        try:
            children[0].wait(timeout=_PROBE_FINISH_S)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"the probe was still running {_PROBE_FINISH_S:g} s after it was ready") from None
    finally:
        try:
            _abandon(children, release_file)
        finally:
            for sink in sinks:
                sink.close()
    stderr = _probe_stderr(barrier, "p0")
    assert children[0].returncode != 0 and "not released within 0.5 s" in stderr, (
        f"returncode {children[0].returncode}, stderr {stderr!r}"
    )
    assert not (tmp_path / "ran.p0").exists(), "the probe ran without a release"


@pytest.mark.parametrize("row_id", ["P11", "P17"])
```

## Section 2: Tests, proof and measurement

### 2.1 Test ids and their result on the base source (B1)

B1 means blocks 1a, 1b and 1d-1g are applied and block 1c is not. The base child slices `sys.argv[1:6]`, so the sixth argument is ignored. File part `O` = `tests/test_ad1328_s1_shell_oracle.py::`.

| Id | Test | Windows, base source | POSIX, base source |
|---|---|---|---|
| T1 | `O test_a_release_briefly_unreadable_still_releases_every_probe` | AssertionError "premise: a probe exited ...", entries with returncode 1 and a PermissionError traceback | skipped |
| T2 | `O test_a_release_that_stays_unreadable_ends_the_probe` | AssertionError: stderr holds a PermissionError traceback, not "unreadable for 0.5 s" | skipped |
| T3 | `O test_a_probe_never_released_ends_by_its_own_deadline` | pass (control) | pass |
| E | `O test_probes_started_at_once_each_leave_their_record` | pass | pass |

Expected B1 on Windows: 2 failed, 2 passed.

### 2.2 Mutation table (block 1c and 1e applied; one mutant at a time; Windows)

| Id | Mutant | Killed by |
|---|---|---|
| M1 | delete the `except PermissionError as error:` clause and its body | T1, T2 |
| M2 | delete `if time.monotonic() > read_by:` and its `sys.exit` | T2 |
| M3 | delete `if read_by is None:` and dedent its assignment (reset at each refusal) | T2 |
| M4 | delete `except FileNotFoundError:` / `pass` | T3, E |
| M5 | delete `if time.monotonic() > deadline:` and its `sys.exit` | T3 |
| M6 | the `try` body becomes `os.stat(release_file)` / `break` (with `import os` restored), and the `with open(...)` block moves after the loop | T1, T2 |
| M7 | `_released_probe_command` drops `str(read_s)` | E, T1, T2, T3 |
| M8 | `_released_probe_command` passes `str(read_s), str(wait_s)` (swapped) | T2, T3 |

On POSIX, T1 and T2 skip, so M1, M2, M3 and M6 survive there, and M4, M5, M7 and M8 are killed by T3 and E as listed. Under M2, M3 and M5 the killing test runs about `_PROBE_FINISH_S`.

### 2.3 Builder commands (PowerShell, from the worktree root)

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1328_s1_shell_oracle.py -n 0 -q -p no:randomly
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1328_s1_shell_oracle.py -n 0 -q -p no:randomly -k test_a_release_briefly_unreadable_still_releases_every_probe
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1328_s1_shell_oracle.py -n 0 -q -p no:randomly -k test_a_release_that_stays_unreadable_ends_the_probe
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1328_s1_shell_oracle.py -n 0 -q -p no:randomly -k test_a_probe_never_released_ends_by_its_own_deadline
```

### 2.4 Before and after (orchestrator, at a quiet moment announced on #1968; no gate, capture or nightly running)

P1, the primitive. Write the harness of 2.5 to `%LOCALAPPDATA%\ProbOS-gate\bf1046-proof\primitive.py`. Run it from PowerShell under `D:\ProbOS\.venv\Scripts\python.exe` twice in one sitting:
- first with arguments `"$env:LOCALAPPDATA\Temp\bf1046-primitive\before" before`;
- then with `"$env:LOCALAPPDATA\Temp\bf1046-primitive\after" after`.

Record each printed line and the wall time.

Acceptance:
- `after` prints `failed 0`.
- `absorbed` greater than 0 in `after`, or `failed` greater than 0 in `before`, shows that the sitting met the race. If neither holds, record the sitting as not discriminating and run it once more.

Delete both scratch directories afterwards.

P2, the node. Make a detached worktree at the batch's build head (`D:\ProbOS-worktrees\bf1046-proof`) and one at the base main (`D:\ProbOS-worktrees\bf1046-control`). Write the harness of 2.6 to `%LOCALAPPDATA%\ProbOS-gate\bf1046-proof\node_runs.py`. Run:
- the control first: `Start-Process -FilePath D:\ProbOS\.venv\Scripts\pythonw.exe -ArgumentList '"<harness>"','"D:\ProbOS-worktrees\bf1046-control"','"<state>\control"','8' -WorkingDirectory D:\ProbOS-worktrees\bf1046-control -Wait`;
- then the build head with `bf1046-proof`, `<state>\proof` and `20`.

Read `p2.json` in each output directory.

Acceptance: the proof shows 0 runs with `rc` non-zero. A control with no `night1` run is recorded as not discriminating; the proof figure is still recorded.

Record both P1 lines and both P2 counts in a comment on #2088 and in the PR body.

### 2.5 The P1 harness (outside the repository, ASCII)

```python
"""BF-1046 P1: per round the parent publishes release.<r> by os.replace and 8 children open it. "before" is the
base child's exists-poll and one open; "after" is the BF-1046 loop."""
import os
import subprocess
import sys
import time
from pathlib import Path

CHILDREN, ROUNDS = 8, 4000
CHILD = r'''
import os, sys, time
root, index, rounds, mode = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
failed = absorbed = 0
for r in range(rounds):
    release = os.path.join(root, f"release.{r}")
    if mode == "before":
        while not os.path.exists(release):
            time.sleep(0.001)
        try:
            with open(release, encoding="ascii") as handle:
                handle.read()
        except PermissionError:
            failed += 1
    else:
        read_by = None
        while True:
            try:
                with open(release, encoding="ascii") as handle:
                    handle.read()
                break
            except FileNotFoundError:
                pass
            except PermissionError:
                absorbed += 1
                if read_by is None:
                    read_by = time.monotonic() + 5.0
                if time.monotonic() > read_by:
                    failed += 1
                    break
            time.sleep(0.001)
    open(os.path.join(root, f"ack.{r}.{index}"), "w").close()
with open(os.path.join(root, f"result.{index}"), "w") as out:
    out.write(f"{failed} {absorbed}")
'''
root, mode = Path(sys.argv[1]), sys.argv[2]
root.mkdir(parents=True)
children = [
    subprocess.Popen([sys.executable, "-c", CHILD, str(root), str(i), str(ROUNDS), mode]) for i in range(CHILDREN)
]
started = time.monotonic()
for r in range(ROUNDS):
    pending = root / f"release.{r}.tmp"
    pending.write_text("go", encoding="ascii")
    os.replace(pending, root / f"release.{r}")
    while missing := [i for i in range(CHILDREN) if not (root / f"ack.{r}.{i}").exists()]:
        if any(children[i].poll() is not None for i in missing):
            raise SystemExit(f"round {r}: a child exited before its ack")
        time.sleep(0.001)
for child in children:
    child.wait(timeout=60)
totals = [tuple(map(int, (root / f"result.{i}").read_text().split())) for i in range(CHILDREN)]
print(mode, "failed", sum(t[0] for t in totals), "absorbed", sum(t[1] for t in totals),
      "opens", CHILDREN * ROUNDS, "seconds", round(time.monotonic() - started))
```

### 2.6 The P2 harness (outside the repository, ASCII)

Corrected by the orchestrator on 2026-12-06: each run writes the coverage rc file that `_capture_pass` writes before it builds the command (without it pytest-cov ends the run at once with a ConfigError), and each result keeps the last line of its log.

```python
"""BF-1046 P2: the node run N times, one at a time, in capture pass 1's environment, under this interpreter."""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

worktree, out, runs = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
NODE = "tests/test_ad1328_s1_shell_oracle.py::test_probes_started_at_once_each_leave_their_record"
results = []
try:
    spec = importlib.util.spec_from_file_location("p2_select_tests", worktree / "scripts" / "select_tests.py")
    st = importlib.util.module_from_spec(spec)
    sys.modules["p2_select_tests"] = st
    spec.loader.exec_module(st)
    temp = Path(os.environ["LOCALAPPDATA"]) / "Temp"
    base = {**os.environ, "TEMP": str(temp), "TMP": str(temp)}
    hook = out / "hook"
    st.write_capture_hook(hook)
    for run in range(runs):
        records = out / f"records.{run}"
        records.mkdir(parents=True)
        # the orchestrator's correction of the contract's harness: _capture_pass writes this file before it builds the command
        rc_file = out / f"rc.{run}"
        rc_file.write_text(
            "[run]\nbranch = False\nrelative_files = True\n" + f"data_file = {(out / f'cov.{run}').as_posix()}\n", encoding="utf-8"
        )
        env = st.capture_environment(base, hook_dir=hook, records=records, repo_root=worktree, pass_name="pass-1")
        command = st.capture_command(targets=[NODE], rc_file=rc_file, workers=None, marker="not process_timing")
        command[0] = sys.executable
        log_path = out / f"run.{run}.log"
        with open(log_path, "wb") as log:
            rc = subprocess.run(command, cwd=worktree, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW).returncode
        text = log_path.read_text(encoding="utf-8", errors="replace")
        results.append({"run": run, "rc": rc, "night1": rc != 0 and "PermissionError" in text and "barrier" in text,
                        "summary": text.strip().splitlines()[-1][:160] if text.strip() else ""})
except Exception as exc:  # recorded: pythonw.exe keeps no traceback
    results.append({"exception": repr(exc)})
(out / "p2.json").write_text(json.dumps(results, indent=2), encoding="ascii")
```

## Section 3: Trackers

- **PROGRESS.md.** Put the new head above whatever head is first at the build base. Its first 120 characters hold no status word that the PROGRESS head check refuses.
  ```
  **BF-1046 (<date>), #2088 -- open: the concurrent-probe test treats a release file it cannot open yet as not released yet.**
  - **The change.** In `tests/test_ad1328_s1_shell_oracle.py` the `_RELEASED_PROBE` child calls open() in one loop: FileNotFoundError and PermissionError read as not released yet; after a PermissionError the child exits, with the error on stderr, once `_RELEASE_READ_S` (5 s) has passed since its first one; its `wait_s` deadline is unchanged. `_released_probe_command` builds the child's argv.
  - **Why.** On night 1 (2026-12-05) capture pass 1 failed this test: a probe's single open() of the just-published release file raised PermissionError [Errno 13] (TEMP on C:), and the night recorded no map.
  - **Unchanged.** `_publish`, `_abandon`, the test's assertions, probe and round counts, timeouts; no production code.
  - **Tests.** Three new: two Windows-only (a briefly unreadable release, one that stays unreadable), one on every host (a release that never appears). Each carries `process_timing`, so the nightly runs them in its serial pass.
  - **Evidence.** P1 <before line>, <after line>; P2 control <n of 8>, proof <n of 20>.
  - **Next.** The next scheduled night's map, recorded on #1968, #2087 and #2088. Contract `prompts/bf-1046-released-probe-sharing-violation.md`.
  ```
- **DECISIONS.md.** Put the entry above whatever `### ` heading is first under `## Era V` at the build base:
  ```
  ### #2088 -- BF-1046: the released-probe barrier retries a sharing violation (<date>, #2088)

  - *Scope.* `tests/test_ad1328_s1_shell_oracle.py` only: the `_RELEASED_PROBE` child's wait and read, `_RELEASE_READ_S`, `_released_probe_command`, three tests. Contract `prompts/bf-1046-released-probe-sharing-violation.md`.
  - *D1.* The child's open() is its wait: FileNotFoundError and PermissionError read as not released yet. After a PermissionError the child exits once `_RELEASE_READ_S` has passed since its first one; after either, once `wait_s` has passed.
  - *D2.* The retry runs on every platform: open() reported night 1's error with errno 13 and no winerror, so the child does not filter on winerror.
  - *D8.* The three new tests carry `process_timing` (each waits on real children inside a wall-clock bound; BF-1030): the nightly's wrapper and capture run them in the serial pass.
  - *Rejected.* Moving the nightly's TEMP to another volume; folding this into BF-1045; retrying the parent's os.replace (night 1's error is the child's).
  - *Reversal.* Revert the commit.
  ```
- **roadmap.md:** no row.
- **Ledger pair.** After the tracker edits, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`), then commit `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`. BF-1046 should read as open until a night records a map. If it reads otherwise, change the tracker text, not the generator.
- **Commit subject:** `#2088: the concurrent-probe test reads a release file it cannot open yet as not released yet` (no AD- or BF- token; ASCII).
- **PR text, this item:** "The concurrent-probe test's child reads its release file in one bounded loop: FileNotFoundError and PermissionError read as not released yet; a PermissionError lasting past `_RELEASE_READ_S` ends the child with the error on stderr. The parent's publish, cleanup, assertions and timeouts are unchanged." Then the P1 and P2 figures. Then `Refs #2088`, `Refs #2087`, `Refs #1968`.
- **Done evidence for #2088.** P1 and P2 recorded before the merge. After the merge, the orchestrator marks #2088 done on the first scheduled night whose census shows pass 1 with `exit_code` 0 and whose `status.json` records a captured map. That night is recorded on #1968, #2087 and #2088.

## What This Does NOT Change

- Production code, `scripts/`, docs, the oracle JSON and the argv probe at `_PROBE_PATH`.
- `_publish`, `_abandon`, `_probe_stderr`, the existing test's body except its argv (1f), its assertions and its lack of a `process_timing` mark, `_CONCURRENT_PROBES`, `_CONCURRENT_ROUNDS`, and every `_PROBE_*` timeout.
- The nightly's TEMP, the capture, BF-1045's files, `docs/development/gate-flake-record.json`.

## Acceptance Criteria

1. The child retries a release file that raises FileNotFoundError or PermissionError, bounded by `wait_s` and by `read_s` from the first PermissionError; the parent's publish and cleanup are unchanged.
2. B1 on Windows: 2 failed (T1, T2) and 2 passed (T3, E). After the edit, the 2.3 commands pass.
3. M1 to M8 are each killed by the tests named in 2.2 on Windows.
4. P1: `after` shows `failed 0` with the sitting discriminating (2.4). P2: the proof shows 0 non-zero runs in 20. Both are recorded on #2088 and in the PR before the merge.
5. T1, T2 and T3 each carry `@pytest.mark.process_timing(reason=...)` with a literal reason (D8): `tests/test_bf1030_process_timing_marker.py` passes, and `-m process_timing` collects exactly these three tests of the file.
6. The next scheduled night after the merge records a map, recorded on #1968, #2087 and #2088.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, HEAD `3c9766dd`, clean)

```
Read tests/test_ad1328_s1_shell_oracle.py:1-50, 349-388, 530-710
  15-16 the docstring bullet for test_probes_started_at_once_each_leave_their_record
  49 _PROBE_PATH = _FIXTURES / "ad1328_argv_probe.py"
  543-544 the comment of 1b    545 _RELEASED_PROBE = """\    546 import os    551 probe, ... = sys.argv[1:6]
  554 while not os.path.exists(release_file):    558 with open(release_file, encoding="ascii") as handle:
  573 _CONCURRENT_ROUNDS = 3   574 _RELEASE_LEAD_S = 0.05   578-581 _PROBE_READY_S/_FINISH_S/_REAP_S/_WAIT_S
  584 def _publish   591 def _probe_stderr   596 def _abandon   603 if not release_file.exists():
  617 def test_probes_started_at_once_each_leave_their_record   638-639 the Popen argv   668-671 failed assertion
  684 @pytest.mark.parametrize("row_id", ["P11", "P17"])
Grep ^import|^from :25-42 (os, subprocess, sys, time, Sequence, Path, Any, pytest present)
Grep pytest.mark.parametrize :467, :490, :684
Read scripts/select_tests.py:2244-2247 (_CAPTURE_DROPPED_*: TEMP not dropped), 2447-2523 (write_capture_hook, capture_environment, capture_command argv[0] = sys.executable)
Read PROGRESS.md:1-4 (head at :3); DECISIONS.md:1-21 (first ### at :13)
pyproject.toml:190 timeout = 180; :196 addopts = "-n 16 --dist=loadfile"
git ls-files --eol: the test file, PROGRESS.md, DECISIONS.md are i/lf w/crlf
gh issue view 2088: OPEN, the measurement table and acceptance quoted in Problem
```

## Absence Verified (2026-12-06)

```
CLAIM: _RELEASED_PROBE has one caller, and no test, script or doc pins the child's text or line numbers
RUN:   Grep "_RELEASED_PROBE|_CONCURRENT_PROBES|test_probes_started_at_once_each_leave_their_record" repo-wide
FOUND: the test file :15, :545, :569, :617-618, :630, :638; prompts/gate-reliability-f1-g2-g3-g4.md (an earlier contract's text); PROGRESS.md:322
HOLDS: yes
CLAIM: no existing test reaches the child's "not released within" exit
RUN:   Grep "not released within|unreadable" tests/test_ad1328_s1_shell_oracle.py
FOUND: :543 (comment), :556 (the child's sys.exit); :140-142 (an unrelated local name)
HOLDS: yes
CLAIM: the new names do not exist yet
RUN:   Grep "_RELEASE_READ_S|_TOUCH_PROBE|_spawn_released|_released_probe_command|_exited|_UNREADABLE" in the test file
FOUND: no match
HOLDS: yes
CLAIM: no other test opens a file once after an exists-poll in the same shape
RUN:   Grep "release_file|while not os\.path\.exists\(" tests/
FOUND: test_ad1378_s0_host_client.py:179 and test_ad1137_quickstart_chain.py:52, both poll existence and open nothing after
HOLDS: yes
CLAIM: at the base, the test file carries no process_timing marker (the existing node runs in capture pass 1; D8 marks the three new tests)
RUN:   Grep "process_timing" tests/test_ad1328_s1_shell_oracle.py
FOUND: no match
HOLDS: yes
CLAIM: BF-1046 / #2088 not yet in trackers, prompts, tests or scripts; ad1328 not on the flake record
RUN:   Grep "BF-1046|#2088" in PROGRESS.md, DECISIONS.md, prompts/, tests/, scripts/; Grep "ad1328|BF-1046|#2088" docs/development/
FOUND: no match
HOLDS: yes
```

## Check again at build time

- Each SEARCH (1a-1g) occurs once in `tests/test_ad1328_s1_shell_oracle.py` at the build base.
- The Bridge alert wave's merge leaves the file unchanged (`git diff 3c9766dd <base> -- tests/test_ad1328_s1_shell_oracle.py` is empty).
- The PROGRESS head line and the DECISIONS first `### ` heading at the base (after BF-1045's entries if those come first).
- After the edit: `Grep "sys.argv\[1:7\]"` gives two matches (the child's unpacking and the helper's docstring), and `Grep "_released_probe_command\("` gives 3 matches: 1 def, 2 calls (block 1f and `_spawn_released`).
- After the edit: `Grep "process_timing"` in the test file gives 3 matches, each followed by a literal `reason=` (D8), and `pytest --collect-only -q -m process_timing tests/test_ad1328_s1_shell_oracle.py` lists T1, T2 and T3 only.

**Rechecked by the orchestrator (2026-12-06, at main a4c1a012, then on the committed test at 58f7dc96).** The seven blocks apply once each. B1 (blocks 1a, 1b and 1d to 1g, not 1c; a scratch copy of the base): T1 and T2 fail with the reasons of table 2.1 (the probe's traceback is night 1's: `File "<string>", line 13, in <module>` and `PermissionError: [Errno 13]`), T3 and E pass. Control (all seven blocks): 4 passed. Each of M1 to M8 is killed by the tests named for it, on the oracle emit and on the committed blob. The whole test file: 129 passed, 54 skipped (the POSIX live rows). P1 (one sitting, `python.exe`, scratch on C:): before, 31 failed opens in 32,000; after, 0 failed opens in 32,000 and 2,237 sharing violations absorbed by the retry. P2: the harness of 2.6 as first drafted did not write the coverage rc file, so its runs ended at once; with the correction, 8 runs at base main and 20 at the build head all passed. The control did not reproduce night 1 in that sitting, so P2 is recorded as a smoke run of the node under pythonw.exe in the capture's environment; P1 and the two Windows tests are the figures that discriminate.

**Review round 1 (2026-12-06, `gpt-6.1-sol` on the committed head d4079649; NOT READY, three findings, each reproduced by the orchestrator and repaired).** F1 (P2, ordinary reach): the three new tests wait on real children inside wall-clock bounds (ready within 20 s, exit within 10 s) and carried no `process_timing` mark, which the standard asks for (D8; marks in block 1g; the nightly's wrapper and capture then run them in the serial pass). `pytest --collect-only -m process_timing` on the file lists these three tests (3 of 183) and `-m "not process_timing"` the other 180, among them the existing test; `tests/test_bf1030_process_timing_marker.py` passes (11); `-m process_timing` runs the three green (3 passed). F2 (P3, ordinary reach): two statements lacked their condition and are qualified in blocks 1a and 1g: the module docstring's "ends the child after its read argument" (or at its own deadline if that comes first), and the first Windows test's base-source sentence (a child whose first open() comes while the directory stands). F3 (P3, size): "and costs nothing on POSIX" in Prior Art was an unmeasured claim and is deleted. The repair was applied from the amended blocks (a script applies the contract's pairs to main and writes the emit; the worktree file equals it byte for byte) and re-ran: B1 2 failed and 2 passed with no mismatch, control 4 passed, anchors 0 bad, M1 to M8 each killed, the whole file 129 passed and 54 skipped.

**Review round 2 (2026-12-07, `gpt-6.1-sol` on the committed head 7f84d30a; NOT READY, one finding, a regression of round 1's repair).** F4 (P3, ordinary reach, regression): the three marker reasons said "within 20 s of their start" and "of its start", but `_spawn_released` starts the readiness clock after the last `Popen` returns (`ready_by` is set after the spawn loop), so the reasons now say "after the last spawn" (the eight-child test) and "after its spawn" (the one-child tests); the exit bounds ("of their release", "of its ready file being seen") match the code. The reviewer's other checks passed: exactly the three new tests are marked and no module or existing test; each reason is a literal and its numbers equal the constants; the guard scans 23 files with no malformed mark; the capture takes this file as one pass-2 target and selects exactly the three nodes; the wrapper's serial pass, a per-change gate and CI accept the marks; the contract's pairs reproduce the file.

## Prior Art and Blind Spots

- **uv** retries a rename on EACCES/EPERM for a bounded time, citing antivirus locks. We adapt the bounded, time-based retry to the reader's `open()`. https://git.joshthomas.dev/mirrors/uv/src/commit/03f8808d11dd7acec91c83b0cc76dcdb5f4a3f33/crates/uv-fs
- **mypy** discussed a retry wrapper on Windows only (https://github.com/python/mypy/issues/3215). We reject the platform filter (D2): the retry is bounded.
- **CPython issue46003** (`os.replace` is not cross-platform; a replace is refused while the target is open) records the same family on the writer's side. https://www.python.org/pipermail/new-bugs-announce/2021-December/044766.html
- `docs/research/reference-projects.md` has no row for this plumbing (date used 2026-12-06). No overdue row was examined.
- **Blind spot, considered and deferred:** the parent's `_publish` (`os.replace`), `_abandon`'s abort publish and T1's `rmdir` can meet the same holder and raise PermissionError in the parent. Night 1 shows only the child's error.
- **Blind spot:** a holder kept past `_RELEASE_READ_S` still fails the test. The child's stderr then names "unreadable" and the error, which tells that case apart from a lost record.
