# AD-1391 S3a (#1968): the full gate runs `process_timing` tests in a serial pass after its parallel run, when called with `--serial-process-timing`

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**Amended 2026-11-30 (decision A, section 16):** the serial pass is built behind a wrapper flag, `--serial-process-timing`, **off by default**. Without the flag the gate runs today's command and today's proof; the nightly (S4b) passes the flag. S3a2 leaves this batch for S4b's.

**Status:** ready to build. **Owning issue:** #1968 (AD-1391). Commit and PR text say `Refs #1968`, with no `Closes` or `Fixes`.
**Contract this continues:** the AD-1391 design (`logs/architect/inputs/ad1391-design-answer.md`, Q2 *Serial `process_timing` pass*, Q6 table row S3a and *Risk in S3a*), and the Architect's reading of the S1 probe on #1968 (comment 7280915042), which put S3a and S4 first.
**Base:** `3cd5095605afeaa9188f314a7d428f75b0b85784` (tree `64dc9d6b49cac26dfa02661e919dfdd418a12936`), the head of the S1 batch (S1a, S1b1, S1b2; not merged yet). The S1 batch touches none of this slice's code files (`git diff --stat 83d6261d 3cd50956`: only trackers, the ledger pair, `select_tests.py`, `selection_probe.py` and their tests), so the code pairs apply unchanged on `main` once S1 merges; only T-1 and T-2 anchor on S1b2's tracker text. Build S3a on `main` after the S1 batch merges. Blobs at the base:
- `scripts/run_test_gate.py` `062d5a5588230dc8ad71a9c05df8fe05a07124b6` (W-1 to W-22)
- `scripts/_gate_pytest_plugin.py` `2ae3f55bd17ecab7eb9ba485739d90edbae236fe` (G-1 to G-4)
- `tests/test_gate_timing.py` `f289bcf36f9192fcff56fced8228d11ca3085a7e` (K-1)
- `pyproject.toml` `c34ea91e8af8234bd5b108045537fa010506419a` (C-1)
- `tests/test_bf1030_process_timing_marker.py` `c1e99f63879c2f5c6651170098bfdf8ed1fdbbc7` (C-2)
- `docs/development/engineering-principles.md` `83aaf2954e79777b76c49b6c551f1530b1bd2244` (C-3)
- `PROGRESS.md` `010daff1ba0cc4988491efa7c2086b03f2e5cddf` (T-1)
- `DECISIONS.md` `42e37378200af647a62396ad8f75aace8c3e6aa1` (T-2)
- `tests/test_run_test_gate.py` `2c255183d9ffdb7437bfc8bf6bd4e3a127eb1221` (K-2)

