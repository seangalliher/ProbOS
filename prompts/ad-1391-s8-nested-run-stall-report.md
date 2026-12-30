# AD-1391 S8: a nested test run that outlives its timeout says where each of its processes stood

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30: prose only, after the first review (what a dump shows, the clock claim, one recorded limit). No block changed.
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #1968. It stays open after this change: section 9.
**Dependencies:** none. **Base:** commit `e3e552d15b348ad47a812b3df0c978f81b282bcb`, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`. The later merge `d17bfdd29` leaves the test file as it is (blob `2f06fea60a2d439edb4e24244fd39aab903c9d44` in both). `:N` is a line of the Base.
**Number:** none new. This is slice S8 of AD-1391 (the last one used is S7).
**Kind:** test code only. **Size:** 4 edit blocks in one test file, 2 tracker blocks, no new file beside this contract.

Design: holds, after one change to my own consult `capq1230`: its hand-written dump timer (every second, during a 5 s sleep) is the pattern that has already crashed nested runs here (BF-1030 S3b). The repository has a tested stall watchdog, and this contract uses that instead.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The nightly's test-map capture reached its second pass on three nights (12-21, 12-25, 12-30) and failed each time on one node, `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused[collection-matches]`: its nested `pytest -n 2` run was still running after 120 s (`tests/test_ad1270f_duration_scheduler.py:1631-1639`). The log holds only the `TimeoutExpired`. The nested run's own output was captured and thrown away, and nothing says which of its four processes was waiting, or for what. Eight attempts to reproduce it at midday passed (#1968, comment `8221142261`).

## 2. Decisions

### 2.1 What changed since `capq1230`

| `capq1230` said | What the tree shows | Decided now |
|---|---|---|
| The conftest calls `faulthandler.dump_traceback_later` by itself, on a timer that starts at import | `scripts/_ci_shard_pytest_plugin.py:234-302` has `StallWatchdog` (BF-985), tested against real controllers and workers. It writes only after a silence, and it re-arms after pytest cancels the process's one timer (`_pytest/faulthandler.py:113-119`) | use `StallWatchdog` |
| The new test runs a real nested pytest with a dump each second and a test that sleeps 5 s | `tests/test_ci_shard_pytest_plugin.py:541-549`: a dump reads every thread's frames without the GIL, and one that meets a thread running Python can crash the process. "A 1 s bound with a 5 s stall ended the stall on the fifth dump": three gates lost a worker that way | no real nested run in the new test |
| Every dump at 50 s and 100 s of the run | A slow run that is still working would be dumped while it runs Python | dumps count from the last test event (to within about 2 s), so a run whose tests keep starting and ending is not dumped. One that works for 41 s without a test event is dumped too |

### 2.2 The new test: unmarked, because it has no clock-dependent verdict and no child process

| Option | Verdict |
|---|---|
| **1. A test in this process.** It runs the nested conftest's own `pytest_configure` for a controller, a worker and a replacement, and stands in for two things only: the dump timer, and `subprocess.run` (which raises the timeout) | **Chosen.** Milliseconds. `StallWatchdog.arm()` reads the real monotonic clock (six reads in all), but the test compares none of them with a deadline, so it is safe in the gate's parallel pass at 12 workers |
| 2. A real nested run that sleeps, unmarked | No. It fails under load, and it is the known crash pattern |
| 3. The same, marked `process_timing` | No. One more node of about 8 s in the capture's pass 2 and in the serial pass, and still the crash pattern |
| 4. A real nested run that stalls until its timeout | Not in the suite: about 2 minutes each run. Run once by hand instead: R5 of section 4 |

**What joins the halves.** The conftest under test is the one the real run uses. The real replacement test (still `process_timing`) now also asserts that its four processes each made their file, the replacement included, through the same helper the report reads. That a real timer dumps a real silent controller and worker is already shown in `tests/test_ci_shard_pytest_plugin.py:557-588`. R5 shows the whole chain once.

**Counts.** The file collects one more case, in the parallel pass. The serial pass and the capture's pass 2 keep their counts.

### 2.3 The bound: 41 seconds of silence

- **A healthy run never reaches it:** it takes about 3 to 5 s.
- **Two dumps fit inside the 120 s,** if the last test event comes before second 38. Whether their frames are the same or different is an observation that says where to look first. It does not prove that the process is stuck or slow.
- **Odd on purpose.** The controller wakes every 2 s (`xdist/dsession.py:154`). An odd bound puts the first dump about a second away from a wake, which is the rule of BF-1030 S3b. The second dump, at 82 s, may fall nearer to one; the first is already in the file by then.

### 2.4 The questions of the request

| Question | Answer |
|---|---|
| The capture's audit hook | It adds a `sys.addaudithook` in each child (`scripts/_capture_audit.py:250`). The watchdog is a C thread and does not use it. The nested processes import two more scripts, and the hook may record more |
| `pytest-timeout` | The installed module does not name `faulthandler`. The nested run has its own ini file and no timeout |
| Other users of the timer | pytest's own plugin cancels it in `pytest_exception_interact`; `StallWatchdog` re-arms there. The new test replaces the timer function, so it cannot touch a timer that the outer process holds (a CI shard has one) |
| The worker that ends by `os._exit` | The dump thread ends with the process. Nothing is lost, since the timer writes to the descriptor without a buffer |
| The file handle | It stays with the process for life, as in `_open_stack_file` (`scripts/_ci_shard_pytest_plugin.py:335-340`), and Windows frees it at exit. After a timeout the workers outlive the controller by at most about 15 s (`execnet/gateway_base.py:1235-1253`), and `subprocess.run` waits for them because they hold its stderr pipe. So the outer test ends at about 135 s at worst, under the 180 s of `pyproject.toml:203`, and no process holds a file when `tmp_path` is cleaned |
| Architecture check | The size limits apply to classes under `src/` (`scripts/check_architecture_principles.py:187-188`). No baseline changes |

### 2.5 Tracker form

AD-1391's slices stand as `**AD-1391 S7 (date), #1968 -- ...**` in `PROGRESS.md:846` and `### AD-1391 S7 -- ... (date, #1968)` in `DECISIONS.md:858`. S8 follows both. `scripts/gen_ad_ledger.py` reads the leading `AD-1391` of each, so no number is added. Its status words are looked for in the first 120 characters of a head, and neither new head holds one.

