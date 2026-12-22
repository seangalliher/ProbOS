# BF-1105 (#2230): the streaming supervisor's orphan test bounds the cleanup, not three interpreter starts, and the weekly flake-record update lists the three same-tree pairs of 2026-12-22

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python, no git, no probe. **Owning issue:** #2230 (BF-1105). The authored part of each commit body ends with the Refs lines (`Refs #2230.` last); only the repository's standing attribution trailer follows them. The record entries cite #1523 and #2152.
**Base:** main `52a97a8fcd17041576f0e67f6061c8cd8b1da46b` (tree `8404bea9e691fa8a474687c3978a9d3582c00628`), read in `G:\tmp\main-read-52a97a8fc`.
**Number:** BF-1105, from #2230 (filed 2026-12-22 06:53Z under the filing policy). No new AD.
**Decisions:** made by the Architect's consult `flake0640` (2026-12-22 06:41-06:45Z, saved as `arch-flake0640.console.txt`): entry 1 stays class R with one more sentence; entry 2 is class A with the test edit below; entry 3 is class C with no edit. This contract does not reopen them.
**Kind:** one batch, three commits after the contract (record, test edit, trackers): one review, one gate, one PR (the BF-1094 shape).
**Estimated size:** 1 count pin (Q-1), 1 test block (Q-2, about 6 lines changed), 2 record entries added and 1 extended, 2 tracker blocks.
**Estimated tests:** none new, none removed; 1 node changed. The record's count pin moves from 50 entries and 60 pairs to 52 and 63.
**Text:** all new text is ASCII. No added prose line (comment, mechanism string, tracker, commit or PR text, this contract) holds the three banned stems; existing code names and the record's status values (`fixed`, `open`) are values, not prose.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: save a probe as a `.py` file in the scratch folder and run the file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

| Node | Pair (check of 2026-12-22 06:40Z, 96 runs, 3 pairs) | Cause (read on main) |
|---|---|---|
| E1 `tests/test_ad1391_s6_bf_corpus.py::test_live_manifest_holds_at_its_declared_base` | LISTED (open), tree `bbf44fda`, failed `...k4-b...` (12 workers, 2026-12-16), passed `...k4-c...` | lost worker `gw1` ("Not properly terminated", 821 s after gw1 reported ready in the worker log); the same shape as its 12-20 pair (`gate-flake-record.json:690-717`). Record only. |
| E2 `tests/test_run_test_gate.py::test_streaming_supervisor_kills_resistant_orphan_after_leader_exits` | NEW, same tree and runs | `assert elapsed < 5` (`tests/test_run_test_gate.py:1878`) bounds the whole call from `started` (`:1861`): the supervisor's start, the leader's start, the orphan's start and its readiness (3 s in `leader_code`, `:1844`). The run read `startup=5.156s, cleanup=0.078s`. The cleanup is what the test is about; the kill is immediate once the leader has exited (Windows: releasing the job object's handle kills its tree, in `_ProcessTreeGuard`, `scripts/run_test_gate.py:476-478`; POSIX: `scripts/_gate_process_supervisor.py:24-29`, called at `:214-215`). |
| E3 `tests/test_ad1270f_impact_selector.py::test_capture_map_accepts_a_clean_tree_far_enough_to_run` | NEW, tree `d78935d2`, failed nightly 2026-12-14, passed `...b18-a...` | the host's real commit charge (99.2%) stopped the capture at its 92.0% guard. Already repaired on main: `charge=lambda: 10.0` (`tests/test_ad1270f_impact_selector.py:3901`, commit `4f0de94f`, BF-1063, #2152). Record only. |

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Record order | The BF-1094 order (its D1): C1 writes E2 as class R, `open`, issue 2230; C2, which holds the test edit, moves it to A. Otherwise C1's record would name a repair its own tree does not hold. E3 is class C from C1 (its repair is on the base). |
| D2 | The bound | `cleanup = finished - leader_exiting`, `cleanup < 30`. 30 s is below the orphan's 60 s sleep (`:1836`), so a supervisor that waits for the orphan instead of killing it still fails (mutant W, section 6); `assert not _process_exists(orphan_pid)` (`:1882`) stays. `elapsed` (`:1870`) is dropped as unused. |
| D3 | The readiness wait | `+ 3.0` becomes `+ 30.0` (`:1844`): the orphan's readiness is a premise, not the property. `deadline` is set after the orphan's `Popen` (`:1841`), so it bounds only the orphan's start. |
| D4 | E2's `marked` | `false`: `tests/test_run_test_gate.py` has no `pytestmark` and the test no `process_timing` mark (Absence A2), so class A is `fixed` (`scripts/gate_flake_record.py:87-91`, checked at `:146-151`). |
| D5 | Production | Unchanged: `scripts/run_test_gate.py` and `scripts/_gate_process_supervisor.py` behaved as designed (cleanup 0.078 s). |

