# AD-1391 S5 (#1968): the standing orders for the selected gate, the nightly merge freeze and selection's first week, with an activation line

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 (**Amendment 1**: O1 to O4 answered by the orchestrator; precondition 3 and the selected receipt's check no longer name a flag of an outside script; precondition 4 cites AD-1391 S6; re-anchored at `54505c33` and after S3b's Amendment 1. Section 18 records it.)
**Revised by:** the orchestrator, applying the Architect's decision (**Amendment 2**, 2026-12-03): Diff Reviewer round 1's R1, R2, R4 and R5 repaired in P-1, P-4, D4, D8, activation clause 3, P-16 and section 10; R3 recorded (blind spot 7) and routed to its own BF; `RULES` gains `week-one-start` (row S5-M7.17). The decision is `claude-architect`'s (headless, read-only consult); section 18 records it.
**Revised by:** the orchestrator (**Amendment 3**, 2026-12-03): Diff Reviewer round 2's S5-R2-F1 and S5-R2-F2, two sentences of the week report's steps 2 and 4 (P-1) that stated more than the code gives: the ledger's `started_at` carries the nightly's local offset, and a `null` timing records no duration (it is not always a step the run never reached). No design choice: the reviewer's smallest repairs, applied to P-1's text and to section 18. Section 18 records it.

