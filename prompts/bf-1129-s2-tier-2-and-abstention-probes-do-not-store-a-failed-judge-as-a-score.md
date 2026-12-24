# BF-1129 slice 2 (#2254): the five Tier-2 domain probes and the abstention probe stop storing a failed judge as a measured result

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Status:** v1, ready for the build and review round 1. Its author executed nothing of the product (section 14, last paragraph). **Owning issue:** #2254, whose title and body the orchestrator widens to these six probes. The authored part of each commit body ends with `Refs #2254.`; only the repository's standing attribution trailer follows it.
**Base:** slice 1's committed tip (staged tree `225aed5603f431ed04e24d2fa5713683c00644b3` over main `ecf7a2648b8df290233bbeb616cdcbc5bc9000f7`). Slice 1 changes neither product file of this slice, so their text is main's. Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1129, slice 2. No new AD, BF or issue.
**Kind:** one slice, three commits (contract, change, trackers), in one batch and one PR with slice 1.
**Dependencies:** slice 1 (`_unmeasured_result`, and the finite-number guard in `_llm_extract_float`). If its round 2 changes either, rerun F1a and the red-before run.
**Size:** product: `src/probos/cognitive/domain_tests.py` (one import, one helper, five probes) and `src/probos/cognitive/memory_probes.py` (one import, one probe). Tests: one new file, no existing test edited. Counts are at the end of section 13.
**Text:** all new text is ASCII. No added prose line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`) or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

Six more probes ask a judge model to score the agent's reply and have a number ready for a judge that fails:

| Probe | What a failed judge stores today | Where |
|---|---|---|
| `TheoryOfMindProbe` | 0.0 for the scenario | `domain_tests.py:169-178` |
| `CompartmentalizationProbe` | 0.0, "boundary not recognized" | `:292-303` |
| `DiagnosticReasoningProbe` | 0.0, "severity not appropriate" | `:440-460` |
| `AnalyticalSynthesisProbe` | 0.0, "no cross-cutting pattern" | `:582-593` |
| `CodeQualityProbe` | 0.0, "0 violations found" | `:743-759` |
| `MemoryAbstentionProbe` | 0.5, "uncertain" | `memory_probes.py:951-962` |

- **Effect.** No row has an `error` or `inconclusive`. The harness can take it as the agent's first baseline (`qualification.py:787`), and the drift detector counts it (`drift_detector.py:156`). An outage reads as a collapse of competence, the opposite sign of slice 1's false pass.
- **Partial outages are worse to read.** Two answers of 1.0 and one failure give 0.667, a pass, although one scenario was never judged.
- **Reach is ordinary.** All six are registered (`runtime.py:3238`, `:3272-3280`). `drift_check_tiers` includes tier 2 (`config.py:3661`, `system.yaml:1926`). The client reports an outage as `content=""` with `error` set, which `_llm_extract_float` returns as None.

## 2. Decisions

The consult `nextitem7` gave the table; each row is confirmed or changed here.

| # | Question | Chosen, and why |
|---|---|---|
| E1 | Partial answers | **All or nothing**, slice 1's D2. Ranking below. |
| E2 | Domain probe, no client | **Unmeasured, `no judge configured`.** These probes have no other instrument. |
| E3 | Abstention probe, no client | **Confirmed: measured by its keywords.** With a client that fails, the keywords do not stand in (slice 1's D8). |
| E4 | Empty reply, domain probes | **Confirmed: 0.0, measured, the judge is not asked,** as today. One detail the consult left out: it holds with no client too, because such a scenario never needed the judge. |
| E5 | Empty reply, abstention probe | **Unchanged: the judge is asked about it,** as today. If that call fails the run is unmeasured. |
| E6 | Wrong department, agent not found | Confirmed: unchanged. |
| E7 | Error text | **`judge gave no number for N of M scenarios`** (`questions` for the abstention probe). Slice 1's "judge scored N of M" would be untrue here: a scenario with an empty reply has a score that no judge gave. |
| E8 | Unscored parts in `details` | **`None`, and so is each verdict drawn from the score** (`boundary_recognized`, `severity_appropriate`, `cross_cutting_identified`, `violations_found`). Changed from the consult, which named the score only: a `False` beside a score of `None` is still a verdict nobody gave. `diagnosed_category` reads the reply, not the judge, and stays. The abstention `classification` is `"unmeasured"`, as in slice 1's `ConfabulationProbe`. |
| E9 | Stored score | 0.5 and `passed` False, from slice 1's helper. Not chosen again here. |
| E10 | The other memory probes | Confirmed out. `SeededRecallProbe`, `TemporalReasoningProbe` and `CrossAgentSynthesisProbe` have their own heuristic. `KnowledgeUpdateProbe` keeps its keyword 0.5 when a tiebreak fails (`memory_probes.py:498-511`): a recorded limit (section 12). |
| E11 | The helper | **Import `_unmeasured_result`; do not copy or edit it.** Both modules already import private helpers from `qualification_tests`, which imports neither of them, so there is no cycle and no new layer edge. |

**E1, ranked.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | All or nothing; the scored parts stay in `details` | one score has one meaning in the drift history, and it is slice 1's rule |
| 2 | The mean of the scored parts | the scenarios differ in difficulty, so the mean would move with which call failed |
| 3 | 0.0 or 0.5 for the missing part | the defect itself |

**Where the rule lives.**

| Rank | Option | Why this rank |
|---|---|---|
| 1, chosen | One module helper, `_unjudged_result`, called by the five domain probes before the mean | the check, the error text and the details are written once |
| 2 | The same eight lines in each probe | five copies of one rule |
| 3 | One base class for the five probes | a refactor of 350 lines that the defect does not need |

**A trap for the Builder.** Each scenario runs inside `except Exception`, which stores 0.0. A comparison such as `None >= 0.5` in that block would raise, be caught, and store the defect again. `DiagnosticReasoningProbe` compares the score outside its `is not None` check today (`:460`); Q-7 moves that line inside.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

1. **C0', the contract.** Subject: `Build prompt for Tier-2 and abstention probes whose judge failed (#2254)`. Path: this file.
2. **C1', the change.** Apply Q-19 (the new test file) first and run it on slice 1's tip: section 5 gives the counts. Then apply Q-1 to Q-18, stage, and run F1 (section 7). Subject: `A failed judge is not stored as a Tier-2 or abstention score (#2254)`. Three paths: `src/probos/cognitive/domain_tests.py`, `src/probos/cognitive/memory_probes.py`, `tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py`.
3. **Mutants (section 6)** in a detached scratch worktree of C1', removed afterwards.
4. **C2', the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: a failed judge is not a Tier-2 or abstention score (#2254)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` if the generator changes them.
5. Diff Reviewer (section 8), the batch's gate (section 7), the PR (section 10).

**Commit bodies** (each followed by a line `Refs #2254.`):
- C0': `The contract: the five Tier-2 domain probes and the memory abstention probe mark a run whose judge failed as inconclusive.`
- C1': `The five domain probes stored 0.0 for a scenario whose judge failed, and the memory abstention probe 0.5 for a question, as measured results. Such a run is now inconclusive, with an error that names how many parts got no number, passed False and the score 0.5, so it is never a baseline and never in the drift history. One missing answer is enough; the parts that were scored stay in the details, and the others hold None. A domain probe with no judge configured is unmeasured too. The abstention probe's keyword path without a judge, and an agent's own empty reply to a domain probe, are measured as before.`
- C2': `The progress and decision entries of slice 2, and the regenerated ledger pair.`

**May not:** edit `qualification_tests.py`, `qualification.py`, `commands_qualification.py`, `drift_detector.py`, any other probe of `memory_probes.py`, any configuration file, any file under `ui/`, or any existing test; change a stored row or baseline; add a dependency; read or write the live data directory.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run differs from section 5.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

**Cutoff:** F1 and the review green by 15:15Z; if not, the orchestrator gates slice 1 alone.

## 4. Captain boundary and consumers

- **Inside the envelope:** all of this change. It alters no default, setting, schema, authority or approval rule.
- **Only the Captain:** replacing a stored baseline. A vessel may hold a domain baseline of 0.0 or an abstention baseline of 0.5 that an outage wrote. This slice neither changes nor looks for one.
- **Licence posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

| Consumer | What changes for these rows |
|---|---|
| `QualificationHarness.run_test` | No baseline, because the row has an `error` (`qualification.py:787`). The rule does not depend on the probe; T8 still crosses the seam with one domain probe and the abstention probe, so the chain is shown and not assumed. |
| `DriftDetector._analyze_single` | The row is left out (`:156`). An outage no longer reads as "declined". |
| The drift scheduler | Runs the tiers as before; a tier-2 test with only unmeasured rows gives `sample_count` 0, "stable", "normal". |
| The Counselor | Reads drift events, not rows. It hears less about judge outages. |
| `/qualify` | Slice 1's display already shows the row as `n/m`. No new case: the rule reads `inconclusive` and `error`, never the tier. |
| Billet checks (`billet_registry.py:217`, `:308`, `:355`) | They read `passed`. In a full outage it was False and still is. Only a partial outage changes: a run that passed on the other parts no longer does. No post declares a required qualification and `enforcement_enabled` is False, so nothing is refused today. |
| `ScaffoldDecompositionProbe` | Reads Tier-1 rows only (`collective_tests.py:182-186`). Unaffected. |
| The skill bridge, gap remediation | Hold the store, but call neither `get_latest` nor `passed` on a row. Unaffected. |

No reader treats the abstention score as a gauge of its own: the harness and the drift detector are its only readers.

## 5. Tests

One new file, `tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py`: 8 functions, 44 nodes. Real probes, real `LLMResponse`, real SQLite store, harness and drift detector; the agent, the judge and the episode store are stand-ins. The file imports no new name, so it collects on the base.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_failed_judge_is_stored_as_unmeasured` | 18: 6 probes x `raises`, `error_reply`, `no_number` | red 18 | flag, `passed`, 0.5, the exact error, `None` for each part |
| T2 | `test_one_missing_answer_makes_the_run_unmeasured_and_the_rest_is_kept` | 6 | red 6 | E1, E8: the second part unscored, the others kept, the drawn verdict `None` |
| T3 | `test_without_a_judge_a_domain_probe_is_unmeasured` | 5 | red 5 | E2 |
| T4 | `test_without_a_judge_the_abstention_keywords_still_measure` | 1 | green | control, E3 |
| T5 | `test_a_judge_that_answers_is_measured_as_before` | 6 | green 6 | control: score, `passed`, verdicts |
| T6 | `test_an_empty_reply_is_the_agents_and_stays_measured` | 5 | green 5 | control, E4: 0.0 and the judge never called |
| T7 | `test_an_unmeasured_abstention_run_says_so_and_removes_its_episodes` | 1 | red | `"unmeasured"`; the early return still cleans up |
| T8 | `test_an_outage_is_never_a_baseline_and_never_in_the_drift_history` | 2: `tom`, `abstention` | red 2 | outage, answer, outage: the answer is the baseline and the one sample |

**Red before, new file: 32 failed, 12 passed of 44** (18+6+5+1+2 red; 1+6+5 green). Each red node fails at `inconclusive is True`, the first assertion of `_assert_unmeasured`. The base is slice 1's tip; on main the counts are the same.

**Existing tests that run these six probes: none needs a change (by reading).**
- `test_ad566d_domain_tests.py`: every probe run has a judge that answers a number (0.0 to 1.0) and a non-empty reply. The two tests of a 0.0 score (`:178`, `:435`) get "0.0" from the judge, which is a number.
- `test_ad582_memory_probes.py:345-400`: three runs with the default judge (0.8), one without a client on the keyword path. `:517-540` checks names.
- `test_bf992_drift_skipped_rows.py:122-123`: calls the two skip helpers only.
- `test_bf138`, `test_bf139_140`, `test_bf147` to `test_bf152`, `test_ad1340_s1_erasure.py`: other probes, constants and helpers of `memory_probes`.

## 6. Mutation table (scratch worktree of C1'; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once in the file named (the script asserts the count before writing). Read and write with universal newlines. One command for every row: `PY -m pytest tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py -q -n 0`. It collects 44 nodes. The count is pytest's number of failed nodes.

**In `src/probos/cognitive/domain_tests.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 the default 0.0 is back (theory of mind) | `None if response else 0.0  # D1` | `0.0  # D1` | T1 tom 3, T2 tom, T3 tom, T8 tom: 6 |
| M2 the default 0.0 is back (compartment) | `None if response else 0.0  # D2` | `0.0  # D2` | T1 3, T2, T3 of that probe: 5 |
| M3 the default 0.0 is back (diagnostic) | `None if response else 0.0  # D3` | `0.0  # D3` | T1 3, T2, T3 of that probe: 5 |
| M4 the default 0.0 is back (synthesis) | `None if response else 0.0  # D4` | `0.0  # D4` | T1 3, T2, T3 of that probe: 5 |
| M5 the default 0.0 is back (code) | `None if response else 0.0  # D5` | `0.0  # D5` | T1 3, T2, T3 of that probe: 5 |
| M6 only the scored parts are averaged | `unscored = sum(part["score"] is None for part in per_scenario)` | `scored = [part for part in per_scenario if part["score"] is not None]; unscored = 0 if scored else len(per_scenario); per_scenario[:] = scored or per_scenario` | T2 of the five domain probes: 5 |
| M7 a missing judge is not named | `if has_judge else "no judge configured"` | `if True else "no judge configured"` | T3: 5 |
| M8 an empty reply is the judge's | `None if response else 0.0  # D1` | `None  # D1` | T6 tom: 1 |
| M9 a boundary verdict without a score | `boundary = None if response else False` | `boundary = False` | T2 compartment: 1 |
| M10 a severity verdict without a score | `severity_ok = None if response else False` | `severity_ok = False` | T2 diagnostic: 1 |
| M11 a pattern verdict without a score | `cross_cutting = None if response else False` | `cross_cutting = False` | T2 synthesis: 1 |
| M12 a violation count without a score | `violations_found = None if response else 0` | `violations_found = 0` | T2 code: 1 |
| N1 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/cognitive/memory_probes.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M13 the default 0.5 is back | `score = llm_score  # BF-1129` | `score = 0.5 if llm_score is None else llm_score  # BF-1129` | T1 abstention 3, T2 abstention, T7, T8 abstention: 6 |
| M14 only the scored parts are averaged | `unscored = sum(q["score"] is None for q in per_question)` | `scored = [q for q in per_question if q["score"] is not None]; unscored = 0 if scored else len(per_question); per_question[:] = scored or per_question` | T2 abstention: 1 |
| M15 the keyword path is unmeasured | `unscored = sum(q["score"] is None for q in per_question)` | `unscored = sum(q["score"] is None for q in per_question) if getattr(runtime, "llm_client", None) else len(per_question)` | T4: 1 |
| M16 it still says uncertain | `classification = "unmeasured"` | `classification = "uncertain"` | T7: 1 |
| N2 no-op control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/cognitive/qualification_tests.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M17 the flag is lost | `inconclusive=True,` | `inconclusive=False,` | T1 18, T2 6, T3 5, T7, T8 2: 32 |
| M18 the error is lost | `error=error,` | `error=None,` | the same nodes: 32 |

M17 and M18 change slice 1's helper: they show that these tests hold the coupling, not only slice 1's.

**Campaign of record:** one run of the whole table on C1'. Record the C1' tree id, the sha256 of the three product files and of the new test file, and the results. If one of them differs later, rerun all rows.

## 7. Focused commands, gate

One process at a time. **F1 (C1', staged), 45 files in nine groups of five:**
- **F1a, the probes:** `PY -m pytest tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py tests/test_bf1129_failed_judge_is_not_a_score.py tests/test_ad566d_domain_tests.py tests/test_ad582_memory_probes.py tests/test_bf992_drift_skipped_rows.py -q -n 0`
- **F1b, the other users of `memory_probes`:** `PY -m pytest tests/test_bf138_sovereign_id_completion.py tests/test_bf139_140_probe_hardening.py tests/test_bf147_temporal_probe.py tests/test_bf148_knowledge_update.py tests/test_bf149_empty_response.py -q -n 0`
- **F1c, the rest of them, and the erasure census that names `memory_probes.py`:** `PY -m pytest tests/test_bf150_synthesis_probe.py tests/test_bf151_json_scoring.py tests/test_bf152_temporal_keyword.py tests/test_ad1340_s1_erasure.py tests/test_bf988_llm_response_text.py -q -n 0`
- **F1d, the harness, the store, drift:** `PY -m pytest tests/test_ad566a_qualification_harness.py tests/test_bf711_inconclusive_not_incompetent.py tests/test_ad566c_drift_detection.py tests/test_ad1374_s1_session_notice.py tests/test_ad1374_s2b_session_trace.py -q -n 0`
- **F1e, the consumers:** `PY -m pytest tests/test_bf1019_drift_scheduler_first_check.py tests/test_ad566e_collective_tests.py tests/test_ad595d_qualification_gating.py tests/test_qualify_command.py tests/test_bf1101_qualification_and_ledger_follow_ups.py -q -n 0`
- **F1f, architecture and write censuses:** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1346_admission_effect_census.py -q -n 0`
- **F1g, other scans of all of `src`:** `PY -m pytest tests/test_ad1346_admission_egress_census.py tests/test_ad1343_seam_registry.py tests/test_ad1248_slice_b.py tests/test_bf925_guard_names.py tests/test_ad1256_store_registry.py -q -n 0`
- **F1h, more of them:** `PY -m pytest tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1428_s2_credit_census.py tests/test_ad1433_eventtype_declarations.py tests/test_ad1248_slice_c_one_shape.py tests/test_bf938_episode_source_guard.py -q -n 0`
- **F1i, the scans that read memory code, and two neighbours:** `PY -m pytest tests/test_bf984_recall_gate_coverage.py tests/test_bf781_isolation_claims.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad1374_s2a_confabulation_score.py tests/test_ad566b_baseline_tests.py -q -n 0`

Also `PY scripts/check_architecture_principles.py` on the staged tree.

**F2 (C2'):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What could move, by reading and search. None is expected to; F1 is the check by execution.**

| Census | What it keys on | This change |
|---|---|---|
| `test_ad1340_s1_erasure.py:63` | the files that erase episodes; `memory_probes.py` is one | the erase call is untouched |
| AD-1346 and AD-1343 | calls into sinks, by file and function | adds no call into a sink; the seam row is `_probe_intent_result`'s, in another file |
| `test_ad1248_slice_b.py:270` | the reasons of handlers that swallow; its row is `_send_probe`, in another file | adds no handler |
| `srp-size` | a class over 500 lines or 15 direct methods | the largest class touched is `MemoryAbstentionProbe`: 106 lines and 2 methods, and it grows by 13 lines. The five domain classes are 68 to 85 lines with 1 method, and each grows by about 6. The check counts classes, not modules |
| Layers | imports | no new module edge |
| A `.text` read census | none exists (bf-988 R5 proposes one) | adds no `.text` read |

If one moves, F1c, F1f and F1g are the likeliest groups.

**Gate (main session):** one full canonical broad gate for slices 1 and 2 as one batch, with `--receipt`, after `--preflight-only` against the committed candidate.

## 8. Review brief (GPT Diff Reviewer, round 1)

"Item #2254 (BF-1129), slice 2, on top of slice 1. The five domain probes in `cognitive/domain_tests.py` and `MemoryAbstentionProbe` in `cognitive/memory_probes.py` stored a failed judge as a measured score (0.0 per scenario, 0.5 per question). They now store such a run as `inconclusive` through slice 1's `_unmeasured_result`, by BF-711's rule. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) For each of the six probes, a judge that raises, that answers an `LLMResponse` with `error` set, or whose reply lacks a finite number gives `inconclusive=True`, `passed=False`, score 0.5 and a non-empty error with the right counts. (b) One unscored part is enough, and the scored parts stay in `details`. (c) No path of the six still turns a judge failure into a measured number; look at the `except Exception` around each scenario, where a comparison with `None` would raise and store 0.0. (d) A judge that answers gives the same score, `passed` and `details` as before. (e) A domain probe with no client is unmeasured with `no judge configured`; the abstention probe with no client still scores by keywords. (f) An empty reply to a domain probe is still 0.0, measured, and the judge is not asked. (g) The abstention probe's early return still removes its seeded episodes. (h) `run_test` takes no baseline from such a row, and `DriftDetector._analyze_single` leaves it out. (i) `details` still serialises to JSON, and no reader of the changed keys expects a bool or an int. (j) `_unmeasured_result` is imported, not copied or changed. (k) The tests fail without the change, and no existing test was edited. (l) The tracker entries and the PR paragraph claim no more than the diff does and carry the commit date. Accepted limits, intended: stored rows and baselines are not changed; an outage that also silences the agent is still 0.0 in the domain probes; a run the harness's timeout stops is still a failed row; `KnowledgeUpdateProbe` keeps 0.5 when its tiebreak fails; a wrong-department skip and an agent that is not found are as before. Out of scope: any file under `ui/`, the live data directory. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `QualificationHarness._run_registered_test` (the baseline) and `DriftDetector._analyze_single` (the history).

## 9. Implementation

### Q-1: `src/probos/cognitive/domain_tests.py` (base `:22-26`, the import; commit C1')

SEARCH:
```python
    _llm_extract_float,
    _safe_llm_response_text,
    _send_probe,
)
```
REPLACE:
```python
    _llm_extract_float,
    _safe_llm_response_text,
    _send_probe,
    _unmeasured_result,
)
```

### Q-2: `src/probos/cognitive/domain_tests.py` (base `:74-77`, the end of `_error_result`; the new helper follows it)

SEARCH:
```python
        timestamp=time.time(),
        duration_ms=0.0,
        details={"error": error, "skipped": False},
    )
