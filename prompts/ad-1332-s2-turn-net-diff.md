# AD-1332 S2 (#1535): the per-turn net diff of the native build

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-23 -- contract v13, the round 13 repair (request `s2ci8`; decisions `s2ci1`, `s2ci3`, `s2ci5` and `s2ci7`: `Design: holds`, continue, the changes H1 to H13 of decision `s2ci7` and nothing else, round 14 a delta review as narrow as the delta): round 13 (GPT, a delta review of v12's prose: NOT READY on R13-1, no runtime defect) found a criterion bound to the position of a sentence in the C3 message file, an artefact outside the contract; decision `s2ci7`'s search over v12 found three more statements of the same kind: a commit-body rule false as written (C1's message holds a co-author line after `Refs #1535.`, read with `git show -s d922d0d0f`), section 4 item 4's stale last sentence of the C3 body, and a `DECISIONS.md` line number true on neither the base nor main. v13 makes every statement of the slice's total number of review rounds, and every statement that names a numbered round as the one C3 or acceptance waits on, count-free; deletes the C3 position clause (section 13) and the `DECISIONS.md` line number (section 12); anchors section 12's numstat check to `C3^ C3`; rewords both commit-body rules (section 1's `Status` line and section 4's lead, the second found while drafting v13) to "holds the line"; keeps round 13's brief verbatim with a v13 note after it and adds the round-14 brief; adds a v13 acceptance line, the v13 counts with the new offsets and section 16's v13 rows. Among the Q blocks only Q-K1 changes (its `- **Change.**` line names the reviews without a count); Q-1, Q-18 and Q-K2 are byte-identical to v12's (`turn_diff.py` blob `f88d86493e10`, 912 lines; the test file blob `704fa054de2f`, 2,682 lines), Q-2 to Q-17c are v9's, base unchanged; F1, F2, the census, the campaign of record and the red-before stand; only F3 runs again, after the ledger pair is regenerated.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-23 -- contract v12, the round 12 repair (request `s2ci6`; decisions `s2ci1`, `s2ci3` and `s2ci5`: `Design: holds`, continue, the ten hunks of decision `s2ci5` and nothing else, round 13 a delta review as narrow as the delta): round 12 (GPT, a delta review of v11's prose: NOT READY on one P3 finding, R12-1, no runtime defect) showed that its own brief's check (4) applied the status words to every added prose line and cited `scripts/gen_ad_ledger.py:126-131`, the drafting worktree's lines, while section 13 bound them to tracker and commit text (the patterns are at `:132-138` on the base `88e5c6dff` and the candidate); decision `s2ci5` found the same gap in the stem criterion of section 1 and section 13 and found that a round 13 makes Q-K1's round count false. v12 scopes both criteria to the tracker lines, the C3 message and the PR paragraph, names the three stems (`fix`, `clos`, `resolv`, the orchestrator's text rule, outside this repository), keeps round 12's brief as history with a v12 note after it, adds the round-13 brief, a v12 acceptance line, the v12 counts with the new offsets and section 16's v12 rows. Among the Q blocks only Q-K1 changes (one word: thirteen review rounds); Q-1, Q-18 and Q-K2 are byte-identical to v11's (`turn_diff.py` blob `f88d86493e10`, 912 lines; the test file blob `704fa054de2f`, 2,682 lines), Q-2 to Q-17c are v9's, base unchanged; F1, F2, the census, the campaign of record and the red-before stand; only F3 runs again, after the ledger pair is regenerated.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-23 -- contract v11, the round 11 repair (request `s2ci4`; decisions `s2ci1` and `s2ci3`: `Design: holds`, continue, a prose repair only, round 12 a short delta review of the v10-to-v11 prose diff): round 11 (GPT, a delta review of v10: NOT READY on three P3 findings in the contract's prose, no runtime defect) showed that the audit row for `_wire_bytes` claimed a `surrogatepass` encoding it does not use (R11-1), that five copies credited the Linux CI with CI-2, which the audit by reading found (R11-2), and that T71's `real` case would not pass on Windows but fails at its premise call, test line 2676 (R11-3); decision `s2ci3` adds E-1, the claim that ELOOP and ENAMETOOLONG reach the same handler on both platforms, now stated with its basis (a 300-character component measured on the orchestrator's Windows host; the rest by reading or not measured). Every claim about Windows or POSIX in sections 2g, 3, 6, 7, 11, 12 and 17 now names its basis: the CI run 51215996248, a stand-in, a measurement on the orchestrator's host, or reading. Q-K1 (one word: twelve review rounds) and Q-K2 (the last sentence of its `- **Portability.**` bullet) change, with sections 1 (header, `Kind`), 2g (the v11 paragraph), 3, 4, 6, 7, 8 (the round-12 brief), 10, 11, 12, 13, 15, 16 and 17; Q-1 and Q-18 are byte-identical to v10's (`turn_diff.py` blob `f88d86493e10`, 912 lines; the test file blob `704fa054de2f`, 2,682 lines), so the campaign of record, F1, F2, the census and the red-before stand; Q-2 to Q-17c are v9's; base unchanged; only F3 runs again, after the ledger pair is regenerated.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-23 -- contract v10, the post-CI repair (request `s2ci2`; decision `s2ci1`: `Design: holds`, continue, round 11 as a delta review; 2 findings): the Linux CI of PR #2225 (run 51215996248, shard 2, job 158194026756: `2 failed, 21268 passed`) failed `test_ad1200_repository_instruction_wire.py::test_native_unusable_workdir_preserves_existing_request[bad\x00path-False]` and `[bad\x00path-True]` at `turn_diff.py:591`: POSIX `os.path.realpath` raises `ValueError` for a NUL character, and `TurnDiffTracker.__init__` did not catch it (CI-1, P2, ordinary, a regression of slice 2); `_read_side` caught only `FileNotFoundError`, so on POSIX a target under a regular file (`NotADirectoryError`) became a tombstone and `RECORD_PROBLEM` where Windows reads it absent (CI-2, P3, ordinary, not a regression of a review round). The constructor now logs `root` and drops a root whose real path cannot be found (paths are then shown whole), and `_read_side` reads `NotADirectoryError` as absent (section 2g); T45 gains its `root` case (10), T46 holds ten labels, T70 and T71 are new, each with a `stand-in` case and a POSIX-only `real` case; M128 to M130 are new. Q-1 (four zero-context hunks, 11 lines added and 4 removed: 912 lines), Q-18 (three hunks, 75 added and 3 removed: 2,682 lines), Q-K1, Q-K2 and sections 1 (header), 2a, 2g (new), 3, 4, 6, 7, 8, 10, 11, 12, 13, 15, 16 and 17 change; Q-2 to Q-17c are v9's; base unchanged; 71 functions, 151 cases (on Windows 149 run and 2 skip), 130 mutants; the campaign of record is v9's plus the rerun section 7 (v10) lists.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v9, the round 9 repair (request `s2r11`; 2 findings: R9-1, reclassified P2, ordinary reach in a non-default setup, not a regression: with federation wired the router can select a peer's native-build result and hand on its `turn_diff` as the peer's masker left it; R9-2, P3, ordinary, a regression of v8's T67: T67 stays green with its one registration removed; brake decision `s2brake9` on #1535 comment 7969708721: `Design: holds`, decision continue, one router-only repair, then round 10 as a review of the whole candidate; the federation ingress itself is #2238): `_with_turn_diff` leaves the key out when the runtime's intent bus forwards to peers (`forwards_to_peers` not False), so a federation-wired runtime gets no turn diff, a local build's included, until #2238 lands (section 2f); property (e) is restated by provenance; T67 asserts its registration first (R9-2); T68 (2) and T69 (5) are new; five fake lines in the file's first 2,228 lines and one in T65 state the single-node answer; M126 and M127 are new. Q-17a, Q-18, Q-K1, Q-K2 and sections 1 (header), 2, 2f (new), 3, 4, 6, 7, 8, 10, 12, 13, 15 and 16 change; Q-1 is byte-identical to v8's (`turn_diff.py` blob `05c86140b5cb`), and Q-2 to Q-17, Q-17b and Q-17c are v8's; base unchanged; 69 functions, 146 cases, 127 mutants; the campaign of record is v8's module campaign plus the rerun section 7 lists.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v8, the round 8 repair (request `s2r10`; 3 findings, R8-1 to R8-3, each P3, ordinary reach, none in executable code; brake decision `s2brake8` on #1535 comment 7967728787: `Design: holds`, decision continue, one amendment, then round 9 as a delta review): the empty string, wherever it appears, is outside the property (R8-1; K stays 72 texts, the neutral map eleven places); the census of every place the module builds a string it hands out is in section 2e; twenty docstring lines of `turn_diff.py` (33-34, 389-396, 775-781, 801-803) state the property by provenance, name the status a K word in `_judged` and narrow `compared`'s None to the case where both sides were read (R8-2; each block keeps its line count, no executable line changes); T65's setup shows before the run that its two setup strings do not settle, empties the masker's record and checks after the run that the module asked for each (R8-3); T65's walk skips the empty string; T67 is new; four comment or docstring lines after test line 2,228 state the claims by provenance; no mutant is added. Q-1, Q-18, Q-K1, Q-K2 and sections 1 (header), 2, 2c, 2e, 3, 4, 6, 7, 8, 10, 12, 13, 15 and 16 change; base unchanged; 67 functions, 139 cases; the whole campaign runs again on the v8 blob and becomes the campaign of record.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v7, the round 7 repair (1 finding, R7-1, reclassified P3, tests and claims, ordinary reach, no exposure, not a regression; brake decision `s2brake7` on #1535 comment 7964044744: `Design: holds`, decision continue, the contract and the tests only, then round 8 as a delta review): the round-7 brief's property (c) is restated by provenance (section 2e): every string leaf the module hands out is in class A (built from private input: the output of a successful mask, settled, holding no registered form, within its bound) or in class K (an exhaustive list of 72 texts that depend on no data, never masked: `MASK_FAILED_TEXT`, `MASK_PROBLEM`, `_FAILED_RENDER`, each `_FAILED_PATHS[i]`, the status words `added`, `deleted`, `modified`, `withheld`); section 2c's reason for the exemption is restated; T65 (4) and T66 are appended to Q-18, each with an inline note that the K texts stay unmasked by decision `s2brake7`; M124 and M125 added. Q-1 is byte-identical to v6's (the module is round 7's, 905 lines), so the round-7 campaign stays the campaign of record and only M124 and M125 are new; the census block is unchanged (header `census turn_diff.py v6`, 91 rows). Only Q-18, Q-K1 and Q-K2 change against v6; base unchanged. R4-3, the log volume of a failing masker, the masker's substring masking inside known public text (AD-1337) and the wording of two docstrings are recorded for the wave's follow-up (sections 2e, 10, 12), not repaired.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v7b, T65's first-run repair (request `s2r9`): the v7 candidate's one run of the new file gave 136 passed and 2 failed, T65 `could-not` and `withheld`, at its status line in the router-fit lane: with the 79-character fallback text, the router's own fit keeps the text and leaves the last file out (6 files, a second problem), where T65 expected all seven (measured: the orchestrator's `diag-t65-lanes.txt`). T65's lane loop now expects, from that measurement, the shorter form in that lane for those two profiles (the first six statuses, `MASK_PROBLEM` then the left-out sentence) and asserts in each lane what the fit did to the text; every K assertion stays exact. Decision (b) of the request, taken: the docstrings of `_Comparison` and `compared` and the module docstring's exemption sentence now name the status word as handed out unmasked (comment text only: Q-1 differs from v7's in five lines, 33, 34, 753, 776 and 777, the module keeps 905 lines and no executable line or mutant anchor changes), so the follow-up item on their wording is dropped and the whole campaign is rerun on the new blob (section 7). Q-1, Q-18, sections 2e, 3, 4, 6, 7, 8, 10, 12, 13, 15 and 16 change; Q-K1 and Q-K2 do not; base unchanged; 66 functions, 138 cases.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v6, the round 6 repair (3 findings, R6-1 to R6-3; brake decision `s2brake6` on #1535 comment 7961421855: `Design: holds`, decision continue, then round 7 as a delta review): every mask is checked settled, not only a built string's last mask: `_Masking.__call__` runs its second pass after every successful pass and `bound` keeps only the length check, so a hash, a diff or a note that one more pass would change is withheld with `MASK_PROBLEM` (R6-1, section 2d; rule 1 now reads "every string handed out is masked last, and every mask is checked settled"); T44's two seam cases take a real masker that fails on one string only, so the field that string becomes is decided by the seam's flag alone, and the router case reaches the fit that adds the left-out note, asserting it exists first (R6-2); the claim that no real masker collapses 65 strings to one is removed and the measured fact recorded (R6-3). T44 (native-seam, router-seam), T59's double and T62 (case `only-entry`) revised, T63 (4) and T64 added; M77, M90 killers restated, M104 and M109 re-anchored, M119-M123 added (section 7's discrimination table). Census header `census turn_diff.py v6`, rows unchanged, one AST invariant added (section 2c rule 6). Only Q-1, Q-18, Q-K1, Q-K2 change against v5; base unchanged. R4-3 and the log volume of a failing masker are recorded for the wave's follow-up (sections 10, 12), not repaired.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v5, the round 5 repair (4 findings, R5-1 to R5-4; brake decision `s2brake5` on #1535 comment 7956915241: `Design: suspect`, the contract's own masking order, decision continue): rule 1 is restated as "build the string, mask it last" (section 2c): every string handed out ends with a masking step, a built path or text is masked again and checked within its bound and settled, and v4's statements that an ordinal or a shortened path needs no mask after it are removed; the display path is masked, shortened, masked again and checked, and `_unique` judges uniqueness on masked ordinal paths with a bounded search (R5-2); any change to a shown path flags its entry, a masking change with `MASKED_PATH_NOTE` (R5-3); a file whose first read raises stays tracked as a tombstone, withheld whatever later calls do (R5-1); `finish`'s fallback keeps `MASK_PROBLEM` (R5-4); a census of every construction site of `turn_diff.py` (section 2c) is a hard stop of the build, read by the orchestrator's AST script. T27, T44, T49 revised (inline notes), T52-T62 added; M35, M51, M66, M78, M79, M81, M83, M87, M88, M89 re-anchored, M97-M118 added. Only Q-1, Q-18, Q-K1, Q-K2 change against v4; base unchanged. R4-3 stays recorded, not repaired.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v4, the round 4 redesign (3 findings, R4-1 to R4-3; brake decision `s2brake4` on #1535 comment 7951567731: `Design: suspect`, redesign, the contract's first): the str-to-str mask callable at the module's seam is replaced by the masker's own protocol (`_TextMasker`, `mask_text` returning `MaskOutcome`), taken by `TurnDiffTracker.__init__` and `fit_handback` as `masker=`, and both adapters pass the masker as it is, so a failed masking pass makes the result incomplete (R4-1, section 2b); `_read_side` bounds the bytes it actually reads, so a file that grows after its stat is hashed whole and never kept (R4-2); R4-3 is recorded as the wave's follow-up, not repaired. T24, T27, T38, T43, T45, T50 take a masker double of the protocol (inline notes); T44 grows to 6 cases (two cross the real seams); T51 added; M7, M8, M14 re-anchored, M90-M96 added. Q-1, Q-9, Q-17a, Q-18, Q-K1, Q-K2 change against v3; base unchanged.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- contract v3, the round 3 repair (7 findings, R3-1 to R3-7; brake decision on #1535 comment 7948684748: design holds, continue): one rule per family, closed everywhere it applies, each with a site census and a test that also catches the next edge (section 2a): (1) the masking boundary: every log line carries a constant label and the exception's type name only (`_logged`), and a mask that raises makes the result incomplete (`_Masking`, `MASK_PROBLEM`); (2) path identity: every shown path of a turn is unique (`_unique`, a constant ordinal), and a shortened or renamed path flags its entry; (3) failed-call tracking: each target is recorded on its own; (4) every rendering ends with the masked coverage sentence, reserved before any cut or fit; (5) size: the comparison moves to a per-finish helper (`_Comparison`), the tracker has 13 direct methods. T1, T25, T26, T36, T37, T38, T44 revised (inline notes), T45-T50 added, M7, M32, M35, M51, M53, M66-M70, M72 re-anchored, M73-M89 added. Base moved to main `88e5c6dff` (nothing under `src/` or F1's tests changed). Only `turn_diff.py`, the new test file, this contract and the trackers change against v2.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22 -- after review round 2 (7 findings, R2-1 to R2-7): the build_generated event fits the turn diff into the room its own fields leave, measured on the actual event as the stream measures its largest frame (D2c, `fit_handback`, `_with_turn_diff`), text first; a shortened path keeps the start of its SHA-256; a raised call and an unreadable result mark their files failed; only a tracked call reaches the worker; every generated sentence is masked and a raising mask withholds; D1's example; T5, T26, T34 revised, T37-T44 and M50-M72 added, M2, M7, M15, M32, M33, M35, M40 re-anchored. Earlier the same day, after review round 1 (11 findings): base is main; a byte budget, path shortening and a text cut for the hand-back; every handed-out string masked; `str(path)` targets; any failed outcome withholds text; note_call and finish in worker threads with line limits; finish drops its bytes; one-sided notes; the read policy composed per phase; tracker failures are problems; the coverage sentence; the review-brief half of acceptance 5 recorded as not met; T1, T16 revised, T25-T36 and M32-M49 added, M1-M7, M22, M26 re-anchored.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. Expected values were derived by reading; the oracle and the mutation campaign run later, and a value that differs is a hard stop to the Architect. **Owning issue:** #1535 (slice S2 of two; S1 is the Apply Patch tool). Every commit body holds the line `Refs #1535.`
**Base:** main `88e5c6dffb65eca886855e0afd0d0a390555ca2b` (tree `98ecdcb71143`, the orjson swap, #2232; read-only checkout `G:\tmp\main-read-88e5c6dff`). `git diff --stat 46234b00 88e5c6dff -- src/ tests/ scripts/check_architecture_principles.py docs/development/architecture-baseline.yaml` gives only `tests/test_bf1008_c2_ci_workflows.py` and `tests/test_bf1037_s6_meteorjson.py`, neither in F1, so every `src/` line number and SEARCH anchor taken on the earlier base, main `46234b00118cc5664ec2ad9dad076087d4c44056` (the merge of S1, tree `89eb4f17dea9`, equal to the S1 head's; checkout `G:\tmp\pr-ad1332s1`), holds on this one. The tracker anchors (Q-K1, Q-K2) were taken again on `88e5c6dff` (section 15, round 3). S2's pull request targets main.
**Number:** AD-1332 is the issue's assigned number and S1 already carries it; this is slice S2 of the same AD, so no new number is needed (`ad_ceiling.py` not run).
**Kind:** one slice: one new module, six changed source files, one new test file, two trackers. No existing repository test is rewritten (v9 changes six lines of this slice's own new test file, section 2f; v10 changes three more of them and appends T70 and T71, section 2g). Diff Reviewer round 10 (GPT, a review of the whole v9 candidate, section 8), one gate, one PR; v10: the gate's Linux CI found CI-1, and the audit by reading that followed (section 2g, decision `s2ci1`) found CI-2; round 11 (a delta review of v10) found three wrong claims in v10's prose (R11-1 to R11-3), corrected in v11; round 12 (GPT, a delta review of v11's prose) found R12-1, a criterion of its own brief wider than section 13's, corrected in v12; and round 13 (GPT, a delta review of v12's prose, decision `s2ci5`) found R13-1, a criterion about the C3 message's structure, deleted in v13 (decision `s2ci7`); the slice's last review round precedes a new gate and the CI run on PR #2225. **Accepted slice limit (decision (b), unchanged):** R1-10, the review-brief half of acceptance line 5, is not met by S2 (D4, section 12).
**Text:** every hand-authored addition to this contract is ASCII. The tracker lines (Q-K1 and Q-K2 as applied), the commit text (the C3 message included) and the PR paragraphs of section 10 hold none of the three banned stems, `fix`, `clos` and `resolv`, matched case-insensitively (GitHub's issue-linking keywords matched as stems: the orchestrator's text rule for GitHub text, applied outside this repository by its `audit\scan_msg.py`; no file of this repository defines it), and none of the eleven status words of `scripts/gen_ad_ledger.py:132-138` (on the base `88e5c6dff`, the candidate and main `6aedfc6c8`). The contract's own prose and its code identifiers are outside both lists (v12, R12-1).

## 1. Problem and premises

Nothing records what a native build turn changed on disk: the hand-back is the file blocks parsed from the model's final text (`native_builder.py:201`), and the reviewer sees those blocks (`builder.py:3580-3581`), not the bytes the tools wrote. Acceptance line 5 of #1535: "The per-turn net diff after a sequence of `Edit File` and `Apply Patch` calls equals the actual workspace change, and is present in the review brief and the hand-back" (`Write File` too, decision 2).

| # | Premise (S1 head) | Consequence for S2 |
|---|---|---|
| P1 | `NativeBuilderHarness.run_build` builds one `AgenticLoop` and calls `loop.run` once (`native_builder.py:141`, `:170`); `run` runs one `_run_scoped` with no retry or resumed pass (`agentic_loop.py:1573-1659`). | A turn is one `run_build` = one `AgenticLoop.run`. |
| P2 | `AgenticLoop` holds 13 methods (`agentic_loop.py:1373-3029`) and `test_ad1324_srp_layout.py:79-80` caps it at 13; `test_ad1240_tool_result_delivery.py:1221-1226` counts functions, static and class methods and properties in `vars(AgenticLoop)` == 13. The AD-1152 golden pins its constructor keywords (`render_masking.py:47-53`). | No method and no keyword: the tracker is a data descriptor slot, as `secret_masker` is (`agentic_loop.py:1371`). |
| P3 | Every tool call runs through `_execute_one_tool` (`:2614`), at `raw_result = await self._executor.invoke(` (`:2764`), after the BF-965 offer check (`:2647-2653`) and the AD-1240 refusal (`:2678-2693`). | Two inline lines around that one call. |
| P4 | `write_file` and `edit_file` already expose a public effect-target path method taking `path` (`tools.py:1148-1150`, `:1242-1244`), relative to `tools._PROJECT_ROOT` (`<checkout>/src`, `:86`, `:252-255`); `apply_patch` paths are relative to `_PROJECT_ROOT.parent` (`apply_patch.py:347`), and `patch_engine.patch_paths` lists every header path, a move's destination among them (`apply_patch.py:196-204`). The engine's `FileChange` result exists only after the call (`:689-702`), too late for a baseline. | Targets come from each registered tool before the call: the existing method for the two old tools, a new public `ApplyPatchTool.effect_targets(params)`. |
| P5 | `write_file` and `edit_file` report no change of their own and `edit_file` reads and rewrites with `read_text`/`write_text` (`tools.py:1306`, `:1330`; `write_file` `:1200`), translating line endings; neither applies `read_file`'s policy (the S1 follow-up recorded on #1535). | The tracker reads the disk itself, under the read policy, and compares lines without their endings. |
| P6 | The build route that would pass a native build to `execute_approved_build` (and so to `CodeReviewAgent.review`, `builder.py:3572-3597`) is refused: `/approve` never executes (`routers/build.py:103-131`). `execute_approved_build`'s callers are `build_dispatcher.py:230` (the visiting builder's blocks), `build_pipeline.py:89` (a wrapper) and `routers/build.py:489` (`_execute_build`, from the cached-failure retry route only, `:201`, `:220`). | The review brief takes the diff through an optional keyword; no production caller passes it until the build lane replaces that refusal (recorded in section 11 and the DECISIONS entry). The live hand-back is `run_build`'s return, `BuilderAgent.act`'s result and the `build_generated` event (`routers/build.py:444-454`). |
| P7 | The episode record has no owner (absence A2). | Not in S2. |
| P8 | Guidance (issue item 3): S1 added `apply_patch` to `_HARNESS_TOOL_IDS_BUILD` (`native_builder.py:51`) and the sentence "Prefer one `apply_patch` call per logical change over many `edit_file` calls" (`:264-265`). | Nothing is left for item 3 in S2. |

## 2. Decisions

**D1, the unit and what changes count.** A turn is one `AgenticLoop.run` (P1); one `TurnDiffTracker` is built per `run_build` call. Before each `write_file`, `edit_file` or `apply_patch` call runs (`TRACKED_TOOL_IDS`; each id equals its `llm_function_name`, `tool_call.py:64-67`), the loop asks `tracker.tracks(name)` (a set test on the event loop; round 2, R2-5) and only then calls `tracker.note_call(name, arguments)` in a worker thread: the tracker asks the registered tool for the files the call names (`write_targets`, P4), and for each file not yet seen this turn records its bytes and SHA-256 as the baseline (absent counts as a baseline). After the call, `tracker.note_outcome(keys, raw_result)`: a result whose `error` is empty marks the call's files succeeded; a result with an error marks them failed, and so does a result that cannot be read, which is also a problem (round 2, R2-4). A call whose invocation raises (the loop converts any `Exception` into an error result, `agentic_loop.py:2899`) marks its files failed through `tracker.note_raised(keys)`, first in that branch (round 2, R2-3); the baseline stays the first touch. `asyncio.CancelledError` is not caught there and still propagates: a cancelled call is not marked, and needs no mark, because the cancellation leaves `run_build` before `finish`, so no hand-back exists for that turn. At the end of the run, `finish()` reads each tracked file again and compares:
- equal hashes (unchanged, changed and changed back, or absent both times): no entry;
- added, deleted, modified: one entry each; a move is a deletion and an addition (rename detection: considered, left for later);
- a file touched by two tools has one baseline, its first touch;
- a failed or rolled-back write: S1's undo restores the bytes, so the hashes are equal and there is no entry; a failed call that left a file changed (`PatchRestoreError`, a partial `edit_file`) shows its two hashes and `UNCOMMITTED_NOTE`, never text. **Round 1 (finding 4):** text needs at least one succeeded call naming the file and no failed one, in either order, because the bytes a failed call left stay in the final content whatever succeeded around it; the baseline stays the first touch. Trade-off accepted: a call that returns an error before it writes anything (a write rule refusing an `edit_file` path, `tools.py:1265-1277`; an `apply_patch` the engine refuses, "Nothing was written", `tools.py:1446`) also withholds the file's text for the turn; telling the two apart needs a hash around every failed call (considered, left for later). (Round 2, R2-7: an `edit_file` whose `old_text` is not found is not such a call: it returns no error and `replacements: 0`, `tools.py:1311-1313`, `:1331`, so it counts as a success and its file's text is shown; Edit File is not changed.) **Changed from `nextq2`'s "no baseline entry survives a write that did not commit":** dropping the entry would hide a real change the undo could not reverse; keeping the entry and showing hashes only keeps the diff equal to the disk without showing text the call did not commit.
- **Targets: each tool's own public method, not S1's engine result** (P4): the engine's result arrives after the write, and two of the three tools have no result to give. `apply_patch` gets `effect_targets(params)`; `write_file` and `edit_file` keep their code unchanged (issue: "Do not remove or change Edit File / Write File") and are asked through their existing effect-target path method.

**D2, the representation.** `TurnDiff` and `FileDiff` are frozen dataclasses (the neighbours: `apply_patch.FileChange`, `PresentedToolResult`), with `to_dict()` (JSON-safe, for the hand-back and the event) and `render()` (the text for the review prompt; `to_dict()["text"]`). Per file: `path` (relative to the work directory with `/`, or whole outside it), `status` (added, deleted, modified, withheld), `before_sha256`, `after_sha256`, `diff` (`difflib.unified_diff`, three lines of context, `a/` and `b/` names, `/dev/null` for an absent side), `notes`, `truncated`. Lines are compared without their endings (split on LF, one trailing CR dropped), so a CRLF file shows only its changed lines; a change of style (`line endings: crlf -> lf`), of BOM or of the last line break is a note, and a change only in per-line endings gets `the bytes differ only in line endings`. An added or deleted file notes a BOM, CRLF or mixed endings and a missing last line break (round 1, finding 7). A file that is not UTF-8 text, or over `MAX_TEXT_BYTES = 1_048_576` on either side (hashed in chunks, not kept), shows hashes only; the bytes actually read decide, the size `os.stat` reported only choosing a fast path (round 4, R4-2: a file another writer grows after the stat is read at most `MAX_TEXT_BYTES + 1` bytes at once, then hashed whole and not kept). Sorted by shown path. Bounds: `MAX_TRACKED_PATHS = 64` (more is a problem; `complete` false), `MAX_FILE_DIFF_CHARS = 8_000` (cut at a line boundary), `MAX_TOTAL_DIFF_CHARS = 24_000` (later files hashes only); every cut sets `truncated` and a note. `NOT_COVERED` (files changed only by `run_command` or another writer, which no tracked call named) closes every rendering as its last line, masked (finding 11: a tracked file another writer also changed is in the diff; round 3, rule 4: v2 opened the whole text with it, and the text-left-out and fallback forms lost it).

**D2a, the wire budget (round 1, finding 1).** The consumer is the HXI event stream: `ws_event_stream.py:38` (`MAX_STRING_CHARS = 65_536`), `:39` (`MAX_STRING_BYTES`, 256 KiB), `:32` (`MAX_FRAME_BYTES`, 256 KiB for the whole frame, measured as `json.dumps(..., ensure_ascii=False, separators=(",", ":"))` in UTF-8, `:217-229`), `:140-152` (`_bounded_string`), `:416-445` (one violation drops the whole event). Three bounds; each cut is made on text already masked, so it never splits a value the mask would catch, and every string a cut, a mark or a join then builds is masked again as its last step (rule 1 as v5 restates it, section 2c):
- `MAX_SHOWN_PATH_CHARS = 256`: a longer shown path keeps its first 116 and last 116 characters (the end keeps the file name) around `...[ID]...`, where ID is the first 16 hex digits of the SHA-256 of the whole shown path (masked, before the cut), and gets the note `path shortened from N characters`. **Round 2, R2-2:** two distinct files whose paths differ only in the part a cut drops would otherwise get identical entries when their contents are equal (round 1's claim that the hashes tell them apart was wrong for equal contents); ID keeps them apart (T40). **Round 3 (R3-4, R3-5; rule 2, section 2a):** ID alone does not make shown paths unique (a literal path can equal another's shortened form, two paths can differ only inside one secret, a mask that fails gives `MASK_FAILED_TEXT` for both), so `_assembled` checks the whole set (`_unique`) and gives each later duplicate an ordinal; a shortened or renamed path sets its entry's `truncated` flag, and `_bounded` keeps a flag already set. A shown path is at most 256 characters before its ordinal (` [#n]`, at most 6 more: `_ORDINAL_CHARS`). **v5 (R5-2, R5-3; section 2c):** the shortened path is masked again and checked (within 256 characters, settled), the ordinal path is masked and checked too and uniqueness is judged on those masked paths, and a path shown other than as its relative path, for any cause, flags its entry.
- `MAX_RENDER_CHARS = 30_000`: the whole text, its last line (the coverage sentence) and the cut marker included, is at most this; a longer body is cut at the last line break that leaves room for the line `[text cut at 30,000 characters]` and the coverage sentence (round 3, rule 4), and `to_dict()["truncated"]` is then true. It stays under the review prompt's 32,000 (D4). The text is made once, in `finish()` (`_assembled`), and kept on the `TurnDiff` (`text`, `text_cut`, `not_covered`), so a later fit can leave it out without making it again.
- `MAX_HANDBACK_BYTES = 98_304` (96 KiB): the UTF-8 JSON of `to_dict()`, measured as the event stream measures a frame: the bound of the harness's result and of the agent's. Over it, `finish()` applies `_fit`'s order (below) with the reason `the hand-back's 98,304-byte bound was reached`.
- **`_fit`'s order (round 2, R2-1), the text first:** the diff as it is; then its text replaced by `[text left out: REASON]` and, as its last line, the coverage sentence (round 3, rule 4; its bytes are inside every measure) (the entries keep their diffs, which the text only repeats); then the last file that still has a diff loses it (note `diff left out: REASON`, `truncated`), one file at a time; then the last file is left out, one at a time, with the problem `N changed file(s) left out: REASON` (`complete` false), down to no file. Every form after the first sets `truncated`; every added sentence is masked.

**D2c, the event budget, by construction (round 2, R2-1; P1, a regression of round 1's repair).** Round 1 budgeted the dict alone; the `build_generated` event already holds the build's own fields, so the real ingress took the event without `turn_diff` at 238,423 bytes and dropped the whole 285,710-byte event with it (`wire_json_too_large`, `ws_event_stream.py:416-445`). A constant allowance for the other fields cannot hold: `file_changes` and `llm_output` carry whole contents, unbounded (`routers/build.py:449-451`). So the room is measured on the actual event, at the one place the event is built:
- `routers/build.py` gains `_stream_frame_bytes(data)`: the stream's public `detach_json_value` (its string, node, depth and container bounds, `ws_event_stream.py:156-214`) and its frame measure (`_json_text`: compact JSON, `ensure_ascii=False`, UTF-8, `:217-229`) of the largest frame it can publish for the event: the longest float timestamp (`sys.float_info.max`, 23 characters) and the largest stream position (32 hex digits, `2**63 - 1`), as `_finalize_frame` builds one (`:240-279`). Ingress measures the same frame without its stream position (`:530-535`), so a frame within `MAX_FRAME_BYTES` passes both. None when the detach refuses the data.
- `_with_turn_diff(result_data, rt, payload)` wraps the emit: no key in the result, the payload as is (no measure for any other build); v9 (R9-1, section 2f): the key in the result and the runtime's intent bus forwarding to peers (`rt.intent_bus.forwards_to_peers` anything but False), the payload as is, with one constant debug line; the event refused without the key, the payload as is (the stream drops it as before S2: S2 adds nothing); else `fit_handback(turn_diff, MAX_FRAME_BYTES - base - len(',"turn_diff":'), reason=..., masker=...)` (round 4: the runtime's masker as it is, section 2b). The room is exact: a key added to a non-empty JSON object adds `,"turn_diff":` and its value's bytes. `fit_handback` (in `turn_diff.py`) returns the same dict when it fits, else rebuilds the `TurnDiff` from it and applies `_fit` with the reason `the build_generated event's 262,144-byte frame bound was reached`, masking each added sentence with the runtime's masker (`secret_masker_of(rt)`; `finalize.py:1021` builds it); None when nothing fits or the value is not a hand-back. Then the whole event with the key is measured again with the stream's own measure, and the key is left out (a warning) when that fails, which only the node or detach bounds can make happen. So the key never turns a deliverable event into a dropped one, whatever the event's other fields hold; T37 proves it against the real `_prepare_ingress` and `_finalize_frame` with an event whose own fields fill all but a few KB of the frame (estimated by reading: about 4.5 KB).

**Every path that carries `turn_diff` (whole-`src/` search, section 5 item 11).** `run_build`'s return and `BuilderAgent.act`'s result: in process, bounded at `MAX_HANDBACK_BYTES`; the `build_code` intent `_run_build` sends is not targeted (`routers/build.py:383-398`), so the broadcast runs the local builder's handler in process (`intent.py:1416-1430`). *v9 (R9-1): that is not the whole path. With a federation handler wired (`startup/fleet_organization.py:348`, only when federation is enabled, `config.py:2488` default False), the same broadcast forwards the intent and appends each peer's result (`intent.py:1518-1524`), and `_run_build` selects the first successful result, which may be a peer's (`routers/build.py:459-465`); its `turn_diff` was made under the peer's masker. Section 2f's gate leaves the key out of the event whenever the bus forwards to peers; the ingress itself is #2238.* A reply that crosses NATS (a targeted `send`, `intent.py:1256`) is budgeted by BF-805 against the wire's limit (`intent.py:2264-2292`: an answer over it becomes an error reply, not a lost one) and encodes with `ensure_ascii=True` (`intent.py:2185`), where a non-ASCII character takes up to 12 bytes: the turn diff can add up to about three times 98,304 bytes to such a reply (considered, left for later: no path sends a native build's result across NATS today). The `build_generated` event: D2c. The review prompt: unaffected; it takes text only through `turn_diff_text`, bounded at 32,000 characters by the reviewer (D4), and no production call passes it.
Every string in `to_dict()` is then within the stream's bounds: a diff at most 8,000 characters, the text at most 30,000 and its marker, a path at most 256, notes and problems are set sentences with counts (no path). A path holding a lone surrogate would fail the byte measure; `finish()` then returns only the problem `the turn diff could not be built` (considered, left for later).

**D2b, the work limit (round 1, finding 5).** `note_call` (the first-touch reads and hashes) and `finish` (the reads, hashes and `difflib`) run in a worker thread through `asyncio.to_thread`; only a call of a tracked tool is handed over, after `tracks` (a set test on the loop; round 2, R2-5: round 1's repair handed every call over, 24 worker jobs for 24 `read_file` calls), so a turn without a write tool submits no job and does not depend on the worker pool (T5, T42); the repository's way for blocking file work in this package (`tools.py:694`, the listing; `ReadFloor` may be asked from a worker thread, `file_access.py:675-676`). The harness waits for each, so the turn's order is unchanged; no write tool of the build is parallel (`native_builder.py:103-105`), so two calls never touch the tracker at once. Thread time is bounded too: `MAX_DIFF_LINES = 10_000` lines on either side of one file and `MAX_TURN_DIFF_LINES = 40_000` lines compared in one turn (both sides counted, in the order the files were first touched); past either a file shows hashes only with a named note. Basis: review round 1 measured 6.284 s in `finish()` for one 540,000-byte file of 60,000 lines drawn from 100 distinct values (`G:\tmp\review-ad1332s2\probe_resource_cost.py`), `difflib`'s cost growing with the product of the two sides; 10,000 lines on a side is a sixth of that per side. The Builder measures the bound (section 8, step B5); the extrapolated cost is not a measurement. **Proof against the disk:** T1 runs the real loop, executor and the three real tools on a checkout under `tmp_path`, asserts the bytes on disk, and compares each entry with literal expected diffs and with SHA-256 of the bytes read back by the test.

**D3, what content may enter the diff (data exposure).** Applied at **snapshot time**, so a refused path's bytes are never read:
- a file is read only when `read_file`'s read policy admits it (`file_access.ReadFloor(runtime).permits`, `file_access.py:671-696`), asked before the first read and again before the last. `ReadFloor` reads the roots when it is built (`:678-683`), so the policy is **composed again for each phase** (once per `note_call` that records a baseline, once at `finish()`; round 1, finding 8), and a change of `read_roots` during the turn applies at the end. A refusal makes the entry `withheld` with `WITHHELD_NOTE` and no hash, and is not a problem; a policy that cannot be composed or raises when asked withholds the path too **and** records `POLICY_PROBLEM` (`complete` false; finding 9). This covers the S1 follow-up: `edit_file` can change a file under the data directory, and the diff still shows nothing of it (T3).
- text is shown only for a file a succeeded call named and no failed call named (D1). Each of the three tools commits only after its three write rules let the path through (`tools.py:1167-1180`, `:1265-1277`, `ApplyPatchTool._write_rule_refusal` `:1374-1396`), so a path those rules refuse never shows text, and S2 adds **no new caller of the three rules** (the rule-caller censuses, `test_ad1344...py:732`, `test_bf943...py:59`, `test_bf911...py:948`, stay as they are). A readable file that a refused call named holds its baseline bytes in memory until the run ends and is then dropped or shown as hashes only; those are bytes `read_file` would return.
- **every handed-out string is masked** (round 1, finding 2; v7, section 2e: every string built from private input, class A, while the class K texts, the failure texts and the four status words, are handed out as they are; v8: the empty string, which holds no character, is outside the property; v9: of a hand-back this runtime's own `finish` built under its own masker, the only kind the router hands on, property (e), section 2f): each entry's shown path, hashes (v5), diff and notes, and the problems, with the run's `SecretMasker` (`loop.secret_masker`, handed to the tracker as it is: the tracker calls its `mask_text` and reads the whole `MaskOutcome`, `secret_masking.py:83-89`, `:448-458`; round 4, section 2b), inside `finish()`, as the last step of making each string, and before the cut as well for a string that is shortened or cut (v5, section 2c; v4 said "before any shortening or cut" only, the order R5-2 traced), and the absolute paths stay in the tracker's private entries (T4, T27). **Round 2, R2-6:** round 1 masked the diff and the diff's own notes only; the notes of every early return (`WITHHELD_NOTE`, `UNCOMMITTED_NOTE`, the size, encoding and line notes, the path note) and the sentences the bounds add after the masking pass (`_bounded`, `_fit`, the text's marker) were not. Now each entry's strings pass the masking at one point (`_Comparison.compared`, whichever way `_judged` returned); `_bounded`, `_assembled` and `_fit` take the masking and apply it to every sentence they add; the coverage sentence is masked and kept on the `TurnDiff`; the whole body is masked again as one string before its cut, so its frame words are masked too, and the text is masked once more as its last step, with the coverage sentence, and checked (`_rendered`, v5); `finish()`'s own fallback masks its problem; `fit_handback` masks what it adds with the masker its caller passes. A mask that raises gives `MASK_FAILED_TEXT` in place of the string, so nothing the mask could not judge leaves (T43, T44); since round 4 a pass the masker reports failed (`MaskOutcome.failed`) does the same (section 2b). **Round 3 (R3-1, R3-7; rule 1, section 2a):** the masking is one `_Masking` object per `finish` and per `fit_handback`, carried through `_bounded`, `_assembled` and `_fit`; a mask that raises also sets its `failed` flag, so the result gains `MASK_PROBLEM` and is incomplete (v2 returned it complete); and no log line carries a path, content or an exception's text (`_logged`). `mask_text` runs in `finish()`'s worker thread: the registry it reads is thread-safe (`:333-354`), its pattern table is published in one assignment (`:537`), and on any failure it returns `MASKING_FAILED_TEXT` (`:456-458`).
- a tracker failure that is not a refusal (targets that raise, one target that cannot be recorded, a result object that cannot be read, a policy that cannot be composed or asked, a file that cannot be compared, a mask that raises or reports a failed pass) is a problem, so `complete` is false (finding 9; round 3, R3-3 and R3-7; round 4, R4-1).
- `finish()` clears every recorded baseline in a `finally`, so no byte it read outlives the call (finding 6, T32).

**D4, delivery and consumers.**
- `AgenticLoop`: class attribute `turn_diff = TurnDiffSlot()` (default None; anything but a `TurnDiffTracker` raises `TypeError`); `_execute_one_tool` gains `diff_call = None` before its `try` (Q-3a), `tracked = ... .tracks(name)` and `diff_call = await asyncio.to_thread(...note_call, ...) if tracked else None` before the invoke (only when a tracker is armed and the tool is tracked: every loop but the native build's, and every other call, skips the worker), `...note_outcome(diff_call, raw_result)` after it (no I/O, on the loop), and `...note_raised(diff_call)` first in its `except Exception` branch (Q-5a). The new code is in the existing method's body and the tracker's methods. No method, no keyword; `AgenticResult` is unchanged (its `asdict` is pinned by goldens, `agentic_loop.py:1048-1052`).
- `NativeBuilderHarness.run_build`: builds the tracker after the two existing slot assignments, runs `finish()` through `asyncio.to_thread`, and returns `"turn_diff": TurnDiff.to_dict()` **only when the turn called one of the three tools** (`tracker.touched`), so every other turn returns the four keys `test_ad1205_fault_paths.py:1009` pins, and the AD-1152 and AD-1200 result goldens (no tracked call) are unchanged.
- `BuilderAgent.perceive` copies `turn_diff` into `_transporter_result` when present; `act`'s transporter branch copies it into `result_dict` when present.
- `routers/build.py` `_run_build`: the `build_generated` payload gains `turn_diff` when the agent's result has it (the hand-back to the Captain; the payload already carries `file_changes` with whole contents, `:449`), fitted to what the event leaves of the frame (D2c); v9 (R9-1): only when the runtime's intent bus does not forward to peers (section 2f), so a federation-wired runtime's event carries no `turn_diff`, a local build's included, until #2238 lands.
- `CodeReviewAgent.review(..., *, turn_diff_text: str = "")`: a non-empty text adds `## Net change on disk this turn` before the final instruction, cut at `REVIEW_TURN_DIFF_MAX_CHARS = 32_000` (about 8,000 tokens) with a marker. The default leaves the prompt byte-identical (T9), so `builder.py:3580` and every test double keep working. `execute_approved_build` is not changed (P6): it would gain a parameter no caller can fill today.
- **Acceptance 5, the review-brief half: not met by S2 (round 1, finding 10; decision (b)).** The one review call is `execute_approved_build`'s step 4c (`builder.py:3575-3598`), which runs only after `/approve`, and `/approve` refuses every build (`routers/build.py:103-131`); a native build's result goes `run_build` -> `BuilderAgent.act` -> `_run_build` -> `build_generated` -> the HXI proposal (`useStore.ts:3875-3891`), with no reviewer between. Meeting the half in S2 would add a new review stage at `_run_build`: one more standard-tier LLM call on every native build before the Captain sees it, a verdict field the HXI does not read, and a second review of the same change once the build lane's approve path runs step 4c. That is the build lane's design (AD-1336 child 5), not this slice's. So S2 meets the hand-back half and gives the review half its API (`turn_diff_text`); the review-brief half stays a named item under #1535 (section 12 has the wording), and no text in this contract, the trackers or the PR body says acceptance line 5 is met.
- Offload: inline within D2a's byte budget. AD-1240's `store_tool_result` is tied to tool-result delivery (`nextq2`, read on main `feba719de`; not re-read here); left for later.

**D5, guidance (issue item 3).** Nothing left (P8).

**D6, not in S2.** The episode record (A2); `run_command` writes (stated in `NOT_COVERED`); the work-item route's loop (`agentic_dispatch.py:4428`, writes only by grant; not armed); a merge or three-way tool; committing to git; any change to Write or Edit File behaviour; S3 (strict broker, one patch with many targets).

**Rejected heavier designs (one line each).** Deltas from the tools, as Codex does: two of three tools report none. `git diff` against HEAD: the checkout may already be dirty, untracked files are missed, and the baseline is the turn's start, not HEAD. A field on `AgenticResult`: its `asdict` is pinned by goldens. A new loop method: the loop is at its 13-method cap. Re-running the three write rules in the tracker: three new callers in three censuses, when each tool's own success already proves its rules passed. An out-of-line artifact for the hand-back (round 1's other option): a store, a reference and a reader the HXI lacks, when the room the event leaves can be measured and the diff fitted into it (D2c). A public "does this event fit" function in `ws_event_stream.py` (round 2): an edit to the shared wire module, when its public `detach_json_value` and its frame's JSON form give the same measure; a test pins the two equal (T37). A constant allowance for the event's other fields (round 1's design): cannot hold, they are unbounded.

## 2a. Round 3: one rule per family (brake decision, #1535 comment 7948684748)

**v4:** section 2b re-decides rule 1's seam (the masker's own protocol, no adapter); rule 1's other requirements and rules 2 to 5 stand as written here.

Each rule names its findings, what it requires everywhere it applies, the census of its sites, its test (built to fail on the next site too) and its mutants. R1-10 stays the accepted slice limit exactly as recorded (decision (b); D4, section 12).

**Rule 1, the masking boundary (R3-1, P1; R3-7).** Nothing from a path, file content or an exception's message leaves `turn_diff.py` unmasked, logs included. **v5:** section 2c restates the order (build the string, mask it last) and holds every construction site in a census.
- Logs: every failure is logged through `_logged(operation, exc)`: a constant operation label and `type(exc).__name__`, at WARNING; never `exc_info`, never the exception's text. `_logged` holds the module's one logger call.
- A mask that raises: `_Masking.__call__` returns `MASK_FAILED_TEXT` (the withheld text, unchanged), logs `mask` and sets `failed`; `_Masking.problems` then adds `MASK_PROBLEM` to the problems `_assembled` returns and to every form `_fit` measures, so the result of `finish` and of `fit_handback` is incomplete. `MASK_PROBLEM` is not masked, as no constant of a failed masking is (`MASK_FAILED_TEXT`, and since v5 `_FAILED_RENDER` and `_FAILED_PATHS`): constants that report the mask's own failure and hold no path, content or exception text.
- Census of every logger call the slice adds, in all seven source files (Grep `logger\.|logging\.|exc_info|print\(|warnings\.|traceback` over the v2 contract, which holds every added line):

| v2 site (v2 contract line) | v2 call | v3 |
|---|---|---|
| `_masked_with` (607) | warning, `exc_info=True` | `_Masking.__call__`: `_logged("mask", exc)` |
| `note_call` (750) | warning naming `tool_id`, `exc_info=True` | two sites: `_logged("targets", exc)` (the lookup) and `_logged("record", exc)` (one target, rule 3) |
| `note_outcome` (761) | warning, `exc_info=True` | `_logged("outcome", exc)` |
| `finish` (788) | warning, `exc_info=True` | `_logged("finish", exc)` |
| `_finished` (803) | warning, `exc_info=True` | `_logged("compare", exc)` |
| `_policy` (830) | warning, `exc_info=True` | `_logged("policy", exc)` |
| `_permitted` (841) | warning, `exc_info=True` | `_logged("policy check", exc)` |
| `fit_handback` (977) | warning, `exc_info=True` | `_logged("fit", exc)` |
| `TurnDiffTracker.__init__` (v10, CI-1; no site in v2 to v9) | none: an unguarded `os.path.realpath(display_root)` that raised out of the constructor | `_logged("root", exc)`, the root dropped (section 2g) |
| `routers/build.py` `_with_turn_diff` (1456, 1461) | two warnings, constant text, no argument | unchanged: no exception, no path |
| `routers/build.py` base `:457` (v2 contract 1494, 1501) | `"Build pipeline failed: %s", e, exc_info=True` | **not new in S2**: base text (main `88e5c6dff`, `routers/build.py:457`), carried as context by Q-17c's SEARCH and REPLACE and not changed. The new code cannot feed it an exception: `_with_turn_diff` calls only `_stream_frame_bytes` (catches every `Exception`), `secret_masker_of` (`getattr` with a default, then `isinstance`, `secret_masking.py:206-213`) and `fit_handback` (catches every `Exception`) |
| `agentic_loop.py`, `native_builder.py`, `tools.py`, `builder.py`, `code_reviewer.py` | none (Q-2 to Q-16 hold no logger call) | none |

So `turn_diff.py` holds nine `_logged` sites (v10: ten, the constructor's `root` site added, section 2g) and one logger call, and no other source file changes in v3. The loop's `except Exception as exc` branch (Q-5a) can receive from the new lines only the worker pool's own exception (`asyncio.to_thread` refusing, T42), since `note_call` never raises; that branch's handling is base code.
- Tests: T45 (9 cases, one per label; v10: 10, the `root` case building its tracker inside a `monkeypatch.context()` that makes `os.path.realpath` raise for the constructor only): each failure path raises a `PermissionError` whose text names a file holding the registered value; the step is logged with its label and `PermissionError`, and no record's message, arguments or `exc_info`, and no formatted log text, holds the value. T46: the census as a scan that fails on the next site too: `turn_diff.py` holds no `exc_info`, one logger call (in `_logged`: a constant format, `operation`, `type(exc).__name__`, no keyword), every `_logged` call passes a string literal and `exc`, and the labels are exactly T45's nine (v10: ten); the router's `_stream_frame_bytes` and `_with_turn_diff` log constants only. T44 (3 cases) asserts `complete is False` and `MASK_PROBLEM` for a mask that raises on every string, on the text alone (inside `_assembled`), and inside `fit_handback`. v10: T70 (2) proves the constructor's site on a work directory POSIX rejects.
- Mutants: M72, M73 to M79; v10: M128, M129.

**Rule 2, path identity (R3-4, R3-5).** Every shown path of a turn is unique by construction, and any change to a shown path flags its entry.
- `_assembled` passes the files through `_unique` first: the whole set of shown paths, literal and shortened alike, is checked, and each later entry whose path an earlier one shows gets ` [#n]` (n from 2, the first that no entry shows), `RENAMED_NOTE` and `truncated`. **v5 (R5-2):** each ordinal path is built, masked as its last step and checked (`_Masking` with the bound `MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS`), uniqueness is judged on those masked paths, and the search stops after `MAX_TRACKED_PATHS + 1` attempts, the entry then taking the first free constant of `_FAILED_PATHS` with `MASK_PROBLEM`. v3 and v4 said the ordinal needed no mask; that was false (a registered value can be the whole built path), and this text replaces it. Entries keep the order of their shown paths before any ordinal (`_finished` sorts; `_unique` does not sort again).
- `_Comparison.compared` sets `truncated` when the shown path differs from the relative path, whatever the cause: the mask, the cut or both (v5, R5-3; a masking change also adds `MASKED_PATH_NOTE`); `_bounded` starts from `entry.truncated`, never from `False`.
- Census of where a shown path is made or changed: `_shown` (relative, or whole outside the work directory), the mask before the cut, `_shortened` and the mask after it (all in `compared`), the ordinal and its mask (`_unique`). `_fit` and `fit_handback` never change a path; `_from_dict` keeps it. Section 2c lists each site.
- Tests: T47 (2 cases): a 560-character path beside a literal 256-character path whose name is the first one's shortened form gives two shown paths (`S`, `S [#2]`), both `truncated`; `_unique` on `p.txt`, `p.txt`, `p.txt [#2]` gives `p.txt`, `p.txt [#3]`, `p.txt [#2]`. T48: one long path and no other cut: the entry, the dict and `TurnDiff.truncated` are true and the text is whole. T40 stays as it is. v5: T55 to T59 (R5-2) and T61 with T27's flag line (R5-3), section 2c.
- Mutants: M80, M81, M82, M89; v5: M101 to M106.

**Rule 3, failed-call tracking (R3-3).** `note_call` records each target on its own: a target whose recording raises is logged (`record`), makes the result incomplete (`RECORD_PROBLEM`), and the other targets' keys still come back, so the call's outcome marks them. **v5 (R5-1):** a target whose key can be computed but whose first read raises stays tracked as a tombstone, `_Entry(path, _UNRECORDED)`: its key comes back, no later call replaces it, it counts toward `MAX_TRACKED_PATHS`, and `_judged` withholds it (`UNRECORDED_NOTE`, no hash, no text) whatever its outcomes were, so a later call that reads it cannot authorize its text. A target whose key cannot be computed (`os.path.realpath` raised) is a problem only; the same target gives the same failure on every call, so a later call does not track it either. `None` only when the target lookup raised, or when the call named targets and no key could be computed (an empty target list gives `()`, as in v2).
- Census of the outcome path: `note_call` -> the loop's `diff_call` (Q-4) -> `note_outcome` (Q-5) or `note_raised` (Q-5a) -> `_mark`. The only place a key could be lost is `note_call`'s return, now per target; v5: and the only place an outcome could be lost across calls is a first read that raised, now a tombstone.
- Test: T49 (v5): an edit succeeds for `a.txt`; a failed patch names a target whose key cannot be computed, an unreadable `b.txt` and `a.txt`: its keys are `b.txt`'s and `a.txt`'s, so `a.txt` shows hashes and `UNCOMMITTED_NOTE`, no text, and `b.txt` is withheld with `UNRECORDED_NOTE`; a call naming only the keyless target returns None, one naming only `b.txt` returns `b.txt`'s key; one `RECORD_PROBLEM`, not complete. v5: T52, T53 (win32) and T54.
- Mutants: M83, M84; v5: M97 to M100; v10: M130 (CI-2, section 2g: a target under a regular file is absent on both platforms, not a tombstone; T71).

**Rule 4, fit and rendering (R3-6).** Every rendering ends with the masked coverage sentence as its last line, its characters or bytes reserved before any cut or fit. Census of every place a `text` is made: `_assembled` (one return: the whole or the cut text; the cut leaves room for the marker and the sentence, so the text is at most `MAX_RENDER_CHARS`), `_fit` (one `text`: the left-out form, measured with the sentence), `finish`'s fallback, `_from_dict` (keeps the hand-back's text as it is). R2-1 and T25 still fit: every measure includes the sentence. **v5:** the first three join the sentence in one place, `_rendered`, which masks the whole text last and checks that it still ends with the sentence; when that last mask fails, the text is `_FAILED_RENDER` and the sentence `MASK_FAILED_TEXT` (as v4's every-string case already rendered), with `MASK_PROBLEM`.
- Tests: T50 (6 cases: whole, cut, text left out, files left out, the fallback, the carrier's fit), with a mask that changes the sentence. T1, T25, T26, T36, T37 and T38 are updated with inline notes (they pinned the sentence-free text or marker, which was the defect; none is deleted); T25 is rerun with the oracle.
- Mutants: M32, M51, M85 to M88; v5: M108 (the end check of `_rendered`).

**Rule 5, size (R3-2).** The comparison moves into `_Comparison`, a private helper built per `finish` with the display root, the masking, the snapshot under that phase's policy and the turn's line budget: `compared`, `_shown`, `_judged`. The tracker keeps first-touch recording, the outcome state and the baselines' lifetime. Direct methods (`check_architecture_principles.py:558-564` counts the `FunctionDef` and `AsyncFunctionDef` children of a class body; the limit is `SRP_MAX_DIRECT_METHODS = 15`, `:188`): `TurnDiffTracker` **13** (`__init__`, `touched`, `tracks`, `note_call`, `note_outcome`, `note_raised`, `_mark`, `finish`, `_finished`, `_problem`, `_policy`, `_permitted`, `_snapshot`), `_Comparison` **4**, `_Masking` 3, `TurnDiffSlot` 3, `TurnDiff` 4, `FileDiff` 1; every class far under the 500-line trigger. The public surface is unchanged: `tracks`, `note_call`, `note_outcome`, `note_raised`, `finish`, `fit_handback` (and `touched`, `TurnDiffSlot`, `write_targets`, the two dataclasses). Check: F2 clean. No mutant (F2 is the check).

## 2b. Round 4: the redesign of rule 1's seam (brake decision `s2brake4`, 2026-12-22, #1535 comment 7951567731)

**The replaced choice.** v1 to v3 typed the masking seam as a bare `Callable[[str], str]` (the `mask=` keyword of `TurnDiffTracker.__init__` and `fit_handback`, and `_Masking.__init__`; round-4 candidate `turn_diff.py:342`, `:495`, `:779`), so a failed masking pass could reach the module only as an exception. The production masker reports a failed pass in its answer instead (`MaskOutcome.failed`, `secret_masking.py:83-89`; `mask_text` returns `MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)` on any failure, `:452-458`), and both adapters dropped that flag (`masker.mask_text(text).text`, candidate `native_builder.py:182`, `routers/build.py:397`). R3-7 and R4-1 are two edges of this one choice: R3-7's repair modelled the failure with a fake that raises, which production never does. **Decision (`Design: suspect`):** redesign, carrying R4-2 into the rebuilt candidate. It is the contract's first redesign (v2 and v3 were repairs after continue decisions); it reverses no recorded Captain decision and meets no Captain condition (the masking control gets stronger; only this slice's files change). A later NOT READY needs a new brake decision, and a redesign is then no longer an option for this contract.

**Rule 1, the seam re-decided:** the module takes the masker's outcome protocol; no adapter translates it.
- `_TextMasker` (a `typing.Protocol`: `mask_text(self, text: str) -> MaskOutcome`; `MaskOutcome` imported under `TYPE_CHECKING` only, as `render_masking.py:36-38` imports `SecretMasker`) types `masker` on `TurnDiffTracker.__init__` and on `fit_handback`; the keyword `mask=` is gone.
- `_Masking.__call__` calls `masker.mask_text(text)`. A pass the masker reports failed raises `_FailedMaskPass` inside the same `try`, so it takes the branch a masker that raises takes (kept, so R3-7's raising cases stay covered): `failed` is set, `_logged("mask", exc)` logs the step (the type name `_FailedMaskPass` or the raised one's), and `MASK_FAILED_TEXT` replaces the string; `MASK_PROBLEM` then makes the result incomplete. Otherwise it returns `outcome.text`. One branch keeps rule 1's census as it was: nine `_logged` sites, one logger call (T46 unchanged).
- Both adapters pass the masker as it is: `masker=loop.secret_masker` (Q-9; the local `masker` and its lambda are gone) and `masker=masker`, the value of `secret_masker_of(rt)` (Q-17a).
- Census of the seam (Grep on the round-4 candidate `G:\tmp\bld-ad1332s2r4`): `TurnDiffTracker(` in `src/`: `native_builder.py:178` only; `fit_handback(` in `src/`: `routers/build.py:393` only (and its definition); `mask=` in `src/`: the two adapter lines (`native_builder.py:182`, `routers/build.py:397`), both replaced; in `tests/`: the new test file only (20 lines), every one replaced by `masker=` with a double of the protocol. `mask_text(...).text` elsewhere in `src/`: `render_masking.py:176` only, an identity test of a call id (a failed pass returns `MASKING_FAILED_TEXT`, which is not the id, so the id is left out): not this seam. Readers of `MaskOutcome.failed` the seam now matches: `render_masking.py:92`, `:130`; `mcp_bridge/client.py:46`, `:75`.
- Tests: every test that passed `mask=` takes `_FakeMasker` (its `mask_text` returns a `MaskOutcome`, as `SecretMasker`'s does) or a real `SecretMasker`; T44 grows to six cases: (a) `native-seam`, a real `SecretMasker` whose credential-store file is not JSON, through the native build's construction of its tracker: `complete` false, `MASK_PROBLEM` among the problems; (b) `router-seam`, the same masker through `_with_turn_diff`'s fit: the fitted hand-back carries `MASK_PROBLEM`; (c) `failed-outcome`, a double that reports a failed pass without raising; (d) `every-string`, `text-only`, `fit-handback`, the raising cases of R3-7, kept. Mutants M90 (the `outcome.failed` check dropped), M91 and M92 (an adapter that drops the flag restored in each adapter, each killed by its own seam case).

**R4-2, the bounded read (ordinary reach, outside the five families, repaired here).** `_read_side` keeps `os.stat`'s size as a fast path only: a file the stat reports within `MAX_TEXT_BYTES` is read with `handle.read(MAX_TEXT_BYTES + 1)`; when more than `MAX_TEXT_BYTES` came back (the file grew after the stat), the bytes are not kept, the rest is hashed in `_CHUNK` pieces and `_Side("present", digest, None)` is returned. No `read()` without a size remains. Test T51 (a stale `os.stat` and a read spy; the case the decision listed as T44 (e), a test of its own because it is no masking case). Mutants M93 (the read unbounded), M94 (the limit check on the bytes read removed), M95 (the first piece left out of the hash), M96 (the chunk loop removed); M14 re-anchored on the fast path.

**R4-3, recorded, not repaired (the wave's follow-up item).** Reach: injected only (it needs a 20-digit stream sequence together with the largest timestamp the tests use; no ordinary route to that state was shown); not a regression; size medium. `_stream_frame_bytes` measures the largest frame at `sequence = 2**63 - 1` (`routers/build.py`, Q-17a), and `_finalize_frame` accepts any larger non-negative sequence while the hub's counter is an unbounded integer. Smallest repair: measure the largest frame from the sequence width the consumer actually accepts, either a documented bound `_finalize_frame` enforces (it refuses `seq > 2**63 - 1`) or a margin of digits in `_stream_frame_bytes`, with a test at `2**63` and at `10**20`. No code change for it in S2; it goes in the round-5 brief and in the progress comment on #1535 (section 12).

**Every finding of rounds 1 to 5 and its state in v5** (repairs confirmed by the next round's review unless said otherwise):

| Finding | Subject | State |
|---|---|---|
| R1-1 | the hand-back event dropped whole (wire bounds) | repaired (D2a); its regression R2-1 repaired |
| R1-2 | secrets in paths and the rendered text | repaired (D3) |
| R1-3 | a successful write left out of a complete diff (`str(path)` targets) | repaired (D1, T28) |
| R1-4 | an earlier success authorizing a later failed write's text | repaired (D1, T29) |
| R1-5 | the comparison blocking the event loop | repaired (D2b, T30, T31) |
| R1-6 | `finish` keeping baseline bytes | repaired (T32) |
| R1-7 | one-sided entries losing BOM and ending facts | repaired (T33) |
| R1-8 | the last read under a stale policy | repaired (D3, T16) |
| R1-9 | tracker failures reported complete | repaired (D3) |
| R1-10 | the review-brief half of acceptance line 5 | accepted slice limit, decision (b) (D4, section 12) |
| R1-11 | the coverage sentence overstating what is left out | repaired (T35) |
| R2-1 | the event's own fields filling the frame | repaired (D2c, T37) |
| R2-2 | two shortened paths alike | repaired (T40); the general case is R3-4 |
| R2-3 | a raised call after a success | repaired (T41) |
| R2-4 | an unreadable result after a success | repaired (T34) |
| R2-5 | a worker job for every call | repaired (T5, T42) |
| R2-6 | generated sentences not masked | repaired (T43) |
| R2-7 | D1's example of a refused call | repaired (D1 text) |
| R3-1 | exception text in log lines | repaired (rule 1, T45, T46) |
| R3-2 | the tracker's size | repaired (rule 5, F2) |
| R3-3 | one target costing a call's other keys | repaired (rule 3, T49) |
| R3-4 | a literal path equal to a shortened one | repaired (rule 2, T47) |
| R3-5 | a shortened path's lost flag | repaired (rule 2, T48) |
| R3-6 | renderings without the coverage sentence | repaired (rule 4, T50) |
| R3-7 | a mask that raises reported complete | the raising cases repaired in v3; the family's other edge is R4-1 |
| R4-1 | a real failed masking pass reported complete | redesigned in v4 (this section; T44 (6); M90-M92) |
| R4-2 | concurrent growth past the 1 MiB text limit | repaired in v4 (T51; M93-M96) |
| R4-3 | the frame measure assumes a sequence ceiling the consumer does not enforce | recorded as the wave's follow-up; not repaired in S2 (round 5: retained, not worsened) |
| R5-1 | a file whose first read raised forgot that failed call once a later call read it | repaired in v5 (tombstone, section 2c; T49, T52-T54; M97-M100) |
| R5-2 | a path built after masking (the shortening, the ordinal) carried a registered value to the wire | repaired in v5 (mask last, section 2c; T55-T59; M35, M101-M105) |
| R5-3 | a path changed only by masking was not flagged | repaired in v5 (T27, T61; M106) |
| R5-4 | `finish`'s fallback dropped `MASK_PROBLEM` (injected reach) | repaired in v5 (T60; M107) |

## 2c. Round 5: mask last, and the census of every construction site (brake decision `s2brake5`, 2026-12-22, #1535 comment 7956915241)

**The suspect choice.** v1 to v4 masked a string where it was made and then let later steps build on it: `_shortened` cut and joined a masked path, `_unique` added an ordinal after the mask, and the text took its coverage sentence by a join after both were masked (v4 contract D2a, rule 2's "the ordinal is added after masking and is not masked", Q-1's module docstring "masked ... before it is shortened or cut", `_unique`'s docstring; round-5 candidate `turn_diff.py:397-398`, `:405-413`, `:708-717`). A cut or a join can make a value the parts did not hold (R5-2's probe registered the built path itself), so mask-then-transform cannot be a masking boundary. R2-6, R3-1 and R5-2 are edges of that one order. **Decision (`Design: suspect`, continue):** the order is reversed everywhere at once, and a census that the build checks holds it; no site is repaired on its own.

**Rule 1, restated (v5; v6 wording, section 2d).** Every string built from private input and handed out is masked last, and every mask is checked settled (v7 and v8 wording: class A, section 2e; the K texts are handed out as they are, and the empty string, which holds no character, is outside the property). Build the string first; mask it last. Every string `turn_diff.py` builds from private input and hands out (v7: class A, section 2e; every `FileDiff` field but `status`, the hashes included; every note and problem, the K texts excepted; `not_covered`; the rendered `text`; every `_logged` argument) ends with a masking step. **v6 (R6-1):** every mask, not only a built string's last one, is checked settled: one more pass of the masker leaves its result unchanged and does not fail (`_Masking.__call__`, on every call), since a successful pass can itself build a value next to the placeholder it wrote. Two refinements keep the mask before a cut useful: a string that is cut is masked before the cut too, so the cut never splits a value (the display path, the text's body); and a string built from masked parts and masked again (a shortened or renamed path, a rendered text) is also checked within its bound after its last mask (`_Masking.__call__` with `bound`, which v6 keeps for the length check only; v5 ran the settled check only there, the gap R6-1 found). A check that fails withholds the string the way a failed pass does (`MASK_FAILED_TEXT`, `failed`, `MASK_PROBLEM`). The one exemption is a diff cut to its head in `_bounded`: a head of masked text, which no join follows. Constants are handed out as they are: the module's sentences inside a masked string are masked with it, and the constants of a failed masking (`MASK_FAILED_TEXT`, `MASK_PROBLEM`, `_FAILED_RENDER`, `_FAILED_PATHS`) and the four status words are members of K (v7, section 2e): each depends on no data, so it carries nothing of any registered value; masking it would reveal the value by its position in public text. (v5's reason, that they hold no path, content or exception text, is true and is what the module's comments say, `turn_diff.py:123-125`, `:137-138`, `:425-427`; it does not by itself carry the property, which v7 states by provenance.) `_logged`'s arguments are a literal label and a type name (T46), so the log needs no mask.

**Each finding's repair (Q-1).**
- **R5-2, the display path** (`_Comparison.compared`): `raw = _shown(path)`; `full = masking(raw)` (before the cut, kept); `cut, note = _shortened(full)`; `shown = masking(cut, MAX_SHOWN_PATH_CHARS)` (the last step, checked). **The ordinal** (`_unique`): for n from 2, at most `MAX_TRACKED_PATHS + 1` attempts, `candidate = masking(f"{base} [#{n}]", MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS)`; the first candidate that is not `MASK_FAILED_TEXT` and no entry shows is taken; with none, the first free constant of `_FAILED_PATHS` (65 constants, at most 64 paths are taken) and `masking.failed`. **The text** (`_rendered`, one place for `_assembled`, `_fit` and `finish`'s fallback): `joined = head + "\n" + not_covered`, masked last with the bound `max(MAX_RENDER_CHARS, len(joined))` and kept only when it still ends with the sentence; else `_FAILED_RENDER` and `MASK_FAILED_TEXT` as the sentence, with `masking.failed`. The cut marker and the left-out text lose their own masks: each is masked as part of the text it joins (a separate mask of them could only change a length, which the check covers). The hashes are masked too (a value of 8 or more hex characters can sit inside a digest; such a hash is then no longer the file's hash, the conservative side); v6: like every mask, a hash's mask is checked settled, and review round 6 showed a registered value built by the hash's own successful pass (R6-1, section 2d).
- **R5-3:** `truncated` is `shown != raw` (any cause), and `MASKED_PATH_NOTE` is added when a mask changed the path (`full != raw or shown != cut`).
- **R5-1:** in `note_call`, a target whose `realpath` and `normcase` succeeded but whose snapshot raised gets `self._entries.setdefault(key, _Entry(path, _UNRECORDED))` and its key; `_judged` returns `withheld`, no hashes, `UNRECORDED_NOTE` for it before any read. A key that cannot be computed stays a problem only (deterministic for the same target).
- **R5-4:** `finish`'s fallback returns `problems=masking.problems((problem,))` and its text through `_rendered`.

**Size (rule 5).** No new method on any class: `_Masking.__call__` gains the keyword `bound`; `_rendered` is a module function. `TurnDiffTracker` 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1 (limit 15); the tracker's body grows by about 12 lines (limit 500).

**The census (a hard stop of the build).** The block below has one row per construction site of `turn_diff.py` as Q-1 makes it. No Builder runs it: after the candidate is built, the orchestrator's AST script reads it, and a missing row, a row that matches no site or a row whose expression is not found exactly once stops the build. **How the script reads it:**
1. The block is the fenced block whose first line is `census turn_diff.py v6` (v5's header was `census turn_diff.py v5`; the 91 rows are the same, re-checked against Q-1 v6, section 2d). Each later line is one row; fields are separated by ` | ` (space, bar, space); a row has exactly five fields: `id | function | kind | expression | last`. No expression holds ` | `.
2. **Sites (the node set).** In `ast.parse` of `src/probos/cognitive/swe_harness/turn_diff.py`, every node of these kinds: `fstring` = `ast.JoinedStr`, except one that is the `format_spec` of an `ast.FormattedValue` (implicitly joined literals are one node); `join` = `ast.Call` whose `func` is an `ast.Attribute` named `join`; `format` = the same for `format` (none today); `add` = `ast.BinOp` with `ast.Add`; `mod` = `ast.BinOp` with `ast.Mod` (none today); `slice` = `ast.Subscript` whose `slice` is an `ast.Slice`; `ctor` = `ast.Call` whose `func` is the `ast.Name` `FileDiff` or `TurnDiff`; `log` = `ast.Call` whose `func` is an `ast.Attribute` on the `ast.Name` `logger`; `mask` = `ast.Call` whose `func` is the `ast.Name` `masking`, or an `ast.Attribute` named `_masking` or `mask_text`.
3. **Matching.** Read the module as text with `encoding="utf-8"` (newlines as `\n`). A row's `expression` is verbatim module text (the module is ASCII, so `col_offset` counts characters); `text.count(expression)` must be 1, and the row covers every site whose start offset (the start of line `lineno` plus `col_offset`) equals `text.index(expression)`. An expression starts at its site's first character and may run on past the site's end on the same line, to make it unique; it never spans lines. Every site must be covered by exactly one row, every row must cover at least one site, and a row's `kind` must be the kind of the site or sites it covers (a nested `a + b + c` is two `add` sites at one offset, one row).
4. **`function`** is the name of the innermost `def` around the site (`<module>` at module level); the script compares it with the `FunctionDef` it finds.
5. **`last`** says what happens to the site's value last before it is handed out. For `mask` rows: `mask`. For `ctor` and `log` rows: one entry per argument in source order, comma-separated, each from `mask`, `constant`, `kept` (a field of a `FileDiff` or `TurnDiff` already built, or of the hand-back `_from_dict` reads, whose own last step is a row here), `head-cut-of-masked`, `none` (not a string: a flag, a count, None); `/` separates alternatives and `+` joins the kinds a tuple concatenates. For the other kinds: `inner` (the value is handed out only inside a string a later `mask` row masks), `none` (never handed out: a length, a key, an attribute name), `constant` (a module constant built from constants), `head-cut-of-masked` (a head of masked text handed out as it is), or, for an `add` of tuples, the kinds it joins with `+`. A site whose value is handed out after an f-string, a join, an add or a slice with no later mask has no word in this vocabulary: the build stops. The script checks the vocabulary; whether each `last` is true is the round-7 reviewer's (section 8).
6. **v6, the one entry to the masker (an invariant, not a row).** In the same `ast.parse`: (a) collect every `ast.Call` whose `func` is an `ast.Attribute` with `attr == "mask_text"`; there must be exactly 2 (rows C24 and C25), and for each the innermost `FunctionDef` around it must be the one named `__call__` whose parent `ClassDef` is the module-level class `_Masking` (walk the module body: `ClassDef` `_Masking`, then its `FunctionDef` `__call__`, then `ast.walk` of that def must contain both calls, compared by `id`); (b) no `ast.Call` anywhere has as its `func` an `ast.Name` or `ast.Attribute` named `masker` or `_masker` (the masker object is called only through `mask_text` inside `__call__`); (c) every other masking call of the module is a `mask` site of rule 2 whose `func` is the `ast.Name` `masking` or an `ast.Attribute` named `_masking` (the two ways a `_Masking` instance is called; `masking.problems` and `masking.failed` are an attribute call and an attribute store, no masking pass). A violation of (a), (b) or (c) stops the build like a missing row. So the rest of the module reaches the masker only through `_Masking.__call__`, which checks every mask settled. T62's case `only-entry` asserts (a) in pytest, and M123 is its mutant (section 7); M119, which section 2d's decision text named as this invariant's mutant, moves no call and is the settled check's own mutant instead.

```
census turn_diff.py v6
C01 | <module> | fstring | f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" | constant
C02 | <module> | fstring | f"{MASK_FAILED_TEXT} [#{n}]" | constant
C03 | <module> | add | MAX_TRACKED_PATHS + 2)) | none
C04 | <module> | fstring | f" [#{MAX_TRACKED_PATHS + 2}]" | none
C05 | <module> | add | MAX_TRACKED_PATHS + 2}] | none
C06 | _read_side | add | MAX_TEXT_BYTES + 1) | none
C07 | _decoded | slice | data[len(_BOM):] | inner
C08 | _split | slice | part[:-1] | inner
C09 | _text_diff | join | "\n".join(difflib.unified_diff( | inner
C10 | _text_diff | fstring | f"a/{path}" | inner
C11 | _text_diff | fstring | f"b/{path}" | inner
C12 | _text_diff | fstring | f"line endings: {old_style} -> {new_style}" | inner
C13 | _one_side_notes | fstring | f"{label} starts with a BOM" | inner
C14 | _one_side_notes | fstring | f"{label} has {style} line endings" | inner
C15 | _one_side_notes | fstring | f"{label} has no last line break" | inner
C16 | _line_count | add | text.count("\n") + ( | none
C17 | _shortened | fstring | f"...[{hashlib | inner
C18 | _shortened | slice | hashlib.sha256(path.encode('utf-8', 'surrogatepass')).hexdigest()[:16] | inner
C19 | _shortened | fstring | f"{path[:head]}{mark}{path[-tail:]}" | inner
C20 | _shortened | slice | path[:head] | inner
C21 | _shortened | slice | path[-tail:] | inner
C22 | _shortened | fstring | f"path shortened from {len(path):,} characters" | inner
C23 | _logged | log | logger.warning( | constant,constant,constant
C24 | __call__ | mask | self._masker.mask_text(text) | mask
C25 | __call__ | mask | self._masker.mask_text(outcome.text) | mask
C26 | problems | add | problems + (MASK_PROBLEM,) | mask+constant
C27 | _unique | add | MAX_TRACKED_PATHS + 3) | none
C28 | _unique | mask | masking(f"{entry.path} [#{ordinal}]" | mask
C29 | _unique | fstring | f"{entry.path} [#{ordinal}]" | inner
C30 | _unique | add | MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS | none
C31 | _unique | add | entry.notes + (masking(RENAMED_NOTE),) | kept+mask
C32 | _unique | mask | masking(RENAMED_NOTE) | mask
C33 | _unique | ctor | FileDiff(path, entry.status | mask/constant,kept,kept,kept,kept,kept+mask,none
C34 | _rendered | fstring | f"{head}\n{not_covered}" | inner
C35 | _rendered | mask | masking(joined | mask
C36 | _rendered | fstring | f"\n{not_covered}"): | none
C37 | _assembled | mask | masking(NOT_COVERED)  # the coverage sentence | mask
C38 | _assembled | fstring | f"\n{not_covered}"  # rule 4 | none
C39 | _assembled | fstring | f"Net change on disk this turn: {len(files)} file(s)." | inner
C40 | _assembled | fstring | f"Incomplete: {problem}" | inner
C41 | _assembled | fstring | f"== {entry.path} ({entry.status}) before {entry.before_sha256 or '-'} " | inner
C42 | _assembled | fstring | f"note: {note}" | inner
C43 | _assembled | mask | masking("\n".join(lines)) | mask
C44 | _assembled | join | "\n".join(lines) | inner
C45 | _assembled | add | len(body) + len(closing) | none
C46 | _assembled | fstring | f"[text cut at {MAX_RENDER_CHARS:,} characters]" | inner
C47 | _assembled | add | room + 1) | none
C48 | _assembled | fstring | f"{body[:at] if at > 0 else body[:room]}\n{marker}" | inner
C49 | _assembled | slice | body[:at] | inner
C50 | _assembled | slice | body[:room] | inner
C51 | _assembled | ctor | TurnDiff(files, masking.problems(problems) | kept,mask+constant,mask/constant,none,mask/constant
C52 | _fit | mask | masking(f"diff left out: {reason}") | mask
C53 | _fit | fstring | f"diff left out: {reason}" | inner
C54 | _fit | fstring | f"[text left out: {reason}]" | inner
C55 | _fit | mask | masking(f"{left_out} changed file(s) left out: {reason}") | mask
C56 | _fit | fstring | f"{left_out} changed file(s) left out: {reason}" | inner
C57 | _fit | ctor | TurnDiff(tuple(files) | kept,kept+mask+constant,mask/constant,none,kept/constant
C58 | _fit | add | diff.problems + extra | kept+mask
C59 | _fit | add | entry.notes + (note,) | kept+mask
C60 | _fit | ctor | FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, "", | kept,kept,kept,kept,constant,kept+mask,none
C61 | _bounded | add | MAX_FILE_DIFF_CHARS + 1) | none
C62 | _bounded | slice | diff[:cut] | head-cut-of-masked
C63 | _bounded | slice | diff[:MAX_FILE_DIFF_CHARS] | head-cut-of-masked
C64 | _bounded | mask | masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters") | mask
C65 | _bounded | fstring | f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters" | inner
C66 | _bounded | add | total + len(diff) | none
C67 | _bounded | mask | masking(f"diff left out: the turn's | mask
C68 | _bounded | fstring | f"diff left out: the turn's {MAX_TOTAL_DIFF_CHARS:,}-character bound was reached" | inner
C69 | _bounded | ctor | FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, diff, | kept,kept,kept,kept,head-cut-of-masked/kept/constant,kept+mask,none
C70 | note_call | fstring | f"the files of one {tool_id} call could not be recorded; its changes may be missing" | inner
C71 | note_call | fstring | f"more than {MAX_TRACKED_PATHS} files were written this turn; the later ones are not tracked" | inner
C72 | finish | mask | masking(BUILD_PROBLEM) | mask
C73 | finish | mask | masking(NOT_COVERED), masking) | mask
C74 | finish | ctor | TurnDiff(problems= | mask+constant,mask/constant,mask/constant
C75 | _finished | fstring | f"{failed} file(s) could not be compared; their changes may be missing" | inner
C76 | _finished | mask | masking(problem) | mask
C77 | _finished | fstring | f"the hand-back's {MAX_HANDBACK_BYTES:,}-byte bound was reached" | inner
C78 | compared | mask | self._masking(raw) | mask
C79 | compared | mask | self._masking(cut, MAX_SHOWN_PATH_CHARS) | mask
C80 | compared | add | ((path_note,) if path_note else ()) + masked + notes | inner
C81 | compared | mask | self._masking(before_sha256) | mask
C82 | compared | mask | self._masking(after_sha256) | mask
C83 | compared | mask | self._masking(note) for note in notes | mask
C84 | compared | ctor | FileDiff(shown, status, | mask,constant,mask/none,mask/none,mask,mask,none
C85 | compared | mask | self._masking(diff) | mask
C86 | _judged | fstring | f"larger than {MAX_TEXT_BYTES:,} bytes, so only its hashes are shown" | inner
C87 | _judged | fstring | f"more than {MAX_DIFF_LINES:,} lines on a side, so only its hashes are shown" | inner
C88 | _judged | fstring | f"the turn's {MAX_TURN_DIFF_LINES:,}-line comparison bound was reached, so only its hashes are shown" | inner
C89 | __set_name__ | fstring | f"_{name}" | none
C90 | _from_dict | ctor | FileDiff(item["path"] | kept,kept,kept,kept,kept,kept,none
C91 | _from_dict | ctor | TurnDiff(files, tuple(value | kept,kept,kept,none,kept
```

91 rows, 92 sites: 20 `mask`, 9 `ctor`, 1 `log`, 35 `fstring`, 2 `join`, 15 `add` rows (16 sites: C80 covers two), 9 `slice`; no `format` or `mod` site. The 20 `mask` rows are T62's cases (with two more: `all`, that fails on an unlisted masking call, and, v6, `only-entry`, rule 6 (a)), and each has a mutant that drops it (section 7): C24 M7, C25 M109, C28 M102, C32 M110, C35 M111, C37 M68, C43 M67, C52 M53, C55 M70, C64 M69, C67 M112, C72 M114, C73 M115, C76 M113, C78 M35, C79 M101, C81 M116, C82 M117, C83 M66, C85 M118. The `kept` chains end in rows here: `_from_dict` reads a hand-back `finish` made (C33, C51, C57, C60, C69, C74, C84); `_unique`, `_fit` and `_bounded` pass on fields of the entries C84 and C90 build. **If the script finds a site with no row or a row with no site,** that is a hard stop to the Architect (section 4), not a Builder edit: a new row is a contract change.

## 2d. Round 6: every mask is checked settled (brake decision `s2brake6`, 2026-12-22, #1535 comment 7961421855)

**Design holds.** The module has one entry to the masker: the two `mask_text` calls of `_Masking.__call__` (C24, C25; round-6 candidate `turn_diff.py:405`, `:409`). R6-1 came from v5 running the settled check only when a `bound` was passed (`:408`), inside that one entry; R6-2 is a test pin; R6-3 a wrong claim. Nothing touches a public signature, a wire shape, the loop path or the masker seam. **Decision: continue**, one amendment (this, v6), then round 7 as a delta review (section 8).

| Finding | Repair (Q-1, Q-18) | Tests | Mutants |
|---|---|---|---|
| **R6-1** (P2, ordinary): a successful pass of the real masker built a registered value inside a hash (`before_sha256`, `after_sha256`), which the hand-back carried through the real router with `complete: true` | `_Masking.__call__` runs its second pass after every successful first pass: `again.failed` or `again.text != outcome.text` raises `_FailedMaskPass`, so the string becomes `MASK_FAILED_TEXT` and `MASK_PROBLEM` is added; `bound` keeps only `len(outcome.text) > bound`. The diff and the notes (C85, C83) had the same gap as the hashes (C81, C82) and get the same check, from the same line. The hash fields stay `str \| None`; `MASK_FAILED_TEXT` could already reach them in v5 (a failed pass), so the wire type is unchanged. The docstrings of the module, `_FailedMaskPass`, `_Masking`, `__call__` and `compared` say it | T63 (4: before hash, after hash, diff, note; the real `SecretRegistry` and `SecretMasker` with review round 6's value-building registry, through `to_dict`, the real router, `_prepare_ingress` and `_finalize_frame`; each: the field is `MASK_FAILED_TEXT`, `MASK_PROBLEM` present, `complete` false, no registered value in any string leaf of the frame); T64 (a double whose second pass reports failed and keeps its input); T62 `only-entry` (rule 6 (a)) | M119 (the settled check back behind `bound is not None`), M120 (`again.failed` dropped), M121 (`again.text != outcome.text` dropped), M122, M123 |
| **R6-2** (P3, injected-only, a regression of R4-1's test repair): T44's native and router seam cases passed with flag-dropping adapters, since `_rendered` (`:465-470`) diagnoses a masker that fails on every string by itself | Both cases take `_SelectiveMasker`: a real `SecretMasker` (a subclass, so `secret_masker_of` and the loop's slot accept it) that reports a failed pass only for a string **equal** to one target and masks every other string as the real one does. **Native:** the target is the file's before hash, a string only the tracker masks; the case asserts `before_sha256 == MASK_FAILED_TEXT`, the after hash shown, `MASK_PROBLEM`, `complete` false. **Router:** the target is the left-out note `f"diff left out: {reason}"`; the frame is sized to the exact form that empties the last diff (below); the case first asserts the form's shape and that the emptied entry holds one note (non-vacuity), then that the note is `MASK_FAILED_TEXT`, the problems exactly `MASK_PROBLEM`, and the whole fitted form | T44 native-seam and router-seam rewritten (inline note) | None new; M90, M91 and M92 must die there (a hard stop of the amendment) |
| **R6-3** (P3, ordinary): `_CollapsingMasker`'s docstring and section 6's T59 row said no real masker maps 65 strings to one; the reviewer's real masker did, and a 64-file turn with a working real masker reached the end of the ordinal search | The claim is removed from both; the double's plain-text replacement is called synthetic, and the measured fact is recorded: real masking can collapse 65 numbered paths to one, and that ends in `_FAILED_PATHS` with `MASK_PROBLEM`, which withholds and is accepted | None (text) | None |

**Two departures from the decision text, each with its reason.** (1) The decision's M122 (`before = before_sha256`) is M116's old and new text exactly, so it would be a duplicate; M122 is instead `bound` dropped at the shown path's last mask (`self._masking(cut)`), the mutant of "`bound` keeps only the length check" (T58 kills it). The decision also named M119 as rule 6's mutant; M119 moves no call, so rule 6 gets M123 (a `mask_text` call outside `__call__`), and M119 stays the settled check's own mutant. (2) The decision had the selective masker return its input unchanged on the target. With v6's unconditional second pass, an unchanged input fails again on that pass, so the string is withheld even when the first pass's flag is ignored: M90 (`if outcome.failed:` dropped) would then survive both seam cases, as it now survives `failed-outcome` (section 7's table). `_SelectiveMasker` therefore answers the target as the real masker answers a failed pass, `MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)` (`secret_masking.py:84-85`), and a second pass over `MASKING_FAILED_TEXT` succeeds unchanged; only the first pass's flag, carried through the seam, makes the field `MASK_FAILED_TEXT` rather than `MASKING_FAILED_TEXT` (the two constants differ, a premise line). M90, M91 and M92 then die at the same assertion.

**How the router case was established (by reading Q-1 v6, Q-17a and the round-6 test file; the oracle runs it).** The setup helper `_three_changed_files` gives three entries `a.txt`, `b.txt`, `c.txt`, each with a 10-line diff, no note and `truncated` false (the reviewer's probe found empty notes for all three, which is why v5's note assertion would have been vacuous). In `_fit` (`turn_diff.py:515-535`) the note `masking(f"diff left out: {reason}")` (C52) is made once, at the start, and enters an entry only when the form with the text left out does not fit: then the last entry with a diff (`c.txt`) loses it and takes the note. `_with_turn_diff` (Q-17a) passes `max_bytes = MAX_FRAME_BYTES - base - _TURN_DIFF_KEY_BYTES`, reading `MAX_FRAME_BYTES` from the stream module when it is called, so `monkeypatch` sets it. The case builds the expected emptied form itself (`left_out(reason, emptied)`: `c.txt`'s diff `""`, notes `[MASK_FAILED_TEXT]`, `truncated` true; problems `[MASK_PROBLEM]`, `complete` false, the text `[text left out: {reason}]` then `NOT_COVERED`), sizes the frame from it with a reason of the same width (`9,999`; premise: the frame is between 1,000 and 9,999, about 1,600 by reading), and asserts as premises that this form fits exactly and that the text-left-out form with all three diffs does not (by `json(D) - 40` bytes, about 160, where D is `c.txt`'s diff of 23 lines). So under the correct adapter the fit must reach the note: the shape assertion and `len(notes) == 1` are its proof, and a wrong reading of the sizes fails a premise on the correct tree instead of passing vacuously. **Under M92** the adapter hands the fit `MASKING_FAILED_TEXT` for the note with no flag: no `MASK_PROBLEM` (the form shrinks by 62 bytes: the problem's 63, plus one for `true`), the note 4 characters longer; the text-left-out form is still about 100 bytes over, and the emptied form fits with about 58 to spare, so the fit returns the same shape and the case dies at `notes == [MASK_FAILED_TEXT]`; M90 takes the same path; M77 and M79 keep the note but lose `MASK_PROBLEM` and die at the problems line. **A second form, if the oracle refutes a premise:** a target that only the router adapter's flag decides and that the fit makes only when it leaves files out, `f"1 changed file(s) left out: {reason}"` (C55), with the frame sized to the form that empties all three diffs and leaves `c.txt` out. **Trust the first form**: its sizes are asserted in the test, so if they are wrong it fails as a premise and that is a hard stop to the Architect, never a silent pass; the second form needs a deeper fit and has more arithmetic.

**Census (v6).** Rows unchanged, re-checked against Q-1 v6: the changed lines of `__call__` (one assignment from C25's call, now unconditional; one `if` of an `ast.BoolOp` of attribute and `ast.Compare` tests; one `if` of `bound is not None and len(...) > bound`) add no site of a census kind, and C24's and C25's expressions occur once each; the changed docstrings hold no row expression (checked by reading each new docstring line against the 91 expressions; the census script checks it on the built module). The header becomes `census turn_diff.py v6`; rule 6 is the new invariant. No "checked" column: after R6-1 every mask is checked, so the column would be constant.

**Size (rule 5).** No new method: `TurnDiffTracker` 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1 (limit 15). Q-1 changes 4 code lines of `__call__` and five docstrings. Q-18 adds two module helpers (`_string_leaves`, a function; `_SelectiveMasker`, a test class with 2 methods), one double (`_SecondPassFails`, 1 method) and two test functions.

**Cost (estimated; B5, B6 and B7 measure it, section 8).** The second pass runs only after a successful first one, so a failing masker costs what it did. B5's probe builds its tracker without a masker, so v6 does not change B5's path (`_Masking` returns at once). With a primed real masker (review round 6's `probe_masking_cost.py`, measured in round 6 at 10 calls and 0.233 s for one 10,000-line file and 388 calls for 64 ordinary files): about one more full pass over the 10,000-line diff, so about 0.3 to 0.35 s; about 650 to 700 calls for 64 ordinary files, mostly short strings; the round-6 ordinal-exhaustion run (1.004 s) gains about 0.05 to 0.1 s, its `_unique` calls being checked already. B7 records it; its hard stop is B5's 2.0 s.

**Recorded, not repaired (the wave's one follow-up issue under the filing policy, sections 10 and 12).** R4-3 (P3, injected-only, not a regression: the frame measure assumes a stream sequence ceiling the consumer does not enforce). The log volume of a failing masker (P3, reached only when the masker fails: a 64-file turn logs up to 9,090 warnings, review round 6's table; smallest repair: `_Masking` logs the first failure per instance and counts the rest). Neither is changed by v6: the second pass never runs after a failed first one, so the failing masker logs what it did.

## 2e. Round 7: every string handed out is in class A or in class K (brake decision `s2brake7`, 2026-12-22, #1535 comment 7964044744)

**Design holds.** The one place the module calls the masker, `_Masking.__call__` (round-7 candidate `turn_diff.py:402-422`), masks every string built from private input last and checks it settled; round 7 confirmed it by execution (1,268 string checks, 39 real forms, 312 head edges, no failure in any string built from private input). R7-1's failures were all texts of the module itself: the fault was the wording of the round-7 brief's property (c), not the mechanism. **Decision: continue**, one amendment (this, v7) that changes the contract, the tests and the trackers only, no code; then round 8 as a delta review (section 8). R7-1 is reclassified P3 (tests and claims), ordinary reach (a registry can hold a colliding value of 8 or more characters without any fault: an operator's credential, a mask-shaped environment variable, an API key, an MCP server secret, a browser vault credential), no exposure, not a regression; recorded on #1535 (comment 7964044744).

**The property, by provenance (v7).** It replaces the round-7 brief's item (c), "every string the module hands out comes back unchanged from one more pass of the real masker and holds no registered value" (section 8, round 7's brief, kept for reference). Every string leaf the module hands out (the decoded JSON string values of a hand-back, of `TurnDiff.to_dict()`, of `FileDiff.to_dict()` and of the problems) is in exactly one class:

| Class | What it is | Members (round-7 candidate `turn_diff.py`, equal to Q-1 v7) |
|---|---|---|
| **A, built from private input** | the output of a successful `_Masking.__call__`: one more real pass leaves it unchanged (settled), it holds no registered form, and it is within its bound where it was built | shown paths, shortened and numbered ones included (`:783-785`, `:449`); `diff` (`:796`, when it is not empty, v8) and its head cut (`:556`, the one exemption, section 2c); `before_sha256`, `after_sha256` (`:792-793`); every note (`:794`; the bounds' and the fit's notes `:525`, `:557`, `:561`; `RENAMED_NOTE` `:457`); the problems the tracker records and the fit adds (`:716`, `:528`, `finish`'s `:690`); the rendered `text` and `not_covered` (`_rendered` `:471-474`, `:488`) |
| **K, data-independent, never masked** | the same for every registry, file byte, path and exception; handed out as it is | `MASK_FAILED_TEXT` (`:122`), `MASK_PROBLEM` (`:126`, appended at `:430`), `_FAILED_RENDER` (`:139`, `:476`), each of the 65 `_FAILED_PATHS[i]` (`:140`, `:455`), and the status words `added`, `deleted`, `modified`, `withheld` (`:152`; made by `_judged`, `:806-816`): 72 texts |
| **K by origin, masked anyway** | the module's other sentences: they depend on no data, or only on counts, a tracked tool's id, a line-ending style word or the caller's reason | `NOT_COVERED`, `RENAMED_NOTE`, `MASKED_PATH_NOTE`, `WITHHELD_NOTE`, `NOT_REGULAR_NOTE`, `UNCOMMITTED_NOTE`, `UNRECORDED_NOTE`, `POLICY_PROBLEM`, `OUTCOME_PROBLEM`, `RECORD_PROBLEM`, `BUILD_PROBLEM` and the f-string notes, problems and text parts (census rows C12-C15, C22, C46, C53-C56, C65, C68, C70, C71, C75, C77, C86-C88): each passes the masker, so once masked it must meet the class A check, and one that fails it becomes `MASK_FAILED_TEXT`, a K text. Masking them is allowed, not required; v7 changes none |
| **Outside the property** | not a string the module builds, or (v8) the empty string, which holds no character | v8 (R8-1): the empty string wherever it appears: the diff a bound leaves out (`:536`, `_fit`; `:560`, `_bounded`'s turn bound, carried into the entry at `:564`) and the masked empty diff of a file `_judged` returns no text for (`:796`, from `:806`, `:809`, `:811`, `:816`, `:823`, `:828`, `:833`, `:836`; A by origin, the same text); wire keys and the `build_generated` envelope's keys and values (its schema's); booleans and JSON numbers (`complete`, `truncated`); JSON `null` hashes; internal tracking keys never handed out (`_entries`' keys, `_Entry.path`); log lines (rule 1's `_logged`: a constant label and the exception's type name, T45, T46) |

A K text that holds a registered value is not a finding: the registry chose a public phrase, nothing flowed from private input into the text. A class A leaf that one more real pass changes, or that holds a registered form, or a leaf in neither class, is a finding. Rule 1's wording through v6, "every string handed out is masked last, and every mask is checked settled" (sections D3, 2c, 2d, 3, the trackers and the commit text), reads from v7 as "every string built from private input and handed out"; the main statements of it (D3, 2c, section 3, C1's body, Q-K1, Q-K2, section 10) are edited to say so, and the historical briefs are kept as they were. The form of the property is the information-flow noninterference of security type systems (a public output depends on no secret input): class K is public by construction, class A is the declassified form of private input; no search was made for this amendment (a restatement, not a new design).

**Section 2c's reason for the exemption, restated (v7).** From "the constants of a failed masking hold no path, content or exception text" to: each is a member of K: it depends on no data, so it carries nothing of any registered value; masking it would reveal the value by its position in public text (a reader knows these sentences from the public source, so a placeholder inside one shows which characters it replaced). The status words are members for the same reason; section 2c did not name them before v7. The reviewer's smallest repair for R7-1 (withhold an item or the whole hand-back when a constant collides) is not taken: it would change what the consumer receives, a shared-contract change, and would itself tell the consumer that a secret matches part of a public sentence.

**The module's text, read and left (v7: Q-1 byte-identical to v6; `turn_diff.py` unchanged, 905 lines; v7b changes three of these sentences, the next paragraph).** Read on the round-7 candidate: the comment above `MASK_PROBLEM` (`:123-125`, "it reports the mask's own failure and holds no path, content or exception text"), the comment above `_FAILED_RENDER` (`:137-138`), `_Masking.problems`' docstring (`:425-427`), the module docstring's rule 1 paragraph (`:24-34`: its list of masked strings names the class A fields, and "the constants of a failed masking hold no path, content or exception text and are handed out as they are") and `FileDiff.status`'s comment (`:152`, the four words). Each stays true under v7: each says what a K text holds, and the contract carries why it is outside the masker's domain. Two docstrings read wider than the classes: `_Comparison`'s (`:752-755`, "every string of its entry ending with a masking step in ``compared``") and `compared`'s (`:775-781`, "Every string of the entry ends with a masking step here"); the list after each names the class A fields (the shown path, the hashes, the diff, every note), and the status, a K word, is not among them. Recorded for the wave's follow-up (two docstring wordings, size small), not changed here: decision `s2brake7` holds the module at its round-7 blob, and neither docstring claims that the status is masked. *(v8: this sentence no longer holds and is kept as history: v7b changed both docstrings, the next paragraph, so the follow-up item was dropped; round 8 then found two more wider claims, R8-2, which v8 changes, the v8 paragraphs below.)*

**v7b: the module's comment text, changed (decision (b) of request `s2r9`).** Read again under the claims standard a round-8 reviewer applies, three sentences of the module say more than class A and K allow: `_Comparison`'s and `compared`'s "every string of the entry" (the entry's status is a K word, handed out as it is), and the module docstring's rule 1 paragraph, whose one exemption names the constants of a failed masking but not the status words, after a sentence about every string handed out. Each is a claim that section 2e's property now contradicts, and a shipped comment that states a false premise is the defect kind the standing orders name (AD-1204's comment); leaving it for a follow-up would cost a probable P3 and a round 9, and a reviewer told to ignore it would be told to ignore a true finding. So v7b changes those sentences, and nothing else of the module: module lines 33-34 read "the constants of a failed masking and the status words / depend on no data and are handed out as they are." (was "the constants of a failed masking hold no path, content or / exception text and are handed out as they are."); line 753 reads "every string of its entry but its status ending with a masking step in ``compared`` (rule 1). Built per" (was "every string of its entry ending with a masking step in ``compared`` (rule 1, v5). Built per"); lines 776-777 read "Every string of the entry but its status word ends with a masking step, whichever way ``_judged`` / returned (rule 1): the shown path ..." (was "Every string of the entry ends with a masking step here, whichever way ``_judged`` returned (rule / 1, v5): the shown path ..."). Each replacement keeps its line count, so every module line number the contract cites (`:430`, `:796` and the rest) holds; none holds a call form, `exc_info`, a census expression or a mutant old text (A33, section 16), so T46, T62 and the census read the module as before. The comments above `MASK_PROBLEM` (`:123-125`) and `_FAILED_RENDER` (`:137-138`), `_Masking.problems`' docstring (`:425-427`) and `FileDiff.status`'s comment (`:152`) say what a K text holds and stay as they are. The module's blob changes, so the round-7 campaign no longer matches and the whole campaign runs on the v7b blob (section 7). This is within decision `s2brake7`'s scope as its author reads it (no executable line, no public signature, wire shape or test expectation changes); the decision's "no code" is narrowed to "no executable line" for this repair only.

**v7b: T65's first run and its repair.** The v7 candidate ran the new file once (one process, `-n 0`): 136 passed, 2 failed, T65 `could-not` and `withheld`, at `assert [item["status"] for item in frame["files"]] == _K_STATUSES, lane` in the router-fit lane: the router's own fit returned 6 files. The neutral map, which section 2e named to look at first, held. The orchestrator's diagnostic (`G:\tmp\run-ad1332s2r8-probes\diag_t65_lanes.py`, output `G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt`) measured every lane of every profile:

| Profile | `finish` | `fit_handback` (net - 1) | router fast | router fit (frame one byte short) |
|---|---|---|---|---|
| `could-not`, `withheld` (text `_FAILED_RENDER`, 79 characters) | 2,548 bytes, 7 files, `[MASK_PROBLEM]`, text `_FAILED_RENDER` | 2,529 bytes, 7 files, `[MASK_PROBLEM]`, text `_FAILED_RENDER` | equal to the hand-back | 2,530 bytes, **6 files** (the first six statuses, `withheld` gone), problems `[MASK_PROBLEM, "1 changed file(s) left out: the build_generated event's 2,789-byte frame bound was reached"]`, text `_FAILED_RENDER` |
| `modified`, `masked-it-is` (long text, 4,366 and 4,330 bytes) | 7 files, `[MASK_PROBLEM]` | 2,538 bytes, 7 files, `[MASK_PROBLEM]`, text starts `[text left out: carrier room]` | equal to the hand-back | 2,588 bytes, 7 files, `[MASK_PROBLEM]`, text starts `[text left out: the build_generated event's ` |

`complete` is false in every cell. The orchestrator's reading of the one surprising cell, taken here as a reading and not asserted by any test: the router's text-left-out form, built with its longer reason, is no smaller than the 79-character fallback text, so under a bound one byte short the fit goes on to leave a file out. The module is not at fault: v7's expected value assumed a long text. **The repair (Q-18, inside T65 only: its lane loop, and the neutral map's comment, which now says the premise held on the first run):** a flag `short` (the value is part of `MASK_FAILED_TEXT`, exactly the profiles whose text the premise on `added` proves is `_FAILED_RENDER`); in every lane `complete` is false; the text premises, each a measured cell: with `short` every lane's text is `_FAILED_RENDER`, otherwise `fit_handback`'s starts `[text left out: carrier room]` and the router fit's starts `[text left out: the build_generated event's `; in the router-fit lane with `short` the statuses are `_K_STATUSES[:-1]` and the problems are two, `MASK_PROBLEM` then a sentence starting `1 changed file(s) left out: the build_generated event's ` (the premise that the fit left one file out and said so); in every other lane and profile the statuses are `_K_STATUSES` and the problems exactly `[MASK_PROBLEM]`; in every lane `problems[0]` is `MASK_PROBLEM`; then the class A walk as before, which now also checks the left-out sentence (a class A leaf: settled, no registered form). Rejected: choosing the router-fit bound per profile so that seven files fit (it needs a new measurement and would hide the shorter form, the one a real frame meets); dropping the lane for the short profiles (it would leave the router's own fit of a fallback text, the one cell that surprised, untested). The K assertions stay exact: `neutral_k.items() <= places.items()` on the hand-back is unchanged, and it is the line that kills M124 and M125, so neither mutant's killers change. 18 lines are added to Q-18, all inside T65.

| Finding | Repair (contract, Q-18, Q-K1, Q-K2; no code) | Tests | Mutants |
|---|---|---|---|
| **R7-1** (P3 as reclassified, ordinary, no exposure): the K texts (`:122-140`) and the status words (`:796`, `:806-816`) reach the frame holding a registered value that is part of them, and the round-7 brief's property (c) promised that no handed-out string holds one | property (c) restated by provenance (above), section 2c's reason restated, the round-8 brief (section 8), the trackers' wording | T65 (4) `test_k_constants_are_registry_independent`; T66 `test_status_word_survives_registered_value` | M124 (`self._masking(status)` at `:796`), M125 (`MASK_PROBLEM` masked in `problems()`, `:430`) |

**T65 and T66 (Q-18, appended after T64; no earlier line of the file changes, so Q-18 v7's first 2,228 lines are Q-18 v6).** New names: the constants `_K_TEXTS` (the 72 K texts, built from the module's constants), `_COLLISIONS` (four profiles) and `_K_STATUSES`; the class `_CountingMasker` (a real `SecretMasker` subclass that records each text it is asked to mask: the hit counter, as T44's `hits` is); the functions `_leaves_at` (string leaves with their JSON place), `_k_places`, `_k_masker` (the registry) and `_k_turn` (the turn). T65 imports `DEFAULT_FLOOR` and `secret_forms` inside its body, so the file's import block is v6's. **T65's turn** (`_k_turn`, seven files, in the order of their shown paths): `direct-session-value.txt` (registered whole under `shared`, so shown as `<secret:shared>`), `a.txt` (its added line `{fragment} tail`: the diff's first pass writes `<secret:fragment> tail`, registered as `composed`, so its mask does not settle and the diff is `MASK_FAILED_TEXT`), `cfg-session-value-000-ordinary/f.txt` and `cfg-session-value-001-ordinary/f.txt` (each part registered under `shared`, so both show `cfg-<secret:shared>/f.txt`; the 65 numbered forms `cfg-<secret:shared>/f.txt [#2]` to `[#66]` are registered under `shared` too, so each masks to `<secret:shared>`, which the direct file shows: the second cfg entry ends the search with `_FAILED_PATHS[0]`, round 7's `probe_failed_ordinal_fixed_point.py:16-26`), `d.txt` deleted, `n.txt` added and `w.txt`, which the read policy refuses at its first touch. `cover` (`Files changed only`) and `cover2` (`<secret:cover> by run_command`) make the coverage sentence's own mask fail, so `not_covered` is `MASK_FAILED_TEXT`; where the profile's value is part of `MASK_FAILED_TEXT` (`could not`, `withheld`), `_rendered`'s masked text then no longer ends with that sentence, and the text is the fallback render `_FAILED_RENDER` (`:473-476`). The turn runs twice: with the neutral value `NEUTRAL-VALUE-1`, which no K text holds, and with the profile's value. **T65 asserts:** every K text of the neutral hand-back stands at the same place, byte for byte, in the collision hand-back; the only K place a collision adds is `$.text` = `_FAILED_RENDER`, for `could-not` and `withheld` and for no other profile; in the four frames (`finish`'s hand-back, `fit_handback` one byte under it, the router's fast path through `_prepare_ingress` and `_finalize_frame`, the router's own fit under a frame one byte too small) `complete` is false, `problems[0]` is `MASK_PROBLEM`, the statuses are `_K_STATUSES` and the problems exactly `[MASK_PROBLEM]`, except in the router's own fit under `could-not` and `withheld` (v7b, measured: that fit keeps the fallback text and leaves the last file out), where the statuses are `_K_STATUSES[:-1]` and the problems `MASK_PROBLEM` and one left-out sentence; each lane's text is as measured (`_FAILED_RENDER` in every lane for those two profiles; otherwise the two fits' text-left-out forms); and every string leaf that is not a K text is settled under one more real pass and holds no registered form. **T66:** `modified` registered under `word`; one modified file through the real router, ingress and final frame: `status` is `modified`, the path, hashes and diff are the literal ones, the result is complete with no problem as with an empty registry, and the path, hashes, diff and text are settled and do not hold `modified`. T66 does not assert how the rendered text shows the status word inside the module's own sentence (`(<secret:word>)`): that is the AD-1337 masker item below, and pinning it would pin that item. Both carry an inline comment that the K texts stay unmasked by decision `s2brake7`, so neither reads as a test that pins a defect.

**Two departures from the decision text, each with its reason.** (1) The decision has T65 compare every K leaf with "the empty-registry run". An empty registry forces neither the failed mask nor the end of the ordinal search (both are made by registered values), so its frame would hold only the four status words and the comparison would be vacuous for the other K texts. T65 compares with the neutral registry instead: the same constructions with a value no K text holds (a premise asserts it for all 72), so the same forced paths run (a premise asserts the eleven K places), and the collision run must keep each of them. (2) T65 drives `finish`, `fit_handback`, the router's fast path with the real ingress and final frame, and the router's own fit; not the native adapter, whose handover of the masker as it is T44 native-seam pins (M91 dies there), and which the round-8 reviewer's 90-frame harness drives (section 8). A native build would add a model script and a loop to a test the Captain's host limit asks to keep to a few seconds.

**How each premise was checked by reading (v7: no line of T65 or T66 was run).** *v7b: the first run (136 passed, 2 failed, request `s2r9`) confirmed every premise below up to the router-fit lane; that lane's v7 expectation was wrong for the two short-text profiles and is now taken from the measured table above.* *Look first, if the next run fails, at the class A walk of the router-fit lane under `could-not` or `withheld`* (marked "look here first"): it is the one step of T65 no run has reached (the left-out sentence is a new class A leaf; by reading it holds none of the registered values), every other expectation of the lane loop being a measured cell. A failure of any premise is a hard stop to the Architect (section 4), never a defect to be repaired by the Builder; report the actual value.
- *The neutral map* (eleven places): the shown paths sort `<secret:shared>` (`<` is 0x3C) before `a.txt`, then the two `cfg-<secret:shared>/f.txt` (stable sort, `:715`, keeps the order of first touch, and `_unique` keeps the first, `:445-460`), `d.txt`, `n.txt`, `w.txt`: places 0 to 6, `_K_STATUSES`. `_judged` (`:805-816`): `w.txt`'s baseline is withheld at its first touch (`_snapshot`, `:746-747`) so it is `withheld` whatever its bytes; `d.txt` is absent at the end, `deleted`; `n.txt` absent at the first touch, `added`; the others `modified`. a.txt's diff (`--- a/a.txt`, `+++ b/a.txt`, `@@ -1 +1 @@`, `-old`, `+NEUTRAL-VALUE-1 tail`): the first pass replaces the value (`secret_masking.py:168-198`, one pass over the input, no rescan), the second finds `composed` and changes the text, so `_FailedMaskPass` and `MASK_FAILED_TEXT` (`:413-415`, `:419-422`): place `$.files[1].diff`. The second cfg entry: each of the 65 candidates masks whole to `<secret:shared>` (settled: no registered value is inside it), which is taken (the direct file's shown path is in `taken`, `:442`), so `_FAILED_PATHS[0]` (`:453-455`): place `$.files[3].path`. `NOT_COVERED` starts `Files changed only by run_command` (`:110`): its mask fails the same way (`:488`), place `$.not_covered`; `_rendered` returns the sentence it was given, `MASK_FAILED_TEXT`, when the masked join still ends with it (`:473-474`). No tracker problem arises (a refusal is no problem, `:746-747`; no target, record or comparison fails), so the problems are `(MASK_PROBLEM,)` (`:428-430`, `:509`): `$.problems[0]`. The neutral text is the masked join, ending with `MASK_FAILED_TEXT`, and is no K text. Notes: `MASKED_PATH_NOTE` for the three masked paths, `RENAMED_NOTE` for the second cfg entry, `WITHHELD_NOTE` for `w.txt`, none for the others (`_text_diff`, `_one_side_notes`: LF endings with a last line break): none is a K text.
- *No K text holds the neutral value*: `NEUTRAL-VALUE-1` is upper case; the K texts are lower case (`:122`, `:126`, `:139-140`, the words).
- *The profile's masker rewrites its K text*: each value is at least 8 characters (9, 8, 8, 13; `DEFAULT_FLOOR`, `secret_masking.py:47`, `:126`), has no space at either end (`_values` strips, `:511`), and is a literal part of `MASK_FAILED_TEXT`, `withheld`, `modified` or `MASK_PROBLEM`. No label's placeholder holds a form (labels `fragment`, `composed`, `cover`, `cover2`, `shared`, `word`; D9, `:516-537`).
- *The search ran to its end*: 65 distinct numbered texts were asked (`range(2, MAX_TRACKED_PATHS + 3)`, `:448`), counted from `asked`.
- *The two failed masks ran*: `+<secret:fragment> tail` (a.txt's diff, its second pass's input, `:413`) and a text starting `<secret:cover> by run_command` (the coverage sentence's) were asked.
- *The fallback render*: `added == {"$.text": _FAILED_RENDER}` exactly when the value is part of `MASK_FAILED_TEXT`: under `could not` the masked join ends `withheld: this text <secret:fragment> be masked`, under `withheld` `<secret:fragment>: this text could not be masked`; under `modified` and `masked; it is` the join holds no form of the value, since the body holds no `MASK_PROBLEM` (`_assembled`'s problems are the tracker's, `:491`, `:716`) and the body's own mask settles (no `composed` or `cover2` is built in it).
- *The lanes*: the router's fast path returns the hand-back itself (`fit_handback`, `:899-900`); each fit's form is smaller (the text left out, `:526-531`; `MASK_PROBLEM` is kept: the problems already hold it, `:428`); the router reads `MAX_FRAME_BYTES` from the stream module at its call (T44 router-seam relies on the same). *v7b:* "the text left out" held for the long-text profiles and not for the router's own fit of a 79-character fallback text, which leaves a file out instead (the measured table above); the lane loop now expects each cell as measured.
- *T66*: `modified` masks to `<secret:word>` (label `word` is plain, `secret_label`, `:119-121`; placeholder `:158-160`); the diff literal has the form the existing tests write (`--- a/x.txt\n+++ b/x.txt\n@@ -1 +1 @@`, candidate test file `:776`, `:790`).

**Census (v7).** Unchanged: the module is round 7's, so the block keeps its header `census turn_diff.py v6` and its 91 rows verbatim, and the orchestrator's `census_v6.py` reads it with rules 1 to 6 as it did on the v6 candidate. Nothing in the repository reads the contract's census text: T62 reads its own `_MASK_SITES` (candidate test file `:2080-2101`) and the module's source (`:2136`); the only file naming the contract is the test file's docstring (section 16, v7). *v7b:* the block stays as it is (header `census turn_diff.py v6`, 91 rows): the five changed module lines are docstring text, which holds no construction site and no row expression (A33), so the census script is run again on the v7b blob only because the blob changed, and must pass unchanged.

**Size.** No executable module change: `TurnDiffTracker` 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1. Q-18 adds 231 lines (v7: 213; v7b adds 18 inside T65): three constants, one test class (2 methods), four helper functions and two test functions; the file has 66 test functions and 138 cases (v7b; v8 adds T67, so 67 and 139, the v8 paragraphs below).

**Cost (estimated, not measured).** T65: four cases, each two turns of seven files with a registry of 72 values (about 1,200 forms) and some 600 masking calls, mostly of short strings; T66: two one-file turns. Estimated under 3 s for both, single process. B5, B6 and B7 are re-run on the rebuilt candidate and recorded; the module's executable lines are round 7's (v7b changes docstring text only), so their values should equal round 7's within noise.

**Recorded, not repaired (the wave's one follow-up issue, sections 10 and 12).** R4-3 (unchanged). The log volume of a failing masker (unchanged: 9,090 warnings measured in round 7). New, for the AD-1337 masker and outside this slice: substring masking of a registered value of 8 or more characters inside text the reader knows gives the value away by the placeholder's position (T66's rendered text shows `(<secret:word>)` where the status stands); the smallest repair is in `secret_masking.py` (a floor or an entropy check for values people choose, or a warning when one is registered), not here. v7's fourth item, the wording of `_Comparison`'s and `compared`'s docstrings, is no longer recorded: v7b changes it, with the module docstring's exemption sentence (above).

**v8: round 8 and its repair (brake decision `s2brake8`, #1535 comment 7967728787: `Design: holds`, decision continue, one amendment, then round 9 as a delta review).** Round 8 (`gpt-6.1-sol`, 2026-12-22, the v7b candidate, tree `a6e136b043b97c56c89a8bdd4136bd01ab477da3`) ended NOT READY with three P3 findings, each of ordinary reach, none in executable code, size findings 0: R8-1, the partition left out the literal empty diff (a regression of v7's claim); R8-2, claims wider than the code in docstrings, this contract and the PR paragraph (not a regression); R8-3, T65's two setup premises proved that the masker was asked, not that its pass did not settle (a regression of v7's tests). Across the reviewer's 147 frames, 2,051 class A leaves met the check and none failed; each of the 70 leaves in neither class was an empty diff. The repair follows the decision's table:

| Finding | Repair | File |
|---|---|---|
| **R8-1** | the empty string, wherever it appears, joins the "Outside the property" row (the table above), for the reason below; the census of construction sites (below) is part of the contract; T65's walk skips the empty string; T67 is new | contract, test file |
| **R8-2 (a)** | `_Masking`'s docstring (`:389-396`): "every string built from private input that is handed out", and "each such string" | `turn_diff.py` |
| **R8-2 (b)** | `_judged`'s docstring (`:801-803`): the status is a K word, and `compared` masks all but it | `turn_diff.py` |
| **R8-2 (e)** | `compared`'s condition for None (`:775-777`) and the same sentence of `_judged` (`:802-803`): None only when both sides were read and its bytes are the same, or it is absent both times; a side withheld, unrecorded or not a regular file gives a withheld entry whatever its bytes (the reviewer's `probe_comparison_claim.py`: unchanged bytes with a refused read kept a withheld entry) | `turn_diff.py` |
| **R8-2, module rule 1** | the module docstring's `:33-34`: any empty diff is named with the constants of a failed masking and the status words | `turn_diff.py` |
| **R8-2 (c)** | section 3's round-7 line: v7b's claim of absence is corrected there | contract |
| **R8-2 (d)** | section 10's PR paragraph, and with it C1's body (section 4), Q-K1 and Q-K2: the property by provenance, and the empty string named outside it | contract |
| **R8-3** | T65's setup: before the run, one more real pass changes each setup string; the masker's record is emptied; after the run, the module asked each exactly once | test file |
| **Stale text** | the last sentence of v7's paragraph "The module's text, read and left" (above) is marked as history | contract |

**Why the empty string is outside the property, and not a 73rd K text (decision `s2brake8`).** It holds no character, so no registry value and no file byte can flow through it; that a diff was left out is a size signal, which `truncated` and the masked note already carry. The masked empty diff of a file shown without text (`:796`, from `_judged`) and the literal one of `:536` and `:560` are the same text, so no check by text could put one in A and the other in K; with the empty string outside the property, a check by text is exactly right. K stays 72 texts and T65's neutral map eleven places, so M124's and M125's killers do not change (the empty string in K would have added a twelfth place, at `w.txt`'s diff). Not taken: the reviewer's repair (the empty string as a K text), for those reasons; a test of origin that records where each string was built (a new instrumented seam, which round 9 would then have to review).

**The census of construction sites (v8; read on `G:\tmp\bld-ad1332s2r8b`, equal by line to Q-1 v8; prose, not a second machine-read block).** v7 listed K's texts from recall; v8 lists every place the module builds a string it hands out, so each leaf's class follows from its site (A36 in section 16 shows the searches):
- `:458` (`_unique`): the path is masked (A) or a `_FAILED_PATHS` entry (K); the other fields are carried over from `:796`.
- `:509` (`_assembled`) and `:529` (`_fit`): the problems through `masking.problems` (A, with `MASK_PROBLEM`, K); `text` and `not_covered` from `_rendered` (A, or `_FAILED_RENDER` or `MASK_FAILED_TEXT`, K).
- `:536` (`_fit`): the literal empty diff (outside); the note masked at `:525` (A).
- `:564` (`_bounded`): the diff carried over, or its head cut at `:556` (A, the one exemption of section 2c), or the literal empty diff of `:560` (outside); the notes masked (A).
- `:692` (`finish`'s fallback): every string masked (A) or a K text; `files` keeps its default, the empty tuple.
- `:796` (`compared`): every string masked (A; an empty diff, as text, outside) but `status`, a K word.
- `:879-883` (`_from_dict`): a hand-back handed on as it is; the round-9 brief asks who writes the hand-back it is given (section 8).
- the dataclass defaults `:155` (`diff`, empty) and `:177` (`text`, empty): no handed-out object keeps them but through the sites above.
- no `FileDiff(` or `TurnDiff(` call outside `turn_diff.py` in `src/`.

**The module's docstrings, changed (v8; twenty lines, each block keeping its line count; the Q-1 check of section 8 compares them with the v7b blob `98fb7790b`).** Docstring text only; no executable line changes, and the docstring-stripped AST stays round 7's. The new lines, exactly as Q-1 v8 holds them (each fenced block is the `+` side of one hunk, leading spaces included):

Module lines 33-34 (v7b: "...(``MASK_PROBLEM``); the constants of a failed masking and the status words" / "depend on no data and are handed out as they are. The masker is taken with its own protocol (``_TextMasker``), so no"):
```text
  string and makes the diff incomplete (``MASK_PROBLEM``); the constants of a failed masking, the status words and
  any empty diff hold no data, handed out as is. The masker is taken with its own protocol (``_TextMasker``), so no
```
`_Masking`'s docstring, module lines 389-396 (all eight reflowed):
```text
    """Rule 1, the masking boundary (round 3, R3-7; round 4, R4-1): the run's masker, applied to every string built
    from private input that is handed out (class A of contract section 2e; its class K texts are not masked), and
    whether it failed. A pass the masker reports failed and a masker that raises each give ``MASK_FAILED_TEXT`` in
    place of the string (round 2's withheld text), are logged (``_logged``) and set ``failed``, so :meth:`problems`
    adds ``MASK_PROBLEM`` and the result is incomplete. One instance per ``finish`` and per ``fit_handback``, carried
    through ``_bounded``, ``_unique``, ``_rendered``, ``_assembled`` and ``_fit``. v5: the last step of every such
    string (section 2c of the contract: build the string first, mask it last). v6 (R6-1): every mask is checked
    settled here, so the module's one entry to the masker checks each such string."""
```
`compared`'s docstring, module lines 775-781 (all seven reflowed; the cross-references "whichever way ``_judged`` returned", "for any cause" and "round 3, R3-5; v5, R5-3" are dropped to keep seven lines):
```text
        """``entry``'s file now against its baseline (``_judged``); None only when both sides were read and its bytes
        are the same, or it is absent both times; a side withheld, unrecorded or irregular gives a withheld entry,
        whatever its bytes. Every string but the status word ends with a masking step (rule 1): the shown path is
        masked whole, shortened, and masked again as its last step, checked within ``MAX_SHOWN_PATH_CHARS`` (R5-2);
        the hashes, the diff and every note are masked before ``_bounded`` cuts any of them (round 2, R2-6). Each
        mask is checked settled (v6, R6-1): a string one more pass would change is withheld. An entry whose shown
        path differs from its relative path is flagged (rule 2), with ``MASKED_PATH_NOTE`` when a mask changed it."""
```
`_judged`'s docstring, module lines 801-803 (all three):
```text
        """The status, the hashes, the diff and the notes of ``entry``'s file now against its baseline; ``compared``
        masks all but the status, a K word. None only when both sides were read and its bytes are the same, or it is
        absent both times. v5 (R5-1): a tombstone (its first read raised) is withheld with ``UNRECORDED_NOTE``."""
```

Read against the `?raw` rule before writing (A35): no mutant's old text (section 7), no source-reading test (T46's `_logged` census, T62's `_MASK_SITES` and `_masking_calls`) and no census expression (the 91 rows) lies in any of the twenty lines, which hold no name directly followed by `(`, no `exc_info`, no `masking`, `mask_text`, `self._masking`, f-string, `.join(` or `+` form; so for `census_v6.py` (rules 1 to 6) the new text reads as docstring constants only, like v7b's, and adds no site. Each new line is at most 120 characters, the width the module's lines keep (counted by hand, the longest about 117; not measured in this call). Every new line differs from the v7b line at its place, so `git diff --unified=0` gives the four hunks section 8 names.

**The test file's changes (v8, Q-18).** The first 2,228 lines stay round 7's. After them: test line 2231 (the section comment: "T65 to T67", "each non-empty string"), lines 2233-2234 (`_K_TEXTS`' comment: "the non-empty texts that depend on no data and that the module hands out unmasked") and line 2347 (T65's docstring: "every non-empty string") change with the sibling claims, comment text only, each keeping its line count; T65's setup, test lines 2372-2376 of v7b (5 lines), becomes 15 lines; the walk gains two lines after its `for` line; T67 is appended after T66 (37 lines with its two leading blank lines). The file grows from 2,459 to 2,508 lines, 67 test functions and 139 cases. No existing test, helper or constant changes but those lines; T65's neutral-map and lane expectations, and the kill line `neutral_k.items() <= places.items()`, are v7b's. *A departure from the request's limit ("T65's setup and one walk line only"):* the four comment or docstring lines named above are the sibling claims that rule (c) of the request asks to change in the same amendment (each said "every string" or an exhaustive list without excepting the empty string); none is executable.

**T65's new premises and T67, and how each was checked by reading (no line of v8 was run in this call).**
- *T65, before the run.* `diff_seen` is the literal `"--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-old\n+<secret:fragment> tail"`, the 64-character string the module asks the masker for in each of the four profiles (measured, `diag-v8.txt:12`, `:18`, `:24`, `:30`). `cover_seen = masker.mask_text(NOT_COVERED).text`: by reading, the module's first pass over the coverage sentence is that same call (`masking(NOT_COVERED)`, `:488`, with this masker and registry: a deterministic pass), and the measured second-pass input starts `<secret:cover> by run_command` and has 142 characters in every profile (`diag-v8.txt:14`); the premise asserts its head, so a registry without `cover` fails there. The loop asserts that one more real pass over each changes it and does not fail: measured for both (`changed=True`, `failed=False`, results ending `+<secret:composed>` and starting `<secret:cover2> or by another writer`). It runs before the turn and before `masker.asked.clear()`, so its own calls cannot satisfy the counts after the run (the reviewer's point: calling `mask_text` appends to `asked`). **Loud failure:** without `composed` the loop fails at `diff_seen`; without `cover2` at `cover_seen`; without `cover` at the head assertion; without `fragment` at the existing premise on `collides` (and `count(diff_seen)` would be 0).
- *T65, after the run.* `masker.asked.count(diff_seen) == 1` and `masker.asked.count(cover_seen) == 1`: measured as one ask each in every profile (`diag-v8.txt:10-11`, `:13`); the counts are taken before any lane calls `fit_handback` or the router, which ask the masker again. **Look here first if the first run fails: the `count(cover_seen)` line** (the one premise whose operand, `cover_seen`, is computed by the test rather than taken from the measurement; if the module's coverage text differed from `mask_text(NOT_COVERED).text`, this line, not the walk, would fail; report the actual `asked` entries that start `<secret:cover>`).
- *T65's walk.* The skip changes no outcome on the correct module: the empty leaf of T65's frames (w.txt's diff, `$.files[6].diff`) passed the old walk (a pass over the empty string gives it back unchanged).
- *T67.* Each premise is a measured value (`diag-v8.txt:35-42`): the diff lengths `[6047, 6047, 6047, 0]`; four `modified`; the one empty leaf `$.files[3].diff`; the K places exactly the four statuses (`_k_places`, the helper T65 uses); 23 string leaves, 18 neither K nor empty; d.txt `truncated` true with the one note; `complete` true and no problem; none of the 18 changed or failed by one more real pass. The test writes the files as the diagnostic does (`f"old-{letter * 3000}\n".encode()` equals the diagnostic's `b"old-" + letter.encode() * 3000 + b"\n"`), through the same helpers (`_registered_masker`, `_tracker`, `_write_turn`), with `tmp_path` as the display root (the registry's store folder, `registry-store`, is no tracked file). **By reading only, so look here first if the first run fails: the registered-form line** `[form for form in forms if form in leaf] == []` (the diagnostic did not compute `secret_forms`; by reading it holds, since a settled leaf holds no form the masker masks, and the forms of `modified` under `secret_forms`, `secret_masking.py:124-151`, are the word itself and encodings with upper-case letters or `=`, none of which a lower-case hex hash, a diff of `old-`/`new-` lines or the masked text can hold).
- *Speed.* T67 is one turn of four 3,004-character lines and about 50 masking calls; T65 gains three masking calls per profile. Both within a second or two, single process.

**Cost (v8).** No executable change, so B5, B6 and B7 should equal round 8's within noise; they are re-run on the rebuilt candidate and recorded.

## 2f. Round 9: a bus that forwards to peers gets no turn diff (brake decision `s2brake9`, 2026-12-22, #1535 comment 7969708721)

**Design holds.** R9-1 comes from what the router is given (a peer's result enters `_run_build`'s selection at `routers/build.py:459-465` without provenance), not from how `turn_diff.py` builds a hand-back; the module's families have had no finding from round 6 to round 9, and the repair needs no module change. **Decision: continue**, one router-only repair plus R9-2's premise, then round 10 as a review of the whole candidate (section 8). Round 9 (`gpt-6.1-sol`, 2026-12-22, the v8 candidate staged in `G:\tmp\bld-ad1332s2r9`, tree `2b764e68fb7b73078c817f22f05a0f26fb0b5f1c`, base `88e5c6dff`, size findings 0) ended NOT READY with two findings:

| Finding | Severity, reach, regression | Repair (v9) | Tests | Mutants |
|---|---|---|---|---|
| **R9-1**: with federation wired, a peer's native-build result is selected by the router and its `turn_diff`, made under the peer's masker, is handed on; a value only the origin registered stays in `files[0].diff` and `text` (the reviewer's `probe_provenance_chain.py`: 2 leaves in the fast frame, 1 in the fitted frame) | P2 (reclassified from P1 by `s2brake9`), ordinary in a non-default setup (federation is off by default, `config.py:2488`; it needs a wired runtime, a peer's build winning the selection and an origin-only value in the peer's changed text), not a regression | the gate in `_with_turn_diff` (Q-17a); property (e) by provenance (below); the trade-off stated here, in section 8, the PR paragraph and the trackers; the ingress itself is #2238 | T68 (2), T69 (5); the six fake lines | M126, M127 |
| **R9-2**: T67 stays green with its one registration (`word=modified`, test line 2484) removed: the registered-form walk then checks an empty form set | P3, ordinary, a regression of v8's T67 | before the turn T67 asserts that a real pass over `modified` succeeds and gives exactly `<secret:word>`; after `forms` is built it asserts `modified` is in it | T67 | none (M124's killers are T66, T65 and T62, section 7) |

**The gate (Q-17a v9).** Straight after the `"turn_diff" not in result_data` check, `_with_turn_diff` returns `payload` unchanged, with one constant debug line, when `rt.intent_bus.forwards_to_peers is not False`. `IntentBus.forwards_to_peers` is public and returns `self._federation_fn is not None` (`mesh/intent.py:1020-1029`), the condition under which `broadcast` appends peers' results (`:1518`, `if federated and self._federation_fn:`; `_run_build` calls `broadcast(intent)` with the default `federated=True`, `routers/build.py:459`). It reads local wiring only, so a peer cannot set it, unlike a result's `agent_id`, which is whatever the peer sends (`federation/bridge.py:1251-1258`). Only the value False keeps the key: any other answer (None, 0, an empty or any other text, True) leaves it out. The rest of the event is untouched; no K text is masked again (decision `s2brake7`).

**A runtime without an intent bus (the request's question).** The gate reads `rt.intent_bus.forwards_to_peers` directly, with no `getattr` default. `_with_turn_diff`'s one caller, `_run_build`, has already called `rt.intent_bus.broadcast(intent)` (`routers/build.py:459`) before the emit (`:504`), so every runtime that reaches the gate in production has a bus, a real `IntentBus` whose property answers a bool. A default would be the defensive-`getattr` anti-pattern for a stable public API and would choose silently between keeping and leaving out the key. A runtime whose bus lacks the attribute raises `AttributeError`, which inside `_run_build`'s `try` becomes the existing BUILD_FAILURE event: no turn diff leaves. So every test runtime that reaches the gate states the single-node answer (the six fake lines below), and a scratch probe that calls `_with_turn_diff` with a runtime lacking `intent_bus` must give it `intent_bus=SimpleNamespace(forwards_to_peers=False)` (B6, section 8).

**The trade-off (stated in sections 3, 8 and 10 and in Q-K1 and Q-K2).** A runtime with federation wired gets no `turn_diff` in its `build_generated` event, a local build's included, until #2238 gives a result its provenance. Single-node behaviour, the default, is unchanged. `run_build`'s return and `BuilderAgent.act`'s result still carry the key in process (they are this runtime's own); only the event, the one place a peer's result can reach, loses it. No control is weakened: the gate removes a carrier. Rejected, one line each: masking the incoming hand-back again with the origin's masker (it cannot repair the fields `_from_dict` keeps, round 9's report, and it would mask K texts against `s2brake7`); a provenance mark on `IntentResult` or a mask at the bridge (a public type change at the federation ingress, which #2238 owns); dropping the whole event (it would lose `file_changes`, which the event carried before S2).

**Property (e), by provenance (v9; replaces the round-9 brief's item (e)).** The key `turn_diff` reaches the `build_generated` event only from this runtime's own `finish`, under its own masker, on a bus that does not forward to peers. The four literal writers stay as round 9 confirmed them: `native_builder.py:226` (the one source, `turn_diff.to_dict()` under the executor's masker, the runtime's one), `builder.py:2590` and `:2675` (copies of a result) and `routers/build.py` `_with_turn_diff`'s fitted copy (v8 `:402`, v9 `:408`). The generic ingress round 9 found, production transport decoding (`federation/transport.py:312`, `nats_transport.py:303`, as round 9's report cites them; not re-read here), `FederationBridge.forward_intent` (`federation/bridge.py:1251-1258`), `IntentBus.broadcast`'s extend (`mesh/intent.py:1518-1524`) and the router's string decoder (`routers/build.py:489-496`), can put a peer's result in the selection only when a federation handler is wired, exactly when `forwards_to_peers` is True; the gate shuts that path off from the key, so it reaches no S2 output. The ingress (a mask on receipt, or a provenance mark set by the bridge) and the relaxing of this gate are #2238's (filed 2026-12-22 under `s2brake9`'s filing decision; no BF number is allocated here). `description` already carries the request text unmasked in the same event (`routers/build.py:507`), a pre-S2 field, also #2238's.

**The debug line is a constant.** T46 requires every logger call of `_with_turn_diff` to pass constants only and no keyword (test lines 1548-1553; rule 1, section 2a), so the line names the step and the reason and carries no build id. The router's lines in rule 1's table become three: the two warnings and this debug line.

**Correction of the decision's T69 wording.** `s2brake9` gave T69 "a truthy non-bool" answer; under M127's truthiness test such an answer also leaves the key out, so it cannot kill M127. T69 takes the falsy answers that are not False (None, 0, the empty text) as M127's killers, keeps a truthy non-bool (1) for the default-to-absent property, and False as its control.

**The census (v9).** `turn_diff.py` does not change: Q-1 is byte-identical to v8's, so the block `census turn_diff.py v6` (91 rows, 92 sites) stays verbatim; `census_v6.py` runs again only as the build script runs it on every build, and must pass unchanged. The census and section 2e's construction census cover `turn_diff.py` only; the router's new lines build no string handed out (a return of `payload` as given and a constant log line), so they add no row and no site.

**The test file's changes (Q-18 v9).** Test lines 1 to 2,228 equal round 7's except five lines; lines 2,229 to 2,508 equal v8's except one line and three inserted; after them T68, T69 and two names are appended:

| v8 test line | v8 text (exact) | v9 text (exact) |
|---|---|---|
| 320 (`_streamed`; T55, T56, T63, T65, T66) | `    routed = build_router._with_turn_diff({"turn_diff": net}, SimpleNamespace(secret_masker=masker), payload)` | `    routed = build_router._with_turn_diff({"turn_diff": net}, _local_runtime(masker), payload)` |
| 583 (T8) | `        intent_bus=SimpleNamespace(broadcast=broadcast),` | `        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),` |
| 1122 (T37) | the same as 583 | the same as 583 |
| 1205 (T39) | the same as 583 | the same as 583 |
| 1414 (T44 router-seam) | `        routed = build_router._with_turn_diff({"turn_diff": handback}, SimpleNamespace(secret_masker=masker), payload)` | `        routed = build_router._with_turn_diff({"turn_diff": handback}, _local_runtime(masker), payload)` |
| 2405 (T65, the router-fit lane) | the same as 320 | the same as 320 |
| after 2484 (T67), two lines | | `    check = masker.mask_text("modified")` and `    assert not check.failed and check.text == "<secret:word>"  # premise (v9, R9-2): the registry holds the status word` |
| after 2504 (T67), one line | | `    assert "modified" in forms  # premise (v9, R9-2): the walk below checks the forms of the registered word` |

`_local_runtime(masker)` is defined after T67 (the appended block): a module name is looked up when a test runs, so the three direct calls may name it, and each of their lines gets shorter. The file grows from 2,508 to 2,610 lines (3 inserted in T67, 99 appended), 69 test functions and 146 cases. So the review brief's invariant "the first 2,228 lines equal round 7's" becomes "the first 2,228 lines equal round 7's except lines 320, 583, 1122, 1205 and 1414". The request's measured fact, "the six fake lines are in the first 2,228 lines", holds for five: line 2405 is T65's, after line 2,228. Grep of the v8 test file for `_with_turn_diff\(|intent_bus=` gives exactly these six lines (section 15, v9), and Grep of `tests/` for `turn_diff` gives this file only, so no other test reaches the gate.

**Why the other fakes need no edit.** The gate comes after the key check, so a call without the key never reads the bus: T8 `without` (its result lacks the key) and every `_run_build` caller outside this file (none carries `turn_diff`, A39). T8 `with-a-net-diff`, T37 (2) and T39 (2) carry the key through `_run_build`, so their bus states `forwards_to_peers=False`; without it each would end in BUILD_FAILURE and fail at its `[payload] = ...` line, not at its claim.

**T67's, T68's and T69's premises, and how each was checked by reading (no line of v9 was run in this call).** Each premise is written to fail on its own line when its setup is removed; to check one, remove the setup named and run the test alone (`-n 0`): the first failure must be at that premise's line.
- *T67 (R9-2).* `check = masker.mask_text("modified")` with `("word", "modified")` registered: T66 asserts the same value at test line 2462 and ran green on the round-8 candidate (138 passed, section 6), so `<secret:word>` is measured, not read. Remove the registration at line 2484 and the first failure is the new assert (v9 line 2486); the `forms` line after the walk's set (v9 line 2507) is a second guard. **Look here first if T67 fails:** v9 line 2486.
- *T68.* By reading and by the round-9 probe, which ran the same construction (`probe_provenance_chain.py:101-108`: `_registered_masker` with `("origin", VALUE)` masks it to `<secret:origin>`; with no value it leaves it): the two masker premises. The peer's hand-back holds the value in `files[0].diff`: the probe measured that leaf on the same tracker path (its violations `$.files[0].diff`, `$.text`). `bus.forwards_to_peers is True` after `set_federation_handler(forward)`: `mesh/intent.py:1029`, `:1915-1917`. `asked == ["local", "peer"]`: `broadcast` waits for the local handlers' tasks (`:1453-1467`) before it calls the federation handler (`:1518-1524`); remove the `subscribe` line and the list is `["peer"]`, remove `set_federation_handler` and it is `["local"]` (the `forwards_to_peers` line fails first). The router's selection: the first result with `success` and a result (`routers/build.py:462-465`), the local one first; so `llm_output` is `peer` when the local builder fails and `local` when it succeeds. The control: `_with_turn_diff(chosen, _local_runtime(origin_masker), rest)` keeps the key, the same dict, by the fast path T65's router-fast lane measured (`fit_handback` returns its input when it fits). The event's exact payload: `_run_build`'s nine keys (`routers/build.py:504-514`; `BuildRequest.ad_number` defaults to 0, `api_models.py:120`; the message's dash is U+2014, written `chr(0x2014)`). By reading only: that `IntentBus(SignalManager())` and a plain list from the federation handler need nothing more (the probe ran the same bus, and `broadcast` reads `peers_admitted` with `getattr`, `:1525-1526`); **look here first if T68 fails:** its `asked` line (v9 test line 2582: a bus that does not reach the federation handler) and then the `llm_output` line (2585). The other premise lines: the maskers 2544-2545, the value in the peer's diff 2554, `forwards_to_peers` 2577, the control 2588; the claim 2589 and the payload 2590-2594.
- *T69.* `fit_handback` hands `{"files": [], "text": "T"}` back as it is (T8 `with-a-net-diff` asserts `is net` on the same value, green on the round-8 candidate); `secret_masker=None` gives `secret_masker_of` None (`secret_masking.py:206-213`). No premise can be removed: each case is one call. **Look first, if it fails:** `false-control` (v9 test line 2608; it would mean the gate fires on False).
- *Speed.* T68: two one-file turns and one broadcast; T69: five calls. Each well under a second, single process.

**Which earlier killers still discriminate (read on Q-17a v9 and Q-18 v9; the rerun confirms).** The fake lines give the gate the single-node answer, so each test reaches the router's lines after the gate as in v8:

| Mutant (target) | Killers (section 7) | Under v9 |
|---|---|---|
| M15 (`if True:` for the key check, v9 router line 385) | T8 with-a-net-diff, T37 room-for-the-entries | unchanged: both carry the key on a bus answering False, so the mutant returns the payload without it; T68's control and T69 false-control also fail |
| M56 (`if False:` for the size check, v9 line 410) | T39 hand-back-refused | unchanged: line 1205's bus answers False, so the fit and the measure run |
| M57 (`if False:` for `base is None`, v9 line 396) | T39 event-refused | unchanged: the mutant raises a `TypeError` inside `_run_build`, BUILD_FAILURE, and `[payload] = ...` fails |
| M58, M59 (`_stream_frame_bytes`, v9 lines 369-370, not moved) | T37 room-for-the-entries | unchanged: line 1122's bus answers False |
| M92 (the router's adapter, v9 line 403) | T44 router-seam | unchanged: line 1414 passes `_local_runtime(masker)`, the masker as before |
| M124 (`turn_diff.py`) | T66, T65 modified and withheld, T62 all | unchanged: T65's router lines reach the same fit; T67 is no killer |

No mutant's old text lies in a changed line: the router's changed lines are one docstring line (v8 `:382`) and four inserted lines, and no old text of section 7 is in them (A40); the test file holds no mutant text.

**Cost (v9).** The gate is one attribute read per native build whose result has the key. B5 and B7 do not reach the router and need no rerun (the module is v8's); B6 runs again with its runtimes given `intent_bus=SimpleNamespace(forwards_to_peers=False)`, and should equal its v8 run within noise.

## 2g. Round 11: the post-CI repair (decision `s2ci1`, 2026-12-23)

**Design holds.** The failure is the one place that broke the module's own never-raise rule (the tracker never raises into the loop: rule 3, D3, property (7)): v9 `turn_diff.py:591`, `self._root = os.path.realpath(display_root) if display_root is not None else None`, was the only unguarded OS call in an entry point, while `note_call` (v9 `:621`, `:644`), `note_outcome` (`:659`), `finish` (`:688`), `_policy` (`:728`), `_permitted` (`:739`) and `fit_handback` (`:903`) each catch and call `_logged` (A42 shows the enumeration). The repair applies that rule; it changes no contract choice, no public signature and no `build_generated` field. **Decision: continue**, round 11 as a delta review (section 8). The evidence: run 51215996248 of PR #2225, shard 2, job 158194026756, `2 failed, 21268 passed`; the two nodes `test_ad1200_repository_instruction_wire.py::test_native_unusable_workdir_preserves_existing_request[bad\x00path-False]` and `[bad\x00path-True]` (the parametrize at `test_ad1200_repository_instruction_wire.py:353`), traceback at `turn_diff.py:591`; `run_build` builds the tracker for any `work_dir` (`native_builder.py:178-181`, `display_root=Path(work_dir) if work_dir else None`). Shards 1 and 3 passed, and shard 2 failed only those two nodes, so every other test of the batch ran green on Linux.

| Finding | Severity, reach, regression | Repair (v10) | Tests | Mutants |
|---|---|---|---|---|
| **CI-1**: on POSIX `os.path.realpath` raises `ValueError` for a `display_root` holding a NUL character, and `TurnDiffTracker.__init__` let it out of `run_build`; the pinned AD-1200 node fails | P2, ordinary (an unusable `work_dir` reaches `run_build`, and AD-1200 pins that the build goes on), a regression of slice 2 | the guard in `__init__` with the label `root`, and the class docstring's clause (Q-1 v10, places 3 and 4 below) | T45 root, T46 (ten labels), T70 (2) | M128, M129 |
| **CI-2**: `_read_side` caught only `FileNotFoundError`; on POSIX a target whose parent is a regular file raises `NotADirectoryError`, which `note_call` turned into a tombstone and `RECORD_PROBLEM` where Windows reads it absent: a degraded diff on one platform, not a wrong one (found by the audit by reading, not by the CI run; checked through a stand-in, T71) | P3, ordinary (POSIX only), not a regression of a review round | `except (FileNotFoundError, NotADirectoryError): return _ABSENT` and two docstring lines (places 1 and 2) | T71 (2) | M130 |

**The cause (CI-1).** `ntpath.realpath` catches the `ValueError` of an embedded NUL and makes the path absolute (GH-108248, for gh-106242, in 3.12 and backported to 3.11); `posixpath.realpath` still raises it (gh-117596; both checked 2026-12-22, and the POSIX half shown by the CI run 51215996248). So neither the Windows gate nor any Windows review could see it: the host hides an exception class only POSIX raises. **CI-2's reading:** ENOTDIR from `stat` means that a component of the path is not a directory, so no file can be there, and `absent` is the correct reading, the one Windows gives (`os.stat` of such a path raises `FileNotFoundError`, winerror 3, measured on the orchestrator's Windows host; the POSIX class is by documented semantics, not measured). Every other `OSError` (`PermissionError`, ELOOP, ENAMETOOLONG) is still a tombstone at the first touch (`record`) or a comparison failure at the end (`compare`), as in v9 (by reading the module; which class each platform raises for those cases is the audit's ELOOP and ENAMETOOLONG row below).

**Rejected forms (decision `s2ci1`, one line each).** `os.path.abspath` in place of the guard: a work directory reached through a symlink would then fail `relative_to`, and every path would be shown whole. A problem when the root is dropped: whole paths are no loss (`_shown` already shows a file outside the root whole, and rule 1 masks it as before), so the diff stays complete. A shared label with another site: one label per site is the policy T45 and T46 pin, hence the new label `root`.

**The repair (Q-1 v10 against v9's 905-line module, blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`; four zero-context hunks, numstat `11 4`, the module 912 lines).** Each `-` line is v9's, each `+` line v10's, exactly:
```text
@@ -237 +237,2 @@
-    No read here is unbounded."""
+    No read here is unbounded. A path under a regular file is absent too (POSIX raises ``NotADirectoryError`` for it,
+    Windows ``FileNotFoundError``), so the same turn gives the same hand-back on both."""
@@ -240 +241 @@
-    except FileNotFoundError:
+    except (FileNotFoundError, NotADirectoryError):
@@ -574 +575,2 @@
-    for each phase; ``display_root`` is the directory paths are shown relative to; ``masker`` (the run's masker,
+    for each phase; ``display_root`` is the directory paths are shown relative to (one whose real path cannot be found is
+    logged and dropped, so paths are shown whole); ``masker`` (the run's masker,
@@ -591 +593,6 @@
-        self._root = os.path.realpath(display_root) if display_root is not None else None
+        self._root: str | None = None
+        if display_root is not None:
+            try:
+                self._root = os.path.realpath(display_root)
+            except Exception as exc:  # POSIX raises ValueError for a NUL character, Windows does not: paths show whole
+                _logged("root", exc)
```
**Line map, v9 to v10 module lines:** 1-236 the same; 237 becomes 237-238; 238-573 add 1; 574 becomes 575-576; 575-590 add 2; 591 becomes 593-598; 592-905 add 7. Module line numbers in sections 2a to 2f, 5, 7 and 15 are v9's unless marked v10.

**The tests (Q-18 v10 against v9's 2,610-line file, blob `33603d42e6e1d4c3010b690ed65cb8a0f755b4d6`; three zero-context hunks, numstat `75 3`, the file 2,682 lines).** `@@ -1457,2 +1457,2 @@`: `_LOG_LABELS` gains `"root"` in second place (ten labels) and its comment says "ten". `@@ -1501 +1501,4 @@`: T45 builds its tracker inside `with monkeypatch.context() as scope:`, which for the label `root` only sets `os.path.realpath` to raise the case's `PermissionError` (the constructor's step only; `note_call` and `finish` then use the real function). `@@ -2610,0 +2614,69 @@`: T70 and T71, the last two functions of the file:
- **T70** `test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works` (cases `stand-in`, and `real` with `skipif(os.name != "posix")`): the stand-in makes `os.path.realpath` raise `ValueError("lstat: embedded null character in path")` for a path holding a NUL character, as POSIX does (the CI run 51215996248); the real case calls the real function. Premise: `os.path.realpath(Path("bad\x00path"))` raises `ValueError` (test line 2638). Then the one log message is `AD-1332 S2: the turn diff's root step failed (ValueError)`, the turn is tracked (`complete` True, no problem), and the entry's path is the whole real path, `modified`.
- **T71** `test_a_path_under_a_regular_file_is_absent_on_every_platform` (cases `stand-in`, and `real` POSIX-only): a regular file `f` and the target `f/child`; the stand-in makes `os.stat` raise `NotADirectoryError(20, ...)` for the target's real path, as POSIX does (by documented semantics, not run). Premises: `os.stat(shown)` raises `NotADirectoryError` (the `pytest.raises` at test line 2675, the call at 2676; without the stand-in on Windows the first failure is at 2676), and `note_call` returns keys (line 2679). Then, after a failed write: no entry, no problem, `complete` True.
- **Measured on Windows by the orchestrator, one pytest process at a time (no POSIX run exists):** T70 and T71 2 passed and 2 skipped (the `real` cases); the whole file 149 passed and 2 skipped, with and without the stand-in plugin `G:\tmp\ci2225\emu_posix_nul.py`; `tests/test_ad1200_repository_instruction_wire.py` under the plugin 56 passed (at the head under the plugin: the CI's two failures). **Red before** (the module reverted to the head, the v10 tests kept): T70 `stand-in` fails with `ValueError: lstat: embedded null character in path` at `turn_diff.py:591`; T71 `stand-in` fails with a `withheld` entry for `f/child` (`UNRECORDED_NOTE`) and the log line `the turn diff's record step failed (NotADirectoryError)`. Before `_LOG_LABELS` held `root`, T46 failed on the new site. Measured in the campaign rerun (v11; v10 had it by reading): red-before exactly 4 failing cases (T45 root, T46, T70 stand-in, T71 stand-in).
- **The `real` cases run only on Linux CI,** so the next CI run is their evidence: `tests/test_ad1332_s2_turn_net_diff.py::test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works[real]` and `::test_a_path_under_a_regular_file_is_absent_on_every_platform[real]`. On Windows the `real` case of T71 would fail at its premise: `os.stat(shown)` raises `FileNotFoundError` (winerror 3) at test line 2676, not the `NotADirectoryError` its `pytest.raises` at line 2675 expects (measured by round 11 and on the orchestrator's host). That is why it is POSIX-only, and why only the `stand-in` case proves red-before there; on POSIX the `real` case of T70 is the AD-1200 premise itself.

**The census (v10).** The block `census turn_diff.py v6` stays verbatim (91 rows, 92 sites). The new lines hold no site of its kinds: `os.path.realpath(display_root)` is a call of an attribute named `realpath`; `_logged("root", exc)` is a call of the name `_logged` (the `log` kind is a call of an attribute on the name `logger`, and the one such call, C23, is inside `_logged`); `str | None` is a `BitOr`, not an `Add`; the `except` tuple is a `Tuple`; the docstring lines are constants. No row's expression occurs in the new text (compared by reading with the 91 expressions; the nearest, C06's `MAX_TEXT_BYTES + 1)`, is not in it), and rule 6 holds (no masker call is added). The script runs again because the blob changed, and must pass unchanged; it matches rows by text, so the moved offsets need no row change. Rule 1's `_logged` census (section 2a) has ten sites and ten labels; T46 is its scan.

**The audit by reading (decision `s2ci1`; nothing executed on POSIX; v11, decision `s2ci3`: each row names its basis).** For each OS call of the module, the exception class (POSIX-only unless marked) and where it goes:

| Call (v10 line) | Exception class (POSIX-only unless marked) | Result |
|---|---|---|
| `realpath` in `__init__` (`:596`) | the NUL `ValueError` (the CI run 51215996248) | CI-1: caught, `root`, the root dropped (T70) |
| `realpath` in `note_call` (`:639`) | the NUL `ValueError` (the CI run 51215996248); `UnicodeEncodeError` for a lone surrogate outside U+DC80-U+DCFF (surrogateescape encodes those; by reading) | caught at `record`, key None, a problem only (rule 3); for `apply_patch`, a NUL path is also left out by `ApplyPatchTool.effect_targets` (T11) |
| `os.stat` in `_read_side` (`:240`) | ENOTDIR (POSIX by documented semantics; Windows raises `FileNotFoundError`, winerror 3, measured on the orchestrator's host) | CI-2: absent (T71) |
| `os.stat` in `_read_side` (`:240`) | ELOOP, ENAMETOOLONG | on POSIX each is a plain `OSError`, a tombstone at the first touch or a comparison failure at the end (by reading); on Windows a 300-character component raises a plain `OSError` too (winerror 123, errno 22, measured on the orchestrator's host, 2026-12-23 UTC), so the same handler on both; not measured: a path past the total-length limit (by reading, CPython's error map turns ERROR_FILENAME_EXCED_RANGE into ENOENT, so Windows may read it as absent, the poorer diff then on POSIX, not a wrong one) and ELOOP (no symlink privilege on the host; by reading a plain `OSError` on both): recorded, not repaired |
| `open` in `_read_side` (`:246`) | `IsADirectoryError` (a file replaced by a directory between the stat and the open; by reading) | a tombstone or a comparison failure on both platforms (Windows raises `PermissionError`, errno 13, for `open(<directory>, "rb")`, measured on the orchestrator's host, 2026-12-23 UTC): recorded, not repaired |
| `os.path.normcase` in `note_call` (`:640`) | identity on POSIX and on macOS (by reading the standard library source) | correct on Linux; on a case-insensitive macOS file system one file could get two keys; no deployment uses macOS: recorded, not repaired |
| `_shortened` (C18) | a lone surrogate (either platform) | handled: it hashes `path.encode("utf-8", "surrogatepass")` |
| `_wire_bytes` (`:363`) | a lone surrogate (either platform, not POSIX-only) | not handled: strict `.encode("utf-8")` raises `UnicodeEncodeError` and the stream refuses such a string (`wire_string_invalid`, round 11); `finish()` returns only the problem `the turn diff could not be built` (the accepted limitation, line 57, D2a): recorded, not repaired |

The rows marked recorded, not repaired, go to section 11 and the #1535 follow-up comment (section 12); the `_wire_bytes` row is D2a, already in section 11 and section 17. **The lesson** (for the wave's follow-up and the orchestrator's report; no standing-order change): a Windows-only gate and review host cannot see an exception only POSIX raises; the remedy is a stand-in case that runs everywhere plus a POSIX-only real case, as T70 and T71 have. A pre-push Linux focused check (WSL, for example) is considered and left for the Captain's factory recommendations after 12-11.

**What does not change in v10.** Q-2 to Q-17c (every other C1 file is v9's, byte for byte), the `TurnDiffTracker` signature, `to_dict`'s form, the `build_generated` key and its fit, the `_logged` format string, `native_builder.py`, the census block, rule 6, section 2f's gate. **Cost:** one `try` per tracker construction; none per read.

**v11 (decision `s2ci3`, 2026-12-23): round 11's three findings and E-1, all prose.** Round 11 (GPT, a delta review of v10; candidate `G:\tmp\bld-ad1332s2r11`, staged tree `00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1`) found no runtime defect: CI-1 and CI-2 hold by reading and stand-in runs, the census passes (91 rows, 92 sites), and the rerun of section 7 (v10) killed all 16 with a clean control. Its three findings, each P3, ordinary reach, a regression of the v10 amendment's prose, no size finding, and the fourth claim of the same kind (E-1), are corrected in the text only:

| Finding | What v10 said | v11 |
|---|---|---|
| R11-1 | the audit's last row: `_shortened` and `_wire_bytes` handle a lone surrogate (`surrogatepass`) | two rows: `_shortened` hashes with `surrogatepass`; `_wire_bytes` (`:363`) is strict and the whole diff becomes one problem (D2a, recorded) |
| R11-2 | the Linux CI found CI-1 and CI-2 (header `Kind`, the CI-2 row, section 4 item 4, Q-K2, sections 10 and 12) | the CI run found CI-1; the audit by reading that followed found CI-2, checked through a stand-in (T71) |
| R11-3 | T71's `real` case would pass on Windows | it fails at its premise call, test line 2676 (`FileNotFoundError`, winerror 3), measured by round 11 and on the orchestrator's host |
| E-1 | ELOOP and ENAMETOOLONG: the same class reaches the same handler on both platforms (sections 2g, 10, 11, 12) | the claim with its basis: a 300-character component measured on the orchestrator's host (a plain `OSError`, winerror 123, errno 22, as POSIX's ENAMETOOLONG is), so the same handler; a path past the total-length limit and ELOOP not measured; recorded, not repaired |

**What stands:** `turn_diff.py` (blob `f88d86493e10`, 912 lines) and the test file (blob `704fa054de2f`, 2,682 lines) do not change (Q-1 and Q-18 are byte-identical to v10's), so the campaign of record, F1, F2, the census and the red-before stand. Only F3 runs again, after the ledger pair is regenerated, because Q-K1 and Q-K2 change. Recorded, not repaired (decision `s2ci3`, (d)): ELOOP and ENAMETOOLONG (the row above), D2a, and T70's docstring saying "since CPython 3.12" while the change was backported to 3.11 too (narrower but true; the test file stays as it is).

## 3. Acceptance with tests (each line: the property, its test, its mutant)

- [ ] Acceptance 5, the hand-back half and the review API: edit, patch (update CRLF, add, delete, change and change back), write: the net diff equals the disk, reaches the hand-back, and reaches the review prompt when a caller passes it. T1; M1, M2, M9, M18, M20, M21, M22, M23, M24, M30. **The review-brief half is not met by S2** (D4, section 12).
- [ ] A turn with no tracked call returns the four keys. T2.
- [ ] A file the read policy refuses is withheld, with no hash, though `edit_file` changed it. T3; M5, M29. At every point (first touch; the end, with a real `ReadFloor` whose roots changed; no policy, which is also a problem): T16 (3); M5, M6, M28, M47, M48.
- [ ] Every handed-out string built from private input is masked with the run's masker (path, diff, notes, text; v7, section 2e: the class K texts are handed out as they are). T4, T24, T27; M7, M8, M35.
- [ ] The loop calls the tracker before the invoke and after it, and not for an unoffered call. T5; M1, M2. The slot type check. T6; M31.
- [ ] The builder agent and the event hand it back, and not when absent. T7 (2), T8 (2); M15, M16, M17.
- [ ] The review prompt carries it, bounded, and is byte-identical without it. T9, T10; M18, M19.
- [ ] `effect_targets` names every header path, a move's destination among them. T11; M21. A path of another type is named as the tools name it (`str(path)`). T28; M22, M36.
- [ ] Changed and changed back: no entry. T12; M4. Only a failed call: hashes only. T13; M3, M26. A failed call in either order with a succeeded one: hashes only. T29 (2); M37, M38. Other tool: not recorded. T14. Targets that fail: incomplete. T15; M24. A result that cannot be read: incomplete. T34; M49.
- [ ] Endings, BOM, last line break are notes, on both sides (T17 (4); M9, M27) and on one side (T33 (4); M44, M45, M46). Not UTF-8: hashes only. T18; M13. Large: hashes only. T19; M14, M96. Round 4 (R4-2): a file that grows past the limit after its stat is hashed whole, not kept, and never read without a size. T51; M93, M94, M95, M96.
- [ ] Bounds: per file, per turn, per path count. T20, T21, T22; M10, M11, M12. Order and display. T23; M25.
- [ ] The hand-back fits the event stream: 64 files with 608-character paths pass `detach_json_value` within `MAX_HANDBACK_BYTES`, paths shortened, text cut. T25; M32, M34. The byte budget leaves the text out first, then empties diffs from the last file, then leaves files out as a problem. T26 (3); M33, M51, M52. The text cut. T36; M32.
- [ ] Off the event loop, with line limits: T30 (M39, M40); T31 (2) (M41, M42).
- [ ] `finish()` drops every byte it read. T32; M43.
- [ ] The coverage sentence names only untracked writers. T35.
- [ ] Round 2, R2-1: the `build_generated` event with the key passes the real stream's ingress and final frame when its own fields leave little room, and carries no key when they leave none; the router's measure equals the real finalizer's worst frame. T37 (2); M15, M54, M58, M59. The fit on its own: the hand-back itself, then text, diffs, files, masked; None for nothing that fits or no hand-back. T38 (4), T26 (3); M33, M50, M51, M52, M53, M55. A hand-back or an event the stream's measure refuses: no key, the event still emitted. T39 (2); M56, M57.
- [ ] Round 2, R2-2: two shortened paths with equal contents stay apart. T40; M71.
- [ ] Round 2, R2-3 and R2-4: a raised call after a success, and an unreadable result after a success, show hashes only. T41, T34; M60, M61, M63. A worker pool that refuses the job fails only that call, and the loop goes on. T42; M64.
- [ ] Round 2, R2-5: a call of an untracked tool reaches no worker. T5, T42; M62, M65.
- [ ] Round 2, R2-6: every generated sentence is masked, and a mask that raises withholds the string. T43 (5), T44 (6); M66, M67, M68, M69, M70, M72.
- [ ] Round 3, rule 1 (R3-1, R3-7): no log line holds a registered value, a path or an exception's text, on every failure path; the census holds as a scan; a mask that raises makes the result incomplete in `finish` and in `fit_handback`. T45 (9), T46, T44 (6); M73, M74, M75, M76, M77, M78, M79. v10 (CI-1, section 2g): T45 (10), the constructor's `root` site included; M128, M129.
- [ ] Round 4, rule 1's seam (R4-1, section 2b): a pass the masker reports failed withholds the string and makes the result incomplete, in `finish`, in `fit_handback`, through the native build's construction of its tracker and through the `build_generated` event's fit, with a real `SecretMasker`; no adapter translates the masker. T44 failed-outcome, native-seam, router-seam; M90, M91, M92.
- [ ] Round 3, rule 2 (R3-4, R3-5): every shown path of a turn is unique, a literal one beside a shortened one included; a shortened or renamed path flags its entry, and the flag survives the bounds. T47 (2), T48, T40, T25; M80, M81, M82, M89.
- [ ] Round 3, rule 3 (R3-3): a target that cannot be recorded does not cost the other targets' keys. T49; M83, M84.
- [ ] Round 3, rule 4 (R3-6): every rendering ends with the masked coverage sentence, within its bound. T50 (6), T1, T25, T26 (3), T36, T37, T38 (4); M32, M51, M85, M86, M87, M88.
- [ ] Round 3, rule 5 (R3-2): `TurnDiffTracker` has 13 direct methods and `_Comparison` 4; F2 clean.
- [ ] Round 5, rule 1 restated (section 2c): every string built from private input and handed out ends with a masking step (v7, v8: class A, section 2e); a value only the shortening, only the ordinal or only the text's joins make never reaches the serialized frame or the text, through the real router and stream, with a real `SecretRegistry` and `SecretMasker`; a value across a cut point is masked before the cut, in a path and in the text; a last mask past its bound withholds the path and makes the result incomplete; paths alike only as handed out stay apart, and a search with no free masked ordinal ends in a constant and `MASK_PROBLEM`; the census holds as the orchestrator's AST script reads it, and every `mask` row is a masking call. T55, T56, T57 (2), T58, T59 (3), T62 (21); M35, M67, M101 to M105, M109 to M118. R5-2.
- [ ] Round 5, rule 2 (R5-3): a path changed only by masking flags its entry, with `MASKED_PATH_NOTE`, and the flag survives the carrier's fit. T27, T61; M106.
- [ ] Round 5, rule 3 (R5-1): a file whose first read raised stays a tombstone: its key comes back, a later call that reads it does not replace it or show its text, it counts toward the path bound, a key that cannot be computed is a problem only; portable, and with a real Windows sharing violation. T49, T52, T53 (win32), T54; M97 to M100.
- [ ] Round 5 (R5-4): `finish`'s fallback keeps `MASK_PROBLEM`, with a real failing `SecretMasker`. T60; M107. Rule 4's end check: M108.
- [ ] Round 6, rule 1 (R6-1, section 2d): every mask is checked settled: a hash, a diff or a note that one more pass of the real masker would change is `MASK_FAILED_TEXT`, with `MASK_PROBLEM` and `complete` false, and no registered value is in any string of the frame through the real router and stream (T63's registries share no text with a K text; v7 states the property by provenance, section 2e); a second pass the masker reports failed withholds too; the masker is called only inside `_Masking.__call__`. T63 (4), T64, T62 only-entry; M109, M116, M117, M118, M66, M119 to M121, M123. `bound` checks only the length: T58; M104, M122.
- [ ] Round 6 (R6-2): the two production seams pass the masker's flag: with a real masker that fails on one string only, the native build's before hash and the router fit's left-out note (shown to exist first) are `MASK_FAILED_TEXT` with `MASK_PROBLEM`. T44 native-seam, router-seam; M77, M90, M91, M92.
- [ ] Round 6 (R6-3): no text claims a real masker cannot collapse numbered paths (T59's double, section 6).
- [ ] Round 7 (R7-1, section 2e): every non-empty string the module hands out (v8) is in class A (built from private input: masked last, settled, holding no registered form, within its bound) or in class K (72 data-independent texts, never masked); a registered value that is part of a K text leaves each K text as it is, at its place, with a forced failed mask, the end of the ordinal search and the fallback render, through `finish`, `fit_handback`, the router's fast path with the real ingress and final frame, and the router's own fit (v7b: in each file that remains, where the router's fit of a fallback text leaves the last file out, as measured); a status word survives a registered value and the result stays complete. T65 (4), T66; M124, M125. v7b: the module's comments at lines 33-34, 753 and 776-777 name the status words as handed out unmasked. *v8 (R8-2 (c)): v7b's claim here, that no comment of the module claims a mask for a K text, was false: `_Masking`'s docstring (`:389-396`) said every string handed out, and `_judged`'s (`:801-802`) listed the status among the fields `compared` masks. v8 rewords both, with module lines 33-34 and `compared`'s docstring (`:775-781`), section 2e.*
- [ ] Round 8 (R8-1 to R8-3, section 2e, v8): the empty string, wherever it appears (`:536`, `:560`, `:796`), is outside the property, and an ordinary turn whose last diff the turn's bound leaves out is complete, with every other leaf a K text or settled holding no registered form (T67); T65's two setup strings are shown not to settle before the run, and the module's asking for each is checked after it (T65 (4)); the module's comments state the property by provenance and `compared`'s condition for None is narrowed to both sides read (twenty docstring lines, section 8's Q-1 check). No mutant is added (section 7).
- [ ] Round 9 (R9-1, R9-2, section 2f, v9): property (e) by provenance: the `build_generated` event carries `turn_diff` only from this runtime's own `finish` on a bus that does not forward to peers; with a real `IntentBus` whose federation handler hands back a peer's hand-back holding an origin-only value, the event carries no key whether the router selects the peer's result or a local one, and is otherwise the event the router builds for that result (T68 (2); M126); only the answer False keeps the key (T69 (5); M126, M127). The trade-off: a federation-wired runtime gets no turn diff, a local build's included, until #2238 lands; single-node behaviour is unchanged. T67 asserts its registration before the turn (R9-2).
- [ ] Round 11 (CI-1, section 2g, v10): the tracker's constructor never raises: a `display_root` whose real path cannot be found (on POSIX, one holding a NUL character: the CI run 51215996248) is logged by its label `root` and the exception's type only and dropped, the turn is tracked as usual and its paths are shown whole; `run_build` goes on with such a `work_dir` (the AD-1200 node, on Linux CI and under the stand-in plugin on Windows). T70 (2), T45 root, T46; M128, M129.
- [ ] Round 11 (CI-2, section 2g, v10): a target under a regular file is absent on both platforms (POSIX `NotADirectoryError`, by documented semantics and a stand-in; Windows `FileNotFoundError`, measured on the orchestrator's host): a failed write to it leaves no entry and no problem; every other `OSError` of a read is still a tombstone or a comparison failure. T71 (2); M130.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body holds the line `Refs #1535.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:132-138` matches.

0. **C0, the contract.** Subject: `Build prompt for the per-turn net diff of #1535, slice 2`. Path: `prompts/ad-1332-s2-turn-net-diff.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-17c (with Q-3a and Q-5a in their places), `git add` the 8 C1 paths, run F1, F2, B5, B6 and B7 (section 8). Subject: `Native build: the net diff of its write calls reaches the hand-back and gains a review input (#1535)`. Body: a tracker armed on the agentic loop through a data descriptor records the files each write_file, edit_file and apply_patch call names before it runs and compares them with the disk when the run ends, both in a worker thread with line limits; one entry per changed file with before and after SHA-256, a unified diff over lines without their endings and notes for endings, BOM and the last line break on either side, bounded per file, per turn, in files, in path length (a shortened path keeps the start of its SHA-256), in rendered text and in serialized bytes; the build_generated event fits it into the room its own fields leave of the event stream's frame, measured on the actual event, text first, then diffs, then files, so the key never makes the stream drop the event; a file read_file's policy refuses, composed again for each phase, is withheld with no hash, text is shown only for a file a call succeeded for and no call failed for (a returned error, an unreadable result or a raised invocation), every string built from private input and handed out, generated sentences included, is masked with the run's masker, and the recorded bytes are dropped when the comparison ends; only a call of a tracked tool reaches the worker thread; run_build returns it as turn_diff when the turn called one of the three tools, the builder agent and the build_generated event hand it back, and the code reviewer takes it as an optional turn_diff_text that no production call passes yet; apply_patch names its files through effect_targets; a failure is logged with a constant step label and the exception's type name only, a mask that raises makes the result incomplete, every shown path of a turn is unique and a changed one is flagged, each target of a call is recorded on its own, and every rendering ends with the coverage sentence; the tracker and the event's fit take the run's masker with its own protocol, so a masking pass the masker reports failed makes the result incomplete, and a file is read at most MAX_TEXT_BYTES + 1 bytes at once, so one that grows after its stat is hashed whole and not kept; every string built from private input is built first and masked last, and every mask is checked settled, one more pass leaving it unchanged, a built path or text being checked within its bound too, so no shortening, ordinal, join or masking pass can hand out a value the mask would catch; every other non-empty string handed out is one of an exhaustive list of texts that depend on no data (the failure texts and the four status words) and is never masked, since masking one would reveal a value by its place in public text, and the empty string (the diff a bound left out, or that of a file shown without text) holds no character and is handed out as it is, outside the property; any change to a shown path flags its entry; a file whose first read raised stays tracked and withheld whatever later calls do; the fallback of finish keeps the masking problem; the build_generated event carries the turn diff only on a runtime whose intent bus does not forward to peers, since with federation wired the selected result may be a peer's, made under the peer's masker, so a federation-wired runtime gets no turn diff in that event, a local build's included, until the federation ingress gives a result its provenance (#2238); 69 new test functions (146 cases). Paths: `src/probos/cognitive/swe_harness/turn_diff.py`, `src/probos/cognitive/swe_harness/agentic_loop.py`, `src/probos/cognitive/swe_harness/native_builder.py`, `src/probos/cognitive/swe_harness/tools.py`, `src/probos/cognitive/builder.py`, `src/probos/cognitive/code_reviewer.py`, `src/probos/routers/build.py`, `tests/test_ad1332_s2_turn_net_diff.py`.
2. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, run F3. Subject: `Trackers: the per-turn net diff, slice 2 (#1535)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **Diff Reviewer round 10** (GPT `Diff Reviewer`, section 8: a review of the whole v9 candidate; the one source change against v8 is the gate in `routers/build.py`'s `_with_turn_diff`, which changes what a federation-wired runtime's consumer receives), then the gate, then the PR against main.
4. **v10: C0, C1 and C2 are committed on the batch head** (`d922d0d0f` C1, `5d7c04136` C2, then the merge of PR #2225's branch `963c67126` and the ledger regeneration `aa067789e`), and the gate's Linux CI found CI-1; the audit by reading that followed found CI-2 (section 2g). **C3, the post-CI repair,** one commit on the batch head, after the slice's last Diff Reviewer round (section 8) is READY and the rerun of section 7 (v10) kills every mutant it lists (it did, before round 11): apply Q-1 v10's and Q-18 v10's hunks (the files then equal the candidate's), Q-K1's and Q-K2's lines (the `- **Change.**` line of the PROGRESS entry and the new `- **Portability.**` line of the DECISIONS entry, section 12 v10 gives both against C2), run `gen_ad_ledger.py` and F3. Paths: `prompts/ad-1332-s2-turn-net-diff.md`, `src/probos/cognitive/swe_harness/turn_diff.py`, `tests/test_ad1332_s2_turn_net_diff.py`, `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` only if the regeneration changes them. Subject: `Native build: the turn diff tracker never raises on a POSIX path (#1535)`. Body: `The Linux CI of PR #2225 failed two cases of test_ad1200_repository_instruction_wire.py: POSIX os.path.realpath raises ValueError for a work directory holding a NUL character, and the tracker's constructor let it out of run_build. The constructor now logs the root step by its label and the exception's type name and drops the root, so paths are shown whole. _read_side reads NotADirectoryError, which POSIX raises for a path under a regular file, as absent, as Windows reads its FileNotFoundError, so the same turn gives the same hand-back on both. T45 gains the root case and T46 ten labels; T70 and T71 are new, each with a stand-in case that runs on every platform and a real case that runs on POSIX only; mutants M128 to M130. The contract and the tracker entries record the repair.` then a blank line and `Refs #1535.` Then a new gate (the batch head moved) and the CI run on PR #2225, whose shard runs the two `real` cases (section 2g).

**v11 against the v10 candidate (`G:\tmp\bld-ad1332s2r11`, staged tree `00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1`):** only Q-K1 (one word of its `- **Change.**` line: `eleven review rounds` becomes `twelve review rounds`) and Q-K2 (the last sentence of its `- **Portability.**` bullet) change among the Q blocks; Q-1 and Q-18 are byte-identical to v10's, and Q-2 to Q-17c are v9's. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied (as `G:\tmp\bld-ad1332s2r12`); then the blob check of section 8 (v11): `turn_diff.py` blob `f88d86493e10d92acdc20dd1b94f31e700547c74` and the test file blob `704fa054de2f212cbcc183cbb70150c9efed2294`, equal to the v10 candidate's; then the census script (unchanged block, must pass, on the same blob); then the ledger pair regenerated and F3; then round 12 (a delta review of the prose diff); then C3 on the batch head with v11's contract, trackers and ledger pair. F1, F1b, F2 and the rerun of section 7 (v10) are not repeated: their files are the same bytes.

**v10 against the batch head (`aa067789e0754a7201f960960aaea27aed14b767`: the gated v9 candidate plus PR #2225's files; `turn_diff.py` blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`, the test file blob `33603d42e6e1d4c3010b690ed65cb8a0f755b4d6`; the repair in hand is `G:\tmp\bld-s2fix1`, detached at that head):** Q-1 (four zero-context hunks: `turn_diff.py` 912 lines), Q-18 (three hunks: the test file 2,682 lines), Q-K1 and Q-K2 (one line each) change; Q-2 to Q-17c are v9's. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied (as `G:\tmp\bld-ad1332s2r11`); then the module and test-file check of section 8 (v10), which compares both files with the repair in hand and with the head; then the census script (unchanged block, must pass on the v10 blob); then the new file's window and the AD-1200 window under the stand-in plugin (section 8, F1b); then F1 and F2; then the rerun of section 7 (v10); then round 11; then C3 on the batch head and F3.

**v9 against the round-9 candidate (`G:\tmp\bld-ad1332s2r9`, tree `2b764e68fb7b73078c817f22f05a0f26fb0b5f1c`):** Q-17a (the docstring's last line replaced by three, and four lines inserted after the key check: `routers/build.py` grows by 6 lines), Q-18 (six fake lines, three lines inserted in T67, 99 lines appended: the test file 2,610 lines), Q-K1 and Q-K2 (wording and counts) change; Q-1 is byte-identical to v8's (`turn_diff.py` blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`, 905 lines), and Q-2 to Q-17, Q-17b and Q-17c are v8's. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied (as `G:\tmp\bld-ad1332s2r10`); then the module blob check and the router check of section 8; then the census script (unchanged block, must pass); then the new file's one window (`-n 0`: 146 passed on Windows); then F1, F2 and B6; then the rerun of section 7 (v9); then C2 and F3.

**v8 against the round-8 candidate (`G:\tmp\bld-ad1332s2r8b`, tree `a6e136b043b97c56c89a8bdd4136bd01ab477da3`, the head `cc5e186dec1ed061e7ff0a3344cfd267576e0acd` of the local branch `feat/ad-1332-s2-turn-net-diff-20261222`):** Q-1 (twenty docstring lines: module lines 33-34, 389-396, 775-781, 801-803; still 905 lines), Q-18 (T65's setup, two walk lines, four comment or docstring lines after test line 2,228, and T67; the test file 2,508 lines), Q-K1 and Q-K2 (wording and counts) change; Q-2 to Q-17c are as in v7b. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied (as `G:\tmp\bld-ad1332s2r9`); then the Q-1 check of section 8 against the v7b blob `98fb7790b`; then the census script on the v8 blob (unchanged block, must pass); then the new file's one window (`-n 0`, 139 passed); then F1, F2, B5, B6 and B7; then the whole campaign (section 7, all 125, the campaign of record on the v8 blob); then C2 and F3.

**v7b against the v7 candidate (`G:\tmp\bld-ad1332s2r8`, C1 `6f07cb17e52f393feba39977ebb93aec751ba772`, staged tree `4f27f1dbd9bed13085e9fc94eb05a58f631c6f45`):** Q-1 (five docstring lines: module lines 33, 34, 753, 776, 777) and Q-18 (T65's lane loop: 8 lines replaced by 26, and one comment of T65's neutral-map premise; the test file 2,459 lines) change; Q-2 to Q-17c, Q-K1 and Q-K2 are as in v7. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied; then the check that the built `turn_diff.py` differs from round 7's (blob `89e8a9dabf17684b297e0ba6223abc3f56c61a8d`) in exactly those five lines and still has 905 lines (section 8, "Q-1 check"); then the census script on the v7b blob (unchanged block, must pass); then F1, F2, B5, B6 and B7; then the whole campaign (section 7, all 125, the campaign of record on the v7b blob).

**v7 against the round-7 candidate (`G:\tmp\bld-ad1332s2r7`, tree `a7c0011f19c7ca5ce66539ba6bb4a1aad6846105`):** Q-18 (T65, T66 and their helpers appended after T64; the file's first 2,228 lines as in v6), Q-K1 and Q-K2 change; Q-1 is byte-identical to v6's, so the built `turn_diff.py` equals round 7's (905 lines, lf-sha256 first 16 hex `6c069b52a614f59e`); Q-2 to Q-17c are as in v6. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied, then the census script runs on the unchanged module (section 2c, rules 1 to 6, the v6 block as it is), then F1, F2, B5, B6 and B7 (recorded; the module is round 7's), then the campaign for M124 and M125 only (section 7: the round-7 campaign of all 123 stays the campaign of record).

**v6 against the round-6 candidate (`G:\tmp\bld-ad1332s2r6`, tree `318dfb2857296e345c286e968d315d4038060ada`):** Q-1 (`turn_diff.py`: `_Masking.__call__`'s body and five docstrings), Q-18 (the new test file: three helpers, T44's two seam cases, T59's double's docstring, T62's new case, T63 and T64), Q-K1 and Q-K2 change; Q-2 to Q-17c are as in v5. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied, then the census script runs (section 2c, rules 1 to 6), then F1, F2, B5, B6, B7 and the whole campaign (section 7, all 123: both pinned files change, so the round-6 campaign of record does not match).

**v5 against the round-5 candidate (`G:\tmp\bld-ad1332s2r5`, tree `2535f6a5c6866b05e78178bc5ee694b3d80b7dca`):** Q-1 (`turn_diff.py`), Q-18 (the new test file), Q-K1 and Q-K2 change; Q-2 to Q-17c are as in v4. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied, then the census script runs (section 2c), then F1, F2, B5, B6 and the whole campaign (section 7, all 118).

**v4 against the round-4 candidate (`G:\tmp\bld-ad1332s2r4`, tree `fdda40277b4b0df55f56fefb8046bf035988f825`):** Q-1 (`turn_diff.py`), Q-9 (`native_builder.py`), Q-17a (`routers/build.py`), Q-18 (the new test file), Q-K1 and Q-K2 change; Q-2 to Q-8, Q-10 to Q-17 and Q-17b, Q-17c are as in v3. The candidate is rebuilt by script from main `88e5c6dff` with every Q block applied; nothing of the round-4 candidate is kept by hand.

**v3 against the round-3 candidate (`G:\tmp\bld-ad1332s2r3`, tree `f9b152826107`):** only `turn_diff.py` (Q-1), the new test file (Q-18), this contract and the two tracker entries (Q-K1, Q-K2: counts and rule wording) change; Q-2 to Q-17c are as in v2, so a builder may keep the round-3 candidate's six other C1 files, after checking that each equals main with Q-2 to Q-17c applied (not read in this call), and replace the two named ones.

**May not:** edit any existing test or golden; edit `WriteFileTool` or `EditFileTool`, `apply_patch.py`, `executor.py`, `file_access.py`, `secret_masking.py`, `ws_event_stream.py`, `agentic_dispatch.py`, `execute_approved_build`, `config.py`; add a method or constructor keyword to `AgenticLoop`; add a field to `AgenticResult`; call any of the three write rules from new code; v8: change any line of `turn_diff.py` other than the twenty docstring lines of section 8's Q-1 check (v8) against the v7b blob (the executable module stays round 7's), or any line of the test file other than those section 6 names for v8 (round 8); v9: change `turn_diff.py` at all (its blob must equal v8's; v9 only, see v10 below), any line of `routers/build.py` other than Q-17a's two v9 hunks (section 8's router check), or any line of the test file other than section 2f's table and the appended block; v10: change any line of `turn_diff.py` other than section 2g's four hunks, any line of the test file other than Q-18 v10's three hunks, or any other C1 file (each stays the head's, byte for byte); v11: change any C1 file against the v10 candidate (the contract and Q-K1's and Q-K2's lines are v11's only changes).

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a new test whose result differs from section 6; a mutant marked killed that survives; any F1 test red outside the new file (S2 rewrites none, so a red existing test is a premise failure); T1's premise lines (tools used, bytes on disk) failing; T3's premises (`ReadFloor(...).permits` false, the edit applied) failing; T7's premise (`decision["action"] == "transporter_complete"`) failing; T25's premises (the 608-character relative path, no problem recorded) failing (a Windows host without long-path support is reported as that premise failing, never skipped); T16's and T32's premise lines failing; T37's premises (one file change; the event without the key passes at 1,080 lines and is refused at 1,110; unfitted, the key would drop it) or T26's `1_000 <= bound <= 9_999` or T40's 569-character premise failing; T43's premise (`<secret:k>` in the output) failing; B5's bound exceeded. Round 3: T45's premises (the value in the exception's text; a record for the step) failing; T47's premises (the 560-character relative path; the literal path's shown form equal to the shortened one, 256 characters) or T48's (only the path note) failing, a Windows host without long-path support reported as that premise failing, never skipped; T49's premise (the patch's keys) failing; T50's premises (the mask changes the sentence; the carrier returns a fitted form) failing; F2 reporting any srp-size finding for `turn_diff.py`. Round 4: T44's premises (v6 restates the two seam cases' premises under Round 6 below; the real `SecretMasker` with a credential-store file that is not JSON reports a failed pass and does not raise; native-seam: the model's script used up and the edit on disk; router-seam: the key kept in a fitted form, `truncated`) or T51's (the stale stat reports 2 bytes for a 40-byte file; the reads were counted) failing; B6's two sizes differing or a call over its bound. Round 5: the census script (section 2c) finding a site with no row, a row with no site, an expression not found exactly once, a `kind` that is not its site's, a `function` that is not the site's `def` or a `last` outside the vocabulary; T52's premise (the first read raised and the key came back), T53's (the handle opened; reads refused while it is open), T55's (the two paths mask alike; the built ordinal path is a registered value), T56's and T58's (the relative path holds no form the masker catches; the shortened path is a registered value, or its last mask passes the bound), T57's (the cut's head alone holds no form; the text's bound between 100 and 999), T59's (the 569-character premises of T40; the ordinal value masks to the literal) or T60's (the masker fails; the fallback ran) failing. Round 6 (v6): the census script's rule 6 failing; T44 native-seam's premises (the selective masker fails on the before hash and passes `MASKING_FAILED_TEXT` cleanly; `MASKING_FAILED_TEXT` differs from `MASK_FAILED_TEXT`; the edit on disk and the script used up; `hits` at least 1; the after hash shown) or router-seam's (the frame between 1,000 and 9,999; the emptied form fits exactly; the text-left-out form with every diff does not; no note before the fit; `hits` at least 1; the shape `[True, True, False]` and one note) failing; T63's (a successful pass builds the value; one more pass changes it; the walk reaches the text) or T64's (the second pass reports failed and keeps its input) failing; **M91 or M92 surviving** (a hard stop of the amendment, never a waiver), or any of M119 to M123 surviving; B7's 10,000-line `finish` over 2.0 s. Round 7 (v7, as v8 reads it: the checks of the module's lines and of Q-18's lines are round 8's below, against the v7b blob, in place of v7b's against round 7's): the census script failing on the built blob; T65's premises (no K text changes under the neutral masker; the neutral hand-back's eleven K places; the profile's masker rewrites its K text; 65 numbered paths asked; the two second passes asked; the added K place `$.text` only for `could-not` and `withheld`; the router's fast path equal to the hand-back; each fit smaller; v7b: `complete` false in each lane, each lane's text as measured, and in the router-fit lane under `could-not` and `withheld` two problems, the second the left-out sentence) or T66's (`modified` masks to `<secret:word>`) failing; M124 or M125 surviving; any existing test's result other than round 7's. Round 8 (v8): the Q-1 check (v8, section 8) failing: a hunk other than its four, a numstat other than `20 20`, a `+` line other than section 2e's v8 text, or a line count other than 905; Q-18's first 2,228 lines other than round 7's, or a changed line after them outside those section 6 names; the census script failing on the v8 blob; T65's v8 premises (`cover_seen` starts `<secret:cover> by run_command`; one more real pass changes `diff_seen` and `cover_seen`; after the run the module asked each exactly once) or T67's (the diff lengths `[6047, 6047, 6047, 0]`; four `modified`; the one empty leaf `$.files[3].diff`; the K places the four statuses; 23 and 18 leaves) failing; any mutant surviving on the v8 blob. Round 9 (v9): the built `turn_diff.py` differing from blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215` (v9 only: in v10 it differs by section 2g's four hunks, checked by section 8 (v10)); the router check (section 8) failing: a hunk other than its two, a numstat other than `7 1`, or a `+` line other than Q-17a v9's; the test file's lines outside section 2f's table and appended block differing from v8's; T67's new premise, or T68's (the two masker premises, the value in the peer's diff, `forwards_to_peers is True`, `asked == ["local", "peer"]`, the selected `llm_output`, the control keeping the key) failing; T69 `false-control` failing; M126 or M127 surviving; any rerun mutant of section 7 (v9) surviving; a red F1 test that reaches `_with_turn_diff`. Round 11 (v10): the module and test-file check of section 8 (v10) failing (either file differing from `G:\tmp\bld-s2fix1`'s, a hunk, numstat or `+` line against the head other than section 2g's, or a line count other than 912 and 2,682); any other C1 file differing from the head's; the census script failing on the v10 blob; T45 `root`'s premise, or a premise line of T70's or T71's `stand-in` case, failing; on Windows a result other than 149 passed and 2 skipped for the new file (with and without the stand-in plugin) or other than 56 passed for the AD-1200 wire file under the plugin; M128, M129 or M130 surviving, or any rerun mutant of section 7 (v10); the control or the red-before other than section 7 (v10) states; on the next Linux CI run, either `real` case of T70 or T71 failing or skipped. Round 12 (v11): either executable file's blob other than `f88d86493e10` (`turn_diff.py`) or `704fa054de2f` (the test file); the census script failing; the candidate's `PROGRESS.md` or `DECISIONS.md` line other than Q-K1 v11's or Q-K2 v11's; F3 failing after the regeneration.

## 5. Check: the consumer census (Grep tool on `G:\tmp\pr-ad1332s1`, whole `src/` and `tests/`)

1. **`run_build` results.** `\.run_build\(|native_builder\.AgenticLoop|NativeBuilderHarness\b` over `tests/`: 52 lines in 11 files (count mode). Over 8 of them, `\.run_build\(|...|"write_file"|"edit_file"|"apply_patch"|result ==|== result`: the tool-id literals sit in loop-direct or executor-direct tests (`test_ad1152...py:874`, `:914`; `test_ad1205...py:1868-1882`; `test_ad1224...py:95`, `:240`; `test_bf965...py:198-360`) and in AD-1152's S1 normalisation (`:76-77`); no `run_build` script calls a tracked tool; `test_ad546...py` scripts no tool call; `test_ad1200_repository_instruction_wire.py`'s native runs read only (`:311`). So no existing result gains the key. Pins of the result: `test_ad1205_fault_paths.py:1009` (four keys; a `read_file` run, `:987-998`), AD-1200 `_fingerprint(result)` (`:321`), the AD-1152 golden's `native_result` (`test_ad1152...py:596-626`, a run with no tool call): unchanged by D4's key rule.
2. **`CodeReviewAgent.review`.** `CodeReviewAgent|_format_changes|\.review\(` over `src/`: the one call `builder.py:3580` (three keywords, unchanged). Over `tests/`: 48 occurrences in 12 files (count mode); the calls in `test_code_reviewer.py`, `test_agent_evals.py:134`, `:148`, `test_bf896...py:1013` pass the three existing arguments; the new keyword-only default leaves their prompts byte-identical (T9).
3. **The transporter dict and new names.** `transporter_complete|_transporter_result|turn_diff|effect_targets|TurnDiff` over `tests/`: 10 lines (`test_bf844...py:374-425`, visiting; `test_bf904b...py:8`, `:222`, `:243`; `test_builder_agent.py:1442-1447`), all decisions without `turn_diff`, so `act`'s output is unchanged; the three new names: 0 (A1).
4. **`build_generated`.** `BUILD_GENERATED|build_generated|_run_build\b|Generated \{|review and approve` over `tests/*.py`: `ad1433_eventtype_members.py:13`, `test_ad1195...py:95`, `test_events.py:130-136` (the dataclass), `test_bf896_dispatcher_confinement_seam.py:341-615` (its own helper of that name), `test_builder_api.py:239-281` (started, progress, failure). None asserts the `build_generated` payload; T8 is the first. The member is in `GRANDFATHERED` (`event_persistence.py:119`, `:177`). The HXI reducer (`useStore.ts:3875`) reads named fields; an extra key is ignored (not re-read in this call beyond the grep hit).
5. **The loop's surface.** `SecretMaskerSlot|WorkspaceResultsSlot|vars\(AgenticLoop\)|AgenticLoop\.__dict__|agentic_loop\.py"|agentic_loop\.py'` over `tests/`: `test_ad1240...py:1221-1226` (kinds == 13; a `TurnDiffSlot` instance is none of those kinds), `test_ad1324...py:51`, `:80` (method cap), `test_ad1337...py:224` (masker slot type), `:613-640` (8 producing callees in the module; the new lines call none of `ToolCallResult`, `from_tool_result`, `prepare_result`, `capture_tool_result`), `:674` (keyed on `invoke` calls; the new calls are `note_call`, `note_outcome`), `test_ad1320...py:667-677` (files holding `budget_awareness_state`; the new text holds none), the AD-1152 golden's `base_source_blobs` (read by no test: S1 census, A10 of the S1 contract).
6. **`native_builder.py` pins.** `test_ad1320...py:615-633` (no `budget_awareness` in the file: none added); `test_ad1337...py:585-595` (each loop construction's `loop.secret_masker =` assignments: S2 reads `loop.secret_masker` and assigns none).
7. **Write and rule censuses.** AD-1346 points (`ad1346_file_write_census.py:38-59`): `turn_diff.py`'s only file calls are `os.stat` and `open(path, "rb")` (no `w`, `a`, `x` or `+`), so no point and no row. AD-1344 write sites (`test_ad1344...py:744-756`, scope includes `swe_harness`): none of its method or module names occur in the new code. Rule callers: no new call (D3). AD-1361 (`ToolResult(error=...)` per class in `tools.py`): `effect_targets` returns none. `test_bf943...py:538-545` (no `st_file_attributes` in `tools.py`): none added.
8. **The builder's native branch.** `_native_harness_metadata|native_swe_harness|harness_cfg|native_builder_harness =` over `tests/*.py`: startup wiring tests and `test_ad546...py:177` (config default) only; no test drives `perceive`'s native branch. T7 is the first, using the `MagicMock(spec=ProbOSRuntime)` construction of `test_builder_agent.py:1600-1610`.
10. **Round-1 repairs (Grep on the candidate oracle `G:\tmp\arch-oracle-ad1332s2`).** The event stream's bounds: `ws_event_stream.py:32-39` (constants), `:140-152`, `:156-214` (`detach_json_value`, public; T25 uses it), `:217-229` (`_json_text`, the frame measure D2a copies), `:416-445` (the whole event dropped). The HXI reducer `useStore.ts:3875-3891` builds the proposal from named fields and does not read `turn_diff` (a display is not in S2). `asyncio.to_thread` in `swe_harness`: one use, `tools.py:694`; `agentic_loop.py:9` already imports `asyncio`, `native_builder.py` does not (Q-6 adds it). `to_thread` over `tests/`: 48 files (files mode); the ones that read the loop's module or the harness (`test_ad1224_durable_tool_start.py:1717-1749`, `test_ad1240_workspace_result_lifecycle.py:135`, `test_ad1337_executor_seam.py:517-880`) await their own helpers in it (the lines the Grep returned; whether any of them arms a tracker was not read further: none builds a `NativeBuilderHarness` per item 1); AD-1346's `HANDED` (`ad1346_file_write_census.py:39`, `:54`, `:57-59`) holds no name `note_call` or `finish`, so handing them to `to_thread` is no write point. `str(path)` coercion: `tools.py:1163`, `:1168` (write_file), `:1258`, `:1265` (edit_file); `apply_patch` requires a `str` (`tools.py:1435-1436`). `ReadFloor` composes its roots in `__init__` (`file_access.py:678-683`); `permitted_read_roots` reads `security_infra.read_roots` each time it is called (`:417-441`).
11. **Round-2 repairs (Grep and Read on the candidate `G:\tmp\bld-ad1332s2r2` and on main `G:\tmp\main-read-52a97a8fc`, whose `src/` and Python tests equal the base's).** Paths carrying `turn_diff`: `turn_diff` over the candidate's `src/` gives `native_builder.py:220`, `:226` (the harness result), `builder.py:2590`, `:2674-2675` (perceive, act), `routers/build.py:453` (the event) and the loop's slot lines; nothing else (D2c's paragraph takes each). The runtime's event path: `runtime.py:1972-2017` (`_emit_event`: the durable router `:1997-1999`, NATS `:2002-2014` or the local listeners `:2019-2058`); the stream's checks `ws_event_stream.py:416-542` (ingress), `:605-638` (publish, `_finalize_frame`). `BUILD_GENERATED` in `routers/build.py`: `:444` only; `"Build pipeline failed`: `:457` only (Q-17b, Q-17c anchors); `except Exception as exc:` at 8 spaces in `agentic_loop.py`: `:2899` only (Q-5a); the AD-1240 comment line of Q-3a: `:2716` only. Pins that read the changed router: `test_ad1270_night_orders_recall.py:84-108` (reads only an `emit_event` call's event argument, still `EventType.BUILD_GENERATED`), `test_ad1346_admission_service.py:636-683` (modules naming `admission`: the new code names none). `_finalize_frame` in tests: `test_ad1359_followup_review_suggestions.py:302-305` (T37 uses it the same way). `_PRODUCING` (`test_ad1337_render_seam.py:79`) holds no name the new loop lines call (`tracks`, `to_thread`, `note_call`, `note_outcome`, `note_raised`). The intent paths: `intent.py:1293-1430` (broadcast fans out to in-process handlers), `:1256` (targeted send over NATS), `:2174-2292` (BF-805's reply budget; `json.dumps` with its default `ensure_ascii=True`, `:2185`).
12. **Round-3 repairs (Grep and Read on main `G:\tmp\main-read-88e5c6dff` and on this contract's v2 text).** Every logger call the slice adds: section 2a rule 1's table (the v2 contract's eight `turn_diff.py` sites, the router's two constant warnings; the router's `Build pipeline failed` line is base text at `routers/build.py:457`). Tests that read `turn_diff.py` or its names: only the new file (A1 still holds on the base: none of the new names exists in `src/` or `tests/`). `caplog.set_level(..., logger="probos.cognitive.swe_harness....")` has a precedent (`test_ad1208_cost_bounded_turns.py:587`), so T45 captures the module's records the same way. The architecture checker's method count: `check_architecture_principles.py:188`, `:558-569` (direct `FunctionDef`/`AsyncFunctionDef` children only; a module function is not counted).
13. **Round-4 redesign (Grep on the round-4 candidate `G:\tmp\bld-ad1332s2r4` and on this worktree's `src/`, equal to main for these files).** The seam's census is section 2b's (two constructions in `src/`, both adapters replaced; `mask=` in `tests/` only in the new file). No other test reads `TurnDiffTracker`, `fit_handback`, `_Masking` or `_read_side` (A17, A20). `MaskOutcome` is a `NamedTuple` (`secret_masking.py:83-89`), so `_replace` exists for M91 and M92; `secret_masker_of` returns a real `SecretMasker` or None (`:206-213`), so `_with_turn_diff` hands the fit nothing else. `_with_turn_diff` imports `MAX_FRAME_BYTES` from `ws_event_stream` when it is called (Q-17a), so T44 router-seam narrows the frame with `monkeypatch` on that module. The B5 probe builds its tracker without a masker (`G:\tmp\review-ad1332s2\probe_resource_cost.py:18`), so the keyword's rename does not touch it.
14. **Round-5 repair (Read on the round-5 candidate `G:\tmp\bld-ad1332s2r5` through this contract's v4 Q-1, which it equals, and on `secret_masking.py` in this worktree).** v5 changes no name another module reads: `TurnDiffTracker`, `fit_handback`, `write_targets`, `TurnDiffSlot`, `TurnDiff`, `FileDiff` and every public method keep their signatures; `_Masking.__call__` gains a keyword only its own module passes; `_unique` keeps its signature (T47 calls it). The real masker replaces each form of a registered value (8 characters or more, `DEFAULT_FLOOR`, `secret_masking.py:47`, `:124-151`) with `<secret:NAME>` (`:158-160`, `:168-198`) and a placeholder holding a form makes every pass fail (`:516-537`, D9), so a pass over its own output normally leaves it unchanged: the settled check costs one more pass and only refuses the rare join that builds a new form (v6: or the rare masking pass that builds one, which review round 6 showed in a hash, R6-1; so v6 checks every mask, section 2d). `SecretRegistry.register` keeps a value until its handle is released, and a dropped handle releases nothing (`:313-358`), so the tests' helper may keep no handle. The real router and stream are driven as T37 and the round-5 probe drive them (`_with_turn_diff`, `_prepare_ingress`, `_finalize_frame`, whose `payload` is a `str`, `ws_event_stream.py:234-236`). The tracker entries' anchors: `git show 9c2838d18:PROGRESS.md` opens with the title and a blank line, and the `Strict broker.` line occurs once in `9c2838d18:DECISIONS.md`, so Q-K1 and Q-K2 match on main as on the base.
15. **Round-6 repair (Read on the round-6 candidate `G:\tmp\bld-ad1332s2r6`, which equals v5's Q-1 and Q-18, on the reviewer's probes in `G:\tmp\review-ad1332s2-r6` and on `secret_masking.py` in this worktree).** v6 changes no name another module reads: `_Masking.__call__` keeps its signature, and only its body runs one more pass; `fit_handback`, `TurnDiffTracker` and the router are unchanged. `secret_masker_of` accepts an instance of a `SecretMasker` subclass (`isinstance`, `secret_masking.py:206-213`), so `_SelectiveMasker` reaches both seams as the v5 real masker did; `SecretMasker.mask_text` (`:448-458`) is the only method the subclass overrides, and every other caller of the masker (the executor, the loop's render seam) gets the real answer for any string but the target. A failed pass's text is `MASKING_FAILED_TEXT` = `"tool output withheld: secret masking failed"` (`:58`, `:84-85`), which differs from `MASK_FAILED_TEXT`. The value-building registry is the reviewer's (`probe_hash_mask_boundary.py:35-43`: `fragment` = the digest's first 8 hex digits, `composed` = `<secret:fragment>` and the rest; the first pass gives `composed`, the second `<secret:composed>`, neither failed); `_values` strips each value (`:510-513`) and D9 refuses only a placeholder that holds a form (`:516-537`), which neither `<secret:fragment>` nor `<secret:composed>` does for T63's four value pairs (each form is longer than the placeholder or holds no `<`). Every `_FakeMasker` of the file replaces with a `<secret:...>` text that holds none of its own `old` word (`:792`, `:1122`, `:1284`, `:1409`, `:1603`), and `_CollapsingMasker`'s output `p.txt` is no numbered path, so the unconditional second pass leaves every existing expected value as it was (read, not run).
16. **Round-7 repair (v7; Read on the round-7 candidate `G:\tmp\bld-ad1332s2r7` and on `secret_masking.py` in this worktree).** No source file changes, so no consumer sees anything new. T65 and T66 reach the module only through names the file already uses (`TurnDiffTracker` through `_tracker`, `finish`, `to_dict`, `fit_handback`, `MAX_TRACKED_PATHS`, `_FAILED_PATHS`) and `_FAILED_RENDER`, and the router through the names T44 router-seam uses (`_stream_frame_bytes`, `_TURN_DIFF_KEY_BYTES`, `_with_turn_diff`, the stream's `MAX_FRAME_BYTES` set with `monkeypatch`). `_CountingMasker` overrides `mask_text` only and sets two attributes `SecretMasker` does not have (`registry`, `asked`; its own is `_registry`, `secret_masking.py:414`); `secret_masker_of` accepts it (`:206-213`), as it accepts `_SelectiveMasker`. No existing test, helper or constant of the file changes, and no existing expected value moves.
17. **Round-9 repair (v9; Grep and Read on the v8 candidate `G:\tmp\bld-ad1332s2r9` and on main `1140c4b9f`).** The gate's consumers: `_with_turn_diff`'s one caller is `_run_build` (`routers/build.py:504`), which reads `rt.intent_bus` first (`:459`); `forwards_to_peers` has no other reader in `src/` (its definition, `mesh/intent.py:1021`) and none in `tests/`; `turn_diff` occurs in `tests/` only in the new file, whose six lines that reach the gate with the key are section 2f's table. F1 files that import or drive `routers/build.py`: `test_ad1270_night_orders_recall.py`, `test_ad1346_admission_build_test_sink.py`, `test_ad1346_admission_service.py`, `test_ad1359_followup_review_suggestions.py`, `test_bf896_executor_identity_and_blocks.py`, `test_bf897_build_pipeline_scale_and_checkout.py`, `test_bf904a_failed_build_restore.py`, `test_bf904b_sealed_core_observation.py`, `test_builder_api.py` and the new file (10 of the 35); outside F1, `test_ad521_swe_pipeline_separation.py`, `test_architect_agent.py`, `test_bf937_queue_approve.py` and `test_dispatch_wiring.py` read it too (gate only). None of them carries `turn_diff`, so none reaches the gate. T46 reads `_with_turn_diff`'s source (its logger calls take constants only): the debug line is a constant.
18. **Post-CI repair (v10; Grep and Read on the repair in hand `G:\tmp\bld-s2fix1` and on the head `aa067789e`).** The constructor's one production caller is `native_builder.py:178-181` (`display_root=Path(work_dir) if work_dir else None`; Grep `TurnDiffTracker\(|display_root=` over `src/`: that one hit); its signature and every attribute another module reads are unchanged, and `_Comparison` already takes `root=None` (`_shown` then shows the whole path, v10 `:772-779`). Grep `TurnDiffTracker|_read_side|_LOG_LABELS` over `tests/`: the new file only (28 lines), so no other test sees the dropped root or the new mapping. The AD-1200 file that failed on Linux (`test_ad1200_repository_instruction_wire.py`, parametrize `:353` and `:935`) is already in F1.
9. **Run where.** F1 runs the new file and every file named in items 1-8 and 11 that reads a changed module (35 files, section 8). Gate only: every other file, among them `test_ad1147_parallel_tools.py` and the other readers of the loop's parallel path (the new lines run on both paths, and no write tool is parallel-safe, `native_builder.py:100-102`).

## 6. Check: what each new test proves

All in `tests/test_ad1332_s2_turn_net_diff.py`; each builds its own directory under `tmp_path`; T1-T4 and T11 set `tools._PROJECT_ROOT` (the module constant `apply_patch` and `effect_targets` make paths absolute against) to `<checkout>/src` with `monkeypatch`.

| Test | Proves |
|---|---|
| T1 | Acceptance 5 across the real loop, executor and three tools: `edit_file` a.txt, one patch (a.txt again, CRLF b.txt, add c.txt, delete d.txt, same.txt changed), a second patch (same.txt back), `write_file` e.txt; bytes on disk asserted; five entries equal literal diffs and SHA-256 of the bytes read back (e.txt, written with the platform's ending, carries `the added file has crlf line endings` where that ending is CRLF); same.txt absent; b.txt one-line hunk; the text opens with the count line and ends with `NOT_COVERED` (round 3, rule 4); the text reaches `CodeReviewAgent.review`'s prompt |
| T2 | A `read_file`-only turn returns exactly the four keys |
| T3 | A file under the runtime data directory (premise: `ReadFloor` refuses it) that `edit_file` changed (premise: bytes changed) is withheld: no hash, no text, neither old nor new text in the JSON |
| T4 | A real `SecretMasker` on the executor masks the token in the diff's context line; the token is nowhere in the JSON |
| T5 | Order: note_call, invoke, note_outcome for `write_file`; only invoke for `read_file` (round 2, R2-5: no `note_call`, so no worker job); nothing for an unoffered `edit_file`. Red on the round-2 candidate: its `read_file` reaches `note_call` |
| T6 | `AgenticLoop.turn_diff` is a `TurnDiffSlot`, None by default, `TypeError` for anything else |
| T7 (2) | perceive, decide, act carry the harness's `turn_diff` object as is; without it no key |
| T8 (2) | `_run_build`'s `build_generated` payload carries it; without it no key (v9: its bus answers `forwards_to_peers=False`, the single-node answer, section 2f) |
| T9 | The prompt holds the section with the text; with `""` it equals the prompt of a call without the keyword |
| T10 | A text over the bound is cut at 32,000 characters with the marker |
| T11 | `effect_targets` gives the checkout-absolute update, move destination and delete paths; a non-text patch and a NUL path give `()` |
| T12 | Changed and changed back: no entry |
| T13 | A change with only a failed call: hashes, `UNCOMMITTED_NOTE`, no text |
| T14 | `read_file`: `note_call` returns None, `touched` false |
| T15 | Targets that raise: None, `touched` true, one problem, `complete` false |
| T16 (3) | Refused at first touch (never read: the `_read_side` spy records nothing; complete); a real `ReadFloor` whose `read_roots` change between the write and the end (premises: it admits the file before, a fresh one refuses it after; read once; complete); policy cannot be composed (never read; `POLICY_PROBLEM`, not complete): withheld |
| T17 (4) | CRLF to LF, BOM added, last line break removed, per-line endings in a mixed file: no hunk, the named note |
| T18 | Not UTF-8: hashes only, named note |
| T19 | Over `MAX_TEXT_BYTES` (set to 4): hashes only, named note, hashes still exact |
| T20 | `MAX_FILE_DIFF_CHARS` 40: diff cut at its last line break, note, `truncated` |
| T21 | `MAX_TOTAL_DIFF_CHARS` 60: the second file shows hashes only with the note |
| T22 | `MAX_TRACKED_PATHS` 1: the second file is not tracked; one problem |
| T23 | Sorted by shown path; a path outside the work directory shown whole |
| T24 | A masker double of the seam's protocol (`_FakeMasker`, round 4) applies to the diff text |
| T25 | 64 added files with 608-character relative paths (round 1's probe shape; reads faked, so no file is created): no problem (premise), 64 entries, each path 256 characters with `path shortened from 608 characters`, `detach_json_value` accepts the dict, its UTF-8 JSON is within `MAX_HANDBACK_BYTES` (below the stream's `MAX_FRAME_BYTES`), the text is cut with its marker and then `NOT_COVERED`, within `MAX_RENDER_CHARS`; round 3: every entry `truncated` (R3-5). Unrepaired: the text passes 65,536 characters and `detach_json_value` raises |
| T26 (3) | Round 2: with the bound one byte under the full hand-back, only the text is left out (the dict equals the full one with `[text left out: ...]`, then `NOT_COVERED` as round 3 requires, and `truncated`); one byte under that, the last file's diff is emptied with the note, the rest kept, complete; with a bound of 1, every file is left out, one problem counts 3, the text is left out |
| T27 | The real `SecretMasker`: a directory named with the token shows `cfg-<secret:github>/a.txt` in the path and the diff headers; the token is in neither `to_dict()` nor `render()`; v5 (R5-3): the entry is `truncated` with the one note `MASKED_PATH_NOTE` (red on the round-5 candidate: `truncated` false, no note) |
| T28 | `write_targets` names `str(path)` for a numeric path of `write_file` and `edit_file`, made absolute by each tool's own effect-target method, and nothing for `0` |
| T29 (2) | A succeeded and a failed call on one file, in either order: hashes, `UNCOMMITTED_NOTE`, no text |
| T30 | Through the real harness, `note_call` and `finish` run on a thread other than the event loop's (premise: the entry is there) |
| T31 (2) | `MAX_DIFF_LINES` 2: a 3-line side shows hashes only with its note; `MAX_TURN_DIFF_LINES` 5: the second file shows hashes only with its note, the first keeps its diff |
| T32 | Before `finish()` the baseline bytes are reachable from the tracker (premise); after it none are |
| T33 (4) | Added without a last line break, added CRLF, added with a BOM, deleted CRLF: the named note, and a diff |
| T34 | Round 2 (R2-4): after a call that succeeded for the file, a result object without `error`: `OUTCOME_PROBLEM`, not complete, the file shows hashes only |
| T35 | `NOT_COVERED` is the sentence naming only untracked writers |
| T36 | `MAX_RENDER_CHARS` 300: the text ends with the cut marker and `NOT_COVERED`, the whole within 300 (round 3, rule 4); `to_dict()["truncated"]` true while no entry is |
| T37 (2) | Round 2 (R2-1): a real native build writes one 1,080- or 1,110-line file of 3-byte characters, whose block the event carries twice. 1,080: the event without the key passes the real `_prepare_ingress` (premise), unfitted it would be refused `wire_json_too_large` (premise), and the emitted one passes `_prepare_ingress` and `_finalize_frame` at the largest timestamp and stream position; `_stream_frame_bytes` equals that frame's size; the entry keeps its path and hashes, its diff is emptied with `diff left out: the build_generated event's 262,144-byte frame bound was reached`, the text is `[text left out: ...]` then `NOT_COVERED` (round 3), `truncated`, complete. 1,110: the stream refuses the event even without the key (premise), and it carries no key. Red on the round-2 candidate: the emitted event is refused |
| T38 (4) | `fit_handback`: the same object when it fits; at the exact size of the all-diffs-emptied form, that form (its text ending with `NOT_COVERED`, round 3), every added sentence masked; None at 1 byte; None for a value that is no hand-back |
| T39 (2) | A hand-back holding a tuple (the stream's detach refuses it): no key, the event still emitted and accepted; file changes holding a tuple (the stream refuses the event itself): no key, the event still emitted (not a build failure) |
| T40 | Two 569-character paths differing only in the dropped middle, equal contents: two entries whose shortened paths are `head...[ID]...tail` with ID the first 16 hex digits of each whole path's SHA-256, distinct, 256 characters, the same note. Red on the round-2 candidate: the two entries are equal |
| T41 | The real loop: `write_file` succeeds, then a second call writes bytes and raises; the loop goes on (premise); the file shows hashes and `UNCOMMITTED_NOTE` against the first baseline; complete. Red on the round-2 candidate: text shown |
| T42 | `asyncio.to_thread` refuses every job: the `write_file` call fails without running its tool, `read_file` runs, the loop goes on. Red on the round-2 candidate: `read_file` also needs the worker and never runs |
| T43 (5) | A mask that replaces one word: "hashes" (UNCOMMITTED_NOTE and OUTCOME_PROBLEM), "Incomplete" (the text's frame), "run_command" (the coverage sentence), "bound" (the byte bound's sentences at `MAX_HANDBACK_BYTES` 1), "characters" (the path note, the diff cut note and the text's cut marker with small bounds): the word is in neither `to_dict()` nor `render()`, and the masked form is (premise). Red on the round-2 candidate for each |
| T44 (6) | A masker that raises: on every string, the path, the diff, the text and its last line are `MASK_FAILED_TEXT`, no content in the dict; on the text alone (inside `_assembled`), the text is `MASK_FAILED_TEXT` then `NOT_COVERED`; inside `fit_handback`'s fit, the left-out text is `MASK_FAILED_TEXT` then `NOT_COVERED`. Each: `complete` false, the problems exactly `MASK_PROBLEM` (round 3, R3-7: red on the round-3 candidate, which returned complete). Round 4 (R4-1, section 2b): `failed-outcome`, a double that reports a failed pass without raising, gives what every-string gives; `native-seam`, a real `SecretMasker` whose credential-store file is `{` (premise: it reports a failed pass and does not raise) through `_build`: the edit on disk and the script used up (premises), `complete` false, `MASK_PROBLEM` among the problems, the file's content in no string; `router-seam`, the same masker through `_with_turn_diff` with the frame one byte short of the whole hand-back: the key kept in a fitted form (premise), its text starting with `MASK_FAILED_TEXT`, `complete` false, `MASK_PROBLEM` among the problems. Red on the round-4 candidate: `masker=` is no keyword there (a `TypeError`), and its adapters drop the flag (the reviewer's probe: `complete: true`, `problems: []`). **v5:** every-string and failed-outcome also find both hashes `MASK_FAILED_TEXT` (the hashes are masked now); fit-handback's text is `MASK_FAILED_TEXT` twice and its `not_covered` `MASK_FAILED_TEXT` (the left-out text is masked last with its sentence, and that mask raises too; v4 joined the hand-back's sentence after a masked part, the order R5-2 traced). **v6 (R6-2):** native-seam and router-seam take `_SelectiveMasker`, a real `SecretMasker` that reports a failed pass (`MASKING_FAILED_TEXT`, `failed`) only for a string equal to one target and passes `MASKING_FAILED_TEXT` cleanly (premises: both, the two constants differ, `hits` at least 1). native-seam: the target is the before hash; `before_sha256` is `MASK_FAILED_TEXT`, the after hash is the file's, `MASK_PROBLEM`, not complete. router-seam: the target is the left-out note; the frame is sized to the form that empties `c.txt`'s diff (premises: the frame between 1,000 and 9,999, that form fits exactly, the text-left-out form with every diff does not, no note before the fit); the shape `[True, True, False]` and one note (non-vacuity), the note `MASK_FAILED_TEXT`, the problems exactly `MASK_PROBLEM`, the whole fitted form. Red on the round-6 candidate's adapters dropping the flag (M91, M92, which survived there) and when the first pass's flag is ignored (M90): the field is `MASKING_FAILED_TEXT`, no `MASK_PROBLEM` |
| T45 (9; v10: 10) | Round 3 (R3-1, rule 1), one case per `_logged` label (`mask`, `targets`, `record`, `outcome`, `policy`, `policy check`, `compare`, `finish`, `fit`; v10, CI-1: `root` in second place, its tracker built inside a `monkeypatch.context()` that makes `os.path.realpath` raise the case's `PermissionError` for the constructor only): the step raises a `PermissionError` whose text names `<TOKEN>.txt` (premise: the value is in `str(exc)`); a record says `the turn diff's <label> step failed (PermissionError)` (premise); no record has `exc_info`, no message or argument holds the value, and the formatted log text does not. Red on the round-3 candidate: its records carry `exc_info` |
| T46 | Round 3 (rule 1), the census as a scan: `turn_diff.py` holds no `exc_info`; one logger call, inside `_logged`, with a constant format, `operation`, `type(exc).__name__` and no keyword; every `_logged` call passes a string literal and `exc`, and the labels are T45's nine (v10: ten; before `_LOG_LABELS` held `root`, it failed on the constructor's new site, measured); `routers/build.py`'s `_stream_frame_bytes` and `_with_turn_diff` log constants only, without `exc_info`. Red on the round-3 candidate: `exc_info` is in the source |
| T47 (2) | Round 3 (R3-4, rule 2): a 560-character path written first and a literal 256-character path named as its shortened form `S` (premises: the lengths; the literal's shown form is `S`): two entries, `S` with `path shortened from 560 characters` and `S [#2]` with `RENAMED_NOTE`, both `truncated`, the dict `truncated`, complete; `_unique` on `p.txt`, `p.txt`, `p.txt [#2]`: `p.txt`, `p.txt [#3]` (`RENAMED_NOTE`, `truncated`), `p.txt [#2]`. Red on the round-3 candidate: both entries show `S` |
| T48 | Round 3 (R3-5, rule 2): one 560-character path and no other cut (premise: the only note is the path note; the text holds no cut or left-out marker): the entry, `to_dict()["truncated"]` and `TurnDiff.truncated` are true. Red on the round-3 candidate: all false |
| T49 | Round 3 (R3-3, rule 3); v5 (R5-1): `edit_file` succeeds for `a.txt`; a failed `apply_patch` names a target whose key cannot be computed (an `object()`, for which `os.path.realpath` raises `TypeError`), `b.txt` (its first read raises `PermissionError`) and then `a.txt`: the patch's keys are `b.txt`'s and `a.txt`'s (premise), `a.txt` shows hashes and `UNCOMMITTED_NOTE`, no text, and `b.txt` is `withheld` with `UNRECORDED_NOTE` and no hash; a call naming only the keyless target returns None and one naming only `b.txt` returns its key; the problems are exactly `RECORD_PROBLEM`. Red on the round-3 candidate: the patch's keys are None and the text is shown; red on the round-5 candidate: the patch's keys are `a.txt`'s only and `b.txt` has no entry (inline note) |
| T50 (6) | Round 3 (R3-6, rule 4), a mask that changes the coverage sentence (premise): the whole text, the cut text (`MAX_RENDER_CHARS` 300, within it), the byte bound's text-left-out form (diffs kept, within the bound), its files-left-out form, `finish`'s fallback (`_assembled` raising: `BUILD_PROBLEM` then the sentence) and `fit_handback`'s form (within its bound) each end with the masked sentence, and `not_covered` is it. Red on the round-3 candidate: the left-out, fallback and fit forms lack it |
| T51 | Round 4 (R4-2): with `MAX_TEXT_BYTES` 8 and `_CHUNK` 3, a 2-byte file recorded, then written to 40 bytes, then read under a stale `os.stat` that reports 2 bytes (premise) and a spy on the module's `open` that counts every `read`: `_read_side` returns no data and the SHA-256 of all 40 bytes, every read has a size from 1 to 9 (premise: reads were counted), and `finish` gives the one modified entry with both hashes and `larger than 8 bytes, so only its hashes are shown`, complete. Red on the round-4 candidate: its small-file branch calls `read()` without a size and keeps the 40 bytes |
| T52 | v5 (R5-1, rule 3): the first read of `f.txt` raises once (`_read_side` patched): the call's key comes back (premise) and its entry is a tombstone (`unrecorded`); its error outcome marks it failed; a later call names it and succeeds after the file is rewritten: the same entry, not replaced, still failed; `finish` gives exactly `FileDiff("f.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False)`, the problems `RECORD_PROBLEM`, not complete, and the later bytes in no string. Red on the round-5 candidate: the first call returns `()` and the later one's text is shown |
| T53 | v5 (R5-1), `skipif` not win32: review round 5's probe on the tracker: a real handle opened with `CreateFileW` without read sharing (premises: it opened; `read_bytes` raises `PermissionError`) makes the real first read raise; after the handle is gone, a later call reads and succeeds; the same result as T52. Red on the round-5 candidate as T52 |
| T54 | v5 (R5-1): with `MAX_TRACKED_PATHS` 1, `a.txt`'s first read raises and `b.txt` is written next: the tombstone is the one tracked file (`a.txt` withheld with `UNRECORDED_NOTE`), the problems `RECORD_PROBLEM` and the path bound's. Red on the round-5 candidate: `b.txt` is tracked and `a.txt` is not |
| T55 | v5 (R5-2), a real `SecretRegistry` and `SecretMasker`: two folders `cfg-<value>` whose two values are registered under one name (premise: both paths mask to `cfg-<secret:shared>/f.txt`), and the built ordinal path `cfg-<secret:shared>/f.txt [#2]` registered as `composed` (premise: the masker turns it into `<secret:composed>`): the paths are `cfg-<secret:shared>/f.txt` and `<secret:composed>`, distinct; through the real router's fit, ingress and final frame the built value is in neither the frame nor the text. Red on the round-5 candidate: the frame carries it (the reviewer's probe) |
| T56 | v5 (R5-2): T48's 560-character path (reads faked) and its shortened form registered as `shortened` (premises: the relative path masks to itself; the shortened one to `<secret:shortened>`): the entry's path is `<secret:shortened>` with the path note and `MASKED_PATH_NOTE`, `truncated`; through the real router and stream the shortened form is in neither the frame nor the text. Red on the round-5 candidate: the dict path is the shortened form |
| T57 (2) | v5 (R5-2), a value across a cut point, a real masker. `path`: a 397-character relative path holding a registered 40-character value at offset 100, across the shortened path's 116-character head (premise: that head alone masks to itself, so only the mask before the cut catches the value); no 16-character head of the value is handed out. `text`: `change on disk` registered, `MAX_RENDER_CHARS` set so the body is cut at 15 characters, inside the text's first line (premise: the bound is between 100 and 999): the text starts `Net <secret:k> ` and holds no `change on d`. Each red when that mask before the cut is removed (M35, M67) |
| T58 | v5 (R5-2): the shortened path's last mask past its bound: an 8-character value made only by the shortening (`...[` and the first 4 hex digits of ID) registered under a 64-character name (premises: the relative path masks to itself; the last mask makes the shortened path longer than 256): the entry's path is `MASK_FAILED_TEXT`, `truncated`, `MASK_PROBLEM` among the problems, not complete, and the shortened form in no string. Red on the round-5 candidate: the shortened form is handed out, unmasked |
| T59 (3) | v5 (R5-2), uniqueness on the paths as handed out. `equal-after-the-last-mask`: T40's two 569-character paths, each shortened form's `...[ID]...` registered under one name (premise: T40's premises): the two last masks make the paths alike, and the second gets ` [#2]` with `RENAMED_NOTE`, both `truncated`. `masked-ordinal-taken`: `_unique` on `p.txt`, `p.txt` and a literal `<secret:k>` with `p.txt [#2]` registered as `k` (premise: it masks to `<secret:k>`): `p.txt`, `p.txt [#3]`, `<secret:k>`, no masking failure. `no-masked-ordinal-free`: a masker of the protocol that turns every ordinal path of `p.txt` into `p.txt` (its plain-text replacement is synthetic; v6, R6-3: a real masker can collapse them too, review round 6 measured 65 numbered paths masked to one string and a 64-file turn with a working real masker reaching the end of the search, which ends the same way): the second entry takes `_FAILED_PATHS[0]`, and the masking counts as failed |
| T60 | v5 (R5-4): a real failing `SecretMasker` and `_assembled` raising (premises: the masker reports a failed pass; the fallback ran): the problems are exactly `MASK_FAILED_TEXT` and `MASK_PROBLEM`, not complete, the text `MASK_FAILED_TEXT` twice and `not_covered` `MASK_FAILED_TEXT`. Red on the round-5 candidate: no `MASK_PROBLEM` (the reviewer's probe) |
| T61 | v5 (R5-3): a real masker and one file under `cfg-<value>` (premise: the path masks to `cfg-<secret:shared>/f.txt` and the entry has a diff): the entry's notes are exactly `MASKED_PATH_NOTE`, the entry and the hand-back are `truncated`, and the flag survives `fit_handback` one byte under the whole hand-back. Red on the round-5 candidate: not `truncated`, no note |
| T62 (22) | v5 (rule 1, section 2c): one case per `mask` row of the census: its expression occurs once in `turn_diff.py` and starts a call of the run's masking inside the row's function; case `all`: the module's masking calls are exactly the listed ones, so a new one needs a row. Red on the round-5 candidate: C25, C28, C35, C79, C81, C82 and the other v5 expressions are missing. **v6:** case `only-entry` (rule 6 (a)): the module's `mask_text` calls are exactly 2, both inside `_Masking.__call__`. Green on the round-6 candidate as well (no call moved there); its mutant is M123 |
| T63 (4) | v6 (R6-1, rule 1), a real `SecretRegistry` and `SecretMasker`, review round 6's value-building registry: `fragment` a value a field holds, `composed` the placeholder `<secret:fragment>` with the text after it (premises: a successful first pass builds `composed`; one more pass changes it). `before-hash` and `after-hash`: the digest's first 8 hex digits; `diff`: `FRAGMENT-VALUE-1` on the added line; `note`: `naming this file` inside `UNCOMMITTED_NOTE` (a failed call). Through `to_dict`, the real router, `_prepare_ingress` and `_finalize_frame`: the field is `MASK_FAILED_TEXT` (the note list `[MASK_FAILED_TEXT]`), `MASK_PROBLEM` present, `complete` false, and no string leaf of the frame (premise: the walk reaches the text) holds `fragment` or `composed`. Red on the round-6 candidate: the field carries `composed` (the reviewer's probe, for both hashes; the diff and the note by the same line of `__call__`) |
| T64 | v6 (R6-1): `_SecondPassFails`, a double whose pass over a string holding `SECRET` gives `MASKED` and whose pass over a string holding `MASKED` reports failed and keeps its input (premise): the diff is `MASK_FAILED_TEXT`, the path is `f.txt`, the problems exactly `MASK_PROBLEM`, not complete, and neither word is in `to_dict()`. Red on the round-6 candidate: the diff is a mask of no bound, so it is handed out as `MASKED` text |
| T65 (4) | v7 (R7-1, section 2e), a real `SecretRegistry` and `SecretMasker` (`_CountingMasker`, which records each text it is asked to mask). Profiles `could-not`, `withheld`, `modified`, `masked-it-is`: a value of at least 8 characters that is part of a K text. One turn of seven files (`_k_turn`) forces a failed mask of a.txt's diff and of the coverage sentence (review round 6's value-building construction) and the end of the ordinal search (review round 7's: two paths masked alike whose 65 numbered forms mask to a path already shown), first with the neutral value `NEUTRAL-VALUE-1`, then with the profile's. Premises: no K text changes under the neutral masker; the neutral hand-back's K places are exactly eleven (seven statuses, a.txt's diff, the second cfg path `_FAILED_PATHS[0]`, `MASK_PROBLEM`, `not_covered`); the profile's masker rewrites its K text; v8 (R8-3): before the run, one more real pass changes each of the two setup strings (a.txt's diff after its first pass, `diff_seen`, and the coverage sentence after its first pass, `cover_seen`), and the masker's record is then emptied; after the run, 65 numbered paths were asked, and the module asked each setup string exactly once. Then: every K place of the neutral hand-back holds the same text in the collision hand-back; the only K place a collision adds is `$.text` = `_FAILED_RENDER`, for `could-not` and `withheld`; in the frames of `finish`, `fit_handback`, the router's fast path (through `_prepare_ingress` and `_finalize_frame`) and the router's own fit, `complete` is false and `problems[0]` is `MASK_PROBLEM`, each lane's text is as measured (v7b: `_FAILED_RENDER` in every lane for `could-not` and `withheld`; otherwise the two fits' text-left-out forms), the statuses are `_K_STATUSES` and the problems `[MASK_PROBLEM]`, except the router's own fit under `could-not` and `withheld`: `_K_STATUSES[:-1]` and a second problem, the left-out sentence (v7b, measured on the v7 candidate's first run, section 2e); and every other non-empty string leaf is settled under one more real pass and holds no registered form (v8, R8-1: the walk skips the empty string, outside the property). v7's form failed in that one lane for those two profiles (136 passed, 2 failed); v7b's passes on the unchanged executable module. Green on the round-7 C1 tree (the module's executable lines are the same: no red-before exists); red under M124 (`modified`, `withheld`) and M125 (`could-not`, `withheld`, `masked-it-is`) |
| T66 | v7 (R7-1): `modified` registered under `word` (premise: it masks to `<secret:word>`), one modified file, through the real router, ingress and final frame: `status` is `modified`, the path `f.txt`, the diff and the hashes literal, complete with no problem as with an empty registry; the path, hashes, diff and text are settled and do not hold `modified`. It does not assert how the text shows the status word (the AD-1337 item, section 2e). Green on the round-7 C1 tree; red under M124 |
| T67 | v8 (R8-1, section 2e): a real `SecretRegistry` and `SecretMasker` holding `modified` under `word` (`_registered_masker`); an ordinary turn of four files `a.txt` to `d.txt`, each one line `old-<letter>*3000` changed to `new-<letter>*3000` through `_write_turn`, under the unchanged bounds, through `finish`. Premises, each a measured value (the orchestrator's `diag-v8.txt`, lines 35-42): the diffs are 6,047, 6,047, 6,047 and 0 characters; the four statuses are `modified`; the one empty leaf is `$.files[3].diff`; the K places are exactly the four statuses; 23 string leaves, 18 neither K nor empty. Then: d.txt is `truncated` with the one note `diff left out: the turn's 24,000-character bound was reached`; the result is complete with no problem; each of the 18 other leaves is settled under one more real pass and holds no registered form (the one expectation by reading: look at it first if the run fails). Green on the round-8 C1 tree (it pins the decision `s2brake8`; no red-before exists). **v9 (R9-2):** before the turn, a real pass over `modified` succeeds and gives exactly `<secret:word>` (premise), and once the walk's form set is built `modified` is in it (premise); with the registration removed the first of these fails, on its own line |
| T68 (2) | v9 (R9-1, section 2f, property (e)): a real `IntentBus(SignalManager())` with a local builder subscribed for `build_code` and a federation handler wired (`set_federation_handler`), which hands back a peer's native-build result; its turn diff was made by the real tracker under a peer masker whose registry lacks `ORIGIN-ONLY-TEST-VALUE-1`, which the origin's masker masks to `<secret:origin>`. Cases `fails` (the local builder returns an ordinary failure, so the router selects the peer's result) and `succeeds` (the local builder succeeds, with an origin-masked hand-back). Premises: the two maskers; the value in the peer's diff; `forwards_to_peers is True`; the local builder, then the federation handler, were asked; the selected result's `llm_output`; the same result on a bus that does not forward keeps the key. Then: the `build_generated` payload has no `turn_diff` and equals `_run_build`'s nine keys for that result. Red on the round-9 C1 tree: the key is there (M126 is the same text) |
| T69 (5) | v9 (R9-1, section 2f): `_with_turn_diff` with a bus whose `forwards_to_peers` answers None, 0, the empty text or 1 returns the payload as it is, with no key; with False (the control) the key is kept, the hand-back itself. Red on the round-9 C1 tree for the four non-False answers; red under M127 for None, 0 and the empty text |
| T70 (2) | v10 (CI-1, section 2g): `stand-in` makes `os.path.realpath` raise `ValueError` for a path holding a NUL character, as POSIX does (the CI run 51215996248), on every platform; `real` (skipped unless `os.name == "posix"`) calls the real function. Premise: `os.path.realpath(Path("bad\x00path"))` raises `ValueError`. A tracker built on that root logs exactly `AD-1332 S2: the turn diff's root step failed (ValueError)`, then a write turn is complete with no problem and its one entry shows the whole real path, `modified`. Red on the head module (measured, `stand-in`): `ValueError: lstat: embedded null character in path` at `turn_diff.py:591`; killed by M128 and M129 |
| T71 (2) | v10 (CI-2, section 2g): a regular file `f` and the target `f/child`; `stand-in` makes `os.stat` raise `NotADirectoryError` for the target's real path, as POSIX does (by documented semantics, not run); `real` POSIX-only (on Windows it would fail at its premise call, test line 2676, `FileNotFoundError`: measured by round 11). Premises: `os.stat` of that path raises `NotADirectoryError` (test lines 2675-2676); `note_call` returns keys (2679). After a failed write: no entry, no problem, complete. Red on the head module (measured, `stand-in`): a `withheld` entry for `f/child` (`UNRECORDED_NOTE`) and the log line `the turn diff's record step failed (NotADirectoryError)`; killed by M130 |

**v10:** 71 functions, 151 collected cases (v9's 146, one more T45 case, T70 2, T71 2); on Windows the two `real` cases (T70, T71) are skipped, so 149 run (measured: 149 passed and 2 skipped, with and without the stand-in plugin); elsewhere T53 is skipped, so 150 run there (not run yet: the next Linux CI). Q-18 v10 changes test lines 1457-1458 (`_LOG_LABELS` and its comment) and 1501 (T45's construction, one line becoming four) and appends 69 lines after line 2,610; no other line changes, so every other expected value stands; the file is 2,682 lines (v9 lines 1502-2610 move down 3). The v9 sentence that follows ("none is skipped on Windows") is v9's state. v9: 69 functions, 146 collected cases (T7 2, T8 2, T16 3, T17 4, T26 3, T29 2, T31 2, T33 4, T37 2, T38 4, T39 2, T43 5, T44 6, T45 9, T47 2, T50 6, T57 2, T59 3, T62 22, T63 4, T65 4, T68 2, T69 5, the other forty-six 1 each); T53 is skipped where `sys.platform` is not `win32`, so 145 run there; none is skipped on Windows. **Round 9 (v9):** T68 (2) and T69 (5) are appended after T67 with `_ORIGIN_ONLY` and `_local_runtime`; T67 gains three premise lines; six lines of this file's own fakes change to state the single-node answer (section 2f's table: test lines 320, 583, 1122, 1205, 1414 and 2405); no other line changes, so every other expected value stands, and each test that reaches the router's lines after the gate reaches them as in v8. This is the slice's own new file, not an existing repository test: no existing repository test changes in v9. **Round 8 (v8):** T67 is appended after T66; T65's setup changes (R8-3: test lines 2372-2376 of v7b, 5 lines, become 15) and its walk gains two lines (the skip of the empty string, after the walk's `for` line); four comment or docstring lines change with the sibling claims, test lines 2231 (the section comment), 2233 and 2234 (`_K_TEXTS`' comment) and 2347 (T65's docstring: "every non-empty string"); no other line of the file changes, so every other expected value stands, and T65's neutral-map and lane expectations are v7b's (they ran and held: 138 passed on the round-8 candidate). T67 and the new T65 premises pass on the round-8 C1 tree too (the module's executable lines are the same). **Round 7 (v7):** T65 (4) and T66 are appended after T64 with their helpers; no earlier line of the file changes, so every v6 expected value stands. Both pass on the round-7 C1 tree `a7c0011f19c7ca5ce66539ba6bb4a1aad6846105` (the module is the same: they pin the decision `s2brake7`, not a repair of code), so no red-before exists; their discrimination is M124 and M125 (section 7). v7b changes only T65's lane loop (section 2e), after the first run; the counts stay 66 and 138. **Round 6 (v6):** T44's native-seam and router-seam cases are rewritten with an inline note (R6-2: the masker fails on one string only, so the seam's flag alone decides the field; their old fully failing masker let `_rendered` find the failure by itself), T59's double loses its claim (R6-3, docstring only), T62 gains `only-entry`, and T63 and T64 are new; T63 (4) and T64 fail on the round-6 C1 tree `318dfb2857296e345c286e968d315d4038060ada` by the assertion each row names (no import is new, so the module collects there), the two rewritten T44 cases pass there (the round-6 adapters pass the flag) and fail under M90, M91 and M92, and `only-entry` passes there. Every other expected value is unchanged by v6 (section 5 item 15). **Round 5:** T27, T44 and T49 are revised with inline notes (T27 gains its flag line; T44's every-string and failed-outcome cases gain the hashes and fit-handback's expected text changes; T49's keys and files change, the tombstone being the repair); T52 to T62 are new; each new test fails on the round-5 C1 tree `2535f6a5c6866b05e78178bc5ee694b3d80b7dca` (a name it imports is missing, `MASKED_PATH_NOTE`, `UNRECORDED_NOTE` or `_FAILED_PATHS`, so the module fails to collect, which is the red-before; the assertion its finding names fails as well, as each row says). **Round 4:** T24, T27, T38, T43, T44, T45 and T50 pass a masker of the protocol (`_FakeMasker`, or the real `SecretMasker` itself in T27) where v3 passed a `mask=` callable, each with an inline note; their expected values are unchanged; T44 gains three cases and T51 is new; on the round-4 C1 tree `fdda40277b4b` every test that builds a tracker or calls `fit_handback` with `masker=` raises `TypeError` (the keyword is missing there), and T44's two seam cases, which pass the masker through the production adapters, fail by the completeness assertion R4-1 names; T51 fails there by its `TypeError` and, with the keyword restored, by its read count and its kept bytes. **Round 3:** each of T44-T50 fails on the round-3 C1 tree `f9b152826107` (a name it imports is missing, `MASK_PROBLEM`, `RECORD_PROBLEM`, `RENAMED_NOTE`, `_unique`, `_Masking`, so the module fails to collect, which is the red-before; the assertion its finding names fails as well, as each row says), and T1, T25, T26, T36, T37, T38 were revised with inline notes (each pinned the text without the coverage sentence as its last line, or an unflagged shortened entry: the defects R3-5 and R3-6). Each of T25-T36 fails on the candidate tree `cd7e77892bc3` (an attribute it sets or imports is missing, or the assertion its finding names fails); T1 and T16 were revised with them. Round 2: each of T37-T44 fails on the round-2 C1 tree `3a01dce2f9df` (a name it imports is missing, or the assertion its finding names fails: the module then fails to collect, which is the red-before), and T5, T26, T34 were revised (each also red there: T5 by its order, T26 `text-first` by its text, T34 by its text). **Probe premise checks:** T16, T25, T30 and T32 assert their own premise first. Rewritten: none. **Campaign of record:** record the C1 tree id and the sha256 of the 8 C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 7.

## 7. Mutation table (on the C1 tree; each mutant alone, then reverted; each old text occurs once in its C1 file)

| Label | Path | Old text | New text | Killed by |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `            if diff_call is not None:  # AD-1332 S2 (#1535): the tracker records whether the call succeeded` | `            if False:` | T1, T5 |
| M2 | same | `            diff_call = await asyncio.to_thread(self.turn_diff.note_call, use.tool_call.name, use.tool_call.arguments) if tracked else None` | `            diff_call = None` | T1, T5 |
| M3 | `src/probos/cognitive/swe_harness/turn_diff.py` | `            failed = bool(result.error)` | `            failed = False` | T13 |
| M4 | same | `        if before.sha256 == after.sha256:` | `        if False:` | T12 |
| M5 | same | `        if not self._permitted(path, permits):` | `        if False:` | T16 (3), T3 |
| M6 | same | `            return False  # a path the policy was not asked about is never read` | `            return True` | T16 policy-cannot-be-composed |
| M7 | same | `            return outcome.text` | `            return text` | T24, T4, T27 |
| M8 | `src/probos/cognitive/swe_harness/native_builder.py` | `            masker=loop.secret_masker,` | `            masker=None,` | T4 |
| M9 | `src/probos/cognitive/swe_harness/turn_diff.py` | `        if part.endswith("\r"):` | `        if False:` | T1 (b.txt), T17 crlf-to-lf |
| M10 | same | `        if len(diff) > MAX_FILE_DIFF_CHARS:` | `        if False:` | T20 |
| M11 | same | `        if diff and total + len(diff) > MAX_TOTAL_DIFF_CHARS:` | `        if False:` | T21 |
| M12 | same | `                    if len(self._entries) >= MAX_TRACKED_PATHS:` | `                    if False:` | T22 |
| M13 | same | `        text = (data[len(_BOM):] if bom else data).decode("utf-8")` | `        text = (data[len(_BOM):] if bom else data).decode("utf-8", "replace")` | T18 |
| M14 | same | `        if info.st_size <= MAX_TEXT_BYTES:  # a fast path only: the bytes actually read decide (round 4, R4-2)` | `        if False:` | T1, T24 (every file then shows hashes only) |
| M15 | `src/probos/routers/build.py` | `    if "turn_diff" not in result_data:` | `    if True:` | T8 with-a-net-diff, T37 room-for-the-entries |
| M16 | `src/probos/cognitive/builder.py` | `                            **({"turn_diff": result["turn_diff"]} if "turn_diff" in result else {}),  # AD-1332 S2 (#1535)` | `                            **{},` | T7 with-a-net-diff |
| M17 | same | `            if "turn_diff" in decision:  # AD-1332 S2 (#1535): the native build's net change on disk, handed back as is` | `            if False:` | T7 with-a-net-diff |
| M18 | `src/probos/cognitive/code_reviewer.py` | `    if not text:` | `    if True:` | T9, T1 |
| M19 | same | `    if len(text) > REVIEW_TURN_DIFF_MAX_CHARS:` | `    if False:` | T10 |
| M20 | `src/probos/cognitive/swe_harness/native_builder.py` | `            **({"turn_diff": turn_diff.to_dict()} if turn_diff is not None else {}),` | `            **{},` | T1, T3, T4 |
| M21 | `src/probos/cognitive/swe_harness/tools.py` | `            for path in patch_engine.patch_paths(patch)` | `            for path in ()` | T11, T1 |
| M22 | `src/probos/cognitive/swe_harness/turn_diff.py` | `    return (tool.resolve_effect_target(str(path)),) if path else ()  # write_file and edit_file take str(path)` | `    return ()` | T1 (a.txt's baseline moves to the patch; e.txt missing), T28 |
| M23 | same | `TRACKED_TOOL_IDS = frozenset({"write_file", "edit_file", "apply_patch"})` | `TRACKED_TOOL_IDS = frozenset({"write_file", "apply_patch"})` | T1, T3, T4 |
| M24 | same | `        self._touched = True` | `        pass` | T1, T15 |
| M25 | same | `        found.sort(key=lambda item: item.path)` | `        pass` | T23 |
| M26 | same | `        if entry.failed or not entry.succeeded:` | `        if False:` | T13 |
| M27 | same | `        if before[0] != after[0]:` | `        if False:` | T17 bom-added |
| M28 | same | `        if before.kind == "withheld" or after.kind == "withheld":` | `        if False:` | T16 (3) |
| M29 | `src/probos/cognitive/swe_harness/native_builder.py` | `            read_policy=lambda: ReadFloor(self._runtime).permits,` | `            read_policy=lambda: (lambda path: True),` | T3 |
| M30 | same | `        loop.turn_diff = tracker` | `        pass` | T1 |
| M31 | `src/probos/cognitive/swe_harness/turn_diff.py` | `        if value is not None and not isinstance(value, TurnDiffTracker):` | `        if False:` | T6 |
| M32 | same | `    cut = len(body) + len(closing) > MAX_RENDER_CHARS` | `    cut = False` | T36, T25, T50 cut |
| M33 | same | `        if _wire_bytes(found.to_dict()) <= max_bytes:` | `        if True:` | T26 one-diff-over, nothing-fits; T38 shrunk-and-masked |
| M34 | same | `    if len(path) <= MAX_SHOWN_PATH_CHARS:` | `    if True:` | T25 |
| M35 | same | `        full = self._masking(raw)  # masked before the cut, so the cut never splits a value the mask would catch` | `        full = raw` | T57 path, T62 C78 (v5: the last mask also catches T27's token, so T27 no longer kills it) |
| M36 | same | `    return (tool.resolve_effect_target(str(path)),) if path else ()  # write_file and edit_file take str(path)` | `    return (tool.resolve_effect_target(path),) if isinstance(path, str) and path else ()` | T28 |
| M37 | same | `                entry.failed = True` | `                pass` | T29 (2) |
| M38 | same | `        if entry.failed or not entry.succeeded:` | `        if not entry.succeeded:` | T29 (2) |
| M39 | `src/probos/cognitive/swe_harness/native_builder.py` | `        turn_diff = await asyncio.to_thread(tracker.finish) if tracker.touched else None` | `        turn_diff = tracker.finish() if tracker.touched else None` | T30 |
| M40 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `            diff_call = await asyncio.to_thread(self.turn_diff.note_call, use.tool_call.name, use.tool_call.arguments) if tracked else None` | `            diff_call = self.turn_diff.note_call(use.tool_call.name, use.tool_call.arguments) if tracked else None` | T30 |
| M41 | `src/probos/cognitive/swe_harness/turn_diff.py` | `        if max(counts) > MAX_DIFF_LINES:` | `        if False:` | T31 lines-on-a-side |
| M42 | same | `        if sum(counts) > self._lines_left:` | `        if False:` | T31 lines-in-the-turn |
| M43 | same | `            self._entries.clear()` | `            pass` | T32 |
| M44 | same | `    if side[0]:` | `    if False:` | T33 added-bom |
| M45 | same | `    if style in ("crlf", "mixed"):` | `    if False:` | T33 added-crlf, deleted-crlf; T1 where the platform's ending is CRLF |
| M46 | same | `    if endings and endings[-1] == "":` | `    if False:` | T33 added-without-a-last-line-break |
| M47 | same | `        permits = self._policy()` | `        permits = lambda path: True` | T16 roots-change-before-the-end |
| M48 | same | `            self._problem(POLICY_PROBLEM)  # it could not be composed` | `            pass` | T16 policy-cannot-be-composed |
| M49 | same | `            self._problem(OUTCOME_PROBLEM)` | `            pass` | T34 |
| M50 | same | `    if _wire_bytes(diff.to_dict()) <= max_bytes:` | `    if False:` | T1, T36 |
| M51 | same | `    text, not_covered = _rendered(f"[text left out: {reason}]", diff.not_covered, masking)` | `    text, not_covered = diff.text, diff.not_covered` | T26 text-first |
| M52 | same | `            left_out += 1` | `            pass` | T26 nothing-fits |
| M53 | same | `    note = masking(f"diff left out: {reason}")` | `    note = f"diff left out: {reason}"` | T38 shrunk-and-masked, T62 C52 |
| M54 | same | `        if _wire_bytes(handback) <= max_bytes:` | `        if False:` | T38 as-is, T8 with-a-net-diff |
| M55 | same | `        return fitted.to_dict() if fits else None` | `        return fitted.to_dict()` | T38 nothing-fits |
| M56 | `src/probos/routers/build.py` | `    if size is None or size > MAX_FRAME_BYTES:` | `    if False:` | T39 hand-back-refused |
| M57 | same | `    if base is None:` | `    if False:` | T39 event-refused |
| M58 | same | `            "timestamp": sys.float_info.max,` | `            "timestamp": 1.0,` | T37 room-for-the-entries |
| M59 | same | `            "stream": {"generation": "0" * 32, "sequence": 2**63 - 1},` | `            "stream": {},` | T37 room-for-the-entries |
| M60 | `src/probos/cognitive/swe_harness/turn_diff.py` | `            failed = True  # an outcome that cannot be read is no success` | `            failed = False` | T34 |
| M61 | same | `        self._mark(keys, True)` | `        pass` | T41 |
| M62 | `src/probos/cognitive/swe_harness/agentic_loop.py` | `            tracked = self.turn_diff is not None and self.turn_diff.tracks(use.tool_call.name)` | `            tracked = self.turn_diff is not None` | T5, T42 |
| M63 | same | `                self.turn_diff.note_raised(diff_call)` | `                pass` | T41 |
| M64 | same | `        diff_call: tuple[str, ...] \| None = None  # AD-1332 S2 (#1535): a tracked call's keys, until its outcome` | `        pass` | T42 |
| M65 | `src/probos/cognitive/swe_harness/turn_diff.py` | `        return isinstance(tool_id, str) and tool_id in TRACKED_TOOL_IDS` | `        return True` | T5 |
| M66 | same | `        masked_notes = tuple(self._masking(note) for note in notes)` | `        masked_notes = tuple(notes)` | T43 hashes-only-note-and-problem, path-and-cut-notes, T62 C83, T63 note |
| M67 | same | `    body = masking("\n".join(lines))` | `    body = "\n".join(lines)` | T57 text, T62 C43 (v5: the text's last mask catches T43's frame word, so T43 text-frame no longer kills it) |
| M68 | same | `    not_covered = masking(NOT_COVERED)` | `    not_covered = NOT_COVERED` | T43 coverage-sentence (its premise), T50 whole, T62 C37 |
| M69 | same | `            notes.append(masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters"))` | `            notes.append(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters")` | T43 path-and-cut-notes, T62 C64 |
| M70 | same | `        extra = (masking(f"{left_out} changed file(s) left out: {reason}"),) if left_out else ()` | `        extra = (f"{left_out} changed file(s) left out: {reason}",) if left_out else ()` | T43 byte-bound-sentences, T62 C55 |
| M71 | same | `    mark = f"...[{hashlib.sha256(path.encode('utf-8', 'surrogatepass')).hexdigest()[:16]}]..."` | `    mark = "..."` | T40 |
| M72 | same | `            return MASK_FAILED_TEXT` | `            return text` | T44 every-string, T44 text-only |
| M73 | same | `    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, type(exc).__name__)` | `    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, exc)` | T45 (9; v10: 10, `root` included) |
| M74 | same | `    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, type(exc).__name__)` | `    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, type(exc).__name__, exc_info=True)` | T45 (9; v10: 10, `root` included), T46 |
| M75 | same | `            _logged("outcome", exc)` | `            logger.warning("AD-1332 S2: a write call's result could not be read", exc_info=True)` | T45 outcome, T46 |
| M76 | same | `                _logged("record", exc)` | `                _logged(str(target), exc)` | T45 record, T46 |
| M77 | same | `            self.failed = True` | `            pass` | T44 text-only, native-seam, router-seam (v6: every-string, fit-handback and failed-outcome are no killers, since their rendered text fails on every string and `_rendered` sets the flag itself; the table below) |
| M78 | same | `    return TurnDiff(files, masking.problems(problems), text, cut, not_covered)` | `    return TurnDiff(files, problems, text, cut, not_covered)` | T44 every-string, T44 text-only |
| M79 | same | `        found = TurnDiff(tuple(files), masking.problems(diff.problems + extra), text, True, not_covered)` | `        found = TurnDiff(tuple(files), diff.problems + extra, text, True, not_covered)` | T44 fit-handback |
| M80 | same | `        if entry.path in seen:` | `        if False:` | T47 (2) |
| M81 | same | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)` | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, False)` | T47 shortened-beside-literal, T48, T25, T27, T61 |
| M82 | same | `        diff, notes, truncated = entry.diff, list(entry.notes), entry.truncated  # rule 2: a flag already set stays set` | `        diff, notes, truncated = entry.diff, list(entry.notes), False` | T47 shortened-beside-literal, T48, T25 |
| M83 | same | `                    missed += 1  # rule 3: its key could not be computed, so it is a problem only` | `                    return None` | T49 |
| M84 | same | `        return tuple(keys) if keys or not missed else None` | `        return None if missed else tuple(keys)` | T49 |
| M85 | same | `    closing = f"\n{not_covered}"  # rule 4: every rendering ends with the coverage sentence` | `    closing = ""` | T36, T50 cut (v5: `_rendered` adds the sentence, so the mutant leaves no room for it and the text goes past its bound) |
| M86 | same | `        room = max(0, MAX_RENDER_CHARS - len(marker) - 1 - len(closing))` | `        room = MAX_RENDER_CHARS` | T36, T25, T50 cut |
| M87 | same | `    text, not_covered = _rendered(f"[text left out: {reason}]", diff.not_covered, masking)` | `    text, not_covered = f"[text left out: {reason}]", diff.not_covered` | T26 text-first, T26 nothing-fits, T37 room-for-the-entries, T38 shrunk-and-masked, T50 text-left-out, files-left-out, carrier-fit |
| M88 | same | `            return TurnDiff(problems=masking.problems((problem,)), text=text, not_covered=covered)` | `            return TurnDiff(problems=masking.problems((problem,)), text=problem, not_covered=covered)` | T50 fallback |
| M89 | same | `                if candidate != MASK_FAILED_TEXT and candidate not in taken:` | `                if True:` | T47 ordinal-taken |
| M90 | same | `            if outcome.failed:  # round 4 (R4-1): the masker's own report of a failed pass` | `            if False:` | T44 native-seam, router-seam (v6: failed-outcome is no killer, since its double fails every pass and v6's second pass then withholds the string by itself; the table below) |
| M91 | `src/probos/cognitive/swe_harness/native_builder.py` | `            masker=loop.secret_masker,` | `            masker=type("Adapter", (), {"mask_text": lambda self, text: loop.secret_masker.mask_text(text)._replace(failed=False)})() if loop.secret_masker is not None else None,` | T44 native-seam |
| M92 | `src/probos/routers/build.py` | `        masker=masker,  # round 4 (R4-1): the masker as it is, so a failed pass reaches the fit` | `        masker=type("Adapter", (), {"mask_text": lambda self, text: masker.mask_text(text)._replace(failed=False)})() if masker is not None else None,` | T44 router-seam |
| M93 | `src/probos/cognitive/swe_harness/turn_diff.py` | `            data = handle.read(MAX_TEXT_BYTES + 1)` | `            data = handle.read()` | T51 |
| M94 | same | `            if len(data) <= MAX_TEXT_BYTES:` | `            if True:` | T51 |
| M95 | same | `            digest.update(data)  # the file grew past the limit after the stat: its bytes are not kept` | `            pass` | T51 |
| M96 | same | `        while chunk := handle.read(_CHUNK):` | `        while False:` | T19, T51 |
| M97 | same | `                self._entries.setdefault(key, _Entry(path, _UNRECORDED))  # R5-1: the read raised, so a tombstone` | `                pass` | T52, T53, T54, T49 |
| M98 | same | `                if key not in self._entries:` | `                if key not in self._entries or self._entries[key].baseline is _UNRECORDED:` | T52, T53 |
| M99 | same | `        if before.kind == "unrecorded":  # rule 3 (R5-1): its first read raised; nothing of it is shown` | `        if False:` | T52, T53, T54, T49 |
| M100 | same | `                    if len(self._entries) >= MAX_TRACKED_PATHS:` | `                    if sum(item.baseline is not _UNRECORDED for item in self._entries.values()) >= MAX_TRACKED_PATHS:` | T54 |
| M101 | same | `        shown = self._masking(cut, MAX_SHOWN_PATH_CHARS)` | `        shown = cut` | T56, T58, T59 equal-after-the-last-mask, T62 C79 |
| M102 | same | `                candidate = masking(f"{entry.path} [#{ordinal}]", MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS)` | `                candidate = f"{entry.path} [#{ordinal}]"` | T55, T59 masked-ordinal-taken, T62 C28 |
| M103 | same | `                if candidate != MASK_FAILED_TEXT and candidate not in taken:` | `                if candidate != MASK_FAILED_TEXT and f"{entry.path} [#{ordinal}]" not in taken:` | T59 masked-ordinal-taken |
| M104 | same | `            if bound is not None and len(outcome.text) > bound:` | `            if False:` | T58 (v6 re-anchor: the length check alone) |
| M105 | same | `                masking.failed = True` | `                pass` | T59 no-masked-ordinal-free |
| M106 | same | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)` | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, path_note is not None)` | T27, T61 |
| M107 | same | `            return TurnDiff(problems=masking.problems((problem,)), text=text, not_covered=covered)` | `            return TurnDiff(problems=(problem,), text=text, not_covered=covered)` | T60 |
| M108 | same | `    if text.endswith(f"\n{not_covered}"):` | `    if True:` | T44 every-string, failed-outcome |
| M109 | same | `            again = self._masker.mask_text(outcome.text)` | `            again = outcome` | T62 C25, T63 (4), T64 (v6 re-anchor: 12 spaces, unconditional) |
| M110 | same | `            notes = entry.notes + (masking(RENAMED_NOTE),)` | `            notes = entry.notes + (RENAMED_NOTE,)` | T62 C32 |
| M111 | same | `    text = masking(joined, max(MAX_RENDER_CHARS, len(joined)))` | `    text = joined` | T62 C35 |
| M112 | same | `            notes.append(masking(f"diff left out: the turn's {MAX_TOTAL_DIFF_CHARS:,}-character bound was reached"))` | `            notes.append(f"diff left out: the turn's {MAX_TOTAL_DIFF_CHARS:,}-character bound was reached")` | T62 C67 |
| M113 | same | `        problems = tuple(masking(problem) for problem in self._problems)` | `        problems = tuple(self._problems)` | T43 hashes-only-note-and-problem, T62 C76 |
| M114 | same | `            problem = masking(BUILD_PROBLEM)` | `            problem = BUILD_PROBLEM` | T60, T62 C72 |
| M115 | same | `            text, covered = _rendered(problem, masking(NOT_COVERED), masking)` | `            text, covered = _rendered(problem, NOT_COVERED, masking)` | T50 fallback, T62 C73 |
| M116 | same | `        before = before_sha256 and self._masking(before_sha256)` | `        before = before_sha256` | T44 every-string, failed-outcome, T62 C81, T63 before-hash |
| M117 | same | `        after = after_sha256 and self._masking(after_sha256)` | `        after = after_sha256` | T44 every-string, failed-outcome, T62 C82, T63 after-hash |
| M118 | same | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)` | `        return FileDiff(shown, status, before, after, diff, masked_notes, shown != raw)` | T24, T4, T27, T62 C85, T63 diff |
| M119 | same | `            if again.failed or again.text != outcome.text:` | `            if bound is not None and (again.failed or again.text != outcome.text):` | T63 (4), T64 |
| M120 | same | `            if again.failed or again.text != outcome.text:` | `            if again.text != outcome.text:` | T64 |
| M121 | same | `            if again.failed or again.text != outcome.text:` | `            if again.failed:` | T63 (4) |
| M122 | same | `        shown = self._masking(cut, MAX_SHOWN_PATH_CHARS)` | `        shown = self._masking(cut)` | T58 |
| M123 | same | `        after = after_sha256 and self._masking(after_sha256)` | `        after = after_sha256 and self._masking._masker.mask_text(after_sha256).text` | T62 only-entry, T62 all, T62 C82 |
| M124 | same | `        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)` | `        return FileDiff(shown, self._masking(status), before, after, self._masking(diff), masked_notes, shown != raw)` | T66, T65 modified, T65 withheld, T62 all |
| M125 | same | `        return problems + (MASK_PROBLEM,)` | `        return problems + (self(MASK_PROBLEM),)` | T65 could-not, T65 withheld, T65 masked-it-is |
| M126 | `src/probos/routers/build.py` | `    if rt.intent_bus.forwards_to_peers is not False:` | `    if False:` | T68 fails, T68 succeeds, T69 none, T69 zero, T69 empty-text, T69 one |
| M127 | same | `    if rt.intent_bus.forwards_to_peers is not False:` | `    if rt.intent_bus.forwards_to_peers:` | T69 none, T69 zero, T69 empty-text |
| M128 | `src/probos/cognitive/swe_harness/turn_diff.py` | `                _logged("root", exc)` | `                raise` | T70 stand-in, T45 root (v10, CI-1: the constructor raises again; on Linux CI also T70 real and the AD-1200 node) |
| M129 | same | `                _logged("root", exc)` | `                _logged(str(display_root), exc)` | T45 root, T46, T70 stand-in (v10, CI-1: the label carries the root's text) |
| M130 | same | `    except (FileNotFoundError, NotADirectoryError):` | `    except FileNotFoundError:` | T71 stand-in (v10, CI-2: a target under a regular file becomes a tombstone again; on Linux CI also T71 real) |

**v10: 130 mutants** (M1 to M130), every one expected killed on both platforms; no accepted survivor. M128 and M129 share an old text (each mutant alone), the constructor's 16-space `_logged("root", exc)`, which occurs once (the other `_logged` sites carry other labels, and M75's and M76's old texts are other lines); M130's old text, the 4-space `except` line of `_read_side`, occurs once (the module's docstring line 237 names `NotADirectoryError` in prose, not in an `except`). No old text of M1 to M127 lies in a v10 line, and each still occurs exactly once: the eleven `+` lines of section 2g were compared with the 127 old texts by reading (none uses `except Exception as exc:`, `self._root = `, the `_read_side` except line or the two docstring lines; M93 to M96's old texts sit below the docstring and are unchanged). **No anchor and no EXPECT row of M73 to M79 or M93 to M99 changes in text**: the harness matches old texts by text, and those lines moved (v9 to v10: `_read_side`'s body down 1, the tracker's methods down 7, `_LOG_LABELS` in the test file unmoved, T45's body after line 1501 down 3) without changing. Only the killer sets of M73 and M74 grow by one node, `test_a_failure_log_carries_no_registered_value[root]` (under M73 the `root` line logs the `PermissionError`'s text; under M74 it carries `exc_info`); M75 to M79 and M93 to M99 keep exactly their v9 killers. For the harness: copy round 10's (M1 to M127; its validator reports 128 ids and 134 pairs) and append M128 to M130 as the three rows above (three ids, three pairs).

**Campaign of record (v10, decision `s2ci1`).** Rerun on the rebuilt v10 C1 tree, one process at a time, recording the C1 tree id and the sha256 of the 8 C1 files (two of them, `turn_diff.py` and the test file, are new against v9's record): **M128, M129, M130** (new); **M73, M74, M75, M76, M77, M78, M79** (T45 and T46 changed); **M93, M94, M95, M96** (`_read_side` changed); **M97, M99** (the tombstone path is now reached by fewer errors); 16 mutants. **The control:** the unmutated v10 tree, the new file 149 passed and 2 skipped on Windows. **The red-before:** the v10 test file on the head's module (blob `05c86140b5cb`): T70 `stand-in` and T71 `stand-in` fail (measured), and by reading T45 `root` and T46 fail too (4 cases); every other case passes. (v11: the campaign rerun measured exactly these 4 failing cases.) **Why every other result stands although the module's blob is no longer the one v9's record names:** v5's conservative rule ("if `turn_diff.py` differs, rerun every mutant on it") is set aside for v10 by decision `s2ci1`, because (a) each other mutant's old text, new text and killing tests are unchanged; (b) the module's executable change is two places: the constructor computes the same `self._root` as v9 whenever `os.path.realpath` returns (every v9 test but T45 `root` and T70, which are new), and `_read_side` differs from v9 only when `os.stat` raises `NotADirectoryError`, which no v9 test raises on Windows (it is a POSIX class: on Windows `os.stat` of a path under a regular file raises `FileNotFoundError`, measured on the orchestrator's host); the docstring lines are constants no test reads (T46 reads call forms, T62 its 20 mask expressions, the census its 91); (c) the test file changes only `_LOG_LABELS` (T46 and T45), T45's construction (inside a context that patches nothing for the nine v9 labels) and two appended functions, which can only kill more. The mutants on the other six C1 files keep v9's record: those files are byte-equal to v9's (section 8 (v10) checks it). If any C1 file other than these two differs from the v9 record, that file's mutants are rerun too.

127 mutants (v9), every one expected killed on both platforms (M97 and M98 are killed by T52 alone where T53 is skipped); no accepted survivor. **Campaign of record (v9):** the module's blob is v8's (`05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`) and the five other source files outside the router are v8's (Q-2 to Q-16 unchanged), so the v8 campaign (all 125 on the v8 C1 tree, the orchestrator's record for round 9) stays the campaign of record for every mutant whose file is not `routers/build.py`, with one exception: M124, rerun because T67 changed (T67 is no killer of it). The rerun on the rebuilt v9 C1 tree, one process at a time, records the C1 tree id and the 8 C1 files' sha256: **M15, M56, M57, M58, M59, M92** (every table mutant whose file is `routers/build.py`), **M124, M126, M127**, the control (the unmutated v9 tree, all 146 cases green) and the red-before (the v9 test file on the v8 router: T68 (2) and T69 none, zero, empty-text and one fail; M126's text is that tree). v5's conservative rule below ("if only `turn_diff.py` or the test file differs, rerun every mutant on `turn_diff.py`") is set aside for v9 by decision `s2brake9`: the test file's changes are additions (T68, T69, two names, three T67 premise lines), which can only kill more, and six fake lines that give the gate the single-node answer, after which every test reaches the router's and the module's lines as in v8 (section 2f's table of killers); M124 is rerun as the check of that reading. The old texts are matched by text; each router mutant's line moves (v8 to v9: M15 383 to 385, M57 390 to 396, M92 397 to 403, M56 404 to 410; M58 and M59 stay at 369 and 370), and its text is unchanged and occurs once. M126 and M127 share an old text, which occurs once in the v9 router (each mutant alone). If any C1 file other than `routers/build.py` and the test file differs from the v8 record, that file's mutants are rerun too. **Campaign of record (v8, history):** Q-1 v8 changes twenty docstring lines of `turn_diff.py` (33-34, 389-396, 775-781, 801-803), so the run on the v7b blob (the round-8 candidate's campaign) no longer matches; the whole campaign, M1 to M125, runs once on the rebuilt v8 C1 tree, one process at a time, with the control (the unmutated tree, all 139 cases green) and the record of the C1 tree id and the 8 C1 files' sha256; that run is the campaign of record, and v7b's paragraph below is history. **No mutant is added, and none changes.** No mutant's old text lies in a changed line (A35: every old text of the table is an indented code line, or M23's `TRACKED_TOOL_IDS = frozenset(...)`, and the twenty lines are indented docstring prose), and every line number the table cites holds (each replacement keeps its line count), so the round-8 harness's anchors and EXPECT rows stand as they are. **The empty string needs no mutant (R8-1):** a mutant that masks the literal `""` at `:536` or `:560` (`masking("")`) is equivalent, since `_Masking.__call__` returns an empty text at once (`:407`, `if self._masker is None or not text:`), so it gives `""` and sets no flag; a mutant that makes it non-empty is a size mutation of the bound or the fit, outside this property, whose forms T21 and T26 already pin (section 3). T67 pins the decision `s2brake8`; it is no required killer of any mutant. **Which killers still discriminate (read on Q-18 v8):** the only test lines that change are T65's setup (its premises before and after the run), two walk lines, and four comment or docstring lines (section 6); T65's kill line for M124 and M125, `neutral_k.items() <= places.items()`, is unchanged and reached as before: under M124 the module masks the status words and under M125 `MASK_PROBLEM`, neither of which is `diff_seen` or `cover_seen`, so the two `count(...) == 1` premises hold under both mutants and the run reaches the kill line; T66's kill line for M124 is unchanged. Read for the changed docstring lines: T46 (the `_logged` census, which reads call forms of the source), T62 (`_MASK_SITES` and the module source through `_masking_calls`), the census block's 91 expressions and the section 7 table's old texts (A33, A35): none holds a changed line's text. No existing test, helper or constant of the file changes but those lines; the walk's new skip changes no outcome on the correct module (the one empty leaf of T65's frames, w.txt's diff, passed the old walk: one more pass over `""` gives `""`). Every mutant is expected killed as v7b expects it. **Campaign of record (v7b, history):** Q-1 v7b changes five docstring lines of `turn_diff.py` (33, 34, 753, 776, 777), so its blob is no longer round 7's and the round-7 record does not match it; the whole campaign, M1 to M125, runs on the rebuilt v7b C1 tree, one process at a time, with the control (the unmutated tree, all 138 cases green) and the record of the C1 tree id and the 8 C1 files' sha256; that run is the campaign of record, and v7's paragraph below is history. No old text, new text or killer changes: no mutant's old text lies in a changed line (A33), every line number this table cites holds (each replacement keeps its line count), and T65's repair leaves the line that kills M124 and M125 (`neutral_k.items() <= places.items()`) as it was. Every mutant is expected killed as v7 expects it. **v7:** M124 and M125 are new (R7-1: M124 masks the status word at `compared`'s return, `turn_diff.py:796`; M125 masks `MASK_PROBLEM` where `problems()` appends it, `:430`). M124's old text is M81's, M106's and M118's (each mutant alone); M125's occurs once and is no earlier mutant's. M124's new text adds a call of an attribute named `_masking`, so T62 `all` also kills it; M125's `self(...)` is no masking call by `_masking_calls`' rule (a call of `masking`, or of an attribute named `_masking` or `mask_text`), so T62 does not see it and T65 must. By reading, M125 also fails T44 every-string, fit-handback and failed-outcome and T60 (a masker that fails every pass turns the masked `MASK_PROBLEM` into `MASK_FAILED_TEXT`); those are not required killers. **Campaign of record (v7):** `turn_diff.py` is byte-identical to round 7's and no existing test changes, so the round-7 campaign (all 123 killed, the orchestrator's `NOTE-results.md` for round 7) stays the campaign of record for M1 to M123: an added test can only kill more mutants, and no earlier killer loses its test. Run only M124 and M125 on the rebuilt v7 C1 tree, with the control (the unmutated tree, all 138 cases green) and the record of the C1 tree id and the 8 files' sha256. If any C1 file other than the test file differs from round 7's, the round-7 record no longer matches: rerun that file's mutants as the v6 rule below says. **v6:** M119-M123 are new (R6-1: M119 to M121 the settled check, M122 the bound's own length check, M123 rule 6's one entry to the masker); M104 and M109 keep their labels on re-anchored old texts (Q-1 v6 rewrote `__call__`'s body: M104 is now the length check alone, M109 the unconditional second pass at 12 spaces); M77's and M90's killers are restated (the table below); every other v5 old text is unchanged in v6. New shared old texts: M119, M120 and M121; M101 and M122; M117 and M123 (each mutant alone). M91 and M92 survived the round-6 campaign (`G:\tmp\run-ad1332s2r6-camp\campaign.log`, 116 of 118 killed) and must die in v6's: either surviving is a hard stop of this amendment, not a waiver (section 4). **For the v6 harness call (`s2harness7`):** the C1 paths are the same eight; only Q-1 and Q-18 change among them, so all 123 are written and run on the rebuilt candidate.

**Which earlier killers still discriminate under v6 (read on Q-1 v6 and Q-18 v6; the campaign confirms).** v6's unconditional second pass can withhold a string by itself, so a killer that relied on the check being conditional, or on `_rendered`'s own end check, may stop discriminating. Every mutant whose killer touches `bound`, the checked ordinal, `_rendered`, the seams or the hash, diff and note masks:

| Mutant | v5 killer(s) | Under v6 | Case that discriminates in v6 |
|---|---|---|---|
| M7 (`return text`) | T24, T4, T27 | still: the raw text is handed out, the second pass is never reached | T24, T4, T27 |
| M35 (`full = raw`) | T57 path, T62 C78 | still: the value split by the cut is never masked whole, and no pass of the head catches it | T57 path, T62 C78 |
| M66 (notes unmasked) | T43 (2), T62 C83 | still; T63 note added | T43, T62 C83, T63 note |
| M67 (body unmasked) | T57 text, T62 C43 | still: the cut head of an unmasked body holds no form | T57 text, T62 C43 |
| M77 (`self.failed` not set) | listed six T44 cases | **every-string, fit-handback and failed-outcome do not discriminate** (in v5 either): their text fails on every string, so `_rendered` sets the flag itself | T44 text-only, native-seam, router-seam |
| M78, M79 (problems without `MASK_PROBLEM`) | T44 every-string, text-only; fit-handback | still: the problems are set from the tuple, which the mutant leaves without it | the same, and native-seam (M78), router-seam (M79) |
| M90 (`if outcome.failed:` dropped) | T44 failed-outcome, native-seam, router-seam | **failed-outcome does not discriminate in v6**: its double fails every pass, so the unconditional second pass over `MASKING_FAILED_TEXT` fails too and withholds the string. With v5's seam cases (a masker failing every pass) the same would hold, which is why `_SelectiveMasker` answers the target with `MASKING_FAILED_TEXT` and passes that text cleanly | T44 native-seam, router-seam |
| M91, M92 (adapters drop `failed`) | none in round 6 (survived) | discriminate: the field becomes `MASKING_FAILED_TEXT` with no flag, and `_rendered` cannot see it | T44 native-seam (M91), router-seam (M92) |
| M101 (`shown = cut`) | T56, T58, T59, T62 C79 | still: no last mask at all | T56, T58, T59 equal-after-the-last-mask, T62 C79 |
| M102, M103 (the ordinal unmasked, or tested unmasked) | T55, T59 masked-ordinal-taken, T62 C28 | still: the second pass runs only inside the masking the mutant removes or bypasses | the same |
| M104 (the bound) | T58 | still: T58's path is settled and too long, so only the length check withholds it | T58 |
| M105 (`_unique` sets no flag) | T59 no-masked-ordinal-free | still: `_CollapsingMasker`'s output `p.txt` is settled, so no pass sets the flag | T59 no-masked-ordinal-free |
| M108 (`_rendered`'s end check) | T44 every-string, failed-outcome | still: the text's last mask fails, and the mutant keeps the single `MASK_FAILED_TEXT` | T44 every-string, failed-outcome |
| M109 (no second pass) | T62 C25 only | discriminates behaviourally too | T62 C25, T63 (4), T64 |
| M111 (`text = joined`) | T62 C35 | unchanged: census only (the body is masked and checked before the join, and the join adds no form in any test) | T62 C35 |
| M116, M117, M118 (a hash or the diff unmasked) | T44 every-string, failed-outcome, T62 C81/C82/C85; T24, T4, T27 | still; T63 adds the real-masker case per field | the same, and T63 before-hash, after-hash, diff |

No other v5 killer depends on the check: the remaining mutants change reads, bounds, ordering, the loop, the router's measure or the census rows, none of which a second masking pass reaches.

**v5:** M97-M118 are new (R5-1 M97-M100, R5-2 M101-M105, R5-3 M106, R5-4 M107, rule 4 M108, and the census's mask rows M109-M118: section 2c maps each mask row to its mutant, M7 being C24's); M35, M51, M66, M78, M79, M81, M83, M87, M88 and M89 keep their labels on re-anchored old texts (Q-1 v5 rewrote those lines); every other v4 old text is unchanged in v5. New shared old texts: M12 and M100, M81 and M106 and M118, M88 and M107, M89 and M103 (each mutant alone; M51 and M87 still share theirs). M105's old text is the 16-space line in `_unique`; `_rendered`'s `    masking.failed = True` (4 spaces) and `_Masking`'s `            self.failed = True` (M77) are other texts. M102, M108 and M112 hold a backslash escape or quotes as the code does. **v4:** M7, M8 and M14 keep their labels on new old texts (the masker's outcome, the native adapter, the fast path); M90-M96 are new; no other label moved, and every other v3 old text is unchanged in v4. M8 and M91 share an old text. M91's and M92's new texts are one line each (an adapter that keeps the masker's text and drops its `failed` flag, as v3's adapters did; `MaskOutcome._replace`, a `NamedTuple` method). M14's `if True:` form is not a mutant: reading `MAX_TEXT_BYTES + 1` bytes first for a file the stat already reports larger gives the same result within the same bound. M2 and M40, M22 and M36, M26 and M38, M51 and M87, M73 and M74 share an old text (each mutant alone). M9's, M51's, M67's, M85's, M87's and M88's old texts hold a backslash escape inside the quotes, as the code does; M64's old text holds `|` (escaped `\|` in this table only; the code has a plain `|`). Uniqueness checked by reading Q-1 for the round-3 old texts as substrings, leading spaces included: `    not_covered = masking(NOT_COVERED)` (M68) is not inside the fallback's `            covered = masking(NOT_COVERED)`, `            return MASK_FAILED_TEXT` (M72) and `            self.failed = True` (M77) occur once (`entry.failed = True` is M37's, another text), the rule-3 `continue` carries its comment, the other `continue` lines do not. No mutant for docstrings, the note texts (pinned whole by the tests), the tracker blocks, `NOT_COVERED` (T35 pins it), the router's key allowance `_TURN_DIFF_KEY_BYTES` (13 bytes: it only chooses where the fit starts; the full measure after it is the guarantee, and T37 pins that measure to the real finalizer), the router's two warnings, and rule 5's split (F2 is its check). Before v5 none covered `finish()`'s masking of `BUILD_PROBLEM` or the masking of the ordinal's note `RENAMED_NOTE`; v5 adds M114 and M110 through T62's census rows C72 and C32 (T60 also kills M114). **For the harness call:** no new module; the eight C1 paths are unchanged, and in v3 only `turn_diff.py` gains or moves mutant texts (M7, M32, M35, M51, M53, M66-M70, M72 re-anchored; M73-M89 new); the red-before of T44-T50 on the round-3 C1 tree `f9b152826107` is a collection error (`MASK_PROBLEM` is missing there). **For the v4 harness call (`s2harness5`):** the C1 paths are the same eight; Q-1, Q-9 and Q-17a change, so all 96 are written and run on the rebuilt candidate. **For the v5 harness call (`s2harness6`):** the C1 paths are the same eight; only Q-1 and Q-18 change among them, so all 118 are written and run on the rebuilt candidate. **Campaign of record:** run once on the rebuilt candidate (all 123), recorded with the C1 tree id and the 8 files' sha256; a later builder whose files match does not repeat it; if only `turn_diff.py` or the test file differs, rerun every mutant on `turn_diff.py` (all but M1, M2, M8, M15-M21, M29, M30, M39, M40, M56-M59, M62-M64, M91, M92); if another C1 file differs, rerun that file's mutants too.

## 8. Focused commands, gate, briefs

From the worktree root, single process, after staging the C1 paths:

- **F1 (C1):** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1332_s2_turn_net_diff.py tests/test_ad1332_s1_apply_patch.py tests/test_ad546_native_builder_harness.py tests/test_ad1200_repository_instruction_wire.py tests/test_ad1200_repository_instruction_transport.py tests/test_ad1205_fault_paths.py tests/test_ad1152_agentic_correlation.py tests/test_ad1224_durable_tool_start.py tests/test_ad1240_tool_result_delivery.py tests/test_bf680_token_usage_fallback.py tests/test_bf754_mcp_callable_definitions.py tests/test_bf965_unoffered_tool_refusal.py tests/test_ad545_agentic_loop.py tests/test_ad1320_agentic_budget_awareness.py tests/test_ad1324_srp_layout.py tests/test_ad1337_render_seam.py tests/test_code_reviewer.py tests/test_agent_evals.py tests/test_bf896_executor_identity_and_blocks.py tests/test_ad1359_followup_review_suggestions.py tests/test_builder_agent.py tests/test_bf904b_dispatch_and_visiting.py tests/test_bf844_visiting_builder_cleanup.py tests/test_builder_api.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1344_constitution_write_refusal.py tests/test_ad1361_refusal_next_actions.py tests/test_bf943_captain_document_write_refusal.py tests/test_bf911_protected_config_write_refusal.py tests/test_ad1270_night_orders_recall.py tests/test_ad1346_admission_service.py tests/test_ad1346_admission_build_test_sink.py tests/test_bf897_build_pipeline_scale_and_checkout.py tests/test_bf904a_failed_build_restore.py tests/test_bf904b_sealed_core_observation.py -q -n 0` (35 files, census items 1-8 and 11: the last six read or drive `routers/build.py`; v9: the files of F1 that import or drive `routers/build.py` are the ten section 5 item 17 lists, and none but the new file reaches the gate, so F1 is unchanged).
- **F1b (v10), the POSIX stand-in.** Single process, after F1: `tests/test_ad1332_s2_turn_net_diff.py` and `tests/test_ad1200_repository_instruction_wire.py` with the orchestrator's stand-in plugin `G:\tmp\ci2225\emu_posix_nul.py` loaded as for the 2026-12-23 measurement (it makes `os.path.realpath` raise on a NUL character as POSIX does), and the new file once more without it. Expected: the new file 149 passed and 2 skipped both ways; the AD-1200 wire file 56 passed under the plugin (on the head's module under it: the CI's two failures). F1 itself is unchanged in v10 (35 files; the AD-1200 wire file is already in it), and on Windows it cannot fail for CI-1: only the plugin, or Linux CI, makes the premise true.
- **F2 (C1):** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (layers `check_architecture_principles.py:1132-1141`; `AgenticLoop`'s srp row keeps its `lines` trigger, `architecture-baseline.yaml:665-669`, and its methods stay 13). Round 3: it must report no `srp-size` finding for `turn_diff.py` (the round-3 candidate failed with `TurnDiffTracker` at 17 direct methods; v3 has 13, `_Comparison` 4, section 2a rule 5).
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.

- **B5 (C1), the work-limit measurement.** Save as a `.py` file in the scratch folder (never inline) a copy of `G:\tmp\review-ad1332s2\probe_resource_cost.py` with its `CANDIDATE` path (in `probe_support.py`) pointed at the build, and run it. Record, for the 10,000-line case, `finish_seconds`; for the 30,000- and 60,000-line cases, that the entry shows hashes only with the `more than 10,000 lines` note. Hard stop if the 10,000-line `finish_seconds` exceeds 2.0 (the probe calls `finish` on the loop directly, so its heartbeat delay measures the thread's work, which the harness now keeps off the loop: T30). **v4:** re-run on the rebuilt candidate (the read path changed, R4-2); round 4 recorded 0.217 s; the 2.0 s bound and its hard stop are unchanged. **v5:** re-run on the rebuilt candidate (`compared` adds a checked mask per path and `_rendered` one per text); round 5 recorded 0.167 s (the reviewer 0.151 s); bound and hard stop unchanged. **v6:** re-run and recorded; the probe's tracker has no masker, so v6's second pass does not run there (round 6 recorded 0.2117 s); bound and hard stop unchanged. B7 measures the masked path.
- **B6 (C1), the fit measurement (new in v4: `fit_handback`'s masker input changed).** Save as a `.py` file in the scratch folder a probe that builds T37's 1,080-line event as T37 builds it (a real native build, then the payload `_run_build` emits) and times `build_router._with_turn_diff` three times, the runtime's masker None, a working real `SecretMasker` (`_real_masker`'s shape) and a failing one (`_failing_masker`'s); record each call's seconds, `_stream_frame_bytes` of each result, and the size of `_finalize_frame` for each result at `sys.float_info.max` and sequence `2**63 - 1`. Hard stop if any pair of sizes differs or any call takes over 1.0 s (round 4's reviewer measured 2.1 to 18.0 ms for 1 to 131 serializations). **The numbers this contract pins:** B5's 2.0 s (here, hard stop in section 4); the largest frame, T37 (`_stream_frame_bytes` equal to `_finalize_frame`'s size at those two values; the 1,080- and 1,110-line premises) and T25/T26's byte bounds; B6's 1.0 s (here). B6 records the fit's cost; it adds no bound to the code. **v5:** re-run (the fit's left-out text now passes `_rendered`); round 5 measured about 1 ms per fit; bound and hard stop unchanged. **v6:** re-run and recorded (the working real masker's fit now makes one more pass per string it masks; round 6 measured about 1 ms); bound and hard stop unchanged. **v9:** each of the three runtimes the probe passes to `_with_turn_diff` gains `intent_bus=SimpleNamespace(forwards_to_peers=False)` (section 2f: a runtime without a bus now raises `AttributeError` at the gate); re-run and recorded; bound and hard stop unchanged.
- **B7 (C1, new in v6), the masked cost.** Save as a `.py` file in the scratch folder (never inline) a copy of `G:\tmp\review-ad1332s2-r6\probe_masking_cost.py` with its candidate path pointed at the build, as B5's copy is, and run it. Record each `MASKING_COST` line (mask calls and seconds per case: one 10,000-line file, 64 ordinary files, 64 files with a failing masker, 64 files at the end of the ordinal search) and the `MASKING_COST_SUMMARY` line. Hard stop if the 10,000-line case's `finish` takes over 2.0 s (B5's bound, applied to the masked path). The estimate (section 2d): about 0.3 to 0.35 s and about 650 to 700 calls for 64 ordinary files; the failing-masker case unchanged from round 6 (4,545 calls); a value outside the estimate but under the hard stop is recorded, not a stop.
- **Census check (C1, v6; the orchestrator runs it, not the Builder).** After the build, before F1: the AST script of section 2c reads the census block (`census turn_diff.py v6`) and the built `turn_diff.py`; a site with no row, a row whose expression is not found exactly once, a row whose `last` does not match its site, or a breach of rule 6 (the one entry to the masker) stops the build (section 4, hard stop). For the orchestrator's `census_v5.py`: rules 1 to 5 read the v6 block exactly as they read v5's (same five fields, same kinds, same vocabulary; only the header line changes); rule 6 adds three checks of a few lines each, as section 2c states them. **v7:** the block (header `census turn_diff.py v6`, 91 rows) and the module are unchanged, so `census_v6.py` reads it with rules 1 to 6 as it did on the v6 candidate; no test reads the contract's text (section 16, v7). **v8:** the block stays verbatim (header `census turn_diff.py v6`, 91 rows, 92 sites): the twenty changed lines are docstring text and add no construction site; `census_v6.py` runs again only because the blob changed and must pass unchanged (A35 says why no new docstring text can read as a row expression or a call). **v10:** the block stays verbatim (header `census turn_diff.py v6`, 91 rows, 92 sites); the constructor's guard, its `_logged("root", exc)` and the `_read_side` tuple add no site of the census's kinds, and the four new docstring lines add none (section 2g, A44); `census_v6.py` runs again because the blob changed and must pass unchanged. F2 again: `TurnDiffTracker` keeps 13 direct methods (the guard is in `__init__`'s body), and the class grows by 6 lines, its docstring's one and the guard's five (limit 500).

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1332-s2 --receipt logs/gates/ad-1332-s2.receipt.json` on the candidate on main, at the count **Gate workers** sets, after `--preflight-only`.

**Standing rules for the Builder and the reviewer (the Captain, 2026-12-22):**
- Never pipe long inline Python through PowerShell: save a probe as a `.py` file in the scratch folder and run the file.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through; Defender settings and exclusions are never changed.

**Builder brief.** Apply Q-1 to Q-18 in order (v4's brief named Q-1 to Q-17c; Q-18, the test file, was always part of C1) on `88e5c6dff` (the base for `src/` and `tests/`; main's later commits touch neither a C1 path nor an F1 file), then stage the 8 paths; the orchestrator then runs the census check (above); then F1, F2, B5, B6 and B7. Every SEARCH must match once; T1 to T69 must give section 6's results; stop on any hard stop in section 4. Do not edit an existing test to make F1 pass. Then run the campaign (section 7): v9 reruns M15, M56, M57, M58, M59, M92, M124, M126 and M127 with the control and the red-before, on top of v8's record (v8 ran all 125 on the v8 blob; v7b ran all 125 on its own blob; v7 ran M124 and M125 only, while `turn_diff.py` equalled round 7's). The Captain's standing rules above apply to every command.

**Builder brief (v10).** No Builder edit is needed: the repair in hand (`G:\tmp\bld-s2fix1`) is the v10 text. The orchestrator rebuilds the candidate by script from main `88e5c6dff` with every Q block applied (`G:\tmp\bld-ad1332s2r11`), runs the module and test-file check below, the census script, F1b, F1 and F2, then the rerun of section 7 (v10) with its control and red-before; then round 11; then C3 (section 4, item 4).

**Builder brief (v11).** No Builder edit: v11 changes only this contract's prose and the Q-K1 and Q-K2 lines. The orchestrator rebuilds the candidate by script from main `88e5c6dff` with every Q block applied (`G:\tmp\bld-ad1332s2r12`), runs the blob check below, the census script, the ledger regeneration and F3; then round 12; then C3 (section 4, item 4) with v11's contract, trackers and ledger pair.

**Blob check (v11, before the census; read-only, no Python).** In the rebuilt candidate, with its C1 paths in the index: `git ls-files -s src/probos/cognitive/swe_harness/turn_diff.py tests/test_ad1332_s2_turn_net_diff.py` gives the blobs `f88d86493e10d92acdc20dd1b94f31e700547c74` and `704fa054de2f212cbcc183cbb70150c9efed2294` (the v10 candidate's, read on its staged tree `00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1` in this call), and `wc -l` gives 912 and 2,682; the other six C1 files equal the v10 candidate's (`git diff --no-index --quiet` per file against `G:\tmp\bld-ad1332s2r11`). Against that tree, `git diff --cached --numstat 00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1` lists only `prompts/ad-1332-s2-turn-net-diff.md` (if staged), `PROGRESS.md` (`1 1`), `DECISIONS.md` (`1 1`) and the ledger pair if the regeneration changes it. Any other result is a hard stop (section 4).

**Module and test-file check (v10, before the census; read-only, no Python).** From the rebuilt candidate, with its C1 paths in the index: (1) against the repair in hand, `git diff --no-index --quiet G:/tmp/bld-s2fix1/src/probos/cognitive/swe_harness/turn_diff.py src/probos/cognitive/swe_harness/turn_diff.py` and `git diff --no-index --quiet G:/tmp/bld-s2fix1/tests/test_ad1332_s2_turn_net_diff.py tests/test_ad1332_s2_turn_net_diff.py` each exit 0 (the candidate equals the repair byte for byte; if one side was written with CRLF endings, add `--ignore-cr-at-eol` and say so); (2) against the head, `git diff --no-index --unified=0 <head turn_diff.py> src/probos/cognitive/swe_harness/turn_diff.py`, the head's file being `git show aa067789e:src/probos/cognitive/swe_harness/turn_diff.py` written out by the build script (blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`, 905 lines), gives exactly the four hunks of section 2g (`@@ -237 +237,2 @@`, `@@ -240 +241 @@`, `@@ -574 +575,2 @@`, `@@ -591 +593,6 @@`), each `+` line equal to section 2g's, `--numstat` `11 4`, and `wc -l` 912; the test file against `git show aa067789e:tests/test_ad1332_s2_turn_net_diff.py` (blob `33603d42e6e1d4c3010b690ed65cb8a0f755b4d6`, 2,610 lines) gives exactly three hunks, `@@ -1457,2 +1457,2 @@`, `@@ -1501 +1501,4 @@` and `@@ -2610,0 +2614,69 @@`, `--numstat` `75 3`, and `wc -l` 2,682; (3) the other six C1 files equal the v9 candidate's (`G:\tmp\bld-ad1332s2r10`, `git diff --no-index --quiet` per file). Every new line differs from the old line at its place, and unchanged lines separate the hunks, so git cannot merge or split them. Any other result is a hard stop (section 4). In the batch worktree, after C3 is applied, the same holds as `git diff --numstat aa067789e -- src/probos/cognitive/swe_harness/turn_diff.py tests/test_ad1332_s2_turn_net_diff.py` giving `11 4` and `75 3`.

**Module blob check (v9 only, kept for reference; v10 runs the module and test-file check above instead; before the census; read-only, no Python).** From the build worktree, with the candidate's C1 paths in the index: `git ls-files -s src/probos/cognitive/swe_harness/turn_diff.py` gives the blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215` (the v8 candidate's), and `wc -l` gives 905. The same check without the index: `git diff --no-index --quiet G:/tmp/bld-ad1332s2r9/src/probos/cognitive/swe_harness/turn_diff.py src/probos/cognitive/swe_harness/turn_diff.py` exits 0. Either one differing is a hard stop (section 4).

**Router check (v9; read-only, no Python).** `git diff --no-index --unified=0 G:/tmp/bld-ad1332s2r9/src/probos/routers/build.py src/probos/routers/build.py` (the v8 router, blob `34de675e2d3674b0f18a48d31d9d2a4233883d47`; or `git show 34de675e2d36` written out by the build script) gives exactly two hunks. Hunk `@@ -382 +382,3 @@` removes `    no fitted form passes the stream's own measure."""` and adds:
```text
    no fitted form passes the stream's own measure. v9 (R9-1, #2238): ``payload`` unchanged too when the runtime's
    intent bus forwards to peers (``forwards_to_peers`` not False): the selected result may then be a peer's, made
    under its masker, so a federation-wired runtime gets no turn diff, a local build's included, until #2238 lands."""
```
Hunk `@@ -384,0 +387,4 @@` adds, after `        return payload` (the key check's return):
```text
    # v9 (R9-1, #2238): with federation wired the selected result may be a peer's, made under its masker
    if rt.intent_bus.forwards_to_peers is not False:
        logger.debug("AD-1332 S2: federation is wired, so the result may be a peer's; the turn diff is left out")
        return payload
```
`git diff --no-index --numstat` of the two files gives `7 1` (7 added, 1 deleted), and the v9 router is 6 lines longer than the v8 router. Every new line differs from the old line at its place, and the old lines 383-384 (`    if "turn_diff" not in result_data:`, `        return payload`) separate the hunks, so git cannot merge or split them. Compare the files as the build script writes them; if one has CRLF endings, add `--ignore-cr-at-eol`. Any other hunk, count or `+` line is a hard stop (section 4).

**Q-1 check (v8, before the census; read-only, no Python; kept for reference, run before round 9).** From the build worktree, with the candidate's C1 paths in the index: `git diff --no-index --unified=0 <v7b turn_diff.py> src/probos/cognitive/swe_harness/turn_diff.py`, where the v7b file is the round-8 candidate's (`G:\tmp\bld-ad1332s2r8b\src\probos\cognitive\swe_harness\turn_diff.py`, blob `98fb7790b77ea329a88665b4f2ae31487687592e`, 905 lines; or `git show 98fb7790b` written out by the build script). Pass when the output holds exactly four hunks, with headers `@@ -33,2 +33,2 @@`, `@@ -389,8 +389,8 @@`, `@@ -775,7 +775,7 @@` and `@@ -801,3 +801,3 @@`, each `+` line equal to the v8 text in section 2e (the v8 paragraph "The module's docstrings, changed"), and `wc -l` of the built file gives 905. The same check as a count: `git diff --no-index --numstat` of the two files gives `20 20`. Any other hunk, a different count or a different line count is a hard stop (section 4). Both files are compared as the build script writes them (the same line endings); if one has CRLF endings, add `--ignore-cr-at-eol`. Every one of the twenty new lines differs from the v7b line at its place (read line by line in this call), so git cannot split a hunk on an unchanged line inside it. A second, executable-identity check for the reviewer and the orchestrator alike: the docstring-stripped ASTs of the v7b and v8 modules are equal (round 8's reviewer ran the same check on v7 against v7b).

**Q-1 check (v7b, kept for reference; it was run before round 8).** From the build worktree, with the candidate's C1 staged: `git diff --no-index --unified=0 <round-7 turn_diff.py> src/probos/cognitive/swe_harness/turn_diff.py`, where the round-7 file is the v7 candidate's (`G:\tmp\bld-ad1332s2r8\src\probos\cognitive\swe_harness\turn_diff.py`, blob `89e8a9dabf17684b297e0ba6223abc3f56c61a8d`; or `git show 89e8a9dab` written out by the build script). Pass when the output holds exactly three hunks, with headers `@@ -33,2 +33,2 @@`, `@@ -753 +753 @@` and `@@ -776,2 +776,2 @@`, each `+` line equal to the v7b text in section 2e, and `wc -l` of the built file gives 905. Any other hunk, or a different line count, is a hard stop (section 4). The same check as a count: `git diff --no-index --numstat` of the two files gives 5 added and 5 deleted lines. Both files are compared as the build script writes them (the same line endings); if one has CRLF endings, add `--ignore-cr-at-eol`.

**Not rerun in v10:** B5, B6 and B7 (the repair adds one `try` per tracker construction and no work per read; their v8 and v9 records stand).

**Review brief (GPT Diff Reviewer, round 13, a DELTA review of the v12 prose repair; decision `s2ci5`).** "#1535 slice S2, round 13: a delta review of the v12 prose repair. Nothing executable changed. (1) **The blobs:** in the candidate `G:\tmp\bld-ad1332s2r13`, once its index holds every path, confirm that `git ls-files -s src/probos/cognitive/swe_harness/turn_diff.py tests/test_ad1332_s2_turn_net_diff.py` gives the blobs `f88d86493e10` and `704fa054de2f` (those of rounds 11 and 12, byte for byte); if either differs, stop and report that as the finding. (2) **The delta, and nothing else:** `git diff --cached e18c3faf48b40bf289496054201d1a4ad00a5a67` in that candidate (round 12's tree). The expected paths are this contract, one line of `PROGRESS.md` (Q-K1's `twelve review rounds` becomes `thirteen review rounds`) and the ledger pair only if its regeneration changed it; `DECISIONS.md` must not differ, and any other path is a finding. Then `git diff --no-index` of the orchestrator's copy of v11 (`C:\Users\seang\.copilot\session-state\c0314129-70e0-4bd8-886d-13c44f6c0396\files\next\nextq\ad1332s2-contract.v11.md`) against the candidate's `prompts/ad-1332-s2-turn-net-diff.md`: it must show exactly the ten hunks of decision `s2ci5` (1 the header's v12 line; 2 section 1's `Kind` line; 3 section 1's `Text` line; 4 in section 8, this brief and the v12 note line after round 12's brief, which stays verbatim; 5 section 12's tracker-line note; 6 section 13's v12 line; 7 section 13's stem and status-word line; 8 section 13's `Counts for the build script (v12)`; 9 Q-K1's one word; 10 section 16's v12 rows A49 to A54 and the v12 sentence of its not-verified paragraph), which `git diff` with its default three lines of context shows as eight (hunks 2 and 3 are adjacent lines, and hunks 7 and 8 are four lines apart), and no line inside the Q-1, Q-18 or Q-K2 fences may change. Then the C3 message file: its last paragraph reads `Contract v12 (decisions s2ci1, s2ci3 and s2ci5) and the tracker entries' counts.` (section 4, item 4, keeps v11's sentence as history: decision `s2ci5` limits v12 to ten hunks, and the message file is the text C3 uses). Round 12 (NOT READY, no runtime defect) found R12-1: its brief's check (4) applied the status words to every added prose line and cited `scripts/gen_ad_ledger.py:126-131`, while section 13 bound them to tracker and commit text, and the word `STAGED` (line 136 of that file on the base) occurs in the contract's own prose. (3) **The criteria; each names the artefacts it binds and the tree it is read on:** (a) the tracker lines (the candidate's `PROGRESS.md` line from Q-K1 and its `DECISIONS.md` lines from Q-K2), the C3 message file and the PR paragraphs of section 10 hold none of the three banned stems, `fix`, `clos` and `resolv`, case-insensitive (the orchestrator's text rule for GitHub text, GitHub's issue-linking keywords matched as stems, applied by the orchestrator's `audit\scan_msg.py` outside this repository; no repository file defines it), and none of the eleven status words of `scripts/gen_ad_ledger.py:132-138` as the candidate holds that file (equal to the base's, `88e5c6dff`); the contract's own prose and its code identifiers are outside both lists; (b) the contract, as the candidate holds it, holds zero non-ASCII characters; (c) every round count the slice states as a total reads thirteen in the candidate: Q-K1 and the candidate's `PROGRESS.md` line, section 1's `Kind` line, section 12's tracker-line note and section 13's v12 line; a count inside an earlier round's brief, an earlier version's header line or an earlier version's record is history. (4) **The offsets:** section 13's `Counts for the build script (v12)` gives Q-1's and Q-18's code-block lines and the two offsets (module line = contract line - 1015, test line = contract line - 2462); check them against the candidate's contract with a line-numbered search for the two fences. (5) **The classification, and no other sibling search:** put every hit of `126-131`, `status word`, `banned stem`, `twelve` and `round 12` in the candidate's contract in one class, correct as written or history kept verbatim; section 16, A53, is the architect's classification: confirm or extend it; a hit in neither class is a finding. Out of scope (as rounds 11 and 12 left them): the module and the test file, the campaign of record, F1, F2, the census, the red-before, the answers to R11-1 to R11-3 and E-1 that round 12 upheld, and the follow-ups section 12 records. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which amendment, v12 included), a size tag, the claim it breaks and the smallest repair; say whether v12's answer to R12-1 holds." **After round 13 (for the orchestrator):** a NOT READY needs a new decision; a redesign is no longer an option for this contract (section 2b). READY lets C3 go on the batch head (section 4, item 4, with the message file's v12 paragraph), then the new gate and the CI watch of round 11's paragraph below.

(v13: round 13's check in item (2) of the C3 message file, which named a paragraph, and the count in its criterion (c) no longer apply, and its after-line gives way to the round-14 brief's below; R13-1, decision `s2ci7`)

**Review brief (GPT Diff Reviewer, round 14, a DELTA review of the v13 prose repair; decision `s2ci7`).** "#1535 slice S2, round 14: a delta review of the v13 prose repair. Nothing executable changed. (1) **The blobs:** in the candidate `G:\tmp\bld-ad1332s2r14`, once its index holds every path, confirm that `git ls-files -s src/probos/cognitive/swe_harness/turn_diff.py tests/test_ad1332_s2_turn_net_diff.py` gives the blobs `f88d86493e10` and `704fa054de2f` (those of rounds 11 to 13, byte for byte); if either differs, stop and report that as the finding. (2) **The delta, and nothing else:** `git diff --cached 049e387d2c1ad358d97d95a2b32c03a55f92b770` in that candidate (round 13's tree). The expected paths are this contract, one line of `PROGRESS.md` (Q-K1's `- **Change.**` line: `thirteen review rounds` becomes `a review of the whole candidate and of each repair after it`) and the ledger pair only if its regeneration changed it; `DECISIONS.md` must not differ, and any other path is a finding. Then `git diff --no-index` of the orchestrator's copy of v12 (`C:\Users\seang\.copilot\session-state\c0314129-70e0-4bd8-886d-13c44f6c0396\files\next\nextq\ad1332s2-contract.v12.md`) against the candidate's `prompts/ad-1332-s2-turn-net-diff.md`: it must show exactly the changes H1 to H13 that section 16's A55 lists with their v13 lines (H1 the header's v13 line; H2 the commit-body rule of section 1's `Status` line and of section 4's lead; H3 section 1's `Kind` line; H4 three phrases of section 4 item 4; H5 in section 8, the v13 note after round 13's brief, which stays verbatim, and this brief; H6 the instruction line and the paragraph line of section 10's `Review` part; H7 section 12's `DECISIONS.md` line number; H8 section 12's tracker-line note; H9 section 13's v12 line; H10 section 13's new v13 line; H11 section 13's `Counts for the build script (v13)`; H12 one phrase of Q-K1; H13 section 16's v13 rows and the v13 sentence of its not-verified paragraph); adjacent changes may merge into one default-context hunk; no line inside the Q-1, Q-18 or Q-K2 fences may change. H2's second line (section 4's lead) is not in decision `s2ci7`'s table: the architect found it while drafting v13, the same claim as section 1's, and reworded it the same way (A56). Round 13 (NOT READY, no runtime defect) found R13-1: v12's section 13 line and round 13's own brief bound a criterion to the position of a sentence in the C3 message file, an artefact outside the contract; v13 deletes that clause and states criterion (d) by content. (3) **The criteria; each names the artefacts it binds and the tree it is read on:** (a) the tracker lines (the candidate's `PROGRESS.md` line from Q-K1 and its `DECISIONS.md` lines from Q-K2), the C3 message file and the PR paragraphs of section 10 hold none of the three banned stems, `fix`, `clos` and `resolv`, case-insensitive (the orchestrator's text rule for GitHub text, GitHub's issue-linking keywords matched as stems, applied by the orchestrator's `audit\scan_msg.py` outside this repository; no repository file defines it), and none of the eleven status words of `scripts/gen_ad_ledger.py:132-138` as the candidate holds that file (equal to the base's, `88e5c6dff`); the contract's own prose and its code identifiers are outside both lists; (b) the contract, as the candidate holds it, holds zero non-ASCII characters; (c) outside history (an earlier version's header line, an earlier round's brief and the note after it, an earlier version's paragraph, record, acceptance line or counts, and section 16's rows), no statement of the candidate's contract or of its `PROGRESS.md` line gives the slice's total number of review rounds or names a numbered round as the one C3 or acceptance waits on; (d) the C3 message file contains section 4 item 4's subject line, every sentence of item 4's body and the line `Refs #1535.`; this criterion makes no claim about the file's paragraphs, its lines or where any text sits in it. (4) **The offsets:** section 13's `Counts for the build script (v13)` gives Q-1's and Q-18's code-block lines and the two offsets (module line = contract line - 1020, test line = contract line - 2467); check them against the candidate's contract with a line-numbered search for the two fences. (5) **The classification, and no other sibling search:** put every hit of `thirteen`, `round 13`, `last paragraph`, `15352`, `aa067789e` and `Contract v1` (each matched case-sensitively) in the candidate's contract in one class, correct as written or history kept verbatim; section 16, A57, is the architect's classification: confirm or extend it; a hit in neither class is a finding. Out of scope: everything rounds 11 to 13 upheld (among them the answers to R11-1 to R11-3 and E-1), the module and the test file, the campaign of record, F1, F2, the census, the red-before, and the follow-ups section 12 records. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which amendment, v13 included), a size tag, the claim it breaks and the smallest repair; say whether v13's answer to R13-1 holds." **After this round (for the orchestrator):** if it is READY, it is the slice's last review round: C3 goes on the batch head (section 4, item 4), then the new gate and the CI watch of round 11's paragraph below. A NOT READY needs a new decision; a redesign is no longer an option for this contract (section 2b).

**Review brief (GPT Diff Reviewer, round 12, a DELTA review of the v11 prose repair; decision `s2ci3`).** "#1535 slice S2, round 12: a delta review of the v11 prose repair. Nothing executable changed. First, in the candidate `G:\tmp\bld-ad1332s2r12` once it is staged, confirm that `git ls-files -s src/probos/cognitive/swe_harness/turn_diff.py tests/test_ad1332_s2_turn_net_diff.py` gives the blobs `f88d86493e10` and `704fa054de2f` (round 11's, byte for byte); if either differs, stop and report that as the finding. Then review the delta only: `git diff --cached 00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1` in that candidate (round 11's staged tree; the expected paths are this contract, one line of `PROGRESS.md`, one line of `DECISIONS.md`, and the ledger pair if the regeneration changed it), the contract's own diff v10 to v11 (`git diff --no-index` of the orchestrator's copy of v10 and the candidate's `prompts/ad-1332-s2-turn-net-diff.md`), and the C3 message file (its `Contract v11 (decisions s2ci1 and s2ci3)`). Round 11 (NOT READY, no runtime defect) found R11-1 (the audit row said `_wire_bytes` handles a lone surrogate with `surrogatepass`; it is strict, `turn_diff.py:363`), R11-2 (five copies credited the Linux CI with CI-2; the run's two failures are CI-1's, and CI-2 came from the audit by reading that followed) and R11-3 (T71's `real` case would not pass on Windows: it fails at test line 2676 with `FileNotFoundError`); decision `s2ci3` (design holds, continue) adds E-1 (ELOOP and ENAMETOOLONG said to reach the same handler on both platforms, with no basis). Section 2g's v11 paragraph gives v11's text for each. **Do:** (1) **the sibling search:** search the whole contract (its header, its Q blocks, sections 10 and 12 and the history sections included), the candidate's `PROGRESS.md` and `DECISIONS.md` lines and the C3 message for each of `found`, `Linux CI`, `CI-2`, `surrogate`, `would pass`, `2675`, `ELOOP`, `same handler`, `same class`, `Windows raises`, `POSIX-only`, `eleven`, and put every hit in one class: correct as written, history kept verbatim (an earlier round's brief, an earlier version's header line or record), or wrong (a finding); the architect's classification is section 16, A46: confirm or extend it; (2) **the basis check:** every claim about Windows or POSIX behaviour in the delta and in sections 2g, 3, 6, 7, 11, 12 and 17 names its basis (the CI run 51215996248, a stand-in, a measurement on the orchestrator's host, or reading); a claim without one, or with a basis that does not support it, is a finding; (3) **one premise re-execution and nothing else:** T71's `real` case with only its `skipif` removed, alone, `-n 0`, on Windows, must fail at test line 2676 (`os.stat(shown)` raising `FileNotFoundError` inside the `pytest.raises(NotADirectoryError)` that opens at line 2675); report the line and the exception; (4) check that Q-K1 and Q-K2 equal the candidate's `PROGRESS.md` and `DECISIONS.md` lines (the date filled in), that each round count of the slice reads twelve, and that no added prose line holds a banned stem, a status word of `scripts/gen_ad_ledger.py:126-131` or a non-ASCII character. Out of scope (as round 11 left them): the module and the test file, the campaign of record, F1, F2, the census, the red-before, and the follow-ups section 12 records. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which amendment, v11 included), a size tag, the claim it breaks and the smallest repair; say whether v11's answers to R11-1, R11-2, R11-3 and E-1 hold." **After round 12 (for the orchestrator):** a NOT READY needs a new decision; a redesign is no longer an option for this contract (section 2b). READY lets C3 go on the batch head (section 4, item 4), then the new gate and the CI watch of round 11's paragraph below.

(v12: round 12's check (4) scoped the stems and status words to every added prose line and cited `126-131`, the drafting worktree's lines; v12 binds both lists to the tracker lines, the C3 message and the PR paragraphs, at `scripts/gen_ad_ledger.py:132-138` on the base and the candidate; R12-1)

**Review brief (GPT Diff Reviewer, round 11, a DELTA review of the v10 repair; decision `s2ci1`).** "#1535 slice S2, round 11: the post-CI repair of the per-turn net diff. Review the delta only, not the whole candidate: `git diff aa067789e` in the repair candidate once it is staged (the batch head `aa067789e0754a7201f960960aaea27aed14b767` is the v9 candidate, reviewed whole in round 10, plus PR #2225's files; the delta is `src/probos/cognitive/swe_harness/turn_diff.py`, 11 lines added and 4 removed, and `tests/test_ad1332_s2_turn_net_diff.py`, 75 added and 3 removed) and the contract's own diff, v9 to v10 (its header, sections 2a, 2g, 3, 4, 6, 7, 8, 10 to 13, 15 to 17, Q-1, Q-18, Q-K1, Q-K2). The Linux CI of PR #2225 (run 51215996248, shard 2, job 158194026756, `2 failed, 21268 passed`) failed `test_native_unusable_workdir_preserves_existing_request[bad\x00path-False]` and `[bad\x00path-True]` at `turn_diff.py:591`. Findings (decision `s2ci1`: design holds, continue): **CI-1** (P2, ordinary, a regression of slice 2): on POSIX `os.path.realpath` raises `ValueError` for a NUL character, and `TurnDiffTracker.__init__` let it out of `run_build`; **CI-2** (P3, ordinary): `_read_side` caught only `FileNotFoundError`, so on POSIX a target under a regular file (`NotADirectoryError`) became a tombstone and `RECORD_PROBLEM` where Windows reads it absent. **The repair (contract section 2g):** the constructor wraps `os.path.realpath(display_root)` in `try`, and on any `Exception` logs `_logged("root", exc)` and keeps `self._root = None`, so paths are shown whole; `_read_side` catches `(FileNotFoundError, NotADirectoryError)` and returns `_ABSENT`; two docstrings say so; `_LOG_LABELS` gains `root` (ten); T45's `root` case builds its tracker inside a `monkeypatch.context()` that makes `os.path.realpath` raise for the constructor only; T70 and T71 are new, each with a `stand-in` case (every platform) and a `real` case (POSIX only); M128 to M130 are new. **Shared contracts the delta does not touch (confirm each):** the `TurnDiffTracker` signature (keyword-only `targets_of`, `read_policy`, `display_root`, `masker`), the `TurnDiff` and `FileDiff` `to_dict` form, the `build_generated` key and its fit, the `_logged` format string (`"AD-1332 S2: the turn diff's %s step failed (%s)"`), `native_builder.py` and the five other C1 source files (byte-equal to the head's), the census block (`census turn_diff.py v6`, 91 rows, 92 sites) and rule 6, section 2f's gate. What the delta touches is internal: the label census (module and test file only) and one exception mapping inside `_read_side`. **Properties to verify:** (1) the constructor never raises for any `display_root` (a `str` or `Path` that holds a NUL character, is relative, missing or unreadable); when it drops the root, it logs only `root` and the exception's type name; (2) with the root dropped, every shown path is the whole path, masked and shortened exactly as before, and no root text reaches the log; (3) the AD-1200 behaviour holds: `run_build` goes on with an unusable `work_dir`, and the first request carries `str(cwd)`; (4) ENOTDIR on either side (the first touch and the end) reads as `absent`, and every other `OSError` is still a tombstone or a comparison failure; (5) the census: ten `_logged` sites and ten labels, and T46 fails on an eleventh. **The property no round has examined: the same hand-back on both platforms.** For each OS call of the module (v10 `:240` `os.stat`, `:246` `open`, `:596` and `:639` `os.path.realpath`, `:640` `os.path.normcase`), the POSIX exception classes are either caught by the caller or mapped the same way as on Windows. Enumerate by reading: `realpath` (the NUL `ValueError`; `UnicodeEncodeError` for a lone surrogate), `stat` (ENOTDIR, ELOOP, ENAMETOOLONG, EACCES), `open` (`IsADirectoryError` against Windows' `PermissionError` when a file is replaced by a directory between the stat and the open), `normcase` (identity on POSIX); for each class, name the test whose `real` case (not a stand-in) runs on Linux CI, or say that none does. Section 2g's table is the architect's audit by reading: confirm or extend it. **This host is Windows, like the gate's and every earlier round's.** POSIX behaviour can be examined here only by reading and through stand-ins; every claim about POSIX in the report must say which it rests on: by reading, by a stand-in, or by the Linux CI run 51215996248. **Do:** (a) run T70 and T71, and the whole new file, with and without the stand-in plugin `G:\tmp\ci2225\emu_posix_nul.py`, and `tests/test_ad1200_repository_instruction_wire.py` under it (expected: T70 and T71 2 passed and 2 skipped; the file 149 passed and 2 skipped both ways; the AD-1200 file 56 passed), one pytest process at a time; (b) put each premise of the two new tests and of T45 `root` to a removal check, as in rounds 2 to 10: remove its setup and run the test alone (`-n 0`), and the first failure must be at the premise's line (T70 `stand-in` without its `monkeypatch.setattr(os.path, "realpath", posix_like)` on Windows: the `pytest.raises(ValueError)` premise, test line 2638; T71 `stand-in` without its `monkeypatch.setattr(os, "stat", posix_like)` on Windows: the `pytest.raises(NotADirectoryError)` premise, line 2675; T45 `root` without its `scope.setattr` line: the premise `any(expected in ...)`, line 1514); say whether each expectation is exact; (c) check that M128, M129 and M130 are killed by their killers and that M73 to M79 keep theirs (section 7, v10); (d) check every changed claim (the two docstrings and the comment of `turn_diff.py`, the `_LOG_LABELS` comment, T70's and T71's docstrings, sections 2a, 2g, 3, 6, 7, 10 and 12, Q-K1, Q-K2, the commit text of C3 and the PR paragraphs) against the code. Recorded for the wave's follow-up and not in this round (confirm only that the delta does not make them worse): R4-3; the log volume of a failing masker; the masker's substring masking of a registered value inside known public text (AD-1337); the federation ingress, #2238; and section 2g's three recorded POSIX rows (ELOOP and ENAMETOOLONG, the race between the stat and the open, macOS case-folding). For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the v10 amendment included), a size tag, the property it breaks, and the smallest repair; say whether the candidate's answers to CI-1 and CI-2 hold." **After round 11 (for the orchestrator):** a NOT READY needs a new decision (round 11 is the one delta round `s2ci1` allows); a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option. **CI watch (after the new gate and the push):** the next Linux CI run is the evidence for the two `real` cases; check that `tests/test_ad1332_s2_turn_net_diff.py::test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works[real]`, `::test_a_path_under_a_regular_file_is_absent_on_every_platform[real]` and the two AD-1200 `bad\x00path` nodes passed (not skipped) in its shard's log.

(v11: the T71 premise call is test line 2676; R11-3)

**Review brief (GPT Diff Reviewer, round 10, kept for reference only; CI-1 and CI-2 are answered by v10, section 2g; a review of the WHOLE v9 candidate, `G:\tmp\bld-ad1332s2r10`, on `88e5c6dff`; the round-9 candidate, tree `2b764e68fb7b73078c817f22f05a0f26fb0b5f1c`, is the reference for the delta).** "#1535 slice S2, round 10: the per-turn net diff of the native build. Review the whole candidate, not a delta: the repair changes `routers/build.py` and what a federation-wired runtime's consumer receives. Round 9 found R9-1 (with federation wired, `_run_build` could select a peer's native-build result and hand on its `turn_diff`, made under the peer's masker, so an origin-only registered value reached the `build_generated` frame; classified P2 by the brake decision, ordinary reach in a non-default setup, not a regression) and R9-2 (T67 stayed green with its registration removed; P3, a regression of v8's T67). The brake decision `s2brake9` (#1535 comment 7969708721): design holds, continue. **The repair (contract section 2f):** `_with_turn_diff` returns the payload unchanged, with one constant debug line, when `rt.intent_bus.forwards_to_peers is not False` (straight after the key check), so a runtime whose bus forwards to peers gets no `turn_diff` in the event, a local build's included, until #2238 (the federation ingress: a mask on receipt or a provenance mark) lands; property (e) is restated by provenance: the key reaches the event only from this runtime's own `finish`, under its own masker, on a bus that does not forward to peers; T67 asserts its registration before the turn; T68 (a real `IntentBus` whose federation handler hands back a peer's hand-back holding an origin-only value; the local builder fails or succeeds) and T69 (the gate keeps the key only on the answer False) are new; six fake lines of the new test file state the single-node answer (section 2f's table); M126 (the gate deleted) and M127 (a truthiness test) are new. **The shared contracts the repair does not touch (confirm each):** the loop's tool path (both paths of `_execute_tool_uses`), every public signature (`fit_handback`, `_with_turn_diff`, `TurnDiffTracker`, `review`), the wire shape (no new field; an absent key is a state the event already had), the masker seam (`_Masking.__call__` the module's one entry to the masker, census rule 6), and the module: `turn_diff.py` byte-equals the round-9 candidate's (blob `05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215`); `routers/build.py` differs from the round-9 candidate's in exactly the two hunks of section 8's router check; no other C1 source file changed; the test file's lines outside section 2f's table and appended block equal the round-9 candidate's. **What the repair changes:** what a federation-wired runtime's consumer receives (the key is absent; every other field as before S2). **The three lists, unchanged:** A (section 2e's table), K (the 72 texts), outside (the table's row and the empty string wherever it appears); the census (`census turn_diff.py v6`, 91 rows, 92 sites) is unchanged. Do: (a) re-run `G:\tmp\review-ad1332s2-r9\probe_provenance_chain.py` against the candidate, adapted to expect the new state: the local same-masker frame keeps the key and passes as before; both federated frames (the router's fast path through `_run_build`, and the direct `_with_turn_diff` call with the origin runtime) carry no `turn_diff`, and the rest of each event is as before; (b) re-run round 9's other probes in `G:\tmp\review-ad1332s2-r9` that call `_with_turn_diff` or `_run_build` (a runtime without `intent_bus` now raises `AttributeError` at the gate, by design, section 2f: give it `intent_bus=SimpleNamespace(forwards_to_peers=False)` for single-node frames) and put every string leaf of every frame in one of the three lists; (c) check T67's, T68's and T69's premises by removing each setup (section 2f says which line must fail first) and say whether each expectation is exact; check that M126 and M127 are killed and that the router mutants M15, M56 to M59 and M92 keep their killers; (d) **the property no round has examined: the readers of the key beyond the WebSocket stream.** Round 9 enumerated the writers of `turn_diff`; enumerate every subscriber and persister of the `build_generated` event in `src/` and the HXI (`event_persistence.py`'s tables at `:177`, where `BUILD_GENERATED` is grandfathered: which persistence class it has, and whether the payload, the key included, reaches `events.db` on disk; `event_registry/pipelines.py:16`; the HXI store `ui/src/store/useStore.ts`, its `build_generated` reducer near `:3875`; the runtime's event path, `runtime.py`'s `_emit_event`, the durable router, NATS and the local listeners), and check each against property (c) (every non-empty string leaf of the key in class A or K, as each reader keeps or renders it) and property (e) (no reader receives the key from a federation-wired runtime, and none receives a key this runtime's `finish` did not build); a reader that stores the key beyond the frame's lifetime is a finding only if it breaks (c) or (e), and its retention is otherwise recorded; (e) check every changed claim (the router's docstring and comment, section 2f, sections 3, 4, 10 and 12, Q-K1, Q-K2, the commit text and the PR paragraph) against the code: each must say that a federation-wired runtime gets no turn diff in the event and that single-node behaviour is unchanged. Recorded for the wave's follow-up and not in this round (confirm only that the repair does not make them worse): R4-3; the log volume of a failing masker; the masker's substring masking of a registered value inside known public text (AD-1337, `secret_masking.py`); the federation ingress itself, #2238. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the v9 amendment included), a size tag, the property or rule it breaks, and the smallest repair; say whether the candidate's answers to R9-1 and R9-2 hold." **After round 10 (for the orchestrator):** a NOT READY needs a new brake decision; a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option.

**Round 9's brief, kept for reference only (R9-1 and R9-2 answered by v9, section 2f; a delta review of the v8 candidate against the round-8 candidate, tree `a6e136b043b97c56c89a8bdd4136bd01ab477da3`, both on `88e5c6dff`).** "#1535 slice S2, round 9: the per-turn net diff of the native build. Round 8 found three P3 findings, none in executable code: R8-1 (the A/K partition left out the literal empty diff that a bound leaves, `turn_diff.py:536` and `:560`), R8-2 (claims wider than the code: `_Masking`'s docstring, `_judged`'s status, `compared`'s condition for None, contract section 3's last line and the PR paragraph) and R8-3 (two T65 premises proved that the masker was asked, not that its pass did not settle). The brake decision `s2brake8` (#1535 comment 7967728787): design holds, continue. The amendment (contract section 2e, v8): the empty string, wherever it appears, is outside the property (it holds no character, so nothing of a registered value or a file byte can flow through it; that a diff was left out is told by `truncated` and the masked note); K stays the 72 texts; section 2e now lists every place the module builds a string it hands out (the census of construction sites); twenty docstring lines of `turn_diff.py` (33-34, 389-396, 775-781, 801-803) state the property by provenance, name the status as a K word in `_judged`, and narrow `compared`'s None to the case where both sides were read; T65's setup shows before the run that one more real pass changes each of its two setup strings, empties the masker's record, and checks after the run that the module asked for each exactly once; T65's walk skips the empty string; T67 is new (an ordinary turn whose last diff the turn's bound leaves out: complete, the empty diff flagged and noted, every other leaf a K text or settled with no registered form); no mutant is added (masking the literal empty string is equivalent). **The delta:** this contract, the test file (four comment or docstring lines after its line 2,228, T65's setup, two walk lines, T67), the twenty docstring lines and the trackers. **What the delta does not touch:** the `build_generated` event's wire form and its fit, `TurnDiffTracker`'s public surface, the loop's tool path, the masker seam (`_Masking.__call__` stays the module's only call into the masker), and every executable line: confirm that `turn_diff.py` differs from round 8's in exactly the four hunks of section 8's Q-1 check and that the docstring-stripped ASTs are equal, that no other C1 source file changed since round 8, and that the test file's first 2,228 lines equal round 8's. **The three lists:** A, section 2e's table (the masked empty diff at `:796` is A by origin, but as text it is outside the property); K, the 72 texts; outside, the table's row plus the empty string wherever it appears (`:536`, `:560`, `:796`). Confirm that the census of construction sites in section 2e is complete. Do: (a) re-run round 8's probes in `G:\tmp\review-ad1332s2-r8` against the candidate and put every string leaf of every frame in one of the three lists: a leaf in none, or a class A leaf that one more real pass changes or that holds a registered form, is a finding; (b) re-run `probe_test_controls.py` with each registration removed in turn (`composed`, `cover2`, `cover`, `fragment`) and say which line of T65 fails for each: it must be a premise line, not the later expectation; (c) check T67's premises the same way (for example, with the turn's bound raised so that the last diff fits, its premise on the one empty leaf must fail) and say whether its expectations are exact; (d) check every changed claim of the contract, the module's docstrings, the test file's comments, the trackers, the commit text and the PR paragraph against the three lists; (e) **the property no round has examined:** the provenance of what `fit_handback` is given. `routers/build.py:393-397` passes `result_data['turn_diff']` to `_from_dict` (`turn_diff.py:875-883`), which keeps its strings as they are, so property (c) holds for the fitted frame only if every writer of the key `turn_diff` that can reach it is this module's `finish`, run under the same masker (`secret_masker_of(rt)`). List every writer of the key `turn_diff` in `src/`, by search for the literal and for every other way a dict key is set (`**`, `update`, `setdefault`, a decoded or replayed result), from the native adapter through the builder agent's `perceive` and `act` to the router. The architect's reading (a Grep for the literal, not an enumeration of the other ways) found `native_builder.py:226` (the one source, `turn_diff.to_dict()`), `builder.py:2590` and `:2675` (copies of a result) and `routers/build.py:402` (the fitted copy): confirm or extend it, and say for each whether its value can come from anything but `finish` (an external body, a visiting builder, another build path, a replay). Any other writer is a finding. Recorded for the wave's follow-up and not in this delta (confirm only that the delta does not make them worse): R4-3; the log volume of a failing masker; the masker's substring masking of a registered value inside known public text (AD-1337, `secret_masking.py`). For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the v8 amendment included), a size tag, the property or rule it breaks, and the smallest repair; say whether the candidate's answers to R8-1, R8-2 and R8-3 hold." **After round 9 (for the orchestrator):** a NOT READY needs a new brake decision (round 9 is the one delta round `s2brake8` allows); a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option.

**Round 8's brief, kept for reference only (R8-1 to R8-3 answered by v8, section 2e; a delta review of the v7b candidate against the round-7 candidate, tree `a7c0011f19c7ca5ce66539ba6bb4a1aad6846105`, both on `88e5c6dff`).** "#1535 slice S2, round 8: the per-turn net diff of the native build. Round 7 found one finding, R7-1: the module hands out texts of its own (`MASK_FAILED_TEXT`, `MASK_PROBLEM`, `_FAILED_RENDER`, `_FAILED_PATHS`, the status words) unmasked, so a registered value that is part of one appears in the frame, and round 7's property (c) ('every string the module hands out comes back unchanged from one more pass of the real masker and holds no registered value') did not hold. The brake decision `s2brake7` (#1535 comment 7964044744) reclassified it P3 (tests and claims), ordinary reach, no exposure, not a regression: those texts depend on no data and carry nothing of any registered value, and masking one would reveal the value by its place in public text. The amendment (contract section 2e, v7 and v7b) changes only the contract, the test file, five docstring lines of `turn_diff.py` and the trackers. Property (c) is restated by provenance: every string leaf the module hands out is in class A (built from private input: the output of a successful `_Masking.__call__`, settled under one more real pass, holding no registered form, within its bound) or in class K (an exhaustive list of 72 data-independent texts, never masked: `MASK_FAILED_TEXT`, `MASK_PROBLEM`, `_FAILED_RENDER`, each `_FAILED_PATHS[i]`, and `added`, `deleted`, `modified`, `withheld`); the module's other sentences are K by origin and masked anyway, so once masked they must meet the class A check; outside the property: keys, booleans, numbers, nulls, internal tracking keys and log lines. Section 2c's reason for the exemption becomes 'a member of K: it depends on no data, so it carries nothing of any registered value; masking it would reveal the value by its place in public text'. T65 (4 collision profiles) and T66 are appended to the test file with their helpers, and M124 (the status masked) and M125 (`MASK_PROBLEM` masked in `problems()`) are new. The module's executable lines are unchanged: confirm that `turn_diff.py` in the candidate's tree differs from round 7's (`git diff` of the two trees' blobs) in exactly lines 33, 34, 753, 776 and 777, all docstring text, and that each now states the property by provenance (the status words, like the constants of a failed masking, depend on no data and are handed out as they are; `_Comparison` and `compared` mask every string of an entry but its status), that no other C1 source file changed since round 7, and that the test file's first 2,228 lines equal round 7's file. T65's lane loop was taken from a measurement after its first run (section 2e, v7b: the router's own fit of the 79-character fallback text keeps the text and leaves the last file out); check that its expectations are exact and that its premises fail when a lane does not do what it claims. Do: (a) re-run round 7's fixed-point probes in `G:\tmp\review-ad1332s2-r7` (`probe_serialized_fixed_point.py`, with `probe_generated_fit_fixed_point.py` and `probe_failed_ordinal_fixed_point.py`, the 90 frames of round 7) against the candidate, and classify every string leaf of every frame as class A or class K: a K leaf that holds a registered value is not a finding; a class A leaf that one more real pass changes or that holds a registered form, or a leaf in neither class, is; (b) run the property no round has examined: under the collision profiles `could not`, `withheld`, `modified` and `masked; it is` (each registered with a real `SecretRegistry` and `SecretMasker`), every leaf of a frame produced through a forced failed mask, the end of the ordinal search or the fallback render (`_FAILED_RENDER`, from `_rendered`) is in class A or in class K, through `finish`, `fit_handback`, the native adapter and the router's adapter (its fast path and its own fit); (c) check T65's and T66's premises and discrimination: each premise fails when its setup does not hold (remove a registry value, or the read policy's refusal, and say which premise fails), M124 and M125 are killed, and no existing test, helper or constant of the file changed; (d) check that every changed claim of the contract, the tracker entries, the commit text and the PR paragraph states the property by provenance, and that none still says that every handed-out string holds no registered value. Recorded for the wave's follow-up and not in this delta (confirm only that the delta does not make them worse): R4-3; the log volume of a failing masker; the masker's substring masking of a registered value inside known public text (AD-1337, `secret_masking.py`). (v7 recorded a fourth item, the wording of the `_Comparison` and `compared` docstrings; v7b changes those sentences, so they are in this delta and every claim the module's comments make is in scope.) For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the round-7 amendment included), a size tag, the property or rule it breaks, and the smallest repair; say whether the candidate's answer to R7-1 holds." **After round 8 (for the orchestrator):** a NOT READY needs a new brake decision (round 8 is the one delta round `s2brake7` allows); a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option.

**Round 7's brief, kept for reference only (its item (c) is restated by v7 as a property by provenance, section 2e; a delta review of the v6 candidate against the round-6 candidate, tree `318dfb2857296e345c286e968d315d4038060ada`, both on `88e5c6dff`):** "#1535 slice S2, round 7: the per-turn net diff of the native build (`swe_harness/turn_diff.py` and `tests/test_ad1332_s2_turn_net_diff.py` changed; no other C1 file changed since round 6). Round 6 found that v5 checked a mask settled only when a bound was passed, so a successful masking pass could build a registered value inside a hash, and the same line left the diff and the notes unchecked (R6-1); that T44's two seam cases no longer told a flag-dropping adapter apart, because the masker they used failed on every string and the rendered text then failed on its own (R6-2, a regression of R4-1's test repair; the round-6 campaign confirmed it: M91 and M92 survived); and that a test docstring and the contract claimed no real masker maps 65 strings to one (R6-3). The amendment (contract section 2d): rule 1 now reads 'every string handed out is masked last, and every mask is checked settled'; `_Masking.__call__` runs its second pass after every successful first pass, and `bound` adds only the length check; T44 native-seam and router-seam take a real `SecretMasker` subclass that fails on one exact string only and answers it as the real masker answers a failed pass (`MASKING_FAILED_TEXT`), so only the seam's flag decides that field; the router case sizes the frame to the form that empties the last diff, asserts that the left-out note exists, then that it is `MASK_FAILED_TEXT`; the 65-strings claim is removed and the measured fact recorded; T63 (4), T64 and T62 `only-entry` are new; the census header is `census turn_diff.py v6`, its 91 rows are unchanged, and rule 6 states the one entry to the masker. R4-3 and the log volume of a failing masker stay recorded follow-ups: confirm only that the delta does not make them worse. Do: (a) re-run the round-6 probes in `G:\tmp\review-ad1332s2-r6` against the candidate: `probe_hash_mask_boundary.py` (both fields: the hash is now `MASK_FAILED_TEXT`, `complete` false, and its last assertion holds), `probe_seam_test_controls.py` (both seam cases now fail at an assertion under the flag-dropping adapters; note that it loads the round-6 test file by path, so point it at the candidate's) and `probe_masking_cost.py` (record the cost table; the contract's estimate is about 0.3 to 0.35 s for one 10,000-line file and about 650 to 700 calls for 64 ordinary files); (b) check the census (section 2c, v6, rules 1 to 6) against the WHOLE of `turn_diff.py`; (c) run the property no round has examined yet: every string the module hands out comes back unchanged from one more pass of the real masker and holds no registered value. Walk every string leaf of the serialized frame (path, both hashes, diff, notes, problems, the rendered text and the coverage sentence) for `finish`, for `fit_handback`, through the native adapter and through the router adapter, with a real `SecretRegistry` and `SecretMasker` and a value-building registry (round 6's construction: a value inside the field and the value its placeholder then makes with the text after it), putting the built value in each field position in turn, and assert on every leaf that one more pass leaves it unchanged; and probe the one exemption, a diff cut to its head in `_bounded` after its settled mask, under the real masker's pattern rules (its forms: JSON-escaped, URL-quoted, base64 with shifts, `secret_masking.py:124-151`), not only literal values: can a head of a settled masked diff hold a form the whole did not? (d) re-check rules 1 to 3 (section 2a) on the delta, and rules 4 and 5 where it touches them (`_rendered`; the method counts: tracker 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1). No public signature, wire shape, loop path or masker seam changed since round 6; confirm it. The findings this delta answers: R6-1, R6-2, R6-3; say for each whether the candidate's answer holds. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the round-6 amendment included), a size tag, the rule or property it breaks, and the smallest repair. The rules and properties of round 6's brief (kept below for reference) still apply, read with v6's rule 1." **After round 7 (for the orchestrator):** a NOT READY needs a new brake decision (round 7 is the one delta round `s2brake6` allowed); a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option.

**Round 6's brief, kept for reference only (a delta review of the v5 candidate against the round-5 candidate, tree `2535f6a5c6866b05e78178bc5ee694b3d80b7dca`, both on `88e5c6dff`):** "#1535 slice S2, round 6: the per-turn net diff of the native build (`swe_harness/turn_diff.py` and `tests/test_ad1332_s2_turn_net_diff.py` changed; no other C1 file changed since round 5). Round 5 found that the contract's own order, mask then transform, let a shortened or numbered path, a cut text and a composed text build a value the mask had not seen (R5-2, a regression of the round-3 repair R3-4). The amendment restates rule 1 as: build the string first, mask it last, every string handed out ending with a masking step; the one exemption is the head cut of a diff that is already masked (`_bounded`); the constants of a failed masking (`MASK_FAILED_TEXT`, `MASK_PROBLEM`, `_FAILED_RENDER`, `_FAILED_PATHS`) are handed out unmasked. The findings this delta answers: R5-1 (a file whose first read raised was left untracked, so a later call could record a later state as its baseline: now a tombstone entry with an unrecorded baseline, its key still returned, never replaced, withheld with `UNRECORDED_NOTE`, counted toward `MAX_TRACKED_PATHS`; a key that cannot be computed stays a problem only), R5-2 (the display path: mask, shorten, mask again within the bound and settled, else `MASK_FAILED_TEXT` and `MASK_PROBLEM`; `_unique` masks each numbered path and tests it against the masked paths taken, within `MAX_TRACKED_PATHS + 1` attempts, then `_FAILED_PATHS`; the rendered text is masked last in `_rendered`), R5-3 (an entry whose final shown path differs from its relative path for any reason, masking included, is flagged, with `MASKED_PATH_NOTE` when masking changed it) and R5-4 (`finish`'s fallback reports `MASK_PROBLEM` when its own masking failed). R4-3 stays the wave's follow-up, injected only: confirm only that the delta does not make it worse. Do: (a) re-run the round-5 probes in `G:\tmp\review-ad1332s2-r5` (`probe_unrecorded_call_state.py`, `probe_masked_identity.py`, `probe_fallback_mask_state.py`) against the candidate: each should now report the repaired state; (b) check the census (contract section 2c) against the WHOLE of `turn_diff.py`, not the delta: every construction site of a handed-out string has a row and its last operation is the row's; (c) re-check rules 1 to 3 (section 2a) on the delta, and rules 4 and 5 where the delta touches them (`_rendered`, the method counts: tracker 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1). No public signature, wire shape, loop path or masker seam changed since round 5; confirm it. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the round-5 amendment included), a size tag, the rule or property it breaks, and the smallest repair; say for each of R5-1 to R5-4 whether the candidate's answer holds. The properties and rules of round 5's brief (kept below for reference) still apply to the delta, read with v5's rule 1: where they say a string is masked before any cut (S1, R1, property 3), v5 requires that it end with a masking step, masked before a cut as well; and R2's flag covers any change to a shown path, the mask's included." Round 5's brief, kept for reference only: "#1535 slice S2: the per-turn net diff of the native build (`swe_harness/turn_diff.py`; hooks in `agentic_loop.py`, `native_builder.py`, `builder.py`, `code_reviewer.py`, `routers/build.py`; `ApplyPatchTool.effect_targets`), after round 1's 11 findings, round 2's 7, round 3's 7 and round 4's 3. Round 4 ended in a redesign of the masking seam (contract section 2b): the str-to-str mask callable is replaced by the masker's own protocol (`_TextMasker`: `mask_text` returning `MaskOutcome`), taken as `masker=` by `TurnDiffTracker.__init__` and `fit_handback`, and both adapters (`native_builder.py`, `routers/build.py`) pass the masker as it is. The findings this candidate answers: R4-1 (a real failed masking pass was reported as a complete diff: the adapters dropped `MaskOutcome.failed`) and R4-2 (a file that grew after its stat bypassed the 1 MiB text-input limit through an unbounded read). R4-3 (the frame measure assumes a stream-sequence ceiling `_finalize_frame` does not enforce; injected only) is recorded as the wave's follow-up and not repaired here: confirm only that the candidate does not make it worse. The public signatures of `TurnDiffTracker.__init__` and `fit_handback` changed and both are used outside the module, so review the whole candidate. Confirm: no str-to-str mask adapter, and no callable passed as a mask to the turn diff, remains anywhere in `src/` or `tests/`; the `build_generated` event's wire form, the loop's tool path (both paths of `_execute_tool_uses`) and every tracker method other than its constructor are unchanged from round 4's candidate (tree `fdda40277b4b`), save `finish` reading the renamed attribute (`_Masking(self._masker)`). Properties to verify, round 4's first: (S1) every string `turn_diff.py` hands out passes the masker's `mask_text`, and a pass the masker reports failed, or a masker that raises, yields `MASK_FAILED_TEXT` for that string and makes the result of `finish` and of `fit_handback` incomplete (`MASK_PROBLEM`), through the native build's construction of its tracker and through the event's fit alike; (S2) no read of a tracked file is unbounded, and text is kept only for a file of at most `MAX_TEXT_BYTES` bytes as actually read, whatever size `os.stat` reported; a larger file's hash covers every byte it read. Rule properties (contract section 2a, unchanged): (R1) nothing from a path, file content or an exception's message leaves `turn_diff.py` unmasked, logs included: every log line in the module goes through `_logged` (a constant label and the exception's type name, no `exc_info`, no exception text), no other added log line in the six other source files carries an exception, a path or content; (R2) no two entries of one turn share a shown path, whatever literal, shortened, masked or failed-mask paths the turn holds, and any entry whose shown path differs from its relative path, shortened or given an ordinal, is `truncated` after every bound and fit; (R3) a target of a call that cannot be recorded never costs another target of that call its key, so a failed call still withholds text for every file it named that was recorded; (R4) every rendering, the whole, the cut, the byte bound's left-out forms, `finish`'s fallback and `fit_handback`'s forms, ends with the masked coverage sentence, and every bound (`MAX_RENDER_CHARS`, `MAX_HANDBACK_BYTES`, the event's frame) holds with it; (R5) `TurnDiffTracker` and every other class keep at most 15 direct methods (F2 clean) and the public surface is unchanged. The twelve properties: Data exposure: (1) no byte of a file is read unless `read_file`'s policy (`ReadFloor(runtime).permits`), composed for that phase (each recording call, and the end), admitted that path just before; a refusal yields a withheld entry with no hash and no text and no problem; a policy that cannot be composed or asked yields the same entry and a problem; (2) text is shown only for a file at least one call returned without an error for and no call naming it returned an error for, and no new code calls the three write rules; (3) every string `to_dict()` and `render()` hand out (paths, diffs, notes, problems, the coverage sentence, the text, and every note, problem and marker a bound or a fit adds, early returns included) is masked with the loop's `SecretMasker` before any cut, a masker that raises or reports a failed pass gives `MASK_FAILED_TEXT`, the event's fit masks what it adds with the runtime's masker, and no absolute path leaves the tracker except as the shown path of a file outside the work directory; (4) the hand-back fits the HXI event stream: every string within `ws_event_stream.MAX_STRING_CHARS` and `MAX_STRING_BYTES`, the harness's dict within 98,304 bytes of UTF-8 JSON, and the `build_generated` event with the key passes the real ingress (`_prepare_ingress`) and final frame (`_finalize_frame`) whatever its own fields hold: the turn diff is fitted to the room the actual event leaves (text first, then diffs from the last file, then files, each cut noted and flagged), the event carries no key when it does not fit without one, and the added key never turns a deliverable event into a dropped one; a review call without the new keyword sends the byte-identical prompt. Data integrity: (5) for every file a tracked call named, the entry's hashes equal SHA-256 of its bytes at the first touch and at the end, an unchanged file has no entry, a CRLF file shows only its changed lines, and endings, BOM and last line break are notes on both two-sided and one-sided entries; (6) a file a failed call named shows its hashes, never text, whatever succeeded: a returned error, a result that cannot be read and an invocation that raises all count as failed, the baseline stays the first touch, and cancellation still propagates; two distinct files never share a shown path, a shortened one included; (7) the tracker never raises into the loop, every failure that is not a refusal is a problem with `complete` false, it never changes a file (no write call in `turn_diff.py`), and `finish` holds no read byte after it returns; (8) `note_call` and `finish` run in a worker thread, one at a time, only a call of a tracked tool is handed to the worker (no job and no pool dependence for any other call), and each file's comparison is bounded by `MAX_DIFF_LINES` and the turn's by `MAX_TURN_DIFF_LINES`; (9) the targets of `write_file` and `edit_file` are `str(path)` as the tools take them; (10) `run_build` adds `turn_diff` only when the turn called one of the three tools, so other results keep their four keys; `AgenticLoop` gains no method and no constructor keyword, `AgenticResult` is unchanged, and the loop calls the tracker only after the offer check and the AD-1240 refusal; (11) every rendering states that only files changed by untracked writers and named by no tracked call are not covered; (12) nothing in the contract, trackers or commit text says acceptance line 5 of #1535 is met: S2 meets its hand-back half and gives the review half an API, and no production call passes `turn_diff_text`; tracker and commit text hold none of gen_ad_ledger.py's status words. R1-10 (the review-brief half of acceptance line 5) is the accepted slice limit, decision (b): check only that it is stated consistently. For each finding give its severity (P1 to P3), its reach (ordinary or injected-only), whether it is a regression (and of which round's repair, the round-4 redesign included), and a size tag (the repair's size, or `size` for an srp finding); say which property it breaks (S1, S2, R1 to R5, 1 to 12), and give the smallest repair. Also say, for each rule, whether its census is complete and whether its test would fail on the next site of the same kind, and for R4-1 and R4-2 whether the candidate's answer holds."

**After round 6 (kept for reference; round 9's line ends round 9's brief above, round 8's ends round 8's, round 7's ends round 7's):** a NOT READY needs a new brake decision (section 2c: round 6 is the one delta round `s2brake5` allowed); a redesign is no longer an option for this contract (section 2b), and a missing or wrong census row, found by the script or the reviewer, makes split the first option.

**Consumers that must accept it:** the native build loop (both tool paths; the new `await` runs only when a tracker is armed and the tool is tracked; the `except` branch's mark runs only for a tracked call); `BuilderAgent.perceive`, `decide`, `act`; `_run_build` (v9: and the runtime's `IntentBus.forwards_to_peers`, read at the gate, section 2f), the event stream's wire bounds (`ws_event_stream.py`) and the HXI's `build_generated` reducer (ignores an extra key); `CodeReviewAgent.review` and its one caller; the goldens and key pins of section 5 item 1; the method and surface pins of item 5.

## 9. Implementation

### Q-1: `src/probos/cognitive/swe_harness/turn_diff.py` (new file; commit C1)

```python
"""AD-1332 S2 (#1535): the per-turn net diff of the native build.

A turn is one ``AgenticLoop.run``. ``NativeBuilderHarness.run_build`` arms a :class:`TurnDiffTracker` on its loop
through ``AgenticLoop.turn_diff`` (a data descriptor, so the loop gains no method and no constructor keyword). Before
each ``write_file``, ``edit_file`` or ``apply_patch`` call runs, the loop asks ``tracks`` (a set test, on the event
loop) and hands only such a call to the tracker in a worker thread; the tracker asks the registered tool for the files
the call names and records each file it has not seen this turn as that file's baseline. After the call the loop hands
it the result: a result without an error marks the call's files succeeded; one with an error, one that cannot be read,
or a call whose invocation raised (``note_raised``) marks them failed. When the run ends, the harness runs ``finish`` in
a worker thread: it
reads each file again and compares it with its baseline. The disk is read again, not taken from the tools, because
``write_file`` and ``edit_file`` report no change of their own.

What enters the diff:
- A file is read only when ``read_file``'s read policy (``file_access.ReadFloor``) admits it, asked before the first
  read and again before the last. The policy is composed again for each call's first reads and again at the end, so a
  change of its roots during the turn applies. A path the policy refuses is listed as withheld: none of its content
  and no hash is read or recorded, whichever tool wrote it (``write_file`` and ``edit_file`` apply no read policy of
  their own). A policy that cannot be composed or asked withholds the path and makes the diff incomplete.
- Text is shown only for a file that a call returned without an error for and that no call naming it returned an
  error for. Each of the three tools succeeds only after its write rules let the path through, so a path those rules
  refuse never shows text. Any other change (a failed call that left bytes behind, whatever succeeded around it, or
  another writer) shows its two hashes only.
- Every string handed out (each path, hash, diff and note, the problems, the coverage sentence, the rendered text,
  and every note, problem and marker a bound adds) ends with a masking step, with the run's ``SecretMasker`` when it
  has one (rule 1: build the string first, mask it last, and check every mask). Every mask is checked settled (v6,
  R6-1): one more pass leaves its result unchanged, since a successful pass can build a value of its own next to the
  placeholder that replaced another. A string that is cut is masked before the cut too, so a cut never splits a value;
  a string built from masked parts (a shortened or numbered path, the rendered text) is masked again as its last step
  and must then be within its bound. The one exemption is a diff cut to its head in ``_bounded``, a head of masked
  text, which no join follows. A pass the masker reports failed
  (``MaskOutcome.failed``), a masker that raises, or a check that fails gives ``MASK_FAILED_TEXT`` in place of the
  string and makes the diff incomplete (``MASK_PROBLEM``); the constants of a failed masking, the status words and
  any empty diff hold no data, handed out as is. The masker is taken with its own protocol (``_TextMasker``), so no
  caller turns its answer into a plain string (round 4, R4-1). The absolute paths stay inside the tracker, and no log
  line carries a path, content or an exception's text: a failure is logged with a constant step label and the
  exception's type name (``_logged``).
- A file whose first read raised, its key computed, stays tracked with an unrecorded baseline: it is shown withheld,
  with no hash and no text, and a later call does not replace that baseline (rule 3, R5-1). A target whose key cannot
  be computed is a problem only.
- The diff is the disk's: a change another writer makes to a tracked file during the turn is part of it.
- ``finish`` drops every byte it read before it returns.

Form. One entry per changed file, sorted by its shown path, relative to the work directory (a path outside it is shown
whole): its status (added, deleted, modified, withheld), the SHA-256 of its bytes before and after, a unified diff of
its lines and notes. Lines are compared without their endings, so a CRLF file shows only the lines that changed; a
change of line endings, of a BOM or of the last line break is a note, and an added or deleted file notes a BOM, CRLF
or mixed endings and a missing last line break; the hashes show the bytes. A file that is not UTF-8 text, larger than
``MAX_TEXT_BYTES`` or longer than ``MAX_DIFF_LINES`` on either side, or past ``MAX_TURN_DIFF_LINES`` for the turn,
shows its hashes only. A file whose bytes are the same at the end as at its first touch has no entry, so a file changed
and changed back has none. A move is a deletion and an addition.

Bounds, so the hand-back fits the HXI's event stream (``ws_event_stream.py``): ``MAX_TRACKED_PATHS``,
``MAX_FILE_DIFF_CHARS``, ``MAX_TOTAL_DIFF_CHARS``, ``MAX_SHOWN_PATH_CHARS``, ``MAX_RENDER_CHARS`` and
``MAX_HANDBACK_BYTES``; every cut is flagged. A shortened path keeps the start of its whole path's SHA-256, every
shown path of a turn is unique (a later duplicate gets an ordinal, the numbered path masked again), and an entry whose
shown path differs from its relative path for any cause (shortened, numbered or changed by the mask) is flagged too.
``fit_handback`` fits a hand-back again into the bytes its carrier leaves (the build_generated event,
``routers/build.py``), in ``_fit``'s order: the text, then diffs from the last file, then files.

Not covered, and said as the last line of every rendering (``NOT_COVERED``), its room kept within every bound: a file
changed only by ``run_command`` or another writer, which no tracked call named.
No method of the tracker raises: a failure is logged, recorded as a problem and makes the diff incomplete. Each
``finish`` compares through its own ``_Comparison``; the tracker keeps the first touches, the outcomes and the
baselines' lifetime.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import os
import stat
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from probos.security.secret_masking import MaskOutcome

logger = logging.getLogger(__name__)

#: The tools whose calls are recorded; each id is also the name the model calls it by (``llm_function_name``).
TRACKED_TOOL_IDS = frozenset({"write_file", "edit_file", "apply_patch"})
#: The most files one turn tracks; a later file is not tracked and the diff says so.
MAX_TRACKED_PATHS = 64
#: A file larger than this on either side shows its hashes only; its bytes are hashed, not kept.
MAX_TEXT_BYTES = 1_048_576
#: The most lines on either side of one file that are compared; a longer file shows its hashes only. difflib's cost
#: grows with the product of the two sides (review round 1: 6.28 s for one file of 60,000 lines).
MAX_DIFF_LINES = 10_000
#: The most lines compared in one turn, both sides counted; a file past it shows its hashes only.
MAX_TURN_DIFF_LINES = 40_000
#: The most characters of one file's diff; a longer diff is cut at a line boundary.
MAX_FILE_DIFF_CHARS = 8_000
#: The most characters of diff text in one turn; a file past it shows its hashes only.
MAX_TOTAL_DIFF_CHARS = 24_000
#: The most characters of a shown path; a longer one keeps its start and its end around "...".
MAX_SHOWN_PATH_CHARS = 256
#: The most characters of the rendered text; a longer one is cut at a line break and says so.
MAX_RENDER_CHARS = 30_000
#: The most bytes of ``TurnDiff.to_dict()`` as UTF-8 JSON, measured as ``ws_event_stream._json_text`` measures a frame:
#: the bound of the harness's and the agent's result. The build_generated event fits it again into what that event's
#: own fields leave of the frame (``fit_handback``, called by ``routers/build.py``).
MAX_HANDBACK_BYTES = 98_304
NOT_COVERED = (
    "Files changed only by run_command or by another writer, and named by no write_file, edit_file or apply_patch "
    "call this turn, are not in this diff."
)
WITHHELD_NOTE = "read_file's read policy refuses this path, so none of its content and no hash is shown"
NOT_REGULAR_NOTE = "not a regular file, so it is not read"
UNCOMMITTED_NOTE = (
    "a write_file, edit_file or apply_patch call naming this file failed this turn, or none naming it succeeded, so "
    "only its hashes are shown"
)
POLICY_PROBLEM = "read_file's read policy could not be composed or asked; the files it was to judge are withheld"
OUTCOME_PROBLEM = "the result of one write call could not be read; its files show hashes only"
BUILD_PROBLEM = "the turn diff could not be built; its changes may be missing"
MASK_FAILED_TEXT = "withheld: this text could not be masked"
#: Round 3 (R3-7) and round 4 (R4-1): added once a masking pass failed or the masker raised. Not masked, as the
#: other constants of a failed masking are not (``MASK_FAILED_TEXT``, ``_FAILED_RENDER``, ``_FAILED_PATHS``): it
#: reports the mask's own failure and holds no path, content or exception text.
MASK_PROBLEM = "a string of the turn diff could not be masked; it is withheld"
#: Round 3 (R3-3): one target of a call could not be recorded; the call's other targets keep their keys.
RECORD_PROBLEM = "a file one write call names could not be recorded; its changes may be missing"
#: Round 3 (R3-4): an entry whose shown path an earlier entry already shows carries an ordinal.
RENAMED_NOTE = "another entry shows the same path, so this one carries an ordinal"
#: Rule 2 (v5, R5-3): the run's masking changed an entry's shown path, so the entry is flagged.
MASKED_PATH_NOTE = "the run's secret masking changed this path, so it is not shown as it is on disk"
#: Rule 3 (v5, R5-1): a file whose first read raised stays tracked, and nothing of it is shown.
UNRECORDED_NOTE = (
    "its bytes could not be read when a write call first named it, so none of its content and no hash is shown"
)
#: Rule 1 (v5): what a failed masking leaves, as constants that hold no path, content or exception text: the text
#: and its coverage line (``_rendered``), and a shown path when no masked ordinal is free (``_unique``).
_FAILED_RENDER = f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}"
_FAILED_PATHS = tuple(f"{MASK_FAILED_TEXT} [#{n}]" for n in range(1, MAX_TRACKED_PATHS + 2))
#: The most characters an ordinal adds to a shown path: ``_unique`` makes at most MAX_TRACKED_PATHS + 1 attempts.
_ORDINAL_CHARS = len(f" [#{MAX_TRACKED_PATHS + 2}]")
_BOM = b"\xef\xbb\xbf"
_CHUNK = 1_048_576


@dataclass(frozen=True)
class FileDiff:
    """One file of a turn's net change."""

    path: str
    status: str  # added | deleted | modified | withheld
    before_sha256: str | None
    after_sha256: str | None
    diff: str = ""
    notes: tuple[str, ...] = ()
    truncated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "status": self.status,
            "before_sha256": self.before_sha256,
            "after_sha256": self.after_sha256,
            "diff": self.diff,
            "notes": list(self.notes),
            "truncated": self.truncated,
        }


@dataclass(frozen=True)
class TurnDiff:
    """A turn's net change on disk from its write_file, edit_file and apply_patch calls."""

    files: tuple[FileDiff, ...] = ()
    problems: tuple[str, ...] = ()
    text: str = ""  # the rendered text (``_assembled``), masked and bounded when it was made
    text_cut: bool = False  # whether that text was cut or left out
    not_covered: str = NOT_COVERED  # the coverage sentence, masked

    @property
    def complete(self) -> bool:
        return not self.problems

    @property
    def truncated(self) -> bool:
        """Whether an entry was cut; the text's own cut shows in ``to_dict()["truncated"]``."""
        return any(entry.truncated for entry in self.files)

    def render(self) -> str:
        """The text the review prompt and the hand-back carry."""
        return self.text

    def to_dict(self) -> dict[str, Any]:
        return {
            "files": [entry.to_dict() for entry in self.files],
            "complete": self.complete,
            "problems": list(self.problems),
            "truncated": self.truncated or self.text_cut,
            "not_covered": self.not_covered,
            "text": self.text,
        }


@dataclass(frozen=True)
class _Side:
    """A file as read at one moment: ``kind`` is present, absent, withheld, other (not a regular file) or unrecorded
    (its first read raised; rule 3, R5-1)."""

    kind: str
    sha256: str | None = None
    data: bytes | None = None


_ABSENT = _Side("absent")
_WITHHELD = _Side("withheld")
_OTHER = _Side("other")
_UNRECORDED = _Side("unrecorded")


@dataclass
class _Entry:
    """A tracked file: its absolute path (never handed out), its first-touch baseline, and whether a call naming it
    returned without an error (``succeeded``) or with one (``failed``)."""

    path: str
    baseline: _Side
    succeeded: bool = False
    failed: bool = False


def _read_side(path: str) -> _Side:
    """The file at the absolute ``path`` (a link is followed): its SHA-256, and its bytes up to ``MAX_TEXT_BYTES``.
    Round 4 (R4-2): the size ``os.stat`` reports only chooses a fast path; the bytes actually read decide. A file the
    stat reports small is read at most ``MAX_TEXT_BYTES + 1`` bytes at once; when more than ``MAX_TEXT_BYTES`` came
    back (another writer grew it after the stat), those bytes are not kept and the rest is hashed in ``_CHUNK`` pieces.
    No read here is unbounded. A path under a regular file is absent too (POSIX raises ``NotADirectoryError`` for it,
    Windows ``FileNotFoundError``), so the same turn gives the same hand-back on both."""
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return _ABSENT
    if not stat.S_ISREG(info.st_mode):
        return _OTHER
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        if info.st_size <= MAX_TEXT_BYTES:  # a fast path only: the bytes actually read decide (round 4, R4-2)
            data = handle.read(MAX_TEXT_BYTES + 1)
            if len(data) <= MAX_TEXT_BYTES:
                return _Side("present", hashlib.sha256(data).hexdigest(), data)
            digest.update(data)  # the file grew past the limit after the stat: its bytes are not kept
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return _Side("present", digest.hexdigest(), None)


def _decoded(data: bytes) -> tuple[bool, str] | None:
    """Whether ``data`` starts with a UTF-8 BOM, and its text after the BOM; None when it is not UTF-8 text."""
    bom = data.startswith(_BOM)
    try:
        text = (data[len(_BOM):] if bom else data).decode("utf-8")
    except UnicodeDecodeError:
        return None
    return bom, text


def _split(text: str) -> tuple[list[str], list[str]]:
    """The lines of ``text`` without their endings, and each line's ending: CRLF, LF or "" for an unbroken last line."""
    if not text:
        return [], []
    parts = text.split("\n")
    unbroken = parts.pop()  # the text after the last LF; "" when the text ends with one
    lines: list[str] = []
    endings: list[str] = []
    for part in parts:
        if part.endswith("\r"):
            lines.append(part[:-1])
            endings.append("\r\n")
        else:
            lines.append(part)
            endings.append("\n")
    if unbroken:
        lines.append(unbroken)
        endings.append("")
    return lines, endings


def _style(endings: list[str]) -> str:
    crlf = endings.count("\r\n")
    lf = endings.count("\n")
    if crlf and lf:
        return "mixed"
    return "crlf" if crlf else "lf" if lf else "none"


def _text_diff(path: str, before: tuple[bool, str] | None, after: tuple[bool, str] | None) -> tuple[str, list[str]]:
    """The unified diff of two sides (None for an absent one), lines compared without their endings, and the notes
    for what that leaves out: the BOM, the line-ending style and the last line break."""
    old_lines, old_endings = _split(before[1]) if before is not None else ([], [])
    new_lines, new_endings = _split(after[1]) if after is not None else ([], [])
    diff = "\n".join(difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f"a/{path}" if before is not None else "/dev/null",
        tofile=f"b/{path}" if after is not None else "/dev/null",
        lineterm="",
    ))
    notes: list[str] = []
    if before is not None and after is not None:
        if before[0] != after[0]:
            notes.append("a BOM was added" if after[0] else "the BOM was removed")
        old_style, new_style = _style(old_endings), _style(new_endings)
        if "none" not in (old_style, new_style) and old_style != new_style:
            notes.append(f"line endings: {old_style} -> {new_style}")
        old_broken = bool(old_endings) and old_endings[-1] != ""
        new_broken = bool(new_endings) and new_endings[-1] != ""
        if old_lines and new_lines and old_broken != new_broken:
            notes.append("a last line break was added" if new_broken else "the last line break was removed")
        if not diff and not notes:
            notes.append("the bytes differ only in line endings")
    elif after is not None:
        notes.extend(_one_side_notes("the added file", after, new_endings))
    elif before is not None:
        notes.extend(_one_side_notes("the deleted file", before, old_endings))
    return diff, notes


def _one_side_notes(label: str, side: tuple[bool, str], endings: list[str]) -> list[str]:
    """The notes for an added or deleted file (``label`` says which): what its lines without endings leave out."""
    notes: list[str] = []
    if side[0]:
        notes.append(f"{label} starts with a BOM")
    style = _style(endings)
    if style in ("crlf", "mixed"):
        notes.append(f"{label} has {style} line endings")
    if endings and endings[-1] == "":
        notes.append(f"{label} has no last line break")
    return notes


def _line_count(text: str) -> int:
    """The lines of ``text``, a last line without a break counted."""
    return text.count("\n") + (1 if text and not text.endswith("\n") else 0)


def _shortened(path: str) -> tuple[str, str | None]:
    """``path`` cut to ``MAX_SHOWN_PATH_CHARS``, and the note that says so: its start and its end (the file name) kept
    around ``...[ID]...``, where ID is the first 16 hex digits of the SHA-256 of the whole ``path``, so two files whose
    shortened paths would otherwise be the same stay apart (round 2, R2-2). The path is masked before this, so a cut
    never splits a secret the mask would catch, and ID is a hash of the masked path, not of any secret. The shortened
    path is masked again after it (``_Comparison.compared``, rule 1, v5), because the cut and the mark can make a value
    the whole path did not hold."""
    if len(path) <= MAX_SHOWN_PATH_CHARS:
        return path, None
    mark = f"...[{hashlib.sha256(path.encode('utf-8', 'surrogatepass')).hexdigest()[:16]}]..."
    head = (MAX_SHOWN_PATH_CHARS - len(mark)) // 2
    tail = MAX_SHOWN_PATH_CHARS - len(mark) - head
    return f"{path[:head]}{mark}{path[-tail:]}", f"path shortened from {len(path):,} characters"


def _wire_bytes(value: object) -> int:
    """The UTF-8 size of ``value`` as JSON, written as ``ws_event_stream._json_text`` writes a frame."""
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _logged(operation: str, exc: BaseException) -> None:
    """Rule 1, the masking boundary (round 3, R3-1): a failure is logged with a constant step label (``operation``, a
    literal at every call) and the exception's type name, never its text or its traceback (no exception info): an
    exception's message can hold a path or file content (an ``OSError`` names its file), and those leave this module
    only through the run's mask. The one logger call of this module (T46 holds it so)."""
    logger.warning("AD-1332 S2: the turn diff's %s step failed (%s)", operation, type(exc).__name__)


class _TextMasker(Protocol):
    """Round 4 (R4-1; rule 1, the seam's type): the masker's own protocol, ``SecretMasker.mask_text``
    (``secret_masking.py``), whose answer says whether its pass failed. The tracker and ``fit_handback`` take it as it
    is; no adapter turns the answer into a plain string, so a failed pass cannot reach this module as a success."""

    def mask_text(self, text: str) -> MaskOutcome: ...


class _FailedMaskPass(Exception):
    """Round 4 (R4-1): the masker reported a failed pass (``MaskOutcome.failed``). Raised and caught inside
    ``_Masking.__call__`` only, so a failed pass and a masker that raises take one branch: one flag, one log line
    (``_logged``, which names this type), one withheld text. Also raised when a mask is not settled (v6, R6-1: on
    every mask) or a built string is past its bound (v5)."""


class _Masking:
    """Rule 1, the masking boundary (round 3, R3-7; round 4, R4-1): the run's masker, applied to every string built
    from private input that is handed out (class A of contract section 2e; its class K texts are not masked), and
    whether it failed. A pass the masker reports failed and a masker that raises each give ``MASK_FAILED_TEXT`` in
    place of the string (round 2's withheld text), are logged (``_logged``) and set ``failed``, so :meth:`problems`
    adds ``MASK_PROBLEM`` and the result is incomplete. One instance per ``finish`` and per ``fit_handback``, carried
    through ``_bounded``, ``_unique``, ``_rendered``, ``_assembled`` and ``_fit``. v5: the last step of every such
    string (section 2c of the contract: build the string first, mask it last). v6 (R6-1): every mask is checked
    settled here, so the module's one entry to the masker checks each such string."""

    def __init__(self, masker: _TextMasker | None) -> None:
        self._masker = masker
        self.failed = False

    def __call__(self, text: str, bound: int | None = None) -> str:
        """``text`` masked and checked settled: one more pass of the masker leaves the result unchanged and does not
        fail (v6, R6-1: every mask, since a successful pass can build a value of its own). With ``bound`` (v5, R5-2:
        the last mask of a string built after masking, a shortened or numbered path or a rendered text), the masked
        string must also be at most ``bound`` characters; ``bound`` adds that length check only."""
        if self._masker is None or not text:
            return text
        try:
            outcome = self._masker.mask_text(text)
            if outcome.failed:  # round 4 (R4-1): the masker's own report of a failed pass
                raise _FailedMaskPass()
            again = self._masker.mask_text(outcome.text)  # v6 (R6-1): every mask is checked settled
            if again.failed or again.text != outcome.text:
                raise _FailedMaskPass()
            if bound is not None and len(outcome.text) > bound:  # v5 (R5-2): a built string's bound
                raise _FailedMaskPass()
            return outcome.text
        except Exception as exc:
            self.failed = True
            _logged("mask", exc)
            return MASK_FAILED_TEXT

    def problems(self, problems: tuple[str, ...]) -> tuple[str, ...]:
        """``problems`` with ``MASK_PROBLEM`` once a mask failed. ``MASK_PROBLEM`` is not masked, like the other
        constants of a failed masking: it reports the mask's own failure, and it is a constant of this module holding
        no path, content or exception text."""
        if not self.failed or MASK_PROBLEM in problems:
            return problems
        return problems + (MASK_PROBLEM,)


def _unique(files: tuple[FileDiff, ...], masking: _Masking) -> tuple[FileDiff, ...]:
    """Rule 2, path identity (round 3, R3-4; v5, R5-2): every shown path of a turn is unique by construction. The
    whole set is checked, literal and shortened paths alike; each later entry whose path an earlier one already shows
    gets the first ordinal `` [#n]`` (n from 2) whose numbered path, masked as its last step and checked (within the
    path bound plus ``_ORDINAL_CHARS``, and settled), no entry shows; with it ``RENAMED_NOTE`` and its ``truncated``
    flag. The search is bounded: at most ``MAX_TRACKED_PATHS + 1`` attempts, since at most ``MAX_TRACKED_PATHS``
    paths are taken; past them the entry shows the first free constant of ``_FAILED_PATHS`` and the masking is marked
    failed (``MASK_PROBLEM``). Uniqueness is tested on the masked paths, the ones handed out. The order is kept
    (``_finished`` sorted the entries)."""
    taken = {entry.path for entry in files}
    seen: set[str] = set()
    kept: list[FileDiff] = []
    for entry in files:
        if entry.path in seen:
            path: str | None = None
            for ordinal in range(2, MAX_TRACKED_PATHS + 3):  # a bounded search: MAX_TRACKED_PATHS + 1 attempts
                candidate = masking(f"{entry.path} [#{ordinal}]", MAX_SHOWN_PATH_CHARS + _ORDINAL_CHARS)
                if candidate != MASK_FAILED_TEXT and candidate not in taken:
                    path = candidate
                    break
            if path is None:  # no masked ordinal is free: a constant of a failed masking
                masking.failed = True
                path = next(item for item in _FAILED_PATHS if item not in taken)
            taken.add(path)
            notes = entry.notes + (masking(RENAMED_NOTE),)
            entry = FileDiff(path, entry.status, entry.before_sha256, entry.after_sha256, entry.diff, notes, True)
        seen.add(entry.path)
        kept.append(entry)
    return tuple(kept)


def _rendered(head: str, not_covered: str, masking: _Masking) -> tuple[str, str]:
    """Rule 1 and rule 4 (v5, R5-2): the rendered text, ``head`` and then the coverage sentence ``not_covered`` (both
    masked already), joined first and masked last, checked (within ``MAX_RENDER_CHARS``, or the joined length when a
    caller's head is longer, and settled); and the coverage sentence the result carries. The text is kept only when it
    still ends with that sentence. Else the masking is marked failed and the constants of a failed masking come back:
    ``_FAILED_RENDER`` and ``MASK_FAILED_TEXT`` as the sentence, so the text still ends with its coverage line. One
    place for ``_assembled``, ``_fit`` and ``finish``'s fallback."""
    joined = f"{head}\n{not_covered}"
    text = masking(joined, max(MAX_RENDER_CHARS, len(joined)))
    if text.endswith(f"\n{not_covered}"):
        return text, not_covered
    masking.failed = True
    return _FAILED_RENDER, MASK_FAILED_TEXT


def _assembled(files: tuple[FileDiff, ...], problems: tuple[str, ...], masking: _Masking) -> TurnDiff:
    """The turn diff of ``files`` and ``problems`` (both masked already) with its rendered text: a header, each
    problem, each entry's header, notes and diff, and last the coverage sentence. The shown paths are made unique
    first (``_unique``, rule 2). The body is masked as one string (its frame words included) before it is cut at a
    line break, so that the whole text, the cut marker and the coverage sentence included, is at most
    ``MAX_RENDER_CHARS`` (rule 4: every rendering ends with the masked coverage sentence, its room reserved before the
    cut). v5 (rule 1, R5-2): the cut body, its marker and the sentence are then joined and masked once more as the
    last step, and checked (``_rendered``). A mask that failed so far adds ``MASK_PROBLEM`` (rule 1)."""
    files = _unique(files, masking)
    not_covered = masking(NOT_COVERED)  # the coverage sentence, a field of its own
    closing = f"\n{not_covered}"  # rule 4: every rendering ends with the coverage sentence
    lines = [f"Net change on disk this turn: {len(files)} file(s)."]
    lines.extend(f"Incomplete: {problem}" for problem in problems)
    for entry in files:
        lines.append(
            f"== {entry.path} ({entry.status}) before {entry.before_sha256 or '-'} "
            f"after {entry.after_sha256 or '-'}"
        )
        lines.extend(f"note: {note}" for note in entry.notes)
        if entry.diff:
            lines.append(entry.diff)
    # Masked before the cut, so the cut never splits a value the mask would catch; masked again in _rendered.
    body = masking("\n".join(lines))
    cut = len(body) + len(closing) > MAX_RENDER_CHARS
    if cut:
        marker = f"[text cut at {MAX_RENDER_CHARS:,} characters]"
        room = max(0, MAX_RENDER_CHARS - len(marker) - 1 - len(closing))
        at = body.rfind("\n", 0, room + 1)
        body = f"{body[:at] if at > 0 else body[:room]}\n{marker}"
    text, not_covered = _rendered(body, not_covered, masking)
    return TurnDiff(files, masking.problems(problems), text, cut, not_covered)


def _fit(diff: TurnDiff, max_bytes: int, reason: str, masking: _Masking) -> tuple[TurnDiff, bool]:
    """The first form of ``diff`` whose ``to_dict()`` is at most ``max_bytes`` of JSON (``_wire_bytes``), and whether
    one fits. The order (round 2, R2-1): ``diff`` as it is; then its text left out; then the last file that still has a
    diff loses it, one file at a time; then the last file is left out, one at a time, with a problem that counts them,
    down to no file (returned with False when even that does not fit). ``reason`` ends every added note, problem and
    text, and each is masked with ``masking``; every form after the first is flagged ``truncated``. Round 3: the
    left-out text ends with the diff's masked coverage sentence (rule 4), so its bytes are inside every measure, and
    each form carries ``MASK_PROBLEM`` before it is measured once a mask failed (rule 1). v5: the left-out text is
    built first and masked last (``_rendered``)."""
    if _wire_bytes(diff.to_dict()) <= max_bytes:
        return diff, True
    files = list(diff.files)
    left_out = 0
    note = masking(f"diff left out: {reason}")
    text, not_covered = _rendered(f"[text left out: {reason}]", diff.not_covered, masking)
    while True:
        extra = (masking(f"{left_out} changed file(s) left out: {reason}"),) if left_out else ()
        found = TurnDiff(tuple(files), masking.problems(diff.problems + extra), text, True, not_covered)
        if _wire_bytes(found.to_dict()) <= max_bytes:
            return found, True
        index = next((i for i in range(len(files) - 1, -1, -1) if files[i].diff), None)
        if index is not None:
            entry = files[index]
            notes = entry.notes + (note,)
            files[index] = FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, "", notes, True)
        elif files:
            files.pop()
            left_out += 1
        else:
            return found, False


def _bounded(entries: list[FileDiff], masking: _Masking) -> tuple[FileDiff, ...]:
    """Each diff cut to ``MAX_FILE_DIFF_CHARS`` at a line boundary; once the turn's diffs reach
    ``MAX_TOTAL_DIFF_CHARS``, each later file shows its hashes only. Every cut is noted (masked) and flagged, and a
    flag already set (a shortened path, rule 2) stays set. The head cut of a diff is the one exemption of rule 1 (v5):
    the diff was masked as its last step in ``compared``, and a head of masked text, which no join follows, is handed
    out as it is."""
    kept: list[FileDiff] = []
    total = 0
    for entry in entries:
        diff, notes, truncated = entry.diff, list(entry.notes), entry.truncated  # rule 2: a flag already set stays set
        if len(diff) > MAX_FILE_DIFF_CHARS:
            cut = diff.rfind("\n", 0, MAX_FILE_DIFF_CHARS + 1)
            diff = diff[:cut] if cut > 0 else diff[:MAX_FILE_DIFF_CHARS]
            notes.append(masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters"))
            truncated = True
        if diff and total + len(diff) > MAX_TOTAL_DIFF_CHARS:
            diff = ""
            notes.append(masking(f"diff left out: the turn's {MAX_TOTAL_DIFF_CHARS:,}-character bound was reached"))
            truncated = True
        total += len(diff)
        kept.append(FileDiff(entry.path, entry.status, entry.before_sha256, entry.after_sha256, diff, tuple(notes),
                             truncated))
    return tuple(kept)


class TurnDiffTracker:
    """Records the files a turn's write calls name and builds the turn's :class:`TurnDiff` (module docstring).

    ``targets_of(tool_id, params)`` gives the absolute files a call names (``write_targets`` in production);
    ``read_policy()`` composes the predicate on an absolute path that ``read_file``'s policy applies, called again
    for each phase; ``display_root`` is the directory paths are shown relative to (one whose real path cannot be found is
    logged and dropped, so paths are shown whole); ``masker`` (the run's masker,
    taken with its own protocol, ``_TextMasker``; round 4) masks a handed-out string.
    ``note_call`` and ``finish`` read files: production calls them in a worker thread, one call at a time. The tracker
    keeps the first touches, the outcomes and the baselines' lifetime; each ``finish`` compares through its own
    :class:`_Comparison` (rule 5, size: 13 direct methods here, ``check_architecture_principles.py`` allows 15).
    """

    def __init__(
        self,
        *,
        targets_of: Callable[[str, Any], Iterable[Path]],
        read_policy: Callable[[], Callable[[str], bool]],
        display_root: Path | None = None,
        masker: _TextMasker | None = None,
    ) -> None:
        self._targets_of = targets_of
        self._read_policy = read_policy
        self._root: str | None = None
        if display_root is not None:
            try:
                self._root = os.path.realpath(display_root)
            except Exception as exc:  # POSIX raises ValueError for a NUL character, Windows does not: paths show whole
                _logged("root", exc)
        self._masker = masker
        self._entries: dict[str, _Entry] = {}
        self._problems: list[str] = []
        self._touched = False

    @property
    def touched(self) -> bool:
        """Whether the turn called a tracked write tool."""
        return self._touched

    def tracks(self, tool_id: object) -> bool:
        """Whether a call of ``tool_id`` is recorded (``TRACKED_TOOL_IDS``). A set test that reads nothing, so the loop
        asks it on the event loop and hands only a tracked call to a worker thread (round 2, R2-5)."""
        return isinstance(tool_id, str) and tool_id in TRACKED_TOOL_IDS

    def note_call(self, tool_id: str, params: Any) -> tuple[str, ...] | None:
        """Before a call runs: record the baseline of each file it names that this turn has not seen. Each target is
        recorded on its own (rule 3; round 3, R3-3): one that cannot be recorded is logged, makes the diff incomplete
        (``RECORD_PROBLEM``), and the other targets' keys still come back for :meth:`note_outcome`. v5 (R5-1): a target
        whose key was computed but whose first read raised stays tracked as a tombstone (an unrecorded baseline), its
        key comes back too, a later call does not replace it, and it counts toward ``MAX_TRACKED_PATHS``; ``compared``
        shows it withheld. A target whose key cannot be computed is a problem only (the same target gives the same
        failure again). None for a call of another tool, when the call's targets cannot be named, or when it named
        targets and no key could be computed for any."""
        if tool_id not in TRACKED_TOOL_IDS:
            return None
        self._touched = True
        try:
            targets = tuple(self._targets_of(tool_id, params))
        except Exception as exc:
            _logged("targets", exc)
            self._problem(f"the files of one {tool_id} call could not be recorded; its changes may be missing")
            return None
        keys: list[str] = []
        missed = 0
        permits: Callable[[str], bool] | None = None
        composed = False
        for target in targets:
            key: str | None = None
            try:
                path = os.path.realpath(target)
                key = os.path.normcase(path)
                if key not in self._entries:
                    if len(self._entries) >= MAX_TRACKED_PATHS:
                        self._problem(
                            f"more than {MAX_TRACKED_PATHS} files were written this turn; the later ones are not tracked"
                        )
                        continue
                    if not composed:  # read_file's policy, composed again for this call: its roots may have changed
                        permits, composed = self._policy(), True
                    self._entries[key] = _Entry(path, self._snapshot(path, permits))
                keys.append(key)
            except Exception as exc:
                _logged("record", exc)
                self._problem(RECORD_PROBLEM)
                if key is None:
                    missed += 1  # rule 3: its key could not be computed, so it is a problem only
                    continue
                self._entries.setdefault(key, _Entry(path, _UNRECORDED))  # R5-1: the read raised, so a tombstone
                keys.append(key)
        return tuple(keys) if keys or not missed else None

    def note_outcome(self, keys: tuple[str, ...], result: Any) -> None:
        """After the call: a result without an error marks the files the call named succeeded; a result with an error
        marks them failed, and so does a result that cannot be read, which is also a problem (round 2, R2-4)."""
        try:
            failed = bool(result.error)
        except Exception as exc:
            _logged("outcome", exc)
            self._problem(OUTCOME_PROBLEM)
            failed = True  # an outcome that cannot be read is no success
        self._mark(keys, failed)

    def note_raised(self, keys: tuple[str, ...]) -> None:
        """After a call whose invocation raised (the loop gives the model an error result): the files it named are
        marked failed. Not a problem: the failure is known. The baseline stays the first touch (round 2, R2-3)."""
        self._mark(keys, True)

    def _mark(self, keys: tuple[str, ...], failed: bool) -> None:
        for key in keys:
            entry = self._entries.get(key)
            if entry is None:
                continue
            if failed:
                entry.failed = True
            else:
                entry.succeeded = True

    def finish(self) -> TurnDiff:
        """After the run: each tracked file compared with its baseline, masked, sorted and bounded (module
        docstring). Never raises; every recorded baseline is dropped before it returns. One masking for the whole
        call (rule 1); the fallback, too, ends with the coverage sentence (rule 4), its text masked last
        (``_rendered``), and its problems carry ``MASK_PROBLEM`` when its own masking failed (v5, R5-4)."""
        masking = _Masking(self._masker)
        try:
            return self._finished(masking)
        except Exception as exc:
            _logged("finish", exc)
            problem = masking(BUILD_PROBLEM)
            text, covered = _rendered(problem, masking(NOT_COVERED), masking)
            return TurnDiff(problems=masking.problems((problem,)), text=text, not_covered=covered)
        finally:
            self._entries.clear()

    def _finished(self, masking: _Masking) -> TurnDiff:
        permits = self._policy()
        comparison = _Comparison(
            root=self._root, masking=masking, snapshot=lambda path: self._snapshot(path, permits),
            lines=MAX_TURN_DIFF_LINES,
        )
        found: list[FileDiff] = []
        failed = 0
        for entry in self._entries.values():
            try:
                compared = comparison.compared(entry)
            except Exception as exc:
                _logged("compare", exc)
                failed += 1
                continue
            if compared is not None:
                found.append(compared)
        if failed:
            self._problem(f"{failed} file(s) could not be compared; their changes may be missing")
        found.sort(key=lambda item: item.path)
        problems = tuple(masking(problem) for problem in self._problems)
        reason = f"the hand-back's {MAX_HANDBACK_BYTES:,}-byte bound was reached"
        return _fit(_assembled(_bounded(found, masking), problems, masking), MAX_HANDBACK_BYTES, reason, masking)[0]

    def _problem(self, text: str) -> None:
        if text not in self._problems:
            self._problems.append(text)

    def _policy(self) -> Callable[[str], bool] | None:
        """read_file's policy composed now; None (every path withheld, and a problem) when it cannot be composed."""
        try:
            return self._read_policy()
        except Exception as exc:
            _logged("policy", exc)
            self._problem(POLICY_PROBLEM)  # it could not be composed
            return None

    def _permitted(self, path: str, permits: Callable[[str], bool] | None) -> bool:
        """Whether read_file's policy admits ``path``; False, and a problem, when it cannot be composed or asked."""
        if permits is None:
            return False  # a path the policy was not asked about is never read
        try:
            return bool(permits(path))
        except Exception as exc:
            _logged("policy check", exc)
            self._problem(POLICY_PROBLEM)  # it raised when asked
            return False

    def _snapshot(self, path: str, permits: Callable[[str], bool] | None) -> _Side:
        """The file at ``path`` now, or withheld when read_file's policy refuses it (nothing of it is read)."""
        if not self._permitted(path, permits):
            return _WITHHELD
        return _read_side(path)


class _Comparison:
    """One ``finish``'s comparison (rule 5, size; round 3, R3-2): each tracked file read again and judged against its
    baseline, every string of its entry but its status ending with a masking step in ``compared`` (rule 1). Built per
    ``finish`` with the display root, the run's masking, the snapshot under that phase's read policy and the turn's
    line budget; the tracker keeps the first touches, the outcomes and the baselines' lifetime."""

    def __init__(
        self, *, root: str | None, masking: _Masking, snapshot: Callable[[str], _Side], lines: int,
    ) -> None:
        self._root = root
        self._masking = masking
        self._snapshot = snapshot
        self._lines_left = lines

    def _shown(self, path: str) -> str:
        """``path`` relative to the work directory with forward slashes, or whole when it lies outside it."""
        if self._root is not None:
            try:
                return Path(path).relative_to(self._root).as_posix()
            except ValueError:
                pass
        return Path(path).as_posix()

    def compared(self, entry: _Entry) -> FileDiff | None:
        """``entry``'s file now against its baseline (``_judged``); None only when both sides were read and its bytes
        are the same, or it is absent both times; a side withheld, unrecorded or irregular gives a withheld entry,
        whatever its bytes. Every string but the status word ends with a masking step (rule 1): the shown path is
        masked whole, shortened, and masked again as its last step, checked within ``MAX_SHOWN_PATH_CHARS`` (R5-2);
        the hashes, the diff and every note are masked before ``_bounded`` cuts any of them (round 2, R2-6). Each
        mask is checked settled (v6, R6-1): a string one more pass would change is withheld. An entry whose shown
        path differs from its relative path is flagged (rule 2), with ``MASKED_PATH_NOTE`` when a mask changed it."""
        raw = self._shown(entry.path)
        full = self._masking(raw)  # masked before the cut, so the cut never splits a value the mask would catch
        cut, path_note = _shortened(full)
        shown = self._masking(cut, MAX_SHOWN_PATH_CHARS)  # rule 1 (v5): the last step, checked within the bound
        judged = self._judged(entry, shown)
        if judged is None:
            return None
        status, before_sha256, after_sha256, diff, notes = judged
        masked = (MASKED_PATH_NOTE,) if full != raw or shown != cut else ()
        notes = ((path_note,) if path_note else ()) + masked + notes
        before = before_sha256 and self._masking(before_sha256)
        after = after_sha256 and self._masking(after_sha256)
        masked_notes = tuple(self._masking(note) for note in notes)
        # rule 2 (R5-3): any change to the shown path flags the entry
        return FileDiff(shown, status, before, after, self._masking(diff), masked_notes, shown != raw)

    def _judged(
        self, entry: _Entry, shown: str,
    ) -> tuple[str, str | None, str | None, str, tuple[str, ...]] | None:
        """The status, the hashes, the diff and the notes of ``entry``'s file now against its baseline; ``compared``
        masks all but the status, a K word. None only when both sides were read and its bytes are the same, or it is
        absent both times. v5 (R5-1): a tombstone (its first read raised) is withheld with ``UNRECORDED_NOTE``."""
        before = entry.baseline
        if before.kind == "unrecorded":  # rule 3 (R5-1): its first read raised; nothing of it is shown
            return "withheld", None, None, "", (UNRECORDED_NOTE,)
        after = self._snapshot(entry.path)
        if before.kind == "withheld" or after.kind == "withheld":
            return "withheld", None, None, "", (WITHHELD_NOTE,)
        if before.kind == "other" or after.kind == "other":
            return "withheld", None, None, "", (NOT_REGULAR_NOTE,)
        if before.sha256 == after.sha256:
            return None
        status = "added" if before.kind == "absent" else "deleted" if after.kind == "absent" else "modified"
        if entry.failed or not entry.succeeded:
            return status, before.sha256, after.sha256, "", (UNCOMMITTED_NOTE,)
        texts: list[tuple[bool, str] | None] = []
        for side in (before, after):
            if side.kind == "absent":
                texts.append(None)
            elif side.data is None:
                note = f"larger than {MAX_TEXT_BYTES:,} bytes, so only its hashes are shown"
                return status, before.sha256, after.sha256, "", (note,)
            else:
                decoded = _decoded(side.data)
                if decoded is None:
                    note = "not UTF-8 text, so only its hashes are shown"
                    return status, before.sha256, after.sha256, "", (note,)
                texts.append(decoded)
        counts = [0 if text is None else _line_count(text[1]) for text in texts]
        if max(counts) > MAX_DIFF_LINES:
            note = f"more than {MAX_DIFF_LINES:,} lines on a side, so only its hashes are shown"
            return status, before.sha256, after.sha256, "", (note,)
        if sum(counts) > self._lines_left:
            note = f"the turn's {MAX_TURN_DIFF_LINES:,}-line comparison bound was reached, so only its hashes are shown"
            return status, before.sha256, after.sha256, "", (note,)
        self._lines_left -= sum(counts)
        diff, notes = _text_diff(shown, texts[0], texts[1])
        return status, before.sha256, after.sha256, diff, tuple(notes)


class TurnDiffSlot:
    """``AgenticLoop.turn_diff`` as a data descriptor: a :class:`TurnDiffTracker`, or None (the default: nothing is
    recorded). Anything else raises ``TypeError``. Assigned after construction, as ``secret_masker`` is, so the loop
    gains neither a method (``test_ad1324_srp_layout.py`` holds it at 13) nor a constructor keyword (the AD-1152
    golden pins them)."""

    def __set_name__(self, owner: type, name: str) -> None:
        self._name = f"_{name}"

    def __get__(self, instance: object | None, owner: type | None = None) -> Any:
        if instance is None:
            return self
        return instance.__dict__.get(self._name)

    def __set__(self, instance: object, value: object) -> None:
        if value is not None and not isinstance(value, TurnDiffTracker):
            raise TypeError("turn_diff must be a TurnDiffTracker or None")
        instance.__dict__[self._name] = value


def write_targets(registry: Any, tool_id: str, params: Any) -> tuple[Path, ...]:
    """The absolute files a ``write_file``, ``edit_file`` or ``apply_patch`` call names, as the registered tool itself
    makes them absolute: ``ApplyPatchTool.effect_targets``, or the effect-target path method the two older tools
    already have. Nothing is checked or read here."""
    tool = registry.get_tool(tool_id)
    if tool is None or not isinstance(params, dict):
        return ()
    if tool_id == "apply_patch":
        return tuple(tool.effect_targets(params))
    path = params.get("path")
    return (tool.resolve_effect_target(str(path)),) if path else ()  # write_file and edit_file take str(path)


def _from_dict(value: dict[str, Any]) -> TurnDiff:
    """The :class:`TurnDiff` a hand-back (``TurnDiff.to_dict()``) holds, its text and its strings kept as they are.
    A value of another shape raises (``KeyError``, ``TypeError``); ``fit_handback`` catches it."""
    files = tuple(
        FileDiff(item["path"], item["status"], item["before_sha256"], item["after_sha256"], item["diff"],
                 tuple(item["notes"]), item["truncated"])
        for item in value["files"]
    )
    return TurnDiff(files, tuple(value["problems"]), value["text"], bool(value["truncated"]), value["not_covered"])


def fit_handback(
    handback: Any, max_bytes: int, *, reason: str, masker: _TextMasker | None = None,
) -> dict[str, Any] | None:
    """AD-1332 S2 (#1535), round 2 (R2-1): the largest form of the hand-back ``handback`` (a ``TurnDiff.to_dict()``)
    that is at most ``max_bytes`` of JSON as the HXI's event stream measures it (``_wire_bytes``): ``handback`` itself
    (the same object) when it fits; else the first form in ``_fit``'s order that does (the text left out, then diffs
    from the last file, then files, down to none), every added sentence ending with ``reason`` and masked with
    ``masker`` (the caller's masker as it is, ``_TextMasker``; round 4). None when no form fits (a ``max_bytes`` below
    zero among them) or when ``handback`` does not fit and is not a hand-back of this module's shape. Never raises: the
    caller leaves the key out on None. Round 3 and round 4: a pass the masker reports failed, or a masker that raises,
    makes the fitted form incomplete (rule 1), and its text ends with the hand-back's coverage sentence (rule 4), or
    with ``MASK_FAILED_TEXT`` when its last mask fails (v5)."""
    try:
        if _wire_bytes(handback) <= max_bytes:
            return handback
        fitted, fits = _fit(_from_dict(handback), max_bytes, reason, _Masking(masker))
        return fitted.to_dict() if fits else None
    except Exception as exc:
        _logged("fit", exc)
        return None
```

### Q-2: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:47-48`, imports; commit C1)

SEARCH:
```python
from probos.cognitive.swe_harness.render_masking import RenderMask, SecretMaskerSlot
from probos.crew_execution_usage import (
```
REPLACE:
```python
from probos.cognitive.swe_harness.render_masking import RenderMask, SecretMaskerSlot
from probos.cognitive.swe_harness.turn_diff import TurnDiffSlot
from probos.crew_execution_usage import (
```

### Q-3: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:1368-1371`, the slots; commit C1)

SEARCH:
```python
    # AD-1337 S3 (#1560): the render seam's masker, the one this loop's executor masks with. A data descriptor like
    # ``workspace_results`` and for the same reason: assigned after construction, so the constructor keywords the
    # AD-1152 golden pins are unchanged. None (the default) masks nothing.
    secret_masker = SecretMaskerSlot()
```
REPLACE:
```python
    # AD-1337 S3 (#1560): the render seam's masker, the one this loop's executor masks with. A data descriptor like
    # ``workspace_results`` and for the same reason: assigned after construction, so the constructor keywords the
    # AD-1152 golden pins are unchanged. None (the default) masks nothing.
    secret_masker = SecretMaskerSlot()
    # AD-1332 S2 (#1535): the per-turn net diff's tracker (turn_diff.py), a data descriptor for the same reason. None
    # (the default, every caller but the native build) records nothing.
    turn_diff = TurnDiffSlot()
```

### Q-3a: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:2715-2719`, before the call's `try`; commit C1)

SEARCH:
```python
        start = time.perf_counter()
        # AD-1240: the producer outcome that delivery will capture, set by whichever
        # ``from_tool_result`` site the armed loop replaces. Unarmed: always ``None``.
        delivery_source: ToolResult | None = None
        try:
```
REPLACE:
```python
        start = time.perf_counter()
        # AD-1240: the producer outcome that delivery will capture, set by whichever
        # ``from_tool_result`` site the armed loop replaces. Unarmed: always ``None``.
        delivery_source: ToolResult | None = None
        diff_call: tuple[str, ...] | None = None  # AD-1332 S2 (#1535): a tracked call's keys, until its outcome
        try:
```

### Q-4: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:2761-2764`, before the invoke; commit C1)

SEARCH:
```python
                invocation_context["_tool_result_presentation"] = ToolResultPresentation(
                    render_complete=render_complete,
                )
            raw_result = await self._executor.invoke(
```
REPLACE:
```python
                invocation_context["_tool_result_presentation"] = ToolResultPresentation(
                    render_complete=render_complete,
                )
            # AD-1332 S2 (#1535): before a write tool runs, the tracker records the files it names, in a worker thread
            # because it reads them (it never raises). Only the native build arms a tracker, and only a call of a tool
            # it tracks goes to the worker: the set test runs here, so every other call costs no thread.
            tracked = self.turn_diff is not None and self.turn_diff.tracks(use.tool_call.name)
            diff_call = await asyncio.to_thread(self.turn_diff.note_call, use.tool_call.name, use.tool_call.arguments) if tracked else None
            raw_result = await self._executor.invoke(
```

### Q-5: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:2787-2792`, after the invoke; commit C1)

SEARCH:
```python
                agent_department=context.get("department", "engineering"),
                agent_rank=context.get("rank", "ensign"),
                context=invocation_context,
            )
            if getattr(self._executor, "protected_effects_enabled", False):
                operation_id = raw_result.metadata.get("operation_id")
```
REPLACE:
```python
                agent_department=context.get("department", "engineering"),
                agent_rank=context.get("rank", "ensign"),
                context=invocation_context,
            )
            if diff_call is not None:  # AD-1332 S2 (#1535): the tracker records whether the call succeeded
                self.turn_diff.note_outcome(diff_call, raw_result)
            if getattr(self._executor, "protected_effects_enabled", False):
                operation_id = raw_result.metadata.get("operation_id")
```

### Q-5a: `src/probos/cognitive/swe_harness/agentic_loop.py` (base `:2899-2901`, the call's `except Exception`; commit C1)

SEARCH:
```python
        except Exception as exc:
            failure = getattr(exc, "failure", None)
            unresolved_handle = getattr(exc, "operation_handle", None)
```
REPLACE:
```python
        except Exception as exc:
            if diff_call is not None:  # AD-1332 S2 (#1535): a call that raised failed for the files it names
                self.turn_diff.note_raised(diff_call)
            failure = getattr(exc, "failure", None)
            unresolved_handle = getattr(exc, "operation_handle", None)
```
First in the branch, so the keys are marked before the strict path re-raises (base `:2911-2912`). `asyncio.CancelledError` is a `BaseException` and passes this branch as before: a cancelled call is not marked, and it needs no mark, because the cancellation leaves `loop.run` and `run_build` before `finish` (no hand-back exists for a cancelled turn; `agentic_loop.py:2504`, `:2636` state the loop never catches it).

### Q-6: `src/probos/cognitive/swe_harness/native_builder.py` (base `:3-6`, stdlib imports; commit C1)

SEARCH:
```python
from __future__ import annotations

import logging
from typing import Any, TYPE_CHECKING
```
REPLACE:
```python
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, TYPE_CHECKING
```

### Q-7: `src/probos/cognitive/swe_harness/native_builder.py` (base `:22-25`, the tool_call import; commit C1)

SEARCH:
```python
    dedupe_llm_definitions,
    tool_registration_to_llm_definition,
)
```
REPLACE:
```python
    dedupe_llm_definitions,
    tool_registration_to_llm_definition,
)
from probos.cognitive.swe_harness.turn_diff import TurnDiffTracker, write_targets
```

### Q-8: `src/probos/cognitive/swe_harness/native_builder.py` (base `:32-36`, the repository_instructions import; commit C1)

SEARCH:
```python
    instruction_read_policy,
    repository_instruction_directory,
)
```
REPLACE:
```python
    instruction_read_policy,
    repository_instruction_directory,
)
from probos.security.file_access import ReadFloor
```

### Q-9: `src/probos/cognitive/swe_harness/native_builder.py` (base `:170-172`, before `loop.run`; commit C1)

SEARCH:
```python
        agentic_result: AgenticResult = await loop.run(
            system_prompt=system_prompt,
            user_message=user_message,
```
REPLACE:
```python
        # AD-1332 S2 (#1535): the turn's net change on disk (turn_diff.py). The tracker reads a file a write call names
        # before the call and again after the run, each time only if read_file's policy admits it, and masks the diff
        # text with this loop's masker, handed over as it is so that a failed masking pass reaches the tracker.
        # Assigned after construction, like the two slots above.
        tracker = TurnDiffTracker(
            targets_of=lambda tool_id, params: write_targets(self._registry, tool_id, params),
            read_policy=lambda: ReadFloor(self._runtime).permits,
            display_root=Path(work_dir) if work_dir else None,
            masker=loop.secret_masker,
        )
        loop.turn_diff = tracker
        agentic_result: AgenticResult = await loop.run(
            system_prompt=system_prompt,
            user_message=user_message,
```

### Q-10: `src/probos/cognitive/swe_harness/native_builder.py` (base `:199-207`, the return; commit C1)

SEARCH:
```python
        from probos.build_pipeline import BuildPipeline

        file_changes = BuildPipeline.parse_file_blocks(agentic_result.final_text)

        return {
            "file_changes": file_changes,
            "llm_output": agentic_result.final_text,
            "builder_source": "native_harness",
            "metadata": {
```
REPLACE:
```python
        from probos.build_pipeline import BuildPipeline

        file_changes = BuildPipeline.parse_file_blocks(agentic_result.final_text)
        # AD-1332 S2 (#1535): only a turn that called write_file, edit_file or apply_patch carries the key, so every
        # other turn returns the four keys it always did (test_ad1205_fault_paths.py pins them). The comparison reads
        # and diffs files, so it runs in a worker thread, as tools.py runs its listing.
        turn_diff = await asyncio.to_thread(tracker.finish) if tracker.touched else None

        return {
            "file_changes": file_changes,
            "llm_output": agentic_result.final_text,
            "builder_source": "native_harness",
            **({"turn_diff": turn_diff.to_dict()} if turn_diff is not None else {}),
            "metadata": {
```

### Q-11: `src/probos/cognitive/swe_harness/tools.py` (base `:1369-1374`, `ApplyPatchTool`; commit C1)

SEARCH:
```python
    output_schema: dict[str, Any] = {"type": "string"}

    def __init__(self, runtime: "ProbOSRuntime") -> None:
        self._runtime = runtime

    def _write_rule_refusal(self, path_text: str) -> str | None:
```
REPLACE:
```python
    output_schema: dict[str, Any] = {"type": "string"}

    def __init__(self, runtime: "ProbOSRuntime") -> None:
        self._runtime = runtime

    def effect_targets(self, params: dict[str, Any]) -> tuple[Path, ...]:
        """AD-1332 S2 (#1535): the absolute files the ``patch`` names (each header's path, a move's destination among
        them), made absolute against the checkout as the engine makes them. Nothing is checked or read here: the
        per-turn net diff reads them before the call under read_file's policy, and the engine still judges every
        path when the call runs."""
        patch = params.get("patch") if isinstance(params, dict) else None
        if not isinstance(patch, str):
            return ()
        root = _PROJECT_ROOT.parent
        return tuple(
            Path(os.path.abspath(path if Path(path).is_absolute() else root / path))
            for path in patch_engine.patch_paths(patch)
            if path and "\x00" not in path
        )

    def _write_rule_refusal(self, path_text: str) -> str | None:
```

### Q-12: `src/probos/cognitive/builder.py` (base `:2585-2591`, `perceive`'s native branch; commit C1)

SEARCH:
```python
                        self._transporter_result = {
                            "action": "transporter_complete",
                            "file_changes": result.get("file_changes", []),
                            "llm_output": result.get("llm_output", ""),
                            "builder_source": "native_harness",
                        }
                        self._native_harness_metadata = result.get("metadata", {})
```
REPLACE:
```python
                        self._transporter_result = {
                            "action": "transporter_complete",
                            "file_changes": result.get("file_changes", []),
                            "llm_output": result.get("llm_output", ""),
                            "builder_source": "native_harness",
                            **({"turn_diff": result["turn_diff"]} if "turn_diff" in result else {}),  # AD-1332 S2 (#1535)
                        }
                        self._native_harness_metadata = result.get("metadata", {})
```

### Q-13: `src/probos/cognitive/builder.py` (base `:2667-2673`, `act`'s transporter branch; commit C1)

SEARCH:
```python
            result_dict: dict[str, Any] = {
                "file_changes": file_changes,
                "llm_output": decision.get("llm_output", ""),
                "change_count": len(file_changes),
                "builder_source": decision.get("builder_source", "native"),
            }
```
REPLACE:
```python
            result_dict: dict[str, Any] = {
                "file_changes": file_changes,
                "llm_output": decision.get("llm_output", ""),
                "change_count": len(file_changes),
                "builder_source": decision.get("builder_source", "native"),
            }
            if "turn_diff" in decision:  # AD-1332 S2 (#1535): the native build's net change on disk, handed back as is
                result_dict["turn_diff"] = decision["turn_diff"]
```

### Q-14: `src/probos/cognitive/code_reviewer.py` (base `:22-25`, before the class; commit C1)

SEARCH:
```python
    summary: str = ""


class CodeReviewAgent(CognitiveAgent):
```
REPLACE:
```python
    summary: str = ""


#: AD-1332 S2 (#1535): the most characters of a turn's net diff the review prompt carries (about 8,000 tokens).
REVIEW_TURN_DIFF_MAX_CHARS = 32_000


def _turn_diff_section(text: str) -> str:
    """AD-1332 S2: the review prompt's section for a native build's net change on disk, or "" for none."""
    if not text:
        return ""
    if len(text) > REVIEW_TURN_DIFF_MAX_CHARS:
        text = text[:REVIEW_TURN_DIFF_MAX_CHARS] + f"\n[cut at {REVIEW_TURN_DIFF_MAX_CHARS:,} characters]"
    return f"## Net change on disk this turn\n{text}\n\n"


class CodeReviewAgent(CognitiveAgent):
```

### Q-15: `src/probos/cognitive/code_reviewer.py` (base `:66-78`, `review`'s signature; commit C1)

SEARCH:
```python
    async def review(
        self,
        file_changes: list[dict[str, Any]],
        spec_title: str,
        llm_client: Any,
    ) -> ReviewResult:
        """Review file changes against Standing Orders.

        Args:
            file_changes: List of file change dicts from Builder output.
            spec_title: Title of the build spec being reviewed.
            llm_client: LLM client for the review call.
```
REPLACE:
```python
    async def review(
        self,
        file_changes: list[dict[str, Any]],
        spec_title: str,
        llm_client: Any,
        *,
        turn_diff_text: str = "",
    ) -> ReviewResult:
        """Review file changes against Standing Orders.

        Args:
            file_changes: List of file change dicts from Builder output.
            spec_title: Title of the build spec being reviewed.
            llm_client: LLM client for the review call.
            turn_diff_text: AD-1332 S2 (#1535): a native build's net change on disk (``TurnDiff.render``), bounded
                at ``REVIEW_TURN_DIFF_MAX_CHARS``; "" (the default) leaves the prompt as it was.
```

### Q-16: `src/probos/cognitive/code_reviewer.py` (base `:93-98`, the prompt; commit C1)

SEARCH:
```python
        prompt = (
            f"## Build Spec\n{spec_title}\n\n"
            f"## Code Changes to Review\n{changes_text}\n\n"
            "Review these changes against the engineering standards in your "
            "Standing Orders. Return your review as a JSON object."
        )
```
REPLACE:
```python
        prompt = (
            f"## Build Spec\n{spec_title}\n\n"
            f"## Code Changes to Review\n{changes_text}\n\n"
            f"{_turn_diff_section(turn_diff_text)}"
            "Review these changes against the engineering standards in your "
            "Standing Orders. Return your review as a JSON object."
        )
```

### Q-17: `src/probos/routers/build.py` (base `:5-8`, stdlib imports; commit C1)

SEARCH:
```python
import dataclasses
import logging
import time
from pathlib import Path
```
REPLACE:
```python
import dataclasses
import json
import logging
import sys
import time
from pathlib import Path
```
(`import json as _json` inside `_run_build`, base `:432`, stays: a different name.)

### Q-17a: `src/probos/routers/build.py` (base `:351-353`, before `_run_build`; commit C1)

SEARCH:
```python
async def _run_build(
    req: BuildRequest,
    build_id: str,
```
REPLACE:
```python
#: AD-1332 S2 (#1535): the bytes the key adds to a non-empty JSON object besides its value's own (``,"turn_diff":``).
_TURN_DIFF_KEY_BYTES = len(',"turn_diff":')


def _stream_frame_bytes(data: dict[str, Any]) -> int | None:
    """AD-1332 S2 (#1535): the UTF-8 bytes of the largest frame the HXI event stream can publish for a
    ``build_generated`` event holding ``data``, measured as the stream measures one (``ws_event_stream``: its public
    ``detach_json_value``, then compact JSON with ``ensure_ascii=False``, ``_json_text``), around the longest float
    timestamp and the largest stream position; None when the stream's detach refuses ``data``. Ingress measures the
    same frame without its stream position (``_prepare_ingress``), so a frame within the bound passes there too."""
    from probos.ws_event_stream import detach_json_value

    try:
        frame = {
            "type": EventType.BUILD_GENERATED.value,
            "data": detach_json_value(data),
            "timestamp": sys.float_info.max,
            "stream": {"generation": "0" * 32, "sequence": 2**63 - 1},
        }
        return len(json.dumps(frame, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8"))
    except Exception:
        return None


def _with_turn_diff(result_data: dict[str, Any], rt: Any, payload: dict[str, Any]) -> dict[str, Any]:
    """AD-1332 S2 (#1535), round 2 (R2-1): ``payload`` with the native build's ``turn_diff`` fitted into what the
    event stream's frame (``MAX_FRAME_BYTES``) leaves after this event's own fields, so the key never makes the stream
    drop the event (one violation drops the whole event, ``ws_event_stream.py:416-445``). ``payload`` unchanged when
    the result has no turn diff, when the stream refuses the event without the key (it drops it as before S2), or when
    no fitted form passes the stream's own measure. v9 (R9-1, #2238): ``payload`` unchanged too when the runtime's
    intent bus forwards to peers (``forwards_to_peers`` not False): the selected result may then be a peer's, made
    under its masker, so a federation-wired runtime gets no turn diff, a local build's included, until #2238 lands."""
    if "turn_diff" not in result_data:
        return payload
    # v9 (R9-1, #2238): with federation wired the selected result may be a peer's, made under its masker
    if rt.intent_bus.forwards_to_peers is not False:
        logger.debug("AD-1332 S2: federation is wired, so the result may be a peer's; the turn diff is left out")
        return payload
    from probos.cognitive.swe_harness.turn_diff import fit_handback
    from probos.security.secret_masking import secret_masker_of
    from probos.ws_event_stream import MAX_FRAME_BYTES

    base = _stream_frame_bytes(payload)
    if base is None:
        return payload
    masker = secret_masker_of(rt)  # the runtime's one masker, the one the native build's executor masks with
    fitted = fit_handback(
        result_data["turn_diff"],
        MAX_FRAME_BYTES - base - _TURN_DIFF_KEY_BYTES,
        reason=f"the build_generated event's {MAX_FRAME_BYTES:,}-byte frame bound was reached",
        masker=masker,  # round 4 (R4-1): the masker as it is, so a failed pass reaches the fit
    )
    if fitted is None:
        logger.warning("AD-1332 S2: the turn diff does not fit the build_generated event; the key is left out")
        return payload
    candidate = {**payload, "turn_diff": fitted}
    size = _stream_frame_bytes(candidate)
    if size is None or size > MAX_FRAME_BYTES:
        logger.warning("AD-1332 S2: the fitted turn diff fails the event stream's measure; the key is left out")
        return payload
    return candidate


async def _run_build(
    req: BuildRequest,
    build_id: str,
```

### Q-17b: `src/probos/routers/build.py` (base `:444-446`, the `build_generated` emit; commit C1)

SEARCH:
```python
        rt.emit_event(EventType.BUILD_GENERATED, {
            "build_id": build_id,
            "title": req.title,
```
REPLACE:
```python
        # AD-1332 S2 (#1535): the native build's turn diff joins the event fitted to its frame (_with_turn_diff).
        rt.emit_event(EventType.BUILD_GENERATED, _with_turn_diff(result_data, rt, {
            "build_id": build_id,
            "title": req.title,
```

### Q-17c: `src/probos/routers/build.py` (base `:454-457`, the emit's end; commit C1)

SEARCH:
```python
        })

    except Exception as e:
        logger.warning("Build pipeline failed: %s", e, exc_info=True)
```
REPLACE:
```python
        }))

    except Exception as e:
        logger.warning("Build pipeline failed: %s", e, exc_info=True)
```
The event's own fields (`file_changes` with whole contents, `llm_output`, base `:449-451`) are unbounded as before S2; Q-17 to Q-17c bound only what the key adds. The measure runs on the event loop: two detach-and-encode passes of the event, the work the stream's ingress and publish already do for it, and at most two encodes per file of the turn diff alone (`_fit`, at most 98,304 bytes each), only for a native build whose result has the key.

### Q-18: `tests/test_ad1332_s2_turn_net_diff.py` (new file; commit C1)

```python
"""AD-1332 S2 (#1535): the per-turn net diff of the native build (contract ``prompts/ad-1332-s2-turn-net-diff.md``).

Every test builds its own directory under ``tmp_path``. The harness tests set ``tools._PROJECT_ROOT`` (the module
constant ``apply_patch`` and ``ApplyPatchTool.effect_targets`` make paths absolute against, as ``<checkout>/src``) with
``monkeypatch``; ``write_file`` and ``edit_file`` are given absolute paths.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import gc
import hashlib
import inspect
import json
import logging
import os
import sys
import textwrap
import threading
import time
from pathlib import Path
from types import BuiltinFunctionType, FunctionType, MethodType, ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos import ws_event_stream as ws_event_stream_module
from probos.api_models import BuildRequest
from probos.cognitive.builder import BuilderAgent, BuildSpec
from probos.cognitive.code_reviewer import REVIEW_TURN_DIFF_MAX_CHARS, CodeReviewAgent
from probos.cognitive.swe_harness import tools as tools_module
from probos.cognitive.swe_harness import turn_diff as turn_diff_module
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.native_builder import NativeBuilderHarness
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.cognitive.swe_harness.tools import ApplyPatchTool, register_native_swe_tools
from probos.cognitive.swe_harness.turn_diff import (
    BUILD_PROBLEM,
    MASKED_PATH_NOTE,
    MASK_FAILED_TEXT,
    MASK_PROBLEM,
    MAX_SHOWN_PATH_CHARS,
    NOT_COVERED,
    OUTCOME_PROBLEM,
    POLICY_PROBLEM,
    RECORD_PROBLEM,
    RENAMED_NOTE,
    UNCOMMITTED_NOTE,
    UNRECORDED_NOTE,
    WITHHELD_NOTE,
    FileDiff,
    TurnDiffSlot,
    TurnDiffTracker,
    write_targets,
)
from probos.credential_store import CredentialStore
from probos.events import EventType
from probos.routers import build as build_router
from probos.runtime import ProbOSRuntime
from probos.security.file_access import ReadFloor
from probos.security.secret_masking import (
    MASKING_FAILED_TEXT,
    EnvSecretSource,
    MaskOutcome,
    SecretMasker,
    SecretRegistry,
)
from probos.tools.executor import ToolExecutor
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolResult
from probos.tools.registry import ToolRegistry
from probos.types import IntentMessage, LLMRequest, LLMResponse
from probos.ws_event_stream import (  # _finalize_frame: the stream's own final measure, as test_ad1359 uses it
    MAX_FRAME_BYTES,
    WireValueError,
    WSEventStreamHub,
    _finalize_frame,
    detach_json_value,
)
from tests.offered_tools import offer

TOKEN = "tok-S2v9Lq4Xw7Rb2Mn6"
_AGENT = "ad1332-s2-agent"
_REVIEW_JSON = '{"approved": true, "issues": [], "suggestions": [], "summary": "ok"}'
_PATCH = (
    "*** Begin Patch\n"
    "*** Update File: a.txt\n"
    "@@\n"
    " one\n"
    " TWO\n"
    "-three\n"
    "+THREE\n"
    "*** Update File: b.txt\n"
    "@@\n"
    " alpha\n"
    "-beta\n"
    "+BETA\n"
    " gamma\n"
    "*** Add File: c.txt\n"
    "+new\n"
    "*** Delete File: d.txt\n"
    "*** Update File: same.txt\n"
    "@@\n"
    "-keep\n"
    "+temp\n"
    "*** End Patch"
)
_PATCH_BACK = "*** Begin Patch\n*** Update File: same.txt\n@@\n-temp\n+keep\n*** End Patch"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _call(name: str, call_id: str, **arguments: Any) -> ToolCallRequest:
    return ToolCallRequest(name=name, arguments=arguments, id=call_id)


class _Model:
    """Answers request N with step N (a list of calls, or text) and keeps a copy of every request."""

    def __init__(self, *steps: list[ToolCallRequest] | str) -> None:
        self.steps = list(steps)
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest, **kwargs: Any) -> LLMResponse:
        self.requests.append(copy.deepcopy(request))
        assert self.steps, "the run asked for more steps than the script holds"
        step = self.steps.pop(0)
        if isinstance(step, str):
            return LLMResponse(content=step, tier="fast", tokens_used=1, content_blocks=[TextBlock(text=step)])
        blocks = [ToolUseBlock(tool_call=call) for call in step]
        return LLMResponse(content="", tier="fast", tokens_used=1, content_blocks=blocks)


class _ReviewModel:
    """Stands in for the reviewer's LLM: keeps each request and approves."""

    def __init__(self) -> None:
        self.requests: list[LLMRequest] = []

    async def complete(self, request: LLMRequest, **kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(content=_REVIEW_JSON, tier="standard", tokens_used=1)


class _Attachments:
    """Stands in for the attachment store."""

    def __init__(self) -> None:
        self.blobs: list[bytes] = []

    async def write(self, content_hash: str, blob: bytes, mime: str, *, origin: str = "") -> Path:
        self.blobs.append(blob)
        return Path("attachments") / content_hash


def _checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    checkout = tmp_path / "checkout"
    (checkout / "src").mkdir(parents=True)
    monkeypatch.setattr(tools_module, "_PROJECT_ROOT", checkout / "src")
    return checkout


def _runtime(tmp_path: Path, checkout: Path) -> SimpleNamespace:
    permissions = ToolPermissionStore()
    registry = ToolRegistry()
    registry.set_permission_store(permissions)
    runtime = SimpleNamespace(
        data_dir=checkout / "data",
        config=SimpleNamespace(
            security_infra=SimpleNamespace(read_roots=[str(tmp_path)]),
            execution=SimpleNamespace(workspace_root=str(tmp_path / "workspaces")),
            agentic_dispatch=SimpleNamespace(enabled=True),
            agentic_loop=SimpleNamespace(structured_tool_messages=False, tool_trace_output_max_chars=2000),
        ),
        tool_registry=registry,
        tool_permission_store=permissions,
        attachment_store=_Attachments(),
        emit_event=None,
    )
    assert register_native_swe_tools(registry, runtime) == 13
    return runtime


async def _build(runtime: SimpleNamespace, model: _Model, checkout: Path, *, masker: Any = None) -> dict[str, Any]:
    executor = ToolExecutor(
        registry=runtime.tool_registry, **({"secret_masker": masker} if masker is not None else {}),
    )
    harness = NativeBuilderHarness(
        runtime=runtime, llm_client=model, tool_executor=executor, tool_registry=runtime.tool_registry,
    )
    return await harness.run_build(BuildSpec(title="t", description="d"), str(checkout), agent_id=_AGENT)


def _entry(
    path: str, status: str, before: bytes | None, after: bytes | None, diff: str, notes: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "path": path,
        "status": status,
        "before_sha256": None if before is None else _sha(before),
        "after_sha256": None if after is None else _sha(after),
        "diff": diff,
        "notes": list(notes),
        "truncated": False,
    }


def _wire_bytes(value: object) -> int:
    """The UTF-8 size of ``value`` as JSON, as the HXI's event stream measures a frame (``ws_event_stream.py:217-229``)."""
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _real_masker(tmp_path: Path) -> SecretMasker:
    """A real SecretMasker whose credential store holds TOKEN under ``github`` (as T4 builds one)."""
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text(json.dumps({"github": TOKEN}), encoding="utf-8")
    return SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )


def _failing_masker(tmp_path: Path) -> SecretMasker:
    """A real SecretMasker whose credential-store file is not JSON (review round 4's probe), so every pass it makes
    fails: ``mask_text`` returns a failed ``MaskOutcome`` (``MASKING_FAILED_TEXT``) and does not raise."""
    store_dir = tmp_path / "broken-store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text("{", encoding="utf-8")
    return SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )


class _FakeMasker:
    """Round 4 (R4-1): a masker of the turn diff's seam, shaped as ``SecretMasker.mask_text`` is (it returns a
    ``MaskOutcome``): each ``old`` becomes ``new``. With ``raises`` it raises that exception, and with ``fail`` it
    reports a failed pass as the real masker does (``MASKING_FAILED_TEXT``, ``failed`` true), for every string, or with
    ``only`` for a string that starts with ``only``. It replaces the str-to-str callables v3 passed as ``mask=``."""

    def __init__(
        self, old: str = "", new: str = "", *, fail: bool = False, raises: BaseException | None = None, only: str = "",
    ) -> None:
        self._old, self._new, self._fail, self._raises, self._only = old, new, fail, raises, only

    def mask_text(self, text: str) -> MaskOutcome:
        if text.startswith(self._only):
            if self._raises is not None:
                raise self._raises
            if self._fail:
                return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        if self._old and self._old in text:
            return MaskOutcome(text.replace(self._old, self._new), frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


def _held_bytes(root: object) -> list[bytes]:
    """Every bytes object reachable from ``root`` through instances and containers; classes, modules and functions
    are not followed, so the walk stays inside the object."""
    found: list[bytes] = []
    seen: set[int] = set()
    stack: list[object] = [root]
    while stack:
        item = stack.pop()
        if id(item) in seen or isinstance(item, (type, ModuleType, FunctionType, MethodType, BuiltinFunctionType)):
            continue
        seen.add(id(item))
        if isinstance(item, bytes):
            found.append(item)
            continue
        stack.extend(gc.get_referents(item))
    return found


def _tracker(root: Path | None, *, permits: Any = None, masker: Any = None) -> TurnDiffTracker:
    return TurnDiffTracker(
        targets_of=lambda tool_id, params: (Path(params["path"]),),
        read_policy=lambda: permits or (lambda path: True),
        display_root=root,
        masker=masker,
    )


def _write_turn(tracker: TurnDiffTracker, path: Path, after: bytes, *, ok: bool = True) -> None:
    keys = tracker.note_call("write_file", {"path": str(path)})
    path.write_bytes(after)
    tracker.note_outcome(keys, ToolResult(output="ok") if ok else ToolResult(error="write_file failed: disk full"))


def _registered_masker(tmp_path: Path, *values: tuple[str, str]) -> tuple[SecretMasker, SecretRegistry]:
    """v5: a real SecretMasker whose credential store is empty and whose real SecretRegistry holds each ``(name,
    value)``, as review round 5's probes build one; the registry comes back so a test can register a value it builds
    later. A handle that is dropped releases nothing, so each value stays registered for the test."""
    store_dir = tmp_path / "registry-store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
    registry = SecretRegistry()
    for name, value in values:
        registry.register(name, value)
    masker = SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=registry,
        env_source=EnvSecretSource({}),
    )
    return masker, registry


def _streamed(net: dict[str, Any], masker: Any) -> str:
    """v5: the hand-back ``net`` through the real router's fit (``_with_turn_diff`` with ``masker`` as the runtime's
    masker), the stream's ingress and its final frame at the largest timestamp and sequence: the frame's payload."""
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    routed = build_router._with_turn_diff({"turn_diff": net}, _local_runtime(masker), payload)
    assert "turn_diff" in routed  # premise: the event carries the key
    WSEventStreamHub(SimpleNamespace())._prepare_ingress(
        {"type": "build_generated", "timestamp": sys.float_info.max, "data": routed},
    )
    frame = _finalize_frame(
        event_type="build_generated", data=routed, timestamp=sys.float_info.max, generation="0" * 32,
        sequence=2**63 - 1,
    )
    return frame.payload


def _string_leaves(value: Any) -> list[str]:
    """v6: every string value inside a JSON value (the value itself, dict values, list items), in no set order."""
    found: list[str] = []
    stack: list[Any] = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            found.append(item)
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, list):
            stack.extend(item)
    return found


class _SelectiveMasker(SecretMasker):
    """v6 (R6-2): a real SecretMasker, its credential store and registry empty, that reports a failed pass as the real
    one does (``MASKING_FAILED_TEXT``, ``failed`` true) for one string only, a string equal to ``target`` (equality,
    never containment), and masks every other string as the real masker does. Its failure text passes a second pass
    cleanly, and a joined text that holds ``target`` masks cleanly, so the turn diff learns of the failure only from
    the flag its seam hands on. ``hits`` counts the passes over ``target``."""

    def __init__(self, tmp_path: Path, target: str) -> None:
        store_dir = tmp_path / "selective-store"
        store_dir.mkdir()
        (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
        super().__init__(
            credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
            registry=SecretRegistry(),
            env_source=EnvSecretSource({}),
        )
        self.target = target
        self.hits = 0

    def mask_text(self, text: str) -> MaskOutcome:
        if text == self.target:
            self.hits += 1
            return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        return super().mask_text(text)


# --- T1 to T4: the native build, end to end -----------------------------------------------------------------------


async def test_the_net_diff_equals_the_workspace_change_and_reaches_the_review(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T1, acceptance 5: edit_file, two apply_patch calls and write_file through the real loop, executor and tools."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep  # edit_file and write_file write the platform's line ending (S1 premise P5)
    a_before = f"one{ls}two{ls}three{ls}".encode()
    b_before = b"alpha\r\nbeta\r\ngamma\r\n"
    d_before = b"old\n"
    (checkout / "a.txt").write_bytes(a_before)
    (checkout / "b.txt").write_bytes(b_before)
    (checkout / "d.txt").write_bytes(d_before)
    (checkout / "same.txt").write_bytes(b"keep\n")
    runtime = _runtime(tmp_path, checkout)
    model = _Model(
        [_call("edit_file", "c1", path=str(checkout / "a.txt"), old_text="two", new_text="TWO")],
        [_call("apply_patch", "c2", patch=_PATCH)],
        [_call("apply_patch", "c3", patch=_PATCH_BACK)],
        [_call("write_file", "c4", path=str(checkout / "e.txt"), content="e1\n")],
        "done",
    )
    result = await _build(runtime, model, checkout)

    assert result["metadata"]["tools_used"] == ["edit_file", "apply_patch", "apply_patch", "write_file"]
    a_after = (checkout / "a.txt").read_bytes()
    assert a_after == f"one{ls}TWO{ls}THREE{ls}".encode()
    b_after = (checkout / "b.txt").read_bytes()
    assert b_after == b"alpha\r\nBETA\r\ngamma\r\n"
    assert (checkout / "c.txt").read_bytes() == b"new\n"
    assert not (checkout / "d.txt").exists()
    assert (checkout / "same.txt").read_bytes() == b"keep\n"
    e_after = (checkout / "e.txt").read_bytes()
    assert e_after == f"e1{ls}".encode()

    net = result["turn_diff"]
    assert net["files"] == [
        _entry("a.txt", "modified", a_before, a_after,
               "--- a/a.txt\n+++ b/a.txt\n@@ -1,3 +1,3 @@\n one\n-two\n-three\n+TWO\n+THREE"),
        _entry("b.txt", "modified", b_before, b_after,
               "--- a/b.txt\n+++ b/b.txt\n@@ -1,3 +1,3 @@\n alpha\n-beta\n+BETA\n gamma"),
        _entry("c.txt", "added", None, b"new\n", "--- /dev/null\n+++ b/c.txt\n@@ -0,0 +1 @@\n+new"),
        _entry("d.txt", "deleted", d_before, None, "--- a/d.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-old"),
        _entry("e.txt", "added", None, e_after, "--- /dev/null\n+++ b/e.txt\n@@ -0,0 +1 @@\n+e1",
               ("the added file has crlf line endings",) if ls == "\r\n" else ()),
    ]
    assert net["complete"] is True and net["truncated"] is False and net["not_covered"] == NOT_COVERED
    # Round 3 (R3-6, rule 4): the coverage sentence is the last line of every rendering; v2 pinned it in the first.
    assert net["text"].startswith("Net change on disk this turn: 5 file(s).\n== a.txt (modified)")
    assert net["text"].endswith(f"\n{NOT_COVERED}")
    assert all(entry["diff"] in net["text"] for entry in net["files"])

    review_model = _ReviewModel()
    review = await CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent").review(
        result["file_changes"], "t", review_model, turn_diff_text=net["text"],
    )
    assert review.approved is True
    assert f"## Net change on disk this turn\n{net['text']}\n\n" in review_model.requests[0].prompt


async def test_a_turn_without_a_write_call_returns_the_keys_it_always_did(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T2."""
    checkout = _checkout(tmp_path, monkeypatch)
    (checkout / "a.txt").write_bytes(b"x\n")
    runtime = _runtime(tmp_path, checkout)
    result = await _build(runtime, _Model([_call("read_file", "r1", path=str(checkout / "a.txt"))], "done"), checkout)
    assert result["metadata"]["tools_used"] == ["read_file"]
    assert set(result) == {"file_changes", "llm_output", "builder_source", "metadata"}


async def test_a_file_under_the_data_directory_is_withheld_though_edit_file_changed_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3, data exposure: edit_file applies no read policy, so the diff must show nothing of what it changed under the
    runtime data directory, not even a hash."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep
    private = checkout / "data" / "notes.txt"
    private.parent.mkdir()
    private.write_bytes(f"SECRET-NOTE{ls}".encode())
    runtime = _runtime(tmp_path, checkout)
    assert ReadFloor(runtime).permits(str(private)) is False  # premise: read_file refuses it
    model = _Model([_call("edit_file", "c1", path=str(private), old_text="SECRET", new_text="PUBLIC")], "done")
    result = await _build(runtime, model, checkout)
    assert private.read_bytes() == f"PUBLIC-NOTE{ls}".encode()  # premise: edit_file changed it
    net = result["turn_diff"]
    assert net["files"] == [{
        "path": "data/notes.txt", "status": "withheld", "before_sha256": None, "after_sha256": None,
        "diff": "", "notes": [WITHHELD_NOTE], "truncated": False,
    }]
    dumped = json.dumps(net)
    assert "SECRET" not in dumped and "PUBLIC" not in dumped


async def test_the_net_diff_is_masked_with_the_runs_secret_masker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T4."""
    checkout = _checkout(tmp_path, monkeypatch)
    ls = os.linesep
    (checkout / "conf.txt").write_bytes(f"token={TOKEN}{ls}mode=a{ls}".encode())
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    (store_dir / "secrets.json").write_text(json.dumps({"github": TOKEN}), encoding="utf-8")
    masker = SecretMasker(
        credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
        registry=SecretRegistry(),
        env_source=EnvSecretSource({}),
    )
    runtime = _runtime(tmp_path, checkout)
    model = _Model([_call("edit_file", "c1", path=str(checkout / "conf.txt"), old_text="mode=a", new_text="mode=b")], "done")
    result = await _build(runtime, model, checkout, masker=masker)
    net = result["turn_diff"]
    assert net["files"][0]["diff"] == (
        "--- a/conf.txt\n+++ b/conf.txt\n@@ -1,2 +1,2 @@\n token=<secret:github>\n-mode=a\n+mode=b"
    )
    assert TOKEN not in json.dumps(net)


# --- T5, T6: the loop -------------------------------------------------------------------------------------------------


async def test_the_loop_records_a_write_call_before_it_runs_and_its_result_after() -> None:
    """T5: the hook runs after the BF-965 offer check, so an unoffered call reaches neither the tracker nor the tool;
    a call of a tool the tracker does not track never reaches ``note_call`` (round 2, R2-5: no worker job for it)."""
    order: list[str] = []

    class _Recording(TurnDiffTracker):
        def note_call(self, tool_id: str, params: Any) -> tuple[str, ...] | None:
            order.append(f"note_call {tool_id}")
            return ("key",) if tool_id == "write_file" else None

        def note_outcome(self, keys: tuple[str, ...], result: Any) -> None:
            order.append(f"note_outcome {keys} {result.output}")

    class _Executor:
        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            order.append(f"invoke {tool_id}")
            return ToolResult(output=f"ran {tool_id}")

    model = _Model(
        [_call("write_file", "w1", path="a.txt", content="x")],
        [_call("read_file", "r1", path="a.txt")],
        [_call("edit_file", "e1", path="a.txt", old_text="x", new_text="y")],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    loop.turn_diff = _Recording(targets_of=lambda tool_id, params: (), read_policy=lambda: (lambda path: True))
    await loop.run(system_prompt="", user_message="", tools=offer("write_file", "read_file"), context={"agent_id": "a"})
    assert order == [
        "note_call write_file", "invoke write_file", "note_outcome ('key',) ran write_file",
        "invoke read_file",
    ]


def test_the_slot_defaults_to_none_and_refuses_anything_but_a_tracker() -> None:
    """T6."""
    assert isinstance(AgenticLoop.turn_diff, TurnDiffSlot)
    loop = AgenticLoop(llm_client=MagicMock(), tool_executor=MagicMock())
    assert loop.turn_diff is None
    with pytest.raises(TypeError):
        loop.turn_diff = object()


# --- T7, T8: the hand-back --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("with_diff", [True, False], ids=["with-a-net-diff", "without"])
async def test_the_builder_hands_back_the_native_builds_net_diff(with_diff: bool) -> None:
    """T7: perceive, decide and act carry the harness's turn_diff as it is."""
    net = {"files": [], "text": "T"}
    harness_result = {"file_changes": [], "llm_output": "done", "metadata": {}, **({"turn_diff": net} if with_diff else {})}

    class _Harness:
        async def run_build(self, spec: Any, work_dir: str, **kwargs: Any) -> dict[str, Any]:
            return harness_result

    runtime = MagicMock(spec=ProbOSRuntime)
    runtime.config = SimpleNamespace(native_swe_harness=SimpleNamespace(enabled=True, eligibility_modify_only=False))
    runtime.native_builder_harness = _Harness()
    agent = BuilderAgent(agent_id="builder-0", llm_client=MagicMock(), runtime=runtime)
    obs = await agent.perceive(
        IntentMessage(intent="build_code", params={"title": "t", "description": "d", "force_native": True}),
    )
    decision = await agent.decide(obs)
    outcome = await agent.act(decision)
    assert decision["action"] == "transporter_complete"  # premise: the native branch answered
    if with_diff:
        assert decision["turn_diff"] is net and outcome["result"]["turn_diff"] is net
    else:
        assert "turn_diff" not in decision and "turn_diff" not in outcome["result"]


@pytest.mark.parametrize("with_diff", [True, False], ids=["with-a-net-diff", "without"])
async def test_the_build_generated_event_carries_the_net_diff(with_diff: bool) -> None:
    """T8."""
    net = {"files": [], "text": "T"}
    events: list[tuple[Any, dict[str, Any]]] = []

    async def broadcast(intent: Any) -> list[Any]:
        result = {
            "file_changes": [], "change_count": 0, "llm_output": "done", "builder_source": "native_harness",
            **({"turn_diff": net} if with_diff else {}),
        }
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    if with_diff:
        assert payload["turn_diff"] is net
    else:
        assert "turn_diff" not in payload


# --- T9, T10: the review prompt ---------------------------------------------------------------------------------------


async def test_the_review_prompt_carries_the_net_diff_and_is_unchanged_without_one() -> None:
    """T9."""
    changes = [{"path": "a.py", "mode": "create", "content": "x = 1\n"}]
    plain, empty, carried = _ReviewModel(), _ReviewModel(), _ReviewModel()
    reviewer = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent")
    await reviewer.review(changes, "t", plain)
    await reviewer.review(changes, "t", empty, turn_diff_text="")
    await reviewer.review(changes, "t", carried, turn_diff_text="NET-DIFF-TEXT")
    section = "## Net change on disk this turn\nNET-DIFF-TEXT\n\n"
    assert empty.requests[0].prompt == plain.requests[0].prompt
    assert "## Net change on disk this turn" not in plain.requests[0].prompt
    assert section in carried.requests[0].prompt
    assert carried.requests[0].prompt.replace(section, "") == plain.requests[0].prompt


async def test_the_review_prompt_bounds_the_net_diff() -> None:
    """T10."""
    model = _ReviewModel()
    text = "a" * (REVIEW_TURN_DIFF_MAX_CHARS + 5)
    await CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent").review([], "t", model, turn_diff_text=text)
    prompt = model.requests[0].prompt
    assert "a" * REVIEW_TURN_DIFF_MAX_CHARS + f"\n[cut at {REVIEW_TURN_DIFF_MAX_CHARS:,} characters]" in prompt
    assert "a" * (REVIEW_TURN_DIFF_MAX_CHARS + 1) not in prompt


# --- T11: apply_patch names its files ---------------------------------------------------------------------------------


def test_apply_patch_names_every_file_its_patch_names(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T11."""
    checkout = _checkout(tmp_path, monkeypatch)
    tool = ApplyPatchTool(SimpleNamespace())
    patch = "*** Begin Patch\n*** Update File: a.txt\n*** Move to: sub/b.txt\n@@\n-x\n+y\n*** Delete File: d.txt\n*** End Patch"
    expected = tuple(Path(os.path.abspath(checkout / name)) for name in ("a.txt", "sub/b.txt", "d.txt"))
    assert tool.effect_targets({"patch": patch}) == expected
    assert tool.effect_targets({"patch": 5}) == ()
    assert tool.effect_targets({"patch": "*** Add File: a\x00b\n"}) == ()


# --- T12 to T24: the tracker on its own ---------------------------------------------------------------------------------


def test_a_file_changed_and_changed_back_has_no_entry(tmp_path: Path) -> None:
    """T12."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"same\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"other\n")
    _write_turn(tracker, target, b"same\n")
    assert tracker.touched is True
    assert tracker.finish().files == ()


def test_a_change_no_successful_call_names_shows_hashes_only(tmp_path: Path) -> None:
    """T13."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"PARTIAL-WRITE\n", ok=False)
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"PARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


def test_a_call_of_another_tool_is_not_recorded(tmp_path: Path) -> None:
    """T14."""
    tracker = _tracker(tmp_path)
    assert tracker.note_call("read_file", {"path": str(tmp_path / "f.txt")}) is None
    assert tracker.touched is False and tracker.finish().files == ()


def test_a_call_whose_files_cannot_be_named_makes_the_diff_incomplete(tmp_path: Path) -> None:
    """T15."""
    def broken(tool_id: str, params: Any) -> tuple[Path, ...]:
        raise RuntimeError("no registry")

    tracker = TurnDiffTracker(targets_of=broken, read_policy=lambda: (lambda path: True), display_root=tmp_path)
    assert tracker.note_call("apply_patch", {"patch": "x"}) is None
    assert tracker.touched is True
    diff = tracker.finish()
    assert diff.complete is False
    assert diff.problems == ("the files of one apply_patch call could not be recorded; its changes may be missing",)


@pytest.mark.parametrize("case", ["refused-at-first-touch", "roots-change-before-the-end", "policy-cannot-be-composed"])
def test_a_path_the_read_policy_refuses_is_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T16: withheld at every point. The policy is composed again at the end, so a real ReadFloor whose read_roots
    change during the turn refuses the last read; where it refuses at the first touch, or cannot be composed, nothing
    is read. A refusal is not a problem; a policy that cannot be composed is."""
    checkout = _checkout(tmp_path, monkeypatch)
    runtime = _runtime(tmp_path, checkout)
    target = checkout / "f.txt"
    target.write_bytes(b"SECRET-BEFORE\n")
    reads: list[str] = []
    real = turn_diff_module._read_side

    def spy(path: str) -> Any:
        reads.append(path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", spy)
    if case == "policy-cannot-be-composed":
        def policy() -> Any:
            raise RuntimeError("no runtime")
    elif case == "refused-at-first-touch":
        def policy() -> Any:
            return lambda path: False
    else:
        def policy() -> Any:
            return ReadFloor(runtime).permits

        assert ReadFloor(runtime).permits(str(target)) is True  # premise: the policy admits it at the first touch

    tracker = TurnDiffTracker(
        targets_of=lambda tool_id, params: (Path(params["path"]),), read_policy=policy, display_root=checkout,
    )
    _write_turn(tracker, target, b"SECRET-AFTER\n")
    if case == "roots-change-before-the-end":
        runtime.config.security_infra.read_roots = [str(tmp_path / "elsewhere")]
        assert ReadFloor(runtime).permits(str(target)) is False  # premise: a policy composed now refuses it
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (WITHHELD_NOTE,), False),)
    assert "SECRET" not in json.dumps(diff.to_dict())
    assert reads == ([os.path.realpath(target)] if case == "roots-change-before-the-end" else [])
    assert diff.problems == ((POLICY_PROBLEM,) if case == "policy-cannot-be-composed" else ())


@pytest.mark.parametrize(("before", "after", "notes"), [
    pytest.param(b"a\r\nb\r\n", b"a\nb\n", ("line endings: crlf -> lf",), id="crlf-to-lf"),
    pytest.param(b"a\n", b"\xef\xbb\xbfa\n", ("a BOM was added",), id="bom-added"),
    pytest.param(b"a\nb\n", b"a\nb", ("the last line break was removed",), id="last-line-break-removed"),
    pytest.param(b"a\r\nb\nc\r\n", b"a\nb\r\nc\r\n", ("the bytes differ only in line endings",), id="mixed-lines"),
])
def test_endings_bom_and_last_line_break_are_notes_not_a_whole_file_change(
    tmp_path: Path, before: bytes, after: bytes, notes: tuple[str, ...],
) -> None:
    """T17."""
    target = tmp_path / "f.txt"
    target.write_bytes(before)
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, after)
    assert tracker.finish().files == (FileDiff("f.txt", "modified", _sha(before), _sha(after), "", notes, False),)


def test_a_file_that_is_not_utf8_shows_its_hashes_only(tmp_path: Path) -> None:
    """T18."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"ok\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"\xff\xfe\n")
    assert tracker.finish().files == (FileDiff(
        "f.txt", "modified", _sha(b"ok\n"), _sha(b"\xff\xfe\n"), "", ("not UTF-8 text, so only its hashes are shown",),
        False,
    ),)


def test_a_large_file_shows_its_hashes_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T19."""
    monkeypatch.setattr(turn_diff_module, "MAX_TEXT_BYTES", 4)
    target = tmp_path / "f.txt"
    target.write_bytes(b"0123456789\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"0123456789X\n")
    assert tracker.finish().files == (FileDiff(
        "f.txt", "modified", _sha(b"0123456789\n"), _sha(b"0123456789X\n"), "",
        ("larger than 4 bytes, so only its hashes are shown",), False,
    ),)


def test_a_long_diff_is_cut_at_a_line_boundary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T20."""
    monkeypatch.setattr(turn_diff_module, "MAX_FILE_DIFF_CHARS", 40)
    target = tmp_path / "x.txt"
    target.write_bytes(b"1\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"2\n")
    diff = tracker.finish()
    assert diff.files == (FileDiff(
        "x.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "--- a/x.txt\n+++ b/x.txt\n@@ -1 +1 @@\n-1",
        ("diff cut at 40 characters",), True,
    ),)
    assert diff.truncated is True


def test_past_the_turn_bound_a_file_shows_its_hashes_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T21: each diff is 41 characters; the second passes the bound of 60."""
    monkeypatch.setattr(turn_diff_module, "MAX_TOTAL_DIFF_CHARS", 60)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    assert tracker.finish().files == (
        FileDiff("a.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-1\n+2"),
        FileDiff(
            "b.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "",
            ("diff left out: the turn's 60-character bound was reached",), True,
        ),
    )


def test_past_the_path_bound_a_file_is_not_tracked_and_the_diff_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T22."""
    monkeypatch.setattr(turn_diff_module, "MAX_TRACKED_PATHS", 1)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    diff = tracker.finish()
    assert [entry.path for entry in diff.files] == ["a.txt"]
    assert diff.problems == ("more than 1 files were written this turn; the later ones are not tracked",)
    assert diff.complete is False


def test_entries_are_sorted_by_path_and_a_path_outside_the_work_directory_is_shown_whole(tmp_path: Path) -> None:
    """T23."""
    root = tmp_path / "work"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    paths = [root / "z.txt", root / "a.txt", outside]
    for path in paths:
        path.write_bytes(b"1\n")
    tracker = _tracker(root)
    for path in paths:
        _write_turn(tracker, path, b"2\n")
    shown = [entry.path for entry in tracker.finish().files]
    assert shown == sorted(shown)
    assert set(shown) == {"a.txt", "z.txt", Path(os.path.realpath(outside)).as_posix()}


def test_the_mask_applies_to_the_diff_text(tmp_path: Path) -> None:
    """T24. Round 4 (R4-1): the masker is a double of the seam's protocol; v3 passed a str-to-str callable."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"key=SECRET\nmode=a\n")
    tracker = _tracker(tmp_path, masker=_FakeMasker("SECRET", "<secret:k>"))
    _write_turn(tracker, target, b"key=SECRET\nmode=b\n")
    [entry] = tracker.finish().files
    assert entry.diff == "--- a/f.txt\n+++ b/f.txt\n@@ -1,2 +1,2 @@\n key=<secret:k>\n-mode=a\n+mode=b"


# --- T25 to T36: review round 1 -------------------------------------------------------------------------------------


def test_the_hand_back_fits_the_event_stream_with_long_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T25 (finding 1): 64 added files with 608-character relative paths, review round 1's probe shape. The reads are
    faked, so no file is created; the paths only pass through os.path.realpath."""
    folder = tmp_path
    for index in range(6):
        folder = folder / (str(index) + "x" * 98)
    targets = [folder / f"f{index:03d}.txt" for index in range(64)]
    end = {"reached": False}
    new = turn_diff_module._Side("present", _sha(b"new\n"), b"new\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: new if end["reached"] else turn_diff_module._ABSENT,
    )
    tracker = _tracker(tmp_path)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    relative = Path(os.path.realpath(targets[0])).relative_to(os.path.realpath(tmp_path)).as_posix()
    assert len(relative) == 608  # premise: the probe's path length
    end["reached"] = True
    diff = tracker.finish()
    net = diff.to_dict()
    assert diff.problems == () and len(net["files"]) == 64  # premise: every file was tracked
    detach_json_value(net)  # raises WireValueError on any string over the event stream's bounds
    assert _wire_bytes(net) <= turn_diff_module.MAX_HANDBACK_BYTES < MAX_FRAME_BYTES
    assert all(len(entry["path"]) == MAX_SHOWN_PATH_CHARS for entry in net["files"])
    assert all(entry["notes"] == ["path shortened from 608 characters"] for entry in net["files"])
    # Round 3 (R3-5, R3-6): a shortened path flags its entry, and the cut text ends with the coverage sentence, its room
    # reserved within the bound. v2 pinned unflagged entries and the marker as the last line: the two defects.
    assert all(entry["truncated"] is True for entry in net["files"])
    assert net["truncated"] is True and len(net["text"]) <= turn_diff_module.MAX_RENDER_CHARS
    assert net["text"].endswith(f"\n[text cut at {turn_diff_module.MAX_RENDER_CHARS:,} characters]\n{NOT_COVERED}")


def _three_changed_files(root: Path, *, masker: Any = None) -> TurnDiffTracker:
    root.mkdir()
    tracker = _tracker(root, masker=masker)
    for name in ("a.txt", "b.txt", "c.txt"):
        path = root / name
        path.write_bytes(b"".join(b"old-%d\n" % n for n in range(10)))
        _write_turn(tracker, path, b"".join(b"new-%d\n" % n for n in range(10)))
    return tracker


@pytest.mark.parametrize("case", ["text-first", "one-diff-over", "nothing-fits"])
def test_the_hand_back_fits_its_byte_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T26 (finding 1; round 2, R2-1): the rendered text goes first, then the last file's diff; with no diff left,
    files are left out as a problem."""
    full = _three_changed_files(tmp_path / "full").finish().to_dict()

    def text_left_out(bound: int) -> dict[str, Any]:
        # Round 3 (R3-6, rule 4): the left-out text ends with the coverage sentence; v2 pinned the marker alone, which
        # was the defect.
        return {
            **full, "truncated": True,
            "text": f"[text left out: the hand-back's {bound:,}-byte bound was reached]\n{NOT_COVERED}",
        }

    if case == "text-first":
        bound = _wire_bytes(full) - 1
    elif case == "one-diff-over":
        bound = _wire_bytes(text_left_out(9_999)) - 1
        assert 1_000 <= bound <= 9_999  # premise: the bound writes as many characters as 9,999 does
    else:
        bound = 1
    monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", bound)
    diff = _three_changed_files(tmp_path / "bounded").finish()
    net = diff.to_dict()
    if case == "text-first":
        assert net == text_left_out(bound)
    elif case == "one-diff-over":
        assert [entry["diff"] != "" for entry in net["files"]] == [True, True, False]
        assert net["files"][2]["notes"] == [f"diff left out: the hand-back's {bound:,}-byte bound was reached"]
        assert net["files"][2]["truncated"] is True and net["complete"] is True
        assert _wire_bytes(net) <= bound
    else:
        assert net["files"] == [] and net["complete"] is False
        assert net["problems"] == [f"3 changed file(s) left out: the hand-back's {bound:,}-byte bound was reached"]
        assert net["text"] == f"[text left out: the hand-back's {bound:,}-byte bound was reached]\n{NOT_COVERED}"


def test_every_string_handed_out_is_masked(tmp_path: Path) -> None:
    """T27 (finding 2): the real SecretMasker masks the path as well as the diff, in the dict and in the text."""
    masker = _real_masker(tmp_path)
    folder = tmp_path / f"cfg-{TOKEN}"
    folder.mkdir()
    target = folder / "a.txt"
    target.write_bytes(b"mode=a\n")
    tracker = _tracker(tmp_path, masker=masker)  # round 4 (R4-1): the real masker as it is, no adapter
    _write_turn(tracker, target, b"mode=b\n")
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == "cfg-<secret:github>/a.txt"
    assert entry.diff == (
        "--- a/cfg-<secret:github>/a.txt\n+++ b/cfg-<secret:github>/a.txt\n@@ -1 +1 @@\n-mode=a\n+mode=b"
    )
    assert TOKEN not in json.dumps(diff.to_dict()) and TOKEN not in diff.render()
    # v5 (R5-3, rule 2): the mask changed the shown path, so the entry is flagged and says why
    assert entry.truncated is True and entry.notes == (MASKED_PATH_NOTE,)


def test_a_path_of_another_type_is_named_as_the_tools_name_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T28 (finding 3): write_file and edit_file take str(path) (tools.py:1168, :1265), so the tracker does too."""
    registry = _runtime(tmp_path, _checkout(tmp_path, monkeypatch)).tool_registry
    for tool_id in ("write_file", "edit_file"):
        tool = registry.get_tool(tool_id)
        assert write_targets(registry, tool_id, {"path": 1332}) == (tool.resolve_effect_target("1332"),)
        assert write_targets(registry, tool_id, {"path": 0}) == ()


@pytest.mark.parametrize("order", ["success-then-failure", "failure-then-success"])
def test_a_file_a_failed_call_named_shows_hashes_only(tmp_path: Path, order: str) -> None:
    """T29 (finding 4): the bytes a failed call left stay, whatever succeeded around it."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    if order == "success-then-failure":
        _write_turn(tracker, target, b"good\n")
        _write_turn(tracker, target, b"good\nPARTIAL-WRITE\n", ok=False)
    else:
        _write_turn(tracker, target, b"PARTIAL-WRITE\n", ok=False)
        _write_turn(tracker, target, b"PARTIAL-WRITE\ngood\n")
    after = target.read_bytes()
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(after), "", (UNCOMMITTED_NOTE,), False),)
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


async def test_the_tracker_reads_and_compares_off_the_event_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T30 (finding 5): through the real harness, note_call and finish run on a thread other than the loop's."""
    checkout = _checkout(tmp_path, monkeypatch)
    (checkout / "a.txt").write_bytes(b"x\n")
    runtime = _runtime(tmp_path, checkout)
    loop_thread = threading.get_ident()
    seen: dict[str, int] = {}
    for name in ("note_call", "finish"):
        original = getattr(TurnDiffTracker, name)

        def wrapper(self: TurnDiffTracker, *args: Any, _name: str = name, _original: Any = original) -> Any:
            seen.setdefault(_name, threading.get_ident())
            return _original(self, *args)

        monkeypatch.setattr(TurnDiffTracker, name, wrapper)
    model = _Model([_call("edit_file", "c1", path=str(checkout / "a.txt"), old_text="x", new_text="y")], "done")
    result = await _build(runtime, model, checkout)
    assert result["turn_diff"]["files"][0]["status"] == "modified"  # premise: the tracker ran
    assert set(seen) == {"note_call", "finish"}
    assert loop_thread not in seen.values()


@pytest.mark.parametrize("case", ["lines-on-a-side", "lines-in-the-turn"])
def test_a_comparison_past_its_line_limit_shows_hashes_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T31 (finding 5): the work limit, per file and per turn, falls back to hashes."""
    tracker = _tracker(tmp_path)
    if case == "lines-on-a-side":
        monkeypatch.setattr(turn_diff_module, "MAX_DIFF_LINES", 2)
        (tmp_path / "a.txt").write_bytes(b"1\n2\n")
        _write_turn(tracker, tmp_path / "a.txt", b"1\n2\n3\n")
        assert tracker.finish().files == (FileDiff(
            "a.txt", "modified", _sha(b"1\n2\n"), _sha(b"1\n2\n3\n"), "",
            ("more than 2 lines on a side, so only its hashes are shown",), False,
        ),)
    else:
        monkeypatch.setattr(turn_diff_module, "MAX_TURN_DIFF_LINES", 5)
        (tmp_path / "a.txt").write_bytes(b"1\n2\n")
        _write_turn(tracker, tmp_path / "a.txt", b"1\n3\n")
        (tmp_path / "b.txt").write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / "b.txt", b"2\n")
        first, second = tracker.finish().files
        assert first.path == "a.txt" and first.diff
        assert second == FileDiff(
            "b.txt", "modified", _sha(b"1\n"), _sha(b"2\n"), "",
            ("the turn's 5-line comparison bound was reached, so only its hashes are shown",), False,
        )


def test_finish_drops_every_byte_it_read(tmp_path: Path) -> None:
    """T32 (finding 6)."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"BASELINE-ONLY-BYTES\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"after\n")
    assert any(b"BASELINE-ONLY-BYTES" in held for held in _held_bytes(tracker))  # premise: the walk sees them
    assert tracker.finish().files[0].status == "modified"
    assert not any(b"BASELINE-ONLY-BYTES" in held for held in _held_bytes(tracker))


@pytest.mark.parametrize(("before", "after", "note"), [
    pytest.param(None, b"x", "the added file has no last line break", id="added-without-a-last-line-break"),
    pytest.param(None, b"x\r\ny\r\n", "the added file has crlf line endings", id="added-crlf"),
    pytest.param(None, b"\xef\xbb\xbfx\n", "the added file starts with a BOM", id="added-bom"),
    pytest.param(b"a\r\n", None, "the deleted file has crlf line endings", id="deleted-crlf"),
])
def test_an_added_or_deleted_file_notes_what_its_lines_leave_out(
    tmp_path: Path, before: bytes | None, after: bytes | None, note: str,
) -> None:
    """T33 (finding 7)."""
    target = tmp_path / "f.txt"
    if before is not None:
        target.write_bytes(before)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(target)})
    if after is None:
        target.unlink()
    else:
        target.write_bytes(after)
    tracker.note_outcome(keys, ToolResult(output="ok"))
    [entry] = tracker.finish().files
    assert entry.status == ("added" if before is None else "deleted")
    assert entry.notes == (note,) and entry.diff


def test_a_result_that_cannot_be_read_makes_the_diff_incomplete(tmp_path: Path) -> None:
    """T34 (finding 9; round 2, R2-4): after a call that succeeded for the file, a result that cannot be read marks the
    file failed, so it shows hashes only, and the diff is incomplete."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    tracker = _tracker(tmp_path)
    _write_turn(tracker, target, b"good\n")  # the earlier success that would otherwise authorize text
    keys = tracker.note_call("write_file", {"path": str(target)})
    target.write_bytes(b"after\n")
    tracker.note_outcome(keys, object())
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"after\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert diff.problems == (OUTCOME_PROBLEM,) and diff.complete is False


def test_the_coverage_sentence_names_only_untracked_writers() -> None:
    """T35 (finding 11): a tracked file another writer also changed is in the diff, so only untracked writers are out."""
    assert NOT_COVERED == (
        "Files changed only by run_command or by another writer, and named by no write_file, edit_file or "
        "apply_patch call this turn, are not in this diff."
    )


def test_the_rendered_text_is_cut_at_its_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T36 (finding 1)."""
    monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 300)
    tracker = _tracker(tmp_path)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_bytes(b"1\n")
        _write_turn(tracker, tmp_path / name, b"2\n")
    diff = tracker.finish()
    net = diff.to_dict()
    marker = "\n[text cut at 300 characters]"
    # Round 3 (R3-6, rule 4): the coverage sentence ends the cut text and its room is reserved, so the whole text is
    # within the bound; v2 pinned the marker as the last line and allowed it past the bound, which was the defect.
    assert net["text"].endswith(f"{marker}\n{NOT_COVERED}") and len(net["text"]) <= 300
    assert net["truncated"] is True and diff.truncated is False  # the entries are whole; only the text was cut


# --- T37 to T44: review round 2 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("lines", [1_080, 1_110], ids=["room-for-the-entries", "no-room"])
async def test_the_build_generated_event_with_the_net_diff_passes_the_real_stream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, lines: int,
) -> None:
    """T37 (round 2, R2-1): a native build whose own fields (one file block of 3-byte characters, twice: file_changes
    and llm_output) leave little of the frame. The event with the fitted turn diff passes the real stream's ingress and
    its final frame at the largest timestamp and stream position; with no room, the event carries no key."""
    checkout = _checkout(tmp_path, monkeypatch)
    runtime = _runtime(tmp_path, checkout)
    content = (chr(0x754C) * 39 + "\n") * lines
    final = f"===FILE: locale.txt===\n{content}===END FILE==="
    model = _Model([_call("write_file", "w1", path=str(checkout / "locale.txt"), content=content)], final)
    result = await _build(runtime, model, checkout)
    assert result["metadata"]["tools_used"] == ["write_file"] and len(result["file_changes"]) == 1  # premise
    events: list[tuple[Any, dict[str, Any]]] = []

    async def broadcast(intent: Any) -> list[Any]:
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    control = {key: value for key, value in payload.items() if key != "turn_diff"}
    hub = WSEventStreamHub(SimpleNamespace())

    def ingress(data: dict[str, Any]) -> None:
        hub._prepare_ingress({"type": "build_generated", "timestamp": time.time(), "data": data})

    if lines == 1_110:
        assert "turn_diff" not in payload
        with pytest.raises(WireValueError, match="wire_json_too_large"):
            ingress(control)  # premise: the stream drops this event without the key as well
        return
    ingress(control)  # premise: the event without the key passes
    with pytest.raises(WireValueError, match="wire_json_too_large"):
        ingress({**control, "turn_diff": result["turn_diff"]})  # premise: unfitted, the key would drop the event
    ingress(payload)
    worst = _finalize_frame(
        event_type="build_generated", data=payload, timestamp=sys.float_info.max, generation="0" * 32,
        sequence=2**63 - 1,
    )
    assert build_router._stream_frame_bytes(payload) == worst.size_bytes <= MAX_FRAME_BYTES
    reason = f"the build_generated event's {MAX_FRAME_BYTES:,}-byte frame bound was reached"
    net = payload["turn_diff"]
    [entry] = net["files"]
    assert entry["path"] == "locale.txt"
    assert entry["after_sha256"] == result["turn_diff"]["files"][0]["after_sha256"]
    assert entry["diff"] == "" and entry["notes"][-1] == f"diff left out: {reason}"
    # Round 3 (R3-6, rule 4): the left-out text ends with the coverage sentence; v2 pinned the marker alone (the defect).
    assert net["text"] == f"[text left out: {reason}]\n{NOT_COVERED}"
    assert net["truncated"] is True and net["complete"] is True


@pytest.mark.parametrize("case", ["as-is", "shrunk-and-masked", "nothing-fits", "not-a-hand-back"])
def test_fit_handback_keeps_the_largest_form_that_fits(tmp_path: Path, case: str) -> None:
    """T38 (round 2, R2-1): the carrier's fit on its own: the hand-back itself when it fits; else the text, then the
    diffs from the last file, then files, every added sentence masked; None when nothing fits or for no hand-back."""
    handback = _three_changed_files(tmp_path / "w").finish().to_dict()
    reason = "the test's bound was reached"
    mask = _FakeMasker("bound", "<secret:k>")  # round 4 (R4-1): a double of the seam's protocol

    if case == "as-is":
        assert turn_diff_module.fit_handback(handback, _wire_bytes(handback), reason=reason, masker=mask) is handback
    elif case == "shrunk-and-masked":
        expected = {
            **handback,
            "truncated": True,
            # Round 3 (R3-6, rule 4): the coverage sentence ends the left-out text; v2 pinned the marker alone.
            "text": f"[text left out: the test's <secret:k> was reached]\n{NOT_COVERED}",
            "files": [
                {
                    **entry, "diff": "", "truncated": True,
                    "notes": entry["notes"] + ["diff left out: the test's <secret:k> was reached"],
                }
                for entry in handback["files"]
            ],
        }
        assert turn_diff_module.fit_handback(handback, _wire_bytes(expected), reason=reason, masker=mask) == expected
    elif case == "nothing-fits":
        assert turn_diff_module.fit_handback(handback, 1, reason=reason, masker=mask) is None
    else:
        assert turn_diff_module.fit_handback({"files": "x" * 100}, 10, reason=reason, masker=mask) is None


@pytest.mark.parametrize("case", ["hand-back-refused", "event-refused"])
async def test_a_turn_diff_the_stream_would_refuse_is_left_out(case: str) -> None:
    """T39 (round 2, R2-1): the key never makes the stream drop the event. A hand-back the stream's own measure refuses
    (a tuple is no JSON built-in) is left out; an event the stream refuses without the key gets no key, and is
    emitted as before S2."""
    events: list[tuple[Any, dict[str, Any]]] = []
    net = {"files": ("not", "a", "list")} if case == "hand-back-refused" else {"files": [], "text": "T"}

    async def broadcast(intent: Any) -> list[Any]:
        result = {
            "file_changes": [("a", "tuple")] if case == "event-refused" else [], "change_count": 0,
            "llm_output": "done", "builder_source": "native_harness", "turn_diff": net,
        }
        return [SimpleNamespace(success=True, result=result, error=None)]

    rt = SimpleNamespace(
        emit_event=lambda event, payload: events.append((event, payload)),
        intent_bus=SimpleNamespace(broadcast=broadcast, forwards_to_peers=False),
    )
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    assert "turn_diff" not in payload
    if case == "hand-back-refused":
        assert build_router._stream_frame_bytes(payload) is not None  # premise: the event itself passes
    else:
        assert build_router._stream_frame_bytes(payload) is None  # premise: the stream refuses it without the key


def test_two_shortened_paths_with_equal_contents_stay_apart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T40 (round 2, R2-2): two distinct 569-character paths that differ only in the middle a shortened path drops,
    with equal contents, keep distinct entries: each shortened path carries the start of its whole path's SHA-256.
    The reads are faked, as in T25, so no file is created."""
    targets = []
    for middle in ("middle-one", "middle-two"):
        folder = tmp_path
        for index in range(6):
            folder = folder / ((middle if index == 3 else str(index)) + "x" * 90)
        targets.append(folder / "same.txt")
    end = {"reached": False}
    same = turn_diff_module._Side("present", _sha(b"same\n"), b"same\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: same if end["reached"] else turn_diff_module._ABSENT,
    )
    tracker = _tracker(tmp_path)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    relatives = [
        Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix() for target in targets
    ]
    assert [len(relative) for relative in relatives] == [569, 569]  # premise: the probe's path length
    assert relatives[0][:116] == relatives[1][:116] and relatives[0][-116:] == relatives[1][-116:]  # premise
    expected = sorted(
        f"{relative[:116]}...[{hashlib.sha256(relative.encode('utf-8')).hexdigest()[:16]}]...{relative[-116:]}"
        for relative in relatives
    )
    first, second = tracker.finish().files
    assert [first.path, second.path] == expected and first.path != second.path
    assert len(first.path) == MAX_SHOWN_PATH_CHARS and first.after_sha256 == second.after_sha256  # equal contents
    assert first.notes == second.notes == ("path shortened from 569 characters",)


async def test_a_raised_call_after_a_success_shows_hashes_only(tmp_path: Path) -> None:
    """T41 (round 2, R2-3): through the real loop, a call whose invocation raises after leaving bytes marks the file
    failed, after an earlier call succeeded for it; the baseline stays the first touch and the loop goes on."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")

    class _Executor:
        def __init__(self) -> None:
            self.calls = 0

        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            self.calls += 1
            if self.calls == 1:
                target.write_bytes(b"good\n")
                return ToolResult(output="ok")
            target.write_bytes(b"good\nPARTIAL-WRITE\n")
            raise RuntimeError("refused after a partial write")

    model = _Model(
        [_call("write_file", "w1", path=str(target), content="good\n")],
        [_call("write_file", "w2", path=str(target), content="x")],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    tracker = _tracker(tmp_path)
    loop.turn_diff = tracker
    await loop.run(system_prompt="", user_message="", tools=offer("write_file"), context={"agent_id": "a"})
    assert not model.steps  # premise: the loop went on after the raise
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("f.txt", "modified", _sha(b"before\n"), _sha(b"good\nPARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
    )
    assert diff.complete is True and "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


async def test_a_worker_pool_that_refuses_the_job_fails_only_that_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T42 (round 2, R2-3 and R2-5): when the worker pool refuses the tracker's job, that call fails as an error the
    model sees and its tool never runs; a read_file call needs no worker and runs; the loop goes on."""
    invoked: list[str] = []

    class _Executor:
        async def invoke(self, *, tool_id: str, **kwargs: Any) -> ToolResult:
            invoked.append(tool_id)
            return ToolResult(output="ran")

    async def refused(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("cannot schedule new futures after shutdown")

    monkeypatch.setattr(asyncio, "to_thread", refused)
    model = _Model(
        [_call("write_file", "w1", path=str(tmp_path / "f.txt"), content="x")],
        [_call("read_file", "r1", path=str(tmp_path / "f.txt"))],
        "done",
    )
    loop = AgenticLoop(llm_client=model, tool_executor=_Executor())
    loop.turn_diff = _tracker(tmp_path)
    await loop.run(system_prompt="", user_message="", tools=offer("write_file", "read_file"), context={"agent_id": "a"})
    assert not model.steps and invoked == ["read_file"]


@pytest.mark.parametrize(("case", "word"), [
    pytest.param("unreadable-outcome", "hashes", id="hashes-only-note-and-problem"),
    pytest.param("unreadable-outcome", "Incomplete", id="text-frame"),
    pytest.param("unreadable-outcome", "run_command", id="coverage-sentence"),
    pytest.param("byte-bound", "bound", id="byte-bound-sentences"),
    pytest.param("short-path-and-cuts", "characters", id="path-and-cut-notes"),
])
def test_every_generated_sentence_is_masked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, word: str,
) -> None:
    """T43 (round 2, R2-6): a registered value that occurs in a sentence the tracker makes (a note, a problem, the
    coverage sentence, the text's frame, a bound's note, problem or marker) is masked wherever it is handed out."""
    tracker = _tracker(tmp_path, masker=_FakeMasker(word, "<secret:k>"))  # round 4: the seam's protocol
    if case == "unreadable-outcome":
        assert word in UNCOMMITTED_NOTE + OUTCOME_PROBLEM + NOT_COVERED + "Incomplete: "  # premise
        target = tmp_path / "f.txt"
        target.write_bytes(b"1\n")
        keys = tracker.note_call("write_file", {"path": str(target)})
        target.write_bytes(b"2\n")
        tracker.note_outcome(keys, object())  # UNCOMMITTED_NOTE, OUTCOME_PROBLEM and the "Incomplete:" line
    elif case == "byte-bound":
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", 1)  # every form of the fit adds a sentence
        for name in ("a.txt", "b.txt"):
            (tmp_path / name).write_bytes(b"1\n")
            _write_turn(tracker, tmp_path / name, b"2\n")
    else:
        monkeypatch.setattr(turn_diff_module, "MAX_SHOWN_PATH_CHARS", 30)
        monkeypatch.setattr(turn_diff_module, "MAX_FILE_DIFF_CHARS", 40)
        monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 60)
        folder = tmp_path / ("a" * 20)
        folder.mkdir()
        (folder / ("b" * 20 + ".txt")).write_bytes(b"1\n")
        _write_turn(tracker, folder / ("b" * 20 + ".txt"), b"2\n")
    diff = tracker.finish()
    net = diff.to_dict()
    assert "<secret:k>" in json.dumps(net)  # premise: the word occurred and was masked
    assert word not in json.dumps(net) and word not in diff.render()


@pytest.mark.parametrize(
    "case", ["every-string", "text-only", "fit-handback", "failed-outcome", "native-seam", "router-seam"],
)
async def test_a_failed_mask_withholds_each_string_and_makes_the_result_incomplete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T44 (round 2, R2-6; round 3, R3-7 and rule 1; round 4, R4-1 and section 2b of the contract): a masker that
    raises, and a masker that reports a failed pass (``MaskOutcome.failed``, the way the real SecretMasker fails), each
    give MASK_FAILED_TEXT for every string they could not judge, and the result is incomplete: on every string, on the
    text alone (inside _assembled), inside fit_handback's fit, and across the two real seams, the native build's
    construction of its tracker and the build_generated event's fit, with a real SecretMasker. Round 4 adds the last
    three cases: v3's raising double did not model the real masker's failure, and both adapters dropped its flag. The
    text's last line is the coverage sentence (rule 4). v6 (R6-2): the two seam cases take a real SecretMasker that
    fails on one string only (``_SelectiveMasker``), so the field that string becomes is decided by the seam's flag
    alone; v5's masker failed on every string, and its rendered text then failed on its own, which hid an adapter
    that drops the flag."""
    masker: Any = None
    if case == "native-seam":
        checkout = _checkout(tmp_path, monkeypatch)
        ls = os.linesep
        (checkout / "f.txt").write_bytes(f"ALPHA-OLD{ls}".encode())
        runtime = _runtime(tmp_path, checkout)
        target = _sha(f"ALPHA-OLD{ls}".encode())  # the before hash: a string only the tracker masks
        masker = _SelectiveMasker(tmp_path, target)
        assert masker.mask_text(target) == MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)  # premise
        assert masker.mask_text(MASKING_FAILED_TEXT).failed is False  # premise: its failure text passes cleanly
        assert MASKING_FAILED_TEXT != MASK_FAILED_TEXT  # premise: the two constants tell the seams apart
        masker.hits = 0
        model = _Model([_call("edit_file", "c1", path=str(checkout / "f.txt"), old_text="OLD", new_text="NEW")], "done")
        result = await _build(runtime, model, checkout, masker=masker)
        assert not model.steps and (checkout / "f.txt").read_bytes() == f"ALPHA-NEW{ls}".encode()  # premise
        assert masker.hits >= 1  # premise: the native seam handed the tracker this masker, and it met the target
        net = result["turn_diff"]
        [entry] = net["files"]
        assert entry["after_sha256"] == _sha(f"ALPHA-NEW{ls}".encode())  # premise: only the target failed
        assert entry["before_sha256"] == MASK_FAILED_TEXT  # only the seam's flag decides this (M90, M91)
        assert net["complete"] is False and MASK_PROBLEM in net["problems"]
        return
    if case == "router-seam":
        handback = _three_changed_files(tmp_path / "w").finish().to_dict()
        payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
        base = build_router._stream_frame_bytes(payload)
        assert base is not None  # premise

        def left_out(reason: str, files: list[dict[str, Any]]) -> dict[str, Any]:
            return {
                "files": files, "complete": False, "problems": [MASK_PROBLEM], "truncated": True,
                "not_covered": NOT_COVERED, "text": f"[text left out: {reason}]\n{NOT_COVERED}",
            }

        emptied = [dict(item) for item in handback["files"]]
        emptied[2] = {**emptied[2], "diff": "", "notes": [MASK_FAILED_TEXT], "truncated": True}
        sized = "the build_generated event's 9,999-byte frame bound was reached"  # as wide as the real reason
        frame = base + build_router._TURN_DIFF_KEY_BYTES + _wire_bytes(left_out(sized, emptied))
        assert 1_000 <= frame <= 9_999  # premise: the bound writes as many characters as 9,999 does
        reason = f"the build_generated event's {frame:,}-byte frame bound was reached"
        room = frame - base - build_router._TURN_DIFF_KEY_BYTES
        assert _wire_bytes(left_out(reason, emptied)) == room  # premise: the emptied form fits exactly
        assert _wire_bytes(left_out(reason, handback["files"])) > room  # premise: the text alone left out does not
        assert all(item["notes"] == [] for item in handback["files"])  # premise: no note before the fit
        masker = _SelectiveMasker(tmp_path, f"diff left out: {reason}")
        monkeypatch.setattr(ws_event_stream_module, "MAX_FRAME_BYTES", frame)
        routed = build_router._with_turn_diff({"turn_diff": handback}, _local_runtime(masker), payload)
        fitted = routed["turn_diff"]
        assert masker.hits >= 1  # premise: the fit asked the runtime's masker for the left-out note
        # non-vacuity: the fit reached the form that empties the last diff and adds its left-out note
        assert [item["diff"] != "" for item in fitted["files"]] == [True, True, False]
        assert len(fitted["files"][2]["notes"]) == 1
        assert fitted["files"][2]["notes"] == [MASK_FAILED_TEXT]  # only the seam's flag decides this (M90, M92)
        assert fitted["complete"] is False and fitted["problems"] == [MASK_PROBLEM]
        assert fitted == left_out(reason, emptied)
        return
    raising = _FakeMasker(raises=RuntimeError("masker down"))
    if case == "fit-handback":
        handback = _three_changed_files(tmp_path / "w").finish().to_dict()
        fitted = turn_diff_module.fit_handback(handback, _wire_bytes(handback) - 1, reason="r", masker=raising)
        assert fitted is not None  # premise: the left-out form fits
        # v5 (rule 1, R5-2): the left-out text is masked last with its sentence, and that mask raises too, so the
        # constants of a failed masking come back (v4 expected the hand-back's sentence after a masked part)
        assert fitted["text"] == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and fitted["not_covered"] == MASK_FAILED_TEXT
        assert fitted["complete"] is False and fitted["problems"] == [MASK_PROBLEM]
        return
    masker = {
        "every-string": raising,
        "text-only": _FakeMasker(raises=RuntimeError("masker down"), only="Net change on disk this turn"),
        "failed-outcome": _FakeMasker(fail=True),  # round 4: a failed pass, reported and not raised
    }[case]
    target = tmp_path / "f.txt"
    target.write_bytes(b"SECRET-OLD\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"SECRET-NEW\n")
    diff = tracker.finish()
    [entry] = diff.files
    if case == "text-only":
        assert entry.path == "f.txt" and "SECRET-NEW" in entry.diff  # premise: only the text's mask raised
        assert diff.render() == f"{MASK_FAILED_TEXT}\n{NOT_COVERED}"
    else:
        assert entry.path == MASK_FAILED_TEXT and entry.diff == MASK_FAILED_TEXT
        assert entry.before_sha256 == entry.after_sha256 == MASK_FAILED_TEXT  # v5 (rule 1): the hashes are masked too
        assert diff.render() == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and "SECRET" not in json.dumps(diff.to_dict())
    assert diff.complete is False and diff.problems == (MASK_PROBLEM,)


# --- T45 to T50: review round 3 (contract section 2a's five rules) ---------------------------------------------------

#: The step labels of turn_diff.py's ten ``_logged`` sites (contract section 2a, rule 1's census); T46 holds them so.
_LOG_LABELS = ("mask", "root", "targets", "record", "outcome", "policy", "policy check", "compare", "finish", "fit")


@pytest.mark.parametrize("label", _LOG_LABELS)
def test_a_failure_log_carries_no_registered_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, label: str,
) -> None:
    """T45 (round 3, R3-1; rule 1): every failure path of turn_diff.py raises an exception whose text names a file
    holding the registered value, as an OSError names its file. The step is logged with its label and the exception's
    type, and no record, its arguments, its exception info or the formatted log text holds the value."""
    secret_path = tmp_path / f"{TOKEN}.txt"
    secret_path.write_bytes(b"1\n")
    boom = PermissionError(13, "Permission denied", str(secret_path))
    assert TOKEN in str(boom)  # premise: the exception's text carries the value

    def raise_boom(*args: Any, **kwargs: Any) -> Any:
        raise boom

    class _Unreadable:
        @property
        def error(self) -> Any:
            raise boom

    masker: Any = _FakeMasker(TOKEN, "<secret:k>")  # round 4 (R4-1): a double of the seam's protocol
    targets_of: Any = lambda tool_id, params: (Path(params["path"]),)  # noqa: E731
    policy: Any = lambda: (lambda path: True)  # noqa: E731
    if label == "mask":
        masker = _FakeMasker(raises=boom)
    elif label == "targets":
        targets_of = raise_boom
    elif label == "record":
        monkeypatch.setattr(turn_diff_module, "_read_side", raise_boom)
    elif label == "policy":
        policy = raise_boom
    elif label == "policy check":
        policy = lambda: raise_boom  # noqa: E731
    elif label == "finish":
        monkeypatch.setattr(turn_diff_module, "_assembled", raise_boom)
    caplog.set_level(logging.WARNING, logger=turn_diff_module.__name__)
    if label == "fit":
        monkeypatch.setattr(turn_diff_module, "_from_dict", raise_boom)
        assert turn_diff_module.fit_handback({"files": []}, 1, reason="r") is None
    else:
        with monkeypatch.context() as scope:
            if label == "root":
                scope.setattr(os.path, "realpath", raise_boom)  # the constructor's step only
            tracker = TurnDiffTracker(targets_of=targets_of, read_policy=policy, display_root=tmp_path, masker=masker)
        keys = tracker.note_call("write_file", {"path": str(secret_path)})
        if label == "compare":
            monkeypatch.setattr(turn_diff_module, "_read_side", raise_boom)
        secret_path.write_bytes(b"2\n")
        if keys is not None:
            tracker.note_outcome(keys, _Unreadable() if label == "outcome" else ToolResult(output="ok"))
        tracker.finish()
    records = [record for record in caplog.records if record.name == turn_diff_module.__name__]
    expected = f"the turn diff's {label} step failed (PermissionError)"
    assert any(expected in record.getMessage() for record in records)  # premise: this step logged
    for record in records:
        assert record.exc_info is None and record.exc_text is None
        assert TOKEN not in record.getMessage() and TOKEN not in repr(record.args)
    assert TOKEN not in caplog.text


def _logger_calls(tree: ast.AST) -> list[ast.Call]:
    return [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name) and node.func.value.id == "logger"
    ]


def test_the_log_lines_the_slice_adds_carry_constants_only() -> None:
    """T46 (round 3, rule 1): the census of section 2a as a scan that also fails on the next site. turn_diff.py holds
    no exception info, one logger call (in _logged: a constant format, the label and the exception's type name), and
    every _logged call passes a string literal and the exception, with exactly T45's labels; the router's two new
    functions log constants only."""
    source = Path(turn_diff_module.__file__).read_text(encoding="utf-8")
    assert "exc_info" not in source
    tree = ast.parse(source)
    [logged] = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_logged"]
    [only] = _logger_calls(tree)
    assert any(node is only for node in ast.walk(logged))
    assert isinstance(only.args[0], ast.Constant) and not only.keywords
    assert [ast.unparse(arg) for arg in only.args[1:]] == ["operation", "type(exc).__name__"]
    sites = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_logged"
    ]
    assert all(
        isinstance(site.args[0], ast.Constant) and isinstance(site.args[0].value, str) and ast.unparse(site.args[1]) == "exc"
        for site in sites
    )
    assert sorted(site.args[0].value for site in sites) == sorted(_LOG_LABELS)
    for function in (build_router._stream_frame_bytes, build_router._with_turn_diff):
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        assert "exc_info" not in ast.unparse(tree)
        assert all(
            all(isinstance(arg, ast.Constant) for arg in call.args) and not call.keywords for call in _logger_calls(tree)
        )


def _long_relative_target(root: Path) -> tuple[Path, str]:
    """A file under six 91-character folders: its 560-character path relative to ``root``, as the tracker shows it."""
    folder = root
    for index in range(6):
        folder = folder / (str(index) + "x" * 90)
    target = folder / "same.txt"
    return target, Path(os.path.realpath(target)).relative_to(os.path.realpath(root)).as_posix()


def _fake_reads(monkeypatch: pytest.MonkeyPatch) -> dict[str, bool]:
    """Reads faked as in T25: absent at the first touch, ``same\\n`` once ``end["reached"]``; no file is created."""
    end = {"reached": False}
    same = turn_diff_module._Side("present", _sha(b"same\n"), b"same\n")
    monkeypatch.setattr(
        turn_diff_module, "_read_side", lambda path: same if end["reached"] else turn_diff_module._ABSENT,
    )
    return end


@pytest.mark.parametrize("case", ["shortened-beside-literal", "ordinal-taken"])
def test_every_shown_path_of_a_turn_is_unique(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    """T47 (round 3, R3-4; rule 2): a 560-character path beside a literal 256-character path whose name is the first
    one's shortened form gives two shown paths, both entries flagged; an ordinal never takes a path an entry shows."""
    if case == "ordinal-taken":
        entry = FileDiff("p.txt", "added", None, "0" * 64, "d")
        literal = FileDiff("p.txt [#2]", "added", None, "1" * 64, "d")
        found = turn_diff_module._unique((entry, entry, literal), turn_diff_module._Masking(None))
        assert [item.path for item in found] == ["p.txt", "p.txt [#3]", "p.txt [#2]"]
        assert [item.truncated for item in found] == [False, True, False]
        assert found[1].notes == (RENAMED_NOTE,)
        return
    long_target, relative = _long_relative_target(tmp_path)
    assert len(relative) == 560  # premise
    ident = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    shortened = f"{relative[:116]}...[{ident}]...{relative[-116:]}"
    literal_target = tmp_path / shortened
    shown = Path(os.path.realpath(literal_target)).relative_to(os.path.realpath(tmp_path)).as_posix()
    assert shown == shortened and len(shortened) == MAX_SHOWN_PATH_CHARS  # premise: a literal path names the short form
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path)
    for target in (long_target, literal_target):
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    first, second = diff.files
    assert (first.path, second.path) == (shortened, f"{shortened} [#2]")
    assert first.notes == ("path shortened from 560 characters",) and second.notes == (RENAMED_NOTE,)
    assert first.truncated is True and second.truncated is True and diff.to_dict()["truncated"] is True
    assert diff.complete is True


def test_a_shortened_path_alone_flags_its_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T48 (round 3, R3-5; rule 2): one long path and no other cut: the entry and the hand-back say truncated."""
    target, relative = _long_relative_target(tmp_path)
    assert len(relative) == 560  # premise
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    net = diff.to_dict()
    [entry] = net["files"]
    assert entry["notes"] == ["path shortened from 560 characters"] and entry["diff"]  # premise: only the path was cut
    assert "[text cut" not in net["text"] and "[text left out" not in net["text"]  # premise
    assert entry["truncated"] is True and net["truncated"] is True and diff.truncated is True


def test_a_target_that_cannot_be_recorded_keeps_the_other_targets_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T49 (round 3, R3-3; rule 3; v5, R5-1): an edit succeeds for a.txt; a failed patch names a target whose key
    cannot be computed, b.txt, whose first read fails, and a.txt: the patch still hands back b.txt's and a.txt's keys,
    so a.txt shows hashes only and b.txt is withheld as a tombstone. v5 rewrote the keys and the files: round 5's
    candidate handed back a.txt's key alone and kept no entry for b.txt (R5-1)."""
    a = tmp_path / "a.txt"
    a.write_bytes(b"before\n")
    b = tmp_path / "b.txt"
    b.write_bytes(b"b\n")
    keyless = object()  # os.path.realpath raises TypeError for it: its key cannot be computed
    real = turn_diff_module._read_side

    def contended(path: str) -> Any:
        if os.path.basename(path) == "b.txt":
            raise PermissionError(13, "The process cannot access the file", path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", contended)
    tracker = TurnDiffTracker(
        targets_of=lambda tool_id, params: tuple(Path(item) if isinstance(item, str) else item for item in params["paths"]),
        read_policy=lambda: (lambda path: True),
        display_root=tmp_path,
    )
    a_key, b_key = (os.path.normcase(os.path.realpath(path)) for path in (a, b))
    keys = tracker.note_call("edit_file", {"paths": [str(a)]})
    a.write_bytes(b"good\n")
    tracker.note_outcome(keys, ToolResult(output="ok"))
    patch_keys = tracker.note_call("apply_patch", {"paths": [keyless, str(b), str(a)]})
    assert patch_keys == (b_key, a_key)  # premise: every key that could be computed came back
    a.write_bytes(b"good\nPARTIAL-WRITE\n")
    tracker.note_outcome(patch_keys, ToolResult(error="apply_patch failed: the patch could not be applied"))
    assert tracker.note_call("apply_patch", {"paths": [keyless]}) is None  # no key could be computed
    assert tracker.note_call("apply_patch", {"paths": [str(b)]}) == (b_key,)  # the tombstone's key
    diff = tracker.finish()
    assert diff.files == (
        FileDiff("a.txt", "modified", _sha(b"before\n"), _sha(b"good\nPARTIAL-WRITE\n"), "", (UNCOMMITTED_NOTE,), False),
        FileDiff("b.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),
    )
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "PARTIAL-WRITE" not in json.dumps(diff.to_dict())


@pytest.mark.parametrize("case", ["whole", "cut", "text-left-out", "files-left-out", "fallback", "carrier-fit"])
def test_every_rendering_ends_with_the_masked_coverage_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T50 (round 3, R3-6; rule 4): every form of the text ends with the coverage sentence as the run's mask made it,
    and a form measured against a bound holds it within that bound."""
    mask = _FakeMasker("writer", "<secret:w>")  # round 4 (R4-1): a double of the seam's protocol
    covered = NOT_COVERED.replace("writer", "<secret:w>")
    assert covered != NOT_COVERED  # premise: the mask changes the sentence
    bound: int | None = None
    if case == "cut":
        monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", 300)
    elif case == "text-left-out":
        bound = _wire_bytes(_three_changed_files(tmp_path / "full", masker=mask).finish().to_dict()) - 1
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", bound)
    elif case == "files-left-out":
        monkeypatch.setattr(turn_diff_module, "MAX_HANDBACK_BYTES", 1)
    elif case == "fallback":
        def broken(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("assembly failed")

        monkeypatch.setattr(turn_diff_module, "_assembled", broken)
    net = _three_changed_files(tmp_path / "w", masker=mask).finish().to_dict()
    if case == "carrier-fit":
        bound = _wire_bytes(net) - 1
        net = turn_diff_module.fit_handback(net, bound, reason="the test's bound was reached", masker=mask)
        assert net is not None and net["truncated"] is True  # premise: a fitted form
    text = net["text"]
    assert text.endswith(f"\n{covered}") and net["not_covered"] == covered
    if bound is not None:
        assert _wire_bytes(net) <= bound
    if case == "whole":
        assert net["truncated"] is False
    elif case == "cut":
        assert "\n[text cut at 300 characters]\n" in text and len(text) <= 300
    elif case == "text-left-out":
        assert text.startswith("[text left out:") and all(entry["diff"] for entry in net["files"])
    elif case == "files-left-out":
        assert net["files"] == [] and net["complete"] is False
    elif case == "fallback":
        assert text == f"{BUILD_PROBLEM}\n{covered}" and net["problems"] == [BUILD_PROBLEM]


# --- T51: review round 4 (R4-2, the bounded read) -------------------------------------------------------------------


def test_a_file_that_grows_after_its_stat_is_hashed_whole_and_not_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T51 (round 4, R4-2): the size os.stat reports only chooses a fast path; the bytes actually read decide. A file
    another writer grew after the stat is read at most MAX_TEXT_BYTES + 1 bytes at a time, its bytes are not kept, its
    hash covers every byte, and finish shows hashes only."""
    monkeypatch.setattr(turn_diff_module, "MAX_TEXT_BYTES", 8)
    monkeypatch.setattr(turn_diff_module, "_CHUNK", 3)
    target = tmp_path / "grown.txt"
    target.write_bytes(b"1\n")
    tracker = _tracker(tmp_path)
    grown = b"x" * 39 + b"\n"
    _write_turn(tracker, target, grown)
    real_stat = os.stat

    def stale_stat(path: Any, *args: Any, **kwargs: Any) -> Any:
        info = real_stat(path, *args, **kwargs)
        if os.path.basename(os.fspath(path)) != "grown.txt":
            return info
        return SimpleNamespace(st_mode=info.st_mode, st_size=2)  # the size before the other writer grew it

    sizes: list[int] = []
    real_open = open

    class _Counted:
        """The module's ``open``: the real handle, every ``read`` size recorded."""

        def __init__(self, path: str, mode: str) -> None:
            self._handle = real_open(path, mode)

        def __enter__(self) -> _Counted:
            return self

        def __exit__(self, *exc: Any) -> None:
            self._handle.__exit__(*exc)

        def read(self, size: int = -1) -> bytes:
            sizes.append(size)
            return self._handle.read(size)

    monkeypatch.setattr(turn_diff_module.os, "stat", stale_stat)
    monkeypatch.setattr(turn_diff_module, "open", _Counted, raising=False)
    assert os.stat(str(target)).st_size == 2 < len(grown) == real_stat(target).st_size  # premise: the stat is stale
    side = turn_diff_module._read_side(str(target))
    assert side.data is None and side.sha256 == _sha(grown)
    assert sizes and all(0 < size <= 9 for size in sizes)  # premise: reads were counted; none is unbounded
    diff = tracker.finish()
    assert diff.files == (
        FileDiff(
            "grown.txt", "modified", _sha(b"1\n"), _sha(grown), "",
            ("larger than 8 bytes, so only its hashes are shown",), False,
        ),
    )
    assert diff.complete is True


# --- T52 to T62: review round 5 (contract section 2c: mask last, the tombstone, the census) --------------------------


def _refused_once(monkeypatch: pytest.MonkeyPatch, name: str) -> dict[str, int]:
    """v5: the first read of the file called ``name`` raises a sharing violation, as review round 5's real handle made
    it; every other read is real. The count of refusals left comes back."""
    real = turn_diff_module._read_side
    left = {"refusals": 1}

    def refused(path: str) -> Any:
        if os.path.basename(path) == name and left["refusals"]:
            left["refusals"] -= 1
            raise PermissionError(13, "The process cannot access the file", path)
        return real(path)

    monkeypatch.setattr(turn_diff_module, "_read_side", refused)
    return left


def test_a_file_whose_first_read_raised_stays_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T52 (v5, R5-1; rule 3): a file whose first read raised is a tombstone: its key comes back, its failed call is
    kept, a later call that reads it and succeeds does not replace it, and nothing of it is shown."""
    target = tmp_path / "f.txt"
    target.write_bytes(b"EARLY-TEXT\n")
    left = _refused_once(monkeypatch, "f.txt")
    tracker = _tracker(tmp_path)
    key = os.path.normcase(os.path.realpath(target))
    first = tracker.note_call("write_file", {"path": str(target)})
    assert first == (key,) and left["refusals"] == 0  # premise: the first read raised, and the key came back
    assert tracker._entries[key].baseline.kind == "unrecorded"
    tracker.note_outcome(first, ToolResult(error="write_file failed: the file is in use"))
    target.write_bytes(b"LATER-TEXT\n")
    later = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(later, ToolResult(output="ok"))
    entry = tracker._entries[key]
    assert later == (key,) and entry.baseline.kind == "unrecorded" and entry.failed is True  # not replaced
    diff = tracker.finish()
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "LATER-TEXT" not in json.dumps(diff.to_dict()) and "EARLY-TEXT" not in diff.render()


@pytest.mark.skipif(sys.platform != "win32", reason="a real Windows sharing violation")
def test_a_real_sharing_violation_on_the_first_read_leaves_a_tombstone(tmp_path: Path) -> None:
    """T53 (v5, R5-1): review round 5's probe on the tracker: a real handle opened without read sharing makes the real
    first read raise; once the handle is gone a later call reads the file and succeeds; the result is T52's."""
    assert sys.platform == "win32"  # the skip's premise, so a type checker reads the rest as Windows code
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    target = tmp_path / "f.txt"
    target.write_bytes(b"EARLY-TEXT\n")
    # GENERIC_WRITE, sharing write and delete but not read, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL (round 5's probe)
    handle = kernel.CreateFileW(str(target), 0x40000000, 0x2 | 0x4, None, 3, 0x80, None)
    assert handle != ctypes.c_void_p(-1).value  # premise: it opened
    held = True
    try:
        with pytest.raises(PermissionError):
            target.read_bytes()  # premise: the handle refuses reads
        tracker = _tracker(tmp_path)
        key = os.path.normcase(os.path.realpath(target))
        first = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(first, ToolResult(error="write_file failed: the file is in use"))
        assert kernel.CloseHandle(handle)
        held = False
        target.write_bytes(b"LATER-TEXT\n")
        later = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(later, ToolResult(output="ok"))
        assert first == later == (key,)
        diff = tracker.finish()
    finally:
        if held:
            kernel.CloseHandle(handle)
    assert diff.files == (FileDiff("f.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (RECORD_PROBLEM,) and diff.complete is False
    assert "LATER-TEXT" not in json.dumps(diff.to_dict())


def test_a_tombstone_counts_toward_the_path_bound(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T54 (v5, R5-1): with room for one file, a file whose first read raised takes it; a later file is not tracked."""
    monkeypatch.setattr(turn_diff_module, "MAX_TRACKED_PATHS", 1)
    a = tmp_path / "a.txt"
    a.write_bytes(b"a\n")
    b = tmp_path / "b.txt"
    b.write_bytes(b"b\n")
    _refused_once(monkeypatch, "a.txt")
    tracker = _tracker(tmp_path)
    assert tracker.note_call("write_file", {"path": str(a)}) == (os.path.normcase(os.path.realpath(a)),)  # premise
    _write_turn(tracker, b, b"B-LATER\n")
    diff = tracker.finish()
    assert diff.files == (FileDiff("a.txt", "withheld", None, None, "", (UNRECORDED_NOTE,), False),)
    assert diff.problems == (
        RECORD_PROBLEM, "more than 1 files were written this turn; the later ones are not tracked",
    )
    assert diff.complete is False and "B-LATER" not in json.dumps(diff.to_dict())


def test_a_numbered_path_is_masked_as_its_last_step(tmp_path: Path) -> None:
    """T55 (v5, R5-2; rule 2): two folders whose values share one name show one masked path; the second entry's
    numbered path is itself a registered value, so its last mask replaces it, through the real router and stream."""
    tokens = ("session-value-one-123", "session-value-two-456")
    masker, registry = _registered_masker(tmp_path, *(("shared", token) for token in tokens))
    composed = "cfg-<secret:shared>/f.txt [#2]"
    registry.register("composed", composed)
    assert masker.mask_text(composed).text == "<secret:composed>"  # premise: the built path is a value it knows
    tracker = _tracker(tmp_path, masker=masker)
    for token in tokens:
        target = tmp_path / f"cfg-{token}" / "f.txt"
        target.parent.mkdir()
        target.write_bytes(b"old\n")
        _write_turn(tracker, target, b"new\n")
    net = tracker.finish().to_dict()
    assert [entry["path"] for entry in net["files"]] == ["cfg-<secret:shared>/f.txt", "<secret:composed>"]
    payload = _streamed(net, masker)
    assert "<secret:composed>" in payload  # premise: the entry reached the frame
    assert composed not in payload and composed not in net["text"]
    assert not any(token in payload for token in tokens) and net["complete"] is True


def test_a_shortened_path_is_masked_again_after_the_cut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T56 (v5, R5-2): the shortened form of a 560-character path is a registered value the whole path does not hold;
    the mask after the cut replaces it, and it reaches neither the frame nor the text."""
    target, relative = _long_relative_target(tmp_path)
    shortened, _ = turn_diff_module._shortened(relative)
    masker, _ = _registered_masker(tmp_path, ("shortened", shortened))
    assert masker.mask_text(relative).text == relative  # premise: the whole path holds no value
    assert masker.mask_text(shortened).text == "<secret:shortened>"  # premise
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    net = tracker.finish().to_dict()
    [entry] = net["files"]
    assert entry["path"] == "<secret:shortened>" and entry["truncated"] is True
    assert entry["notes"] == ["path shortened from 560 characters", MASKED_PATH_NOTE]
    payload = _streamed(net, masker)
    assert shortened not in payload and shortened not in net["text"]


@pytest.mark.parametrize("case", ["path", "text"])
def test_a_value_across_a_cut_point_is_masked_before_the_cut(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T57 (v5, R5-2; rule 1): a string that is cut is masked before the cut as well as after it, so no head of a
    value the whole string held is handed out: the shown path, and the rendered text's body."""
    if case == "path":
        value = "s2-cut-value-0123456789abcdefghijklmnopq"
        assert len(value) == 40  # premise
        target = tmp_path / ("p" * 99) / (value + "y" * 50) / ("z" * 200) / "f.txt"
        relative = Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix()
        assert len(relative) == 397 and relative.index(value) == 100  # premise: the value spans the head's end
        masker, _ = _registered_masker(tmp_path, ("v", value))
        assert masker.mask_text(relative[:116]).text == relative[:116]  # premise: the head alone holds no value
        end = _fake_reads(monkeypatch)
        tracker = _tracker(tmp_path, masker=masker)
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
        end["reached"] = True
        diff = tracker.finish()
        assert value[:16] not in json.dumps(diff.to_dict()) and value[:16] not in diff.render()
        return
    masker, _ = _registered_masker(tmp_path, ("k", "change on disk"))
    bound = 15 + len("[text cut at 000 characters]") + 2 + len(NOT_COVERED)
    assert 100 <= bound <= 999  # premise: the marker's number has three digits
    monkeypatch.setattr(turn_diff_module, "MAX_RENDER_CHARS", bound)
    target = tmp_path / "f.txt"
    target.write_bytes(b"old\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"new\n")
    text = tracker.finish().render()
    assert f"\n[text cut at {bound} characters]\n" in text  # premise: the body was cut at 15 characters
    assert text.startswith("Net <secret:k> \n") and "change on d" not in text


def test_a_shortened_path_past_its_bound_after_the_last_mask_is_withheld(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T58 (v5, R5-2; rule 1): the shortening makes an 8-character value under a 64-character name; its last mask
    makes the path longer than MAX_SHOWN_PATH_CHARS, so the path is withheld and the result is incomplete."""
    target, relative = _long_relative_target(tmp_path)
    shortened, _ = turn_diff_module._shortened(relative)
    ident = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:16]
    value = f"...[{ident[:4]}"
    assert shortened.count(value) == 1 and value not in relative  # premise: only the shortening makes the value
    masker, _ = _registered_masker(tmp_path, ("L" * 64, value))
    assert masker.mask_text(relative).text == relative  # premise
    assert len(masker.mask_text(shortened).text) > MAX_SHOWN_PATH_CHARS  # premise: the last mask lengthens it
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    keys = tracker.note_call("write_file", {"path": str(target)})
    tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == MASK_FAILED_TEXT and entry.truncated is True
    assert MASK_PROBLEM in diff.problems and diff.complete is False
    assert shortened not in json.dumps(diff.to_dict()) and shortened not in diff.render()


class _CollapsingMasker:
    """v5 (T59): a masker of the protocol that turns every numbered path of ``p.txt`` into ``p.txt`` and counts them.
    Its plain-text replacement is synthetic; a real masker can collapse them too (v6, R6-3: review round 6 measured
    65 numbered paths masked to one string, and a 64-file turn reaching the end of the ordinal search with a working
    real masker), and that ends the same way, in ``_FAILED_PATHS`` and ``MASK_PROBLEM``."""

    def __init__(self) -> None:
        self.numbered = 0

    def mask_text(self, text: str) -> MaskOutcome:
        if text.startswith("p.txt [#"):
            self.numbered += 1
            return MaskOutcome("p.txt", frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


@pytest.mark.parametrize("case", ["equal-after-the-last-mask", "masked-ordinal-taken", "no-masked-ordinal-free"])
def test_shown_paths_are_unique_as_they_are_handed_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T59 (v5, R5-2; rule 2): uniqueness is tested on the masked paths, the ones handed out, and the search for a
    free ordinal is bounded."""
    entry = FileDiff("p.txt", "added", None, "0" * 64, "d")
    if case == "masked-ordinal-taken":
        masker, _ = _registered_masker(tmp_path, ("k", "p.txt [#2]"))
        assert masker.mask_text("p.txt [#2]").text == "<secret:k>"  # premise
        literal = FileDiff("<secret:k>", "added", None, "1" * 64, "d")
        masking = turn_diff_module._Masking(masker)
        found = turn_diff_module._unique((entry, entry, literal), masking)
        assert [item.path for item in found] == ["p.txt", "p.txt [#3]", "<secret:k>"] and masking.failed is False
        return
    if case == "no-masked-ordinal-free":
        collapsing = _CollapsingMasker()
        masking = turn_diff_module._Masking(collapsing)
        found = turn_diff_module._unique((entry, entry), masking)
        assert [item.path for item in found] == ["p.txt", turn_diff_module._FAILED_PATHS[0]]
        assert masking.failed is True and collapsing.numbered == turn_diff_module.MAX_TRACKED_PATHS + 1
        assert found[1].truncated is True and found[1].notes == (RENAMED_NOTE,)
        return
    targets = []
    for middle in ("middle-one", "middle-two"):
        folder = tmp_path
        for index in range(6):
            folder = folder / ((middle if index == 3 else str(index)) + "x" * 90)
        targets.append(folder / "same.txt")
    relatives = [
        Path(os.path.realpath(target)).relative_to(os.path.realpath(tmp_path)).as_posix() for target in targets
    ]
    marks = [f"...[{hashlib.sha256(relative.encode('utf-8')).hexdigest()[:16]}]..." for relative in relatives]
    masker, _ = _registered_masker(tmp_path, *(("mark", mark) for mark in marks))
    assert all(masker.mask_text(relative).text == relative for relative in relatives)  # premise
    shown = f"{relatives[0][:116]}<secret:mark>{relatives[0][-116:]}"
    end = _fake_reads(monkeypatch)
    tracker = _tracker(tmp_path, masker=masker)
    for target in targets:
        keys = tracker.note_call("write_file", {"path": str(target)})
        tracker.note_outcome(keys, ToolResult(output="ok"))
    end["reached"] = True
    first, second = tracker.finish().files
    assert (first.path, second.path) == (shown, f"{shown} [#2]")
    assert first.notes == ("path shortened from 569 characters", MASKED_PATH_NOTE)
    assert second.notes == ("path shortened from 569 characters", MASKED_PATH_NOTE, RENAMED_NOTE)
    assert first.truncated is True and second.truncated is True


def test_the_fallback_reports_its_own_failed_masking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T60 (v5, R5-4; rule 1): when the build of the diff raises and the fallback's own masking fails, the fallback's
    problems say so (MASK_PROBLEM), and its text and sentence are the constants of a failed masking."""
    masker = _failing_masker(tmp_path)
    assert masker.mask_text("a string that holds no registered value").failed is True  # premise
    ran: list[bool] = []

    def broken(*args: Any, **kwargs: Any) -> Any:
        ran.append(True)
        raise RuntimeError("assembly failed")

    monkeypatch.setattr(turn_diff_module, "_assembled", broken)
    net = _tracker(tmp_path, masker=masker).finish().to_dict()
    assert ran == [True]  # premise: the fallback ran
    assert net["problems"] == [MASK_FAILED_TEXT, MASK_PROBLEM] and net["complete"] is False
    assert net["text"] == f"{MASK_FAILED_TEXT}\n{MASK_FAILED_TEXT}" and net["not_covered"] == MASK_FAILED_TEXT


def test_a_path_the_mask_changed_flags_its_entry(tmp_path: Path) -> None:
    """T61 (v5, R5-3; rule 2): an entry whose shown path only the mask changed is flagged and says why, and the flag
    survives the carrier's fit."""
    masker, _ = _registered_masker(tmp_path, ("shared", "session-value-one-123"))
    target = tmp_path / "cfg-session-value-one-123" / "f.txt"
    target.parent.mkdir()
    target.write_bytes(b"old\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"new\n")
    net = tracker.finish().to_dict()
    [entry] = net["files"]
    assert entry["path"] == "cfg-<secret:shared>/f.txt" and entry["diff"]  # premise
    assert entry["notes"] == [MASKED_PATH_NOTE] and entry["truncated"] is True and net["truncated"] is True
    fitted = turn_diff_module.fit_handback(net, _wire_bytes(net) - 1, reason="r", masker=masker)
    assert fitted is not None and fitted["files"][0]["truncated"] is True


#: v5 (section 2c of the contract): the census's ``mask`` rows: id, the function around the call, its expression.
_MASK_SITES = (
    ("C24", "__call__", "self._masker.mask_text(text)"),
    ("C25", "__call__", "self._masker.mask_text(outcome.text)"),
    ("C28", "_unique", 'masking(f"{entry.path} [#{ordinal}]"'),
    ("C32", "_unique", "masking(RENAMED_NOTE)"),
    ("C35", "_rendered", "masking(joined"),
    ("C37", "_assembled", "masking(NOT_COVERED)  # the coverage sentence"),
    ("C43", "_assembled", 'masking("\\n".join(lines))'),
    ("C52", "_fit", 'masking(f"diff left out: {reason}")'),
    ("C55", "_fit", 'masking(f"{left_out} changed file(s) left out: {reason}")'),
    ("C64", "_bounded", 'masking(f"diff cut at {MAX_FILE_DIFF_CHARS:,} characters")'),
    ("C67", "_bounded", "masking(f\"diff left out: the turn's"),
    ("C72", "finish", "masking(BUILD_PROBLEM)"),
    ("C73", "finish", "masking(NOT_COVERED), masking)"),
    ("C76", "_finished", "masking(problem)"),
    ("C78", "compared", "self._masking(raw)"),
    ("C79", "compared", "self._masking(cut, MAX_SHOWN_PATH_CHARS)"),
    ("C81", "compared", "self._masking(before_sha256)"),
    ("C82", "compared", "self._masking(after_sha256)"),
    ("C83", "compared", "self._masking(note) for note in notes"),
    ("C85", "compared", "self._masking(diff)"),
)


def _masking_calls(source: str) -> dict[int, str]:
    """v5: the start offset of every masking call in ``source`` (a call of ``masking``, or of an attribute named
    ``_masking`` or ``mask_text``), with the name of the innermost function around it."""
    starts = [0]
    for line in source.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    found: dict[int, str] = {}

    def visit(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function
            if isinstance(child, ast.Call):
                func = child.func
                if (isinstance(func, ast.Name) and func.id == "masking") or (
                    isinstance(func, ast.Attribute) and func.attr in ("_masking", "mask_text")
                ):
                    found[starts[child.lineno - 1] + child.col_offset] = function
            visit(child, inner)

    visit(ast.parse(source), "<module>")
    return found


@pytest.mark.parametrize(
    "site", [*_MASK_SITES, ("all", "", ""), ("only-entry", "", "")],
    ids=[*(row[0] for row in _MASK_SITES), "all", "only-entry"],
)
def test_every_mask_row_of_the_census_is_a_masking_call(site: tuple[str, str, str]) -> None:
    """T62 (v5, rule 1, section 2c of the contract): each ``mask`` row's expression occurs once in turn_diff.py and
    starts a masking call inside the row's function; ``all``: the module's masking calls are exactly the listed ones,
    so a new one needs a row. v6 (R6-1, census rule 6): ``only-entry``: the masker itself is called only inside
    ``_Masking.__call__``, the one place that checks every mask settled."""
    source = Path(inspect.getfile(turn_diff_module)).read_text(encoding="utf-8")
    calls = _masking_calls(source)
    row, function, expression = site
    if row == "all":
        assert set(calls) == {source.index(item[2]) for item in _MASK_SITES}
        return
    if row == "only-entry":
        tree = ast.parse(source)
        [holder] = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "_Masking"]
        [entry] = [node for node in holder.body if isinstance(node, ast.FunctionDef) and node.name == "__call__"]
        inside = {id(node) for node in ast.walk(entry)}
        masker_calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "mask_text"
        ]
        assert len(masker_calls) == 2 and all(id(node) in inside for node in masker_calls)
        return
    assert source.count(expression) == 1
    assert calls.get(source.index(expression)) == function


# --- T63, T64: review round 6 (contract section 2d: every mask is checked settled) ---------------------------------


@pytest.mark.parametrize("field", ["before-hash", "after-hash", "diff", "note"])
def test_a_mask_one_more_pass_would_change_is_withheld(tmp_path: Path, field: str) -> None:
    """T63 (v6, R6-1; rule 1): every mask is checked settled. A successful pass of the real masker replaces a
    registered value with its placeholder, and the placeholder and the text after it make another registered value
    (review round 6's probe), which one more pass would replace. The field is withheld (MASK_FAILED_TEXT), the result
    is incomplete, and no registered value is in any string of the frame, through the real router, ingress and final
    frame. v5 checked only a built string's last mask, so these fields carried the built value."""
    before, after, ok = b"old\n", b"new\n", True
    if field in ("before-hash", "after-hash"):
        whole = _sha(before if field == "before-hash" else after)
        fragment, composed = whole[:8], "<secret:fragment>" + whole[8:]
    elif field == "diff":
        after = b"FRAGMENT-VALUE-1 tail\n"
        whole, fragment, composed = "+FRAGMENT-VALUE-1 tail", "FRAGMENT-VALUE-1", "<secret:fragment> tail"
    else:
        ok = False  # a failed call: the entry's one note is UNCOMMITTED_NOTE, and it has no diff
        whole, fragment, composed = UNCOMMITTED_NOTE, "naming this file", "call <secret:fragment> failed"
    masker, _ = _registered_masker(tmp_path, ("fragment", fragment), ("composed", composed))
    first = masker.mask_text(whole)
    assert not first.failed and composed in first.text  # premise: a successful pass builds the value
    again = masker.mask_text(first.text)
    assert not again.failed and again.text != first.text  # premise: one more pass would change it
    target = tmp_path / "f.txt"
    target.write_bytes(before)
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, after, ok=ok)
    net = tracker.finish().to_dict()
    frame = json.loads(_streamed(net, masker))
    received = frame["data"]["turn_diff"]
    [entry] = received["files"]
    if field == "note":
        assert entry["notes"] == [MASK_FAILED_TEXT] and entry["diff"] == ""
    else:
        name = {"before-hash": "before_sha256", "after-hash": "after_sha256", "diff": "diff"}[field]
        assert entry[name] == MASK_FAILED_TEXT
    assert received["complete"] is False and MASK_PROBLEM in received["problems"]
    leaves = _string_leaves(frame)
    assert received["text"] in leaves  # premise: the walk reaches the rendered text
    assert [leaf for leaf in leaves if fragment in leaf or composed in leaf] == []


class _SecondPassFails:
    """v6 (T64): a masker of the protocol whose pass over a string holding ``SECRET`` gives ``MASKED`` in its place,
    and whose pass over a string holding ``MASKED`` reports a failure and gives its input back unchanged: only the
    second pass's own flag says that the mask did not settle."""

    def mask_text(self, text: str) -> MaskOutcome:
        if "MASKED" in text:
            return MaskOutcome(text, frozenset(), True)
        if "SECRET" in text:
            return MaskOutcome(text.replace("SECRET", "MASKED"), frozenset({"k"}), False)
        return MaskOutcome(text, frozenset(), False)


def test_a_second_pass_the_masker_reports_failed_withholds_the_string(tmp_path: Path) -> None:
    """T64 (v6, R6-1; rule 1): the settled check also refuses a second pass the masker reports failed, though that
    pass gives its input back unchanged: the diff is withheld and the result is incomplete."""
    masker = _SecondPassFails()
    assert masker.mask_text(masker.mask_text("SECRET").text) == MaskOutcome("MASKED", frozenset(), True)  # premise
    target = tmp_path / "f.txt"
    target.write_bytes(b"SECRET-OLD\n")
    tracker = _tracker(tmp_path, masker=masker)
    _write_turn(tracker, target, b"SECRET-NEW\n")
    diff = tracker.finish()
    [entry] = diff.files
    assert entry.path == "f.txt" and entry.diff == MASK_FAILED_TEXT
    assert diff.complete is False and diff.problems == (MASK_PROBLEM,)
    net = json.dumps(diff.to_dict())
    assert "SECRET" not in net and "MASKED" not in net


# --- T65 to T67: review rounds 7 and 8 (contract section 2e: each non-empty string is in class A or K) ----------------

#: v7 (contract section 2e): class K, the exhaustive list of the non-empty texts that depend on no data and that the
#: module hands out unmasked: the same for every registry, file byte, path and exception (decision s2brake7, #1535).
_K_TEXTS = frozenset({
    MASK_FAILED_TEXT,
    MASK_PROBLEM,
    turn_diff_module._FAILED_RENDER,
    *turn_diff_module._FAILED_PATHS,
    "added",
    "deleted",
    "modified",
    "withheld",
})
#: v7 (T65): each collision profile: a value of at least the masker's 8-character floor that is part of a K text, and
#: that K text.
_COLLISIONS = {
    "could-not": ("could not", MASK_FAILED_TEXT),
    "withheld": ("withheld", "withheld"),
    "modified": ("modified", "modified"),
    "masked-it-is": ("masked; it is", MASK_PROBLEM),
}
#: v7 (T65): the statuses of ``_k_turn``'s seven entries, in the order of their shown paths.
_K_STATUSES = ["modified", "modified", "modified", "modified", "deleted", "added", "withheld"]


class _CountingMasker(SecretMasker):
    """v7 (T65): a real SecretMasker, its credential store empty and its real SecretRegistry (``registry``) holding
    each ``(name, value)`` of ``values``, that keeps every text it is asked to mask (``asked``), so a test can show
    that a path of the module ran, as T44's ``hits`` does."""

    def __init__(self, store_dir: Path, values: list[tuple[str, str]]) -> None:
        store_dir.mkdir(parents=True)
        (store_dir / "secrets.json").write_text("{}", encoding="utf-8")
        self.registry = SecretRegistry()
        for name, value in values:
            self.registry.register(name, value)
        super().__init__(
            credential_store=CredentialStore(store_path=store_dir / "secrets.json"),
            registry=self.registry,
            env_source=EnvSecretSource({}),
        )
        self.asked: list[str] = []

    def mask_text(self, text: str) -> MaskOutcome:
        self.asked.append(text)
        return super().mask_text(text)


def _leaves_at(value: Any, at: str = "$") -> list[tuple[str, str]]:
    """v7 (T65): every string value inside a JSON value with its place (``$.files[0].path``), in document order."""
    if isinstance(value, str):
        return [(at, value)]
    if isinstance(value, dict):
        return [leaf for key, child in value.items() for leaf in _leaves_at(child, f"{at}.{key}")]
    if isinstance(value, list):
        return [leaf for index, child in enumerate(value) for leaf in _leaves_at(child, f"{at}[{index}]")]
    return []


def _k_places(value: Any) -> dict[str, str]:
    """v7 (T65): the place and the text of every K text inside a hand-back."""
    return {at: leaf for at, leaf in _leaves_at(value) if leaf in _K_TEXTS}


def _k_masker(root: Path, fragment: str) -> _CountingMasker:
    """v7 (T65): the real masker of ``_k_turn``, built as review round 7's probes build theirs. ``fragment``, and
    ``composed``: the placeholder ``<secret:fragment>`` with the text after it on a.txt's added line, so the diff's own
    successful pass builds a registered value and its mask does not settle; ``cover`` and ``cover2``, the same for the
    coverage sentence; and under ``shared`` two path parts, one whole path and the 65 numbered forms of the path the
    two parts mask to, so each numbered form masks to a path already shown and the ordinal search runs to its end."""
    numbered = [f"cfg-<secret:shared>/f.txt [#{n}]" for n in range(2, turn_diff_module.MAX_TRACKED_PATHS + 3)]
    shared = ["session-value-000-ordinary", "session-value-001-ordinary", "direct-session-value.txt", *numbered]
    return _CountingMasker(root / "store", [
        ("fragment", fragment),
        ("composed", "<secret:fragment> tail"),
        ("cover", "Files changed only"),
        ("cover2", "<secret:cover> by run_command"),
        *(("shared", value) for value in shared),
    ])


def _k_turn(root: Path, masker: _CountingMasker, fragment: str) -> dict[str, Any]:
    """v7 (T65): the hand-back (``finish``) of one turn that reaches each place a K text is made. Seven files, in the
    order of their shown paths: ``direct-session-value.txt`` (masked whole), ``a.txt`` (its added line holds
    ``fragment``), two ``cfg-.../f.txt`` (masked to one shown path, so the second ends the ordinal search),
    ``d.txt`` deleted, ``n.txt`` added and ``w.txt``, which the read policy refuses."""
    cfg = [root / f"cfg-session-value-00{index}-ordinary" / "f.txt" for index in (0, 1)]
    changes: list[tuple[Path, bytes | None, bytes | None]] = [
        (root / "direct-session-value.txt", b"old\n", b"new\n"),
        (root / "a.txt", b"old\n", f"{fragment} tail\n".encode()),
        (cfg[0], b"old\n", b"new\n"),
        (cfg[1], b"old\n", b"new\n"),
        (root / "d.txt", b"old\n", None),
        (root / "n.txt", None, b"new\n"),
        (root / "w.txt", b"old\n", b"new\n"),
    ]
    tracker = _tracker(root, permits=lambda path: not path.endswith("w.txt"), masker=masker)
    for path, before, after in changes:
        path.parent.mkdir(parents=True, exist_ok=True)
        if before is not None:
            path.write_bytes(before)
        keys = tracker.note_call("write_file", {"path": str(path)})
        assert keys, path  # premise: the call's file is tracked
        if after is None:
            path.unlink()
        else:
            path.write_bytes(after)
        tracker.note_outcome(keys, ToolResult(output="ok"))
    return tracker.finish().to_dict()


@pytest.mark.parametrize("profile", list(_COLLISIONS))
def test_k_constants_are_registry_independent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, profile: str,
) -> None:
    """T65 (v7, R7-1; section 2e): every non-empty string the module hands out is in class A, built from private
    input, masked last and settled, holding no registered form; or in class K, the exhaustive list of texts that
    depend on no data. A registered value that is part of a K text leaves each K text as it is, at the place a
    registry that collides with none gives it: with a forced failed mask, the end of the ordinal search and, where the
    value is part of MASK_FAILED_TEXT, the fallback render; through finish, fit_handback, the router's fast path with
    the real ingress and final frame, and the router's own fit."""
    # The K texts stay unmasked by decision s2brake7 (#1535): they depend on no data, so they carry nothing of any
    # registered value, and masking one would reveal the value by its place in public text. Not a pinned defect.
    from probos.security.secret_masking import DEFAULT_FLOOR, secret_forms

    neutral = _k_masker(tmp_path / "neutral", "NEUTRAL-VALUE-1")
    assert [text for text in _K_TEXTS if neutral.mask_text(text).text != text] == []  # premise: no K text collides
    neutral_k = _k_places(_k_turn(tmp_path / "neutral", neutral, "NEUTRAL-VALUE-1"))
    # premise: the neutral turn reached each forced path (held on the first run, s2r8)
    assert neutral_k == {
        **{f"$.files[{index}].status": status for index, status in enumerate(_K_STATUSES)},
        "$.files[1].diff": MASK_FAILED_TEXT,
        "$.files[3].path": turn_diff_module._FAILED_PATHS[0],
        "$.problems[0]": MASK_PROBLEM,
        "$.not_covered": MASK_FAILED_TEXT,
    }
    fragment, collides = _COLLISIONS[profile]
    masker = _k_masker(tmp_path / "collision", fragment)
    assert len(fragment) >= DEFAULT_FLOOR and fragment in collides  # premise
    assert masker.mask_text(collides).text != collides  # premise: the registry really holds a part of this K text
    # v8 (R8-3): before the run, show that one more real pass changes each of the two strings whose masks must not
    # settle (a.txt's diff after its first pass, and the coverage sentence after its first pass); then empty the
    # masker's record, so that the checks after the run see only what the module asked.
    diff_seen = "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-old\n+<secret:fragment> tail"
    cover_seen = masker.mask_text(NOT_COVERED).text
    assert cover_seen.startswith("<secret:cover> by run_command"), cover_seen  # premise: cover is registered
    for seen in (diff_seen, cover_seen):
        again = masker.mask_text(seen)
        assert not again.failed and again.text != seen, seen  # premise: one more pass changes it (composed, cover2)
    masker.asked.clear()
    net = _k_turn(tmp_path / "collision", masker, fragment)
    numbered = {text for text in masker.asked if text.startswith("cfg-<secret:shared>/f.txt [#")}
    assert len(numbered) == turn_diff_module.MAX_TRACKED_PATHS + 1  # premise: the ordinal search ran to its end
    assert masker.asked.count(diff_seen) == 1  # premise: the module asked one more pass of a.txt's masked diff
    assert masker.asked.count(cover_seen) == 1  # premise: and of the masked coverage sentence
    places = _k_places(net)
    assert neutral_k.items() <= places.items()  # each K text as it is, where the neutral turn has it (M124, M125)
    added = {at: text for at, text in places.items() if at not in neutral_k}
    # premise: the fallback render ran exactly where the value is part of MASK_FAILED_TEXT (could-not, withheld)
    assert added == ({"$.text": turn_diff_module._FAILED_RENDER} if fragment in MASK_FAILED_TEXT else {})
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    frames: dict[str, Any] = {
        "finish": net,
        "fit_handback": turn_diff_module.fit_handback(
            net, _wire_bytes(net) - 1, reason="carrier room", masker=masker,
        ),
        "router-fast": json.loads(_streamed(net, masker))["data"]["turn_diff"],
    }
    base = build_router._stream_frame_bytes(payload)
    assert base is not None and frames["router-fast"] == net  # premise: the fast path handed the hand-back on
    monkeypatch.setattr(
        ws_event_stream_module, "MAX_FRAME_BYTES", base + build_router._TURN_DIFF_KEY_BYTES + _wire_bytes(net) - 1,
    )
    routed = build_router._with_turn_diff({"turn_diff": net}, _local_runtime(masker), payload)
    assert "turn_diff" in routed  # premise: the router's own fit kept the key
    frames["router-fit"] = routed["turn_diff"]
    forms = {form for _, value in masker.registry.values() for form in secret_forms(value)}
    short = fragment in MASK_FAILED_TEXT  # the text is _FAILED_RENDER here (the premise on ``added`` above)
    for lane, frame in frames.items():
        assert frame is not None and frame["complete"] is False, lane  # premise
        if lane in ("fit_handback", "router-fit"):
            assert _wire_bytes(frame) < _wire_bytes(net), lane  # premise: a smaller form, so the fit ran
        if short:
            assert frame["text"] == turn_diff_module._FAILED_RENDER, lane  # premise: each lane kept the fallback
        elif lane == "fit_handback":
            assert frame["text"].startswith("[text left out: carrier room]"), lane  # premise: the text left out
        elif lane == "router-fit":
            assert frame["text"].startswith("[text left out: the build_generated event's "), lane  # premise: same
        kept = _K_STATUSES
        if short and lane == "router-fit":
            # Measured by the s2r9 diagnostic: with the 79-character fallback text the router's own fit keeps the
            # text and leaves the last file (w.txt, withheld) out, saying so in a second problem; with a long text
            # it leaves the text out only. Either way each file that remains keeps its status word.
            kept = _K_STATUSES[:-1]
            assert len(frame["problems"]) == 2 and frame["problems"][1].startswith(
                "1 changed file(s) left out: the build_generated event's "
            ), lane  # premise: the fit left one file out and said so
        else:
            assert frame["problems"] == [MASK_PROBLEM], lane
        assert [item["status"] for item in frame["files"]] == kept, lane
        assert frame["problems"][0] == MASK_PROBLEM, lane
        for at, leaf in _leaves_at(frame):  # look here first if the run fails (router-fit, could-not or withheld)
            if leaf == "":
                continue  # outside the property: an empty string holds no character (v8, R8-1)
            if leaf in _K_TEXTS:
                continue  # class K
            again = masker.mask_text(leaf)  # class A: one more real pass leaves it as it is
            assert not again.failed and again.text == leaf, (lane, at)
            assert [form for form in forms if form in leaf] == [], (lane, at)  # and it holds no registered form


def test_status_word_survives_registered_value(tmp_path: Path) -> None:
    """T66 (v7, R7-1; contract section 2e): a status word is a K text. With ``modified`` registered, the entry's
    status is still ``modified`` and the result is complete, as with a registry that holds nothing; the path, the
    hashes, the diff and the rendered text are settled under one more real pass and hold no registered form, through
    the real router, ingress and final frame."""
    # The status words stay unmasked by decision s2brake7 (#1535): masking one would reveal the registered value by
    # its place in public text. Not a pinned defect. How the rendered text shows the word inside a sentence of the
    # module is the masker's own follow-up (AD-1337), so this test does not assert it.
    received: dict[str, dict[str, Any]] = {}
    masker: Any = None
    for lane, values in (("empty", ()), ("registered", (("word", "modified"),))):
        root = tmp_path / lane
        root.mkdir()
        masker, _ = _registered_masker(root, *values)
        target = root / "f.txt"
        target.write_bytes(b"old\n")
        tracker = _tracker(root, masker=masker)
        _write_turn(tracker, target, b"new\n")
        received[lane] = json.loads(_streamed(tracker.finish().to_dict(), masker))["data"]["turn_diff"]
    assert masker.mask_text("modified").text == "<secret:word>"  # premise: the registry really holds the status word
    registered, empty = received["registered"], received["empty"]
    [entry] = registered["files"]
    assert entry["status"] == "modified"  # a K text, handed out as it is (M124)
    assert entry["path"] == "f.txt" and entry["diff"] == "--- a/f.txt\n+++ b/f.txt\n@@ -1 +1 @@\n-old\n+new"
    assert (entry["before_sha256"], entry["after_sha256"]) == (_sha(b"old\n"), _sha(b"new\n"))
    assert registered["complete"] is empty["complete"] is True and registered["problems"] == empty["problems"] == []
    for leaf in (entry["path"], entry["before_sha256"], entry["after_sha256"], entry["diff"], registered["text"]):
        again = masker.mask_text(leaf)
        assert not again.failed and again.text == leaf and "modified" not in leaf


def test_empty_diff_is_outside_the_property(tmp_path: Path) -> None:
    """T67 (v8, R8-1; contract section 2e): the empty string is outside the property. An ordinary turn of four
    modified files, each diff 6,047 characters, under the unchanged bounds: the turn's 24,000-character bound
    leaves the last diff out, so d.txt's diff is the empty string, flagged and noted, and the result is complete. The
    empty string holds no character, so no registered value and no file byte can flow through it; every other string
    leaf is a K text, or is settled under one more real pass and holds no registered form."""
    # The empty diff a bound leaves is handed out as it is, by decision s2brake8 (#1535): it holds no character, and
    # _Masking returns an empty string at once, so a mask of it would change nothing. Not a pinned defect.
    from probos.security.secret_masking import secret_forms

    masker, registry = _registered_masker(tmp_path, ("word", "modified"))
    check = masker.mask_text("modified")
    assert not check.failed and check.text == "<secret:word>"  # premise (v9, R9-2): the registry holds the status word
    targets = [tmp_path / f"{letter}.txt" for letter in "abcd"]
    for letter, target in zip("abcd", targets):
        target.write_bytes(f"old-{letter * 3000}\n".encode())
    tracker = _tracker(tmp_path, masker=masker)
    for letter, target in zip("abcd", targets):
        _write_turn(tracker, target, f"new-{letter * 3000}\n".encode())
    net = tracker.finish().to_dict()
    # premises, each measured on the v7b candidate (s2r10): the turn's bound left d.txt's diff out, and only there
    assert [len(item["diff"]) for item in net["files"]] == [6047, 6047, 6047, 0]
    assert [item["status"] for item in net["files"]] == ["modified"] * 4
    leaves = _leaves_at(net)
    assert [at for at, leaf in leaves if leaf == ""] == ["$.files[3].diff"]  # the one empty leaf
    assert _k_places(net) == {f"$.files[{index}].status": "modified" for index in range(4)}  # the only K leaves
    others = [(at, leaf) for at, leaf in leaves if leaf and leaf not in _K_TEXTS]
    assert len(leaves) == 23 and len(others) == 18
    # the property
    assert net["files"][3]["truncated"] is True
    assert net["files"][3]["notes"] == ["diff left out: the turn's 24,000-character bound was reached"]
    assert net["complete"] is True and net["problems"] == []
    forms = {form for _, value in registry.values() for form in secret_forms(value)}
    assert "modified" in forms  # premise (v9, R9-2): the walk below checks the forms of the registered word
    for at, leaf in others:
        again = masker.mask_text(leaf)  # class A: one more real pass leaves it as it is
        assert not again.failed and again.text == leaf, at
        assert [form for form in forms if form in leaf] == [], at  # and it holds no registered form (by reading)


# --- T68, T69: review round 9 (contract section 2f: a bus that forwards to peers gets no turn diff) ---------------

_ORIGIN_ONLY = "ORIGIN-ONLY-TEST-VALUE-1"


def _local_runtime(masker: Any) -> SimpleNamespace:
    """v9 (R9-1): the runtime of a direct call of the router's ``_with_turn_diff``: its masker, and an intent bus that
    does not forward to peers, as a single-node runtime's bus answers (``IntentBus.forwards_to_peers``). The three
    direct calls above (``_streamed``, T44 router-seam, T65) take it."""
    return SimpleNamespace(secret_masker=masker, intent_bus=SimpleNamespace(forwards_to_peers=False))


@pytest.mark.parametrize("local", ["fails", "succeeds"])
async def test_a_bus_that_forwards_to_peers_gets_no_turn_diff(tmp_path: Path, local: str) -> None:
    """T68 (v9, R9-1; contract section 2f, property (e)): a real IntentBus with a federation handler wired, whose
    handler hands back a peer's native-build result; its turn diff was made under the peer's masker and holds a value
    only the origin has registered. With the local builder failing the router selects the peer's result, with it
    succeeding the local one; either way the build_generated event carries no turn diff and is otherwise the event
    the router builds for that result (the trade-off: a federation-wired runtime gets no turn diff until #2238)."""
    # The key is left out by decision s2brake9 (#1535), for a local build as well: a result carries no provenance
    # the router can read (IntentResult has no origin field; #2238). Not a pinned defect.
    from probos.mesh.intent import IntentBus
    from probos.mesh.signal import SignalManager
    from probos.types import IntentResult

    origin, peer = tmp_path / "origin", tmp_path / "peer"
    origin.mkdir()
    peer.mkdir()
    origin_masker, _ = _registered_masker(origin, ("origin", _ORIGIN_ONLY))
    peer_masker, _ = _registered_masker(peer)
    assert origin_masker.mask_text(_ORIGIN_ONLY).text == "<secret:origin>"  # premise: the origin masks the value
    assert peer_masker.mask_text(_ORIGIN_ONLY).text == _ORIGIN_ONLY  # premise: the peer's masker leaves it
    hand_backs: dict[str, dict[str, Any]] = {}
    sides = (("peer", peer, peer_masker, _ORIGIN_ONLY), ("local", origin, origin_masker, "new"))
    for side, root, masker, line in sides:
        target = root / "f.txt"
        target.write_bytes(b"old\n")
        tracker = _tracker(root, masker=masker)
        _write_turn(tracker, target, f"{line}\n".encode())
        hand_backs[side] = tracker.finish().to_dict()
    assert _ORIGIN_ONLY in hand_backs["peer"]["files"][0]["diff"]  # premise: the peer's hand-back holds the value
    results = {
        side: {
            "file_changes": [], "change_count": 0, "llm_output": side, "builder_source": "native_harness",
            "turn_diff": hand_back,
        }
        for side, hand_back in hand_backs.items()
    }
    asked: list[str] = []

    async def local_builder(intent: IntentMessage) -> IntentResult:
        asked.append("local")
        if local == "fails":
            return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=False, error="no file blocks")
        return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=True, result=results["local"])

    async def forward(intent: IntentMessage) -> list[IntentResult]:
        asked.append("peer")
        return [IntentResult(intent_id=intent.id, agent_id="peer-builder", success=True, result=results["peer"])]

    bus = IntentBus(SignalManager())
    bus.subscribe("origin-builder", local_builder, ["build_code"])
    bus.set_federation_handler(forward)
    assert bus.forwards_to_peers is True  # premise: the bus really forwards to peers
    events: list[tuple[Any, dict[str, Any]]] = []
    rt = SimpleNamespace(secret_masker=origin_masker, intent_bus=bus)
    rt.emit_event = lambda event, payload: events.append((event, payload))
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", rt)
    assert asked == ["local", "peer"]  # premise: the broadcast ran the local builder, then the federation handler
    [payload] = [payload for event, payload in events if event == EventType.BUILD_GENERATED]
    chosen = results["peer" if local == "fails" else "local"]
    assert payload["llm_output"] == chosen["llm_output"]  # premise: the router selected this result
    rest = {key: value for key, value in payload.items() if key != "turn_diff"}
    control = build_router._with_turn_diff(chosen, _local_runtime(origin_masker), rest)
    assert control["turn_diff"] == chosen["turn_diff"]  # premise: on a bus that does not forward, the key is kept
    assert "turn_diff" not in payload  # the gate (M126)
    assert payload == {
        "build_id": "build-1", "title": "t", "description": "d", "ad_number": 0, "file_changes": [],
        "change_count": 0, "llm_output": chosen["llm_output"], "builder_source": "native_harness",
        "message": f"Generated 0 file(s) for 't' {chr(0x2014)} review and approve to apply.",
    }


@pytest.mark.parametrize(
    "answer", [None, 0, "", 1, False], ids=["none", "zero", "empty-text", "one", "false-control"],
)
def test_the_gate_keeps_the_key_only_for_a_bus_that_answers_false(answer: Any) -> None:
    """T69 (v9, R9-1; contract section 2f): the router keeps the turn diff only when the bus's ``forwards_to_peers``
    is the value False; any other answer, falsy or not, leaves the key out."""
    net = {"files": [], "text": "T"}
    payload: dict[str, Any] = {"build_id": "b1", "title": "t", "file_changes": [], "message": "Generated"}
    rt = SimpleNamespace(secret_masker=None, intent_bus=SimpleNamespace(forwards_to_peers=answer))
    routed = build_router._with_turn_diff({"turn_diff": net}, rt, payload)
    if answer is False:
        assert routed["turn_diff"] is net  # the control: a bus that answers False keeps the key
    else:
        assert routed is payload and "turn_diff" not in routed  # M126; M127 for none, zero and empty-text


@pytest.mark.parametrize("case", [
    "stand-in",
    pytest.param("real", marks=pytest.mark.skipif(os.name != "posix", reason="only POSIX rejects a NUL character")),
])
def test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """T70 (v10, CI-1, the checks of #2225, 2026-12-23): ``os.path.realpath`` raises ``ValueError`` for a NUL character
    on POSIX and not on Windows (``ntpath`` catches it since CPython 3.12). The ``stand-in`` case makes it raise as
    POSIX does, on every platform (the red-before proof on Windows); the ``real`` case runs on POSIX only, where the
    real function raises. A work directory it rejects is logged by step label and exception type only and
    dropped: nothing leaves the constructor (``run_build`` builds the tracker for any ``work_dir``; test_ad1200's
    ``bad\\x00path`` case), the turn is tracked as usual, and its path is shown whole."""
    real = os.path.realpath
    if case == "stand-in":
        def posix_like(path: Any, *args: Any, **kwargs: Any) -> str:
            if "\x00" in os.fspath(path):
                raise ValueError("lstat: embedded null character in path")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(os.path, "realpath", posix_like)
    root = Path("bad\x00path")
    with pytest.raises(ValueError):  # premise: the function raises here, as POSIX does
        os.path.realpath(root)
    target = tmp_path / "f.txt"
    target.write_bytes(b"before\n")
    with caplog.at_level(logging.WARNING, logger=turn_diff_module.logger.name):
        tracker = _tracker(root)
    assert caplog.messages == ["AD-1332 S2: the turn diff's root step failed (ValueError)"]
    _write_turn(tracker, target, b"after\n")
    diff = tracker.finish()
    assert diff.complete is True and diff.problems == ()
    assert [(item.path, item.status) for item in diff.files] == [(Path(real(target)).as_posix(), "modified")]


@pytest.mark.parametrize("case", [
    "stand-in",
    pytest.param("real", marks=pytest.mark.skipif(os.name != "posix", reason="Windows reports such a path as absent")),
])
def test_a_path_under_a_regular_file_is_absent_on_every_platform(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """T71 (v10, CI-2): ``os.stat`` of a path whose parent is a regular file raises ``NotADirectoryError`` on POSIX and
    ``FileNotFoundError`` on Windows. The ``stand-in`` case makes ``os.stat`` raise the POSIX error for the target on
    every platform (the red-before proof on Windows); the ``real`` case runs on POSIX only. A failed write to such a
    path leaves no entry and no problem: absent on both reads, as on Windows."""
    parent = tmp_path / "f"
    parent.write_bytes(b"x")
    child = parent / "child"
    shown = os.path.realpath(child)  # the path the tracker reads: its key's path
    if case == "stand-in":
        real_stat = os.stat

        def posix_like(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
            if os.path.normcase(os.fspath(path)) == os.path.normcase(shown):
                raise NotADirectoryError(20, "Not a directory", shown)
            return real_stat(path, *args, **kwargs)

        monkeypatch.setattr(os, "stat", posix_like)
    with pytest.raises(NotADirectoryError):  # premise: the stat raises here, as POSIX does
        os.stat(shown)
    tracker = _tracker(tmp_path)
    keys = tracker.note_call("write_file", {"path": str(child)})
    assert keys is not None  # premise: the target was recorded (a tombstone would still give its key)
    tracker.note_outcome(keys, ToolResult(error="write_file failed: Not a directory"))
    diff = tracker.finish()
    assert diff.files == () and diff.problems == () and diff.complete is True
```

### Q-K1: `PROGRESS.md` (top insertion; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1332 (YYYY-MM-DD), #1535 -- slice S2: the native build's per-turn net diff, from its write_file, edit_file and apply_patch calls, reaches the hand-back; the review prompt can take it.**
- **Change.** New `cognitive/swe_harness/turn_diff.py`: a tracker armed on the loop through `AgenticLoop.turn_diff` (a data descriptor; the loop gains no method) records the bytes of each file a write call names before its first call and compares them with the disk when the run ends, both in a worker thread with line limits: one entry per changed file with its status, before and after SHA-256, a unified diff over lines without their endings, and notes for endings, BOM and the last line break on either side; bounded per file, per turn, in files, in path length (a shortened path keeps the start of its SHA-256), in rendered text and in serialized bytes, with every cut flagged; the build_generated event fits it into the room its own fields leave of the HXI event stream's frame, measured on the actual event (the text first, then diffs, then files), so the key never makes the stream drop the event. A file is read only where read_file's read policy, composed again for each phase, admits it (otherwise the entry is withheld, with no hash); text is shown only for a file a call succeeded for and no call failed for, a raised call and an unreadable result counting as failed; every string built from private input and handed out, the generated sentences and the hashes among them, ends with a masking step with the run's secret masker, every mask being kept only when one more pass leaves it unchanged, and a string built from masked parts (a shortened or numbered path, the rendered text) being masked again last and kept within its bound; every other non-empty string handed out is one of an exhaustive list of texts that depend on no data (the failure texts and the four status words) and is never masked, since masking one would reveal a value by its place in public text, and an empty diff (one a bound left out, or that of a file shown without text) holds no character and is handed out as it is; only a call of a tracked tool reaches the worker thread; the recorded bytes are dropped when the comparison ends. `run_build` returns it as `turn_diff` when the turn called one of the three tools; the builder agent and the build_generated event hand it back; `CodeReviewAgent.review` takes it as an optional `turn_diff_text`. `ApplyPatchTool.effect_targets` names a patch's files. A failure is logged with a constant step label and the exception's type name only, never a path or an exception's text; the tracker and the event's fit take the run's masker with its own protocol, so a masking pass that fails, whether the masker reports it or raises, makes the diff incomplete; every shown path of a turn is unique as it is handed out, and an entry whose shown path differs from its relative path, a change the mask made included, is flagged; each target of a call is recorded on its own, and a file whose first read raised stays tracked and withheld; every rendering ends with the coverage sentence, and the fallback of a failed build reports its own failed masking; a file is read at most 1 MiB and one byte at once, so one that grows after its size was taken is hashed whole and not kept. The build_generated event carries the turn diff only on a runtime whose intent bus does not forward to peers: with federation wired the selected result may be a peer's, made under the peer's masker, so a federation-wired runtime gets no turn diff in that event, a local build's included, until the federation ingress gives a result its provenance (#2238); single-node behaviour, the default, is unchanged. The tracker never raises on a POSIX path either: a work directory whose real path cannot be found (on POSIX, one holding a NUL character, which Windows accepts) is logged by its step label and dropped, so paths are shown whole, and a target under a regular file reads as absent on both platforms. 71 new test functions (151 cases; on Windows the two that run only on POSIX are skipped) in `tests/test_ad1332_s2_turn_net_diff.py`; 130 mutants; a review of the whole candidate and of each repair after it, and the Linux CI as the POSIX evidence. Contract `prompts/ad-1332-s2-turn-net-diff.md`; decisions in `DECISIONS.md`.
- **Acceptance line 5 of #1535.** This slice meets its hand-back half and gives its review half an API. The review-brief half is not met: no production call passes `turn_diff_text`, because the one review call runs only after the build approval route, which does not run builds today; it is a named item on #1535 for the build lane (AD-1336 child 5).
- **Not in this slice.** Files changed only by run_command or another writer and named by no tracked call; the provenance of a federated build result at the federation ingress (#2238); the episode record; moving a large diff out of line; a display of the diff in the HXI; strict-broker support for a patch's targets.

```

### Q-K2: `DECISIONS.md` (append after the S1 entry; commit C2)

SEARCH:
```markdown
- **Strict broker.** `_ApplyPatchEffectAdapter` classes the call `filesystem`, not idempotent, not retried, and refuses it at prepare until strict support for a patch's many targets is built. Its reason code is a never-ran refusal for the fault detectors.
```
REPLACE:
```markdown
- **Strict broker.** `_ApplyPatchEffectAdapter` classes the call `filesystem`, not idempotent, not retried, and refuses it at prepare until strict support for a patch's many targets is built. Its reason code is a never-ran refusal for the fault detectors.

## AD-1332 (YYYY-MM-DD), #1535 -- the per-turn net diff of the native build (slice S2)

**Decision.** A turn is one `AgenticLoop.run` of the native build. A tracker on the loop records each file a `write_file`, `edit_file` or `apply_patch` call names before the call runs and compares it with the disk when the run ends; it reads the disk because two of the three tools report no change of their own. Contract: `prompts/ad-1332-s2-turn-net-diff.md`.
- **Content.** A file is read only where read_file's read policy admits it, composed again for each phase and asked at both reads; a path it refuses is listed as withheld, with no content and no hash, and a policy that cannot be composed or asked withholds the path and marks the diff incomplete. Text is shown only for a file a call succeeded for and no call failed for, since each tool succeeds only after its write rules let the path through and a failed call's bytes stay whatever succeeded around it; any other change shows its two hashes. The masking property is one of provenance: every string built from private input and handed out (paths, diffs, notes, problems, the coverage sentence, text, and every sentence a bound or a fit adds; the hashes too) ends with a masking step with the run's secret masker, and every other non-empty string handed out is one of an exhaustive list of texts that depend on no data (the failure texts and the four status words), never masked, since masking one would reveal a registered value by its place in public text; the empty string (the diff a bound left out, or that of a file shown without text) holds no character and is outside the property, handed out as it is. For the first kind: the string is built first and masked last, a string that is cut is masked before the cut as well, and one built from masked parts (a shortened or numbered path, the rendered text) is masked again and kept only within its bound; every mask is kept only when one more pass of the masker leaves it unchanged, since a successful pass can itself build a value next to the placeholder it wrote; the one exemption is the head of a diff that was masked whole. The masker is taken with its own protocol so that no caller turns its answer into a plain string; a masking pass that fails, whether the masker reports it or raises, withholds the string and marks the diff incomplete; no log line carries a path, file content or an exception's text (a constant step label and the exception's type name only), and the recorded bytes are dropped when the comparison ends.
- **Form.** One entry per changed file, sorted by shown path: status, SHA-256 before and after, a unified diff over lines compared without their endings (a CRLF file shows only its changed lines), notes for endings, BOM and the last line break, on added and deleted files too. Not UTF-8, over 1 MiB as read (the size the file system reported only chooses a fast path, so a file that grows meanwhile is hashed whole and not kept) or over 10,000 lines a side, or past 40,000 lines compared in the turn: hashes only. Bounds: 64 files, 8,000 characters a file, 24,000 a turn, 256 characters a shown path (a shortened one keeps the first 16 hex digits of its whole path's SHA-256, and a later entry showing a path an earlier one shows gets the first ordinal whose masked form no entry shows, within 65 attempts, so no two entries share one as handed out), 30,000 characters of rendered text, 98,304 bytes of serialized hand-back; every cut is flagged, and so is every entry whose shown path differs from its relative path (shortened, numbered or changed by the mask). The HXI event stream refuses a string over 65,536 characters and a frame over 256 KiB and drops the whole event, and the build_generated event's own fields are unbounded, so the event fits the turn diff into the room those fields leave, measured on the actual event as the stream measures its largest frame: the text first, then diffs from the last file, then files; without room, no key. Files changed only by run_command or another writer and named by no tracked call are not covered, and every rendering says so in its last line, kept within every bound.
- **Delivery.** The reads and the comparison run in a worker thread, and only a call of a tracked tool reaches it. A call that returns an error, whose result cannot be read, or whose invocation raises counts as failed, for each of its files that could be recorded: a file that could not be recorded makes the diff incomplete and costs no other file its mark. A file whose first read raised stays tracked as such, so a later call cannot record a later state as its baseline: it is withheld, with no content and no hash, and counts toward the 64 files; a target whose path cannot be computed is a problem only. `run_build` returns it as `turn_diff` only when the turn called one of the three tools; the builder agent and the build_generated event carry it; `CodeReviewAgent.review` takes an optional `turn_diff_text`, bounded at 32,000 characters.
- **Portability.** The tracker never raises into the build: a work directory whose real path cannot be found (POSIX refuses a NUL character, which Windows accepts) is logged by its step label and the exception's type and dropped, so paths are shown whole; a target under a regular file is absent on both platforms (POSIX reports `NotADirectoryError`, Windows `FileNotFoundError`), so the same turn gives the same hand-back on both. The Linux CI exposed the first after a Windows-only gate and review, and an audit by reading of the module's OS calls found the second, so a test of such a case has a stand-in case that runs everywhere and a real case that runs on POSIX only.
- **Provenance.** The build_generated event carries the key only when the runtime's intent bus does not forward to peers (`forwards_to_peers` is False). With federation wired the router's selection may be a peer's result, whose turn diff the peer's masker made and whose origin the result does not record, so the key is left out there, a local build's included; single-node behaviour, the default, is unchanged. The federation ingress (a mask on receipt, or a provenance mark set by the bridge) is #2238's, and so is relaxing this rule.
- **Acceptance line 5 of #1535, the review-brief half: not met by this slice.** No production call passes `turn_diff_text`: the one review call runs after the build approval route, which does not run builds. A review stage before approval was not added: it would be one more LLM call on every native build and a second review once the build lane (AD-1336 child 5) runs the approved build; the build lane passes the text instead.
```

## 10. PR body paragraph

> **AD-1332 S2 (#1535): the per-turn net diff of the native build.** Against main (S1 has merged). A tracker armed on the agentic loop through a data descriptor (no new loop method or keyword) records each file a `write_file`, `edit_file` or `apply_patch` call names before the call runs, and when the run ends compares it with the disk, both in a worker thread: one entry per changed file with its status, SHA-256 before and after, a unified diff over lines compared without their endings (a CRLF file shows only its changed lines) and notes for endings, BOM and the last line break on either side; not UTF-8, over 1 MiB or over 10,000 lines a side (40,000 a turn) shows hashes only; bounded at 64 files, 8,000 characters a file, 24,000 a turn, 256 a shown path (a shortened one keeps the start of its SHA-256, so two files never share one), 30,000 of rendered text and 98,304 bytes serialized; the `build_generated` event fits it into the room its own fields leave of the HXI event stream's frame, measured on the actual event as the stream measures its largest frame (text first, then diffs, then files; no room, no key), so the key never makes the stream, which drops a whole event over its string or frame bounds, drop the event; every cut flagged; a file changed and changed back has no entry. A returned error, an unreadable result and a raised invocation all withhold a file's text; only a call of a tracked tool reaches the worker thread. Data exposure: a file is read only where read_file's read policy admits it, composed again for each phase, so a path it refuses (for example one `edit_file` changed under the data directory) is withheld with no hash; text is shown only for a file a call succeeded for and no call failed for, so a path the write rules refuse never shows text, and no new code calls those rules; every string built from private input and handed out, paths, hashes and generated sentences included, ends with a masking step with the run's secret masker (built first, masked last, every mask checked to be settled, and a string built from masked parts checked within its bound), every other non-empty string handed out is one of an exhaustive list of texts that depend on no data (the failure texts and the four status words), never masked, since masking one would reveal a value by its place in public text, and the empty string (the diff a bound left out, or that of a file shown without text) holds no character and is handed out as it is, outside the property; the recorded bytes are dropped when the comparison ends. `run_build` returns it as `turn_diff` only when the turn called one of the three tools, so other results keep their keys; the builder agent and the `build_generated` event hand it back; `CodeReviewAgent.review` takes an optional `turn_diff_text` (32,000-character bound; the prompt is byte-identical without it). **Acceptance line 5 of #1535:** this PR meets its hand-back half and gives its review half an API; the review-brief half is not met (no production call passes `turn_diff_text`, since the one review call runs only after the approval route, which refuses every build) and stays a named item on #1535 for the build lane. Files changed only by `run_command` or another writer, and named by no tracked call, are not covered, and every rendering says so in its last line. A failure is logged with a constant step label and the exception's type name only; the tracker and the event's fit take the run's masker with its own protocol, so a masking pass that fails, reported or raised, makes the result incomplete; every shown path of a turn is unique as handed out, and an entry whose shown path the mask or a bound changed is flagged; each target of a call is recorded on its own, and a file whose first read raised stays tracked and withheld; the fallback of a failed build reports its own failed masking; a file is read at most 1 MiB and one byte at once, so one that grows after its size was taken is hashed whole and not kept. **Federation (a trade-off):** the `build_generated` event carries `turn_diff` only from this runtime's own build on a runtime whose intent bus does not forward to peers; with federation wired the router may select a peer's result, whose turn diff the peer's masker made, so a federation-wired runtime gets no `turn_diff` in that event, a local build's included, until the federation ingress gives a result its provenance (#2238); single-node behaviour, the default, is unchanged, and no control is weakened. **Portability (the Linux CI and the audit after it):** the tracker never raises on a POSIX path: a work directory whose real path cannot be found (POSIX refuses a NUL character, which Windows accepts) is logged by its step label and dropped, so paths are shown whole, and a target under a regular file is absent on both platforms. 71 new test functions (151 cases; on Windows the two POSIX-only cases are skipped); no existing repository test changed. Three recorded follow-ups on #1535, not repaired here: a frame-measure assumption about the stream's sequence numbers (injected reach only); the log volume of a failing masker (a 64-file turn can log about 9,090 warnings when every masking pass fails; the smaller form logs the first failure per masking instance and counts the rest); for the secret masker (AD-1337, outside this slice), that masking a registered value of 8 or more characters inside text the reader knows gives the value away by the placeholder's place (the smaller form is in `secret_masking.py`: a floor or an entropy check for values people choose, or a warning when one is registered). The federation ingress is its own issue, #2238. Refs #1535.

**For the PR body's `Review` section (v11, append; fill the bracket with the verdict and findings of each round after round 11, through the last):**

> Round 11 (GPT `Diff Reviewer`, a delta review of the post-CI repair, decision `s2ci1`, design holds): the Linux CI of this PR (run 51215996248, shard 2, job 158194026756: `2 failed, 21268 passed`) found CI-1 (P2, ordinary, a regression of slice 2: on POSIX `os.path.realpath` raises `ValueError` for a work directory holding a NUL character, and the tracker's constructor let it out of `run_build`, failing `test_native_unusable_workdir_preserves_existing_request[bad\x00path-False]` and `[bad\x00path-True]`); the audit by reading that followed (decision `s2ci1`) found CI-2 (P3, ordinary; by reading and checked through a stand-in: on POSIX a target under a regular file raises `NotADirectoryError` and became an unrecorded entry with a problem, where Windows reads it absent). Repaired: the constructor logs the `root` step by label and type name and drops the root, so paths are shown whole; `_read_side` reads `NotADirectoryError` as absent. Recorded on #1535, not repaired: ELOOP and ENAMETOOLONG from `os.stat` (on POSIX a plain `OSError`, by reading; on Windows a 300-character component raises a plain `OSError` too, measured, so the same handler; a path past the total-length limit and ELOOP on Windows not measured), the race between the stat and the read of a file replaced by a directory, and case-folding on a case-insensitive macOS file system (no deployment uses macOS). Round 11: NOT READY on three P3 findings in the contract's prose (R11-1 to R11-3), no runtime defect; corrected in contract v11. Later rounds: [each round's verdict and findings].

**For the PR body's `Executed oracle` section (v10, append; fill the bracketed values from the runs):**

> POSIX evidence: the Linux CI run 51215996248 (before the repair, shard 2: `2 failed, 21268 passed`, the two AD-1200 nodes; shards 1 and 3 green) and the next CI run after the repair, whose shard runs the two POSIX-only cases `test_a_work_directory_that_posix_rejects_is_dropped_and_the_tracker_works[real]` and `test_a_path_under_a_regular_file_is_absent_on_every_platform[real]` ([run id, passed]). On Windows, one pytest process at a time: T70 and T71 2 passed and 2 skipped; `tests/test_ad1332_s2_turn_net_diff.py` 149 passed and 2 skipped, with and without a stand-in plugin that makes `os.path.realpath` raise on a NUL character as POSIX does; `tests/test_ad1200_repository_instruction_wire.py` 56 passed under the plugin (on the unrepaired head under it: the CI's two failures). Red before, with the module reverted: T70's stand-in case fails with `ValueError: lstat: embedded null character in path`, T71's with an unrecorded entry and a `record` log line. Mutants: M128 to M130 new; M73 to M79, M93 to M97 and M99 rerun with the control and the red-before on the v10 tree ([killed counts], C1 tree [id]); the other 114 stand from the earlier record. F1 [result], F2 [result], the census script [result], the gate [receipt].

## 11. What this does not change

- `WriteFileTool` and `EditFileTool` (code and behaviour), the apply_patch engine, `ApplyPatchTool.invoke`, the three write rules and their caller censuses, `file_access.py`, `secret_masking.py`, `executor.py`, `agentic_dispatch.py` (its loop is not armed), `config.py` (no field: the tracker is always on for the native build; a call of any other tool costs one set test on the loop and no worker job, round 2, R2-5), `ws_event_stream.py` (its public `detach_json_value` and its frame's JSON form are read, nothing in it changes).
- `AgenticResult`, the loop's constructor and methods, and every golden (AD-1152, AD-1179, AD-1200): no existing run calls a tracked tool through `run_build` (section 5 item 1).
- `execute_approved_build`: no production path runs a native build through it today (`routers/build.py:103-131`), so it gains no parameter. **Accepted limit, stated in** D4 ("Acceptance 5, the review-brief half"), section 3's first line, the DECISIONS entry (Q-K2, its last bullet), the PROGRESS entry (Q-K1, "Acceptance line 5 of #1535"), the PR body (section 10), section 12's named item and this line: the review brief carries the diff only when a caller passes `turn_diff_text`, no production caller does, and so the review-brief half of acceptance line 5 is not met by S2; the build lane that replaces the approval refusal (AD-1336 child 5) passes it.
- The HXI: `useStore.ts:3875-3891` does not read `turn_diff`; showing it is not in S2.
- The federation ingress (`federation/bridge.py`, `federation/transport.py`, `types.py`'s `IntentResult`) and `IntentBus` (v9 only reads its public `forwards_to_peers`): #2238 owns the ingress and the relaxing of section 2f's gate.
- The episode record (A2), moving a large diff out of line through AD-1240, rename detection, the work-item route, S3.
- v10, recorded and not repaired (section 2g's audit; the #1535 follow-up comment, section 12; v11 names each basis): ELOOP and ENAMETOOLONG from `os.stat` (on POSIX a plain `OSError`, a tombstone at the first touch or a comparison failure at the end, by reading; on Windows a 300-character component raises a plain `OSError` too, winerror 123, errno 22, measured on the orchestrator's host, so the same handler on both; not measured: a path past the total-length limit, which by reading Windows may report as absent, and ELOOP, by reading a plain `OSError` on both); `IsADirectoryError` from the read when a file is replaced by a directory between the stat and the read (by reading; a tombstone or a comparison failure on both platforms; Windows raises `PermissionError` for `open` of a directory, measured on the orchestrator's host); `os.path.normcase` being the identity on POSIX (by reading; correct on Linux; a case-insensitive macOS file system could give one file two keys; no deployment uses macOS).
- **Shared files:** `PROGRESS.md` (top insertion), `DECISIONS.md` (append) and the ledger pair: regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1); `DECISIONS.md` (Q-K2: S1 recorded its slice as its own `## AD-1332 (...), #1535 -- ... (slice S1)` entry; S2 follows with its own entry, inserted after the line Q-K2's SEARCH block matches, the `- **Strict broker.**` bullet of S1's entry); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row. `docs/research/reference-projects.md`: no row changes (section 17: no relevant harness row is overdue; the Codex row was dated by S1).

**For the orchestrator to post on #1535 when S2 merges (the item that keeps #1535 from completing; nothing else about #1535's acceptance changes):**

> **Acceptance line 5, review-brief half: still to be met.** S2 (PR for slice 2) meets the hand-back half: `run_build` returns `turn_diff`, `BuilderAgent.act` hands it back and the `build_generated` event carries it. It gives the review half its API: `CodeReviewAgent.review(..., turn_diff_text=...)` adds a bounded "Net change on disk this turn" section. No production call passes `turn_diff_text`: the one review call is `execute_approved_build`'s step 4c (`builder.py`), which runs only after `/approve`, and `/approve` refuses every build (`routers/build.py`, BF-897). This half is met when the build lane (AD-1336 child 5) passes `TurnDiff.render()` (the `turn_diff["text"]` of the native build's result) as `turn_diff_text` at that call, with a test that runs a native build through the lane's approve path and finds `## Net change on disk this turn` in the review prompt.

**For the orchestrator to record in #1535's progress comment with the round-4 decision (the wave's follow-up item, R4-3; it does not hold up round 10 or the merge; rounds 5 to 9 retained it, and no amendment from v5 to v9 makes a change for it):**

> **Follow-up (R4-3, review round 4): the largest-frame measure assumes a stream-sequence ceiling the consumer does not enforce.** `routers/build.py`'s `_stream_frame_bytes` measures the `build_generated` event's largest frame at stream sequence `2**63 - 1`; `ws_event_stream._finalize_frame` accepts any larger non-negative sequence, and the hub's counter is an unbounded integer. Reach: injected only (a 20-digit sequence with the tests' largest timestamp; no ordinary route shown); not a regression; size medium. Smallest repair: measure from the sequence width the consumer accepts, either a documented bound `_finalize_frame` enforces (it refuses a sequence above `2**63 - 1`) or a margin of digits in `_stream_frame_bytes`, with a test at `2**63` and at `10**20`. S2 makes no change for it.

**For the same progress comment, with the round-6 decision (`s2brake6`; the wave's one follow-up issue under the filing policy takes both entries):**

> **Follow-up (review round 6): the log volume of a failing masker.** When every masking pass fails, each masked string logs one constant warning through `_logged("mask", ...)`; review round 6 measured 4,545 masking calls and about 9,090 warnings for a 64-file turn (about 0.9 s). Severity P3; reach: only when the masker fails; not a regression; size small. Smallest repair: `_Masking` logs the first failure of an instance and counts the rest, with a test that a 64-file turn under a failing masker logs one warning and still reports `MASK_PROBLEM`. v6 does not change it: its second pass runs only after a successful first pass. Round 7 measured it unchanged; v7 changes no code.

**For the same progress comment, with the round-7 decision (`s2brake7`, #1535 comment 7964044744; the same follow-up issue takes this entry; v7 had a second, on the wording of two docstrings, which v7b changes in this slice, so it is not posted):**

> **Follow-up (review round 7), for the secret masker (AD-1337): a registered value inside known public text.** The masker replaces a registered value of 8 or more characters wherever it occurs as a substring. Inside a sentence the reader knows from the public source, such as the turn diff's status word in `== f.txt (<secret:word>) before ...`, the placeholder's place shows which characters it replaced, and so the value. Severity P3; reach: ordinary (a human-chosen value such as `modified` or `withheld` is enough); not a regression of this slice; size small. Smallest repair, in `secret_masking.py`: a floor or an entropy check for values people choose, or a warning when such a value is registered; with a test. S2 does not mask its own data-independent texts for the same reason (contract section 2e).

*v7's entry on the wording of `_Comparison`'s and `compared`'s docstrings is withdrawn: v7b changes those sentences and the module docstring's exemption sentence in this slice (section 2e).*

**For the same progress comment, with the round-9 decision (`s2brake9`, #1535 comment 7969708721; its own issue, not the wave's follow-up):**

> **Recorded on its own issue (review round 9): #2238, a federated peer's build result reaches the build_generated event without the origin's masker or any provenance.** Before S2 the event already carried such a result's `llm_output` and `file_changes`; S2's `turn_diff` would have been a new carrier, so S2 leaves the key out whenever the runtime's intent bus forwards to peers (contract section 2f). Trade-off: a federation-wired runtime gets no turn diff in that event, a local build's included, until #2238 gives a result its provenance at the federation ingress (a mask on receipt, or a mark set by the bridge); then the gate can be relaxed there. Single-node behaviour, the default, is unchanged.

**For the same progress comment, with decisions `s2ci1` and `s2ci3` (v10, v11 naming each basis; the wave's follow-up issue takes it):**

> **Follow-up (the Linux CI of PR #2225, run 51215996248 of 2026-12-23 UTC, and the audit after it): POSIX exception classes a Windows host cannot see.** Repaired in this slice: on POSIX the tracker's constructor let out the `ValueError` `os.path.realpath` raises for a work directory holding a NUL character (CI-1, P2, a regression of slice 2; it failed two AD-1200 cases in that run), and a target under a regular file (`NotADirectoryError`) became an unrecorded entry where Windows reads it absent (CI-2, P3, found by the audit by reading that followed the CI run; checked through a stand-in, and on POSIX by the next CI run's T71 `real` case). Recorded, not repaired, each P3, ordinary reach, not a regression, size small: ELOOP and ENAMETOOLONG from the stat (on POSIX a plain `OSError`, a tombstone or a comparison failure, by reading; on Windows a 300-character component raises a plain `OSError` too, winerror 123, errno 22, measured on the orchestrator's host, so the same handler on both; not measured: a path past the total-length limit, which by reading Windows may report as absent, and ELOOP, no symlink privilege on the host, by reading a plain `OSError` on both); `IsADirectoryError` when a file is replaced by a directory between the stat and the read gives a tombstone or a comparison failure (by reading), as Windows' `PermissionError` does (measured on the orchestrator's host for `open` of a directory); `os.path.normcase` is the identity on POSIX (by reading), so a case-insensitive macOS file system could give one file two keys (no deployment uses macOS). A later check would be a Linux job running a parametrized real-filesystem test of those classes. The lesson: a Windows-only gate and review host cannot see an exception only POSIX raises, so such a test has a stand-in case that runs everywhere and a real case that runs on POSIX only; a pre-push Linux focused check (WSL, for example) is left for the Captain's factory recommendations.

**The tracker lines C3 changes against C2 (v10 to v13; C2 is commit `5d7c04136` on the batch head, its date `2026-12-22`).** `PROGRESS.md`: the entry's `- **Change.**` line only. Its v9 sentence (from "69 new test functions (146 cases) in" to the file name and its full stop) becomes Q-K1's two sentences, from `The tracker never raises on a POSIX path either:` to `and the Linux CI as the POSIX evidence.`; the rest of the line is unchanged. `DECISIONS.md`: one line added, Q-K2 v11's `- **Portability.**` bullet, between the entry's `- **Delivery.**` and `- **Provenance.**` lines; no other line changes. Apply both by hand on the batch head (Q-K1 and Q-K2 as SEARCH/REPLACE blocks match main, not C2), then check that `git diff --numstat C3^ C3 -- PROGRESS.md DECISIONS.md` gives `1 1` for `PROGRESS.md` and `1 0` for `DECISIONS.md`. The counts in these lines (151 cases, 130 mutants) hold once the slice's last review round is READY and the CI's two `real` cases pass (the rerun killed all it lists before round 11); otherwise the next amendment restates them.

## 13. Acceptance criteria

- [ ] Acceptance 5, the hand-back half: after `edit_file`, `apply_patch` and `write_file` calls the net diff equals the workspace change and is present in the hand-back (`run_build`, `BuilderAgent.act`, `build_generated`), within the event stream's bounds, the whole `build_generated` event included (T1, T7, T8, T25, T37). The review half's API: the review prompt carries it when a caller passes it (T1, T9). The review-brief half is not met by S2 and is posted on #1535 (section 12).
- [ ] Every item of section 3 holds with its test.
- [ ] Acceptance 6 (from S1): existing edit-tool tests pass unchanged; S2 edits no existing test.
- [ ] v10 (section 2g, CI-1, CI-2): M1 to M130 as section 7 (v10) states: M128, M129, M130, M73 to M79, M93 to M96, M97 and M99 (16) rerun on the rebuilt v10 C1 tree with the control (the new file 149 passed and 2 skipped on Windows) and the red-before (T70 and T71 `stand-in`, T45 `root`, T46 failing on the head's module), recorded with the C1 tree id and the 8 files' sha256; the other 114 stand from v9's record. The constructor never raises and drops a root whose real path cannot be found (T70, T45 root); a target under a regular file is absent on both platforms (T71); `turn_diff.py` and the test file differ from the head's only in section 2g's hunks and equal the repair in hand; F1b as section 8 states; on the next Linux CI run the two `real` cases and the two AD-1200 `bad\x00path` nodes pass.
- [ ] v11 (decision `s2ci3`): `turn_diff.py` and the test file in the rebuilt candidate are blobs `f88d86493e10` and `704fa054de2f` (v10's); the candidate's `PROGRESS.md` and `DECISIONS.md` lines equal Q-K1 v11 and Q-K2 v11; the census script passes; F3 green after the ledger regeneration; round 12 READY; every claim about Windows or POSIX in sections 2g, 3, 6, 7, 11, 12 and 17 names its basis.
- [ ] v12 (decision `s2ci5`; it takes the place of v11's `round 12 READY`, since round 12 was NOT READY on R12-1): `turn_diff.py` and the test file in the rebuilt candidate are still blobs `f88d86493e10` and `704fa054de2f`; against round 12's tree `e18c3faf48b40bf289496054201d1a4ad00a5a67` only this contract, one `PROGRESS.md` line (Q-K1 v12, `thirteen review rounds`) and the ledger pair (only if regenerated) differ, and `DECISIONS.md` does not; the contract's diff v11 to v12 is the ten hunks of decision `s2ci5`; the PR's `Review` paragraph (section 10) names round 12's NOT READY (R12-1, a prose criterion, corrected in v12) and each later round's verdict; the census script passes; F3 green after the ledger regeneration.
- [ ] v13 (decision `s2ci7`; the round item of v12's line moves here, count-free): `turn_diff.py` and the test file in the rebuilt candidate are still blobs `f88d86493e10` and `704fa054de2f`; against round 13's tree `049e387d2c1ad358d97d95a2b32c03a55f92b770` only this contract, the one `PROGRESS.md` line (Q-K1's `- **Change.**` line) and the ledger pair (only if regenerated) differ, and `DECISIONS.md` does not; the C3 message file contains section 4 item 4's subject line, every sentence of item 4's body and the line `Refs #1535.`; the census script passes; F3 green after the ledger regeneration; the slice's last review round READY.
- [ ] M1 to M127 as section 7 states (v9): v8's record (all 125 on the v8 C1 tree) stands for every mutant outside `routers/build.py` but M124; M15, M56, M57, M58, M59, M92, M124, M126 and M127 run on the rebuilt v9 C1 tree with the control (146 green) and the red-before; results recorded with the C1 tree id and the 8 files' sha256; B6's measurement recorded with them (B5 and B7 stand from v8: the module is unchanged). M91 and M92 killed (a hard stop of v6 otherwise).
- [ ] v9 (section 2f, R9-1, R9-2): on a runtime whose intent bus forwards to peers the `build_generated` event carries no `turn_diff`, whichever result the router selects, and is otherwise unchanged (T68); only the answer False keeps the key (T69); single-node behaviour is unchanged (every earlier test, with its fake stating the single-node answer); T67's registration is asserted before its turn; `turn_diff.py` equals v8's blob (v9 only; v10 changes it, section 2g); `routers/build.py` differs from v8's only in Q-17a's two v9 hunks; the trade-off and #2238 are stated in sections 3, 8, 10, 12, Q-K1 and Q-K2.
- [ ] v8 (section 2e, R8-1 to R8-3): the empty string is outside the property, and an ordinary turn whose last diff a bound leaves out is complete, every other leaf a K text or settled with no registered form (T67); T65's two setup strings are shown not to settle before the run, and the module's asking for them is checked after it (R8-3); Q-1 differs from v7b's only in the twenty docstring lines of section 8's Q-1 check (v8), the module keeping 905 lines; the test file's first 2,228 lines are round 7's, and after them only the lines section 6 names change.
- [ ] v7 (section 2e): every non-empty string handed out is in class A or class K (v8: the empty string is outside the property), and a registered value that is part of a K text leaves each K text as it is, at its place (T65); a status word survives a registered value (T66); Q-1 differs from v6's only in five docstring lines (33, 34, 753, 776, 777: v7b, the Q-1 check of section 8), and no existing line of the test file changes; T65's expectations in each lane are the measured ones (v7b, section 2e).
- [ ] v6 (section 2d): every mask is checked settled (T63, T64), the masker is called only inside `_Masking.__call__` (census rule 6, T62 only-entry), the two seam cases decide their field by the seam's flag alone (T44 native-seam, router-seam), and no text claims a real masker cannot collapse numbered paths (R6-3).
- [ ] Section 2a's five rules hold, each with its census and its test (T44-T50), with rule 1's seam as section 2b re-decides it (T44's six cases); R4-2's bounded read holds (T51); R4-3 is recorded as the follow-up (section 12), not repaired.
- [ ] v5 (section 2c): rule 1 as restated holds (mask last), checked by the census script against the whole of the built `turn_diff.py` (every site has a row, every row's expression occurs once) and by T62's 22 cases (v6); R5-1 to R5-4 hold with T49, T52-T61 and T27's flag line.
- [ ] F1, F2, F3 green (F2: no srp-size finding for `turn_diff.py`); `gen_ad_ledger.py --check` current; the gate green on the candidate on main.
- [ ] Only the 8 C1 paths and the 4 C2 paths in their commits (v10: and C3's 5 to 7, section 4 item 4).
- [ ] The tracker lines (Q-K1 and Q-K2 as applied), the commit text (the C3 message included) and the PR paragraphs of section 10 hold none of the three banned stems (`fix`, `clos`, `resolv`, case-insensitive; the orchestrator's text rule, applied by its `audit\scan_msg.py` outside this repository) and none of the status words `scripts/gen_ad_ledger.py:132-138` matches (on the base `88e5c6dff` and the candidate); the contract's own prose and its code identifiers are outside both lists (v12, R12-1); the contract holds no non-ASCII character.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One responsibility per unit: the tracker records and compares; each tool names its own files; the harness composes policy, masker and tracker; the reviewer renders a section. Public names only across modules (the effect-target path method, `effect_targets`, `ReadFloor.permits`, `mask_text`, `get_tool`). Exception tiers: the tracker log-and-degrades (a problem, `complete` false; a policy failure withholds and is a problem; a refusal withholds and is not); nothing it does can stop a tool call. Blocking work off the loop (`asyncio.to_thread`, as `tools.py:694`). No config field (zero-config boot unchanged). Boundaries tested: empty and absent sides, BOM, no last line break and endings on one side and on both, mixed endings, non-UTF-8, large, each bound (files, characters, lines, path length, text, bytes, the event's frame), a refused policy, a policy whose roots change, a failing target lookup, an unreadable result and a raised call after a success, a worker pool that refuses jobs, a mask that raises (and where), a real masker that reports a failed pass (through both production seams), a file that grows after its stat, two shortened paths with equal contents, a literal path equal to a shortened one, an ordinal already taken, one target of a call that cannot be recorded, every failure path's log line, every rendering's last line, a non-string path; v5: a first read that raises (patched, and a real Windows sharing violation), a tombstone at the path bound, a numbered or shortened path that is itself a registered value, a value across a cut point (path and text), a path the last mask makes too long, a masked ordinal already taken, no free ordinal at all, a fallback whose own masking fails, a path only the mask changed; v10: a work directory POSIX cannot find the real path of (a NUL character), a target under a regular file (stand-in and POSIX-only real cases). Size: the tracker holds 13 direct methods, its per-finish comparison 4 (section 2a, rule 5). Tests are order-independent: each builds its own directory and patches module names with `monkeypatch`.

**Counts for the build script (v13):** the same as v12's below: 25 `Q-` headings, 23 SEARCH/REPLACE blocks and 2 new files, the same headings, order and paths. Q blocks changed in v13: Q-K1 only (its `- **Change.**` line: `thirteen review rounds` becomes `a review of the whole candidate and of each repair after it`; the block's line count unchanged); Q-1, Q-18, Q-K2 and Q-2 to Q-17c byte-identical to v12's (912 and 2,682 lines; blobs `f88d86493e10`, `704fa054de2f`). Paths per commit unchanged (C3 5 to 7). Tests 71 functions, 151 cases; mutants 130; census 91 rows, 92 sites; `_logged` sites 10. Both fences move (the header's v13 line before Q-1, and in section 8 the v13 note and the round-14 brief, each with one blank line), so in v13, taken from a line-numbered fence search of the final file: Q-1's code block runs from its fence at contract line 1020 to its end fence at 1933, module line = contract line - 1020 (module line 1 is contract line 1021, module line 912 contract line 1932); Q-18's runs from 2467 to 5150, test line = contract line - 2467 (test line 1 is contract line 2468, test line 2,682 contract line 5149). **Counts for the build script (v12):** the same as v11's below: 25 `Q-` headings, 23 SEARCH/REPLACE blocks and 2 new files, the same headings, order and paths. Q blocks changed in v12: Q-K1 only (one word of its `- **Change.**` line, `twelve` to `thirteen`: the block's line count unchanged); Q-1, Q-18 and Q-K2 byte-identical to v11's (912 and 2,682 lines; blobs `f88d86493e10`, `704fa054de2f`); Q-2 to Q-17c as in v9. Paths per commit unchanged (C3 5 to 7). Tests 71 functions, 151 cases; mutants 130; census 91 rows, 92 sites; `_logged` sites 10. The contract grows by 5 lines before Q-1 (the header's v12 line, and in section 8 the round-13 brief and the v12 note, each with one blank line), so in v12: Q-1's code block runs from its fence at contract line 1015 to its end fence at 1928, module line = contract line - 1015 (module line 1 is contract line 1016, module line 912 contract line 1927); Q-18's runs from 2462 to 5145, test line = contract line - 2462 (test line 1 is contract line 2463, test line 2,682 contract line 5144). **Counts for the build script (v11):** the same as v10's below: 25 `Q-` headings, 23 SEARCH/REPLACE blocks and 2 new files, the same headings, order and paths. Q blocks changed in v11: Q-K1 (one word of its `- **Change.**` line, `eleven` to `twelve`: the line count of the block unchanged) and Q-K2 (the last sentence of its `- **Portability.**` bullet: one line, the block's line count unchanged); Q-1 and Q-18 byte-identical to v10's (912 and 2,682 lines; blobs `f88d86493e10`, `704fa054de2f`); Q-2 to Q-17c as in v9. Paths per commit unchanged (C3 5 to 7). Tests 71 functions, 151 cases; mutants 130; census 91 rows, 92 sites; `_logged` sites 10. The contract grows by 23 lines before Q-1, so in v11: module line = contract line - 1010 in Q-1 (module line 1 is contract line 1011, module line 912 contract line 1922), and test line = contract line - 2457 in Q-18 (test line 1 is contract line 2458, test line 2,682 contract line 5139). **Counts for the build script (v10):** 25 `Q-` headings, 23 SEARCH/REPLACE blocks and 2 new files, the same headings, order and paths as v9 (below). Q blocks changed in v10: Q-1 (`turn_diff.py` 912 lines: four zero-context hunks against v9's 905, numstat `11 4`, section 2g), Q-18 (the test file 2,682 lines: three hunks against v9's 2,610, numstat `75 3`; lines 1457-1458 and 1501 changed, 69 lines appended after line 2,610), Q-K1 (one sentence of its `- **Change.**` line becomes two) and Q-K2 (one bullet added, `- **Portability.**`); Q-2 to Q-17c as in v9. Paths per commit: C0 1, C1 8, C2 4, and C3 5 to 7 (section 4, item 4). F1: 35 files, unchanged; F1b (new): 2 files. Tests: 71 new functions, 151 collected cases; on Windows 149 run and 2 are skipped (T70 `real`, T71 `real`); elsewhere 150 run and 1 is skipped (T53). Mutants: 130 (M1 to M130); v10 reruns 16 (M73 to M79, M93 to M96, M97, M99, M128 to M130) with the control and the red-before on top of v9's record. Census unchanged (header `census turn_diff.py v6`, 91 rows covering 92 sites, rule 6's invariant); `_logged` sites 10. Direct methods unchanged (`TurnDiffTracker` 13). Module line = contract line - 987 in Q-1 v10 (module line 1 is contract line 988); test line = contract line - 2434 in Q-18 v10 (test line 1 is contract line 2435). **v9's counts, kept for reference:** 25 `Q-` headings (Q-1 to Q-18, Q-3a, Q-5a, Q-17a, Q-17b, Q-17c, Q-K1, Q-K2): 23 SEARCH/REPLACE blocks (Q-2 to Q-17c, Q-K1, Q-K2) and 2 new files (Q-1, Q-18). In file order for `agentic_loop.py`: Q-2, Q-3, Q-3a, Q-4, Q-5, Q-5a; for `routers/build.py`: Q-17, Q-17a, Q-17b, Q-17c. Base: main `88e5c6dff` (tree `98ecdcb71143`; `src/` and F1's tests equal those of `46234b00118c`). Paths per commit: C0 1, C1 8, C2 4. F1: 35 files. Tests: 69 new functions, 146 collected cases, none skipped on Windows (T53 is skipped elsewhere, so 145 run there); rewritten existing repository tests: 0 (v9 changes six lines of this slice's own new file). Mutants: 127 (M1 to M127), all expected killed on both platforms; v9 reruns M15, M56, M57, M58, M59, M92, M124, M126 and M127 (9) with the control and the red-before on top of v8's record of all 125 on the v8 blob (section 7; v7b ran all 125 on its blob, v7 ran M124 and M125 only); v9 adds M126 and M127. Q blocks changed in v9: Q-17a (its REPLACE: the docstring's last line replaced by three, and four lines after the key check; `routers/build.py` 6 lines longer than v8's) and Q-18 (the test file 2,610 lines, counted from the fenced block: lines 320, 583, 1122, 1205, 1414 and 2405 changed, two lines inserted after 2484 and one after 2504, and 99 lines appended after the v8 end, line 2508); Q-K1 and Q-K2 (wording and counts); Q-1 byte-identical to v8's (905 lines), Q-2 to Q-17, Q-17b and Q-17c as in v8. Census unchanged in v9 (91 rows, 92 sites). Census (section 2c, header `census turn_diff.py v6`): 91 rows covering 92 sites, plus rule 6's invariant (2 `mask_text` calls, both in `_Masking.__call__`). Direct methods: `TurnDiffTracker` 13, `_Comparison` 4, `_Masking` 3, `_TextMasker` 1, `_FailedMaskPass` 0 (limit 15); new module functions: `_rendered` (v5). F1: 35 files, unchanged in v8. Q blocks changed in v8: Q-1 (twenty docstring lines, 33-34, 389-396, 775-781, 801-803; `turn_diff.py` still 905 lines) and Q-18 (the test file 2,508 lines: its first 2,228 round 7's; after them four comment or docstring lines changed, at test lines 2231, 2233, 2234 and 2347, T65's setup with 5 lines replaced by 15, two walk lines added, and T67 appended, 37 lines with its two leading blank lines; counted from the fenced blocks); Q-K1 and Q-K2 (wording and counts); Q-2 to Q-17c as in v7b. Q blocks changed in v7b: Q-1 (five docstring lines, 33, 34, 753, 776, 777; `turn_diff.py` still 905 lines) and Q-18 (T65's lane loop, 8 lines replaced by 26; the test file 2,459 lines, its first 2,228 v6's, counted from the fenced blocks); Q-K1 and Q-K2 as in v7. Q blocks changed in v7: Q-18, Q-K1, Q-K2 (`turn_diff.py` 905 lines, byte-identical to v6's Q-1; the test file 2,441 lines, its first 2,228 v6's, counted from the fenced blocks). Q blocks changed in v6: Q-1, Q-18, Q-K1, Q-K2 (`turn_diff.py` 905 lines, the test file 2,228 lines, counted from the fenced blocks). Q blocks changed in v5: Q-1, Q-18, Q-K1, Q-K2 (v4 changed Q-1, Q-9, Q-17a, Q-18, Q-K1, Q-K2; v3 changed Q-1, Q-18, Q-K1, Q-K2).

## 14. Captain boundary and license posture

Nothing in S2 needs the Captain. No control is weakened: the slice adds a read-side check (`read_file`'s policy) in front of every byte it reads, adds no caller of the write rules, changes no tool's behaviour and no gate. The new data flow (file text into the review prompt, the hand-back and the `build_generated` event) carries only text `read_file` would return, masked as a tool result is, bounded, and next to `file_changes`, which that event already carries with whole contents (`routers/build.py:449`); whether the event log stores that payload was not checked in this call (the member is grandfathered, `event_persistence.py:119`, `:177`). No persisted schema or public API breaks: `run_build` adds a key only when a tracked tool ran, `review` gains a keyword-only argument with a default that leaves its prompt byte-identical, the event gains an optional key. No dependency: `difflib` and `hashlib` are standard library. Nothing crosses the OSS/commercial boundary. v9: the gate of section 2f strengthens a control (it removes a carrier of a peer's text) and costs a feature only on a federation-wired runtime, inside the delegated envelope (`s2brake9`: no Captain condition); whether the event log stores the payload is round 10's item (d). v10: the post-CI repair restores the module's never-raise rule and maps one POSIX exception class as Windows does; it weakens no control and changes no public surface, inside the delegated envelope (`s2ci1`: no Captain condition).

**License posture.** OpenAI Codex (`openai/codex`) is Apache-2.0 (S1 contract section 14, checked 2026-12-21). S2 takes from it only the design described in section 17 (a baseline at a file's first touch, the net diff of a turn), read through WebFetch as a description of `codex-rs/core/src/turn_diff_tracker.rs`; no Codex source is copied, translated or vendored, and ProbOS's tracker differs in its design (it reads the disk, it uses SHA-256, it compares lines without endings, it applies a read policy). No notice file is needed.

## 15. Verified Against Codebase (2026-12-22; Grep and Read on `G:\tmp\pr-ad1332s1`)

```
src/probos/cognitive/swe_harness/agentic_loop.py:47-48        render_masking import, then crew_execution_usage (Q-2)
src/probos/cognitive/swe_harness/agentic_loop.py:1017-1052    AgenticResult; tier_stop/completion_spends ClassVar so fields()/asdict() stay
src/probos/cognitive/swe_harness/agentic_loop.py:1360-1371    AgenticLoop; workspace_results slot :1367; secret_masker slot :1368-1371 (Q-3)
src/probos/cognitive/swe_harness/agentic_loop.py:1373-1405    __init__ keywords (none added)
src/probos/cognitive/swe_harness/agentic_loop.py:1573-1659    run(): one _run_scoped per call
src/probos/cognitive/swe_harness/agentic_loop.py:2614-2653    _execute_one_tool; BF-965 refusal returns first
src/probos/cognitive/swe_harness/agentic_loop.py:2678-2693    AD-1240 InvocationRefusal before the executor
src/probos/cognitive/swe_harness/agentic_loop.py:2761-2764    presentation, then raw_result = await self._executor.invoke( (Q-4)
src/probos/cognitive/swe_harness/agentic_loop.py:2787-2792    invoke's last keywords, protected-effects branch (Q-5)
src/probos/cognitive/swe_harness/agentic_loop.py:1373,1489,1511,1532,1544,1560,1573,1661,2378,2468,2614,3020,3029  the 13 methods
src/probos/cognitive/swe_harness/render_masking.py:47-68      SecretMaskerSlot (the slot pattern)
src/probos/security/secret_masking.py:83-89,206-212,448-458  MaskOutcome; secret_masker_of; mask_text
src/probos/cognitive/swe_harness/native_builder.py:3-6,22-36  imports (Q-6 to Q-8)
src/probos/cognitive/swe_harness/native_builder.py:47-58      _HARNESS_TOOL_IDS_BUILD, apply_patch :51
src/probos/cognitive/swe_harness/native_builder.py:100-102    no build tool is on the parallel allowlist
src/probos/cognitive/swe_harness/native_builder.py:141,163-172  one loop; slots assigned after construction; loop.run (Q-9)
src/probos/cognitive/swe_harness/native_builder.py:199-220    parse_file_blocks; the return dict (Q-10)
src/probos/cognitive/swe_harness/native_builder.py:264-265    the apply_patch sentence (item 3)
src/probos/cognitive/swe_harness/tools.py:19,33,61,86         import os; apply_patch as patch_engine; ReadFloor; _PROJECT_ROOT
src/probos/cognitive/swe_harness/tools.py:252-255             relative paths join _PROJECT_ROOT
src/probos/cognitive/swe_harness/tools.py:1148-1150,1200      WriteFileTool effect-target path method; write_text
src/probos/cognitive/swe_harness/tools.py:1242-1244,1306,1330 EditFileTool effect-target path method; read_text; write_text
src/probos/cognitive/swe_harness/tools.py:1346-1459           ApplyPatchTool; :1369-1374 (Q-11); rules :1374-1396; read policy :1398-1411
src/probos/cognitive/swe_harness/tools.py:1643-1711           register_native_swe_tools (13); write_perms :1662-1667
src/probos/cognitive/swe_harness/apply_patch.py:196-204,335-355,689-702  patch_paths; abspath against root; apply_patch_text
src/probos/cognitive/swe_harness/tool_call.py:64-71           llm_function_name keeps a matching id
src/probos/tools/registry.py:206-210                          get, get_tool
src/probos/security/file_access.py:444-453,563-583,671-696    protected_read_roots (data dir); protected_write_refusal; ReadFloor
src/probos/cognitive/builder.py:1197-1225,1242-1243           _should_use_transporter; force_native first
src/probos/cognitive/builder.py:2335-2347,2553-2597           perceive; native branch; _transporter_result :2585-2591 (Q-12)
src/probos/cognitive/builder.py:2607-2613,2662-2681           decide; act's transporter branch (Q-13)
src/probos/cognitive/builder.py:3285-3299,3572-3597           execute_approved_build; the review call
src/probos/cognitive/code_reviewer.py:16-25,66-104,118-138    ReviewResult; review; _format_changes (Q-14 to Q-16)
src/probos/routers/build.py:103-131,351-455,465-498           approve refuses; _run_build, payload :444-454 (Q-17); _execute_build
src/probos/api_models.py:113-124                              BuildRequest
src/probos/event_persistence.py:119,177                       BUILD_GENERATED in GRANDFATHERED
tests/test_ad1324_srp_layout.py:51,79-80                      AgenticLoop method cap 13
tests/test_ad1240_tool_result_delivery.py:1221-1226           vars(AgenticLoop) kinds == 13
tests/test_ad1337_render_seam.py:224,585-595,612-640,674      masker slot; loop constructions; producing callees; invoke census
tests/test_ad1320_agentic_budget_awareness.py:615-633,667-677 native_builder property; budget_awareness_state files
tests/test_ad1205_fault_paths.py:979-1009                     four run_build keys pinned (read_file run)
tests/test_ad1200_repository_instruction_wire.py:104-154,311-321  runtime shape; native result fingerprint
tests/test_ad1152_agentic_correlation.py:596-626              native_result in the golden (no tool call)
tests/test_builder_agent.py:1442-1453,1595-1611               act transporter; perceive with MagicMock(spec=ProbOSRuntime)
tests/test_bf965_unoffered_tool_refusal.py:75-108             _Model and _Executor shapes
tests/test_ad1337_executor_seam.py:85-107                     CredentialStore and SecretMasker construction
tests/test_ad1344_constitution_write_refusal.py:732-757       rule callers; write-site scope and names
tests/test_bf943_captain_document_write_refusal.py:59-65      rule callers
tests/test_bf911_protected_config_write_refusal.py:945-1001   rule callers
ad1346_file_write_census.py:38-59                             point rules (open with w/a/x/+ only)
scripts/gen_ad_ledger.py:132-138                              status words
scripts/check_architecture_principles.py:48-55,1132-1141      categories; layers
docs/development/architecture-baseline.yaml:665-669           AgenticLoop srp row, trigger lines
DECISIONS.md:15352-15358                                      S1 entry (Q-K2 anchor)
PROGRESS.md:1-3                                               title and S1 entry (Q-K1 anchor)
```

Round-1 repairs, 2026-12-22 (Grep and Read on the candidate oracle `G:\tmp\arch-oracle-ad1332s2`, tree `cd7e77892bc3`; S1's files there are the base's):

```
git rev-parse 46234b00...^{tree} d83d69536...^{tree}           89eb4f17dea9 twice: main's tree is the S1 head's
src/probos/ws_event_stream.py:32,38,39                         MAX_FRAME_BYTES 256 KiB; MAX_STRING_CHARS 65_536; MAX_STRING_BYTES 256 KiB
src/probos/ws_event_stream.py:140-152,156-214,217-229          _bounded_string; detach_json_value; _json_text (ensure_ascii=False, separators)
src/probos/ws_event_stream.py:416-445                          ingress: a WireValueError drops the whole event
ui/src/store/useStore.ts:3875-3891                             build_generated reducer: named fields, no turn_diff
src/probos/cognitive/swe_harness/tools.py:694                  await asyncio.to_thread(_listed_matches, ...)
src/probos/cognitive/swe_harness/tools.py:1161-1168,1255-1265  write_file/edit_file: `if not path`, then path_text = str(path)
src/probos/cognitive/swe_harness/tools.py:1435-1436            apply_patch: patch must be a str
src/probos/cognitive/swe_harness/agentic_loop.py:9             import asyncio
src/probos/cognitive/swe_harness/native_builder.py:5-6,103-105 no asyncio import; build tools sequential
src/probos/security/file_access.py:417-441,671-696             permitted_read_roots reads read_roots per call; ReadFloor composes in __init__, thread note :675-676
src/probos/security/secret_masking.py:333-354,448-458,516-538  SecretRegistry thread-safe; mask_text returns MASKING_FAILED_TEXT on failure; _patterns one assignment
src/probos/cognitive/builder.py:3575-3598                      step 4c: the one review call, three keywords
ad1346_file_write_census.py:39,54,57-59 (tests helper)         HANDED names (no note_call, no finish)
scripts/gen_ad_ledger.py:132-138                               status words, OPEN among them (tracker text avoids it)
G:\tmp\review-ad1332s2\probe_wire_limits.py:11-13              6 folders of 99 characters + f000.txt: 608-character relative path
G:\tmp\review-ad1332s2\probe_resource_cost.py:11-16            10,000/30,000/60,000 lines from 100 values; finish on the loop
```

Round-2 repairs, 2026-12-22 (Grep and Read on the candidate `G:\tmp\bld-ad1332s2r2`, staged tree `6b0723d6941f`, and on main `G:\tmp\main-read-52a97a8fc`, `52a97a8fc`, whose `src/` and Python tests equal the base's; Q anchors are base lines, read on main):

```
src/probos/ws_event_stream.py:32,136-153,156-214                MAX_FRAME_BYTES; _bounded_string; detach_json_value (public, node budget)
src/probos/ws_event_stream.py:217-230,240-279                   _json_text (ensure_ascii=False, allow_nan=False, separators); _finalize_frame adds "stream"
src/probos/ws_event_stream.py:416-445,464-542,605-638           ingress drops the event; _prepare_ingress measures type/data/timestamp; _publish_delta
src/probos/runtime.py:1972-2017,2019-2058                       _emit_event: timestamp time.time(), durable router, NATS or local listeners
src/probos/routers/build.py:5-9,351-353,430-454,456-457         imports; _run_build; result_data and the emit (BUILD_GENERATED :444 only); except :456-457
src/probos/cognitive/swe_harness/agentic_loop.py:2715-2719      start, delivery_source, try (Q-3a)
src/probos/cognitive/swe_harness/agentic_loop.py:2899-2912      except Exception as exc (one at 8 spaces); strict re-raise :2911-2912 (Q-5a)
src/probos/cognitive/swe_harness/agentic_loop.py:2504,2636      CancelledError not caught (DD-5)
src/probos/cognitive/swe_harness/agentic_loop.py:2506-2600      _execute_tool_uses: sequential and parallel paths call _execute_one_tool
candidate agentic_loop.py:2770,2798-2799                        round 1's hook: to_thread for every call; note_outcome after invoke
candidate turn_diff.py:308-315,435-441,532-559                  the reviewer's cited lines: path cut, unreadable branch, early returns
candidate native_builder.py:167-184,220-226                     masker from the executor; tracker; finish; the key
candidate builder.py:2590,2674-2675; routers/build.py:453       perceive, act, the event: the only other turn_diff lines in src
src/probos/cognitive/swe_harness/tools.py:1265-1277,1311-1313,1331,1339,1343,1446   edit_file rule refusals; no match -> replacements 0, no error; apply_patch "Nothing was written"
src/probos/security/secret_masking.py:58,206-213,448-458        MASKING_FAILED_TEXT; secret_masker_of; mask_text fails to MASKING_FAILED_TEXT
src/probos/startup/finalize.py:1013,1021                        runtime.secret_masker
src/probos/mesh/intent.py:1293-1430,1256,2174-2292              broadcast in process; targeted send over NATS; BF-805 reply budget, ensure_ascii default
src/probos/routers/build.py:383-398                             build_code intent: no target_agent_id
tests/test_ad1359_followup_review_suggestions.py:300-308        _finalize_frame used in a test (T37 follows it)
tests/test_ad1337_render_seam.py:79,612-641                     _PRODUCING; producing-callee census (the new lines call none)
tests/test_ad1270_night_orders_recall.py:84-108,378             emit_event scan reads the event argument; routers/build.py scanned
tests/test_ad1346_admission_service.py:636-683                  modules naming admission (the new router code names none)
G:\tmp\review-ad1332s2-r2\probe_complete_envelope.py:16-60       1,000 lines of chr(0x754c)*39: base 238,423 bytes; two 569-character paths
```

Round-3 repairs, 2026-12-22 (Grep, Read and git on main `G:\tmp\main-read-88e5c6dff`, `88e5c6dff`; the reviewer's report `review-ad1332s2-r3.report.md`; this contract's v2 text):

```
git log -1 --format=%H%n%T 88e5c6dff...                         88e5c6dffb65eca886855e0afd0d0a390555ca2b, tree 98ecdcb711431589e5560a327745e6d4c94649a3
git diff --stat 46234b00 88e5c6dff -- src/ tests/ scripts/check_architecture_principles.py docs/development/architecture-baseline.yaml
                                                                 tests/test_bf1008_c2_ci_workflows.py, tests/test_bf1037_s6_meteorjson.py only (neither in F1)
PROGRESS.md:1-3                                                  "# ProbOS Progress", blank, then the BF-1037 S6 entry: Q-K1's SEARCH matches once, S2's entry goes above S6's
DECISIONS.md:15373-15379                                         the S1 entry, its last line the strict-broker line (Q-K2's SEARCH, once, :15379; the file's end)
src/probos/routers/build.py:5-7,351,444,457                      imports; _run_build; the BUILD_GENERATED emit; "Build pipeline failed: %s", e, exc_info=True (base text, Q-17c context)
src/probos/security/secret_masking.py:206-213                    secret_masker_of: getattr with a default, then isinstance (cannot raise for a runtime)
scripts/check_architecture_principles.py:188,558-569             SRP_MAX_DIRECT_METHODS = 15; direct FunctionDef/AsyncFunctionDef children of the class body
scripts/gen_ad_ledger.py:126-131                                 status words (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open)
tests/test_ad1208_cost_bounded_turns.py:587                      caplog.set_level(logging.INFO, logger="probos.cognitive.swe_harness.agentic_loop"): T45's capture pattern
v2 contract (Grep "logger\.|logging\.|exc_info|print\(|warnings\.|traceback")   turn_diff sites 607, 750, 761, 788, 803, 830, 841, 977; router 1456, 1461 (constant); 1494/1501 = base :457; no other
review report R3-1 to R3-7                                       candidate turn_diff.py:520 (exc_info), :449-469 (keys lost), :298-309 and :588-591 (identity, flag), :388 (flag reset), :363 and :507 (text), :316-326 (mask flag)
```

Round-4 redesign, 2026-12-22 (Grep and Read on the round-4 candidate `G:\tmp\bld-ad1332s2r4`, tree `fdda40277b4b`, base `88e5c6dff`; on this worktree's `src/` and `tests/`, whose files read here equal main's; the reviewer's report `review-ad1332s2-r4.report.md` and probes `G:\tmp\review-ad1332s2-r4`; the brake decision `s2brake4`):

```
src/probos/security/secret_masking.py:83-89                    MaskOutcome(NamedTuple): text, names, failed
src/probos/security/secret_masking.py:448-458                  mask_text: TypeError for a non-str; any failure -> MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True), no raise
src/probos/security/secret_masking.py:206-213                  secret_masker_of: a real SecretMasker or None
src/probos/cognitive/swe_harness/render_masking.py:23,36-38    TYPE_CHECKING import of SecretMasker (the pattern _TextMasker's MaskOutcome import follows)
src/probos/cognitive/swe_harness/render_masking.py:92,130      outcome.failed read; :176 mask_text(call_id).text is call_id (an identity test, not this seam)
src/probos/integrations/mcp_bridge/client.py:46,75             outcome.failed read
candidate turn_diff.py:26,108,338,483,784-786                  the docstrings that said "a mask that raises" (Q-1 rewrites each)
candidate turn_diff.py:205,212,216                             os.stat; the chunk open; the unbounded read() of the small-file branch (R4-2)
candidate native_builder.py:177-182; routers/build.py:392-397  the two adapters: masker.mask_text(text).text
Grep "TurnDiffTracker\(|fit_handback\(|\bmask=" candidate src  native_builder.py:178,182; turn_diff.py:778 (definition); routers/build.py:393,397
Grep the same over candidate tests (count)                     test_ad1332_s2_turn_net_diff.py:20; no other file
tests/test_ad1337_render_seam.py:208-216                       _RouteCalls records check_and_invoke and call_tool only (mask_text is no route)
tests/test_ad1337_render_seam.py:562-595                       loop constructions: assignments to loop.secret_masker (Q-9 reads it, assigns none)
G:\tmp\review-ad1332s2\probe_resource_cost.py:18                B5 builds its tracker without a masker
G:\tmp\review-ad1332s2-r4\probe_real_mask_source_failure.py:15-18,54   a store file "{" -> failed outcome; SimpleNamespace(secret_masker=...) through _with_turn_diff
scripts/check_architecture_principles.py:188                   SRP_MAX_DIRECT_METHODS = 15
scripts/gen_ad_ledger.py:126-131                               status words (tracker and commit text avoid them)
git show 88e5c6dff:DECISIONS.md | grep -n "Strict broker\."     15379 only: Q-K2's SEARCH matches once on the base
git show cc8f277e0:DECISIONS.md | grep -n "Strict broker\."     15384 only: and once on main after #2230 (its entry went in at the top, :13-16)
git diff --stat 88e5c6dff cc8f277e0 -- DECISIONS.md PROGRESS.md 5 lines each, added; Q-K1's SEARCH ("# ProbOS Progress", blank) is the file's head on both
v5 (round 5 repair; read in the draft worktree, whose secret_masking.py, ws_event_stream.py and checker equal 88e5c6dff's: git diff --stat empty for them)
src/probos/security/secret_masking.py:47                       DEFAULT_FLOOR: int = 8 (T59's 10-character value, T58's 8-character value)
src/probos/security/secret_masking.py:58                       MASKING_FAILED_TEXT, the masker's own text of a failed pass
src/probos/security/secret_masking.py:78,119-121               _LABEL_RE [A-Za-z0-9_.:-]{1,64}: T58's 64-character name is a plain label
src/probos/security/secret_masking.py:124-151                  secret_forms: the value, JSON-escaped, URL-quoted, base64 with shifts; no hex form
src/probos/security/secret_masking.py:158-160,168-198          <secret:NAME>; _substitute replaces every occurrence, the longest span wins
src/probos/security/secret_masking.py:333-358                  SecretRegistry.register(name, value) -> SecretHandle; a dropped handle releases nothing
src/probos/security/secret_masking.py:448-458                  mask_text never raises for a str; a failed pass is MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
src/probos/security/secret_masking.py:516-537                  _patterns, D9: a placeholder that holds a form fails every pass (the settled check's other edge)
src/probos/ws_event_stream.py:234-236                          _QueuedFrame.payload: str, size_bytes: int (_streamed returns the payload)
scripts/check_architecture_principles.py:187-188               SRP_MAX_BODY_LINES = 500, SRP_MAX_DIRECT_METHODS = 15
pyproject.toml:9                                               requires-python >=3.12: f-string inner nodes carry exact positions (the census script, T62)
G:\tmp\review-ad1332s2-r5\probe_masked_identity.py:16-19,40-63 the registry, the composed value, the router, _prepare_ingress, _finalize_frame (T55, T61, _streamed)
G:\tmp\review-ad1332s2-r5\probe_unrecorded_call_state.py:17-21,30  CreateFileW(path, 0x40000000, 0x2 | 0x4, None, 3, 0x80, None) and its handle API (T53)
G:\tmp\bld-ad1332s2r5 turn_diff.py:461,497,567,606,645          the round-5 lines that Q-1 v5 keeps or rewrites (M53, M112, M98, M37, M113)
git show 9c2838d18:PROGRESS.md | head -3                         "# ProbOS Progress", blank, the next entry: Q-K1's SEARCH holds on main 9c2838d18 too
git show 9c2838d18:DECISIONS.md | grep -c "Strict broker\."     1: Q-K2's SEARCH holds once on main 9c2838d18
git diff --stat 88e5c6dff 9c2838d18 -- src/ tests/ PROGRESS.md DECISIONS.md   DECISIONS.md, PROGRESS.md, tests/test_bf1030_flake_record.py, tests/test_run_test_gate.py: no src/ change, neither test in F1
v6 (round 6 repair; Read and Grep on the round-6 candidate G:\tmp\bld-ad1332s2r6, which equals Q-1 v5 and Q-18 v5, and on this worktree's secret_masking.py)
G:\tmp\bld-ad1332s2r6 turn_diff.py:376,405,409                   the protocol's def and the module's two mask_text calls (Grep "mask_text\(": 3 lines)
G:\tmp\bld-ad1332s2r6 turn_diff.py:398-416                       _Masking.__call__: the settled check under "if bound is not None:" (:408), the line Q-1 v6 rewrites
G:\tmp\bld-ad1332s2r6 turn_diff.py:465-470                       _rendered: the end check that sets masking.failed by itself (R6-2's cause)
G:\tmp\bld-ad1332s2r6 turn_diff.py:515-535                       _fit: the note made once at :519, given to the last entry with a diff at :526-530 only after the text-left-out form fails :523-525
G:\tmp\bld-ad1332s2r6 turn_diff.py:785-789                       compared: the hashes, notes and diff masked with no bound (R6-1's sites C81, C82, C83, C85)
G:\tmp\bld-ad1332s2r6 tests/...turn_net_diff.py:834-841           _three_changed_files: three files, ten changed lines each, ok outcomes, no masker
G:\tmp\bld-ad1332s2r6 tests/...turn_net_diff.py:1311-1380         T44: the six cases; native-seam and router-seam at :1325-1351 (the lines Q-18 v6 rewrites)
G:\tmp\bld-ad1332s2r6 tests/...turn_net_diff.py:792,1122,1284,1352,1364,1365,1409,1413,1603   every _FakeMasker: each new text is <secret:...>, holding none of its old word
G:\tmp\bld-ad1332s2r6 tests/...turn_net_diff.py:1907-1918         _CollapsingMasker and its 65-strings claim (R6-3)
G:\tmp\bld-ad1332s2r6 tests/...turn_net_diff.py:2030-2067         _masking_calls and T62 (the parametrize Q-18 v6 extends)
src/probos/security/secret_masking.py:58                          MASKING_FAILED_TEXT = "tool output withheld: secret masking failed" (not MASK_FAILED_TEXT)
src/probos/security/secret_masking.py:83-89                       MaskOutcome(text, names, failed), a NamedTuple: equality by value (T44's and T64's premises)
src/probos/security/secret_masking.py:206-213                     secret_masker_of: isinstance(masker, SecretMasker), so a subclass passes
src/probos/security/secret_masking.py:384,448-458                 class SecretMasker; mask_text, the one method _SelectiveMasker overrides
src/probos/security/secret_masking.py:510-513,516-537             _values strips each value; _patterns' D9 check
G:\tmp\review-ad1332s2-r6\probe_hash_mask_boundary.py:35-43       fragment = digest[:8]; composed = "<secret:fragment>" + digest[8:]; first pass gives composed, the second "<secret:composed>"
G:\tmp\review-ad1332s2-r6\probe_seam_test_controls.py:36-55,85    the flag-dropping adapters; the router case's hand-back notes (all three empty)
git show 8cb5184f5:PROGRESS.md | head -3                         "# ProbOS Progress", blank, then the #2231 entry: Q-K1's SEARCH holds on main 8cb5184f5
git show 8cb5184f5:DECISIONS.md | grep -c "Strict broker\."     1: Q-K2's SEARCH holds once on main 8cb5184f5
git diff --stat 88e5c6dff 8cb5184f5 -- turn_diff.py secret_masking.py routers/build.py native_builder.py ws_event_stream.py   empty: no module the slice touches or reads changed on main

v7 (round 7 repair; Read and Grep on the round-7 candidate G:\tmp\bld-ad1332s2r7, whose turn_diff.py and test file equal Q-1 v6 and Q-18 v6, on the reviewer's report and probes in G:\tmp\review-ad1332s2-r7, and on this worktree's secret_masking.py)
G:\tmp\bld-ad1332s2r7 turn_diff.py:122,126,139,140              MASK_FAILED_TEXT, MASK_PROBLEM, _FAILED_RENDER, _FAILED_PATHS (class K)
G:\tmp\bld-ad1332s2r7 turn_diff.py:123-125,137-138,425-427       the comments and the docstring read and left: "holds no path, content or exception text"
G:\tmp\bld-ad1332s2r7 turn_diff.py:24-34,152                     the module docstring's rule 1 paragraph; FileDiff.status "# added | deleted | modified | withheld"
G:\tmp\bld-ad1332s2r7 turn_diff.py:752-755,775-781               _Comparison's and compared's docstrings ("every string of its entry"): the wording item recorded (v7; v7b changes :753, :776-777 and :33-34)
G:\tmp\bld-ad1332s2r7 turn_diff.py:402-422                       _Masking.__call__: first pass, second pass, settled check, MASK_FAILED_TEXT
G:\tmp\bld-ad1332s2r7 turn_diff.py:428-430                       problems(): MASK_PROBLEM appended unmasked (M125's line, :430)
G:\tmp\bld-ad1332s2r7 turn_diff.py:442,448-455                   _unique: taken; MAX_TRACKED_PATHS + 1 attempts; the first free _FAILED_PATHS text
G:\tmp\bld-ad1332s2r7 turn_diff.py:471-476,488,491,509           _rendered's end check and fallback; masking(NOT_COVERED); the body's problem lines; masking.problems
G:\tmp\bld-ad1332s2r7 turn_diff.py:715-718,746-747               _finished: sort by shown path, _bounded, _assembled, _fit; a refusal is withheld, no problem
G:\tmp\bld-ad1332s2r7 turn_diff.py:792-796,805-816,899-900       compared's masks and its return (M124's line, :796); _judged's statuses; fit_handback's fast path
G:\tmp\bld-ad1332s2r7 tests/...turn_net_diff.py:283-295,298-344   _tracker (permits), _write_turn, _registered_masker, _streamed, _string_leaves
G:\tmp\bld-ad1332s2r7 tests/...turn_net_diff.py:347-370,1390-1423 _SelectiveMasker (a subclass the seams accept, hits); T44 router-seam (MAX_FRAME_BYTES set by monkeypatch)
G:\tmp\bld-ad1332s2r7 tests/...turn_net_diff.py:776,790          the diff literal's form ("--- a/x.txt\n+++ b/x.txt\n@@ -1 +1 @@")
G:\tmp\bld-ad1332s2r7 tests/...turn_net_diff.py:2080-2154         _MASK_SITES, _masking_calls, T62 all and only-entry (M124 adds a masking call; M125's self(...) is none)
G:\tmp\bld-ad1332s2r7 tests/...turn_net_diff.py:2228              the file's last line (T64), after which Q-18 v7 appends (Q-18's fenced content: contract lines 2146-4586 in v7, 2,441 lines; v7b: 2,459 lines)
src/probos/security/secret_masking.py:47,124-151                DEFAULT_FLOOR 8; secret_forms
src/probos/security/secret_masking.py:119-121,158-160,168-198   secret_label; the placeholder; one pass over the input, overlaps replaced as one span
src/probos/security/secret_masking.py:206-213,313-354           secret_masker_of accepts a subclass; SecretHandle (no release on drop); SecretRegistry
src/probos/security/secret_masking.py:384-458,498-538           SecretMasker (its own _registry, :414); mask_text; _values strips; _patterns and D9
G:\tmp\review-ad1332s2-r7\probe_serialized_fixed_point.py:67-103,124-133   make_masker; the collision and value-building profiles; the premises it asserts
G:\tmp\review-ad1332s2-r7\probe_failed_ordinal_fixed_point.py:16-26        the shared construction: 65 numbered values masking to <secret:shared>

v7b (T65's first-run repair, request s2r9; Read on the orchestrator's diagnostic output and on this contract's v7 Q-1 and Q-18; no test, Python or hash run)
G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt:10,12-14          could-not: finish 2548/7 files; fit_handback 2529/7; router-fast 2548/7; router-fit 2530/6, statuses modified x4, deleted, added, problems [MASK_PROBLEM, "1 changed file(s) left out: the build_generated event's 2,789-byte frame bound was reached"], text_is_failed_render True
G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt:16,18-20          withheld: the same four cells, byte for byte
G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt:22,24-26          modified: finish 4366/7; fit_handback 2538/7, text head "[text left out: carrier room]"; router-fit 2588/7, text head "[text left out: the build_generated event's 4,60"; problems [MASK_PROBLEM] in each
G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt:28,30-32          masked-it-is: finish 4330/7; fit_handback 2538/7 (same head); router-fit 2588/7, head "[text left out: the build_generated event's 4,57"; problems [MASK_PROBLEM] in each
G:\tmp\run-ad1332s2r8-out\diag-t65-lanes.txt (every lane)       complete False
contract v7 lines 744-745, 1464, 1487-1488 (Q-1 v7)            the five sentences v7b replaces; module line = contract line - 711 in v7 (Q-1's fence opens at contract :711, module line 1 at :712); v7b adds prose above Q-1, so the offset is 727 in v7b (Grep of the new text: contract :760-761, :1480, :1503-1504)
contract v7 lines 4543-4550 (Q-18 v7)                           T65's lane loop head, the 8 lines v7b replaces with 26 (from the forms line to the class A walk's for line; both kept, the for line gains a comment); the walk's body below is v7's

v8 (round 8's repair, request s2r10; Read and Grep on G:\tmp\bld-ad1332s2r8b, on the orchestrator's diagnostic and on this contract; no test, Python or hash run)
G:\tmp\bld-ad1332s2r8b turn_diff.py:33-34,389-396,775-781,801-803    the twenty docstring lines v8 replaces, equal to Q-1 v7b (module line = contract line - 727 in v7b; v8 adds one header line and prose above Q-1, so take the offset from Q-1's fence)
G:\tmp\bld-ad1332s2r8b turn_diff.py:407                              if self._masker is None or not text: return text (an empty text returns at once: masking the empty string is equivalent)
G:\tmp\bld-ad1332s2r8b turn_diff.py:155,177,458,509,529,536,564,692,796,879,883   the construction sites of section 2e's v8 census
G:\tmp\bld-ad1332s2r8b turn_diff.py:806,809,811,816,823,828,833,836   _judged's returns with an empty diff, masked at :796
G:\tmp\bld-ad1332s2r8b turn_diff.py:100,560-561                      MAX_TOTAL_DIFF_CHARS = 24_000; the empty diff and its note "diff left out: the turn's ...-character bound was reached"
G:\tmp\bld-ad1332s2r8b turn_diff.py:109-111,488,691                  NOT_COVERED; masking(NOT_COVERED) (C37) and finish's fallback (C73)
G:\tmp\bld-ad1332s2r8b tests/...turn_net_diff.py:46,283-313         NOT_COVERED imported; _tracker, _write_turn, _registered_masker (returns the masker and its SecretRegistry)
G:\tmp\bld-ad1332s2r8b tests/...turn_net_diff.py:2231-2234,2347,2372-2376,2423-2428,2459   the lines v8 changes, and the file's last line, after which T67 is appended
G:\tmp\bld-ad1332s2r8b src/probos/security/secret_masking.py:124-151,351-354   secret_forms; SecretRegistry.values gives (name, value) pairs
G:\tmp\run-ad1332s2r8-out\diag-v8.txt:10-33                          R8-3, per profile: one ask each of the 64-character diff and of the 142-character coverage text; one more real pass changes both, failed False; complete False, problems [MASK_PROBLEM]
G:\tmp\run-ad1332s2r8-out\diag-v8.txt:35-42                          R8-1: complete, no problem, four modified, diffs 6047 x3 and 0, d.txt truncated with the bound's note; 23 leaves, 4 K, 1 empty ($.files[3].diff), 18 others, none changed by one more pass
G:\tmp\bld-ad1332s2r8b src/ (Grep for the quoted key turn_diff)     native_builder.py:226; builder.py:2590, 2674-2675; routers/build.py:383, 394, 402 (the round-9 brief's starting list)
git show 8cb5184f5:DECISIONS.md, 9c2838d18:DECISIONS.md, 8cb5184f5:PROGRESS.md   Q-K2's anchor present (A38); PROGRESS.md starts with "# ProbOS Progress"

v9 (round 9's repair, request s2r11; Read and Grep on the v8 candidate G:\tmp\bld-ad1332s2r9, on the round-9 report, its probe and the s2brake9 decision; no test, Python or hash run)
G:\tmp\bld-ad1332s2r9 routers/build.py:377-384                 _with_turn_diff's def, its 5-line docstring (last line :382) and the key check (:383-384): Q-17a v9's anchors
G:\tmp\bld-ad1332s2r9 routers/build.py:366-371,389-407         _stream_frame_bytes' frame (M58 :369, M59 :370); base None (M57 :390); masker= (M92 :397); candidate (:402); size check (M56 :404)
G:\tmp\bld-ad1332s2r9 routers/build.py:459-465,489-514         broadcast(intent) with the default federated=True; the first success selected; the string decoder; the emit's nine keys
G:\tmp\bld-ad1332s2r9 mesh/intent.py:1020-1029,1518-1526,1915-1917   forwards_to_peers = _federation_fn is not None; remote results appended; peers_admitted read by getattr; set_federation_handler
G:\tmp\bld-ad1332s2r9 mesh/intent.py:457-480,1453-1467         subscribe(agent_id, handler, intent_names); local handler tasks awaited before the federation call
G:\tmp\bld-ad1332s2r9 startup/fleet_organization.py:348        intent_bus.set_federation_handler(bridge.forward_intent), the one wiring site
G:\tmp\bld-ad1332s2r9 config.py:2485,2488                      class FederationConfig; enabled: bool = False ("single-node is still the default")
G:\tmp\bld-ad1332s2r9 federation/bridge.py:1251-1258           IntentResult built from the peer's dict: agent_id is whatever the peer sends
G:\tmp\bld-ad1332s2r9 types.py:77-87                           IntentResult(intent_id, agent_id, success, result=None, error=None, ...): no origin field
G:\tmp\bld-ad1332s2r9 api_models.py:113-124                    BuildRequest: ad_number: int = 0
G:\tmp\bld-ad1332s2r9 security/secret_masking.py:206-213       secret_masker_of: holder.secret_masker when a SecretMasker, else None
G:\tmp\bld-ad1332s2r9 tests/...turn_net_diff.py:320,583,1122,1205,1414,2405   the six lines Grep "_with_turn_diff\(|intent_bus=" finds (section 2f's table)
G:\tmp\bld-ad1332s2r9 tests/...turn_net_diff.py:568-590,1101-1155,1188-1213   T8, T37, T39: their _run_build fakes; T39 asserts no key in both cases
G:\tmp\bld-ad1332s2r9 tests/...turn_net_diff.py:1526-1553     T46: every logger call of _with_turn_diff takes constant arguments and no keyword
G:\tmp\bld-ad1332s2r9 tests/...turn_net_diff.py:24,75,283-313 SimpleNamespace and IntentMessage imported; _tracker, _write_turn, _registered_masker
G:\tmp\bld-ad1332s2r9 tests/...turn_net_diff.py:2462,2474-2508   T66's premise "<secret:word>"; T67 (registration :2484, forms :2504, last line :2508)
G:\tmp\review-ad1332s2-r9\probe_provenance_chain.py:101-108,129-166   the origin and peer maskers' premises; the federated bus; the peer's result selected
contract Q-18 v9 fence: lines 2339 (test line 1) to 4948 (test line 2,610)   test line = contract line - 2338
git show 1140c4b9f:PROGRESS.md | head -2                       "# ProbOS Progress": Q-K1's SEARCH holds on main 1140c4b9f
git show 1140c4b9f:DECISIONS.md | grep -c "Strict broker\."    1; the anchor's last sentence also counts 1: Q-K2's SEARCH holds on main 1140c4b9f
git diff --stat 88e5c6dff 1140c4b9f -- routers/build.py mesh/intent.py types.py secret_masking.py ws_event_stream.py swe_harness builder.py code_reviewer.py api_models.py mesh/signal.py   empty

v10 (the post-CI repair, request s2ci2; Grep and Read on the repair in hand G:\tmp\bld-s2fix1 and, through git show, on the batch head aa067789e; no test, Python or hash run)
git log --format="%H %s" -4 aa067789e                         aa067789e ledger regeneration; 963c67126 merge of PR #2225's branch; 5d7c04136 Trackers (C2); d922d0d0f C1
git ls-tree aa067789e <three paths>                           turn_diff.py blob 05c86140b5cb8c7f5dfb2b4f43b91e63b4c2e215 (v9's); test file 33603d42e6e1d4c3010b690ed65cb8a0f755b4d6; routers/build.py c9ffb39912c1
git show aa067789e:src/.../turn_diff.py                       :237 docstring end; :239 os.stat; :240 except FileNotFoundError; :245 open(path, "rb"); :574 display_root clause; :591 self._root = os.path.realpath(display_root) if ...; :632-633 realpath, normcase (905 lines)
G:\tmp\bld-s2fix1 src/.../turn_diff.py:232-242                _read_side: the two new docstring lines 237-238; except (FileNotFoundError, NotADirectoryError): at :241; return _ABSENT
G:\tmp\bld-s2fix1 src/.../turn_diff.py:570-601                TurnDiffTracker docstring :575-576; __init__ :583-590; the guard :593-598 (_logged("root", exc) at :598)
G:\tmp\bld-s2fix1 src/.../turn_diff.py:614-756                note_call try :626-631 and :638-658; note_outcome :664-669; finish :693-701; _finished's compare :712-717; _policy :733-738; _permitted :744-749; _snapshot :751-755 (calls _read_side :755)
G:\tmp\bld-s2fix1 src/.../turn_diff.py:772-779,814,905-912    _shown: relative_to inside try/except ValueError, else Path(path).as_posix(); compared's second snapshot :814; fit_handback's try (912 lines in all)
G:\tmp\bld-s2fix1 src/.../native_builder.py:178-181           TurnDiffTracker(..., display_root=Path(work_dir) if work_dir else None, ...): the one construction in src
G:\tmp\bld-s2fix1 tests/test_ad1332_s2_turn_net_diff.py:1457-1458,1501-1504   _LOG_LABELS (ten, "root" second); T45's monkeypatch.context() with scope.setattr(os.path, "realpath", raise_boom)
G:\tmp\bld-s2fix1 tests/test_ad1332_s2_turn_net_diff.py:1514,1550   T45's premise line; T46's label comparison sorted(...) == sorted(_LOG_LABELS)
G:\tmp\bld-s2fix1 tests/test_ad1332_s2_turn_net_diff.py:2616-2682   T70 (:2616-2648; premise :2638-2639; the message :2644) and T71 (:2651-2682; premises :2675-2676, :2679); the file's last line :2682
G:\tmp\bld-s2fix1 tests/test_ad1332_s2_turn_net_diff.py:73,283,292   ToolResult imported; _tracker; _write_turn (the helpers T70 and T71 use)
G:\tmp\bld-s2fix1 tests/test_ad1200_repository_instruction_wire.py:353-354,935   the parametrize holding "bad\x00path"; test_native_unusable_workdir_preserves_existing_request
git show aa067789e:tests/test_ad1332_s2_turn_net_diff.py      :1457-1458 nine labels; :1501 the bare construction; :2600-2610 T69, the file's end (2,610 lines)
git show aa067789e:PROGRESS.md | grep -c "69 new test functions (146 cases) in"    1: C2's Change line holds the v9 sentence C3 replaces; the entry's head is dated 2026-12-22
git show aa067789e:DECISIONS.md | grep -c <the Delivery and Provenance line starts>   2: the Portability bullet goes between them
scripts/gen_ad_ledger.py:126-131                              the status patterns (eleven words): none of them in Q-K1 v10, Q-K2 v10 or C3's text (read word by word)
contract Q-1 v10 fence: lines 988 (module line 1) to 1899 (module line 912)     module line = contract line - 987
contract Q-18 v10 fence: lines 2435 (test line 1) to 5116 (test line 2,682)     test line = contract line - 2434
WebSearch 2026-12-23: GH-108248 (gh-106242) made ntpath.realpath catch the NUL ValueError (3.12, backported to 3.11); gh-117596 reports posixpath.realpath still raising it

v11 (request s2ci4, decision s2ci3; Grep and Read of this contract, git from this worktree; no test, Python or hash run)
git ls-tree -r 00c8a07e86b7d186f557f7a2f0ac3b4ee9400cc1 -- <turn_diff.py> <test file>   blob f88d86493e10d92acdc20dd1b94f31e700547c74 (turn_diff.py); 704fa054de2f212cbcc183cbb70150c9efed2294 (the test file): the v10 candidate's, which Q-1 and Q-18 v11 reproduce unchanged
git show 00c8a07e8:DECISIONS.md | grep -n "The Linux CI found both"   15387: the v10 Portability line Q-K2 v11 replaces
git show 00c8a07e8:PROGRESS.md | grep -n -o "eleven review rounds, ..."   4: the v10 Change line Q-K1 v11 changes by one word
git show 1140c4b9f:DECISIONS.md | grep -c "Its reason code is a never-ran refusal for the fault detectors."   1: Q-K2's SEARCH anchor (unchanged in v11) holds on main 1140c4b9f
git show 88e5c6dff:PROGRESS.md | head -2                       "# ProbOS Progress": Q-K1's SEARCH anchor (unchanged in v11) holds on 88e5c6dff; 8cb5184f5 and 9c2838d18 by A38 (the SEARCH texts did not change since)
contract Q-18 v11 fence: test lines 2675-2676 are contract 5132-5133 (pytest.raises(NotADirectoryError), os.stat(shown)); 2679 is 5136 (assert keys is not None)
contract Q-1 v11 fence: lines 1011 (module line 1) to 1922 (module line 912)     module line = contract line - 1010
contract Q-18 v11 fence: lines 2458 (test line 1) to 5139 (test line 2,682)     test line = contract line - 2457
scripts/gen_ad_ledger.py:126-131                              the status patterns: none of them in Q-K1 v11's or Q-K2 v11's new words (read word by word)
the orchestrator's probe G:\tmp\ci2225\probe_platform_errors.py (output probe_platform_errors.out.txt; Windows, Python 3.12.13, 2026-12-23 03:01Z), quoted from request s2ci4, not run here: open(<directory>, 'rb') PermissionError errno 13; os.stat(<file>\child) FileNotFoundError winerror 3; os.stat(<folder>\<300-character component>) plain OSError winerror 123 errno 22; 255 characters FileNotFoundError; os.symlink winerror 1314 (no privilege)
review round 11's report (request s2ci4's verbatim copy): R11-1 (_wire_bytes strict at turn_diff.py:363, wire_string_invalid), R11-2 (job 158194026756 --log-failed: the two NUL-workdir cases only), R11-3 (T71 real fails at 2676 on Windows)
```
Shown as the evidence; the contract's line numbers of Q-1 equal the candidate's plus 360 before v4 (candidate `turn_diff.py:26` was contract line 386).

## 16. Absence Verified (2026-12-22, Grep tool on `G:\tmp\pr-ad1332s1`)

```
A1 CLAIM: the new names exist nowhere yet
   RUN:   Grep "effect_targets|turn_diff|TurnDiff" over src/ (count); "transporter_complete|_transporter_result|turn_diff|effect_targets|TurnDiff" over tests/
   FOUND: src 0; tests 10 lines, all transporter names (section 5 item 3)
   HOLDS: yes
A2 CLAIM: the episode record has no owner on this path (not in S2)
   RUN:   Grep "(?i)episod" over src/probos/cognitive/swe_harness (count) and over src/probos/cognitive/builder.py (count)
   FOUND: 0 and 0
   HOLDS: yes
A3 CLAIM: nothing tracks a turn's change today
   RUN:   Grep "(?i)turn_diff|TurnDiff|net.diff|net_change|changed_files|files_changed" over src/
   FOUND: builder.py:2933-2979 and :3613-3617 only (_map_source_to_tests: a test mapping, no diff)
   HOLDS: yes
A4 CLAIM: no component named for a hand-back or a diff review exists in src
   RUN:   Grep "(?i)hand.?back|diff_review|DiffReview" over src/
   FOUND: 7 lines in 6 files, all unrelated (agentic_disposition.py:68, cognitive_agent.py:133, concurrency_manager.py:156,159, config_profiles.py:123, url_guard.py:114, use_skill_tool.py:104)
   HOLDS: yes; the hand-back is run_build's return, act's result and the build_generated event
A5 CLAIM: CodeReviewAgent.review has one production caller
   RUN:   Grep "CodeReviewAgent|_format_changes|\.review\(" over src/
   FOUND: builder.py:3574-3597 (one .review( call at :3580); code_reviewer.py itself
   HOLDS: yes
A6 CLAIM: no production path runs a native build through execute_approved_build today
   RUN:   Grep "execute_approved_build\(" over src/
   FOUND: build_dispatcher.py:230 (visiting builder), build_pipeline.py:56 (def), :89 (call), builder.py:3285 (def) and docstrings, routers/build.py:489 (_execute_build, called from the cached-failure retry route :201, :220; /approve refuses :103-131)
   HOLDS: yes
A7 CLAIM: no test drives perceive's native branch
   RUN:   Grep "_native_harness_metadata|native_swe_harness|harness_cfg|native_builder_harness =" over tests/*.py
   FOUND: startup wiring tests (test_ad1152, test_ad1224, test_ad1328_s2a, test_ad1328_s2b, test_ad1337:608) and test_ad546:177
   HOLDS: yes
A8 CLAIM: no existing run_build script calls a tracked write tool
   RUN:   section 5 item 1 (both searches)
   FOUND: tool-id literals only in loop-direct and executor-direct tests and in AD-1152's normalisation
   HOLDS: yes
A9 CLAIM: nothing is left for issue item 3
   RUN:   Read native_builder.py:47-58, :257-271
   FOUND: apply_patch :51; the sentence :264-265
   HOLDS: yes
A10 CLAIM: no relevant reference project is overdue (date used: 2026-12-21)
   RUN:   Grep "^\|" over docs/research/reference-projects.md; interval rule :20 (90 days for harnesses)
   FOUND: harness rows from 2026-10-15 (OpenHands, 67 days) to 2026-12-21 (Codex, Aider); none older than 90 days
   HOLDS: yes
A11 CLAIM (round 1): no production call passes turn_diff_text (the review-brief half is not met)
   RUN:   Read builder.py:3575-3598 on the candidate oracle; A5's search
   FOUND: the one .review( call passes file_changes, spec_title, llm_client only (:3583-3587)
   HOLDS: yes
A12 CLAIM (round 1): no other asyncio.to_thread use in swe_harness to follow or collide with
   RUN:   Grep "asyncio\.to_thread|run_in_executor|run_blocking" over src/probos/cognitive/swe_harness (candidate oracle)
   FOUND: tools.py:694 only
   HOLDS: yes
A13 CLAIM (round 2): nothing in src carries turn_diff beyond the harness result, the agent result and the build_generated event
   RUN:   Grep "turn_diff" over src/ on the candidate G:\tmp\bld-ad1332s2r2 (content)
   FOUND: native_builder.py:28,174,184,220,226; builder.py:2590,2674-2675; code_reviewer.py:29,85,93,113 (the review keyword); agentic_loop.py:48,1373,1375,2770,2799 (the slot and hooks); turn_diff.py (itself); routers/build.py:453
   HOLDS: yes
A14 CLAIM (round 2): no test pins the build_generated emit's literal dict or reads _run_build's source
   RUN:   Grep "build_generated|BUILD_GENERATED" over tests/*.py; Grep "== \"emit_event\"|\"emit_event\"\)|'emit_event'" over tests/
   FOUND: ad1433_eventtype_members.py:13, test_ad1195...py:95, test_events.py:130-136 (the member, the dataclass); test_ad1270_night_orders_recall.py only for the scan, which reads the event argument (:84-108)
   HOLDS: yes
A15 CLAIM (round 2): the loop has no other asyncio.to_thread a monkeypatched one would disturb in T42
   RUN:   Grep "to_thread" over the candidate's agentic_loop.py
   FOUND: :2770 only (the hook)
   HOLDS: yes
A16 CLAIM (round 2): write_file sets no content limit that T37's 1,110-line file would meet
   RUN:   Read tools.py:1156-1215 on main
   FOUND: path and content required, three rules, write_text; no length check
   HOLDS: yes
A17 CLAIM (round 3): the new names still exist nowhere on the new base
   RUN:   Grep "effect_targets|turn_diff|TurnDiff" over G:\tmp\main-read-88e5c6dff\src and \tests (count)
   FOUND: 0 and 0
   HOLDS: yes
A18 CLAIM (round 3): the slice adds no logger call outside turn_diff.py and the router's two constant warnings
   RUN:   Grep "logger\.|logging\.|exc_info|print\(|warnings\.|traceback" over the v2 contract (the source of every added line)
   FOUND: turn_diff.py lines 347 (getLogger), 607, 750, 760-761, 788, 803, 830, 841, 977; routers/build.py 1456, 1461; 1494 and 1501 (the base line in Q-17c's SEARCH and REPLACE); 112 ("_fingerprint(result)") and 254 (prose)
   HOLDS: yes; Q-2 to Q-16 hold none
A19 CLAIM (round 3): nothing under src/ or F1's tests changed between the earlier base and 88e5c6dff
   RUN:   git diff --stat 46234b00 88e5c6dff -- src/ tests/ scripts/check_architecture_principles.py docs/development/architecture-baseline.yaml
   FOUND: tests/test_bf1008_c2_ci_workflows.py, tests/test_bf1037_s6_meteorjson.py
   HOLDS: yes; neither file is in F1
A20 CLAIM (round 4): no test but the new file reads TurnDiffTracker, fit_handback, _Masking, _read_side or turn_diff
   RUN:   Grep "turn_diff|_read_side|_Masking" over G:\tmp\bld-ad1332s2r4\tests (count), then content on the second file
   FOUND: test_ad1332_s2_turn_net_diff.py:79; test_ad1337_render_seam.py:526,531 (a class named _MaskingLoop, unrelated)
   HOLDS: yes
A21 CLAIM (round 4): no other construction of the tracker or caller of fit_handback in src needs the new keyword
   RUN:   Grep "TurnDiffTracker\(|fit_handback\(|\bmask=" over G:\tmp\bld-ad1332s2r4\src
   FOUND: native_builder.py:178,182; turn_diff.py:778 (the definition); routers/build.py:393,397
   HOLDS: yes; Q-9 and Q-17a replace both callers' keyword
A22 CLAIM (round 4): no F1 census counts mask_text calls or the masker's reads in swe_harness
   RUN:   Grep "MaskOutcome|secret_masking|rglob|glob\(" over tests/test_ad1337_render_seam.py; Read :208-216, :562-595
   FOUND: _RouteCalls keys on check_and_invoke and call_tool; the loop census reads assignments to loop.secret_masker
   HOLDS: yes
A23 CLAIM (v5): no test outside the new file reads a name v5 adds or a string v5 changes in turn_diff.py
   RUN:   Grep "\b(MASKED_PATH_NOTE|UNRECORDED_NOTE|_FAILED_PATHS|_FAILED_RENDER|_ORDINAL_CHARS)\b|\b_rendered\(|[^a-z_]_unique\("
          over G:\tmp\bld-ad1332s2r5 src and tests (*.py)
   FOUND: turn_diff.py:393,426 (_unique, its definition and _assembled's call); test_ad1332_s2_turn_net_diff.py:1469 (T47);
          module-local helpers named _rendered in test_ad1378_s1_features.py:815, test_ad1378_s2_tool_hooks.py:1357,
          test_bf863_nats_handler_error_is_not_the_exception.py:76 (their own functions, no import of turn_diff)
   HOLDS: yes; the five constants are new, and _unique's callers are _assembled, T47 and (v5) T59
A24 CLAIM (v5): turn_diff.py has no format or mod construction site (the census's two empty kinds)
   RUN:   Grep "\.format\(| % " over G:\tmp\bld-ad1332s2r5\src\probos\cognitive\swe_harness\turn_diff.py; Q-1 v5 read whole
   FOUND: no match (the log format string's two %s sit inside one literal, with no % operator after it)
   HOLDS: yes; the census script checks it on the built module
A25 CLAIM (v5): a key the tracker cannot compute has no entry to hold, so it stays a problem only
   RUN:   Read Q-1 note_call: key is None until os.path.normcase(os.path.realpath(target)) returns
   FOUND: the except branch counts it in missed and moves on; the same target raises again on a later call
   HOLDS: yes (T49's keyless target)
A26 CLAIM (v6): turn_diff.py calls the masker only in _Masking.__call__ (census rule 6)
   RUN:   Grep "mask_text\(" over G:\tmp\bld-ad1332s2r6\src\probos\cognitive\swe_harness\turn_diff.py; Grep "mask_text\(" over the contract (Q-1 v6 is lines 656-1560)
   FOUND: candidate :376 (the protocol's def), :405, :409; Q-1 v6 contract lines 1033 (the def), 1065, 1068
   HOLDS: yes; only one "def __call__" in the module (:398), the one of _Masking
A27 CLAIM (v6): no docstring or comment Q-1 v6 adds holds a mutant old text of section 7 or the census's riskiest expressions
   RUN:   Grep "again\.failed or again\.text|bound is not None and len|again = self\._masker" over the contract
   FOUND: in Q-1 only at contract lines 1068, 1069, 1071 (the code); the other hits are this contract's prose and tables, outside Q-1
   HOLDS: yes for those; the 91 row expressions were checked by reading each new docstring and comment line: none holds a call form such as "masking(", "self._masking(" or "mask_text(", an f-string, a slice or a "+"; the census script is their check on the built module
A28 CLAIM (v6): no existing test of the new file changes its expected value under the unconditional second pass
   RUN:   Grep "_FakeMasker\(" over the round-6 test file; Read _CollapsingMasker and T55, T56, T57, T58, T59, T61 (:1804-2002)
   FOUND: every _FakeMasker writes a <secret:...> text holding none of its old word; the raising and failing ones fail on the first pass; the real maskers' output holds no form (each premise line of those tests says what the mask gives)
   HOLDS: yes by reading; the oracle confirms
A29 CLAIM (v7): nothing in the repository or the candidate reads the contract's census text (the orchestrator's census_v6.py is outside the repository)
   RUN:   Grep "ad-1332-s2-turn-net-diff|census turn_diff" over G:\tmp\bld-ad1332s2r7 (*.py, files)
   FOUND: tests/test_ad1332_s2_turn_net_diff.py only, at :1 (its docstring names the contract); T62 reads _MASK_SITES (:2080-2101) and the module source (:2136)
   HOLDS: yes
A30 CLAIM (v7): none of T65's and T66's new names exists in the test file, and _FAILED_RENDER, DEFAULT_FLOOR and secret_forms are new to it
   RUN:   Grep "_K_TEXTS|_CountingMasker|_leaves_at|_k_places|_k_masker|_k_turn|_COLLISIONS|_K_STATUSES|test_k_constants|test_status_word" (count); Grep "_FAILED_RENDER|MAX_TRACKED_PATHS|_stream_frame_bytes|DEFAULT_FLOOR|secret_forms" over the candidate test file
   FOUND: 0 for the first; MAX_TRACKED_PATHS :802, :1859, :2015 and _stream_frame_bytes :1145, :1211, :1213, :1393, :1548 for the second, no _FAILED_RENDER, DEFAULT_FLOOR or secret_forms
   HOLDS: yes; T65 imports the two masker names inside its body, so the file's import block is v6's
A31 CLAIM (v7): M125's old text is no earlier mutant's and occurs once in the module
   RUN:   Grep "return problems \+ \(MASK_PROBLEM,\)" over this contract (before section 7's new row)
   FOUND: one line, in Q-1
   HOLDS: yes; M124's old text is M81's, M106's and M118's (section 7, each mutant alone)
A32 CLAIM (v7): SecretMasker has no attribute named registry or asked (_CountingMasker sets both)
   RUN:   Grep "def registry|registry =|self\.asked|\.asked\b" over src/probos/security/secret_masking.py; Grep "class SecretHandle|__del__|weakref|def release" over the same
   FOUND: :236, :248 (locals of module functions), :319, :414 (self._registry); SecretHandle :313 with release :322, no __del__ and no weakref
   HOLDS: yes; a dropped handle releases nothing, so every value stays registered for the test
A33 CLAIM (v7b): the five changed docstring lines hold no call form, no exc_info, no census expression and no mutant old text, so T46, T62, the census and section 7 read the module as on v7
   RUN:   Read of the five lines as written (Q-1 v7b, contract lines 760-761, 1480, 1503-1504: module line = contract line - 727 in v7b); Grep "^\| M\d+ \| [^|]+ \| `[^ ]" over this contract (mutant old texts that do not start with indentation)
   FOUND: the lines' only code-like tokens are ``MASK_PROBLEM``, ``_TextMasker``, ``compared`` and ``_judged`` inside double backticks, no "(" after a name, no "exc_info"; every mutant old text but M23's starts with indentation, and M23's ("TRACKED_TOOL_IDS = frozenset(...)") is not in them; a docstring line is indented prose, so no indented code line of section 7 occurs in it
   HOLDS: yes, by reading; the census script, T46, T62 and the campaign's "old text occurs once" check are the executed proof on the v7b blob
A34 CLAIM (v7b): no T65 line outside its lane loop, and no other line of Q-18, changed from v7
   RUN:   the Edit calls of this repair (one on T65's neutral-map comment line, now "held on the first run, s2r8", one on the lane loop head); nothing else in Q-18 was edited
   HOLDS: yes, with one comment-only line outside the loop (the neutral-map premise's comment); the build script's diff of Q-18 v7 and v7b is the proof
A35 CLAIM (v8): the twenty changed docstring lines hold no call form, no exc_info, no census expression and no mutant old text, and no test reads them
   RUN:   Grep of the replaced lines' v7b phrases ("applied to every string handed|whichever way|for any cause is flagged|masked \(``compared`` masks them\)|tombstone, a file whose first read raised, is withheld|depend on no data and are handed out as they are|Every one of these masks|checks each string it hands") over this contract and over the candidate test file; Grep "__doc__|docstring" over the test file; Read of the twenty new lines
   FOUND: in this contract, prose lines (D3, section 2e's v7b paragraph, the round-8 brief) and Q-1 itself, none in section 7's table or the census block; no match in the test file, which reads no __doc__; the new lines hold no name directly followed by "(", no exc_info and no masking, mask_text, f-string, join or + form
   HOLDS: yes, by reading; the census script, T46, T62 and the campaign's "old text occurs once" check are the executed proof on the v8 blob
A36 CLAIM (v8): the module hands out a string that neither comes from _Masking.__call__ nor is a K text only as the empty string of :536 and :560 (s2brake8's census, section 2e)
   RUN:   Grep "FileDiff\(|TurnDiff\(|diff: str = |text: str = " over the candidate's turn_diff.py; Grep "TurnDiff\(|FileDiff\(" over the candidate's src/ (files)
   FOUND: :155 and :177 (the defaults), :458, :509, :529, :536, :564, :692, :796, :879, :883; turn_diff.py is the only file
   HOLDS: yes, by reading each site as section 2e's census says; round 9 confirms it complete
A37 CLAIM (v8): T65's and T67's new lines need no new import and no new helper
   RUN:   Grep "NOT_COVERED|secret_forms|^def _registered_masker|^def _write_turn|^def _tracker" over the candidate test file
   FOUND: NOT_COVERED in the import block (:46); secret_forms only inside T65 (:2355); the three helpers at :283, :292, :298
   HOLDS: yes; T67 imports secret_forms inside its body as T65 does, so the file's import block is v6's
A38 CLAIM (v8): Q-K1's and Q-K2's anchors hold on 8cb5184f5 and on 9c2838d18 (on 88e5c6dff by section 15, round 3)
   RUN:   git show 8cb5184f5:DECISIONS.md | grep -c "<Q-K2's whole SEARCH line>"; git show 9c2838d18:DECISIONS.md | grep -c "Its reason code is a never-ran refusal for the fault detectors."; git show 8cb5184f5:PROGRESS.md | head -2
   FOUND: 1; 1; "# ProbOS Progress"
   HOLDS: yes at 8cb5184f5; at 9c2838d18 the anchor's last sentence occurs once (its whole line was not searched there); neither SEARCH text changed in v8
A39 CLAIM (v9): no test outside the new file carries the key turn_diff, so no other test reaches the gate
   RUN:   Grep "turn_diff" over G:\tmp\bld-ad1332s2r9\tests (files); Grep "_run_build\(" over the same (content)
   FOUND: tests/test_ad1332_s2_turn_net_diff.py only; _run_build( at its :585, :1124, :1207, and test_bf896_dispatcher_confinement_seam.py:341-615 (its own helper of that name, not the router's)
   HOLDS: yes; the orchestrator measured the same at 22:18Z
A40 CLAIM (v9): no mutant old text of section 7 lies in a changed router line, and forwards_to_peers has no other reader
   RUN:   Read of the router's changed lines (v8 :382, the four inserted); Grep "forwards_to_peers" over G:\tmp\bld-ad1332s2r9\src\probos and \tests
   FOUND: the docstring line and the inserted lines hold none of M15's, M56's, M57's, M58's, M59's or M92's old text; forwards_to_peers only at mesh/intent.py:1021 (its definition), none in tests/
   HOLDS: yes; M126's and M127's shared old text occurs once in the v9 router (Q-17a v9)
A41 CLAIM (v9): the six fake lines are the only lines of the test file that reach _with_turn_diff with the key
   RUN:   Grep "_with_turn_diff\(|intent_bus=" over the v8 test file; Read of T8, T37, T39, _streamed, T44 router-seam, T65 around each hit
   FOUND: :320, :583, :1122, :1205, :1414, :2405; _streamed (:320) is the only helper, used by T55, T56, T63, T65 and T66
   HOLDS: yes; after the v9 edits the contract holds the v8 texts only in section 2f's table (Grep of the contract for "SimpleNamespace\(secret_masker=masker\)|intent_bus=SimpleNamespace\(broadcast=broadcast\)")
A42 CLAIM (v10): no entry point of turn_diff.py but the v9 constructor calls an os.* function or open outside a try
   RUN:   Grep "\bos\.[a-z]|\bopen\(" over the head's turn_diff.py (git show aa067789e, written out); Grep "\bos\.|\bopen\(|^\s+try:|^\s+except |^    def |^def |^class " and "_read_side\(|_snapshot\(|compared\(entry|realpath|normcase" over G:\tmp\bld-s2fix1's
   FOUND: head: :239 os.stat and :245 open (in _read_side), :591 os.path.realpath (__init__, no try), :632 os.path.realpath and :633 os.path.normcase (note_call, inside the try :631-651); :234 is docstring text. v10: :240 and :246 (_read_side), :596 (inside the try :595-598), :639-640 (inside the try :638-658). _read_side is called only by _snapshot (:755); _snapshot only at :649 (inside note_call's try) and through the lambda at :706, reached only by compared (:814), which _finished calls inside the try :712-717; _finished runs inside finish's try :693-701. tracks, note_raised, _mark, write_targets, the dataclasses' methods and TurnDiffSlot call no os.* function. _shown's Path(...).relative_to (:776) is inside try/except ValueError
   HOLDS: yes: on the head the constructor was the one unguarded call (CI-1); in v10 none is left
A43 CLAIM (v10): no test outside the new file builds a TurnDiffTracker or reads _read_side or _LOG_LABELS, and src builds the tracker once
   RUN:   Grep "TurnDiffTracker|_read_side|_LOG_LABELS" over G:\tmp\bld-s2fix1\tests (count); Grep "display_root=|TurnDiffTracker\(" over G:\tmp\bld-s2fix1\src (content)
   FOUND: tests/test_ad1332_s2_turn_net_diff.py:28 only; native_builder.py:178 and :181 only
   HOLDS: yes
A44 CLAIM (v10): the v10 lines add no census site, and no census expression or mutant old text of M1 to M127 occurs in them
   RUN:   Read of section 2g's eleven + lines against the census kinds (section 2c rule 2), the 91 expressions and the 127 old texts of section 7
   FOUND: the new calls are os.path.realpath (an attribute named realpath) and _logged (a Name); the annotation is a BitOr, the except a Tuple, the four docstring lines constants; none holds a census expression (C06's "MAX_TEXT_BYTES + 1)" is not in them) or an old text (no old text uses "except Exception as exc:", "self._root = ", the _read_side except line or the docstring lines)
   HOLDS: yes by reading; the census script and the harness's uniqueness check are the proof
A45 CLAIM (v10): no added prose line of the module, the test file, Q-K1, Q-K2 or C3's text holds one of the three banned stems, and the contract stays ASCII
   RUN:   Read of the eleven + lines of the module and the 75 of the test file (repair in hand) and of Q-K1 v10, Q-K2 v10, C3's subject and body; Grep "[^\t -~]" over the contract (count)
   FOUND: one hit of a stem in an added line: the annotation pytest.LogCaptureFixture in T70's signature (code, which T45 already has); none in prose; the contract: 0 non-ASCII characters
   HOLDS: yes
A46 CLAIM (v11): no sentence of the contract outside quotations of v10's text still credits the Linux CI with CI-2, says T71's real case would pass on Windows, says _wire_bytes handles a lone surrogate, states ELOOP and ENAMETOOLONG reach the same handler without a basis, or counts eleven review rounds
   RUN:   Grep "Linux CI|CI-2|surrogate|would pass|2675|ELOOP|same handler|same class|Windows raises|POSIX-only|eleven|\bfound\b" over this contract after the v11 edits (count 128, then content with -o context); then Grep "Linux CI found|found CI-2|found both|CI found|would pass too|same class reaches|reach the same handler|handled already|eleven review|eleven rounds|POSIX-only class" (content)
   FOUND: the second search: header :4 (v11's own line, quoting E-1), :18 (the corrected Kind line), :584 and :586 (section 2g's v11 table, its "What v10 said" column), :639 (section 4 item 4, corrected), :641 (section 4's v11 paragraph quoting the old word), :986 (the round-12 brief quoting E-1), :5187 (the PR Review paragraph, corrected), :5549-5550 (section 15's v11 rows quoting the candidate's v10 lines); nothing else
   HOLDS: yes. Every hit of the first search above A46 itself (Grep -o, content, line numbers read from its output), by term:
          found: corrected at :18, :524, :639, Q-K2 (:5176), :5187, :5232, :5788 (section 17: "the audit by reading found it, CI-2"); quotations of v10's text: :584, :5549; kept as true: "cannot be found" (:5, :541, :628, Q-K1 :5154, :5176, :5183, :5241, Q-1), other rounds' findings and the census rule (:42, :188, :198, :315, :342, :471, :663, :945, :988-1002, :5779-5787), :579 ("found no runtime defect"), :986 (the round-12 brief), code names in section 7 and Q-1, Q-18 (:794, :802, :848, :1540-4584)
          Linux CI: corrected at :18, :639, :5176 (Q-K2), :5183 (the PR paragraph's "Portability (the Linux CI and the audit after it)"), :5187, :5232, :5788; kept as true: :558 (the real cases run only there), :628 (the AD-1200 node on Linux CI, the CI run's basis), :663, :764, :897, :899, :937, :5241 (the next CI run as an expectation), :5154 (Q-K1's "the Linux CI as the POSIX evidence": decision s2ci3, true once the CI watch sees both real cases pass), :5191, :5234 (a quotation of Q-K1); history kept verbatim: :5 (v10's header line), :988 (the round-11 brief), :5772 (v10's not-verified paragraph); quotations of v10's text: :4, :584, :986, :5549
          CI-2: corrected at :18, :524 (the row now names its source), :639, :5187, :5232, :5788; kept (no claim about its source): :5 (v10 header, history), :124, :526 ("CI-2's reading"), :568, :629, :762, :899, :988 and :992 (earlier briefs, verbatim), :5115 (Q-18's T71 docstring, frozen and true), :5241; quotations: :4, :584, :986
          surrogate: corrected at :567 (outside U+DC80-U+DCFF, by reading) and :572-573 (the two rows); kept as true: :58 (D2a), :225 (census C18), :840 (M71), :1365 (Q-1's _shortened line), :988 (the round-11 brief, verbatim), :5790 (D2a); quotations: :4, :583, :986
          would pass: corrected at :558; kept: :32 (P6, other wording); quotations: :585, :986
          2675: corrected at :556 (2675 the pytest.raises, 2676 the call), :558, :762 (test lines 2675-2676); the round-11 brief (:988) kept verbatim, with the v11 line after it; kept as true: :5536 ("premises :2675-2676"), :5553; other numbers holding the digits: builder.py:2675 (:471, :676, :994, :5362, :5499, :5615) and the job id 158194026756 (:5, :519, :988, :5187, :5558); :986 (the brief's term list and the line it asks for)
          ELOOP: corrected at :526 (basis named), :569, :5187, :5201, :5232, :5788; kept: :988 (the round-11 brief, verbatim); v11's own record of E-1: :4, :586, :588, :986
          same handler, same class: only in v11's E-1 text with its basis (:569, :5187, :5201, :5232) and in quotations of v10's claim (:4, :586, :986)
          Windows raises: :568 (ENOTDIR row: FileNotFoundError, measured), :570 (open of a directory: PermissionError, measured), :5201 (section 11, measured); :986 (the brief's term list)
          POSIX-only: corrected at :562 and :564 (the audit's lead and column); kept as true: :5 (v10 header, history), :556, :558, :573, :575, :762, :5183, :5191, :5255; :986 (the brief's term list)
          eleven: corrected at Q-K1 :5154 and the tracker-line note :5234 (neither holds the word now); kept, none counting rounds: :7 (v8 header, neutral-map places), :361, :364, :395, :663, :756 (K places), :901 (eleven + lines), :988 (an eleventh label), :5542 (status patterns), :5740, :5744 (eleven + lines); quotations of v10's word: :641, :5257, :5550, :5767
A47 CLAIM (v11): Q-1 and Q-18 are byte-identical to v10's
   RUN:   the Edit calls of this amendment: none has an old string inside the Q-1 fence (contract :1011-1922) or the Q-18 fence (:2458-5139); every edit before Q-1 inserted or replaced whole prose lines (23 lines added), so the fences moved and their text did not
   FOUND: the fences' first and last lines read after the edits (:1011 the module docstring, :1922 "        return None"; :5132-5133 the T71 premise at test lines 2675-2676, :5139 the file's last assertion); the v10 candidate's staged blobs f88d86493e10 and 704fa054de2f (section 15, v11) are what the rebuild must reproduce
   HOLDS: yes by the edit record; the blob check of section 8 (v11) is the executed proof
A48 CLAIM (v11): Q-K1 changes one word and Q-K2 one sentence, and their SEARCH anchors are unchanged
   RUN:   the two Edit calls on the Q-K blocks (old strings "130 mutants; eleven review rounds, and the Linux CI as the POSIX evidence." and "The Linux CI found both after a Windows-only gate and review, so ..."); Grep of the SEARCH lines (section 15, v11)
   FOUND: the REPLACE lines only; neither SEARCH block was touched; both anchors hold on 1140c4b9f and 88e5c6dff (section 15, v11) and on 8cb5184f5 and 9c2838d18 (A38)
   HOLDS: yes
A49 CLAIM (v12): the status patterns are at scripts/gen_ad_ledger.py:132-138 on the base and on today's main, and at :126 only in this drafting worktree's newer checkout
   RUN:   git show 88e5c6dff:scripts/gen_ad_ledger.py | grep -n "STATUS"; the same on 6aedfc6c8; git show 88e5c6dff:scripts/gen_ad_ledger.py | grep -n -A6 "^_STATUS_PATTERNS"; Grep "STATUS" over this worktree's scripts/gen_ad_ledger.py (HEAD 862ea38d3)
   FOUND: 132 and 186 on 88e5c6dff; 132 and 186 on 6aedfc6c8; lines 133-137 hold five patterns with eleven words, 138 the tuple's end; this worktree: 126 and 180
   HOLDS: yes. History note (decision s2ci5, row 4): the four section-15 rows citing 126-131 (:5392, :5417, :5548, :5562) read this drafting worktree and are kept verbatim; on the base, the candidate (equal to the base in that file, the orchestrator's reading) and main 6aedfc6c8 the lines are 132-138, as :634, :5258, :5324 and :5348 say
A50 CLAIM (v12): no file of this repository defines the three banned stems; they are the orchestrator's text rule (GitHub's issue-linking keywords as stems, applied by its audit\scan_msg.py outside the repository)
   RUN:   Grep, case-insensitive, for the phrases "<stem>es #" of the three stems and the -ing keyword phrase of the `clos` stem over .github (content); Grep "(?i)keyword" with the `clos` stem's auto- form and its "es #" phrase over .github/agents/orchestrator.agent.md (content)
   FOUND: no match in either search; decision s2ci5 searched .github/, docs/development/ and scripts/ and found none (its search, not re-run here)
   HOLDS: yes for .github; the stems are named from the orchestrator's request s2ci6, and its scan_msg.py was not read
A51 CLAIM (v12): with the criterion scoped, Q-K1, Q-K2, the C3 body of section 4 item 4 and the PR paragraphs of section 10 hold none of the three stems and none of the eleven status words
   RUN:   Grep -o over the whole contract before the v12 edits for the three stems (case-insensitive) and for the eleven status words, word-bounded, case-insensitive (one search, content)
   FOUND: no hit in the lines of Q-K1, Q-K2 and section 10 (v11 :5150-5191); the one hit on the line of section 4 item 4 is the path open-ads-report.md in its path list, outside the C3 body; Q-K1's v12 word adds none
   HOLDS: yes for the contract's copies; the candidate's PROGRESS and DECISIONS lines and the C3 message file are round 13's item (3)(a)
A52 CLAIM (v12): the lines v12 adds hold no stem outside the backticked stem names, and the contract holds no non-ASCII character
   RUN:   Grep -o -n with the stem regex over the contract after the edits (content), and the same regex over the orchestrator's v11 copy (count of lines); Grep "[^\x00-\x7F]" over the contract (count)
   FOUND: v11 45 lines with a hit, v12 51; the six new lines are :4 (header), :20 (Text), :987 (the round-13 brief), :5258 (section 13), :5781 (A50's RUN) and :5790 (this row), and each of their hits is a backticked name `fix`, `clos` or `resolv`; every other hit is a v11 line at its shifted place; non-ASCII: 0
   HOLDS: yes
A53 CLAIM (v12): every hit of 126-131, status word, banned stem, twelve and round 12 in v12 above A49 is correct as written or kept history (case-sensitive Grep -o, line numbers read from its output after the edits above A49); the hits in A49 to A54 are this record's own text
   RUN:   Grep -o "126-131|status word|banned stem|twelve|round 12" over this contract (content)
   FOUND and HOLDS, by term:
          126-131: correct, v12's own record of R12-1: :4, :987 (the round-13 brief's account), :991 (the v12 note); history kept verbatim: :989 (round 12's brief), :5392, :5417, :5548, :5562 (section 15 rows read on the drafting worktree, A49); A49 and this row
          status word, the ledger's sense: correct: :4, :20, :634, :987, :991, :5258 (each scoped to tracker, commit or PR text, or quoting R12-1); history: :989 (round 12's brief, with the v12 note after it), :1005 (round 5's brief: tracker and commit text, consistent with the scope); section 15 rows :5324, :5348 (132-138), :5392, :5417 (A49)
          status word, the module's four K words (added, deleted, modified, withheld): correct as written: :66, :189, :335, :341, :345, :358, :360, :362, :390, :411, :413, :431, :490, :626, :637 (the C1 body), :758, :906, :1048 and :1799 (Q-1), :4889, :4909, :4913, :4927, :4951 (Q-18), :5159 (Q-K1), :5178 (Q-K2), :5188 (section 10), :5227, :5252; history: :9, :10 (v7 and v7b header lines), :1001 (round 8's brief)
          banned stem: correct, scoped: :20, :987, :5258; history: :989 (round 12's brief); correct as written: :5749 (A45, v10's claim about the added lines of the module, the test file, Q-K1, Q-K2 and C3, which the scoped criterion also binds)
          twelve: correct: :987 (the round-13 brief quoting Q-K1's v11 word), :5263 (the v12 counts quoting the change); history: :5 (v11 header), :642 (section 4's v11 paragraph), :989 (round 12's brief), :5263's v11 counts; not a round count: :1005 (round 5's brief, the twelve properties)
          round 12: correct: :4, :19, :987, :991, :5248 (v12's acceptance line), :5190 (the PR Review paragraph is filled from round 12's verdict and round 13's, :5248); history: :5 (v11 header), :640 (section 4 item 4: v11's order, C3 after round 12; v12's order is the round-13 brief's after-line and :5248, decision s2ci5 keeping item 4 out of the ten hunks), :642 (v11 paragraph), :958 (Builder brief v11), :989 (round 12's brief), :5247 (v11's acceptance line, its round-12 item taken over by :5248); the capitalised "Round 12: [verdict and findings]." of section 10 (:5192) is the bracket :5248 asks the orchestrator to fill
A54 CLAIM (v12): Q-1, Q-18 and Q-K2 are byte-identical to v11's, Q-K1 differs by one word, and the Q-K1 and Q-K2 anchors hold on 88e5c6dff, 9c2838d18, 8cb5184f5, 1140c4b9f and 6aedfc6c8
   RUN:   the Edit calls of this amendment (none has an old string inside the Q-1 fence, contract :1016-1927, the Q-18 fence, :2463-5144, or the Q-K2 block; the one Q-K1 edit replaced "twelve review rounds" in its REPLACE line); git show <commit>:PROGRESS.md | head -2 for 1140c4b9f, 9c2838d18, 8cb5184f5, 6aedfc6c8; git show <commit>:DECISIONS.md | grep -c "Its reason code is a never-ran refusal for the fault detectors." for 88e5c6dff, 9c2838d18, 8cb5184f5, 6aedfc6c8
   FOUND: "# ProbOS Progress" on all four; 1 on all four (88e5c6dff's PROGRESS head and 1140c4b9f's DECISIONS count: section 15, v11); the fence lines read after the last edit (section 13, v12 counts)
   HOLDS: yes by the edit record and the anchors; the blob check of round 13's item (1) is the executed proof
A55 CLAIM (v13): the contract's diff v12 to v13 is the changes H1 to H13 and nothing else, at these v13 lines (read with Grep -n after the last edit above A55)
   RUN:   Grep -o -n for one phrase of each change over this contract (content); Grep "^```" -n (A58)
   FOUND: H1 :4 (the header's v13 line, inserted); H2 :17 (section 1's `Status` line) and :635 (section 4's lead): "holds the line `Refs #1535.`"; H3 :20 (`Kind`: round 13's finding, count-free); H4 :641 (item 4: "the slice's last Diff Reviewer round (section 8)", "Q-K1's and Q-K2's lines", the C3 body's last sentence "The contract and the tracker entries record the repair."); H5 :990 (the v13 note after round 13's brief, which stays verbatim at :988) and :992 (the round-14 brief), each after one inserted blank line (:989, :991); H6 :5195 (the `Review` instruction line) and :5197 ("Later rounds: [each round's verdict and findings]."); H7 :5216 (the line number deleted); H8 :5244 (the tracker-line note: "v10 to v13", "Q-K1's two sentences", `C3^ C3`, the count sentence); H9 :5253 (v12's line without the C3 clause and the round item); H10 :5254 (the v13 line, inserted); H11 :5269 (`Counts for the build script (v13)`, put before v12's counts on the same line); H12 :5164 (Q-K1's REPLACE `- **Change.**` line, inside its fence :5160-5168: "a review of the whole candidate and of each repair after it"); H13 A55 to A58 and the v13 sentence at the end of the not-verified paragraph below
   HOLDS: yes by the edit record. H2's second line (:635) is not in decision `s2ci7`'s table: found while drafting v13 by the second search of A56, the same rule as :17 and false as written for the same reason, so it is reworded within H2 rather than left for a later round
A56 CLAIM (v13): outside history, no statement of v13 gives the slice's total number of review rounds or names a numbered round as the one C3 or acceptance waits on, none binds a criterion to the position, paragraph or line structure of a file outside the contract, and no undated DECISIONS.md line number is left
   RUN:   Grep -o -n, case-sensitive, over v13 above A55: "thirteen|round 13|last paragraph|15352|aa067789e|Contract v1"; ".{0,50}(ends? with `Refs|body ends|bodies end|round 12 READY|from round 12|Round 12: \[|in all\b|is READY).{0,40}"; ".{0,80}(lets C3|C3 go|then C3|C3 on the batch head|C3 after).{0,40}"; git show -s --format=%B d922d0d0f; git show <commit>:DECISIONS.md | grep -n "slice S1)" for 46234b00, 88e5c6dff, 6aedfc6c8980ff8dda7abac2bfa8381590d9ced5; git ls-tree 6aedfc6c8980ff8dda7abac2bfa8381590d9ced5 for turn_diff.py and the new test file
   FOUND: C1's body holds `Refs #1535.`, then a blank line and a `Co-authored-by:` line (H2); `slice S1)` at 15352 on 46234b00, 15373 on 88e5c6dff, 15425 on 6aedfc6c8 (H7); neither S2 file exists on 6aedfc6c8, so merging main leaves :963's post-C3 numstat of the two code files against `aa067789e` as it is, while the tracker files move (H8). Second search: is READY :641, :992, :5244 (each count-free: the slice's last round, or conditional on this round's verdict); round 12 READY :5252 (v11's acceptance line) and :5253 (v12's, quoting v11's); in all :95, :5544 (not round counts); from round 12 and Round 12: [ only in A53 (:5806, a v12 record). Third search: :643, :645 (v11's and v10's paragraphs), :957, :959 (Builder briefs v10 and v11), :988, :994 (round 13's and round 12's briefs), :5806 (A53), each history; :992, the round-14 brief's after-line, conditional on its verdict. First search: A57
   HOLDS: yes; the C3 message file was not read in this call (round 14's criterion (d) states by content what it must contain)
A57 CLAIM (v13): every hit of the first search of A56 above A55 is correct as written or history kept verbatim; the hits in A55 to A58 are this record's own text
   FOUND and HOLDS, by term:
          thirteen: correct: :992 (the round-14 brief quoting Q-K1's v12 phrase, and its term list), :5269 (v13's counts quoting the change); history: :5 (v12 header), :988 (round 13's brief), :5253 (v12's acceptance line, its record of v12's change against round 12's tree), :5269's v12 counts (`twelve` to `thirteen`)
          round 13: correct: :4 (v13 header: round 13's finding and its brief kept), :20 (`Kind`: round 13's finding), :990 (the v13 note), :992 (round 13's tree, its brief, R13-1's account, the term list), :5254 (the v13 line: round 13's tree); history: :5 (v12 header), :988 (round 13's brief, its title and after-line), :5793 (A51), :5806 (A53), :5810 (A54), :5813 (v12's not-verified sentence)
          last paragraph: history: :988 (round 13's brief, the check v13 drops, with the v13 note at :990); correct: :992 (the term list). v12's :5248 clause is deleted (H9)
          15352: correct as dated: :5333 (section 15, read on the S1 checkout `G:\tmp\pr-ad1332s1`, main 46234b00, where `slice S1)` is at 15352); correct: :992 (the term list). v12's undated :5211 is deleted (H7)
          aa067789e: correct as written (a commit id, which does not move, and no line number): :641 (item 4's record of the batch head), :645 (v10's paragraph), :685 (section 5, v10), :963 (v10's check; its post-C3 numstat covers the two code files, A56); history: :998 (round 11's brief), :5537-5540 and :5551-5553 (section 15's v10 rows, read through git show on the head), :5744 (A44); correct: :992 (the term list). v12's tracker check (:5239) is anchored to `C3^ C3` (H8)
          Contract v1: history: :988 (round 13's brief quoting the v12 sentence it asked for), :994 (round 12's brief quoting v11's); correct: :992 (the term list). The C3 body's v11 sentence (v12 :640) is replaced (H4)
A58 CLAIM (v13): Q-1, Q-18 and Q-K2 are byte-identical to v12's, Q-K1 differs in one phrase of its REPLACE line, and no anchor changed
   RUN:   the Edit calls of this amendment: no old string lies inside the Q-1 fence, the Q-18 fence or the Q-K2 block; the one Q-K1 edit replaced "130 mutants; thirteen review rounds, and the Linux CI as the POSIX evidence." in its REPLACE line; Grep "^```" -n over this contract after the last edit above A55
   FOUND: Q-1 :1020 (```python) to :1933; Q-18 :2467 (```python) to :5150; Q-K1 SEARCH :5155-5158, REPLACE :5160-5168; Q-K2 SEARCH :5173-5175, REPLACE :5177-5189; each 5 lines below v12's (1015, 1928, 2462, 5145), the header's line and section 8's two lines with their blanks
   HOLDS: yes by the edit record; the blob check of round 14's item (1) is the executed proof, and the orchestrator's offsets script checks the fences
```

Not verified in this call: the 2026-12-21 draft's checkout HEAD (taken from the brief then; the base tree is verified above); Windows `os.path.realpath` on a long path with long-path support off (T25's premise states it); the cost of a 10,000-line comparison (B5 measures it); whether `CredentialStore` reads are safe from a worker thread beyond the lines cited (`mask_text` returns `MASKING_FAILED_TEXT` on any failure either way); AD-1240's `store_tool_result` shape (from `nextq2` on main `feba719de`); whether the event log stores the `build_generated` payload (the turn diff adds at most 98,304 bytes to it). Round 2: T37's sizes (the event's own fields of about 257,440 bytes at 1,080 lines and 264,600 at 1,110, the room of about 4.5 KB) are read from the probe's 238,423 bytes at 1,000 lines and its 119 JSON bytes a line, not measured; T37's premise lines check them; whether `_run_scoped` converts an exception raised out of `_execute_one_tool` into a result (T42's M64 is killed either way: the run then ends before its last step); the masker the native build's executor holds being the runtime's one (`finalize.py:1021`, `:6223-6236` read only as far as the grep lines). Round 3, derived by reading and not run: T36's and T50's cut arithmetic (body 40 characters kept, the whole text about 215 of 300), T26's `1_000 <= bound <= 9_999` premise with the coverage sentence added (about 1,950 bytes), T44's left-out form fitting one byte under the whole hand-back, T47's literal path on Windows (no component ends in a dot or a space; the 560- and 256-character relative paths assume long-path support, as T25 and T40 do), and the mutants' kills; the oracle and the campaign of record check them. Whether the round-3 candidate's tree `f9b152826107` holds the v2 text of Q-2 to Q-17c byte for byte was not read here (section 4 lets a builder keep those six files only if it does). Round 4, derived by reading and not run: that T44 native-seam's run completes with the test's `SimpleNamespace` runtime and a masker that fails every pass (the reviewer's probe ran the same harness path with a real `SystemConfig` runtime and completed, `probe_real_mask_source_failure.py:24-26`; the premise line checks it), that router-seam's left-out form fits one byte under the whole hand-back with `MASK_PROBLEM` added (the text shrinks by several hundred bytes, the problem adds about 70), T51's read sizes, the mutants' kills, and B6's times; the oracle and the campaign of record check them. PROGRESS.md on `cc8f277e0` was not read line by line beyond the diff's count (Q-K1's anchor is the title line and the blank after it). Round 5 (v5), derived by reading and not run (no Python ran in this call): the census itself (rows C01 to C91 were made by reading Q-1 v5, so the orchestrator's AST script is their first check, and a row it rejects stops the build); every v5 test's premise lines (T55's and T61's masked paths, T56's and T58's shortened forms, T57's 116-character head and its bound of about 191, T59's equal last masks and the 65 counted ordinal attempts, T60's fallback run) and expected values; T53 on Windows (the probe's `CreateFileW` call, reused, ran in round 5's review; its run inside pytest's `tmp_path` was not); the 22 new mutants' kills and the ten re-anchored old texts occurring once; B5 and B6 on the v5 candidate; that no F1 file other than the new one reads a string v5 changes (A23 covers the names; the strings are module-local). The hashes being masked is a choice, not a measurement: a registered value of 8 or more hex characters inside a digest replaces part of it (the conservative side; no test registers one). Round 6 (v6), derived by reading and not run (no Python ran in this call, and no file was hashed: the bridge allows no command that hashes one): the router-seam sizes (the frame about 1,600 bytes, the emptied form about 160 bytes under the text-left-out form, the 62 and 4 bytes M92 moves; each that matters is a premise line, so a wrong reading fails on the correct tree), that `_SelectiveMasker` reaches the native tracker through `ToolExecutor(secret_masker=...)` and the loop's slot as the v5 real masker did (the `hits` premise checks it), that no other component of the native build masks a string equal to the before hash, that `sha256(b"old\n")` and `sha256(b"new\n")` share no 8-hex run (T63's hash cases do not depend on it: a shared run would be masked and settled too), the 4 T63 premises and every new expected value, the 5 new mutants' kills and the discrimination table of section 7, B5, B6 and B7 on the v6 candidate; the oracle and the campaign of record check them. Round 7 (v7), derived by reading and not run (no Python and no test ran in this call, and no file was hashed): every T65 and T66 premise and expected value (section 2e says how each was read, and which to look at first), the sort order of T65's seven shown paths on Windows, T65's and T66's cost (estimated under 3 s), M124's and M125's kills, and that the built `turn_diff.py` equals round 7's (Q-1 was not edited in this call; the build script's lf-sha256 check is the proof); the oracle and the campaign check them. v7b (request `s2r9`; no Python, no test and no hash run in this call): every lane expectation of T65 is a cell of the orchestrator's measured diagnostic, except the class A walk over the router-fit frame under `could-not` and `withheld`, which no run has reached (the left-out sentence and any leaf that fit changed; by reading the sentence holds none of the registered values, and its two-pass settledness is the walk's own check); T65's and T66's other results are the v7 candidate's first run (136 of 138, the two failures being the lane v7b rewrites); the new blob of `turn_diff.py` (its lf-sha256 is not computed here: the Q-1 check of section 8 and the build script's hash give it); that the census, T46 and T62 read the five docstring lines as v7's (A33 by reading; the census script and the campaign are the proof); and the 125 kills on the v7b blob. v8 (request `s2r10`; no Python, no test and no hash run in this call): no line of v8's T65 or T67 has run; each premise is a value the orchestrator's `diag-v8.txt` measured on the v7b candidate, except two by reading, which section 2e names to look at first (that `cover_seen`, computed by the test, equals the module's coverage text, and T67's registered-form line); the width of each new line (counted by hand); the v8 blob and its hash (the Q-1 check of section 8 and the build script give them); that the build script's diff of Q-18 v7b and v8 shows only the lines section 6 names (the Edit calls of this amendment are the record: one each on test lines 2231-2234, 2347, the setup, the walk and the T67 append); the 125 kills on the v8 blob; and the round-9 property (the writers of the key `turn_diff`), which the architect listed by a Grep for the literal only and which the reviewer is asked to enumerate. v9 (request `s2r11`; no Python, no test and no hash run in this call): no line of T68, T69 or T67's new premises has run (section 2f names each premise's source and the line to look at first; the maskers' and the peer diff's premises are measured by round 9's probe on the same construction, the rest are by reading); that `IntentBus(SignalManager())` with a plain-list federation handler runs `broadcast` to its end in a test (the probe ran it with the real bridge); the widths of the new lines (counted by hand, each at most 119); the v9 router blob and the 8 files' sha256 (the build script and the router check give them); the reruns of section 7 (v9); the line numbers `federation/transport.py:312` and `nats_transport.py:303` (round 9's report, not re-read); and which persistence class `BUILD_GENERATED` has in `event_persistence.py` (round 10's item (d)). v10 (request `s2ci2`; no Python, no test and no hash run in this call): every POSIX class of section 2g (by documented semantics and by the decision's reading: no POSIX run exists; the Linux CI run after the repair is the first evidence for the two `real` cases); the orchestrator's Windows measurements (T70 and T71, the file's 149 and 2, the AD-1200 file's 56 under the plugin, the red-before) are taken from the request, not re-run here; how the stand-in plugin `emu_posix_nul.py` is loaded (F1b names it as the orchestrator loaded it); that the rebuilt candidate equals the repair in hand byte for byte (section 8 (v10)'s check is the proof: this call compared the Q blocks with the repair worktree's files by reading, through Grep and Read of both, because the bridge refused `git -C` and a `cd` into it, so no `git diff` of the repair worktree was run); the red-before of T45 `root` and T46 on the head's module (by reading); M128 to M130's kills and the rerun's results; the widths of the new lines (the repair's, unchanged here); and the ledger pair's reaction to C3's tracker lines (F3 decides). v11 (request `s2ci4`; no Python, no test and no hash run in this call): the orchestrator's Windows measurements (the probe `G:\tmp\ci2225\probe_platform_errors.py`: `open` of a directory, `os.stat` under a regular file, a 300- and a 255-character component, the symlink privilege) and round 11's (T71 `real` at line 2676, `_wire_bytes` strict, the job's `--log-failed` lines) are taken from the request and the round-11 report, not re-run here; the red-before of exactly 4 cases is decision `s2ci3`'s record of the campaign rerun; a Windows path past the total-length limit and ELOOP on any platform (no run exists; the contract says so where it states them); the POSIX classes still rest on reading and on documented semantics, and on POSIX the evidence for CI-2's repair is the next CI run's T71 `real` case (and for CI-1's the AD-1200 nodes and T70 `real` in that run), which this call cannot see; the rebuilt candidate's blobs (this call read the v10 candidate's staged tree `00c8a07e8`, not `G:\tmp\bld-ad1332s2r12`, which does not exist yet: section 8's blob check (v11) is the proof); the contract's own hash (the bridge allows no command that hashes a file; its line count is reported instead); the C3 message file (the orchestrator's; not read here); whether the ledger pair changes when Q-K1 and Q-K2 change (F3 decides). v12 (request `s2ci6`, decision `s2ci5`; no Python, no test and no hash run in this call): the rebuilt candidate `G:\tmp\bld-ad1332s2r13` (it does not exist yet; round 13's items (1) and (2) are the proof of its blobs and its delta); that the candidate's `scripts/gen_ad_ledger.py` equals the base's (the orchestrator's reading; this call read `88e5c6dff` and `6aedfc6c8`); the C3 message file and its v12 paragraph (the orchestrator's; not read or edited here); the orchestrator's `audit\scan_msg.py` and `audit\check_offsets.py` (outside the repository; the stems are named from request `s2ci6`); how the applier treats the backticked stem names this contract must hold to name the rule; the contract's own hash (the bridge allows no command that hashes a file; its line count is reported instead); whether the ledger pair changes when Q-K1 changes (F3 decides). v13 (request `s2ci8`, decision `s2ci7`; no Python, no test and no hash run in this call): the rebuilt candidate `G:\tmp\bld-ad1332s2r14` (it does not exist yet; round 14's items (1) and (2) are the proof of its blobs and its delta); round 13's tree `049e387d2c1ad358d97d95a2b32c03a55f92b770` and round 13's report (taken from the request and decision `s2ci7`, not read here); the C3 message file (the orchestrator's; not read or edited here; round 14's criterion (d) states by content what it must contain); the orchestrator's `audit\scan_msg.py` and `audit\check_offsets.py` (outside the repository); the contract's own hash (the bridge allows no command that hashes a file; its line count is reported instead); whether the ledger pair changes when Q-K1 changes (F3 decides).

## 17. Prior Art and Blind Spots

- **OpenAI Codex `TurnDiffTracker`** (`codex-rs/core/src/turn_diff_tracker.rs`, read through WebFetch 2026-12-21): the baseline is captured lazily at a file's first touch from the content each applied patch reports; it never reads the workspace at diff time; it records git blob ids (SHA-1) for the index lines; it detects renames; it does not normalise line endings; a non-exact delta invalidates the whole tracker for the turn. **Absorbed:** the baseline at first touch and the turn as the unit. **Adapted:** the disk is read at both ends, since `write_file` and `edit_file` report no delta (P5); a failure marks the diff incomplete instead of dropping it. **Rejected:** SHA-1 blob ids (the issue asks for content hashes, and S1's engine uses SHA-256); raw line endings (`edit_file` translates them on its default path, so a raw comparison would show whole-file changes). **Considered, left for later:** rename detection.
- **`git diff` against HEAD:** rejected (section 2).
- **Internal:** `docs/research/codex-harness-absorption.md:36-37` names this AD (cited by S1; not re-read here). `nextq2` sections 1-3 supplied the premises; its picks stand except D1's handling of a failed write (changed, with the reason) and D4's `execute_approved_build` (unchanged, P6).
- **Blind spots found and absorbed:** the diff as a second route to bytes `edit_file` and `write_file` read or write without a read policy (D3: withheld, no hash); secrets in context lines (masked); a failed call that leaves a file changed (hashes only); line-ending translation by the old tools (lines without endings, notes); goldens and key pins of `run_build`'s result (the key only when a tracked tool ran); the loop's method cap (a slot).
- **Blind spots found in review round 1 and absorbed:** the consumer's wire bounds (the event stream drops a whole event over 65,536 characters in one string or 256 KiB a frame: D2a); secrets in paths, not only in content (D3); a non-string path the tools coerce (D1, `str(path)`); a failed call after or before a succeeded one (D1); `difflib`'s cost on the event loop (D2b); baseline bytes kept after `finish` (D3); one-sided entries losing their BOM and ending facts (D2); a read policy whose roots change during the turn (D3); tracker failures reported as complete (D3).
- **Blind spots found in review round 2 and absorbed:** the event's own fields, unbounded, share the frame with the diff (D2c: fit to the room measured on the actual event); a shortened path losing what made it unique (D2a: the SHA-256 start in the name); raised invocations and unreadable results after a success (D1); a worker job for every call (D2b); generated sentences outside the masking pass (D3). Swept with them, before building: every byte the frame adds around the data (the 23-character longest float, the 32-hex generation, the largest sequence, `,"turn_diff":`), the escapes JSON adds (`\n` is two bytes; measured, not counted), `ensure_ascii` (the stream uses `False`, measured as it does; the NATS reply uses `True`, D2c's paragraph); identity under masking (two paths differing only inside one secret written in two forms can show alike: recorded); every failure path of a call (returned error, raise, unreadable result, cancellation, a worker pool that refuses: D1, T42); every string leaving `turn_diff.py` and the router's fit (T43, T44); every added operation on the loop's path (one set test per call; one awaited job per tracked call; the router's two measures only for a native build's result).
- **Blind spots found in review round 3 and absorbed, as five rules (section 2a):** the log as a second consumer of what the hand-back masks (an exception's message names its file); completeness of a masking that failed; identity between a literal path and a shortened one; a flag lost between the shortening and the bounds; one unreadable target costing a call's other keys; the coverage sentence lost by the byte bound's and the fallback's forms; the tracker's size. Swept with them, before building: every site of each family (the census tables), not only the reviewer's cited lines; a mask that fails for two paths (both `MASK_FAILED_TEXT`: the ordinal keeps them apart); an ordinal that collides with a literal path (the first free ordinal); the router's base `Build pipeline failed` line (not new; the new code cannot feed it an exception).
- **Blind spots found in review round 4, and the design choice behind one of them (section 2b):** a seam typed narrower than its producer's protocol (a str-to-str callable for a masker whose answer carries `failed`) makes every caller translate, and a translation that drops the flag looks like success; the repair is the producer's protocol at the seam, and the doubles of the tests speak it too (a raising fake had modelled a failure production never raises). A size taken before a read is no bound on the read (a file another writer grows). Swept with them, before building: every caller of the two signatures (A21), every test that passed `mask=` (all in the new file), the other readers of `MaskOutcome.failed` (the seam now matches them), the `_logged` census (one `mask` site still, T46), the F1 censuses that read the masker (A22). R4-3 (the sequence ceiling the frame measure assumes) is recorded as the follow-up, not built (section 12).
- **Blind spots found in review round 5, and the design choice behind them (section 2c):** masking a part and then building on it is no masking boundary: a cut, a join or a number can make a value no part held (R5-2, a regression of R3-4's ordinal, and the shape R2-6 and R3-1 had too); the order is reversed everywhere at once (build, then mask last, then check), and a census the build checks holds it, so the next site of the kind cannot be missed silently. A first read that raised must leave a trace, or a later call records a later state as the baseline (R5-1). Any change to a shown path is a change the flag must report, the mask's own included (R5-3). The fallback's own masking can fail too (R5-4). Swept with them, before building: every construction site of the module (the census, 92 sites, not only the four the reviewer cited), the hashes (masked now), the cut marker and the left-out text (masked as part of the text they join), the unbounded ordinal search (bounded at 65 attempts, `_FAILED_PATHS`), a check that a mask settles (one more pass leaves the string unchanged). No external search: an ordering defect inside this module, with no outside analogue that would change the repair.
- **Blind spots found in review round 6 (section 2d):** a check placed only where a string is built assumes that a masking pass of an unbuilt string cannot build a value; it can, since the placeholder and the text after it can form a registered value (R6-1), so the check moves to the one entry every mask passes. A repair that makes one check stronger can make a test's other assertion redundant: v5's checked text masked the adapter flag from T44 (R6-2), and v6's unconditional second pass does the same to `failed-outcome` for M90; section 7's table lists every killer the change touches. A claim about what no real component can do needs a measurement (R6-3). No external search: the defect is local to this module's masking order.
- **Blind spots found in review round 8 (section 2e, v8):** a class listed from recalled texts misses the text no one recalls (the empty string a bound leaves); listing the construction sites instead makes each leaf's class follow from where it was built, and a text that holds no character needs no class. A premise that reads a hit counter proves that a call was made, not what it gave: assert the result before the run and the call after it, with the counter emptied between. No external search: a repair of wording and of test premises, with no outside analogue that would change it.
- **Blind spots found in review round 9 (section 2f, v9):** a writer list by literal search proves who sets a key, not where the value came from; a result that crosses a process or node boundary carries no masker with it, so the consumer must either know the origin or not hand the value on. The gate reads the one local fact that decides whether a foreign result can be in the selection (`forwards_to_peers`), which a peer cannot set, instead of a field the peer writes (`agent_id`). A premise that a registration holds must be asserted on the masker before the run, not inferred from a walk over the forms it yields (R9-2). External prior art considered: the information-flow framing of section 2e (labels travel with data; a value without a label is treated as untrusted) applies as is, so no search was made; the ingress design (a label set at receipt) is #2238's.
- **Blind spot exposed by the Linux CI and the audit after it (section 2g, v10; v11 names each basis):** the review host is Windows only, like the gate's, and Windows hides exception classes only POSIX raises: `ntpath.realpath` catches the NUL `ValueError` (GH-108248, for gh-106242) where `posixpath.realpath` raises it (gh-117596; the CI run 51215996248 showed it, CI-1), and `os.stat` of a path under a regular file gives `FileNotFoundError` (measured on the orchestrator's host) where POSIX gives `NotADirectoryError` (by documented semantics; the audit by reading found it, CI-2). Ten review rounds read the constructor and none ran it on POSIX. **Absorbed:** each such test has a stand-in case that runs everywhere (the red-before proof on Windows) and a real case that runs on POSIX only (T70, T71), and the round-11 brief makes every POSIX claim name its basis (reading, stand-in or the CI run). **Considered, left for the Captain's factory recommendations:** a pre-push Linux focused check (WSL, for example). **Recorded, not built:** ELOOP and ENAMETOOLONG (v11: a 300-character component measured alike on the host; a long total path and ELOOP not measured), the race between the stat and the read, macOS case-folding (section 11). **v11 (round 11, decision `s2ci3`):** a claim about a platform carries its basis, or it reads as evidence it is not: round 11's three findings and E-1 were each a sentence that stated what the code does, a platform's behaviour or a finding's source without the run, stand-in, measurement or reading behind it. No external search: a repair of wording. External prior art: the two CPython issues above, found by one search; no further search, since the repair is the module's own never-raise rule applied to one call.
- **Considered, left for later (round 3):** the base `Build pipeline failed: %s` line logs a build exception with its traceback (`routers/build.py:457`); a build exception's text could name a path, but that line and its exceptions are base behaviour outside S2 (no S2 code reaches it).
- **Blind spots recorded, not built:** another writer's change to a tracked file during the turn appears in the diff (module docstring, `NOT_COVERED`); a call refused before it wrote also withholds its file's text (D1); a path holding a lone surrogate costs the whole diff (D2a); the review-brief half has no production caller until the build lane exists (D4, section 12); the HXI does not show the diff; the work-item route is not armed (agent work writes only by grant).
- **Reference projects:** none relevant is overdue as of 2026-12-21 (A10); no row changes.
