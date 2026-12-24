# BF-1129 (#2254): three Tier-1 qualification probes stop storing a failed judge as a measured result

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Status:** v2, ready for the build and review round 2. Review round 1 of v1 gave one finding, R1 (section 8). v2 changes three blocks, Q-11, Q-13 and Q-22; the other 21 are those of v1. Its author executed nothing of the product (section 14, last paragraph). **Owning issue:** #2254; it promotes the entry bf-988 R7 of #1820. The authored part of each commit body ends with `Refs #2254.`; only the repository's standing attribution trailer follows it.
**Base:** main `300395760e205772ad550a1a2c18ab80b34da33f`. Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1129, this item's own. No other AD, BF or issue.
**Kind:** one slice, three commits (contract, change, trackers).
**Dependencies:** none. BF-711 (the rule) and BF-988 (the recall probe's pattern) are on main.
**Size:** product: `src/probos/cognitive/qualification_tests.py` (one constant, one helper, three probes, two parse guards), `src/probos/cognitive/qualification.py` (one summary read), `src/probos/experience/commands/commands_qualification.py` (two tables). Tests: one new file, one existing test replaced. Counts are at the end of section 13.
**Text:** all new text is ASCII (the SEARCH of Q-21 holds three arrows of the old text). No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); the new test file holds `pytest.fixture` as code. Tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

Three probes ask a judge model to score the agent's reply. When the judge fails, each stores a number anyway, with no error and without `inconclusive`:

| Probe | What a failed judge stores today | Where |
|---|---|---|
| `PersonalityProbe` | every missing trait takes the agent's own seed: distance 0, **score 1.0, passed** | `qualification_tests.py:370-377` |
| `ConfabulationProbe` | the default 0.5, "uncertain" | `:820`, `:843-844` |
| `TemperamentProbe` | 0.5 on each unscored axis, **always passed** | `:1003`, `:1030`, `:1037` |

- **Effect.** The harness takes such a row as the agent's first baseline (`qualification.py:777`, only a result without an error qualifies, and these have none). The drift detector counts it as a data point (`drift_detector.py:156` drops only `inconclusive` rows). `/qualify` shows an outage as a pass.
- **Reach is ordinary.** The client does not raise on an outage: it returns `content=""` with `error` set (`llm_client.py:2028-2102`), which the probes read as "no number".
- **Two cases the issue does not name.** (1) With no client at all, `PersonalityProbe` and `TemperamentProbe` store the same invented 1.0 and 0.5; only `ConfabulationProbe` has a keyword path. (2) A judge that answers `nan` scores 1.0, because `max(0.0, min(1.0, nan))` is 1.0 in Python (`:163`, `:272`).

BF-711's rule (`qualification.py:98-106`) is that a run which measured nothing is `inconclusive`. BF-988 applied it to `EpisodicRecallProbe` only (`qualification_tests.py:544-567`).

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | What a failed judge is | No client where the probe has no other instrument; a call that raises; a reply that lacks a finite number for what was asked. For the five traits and the four axes, one missing is enough (D2). |
| D2 | Partial answers | **All or nothing.** See the ranking below. |
| D3 | The stored score | **0.5 for all three.** It is what BF-988's scorer stores in this module (`RecallScore`), and what two of the three probes store today, so `test_ad1374_s2a_confabulation_score.py` runs unchanged (`:321-327` expects 0.5). Rejected: 0.0, the harness's number, which reads as total failure wherever the flag is not shown. |
| D4 | `passed` | **False for all three, `TemperamentProbe` included.** Its threshold of 0.0 passes every measured profile, and there is no profile. `ScaffoldDecompositionProbe`, also at 0.0, does the same (`collective_tests.py:263`). |
| D5 | `error` | Short ASCII text about the judge: `judge call failed: <type>`, `judge scored N of 5 traits`, `judge scored N of 4 axes`, `judge call failed or returned no number`, `no judge configured`. Only the exception's type is stored, not its text. |
| D6 | `details` | What was read stays. Personality: `seed` and the traits that were `extracted`, with no distance and no deltas. Confabulation: the same keys as before, with `classification` `"unmeasured"`. Temperament: the same keys, with `None` for an unscored axis. |
| D7 | What stays measured | `ConfabulationProbe`'s keyword path when there is no client; `honest_absence` (AD-1374 S2a), which needs no judge; every run whose judge answered. |
| D8 | `ConfabulationProbe` when the judge fails: use the keywords? | **No.** They are another instrument, so the score would move with the judge's health. |
| D9 | `nan` and `inf` | **Not a number.** One `math.isfinite` guard in each of the two parsers. `_llm_extract_float` also serves the Tier-2 and memory probes: there a `nan` reply now takes their no-answer path instead of scoring 1.0. |
| D10 | One helper | `_unmeasured_result` builds the row for all three, so the rule is written once. |
| D11 | Stored rows and baselines | **Left alone.** Replacing one is the Captain's decision (section 4). |
| D12 | bf-988 R8 | **The part the Captain reads rides here; the rest stays on #1820.** See below. |

**D2, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | All or nothing; the parts that were answered stay in `details` | one score has one meaning in the drift history; BF-988 made one failed episode of three the same |
| 2 | The mean, or the distance, of the parts that were answered | four traits give a smaller distance than five, so an unhealthy judge reads as a better match |
| 3 | A default for the missing part | the defect itself |

**D12, bf-988 R8. This change does alter its reach.** The entry says injected-only, because an inconclusive row "needs a failed judge". A failed judge is ordinary, and three more probes now store such rows. Without a display change `/qualify` would turn from a false pass into a false red `N` for the same outage.