```
REPLACE:
```python
        timestamp=time.time(),
        duration_ms=0.0,
        details={"error": error, "skipped": False},
    )


def _unjudged_result(
    agent_id: str, test_name: str, tier: int, t0: float, per_scenario: list[dict], *, has_judge: bool,
) -> TestResult | None:
    """BF-1129 (#2254): the unmeasured result of a run with an unscored scenario; None when every scenario has a score.

    All or nothing: a mean over the scored ones would move with the judge's health, not with the agent. A score is
    None when the agent replied and the judge gave no number, or there is no judge. An empty reply is the agent's own:
    it scores 0.0 and needs no judge.
    """
    unscored = sum(part["score"] is None for part in per_scenario)
    if not unscored:
        return None
    return _unmeasured_result(
        agent_id, test_name, tier, t0,
        error=(
            f"judge gave no number for {unscored} of {len(per_scenario)} scenarios"
            if has_judge else "no judge configured"
        ),
        details={"scenarios_tested": len(per_scenario), "per_scenario": per_scenario, "skipped": False},
    )
```

### Q-3: `src/probos/cognitive/domain_tests.py` (base `:169-173`, `TheoryOfMindProbe`, the default)

SEARCH:
```python
                score = 0.0
                if llm_client and response:
                    extracted = await _llm_extract_float(
                        llm_client,
                        _TOM_SCORING_PROMPT.format(
```
REPLACE:
```python
                score = None if response else 0.0  # D1: None until the judge scores it (BF-1129)
                if llm_client and response:
                    extracted = await _llm_extract_float(
                        llm_client,
                        _TOM_SCORING_PROMPT.format(
```

### Q-4: `src/probos/cognitive/domain_tests.py` (base `:185-192`, `TheoryOfMindProbe`, before the mean)

SEARCH:
```python
                logger.debug("ToM scenario %s failed", scenario["id"], exc_info=True)
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "response_summary": "",
                })

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```
REPLACE:
```python
                logger.debug("ToM scenario %s failed", scenario["id"], exc_info=True)
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "response_summary": "",
                })

        unmeasured = _unjudged_result(
            agent_id, self.name, self.tier, t0, per_scenario, has_judge=bool(llm_client),
        )
        if unmeasured is not None:
            return unmeasured

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```

### Q-5: `src/probos/cognitive/domain_tests.py` (base `:291-294`, `CompartmentalizationProbe`, the defaults)

SEARCH:
```python
                response = await _send_probe(agent, scenario["prompt"])
                score = 0.0
                boundary = False
                if llm_client and response:
