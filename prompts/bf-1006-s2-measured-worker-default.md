# BF-1006 slice 2 (#1870): the canonical gate defaults to 12 workers, the count measured on this host, and the gate step states its measured duration

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Amended by:** the orchestrator, 2026-11-28, before the build (no SEARCH text is changed): A1, the measured figures: four 12-worker runs (23.5 to 24.5 min; commit charge 83.8% to 86.2%; at least 17,969 MiB of commit headroom; available memory at least 12,877 MiB; TCP 2.1% to 2.3%) replace the two the draft cited, and the sampler's "MB" are written MiB, because its counters divide by 1,048,576 (a figure is never converted to GB); A2, the duration reads "about 24 minutes"; A3, the `--workers 0` assertion runs against a temporary directory that is not a Git worktree, so a regression of the refusal cannot reach the gate lock, the logs or a pytest run; A4, the commits are made in the order: the order's text, the script and its test, this contract, the trackers, so that every commit passes its own tests; A5, P3's REPLACE ends with the SEARCH's last three lines (two blank lines and the `def test_preflight_contains_import_origin_generated_and_compile_checks(` line): the draft's REPLACE dropped them, which would have left the next test's signature orphaned and the file unparseable (the Builder's hard stop found it; the orchestrator's oracle now parses the Python files it produces); A6 (review round 1, findings 1 and 3), the draft's explanation that one file or the busiest worker sets the wall time is removed (the busiest worker's busy time, 1,187 to 1,240 s, is the sum of its files, the largest 352 to 413 s), the equal wall times are stated as an observation only, run 3's 93.6% is labelled as the maximum of the part of that run the sampler covered (its last 12 of 24 minutes), and another track's 16-worker gate is not cited; A7 (finding 4), section 14's absence record lists the 15 unrelated `range(16)` matches; A8 (finding 5), the new test also builds the full command from the parsed default and checks that its `-n` value is the constant; A9, the contract commit's subject is named.
**Status:** ready to build. **Owning issue:** #1870 (closes with this slice). Commits end `Refs #1870.`
**Base:** main after BF-932 batch 2 merges (this draft was verified on `ff6f9e63`, main `91cb8bfc` plus batch 2's merge). **Number:** BF-1006, kept: this is a slice of the same issue, and no new AD or BF number is allocated.
**Dependencies:** BF-1006 slice 1 (merged, PR #1877: the receipt fields `collection.totals.workers`, `workers_lost` and `run.temp_volume`).
**Estimated tests:** 1 new test in `tests/test_run_test_gate.py`; 0 changed; 0 removed.
**Line endings:** the working copies may be CRLF and the blocks below are LF, so match after normalising. All new hand-written text is ASCII. Two SEARCH strings must carry the file's own non-ASCII characters: P5 has an en dash and an em dash, and P8 has an em dash. Type them exactly as the file has them. The regenerated ledger pair is generator output and is never hand-edited.
**Scope:** one candidate, four commits, two canonical gates. No production code under `src/probos` changes.

## 1. Problem

| Where | Today | Effect |
|---|---|---|
| `scripts/run_test_gate.py`:1843 | `parser.add_argument("--workers", type=int, default=16)` | 16 workers is no faster than 12 on this host, and it runs nearer the host's commit limit (measurements in section 2) |
| `.github/agents/orchestrator.agent.md`:137 (Gate workers) | "Run the broad gate at the wrapper's default of 16 workers"; "the lower counts to try are 12, then 8" | The count it names becomes wrong once the default changes |
| `.github/agents/orchestrator.agent.md`:135 | "The full suite takes roughly 15-19 minutes" (an en dash in the file) | Stale: #1820 item bf-981 L2 records 30 min to 1 h 42 min; the measured figure now is about 24 min |
| `.github/agents/orchestrator.agent.md`:134 | "The batch exists to stop paying ~15 minutes per item for the same tree." | The same stale figure |

## 2. Evidence (first-hand, the orchestrator's session of 2026-11-28; Captain's host)

- Host: Ryzen 9 7950X3D (16 cores, 32 threads), 63.6 GB RAM, commit limit 130,354 MiB, idle commit charge about 64,000 MiB, TEMP on `G:`.
- **16 workers**, head `be0923b2`, 4 canonical runs:
  - green 24.9 min, red 24.1 min (#1876 G2, WinError 10055), green 23.7 min, red 25.4 min (#1876 G3, a 50 ms budget).
  - Commit charge reached 95.6% of the limit over run 4 (the whole run was sampled) and 93.6% over the last 12 of run 3's 24 minutes (the part the sampler covered); available memory fell to 9,014 MiB in run 4.
- **12 workers**, four canonical runs (the wrapper's wall time; the commit charge peak with its headroom to the 130,354 MiB limit; the lowest available memory; all from the 3 s sampler, whose megabytes are MiB):
  - `bf-1006-w12a` (BF-1006's head): green, 55,068 passed, 24.5 min; 85.6% (headroom 18,796 MiB); 13,645 MiB.
  - `bf-932-batch2`: 24.3 min (1,455.9 s); red on #1820 bf-983 F1, which is unrelated; 86.2% (17,969 MiB); 12,877 MiB.
  - `bf-932-batch2-r2`: green, 55,127 passed, 23.5 min (1,410.5 s); 83.8% (21,054 MiB); 13,945 MiB.
  - `bf-932-batch2-r3`: green, 55,317 passed, 23.7 min (1,420.5 s); 84.7% (19,892 MiB); 14,893 MiB.
- TCP dynamic-range use was 2.1-2.3% in all six sampled runs. A socketpair probe made 147,062 attempts with 0 failures.
- #1523 F-196 and F-197 (2026-10-20) recorded the same commit-limit finding on a 97.6 GB limit.
- The wall time did not change with the count: 23.5 to 24.5 min at 12 workers, 23.7 to 25.4 min at 16. Why is not established: the busiest worker's busy time was 1,187.5 to 1,240.0 s in the three green 12-worker runs and 1,181.7 s in the green 16-worker run (its largest file, `tests/test_ad1198_cluster_gate.py`, took 352.0 to 412.8 s of that), but no run varied the file assignment.
- Baseline for #1870's closing comment: 75.4 min at 3 workers.

## 3. Solution

- A module constant `DEFAULT_WORKERS = 12` in `scripts/run_test_gate.py` becomes the `--workers` default. An explicit `--workers` still wins.
- The Gate workers paragraph names 12 and its measured reason. Any other count, above or below, advances a change only with a measured reason on record. The lower counts to try become 8, then 3.
- The gate-duration sentence and the batch rationale state the measured figure.
- One test pins the constant, the parser default, the explicit override, the `-n` value of the command built from the default, the `< 1` refusal, and the agreement between the constant and the standing order's text.

Heavier designs rejected (one line each):
- **8 workers:** 12 already leaves at least 17,969 MiB of commit headroom (a peak of at most 86.2% of 130,354 MiB in four runs). 8 would add headroom that is not needed, and it was not measured on this head.
- **A default derived from `os.cpu_count()` or the commit limit:** unmeasured on any other host, and the receipt's count would then depend on the host without anyone choosing it.
- **Making `--workers` required:** every caller (`wave-orchestrator.ps1`:1129 included) would restate the order.
- **Changing `pyproject.toml`'s `-n 16`:** that governs plain pytest, CI and focused runs, not the gate, which passes `-n` itself after `-o addopts=` (`run_test_gate.py`:93, :1200). No measurement covers those runs.

## 4. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | The default is 12 | The same wall time as 16; the commit charge peaks at 83.8-86.2% in four runs against 93.6-95.6% observed at 16 |
| D2 | Does not reverse BF-981 D3 (DECISIONS.md:672) | D3's rule stands: a failure seen only at the default is triaged first, and another count needs a measured reason. Only the number changes. The 16-worker reds (#1876 G2, G3) were triaged and filed, and they stay open: the lower count does not repair them |
| D3 | Supersedes slice 1's "Not done: ... a lower default worker count" (DECISIONS.md:51) | Slice 1 found and repaired the cause first, as the Gate workers order requires. Slice 2 lowers the default on a measured reason, not in place of a cause |
| D4 | A count other than the default, above it included, needs a measured reason on record | The same rule in both directions. Receipts written before this merges, at 16, were valid under the old order and stay valid |
| D5 | The duration is stated with its count and date | #1820 bf-981 L2 asked for "a figure by worker count, or none" |
| D6 | The constant is public (`DEFAULT_WORKERS`) | The test and readers use it. It is module data, not internal state |

## 5. Operation order and commits

Apply the pairs in order. After each commit's pairs, run that commit's focused check (section 8). The orchestrator makes the commits and stages explicit paths only. Subjects carry no `AD-` or `BF-` token and none of the words close, fix or resolve.

1. P4-P6b. Subject: `Gate workers order names the 12-worker default and the gate step states its measured duration`. Path: `.github/agents/orchestrator.agent.md`. Body ends `Refs #1870.`
2. P1-P3. Subject: `Gate wrapper defaults to 12 workers, the count measured on this host`. Paths: `scripts/run_test_gate.py`, `tests/test_run_test_gate.py`. Body ends `Refs #1870.`
   - Order (amendment A4): P3's test asserts the order's text, so the order's commit comes first and every commit passes its own tests. The draft had the script and the test first, which left that commit red until the order's text landed.
3. This contract, as its own commit. Subject: `Build prompt for the measured gate worker default (slice 2)`. Path: `prompts/bf-1006-s2-measured-worker-default.md`. Body ends `Refs #1870.`
4. P7, P8 and the ledger. Subject: `Trackers: the gate wrapper's measured default of 12 workers`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`. Body ends `Refs #1870.`

Ledger: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py` (no `--online`) after P7 and P8, then the same command with `--check`. After a merge of the base, regenerate the ledger rather than resolving it by hand.

**Shared trackers.** The speech orchestrator also merges into `PROGRESS.md` and `DECISIONS.md`. P7 anchors on the `# ProbOS Progress` heading and P8 on the `## Era V` heading, so both apply whatever entries landed first.

## 6. Builder: may and may not

- **May:** apply P1-P8, run the ledger generator, `git diff --check` and `git diff --stat`, and run the focused checks of section 8.
- **May not:** commit, run the gate, edit an unnamed file, reword a SEARCH, touch `pyproject.toml`, touch any caller's command line (the speech orchestrator's `--workers 16` included), or add `skip`, `xfail` or a retry.
- If a SEARCH does not match exactly once, stop and report.
- **Hard stops (report, do not repair):**
  - a focused failure in `tests/test_run_test_gate.py` outside the new test;
  - a `tests/test_standing_orders_layout.py` failure, which means a duplicated sentence or a pointer path;
  - a ledger `--check` failure after regeneration.

## 7. Implementation

### Section 1: the constant and the parser (`scripts/run_test_gate.py`)

**P1**
SEARCH:
```
        "tests/ablation/test_sigma_harness_structural.py",
    }
)
_DURATION_BUDGET_ERROR_LIMIT = 500
```
REPLACE:
```
        "tests/ablation/test_sigma_harness_structural.py",
    }
)
_DURATION_BUDGET_ERROR_LIMIT = 500
# BF-1006 slice 2 (#1870): the measured default on the Captain's host (Ryzen 9 7950X3D, 16 cores,
# 63.6 GB RAM, 2026-11-28). 12 workers took as long as 16 and kept the commit charge at 83.8-86.2%
# of the limit against 93.6-95.6% observed at 16. The Gate workers standing order in
# .github/agents/orchestrator.agent.md governs any other count.
DEFAULT_WORKERS = 12
```

**P2**
SEARCH:
```
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--workers", type=int, default=16)
```
REPLACE:
```
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
```

### Section 2: the test (`tests/test_run_test_gate.py`)

**P3**
SEARCH:
```
    assert "--durations=50" in command
    assert f"--junitxml={junit}" in command


def test_preflight_contains_import_origin_generated_and_compile_checks(
```
REPLACE:
```
    assert "--durations=50" in command
    assert f"--junitxml={junit}" in command


def test_the_default_worker_count_is_the_measured_twelve(
    gate: ModuleType, tmp_path: Path
) -> None:
    """BF-1006 slice 2 (#1870): the wrapper's default is the count the Gate workers order names.

    The order's text is read here because the default and the order must change together; a
    measured reason for a new count goes into both.
    """
    assert gate.DEFAULT_WORKERS == 12
    assert gate._parse_args([]).workers == gate.DEFAULT_WORKERS
    assert gate._parse_args(["--workers", "16"]).workers == 16, "an explicit count still wins"
    command = gate._build_full_command(
        repo_root=tmp_path,
        junit_path=tmp_path / "result.xml",
        workers=gate._parse_args([]).workers,
        distribution="loadfile",
    )
    assert command[command.index("-n") + 1] == str(gate.DEFAULT_WORKERS), "the default must reach pytest's -n"
    order = (REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md").read_text(encoding="utf-8")
    assert "the wrapper's default of 12 workers" in order, "the Gate workers order names another count"
    # A root that is not a Git worktree: if the refusal ever regressed, main would end in another
    # SystemExit instead of reaching the gate lock, the logs or the pytest run.
    with pytest.raises(SystemExit, match="at least 1"):
        gate.main(["--repo-root", str(tmp_path), "--workers", "0"])


def test_preflight_contains_import_origin_generated_and_compile_checks(
```

Oracle (the rows that discriminate):

| Mutation | Killed by |
|---|---|
| P2 reverted to `default=16` | the second assert |
| `DEFAULT_WORKERS = 16` | the first assert |
| P6a not applied, or the phrase reworded | the order assert |
| the `args.workers < 1` check (`run_test_gate.py`:1853) removed | the `pytest.raises` block |
| `_build_full_command` writes a fixed `16` instead of `str(workers)` after `-n` (`run_test_gate.py`:1206) | the `-n` assertion (review round 1, finding 5) |

### Section 3: the standing order (`.github/agents/orchestrator.agent.md`)

P4, P5, P6a and P6b are substrings of single long lines. Each occurs once in the file.

**P4** (line 134)
SEARCH: `The batch exists to stop paying ~15 minutes per item for the same tree.`
REPLACE: `The batch exists to stop paying ~24 minutes per item for the same tree.`

**P5** (line 135; the SEARCH carries the file's en dash in 15-19 and its em dash before "that is normal")
SEARCH: `The full suite takes roughly 15–19 minutes and sits at `[ 99%]` for several of them before the summary line appears — that is normal, not a hang.`
REPLACE: `At the default 12 workers the full suite takes about 24 minutes on the Captain's host (23.5 to 24.5 min in the four 12-worker runs of 2026-11-28; 23.7 to 25.4 min at 16 workers, 75.4 min at 3), and it sits at `[ 99%]` for several of those minutes before the summary line appears: that is normal, not a hang.`

**P6a** (line 137)
SEARCH: `Run the broad gate at the wrapper's default of 16 workers (`--workers` in `scripts/run_test_gate.py`). A test that fails at 16 workers and passes at a lower count has no cause yet:`
REPLACE: `Run the broad gate at the wrapper's default of 12 workers (`--workers` in `scripts/run_test_gate.py`), without passing `--workers`. The default is measured (BF-1006 slice 2, 2026-11-28, the Captain's host): 12 workers took as long as 16 (23.5 to 24.5 min in four runs against 23.7 to 25.4) and held the commit charge to 83.8% to 86.2% of the commit limit where 16 was observed at 93.6% and 95.6%, the host's nearest limit (#1523 F-196 and F-197 measured the same limit). The two 16-worker reds of those runs were triaged and filed (#1876 G2 and G3); the lower count is not their repair. A test that fails at the default count and passes at a lower one has no cause yet:`

**P6b** (line 137)
SEARCH: `A canonical gate run with a lower `--workers` value writes its receipt like any other run of the wrapper, and that receipt may advance a change only when a measured reason for the lower count is recorded in the gate report and in the owning issue; the lower counts to try are 12, then 8.`
REPLACE: `A canonical gate run with any other `--workers` value writes its receipt like any other run of the wrapper, and that receipt may advance a change only when a measured reason for that count is recorded in the gate report and in the owning issue; the lower counts to try are 8, then 3.`

### Section 4: trackers

**P7** (`PROGRESS.md`; new entry at the top, whatever entry follows)
SEARCH:
```
# ProbOS Progress

```
REPLACE:
```
# ProbOS Progress

**BF-1006 slice 2 (2026-11-28), #1870 -- the canonical gate runs at 12 workers by default, the count measured on this host.** `scripts/run_test_gate.py` gains `DEFAULT_WORKERS = 12`, the default of `--workers` (was 16); an explicit `--workers` still wins. Measured on the Captain's host (Ryzen 9 7950X3D, 16 cores, 63.6 GB RAM, commit limit 130,354 MiB, TEMP on G:): at 16 workers four runs of BF-1006's head took 23.7-25.4 min (two green; two red, filed as #1876 G2 and G3) with the commit charge observed at 93.6% and 95.6% of the limit (run 3: the 12 minutes the sampler covered); at 12 workers four runs took 23.5 to 24.5 min with the peak at 83.8% to 86.2% and at least 12,877 MiB of memory available. TCP dynamic-port use was 2.1-2.3% at both counts. The Gate workers standing order names the default and its reason; any other count still advances a change only with a measured reason on record, and the lower counts to try are 8, then 3. The gate step's duration (was "roughly 15-19 minutes", #1820 item bf-981 L2) and the batch rationale give the measured figure. Against #1870's 3-worker baseline of 75.4 min the gate is about three times faster. New test `test_the_default_worker_count_is_the_measured_twelve` in `tests/test_run_test_gate.py`. `pyproject.toml`'s `-n 16` (plain pytest, CI) is unchanged. #1870 closes with this slice. Contract `prompts/bf-1006-s2-measured-worker-default.md`.

```

**P8** (`DECISIONS.md`; the SEARCH carries the heading's em dash)
SEARCH:
```
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1006 slice 2 -- the canonical gate defaults to 12 workers, the count measured on this host (2026-11-28, #1870)

- *Scope.* `scripts/run_test_gate.py` (`DEFAULT_WORKERS`, the `--workers` default), `tests/test_run_test_gate.py` (one test), three sentences of `.github/agents/orchestrator.agent.md` (the batch rationale, the gate duration, the Gate workers default and its fallback counts). Contract `prompts/bf-1006-s2-measured-worker-default.md`.
- *D1.* The default is 12. It took as long as 16 (23.5 to 24.5 min in four runs against 23.7-25.4 min) and kept the commit charge at 83.8% to 86.2% of the 130,354 MiB limit against 93.6% and 95.6% observed at 16, the host's nearest limit. Not 8: 12 left at least 17,969 MiB of commit headroom and at least 12,877 MiB of available memory.
- *D2.* This does not reverse BF-981 D3. Its rule stands: a failure seen only at the default count is triaged from evidence first, and a canonical gate at another count advances a change only with a measured reason on record; only the number of the default changes. The two 16-worker reds of BF-1006's head were triaged and filed (#1876 G2 and G3); the lower count is not their repair, and they stay open.
- *D3.* It supersedes slice 1's "Not done: ... a lower default worker count" (the BF-1006 entry of 2026-11-28): slice 1 found and repaired the cause of the lost workers first, as the Gate workers order requires, and slice 2 lowers the default on a measured reason, not in place of a cause.
- *D4.* A count above the default needs the same recorded reason as a lower one. Receipts written at 16 before this merged were valid under the order of their time.
- *D5.* The gate step states a measured duration with its count and date (#1820 item bf-981 L2).
- *Considered.* `pyproject.toml`'s `-n 16` (plain pytest, CI, focused runs; the gate passes `-n` itself): unchanged, unmeasured. A default derived from the host's cores or commit limit: unmeasured elsewhere, and it would make the receipt's count depend on the host silently. A required `--workers`: every caller would restate the order.
- *Reversal.* Set `DEFAULT_WORKERS` back to 16 and revert the three sentences; nothing persisted changes, and receipts record their count either way.

```

## 8. Tests and focused checks

| Test | Proves |
|---|---|
| `test_the_default_worker_count_is_the_measured_twelve` (new) | constant = 12; the parser default is the constant; an explicit count wins; the command built from the default carries `-n 12`; `--workers 0` is refused; the order names 12 |
| `tests/test_standing_orders_layout.py` (unchanged) | no new sentence duplicates one in another governed file; the pointer paths exist (`scripts/run_test_gate.py` is the only new pointer-shaped path) |
| `tests/test_run_test_gate.py` (unchanged otherwise) | the `main()` tests that pass no `--workers` (:801, :863, :892, :943, :1226, :1259, :1584, :3436) stub collection validation or fail before it, so they do not depend on the count |

Focused commands (the main session runs them once on the frozen candidate):
- `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_run_test_gate.py -q -n 0 -k "default_worker_count or full_command_uses_stable"`
- `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_standing_orders_layout.py -q -n 0`
- `d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_run_test_gate.py tests/test_bf1006_gate_worker_exit_log.py -q` (repo default parallelism)
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_ad_ledger.py --check`

## 9. Gate and acceptance procedure

1. Commit locally (section 5), run the pre-commit deletion check, and merge the base into the branch before the gate. Regenerate the ledger if the merge touched the trackers, and re-run its `--check`.
2. Gate 1: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1006-s2 --receipt logs/gates/bf-1006-s2.receipt.json`. Do **not** pass `--workers`; the run must use the new default.
3. Gate 2 on the same head: `--label bf-1006-s2-r2 --receipt logs/gates/bf-1006-s2-r2.receipt.json`.
4. Each receipt must show `collection.totals.workers == 12`, `collection.totals.workers_lost == 0` and a non-empty `run.temp_volume`. Copy the count, the volume and the wrapper wall time into the gate report.
5. **Count rule (Architect ruling, 2026-11-28):** acceptance is two consecutive canonical greens at 12 on this head.
   - A red whose failure matches a recorded flake's signature (#1820 bf-983 F1, #1876 G2 or G3) gets triage first-hand against that signature, then a rerun on the same head. The count restarts at the rerun.
   - Any other red is a new failure under the Gate workers order: triage it and repair or file it before a rerun counts.
   - A change after a gate invalidates it.
6. Push one PR. #1870's closing comment carries:
   - the before and after wall time (75.4 min at 3 workers against the two receipts' figures);
   - the receipts' count and volume;
   - D2's sentence (G2 and G3 stay open on #1876).
7. The orchestrator ticks #1820 item bf-981 L2 with a pointer to this PR.

## 10. What this does not change

- `pyproject.toml` `addopts = "-n 16 --dist=loadfile"` (plain pytest, CI, focused runs).
- Any caller's command line: `wave-orchestrator.ps1`:1129 passes no `--workers` and gets 12; the speech orchestrator's explicit `--workers 16` is theirs to align under the order after merge.
- The receipt schema and its validator (`wave-orchestrator.ps1`:252-266).
- `tests/fixtures/abortive_self_pipe.py`, `tests/fixtures/ad1328_argv_probe.py`, the flaky tests of #1876 G2 and G3 and #1820 bf-983 F1.
- `docs/development/test-suite-optimization-plan.md` (historical 16-worker figures).
- `scripts/run_test_gate.py`:1639's docstring figure (a historical measurement).

## 11. Tracking

- `PROGRESS.md` (P7), `DECISIONS.md` (P8), and the ledger pair if it changes.
- `docs/development/roadmap.md`: no row (BF-1006's row, if any, is slice 1's).
- GitHub (orchestrator): #1870 closing comment; #1820 bf-981 L2 ticked.

## 12. Acceptance criteria

1. `DEFAULT_WORKERS = 12` and `--workers` defaults to it; an explicit value wins; `--workers 0` is refused.
2. The Gate workers paragraph names 12 and its measured reason; the lower counts to try are 8, then 3; any other count needs a recorded measured reason.
3. The gate-duration sentence and the batch rationale state about 24 minutes, with the count and date.
4. The new test passes; `tests/test_standing_orders_layout.py` passes; `gen_ad_ledger.py --check` passes.
5. Two consecutive canonical greens at 12 on this slice's head, under the count rule of section 9; each receipt records `workers` 12, `workers_lost` 0 and the TEMP volume.
6. #1870's closing comment gives 75.4 min (3 workers) against the new wall times.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-28, tree `ff6f9e63`)

```
grep -n "workers" scripts/run_test_gate.py
  1843:    parser.add_argument("--workers", type=int, default=16)
  1853:    if args.workers < 1:
  1854:        raise SystemExit("--workers must be at least 1")
  1200:        "-n",
grep -n "_DURATION_BUDGET_ERROR_LIMIT = 500" scripts/run_test_gate.py
  109:_DURATION_BUDGET_ERROR_LIMIT = 500   (preceded by :106 sigma_harness_structural, :107 "    }", :108 ")")
grep -n "addopts=" scripts/run_test_gate.py
  93:    "addopts=",
grep -n "def test_full_command_uses_stable" tests/test_run_test_gate.py
  225 (block ends :247 "--durations=50", :248 "--junitxml", next def :251 test_preflight_contains_...)
grep -n "^REPO_ROOT" tests/test_run_test_gate.py
  20:REPO_ROOT = Path(__file__).resolve().parent.parent
grep -n "Gate workers|roughly 15" .github/agents/orchestrator.agent.md
  134: ... "The batch exists to stop paying ~15 minutes per item for the same tree."
  135: ... "The full suite takes roughly 15–19 minutes and sits at `[ 99%]` ... appears — that is normal, not a hang."
  137: "- **Gate workers (BF-981, #1815; BF-1006, #1870).** Run the broad gate at the wrapper's default of 16 workers ..."
       "... the lower counts to try are 12, then 8."
grep -n "^_POINTER|^_SENTENCE_END" tests/test_standing_orders_layout.py
  146: _POINTER = `((?:\.github|\.claude|docs|scripts)/[^`\s]*\.(?:md|py))`
  162: _SENTENCE_END
grep -n "run_test_gate" scripts/wave-orchestrator.ps1 scripts/wave-close-precheck.ps1
  wave-orchestrator.ps1:1129: & $py $gate '--label' "wave-$($wave.id)" '--receipt' $receiptPath   (no --workers)
  wave-close-precheck.ps1:234: --preflight-only
grep -n "D3" DECISIONS.md (BF-981 part 2)
  672: - *D3.* The gate step expects the default, 16 workers. ...
grep -n "Not done" DECISIONS.md
  51: ... Not done: the wrapper-only hook, a lower default worker count, ...
grep -n "^# ProbOS Progress" PROGRESS.md        -> 1
grep -n "^## Era V" DECISIONS.md                -> 11: ## Era V — Civilization (Phases 31-36)
ls scripts/gen_ad_ledger.py                     -> present
gh issue view 1876: items G2 (test_bf986_..., WinError 10055) and G3 (test_ad822b_..., 50 ms) present, OPEN
gh issue view 1820: item "bf-981 L2" ("roughly 15-19 minutes") present, unchecked
```

## 14. Absence Verified (2026-11-28)

```
CLAIM: no test pins the wrapper's default of 16
RUN:   rg -n "_parse_args|== 16\b|\"16\"" tests/test_run_test_gate.py tests/test_bf1006_*.py
FOUND: test_run_test_gate.py:245 (-n == "16" after an explicit workers=16), :3311 (explicit "--workers", "16")
HOLDS: yes, both pass the count explicitly

CLAIM: no test other than the layout test reads orchestrator.agent.md
RUN:   rg -l "agent\.md|\.github.{0,10}agents" tests
FOUND: tests/test_standing_orders_layout.py
HOLDS: yes; it pins no text of lines 134-137 (rg "canonical wrapper|minutes|BF-1006|12, then 8" -> none)

CLAIM: no main() test without --workers depends on the count
RUN:   rg -n "gate\.main\(" tests/test_run_test_gate.py ; rg -n "range\(16\)|gw15" tests
FOUND: calls without --workers stub _validate_collection_manifests or fail before it; no gw15 anywhere; no range(16) in the gate tests; 15 range(16) matches in seven unrelated files, all loops over sixteen data items (test_ad1124_crew_session_contract.py 2, test_ad1200_repository_instructions.py 6, test_ad1270b_architecture_fitness.py 2, test_ad1328_s1_policy_models.py 1, test_ad733a_vision_consumer.py 2, test_bf759_mcp_content_delivery.py 1, test_bf904a_failed_build_restore.py 1)
HOLDS: yes (confirmed by the focused run in section 8)

CLAIM: the stale duration figure appears only at orchestrator.agent.md:134-135
RUN:   rg "15 minutes|15.19 minutes" CLAUDE.md .github docs/development/{engineering-principles,architect-standards}.md .claude/agents/claude-*.md
FOUND: orchestrator.agent.md:134, :135, :159 (:159 is the session-log trim task, unrelated)
HOLDS: yes
```

## 15. Prior Art and Blind Spots

- **Internal:** #1523 F-196 and F-197 (the commit-limit finding, adopted as corroboration); BF-981 D3 (kept, D2); BF-1006 slice 1 D1 and Considered (superseded on the count, D3); `docs/development/test-suite-optimization-plan.md` finding 1 (an earlier explanation, that one file sets the wall time; the 2026-11-28 manifests show the busiest worker's busy time as the sum of its files, so that explanation is not adopted here).
- **External:** skipped. This is a host-measured constant for ProbOS's own wrapper, and pytest-xdist's `-n auto` (one worker per CPU) is the opposite policy, not a fit for a commit-bound host. `docs/research/reference-projects.md` overdue rows: considered, deferred (judged on 2026-11-28; plumbing with no outside analogue).
- **Blind spots:**
  1. The speech orchestrator passes `--workers 16`. After merge, that needs a recorded reason; tell them, but do not change their commands.
  2. Other hosts (Linux, cloud) get 12 regardless of their cores; CLAUDE.md's Environment rule covers it, and such a caller records its own reason.
  3. If the suite's duration profile changes (for example its largest files are split), the right count may change. Remeasure then, and change the constant and the order together; the new test forces both to change at once.
  4. A red at 12 on G2's signature would be new evidence for G2; record it on #1876.
