# AD-1391 S3a2 (#1968): `--gate-balance` reads the serial pass's evidence

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-01 about 06:15Z, the B2 batching decision (read-only consult b2plan)

**File in the repository:** `prompts/ad-1391-s3a2-gate-balance-serial-evidence.md`. The second and last slice of batch **B2a** of AD-1391 part 1 (S4b1, **S3a2**; batch B2b, S4b2 and S4c, follows after B2a merges; the slicing is decided in `prompts/ad-1391-s4b-nightly-run-stage.md`, section 2). B2a's broad gate is S4b1's section 8; the real-artefact check is section 8 here.
**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`. **Number:** none allocated.
**What it builds:** the one reader S3a1 left reporting an evidence error for a gate run with `--serial-process-timing` (`prompts/ad-1391-s3a-serial-process-timing-pass.md`, section 2, *Readers*, the `select_tests.py:2128-2270` row, and *Size and slicing*: "S3a2 moves to S4b's batch").
**Base:** `526fbb3d8689e5779af9fd2b37533e71bf8ac5c4` (tree `d06eaf1acec424eebd60c6f4c697c938b2037b75`), the head of batch B1. S4b1 is built before this slice and touches none of its files except the trackers, whose anchors are independent of each other (section 9). Blobs at the base:
- `scripts/select_tests.py` `d37acb9a166b012140938cfe7f1632cf63f8e752` (P-1 to P-8)
- `tests/test_ad1270f_impact_selector.py` `d65c32d6f87c9fee85bc5d18361c114f84d3d32a` (P-9)
- `scripts/_gate_timing.py` and `scripts/run_test_gate.py`: read, not edited.
- `PROGRESS.md`, `DECISIONS.md`: after S4b1 (P-11, P-12).

**Estimated tests:** one new file, `tests/test_ad1391_gate_balance_serial.py`: 5 functions, **9 collected**. One existing assertion changes (P-9).
**Line endings:** `scripts/select_tests.py` and `tests/test_ad1270f_impact_selector.py` are `i/lf w/crlf`; the blocks are LF, so match after normalising. Create the new test file with LF. ASCII only.

---

## 1. Problem

A gate run with `--serial-process-timing` counts its serial pass's one worker in the collection artefact as `serial:gw0` (`run_test_gate.py:124`, `:1610`) and keeps that worker's file in `<stem>-serial.collection-workers/gw0.json` (`:2031`). `--gate-balance` (`select_tests.py:2128-2270`) reads only the parallel directory (`_gate_timing.default_workers_dir`, `_gate_timing.py:314-319`), so `evidence_problems` (`_gate_timing.py:395-445`) finds a recorded worker with no file and collected nodes no worker executed, and the report holds errors and no busy time (`select_tests.py:2264-2269`). The wrapper's own proof accepts the same run. Since the nightly (S4b2) passes the flag every night, every nightly run would read as broken evidence to this diagnostic, and so would `tests/test_ad1270f_impact_selector.py::test_gate_balance_against_the_live_shipped_gate` (`:1779-1790`), which reads the newest collection artefact under the checkout's `logs/gates` and asserts `errors == []`.

## 2. Solution

When the artefact counts `serial:gw0`, `--gate-balance` reads `<stem>-serial.collection-workers/gw0.json`, gives that worker the key `serial:gw0`, and checks it with the parallel workers through the same `evidence_problems`, so the run is one whole gate again. The busy time, the critical path and the worker spread are drawn from the parallel workers only (the serial pass ran after them, on an otherwise idle host). A new report key, `serial_pass`, names the serial worker, its node count and its JUnit seconds; the CLI prints one more line when it is set. An unflagged run (no `serial:gw0` count) reads exactly as before, even if a stray `-serial` directory sits beside it; its report has `serial_pass: None`.

A counted serial worker without a readable file is an **error** (the artefact claims it), not the warning a gate that predates per-worker evidence gets. So is any worker file in the serial directory other than `gw0.json`, refused with the wrapper's own text (`run_test_gate.py:1386-1392`). The counted serial worker is checked even when the parallel evidence is missing: the wrapper that counts it always writes that evidence, so its absence is a damaged artefact, which the check reports as missing parallel workers.

**Its own prompt, not a section of S4b's.** It edits a different file (the selector) with a different consumer (a CLI diagnostic and its tests), and S1c and S3b edit `select_tests.py` later (B3, B4): a separate commit keeps a conflict or a revert local. It is small enough that a separate review round costs little.

**Heavier designs rejected:**
- *Teaching `_gate_timing.load_worker_evidence` or `evidence_problems` the serial directory.* `_gate_timing.py` is shared with the wrapper's duration budget, which reads the parallel workers on purpose (S3a section 2, *Readers*); a change there moves the wrapper too.
- *Counting the serial worker in the busy analysis.* Its busy time would compete with the parallel workers for the critical path, though it ran after all of them.
- *Removing `serial:gw0` from the counts before the check.* The serial nodes would then be executed by no worker, and the union check (the reason the report exists) would fail or have to be weakened.

## 3. Operation order and commit

| Step | Who | What |
|---|---|---|
| 1 | Builder | After S4b1's commit, apply P-1 to P-10. Each SEARCH occurs once (section 13). |
| 2 | Builder | Run the focused command (section 6). |
| 3 | Builder | Run the mutation campaign (section 7). |
| 4 | Builder | Apply P-11 and P-12, regenerate the ledger pair (S4b1's section 9 steps), commit with explicit paths: `AD-1391 S3a2: --gate-balance reads the serial pass's evidence (Refs #1968)`. `git diff --cached --stat` first. |
| 5 | Orchestrator | Focused check on the frozen candidate, then the Diff Reviewer (section 10). Then B2a's gate (S4b1's section 8) and the real-artefact check (section 8 here). |