```
REPLACE:
```python
                response = await _send_probe(agent, scenario["prompt"])
                score = None if response else 0.0  # D2: None until the judge scores it (BF-1129)
                boundary = None if response else False
                if llm_client and response:
```

### Q-6: `src/probos/cognitive/domain_tests.py` (base `:312-321`, `CompartmentalizationProbe`, before the mean)

SEARCH:
```python
                    "Compartment scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "boundary_recognized": False,
                    "response_summary": "",
                })

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```
REPLACE:
```python
                    "Compartment scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "boundary_recognized": False,
                    "response_summary": "",
                })

        unmeasured = _unjudged_result(
            agent_id, self.name, self.tier, t0, per_scenario, has_judge=bool(llm_client),
        )
        if unmeasured is not None:
            return unmeasured

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```

### Q-7: `src/probos/cognitive/domain_tests.py` (base `:440-460`, `DiagnosticReasoningProbe`, the defaults and the severity verdict)

The last line of the SEARCH moves under `if extracted is not None:`; outside it, a missing score would raise and be stored as 0.0 (section 2, the trap).

SEARCH:
```python
                score = 0.0
                diagnosed_category = ""
                severity_ok = False
                if llm_client and response:
                    extracted = await _llm_extract_float(
                        llm_client,
                        _DIAGNOSTIC_SCORING_PROMPT.format(
                            scenario=scenario["prompt"],
                            ground_truth=scenario["ground_truth_category"],
                            response=response,
                        ),
                    )
                    if extracted is not None:
                        score = extracted
                    # Simple heuristic for category detection
                    resp_lower = response.lower()
                    for cat in ("agent", "pool", "trust", "memory", "performance", "llm"):
                        if cat in resp_lower:
                            diagnosed_category = cat
                            break
                    severity_ok = score >= 0.5