### 2.6 Rejected, heavier

- A stall monitor beside the nightly: a second program to maintain.
- A retry in the test: it would hide the hang.
- Loading the whole CI shard plugin with `-p`: it also filters the collection and writes evidence, which changes the run under study.
- Cutting the report to a length: faulthandler already limits threads and frames, and the report exists only on a failure.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract and T-1. C2: the trackers and the ledger pair. The subjects are the orchestrator's. Bodies end `Refs #1968.`

**Generated files:** none in C1. In C2 the ledger pair.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; any other test that needs a change to pass.

There is no Q block outside the trackers: nothing under `src/` or `scripts/` changes.

### T-1: `tests/test_ad1270f_duration_scheduler.py` (four blocks, base `:13`, `:1556-1564`, `:1597-1599`, `:1621-1642`)

SEARCH:
```python
import importlib.util
import inspect
```
REPLACE:
```python
import faulthandler
import importlib.util
import inspect
```

SEARCH:
```python
#: The real hook only. The dispatch spy of ``_REAL_RUN_CONFTEST`` reads the unit just assigned to the worker, which a
#: guarded return never assigns.
_REPLACEMENT_CONFTEST = '''\
import os
from pathlib import Path

import pytest

from tests.fixtures import duration_scheduler
```
REPLACE:
```python
#: The real hook, and CI's stall watchdog (BF-985) in every process of the run (#1968). The dispatch spy of
#: ``_REAL_RUN_CONFTEST`` reads the unit just assigned to the worker, which a guarded return never assigns.
#: 41 s without a test event: a healthy run takes about 5 s and is never dumped, two dumps fit inside the 120 s
#: timeout, and an odd bound puts the first one between the controller's 2 s wakes (BF-1030 S3b).
_REPLACEMENT_CONFTEST = '''\
import os
from pathlib import Path

import pytest

from scripts._ci_shard_pytest_plugin import StallWatchdog
from tests.fixtures import duration_scheduler


def pytest_configure(config):
    name = getattr(config, "workerinput", {"workerid": "controller"})["workerid"]
    stream = Path(__file__).with_name(f"stacks-{name}.txt").open("w", encoding="utf-8")
    watchdog = StallWatchdog(stream=stream, stall_seconds=41)
    watchdog.arm()
    config.pluginmanager.register(watchdog, "ad1270f-stall-watchdog")
```