## 4. Builder: may and may not

**May:** wrap lines; adjust comments and docstrings keeping their facts; order the new tests.
**May not:** edit `scripts/_gate_timing.py`, `scripts/run_test_gate.py` or any test other than P-9's line; change an existing report key's value for a run without `serial:gw0`; change the CLI's existing two lines; stage with `git add -A`. A SEARCH that does not match once is a hard stop.

## 5. Implementation

### Section 1: the key and the directory (`scripts/select_tests.py`)

**P-1**

SEARCH:
```
#: The shared helper owns node-ID reconstruction, so the gate wrapper's duration
#: budget and this report rebuild node IDs from JUnit identically.
junit_node_id = _gate_timing.junit_node_id
```
REPLACE:
```
#: The shared helper owns node-ID reconstruction, so the gate wrapper's duration
#: budget and this report rebuild node IDs from JUnit identically.
junit_node_id = _gate_timing.junit_node_id

#: AD-1391 S3a2 (#1968): the collection artifact's count key for the serial
#: process_timing pass's one worker (``run_test_gate._SERIAL_WORKER_KEY``; a test
#: pins the two together). Its worker file is the serial pass's own
#: ``<stem>-serial.collection-workers/gw0.json``.
GATE_SERIAL_WORKER_KEY = "serial:gw0"


def _serial_workers_dir(collection_path: Path) -> Path:
    """AD-1391 S3a2 (#1968): where the wrapper keeps the serial pass's worker file.

    The wrapper names it from the run's stem, beside ``<stem>.collection-workers``,
    so it is found from the collection artifact whatever ``workers_dir`` is passed.
    """
    parallel = _gate_timing.default_workers_dir(collection_path)
    stem = parallel.name[: -len(".collection-workers")]
    return parallel.with_name(f"{stem}-serial.collection-workers")
```

### Section 2: the report (`scripts/select_tests.py`)

**P-2** (the docstring of `gate_balance`)

SEARCH:
```
    evidence that does not match the collection artifact (other workers, a
    non-zero exit status, a node executed twice or not at all, a different count),
    is an error and also leaves ``busy`` empty.
    """
```
REPLACE:
```
    evidence that does not match the collection artifact (other workers, a
    non-zero exit status, a node executed twice or not at all, a different count),
    is an error and also leaves ``busy`` empty.

    AD-1391 S3a2 (#1968): a gate run with ``--serial-process-timing`` counts its
    serial pass's one worker as ``GATE_SERIAL_WORKER_KEY``. That worker's file is
    read from ``<stem>-serial.collection-workers`` and checked with the parallel
    workers, so the run is one whole gate; ``busy`` and the worker spread describe
    the parallel workers, and ``serial_pass`` reports the serial one (None when the
    artifact counts no serial worker).
    """
```