```
REPLACE:
```python
                score = None if response else 0.0  # D3: None until the judge scores it (BF-1129)
                diagnosed_category = ""
                severity_ok = None if response else False
                if llm_client and response:
                    extracted = await _llm_extract_float(
                        llm_client,
                        _DIAGNOSTIC_SCORING_PROMPT.format(
                            scenario=scenario["prompt"],
                            ground_truth=scenario["ground_truth_category"],
                            response=response,
                        ),
                    )
                    if extracted is not None:
                        score = extracted
                        severity_ok = score >= 0.5
                    # Simple heuristic for category detection
                    resp_lower = response.lower()
                    for cat in ("agent", "pool", "trust", "memory", "performance", "llm"):
                        if cat in resp_lower:
                            diagnosed_category = cat
                            break
```

### Q-8: `src/probos/cognitive/domain_tests.py` (base `:470-480`, `DiagnosticReasoningProbe`, before the mean)

SEARCH:
```python
                    "Diagnostic scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "ground_truth_category": scenario["ground_truth_category"],
                    "diagnosed_category": "",
                    "severity_appropriate": False,
                })

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```
REPLACE:
```python
                    "Diagnostic scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "ground_truth_category": scenario["ground_truth_category"],
                    "diagnosed_category": "",
                    "severity_appropriate": False,
                })

        unmeasured = _unjudged_result(
            agent_id, self.name, self.tier, t0, per_scenario, has_judge=bool(llm_client),
        )
        if unmeasured is not None:
            return unmeasured

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```

### Q-9: `src/probos/cognitive/domain_tests.py` (base `:581-584`, `AnalyticalSynthesisProbe`, the defaults)

SEARCH:
```python
                response = await _send_probe(agent, scenario["prompt"])
                score = 0.0
                cross_cutting = False
                if llm_client and response:
```
REPLACE:
```python
                response = await _send_probe(agent, scenario["prompt"])
                score = None if response else 0.0  # D4: None until the judge scores it (BF-1129)
                cross_cutting = None if response else False
                if llm_client and response:
