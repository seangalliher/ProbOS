# AD-1391 S3b-R3 (#1968): a `--select` run records each worker's collection seconds and the pytest and xdist versions in its selection record

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (s3br3), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-09 -- the oracle reads a new file from a `CREATE: <path>` line, not from the old label line of block P-T-1, so it had applied 13 of the 14 blocks and left the new test file out; the label line now names the file in the form the oracle reads. The file's content and every other block are unchanged. Base: main `8b706d76` (BF-1020 S3 merged), where the oracle finds every SEARCH once.
**Revised by:** the orchestrator, 2026-12-09 -- round 1 of the review (whole candidate `be257239`) found two defects, both reproduced first-hand. F1: `_installed_version` returned the first record of a distribution, but a `purelib` can hold several (a leftover `dist-info`, an `egg-info` beside it), so the block could name a version the child does not import; the block now records a version only when the records agree on exactly one (`_installed_versions`, D4). F2: the `replace(...)` that adds the block to the plan sat outside the report-only guard, so a fault there cost a passing run its manifest and receipt; `_plan_with_run_collection` now guards it (D5). Tests U4 and U5 follow the rename; U6, U7 and R5 are new; M12 and M13 are re-anchored, M3 to M5 are re-anchored to the helper, and M15 to M19 are new. Two statements that the review could not verify were softened (section 1 and the tracker texts).
**Revised by:** the orchestrator, 2026-12-09 -- round 2 of the review (whole candidate `cdaf66bb`) found one wording defect in this file: the section 7 row for R5 gave the failure of the round-1 head as its failure on the base. On the base source, which has no record assembly, R5 fails at its premise assertion; on the round-1 head the planted `RuntimeError` escapes `main`. The row and acceptance criterion 2 now say both. Section 6 is unchanged, so the oracle's emit of the code, the tests and the trackers is byte-identical to the previous revision's.
**File in the repository:** `prompts/ad-1391-s3b-r3-collection-records.md`
**Status:** Ready to build from `fb04a631` (the S3b-R2 candidate: three commits on main `0617f8b4`).
**Owning issue:** #1968. Commit and PR text say `Refs #1968`.
**Number:** none (a slice of AD-1391); `scripts/ad_ceiling.py` was not run.
**Dependencies:** S3b-R2 (built, gated and merged before this slice). One anchor sits in lines S3b-R2 adds: P-T-6 (`tests/test_ad1391_selected_gate.py`, the refused-run test). Every other anchor is in lines older than S3b-R2.
**Estimated tests:**
- New file `tests/test_ad1391_s3b_r3_collection_records.py`: 7 test functions, 17 cases (four parametrized: 6, 3, 2 and 3 cases).
- `tests/test_ad1391_selected_gate.py`: 2 new functions (2 cases), 3 functions changed. The file goes from 18 functions / 52 cases to 20 / 54.
- New cases in all: 19.
**Blocks:** 15 (4 gate, 2 timing helper, 7 test, 2 tracker).
**Line endings:** the new test file is LF and ASCII. Every existing file this contract edits is checked out with CRLF in the Captain's worktrees, so each SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

A2 (2026-12-08) was diagnosed by reading each worker's `<stem>.collection-workers/gwN.json` by hand. The manifest of a `--select` run records the census time (`selection.collect_seconds`, `run_test_gate.py:2619`) but no per-worker collection time of the run itself. The plugin stamps both ends of a worker's collection in its `timing.events` (`session_start` and `collection_finished`, `_gate_pytest_plugin.py:174-179`). For example, A2's gw0 runs from 210353.14 to 212136.609, which is 1,783.5 s.

The week-one review and the live check A3 need these seconds in the record. They also need the pytest and xdist versions, because the cost depends on pytest's collection (S3b-R2's cause). Nothing writes either today (Absence A1).

## 2. Solution

1. **The block.** A `--select` run's `selection` or `selection_fallback` record gains `run_collection`:
   - `pytest` and `xdist`: the version the interpreter's site-packages (`purelib`) records for each, or `null` when it records none or more than one version.
   - `worker_collection_seconds`: for each of `gw0..gwN-1`, `collection_finished` minus `session_start` on that worker's monotonic clock, in seconds rounded to the millisecond; `null` for a worker without that evidence.
   - `error`: `null`, or what is missing.
2. **When.** `main` adds it in its `finally` (through `_plan_with_run_collection`), after the gate's clock stops, as it builds the duration budget. It reads the `gw0..gwN-1` files the proof accepted. When the proof did not pass (`collection_totals` is `None`), the record holds `null`.
3. **Report-only.** `_run_collection` turns anything it raises, except `KeyboardInterrupt`, into a block whose values are `null` and whose `error` names the exception. `_plan_with_run_collection` leaves the plan as it was when adding the block raises anything but `KeyboardInterrupt`.
4. **Reach.**
   - The manifest carries the block through `manifest_keys`.
   - A selected receipt carries it through `selection`.
   - A fall-back's schema-1 receipt carries no `selection`, so a fall-back's block is in its manifest only.
5. **One owner of the formula.** `scripts/_gate_timing.py` gains `collection_seconds(worker)`. `_busy_of`'s gate-balance timeline uses it for its own `collection_seconds`.

Heavier designs rejected:
- **A top-level manifest key:** a selected receipt would need a new key as well.
- **The collection artefact:** it is written inside the proof (`:1774`), which would then hold measurement.
- **`duration_budget`:** every full manifest would change, and with them the exact pins at `tests/test_gate_timing.py:1316` and `:1325`.
- **A version written by each worker into `gwN.json`:** it changes the worker file, whose keys `tests/test_gate_timing.py:366` pins.

## 3. Decisions

- **D1. The key is `run_collection`, inside the record.**
  - The receipt already has a top-level `collection` (the artefact, `:2445`), and the record's `collect_seconds` is the census, so the name says it is the run's.
  - Every reader of the record keys on whether `selection` is present, never on its contents (section 4).
- **D2. The seconds come from `session_start` to `collection_finished`.**
  - This is pytest's collection itself. It is what gate-balance reports as `collection_seconds` (`_gate_timing.py:526`), and what S3b-R2's 358 s criterion compares.
  - `plugin_loaded` would add worker start-up (about 1 s in A2). `first_test_start` would add xdist's scheduling wait (`start_wait_seconds`).
- **D3. The worker files are read again, through the timing helper.**
  - `load_worker_evidence` validates each block (`_gate_timing.py:322-392`); a rejected block counts as no evidence.
  - Re-reading leaves the proof's signature and `CollectionTotals` as they are.
- **D4. The versions come from `purelib`, and a version is recorded only when its records agree.**
  - The child runs with `-I`, keeps only paths under the interpreter's prefix, and refuses a pytest outside `purelib` (`_pytest_bootstrap`, `:1289-1299`).
  - `importlib.metadata.distributions(name=..., path=[purelib])` therefore reads the records beside the pytest the child imports, not one on the wrapper's own `sys.path`.
  - A record is not the import. A `purelib` can hold several records of one name (a leftover `dist-info`, an `egg-info` beside it), and nothing says which of them the child imports. `_installed_versions` returns the distinct versions the records name; the block records a version only when there is exactly one, and otherwise holds `null` and names them in `error` (review round 1, F1).