**P-3** (the report's initial keys)

SEARCH:
```
        "workers_dir": workers_path.as_posix(),
        "warnings": [],
        "busy": None,
    }
```
REPLACE:
```
        "workers_dir": workers_path.as_posix(),
        "warnings": [],
        "busy": None,
        "serial_pass": None,
    }
```

**P-4** (the parallel counts)

SEARCH:
```
    worker_counts = payload.get("worker_execution_counts")
    counts = (
        {str(key): int(value) for key, value in worker_counts.items()}
        if isinstance(worker_counts, dict)
        else {}
    )
```
REPLACE:
```
    worker_counts = payload.get("worker_execution_counts")
    counts = (
        {str(key): int(value) for key, value in worker_counts.items()}
        if isinstance(worker_counts, dict)
        else {}
    )
    # AD-1391 S3a2 (#1968): the balance describes the parallel workers. A serial pass's
    # one worker ran after them, so it counts in the total but not in the spread.
    parallel_counts = {
        key: value for key, value in counts.items() if key != GATE_SERIAL_WORKER_KEY
    }
```

**P-5** (the spread from the parallel counts)

SEARCH:
```
            "worker_count": len(counts),
            "worker_min": min(counts.values()) if counts else None,
            "worker_max": max(counts.values()) if counts else None,
            "worker_spread_ratio": (
                round(max(counts.values()) / min(counts.values()), 2)
                if counts and min(counts.values()) > 0
                else None
            ),
```
REPLACE:
```
            "worker_count": len(parallel_counts),
            "worker_min": min(parallel_counts.values()) if parallel_counts else None,
            "worker_max": max(parallel_counts.values()) if parallel_counts else None,
            "worker_spread_ratio": (
                round(max(parallel_counts.values()) / min(parallel_counts.values()), 2)
                if parallel_counts and min(parallel_counts.values()) > 0
                else None
            ),
```

`worker_execution_counts`, `worker_total` and `worker_total_matches_collection` keep reading `counts` (every worker), so the total still equals the collection.

**P-6** (the call)

SEARCH:
```
    _attach_busy(report, counts, collected_strings, junit, workers_path)
```
REPLACE:
```
    _attach_busy(
        report,
        counts,
        collected_strings,
        junit,
        workers_path,
        _serial_workers_dir(collection_path),
    )
```

**P-7** (`_attach_busy` whole, and the new `_serial_worker`)

SEARCH:
```
def _attach_busy(
    report: dict[str, Any],
    counts: dict[str, int],
    collected: list[str],
    junit: _gate_timing.JUnitTimes,
    workers_path: Path,
) -> None:
    """Fill ``busy`` from per-worker evidence that stands for the whole gate.

    No per-worker directory is a warning, because gates that predate it exist.
    Evidence that is there but unreadable, invalid, incomplete or at odds with the
    collection artifact is an error and leaves ``busy`` empty: a critical path
    drawn from some of the workers would name the wrong one.
    """
    load = _gate_timing.load_worker_evidence(workers_path)
    report["warnings"].extend(load.warnings)
    report["errors"].extend(load.errors)
    if load.errors or not load.workers:
        return
    problems = _gate_timing.evidence_problems(load.workers, counts, collected)
    if problems:
        report["errors"].extend(problems)
        return
    report["busy"] = _gate_timing.compute_busy(load.workers, junit)
```
REPLACE:
```
def _attach_busy(
    report: dict[str, Any],
    counts: dict[str, int],
    collected: list[str],
    junit: _gate_timing.JUnitTimes,
    workers_path: Path,
    serial_dir: Path,
) -> None:
    """Fill ``busy`` from per-worker evidence that stands for the whole gate.

    No per-worker directory is a warning, because gates that predate it exist.
    Evidence that is there but unreadable, invalid, incomplete or at odds with the
    collection artifact is an error and leaves ``busy`` empty: a critical path
    drawn from some of the workers would name the wrong one. AD-1391 S3a2: when the
    artifact counts ``GATE_SERIAL_WORKER_KEY``, that worker's file joins the check,
    and ``busy`` is still drawn from the parallel workers only. A counted serial
    worker is checked even without parallel evidence: only a wrapper that also writes
    that evidence counts it, so its absence is a damaged artifact, and the check then
    reports the missing parallel workers as an error.
    """
    load = _gate_timing.load_worker_evidence(workers_path)
    report["warnings"].extend(load.warnings)
    report["errors"].extend(load.errors)
    if load.errors or not (load.workers or GATE_SERIAL_WORKER_KEY in counts):
        return
    workers = list(load.workers)
    serial: _gate_timing.WorkerEvidence | None = None
    if GATE_SERIAL_WORKER_KEY in counts:
        serial = _serial_worker(report, serial_dir)
        if serial is None:
            return
        workers.append(serial)
    problems = _gate_timing.evidence_problems(workers, counts, collected)
    if problems:
        report["errors"].extend(problems)
        return
    report["busy"] = _gate_timing.compute_busy(load.workers, junit)
    if serial is not None:
        report["serial_pass"] = {
            "worker": GATE_SERIAL_WORKER_KEY,
            "workers_dir": serial_dir.as_posix(),
            "executed_count": len(serial.executed_nodeids),
            "junit_seconds": round(
                sum(junit.node_seconds.get(node, 0.0) for node in serial.executed_nodeids), 3
            ),
        }


def _serial_worker(
    report: dict[str, Any], serial_dir: Path
) -> _gate_timing.WorkerEvidence | None:
    """AD-1391 S3a2 (#1968): the serial pass's worker under its count key; None after an error.

    The artifact counts this worker, so a missing directory is an error here, not the
    warning a gate that predates per-worker evidence gets. Any worker file other than
    ``gw0.json`` is an error too, refused as the wrapper's own proof refuses it
    (``run_test_gate._validate_serial_pass``).
    """
    if not serial_dir.is_dir():
        report["errors"].append(
            f"the collection artifact counts {GATE_SERIAL_WORKER_KEY} but there is no "
            f"serial pass evidence at {serial_dir.as_posix()}"
        )
        return None
    others = sorted(
        path.name for path in serial_dir.glob("gw*.json") if path.name != "gw0.json"
    )
    if others:
        report["errors"].append(f"serial pass evidence has unexpected workers: {others}")
        return None
    load = _gate_timing.load_worker_evidence(serial_dir, ["gw0"])
    report["warnings"].extend(f"serial pass: {warning}" for warning in load.warnings)
    report["errors"].extend(f"serial pass: {error}" for error in load.errors)
    if load.errors:
        return None
    (worker,) = load.workers
    return _gate_timing.WorkerEvidence(
        worker=GATE_SERIAL_WORKER_KEY,
        index=worker.index,
        exitstatus=worker.exitstatus,
        executed_nodeids=worker.executed_nodeids,
        timing=worker.timing,
    )
```

`load_worker_evidence(dir, ["gw0"])` returns exactly one worker or one error for that id (`_gate_timing.py:350-392`), so the unpacking holds whenever no error was reported.

### Section 3: the CLI line (`scripts/select_tests.py`)

**P-8**

SEARCH:
```
        print(_critical_path_line(report["busy"]))
        return 0
```
REPLACE:
```
        print(_critical_path_line(report["busy"]))
        serial = report["serial_pass"]
        if serial is not None:
            print(
                f"serial pass: {serial['executed_count']} node(s) on {serial['worker']}, "
                f"{serial['junit_seconds']:.1f}s JUnit time, run after the parallel workers "
                "(not in the critical path)"
            )
        return 0
```

### Section 4: the key pin (`tests/test_ad1270f_impact_selector.py`)

**P-9** (the one test that pins the report's key set, `test_gate_balance_keeps_every_existing_key_and_value`)

SEARCH:
```
    assert set(report) - PRE_P05_REPORT_KEYS == {"workers_dir", "warnings", "busy"}
```
REPLACE:
```
    # AD-1391 S3a2 (#1968) adds "serial_pass" (None unless the gate ran a serial pass).
    assert set(report) - PRE_P05_REPORT_KEYS == {"workers_dir", "warnings", "busy", "serial_pass"}
```

Every other gate-balance test in that file plants a run without `serial:gw0` (`_write_balance_run`, `:1866-1930`, counts only `gw0` and `gw1`), so its values are unchanged; the CLI test (`:2243-2259`) still sees two lines.

### Section 5: the new tests (`tests/test_ad1391_gate_balance_serial.py`, new, LF)

**P-10** CREATE:
```python
"""AD-1391 S3a2 (#1968): --gate-balance reads a gate run with --serial-process-timing as one gate.

The serial pass's one worker is counted in the collection artifact as ``serial:gw0`` and keeps its
worker file in ``<stem>-serial.collection-workers``. The report checks it with the parallel workers,
draws the busy time and the spread from the parallel workers only, and reports the serial pass on
its own. A run without the flag reads as before. Every path is under tmp_path.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SELECTOR = REPO_ROOT / "scripts" / "select_tests.py"
GATE_SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
STEM = "20261201T010000.000000Z-nightly-20261201-010000-0123456789ab-p1-deadbeef"
#: node -> (JUnit seconds, the worker that ran it); "serial" is the serial pass's worker.
NODES: dict[str, tuple[float, str]] = {
    "tests/test_a.py::test_0": (10.0, "gw0"),
    "tests/test_a.py::test_1": (10.0, "gw0"),
    "tests/test_b.py::test_0": (5.0, "gw1"),
    "tests/test_c.py::test_0": (8.0, "serial"),
}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def selector() -> Iterator[ModuleType]:
    name = "ad1391_s3a2_select_tests"
    module = _load(name, SELECTOR)
    yield module
    sys.modules.pop(name, None)


def _worker(directory: Path, worker_id: str, executed: list[str]) -> None:
    """A worker file as the gate plugin writes the fields --gate-balance reads."""
    directory.mkdir(exist_ok=True)
    payload = {
        "schema_version": 1,
        "worker_id": worker_id,
        "exitstatus": 0,
        "executed_nodeids": sorted(executed),
    }
    (directory / f"{worker_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def _case(node: str) -> str:
    file, name = node.split("::")
    classname = file.removesuffix(".py").replace("/", ".")
    return f'<testcase classname="{classname}" name="{name}" file="{file}" time="{NODES[node][0]}"/>'


def _planted(tmp_path: Path, *, serial: bool = True) -> tuple[Path, Path]:
    """A gate run's artifact, JUnit report and worker files, named as the wrapper names them."""
    ran = {node: owner for node, (_, owner) in NODES.items() if serial or owner != "serial"}
    counts: dict[str, int] = {}
    for owner in ran.values():
        key = "serial:gw0" if owner == "serial" else owner
        counts[key] = counts.get(key, 0) + 1
    collection = tmp_path / f"{STEM}.collection.json"
    collection.write_text(
        json.dumps({"collected_nodeids": sorted(ran), "worker_execution_counts": counts}),
        encoding="utf-8",
    )
    junit = tmp_path / f"{STEM}.xml"
    junit.write_text(
        '<?xml version="1.0"?><testsuites><testsuite name="pytest" '
        f'tests="{len(ran)}">{"".join(_case(node) for node in sorted(ran))}</testsuite></testsuites>',
        encoding="utf-8",
    )
    parallel = tmp_path / f"{STEM}.collection-workers"
    for worker_id in ("gw0", "gw1"):
        _worker(parallel, worker_id, [node for node, owner in ran.items() if owner == worker_id])
    if serial:
        _worker(
            tmp_path / f"{STEM}-serial.collection-workers",
            "gw0",
            [node for node, owner in ran.items() if owner == "serial"],
        )
    return collection, junit


def test_a_flagged_run_reads_as_one_gate(selector: ModuleType, tmp_path: Path) -> None:
    collection, junit = _planted(tmp_path)

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["warnings"] == []
    assert report["union_equal"] is True
    assert report["worker_execution_counts"] == {"gw0": 2, "gw1": 1, "serial:gw0": 1}
    assert (report["worker_total"], report["worker_total_matches_collection"]) == (4, True)
    assert (report["worker_count"], report["worker_min"], report["worker_max"]) == (2, 1, 2)
    busy = report["busy"]
    assert [worker["worker"] for worker in busy["workers"]] == ["gw0", "gw1"]
    assert busy["critical_path"]["worker"] == "gw0"
    assert busy["unattributed_junit_seconds"] == 8.0, "the serial node's time is the serial pass's"
    assert report["serial_pass"] == {
        "worker": "serial:gw0",
        "workers_dir": (tmp_path / f"{STEM}-serial.collection-workers").as_posix(),
        "executed_count": 1,
        "junit_seconds": 8.0,
    }


def test_a_run_without_the_flag_reads_as_before(selector: ModuleType, tmp_path: Path) -> None:
    collection, junit = _planted(tmp_path, serial=False)
    # A stray serial directory beside an unflagged run is not read: nothing counts it.
    _worker(tmp_path / f"{STEM}-serial.collection-workers", "gw0", ["tests/test_x.py::test_stray"])

    report = selector.gate_balance(collection, junit)

    assert report["errors"] == [] and report["serial_pass"] is None
    assert report["worker_execution_counts"] == {"gw0": 2, "gw1": 1}
    assert report["worker_count"] == 2 and report["busy"]["unattributed_junit_seconds"] == 0.0


SERIAL_FAULTS = {
    "missing-directory": "there is no serial pass evidence at",
    "no-evidence-at-all": "there is no serial pass evidence at",
    "unreadable-file": "serial pass: unreadable worker evidence gw0.json",
    "unexpected-worker": "serial pass evidence has unexpected workers: ['gw1.json']",
    "other-nodes": "executed by more than one worker",
}


@pytest.mark.parametrize("case", sorted(SERIAL_FAULTS))
def test_a_counted_serial_worker_needs_its_evidence(
    selector: ModuleType, tmp_path: Path, case: str
) -> None:
    collection, junit = _planted(tmp_path)
    serial_dir = tmp_path / f"{STEM}-serial.collection-workers"
    if case == "missing-directory":
        shutil.rmtree(serial_dir)
    elif case == "no-evidence-at-all":
        # A damaged artifact: without parallel evidence the parallel side is only the
        # warning an older gate gets, but the counted serial worker is still checked.
        shutil.rmtree(serial_dir)
        shutil.rmtree(tmp_path / f"{STEM}.collection-workers")
    elif case == "unreadable-file":
        (serial_dir / "gw0.json").write_bytes(b"\xff\xfe")
    elif case == "unexpected-worker":
        # Beside the real gw0.json; the wrapper's proof refuses this directory.
        _worker(serial_dir, "gw1", [])
    else:
        _worker(serial_dir, "gw0", ["tests/test_a.py::test_0"])

    report = selector.gate_balance(collection, junit)

    assert any(SERIAL_FAULTS[case] in error for error in report["errors"]), report["errors"]
    assert report["busy"] is None and report["serial_pass"] is None


def test_the_serial_key_and_directory_are_the_wrappers(selector: ModuleType, tmp_path: Path) -> None:
    name = "ad1391_s3a2_run_test_gate"
    gate = _load(name, GATE_SCRIPT)
    try:
        assert selector.GATE_SERIAL_WORKER_KEY == gate._SERIAL_WORKER_KEY
        _log, junit_path, _manifest = gate._artifact_paths(
            tmp_path, label="nightly-20261201-010000", head="0123456789ab"
        )
        # The wrapper's own names: main's collection_path (junit_path.with_suffix(".collection.json"))
        # and _run_serial_pass's serial_dir (junit_path.with_name(f"{junit_path.stem}-serial...")).
        expected = junit_path.with_name(f"{junit_path.stem}-serial.collection-workers")
        assert selector._serial_workers_dir(junit_path.with_suffix(".collection.json")) == expected
    finally:
        sys.modules.pop(name, None)


def test_the_cli_prints_the_serial_pass_after_the_critical_path(
    selector: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    collection, junit = _planted(tmp_path)

    assert selector.main(["--gate-balance", str(collection), str(junit)]) == 0

    assert capsys.readouterr().out.splitlines() == [
        "gate balance: 4 collected, union_equal=True, workers=2, min=1, max=2, spread=2.0x",
        "critical path: gw0 busy=20.0s at tests/test_a.py (20.0s); "
        "mean=12.5s min=5.0s max=20.0s source=junit",
        "serial pass: 1 node(s) on serial:gw0, 8.0s JUnit time, "
        "run after the parallel workers (not in the critical path)",
    ]
```

## 6. Tests (named) and the focused command

| Test | Property | Kills |
|---|---|---|
| `test_a_flagged_run_reads_as_one_gate` | the serial worker joins the check, not the busy analysis or the spread; `serial_pass` reported | M1 to M3, M5, M6, M8, M13 |
| `test_a_run_without_the_flag_reads_as_before` | no `serial:gw0` count: today's report, a stray directory unread, `serial_pass` None | M9 |
| `test_a_counted_serial_worker_needs_its_evidence` (5 cases) | a counted worker without a directory (also with no parallel evidence at all), with an unreadable file, with another worker file beside `gw0.json`, or with the wrong nodes is an error; busy stays empty | M1, M4, M10, M11 |
| `test_the_serial_key_and_directory_are_the_wrappers` | the key and the directory name follow `run_test_gate.py` (`:124`, `:2031`, `:2400`) | M6 |
| `test_the_cli_prints_the_serial_pass_after_the_critical_path` | the third CLI line, and the spread from the parallel workers | M3, M7 |

Counts: 5 functions, 1 + 1 + 5 + 1 + 1 = **9 collected**. M12 is killed by the existing `test_gate_balance_without_per_worker_files_reports_no_busy_time_and_warns` (`tests/test_ad1270f_impact_selector.py:2063-2081`), which pins today's warning-only result for an unflagged run without per-worker files.

**Focused command:**
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_gate_balance_serial.py tests/test_ad1270f_impact_selector.py tests/test_gate_timing.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly
```
Expected: all pass; the new file collects 9. `tests/test_ad1270f_impact_selector.py` holds the selector's other tests and P-9; `test_gate_balance_against_the_live_shipped_gate` reads this checkout's `logs/gates` and skips when it is empty. `tests/test_gate_timing.py` covers the unchanged helper.

## 7. Mutation rows

Not run by the Architect. Mutate `scripts/select_tests.py` in place (keep a `.mutbak`), run the new test file plus `tests/test_ad1270f_impact_selector.py -k gate_balance`, restore. Killed by at least the named tests. Record the sha256 of `scripts/select_tests.py` and the new test file first (one campaign of record). After the round-1 repair (section 16) the campaign is rerun whole, M0 to M13, on the repaired files; a result recorded before the repair is not evidence.

| Row | Mutant | Killed by (at least) |
|---|---|---|
| S3a2-M0 | none | all pass |
| S3a2-M1 | `if GATE_SERIAL_WORKER_KEY in counts:` becomes `if False:` | the flagged run (evidence errors), `missing-directory` and `unreadable-file` |
| S3a2-M2 | `_gate_timing.compute_busy(load.workers, junit)` becomes `_gate_timing.compute_busy(workers, junit)` | the flagged run (three busy workers) |
| S3a2-M3 | `if key != GATE_SERIAL_WORKER_KEY` becomes `if True` | the flagged run (`worker_count` 3), the CLI test |
| S3a2-M4 | `if not serial_dir.is_dir():` becomes `if False:` | `missing-directory` (the warning path leaves no worker to unpack) |
| S3a2-M5 | `worker=GATE_SERIAL_WORKER_KEY,` becomes `worker=worker.worker,` | the flagged run |
| S3a2-M6 | in `_serial_workers_dir`, `-serial.collection-workers` becomes `.serial.collection-workers` | the flagged run, the wrapper-names test |
| S3a2-M7 | in the CLI, `if serial is not None:` becomes `if False:` | the CLI test |
| S3a2-M8 | delete the `report["serial_pass"] = {...}` statement | the flagged run, the CLI test |
| S3a2-M9 | delete `"serial_pass": None,` from the initial report | the unflagged run (`KeyError`), `test_gate_balance_keeps_every_existing_key_and_value` |
| S3a2-M10 | in `_serial_worker`, `if others:` becomes `if False:` | `unexpected-worker` |
| S3a2-M11 | `if load.errors or not (load.workers or GATE_SERIAL_WORKER_KEY in counts):` becomes `if load.errors or not load.workers:` | `no-evidence-at-all` |
| S3a2-M12 | in that guard, `or GATE_SERIAL_WORKER_KEY in counts)` becomes `or True)` | `test_gate_balance_without_per_worker_files_reports_no_busy_time_and_warns` (an unflagged run without per-worker files gets errors) |
| S3a2-M13 | `if path.name != "gw0.json"` becomes `if True` | the flagged run (`gw0.json` itself refused) |

## 8. Gate and completion

This slice belongs to batch B2a. **The batch's broad gate** (`ad-1391-b2a`, unflagged) and its acceptance are S4b1's section 8, step 1; the push is its step 3. **The real-artefact check** is this section, run by the orchestrator after that gate on the same frozen head. It reads only; it writes nothing into the worktree, so the gate stands and `git status --porcelain` stays empty.

**The artefacts: B1's flagged demo gate** (`ad-1391-s3a-serial-demo`, 8 workers, at `526fbb3d`). They are gitignored and are kept outside any repository, by the orchestrator, at `D:\ProbOS-worktrees\.gate-evidence\ad-1391-s3a-serial-demo\logs\gates\`, stem `20261201T050552.936715Z-ad-1391-s3a-serial-demo-526fbb3d8689-p118712-dcc927ce`: the manifest `<stem>.json`, `<stem>.collection.json`, `<stem>.xml`, `<stem>.collection-workers\gw0.json` to `gw7.json`, `<stem>-serial.collection-workers\gw0.json`, `<stem>-serial.xml`, the two `.workers.jsonl` logs, the passed and failures files and `ad-1391-s3a-serial-demo.receipt.json`. From the batch worktree's root, with `<dir>` that folder:

`d:/ProbOS/.venv/Scripts/python.exe scripts/select_tests.py --gate-balance <dir>\<stem>.collection.json <dir>\<stem>.xml`

**Accept:** exit 0; no evidence error; a `serial pass:` line naming `serial:gw0` and the node count the demo manifest's `serial_pass.nodes` records (read it from `<stem>.json`; do not take it from this prompt). The serial directory is found from the collection artefact's stem (section 2), which is why the folder keeps the wrapper's names unchanged.

**If the folder or any file above is absent,** the check is not run, and the orchestrator reports that in the gate report; it is not a hard stop. The live run that is batch B2b's gate (S4b2's section 8, step 3) runs the same `--gate-balance` on a fresh flagged run and is a condition of B2b. A failure of the check on present artefacts is a hard stop for the Architect with the report text.

**#1968:** S3a2 is ticked when B2a merges.

## 9. Tracking

**P-11** (`PROGRESS.md`; the SEARCH is the empty line before the `#1905 F5` heading and that heading, so the bullet joins the end of AD-1391's entry, after S4b1's)