**Number:** AD-1391 is #1968's own number. Nothing new is allocated.
**Dependencies:** none in code. BF-1030 (#1967, merged as #1983 and #1986) placed the marks and the guard.
**Slicing:** S3a is split. **S3a1 is this prompt** (the wrapper, its flag, the plugin, the proof, the tests). **S3a2** (`scripts/select_tests.py --gate-balance` reads the serial pass's evidence, section 2, *Readers*) is **not in this batch**: it joins S4b's batch, the first slice that produces serial evidence on a schedule. Until then only a gate run with the flag (the demo gate of section 8) leaves evidence `--gate-balance` misreads. **Batch:** S3a1 shares the batch `ad-1391-s3a-s4a` and its one broad gate with S4a (`prompts/ad-1391-s4-nightly-gate.md`; both are slices of AD-1391); S4a is built first, then S3a1 (section 3). The acceptance measurements (section 8) and any follow-up they trigger are not slices of S3a.
**Estimated tests:** one new file, `tests/test_ad1391_serial_pass.py`: 17 test functions, **42 collected cases**. Two existing tests change: K-1 (one line, `tests/test_gate_timing.py:362`) and K-2 (`tests/test_run_test_gate.py:3636-3654`, renamed `test_gate_result_ends_with_eight_trailing_optional_fields`: `GateResult` now ends with eight optional fields, the last `serial_pass`).
**Scope:** the canonical gate wrapper and its pytest plugin, the new test file, one pinned key set, the marker's description in three texts, one bullet in `PROGRESS.md`, three in `DECISIONS.md`, and the regenerated AD ledger pair. Nothing under `src/probos` changes, so the vessel needs no restart. CI (`.github/workflows/ci.yml`) does not change.
**Line endings:** the working copies of every edited file are CRLF (`git ls-files --eol`: `i/lf w/crlf`); the blocks below are LF, so match after normalising. Create the new test file with LF. All text is ASCII.

**Blast radius.** `scripts/run_test_gate.py` is the canonical gate: every broad gate in every worktree, the wave orchestrator's `verify` step (`scripts/wave-orchestrator.ps1:1128-1129`), and S4's nightly run it. `pyproject.toml`, `scripts/run_test_gate.py` and `scripts/_gate_*` are always-full paths (`scripts/select_tests.py:253,264,265`), so any later change to them runs the full suite. Every one of those callers runs without the new flag, so each keeps today's command and proof (section 2, *The flag*); only a caller that passes `--serial-process-timing` gets the serial pass. This batch's own broad gate runs the new wrapper without the flag, and one demo gate after it runs it with the flag, so the wrapper vouches for itself on both paths: section 8 lists the checks the orchestrator makes on both by hand.

---

## 1. Problem

BF-1030 (#1967) marked the tests whose verdict depends on the host's scheduler with `@pytest.mark.process_timing(reason=...)` (`pyproject.toml:201`). The marker "changes nothing in today's gates; AD-1391 (#1968) is to run these in a serial pass" (`pyproject.toml:201`, `tests/test_bf1030_process_timing_marker.py:4-5`, `docs/development/engineering-principles.md:53`). So today these tests still run inside the 12-worker parallel run, where a loaded host decides some of their verdicts.

**What carries the mark today** (`tests/test_bf1030_process_timing_marker.py:22-29`, the guard's `PLACED`; grep of the live tree agrees):

| File | Scope | Test functions | Reason (abridged) |
|---|---|---|---|
| `tests/test_bf893_process_tree.py:68` | module `pytestmark` | 25 (two parametrized x2 at `:992`, `:1040`: 27 nodes) | real process trees start, time out and are killed inside 3 s to 30 s deadlines |
| `tests/test_ad1198_cluster_gate.py:40` | module `pytestmark` (with `slow`, `heavy_fixture`) | 6 (`:124`, `:155`, `:196`, `:224`, `:244`, `:283`) | two real node processes exchange ZeroMQ forwards against 2 s and 10 s budgets |
| `tests/test_ad1246_long_run_promotion.py:469` | one function | 1 | the cancel kills the long child, the report is true |
| `tests/test_ad822b_hnsw_validation.py:121` | one function | 1 | the criterion 7 budget |
| `tests/test_bf874_dm_callsign_and_fail_closed.py:275`, `:290` | two functions | 2 (`:290` sits under the parametrize at `:283`) | the linearity bound (1.0 s) |

That is 5 files and at least 37 nodes (the `:283` parametrize adds an unknown number; the orchestrator's JUnit census counts 6 nodes in that file, 41 in all, and step 4 of section 3 counts them on the built tree). `test_ad1198_cluster_gate.py` is today's critical-path file, about 410 s on one worker (design, *Risk in S3a*).

**The gate today** (`scripts/run_test_gate.py`):
- `_build_full_command` (`:1178-1221`) runs `tests/` with `-n <workers>` (default 12, `:114`), `--dist=loadfile`, the gate plugin (`-p scripts._gate_pytest_plugin`), `--junitxml` and `-o addopts=` among the config overrides (`:92-99`). No `-m`.
- `main` (`:1934-2294`) holds `GateLock` (`:1993`) over admission, the materialized tree, preflight and one `pytest-full` phase (`:2064-2074`); then parses the JUnit report against the tracked test census (`:2077-2084`, census `:1224-1250`) and validates the collection (`:2108-2124`).
- The exactly-once proof is `_validate_collection_manifests` (`:1320-1465`): every worker collected the same node set, **no worker removed or added an item** (`:1376-1387`), executed sets are disjoint and their union equals the collection (`:1399-1426`), JUnit's count equals the collection (`:1427-1431`), no worker was lost (`:1434-1438`). It writes `<stem>.collection.json` with seven keys (`:1440-1448`), pinned at `tests/test_run_test_gate.py:3122-3130`.
- The receipt (`_write_success_receipt`, `:1802-1870`) has nine keys, pinned at `tests/test_run_test_gate.py:3104-3114`, with schema 1 and the `junit` and `collection` blocks each carrying a path, a sha256 and totals.

**The plugin** (`scripts/_gate_pytest_plugin.py`) records the collection before and after every other `pytest_collection_modifyitems` implementation (`:144-161`, a `tryfirst` wrapper; pytest's `-m` deselection is a plain implementation, `_pytest/mark/__init__.py:282`, so it runs inside). Each xdist worker writes `gwN.json` (`:314-341`); only gw0 adds `collected_nodeids` and `collected_files`; the controller writes `<stem>.failures.jsonl` and `<stem>.passed.jsonl` beside the worker directory (`:304-313`, `_write_beside` `:273-290`). At `-n 0` no worker exists, so no `gwN.json` is written (`:310-313`).

**CI** (`.github/workflows/ci.yml:81-87`) runs `pytest tests/ -n auto` in three shards with `scripts._ci_shard_pytest_plugin`, no `-m` and not the gate plugin; `python-tests` proves exactly-once across the shards (`ci.yml:144-145`). The marked tests run inside their shards. **S3a changes nothing there** (confirmed: section 11).

## 2. Solution

### The flag (decision A, 2026-11-30)

The serial pass costs about **+9 to +9.5 minutes per full gate** against the design's acceptance of 3 (section 16): the marked tests take a median 440 s of JUnit time per gate (535 to 569 s across the 12 latest), `test_ad1198_cluster_gate.py` alone about 389 s, and leaving the parallel run saves only about 46 s, because that run is throughput-bound. So the pass is built behind `--serial-process-timing` (`store_true`, **default off**):

- **Without the flag** (every per-change gate, the wave orchestrator's `verify`, every caller today): `main` builds today's command, with no `-m` and target `tests/` (pinned to the base's literal list, section 6). The proof applies today's rule exactly: no worker removed or added an item; the workers' `marked_nodeids` are not read by the proof. Any `<stem>-serial*` path beside the run's report is refused (exit 5). No serial artefact is written and nothing is merged. The manifest's `serial_pass` has the same keys with `ran: false`, `reason: "not requested"`, `nodes` and `files` naming the marked nodes (which ran in the parallel run, as today), `seconds`, `exit_code` and `junit_path` null and `failed_nodeids` `[]`. Worker files still gain `marked_nodeids` (K-1).
- **With the flag** (the nightly, S4b, including its `--now` runs; the demo gate of section 8): the two runs below.
- **S3b** decides its own use of the flag from a measurement; the Architect's default for S3b is off.

A per-change gate therefore keeps the host-load exposure of the marked tests it has today; the flake record shows it is small (5 of 183 recorded gates were decided by a marked node alone, about 0.7 min a gate on average), and the nightly runs them on an idle host.

### The two runs (with `--serial-process-timing`)

1. **Parallel run (`pytest-full`)**: today's command plus `-m "not process_timing"`, at the default 12 workers.
2. **Serial pass (`pytest-serial`)**: runs only if the parallel run exited 0 and left its JUnit report. It reads the marked node ids the parallel run's gw0 names, and runs `-m process_timing` over **only the files that hold them**, on **one xdist worker** (`-n 1`), with the host otherwise idle. It writes its artefacts beside the parallel run's under `<stem>-serial` (`.xml`, `.collection-workers/`, `.workers.jsonl`, and the plugin's `.failures.jsonl` and `.passed.jsonl`), and reuses the parallel run's bytecode cache.

The pytest exit code the manifest and receipt record is the parallel run's when nonzero, otherwise the serial pass's when that pass ran and returned (one that raised: property (e), section 10). A red parallel run skips the serial pass (decision 2).

### The partition proof (decision 2)

The plugin adds one key to every worker file: `marked_nodeids`, the sorted ids of the items that carry the marker, read from the items' own marks **before** any hook changes them (G-2). A worker file without the key (any file written before S3a, and every hand-built fixture in the existing tests) names none.

`_validate_collection_manifests` (still the only authority, still one entry point) takes a keyword `serial_process_timing` (default `False`, so every existing caller and test keeps today's rule), and `main` passes the flag.
- **Without the flag** it proves exactly today's rule: `marked` is empty (the workers' `marked_nodeids` are not read), so any removal or addition is refused with today's message, byte for byte (the removal named as the worker wrote it), and serial evidence handed to it is refused (`serial pass evidence was given but the serial pass was not requested`).
- **With the flag** it proves the following, with `marked` from gw0.
- **Parallel run.** `marked` is a subset of the collection; every worker names the same `marked`; every worker removed **exactly** `marked` (nothing more, nothing less) and added nothing, so its final set is the collection minus `marked`; the workers' executed sets are disjoint and their union equals that final set. With nothing marked this is exactly today's rule ("no worker removed or added an item").
- **Serial pass** (`_validate_serial_pass`). One worker file only (gw0). It collected exactly the parallel collection's nodes from the files that hold a marked node (same ids, count and digest); it names the same `marked`; it removed exactly the other nodes of those files, added nothing, and its final set and executed set both equal `marked`; its JUnit report counts `len(marked)`; its worker-exit log shows its worker going down cleanly.
- **Together.** The two executed sets are disjoint and their union is the collection; the **merged** JUnit report counts the collection (today's check, unchanged, now on the merged report). Evidence of a serial pass with nothing marked, or marked nodes without serial evidence, is refused.

A conftest hook that removes an unmarked node is refused exactly as today, with the same message head (`canonical gate forbids collection item changes: worker=gw0 removed=[...]`), so `tests/test_run_test_gate.py:1111-1162` still passes. A hook that marks a node after collection cannot hide it: `marked` is read before the hook runs, so the node shows up as an unaccounted removal.

**A marked node that is also sharded under CI** runs once, in its shard, as every node does there; the gate plugin and `-m` are not loaded in CI, and the shard proof (`scripts/ci_shards.py verify`) is unchanged.

### The receipt and its readers (decision 1)

**The receipt's keys, schema (1) and semantics do not change.** Without the flag every artefact is as today, except that worker files name `marked_nodeids` and the manifest carries `serial_pass` (`ran: false`). With the flag the serial pass is recorded so that every existing reader keeps reading the whole run from the paths it reads today:
- **JUnit.** The serial pass's suites are appended to `<stem>.xml` (atomic replace; `_merge_junit`). The receipt's `junit` block names that one report of the whole run, and its totals still equal `collection.totals.nodes`. The serial report stays beside it as raw evidence.
- **Collection artefact.** Same seven keys; `executed_nodeids` is the union of both runs; `worker_execution_counts` gains one key, `serial:gw0`, so the counts still sum to the collection. `collection.totals` is unchanged in meaning (`nodes` = the whole collection, `workers` = the parallel workers, `workers_lost` = 0).
- **Controller records.** `<stem>.failures.jsonl` and `<stem>.passed.jsonl` become the union of both runs' files (`_merge_controller_record`). When either run left none, or a line the plugin does not write for that kind, the run has none: the merged file is removed, never written partial. When the serial pass raises (an interruption or a fault), `main` removes both (`_discard_controller_records`) and re-raises; that removal is best-effort (property (d), section 10).
- **Manifest.** Gains one field, `serial_pass` (`GateResult`, defaulted, last): `{version: 1, marker, ran, reason, nodes, files, seconds, exit_code, junit_path, failed_nodeids}`, the same keys whether or not the pass ran. Its `reason` when it did not run is `not requested` (no flag), `no process_timing node was collected`, `the parallel run did not pass`, or `the serial pass did not complete` (the pass raised: an interruption or a fault; `ran` is false and `nodes` and `files` name the marked nodes; the exit codes are property (e)'s, section 10). The receipt's manifest hash covers it. `summary` becomes the parallel run's summary, then ` | serial pass: ` and the serial pass's summary; the console prints `SERIAL PASS: <n> process_timing node(s) in <f> file(s), exit <e>, <s>s` before the `Gate exit=` line.
- **Worker files.** Gain `marked_nodeids`; `schema_version` stays 1 (additive). The one pin of their key set (`tests/test_gate_timing.py:362`) is updated with its reason (K-1).

**Readers checked** (each read at the cited lines):

| Reader | Reads | After S3a |
|---|---|---|
| `scripts/wave-orchestrator.ps1:183-277` | receipt `schema_version`, label, status, tree; the three artefact hashes; `junit.totals` against the manifest's `junit_totals`; `collection.totals` against the manifest's; `workers_lost`; `run.temp_volume` | unchanged; all fields keep their meaning |
| `scripts/gate_flake_record.py:263-301` | manifest `tested_tree`, `preflight_only`, `selection`, `failed_nodeids`, `wrapper_exit_code`, `snapshot_before.head`, `label`, `started_at`, `command`; `<stem>.failures.jsonl` and `<stem>.passed.jsonl` via `with_suffix` | unchanged; the merged records cover the serial nodes; `command` is the parallel run's (`-n 12`) |
| `scripts/_gate_timing.py:654-734` (the wrapper's duration budget, `run_test_gate.py:1709-1772`) | the JUnit report and the parallel gw files | the merged report puts the serial nodes in the slow-test and slow-file lists; the critical path stays the parallel run's (the serial nodes are unattributed JUnit time, `_gate_timing.py:571-575`) |
| `scripts/gen_file_durations.py:104-121`, `:207-227` | the collection artefact's `collected_nodeids` and every collected node in the JUnit report | unchanged; needs the merged report (it refuses a collected node missing from JUnit) |
| `scripts/select_tests.py:1227` (`load_collection`) | `collected_nodeids` | unchanged |
| `scripts/select_tests.py:2128-2270` (`--gate-balance`, CLI only, `:2394`) | the artefact's counts and the parallel gw files, through `_gate_timing.evidence_problems` (`_gate_timing.py:395-445`) | **reports an evidence error for a gate run with the flag** (`serial:gw0` has no file in the parallel directory, and the serial nodes are executed by no parallel worker); a gate without the flag reads as today. A manual diagnostic with no automated consumer; **S3a2**, in S4b's batch (the first slice that runs the flag on a schedule), teaches it the serial directory. |
| `scripts/select_tests.py:12`, `scripts/_gate_timing.py:4`, `scripts/ci_shards.py:5` | text only | unchanged |
| `tests/test_run_test_gate.py:3104-3130` | the receipt and artefact key pins | unchanged and asserted again by the new real-run test |
| `tests/test_run_test_gate.py:3636-3654` | `GateResult`'s field order: the last seven fields optional, every earlier one required | K-2 renames it to eight and adds `serial_pass` (default `None`) |
| `tests/test_gate_timing.py:352-365` | the worker file key set | K-1 adds `marked_nodeids` |
| out-of-repository `validate_gate_receipt.py`, `check_bf1006_receipt.py` (named by the design) | the receipt | not read (outside this repository); the receipt they read keeps its keys and meanings, including `junit.totals.tests == collection.totals.nodes` |

**The schema number does not move:** no key is added, removed or redefined in the receipt or the artefact, and the worker file and manifest changes are additive.

### What a node failing in the serial pass is (fact 4)

- **No receipt** (the gate is red). Manifest: `wrapper_exit_code` and `pytest_exit_code` are the serial pass's exit (1); `failed_nodeids` lists the node (read from the merged `<stem>.failures.jsonl`); `flake_listed` as today; `serial_pass.ran` is true, `serial_pass.exit_code` is 1 and `serial_pass.failed_nodeids` lists it; `junit_totals` is the merged report's.
- **Flake record** (`scripts/gate_flake_record.py --check`): an ordinary failure of that node on that `tested_tree`. It pairs with a green run of the same tree whose merged `<stem>.passed.jsonl` lists the node. Nothing distinguishes it in the record itself; the Architect classifies, and a serial-pass flake (an idle host and still a fail-and-pass) points away from host load. Its file is in `serial_pass.files`.
- **Nightly (S4)**: a red night whose failing node is marked bisects that node's file serially first, as the design's bisect already does.

### Decisions on the design's details (deviations)

1. **`-n 1`, not `-n 0`.** The plugin writes worker files only from xdist workers (`_gate_pytest_plugin.py:310-313`), and the lost-worker check reads the controller's worker-exit log. One worker keeps both proofs unchanged; it costs one worker start.
2. **The serial pass does not share the parallel collection's digest.** It collects only the marked files, which is what avoids a second full collection (the design's aim). The proof compares it with the parallel collection restricted to those files instead.
3. **A red parallel run skips the serial pass.** The serial pass is routed by, and proven against, the parallel run's validated evidence, and a red gate is red either way. `serial_pass.nodes` and `.files` then name what was not run, and that run's JUnit census does not require the files of the unrun marked nodes, so a red gate's manifest keeps its JUnit totals and no misleading census error (the run has no receipt, so no evidence is weakened).
4. **A serial pass whose every node is skipped is refused** (`_parse_junit` requires one executed test, `run_test_gate.py:1544-1545`). Today all five files run on the Captain's Windows host. Recorded as a blind spot.

### Size and slicing (decision 4)

Measured on the candidate at review round 2 (`git diff --cached --numstat` over `054f9e0b`): 552 lines added and 16 deleted in the wrapper and plugin, 818 in the new test file, and 47 changed (added plus deleted) in ten other files: three existing test files, `pyproject.toml`, the standing order, the two trackers, the ledger pair and the flake record's `after_commit`. The draft estimated 330, 420 and 10 lines and one Builder milestone at the limit; the build took three Builder phases (the build, the hard stop's repair, review round 1's repair). The one reader that needs teaching, `--gate-balance`, lives in `scripts/select_tests.py`, which S1c and S3b also edit. With the flag off by default no per-change gate leaves serial evidence, so **S3a2** moves to S4b's batch: it lands with the first slice that produces that evidence on a schedule, and is drafted with it.

### What S3a leaves for S3b and S4 (decision 5)

- `_build_full_command` takes `marker_expression` and `targets` (defaults: none and `tests/`), so S3b's selected mode passes its selected files as targets. Whether a selected gate passes `--serial-process-timing` is S3b's decision, from a measurement (the Architect's default: off). `serial_pass` records only what ran: a selected receipt can claim no serial pass it did not run, because `ran`, `nodes` and `files` come from the run's own evidence, and `ran` is false without the flag.
- The nightly (S4b) spawns the wrapper full with `--serial-process-timing`, including its `--now` runs; it reads `failed_nodeids`, `serial_pass` and `tested_tree` from the manifest. S4b also changes the marker's three texts (C-1 to C-3) from "is to pass it" to "passes it" once it does.
- S3a does not add `selection`, a selected receipt or any reader refusal; those are S3b's.

**Heavier designs rejected:**
- *The serial pass always on* (the draft before decision A): about +9 to +9.5 minutes on every full gate for a host-load exposure the flake record puts at about 0.7 minutes a gate.
- *Rerunning a failed marked node serially instead* (option E of the consult): a pass decided by a retry weakens the gate's audit, so it is rejected.
- *A separate serial receipt or a schema-2 receipt*: breaks or duplicates every reader for no gain; the merged report and artefact carry the same evidence under the existing keys.
- *Teaching every reader the `-serial` paths* (flake record, durations, wave orchestrator): four changes instead of two merges, and each reader could drift.
- *`--dist=loadgroup` with `xdist_group` marks*: keeps the marked tests on one worker but runs it beside eleven others, so the host is still loaded ([xdist distribution docs](https://pytest-xdist.readthedocs.io/en/stable/distribution.html)).
- *A static scan for marked files before the parallel run*: duplicates pytest's mark resolution and can disagree with it; the plugin's record is pytest's own.
- *Running the serial pass while the parallel run's tail is still going*: reintroduces the load it exists to remove.

## 3. Operation order and commit

0. **Batch order.** S4a is built, reviewed and committed first; S3a1 is built on top of it. The two touch no common file except the trackers (`PROGRESS.md`, `DECISIONS.md`, the ledger pair), whose pairs anchor on S1b2's own lines, so each SEARCH still occurs once; if one does not, it is hard stop 1.
1. Apply section 5's pairs in order: G-1 to G-4, W-1 to W-22, then section 6's file, K-1, K-2, C-1 to C-3. Each SEARCH occurs exactly once at the base (section 13).
2. Run the focused command (section 6). All pass; `tests/test_ad1391_serial_pass.py` collects 42.
3. Run `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_run_test_gate.py tests/test_bf1006_gate_worker_exit_log.py -q -n 0 -p no:randomly` once more on its own if step 2 ran them inside a larger command and one failed, to separate a real failure from contention (hard-stop rule 2).
4. Count the marked nodes: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf893_process_tree.py tests/test_ad1198_cluster_gate.py tests/test_ad1246_long_run_promotion.py tests/test_ad822b_hnsw_validation.py tests/test_bf874_dm_callsign_and_fail_closed.py --collect-only -q -m process_timing -n 0 -p no:randomly`. Record the count for section 8's checks. Expected **41** (6 + 27 + 1 + 1 + 6: the orchestrator's JUnit census of the latest full gate counts 6 nodes in `test_bf874_dm_callsign_and_fail_closed.py`); a different count is reported, not a stop.
5. Run section 7's mutation campaign.
6. Apply T-1 and T-2, then regenerate the ledger pair (section 9).
7. Commit with explicit paths only (never `git add -A`): the two scripts, the new test file, `tests/test_gate_timing.py`, `tests/test_run_test_gate.py`, `pyproject.toml`, `tests/test_bf1030_process_timing_marker.py`, `docs/development/engineering-principles.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Run `git diff --cached --stat` first; stop on any unexpected file or one with more than 200 deletions. Message head: `AD-1391 S3a1: serial process_timing pass behind --serial-process-timing (Refs #1968)`.
8. **Orchestrator, not the Builder: the cross-slice check with S4a** (S4a's section 3, step 5, made concrete). Before the batch freezes, the orchestrator confirms, against S4a's `classify_manifest` and this prompt's W-14 and W-15, and records in the batch report:
   - a marked node failing in the serial pass leaves `pytest_exit_code` 1 and lists the node in `failed_nodeids` (the serial-red real-run test asserts both), so S4a reads that night as **red**;
   - a serial pass that pytest ends with exit 2 leaves `pytest_exit_code` 2, so S4a reads it as **red**; a wrapper interrupted during the serial pass records `interrupted: true` and exit 130 (with `serial_pass.reason` `the serial pass did not complete`, and the controller records as property (d) says), which S4a reads as **error**, as it does for the parallel run;
   - a proof refusal leaves `wrapper_exit_code` 5 with `pytest_exit_code` 0 and `failed_nodeids` `[]`, so S4a reads it as **error**;
   - `MANIFEST_FIELDS` stays a subset of `GateResult`'s fields (`serial_pass` is a new defaulted field, so S4a's fields test still passes), and neither S4a's admission texts (`LOCK_HELD_PREFIX`, `PYTEST_RUNNING_PREFIX`) nor `GateLock` changes.
   Any mismatch is a hard stop for the Architect.

**Hard stops** (report to the Architect, do not improvise):
- a SEARCH that does not occur exactly once;
- an existing test outside K-1 and K-2 that fails because of the change (the only intended existing-test changes are K-1 and K-2);
- a planted refusal case whose message comes from a rule other than the one its row names (section 6): the fixture breaks two premises, and the Architect fixes the fixture, not the validator;
- a real-run test with the flag in which the marked nodes ran in the parallel run, or the real-run test without it in which they did not (their `PYTEST_XDIST_WORKER_COUNT` assertion fails).

## 4. Builder: may and may not

**May:**
- reorder imports in the new test file, and rename local helpers in it;
- adjust a planted case's fixture data if it trips an earlier rule, after reporting it (hard stop 3 still applies to the decision);
- add a `# noqa` only where the repository's lint already requires one for the same pattern.

**May not:**
- change the receipt's keys or `_write_success_receipt`, the collection artefact's keys, `GateLock`, admission, preflight, the materialized tree, `_parse_junit`'s rules, or `DEFAULT_WORKERS`;
- edit `scripts/gate_flake_record.py`, `scripts/_gate_timing.py`, `scripts/select_tests.py` (S3a2), `scripts/gen_file_durations.py`, `scripts/wave-orchestrator.ps1`, `scripts/_ci_shard_pytest_plugin.py`, `scripts/ci_shards.py` or `.github/workflows/ci.yml`;
- add, remove or narrow any `process_timing` mark, or touch the guard's `PLACED` (section 8 owns the `test_ad1198` question);
- edit any existing test beyond K-1, K-2 and C-2 (a docstring);
- change `pyproject.toml` beyond the marker's description (the guard pins `addopts`, `test_bf1030_process_timing_marker.py:118`);
- rename `--serial-process-timing`, change its default (off), or add any other flag;
- run the batch's broad gate or the demo gate of section 8 (the orchestrator runs both);
- repair review round 1's findings 3 or 6 (carried as S3b-R1 and S4b-R3, section 16), or change the exception types of the shared evidence readers.

## 5. Implementation

### Section 1: the plugin records the marked nodes (`scripts/_gate_pytest_plugin.py`)

**G-1** (the marker and the record)

SEARCH:
```
_FINAL_NODES: tuple[str, ...] = ()
_EXECUTED_NODES: set[str] = set()
```
REPLACE:
```
_FINAL_NODES: tuple[str, ...] = ()
_EXECUTED_NODES: set[str] = set()
# AD-1391 S3a (#1968): the nodes that carry this marker, read from the items' own marks before any hook changes the
# items. Every worker file names them as ``marked_nodeids``. With --serial-process-timing the full gate deselects
# exactly these from its parallel run and runs them in its serial pass; without it (the default) they run in the
# parallel run and are only recorded. scripts/run_test_gate.py names the same marker.
_SERIAL_MARKER = "process_timing"
_MARKED_NODES: tuple[str, ...] = ()
```

**G-2** (read before the yield)

SEARCH:
```
    global _COLLECTION_FILES, _COLLECTION_NODES, _FINAL_NODES
    before = tuple(item.nodeid for item in items)
```
REPLACE:
```
    global _COLLECTION_FILES, _COLLECTION_NODES, _FINAL_NODES, _MARKED_NODES
    before = tuple(item.nodeid for item in items)
    marked = tuple(
        sorted(item.nodeid for item in items if item.get_closest_marker(_SERIAL_MARKER) is not None)
    )
```

**G-3** (kept with the other records after the yield)

SEARCH:
```
    _FINAL_NODES = tuple(sorted(after))
```
REPLACE:
```
    _FINAL_NODES = tuple(sorted(after))
    _MARKED_NODES = marked
```

**G-4** (every worker file names them)

SEARCH:
```
        "executed_nodeids": sorted(_EXECUTED_NODES),
    }
```
REPLACE:
```
        "executed_nodeids": sorted(_EXECUTED_NODES),
        "marked_nodeids": list(_MARKED_NODES),
    }
```

### Section 2: constants, evidence type and manifest field (`scripts/run_test_gate.py`)

**W-1**

SEARCH:
```
# .github/agents/orchestrator.agent.md governs any other count.
DEFAULT_WORKERS = 12
```
REPLACE:
```
# .github/agents/orchestrator.agent.md governs any other count.
DEFAULT_WORKERS = 12
# AD-1391 S3a (#1968): a test marked process_timing (BF-1030) has a verdict the host's scheduler decides. Called
# with --serial-process-timing (off by default; the AD-1391 nightly is to pass it), the full gate deselects those
# tests from its parallel run and runs them afterwards on one worker, with the host otherwise idle. Without the flag
# they run in the parallel run, as before. scripts/_gate_pytest_plugin.py names the same marker, and pyproject.toml
# registers it.
_SERIAL_MARKER = "process_timing"
_SERIAL_PHASE = "pytest-serial"
_PYTEST_PHASES = ("pytest-full", _SERIAL_PHASE)
# The collection artefact's count key for the serial pass's one worker, beside the parallel run's gw0..gwN-1.
_SERIAL_WORKER_KEY = "serial:gw0"
# Written to the gate log between the two runs, so the summary names each run's own pytest summary line.
_SERIAL_LOG_MARKER = "\n=== AD-1391 serial process_timing pass ===\n"
_SERIAL_NOT_REQUESTED = "not requested"
_SERIAL_NOTHING_MARKED = "no process_timing node was collected"
_SERIAL_PARALLEL_FAILED = "the parallel run did not pass"
# Set by main before the serial pass runs; kept in the manifest when the pass raises (an interruption or a fault).
_SERIAL_INCOMPLETE = "the serial pass did not complete"
```

**W-2**

SEARCH:
```
    # BF-1006 (#1870): workers the worker-exit log shows going down with an error; a validated run has 0.
    workers_lost: int


@dataclass(frozen=True)
class GateResult:
```
REPLACE:
```
    # BF-1006 (#1870): workers the worker-exit log shows going down with an error; a validated run has 0.
    workers_lost: int


@dataclass(frozen=True)
class SerialEvidence:
    """AD-1391 S3a (#1968): what the serial process_timing pass left for the partition proof."""

    collection_dir: Path
    worker_exit_log: Path
    junit_totals: JUnitTotals


@dataclass(frozen=True)
class GateResult:
```

**W-3**

SEARCH:
```
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    flake_listed: list[str] | None = None
```
REPLACE:
```
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    flake_listed: list[str] | None = None
    # AD-1391 S3a (#1968): the serial process_timing pass (_serial_block): whether it ran and why not, its nodes,
    # files, seconds, exit code, JUnit report and failed node ids. None when pytest never ran.
    serial_pass: dict[str, object] | None = None
```

### Section 3: the command takes a marker expression and targets (`scripts/run_test_gate.py`)

**W-4**

SEARCH:
```
def _build_full_command(
    *,
    repo_root: Path,
    junit_path: Path,
    workers: int,
    distribution: str,
) -> list[str]:
```
REPLACE:
```
def _build_full_command(
    *,
    repo_root: Path,
    junit_path: Path,
    workers: int,
    distribution: str,
    marker_expression: str | None = None,
    targets: Sequence[str] = ("tests/",),
) -> list[str]:
    """The pytest command of one gate run.

    AD-1391 S3a (#1968): ``marker_expression`` becomes pytest's ``-m`` (none by default) and ``targets`` the
    paths pytest collects (``tests/`` by default). With ``--serial-process-timing`` the full gate passes
    ``not process_timing`` for its parallel run, and ``process_timing`` with the files that hold the marked nodes
    for its serial pass; without it (the default) it passes neither, and the marked nodes run in the parallel run.
    """
```

**W-5**

SEARCH:
```
        bootstrap,
        "tests/",
        "-q",
        "-p",
        "scripts._gate_pytest_plugin",
        "-n",
        str(workers),
        f"--dist={distribution}",
        "--durations=50",
        f"--junitxml={junit_path}",
    ]
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command
```
REPLACE:
```
        bootstrap,
        *targets,
        "-q",
        "-p",
        "scripts._gate_pytest_plugin",
        "-n",
        str(workers),
        f"--dist={distribution}",
        "--durations=50",
        f"--junitxml={junit_path}",
    ]
    if marker_expression is not None:
        command.extend(("-m", marker_expression))
    for override in _PYTEST_CONFIG_OVERRIDES:
        command.extend(("-o", override))
    return command
```

### Section 4: the partition proof (`scripts/run_test_gate.py`)

**W-6** (two helpers, then the validator's signature and docstring)

SEARCH:
```
def _validate_collection_manifests(
    collection_dir: Path,
    artifact_path: Path,
    *,
    expected_workers: int,
    required_test_files: set[str],
    junit_totals: JUnitTotals,
    worker_exit_log: Path,
) -> CollectionTotals:
```
REPLACE:
```
def _marked_nodeids(payload: object) -> list[str]:
    """AD-1391 S3a (#1968): the process_timing node ids a worker file names, sorted and unique.

    A worker file written before S3a names none, which is the empty list: the validation then refuses any
    removal, as it did before. A value that is not a sorted list of unique strings is refused.
    """
    marked = payload.get("marked_nodeids", []) if isinstance(payload, dict) else None
    if (
        not isinstance(marked, list)
        or not all(isinstance(node, str) for node in marked)
        or marked != sorted(set(marked))
    ):
        raise RuntimeError("pytest process_timing evidence is invalid")
    return marked


def _validate_serial_pass(
    serial: SerialEvidence, *, collected: list[str], marked: list[str]
) -> list[str]:
    """AD-1391 S3a (#1968): prove the serial pass ran exactly the marked nodes, once each, on one worker.

    Its one worker must have collected exactly the nodes the parallel run collected from the files that hold
    a marked node, named the same marked set, deselected every other node, added none and executed each
    marked node; its JUnit report must count them, and its worker must have gone down cleanly. Returns the
    node ids it executed.
    """
    others = sorted(
        path.name
        for path in serial.collection_dir.glob("gw*.json")
        if path.name != "gw0.json"
    )
    if others:
        raise RuntimeError(f"serial pass evidence has unexpected workers: {others}")
    path = serial.collection_dir / "gw0.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise RuntimeError(
            f"serial pass collection evidence is unreadable: {path}: {exc}"
        ) from exc
    if (
        not isinstance(payload, dict)
        or payload.get("schema_version") != 1
        or payload.get("worker_id") != "gw0"
    ):
        raise RuntimeError(f"serial pass collection evidence has invalid schema: {path}")
    if payload.get("exitstatus") != 0:
        raise RuntimeError("serial pass worker gw0 exited nonzero")
    files = {node.split("::", 1)[0] for node in marked}
    expected = [node for node in collected if node.split("::", 1)[0] in files]
    if (
        payload.get("collected_nodeids") != expected
        or payload.get("collection_count") != len(expected)
        or payload.get("collection_sha256") != _node_digest(expected)
    ):
        raise RuntimeError("serial pass collected a different node set from the marked files")
    if _marked_nodeids(payload) != marked:
        raise RuntimeError("serial pass marked a different process_timing set")
    removed = payload.get("removed_nodeids") or []
    if (
        removed != sorted(set(expected) - set(marked))
        or payload.get("added_nodeids")
        or payload.get("final_count") != len(marked)
        or payload.get("final_sha256") != _node_digest(marked)
    ):
        raise RuntimeError("serial pass selected nodes other than the process_timing nodes")
    if payload.get("executed_nodeids") != marked:
        raise RuntimeError("serial pass execution does not match the process_timing nodes")
    if serial.junit_totals.tests != len(marked):
        raise RuntimeError(
            "serial pass JUnit total does not match the process_timing nodes: "
            f"junit={serial.junit_totals.tests} marked={len(marked)}"
        )
    if _count_lost_workers(serial.worker_exit_log, expected_workers=1):
        raise RuntimeError(
            f"serial pass lost its worker: see {serial.worker_exit_log.name}"
        )
    return list(marked)


def _validate_collection_manifests(
    collection_dir: Path,
    artifact_path: Path,
    *,
    expected_workers: int,
    required_test_files: set[str],
    junit_totals: JUnitTotals,
    worker_exit_log: Path,
    serial: SerialEvidence | None = None,
    serial_process_timing: bool = False,
) -> CollectionTotals:
    """Prove that every collected node ran exactly once, then write the collection artefact.

    AD-1391 S3a (#1968): without ``serial_process_timing`` (the wrapper's flag, off by default) the rule is
    the one before S3a: no worker removed or added an item, the workers' ``marked_nodeids`` are not read, and
    any ``serial`` evidence is refused. With it, the parallel run may deselect exactly the process_timing
    nodes its workers name; ``serial`` is then the evidence of the pass that ran them, and ``junit_totals``
    counts the whole run (the merged report). Any other removal or addition is refused, as before.
    """
```

**W-7** (the parallel run removes exactly the marked nodes)

SEARCH:
```
    collection_sha256 = _node_digest(collected)
    for worker_id, payload in manifests.items():
        if (
            payload.get("collection_count") != len(collected)
            or payload.get("collection_sha256") != collection_sha256
        ):
            raise RuntimeError(
                f"pytest worker {worker_id} collected a different node set"
            )
        removed = payload.get("removed_nodeids")
        added = payload.get("added_nodeids")
        if (
            payload.get("final_count") != len(collected)
            or payload.get("final_sha256") != collection_sha256
            or removed
            or added
        ):
            raise RuntimeError(
                "canonical gate forbids collection item changes: "
                f"worker={worker_id} removed={removed} added={added}"
            )
```
REPLACE:
```
    collection_sha256 = _node_digest(collected)
    # AD-1391 S3a (#1968): with the serial pass requested, the parallel run deselects exactly the process_timing
    # nodes its workers name. Without it nothing is deselected: the rule before S3a.
    marked = _marked_nodeids(primary) if serial_process_timing else []
    marked_set = set(marked)
    if not marked_set <= set(collected):
        raise RuntimeError(
            "pytest marked process_timing nodes outside its collection: "
            + ", ".join(sorted(marked_set - set(collected))[:8])
        )
    parallel_final = sorted(set(collected) - marked_set)
    parallel_sha256 = _node_digest(parallel_final)
    for worker_id, payload in manifests.items():
        if (
            payload.get("collection_count") != len(collected)
            or payload.get("collection_sha256") != collection_sha256
        ):
            raise RuntimeError(
                f"pytest worker {worker_id} collected a different node set"
            )
        if serial_process_timing and _marked_nodeids(payload) != marked:
            raise RuntimeError(
                f"pytest worker {worker_id} marked a different process_timing set"
            )
        removed = payload.get("removed_nodeids")
        added = payload.get("added_nodeids")
        if not serial_process_timing:
            # The rule before S3a, with its refusal text byte for byte (property (0)): no worker removed or added
            # an item, and the removal is named as the worker wrote it.
            if (
                payload.get("final_count") != len(collected)
                or payload.get("final_sha256") != collection_sha256
                or removed
                or added
            ):
                raise RuntimeError(
                    "canonical gate forbids collection item changes: "
                    f"worker={worker_id} removed={removed} added={added}"
                )
            continue
        removed = removed or []
        if not isinstance(removed, list) or not all(
            isinstance(node, str) for node in removed
        ):
            raise RuntimeError(f"pytest worker {worker_id} removal evidence is invalid")
        if (
            payload.get("final_count") != len(parallel_final)
            or payload.get("final_sha256") != parallel_sha256
            or sorted(removed) != marked
            or added
        ):
            raise RuntimeError(
                "canonical gate forbids collection item changes: "
                f"worker={worker_id} removed={sorted(set(removed) - marked_set)} "
                f"kept_marked={sorted(marked_set - set(removed))} added={added}"
            )
```

**W-8** (the two runs together)

SEARCH:
```
    collected_set = set(collected)
    if executed != collected_set:
        missing = sorted(collected_set - executed)
        unexpected = sorted(executed - collected_set)
        raise RuntimeError(
            "pytest execution does not match protected collection: "
            f"missing={missing[:8]} unexpected={unexpected[:8]}"
        )
```
REPLACE:
```
    expected_parallel = set(parallel_final)
    if executed != expected_parallel:
        missing = sorted(expected_parallel - executed)
        unexpected = sorted(executed - expected_parallel)
        raise RuntimeError(
            "pytest execution does not match protected collection: "
            f"missing={missing[:8]} unexpected={unexpected[:8]}"
        )
    serial_executed: list[str] = []
    if serial is not None and not serial_process_timing:
        raise RuntimeError(
            "serial pass evidence was given but the serial pass was not requested"
        )
    if serial is None and marked:
        raise RuntimeError(
            f"pytest deselected {len(marked)} process_timing node(s) "
            "but no serial pass evidence was given"
        )
    if serial is not None:
        if not marked:
            raise RuntimeError(
                "serial pass evidence was given but no node is marked process_timing"
            )
        serial_executed = _validate_serial_pass(
            serial, collected=collected, marked=marked
        )
        worker_counts[_SERIAL_WORKER_KEY] = len(serial_executed)
    # The partition: each collected node ran in exactly one of the two runs.
    if executed.intersection(serial_executed) or executed.union(serial_executed) != set(
        collected
    ):
        raise RuntimeError(
            "pytest execution across the parallel run and the serial pass is not exactly once"
        )
```

**W-9** (the artefact lists both runs)

SEARCH:
```
        "executed_nodeids": sorted(executed),
        "worker_execution_counts": worker_counts,
```
REPLACE:
```
        "executed_nodeids": sorted(executed.union(serial_executed)),
        "worker_execution_counts": worker_counts,
```

### Section 5: the serial pass, the merges and the summary (`scripts/run_test_gate.py`)

**W-10**

SEARCH:
```
_FAILURES_SUFFIX = ".failures.jsonl"
_FLAKE_RECORD = Path("docs") / "development" / "gate-flake-record.json"
```
REPLACE:
```
_FAILURES_SUFFIX = ".failures.jsonl"
# BF-1030 (#1967), S2b: and the nodes it saw pass to ``<stem>.passed.jsonl``. AD-1391 S3a merges the serial pass's
# two files into these (_merge_controller_record).
_PASSED_SUFFIX = ".passed.jsonl"
_FLAKE_RECORD = Path("docs") / "development" / "gate-flake-record.json"
```

**W-11** (new helpers, before `_load_gate_timing`)

SEARCH:
```
    return f"Flake record: {len(failed_nodeids)} failed, {count} listed in {_FLAKE_RECORD.as_posix()}: {names}\n"


def _load_gate_timing() -> ModuleType:
```
REPLACE:
```
    return f"Flake record: {len(failed_nodeids)} failed, {count} listed in {_FLAKE_RECORD.as_posix()}: {names}\n"


def _merge_junit(primary: Path, serial: Path) -> None:
    """AD-1391 S3a (#1968): append the serial pass's test suites to the parallel run's report, atomically.

    The receipt's ``junit`` block then names one report of the whole run, as before; the serial report stays
    beside it as raw evidence. Raises RuntimeError when either report is unreadable.
    """
    suites: list[ET.Element] = []
    for path in (primary, serial):
        try:
            root = ET.parse(path).getroot()
        except (ET.ParseError, OSError) as exc:
            raise RuntimeError(f"pytest JUnit report is unreadable: {path}: {exc}") from exc
        if _xml_tag(root) == "testsuite":
            suites.append(root)
        elif _xml_tag(root) == "testsuites":
            suites.extend(child for child in root if _xml_tag(child) == "testsuite")
        else:
            raise RuntimeError(f"pytest JUnit report has unexpected root: {root.tag}")
    merged = ET.Element("testsuites")
    merged.extend(suites)
    temporary = primary.with_name(f".{primary.name}.{uuid.uuid4().hex}.tmp")
    try:
        ET.ElementTree(merged).write(temporary, encoding="utf-8", xml_declaration=True)
        os.replace(temporary, primary)
    finally:
        temporary.unlink(missing_ok=True)


def _merge_controller_record(primary: Path, serial: Path) -> None:
    """AD-1391 S3a (#1968): make ``primary`` the controller record of the whole run, or remove it.

    The plugin writes one failures file and one passed file per pytest run, or none after a fault, which
    means "no record", never "nothing" (``_read_failed_nodeids``; ``gate_flake_record.read_passed``). With a
    serial pass the run's record is the union of both runs' lines, one per node id, sorted by node id and
    kept as the plugin rendered them. When either file is missing or holds a line the plugin does not write
    for its kind, the run has no record and ``primary`` is removed: a passed file (``primary`` ends in
    ``.passed.jsonl``) holds node-id strings, a failures file objects with exactly ``nodeid``, ``when`` and
    ``message``, all strings. Raises OSError only when it cannot write or remove ``primary``.
    """
    passed = primary.name.endswith(_PASSED_SUFFIX)
    lines: dict[str, str] = {}
    try:
        for path in (primary, serial):
            for line in path.read_text(encoding="utf-8").splitlines():
                value = json.loads(line)
                if passed:
                    nodeid = value if isinstance(value, str) else None
                elif (
                    isinstance(value, dict)
                    and set(value) == {"message", "nodeid", "when"}
                    and all(isinstance(field, str) for field in value.values())
                ):
                    nodeid = value["nodeid"]
                else:
                    nodeid = None
                if nodeid is None:
                    raise ValueError(f"not a controller record line: {path.name}")
                lines.setdefault(nodeid, line)
    except (OSError, ValueError, RecursionError):
        primary.unlink(missing_ok=True)
        return
    temporary = primary.with_name(f".{primary.name}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(
            "".join(lines[nodeid] + "\n" for nodeid in sorted(lines)), encoding="utf-8"
        )
        os.replace(temporary, primary)
    finally:
        temporary.unlink(missing_ok=True)


def _discard_controller_records(collection_dir: Path) -> None:
    """AD-1391 S3a (#1968): remove the run's controller records after a serial pass that did not complete.

    The parallel run's records alone are not the run's, and a merge may have been cut short, so the run has
    no record (property (d)). Called while an exception propagates, so an OSError here is swallowed: it must
    not replace that exception (an interruption stays an interruption), and the gate fails with no receipt
    either way.
    """
    for suffix in (_FAILURES_SUFFIX, _PASSED_SUFFIX):
        try:
            collection_dir.with_suffix(suffix).unlink(missing_ok=True)
        except OSError:
            pass


def _serial_block(
    *,
    ran: bool,
    reason: str | None,
    nodes: int | None = None,
    files: list[str] | None = None,
    seconds: float | None = None,
    exit_code: int | None = None,
    junit_path: str | None = None,
    failed_nodeids: list[str] | None = None,
) -> dict[str, object]:
    """AD-1391 S3a (#1968): the manifest's ``serial_pass`` block, with the same keys whether or not it ran."""
    return {
        "version": 1,
        "marker": _SERIAL_MARKER,
        "ran": ran,
        "reason": reason,
        "nodes": nodes,
        "files": files,
        "seconds": seconds,
        "exit_code": exit_code,
        "junit_path": junit_path,
        "failed_nodeids": failed_nodeids,
    }


def _stray_serial_evidence(junit_path: Path) -> str:
    """AD-1391 S3a (#1968): an error naming this run's ``<stem>-serial*`` paths; "" when there are none.

    Without --serial-process-timing no serial pass runs, so such a path beside the run's report was not made
    by this wrapper; the run refuses it rather than leave evidence a reader could take for a serial pass.
    The names are matched by prefix, not by glob, because a stem may hold glob characters. Raises OSError
    when the directory cannot be listed (the wrapper then fails closed, exit 5).
    """
    prefix = f"{junit_path.stem}-serial"
    stray = sorted(path.name for path in junit_path.parent.iterdir() if path.name.startswith(prefix))
    if not stray:
        return ""
    return (
        "serial pass evidence exists but the serial pass was not requested: "
        + ", ".join(stray[:8])
    )


def _routing_marked_nodeids(collection_dir: Path) -> list[str]:
    """AD-1391 S3a (#1968): the process_timing nodes the parallel run's gw0 names; [] when it names none.

    Routing only. ``_validate_collection_manifests`` refuses a run whose workers removed any node this list
    does not account for, so an unreadable file here can only skip a serial pass that the validation then
    refuses, never pass a run.
    """
    try:
        payload = json.loads((collection_dir / "gw0.json").read_text(encoding="utf-8"))
        return _marked_nodeids(payload)
    except (OSError, ValueError, RecursionError, RuntimeError):
        return []


def _run_serial_pass(
    *,
    marked: list[str],
    repo_root: Path,
    gate_root: Path,
    log: TextIO,
    junit_path: Path,
    collection_dir: Path,
    distribution: str,
    phases: list[PhaseResult],
) -> tuple[dict[str, object], SerialEvidence | None, int | None, str]:
    """AD-1391 S3a (#1968): run the marked nodes the parallel run deselected, on one worker, after it.

    Called once the parallel run exited 0 and left its JUnit report. ``marked`` only routes the run;
    ``_validate_collection_manifests`` proves the partition and refuses whatever the routing missed. The pass
    writes its artefacts beside the parallel run's under ``<stem>-serial``. Its JUnit report is appended to
    ``<stem>.xml`` and its controller records are merged into the parallel run's, so every reader of the
    parallel run's paths sees the whole run. Returns the manifest's ``serial_pass`` block, the evidence for
    the partition proof (None when the pass left no valid JUnit report), the pass's pytest exit code (None
    when nothing is marked) and an error text ("" when there is none).
    """
    if not marked:
        block = _serial_block(ran=False, reason=_SERIAL_NOTHING_MARKED, nodes=0, files=[])
        return block, None, None, ""
    files = sorted({node.split("::", 1)[0] for node in marked})
    # Names are built from the stem, never with with_suffix: the stem's timestamp holds a dot.
    serial_junit = junit_path.with_name(f"{junit_path.stem}-serial.xml")
    serial_dir = junit_path.with_name(f"{junit_path.stem}-serial.collection-workers")
    serial_log = junit_path.with_name(f"{junit_path.stem}-serial.workers.jsonl")
    serial_dir.mkdir(parents=True, exist_ok=False)
    env = _pytest_subprocess_env(gate_root, serial_dir, worker_exit_log=serial_log)
    # The parallel run compiled this tree with this interpreter: its bytecode cache serves the pass too.
    env["PYTHONPYCACHEPREFIX"] = str((collection_dir / "pycache").resolve())
    command = _build_full_command(
        repo_root=gate_root,
        junit_path=serial_junit,
        workers=1,
        distribution=distribution,
        marker_expression=_SERIAL_MARKER,
        targets=files,
    )
    log.write(_SERIAL_LOG_MARKER)
    log.flush()
    exit_code = _execute_phase(
        PhaseSpec(_SERIAL_PHASE, command),
        cwd=gate_root,
        log=log,
        env=env,
        results=phases,
    )
    evidence: SerialEvidence | None = None
    error = ""
    if serial_junit.exists():
        try:
            totals = _parse_junit(serial_junit)
            _merge_junit(junit_path, serial_junit)
        except RuntimeError as exc:
            error = f"serial process_timing pass: {exc}"
        else:
            evidence = SerialEvidence(
                collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=totals
            )
    elif exit_code == 0:
        error = "serial process_timing pass exited 0 without creating its JUnit report"
    _merge_controller_record(
        collection_dir.with_suffix(_FAILURES_SUFFIX), serial_dir.with_suffix(_FAILURES_SUFFIX)
    )
    _merge_controller_record(
        collection_dir.with_suffix(_PASSED_SUFFIX), serial_dir.with_suffix(_PASSED_SUFFIX)
    )
    block = _serial_block(
        ran=True,
        reason=None,
        nodes=len(marked),
        files=files,
        seconds=phases[-1].elapsed_seconds,
        exit_code=exit_code,
        junit_path=str(serial_junit.relative_to(repo_root)),
        failed_nodeids=_read_failed_nodeids(serial_dir.with_suffix(_FAILURES_SUFFIX)),
    )
    return block, evidence, exit_code, error


def _gate_summary(log_text: str) -> str:
    """The parallel run's pytest summary, then `` | serial pass: `` and the serial pass's when one ran."""
    parallel, marker, serial = log_text.partition(_SERIAL_LOG_MARKER)
    summary = _extract_summary(parallel)
    if marker:
        summary = f"{summary} | serial pass: {_extract_summary(serial)}"
    return summary


def _serial_pass_line(block: dict[str, object]) -> str:
    """The one console line for a serial pass that ran."""
    files = block.get("files")
    seconds = block.get("seconds")
    spent = f"{seconds:.1f}s" if isinstance(seconds, (int, float)) else "unknown time"
    return (
        f"SERIAL PASS: {block.get('nodes')} process_timing node(s) in "
        f"{len(files) if isinstance(files, list) else 0} file(s), "
        f"exit {block.get('exit_code')}, {spent}\n"
    )


def _load_gate_timing() -> ModuleType:
```

### Section 6: `main` runs the two runs (`scripts/run_test_gate.py`)

**W-12** (state)

SEARCH:
```
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None

    try:
```
REPLACE:
```
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    serial_pass: dict[str, object] | None = None
    serial_evidence: SerialEvidence | None = None
    serial_error = ""

    try:
```

**W-13** (with the flag, the parallel run deselects the marked nodes; without it, today's command)

SEARCH:
```
                                workers=args.workers,
                                distribution=args.dist,
                            )
```
REPLACE:
```
                                workers=args.workers,
                                distribution=args.dist,
                                marker_expression=(
                                    f"not {_SERIAL_MARKER}"
                                    if args.serial_process_timing
                                    else None
                                ),
                            )
```

**W-14** (the serial pass, then the JUnit census of what ran)

SEARCH:
```
                            wrapper_exit_code = pytest_exit_code
                            failed_nodeids = _read_failed_nodeids(failures_path)
                            if junit_path.exists():
                                try:
                                    junit_totals = _parse_junit(
                                        junit_path,
                                        required_test_files=_tracked_test_census(
                                            gate_root
                                        ),
                                    )
```
REPLACE:
```
                            wrapper_exit_code = pytest_exit_code
                            # AD-1391 S3a (#1968): without --serial-process-timing the marked nodes ran in
                            # the parallel run, as before, and are only recorded. With it they run on one
                            # worker once the parallel run has passed; a red parallel run leaves them unrun,
                            # so the JUnit census of that (already red) run does not require their files.
                            serial_marked = _routing_marked_nodeids(collection_dir)
                            serial_files = sorted(
                                {node.split("::", 1)[0] for node in serial_marked}
                            )
                            unrun_marked_files: set[str] = set()
                            if not args.serial_process_timing:
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_NOT_REQUESTED,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                    failed_nodeids=[],
                                )
                                serial_error = _stray_serial_evidence(junit_path)
                            elif pytest_exit_code == 0 and junit_path.exists():
                                # A serial pass that raises (an interruption, a fault) leaves this block and no
                                # controller record: the parallel run's records alone are not the run's.
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_INCOMPLETE,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                )
                                try:
                                    (
                                        serial_pass,
                                        serial_evidence,
                                        serial_exit_code,
                                        serial_error,
                                    ) = _run_serial_pass(
                                        marked=serial_marked,
                                        repo_root=repo_root,
                                        gate_root=gate_root,
                                        log=log,
                                        junit_path=junit_path,
                                        collection_dir=collection_dir,
                                        distribution=args.dist,
                                        phases=phases,
                                    )
                                except BaseException:
                                    _discard_controller_records(collection_dir)
                                    raise
                                if serial_exit_code is not None:
                                    pytest_exit_code = serial_exit_code
                                    wrapper_exit_code = serial_exit_code
                            else:
                                unrun_marked_files = set(serial_files)
                                serial_pass = _serial_block(
                                    ran=False,
                                    reason=_SERIAL_PARALLEL_FAILED,
                                    nodes=len(serial_marked),
                                    files=serial_files,
                                )
                            failed_nodeids = _read_failed_nodeids(failures_path)
                            if junit_path.exists():
                                try:
                                    junit_totals = _parse_junit(
                                        junit_path,
                                        required_test_files=_tracked_test_census(
                                            gate_root
                                        )
                                        - unrun_marked_files,
                                    )
```

**W-15** (the proof receives the flag and the serial evidence; a serial-pass error, or stray serial evidence without the flag, stops a receipt)

SEARCH:
```
                                            junit_totals=junit_totals,
                                            worker_exit_log=worker_exit_log_path,
                                        )
                                    )
                                except RuntimeError as exc:
                                    error = str(exc)
                                    wrapper_exit_code = 5
                    finally:
```
REPLACE:
```
                                            junit_totals=junit_totals,
                                            worker_exit_log=worker_exit_log_path,
                                            serial=serial_evidence,
                                            serial_process_timing=args.serial_process_timing,
                                        )
                                    )
                                except RuntimeError as exc:
                                    error = str(exc)
                                    wrapper_exit_code = 5
                            if serial_error:
                                error = f"{error} | {serial_error}" if error else serial_error
                                if wrapper_exit_code == 0:
                                    wrapper_exit_code = 5
                    finally:
```

**W-16, W-17, W-18** (an error or interruption in either pytest phase is a pytest exit code)

SEARCH:
```
            if phases and phases[-1].name == "pytest-full":
```
REPLACE:
```
            if phases and phases[-1].name in _PYTEST_PHASES:
```

SEARCH:
```
    except KeyboardInterrupt:
        if phases:
            if phases[-1].name == "pytest-full":
```
REPLACE:
```
    except KeyboardInterrupt:
        if phases:
            if phases[-1].name in _PYTEST_PHASES:
```

SEARCH:
```
    except Exception as exc:
        if phases:
            if phases[-1].name == "pytest-full":
```
REPLACE:
```
    except Exception as exc:
        if phases:
            if phases[-1].name in _PYTEST_PHASES:
```

**W-19** (the summary names both runs)

SEARCH:
```
            summary=_extract_summary(log_text),
```
REPLACE:
```
            summary=_gate_summary(log_text),
```

**W-20** (the manifest records the pass)

SEARCH:
```
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
        )
        _write_manifest(manifest_path, result)
```
REPLACE:
```
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
            serial_pass=serial_pass,
        )
        _write_manifest(manifest_path, result)
```

**W-21** (the console reports its seconds)

SEARCH:
```
            _write_console(_duration_budget_line(duration_budget))
```
REPLACE:
```
            _write_console(_duration_budget_line(duration_budget))
        if serial_pass is not None and serial_pass.get("ran"):
            _write_console(_serial_pass_line(serial_pass))
```

**W-22** (the flag, off by default; decision A)

SEARCH:
```
    parser.add_argument(
        "--dist", choices=("loadfile", "loadscope", "worksteal"), default="loadfile"
    )
    return parser.parse_args(arguments)
```
REPLACE:
```
    parser.add_argument(
        "--dist", choices=("loadfile", "loadscope", "worksteal"), default="loadfile"
    )
    parser.add_argument(
        "--serial-process-timing",
        action="store_true",
        help=(
            "AD-1391 S3a: deselect the process_timing tests from the parallel run and run them "
            "afterwards on one worker (off by default; the AD-1391 nightly is to pass it)"
        ),
    )
    return parser.parse_args(arguments)
```

## 6. Tests (named) and the focused command

### Section 7: the new test file (`tests/test_ad1391_serial_pass.py`, new, LF)

```python
"""AD-1391 S3a (#1968): the full gate runs process_timing tests in a serial pass after its parallel run, when called
with --serial-process-timing.

Without the flag (the default) the gate runs today's command and today's proof, and the marked nodes run in the
parallel run. With it, the parallel run deselects the marked nodes (``-m "not process_timing"``); the serial pass
runs only them, on one worker, over the files that hold them. The partition proof requires every collected node to run exactly once across
the two runs, and the success receipt keeps its keys: its JUnit report and collection artefact describe the whole
run. The real-run tests drive scripts/run_test_gate.py over a planted repository, as tests/test_run_test_gate.py
does; the proof tests hand the validator planted worker files, each broken in exactly one way.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "run_test_gate.py"
PLUGIN = REPO_ROOT / "scripts" / "_gate_pytest_plugin.py"
# The success receipt's and the collection artefact's keys as tests/test_run_test_gate.py pins them
# (_RECEIPT_KEYS, _COLLECTION_ARTIFACT_KEYS): the serial pass changes neither.
RECEIPT_KEYS = {"schema_version", "label", "finished_at", "status", "tree", "manifest", "junit", "collection", "run"}
COLLECTION_ARTIFACT_KEYS = {
    "schema_version",
    "collection_count",
    "collection_sha256",
    "collected_nodeids",
    "collected_files",
    "executed_nodeids",
    "worker_execution_counts",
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
    return _load("ad1391_run_test_gate", SCRIPT)


# ---------------------------------------------------------------------------
# Real runs of the wrapper over a planted repository
# ---------------------------------------------------------------------------

PYPROJECT = '[tool.pytest.ini_options]\nmarkers = ["process_timing(reason): planted for AD-1391 S3a"]\n'
PLAIN = {"tests/test_plain.py": "def test_plain_one():\n    assert True\n\n\ndef test_plain_two():\n    assert True\n"}
PLAIN_RED = {
    "tests/test_plain.py": "def test_plain_one():\n    assert True\n\n\ndef test_plain_two():\n    assert False, 'planted'\n"
}
# A marked test asserts that it runs on the serial pass's one worker: the parallel run has two.
TIMED = {
    "tests/test_timed.py": (
        "import os\n\nimport pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
# Without the flag the same marked test runs in the parallel run, on one of its two workers.
TIMED_PARALLEL = {
    "tests/test_timed.py": (
        "import os\n\nimport pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '2'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
TIMED_RED = {
    "tests/test_timed.py": (
        "import pytest\n\n\n"
        "@pytest.mark.process_timing(reason='a planted bound')\n"
        "def test_timed_marked():\n    assert False, 'planted'\n\n\n"
        "def test_timed_plain():\n    assert True\n"
    )
}
WHOLE = {
    "tests/test_whole.py": (
        "import os\n\nimport pytest\n\n"
        "pytestmark = pytest.mark.process_timing(reason='a planted module bound')\n\n\n"
        "def test_whole_one():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n\n\n"
        "def test_whole_two():\n    assert os.environ['PYTEST_XDIST_WORKER_COUNT'] == '1'\n"
    )
}
ALL_NODES = [
    "tests/test_plain.py::test_plain_one",
    "tests/test_plain.py::test_plain_two",
    "tests/test_timed.py::test_timed_marked",
    "tests/test_timed.py::test_timed_plain",
    "tests/test_whole.py::test_whole_one",
    "tests/test_whole.py::test_whole_two",
]
MARKED_FILES = ["tests/test_timed.py", "tests/test_whole.py"]


def _git(repo: Path, *arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=repo, check=True, capture_output=True)


def _planted_repo(tmp_path: Path, *bodies: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    for directory in ("scripts", "src/probos", "tests"):
        (repo / directory).mkdir(parents=True)
    files = {
        ".gitignore": "/logs/\n__pycache__/\n*.py[cod]\n",
        "pyproject.toml": PYPROJECT,
        "src/probos/__init__.py": "ORIGIN = 'ad1391-serial-pass'\n",
    }
    for body in bodies:
        files.update(body)
    for relative, text in files.items():
        (repo / relative).write_text(text, encoding="utf-8")
    copied = ["scripts/_gate_pytest_plugin.py", "scripts/_gate_process_supervisor.py"]
    for relative in copied:
        shutil.copy2(REPO_ROOT / relative, repo / relative)
    _git(repo, "init", "-q")
    _git(repo, "add", "--", *files, *copied)
    _git(
        repo,
        "-c",
        "user.name=ProbOS Tests",
        "-c",
        "user.email=tests@probos.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-q",
        "-m",
        "serial pass fixture",
    )
    return repo


def _run_gate(
    gate: ModuleType, repo: Path, monkeypatch: pytest.MonkeyPatch, label: str, *, serial: bool
) -> tuple[int, Path, Path, dict[str, Any]]:
    """Run the full gate at two workers, with or without the flag: exit code, receipt path, manifest path, manifest."""
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    receipt = repo / "logs" / "gates" / f"{label}.receipt.json"
    flags = ["--serial-process-timing"] if serial else []
    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "2", "--label", label, "--receipt", str(receipt), *flags]
    )
    manifests = [
        path
        for path in (repo / "logs" / "gates").glob("*.json")
        if not path.name.endswith((".receipt.json", ".collection.json"))
    ]
    assert len(manifests) == 1, "the serial pass adds no file a manifest reader would take for a manifest"
    return exit_code, receipt, manifests[0], json.loads(manifests[0].read_text(encoding="utf-8"))


def _flag(command: list[str], name: str) -> str:
    return command[command.index(name) + 1]


def _lines(path: Path) -> list[Any]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _serial_paths(manifest_path: Path) -> list[str]:
    """The run's own ``<stem>-serial*`` names, matched by prefix on the run's stem as the wrapper matches them
    (``_stray_serial_evidence``). A label may itself hold ``-serial``, so a glob would match the run's every file."""
    stem = manifest_path.name[: -len(".json")]
    return sorted(path.name for path in manifest_path.parent.iterdir() if path.name.startswith(f"{stem}-serial"))


def _not_run(reason: str, nodes: int, files: list[str]) -> dict[str, Any]:
    return {
        "version": 1,
        "marker": "process_timing",
        "ran": False,
        "reason": reason,
        "nodes": nodes,
        "files": files,
        "seconds": None,
        "exit_code": None,
        "junit_path": None,
        "failed_nodeids": None,
    }


def test_the_serial_pass_runs_the_marked_nodes_once_on_one_worker_after_the_parallel_run(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-green", serial=True)
    console = capsys.readouterr().out

    assert exit_code == 0, manifest["error"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == RECEIPT_KEYS and receipt["schema_version"] == 1
    assert receipt["junit"]["totals"]["tests"] == receipt["collection"]["totals"]["nodes"] == 6
    assert receipt["collection"]["totals"]["workers"] == 2
    assert receipt["manifest"]["sha256"] == gate._sha256_file(manifest_path)
    assert gate._parse_junit(repo / receipt["junit"]["path"]).tests == 6, "the receipt's report is the whole run"
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection) == COLLECTION_ARTIFACT_KEYS
    assert collection["executed_nodeids"] == collection["collected_nodeids"] == ALL_NODES
    counts = collection["worker_execution_counts"]
    assert counts["serial:gw0"] == 3 and sum(counts.values()) == 6

    serial = manifest["serial_pass"]
    assert {key: serial[key] for key in ("version", "marker", "ran", "reason", "nodes", "files", "exit_code")} == {
        "version": 1,
        "marker": "process_timing",
        "ran": True,
        "reason": None,
        "nodes": 3,
        "files": MARKED_FILES,
        "exit_code": 0,
    }
    assert serial["failed_nodeids"] == [] and serial["seconds"] > 0
    assert serial["junit_path"].replace("\\", "/").endswith("-serial.xml")
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full", "pytest-serial"]
    parallel, serial_command = manifest["phases"][1]["command"], manifest["phases"][2]["command"]
    assert parallel[4] == "tests/" and _flag(parallel, "-m") == "not process_timing" and _flag(parallel, "-n") == "2"
    assert serial_command[4:6] == MARKED_FILES and "tests/" not in serial_command
    assert _flag(serial_command, "-m") == "process_timing" and _flag(serial_command, "-n") == "1"

    stem = manifest_path.name[: -len(".json")]
    assert f"{stem}-serial.xml" in _serial_paths(manifest_path), "the prefix match sees the serial pass's own files"
    assert _lines(manifest_path.with_name(f"{stem}.passed.jsonl")) == ALL_NODES, "the record covers both runs"
    assert manifest_path.with_name(f"{stem}.failures.jsonl").read_text(encoding="utf-8") == ""
    assert manifest["failed_nodeids"] == []
    assert " | serial pass: 3 passed" in manifest["summary"]
    assert "SERIAL PASS: 3 process_timing node(s) in 2 file(s), exit 0," in console


def test_a_marked_node_that_fails_in_the_serial_pass_fails_the_gate_and_is_recorded(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED_RED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-red", serial=True)

    failing = ["tests/test_timed.py::test_timed_marked"]
    assert exit_code == 1 and not receipt_path.exists()
    assert manifest["pytest_exit_code"] == 1 and manifest["wrapper_exit_code"] == 1
    assert manifest["failed_nodeids"] == failing
    assert manifest["serial_pass"]["ran"] is True and manifest["serial_pass"]["exit_code"] == 1
    assert manifest["serial_pass"]["failed_nodeids"] == failing
    assert manifest["junit_totals"]["tests"] == 6 and manifest["junit_totals"]["failures"] == 1
    stem = manifest_path.name[: -len(".json")]
    assert [record["nodeid"] for record in _lines(manifest_path.with_name(f"{stem}.failures.jsonl"))] == failing


def test_a_red_parallel_run_skips_the_serial_pass_and_names_what_it_did_not_run(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN_RED, TIMED, WHOLE)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "parallel-red", serial=True)

    assert exit_code == 1 and not receipt_path.exists()
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    assert manifest["serial_pass"] == _not_run("the parallel run did not pass", 3, MARKED_FILES)
    assert manifest["failed_nodeids"] == ["tests/test_plain.py::test_plain_two"]
    assert manifest["junit_totals"]["tests"] == 3, "the red run keeps its JUnit totals"
    assert "omitted" not in manifest["error"]
    assert _serial_paths(manifest_path) == []


def test_a_run_with_no_marked_node_has_no_serial_pass(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN)

    exit_code, receipt_path, _manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "nothing-marked", serial=True
    )

    assert exit_code == 0, manifest["error"]
    assert manifest["serial_pass"] == _not_run("no process_timing node was collected", 0, [])
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection["worker_execution_counts"]) == {"gw0", "gw1"}
    assert "serial pass" not in manifest["summary"]


def test_without_the_flag_the_gate_runs_todays_command_and_no_serial_pass(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _planted_repo(tmp_path, PLAIN, TIMED_PARALLEL)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-off", serial=False)
    console = capsys.readouterr().out

    assert exit_code == 0, manifest["error"]
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert set(receipt) == RECEIPT_KEYS and receipt["schema_version"] == 1
    assert receipt["junit"]["totals"]["tests"] == receipt["collection"]["totals"]["nodes"] == 4
    assert manifest["command"][4] == "tests/" and "-m" not in manifest["command"], "today's command"
    assert [phase["name"] for phase in manifest["phases"]] == ["preflight", "pytest-full"]
    assert manifest["serial_pass"] == {
        **_not_run("not requested", 1, ["tests/test_timed.py"]),
        "failed_nodeids": [],
    }
    stem = manifest_path.name[: -len(".json")]
    gw0 = json.loads((manifest_path.with_name(f"{stem}.collection-workers") / "gw0.json").read_text(encoding="utf-8"))
    assert gw0["marked_nodeids"] == ["tests/test_timed.py::test_timed_marked"] and gw0["removed_nodeids"] == []
    collection = json.loads((repo / receipt["collection"]["path"]).read_text(encoding="utf-8"))
    assert set(collection["worker_execution_counts"]) == {"gw0", "gw1"}
    assert _serial_paths(manifest_path) == [], "no serial artefact without the flag"
    assert "serial pass" not in manifest["summary"] and "SERIAL PASS" not in console


def test_without_the_flag_serial_evidence_beside_the_run_is_refused(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _planted_repo(tmp_path, PLAIN)
    real_execute = gate._execute_phase

    def execute_then_plant(spec: Any, **kwargs: Any) -> int:
        exit_code = real_execute(spec, **kwargs)
        if spec.name == "pytest-full":
            junit = Path(next(part for part in spec.command if part.startswith("--junitxml="))[len("--junitxml=") :])
            junit.with_name(f"{junit.stem}-serial.xml").write_text("<testsuites />", encoding="utf-8")
        return exit_code

    monkeypatch.setattr(gate, "_execute_phase", execute_then_plant)

    exit_code, receipt_path, _manifest_path, manifest = _run_gate(gate, repo, monkeypatch, "serial-stray", serial=False)

    assert exit_code == 5 and not receipt_path.exists()
    assert manifest["pytest_exit_code"] == 0 and manifest["failed_nodeids"] == []
    assert "serial pass evidence exists but the serial pass was not requested" in manifest["error"]
    assert "-serial.xml" in manifest["error"]


@pytest.mark.parametrize(
    ("raised", "wrapper_exit", "phase_exit"),
    [(KeyboardInterrupt, 130, 130), (OSError, 5, 5)],
    ids=["interrupted", "faulted"],
)
def test_a_serial_pass_that_raises_leaves_its_block_and_no_controller_record(
    gate: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    raised: type[BaseException],
    wrapper_exit: int,
    phase_exit: int,
) -> None:
    # Review round 1, finding 1: the serial pass runs to its end, then the exception arrives through the real
    # phase recorder (_execute_phase records the phase with exit 130 or 5 and re-raises).
    repo = _planted_repo(tmp_path, PLAIN, TIMED, WHOLE)
    real_run = gate._run_streaming_command

    def run_then_raise(command: list[str], **kwargs: Any) -> int:
        exit_code = real_run(command, **kwargs)
        if any(part.startswith("--junitxml=") and part.endswith("-serial.xml") for part in command):
            raise raised("planted")
        return exit_code

    monkeypatch.setattr(gate, "_run_streaming_command", run_then_raise)

    exit_code, receipt_path, manifest_path, manifest = _run_gate(
        gate, repo, monkeypatch, "serial-raised", serial=True
    )

    assert exit_code == wrapper_exit and not receipt_path.exists()
    assert manifest["interrupted"] is (raised is KeyboardInterrupt)
    assert manifest["pytest_exit_code"] == phase_exit
    assert [(phase["name"], phase["exit_code"]) for phase in manifest["phases"]] == [
        ("preflight", 0),
        ("pytest-full", 0),
        ("pytest-serial", phase_exit),
    ]
    assert manifest["serial_pass"] == _not_run("the serial pass did not complete", 3, MARKED_FILES)
    stem = manifest_path.name[: -len(".json")]
    for suffix in (".passed.jsonl", ".failures.jsonl"):
        record = manifest_path.with_name(f"{stem}{suffix}")
        assert not record.exists(), "the parallel run's record alone is not the run's"
    assert _lines(manifest_path.with_name(f"{stem}-serial.passed.jsonl")) == [
        "tests/test_timed.py::test_timed_marked",
        "tests/test_whole.py::test_whole_one",
        "tests/test_whole.py::test_whole_two",
    ], "the serial pass ran to its end before the exception"


# ---------------------------------------------------------------------------
# The partition proof, on planted worker files
# ---------------------------------------------------------------------------

A1 = "tests/test_a.py::test_1"
A2 = "tests/test_a.py::test_2"
B3 = "tests/test_b.py::test_3"
C4 = "tests/test_c.py::test_4"
COLLECTED = [A1, A2, B3, C4]
MARKED = [A2, B3]


def _write_worker(
    gate: ModuleType,
    directory: Path,
    worker_id: str,
    *,
    collected: list[str],
    final: list[str],
    executed: list[str],
    marked: list[str],
) -> None:
    """A worker file as scripts/_gate_pytest_plugin.py writes it."""
    directory.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "schema_version": 1,
        "worker_id": worker_id,
        "exitstatus": 0,
        "collection_count": len(collected),
        "collection_sha256": gate._node_digest(collected),
        "final_count": len(final),
        "final_sha256": gate._node_digest(sorted(final)),
        "removed_nodeids": sorted(set(collected) - set(final)),
        "added_nodeids": sorted(set(final) - set(collected)),
        "executed_nodeids": sorted(executed),
        "marked_nodeids": marked,
    }
    if worker_id == "gw0":
        payload["collected_nodeids"] = collected
        payload["collected_files"] = sorted({node.split("::", 1)[0] for node in collected})
    (directory / f"{worker_id}.json").write_text(json.dumps(payload), encoding="utf-8")


def _exit_log(path: Path, *workers: str, error: str | None = None) -> Path:
    path.write_text(
        "".join(json.dumps({"event": "down", "worker": worker, "error": error}) + "\n" for worker in workers),
        encoding="utf-8",
    )
    return path


def _spec() -> dict[str, Any]:
    """A valid two-run gate: gw0 and gw1 run A1 and C4; the serial pass collects files a and b and runs A2, B3."""
    return {
        "parallel": {
            "gw0": {"final": [A1, C4], "executed": [A1], "marked": list(MARKED)},
            "gw1": {"final": [A1, C4], "executed": [C4], "marked": list(MARKED)},
        },
        "serial": {"collected": [A1, A2, B3], "final": list(MARKED), "executed": list(MARKED), "marked": list(MARKED)},
        "requested": True,
        "serial_given": True,
        "serial_extra_worker": False,
        "serial_lost": False,
        "serial_junit": 2,
        "merged_junit": 4,
    }


def _totals(gate: ModuleType, tests: int) -> Any:
    return gate.JUnitTotals(tests=tests, failures=0, errors=0, skipped=0, time_seconds=0.1)


def _validate(gate: ModuleType, tmp_path: Path, spec: dict[str, Any]) -> Any:
    parallel = tmp_path / "run.collection-workers"
    for worker_id, worker in spec["parallel"].items():
        _write_worker(gate, parallel, worker_id, collected=COLLECTED, **worker)
    serial_dir = tmp_path / "run-serial.collection-workers"
    _write_worker(gate, serial_dir, "gw0", **spec["serial"])
    if spec["serial_extra_worker"]:
        _write_worker(gate, serial_dir, "gw1", **spec["serial"])
    serial_log = _exit_log(
        tmp_path / "run-serial.workers.jsonl", "gw0", error="Not properly terminated" if spec["serial_lost"] else None
    )
    serial = (
        gate.SerialEvidence(
            collection_dir=serial_dir, worker_exit_log=serial_log, junit_totals=_totals(gate, spec["serial_junit"])
        )
        if spec["serial_given"]
        else None
    )
    return gate._validate_collection_manifests(
        parallel,
        tmp_path / "run.collection.json",
        expected_workers=2,
        required_test_files=set(),
        junit_totals=_totals(gate, spec["merged_junit"]),
        worker_exit_log=_exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1"),
        serial=serial,
        serial_process_timing=spec["requested"],
    )


def test_the_partition_proof_accepts_exactly_once_across_the_two_runs(gate: ModuleType, tmp_path: Path) -> None:
    totals = _validate(gate, tmp_path, _spec())

    assert totals == gate.CollectionTotals(nodes=4, workers=2, sha256=gate._node_digest(COLLECTED), workers_lost=0)
    artifact = json.loads((tmp_path / "run.collection.json").read_text(encoding="utf-8"))
    assert artifact["executed_nodeids"] == COLLECTED
    assert artifact["worker_execution_counts"] == {"gw0": 1, "gw1": 1, "serial:gw0": 2}


def _each_parallel(spec: dict[str, Any], **changes: Any) -> None:
    for worker in spec["parallel"].values():
        worker.update(changes)


def _off(spec: dict[str, Any]) -> None:
    """The same run without the flag: nothing deselected, the marked nodes run in the parallel run, no serial pass."""
    spec.update(requested=False, serial_given=False)
    spec["parallel"]["gw0"].update(final=list(COLLECTED), executed=[A1, A2])
    spec["parallel"]["gw1"].update(final=list(COLLECTED), executed=[B3, C4])


def test_without_the_flag_the_partition_proof_is_todays_rule(gate: ModuleType, tmp_path: Path) -> None:
    spec = _spec()
    _off(spec)

    totals = _validate(gate, tmp_path, spec)

    assert totals == gate.CollectionTotals(nodes=4, workers=2, sha256=gate._node_digest(COLLECTED), workers_lost=0)
    artifact = json.loads((tmp_path / "run.collection.json").read_text(encoding="utf-8"))
    assert artifact["executed_nodeids"] == COLLECTED
    assert artifact["worker_execution_counts"] == {"gw0": 2, "gw1": 2}, "the workers name marks; nothing else changes"


# Each case breaks one premise, and the rule that names it must be the one that refuses (hard stop 3).
_REFUSALS: dict[str, tuple[Callable[[dict[str, Any]], None], str]] = {
    "no-serial-evidence": (lambda spec: spec.update(serial_given=False), "but no serial pass evidence was given"),
    "unmarked-removal": (
        lambda spec: _each_parallel(spec, final=[A1]),
        "forbids collection item changes: worker=gw0 removed=['tests/test_c.py::test_4']",
    ),
    "kept-marked": (
        lambda spec: _each_parallel(spec, final=[A1, A2, C4]),
        "kept_marked=['tests/test_a.py::test_2']",
    ),
    "workers-disagree-on-marks": (
        lambda spec: spec["parallel"]["gw1"].update(marked=[B3]),
        "pytest worker gw1 marked a different process_timing set",
    ),
    "marked-outside-collection": (
        lambda spec: _each_parallel(spec, marked=sorted([*MARKED, "tests/test_z.py::test_9"])),
        "marked process_timing nodes outside its collection: tests/test_z.py::test_9",
    ),
    "parallel-ran-a-marked-node": (
        lambda spec: spec["parallel"]["gw0"].update(executed=[A1, A2]),
        "pytest execution does not match protected collection",
    ),
    "serial-without-marks": (
        lambda spec: (
            _each_parallel(spec, final=list(COLLECTED), marked=[]),
            spec["parallel"]["gw0"].update(executed=[A1, A2]),
            spec["parallel"]["gw1"].update(executed=[B3, C4]),
        ),
        "serial pass evidence was given but no node is marked process_timing",
    ),
    "serial-two-workers": (lambda spec: spec.update(serial_extra_worker=True), "serial pass evidence has unexpected workers"),
    "serial-collected-other": (
        lambda spec: spec["serial"].update(collected=[A1, A2, B3, C4]),
        "serial pass collected a different node set from the marked files",
    ),
    "serial-selected-extra": (
        lambda spec: spec["serial"].update(final=[A1, A2, B3]),
        "serial pass selected nodes other than the process_timing nodes",
    ),
    "serial-ran-unmarked": (
        lambda spec: spec["serial"].update(executed=[A1, A2, B3]),
        "serial pass execution does not match the process_timing nodes",
    ),
    "serial-junit-short": (lambda spec: spec.update(serial_junit=1), "serial pass JUnit total does not match"),
    "serial-worker-lost": (lambda spec: spec.update(serial_lost=True), "serial pass lost its worker"),
    "merged-junit-short": (
        lambda spec: spec.update(merged_junit=3),
        "pytest JUnit total does not match protected collection",
    ),
    # Without the flag: the deselection the flag allows is refused by today's rule, and serial evidence is refused.
    "off-deselected-marked": (
        lambda spec: spec.update(requested=False, serial_given=False),
        "forbids collection item changes: worker=gw0 removed=['tests/test_a.py::test_2', 'tests/test_b.py::test_3']",
    ),
    "off-serial-evidence": (
        lambda spec: (_off(spec), spec.update(serial_given=True)),
        "serial pass evidence was given but the serial pass was not requested",
    ),
}


@pytest.mark.parametrize("case", sorted(_REFUSALS))
def test_the_partition_proof_refuses_each_broken_premise(gate: ModuleType, tmp_path: Path, case: str) -> None:
    breaks, message = _REFUSALS[case]
    spec = _spec()
    breaks(spec)

    with pytest.raises(RuntimeError) as refused:
        _validate(gate, tmp_path, spec)

    assert message in str(refused.value), str(refused.value)


@pytest.mark.parametrize(
    ("removed", "named"),
    [
        ([C4, A1], "removed=['tests/test_c.py::test_4', 'tests/test_a.py::test_1']"),
        (C4, "removed=tests/test_c.py::test_4"),
    ],
    ids=["as-written", "not-a-list"],
)
def test_without_the_flag_a_removal_is_refused_with_the_base_text(
    gate: ModuleType, tmp_path: Path, removed: Any, named: str
) -> None:
    # Review round 1, finding 4: the base's refusal (blob 062d5a55, :1384-1387) byte for byte, the removal named
    # as the worker wrote it, unsorted or not a list (property (0)).
    parallel = tmp_path / "run.collection-workers"
    for worker_id in ("gw0", "gw1"):
        _write_worker(
            gate, parallel, worker_id, collected=COLLECTED, final=[A1, A2, B3], executed=[], marked=list(MARKED)
        )
        worker_file = parallel / f"{worker_id}.json"
        payload = json.loads(worker_file.read_text(encoding="utf-8"))
        payload["removed_nodeids"] = removed
        worker_file.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(RuntimeError) as refused:
        gate._validate_collection_manifests(
            parallel,
            tmp_path / "run.collection.json",
            expected_workers=2,
            required_test_files=set(),
            junit_totals=_totals(gate, 3),
            worker_exit_log=_exit_log(tmp_path / "run.workers.jsonl", "gw0", "gw1"),
        )

    assert str(refused.value) == f"canonical gate forbids collection item changes: worker=gw0 {named} added=[]"


# ---------------------------------------------------------------------------
# The merges, the command, the marker and the summary
# ---------------------------------------------------------------------------


def _junit(path: Path, *cases: tuple[str, str | None]) -> Path:
    body = "".join(
        f'<testcase classname="tests.test_x" name="{name}" file="tests/test_x.py" time="0.1">'
        + (f"<{outcome} />" if outcome else "")
        + "</testcase>"
        for name, outcome in cases
    )
    failures = sum(1 for _, outcome in cases if outcome == "failure")
    skipped = sum(1 for _, outcome in cases if outcome == "skipped")
    path.write_text(
        f'<testsuites><testsuite name="pytest" tests="{len(cases)}" failures="{failures}" errors="0" '
        f'skipped="{skipped}" time="0.3">{body}</testsuite></testsuites>',
        encoding="utf-8",
    )
    return path


def test_the_serial_report_is_appended_to_the_parallel_report(gate: ModuleType, tmp_path: Path) -> None:
    parallel = _junit(tmp_path / "run.xml", ("test_a", None), ("test_b", "skipped"))
    serial = _junit(tmp_path / "run-serial.xml", ("test_c", "failure"))

    gate._merge_junit(parallel, serial)

    totals = gate._parse_junit(parallel)
    assert (totals.tests, totals.failures, totals.skipped) == (3, 1, 1)
    root = ET.parse(parallel).getroot()
    assert root.tag == "testsuites" and len(list(root)) == 2
    assert gate._parse_junit(serial).tests == 1, "the serial report stays as it was"


_PASSED_A = '"tests/test_a.py::test_1"'
_PASSED_B = '"tests/test_b.py::test_2"'
_PASSED_C = '"tests/test_c.py::test_3"'
_FAILED_A = '{"message": "boom", "nodeid": "tests/test_a.py::test_1", "when": "call"}'
_FAILED_C = '{"message": "late", "nodeid": "tests/test_c.py::test_3", "when": "call"}'
# (record kind, parallel file text or None, serial file text or None, merged lines or None for "no record").
# Each kind keeps only the lines the plugin writes for it (review round 1, finding 2).
_RECORDS: dict[str, tuple[str, str | None, str | None, list[str] | None]] = {
    "passed-both": (
        "passed",
        f"{_PASSED_B}\n{_PASSED_A}\n",
        f"{_PASSED_C}\n",
        [_PASSED_A, _PASSED_B, _PASSED_C],
    ),
    "failures-both": ("failures", f"{_FAILED_C}\n", f"{_FAILED_A}\n", [_FAILED_A, _FAILED_C]),
    "serial-missing": ("passed", f"{_PASSED_A}\n", None, None),
    "parallel-missing": ("passed", None, f"{_PASSED_C}\n", None),
    "serial-malformed": ("passed", f"{_PASSED_A}\n", '{"not": "a node"}\n', None),
    "passed-holds-a-failure": ("passed", f"{_PASSED_A}\n", f"{_FAILED_C}\n", None),
    "failures-holds-a-pass": ("failures", f"{_FAILED_A}\n", f"{_PASSED_C}\n", None),
    "failures-without-message": (
        "failures",
        f"{_FAILED_A}\n",
        '{"nodeid": "tests/test_c.py::test_3", "when": "call"}\n',
        None,
    ),
    "failures-with-a-null-message": (
        "failures",
        f"{_FAILED_A}\n",
        '{"message": null, "nodeid": "tests/test_c.py::test_3", "when": "call"}\n',
        None,
    ),
}


@pytest.mark.parametrize("case", sorted(_RECORDS))
def test_the_controller_records_merge_only_whole(gate: ModuleType, tmp_path: Path, case: str) -> None:
    kind, parallel_text, serial_text, merged = _RECORDS[case]
    primary, serial = tmp_path / f"run.{kind}.jsonl", tmp_path / f"run-serial.{kind}.jsonl"
    for path, text in ((primary, parallel_text), (serial, serial_text)):
        if text is not None:
            path.write_text(text, encoding="utf-8")

    gate._merge_controller_record(primary, serial)

    if merged is None:
        assert not primary.exists(), "a run with a missing or malformed half has no record"
    else:
        assert primary.read_text(encoding="utf-8").splitlines() == merged


def test_the_default_command_is_the_base_command(gate: ModuleType, tmp_path: Path) -> None:
    # The literal list _build_full_command returned before S3a (scripts/run_test_gate.py blob 062d5a55, :1178-1221,
    # with _PYTEST_CONFIG_OVERRIDES at :92-99): every caller without --serial-process-timing runs exactly this.
    junit = tmp_path / "run.xml"
    gate_root = json.dumps(str(tmp_path.resolve()))
    source_root = json.dumps(str((tmp_path / "src").resolve()))
    bootstrap = (
        "import sys, sysconfig\n"
        "from pathlib import Path\n"
        "trusted_roots = (Path(sys.base_prefix).resolve(), Path(sys.prefix).resolve())\n"
        "sys.path[:] = [entry for entry in sys.path if entry and any("
        "Path(entry).resolve().is_relative_to(root) for root in trusted_roots)]\n"
        "import pytest\n"
        "origin = Path(pytest.__file__).resolve()\n"
        "site_packages = Path(sysconfig.get_paths()['purelib']).resolve()\n"
        "print(f'pytest import: {origin}')\n"
        "if not origin.is_relative_to(site_packages):\n"
        "    print('pytest did not resolve from the selected interpreter site-packages', "
        "file=sys.stderr)\n"
        "    raise SystemExit(5)\n"
        f"sys.path[:0] = [{gate_root}, {source_root}]\n"
        "raise SystemExit(pytest.console_main())\n"
    )

    assert gate._build_full_command(repo_root=tmp_path, junit_path=junit, workers=12, distribution="loadfile") == [
        sys.executable,
        "-I",
        "-c",
        bootstrap,
        "tests/",
        "-q",
        "-p",
        "scripts._gate_pytest_plugin",
        "-n",
        "12",
        "--dist=loadfile",
        "--durations=50",
        f"--junitxml={junit}",
        "-o",
        "addopts=",
        "-o",
        "python_files=test_*.py *_test.py",
        "-o",
        "python_classes=Test*",
        "-o",
        "python_functions=test_*",
        "-o",
        "norecursedirs=",
        "-o",
        "junit_family=legacy",
    ]


def test_the_serial_command_targets_the_marked_files_on_one_worker(gate: ModuleType, tmp_path: Path) -> None:
    serial = gate._build_full_command(
        repo_root=tmp_path,
        junit_path=tmp_path / "run-serial.xml",
        workers=1,
        distribution="loadfile",
        marker_expression="process_timing",
        targets=["tests/test_b.py", "tests/test_a.py"],
    )

    assert serial[4:6] == ["tests/test_b.py", "tests/test_a.py"] and "tests/" not in serial
    assert _flag(serial, "-m") == "process_timing" and _flag(serial, "-n") == "1"
    assert f"--junitxml={tmp_path / 'run-serial.xml'}" in serial


def test_the_wrapper_and_the_plugin_name_the_registered_marker(gate: ModuleType) -> None:
    plugin = _load("ad1391_gate_pytest_plugin", PLUGIN)
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    names = [line.split(":", 1)[0].split("(", 1)[0].strip() for line in config["tool"]["pytest"]["ini_options"]["markers"]]

    assert gate._SERIAL_MARKER == plugin._SERIAL_MARKER == "process_timing"
    assert gate._SERIAL_MARKER in names


def test_the_summary_names_both_runs(gate: ModuleType) -> None:
    parallel = "= 3 passed in 1.00s =\n"
    serial = "= 1 passed in 0.50s =\n"

    assert gate._gate_summary(parallel) == "3 passed in 1.00s"
    assert gate._gate_summary(parallel + gate._SERIAL_LOG_MARKER + serial) == (
        "3 passed in 1.00s | serial pass: 1 passed in 0.50s"
    )
```

Test functions (17): 7 real-run functions giving 8 cases (4 with the flag: green, serial-red, parallel-red, nothing-marked; 2 without: today's command, stray evidence; 1 with the flag whose serial pass raises, 2 cases: interrupted, faulted), 2 accepts (with and without the flag), the refusal table, the base-text refusal without the flag (2 cases), the JUnit merge, the record merges, the base-command pin, the serial command, the marker, the summary.
Collected cases: 8 real runs (2 of them a serial pass that raises), 2 accepts, 16 refusals (14 with the flag, 2 without), 2 base-text refusals without the flag, 1 JUnit merge, 9 record merges, 1 base-command pin, 1 serial command, 1 marker, 1 summary: **42**.

### Section 8: the worker file key pin (`tests/test_gate_timing.py`)

**K-1**

SEARCH:
```
        expected = PRE_EXISTING_KEYS | {"timing"}
```
REPLACE:
```
        # AD-1391 S3a (#1968): every worker file also names its process_timing nodes, for the gate's partition proof.
        expected = PRE_EXISTING_KEYS | {"timing", "marked_nodeids"}
```

### Section 8b: the `GateResult` field-order pin (`tests/test_run_test_gate.py`)

**K-2** (`tests/test_run_test_gate.py:3636-3654`). W-3 appends an eighth defaulted field, `serial_pass`. The pin is renamed and updated in place, with its history in the docstring (BF-1030 S2b's precedent, `prompts/bf-1030-flaky-tests-and-flake-record.md:2995`). No file reads this node id (section 14).

SEARCH:
```
def test_gate_result_ends_with_seven_trailing_optional_fields(gate: ModuleType) -> None:
    """Formerly ``test_gate_result_ends_with_four_trailing_optional_fields``. BF-1006 (#1870) added ``temp_volume``
    and ``worker_exit_log_path`` after the two duration-budget fields; BF-1030 (#1967) adds the flake record's three
    inputs after them. Every earlier field stays required, so no existing constructor changes."""
    import dataclasses

    fields = dataclasses.fields(gate.GateResult)

    assert all(field.default is dataclasses.MISSING for field in fields[:-7])
    assert [field.name for field in fields[-7:]] == [
        "duration_budget",
        "duration_budget_skipped",
        "temp_volume",
        "worker_exit_log_path",
        "tested_tree",
        "failed_nodeids",
        "flake_listed",
    ]
    assert [field.default for field in fields[-7:]] == [None] * 7
```
REPLACE:
```
def test_gate_result_ends_with_eight_trailing_optional_fields(gate: ModuleType) -> None:
    """Formerly ``test_gate_result_ends_with_seven_trailing_optional_fields`` (before that ``..._four_...``). BF-1006
    (#1870) added ``temp_volume`` and ``worker_exit_log_path`` after the two duration-budget fields; BF-1030 (#1967)
    adds the flake record's three inputs after them; AD-1391 S3a1 (#1968) adds ``serial_pass``, the serial pass's
    record, last. Every earlier field stays required, so no existing constructor changes."""
    import dataclasses

    fields = dataclasses.fields(gate.GateResult)

    assert all(field.default is dataclasses.MISSING for field in fields[:-8])
    assert [field.name for field in fields[-8:]] == [
        "duration_budget",
        "duration_budget_skipped",
        "temp_volume",
        "worker_exit_log_path",
        "tested_tree",
        "failed_nodeids",
        "flake_listed",
        "serial_pass",
    ]
    assert [field.default for field in fields[-8:]] == [None] * 8
```

### Section 9: the marker's description (three texts)

**C-1** (`pyproject.toml`)

SEARCH:
```
    "process_timing(reason): the verdict depends on the host's scheduler: a real child process that must start, or work that must finish, inside a wall-clock bound; reason names the bound (BF-1030, #1967). It changes nothing in today's gates; AD-1391 (#1968) is to run these in a serial pass",
```
REPLACE:
```
    "process_timing(reason): the verdict depends on the host's scheduler: a real child process that must start, or work that must finish, inside a wall-clock bound; reason names the bound (BF-1030, #1967). scripts/run_test_gate.py --serial-process-timing runs these in a serial pass after its parallel run, on one worker (AD-1391 S3a, #1968; the AD-1391 nightly is to pass the flag); a per-change gate without the flag runs them in its parallel run, and CI shards run them in place",
```

**C-2** (`tests/test_bf1030_process_timing_marker.py`, the module docstring)

SEARCH:
```
child process that must start, or work that must finish, inside a wall-clock bound. The marker changes nothing in
today's gates; AD-1391 (#1968) is to run the marked tests in a serial pass. A mark without a reason, with an empty
```
REPLACE:
```
child process that must start, or work that must finish, inside a wall-clock bound. scripts/run_test_gate.py, called
with --serial-process-timing (the AD-1391 nightly is to pass it), runs the marked tests in a serial pass after its
parallel run, on one worker (AD-1391 S3a, #1968); a per-change gate without the flag runs them in its parallel run.
A mark without a reason, with an empty
```

**C-3** (`docs/development/engineering-principles.md:53`; the SEARCH is a fragment of that one line)

SEARCH:
```
refuses a mark without a literal reason. The marker changes nothing in today's gates.
```
REPLACE:
```
refuses a mark without a literal reason. The canonical gate wrapper, called with `--serial-process-timing` (the AD-1391 nightly is to pass it), runs marked tests in a serial pass after its parallel run, on one worker (AD-1391 S3a); a per-change gate without the flag runs them in its parallel run, and CI shards run them in place.
```

### The focused command

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_serial_pass.py tests/test_run_test_gate.py tests/test_bf1006_gate_worker_exit_log.py tests/test_gate_timing.py tests/test_ci_shard_pytest_plugin.py tests/test_bf1030_process_timing_marker.py tests/test_bf1030_flake_record.py tests/test_ad1270f_duration_scheduler.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly
```

`tests/test_ad1270f_duration_scheduler.py:1241-1308` hands the validator worker files without `marked_nodeids` (the back-compatible case). `tests/test_run_test_gate.py:1111-1162` is the conftest-removal refusal that must keep its message head.

`tests/test_run_test_gate.py:3636` is K-2's pin. `tests/test_standing_orders_layout.py` checks `engineering-principles.md` (C-3) for section ownership and duplicated sentences.

## 7. Mutation rows

The Architect did not execute these rows (drafting call, no pytest); they are the Builder's campaign. Run M0 first. Mutate one line in place, keeping a `.mutbak`, run `tests/test_ad1391_serial_pass.py -q -n 0 -p no:randomly` (plus the file the row names), and restore after each row. At the end `git status` shows no `.mutbak`.

**One campaign of record.** Record the sha256 of `scripts/run_test_gate.py`, `scripts/_gate_pytest_plugin.py` and the new test file first. If the committed files match, the orchestrator does not repeat the campaign. If a script differs only in comments (its `ast.dump(ast.parse(...))` equals that of the recorded file), rerun no row and record its new sha256; if a script differs otherwise, rerun every row that mutates it; if only the test file differs, rerun the rows whose killing test changed.

**Review round 1 repair (section 16).** Rows M0 to M32 executed on the pre-repair files stand; record those files' sha256 as the first part of the campaign of record. On the repaired files run only: M0 (42 pass), M13 (its function is rewritten), M17 (its line follows the W-14 hunk), M26, M29, M30 and M31 (their kill paths cross the rewritten W-7 branch for runs without the flag), and the new rows M33 to M43. Record the repaired files' sha256 as the second part. No full re-run. A row killed by a test other than the one the table names is a discrepancy to report, not a stop. A surviving mutant is a hard stop. After that, the general rule above applies to the repaired hashes.

**Killed-by cells (review round 2).** A cell names the tests the row was measured to fail: the row is killed by at least those. A message is named only where the killing test asserts it. The cells of M14 to M16, M18, M19, M21 to M23, M25 to M27, M29 and M30 record the Builder's measurements (M14 to M28 and M32 on the pre-repair files, the others on the repaired ones). Review round 2 changed no script and no test: the campaign of record stands with both parts' hashes, and no row is rerun. Review round 3 changed one comment line of `scripts/run_test_gate.py` (W-1) and no test: its syntax tree is unchanged, so no row is rerun, and the campaign of record takes that file's new sha256.

| Row | Mutant (in `scripts/run_test_gate.py` unless named) | Killed by (at least) |
|---|---|---|
| S3a-M0 | none | all 42 pass |
| S3a-M1 | `marked = _marked_nodeids(primary) if serial_process_timing else []` becomes `marked = []` | accept test with the flag (the worker-marks rule fires first: `marked a different process_timing set`), the green real run, and 13 refusal cases whose message is then another rule's (measured, round 1) |
| S3a-M2 | `if serial_process_timing and _marked_nodeids(payload) != marked:` becomes `if False:` | `workers-disagree-on-marks` |
| S3a-M3 | `if not marked_set <= set(collected):` becomes `if False:` | `marked-outside-collection` (the forbids rule fires instead) |
| S3a-M4 | `if executed != expected_parallel:` becomes `if False:` | `parallel-ran-a-marked-node` (the exactly-once rule fires instead) |
| S3a-M5 | `if serial is None and marked:` becomes `if False:` | `no-serial-evidence` (the exactly-once rule fires instead) |
| S3a-M6 | `if not marked:` (in W-8) becomes `if False:` | `serial-without-marks` (the serial collection rule fires instead) |
| S3a-M7 | `if others:` becomes `if False:` | `serial-two-workers` |
| S3a-M8 | the serial `collected_nodeids` condition becomes `if False:` | `serial-collected-other` (the selection rule fires instead) |
| S3a-M9 | the serial selection condition (`removed != sorted(...)` block) becomes `if False:` | `serial-selected-extra` |
| S3a-M10 | `if payload.get("executed_nodeids") != marked:` becomes `if False:` | `serial-ran-unmarked` |
| S3a-M11 | `if serial.junit_totals.tests != len(marked):` becomes `if False:` | `serial-junit-short` |
| S3a-M12 | `if _count_lost_workers(serial.worker_exit_log, expected_workers=1):` becomes `if False:` | `serial-worker-lost` |
| S3a-M13 | in `_merge_controller_record`, `primary.unlink(missing_ok=True)` becomes `pass` | `serial-missing`, `serial-malformed`, `passed-holds-a-failure`, `failures-holds-a-pass`, `failures-without-message`, `failures-with-a-null-message` (`parallel-missing` cannot kill it: its primary file never exists; measured, round 1) |
| S3a-M14 | `_merge_junit(junit_path, serial_junit)` becomes `pass` | the green and serial-red real runs |
| S3a-M15 | `workers=1,` in `_run_serial_pass` becomes `workers=2,` | the green and serial-red real runs (the planted marked tests assert one worker and fail in the serial pass) |
| S3a-M16 | W-13's `marker_expression=(...)` becomes `marker_expression=None` | the green, serial-red and parallel-red real runs |
| S3a-M17 | delete both assignments under `if serial_exit_code is not None:` (`pass` in their place) | serial-red real run (exit 5, not 1) |
| S3a-M18 | `unrun_marked_files = set(serial_files)` in the else branch becomes `unrun_marked_files = set()` | the parallel-red real run (it reads `junit_totals["tests"]`, which is null) |
| S3a-M19 | `scripts/_gate_pytest_plugin.py`: `if item.get_closest_marker(_SERIAL_MARKER) is not None` becomes `if False` | the green, serial-red, parallel-red and without-flag real runs |
| S3a-M20 | in `_gate_summary`, `if marker:` becomes `if False:` | summary test and the green real run |
| S3a-M21 | `_routing_marked_nodeids` returns `[]` at once | the green, serial-red, parallel-red and without-flag real runs |
| S3a-M22 | in `_write_success_receipt`, add `"serial_pass": result.serial_pass,` to `payload` | the green and without-flag real runs (both assert the receipt's keys) |
| S3a-M23 | W-22: the flag's default flips to on (add `default=True,` to its `add_argument`) | the real runs without the flag: today's command (it asserts exit 0) and stray evidence (it asserts exit 5) |
| S3a-M24 | W-4: `marker_expression: str \| None = None` becomes `marker_expression: str \| None = "not process_timing"` | the base-command pin |
| S3a-M25 | W-4/W-5: `targets: Sequence[str] = ("tests/",)` becomes `targets: Sequence[str] = ("tests",)` | the base-command pin, and the green and without-flag real runs (both assert `tests/` as the parallel command's target) |
| S3a-M26 | W-13: the conditional becomes `f"not {_SERIAL_MARKER}"` always | the real run without the flag (it asserts exit 0; measured before and after round 1's repair) |
| S3a-M27 | W-14: `if not args.serial_process_timing:` becomes `if False:` | the real runs without the flag: today's command (a serial pass runs, and its planted marked test asserts two workers) and stray evidence (it asserts exit 5) |
| S3a-M28 | W-14: delete `serial_error = _stray_serial_evidence(junit_path)` | the stray-evidence real run (exit 0, not 5) |
| S3a-M29 | W-7: `marked = _marked_nodeids(primary) if serial_process_timing else []` becomes `marked = _marked_nodeids(primary)` | the accept without the flag, the real run without the flag and `off-serial-evidence` (repaired files; on the pre-repair files `off-deselected-marked` too) |
| S3a-M30 | W-7: `if serial_process_timing and _marked_nodeids(payload) != marked:` becomes `if _marked_nodeids(payload) != marked:` | the accept without the flag, the real run without the flag, `off-deselected-marked`, `off-serial-evidence` and both cases of `test_without_the_flag_a_removal_is_refused_with_the_base_text` (repaired files) |
| S3a-M31 | W-8: `if serial is not None and not serial_process_timing:` becomes `if False:` | `off-serial-evidence` (the no-marks rule fires instead) |
| S3a-M32 | W-15: delete `serial_process_timing=args.serial_process_timing,` | green real run with the flag (the proof applies the rule without the flag and refuses the deselection, exit 5) |
| S3a-M33 | W-14: delete the pre-assigned `serial_pass = _serial_block(ran=False, reason=_SERIAL_INCOMPLETE, ...)` | both cases of the serial pass that raises (`serial_pass` is null) |
| S3a-M34 | W-14: under `except BaseException:`, `_discard_controller_records(collection_dir)` becomes `pass` | both cases of the serial pass that raises (`<stem>.passed.jsonl` remains) |
| S3a-M35 | W-14: `except BaseException:` becomes `except KeyboardInterrupt:` | `faulted` |
| S3a-M36 | W-11 `_discard_controller_records`: `(_FAILURES_SUFFIX, _PASSED_SUFFIX)` becomes `(_FAILURES_SUFFIX,)` | both cases of the serial pass that raises |
| S3a-M37 | the same tuple becomes `(_PASSED_SUFFIX,)` | both cases of the serial pass that raises (the green parallel run's empty failures file remains) |
| S3a-M38 | W-11 `_merge_controller_record`: `passed = primary.name.endswith(_PASSED_SUFFIX)` becomes `passed = False` | `passed-both` and the green real run |
| S3a-M39 | `nodeid = value if isinstance(value, str) else None` becomes `nodeid = value.get("nodeid") if isinstance(value, dict) else value` | `passed-holds-a-failure` |
| S3a-M40 | delete `and set(value) == {"message", "nodeid", "when"}` | `failures-without-message` |
| S3a-M41 | delete `and all(isinstance(field, str) for field in value.values())` | `failures-with-a-null-message` |
| S3a-M42 | the failures branch's `nodeid = None` becomes `nodeid = value if isinstance(value, str) else None` | `failures-holds-a-pass` |
| S3a-M43 | W-7: `if not serial_process_timing:` (the worker loop) becomes `if False:` | both cases of `test_without_the_flag_a_removal_is_refused_with_the_base_text` |

Not rows (argued, not executed as mutants): the final exactly-once condition in W-8 (on evidence that passes the earlier rules it cannot be true, so its mutant is expected to be equivalent; it stays as the proof's statement); the `PYTHONPYCACHEPREFIX` reuse (speed only); `sorted(removed) != marked` in W-7 (it guards a worker file whose removed list disagrees with its own final set; with an honest plugin the final-count and digest checks are expected to fire first). `_discard_controller_records`' `except OSError: pass` is not a row in S3a1 because no S3a1 test plants a failing unlink (a `unittest.mock.patch` of `Path.unlink` can, as review round 2 did); its test and row are carried to S4b as S4b-R4 (section 16).

## 8. Gate, acceptance and completion

**Who runs what.** The orchestrator runs the batch's broad gate and the demo gate. The Builder runs neither (section 4); it runs only the focused command and the mutation campaign.

- **Gate.** S4a and S3a1 form the batch `ad-1391-s3a-s4a` (S4a first, section 3), gated once, **without the flag**, after both reviews converge and `main` (with the S1 batch merged) is merged in:
  - command: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1391-s3a-s4a --receipt logs/gates/ad-1391-s3a-s4a.receipt.json`, at the default 12 workers.
  - Accept it only with exit 0, `failed_nodeids == []` and `tested_tree` equal to `git rev-parse HEAD^{tree}`.
- **Before the batch freezes:** the cross-slice check with S4a (section 3, step 8), recorded in the batch report.
- **Acceptance (decision A; replaces the draft's "median rise of 3 minutes or less").**
  1. **The path without the flag** (a merge condition). The focused tests pass, including the base-command pin. On the broad gate's manifest the orchestrator confirms by hand: `command` holds no `-m` and `command[4]` is `tests/`; `phases` is `preflight` then `pytest-full`; `serial_pass.ran` is false with `reason` `not requested`, `nodes` equal to section 3, step 4's count and `files` the five files of section 1; no `<stem>-serial*` path exists; the receipt's keys equal `_RECEIPT_KEYS`. Its `elapsed_seconds` lies within **plus or minus 2 minutes** of the median of the last 10 green 12-worker full gates. That last figure is a noise check, not a threshold: outside it, the orchestrator reports both numbers and the Architect classifies before merge.
  2. **The path with the flag** (a merge condition: one demo full gate on the frozen head, after the broad gate, run by the orchestrator):
     `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --serial-process-timing --label ad-1391-s3a-serial-demo --receipt logs/gates/ad-1391-s3a-serial-demo.receipt.json`.
     - **Exit 5 blocks** (a proof refusal or a serial-pass error is a defect of this slice): hard stop for the Architect.
     - **Exit 1 whose `failed_nodeids` are all marked nodes** gets **one** rerun of the demo gate; a second exit 1, or an exit 1 with any unmarked node, is a hard stop.
     - On the green demo run the orchestrator records `elapsed_seconds`, the `pytest-full` and `pytest-serial` phase seconds and `serial_pass.{seconds,nodes,files}`, and confirms: `serial_pass.ran` is true; `files` is exactly the five files of section 1 and `nodes` equals section 3, step 4's count; the parallel `<stem>.collection-workers/gw0.json` `marked_nodeids` has that count and `<stem>-serial.collection-workers/gw0.json` `executed_nodeids` equals it; `collection.json` `executed_nodeids` equals `collected_nodeids`; the receipt's keys equal `_RECEIPT_KEYS` and its `junit.totals.tests` equals `collection.totals.nodes`; `phases` holds `pytest-full` then `pytest-serial`, and the console printed one `SERIAL PASS:` line. Any mismatch is a hard stop.
     - **Ceiling:** `serial_pass.seconds` of **900**. Above it is reported to S4b (whose nightly window must hold it), not a block.
  3. **After S4b** (not a merge condition): 14 nights of `serial_pass.seconds` and of failures of marked nodes, posted on #1968.
- **The `test_ad1198_cluster_gate.py` question.** The design's fallback, "narrow its mark to the tests that assert budgets", **saves nothing**: each of its six tests (`:124`, `:155`, `:196`, `:224`, `:244`, `:283`) boots two node processes and waits on a 2 s or 10 s forward budget (`:41`, `:53`, `:170`). It is not part of S3a. Cutting that file's own cost (fewer node boots per test, a shared minted key pair) would shorten every gate and the nightly's serial pass; it stays a candidate BF, filed only if the demo gate or the nightly's 14 nights show the serial pass near the 900 s ceiling.
- **#1968** stays open. The orchestrator ticks S3a1 on its checklist when the batch merges, with the demo gate's figures; S3a2 stays unticked, in S4b's batch.

## 9. Tracking

Two pairs, applied after sections 5 to 9 and in this order. Each SEARCH occurs exactly once at the base, and each anchors on S1b2's own text.

**T-1** (`PROGRESS.md`, after the S1b2 bullet)

SEARCH:
```
Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
```
REPLACE:
```
Its 70% decision gate reads PROCEED, STOP or INDETERMINATE; a failed premise exits 2. Pinned run: tip `53fb5cfd`, since 2026-11-10, 79 merges, AD-1270f full 79/79. The reading is posted on #1968, and S1c waits for it. Contract `prompts/ad-1391-s1b2-selection-probe.md`.
- **S3a1, the serial `process_timing` pass in the full gate, behind `--serial-process-timing` (off by default).** Without the flag the gate runs today's command and today's proof, and records the marked nodes in `serial_pass` (`ran: false`, `not requested`); the AD-1391 nightly (S4b) is to pass it, because always on it would cost about 9 minutes a gate. With the flag, `scripts/run_test_gate.py` runs its parallel pytest with `-m "not process_timing"`; once that passes, it runs the marked nodes with `-m process_timing` on one worker over only the files that hold them, with the host otherwise idle. The gate plugin names each worker's marked nodes, and the collection proof requires every collected node to run exactly once across the two runs. The serial pass's JUnit suites are appended to the run's report and its failures and passed records are merged, so the success receipt keeps schema 1 and its keys and the flake record reads the whole run; the manifest gains `serial_pass` (nodes, files, seconds, exit code, failures). CI shards still run the marked tests in place. S3a2, in S4b's batch, teaches `--gate-balance` the serial evidence. Contract `prompts/ad-1391-s3a-serial-process-timing-pass.md`.
```

**T-2** (`DECISIONS.md`, after the S1b2 selectability bullet)

SEARCH:
```
A tip that is not a commit, or a git object the run cannot read, leaves no row to trust: the run prints only the failed premise.
```
REPLACE:
```
A tip that is not a commit, or a git object the run cannot read, leaves no row to trust: the run prints only the failed premise.
- *S3a: the serial pass is proven, not trusted.* The plugin records the marked nodes before any hook changes the items; the parallel run must have removed exactly those, and the serial pass, on one xdist worker (`-n 1`, because only workers write the collection evidence), must have collected the same nodes from their files and run exactly them. A red parallel run skips the serial pass, and its manifest names the marked nodes left unrun.
- *S3a: the receipt keeps schema 1.* The serial pass's JUnit suites are appended to the run's report, the collection artefact lists both runs' executed nodes (the serial worker counted as `serial:gw0`), and the failures and passed records are merged, or removed when either half is missing. Every receipt reader reads the whole run from the paths it read before; the manifest, which the receipt hashes, carries `serial_pass`.
- *S3a: the serial pass is off by default (decision A, 2026-11-30).* Measured over 134 full gates, the marked tests take a median 440 s of JUnit time (535 to 569 s lately), and leaving the 12-worker run saves only about 46 s: always on, the pass would add about 9 to 9.5 minutes to every gate against a 3-minute acceptance. The wrapper runs it only with `--serial-process-timing`, which the nightly (S4b) is to pass; without the flag the command and the proof are those before S3a, pinned to the base's literal command. A per-change gate keeps the marked tests' small host-load exposure (5 of 183 recorded gates were decided by a marked node alone). Narrowing `test_ad1198_cluster_gate.py`'s mark by test would save nothing: each of its six tests boots two node processes against a 2 s or 10 s forward budget.
```

**The AD ledger pair** (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`) is regenerated, never hand-edited:
1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`;
2. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, which must exit 0;
3. `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py -q -n 0`.

Expected to move: the `PROGRESS.md:<line>` references that T-1's added line shifts, and the snapshot's `captured_at`, `head` and `subject_count`. Anything else that moves is a hard stop for the Architect.

`docs/development/roadmap.md`: none.

## 10. Diff Reviewer: properties to verify

Scope: the two scripts, the new test file, K-1, K-2, C-1 to C-3, the tracker hunks and the ledger pair. Properties:
- **(0) Off by default.** Without `--serial-process-timing`, `main` builds the command the base built (the pin's literal list), passes `serial_process_timing=False` to the proof, which then applies the base's rule with the base's refusal text byte for byte (any removal or addition refused, the removal named as the worker wrote it; `marked_nodeids` not read), writes no `-serial` artefact, merges nothing, refuses a stray `<stem>-serial*` path with exit 5, and records `serial_pass` with `ran: false` and `reason: "not requested"`. No caller in the repository passes the flag.
- **(a) Exactly once.** With the flag, across the parallel run and the serial pass, every node of the parallel collection is executed exactly once, and any removal other than exactly the workers' `marked_nodeids` is refused with the existing message head. With nothing marked, the rules equal today's.
- **(b) The marked set is pytest's, read early.** The plugin reads `get_closest_marker("process_timing")` on the items before its `yield`, so a hook that adds or removes items or marks later cannot change it.
- **(c) The receipt is unchanged.** `_write_success_receipt` is untouched; the receipt has the nine pinned keys and schema 1; `junit.totals.tests == collection.totals.nodes` still holds for a green run; the artefact has its seven keys.
- **(d) Records: whole or absent after a pass that returns; removed best-effort after one that raised.** After a serial pass returns, `<stem>.failures.jsonl` and `<stem>.passed.jsonl` are the union of both runs, or absent when either half is missing or holds a line the plugin does not write for that kind (passed: node-id strings; failures: objects with exactly `nodeid`, `when` and `message`, all strings); `_merge_controller_record` raises `OSError` when it cannot write or remove the file, and the pass has then raised. When `_run_serial_pass` raises, `main` removes both (`_discard_controller_records`) and re-raises. The removal is best-effort: an `OSError` from an unlink is swallowed, so that it cannot replace the exception that ended the pass, and the file it could not remove survives as the pass left it. Review round 2 planted that failure: the exception and exit 130 were kept, no receipt was written, and `gate_flake_record.read_passed` accepted the surviving passed record, which listed only nodes the parallel run passed. Pinned: the record-merge cases, and both cases of the raise test (the unlinks succeed). No S3a1 test plants a failing unlink: carried to S4b as S4b-R4 (section 16).
- **(e) The serial pass's seconds and exit codes.** For a pass that ran and returned, `serial_pass.seconds` is the `pytest-serial` phase time, printed on the console line and kept in the manifest, and `pytest_exit_code` is the pass's exit code (pinned: the serial-red real run). When `_run_serial_pass` raises, `serial_pass` is the block `main` set before the call: `ran: false`, `reason: "the serial pass did not complete"`, its `nodes` and `files`, and null `seconds`, `exit_code`, `junit_path` and `failed_nodeids`; the wrapper exits 130 for a `KeyboardInterrupt` (with `interrupted: true`) and 5 for any other `Exception`, and writes no receipt. `pytest_exit_code` is then set by `main`'s outer handlers from the last phase in `phases` when that phase is `pytest-full` or `pytest-serial`, so it depends on where the exception arose:
  - in the serial command: `_execute_phase` records `pytest-serial` with 130 or 5, and `pytest_exit_code` is that value (pinned: both cases of the raise test);
  - in the pass's setup (the directory, the environment, the command list and the log marker, before `_execute_phase`): no `pytest-serial` phase is recorded, and `pytest_exit_code` is the parallel run's 0;
  - after the command (the JUnit append, the record merges, the block): `pytest-serial` keeps the command's own exit code, and so does `pytest_exit_code`.
  The last two are read from the code and were executed in review round 2; no test pins them.
- **(f) Failure paths.** A red parallel run skips the serial pass; an error or interruption during the serial pass leaves the records of (d) and the block and exit codes of (e); a serial pass that exits 0 without a valid JUnit report gives exit 5 and no receipt.
- **(g) No new manifest-looking file.** The serial artefacts end in `.xml`, `.jsonl` or a directory; `gate_flake_record.manifest_paths` (`*.json`) finds exactly one manifest per run.
- **(h) Exceptions.** `_routing_marked_nodeids`, `_merge_controller_record` and `_discard_controller_records` swallow only what their docstrings name, each with a stated reason and a fail-closed result; `main` catches `BaseException` around the serial pass only to discard the records, and re-raises it. Every proof failure on readable evidence raises `RuntimeError`. An undecodable worker file or worker-exit log raises `UnicodeDecodeError` from the shared readers (`_count_lost_workers`, the worker-file read in `_validate_collection_manifests`), as at the base: pre-existing, carried to S4b as S4b-R3. The wrapper fails closed either way (exit 5, no receipt).
- **(i) Scope.** No change to CI, the shard plugin, `gate_flake_record.py`, `_gate_timing.py`, `select_tests.py`, `gen_file_durations.py`, `wave-orchestrator.ps1`, the marks or `PLACED`; no caller is changed to pass the flag.
- **(j) The S4a verdicts** (S4a's `classify_manifest`, built first in this batch): a marked node failing in the serial pass leaves `pytest_exit_code` 1 and the node in `failed_nodeids` (red); a serial pass pytest ends with exit 2 leaves `pytest_exit_code` 2 (red); a proof refusal leaves exit 5 with `pytest_exit_code` 0 and no failed node (error).

Consumers that must accept the change: every caller of the wrapper without the flag (the broad gate, the wave orchestrator's `verify`), which must see today's command and proof; S4a's `classify_manifest` (property (j)); the wave orchestrator's receipt validation (`scripts/wave-orchestrator.ps1:183-277`); `scripts/gate_flake_record.py --check`; `scripts/gen_file_durations.py`; the AD-1270f scheduler tests that hand the validator worker files without `marked_nodeids`; Linux CI, which runs the new test file's real-run tests with git and pytest-xdist (Python 3.12).

## 11. What this does NOT change

- CI: `.github/workflows/ci.yml`, `scripts/_ci_shard_pytest_plugin.py`, `scripts/ci_shards.py`. The marked tests run inside their shards, once each, as today.
- The receipt's keys, schema and validation; `GateLock`, admission, preflight, the materialized tree; `DEFAULT_WORKERS`; `--dist`.
- Any `process_timing` mark, the BF-1030 guard's `PLACED` and rules, `addopts`.
- `scripts/gate_flake_record.py`, `scripts/_gate_timing.py`, `scripts/gen_file_durations.py`, `scripts/select_tests.py` (S3a2), `scripts/wave-orchestrator.ps1`.
- What any caller passes: no script, workflow or standing order is changed to pass `--serial-process-timing`; the nightly's use is S4b's, the selected gate's S3b's.
- S3a2 (`--gate-balance`, S4b's batch), S3b (`--select`, selected receipts, reader refusals), S4 (the nightly), S5 (standing-order text beyond the one false sentence C-3 corrects).
- Any existing test beyond K-1 (the worker file's keys), K-2 (`GateResult`'s field order) and C-2 (a docstring).
- The exception type of the shared evidence readers: an undecodable file raises `UnicodeDecodeError` as at the base (review round 1, finding 6; S4b-R3).
- The routing of a parallel run that pytest ends with exit 5 because every collected node is marked (review round 1, finding 3; S3b-R1).
- A test of `_discard_controller_records` with an unlink that fails, its mutation row, and the two code texts that state the removal unconditionally (review round 2, finding 4; S4b-R4).
- Anything under `src/probos` or `config/`. No vessel restart.

## 12. Acceptance criteria

1. On the base, every pair in sections 5, 8, 9 and the tracking section matches exactly once; the new file is created; the ledger regenerates with `--check` exit 0 and `tests/test_ad1184_ad_ledger.py` passes, the pair moving only as section 9 says.
2. The focused command passes; `tests/test_ad1391_serial_pass.py` collects 42, including the base-command pin; the only existing tests changed are K-1, K-2 and C-2's docstring.
3. S3a-M1 to S3a-M43 are killed as section 7 says (round 1's rerun rule).
4. The marked-node count from section 3, step 4 is recorded.
5. The broad gate, run without the flag, passes section 8's acceptance item 1; the demo gate, run with it, passes item 2; the cross-slice check with S4a (section 3, step 8) is recorded in the batch report.
6. After S4b, 14 nights of `serial_pass.seconds` and marked-node failures are posted on #1968 (section 8, item 3; not a merge condition).
7. No file changes outside section 3, step 7's list, except the orchestrator's write of `watch.after_commit` in `docs/development/gate-flake-record.json` (that record's own rule assigns it to the next pull request that lands the record; it is not this slice's change). No `.mutbak` is left.
8. The Diff Reviewer's properties (0) and (a) to (j) hold.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Verified Against Codebase (2026-11-30, at `3cd50956`)

```
git rev-parse HEAD HEAD^{tree}
  3cd5095605afeaa9188f314a7d428f75b0b85784 / 64dc9d6b49cac26dfa02661e919dfdd418a12936
git diff --stat 83d6261d 3cd50956
  DECISIONS.md, PROGRESS.md, the ledger pair, three prompts, scripts/select_tests.py, scripts/selection_probe.py,
  tests/test_ad1270f_impact_selector.py, tests/test_ad1391_selection_probe.py (none of S3a's code files)
grep -n "process_timing" tests/ pyproject.toml
  tests/test_ad1198_cluster_gate.py:40, test_ad1246_long_run_promotion.py:469, test_ad822b_hnsw_validation.py:121,
  test_bf874_dm_callsign_and_fail_closed.py:275,290, test_bf893_process_tree.py:68, pyproject.toml:201
grep -c "def test_" tests/test_bf893_process_tree.py tests/test_ad1198_cluster_gate.py   -> 25, 6
grep -n "parametrize" tests/test_bf893_process_tree.py                                   -> :992, :1040
tests/test_bf1030_process_timing_marker.py:22-29   PLACED (six entries, five files); :118 addopts pin
scripts/run_test_gate.py:114          DEFAULT_WORKERS = 12
scripts/run_test_gate.py:1178-1221    _build_full_command ("tests/" at :1209, no -m)
scripts/run_test_gate.py:1320-1465    _validate_collection_manifests (removed/added refused :1376-1387)
scripts/run_test_gate.py:1544-1545    "pytest JUnit report contains zero executed tests"
scripts/run_test_gate.py:1597         _FAILURES_SUFFIX; no _PASSED_SUFFIX in this file
scripts/run_test_gate.py:1802-1870    _write_success_receipt (nine keys)
scripts/run_test_gate.py:1949-1952    collection_dir, collection_path, worker_exit_log_path, failures_path
scripts/run_test_gate.py:1993         GateLock; :2064 PhaseSpec("pytest-full", ...); :2153,:2165,:2175 phase-name checks
scripts/run_test_gate.py:845-857      _pytest_subprocess_env (PYTHONPYCACHEPREFIX under the collection dir)
scripts/_gate_pytest_plugin.py:144-161   tryfirst wrapper; before/after recorded around the yield
scripts/_gate_pytest_plugin.py:304-341   controller writes .failures/.passed; workers write gwN.json; gw0 adds collected_*
d:/ProbOS/.venv/Lib/site-packages/_pytest/mark/__init__.py:282   def pytest_collection_modifyitems (plain impl)
d:/ProbOS/.venv/Lib/site-packages/xdist/remote.py:418            os.environ["PYTEST_XDIST_WORKER_COUNT"] = ...
tests/conftest.py:363-371            modifyitems adds skip to live_llm only; no process_timing handling
tests/test_run_test_gate.py:1111-1162   conftest removal refused: "canonical gate forbids collection item changes", node named
tests/test_run_test_gate.py:3104-3130   _RECEIPT_KEYS (9), _COLLECTION_ARTIFACT_KEYS (7)
tests/test_gate_timing.py:41-52, :362  PRE_EXISTING_KEYS; expected = PRE_EXISTING_KEYS | {"timing"}
tests/test_bf1006_gate_worker_exit_log.py:147-185   hand-built gw0.json without marked_nodeids
tests/test_ad1270f_duration_scheduler.py:1241-1308  same, via _validate_collection_manifests
scripts/wave-orchestrator.ps1:183-277   receipt and manifest fields it checks
scripts/gate_flake_record.py:48, :263-308   _NOT_MANIFESTS, load_run, manifest_paths ("*.json")
scripts/_gate_timing.py:395-445, :654-734   evidence_problems; build_duration_budget
scripts/gen_file_durations.py:104-121, :207   collected_node_ids; _require_the_collected_nodes
scripts/select_tests.py:2128-2270, :2394    gate_balance / _attach_busy / CLI
scripts/select_tests.py:253, :264, :265      always-full: pyproject.toml, scripts/run_test_gate.py, scripts/_gate_*
.github/workflows/ci.yml:81-87, :144-145     shard command (no -m, no gate plugin); exactly-once verify
.github/agents/orchestrator.agent.md:162     12 workers: 23.5-24.5 min (four runs) vs 23.7-25.4 at 16
git ls-files --eol <edited files>            all i/lf w/crlf
```

**Re-verified for decision A (2026-11-30, same base, Grep and Read):**

```
scripts/run_test_gate.py:92-99        _PYTEST_CONFIG_OVERRIDES (the six -o values in the pin)
scripts/run_test_gate.py:1178-1221    _build_full_command body: sys.executable, "-I", "-c", bootstrap (:1187-1203), "tests/",
                                      "-q", "-p", "scripts._gate_pytest_plugin", "-n", str(workers), --dist, --durations=50,
                                      --junitxml, then the overrides (the pin's literal list)
scripts/run_test_gate.py:1921-1931    _parse_args: --label, --preflight-only, --repo-root, --receipt, --workers, --dist
                                      ("--dist", choices= at :1929 and return parser.parse_args at :1931, each once)
scripts/run_test_gate.py:474-481      artifact_dir = repo_root / "logs" / "gates"; stem = f"{timestamp}-{label}-{head}-p{pid}-{nonce}"
scripts/run_test_gate.py:1949-1952    collection_dir = junit_path.with_suffix(".collection-workers") (kept; only gate_root is removed, :539, :702)
scripts/run_test_gate.py:184, :1982, :2226   GateResult.command; full_command recorded as the manifest's command
scripts/run_test_gate.py:1873-1918    _execute_phase(spec, *, ...): spec is positional; PhaseSpec has name and command (:131)
scripts/run_test_gate.py:2095-2124    the proof runs only when pytest exited 0 and JUnit parsed
scripts/run_test_gate.py:2151-2181    RuntimeError / KeyboardInterrupt (interrupted=True, exit 130) / Exception paths
scripts/_gate_pytest_plugin.py:323    worker files carry removed_nodeids
tests/test_bf1030_process_timing_marker.py:115-117   the guard reads only the marker's name, not its description
Grep "serial-process-timing|serial_process_timing" (repo, logs excluded)   only this prompt's filename: the flag is new
```

**The measurement behind decision A** is not a repository file: it is the orchestrator's JUnit census of 134 banked full gates (`logs/architect/inputs/serial-pass-cost-evidence.txt`, gitignored, read 2026-11-30): marked tests' JUnit seconds per gate median 440 s (min 360, max 604; the 12 latest 526 to 569 s); latest gate per file: `test_ad1198_cluster_gate.py` 6 nodes 389.2 s, `test_bf893_process_tree.py` 27 nodes 145.6 s, `test_ad1246_long_run_promotion.py` 1 node 4.7 s, `test_bf874_dm_callsign_and_fail_closed.py` 6 nodes 0.2 s, `test_ad822b_hnsw_validation.py` 1 node 0.0 s (41 nodes); parallel saving about 556 / 12 = 46 s. The flake-record figure (5 of 183 gates decided by a marked node alone) is from the Architect's consult `s3a-cost` of the same day.

**Each SEARCH occurs exactly once at the base** (Grep, line numbers at the base; multi-line blocks are unique by their first line or by the context they carry). Decision A changed only REPLACE blocks of existing pairs (W-1, W-6, W-7, W-8, W-11, W-13, W-14, W-15, C-1, C-2, C-3, T-1, T-2); their SEARCH blocks are unchanged. W-22 is the one new SEARCH:

| Pair | Anchor | Occurrences |
|---|---|---|
| G-1 | `_EXECUTED_NODES: set[str] = set()` (`_gate_pytest_plugin.py:19`) | 1 |
| G-2 | `global _COLLECTION_FILES, _COLLECTION_NODES, _FINAL_NODES` (`:150`) | 1 |
| G-3 | `_FINAL_NODES = tuple(sorted(after))` (`:161`) | 1 |
| G-4 | `"executed_nodeids": sorted(_EXECUTED_NODES),` (`:325`) | 1 |
| W-1 | `governs any other count.` (`run_test_gate.py:113`) | 1 |
| W-2 | `workers_lost: int` (`:164`) | 1 |
| W-3 | `flake_listed: list[str] \| None = None` (`:207`); the three-line block | 1 (the two-line `tested_tree`/`failed_nodeids` pair also occurs at `:1989-1990`, without `flake_listed`) |
| W-4 | `distribution: str,` (`:1183`) | 1 |
| W-5 | `bootstrap,` then `"tests/",` (`:1208-1209`) | 1 |
| W-6 | `def _validate_collection_manifests(` (`:1320`) | 1 |
| W-7 | `collection_sha256 = _node_digest(collected)` (`:1367`) | 1 |
| W-8 | `collected_set = set(collected)` (`:1419`) | 1 |
| W-9 | `"executed_nodeids": sorted(executed),` (`:1446`) | 1 |
| W-10 | `_FAILURES_SUFFIX = ` (`:1597`) | 1 |
| W-11 | `return f"Flake record:` (`:1663`) with `def _load_gate_timing` (`:1666`) | 1 |
| W-12 | `failed_nodeids: list[str] \| None = None` followed by a blank line and `try:` (`:1990-1992`) | 1 (`:206` is followed by `flake_listed`) |
| W-13 | `distribution=args.dist,` (`:2062`) | 1 |
| W-14 | `failed_nodeids = _read_failed_nodeids(failures_path)` (`:2076`) | 1 |
| W-15 | `worker_exit_log=worker_exit_log_path,` at 44 spaces with `except RuntimeError` after (`:2119-2125`) | 1 (`:2071` is the 36-space env argument) |
| W-16 | `if phases and phases[-1].name == "pytest-full":` (`:2153`) | 1 |
| W-17 | `except KeyboardInterrupt:` + `if phases:` (`:2163-2165`) | 1 (other `except KeyboardInterrupt:` at `:1696`, `:1702`, `:1736`, `:1890` are followed by other lines) |
| W-18 | `except Exception as exc:` + `if phases:` (`:2173-2175`) | 1 (`:2190`, `:2267` are indented further) |
| W-19 | `summary=_extract_summary(log_text),` (`:2229`) | 1 |
| W-20 | `flake_listed=flake_listed,` + `)` + `_write_manifest(manifest_path, result)` (`:2251-2253`) | 1 (`:2282` is inside `_flake_line(...)`, followed by `if flake_line`) |
| W-21 | `_write_console(_duration_budget_line(duration_budget))` (`:2287`) | 1 |
| W-22 (new, decision A) | `"--dist", choices=("loadfile", "loadscope", "worksteal"), default="loadfile"` (`:1929`) followed by `return parser.parse_args(arguments)` (`:1931`) | 1 (each line occurs once in the file) |
| K-1 | `expected = PRE_EXISTING_KEYS` (`test_gate_timing.py:362`) | 1 |
| K-2 | `def test_gate_result_ends_with_seven_trailing_optional_fields` (`test_run_test_gate.py:3636`) | 1 |
| C-1 | `It changes nothing in today's gates` (`pyproject.toml`) | 1 |
| C-2 | `The marker changes nothing in` / `today's gates; AD-1391` (`test_bf1030_process_timing_marker.py:4-5`) | 1 |
| C-3 | `The marker changes nothing in today's gates.` (`engineering-principles.md:53`) | 1 |
| T-1 | `Contract \`prompts/ad-1391-s1b2-selection-probe.md\`.` (`PROGRESS.md:6`) | 1 |
| T-2 | `the run prints only the failed premise.` (`DECISIONS.md:31`) | 1 |

**Re-verified for review round 1 (2026-12-01, candidate HEAD `818248e9`, staged tree `47789211`, Grep and Read):**

```
git show 818248e9:scripts/run_test_gate.py :1376-1387   base refusal: removed = payload.get("removed_nodeids"); "... removed={removed} added={added}"
scripts/run_test_gate.py:127-129      _SERIAL_NOT_REQUESTED, _SERIAL_NOTHING_MARKED, _SERIAL_PARALLEL_FAILED
scripts/run_test_gate.py:1214-1219    _build_full_command docstring states the flagged command as the gate's (finding 5)
scripts/run_test_gate.py:1326-1329    _count_lost_workers catches OSError only (finding 6)
scripts/run_test_gate.py:1391-1395    the serial worker-file read catches OSError, ValueError, RecursionError
scripts/run_test_gate.py:1466-1471    the worker-file read catches OSError, JSONDecodeError only (finding 6)
scripts/run_test_gate.py:1514-1534    marks check, then removed `or []`, malformed check, kept_marked text (finding 4)
scripts/run_test_gate.py:1870-1899    _merge_controller_record: any str or dict-with-str-nodeid kept (finding 2)
scripts/run_test_gate.py:2003-2040    _execute_phase, then merges and _serial_block, no exception path (finding 1)
scripts/run_test_gate.py:2271-2316    _execute_phase records 130 (KeyboardInterrupt) or 5 (Exception), then re-raises
scripts/run_test_gate.py:2508-2534    routing: serial pass only after pytest exit 0 and JUnit (finding 3)
scripts/run_test_gate.py:2629-2638    KeyboardInterrupt: pytest_exit_code from phases[-1], interrupted, exit 130
scripts/_gate_pytest_plugin.py:20-22  comment states the flagged path as the gate's (finding 5)
scripts/_gate_pytest_plugin.py:249, :279   failure line {nodeid, when, message} (all str); passed line a JSON string
scripts/gate_flake_record.py:242-260  read_passed: any non-str line -> None
scripts/nightly_status.py              reads neither serial_pass nor the controller record files (S4a's verdicts unaffected)
```

## 14. Absence Verified (2026-11-30)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No S3a name exists yet in the gate scripts | Grep `serial\|marked_nodeids\|_PASSED_SUFFIX\|_SERIAL_\|SerialEvidence\|_merge_junit\|_gate_summary` over `run_test_gate.py`, `_gate_pytest_plugin.py`, `_gate_timing.py`, `gate_flake_record.py`, `wave-orchestrator.ps1` | `wave-orchestrator.ps1:679` ("a serial rerun of a failing node is diagnostic only", unrelated and consistent); `_gate_pytest_plugin.py:202,312` (the plugin's own `_PASSED_SUFFIX`) | yes |
| No test file named `test_ad1391_serial_pass.py` | Glob `tests/test_ad1391_*` | `tests/test_ad1391_selection_probe.py` only | yes |
| Only one test pins `GateResult`'s field order or count (added 2026-12-01; the draft searched key-set pins only and missed it) | Grep `dataclasses.fields(gate.GateResult\|GateResult(` over `tests/` | `test_run_test_gate.py:3642` (the pin, K-2); `test_ad1299_s1a_repair_candidate.py:155` and `test_bf1006_gate_worker_exit_log.py:224` construct it by keyword | yes |
| Nothing reads K-2's node id | Grep `test_gate_result_ends_with\|trailing_optional_fields` over the worktree; durations keyed by file (`tests/fixtures/file_durations.json:1461`); `PLACED` keyed by (file, scope) of marked tests (`test_bf1030_process_timing_marker.py:24-31`) | the test and prompt history only | yes (the Captain's host manifests were not read) |
| Only one test pins the worker file's key set | Grep `set\(worker\)\|set\(payload\)\|set\(manifest\)` over the four gate test files | `tests/test_gate_timing.py:365` only | yes |
| No test pins the manifest's full command or phase list in a way the serial phase breaks | Grep `\["command"\]\|\["phases"\]\|\["summary"\]` | `test_run_test_gate.py:834-835, 863, 896, 1616, 1649, 3220, 3371`: none runs a marked test, so none gets a serial phase | yes |
| Nothing adds the marker in a hook | Grep `process_timing` over `tests/` | decorators and `pytestmark` only; `tests/conftest.py` has none | yes |
| Readers of `worker_execution_counts` | Grep over `scripts/`, `tests/`, `.github/` | `_gate_timing.py:402` (via `select_tests.py:2266`, S3a2), `select_tests.py:2178-2217`, `run_test_gate.py:1447`, tests in `test_ad1270f_*` and `test_run_test_gate.py:3129` | yes: only `--gate-balance` is affected |
| No `--serial-process-timing` flag or `serial_process_timing` name exists yet | Grep `serial-process-timing\|serial_process_timing` over the worktree, `logs/` excluded | this prompt's own filename only | yes |
| No test pins `_build_full_command`'s full default list today | Grep `_build_full_command` over `tests/` | `test_run_test_gate.py:230` and `:262` (single elements: the junit flag, `-n`); `:881`, `:914`, `:955`, `:1250`, `:1283`, `:1608`, `:3309` replace it with functions taking `**kwargs` (so W-13's explicit `marker_expression=None` reaches them harmlessly; `:1618` asserts only that it was never called) | yes: the pin is new, and no stub breaks |
| CI does not load the gate plugin or pass `-m` | Read `ci.yml:81-87` | `pytest tests/ -n auto --maxfail=10 -q --tb=short -p scripts._ci_shard_pytest_plugin ...` | yes |
| Round 1: nothing outside the wrapper reads `serial_pass` | Grep `serial_pass` over `scripts/`, `tests/` | `scripts/run_test_gate.py`; `tests/test_run_test_gate.py` (K-2 pin), `tests/test_ad1391_serial_pass.py` | yes |
| Round 1: `_merge_controller_record` has no other caller; `_discard_controller_records` and `_SERIAL_INCOMPLETE` do not exist yet | Grep over the worktree, `prompts/` excluded | `run_test_gate.py:1772` (comment), `:1870`, `:2024`, `:2027`; `tests/test_ad1391_serial_pass.py:620`; new names: none | yes |
| Round 1: `if not serial_process_timing:` (M43's anchor) does not exist yet | Grep over `scripts/run_test_gate.py` | none | yes |

**Not verified (no command was run):**
- The number of marked nodes by pytest itself: the orchestrator's JUnit census gives 41 (6 in `test_bf874_dm_callsign_and_fail_closed.py`); section 3, step 4 counts it on the built tree.
- Any test result: these were drafting calls, so no pytest ran; the mutation table (M1 to M43) and the 42 cases are the Builder's to confirm.
- The serial pass's real duration on an idle host: the 900 s ceiling and the demo gate measure it; the cost evidence is the marked tests' JUnit time inside loaded parallel runs.
- The out-of-repository receipt validators named by the design; and the gate manifests on the Captain's host (the bridge denies reads outside this worktree, and this worktree's `logs/gates/` is empty), so section 8's expectation is an estimate.

## 15. Prior Art and Blind Spots

Internal: the AD-1391 design (Q2 and Q6, the binding *Risk in S3a*), BF-1030's contract (`prompts/bf-1030-flaky-tests-and-flake-record.md`, the marks and the flake record), AD-1270f's exactly-once proof and per-worker evidence. Reference projects (`docs/research/reference-projects.md`, date used 2026-11-30): no listed project covers test scheduling; none examined, none overdue that applies.

External:
- **Two-pass marked runs** are the standing practice: one parallel session excluding the marked tests, one serial session with only them; the pytest-dev list notes it is error-prone when developers forget the flags ([pytest-dev, 2014](https://www.python.org/pipermail/pytest-dev/2014-October/002688.html)). **Absorbed**: with its one flag the canonical wrapper runs both, so nobody composes `-m` expressions by hand, and the proof refuses a run that skipped one; the flag's single caller (the nightly) is pinned by S4b's tests, and without the flag the wrapper keeps today's single run.
- **pytest-xdist has no built-in "run outside distribution" marker**; [issue #1040](https://github.com/pytest-dev/pytest-xdist/issues/1040) (open) asks for one and uses two commands meanwhile. **Rejected** as a dependency: nothing has shipped.
- **`--dist loadgroup` with `xdist_group`** keeps grouped tests on one worker, but beside the others ([xdist distribution](https://pytest-xdist.readthedocs.io/en/stable/distribution.html)). **Rejected**: the host stays loaded.
- **rstest's `serial` marker** runs on one worker only after every other worker's session has finished ([rstest parallel safety](https://python-rstest.readthedocs.io/en/stable/guides/parallel-safety/)). **Confirms** the design: after, not beside.

**Blind spots (named, not fixed here):**
1. A host where every marked node skips would refuse the serial pass (`_parse_junit`'s zero-executed rule). Not true on the Captain's host today; S4's nightly would surface it.
2. `gen_file_durations.py` now records the marked files' idle-host times, which are shorter than loaded ones; the CI shard balance shifts slightly. Not a correctness issue.
3. A marked test whose own fixture spawns many processes still loads the host during the serial pass; that is the test's own load, which its bound must already tolerate.
4. `--gate-balance` reports an evidence error for a gate run with the flag until S3a2 lands (S4b's batch). Before then only the demo gate and any hand-run gate with the flag are affected.
5. Off by default, a per-change gate keeps the marked tests' host-load exposure of today (5 of 183 recorded gates were decided by a marked node alone). The flake record keeps measuring it, and the nightly runs the same tests on an idle host, so a marked node that fails only under load shows as red per-change and green nightly.
6. A caller that wants the serial pass must pass the flag; nothing refuses a nightly that forgets it. S4b's tests pin its spawned command (the S4a amendment named in section 16).
7. A stray `<stem>-serial*` path is refused only on the path without the flag; with it, the pass creates those paths with `mkdir(exist_ok=False)` for the directory, so a planted directory fails the run closed (that fault arises in the pass's setup: `serial_pass` is `the serial pass did not complete`, no `pytest-serial` phase is recorded, `pytest_exit_code` is the parallel run's 0, the wrapper exits 5, and the controller records are as property (d) says).
8. A collection whose every node is marked (a marked-only target list) ends the parallel run with pytest exit 5, so the serial pass is skipped and the wrapper exits 5: fail-closed, never a false green. Not reachable with the full collection; carried to S3b as S3b-R1 (review round 1, finding 3).

## 16. Review history (append-only)

**Draft (2026-11-30):** drafted by `claude-architect` against `3cd50956`. Not yet reviewed.

**Decision A (2026-11-30, about 14:53Z; amended in place about 15:00Z by `claude-architect`, same base).** The orchestrator's JUnit census of 134 banked full gates (section 13) put the always-on serial pass at about **+9 to +9.5 minutes per full gate** against the design's acceptance of 3: the marked tests take a median 440 s (535 to 569 s lately; `test_ad1198_cluster_gate.py` about 389 s), and leaving the parallel run saves only about 46 s, because that run is throughput-bound. Consult `s3a-cost` returned `Design: suspect` (the always-on choice, not the proof) and decided **(A)**: build the pass behind `--serial-process-timing`, off by default; the nightly (S4b) turns it on, including `--now` runs; S3b decides its own use from a measurement (default off). Rejected: (E) a serial rerun of a failed marked node (a pass decided by a retry weakens the audit); always on with a raised budget (the Captain's acceptance figure). Recorded on #1968. What changed here:
- the flag (W-22) and the path without it (W-13, W-14, W-15, W-6/W-7/W-8 via `serial_process_timing`, the new `_stray_serial_evidence` in W-11, `_SERIAL_NOT_REQUESTED` in W-1); worker files still gain `marked_nodeids` (K-1);
- tests: 11 to 15 functions, 28 to 34 cases (the base-command pin, two real runs without the flag, the accept without the flag, two refusals without the flag; the four real runs of the flag path now pass it);
- mutation rows M23 to M32 (the default flipped to on, killed by the real run without the flag; the command default flipped, killed by the pin); M1, M2, M16, M18 reworded;
- the marker's three texts (C-1 to C-3) name the flag, with "is to pass it" for the nightly until S4b does;
- S3a2 leaves this batch for S4b's; the batch is S4a then S3a1, with the cross-slice check made concrete (section 3, step 8);
- section 8's acceptance: the path without the flag (pin, broad gate's command, a plus or minus 2-minute noise check), a demo gate with the flag (exit 5 blocks, one rerun for marked-only failures, a 900 s ceiling reported to S4b), and 14 nights after S4b. The orchestrator runs both gates; the Builder runs neither.
- **Cross-slice findings for S4a (not edited here):** a marked node failing in the serial pass reads red, a serial pass ended by pytest with exit 2 reads red, a proof refusal reads error; `MANIFEST_FIELDS` and S4a's pinned texts are unaffected. S4a needs one amendment: its section 2, *What the nightly imports and what it spawns*, names the spawned command without `--serial-process-timing`; S4b must spawn it with the flag.

**Hard stop (2026-12-01, about 01:55Z; amended by `claude-architect`, same base).** The S3a1 Builder's focused run (2 failed, 504 passed, 1 skipped) stopped at hard stop 2. (1) W-3's eighth trailing optional field broke `test_run_test_gate.py::test_gate_result_ends_with_seven_trailing_optional_fields` (`:3636`). Section 14 had searched for key-set pins but not `dataclasses.fields` pins. K-2 renames the test to `..._eight_...` (BF-1030 S2b's precedent); nothing reads its node id. (2) The without-flag real run's `glob("*-serial*")` matched the run's own files, because its label `serial-off` holds `-serial`. The new helper `_serial_paths` matches by prefix on the run's stem, as `_stray_serial_evidence` does. The parallel-red run uses it too (it held there only because of its label), and the green run asserts the helper sees `<stem>-serial.xml`. The focused command gains `tests/test_standing_orders_layout.py` (C-3's file is one it checks). No script pair, mutation row or property changes; 15 functions and 34 cases stand.

**Review round 1 (2026-12-01, 02:38 to 03:21Z, Diff Reviewer gpt-6.1-sol, BLOCKED on six findings; decided by `claude-architect` about 03:30Z, a read-only consult; same base).** `Design: holds`: the findings come from one exception path, one record-shape check, one text without the flag and two comments; (a) to (c), (f) to (j) and the receipt held under executed probes. Dispositions: (1) P2, ordinary reach: an exception in the serial pass skipped the merges and `serial_pass`, so the record was the parallel run's alone. **Fixed**: `main` sets a `the serial pass did not complete` block before the call, and on any `BaseException` removes both records (`_discard_controller_records`) and re-raises (W-1, W-11, W-14). (2) P2, injected-only: the merge accepted any shape of line in either kind. **Fixed** (W-11), and the merge test now uses real file names for each kind. (3) P2, injected-only: an all-marked collection ends the parallel run with exit 5 and skips the serial pass. Fails closed; **carried to S3b as S3b-R1** (a proven empty parallel partition runs the serial pass, with the full proof). (4) P3, a regression without the flag: the refusal text gained `kept_marked=[]` and a sorted `removed`. **Fixed**: the loop without the flag is the base's branch, byte for byte (W-7). (5) P3: two texts stated the flagged path as the default. **Fixed** (G-1, W-4). (6) P3, pre-existing: undecodable evidence raises `UnicodeDecodeError` from the shared readers. Fails closed; **carried to S4b as S4b-R3** (normalise to `RuntimeError` in `_count_lost_workers` and the worker-file read); property (h) reworded to say so. Tests: 15 to 17 functions, 34 to 42 cases. Rows: M1 and M13 corrected from the Builder's measurements; M29's message updated; M33 to M43 new; rerun rule in section 7. Properties (0), (d), (e), (f), (h) amended. The cross-slice check with S4a is not rerun: the repair changes only `serial_pass`'s content and the record files, and `scripts/nightly_status.py` reads neither.

**Review round 2 (2026-12-01, 03:52 to 04:16Z, Diff Reviewer gpt-6.1-sol, BLOCKED on four P3 findings, all in this contract's text; decided by `claude-architect` about 04:28Z, a read-only consult; same base).** `Design: holds`: the code failed closed in every executed probe (setup fault, command raise, merge interrupted, merge faulted, unlink refused), and round 1's findings 1, 2, 4 and 5 held. The four findings are sentences that stated more than the code does, most of them restatements of the raised-pass path; that path is now stated once, in properties (d) and (e), and the other places refer to them. No script or test changes: the candidate's blobs stay those of round 1's repair, and the campaign of record stands with no row rerun. Dispositions: (1) P3, ordinary reach, a regression of round 1's amendment: (e) and (f) gave a raised pass's phase 130 or 5 and made `pytest_exit_code` that phase's; that holds only when the serial command raises. **Fixed**: (e) states the three cases from `main`'s outer handlers and `_execute_phase`, and names the one a test pins; (f), section 2 and blind spot 7 refer to it. (2) P3, ordinary reach, a regression: section 6's function count. **Fixed**: 17 functions, 8 real-run cases. (3) P3, ordinary reach, stale since the draft: the size paragraph. **Fixed** with the measured counts. (4) P3, injected-only, not a regression: removing the records after a raised pass is best-effort (an unlink `OSError` is swallowed so that the original exception survives). **Text fixed** in property (d), section 2, section 3 step 8 and section 7's non-row note (an unlink failure can be planted portably). **Carried to S4b as S4b-R4** (S4b edits `scripts/run_test_gate.py` for S4b-R3): a test that a serial pass raising with a failing unlink keeps its exception and exit code and writes no receipt; a mutation row for the `except OSError: pass`; and the two code texts that state the removal unconditionally, `main`'s comment above the pre-assigned block (`leaves this block and no controller record`) and `_discard_controller_records`' docstring (`so the run has no record`). [Withdrawn in review round 3: a sentence clearing the comment above `_SERIAL_INCOMPLETE`; it was false for a fault in the pass's setup.] An unconditional removal would be a new design decision and is not taken. Also in this amendment: section 7's killed-by cells record the measured killers ("at least"), with a message only where a test asserts it, and its non-row notes say what was argued rather than measured; acceptance 7 names the orchestrator's `after_commit` write to the flake record. [Withdrawn in review round 3: a sentence certifying neighbouring text; this section records decisions, not certificates.]

**Review round 3 (2026-12-01, 04:35 to 04:45Z, Diff Reviewer gpt-6.1-sol, a delta review of round 2's amendment, BLOCKED on one P3; decided by `claude-architect` about 04:51Z, a read-only brake consult; same base).** `Design: holds`: the code failed closed in all six executed exception probes (cpu, merge and setup, interrupted or faulted, and cleanup refused); the finding is a sentence of this record. Decision: **continue** (round 4). Disposition: (1) P3, ordinary reach (documentation), a regression of round 2's amendment: that amendment cleared the comment above `_SERIAL_INCOMPLETE`, which said a raised pass's phase keeps its exit code and time; a fault in the pass's setup (blind spot 7) records no serial phase (the reviewer executed it: `phases` holds `preflight` and `pytest-full`, `pytest_exit_code` 0, the wrapper exits 5). **Fixed**: the comment (W-1, `scripts/run_test_gate.py`) now says only that `main` sets the reason before the pass and that it stays when the pass raises; property (e) remains the one statement of what `phases` records. Round 2's clearance sentence and the certificate after it are withdrawn in place. Not carried: round 1's repair wrote the comment, so S4b-R4 keeps its two code texts. Comment only: the file's syntax tree is unchanged, no mutation row is rerun (section 7), and the focused command is rerun on the new candidate. From this round on, this section records decisions, dispositions and evidence that names who executed it; it does not certify other text.
