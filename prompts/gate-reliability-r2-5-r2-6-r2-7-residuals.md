# #1876 BF-1006 round-2 residuals: the duration scheduler leaves a refused replacement to xdist, the TEMP volume compares case-sensitively, the no-flush hook comes off last in first out (R2-5, R2-6, R2-7, R2-9)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-09 -- read-only consult, to be saved by the orchestrator as `prompts/gate-reliability-r2-5-r2-6-r2-7-residuals.md`
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-12 -- amendment for review round 1: T2 carries a `process_timing` mark (F1); the `os.fsync` count, the source-scan row and the test estimate are corrected. Row (d) of the source-scan table was corrected again by the orchestrator (main lane), 2026-12-12, after review round 2 (R2-F1): it now says what the shutdown-grace enumerators read; no block, count, test or mutant changed.
**Status:** Ready to build from main `9730e673` after the three in-flight changes merge (none of them touches these seven files; re-check the anchors in section 12).
**Number:** none. These are filed residuals of BF-1006 (#1870), recorded on #1876 without a number like the gate-reliability batch (`prompts/gate-reliability-f1-g2-g3-g4.md:9`). One of them (R2-6) changes a script, not a test; it is still a residual of BF-1006, not a new capability. Nothing is allocated.
**Dependencies:** none.
**Estimated tests:** 3 new test functions (5 cases: T1 one, T2 two, T4 two); 1 test gains a parametrized case (T3); 1 test gains one assertion (T5).
**Scope:** one PR, four commits, one review, one canonical full gate. Nothing under `src/` changes.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for all seven files. The blocks below are LF, so match after normalising. All new text is ASCII.

## 1. Problem

- **R2-5.**
  - `tests/fixtures/duration_scheduler.py:326` treats every worker without a registered collection as still collecting.
  - xdist refuses a replacement whose collection differs: it writes the difference to the scheduler's log and returns without registering it (`xdist/scheduler/loadscope.py:222-234`).
  - The guard then returns for that worker every time. The queued unit waits for it. If both original workers were told to shut down when the first distribution emptied the queue (`loadscope.py:404-407`), `tests_finished` stays False (`:129-130`) and `DSession.loop_once` waits forever (`dsession.py:148-157`).
  - Stock xdist instead raises `KeyError` (`loadscope.py:275`) from the `schedule()` that `worker_collectionfinish` calls (`dsession.py:298-306`), and the run aborts with exit 3 (`_pytest/main.py:334-335`).
- **R2-6.** `scripts/wave-orchestrator.ps1:278` compares the manifest's and the receipt's `temp_volume` with `-ne`, which ignores case.
- **R2-7.** `uninstall_no_commit_flush` (`tests/fixtures/no_commit_flush.py:132-137`) restores the originals even when a later wrapper still holds `sqlite3.connect` (`SqliteTracker`, `tests/fixtures/runtime_lifecycle.py:182-203`) or `os.fsync` (a test's `monkeypatch`). That wrapper's own removal later puts the hook's function back. `installed()` is then False, yet new connections start at `synchronous=OFF`.
- **R2-9.** `tests/test_bf1006_gate_worker_exit_log.py:45,47` patch `sys.modules` with the entry `_load` already made (`:34`). `MonkeyPatch.setitem` records that same entry and `undo` restores it (`_pytest/monkeypatch.py:295,418`), so the patch makes no difference.

## 2. Solution

1. **R2-5.**
   - `DurationOrderedLoadFileScheduling.add_node_collection` calls xdist's own method, then records the worker in `_rejected` if it is still unregistered.
   - `_assign_work_unit` returns early only for a worker that is neither registered nor refused. A refused worker takes xdist's stock path.
   - The xdist pin test also pins `add_node_collection`.
2. **R2-6.** Use `-cne`.
3. **R2-7.**
   - `install_no_commit_flush` keeps the wrapper it installs in `_installed`.
   - `uninstall_no_commit_flush` restores only while `sqlite3.connect is _installed["connect"]` and `os.fsync is no_fsync`. Otherwise it raises `RuntimeError` and changes nothing.
4. **R2-9.** Delete the line and the parameter.

Rejected, heavier designs:
- **R2-5: shut a refused worker down and let the survivors drain the queue.** It still hangs when no survivor is left pulling work, and it departs from stock xdist. A lost worker already makes the gate red, so aborting changes no verdict.
- **R2-5: start another replacement.** That is xdist-internal restart logic.
- **R2-7: make `SqliteTracker` last-in-first-out as well.** That protects the reverse order, which nothing reaches. Considered, deferred.
- **R2-6: make every string comparison in the script case-sensitive.** Out of scope. Hex digests and Windows paths are case-insensitive by nature.

## 3. Decisions

- **D1.** A refused worker gets exactly stock xdist's treatment, not a new rule. The only change is the one guard.
- **D2.** R2-7 checks `os.fsync` as well as `sqlite3.connect`. Eight tests replace `os.fsync` through `monkeypatch` (section 11), so the defect has the same shape there.
- **D3.** R2-7 refuses by raising, and `tests/conftest.py:79-81` stays unchanged.
  - During a test, the refusal is a test failure.
  - At unconfigure in a serial run, pytest's `main` does not catch it (`_pytest/config/__init__.py:198-205`): a traceback and exit 1.
  - In an xdist worker it fires after `workerfinished` (`_pytest/main.py:353,360`; `xdist/remote.py:142-149`). What the controller shows is not verified; the report may be lost there. Nothing is defeated at that point.
- **D4.** R2-9 is its own commit. It shares no file with R2-5, R2-6 or R2-7.
- **D5.** No tracker blocks. #1876's lines are ticked after the merge (section 14).

## 4. Consumers

- `tests/fixtures/duration_scheduler.py` is used by:
  - `tests/conftest.py:374-395` (the hook);
  - `tests/test_ad1270f_duration_scheduler.py`;
  - `tests/test_ad1270f_gen_file_durations.py:29-30` (loader only);
  - `tests/test_ci_shards.py:197` (module import);
  - `tests/test_ci_shard_pytest_plugin.py:87-88,253` (a real run through the hook).
  - The gate itself runs on the scheduler whenever `--dist=loadfile` is used.
- `scripts/wave-orchestrator.ps1` `verify` is the receipt reader. Its tests are in `tests/test_run_test_gate.py:2335-2417`.
- `tests/fixtures/no_commit_flush.py` is used by:
  - `tests/conftest.py:33,76,81`;
  - `tests/test_bf1006_no_commit_flush.py`.
  - `SqliteTracker` users stay in order (section 11).
- `tests/test_bf1006_gate_worker_exit_log.py` `plugin` is requested by that file's own tests only.

## 5. Tests

| # | Name | File | Asserts | Boundary |
|---|---|---|---|---|
| T1 | `test_a_replacement_whose_collection_xdist_refuses_takes_the_stock_path_and_aborts_the_run` | `test_ad1270f_duration_scheduler.py` | Stock and guarded both leave the refused worker unregistered and raise `KeyError` from `schedule()`. Nothing is sent to it. | The installed xdist `LoadFileScheduling` with fake nodes |
| T2 | `test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused` (`collection-matches`, `collection-differs`) | same | **Differs:** exit 3, `INTERNALERROR` and `KeyError` in the output, and the dead worker's test never runs again. **Matches:** exit 1, no `INTERNALERROR`, and the replacement ran the unit. **Both:** the crash happened, and our scheduler's report line was printed. | A real `pytest -n 2 --dist=loadfile` with a real `DSession` and a real replacement. Marked `process_timing` (its 120 s timeout; `docs/development/engineering-principles.md:54`). |
| T3 | `test_wave_orchestrator_verify_refuses_a_receipt_with_a_lost_worker_or_no_temp_volume[case-only-volume]` | `test_run_test_gate.py` | Manifest `C:` and receipt `c:` are refused: exit 5, `TEMP volume` in the message. | Real `pwsh` |
| T4 | `test_an_uninstall_under_a_later_wrapper_is_refused_and_changes_nothing` (`sqlite-tracker`, `fsync-monkeypatch`) | `test_bf1006_no_commit_flush.py` | The refusal raises `#1876 R2-7` and the hook stays installed. Once the later wrapper is off, `connect` is the hook's again. The in-order uninstall works, and a real connection reads FULL. | A real `SqliteTracker` and a real `sqlite3.connect` |
| T5 | `test_xdist_is_the_version_the_private_internals_were_verified_against` (changed) | `test_ad1270f_duration_scheduler.py` | `LoadFileScheduling.add_node_collection is LoadScopeScheduling.add_node_collection` | |

**Focused check** (`-n 0` unless stated):
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1270f_duration_scheduler.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_ci_shard_pytest_plugin.py::test_the_duration_scheduler_receives_the_shard_filtered_collection" tests/test_ad1270f_gen_file_durations.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_run_test_gate.py::test_wave_orchestrator_verify_refuses_a_receipt_with_a_lost_worker_or_no_temp_volume" -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1006_no_commit_flush.py "tests/test_issue1452_stop_leftovers.py::test_a_dropped_connection_is_gone_not_open" "tests/test_issue1452_stop_leftovers.py::test_the_tracker_ignores_connections_other_threads_open" -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1006_no_commit_flush.py -q -n 2
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1006_gate_worker_exit_log.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
Every serial run also exercises `pytest_unconfigure` with the new check. A refusal there would print a traceback and change the exit status to 1. The `-n 2` run does the same in workers.
The source scans in section 11 read changed files; run them once in the consolidated check: `tests/test_bf1030_process_timing_marker.py`, `tests/test_ad1248_slice_c_one_shape.py`, `tests/test_ad1270e2g_crew_models.py`, `tests/test_ad1270f_shutdown_grace.py`.

## 6. Implementation

### Section 1 (commit 1): `tests/fixtures/duration_scheduler.py`

**P-DS-1** (`tests/fixtures/duration_scheduler.py`)

SEARCH:
```python
is never reported and the popped unit is never sent. ``_assign_work_unit``
returns without taking a unit for such a worker; it gets work when it registers,
because ``DSession.worker_collectionfinish`` calls ``schedule()``.
```
REPLACE:
```python
is never reported and the popped unit is never sent. ``_assign_work_unit``
returns without taking a unit for such a worker; it gets work when it registers,
because ``DSession.worker_collectionfinish`` calls ``schedule()``. A replacement
whose collection differs from the official one never registers: xdist's
``add_node_collection`` logs the difference and returns. The override of
``add_node_collection`` remembers such a worker, and ``_assign_work_unit`` then
leaves it to xdist, which treats it as stock xdist does: ``KeyError`` on its
collection when a unit is queued for it, so the run aborts with exit 3, or a
shutdown when none is (#1876 R2-5).
```

**P-DS-2** (`tests/fixtures/duration_scheduler.py`)

SEARCH:
```python
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass
```
REPLACE:
```python
from collections import OrderedDict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
```

**P-DS-3** (`tests/fixtures/duration_scheduler.py`)

SEARCH:
```python
        super().__init__(config, log)
        self._durations = durations
        self._order_pending = False
```
REPLACE:
```python
        super().__init__(config, log)
        self._durations = durations
        self._order_pending = False
        self._rejected: set[WorkerController] = set()  # #1876 R2-5: workers whose collection xdist refused
```

**P-DS-4** (`tests/fixtures/duration_scheduler.py`)

SEARCH:
```python
    def _assign_work_unit(self, node: WorkerController) -> None:
        # BF-1006 (#1870): a replacement worker is listed before it has collected; it gets work when it registers.
        if node not in self.registered_collections:
            return
```
REPLACE:
```python
    def add_node_collection(self, node: WorkerController, collection: Sequence[str]) -> None:
        # #1876 R2-5: xdist refuses a replacement's collection that differs from the official one by logging the
        # difference and returning without registering it. Such a worker is not still collecting: remember it.
        super().add_node_collection(node, collection)
        if node not in self.registered_collections:
            self._rejected.add(node)

    def _assign_work_unit(self, node: WorkerController) -> None:
        # BF-1006 (#1870): a replacement worker is listed before it has collected; it gets work when it registers.
        # #1876 R2-5: one whose collection xdist refused never registers, so it takes xdist's stock path.
        if node not in self.registered_collections and node not in self._rejected:
            return
```

### Section 2 (commit 1): `tests/test_ad1270f_duration_scheduler.py`

**P-TD-1** (`tests/test_ad1270f_duration_scheduler.py`)

SEARCH:
```python
    run.nodes = [run.nodes[1], replacement]
    executed = run.run_to_completion()
    assert sorted(sum(executed.values(), [])) == sorted(run.collection), "every test runs exactly once"
```
REPLACE:
```python
    run.nodes = [run.nodes[1], replacement]
    executed = run.run_to_completion()
    assert sorted(sum(executed.values(), [])) == sorted(run.collection), "every test runs exactly once"


def test_a_replacement_whose_collection_xdist_refuses_takes_the_stock_path_and_aborts_the_run() -> None:
    """#1876 R2-5: xdist refuses a replacement's collection that differs from the official one by logging the
    difference and returning without registering it. Such a worker is not still collecting: the guard used to wait
    for it forever (a hang when no registered worker was left to take the queued unit). It now takes xdist's stock
    path, so the run aborts as stock xdist's does."""
    stock, stock_replacement = _after_one_death(_stock)
    stock.scheduler.add_node_collection(stock_replacement, stock.collection[:-1])
    assert stock_replacement not in stock.scheduler.registered_collections, "premise: xdist refuses the collection"
    with pytest.raises(KeyError):  # premise: DSession.worker_collectionfinish's schedule() then aborts stock xdist
        stock.scheduler.schedule()

    run, replacement = _after_one_death(_guarded_scheduler)
    run.scheduler.add_node_collection(replacement, run.collection[:-1])
    assert replacement not in run.scheduler.registered_collections
    assert run.scheduler.workqueue, "premise: a unit is queued for the replacement"
    with pytest.raises(KeyError):
        run.scheduler.schedule()
    assert replacement.sent == [], "nothing was sent to the refused worker"
```

**P-TD-2** (`tests/test_ad1270f_duration_scheduler.py`)

SEARCH:
```python
    assert LoadFileScheduling._assign_work_unit is LoadScopeScheduling._assign_work_unit
    assert LoadFileScheduling.schedule is LoadScopeScheduling.schedule
```
REPLACE:
```python
    assert LoadFileScheduling._assign_work_unit is LoadScopeScheduling._assign_work_unit
    assert LoadFileScheduling.schedule is LoadScopeScheduling.schedule
    # #1876 R2-5: the override reads a refused collection as "returned without registering the worker".
    assert LoadFileScheduling.add_node_collection is LoadScopeScheduling.add_node_collection
```

**P-TD-3** (`tests/test_ad1270f_duration_scheduler.py`)

SEARCH:
```python
    assert not real.dispatched.exists(), "no scheduler of ours ran: xdist's own did"
    assert real.executed() == sorted(real.nodes), "every collected node ran exactly once"
```
REPLACE:
```python
    assert not real.dispatched.exists(), "no scheduler of ours ran: xdist's own did"
    assert real.executed() == sorted(real.nodes), "every collected node ran exactly once"


# --- #1876 R2-5: a real replacement worker, its collection matching or refused ---------------

#: The real hook only. The dispatch spy of ``_REAL_RUN_CONFTEST`` reads the unit just assigned to the worker, which a
#: guarded return never assigns.
_REPLACEMENT_CONFTEST = '''\
import os
from pathlib import Path

import pytest

from tests.fixtures import duration_scheduler


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_make_scheduler(config, log):
    return duration_scheduler.make_duration_scheduler(
        config, log, durations_path=Path(os.environ["AD1270F_DURATIONS"])
    )
'''
#: Dies the first time it runs (a marker beside it), so xdist starts a replacement. With ``DIFFERS`` the replacement
#: collects one test more than the two original workers did, so xdist refuses its collection.
_DIES_ONCE = '''\
import os
from pathlib import Path

DIFFERS = None
DIED = Path(__file__).with_name("died-once")


def test_dies():
    if not DIED.exists():
        DIED.write_text("1", encoding="utf-8")
        os._exit(1)
    Path(__file__).with_name("ran-again").write_text("1", encoding="utf-8")


if DIFFERS and DIED.exists():

    def test_collected_only_after_the_crash():
        pass
'''


@pytest.mark.process_timing(
    reason="#1876 R2-5: a real nested pytest -n 2 run, its lost worker replaced, must finish inside the 120 s timeout"
)
@pytest.mark.parametrize("differs", [False, True], ids=["collection-matches", "collection-differs"])
def test_a_real_replacement_gets_the_dead_workers_unit_when_it_registers_and_aborts_the_run_when_refused(
    tmp_path: Path, differs: bool
) -> None:
    """#1876 R2-5, through a real DSession. Two files, two workers: the first distribution empties the queue, so both
    workers are told to shut down. The worker running ``test_dies`` is lost; its unit goes back to the queue and only
    the replacement can take it. A replacement whose collection matches is given it; one whose collection xdist refuses
    must end the run as stock xdist does (exit 3), not leave it waiting for ever."""
    project = tmp_path / "project"
    project.mkdir()
    (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (project / "conftest.py").write_text(_REPLACEMENT_CONFTEST, encoding="utf-8")
    body = _DIES_ONCE.replace("DIFFERS = None", f"DIFFERS = {differs}")
    assert f"DIFFERS = {differs}" in body
    (project / "test_dies.py").write_text(body, encoding="utf-8")
    (project / "test_other.py").write_text("def test_other():\n    pass\n", encoding="utf-8")
    durations = tmp_path / "file_durations.json"
    payload = _valid_payload()
    payload["source"].update(testcases=2, total_seconds=3.0)
    payload["files"] = {"test_dies.py": 2.0, "test_other.py": 1.0}
    durations.write_text(json.dumps(payload), encoding="utf-8")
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
    assert any(
        line.startswith(f"{REPORT_PREFIX} heaviest 2 of 2 files first") for line in process.stdout.splitlines()
    ), output
    if differs:
        assert process.returncode == 3, output
        assert "INTERNALERROR" in output and "KeyError" in output, output
        assert not (project / "ran-again").exists(), "the refused replacement ran nothing"
    else:
        assert process.returncode == 1, output  # the lost worker's test is reported as failed
        assert "INTERNALERROR" not in output, output
        assert (project / "ran-again").exists(), "the replacement ran the dead worker's unit once it registered"
```

Commit 1 subject: `Duration scheduler leaves a replacement whose collection xdist refused to xdist's stock path (#1876 R2-5)`. Body ends `Refs #1876.`

### Section 3 (commit 2): `scripts/wave-orchestrator.ps1`

**P-WO-1** (`scripts/wave-orchestrator.ps1`)

SEARCH:
```powershell
    $run = $receipt.run
    if (
      $null -eq $run -or
      -not ($run.temp_volume -is [string]) -or
      -not $run.temp_volume -or
      $manifest.temp_volume -ne $run.temp_volume
    ) {
```
REPLACE:
```powershell
    $run = $receipt.run
    # #1876 R2-6: both fields are copies of one _volume_of string (run_test_gate.py), so any difference, case
    # included, is refused: -cne, not -ne, which ignores case.
    if (
      $null -eq $run -or
      -not ($run.temp_volume -is [string]) -or
      -not $run.temp_volume -or
      $manifest.temp_volume -cne $run.temp_volume
    ) {
```

### Section 4 (commit 2): `tests/test_run_test_gate.py`

**P-RG-1** (`tests/test_run_test_gate.py`)

SEARCH:
```python
elif DEFECT == "other-volume":
    receipt["run"]["temp_volume"] = "Z:"
```
REPLACE:
```python
elif DEFECT == "other-volume":
    receipt["run"]["temp_volume"] = "Z:"
elif DEFECT == "case-only-volume":
    receipt["run"]["temp_volume"] = "c:"
```

**P-RG-2** (`tests/test_run_test_gate.py`)

SEARCH:
```python
    "no-run": "TEMP volume",
    "other-volume": "TEMP volume",
```
REPLACE:
```python
    "no-run": "TEMP volume",
    "other-volume": "TEMP volume",
    # #1876 R2-6: the manifest says "C:"; the wrapper writes one upper-cased string to both, so a case-only
    # difference is no honest receipt.
    "case-only-volume": "TEMP volume",
```

Commit 2 subject: `wave-orchestrator compares the TEMP volume case-sensitively (#1876 R2-6)`. Body ends `Refs #1876.`

### Section 5 (commit 3): `tests/fixtures/no_commit_flush.py`

**P-NC-1** (`tests/fixtures/no_commit_flush.py`)

SEARCH:
```python
``PROBOS_TEST_DURABLE_WRITES=1``, read once when pytest configures, leaves both functions as
they are.
"""
```
REPLACE:
```python
``PROBOS_TEST_DURABLE_WRITES=1``, read once when pytest configures, leaves both functions as
they are.

The hook comes off last in, first out (#1876 R2-7): ``uninstall_no_commit_flush`` puts the two
functions back only while both are still the hook's own, and otherwise raises ``RuntimeError``
and changes nothing.
"""
```

**P-NC-2** (`tests/fixtures/no_commit_flush.py`)

SEARCH:
```python
_LOG = logging.getLogger(__name__)
_originals: dict[str, Callable[..., Any]] = {}
```
REPLACE:
```python
_LOG = logging.getLogger(__name__)
_originals: dict[str, Callable[..., Any]] = {}
_installed: dict[str, Callable[..., Any]] = {}  # #1876 R2-7: the wrapper the hook put in place
```

**P-NC-3** (`tests/fixtures/no_commit_flush.py`)

SEARCH:
```python
    _originals["connect"] = sqlite3.connect
    _originals["fsync"] = os.fsync
    sqlite3.connect = _without_flush(sqlite3.connect)  # type: ignore[assignment]
    os.fsync = no_fsync
    return True


def uninstall_no_commit_flush() -> None:
    """Put back the two functions the hook replaced; nothing to do when it is not installed."""
    if not _originals:
        return
    sqlite3.connect = _originals.pop("connect")  # type: ignore[assignment]
    os.fsync = _originals.pop("fsync")
```
REPLACE:
```python
    _originals["connect"] = sqlite3.connect
    _originals["fsync"] = os.fsync
    wrapper = _without_flush(sqlite3.connect)
    _installed["connect"] = wrapper
    sqlite3.connect = wrapper  # type: ignore[assignment]
    os.fsync = no_fsync
    return True


def uninstall_no_commit_flush() -> None:
    """Put back the two functions the hook replaced; nothing to do when it is not installed.

    Last in, first out (#1876 R2-7). A wrapper installed after the hook (a ``SqliteTracker``, a
    test's ``monkeypatch``) holds the hook's function and puts it back when it comes off, so
    restoring the originals under it would leave new connections at ``synchronous=OFF`` while
    ``installed()`` says False. While ``sqlite3.connect`` is not the hook's wrapper or ``os.fsync``
    is not ``no_fsync``, this raises ``RuntimeError`` and changes nothing.
    """
    if not _originals:
        return
    if sqlite3.connect is not _installed["connect"] or os.fsync is not no_fsync:
        raise RuntimeError(
            "#1876 R2-7: another wrapper was installed after the no-flush hook and is still in place "
            f"(sqlite3.connect is {sqlite3.connect!r}, os.fsync is {os.fsync!r}); take it off first"
        )
    sqlite3.connect = _originals.pop("connect")  # type: ignore[assignment]
    os.fsync = _originals.pop("fsync")
    _installed.clear()
```

### Section 6 (commit 3): `tests/test_bf1006_no_commit_flush.py`

**P-NF-1** (`tests/test_bf1006_no_commit_flush.py`)

SEARCH:
```python
from probos.storage.sqlite_factory import default_factory
from tests.fixtures import no_commit_flush as ncf
```
REPLACE:
```python
from probos.storage.sqlite_factory import default_factory
from tests.fixtures import no_commit_flush as ncf
from tests.fixtures.runtime_lifecycle import SqliteTracker
```

**P-NF-2** (`tests/test_bf1006_no_commit_flush.py`)

SEARCH:
```python
    finally:
        ncf.uninstall_no_commit_flush()
        ncf.install_no_commit_flush({})
    assert ncf.installed() and os.fsync is ncf.no_fsync
```
REPLACE:
```python
    finally:
        ncf.uninstall_no_commit_flush()
        ncf.install_no_commit_flush({})
    assert ncf.installed() and os.fsync is ncf.no_fsync


@pytest.mark.parametrize("later", ["sqlite-tracker", "fsync-monkeypatch"])
def test_an_uninstall_under_a_later_wrapper_is_refused_and_changes_nothing(tmp_path: Path, later: str) -> None:
    """#1876 R2-7: a wrapper installed after the hook puts the hook's function back when it comes off. Had the
    uninstall restored the originals under it, new connections would start at OFF again while ``installed()`` said
    False. The uninstall is refused and changes nothing; once the later wrapper is off it succeeds, and a real
    connection then starts at SQLite's default."""
    assert ncf.installed(), "premise: the session hook is on"
    hook_connect = sqlite3.connect
    tracker = SqliteTracker()
    with pytest.MonkeyPatch.context() as patch:
        if later == "sqlite-tracker":
            tracker.install()
        else:
            patch.setattr(os, "fsync", lambda fd: None)
        try:
            with pytest.raises(RuntimeError, match="#1876 R2-7"):
                ncf.uninstall_no_commit_flush()
            assert ncf.installed(), "the refused uninstall changed nothing"
        finally:
            tracker.uninstall()
    assert sqlite3.connect is hook_connect and os.fsync is ncf.no_fsync, "the later wrapper put the hook back"
    ncf.uninstall_no_commit_flush()
    try:
        assert not ncf.installed()
        assert getattr(sqlite3.connect, "__wrapped__", None) is None, "the real connect is back"
        connection = sqlite3.connect(tmp_path / "durable.db")
        try:
            assert _level(connection) == _FULL
        finally:
            connection.close()
    finally:
        ncf.install_no_commit_flush({})
    assert ncf.installed() and os.fsync is ncf.no_fsync
```

Commit 3 subject: `No-flush hook comes off last in, first out (#1876 R2-7)`. Body ends `Refs #1876.`

### Section 7 (commit 4): `tests/test_bf1006_gate_worker_exit_log.py`

**P-EL-1** (`tests/test_bf1006_gate_worker_exit_log.py`)

SEARCH:
```python
@pytest.fixture
def plugin(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _load("bf1006_gate_pytest_plugin", PLUGIN)
    monkeypatch.setitem(sys.modules, "bf1006_gate_pytest_plugin", module)
    return module
```
REPLACE:
```python
@pytest.fixture
def plugin() -> ModuleType:
    return _load("bf1006_gate_pytest_plugin", PLUGIN)
```

Commit 4 subject: `Drop a redundant sys.modules patch from the exit-log test's plugin fixture (#1876 R2-9)`. Body ends `Refs #1876.`

## 7. Mutation table (to execute; not yet run: this consult was read-only)

| # | Mutant | Killed by |
|---|---|---|
| M1 | Guard without `and node not in self._rejected` (the base code) | T1; T2[collection-differs] (times out at 120 s) |
| M2 | `add_node_collection` records the worker when it *is* registered | T1; T2[collection-differs] |
| M3 | `add_node_collection` override does not call `super()` | T1 (premise assert) and `test_a_completed_real_xdist_run_executes_every_node_exactly_once_heaviest_files_first_rest_in_count_order` |
| M4 | Guard removed (every unregistered worker takes the stock path) | `test_a_schedule_while_a_replacement_collects_does_not_abort_the_run`, `test_a_second_death_while_the_replacement_collects_reports_the_crash_and_requeues_the_work` |
| M5 | `-cne` back to `-ne` | T3 |
| M6 | The `temp_volume` comparison dropped | `[other-volume]` (existing) |
| M7 | The last-in-first-out check removed | T4[sqlite-tracker], T4[fsync-monkeypatch] |
| M8 | The check tests `sqlite3.connect` only | T4[fsync-monkeypatch] |
| M9 | The check tests `os.fsync` only | T4[sqlite-tracker] |
| M10 | The originals restored before the refusal is raised | T4 (`ncf.installed()` after the refusal) |
| M11 | `install` stores the original, not the wrapper, in `_installed` | `test_the_opt_out_leaves_sqlites_default_and_the_real_fsync`; T4 (the in-order uninstall raises) |

- **R2-9:** no mutant. The change has no behaviour.
- **T2's `process_timing` mark:** no mutant. No test fails if it is removed: `PLACED` (`tests/test_bf1030_process_timing_marker.py:24-31`) records BF-1030's own marks only, and the section 5 commands select without `-m`.
- **Campaign of record:** the Builder runs M1-M11 on an overlay of the seven files on the build base and records each file's sha256. Rerun a mutant only if its file differs.
- **Cost:** M1 and M2 wait out T2's 120 s timeout. On Windows a timed-out run may leave a stray worker behind; kill it before the next mutant.

## 8. What This Does NOT Change

- Nothing under `src/`.
- `tests/conftest.py`.
- `scripts/run_test_gate.py`.
- Gate worker counts.
- The xdist pin.
- `SqliteTracker` (its reverse order is considered, deferred).
- `wave-orchestrator.ps1` comparisons other than line 278: `:262` (paths) and the hex digests are untouched.
- PROGRESS.md, DECISIONS.md and the roadmap are unchanged (D5).

## 9. Acceptance Criteria

- T1-T5 pass in the section 5 commands, and the `-n 2` run of `test_bf1006_no_commit_flush.py` exits 0.
- Every existing test in the changed files still passes.
- `check_architecture_principles.py --check` is green.
- M1-M11 are each killed by the named test.
- One canonical full gate, with a receipt.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Properties for the Diff Reviewer**
1. Only the seven files change. There is no new dependency (xdist, pytest and sqlite3 are already imported where they are used).
2. With every collection matching, `DurationOrderedLoadFileScheduling` behaves exactly as before: `_rejected` stays empty, and `add_node_collection` returns whatever xdist's does.
3. A worker is added to `_rejected` only after `super().add_node_collection` returned without registering it.
4. `uninstall_no_commit_flush` changes nothing before it raises, and in order it restores both originals and clears `_installed`. `install` records exactly the wrapper it assigns.
5. The opt-out test's sequence still passes unchanged.
6. The new real run drops `PYTEST_*` and `PROBOS_GATE_*` (so no outer exit log is inherited) and uses `-c` with its own `pytest.ini`. It carries `@pytest.mark.process_timing` with a literal reason naming its 120 s timeout, so a gate called with `--serial-process-timing` deselects both cases from its parallel run (`scripts/run_test_gate.py:3092-3096`) and runs them with `-n 1 -m process_timing` on this file (`:2192-2198`).
7. Commit 4 changes no behaviour.
8. ASCII only; CRLF preserved in the working copies.

**PR body:** "#1876 BF-1006 round-2 residuals.
- R2-5: the duration scheduler leaves a replacement whose collection xdist refused to xdist's stock path (exit 3), instead of waiting for ever.
- R2-6: `wave-orchestrator.ps1` compares the TEMP volume with `-cne`.
- R2-7: the no-flush hook comes off last in, first out, and refuses otherwise.
- R2-9: a redundant line is dropped.

Nothing under `src/` changes. Refs #1876."

## 10. Verified Against Codebase (2026-12-09, base `9730e673`; line numbers are the base's)

```
git rev-parse HEAD -> 9730e6738e89392d9392ad55c48d5cc8003d2282; git status --short -> clean
tests/fixtures/duration_scheduler.py 38-45 "one exception for a replacement worker"; 56-65 BF-1006 paragraph; 102 collections.abc import;
  110-113 TYPE_CHECKING WorkerController; 297-306 __init__; 324-331 _assign_work_unit (326 the guard); 361-366 _missing_internals
xdist/scheduler/loadscope.py 93-99 registered_collections; 114-121 collection_is_completed; 129-130 tests_finished on workqueue;
  166-205 remove_node (181 pop, 200 update, 202-203 reschedule); 207-236 add_node_collection (222 completed, 227-234 log + return, 236 register);
  263-282 _assign_work_unit (268 popitem, 275 registered_collections[node], 282 send); 313-336 _reschedule (320-326 shutdown on empty);
  338-407 schedule (352-355 later calls, 404-407 shutdown when the first distribution empties the queue)
xdist/dsession.py 146-166 loop_once (148-157 wait loop, 163 call, 165 tests_finished); 172-191 workerready -> add_node;
  238-267 errordown (242-245 KeyError swallowed, 264-266 clone); 274-306 collectionfinish (293 add_node_collection, 298-306 schedule);
  383-397 _clone_node; 556-568 max restart default numprocesses*4
xdist/remote.py 142-149 sessionfinish sends workerfinished; 427 pytest_cmdline_main (no _ensure_unconfigure of its own)
_pytest/main.py 334-335 INTERNAL_ERROR; 351-360 sessionfinish then config._ensure_unconfigure()
_pytest/config/__init__.py 198-205 main: _ensure_unconfigure in finally, uncaught; 1167-1179 _ensure_unconfigure
_pytest/monkeypatch.py 293-297 setitem records dic.get(name); 418 undo restores it
tests/conftest.py 33 import; 68-76 pytest_configure installs; 79-81 pytest_unconfigure uninstalls; 374-395 scheduler hook
tests/fixtures/no_commit_flush.py 36-41 docstring tail; 54-55 _LOG, _originals; 106 __wrapped__; 110-112 installed();
  115-129 install (125-128); 132-137 uninstall
tests/fixtures/runtime_lifecycle.py 41-43 imports pytest, probos; 166-203 SqliteTracker (182-198 install, 200-203 uninstall); 205-215 with
tests/test_bf1006_no_commit_flush.py 23-24 imports; 26-28 opt-out skip; 30 _FULL; 34-35 _level; 299-319 opt-out test
scripts/wave-orchestrator.ps1 217 manifest sha256; 262 collection_path -ne; 266-281 the block (278 temp_volume -ne)
scripts/run_test_gate.py 1415-1431 _volume_of (1424 drive.upper()); 1921/1930 manifest = asdict(result); 2418; 2457 receipt run;
  2955 temp_volume = _volume_of(...); 3357 temp_volume=temp_volume
tests/test_run_test_gate.py 115/123 stub (plain triple-quoted after the f-prefix line); 148-158 manifest "C:"; 198-207 receipt, DEFECTs;
  2326-2332 _BF1006_REFUSALS; 2335-2417 the verify test (2415 returncode 5)
tests/test_bf1006_gate_worker_exit_log.py 30-36 _load (34 sys.modules); 44-48 plugin; 69 g:\ -> "G:"; 402-407 env filter precedent
tests/test_ad1270f_duration_scheduler.py 13-45 imports (json, os, subprocess, sys, REPORT_PREFIX); 47 REPO_ROOT; 50 _QUIET;
  104-121 _Node; 144-168 _Run; 206-219 _valid_payload; 494-551 BF-1006 tests (499-506 _after_one_death, 509-510 _guarded_scheduler);
  1212-1223 pin test; 1345-1386 _REAL_RUN_CONFTEST (1366-1372 spy); 1429-1463 _run_real_xdist; 1497-1529 last test
tests/test_ci_shard_pytest_plugin.py 87-88, 253; tests/test_ci_shards.py 197; tests/test_ad1270f_gen_file_durations.py 29-30
scripts/check_architecture_principles.py 1195 --check
git ls-files --eol: all seven files i/lf w/crlf
```

## 11. Absence Verified (2026-12-09)

| Claim | Search run | Found | Holds |
|---|---|---|---|
| Nothing else assigns `sqlite3.connect` | `sqlite3\.connect\s*=\|setattr\(\s*sqlite3\|"sqlite3\.connect"\|sqlite3, "connect"` over `tests,scripts,src` | `runtime_lifecycle.py:198,202`; `no_commit_flush.py:127,136`; strings only at `check_architecture_principles.py:192`, `test_ad1124...:2059`, `test_ad1270b...:139,344,1405,1425` | yes |
| No installed package assigns it | `pysqlite3\|sqlite3\.connect\s*=\|setattr\(sqlite3` in venv `site-packages` `*.py` | none | yes |
| No `patch("sqlite3...")` or `reload` of sqlite3 | `patch(\.object)?\(\s*["']?sqlite3\|reload\(.*sqlite\|modules\[["']sqlite3` in `tests` and repo | none | yes |
| Uninstall callers | `uninstall_no_commit_flush` | `conftest.py:33,81`; `test_bf1006_no_commit_flush.py:301,317`; def `:132` | yes |
| Every `SqliteTracker` is scoped | `SqliteTracker\(\|\.uninstall\(\)` in `tests` | `with` at `test_ad1240...:4273`, `test_issue1452...:95,125,134,186`; fixture `test_issue1419...:140-143` (function scope) | yes |
| `os.fsync` replacements are function-scoped | `setattr\((os\|...)fsync\|os\.fsync\s*=` in `tests`; `MonkeyPatch\(\)\|MonkeyPatch\.context\|scope="(session\|module\|class)"` in those files; rerun 2026-12-12 as `setattr\([^)]*fsync\|os\.fsync\s*=` | eight test functions: `monkeypatch.setattr` at `test_ad1378_s2b_nature.py:655,682,741,1857` (`1857` patches `nature.os`, the `os` module), `test_ad1378_s2_recordings.py:612,616`, `test_ad1378_s2_wire_hearing.py:469`, `test_ad1378_s2_wire_synth.py:450`, `test_note_taker_save.py:380`; contexts at `s2b_nature:622,635`; no wider scope | yes |
| No other `temp_volume` comparison in PowerShell | `temp_volume` in `*.ps1` | `wave-orchestrator.ps1:276-278` | yes |
| Source scans that read a changed file (rerun 2026-12-12; the 2026-12-09 row searched only the changed files and was false) | `"tests"\)\.rglob\|TESTS(_DIR\|_ROOT)?\.rglob\|tests_dir\.rglob\|"tests"\)\.glob` in `tests`; `glob\(["'][^"']*\.ps1\|"scripts"\)\.r?glob` and `wave-orchestrator` in `tests`; `fast_teardown\|crew_execution\|src/probos/config\.py` in the six changed `.py` files | (a) `test_bf1030_process_timing_marker.py:88-97` (`root.rglob`, default `tests`: found by reading, not by the pattern) parses each file naming the marker, now `test_ad1270f_duration_scheduler.py` too; it fails only on a mark without one literal `reason=` (`:38-49`). (b) `test_ad1248_slice_c_one_shape.py:251-262` parses every `tests/**/*.py`; it fails on a file that does not parse or on a copy of `EXPECTED_SHAPE` (`:47`) outside its pin. (c) `test_ad1270e2g_crew_models.py:718-739` flags `Path`/`_text("src/probos/config.py")`; no changed file names that path. (d) `test_ad1270f_shutdown_grace.py:902-916,1067-1072` read every `tests/**/*.py` except the factory (`tests/fixtures/runtime_factory.py`); none of the six changed `.py` files names `fast_teardown` or meets their fast-teardown predicates. (e) `wave-orchestrator.ps1` is named only in `test_run_test_gate.py`; no `.ps1` glob | (c) and (d) cannot fail on this change; (a) and (b) can only through a malformed mark or an unparsable file; all four run in the consolidated check (section 5) |
| No existing `add_node_collection` override, `_rejected` or `_installed` | `registered_collections\|add_node_collection` in `tests`; `_installed\b\|_rejected\b` in the four files | calls only (`test_ad1270f...:166,527,546`); no names | yes |
| New test names and constants are free | `def test_an_uninstall_under\|def test_a_real_replacement\|takes_the_stock_path\|_REPLACEMENT_CONFTEST\|_DIES_ONCE\|case-only-volume` in `tests` | none | yes |
| No ruff line-length or rule config | `line-length\|\[tool\.(ruff\|black\|mypy)` in `pyproject.toml` | none | yes |

## 12. Check again at build time

- Re-grep every SEARCH anchor in section 6 on the build base. Each must match once in the CRLF-normalised file, at its turn.
- Confirm that no in-flight change (AD-1373/BF-1039 S1, AD-1375 S1, G5 slice 1) edited any of the seven files. If one did, re-anchor.
- **T2 output text.** If T2[collection-differs] exits 3 but the output lacks `KeyError` or `INTERNALERROR`, stop and report the output. Do not loosen the assertion.
- Record T2's wall time for both cases in the build report.

## 13. Prior Art and Blind Spots

- **External prior art:** skipped. This is ProbOS-specific test plumbing around a pinned xdist 3.8. The behaviour cited is read from the installed source. No reference-project review applies.
- **Blind spot 1: no existing test crosses the guarded scheduler with a real replacement.** BF-1006's real crash run (`test_bf1006_gate_worker_exit_log.py:388-421`) runs outside the repository's conftest, so it uses stock xdist. T2[collection-matches] is the first test that does.
- **Blind spot 2: a refusal at unconfigure in an xdist worker may not reach the controller** (D3). Reach today is zero.
- **Blind spot 3: the reverse order for `SqliteTracker`.** A tracker removed while the hook was re-installed above it is considered, deferred.

## 14. Rollout

There is nothing to deploy. The first canonical gate after the merge shows no regression in these ways:
1. The gate log carries the same `AD-1270f duration scheduler: heaviest K of N files first ...` line. That shows the subclass ran.
2. The receipt shows `collection.totals.workers_lost` 0, the exactly-once validation passes, and `run.temp_volume` equals the manifest's `temp_volume` byte for byte.
3. Its junit carries T1-T5 as passed.
4. A refusal in the gate's controller would end the pytest child with a traceback and a nonzero exit, and the gate would be red. A refusal in a worker is not shown reliably (D3).

Neither the R2-5 nor the R2-6 path runs in a normal gate. Their evidence is T1-T3.

**On #1876, after the merge** (tick each line, with this note):
- **R2-5:** "Fixed in PR #<n> (`<merge>`). A replacement whose collection xdist refuses now takes xdist's stock path, and the run aborts with exit 3 instead of waiting. Proved by a fake-node test (stock and guarded raise the same `KeyError`) and a real two-worker run with a control. Does not cover other xdist versions (pinned 3.8)."
- **R2-6:** "Fixed in PR #<n>. `-cne`; a case-only difference is refused (ps1 test id `case-only-volume`). Both fields remain copies of one upper-cased `_volume_of` string, so an honest run is unaffected."
- **R2-7:** "Fixed in PR #<n>. The hook comes off last in, first out and otherwise raises, changing nothing, for both `sqlite3.connect` and `os.fsync`. Proved with a real `SqliteTracker` and a real connection. At unconfigure in an xdist worker the report may not reach the controller."
- **R2-9:** "Done in PR #<n>; no behaviour change."