Heavier designs rejected: marking the test `process_timing` (class B; the start-up is not what the test asserts, so a bound on the cleanup removes the dependence instead of scheduling around it); reopening #2211 (completed; this is a fourth test of its shape, filed as #2230 under the filing policy).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; the authored part of every body ends with the Refs lines (`Refs #2230.` last), and only the repository's standing attribution trailer follows them (kept below the Refs lines so git still reads it as a trailer). Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches (eleven words in five groups, any case; read the list there).

0. **C0, the contract.** Subject: `Build prompt for the streaming supervisor test bound and the weekly flake record (#2230)`. Path: `prompts/bf-1105-streaming-supervisor-cleanup-bound.md`.
1. **C1, the record.**
   1. `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --write --gates-dir C:\Users\seang\.copilot\session-state\c0314129-70e0-4bd8-886d-13c44f6c0396\files\flake-week` (the staged manifests the check of 06:40Z read). It adds the three pairs of section 1 (`add_pairs`, `scripts/gate_flake_record.py:375-394`): one to E1's entry, two new entries in the unclassified form (`:381-390`).
   2. The orchestrator's applier (outside the repository, `apply_bf1094_record.py` as the template) loads the record, sets table R1 (section 4), appends the sentence of section 4 to E1's `mechanism`, sets `last_reviewed` to `2026-12-22`, leaves `watch`, `schema_notes`, `evidence`, `nodeid` and the order unchanged, and writes `json.dumps(record, indent=2, ensure_ascii=False) + "\n"` as UTF-8.
   3. Apply Q-1. Run F1 and the count check (section 7). Run probes S1 and S2 on the old test text here (section 5).
   4. Commit. Subject: `The flake record's weekly update: three same-tree pairs of 2026-12-14 and 2026-12-16 (#2230)`. Body: E1 gains a lost-worker pair (evidence for #1523 only); E2 recorded for #2230; E3 recorded as already repaired by 4f0de94f (#2152); the count pin moves to 52 entries and 63 pairs. Last lines: `Refs #1523.`, `Refs #2152.`, `Refs #2230.`. Paths: `docs/development/gate-flake-record.json`, `tests/test_bf1030_flake_record.py`.
2. **C2, the test edit.** Apply Q-2; the applier sets table R2 on E2 (same writer's format). Run F2, the probes on the new text, and the mutation campaign (sections 5 and 6). Subject: `The streaming supervisor's orphan test bounds the cleanup, not the start-up (#2230)`. Paths: `tests/test_run_test_gate.py`, `docs/development/gate-flake-record.json`.
3. **C3, the trackers.** Apply Q-K1 (anchored on PROGRESS.md's `# ProbOS Progress` heading) and Q-K2 (anchored on the ASCII tail `Civilization (Phases 31-36)` of DECISIONS.md's Era V heading, which keeps its em dash) (replace `YYYY-MM-DD` with the commit date); regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: the streaming supervisor test bound and the weekly flake record (#2230)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. **One Diff Reviewer round** over C1 to C3 (section 8), then the gate (section 7), then the PR (section 10). Land before 2026-12-23, when the 12-14 pair leaves the nine-day window.

**May not:** edit `scripts/run_test_gate.py`, `scripts/_gate_process_supervisor.py`, any other test of `tests/test_run_test_gate.py`, the record's `watch` or `schema_notes`, any record entry other than the three, or any field of E1 other than its `mechanism` (appended) and `evidence` (written by `--write`).

**Hard stops (to the Architect):**
- `--write` adds anything other than the three pairs of section 1, or the counts after C1 differ from 52 and 63.
- Q-1 or Q-2's SEARCH does not match exactly once; Q-K1 or Q-K2's anchor does not match exactly once after normalising line endings.
- A probe whose result differs from section 5; a mutant marked "detected" in section 6 that is not.
- A focused test red outside the changed node, or the changed node red without a mutant or probe.
- "Access is denied (os error 5)" before a command starts: stop and report it as a possible Defender block (standing rule 2).

## 4. The record (applied by the orchestrator's applier)

**Table R1 (C1).** `evidence` is what `--write` wrote; `repaired_by` lists are exact.

| nodeid | class | status | marked | repaired_by | issue |
|---|---|---|---|---|---|
| E1 `tests/test_ad1391_s6_bf_corpus.py::test_live_manifest_holds_at_its_declared_base` | R (kept) | open (kept) | false (kept) | `[]` (kept) | 1523 (kept) |
| E2 `tests/test_run_test_gate.py::test_streaming_supervisor_kills_resistant_orphan_after_leader_exits` | R | open | false | `[]` | 2230 |
| E3 `tests/test_ad1270f_impact_selector.py::test_capture_map_accepts_a_clean_tree_far_enough_to_run` | C | fixed | false | `["4f0de94f"]` | 2152 |

**Table R2 (C2).** One entry changes.

| nodeid | class | status | marked | repaired_by | issue |
|---|---|---|---|---|---|
| E2 | A | fixed | false | `["BF-1105"]` (a slice name, as BF-1087 and BF-1094 did: a rebase would change a commit id) | 2230 |

**Mechanism strings** (exact; each is one JSON string).

- **E1, appended** to the existing string after one space (the existing text ends `evidence on #1523.`):
  `A second pair, found by the check of 2026-12-22, is earlier: on the loaded host of 2026-12-16 (12 workers, tree bbf44fda, run k4-b) the worker log records gw1 down as Not properly terminated while it ran this node, 821 s after gw1 reported ready, in the same run as the start-up miss of test_streaming_supervisor_kills_resistant_orphan_after_leader_exits, and the node passed in run k4-c of that tree. Evidence for #1523 only; the #1967 window had completed on 2026-12-04.`
- **E2, R1:** `The test bounded the whole call, three interpreter starts and the orphan's readiness included, at 5 s: on the loaded host of 2026-12-16 (12 workers, tree bbf44fda, run k4-b) the start took 5.156 s and the cleanup the test is about took 0.078 s, and the node passed in run k4-c of the same tree. To be made deterministic by #2230.`
- **E2, R2:** `The test bounded the whole call, three interpreter starts and the orphan's readiness included, at 5 s: on the loaded host of 2026-12-16 (12 workers, tree bbf44fda, run k4-b) the start took 5.156 s and the cleanup the test is about took 0.078 s, and the node passed in run k4-c of the same tree. BF-1105 bounds only the cleanup, from the leader's exit to the return of _run_streaming_command, at 30 s, below the orphan's 60 s sleep, so an orphan that is waited for and not killed still fails, and gives the leader's readiness wait 30 s instead of 3 s; scripts/run_test_gate.py and scripts/_gate_process_supervisor.py are unchanged.`
- **E3 (C1, kept at C2):** `capture_map read the host's real commit charge, 99.2% on the night of 2026-12-14 (8 workers, tree d78935d2), and its own guard stopped pass 1 at 92.0%, a refusal the test does not accept; the node passed in run b18-a of the same tree. 4f0de94f (BF-1063, #2152) passes charge=lambda: 10.0, the steady value of tests/test_ad1391_map_capture.py; scripts/select_tests.py is unchanged.`

**Top level:** `"last_reviewed": "2026-12-22"` (base `:3` reads `2026-12-21`). `watch` unchanged.

**Expected counts:** 52 entries and 63 pairs after C1 and after C2. Derivation: base 50 entries (Grep `"nodeid":` count 50) and 60 pairs (Grep `^          "tree": ` count 60); the check lists 3 pairs, 1 LISTED (E1) and 2 NEW (`flake-check-0640.txt:5-8`); `add_pairs` appends every pair and creates an entry only for a node the record lacks, so 50 + 2 = 52 entries and 60 + 3 = 63 pairs; E1 then holds 2 pairs, E2 and E3 one each. **How the orchestrator verifies them:** F1 runs the pin itself (`tests/test_bf1030_flake_record.py:343`, which recounts from the committed file), and the applier prints `len(entries)`, the pair total and the pair counts of E1, E2 and E3 (expected 2, 1, 1) after writing; any other value is a hard stop. `validate_record` returns `[]` at both commits; nodeids stay sorted (`:344`); every `open` entry names an issue (`:345`: E1 1523, E2 2230 at C1).

## 5. Checks: probes (scratch copies outside the repository, never committed)

The orchestrator's probe script makes two scratch copies of the batch outside the build worktree (for example detached worktrees under `G:\tmp\`: one at C1, which holds main's test text, and one at C2), applies each edit below to the scratch copy's `tests/test_run_test_gate.py` or `scripts/run_test_gate.py` only, runs the single node there, and removes the copies. The test loads `scripts/run_test_gate.py` from its own tree (`tests/test_run_test_gate.py:20-30`) and the supervisor beside it (`scripts/run_test_gate.py:1187`), so a scratch copy tests its own edits. After the campaign the build worktree's `git status --porcelain` is empty except for the batch's own paths. Each edit is a literal string replacement that must match exactly once in the scratch file; the script asserts the count before writing. Per standing rule 1 the script is a `.py` file.

| Probe | Scratch file | Old string | New string | Stands for |
|---|---|---|---|---|
| S1 | test | `"import subprocess,sys,time\n"` (the leader's imports, `:1840`) | the same line, then a new line `        "time.sleep(5.5)\n"` | a loaded host whose starts take more than 5 s, before the leader's `Popen` of the orphan |
| S2 | test | `"import signal,time\n"` (the orphan's imports, `:1832`) | the same line, then a new line `        "time.sleep(5.0)\n"` | an orphan whose readiness takes 5 s |

Command, in each scratch copy: `d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_run_test_gate.py::test_streaming_supervisor_kills_resistant_orphan_after_leader_exits" -q -n 0`

| Probe | At C1 (old text) | At C2 (new text) |
|---|---|---|
| none | green | green |
| S1 | **red**: `assert elapsed < 5`, message `startup=5.5..s` (the k4-b failure) | **green**: the start is outside the bound |
| S2 | **red**: the leader's `orphan readiness timed out`, so `assert exit_code == 0` fails | **green**: the readiness wait is 30 s |

**Campaign of record:** record the C2 tree id and the sha256 of `tests/test_run_test_gate.py` and `scripts/run_test_gate.py` with the results of sections 5 and 6; a later Builder whose files match does not repeat them.

## 6. Mutation table (on the C2 scratch copy; each mutant alone, then reverted)

Two production mutants (in the scratch `scripts/run_test_gate.py`; the host is Windows):

- **K, the kill skipped:** in `_ProcessTreeGuard.close`, the line `            self._windows_job.close()` (`:477`) is removed; the `return` under it stays. The orphan is never killed.
- **W, the orphan waited for:** in `_run_streaming_command`, the two lines `        guard.close()` / `        reader.join(timeout=10)` (`:1240-1241`) become `        reader.join()` / `        guard.close()`. The reader waits for the output pipe, which the orphan holds until its 60 s sleep ends; then the tree is killed.

Edit mutants (in the scratch test, against the production text unless a column names K or W):

| Label | Mutation | Run under | Reference (new text) | Mutant | Detected |
|---|---|---|---|---|---|
| K | production, above | none | red (the orphan survives: the reader's 10 s join raises `Gate output reader did not terminate after cleanup`, or `assert not _process_exists(orphan_pid)` fails) | n/a | yes, by the node itself (the consult's required probe) |
| W | production, above | none | red at the bound (`cleanup=60...s`) | n/a | yes, by the node itself |
| E1 | `cleanup < 30` restored to the whole call, `elapsed < 5` | S1 | green | red | yes, by S1 |
| E2 | readiness `+ 30.0` back to `+ 3.0` | S2 | green | red | yes, by S2 |
| E3 | the orphan's `"time.sleep(60)\n"` (`:1836`, anchored with the line above it, `"    print('ready', file=ready, flush=True)\n"`, because the string recurs at `:2065`) becomes `"time.sleep(20)\n"` | W | red | green (cleanup about 20 s) | yes, by W |
| E4 | `cleanup < 30` becomes `cleanup < 90` | W | red | green (cleanup about 60 s) | yes, by W |
| E5 | `assert not _process_exists(orphan_pid)` removed | K | red | red (the reader's join raises first) | **no: accepted survivor.** No mutant here leaves the orphan alive and returns inside the bound, because the orphan holds the output pipe; the assertion stays as the direct statement of the property. If the run detects E5, record it; that is not a hard stop. |
| R1 | E2's R2 entry gets `marked: true`, status kept | none | n/a | `tests/test_bf1030_flake_record.py::test_the_committed_record_is_valid_canonical_and_holds_the_seed` red (class A marked implies `watch`) | yes |
| R2 | the pin left at 50 and 60 | none | n/a | the same test red | yes |

8 of 9 expected detected (K, W, E1 to E4, R1, R2); E5 is the one accepted survivor. W and E3/E4 take about 60 s each; the node's timeout is the default 180 s (`pyproject.toml:193`).

## 7. Focused commands, gate

Single-process, from the worktree root:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py -q -n 0`
- **F2 (C2):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py tests/test_run_test_gate.py -q -n 0`, and the single node: `d:/ProbOS/.venv/Scripts/pytest.exe "tests/test_run_test_gate.py::test_streaming_supervisor_kills_resistant_orphan_after_leader_exits" -q -n 0`
- **F3 (C3):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`
- `git diff --check` before each commit.

**Gate (main session):** one full canonical broad gate, `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1105 --receipt logs/gates/bf-1105.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. Two test files change and the pin reads the record, so **Broad-gate currency** applies (`.github/agents/orchestrator.agent.md:176`); **Selected gate status** reads "not in effect" (`:181`).

## 8. Review brief (GPT Diff Reviewer, one round over C1 to C3)

"Batch of #2230. (1) The weekly flake-record step adds three same-tree pairs: a second lost-worker pair on the class R entry of test_live_manifest_holds_at_its_declared_base (its mechanism gains one sentence, every other field kept), a new entry for the streaming supervisor's orphan test (class R at C1, class A repaired by BF-1105 at C2), and a new class C entry for test_capture_map_accepts_a_clean_tree_far_enough_to_run (already repaired by 4f0de94f, #2152); the count pin moves to 52 entries and 63 pairs. (2) The orphan test bounds the cleanup, from the leader's exit to the return of _run_streaming_command, at 30 s instead of the whole call at 5 s, and its readiness wait is 30 s instead of 3 s. Verify: the test still asserts that the supervisor kills an orphan that ignores SIGTERM after its leader exits (exit code 0, the readiness and log lines, the leader's exit inside the call, the orphan gone), and a supervisor that waited for the orphan's 60 s sleep would still fail the 30 s bound; nothing in scripts/ changed; the record is in the writer's format, validates, stays sorted, and changes no entry but the three and no watch or schema_notes text; each entry's class, status and marked agree with scripts/gate_flake_record.py:87-151 at each commit; the trackers' headings do not start with an AD- or BF- token, and the trackers and commit text hold none of gen_ad_ledger.py's status words; all added text is ASCII. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:**
- **The record's readers:** `scripts/gate_flake_record.py` (`validate_record`, `--check`, `--write`); the wrapper's `_flake_listed` (`scripts/run_test_gate.py:2085`, read at `:3424`) and its manifest field `flake_listed`, read by the nightly scripts (as BF-1094 section 8 lists); `tests/test_bf1030_flake_record.py:336-346`.
- **The changed node's readers:** none by name in `tests/` or `scripts/` (Absence A1); `tests/fixtures/file_durations.json:1461` keys the file, not the node.

## 9. Implementation

### Q-1: `tests/test_bf1030_flake_record.py` (base `:341-343`; commit C1)

SEARCH:
```python
    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 50 and sum(len(entry["evidence"]) for entry in entries) == 60
```
REPLACE:
```python
    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 52 and sum(len(entry["evidence"]) for entry in entries) == 63
```

### Q-2: `tests/test_run_test_gate.py` (base `:1844-1882`, inside `test_streaming_supervisor_kills_resistant_orphan_after_leader_exits`; commit C2)

SEARCH:
```python
        "    deadline = time.monotonic() + 3.0\n"
        "    while not ready.exists() or ready.read_text().strip() != 'ready':\n"
        "        assert child.poll() is None, 'orphan exited before readiness'\n"
        "        assert time.monotonic() < deadline, 'orphan readiness timed out'\n"
        "        time.sleep(0.01)\n"
        "    assert child.poll() is None, 'ready orphan must still be alive'\n"
        "    print('child-ready', flush=True)\n"
        f"    Path({str(pid_file)!r}).write_text(str(child.pid))\n"
        f"    Path({str(leader_exit_file)!r}).write_text(str(time.monotonic()))\n"
        "    print('leader-exit', flush=True)\n"
        "except BaseException:\n"
        "    child.kill()\n"
        "    child.wait(timeout=5)\n"
        "    raise\n"
    )
    log = io.StringIO()

    started = time.monotonic()
    try:
        exit_code = gate._run_streaming_command(
            [sys.executable, "-c", leader_code],
            cwd=tmp_path,
            log=log,
            env=os.environ.copy(),
        )
        finished = time.monotonic()
        elapsed = finished - started

        assert exit_code == 0, log.getvalue()
        assert ready_file.read_text().strip() == "ready"
        assert log.getvalue().splitlines()[-2:] == ["child-ready", "leader-exit"]
        orphan_pid = int(pid_file.read_text())
        leader_exiting = float(leader_exit_file.read_text())
        assert started <= leader_exiting <= finished
        assert elapsed < 5, (
            f"startup={leader_exiting - started:.3f}s, "
            f"cleanup={finished - leader_exiting:.3f}s"
        )
        assert not _process_exists(orphan_pid)
```
REPLACE:
```python
        "    deadline = time.monotonic() + 30.0\n"
        "    while not ready.exists() or ready.read_text().strip() != 'ready':\n"
        "        assert child.poll() is None, 'orphan exited before readiness'\n"
        "        assert time.monotonic() < deadline, 'orphan readiness timed out'\n"
        "        time.sleep(0.01)\n"
        "    assert child.poll() is None, 'ready orphan must still be alive'\n"
        "    print('child-ready', flush=True)\n"
        f"    Path({str(pid_file)!r}).write_text(str(child.pid))\n"
        f"    Path({str(leader_exit_file)!r}).write_text(str(time.monotonic()))\n"
        "    print('leader-exit', flush=True)\n"
        "except BaseException:\n"
        "    child.kill()\n"
        "    child.wait(timeout=5)\n"
        "    raise\n"
    )
    log = io.StringIO()

    started = time.monotonic()
    try:
        exit_code = gate._run_streaming_command(
            [sys.executable, "-c", leader_code],
            cwd=tmp_path,
            log=log,
            env=os.environ.copy(),
        )
        finished = time.monotonic()

        assert exit_code == 0, log.getvalue()
        assert ready_file.read_text().strip() == "ready"
        assert log.getvalue().splitlines()[-2:] == ["child-ready", "leader-exit"]
        orphan_pid = int(pid_file.read_text())
        leader_exiting = float(leader_exit_file.read_text())
        assert started <= leader_exiting <= finished
        # BF-1105 (#2230): only the cleanup, from the leader's exit to the return, is bounded. Three interpreter
        # starts and the orphan's readiness come before it, and a loaded host took more than 5 s for them. 30 s is
        # below the orphan's 60 s sleep, so a supervisor that waits for the orphan instead of killing it still fails.
        cleanup = finished - leader_exiting
        assert cleanup < 30, f"startup={leader_exiting - started:.3f}s, cleanup={cleanup:.3f}s"
        assert not _process_exists(orphan_pid)
```

Changed lines: `:1844` (`3.0` to `30.0`), `:1870` removed, `:1878-1881` replaced by three comment lines and two code lines. Everything else in the block is unchanged context.

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2230 (YYYY-MM-DD), BF-1105 -- the streaming supervisor's orphan test bounds the cleanup, not three interpreter starts, and the weekly flake-record update lists the three same-tree pairs of 2026-12-14 and 2026-12-16.**
- **Cause.** `test_streaming_supervisor_kills_resistant_orphan_after_leader_exits` bounded the whole call at 5 s: the supervisor's, the leader's and the orphan's starts and the orphan's 3 s readiness wait. On the loaded host of 2026-12-16 the start took 5.156 s and the cleanup the test is about took 0.078 s.
- **Change.** The test bounds the cleanup, from the leader's exit to the return, at 30 s, below the orphan's 60 s sleep, and the leader's readiness wait is 30 s; the gate wrapper and its supervisor are unchanged. The flake record holds 52 entries and 63 pairs: this test as class A, `test_capture_map_accepts_a_clean_tree_far_enough_to_run` as class C (already repaired by 4f0de94f, #2152), and a second lost-worker pair on the s6 corpus test (evidence for #1523). Contract `prompts/bf-1105-streaming-supervisor-cleanup-bound.md`.
- **The Captain sees.** This node no longer turns a gate red on a loaded host, and a nightly that fails one of the three shows it as flake-listed.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C3)

SEARCH (the ASCII tail of the heading `## Era V`, an em dash, `Civilization (Phases 31-36)`; the tail occurs once in `DECISIONS.md`, at `:11` on main `52a97a8f`, and the heading itself does not change, so the result is byte-identical to an anchor on the whole heading):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2230 -- BF-1105: a process-tree test bounds the cleanup it asserts, not the starts before it (YYYY-MM-DD, #2230)
- **The rule.** A test of process cleanup times the cleanup alone, from the moment its subject begins (here the leader's exit) to the return, with a bound below the lifetime of the process that must be killed, so waiting for that process still fails; the starts and readiness before it get deadlines of their own, as premises.
- **Why.** The whole-call bound of 5 s charged three interpreter starts to the cleanup and failed a gate on a loaded host while the cleanup took 0.078 s (#2230); the same shape as the three tests of BF-1094 (#2211).
- **Limits.** One node; the gate wrapper and its supervisor are unchanged; the probes and mutants live outside the repository and are run once, as the campaign of record.

```

## 10. PR body paragraph

> **BF-1105 (#2230): the streaming supervisor's orphan test bound and the weekly flake record.** Three commits in order: the weekly flake-record update (three same-tree pairs found by the check of 2026-12-22: a second lost-worker pair on the s6 corpus test, evidence for #1523; the orphan test; and `test_capture_map_accepts_a_clean_tree_far_enough_to_run`, already repaired by 4f0de94f, #2152; the count pin moves to 52 and 63), then the test edit, then the trackers. `test_streaming_supervisor_kills_resistant_orphan_after_leader_exits` bounds the cleanup, from the leader's exit to the return, at 30 s instead of the whole call at 5 s, and gives the orphan's readiness 30 s; a probe that delays the start by 5.5 s is red on the old text and green on the new, and a supervisor that skips the kill or waits for the orphan still fails. `scripts/run_test_gate.py` and `scripts/_gate_process_supervisor.py` are unchanged. Refs #1523. Refs #2152. Refs #2230.

## 11. What this does not change

- `scripts/run_test_gate.py` and `scripts/_gate_process_supervisor.py` (the job object, the supervisor's tree kill, the reader's 10 s join).
- The other tests of `tests/test_run_test_gate.py` (including the second `time.sleep(60)` orphan at `:2065`), `tests/test_ad1270f_impact_selector.py` and `tests/test_ad1391_s6_bf_corpus.py`.
- The record's `watch` object (the #1967 window stays completed), `schema_notes`, and every entry other than the three; `scripts/gate_flake_record.py`.
- **Shared files:** the flake record is read by the gate wrapper and the nightly scripts (section 8). `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions, anchored on PROGRESS.md's `# ProbOS Progress` heading and on the ASCII tail `Civilization (Phases 31-36)` of DECISIONS.md's Era V heading (the heading keeps its em dash), so a merge that adds an entry below either anchor does not move them; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both headings start with `#2230`, so `scripts/gen_ad_ledger.py` reads neither as an entry head (`:213-217`: after the leading markup is stripped the line must start with `AD-` or `BF-`). No roadmap row (as BF-1094). No new AD.

## 13. Acceptance criteria

- [ ] C1: `--write` added exactly the three pairs; 52 entries and 63 pairs (E1 2 pairs, E2 and E3 one each); F1 green; `last_reviewed` 2026-12-22.
- [ ] Probes as section 5 states, at C1 and at C2; mutants as section 6 states (E5 the one survivor); results recorded with the C2 tree id and the two files' sha256.
- [ ] F2 and F3 green; `gen_ad_ledger.py --check` current.
- [ ] The repaired node passes in the batch's one full canonical broad gate at the lane's worker count.
- [ ] No file under `scripts/` or `src/` changed; no record entry other than the three changed; E1 changed only in `mechanism` (appended) and `evidence`.
- [ ] All added text ASCII, this contract included (Q-K2 anchors on the ASCII tail of the Era V heading, which `DECISIONS.md` keeps with its em dash); `DECISIONS.md` after C3 equals the base with the Q-K2 entry inserted after `:12` and nothing else changed; no added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Test-only change; the test keeps its property and loses only a start-time premise; no shared mutable state; no new private access (the test already calls `gate._run_streaming_command`); no new helper.

**Counts for the build script:** 4 `Q-` headings (Q-1, Q-2, Q-K1, Q-K2) and 4 SEARCH/REPLACE blocks, no new file. Paths per commit: C0 1 (the contract); C1 2 (`docs/development/gate-flake-record.json`, `tests/test_bf1030_flake_record.py`); C2 2 (`tests/test_run_test_gate.py`, `docs/development/gate-flake-record.json`); C3 4 (`PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Record: 52 entries and 63 pairs after C1 and after C2. Probe edits: 2 (S1, S2); mutants: 9 (K, W, E1 to E5, R1, R2).

## 14. Verified Against Codebase (2026-12-22; main `52a97a8f` as read in `G:\tmp\main-read-52a97a8fc`)

```
tests/test_run_test_gate.py:20-35          REPO_ROOT / SCRIPT = scripts/run_test_gate.py; _load_gate_module; gate, module scope
tests/test_run_test_gate.py:1660-1679      _process_exists: PowerShell probe on Windows, raises on a 30 s timeout
tests/test_run_test_gate.py:1824-1882      the test: orphan_code :1830-1837 (SIGTERM ignored :1833, sleep(60) :1836); leader_code :1838-1858
                                           (readiness deadline + 3.0 :1844, leader-exit time :1852); started :1861; finished :1869;
                                           elapsed :1870; started <= leader_exiting <= finished :1877; assert elapsed < 5 :1878-1881;
                                           assert not _process_exists(orphan_pid) :1882
tests/test_run_test_gate.py:1832,1840      "import signal,time\n" and "import subprocess,sys,time\n": one occurrence each (probe anchors)
tests/test_run_test_gate.py:1836,2065      "time.sleep(60)\n": two occurrences (E3 anchors with the line above :1836)
scripts/run_test_gate.py:1174-1259         _run_streaming_command: supervisor :1187; Popen :1195; guard :1232; poll loop :1235-1238;
                                           guard.close() :1240; reader.join(timeout=10) :1241; is_alive raise :1242-1243
scripts/run_test_gate.py:452-479           _ProcessTreeGuard: Windows job :457; close :467-479 (self._windows_job.close() :477; POSIX :479)
scripts/run_test_gate.py:427               the job's limit flag set (LimitFlags = self._KILL_ON_CLOSE)
scripts/run_test_gate.py:2046,2085,3424    _FLAKE_RECORD; _flake_listed; its call
scripts/_gate_process_supervisor.py:16-45  _terminate_child_tree: taskkill /T /F (nt, :17-23); killpg SIGKILL after the leader exited (:24-29)
scripts/_gate_process_supervisor.py:200-225  leader Popen :200; on the leader's exit, POSIX tree kill :213-216
scripts/gate_flake_record.py:44            NEW_ENTRY_MECHANISM
scripts/gate_flake_record.py:87-91         expected_status: R "open"; else "watch" when marked, else "fixed"
scripts/gate_flake_record.py:146-159       status agrees with class and marked; A and C name repaired_by
scripts/gate_flake_record.py:375-394       add_pairs: appends to an existing entry, creates an R/open entry with issue None, sorts by nodeid
scripts/gate_flake_record.py:415           LISTED (status) vs NEW in the check's report
scripts/gate_flake_record.py:426-428       --write; --gates-dir
docs/development/gate-flake-record.json:3  "last_reviewed": "2026-12-21"
docs/development/gate-flake-record.json    50 "nodeid": lines; 60 evidence "tree": lines (Grep counts)
docs/development/gate-flake-record.json:690-717  E1: open, R, marked false, repaired_by [], issue 1523; mechanism ends "evidence on #1523."; 1 pair
tests/test_bf1030_flake_record.py:336-346  committed-record test: valid :341, writer's format :342, counts 50/60 :343, sorted :344, open names an issue :345
tests/test_ad1270f_impact_selector.py:3889,3901  the E3 test; charge=lambda: 10.0
flake-check-0640.txt:5-9                   96 runs, 3 new pairs: LISTED (open) E1, NEW E2, NEW E3; exit 1
scripts/gen_ad_ledger.py:128,132-138       _LEADING_MARKUP_RE; _STATUS_PATTERNS
scripts/gen_ad_ledger.py:213-217           only a line starting AD-/BF- after the markup is an entry head
PROGRESS.md:1-3                            # ProbOS Progress / blank / **BF-1103 ...
DECISIONS.md:11                            the Era V heading; its ASCII tail "Civilization (Phases 31-36)" occurs once (Q-K2's anchor); :12 blank; :13 ### BF-1103 ...
DECISIONS.md:19                            ### #2029 S5 -- BF-1037: ... (the #NNNN heading precedent)
.github/agents/orchestrator.agent.md:176,181  Broad-gate currency; Selected gate status: not in effect
pyproject.toml:193,199                     timeout = 180; addopts -n 16 --dist=loadfile
tests/test_ad1184_ad_ledger.py, tests/test_standing_orders_layout.py   exist (F3)
```

## 15. Absence Verified (2026-12-22)

```
A1  CLAIM: no test or script pins the changed test's text or name
    RUN:   Grep "test_streaming_supervisor_kills_resistant_orphan|kills_resistant_orphan" over the main checkout
    FOUND: tests/test_run_test_gate.py:1824 (the test); prompts/bf-1030-s1c-gate-tooling-repairs.md:45,412,489 (history)
    RUN:   Grep "test_run_test_gate\.py" in tests/
    FOUND: file_durations.json:1461 (file key), duration_scheduler.py:29, test_ad1270f_impact_selector.py:3745, test_ad1391_serial_pass.py:8,32,
           test_bf1006_gate_worker_exit_log.py:6 (prose or other nodes)
    HOLDS: yes

A2  CLAIM: the test and its file carry no process_timing mark
    RUN:   Grep "^pytestmark|process_timing" in tests/test_run_test_gate.py
    FOUND: none
    HOLDS: yes (E2 marked false, class A, status "fixed")

A3  CLAIM: the record holds no entry for E2 or E3 yet, and no BF-1105 text exists on main
    RUN:   Grep "test_live_manifest_holds_at_its_declared_base|test_streaming_supervisor_kills|test_capture_map_accepts_a_clean_tree" in the record
    FOUND: :690, :706 (E1 only)
    RUN:   Grep "BF-1105|#2230" in PROGRESS.md, DECISIONS.md, the record, tests/*.py; Glob prompts/bf-1105*
    FOUND: none
    HOLDS: yes

A4  CLAIM: elapsed has no other use in the test
    RUN:   Grep "elapsed = finished - started|assert elapsed < 5" in tests/test_run_test_gate.py
    FOUND: :1870, :1878
    HOLDS: yes
```

**Not verified (no execution while drafting):** that the orphan holds the supervisor's output pipe on Windows, on which K's exact failure text and W's 60 s wait rest. The reasoning: the leader's prints reach that pipe (the test asserts them at `:1874` and it passes), and the orphan is started by the leader the same way. If W leaves the reference green, report it: E3 and E4 are then unmeasured (not a hard stop; the bound's reason still stands on D2).

## 16. Prior Art and Blind Spots

- **Internal.** BF-1094 (#2211): the same mechanism in three tests, the same record-then-repair order (its D1). BF-1030 S1c (#1967): `_process_exists` raises on a probe timeout, so the final assertion cannot pass on silence. The consult `flake0640`.
- **External.** No search: a test-only repair of ProbOS's own gate-wrapper premises, with no outside analogue. `docs/research/reference-projects.md` not consulted for the same reason (date used 2026-12-22).
- **Blind spots, each decided.** The second `time.sleep(60)` orphan at `:2065` belongs to another test: left out (no recorded failure). The leader's clock and the test's are the same monotonic clock (the base already asserts `started <= leader_exiting <= finished`, `:1877`). The PowerShell liveness probe (up to 30 s) runs after `finished`, so it never counts toward the bound. A readiness that never arrives now costs 30 s instead of 3 s before the failure: accepted.