SEARCH:
```python
@pytest.mark.process_timing(
    reason="#1876 R2-5: a real nested pytest -n 2 run, its lost worker replaced, must finish inside the 120 s timeout"
)
```
REPLACE:
```python
def _stack_files(project: Path) -> list[Path]:
    """#1968: the stack file of each process of a nested run that reached ``pytest_configure``."""
    return sorted(project.glob("stacks-*.txt"))


def _stall_report(project: Path, stalled: subprocess.TimeoutExpired) -> str:
    """#1968: what a nested run left behind when it outlived its timeout.

    An empty stack file belongs to a process that ended, or that was never silent for the watchdog's bound.
    """
    parts = [f"the nested run was still open after {stalled.timeout} s"]
    for name in ("died-once", "ran-again"):
        parts.append(f"{name}: {'present' if (project / name).exists() else 'absent'}")
    sections: list[tuple[str, str | bytes | None]] = [
        ("nested stdout", stalled.stdout),
        ("nested stderr", stalled.stderr),
    ]
    sections += [(path.name, path.read_bytes()) for path in _stack_files(project)]
    for title, text in sections:
        shown = text.decode("utf-8", "replace") if isinstance(text, bytes) else (text or "")
        parts.append(f"--- {title} ---\n{shown.strip() or '(empty)'}")
    return "\n".join(parts)


def _run_replacement_project(project: Path, durations: Path) -> subprocess.CompletedProcess[str]:
    """A real ``pytest -n 2 --dist=loadfile`` over ``project``; one that stalls fails with :func:`_stall_report`."""
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "PROBOS_GATE_"))
    }
    environment.update(
        PYTHONPATH=os.pathsep.join(filter(None, [str(REPO_ROOT), environment.get("PYTHONPATH", "")])),
        PYTHONDONTWRITEBYTECODE="1",
        AD1270F_DURATIONS=str(durations),
    )
    try:
        return subprocess.run(
            [
                sys.executable, "-m", "pytest", str(project), "-c", str(project / "pytest.ini"),
                "--rootdir", str(project), "-q", "-n", "2", "--dist=loadfile",
                "-p", "no:cacheprovider", "-p", "no:randomly",
            ],
            cwd=project, env=environment, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=120,
        )
    except subprocess.TimeoutExpired as stalled:
        pytest.fail(_stall_report(project, stalled), pytrace=False)


def test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#1968: the nightly's map capture met this timeout on three nights, and its log said nothing of the nested run.

    The nested run's own conftest makes and arms the files here. Only the dump timer and the run itself are stand-ins:
    ``test_ci_shard_pytest_plugin.py`` shows a real timer dumping a silent controller and worker, and the real run
    below shows that each of its processes makes its file.
    """
    project = tmp_path / "project"
    project.mkdir()
    conftest = project / "conftest.py"
    conftest.write_text(_REPLACEMENT_CONFTEST, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("ad1270f_replacement_conftest", conftest)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    armed: list[tuple[int, bool, Any]] = []
    monkeypatch.setattr(
        faulthandler,
        "dump_traceback_later",
        lambda seconds, *, repeat, file: armed.append((seconds, repeat, file)),
    )

    # gw0 is the lost worker: it ends before any dump. gw2 is its replacement.
    stood = {"controller": "in loop_once", "gw0": "", "gw2": "in test_dies"}
    for name, stack in stood.items():
        config = SimpleNamespace(pluginmanager=pytest.PytestPluginManager())
        if name != "controller":
            config.workerinput = {"workerid": name}
        module.pytest_configure(config)
        config.pluginmanager.hook.pytest_unconfigure(config=config)
        with armed[-1][2] as stream:
            stream.write(stack)

    assert [(repeat, Path(stream.name).name) for _, repeat, stream in armed] == [
        (True, f"stacks-{name}.txt") for name in stood for _ in ("at configure", "at the hook")
    ], "each process arms its own file at once, and again through the registered watchdog"

    (project / "died-once").write_text("1", encoding="utf-8")
    limits: list[float] = []

    def stalls(command: list[str], **kwargs: Any) -> None:
        limits.append(kwargs["timeout"])
        raise subprocess.TimeoutExpired(command, kwargs["timeout"], output=b"bringing up nodes...\n", stderr="")

    monkeypatch.setattr(subprocess, "run", stalls)
    with pytest.raises(pytest.fail.Exception) as failed:
        _run_replacement_project(project, tmp_path / "absent.json")

    assert str(failed.value).splitlines() == [
        "the nested run was still open after 120 s",
        "died-once: present",
        "ran-again: absent",
        "--- nested stdout ---",
        "bringing up nodes...",
        "--- nested stderr ---",
        "(empty)",
        "--- stacks-controller.txt ---",
        "in loop_once",
        "--- stacks-gw0.txt ---",
        "(empty)",
        "--- stacks-gw2.txt ---",
        "in test_dies",
    ]
    assert all(30 <= seconds < limits[0] / 2 for seconds, _, _ in armed), (
        "a healthy run is never dumped, and two dumps fit inside the timeout"
    )


@pytest.mark.process_timing(
    reason="#1876 R2-5: a real nested pytest -n 2 run, its lost worker replaced, must finish inside the 120 s timeout"
)
```

