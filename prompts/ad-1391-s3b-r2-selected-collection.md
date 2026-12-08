# AD-1391 S3b-R2 (#1968): a selected gate passes `tests/` and the gate plugin ignores what its targets do not need

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (s3br2), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-08 -- the two tests that build a gate-plugin session's environment from `os.environ` themselves hand it no gate variable of the running process (D3, P-T-6 to P-T-8, T8, G2, M13, M14)
**File in the repository:** `prompts/ad-1391-s3b-r2-selected-collection.md`
**Status:** Ready to build from main `e60a6936`; its `scripts/` equal main's tip `c87236d0`.
**Owning issue:** #1968. Commit and PR text say `Refs #1968`.
**Number:** none (a slice of AD-1391); `scripts/ad_ceiling.py` was not run.
**Dependencies:** S3b (merged). None open.
**Estimated tests:**
- New file `tests/test_ad1391_s3b_r2_collection.py`: 6 test functions, 21 cases (three parametrized: 10, 4 and 4 cases).
- `tests/test_ad1391_selected_gate.py`: 1 new function (1 case), 2 functions changed. The file goes from 17 functions / 51 cases to 18 / 52.
- `tests/test_gate_timing.py`: 1 assertion changed and 1 new function (1 case); the planted session's environment drops every `PROBOS_GATE_` name. The file gains one function.
- `tests/test_bf1006_gate_worker_exit_log.py`: 1 function changed (2 cases); count unchanged.
- New cases in all: 23.
**Blocks:** 21 (9 gate, 2 plugin, 8 test, 2 tracker).
**Line endings:** the new test file is LF and ASCII. Every existing file this contract edits is checked out with CRLF in the Captain's worktrees, so each SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

A selected run passes its files to pytest as one `@` argument file (`scripts/run_test_gate.py:2641-2649`, `_run_targets`; `:2957-2968`). pytest 9.0.3 pays for each file argument separately:

- **The cache is skipped.** `Session.collect` walks each argument from the root (`_pytest/main.py:908-931`). When the walk reaches the file's parent directory and only the file part remains, `handle_dupes` is `False` (`:956-960`). `_collect_one_node` then skips `_collection_cache` (`:879-885`) and collects the parent again.
- **That parent is a package.** `tests/` has `tests/__init__.py`, so it is a `Package`. `Package.collect` (`_pytest/python.py:694-719`) visits every entry of `tests/` (about 2,000).
- **Each entry costs hook calls.** It calls pytest's default `pytest_ignore_collect`, which reads two conftest path lists and stats twice in `_in_venv` (`main.py:404-460`). It then calls `pytest_collect_file`, which matches `python_files`, gets a hook proxy and builds a `Module` (`python.py:194-205`).
- **A file in a subdirectory costs a pass over that subdirectory only.** Most selected files sit directly in `tests/`.