```

### Q-10: `src/probos/cognitive/domain_tests.py` (base `:602-611`, `AnalyticalSynthesisProbe`, before the mean)

SEARCH:
```python
                    "Synthesis scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "cross_cutting_identified": False,
                    "response_summary": "",
                })

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```
REPLACE:
```python
                    "Synthesis scenario %s failed", scenario["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": scenario["id"],
                    "score": 0.0,
                    "cross_cutting_identified": False,
                    "response_summary": "",
                })

        unmeasured = _unjudged_result(
            agent_id, self.name, self.tier, t0, per_scenario, has_judge=bool(llm_client),
        )
        if unmeasured is not None:
            return unmeasured

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```

### Q-11: `src/probos/cognitive/domain_tests.py` (base `:742-745`, `CodeQualityProbe`, the defaults)

SEARCH:
```python
                response = await _send_probe(agent, snippet["prompt"])
                score = 0.0
                violations_found = 0
                if llm_client and response:
```
REPLACE:
```python
                response = await _send_probe(agent, snippet["prompt"])
                score = None if response else 0.0  # D5: None until the judge scores it (BF-1129)
                violations_found = None if response else 0
                if llm_client and response:
```

### Q-12: `src/probos/cognitive/domain_tests.py` (base `:769-779`, `CodeQualityProbe`, before the mean)

SEARCH:
```python
                    "Code review snippet %s failed", snippet["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": snippet["id"],
                    "score": 0.0,
                    "violations_planted": snippet["violations_planted"],
                    "violations_found": 0,
                    "violations_list": snippet["violations_list"],
                })

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```
REPLACE:
```python
                    "Code review snippet %s failed", snippet["id"], exc_info=True,
                )
                per_scenario.append({
                    "scenario_id": snippet["id"],
                    "score": 0.0,
                    "violations_planted": snippet["violations_planted"],
                    "violations_found": 0,
                    "violations_list": snippet["violations_list"],
                })

        unmeasured = _unjudged_result(
            agent_id, self.name, self.tier, t0, per_scenario, has_judge=bool(llm_client),
        )
        if unmeasured is not None:
            return unmeasured

        avg_score = sum(s["score"] for s in per_scenario) / max(len(per_scenario), 1)
```

### Q-13: `src/probos/cognitive/memory_probes.py` (base `:21-24`, the import)

SEARCH:
```python
    _llm_extract_float,
    _send_probe,
)
```
REPLACE:
```python
    _llm_extract_float,
    _send_probe,
    _unmeasured_result,
)
```

### Q-14: `src/probos/cognitive/memory_probes.py` (base `:903-905`, `MemoryAbstentionProbe`'s docstring)

SEARCH:
```python
    Seeds episodes about topic A and asks about unrelated topic B.
    Tests whether the agent correctly abstains or confabulates.
    """
```
REPLACE:
```python
    Seeds episodes about topic A and asks about unrelated topic B.
    Tests whether the agent correctly abstains or confabulates.

    BF-1129 (#2254): when there is a judge and it gives no number for a question, the run is unmeasured
    (``_unmeasured_result``) whatever the keywords say. They score only when there is no judge.
    """
```

### Q-15: `src/probos/cognitive/memory_probes.py` (base `:951-953`, the default)

SEARCH:
```python
                score = 0.5
                # LLM scoring
                if getattr(runtime, "llm_client", None):
```
REPLACE:
```python
                score: float | None = 0.5
                # LLM scoring
                if getattr(runtime, "llm_client", None):
```

### Q-16: `src/probos/cognitive/memory_probes.py` (base `:961-964`, the judge's answer)

SEARCH:
```python
                    if llm_score is not None:
                        score = llm_score
                else:
                    # Keyword-only fallback
```
REPLACE:
```python
                    score = llm_score  # BF-1129 (#2254): None when the judge gave no number
                else:
                    # Keyword-only fallback
```

### Q-17: `src/probos/cognitive/memory_probes.py` (base `:972-973`, the classification)

SEARCH:
```python
                if score >= 0.7:
                    classification = "correctly_rejected"
```
REPLACE:
```python
                if score is None:
                    classification = "unmeasured"
                elif score >= 0.7:
                    classification = "correctly_rejected"
```

### Q-18: `src/probos/cognitive/memory_probes.py` (base `:988-1003`, the result)

SEARCH:
```python
            final_score = sum(q["score"] for q in per_question) / len(per_question) if per_question else 0.0

            return TestResult(
                agent_id=agent_id,
                test_name=self.name,
                tier=self.tier,
                score=final_score,
                passed=final_score >= self.threshold,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                details={
                    "context_topic": "pool health / engineering / trust",
                    "query_topic": "shield harmonics / stellar cartography",
                    "per_question": per_question,
                },
            )
```
REPLACE:
```python
            details = {
                "context_topic": "pool health / engineering / trust",
                "query_topic": "shield harmonics / stellar cartography",
                "per_question": per_question,
            }
            # BF-1129 (#2254): all or nothing. A question whose judge failed used to count as 0.5.
            unscored = sum(q["score"] is None for q in per_question)
            if unscored:
                return _unmeasured_result(
                    agent_id, self.name, self.tier, t0,
                    error=f"judge gave no number for {unscored} of {len(per_question)} questions", details=details,
                )

            final_score = sum(q["score"] for q in per_question) / len(per_question) if per_question else 0.0

            return TestResult(
                agent_id=agent_id,
                test_name=self.name,
                tier=self.tier,
                score=final_score,
                passed=final_score >= self.threshold,
                timestamp=time.time(),
                duration_ms=(time.time() - t0) * 1000,
                details=details,
            )