SEARCH:
```

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```
REPLACE:
```
- **S3a2, `--gate-balance` reads the serial pass's evidence.** A gate run with `--serial-process-timing` counts its serial worker as `serial:gw0`; `scripts/select_tests.py --gate-balance` now reads that worker's file from `<stem>-serial.collection-workers` and checks it with the parallel workers, so such a run no longer reports an evidence error. Busy time, the critical path and the spread describe the parallel workers; the new `serial_pass` key and a third CLI line report the serial pass. A run without the flag reads as before. Contract `prompts/ad-1391-s3a2-gate-balance-serial-evidence.md`.

**#1905 F5 (2026-11-30), BF-1008 residual findings -- the two episodic recall tests no longer depend on the temp path's shape.**
```

**P-12** (`DECISIONS.md`)

SEARCH:
```
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```
REPLACE:
```
- *S3a2: the balance report describes the parallel workers.* A serial pass's worker is checked with them, so the run is one whole gate, but it ran after all of them on an idle host: counting it in the busy analysis or the spread would make it compete for a critical path it was never on. It is reported on its own.
- *Shadow-only.* No gate, receipt or standing order reads the selector. The AD-1270f promotion stays the Captain's decision.
```

Then regenerate the AD ledger pair (`scripts/gen_ad_ledger.py`, `--check`, `tests/test_ad1184_ad_ledger.py`), as S4b1's section 9 says.

