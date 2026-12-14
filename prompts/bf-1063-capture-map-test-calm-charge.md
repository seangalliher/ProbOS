# BF-1063 -- the clean-tree capture test passes a steady commit charge (#2152)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Status:** ready to build. **Base:** main `aa64f7df`. **Dependencies:** none. **Tests:** no new test; one call site in an existing test changes.

## 1. Problem

`tests/test_ad1270f_impact_selector.py::test_capture_map_accepts_a_clean_tree_far_enough_to_run` (`:3889-3906`) calls `selector.capture_map(...)` (`:3894-3896`) without `charge=`. `capture_map` (`scripts/select_tests.py:3001`) takes `charge` as a keyword-only argument whose default is the host's real reading, `commit_charge_percent` (`:3009`, defined `:2326`). The capture's watch stops a pass when that reading is at or over `CaptureLimits.max_commit_percent` (`:2604`), default `CAPTURE_MAX_COMMIT_PERCENT = 92.0` (`:450`, `:2286`). On a loaded host the capture stops with `capture stopped: pass-1: the commit charge reached ...%`, and the test's last assertion (`:3903-3906`) accepts only the later refusals `instrumented run exited` or `no test context`.

Seen twice on 2026-12-14: gate b19-a of #2146 (head `76a59582`, 3 workers; 96.4%) and nightly `nightly-20261214-010011` (main `aa64f7df`, 8 workers; 99.2%). Each run had this one failure.

## 2. Solution

Pass `charge=lambda: 10.0` at that one call. The test checks that the dirty-tree guard lets a clean tree through; the host's load is not under test. `10.0` is the value the sibling file's captures use (`CALM = 10.0`, `tests/test_ad1391_map_capture.py:56`) and is far below the 92.0 stop. With `workers=1` passed, the charge read before the capture (`select_tests.py:3073`) only sets `charge_before`; it chooses no worker count. A two-line comment states why, so nobody restores the default.

## 3. Decisions

- **D1. Inject the charge at the call site.** Rejected:
  - Monkeypatching `select_tests.commit_charge_percent`: does nothing, because the default is bound when the function is defined (`capture_map.__kwdefaults__`).
  - Changing `scripts/select_tests.py`: the stop is correct behaviour for a real capture.
  - Marking or skipping the test: a per-change gate would still run it, or the guard's check would be lost.
  - Importing `CALM` from `test_ad1391_map_capture.py`: one test module would then depend on another.

## 4. Consumers

The canonical gate (`scripts/run_test_gate.py`) and the nightly run this test. Nothing imports it. `capture_map` and its callers are unchanged.

## 5. Tests and proof

No new test file: the change is a test edit. Proof:

1. **Forced run (red before, green after).** Outside the repo, write a pytest plugin `force_charge.py`:
   ```python
   import pytest

   @pytest.hookimpl(tryfirst=True)
   def pytest_runtest_call(item):
       selector = item.funcargs.get("selector")
       if selector is not None:
           selector.capture_map.__kwdefaults__["charge"] = lambda: 99.0
   ```
   It must patch in `pytest_runtest_call`, after fixture setup. The `selector` fixture (`tests/test_ad1270f_impact_selector.py:36-46`) runs the module again into a new module object, so a patch made at plugin import or session start is lost. Run:
   `d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_ad1270f_impact_selector.py::test_capture_map_accepts_a_clean_tree_far_enough_to_run" -q -n 0 -p force_charge` (with the plugin's folder on `PYTHONPATH`).
   On `76a59582` it fails with `the commit charge reached 99.0%`. With the edit it passes.
2. **Unforced run.** The same node without `-p force_charge` passes.
3. **Focused command:** `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1270f_impact_selector.py tests/test_ad1391_map_capture.py -q -n 0`.

## 6. SEARCH/REPLACE

### Section 1: `tests/test_ad1270f_impact_selector.py`

**P-T1270F-1** (`:3892-3896`, the clean-tree capture test's `capture_map` call)

SEARCH:
```python
    """The dirty-tree guard is a real gate, not a permanent refusal."""
    repo, _ = _make_repo(tmp_path)
    destination, errors = selector.capture_map(
        repo_root=repo, targets=["tests"], output=tmp_path / "map.json", workers=1
    )
```

REPLACE:
```python
    """The dirty-tree guard is a real gate, not a permanent refusal."""
    repo, _ = _make_repo(tmp_path)
    destination, errors = selector.capture_map(
        repo_root=repo,
        targets=["tests"],
        output=tmp_path / "map.json",
        workers=1,
        # A steady charge, as in test_ad1391_map_capture.py: the host's own
        # load must not stop the capture before the refusal this test expects.
        charge=lambda: 10.0,
    )
```

## 7. Mutation table

| Mutant | Killed by |
|---|---|
| Remove the `charge=` argument | Forced run (5.1) |
| `charge=lambda: 92.0` | Unforced run (5.2) and forced run: the watch stops at or over 92.0 (`select_tests.py:2604`) |

## 8. Absence verified (2026-12-14, tree `76a59582`)

CLAIM: no other test calls `capture_map` without injecting the charge before a charge read.
RUN: Grep `capture_map\(` over `*.py`.
FOUND: `scripts/select_tests.py:3001` (def), `:4234` (CLI); `tests/test_ad1270f_impact_selector.py:3881`, `:3894`; `tests/test_ad1391_map_capture.py:358`, `:1072`, `:1204`, `:1909`, `:2391`, `:2464`.
HOLDS: yes. `:3881` returns at the dirty-tree refusal (`select_tests.py:3061-3069`), before the first charge read (`:3073`). Each `test_ad1391_map_capture.py` call passes `charge=` (`:365`, `:1078`, `:1209`, `:1916`, `:2398`, `:2471`). The CLI caller `:4234` passes no `charge`. Its only test, `test_ad1391_map_capture.py:1273-1286`, holds the gate lock and returns `EXIT_LOCK_HELD` (`select_tests.py:4229-4232`) before `capture_map` runs.

CLAIM: nothing else in the suite reads the host's commit charge or memory load.
RUN: Grep `commit_charge_percent|max_commit_percent|CAPTURE_MAX_COMMIT_PERCENT` in `tests/`; Grep `GetPerformanceInfo|GlobalMemoryStatusEx|virtual_memory\(|swap_memory\(` over `*.py`; Grep `windll|psutil` in `scripts/`; Grep `psutil\.(virtual_memory|swap_memory|cpu_percent|getloadavg)|os\.getloadavg` in `tests/`.
FOUND: the tests hits are `max_commit_percent=92.0` in `CaptureLimits(...)` (`test_ad1391_map_capture.py:1135`, `:1146`, `:1157`, `:2196`, `:2599`), and each of those calls injects a stub charge. The only reader of the commit charge or of memory in the tree is `scripts/select_tests.py:2354` (`GetPerformanceInfo`, inside `commit_charge_percent`). No psutil load call appears in `tests/`.
HOLDS: yes. The only test that reached the real reading is the one changed here.

## 9. Acceptance

- The SEARCH occurs exactly once in `tests/test_ad1270f_impact_selector.py` at `76a59582`, and the diff touches only that file plus the tracker entries below.
- The forced run is red before the edit and green after it. The unforced run and the focused command are green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Tracking

PROGRESS.md entry:
```
**BF-1063 (2026-12-14), #2152 -- the clean-tree capture test passes a steady commit charge, so a gate on a loaded host no longer fails it.**
- **Cause.** `test_capture_map_accepts_a_clean_tree_far_enough_to_run` called `capture_map` without `charge=`, so the capture read the host's real commit charge and stopped at 92.0%. That happened in gate b19-a of #2146 (96.4%) and in nightly `nightly-20261214-010011` (99.2%), where it was the only failure.
- **Change.** The call passes `charge=lambda: 10.0`, the steady value the sibling capture tests use. `scripts/select_tests.py` is unchanged.
- Tests: no new file; one call in `tests/test_ad1270f_impact_selector.py`. Contract `prompts/bf-1063-capture-map-test-calm-charge.md`.
```

DECISIONS.md entry:
```
### BF-1063 -- a capture test injects its commit charge (2026-12-14, #2152)

- **The rule.** A test that runs `select_tests.capture_map` past the dirty-tree refusal passes `charge=`, so the host's load cannot stop it.
- **Why.** The charge is a keyword-only default bound when the function is defined, so it cannot be monkeypatched through the module attribute. The default reads the real host, which a full gate loads to 96-99%.
- **Rejected.** A change to `select_tests.py` (the stop is right for real captures); a mark or skip (it would not protect per-change gates, or the guard's check would be lost).
```

**Commit subject:** `Clean-tree capture test passes a steady commit charge`

## 11. Follow-ups

None.

## Verified Against Codebase (2026-12-14, `76a59582`)

```
tests/test_ad1270f_impact_selector.py
  36:   spec = importlib.util.spec_from_file_location("select_tests", SCRIPT)
  45:   def selector() -> ModuleType:
  3881: destination, errors = selector.capture_map(
  3889: def test_capture_map_accepts_a_clean_tree_far_enough_to_run(
  3895:     repo_root=repo, targets=["tests"], output=tmp_path / "map.json", workers=1
  3904:     "instrumented run exited" in problem or "no test context" in problem
scripts/select_tests.py
  450:  CAPTURE_MAX_COMMIT_PERCENT = 92.0
  2286: max_commit_percent: float = CAPTURE_MAX_COMMIT_PERCENT
  2326: def commit_charge_percent() -> float | None:
  2604: if charge is not None and charge >= self.limits.max_commit_percent:
  3002: *,
  3009: charge: Callable[[], float | None] = commit_charge_percent,
  3061: if dirty.stdout.strip():
  3073: before = charge()
  3074: chosen = workers if workers is not None else capture_workers(before)
  3097: charge=charge,
  4234: destination, errors = capture_map(
tests/test_ad1391_map_capture.py
  56:   CALM = 10.0
  1282: code = select_tests.main(["--capture-map", "--output", str(output), "--census", str(census)])
  1284: assert code == select_tests.EXIT_LOCK_HELD
```

## Prior Art and Blind Spots

A repair of one test; there is no outside analogue to research. Blind spot found: the forced probe must patch after the `selector` fixture runs (5.1), because the fixture runs the module again. The capture's other stop, its 4500 s deadline (`select_tests.py:448`), cannot trip on this repo's few synthetic tests.

## Revision (2026-12-14, build time, by the orchestrator: format edits and measured results; no design change)

Two format edits make the contract readable by the orchestrator's tools and change no word of the decision: section 6 gained the heading and label lines the oracle reads (`### Section 1: ...`, `**P-T1270F-1** (...)`), and the two tracker entries in section 10 start with the marker lines `PROGRESS.md entry:` and `DECISIONS.md entry:` followed by a plain fence.

Measured on 2026-12-14 on scratch checkouts of main `aa64f7df`, one process at a time, with no gate running (the nightly's bisect had ended):
- The oracle applies section 6 as one edit (its SEARCH occurs once); the emit is `+7 -1` in `tests/test_ad1270f_impact_selector.py`.
- The forced run (5.1; the plugin's own summary line read "patched the default charge of 1 test(s) to 99.0%" each time): on main, 1 failed with `the commit charge reached 99.0% of the limit, at or over 92.0%`; with the edit, 1 passed. The unforced run: 1 passed on main and 1 passed with the edit.
- Mutants: removing `charge=` is main itself, red under the forced run; `charge=lambda: 92.0` fails the forced run and the unforced run alike (`reached 92.0%`).
- The focused command (5.3): 469 passed, 2 skipped.
- Static: ruff reports 18 findings on the test file before and after, pyflakes 0 and 0; the architecture check reads `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes.

Round 1 of the review (GPT-6.1 Sol, NOT READY, one P3 finding of ordinary reach) found that the sentence on other readers in section 8 was broader than the searches behind it: they did not look in `src` for the load average. It now says what was enumerated, the commit charge and memory. A wider enumeration over `src`, `scripts` and `tests` for the load-average, memory, commit-charge and disk-usage APIs, run at build time and read hit by hit, finds two readers of other host state: `os.getloadavg` in `src/probos/agents/heartbeat_monitor.py` (with a Windows fallback; no test reads the load values it records) and `shutil.disk_usage` in `src/probos/doctor/checks/disk_check.py` (`tests/test_ad801_doctor.py` replaces it where it checks the thresholds). Neither reads memory or the commit charge, and this change does not touch them. The commit messages and the pull request text say "the commit charge" where they said "the host's load".