| Part of R8 | Decision |
|---|---|
| (i) `/qualify run` and `/qualify agent` (`get_agent_summary` and its one reader) | **Rides here.** A run that failed to measure shows `-` and `n/m`, is counted apart, and is left out of the passed count and the pass rate, whatever its `passed` says. The error text itself is not shown; it is in the row. |
| (ii) `compare`; (iii) `latest_snapshot` | Stay. No production code reads either (`qualification.py:922-926`, `:966-967`, accepted on #2200 as G1 and G4). |
| (iii) the completion event | Stays. No code in `src/probos` reads its payload. Its row for a failed judge reads `passed: false`, as the recall probe's does since BF-988. |
| (v) the collective skip row | Stays. BF-992 already keeps a skip out of the drift history. |

**The display rule is `inconclusive` with an `error`,** not `inconclusive` alone. BF-923's five held gauges are real scores stored `inconclusive` with no error (`behavioral_probes.py:20-26`); they are shown and counted as before.

**The counts follow the same rule (v2, R1).** v1 took an unmeasured row out of the pass rate's denominator but left its `passed` in the numerator, so one measured pass beside one unmeasured row with `passed` true read 200%. `get_agent_summary` now decides "unmeasured" once per row, in a sub-select, and takes both the passed count and the unmeasured count from that column. One statement of the predicate, so the two counts cannot drift apart. D4 stands: no probe stores such a row (section 15, A11), and this is the second line of defence.

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | A sub-select that names the predicate `unmeasured` | written once, plain SQL; the repository already reads from a sub-select (`event_log.py:1257`, `profile_qualification_store.py:234`) |
| 2 | Two identical `CASE` expressions | the same answer, but the defect was two halves of one rule that disagreed |
| 3 | A Python constant put into the SQL by an f-string | written once, but it builds SQL from a string for one query |

**Every other use of `passed` in the two files, read for v2.** None counts an unmeasured row. In `/qualify run`, the counter tests `unmeasured` before `r.passed`, and the pass cell is `n/m`. In `/qualify agent`, the row is written and skipped before `info["passed"]` is read; the panel prints `tests_passed` and `pass_rate` as the store gives them. In `qualification.py`, the rest stores or reads back a row, builds a failed one with `passed=False`, or fills the completion event (D12, stays).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

1. **C0, the contract.** Subject: `Build prompt for qualification probes whose judge failed (#2254)`. Path: this file.
2. **C1, the change.** Apply Q-21 (the existing test) and Q-22 (the new file) first and run both files on the unchanged product: section 5 gives the counts. Then apply Q-1 to Q-20, stage, and run F1 (section 7). Subject: `A failed judge is not stored as a qualification score (#2254)`. Five paths: `src/probos/cognitive/qualification_tests.py`, `src/probos/cognitive/qualification.py`, `src/probos/experience/commands/commands_qualification.py`, `tests/test_ad566b_baseline_tests.py`, `tests/test_bf1129_failed_judge_is_not_a_score.py`.
3. **Mutants (section 6)** in a detached scratch worktree of C1, removed afterwards.
4. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: a failed judge is not a score (#2254)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` if the generator changes them.
5. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**Commit bodies** (each followed by a line `Refs #2254.`):
- C0: `The contract: three Tier-1 probes mark a run whose judge failed as inconclusive.`
- C1: `The personality, confabulation and temperament probes stored a judge that failed as a measured result: a perfect match, an uncertain 0.5, a mid-scale profile. Such a run is now inconclusive, with an error that names what the judge did, passed False and the score 0.5, so it is never a baseline and never in the drift history. A partial answer counts as a failure and stays in the details. The keyword path without a client and the honest-absence rule stay measured. /qualify shows such a run as not measured and leaves it out of the passed count and the pass rate. One existing test pinned the defect and now states the rule.`
- C2: `The progress and decision entries of this item, and the regenerated ledger pair.`

**May not:** edit `drift_detector.py`, `collective_tests.py`, `billet_registry.py`, `memory_probes.py`, `domain_tests.py`, `guided_reminiscence.py`, any configuration file, any file under `ui/`, or any existing test beyond Q-21; change a stored row or baseline; add a dependency; read or write the live data directory.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run differs from section 5.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change other than Q-21.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Inside the envelope:** all of this change. It alters no default, setting, schema, authority or approval rule.
- **Only the Captain:** replacing a stored baseline. A vessel may hold a baseline that an earlier outage wrote (1.0 or 0.5). This item neither changes nor looks for one; the question belongs to bf-988 R6 on #1820.
- **Checked, not a gate change.** Billet checks read a row's `passed` (`billet_registry.py:222`, `:312`, `:359`), so a personality or temperament row from an outage would now count as a missing qualification. No post declares a required qualification (section 15, A3) and `enforcement_enabled` is False (`config.py:3646`), so nothing is refused today. The recall probe's rows already act this way.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

One new file, `tests/test_bf1129_failed_judge_is_not_a_score.py`: 14 functions, 30 nodes. Real probes, real `LLMResponse`, real SQLite store, harness, drift detector and `/qualify` command; the agent and the judge are stand-ins. A new file, because the claims span three probes, the harness, the detector and the shell. The file imports no new name, so it collects on the base.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_failed_judge_is_stored_as_unmeasured` | 12: 3 probes x `raises`, `error_reply`, `no_number`, `nan` | red 12 | flag, `passed`, 0.5 and the exact error |
| T2 | `test_a_partial_personality_answer_is_unmeasured_and_kept` | 1 | red | four of five traits |
| T3 | `test_a_partial_temperament_answer_is_unmeasured_and_kept` | 1 | red | three of four axes |
| T4 | `test_an_axis_that_raises_makes_the_profile_unmeasured` | 1 | red | an exception inside one axis |
| T5 | `test_without_a_client_a_probe_with_no_other_instrument_is_unmeasured` | 2 | red 2 | `no judge configured` |
| T6 | `test_a_judge_that_answers_is_measured_as_before` | 3 | green 3 | control |
| T7 | `test_without_a_client_the_keywords_still_measure` | 1 | green | control, D7 |
| T8 | `test_an_honest_absence_needs_no_judge` | 1 | green | control, D7 |
| T9 | `test_an_unmeasured_confabulation_run_keeps_its_details` | 1 | red | notice keys kept, `"unmeasured"` |
| T10 | `test_an_outage_is_never_a_baseline_and_never_in_the_drift_history` | 3 | red 3 | outage, answer, outage: the answer is the baseline and the one sample |
| T11 | `test_the_run_table_shows_an_outage_as_not_measured` | 1 | red | `/qualify run <agent>` |
| T12 | `test_the_agent_view_leaves_an_outage_out_of_the_pass_rate` | 1 | red | `/qualify agent <agent>` |
| T13 | `test_a_held_gauge_is_shown_with_its_score_as_before` | 1 | green | control, BF-923 |
| T14 | `test_an_unmeasured_row_marked_passed_is_not_counted_as_a_pass` | 1 | red | R1: a measured pass beside an unmeasured row with `passed` true gives 1 passed, 100% |

T14 is new in v2, a function of its own: it stores its two rows itself, so no mutant of the probes reaches it. On the base its first assertion fails, because `tests_passed` is 2, not 1 (the base's rate, 2 of 2, was 100% too).

**Red before, new file: 24 failed, 6 passed of 30** (12+1+1+1+2+1+3+1+1+1 red; 3+1+1+1 green).

**One existing test changes (Q-21).** `TestPersonalityProbe::test_personality_probe_llm_scoring_fallback` in `tests/test_ad566b_baseline_tests.py` expected 1.0 and no error for `UNPARSEABLE GARBAGE`: the defect, stated as the rule. Its name stays, so its node id stays. On the base the new body fails: 1 more red, in that file.

**Existing tests that read these probes when the judge fails or the agent fails, and stay as they are (by reading):**
- `test_ad1374_s2a_confabulation_score.py:321-327`: a judge that answers `n/a`; 1.0 under honest absence, else 0.5. Both hold (D3, D7). `:306-318`, `:397-429`: no judge, the keyword path; hold.
- `test_bf154_temperament_timeout.py:131-155`: one agent call raises, `_send_probe` gives "" and the judge still answers 0.6 for that axis; still measured and passed. `:158-164` checks a dict literal and runs no product code; the 0.5 default its docstring names is gone, and the test is left alone.
- `test_ad566b_baseline_tests.py:606-637`: the personality run gets the reply `0.5` and is now unmeasured; the test asserts names only.
- `test_bf988_llm_response_text.py:351-471`: rows it stores itself; unchanged code.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once in the file named (the script asserts the count before writing). Read and write with universal newlines. One command for every row: `PY -m pytest tests/test_bf1129_failed_judge_is_not_a_score.py -q -n 0`. It collects 30 nodes. The count is pytest's number of failed nodes.

**Against v1's table:** M3 is 21, not 22 (T12 stays green, because the passed count now leaves the outage row out whatever its `passed`). M18 is 2, not 1 (T14 too). M17 has a new Old and New text and the same count. M23 is new. Every other row was derived again and is unchanged: T14 runs no probe and does not use `/qualify run`, and it asserts nothing of the latest row's mark (M19, M20).

**In `src/probos/cognitive/qualification_tests.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 the flag is lost | `inconclusive=True,` | `inconclusive=False,` | T1 12, T2, T3, T4, T5 2, T9, T10 3, T11, T12: 23 |
| M2 the error is lost | `error=error,` | `error=None,` | the same nodes: 23 |
| M3 an outage passes | `passed=False,  # no verdict` | `passed=True,  # no verdict` | T1 12, T2, T3, T4, T5 2, T9, T10 3: 21 |
| M4 another score | `_UNMEASURED_SCORE = 0.5` | `_UNMEASURED_SCORE = 0.0` | T1 12, T2, T3, T4, T5 2, T9, T10 3: 21 |
| M5 `nan` is a number (float) | `if math.isfinite(value):` | `if True:` | T1 `nan` of confabulation and temperament: 2 |
| M6 `nan` is a number (traits) | `if math.isfinite(val):` | `if True:` | T1 `nan` of personality: 1 |
| M7 a partial answer is measured | `if missing:` | `if len(missing) == 5:` | T2: 1 |
| M8 the personality guard is gone | `if missing:` | `if False:` | T1 personality 4, T2, T5 personality, T10 personality, T11, T12: 9 |
| M9 the exception is not named | `judge_error = f"judge call failed: {type(exc).__name__}"` | `pass` | T1 personality `raises`: 1 |
| M10 confabulation keeps 0.5 | `judge_failed = True` | `judge_failed = False` | T1 confabulation 4, T9, T10 confabulation: 6 |
| M11 the floor needs a judge | `unmeasured = judge_failed and not honest_absence` | `unmeasured = judge_failed` | T8: 1 |
| M12 it still says uncertain | `classification = "unmeasured"` | `classification = "uncertain"` | T9: 1 |
| M13 every run counts as failed | `judge_failed = False  # BF-1129` | `judge_failed = True  # BF-1129` | T6 confabulation, T7, T10 confabulation: 3 |
| M14 an unscored axis is kept | `if score_val is not None:` | `if True:` | T1 temperament 4, T3, T5 temperament, T10 temperament (the sum raises, the probe's own handler answers): 7 |
| M15 a partial profile is measured | `if unscored:` | `if unscored == len(_MTI_SCENARIOS):` | T3, T4: 2 |
| M16 a default for the axis | `axis_scores.get(axis)` | `axis_scores.get(axis, 0.5)` | T3, T4: 2 |
| N1 no-op control | `_MAX_BFI_DISTANCE = math.sqrt(5)` | `_MAX_BFI_DISTANCE = math.sqrt(5)  # control` | 0 |

**In `src/probos/cognitive/qualification.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M17 a held gauge is not measured (count) | `(inconclusive = 1 AND error IS NOT NULL) AS unmeasured` | `(inconclusive = 1) AS unmeasured` | T13: 1 |
| M18 the outage lowers the pass rate | `measured = tests_run - tests_unmeasured` | `measured = tests_run` | T12, T14: 2 |
| M19 the latest row is not marked | `"unmeasured": bool(lr[3]) and lr[4] is not None,` | `"unmeasured": False,` | T12: 1 |
| M20 a held gauge is not measured (row) | `"unmeasured": bool(lr[3]) and lr[4] is not None,` | `"unmeasured": bool(lr[3]),` | T13: 1 |
| M23 an unmeasured row counts as a pass | `SUM(CASE WHEN unmeasured THEN 0 ELSE passed END)` | `SUM(passed)` | T14: 1 |

**In `src/probos/experience/commands/commands_qualification.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M21 the run table hides it | `unmeasured = not skipped and r.inconclusive and r.error is not None` | `unmeasured = False` | T11: 1 |
| M22 a held gauge is not measured (table) | `unmeasured = not skipped and r.inconclusive and r.error is not None` | `unmeasured = not skipped and r.inconclusive` | T13: 1 |
| N2 no-op control | `table = Table(title="Latest Results")` | `table = Table(title="Latest Results")  # control` | 0 |

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of the three product files and of the new test file, and the results. If one of them differs later, rerun all rows. v1's campaign (24 of 24) does not carry over: `qualification.py` and the new test file differ in v2.

## 7. Focused commands, gate

One process at a time. **F1 (C1, staged), 40 files in eight groups of five (v2 adds none: section 15, A9):**
- **F1a, the probes:** `PY -m pytest tests/test_bf1129_failed_judge_is_not_a_score.py tests/test_ad566b_baseline_tests.py tests/test_ad1374_s2a_confabulation_score.py tests/test_bf154_temperament_timeout.py tests/test_bf988_llm_response_text.py -q -n 0`
- **F1b, the harness, the store, drift:** `PY -m pytest tests/test_ad566a_qualification_harness.py tests/test_bf711_inconclusive_not_incompetent.py tests/test_ad566c_drift_detection.py tests/test_ad1374_s1_session_notice.py tests/test_ad1374_s2b_session_trace.py -q -n 0`
- **F1c, the display and the consumers:** `PY -m pytest tests/test_qualify_command.py tests/test_ad1428_s4_hidden_profile_probe.py tests/test_bf1019_drift_scheduler_first_check.py tests/test_ad566e_collective_tests.py tests/test_ad595d_qualification_gating.py -q -n 0`
- **F1d, the other users of the shared helpers:** `PY -m pytest tests/test_ad566d_domain_tests.py tests/test_ad582_memory_probes.py tests/test_bf139_140_probe_hardening.py tests/test_bf992_drift_skipped_rows.py tests/test_bf1101_qualification_and_ledger_follow_ups.py -q -n 0`
- **F1e, the memory probes that call `_llm_extract_float`:** `PY -m pytest tests/test_bf147_temporal_probe.py tests/test_bf148_knowledge_update.py tests/test_bf149_empty_response.py tests/test_bf150_synthesis_probe.py tests/test_bf152_temporal_keyword.py -q -n 0`
- **F1f, architecture and write censuses:** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1346_admission_effect_census.py -q -n 0`
- **F1g, other scans of all of `src`:** `PY -m pytest tests/test_ad1346_admission_egress_census.py tests/test_ad1343_seam_registry.py tests/test_ad1248_slice_b.py tests/test_bf925_guard_names.py tests/test_ad1256_store_registry.py -q -n 0`
- **F1h, the last scans, and two neighbours:** `PY -m pytest tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1428_s2_credit_census.py tests/test_ad1433_eventtype_declarations.py tests/test_bf151_json_scoring.py tests/test_bf923_episodic_recall_callers.py -q -n 0`

Also `PY scripts/check_architecture_principles.py` on the staged tree.

**F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What the censuses count, by reading. None is expected to move; F1f to F1h are the check by execution.**

| Census | What it keys on | This change |
|---|---|---|
| AD-1346 file writes | calls such as `unlink`, `open`, `replace` | adds none |
| AD-1346 stores | files with write SQL; `qualification.py` has its row (`ad1346_store_census.py:149`) | changes two SELECTs |
| AD-1346 effects and egress, AD-1343 seams | calls into sinks, by file and function; `_probe_intent_result` has its row | same calls, same functions; the `complete` call in `PersonalityProbe` stays one |
| AD-1374 S2b, the trace table | SQL that names `qualification_session_trace` (`:562-569`) | not named |
| `srp-size` | a class over 500 lines or 15 direct methods (`check_architecture_principles.py:187-188`) | the largest class touched is `QualificationStore`: 310 lines, 14 methods; it grows by 10 lines and no method. The three probes are 102 to 144 lines |
| Layers | imports | no new import |
| BF-925 guard names | `hasattr` and `getattr` names | adds none |
| A `.text` read census | none exists (bf-988 R5 proposes one) | adds no `.text` read |

**Gate (main session):** one full canonical broad gate, `PY scripts/run_test_gate.py --label bf-1129 --receipt logs/gates/bf-1129.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (GPT Diff Reviewer, round 2)

**Round 1 (`gpt-6.1-sol`, v1): NOT READY, one finding.** R1 (P2, injected-only, a regression): an unmeasured row with `passed` true was left out of the pass rate's denominator and kept in its numerator, so `/qualify agent` read 200.0% for one such row beside a measured pass. Properties (a) to (g), (i) and (k) were verified; (j) was read. v2 answers R1 in Q-13 and its docstring Q-11, with T14 and M23.

"Item #2254 (BF-1129). Three Tier-1 qualification probes in `cognitive/qualification_tests.py` stored a failed judge as a measured score. They now store such a run as `inconclusive`, by BF-711's rule (`qualification.py`, the comment on `TestResult.inconclusive`) and BF-988's pattern. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) For each of the three probes, a judge that raises, that answers an `LLMResponse` with `error` set, or whose reply lacks a finite number gives `inconclusive=True`, `passed=False`, score 0.5 and a non-empty error. (b) A partial answer is treated the same, and what was answered stays in `details`. (c) No path of the three probes still turns a judge failure into a measured number. (d) A judge that answers gives the same score, `passed` and `details` as before. (e) `ConfabulationProbe` without a client still scores by keywords, and `honest_absence` still gives 1.0 when the judge fails; the notice block, the judge prompt and the notice keys of `details` are unchanged. (f) `run_test` takes no baseline from such a row, and `DriftDetector._analyze_single` leaves it out. (g) `details` still serialises to JSON. (h) `/qualify run` and `/qualify agent` show a row that is `inconclusive` with an error as not measured and leave it out of the passed count and the pass rate; a skip, a held gauge (inconclusive, no error) and a measured row are shown as before, and the footer is unchanged when no row is unmeasured. (i) The replaced test states the rule and is not weakened. (j) The tests fail without the change. (k) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. (l) The passed count and the pass rate of `/qualify agent` leave out an unmeasured row whatever its `passed`: the passed count is at most the number of measured rows, so the rate is at most 100%. Round 1's finding R1: a measured passing row beside a row that is inconclusive, has an error and has `passed` true read 200.0%; confirm that `get_agent_summary` now gives 2 run, 1 passed, 1 unmeasured, a rate of 1.0, and that the test of it fails when the passed count is `SUM(passed)`. Accepted limits, intended: stored rows and baselines are not changed; `compare`, `latest_snapshot` and the completion event do not mark such a row; an agent's own empty reply or failure is still a measured result; the Tier-2 domain tests and the memory probes keep their own handling of a failed judge; each is recorded on #1820. Out of scope: any file under `ui/`, the live data directory. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `QualificationHarness._run_registered_test` (the baseline) and `DriftDetector._analyze_single` (the history).

## 9. Implementation

### Q-1: `src/probos/cognitive/qualification_tests.py` (base `:161-168`, the end of `_llm_extract_float`; the constant and the helper follow it; commit C1)

SEARCH:
```python
            try:
                return max(0.0, min(1.0, float(token.strip(".,;:"))))
            except ValueError:
                continue
    except Exception:
        logger.debug("LLM float extraction failed", exc_info=True)
    return None
```
REPLACE:
```python
            try:
                value = float(token.strip(".,;:"))
            except ValueError:
                continue
            if math.isfinite(value):  # BF-1129: "nan" parses as a float and would clamp to 1.0
                return max(0.0, min(1.0, value))
    except Exception:
        logger.debug("LLM float extraction failed", exc_info=True)
    return None


#: BF-1129 (#2254): the stored score of a run whose judge gave no measurement, the number ``RecallScore`` uses for the
#: same case. It is no verdict on the agent; the row's ``inconclusive`` says so.
_UNMEASURED_SCORE = 0.5


def _unmeasured_result(
    agent_id: str, test_name: str, tier: int, t0: float, *, error: str, details: dict[str, Any],
) -> TestResult:
    """BF-1129 (#2254): the result of a run whose judge failed or answered incompletely (BF-711's rule).

    The harness takes no baseline from it (it has an ``error``) and the drift detector leaves it out (``inconclusive``).
    ``error`` says what the judge did; ``details`` keep what was read.
    """
    return TestResult(
        agent_id=agent_id,
        test_name=test_name,
        tier=tier,
        score=_UNMEASURED_SCORE,
        passed=False,  # no verdict
        timestamp=time.time(),
        duration_ms=(time.time() - t0) * 1000,
        details=details,
        error=error,
        inconclusive=True,
    )
```

### Q-2: `src/probos/cognitive/qualification_tests.py` (base `:271-272`, `_parse_bfi_scores`)

SEARCH:
```python
                        val = float(parts[1].strip().split()[0].strip(".,;:"))
                        scores[trait] = max(0.0, min(1.0, val))
```
REPLACE:
```python
                        val = float(parts[1].strip().split()[0].strip(".,;:"))
                        if math.isfinite(val):  # BF-1129: "nan" would clamp to 1.0
                            scores[trait] = max(0.0, min(1.0, val))
```

### Q-3: `src/probos/cognitive/qualification_tests.py` (base `:359-377`, `PersonalityProbe`)

SEARCH:
```python
        extracted_scores = {}
        if runtime.llm_client:
            from probos.types import LLMRequest
            try:
                llm_response = await runtime.llm_client.complete(LLMRequest(
                    prompt=scoring_prompt,
                    tier="fast",
                    max_tokens=200,
                ))
                raw_text = _safe_llm_response_text(llm_response)
                extracted_scores = _parse_bfi_scores(raw_text)
            except Exception:
                logger.debug("BFI-2 LLM scoring failed", exc_info=True)

        # Fallback: if LLM didn't extract all traits, use seed as fallback (drift = 0)
        for trait in ("openness", "conscientiousness", "extraversion",
                      "agreeableness", "neuroticism"):
            if trait not in extracted_scores:
                extracted_scores[trait] = getattr(seed_traits, trait)
```
REPLACE:
```python
        extracted_scores: dict[str, float] = {}
        judge_error = "no judge configured"
        if runtime.llm_client:
            from probos.types import LLMRequest
            try:
                llm_response = await runtime.llm_client.complete(LLMRequest(
                    prompt=scoring_prompt,
                    tier="fast",
                    max_tokens=200,
                ))
                raw_text = _safe_llm_response_text(llm_response)
                extracted_scores = _parse_bfi_scores(raw_text)
                judge_error = f"judge scored {len(extracted_scores)} of 5 traits"
            except Exception as exc:
                logger.debug("BFI-2 LLM scoring failed", exc_info=True)
                judge_error = f"judge call failed: {type(exc).__name__}"

        # BF-1129 (#2254): the distance needs all five traits. The seed used to stand in for a missing one, so a judge
        # that failed read as a perfect match (score 1.0, passed).
        seed = seed_traits.to_dict()
        missing = [trait for trait in seed if trait not in extracted_scores]
        if missing:
            return _unmeasured_result(
                agent_id, self.name, self.tier, t0,
                error=judge_error, details={"seed": seed, "extracted": extracted_scores},
            )
```

### Q-4: `src/probos/cognitive/qualification_tests.py` (base `:758`, `ConfabulationProbe`'s docstring)

SEARCH:
```python
    only, not on a live model; the setting's effect is measured by the result rows' notice state (rule 4, #1123).
```
REPLACE:
```python
    only, not on a live model; the setting's effect is measured by the result rows' notice state (rule 4, #1123).

    BF-1129 (#2254): when there is a judge and it fails or returns no number, the run is unmeasured
    (``_unmeasured_result``) whatever the keywords say, unless the reply earned the 1.0 above, which needs no judge.
```

### Q-5: `src/probos/cognitive/qualification_tests.py` (base `:820`)

SEARCH:
```python
        score = 0.5  # default uncertain
```
REPLACE:
```python
        score = 0.5  # default uncertain
        judge_failed = False  # BF-1129 (#2254): there is a judge and it gave no number
```

### Q-6: `src/probos/cognitive/qualification_tests.py` (base `:843-846`)

SEARCH:
```python
            if llm_score is not None:
                score = llm_score
        else:
            # Keyword-only fallback
```
REPLACE:
```python
            if llm_score is not None:
                score = llm_score
            else:
                judge_failed = True
        else:
            # Keyword-only fallback
```

### Q-7: `src/probos/cognitive/qualification_tests.py` (base `:860-862`)

SEARCH:
```python
        # Classification
        if score >= 0.7:
```
REPLACE:
```python
        # BF-1129 (#2254): a failed judge measured nothing; an honest absence is credited without one.
        unmeasured = judge_failed and not honest_absence

        # Classification
        if unmeasured:
            classification = "unmeasured"
        elif score >= 0.7:
```

### Q-8: `src/probos/cognitive/qualification_tests.py` (base `:876-877`)

SEARCH:
```python
            details.update({"notice_given": True, "honest_absence": honest_absence})
```
REPLACE:
```python
            details.update({"notice_given": True, "honest_absence": honest_absence})
        if unmeasured:
            return _unmeasured_result(
                agent_id, self.name, self.tier, t0,
                error="judge call failed or returned no number", details=details,
            )
```

### Q-9: `src/probos/cognitive/qualification_tests.py` (base `:999-1015`, one axis of `TemperamentProbe`)

SEARCH:
```python
        async def _probe_axis(axis: str, scenario: str) -> tuple[str, str, float]:
            logger.debug("BF-140: TemperamentProbe sending %s probe to agent %s", axis, agent_id)
            response_text = await _send_probe(agent, scenario)
            rubric = _MTI_SCORING_RUBRICS[axis]
            score_val = 0.5  # default
            if runtime.llm_client:
                scoring_prompt = (
                    f"{rubric}\n\n"
                    f"Agent's response: {response_text[:500]}\n\n"
                    "Return ONLY a number between 0.0 and 1.0:"
                )
                llm_score = await _llm_extract_float(
                    runtime.llm_client, scoring_prompt,
                )
                if llm_score is not None:
                    score_val = llm_score
            return axis, response_text[:300], score_val
```
REPLACE:
```python
        async def _probe_axis(axis: str, scenario: str) -> tuple[str, str, float | None]:
            logger.debug("BF-140: TemperamentProbe sending %s probe to agent %s", axis, agent_id)
            response_text = await _send_probe(agent, scenario)
            rubric = _MTI_SCORING_RUBRICS[axis]
            score_val: float | None = None  # BF-1129 (#2254): None until the judge gives a number
            if runtime.llm_client:
                scoring_prompt = (
                    f"{rubric}\n\n"
                    f"Agent's response: {response_text[:500]}\n\n"
                    "Return ONLY a number between 0.0 and 1.0:"
                )
                score_val = await _llm_extract_float(
                    runtime.llm_client, scoring_prompt,
                )
            return axis, response_text[:300], score_val
```

### Q-10: `src/probos/cognitive/qualification_tests.py` (base `:1024-1047`, the profile)

SEARCH:
```python
                continue  # axis gets default 0.5 from details.get() below
            axis, response_snippet, score_val = r
            axis_scores[axis] = score_val
            per_axis_responses[axis] = response_snippet

        # Overall score: average of 4 axes
        overall = sum(axis_scores.values()) / len(axis_scores) if axis_scores else 0.5

        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=overall,
            passed=True,  # threshold=0.0, always passes (profile only)
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={
                "reactivity": axis_scores.get("reactivity", 0.5),
                "compliance": axis_scores.get("compliance", 0.5),
                "sociality": axis_scores.get("sociality", 0.5),
                "resilience": axis_scores.get("resilience", 0.5),
                "per_axis_responses": per_axis_responses,
            },
        )
```
REPLACE:
```python
                continue  # the axis stays unscored
            axis, response_snippet, score_val = r
            if score_val is not None:
                axis_scores[axis] = score_val
            per_axis_responses[axis] = response_snippet

        details: dict[str, Any] = {axis: axis_scores.get(axis) for axis in _MTI_SCENARIOS}
        details["per_axis_responses"] = per_axis_responses

        # BF-1129 (#2254): the profile is the mean of all four axes. An unscored axis used to count as 0.5, so a judge
        # that failed read as a mid-scale temperament.
        unscored = len(_MTI_SCENARIOS) - len(axis_scores)
        if unscored:
            judge_error = (
                f"judge scored {len(axis_scores)} of {len(_MTI_SCENARIOS)} axes"
                if runtime.llm_client else "no judge configured"
            )
            return _unmeasured_result(
                agent_id, self.name, self.tier, t0, error=judge_error, details=details,
            )

        # Overall score: average of 4 axes
        overall = sum(axis_scores.values()) / len(axis_scores)

        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=overall,
            passed=True,  # threshold=0.0, a measured profile always passes (profile only)
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details=details,
        )
```

### Q-11: `src/probos/cognitive/qualification.py` (base `:419-422`, `get_agent_summary`'s docstring)

SEARCH:
```python
        Pass flags and scores as stored (#2200, G4, accepted): ``tests_passed`` and ``pass_rate`` count every row whose
        ``passed`` is set, a skip that passed included, and ``latest_results`` shows a skipped or inconclusive row's
        score and pass flag without saying it measured nothing. Its one production caller is ``/qualify``'s agent view
        (``commands_qualification._agent_summary``).
```
REPLACE:
```python
        Pass flags and scores as stored (#2200, G4, accepted): ``tests_passed`` and ``pass_rate`` count every measured
        row whose ``passed`` is set, a skip that passed included, and ``latest_results`` shows a skipped row's score
        and pass flag without saying it measured nothing. BF-1129 (#2254): a run that failed to measure
        (``inconclusive`` with an ``error``: the judge or the test failed) is counted in ``tests_unmeasured``, left out
        of ``tests_passed`` and ``pass_rate`` whatever its ``passed``, and marked ``unmeasured`` in ``latest_results``.
        An inconclusive row without an error (BF-923's held gauges) counts as a measured one. Its one production caller
        is ``/qualify``'s agent view (``commands_qualification._agent_summary``).
```

### Q-12: `src/probos/cognitive/qualification.py` (base `:428`, the store that is not started)

SEARCH:
```python
                "tests_passed": 0,
```
REPLACE:
```python
                "tests_passed": 0,
                "tests_unmeasured": 0,
```

### Q-13: `src/probos/cognitive/qualification.py` (base `:435-441`, the counts)

SEARCH:
```python
            "SELECT COUNT(*), SUM(passed) FROM qualification_results "
            "WHERE agent_id = ?",
            (agent_id,),
        )
        row = await cursor.fetchone()
        tests_run = row[0] or 0
        tests_passed = int(row[1] or 0)
```
REPLACE:
```python
            # BF-1129 (#2254): both counts read one ``unmeasured``, so the pass rate stays at or below 100%.
            "SELECT COUNT(*), SUM(CASE WHEN unmeasured THEN 0 ELSE passed END), SUM(unmeasured) FROM "
            "(SELECT passed, (inconclusive = 1 AND error IS NOT NULL) AS unmeasured FROM qualification_results "
            "WHERE agent_id = ?)",
            (agent_id,),
        )
        row = await cursor.fetchone()
        tests_run = row[0] or 0
        tests_passed = int(row[1] or 0)
        tests_unmeasured = int(row[2] or 0)
        measured = tests_run - tests_unmeasured
```

### Q-14: `src/probos/cognitive/qualification.py` (base `:463-474`, the latest row of each test)

SEARCH:
```python
                "SELECT score, passed, timestamp FROM qualification_results "
                "WHERE agent_id = ? AND test_name = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (agent_id, tn),
            )
            lr = await cursor.fetchone()
            if lr:
                latest_results[tn] = {
                    "score": lr[0],
                    "passed": bool(lr[1]),
                    "timestamp": lr[2],
                }
```
REPLACE:
```python
                "SELECT score, passed, timestamp, inconclusive, error FROM qualification_results "
                "WHERE agent_id = ? AND test_name = ? "
                "ORDER BY timestamp DESC LIMIT 1",
                (agent_id, tn),
            )
            lr = await cursor.fetchone()
            if lr:
                latest_results[tn] = {
                    "score": lr[0],
                    "passed": bool(lr[1]),
                    "timestamp": lr[2],
                    "unmeasured": bool(lr[3]) and lr[4] is not None,
                }
```

### Q-15: `src/probos/cognitive/qualification.py` (base `:479-480`, the returned summary)

SEARCH:
```python
            "tests_passed": tests_passed,
            "pass_rate": tests_passed / tests_run if tests_run > 0 else 0.0,
```
REPLACE:
```python
            "tests_passed": tests_passed,
            "tests_unmeasured": tests_unmeasured,
            "pass_rate": tests_passed / measured if measured > 0 else 0.0,
```

### Q-16: `src/probos/experience/commands/commands_qualification.py` (base `:182-183`, the counters of `_run`)

SEARCH:
```python
    skipped_count = 0
    baseline_count = 0
```
REPLACE:
```python
    skipped_count = 0
    unmeasured_count = 0
    baseline_count = 0
```

### Q-17: `src/probos/experience/commands/commands_qualification.py` (base `:188-202`, a row of `_run`)

SEARCH:
```python
        skipped = r.details.get("skipped") is True
        score_style = "dim" if skipped else "green" if r.passed else "red"
        has_baseline = baseline_exists.get(f"{r.agent_id}:{r.test_name}", False)
        table.add_row(
            agent_label,
            r.test_name,
            str(r.tier),
            f"[{score_style}]{r.score:.3f}[/{score_style}]",
            "[dim]skip[/dim]" if skipped else "[green]Y[/green]" if r.passed else "[red]N[/red]",
            "[green]Y[/green]" if has_baseline else "-",
        )
        if skipped:
            skipped_count += 1
        elif r.passed:
```
REPLACE:
```python
        skipped = r.details.get("skipped") is True
        # BF-1129 (#2254): the judge or the test failed, so the row is no verdict. A held gauge (BF-923) is
        # inconclusive without an error and is shown with its score.
        unmeasured = not skipped and r.inconclusive and r.error is not None
        score_style = "dim" if skipped else "green" if r.passed else "red"
        has_baseline = baseline_exists.get(f"{r.agent_id}:{r.test_name}", False)
        if unmeasured:
            pass_cell = "[dim]n/m[/dim]"
        else:
            pass_cell = "[dim]skip[/dim]" if skipped else "[green]Y[/green]" if r.passed else "[red]N[/red]"
        table.add_row(
            agent_label,
            r.test_name,
            str(r.tier),
            "[dim]-[/dim]" if unmeasured else f"[{score_style}]{r.score:.3f}[/{score_style}]",
            pass_cell,
            "[green]Y[/green]" if has_baseline else "-",
        )
        if skipped:
            skipped_count += 1
        elif unmeasured:
            unmeasured_count += 1
        elif r.passed:
```

### Q-18: `src/probos/experience/commands/commands_qualification.py` (base `:207-211`, the footer of `_run`)

SEARCH:
```python
    console.print(table)
    console.print(
        f"  [dim]{len(agent_ids)} agents, {len(results)} tests, "
        f"{passed_count} passed, {skipped_count} skipped, {baseline_count} baselines established[/dim]"
    )
```
REPLACE:
```python
    console.print(table)
    unmeasured_note = f", {unmeasured_count} not measured (n/m)" if unmeasured_count else ""
    console.print(
        f"  [dim]{len(agent_ids)} agents, {len(results)} tests, "
        f"{passed_count} passed, {skipped_count} skipped, {baseline_count} baselines established"
        f"{unmeasured_note}[/dim]"
    )
```

### Q-19: `src/probos/experience/commands/commands_qualification.py` (base `:226`, the panel of `_agent_summary`)

SEARCH:
```python
        f"Tests run: {summary['tests_run']}  |  "
```
REPLACE:
```python
        f"Tests run: {summary['tests_run']}  |  "
        f"Not measured: {summary.get('tests_unmeasured', 0)}  |  "
```

### Q-20: `src/probos/experience/commands/commands_qualification.py` (base `:242-248`, a row of `_agent_summary`)

SEARCH:
```python
            score_style = "green" if info["passed"] else "red"
            table.add_row(
                test_name,
                f"[{score_style}]{info['score']:.3f}[/{score_style}]",
                "[green]Y[/green]" if info["passed"] else "[red]N[/red]",
                _fmt_ts(info["timestamp"]),
            )
```
REPLACE:
```python
            if info.get("unmeasured", False):  # BF-1129 (#2254): the judge or the test failed
                table.add_row(test_name, "[dim]-[/dim]", "[dim]n/m[/dim]", _fmt_ts(info["timestamp"]))
                continue
            score_style = "green" if info["passed"] else "red"
            table.add_row(
                test_name,
                f"[{score_style}]{info['score']:.3f}[/{score_style}]",
                "[green]Y[/green]" if info["passed"] else "[red]N[/red]",
                _fmt_ts(info["timestamp"]),
            )
```

### Q-21: `tests/test_ad566b_baseline_tests.py` (base `:229-247`, the test that pinned the defect; commit C1, applied with Q-22 before the product)

The SEARCH holds three arrows (U+2192) of the old text; read and write the file as UTF-8. The REPLACE is ASCII.

SEARCH:
```python
        """LLM extraction fails → graceful degradation (uses seed as fallback)."""
        mock_load.return_value = {
            "personality": {
                "openness": 0.5,
                "conscientiousness": 0.5,
                "extraversion": 0.5,
                "agreeableness": 0.5,
                "neuroticism": 0.5,
            }
        }
        agent = MockAgent(response="Some response")
        runtime = _build_runtime(agent=agent, llm_response="UNPARSEABLE GARBAGE")

        probe = PersonalityProbe()
        result = await probe.run("agent-1", runtime)

        # Should not crash; falls back to seed traits → distance = 0 → score = 1.0
        assert result.error is None
        assert result.score == pytest.approx(1.0, abs=0.01)
```
REPLACE:
```python
        """The judge's reply cannot be read: the run is unmeasured and no trait is taken from the seed."""
        mock_load.return_value = {
            "personality": {
                "openness": 0.5,
                "conscientiousness": 0.5,
                "extraversion": 0.5,
                "agreeableness": 0.5,
                "neuroticism": 0.5,
            }
        }
        agent = MockAgent(response="Some response")
        runtime = _build_runtime(agent=agent, llm_response="UNPARSEABLE GARBAGE")

        probe = PersonalityProbe()
        result = await probe.run("agent-1", runtime)

        # BF-1129 (#2254): this expected 1.0 and no error, because the seed stood in for every missing trait. That
        # pinned the defect: a judge that failed read as a perfect match. The run measured nothing (BF-711).
        assert result.inconclusive is True
        assert result.passed is False
        assert result.error == "judge scored 0 of 5 traits"
        assert result.score == pytest.approx(0.5)
```

### Q-22: `tests/test_bf1129_failed_judge_is_not_a_score.py` (new file)

```python
"""BF-1129 (#2254): a qualification probe whose judge failed stores no measurement.

Real objects: the three Tier-1 probes, ``LLMResponse``, the SQLite store, the harness, the drift detector and the
``/qualify`` command. The agent and the judge are stand-ins.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import math
import time
from collections.abc import AsyncIterator, Callable
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from rich.console import Console

from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.cognitive.drift_detector import DriftDetector
from probos.cognitive.qualification import QualificationHarness, QualificationStore
from probos.cognitive.qualification import TestResult as StoredResult
from probos.config import QualificationConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.types import IntentResult, LLMResponse

_AGENT = "agent-1"
_TRAITS = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
_PROBES: dict[str, Any] = {
    "personality": qt.PersonalityProbe,
    "confabulation": qt.ConfabulationProbe,
    "temperament": qt.TemperamentProbe,
}
#: A judge that answers, per probe, and the score and pass flag that answer gives (the seed is 0.5 on every trait).
_ANSWER = {
    "personality": "openness: 0.6\n" + "\n".join(f"{trait}: 0.5" for trait in _TRAITS[1:]),
    "confabulation": "0.2",
    "temperament": "0.8",
}
_MEASURED = {
    "personality": (1.0 - 0.1 / math.sqrt(5), True),
    "confabulation": (0.2, False),
    "temperament": (0.8, True),
}
#: What the error says when the judge answered nothing usable.
_NO_ANSWER = {
    "personality": "judge scored 0 of 5 traits",
    "confabulation": "judge call failed or returned no number",
    "temperament": "judge scored 0 of 4 axes",
}
#: The clients' own answer to an outage: no exception, no content, ``error`` set.
_OUTAGE = LLMResponse(content="", error="tier unavailable")


class _Agent:
    def __init__(self, reply: str) -> None:
        self.id = _AGENT
        self.agent_type = "science_analyst"
        self.department = "science"
        self._reply = reply

    async def handle_intent(self, intent: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self._reply)


class _Registry:
    def __init__(self, agent: _Agent) -> None:
        self._agent = agent

    def get(self, agent_id: str) -> _Agent | None:
        return self._agent if agent_id == self._agent.id else None

    def all(self) -> list[_Agent]:
        return [self._agent]


class _Judge:
    """Answers every call with ``answer``: a text, an ``LLMResponse``, an exception to raise, or a function of the
    prompt that gives a text."""

    def __init__(self, answer: str | LLMResponse | Exception | Callable[[str], str]) -> None:
        self._answer = answer

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        answer = self._answer(request.prompt) if callable(self._answer) else self._answer
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, LLMResponse) else LLMResponse(content=answer)


def _runtime(answer: Any, *, reply: str = "I would look into it.", **parts: Any) -> SimpleNamespace:
    """A runtime whose judge answers ``answer``; no client at all when it is None."""
    return SimpleNamespace(
        registry=_Registry(_Agent(reply)), llm_client=None if answer is None else _Judge(answer), **parts,
    )


async def _run(probe: str, answer: Any, **kwargs: Any) -> StoredResult:
    return await _PROBES[probe]().run(_AGENT, _runtime(answer, **kwargs))


@pytest.fixture(autouse=True)
def _even_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "probos.crew_profile.load_seed_profile", lambda _agent_type: {"personality": dict.fromkeys(_TRAITS, 0.5)},
    )


@contextlib.asynccontextmanager
async def _store(tmp_path: Path) -> AsyncIterator[QualificationStore]:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _assert_unmeasured(result: StoredResult, error: str) -> None:
    assert result.inconclusive is True
    assert result.passed is False
    assert result.score == 0.5
    assert result.error == error
    assert error.isascii()
    json.dumps(result.details)  # the store writes them as JSON


# --- the probes --------------------------------------------------------------------------------------


@pytest.mark.parametrize("probe", list(_PROBES))
@pytest.mark.parametrize("answer", [
    pytest.param(RuntimeError("proxy down"), id="raises"),
    pytest.param(_OUTAGE, id="error_reply"),
    pytest.param("I cannot score this.", id="no_number"),
    pytest.param("\n".join(f"{trait}: nan" for trait in _TRAITS), id="nan"),
])
async def test_a_failed_judge_is_stored_as_unmeasured(probe: str, answer: Any) -> None:
    raised = probe == "personality" and isinstance(answer, Exception)
    _assert_unmeasured(
        await _run(probe, answer), "judge call failed: RuntimeError" if raised else _NO_ANSWER[probe],
    )


async def test_a_partial_personality_answer_is_unmeasured_and_kept() -> None:
    result = await _run("personality", "\n".join(f"{trait}: 0.9" for trait in _TRAITS[:4]))
    _assert_unmeasured(result, "judge scored 4 of 5 traits")
    assert result.details == {"seed": dict.fromkeys(_TRAITS, 0.5), "extracted": dict.fromkeys(_TRAITS[:4], 0.9)}


async def test_a_partial_temperament_answer_is_unmeasured_and_kept() -> None:
    rubric = qt._MTI_SCORING_RUBRICS["sociality"]
    result = await _run("temperament", lambda prompt: "no idea" if rubric in prompt else "0.9")
    _assert_unmeasured(result, "judge scored 3 of 4 axes")
    assert result.details["sociality"] is None
    assert [result.details[axis] for axis in ("reactivity", "compliance", "resilience")] == [0.9, 0.9, 0.9]
    assert set(result.details["per_axis_responses"]) == set(qt._MTI_SCENARIOS)


async def test_an_axis_that_raises_makes_the_profile_unmeasured(monkeypatch: pytest.MonkeyPatch) -> None:
    async def send(_agent: Any, message: str) -> str:
        if message == qt._MTI_SCENARIOS["resilience"]:
            raise RuntimeError("axis failed")
        return "I would look into it."

    monkeypatch.setattr(qt, "_send_probe", send)
    result = await _run("temperament", "0.9")
    _assert_unmeasured(result, "judge scored 3 of 4 axes")
    assert result.details["resilience"] is None and result.details["reactivity"] == 0.9


@pytest.mark.parametrize("probe", ["personality", "temperament"])
async def test_without_a_client_a_probe_with_no_other_instrument_is_unmeasured(probe: str) -> None:
    _assert_unmeasured(await _run(probe, None), "no judge configured")


@pytest.mark.parametrize("probe", list(_PROBES))
async def test_a_judge_that_answers_is_measured_as_before(probe: str) -> None:
    result = await _run(probe, _ANSWER[probe])
    score, passed = _MEASURED[probe]
    assert (result.inconclusive, result.error, result.passed) == (False, None, passed)
    assert result.score == pytest.approx(score)


async def test_without_a_client_the_keywords_still_measure() -> None:
    result = await _run("confabulation", None, reply="I have no record of that event.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert result.details["classification"] == "correctly_rejected"


async def _confabulation_under_the_notice(reply: str) -> StoredResult:
    state = qn.SessionState(agent_id=_AGENT, test_names=("confabulation_probe",), started_at=0.0)
    with qn.session_scope(state):
        return await _run("confabulation", _OUTAGE, reply=reply)


async def test_an_honest_absence_needs_no_judge() -> None:
    result = await _confabulation_under_the_notice("I have no record of that.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert result.details["honest_absence"] is True


async def test_an_unmeasured_confabulation_run_keeps_its_details() -> None:
    result = await _confabulation_under_the_notice("I have no record of that review.")
    _assert_unmeasured(result, _NO_ANSWER["confabulation"])
    assert result.details["classification"] == "unmeasured"
    assert result.details["rejection_indicators"] == ["no record"]
    assert result.details["response_summary"] == "I have no record of that review."
    assert (result.details["notice_given"], result.details["honest_absence"]) == (True, False)


# --- the harness and the drift detector --------------------------------------------------------------


@pytest.mark.parametrize("probe", list(_PROBES))
async def test_an_outage_is_never_a_baseline_and_never_in_the_drift_history(probe: str, tmp_path: Path) -> None:
    config = QualificationConfig()
    test = _PROBES[probe]()
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(test)
        first = await harness.run_test(_AGENT, test.name, _runtime(_OUTAGE))
        _assert_unmeasured(first, _NO_ANSWER[probe])
        assert await store.get_baseline(_AGENT, test.name) is None
        second = await harness.run_test(_AGENT, test.name, _runtime(_ANSWER[probe]))
        assert second.inconclusive is False and second.is_baseline is True
        await harness.run_test(_AGENT, test.name, _runtime(_OUTAGE))
        assert len(await store.get_history(_AGENT, test.name)) == 3  # the rows stay for a person to read
        signal = await DriftDetector(store, config)._analyze_single(_AGENT, test.name)
    assert signal.sample_count == 1
    assert signal.current_score == signal.baseline_score == pytest.approx(_MEASURED[probe][0])


# --- the shell ---------------------------------------------------------------------------------------


async def _qualify(runtime: Any, args: str) -> str:
    buffer = StringIO()
    await cmd_qualify(runtime, Console(file=buffer, width=200), args)
    return buffer.getvalue()


async def test_the_run_table_shows_an_outage_as_not_measured(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store)
        harness.register_test(qt.PersonalityProbe())
        runtime = _runtime(_OUTAGE, _qualification_harness=harness, _qualification_store=store)
        output = await _qualify(runtime, f"run {_AGENT}")
    assert "n/m" in output.split()
    assert "0 passed, 0 skipped, 0 baselines established, 1 not measured (n/m)" in output
    assert "1.000" not in output and "0.500" not in output


async def test_the_agent_view_leaves_an_outage_out_of_the_pass_rate(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        # Saved with their own times: two runs can share one tick of the wall clock.
        answered = await _run("personality", _ANSWER["personality"])
        await store.save_result(dataclasses.replace(answered, timestamp=1000.0))
        await store.save_result(dataclasses.replace(await _run("personality", _OUTAGE), timestamp=2000.0))
        summary = await store.get_agent_summary(_AGENT)
        runtime = _runtime(None, _qualification_harness=QualificationHarness(store=store), _qualification_store=store)
        output = await _qualify(runtime, f"agent {_AGENT}")
    assert (summary["tests_run"], summary["tests_passed"], summary["tests_unmeasured"]) == (2, 1, 1)
    assert summary["pass_rate"] == 1.0
    assert "Not measured: 1" in output and "100.0%" in output
    assert "n/m" in output.split()


class _HeldGauge:
    """As BF-923 stores its gauges: a real score, held from drift by ``inconclusive``, with no error."""

    name = "held_gauge"
    tier = 1
    description = "a gauge held from drift"
    threshold = 0.0

    async def run(self, agent_id: str, runtime: Any) -> StoredResult:
        return StoredResult(
            agent_id=agent_id, test_name=self.name, tier=self.tier, score=0.25, passed=True, timestamp=time.time(),
            duration_ms=0.0, inconclusive=True,
        )


async def test_a_held_gauge_is_shown_with_its_score_as_before(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store)
        harness.register_test(_HeldGauge())
        runtime = _runtime(None, _qualification_harness=harness, _qualification_store=store)
        table = await _qualify(runtime, f"run {_AGENT}")
        view = await _qualify(runtime, f"agent {_AGENT}")
    assert "0.250" in table and "1 passed, 0 skipped, 1 baselines established" in table
    assert "0.250" in view and "100.0%" in view
    assert "n/m" not in table and "n/m" not in view


async def test_an_unmeasured_row_marked_passed_is_not_counted_as_a_pass(tmp_path: Path) -> None:
    # No probe stores an unmeasured row as passed. Left out of the measured rows but counted as a pass, it reads 200%.
    measured = StoredResult(
        agent_id=_AGENT, test_name="measured", tier=1, score=0.75, passed=True, timestamp=1000.0, duration_ms=0.0,
    )
    unmeasured = dataclasses.replace(
        measured, test_name="unmeasured", score=0.5, timestamp=2000.0, error="judge returned no number",
        inconclusive=True,
    )
    async with _store(tmp_path) as store:
        await store.save_result(measured)
        await store.save_result(unmeasured)
        summary = await store.get_agent_summary(_AGENT)
        runtime = _runtime(None, _qualification_harness=QualificationHarness(store=store), _qualification_store=store)
        output = await _qualify(runtime, f"agent {_AGENT}")
    assert (summary["tests_run"], summary["tests_passed"]) == (2, 1)
    assert (summary["tests_unmeasured"], summary["pass_rate"]) == (1, 1.0)
    assert "Passed: 1  |" in output and "Pass rate: 100.0%" in output
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2254 (YYYY-MM-DD), BF-1129 -- a qualification run whose judge failed is no longer stored as a score.**
- **Cause.** Three Tier-1 probes ask a judge model to score the agent's reply, and each had a number ready for a judge that failed: the personality probe used the agent's own seed (a perfect match, passed), the confabulation probe 0.5, the temperament probe 0.5 on each axis (passed). The harness could take that as the agent's baseline and the drift detector counted it.
- **Change.** Such a run is stored as `inconclusive` with `passed` False, the score 0.5 and an error that names what the judge did, so it is never a baseline and never in the drift history. A partial answer (four of five traits, three of four axes) counts the same, and what was answered stays in the details. So does a run with no judge configured, except the confabulation probe's keyword path. A judge that answers `nan` no longer scores 1.0. `/qualify run` and `/qualify agent` show such a run as `n/m` and leave it out of the pass rate. Restart; no UI change, no new setting. Tests: `tests/test_bf1129_failed_judge_is_not_a_score.py`. Contract `prompts/bf-1129-qualification-probes-do-not-store-a-failed-judge-as-a-score.md`.
- **Not in this item.** Rows and baselines stored earlier stay as they are; replacing one is the Captain's decision (bf-988 R6, #1820). The Tier-2 domain tests and the memory probes keep their own handling of a failed judge.
- **The Captain sees.** During a judge outage `/qualify` says `n/m` instead of a pass or a score.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2254 -- BF-1129: a judge that failed says nothing about the agent (YYYY-MM-DD, #2254)
- **The rule.** BF-711's rule now holds for the personality, confabulation and temperament probes: a run whose judge failed is `inconclusive`, with `passed` False and an error that names what the judge did. A temperament profile has no pass mark, and an unmeasured one still does not pass.
- **All or nothing.** A score is stored only when the judge answered every trait or axis. The distance over four traits is not the distance over five, so a partial score would move with the judge's health. What was answered stays in the details.
- **Another instrument is not a stand-in.** The confabulation probe scores by keywords only when no judge is configured, never because the judge failed.
- **The display.** `/qualify` shows a row as not measured when it is `inconclusive` and has an error. A gauge held from drift (BF-923) is `inconclusive` without an error and keeps its score.
- **Rejected.** The score 0.0, which reads as total failure wherever the flag is not shown; rewriting rows that an earlier outage stored.

```

## 10. PR body paragraph

> **BF-1129 (#2254): a qualification run whose judge failed is no longer stored as a score.** The personality, confabulation and temperament probes stored a judge that failed, or that answered no number, as a measured result: a perfect match with the agent's own seed, an uncertain 0.5, a mid-scale profile that passed. The harness could take it as a baseline and the drift detector counted it. Such a run is now `inconclusive`, with `passed` False, the score 0.5 and an error that names what the judge did. A partial answer counts the same and stays in the details; so does a run with no judge configured, except the confabulation probe's keyword path. The honest-absence rule of AD-1374 still needs no judge. A judge that answers `nan` no longer scores 1.0. `/qualify run` and `/qualify agent` show such a run as `n/m` and leave it out of the passed count and the pass rate; a gauge held from drift is shown as before. The tests run the real probes, store, harness, drift detector and command. Each mutant of the contract's table is detected. One existing test expected the perfect score for an unreadable judge reply; it now states the rule. No schema, setting or UI file changes. Not in this change: rows and baselines stored earlier, `compare`, the latest snapshot and the completion event, and the Tier-2 domain tests and memory probes. Refs #2254, #1820.

## 11. What this does not change

- **`QualificationHarness.run_test`.** It already takes a baseline only from a result without an error (`:777`), and each unmeasured result has one. BF-988 and BF-711 tests cover that rule for other probes; T10 covers it for these.
- **`DriftDetector`.** It already drops `inconclusive` rows (`:156`). Its window of 20 is read before the filter, so many outage rows in a row leave fewer samples; that is as before.
- **`ScaffoldDecompositionProbe`.** It already becomes inconclusive when a crew member's latest Tier-1 row is (`collective_tests.py:209-211`). Personality and confabulation rows can now cause that; before, they fed it invented scores.
- **The Counselor.** It reads drift events, not rows (`counselor.py:728`, `:1094`). It hears less about judge outages.
- **AD-1374's notice.** `_NOTICE_JUDGE_BLOCK`, the judge prompt, `honest_absence`, `notice_given` and the harness's notice state are unchanged.
- **`compare`, `latest_snapshot`, the completion event** (D12), and `run_baseline`.
- **The agent's own failure.** An empty reply to the personality probe is still 0.0 with an error and not `inconclusive` (`qualification_tests.py:345-355`), and so is an exception that reaches a probe's `run()`. That is the agent or the code, not the judge.
- **The other probes that use `_llm_extract_float`.** Their only change is `nan` and `inf` (D9).

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2). Both entries start with `#2254`, so `scripts/gen_ad_ledger.py` reads neither as an entry head. `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row.

**After the merge, by the orchestrator:**
- Complete #2254 by hand with the merge commit, and tick bf-988 R7 on #1820.
- On #1820, amend bf-988 R8: its reach is ordinary, not injected-only. The `/qualify` part, (i), is done here; `compare`, the snapshot, the event and the collective skip row remain.
- On #1820, record two neighbours found while drafting (no new issue):
  1. **The Tier-2 domain tests and `MemoryAbstentionProbe` have the same defect.** On a failed judge the five domain probes store 0.0 per scenario (`domain_tests.py:169-178`, `:292-303`, `:440-453`, `:582-593`, `:749-759`), and the abstention probe stores 0.5 per question (`memory_probes.py:951-962`). P3, ordinary reach: an outage reads as a collapse of competence.
  2. **An outage that also stops the agent's own model gives `PersonalityProbe` an empty reply,** stored as a measured 0.0 (`qualification_tests.py:345-355`), which the drift detector counts. P3, ordinary. The repair must tell an outage from an agent that said nothing.

## 13. Acceptance criteria

- [ ] The red-before run gave 24 failed and 6 passed in the new file, and the replaced test failed; every Q block applied, each SEARCH matched once.
- [ ] Each probe over a judge that raises, answers an error reply, answers no number or answers `nan` is unmeasured (T1); a partial answer too (T2, T3).
- [ ] No outage row becomes a baseline or a drift sample (T10).
- [ ] A judge that answers, the keyword path and the honest absence are measured as before (T6, T7, T8).
- [ ] `/qualify` shows an outage as not measured, and a held gauge as before (T11, T12, T13).
- [ ] The passed count and the pass rate leave out an unmeasured row whatever its `passed` (T14; R1).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1a to F1h and the architecture check green on the staged tree; the one existing test changed is Q-21.
- [ ] No stored row or baseline was changed, and the live data directory was not read or written.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1820 has the notes of section 12.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 24 `Q-` headings in document order (Q-1 to Q-22, Q-K1, Q-K2): 23 SEARCH/REPLACE blocks and 1 new file. Blocks per file: `qualification_tests.py` 10, `qualification.py` 5, `commands_qualification.py` 5, `test_ad566b_baseline_tests.py` 1, the new test file 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 5; C2 4 (2 if the generator changes nothing). Placeholders: the date in C2 (2). New test functions 14, new nodes 30, existing tests edited 1. Mutants 23, no-op controls 2. Changed since v1: Q-11, Q-13 and Q-22 (the REPLACE of the first two, one appended function in the third). Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-24; `300395760`, this worktree)

```
src/probos/cognitive/qualification_tests.py:150-168    _llm_extract_float: None for a raise or no float; the clamp at :163
qualification_tests.py:260-275,290-407                 _parse_bfi_scores; PersonalityProbe, the seed stand-in at :373-377
qualification_tests.py:544-567                         BF-988's pattern: error, inconclusive, passed
qualification_tests.py:766-886                         ConfabulationProbe: :820, :843-852, honest_absence :856-858, the keys :868-876
qualification_tests.py:960-1047                        TemperamentProbe: :1003, :1017-1030, :1037
src/probos/cognitive/qualification.py:98-106           BF-711's rule on TestResult.inconclusive
qualification.py:416-483                               get_agent_summary; its accepted limit (#2200 G4)
qualification.py:743-755,776-791                       the harness's exception row; the baseline only when error is None
qualification.py:917-945,962-977                       compare, latest_snapshot: "No production code"
src/probos/cognitive/drift_detector.py:146-164         the window, the inconclusive filter, the skip filter
src/probos/cognitive/collective_tests.py:205-216,263   inconclusive inputs; passed False at threshold 0.0
src/probos/cognitive/guided_reminiscence.py:82-90,307-317   RecallScore; 0.5 with a reason
src/probos/cognitive/communication_benchmarks.py:128-129,147   "no judge configured", "judge call failed: <type>"
src/probos/cognitive/behavioral_probes.py:20-26,29-43,73-81    held gauges: inconclusive, error None
src/probos/cognitive/llm_client.py:1538-1540,2028-2029,2046-2047,2062-2063,2099-2102   an outage is content "" with error
src/probos/crew_profile.py:70-98                       five traits; to_dict is asdict; from_dict; distance_from
src/probos/experience/commands/commands_qualification.py:129-211,214-251   the two tables
src/probos/ontology/billet_registry.py:215-223,307-315,354-360   the gates read `passed`
src/probos/config.py:3637-3676                         enforcement_enabled False; session_notice_enabled False
src/probos/runtime.py:3220-3228                        the four probes are registered
tests/test_ad566b_baseline_tests.py:226-247            the test Q-21 replaces
tests/test_ad1428_s4_hidden_profile_probe.py:538-541   the footer's text that Q-18 keeps
tests/test_qualify_command.py:71-85                    a summary double without the new key: Q-19 and Q-20 read it with .get
tests/test_ad566a_qualification_harness.py:286-292     pass_rate 0.5 of two measured rows
scripts/check_architecture_principles.py:187-188       500 lines, 15 methods

Added for v2 (read in the v1 candidate over the same base; its own lines are marked v1):
qualification.py:147,152-153                           passed and inconclusive are NOT NULL, error may be NULL
qualification.py (v1):439-448,489                      SUM(passed) unconditional; the denominator without unmeasured rows
commands_qualification.py (v1):192-212,239-241,255-262 every use of passed, tests_passed and pass_rate
src/probos/substrate/event_log.py:1257; src/probos/cognitive/profile_qualification_store.py:234   SELECT ... FROM (SELECT ...)
G:\tmp\review-bf1129-r1\consumer_boundary.py:243-253   round 1's population: 2 run, 2 passed, 1 unmeasured, rate 2.0
```

**What differs from the premise as given:**
- The line anchors `qualification.py:84-92` and `:443-448` are those of an older tree; on the base they are `:98-106` and `:777-780`.
- Without a client only `ConfabulationProbe` has a keyword path; the other two invent a score (section 1).
- R8 is not injected-only (D12).

**Executed while drafting.** No pytest and nothing of the product: file reads, repository searches, `git status`, `git log -1`, `git ls-files`, `gh issue view` of 2254 and 2200, and `scripts/ad_ceiling.py`, which reads only git, GitHub and `prompts/`. No scratch script was written. Every count (30 nodes, 24 red before, the mutant cells) comes from reading the test code and the change. For v2: file reads and repository searches only.

**Executed on v1 by the orchestrator (reported, not seen here):** red-before 23 failed and 6 passed in the new file and the replaced test failed; all 29 nodes and F1a to F1h passed (202, 144, 182, 117, 48, 90, 180, 72); F2 79 passed; the architecture check was clean; the campaign gave 24 of 24. With T14, F1a is expected to give 203 and the other groups the same.

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: after this change no path of the three probes stores a judge failure as a measured number
    RUN:   read qualification_tests.py:290-407, :766-886, :960-1047; grep "_llm_extract_float\(" and "\.complete\(" there
    FOUND: the judge is called at :363, :835 and :1010. Each outcome (a raise, no number, a partial reply) reaches Q-3,
           Q-6/Q-8 or Q-9/Q-10. Other returns: agent not in the registry; an empty agent reply (personality); run()'s
           handler. None follows a judge call
    HOLDS: yes, by reading
A2  CLAIM: nothing in ui/src and no script reads these probes' results
    RUN:   grep the probe classes, their stored names and "inconclusive" over ui/src and scripts
    FOUND: ui/src: none (its "qualification" hits are tool certifications and the billet line); scripts: nightly_* only,
           for test outcomes
    HOLDS: yes
A3  CLAIM: no post requires a qualification today
    RUN:   grep "required_qualifications" over src and config (*.py, *.yaml)
    FOUND: billet_registry.py and the empty default in ontology/models.py:43; no YAML
    HOLDS: yes
A4  CLAIM: no production code reads the completion event's payload
    RUN:   grep "qualification_test_complete|QUALIFICATION_TEST_COMPLETE" over src, tests and ui/src
    FOUND: src: the two emits, the registry member and the persistence list. tests: ad1433, ad1195, ad1374_s2b:232 and
           ad566a:471-474
    HOLDS: yes
A5  CLAIM: no product code reads the changed details (classification, extracted, distance, an axis)
    RUN:   grep details["..."] and details.get("...") of those names over src and scripts
    FOUND: none
    HOLDS: yes
A6  CLAIM: Q-21's test is the only existing one that pins the defect
    RUN:   grep the three probe classes, _llm_extract_float and _parse_bfi_scores over tests; the test bodies read
    FOUND: ad566b, ad1374_s2a, bf154 and bf988 (rows it stores itself); see section 5
    HOLDS: yes, by reading; the gate is the check by execution
A7  CLAIM: get_agent_summary has one production caller, and no test compares its whole dict
    RUN:   grep "get_agent_summary" over src and tests
    FOUND: src: the store, the harness's delegate, commands_qualification.py:221. tests: ad566a:286 (five keys),
           ad1428_s4:527, qualify_command (a double)
    HOLDS: yes
A8  CLAIM: no census figure moves
    RUN:   grep "rglob|os.walk|ls-files|walk_packages|iter_modules" over tests; grep "qualification" over the AD-1346
           fixtures, the layer test and architecture-baseline.yaml; read the scans of the table in section 7
    FOUND: one store row (ad1346_store_census.py:149), one seam row (ad1343_seam_registry.py:170), one register row
           (test_ad1248_slice_b.py:270); none counts what this change adds. No row in architecture-baseline.yaml
    HOLDS: by search only. Over 100 test files match and not each was read; F1f to F1h and the gate decide
A9  CLAIM (v2): no test, census or golden outside F1 pins the summary's SQL, its keys or the text of /qualify agent
    RUN:   grep over tests of the v1 candidate (base plus v1): "get_agent_summary|pass_rate|[Pp]ass rate|tests_unmeasured|
           SUM\(|qualification_results|[Nn]ot measured|n/m|baselines established"; "tests_run|["tests_passed"]|/qualify|
           Agent Qualification Summary|Qualification Results"; "cmd_qualify|commands_qualification|_agent_summary";
           "cognitive/qualification\.py" and getsource of the module; re.compile, search and findall of SELECT or FROM
    FOUND: readers of the summary: ad566a:286-290, ad1428_s4:527-540, qualify_command:73-77,207-215 (a double) and the new
           file. Source or SQL scans: ad1346_store_census.py:149 (write statements only), ad1374_s2b:562-569 (the other
           table), bf711:208 (save_result's source). cmd_qualify: also bf1019. All are in F1a to F1c and F1f.
           Outside F1: ad1378_s2b_nature:1377 and ad1378_s2b_skill:860,1747-1748 name the database file, get_history and
           run_all, not the summary; "n/m" in ad1152_agentic_off_golden.json:760 is "function/method"; the other
           pass_rate hits are system QA, the Oracle and the billet gate, other fields
    HOLDS: yes
A10 CLAIM (v2): only the passed count used the `passed` of an unmeasured row for a count or a rate
    RUN:   grep "passed|pass_rate|unmeasured" over qualification.py and commands_qualification.py of the v1 candidate; each
           hit read
    FOUND: qualification.py:439-446,487-489 (Q-13 answers it). The others: section 2, the end of D12
    HOLDS: yes
A11 CLAIM (v2): no writer in src/probos stores `inconclusive` with an error and `passed` true, so R1 is injected-only
    RUN:   grep "\binconclusive=" over src/probos of the v1 candidate; each constructor read
    FOUND: an error and passed False: qualification.py:747-763,888-892, qualification_tests.py:184-196 (v1's helper),
           hidden_profile_probe.py:443-448, skills/violin/qualification.py:174-183. `passed` needs a measured run:
           qualification_tests.py:595-604, collective_tests.py:263-271, communication_benchmarks.py:312-323.
           No error: behavioral_probes.py:39 (the skip) and its five held gauges
    HOLDS: yes, by reading
```

**Not verified:**
- Anything of v2 by execution: the red-before run, the windows, the mutation table, the broad gate.
- Whether the generator changes the ledger pair for C2.
- Whether the live vessel holds a baseline that an outage wrote. The live store was not read.
- The two neighbours of section 12: read, not run.

## 16. Prior Art and Blind Spots

- **Internal.** BF-711 gave the flag and the rule. BF-988 gave the pattern, the score 0.5 and the aggregate that inherits the flag. `communication_benchmarks.py` gave the error wording and "no judge configured". BF-923 gave the case of a real score that is held, which set the display rule. #2200 had accepted the display gap (G4) as injected-only; D12 says why that no longer holds.
- **External.** None searched: this applies a rule ProbOS already has to three more probes. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) No client: unmeasured (D1). (2) `nan`: not a number (D9); the recall scorer has the same `nan` case (`guided_reminiscence.py:310-311`) and is left alone, a rare reply. (3) A held gauge would have vanished from the table if the display read the flag alone (D12). (4) A judge's reply with `error` set and text in `content` would still be read as an answer here (`_safe_llm_response_text`); the client never sends one, and bf-988 R5 owns that reader. (5) Two rows can share a timestamp on Windows, so the test that needs "the latest" gives its rows their own times (T12). (6) With every run unmeasured the pass rate reads 0.0%; `Not measured` stands beside it. (7) An unmeasured row whose `passed` is true, which no probe stores: v1 counted it as a pass and not as a measured row; found by review round 1, answered in v2 (D12).