SEARCH:
```python
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "PROBOS_GATE_"))
    }
    environment.update(
        PYTHONPATH=os.pathsep.join(filter(None, [str(REPO_ROOT), environment.get("PYTHONPATH", "")])),
        PYTHONDONTWRITEBYTECODE="1",
        AD1270F_DURATIONS=str(durations),
    )
    process = subprocess.run(
        [
            sys.executable, "-m", "pytest", str(project), "-c", str(project / "pytest.ini"),
            "--rootdir", str(project), "-q", "-n", "2", "--dist=loadfile",
            "-p", "no:cacheprovider", "-p", "no:randomly",
        ],
        cwd=project, env=environment, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120,
    )
    output = process.stdout + process.stderr

    assert (project / "died-once").exists(), "premise: a worker was lost running test_dies"
```
REPLACE:
```python
    process = _run_replacement_project(project, durations)
    output = process.stdout + process.stderr

    assert (project / "died-once").exists(), "premise: a worker was lost running test_dies"
    assert [path.name for path in _stack_files(project)] == [
        "stacks-controller.txt", "stacks-gw0.txt", "stacks-gw1.txt", "stacks-gw2.txt",
    ], f"#1968: every process of the run, the replacement included, has its stack file\n{output}"
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1391 S8 (YYYY-MM-DD), #1968 -- a nested test run that outlives its timeout says where each of its processes stood.**
- **Why.** The nightly's test-map capture failed on three nights on one node, whose nested `pytest -n 2` run was still running after 120 s. The log named nothing, and eight attempts to reproduce it by day passed.
- **Change.** Test code only. The controller, both workers and the replacement of that run each arm CI's stall watchdog (BF-985) on their own file. On a timeout the test fails with those stacks, the nested run's output, and whether the lost test had run again.
- **Not in this change.** The cause of the stall, which is still unknown: the next night that stalls is the reading. The nightly capture stays on.
- **Shown by.** `tests/test_ad1270f_duration_scheduler.py`. Contract `prompts/ad-1391-s8-nested-run-stall-report.md`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1391 S8 -- a nested run that stalls is read from its own stacks, and the nightly capture stays on (YYYY-MM-DD, #1968)

**Decision.** The nested run of the replacement test arms the existing `StallWatchdog` in each of its processes, after 41 s without a test event. A run that outlives its 120 s fails with every process's stacks. The nightly capture is not paused, because it is the only place known to reproduce the stall.

**Limits.** If two such failures do not locate the stall, the capture is paused then. If no capture reaches its second pass within 10 nights of the merge, one full capture is run by hand.

**Rejected.** A dump timer of its own in the nested conftest, firing each second (a dump that meets running Python can crash the process: BF-1030 S3b); a retry (it would hide the hang); a monitor beside the nightly.

**Still unknown.** Why the run stalls.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

`NEW` is `tests/test_ad1270f_duration_scheduler.py::test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood`. `REAL` is `tests/test_ad1270f_duration_scheduler.py::test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused`.

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the Base with T-1's first and third blocks only (the import, the helpers and the new test; the nested conftest as today) | `PY -m pytest tests/test_ad1270f_duration_scheduler.py -n 0 -q -rf` | 1 failed: `NEW`, with `AttributeError` on `pytest_configure`, because the conftest of today arms nothing. All others pass |
| R2 | C1 | the same | all pass; one case more than on the Base |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |
| R5 (the whole chain, once) | a scratch copy of C1 with the edit below | `PY -m pytest "REAL[collection-matches]" -n 0 -q` | 1 failed after about 2 minutes, with the report described below |

**R5's edit,** in `_DIES_ONCE`: replace `    Path(__file__).with_name("ran-again").write_text("1", encoding="utf-8")` (it stands once) with `    __import__("threading").Event().wait()`. The replacement then waits for ever in the lost test.

**R5's report must show:** `died-once: present`; `ran-again: absent`; `in loop_once` under `stacks-controller.txt`; `in test_dies` under `stacks-gw2.txt`; and in both files a line that starts `Timeout (0:00:41)`. This is the only run in which the real timer, the real files and the real timeout meet. Discard the scratch copy afterwards; no process of it may be left. If the report lacks any of these, stop: a night would then tell us nothing.

## 5. Tests

| T-1 function | Cases | On F0 |
|---|---|---|
| `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` (new, unmarked) | 1 | **red** |
| `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused` (one assertion more, still `process_timing`) | 2 | green: its new assertion is in the fourth block |

**Traced by reading.** (a) `pytest.PytestPluginManager()` loads pytest's hook specs, so the watchdog's hooks are checked as in a real run, and firing `pytest_unconfigure` reaches the watchdog's `arm`. (b) `StallWatchdog` looks up `faulthandler.dump_traceback_later` when it is built (`scripts/_ci_shard_pytest_plugin.py:254`), so the stand-in is used. (c) `import scripts._ci_shard_pytest_plugin` works in this process: `scripts` has no `__init__.py`, the repository root is importable (the file imports `tests` from it), and the gate loads `scripts._gate_pytest_plugin` the same way. (d) xdist gives the replacement the next free id, `gw2` (`xdist/dsession.py:391-395`, `execnet/multi.py:185-193`). (e) A refused replacement has already been configured, so `gw2` has its file in both cases.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks; leading spaces belong to it. Each mutant runs `NEW` and `REAL`. A Red cell names test functions; every case of a named function goes red.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `tests/test_ad1270f_duration_scheduler.py` | `    watchdog.arm()` | `    assert watchdog` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M2 | `tests/test_ad1270f_duration_scheduler.py` | `    config.pluginmanager.register(watchdog, "ad1270f-stall-watchdog")` | `    assert config` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M3 | `tests/test_ad1270f_duration_scheduler.py` | `with_name(f"stacks-{name}.txt")` | `with_name("stacks-worker.txt")` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood`, `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused` |
| M4 | `tests/test_ad1270f_duration_scheduler.py` | `stall_seconds=41` | `stall_seconds=60` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M5 | `tests/test_ad1270f_duration_scheduler.py` | `    sections += [(path.name, path.read_bytes()) for path in _stack_files(project)]` | `    sections += []` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M6 | `tests/test_ad1270f_duration_scheduler.py` | `except subprocess.TimeoutExpired as stalled:` | `except ZeroDivisionError as stalled:` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M7 | `tests/test_ad1270f_duration_scheduler.py` | `for name in ("died-once", "ran-again"):` | `for name in ("died-once",):` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M8 | `tests/test_ad1270f_duration_scheduler.py` | `project.glob("stacks-*.txt")` | `project.glob("stacks-gw*.txt")` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood`, `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused` |
| M9 | `tests/test_ad1270f_duration_scheduler.py` | `shown = text.decode("utf-8", "replace") if isinstance(text, bytes) else (text or "")` | `shown = str(text or "")` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood` |
| M10 | `tests/test_ad1270f_duration_scheduler.py` | `    name = getattr(config, "workerinput", {"workerid": "controller"})["workerid"]` | `    name = "controller"` | `test_a_nested_run_that_stalls_reports_where_each_of_its_processes_stood`, `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused` |
| control | `tests/test_ad1270f_duration_scheduler.py` | `#: The real hook, and CI's stall watchdog (BF-985) in every process` | `#: The real hook, and CI's stall watchdog in every process` | none |