Measured on 2026-12-08 (A2 and its scaling probe, the orchestrator's records):

| Run | Collection | Notes |
|---|---|---|
| One process, 1 / 5 / 20 / 40 target files as one `@` file | 1.6 / 4.7 / 20.3 / 42.7 s | about 1.0 s per file |
| One process, all of `tests/` | 119.3 s | 61,202 nodes |
| 12 workers, A2's 559 files | 1,771 to 1,784 s per worker | then 610 to 646 s of tests; about 3.2 s per file under 12-way contention |
| Last full gate | at most about 358 s per worker | workers busy 1,089 of 1,447 s |

The selected run cost more than the full run it was meant to shorten. No hook of `scripts/_gate_pytest_plugin.py` or `tests/conftest.py` collects or ignores files (Absence A1).

## 2. Solution

1. **Every run passes `tests/`.** A selected run names its targets file (`<stem>-targets.txt`, written by `_plan_selection`, `:2630`) in `PROBOS_GATE_TARGETS_PATH`, set for its `pytest-full` phase only.
2. **The plugin reads the targets.** `pytest_configure` reads the file once per process: the controller and each xdist worker, which inherits the variable.
3. **The ignore hook.** `pytest_ignore_collect` (`tryfirst`) ignores every path that is neither a listed file nor a directory holding one. For those it returns `None`, so pytest's own rules still decide them.
4. **A bad targets file stops the session.** If the file cannot be read or lists no file, the session stops with `pytest.UsageError` (exit 4).
5. **The proof gains one check.** For a selected run, the files of the collected node ids must equal the targets.
6. **An inherited value is stripped.** `_PYTEST_CONTROL_ENV` gains the variable, so `_subprocess_env` removes an inherited value from every child, and the wrapper's other environment builders (`_census_subprocess_env` among them) do the same. The two tests that build the environment of a gate-plugin session themselves from `os.environ` drop every `PROBOS_GATE_` name from it.

Heavier designs rejected:
- **A collection filter in `pytest_collection_modifyitems`:** every worker still imports every test file, and the proof refuses removed items.
- **An inverse `--ignore` list:** about 1,430 paths, each compared by pytest's default hook against every entry.
- **Directory arguments:** most files sit directly in `tests/`.
- **Several pytest runs:** each starts its own workers, and the proof covers one run.
- **Recording per-worker collection seconds now:** that is slice S3b-R3 (section 19).

## 3. Decisions

- **D1. Collect `tests/` and ignore in a hook, not with file arguments.**
  - The node set equals the `@` form's. Targets come from the census, which collected `tests/` with the same `-o` settings (`_build_census_command`, `:1325-1342`), so every target passes the default ignore rules and `python_files` that now apply to it as a non-initial path.
  - T1 shows the two forms collect the same nodes.
- **D2. The input is an environment variable.**
  - The plugin's other inputs are variables (`PROBOS_GATE_COLLECTION_DIR`, `PROBOS_GATE_WORKER_EXIT_LOG`, `PROBOS_GATE_CENSUS_PATH`).
  - The plugin adds no option (`tests/test_gate_timing.py:482-490`).
  - Workers inherit the environment; their `gwN.json` files already depend on that (`_gate_pytest_plugin.py:354-389`).
  - Only `_pytest_subprocess_env(..., targets_path=...)` sets it, and only `main`'s `pytest-full` phase of a selected run passes a path (`_run_targets_path`).
- **D3. An inherited value never reaches a child, and no test hands one to a session it starts.**
  - The variable joins `_PYTEST_CONTROL_ENV` (`:70-81`), so every child the wrapper starts gets an environment without it. Otherwise a gate test that runs inside a selected outer run (the real runs of `tests/test_ad1391_selected_gate.py`) would filter its planted repository by the outer targets.
  - Two tests start a pytest session with `-p scripts._gate_pytest_plugin` and build its environment themselves from `os.environ`: `tests/test_gate_timing.py` (`_isolated_env`) and `tests/test_bf1006_gate_worker_exit_log.py` (its real-run test). Inside a selected run that environment names the outer targets file, which lists none of the planted files, so the plugin would ignore every planted file and the session would collect nothing (exit 5). Both drop every `PROBOS_GATE_` name from the environment they hand to the session (P-T-6, P-T-8); T8 and G2 start such a session with the outer variable set.
  - The collection test of this slice (T1, `tests/test_ad1391_s3b_r2_collection.py`) starts its sessions through the wrapper's own `_build_census_command` and `_census_subprocess_env`, which strip the variable (T6). The wrapper-mediated runs of `tests/test_ad1391_selected_gate.py`, `tests/test_ad1391_serial_pass.py` and `tests/test_run_test_gate.py` use the wrapper's builders too.
- **D4. A bad targets file fails the run; it is not a fall-back.**
  - The wrapper writes the file before the run (`:2630`), so a file that cannot be read or lists nothing is a fault on this host.
  - The plan is already selected. A full collection under a selected plan is not the run that was planned, and the proof (D5) would refuse it anyway.
  - `pytest.UsageError` in `pytest_configure` gives exit 4 (`_pytest/main.py:314-320`) before any worker starts. The wrapper's exit is 4 and no receipt is written.
- **D5. The proof checks the hook worked.**
  - `_validate_collection_manifests(..., selected_targets=...)` refuses a selected run unless `{node.split("::", 1)[0] for node in collected}` equals the targets.
  - The existing check (`:1652-1660`) requires only the targets that the tracked census holds. An inert hook would run the whole suite under a selected receipt; a hook that ignored a target would leave that file unrun.
  - Node-id file parts are used, not `collected_files`, because the plugin derives `collected_files` from `item.location` (`_gate_pytest_plugin.py:161-163`), which names the file that defines a test.
- **D6. Records go to the next slice.** The manifest, the receipt and the collection artefact gain no key in this slice: `selection`, `selection.targets` and the artefact's `selection` stay as they are. A selected manifest's `command` now reads `tests/` like a full run's. The targets are `selection.targets` and `<stem>-targets.txt`.
- **D7. Without `--select` nothing changes.** The command (default `targets`), the environment (no variable), the proof (`selected_targets` is `None`), the manifest and the receipt are as before. A fall-back is the same, since `_run_targets_path` returns `None` for it.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| `pytest-full` command | `run_test_gate.py:2957-2968` | A selected run passes `tests/` (the default), with no `@` token |
| Plugin (controller and workers) | new section before `pytest_runtest_logreport` (`_gate_pytest_plugin.py:338`) | Reads the targets once per process; ignores paths outside them |
| Proof | `_validate_collection_manifests`, `:1532` | One more refusal for a selected run |
| Serial pass | `run_test_gate.py:2147` | Unchanged: calls `_pytest_subprocess_env` without `targets_path`; `--select` refuses `--serial-process-timing` (`:2803-2806`) |
| Census | `_census_subprocess_env`, `:934-940` | Unchanged; an inherited variable is stripped (D3) |
| Manifest `command` readers | `gate_flake_record.py:297` (`-n` only) | Unchanged; selected manifests are excluded by key presence anyway |
| Nightly bisect and other users of `subprocess_env` | `run_test_gate.py:2729` | Strip the variable too (D3) |
| Tests that build the environment of a gate-plugin session from `os.environ` | `tests/test_gate_timing.py` (`_isolated_env`), `tests/test_bf1006_gate_worker_exit_log.py` (the real-run test) | The session's environment holds no `PROBOS_GATE_` name of the running process (D3) |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order, and each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `scripts/run_test_gate.py`

**P-G-1**: the variable joins the names stripped from every child.

SEARCH:
```
        "PROBOS_GATE_COLLECTION_DIR",
        "PROBOS_GATE_WORKER_EXIT_LOG",
```
REPLACE:
```
        "PROBOS_GATE_COLLECTION_DIR",
        "PROBOS_GATE_TARGETS_PATH",
        "PROBOS_GATE_WORKER_EXIT_LOG",
```

**P-G-2**: the variable's name.

SEARCH:
```
_COLLECT_PHASE = "pytest-collect"
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"
```
REPLACE:
```
_COLLECT_PHASE = "pytest-collect"
_CENSUS_ENV = "PROBOS_GATE_CENSUS_PATH"
# AD-1391 S3b-R2 (#1968): names a selected run's targets file to scripts/_gate_pytest_plugin.py, which then collects
# only the files it lists. Only a selected run's pytest-full phase sets it (_run_targets_path); _PYTEST_CONTROL_ENV
# strips an inherited value from every child.
_TARGETS_ENV = "PROBOS_GATE_TARGETS_PATH"
```

**P-G-3**: the run's environment names the targets file when given one.

SEARCH:
```
def _pytest_subprocess_env(
    repo_root: Path, collection_dir: Path, *, worker_exit_log: Path
) -> dict[str, str]:
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env["PROBOS_GATE_COLLECTION_DIR"] = str(collection_dir.resolve())
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    env["PROBOS_GATE_WORKER_EXIT_LOG"] = str(worker_exit_log.resolve())
    return env
```
REPLACE:
```
def _pytest_subprocess_env(
    repo_root: Path,
    collection_dir: Path,
    *,
    worker_exit_log: Path,
    targets_path: Path | None = None,
) -> dict[str, str]:
    """The environment of a gate's pytest run.

    AD-1391 S3b-R2 (#1968): ``targets_path``, given only for a selected run's ``pytest-full`` phase
    (``_run_targets_path``), is named in ``_TARGETS_ENV``, and the plugin then collects only the files it lists.
    Without it the variable is absent: ``_subprocess_env`` strips an inherited value (``_PYTEST_CONTROL_ENV``).
    """
    env = _subprocess_env(repo_root)
    env["PYTHONPATH"] = _pytest_pythonpath(repo_root)
    env["PROBOS_GATE_COLLECTION_DIR"] = str(collection_dir.resolve())
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    env["PROBOS_GATE_WORKER_EXIT_LOG"] = str(worker_exit_log.resolve())
    if targets_path is not None:
        env[_TARGETS_ENV] = str(targets_path.resolve())
    return env
```

**P-G-4**: the command's docstring.

SEARCH:
```
    AD-1391 S3b (#1968): a selected run passes one ``@`` argument file as ``targets`` (``_run_targets``).
```
REPLACE:
```
    AD-1391 S3b-R2 (#1968): a selected run passes ``tests/`` as well; the plugin collects only the files its targets
    file lists (``_run_targets_path``, ``_TARGETS_ENV``).
```

**P-G-5**: the proof takes a selected run's targets.

SEARCH:
```
    selection: dict[str, object] | None = None,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.

    AD-1391 S3b (#1968): ``selection``, given only for a selected run, becomes the artefact's ``selection`` key, so a
    reader that needs the full suite's collection refuses the artefact. The proof itself is unchanged.
    """
```
REPLACE:
```
    selection: dict[str, object] | None = None,
    selected_targets: Sequence[str] | None = None,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.

    AD-1391 S3b (#1968): ``selection``, given only for a selected run, becomes the artefact's ``selection`` key, so a
    reader that needs the full suite's collection refuses the artefact. The proof itself is unchanged.

    AD-1391 S3b-R2 (#1968): ``selected_targets``, given only for a selected run, must equal the files of the collected
    node ids; any difference refuses the run.
    """
```

**P-G-6**: the check.

SEARCH:
```
    if missing_files:
        raise RuntimeError(
            "pytest collection omitted required release test files: "
            + ", ".join(missing_files[:12])
        )
```
REPLACE:
```
    if missing_files:
        raise RuntimeError(
            "pytest collection omitted required release test files: "
            + ", ".join(missing_files[:12])
        )
    # AD-1391 S3b-R2 (#1968): a selected run passes tests/ and the plugin's ignore hook keeps its targets, so the
    # proof checks that it did: the files of the collected node ids are exactly the targets. A hook that ignored
    # nothing would otherwise run the whole suite under a selected receipt, and one that ignored a target would leave
    # that file unrun (the check above requires only the targets the tracked census holds).
    if selected_targets is not None:
        node_files = {node.split("::", 1)[0] for node in collected}
        target_files = set(selected_targets)
        if node_files != target_files:
            raise RuntimeError(
                "a selected run's collection does not equal its targets: "
                f"outside={sorted(node_files - target_files)[:8]} "
                f"missing={sorted(target_files - node_files)[:8]}"
            )
```

**P-G-7**: the run names its targets file instead of passing it as an argument.

SEARCH:
```
def _run_targets(plan: SelectionPlan | None, targets_path: Path) -> tuple[str, ...]:
    """The run's pytest targets: ``tests/`` (``_build_full_command``'s default) without a plan, a fall-back plan's
    own (``tests/``), or for a selected run one ``@`` argument file listing its targets (pytest reads one argument per
    line), so a long selection never meets the Windows command-line limit."""
    if plan is None:
        return ("tests/",)
    if not plan.selected:
        return plan.targets
    return (f"@{targets_path.resolve()}",)
```
REPLACE:
```
def _run_targets_path(plan: SelectionPlan | None, targets_path: Path) -> Path | None:
    """The targets file the run's plugin reads (``_TARGETS_ENV``): ``targets_path``, which ``_plan_selection`` wrote,
    for a selected run; ``None`` without a plan or for a fall-back, whose run collects all of ``tests/``.

    AD-1391 S3b-R2 (#1968): every run passes ``tests/`` to pytest (``_build_full_command``'s default). A selected run
    passed its files as arguments in one ``@`` file before, and pytest collected the parent directory of each one
    again, outside its collection cache: about one second per file in every worker.
    """
    if plan is None or not plan.selected:
        return None
    return targets_path
```

**P-G-8**: `main` passes `tests/` and names the targets file.

SEARCH:
```
                                targets=_run_targets(selection_plan, targets_path),
                            )
                            pytest_exit_code = _execute_phase(
                                PhaseSpec("pytest-full", full_command),
                                cwd=gate_root,
                                log=log,
                                env=_pytest_subprocess_env(
                                    gate_root,
                                    collection_dir,
                                    worker_exit_log=worker_exit_log_path,
                                ),
```
REPLACE:
```
                            )
                            pytest_exit_code = _execute_phase(
                                PhaseSpec("pytest-full", full_command),
                                cwd=gate_root,
                                log=log,
                                env=_pytest_subprocess_env(
                                    gate_root,
                                    collection_dir,
                                    worker_exit_log=worker_exit_log_path,
                                    targets_path=_run_targets_path(selection_plan, targets_path),
                                ),
```

**P-G-9**: `main` gives the proof a selected run's targets.

SEARCH:
```
                                            selection=_collection_selection(selection_plan),
```
REPLACE:
```
                                            selection=_collection_selection(selection_plan),
                                            selected_targets=(
                                                selection_plan.targets
                                                if selection_plan is not None and selection_plan.selected
                                                else None
                                            ),
```

### Section 2: `scripts/_gate_pytest_plugin.py`

**P-P-1**: the import.

SEARCH:
```
from pathlib import Path
from typing import Any, Callable
```
REPLACE:
```
from pathlib import Path, PurePosixPath
from typing import Any, Callable
```

**P-P-2**: the targets reader and the ignore hook, before `pytest_runtest_logreport`.

SEARCH:
```
    except Exception:
        return


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
```
REPLACE:
```
    except Exception:
        return


# AD-1391 S3b-R2 (#1968): the targets of a selected gate. pytest 9 collects the parent directory of each file named as
# an argument again, outside its collection cache (Session.collect in _pytest/main.py), so a selected run that named
# its files as arguments paid a pass over tests/ (about 2,000 entries) per file in every worker. A selected run now
# passes tests/ and names its targets file in PROBOS_GATE_TARGETS_PATH; the wrapper sets the variable for that run's
# pytest only, and each xdist worker inherits it as it inherits PROBOS_GATE_COLLECTION_DIR. pytest_configure reads
# the file once per process. pytest_ignore_collect runs first (tryfirst) and ignores every path that is neither a
# listed file nor a directory holding one; for those it returns None, so pytest's own rules (collect_ignore_glob,
# python_files) still decide them. Without the variable both hooks change nothing. A file that cannot be read, or
# that lists no file, stops the session with a usage error (exit 4): the wrapper wrote it before the run, and
# collecting the whole suite is not the selected run it planned. The wrapper's proof refuses a selected run whose
# collected files are not the targets, so a hook that ignored nothing cannot pass as a selected run.
_TARGETS_ENV = "PROBOS_GATE_TARGETS_PATH"
_TARGET_FILES: frozenset[Path] | None = None
_TARGET_DIRS: frozenset[Path] = frozenset()


def pytest_configure(config: pytest.Config) -> None:
    """Read a selected gate's targets file, or forget any earlier one when the variable is unset."""
    global _TARGET_FILES, _TARGET_DIRS
    _TARGET_FILES, _TARGET_DIRS = None, frozenset()
    source = os.environ.get(_TARGETS_ENV)
    if not source:
        return
    try:
        text = Path(source).read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise pytest.UsageError(f"{_TARGETS_ENV} names an unreadable targets file: {source}: {exc}") from exc
    names = sorted({line.strip() for line in text.splitlines() if line.strip()})
    if not names:
        raise pytest.UsageError(f"{_TARGETS_ENV} names a targets file that lists no test file: {source}")
    root = config.rootpath
    _TARGET_FILES = frozenset(root / name for name in names)
    _TARGET_DIRS = frozenset(root / parent for name in names for parent in PurePosixPath(name).parents)


@pytest.hookimpl(tryfirst=True)
def pytest_ignore_collect(collection_path: Path) -> bool | None:
    """Ignore a path a selected gate's targets do not need; decide nothing outside a selected gate."""
    if _TARGET_FILES is None:
        return None
    if collection_path in _TARGET_FILES or collection_path in _TARGET_DIRS:
        return None
    return True


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
```

### Section 3: tests

**P-T-1** (`tests/test_ad1391_s3b_r2_collection.py`), CREATE:
```
"""AD-1391 S3b-R2 (#1968): a selected gate passes tests/ and the gate plugin ignores what its targets do not need.

S3b passed the selected files to pytest as arguments in one ``@`` file. pytest collects the parent directory of each
file argument again, outside its collection cache, so each argument in tests/ cost a pass over about 2,000 entries:
about one second per file in one process, and 1,771 to 1,784 s per worker for A2's 559 files with 12 workers
(2026-12-08). A selected run now passes tests/ and names its targets file in PROBOS_GATE_TARGETS_PATH; the plugin's
pytest_ignore_collect keeps the listed files and the directories that hold them, and the proof refuses a selected run
whose collected files are not its targets. One real collection per form shows that both forms collect the same nodes.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
# A planted project: two targets (one in a subdirectory, one with a class), a test file beside them, a package with a
# test (as tests/benchmarks is) and a directory whose module raises on import, which no selected run may import.
PROJECT: dict[str, str] = {
    "pyproject.toml": '[tool.pytest.ini_options]\nminversion = "8.0"\n',
    "tests/__init__.py": "",
    "tests/conftest.py": "import pytest\n\n\n@pytest.fixture\ndef answer():\n    return 42\n",
    "tests/test_kept.py": (
        "def test_kept(answer):\n    assert answer == 42\n\n\n"
        "class TestKept:\n    def test_method(self):\n        assert True\n"
    ),
    "tests/test_dropped.py": "def test_dropped():\n    assert True\n",
    "tests/deep/__init__.py": "",
    "tests/deep/test_deep.py": (
        "import pytest\n\n\n@pytest.mark.parametrize('value', [1, 2])\ndef test_deep(value):\n    assert value\n"
    ),
    "tests/benchmarks/__init__.py": "",
    "tests/benchmarks/test_bench.py": "def test_bench():\n    assert True\n",
    "tests/research/test_unimported.py": (
        "raise RuntimeError('no selected run imports this file')\n\n\ndef test_never():\n    pass\n"
    ),
}
TARGETS = ("tests/deep/test_deep.py", "tests/test_kept.py")
EXPECTED_NODES = (
    "tests/deep/test_deep.py::test_deep[1]",
    "tests/deep/test_deep.py::test_deep[2]",
    "tests/test_kept.py::TestKept::test_method",
    "tests/test_kept.py::test_kept",
)
# case: (the path under the root, what the hook returns)
HOOK_CASES: dict[str, tuple[str, bool | None]] = {
    "a-target": ("tests/test_kept.py", None),
    "a-target-in-a-subdirectory": ("tests/deep/test_deep.py", None),
    "the-directory-holding-it": ("tests/deep", None),
    "tests": ("tests", None),
    "another-test-file": ("tests/test_dropped.py", True),
    "benchmarks": ("tests/benchmarks", True),
    "research": ("tests/research", True),
    # A package's __init__ is imported by its Package collector and a conftest loads with its directory
    # (_pytest/runner.py), not through this hook; neither matches python_files.
    "the-package-init": ("tests/__init__.py", True),
    "the-conftest": ("tests/conftest.py", True),
    "outside-tests": ("src", True),
}
TARGETS_FAULTS: dict[str, bytes | None] = {
    "missing": None,
    "empty": b"",
    "blank-lines": b"\n   \n\t\n",
    "not-utf-8": b"\xff\xfetests/test_kept.py\n",
}
COLLECTED = ("tests/test_a.py::test_a", "tests/test_b.py::test_b")
# case: (the targets of a selected run, or None for a full run; the refusal's detail, or None when the proof passes)
PROOF_CASES: dict[str, tuple[tuple[str, ...] | None, str | None]] = {
    "equal": (("tests/test_a.py", "tests/test_b.py"), None),
    "outside": (("tests/test_a.py",), "outside=['tests/test_b.py'] missing=[]"),
    "missing": (("tests/test_a.py", "tests/test_b.py", "tests/test_c.py"), "outside=[] missing=['tests/test_c.py']"),
    "full-run": (None, None),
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
    return _load("ad1391_s3b_r2_run_test_gate", SCRIPTS / "run_test_gate.py")


@pytest.fixture()
def plugin() -> ModuleType:
    """A fresh plugin module per test, so one test's targets never reach another."""
    return _load("ad1391_s3b_r2_gate_plugin", SCRIPTS / "_gate_pytest_plugin.py")


def _targets_file(directory: Path) -> Path:
    path = directory / "run-targets.txt"
    path.write_text("".join(f"{target}\n" for target in TARGETS), encoding="utf-8")
    return path


def _project(directory: Path) -> Path:
    project = directory / "project"
    for relative, text in PROJECT.items():
        path = project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (project / "scripts").mkdir()
    shutil.copy2(SCRIPTS / "_gate_pytest_plugin.py", project / "scripts" / "_gate_pytest_plugin.py")
    return project


def test_the_hook_collects_exactly_what_the_argument_file_collected(gate: ModuleType, tmp_path: Path) -> None:
    """One real collection per form over the planted project, through the wrapper's own census command and
    environment: the S3b form (the targets as one @ argument file) and the S3b-R2 form (tests/ with the targets file
    named to the plugin) collect the same node ids and files, and neither imports a file outside the targets."""
    project = _project(tmp_path)
    targets = _targets_file(tmp_path)
    censuses: dict[str, tuple[tuple[str, ...], tuple[str, ...], str]] = {}
    for form in ("argument-file", "ignore-hook"):
        census = tmp_path / f"{form}.collection.json"
        command = gate._build_census_command(repo_root=project)
        assert command[4] == "tests/", "premise: the census passes tests/"
        env = gate._census_subprocess_env(project, census)
        if form == "argument-file":
            command[4] = f"@{targets.resolve()}"
        else:
            env[gate._TARGETS_ENV] = str(targets.resolve())
        completed = subprocess.run(
            command, cwd=project, env=env, capture_output=True, text=True, timeout=300, check=False
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        censuses[form] = gate._read_census(census)
    assert censuses["argument-file"] == censuses["ignore-hook"] == (EXPECTED_NODES, TARGETS, "")


@pytest.mark.parametrize("case", sorted(HOOK_CASES))
def test_the_hook_keeps_the_targets_and_their_directories_and_ignores_the_rest(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    relative, expected = HOOK_CASES[case]
    root = tmp_path / "root"
    monkeypatch.setenv(plugin._TARGETS_ENV, str(_targets_file(tmp_path)))
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    assert plugin.pytest_ignore_collect(collection_path=root / relative) is expected


def test_without_the_variable_the_hook_decides_nothing(
    plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "root"
    monkeypatch.setenv(plugin._TARGETS_ENV, str(_targets_file(tmp_path)))
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    assert plugin.pytest_ignore_collect(collection_path=root / "tests" / "test_dropped.py") is True, "premise"
    monkeypatch.delenv(plugin._TARGETS_ENV)
    plugin.pytest_configure(SimpleNamespace(rootpath=root))
    for relative in ("tests/test_dropped.py", "tests/benchmarks", "tests/test_kept.py", "src"):
        assert plugin.pytest_ignore_collect(collection_path=root / relative) is None, relative


@pytest.mark.parametrize("case", sorted(TARGETS_FAULTS))
def test_a_targets_file_that_is_unreadable_or_lists_nothing_stops_the_session(
    case: str, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "run-targets.txt"
    body = TARGETS_FAULTS[case]
    if body is not None:
        path.write_bytes(body)
    monkeypatch.setenv(plugin._TARGETS_ENV, str(path))
    with pytest.raises(pytest.UsageError, match=plugin._TARGETS_ENV):
        plugin.pytest_configure(SimpleNamespace(rootpath=tmp_path))


def _one_worker(gate: ModuleType, directory: Path, nodeids: list[str]) -> None:
    directory.mkdir()
    collected = sorted(nodeids)
    digest = gate._node_digest(collected)
    payload = {
        "schema_version": 1,
        "worker_id": "gw0",
        "exitstatus": 0,
        "collection_count": len(collected),
        "collection_sha256": digest,
        "final_count": len(collected),
        "final_sha256": digest,
        "removed_nodeids": [],
        "added_nodeids": [],
        "executed_nodeids": collected,
        "collected_nodeids": collected,
        "collected_files": sorted({nodeid.split("::", 1)[0] for nodeid in collected}),
    }
    (directory / "gw0.json").write_text(json.dumps(payload), encoding="utf-8")


@pytest.mark.parametrize("case", sorted(PROOF_CASES))
def test_the_proof_refuses_a_selected_collection_that_is_not_its_targets(
    case: str, gate: ModuleType, tmp_path: Path
) -> None:
    targets, refusal = PROOF_CASES[case]
    workers = tmp_path / "workers"
    _one_worker(gate, workers, list(COLLECTED))
    log = tmp_path / "run.workers.jsonl"
    log.write_text(json.dumps({"event": "down", "worker": "gw0", "error": None}) + "\n", encoding="utf-8")
    artefact = tmp_path / "run.collection.json"
    arguments: dict[str, Any] = {
        "expected_workers": 1,
        "required_test_files": set(),
        "junit_totals": gate.JUnitTotals(tests=len(COLLECTED), failures=0, errors=0, skipped=0, time_seconds=0.1),
        "worker_exit_log": log,
        "selected_targets": targets,
    }
    if refusal is None:
        totals = gate._validate_collection_manifests(workers, artefact, **arguments)
        assert totals.nodes == len(COLLECTED) and artefact.exists()
        return
    with pytest.raises(RuntimeError, match="does not equal its targets") as refused:
        gate._validate_collection_manifests(workers, artefact, **arguments)
    assert refusal in str(refused.value)
    assert not artefact.exists(), "a refused proof writes no artefact"


def test_only_a_selected_run_names_its_targets_file_to_pytest(
    gate: ModuleType, plugin: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    targets = tmp_path / "run-targets.txt"
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={})
    assert gate._run_targets_path(None, targets) is None
    assert gate._run_targets_path(fallback, targets) is None
    assert gate._run_targets_path(selected, targets) == targets
    assert gate._TARGETS_ENV == plugin._TARGETS_ENV == "PROBOS_GATE_TARGETS_PATH"
    monkeypatch.setenv(gate._TARGETS_ENV, "hostile")
    workers, log = tmp_path / "workers", tmp_path / "run.workers.jsonl"
    full = gate._pytest_subprocess_env(tmp_path, workers, worker_exit_log=log)
    assert gate._TARGETS_ENV not in full, "an inherited value never reaches a full run"
    assert gate._TARGETS_ENV not in gate._census_subprocess_env(tmp_path, tmp_path / "x-census.collection.json")
    run = gate._pytest_subprocess_env(tmp_path, workers, worker_exit_log=log, targets_path=targets)
    assert run[gate._TARGETS_ENV] == str(targets.resolve())
```

**P-T-2** (`tests/test_ad1391_selected_gate.py`): the selected run passes `tests/`, and the targets file holds the selection.

SEARCH:
```
    argument_files = [token for token in run.manifest["command"] if token.startswith("@")]
    assert len(argument_files) == 1 and "tests/" not in run.manifest["command"]
    assert Path(argument_files[0][1:]).read_text(encoding="utf-8").splitlines() == SELECTED
```
REPLACE:
```
    # AD-1391 S3b-R2 (#1968): the run passes tests/ and the plugin keeps only the files its targets file lists.
    assert run.manifest["command"][4] == "tests/"
    assert not any(token.startswith("@") for token in run.manifest["command"])
    junit = run.planted.repo / run.manifest["junit_path"]
    targets = junit.with_name(f"{junit.stem}-targets.txt")
    assert targets.read_text(encoding="utf-8").splitlines() == SELECTED
```

**P-T-3** (`tests/test_ad1391_selected_gate.py`): one real selected run whose plugin is not told the targets.

SEARCH:
```
def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
```
REPLACE:
```
def test_a_selected_run_whose_collection_is_not_its_targets_is_refused(
    gate: ModuleType,
    selector: ModuleType,
    testmap_store: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AD-1391 S3b-R2 (#1968): the run's plugin is not told the targets, so every worker collects the whole suite."""
    planted = _planted(tmp_path, selector, testmap_store, work=ALPHA_COMMENT)
    pytest_env = gate._pytest_subprocess_env

    def unfiltered(
        repo_root: Path, collection_dir: Path, *, worker_exit_log: Path, targets_path: Path | None = None
    ) -> dict[str, str]:
        return pytest_env(repo_root, collection_dir, worker_exit_log=worker_exit_log)

    monkeypatch.setattr(gate, "_pytest_subprocess_env", unfiltered)
    run = _run(gate, planted, monkeypatch, "s3b-r2-unfiltered")
    assert run.code == 5
    assert "a selected run's collection does not equal its targets" in run.manifest["error"]
    assert _junit_files(run) == set(TESTS), "premise: without the variable the run collected every test file"
    assert not run.receipt.exists() and not run.selected_receipt.exists()


def test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector(
```

**P-T-4** (`tests/test_ad1391_selected_gate.py`): the run-targets test reads the default command and the floors.

SEARCH:
```
def test_the_run_targets_are_tests_or_one_argument_file(gate: ModuleType, tmp_path: Path) -> None:
    targets = tmp_path / "x-targets.txt"
    default = inspect.signature(gate._build_full_command).parameters["targets"].default
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={"a": 1})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"b": 2})
    assert gate._run_targets(None, targets) == default == ("tests/",)
    assert gate._run_targets(fallback, targets) == default
    assert gate._run_targets(selected, targets) == (f"@{targets.resolve()}",)
    assert fallback.manifest_keys() == {"selection_fallback": {"a": 1}}
    assert selected.manifest_keys() == {"selection": {"b": 2}}
    # Amendment 3 (RV1-F1): pytest reads an @ argument file from 8.2 on (pytest 8.2.0, #11871), so both dev
    # declarations require it; an environment the floor allowed would otherwise refuse the selected run (exit 4).
```
REPLACE:
```
def test_every_run_passes_tests_and_the_declared_floors_hold(gate: ModuleType) -> None:
    default = inspect.signature(gate._build_full_command).parameters["targets"].default
    assert default == ("tests/",)
    fallback = gate.SelectionPlan(selected=False, targets=("tests/",), reasons=("map-missing",), record={"a": 1})
    selected = gate.SelectionPlan(selected=True, targets=("tests/test_a.py",), reasons=(), record={"b": 2})
    assert fallback.manifest_keys() == {"selection_fallback": {"a": 1}}
    assert selected.manifest_keys() == {"selection": {"b": 2}}
    # Amendment 3 (RV1-F1) raised both dev floors to pytest 8.2 for the @ argument file the selected run then passed.
    # AD-1391 S3b-R2 (#1968): every run now passes tests/ (the plugin reads a selected run's targets file), and the
    # floors stay as declared: this slice changes no dependency.
```

**P-T-5** (`tests/test_gate_timing.py`): the source scan names the second hook that may raise.

SEARCH:
```
    assert raising == {"pytest_collection_modifyitems"}
```
REPLACE:
```
    # AD-1391 S3b-R2 (#1968): pytest_configure raises too, and only as a control: a selected gate's targets file that
    # cannot be read or lists no file stops the session (exit 4). The measurement hooks still never raise.
    assert raising == {"pytest_collection_modifyitems", "pytest_configure"}
```

**P-T-6** (`tests/test_gate_timing.py`): the planted session's environment carries no gate variable of the running process.

SEARCH:
```
def _isolated_env(workers_dir: Path) -> dict[str, str]:
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("PYTEST_", "COV_CORE", "COVERAGE"))
    }
```
REPLACE:
```
def _isolated_env(workers_dir: Path) -> dict[str, str]:
    # A gate test can run inside a selected run, whose environment names that run's targets file. It lists none of
    # this session's files, so its plugin would collect nothing here: no gate variable of the running process is kept.
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("PYTEST_", "COV_CORE", "COVERAGE", "PROBOS_GATE_"))
    }
```

**P-T-7** (`tests/test_gate_timing.py`): a real run started inside a selected run, after the real-run fixtures.

SEARCH:
```
# ---------------------------------------------------------------------------
# Synthetic per-worker evidence and JUnit reports
```
REPLACE:
```
def test_a_real_run_inside_a_selected_run_does_not_inherit_its_targets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A gate test runs inside a selected run's pytest-full phase: its environment names that run's targets file."""
    outer = tmp_path / "outer-targets.txt"
    outer.write_text("tests/test_a_file_of_the_outer_run.py\n", encoding="utf-8")
    monkeypatch.setenv("PROBOS_GATE_TARGETS_PATH", str(outer))
    root = tmp_path / "nested"
    root.mkdir()

    run = _run_real_gate(root, {"test_alpha.py": _ALPHA, "test_beta.py": _BETA})

    assert os.environ["PROBOS_GATE_TARGETS_PATH"] == str(outer), "premise: the outer run's variable is set here"
    assert sorted(path.name for path in run.workers_dir.glob("gw*.json")) == ["gw0.json", "gw1.json"], run.output[-1500:]
    assert run.returncode == 0, run.output[-1500:]


# ---------------------------------------------------------------------------
# Synthetic per-worker evidence and JUnit reports
```

**P-T-8** (`tests/test_bf1006_gate_worker_exit_log.py`): the real run starts inside a selected run.

SEARCH:
```
def test_a_real_run_logs_each_exit_and_the_wrapper_counts_the_lost_worker(
    gate: ModuleType, tmp_path: Path, dies: bool, lost: int
) -> None:
    suite = tmp_path / "t"
    suite.mkdir()
    (suite / "test_alpha.py").write_text(_ALPHA, encoding="utf-8")
    (suite / "test_other.py").write_text(_DIES if dies else _ALPHA.replace("test_", "test_b_"), encoding="utf-8")
    log = tmp_path / "run.workers.jsonl"
    env = {name: value for name, value in os.environ.items() if not name.startswith(("PYTEST_", "COV_CORE", "COVERAGE"))}
    env.update({"PYTHONPATH": str(REPO_ROOT), "PYTHONDONTWRITEBYTECODE": "1", EXIT_LOG_ENV: str(log)})
    env.pop("PROBOS_GATE_COLLECTION_DIR", None)
```
REPLACE:
```
def test_a_real_run_logs_each_exit_and_the_wrapper_counts_the_lost_worker(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, dies: bool, lost: int
) -> None:
    suite = tmp_path / "t"
    suite.mkdir()
    (suite / "test_alpha.py").write_text(_ALPHA, encoding="utf-8")
    (suite / "test_other.py").write_text(_DIES if dies else _ALPHA.replace("test_", "test_b_"), encoding="utf-8")
    log = tmp_path / "run.workers.jsonl"
    # The run starts inside a selected run: that run's targets file lists none of this session's files, so no gate
    # variable of the running process reaches the session (its plugin would collect nothing: exit 5).
    outer = tmp_path / "outer-targets.txt"
    outer.write_text("tests/test_a_file_of_the_outer_run.py\n", encoding="utf-8")
    monkeypatch.setenv("PROBOS_GATE_TARGETS_PATH", str(outer))
    env = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("PYTEST_", "COV_CORE", "COVERAGE", "PROBOS_GATE_"))
    }
    env.update({"PYTHONPATH": str(REPO_ROOT), "PYTHONDONTWRITEBYTECODE": "1", EXIT_LOG_ENV: str(log)})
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

**AD-1391 S3b-R2 (2026-12-08), #1968 -- a selected gate passes `tests/` and the gate plugin ignores every path its targets do not need, so a worker no longer pays about a second per selected file to collect.**
- **Cause.** S3b passed the selected files to pytest as arguments in one `@` file. pytest 9.0.3 collects the parent directory of each file argument again, outside its collection cache, so each argument in `tests/` (about 2,000 entries) cost one pass over that directory: about 1.0 s per file in one process, about 3.2 s in each of 12 workers. A2's run (559 files, 2026-12-08) spent 1,771 to 1,784 s per worker collecting and 610 to 646 s running tests.
- **Change.** Every run passes `tests/`. A selected run names its targets file in `PROBOS_GATE_TARGETS_PATH` for its pytest run only; `scripts/_gate_pytest_plugin.py` reads it once per process (`pytest_configure`), and its `pytest_ignore_collect` keeps the listed files and the directories that hold them. A targets file that cannot be read or lists no file stops the session (exit 4). The proof refuses a selected run whose collected node files are not its targets. `_PYTEST_CONTROL_ENV` strips an inherited value from every child.
- **Unchanged.** A run without `--select` and a fall-back: the same command, environment, proof, manifest and receipt. A selected run's manifest, receipt and collection artefact keep their keys; its `command` reads `tests/`. Per-worker collection seconds in the manifest are slice S3b-R3.
- **Tests.** `tests/test_ad1391_s3b_r2_collection.py` (6 functions, 21 cases; one real collection per form shows both collect the same nodes); in `tests/test_ad1391_selected_gate.py` one new real run (the plugin not told the targets: refused) and two changed tests; in `tests/test_gate_timing.py` one changed source scan and one new real run started inside a selected run (it does not inherit that run's targets); the real-run test of `tests/test_bf1006_gate_worker_exit_log.py` now starts inside a selected run too. Live check A3 on #1968. Contract `prompts/ad-1391-s3b-r2-selected-collection.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### AD-1391 S3b-R2 -- a selected gate bounds its collection with an ignore hook, not with file arguments (2026-12-08, #1968)

- **Signal.** A2 (2026-12-08, 559 files, 12 workers): 1,771 to 1,784 s of collection per worker against 610 to 646 s of tests. One process paid about 1.0 s per file argument from 1 to 40 files; all of `tests/` as one argument took 119.3 s for 61,202 nodes. pytest 9.0.3 collects the parent directory of a file argument again outside its collection cache (`_pytest/main.py:956-961`), so each argument in `tests/` is one pass over about 2,000 entries.
- **Choice.** Every run passes `tests/`; a selected run names its targets file in `PROBOS_GATE_TARGETS_PATH`, and the gate plugin's `pytest_ignore_collect` keeps the listed files and the directories holding them (the hook pytest-testmon uses to skip files with no affected test). Rejected: a `pytest_collection_modifyitems` filter (every worker still imports every test file, and the proof refuses removed items); an inverse `--ignore` list (about 1,430 paths, each compared by pytest's default hook against every entry); directory arguments (most test files sit directly in `tests/`); several pytest runs (each starts its own workers, and the proof covers one run).
- **Input.** An environment variable set for the run's pytest only, as the plugin's other inputs are; the plugin adds no option. `_PYTEST_CONTROL_ENV` strips an inherited value from every child the wrapper starts, and the two tests that build the environment of a gate-plugin session themselves from `os.environ` (`tests/test_gate_timing.py`, `tests/test_bf1006_gate_worker_exit_log.py`) drop every `PROBOS_GATE_` name from it, so a gate test inside a selected run cannot hand the outer targets to a session of its own.
- **Fault.** A targets file that cannot be read or lists no file stops the session (exit 4, no receipt). Not a fall-back: the plan is already selected, and the full suite under a selected plan is not the run that was planned.
- **Proof.** For a selected run the files of the collected node ids must equal the targets. A hook that ignored nothing would otherwise run the full suite under a selected receipt.
- **Supersedes** S3b's "whole files through one argument file" for how the files reach pytest. The `pytest>=8.2` floors stay.
- **Reversal.** Revert the commit.
```

## 7. Tests

New file: 6 functions, 21 cases. `tests/test_ad1391_selected_gate.py`: 1 new function and 2 changed (18 functions, 52 cases after). `tests/test_gate_timing.py`: 1 assertion changed and 1 new function. `tests/test_bf1006_gate_worker_exit_log.py`: 1 function changed (2 cases).

| # | Test | Result on the base source |
|---|---|---|
| T1 | `test_the_hook_collects_exactly_what_the_argument_file_collected` (real; two subprocess collections through `_build_census_command` and `_census_subprocess_env`) | FAILS: no `_TARGETS_ENV` |
| T2 | `test_the_hook_keeps_the_targets_and_their_directories_and_ignores_the_rest` [10 cases] | FAILS: the plugin has no `_TARGETS_ENV` and no hook |
| T3 | `test_without_the_variable_the_hook_decides_nothing` | FAILS: same |
| T4 | `test_a_targets_file_that_is_unreadable_or_lists_nothing_stops_the_session` [4 cases] | FAILS: same |
| T5 | `test_the_proof_refuses_a_selected_collection_that_is_not_its_targets` [4 cases] | FAILS: `selected_targets` is not a parameter |
| T6 | `test_only_a_selected_run_names_its_targets_file_to_pytest` | FAILS: no `_run_targets_path` |
| T7 | `test_a_selected_run_whose_collection_is_not_its_targets_is_refused` (real run, 2 workers) | FAILS: the base passes the targets as an `@` file, so the run passes (code 0) |
| S1 | `test_a_one_module_change_selects_its_map_tests_and_the_smoke_set` (changed; reads the shared selected run, `selected_run`) | FAILS: the base command holds the `@` token |
| S2 | `test_every_run_passes_tests_and_the_declared_floors_hold` (replaces `test_the_run_targets_are_tests_or_one_argument_file`) | passes on the base |
| G1 | `tests/test_gate_timing.py::test_only_the_collection_guard_in_the_plugin_can_raise` (changed) | FAILS: the base plugin has no `pytest_configure` |
| T8 | `tests/test_gate_timing.py::test_a_real_run_inside_a_selected_run_does_not_inherit_its_targets` (real run, 2 workers, the outer variable set) | passes on the base (the base plugin does not read the variable); FAILS when `_isolated_env` keeps the name (M13): exit 5, no test ran |
| G2 | `tests/test_bf1006_gate_worker_exit_log.py::test_a_real_run_logs_each_exit_and_the_wrapper_counts_the_lost_worker` [2 cases] (changed: the outer variable is set) | passes on the base; FAILS when its environment keeps the name (M14): exit 5, no test ran |
| E1 | `test_each_fall_back_runs_the_full_suite_and_writes_a_counted_schema_1_receipt` [9], `test_a_run_without_select_writes_no_selection_key_and_never_loads_the_selector`, `test_a_red_selected_run_writes_no_receipt_and_never_counts` | must pass unchanged (D7) |
| E2 | `tests/test_ad1391_serial_pass.py:850` (the exact full command), `tests/test_run_test_gate.py::test_subprocess_env_strips_hidden_pytest_controls`, `tests/test_bf1006_gate_worker_exit_log.py::test_the_pytest_child_gets_the_exit_log_and_this_process_temp` | must pass unchanged |

All tests are deterministic and make no model calls. No test's own code sleeps on a clock; T8 reuses the planted files of the real-run fixtures of `tests/test_gate_timing.py`, which sleep for a fraction of a second so that the worker timing has a span. T1, T7, T8 and G2 start real pytest processes; T1 has a 300 s timeout.

## 8. Mutation table

Each mutant is applied alone to the post-build source, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `pytest_ignore_collect` returns `None` always | T1 (the raising module is imported), T2 (ignored cases), S1 (JUnit files), T7 premise holds but S1 fails |
| M2 | `_TARGET_DIRS` built from `PurePosixPath(name).parts[:1]` only (the top directory) | T1, T2[the-directory-holding-it] |
| M3 | the hook's `return True` becomes `return False` | T1, T2 |
| M4 | `pytest_configure` returns on `OSError`/`ValueError` instead of raising | T4[missing], T4[not-utf-8] |
| M5 | `if not names:` and its raise deleted | T4[empty], T4[blank-lines] |
| M6 | the reset line `_TARGET_FILES, _TARGET_DIRS = None, frozenset()` deleted | T3 |
| M7 | `_run_targets_path` returns `targets_path` for a fall-back (`if plan is None:`) | T6; E1 fall-backs (no targets file: exit 4) |
| M8 | `_run_targets_path` returns `None` always | S1 (exit 5, every file ran), T6 |
| M9 | `"PROBOS_GATE_TARGETS_PATH"` removed from `_PYTEST_CONTROL_ENV` | T6 |
| M10 | the check compares only `node_files - target_files` | T5[missing] |
| M11 | the check compares only `target_files - node_files` | T5[outside], T7 |
| M12 | `main` passes `selected_targets=None` | T7 |
| M13 | `"PROBOS_GATE_"` removed from the names `_isolated_env` drops | T8 |
| M14 | `"PROBOS_GATE_"` removed from the names the real-run test of `tests/test_bf1006_gate_worker_exit_log.py` drops | G2[clean], G2[a-worker-dies] |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1391_s3b_r2_collection.py tests/test_ad1391_selected_gate.py tests/test_gate_timing.py tests/test_run_test_gate.py tests/test_ad1391_serial_pass.py tests/test_bf1006_gate_worker_exit_log.py tests/test_ad1270f_duration_scheduler.py tests/test_bf1030_flake_record.py tests/test_bf1030_process_timing_marker.py tests/test_ad1391_gate_balance_serial.py tests/test_ci_shards.py tests/test_ad1391_s5_standing_orders.py "tests/test_ad1270f_impact_selector.py::test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan" tests/test_ad1256_store_registry.py tests/test_ad1270b_architecture_fitness.py -q -n 0`