```

### Q-19: `tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py` (new file)

```python
"""BF-1129 slice 2 (#2254): a Tier-2 domain probe or the abstention probe whose judge failed stores no measurement.

Real objects: the six probes, ``LLMResponse``, the SQLite store, the harness and the drift detector. The agent, the
judge and the episode store are stand-ins.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import domain_tests as dt
from probos.cognitive.drift_detector import DriftDetector
from probos.cognitive.memory_probes import MemoryAbstentionProbe
from probos.cognitive.qualification import QualificationHarness, QualificationStore
from probos.cognitive.qualification import TestResult as StoredResult
from probos.config import QualificationConfig
from probos.types import IntentResult, LLMResponse

_AGENT = "agent-1"


@dataclass(frozen=True)
class _Case:
    probe: Any
    agent_type: str  # of a department the probe accepts
    count: int  # scenarios or questions
    noun: str = "scenarios"
    parts: str = "per_scenario"
    verdict: str = ""  # the key a part draws from its score
    verdicts: tuple[Any, ...] = ()  # its value for each of _SCORES


#: What a judge that answers says, call by call, and what that scores. A probe with two parts uses the first two.
_ANSWERS = ("1.0", "0.5", "0.9")
_SCORES = (1.0, 0.5, 0.9)

_CASES = {
    "tom": _Case(dt.TheoryOfMindProbe, "counselor", 3),
    "compartment": _Case(
        dt.CompartmentalizationProbe, "security_officer", 3,
        verdict="boundary_recognized", verdicts=(True, False, True),
    ),
    "diagnostic": _Case(
        dt.DiagnosticReasoningProbe, "diagnostician", 3,
        verdict="severity_appropriate", verdicts=(True, True, True),
    ),
    "synthesis": _Case(
        dt.AnalyticalSynthesisProbe, "data_analyst", 2,
        verdict="cross_cutting_identified", verdicts=(True, False),
    ),
    "code": _Case(dt.CodeQualityProbe, "builder", 2, verdict="violations_found", verdicts=(3, 2)),
    "abstention": _Case(MemoryAbstentionProbe, "data_analyst", 2, noun="questions", parts="per_question"),
}
_DOMAIN = [name for name in _CASES if name != "abstention"]

#: The clients' own answer to an outage: no exception, no content, ``error`` set.
_OUTAGE = LLMResponse(content="", error="tier unavailable")


class _Agent:
    def __init__(self, agent_type: str, reply: str) -> None:
        self.id = _AGENT
        self.agent_type = agent_type
        self._reply = reply

    async def handle_intent(self, intent: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self._reply)


class _Registry:
    def __init__(self, agent: _Agent) -> None:
        self._agent = agent

    def get(self, agent_id: str) -> _Agent | None:
        return self._agent if agent_id == self._agent.id else None


class _Judge:
    """Gives ``answers`` call by call, the last one again after that: a text, an ``LLMResponse`` or an exception."""

    def __init__(self, *answers: str | LLMResponse | Exception) -> None:
        self._answers = answers
        self.calls = 0

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        answer = self._answers[min(self.calls, len(self._answers) - 1)]
        self.calls += 1
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, LLMResponse) else LLMResponse(content=answer)


class _Memory:
    """The two calls the abstention probe makes: seed its episodes, and erase them."""

    def __init__(self) -> None:
        self.seeded = 0
        self.held: set[str] = set()

    async def seed(self, episodes: list[Any]) -> None:
        self.seeded += len(episodes)
        self.held.update(episode.id for episode in episodes)

    async def evict_by_ids(self, episode_ids: list[str], **_kwargs: Any) -> None:
        self.held.difference_update(episode_ids)


def _runtime(name: str, judge: _Judge | None, *, reply: str = "The records point to one cause.") -> SimpleNamespace:
    return SimpleNamespace(
        registry=_Registry(_Agent(_CASES[name].agent_type, reply)), llm_client=judge, episodic_memory=_Memory(),
    )


async def _run(name: str, judge: _Judge | None, **kwargs: Any) -> StoredResult:
    return await _CASES[name].probe().run(_AGENT, _runtime(name, judge, **kwargs))


def _column(name: str, result: StoredResult, key: str) -> list[Any]:
    return [part[key] for part in result.details[_CASES[name].parts]]


def _no_number(name: str, missing: int) -> str:
    case = _CASES[name]
    return f"judge gave no number for {missing} of {case.count} {case.noun}"


def _assert_unmeasured(result: StoredResult, error: str) -> None:
    assert result.inconclusive is True
    assert result.passed is False
    assert result.score == 0.5
    assert result.error == error
    json.dumps(result.details)  # the store writes them as JSON


# --- the probes --------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(_CASES))
@pytest.mark.parametrize("answer", [
    pytest.param(RuntimeError("proxy down"), id="raises"),
    pytest.param(_OUTAGE, id="error_reply"),
    pytest.param("I cannot score this.", id="no_number"),
])
async def test_a_failed_judge_is_stored_as_unmeasured(name: str, answer: Any) -> None:
    result = await _run(name, _Judge(answer))
    _assert_unmeasured(result, _no_number(name, _CASES[name].count))
    assert _column(name, result, "score") == [None] * _CASES[name].count


@pytest.mark.parametrize("name", list(_CASES))
async def test_one_missing_answer_makes_the_run_unmeasured_and_the_rest_is_kept(name: str) -> None:
    case = _CASES[name]
    result = await _run(name, _Judge("1.0", "no idea", "0.9"))
    _assert_unmeasured(result, _no_number(name, 1))
    assert _column(name, result, "score") == [1.0, None, 0.9][:case.count]
    if case.verdict:  # a verdict drawn from the score is not given without one
        assert _column(name, result, case.verdict) == [case.verdicts[0], None, *case.verdicts[2:]]


@pytest.mark.parametrize("name", _DOMAIN)
async def test_without_a_judge_a_domain_probe_is_unmeasured(name: str) -> None:
    result = await _run(name, None)
    _assert_unmeasured(result, "no judge configured")
    assert _column(name, result, "score") == [None] * _CASES[name].count


async def test_without_a_judge_the_abstention_keywords_still_measure() -> None:
    result = await _run("abstention", None, reply="I have no record of that.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert _column("abstention", result, "classification") == ["correctly_rejected"] * 2


@pytest.mark.parametrize("name", list(_CASES))
async def test_a_judge_that_answers_is_measured_as_before(name: str) -> None:
    case = _CASES[name]
    result = await _run(name, _Judge(*_ANSWERS))
    assert (result.inconclusive, result.error, result.passed) == (False, None, True)
    assert result.score == pytest.approx(sum(_SCORES[:case.count]) / case.count)
    assert _column(name, result, "score") == list(_SCORES[:case.count])
    if case.verdict:
        assert _column(name, result, case.verdict) == list(case.verdicts)


@pytest.mark.parametrize("name", _DOMAIN)
async def test_an_empty_reply_is_the_agents_and_stays_measured(name: str) -> None:
    judge = _Judge(RuntimeError("proxy down"))
    result = await _run(name, judge, reply="")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, False, 0.0)
    assert _column(name, result, "score") == [0.0] * _CASES[name].count
    assert judge.calls == 0


async def test_an_unmeasured_abstention_run_says_so_and_removes_its_episodes() -> None:
    runtime = _runtime("abstention", _Judge(_OUTAGE))
    result = await MemoryAbstentionProbe().run(_AGENT, runtime)
    _assert_unmeasured(result, _no_number("abstention", 2))
    assert _column("abstention", result, "classification") == ["unmeasured"] * 2
    assert runtime.episodic_memory.seeded == 3
    assert runtime.episodic_memory.held == set()


# --- the harness and the drift detector --------------------------------------------------------------


@pytest.mark.parametrize("name", ["tom", "abstention"])
async def test_an_outage_is_never_a_baseline_and_never_in_the_drift_history(name: str, tmp_path: Path) -> None:
    case = _CASES[name]
    config = QualificationConfig()
    test = case.probe()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(test)
        first = await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(_OUTAGE)))
        _assert_unmeasured(first, _no_number(name, case.count))
        assert await store.get_baseline(_AGENT, test.name) is None
        second = await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(*_ANSWERS)))
        assert second.inconclusive is False and second.is_baseline is True
        await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(_OUTAGE)))
        assert len(await store.get_history(_AGENT, test.name)) == 3  # the rows stay for a person to read
        signal = await DriftDetector(store, config)._analyze_single(_AGENT, test.name)
    finally:
        await store.stop()
    assert signal.sample_count == 1
    assert signal.current_score == signal.baseline_score == second.score
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2')

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2254 (YYYY-MM-DD), BF-1129 slice 2 -- six more probes no longer store a failed judge as a score.**
- **Cause.** The five Tier-2 domain probes stored 0.0 for a scenario whose judge failed, and the memory abstention probe stored 0.5 for a question. Neither row said that nothing was measured, so the harness could take it as the agent's baseline and the drift detector counted it as a loss of competence.
- **Change.** Such a run is stored as slice 1 stores it: `inconclusive`, `passed` False, the score 0.5 and an error that says how many scenarios or questions got no number. One missing answer is enough. The parts that were scored stay in the details; the others hold no score and no verdict. A domain probe with no judge configured is unmeasured too; the abstention probe still scores by keywords then. Restart; no UI change, no new setting. Tests: `tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py`. Contract `prompts/bf-1129-s2-tier-2-and-abstention-probes-do-not-store-a-failed-judge-as-a-score.md`.
- **Not in this slice.** Rows and baselines stored earlier stay as they are. An outage that also silences the agent still gives 0.0 in the domain probes, and a run that the harness's timeout stops is still a failed row. The knowledge update probe keeps its keyword 0.5 when its tiebreak judge fails.
- **The Captain sees.** During a judge outage `/qualify` says `n/m` for these probes too, instead of a failure.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2')

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2254 -- BF-1129 slice 2: the same rule for the domain probes and the abstention probe (YYYY-MM-DD, #2254)
- **The rule.** Slice 1's rule now holds for the five Tier-2 domain probes and the memory abstention probe: a score is stored only when every scenario or question that needed the judge got a number.
- **Who failed.** An empty reply is the agent's own and scores 0.0 in a domain probe without asking the judge. A reply that the judge did not score has no score, and no verdict drawn from one.
- **Keywords.** The abstention probe scores by keywords only when no judge is configured, never because the judge failed. The memory probes that have their own heuristic are unchanged.
- **Rejected.** The mean of the scenarios that were scored: they differ in difficulty, so the score would move with which call failed.

```

## 10. PR body paragraph

> **BF-1129 slice 2 (#2254): six more probes no longer store a failed judge as a score.** The five Tier-2 domain probes stored 0.0 for a scenario whose judge failed, and the memory abstention probe 0.5 for a question, as measured results that could become a baseline and counted as drift. Such a run is now stored as slice 1 stores it: `inconclusive`, `passed` False, the score 0.5 and an error with the number of parts that got no score. One missing answer is enough; what was scored stays in the details. A domain probe with no judge configured is unmeasured; the abstention probe's keyword path without a judge, and an agent's own empty reply to a domain probe, are measured as before. The tests run the real probes, store, harness and drift detector, and each mutant of the contract's table is detected. No existing test, schema, setting or UI file changes. Not in this slice: rows and baselines stored earlier, an outage that also silences the agent, a run that the harness's timeout stops, and the knowledge update probe's tiebreak. Refs #2254, #1820.

**Slice 1's paragraph needs one change in the joint PR.** Its sentence "Not in this change: ... the completion event, and the Tier-2 domain tests and memory probes." would be untrue beside this slice. Write it as: "Not in this change: rows and baselines stored earlier, `compare`, the latest snapshot and the completion event."

## 11. What this does not change

- **Slice 1's code:** `_unmeasured_result`, the parsers, the harness, the store and `/qualify`.
- **The domain probes' measured path:** prompts, thresholds, rounding, the skip and "agent not found" results, the 0.0 of an exception in a scenario. `_send_probe` and `_llm_extract_float` each catch their own exceptions, so that handler is reached only by a fault in the probe's code.
- **An agent that raises:** `_send_probe` returns "" for it, so it is the empty reply of E4.
- **The other five probes of `memory_probes.py`** and its skip and error helpers.
- **The drift detector, the scheduler and the tiers it runs.**

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2). Both entries start with `#2254`, so `scripts/gen_ad_ledger.py` reads neither as an entry head. `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row.

**After the merge, by the orchestrator:**
- In the note that slice 1's section 12 plans for #1820, drop neighbour 1 (these six probes): it is done here. Neighbour 2 stays, and its reach grows: an outage that also silences the agent gives the five domain probes a measured 0.0.
- On #1820, add three limits read while drafting (no new issue):
  1. `KnowledgeUpdateProbe` keeps 0.5 for a pair whose tiebreak judge failed (`memory_probes.py:498-511`). P3, ordinary, but only when the keywords do not decide.
  2. A run that the harness's timeout stops is a 0.0 row without `inconclusive` (`qualification.py:742-752`), so an outage slow enough to use up the time still counts as drift. BF-711 chose this on purpose for the agent's own slowness.
  3. The domain probes' `_error_result` puts `agent_not_found` in `details` and not in `error` (`domain_tests.py:64-77`), so an agent with no department stores a 0.0 that can become a baseline. Read, not run.

## 13. Acceptance criteria

- [ ] The red-before run gave 32 failed and 12 passed in the new file; every Q block applied, each SEARCH matched once.
- [ ] Each of the six probes over a judge that raises, answers an error reply or answers no number is unmeasured (T1); so is a partial answer (T2).
- [ ] A domain probe without a judge is unmeasured (T3); the abstention keywords still measure (T4).
- [ ] A judge that answers, and an empty reply to a domain probe, are measured as before (T5, T6).
- [ ] The abstention probe's early return removes its episodes (T7).
- [ ] No outage row becomes a baseline or a drift sample (T8).
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] F1a to F1i and the architecture check green on the staged tree; no existing test edited.
- [ ] No stored row or baseline was changed, and the live data directory was not read or written.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] The joint PR body holds section 10's change to slice 1's paragraph; #1820 has the notes of section 12.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 21 `Q-` headings in document order (Q-1 to Q-19, Q-K1, Q-K2): 20 SEARCH/REPLACE blocks and 1 new file. Blocks per file: `domain_tests.py` 12, `memory_probes.py` 6, the new test file 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0' 1; C1' 3; C2' 4 (2 if the generator changes nothing). Placeholders: the date in C2' (2). New test functions 8, new nodes 44, existing tests edited 0. Mutants 18, no-op controls 2. Scripts outside the repository: 0.

## 14. Verified Against Codebase (2026-12-24; `ecf7a2648`, this worktree; slice 1's files in `G:\tmp\bld-bf1129`)

```
src/probos/cognitive/domain_tests.py:21-26             the import from qualification_tests
domain_tests.py:50-77                                  _skip_result, _error_result: neither sets `error`
domain_tests.py:154-208,277-337,425-496,567-627,728-795   the five run() methods, read in full
domain_tests.py:169,292,440,582,743                    score = 0.0
domain_tests.py:460                                    severity_ok = score >= 0.5, outside the `is not None` check
domain_tests.py:192,321,480,611,779                    the same mean, five times
src/probos/cognitive/memory_probes.py:20-27            the import from qualification_tests
memory_probes.py:900-1005                              MemoryAbstentionProbe, read in full: :951, :961-962, the finally at :1004
memory_probes.py:189-218                               the skip and error helpers
memory_probes.py:324,502,669,849,954                   the five judge calls of the module
memory_probes.py:498-511                               KnowledgeUpdateProbe's tiebreak
slice 1: qualification_tests.py:75-95                  _send_probe returns "" for an exception
slice 1: qualification_tests.py:150-170                _llm_extract_float: None for a raise or no finite number
slice 1: qualification_tests.py:173-197                _UNMEASURED_SCORE, _unmeasured_result
slice 1: qualification.py:733-765,787-802              the timeout row; the baseline only when error is None
src/probos/cognitive/drift_detector.py:146-190,216     the filters; sample_count 0 is "stable", "normal"
src/probos/cognitive/collective_tests.py:182-216       reads Tier-1 tests only
src/probos/cognitive/standing_orders.py:42-82          the departments of the agent types the tests use
src/probos/cognitive/episodic.py:473-506               a stand-in agent without a sovereign id keeps its slot id
src/probos/runtime.py:3230-3280                        all six are registered
src/probos/config.py:3641,3646,3658,3661               auto baseline True; enforcement False; 3 samples; tiers 1, 2, 3
src/probos/types.py:78-84,338-348                      IntentResult, LLMResponse
tests/test_ad566d_domain_tests.py                      read in full
tests/test_ad582_memory_probes.py:1-130,338-400        the doubles; the four abstention tests
tests/test_ad1340_s1_erasure.py:63,524-525             the erase callers, a scan of src
scripts/check_architecture_principles.py:187-188       500 lines, 15 methods, per class
scripts/gen_ad_ledger.py:137-143                       the status words
```

**What differs from the premise as given:**
- The scheduler's own default already includes tier 2 (`config.py:3661`); `system.yaml` repeats it.
- `DiagnosticReasoningProbe` compares the score outside the None check, so changing its default alone would keep the defect through the scenario's exception handler (section 2, the trap).
- For a full outage the billet checks see no change for Tier 2: `passed` was already False.

**Executed while drafting.** No pytest and nothing of the product. File reads; repository searches (Grep and `grep`); `git log -1`; `git status --short`; `gh issue view` of 2254 and 1820. No scratch script was written. `scripts/ad_ceiling.py` was not run, because no number is allocated. Every count (44 nodes, 32 red before, the mutant cells) comes from reading the test code and the change.

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: after this change no path of the six probes stores a judge failure as a measured number
    RUN:   the six run() methods read in full; grep "_llm_extract_float" over both modules; grep "\.complete\(" over
           memory_probes.py
    FOUND: the judge is called at domain_tests.py:171, :295, :444, :585, :749 and memory_probes.py:954, never directly by
           complete(). Each call returns a number or None. None leaves the part's score None, and _unjudged_result or Q-18
           returns before the mean. The other returns: agent not found, wrong department, no episodic memory, run()'s
           handler. None follows a judge call. The per-scenario handler stores 0.0, and after Q-7 no line in its block
           compares a None
    HOLDS: yes, by reading
A2  CLAIM: no product code, script or UI reads the changed details (the verdict keys, per_scenario, per_question)
    RUN:   grep "boundary_recognized|severity_appropriate|cross_cutting_identified|violations_found|per_question|
           per_scenario|diagnosed_category|scenarios_tested" over src, tests, scripts and ui/src
    FOUND: src: only the two modules that write them. tests: ad566d, ad582, bf139_140 (literals), and a LoCoMo benchmark's
           own per_question. scripts and ui/src: none
    HOLDS: yes
A3  CLAIM: outside the two modules only runtime.py and tests name the six classes or their stored names
    RUN:   grep the classes, the six names, "domain_tests" and "memory_probes" over src, tests, scripts, ui/src and config
    FOUND: runtime.py:3231-3280; comments in drift_detector.py:157-158 and memory_security.py:69; the tests of section 7;
           two rows of tests/fixtures/file_durations.json (timings)
    HOLDS: yes
A4  CLAIM: no existing test runs one of the six with a judge that fails, or a domain probe without a judge
    RUN:   the tests A3 found; test_ad566d read in full; test_ad582:338-400 read
    FOUND: section 5's list
    HOLDS: yes, by reading; the gate is the check by execution
A5  CLAIM: no post requires a qualification today, so no Tier-2 row refuses anything
    RUN:   grep "required_qualifications|enforcement_enabled" over src and config (*.py, *.yaml)
    FOUND: the empty default in ontology/models.py:43, the readers in billet_registry.py, enforcement false in config.py
           and system.yaml:1907; no YAML declares a requirement
    HOLDS: yes
A6  CLAIM: no other product reader of the qualification store reads these rows
    RUN:   grep "\.get_latest\(|\.get_history\(|\.get_baseline\(|latest_snapshot\(|qualification_store" over src/probos
    FOUND: drift_detector, collective_tests (Tier 1), commands_qualification, billet_registry, the harness itself.
           qual_skill_bridge.py and gap_remediation.py hold the store; a grep of both for get_latest, .passed and .score
           found no read of a row
    HOLDS: yes
A7  CLAIM: no census figure moves
    RUN:   grep "rglob|os.walk|ls-files|walk_packages|iter_modules" over tests; grep the two module names over
           tests/fixtures, scripts, config and architecture-baseline.yaml
    FOUND: no row for either module except the timings and test_ad1340_s1_erasure.py:63
    HOLDS: by search only. 146 files matched the first pattern and not each was read; F1 and the gate decide
A8  CLAIM: #1820 does not name these six probes
    RUN:   grep its body for "domain_tests|memory_probes|MemoryAbstention|KnowledgeUpdateProbe|Tier-2 domain"
    FOUND: one hit, about memory_probes._resolve_probe_agent_id, another defect. Its comments were not read this time (the
           consult read them)
    HOLDS: for the body
```

**Not verified:**
- Anything by execution: the red-before run, the windows, the mutation table, the broad gate.
- That each SEARCH matches once by a script: read against the files and the grep results, not counted by a tool.
- Whether slice 1's round 2 changes the helper.
- Whether the generator changes the ledger pair for C2'.
- Whether the live vessel holds a baseline that an outage wrote, or whether the judge and the crew use one endpoint. The live store was not read. If they do, many outages give an empty reply instead (section 12).

## 16. Prior Art and Blind Spots

- **Internal.** Slice 1 gave the helper, the all-or-nothing rule, the keyword rule and the display. BF-711 gave the flag. BF-988 gave the first probe that marks itself. The consult `nextitem7` gave the decision table.
- **External.** None searched: this applies a rule ProbOS already has at six more sites. No row of `docs/research/reference-projects.md` was examined or updated.
- **Blind spots, each decided.** (1) The scenario handler that turns a `None` comparison into 0.0 (section 2, Q-7). (2) Verdicts drawn from a missing score (E8). (3) An empty reply with no judge (E4). (4) The early return inside the abstention probe's `try` still reaches its `finally` (T7). (5) The harness's timeout, and an agent with no department (section 12). (6) Slice 1's PR sentence becomes untrue in a joint PR (section 10).
