# BF-1030 S1c (#1967): gate tooling repairs -- a failure whose text cannot be rendered stays in the record, and the liveness probe is bounded

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**Status:** ready to build. **Owning issue:** #1967 (slice S1c of BF-1030). Commit and PR text say `Refs #1967`. #1967 stays open until the orchestrator's completion rule is met (contract `prompts/bf-1030-flaky-tests-and-flake-record.md`, section 9).
**Decision this prompt carries out:** the Architect's consult of 2026-11-30 (`9b8315f9`, option C): repair items 1 to 3 in a small slice S1c and record item 4 as a stated limit. F8 and S1b-R2-1 and P3-a go here; P3-b is a known limit on #1967's completion comment; F7 stays on #1968.
**File in the repository:** `prompts/bf-1030-s1c-gate-tooling-repairs.md`.
**Base:** this worktree's HEAD `0380cb3a` (head of `fix/bf-1031-trim-rules-and-s1b-supervisor-test-20261130`; main `53fb5cfd` plus the S1b prompt `73df9d09`, S1b `ca990edb`, R1 `31001160` and the BF-1031 prompt). Blobs at the base:

| File | Blob |
|---|---|
| `scripts/_gate_pytest_plugin.py` | `fc49cd7aef590e96ca8795b431749cf64823244e` |
| `tests/test_bf1030_flake_record.py` | `8be31cd3c360d6ced43d7cf523a2dab3fefe548f` |
| `tests/test_run_test_gate.py` | `3cf8f7b39e6cf3d57684db30c062bc7fd9252acf` |
| `PROGRESS.md` | `363fa0145dffa4a9bfb0bbfc0a63cbb84d630dbc` |
| `DECISIONS.md` | `b89398f2d789004fba0941bb9777cd5818f2908c` |