## 10. Diff Reviewer: properties to verify

- **(a) Unflagged runs unchanged.** For an artefact without `serial:gw0`, every pre-existing report value is unchanged and `serial_pass` is None; no `-serial` directory is read; the early return on missing or empty parallel evidence is exactly today's.
- **(b) The serial worker is proven, not trusted.** It joins `evidence_problems` under its count key; a missing directory, an unreadable file, any worker file other than `gw0.json` (the wrapper's refusal and text, `run_test_gate.py:1386-1392`) or other nodes are errors and leave `busy` empty, whether or not the parallel evidence is present.
- **(c) Busy and spread** are drawn from the parallel workers; `worker_total` still counts every worker.
- **(d) Names** follow the wrapper (`GATE_SERIAL_WORKER_KEY`, `-serial.collection-workers` from the stem); the pins load `run_test_gate.py` under a private name and remove it.
- **(e) Scope.** No change to `_gate_timing.py` or the wrapper; P-9 is the only existing test change, and its reason is inline.
Consumers that must accept it: the CLI's readers (the orchestrator's balance measurements), `tests/test_ad1270f_impact_selector.py`, and S1c and S3b, which edit `select_tests.py` later.

## 11. What this does NOT change

`scripts/_gate_timing.py`, the wrapper, its receipt and its proof; `select_tests.py`'s selection, tiers, `SELECTOR_SELF_PATTERNS` (the file is already in them: `:304-313`) and every mode other than `--gate-balance`; any standing order.

