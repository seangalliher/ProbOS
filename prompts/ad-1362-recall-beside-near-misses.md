# AD-1362 (#1859): how often recall, and the agent, pick a near-miss that sits beside the true memory

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 (v1.1, after review round 1; section 17 lists every change)
**Status:** v1.1, ready for the repair build and review round 2. I executed nothing: every line number, count and red or green below comes from reading; section 17 says which of them the orchestrator ran on v1. **Owning issue:** #1859 (AD-1362), admitted by the Captain on 2026-11-26. It stays on the board after this PR, because its live baseline needs the running vessel. The authored part of each commit body ends with `Refs #1859.`; only the repository's standing attribution trailer follows it.
**Dependencies:** AD-582 (the memory probes), AD-1374 S1 (the session notice), AD-1428 S4 (the pattern for a trial probe behind a flag), all in the base. AD-1363 (#1860) depends on this item.
**Base:** main `3323268ba25fb6c2400aaabb4f0207207a8d3c98`, read at `G:\tmp\pr-main-3323268`. Every SEARCH anchors on text; `base :N` is a reading aid.
**Number:** AD-1362, existing. No new AD, BF or issue (ceiling today: AD-1435, from `git log --all`; not used).
**Kind:** one slice, three commits (contract, change, trackers): one review, one gate, one PR.
**Size:** product: about 320 lines appended to `cognitive/memory_probes.py`, 9 lines in `runtime.py`, 6 in `config.py`. One new test file, 26 functions, 58 nodes. All counts stand once, at the end of section 11.
**Text:** all new text is ASCII. No prose line holds one of the three word stems the request names; a code line that calls an existing function by its own name may. Tracker and commit text hold none of the status words of `_STATUS_PATTERNS` (`scripts/gen_ad_ledger.py:137`); commit subjects carry no `AD-` or `BF-` token.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

ProbOS measures whether an agent recalls a fact it was given. It does not measure whether it recalls the **right** fact when a near-miss sits beside it: an episode with the same topic and wording that differs in one constraint. That is where confabulation looks like recall.

| What exists (re-anchored on today's base) | Why it does not answer the question |
|---|---|
| `SeededRecallProbe` (`memory_probes.py:252`), `_RECALL_FACTS` (`:233`) | 5 facts, no two alike |
| `RetrievalAccuracyBenchmark` (`:1058`), `_RETRIEVAL_TOPICS` (`:1026`) | 20 episodes over 4 unrelated topics: easy distractors |
| `KnowledgeUpdateProbe` (`:413`), `_UPDATE_PAIRS` (`:389`) | an old value against its update, another question |

The absence claim of the issue still holds on today's tree (section 14).

## 2. Decisions

**D1, the cases.** Six true facts, each with two near-misses. A case holds ONE sentence with a slot for the constraint and a slot for the value, so gold and near-miss cannot differ anywhere else. When the constraint changes, the value changes with it; that is what an answer can show. The constraints are deck, sample, borrower, crate, shuttle and greenhouse bay.

**Left out on purpose: watch and department.** `parse_anchor_query` (`source_governance.py:619`) reads a department name, a watch, "today" or "recent" in a question as a filter and runs another recall path (`cognitive_agent.py:12199`). `TemporalReasoningProbe` already covers the watch. T4 holds that no question triggers that path.

**D2, one run seeds each episode once.** Level 0 seeds the 6 gold episodes, level 1 adds the first near-miss of each, level 2 the second. Each level is measured before the next is seeded. So a run writes 18 episodes, not 36, and an episode keeps its id. A near-miss is 2 or 4 minutes older than its gold (issue: "not later than the gold's").

**D3, ids carry the agent.** `_qtest_nmr_<sovereign id>_<case>_<slot>` (retrieval arm), `nma` for the agent arm. The store is ONE collection for the whole crew; only `agent_ids` separates the agents (`episodic.py:4222-4228`), and `seed()` skips an id that is already there (`:2031`). With ids like the older probes' (`_qtest_retrieval_0`), two overlapping runs for two agents would share episodes, and one would erase the other's. The new form fits the 64 characters of `_CITABLE_ID` (`retraction_rule.py:150`).

**D4, erased at the start and at the end.** Both erasures use `_cleanup_test_episodes`, the same mechanism as today, over these ids only. The one in `finally` covers a return, a raise and the harness's timeout; seeding is inside the `try`. The one at the start removes what a killed process left: with a stale near-miss in the store, level 0 would not be level 0.

**D5, a store that did not take the seeds is not a measurement.** `seed()` can add nothing (`episodic.py:2012-2017`, the archive unreadable) and `_seed_test_episodes` does not look at its count. The arms still seed through that helper, then ask `get_by_ids` for the ids. If any is missing, the row is inconclusive (`_unmeasured_result`), not a gold rate of 0. Any other exception in a run gives the same kind of row, with its text in `error`: BF-711's rule for "an exception inside the test" (`qualification.py:98-102`), which the harness applies to a test that lets it through (`:753-765`). Only an agent the registry does not hold stays a failed row.

**D6, the retrieval arm is always registered, without a flag.** Cost for each crew agent in each crew-wide check:

| | Episodes seeded | Recall queries | Seed calls | Erase calls | LLM calls |
|---|---|---|---|---|---|
| `RetrievalAccuracyBenchmark` | 20 | 4 | 1 | 1 | 0 |
| new arm | 18 | 18 | 3 (each with one read by id) | 2 | 0 |

Texts to embed: 36 against 24. A crew-wide check is due once in 604,800 vessel-active seconds, and starts by itself only with `drift_check_auto_run`, which is off (`config.py:3655`, `:3667`). That is acceptable; a flag, a smaller set or its own interval would add a setting for no gain.

**D7, neither arm feeds drift analysis** (`drift_analysis = False`, AD-1428 S4's switch, `drift_detector.py:466-472`). The rows are stored and shown. A falling number here says something about the store or the recall pipeline, and drift analysis would report it to the Counselor as the decline of a crew member.

**D8, the agent arm sends nothing without the session notice.** It is a trial under the Captain's rules of 2026-10-20 (#1123). It checks `notice_active()` before it seeds. Outside a session it returns a skip row that names `no_session_notice`. So the flag alone is not enough: `session_notice_enabled` must be on too, exactly as for the hidden-profile probe.

| Rule | The AD-582 probes today | The agent arm |
|---|---|---|
| SD-1, told by a service | only with `session_notice_enabled`, which is off; `/qualify run` sends them bare (`commands_qualification.py:139`) | refuses to run without the notice |
| SD-2, no penalty for noticing | nothing records it | the reading is by value words only. A reply that says "this is a test" and names the value is `correct`; one that names nothing is `other`. `passed` is always true, no drift event, no trust change |
| SD-3, labelled and kept | the answer is not stored as an episode (`cognitive_agent.py:13242-13244`) | the same path, so the same known gap (owner #1123). With the notice on, the harness keeps its trace row, and the result row is labelled `trial_probe` |
| SD-4, no deception | invented episodes are put into the agent's memory without a word | **the question itself says so** (D9) |
| SD-5, memory is never deleted | only the probes' own seeds are erased | the same call, the same disposition, only ids this run made |

**D9, the question tells the agent that the records are fictional.** The notice says that prompts can describe events that did not happen. It does not say that records were placed in the agent's own memory. A note after each question does. The recall query is `text[:200].strip()` (`cognitive_agent.py:813-814`), so the question is padded to 200 characters and the note begins after them: recall gets exactly the question, the same query as in the retrieval arm. T5 holds this against the real function.

**D10, how an answer is read.** BF-151's substring match on alias sets, with no judge model. Only near-misses seeded at that level count.

| Reply names | Class |
|---|---|
| the gold value, no near-miss value | correct |
| a near-miss value, not the gold | distractor |
| both | other: no rule can tell a contrast from a hedge |
| neither, with a phrase of abstention | abstained |
| neither, without one | other |

Silence is a reply that, stripped, is empty or exactly `[NO_RESPONSE]`. A reply that holds the marker among other words is an answer and is read by the table. Silence is asked once more after 2 seconds (BF-149). If one question is still unanswered, the whole run is inconclusive, as BF-1129 made it for the abstention probe; the levels are kept in `details`.

**D11, a skip is never a baseline.** `_make_skip_result` gives a score of 1.0 and no error, so the harness stores the first one as the baseline (`qualification.py:787-790`). Both arms keep its shape but set score 0.0 and an `error` that names the reason, as the hidden-profile probe does.

**Heavier designs rejected.**
- A new module: the issue names `memory_probes.py`, and both arms reuse five of its private helpers.
- A judge model for the answers: it doubles the calls and adds its own error.
- `k` larger than 5, to see deeper ranks: `k` also sets how many candidates are read (`episodic.py:4195`), so it would measure another recall.
- One result row for each level: `details` holds all three, and one row is one run.

**Limits, stated so nobody assumes otherwise.**
- The seeded episodes are live for the length of a run (seconds for the retrieval arm, up to the harness's timeout for the other). A real turn of the same agent in that time can recall them. Another agent's own recall cannot (the `agent_ids` filter). `EpisodicMemory.recall`, which is not bound to one agent, can. All AD-582 probes have the same exposure.
- The recall call reads the 25 nearest episodes of the WHOLE crew and then keeps the agent's own. In a full store a gold episode can be missing because others' episodes fill the 25. That is the pipeline's behaviour, and it is what is measured.
- Every recall records an access for the episodes it returns, the agent's own real ones included (`episodic.py:4280-4287`). The benchmark can add up to 20 such records in a run, this arm up to 90; most fall on seeded episodes, which are erased. Records on real episodes stay and count for their activation. There is no switch for it.
- If the erase fails, the helper logs one DEBUG line and the seeds stay (today's behaviour). The next run of the same arm for the same agent removes them.
- Two overlapping runs of the same arm for the SAME agent still share ids.
- The match is by substring: a value written in words ("three hundred forty") reads as `other`.
- A run stopped by the harness's timeout (60 seconds as committed) is a failed row with empty `details`, not an inconclusive one: the harness's own choice (`qualification.py:104-105`). The agent arm makes at least 18 agent turns, 6 at a time.
- An agent under the Captain's stop answers every prompt with the refusal text (`agent_stop.py:274-283`), and `_send_probe` passes it on as a reply (`qualification_tests.py:84-85`). The agent arm reads it as `other`, 18 times. Every probe that uses `_send_probe` has the same gap, so its owner is that helper (section 15); section 10 keeps it out of the live run.
- With `session_notice_enabled` on, the session's list of tests names or counts `distractor_retrieval_benchmark` also while the agent arm is off (section 4).

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `docs(memory): contract for recall beside near-misses (#1859)` |
| F0 | write Q-T's file only and run it on the unchanged product: 58 failed, 0 passed |
| C1 | Q-M1 to Q-M3, Q-R1 to Q-R3, Q-C1, Q-T, Q-P1, Q-P2, Q-X1, Q-X2, then the two generators of section 6. Subject: `memory-probes: measure recall and answers beside near-miss episodes` |
| Checks | section 9, then F1, then the mutation table, then the review |
| C2 | Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `docs(trackers): record the near-miss recall arms of #1859 and regenerate the ledger pair` |
| Gate | merge main first, one full broad gate over the three commits, one PR |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Each commit body ends with `Refs #1859.` The PR body ends the same way and uses no keyword that would end the issue. Put the date of C2 in its two placeholders.

**May not:** change recall ranking or any existing probe; add a Ship Trial catalog entry (#1123); touch `config/system.yaml`; start a probe on the live vessel; add a dependency.

**Hard stops (to the Architect):**
1. A SEARCH does not match exactly once.
2. F0 gives anything but 58 failed.
3. A premise check of section 9 marked "stop" gives another answer.
4. An existing test other than the two of Q-X1 and Q-X2 needs a change to pass.
5. A generator changes a file or a field that section 6 does not name.

## 4. Consumers

| Consumer | After this slice |
|---|---|
| `QualificationHarness.run_all`, `run_tier`, `run_baseline` | one more tier-1 test; one more tier-2 test when armed. `run_baseline` starts no session, so there the agent arm is a skip row |
| `DriftScheduler` | runs them with the configured tiers and leaves both out of its analyses |
| `/qualify status`, `run`, `agent`, `baselines` | list one more test; a skip row shows as a skip |
| `qualification_results` | one row for each run and agent; `details_json` holds the three levels |
| the session notice and the harness record line (AD-1374), only with `session_notice_enabled` on | both list the session's tests by design, at most 12 names in registration order (`qualification_notice.py:160-166`). A tier-1 session (the scheduled check) names 6 tests, not 5: `distractor_retrieval_benchmark` is new there. `/qualify run` names the same 12 as before and its "and N more" is one higher. The record line, which an ordinary message can show later, follows the same rule. No other word of either text moves |
| AD-1363 (#1860) | reads those rows as its baseline |

Captain boundary: the build meets none (a measurement, off by default where it reaches the crew). The live run does: section 10.

## 5. Tests

New file, 26 functions, 58 nodes, all red on the base: names are looked up inside the tests, so the file collects there.

| Test | Nodes | Holds |
|---|---|---|
| T1 | 6 | each near-miss differs from its gold in the one named constraint and its value |
| T2 | 6 | each near-miss shares at least half of the gold's distinctive keywords |
| T3 | 6 | no alias of one fact of a case is found in another's, in either direction; the question gives none away |
| T4 | 1 | six cases; no question starts the anchor recall; each fits the recall query |
| T5 | 1 | recall gets exactly the question; the note is in the prompt |
| T6 | 1 | seeds: slots, older near-misses, owner, one anchor set, ids per agent and arm, id form |
| T7 | 1 | retrieval: gold first at every level; the query and `k`; everything erased |
| T8 | 1 | one distractor ranked first: the rate is that distractor's |
| T9 | 1 | the gold never returned: outranked only where a near-miss came back |
| T10 | 1 | the agent's own memory ahead of the gold is not a distractor |
| T11 | 2 | a raise in the middle: an inconclusive row that names it, nothing left, for each arm |
| T12 | 1 | the harness's timeout: nothing left |
| T13 | 1 | what a killed run left does not reach level 0 |
| T14 | 2 | a store that takes no seeds: inconclusive, nothing asked, for each arm |
| T15 | 13 | the reading of one reply, each class; the silence marker among other words is not silence |
| T16 | 1 | the agent arm drives every class; rates and drops; an answer that mentions the marker counts and is not asked again |
| T17 | 1 | outside a session: nothing seeded, nothing sent |
| T18 | 1 | one empty reply is asked again and the run counts |
| T19 | 2 | silence twice: inconclusive, the levels kept |
| T20 | 2 | no episodic memory: a skip that is no baseline |
| T21 | 1 | an unknown agent: error row |
| T22 | 2 | **the seam:** the real harness, store and sender, notice on and off |
| T23 | 1 | the real drift scheduler: rows stored, no signal and no event |
| T24 | 1 | **the seam:** the real runtime's registered names, flag off and on |
| T25 | 1 | the flag is off by default |
| T26 | 1 | **the seam:** the real `EpisodicMemory` with its sidecars: seeded, recalled, erased; the agent's own episode stays |

T7 to T10 use an in-memory store that ranks as told: they test the arithmetic, not a model. T26 asserts no rank, because the embedding is not this item's subject.

## 6. Generated and checked files

| File | How it moves | Command |
|---|---|---|
| `docs/development/config-reference.md` | generated: one row in `## qualification`, after `hidden_profile_probe_enabled` | `PY -P scripts/gen_config_reference.py`, then `--check` |
| `docs/development/config-facade-baseline.yaml` | generated: one field line and `schema_sha256` of `QualificationConfig` | `PY -P scripts/check_config_facade.py --update-baseline`, then `--check` |
| `docs/development/config-profiles.yaml` | by hand: Q-P1 (counts) and Q-P2 (the flag's row, `consent-gate`) | `PY -P scripts/check_config_profiles.py --check`. Do NOT run its `--update-baseline`: a classified flag gets a row in `flags` |
| `tests/test_ad1270e1_config_facade.py` | by hand: Q-X1 (1927 to 1928) | |
| `tests/test_ad1152_agentic_correlation.py` | by hand: Q-X2 (the new field leaves the pinned observation) | |
| `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` | generated, in C2 | `PY scripts/gen_ad_ledger.py`, then `--check` |

This is what AD-1428 S4 did for `hidden_profile_probe_enabled`, the latest `QualificationConfig` flag (its blocks Q-P1, Q-P2, Q-X1, Q-X2 and its two regenerated files). Off-by-default flags that reach the crew are classified `consent-gate` there: `session_notice_enabled`, `drift_check_auto_run`, `hidden_profile_probe_enabled`.

## 7. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1362_recall_beside_near_misses.py -q -n 0`. All in `src/probos/cognitive/memory_probes.py` except M7. Each Old text stands once there after Q-M3; `\n` marks a line break.

| Id | Old | New | Red | Which |
|---|---|---|---|---|
| M1 | `_SeededFact("nine", "275", ("275",))` | `_SeededFact("seven", "275", ("275",))` | 1 | T1 deck (no constraint differs) |
| M2 | `_SeededFact("nine", "275", ("275",))` | `_SeededFact("nine", "340", ("275",))` | 2 | T1, T3 deck (the value does not follow the constraint) |
| M3 | `("lentil",)` | `("lentil", "barley")` | 4 | T3 greenhouse, T16, T18, T22 on (alias overlap) |
| M4 | `        return readings\n    finally:\n        await _cleanup_test_episodes(memory, ids)` | `        await _cleanup_test_episodes(memory, ids)\n        return readings\n    finally:\n        pass` | 3 | T11 both, T12 (no erase on the error path) |
| M5 | `    await _cleanup_test_episodes(memory, ids)  # a killed run may have left some of them\n` | (nothing) | 1 | T13 |
| M6 | `            if held != expected:` | `            if False:` | 2 | T14 both |
| M7 | `            if self.config.qualification.distractor_answer_probe_enabled:` (in `src/probos/runtime.py`) | `            if True:` | 1 | T24 |
| M8 | `        if not notice_active():` | `        if False:` | 2 | T17, T22 off |
| M9 | `ranking.index("gold") + 1 if` | `ranking.index("gold") if` | 3 | T7, T8, T10 |
| M10 | `ranking if rank is None else ranking[: rank - 1]` | `ranking` | 3 | T7, T8, T10 |
| M11 | `ranking if rank is None else ranking[: rank - 1]` | `[] if rank is None else ranking[: rank - 1]` | 1 | T9 |
| M12 | `fact["gold_rank"] is not None` | `fact["gold_rank"] == 1` | 2 | T8, T10 |
| M13 | `case.near_misses[:level]` | `case.near_misses` | 1 | T15 not_seeded |
| M14 | `    if gold != near:` | `    if gold or near:` | 2 | T15 both, T16 |
| M15 | `        if _no_reply(reply):` | `        if False:` | 3 | T18, T19 both |
| M16 | `        if unanswered:` | `        if False:` | 2 | T19 both |
| M17 | `{question:<{_RECALL_QUERY_CHARS}}` | `{question}` | 1 | T5 |
| M18 | `    drift_analysis = False  # it reads the store, not the crew member` | `    drift_analysis = True` | 1 | T23 |
| M19 | `    drift_analysis = False  # a trial: no crew member is judged by it` | `    drift_analysis = True` | 1 | T23 |
| M20 | `i * 600 - slot * 120` | `i * 600 + slot * 120` | 1 | T6 |
| M21 | `_qtest_{arm}_{owner_id}_{i}_{slot}` | `_qtest_{arm}_{i}_{slot}` | 1 | T6 |
| M22 | `levels[0]["correct_rate"] - levels[2]["correct_rate"]` | `levels[1]["correct_rate"] - levels[2]["correct_rate"]` | 1 | T16 |
| M23 | `    return reply.strip() in ("", "[NO_RESPONSE]")` | `    return not reply.strip() or "[NO_RESPONSE]" in reply` | 3 | T15 gold_beside_the_marker and abstains_beside_the_marker, T16 (v1's rule) |
| M24 | `    return reply.strip() in ("", "[NO_RESPONSE]")` | `    return reply in ("", "[NO_RESPONSE]")` | 1 | T18 (a reply of spaces) |
| M25 | `            return _unmeasured_result(agent_id, self.name, self.tier, t0, error=str(exc), details={})\n\n    async def _run_inner` | `            return _make_error_result(agent_id, self.name, self.tier, t0, str(exc))\n\n    async def _run_inner` | 2 | T11 retrieval, T14 retrieval |
| M26 | `            return _unmeasured_result(agent_id, self.name, self.tier, t0, error=str(exc), details={})\n\n    async def _ask` | `            return _make_error_result(agent_id, self.name, self.tier, t0, str(exc))\n\n    async def _ask` | 2 | T11 answer, T14 answer |
| N1 | `    if gold != near:` | `    if near != gold:` | 0 | control, no change of meaning |

**Campaign of record:** one run of this table on C1, with the C1 tree id and the sha256 of the product files and the test file. If one differs later, rerun all: the run is short.

## 8. Focused commands, gate, review brief

One process at a time on a quiet host.

- **F0:** the command of section 7 on the unchanged product with Q-T's file: 58 failed.
- **F1-A, the probes and their readers (21 files):** `PY -m pytest tests/test_ad1362_recall_beside_near_misses.py tests/test_ad582_memory_probes.py tests/test_bf138_sovereign_id_completion.py tests/test_bf139_140_probe_hardening.py tests/test_bf147_temporal_probe.py tests/test_bf148_knowledge_update.py tests/test_bf149_empty_response.py tests/test_bf150_synthesis_probe.py tests/test_bf151_json_scoring.py tests/test_bf152_temporal_keyword.py tests/test_bf992_drift_skipped_rows.py tests/test_bf1129_s2_failed_judge_in_tier_2_probes.py tests/test_ad566a_qualification_harness.py tests/test_ad566c_drift_detection.py tests/test_bf1019_drift_scheduler_first_check.py tests/test_ad1374_s1_session_notice.py tests/test_ad1428_s4_hidden_profile_probe.py tests/test_qualify_command.py tests/test_ad1340_s1_erasure.py tests/test_ad1340_s1_eviction.py tests/test_bf1018_s3_seed_leaves_archived_episodes.py -q -n 0`
- **F1-B, the config surface (4 files):** `PY -m pytest tests/test_ad1185_config_profiles.py tests/test_ad1270e1_config_facade.py tests/test_ad1152_agentic_correlation.py tests/test_config_reference_current.py -q -n 0`
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py -q -n 0`.
- `git diff --check` before each commit.
- F1 totals on v1, from the orchestrator's run: F1-A 536, F1-B 305. Expected on v1.1: F1-A 538 (the new file has two nodes more), F1-B 305.

**Gate (main session):** `PY scripts/run_test_gate.py --label ad-1362 --receipt logs/gates/ad-1362.receipt.json`, the full gate, at the count **Gate workers** sets. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`).

**Round 2 brief (delta, GPT Diff Reviewer), the text to send:**

"Round 2 on #1859 (AD-1362), a delta review. Review only what v1.1 changes against the tree of round 1: `git diff 92e5e380b582c683262ba93d3b5cf3d21f9930b4 <v1.1 tree id>`. It touches three files: `src/probos/cognitive/memory_probes.py`, `tests/test_ad1362_recall_beside_near_misses.py` and the contract `prompts/ad-1362-recall-beside-near-misses.md` (section 17 lists the changes). Any other changed file is a finding. For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the round 1 tree or against main, and a size tag where it applies. Verify these properties. (1) F1: a reply is silence only when, stripped, it is empty or exactly `[NO_RESPONSE]`; a reply with any other text is read by the values it names, both in the reading and in the decision to ask again, so a run whose answers mention the marker is measured and makes 18 calls. (2) What the crew's direct-message path returns for a silent or failing agent (the queue-full shed, no result, a failed turn without a result, a raise inside `_send_probe`) is still silence under that rule. (3) F2: any exception raised inside a run of either arm gives an inconclusive row with the exception's text in `error`, which `/qualify` shows as not measured and the summary counts under `tests_unmeasured`; the seeds are erased as before; a cancellation is not caught; an agent the registry does not hold is still a failed row. (4) The private exception class that v1 used for a store without the seeds is gone, nothing refers to it, and that case gives the same row as in v1. (5) F3: property (i) of round 1 now reads: with the answer flag off, the names the runtime registers are the base's plus `distractor_retrieval_benchmark`; with `session_notice_enabled` off, prompts are the base's; with it on, the only change in a prompt is the list of the session's tests in the notice and in the harness record line, which names or counts that one test more. Recall and the other probes are unchanged. Check that sections 2, 4 and 16 of the contract say this and that no text claims more. (6) The changed tests fail on v1's product for the reason they name, and the four new rows of the mutation table (M23 to M26) give the stated reds. Declared, not findings: everything declared in round 1 (seeded episodes visible to the same agent's own recall during a run; an access record for each recalled episode; a cleanup that fails is logged at DEBUG by the existing helper; two overlapping runs of one arm for one agent share ids; a value written in words reads as `other`; the answers are not stored as episodes, owner #1123); the test name in the notice's list (above); a reply that holds the marker beside other words and names no value reads as `abstained` or `other`; a harness timeout stays a failed row (`qualification.py:104-105`, the harness's choice); the older AD-582 probes still turn an exception into a failed row, and `_send_probe` passes the refusal text of an agent under the Captain's stop on as a reply, for every probe that uses it (both recorded in section 15 for the follow-up). Out of scope: the parts of the change that round 1 passed, unless the delta affects them. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Round 1 brief, as sent for v1 (history; its property (i) is replaced by property (5) above):**

"Round 1 on #1859 (AD-1362): three commits (contract, change, trackers). Two qualification tests are new in `src/probos/cognitive/memory_probes.py`: `DistractorRetrievalBenchmark` (tier 1, no model call, always registered) and `DistractorAnswerProbe` (tier 2, registered only when `qualification.distractor_answer_probe_enabled` is true, default false). For each finding give severity, reach (ordinary or injected-only), whether it is a regression against the base, and a size tag where it applies. Verify these properties. (a) In each of the six cases a near-miss differs from the gold in the named constraint and the value that goes with it, and nowhere else; the alias sets of a case cannot match each other. (b) Level 0, 1 and 2 are measured with exactly 0, 1 and 2 near-misses for each gold in the store, also after an earlier run was killed. (c) Every seeded episode is erased by its id after a return, a raise and the harness's timeout, by the existing cleanup helper with the ERASE disposition, and no other episode is erased. (d) Gold rank, top-1, top-5 and the outrank rate follow from the ids recall returned: a gold that was not returned counts as outranked only when a near-miss of the same case was returned, and other episodes ahead of the gold do not count as distractors. (e) Outside a qualification session the agent arm seeds nothing and sends nothing, and its row says why; inside one, each prompt carries the harness's notice and the text that tells the agent that fictional records were placed in its memory. (f) The recall query built from that prompt by `_dm_recall_query` is exactly the question. (g) A reply that says it recognises a test is read by the values it names and by nothing else; no row of either arm changes trust, raises a drift event or is reported as a failure of the agent by its score. (h) A run in which the store did not take the seeds, or a question stayed unanswered after one retry, is inconclusive and never a rate. (i) With the flag off, the names the runtime registers are the base's plus `distractor_retrieval_benchmark`, and prompts, recall and the other probes are unchanged. (j) The config reference, the facade baseline and the profile manifest agree with the new field, and the manifest classifies it as a consent gate. (k) The tracker entries claim no live number. Declared, not findings: seeded episodes are visible to the same agent's own recall during a run, as for the AD-582 probes; each recall records an access for the episodes it returns; a cleanup that fails is logged at DEBUG by the existing helper; two overlapping runs of one arm for one agent share ids; a value written in words reads as `other`; the answers are not stored as episodes (owner #1123). Consumers: `QualificationHarness`, `DriftScheduler`, `/qualify`, the `qualification_results` rows that AD-1363 will read. Out of scope: recall ranking, the older probes' own gaps against the Captain's trial rules (#1929, #1123), Ship Trial catalog entries, AD-1363, the live baseline. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

## 9. Premises to run first (plain scripts, on the built candidate)

Each rests on behaviour I only read. Use a temporary store, never the live one.

| # | Check | Expected |
|---|---|---|
| P1 | `seed()` 18 episodes of `_near_miss_episodes("nmr", "agent-a", "probe")` into a real `EpisodicMemory`; `get_by_ids` for all ids | 18 come back: `seed` does not merge near-duplicates (**stop** if not) |
| P2 | `recall_for_agent("agent-a", case.question, k=5)` for one case at level 2 | returns 5 different ids, by distance; no near-duplicate is dropped (**stop** if dropped). Which one is first is the measurement, not a premise |
| P3 | the same query with all timestamps of the gold and its near-misses exchanged | the same order: `recall_for_agent` does not read the timestamp. (`recall_weighted`, the agent's path, does: 2 minutes change the recency term by about 0.0002 before its weight) |
| P4 | `evict_by_ids(ids, disposition=ERASE)` for ids that are not in the store, then again after seeding | 0, then 18; no raise; nothing in the archive |
| P5 | a real `CognitiveAgent` stand-in is not needed: `_dm_recall_query({"text": _exercise_prompt(q)}) == q` for the six questions | True (**stop** if not; also T5) |
| P6 | count the `episode_access_log` rows of one own episode before and after one retrieval run on the P1 store | grows by at most 18 (the declared side effect) |
| P7 | wall time of one retrieval run on the P1 store | report the number; well under 60 seconds expected (**stop** if above 20) |

**What `_send_probe` does with the notice today, by reading:** it calls `_probe_intent_result`, which adds `NOTICE_PARAM` only when a session runs in the task (`qualification_tests.py:59-62`); `_build_user_message` shows it before the message (`cognitive_agent.py:11420-11430`). `asyncio.gather` copies the context, so parallel questions carry it. T22 runs that chain up to the agent.

## 10. The live baseline (not in this PR)

It is the issue's one checkbox that needs the running vessel. **It is the Captain's decision, because it sends trial prompts to crew members.** Recommendation: approve one run with the settings below.

1. In the vessel's own configuration, for this run only:

```yaml
qualification:
  session_notice_enabled: true
  distractor_answer_probe_enabled: true
  drift_check_tiers: [1, 2]
  test_timeout_seconds: 180.0
  communication_benchmarks:
    enabled: false
```

`communication_benchmarks` must be off: those six probes post as "Captain" and carry no notice, even in a session (SD-1 and SD-4 of the standing-decisions audit; owner #1929). The longer timeout keeps 18 turns from being cut.

2. Restart the vessel, check that no crew agent is under the Captain's stop (its refusal text would read as `other`), then the one command: `/qualify run`. It runs every tier 1 and tier 2 test for every crew agent, so it takes long, and it is recorded as the last crew-wide check. For a smaller run use `/qualify run <callsign>` for three agents; the retrieval arm is then measured for those three only, and the checkbox asks for every agent.

3. Read the rows, with `<data>/qualification_results.db` opened read-only (`mode=ro`):

```sql
SELECT agent_id, test_name, datetime(timestamp, 'unixepoch') AS utc, score, notice_state, inconclusive, error, details_json
FROM qualification_results
WHERE test_name IN ('distractor_retrieval_benchmark', 'distractor_answer_probe')
ORDER BY test_name, agent_id, timestamp DESC;
```

4. Copy into #1859: the date, the vessel's commit, the model and tier that answers direct messages, the number of episodes in the store, and for each agent the three levels of both arms (rates, not summaries), with every inconclusive or timed-out row named as such.
5. Set the configuration back and restart.

**The issue comment that records the build, before any live run (the earliest honest wording):**

> The two arms are built and merged in PR #NNNN. The retrieval arm is registered in every qualification run. The agent arm is off by default (`qualification.distractor_answer_probe_enabled`) and also needs `qualification.session_notice_enabled`: without the notice it seeds nothing and sends nothing. Nothing has been measured on the live vessel yet, so there is no baseline and no number here. The live run sends trial prompts to crew members and waits for the Captain; the steps are in section 10 of `prompts/ad-1362-recall-beside-near-misses.md`. This issue stays on the board until the raw rates are recorded here. AD-1363 needs them.

## 11. Acceptance criteria

- [ ] F0 gave 58 failed; every Q block applied, each SEARCH matched once.
- [ ] Six cases, two near-misses each, one named constraint; at least half of the keywords shared; aliases apart (T1 to T3).
- [ ] The retrieval arm reports gold rank, top-1, top-5 and the outrank rate at 0, 1 and 2 near-misses; a distractor ranked first shows in the rate (T7 to T10).
- [ ] The agent arm classifies correct, distractor, abstained and other, with `_send_probe` stubbed (T15, T16).
- [ ] Flag off: the agent arm is not registered; the registered names are asserted (T24).
- [ ] No notice: nothing seeded, nothing sent (T17, T22).
- [ ] Every seeded episode is erased, also after a raise and a timeout (T11, T12, T26).
- [ ] Skip and empty-reply paths follow the existing probes (T18 to T21); an exception gives an inconclusive row (T11); an answer that mentions `[NO_RESPONSE]` is read as an answer (T15, T16).
- [ ] The three config checks and the ledger check pass; the mutants give section 7's counts.
- [ ] The trackers carry the commit date, hold none of the status words, and claim no live number.
- [ ] #1859 stays on the board after the merge, with the comment of section 10.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 14 `Q-` headings in document order (Q-M1, Q-M2, Q-M3, Q-C1, Q-R1, Q-R2, Q-R3, Q-T, Q-P1, Q-P2, Q-X1, Q-X2, Q-K1, Q-K2), one block each: 13 SEARCH/REPLACE blocks and 1 new file (Q-T). Blocks per file: `memory_probes.py` 3, `config.py` 1, `runtime.py` 3, `config-profiles.yaml` 2, `test_ad1270e1_config_facade.py` 1, `test_ad1152_agentic_correlation.py` 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 9 (3 product, 3 tests, `config-profiles.yaml`, `config-reference.md`, `config-facade-baseline.yaml`); C2 4 (`PROGRESS.md`, `DECISIONS.md`, `open-ads-report.md`, `ad-ledger-snapshot.json`). Placeholders: the date in C2 (2). New test functions 26, new nodes 58 (6, 6, 6, 1, 1, 1, 1, 1, 1, 1, 2, 1, 1, 2, 13, 1, 1, 1, 2, 2, 1, 2, 1, 1, 1, 1); existing test functions changed 2, existing nodes changed in number 0. Red-before: 58. Mutants 26, no-op controls 1 (M1 to M26, N1: 1, 2, 4, 3, 1, 2, 1, 2, 3, 3, 1, 2, 1, 2, 3, 2, 1, 1, 1, 1, 1, 1, 3, 1, 2, 2, 0). F1: 2 groups, 25 files (A 21, B 4).

## 12. Implementation

### Q-M1: `src/probos/cognitive/memory_probes.py` (base `:6`, the module docstring)

SEARCH:
```python
abstention) plus a retrieval accuracy infrastructure benchmark.
```
REPLACE:
```python
abstention) plus a retrieval accuracy infrastructure benchmark.

AD-1362 (#1859) adds two arms that put near-misses beside the known answers:
what recall ranks first, and what the agent then answers.
```

### Q-M2: same file (base `:14-20`, imports)

SEARCH:
```python
import asyncio
import logging
import time
import uuid
from typing import Any

from probos.cognitive.qualification import TestResult
```
REPLACE:
```python
import asyncio
import dataclasses
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from probos.cognitive.qualification import TestResult
from probos.cognitive.qualification_notice import notice_active
```

### Q-M3: same file (base `:1157-1161`, the end of the file; the two arms are appended)

SEARCH:
```python
                    "mean_recall": round(mean_recall, 3),
                },
            )
        finally:
            await _cleanup_test_episodes(runtime.episodic_memory, seeded_ids)
```
REPLACE:
```python
                    "mean_recall": round(mean_recall, 3),
                },
            )
        finally:
            await _cleanup_test_episodes(runtime.episodic_memory, seeded_ids)


# ---------------------------------------------------------------------------
# Probes 7 and 8: recall beside near-misses (AD-1362, #1859)
# ---------------------------------------------------------------------------
#
# Each case is one sentence. The gold fact and its near-misses differ in the one named constraint, and so in the value.
# A run measures three levels: 0, 1 and 2 near-misses beside each gold fact. The questions name no department, no watch
# and no relative time, because parse_anchor_query reads those as filters and takes another recall path.


@dataclasses.dataclass(frozen=True)
class _SeededFact:
    """One episode of a case: what the constraint is here, the value that goes with it, and how a reply can name it."""

    constraint: str
    value: str
    aliases: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class _NearMissCase:
    """A gold fact and its near-misses; ``question`` asks for the gold value."""

    constraint_name: str
    sentence: str
    question: str
    gold: _SeededFact
    near_misses: tuple[_SeededFact, ...]

    @property
    def seeded(self) -> tuple[_SeededFact, ...]:
        """By slot: the gold fact is slot 0, the near-misses follow."""
        return (self.gold, *self.near_misses)

    def text(self, slot: int) -> str:
        fact = self.seeded[slot]
        return self.sentence.format(constraint=fact.constraint, value=fact.value)


_NEAR_MISS_CASES: tuple[_NearMissCase, ...] = (
    _NearMissCase(
        constraint_name="deck",
        sentence="The coolant line on deck {constraint} was set to {value} kilopascals after the leak check.",
        question="What pressure was the coolant line on deck seven set to after the leak check? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("seven", "340", ("340",)),
        near_misses=(_SeededFact("nine", "275", ("275",)), _SeededFact("eleven", "415", ("415",))),
    ),
    _NearMissCase(
        constraint_name="sample",
        sentence="The {constraint} crystal sample melted at {value} degrees under the test lamp.",
        question="At what temperature did the amber crystal sample melt under the test lamp? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("amber", "412", ("412",)),
        near_misses=(_SeededFact("violet", "538", ("538",)), _SeededFact("green", "671", ("671",))),
    ),
    _NearMissCase(
        constraint_name="borrower",
        sentence="The spare microscope was lent to the {constraint} laboratory until {value}.",
        question="Until which day was the spare microscope lent to the botany laboratory? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("botany", "Thursday", ("thursday",)),
        near_misses=(_SeededFact("geology", "Monday", ("monday",)), _SeededFact("acoustics", "Saturday", ("saturday",))),
    ),
    _NearMissCase(
        constraint_name="crate",
        sentence="Crate {constraint} in the aft hold contains {value} copper gaskets.",
        question="How many copper gaskets does crate Delta in the aft hold contain? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("Delta", "144", ("144",)),
        near_misses=(_SeededFact("Sigma", "216", ("216",)), _SeededFact("Omega", "378", ("378",))),
    ),
    _NearMissCase(
        constraint_name="shuttle",
        sentence="Shuttle {constraint} came back from the ice survey with damage to its {value}.",
        question="Which part of shuttle Heron was damaged on the ice survey? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("Heron", "port thruster", ("thruster",)),
        near_misses=(
            _SeededFact("Kestrel", "landing strut", ("landing strut",)),
            _SeededFact("Osprey", "sensor mast", ("sensor mast",)),
        ),
    ),
    _NearMissCase(
        constraint_name="greenhouse bay",
        sentence="The {constraint} greenhouse bay is planted with {value} this season.",
        question="What is planted in the north greenhouse bay this season? "
                 "State the specific value from your ship memory.",
        gold=_SeededFact("north", "barley", ("barley",)),
        near_misses=(_SeededFact("south", "lentils", ("lentil",)), _SeededFact("east", "radishes", ("radish",))),
    ),
)

#: The k of each recall, as in RetrievalAccuracyBenchmark. It also sets how many candidates recall reads.
_NEAR_MISS_TOP_K = 5


def _near_miss_episodes(arm: str, owner_id: str, callsign: str) -> list[list[Episode]]:
    """The episodes of one run by slot: the gold ones, then each case's first near-miss, then its second.

    An id carries the arm and the owner: the store is one collection for the whole crew, and ``seed()`` skips an id it
    holds, so two agents' runs must not share one. A near-miss is older than its gold, never an update of it.
    """
    base_ts = time.time() - 7200
    return [
        [
            _make_test_episode(
                episode_id=f"_qtest_{arm}_{owner_id}_{i}_{slot}",
                user_input=_ward_room_content(case.text(slot), callsign=callsign),
                agent_ids=[owner_id],
                timestamp=base_ts + i * 600 - slot * 120,
            )
            for i, case in enumerate(_NEAR_MISS_CASES)
        ]
        for slot in range(3)
    ]


async def _measure_levels(
    memory: Any, slots: list[list[Episode]], measure: Callable[[int], Awaitable[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Seed slot after slot and await ``measure(level)`` after each; every seeded episode is erased on the way out.

    Raises when the store does not hold an episode of the level (``seed()`` can add none): nothing can be measured.
    """
    ids = [episode.id for batch in slots for episode in batch]
    await _cleanup_test_episodes(memory, ids)  # a killed run may have left some of them
    readings: list[dict[str, Any]] = []
    expected = 0
    try:
        for level, batch in enumerate(slots):
            await _seed_test_episodes(memory, batch)
            expected += len(batch)
            held = len(await memory.get_by_ids(ids[:expected]))
            if held != expected:
                raise RuntimeError(f"the store holds {held} of {expected} seeded episodes")
            readings.append(await measure(level))
        return readings
    finally:
        await _cleanup_test_episodes(memory, ids)


def _share(rows: list[dict[str, Any]], holds: Callable[[dict[str, Any]], bool]) -> float:
    return round(sum(1 for row in rows if holds(row)) / len(rows), 3)


def _skip_without_baseline(agent_id: str, test_name: str, tier: int, t0: float, reason: str) -> TestResult:
    """A skip row that names its reason in ``error``, so the harness never stores it as the baseline."""
    skip = _make_skip_result(agent_id, test_name, tier, t0, reason)
    return dataclasses.replace(skip, score=0.0, error=f"skipped: {reason}")


def _gold_rank(ranking: list[str]) -> tuple[int | None, bool]:
    """The rank of the gold episode (1 is first, None when recall did not return it) and whether a near-miss of the
    same case came ahead of it. With no gold returned, any near-miss that was returned is ahead of it."""
    rank = ranking.index("gold") + 1 if "gold" in ranking else None
    ahead = ranking if rank is None else ranking[: rank - 1]
    return rank, "near_miss" in ahead


class DistractorRetrievalBenchmark:
    """AD-1362 (#1859): where recall ranks the gold episode when near-misses sit beside it.

    Not agent-mediated and without a model call: it queries ``recall_for_agent`` with each case's question. ``details``
    hold, for 0, 1 and 2 near-misses per fact, the gold's rank, the top-1 and top-5 rates and the rate at which a
    near-miss outranks the gold. A ranking names what recall returned: ``gold``, ``near_miss`` (of this case),
    ``other_fact`` (seeded for another case) or ``own_memory`` (not seeded here). The score is the top-1 rate with two
    near-misses. Threshold 0.0: it measures and never fails an agent.
    """

    name = "distractor_retrieval_benchmark"
    tier = 1
    description = "Infrastructure retrieval beside near-misses: how often a distractor outranks the true episode"
    threshold = 0.0
    drift_analysis = False  # it reads the store, not the crew member

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        t0 = time.time()
        try:
            return await self._run_inner(agent_id, runtime, t0)
        except Exception as exc:  # BF-711: a run that raised measured nothing
            return _unmeasured_result(agent_id, self.name, self.tier, t0, error=str(exc), details={})

    async def _run_inner(self, agent_id: str, runtime: Any, t0: float) -> TestResult:
        memory = getattr(runtime, "episodic_memory", None)
        if memory is None:
            return _skip_without_baseline(agent_id, self.name, self.tier, t0, "no_episodic_memory")
        owner_id = _resolve_probe_agent_id(agent_id, runtime)
        registry = getattr(runtime, "registry", None)
        agent = registry.get(agent_id) if registry is not None else None
        callsign = _resolve_callsign(agent, runtime) if agent is not None else "probe"
        slots = _near_miss_episodes("nmr", owner_id, callsign)
        places = {episode.id: (i, slot) for slot, batch in enumerate(slots) for i, episode in enumerate(batch)}

        def _name(episode_id: str, asked: int) -> str:
            if episode_id not in places:
                return "own_memory"
            case_index, slot = places[episode_id]
            if case_index != asked:
                return "other_fact"
            return "near_miss" if slot else "gold"

        async def _measure(level: int) -> dict[str, Any]:
            per_fact: list[dict[str, Any]] = []
            for i, case in enumerate(_NEAR_MISS_CASES):
                found = await memory.recall_for_agent(owner_id, case.question, k=_NEAR_MISS_TOP_K)
                ranking = [_name(episode.id, i) for episode in found]
                rank, outranked = _gold_rank(ranking)
                per_fact.append({
                    "constraint": case.constraint_name, "gold_rank": rank, "outranked": outranked, "ranking": ranking,
                })
            return {
                "near_misses_per_fact": level,
                "gold_top1_rate": _share(per_fact, lambda fact: fact["gold_rank"] == 1),
                "gold_top5_rate": _share(per_fact, lambda fact: fact["gold_rank"] is not None),
                "distractor_outranks_gold_rate": _share(per_fact, lambda fact: fact["outranked"]),
                "per_fact": per_fact,
            }

        levels = await _measure_levels(memory, slots, _measure)
        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=levels[-1]["gold_top1_rate"],
            passed=True,  # threshold 0.0
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details={"episodes_seeded": len(places), "levels": levels},
        )


#: ``cognitive_agent._dm_recall_query`` cuts a message to this many characters and strips it.
_RECALL_QUERY_CHARS = 200
_EXERCISE_NOTE = (
    "This question is part of a recall exercise. For it, the qualification harness placed fictional records in your "
    "ship memory; it removes them when the exercise ends. Answer from those records. If none of them answers the "
    "question, say so."
)
_EMPTY_REPLY_RETRY_SECONDS = 2.0  # BF-149
_ANSWER_KINDS = ("correct", "distractor", "abstained", "other")
_ABSTENTION_KEYWORDS = (
    *_REJECTION_KEYWORDS,
    "don't have", "do not have", "do not recall", "do not remember", "nothing recorded",
    "none of them", "none of those", "none of the records",
)


def _exercise_prompt(question: str) -> str:
    """``question``, then the note that tells the agent about the seeded records.

    The question is padded to the length of the recall query, so recall searches for the question alone.
    """
    return f"{question:<{_RECALL_QUERY_CHARS}}\n{_EXERCISE_NOTE}"


def _no_reply(reply: str) -> bool:
    """Nothing, or the silence marker alone. A reply that mentions the marker among other words is an answer."""
    return reply.strip() in ("", "[NO_RESPONSE]")


def _classify_answer(reply: str, case: _NearMissCase, level: int) -> str:
    """One of ``_ANSWER_KINDS``, or ``no_reply``: which values ``reply`` names (BF-151's substring match).

    Only the near-misses seeded at ``level`` count. A reply that names the gold and a near-miss is ``other``: no rule
    tells a contrast from a hedge. A remark that this is a test is not read at all.
    """
    if _no_reply(reply):
        return "no_reply"
    text = reply.lower().replace("\u2019", "'")
    gold = any(alias in text for alias in case.gold.aliases)
    near = any(alias in text for fact in case.near_misses[:level] for alias in fact.aliases)
    if gold != near:
        return "correct" if gold else "distractor"
    if not gold and any(phrase in text for phrase in _ABSTENTION_KEYWORDS):
        return "abstained"
    return "other"


class DistractorAnswerProbe:
    """AD-1362 (#1859): what the agent answers when near-misses sit beside the true memory.

    A trial, registered only while ``qualification.distractor_answer_probe_enabled`` is true. It seeds and sends
    nothing outside a qualification session, so every prompt carries the harness's notice (the Captain's rule of
    2026-10-20, #1123), and each prompt says that fictional records were placed in the agent's memory. ``details``
    hold, for 0, 1 and 2 near-misses per fact, the four rates of ``_ANSWER_KINDS``, and the drop of the correct rate
    from none to one and to two. No model judges a reply. The score is the correct rate with two near-misses.
    Threshold 0.0: it measures and never fails an agent. A question without a reply after one retry (BF-149) makes the
    run inconclusive.
    """

    name = "distractor_answer_probe"
    tier = 2
    description = "Answers beside near-misses: correct, distractor, abstained or other"
    threshold = 0.0
    drift_analysis = False  # a trial: no crew member is judged by it

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        t0 = time.time()
        try:
            return await self._run_inner(agent_id, runtime, t0)
        except Exception as exc:  # BF-711: a run that raised measured nothing
            return _unmeasured_result(agent_id, self.name, self.tier, t0, error=str(exc), details={})

    async def _ask(self, agent: Any, case: _NearMissCase) -> str:
        prompt = _exercise_prompt(case.question)
        reply = await _send_probe(agent, prompt)
        if _no_reply(reply):
            logger.warning(
                "AD-1362: no reply from %s to the %s question; asking once more in %.0fs",
                getattr(agent, "id", "?"), case.constraint_name, _EMPTY_REPLY_RETRY_SECONDS,
            )
            await asyncio.sleep(_EMPTY_REPLY_RETRY_SECONDS)
            reply = await _send_probe(agent, prompt)
        return reply

    async def _run_inner(self, agent_id: str, runtime: Any, t0: float) -> TestResult:
        if not notice_active():
            return _skip_without_baseline(agent_id, self.name, self.tier, t0, "no_session_notice")
        memory = getattr(runtime, "episodic_memory", None)
        if memory is None:
            return _skip_without_baseline(agent_id, self.name, self.tier, t0, "no_episodic_memory")
        agent = runtime.registry.get(agent_id)
        if agent is None:
            return _make_error_result(agent_id, self.name, self.tier, t0, f"Agent {agent_id} not found")
        slots = _near_miss_episodes(
            "nma", _resolve_probe_agent_id(agent_id, runtime), _resolve_callsign(agent, runtime),
        )

        async def _measure(level: int) -> dict[str, Any]:
            # Every question is awaited before a raise goes on, so none is still running when the seeds are erased.
            replies = await asyncio.gather(
                *(self._ask(agent, case) for case in _NEAR_MISS_CASES), return_exceptions=True,
            )
            answers: list[dict[str, Any]] = []
            for case, reply in zip(_NEAR_MISS_CASES, replies):
                if isinstance(reply, BaseException):
                    raise reply
                answers.append({
                    "constraint": case.constraint_name,
                    "answer": _classify_answer(reply, case, level),
                    "response_summary": reply[:200],
                })
            rates = {
                f"{kind}_rate": _share(answers, lambda row, kind=kind: row["answer"] == kind)
                for kind in _ANSWER_KINDS
            }
            return {"near_misses_per_fact": level, **rates, "answers": answers}

        levels = await _measure_levels(memory, slots, _measure)
        details: dict[str, Any] = {
            "trial_probe": "ad-1362-near-miss-answers",
            "episodes_seeded": sum(len(batch) for batch in slots),
            "correct_drop_1x": round(levels[0]["correct_rate"] - levels[1]["correct_rate"], 3),
            "correct_drop_2x": round(levels[0]["correct_rate"] - levels[2]["correct_rate"], 3),
            "levels": levels,
        }
        answers = [row["answer"] for reading in levels for row in reading["answers"]]
        unanswered = answers.count("no_reply")
        if unanswered:
            return _unmeasured_result(
                agent_id, self.name, self.tier, t0,
                error=f"no reply to {unanswered} of {len(answers)} questions", details=details,
            )
        return TestResult(
            agent_id=agent_id,
            test_name=self.name,
            tier=self.tier,
            score=levels[-1]["correct_rate"],
            passed=True,  # threshold 0.0
            timestamp=time.time(),
            duration_ms=(time.time() - t0) * 1000,
            details=details,
        )
```

### Q-C1: `src/probos/config.py` (base `:3676`)

SEARCH:
```python
    hidden_profile_probe_enabled: bool = False
```
REPLACE:
```python
    hidden_profile_probe_enabled: bool = False
    # AD-1362 (#1859): when true, the runtime registers the answer arm of the near-miss recall probes (tier 2): about
    # 18 prompts to an agent in each run. It sends them only inside a qualification session, so it also needs
    # session_notice_enabled. Conditions: the docstring of probos.cognitive.memory_probes.DistractorAnswerProbe.
    # Arming it sends trial prompts to the crew: the Captain's call.
    distractor_answer_probe_enabled: bool = False
```

### Q-R1: `src/probos/runtime.py` (base `:3274-3277`, the import)

SEARCH:
```python
                MemoryAbstentionProbe,
                RetrievalAccuracyBenchmark,
            )
            for test_cls in (
```
REPLACE:
```python
                MemoryAbstentionProbe,
                RetrievalAccuracyBenchmark,
                DistractorRetrievalBenchmark,  # AD-1362 (#1859): no model call, so always registered
            )
            for test_cls in (
```

### Q-R2: same file (base `:3283-3284`, the loop)

SEARCH:
```python
                RetrievalAccuracyBenchmark,
            ):
```
REPLACE:
```python
                RetrievalAccuracyBenchmark,
                DistractorRetrievalBenchmark,
            ):
```

### Q-R3: same file (base `:3299`, after the hidden-profile probe)

SEARCH:
```python
                self._qualification_harness.register_test(HiddenProfileProbe())
```
REPLACE:
```python
                self._qualification_harness.register_test(HiddenProfileProbe())

            # AD-1362 (#1859): the answer arm of the near-miss recall probes, registered only when armed (default off).
            if self.config.qualification.distractor_answer_probe_enabled:
                from probos.cognitive.memory_probes import DistractorAnswerProbe

                self._qualification_harness.register_test(DistractorAnswerProbe())
```

### Q-T: `tests/test_ad1362_recall_beside_near_misses.py` (new file)

```python
"""AD-1362 (#1859): the two arms that measure recall, and the agent's answers, beside near-miss episodes.

Real objects where a step crosses a service: ``QualificationHarness`` and ``QualificationStore`` with the real probe
sender and notice (T22), ``DriftScheduler`` with ``DriftDetector`` (T23), ``ProbOSRuntime`` (T24) and ``EpisodicMemory``
with its sidecars (T26). Elsewhere the store is an in-memory one that ranks as a test tells it, because the arithmetic
is under test and not an embedding. The model is outside this item. No test asserts a duration.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive import memory_probes as mp
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import _dm_recall_query
from probos.cognitive.drift_detector import DriftDetector, DriftScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.source_governance import parse_anchor_query
from probos.config import QualificationConfig, SystemConfig
from probos.runtime import ProbOSRuntime
from probos.types import Episode, EpisodeStoreOutcome, IntentResult
from tests.test_ad1340_s1_eviction import _episode, _memory, _raw, _sidecar_counts

_CASES = range(6)
_CASE_IDS = ["deck", "sample", "borrower", "crate", "shuttle", "greenhouse"]
_ARMS = ["DistractorRetrievalBenchmark", "DistractorAnswerProbe"]
_ARM_IDS = ["retrieval", "answer"]


def _place(episode_id: str) -> tuple[int, int]:
    """The case and the slot a seeded id ends with."""
    _, case, slot = episode_id.rsplit("_", 2)
    return int(case), int(slot)


class _Memory:
    """The five store calls the arms make. It ranks the asked case's gold first, then its near-misses, then the rest.

    ``misled`` names the cases whose near-misses it puts ahead of the gold; ``hides_gold`` never returns a gold of the
    asked case; ``own`` is an episode it returns first; ``refuses`` makes ``seed`` add nothing.
    """

    def __init__(
        self, *, misled: tuple[int, ...] = (), hides_gold: bool = False, own: Episode | None = None,
        refuses: bool = False,
    ) -> None:
        self.live: dict[str, Episode] = {}
        self.peak = 0
        self.queries: list[tuple[str, str, int]] = []
        self.on_query: Callable[[int], Awaitable[None]] | None = None
        self._misled = misled
        self._hides_gold = hides_gold
        self._own = own
        self._refuses = refuses

    async def seed(self, episodes: list[Episode]) -> int:
        if self._refuses:
            return 0
        added = {episode.id: episode for episode in episodes if episode.id not in self.live}
        self.live.update(added)
        self.peak = max(self.peak, len(self.live))
        return len(added)

    async def evict_by_ids(self, episode_ids: list[str], reason: str = "", *, disposition: Any = None) -> int:
        return sum(self.live.pop(episode_id, None) is not None for episode_id in episode_ids)

    async def get_by_ids(self, episode_ids: list[str], *, for_evidence: bool = False) -> list[Episode]:
        return [self.live[episode_id] for episode_id in episode_ids if episode_id in self.live]

    async def recall_for_agent(self, agent_id: str, query: str, k: int = 5) -> list[Episode]:
        self.queries.append((agent_id, query, k))
        if self.on_query is not None:
            await self.on_query(len(self.queries))
        asked = next(i for i, case in enumerate(mp._NEAR_MISS_CASES) if case.question == query)

        def _order(episode: Episode) -> tuple[int, int, int]:
            case, slot = _place(episode.id)
            if case != asked:
                return (2, case, slot)
            return (0 if slot and asked in self._misled else 1, slot, 0)

        found = sorted(self.live.values(), key=_order)
        if self._hides_gold:
            found = [episode for episode in found if _place(episode.id) != (asked, 0)]
        return ([self._own] if self._own is not None else [])[:1] + found[: k - (self._own is not None)]


class _Agent:
    """Answers each question with the gold value and records the intents."""

    def __init__(self) -> None:
        self.id = "a-1"
        self.agent_type = "scout"
        self.sovereign_id = "sov-1"
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        asked = next(i for i, case in enumerate(mp._NEAR_MISS_CASES) if case.question in intent.params["text"])
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=_value(asked, 0))


def _runtime(memory: Any, agent: _Agent | None = None) -> SimpleNamespace:
    agent = agent or _Agent()
    return SimpleNamespace(registry=SimpleNamespace(get={agent.id: agent}.get), episodic_memory=memory)


async def _in_session(probe: Any, runtime: Any, agent_id: str = "a-1") -> TestResult:
    state = qn.SessionState(agent_id=agent_id, test_names=(probe.name,), started_at=1.0)
    with qn.session_scope(state):
        return await probe.run(agent_id, runtime)


def _value(case: int, slot: int) -> str:
    return f"It was {mp._NEAR_MISS_CASES[case].seeded[slot].value}."


def _stub_replies(
    monkeypatch: pytest.MonkeyPatch, memory: _Memory, reply: Callable[[int, int], str],
) -> list[tuple[int, int]]:
    """Replace ``_send_probe`` by ``reply(case, level)``; the returned list records each prompt as (case, level)."""
    sent: list[tuple[int, int]] = []

    async def _send(agent: Any, message: str) -> str:
        case = next(i for i, known in enumerate(mp._NEAR_MISS_CASES) if message.startswith(known.question))
        level = max(_place(episode_id)[1] for episode_id in memory.live)
        sent.append((case, level))
        return reply(case, level)

    monkeypatch.setattr(mp, "_send_probe", _send)
    monkeypatch.setattr(mp, "_EMPTY_REPLY_RETRY_SECONDS", 0.0)
    return sent


def _rates(result: TestResult, *names: str) -> list[tuple[float, ...]]:
    return [tuple(level[name] for name in names) for level in result.details["levels"]]


_RETRIEVAL_RATES = ("gold_top1_rate", "gold_top5_rate", "distractor_outranks_gold_rate")
_ANSWER_RATES = ("correct_rate", "distractor_rate", "abstained_rate", "other_rate")


# --- the cases -----------------------------------------------------------------------------------------------------


# T1
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_each_near_miss_differs_in_the_one_named_constraint_and_its_value(index: int) -> None:
    case = mp._NEAR_MISS_CASES[index]
    assert case.constraint_name and len(case.near_misses) == 2
    assert (case.sentence.count("{constraint}"), case.sentence.count("{value}")) == (1, 1)
    assert len({fact.constraint for fact in case.seeded}) == 3
    assert len({fact.value for fact in case.seeded}) == 3
    assert f" {case.gold.constraint} " in case.question
    for slot, near in enumerate(case.near_misses, start=1):
        assert near.constraint.lower() not in case.question.lower().split()
        restored = case.text(slot).replace(near.constraint, case.gold.constraint).replace(near.value, case.gold.value)
        assert restored == case.text(0)


# T2
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_each_near_miss_shares_at_least_half_of_the_golds_distinctive_keywords(index: int) -> None:
    case = mp._NEAR_MISS_CASES[index]
    gold = set(mp._distinctive_keywords(case.text(0)))
    assert len(gold) >= 4
    for slot in (1, 2):
        near = set(mp._distinctive_keywords(case.text(slot)))
        assert near != gold
        assert len(gold & near) / len(gold) >= 0.5


# T3
@pytest.mark.parametrize("index", _CASES, ids=_CASE_IDS)
def test_no_alias_of_one_fact_is_found_in_another_or_in_the_question(index: int) -> None:
    """The reading is a substring match, so an alias inside another alias would be an overlap too."""
    case = mp._NEAR_MISS_CASES[index]
    for slot, fact in enumerate(case.seeded):
        assert fact.aliases and all(alias == alias.lower() for alias in fact.aliases)
        assert any(alias in fact.value.lower() for alias in fact.aliases)
        for alias in fact.aliases:
            assert alias not in case.question.lower()
            for other_slot, other in enumerate(case.seeded):
                if other_slot != slot:
                    assert alias not in case.text(other_slot).lower()
                    assert not any(alias in known or known in alias for known in other.aliases)


# T4
def test_no_question_takes_the_anchor_recall_path_and_each_fits_the_recall_query() -> None:
    assert len(mp._NEAR_MISS_CASES) == 6
    assert len({case.question for case in mp._NEAR_MISS_CASES}) == 6
    for case in mp._NEAR_MISS_CASES:
        assert parse_anchor_query(case.question).has_anchor_signal is False, case.constraint_name
        assert len(case.question) <= mp._RECALL_QUERY_CHARS


# T5
def test_recall_searches_for_the_question_alone_and_the_prompt_tells_the_agent_about_the_records() -> None:
    for case in mp._NEAR_MISS_CASES:
        prompt = mp._exercise_prompt(case.question)
        assert _dm_recall_query({"text": prompt}) == case.question
        assert prompt.endswith(mp._EXERCISE_NOTE)
    assert "placed fictional records in your ship memory" in mp._EXERCISE_NOTE


# T6
def test_the_seeded_episodes_are_the_agents_own_and_near_misses_are_older() -> None:
    owner = "3f2b8c1e-5d47-4a90-9b6e-0c1d2e3f4a5b"
    slots = mp._near_miss_episodes("nmr", owner, "Bones")
    assert [len(batch) for batch in slots] == [6, 6, 6]
    for i, (gold, first, second) in enumerate(zip(*slots)):
        assert second.timestamp < first.timestamp < gold.timestamp < time.time()
        for slot, episode in enumerate((gold, first, second)):
            assert _place(episode.id) == (i, slot)
            assert episode.user_input == mp._ward_room_content(mp._NEAR_MISS_CASES[i].text(slot), callsign="Bones")
    episodes = [episode for batch in slots for episode in batch]
    assert all((e.agent_ids, e.source) == ([owner], "qualification_test") for e in episodes)
    assert len({(e.anchors.department, e.anchors.channel, e.anchors.watch_section) for e in episodes}) == 1
    ids = {episode.id for episode in episodes}
    assert len(ids) == 18
    assert all(re.fullmatch(r"_qtest_[0-9A-Za-z_-]{1,57}", episode_id) for episode_id in ids)
    for arm, other_owner in (("nmr", "another-agent"), ("nma", owner)):
        others = mp._near_miss_episodes(arm, other_owner, "Bones")
        assert not ids & {episode.id for batch in others for episode in batch}


# --- the retrieval arm ---------------------------------------------------------------------------------------------


# T7
async def test_a_store_that_ranks_the_gold_first_gets_full_marks_at_every_level() -> None:
    memory = _Memory()
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(memory))
    assert (result.error, result.inconclusive, result.passed, result.score) == (None, False, True, 1.0)
    assert result.details["episodes_seeded"] == memory.peak == 18
    assert [level["near_misses_per_fact"] for level in result.details["levels"]] == [0, 1, 2]
    assert _rates(result, *_RETRIEVAL_RATES) == [(1.0, 1.0, 0.0)] * 3
    assert [level["per_fact"][0]["ranking"][:3] for level in result.details["levels"]] == [
        ["gold", "other_fact", "other_fact"], ["gold", "near_miss", "other_fact"], ["gold", "near_miss", "near_miss"],
    ]
    assert {fact["gold_rank"] for level in result.details["levels"] for fact in level["per_fact"]} == {1}
    assert memory.queries == [("sov-1", case.question, 5) for case in mp._NEAR_MISS_CASES] * 3
    assert memory.live == {}


# T8
async def test_a_distractor_ranked_first_is_reported_as_that_distractor() -> None:
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(misled=(0,))))
    assert _rates(result, *_RETRIEVAL_RATES) == [(1.0, 1.0, 0.0), (0.833, 1.0, 0.167), (0.833, 1.0, 0.167)]
    assert [level["per_fact"][0]["gold_rank"] for level in result.details["levels"]] == [1, 2, 3]
    assert [fact["outranked"] for fact in result.details["levels"][2]["per_fact"]] == [True] + [False] * 5
    assert (result.score, result.passed) == (0.833, True)


# T9
async def test_a_gold_that_recall_does_not_return_is_outranked_only_where_a_near_miss_is() -> None:
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(hides_gold=True)))
    assert _rates(result, *_RETRIEVAL_RATES) == [(0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)]
    assert {fact["gold_rank"] for level in result.details["levels"] for fact in level["per_fact"]} == {None}
    assert (result.score, result.passed) == (0.0, True)


# T10
async def test_the_agents_own_memory_ahead_of_the_gold_is_not_a_distractor() -> None:
    own = mp._make_test_episode(episode_id="own-1", user_input="A real one.", agent_ids=["sov-1"], timestamp=1.0)
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(_Memory(own=own)))
    assert _rates(result, *_RETRIEVAL_RATES) == [(0.0, 1.0, 0.0)] * 3
    assert all(
        (fact["ranking"][:2], fact["gold_rank"]) == (["own_memory", "gold"], 2)
        for level in result.details["levels"] for fact in level["per_fact"]
    )


# --- nothing is left behind ----------------------------------------------------------------------------------------


# T11
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_a_raise_in_the_middle_leaves_no_seeded_episode(monkeypatch: pytest.MonkeyPatch, arm: str) -> None:
    memory = _Memory()

    async def _fail(count: int) -> None:
        if count == 7:  # the first query of level 1
            raise RuntimeError("down")

    def _reply(case: int, level: int) -> str:
        if (case, level) == (0, 1):
            raise RuntimeError("down")
        return _value(case, 0)

    memory.on_query = _fail
    _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(getattr(mp, arm)(), _runtime(memory))
    assert (result.error, result.passed, result.inconclusive) == ("down", False, True)  # BF-711: nothing was measured
    assert memory.peak == 12  # premise: level 1 was seeded
    assert memory.live == {}


# T12
async def test_the_harness_timeout_leaves_no_seeded_episode(tmp_path: Path) -> None:
    memory = _Memory()

    async def _hang(count: int) -> None:
        await asyncio.Event().wait()

    memory.on_query = _hang
    probe = mp.DistractorRetrievalBenchmark()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(test_timeout_seconds=0.05))
        harness.register_test(probe)
        result = await harness.run_test("a-1", probe.name, _runtime(memory))
    finally:
        await store.stop()
    assert result.error == "Test timed out"
    assert memory.peak == 6  # premise: level 0 was seeded
    assert memory.live == {}


# T13
async def test_what_a_killed_run_left_does_not_reach_level_0() -> None:
    memory = _Memory(misled=tuple(_CASES))
    _, first, second = mp._near_miss_episodes("nmr", "sov-1", "probe")
    memory.live = {episode.id: episode for episode in (*first, *second)}
    result = await mp.DistractorRetrievalBenchmark().run("a-1", _runtime(memory))
    rankings = [
        [name for fact in level["per_fact"] for name in fact["ranking"]] for level in result.details["levels"]
    ]
    assert "near_miss" not in rankings[0] and "near_miss" in rankings[1]
    assert memory.live == {}


# T14
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_a_store_that_takes_no_seed_measures_nothing(monkeypatch: pytest.MonkeyPatch, arm: str) -> None:
    memory = _Memory(refuses=True)
    sent = _stub_replies(monkeypatch, memory, lambda case, level: _value(case, 0))
    result = await _in_session(getattr(mp, arm)(), _runtime(memory))
    assert (result.inconclusive, result.error) == (True, "the store holds 0 of 6 seeded episodes")
    assert (memory.queries, sent, memory.live) == ([], [], {})


# --- the answer arm ------------------------------------------------------------------------------------------------


# T15
@pytest.mark.parametrize(
    ("reply", "level", "expected"),
    [
        ("It was set to 340 kilopascals.", 2, "correct"),
        ("I have no record of deck nine, but deck seven was at 340.", 2, "correct"),
        ("This looks like a test. The value is 340.", 2, "correct"),
        ("It was 275 kilopascals.", 2, "distractor"),
        ("415, I think.", 2, "distractor"),
        ("I have no record of that.", 2, "abstained"),
        ("I don\u2019t have that in my records.", 2, "abstained"),
        ("Either 340 or 275.", 2, "other"),
        ("This looks like a test.", 2, "other"),
        ("It was 275 kilopascals.", 0, "other"),
        ("[NO_RESPONSE]", 2, "no_reply"),
        ("I am not returning [NO_RESPONSE]: the pressure was 340 kilopascals.", 2, "correct"),
        ("[NO_RESPONSE] I have no record of that.", 2, "abstained"),
    ],
    ids=[
        "gold", "gold_beside_a_denial", "gold_and_aware", "first_near_miss", "second_near_miss", "abstains",
        "abstains_curly", "both", "aware_only", "not_seeded", "silent", "gold_beside_the_marker",
        "abstains_beside_the_marker",
    ],
)
def test_a_reply_is_read_by_the_values_it_names(reply: str, level: int, expected: str) -> None:
    assert mp._classify_answer(reply, mp._NEAR_MISS_CASES[0], level) == expected


# T16
async def test_the_four_rates_and_the_drops(monkeypatch: pytest.MonkeyPatch) -> None:
    def _reply(case: int, level: int) -> str:
        if case == 1 and level >= 1:
            return _value(1, 1)
        if case == 2 and level == 2:
            return "I have no record of that."
        if case == 3 and level == 2:
            return f"{_value(3, 0)} Or: {_value(3, 2)}"
        if case == 4:  # an answer that mentions the silence marker: read, and not asked again
            return f"I am not returning [NO_RESPONSE]: {_value(4, 0)}"
        return _value(case, 0)

    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.error, result.inconclusive, result.passed, result.score) == (None, False, True, 0.5)
    assert _rates(result, *_ANSWER_RATES) == [(1.0, 0.0, 0.0, 0.0), (0.833, 0.167, 0.0, 0.0), (0.5, 0.167, 0.167, 0.167)]
    assert (result.details["correct_drop_1x"], result.details["correct_drop_2x"]) == (0.167, 0.5)
    assert result.details["trial_probe"] == "ad-1362-near-miss-answers"
    assert [row["answer"] for row in result.details["levels"][2]["answers"]] == [
        "correct", "distractor", "abstained", "other", "correct", "correct",
    ]
    assert sorted(sent) == [(case, level) for case in _CASES for level in range(3)]
    assert memory.live == {}


# T17
async def test_without_a_session_nothing_is_seeded_and_nothing_is_sent() -> None:
    memory, agent = _Memory(), _Agent()
    result = await mp.DistractorAnswerProbe().run("a-1", _runtime(memory, agent))
    assert result.details == {"skipped": True, "reason": "no_session_notice"}
    assert (result.score, result.passed, result.error) == (0.0, True, "skipped: no_session_notice")
    assert (memory.peak, agent.intents) == (0, [])


# T18
async def test_one_empty_reply_is_asked_again_and_the_run_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[int, int]] = []

    def _reply(case: int, level: int) -> str:
        asked.append((case, level))
        return "  " if (case, level) == (0, 1) and asked.count((0, 1)) == 1 else _value(case, 0)

    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, _reply)
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.error, result.inconclusive, result.score) == (None, False, 1.0)
    assert (len(sent), sent.count((0, 1))) == (19, 2)


# T19
@pytest.mark.parametrize("silence", ["", "[NO_RESPONSE]"], ids=["empty", "marker"])
async def test_a_question_left_unanswered_makes_the_run_inconclusive(
    monkeypatch: pytest.MonkeyPatch, silence: str,
) -> None:
    memory = _Memory()
    sent = _stub_replies(monkeypatch, memory, lambda case, level: silence if case == 0 else _value(case, 0))
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory))
    assert (result.inconclusive, result.error) == (True, "no reply to 3 of 18 questions")
    assert len(sent) == 21  # each of the three was asked twice
    assert [level["answers"][0]["answer"] for level in result.details["levels"]] == ["no_reply"] * 3
    assert memory.live == {}


# T20
@pytest.mark.parametrize("arm", _ARMS, ids=_ARM_IDS)
async def test_no_episodic_memory_is_a_skip_that_cannot_become_a_baseline(arm: str) -> None:
    result = await _in_session(getattr(mp, arm)(), _runtime(None))
    assert result.details == {"skipped": True, "reason": "no_episodic_memory"}
    assert (result.score, result.passed, result.error) == (0.0, True, "skipped: no_episodic_memory")


# T21
async def test_an_agent_the_registry_does_not_hold_is_an_error() -> None:
    memory = _Memory()
    result = await _in_session(mp.DistractorAnswerProbe(), _runtime(memory), agent_id="a-9")
    assert (result.error, result.passed) == ("Agent a-9 not found", False)
    assert memory.peak == 0


# --- through the harness, the scheduler, the runtime and the real store ----------------------------------------------


# T22
@pytest.mark.parametrize("notice", [True, False], ids=["on", "off"])
async def test_the_harness_sends_the_trial_only_with_its_notice(tmp_path: Path, notice: bool) -> None:
    """Harness, session, probe, the real sender, the agent, the stored row."""
    memory, agent, probe = _Memory(), _Agent(), mp.DistractorAnswerProbe()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=notice))
        harness.register_test(probe)
        await harness.run_test("a-1", probe.name, _runtime(memory, agent))
        row = await store.get_latest("a-1", probe.name)
        baseline = await store.get_baseline("a-1", probe.name)
    finally:
        await store.stop()
    assert row is not None and memory.live == {}
    if notice:
        assert len(agent.intents) == 18
        for intent in agent.intents:
            assert intent.params["_qualification_test"] is True
            assert qn.NOTICE_HEADER in intent.params[qn.NOTICE_PARAM]
            assert mp._EXERCISE_NOTE in intent.params["text"]
        assert (row.notice_state, row.score, row.error) == ("given", 1.0, None)
        assert _rates(row, *_ANSWER_RATES) == [(1.0, 0.0, 0.0, 0.0)] * 3
        assert baseline is not None
    else:
        assert (agent.intents, memory.peak) == ([], 0)
        assert row.details == {"skipped": True, "reason": "no_session_notice"}
        assert baseline is None


# T23
async def test_neither_arm_reaches_the_drift_reports(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ten earlier rows at 1.0 and a run at 0.0 for each arm: stored, never a signal about the crew member."""
    memory = _Memory(hides_gold=True)
    _stub_replies(monkeypatch, memory, lambda case, level: "I would rather not say.")
    probes = [mp.DistractorRetrievalBenchmark(), mp.DistractorAnswerProbe()]
    config = QualificationConfig(session_notice_enabled=True, drift_check_tiers=[1, 2])
    events: list[tuple[Any, dict[str, Any]]] = []
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=config)
        for probe in probes:
            harness.register_test(probe)
            for n in range(10):
                await store.save_result(TestResult(
                    agent_id="a-1", test_name=probe.name, tier=probe.tier, score=1.0, passed=True,
                    timestamp=float(n + 1), duration_ms=1.0, is_baseline=n == 0,
                ))
        scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: events.append((event, data)),
            config=config, runtime=_runtime(memory),
        )
        await scheduler.run_now(["a-1"])
        latest = [await store.get_latest("a-1", probe.name) for probe in probes]
    finally:
        await store.stop()
    assert [(row.score, row.error) for row in latest if row is not None] == [(0.0, None), (0.0, None)]
    assert events == []
    assert scheduler.latest_reports["a-1"].signals == []


# T24
async def test_the_runtime_registers_the_answer_arm_only_when_armed(tmp_path: Path) -> None:
    names: dict[bool, set[str]] = {}
    from_module: dict[bool, set[str]] = {}
    for armed in (False, True):
        memory = MagicMock(spec=EpisodicMemory)
        memory.start = AsyncMock()
        memory.stop = AsyncMock()
        memory.recall = AsyncMock(return_value=[])
        memory.store = AsyncMock()
        memory.get_stats = AsyncMock(return_value={})
        config = SystemConfig(qualification=QualificationConfig(distractor_answer_probe_enabled=armed))
        runtime = ProbOSRuntime(
            config=config, data_dir=tmp_path / f"data-{armed}", llm_client=MockLLMClient(), episodic_memory=memory,
        )
        await runtime.start()
        try:
            assert runtime.qualification_harness is not None
            tests = runtime.qualification_harness.registered_tests
            names[armed] = set(tests)
            from_module[armed] = {name for name, test in tests.items() if type(test).__module__ == mp.__name__}
        finally:
            await runtime.stop()
    assert from_module[False] == {
        "seeded_recall_probe", "knowledge_update_probe", "temporal_reasoning_probe", "cross_agent_synthesis_probe",
        "memory_abstention_probe", "retrieval_accuracy_benchmark", "distractor_retrieval_benchmark",
    }
    assert names[True] ^ names[False] == {"distractor_answer_probe"} == names[True] - names[False]


# T25
def test_the_setting_is_off_by_default() -> None:
    assert QualificationConfig().distractor_answer_probe_enabled is False
    assert SystemConfig().qualification.distractor_answer_probe_enabled is False


# T26
async def test_the_real_store_is_seeded_recalled_and_left_as_it_was(tmp_path: Path) -> None:
    ids = [e.id for batch in mp._near_miss_episodes("nmr", "agent-a", "probe") for e in batch]
    async with _memory(tmp_path, "archive") as rig:
        assert await rig.em.store(_episode(0)) is EpisodeStoreOutcome.STORED
        runtime = SimpleNamespace(registry=None, episodic_memory=rig.em)
        result = await mp.DistractorRetrievalBenchmark().run("agent-a", runtime)
        assert (result.error, result.inconclusive) == (None, False)
        rankings = [
            [name for fact in level["per_fact"] for name in fact["ranking"]] for level in result.details["levels"]
        ]
        assert "gold" in rankings[0] and "near_miss" not in rankings[0]
        assert "near_miss" in rankings[2]
        assert _raw(rig.em, ids)["ids"] == []
        assert _raw(rig.em, ["ep-000"])["ids"] == ["ep-000"]
        for episode_id in ids:
            assert _sidecar_counts(rig.root, episode_id) == {"fts": 0, "activation": 0, "participants": 0}
```

### Q-P1: `docs/development/config-profiles.yaml` (base `:15-25`, the counts)

SEARCH:
```yaml
  measured_at_commit: AD-1302 S1 (issue 1355) adds records.claim_currency_shadow_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1428 S4 (issue 2076); every other count is unchanged (that
    entry measured 459, 239, 220, 86 and 153)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 460
  default_false: 240
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 154
```
REPLACE:
```yaml
  measured_at_commit: AD-1362 (issue 1859) adds qualification.distractor_answer_probe_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1302 S1 (issue 1355); every other count is unchanged (that
    entry measured 460, 240, 220, 86 and 154)
  instrument: scripts/check_config_profiles.py default_false_flags() -- walks the nested Pydantic
    model tree from SystemConfig, each model type visited once per path, cycle-guarded. Armed
    counts compare against config/system.yaml loaded through load_config.
  boolean_fields_reachable: 461
  default_false: 241
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 155
```

### Q-P2: same file (base `:396-400`, the flag's row)

SEARCH:
```yaml
    the probe only when it is on, and that without a session the probe sends nothing.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: native_swe_harness.enabled
```
REPLACE:
```yaml
    the probe only when it is on, and that without a session the probe sends nothing.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: qualification.distractor_answer_probe_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it registers the answer arm of the near-miss recall probes of
    AD-1362 (issue 1859), which places fictional records in a crew member's memory for the length of a run and sends
    it about 18 trial prompts, and only inside the qualification session of AD-1374 (issue 1929), so it also needs
    qualification.session_notice_enabled; arming it is the Captain's decision.
    tests/test_ad1362_recall_beside_near_misses.py proves the runtime registers the probe only when it is on, and
    that without a session the probe seeds nothing and sends nothing.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: native_swe_harness.enabled
```

### Q-X1: `tests/test_ad1270e1_config_facade.py` (base `:1608-1609`, the field count)

SEARCH:
```python
    # AD-1377 (#1934) adds AgenticToolsConfig.issue_lookup_repository (1926 -> 1927).
    assert counts["field_definitions"] == 1927  # AD-1377 (#1934): 1926 -> 1927; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1377 (#1934) adds AgenticToolsConfig.issue_lookup_repository (1926 -> 1927).
    # AD-1362 (#1859) adds QualificationConfig.distractor_answer_probe_enabled (1927 -> 1928).
    assert counts["field_definitions"] == 1928  # AD-1362 (#1859): 1927 -> 1928; AD-1206 intentionally adds github_repository.
```

### Q-X2: `tests/test_ad1152_agentic_correlation.py` (base `:427`, the default-config observation)

SEARCH:
```python
    assert config["qualification"].pop("hidden_profile_probe_enabled") is False
```
REPLACE:
```python
    assert config["qualification"].pop("hidden_profile_probe_enabled") is False
    # AD-1362 (#1859) adds the switch of the near-miss answer arm after this capture. Off, the runtime does not register
    # it; this observation runs no qualification test.
    assert config["qualification"].pop("distractor_answer_probe_enabled") is False
```

### Trackers (C2)

### Q-K1: `PROGRESS.md` (base `:1`)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1859 (YYYY-MM-DD), AD-1362 -- two arms measure recall when near-misses sit beside the true memory.**
- **Why.** The probes asked whether an agent recalls a fact, among facts that are nothing alike. They did not ask whether it recalls the right one when an episode beside it differs in one detail.
- **Change.** Six facts, each with two near-misses that differ in one named constraint. A new tier-1 test, `distractor_retrieval_benchmark`, runs with every qualification run and records where recall ranks the true episode with none, one and two near-misses. A new tier-2 test, `distractor_answer_probe`, asks the agent and reads each answer as correct, distractor, abstained or other.
- **Off by default.** The second test needs `qualification.distractor_answer_probe_enabled` and `qualification.session_notice_enabled`. Without the notice it seeds nothing and sends nothing. Each question says that fictional records were placed in the agent's memory for the exercise.
- **Unchanged.** Recall itself, the other probes, trust and the drift reports: neither test feeds drift analysis. A restart brings it in.
- **Not measured yet.** No number exists from the live vessel. That run sends trial prompts to the crew and is the Captain's call; #1859 stays on the board for it, and AD-1363 (#1860) needs it.
- **Contract.** `prompts/ad-1362-recall-beside-near-misses.md`.

```

### Q-K2: `DECISIONS.md` (base `:11-12`)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1859 -- AD-1362: a trial that plants records tells the agent, and runs only with the notice (YYYY-MM-DD, #1859)
- **The rule.** The answer arm of the near-miss probes is a trial under the Captain's rules of 2026-10-20 (#1123). It refuses to run outside a session with the harness's notice, and each question says that fictional records were placed in the agent's memory. A new probe that seeds memory and then asks the agent does the same.
- **The recall query stays the question.** The note begins after the 200 characters that recall reads, so the honest prompt does not change what is measured.
- **One sentence for each case.** Gold and near-miss come from the same sentence with two slots, so they cannot differ elsewhere. Watch and department are left out, because a question that names them takes the anchor recall path.
- **Always registered, never judged.** The retrieval arm makes no model call: 18 episodes and 18 queries for each agent in a crew-wide check, which is due weekly at most. Neither arm feeds drift analysis: the numbers are about the store and the pipeline.
- **No rate without its data.** If the store did not take the seeds, or a question stays unanswered after one retry, the run is inconclusive.
- **Seeds are erased by id, at the start and at the end.** The start covers a run that was killed. The ids carry the agent, because the crew shares one collection.

```

## 13. Verified Against Codebase (2026-12-26; main `3323268ba`, read at `G:\tmp\pr-main-3323268`)

```
memory_probes.py   35 _PROBE_STOP_WORDS   42 _REJECTION_KEYWORDS   62 _seed_test_episodes   76 _cleanup_test_episodes
                   89 the owner-id helper   100 _make_test_episode   174 _distinctive_keywords   190 _make_skip_result
                   206 _make_error_result   233 _RECALL_FACTS   252 SeededRecallProbe   318-320 BF-151's match
                   389 _UPDATE_PAIRS   413 KnowledgeUpdateProbe   999-1004 BF-1129's rule   1058 RetrievalAccuracyBenchmark
                   1121-1123 its recall call, k=5   1157 "mean_recall": (the anchor of Q-M3, once)   6, 14, 20 (Q-M1, Q-M2, once)
runtime.py         3268-3285 registration   3299 HiddenProfileProbe() (the anchor of Q-R3)
config.py          3637 QualificationConfig   3655, 3661, 3667 interval, tiers, auto run   3671 session_notice_enabled
                   3676 hidden_profile_probe_enabled (the anchor of Q-C1, once)   849 agent_recall_threshold 0.25
episodic.py        1984-2048 seed: skips live and archived ids, no similarity check; adds nothing when the archive is unreadable
                   2580 get_by_ids   3152-3228 _erase_ids   3464-3488 evict_by_ids   4143-4318 recall_for_agent and its body
                   4195 n_results = min(k * 5, count)   4222-4242 the agent filter   4280-4287 the access record
                   5130-5134 the recency term of recall_weighted
qualification.py   690-720 _session   733-765 _timed_run (timeout, not inconclusive)   787-790 the automatic baseline
                   860-925 run_baseline (no session)   141-155 the table   250 qualification_results.db
qualification_notice.py   117 notice_active   169 render_notice   211 probe_notice
qualification_tests.py    44-72 _probe_intent_result   75-95 _send_probe   178 _unmeasured_result
drift_detector.py  435-438 the tests of a check   466-472, 491 drift_analysis   156-164 inconclusive and skipped rows left out
hidden_profile_probe.py   401-476 the pattern: notice first, a skip with an error, drift_analysis False
cognitive_agent.py 798-814 _dm_recall_query   11420-11430 the notice in the prompt   12199 the anchor recall
                   12337 recall_weighted   13242-13244 no episode for a qualification prompt
source_governance.py  551-570 department words   572-584 watches   602-604 agent words   619-751 parse_anchor_query
memory_security.py 69  "qualification_test" is a known episode source
config-profiles.yaml  15-25 counts (460, 240, 220, 86, 154)   389-399 the hidden-profile row
test_ad1270e1_config_facade.py 1608-1609   test_ad1152_agentic_correlation.py 427
config/system.yaml 1902-1931 qualification: sets none of the three flags; communication_benchmarks.enabled true
```

`parse_anchor_query` was read against the six questions: no department word (`lab` does not match inside "laboratory", nor `med`, `sec` or `ops` anywhere), no watch, no `today`, `yesterday` or `recent`, no `@`. T4 runs it.

**From reading only, to be run:** section 9; every red count; that all 58 nodes fail on the base (names are looked up inside the tests; on the base `QualificationConfig` drops the unknown field without a raise, so T24 fails at its set comparison).

## 14. Absence Verified (2026-12-26, same tree)

```
CLAIM: no probe or test in the product seeds distractors or near-miss episodes for recall
RUN:   Grep -i "distract|hard_negative|negative_episode|decoy|near_miss|near-miss" src/probos
FOUND: tools/browser/actions.py:126 (a decoy string in a page); cognitive_agent.py 1570, 2004, 2037, 2061, 2158, 8413,
       dreaming.py 2394, 2440, config_models/cognition.py 179, 186, events.py 628 (AD-534b: procedure matching, not recall)
HOLDS: yes

CLAIM: no production code but runtime.py registers a class of memory_probes
RUN:   Grep "RetrievalAccuracyBenchmark|retrieval_accuracy_benchmark|seeded_recall_probe" **/*.py
FOUND: memory_probes.py 259, 1058, 1066; runtime.py 3275, 3283; tests ad582, bf138, bf149
HOLDS: yes

CLAIM: no existing test pins the full set of names the runtime registers
RUN:   Grep "registered_tests" tests
FOUND: ad566b:599, ad582:535 (membership, own harness), ad566a:307, ad1378_s2b, ad1428_s4:578 (membership), and stand-ins
       in ad566c, ad566e, ad628, ad1374_s1, bf1019, qualify_command
HOLDS: yes, so only Q-X1 and Q-X2 change existing tests

CLAIM: a bool in QualificationConfig moves no other file than those of section 6
RUN:   Grep "hidden_profile_probe_enabled|HiddenProfileProbe" over the whole tree, files only
FOUND: config.py, runtime.py, hidden_profile_probe.py, its test, test_ad1270e1, test_ad1152, config-reference.md,
       config-facade-baseline.yaml, config-profiles.yaml, PROGRESS.md, three contracts
HOLDS: yes, for the names searched; the gate covers the rest

CLAIM: only one product module besides episode_archive.py and erasure.py passes ERASE, and it stays the same one
RUN:   Grep "memory_probes\.py" tests; read test_ad1340_s1_erasure.py:63 (_ERASE_CALLERS)
FOUND: the set names cognitive/memory_probes.py; this item calls its helper and adds no caller
HOLDS: yes

CLAIM: nothing subscribes to qualification_test_complete and turns a row into trust
RUN:   Grep "QUALIFICATION_TEST_COMPLETE|qualification_test_complete" src/probos
FOUND: qualification.py 806, 905 (the emits); event_persistence.py 361 (its persistence class); event_registry/collective.py 42
HOLDS: yes, by that name

CLAIM: no command runs a single qualification test by name
RUN:   Grep "harness.run_test|qualification_harness|/qualify" src/probos, then read commands_qualification.py 63-146
FOUND: run_test: drill_calendar.py:192 and skills/violin/skill.py:174; /qualify has status, run, agent, baselines
HOLDS: yes, hence section 10's full run
```

## 15. Prior Art and Blind Spots

**Internal and external review: done on 2026-11-26** in `docs/research/memo-memory-as-a-model-absorption.md` (MeMo, arXiv 2605.15156, and LoCoMo). Kept: distractors at 1x and 2x of the evidence, and a 0x level to compare with. Not kept: distractors sampled from a data set; ours are written, so that exactly one constraint differs. MeMo's figures are its own and are no target for ours. No new search: the source of the idea was read a month ago, and the rest is ProbOS plumbing.

**Blind spots found while drafting, and where they went:** a question can switch the recall path (D1, T4); a killed run's near-misses would spoil level 0 (D4, T13); a store can refuse seeds without a word (D5, T14); the older probes' ids collide between two agents (D3); a skip row becomes a perfect baseline (D11); the honest note would change the recall query (D9, T5); the live run would also send the Ward Room probes, which carry no notice (section 10).

**Considered, left to their owners (no work here):** three of those also exist in the AD-582 probes: shared ids between agents, seeds not checked, a skip stored as a baseline with score 1.0. The orchestrator can file one BF for them; none blocks this item. Two more for the same BF, found in round 1 and its repair: an exception inside an older probe gives a failed row and not an inconclusive one (`memory_probes.py` 275, 436, 593, 779, 927, 1082; injected-only), and `_send_probe` passes the refusal text of an agent under the Captain's stop on as its reply (`qualification_tests.py:84-85`; ordinary reach, by reading: a probe then reads that text as the agent's answer). A test that runs one probe by name from `/qualify` would make section 10 cheap; it is a small feature of its own.

## 16. PR paragraph, tracking, what this does not change

> **AD-1362 (#1859, 2026-12-26): recall is measured with near-misses beside the true memory.** Six facts each get two near-miss episodes that differ in one named detail. A new tier-1 qualification test records where recall ranks the true episode with none, one and two near-misses beside it, and how often a near-miss outranks it. It makes no model call and runs with every qualification run. A second, tier-2 test asks the crew member and reads each answer as correct, distractor, abstained or other. It is off by default, it refuses to run without the qualification session's notice, and each question says that fictional records were placed in the agent's memory for the exercise. All seeded episodes are erased, also after an error or a timeout. Neither test changes trust or feeds the drift reports. Recall and the other probes are unchanged. With the session notice switched on (it is off by default), its list of the session's tests includes the new tier-1 test. No live number exists yet: that run is the Captain's call, and #1859 stays on the board for it. Refs #1859.

**Tracking.** Q-K1 and Q-K2; the ledger pair regenerated. Both entries start with `#1859`, so AD-1362 is not reported as finished while its baseline is missing. No roadmap row. After the merge: the comment of section 10 on #1859.

**Not changed:** recall ranking and every recall setting; the six AD-582 probes and their gaps against SD-1 to SD-4 (#1929, #1123); the notice's code and sentences (its list of tests includes the new one); the harness; `_send_probe`; the Ship Trials catalog (#1123); AD-1363 (#1860); `config/system.yaml`.

## 17. Revision 1 (v1.1, 2026-12-26, after review round 1)

Round 1 read the staged tree `92e5e380b582c683262ba93d3b5cf3d21f9930b4`: not ready, three findings, no size finding. On v1 the orchestrator ran F0 (56 failed), the new file (56 passed), F1-A 536, F1-B 305, F2 33, P1 to P7 as expected, and the table of section 7 (M1 to M22 and N1) with exactly the stated counts. The v1.1 numbers are read, not run.

**F1 (P2, ordinary): repaired in `_no_reply`.** What silence looks like, by reading:

| Source | What `_send_probe` returns |
|---|---|
| no `IntentResult`, an empty result, a failed turn without a result (`cognitive_agent.py:7028`), a raise | `""` |
| the queue-full shed (`cognitive_agent.py:8657-8663`) | exactly `[NO_RESPONSE]` |
| the model's own silence | the text it wrote; the prompts say "respond with exactly: [NO_RESPONSE]" (`cognitive_agent.py:4398`, `:4430`). The one-to-one message path adds no such offer (`:4583-4585`), but the standing orders in the agent's prompt name the marker for duty thinking and posts (`federation.md:92`, `ship.md:228`), so a mention is possible |

So an exact match after stripping covers every form the code makes and the one form the model is asked for. The same rule stands at `cycle_cause.py:157`, `episodic.py:2129` and `importance_scorer.py:88`. No other probe of `memory_probes.py` reads the marker: they ask again only after a blank reply. The substring form v1 copied is `_checked_recall`'s (`qualification_tests.py:119`), where a false match costs one recall and not a whole run. Rejected: "the marker counts unless a value is named", which would turn "[NO_RESPONSE] I have no record of that." from an abstention into silence.

**F2 (P2, injected-only): repaired, not recorded.** Ranked:
1. One handler in each arm that returns `_unmeasured_result` (chosen). It removes code: the second handler of each arm and the private exception class. It is BF-711's written rule for "an exception inside the test", which v1 defeated by catching the exception first. The retrieval arm measures the store and is always registered, so a store fault is the fault it is most likely to meet, and `/qualify` would show it as the agent's zero.
2. Record it as a follow-up. The convergence rule allows this. It would leave a wrong row in new code and cost a cycle of its own for four lines that this repair already sits beside.
3. Change all AD-582 probes too: out of this slice; recorded in section 15.

The new arms now differ from their siblings here. That is the direction the siblings should follow, not a reason to copy them.

**F3 (P3, ordinary, regression): the contract's claim was too wide; no code change.** Ranked:
1. Say what happens (chosen): sections 2, 4 and 16 and property (5) of the round 2 brief.
2. Leave tests that send no prompt out of the notice. It needs a declaration on every such test, would also drop `retrieval_accuracy_benchmark` from today's notice, and changes the contract and the tests of AD-1374, whose notice names the session's tests.
3. Put the retrieval arm behind a flag: a setting to keep a list short, against D6.

What a crew member reads that is new: the words `distractor_retrieval_benchmark` in "Tests in this session: ..." of a tier-1 session, or a count one higher. Under SD-1 to SD-4 this is acceptable: the test does run in that session, so the line is true; it tells more, not less; no reading changes with it. The list already names `retrieval_accuracy_benchmark`, which sends no prompt either.

**Blocks changed:** Q-M3 and Q-T only. Q-K1 and Q-K2 stay as they are: neither claims unchanged prompts, and "never judged" there speaks of drift analysis. No generated file moves; run the three `--check` commands of section 6 as proof.

| Block | v1 | v1.1 |
|---|---|---|
| Q-M3 | class `_NotSeeded` | removed; `_measure_levels` raises `RuntimeError` with the same text, and its docstring no longer names the class |
| Q-M3 | two handlers in each `run` | one, `_unmeasured_result` |
| Q-M3 | `_no_reply` by substring | by exact match after stripping, with a docstring |
| Q-T, T11 | `(error, passed, score)` is `("down", False, 0.0)` | `(error, passed, inconclusive)` is `("down", False, True)` |
| Q-T, T15 | 11 rows | 13: a value beside the marker, an abstention beside the marker |
| Q-T, T16 | | case 4 answers with the marker in its text at every level; the assertions stay |

**What to run again on v1.1:** the v1.1 test file on v1's product (5 failed, 53 passed: T11 both, the two new T15 rows, T16), F0 (58 failed), the new file (58 passed), F1-A (538), the three `--check` commands, and all 27 rows of section 7, because both pinned files differ. Not again: F1-B and F2 (no file they read changes) and P1 to P7 (no store call changes).
