# BF-1030 (#1967): make the gate's flaky tests deterministic or mark them, and keep a flake record

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-30

**Status:** ready to build. **Owning issue:** #1967. The PR body says `Refs #1967` and has no `Closes` or `Fixes`. The orchestrator marks #1967 complete itself, under the completion rule in section 9. No commit closes it.
**Base:** main `528a7064` (tree `4d14e70e`), the merge of BF-1009 (#1971). The design consult `q1030-1` read `a787a618`. Between the two, BF-1009 changed 21 files, none of them a gate file or a test this contract touches (`git diff --name-only a787a618..528a7064`). Every citation below was checked again at `528a7064`.
**Number:** BF-1030 is #1967's own number. Nothing new is allocated. The AD ceiling is AD-1391 (`scripts/ad_ceiling.py`, from GitHub issue titles; next AD-1392).
**Orchestrator readings (2026-11-30, after the draft):** the draft could not search GitHub, so the open entries' owners were found afterwards by the orchestrator's duplicate search of all issues (open and closed, with a control), and the contract was revised only where that search changed a fact: section 3 rows 15, 20, 25 and 26, the follow-up paragraph of section 9, blind spots 1 and 2 of section 16, and the `issue` and `mechanism` fields of the record's four open entries. ad963a is #1754 GATE-F1 `[#1720]`. issue1419 is #1820 item bf-985 F3, and its mechanism is known: the JUnit's differing item is a leftover `KnowledgeStore._flush_pending` task. The ci_shard test's `0xC0000005` is #1905 F6. Blind spot 2 is #1876 G1. ad1195 and knowledge_store go to #1876 as a new item G5 at completion. No new follow-up issue is filed for the open entries. The census size is 183 full gates and 51 not passing: the draft's first read of 178 and 47 had missed two directories that hold five more gates (none is a same-tree pair, so the seed is unchanged). **Amended after S1 review round 1 (2026-11-30):** the ci_shard test's docstring (section 1) states the access violation as inferred, not reproduced, and names the assertion that fails first when the dump file is empty; the supervisor test (section 2) ends the supervisor and its child in its `finally` when the body did not finish, which the first review reproduced as a leak under mutant S1-M3; mutation rows S1-M1 to S1-M4 say so. **Amended after S2a review round 1 (2026-11-30):** the marker guard reads files as bytes and skips a source Python cannot parse (section 10), with one more named test (section 7) and mutation rows S2a-M3 and S2a-M4 (section 8). **Amended after S1 review round 2 (2026-11-30):** the supervisor test's cleanup is a stop file that the child polls, not signalling by pid (section 2), and the shutdown test's docstring says which assertion fails for an empty dump file and which for an earlier dump (section 1); mutation row S1-M3 gains its control. Nothing else changed. **Amended after S1 review rounds 1 to 3 and the brake decision (2026-11-30, `Design: suspect`, redesign option C, #1967):** the supervisor test (section 2) is rebuilt: it no longer runs a test, parent script, supervisor, child harness in which it held a handle on neither process it had to clean up. It watches a process it owns, joins the supervisor (which has joined the child) with `sup.wait(timeout=30) == 125`, and its `finally` waits only on processes it holds, plus the child's done file, and attaches what it finds to the test's failure as notes. The shutdown test's docstring says which assertion fails for which earlier dump (section 1). Sections 2 (*Supervisor*), 7, 8 (S1-M3, its control, S1-M4), 13 (criterion 1), 14 and the PROGRESS entry (Section 19) say so. **Amended after the S2b mutation campaign (2026-11-30):** the `class-b-unmarked` case carries the status an unmarked class B entry implies, so only the class B rule refuses it (the first text survived mutant S2b-M7, because the status rule refused the record too); section 15 holds the case and section 8 names the mutant exactly. **Amended after the S1 second brake (2026-11-30, `Design: holds`, split, #1967):** the rebuilt supervisor test (section 2) had its one review round after the redesign, which found a P2 of ordinary reach in its cleanup (the cleanup took any return of the supervisor for a join of its child), and the first brake had said such a finding would split the test off. Slice S1 is now two tests (the shutdown dump and the lowered run). The supervisor's parent-death test is slice S1b: a later slice of #1967 with its own prompt, review and gate, and this batch leaves that test as it is at the base. Sections 2 (a stub), 3 (row 8), 4 (steps 1 and 6), 7, 8 (S1-M3, S1-M4 and the control move to S1b), 9 (completion), 13 (criterion 1), 14 and the PROGRESS entry (Section 19) say so. **Amended after S2b review round 1 (2026-11-30, 8 findings, size findings 0):** F1 (a green run's exit code was taken as every node's pass, so a node it skipped was recorded as passed): the gate plugin's controller also writes `<stem>.passed.jsonl`, the nodes it saw pass (a node that was skipped, xfailed or xpassed, or that failed in any phase, is not a pass; a fault while recording outcomes withholds the whole file), and `find_pairs` takes, for each failed node, the earliest green full gate of its tree whose file lists that node; a green run without a readable file is no evidence. The receipt, `GateResult` and the three manifest fields are unchanged. F2: every JSON reader the batch adds also catches `RecursionError` (valid JSON nested too deep to parse) in its existing degrade or report path. F3: the record script prints through `_say`, which escapes what the console's encoding lacks. F5: `_entry_problems` tests `class` and `status` for membership only when they are strings. F6: the profile bullet says the gate adds no flake-specific retry, and the record's note says an empty `message` means the crash text was unavailable. F4 was already repaired by the S2b mutation-campaign amendment above (`update(marked=False, status="fixed")`). F7 (a falsey `selection` is admitted) and F8 (a failure whose text cannot be rendered is dropped) are injected-only and not regressions: they are recorded as blind spots 9 and 10 of section 16, F7 for #1968's checklist and F8 for the wave's one follow-up. Sections 2, 4, 7, 8 (S2b-M5 reworded; S2b-M9 to S2b-M22), 9, 11, 14, 15 and 16, Sections 11 to 17 and the PROGRESS and DECISIONS entries (Sections 19 and 20) say so.
**Dependencies:** none. In-flight work touching these files: none (the orchestrator's first-hand check, 2026-11-30 03:20Z: open PRs #1953, #1943, #1912 and #1885, remote branches ahead of main and ten other-lane worktrees).
**Estimated tests:**
- S1: 2 tests rewritten (the supervisor's parent-death test is slice S1b, later).
- S2a: 1 test split out, 1 new guard file (4 tests, 10 cases).
- S2b: 1 new file (20 tests, 31 cases), 5 new gate tests, 1 renamed gate test.

Nothing is removed.
**Line endings:** the working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf` for every file touched). The blocks below are LF, so match after normalising. All new text is ASCII except one SEARCH that carries the em dash of `## Era V — Civilization` (section 6, Section 20). Type it exactly as the file has it.
**Scope:** one batch, three Builder milestones (S1, S2a, S2b), three local commits, one canonical gate at the default 12 workers. Nothing under `src/probos` changes, and no runtime code, so the vessel needs no restart. `config/system.yaml` is untouched. The run's success receipt is unchanged.

---

## 1. Problem

The canonical gate fails on unchanged code often enough to cost a 25-minute rerun about once in nine full gates (#1967). The orchestrator's census of the manifests on disk (`logs/architect/inputs/flake-census.txt`, `flake-seed.json`) covers 183 full gates from 2026-08-31 to 2026-11-30 (a first read of 178 had missed two directories that hold five more gates; none of the five is a same-tree pair, so the seed did not change):
- 51 did not pass.
- **21 tests are provably flaky:** each failed in one canonical full gate and passed in another on the same tree. There are 25 such failing/passing pairs, on 14 trees.
- 9 of the 21 are among #1967's 14 named tests and 12 are not.
- The other 5 named tests failed, but never have a passing run on the same tree.

**Three are still open at `528a7064`, with no repair** (consult `q1030-1`, re-verified):

| Test | Mechanism (evidence) |
|---|---|
| `tests/test_ci_shard_pytest_plugin.py:594` | **A different mechanism from the consult's.** The 2026-11-29 failure (bf-1008-b, 12 workers) is `assert 3221225477 == 0` after `1 passed in 0.02s`. 3221225477 is `0xC0000005`, an access violation: the nested pytest crashed during interpreter shutdown, after the test had passed. The plugin's dump timer repeats every second (`scripts/_ci_shard_pytest_plugin.py:267-270`, `repeat=True`). It is re-armed at session finish and at unconfigure (`:291-302`), and nothing cancels it before `Py_Finalize`. pytest's own faulthandler plugin does not cancel it at unconfigure (`_pytest/faulthandler.py:48-59`). CPython's watchdog thread dumps every thread's frames without the GIL (`Modules/faulthandler.c`, `faulthandler_thread` calls `_Py_DumpTracebackThreads(thread.fd, thread.interp, NULL)`). The leftover thread here ends after a fixed 4 s (`BLOCKER`, `tests/test_ci_shard_pytest_plugin.py:528-533`), so a dump can run while that thread exits or while the interpreter finalizes. *Inferred:* the crash text itself was not reproduced. |
| `tests/test_run_test_gate.py:1870` (supervisor parent death) | The parent gives the child at most 5 s to write its pid file, then exits anyway (`:1893-1897`). The test then gives the supervisor 5 s to notice (`:1909-1913`). In that window it needs its 0.1 s poll (`scripts/_gate_process_supervisor.py:217-221`) and a `taskkill /T /F` started afresh (`:19`). Meanwhile every probe of this test starts a PowerShell process (`tests/test_run_test_gate.py:1652-1665`), and all of them compete for a loaded host. The failure was on 2026-09-06 (`assert not True ... _process_exists(79584)`). |
| `tests/test_ad1246_long_run_units.py:610` (lowered run) | A 0.3 s child under a lowered 2.0 s clock (`:627`, `:637`) lost that clock to a slow start: `assert False is True` (wave-1817-1796, 3 workers). `359f0980` repaired two of its file-mates, but not this test. |

**Every other recorded failure predates a repair already at main** (section 3, class C), with two exceptions:
- **Six tests have no repair and no mark.** Five were never named in #1967: ad963a, the two experience_nl_memory recall tests, issue1419 and knowledge_store. The sixth, ad1195, recurred on 2026-11-24.
- **Some tests' verdict is a wall-clock bound on a real process or computation.** For these the bound is the behaviour under test: the BF-893 file, ad822b's criterion 7, bf874's linearity bound and AD-1198's forward budgets.

Nothing records which tests are known flakes, so each red gate is triaged from scratch. Nothing can show #1967's third criterion (20 full gates with no listed flake) either.

## 2. Solution

**Design: holds.** The consult's design stands: one batch with one gate, the A/B/C classes, the flake record, no flake-specific retry, no new dependency and an unchanged receipt. This draft changes four of its inputs, on evidence the consult did not have:
- the ci_shard mechanism (an access violation, not a missing dump);
- M2 leaves S1 (it was repaired, with no recurrence);
- the record's failure texts come from a controller-side file, because a manifest has no per-test text;
- the pass evidence is per node, from a second controller-side file (S2b review round 1, F1): a green run's exit code shows that no node failed, not that a given node ran and passed (the reviewer's real wrapper run skipped the failed node and was recorded as its pass).

- **S1, deterministic fixes (class A).** Two tests change in this batch, and no production code. The third, the supervisor's parent-death test, is slice S1b (section 2).
  - *ci_shard:* the leftover thread waits for the dump it exists to be seen in. It returns once the controller's stack file holds both its own frame and `threading._shutdown` (at most 30 s). It then cancels the dump timer itself, so no dump can run while it exits or while the interpreter finalizes. `cancel_dump_traceback_later` joins the watchdog after its current dump (`Modules/faulthandler.c`).
  - *Supervisor (slice S1b, not in this batch):* the test starts the supervisor itself and gives it the pid of a process it owns, which stands in for the parent (the supervisor reads its parent only through `--parent-pid`). Once the child is up, the test kills and reaps that process, and `sup.wait(timeout=30) == 125` joins the supervisor, which has joined the child. The failure names the child's pid. The cleanup waits only on processes the test holds, plus the child's done file, and never replaces the failure.
  - *Lowered run:* the request is 30 s, lowered to 20 s. A 0.3 s child is then far from its clock. The property under test is unchanged: a lowered run that finishes carries no `wall_clock`.
- **S2a, the `process_timing` marker (class B).** It is registered in `pyproject.toml`'s marker list only (`addopts` untouched). Marks go on:
  - the whole BF-893 file and the AD-1198 cluster gate (module `pytestmark`);
  - AD-1246 M2;
  - bf874's two linearity tests;
  - a new test split out of ad822b's healthy-directory test, which carries the 50 ms budget so the correctness asserts stay unmarked.

  A new AST guard, `tests/test_bf1030_process_timing_marker.py`, refuses a mark without a literal, non-empty `reason=` and pins the marks placed here. **The marker changes nothing in today's gates.** AD-1391 (#1968) is to add the serial pass that runs marked tests.
- **S2b, the flake record.**
  - *The gate plugin's controller writes the failures it saw.* That is `<stem>.failures.jsonl`, beside the collection directory: one JSON object per failed node, with its id, the phase and the crash text. The controller receives every report, including a lost worker's crash report (`xdist/dsession.py:326-329`, `:432-452`).
  - *It also writes the nodes it saw pass,* `<stem>.passed.jsonl`: one JSON string per line, sorted. A node passed when its call phase passed without an xfail mark and none of its phases failed or was skipped, so a skipped, xfailed or xpassed node is never a pass. A fault while recording an outcome withholds the whole file, which the record reads as "no evidence", never as "nothing passed" or "everything passed".
  - *The wrapper adds three trailing optional fields to `GateResult`,* and so to the manifest:
    - `tested_tree`: `git write-tree` in the materialized gate root;
    - `failed_nodeids`: sorted, and null when pytest left no record;
    - `flake_listed`: the failed ids that `docs/development/gate-flake-record.json` lists.

    It prints one console line when a run had failures.
  - *A new stdlib-only `scripts/gate_flake_record.py --check|--write`* groups manifests by `tested_tree`. It finds every failure of a node that a green full gate of the same tree passed: one whose `<stem>.passed.jsonl` lists that node. The pair names the earliest such run.
  - *The committed record holds the 21 seeded tests,* mapped mechanically from `flake-seed.json`.
  - *Two standing-order bullets* say who reviews the record weekly and what a listed failure means.

**Rejected heavier designs** (one line each):
- `pytest-rerunfailures` or any owned rerun. It would hide the recurrence the record exists to catch, collide with the exactly-once proof (`scripts/run_test_gate.py:1391-1418`) and bump the receipt schema. The issue's own item 6 allows a retry only for listed tests, with every rerun reported, so no retry is needed here.
- A serial `process_timing` pass in this batch (S3). See section 3, *Decision: S3*.
- Recording failure texts in the manifest. That would be a fourth field that AD-1391 does not need, and the JUnit already holds the text; the controller file carries it to the record.
- Parsing JUnit `classname::name` back to node ids. That mapping is ambiguous for classes against dotted modules, which is why the census needed a resolver. The controller reports exact node ids. The same holds for checking a candidate pair against the green run's JUnit at pair time (review round 1, F1 option B).
- A file of the nodes a run did *not* pass (skipped, xfailed, xpassed), with absence read as a pass (F1 option A). Absence would still stand for evidence: a node the green run never collected, or a fault that dropped one line, would read as passed. The positive list costs one more file per run, no larger than the `executed_nodeids` the wrapper's `<stem>.collection.json` already holds (`scripts/run_test_gate.py:1432-1440`), since a passed node is an executed one.
- Keeping the exit-code rule and stating the limitation (F1 option C). The reviewer built the false pair with the real wrapper, so the limitation is ordinary reach.
- A new environment variable for the failures path. Every harness that runs the gate plugin nested already overrides or removes `PROBOS_GATE_COLLECTION_DIR` (Absence Verified, A8), so deriving the path from it keeps a nested run out of the outer gate's file by construction.

## 3. Test by test: the 14 named tests and the 12 not named

Classes:
- **A**: made deterministic here.
- **B**: marked `process_timing` with a reason; the serial pass arrives with AD-1391.
- **C**: already repaired at main, by the commit shown.
- **R**: record only, `status: open`, with its mechanism and an issue.

Commit dates are author dates; failure times are the census's.

**#1967's 14 named tests**

| # | Test | Class | Evidence and decision |
|---|---|---|---|
| 1 | bf893 `test_run_command_timeout_ends_the_grandchild` | B (+ C `416e0377`) | Failed at 16 workers on 11-15. `416e0377` gives the start 7.0 s; no failure since. Module mark. |
| 2 | bf893 `test_shell_agent_late_worker_reports_at_the_deadline_not_the_backstop` | B (+ C `416e0377`) | As above. |
| 3 | bf893 `test_shell_agent_worker_started_late_leaves_no_descendant_when_the_timeout_is_reported` | B (+ C `416e0377`) | As above (16 and 3 workers). |
| 4 | bf893 `test_redteam_outer_timeout_ends_rerun` | B (+ C `416e0377`, `e7a47daa`) | Failed once after `416e0377` (11-16, 3 workers, `DID NOT RAISE`), then `e7a47daa` (11-24) gave a 30 s budget. No failure in the 68 full gates since 11-16. |
| 5 | bf893 `test_red_team_rerun_started_late_leaves_no_descendant_when_the_timeout_is_reported` | B (+ C `416e0377`) | Never paired on one tree; module mark. Not in the record (no same-tree pass). |
| 6 | ad1246 `test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true` | **C `a316b4c0` + B** | See *Decision: M2*. |
| 7 | run_test_gate `test_wrapper_hard_death_cleans_command_worktree_registration_and_lock` | C `e7a47daa` | A 60 s handshake, and a failed listing reads as "not yet" (`tests/test_run_test_gate.py:1922-1932`). Both failures predate it. |
| 8 | run_test_gate `test_supervisor_parent_death_terminates_child` | **A (S1b)** | Section 2 (slice S1b, a later slice of #1967; this batch leaves the test as it is at the base). Not in the record (no same-tree pass). |
| 9 | ad567d `test_compute_activation_multiple_accesses` | C `585d00d6` | Holds the tracker's clock. Not in the record. |
| 10 | bf986 `test_the_guard_runs_no_automatic_collection_during_the_test` | C `acd8a823` | The nested pytest died with WinError 10055 (the assertion printed `None`). It reruns on that error only, so an assertion is never rerun. |
| 11 | ad822b `test_validate_healthy_dir_returns_ok` | C `c19367d9` + **split (S2a)** | The budget moves to a new marked test; this node keeps its correctness asserts. |
| 12 | ad1328 `test_live_shell_agrees[C06-cmd]` | C `f1261f0b` | One log per probe. Not in the record. |
| 13 | ad1198 `test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance` | C `9650cafb` + B | 10 s budget; module mark (two real node processes against forward budgets). |
| 14 | ci_shard `test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown` | **A (S1)** | Section 1. Not in the record. |

**The 12 not named** (all in the record):

| # | Test | Class | Decision and reason |
|---|---|---|---|
| 15 | ad1195 `test_real_runtime_persists_routed_member_before_event_log_stops` | **R** | An xdist worker crashed on setup (8 workers, 11-04), and again twice on 11-24 (gw5, then gw1, at 16 workers, each with `pytest::internal`) on a tree with no passing run: all three crashes are in this test's setup. The cause was never recorded: the worker-exit log (BF-1006, `1fc5bccd`, 11-27) did not exist yet. The next crash is diagnosable from it, so record it now and repair it from that evidence. Issue: #1876 (a new item G5, added at completion). |
| 16 | ad1197 `test_an_inbound_signed_body_too_deep_for_rfc8785_is_rejected` | **C `8ea6a608`** | `git show 8ea6a608 -- tests/test_ad1197_signed_envelopes.py` adds `gc_quiet_at_recursion_limit` to this exact test. Its one failure predates that commit. |
| 17 | ad1246 `test_m5_second_long_run_gets_the_inline_clock_when_slots_are_full` | **C `359f0980`** | The diff replaces the fixed 2 s sleep in a 3.5 s budget, the failure's mechanism (`'timed out' is None`), with a release file. |
| 18 | ad1246 `test_lowered_run_that_finishes_carries_no_wall_clock` | **A (S1)** | `359f0980` does not touch it (its units-file hunk is only `test_plan_long_run_turn_time_left_lowers_the_request`). The mechanism is open, and the fix is a three-number change. |
| 19 | ad1246 `test_plan_long_run_turn_time_left_lowers_the_request` | **C `359f0980`** | Holds the planner's clock and asserts exactly 1000.0. |
| 20 | ad963a `test_broadcast_lets_every_crew_speak_once` | **R** | WinError 10055 on setup (3 workers): the host's socket buffers were exhausted. The same error broke bf986's nested run. A retry on setup would be a retry, which is rejected. It is already tracked: #1754 GATE-F1 `[#1720]` (open; its 2026-11-28 comment records the bf986 recurrence), so what exhausts the buffers under the gate stays that item's question. Issue: #1754. |
| 21 | bf874 `test_dm_scanner_stays_linear_on_long_tag_runs[closers]` | **B (S2a)** | `assert elapsed < 1.0` measured 1.324 s at 3 workers. The bound *is* the property (no quadratic scan), so it cannot be made clock-free without removing the test. Its sibling `test_dm_patterns_stay_linear_on_a_long_whitespace_run` (`:275`) has the same shape and is marked too. |
| 22 | bf887 `test_l4_a_resumed_pass_the_watchdog_stops_holds_nothing` | **C `ef93591e`** | `git show ef93591e` changes `test_l4_...` itself (hunks at `:1115` and `:1128`). The one failure predates it (census-ancestry-2). |
| 23 | experience_nl_memory `TestEpisodicMemoryIntegration::test_second_request_can_recall_first` | **R (#1905 F5)** | Deterministic on the TEMP path's token count, not on load. #1905 F5 owns the repair, and that repair must also check about 30 other `MockEpisodicMemory(relevance_threshold=...)` users, which is wider than this batch. It recurred 2026-11-29. |
| 24 | experience_nl_memory `TestShellEpisodicCommands::test_recall_shows_results` | **R (#1905 F5)** | As 23. |
| 25 | issue1419 `test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]` | **R** | The differing item is a leftover `KnowledgeStore._flush_pending` task (the JUnit: `{'tasks': ['Task-26889 <KnowledgeStore._flush_pending>']} != {'tasks': []}`). #1820's item bf-985 F3 owns it and names the mechanism: a startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. This is its second recorded occurrence (2026-11-21, 3 workers; the first was 2026-11-19). No later commit touched the test. Issue: #1820. |
| 26 | knowledge_store `TestWarmBoot::test_warm_boot_restores_trust` | **R** | The worker crashed on setup in the same 11-04 run family as 15; cause not recorded. Issue: #1876 (item G5, with row 15). |

**Decision: M2 leaves S1.** It is class C (`a316b4c0`) plus the B marker.
- All 4 of M2's failures predate `a316b4c0`.
- None of the 10 AD-1246 failures postdates the commit that repaired its own test (census-ancestry-2).
- No AD-1246 test has failed in the 43 full gates since 2026-11-23, 19 of them at 12 workers.

The consult's S1 fix would wrap the private `_PromotedRunSupervisor._enforce` from a test, which is the cross-module private access the Engineering Principles forbid, for a window with no measured recurrence. The marker states the remaining window (2.5 s for a beat before the 3.0 s watchdog), so AD-1391's serial pass takes it. If M2 fails once more on a tree where it also passes, the record lists it and the Architect revisits the A fix.

**Decision: S3 (the serial pass) does not come into BF-1030.**
- **The premise holds.** BF-893 had one failure after `416e0377`, at 3 workers, in a test (`test_redteam_outer_timeout_ends_rerun`) that `e7a47daa` repaired again and that this batch marks. There has been none in the 68 full gates since, 19 of them at 12 workers. The hard-death test has had no failure since `e7a47daa`.
- **The serial pass cannot be built here without a second design.** It needs the gate's "no collection changes" rule (`scripts/run_test_gate.py:1360-1379`) to admit a second pytest run, and AD-1391 part 1 is designing that rule once for its selected gate. Doing it here would design it twice, against a manifest AD-1391 has not yet read.

## 4. Operation order and commits

| Step | Who | What |
|---|---|---|
| 1 | Builder, S1 | Sections 1 and 3 (section 2 is slice S1b: no edit to the supervisor test). Focused: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ci_shard_pytest_plugin.py "tests/test_ad1246_long_run_units.py::test_lowered_run_that_finishes_carries_no_wall_clock" -q -n 0 -p no:randomly`. Then mutation rows S1-M1, S1-M2 and S1-M5 (section 8). Commit 1: `BF-1030 S1: two gate-flaky tests wait on evidence, not a clock (#1967)`. |
| 2 | Builder, S2a | Sections 4-10. Focused: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_process_timing_marker.py tests/test_ad822b_hnsw_validation.py tests/test_bf874_dm_callsign_and_fail_closed.py tests/test_ad1198_admission_wiring.py tests/test_ad1198_cluster_harness_seams.py tests/test_bf893_process_tree.py "tests/test_ad1246_long_run_promotion.py::test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true" -q -n 0 -p no:randomly`, plus `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1198_cluster_gate.py --collect-only -q -n 0` (the marks parse; the gate itself is `slow`). Rows S2a-M1 to S2a-M4. Commit 2: `BF-1030 S2a: the process_timing marker, its guard and the scheduler-bound tests that carry it (#1967)`. |
| 3 | Builder, S2b | Sections 11-15. Focused: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1030_flake_record.py tests/test_run_test_gate.py tests/test_bf1006_gate_worker_exit_log.py tests/test_gate_timing.py tests/test_ad1299_s1a_repair_candidate.py tests/test_standing_orders_layout.py -q -n 0 -p no:randomly`. Then `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check`, which must exit 0: no green run on disk has a `<stem>.passed.jsonl` yet, so no local manifest is pass evidence (if it exits 1, report the pair to the Architect: it is evidence, not a build fault). Rows S2b-M1 to S2b-M22. Commit 3: `BF-1030 S2b: gate manifests record the tested tree and failed nodes, and a flake record lists same-tree flakes (#1967)`. |
| 4 | Orchestrator | One consolidated focused check on the frozen candidate (the three focused commands). Diff Reviewer rounds. Then the canonical gate: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1030 --receipt logs/gates/bf-1030.receipt.json`, at the default 12 workers. Its manifest must show `tested_tree == git rev-parse HEAD^{tree}` and `failed_nodeids == []`. Then `scripts/gate_flake_record.py --check` (exit 0). |
| 5 | Orchestrator | Push one PR (`Refs #1967`), CI, merge. Then the completion steps of section 9 that do not need S1b. |
| 6 | Orchestrator | Slice S1b, after this batch merges: the Architect drafts its prompt from the review record on #1967, then Builder, Diff Reviewer (a delta review of the supervisor test, briefed with the findings of round 4) and its own gate. #1967 stays open until S1b lands (section 9). |

The gate runs the batch head's own wrapper, so it exercises the new fields end to end.

**Diff Reviewer: properties to verify**
- (a) The receipt's key set and every value it records are unchanged.
- (b) A missing or malformed failures file yields `failed_nodeids: null`, never `[]`.
- (c) No new code path changes the wrapper's exit code; every new reader degrades to null, including on valid JSON nested too deep to parse (`RecursionError`), and none catches `BaseException`.
- (d) Every changed test still fails for the defect it guards (the mutation rows).
- (e) No mark lacks a literal reason.
- (f) The seed's 25 pairs equal `flake-seed.json`'s on nodeid, tree, both manifest names and `started_at`.
- (g) A pair's passed side is a green full gate whose controller listed that node as passed; a skipped, xfailed or xpassed node, a missing or unreadable `<stem>.passed.jsonl` and a run with an outcome fault are never pass evidence.
- (h) The record script's output never raises on a node id the console's encoding lacks, and the record it writes stays UTF-8.

The consumers that must accept the change:
- `scripts/wave-orchestrator.ps1` (`Read-GateSuccessReceipt`, `:209-273`);
- `_validate_collection_manifests` (`scripts/run_test_gate.py:1312-1457`);
- `_gate_timing.load_worker_evidence` (`scripts/_gate_timing.py:343`);
- the two `GateResult` constructors in tests (`tests/test_ad1299_s1a_repair_candidate.py:155-165`, `tests/test_bf1006_gate_worker_exit_log.py:224-234`).

## 5. Builder: may and may not

**May:**
- adjust the wording of a comment or docstring that the blocks add, keeping its facts;
- if the committed-record format assertion (`test_the_committed_record_is_valid_canonical_and_holds_the_seed`) fails on whitespace alone, rewrite the record through `json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n"` and report it. No value may change.

**May not:**
- change `addopts`, any other `pyproject.toml` line, the receipt, `_PYTEST_CONTROL_ENV`, `_validate_collection_manifests` or anything under `src/probos`;
- add a dependency, a retry or a skip;
- remove or weaken an existing assertion except as the blocks show;
- edit a test the census did not name;
- change any value copied from `flake-seed.json`;
- add a mark that is not in section 6.

A SEARCH that does not match once is a hard stop: report it to the Architect and do not improvise.

## 6. Implementation

### Section 1: S1, the shutdown-dump test (`tests/test_ci_shard_pytest_plugin.py`)

SEARCH:
```
def test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown(tmp_path: Path) -> None:
    """The #1419 shape: interpreter shutdown joins a non-daemon thread after every pytest hook ran."""
    files = {
        "suite/test_leaves_a_thread.py": (
            "import threading\nimport time\n\n\n" + BLOCKER
            + "def test_leaves_a_non_daemon_thread_behind():\n"
            "    threading.Thread(target=_bf985_blocks_here, args=(4,), daemon=False).start()\n"
        ),
    }
    tree = make_tree(tmp_path / "tree", files, durations=NO_DURATIONS)
    stacks = tmp_path / "stacks"

    result = run_pytest(
        tree, "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
        f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
    )  # fmt: skip

    text = stack_texts(stacks)["faulthandler-controller.txt"]
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"\b1 passed\b", result.stdout)
    assert "_bf985_blocks_here" in text
    assert "_shutdown" in text  # the main thread is in threading._shutdown, after pytest returned
```
REPLACE:
```
# BF-1030 (#1967): the shutdown test's leftover thread. It waits until the controller's stack file holds a dump of
# this function taken while the main thread is in threading._shutdown (at most ``cap`` seconds), then cancels the
# process's dump timer before it returns, so no dump runs while it exits or while the interpreter finalizes.
LEFTOVER_THREAD = (
    "def _bf1030_waits_for_its_dump(path, cap):\n"
    "    deadline = time.monotonic() + cap\n"
    "    while time.monotonic() < deadline:\n"
    "        try:\n"
    "            text = Path(path).read_text(encoding='utf-8', errors='replace')\n"
    "        except OSError:\n"
    "            text = ''\n"
    "        if '_shutdown' in text and '_bf1030_waits_for_its_dump' in text:\n"
    "            break\n"
    "        time.sleep(0.05)\n"
    "    faulthandler.cancel_dump_traceback_later()\n\n\n"
)


def test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown(tmp_path: Path) -> None:
    """The #1419 shape: interpreter shutdown joins a non-daemon thread after every pytest hook ran.

    BF-1030 (#1967): the leftover thread no longer blocks for a fixed 4 s. Observed: bf-1008-b's gate (2026-11-29) saw
    the nested process end 0xC0000005 after "1 passed". Inferred, not reproduced: the plugin's 1 s repeating dump timer
    kept running while the thread exited and the interpreter finalized, and faulthandler's watchdog reads every
    thread's frames without the GIL. The thread now waits for the dump it exists to be seen in, then cancels the timer
    itself; ``cancel_dump_traceback_later`` joins the watchdog after its current dump, so no dump is left running. A
    plugin that stopped dumping before shutdown still fails here: the thread waits out its 30 s and no dump shows
    ``threading._shutdown``. When an earlier dump holds the waiting thread's frame, the ``_shutdown`` assertion fails;
    otherwise (an empty dump file, or a dump taken before that thread started) the thread-frame assertion fails first.
    """
    stacks = tmp_path / "stacks"
    stack_file = stacks / "faulthandler-controller.txt"
    files = {
        "suite/test_leaves_a_thread.py": (
            "import faulthandler\nimport threading\nimport time\nfrom pathlib import Path\n\n\n" + LEFTOVER_THREAD
            + "def test_leaves_a_non_daemon_thread_behind():\n"
            f"    threading.Thread(target=_bf1030_waits_for_its_dump, args=({str(stack_file)!r}, 30), daemon=False).start()\n"
        ),
    }
    tree = make_tree(tmp_path / "tree", files, durations=NO_DURATIONS)

    result = run_pytest(
        tree, "suite", "-q", "-n", "0", *shard_options(1, 1, tmp_path / "evidence"),
        f"--probos-shard-stack-dir={stacks}", "--probos-shard-stall-seconds=1",
    )  # fmt: skip

    text = stack_texts(stacks)["faulthandler-controller.txt"]
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"\b1 passed\b", result.stdout)
    assert "_bf1030_waits_for_its_dump" in text
    assert "_shutdown" in text  # the main thread is in threading._shutdown, after pytest returned
```

`BLOCKER` stays: the stall tests at `:545` and `:575` still use it.

### Section 2: S1b, the supervisor's parent-death test (`tests/test_run_test_gate.py`), not part of this batch

This batch leaves `test_supervisor_parent_death_terminates_child` exactly as it is at the base: the Builder makes no edit to that test and no edit to its helpers. Its rebuilt form, the repair that follows review round 4 and its mutation rows are slice S1b of #1967, a later slice with its own prompt (`prompts/bf-1030-s1b-supervisor-parent-death-test.md`, drafted by the Architect from the review record on #1967, comments 7270010255 and 7270790087), its own review and its own gate. The decision: the second brake of 2026-11-30 (`Design: holds`, split, #1967). #1967 stays open until S1b lands (section 9).

### Section 3: S1, the lowered-run test (`tests/test_ad1246_long_run_units.py`)

SEARCH:
```
    runtime = SimpleNamespace(
        # H-4: the validator refuses a 2 s reach, so this config is built without it.
        config=SimpleNamespace(execution=ExecutionConfig.model_construct(
            enabled=True, scratch_dir=str(tmp_path / "scratch"), max_runtime_seconds=2.0,
        )),
```
REPLACE:
```
    runtime = SimpleNamespace(
        # BF-1030 (#1967): max_runtime_seconds lowers a 30 s request to 20 s (it lowered 5 s to 2 s). A 0.3 s child
        # under the 2 s clock lost it to a slow start under gate load (wave-1817-1796, 3 workers: success was False).
        # The property here is that a lowered run which finishes carries no wall_clock, not how fast a child starts.
        # H-4: the validator refuses a 20 s reach, so this config is built without it.
        config=SimpleNamespace(execution=ExecutionConfig.model_construct(
            enabled=True, scratch_dir=str(tmp_path / "scratch"), max_runtime_seconds=20.0,
        )),
```

SEARCH:
```
        result = await asyncio.wait_for(
            tool.invoke(
                {"code": "import time\ntime.sleep(0.3)\nprint('done')\n", "timeout": 5}, context,
            ),
            timeout=30,
        )
```
REPLACE:
```
        result = await asyncio.wait_for(
            tool.invoke(
                {"code": "import time\ntime.sleep(0.3)\nprint('done')\n", "timeout": 30}, context,
            ),
            timeout=60,
        )
```

SEARCH:
```
        assert planned[0].timeout_seconds == 2.0
```
REPLACE:
```
        assert planned[0].timeout_seconds == 20.0
```

SEARCH:
```
        assert len(records) == 1 and records[0]["timeout_seconds"] == 2.0
```
REPLACE:
```
        assert len(records) == 1 and records[0]["timeout_seconds"] == 20.0
```

The arithmetic is `plan_long_run` (`src/probos/execution/long_runs.py:390-416`). With `INLINE_WALL_CLOCK_SECONDS` patched to 1.0 (`:613` of the test) and `LongRunGrant(None).remaining()` being `inf` (`long_runs.py:109-113`), the applied clock is `max(1.0, min(30, 20, inf)) = 20.0 < 30`. That makes it a lowered plan with reason `max_runtime` (`:415`), as before.

### Section 4: S2a, the marker (`pyproject.toml`)

SEARCH:
```
    "heavy_fixture: tests with expensive setup that should run isolated (BF #466)",
]
```
REPLACE:
```
    "heavy_fixture: tests with expensive setup that should run isolated (BF #466)",
    "process_timing(reason): the verdict depends on the host's scheduler: a real child process that must start, or work that must finish, inside a wall-clock bound; reason names the bound (BF-1030, #1967). It changes nothing in today's gates; AD-1391 (#1968) is to run these in a serial pass",
]
```

### Section 5: S2a, the BF-893 file (`tests/test_bf893_process_tree.py`)

SEARCH:
```
from probos.types import IntentMessage, IntentResult, VerificationResult

_ON_WINDOWS = sys.platform == "win32"
```
REPLACE:
```
from probos.types import IntentMessage, IntentResult, VerificationResult

# BF-1030 (#1967): the whole file is one subject, process trees killed on time. Its slot tests use doubles and run in
# milliseconds; marking them too costs AD-1391's serial pass seconds and keeps the file one unit.
pytestmark = pytest.mark.process_timing(
    reason=(
        "BF-893/BF-981: real process trees must start, time out and be killed inside production deadlines "
        "(3 s to 30 s) on the host's scheduler"
    )
)

_ON_WINDOWS = sys.platform == "win32"
```

### Section 6: S2a, the AD-1198 cluster gate (`tests/test_ad1198_cluster_gate.py`)

SEARCH:
```
pytestmark = [pytest.mark.slow, pytest.mark.heavy_fixture]
```
REPLACE:
```
pytestmark = [
    pytest.mark.slow,
    pytest.mark.heavy_fixture,
    pytest.mark.process_timing(
        reason="AD-1198: two real node processes exchange ZeroMQ forwards against 2 s and 10 s forward budgets (BF-1030)"
    ),
]
```

`tests/test_ad1198_admission_wiring.py:320-321` reads only this file's `FunctionDef` names, and `tests/test_ad1198_cluster_harness_seams.py:3` still states the truth (the module is `slow` and `heavy_fixture`).

### Section 7: S2a, AD-1246 M2 (`tests/test_ad1246_long_run_promotion.py`)

SEARCH:
```
async def test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true(
    tmp_path: Path, conversation_stores: Any,
) -> None:
```
REPLACE:
```
@pytest.mark.process_timing(
    reason="BF-981: the long child must write a beat within 2.5 s of the acknowledgement, before the 3.0 s watchdog"
)
async def test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true(
    tmp_path: Path, conversation_stores: Any,
) -> None:
```

### Section 8: S2a, AD-822b's budget gets its own test (`tests/test_ad822b_hnsw_validation.py`)

SEARCH:
```
def test_validate_healthy_dir_returns_ok(tmp_path: Path) -> None:
    _write_valid_hnsw_dir(tmp_path)
    result = validate_hnsw_files(tmp_path)
    assert result.ok
    assert result.errors == ()
    assert result.dirs_checked == 1
    # Acceptance criterion 7: validation runs in <50ms on healthy dir -- judged on the median, so one call stalled by
    # gate load cannot fail it (#1876 G3: one call took 58.75 ms in a 16-worker gate).
    median, times = _median_ms(lambda: validate_hnsw_files(tmp_path))
    print(f"validate_hnsw_files median {median:.2f}ms of {[round(t, 2) for t in times]}")
    assert median < _BUDGET_MS, f"validation took a median {median:.2f}ms (>{_BUDGET_MS}ms budget): {times}"
```
REPLACE:
```
def test_validate_healthy_dir_returns_ok(tmp_path: Path) -> None:
    _write_valid_hnsw_dir(tmp_path)
    result = validate_hnsw_files(tmp_path)
    assert result.ok
    assert result.errors == ()
    assert result.dirs_checked == 1


@pytest.mark.process_timing(
    reason="AD-822b criterion 7: validating a healthy directory takes under 50 ms (median of 7 calls)"
)
def test_validate_healthy_dir_meets_the_criterion_7_budget(tmp_path: Path) -> None:
    """Acceptance criterion 7, on its own (BF-1030, #1967), so the correctness assertions above never wait on the
    host's scheduler. Judged on the median, so one call stalled by gate load cannot fail it (#1876 G3: one call took
    58.75 ms in a 16-worker gate); what the budget stands for is pinned without a clock by the header-only test."""
    _write_valid_hnsw_dir(tmp_path)
    assert validate_hnsw_files(tmp_path).ok, "premise: the directory is healthy"
    median, times = _median_ms(lambda: validate_hnsw_files(tmp_path))
    print(f"validate_hnsw_files median {median:.2f}ms of {[round(t, 2) for t in times]}")
    assert median < _BUDGET_MS, f"validation took a median {median:.2f}ms (>{_BUDGET_MS}ms budget): {times}"
```

### Section 9: S2a, BF-874's linearity bounds (`tests/test_bf874_dm_callsign_and_fail_closed.py`)

SEARCH:
```
def test_dm_patterns_stay_linear_on_a_long_whitespace_run() -> None:
```
REPLACE:
```
@pytest.mark.process_timing(reason="BF-874: a 40 KB whitespace run is scanned in under 1.0 s (the linearity bound)")
def test_dm_patterns_stay_linear_on_a_long_whitespace_run() -> None:
```

SEARCH:
```
], ids=["openers", "closers", "blocks", "orphans", "spaced-closer"])
def test_dm_scanner_stays_linear_on_long_tag_runs(text: str) -> None:
```
REPLACE:
```
], ids=["openers", "closers", "blocks", "orphans", "spaced-closer"])
@pytest.mark.process_timing(
    reason="BF-874: each adversarial tag run (up to 200 KB) is scanned in under 1.0 s (the linearity bound)"
)
def test_dm_scanner_stays_linear_on_long_tag_runs(text: str) -> None:
```

### Section 10: S2a, the marker guard (`tests/test_bf1030_process_timing_marker.py`, new)

CREATE: tests/test_bf1030_process_timing_marker.py
```
"""BF-1030 (#1967): every ``process_timing`` mark names its bound, and the marks BF-1030 placed stay placed.

``@pytest.mark.process_timing(reason="...")`` marks a test whose verdict depends on the host's scheduler: a real
child process that must start, or work that must finish, inside a wall-clock bound. The marker changes nothing in
today's gates; AD-1391 (#1968) is to run the marked tests in a serial pass. A mark without a reason, with an empty
or computed one, or with a positional argument says nothing about what it waits on, so this guard refuses it.
"""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTS = REPO_ROOT / "tests"
MARKER = "process_timing"

# (file, scope): "<module>" for a pytestmark, otherwise the marked test function.
PLACED = {
    ("tests/test_bf893_process_tree.py", "<module>"),
    ("tests/test_ad1198_cluster_gate.py", "<module>"),
    ("tests/test_ad1246_long_run_promotion.py", "test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true"),
    ("tests/test_ad822b_hnsw_validation.py", "test_validate_healthy_dir_meets_the_criterion_7_budget"),
    ("tests/test_bf874_dm_callsign_and_fail_closed.py", "test_dm_patterns_stay_linear_on_a_long_whitespace_run"),
    ("tests/test_bf874_dm_callsign_and_fail_closed.py", "test_dm_scanner_stays_linear_on_long_tag_runs"),
}


def _is_marker(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == MARKER


def _reason_problem(call: ast.Call) -> str | None:
    if call.args:
        return "takes no positional argument"
    if any(keyword.arg != "reason" for keyword in call.keywords):
        return "takes only reason="
    reasons = [keyword.value for keyword in call.keywords]
    if len(reasons) != 1:
        return "has no reason="
    value = reasons[0]
    if not isinstance(value, ast.Constant) or not isinstance(value.value, str) or not value.value.strip():
        return "has an empty or non-literal reason"
    return None


def scan(source: str | bytes, filename: str) -> tuple[set[str], list[str]]:
    """The scopes of ``source`` that carry the mark ("<module>" or a function name), and every malformed mark.

    Bytes go to the parser as they are, so a PEP 263 encoding declaration is honoured. A source Python cannot parse
    has no mark to check: a test file like that fails collection on its own, and a helper that only names the marker
    (in a comment, say) must not turn this guard red.
    """
    try:
        tree = ast.parse(source, filename=filename)
    except SyntaxError:
        return set(), []
    called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    problems: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and _is_marker(node.func):
            problem = _reason_problem(node)
            if problem is not None:
                problems.append(f"{filename}:{node.lineno}: {MARKER} {problem}")
        elif _is_marker(node) and id(node) not in called:
            problems.append(f"{filename}:{node.lineno}: {MARKER} is used without (reason=...)")
    scopes: set[str] = set()
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "pytestmark" for target in node.targets)
            and any(_is_marker(sub) for sub in ast.walk(node.value))
        ):
            scopes.add("<module>")
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
            _is_marker(sub) for decorator in node.decorator_list for sub in ast.walk(decorator)
        ):
            scopes.add(node.name)
    return scopes, problems


def _marked_files(root: Path = TESTS) -> dict[str, bytes]:
    """Every ``.py`` file under ``root`` whose bytes name the marker, relative path to bytes (the parser decodes them)."""
    found: dict[str, bytes] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        data = path.read_bytes()
        if MARKER.encode() in data:
            found[path.relative_to(root.parent).as_posix()] = data
    return found


def test_every_process_timing_mark_names_its_bound() -> None:
    files = _marked_files()
    assert len(files) >= len({name for name, _ in PLACED}), "premise: the scan sees the marked files"

    problems = [problem for name, data in files.items() for problem in scan(data, name)[1]]

    assert problems == []


def test_the_marks_bf1030_placed_stay_placed() -> None:
    found = {(name, scope) for name, data in _marked_files().items() for scope in scan(data, name)[0]}

    assert PLACED <= found, sorted(PLACED - found)


def test_the_marker_is_registered_with_pytest() -> None:
    config = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    markers = config["tool"]["pytest"]["ini_options"]["markers"]

    assert [line for line in markers if line.split(":", 1)[0].split("(", 1)[0].strip() == MARKER] != []
    assert config["tool"]["pytest"]["ini_options"]["addopts"] == "-n 16 --dist=loadfile", "addopts is untouched"


_PLANTED = {
    "named": ("@pytest.mark.process_timing(reason='a 3 s window')\ndef test_a():\n    pass\n", {"test_a"}, []),
    "bare": ("@pytest.mark.process_timing\ndef test_a():\n    pass\n", {"test_a"}, ["used without"]),
    "no-reason": ("@pytest.mark.process_timing()\ndef test_a():\n    pass\n", {"test_a"}, ["has no reason="]),
    "blank-reason": (
        "@pytest.mark.process_timing(reason='  ')\ndef test_a():\n    pass\n", {"test_a"}, ["empty or non-literal"],
    ),
    "positional": ("@pytest.mark.process_timing('a window')\ndef test_a():\n    pass\n", {"test_a"}, ["positional"]),
    "computed-module": ("pytestmark = [pytest.mark.process_timing(reason=REASON)]\n", {"<module>"}, ["non-literal"]),
    "other-keyword": (
        "@pytest.mark.process_timing(reason='x', strict=True)\ndef test_a():\n    pass\n", {"test_a"}, ["only reason="],
    ),
}


@pytest.mark.parametrize("name", sorted(_PLANTED))
def test_the_guard_reads_each_planted_mark(name: str) -> None:
    body, scopes, needles = _PLANTED[name]

    found_scopes, problems = scan("import pytest\n\n" + body, "planted.py")

    assert found_scopes == scopes
    assert len(problems) == len(needles), problems
    assert all(needle in problem for problem, needle in zip(problems, needles)), problems


def test_the_scan_of_a_tree_reads_declared_encodings_and_skips_what_python_cannot_parse(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "helper.py").write_text("# process_timing\ndef broken(:\n", encoding="utf-8")
    legacy = (
        "# -*- coding: cp1252 -*-\n# process_timing\ncaf\u00e9 = 1\n"
        "@pytest.mark.process_timing(reason='x')\ndef test_a():\n    pass\n"
    )
    (tests / "legacy.py").write_bytes(legacy.encode("cp1252"))

    found = _marked_files(tests)

    assert sorted(found) == ["tests/helper.py", "tests/legacy.py"], "premise: both files name the marker"
    assert scan(found["tests/helper.py"], "tests/helper.py") == (set(), [])
    assert scan(found["tests/legacy.py"], "tests/legacy.py") == ({"test_a"}, [])
```

The guard file names `MARKER` only as a string, so it never matches itself (`_is_marker` looks for an `ast.Attribute` named `process_timing`). The planted sources are string constants.

The scan reads each file as bytes and leaves the decoding to the parser, and a source Python cannot parse carries no mark to check (S2a review round 1, 2026-11-30, injected-only: the first text of this guard decoded files as UTF-8 with replacement characters and parsed them unconditionally, so a helper that names the marker and either declares another encoding or does not parse would have turned both repository scans red; the orchestrator's census found none of the 1,973 Python files under `tests/` affected). The new test plants both shapes in a temporary tree. The declared-encoding source uses a non-ASCII identifier, because a replacement character in a string literal or a comment parses and would not tell the two readings apart.

### Section 11: S2b, the gate plugin's failure record (`scripts/_gate_pytest_plugin.py`)

SEARCH:
```
def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    terminal = report.when == "call" or (
        report.when in {"setup", "teardown"} and (report.failed or report.skipped)
    )
    if terminal:
        _EXECUTED_NODES.add(report.nodeid)
    _guarded(_note_report_duration, report)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _guarded(_note_event, "session_finish")
    worker_input = getattr(session.config, "workerinput", None)
    output_dir = os.environ.get("PROBOS_GATE_COLLECTION_DIR")
    if not isinstance(worker_input, dict) or not output_dir:
        return
```
REPLACE:
```
# BF-1030 (#1967): the failures the controller saw, for the gate flake record. Only the controller
# writes them: it receives every report, a lost worker's crash report included (xdist's
# handle_crashitem). At its session finish it writes one JSON object per failed node (the node id,
# the phase of its first failure and that failure's crash text), in node order, to
# ``<collection directory>.failures.jsonl``: beside the directory, so the worker files inside it
# and their readers are unchanged. The wrapper names the directory ``<stem>.collection-workers``,
# so the file is ``<stem>.failures.jsonl`` beside the manifest ``<stem>.json``, and it reads the
# file for the manifest's ``failed_nodeids``. Measurement only: a fault drops the record or the
# file, which the wrapper reads as "no record" (null), never as "no failures".
_FAILURES: dict[str, dict[str, str]] = {}
_FAILURES_SUFFIX = ".failures.jsonl"
_FAILURE_TEXT_LIMIT = 500
# BF-1030 (#1967), S2b review round 1: the nodes the controller saw pass, the record's pass evidence. A
# green run's exit code shows that no node failed, not that a given node ran and passed: it may have
# been skipped, xfailed or xpassed. A node passed when its call phase passed without an xfail mark and
# none of its phases failed or was skipped. The controller writes them, sorted, one JSON string per
# line, to ``<collection directory>.passed.jsonl`` (``<stem>.passed.jsonl``). A fault while recording an
# outcome withholds the whole file, which the record reads as "no evidence", never as "nothing passed"
# or "everything passed".
_PASSED_SUFFIX = ".passed.jsonl"
_PASSED_CALLS: set[str] = set()
_NOT_PASSED: set[str] = set()
_OUTCOME_FAULTS = 0


def _failure_text(report: Any) -> str:
    """The crash message of a failed report, or its representation's last line; at most 500 characters."""
    longrepr = getattr(report, "longrepr", None)
    message = getattr(getattr(longrepr, "reprcrash", None), "message", None)
    if not isinstance(message, str) or not message.strip():
        lines = [line for line in str(longrepr or "").splitlines() if line.strip()]
        message = lines[-1] if lines else ""
    return message[:_FAILURE_TEXT_LIMIT]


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


def _note_outcome(report: Any) -> None:
    """Record whether a report shows its node passing; a fault withholds the passed file (measurement only)."""
    global _OUTCOME_FAULTS
    try:
        nodeid = str(report.nodeid)
        # pytest marks an xfailed or xpassed report with ``wasxfail`` (_pytest/skipping.py); neither is a pass.
        if report.failed or report.skipped or hasattr(report, "wasxfail"):
            _NOT_PASSED.add(nodeid)
        elif report.when == "call" and report.passed:
            _PASSED_CALLS.add(nodeid)
    except Exception:
        _OUTCOME_FAULTS += 1


def _failures_body() -> str:
    return "".join(
        json.dumps(_FAILURES[nodeid], sort_keys=True, ensure_ascii=True) + "\n" for nodeid in sorted(_FAILURES)
    )


def _passed_body() -> str | None:
    """The passed file's text, or None after an outcome fault: no file, so this run is no pass evidence."""
    if _OUTCOME_FAULTS:
        return None
    return "".join(json.dumps(nodeid, ensure_ascii=True) + "\n" for nodeid in sorted(_PASSED_CALLS - _NOT_PASSED))


def _write_beside(collection_dir: Path, suffix: str, build: Callable[[], str | None]) -> None:
    """Write what ``build`` returns beside ``collection_dir`` under ``suffix``, atomically; nothing for None.

    Never raises (measurement only): ``build`` runs inside the guard, and a fault leaves no file.
    """
    try:
        body = build()
        if body is None:
            return
        target = collection_dir.with_suffix(suffix)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(body, encoding="utf-8")
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    except Exception:
        return


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    terminal = report.when == "call" or (
        report.when in {"setup", "teardown"} and (report.failed or report.skipped)
    )
    if terminal:
        _EXECUTED_NODES.add(report.nodeid)
    _guarded(_note_report_duration, report)
    _note_failure(report)
    _note_outcome(report)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    _guarded(_note_event, "session_finish")
    worker_input = getattr(session.config, "workerinput", None)
    output_dir = os.environ.get("PROBOS_GATE_COLLECTION_DIR")
    if not output_dir:
        return
    if not isinstance(worker_input, dict):
        _write_beside(Path(output_dir), _FAILURES_SUFFIX, _failures_body)
        _write_beside(Path(output_dir), _PASSED_SUFFIX, _passed_body)
        return
```

The worker branch below this point (`:195-222`) is unchanged, so every worker file keeps exactly its keys (`tests/test_gate_timing.py:41-52`, `:357-369`). `_note_failure` and `_note_outcome` run in workers too; a worker never writes either file. `_note_failure`, `_note_outcome` and `_write_beside` swallow `Exception` and let `BaseException` (`KeyboardInterrupt`, `SystemExit`) propagate. The swallow tier is justified because this is measurement only: the wrapper reads a missing failures file as null, and the record reads a missing passed file as no evidence, which is honest. `Callable` is already imported (`scripts/_gate_pytest_plugin.py:12`). `hasattr(report, "wasxfail")` is pytest's own test for an xfail outcome (`_pytest/skipping.py:316`); xdist carries the attribute to the controller, because `_report_to_json` copies the report's `__dict__` (`_pytest/reports.py:596`) and `TestReport.__init__` restores extra keys (`:378`). The passed file is no larger than the `executed_nodeids` list the wrapper already writes to `<stem>.collection.json` (`scripts/run_test_gate.py:1438`).

### Section 12: S2b, the wrapper's three manifest fields (`scripts/run_test_gate.py`)

SEARCH:
```
    # A failed run has no receipt, and its triage starts from these.
    temp_volume: str | None = None
    worker_exit_log_path: str | None = None
```
REPLACE:
```
    # A failed run has no receipt, and its triage starts from these.
    temp_volume: str | None = None
    worker_exit_log_path: str | None = None
    # BF-1030 (#1967): the flake record's inputs. ``tested_tree`` is the tree object the run tested
    # (``git write-tree`` in the materialized root). ``failed_nodeids`` lists the node ids the pytest
    # controller saw fail, sorted: null when pytest did not run or left no record, [] when none failed.
    # ``flake_listed`` lists those of them that docs/development/gate-flake-record.json holds (null when
    # either side is unavailable). The success receipt records none of the three.
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None
    flake_listed: list[str] | None = None
```

SEARCH:
```
def _write_manifest(path: Path, result: GateResult) -> None:
    path.write_text(
        json.dumps(asdict(result), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
```
REPLACE:
```
def _write_manifest(path: Path, result: GateResult) -> None:
    path.write_text(
        json.dumps(asdict(result), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


# BF-1030 (#1967): scripts/_gate_pytest_plugin.py writes the controller's failures to
# ``<collection directory>.failures.jsonl``, which is ``<stem>.failures.jsonl`` beside the manifest.
_FAILURES_SUFFIX = ".failures.jsonl"
_FLAKE_RECORD = Path("docs") / "development" / "gate-flake-record.json"


def _tested_tree(gate_root: Path) -> str | None:
    """The tree object this run tests: ``git write-tree`` of the materialized root's index.

    A full gate refuses an index that differs from HEAD, so there it is ``HEAD^{tree}``; a
    preflight-only run includes the staged diff. Measurement only: None when git cannot write it.
    """
    try:
        tree = _git_bytes(gate_root, "write-tree").decode().strip()
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None
    return tree or None


def _read_failed_nodeids(failures_path: Path) -> list[str] | None:
    """The node ids the pytest controller saw fail, sorted; None when it left no readable record.

    A missing or malformed file is None ("unknown"), never [] ("none failed"): only a file the
    controller wrote, empty or not, says what failed. A line of valid JSON nested too deep to parse
    raises RecursionError, not ValueError, and is malformed too.
    """
    try:
        lines = failures_path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    nodeids: set[str] = set()
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if not isinstance(record, dict) or not isinstance(record.get("nodeid"), str):
            return None
        nodeids.add(record["nodeid"])
    return sorted(nodeids)


def _flake_listed(repo_root: Path, failed_nodeids: list[str] | None) -> list[str] | None:
    """The failed node ids the flake record lists, in their order; None when either side is unavailable.

    The record is read from the source checkout, which the gate refuses to let change while it runs.
    A record nested too deep to parse (RecursionError) is unavailable, like any other unreadable one.
    """
    if failed_nodeids is None:
        return None
    try:
        record = json.loads((repo_root / _FLAKE_RECORD).read_text(encoding="utf-8"))
        listed = {entry["nodeid"] for entry in record["entries"]}
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return [nodeid for nodeid in failed_nodeids if nodeid in listed]


def _flake_line(
    *, pytest_ran: bool, failed_nodeids: list[str] | None, flake_listed: list[str] | None
) -> str | None:
    """The console line that names a run's failures and which of them the flake record lists."""
    if failed_nodeids is None:
        return "Flake record: the pytest controller left no failure record\n" if pytest_ran else None
    if not failed_nodeids:
        return None
    count = "an unknown number (the record is unreadable)" if flake_listed is None else str(len(flake_listed))
    names = ", ".join(flake_listed or []) or "none"
    return f"Flake record: {len(failed_nodeids)} failed, {count} listed in {_FLAKE_RECORD.as_posix()}: {names}\n"
```

SEARCH:
```
    worker_exit_log_path = junit_path.with_suffix(".workers.jsonl")
```
REPLACE:
```
    worker_exit_log_path = junit_path.with_suffix(".workers.jsonl")
    failures_path = collection_dir.with_suffix(_FAILURES_SUFFIX)
```

SEARCH:
```
    junit_totals: JUnitTotals | None = None
    collection_totals: CollectionTotals | None = None

    try:
        with log_path.open("x", encoding="utf-8") as log, GateLock(lock_path):
```
REPLACE:
```
    junit_totals: JUnitTotals | None = None
    collection_totals: CollectionTotals | None = None
    tested_tree: str | None = None
    failed_nodeids: list[str] | None = None

    try:
        with log_path.open("x", encoding="utf-8") as log, GateLock(lock_path):
```

SEARCH:
```
                ) as gate_root:
                    snapshot_before = _snapshot_tree(gate_root)
```
REPLACE:
```
                ) as gate_root:
                    snapshot_before = _snapshot_tree(gate_root)
                    tested_tree = _tested_tree(gate_root)
```

SEARCH:
```
                            wrapper_exit_code = pytest_exit_code
                            if junit_path.exists():
```
REPLACE:
```
                            wrapper_exit_code = pytest_exit_code
                            failed_nodeids = _read_failed_nodeids(failures_path)
                            if junit_path.exists():
```

SEARCH:
```
        log_text = (
            log_path.read_text(encoding="utf-8", errors="replace")
            if log_path.exists()
            else ""
        )
        result = GateResult(
```
REPLACE:
```
        flake_listed = _flake_listed(repo_root, failed_nodeids)
        log_text = (
            log_path.read_text(encoding="utf-8", errors="replace")
            if log_path.exists()
            else ""
        )
        result = GateResult(
```

SEARCH:
```
            worker_exit_log_path=(
                str(worker_exit_log_path.relative_to(repo_root))
                if worker_exit_log_path.exists()
                else None
            ),
        )
        _write_manifest(manifest_path, result)
```
REPLACE:
```
            worker_exit_log_path=(
                str(worker_exit_log_path.relative_to(repo_root))
                if worker_exit_log_path.exists()
                else None
            ),
            tested_tree=tested_tree,
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
        )
        _write_manifest(manifest_path, result)
```

SEARCH:
```
        if duration_budget is not None:
            _write_console(_duration_budget_line(duration_budget))
```
REPLACE:
```
        flake_line = _flake_line(
            pytest_ran=pytest_exit_code is not None,
            failed_nodeids=failed_nodeids,
            flake_listed=flake_listed,
        )
        if flake_line is not None:
            _write_console(flake_line)
        if duration_budget is not None:
            _write_console(_duration_budget_line(duration_budget))
```

No exit code depends on any of the three fields. The two readers catch `RecursionError` (review round 1, F2: the reviewer replayed green artifacts with a too-deep failures line and got exit 5 with no receipt), and nothing wider: `RecursionError` is a `RuntimeError`, not a `ValueError`, and `KeyboardInterrupt` and `SystemExit` still propagate. The wrapper's other JSON readers (`_validate_collection_manifests`, `_count_lost_workers`) predate this batch and are unchanged. The wrapper does not read `<stem>.passed.jsonl`; only the record script does. `git write-tree` in the materialized root writes only objects (and the index's cache tree), so `_snapshot_tree`'s head, porcelain status and staged diff are unchanged. `_committed_tree_error` already runs it on the source root (`:497`). The flake line goes to the console only, never into the log `_extract_summary` reads, and it does not match `_SUMMARY_RE` (`:87-91`: no `in <seconds>`).

### Section 13: S2b, the record script (`scripts/gate_flake_record.py`, new)

CREATE: scripts/gate_flake_record.py
```
"""BF-1030 (#1967): the gate flake record, the tests that failed and passed on one tested tree.

``--check`` reads the canonical gate manifests in ``logs/gates/`` (or the manifests named on the
command line) and the record, ``docs/development/gate-flake-record.json``. It lists every failure
of a node that a green run of the same ``tested_tree`` contradicts, unless the record already holds
that failure as evidence, and exits 1 when it lists one, 0 when it lists none and 2 when the record
itself is invalid. ``--write`` adds what ``--check`` lists: a node the record does not hold becomes
an ``open`` entry for the Architect to classify, and a listed node gains the pair as evidence. It
writes only when it adds something, and exits 0 (2 for an invalid record).

A run passes a node only when it is a green full gate (``wrapper_exit_code`` 0, not preflight-only)
and its controller's ``<stem>.passed.jsonl`` lists that node. The exit code shows that no node
failed, not that this node ran and passed: it may have been skipped, xfailed or xpassed. A green run
whose passed file is missing or unreadable passes no node (no evidence, never a false pair), and a
pair names the earliest green run of the tree that passed the node. Skipped without an
error: a preflight-only run, a manifest written before BF-1030 (no ``tested_tree``), one whose
``tested_tree`` is null, and one that carries a ``selection`` (a name reserved for AD-1391's
selected gate, which runs a subset). Reported, then skipped, without stopping the check: a manifest
that cannot be read or contradicts itself; JSON nested too deep to parse is unreadable too. Output
escapes a character the console's encoding lacks; the record is always written as UTF-8. Standard
library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
RECORD_PATH = REPO_ROOT / "docs" / "development" / "gate-flake-record.json"
GATES_DIR = REPO_ROOT / "logs" / "gates"
SCHEMA_VERSION = 1
STATUSES = frozenset({"open", "fixed", "watch"})
CLASSES = frozenset({"A", "B", "C", "R"})
# scripts/_gate_pytest_plugin.py writes the controller's failures, and the nodes it saw pass, beside the
# manifest under these suffixes.
FAILURES_SUFFIX = ".failures.jsonl"
PASSED_SUFFIX = ".passed.jsonl"
NEW_ENTRY_MECHANISM = "unclassified: added by scripts/gate_flake_record.py --write; the Architect classifies it"
_OBJECT_ID = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MESSAGE_LIMIT = 500
_NOT_MANIFESTS = (".receipt.json", ".collection.json")


@dataclass(frozen=True)
class Run:
    """One canonical gate run, as the flake record needs it."""

    manifest: str
    label: str
    started_at: str
    head: str
    workers: int | None
    tested_tree: str
    green: bool
    failed: tuple[str, ...]
    messages: dict[str, str] = field(default_factory=dict)
    # The controller's record of the nodes it saw pass; read only for a tree with a failure (find_pairs).
    passed_file: Path | None = None

    def side(self) -> dict[str, Any]:
        """The run as one side of an evidence pair."""
        return {
            "manifest": self.manifest,
            "label": self.label,
            "started_at": self.started_at,
            "head": self.head,
            "workers": self.workers,
        }


@dataclass
class Loaded:
    """The manifests read: the usable runs, the skipped file names and the unreadable ones with why."""

    runs: list[Run] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    unreadable: list[str] = field(default_factory=list)


def expected_status(entry_class: str, marked: bool) -> str:
    """The status an entry's class and mark imply: R is open; otherwise watch when marked, else fixed."""
    if entry_class == "R":
        return "open"
    return "watch" if marked else "fixed"


def _side_problems(where: str, side: object, *, failed: bool) -> list[str]:
    if not isinstance(side, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    for key in ("manifest", "label", "started_at"):
        if not isinstance(side.get(key), str) or not side[key]:
            problems.append(f"{where}.{key} is not a non-empty string")
    head = side.get("head")
    if not isinstance(head, str) or not _OBJECT_ID.match(head):
        problems.append(f"{where}.head is not a commit id")
    workers = side.get("workers")
    if workers is not None and (type(workers) is not int or workers < 1):
        problems.append(f"{where}.workers is not a positive integer or null")
    if failed and not isinstance(side.get("message"), str):
        problems.append(f"{where}.message is not a string")
    return problems


def _pair_problems(where: str, pair: object) -> list[str]:
    if not isinstance(pair, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    tree = pair.get("tree")
    if not isinstance(tree, str) or not _OBJECT_ID.match(tree):
        problems.append(f"{where}.tree is not a tree id")
    problems.extend(_side_problems(f"{where}.failed", pair.get("failed"), failed=True))
    problems.extend(_side_problems(f"{where}.passed", pair.get("passed"), failed=False))
    return problems


def _entry_problems(where: str, entry: object, seen: set[str]) -> list[str]:
    if not isinstance(entry, dict):
        return [f"{where} is not an object"]
    problems: list[str] = []
    nodeid = entry.get("nodeid")
    if not isinstance(nodeid, str) or "::" not in nodeid:
        problems.append(f"{where}.nodeid is not a pytest node id")
    elif nodeid in seen:
        problems.append(f"{where}.nodeid repeats {nodeid}")
    else:
        seen.add(nodeid)
    entry_class, marked, status = entry.get("class"), entry.get("marked"), entry.get("status")
    # The record is edited by hand, so a value may be a list or an object, which a set-membership test would
    # refuse with TypeError instead of a diagnostic: only a string is tested for membership, once, here.
    class_ok = isinstance(entry_class, str) and entry_class in CLASSES
    status_ok = isinstance(status, str) and status in STATUSES
    if not class_ok:
        problems.append(f"{where}.class is not one of {sorted(CLASSES)}")
    if type(marked) is not bool:
        problems.append(f"{where}.marked is not true or false")
    if not status_ok:
        problems.append(f"{where}.status is not one of {sorted(STATUSES)}")
    if class_ok and type(marked) is bool:
        implied = expected_status(entry_class, marked)
        if entry_class == "B" and not marked:
            problems.append(f"{where}: a class B entry is marked process_timing")
        elif status_ok and status != implied:
            problems.append(f"{where}.status is {status!r}; class {entry_class} with marked={marked} is {implied!r}")
    mechanism = entry.get("mechanism")
    if not isinstance(mechanism, str) or not mechanism.strip():
        problems.append(f"{where}.mechanism is not a non-empty string")
    repaired = entry.get("repaired_by")
    if not isinstance(repaired, list) or not all(isinstance(item, str) and item.strip() for item in repaired):
        problems.append(f"{where}.repaired_by is not a list of non-empty strings")
    elif class_ok and entry_class in {"A", "C"} and not repaired:
        problems.append(f"{where}: a class {entry_class} entry names its repair in repaired_by")
    issue = entry.get("issue")
    if issue is not None and (type(issue) is not int or issue < 1):
        problems.append(f"{where}.issue is not an issue number or null")
    evidence = entry.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        problems.append(f"{where}.evidence is not a non-empty list")
        return problems
    for number, pair in enumerate(evidence):
        problems.extend(_pair_problems(f"{where}.evidence[{number}]", pair))
    return problems


def _watch_problems(watch: object) -> list[str]:
    if watch is None:
        return []
    if not isinstance(watch, dict):
        return ["watch is not an object"]
    problems: list[str] = []
    if type(watch.get("issue")) is not int:
        problems.append("watch.issue is not an issue number")
    runs = watch.get("required_consecutive_runs")
    if type(runs) is not int or runs < 1:
        problems.append("watch.required_consecutive_runs is not a positive integer")
    after = watch.get("after_commit")
    if after is not None and (not isinstance(after, str) or not _OBJECT_ID.match(after)):
        problems.append("watch.after_commit is not a commit id or null")
    if not isinstance(watch.get("rule"), str) or not watch["rule"].strip():
        problems.append("watch.rule is not a non-empty string")
    return problems


def validate_record(record: object) -> list[str]:
    """Every way ``record`` breaks schema version 1; an empty list when it is valid."""
    if not isinstance(record, dict):
        return ["the record is not a JSON object"]
    problems: list[str] = []
    if record.get("schema_version") != SCHEMA_VERSION:
        problems.append(f"schema_version is not {SCHEMA_VERSION}")
    reviewed = record.get("last_reviewed")
    if not isinstance(reviewed, str) or not _DATE.match(reviewed):
        problems.append("last_reviewed is not a YYYY-MM-DD date")
    problems.extend(_watch_problems(record.get("watch")))
    entries = record.get("entries")
    if not isinstance(entries, list):
        problems.append("entries is not a list")
        return problems
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        problems.extend(_entry_problems(f"entries[{index}]", entry, seen))
    return problems


def _workers(command: object) -> int | None:
    if not isinstance(command, list) or "-n" not in command:
        return None
    index = command.index("-n") + 1
    if index >= len(command):
        return None
    try:
        workers = int(command[index])
    except (TypeError, ValueError):
        return None
    return workers if workers >= 1 else None


def _messages(path: Path) -> dict[str, str]:
    """Each failed node's crash text from the controller's failures file; empty when it is gone or unreadable."""
    found: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return found
    for line in lines:
        try:
            record = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(record, dict) and isinstance(record.get("nodeid"), str) and isinstance(record.get("message"), str):
            found.setdefault(record["nodeid"], record["message"][:_MESSAGE_LIMIT])
    return found


def read_passed(path: Path) -> frozenset[str] | None:
    """The node ids the controller saw pass, from its passed file; None when it is gone or unreadable.

    None is "no evidence", never "nothing passed": a run without a readable file passes no node.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None
    nodes: set[str] = set()
    for line in lines:
        try:
            node = json.loads(line)
        except (ValueError, RecursionError):
            return None
        if not isinstance(node, str):
            return None
        nodes.add(node)
    return frozenset(nodes)


def load_run(path: Path) -> Run | None:
    """The run ``path`` records, or None for a manifest the record skips. Raises ValueError when it is unusable."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise ValueError(f"unreadable: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("not a JSON object")
    tree = payload.get("tested_tree")
    if tree is None or payload.get("preflight_only") is not False or payload.get("selection"):
        return None
    if not isinstance(tree, str) or not _OBJECT_ID.match(tree):
        raise ValueError("tested_tree is not a tree id")
    failed = payload.get("failed_nodeids")
    if failed is not None and (not isinstance(failed, list) or not all(isinstance(node, str) for node in failed)):
        raise ValueError("failed_nodeids is not a list of node ids")
    green = payload.get("wrapper_exit_code") == 0
    if green and failed:
        raise ValueError("a green run records failed nodes")
    snapshot = payload.get("snapshot_before")
    head = snapshot.get("head") if isinstance(snapshot, dict) else None
    if not isinstance(head, str) or not _OBJECT_ID.match(head):
        raise ValueError("snapshot_before.head is not a commit id")
    label, started_at = payload.get("label"), payload.get("started_at")
    if not isinstance(label, str) or not isinstance(started_at, str):
        raise ValueError("label or started_at is not a string")
    nodes = tuple(sorted(set(failed or ())))
    return Run(
        manifest=path.name,
        label=label,
        started_at=started_at,
        head=head,
        workers=_workers(payload.get("command")),
        tested_tree=tree,
        green=green,
        failed=nodes,
        messages=_messages(path.with_suffix(FAILURES_SUFFIX)) if nodes else {},
        passed_file=path.with_suffix(PASSED_SUFFIX),
    )


def manifest_paths(gates_dir: Path) -> list[Path]:
    """The gate manifests in ``gates_dir``: every ``*.json`` that is not a receipt or a collection artifact."""
    if not gates_dir.is_dir():
        return []
    return sorted(path for path in gates_dir.glob("*.json") if not path.name.endswith(_NOT_MANIFESTS))


def load_runs(paths: Sequence[Path]) -> Loaded:
    loaded = Loaded()
    for path in paths:
        try:
            run = load_run(path)
        except ValueError as exc:
            loaded.unreadable.append(f"{path.name}: {exc}")
            continue
        if run is None:
            loaded.skipped.append(path.name)
        else:
            loaded.runs.append(run)
    return loaded


def find_pairs(runs: Sequence[Run]) -> list[tuple[str, dict[str, Any]]]:
    """(node id, evidence pair) for each failure of a node that a green run of the same tested tree passed.

    A green run passes a node only when its controller's passed file lists it (``read_passed``): the
    exit code shows that no node failed, not that this node ran and passed. The pair names the
    earliest green run of that tree that passed the node, as the seed does. Passed files are read only
    for a tree with a failure, one tree at a time.
    """
    by_tree: dict[str, list[Run]] = {}
    for run in runs:
        by_tree.setdefault(run.tested_tree, []).append(run)
    pairs: list[tuple[str, dict[str, Any]]] = []
    for tree in sorted(by_tree):
        group = sorted(by_tree[tree], key=lambda run: (run.started_at, run.manifest))
        failures = [(run, nodeid) for run in group for nodeid in run.failed]
        if not failures:
            continue
        passes = [
            (run, read_passed(run.passed_file)) for run in group if run.green and run.passed_file is not None
        ]
        for run, nodeid in failures:
            witness = next((green for green, passed in passes if passed is not None and nodeid in passed), None)
            if witness is None:
                continue
            pairs.append(
                (
                    nodeid,
                    {
                        "tree": tree,
                        "failed": {**run.side(), "message": run.messages.get(nodeid, "")},
                        "passed": witness.side(),
                    },
                )
            )
    return pairs


def new_pairs(
    record: dict[str, Any], pairs: Sequence[tuple[str, dict[str, Any]]]
) -> list[tuple[str, dict[str, Any]]]:
    """The pairs whose failure the record does not already hold as evidence for that node."""
    known = {
        (entry["nodeid"], pair["failed"]["manifest"]) for entry in record["entries"] for pair in entry["evidence"]
    }
    return [(nodeid, pair) for nodeid, pair in pairs if (nodeid, pair["failed"]["manifest"]) not in known]


def add_pairs(record: dict[str, Any], pairs: Sequence[tuple[str, dict[str, Any]]]) -> None:
    """Add each pair to its node's entry, creating an open entry for a node the record does not hold."""
    entries = {entry["nodeid"]: entry for entry in record["entries"]}
    for nodeid, pair in pairs:
        entry = entries.get(nodeid)
        if entry is None:
            entry = {
                "nodeid": nodeid,
                "status": "open",
                "class": "R",
                "marked": False,
                "repaired_by": [],
                "issue": None,
                "mechanism": NEW_ENTRY_MECHANISM,
                "evidence": [],
            }
            record["entries"].append(entry)
            entries[nodeid] = entry
        entry["evidence"].append(pair)
    record["entries"].sort(key=lambda entry: entry["nodeid"])


def _say(line: str) -> None:
    """Print ``line``, writing a character the console's encoding lacks as an escape instead of raising.

    A Windows console without UTF-8 mode is cp1252, and a node id may hold any character.
    """
    encoding = sys.stdout.encoding or "utf-8"
    print(line.encode(encoding, "backslashreplace").decode(encoding))


def _report(loaded: Loaded, pairs: Sequence[tuple[str, dict[str, Any]]], record: dict[str, Any]) -> None:
    statuses = {entry["nodeid"]: entry["status"] for entry in record["entries"]}
    _say(
        f"gate flake record: {len(loaded.runs)} run(s) with a tested tree, {len(loaded.skipped)} skipped, "
        f"{len(loaded.unreadable)} unreadable; {len(pairs)} new pair(s)"
    )
    for problem in loaded.unreadable:
        _say(f"UNREADABLE {problem}")
    for nodeid, pair in pairs:
        state = f"LISTED ({statuses[nodeid]})" if nodeid in statuses else "NEW"
        _say(
            f"{state} {nodeid} tree={pair['tree']} "
            f"failed={pair['failed']['manifest']} passed={pair['passed']['manifest']}"
        )


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BF-1030: the gate flake record (tests that failed and passed on one tree)")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="list new same-tree evidence; exit 1 when there is some")
    mode.add_argument("--write", action="store_true", help="add new same-tree evidence to the record")
    parser.add_argument("--record", type=Path, default=RECORD_PATH)
    parser.add_argument("--gates-dir", type=Path, default=GATES_DIR)
    parser.add_argument("manifests", nargs="*", type=Path, help="manifests to read instead of --gates-dir")
    args = parser.parse_args(arguments)
    try:
        record = json.loads(args.record.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        _say(f"FLAKE RECORD INVALID: {args.record}: {exc}")
        return 2
    problems = validate_record(record)
    if problems:
        for problem in problems:
            _say(f"FLAKE RECORD INVALID: {problem}")
        return 2
    loaded = load_runs(args.manifests or manifest_paths(args.gates_dir))
    pairs = new_pairs(record, find_pairs(loaded.runs))
    _report(loaded, pairs, record)
    if args.check:
        return 1 if pairs else 0
    if pairs:
        add_pairs(record, pairs)
        args.record.write_text(
            json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        _say(f"wrote {len(pairs)} pair(s) to {args.record}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

A listed entry whose status is `fixed` and that gains a pair is a recurrence of a repair that did not hold. `--check` prints it as `LISTED (fixed)`, and the weekly review reclassifies it (section 6, Section 17). The script never changes a status itself.

Review round 1 (F5): v8's `_entry_problems` had five set-membership tests on hand-edited values: `entry_class not in CLASSES`, `status not in STATUSES`, `entry_class in CLASSES`, `status in STATUSES` and `entry_class in {"A", "C"}`. All five now go through `class_ok` and `status_ok`, which test membership only for a `str`. `marked` has no membership test: `type(marked) is bool` guards its two uses (`not marked`, `expected_status`). The other membership tests in the script run on values already checked (`nodeid in seen` after `isinstance(nodeid, str)`; `new_pairs`, `add_pairs` and `_report` after `validate_record`; `"-n" not in command` is a list scan by equality). Review round 1 (F1, F2, F3): `find_pairs` reads `<stem>.passed.jsonl` through `read_passed`; every JSON reader here (`main`'s record read, `load_run`, `_messages`, `read_passed`) also catches `RecursionError`; every line goes out through `_say`.

### Section 14: S2b, the record (`docs/development/gate-flake-record.json`, new)

The seed rows are derived from `logs/architect/inputs/flake-seed.json`, one entry per test in the seed's order. For each pair, the mapping keeps `tree`, `failed` and `passed`, and drops `junit_id` and `nodeid_resolved_to_a_file`. The fields kept are:
- `failed`: `manifest`, `label`, `started_at`, `head`, `workers`, `message`;
- `passed`: `manifest`, `label`, `started_at`, `head`, `workers`.

The seed's passed sides predate `<stem>.passed.jsonl`; the reviewer of round 1 spot-checked two of them (AD-822b's healthy-directory budget and AD-1198's pinned-cluster M6, in `f1870` and `s2-1870`) against the green runs' JUnit and found both nodes passed, not skipped. Review round 1 changed only the fourth `schema_notes` string (F6, and the per-node pass rule); no entry and no pair changed, so `audit/check_seed_rows.py` still reports 21 entries, 25 pairs and 0 differences.

`status`, `class`, `marked`, `repaired_by`, `issue` and `mechanism` come from section 3. The file is exactly `json.dumps(record, indent=2, ensure_ascii=False) + "\n"`.

CREATE: docs/development/gate-flake-record.json
```
{
  "schema_version": 1,
  "last_reviewed": "2026-11-30",
  "schema_notes": [
    "BF-1030 (#1967). One entry per test that failed in one canonical full gate and passed in another of the same tested tree. scripts/gate_flake_record.py --check finds new ones; --write adds them; the wrapper's manifest field flake_listed names the listed ones that failed.",
    "Seed (2026-11-30): mapped mechanically from the orchestrator's census of 183 full gates (2026-08-31 to 2026-11-30, flake-seed.json). Each pair keeps the census's tree, both manifest file names, labels, started_at, heads, worker counts and the failure text.",
    "Tree: a manifest written before BF-1030 has no tested_tree, so its pairs use the tree of snapshot_before.head (git rev-parse HEAD^{tree}); a canonical full gate runs a committed, clean tree, so the two are equal. From BF-1030 on, a manifest records tested_tree itself (git write-tree in the materialized gate root).",
    "logs/gates/ is not tracked and its files are swept, so each pair carries its evidence in full here, not only a file name. A pair found by --write takes its failure text from the controller's <stem>.failures.jsonl; an empty message means the crash text was unavailable. Its passed side is the earliest green full gate of the tree whose controller's <stem>.passed.jsonl lists the node: a node skipped, xfailed or xpassed in a green run is not a pass, and a green run without that file is no evidence.",
    "status: open (not repaired), fixed (repaired; repaired_by names the commit or slice), watch (marked process_timing; AD-1391's serial pass is to run it). class: A made deterministic, B marked process_timing, C already repaired, R record only. status follows class and marked: R is open; otherwise watch when marked, else fixed.",
    "Owner: the main-lane orchestrator runs --check weekly and lands new entries through a normal PR; the Architect classifies each new or recurred entry (.github/agents/orchestrator.agent.md, Gate, Batch and Push)."
  ],
  "watch": {
    "issue": 1967,
    "after_commit": null,
    "required_consecutive_runs": 20,
    "rule": "Count the 20 consecutive canonical full-suite wrapper runs after after_commit (the BF-1030 merge commit): any lane, receipted or failed, nightlies included, selected-subset runs excluded. A listed test, or one of the 14 tests #1967 names, that fails and then passes on one tested_tree inside that window reopens #1967; it gets no new BF."
  },
  "entries": [
    {
      "nodeid": "tests/test_ad1195_durable_event_seam.py::test_real_runtime_persists_routed_member_before_event_log_stops",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1876,
      "mechanism": "An xdist worker crashed during setup of this test: on 2026-11-04 (8 workers), and twice on 2026-11-24 (gw5, then gw1, at 16 workers, each with an internal error). The cause was not recorded: the worker-exit log (BF-1006) did not exist yet.",
      "evidence": [
        {
          "tree": "2cdd6db0b5b802fe2a1b00c8398e571b937a0b2b",
          "failed": {
            "manifest": "20261104T064612.741050Z-bf949-2969ab1d45bf-p82300-04fc40de.json",
            "label": "bf949",
            "started_at": "2026-11-04T06:46:12.771262+00:00",
            "head": "2969ab1d45bf21799423a0b26985a006589d71d1",
            "workers": 8,
            "message": "failed on setup with \"worker 'gw0' crashed while running 'tests/test_ad1195_durable_event_seam.py::test_real_runtime_persists_routed_member_before_event_log_stops'\""
          },
          "passed": {
            "manifest": "20261104T075802.690143Z-bf949-2969ab1d45bf-p81328-c2b76f7c.json",
            "label": "bf949",
            "started_at": "2026-11-04T07:58:02.720997+00:00",
            "head": "2969ab1d45bf21799423a0b26985a006589d71d1",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1197_signed_envelopes.py::test_an_inbound_signed_body_too_deep_for_rfc8785_is_rejected",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "8ea6a608"
      ],
      "issue": 1754,
      "mechanism": "A garbage collection close to the recursion limit ran an earlier test's finalisers on a nearly full stack: RuntimeError: Failed to process unraisable exception (3 workers). 8ea6a608 gives this test the gc_quiet_at_recursion_limit guard.",
      "evidence": [
        {
          "tree": "9ea6973c5e5e85de08a5ca6c0186bb64ebb00ce4",
          "failed": {
            "manifest": "20261118T233109.191886Z-ad1361-8cb7e9d3b6c0-p202952-81f2fddd.json",
            "label": "ad1361",
            "started_at": "2026-11-18T23:31:09.234934+00:00",
            "head": "8cb7e9d3b6c00c6ac8b1a3def9bc3c853b10fef0",
            "workers": 3,
            "message": "RuntimeError: Failed to process unraisable exception"
          },
          "passed": {
            "manifest": "20261119T011413.211432Z-ad1361b-8cb7e9d3b6c0-p41948-07678fc0.json",
            "label": "ad1361b",
            "started_at": "2026-11-19T01:14:13.253075+00:00",
            "head": "8cb7e9d3b6c00c6ac8b1a3def9bc3c853b10fef0",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1198_cluster_gate.py::test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance",
      "status": "watch",
      "class": "C",
      "marked": true,
      "repaired_by": [
        "9650cafb"
      ],
      "issue": 1876,
      "mechanism": "node-1's 2 s forward budget ran out under 12-worker load. 9650cafb gives the success-only tests a 10 s budget and explains an unanswered forward in full; the module is marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "8577216a5d9931b1c16395a722a16e56e6e26446",
          "failed": {
            "manifest": "20261128T141800.678733Z-bf-1006-s2-6a58c397d0d0-p67280-52d997cb.json",
            "label": "bf-1006-s2",
            "started_at": "2026-11-28T14:18:00.708786+00:00",
            "head": "6a58c397d0d04f926d5c8886995468adb68af4a7",
            "workers": 12,
            "message": "AssertionError: {'admitted': 0, 'answered': 0, 'attempted': 1, 'kind': 'forwarded', ...} assert (False)"
          },
          "passed": {
            "manifest": "20261128T150102.676143Z-bf-1006-s2-r1b-6a58c397d0d0-p99708-d8f4434f.json",
            "label": "bf-1006-s2-r1b",
            "started_at": "2026-11-28T15:01:02.706690+00:00",
            "head": "6a58c397d0d04f926d5c8886995468adb68af4a7",
            "workers": 12
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1246_long_run_promotion.py::test_m2_bf733_cancel_kills_the_long_child_and_the_report_is_true",
      "status": "watch",
      "class": "C",
      "marked": true,
      "repaired_by": [
        "a316b4c0"
      ],
      "issue": 1523,
      "mechanism": "The long child wrote no beat before the watchdog under gate load (16 and 3 workers). a316b4c0 polls up to 2.5 s for that premise, before the 3.0 s watchdog; no failure since 2026-11-15. Marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: assert 0 > 0  +  where 0 = _beats(WindowsPath('C:/Users/seang/AppData/Local/Temp/pytest-of-seang/pytest-69779/popen-gw9/test_m2_bf733_cancel_kills_the0/be"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        },
        {
          "tree": "8ba95da3a7d190beac029db466288e9737383b86",
          "failed": {
            "manifest": "20261115T095827.509025Z-note-taker-save-27323e4762d8-p152676-69eb2dda.json",
            "label": "note-taker-save",
            "started_at": "2026-11-15T09:58:27.555574+00:00",
            "head": "27323e4762d8d4bcc1653e64752839040f41a9ce",
            "workers": 3,
            "message": "AssertionError: assert 0 > 0  +  where 0 = _beats(WindowsPath('G:/gate-tmp-b1/pytest-of-seang/pytest-0/popen-gw1/test_m2_bf733_cancel_kills_the0/beats.txt'))"
          },
          "passed": {
            "manifest": "20261115T121403.533589Z-note-taker-save-27323e4762d8-p124260-3f4a6832.json",
            "label": "note-taker-save",
            "started_at": "2026-11-15T12:14:03.583900+00:00",
            "head": "27323e4762d8d4bcc1653e64752839040f41a9ce",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1246_long_run_promotion.py::test_m5_second_long_run_gets_the_inline_clock_when_slots_are_full",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "359f0980"
      ],
      "issue": 1815,
      "mechanism": "The first run slept a fixed 2 s inside its 3.5 s budget and timed out when its child started late (3 workers). 359f0980 holds the slot by a release file under a 25 s budget.",
      "evidence": [
        {
          "tree": "7db7edd764ee488246278e44c4874333e07edee0",
          "failed": {
            "manifest": "20261117T002530.558854Z-search-threads-running-code-0a3ef9652935-p185648-f6a828ae.json",
            "label": "search-threads-running-code",
            "started_at": "2026-11-17T00:25:30.598324+00:00",
            "head": "0a3ef9652935174c27e549dadc7175e92865f726",
            "workers": 3,
            "message": "AssertionError: assert 'timed out' is None  +  where 'timed out' = ToolResult(output={'stdout': '', 'stderr': '', 'exit_code': 1, 'success': False, 'timed_out': True, 'ar"
          },
          "passed": {
            "manifest": "20261117T021051.357835Z-search-threads-running-code-0a3ef9652935-p24772-67061deb.json",
            "label": "search-threads-running-code",
            "started_at": "2026-11-17T02:10:51.398186+00:00",
            "head": "0a3ef9652935174c27e549dadc7175e92865f726",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1246_long_run_units.py::test_lowered_run_that_finishes_carries_no_wall_clock",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "BF-1030 S1"
      ],
      "issue": 1967,
      "mechanism": "A 0.3 s child under a lowered 2.0 s clock lost it to a slow start (3 workers): success was False. BF-1030 S1 lowers a 30 s request to 20 s, so the child's run time is far from its clock; the property under test is that a lowered run which finishes carries no wall_clock.",
      "evidence": [
        {
          "tree": "94a967f374a2f5ae8041bbd3725b55cce8fd0698",
          "failed": {
            "manifest": "20261116T062825.773177Z-wave-1817-1796-a02d218ebe98-p148060-156004de.json",
            "label": "wave-1817-1796",
            "started_at": "2026-11-16T06:28:25.824744+00:00",
            "head": "a02d218ebe983c5b65d1a647a6c3b4a365e28896",
            "workers": 3,
            "message": "assert False is True"
          },
          "passed": {
            "manifest": "20261116T081048.132516Z-wave-1817-1796-a02d218ebe98-p169944-12c0fff2.json",
            "label": "wave-1817-1796",
            "started_at": "2026-11-16T08:10:48.171475+00:00",
            "head": "a02d218ebe983c5b65d1a647a6c3b4a365e28896",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad1246_long_run_units.py::test_plan_long_run_turn_time_left_lowers_the_request",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "359f0980"
      ],
      "issue": 1815,
      "mechanism": "A live float difference compared at its edge rounded one step above 1000.0. 359f0980 holds the planner's clock and asserts exactly 1000.0.",
      "evidence": [
        {
          "tree": "1658d072cb34f251d228ab1da4d0951afdf406cd",
          "failed": {
            "manifest": "20261123T205015.399891Z-ad-1337-1560-108a7fffb98a-p45172-b20272b6.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-23T20:50:15.426147+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3,
            "message": "AssertionError: assert 1000.0000000000146 <= 1000.0  +  where 1000.0000000000146 = LongRunPlan(timeout_seconds=1000.0000000000146, ticket=<probos.execution.long_runs.Long"
          },
          "passed": {
            "manifest": "20261123T220521.750177Z-ad-1337-1560-108a7fffb98a-p56188-bf15f4f6.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-23T22:05:21.772678+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad822b_hnsw_validation.py::test_validate_healthy_dir_returns_ok",
      "status": "fixed",
      "class": "A",
      "marked": false,
      "repaired_by": [
        "c19367d9",
        "BF-1030 S2a"
      ],
      "issue": 1876,
      "mechanism": "One call took 58.75 ms against the 50 ms budget (16 workers). c19367d9 judges the median of 7 calls; BF-1030 S2a moves the budget into test_validate_healthy_dir_meets_the_criterion_7_budget, marked process_timing, so this node keeps only its correctness assertions.",
      "evidence": [
        {
          "tree": "59be2142b0f464e101ebb55b93b8c0f6568dd590",
          "failed": {
            "manifest": "20261128T085136.491821Z-bf-1006-r4-be0923b25fb3-p12648-64cbf1f8.json",
            "label": "bf-1006-r4",
            "started_at": "2026-11-28T08:51:36.527362+00:00",
            "head": "be0923b25fb36814c0abbefdc8c67a44fb3b4894",
            "workers": 16,
            "message": "AssertionError: validation took 58.75ms (>50ms budget) assert 58.74529998982325 < 50"
          },
          "passed": {
            "manifest": "20261128T072350.130432Z-bf-1006-be0923b25fb3-p84136-29354b24.json",
            "label": "bf-1006",
            "started_at": "2026-11-28T07:23:50.162659+00:00",
            "head": "be0923b25fb36814c0abbefdc8c67a44fb3b4894",
            "workers": 16
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_ad963a_broadcast_terminator.py::test_broadcast_lets_every_crew_speak_once",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1754,
      "mechanism": "Setup failed with WinError 10055: the host lacked socket buffer space or a socket queue was full (3 workers). The same error broke bf986's nested run (acd8a823). What exhausts the host's socket buffers under the gate is not established. Tracked in #1754 as GATE-F1 ([#1720]).",
      "evidence": [
        {
          "tree": "be8a4106414175ae94ee7116b1fcc15a66bfc424",
          "failed": {
            "manifest": "20261108T224949.477126Z-bf945-95d6f4805fb1-p166936-5a931ccc.json",
            "label": "bf945",
            "started_at": "2026-11-08T22:49:49.512288+00:00",
            "head": "95d6f4805fb11a55526db44a47168ab52f64118f",
            "workers": 3,
            "message": "failed on setup with \"OSError: [WinError 10055] An operation on a socket could not be performed because the system lacked sufficient buffer space or because a queue was f"
          },
          "passed": {
            "manifest": "20261109T001553.442098Z-bf945b-95d6f4805fb1-p152224-68ddb544.json",
            "label": "bf945b",
            "started_at": "2026-11-09T00:15:53.475137+00:00",
            "head": "95d6f4805fb11a55526db44a47168ab52f64118f",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf874_dm_callsign_and_fail_closed.py::test_dm_scanner_stays_linear_on_long_tag_runs[closers]",
      "status": "watch",
      "class": "B",
      "marked": true,
      "repaired_by": [],
      "issue": 1967,
      "mechanism": "A 200 KB adversarial input took 1.32 s against the 1.0 s linearity bound (3 workers). The bound is the behaviour under test, so the test is marked process_timing (BF-1030 S2a) and waits for the serial pass of AD-1391 (#1968).",
      "evidence": [
        {
          "tree": "54aae224d3c04c7e141d09ccb4eb017919051b70",
          "failed": {
            "manifest": "20261127T125914.517951Z-bf-1002-8f4f82a0a74e-p14652-ca4e08ea.json",
            "label": "bf-1002",
            "started_at": "2026-11-27T12:59:14.550244+00:00",
            "head": "8f4f82a0a74e1ea8a77743791db11c3a1ed917de",
            "workers": 3,
            "message": "assert (447463.5129111 - 447462.1888773) < 1.0  +  where 447463.5129111 = <built-in function perf_counter>()  +    where <built-in function perf_counter> = time.perf_coun"
          },
          "passed": {
            "manifest": "20261127T141211.042264Z-bf-1002-r2-8f4f82a0a74e-p51976-ae490bb2.json",
            "label": "bf-1002-r2",
            "started_at": "2026-11-27T14:12:11.072292+00:00",
            "head": "8f4f82a0a74e1ea8a77743791db11c3a1ed917de",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf887_continue_resumes_the_promoted_turn.py::test_l4_a_resumed_pass_the_watchdog_stops_holds_nothing",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "ef93591e"
      ],
      "issue": 1754,
      "mechanism": "The resumed pass's segment deadline did not keep the first segment alive under load: the premise that the next pass started saw 1 of 2 (3 workers). ef93591e gives each segment the deadline its role needs.",
      "evidence": [
        {
          "tree": "a85899012796100f9566de07e251d95b8aac9c80",
          "failed": {
            "manifest": "20261113T162253.218446Z-bf930-932-b83ed1e347e1-p170600-4ff45b63.json",
            "label": "bf930-932",
            "started_at": "2026-11-13T16:22:53.272394+00:00",
            "head": "b83ed1e347e1f5303b71cd21f4920a63065d59c0",
            "workers": 3,
            "message": "AssertionError: premise: the next pass started assert 1 == 2  +  where 1 = len([{'admitted_turn': True, 'agent_id': 'counselor_counselor_0_67c601cb', 'compaction_threshol"
          },
          "passed": {
            "manifest": "20261113T180801.645132Z-bf930-932-b83ed1e347e1-p206160-70df5801.json",
            "label": "bf930-932",
            "started_at": "2026-11-13T18:08:01.691721+00:00",
            "head": "b83ed1e347e1f5303b71cd21f4920a63065d59c0",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf893_process_tree.py::test_redteam_outer_timeout_ends_rerun",
      "status": "watch",
      "class": "B",
      "marked": true,
      "repaired_by": [
        "416e0377",
        "e7a47daa"
      ],
      "issue": 1815,
      "mechanism": "Under load the re-run's own budget ended it before the outer timer (16 workers), and once the outer timeout did not fire (3 workers, 2026-11-16). e7a47daa gives the re-run 30 s and the bound 29.0 s; no failure since. Marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: the re-run's own 5 s budget ended it, not the outer timer assert (1994915.734 - 1994910.906) < 4.5  +  where 1994915.734 = <built-in function monotonic>()"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        },
        {
          "tree": "01e162bd124ed527d0ea5ec3b04567b4f4f2d481",
          "failed": {
            "manifest": "20261116T175253.224601Z-storage-gate-owner-scope-ef3783cbe71b-p204676-35a94b99.json",
            "label": "storage-gate-owner-scope",
            "started_at": "2026-11-16T17:52:54.022823+00:00",
            "head": "ef3783cbe71b6c12505c7cde27a94194ce8ef8f5",
            "workers": 3,
            "message": "Failed: DID NOT RAISE <class 'TimeoutError'>"
          },
          "passed": {
            "manifest": "20261116T194504.766424Z-storage-gate-owner-scope-ef3783cbe71b-p214552-66e570c6.json",
            "label": "storage-gate-owner-scope",
            "started_at": "2026-11-16T19:45:04.803755+00:00",
            "head": "ef3783cbe71b6c12505c7cde27a94194ce8ef8f5",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf893_process_tree.py::test_run_command_timeout_ends_the_grandchild",
      "status": "watch",
      "class": "B",
      "marked": true,
      "repaired_by": [
        "416e0377"
      ],
      "issue": 1523,
      "mechanism": "The grandchild did not exist when the timeout fired (16 workers): the shell, root and grandchild chain must start inside a production timeout. 416e0377 gives the start 7.0 s; no failure since. Marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: premise: the grandchild did not exist when the timeout fired assert False  +  where False = exists()  +    where exists = WindowsPath('C:/Users/seang/AppD"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf893_process_tree.py::test_shell_agent_late_worker_reports_at_the_deadline_not_the_backstop",
      "status": "watch",
      "class": "B",
      "marked": true,
      "repaired_by": [
        "416e0377"
      ],
      "issue": 1523,
      "mechanism": "The grandchild never started inside the window (16 workers). 416e0377: a 9.0 s deadline, a 2.0 s hold and a 10.0 s bound; no failure since. Marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: premise: the grandchild never started assert False"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf893_process_tree.py::test_shell_agent_worker_started_late_leaves_no_descendant_when_the_timeout_is_reported",
      "status": "watch",
      "class": "B",
      "marked": true,
      "repaired_by": [
        "416e0377"
      ],
      "issue": 1523,
      "mechanism": "The grandchild did not exist when the call ended (16 and 3 workers). 416e0377: an 8.0 s deadline and a 1.0 s hold; no failure since. Marked process_timing (BF-1030 S2a).",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: premise: the grandchild did not exist when the call ended assert False  +  where False = exists()  +    where exists = WindowsPath('C:/Users/seang/AppData"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        },
        {
          "tree": "8ba95da3a7d190beac029db466288e9737383b86",
          "failed": {
            "manifest": "20261115T075000.334935Z-note-taker-save-27323e4762d8-p228164-bbb1b279.json",
            "label": "note-taker-save",
            "started_at": "2026-11-15T07:50:00.376693+00:00",
            "head": "27323e4762d8d4bcc1653e64752839040f41a9ce",
            "workers": 3,
            "message": "AssertionError: premise: the grandchild did not exist when the call ended assert False  +  where False = exists()  +    where exists = WindowsPath('G:/gate-tmp-b1/pytest-"
          },
          "passed": {
            "manifest": "20261115T121403.533589Z-note-taker-save-27323e4762d8-p124260-3f4a6832.json",
            "label": "note-taker-save",
            "started_at": "2026-11-15T12:14:03.583900+00:00",
            "head": "27323e4762d8d4bcc1653e64752839040f41a9ce",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_bf986_recursion_limit_gc_guard.py::test_the_guard_runs_no_automatic_collection_during_the_test",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "acd8a823"
      ],
      "issue": 1876,
      "mechanism": "The nested pytest died with WinError 10055 before it printed its DIVE line (the assertion shows None), at 16 workers; no collection ran at the limit. acd8a823 reruns the nested run on that error only, at most 3 attempts; an assertion is never rerun.",
      "evidence": [
        {
          "tree": "59be2142b0f464e101ebb55b93b8c0f6568dd590",
          "failed": {
            "manifest": "20261128T075403.281174Z-bf-1006-r2-be0923b25fb3-p95484-9b1f6c0c.json",
            "label": "bf-1006-r2",
            "started_at": "2026-11-28T07:54:03.315750+00:00",
            "head": "be0923b25fb36814c0abbefdc8c67a44fb3b4894",
            "workers": 16,
            "message": "AssertionError: no automatic collection may run at the limit under the guard (2 frames): None      DIVE control 2 depth_ok=True alive=True gone=True   F   DIVE control 3 "
          },
          "passed": {
            "manifest": "20261128T072350.130432Z-bf-1006-be0923b25fb3-p84136-29354b24.json",
            "label": "bf-1006",
            "started_at": "2026-11-28T07:23:50.162659+00:00",
            "head": "be0923b25fb36814c0abbefdc8c67a44fb3b4894",
            "workers": 16
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_experience_nl_memory.py::TestEpisodicMemoryIntegration::test_second_request_can_recall_first",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29).",
      "evidence": [
        {
          "tree": "7556424eeeccc1a34c752186da89b8c9cf9222a1",
          "failed": {
            "manifest": "20261113T065748.644107Z-bf928-929-931-81946ed2280b-p226688-95a0bb02.json",
            "label": "bf928-929-931",
            "started_at": "2026-11-13T06:57:48.696910+00:00",
            "head": "81946ed2280b6ca422a7325cf80197297a4e73b8",
            "workers": 3,
            "message": "assert 0 >= 1  +  where 0 = len([])"
          },
          "passed": {
            "manifest": "20261113T084440.844528Z-bf928-929-931-81946ed2280b-p114548-22d436f3.json",
            "label": "bf928-929-931",
            "started_at": "2026-11-13T08:44:40.886668+00:00",
            "head": "81946ed2280b6ca422a7325cf80197297a4e73b8",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_experience_nl_memory.py::TestShellEpisodicCommands::test_recall_shows_results",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1905,
      "mechanism": "MockEpisodicMemory scores recall by token overlap and the pytest temp path is part of the stored text: a TEMP path with two more dash-separated parts drops the score from 0.222 to 0.182, under the 0.2 threshold (#1905 F5). Deterministic on the path, not on load; it recurred in bf-1008-b (2026-11-29).",
      "evidence": [
        {
          "tree": "7556424eeeccc1a34c752186da89b8c9cf9222a1",
          "failed": {
            "manifest": "20261113T065748.644107Z-bf928-929-931-81946ed2280b-p226688-95a0bb02.json",
            "label": "bf928-929-931",
            "started_at": "2026-11-13T06:57:48.696910+00:00",
            "head": "81946ed2280b6ca422a7325cf80197297a4e73b8",
            "workers": 3,
            "message": "AssertionError: assert 'read the file' in '\\x1b[2mNo similar episodes found.\\x1b[0m\\n'"
          },
          "passed": {
            "manifest": "20261113T084440.844528Z-bf928-929-931-81946ed2280b-p114548-22d436f3.json",
            "label": "bf928-929-931",
            "started_at": "2026-11-13T08:44:40.886668+00:00",
            "head": "81946ed2280b6ca422a7325cf80197297a4e73b8",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_issue1419_failed_start_rollback.py::test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start[finalize_started_event]",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1820,
      "mechanism": "A leftover KnowledgeStore._flush_pending task at the last assertion (tasks: ['Task-26889 <KnowledgeStore._flush_pending>'], 3 workers, 2026-11-21): a startup rollback skips the knowledge store's flush, so a debounce timer armed in the failed boot can still be running when the leftovers check looks. Item bf-985 F3 of #1820 (first recorded 2026-11-19) owns it.",
      "evidence": [
        {
          "tree": "1658d072cb34f251d228ab1da4d0951afdf406cd",
          "failed": {
            "manifest": "20261122T060707.320276Z-ad-1337-1560-108a7fffb98a-p223500-434d9324.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-22T06:07:07.370590+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3,
            "message": "AssertionError: assert {'connections...'threads': []} == {'connections...'threads': []}      Omitting 2 identical items, use -vv to show   Differing items:   #x1B[0m{#x1B"
          },
          "passed": {
            "manifest": "20261123T220521.750177Z-ad-1337-1560-108a7fffb98a-p56188-bf15f4f6.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-23T22:05:21.772678+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_knowledge_store.py::TestWarmBoot::test_warm_boot_restores_trust",
      "status": "open",
      "class": "R",
      "marked": false,
      "repaired_by": [],
      "issue": 1876,
      "mechanism": "An xdist worker crashed during setup (8 workers, 2026-11-04, the same run family as the ad1195 crash). The cause was not recorded.",
      "evidence": [
        {
          "tree": "2cdd6db0b5b802fe2a1b00c8398e571b937a0b2b",
          "failed": {
            "manifest": "20261104T070827.463610Z-bf949-2969ab1d45bf-p102808-96ba29b0.json",
            "label": "bf949",
            "started_at": "2026-11-04T07:08:27.493216+00:00",
            "head": "2969ab1d45bf21799423a0b26985a006589d71d1",
            "workers": 8,
            "message": "failed on setup with \"worker 'gw3' crashed while running 'tests/test_knowledge_store.py::TestWarmBoot::test_warm_boot_restores_trust'\""
          },
          "passed": {
            "manifest": "20261104T075802.690143Z-bf949-2969ab1d45bf-p81328-c2b76f7c.json",
            "label": "bf949",
            "started_at": "2026-11-04T07:58:02.720997+00:00",
            "head": "2969ab1d45bf21799423a0b26985a006589d71d1",
            "workers": 3
          }
        }
      ]
    },
    {
      "nodeid": "tests/test_run_test_gate.py::test_wrapper_hard_death_cleans_command_worktree_registration_and_lock",
      "status": "fixed",
      "class": "C",
      "marked": false,
      "repaired_by": [
        "e7a47daa"
      ],
      "issue": 1815,
      "mechanism": "The wrapper's materialized-preflight premise waited too briefly (16 workers), and git worktree list exited 128 while a worktree was being created (3 workers). e7a47daa: a 60 s handshake, and a failed listing reads as not yet.",
      "evidence": [
        {
          "tree": "b9f943f292c3ece018fbcc26c6ba80c77bf0e4ee",
          "failed": {
            "manifest": "20261115T054101.453692Z-brake-design-check-52d6eeba244c-p235716-a9e0f86e.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T05:41:01.496754+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 16,
            "message": "AssertionError: wrapper never entered its materialized preflight assert None is not None"
          },
          "passed": {
            "manifest": "20261115T062818.460512Z-brake-design-check-52d6eeba244c-p201004-422a4cfd.json",
            "label": "brake-design-check",
            "started_at": "2026-11-15T06:28:18.499645+00:00",
            "head": "52d6eeba244c65b7bfb82ee2a42a71be9e78aba3",
            "workers": 3
          }
        },
        {
          "tree": "1658d072cb34f251d228ab1da4d0951afdf406cd",
          "failed": {
            "manifest": "20261123T205015.399891Z-ad-1337-1560-108a7fffb98a-p45172-b20272b6.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-23T20:50:15.426147+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3,
            "message": "subprocess.CalledProcessError: Command '['git', 'worktree', 'list', '--porcelain']' returned non-zero exit status 128."
          },
          "passed": {
            "manifest": "20261123T220521.750177Z-ad-1337-1560-108a7fffb98a-p56188-bf15f4f6.json",
            "label": "ad-1337-1560",
            "started_at": "2026-11-23T22:05:21.772678+00:00",
            "head": "108a7fffb98ac20bd30c314cf16f0f54250c2bc1",
            "workers": 3
          }
        }
      ]
    }
  ]
}
```

### Section 15: S2b, the record's tests (`tests/test_bf1030_flake_record.py`, new)

CREATE: tests/test_bf1030_flake_record.py
```
"""BF-1030 (#1967): the flake record -- the gate plugin's failures file, the record script and the committed record."""

from __future__ import annotations

import copy
import importlib.util
import io
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "gate_flake_record.py"
PLUGIN = REPO_ROOT / "scripts" / "_gate_pytest_plugin.py"
RECORD = REPO_ROOT / "docs" / "development" / "gate-flake-record.json"
TREE_A = "a" * 40
TREE_B = "b" * 40
HEAD = "c" * 40
NODE = "tests/test_x.py::test_flaky"


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def flake() -> ModuleType:
    return _load("gate_flake_record_under_test", SCRIPT)


def _manifest(
    gates: Path, name: str, *, green: bool, failed: list[str] | None, started_at: str,
    tree: str = TREE_A, legacy: bool = False, passed: list[str] | None = None, **extra: Any,
) -> Path:
    payload: dict[str, Any] = {
        "label": "bf1030-test",
        "started_at": started_at,
        "wrapper_exit_code": 0 if green else 1,
        "preflight_only": False,
        "snapshot_before": {"head": HEAD},
        "command": ["python", "-I", "-c", "import pytest", "-n", "12"],
        "failed_nodeids": failed,
        **extra,
    }
    if not legacy:
        payload["tested_tree"] = tree
    gates.mkdir(parents=True, exist_ok=True)
    path = gates / f"{name}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    if passed is not None:
        # The controller's record of the nodes it saw pass (scripts/_gate_pytest_plugin.py), one JSON string per line.
        path.with_suffix(".passed.jsonl").write_text("".join(json.dumps(node) + "\n" for node in passed), encoding="utf-8")
    return path


TOO_DEEP = "[" * 100_000 + "]" * 100_000  # valid JSON nested past the parser's recursion limit: RecursionError, not ValueError


def _record(path: Path, entries: list[dict[str, Any]] | None = None) -> Path:
    payload = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": entries or []}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _check(flake: ModuleType, record: Path, gates: Path, mode: str = "--check") -> int:
    return flake.main([mode, "--record", str(record), "--gates-dir", str(gates)])


def _side(manifest: str, **extra: Any) -> dict[str, Any]:
    return {
        "manifest": manifest, "label": "bf1030-test", "started_at": "2026-12-01T00:00:00+00:00",
        "head": HEAD, "workers": 12, **extra,
    }


VALID_ENTRY: dict[str, Any] = {
    "nodeid": NODE, "status": "watch", "class": "B", "marked": True, "repaired_by": [], "issue": 1967,
    "mechanism": "a planted mechanism",
    "evidence": [{"tree": TREE_A, "failed": _side("red.json", message="AssertionError: late"), "passed": _side("green.json")}],
}


# --- the record script -------------------------------------------------------------------------


def test_a_failure_and_a_green_run_on_one_tree_is_new_evidence_and_write_records_it(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    red = _manifest(gates, "20261201T000000Z-red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    red.with_suffix(".failures.jsonl").write_text(
        json.dumps({"nodeid": NODE, "when": "call", "message": "AssertionError: late"}) + "\n", encoding="utf-8"
    )
    green = _manifest(
        gates, "20261201T010000Z-green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE]
    )
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates) == 1
    assert f"NEW {NODE} tree={TREE_A}" in capsys.readouterr().out
    assert _check(flake, record, gates, "--write") == 0

    written = json.loads(record.read_text(encoding="utf-8"))
    assert flake.validate_record(written) == []
    [entry] = written["entries"]
    assert (entry["nodeid"], entry["status"], entry["class"], entry["marked"], entry["issue"]) == (
        NODE, "open", "R", False, None
    )
    assert entry["evidence"] == [
        {
            "tree": TREE_A,
            "failed": {
                "manifest": red.name, "label": "bf1030-test", "started_at": "2026-12-01T00:00:00+00:00",
                "head": HEAD, "workers": 12, "message": "AssertionError: late",
            },
            "passed": {
                "manifest": green.name, "label": "bf1030-test", "started_at": "2026-12-01T01:00:00+00:00",
                "head": HEAD, "workers": 12,
            },
        }
    ]
    assert _check(flake, record, gates) == 0, "the written evidence is known"


def test_failures_on_another_tree_of_the_same_head_are_not_a_pair(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00", tree=TREE_A)
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", tree=TREE_B, passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_two_red_runs_of_one_tree_are_not_a_pair(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red-1", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    # NODE passed in red-2 (it failed for another node), so only the green-run rule refuses the pair.
    _manifest(
        gates, "red-2", green=False, failed=["tests/test_y.py::test_other"], started_at="2026-12-01T01:00:00+00:00",
        passed=[NODE],
    )

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_manifests_before_bf1030_preflight_runs_and_selected_runs_are_skipped(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "legacy-red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00", legacy=True)
    _manifest(gates, "preflight-red", green=False, failed=[NODE], started_at="2026-12-01T00:10:00+00:00", preflight_only=True)
    _manifest(gates, "selected-red", green=False, failed=[NODE], started_at="2026-12-01T00:20:00+00:00", selection={"nodes": 3})
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0
    assert "1 run(s) with a tested tree, 3 skipped, 0 unreadable" in capsys.readouterr().out


def test_an_unreadable_or_contradictory_manifest_is_reported_and_the_check_goes_on(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    (gates / "broken.json").parent.mkdir(parents=True, exist_ok=True)
    (gates / "broken.json").write_text("{not json", encoding="utf-8")
    _manifest(gates, "green-with-failures", green=True, failed=[NODE], started_at="2026-12-01T00:30:00+00:00")
    _manifest(gates, "short-tree", green=False, failed=[NODE], started_at="2026-12-01T00:40:00+00:00", tree="abc")
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 1
    out = capsys.readouterr().out
    assert "3 unreadable" in out
    assert "UNREADABLE broken.json: unreadable" in out
    assert "UNREADABLE green-with-failures.json: a green run records failed nodes" in out
    assert "UNREADABLE short-tree.json: tested_tree is not a tree id" in out
    assert f"NEW {NODE}" in out


def test_a_red_run_without_a_failure_record_contributes_no_failure(flake: ModuleType, tmp_path: Path) -> None:
    gates = tmp_path / "gates"
    _manifest(gates, "red-no-record", green=False, failed=None, started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[NODE])

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_a_listed_node_gains_the_new_pair_and_keeps_its_classification(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gates = tmp_path / "gates"
    red = _manifest(gates, "red-again", green=False, failed=[NODE], started_at="2026-12-02T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-02T01:00:00+00:00", passed=[NODE])
    record = _record(tmp_path / "record.json", [copy.deepcopy(VALID_ENTRY)])

    assert _check(flake, record, gates) == 1
    assert f"LISTED (watch) {NODE}" in capsys.readouterr().out
    assert _check(flake, record, gates, "--write") == 0

    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    assert (entry["status"], entry["class"], entry["marked"]) == ("watch", "B", True)
    assert [pair["failed"]["manifest"] for pair in entry["evidence"]] == ["red.json", red.name]
    assert entry["evidence"][1]["failed"]["message"] == "", "the failures file is gone, so the text is empty"


def test_a_green_run_passes_a_node_only_when_its_passed_record_lists_it(flake: ModuleType, tmp_path: Path) -> None:
    """Review round 1 (F1): the earlier green run skipped NODE, so it is not NODE's pass; the later one passed it."""
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(
        gates, "green-skipped-it", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00",
        passed=["tests/test_x.py::test_other"],
    )
    passed = _manifest(
        gates, "green-passed-it", green=True, failed=[], started_at="2026-12-01T02:00:00+00:00", passed=[NODE]
    )
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates, "--write") == 0
    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    assert [pair["passed"]["manifest"] for pair in entry["evidence"]] == [passed.name]


def test_a_green_run_without_a_passed_record_is_no_evidence(flake: ModuleType, tmp_path: Path) -> None:
    """Review round 1 (F1): a green run whose controller left no passed file passes no node."""
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green-no-record", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00")

    assert _check(flake, _record(tmp_path / "record.json"), gates) == 0


def test_json_too_deep_to_parse_is_unreadable_never_a_crash(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review round 1 (F2): each planted file is valid JSON that only the parser's recursion limit refuses.

    A manifest is reported unreadable, a failures line is skipped, a passed file is no evidence and a record is
    invalid (exit 2); none of them raises.
    """
    gates = tmp_path / "gates"
    gates.mkdir()
    (gates / "deep.json").write_text(TOO_DEEP, encoding="utf-8")
    red = _manifest(gates, "red", green=False, failed=[NODE], started_at="2026-12-01T00:00:00+00:00")
    red.with_suffix(".failures.jsonl").write_text(
        TOO_DEEP + "\n" + json.dumps({"nodeid": NODE, "when": "call", "message": "AssertionError: late"}) + "\n",
        encoding="utf-8",
    )
    early = _manifest(gates, "green-early", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00")
    early.with_suffix(".passed.jsonl").write_text(TOO_DEEP + "\n", encoding="utf-8")
    late = _manifest(gates, "green-late", green=True, failed=[], started_at="2026-12-01T02:00:00+00:00", passed=[NODE])
    record = _record(tmp_path / "record.json")

    assert _check(flake, record, gates, "--write") == 0
    assert "UNREADABLE deep.json: unreadable" in capsys.readouterr().out
    [entry] = json.loads(record.read_text(encoding="utf-8"))["entries"]
    [pair] = entry["evidence"]
    assert (pair["passed"]["manifest"], pair["failed"]["message"]) == (late.name, "AssertionError: late")

    deep_record = tmp_path / "deep-record.json"
    deep_record.write_text(TOO_DEEP, encoding="utf-8")
    assert _check(flake, deep_record, gates) == 2
    assert "FLAKE RECORD INVALID" in capsys.readouterr().out


def test_the_report_escapes_what_the_console_cannot_encode(
    flake: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review round 1 (F3): a cp1252 console (Windows, UTF-8 mode off) gets an escape; the record keeps the text."""
    node = "tests/test_café.py::test_中文"
    gates = tmp_path / "gates"
    _manifest(gates, "red", green=False, failed=[node], started_at="2026-12-01T00:00:00+00:00")
    _manifest(gates, "green", green=True, failed=[], started_at="2026-12-01T01:00:00+00:00", passed=[node])
    record = _record(tmp_path / "record.json")
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)

    assert _check(flake, record, gates) == 1
    assert _check(flake, record, gates, "--write") == 0

    console.flush()
    out = console.buffer.getvalue().decode("cp1252")
    assert "NEW tests/test_café.py::test_\\u4e2d\\u6587 tree=" in out
    assert json.loads(record.read_text(encoding="utf-8"))["entries"][0]["nodeid"] == node


def test_the_valid_control_record_passes(flake: ModuleType, tmp_path: Path) -> None:
    record = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": [copy.deepcopy(VALID_ENTRY)]}
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    assert flake.validate_record(record) == []
    assert _check(flake, path, tmp_path / "no-gates") == 0


INVALID: dict[str, Callable[[dict[str, Any]], object]] = {
    "schema-version": lambda record: record.update(schema_version=2),
    # status "fixed" is what an unmarked class B entry implies, so only the class B rule refuses this record; a
    # status of "watch" would also trip the status rule, and a mutant that dropped the class B rule would survive.
    "class-b-unmarked": lambda record: record["entries"][0].update(marked=False, status="fixed"),
    "status-not-implied": lambda record: record["entries"][0].update({"class": "R", "status": "fixed"}),
    "repair-unnamed": lambda record: record["entries"][0].update({"class": "C", "marked": False, "status": "fixed"}),
    "duplicate-node": lambda record: record["entries"].append(copy.deepcopy(record["entries"][0])),
    "no-evidence": lambda record: record["entries"][0].update(evidence=[]),
    "short-head": lambda record: record["entries"][0]["evidence"][0]["failed"].update(head="abc"),
    "no-message": lambda record: record["entries"][0]["evidence"][0]["failed"].pop("message"),
    # Review round 1 (F5): an unhashable class or status is refused by its own rule alone, with exit 2, not TypeError.
    "class-list": lambda record: record["entries"][0].update({"class": []}),
    "class-dict": lambda record: record["entries"][0].update({"class": {}}),
    "status-list": lambda record: record["entries"][0].update(status=[]),
    "status-dict": lambda record: record["entries"][0].update(status={}),
}


@pytest.mark.parametrize("name", sorted(INVALID))
def test_an_invalid_record_is_refused_with_exit_2(
    flake: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str
) -> None:
    record = {"schema_version": 1, "last_reviewed": "2026-11-30", "entries": [copy.deepcopy(VALID_ENTRY)]}
    INVALID[name](record)
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    assert flake.validate_record(record) != []
    assert _check(flake, path, tmp_path / "no-gates") == 2
    assert "FLAKE RECORD INVALID" in capsys.readouterr().out


def test_the_committed_record_is_valid_canonical_and_holds_the_seed(flake: ModuleType) -> None:
    text = RECORD.read_text(encoding="utf-8")
    record = json.loads(text)
    entries = record["entries"]

    assert flake.validate_record(record) == []
    assert text == json.dumps(record, indent=2, ensure_ascii=False) + "\n", "the record is in the writer's format"
    assert len(entries) == 21 and sum(len(entry["evidence"]) for entry in entries) == 25
    assert [entry["nodeid"] for entry in entries] == sorted(entry["nodeid"] for entry in entries)
    assert all(entry["issue"] is not None for entry in entries if entry["status"] == "open")
    assert record["watch"]["issue"] == 1967 and record["watch"]["required_consecutive_runs"] == 20


# --- the gate plugin's failures file -------------------------------------------------------------


def _report(
    nodeid: str, *, when: str = "call", failed: bool = False, skipped: bool = False, longrepr: Any = None, **extra: Any
) -> Any:
    return SimpleNamespace(
        nodeid=nodeid, when=when, failed=failed, skipped=skipped, passed=not (failed or skipped),
        duration=0.1, longrepr=longrepr, **extra,
    )


class _FaultingReport:
    """A call report whose outcome cannot be read."""

    nodeid = "t/test_x.py::test_faulting"
    when = "call"
    duration = 0.1
    longrepr = None

    @property
    def failed(self) -> bool:
        raise RuntimeError("bf1030 planted report fault")


def test_the_controller_writes_each_failed_node_once_with_its_crash_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = _load("gate_plugin_bf1030_controller", PLUGIN)
    workers = tmp_path / "run.collection-workers"
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(workers))
    crash = SimpleNamespace(reprcrash=SimpleNamespace(message="AssertionError: boom"))
    for report in (
        _report("t/test_x.py::test_ok"),
        _report("t/test_x.py::test_bad", failed=True, longrepr=crash),
        _report("t/test_x.py::test_bad", when="teardown", failed=True, longrepr="teardown also failed"),
        _report("t/test_x.py::test_crash", when="???", failed=True,
                longrepr="worker 'gw0' crashed while running 't/test_x.py::test_crash'"),
        _report("t/test_x.py::test_skip", when="setup", skipped=True, longrepr=("t/test_x.py", 1, "skipped")),
    ):
        plugin.pytest_runtest_logreport(report)

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {"message": "AssertionError: boom", "nodeid": "t/test_x.py::test_bad", "when": "call"},
        {"message": "worker 'gw0' crashed while running 't/test_x.py::test_crash'", "nodeid": "t/test_x.py::test_crash",
         "when": "???"},
    ]
    assert not workers.exists(), "the controller writes no worker file"


def test_a_controller_with_no_failure_writes_an_empty_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_clean", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_ok"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 0)

    assert (tmp_path / "run.failures.jsonl").read_text(encoding="utf-8") == "", "an empty file is 'none failed'"


def test_a_worker_writes_no_failures_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_worker", PLUGIN)
    workers = tmp_path / "run.collection-workers"
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(workers))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace(workerinput={"workerid": "gw0"})), 1)

    assert (workers / "gw0.json").is_file()
    assert not (tmp_path / "run.failures.jsonl").exists()
    assert not (tmp_path / "run.passed.jsonl").exists()


def test_the_controller_writes_the_nodes_it_saw_pass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Review round 1 (F1): only a call that passed without an xfail mark, in a node with no failed or skipped phase."""
    plugin = _load("gate_plugin_bf1030_passed", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    xfail = {"wasxfail": "bf1030 planted xfail"}
    for report in (
        _report("t/test_x.py::test_ok", when="setup"),
        _report("t/test_x.py::test_ok"),
        _report("t/test_x.py::test_ok", when="teardown"),
        _report("t/test_x.py::test_setup_skip", when="setup", skipped=True, longrepr=("t/test_x.py", 1, "skipped")),
        _report("t/test_x.py::test_call_skip", skipped=True, longrepr=("t/test_x.py", 2, "skipped")),
        _report("t/test_x.py::test_xfailed", skipped=True, longrepr="xfailed", **xfail),
        _report("t/test_x.py::test_xpassed", **xfail),
        _report("t/test_x.py::test_teardown_fails"),
        _report("t/test_x.py::test_teardown_fails", when="teardown", failed=True, longrepr="teardown failed"),
        _report("t/test_x.py::test_bad", failed=True, longrepr="boom"),
    ):
        plugin.pytest_runtest_logreport(report)

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    lines = (tmp_path / "run.passed.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == ["t/test_x.py::test_ok"]


def test_a_fault_while_recording_outcomes_withholds_the_passed_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review round 1 (F1): a fault is no evidence, never a partial pass record."""
    plugin = _load("gate_plugin_bf1030_outcome_fault", PLUGIN)
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(tmp_path / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_ok"))
    plugin.pytest_runtest_logreport(_FaultingReport())

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 0)

    assert not (tmp_path / "run.passed.jsonl").exists()


def test_an_unwritable_destination_never_fails_the_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plugin = _load("gate_plugin_bf1030_unwritable", PLUGIN)
    blocker = tmp_path / "a-file"
    blocker.write_text("not a directory", encoding="utf-8")
    monkeypatch.setenv("PROBOS_GATE_COLLECTION_DIR", str(blocker / "run.collection-workers"))
    plugin.pytest_runtest_logreport(_report("t/test_x.py::test_bad", failed=True, longrepr="boom"))

    plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace()), 1)

    assert blocker.read_text(encoding="utf-8") == "not a directory"
```

### Section 16: S2b, the gate tests (`tests/test_run_test_gate.py`)

SEARCH:
```
def test_gate_result_ends_with_four_trailing_optional_fields(gate: ModuleType) -> None:
    """Formerly ``test_gate_result_gains_two_trailing_optional_fields``. BF-1006 (#1870) added ``temp_volume`` and
    ``worker_exit_log_path`` after the two duration-budget fields; every earlier field stays required."""
    import dataclasses

    fields = dataclasses.fields(gate.GateResult)

    assert all(field.default is dataclasses.MISSING for field in fields[:-4])
    assert [field.name for field in fields[-4:]] == [
        "duration_budget",
        "duration_budget_skipped",
        "temp_volume",
        "worker_exit_log_path",
    ]
    assert [field.default for field in fields[-4:]] == [None, None, None, None]
```
REPLACE:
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


def test_read_failed_nodeids_tells_no_record_from_no_failure(gate: ModuleType, tmp_path: Path) -> None:
    """BF-1030 (#1967): only a file the controller wrote says what failed; anything else is unknown (None)."""
    path = tmp_path / "run.failures.jsonl"
    assert gate._read_failed_nodeids(path) is None, "no file is no record, never 'none failed'"
    path.write_text("", encoding="utf-8")
    assert gate._read_failed_nodeids(path) == []
    path.write_text(
        '{"nodeid": "tests/b.py::t"}\n{"nodeid": "tests/a.py::t"}\n{"nodeid": "tests/b.py::t"}\n', encoding="utf-8"
    )
    assert gate._read_failed_nodeids(path) == ["tests/a.py::t", "tests/b.py::t"]
    path.write_text('{"nodeid": "tests/a.py::t"}\nnot json\n', encoding="utf-8")
    assert gate._read_failed_nodeids(path) is None
    path.write_text('{"node": "tests/a.py::t"}\n', encoding="utf-8")
    assert gate._read_failed_nodeids(path) is None


def test_the_wrapper_readers_take_json_too_deep_to_parse_for_no_record(gate: ModuleType, tmp_path: Path) -> None:
    """BF-1030 (#1967), S2b review round 1 (F2): valid JSON nested past the parser's recursion limit raises
    RecursionError, not ValueError. Both new readers return None, so the exit code and receipt never depend on it."""
    too_deep = "[" * 100_000 + "]" * 100_000
    failures = tmp_path / "run.failures.jsonl"
    failures.write_text(too_deep + "\n", encoding="utf-8")
    record = tmp_path / "docs" / "development" / "gate-flake-record.json"
    record.parent.mkdir(parents=True)
    record.write_text(too_deep, encoding="utf-8")

    assert gate._read_failed_nodeids(failures) is None
    assert gate._flake_listed(tmp_path, ["tests/a.py::t"]) is None


def _manifest_path(repo: Path) -> Path:
    return next(
        path
        for path in (repo / "logs" / "gates").glob("*.json")
        if not path.name.endswith((".receipt.json", ".collection.json"))
    )


def _passed_nodeids(repo: Path) -> list[str]:
    """The node ids the gate plugin's controller wrote to ``<stem>.passed.jsonl``."""
    text = _manifest_path(repo).with_suffix(".passed.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def _head_tree(repo: Path) -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True).strip()


def test_main_records_the_tested_tree_and_no_failure_on_a_green_full_gate(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_green.py").write_text("def test_green():\n    assert True\n", encoding="utf-8")
    _commit_paths(repo, "tests/test_green.py", message="green fixture")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )
    receipt_path = repo / "logs" / "gates" / "green.receipt.json"

    exit_code = gate.main(
        ["--repo-root", str(repo), "--workers", "1", "--label", "green", "--receipt", str(receipt_path)]
    )
    manifest = _only_manifest(repo)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))

    assert exit_code == 0
    assert manifest["tested_tree"] == _head_tree(repo)
    assert manifest["failed_nodeids"] == []
    assert manifest["flake_listed"] is None, "the fixture repository has no flake record"
    assert _passed_nodeids(repo) == ["tests/test_green.py::test_green"]
    assert set(receipt) == _RECEIPT_KEYS, "the receipt is unchanged"


def test_main_records_exactly_the_failed_nodes_and_which_the_record_lists(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tests" / "test_mixed.py").write_text(
        "import pytest\n\n\n"
        "def test_ok():\n    assert True\n\n\n"
        "def test_listed_failure():\n    assert False, 'bf1030 planted listed'\n\n\n"
        "def test_new_failure():\n    assert False, 'bf1030 planted new'\n\n\n"
        "@pytest.mark.skip(reason='bf1030 planted skip')\n"
        "def test_skipped():\n    pass\n",
        encoding="utf-8",
    )
    record = repo / "docs" / "development" / "gate-flake-record.json"
    record.parent.mkdir(parents=True)
    record.write_text(
        json.dumps({"schema_version": 1, "entries": [{"nodeid": "tests/test_mixed.py::test_listed_failure"}]}),
        encoding="utf-8",
    )
    _commit_paths(repo, "tests/test_mixed.py", "docs/development/gate-flake-record.json", message="mixed fixture")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )

    exit_code = gate.main(["--repo-root", str(repo), "--workers", "1", "--label", "mixed"])
    console = capsys.readouterr().out
    manifest = _only_manifest(repo)
    failures = [
        json.loads(line)
        for line in _manifest_path(repo).with_suffix(".failures.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert exit_code == 1
    assert manifest["tested_tree"] == _head_tree(repo)
    assert manifest["failed_nodeids"] == [
        "tests/test_mixed.py::test_listed_failure",
        "tests/test_mixed.py::test_new_failure",
    ]
    assert manifest["flake_listed"] == ["tests/test_mixed.py::test_listed_failure"]
    assert [(failure["nodeid"], failure["when"]) for failure in failures] == [
        ("tests/test_mixed.py::test_listed_failure", "call"),
        ("tests/test_mixed.py::test_new_failure", "call"),
    ]
    assert "bf1030 planted listed" in failures[0]["message"]
    assert _passed_nodeids(repo) == ["tests/test_mixed.py::test_ok"], "a skipped node is not a pass (review round 1, F1)"
    assert "Flake record: 2 failed, 1 listed in docs/development/gate-flake-record.json" in console


def test_a_preflight_only_run_records_the_staged_tree_it_tested(
    gate: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = _make_gate_repo(tmp_path)
    (repo / "tracked.txt").write_text("staged for bf1030\n", encoding="utf-8")
    _git(repo, "add", "tracked.txt")
    monkeypatch.setattr(gate, "_running_pytest_processes", lambda: [])
    monkeypatch.setattr(
        gate, "_preflight_specs", lambda _root: [gate.PhaseSpec("preflight", [sys.executable, "-c", "pass"])]
    )

    exit_code = gate.main(["--repo-root", str(repo), "--preflight-only", "--label", "staged-tree"])
    manifest = _only_manifest(repo)
    index_tree = subprocess.check_output(["git", "write-tree"], cwd=repo, text=True).strip()

    assert exit_code == 0
    assert index_tree != _head_tree(repo), "premise: the staged change is part of the tested tree"
    assert manifest["tested_tree"] == index_tree
    assert manifest["failed_nodeids"] is None and manifest["flake_listed"] is None
```

`_RECEIPT_KEYS` (`:2988`) and `_commit_paths` (`:3017`) are module-level and earlier in the file. `subprocess`, `json` and `sys` are imported (`:6-12`).

### Section 17: S2b, the orchestrator's standing order (`.github/agents/orchestrator.agent.md`)

SEARCH:
```
A rerun of selected tests outside the wrapper, serial or parallel, stays diagnostic (**Run broad gates through the canonical wrapper**).

## Stopping (Standing Order)
```
REPLACE:
```
A rerun of selected tests outside the wrapper, serial or parallel, stays diagnostic (**Run broad gates through the canonical wrapper**).

- **Flake record (BF-1030, #1967).** Each gate manifest records `tested_tree` (the tree object the run tested), `failed_nodeids` (the node ids that failed; null when pytest left no record) and `flake_listed` (those of them that `docs/development/gate-flake-record.json` lists), and the console line names them. A listed failure is still a red gate, and the gate adds no flake-specific retry (xdist's own recovery from a lost worker is unchanged): say in the gate report which listed test failed, then rerun the canonical gate on the same tree at the same worker count. Weekly, in the first main-lane session on or after Monday, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gate_flake_record.py --check`. When it reports a test that failed in one run and passed in a green full gate of the same `tested_tree` (that run's `<stem>.passed.jsonl` lists it), run it again with `--write`, have the Architect classify each new or recurred entry (made deterministic, marked `process_timing`, or kept open with its issue), and land the record, with `last_reviewed` updated, through a normal PR.

## Stopping (Standing Order)
```

### Section 18: S2b, the Testing Standards bullet (`docs/development/engineering-principles.md`)

SEARCH:
```
- **No test pollution**: Tests must clean up any resources they create (temp files, background tasks, DB entries). Use `tmp_path` fixture for files, `try/finally` or context managers for cleanup.
```
REPLACE:
```
- **No test pollution**: Tests must clean up any resources they create (temp files, background tasks, DB entries). Use `tmp_path` fixture for files, `try/finally` or context managers for cleanup.
- **Scheduler-dependent tests (BF-1030, #1967)**: remove a test's dependence on the host's scheduler where you can: a readiness handshake, a held clock, or a margin far from the property under test. A test whose verdict still depends on it (a real child process that must start, or work that must finish, inside a wall-clock bound) carries `@pytest.mark.process_timing(reason="<the bound>")`, and `tests/test_bf1030_process_timing_marker.py` refuses a mark without a literal reason. The marker changes nothing in today's gates. Tests that failed and passed on one tree are listed in `docs/development/gate-flake-record.json`.
```

### Section 19: S2b, trackers (`PROGRESS.md`)

SEARCH:
```
# ProbOS Progress

**BF-1009 (2026-11-29), #1895
```
REPLACE:
```
# ProbOS Progress

**BF-1030 (2026-11-30), #1967 -- the gate's flaky tests are made deterministic or marked, and a flake record lists the tests that failed and passed on one tree.**
- **Deterministic (S1).**
  - The shutdown-dump test's leftover thread waits for its dump, then cancels the dump timer itself, so no dump runs through interpreter shutdown: the 2026-11-29 failure was an access violation.
  - The lowered-run test lowers 30 s to 20 s instead of 5 s to 2 s.
- **Marked (S2a).** `process_timing(reason=...)` is registered in `pyproject.toml` (`addopts` untouched) and marks the BF-893 file, the AD-1198 cluster gate, AD-1246 M2, BF-874's two linearity tests and AD-822b's criterion-7 budget, now a test of its own. `tests/test_bf1030_process_timing_marker.py` refuses a mark without a literal reason. The marker changes nothing in today's gates; AD-1391 (#1968) is to add the serial pass.
- **The record (S2b).** The gate plugin's controller writes `<stem>.failures.jsonl` and `<stem>.passed.jsonl` (the nodes it saw pass; a skipped, xfailed or xpassed node is not a pass). Manifests gain `tested_tree`, `failed_nodeids` and `flake_listed` (the receipt is unchanged). `scripts/gate_flake_record.py --check|--write` (stdlib) groups manifests by tested tree and pairs a failure with the earliest green full gate of that tree that passed the node, and `docs/development/gate-flake-record.json` holds the 21 seeded tests (25 pairs from 183 full gates; 6 open). No flake-specific retry and no new dependency. Contract `prompts/bf-1030-flaky-tests-and-flake-record.md`.

**BF-1009 (2026-11-29), #1895
```

### Section 20: S2b, trackers (`DECISIONS.md`)

SEARCH:
```
## Era V — Civilization (Phases 31-36)

### BF-1009
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1030 -- the gate's flaky tests are made deterministic or marked, and a flake record lists same-tree flakes (2026-11-30, #1967)

- *Same tree means `tested_tree`.* It is the tree object the run tested (`git write-tree` in the materialized root), not the commit (an amend or rebase keeps the tree) and not `snapshot_before.head` (a preflight run adds the staged diff). A flake is a node that failed in one run and passed in a green full gate of the same tree.
- *Passed means the controller saw it pass.* The pass evidence is the controller's `<stem>.passed.jsonl`, not the green run's exit code, which shows that no node failed but not that a given node ran and passed (it may have been skipped, xfailed or xpassed). A green run without that file is no evidence, so a fault loses a pair and never invents one.
- *No flake-specific retry.* A retry would hide the recurrence the record exists to catch and would break the exactly-once proof. A listed failure is still a red gate. xdist's own recovery from a lost worker is unchanged.
- *The marker before the pass.* `process_timing` is metadata until AD-1391 (#1968) designs its serial pass, together with the change to the "no collection changes" rule that its selected gate needs.
- *M2 stays repaired, not rewritten.* No recurrence since `a316b4c0`; the rewrite would have patched a private method across a module boundary.
- *Failure texts* travel in the controller's `<stem>.failures.jsonl`, not in the manifest, which keeps three fields that AD-1391 reads by name.

### BF-1009
```

`docs/development/roadmap.md` gets no row: its Bug Tracker table ends at BF-683, and recent BFs (BF-1009) add none.

## 7. Tests (named)

| Slice | Test | What it proves |
|---|---|---|
| S1 | `test_a_process_held_open_at_exit_by_a_leftover_thread_is_dumped_during_shutdown` (rewritten) | A dump during `threading._shutdown` exists, and the nested run exits 0 with no dump left running. |
| S1b | `test_supervisor_parent_death_terminates_child` (rebuilt; not in this batch) | Slice S1b: its row, and the property it proves, are in the S1b prompt. This batch does not change the test. |
| S1 | `test_lowered_run_that_finishes_carries_no_wall_clock` (rewritten) | Lowered 30 s to 20 s; finished; no `wall_clock`. |
| S2a | `test_validate_healthy_dir_returns_ok` (correctness only) and `test_validate_healthy_dir_meets_the_criterion_7_budget` (new, marked) | The split. |
| S2a | `test_every_process_timing_mark_names_its_bound` | No malformed mark in `tests/`. |
| S2a | `test_the_marks_bf1030_placed_stay_placed` | The six placements stay. |
| S2a | `test_the_marker_is_registered_with_pytest` | Registered; `addopts` untouched. |
| S2a | `test_the_guard_reads_each_planted_mark` (7 cases) | Named, bare, no reason, blank, positional, computed module mark, extra keyword. |
| S2a | `test_the_scan_of_a_tree_reads_declared_encodings_and_skips_what_python_cannot_parse` | A declared non-UTF-8 source is read by the parser; a source Python cannot parse is skipped, not an error. |
| S2b | `tests/test_bf1030_flake_record.py` (20 tests, 31 cases) | The pair rule (same tree, a green run whose passed file lists the node), the skips, the unreadable reports, `--write`, recurrence on a listed node, 12 invalid records with a valid control, the committed record, and the plugin's controller and worker paths. The six added in review round 1 are below. |
| S2b | `test_a_green_run_passes_a_node_only_when_its_passed_record_lists_it` (F1) | An earlier green run that skipped the node is not its pass; the pair names the later run that passed it. |
| S2b | `test_a_green_run_without_a_passed_record_is_no_evidence` (F1) | A green run with no passed file yields no pair. |
| S2b | `test_the_controller_writes_the_nodes_it_saw_pass` (F1) | Setup skip, call skip, xfailed, xpassed, a failed teardown after a passed call and a failed call are not passes; only the plain pass is listed. |
| S2b | `test_a_fault_while_recording_outcomes_withholds_the_passed_file` (F1) | An unreadable report leaves no passed file, never a partial one. |
| S2b | `test_json_too_deep_to_parse_is_unreadable_never_a_crash` (F2) | Too-deep manifest: reported unreadable; too-deep failures line: skipped; too-deep passed file: no evidence; too-deep record: exit 2. |
| S2b | `test_the_report_escapes_what_the_console_cannot_encode` (F3) | On a cp1252 stream, `--check` and `--write` print an escape for CJK and keep the accented letter; the record holds the real node id. |
| S2b | `test_an_invalid_record_is_refused_with_exit_2`, cases `class-list`, `class-dict`, `status-list`, `status-dict` (F5) | An unhashable class or status is refused by its own rule with exit 2, not TypeError. |
| S2b | `test_the_wrapper_readers_take_json_too_deep_to_parse_for_no_record` (F2) | `_read_failed_nodeids` and `_flake_listed` return None. |
| S2b | `test_gate_result_ends_with_seven_trailing_optional_fields` (renamed from `..._four_...`) | The field order. A pinned contract is updated in place, with the reason in its docstring. |
| S2b | `test_read_failed_nodeids_tells_no_record_from_no_failure` | None against `[]`. |
| S2b | `test_main_records_the_tested_tree_and_no_failure_on_a_green_full_gate` | `tested_tree == HEAD^{tree}`, `failed_nodeids == []`, the passed file lists the one test, receipt keys unchanged. This is the seam test: wrapper, real pytest, plugin, files, manifest. |
| S2b | `test_main_records_exactly_the_failed_nodes_and_which_the_record_lists` | Exact ids (a skip is not a failure), `flake_listed` is a subset, the console line, and the passed file lists only `test_ok` (a real skip is not a pass: the reviewer's F1 probe, end to end). |
| S2b | `test_a_preflight_only_run_records_the_staged_tree_it_tested` | `tested_tree` is the index tree including the staged diff. |

## 8. Mutation rows

Not executed by the Architect: pytest was not run in this drafting call (the host is shared with another lane's gates). These rows are the Builder's targeted campaign (Testing Standards: baseline first, single-line anchors, in place with `.mutbak`).

| Row | Mutant | Expected |
|---|---|---|
| S1-M1 | `StallWatchdog.pytest_unconfigure` (`scripts/_ci_shard_pytest_plugin.py:302`): `self.arm()` becomes `faulthandler.cancel_dump_traceback_later()` (add the import inside the mutant). | Killed: no dump is taken during `_shutdown`; the thread waits out 30 s, the dump file holds no frame, and the first frame assertion (`"_bf1030_waits_for_its_dump" in text`) fails, before the `_shutdown` one. |
| S1-M2 | The generated `_bf1030_waits_for_its_dump` returns at once (insert `    return\n` as its first line in `LEFTOVER_THREAD`). | Killed: the thread is gone before shutdown, so no dump holds its frame and the first frame assertion fails. |
| S1-M3, S1-M4 and the S1-M3 control | Moved to slice S1b with the supervisor test: this batch does not change that test, so they are not run here. |
| S1-M5 | `code_execution_tool.py:859`: `and res.timed_out` removed. | Killed by `"wall_clock" not in result.output`. |
| S1-F1 (fault, not mutant) | The lowered-run child sleeps 3.0 s instead of 0.3. | Passes at the 20 s clock. With the old 2.0 s clock it fails: the margin is what changed. |
| S2a-M1 | `_reason_problem` returns `None` at its first line. | Killed: 5 planted cases fail (bare stays reported by the other branch). |
| S2a-M2 | `scan` drops the module-level `pytestmark` loop. | Killed by `test_the_marks_bf1030_placed_stay_placed` (two `<module>` placements) and the `computed-module` case. |
| S2a-M3 | `scan` loses its `try:`/`except SyntaxError:` (`tree = ast.parse(source, filename=filename)` alone). | Killed by the tree test: `helper.py` raises `SyntaxError`. |
| S2a-M4 | `_marked_files` reads text, not bytes (`data = path.read_text(encoding="utf-8", errors="replace")`). | Killed by the tree test's last assertion: `legacy.py` decodes to `caf\ufffd = 1`, does not parse, and `scan` returns no scope. |
| S2b-M1 | `_read_failed_nodeids` returns `[]` for a missing file. | Killed by `test_read_failed_nodeids_tells_no_record_from_no_failure`. |
| S2b-M2 | `_note_failure` records `report.failed or report.skipped`. | Killed: `failed_nodeids` gains `test_skipped`; the plugin test gains `test_skip`. |
| S2b-M3 | `tested_tree = _tested_tree(gate_root)` becomes `_git_bytes(repo_root, "rev-parse", "HEAD^{tree}")...`. | Killed by the preflight staged-tree test. |
| S2b-M4 | `_flake_listed` returns `failed_nodeids`. | Killed: `flake_listed` would include `test_new_failure`. |
| S2b-M5 | `find_pairs` drops `run.green and` from the `passes` comprehension (any run's passed file counts). Reworded in review round 1 for the new `find_pairs`. | Killed by `test_two_red_runs_of_one_tree_are_not_a_pair`: red-2's passed file lists NODE, so only the green-run rule refuses the pair. |
| S2b-M6 | `find_pairs` groups by `run.head` instead of `run.tested_tree`. | Killed by `test_failures_on_another_tree_of_the_same_head_are_not_a_pair`. |
| S2b-M7 | `_entry_problems` drops the class B marked check (the test of the `if entry_class == "B" and not marked:` branch becomes `and False`, so the `elif` below it stays). | Killed by `class-b-unmarked`: its status is the one an unmarked class B entry implies, so only the class B rule refuses it. |
| S2b-M8 (control) | Add a key to the receipt in `_write_success_receipt`. | Killed by the existing `_RECEIPT_KEYS` tests (`tests/test_run_test_gate.py:3107`, `:3257`, `:3364`) and the new green test. It proves the receipt pin is live. |
| S2b-M9 (F1) | `find_pairs`'s `witness` becomes `next((green for green, passed in passes), None)` (the earliest green run, whatever it passed: v8's rule). | Killed by `test_a_green_run_passes_a_node_only_when_its_passed_record_lists_it`: the pair names `green-skipped-it`. |
| S2b-M10 (F1) | `find_pairs`'s witness test `passed is not None and nodeid in passed` becomes `passed is None or nodeid in passed` (no file reads as "everything passed"). | Killed by `test_a_green_run_without_a_passed_record_is_no_evidence` (exit 1). |
| S2b-M11 (F1) | `_note_outcome` drops `or hasattr(report, "wasxfail")`. | Killed by `test_the_controller_writes_the_nodes_it_saw_pass`: `test_xpassed` is listed. |
| S2b-M12 (F1) | `_note_outcome`'s first test drops `report.failed or`. | Killed by the same test: `test_teardown_fails` is listed (its call passed; only its teardown failed). |
| S2b-M13 (F1) | `_passed_body` drops `if _OUTCOME_FAULTS: return None` (both lines). | Killed by `test_a_fault_while_recording_outcomes_withholds_the_passed_file`: the file is written with `test_ok`. |
| S2b-M14 (F2) | `_read_failed_nodeids`'s per-line `except (ValueError, RecursionError):` becomes `except ValueError:`. | Killed by `test_the_wrapper_readers_take_json_too_deep_to_parse_for_no_record` (RecursionError escapes). |
| S2b-M15 (F2) | `_flake_listed` drops `RecursionError` from its `except` tuple. | Killed by the same test. |
| S2b-M16 (F2) | `load_run`'s `except (OSError, ValueError, RecursionError)` drops `RecursionError`. | Killed by `test_json_too_deep_to_parse_is_unreadable_never_a_crash` (`deep.json`). |
| S2b-M17 (F2) | `main`'s record read drops `RecursionError`. | Killed by the same test (`deep-record.json`). |
| S2b-M18 (F2) | `_messages`'s per-line `except` drops `RecursionError`. | Killed by the same test (the red run's first failures line). |
| S2b-M19 (F2) | `read_passed`'s per-line `except` drops `RecursionError`. | Killed by the same test (`green-early`'s passed file). |
| S2b-M20 (F3) | `_say`'s body becomes `print(line)`. | Killed by `test_the_report_escapes_what_the_console_cannot_encode` (UnicodeEncodeError on the cp1252 stream). |
| S2b-M21 (F5) | `class_ok` becomes `entry_class in CLASSES` (the `isinstance` dropped). | Killed by the `class-list` and `class-dict` cases (TypeError instead of exit 2). |
| S2b-M22 (F5) | `status_ok` becomes `status in STATUSES`. | Killed by the `status-list` and `status-dict` cases. |

Review round 1 note: the reviewer ran M7 against v7's case and it survived; v8's case (`update(marked=False, status="fixed")`, section 15) is the repair, so M7 is rerun as written. The worker-ownership and unwritable-destination plugin tests are controls, not reverted-fix guards, as the reviewer says; that is their role, and they are kept as they are.

## 9. Gate, completion and the watch

- **Gate.** The orchestrator runs it once, after the Diff Reviewer rounds: `--label bf-1030`, `--receipt logs/gates/bf-1030.receipt.json`, the default 12 workers. Accept it only if all of these hold:
  - exit 0;
  - the manifest's `tested_tree` equals `git rev-parse HEAD^{tree}`;
  - `failed_nodeids == []`;
  - `flake_listed == []`;
  - `<stem>.passed.jsonl` exists beside the manifest and is not empty (the 12-worker end-to-end check of review round 1's F1 repair; no count is compared, because the passed file's rule excludes xfail and xpass outcomes and the JUnit's totals were not checked against it);
  - `scripts/gate_flake_record.py --check` exits 0.

  A red gate is triaged to its slice. If the failed test is listed, the console line says so; it is still red.
- **Completion rule for #1967** (consult `q1030-1`, kept; amended at the second brake). The orchestrator marks #1967 complete when the batch has merged, the record exists and slice S1b (the supervisor's parent-death test) has landed. The closing comment shows:
  - criterion 1: the 14 named tests, each deterministic or marked, per section 3;
  - criterion 2: the record.

  It says plainly that criterion 3 (20 full gates with no listed flake on an unchanged tree) is not yet met, and that the watch tracks it:
  - a checklist item on #1968;
  - the record's `watch` block, with `after_commit` set to the merge commit in that same follow-up PR, or in the first weekly review.

  #1968's own "Done when" requires BF-1030 closed, so #1967 is not left open for the watch. It is left open for slice S1b, which therefore lands before AD-1391 (#1968) can be completed.
- **Counting rule.** Count the 20 consecutive canonical full-suite wrapper runs after the merge commit: any lane, receipted or failed, nightlies included, selected-subset runs excluded. A listed test, or any of #1967's 14 named tests, that fails and then passes on one `tested_tree` inside that window reopens #1967. It gets no new BF. "Passes" means what `find_pairs` means (review round 1, F1): a green full gate of that tree whose `<stem>.passed.jsonl` lists the test; a green run that skipped it, or that left no passed file, does not count. Adding "or any of the 14" tightens the consult's rule: five named tests are not in the record because they never paired, and they must not escape the watch.
- **Where the open entries are tracked (orchestrator, 2026-11-30: no new follow-up issue).** The orchestrator's duplicate search of all issues (open and closed, with a control) found an owner for most of them, so the record's `issue` fields already name them and nothing is moved after the merge:
  - ad963a (WinError 10055): #1754 GATE-F1 `[#1720]`, open;
  - issue1419 (the leftover `KnowledgeStore._flush_pending` task): #1820 item bf-985 F3, open; the completion adds a comment there with the second occurrence;
  - the two recall entries: #1905 F5, open;
  - ad1195 and knowledge_store (worker crashes, cause unrecorded): #1876, as a new item G5 added at completion;
  - the ci_shard test's access violation: #1905 F6, which this batch repairs; the completion ticks it with the honest note that the mechanism is inferred;
  - blind spot 2 of section 16: #1876 G1, already filed;
  - blind spot 1 of section 16: a note on #1905 F6.

  A finding of the build or the review rounds that is not repaired here goes to one follow-up issue of this wave, filed only if there is one.

## 10. What this does NOT change

- Production code under `src/probos` (no restart), `config/system.yaml`, and the receipt schema and its readers (`wave-orchestrator.ps1`, the orchestrator's receipt validator outside the repo).
- `addopts`, `_PYTEST_CONTROL_ENV`, the collection and exactly-once rules (`scripts/run_test_gate.py:1312-1457`) and the worker files' keys.
- The CI shard plugin (`scripts/_ci_shard_pytest_plugin.py`). Its repeating dump through finalization is a blind spot (section 16), not changed here.
- Any test not named in section 3, and any wall-clock bound outside the marked files. The consult found 60 bound assertions in 45 files and deferred the census: the record is the detector.
- No retry, no rerun plugin, no new dependency, and no scheduled task.

## 11. Forward compatibility with AD-1391 (#1968)

AD-1391's first design consult runs after this contract is frozen, against these names. They are stable from this batch on:
- **Manifest fields:**
  - `tested_tree` (str, 40 or 64 hex, or null);
  - `failed_nodeids` (sorted list of pytest node ids, or null for no record);
  - `flake_listed` (list, or null).

  They are trailing optional `GateResult` fields, so a reader must read them by name and treat a missing key as a manifest from before BF-1030.
- **Marker:** `pytest.mark.process_timing(reason="...")`, with exactly one literal keyword `reason`, on a function or in a module `pytestmark`. The guard's `scan` is importable from `tests/test_bf1030_process_timing_marker.py` for AD-1391's own census if it wants one.
- **Record:** `docs/development/gate-flake-record.json`, `schema_version` 1. Its keys:
  - entries: `nodeid`, `status`, `class`, `marked`, `repaired_by`, `issue`, `mechanism`, `evidence`;
  - top level: `watch`.

  A schema change bumps `schema_version` and updates `scripts/gate_flake_record.py` in the same change.
- **Reserved:** a manifest key `selection` marks a selected-subset run. `gate_flake_record.py` already skips such a manifest, because a green subset run does not show that an unselected node passed. AD-1391 decides that field's shape, and extends `find_pairs` if a selected run should count as a pass for the nodes it ran (its passed file already names them). Today the skip tests `selection` for truth, so a falsey value is admitted (section 16, blind spot 9): AD-1391 settles presence against truth when it lands the field's producer.
- **Failures file:** `<stem>.failures.jsonl`, one JSON object per failed node, with the keys `nodeid`, `when` and `message`.
- **Passed file:** `<stem>.passed.jsonl`, one JSON string per line, sorted: the node ids the controller saw pass (call passed, no `wasxfail`, no failed or skipped phase). Written by the controller only, at session finish, atomically; absent after an outcome fault. A reader treats absence as "no evidence". The wrapper does not read it, and the receipt and `GateResult` do not name it.

## 12. Tracking

- `PROGRESS.md`: the entry in section 6, Section 19 (S2b commit).
- `DECISIONS.md`: the entry in Section 20 (S2b commit).
- `docs/development/roadmap.md`: none (see Section 20).
- #1967: orchestrator, under section 9.
- #1968: one checklist item for the watch.

## 13. Acceptance criteria

1. The two S1 tests pass serially, and S1-M1, S1-M2 and S1-M5 are killed. The supervisor's parent-death test is unchanged from the base (slice S1b owns it, with its mutation rows and its leak check).
2. Every mark in section 6 is in place, and the guard passes and kills S2a-M1 to S2a-M4.
3. The manifest of a real wrapper run carries `tested_tree`, `failed_nodeids` and `flake_listed` as section 7 specifies, its `<stem>.passed.jsonl` lists the nodes that passed and no skipped one, and the receipt's keys are unchanged.
4. `scripts/gate_flake_record.py --check` exits 0 on the batch head's local `logs/gates/`, and `--check` against the committed record validates it.
5. The committed record has 21 entries and 25 pairs, which match `flake-seed.json` on nodeid, tree, both manifest names and `started_at`. It is in the writer's canonical format.
6. `tests/test_standing_orders_layout.py` passes. The pins this batch touches are:
   - `test_no_sentence_is_duplicated_across_instruction_files` (`:381-393`): the two bullets share no sentence;
   - `test_pointer_paths_exist` (`:652-664`): `scripts/gate_flake_record.py` exists in the same commit as the bullet that names it;
   - `test_each_section_has_exactly_one_owner` (`:369-378`): no heading is added;
   - `test_engineering_principles_acceptance_line_still_resolves` (`:356-363`): `### Testing Standards` stays.
7. The canonical gate meets section 9.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Verified Against Codebase (2026-11-30, at `528a7064`)

| Claim | Command | Hit |
|---|---|---|
| GateResult and its trailing optional fields | `grep -n "class GateResult" scripts/run_test_gate.py` | `168: class GateResult:`; `194-199` the four optional fields |
| committed-tree check uses write-tree | `grep -n "write-tree" scripts/run_test_gate.py` | `497: index_tree = _git_bytes(repo_root, "write-tree")...`; `1744` |
| materialized root applies the staged diff | `grep -n '"apply", "--index"' scripts/run_test_gate.py` | `655: ["git", "apply", "--index", "--binary", ...]` |
| pytest env sets the collection dir | `grep -n "PROBOS_GATE_COLLECTION_DIR" scripts/run_test_gate.py` | `72`, `846` |
| control env stripped | `grep -n "_PYTEST_CONTROL_ENV = " scripts/run_test_gate.py` | `70` (`72-78` names) |
| worker files globbed by name | `grep -n 'glob("gw\*.json")' scripts/run_test_gate.py scripts/_gate_timing.py` | `run_test_gate.py:1321`, `_gate_timing.py:343` |
| collection rule and exactly-once | read `scripts/run_test_gate.py:1360-1418` | `canonical gate forbids collection item changes`; `executed node IDs more than once` |
| manifest written with asdict | `grep -n "def _write_manifest" scripts/run_test_gate.py` | `1580`; `1582: json.dumps(asdict(result), indent=2, sort_keys=True)` |
| artifact stem | `grep -n "def _artifact_paths" scripts/run_test_gate.py` | `463`; `470-474` `.log`, `.xml`, `.json` |
| collection dir and exit log names | read `scripts/run_test_gate.py:1870-1872` | `.collection-workers`, `.collection.json`, `.workers.jsonl` |
| main's SEARCH anchors | read `scripts/run_test_gate.py:1907-1911`, `1939-1942`, `1992-1993`, `2122-2127`, `2159-2165`, `2191-2192` | as quoted in Section 12 |
| console writer is console only | `grep -n "def _write_console" scripts/run_test_gate.py` | `948-952` (stdout only) |
| summary regex | read `scripts/run_test_gate.py:87-91` | requires `in <n>s` |
| plugin executed set and hooks | read `scripts/_gate_pytest_plugin.py:19`, `180-222` | `_EXECUTED_NODES`; logreport; sessionfinish worker-only early return at `193` |
| xdist forwards crash reports to the controller | `grep -n "def handle_crashitem\|pytest_runtest_logreport(report" .venv/Lib/site-packages/xdist/dsession.py` | `329`, `432`, `452` |
| CI-shard dump timer repeats and is re-armed | read `scripts/_ci_shard_pytest_plugin.py:267-302` | `arm()` uses `repeat=True`; sessionfinish and unconfigure arm |
| pytest faulthandler plugin does not cancel at unconfigure | read `.venv/Lib/site-packages/_pytest/faulthandler.py:48-59`, `100-119` | `faulthandler.disable()` only; cancels in runtest_protocol (timeout > 0), enter_pdb, exception_interact |
| cancel joins the watchdog; the dump runs without the GIL | WebFetch `cpython/3.12/Modules/faulthandler.c` | `cancel_dump_traceback_later`: release cancel_event, acquire `thread.running`; `faulthandler_thread` calls `_Py_DumpTracebackThreads(thread.fd, thread.interp, NULL)` |
| interpreter | `grep version D:/ProbOS/.venv/pyvenv.cfg` | `version_info = 3.12.13` |
| shutdown test and BLOCKER | read `tests/test_ci_shard_pytest_plugin.py:528-533`, `594-615` | as quoted; BLOCKER also used at `545`, `575` |
| ci-shard harness strips the collection dir | read `tests/test_ci_shard_pytest_plugin.py:115-136` | `121` excludes `PROBOS_GATE_COLLECTION_DIR` |
| supervisor test | read `tests/test_run_test_gate.py:1870-1919` | as quoted |
| PowerShell probe per poll | read `tests/test_run_test_gate.py:1652-1665` | `powershell.exe ... Get-Process` |
| supervisor poll, kill and liveness | `grep -n "taskkill\|def _parent_is_alive\|sleep(0.1)" scripts/_gate_process_supervisor.py` | `19`, `48`, `221` |
| rebuilt supervisor test's citations (S1 amendment, used by slice S1b) | read `scripts/_gate_process_supervisor.py:48-74`, `165-225` | `48-74` `_parent_is_alive`, a pid probe (`69` `os.kill(process_id, 0)`); `169-184` the refusals that return 125 before any child, `181-184` the one stdin read for `G`; `192-193` the SIGTERM handler, `208-211` its join; `217-220` parent death: `_terminate_child_tree`, `process.wait()`, `return 125` |
| production passes `--parent-pid` | `grep -n "parent-pid" scripts/run_test_gate.py` | `591` (the cleanup watcher), `985` (the supervised command) |
| direct-spawn pattern and primary-error pattern | read `tests/test_run_test_gate.py:2031-2085`, `scripts/run_test_gate.py:670-692` | the POSIX direct-spawn test; `except BaseException as exc: active_error = exc; raise`, then `active_error.add_note(message)` |
| no `contextlib` in the test file | read `tests/test_run_test_gate.py:1-17` | the import block has no `contextlib` |
| 09-06 failure text | `grep -n -A1 test_supervisor_parent_death logs/architect/inputs/flake-census.txt` | `14: assert not True  +  where True = _process_exists(79584)` |
| ci-shard failure text | read `logs/architect/inputs/flake-census.txt:230-232` | `assert 3221225477 == 0` after `1 passed in 0.02s` |
| lowered-run test | read `tests/test_ad1246_long_run_units.py:610-660` | `max_runtime_seconds=2.0` at `627`; `"timeout": 5` at `637`; `== 2.0` at `643`, `650` |
| planner arithmetic | read `src/probos/execution/long_runs.py:109-113`, `390-416` | `inf` without a deadline; `applied = max(ceiling, min(wanted, max_runtime, remaining))`; reason `max_runtime` |
| wall_clock only on timeout | `grep -n "wall_clock" src/probos/tools/code_execution_tool.py` | `859: if plan is not None and plan.wall_clock is not None and res.timed_out:` |
| 359f0980 did not touch the lowered-run test | `git show 359f0980 -- tests/test_ad1246_long_run_units.py` | one hunk, `test_plan_long_run_turn_time_left_lowers_the_request` |
| M2 at HEAD | read `tests/test_ad1246_long_run_promotion.py:469-515` | 2.5 s poll at `500`, deadline 3.0 at `481` |
| ad822b test | read `tests/test_ad822b_hnsw_validation.py:98-123` | `_BUDGET_MS = 50`, `_median_ms`, the test |
| bf874 tests | read `tests/test_bf874_dm_callsign_and_fail_closed.py:275-292` | both linearity tests, `< 1.0` |
| bf893 header has no pytestmark | `grep -n "^pytestmark" tests/test_bf893_process_tree.py` | none; anchor `63-66` |
| ad1198 module marks | `grep -n "pytestmark" tests/test_ad1198_cluster_gate.py` | `37: pytestmark = [pytest.mark.slow, pytest.mark.heavy_fixture]` |
| ad1198 wiring reads function names only | read `tests/test_ad1198_admission_wiring.py:318-321` | `{node.name for node in gate.body if isinstance(node, ast.FunctionDef)}` |
| markers and addopts | read `pyproject.toml:196-201` | `addopts = "-n 16 --dist=loadfile"`; three markers |
| GateResult fields pin | read `tests/test_run_test_gate.py:3520-3534` | the four-field test |
| GateResult constructors without the new fields | read `tests/test_ad1299_s1a_repair_candidate.py:155-165`, `tests/test_bf1006_gate_worker_exit_log.py:224-234` | keyword constructors ending at `temp_volume` |
| receipt key pins | `grep -n "_RECEIPT_KEYS" tests/test_run_test_gate.py` | `2988`, `3107`, `3257`, `3364` |
| fixture helpers | `grep -n "^def _only_manifest\|^def _commit_paths\|^def _make_gate_repo" tests/test_run_test_gate.py` | `104`, `3017`, `62` |
| a failing full-gate fixture pattern | read `tests/test_run_test_gate.py:1322-1337` | `--workers 1`, `exit_code == 1` |
| preflight-only with a staged diff | read `tests/test_run_test_gate.py:1340-1387` | `--preflight-only`, staged `tracked.txt`, exit 0 |
| timing tests drive the plugin as a worker | read `tests/test_gate_timing.py:519-547`, `352-369` | `workerinput={"workerid": "gw0"}`; worker key set and the workers-dir listing |
| nested-run environments | read `tests/test_gate_timing.py:138-147`, `tests/test_bf1006_gate_worker_exit_log.py:397-399` | sets its own `PROBOS_GATE_COLLECTION_DIR`; pops it |
| PowerShell reader reads by name | read `scripts/wave-orchestrator.ps1:209-273` | `$manifest.wrapper_exit_code` ... `$manifest.temp_volume` |
| standing-order pins | read `tests/test_standing_orders_layout.py:147`, `356-393`, `652-664` | `_POINTER` matches `.md`/`.py` in the constitution and orchestrator profile only |
| orchestrator anchor | read `.github/agents/orchestrator.agent.md:154-163` | Gate workers bullet ends `... (**Run broad gates through the canonical wrapper**).` |
| principles anchor | read `docs/development/engineering-principles.md:36-56` | `### Testing Standards`; `**No test pollution**` at `52` |
| tracker anchors | read `PROGRESS.md:1-3`, `DECISIONS.md:11-13` | BF-1009 entries at the top |
| repairs and their issues | `git log --no-walk --format="%h %ad %s" --date=short a316b4c0 359f0980 416e0377 e7a47daa 585d00d6 acd8a823 c19367d9 f1261f0b 9650cafb 8ea6a608 ef93591e` | all present; `Refs` #1523, #1815, #1815/#1523, #1876, #1876, #1820, #1876, #1754, #1754 |
| 8ea6a608 guards the ad1197 test | `git show 8ea6a608 -- tests/test_ad1197_signed_envelopes.py` | `@pytest.mark.usefixtures("gc_quiet_at_recursion_limit")` above `test_an_inbound_signed_body_too_deep_for_rfc8785_is_rejected` |
| ef93591e changes l4 | `git show ef93591e -- tests/test_bf887_... \| grep "def test_l4"` | `-/+async def test_l4_a_resumed_pass_the_watchdog_stops_holds_nothing` |
| #1905 F5 mechanism | `gh issue view 1905 --json body` | `## F5. Two episodic-recall tests depend on the length of the pytest temp path` (0.222 against 0.182) |
| #1967 Done-when | `gh issue view 1967 --json body` | three criteria; item 6 "No blanket rerun-until-green" |
| AD ceiling | `scripts/ad_ceiling.py` | `CEILING: AD-1391 ... NEXT: AD-1392` |
| line endings | `git ls-files --eol <13 files>` | `i/lf w/crlf` for each |
| *Review round 1 (2026-11-30, at `528a7064` for the base files; `.venv` for pytest and xdist)* | | |
| the controller receives every passing report too | `grep -n "def worker_testreport\|pytest_runtest_logreport(report" .venv/Lib/site-packages/xdist/dsession.py` | `326: def worker_testreport`, `329: self.config.hook.pytest_runtest_logreport(report=rep)`; `432`, `452` (crash item) |
| xfail and xpass carry `wasxfail`; pytest's own test | read `.venv/Lib/site-packages/_pytest/skipping.py:280-321` | `286`, `302` xfailed: `wasxfail`, outcome `skipped`; `310-311` non-strict xpass: outcome `passed`, `wasxfail`; `307-308` strict xpass: `failed`; `316: if hasattr(report, "wasxfail"):` |
| `wasxfail` survives xdist serialization | `grep -n "wasxfail\|def _report_to_json\|__dict__.copy\|__dict__.update" .venv/Lib/site-packages/_pytest/reports.py` | `596: d = report.__dict__.copy()` in `_report_to_json` (`541`); `378: self.__dict__.update(extra)` in `TestReport.__init__` |
| `executed_nodeids` includes skipped nodes (why the worker files cannot be the pass evidence) | read `scripts/_gate_pytest_plugin.py` (base) `pytest_runtest_logreport` | `terminal = report.when == "call" or (report.when in {"setup", "teardown"} and (report.failed or report.skipped))` |
| the collection artifact already lists every executed node | read `scripts/run_test_gate.py:1432-1440` | `"executed_nodeids": sorted(executed)` in `<stem>.collection.json` |
| `Callable` is imported by the plugin | read `scripts/_gate_pytest_plugin.py:12` (base) | `from typing import Any, Callable` |
| the wrapper's pre-existing JSON readers | `grep -n "def _count_lost_workers\|json.loads" scripts/run_test_gate.py` | `1271`, `1289`, `1332` (unchanged by this batch) |
| a backticked `<stem>.passed.jsonl` is not a pointer path | read `tests/test_standing_orders_layout.py:147` | `_POINTER` requires a `.github`, `.claude`, `docs` or `scripts` prefix and `.md` or `.py` |
| F1, F2 and F3 reproductions | `logs/architect/inputs/s2b-review-round1.md` findings 1-3 | the reviewer's real-wrapper skip pair; exit 5 with no receipt on a too-deep failures line; `UnicodeEncodeError` at `_report` on cp1252 (the orchestrator reproduced F3 and F5) |

## 15. Absence Verified (2026-11-30)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | No script or test in the repo checks the gate manifest's exact key set | Grep `set\((manifest\|result\|payload)\)\s*==\|(manifest\|payload)\.keys\(\)\|sorted\(manifest\)` over `{scripts,tests,.github,tools}/**/*.{py,ps1}`; Grep `fields\(gate\.GateResult\)` | Set equalities on other objects only. `test_gate_timing.py:365` is a worker payload and `test_ad1270f_gen_file_durations.py:166` a durations table; the rest are API results. `dataclasses.fields(gate.GateResult)` appears at `tests/test_run_test_gate.py:3525` only, and S2b updates it. The orchestrator's outside validator reads by name (first-hand). | yes |
| A2 | Nothing reads the collection-workers directory except by `gw*.json` | Grep `glob\(\|iterdir\(` in the gate scripts; Grep `collection-workers` over `{scripts,tests,.github,tools}` | `run_test_gate.py:1321`, `_gate_timing.py:343` (`gw*.json`); `select_tests.py:1549-1559` delegates to `_gate_timing`. `test_gate_timing.py:357` lists its own workers dir, and the failures file is a sibling of it, never inside. | yes |
| A3 | No consumer globs `*.jsonl` in `logs/gates`, and the manifest globs do not match `.failures.jsonl` | Grep `glob\("\*\.jsonl"\)` over `{tests,scripts}`; read `tests/test_run_test_gate.py:104-112`, `3090-3094` | none; those globs are `*.json`, which does not match a name ending `.jsonl` | yes |
| A4 | pytest's faulthandler plugin never cancels the dump timer at unconfigure | Grep `cancel_dump_traceback_later\|def pytest_unconfigure\|faulthandler.disable` in `_pytest/faulthandler.py` | `51: faulthandler.disable()` in unconfigure; cancels at `100` (timeout > 0 only), `110`, `119` | yes |
| A5 | No test pins `pyproject.toml`'s marker list | Grep `heavy_fixture: tests\|getini\("markers"\)` over `tests` | none | yes |
| A6 | `tests/test_bf893_process_tree.py` has no `pytestmark` | Grep `^pytestmark` | none | yes |
| A7 | Nothing outside its own file names the six changed tests | Grep the six names over `{tests,scripts,docs,.github}/**/*.{py,md,json,yml}` | only their definitions | yes |
| A8 | No nested run can write into the outer gate's failures file | Grep `_gate_pytest_plugin` over `tests` → 6 files; read each harness's environment | `test_gate_timing` sets its own collection dir (`:146`); `test_bf1006` pops it (`:399`); `test_run_test_gate` goes through the wrapper, whose `_subprocess_env` strips the control env (`:466-474`); `test_ci_shards` loads the module for `_digest` only (`:413`); `test_ad1270f_impact_selector` names the path (`:1611`); `test_ad1270f_duration_scheduler` has it in a docstring (`:1244`); `test_ci_shard_pytest_plugin` strips it and loads the CI-shard plugin, not this one (`:121`) | yes |
| A9 | No in-flight work touches these files | the orchestrator's first-hand check (task, section 2.2) | none | yes (first-hand, not re-run) |
| A10 | No test requires every test file to be in the durations fixture | Grep `def test_.*(every\|all).*(file\|durations)` over `tests/test_ad1270f*.py` | `test_ad1270f_duration_scheduler.py:1466` (a real-run check, not a census) | yes |
| A11 | No test lists `logs/gates` exactly | Grep `gates"\)?\.iterdir\|gates_dir\.iterdir\|gates\.glob\("\*"\)` over `tests` | none | yes |
| A12 | No wrapper code writes a `selection` manifest key (F7 has no producer) | Grep `["']selection["']\|selection=` over `scripts`; Grep `selection` (count) in `scripts/run_test_gate.py` (2026-11-30, review round 1) | none; 0 occurrences | yes |
| A13 | Nothing names or globs `.passed.jsonl` before this batch, and no `logs/gates` consumer globs `*.jsonl` | Grep `passed\.jsonl\|\.passed\.json` over `{scripts,tests,.github,tools,docs}/**`; Grep `glob\(["'][^"']*jsonl` over `{scripts,tests,tools}/**/*.{py,ps1}` (2026-11-30) | none; the only `jsonl` globs are `rglob("payload.jsonl")` in the AD-1240 workspace-result tests (`tests/test_ad1240_*.py`, `tests/test_ad1337_render_seam.py:473`), which read their own stores | yes |
| A14 | No test helper in `tests/test_run_test_gate.py` is already named `_manifest_path` or `_passed_nodeids` | Grep `^def (_manifest_path\|_passed_nodeids\|_head_tree)\b` (2026-11-30) | none (`_only_manifest` at `104` is the nearest) | yes |

## 16. Prior Art and Blind Spots

**Internal.** #1967's own fix list (items 1-6) is followed item by item in section 3; item 3's serial group goes to AD-1391 (*Decision: S3*). The other internal sources:
- **BF-985:** the CI-shard watchdog whose repeat this batch works around in a test.
- **BF-1006:** the worker-exit log, and the 12-worker measurement.
- **#1905 F5:** the recall mechanism.
- **The consult `q1030-1`:** its design stands.

`docs/research/` has no study on test flakiness: Grep `flak` over `docs/research` found only `reference-projects.md`'s rules text.

**External** (two searches, 2026-11-30):

| Idea | Decision | Reason |
|---|---|---|
| "A test that passed and failed on the same commit is flaky", from [Buildkite Test Analytics](https://buildkite.com/changelog/189-test-analytics-now-automatically-detects-flaky-tests), [Harness](https://developer.harness.io/docs/continuous-integration/use-ci/run-tests/test-management/ci-flaky-tests) and [Tuist](https://docs.tuist.dev/en/guides/features/test-insights/flaky-tests) | **Adopt, keyed on the tree** | An amend or rebase keeps the tree and changes the commit, and a staged preflight changes the tree and keeps the commit. |
| Automatic quarantine (Harness, Tuist) | **Reject** | Deselecting a listed test would break the gate's exactly-once collection rule and hide recurrences. The record lists; it never skips. |
| Meta's probabilistic flakiness score ([engineering.fb.com, 2020](https://engineering.fb.com/2020/12/10/developer-tools/probabilistic-flakiness/)) | **Considered, deferred** | It needs many runs per test. At about five full gates a day, a binary same-tree pair is enough evidence. Revisit if the record passes about 50 entries. |
| DeFlaker (coverage-based, [Bell et al. 2018](https://cs.cornell.edu/~legunsen/pubs/BellETAL18DeFlaker.pdf)) | **Considered, deferred** | It needs per-run coverage, which the gate does not collect. |
| `pytest-rerunfailures` | **Reject** | See section 2. |

**`docs/research/reference-projects.md` check** (date used 2026-11-30): no row concerns test-flake or CI tooling, so no row was examined or updated. The overdue rows in other categories were considered and deferred: none bears on this problem.

**Blind spots:**
1. **The CI shard plugin's repeating dump runs through finalization in production too** (`scripts/_ci_shard_pytest_plugin.py:291-302`). A CI shard controller could end with an access violation at exit after writing green evidence. CI has not shown it; that was not verified against the Actions logs. Considered, deferred: a note on #1905 F6 (the nested test's own access violation, which this batch repairs). A candidate fix is cancelling the timer in an `atexit` hook registered after `threading._shutdown` has joined the threads, which needs its own design.
2. **BF-1006's worker-exit log can receive a nested run's records.** `test_gate_timing._isolated_env` (`tests/test_gate_timing.py:138-147`) keeps `PROBOS_GATE_WORKER_EXIT_LOG`, so a nested run's gw0/gw1 `down` records land in the outer gate's log, where they could stand in for an outer worker's missing `down`. The failures file avoids this by construction (A8). Already filed: #1876 G1 (open).
3. **A fixed entry that recurs.** `--check` prints `LISTED (fixed)`, and the weekly review reclassifies it. The script never edits a status, so a recurrence is never silently absorbed.
4. **A green run passes a node only through its passed file** (amended after review round 1, F1). v8 said a green run's exit 0 proved every node passed; the reviewer's real wrapper run showed it does not (the failed node was skipped in the green run and recorded as passed). A green run whose `<stem>.passed.jsonl` is missing, unreadable or withheld after an outcome fault passes no node: a missed pair, never a false one. Its `failed_nodeids` play no part in the pass. If the passed files are swept before the weekly `--write`, those pairs are missed too; the record is the detector, so a recurrence on a later tree is still caught.
5. **Messages for new pairs are best-effort.** If `<stem>.failures.jsonl` is swept before the weekly `--write`, or the controller recorded no text, the pair's `message` is empty: the crash text was unavailable. The manifest name, label, `started_at`, head and tree are still recorded.
6. **Over-marking in BF-893.** The slot tests with doubles are marked with the file. That costs seconds in AD-1391's serial pass and keeps the file one unit.
7. **ad1246 M1** failed twice on 2026-11-07 (tree `8cb0526fe8`, no passing run), before `a316b4c0` and `359f0980`. It is not listed (no same-tree pass) and not marked; the record will catch a recurrence.
8. **The ci_shard mechanism is inferred,** not reproduced: an access violation at shutdown with a 1 s repeating no-GIL dump. The fix removes both candidate races (a dump against the thread's exit, and a dump against finalization) by construction, so it does not depend on which one it was.
9. **A falsey `selection` is admitted** (review round 1, F7; P2, injected-only, not a regression). `load_run` tests `payload.get("selection")` for truth, so a manifest whose `selection` is `{}`, `[]`, `null`, `false` or `""` is read as a full gate, and a green one can pass a node. Reach: a hand-made or future manifest only; no producer writes the key (Absence A12). Not repaired here: AD-1391 (#1968) designs the field, and the orchestrator files this on #1968's checklist with its reach, so the presence rule is settled with the producer.
10. **A failure whose text cannot be rendered is dropped** (review round 1, F8; P2, injected-only, not a regression). `_note_failure` builds its record in one `try`, so a report whose `failed` and `nodeid` read but whose crash text raises is not recorded, and the controller's file can say "none failed" for a run that had that failure. The primary gate stays red (the exit code and the JUnit are unchanged); only the measurement under-reports, which loses a pair and never invents one (the passed file lists no failed node either way). Reach: a report object whose `longrepr` rendering raises. Goes to the wave's one follow-up issue (section 9); the candidate repair keeps the node id and phase when the text fails, or marks the capture incomplete and withholds the file, as the passed file does.

## 17. License posture

No new dependency: the script and tests use the standard library and pytest, which the repo already has. The projects cited are design references only; no code is copied from them.