Ten mutants and the control; none is slow (about 10 s each, nearly all of it in `REAL`). R5 is not a mutant.

**Campaign of record:** one run, with C1's tree id and the sha256 of the test file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the changed file and the watchdog it now uses | `test_ad1270f_duration_scheduler`, `test_ci_shard_pytest_plugin` |
| G2 the lists that name tests of this kind | `test_bf1030_flake_record`, `test_ad1391_map_capture` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

No other test file reads `test_ad1270f_duration_scheduler` or its nested-run helpers (section 14).

**Repository checks:** `check_architecture_principles.py --check`; `gen_ad_ledger.py --check` (C2).

**Reviewer's checklist (properties to verify).** (a) The nested run's command, environment and 120 s are those of the Base. (b) A stall is still a failure, never a skip or a retry. (c) A healthy run (about 5 s) ends long before the first dump is due at 41 s. (d) The new test starts no process, arms no real timer and has no clock-dependent verdict. (e) Each process of the real run writes to its own file.

**Gate:** alone, or with another reviewed slice of AD-1391, after the count-first batch. It shares no file or contract with AD-1438 or BF-1174.

## 8. Pull request paragraph

> **A nested test run that outlives its timeout says where each of its processes stood (#1968).**
>
> The nightly's test-map capture failed on three nights on one test, whose nested `pytest -n 2` run was still running after 120 s, and its log named nothing. Each process of that nested run now arms the stall watchdog that CI already uses. On a timeout the test fails with their stacks, the nested run's output, and whether the lost test had run again. Test code only (AD-1391 S8). This does not find or repair the stall: it is the means to find it on the next night that stalls. Refs #1968.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**#1968 stays open.**

> The stall report is on main (pull request [number], merge commit [commit]). The cause of the capture's failure is still unknown.
>
> **Built (AD-1391 S8):** when the nested run of the replacement test outlives its 120 s, the test now fails with the stacks of its controller, its two workers and the replacement, taken after 41 s and 82 s without a test event. A run made to stall by hand reported [what R5 showed].
>
> **Changed from the decision in comment `8222854749`:** it uses CI's watchdog (BF-985), not a timer of its own. The timer I first specified is the pattern that crashed nested runs in BF-1030 S3b.
>
> **How to read the next failing night** (`testmap-census-pass-2.log` in the night's folder):
>
> | The report shows | What it suggests, and where to look first |
> |---|---|
> | `died-once: present`, no `stacks-gw2.txt` | the replacement was never started, or never got as far as its configuration; look first at the controller's stack |
> | controller in `loop_once`, `stacks-gw2.txt` there, `ran-again: absent` | the controller waits for an event, and the lost test had not run to its end again. A lost event and a stuck replacement both look like this; look first at the replacement's own stack |
> | `ran-again: present`, controller in `terminate` or in shutdown | the lost test had run again; look first at how the run ends |
> | a file marked `(empty)` | that process ended, or was never silent for 41 s |
> | the dumps of one process show the same frames | look first at the call it stands in. This is not proof that it is stuck: work that makes progress can stay in one frame |
> | the dumps of one process show different frames | look first at what changed between them. This is not proof that it is only slow: a loop that makes no progress can show different frames too |
>
> **Recorded, not repaired:** `_stall_report()` reads each stack file with an unguarded `read_bytes()` (`tests/test_ad1270f_duration_scheduler.py:1626`). A missing or unreadable file would raise there, and the rest of the report would be lost. We know no ordinary path to that: the files come from a glob over a private temporary directory, and `subprocess.run` has returned before they are read. No new issue.
>
> **Limits:** if two such failures do not locate it, the capture is paused. If no capture reaches its second pass by [merge date plus 10 nights], one full capture is run by hand (targets `tests`, 8 workers, TEMP on `C:`, commit charge at or below 58%).

## 10. Acceptance criteria

- [ ] A nested run that outlives its timeout fails with the stacks of each of its processes: met by `NEW`, by the four files in `REAL`, and by R5 once with a real stall.
- [ ] The stall's cause: **not met, and not claimed.** #1968 stays open.
- [ ] R1 to R5 gave the named results; the mutation table held.
- [ ] Only `REAL` changed among existing tests, by one more assertion and by the helper it calls. Its timeout, command and marker are the same.
- [ ] The checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree, then the pull request, without a keyword that ends an issue.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 6 SEARCH/REPLACE blocks: 0 in `src/`, 4 in tests (T-1 four, all in `tests/test_ad1270f_duration_scheduler.py`) and 2 trackers (Q-GK1, Q-GK2). New files 0 beside this contract. Generated files 0 in C1; the ledger pair in C2. Date placeholders 2 in the tracker blocks. T-1: 1 new function, 1 case (red on F0); 1 existing function changed, 2 cases (green). Mutants 10 (M1 to M10), control 1, slow 0.

**What the Captain would notice:** nothing, until the capture stalls again. Then the night's log says where.

## 11. What this does not change

`scripts/_ci_shard_pytest_plugin.py` and CI; the duration scheduler; the nightly, its capture and its schedule; the gate; `_run_real_xdist` and its two tests, which have never stalled; any file under `src/`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `6c7b7e8eeb56fdf23318ea27a6725b6eb4351634`)

| Claim | Evidence |
|---|---|
| The nested run and its 120 s | `tests/test_ad1270f_duration_scheduler.py:1621-1640` |
| The anchors stand once | same file: `import importlib.util` only at `:13`; `The real hook only` only at `:1556`; the `R2-5` reason only at `:1598`; the premise assertion only at `:1642`. The fourth SEARCH shares its first lines with `:1462-1470`, but there the update goes on with `AD1270F_RAN` |
| The test file is the same on main | `git ls-tree origin/main` and `git ls-tree e3e552d15`: blob `2f06fea6` |
| `StallWatchdog(stream, stall_seconds)`, `arm`, its hooks | `scripts/_ci_shard_pytest_plugin.py:234-302` |
| The new test reads the clock six times and compares none | same file: the default `clock=time.monotonic` at `:249`, read in `arm()` at `:270`. Each of the three configurations arms twice, by itself and at `pytest_unconfigure` (`:298-302`). Only `_rearm_on_event` (`:272-274`) compares, and the test never fires its hooks |
| A dump counts from the last test event to within about 2 s | same file: an event re-arms only after `stall_seconds / _REARM_FRACTION` (`:69`, `:253`, `:273`), which is 41 / 20 |
| The unguarded read of the stack files | the candidate's `tests/test_ad1270f_duration_scheduler.py:1626`; its one caller is `:1656`, after `subprocess.run` has raised |
| It dumps a real silent worker and controller | `tests/test_ci_shard_pytest_plugin.py:557-588` |
| It is still armed after a failed test | `tests/test_ci_shard_pytest_plugin.py:591-612` |
| The crash rule for dumps | `tests/test_ci_shard_pytest_plugin.py:541-549`, `:657-670`; `PROGRESS.md:1496-1499` |
| pytest cancels the timer | `_pytest/faulthandler.py:113-119` |
| The controller waits in steps of 2 s | `xdist/dsession.py:146-157` |
| A worker knows its id before it is configured | `xdist/remote.py:424`, in the worker's `config.workerinput` |
| A worker without its controller ends within about 15 s | `execnet/gateway_base.py:1235-1253` |
| A worker holds the controller's stderr | `execnet/gateway_io.py:34`: only stdin and stdout are pipes of its own |
| The outer timeout is 180 s | `pyproject.toml:203` |
| Tracker forms of a slice | `PROGRESS.md:846`, `:1507`, `:1542`; `DECISIONS.md:858`, `:1474`, `:1534` |
| The tracker anchors stand once on main | `git show origin/main:PROGRESS.md`, `git show origin/main:DECISIONS.md`: 1 match each |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other file uses this test file or its helpers | Grep `test_ad1270f_duration_scheduler`, `_REPLACEMENT_CONFTEST`, `_run_real_xdist` in the repository without `prompts/` | the file itself, a docstring (`tests/fixtures/duration_scheduler.py:93`) and its line in `tests/fixtures/file_durations.json:266` | yes |
| The names this change adds are free | Grep `_stack_files`, `_stall_report`, `_run_replacement_project`, `faulthandler` in the test file | none | yes |
| The nested run arms no watchdog today | the same Grep | none | yes |
| `pytest-timeout` does not use faulthandler | Grep `faulthandler` in the installed `pytest_timeout.py` | none | yes |
| S8 is unused | `git log --all` subjects since 2026-11-28, `prompts/*1391*`, and `S4` to `S19` in the body and comments of #1968 | the highest is S7 | yes |
| No package named `scripts` is installed that could hide ours | Glob `scripts*` in site-packages | only a module inside pip | yes |

## 15. Prior Art and Blind Spots

- **Internal, adopted.** BF-985 (the watchdog, and why a dump counts from the last event) and BF-1030 S3 and S3b (why a test must not wake near a dump).
- **External.** None searched: this is plumbing between this repository's own test helpers, and the timer is Python's own. No row of the reference projects changes.
- **Blind spot: the watchdog changes what it watches.** The nested processes import two more modules and hold one more thread. If the stall depends on timing, it may move or stop. If the capture passes on every night after this, that is not proof of a repair.
- **Blind spot: a worker that is stuck before its configuration** leaves no file. The report shows that as a missing file, and the controller's stack is then the only evidence.
- **Blind spot: standard output of the ended controller** may be lost in its buffer. The stacks are the evidence, not the output.
- **Blind spot: another node may stall.** Only this node has the report. The two tests of `_run_real_xdist` lose no worker and have passed on every night so far as #1968 records.
- **Considered, deferred:** a run-level deadline in `scripts/run_test_gate.py`. The gate runs the same xdist loop, and a hang there would hold it until someone ends it. That belongs to #1968 after the first located stall.