## 12. Acceptance criteria

1. P-1 to P-12 each match once on S4b1's commit; the ledger regenerates with `--check` exit 0.
2. The focused command passes; the new file collects 9.
3. S3a2-M1 to M13 are killed as section 7 says, in one campaign on the repaired files.
4. On B1's flagged demo gate, kept at `D:\ProbOS-worktrees\.gate-evidence\ad-1391-s3a-serial-demo\logs\gates\` (section 8), `--gate-balance` exits 0 and prints the `serial pass:` line, run by the orchestrator after B2a's gate. If those artefacts are absent, this item is not run and is reported as such, and the live run of B2b (S4b2's section 8, step 3) covers the same proof.
5. B2a's gate (S4b1's section 8) passes, run by the orchestrator.
6. Section 10's properties hold.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-12-01, at `526fbb3d`)

| Claim | Command | Hit |
|---|---|---|
| blobs and line endings | `git rev-parse HEAD:<file>`; `git ls-files --eol` | as in the header; `i/lf w/crlf` |
| the serial key and its count | read `run_test_gate.py:123-124`, `:1607-1610` | `_SERIAL_WORKER_KEY = "serial:gw0"`; `worker_counts[_SERIAL_WORKER_KEY] = len(serial_executed)` |
| the serial directory and the collection path | read `run_test_gate.py:2030-2032`, `:2399-2400` | `junit_path.with_name(f"{junit_path.stem}-serial.collection-workers")`; `collection_path = junit_path.with_suffix(".collection.json")` |
| the reader | read `select_tests.py:2128-2270` | `default_workers_dir`; `_attach_busy(report, counts, collected_strings, junit, workers_path)`; `evidence_problems(load.workers, counts, collected)` |
| the helper | read `_gate_timing.py:164-175`, `:314-392`, `:395-445`, `:550-576` | `WorkerEvidence` frozen; `load_worker_evidence(dir, worker_ids)`; the union and count checks; unattributed JUnit time |
| `_gate_timing` is a module object here | grep `_gate_timing = ` in `select_tests.py` | `:172` `_gate_timing = _load_gate_timing()` |
| the CLI | read `select_tests.py:2393-2410`, `:2273-2287` | two lines, `_critical_path_line` format |
| the key pin | grep `set(report) - PRE_P05_REPORT_KEYS` in `tests/` | `tests/test_ad1270f_impact_selector.py:1998` only |
| the planted balance runs | read `tests/test_ad1270f_impact_selector.py:1826-1930`, `:2243-2259` | counts `gw0`, `gw1` only; CLI expects two lines |
| the live test | read `tests/test_ad1270f_impact_selector.py:1772-1790` | newest `*.collection.json` under `logs/gates`; asserts `errors == []`; skips when none |
| the wrapper's serial refusal (round 1) | read `run_test_gate.py:1386-1392` | `glob("gw*.json")` minus `gw0.json`; `serial pass evidence has unexpected workers: {others}` |
| the id-list load skips the set (round 1) | read `_gate_timing.py:336-351` | missing dir is a warning; with `worker_ids` only `<id>.json` is read |
| busy without workers (round 1) | read `_gate_timing.py:616-619` | `compute_busy` returns `None` without workers |
| the legacy warning pin (round 1) | read `tests/test_ad1270f_impact_selector.py:2063-2081` | no per-worker files: `busy is None and errors == []`, one warning |