**How the set was built:**
- Grep over `tests/` for `_gate_pytest_plugin`: 8 files.
- Grep over `tests/` for `scripts._gate_pytest_plugin`, the tests that start a pytest session with the plugin: `test_gate_timing.py` and `test_bf1006_gate_worker_exit_log.py` (both changed here and in the set; each builds its session's environment from `os.environ`); `test_ad1391_s3b_r2_collection.py` (the new file, in the set; it starts its sessions through the wrapper's census builders); `test_ad1391_serial_pass.py` only asserts on the built command.
- Grep for `_pytest_subprocess_env|_run_targets|_validate_collection_manifests|_PYTEST_CONTROL_ENV|_build_full_command`: `test_ad1391_serial_pass.py`, `test_bf1006_gate_worker_exit_log.py`, `test_ad1270f_duration_scheduler.py`, `test_run_test_gate.py`, `test_ad1391_selected_gate.py`.
- The source scans of `scripts/run_test_gate.py`: `test_ad1270f_impact_selector.py:3750`, `test_ad1391_s5_standing_orders.py:75`, `test_ad1270b_architecture_fitness.py:1212`.
- The two files that name `run_test_gate` for the serial marker.
- The registry and architecture checkers' own tests.

`test_ad1391_selected_gate.py` and `test_run_test_gate.py` are heavy: they make real wrapper runs.