**What S1c comprises.** R1 (already committed, `31001160`: the flake record names #1523 and F-757 for two lost-worker entries, and `watch.after_commit` is `53fb5cfd...`) and the three repairs below. The batch is therefore **S1b, S1c and BF-1031**: three items, the batch limit.
**Number:** BF-1030 is #1967's own number. Nothing new is allocated.
**Dependencies:** S1b (`ca990edb`) is in the base; section 5's docstring pairs edit its function's docstring. Nothing depends on BF-1031 (built in another worktree; not part of this prompt).
**Estimated tests:** 3 added (2 in `tests/test_bf1030_flake_record.py`, 1 in `tests/test_run_test_gate.py`, skipped off Windows). 0 removed, 0 rewritten.
**Scope:** gate tooling only: `scripts/_gate_pytest_plugin.py`, two test files, two tracker files and the regenerated ledger pair. No `src/` change, no config, no `pyproject.toml` change, no vessel restart.
**Line endings:** the working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf` for all five files). The blocks below are LF, so match after normalising. All text is ASCII.

## 1. Problem

Three defects found in the BF-1030 and S1b reviews, all in the gate's own tooling:

1. **F8 (P2, injected-only reach).** `_note_failure` (`scripts/_gate_pytest_plugin.py:215-225`) builds the record in one `try` and returns on any exception (`:224-225`). `_failure_text` (`:205-212`) renders the crash text; if that raises (a `longrepr` whose `reprcrash` or `__str__` raises), the node vanishes from `<stem>.failures.jsonl`. The wrapper then reads a shorter list as fact (`scripts/run_test_gate.py:1614-1634`, `_read_failed_nodeids`): a red run whose only failure vanished records `failed_nodeids == []`. The same silent return covers a report whose outcome (`failed`) cannot be read; the module comment (`:187-188`) claims such a fault is read as "no record", which is true only when the whole file is lost.
2. **S1b-R2-1 (P2, ordinary reach).** `_process_exists` (`tests/test_run_test_gate.py:1652-1670`) runs a PowerShell probe on Windows with no timeout (`:1654-1664`). A stalled probe holds its caller until pytest's 180 s timeout (`pyproject.toml:190`). It is called 15 times on 13 lines (table in section 2), including a `finally` (`:1856`) where a raise would skip the `taskkill`.
3. **P3-a (wording).** S1b's docstring says the surviving child "lives for up to its own 120 s ceiling" (`:1897-1898`). The child's timer starts after it publishes its pid (`:1908-1910`) and checks its deadline before each 0.1 s sleep (`:1911-1912`), so it lives about 120 s after publishing, not "up to 120 s". The docstring's statement that a probe has no timeout (`:1891-1892`) also becomes false with repair 2.

## 2. Solution

**F8.** Read the outcome, node id and phase in one guard; render the text in a second. A failure whose text cannot be rendered keeps `nodeid` and `when`, and its `message` is the fixed string `failure text not rendered: <ExceptionTypeName>` (a string, so `scripts/gate_flake_record.py:237` and `:107-108` accept it). A report whose outcome, node id or phase cannot be read is not dropped silently: it counts a fault, and a fault withholds the whole failures file, exactly as `_OUTCOME_FAULTS` already withholds the passed file (`:228-239`, `:248-252`; contract section 3, line 64). The wrapper reads a missing file as "no record" (`null`), never as "none failed" (`scripts/run_test_gate.py:1617-1624`). Decision on the question "is the silent return still right?": no. A dropped node makes the list shorter and is read as fact; the passed file's rule is the precedent.

In practice only `failed` can fault there: `pytest_runtest_logreport` reads `report.when` (`:276`) and, for a call report, `report.nodeid` (`:280`) before `_note_failure` runs, unguarded, so a fault in either propagates out of the hook before this code. That pre-existing path is not changed (section 14).

**The probe.** `_process_exists` builds its command, then calls `subprocess.run(..., timeout=_PROBE_TIMEOUT_S)` with `_PROBE_TIMEOUT_S = 30`. On `subprocess.TimeoutExpired` it raises `AssertionError("liveness probe of pid <pid>: no answer within 30 s")` (`from None`), never returns False: returning False would let `assert not _process_exists(pid)` pass on a probe that never answered. The POSIX branch (`os.kill(pid, 0)`) is unchanged. Each call site at the base:

| Line(s) | Test | Kind | With the repair |
|---|---|---|---|
| `:1703` (2 calls) | `test_terminate_process_tree_reaps_child_and_grandchild` | wait loop (5 s) | a raise ends the wait as a failure; its `finally` still terminates the tree |
| `:1706`, `:1707` | same | assertion | fails with the probe's message |
| `:1852` | `test_streaming_supervisor_kills_resistant_orphan_after_leader_exits` | assertion | fails with the probe's message |
| `:1856` | same | cleanup (`finally`) | **probe removed** (section 4): the cleanup kills the orphan's pid without asking first |
| `:1953` | `test_supervisor_parent_death_terminates_child` (S1b) | assertion | fails with the probe's message |
| `:1994`, `:1997` | same | cleanup observation | already inside `try`/`except Exception` (`:1990-2003`): the raise becomes the `could not be observed` note. **No code change.** |
| `:2101` | `test_wrapper_hard_death_cleans_command_worktree_registration_and_lock` | wait loop (20 s) | a raise ends the wait as a failure; its `finally` still kills the wrapper and removes the gate tree |
| `:2107` | same | assertion | fails with the probe's message |
| `:2167` (2 calls) | `test_supervisor_posix_signal_terminates_command_and_descendant` | wait loop (5 s) | POSIX only (`skipif(os.name == "nt")`, `:2121`): the Windows branch is never taken |
| `:2170`, `:2171` | same | assertion | POSIX only, unchanged |

**The orphan cleanup (`:1853-1867`).** The decision said a timed-out probe in the `finally` must count as "alive" so the kill still runs. The smallest form of that is to drop the probe: the `finally` kills the pid whenever the pid file exists. Killing a pid that is gone is harmless (`taskkill ... check=False`; `ProcessLookupError` is caught). Pid reuse is no worse: the old probe-then-kill would also kill a reused pid, after a longer window (a PowerShell start).

**S1b's docstring.** Two pairs correct the two sentences. S1b's function code is unchanged: its reviewed text changes only in those docstring lines, so the delta review is small. S1b's prompt (`prompts/bf-1030-s1b-supervisor-parent-death-test.md`) is a historical record and is not edited.

**Bounds after the repair.** Each probe ends within about 30 s (plus `subprocess.run`'s kill-and-drain of the timed-out PowerShell). S1b's observation (deadline 10 s, checked between probes, `:1993-1997`) ends within about 40 s.

**Heavier designs rejected:**
- Catch the probe's `AssertionError` in the orphan `finally` and treat it as alive: the same effect with one more branch, and a mutant (put the bare call back) that no test can kill.
- A probe through `ctypes` (`OpenProcess`/`GetExitCodeProcess`) instead of PowerShell: faster and needs no timeout, but rewrites a shared helper five tests rely on; not needed to bound it.
- Return a tri-state (alive, gone, unknown) from the helper: every call site would change; a raise gives the same "unknown is a failure" with no call-site edits.
- Wrap all of `pytest_runtest_logreport` in a fault guard: the unguarded `when`/`nodeid` reads predate BF-1030 and have no observed reach (section 14).

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | On `0380cb3a`, in this order: A1, A2, A3 (section 5.1); B1 (5.2); C1 (5.3); C2 (5.4); C3, C4 (5.5); P-1, P-2 (section 10); the ledger regeneration (section 10). Focused command (section 6). Mutation rows (section 7). Commit: `BF-1030 S1c: keep unrenderable failures in the record and bound the liveness probe (Refs #1967)`. No number is allocated. |
| 2 | Orchestrator | One consolidated focused check on the frozen candidate. Diff Reviewer: **delta review** of this commit only (properties below). S1b's READY review stands; its function is re-reviewed only in the two docstring hunks C3 and C4. |
| 3 | Orchestrator | The batch's canonical gate (section 8), push, CI, merge. |

**Diff Reviewer: scope and properties to verify** (delta review of the S1c commit). Scope: the diff of the S1c commit against `0380cb3a`.
- (a) `_note_failure` never drops a failed report silently: a render fault records `nodeid`, `when` and a string `message` naming the exception type; an outcome, node-id or phase fault counts `_FAILURE_FAULTS`, and `_failures_body` then returns None so no failures file is written. It never raises (the one residual: an exception class whose metaclass makes `__name__` raise, section 14).
- (b) The failures file's keys and types are unchanged (`nodeid`, `when`, `message`, all strings; sorted by node id; contract section 11), so `_read_failed_nodeids` (`scripts/run_test_gate.py:1614`) and `_messages` (`scripts/gate_flake_record.py:225`) accept every line the controller writes, and a missing file is read as `null`.
- (c) `_process_exists` never returns False for a probe that gave no answer. The Windows call passes `timeout=30`; `TimeoutExpired` becomes an `AssertionError` naming the pid and the seconds. The POSIX branch is byte-equal.
- (d) Every call site behaves as the section 2 table says: in particular S1b's observation turns the raise into its `could not be observed` note with no change to its code, and the orphan `finally` contains no `_process_exists` call and still kills on both branches.
- (e) In `test_supervisor_parent_death_terminates_child`, only the docstring lines of C3 and C4 change, and each new statement is true of the code (the 30 s probe bound and the 40 s observation bound; the child's deadline starts after it publishes its pid and is checked before each 0.1 s sleep).
- (f) Each of the three new tests fails on the base (section 7, S1c-R1 and S1c-M4/M5), and none depends on order or shared state (fresh plugin module per test; `monkeypatch` restores `subprocess.run`).

The consumers that must accept the change: pytest 9.0.3 under the gate (`addopts = "-n 16 --dist=loadfile"`, `pyproject.toml:196`; the wrapper runs 12 workers), the gate wrapper's readers of the failures file, `scripts/gate_flake_record.py --check`, and Linux CI (`.github/workflows/ci.yml`), where the new probe test is skipped and the POSIX branch is unchanged.

## 4. Builder: may and may not

**May:**
- adjust the wording of a comment or docstring it adds, keeping every fact the properties in section 3 name.

**May not:**
- change any code line of `test_supervisor_parent_death_terminates_child` (only C3 and C4 touch it, docstring only), or edit `prompts/bf-1030-s1b-supervisor-parent-death-test.md`;
- change `_failure_text`, `pytest_runtest_logreport`, `_note_outcome`, `_passed_body`, `_write_beside` or anything else in the plugin outside A1 to A3;
- change any other call site of `_process_exists`, its POSIX branch, or any window (the 5 s, 20 s and 10 s waits, the 0.2 s and 0.05 s polls);
- change `scripts/run_test_gate.py`, `scripts/gate_flake_record.py`, `docs/development/gate-flake-record.json`, `scripts/_gate_process_supervisor.py`, `pyproject.toml` or anything under `src/`;
- add a retry, skip or mark other than the new test's `skipif`;
- commit a mutant or a `.mutbak` file.

A SEARCH that does not match once is a hard stop: report it to the Architect and do not improvise.

## 5. Implementation

### Section 1: the plugin's failure record (`scripts/_gate_pytest_plugin.py`)

**A1** (the module comment and the fault counter, `:187-191`)

SEARCH:
```
# file for the manifest's ``failed_nodeids``. Measurement only: a fault drops the record or the
# file, which the wrapper reads as "no record" (null), never as "no failures".
_FAILURES: dict[str, dict[str, str]] = {}
_FAILURES_SUFFIX = ".failures.jsonl"
_FAILURE_TEXT_LIMIT = 500
```
REPLACE:
```
# file for the manifest's ``failed_nodeids``. Measurement only: a report whose outcome, node id or
# phase cannot be read, or a fault while writing, leaves no file, which the wrapper reads as "no
# record" (null), never as "no failures". S1c: a failure whose crash text cannot be rendered keeps
# its node id and phase, and its message names the exception type.
_FAILURES: dict[str, dict[str, str]] = {}
_FAILURES_SUFFIX = ".failures.jsonl"
_FAILURE_TEXT_LIMIT = 500
_FAILURE_FAULTS = 0
```

**A2** (`_note_failure`, `:215-225`)

SEARCH:
```
def _note_failure(report: Any) -> None:
    """Record a failed report's node once, with its first failure; never raises (measurement only)."""
    try:
        if report.failed and report.nodeid not in _FAILURES:
            _FAILURES[report.nodeid] = {
                "nodeid": str(report.nodeid),
                "when": str(report.when),
                "message": _failure_text(report),
            }
    except Exception:
        return
```
REPLACE:
```
def _note_failure(report: Any) -> None:
    """Record a failed report's node once, with its first failure; never raises (measurement only).

    BF-1030 S1c (#1967): a report whose outcome, node id or phase cannot be read counts a fault, which
    withholds the failures file. A failure whose crash text cannot be rendered keeps its node id and
    phase, and its message names the exception type.
    """
    global _FAILURE_FAULTS
    try:
        if not report.failed:
            return
        nodeid = str(report.nodeid)
        when = str(report.when)
    except Exception:
        _FAILURE_FAULTS += 1
        return
    if nodeid in _FAILURES:
        return
    try:
        message = _failure_text(report)
    except Exception as fault:
        message = f"failure text not rendered: {type(fault).__name__}"
    _FAILURES[nodeid] = {"nodeid": nodeid, "when": when, "message": message}
```

**A3** (`_failures_body`, `:242-245`)

SEARCH:
```
def _failures_body() -> str:
    return "".join(
        json.dumps(_FAILURES[nodeid], sort_keys=True, ensure_ascii=True) + "\n" for nodeid in sorted(_FAILURES)
    )
```
REPLACE:
```
def _failures_body() -> str | None:
    """The failures file's text, or None after a failure fault: no file, so this run is no record."""
    if _FAILURE_FAULTS:
        return None
    return "".join(
        json.dumps(_FAILURES[nodeid], sort_keys=True, ensure_ascii=True) + "\n" for nodeid in sorted(_FAILURES)
    )
```

Notes: `_write_beside` already takes `Callable[[], str | None]` and writes nothing for None (`:255-263`). Each test loads a fresh plugin module (`tests/test_bf1030_flake_record.py:26`), so the counter starts at 0 per test; in a gate run it lives in the controller process only.

### Section 2: the F8 seam tests (`tests/test_bf1030_flake_record.py`)

**B1** (inserted before `test_an_unwritable_destination_never_fails_the_session`, `:464-466`)

SEARCH:
```
def test_an_unwritable_destination_never_fails_the_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_unwritable", PLUGIN)
    blocker = tmp_path / "a-file"
```
REPLACE:
```
class _UnrenderableCrash:
    """A failure representation whose crash text cannot be rendered."""

    @property
    def reprcrash(self) -> Any:
        raise RuntimeError("bf1030 planted render fault")


def test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1c (F8): the node and its phase stay in the record, and the message names the exception type."""
    plugin = _load("gate_plugin_bf1030_unrenderable", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(
        _report("t/test_x.py::test_unrenderable", when="setup", failed=True, longrepr=_UnrenderableCrash())
    )
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {"message": "boom", "nodeid": "t/test_x.py::test_bad", "when": "call"},
        {"message": "failure text not rendered: RuntimeError", "nodeid": "t/test_x.py::test_unrenderable",
         "when": "setup"},
    ]


def test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """S1c (F8): a report that may have failed but cannot be read is no record, never a shorter list of failures."""
    plugin = _load("gate_plugin_bf1030_failure_fault", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))
    plugin.pytest_runtest_logreport(_FaultingReport())

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    assert not (tmp_path / "run.failures.jsonl").exists()


def test_an_unwritable_destination_never_fails_the_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_unwritable", PLUGIN)
    blocker = tmp_path / "a-file"
```

Why each fails on the base: `_UnrenderableCrash.reprcrash` raises `RuntimeError`, which `getattr(longrepr, "reprcrash", None)` (`scripts/_gate_pytest_plugin.py:208`) does not swallow, so the base drops `test_unrenderable` and the list holds only `test_bad`. `_FaultingReport` (`tests/test_bf1030_flake_record.py:361-371`, a call report whose `failed` raises) reaches `_note_failure` (`when == "call"` short-circuits `:276-277`; `nodeid` is readable at `:280`), and the base returns silently, so the file is written with `test_bad`.

### Section 3: the liveness probe and its seam test (`tests/test_run_test_gate.py`)

**C1** (`_process_exists`, `:1652-1670`; the new test follows it)

SEARCH:
```
def _process_exists(process_id: int) -> bool:
    if os.name == "nt":
        completed = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                f"if (Get-Process -Id {process_id} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}",
            ],
            check=False,
            capture_output=True,
        )
        return completed.returncode == 0
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True
```
REPLACE:
```
_PROBE_TIMEOUT_S = 30


def _process_exists(process_id: int) -> bool:
    """Whether *process_id* exists. On Windows a PowerShell probe answers, bounded at 30 s.

    BF-1030 S1c (#1967): a probe that times out raises ``AssertionError`` naming the pid and the seconds; it never
    returns False, so ``assert not _process_exists(pid)`` cannot pass on a probe that gave no answer. In a wait loop
    the raise ends the wait as a failure; a cleanup that must go on catches it.
    """
    if os.name == "nt":
        command = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            f"if (Get-Process -Id {process_id} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}",
        ]
        try:
            completed = subprocess.run(command, check=False, capture_output=True, timeout=_PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"liveness probe of pid {process_id}: no answer within {_PROBE_TIMEOUT_S} s") from None
        return completed.returncode == 0
    try:
        os.kill(process_id, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.skipif(os.name != "nt", reason="the PowerShell probe is the Windows branch")
def test_a_liveness_probe_that_times_out_raises_instead_of_reading_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    """BF-1030 S1c (#1967): the probe passes its timeout, and a probe that times out fails; it never reads as gone."""
    seen: dict[str, object] = {}

    def stalled(command: list[str], **kwargs: object) -> object:
        seen.update(kwargs)
        raise subprocess.TimeoutExpired(command, 0)

    monkeypatch.setattr(subprocess, "run", stalled)

    with pytest.raises(AssertionError, match=r"pid 4242: no answer within 30 s"):
        _process_exists(4242)
    assert seen.get("timeout") == 30
```

### Section 4: the resistant-orphan test's cleanup (`tests/test_run_test_gate.py`)

**C2** (`:1854-1867`)

SEARCH:
```
        if pid_file.exists():
            orphan_pid = int(pid_file.read_text())
            if _process_exists(orphan_pid):
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(orphan_pid), "/T", "/F"],
                        check=False,
                        capture_output=True,
                    )
                else:
                    try:
                        os.kill(orphan_pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
```
REPLACE:
```
        if pid_file.exists():
            orphan_pid = int(pid_file.read_text())
            # BF-1030 S1c (#1967): no liveness probe here. A probe that times out raises, which would skip the
            # kill; killing a pid that is already gone is harmless (taskkill reports it, ProcessLookupError is caught).
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(orphan_pid), "/T", "/F"],
                    check=False,
                    capture_output=True,
                )
            else:
                try:
                    os.kill(orphan_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
```

### Section 5: S1b's docstring (`tests/test_run_test_gate.py`, `test_supervisor_parent_death_terminates_child`)

**C3** (the probe bound, `:1890-1892`)

SEARCH:
```
    and polls that pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight
    is not cut short. On Windows each probe is a PowerShell with no timeout, so a stalled probe holds the cleanup until
    it returns; pytest's 180 s timeout is the outer bound. The poll only looks; it never sends a signal. Each of these
```
REPLACE:
```
    and polls that pid until it is gone, for about 10 s. The deadline is checked between probes, so a probe in flight
    is not cut short. Each probe is bounded at 30 s; one that times out raises, ending the observation with a note,
    so the observation ends within about 40 s. The poll only looks; it never sends a signal. Each of these
```

**C4** (P3-a, `:1896-1898`)

SEARCH:
```
    an unmodified supervisor that takes two faults: a supervisor ended without joining its child (killed, or
    terminated on Windows) and a stop file that could not be created. The child then lives for up to its own 120 s
    ceiling, and the test reports it.
```
REPLACE:
```
    an unmodified supervisor that takes two faults: a supervisor ended without joining its child (killed, or
    terminated on Windows) and a stop file that could not be created. The child then lives until about 120 s after
    it published its pid (its own deadline, checked before each 0.1 s sleep), and the test reports it.
```

The next docstring line after C3 (`:1893`, `operations catches ``Exception`` and records a note. ...`) continues "Each of these" unchanged.

## 6. Tests (named)

| Test | Property | Fails on the base because |
|---|---|---|
| `tests/test_bf1030_flake_record.py::test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase` | A render fault keeps `nodeid` and `when`; `message` is `failure text not rendered: RuntimeError`; a normal failure beside it is unchanged. | the base drops the node |
| `tests/test_bf1030_flake_record.py::test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file` | A report whose outcome cannot be read leaves no failures file (read as `null`), never a shorter list. | the base writes the file with `test_bad` only |
| `tests/test_run_test_gate.py::test_a_liveness_probe_that_times_out_raises_instead_of_reading_gone` (Windows; skipped elsewhere) | The probe passes `timeout=30`; `TimeoutExpired` becomes an `AssertionError` naming the pid and 30 s, never False. | the base passes no `timeout` and lets `TimeoutExpired` escape `pytest.raises(AssertionError)` |

The orphan cleanup change (C2) and the docstring pairs (C3, C4) have no test of their own: C2 removes a call rather than adding a branch (acceptance 4 checks it by Grep), and no test pins the docstring.

**Focused command** (Builder, after section 5; orchestrator, on the frozen candidate):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py tests/test_bf1006_gate_worker_exit_log.py "tests/test_run_test_gate.py::test_a_liveness_probe_that_times_out_raises_instead_of_reading_gone" "tests/test_run_test_gate.py::test_terminate_process_tree_reaps_child_and_grandchild" "tests/test_run_test_gate.py::test_streaming_supervisor_kills_resistant_orphan_after_leader_exits" "tests/test_run_test_gate.py::test_supervisor_parent_death_terminates_child" "tests/test_run_test_gate.py::test_wrapper_hard_death_cleans_command_worktree_registration_and_lock" "tests/test_run_test_gate.py::test_read_failed_nodeids_tells_no_record_from_no_failure" "tests/test_run_test_gate.py::test_main_records_exactly_the_failed_nodes_and_which_the_record_lists" -q -n 0 -p no:randomly
```
Expected on Windows: 0 failed. `tests/test_bf1030_flake_record.py` gives 33 passed (31 at the base, as the orchestrator measured on R1, plus 2); the seven named `test_run_test_gate.py` nodes pass; `tests/test_bf1006_gate_worker_exit_log.py` passes as at the base (the Builder records its count before and after; it must not move). Then `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check` exits 0.

**Collection counts.** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py tests/test_run_test_gate.py --collect-only -q -n 0` before and after: `tests/test_bf1030_flake_record.py` 31 then 33; `tests/test_run_test_gate.py` N then N+1 (the Builder records N; by Grep the file has 84 `def test_` functions at the base, some parametrized). The Architect did not run pytest (drafting call).

## 7. Mutation rows

Targeted, because the acceptance criteria require each new test to fail without its change (Testing Standards: baseline first, single-line anchors, in place with `.mutbak`, restore after each row; at the end `git diff --stat scripts/ tests/` shows only the section 5 changes). One campaign of record: the Builder records the sha256 of `scripts/_gate_pytest_plugin.py` and `tests/test_run_test_gate.py` before it; a later candidate with equal hashes does not repeat it.

Command for the F8 rows: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py -q -n 0 -p no:randomly`. Command for the probe rows: `d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_run_test_gate.py::test_a_liveness_probe_that_times_out_raises_instead_of_reading_gone" -q -n 0 -p no:randomly`.

| Row | Mutant (one edit, then restore) | Expected |
|---|---|---|
| S1c-M0 (baseline) | none | Both commands pass (33 passed; 1 passed). |
| S1c-R1 (the old one-`try` shape) | Replace `scripts/_gate_pytest_plugin.py` with its base blob: `git show 0380cb3a:scripts/_gate_pytest_plugin.py` written over the file (whole-file revert; restore from `.mutbak`). | Killed: `test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase` (only `test_bad` listed) and `test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file` (the file exists). Every other test in the file passes. |
| S1c-M1 | `        message = f"failure text not rendered: {type(fault).__name__}"` becomes `        return`. | Killed: `test_a_failure_whose_text_cannot_be_rendered_keeps_its_node_and_phase` (node missing). |
| S1c-M2 | `    if _FAILURE_FAULTS:` becomes `    if False:`. | Killed: `test_a_report_whose_outcome_cannot_be_read_withholds_the_failures_file` (file written). |
| S1c-M3 | `        _FAILURE_FAULTS += 1` becomes `        pass`. | Killed: the same test. |
| S1c-M4 (drop the timeout) | `            completed = subprocess.run(command, check=False, capture_output=True, timeout=_PROBE_TIMEOUT_S)` becomes the same line without `, timeout=_PROBE_TIMEOUT_S`. | Killed at `assert seen.get("timeout") == 30`. |
| S1c-M5 (a timeout reads as gone) | `            raise AssertionError(f"liveness probe of pid {process_id}: no answer within {_PROBE_TIMEOUT_S} s") from None` becomes `            return False`. | Killed: `DID NOT RAISE`. |

Not a row: "let the `finally` call raise" (the decision's third helper mutant). After C2 the orphan `finally` makes no probe call, so there is nothing to mutate; acceptance 4 checks the absence. The docstring wording (C3, C4) is pinned by no test (section 13), so it has no row.

Runtimes: each row a few seconds (no real subprocess in the three new tests).

## 8. Gate and completion

- **Gate.** S1c rides the batch's one canonical gate with S1b and BF-1031 (three items, the limit). Nothing in S1c depends on BF-1031 or the reverse. Condition: S1c's delta review has converged before the batch tree is frozen; if it has not, the gate is not held for S1c, which then gets its own receipted gate, `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1030-s1c --receipt logs/gates/bf-1030-s1c.receipt.json`. Accept the gate only with exit 0, `failed_nodeids == []` and the manifest's `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- **#1967.** The orchestrator adds an S1c checklist line, and its completion comment lists P3-b as a known limit: building one of S1b's cleanup notes can itself raise (the docstring says so, `:1893-1894`). #1967 stays open until the contract's completion rule is met (section 9 of the contract; the R1 watch counts 20 canonical runs after `53fb5cfd`).

## 9. What this does NOT change

- F7 (a falsey `selection`) stays on #1968 (AD-1391). BF-1030's other recorded blind spots are not in this slice.
- P3-b: building a note in S1b's cleanup can raise; a stated limit, no change.
- `_failure_text`, `_note_outcome`, `_passed_body`, `_write_beside`, `pytest_runtest_logreport` (its unguarded reads of `when` and `nodeid`, `:276-280`, section 14), the worker manifest, and the failures file's keys, types and order.
- `scripts/run_test_gate.py`, `scripts/gate_flake_record.py`, `docs/development/gate-flake-record.json`, `scripts/_gate_process_supervisor.py`, `pyproject.toml`, `config/`, anything under `src/`. No vessel restart.
- Every call site of `_process_exists` except the orphan `finally` (`:1856`); every window and poll interval; the POSIX branch.
- The code of `test_supervisor_parent_death_terminates_child`, and S1b's prompt.

## 10. Tracking

Two pairs, applied by the Builder after section 5 and in this order. Each SEARCH occurs exactly once at `0380cb3a` (section 12). Both files are CRLF in the working copy; the blocks are LF.

**P-1** (`PROGRESS.md`, the BF-1030 entry, its "Deterministic (S1)" list; S1b's line loses the sentence that S1c makes false)

SEARCH:
```
  - The supervisor's parent-death test (S1b) starts the supervisor itself, cleans up only processes it holds and, after cleanup, looks at the child's pid instead of inferring its state: a survivor is reported, not prevented. The Windows liveness probe has no timeout (a shared residual, recorded).
```
REPLACE:
```
  - The supervisor's parent-death test (S1b) starts the supervisor itself, cleans up only processes it holds and, after cleanup, looks at the child's pid instead of inferring its state: a survivor is reported, not prevented.
  - Gate tooling repairs (S1c). The tests' Windows liveness probe has a 30 s timeout, and a probe that times out fails the test instead of reading "gone"; the resistant-orphan test's cleanup kills the orphan's pid without probing it first. The gate plugin's controller keeps a failed node whose crash text cannot be rendered (its message names the exception type), and a report whose outcome cannot be read withholds the failures file, as one already withholds the passed file. The flake record names #1523 for two lost-worker entries and starts its 20-run watch at `53fb5cfd`.
```

**P-2** (`DECISIONS.md`, the BF-1030 entry, after its last bullet)

SEARCH:
```
- *S1b, observe, do not infer.* The supervisor's parent-death test was split off as slice S1b at S1's second brake (`Design: holds`). At the S1b brake, R1: after cleanup the test looks at the child's pid, because each review round had found another path where reading the child's state from how the supervisor ended was wrong. The bound on that observation got a one-step repair, not R2: its unbounded part is the shared Windows probe's missing timeout, which R2 would call the same way. R2 (widen the base test's two 5 s windows) stays the decided fallback.
```
REPLACE:
```
- *S1b, observe, do not infer.* The supervisor's parent-death test was split off as slice S1b at S1's second brake (`Design: holds`). At the S1b brake, R1: after cleanup the test looks at the child's pid, because each review round had found another path where reading the child's state from how the supervisor ended was wrong. The bound on that observation got a one-step repair, not R2: its unbounded part is the shared Windows probe's missing timeout, which R2 would call the same way. R2 (widen the base test's two 5 s windows) stays the decided fallback.
- *S1c, the review's repairs.* The shared liveness probe gets a 30 s timeout, and a timeout raises: returning False would let `assert not _process_exists(pid)` pass on a probe that never answered. The resistant-orphan cleanup drops its probe and always kills, because a raise in its `finally` would skip the kill and killing a pid that is gone is harmless. In the gate plugin, a failure whose text cannot be rendered keeps its node and phase; a report whose outcome cannot be read withholds the failures file, the passed file's rule, because a shorter list would be read as fact. Stated limit, not repaired: building one of S1b's cleanup notes can itself raise. F7 stays on #1968.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated by the Builder, not hand-edited: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` (exit 0), then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`. Expected to move: only the report's `PROGRESS.md:<line>` references after line 7 (P-1 adds one line there; they shift by 1; the report cites no `DECISIONS.md` line) and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none. #1967's S1c checklist line and completion comment: orchestrator, under section 8.

## 11. Acceptance criteria

1. On `0380cb3a`, the Builder applied A1, A2, A3, B1, C1, C2, C3, C4, P-1, P-2 in that order; each SEARCH matched once; then regenerated the ledger (section 10). `gen_ad_ledger.py --check` exits 0, `tests/test_ad1184_ad_ledger.py` passes, and the ledger pair moved only as section 10 says. No number was allocated.
2. The focused command passes with 0 failed, `tests/test_bf1030_flake_record.py` gives 33 passed, and `scripts/gate_flake_record.py --check` exits 0. The collection counts move as section 6 says.
3. S1c-R1 and S1c-M1 to S1c-M5 are killed as section 7 says; S1c-M0 passes.
4. In `test_streaming_supervisor_kills_resistant_orphan_after_leader_exits`, the `finally` contains no `_process_exists(` (Grep over the function's line range); `_process_exists(` appears on 12 lines of `tests/test_run_test_gate.py` outside the helper's own definition and the new test (was 13).
5. `git diff 0380cb3a -- tests/test_run_test_gate.py` touches `test_supervisor_parent_death_terminates_child` only in the docstring lines of C3 and C4.
6. No file outside `scripts/_gate_pytest_plugin.py`, `tests/test_bf1030_flake_record.py`, `tests/test_run_test_gate.py`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json` changes; no `.mutbak` file is left.
7. The Diff Reviewer's properties (a) to (f) hold (section 3).
8. The gate meets section 8.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Verified Against Codebase (2026-11-30, at `0380cb3a`)

| Claim | Command | Hit |
|---|---|---|
| base | `git log --oneline -6` | `0380cb3a`, `31001160`, `ca990edb`, `73df9d09`, `53fb5cfd` (merge of #1983), `87083cab` |
| blobs | `git ls-tree HEAD <five files>` | the table in the header |
| CRLF working copies | `git ls-files --eol <five files>` | `i/lf w/crlf` for all five |
| A1 SEARCH, once | Grep `# file for the manifest's ``failed_nodeids``` in `scripts/_gate_pytest_plugin.py` | `:187` only; `:188-191` follow as quoted |
| A2 SEARCH, once | Grep `def _note_failure` | `:215` only; body `:216-225` as quoted |
| A3 SEARCH, once | Grep `def _failures_body` | `:242` only; `:243-245` as quoted |
| `_failure_text` reads `reprcrash` via `getattr` | Read `:205-212` | `:208` `message = getattr(getattr(longrepr, "reprcrash", None), "message", None)` |
| hook order and unguarded reads | Read `:275-283` | `:276` `terminal = report.when == "call" or (`; `:280` `_EXECUTED_NODES.add(report.nodeid)`; `:282` `_note_failure(report)` |
| passed-file precedent | Read `:228-252` | `:239` `_OUTCOME_FAULTS += 1`; `:250-251` `if _OUTCOME_FAULTS: return None` |
| `_write_beside` accepts None | Read `:255-263` | `build: Callable[[], str \| None]`; `if body is None: return` |
| controller writes the failures file | Grep `_write_beside(` | `:293` `_write_beside(Path(output_dir), _FAILURES_SUFFIX, _failures_body)` |
| wrapper reads a missing file as null | Read `scripts/run_test_gate.py:1614-1634` | `except (OSError, ValueError): return None` |
| record keeps string messages only | Grep `message` in `scripts/gate_flake_record.py` | `:107-108` `.message is not a string`; `:237` `isinstance(record.get("message"), str)` |
| keys pinned | Grep in the contract | `prompts/bf-1030-flaky-tests-and-flake-record.md:3097` "with the keys `nodeid`, `when` and `message`" |
| B1 SEARCH, once | Grep `def test_an_unwritable_destination_never_fails_the_session` in `tests/test_bf1030_flake_record.py` | `:464` only |
| `_FaultingReport`, `_report`, `_load`, imports | Read `:352-371`; Grep `^from\|^import` | `_report` `:352`; `_FaultingReport.failed` raises `:369-371`; `from typing import Any, Callable` `:12`; `SimpleNamespace` `:11`; `json` `:8` |
| record test count at base | `git show --stat 31001160` (orchestrator's note) | "the record test file gives 31 passed" |
| C1 SEARCH, once | Grep `def _process_exists` in `tests/test_run_test_gate.py` | `:1652` only; body `:1653-1670` as quoted |
| helper call sites | Grep `_process_exists\(` | `:1703` (2), `:1706`, `:1707`, `:1852`, `:1856`, `:1953`, `:1994`, `:1997`, `:2101`, `:2107`, `:2167` (2), `:2170`, `:2171` (plus `:1652`, the definition) |
| owning tests and marks | Grep `^def test_\|^@pytest` | `:1673`, `:1794`, `:1870`, `:2025` unmarked; `:2121` `skipif(os.name == "nt", ...)` on `:2122` |
| C2 SEARCH, once | Grep `if _process_exists(orphan_pid):` | `:1856` only (12-space `if pid_file.exists():` at `:1991` is S1b's and does not match the 8-space block) |
| S1b's observation catches `Exception` | Read `:1989-2003` | `:2002` `except Exception as fault:`; `:2003` `could not be observed` |
| C3 SEARCH, once | Grep `PowerShell with no timeout` | `:1891` only |
| C4 SEARCH, once | Grep `lives for up to its own 120 s` | `:1897` only |
| child's deadline after publication | Read `:1906-1912` | `os.replace(staging, pid_file)` then `end = time.monotonic() + 120`; `while not stop.exists() and time.monotonic() < end:` / `time.sleep(0.1)` |
| imports available | Grep `^import\|^from` | `os` `:7`, `signal` `:9`, `subprocess` `:11`, `pytest` `:17` |
| pytest timeout and workers | Grep `^timeout\|^addopts` in `pyproject.toml` | `:190` `timeout = 180`; `:196` `addopts = "-n 16 --dist=loadfile"` |
| P-1 SEARCH, once | Grep `The Windows liveness probe has no timeout` in `PROGRESS.md` | `:7` only |
| P-2 SEARCH, once | Grep `S1b, observe, do not infer` in `DECISIONS.md` | `:21` only |
| R1 contents | `git show --stat 31001160` | `gate-flake-record.json` 5+/5-; two entries name #1523 (F-757); `after_commit` `53fb5cfd...` (record `:14`) |

## 13. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other code calls `_note_failure`, `_failures_body` or reads `_FAILURES` | Grep `_failures_body\|_FAILURES\b\|_OUTCOME_FAULTS\|_note_failure` over `{scripts,tests}/**/*.py` | plugin `:189`, `:202`, `:215-219`, `:230`, `:239`, `:242-244`, `:250`, `:282`, `:293`; other hits are unrelated test-local names (`_FAILURES` in `test_ad1137_doctor.py`, `test_ad1326_procedure_judge.py`) | yes |
| No test scans the source text of `_note_failure` or `_process_exists` | Grep `_gate_pytest_plugin\|test_run_test_gate\.py` over `tests/` | module loads (`test_bf1030_flake_record.py:18`, `test_bf1006_gate_worker_exit_log.py:26`, `test_gate_timing.py:30`, `test_ci_shards.py:30,413` digest parity), file lists (`test_run_test_gate.py:78-86`, `test_ad1270f_impact_selector.py:1611`); no text assertion on either function | yes |
| `_process_exists` is used only in `tests/test_run_test_gate.py` | Grep `_process_exists\(` over `{scripts,tests}/**/*.py` | only that file | yes |
| The new names are free | Grep `_FAILURE_FAULTS\|_PROBE_TIMEOUT\|failure text not rendered\|liveness probe` over `{scripts,tests}/**/*.py` | none in either file (unrelated `liveness probe` in `test_bf242_jetstream_liveness.py:1`, `*_PROBE_TIMEOUT_S` in other modules' namespaces) | yes |
| No test pins the docstring wording of C3/C4 | covered by the second row (no source-text test of `test_run_test_gate.py`) | none | yes |
| No consumer requires the failures file to exist after an unreadable report | Grep `_FaultingReport` | only `test_bf1030_flake_record.py:361`, `:457`, whose test asserts the passed file only (`:461`) | yes |

## 14. Prior Art and Blind Spots

**Prior art.** ProbOS-specific gate plumbing with no outside analogue worth a search (a bug-fix slice, not a design AD); external search skipped. Internal precedent adopted: the passed file's "a fault withholds the file" rule (BF-1030 S2b review round 1, F1, `scripts/_gate_pytest_plugin.py:192-198`), and the bounded-probe-raises pattern of `tests/test_ad1198_a2a_peer_gate.py:73` (`raise AssertionError(f"... did not answer within {_CARD_TIMEOUT_S:g} s")`).

**Blind spots (decided):**
1. `pytest_runtest_logreport` reads `report.when` and `report.nodeid` unguarded (`:276-280`), so a report faulting there raises out of the hook before `_note_failure`. Pre-existing, injected-only (pytest and xdist reports carry plain attributes). Considered, deferred: not in this slice; the orchestrator may record it on #1523.
2. On Windows, `subprocess.run`'s timeout path kills the PowerShell and then drains its pipes with `communicate()`; a grandchild holding the pipes would block that drain. `Get-Process` starts no child, so the bound holds in practice; stated as "about 30 s".
3. `type(fault).__name__` could raise only for an exception class whose metaclass makes `__name__` raise; accepted, so `_note_failure`'s "never raises" carries that one residual.
4. A failure fault withholds the failures file for the whole run, so one bad report hides every other failure's text. Accepted: "no record" is honest; a shorter list is not.
5. A probe that times out in S1b's body assertion (`:1953`) fails the test with the probe's message rather than "still exists": correct, since the child's state is unknown.

## 15. Review history (append-only)

- 2026-11-30: drafted (Architect consult, option C). Delta review pending.
- 2026-11-30, 10:07Z (recorded by the orchestrator): built on a temporary base whose tree equals the batch branch's head tree (the batch branch plus the BF-1031 commit and the record edit), every pair's blob equal to the independent oracle's; focused check 97 passed. **Delta review, round 1** (gpt-6.1-sol): READY, no finding, size findings 0. It crossed real reports through the controller's files, the wrapper's reader, the manifest and the record reader; a stalled PowerShell raised the probe's `AssertionError` after 30.167 s; the orphan `finally` made no probe and killed an owned child. **Mutation campaign:** S1c-R1 (two tests fail, 31 pass) and S1c-M1 to S1c-M5 all killed.