**Each SEARCH occurs exactly once at the base** (grep in `scripts/select_tests.py`): P-1 `junit_node_id = _gate_timing.junit_node_id` (`:2125`); P-2 `is an error and also leaves ``busy`` empty.` (`:2148`); P-3 `"busy": None,` (`:2162`); P-4 `if isinstance(worker_counts, dict)` (`:2181`); P-5 `"worker_count": len(counts),` (`:2218`); P-6 `_attach_busy(report, counts, collected_strings, junit, workers_path)` (`:2243`); P-7 `def _attach_busy(` (`:2247`); P-8 `print(_critical_path_line(report["busy"]))` (`:2409`). P-9 as in the table. P-11 and P-12: S4b1's section 13 (after S4b1, each still occurs once, because S4b1's hunks insert before the anchors).

## 14. Absence Verified (2026-12-01)

| Claim | Run | Found | Holds |
|---|---|---|---|
| `select_tests.py` names no serial evidence | grep `serial` in `scripts/select_tests.py` | `:1776` only ("re-serialising", unrelated) | yes |
| the new test file does not exist | glob `tests/test_ad1391_gate_balance_serial.py` | none | yes |

**Not verified:** that the tests pass and the rows die (no pytest in a drafting call); the real-artefact check (section 8 here runs it on B1's demo artefacts, and S4b2's section 8 on B2b's live run). Seen at the revision (2026-12-01, glob of `D:\ProbOS-worktrees\.gate-evidence\ad-1391-s3a-serial-demo\logs\gates\`): every file section 8 names is present under the stem; their content was not read.

## 15. Prior Art and Blind Spots

ProbOS-specific plumbing with no outside analogue; no search spent. Blind spots:
1. **A gate from before S3a** has no `serial:gw0` and reads as before.
2. **A serial pass whose JUnit report lacks a node** leaves that node's seconds out of `junit_seconds` (`node_seconds.get(node, 0.0)`); the union check (`junit_unresolved_testcases`, `only_in_collection`) still reports the gap.
3. **An explicit `workers_dir`** moves only the parallel directory; the serial directory is always found from the artefact's stem, where the wrapper writes it.
4. **A damaged flagged artefact** (round 1): an extra worker file in the serial directory, or a missing parallel directory beside a counted serial worker, is an error, never a silently narrower check.

## 16. Review history (append-only)

- **Draft (2026-12-01).** Drafted by `claude-architect` (headless) at `526fbb3d`, the second slice of batch B2. Not run: pytest, the mutation rows, any script.
- **Revision (2026-12-01, about 06:15Z): the B2 batching decision (read-only consult b2plan; recorded on #1968, comment `7302476812`).** Decided: S3a2 joins S4b1 in batch B2a (unflagged gate `ad-1391-b2a`), and its real-artefact proof moves from B2b's live run to B1's flagged demo gate, whose gitignored artefacts the orchestrator keeps at `D:\ProbOS-worktrees\.gate-evidence\ad-1391-s3a-serial-demo\logs\gates\`. Dispositions: the header and section 3's step 5 name B2a; section 8 now holds the demo-artefact check, its accept rule and what happens when the folder is absent (not run, reported; B2b's live run covers the same proof), in place of the pointer to S4b2's section 8 (old line 578); acceptance item 4 (old line 628) runs on the demo folder and a new item 5 names B2a's gate. No prose quotes a live marked-node count; the accept rule reads it from the demo manifest. No SEARCH, REPLACE, test, mutation row or tracker hunk changed; P-1 to P-12 are as drafted.
- **Round 1 repair (2026-12-01, about 07:45Z; read-only consult; Diff Reviewer gpt-6.1-sol BLOCKED, two P2 injected-only findings).** (1) The serial directory was loaded by the explicit id `gw0`, so any other worker file there was never read and the selector accepted a directory the wrapper's proof refuses: a regression against HEAD's verdict. Fixed: `_serial_worker` refuses any `gw*.json` other than `gw0.json` with the wrapper's text (`run_test_gate.py:1386-1392`); new case `unexpected-worker`; rows M10, M13. Discovery mode (`load_worker_evidence(dir)` plus a set check) was rejected: its empty-directory warning and its parse-before-refuse would differ from the wrapper. (2) `_attach_busy` returned on missing or empty parallel evidence before the serial check, so section 2's and property (b)'s error held only when parallel evidence existed. Not a regression; reach: a damaged artefact. Fixed in this slice, not carried: the candidate contradicted its own contract, the repair is one guard in the function (1) reopens, and the carry target (S4b2) does not edit this file. The guard is today's when no serial worker is counted (row M12). New case `no-evidence-at-all`; row M11. Changed: P-7 REPLACE, P-10, header, sections 2, 6, 7, 10, 12, 13, 15. Unchanged: P-1 to P-6, P-8, P-9, P-11, P-12 (the ledger pair stands), the report's keys, the CLI. Now 9 collected and M0 to M13, with the campaign rerun whole. Round 2 reviews the delta plus property (a) on the guard. Not run: pytest, the mutation rows.