**Expected counts:** unchanged, because no `src/` file changes:
- **Registry:** `declarations=29, store modules=75, undeclared=46, baselined=46`.
- **Architecture:** `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks; it is not a block.

**Review and gate:** the slice edits the gate's own code, which is a shared contract. The first review round reviews the whole candidate; a repair round reviews its delta, unless the repair changes a shared contract. The slice's broad gate is a full gate with a receipt (S5 is not in effect): `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s3b-r2 --receipt logs/gates/ad-1391-s3b-r2.receipt.json`. In that run the hook is inactive and the command is the one T1-E2 pin.

## 10. Live check (A3, the orchestrator's, after the merge)

A selected run at a main tip once a vouch younger than 28 hours allows it, as A2 ran (`prompts/ad-1391-s3b-selected-gate.md` section 8, A2 steps 1-3), recorded on #1968. Until S3b-R3 lands, take each worker's collection seconds from `<stem>.collection-workers/gwN.json` as `timing.events.collection_finished.monotonic - timing.events.session_start.monotonic`.

The slice counts as repaired when all of these hold:
1. **A passing selected run.** Exit 0; `<label>.selected.receipt.json` exists; the manifest's `command[4]` is `tests/` and no token starts with `@`.
2. **Collection per worker.** Each of the 12 workers' collection seconds is at most 358 s, the last full gate's longest worker collection: a selected run never collects longer than a full one.
3. **Nodes.** `collection_totals.nodes` equals the JUnit tests; the proof enforces that, and the collected files equal `selection.targets`. Report it beside `selection.selected_node_count` and the number of targets.
4. **Wall time.** The `pytest-full` phase is shorter than the last full gate's `pytest-full` phase. Report it with `collect_seconds`, `select_seconds` and the total.

**Ideal figures:** about 0.18 s of collection per target file per worker (358 s / 1,988 files), so about 100 s for a 559-file selection. A `pytest-full` phase of about that plus A2's 610 to 646 s of tests, about 750 s.

If any worker exceeds 358 s, the slice is not repaired: that is a hard stop to the Architect, with the `gwN.json` files.

## 11. Review properties

- `_pytest_subprocess_env` sets `PROBOS_GATE_TARGETS_PATH` if and only if `targets_path` is not `None`. `main` passes a path only when `selection_plan` is selected.
- A run without `--select`, and a fall-back, start pytest with the same command and an environment without the variable. Their proof call passes `selected_targets=None`.
- `pytest_configure` resets both sets before it reads, raises `pytest.UsageError` when the file cannot be read or lists no non-blank line, and does nothing else that can raise.
- `pytest_ignore_collect` returns `None` when no targets were read; `None` for a listed file or a directory holding one; `True` otherwise.
- For a selected run, the proof refuses any difference between the collected node-id files and the targets, before it writes the artefact.
- `_PYTEST_CONTROL_ENV` holds the variable.
- Each test that builds the environment of a pytest session with the gate plugin from `os.environ` itself (`tests/test_gate_timing.py` through `_isolated_env`, and the real-run test of `tests/test_bf1006_gate_worker_exit_log.py`) hands it an environment without any `PROBOS_GATE_` name of the running process. Every other test that starts such a session does so through the wrapper's builders, which strip the targets variable (T6).
- Only the files in sections 1-4 change.

## 12. What This Does NOT Change

- The census (`pytest-collect`, about 132 s in one process), the selector, the 60% rule, the map-stale rule and the week-one thresholds (the Captain's).
- The full gate, the serial pass and the fall-back runs.
- `duration_budget` and `_gate_timing.py`.
- The receipt shapes and the `selection` keys.
- `pyproject.toml` floors.
- CI shards (`scripts/_ci_shard_pytest_plugin.py`, `.github/workflows/ci.yml:89-90`).
- The cold `PYTHONPYCACHEPREFIX` inside each run's collection directory (`run_test_gate.py:922`).
- BF-1010's files: `src/probos/fault_report.py`, `src/probos/routers/faults.py`, `docs/development/fault-visibility.md`, `tests/test_bf1010_fault_resolution.py`.

## 13. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2).
- The AD/BF ledger pair is regenerated after them.
- A tick for S3b-R2 on #1968, by the orchestrator.

## 14. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check passes. T1-T8, S1, G1 and G2 pass or fail on the base source as section 7 says.
3. M1-M14 are each killed by the tests named in section 8.
4. Registry and architecture counts equal those in section 9.
5. One full broad gate with a receipt (the orchestrator's).
6. A3 (section 10) is recorded on #1968.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-08, main `e60a6936`; `scripts/` equal to `c87236d0`)

- `scripts/run_test_gate.py`:
  - :70-81 `_PYTEST_CONTROL_ENV` (CENSUS, COLLECTION_DIR, WORKER_EXIT_LOG, ...)
  - :93-100 `_PYTEST_CONFIG_OVERRIDES`
  - :144-145 `_COLLECT_PHASE`, `_CENSUS_ENV`
  - :216-232 `SelectionPlan`
  - :903-913 `_subprocess_env` pops `_PYTEST_CONTROL_ENV`
  - :916-924 `_pytest_subprocess_env`
  - :934-940 `_census_subprocess_env`
  - :1289-1322 `_build_full_command` (`targets` default `("tests/",)`; :1304 the `@` docstring line)
  - :1325-1342 `_build_census_command` (`tests/` at index 4)
  - :1374-1380 `_required_test_files`
  - :1532-1554 `_validate_collection_manifests` signature and docstring
  - :1583-1594 canonical primary collection
  - :1652-1660 the missing-files check
  - :1729-1750 artefact written after the checks
  - :2147 the serial pass's `_pytest_subprocess_env` call
  - :2618 targets from node ids; :2630 targets file written
  - :2641-2649 `_run_targets`
  - :2663-2672 `_collection_selection`
  - :2803-2806 `--select` refuses `--serial-process-timing`
  - :2821-2822 census and targets paths
  - :2957-2979 command and env of `pytest-full`
  - :3072-3088 the proof call
  - :3225-3228 manifest extra
- `scripts/_gate_pytest_plugin.py`:
  - :11 `from pathlib import Path`
  - :150-171 the collection guard (`item.location` files at :161-163)
  - :174-179 `session_start`, `collection_finished` stamps
  - :303-335 census writer
  - :338 `pytest_runtest_logreport`
  - :349-389 `pytest_sessionfinish` (workers read `PROBOS_GATE_COLLECTION_DIR`, :354)
  - :392-403 "this plugin still adds no option"
- `scripts/_gate_timing.py`: :526 `collection_seconds` in `_busy_of`; :616 `compute_busy`; :654-734 `build_duration_budget` (`worker_busy` at :718-727).
- `tests/test_ad1391_selected_gate.py`:
  - :33 `COPIED`
  - :232-258 `_run`
  - :288-303 the selected-run test
  - :413-440 fall-backs (`command[4] == "tests/"`, no `@`)
  - :460-480 no `--select`
  - :647-653 names agree
  - :667-691 the run-targets test and the floors
- `tests/test_gate_timing.py`: :482-490 no `pytest_addoption`; :499-508 the raising set; :1316, :1325 exact budget pins; :138-147 `_isolated_env` copies `os.environ` without the `PYTEST_`, `COV_CORE` and `COVERAGE` names and starts the session with `-p scripts._gate_pytest_plugin` (:167).
- `tests/test_ad1391_serial_pass.py:850` exact full command.
- `tests/test_run_test_gate.py:469-477` control env stripped.
- `tests/test_bf1006_gate_worker_exit_log.py:193` keyword call; :397-401 the real-run test builds its environment from `os.environ` the same way and starts the session with the plugin.
- `tests/test_ad1270f_impact_selector.py:3750-3805` source scan (no `select_tests` string added here).
- `tests/conftest.py:40` `collect_ignore_glob`, :68 `pytest_configure`, :363 `pytest_collection_modifyitems`.
- `tests/ablation/conftest.py:30` `collect_ignore_glob`.
- `tests/__init__.py`, `tests/benchmarks/__init__.py`, `tests/research/__init__.py` exist (Glob).
- pytest 9.0.3 (`pytest-9.0.3.dist-info/METADATA:3`):
  - `_pytest/main.py`: :314-320 UsageError in configure becomes `USAGE_ERROR`; :404-460 default ignore; :552-573 `Dir.collect`; :879-885 cache; :908-931 parents walk; :956-961 `handle_dupes`
  - `_pytest/python.py`: :180-205 directory and file hooks; :676-677 `Package.setup`; :694-719 `Package.collect` (skips the hook for initial paths, :706, :715)
  - `_pytest/runner.py:388-396` conftests load with a Directory
  - `_pytest/hookspec.py:305-336` `pytest_ignore_collect` is firstresult; `None` defers
  - `_pytest/config/__init__.py:591-615` initial conftests
- `DECISIONS.md:617` the S3b bullet; `PROGRESS.md:1` title (once); `DECISIONS.md:11` Era V heading (`Civilization (Phases 31-36)` once).

## 16. Absence Verified (2026-12-08)

- **A1.**
  - CLAIM: no hook in the plugin or a test conftest collects or ignores files.
  - RUN: Grep `def pytest_\w+` in `scripts/_gate_pytest_plugin.py`; Grep `def pytest_(collect|ignore|pycollect|collection|configure|addoption|sessionstart)` in `tests/`.
  - FOUND: plugin :151, :174, :178, :182, :186, :338, :349, :446, :451, :463 (no collect or ignore hook); `tests/conftest.py:68`, :363; planted strings in `test_bf898_fix_loop_grader_protection.py:95` and `test_run_test_gate.py:399`, `:1119`.
  - HOLDS: yes.
- **A2.**
  - CLAIM: the new names are unused.
  - RUN: Grep `PROBOS_GATE_TARGETS_PATH|_TARGETS_ENV|_run_targets_path|selected_targets` over `*.py`.
  - FOUND: no hit.
  - HOLDS: yes.
- **A3.**
  - CLAIM: nothing reads the `@` token or the term "argument file" outside S3b's own lines.
  - RUN: Grep `startswith\("@"\)|targets\.txt|-targets|argument file` over `*.{py,md,ps1,yml}`; Grep `argument file|@targets` in `.github/` and `docs/development/`.
  - FOUND: `run_test_gate.py:1304`, `:2643`, `:2822`; `test_ad1391_selected_gate.py:301`, `:435`, `:480`, `:668`, `:677`; `DECISIONS.md:617`; prompts; none in `.github/` or `docs/development/`.
  - HOLDS: yes.
- **A4.**
  - CLAIM: `_run_targets` has no other caller.
  - FOUND: `run_test_gate.py:2967`; `test_ad1391_selected_gate.py:672-674`.
  - HOLDS: yes.
- **A5.**
  - CLAIM: no manifest reader depends on the command beyond `-n`.
  - RUN: Grep `\["command"\]|get\("command"\)` in `scripts/`.
  - FOUND: `gate_flake_record.py:297` (`_workers`); `measure_agent_token_usage.py` (unrelated).
  - HOLDS: yes.
- **A6.**
  - CLAIM: every `_pytest_subprocess_env` caller stays valid.
  - FOUND: `run_test_gate.py:2147`, `:2973`; `test_bf1006_gate_worker_exit_log.py:193`. All pass `worker_exit_log` by keyword.
  - HOLDS: yes.
- **A7.**
  - CLAIM: `docs/research/reference-projects.md` has no pytest, xdist or testmon row.
  - RUN: Grep `pytest|xdist|testmon`.
  - FOUND: only header lines.
  - HOLDS: yes.
- **A8.**
  - CLAIM: two tests start a pytest session with the gate plugin and build its environment from `os.environ` themselves; every other session is started through the wrapper's own environment builders, which strip the targets variable (T6).
  - RUN: Grep `scripts\._gate_pytest_plugin` over `tests/` and `scripts/`; `git grep` for the plugin's name outside `.md`, `tests/*.py` and `scripts/*.py`; Grep `subprocess` in the files found.
  - FOUND: `test_gate_timing.py:167` and `test_bf1006_gate_worker_exit_log.py:401` (sessions with their own environment, handled by P-T-6 and P-T-8); `test_ad1391_s3b_r2_collection.py` (the new file: two sessions through `_build_census_command` and `_census_subprocess_env`); `test_ad1391_serial_pass.py:858` asserts on the built command; `test_ad1391_selected_gate.py:689` asserts on the census command; `run_test_gate.py:1329`, `:1356` build the wrapper's own commands; nothing in `.github/`, `pyproject.toml` or any conftest.
  - HOLDS: yes.

## 17. Check again at build time

- `git diff e60a6936 -- scripts/run_test_gate.py scripts/_gate_pytest_plugin.py tests/test_ad1391_selected_gate.py tests/test_gate_timing.py` is empty; otherwise re-anchor.
- After BF-1010 merges, `# ProbOS Progress` and `Civilization (Phases 31-36)` each still occur once.
- `tests/test_ad1391_s5_standing_orders.py:75` counts a phrase this slice does not touch.
- The venv's pytest is still 9.0.3. The design does not depend on the version: `pytest_ignore_collect(collection_path)` exists since 7.0 (`hookspec.py:333-336`).

## 18. Prior Art and Blind Spots

- **Internal.**
  - `DECISIONS.md:617` (S3b's choice, superseded here).
  - `docs/development/test-suite-optimization-plan.md:192` (collection already slows under worker contention).
  - No study under `docs/research/` covers pytest collection (Grep `ignore_collect|collection (time|cost|seconds)|collect-only` over `docs/`).
- **External.**
  - Absorbed: pytest-testmon skips stable files in its `pytest_ignore_collect` by comparing rootdir-relative paths with its stable set ([pytest_testmon.py](https://github.com/tarpas/pytest-testmon/blob/3b6855716865ef468f936c0d6814426772f35aef/testmon/pytest_testmon.py)). We use the same hook with a positive list instead of a stable set.
  - Context only: pytest 8's collection rework, in which Session collects the initial directories and then matches nodes ([pytest #11904](https://github.com/pytest-dev/pytest/issues/11904)). The per-argument re-collection is read from 9.0.3's source (section 15), not from an upstream report.
  - `docs/research/reference-projects.md` has no pytest, xdist or testmon row (A7), as of 2026-12-08. Overdue rows were not enumerated: this is ProbOS gate plumbing.
- **Blind spots.**
  1. A gate test running inside a selected outer run has the outer targets file in its environment. The wrapper's own builders strip it (D3, T6). The two tests that build the environment of a gate-plugin session themselves from `os.environ` drop every `PROBOS_GATE_` name from it (T8, G2); A8 lists every other use of the plugin's name, and the sessions among them are started through the wrapper's builders. A new test that builds such an environment itself must do the same.
  2. An inert hook would pass a full suite as a selected run. D5's check, with T7, prevents that.
  3. Initial conftests differ between the forms: file anchors loaded `tests/ablation/conftest.py` early (`config/__init__.py:591-608`); with `tests/` it loads when its directory is collected (`runner.py:388`). Its only module-level effect is `collect_ignore_glob` (`tests/ablation/conftest.py:30`), which is read at that point in both forms.
  4. Targets are no longer initial paths, so pytest's default ignore rules and `python_files` apply to them. The census applied the same rules, and T1 shows the same node set.
  5. Considered, deferred: the census's own 132 s, the cold per-run `PYTHONPYCACHEPREFIX`, and CI shards' file arguments. They are separate costs, to be judged on A3's numbers.

## 19. Later slices

**S3b-R3: the collection records.**
- After the proof passes, a `--select` run writes `collection` into its `selection` or `selection_fallback` record: `{"pytest": <version>, "xdist": <version>, "worker_collection_seconds": {"gw0": s, ...}}`.
- The versions come from `importlib.metadata.version` in the wrapper, which uses the same interpreter as the child. The seconds are `collection_finished - session_start` (monotonic) from the validated `gwN.json` files.
- It is report-only: a fault records `null` and an error text, and never changes the outcome.
- Full runs stay byte-identical. `duration_budget` is not touched: that would change every full manifest and the exact pins at `tests/test_gate_timing.py:1316` and `:1325`.
- The receipt carries the block through `selection`. Readers: the A3 recorder and S5's status line.
- About 6 blocks: `run_test_gate.py` (a helper and its call in `main`), one test file, the trackers.