**File in the repository:** `prompts/ad-1391-s5-standing-orders-and-activation.md`. The second slice of batch **B4b** of AD-1391 part 1 (S3b, then S5, under one gate: the Architect's ruling of 2026-12-03, consult session `eef90c25`). It cites S3b's names from section 17 of `prompts/ad-1391-s3b-selected-gate.md` and does not restate S3b's design.
**Status:** ready to build after S3b. **Owning issue:** #1968. Commit and PR text say `Refs #1968`, no `Closes` or `Fixes`. **Number:** none allocated (a slice of AD-1391; `scripts/ad_ceiling.py` was not run).
**Approval in force:** the AD-1270f promotion (the Captain, 2026-12-02, #1968 comment 7354070651): "The 2026-11-29 direction ratifies promoting impact selection to the per-change Windows gate ... Nightly runs and PR CI replace the 20-row enrollment. The historical BF mutation corpus is kept as an S2 acceptance test. The compensating controls are part of the approval: the week-one stop rules and the nightly merge freeze. The selected gate takes effect (S5) only after #1967's 20-run watch ends, because selected runs do not count toward it." The approval covers this promotion only: every edit to the Captain's standing-order text below is an addition the promotion needs, and each block's heading says which.
**Base:** `origin/main` `f87a132bbfe59497c4650d73a7c2e75e8dde15f8` (the merge of B4a, PR #2035), **after S3b's blocks P-1 to P-33**. Every SEARCH below occurs exactly once at `f87a132b` and exactly once after all of S3b's blocks are applied; each block says why (section 5). **Amendment 1 base:** `54505c33355d9db1f8d1e3b436f3c5b17b94e777` (PR #2036 changed `PROGRESS.md`, `DECISIONS.md`, the ledger pair and `ui/` only), after S3b's blocks including its Amendment 1 block P-31b. Every SEARCH occurs once at `54505c33` and once after S3b; P-31b edits only `tests/test_ad1270f_impact_selector.py`, which S5 does not edit, so no S5 block anchors on text S3b's Amendment 1 touches. Only P-15's and P-16's line hints moved (`PROGRESS.md:66`, `DECISIONS.md:159`).
**Files:** `.github/agents/orchestrator.agent.md`, `CLAUDE.md`, `docs/development/engineering-principles.md`, `docs/development/nightly-gate.md`, `pyproject.toml` (one marker description), `scripts/run_test_gate.py` (one comment, one help string), `scripts/nightly_gate.py` (one docstring), `scripts/select_tests.py` (the module docstring), `tests/test_bf1030_process_timing_marker.py` (its docstring), `tests/test_ad1391_s5_standing_orders.py` (new), `PROGRESS.md`, `DECISIONS.md`, and the AD ledger pair (`docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`, regenerated).
**Estimated tests:** `tests/test_ad1391_s5_standing_orders.py` **8 functions, 19 collected**. No existing test changes.
**Shape:** one slice, **one commit**, gated with S3b in one broad gate (section 8). S5 builds on S3b's three commits: two Builder milestones of at most about 150 tool calls each (section 3). No gate behaviour changes: S5 changes no code path, only standing orders, documents, comments, docstrings and help text, and it merges with selection **not in effect**.
**Line endings:** LF in the new file; ASCII only. Every existing file this contract edits is checked out with CRLF in this worktree (`\r$` counts: `orchestrator.agent.md` 186, `CLAUDE.md` 53, `engineering-principles.md` 106, `nightly-gate.md` 204, `pyproject.toml` 202, `run_test_gate.py` 2,854, `nightly_gate.py` 1,490, `test_bf1030_process_timing_marker.py` 163, `PROGRESS.md` 2,022 and `DECISIONS.md` 14,099 at `f87a132b`, 2,030 and 14,111 at `54505c33`): every SEARCH matches after normalising line endings, and an edited file keeps the line endings it had.

---

## 1. Problem

AD-1391 part 1 has built the selected gate (S3b, `run_test_gate.py --select`), the nightly with its record and merge check (S4a to S4c), the serial pass (S3a) and the automated bisect (P2a). #1968's Done-when line 4 ("The standing orders and `docs/development/engineering-principles.md` are updated") is open, and nothing tells an orchestrator when to use any of it:

- **No standing order names the selected gate or the merge freeze.** Absence verified (section 15): no governed instruction file mentions `--select`, a selected receipt, `--check-merge` or a freeze. **Gate, Batch and Push** (`.github/agents/orchestrator.agent.md:155-164`) prescribes only the full wrapper run (`:160`), and the nightly page says its red procedure is guidance "until it merges" (`docs/development/nightly-gate.md:100`: "AD-1391 S5 makes this a standing order; until it merges, it is this page's guidance, and the merge rules in the standing orders are unchanged").
- **The approval sets conditions with no place to record them.** The selected gate may start only after #1967's watch ends; S3b makes its live selected run (A2) and the outside validators' refusal (Q2) preconditions of activation (S3b section 8, section 17 row "S5's activation needs"). Two more of the approval's own terms are unmet today: the historical BF mutation corpus it "keeps as an S2 acceptance test" does not exist (section 15; AD-1391 S6, drafted separately, builds it), and the nightly that "replaces the 20-row enrollment" is not registered (the orchestrator's report, 2026-12-03).
- **The week-one stop rules exist only in a comment.** Decision 2 of #1968 comment 7269153503: "Accept 50% or less after week one. Selection stops (the per-change gate goes back to full; nightly and serial pass stay) if in week one the fall-back rate is above 70%, the selected-gate median is above 10 min, or two or more escapes occur (a red night whose failing nodes were not in the culprit's selection)." P2b (the automated week report) was ruled out, so the report must be writable by hand from the standing order alone.
- **Four texts still say the nightly "is to pass" `--serial-process-timing`**, which it has done since S4b2 (`scripts/nightly_gate.py:346`): `docs/development/engineering-principles.md:53`, `pyproject.toml:201`, `scripts/run_test_gate.py:116` and `:2409`, `tests/test_bf1030_process_timing_marker.py:5`. (`PROGRESS.md:49`, the S3a1 entry, is history and stays.)
- **B4a's recorded items** (#1968 comment 7375526063; PR #2035's body, "Recorded, not repaired"; the round-three brake of P2a, #1968 comment 7372076030): `docs/development/nightly-gate.md:118` ("No answer is asked once more, then the commit is skipped; a *bad* answer from a run that another pytest overlapped is asked once more too", and "only while no other pytest process runs"), `:120` ("one run is stopped after 20 minutes" is `min(1200 s, time left)`, `nightly_gate.py:1077`) and the `_Prober` docstring (`scripts/nightly_gate.py:1015-1018`) word the bisect more strongly than the code.
- **The selector's module docstring** (`scripts/select_tests.py:9-29`) still says it "never shortens, replaces, gates, or reorders the canonical full run" and "**None of those are met.**", both false once S3b's gate reads it and the Captain has ratified the promotion.

## 2. Solution and decisions

S5 writes four entries into **Gate, Batch and Push**, right after **Run broad gates through the canonical wrapper**, points `CLAUDE.md`, Testing Standards and the nightly page at them, corrects the stale texts, and adds one test file that holds the activation line to its forms and the promotion's rules to the profile.

| Entry | What it says |
|---|---|
| **Selected gate status (AD-1391 S5)** | one line: `not in effect.` (S5 merges it so) |
| **Selected gate** | the approval, quoted; the status line decides; the five activation preconditions and the line's activated form; the `--select` command; fall-back = full evidence; a selected receipt authorizes only its own item's or batch's push and is never full-suite evidence; selected runs never count toward #1967 or the flake record; which gates stay full; PR CI and the nightly are never waived; the PR body names the gate's kind |
| **Nightly merge freeze** | `scripts/nightly_status.py --check-merge` before every merge in either lane; exits 0, 3 and 2 (and any other); revert by default; a BF filed; who runs the red procedure; a freeze is not a stop |
| **Selection's week one** | when week one starts and ends; the manifest copies; the three stop rules and what a stop does; the 50% target; the week report, step by step |

**Decisions.**

- **D1. One line activates selection, and it carries its evidence.** Selection is in effect only while the line reads `in effect from <YYYY-MM-DD> (#1967 closed <YYYY-MM-DD>; A2: #1968 comment <id>; validators: #1968 comment <id>; corpus: #1968 comment <id>; nightly: #1968 comment <id>).`; S5 merges it as `not in effect.`; a stop writes `stopped on <YYYY-MM-DD> (#1968 comment <id>).`. `tests/test_ad1391_s5_standing_orders.py` accepts only those three forms, refuses a start dated before #1967's close, and refuses the line outside **Gate, Batch and Push**. Activation is then a one-line pull request whose own test checks it, so S5 merges today and activates nothing. Rejected: a date in a file the wrapper reads (the wrapper would decide for the orchestrator, a behaviour change S5 does not make); the line in `docs/development/nightly-gate.md` (the Captain's nightly page, not the gate's rules); a line with the date only (nothing would show the preconditions were met).
- **D2. Five preconditions, a superset of the approval's.** (1) #1967 closed: the approval. (2) A2, S3b's live selected run (S3b section 8): S3b's activation clause. (3) Each receipt validator the orchestrator keeps outside the repository refuses a selected receipt: S3b's Q2 and design decision 3 of comment 7269153503. Those validators are session scripts outside the repository with no selected mode; today they refuse a selected receipt only by a `KeyError` on `schema_version` (the orchestrator, 2026-12-03). The orchestrator makes each refuse it by name, checks them on S3b's planted selected receipt (T2) in the B4b pull request and on A2's receipt in the #1968 comment the line cites as `validators:`. No repository text names a flag of those scripts, so a change to them never makes a standing order false. (4) The historical BF mutation corpus scores zero misses: condition 2 of the promotion condition in `scripts/select_tests.py`'s module docstring (`:16-27`: "predeclared, hashed, and scores zero misses"; `docs/development/platform-maturity-program.md:441`, `:453-454`, `:474-478`, `:810` define it), which the approval "keeps" as an acceptance test and replaces nothing of. No such test exists (section 15); **AD-1391 S6** (`prompts/ad-1391-s6-bf-mutation-corpus.md`, drafted by a separate call) builds it, a slice of AD-1391 inside the approval, so no new AD. (5) The nightly task is registered and has recorded a scheduled night: the approval makes the nightly a replacement for the 20-row enrollment, and escapes are measured only by red nights. Each added precondition only delays selection; none weakens a control.
- **D3. One owner per rule.** The rules live only in the profile; `CLAUDE.md` step 5 and step 6, Testing Standards and the nightly page point to them by name. `tests/test_standing_orders_layout.py:384-396` refuses a sentence of 60 characters or more in two governed files (`:240-246`, the same file included), and `:372-381` gives **Gate, Batch and Push** to the profile alone.
- **D4. The freeze follows `--check-merge`.** Exit 3 (`nightly_status.py:769-771`) lets only the culprit's revert or a repair gated full merge. Any later night that is not red ends the block (S4b2, `DECISIONS.md:130`: "any later record, green, skipped or error, ends it"), so after the revert the page's `--now` nights run until one is green (`nightly-gate.md:106`). Exit 2 (`:752-760`, an unreadable record) falls back to the ledger's newest line, which the run stage writes first (`nightly_gate.py:797-798`): a red line freezes, any other verdict merges with a report, and both unreadable merges nothing and goes to the Captain. So an unreadable `status.json` never hides a red night, and an infrastructure fault never freezes main (S4a, `DECISIONS.md:126`).
- **D5. The culprit is reverted by default and a BF is filed** (#1968's body: "open a BF for it ... nothing new merges to `main` until the night is green, or the culprit is reverted"). A repair in its place needs the Architect's decision. The main lane runs the red procedure; the other lane checks and waits, so two lanes never revert the same merge.
- **D6. Week one is measured from copied manifests.** A gate's manifest lives in `logs/gates` of the checkout that ran it (`run_test_gate.py:2427-2431`, the console's closing `manifest=` line, `:2849`), and a lane's worktree is removed after its merge (the orchestrator, 2026-12-03; it also banks every gate's manifest and passed and failed lists in its own session folder, outside the repository). So while selection is in effect, each broad gate's manifest is copied to `d:/ProbOS/logs/select-gates/<lane>/` before its worktree goes; the copy is never committed (`/logs/*`, `.gitignore:121`). Outside `logs/gates`, so `gate_flake_record.manifest_paths` (`:304-308`, a non-recursive glob of `--gates-dir`) never reads a copy twice.
- **D7. An escape is judged on whole files.** A selected run runs whole target files (S3b section 2, step 5), so a failing node escaped the selection exactly when its file is not in the culprit's gate's `selection.targets`. A culprit gated by a fall-back is not an escape: the full suite ran. Each escape is filed as a BF that adds its pattern to the fall-back rules (#1968's body, Risks: "each miss adds its pattern to the fall-back list").
- **D8. Week one starts at the first broad gate run with `--select` after activation and holds at least five.** The consult's activation clause (3): "the week-one stop rules apply from the first selected gate". A selected gate exists only once the status line reads in effect (the approval: "the selected gate takes effect (S5) only after #1967's 20-run watch ends"), so S3b's acceptance runs, A1 (the B4b gate, a forced fall-back) and A2 (the live selected run, before activation, in a scratch worktree it then removes), start no week and are not copied (Amendment 2, review R1). Seven days, extended day by day until it holds five `--select` runs, so the rate and the median rest on at least five runs; the escape rule acts at once, at the second escape. The 70% and 10-minute rules are judged at week one's end.
- **D9. The texts that "is to pass" become "passes"**, tied to the code by test T5: `nightly_gate.wrapper_command` must hold the literal `--serial-process-timing`, and each of the four texts must say the nightly passes it. Testing Standards also says that a per-change gate never passes the flag (`--select` refuses it, S3b D7).
- **D10. The bisect's wording is repaired from the code, sentence by sentence** (section 5, P-11 to P-13): a run *starts* only while the gate lock is held and no other pytest runs (`nightly_gate.py:1063-1077`); a *bad* answer is asked again only when another pytest is running as its run *ends* (`:1094`, `:1039-1046`); only the binary search skips an unanswered commit, and the red, green and confirmation steps end `inconclusive` (`nightly_bisect.py:256-294`); a run stops after `min(1200 s, time left)` (`:1077`) and none starts with less than 60 s left (`:1059-1060`, `:1072-1076`). Test T6 ties the page's numbers to `BISECT_BUDGET`, `NIGHT_LIMIT`, `BISECT_RUN_TIMEOUT` and `BISECT_MIN_RUN_SECONDS` (`:126-129`).
- **D11. The selector's docstring records the approval** and keeps the three phrases its test pins (`tests/test_ad1270f_impact_selector.py:3750-3756`: "no release authority", "20 eligible rows", "NOT" and "complete"), so no existing test changes.

**Rejected heavier designs.**
- *A wrapper that refuses `--select` until the status line is active.* It would make a document a runtime input of the gate and change gate behaviour; the line is a rule for the orchestrator, and S3b's batch gate (A1) deliberately runs `--select` against a missing map.
- *An in-repository week-report script* (P2b): ruled out in the consult; the procedure is manual and complete.
- *A new standing-order section for AD-1391*: `test_standing_orders_layout.py` maps each section to one owner; four entries inside **Gate, Batch and Push** need no new mapping and sit where the gate rules already are.
- *Automating the freeze in a merge hook*: no lane merges through a hook today; the check is one command in the standing order.

## 3. Operation order, milestones and commits

S5 starts after S3b's M3 commit (`#1968 S3b: trackers and the ledger pair`), on the same branch.

1. **M1, the texts and the test file** (about 90 tool calls). Apply P-1 to P-14 in order, each SEARCH exactly once at its turn. Write T-1 (`tests/test_ad1391_s5_standing_orders.py`, one Write). Run focused group A (section 6). Record the sha256 of each file the campaign mutates (section 7). No commit yet.
2. **M2, the campaign, the trackers and the ledger** (about 110 tool calls). Run the mutation campaign of record (section 7). Apply P-15 and P-16; regenerate the ledger pair (`d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, exit 0); run group B. Commit once: `#1968 S5: standing orders for the selected gate and the nightly merge freeze; activation line (Refs #1968)`, with explicit paths: the fourteen files of the header plus this prompt. Expected to move in the ledger pair: the `PROGRESS.md:<line>` references after line 66 (58 at `f87a132b`) and the snapshot's `captured_at`, `head` and `subject_count`; anything else is a hard stop.
3. **Review** (the orchestrator): the Diff Reviewer on S5's commit (section 10), after or together with S3b's rounds. A repair reruns the rows section 7 names.
4. **The B4b gate** (section 8), once, for S3b and S5 together.

Stage by explicit path only, never `git add -A`. Before the commit, `git diff --cached --stat`; stop on any unexpected file or any file with more than 200 deletions.

## 4. Builder: may and may not

May: apply the blocks below; write the new test file; run the focused groups and the campaign; regenerate the ledger pair; run `uv lock --check` if `uv` is on the PATH (report its output; if it is not on the PATH, say so: PR CI's `UV_LOCKED` jobs check the lock).

May not:
- change any code path: in `scripts/` only the comment, help string and two docstrings named below change;
- pass `--select` anywhere, or change the status line from `not in effect.`;
- change any other sentence of `.github/agents/orchestrator.agent.md`, `CLAUDE.md` or `docs/development/engineering-principles.md` than the blocks name (they are the Captain's text);
- add a PowerShell block to `docs/development/nightly-gate.md` (`tests/test_ad1391_nightly_launcher.py:417` pins twelve);
- edit S3b's files or `tests/test_ad1270f_impact_selector.py`;
- run the broad gate, `nightly_gate.py` or `nightly_status.py` against the host's record;
- change a planted case, an expected string or a row to make a test pass; commit a mutant or a `.mutbak`.

**Hard stops** (report to the Architect with the actual output):
1. A SEARCH that does not match exactly once at its turn.
2. `tests/test_standing_orders_layout.py` failing after P-1 to P-5 (a duplicated sentence or a moved needle): report the test's message; the wording is the Architect's to change.
3. `tests/test_ad1270f_impact_selector.py::test_the_gate_wrapper_reaches_the_selector_only_through_its_select_plan` failing (S3b's P-31b, which replaced `test_the_selector_is_absent_from_the_gate_wrapper` in S3b's Amendment 1), or the old name still collected: both are S3b's. Report it; do not repair it in S5. S5's P-7 and P-8 add no `select_tests` text to `run_test_gate.py`, so the test holds after them.
4. Any other existing test in the focused groups failing.
5. A surviving mutant.

## 5. Implementation

Each block names its anchor and why it occurs once at `f87a132b` and once after S3b. "S3b leaves it alone" means no S3b SEARCH contains the text; S3b section 11 lists the standing orders, the nightly scripts and page and `engineering-principles.md` as S5's.

### Section 1: the standing orders (the Captain's text; additions the promotion needs)

**P-1** (`.github/agents/orchestrator.agent.md`, **Gate, Batch and Push**, after **Run broad gates through the canonical wrapper**, `:160`. Addition: the four entries the promotion needs. Anchor: the bullet's last sentence; S3b leaves the profile alone.)

SEARCH:
```
before the summary line appears: that is normal, not a hang.
```
REPLACE:
```
before the summary line appears: that is normal, not a hang.

- **Selected gate status (AD-1391 S5):** not in effect.

- **Selected gate (AD-1391 S3b and S5, #1968).** The Captain approved the AD-1270f promotion on 2026-12-02 (#1968 comment 7354070651): impact selection becomes the per-change Windows gate, "nightly runs and PR CI replace the 20-row enrollment", the week-one stop rules and the nightly merge freeze are its compensating controls, and "the selected gate takes effect (S5) only after #1967's 20-run watch ends". The status line above decides. While it reads anything but `in effect from ...`, every broad gate is the full gate above, without `--select` (S3b's acceptance runs, A1 and A2 in its section 8, are the only exceptions). The orchestrator changes it with a one-line pull request, gated full, once five things are recorded on #1968: #1967 is closed; the live selected run passed (A2, section 8 of `prompts/ad-1391-s3b-selected-gate.md`); each receipt validator the orchestrator keeps outside the repository refuses a selected receipt; the historical BF mutation corpus (condition 2 of the promotion condition in `scripts/select_tests.py`, built by AD-1391 S6), which the approval keeps as an acceptance test, scores zero misses; and the nightly task is registered and has recorded a scheduled night. The line then reads `in effect from <YYYY-MM-DD> (#1967 closed <YYYY-MM-DD>; A2: #1968 comment <id>; validators: #1968 comment <id>; corpus: #1968 comment <id>; nightly: #1968 comment <id>).`, and `tests/test_ad1391_s5_standing_orders.py` refuses any other form. While selection is in effect, the broad gate of an item or a batch is `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --select --label <issue-or-wave> --receipt logs/gates/<issue-or-wave>.receipt.json`, at the count **Gate workers** sets; leave `--base-ref` (default `origin/main`) and `--map-store` (default: the host's vouched maps) unset. The other rules of this section apply to it unchanged: merge the base into the work before it (the selection is measured from `git merge-base HEAD origin/main`, and the wrapper does not fetch), and a change after it invalidates it. An exit 0 that writes `<issue-or-wave>.receipt.json` is a fall-back: the full suite ran, the manifest's `selection_fallback.reasons` say why, and the receipt is full evidence like any other. An exit 0 that writes `<issue-or-wave>.selected.receipt.json` instead is a selected run: that receipt authorizes the push of the one item or batch it was gated for and nothing else, it is never full-suite evidence, and the orchestrator checks it from the file (its `receipt_kind` is `selected`, its `label` is the gate's and its `selection.targets` is not empty), never with a full-receipt validator, each of which refuses it. Selected runs never count toward #1967's watch or the flake record (`scripts/gate_flake_record.py` skips a manifest that holds `selection`); fall-backs count like any full gate. Three kinds of gate stay full, without `--select`: a revert or repair merged during a nightly merge freeze, a run whose purpose is a full-suite count (a watch or a soak), and a wave that `scripts/wave-orchestrator.ps1` drives (it refuses a selected receipt). PR CI's full Linux suite stays required on every pull request and the nightly's gate runs on main are whole-suite runs (a commit unchanged since a green night, with no red night after it, may be re-vouched without a run); a selected gate waives neither. The pull request body names the gate's label and kind: `selected` with its target count, or `full` with its fall-back reasons or without `--select`.

- **Nightly merge freeze (AD-1391 S4a and P2a; in force since S5 merged).** Before every merge into main, in either lane (both lanes read the same record on this host), run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge` and act on its exit code. **0** (`status.json` holds a green, skipped or error night, or there is no `status.json` yet): merge; a `REPORT` or `STALE` line in its output goes to the Captain, and neither blocks. **3** (`status.json` holds a red night): main is frozen. Merge only the revert of the night's culprit, or a repair of its failing tests gated full; everything else waits, and its gate stays valid while its base has not moved. The main lane works the red procedure in `docs/development/nightly-gate.md` (*The red procedure*), starting from the bisect line the status command prints under the red night; the other lane checks and waits. A `culprit` is reverted by default, by pull request through the normal workflow; repairing it in place instead needs the Architect's decision. File a BF for the regression the culprit brought (**AD and BF Numbering**), citing the night's run id, its failing nodes and the bisect's record. Any later night that is not red ends the block (S4b2), so once the revert or repair merges, run `--now` nights as the page says until one is green. A freeze is not a stop (**Stopping**): build and review on branches meanwhile. **2**, or any other code (the record cannot be read): read the newest line of `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-ledger.jsonl`, which the run stage writes before `status.json`. If its `verdict` is `red`, act as on 3; if it holds another verdict, merge and tell the Captain that `status.json` is unreadable; if neither file can be read, merge nothing and report it to the Captain as a required action.

- **Selection's week one (AD-1391 S5; decision 2 of #1968 comment 7269153503).** Week one starts with the first broad gate run with `--select` after the status line reads `in effect from ...`, and lasts seven days, extended day by day until it holds five such runs; S3b's acceptance runs (A1 and A2 in its section 8) belong to no week, and their manifests are not copied. While selection is in effect, keep every broad gate's manifest: before the worktree that ran it is removed, copy the file that the gate's closing `manifest=` line names into `d:/ProbOS/logs/select-gates/<lane>/` (`main`, or the other lane's worktree name). **Stop rules.** Selection stops if two or more escapes occur in week one (it stops at the second), or if at its end the fall-back rate is above 70% or the median selected gate takes longer than 10 minutes. An escape is a red night whose culprit was gated by a selected run and has a failing node, not flake-listed, whose file is not among that run's `selection.targets`; file each escape, in week one or later, as a BF that adds its pattern to the selector's fall-back rules. A stop needs no decision: stop passing `--select` at once in both lanes, land `stopped on <YYYY-MM-DD> (#1968 comment <id>).` as the status line through a pull request gated full, post the figures on #1968 and report the stop to the Captain; the nightly and the serial pass stay. **Target.** After week one, the fall-back rate should be 50% or less; a higher rate goes to the Architect with the week report's table of reasons. **The week report** (manual), posted on #1968 within two days of week one's end:
   1. Read each copied manifest whose `started_at` falls in the week. Its kind is `selected` when it holds `selection`, `fall-back` when it holds `selection_fallback`, and `full` when it holds neither; its minutes are `elapsed_seconds` / 60; it passed when `wrapper_exit_code` is 0.
   2. Write one row per local day (the host's clock; a manifest's `started_at` is UTC and the nightly ledger's carries the nightly's local offset, so read each with its own offset and convert it to local time before taking the day): `Day | Gates (selected / fall-back / full) | Gate time (min) | PRs merged | Night`. PRs merged is `gh pr list --state merged --search "merged:<start>..<end>" --limit 1000 --json number --jq length` (both lanes), with `<start>` and `<end>` the local day's first and last second written in UTC as `YYYY-MM-DDTHH:MM:SSZ` (on this host in winter, UTC-7, 2 December is `merged:2026-12-02T07:00:00Z..2026-12-03T06:59:59Z`); a date alone counts GitHub's UTC day, and without `--limit` the list stops at 30. Night is the `verdict` and `map.status` of each night in `%LOCALAPPDATA%\ProbOS-gate\nightly\nightly-ledger.jsonl` whose `started_at` falls on that day.
   3. Under the rows, give the week's totals beside the baseline in #1968's body (2026-11-28: 14 full gates, 393 min, 11 PRs merged; 2026-11-29: 9, 234 min, 9). The baseline does not say whether its days are local or UTC (step 2's query gives 11 and 8 PRs for those local days, 12 and 9 for the UTC days), so set the week's per-day averages beside it, not single days.
   4. Give the rates: the fall-back rate (fall-back runs over all runs with `--select`, as counts and a percentage); the median minutes of selected runs and of fall-backs; and the medians of `map_seconds`, `collect_seconds` and `select_seconds` (in `selection` or `selection_fallback`; leave out a `null`, which records no duration), with `select_seconds` judged by S3b's D9 (a cache for the selector's index only above 60 s or above 10% of the median selected gate).
   5. List each value of `selection_fallback.reasons` with the number of runs that hold it.
   6. For each red night, give the bisect's outcome (`bisect-ledger.jsonl`, beside the nightly ledger), the culprit's gate label and kind (from its pull request body), and whether it was an escape.
   7. End with each stop rule's figure against its threshold.
```

**P-2** (`CLAUDE.md`, workflow step 5, `:24`. Addition: a pointer to the selected gate. Anchor: step 5's last line; S3b leaves the file alone.)

SEARCH:
```
   Its worker count: **Gate workers** in `.github/agents/orchestrator.agent.md`.
```
REPLACE:
```
   Its worker count: **Gate workers** in `.github/agents/orchestrator.agent.md`.
   Whether it adds `--select`, and what a selected run's receipt may advance: **Selected gate status** and **Selected gate** in the same file (AD-1391); until that line reads in effect, the gate is the full one above.
```

**P-3** (`CLAUDE.md`, workflow step 6, `:25`. Addition: the merge check. Anchor: step 6's line; S3b leaves the file alone.)

SEARCH:
```
6. **Push and verify closure** only after a green gate: one PR for the batch, then every issue or parent checklist it closes.
```
REPLACE:
```
6. **Push and verify closure** only after a green gate: one PR for the batch, then every issue or parent checklist it closes. A merge into main waits on `scripts/nightly_status.py --check-merge` (**Nightly merge freeze** in `.github/agents/orchestrator.agent.md`).
```

**P-4** (`docs/development/engineering-principles.md`, Testing Standards, after **Test gates**, `:39`. Addition: what the selected gate is, for a test's author, with a pointer. Anchor: the **Test gates** bullet's last sentence; S3b leaves the file alone.)

SEARCH:
```
the orchestrator's gates are in `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**).
```
REPLACE:
```
the orchestrator's gates are in `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**).
- **Selected gate (AD-1391, #1968)**: `scripts/run_test_gate.py --select` runs only the test files the nightly's test map relates to a change, plus a smoke set, and runs the whole suite whenever the selector is in doubt: a dependency or gate-tooling change, process or storage code, a dynamic import, a stale or missing map, and the other rules in `scripts/select_tests.py`. Every gate run of the nightly is a whole-suite run on main (it may re-vouch a commit unchanged since a green night instead of running it again), and a red night freezes merges (**Nightly merge freeze**). When selection is in effect, and what a selected run's receipt may advance, is set in **Gate, Batch and Push**.
```

**P-5** (`docs/development/engineering-principles.md`, **Scheduler-dependent tests**, `:53`. Correction: the nightly passes the flag; a per-change gate never does. Anchor: the sentence's middle; S3b leaves the file alone.)

SEARCH:
```
called with `--serial-process-timing` (the AD-1391 nightly is to pass it), runs marked tests in a serial pass after its parallel run, on one worker (AD-1391 S3a); a per-change gate without the flag runs them in its parallel run
```
REPLACE:
```
called with `--serial-process-timing` (the AD-1391 nightly passes it), runs marked tests in a serial pass after its parallel run, on one worker (AD-1391 S3a); a per-change gate, which never passes the flag (`--select` refuses it), runs them in its parallel run
```

### Section 2: the moved texts

**P-6** (`pyproject.toml`, the `process_timing` marker description, `:201`. Anchor: S3b does not edit `pyproject.toml`.)

SEARCH:
```
(AD-1391 S3a, #1968; the AD-1391 nightly is to pass the flag)
```
REPLACE:
```
(AD-1391 S3a, #1968; the AD-1391 nightly passes the flag)
```

**P-7** (`scripts/run_test_gate.py`, the comment above `_SERIAL_MARKER`, `:116`. Anchor: S3b's blocks touch `:70-73` (P-1) and `:130-131` (P-2) near it, never `:116`.)

SEARCH:
```
# with --serial-process-timing (off by default; the AD-1391 nightly is to pass it), the full gate deselects those
```
REPLACE:
```
# with --serial-process-timing (off by default; the AD-1391 nightly passes it), the full gate deselects those
```

**P-8** (`scripts/run_test_gate.py`, `_parse_args`, the `--serial-process-timing` help, `:2409`. Anchor: S3b's P-15 SEARCH and REPLACE both hold this line unchanged (its contract `:815` and `:822`), so it occurs once before and once after S3b.)

SEARCH:
```
            "afterwards on one worker (off by default; the AD-1391 nightly is to pass it)"
```
REPLACE:
```
            "afterwards on one worker (off by default; the AD-1391 nightly passes it)"
```

**P-9** (`tests/test_bf1030_process_timing_marker.py`, the module docstring, `:5`. Anchor: S3b does not edit the file.)

SEARCH:
```
with --serial-process-timing (the AD-1391 nightly is to pass it), runs the marked tests in a serial pass after its
```
REPLACE:
```
with --serial-process-timing (the AD-1391 nightly passes it), runs the marked tests in a serial pass after its
```

### Section 3: the nightly page and the bisect's wording (S3b may not edit either file: its section 4)

**P-10** (`docs/development/nightly-gate.md`, *The red procedure*, `:100`. Correction: the standing order now exists.)

SEARCH:
```
AD-1391 S5 makes this a standing order; until it merges, it is this page's guidance, and the merge rules in the standing orders are unchanged.
```
REPLACE:
```
The standing order is **Nightly merge freeze** in `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, AD-1391 S5): every merge into main runs `--check-merge` first, the main lane follows the steps below, and a culprit is reverted by default with a BF filed. This page holds the steps.
```

**P-11** (`docs/development/nightly-gate.md`, *The automated bisect*, step 3, `:118`. Repair of B4a's recorded item: `nightly_gate.py:1037-1097`, `nightly_bisect.py:148-173`, `:256-294`.)

SEARCH:
```
3. **One answer.** At a commit it runs the target files that exist there, serially, with `python -m pytest`, the gate's collection settings and `PYTHONPATH` set to the bisect worktree's `src`, holding the gate lock and only while no other pytest process runs (otherwise it waits 60 seconds and looks again). A target that fails, or whose file does not collect, answers *bad*; a run in which none fails answers *good*, and so does a commit where no target file exists yet; a timeout, a crash or any other pytest exit is no answer. No answer is asked once more, then the commit is skipped; a *bad* answer from a run that another pytest overlapped is asked once more too. These runs are diagnostic, never gate evidence.
```
REPLACE:
```
3. **One answer.** At a commit it runs the target files that exist there, serially, with `python -m pytest`, the gate's collection settings and `PYTHONPATH` set to the bisect worktree's `src`. It starts a run only while it holds the gate lock and no other pytest process is running (otherwise it waits 60 seconds and looks again); another pytest may still start during the run. A target that fails, or whose file does not collect, answers *bad*; a run that passes, collects nothing or fails only other tests answers *good*, and so does a commit where no target file exists yet; anything else is no answer (a timeout, a crash, a missing report, an interruption in which no target failed, any other pytest exit). A commit that gave no answer is asked once more, and so is one that answered *bad* while another pytest was running as its run ended; a second such *bad* is no answer. The binary search skips a commit still without an answer; at the red commit, the green commit or a confirmation, no answer ends the bisect as `inconclusive`. These runs are diagnostic, never gate evidence.
```

**P-12** (`docs/development/nightly-gate.md`, step 5, `:120`. Repair of B4a's recorded item: `nightly_gate.py:1059-1060`, `:1072-1077`, `:1216`.)

SEARCH:
```
5. **Time.** It starts no run later than 2 hours after it began or 5 h 30 min after the night began, which keeps a scheduled night inside the task's limit (step 3 of *Registering the task*); one run is stopped after 20 minutes.
```
REPLACE:
```
5. **Time.** It starts no run with less than a minute left before its deadline: 2 hours after it began or 5 h 30 min after the night began, whichever comes first, which keeps a scheduled night inside the task's limit (step 3 of *Registering the task*). One run is stopped after 20 minutes, or at the deadline when that comes first.
```

**P-13** (`scripts/nightly_gate.py`, the `_Prober` docstring, `:1015-1018`. Repair of B4a's recorded item; no test reads it, section 15.)

SEARCH:
```
    It checks the commit out in the bisect worktree and runs the target files present there,
    holding the gate lock and only while no other pytest runs, within the deadline. An unclear
    answer is asked once more, and so is a bad one from a run another pytest overlapped; a second
    contested bad is unclear. A host fault never answers.
```
REPLACE:
```
    It checks the commit out in the bisect worktree and runs the target files present there. A
    run starts only while it holds the gate lock and no other pytest process runs (another may
    start during it), and is stopped after BISECT_RUN_TIMEOUT or at the deadline, whichever comes
    first. An unclear answer is asked once more, and so is a bad one when another pytest is
    running as the run ends; a second such bad is unclear. A host fault never answers.
```

### Section 4: the selector's docstring (the promotion record)

**P-14a** (`scripts/select_tests.py`, the module docstring, `:9-14`. Anchor: S3b's only `select_tests.py` block is P-27 at `:1810-1812`.)

SEARCH:
```
This script is an **acceleration tool with no release authority whatsoever.**
It never shortens, replaces, gates, or reorders the canonical full run; it has
no preflight phase; it does not touch the frozen gate's collected node set.
Only a validated success receipt from ``scripts/run_test_gate.py`` is release
authority. ``--select`` output is advisory and no workflow may consume it as
evidence.
```
REPLACE:
```
This script is an **acceleration tool with no release authority of its own.**
Only a validated success receipt from ``scripts/run_test_gate.py`` is release
authority, and this script has no preflight phase. The CLI's ``--select`` output
is advisory and no workflow may consume it as evidence. The gate itself calls
``select`` only under ``run_test_gate.py --select`` (AD-1391 S3b): every
fail-broad verdict runs the full suite there, and a selected run's receipt,
``<name>.selected.receipt.json``, authorizes only the push it was gated for and
is never full-suite evidence. Without ``--select`` the gate never reads it.
```

**P-14b** (`scripts/select_tests.py`, the module docstring, `:25-27`.)

SEARCH:
```
**None of those are met.** The 20-run series cannot complete in one session --
it needs 20 distinct eligible source-changing tree fingerprints recorded after
the declared cutoff. This slice ships the enrollment header and the machinery.
```
REPLACE:
```
The Captain ratified the promotion on 2026-12-02 (#1968 comment 7354070651),
which meets condition 3. Nightly runs and PR CI replace condition 1: its series
is NOT complete and is not claimed. Condition 2 is kept as an acceptance test,
AD-1391 S6, NOT built when AD-1391 S5 merged. The selected gate is in effect
only while the ``Selected gate status`` line in
``.github/agents/orchestrator.agent.md`` says so, and that line needs #1967
closed and condition 2 met (AD-1391 S5).
```

### Section 5: the new test file (M1)

**T-1** (`tests/test_ad1391_s5_standing_orders.py`, new, one Write)

```python
"""AD-1391 S5 (#1968): the selected gate's standing orders, the nightly merge freeze and the activation line.

The Captain approved the AD-1270f promotion on 2026-12-02 (#1968 comment 7354070651): impact selection becomes the
per-change Windows gate only after #1967's 20-run watch ends, with the week-one stop rules and the nightly merge
freeze as its compensating controls. S5 writes those rules into the Gate, Batch and Push section of
.github/agents/orchestrator.agent.md and leaves selection off. One status line decides: activating selection, or
stopping it, is a one-line edit of that line, and these tests accept the line only in one of its three forms.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILE = REPO_ROOT / ".github" / "agents" / "orchestrator.agent.md"
CLAUDE_MD = REPO_ROOT / "CLAUDE.md"
ENGINEERING = REPO_ROOT / "docs" / "development" / "engineering-principles.md"
PAGE = REPO_ROOT / "docs" / "development" / "nightly-gate.md"
NIGHTLY = REPO_ROOT / "scripts" / "nightly_gate.py"
SELECTOR = REPO_ROOT / "scripts" / "select_tests.py"

SECTION_HEADING = "\n## Gate, Batch and Push (Standing Order)\n"
STOPPING_HEADING = "\n## Stopping (Standing Order)\n"
STATUS_MARKER = "- **Selected gate status (AD-1391 S5):** "
NOT_IN_EFFECT = "not in effect."
_DATE = r"(\d{4}-\d{2}-\d{2})"
_COMMENT = r"#1968 comment (\d+)"
IN_EFFECT = re.compile(
    r"in effect from " + _DATE + r" \(#1967 closed " + _DATE + r"; A2: " + _COMMENT
    + r"; validators: " + _COMMENT + r"; corpus: " + _COMMENT + r"; nightly: " + _COMMENT + r"\)\."
)
STOPPED = re.compile(r"stopped on " + _DATE + r" \(" + _COMMENT + r"\)\.")

# The promotion's rules: each occurs exactly once in the profile, inside Gate, Batch and Push.
RULES: tuple[tuple[str, str], ...] = (
    ("approval", "#1968 comment 7354070651"),
    ("full-until-in-effect", "every broad gate is the full gate above, without `--select`"),
    (
        "select-command",
        "scripts/run_test_gate.py --select --label <issue-or-wave> --receipt logs/gates/<issue-or-wave>.receipt.json",
    ),
    ("own-push-only", "authorizes the push of the one item or batch it was gated for and nothing else"),
    ("never-full-evidence", "it is never full-suite evidence"),
    ("never-counts", "Selected runs never count toward #1967's watch or the flake record"),
    ("stay-full", "Three kinds of gate stay full, without `--select`"),
    ("merge-check", "scripts/nightly_status.py --check-merge"),
    ("frozen-merges", "Merge only the revert of the night's culprit, or a repair of its failing tests gated full"),
    ("revert-by-default", "A `culprit` is reverted by default"),
    ("bf-filed", "File a BF for the regression the culprit brought"),
    ("stop-escapes", "two or more escapes occur in week one"),
    ("stop-fallback", "the fall-back rate is above 70%"),
    ("stop-median", "the median selected gate takes longer than 10 minutes"),
    ("stop-reported", "report the stop to the Captain"),
    ("target", "the fall-back rate should be 50% or less"),
    (
        "week-one-start",
        "Week one starts with the first broad gate run with `--select` after the status line reads `in effect from ...`",
    ),
)

# The texts that said the nightly "is to pass" --serial-process-timing: (file, the phrase now, how often).
STALE = "the AD-1391 nightly is " + "to pass"
MOVED: tuple[tuple[Path, str, int], ...] = (
    (ENGINEERING, "the AD-1391 nightly passes it", 1),
    (REPO_ROOT / "pyproject.toml", "the AD-1391 nightly passes the flag", 1),
    (REPO_ROOT / "scripts" / "run_test_gate.py", "the AD-1391 nightly passes it", 2),
    (REPO_ROOT / "tests" / "test_bf1030_process_timing_marker.py", "the AD-1391 nightly passes it", 1),
)

# Bold names other documents use to point into the profile, and the profile text each must name once.
TITLES: dict[str, str] = {
    "**Selected gate status**": STATUS_MARKER,
    "**Selected gate**": "- **Selected gate (AD-1391 S3b and S5, #1968).**",
    "**Nightly merge freeze**": "- **Nightly merge freeze (",
    "**Gate, Batch and Push**": SECTION_HEADING,
}
POINTERS: tuple[tuple[Path, tuple[str, ...]], ...] = (
    (CLAUDE_MD, ("**Selected gate status**", "**Selected gate**", "**Nightly merge freeze**")),
    (ENGINEERING, ("**Gate, Batch and Push**", "**Nightly merge freeze**")),
    (PAGE, ("**Nightly merge freeze**", "**Gate, Batch and Push**")),
)


def _live() -> str:
    """The profile as text with LF line endings, whatever the checkout's EOL."""
    return PROFILE.read_text(encoding="utf-8")


def _section(text: str) -> str:
    """Gate, Batch and Push's text, or "" unless its heading occurs exactly once."""
    if text.count(SECTION_HEADING) != 1:
        return ""
    start = text.index(SECTION_HEADING) + len(SECTION_HEADING)
    end = text.find("\n## ", start)
    return text[start:] if end == -1 else text[start:end]


def _status_line(text: str) -> str | None:
    """The status line, or None unless its marker occurs exactly once and starts a line."""
    if text.count(STATUS_MARKER) != 1:
        return None
    lines = [line for line in text.split("\n") if line.startswith(STATUS_MARKER)]
    return lines[0] if lines else None


def _iso_dates(*values: str) -> list[date] | None:
    try:
        return [date.fromisoformat(value) for value in values]
    except ValueError:
        return None


def _form_holds(rest: str) -> bool:
    """Whether the text after the marker is one of the three forms; selection never starts before #1967 closed."""
    if rest == NOT_IN_EFFECT:
        return True
    stopped = STOPPED.fullmatch(rest)
    if stopped is not None:
        return _iso_dates(stopped.group(1)) is not None
    active = IN_EFFECT.fullmatch(rest)
    if active is None:
        return False
    dates = _iso_dates(active.group(1), active.group(2))
    return dates is not None and dates[0] >= dates[1]


def _status_problems(text: str) -> list[str]:
    """The labels of the status-line rules ``text`` breaks, in a fixed order."""
    line = _status_line(text)
    if line is None:
        return ["status-count"]
    problems: list[str] = []
    if line not in _section(text).split("\n"):
        problems.append("status-section")
    if not _form_holds(line[len(STATUS_MARKER):]):
        problems.append("status-form")
    return problems


def _with_form(form: str) -> Callable[[str, str], str]:
    return lambda text, line: text.replace(line, STATUS_MARKER + form, 1)


def _moved_out(text: str, line: str) -> str:
    return text.replace(line + "\n", "", 1).replace(STOPPING_HEADING, STOPPING_HEADING + "\n" + line + "\n", 1)


def _copied_mid_line(text: str, line: str) -> str:
    return text.replace(SECTION_HEADING, SECTION_HEADING + "\nSee " + STATUS_MARKER + "this line.\n", 1)


_ACTIVE = (
    "in effect from 2026-12-10 (#1967 closed 2026-12-09; A2: #1968 comment 7400000001; "
    "validators: #1968 comment 7400000002; corpus: #1968 comment 7400000003; nightly: #1968 comment 7400000004)."
)
ACCEPTED: tuple[tuple[str, str], ...] = (
    ("not-in-effect", NOT_IN_EFFECT),
    ("in-effect", _ACTIVE),
    ("stopped", "stopped on 2026-12-17 (#1968 comment 7400000005)."),
)

# Each planted case is the live profile after one edit of its status line (or of the section around it), and
# exactly one rule refuses it. The edits are computed from the live line, so activating or stopping selection
# (a one-line edit) keeps every case valid.
PLANTED: tuple[tuple[str, Callable[[str, str], str], str], ...] = (
    ("dropped", lambda text, line: text.replace(line + "\n", "", 1), "status-count"),
    ("doubled", lambda text, line: text.replace(line, line + "\n" + line, 1), "status-count"),
    ("copied-mid-line", _copied_mid_line, "status-count"),
    ("moved-out", _moved_out, "status-section"),
    ("reworded", _with_form("off for now."), "status-form"),
    ("in-effect-without-the-corpus", _with_form(_ACTIVE.replace("corpus: #1968 comment 7400000003; ", "")), "status-form"),
    ("in-effect-before-the-watch-ended", _with_form(_ACTIVE.replace("from 2026-12-10", "from 2026-12-08")), "status-form"),
    ("in-effect-impossible-date", _with_form(_ACTIVE.replace("from 2026-12-10", "from 2026-02-30")), "status-form"),
    ("stopped-without-its-record", _with_form("stopped on 2026-12-17."), "status-form"),
    ("stopped-impossible-date", _with_form("stopped on 2026-02-30 (#1968 comment 7400000005)."), "status-form"),
)


def _load(name: str, path: Path) -> ModuleType:
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _string_constants_of(path: Path, function_name: str) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == function_name
    )
    return {node.value for node in ast.walk(function) if isinstance(node, ast.Constant) and isinstance(node.value, str)}


def test_the_live_status_line_has_an_accepted_form() -> None:
    """S5 merges the line as "not in effect."; activation and a stop each rewrite it in one of two other forms."""
    assert _status_problems(_live()) == []


@pytest.mark.parametrize(("label", "form"), ACCEPTED, ids=[label for label, _ in ACCEPTED])
def test_the_status_checker_accepts_each_form(label: str, form: str) -> None:
    text = _live()
    line = _status_line(text)
    assert line is not None, "premise: the live profile has one status line"
    assert _status_problems(text.replace(line, STATUS_MARKER + form, 1)) == [], label


@pytest.mark.parametrize(
    ("label", "edit", "refused_by"), PLANTED, ids=[label for label, _, _ in PLANTED],
)
def test_the_status_checker_refuses_each_planted_case_by_one_rule(
    label: str, edit: Callable[[str, str], str], refused_by: str,
) -> None:
    text = _live()
    line = _status_line(text)
    assert line is not None and _status_problems(text) == [], "premise: the live status line is accepted"
    assert text.count(STOPPING_HEADING) == 1, "premise: one Stopping section"
    planted = edit(text, line)
    assert planted != text, f"premise of {label}: the edit changed the profile"
    assert _status_problems(planted) == [refused_by], f"{label} must be refused by {refused_by} alone"


def test_the_promotion_rules_hold_once_in_gate_batch_and_push() -> None:
    """The approval's compensating controls and the selected receipt's limits cannot be dropped silently."""
    text = _live()
    section = _section(text)
    assert section, "premise: one Gate, Batch and Push section"
    broken = [label for label, rule in RULES if text.count(rule) != 1 or section.count(rule) != 1]
    assert broken == []


def test_the_moved_texts_say_the_nightly_passes_the_serial_flag() -> None:
    assert "--serial-process-timing" in _string_constants_of(NIGHTLY, "wrapper_command"), (
        "premise: the nightly's one gate command passes the flag"
    )
    wrong: list[str] = []
    for path, phrase, count in MOVED:
        text = path.read_text(encoding="utf-8")
        if text.count(phrase) != count or STALE in text:
            wrong.append(path.relative_to(REPO_ROOT).as_posix())
    assert wrong == []


def test_the_page_points_to_the_freeze_and_states_the_bisects_time_rules() -> None:
    text = PAGE.read_text(encoding="utf-8")
    assert "**Nightly merge freeze** in `.github/agents/orchestrator.agent.md`" in text
    assert "AD-1391 S5 makes this a standing order" not in text
    lines = [line for line in text.split("\n") if line.startswith("5. **Time.**")]
    assert len(lines) == 1
    ng = _load("ad1391_s5_nightly_gate", NIGHTLY)
    assert ng.BISECT_BUDGET == timedelta(hours=2) and "2 hours after it began" in lines[0]
    assert ng.NIGHT_LIMIT == timedelta(hours=5, minutes=30) and "5 h 30 min after the night began" in lines[0]
    assert ng.BISECT_RUN_TIMEOUT == 20 * 60 and "stopped after 20 minutes, or at the deadline" in lines[0]
    assert ng.BISECT_MIN_RUN_SECONDS == 60 and "less than a minute left" in lines[0]


def test_the_selector_docstring_records_the_approval() -> None:
    doc = ast.get_docstring(ast.parse(SELECTOR.read_text(encoding="utf-8"))) or ""
    assert "#1968 comment 7354070651" in doc
    assert "``Selected gate status``" in doc
    assert "Condition 2 is kept as an acceptance test" in doc


def test_the_pointers_name_entries_the_profile_holds() -> None:
    profile = _live()
    missing: list[str] = []
    for path, names in POINTERS:
        text = path.read_text(encoding="utf-8")
        for name in names:
            if name not in text or profile.count(TITLES[name]) != 1:
                missing.append(f"{path.relative_to(REPO_ROOT).as_posix()}: {name}")
    assert missing == []
```

## 6. Tests (named) and the focused commands

| Test | What it proves |
|---|---|
| T1 `test_the_live_status_line_has_an_accepted_form` | the merged line is one of the three forms, once, inside the section |
| T2 `test_the_status_checker_accepts_each_form` (3) | `not in effect.`, a full `in effect from ...` and `stopped on ...` are each accepted |
| T3 `test_the_status_checker_refuses_each_planted_case_by_one_rule` (10) | each planted line is refused by exactly one rule: count, section or form (missing evidence, a start before #1967 closed, an impossible date, a stop without its record) |
| T4 `test_the_promotion_rules_hold_once_in_gate_batch_and_push` | the seventeen rule texts each occur once, inside the section |
| T5 `test_the_moved_texts_say_the_nightly_passes_the_serial_flag` | `wrapper_command` passes the flag, and the four texts say so and no longer say "is to pass" |
| T6 `test_the_page_points_to_the_freeze_and_states_the_bisects_time_rules` | the page points to the standing order; its step 5 numbers equal the four constants |
| T7 `test_the_selector_docstring_records_the_approval` | the docstring cites the approval, the status line and the unbuilt corpus |
| T8 `test_the_pointers_name_entries_the_profile_holds` | every bold name `CLAUDE.md`, Testing Standards and the page use names one profile entry |

**Group A** (M1, after P-1 to P-14 and T-1):
`d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_s5_standing_orders.py tests/test_standing_orders_layout.py tests/test_bf1030_process_timing_marker.py tests/test_ad1391_nightly_launcher.py tests/test_ad1391_nightly_bisect.py tests/test_ad1270f_impact_selector.py "tests/test_run_test_gate.py::test_the_default_worker_count_is_the_measured_twelve" tests/test_ad1391_selected_gate.py -q -n 0 -p no:randomly`

(`test_ad1391_selected_gate.py` is S3b's, run as the immediate consumer of P-7 and P-8. `test_run_test_gate.py:269-270` reads the profile.)

**Group B** (M2, after P-15, P-16 and the ledger; the tracker consumers S3b's group C names, its section 6):
`d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_codebase_index.py tests/test_bf1008_c2_ci_workflows.py tests/test_architect_agent.py tests/test_ad1346_identity_service_boot.py tests/test_ad1270f_codebase_index_memo.py tests/test_ad1250_detail_first_render_policy.py tests/test_ad1391_s5_standing_orders.py -q -n 0 -p no:randomly`

## 7. Mutation rows (the campaign of record, M2)

Run on the M1 tree; mutate in place with a `.mutbak` sibling restored in `finally`; single-line anchors only (CRLF tree); each mutant runs `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1391_s5_standing_orders.py -q -n 0 -p no:randomly`. Record the base commit (S3b's M3) and the sha256 of each mutated file; a repair that changes one of them reruns its rows.

| Row | File | Mutation (one line) | Killed by |
|---|---|---|---|
| S5-M0 | none | baseline, unmutated | must pass: 19 passed |
| S5-M1 | T-1 | `    if rest == NOT_IN_EFFECT:` -> `    if True:` | T3 `reworded` and every form case |
| S5-M2 | T-1 | `    return dates is not None and dates[0] >= dates[1]` -> `    return dates is not None` | T3 `in-effect-before-the-watch-ended` |
| S5-M3 | T-1 | `    + r"; validators: " + _COMMENT + r"; corpus: " + _COMMENT + r"; nightly: " + _COMMENT + r"\)\."` -> the same without `+ r"; corpus: " + _COMMENT` | T2 `in-effect`, T3 `in-effect-without-the-corpus` |
| S5-M4 | T-1 | `    if line not in _section(text).split("\n"):` -> `    if False:` | T3 `moved-out` |
| S5-M5 | T-1 | `    if text.count(STATUS_MARKER) != 1:` -> `    if text.count(STATUS_MARKER) < 1:` | T3 `doubled`, `copied-mid-line` |
| S5-M6 | T-1 | `        return _iso_dates(stopped.group(1)) is not None` -> `        return True` | T3 `stopped-impossible-date` |
| S5-M7.1 to S5-M7.17 | profile | each of the seventeen `RULES` texts in turn replaced by `X` in its line | T4 |
| S5-M8 | profile | `- **Selected gate status (AD-1391 S5):** not in effect.` -> `- **Selected gate status (AD-1391 S5):** in effect.` | T1 |
| S5-M9 | `engineering-principles.md` | `(the AD-1391 nightly passes it)` -> `(the AD-1391 nightly is to pass it)` | T5 |
| S5-M10 | `nightly_gate.py` | `        "--serial-process-timing",` (`:346`, in `wrapper_command`; if the line is not unique in the file, mutate that line by number) -> `        "--serial-process-timing-x",` | T5 |
| S5-M11 | `nightly_gate.py` | `BISECT_RUN_TIMEOUT = 1200.0` -> `BISECT_RUN_TIMEOUT = 900.0` | T6 |
| S5-M12 | `nightly-gate.md` | in the `5. **Time.**` line, `after 20 minutes` -> `after 15 minutes` | T6 |
| S5-M13 | `nightly-gate.md` | `The standing order is **Nightly merge freeze** in` -> `The standing order is in` | T6, T8 |
| S5-M14 | `select_tests.py` | `The Captain ratified the promotion on 2026-12-02 (#1968 comment 7354070651),` -> `The Captain ratified the promotion on 2026-12-02,` | T7 |
| S5-M15 | `CLAUDE.md` | `(**Nightly merge freeze** in` -> `(**Nightly freeze** in` | T8 |
| S5-M16 | profile | `- **Nightly merge freeze (AD-1391 S4a and P2a; in force since S5 merged).**` -> `- **Merge freeze (AD-1391 S4a and P2a; in force since S5 merged).**` | T8 |

Every row after M0 must be killed; an inert anchor is a hard stop (it proves nothing). 33 runs in all (M0, M1 to M6, seventeen M7 rows, M8 to M16), each a few seconds.

## 8. Gate, merge and activation

**The B4b gate is S3b's** (S3b section 8, A1): `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --select --map-store logs/gates/ad-1391-b4b-no-map --label ad-1391-b4b --receipt logs/gates/ad-1391-b4b.receipt.json`, after S3b's and S5's commits are reviewed and the base is merged, with S3b's checks (schema-1 receipt, `selection_fallback.reasons == ["map-missing"]`, no selected receipt). It is a full canonical run that counts toward #1967, so it agrees with S5's rule before and after S5 merges. S5 adds two checks before B4b's merge, by the orchestrator: the merged tree's status line reads `- **Selected gate status (AD-1391 S5):** not in effect.`, and `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge` exits 0 (no night is recorded while the task is unregistered; it prints `nightly: no status at ...`).

**Activation clauses.**
1. **The merge freeze and the red procedure are in force from S5's merge**, whenever a night is recorded. Until the Captain registers the task, every check reads "no status" and exits 0.
2. **The selected gate is in force only from the merge of the one-line pull request** that rewrites the status line (D1), made by the orchestrator once its five preconditions are recorded on #1968 (D2). Until then every gate is full. The line's date is the date that pull request merges; T1 refuses a date before #1967's close.
3. **The week-one stop rules apply from the first broad gate run with `--select` after activation** (D8); S3b's A1 and A2 start no week.

**Who does what.** Builder: M1 and M2. Orchestrator: review, the B4b gate (S3b's A1), the two checks above, the outside validators made to refuse a selected receipt by name and checked on S3b's T2 receipt (recorded in the B4b pull request), A2 (S3b section 8) and its #1968 comment, the validators' check on A2's receipt and its #1968 comment, S6 (built and scored, its #1968 comment), the activation pull request when all five are recorded, the week report. Captain: no new decision; the required action already reported (register the nightly task) is now also precondition 5.

**Open items (answered by the orchestrator, 2026-12-03; Amendment 1). None blocks the build or the merge.**
- **O1, the validators.** They are session scripts outside the repository with no selected mode; `check_bf1006_receipt.py` reads `receipt["schema_version"]` and raises `KeyError` on a selected receipt (a refusal by crash, not by name). The orchestrator makes each refuse a selected receipt by name and tests them on S3b's planted selected receipt (T2) and, once S3b is built, on A2's. S5's texts now say only that each outside validator refuses a selected receipt (D2 (3), P-1); none names a flag.
- **O2, the worktrees.** Lane worktrees are removed after a merge. The orchestrator banks every gate's manifest and passed and failed lists in its session folder (outside the repository) before that; P-1's copy into `d:/ProbOS/logs/select-gates/<lane>/` (ignored, `.gitignore:121`) is made before the worktree goes, and stays the week report's source.
- **O3, the corpus.** Verified: `scripts/select_tests.py:16-27` makes it condition 2 of the promotion; the approval replaced only condition 1 and kept the corpus as an acceptance test; nothing builds it. **AD-1391 S6** (`prompts/ad-1391-s6-bf-mutation-corpus.md`, drafted by a separate call, not here) builds it: a slice of AD-1391 inside the Captain's approval, no new AD, on the path to activation (precondition 4). It does not block S5's merge.
- **O4, the other lane.** The orchestrator cannot verify that the other lane's agent reads this profile and tells the Captain. The freeze is a repository text: once S5 merges it binds whoever reads it.

**Completion:** M1 and M2 committed; groups A and B green; the campaign complete (every row killed but the one control); review passed; the B4b gate green with S3b's and S5's checks; #1968 ticked: Done-when line 4 (the standing orders and `engineering-principles.md`), and the B4a items "page lines 118 and 120, the `_Prober` docstring" closed by this contract; S6 on the closure list.

## 9. Tracking

**P-15** (`PROGRESS.md`, after the P2a entry, `:66` at `54505c33` (`:58` at `f87a132b`). Anchor: the P2a bullet's last sentence. S3b's P-32 SEARCH is the same sentence and its REPLACE keeps it once, so it occurs once at `f87a132b` and once after S3b; S5's bullet lands between P2a's and S3b's, under the AD-1391 entry.)

SEARCH:
```
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
```
REPLACE:
```
A scratch-repository test finds a planted failing merge with real git and pytest. Contract `prompts/ad-1391-p2a-nightly-bisect.md`.
- **S5, the standing orders for the selected gate, the nightly merge freeze and selection's first week (the freeze is in force at merge; selection is not in effect).** `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**) gains four entries. The **Selected gate status** line reads `not in effect`; selection starts only with a one-line pull request that rewrites it as `in effect from <date> (...)`, citing #1967's close and the #1968 comments that record S3b's live selected run (A2), the orchestrator's outside receipt validators refusing a selected receipt, the historical BF mutation corpus scoring zero misses (the approval keeps it; AD-1391 S6, a slice inside the approval, builds it) and the registered nightly; `tests/test_ad1391_s5_standing_orders.py` refuses any other form and a start before #1967 closed. **Selected gate**: the `--select` command; a fall-back's schema-1 receipt is full evidence; a selected receipt authorizes only its own item's or batch's push and is never full-suite evidence; selected runs never count toward #1967 or the flake record; freeze repairs, count runs and waves stay full. **Nightly merge freeze**: `scripts/nightly_status.py --check-merge` before every merge in either lane; on exit 3 only the culprit's revert or a repair gated full merges, the culprit is reverted by default and a BF is filed; on exit 2 the ledger's newest line decides. **Selection's week one**: selection stops at a second escape in week one, or at its end on a fall-back rate above 70% or a selected-gate median above 10 minutes, and the stop is reported to the Captain; the target is 50% or less; the week report is written by hand from copied manifests, the nightly's ledgers and GitHub, against #1968's table. `CLAUDE.md`, Testing Standards and the nightly page point to these entries. The texts that said the nightly "is to pass" `--serial-process-timing` now say it does; the page's bisect steps and the `_Prober` docstring now say what the code does; `scripts/select_tests.py`'s docstring records the approval. Contract `prompts/ad-1391-s5-standing-orders-and-activation.md`.
```

**P-16** (`DECISIONS.md`, the AD-1391 section, after the P2a bullet, `:159` at `54505c33` (`:147` at `f87a132b`). Anchor: the bullet's last sentence; S3b's P-33 replaces only the next line (`:160`), so it occurs once before and after S3b. S5's bullets land before S3b's.)

SEARCH:
```
its own ledger, because ledger lines are never rewritten and the night is recorded first.
```
REPLACE:
```
its own ledger, because ledger lines are never rewritten and the night is recorded first.
- *S5: one line activates selection, and it carries its evidence.* The selected gate is in effect only while the **Selected gate status** line in the orchestrator profile reads `in effect from <date> (...)`; S5 merges it as `not in effect`. The line cites #1967's close date and the #1968 comments that record A2 (S3b's live selected run), the outside receipt validators' refusal of a selected receipt, the historical BF mutation corpus and the registered nightly; a test refuses any other form, a start before #1967 closed and the line outside **Gate, Batch and Push**. A stop rewrites it as `stopped on <date> (#1968 comment <id>)`. Rejected: a date the wrapper reads (the wrapper would decide for the orchestrator) and the line on the nightly page (the Captain's page, not the gate's rules).
- *S5: five preconditions, beyond #1967.* The approval keeps the BF mutation corpus as an acceptance test (condition 2 of the selector's promotion condition; AD-1391 S6 builds it, inside the approval) and makes the nightly a replacement for the 20-row enrollment; neither exists yet, so both are recorded preconditions, with S3b's A2 and the outside validators' refusal of a selected receipt. No repository text names a flag of those validators, which live outside it. Each precondition only delays selection.
- *S5: one owner per rule.* The rules live in the profile's **Gate, Batch and Push**; `CLAUDE.md`, Testing Standards and the nightly page point to them by name, because `tests/test_standing_orders_layout.py` refuses a sentence in two instruction files.
- *S5: the freeze follows `--check-merge`.* Exit 3 lets only the culprit's revert or a repair gated full merge, and the culprit is reverted by default with a BF filed; any later night that is not red ends the block (S4b2). An unreadable record (exit 2) falls back to the ledger's newest line, which the run stage writes first, so an unreadable `status.json` neither hides a red night nor freezes main on an infrastructure fault; if both are unreadable, nothing merges and the Captain is told.
- *S5: week one is measured from copied manifests and judged on whole files.* A gate's manifest lives in the worktree that ran it, so each broad gate's manifest is copied to `d:/ProbOS/logs/select-gates/<lane>/` while selection is in effect. An escape is a failing node whose file is not in the culprit's selected gate's `selection.targets`, because a selected run runs whole files. Week one starts at the first broad gate run with `--select` after activation (S3b's acceptance runs A1 and A2 start none) and is extended until it holds five, so the rate and the median rest on at least five runs; the escape rule acts at the second escape.
```

Then regenerate the ledger pair (section 3, step 2). `docs/development/roadmap.md`: none (no BF). **#1968**, when B4b merges (the orchestrator): tick Done-when line 4 with this contract's section 5; tick the B4a items for the page and the `_Prober` docstring; add S6 (the BF corpus slice, `prompts/ad-1391-s6-bf-mutation-corpus.md`) and the activation pull request to the closure list.

## 10. Diff Reviewer: properties to verify

The consumers that must accept this change: the orchestrator in both lanes (it reads **Gate, Batch and Push**, `CLAUDE.md` steps 5 and 6, and the nightly page's red procedure), `tests/test_standing_orders_layout.py` (one owner, no duplicated sentence, the procedure needles, the trim checker's planted cases, the pointer paths), `tests/test_run_test_gate.py:269-270` (the Gate workers sentence), `tests/test_ad1391_nightly_launcher.py:386-422` and `tests/test_ad1391_nightly_bisect.py:1068-1077` (the page's blocks and commands), `tests/test_ad1270f_impact_selector.py:3750-3756` and `:3556-3569` (the selector docstring), `scripts/gen_ad_ledger.py` and `tests/test_codebase_index.py` (the trackers), and the Captain (the standing-order text is his).

- **(0) No behaviour changes.** Every hunk in `scripts/` is inside a comment, a docstring or an argparse help string; `pyproject.toml` changes one marker description; nothing passes `--select`; the status line reads `not in effect.`.
- **(a) The Captain's text gains, loses nothing.** In `orchestrator.agent.md`, `CLAUDE.md` and `engineering-principles.md` no existing sentence is removed or reworded except the `:53` sentence of `engineering-principles.md` (P-5, the moved text); `git diff` shows the rest as additions.
- **(b) Each new sentence is true of the code it cites:** the exit codes (`nightly_status.py:751-774`), the ledger written first (`nightly_gate.py:797-798`), any later night that is not red ending the block (`DECISIONS.md:130`), S3b's names (its section 17), the fall-back reasons and timing keys, `manifest=` on the console (`run_test_gate.py:2849`), `gate_flake_record.py` skipping `selection` (S3b's P-26).
- **(c) The page's steps 3 and 5 and the `_Prober` docstring are true of `nightly_gate.py:1037-1097`, `:1216` and `nightly_bisect.py:148-173`, `:234-294`,** sentence by sentence.
- **(d) The activation is stricter than the approval, never looser:** five preconditions including the approval's one; no sentence lets a selected receipt stand in for a full gate; PR CI and the nightly are never waived.
- **(e) The status checker accepts exactly three forms**, refuses each planted case by one rule, and keeps working after a one-line activation (its cases derive from the live line).
- **(f) One owner per rule:** no rule sentence is repeated in `CLAUDE.md`, Testing Standards or the page; those three only point.
- **(g) No new dependency; no test reads the host's record or `%LOCALAPPDATA%`.**

## 11. What this does NOT change

The wrapper's behaviour, `--select` and every S3b name; `nightly_gate.py`'s and `nightly_status.py`'s code; the bisect; the selector's rules; the gate-flake record and #1967's counting rule; the CI workflows; `.claude/agents/claude-architect.md` (`:293`) and `.claude/agents/claude-builder.md` (`:166`), which name the full command and stay right until activation (considered: the Builder never runs the gate, and the Architect's table names the base command; the orchestrator's profile governs); `config/standing_orders/`; S2c, P2b; the nightly task's registration (the Captain's action); the week's numbers.

## 12. Acceptance criteria

1. P-1 to P-16 applied, each SEARCH exactly once at its turn, after S3b's P-1 to P-33 and P-31b; T-1 written.
2. `tests/test_ad1391_s5_standing_orders.py`: 8 functions, 19 collected, all pass; groups A and B green.
3. The campaign of record: S5-M0 green, S5-M1 to S5-M16 all killed, M7 in seventeen rows (33 runs).
4. `gen_ad_ledger.py --check` exits 0.
5. The status line reads `not in effect.` on the merged tree.
6. Review passed; the B4b gate green with S3b's checks and section 8's two.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. License posture

No new dependency and no third-party code. The test uses the standard library and pytest (MIT, already locked). `THIRD_PARTY_LICENSES.md` is unchanged. The prior-art sources below are cited as design references only.

## 14. Verified Against Codebase (2026-12-03, at `f87a132b` with S3b's contract read)

```
read .github/agents/orchestrator.agent.md:155-176
  155: ## Gate, Batch and Push (Standing Order)   157 Test gates; 159 "Freeze the batch, then run ONE full repository gate";
  160 ends "before the summary line appears: that is normal, not a hang."; 162 "the wrapper's default of 12 workers"; 164 Flake record; 166 ## Stopping
read tests/test_standing_orders_layout.py:44-132, 207-246, 372-396, 672-768, 774-786
  65-85 OWNERS ("Gate, Batch and Push" -> ORCHESTRATOR, "Testing Standards" -> ENGINEERING); 88 _MIN_SENTENCE_CHARS = 60;
  101-132 PROCEDURE (104 "scripts/run_test_gate.py --label <issue-or-wave> --receipt", 107 "Freeze the batch, then run ONE full repository gate");
  240-246 duplicates counted per occurrence (one file twice counts); 717-746 trim planted cases (old texts must occur once);
  774-786 pointer paths `(.github|.claude|docs|scripts)/...(md|py)` must exist
read tests/test_run_test_gate.py:251-270   269-270 reads the profile for "the wrapper's default of 12 workers"
read CLAUDE.md:17-25   23 step 5 (the gate command); 24 "Its worker count: **Gate workers** in ..."; 25 step 6
read docs/development/engineering-principles.md:36-56   39 Test gates bullet; 53 "(the AD-1391 nightly is to pass it)"
read pyproject.toml:196-202   201 "(AD-1391 S3a, #1968; the AD-1391 nightly is to pass the flag)"
read tests/test_bf1030_process_timing_marker.py:1-31, grep :116-119   5 the docstring; 116-119 asserts only the marker's name
read scripts/run_test_gate.py:110-131, 194-236, 2394-2412   116 the comment; 2409 the help; GateResult elapsed_seconds 200, wrapper_exit_code 201
grep -n "manifest_path\|print(" scripts/run_test_gate.py   2427 _artifact_paths; 2849 f"manifest={manifest_path.relative_to(repo_root)}"
read prompts/ad-1391-s3b-selected-gate.md:151-185, 809-847, 2086-2142, 2298-2314
  P-2 SEARCH :130-131; P-15 SEARCH/REPLACE both hold :2409 (815, 822); P-32 SEARCH = the P2a sentence; P-33 SEARCH = DECISIONS:148; section 17 names
read scripts/nightly_gate.py:333-354   346 "--serial-process-timing" in wrapper_command
grep -n "^(POLL_SECONDS|BISECT_|NIGHT_)" scripts/nightly_gate.py   96 POLL 60.0; 126 BISECT_BUDGET 2 h; 127 NIGHT_LIMIT 5 h 30; 128 BISECT_RUN_TIMEOUT 1200.0; 129 BISECT_MIN_RUN_SECONDS 60.0
read scripts/nightly_gate.py:1005-1097   1012-1019 _Prober docstring; 1039-1046 asked again on unclear or contested bad; 1059-1060, 1072-1076 under 60 s left -> stopped; 1077 min(BISECT_RUN_TIMEOUT, left); 1094 contested = pytest running after the run
grep -n "deadline =" scripts/nightly_gate.py   1216 min(now + BISECT_BUDGET, night_started + NIGHT_LIMIT)
grep -n "append_ledger(\|write_status(" scripts/nightly_gate.py   797 ledger; 798 status
read scripts/nightly_bisect.py:148-173   classify_run: 0/5 good; 1 or 2 with a target failed bad; 1 without good; 2 without unclear; missing report, timeout, other unclear
grep -n "unclear\|skip\|inconclusive\|stopped" scripts/nightly_bisect.py   256-268 red/green: stopped -> out-of-budget, unclear -> inconclusive; 270-286 search skips; 291-294 confirmation unclear -> inconclusive
read scripts/nightly_status.py:1-62, 735-774   51-53 EXIT_OK 0, EXIT_UNREADABLE 2, EXIT_RED 3; 714-724 REPORT/STALE lines; 761-763 no status -> 0; 769-771 red -> 3
read docs/development/nightly-gate.md:1-204   100 the S5 sentence; 102 red means; 105-110 red procedure; 118 step 3; 120 step 5; 130 out-of-budget -> manual bisect
read tests/test_ad1391_nightly_launcher.py:386-422   417 twelve PowerShell blocks; read tests/test_ad1391_nightly_bisect.py:1068-1077 the bisect command line
read scripts/select_tests.py:1-45   9-14 the authority paragraph; 16-29 the promotion condition; 25-27 "None of those are met"
read tests/test_ad1270f_impact_selector.py:3734-3737, 3750-3756, 3556-3569   docstring needles "no release authority", "20 eligible rows", "NOT", "complete"
read scripts/gate_flake_record.py:304-308, 425-439   manifest_paths: gates_dir.glob("*.json") (not recursive)
read PROGRESS.md:45-58; DECISIONS.md:112-148   P2a sentence once (Grep count 1); "...and the night is recorded first." once (Grep count 1)
gh issue view 1968 (body)   the Day | Full gates | Gate time | PRs merged table; Done when; Risks "each miss adds its pattern to the fall-back list"
logs/s5-context/: comments 7354070651 (approval), 7269153503 (decision 2), 7375526063 (B4a record); gh: comment 7372076030 (the follow-up list), PR #2035 body line 21
Grep '\r$' (count) on the ten edited files   CRLF in each (counts in the header)
```

Amendment 1, re-verified at `54505c33` (2026-12-03):

```
grep -n "A scratch-repository test finds a planted failing merge" PROGRESS.md   66 (one line; P-15's SEARCH)
grep -n "and the night is recorded first\." DECISIONS.md   159 (one line; P-16's SEARCH); 160 *Shadow-only.* (S3b's P-33, the next line)
Grep '\r$' (count) PROGRESS.md, DECISIONS.md   2,030; 14,111
read scripts/select_tests.py:16-29   condition 2 "the historical BF mutation corpus is predeclared, hashed, and scores zero misses"
grep -n "corpus" docs/development/platform-maturity-program.md   441, 452-453, 474-477, 810
read .gitignore:121   /logs/*
read prompts/ad-1391-s3b-selected-gate.md (Amendment 1)   P-31b edits only tests/test_ad1270f_impact_selector.py; P-1 to P-33 unchanged; P-32/P-33 SEARCH texts unchanged
logs/s5-context/c7354070651-*   the approval: the corpus "kept as an S2 acceptance test"
```

## 15. Absence Verified (2026-12-03)

```
CLAIM: no governed instruction file mentions the selected gate, a merge freeze or --check-merge
RUN:   Grep 'Selected gate|selected gate|Nightly merge freeze|week one|--check-merge|nightly' in the six GOVERNED files
FOUND: docs/development/engineering-principles.md:53 only (the serial-pass sentence)
HOLDS: yes

CLAIM: "nightly is to pass" stands only in the four texts S5 edits and PROGRESS.md:49 (history)
RUN:   Grep 'nightly is to pass|is to pass it' outside prompts/
FOUND: pyproject.toml:201; PROGRESS.md:49; tests/test_bf1030_process_timing_marker.py:5; docs/development/engineering-principles.md:53; scripts/run_test_gate.py:116, :2409
HOLDS: yes

CLAIM: no test pins the moved texts, the --serial-process-timing help, the page's lines 118 and 120 or the _Prober docstring
RUN:   Grep 'afterwards on one worker|deselects those|is to pass' in {tests,scripts,docs,src,.github}; Grep '_Prober|__doc__|only while no other pytest|One answer|stopped after 20 minutes|asked once more' tests/test_ad1391_*.py
FOUND: the texts themselves and the marker test's docstring (not asserted: its only pyproject assertion is the marker name, :116-119); no test match
HOLDS: yes

CLAIM: the tests that read the profile, CLAUDE.md, engineering-principles.md or the nightly page are five files
RUN:   Grep 'orchestrator\.agent\.md|engineering-principles\.md|CLAUDE\.md|nightly-gate\.md' tests/
FOUND: test_standing_orders_layout.py, test_run_test_gate.py:269, test_bf943_captain_document_write_refusal.py (CLAUDE.md as a planted document name), test_ad1391_nightly_launcher.py, test_ad1391_nightly_bisect.py
HOLDS: yes

CLAIM: the historical BF mutation corpus is not built anywhere
RUN:   Grep 'mutation corpus|bf_corpus|BF corpus|historical BF' {scripts,tests,docs/development}; Grep 'corpus' prompts/ad-1391-*.md; Grep 'historical|BF-\d+ mutation|acceptance test' tests/test_ad1391_*.py
FOUND: scripts/select_tests.py:21, :28 and docs/development/platform-maturity-program.md:441, :474 (the condition's text only); no prompt and no test
HOLDS: yes

CLAIM: the only test of the selector's module docstring asserts three phrases, which P-14 keeps
RUN:   Grep '__doc__|get_docstring' tests/test_{ad1270f,ad1391,bf1030,run_test_gate,gate}*.py
FOUND: test_ad1270f_impact_selector.py:3562-3563 (the gate-balance sentence, outside P-14's lines), :3753
HOLDS: yes

CLAIM: no hash of select_tests.py binds anything (a docstring edit changes no map or vouch)
RUN:   Grep 'selector_sha|SELECTOR_SHA|hash.*select_tests\.py|select_tests\.py.*sha' {scripts,tests}/**/*.py
FOUND: scripts/select_tests.py:35 (a usage line)
HOLDS: yes

CLAIM: S3b's contract edits none of the files S5 edits except run_test_gate.py, PROGRESS.md and DECISIONS.md, and no S3b SEARCH holds an S5 anchor other than :2409 and the P2a sentence
RUN:   Grep 'nightly is to pass|that is normal, not a hang|Testing Standards|engineering-principles|orchestrator\.agent\.md|nightly-gate\.md|CLAUDE\.md' prompts/ad-1391-s3b-selected-gate.md; read its block list (P-1 :70-73, P-2 :130-131, ... P-27 select_tests.py :1810-1812)
FOUND: :815, :822 (P-15 holds :2409 in SEARCH and REPLACE); the rest are prose
HOLDS: yes (Amendment 1: S3b's P-31b adds tests/test_ad1270f_impact_selector.py, which S5 does not edit; still holds)

CLAIM: no existing profile line starts with the status marker, and the profile names no "Selected gate" entry yet
RUN:   Grep 'Selected gate|selected gate' .github/agents/orchestrator.agent.md
FOUND: none
HOLDS: yes
```

## 16. Prior Art and Blind Spots

Date used: 2026-12-03. The AD-1391 consult and S3b did the broad review of test selection (S3b section 16). `docs/research/reference-projects.md` has no CI, merge-queue or test-selection row (Grep `CI|merge|revert|sheriff|build|gate`: only unrelated agent-framework rows), so no row is overdue for this problem and none needs updating. Two searches for S5:

- **Revert first, and a closed tree.** ChromiumOS's breakage guide is revert-first: when reverting a change or two solves a breakage, reverting is the preferred fix ([breakages and flakes](https://chromium.org/chromium-os/developer-library/guides/testing/breakages-and-flakes)); Chromium's sheriffs may revert changes they know or suspect broke the tree, and some builders close the tree on failure and reopen it when they pass ([sheriff.md](https://chromium.googlesource.com/chromium/src/+/refs/tags/112.0.5598.1/docs/sheriff.md)). **Adopted as designed:** the culprit is reverted by default, and `--check-merge` is the closed tree, reopened by the next night. **Adapted:** one lane (main) acts as sheriff, so two lanes never revert the same merge.
- **A selected gate needs a periodic full run and a miss measure.** Regression-test-selection studies treat selection as a cost-benefit trade whose risk depends on how much changes between full runs, and list periodic full runs as a policy ([Rothermel, Harrold et al., ICSE 2000](https://www.cs.umd.edu/%7Eaporter/Docs/icse2000.pdf)); Meta's predictive selection measures what selection misses against later full runs ([predictive test selection](https://engineering.fb.com/developer-tools/predictive-test-selection/)). **Adopted as designed:** the nightly is the periodic full run and escapes are counted against it. **Not adopted:** a learned model; the selector stays rule-based.

**Blind spots (named, not fixed here):**
1. **An escape is visible only through a red night with a culprit.** A miss that a later merge masks, or that the bisect cannot name (`inconclusive`), is not counted; the week report lists every red night's outcome so the Architect can judge it.
2. **The freeze relies on the orchestrator running the check.** No hook enforces it; a merge made outside the workflow (by hand on GitHub) bypasses it. The standing order binds the lanes; the Captain's own merges are his.
3. **`gh pr list --search merged:<date>` counts GitHub's day (UTC) and stops at 30 rows by default** (review R2, Amendment 2): step 2 bounds each local day in UTC and passes `--limit 1000`; #1968's baseline records no day basis, so step 3 compares per-day averages.
4. **A stale `origin/main` in a lane's worktree** only enlarges the change set (S3b D6); the standing order still requires the base merge first.
5. **Precondition 5 makes selection depend on the Captain's action** (registering the task); until he takes it, selection waits, which is the approval's intent.
6. **The week report is manual** (P2b ruled out): a slip in reading the manifests is possible; step 7's per-rule figures make the stop verdict checkable from the posted numbers.
7. **A stale `status.json` hides a newer red night** (review R3, Amendment 2; predates S5). `--check-merge` reads only `status.json` (`nightly_status.py:755-774`); when `write_status` fails after `append_ledger` (`nightly_gate.py:795-798`, exit 6), an older valid record stays (or none exists, on the first night), so `--check-merge` exits 0 under a red ledger line; the ledger fallback applies only to exit 2. Filed as its own BF when B4b merges and fixed before the activation pull request; S5's exit descriptions name `status.json`, not the last night.

## 17. Open questions, hard stops and Captain items (for the orchestrator's report)

- **Captain items:** none to decide. Standing-order text changed (all additions the promotion needs, plus one corrected sentence): `.github/agents/orchestrator.agent.md` gains four entries after **Run broad gates through the canonical wrapper**; `CLAUDE.md` gains one line in step 5 and one sentence in step 6; `engineering-principles.md` gains one Testing Standards bullet and its `:53` sentence says the nightly passes the flag and a per-change gate never does. Everything else in those files stays. Required action (unchanged, now also activation precondition 5): register the nightly task. To tell the Captain (O4): the other lane's agent may not read the profile; the freeze binds whoever reads it once S5 merges.
- **Open items:** O1 to O4 answered (section 8). S6 (the BF corpus slice) is on #1968's path to activation (precondition 4).
- **S3b defects found while drafting** (repaired by S3b's Amendment 1: S3b-1 by its P-31b, S3b-2 in its section 11, S3b-3 in its section 17):
  - **S3b-1 (blocks S3b's own focused run).** `tests/test_ad1270f_impact_selector.py:3734-3737`, `test_the_selector_is_absent_from_the_gate_wrapper`, asserts `"select_tests" not in` `scripts/run_test_gate.py`; S3b's P-2 comment, P-15 help and `_load_selector` put that name there, and S3b's group C runs the file. S3b must replace that test (it pins the shadow-only contract the approval ended), for example with a check that the wrapper loads the selector only through `_load_selector` under `--select` (S3b's T6 covers default-off).
  - **S3b-2 (nit).** S3b section 11 lists "the CI workflows (S5)"; S5 changes no workflow.
  - **S3b-3 (nit).** S3b section 17's "Tracker anchors for S5" row names text that does not exist at `f87a132b`; S5 anchors on the P2a texts instead (both-trees rule) and leaves S3b's `*Opt-in until S5.*` bullet, which stays true.
  - **S3b-4 (handled by S5).** `select_tests.py:9-14` says the selector never "replaces, gates" the full run, false after S3b; S5's P-14a corrects it, so S3b need not.

## 18. Review history (append-only)

- **Draft (2026-12-03).** Drafted by `claude-architect` (headless) at `f87a132b`, with S3b's draft (`prompts/ad-1391-s3b-selected-gate.md`, untracked, 2,318 lines) read and not edited. Not run: pytest, the oracle, the mutation rows, `uv lock --check`. Each SEARCH was checked by Grep for one occurrence at `f87a132b` and against S3b's blocks by reading them; the cumulative oracle run (S3b, then S5) is the orchestrator's.
- **Amendment 1 (2026-12-03).** `claude-architect` (headless, writable call) at `54505c33`, after S3b's Amendment 1. Decisions from the orchestrator's answers: (1) **O1**: precondition 3 (D2, P-1) reads "each receipt validator the orchestrator keeps outside the repository refuses a selected receipt"; P-1's "validates it with `--selected`" becomes a check from the file (`receipt_kind`, `label`, `selection.targets`) and never a full-receipt validator; the check on T2's receipt is recorded in the B4b pull request, on A2's in the `validators:` comment. No repository text names a flag of an outside script. (2) **O2**: D6 says the worktree is removed and the copy is made before it goes. (3) **O3**: precondition 4 cites condition 2 of the selector's promotion condition and AD-1391 S6 (no new AD) in D2, P-1, P-14b's docstring and P-15/P-16; S6 is drafted by another call, not here. (4) **O4**: recorded for the Captain. The status line's forms, `RULES` and the test file are unchanged (no rule needle held the reworded text), so the test counts (8 functions, 19 collected) and rows S5-M0 to S5-M16 stand; S5-M14's anchor line in P-14b is unchanged. Hard stop 3 names S3b's replacement test. No S5 block anchors on text S3b's Amendment 1 touches. Not run: pytest, the oracle, the mutation rows.
- **Amendment 2 (2026-12-03).** Decided by `claude-architect` (headless, read-only); applied by the orchestrator. Diff Reviewer round 1 (`gpt-6.1-sol`, candidate `2e630a1e`): R1, R2, R3 P2; R4, R5 P3; size findings 0. All five are sentences that state a script's behaviour more strongly than its code. **R1:** week one started at "the first gate run with `--select`", which S3b's A1 and A2 are, before activation, while manifests are copied only in effect; week one now starts at the first broad gate run with `--select` after the line reads in effect, and A1 and A2 belong to no week (P-1, D8, clause 3, P-16); the Selected gate entry names them as the only exceptions to "without `--select`". New `RULES` entry `week-one-start` (row S5-M7.17). **R2:** step 2 bounds each local day in UTC and passes `--limit 1000`; step 3 states that #1968's baseline names no day basis. Re-count, executed 2026-12-03 with `gh pr list --state merged --search ... --limit 1000 --json number --jq length`: 2026-11-28 local 11, UTC 12; 2026-11-29 local 8, UTC 9; the baseline's 11 and 9 match neither basis on both days. **R3:** `--check-merge` reads only `status.json`; a failed `write_status` after `append_ledger` leaves an older valid record, so a newer red night is not blocked. Predates S5; its own BF when B4b merges, fixed before the activation pull request. S5's exit-0 and exit-3 descriptions now name `status.json`; blind spot 7 records it. **R4:** "any later night" becomes "any later night that is not red" (`nightly_status.py:18-20`, S4b2) in P-1, D4, P-16 and section 10. **R5:** the nightly's gate runs are whole-suite, and a commit unchanged since a green night may be re-vouched without a run (`nightly_gate.py:401-414`, `:615-660`), in P-1 and P-4. Desk-check additions: step 4's medians leave out the `null` seconds, which record no duration (Amendment 2 gave the reason as "a step a fall-back never reached", which is wrong for a step that was attempted and faulted; Amendment 3 corrects it) (`run_test_gate.py:2539-2541`, set at `:2562`, `:2584`, `:2608-2610`); step 2's Night column takes each ledger night whose local `started_at` falls on the day. Counts: 8 functions, 19 collected (unchanged); `RULES` 17; the campaign 33 runs; rerun M0, M1 to M6 (T-1 changed), M7.1 to M7.17, M8, M9 and M16 (the profile and `engineering-principles.md` changed): 27 runs; M10 to M15's files are unchanged. Not run: pytest, the oracle, the rows, `gen_ad_ledger.py`.
- **Amendment 3 (2026-12-03).** Applied by the orchestrator; no design choice: the Diff Reviewer's smallest repairs. Diff Reviewer round 2 (`gpt-6.1-sol`, candidate `ad22f0f4`, delta `79ecf7f2..ad22f0f4`): S5-R2-F1 P2 (ordinary reach) and S5-R2-F2 P3 (injected-only reach), both regressions of Amendment 2, size findings 0; R1, R2, R4 and R5 confirmed repaired, R3 still scheduled as its own BF. **F1:** step 2 said that a manifest's and the ledger's `started_at` are UTC. The manifest's is (`run_test_gate.py:488-489`, `_utc_now()`); the ledger's is not: `SystemRunner.now()` is `datetime.now().astimezone()` (`nightly_gate.py:286`), `_begin` takes the night's start from it (`:492`) and `_record` writes `night.started.isoformat()` (`:516`), so a night carries the host's local offset (`2026-12-03T10:19:06.726501-07:00` on this host). Read as UTC, a night stamped `2026-12-02T01:00:00-07:00` lands on 1 December. Step 2 now says each stamp is read with its own offset and converted to local time before the day is taken (P-1; the profile's step 2). **F2:** step 4 said a `null` timing is a step the run fell back before. `map_seconds` is assigned only after `load_vouched_map` returns (`run_test_gate.py:2559-2562`), so a fault of the map reader leaves it `null` after the step was attempted, with the reason `selector-error` (`:2574-2575`); with no map the selector is called and `select_seconds` stays `null`; only `collect_seconds` is `null` for the reason given (`:2584`). Step 4 now says a `null` records no duration, and Amendment 2's desk-check clause above is corrected the same way. Both findings were reproduced by the orchestrator before the repair, with `audit\probe_s5_r2.py` (a scratch probe that asserts its own premises: the host's offset is not zero, the map reader's call counter is 1, the selector's is 1). No campaign row changes: M7.1 to M7.17, M8 and M16 anchor in rule texts, the status line and the freeze heading, none in step 2 or step 4, and T-1 is unchanged, so no killer changes; the baseline M0 (19 passed) is rerun. Counts unchanged: 8 functions, 19 collected; `RULES` 17; the campaign 33 runs. Not run: the Diff Reviewer's third round (the delta only), the campaign rows.