- **D5. Report-only, after the clock.**
  - The block is built after `elapsed_seconds` is taken (`:3209`), so it adds no recorded gate time.
  - A fault in building it becomes an error text. A fault in adding it to the plan leaves the plan as it was (`_plan_with_run_collection`; review round 1, F2). Neither changes the exit code, the manifest's other keys or the receipt. Ctrl+C propagates, as it does from `_compute_duration_budget`.
- **D6. Only `error` is added beyond the sketch.**
  - Worker count, max and mean derive from the map.
  - The target count is `selection.targets`; the node counts are `collection_totals.nodes` and `selection.selected_node_count`.
  - Start-wait and tail belong to gate-balance. The record stays small and sets no budget.
- **D7. Without `--select` nothing changes.**
  - `selection_plan` is `None`, so the new branch does not run and the manifest keeps exactly `GateResult`'s fields.
  - `_busy_of`'s value is the same, so `duration_budget` and gate-balance are unchanged.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Manifest writer | `_write_manifest`, `run_test_gate.py:1914-1931` | Writes the record as before, now holding `run_collection` |
| Selected receipt | `_write_success_receipt`, `:2452-2458` | `selection` holds `run_collection` |
| Fall-back receipt | `:2417-2451` | Unchanged: schema 1, no `selection` |
| Flake record | `gate_flake_record.py:274` | Unchanged: tests whether `selection` is present |
| Selector and durations readers | `select_tests.py:1816`, `gen_file_durations.py:115` | Read the artefact; unchanged (the artefact gains no key) |
| Gate-balance timeline | `_gate_timing._busy_of`, `:526` | Same value through `collection_seconds` |
| Week-one review | `.github/agents/orchestrator.agent.md:170-174` | Reads named keys; unchanged (the Captain's) |
| A3 recorder, S5 status line | the orchestrator | May read `selection.run_collection` |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order, and each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `scripts/run_test_gate.py`

**P-G-1**: the import.

SEARCH:
```
import importlib.util
import json
import locale
```
REPLACE:
```
import importlib.metadata
import importlib.util
import json
import locale
```

**P-G-2**: the key and the distributions.

SEARCH:
```
_SELECTED_RECEIPT_KIND = "selected"
_DEFAULT_BASE_REF = "origin/main"
```
REPLACE:
```
_SELECTED_RECEIPT_KIND = "selected"
# AD-1391 S3b-R3 (#1968): the key of a --select run's selection or selection_fallback record that holds its run's
# per-worker collection seconds and the pytest and xdist versions they were measured under (_run_collection). The
# receipt's "collection" names the collection artefact and the record's "collect_seconds" the census, hence the name.
_RUN_COLLECTION_KEY = "run_collection"
# (the block's key, the distribution importlib.metadata finds it under)
_RUN_COLLECTION_DISTRIBUTIONS: tuple[tuple[str, str], ...] = (("pytest", "pytest"), ("xdist", "pytest-xdist"))
_DEFAULT_BASE_REF = "origin/main"
```

**P-G-3**: the version reader and the block, after `_collection_selection`.

SEARCH:
```
        "full_nodes_sha256": plan.record["full_nodes_sha256"],
    }


def _execute_phase(
```
REPLACE:
```
        "full_nodes_sha256": plan.record["full_nodes_sha256"],
    }


def _installed_versions(distribution: str) -> tuple[str, ...]:
    """AD-1391 S3b-R3 (#1968): the distinct versions this interpreter's ``purelib`` (site-packages, where
    ``_pytest_bootstrap`` requires the gate's pytest to be) records for ``distribution``, sorted; empty when it
    records none. A record is not the import: a ``purelib`` can hold several records of one name (a leftover
    ``dist-info``, an ``egg-info`` beside it), and nothing here says which of them the gate's child imports, so a
    caller reads a version only when exactly one is returned."""
    purelib = sysconfig.get_paths()["purelib"]
    found = importlib.metadata.distributions(name=distribution, path=[purelib])
    return tuple(sorted({record.version for record in found if record.version}))


def _run_collection(collection_dir: Path, *, expected_workers: int) -> dict[str, object]:
    """AD-1391 S3b-R3 (#1968): the ``run_collection`` block of a ``--select`` run's record. Report-only.

    ``pytest`` and ``xdist`` are the version the interpreter's site-packages records for each (``_installed_versions``):
    ``None`` when it records none or more than one, and ``error`` says which.
    ``worker_collection_seconds`` maps each of ``gw0..gw(N-1)`` to its collection time, ``collection_finished`` minus
    ``session_start`` on that worker's monotonic clock (``_gate_timing.collection_seconds``), rounded to milliseconds;
    a worker whose file is missing or invalid, or whose ``timing`` block is absent, rejected or lacks either stamp,
    maps to ``None``. ``error`` is ``None`` when every value is present, and otherwise says what is missing, with the
    loader's own texts. Anything this raises but ``KeyboardInterrupt`` becomes a block whose values are ``None`` and
    whose ``error`` names the exception, so the record never changes the gate's outcome.
    """
    try:
        timing = _load_gate_timing()
        worker_ids = [f"gw{index}" for index in range(expected_workers)]
        load = timing.load_worker_evidence(collection_dir, worker_ids)
        measured = {worker.worker: timing.collection_seconds(worker) for worker in load.workers}
        seconds: dict[str, float | None] = {}
        for worker_id in worker_ids:
            value = measured.get(worker_id)
            seconds[worker_id] = None if value is None else round(value, 3)
        installed = {key: _installed_versions(name) for key, name in _RUN_COLLECTION_DISTRIBUTIONS}
        versions = {key: (found[0] if len(found) == 1 else None) for key, found in installed.items()}
        problems = [*load.errors, *load.warnings]
        missing = [worker_id for worker_id, value in seconds.items() if value is None]
        if missing:
            problems.insert(0, "no collection seconds for " + ", ".join(missing))
        for key, name in _RUN_COLLECTION_DISTRIBUTIONS:
            if not installed[key]:
                problems.append(f"no {name} distribution in this interpreter's site-packages")
            elif len(installed[key]) > 1:
                several = ", ".join(installed[key])
                problems.append(f"{name} has several versions in this interpreter's site-packages: {several}")
        block: dict[str, object] = {
            **versions,
            "worker_collection_seconds": seconds,
            "error": "; ".join(problems)[:_DURATION_BUDGET_ERROR_LIMIT] if problems else None,
        }
        return json.loads(json.dumps(block, allow_nan=False))
    except KeyboardInterrupt:
        raise
    except BaseException as exc:  # report-only work must not replace the gate's outcome
        return {
            "pytest": None,
            "xdist": None,
            "worker_collection_seconds": None,
            "error": _safe_exception_text(exc),
        }


def _plan_with_run_collection(
    plan: SelectionPlan,
    *,
    collection_dir: Path,
    collection_totals: CollectionTotals | None,
    expected_workers: int,
) -> SelectionPlan:
    """AD-1391 S3b-R3 (#1968): ``plan`` with its record's ``run_collection`` set: ``_run_collection``'s block, read
    from the gw0..gwN-1 files the proof accepted, or ``None`` when the proof did not pass (``collection_totals`` is
    ``None``). Report-only and called after the gate's clock stops, as the duration budget is: anything this raises
    but ``KeyboardInterrupt`` leaves ``plan`` as it was, so a fault in the report never costs the run its manifest or
    its receipt."""
    try:
        block = (
            None
            if collection_totals is None
            else _run_collection(collection_dir, expected_workers=expected_workers)
        )
        return replace(plan, record={**plan.record, _RUN_COLLECTION_KEY: block})
    except KeyboardInterrupt:
        raise
    except BaseException:  # report-only work must not replace the gate's outcome
        return plan


def _execute_phase(
```

**P-G-4**: `main` adds the block to the record after the duration budget and before the manifest.

SEARCH:
```
            collection_totals=collection_totals,
            expected_workers=args.workers,
        )
        flake_listed = _flake_listed(repo_root, failed_nodeids)
```
REPLACE:
```
            collection_totals=collection_totals,
            expected_workers=args.workers,
        )
        if selection_plan is not None:
            # AD-1391 S3b-R3 (#1968): the --select run's record gains its run's collection record.
            selection_plan = _plan_with_run_collection(
                selection_plan,
                collection_dir=collection_dir,
                collection_totals=collection_totals,
                expected_workers=args.workers,
            )
        flake_listed = _flake_listed(repo_root, failed_nodeids)
```

### Section 2: `scripts/_gate_timing.py`

**P-TM-1**: the public span, after `_wall`.

SEARCH:
```
def _wall(events: Mapping[str, Stamp | None], name: str) -> float | None:
    stamp = events[name]
    return None if stamp is None else stamp["wall"]
```
REPLACE:
```
def _wall(events: Mapping[str, Stamp | None], name: str) -> float | None:
    stamp = events[name]
    return None if stamp is None else stamp["wall"]


def collection_seconds(worker: WorkerEvidence) -> float | None:
    """A worker's collection time in raw seconds: ``collection_finished`` minus ``session_start`` on the worker's
    monotonic clock, from its validated ``timing`` block; ``None`` without one or when either stamp is null.

    AD-1391 S3b-R3 (#1968): the gate wrapper records it per worker for a ``--select`` run (``run_collection``), and
    ``_busy_of`` reports the same value as ``collection_seconds``.
    """
    if worker.timing is None:
        return None
    return _span(worker.timing.events, "collection_finished", "session_start")
```

**P-TM-2**: the gate-balance timeline uses it.

SEARCH:
```
            "collection_seconds": _span(events, "collection_finished", "session_start"),
```
REPLACE:
```
            "collection_seconds": collection_seconds(worker),
```

### Section 3: tests

**P-T-1**: the new test file.

CREATE: `tests/test_ad1391_s3b_r3_collection_records.py`
```
"""AD-1391 S3b-R3 (#1968): a --select run records each worker's collection seconds and the versions behind them.

A2 (2026-12-08) was diagnosed by reading each worker's gwN.json by hand: the manifest recorded no per-worker
collection time. A --select run's selection or selection_fallback record now holds run_collection: the pytest and
xdist versions the interpreter's site-packages records (a version only when its records agree on one) and, for each
of gw0..gwN-1, collection_finished minus session_start on that worker's monotonic clock, from the worker files the
proof accepted. It is report-only: a worker without that evidence maps to None and the error text says why, a fault
in building the record becomes an error text, and a fault in adding it to the plan leaves the plan as it was. The
real-run rows are in tests/test_ad1391_selected_gate.py.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
EVENTS = (
    "plugin_loaded",
    "session_start",
    "collection_finished",
    "first_test_start",
    "last_test_end",
    "session_finish",
)
# case: (gw1's seconds in the record; a text the error holds, or None when the record has no error)
RECORD_CASES: dict[str, tuple[float | None, str | None]] = {
    "valid": (0.25, None),
    "no-timing": (None, "no collection seconds for gw1"),
    "null-stamp": (None, "no collection seconds for gw1"),
    "rejected-timing": (None, "gw1: unsupported timing version 2"),
    "missing-file": (None, "missing worker evidence gw1.json"),
    "not-json": (None, "unreadable worker evidence gw1.json"),
}
FAULTS: dict[str, type[BaseException]] = {
    "runtime-error": RuntimeError,
    "system-exit": SystemExit,
    "keyboard-interrupt": KeyboardInterrupt,
}
# case: (the pytest records planted in site-packages as (directory, metadata file, version); the versions read; the
# record's pytest value; a text its error holds, or None). One pytest-xdist record, 3.2.1, is planted in every case.
VERSION_CASES: dict[str, tuple[list[tuple[str, str, str]], tuple[str, ...], str | None, str | None]] = {
    "agree": (
        [("pytest-8.1.1.dist-info", "METADATA", "8.1.1"), ("pytest-8.1.1-py3.12.egg-info", "PKG-INFO", "8.1.1")],
        ("8.1.1",),
        "8.1.1",
        None,
    ),
    "disagree": (
        [("pytest-8.1.1.dist-info", "METADATA", "8.1.1"), ("pytest-0.1.0.dist-info", "METADATA", "0.1.0")],
        ("0.1.0", "8.1.1"),
        None,
        "pytest has several versions in this interpreter's site-packages: 0.1.0, 8.1.1",
    ),
}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def gate() -> ModuleType:
    return _load("ad1391_s3b_r3_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture(scope="module")
def timing(gate: ModuleType) -> ModuleType:
    """The timing helper the wrapper itself loads."""
    return gate._load_gate_timing()


def _stamp(monotonic: float) -> dict[str, float]:
    return {"monotonic": monotonic, "wall": 1_800_000_000.0 + monotonic}


def _timing_block(start: float, finished: float | None) -> dict[str, Any]:
    """A version-1 timing block of a worker that ran no test; plugin_loaded is one second before session_start."""
    events: dict[str, Any] = dict.fromkeys(EVENTS)
    events["plugin_loaded"] = _stamp(start - 1.0)
    events["session_start"] = _stamp(start)
    events["collection_finished"] = None if finished is None else _stamp(finished)
    return {"version": 1, "events": events, "files": {}}


def _worker_text(worker_id: str, block: dict[str, Any] | None) -> str:
    payload: dict[str, Any] = {"schema_version": 1, "worker_id": worker_id, "exitstatus": 0, "executed_nodeids": []}
    if block is not None:
        payload["timing"] = block
    return json.dumps(payload)


def _gw1(case: str) -> str | None:
    """gw1's file for one case of RECORD_CASES; None leaves it unwritten."""
    if case == "missing-file":
        return None
    if case == "not-json":
        return "{"
    if case == "no-timing":
        return _worker_text("gw1", None)
    if case == "null-stamp":
        return _worker_text("gw1", _timing_block(200.0, None))
    if case == "rejected-timing":
        return _worker_text("gw1", {**_timing_block(200.0, 200.2504), "version": 2})
    return _worker_text("gw1", _timing_block(200.0, 200.2504))


def _workers(directory: Path, gw1: str | None) -> Path:
    workers = directory / "run.collection-workers"
    workers.mkdir()
    (workers / "gw0.json").write_text(_worker_text("gw0", _timing_block(100.0, 101.5)), encoding="utf-8")
    if gw1 is not None:
        (workers / "gw1.json").write_text(gw1, encoding="utf-8")
    return workers


def _site_packages(root: Path, pytest_records: list[tuple[str, str, str]]) -> Path:
    """A site-packages directory holding the given pytest records and one pytest-xdist record (3.2.1)."""
    purelib = root / "purelib"
    purelib.mkdir()
    records = [(folder, header, "pytest", version) for folder, header, version in pytest_records]
    records.append(("pytest_xdist-3.2.1.dist-info", "METADATA", "pytest-xdist", "3.2.1"))
    for folder, header, name, version in records:
        (purelib / folder).mkdir()
        (purelib / folder / header).write_text(
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n", encoding="utf-8"
        )
    return purelib


def test_collection_seconds_is_the_span_from_session_start_to_collection_finished(timing: ModuleType) -> None:
    assert timing.EVENT_NAMES == EVENTS, "premise: the planted blocks hold every event"
    events = _timing_block(100.0, 101.5)["events"]

    def worker(block: Any) -> Any:
        return timing.WorkerEvidence(worker="gw0", index=0, exitstatus=0, executed_nodeids=(), timing=block)

    assert timing.collection_seconds(worker(timing.WorkerTiming(events=events, file_seconds={}))) == 1.5
    assert timing.collection_seconds(worker(None)) is None
    unfinished = timing.WorkerTiming(events={**events, "collection_finished": None}, file_seconds={})
    assert timing.collection_seconds(worker(unfinished)) is None


@pytest.mark.parametrize("case", sorted(RECORD_CASES))
def test_the_record_holds_each_workers_collection_seconds_or_says_why_not(
    case: str, gate: ModuleType, tmp_path: Path
) -> None:
    gw1_seconds, text = RECORD_CASES[case]
    block = gate._run_collection(_workers(tmp_path, _gw1(case)), expected_workers=2)
    assert (block["pytest"], block["xdist"]) == (
        importlib.metadata.version("pytest"),
        importlib.metadata.version("pytest-xdist"),
    )
    assert block["worker_collection_seconds"] == {"gw0": 1.5, "gw1": gw1_seconds}
    if text is None:
        assert block["error"] is None
        return
    assert block["error"].startswith("no collection seconds for gw1") and text in block["error"], block["error"]


@pytest.mark.parametrize("case", sorted(FAULTS))
def test_a_fault_while_recording_becomes_an_error_block_and_ctrl_c_propagates(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kind = FAULTS[case]

    def broken() -> ModuleType:
        raise kind("a planted fault")

    monkeypatch.setattr(gate, "_load_gate_timing", broken)
    if kind is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            gate._run_collection(tmp_path, expected_workers=2)
        return
    assert gate._run_collection(tmp_path, expected_workers=2) == {
        "pytest": None,
        "xdist": None,
        "worker_collection_seconds": None,
        "error": f"{kind.__name__}: a planted fault",
    }


def test_a_distribution_missing_from_site_packages_is_recorded_by_name(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        gate, "_installed_versions", lambda distribution: () if distribution == "pytest-xdist" else ("9.9.9",)
    )
    workers = _workers(tmp_path, _worker_text("gw1", _timing_block(200.0, 201.5)))
    assert gate._run_collection(workers, expected_workers=2) == {
        "pytest": "9.9.9",
        "xdist": None,
        "worker_collection_seconds": {"gw0": 1.5, "gw1": 1.5},
        "error": "no pytest-xdist distribution in this interpreter's site-packages",
    }


def test_the_versions_are_those_installed_in_this_interpreters_site_packages(gate: ModuleType) -> None:
    assert gate._RUN_COLLECTION_DISTRIBUTIONS == (("pytest", "pytest"), ("xdist", "pytest-xdist"))
    assert gate._installed_versions("pytest") == (importlib.metadata.version("pytest"),)
    assert gate._installed_versions("pytest-xdist") == (importlib.metadata.version("pytest-xdist"),)
    assert gate._installed_versions("probos-s3b-r3-no-such-distribution") == ()


@pytest.mark.parametrize("case", sorted(VERSION_CASES))
def test_a_version_is_recorded_only_when_the_site_packages_records_agree(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A record is not the import: a site-packages that records pytest under two versions leaves the version out of
    the block and names both, and one that records it twice under one version records it."""
    records, versions, recorded, text = VERSION_CASES[case]
    purelib = _site_packages(tmp_path, records)
    monkeypatch.setattr(gate.sysconfig, "get_paths", lambda *_args, **_kwargs: {"purelib": str(purelib)})
    assert gate._installed_versions("pytest") == versions, "premise: the planted records name these versions"
    workers = _workers(tmp_path, _worker_text("gw1", _timing_block(200.0, 201.5)))
    assert gate._run_collection(workers, expected_workers=2) == {
        "pytest": recorded,
        "xdist": "3.2.1",
        "worker_collection_seconds": {"gw0": 1.5, "gw1": 1.5},
        "error": text,
    }


@pytest.mark.parametrize("case", sorted(FAULTS))
def test_a_fault_while_adding_the_record_leaves_the_plan_as_it_was_and_ctrl_c_propagates(
    case: str, gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    kind = FAULTS[case]
    plan = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"kind": "selected"})

    def add() -> Any:
        return gate._plan_with_run_collection(plan, collection_dir=tmp_path, collection_totals=None, expected_workers=2)

    assert add().record == {"kind": "selected", "run_collection": None}, "premise: unfaulted, the record gains the key"
    assert plan.record == {"kind": "selected"}, "premise: the plan the caller holds is not changed in place"

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise kind("a planted fault")

    monkeypatch.setattr(gate, "replace", broken)
    if kind is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            add()
        return
    assert add() is plan
```

**P-T-2** (`tests/test_ad1391_selected_gate.py`): the import.

SEARCH:
```
import importlib.util
import inspect
```
REPLACE:
```
import importlib.metadata
import importlib.util
import inspect
```

**P-T-3** (`tests/test_ad1391_selected_gate.py`): the shared selected run's record holds the block.

SEARCH:
```
def test_every_full_reader_refuses_the_selected_runs_evidence(
```
REPLACE:
```
def test_a_selected_run_records_each_workers_collection_seconds(selected_run: GateRun, gate: ModuleType) -> None:
    """AD-1391 S3b-R3 (#1968): the record holds each worker's collection seconds and the versions behind them; the
    manifest's block is what _run_collection computes from the run's own worker files, and the receipt carries it."""
    run = selected_run
    assert run.code == 0, run.manifest["error"]
    block = run.manifest["selection"]["run_collection"]
    assert (block["pytest"], block["xdist"]) == (
        importlib.metadata.version("pytest"),
        importlib.metadata.version("pytest-xdist"),
    )
    assert block["error"] is None
    seconds = block["worker_collection_seconds"]
    assert sorted(seconds) == ["gw0", "gw1"]
    assert all(isinstance(value, float) and value >= 0.0 for value in seconds.values()), seconds
    junit = run.planted.repo / run.manifest["junit_path"]
    assert gate._run_collection(junit.with_suffix(".collection-workers"), expected_workers=2) == block
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert receipt["selection"]["run_collection"] == block
    artefact = json.loads((run.planted.repo / run.manifest["collection_path"]).read_text(encoding="utf-8"))
    assert "run_collection" not in artefact["selection"], "the collection artefact keeps its keys"


def test_every_full_reader_refuses_the_selected_runs_evidence(
```

**P-T-4** (`tests/test_ad1391_selected_gate.py`): each fall-back records its full run's workers.

SEARCH:
```
    assert reason in fallback["reasons"] and fallback["details"], fallback
```
REPLACE:
```
    assert reason in fallback["reasons"] and fallback["details"], fallback
    # AD-1391 S3b-R3 (#1968): a fall-back records the collection seconds of its full run's workers. Its schema-1
    # receipt carries no selection (below), so the block is in the manifest only.
    collection = fallback["run_collection"]
    assert collection["error"] is None and sorted(collection["worker_collection_seconds"]) == ["gw0", "gw1"]
    assert all(value >= 0.0 for value in collection["worker_collection_seconds"].values()), collection
```

**P-T-5** (`tests/test_ad1391_selected_gate.py`): a red run's record holds `None`.

SEARCH:
```
    assert run.manifest["selection"]["targets"] == SELECTED
    assert run.manifest["failed_nodeids"] == ["tests/test_alpha.py::test_double"]
```
REPLACE:
```
    assert run.manifest["selection"]["targets"] == SELECTED
    assert run.manifest["failed_nodeids"] == ["tests/test_alpha.py::test_double"]
    assert run.manifest["selection"]["run_collection"] is None, "a red run's worker files were never validated"
```

**P-T-6** (`tests/test_ad1391_selected_gate.py`): a refused run's record holds `None`. The anchor is a line S3b-R2 adds.

SEARCH:
```
    assert "a selected run's collection does not equal its targets" in run.manifest["error"]
```
REPLACE:
```
    assert "a selected run's collection does not equal its targets" in run.manifest["error"]
    assert run.manifest["selection"]["run_collection"] is None, "the proof refused the run"
```

**P-T-7** (`tests/test_ad1391_selected_gate.py`): a fault while adding the record leaves the run its manifest and receipt.

SEARCH:
```
def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
```
REPLACE:
```
def test_a_fault_while_adding_the_record_leaves_the_run_its_manifest_and_receipt(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AD-1391 S3b-R3 (#1968): the record is report-only. A fault in adding it to the plan costs a passing run
    neither its exit code, its manifest nor its selected receipt; the record is left as it was."""
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)
    replace = gate.replace
    faults: list[str] = []

    def broken(plan: Any, **changes: Any) -> Any:
        if isinstance(plan, gate.SelectionPlan) and gate._RUN_COLLECTION_KEY in changes.get("record", {}):
            faults.append("planted")
            raise RuntimeError("a planted fault")
        return replace(plan, **changes)

    monkeypatch.setattr(gate, "replace", broken)
    run = _run(gate, planted, monkeypatch, "s3b-r3-fault")
    assert faults == ["planted"], "premise: the run reached the assembly and the fault fired once"
    assert run.code == 0, run.manifest["error"]
    assert run.manifest["selection"]["targets"] == SELECTED
    assert "run_collection" not in run.manifest["selection"]
    receipt = json.loads(run.selected_receipt.read_text(encoding="utf-8"))
    assert receipt["selection"] == run.manifest["selection"]


def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
```

### Section 4: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`PROGRESS.md:1`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-1391 S3b-R3 (2026-12-08), #1968 -- a `--select` run records each worker's collection seconds and the pytest and xdist versions in its selection record, so a selected run's collection cost is read from its manifest, not from each `gwN.json` by hand.**
- **Change.** After the gate's clock stops, a `--select` run's `selection` or `selection_fallback` record gains `run_collection`: `pytest` and `xdist` (the version the interpreter's site-packages records for each, `null` when it records none or several), `worker_collection_seconds` (for each of `gw0..gwN-1`, `collection_finished` minus `session_start` on that worker's monotonic clock, to the millisecond, from the worker files the proof accepted) and `error`. A worker without that evidence maps to `null` and `error` says why. A fault in building the block becomes an error text and a fault in adding it leaves the record as it was; neither changes the outcome (Ctrl+C excepted). When the proof did not pass, the record holds `null`. `scripts/_gate_timing.py` gains `collection_seconds`, which its gate-balance timeline now uses too.
- **Unchanged.** A run without `--select`, a fall-back's schema-1 receipt, the collection artefact, `duration_budget` and the worker files. The selected receipt carries the block through `selection`.
- **Tests.** `tests/test_ad1391_s3b_r3_collection_records.py` (7 functions, 17 cases); in `tests/test_ad1391_selected_gate.py` two new tests (one reads the shared selected run, one plants a fault in adding the record) and three tests gain assertions (the fall-backs, the red run, the refused run). Live check A3 on #1968. Contract `prompts/ad-1391-s3b-r3-collection-records.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### AD-1391 S3b-R3 -- a selected gate records its run's collection seconds in its selection record (2026-12-08, #1968)

- **Signal.** A2 (2026-12-08) was diagnosed by reading each worker's `gwN.json` by hand: the manifest recorded no per-worker collection time. The week-one review and the live check A3 need it, with the pytest and xdist versions, since the cost depends on pytest's collection.
- **Choice.** The block lives in the `selection` or `selection_fallback` record as `run_collection`, so the selected receipt carries it through `selection` and no reader meets a new top-level key; the name keeps it apart from the receipt's `collection` artefact and the census's `collect_seconds`. The seconds are `collection_finished - session_start` per worker, read through `_gate_timing.load_worker_evidence` and its new `collection_seconds`, which the gate-balance timeline shares. The versions come from the interpreter's `purelib`, where the gate's bootstrap requires pytest to be, and are recorded only when its records agree on one (a `purelib` can hold several records of a name, and nothing says which the child imports). Rejected: a top-level manifest key (a selected receipt would need one too); the collection artefact (written inside the proof); `duration_budget` (every full manifest would change); `plugin_loaded` or `first_test_start` as the start (worker start-up and scheduling wait are not collection).
- **Report-only.** Built after the gate's clock stops, as the duration budget is; anything building it raises but Ctrl+C becomes an error text, a fault in adding it to the plan leaves the plan as it was, and a missing value is `null` with its reason. The week-one thresholds and the S5 status line are unchanged.
- **Reversal.** Revert the commit.
```

## 7. Tests

New file: 7 functions, 17 cases. `tests/test_ad1391_selected_gate.py`: 2 new functions and 3 changed (20 functions, 54 cases after).

| # | Test | Result on the base source |
|---|---|---|
| U1 | `test_collection_seconds_is_the_span_from_session_start_to_collection_finished` | FAILS: no `collection_seconds` |
| U2 | `test_the_record_holds_each_workers_collection_seconds_or_says_why_not` [6 cases] | FAILS: no `_run_collection` |
| U3 | `test_a_fault_while_recording_becomes_an_error_block_and_ctrl_c_propagates` [3 cases] | FAILS: same |
| U4 | `test_a_distribution_missing_from_site_packages_is_recorded_by_name` | FAILS: no `_installed_versions` |
| U5 | `test_the_versions_are_those_installed_in_this_interpreters_site_packages` | FAILS: no `_RUN_COLLECTION_DISTRIBUTIONS` |
| U6 | `test_a_version_is_recorded_only_when_the_site_packages_records_agree` [2 cases: agree, disagree] | FAILS: no `_installed_versions` |
| U7 | `test_a_fault_while_adding_the_record_leaves_the_plan_as_it_was_and_ctrl_c_propagates` [3 cases] | FAILS: no `_plan_with_run_collection` |
| R1 | `test_a_selected_run_records_each_workers_collection_seconds` (reads the shared selected run, `selected_run`) | FAILS: KeyError `run_collection` |
| R2 | `test_each_fall_back_runs_the_full_suite_and_writes_a_counted_schema_1_receipt` [9] (changed) | FAILS: KeyError `run_collection` |
| R3 | `test_a_red_selected_run_writes_no_receipt_and_never_counts` (changed) | FAILS: KeyError `run_collection` |
| R4 | `test_a_selected_run_whose_collection_is_not_its_targets_is_refused` (changed) | FAILS: KeyError `run_collection` |
| R5 | `test_a_fault_while_adding_the_record_leaves_the_run_its_manifest_and_receipt` (one new real run) | FAILS on the base source at its premise assertion (`faults == ["planted"]`: the base has no record assembly, so the planted fault never fires); on the round-1 head `be257239`, whose assembly sat outside the guard, it fails because the planted `RuntimeError` escapes `main` and the run writes no manifest and no receipt |
| E1 | `test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector` (`:502`, the manifest's keys are exactly `GateResult`'s fields) | must pass unchanged (D7) |
| E2 | `test_a_selected_run_writes_a_selected_receipt_and_marks_its_evidence` (`receipt["selection"] == run.manifest["selection"]`) | must pass unchanged |
| E3 | `tests/test_gate_timing.py`: `test_timeline_fields_come_from_the_monotonic_stamps` (`:1083`, 70.0), `test_the_budget_reports_thresholds_busy_and_the_critical_path` (`:1316`, `:1325`), `test_the_helper_has_typed_public_functions_and_never_writes` (`:1676`) | must pass unchanged |
| E4 | the gate-balance tests in `tests/test_ad1270f_impact_selector.py` (`:3192-3540`) | must pass unchanged |

All tests are deterministic, with no clock sleeps and no model calls. R1-R4 read real wrapper runs the file already makes; R5 makes one more (two workers, about 7 s).

## 8. Mutation table

Each mutant is applied alone to the post-build source, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `collection_seconds` spans from `plugin_loaded` instead of `session_start` | U1, U2[valid] (gw0 2.5) |
| M2 | `round(value, 3)` removed in `_run_collection` | U2[valid] (gw1 0.2504...) |
| M3 | `_plan_with_run_collection` drops `None if collection_totals is None else` (builds the block for every `--select` run) | R3, R4 |
| M4 | `_plan_with_run_collection` records `None` always | R1, R2 |
| M5 | `main`'s `if selection_plan is not None:` block is never run (`if False:`) | R1, R2 |
| M6 | `except BaseException` becomes `except Exception` in `_run_collection` | U3[system-exit] |
| M7 | `except KeyboardInterrupt: raise` deleted in `_run_collection` | U3[keyboard-interrupt] |
| M8 | the `problems.insert(0, "no collection seconds for ...")` line deleted | U2[no-timing], U2[null-stamp] |
| M9 | `load.warnings` left out of `problems` | U2[rejected-timing] |
| M10 | `load.errors` left out of `problems` | U2[missing-file], U2[not-json] |
| M11 | `_RUN_COLLECTION_DISTRIBUTIONS` names `"xdist"` instead of `"pytest-xdist"` | U5, U2[valid], R1 |
| M12 | `_installed_versions` returns `(importlib.metadata.version(distribution),)` | U5 (the missing name raises) |
| M13 | the problem for a distribution missing from site-packages is not added (`if not installed[key]` becomes `if False`) | U4 |
| M14 | `collection_seconds` returns `None` always | U1, U2[valid], R1, E3 `:1083` |
| M15 | the first of several versions is recorded (`found[0] if found else None`) | U6[disagree] |
| M16 | the several-versions problem is not added (`elif len(installed[key]) > 1` becomes `elif False`) | U6[disagree] |
| M17 | `_plan_with_run_collection` catches `Exception` only | U7[system-exit] |
| M18 | `_plan_with_run_collection` catches `KeyboardInterrupt` with the rest | U7[keyboard-interrupt] |
| M19 | `_plan_with_run_collection` catches nothing | U7[runtime-error], U7[system-exit], R5 |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1391_s3b_r3_collection_records.py tests/test_ad1391_selected_gate.py tests/test_ad1391_s3b_r2_collection.py tests/test_gate_timing.py tests/test_ad1270f_impact_selector.py tests/test_ad1391_gate_balance_serial.py tests/test_run_test_gate.py tests/test_ad1391_serial_pass.py tests/test_bf1006_gate_worker_exit_log.py tests/test_ad1270f_duration_scheduler.py tests/test_bf1030_flake_record.py tests/test_bf1030_process_timing_marker.py tests/test_ci_shards.py tests/test_ad1391_s5_standing_orders.py tests/test_ad1391_nightly_gate.py tests/test_ad1256_store_registry.py tests/test_ad1270b_architecture_fitness.py -q -n 0`

**How the set was built:**
- S3b-R2's set (section 9 of `prompts/ad-1391-s3b-r2-selected-collection.md`), with the whole of `tests/test_ad1270f_impact_selector.py` in place of its one node.
- Grep over `tests/` for `_gate_timing|gate_balance|compute_busy`: `test_ad1270f_impact_selector.py`, `test_ad1391_gate_balance_serial.py`, `test_run_test_gate.py`, `test_gate_timing.py`.
- Grep for exact key sets of manifests and receipts (Absence A2): adds `test_ad1391_nightly_gate.py` (`:184`, the `GateResult` fields).
- The new file and S3b-R2's file.

`test_ad1391_selected_gate.py` and `test_run_test_gate.py` are heavy: they make real wrapper runs.

**Expected counts:** unchanged, because no `src/` file changes. This slice adds module functions only: no store module, no class method.
- **Registry:** `declarations=29, store modules=75, undeclared=46, baselined=46`.
- **Architecture:** `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks; it is not a block.

**Review and gate:** the slice edits the gate's own code, which is a shared contract. Every review round reviews the whole candidate. The slice's broad gate is a full gate with a receipt (S5 is not in effect): `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s3b-r3 --receipt logs/gates/ad-1391-s3b-r3.receipt.json`. That run has no `--select`, so its manifest gains no key.

## 10. Live check (A3, the orchestrator's, after the merge)

A selected run at a main tip, once a vouch younger than 28 hours allows it, as A2 ran, recorded on #1968.

Read from the manifest:
- `selection.run_collection.pytest` and `.xdist` (expected `9.0.3` and `3.8.0` while the venv holds them).
- `selection.run_collection.worker_collection_seconds` (12 entries, `gw0`..`gw11`).
- `selection.run_collection.error`.
- `phases[]`'s `elapsed_seconds` where `name` is `pytest-full`.
- `selection.targets` (count), `selection.selected_node_count`, `collection_totals.nodes`, `collect_seconds`, `select_seconds`, `elapsed_seconds`.

From the selected receipt: `selection.run_collection`, which must equal the manifest's.

**This slice's record is correct when:**
1. `error` is `null` and all 12 values are numbers.
2. One worker's value equals, to the millisecond, `timing.events.collection_finished.monotonic - timing.events.session_start.monotonic` in its `gwN.json`.

**S3b-R2 counts as repaired (its section 10) when:**
1. Every value in `worker_collection_seconds` is at most 358.0.
2. The `pytest-full` phase is shorter than the last full gate's `pytest-full` phase.

A value over 358.0 is a hard stop to the Architect, with the manifest and the `gwN.json` files.

## 11. Review properties

- `run_collection` is written only into a `--select` run's record. A run without `--select` writes no new key and runs no new code.
- The record holds the block only when `collection_totals` is set, which happens only after the proof passed; otherwise it holds `None`.
- `_run_collection` reads only `gw0..gw(N-1)` through `load_worker_evidence`. It raises nothing but `KeyboardInterrupt`, and its block always has the keys `pytest`, `xdist`, `worker_collection_seconds` and `error`.
- A value is `collection_finished - session_start` from a validated block, rounded to 3 decimals, or `None`. `error` is `None` only when every value and both versions are present. A version is the one version `purelib` records for the name; none or several give `None` and an error that names them.
- `_plan_with_run_collection` raises nothing but `KeyboardInterrupt`; on any other fault it returns the plan unchanged, so `main` still writes the manifest and the receipt.
- `_busy_of`'s `collection_seconds` value is unchanged.
- The collection artefact, the worker files, `duration_budget` and schema-1 receipts are unchanged.
- Only the files in sections 1-4 change.

## 12. What This Does NOT Change

- The week-one thresholds, the map-stale rule, the S5 status line and `.github/agents/orchestrator.agent.md` (the Captain's).
- `scripts/_gate_pytest_plugin.py` and the `gwN.json` shape.
- The proof, the census, the selector, the 60% rule and the targets file.
- `duration_budget`, the collection artefact, schema-1 receipts and the selected receipt's own keys.
- Full runs and the serial pass.
- `pyproject.toml`.

## 13. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2).
- The AD/BF ledger pair is regenerated after them.
- A tick for S3b-R3 on #1968, by the orchestrator.

## 14. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check passes. U1-U7 and R1-R5 fail on the base source as section 7 says (R5 also fails on the round-1 head, by the escaping `RuntimeError`, as that row says).
3. M1-M19 are each killed by the tests named in section 8.
4. Registry and architecture counts equal those in section 9.
5. One full broad gate with a receipt (the orchestrator's).
6. A3 (section 10) is recorded on #1968.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-08, `fb04a631`)

- `scripts/run_test_gate.py`:
  - :10 `import importlib.util`; :19 `import sysconfig`; :26 `from dataclasses import asdict, dataclass, replace`
  - :111 `_DURATION_BUDGET_ERROR_LIMIT = 500`
  - :139-140 `_SELECTION_KEY`, `_FALLBACK_KEY`; :143-144 `_SELECTED_RECEIPT_KIND`, `_DEFAULT_BASE_REF`
  - :221-237 `SelectionPlan`, `manifest_keys`
  - :1278-1303 `_pytest_bootstrap` (trusted roots :1289-1291; the `purelib` check :1294-1299; `-I` :1303)
  - :1774 the artefact's `selection` key, written inside the proof
  - :1914-1931 `_write_manifest`
  - :2256-2274 `_load_gate_timing`; :2277-2296 `_safe_exception_text`; :2299-2333 `_compute_duration_budget`
  - :2392-2458 `_write_success_receipt` (`collection` :2445; `selection` :2452-2458)
  - :2570-2577 the record's first keys (`collect_seconds` :2575, set at :2619)
  - :2700-2709 `_collection_selection`
  - :2852 `collection_dir`; :3109-3133 the proof call (`collection_totals` set only when it returns)
  - :3209 `elapsed_seconds`; :3212-3218 the duration budget; :3219 `flake_listed`
  - :3267-3270 `manifest_extra`; :3273-3295 `selected_record` and the receipt call
- `scripts/_gate_timing.py`:
  - :47-54 `EVENT_NAMES`; :156-175 `WorkerTiming`, `WorkerEvidence`
  - :225-243 `_read_timing` (version check :229-230)
  - :322-392 `load_worker_evidence` (missing :363, unreadable :366, invalid :370, rejected timing as a warning :374-380)
  - :464-475 `_span`, `_wall`; :504-547 `_busy_of` (:526 `collection_seconds`)
- `scripts/_gate_pytest_plugin.py`: :35-42 the six events; :174-179 `session_start` and `collection_finished` stamps; :423-425 the `timing` block.
- Readers: `scripts/gate_flake_record.py:274`; `scripts/select_tests.py:1816`; `scripts/gen_file_durations.py:115`; `.github/agents/orchestrator.agent.md:170-174`.
- `tests/test_ad1391_selected_gate.py`:
  - :15-16 imports
  - :275-285 `selected_run`; :309-320 the selected receipt test
  - :416-443 fall-backs (:433 anchor, :435 no `selection` in the schema-1 receipt)
  - :446-460 red run (:457-458 anchor); :463-484 refused run (:482 anchor, an S3b-R2 line)
  - :487-507 no `--select` (:502 exact keys)
- `tests/test_gate_timing.py`: :366 worker file keys; :1064-1090 timeline (:1083 70.0); :1313-1325 budget pins; :1676-1694 typed public functions (superset).
- `tests/test_ad1391_s5_standing_orders.py:75` counts `the AD-1391 nightly passes it` in `run_test_gate.py` (this slice does not add it).
- `tests/test_ad1270f_impact_selector.py:3734-3820` source scan: forbids `select_tests` strings outside `_load_selector`/`_parse_args` (this slice adds none).
- Interpreter: `d:/ProbOS/.venv/pyvenv.cfg` (3.12.13, `include-system-site-packages = false`); `Lib/site-packages/pytest-9.0.3.dist-info`, `Lib/site-packages/pytest_xdist-3.8.0.dist-info`.
- `importlib/metadata/__init__.py` (3.12): :402-417 `discover(**kwargs)` builds a `Context`; :638-646 `Context.path` defaults to `sys.path`; :758-762 name normalisation (`pytest-xdist` matches `pytest_xdist`).
- `xdist/newhooks.py:89` `pytest_xdist_node_collection_finished` (section 18).
- `PROGRESS.md:1` title (once); `DECISIONS.md:11` Era V heading (`Civilization (Phases 31-36)` once).
- Re-verified 2026-12-09 for the round-1 repair, at main `8b706d76`:
  - `SelectionPlan` (`run_test_gate.py:221-237`) is `@dataclass(frozen=True)` with no `__post_init__`, so `replace(...)` on it raises only for a fault injected or an out-of-memory one; `_compute_duration_budget` (`:2299-2333`) is the guarded pattern.
  - `importlib.metadata.distributions(name=..., path=[dir])` returns every record in `dir`: a directory holding `pytest-9.0.3.dist-info`, `pytest-0.1.0.dist-info` and `pytest-7.7.7-py3.12.egg-info` (read through `PKG-INFO`) yields three versions, and the built candidate's reader returned `0.1.0` for it (probe, 2026-12-09). The live venv records each of pytest and pytest-xdist once.
  - A faulted run (`replace` raising for the record) passed its tests but left the log, the JUnit file and the collection artefact, and no manifest and no receipt (the round-1 probe and the orchestrator's own).

## 16. Absence Verified (2026-12-08)

- **A1.**
  - CLAIM: the new names are unused, and nothing records per-worker collection seconds in a manifest today.
  - RUN: Grep `run_collection|_installed_version|def collection_seconds|_RUN_COLLECTION` over `*.{py,ps1,md,json,yml}`.
  - FOUND: no file.
  - HOLDS: yes.
- **A2.**
  - CLAIM: no test pins the key set of a selection record.
  - RUN: Grep `set\((receipt|selection|fallback|run\.manifest|payload|manifest)\b|sorted\((receipt|selection|fallback)\)` in `tests/test_{ad1391_*,run_test_gate,gate,bf1030,bf1006,ad1270f}*.py`.
  - FOUND: full-run manifest `test_ad1391_selected_gate.py:502`; schema-1 receipts `test_ad1391_serial_pass.py:214`, `:314`, `test_run_test_gate.py:3229`, `:3379`, `:3736`; worker file `test_gate_timing.py:366`, `:370`; `test_ad1270f_gen_file_durations.py:166`; the nightly fake `test_ad1391_nightly_gate.py:184`.
  - HOLDS: yes.
- **A3.**
  - CLAIM: every script reader of `selection` keys on whether it is present.
  - RUN: Grep `"selection"|'selection'|selection_fallback|_SELECTION_KEY|_FALLBACK_KEY` over `*.{py,ps1,yml,md}`.
  - FOUND: `gate_flake_record.py:274`, `select_tests.py:1816`, `gen_file_durations.py:115` (presence); `bf_corpus.py:997` (its own record); `run_test_gate.py` (the writer).
  - HOLDS: yes.
- **A4.**
  - CLAIM: no document outside the Captain's week-one procedure names the record's duration keys.
  - RUN: Grep `collect_seconds|selected_node_count` over `docs/**/*.md`, `.github/**/*.md`, `scripts/*.ps1`.
  - FOUND: `.github/agents/orchestrator.agent.md` only.
  - HOLDS: yes.
- **A5.**
  - CLAIM: `docs/research/reference-projects.md` has no pytest, xdist or testmon row.
  - RUN: Grep `pytest|xdist` (S3b-R2's A7, re-read 2026-12-08).
  - FOUND: only header lines.
  - HOLDS: yes.

## 17. Check again at build time

- `git diff fb04a631 -- scripts/run_test_gate.py scripts/_gate_timing.py tests/test_ad1391_selected_gate.py` is empty; otherwise re-anchor. If S3b-R2 changes in review, P-T-6 (an S3b-R2 line) is the anchor to check first.
- `# ProbOS Progress` and `Civilization (Phases 31-36)` each still occur once.
- The venv still holds pytest and pytest-xdist under `Lib/site-packages`.

## 18. Prior Art and Blind Spots

- **Internal.**
  - `scripts/_gate_timing.py` owns per-worker timing. This slice reuses its loader and validation and moves the span into one public function.
  - `_compute_duration_budget` (`run_test_gate.py:2299-2333`) is the pattern for report-only work after the clock.
  - S3b-R2's section 19 sketch; this slice follows it with the key renamed (D1) and the versions scoped to `purelib` (D4).
- **External.**
  - Considered, rejected: xdist's controller hook `pytest_xdist_node_collection_finished` (`xdist/newhooks.py:89`) gives the time the controller learns of a worker's collection, on the controller's clock, but not when that worker started. The worker's own stamps measure the span on one clock.
  - No web search: this is ProbOS gate plumbing. `docs/research/reference-projects.md` has no pytest or xdist row (A5), as of 2026-12-08.
- **Blind spots.**
  1. The wrapper's `sys.path` may hold a pytest the isolated child never sees. D4 reads `purelib` only. Even there a record is not the import: D4 records a version only when `purelib` records exactly one, and reports the rest.
  2. A rejected timing block (its durations outrun its span) also hides the collection span. D3 treats it as no evidence and the record says why.
  3. A run whose proof failed has unvalidated worker files. The record holds `None` rather than numbers from them.
  4. The week-one review reads named keys only, so the new key changes none of its figures.
  5. Considered, deferred: a console line for the block. The manifest is the record, and the console stays as it is.
  6. Considered, rejected: asking the child for `pytest.__version__`. It is exact, but it needs a child process or a change to the worker file (section 2).

## 19. Later slices

None in this line. S5's status line and the week-one review may read `selection.run_collection`; their rules are the Captain's.
