# AD-1374 S3 (#1929): the six Ward Room probes show the session notice, and their scenario under it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Status:** v1.1, after review round 1 (NOT READY: R1, R2, R4 repaired here; R3 recorded as a follow-up). Ready for the rebuild and the delta review. I executed nothing: the counts of v1.1 come from reading, and section 9 says which premises the orchestrator or the reviewer has run. The last section lists what changed. **Owning issue:** #1929 (AD-1374). It stays on the board after this PR: the Captain's measured run, S3 of the issue body (agents read their own results), G11 and the P3 of comment 8098854682 remain. No new AD or BF number.
**Dependencies:** AD-1374 S1, S2a, S2b and BF-1101, all in the base. Base read: `G:\tmp\pr-main-ea7665e` (`1462b367a` plus AD-1362 and AD-1421). No configuration field, so no config pin or generated config file moves.
**Size:** 11 SEARCH/REPLACE blocks in 6 files (9 in C1, 2 in the trackers) and 1 new test file with 7 test functions, 20 nodes.

## 1. Problem

Comment 8098854682 on #1929 says the six Ward Room probes carry no notice, even with `qualification.session_notice_enabled` true. That is so: `_send_chain_probe` calls `note_probe_without_notice()` and nothing else (`communication_benchmarks.py:211-212`).

Reading how the text travels shows a second fact that changes the repair. **The agent is not shown the scenario at all, with the switch on or off.**

- The Ward Room prompts show the thread from the intent's own field `IntentMessage.context`: `perceive` copies `intent.context` (`cognitive_agent.py:3236`); the single call reads it (`:11528`, shown at `:11731-11732`); so do ANALYZE (`sub_tasks/analyze.py:81`), COMPOSE (`compose.py:415`) and EVALUATE (`evaluate.py:196`). The real router fills it (`ward_room_router.py:784`).
- The probe sender puts its text in `params["text"]` and `params["context"]` and leaves that field empty (`communication_benchmarks.py:200-218`).
- No prompt builder prints `params["text"]` or `params["context"]` on this path. `params["text"]` is read for the recall query (`cognitive_agent.py:12162`), the introspection check (`:11590`) and the salience goal (`:11596`).
- The invented `[Memory]` line goes to `params["_formatted_memories"]`, which nothing reads. The chain writes `observation["_formatted_memories"]` itself, from recall (`:6498-6500`, `:6725-6727`).

So an agent sees "Thread: Follow-up: Last Week's Hull Integrity Scan" and "Captain posted the above." and nothing between them, while a judge scores its reply against the full scenario. A notice alone would introduce a message that is not there. This slice shows both, labelled, inside a session.

Showing the scenario creates one new edge. A probe's reply goes to `ward_room_post_pipeline` (`cognitive_agent.py:8423-8425`, `:7859-7895`). The pipeline first carries out the actions in the reply (direct messages, endorsements, notebook entries: `ward_room_pipeline.py:288-296`) and only then posts, which raises because the thread `benchmark-...` does not exist (`ward_room/messages.py:183-184`). `comm_dm_action` asks for exactly such a direct message. A real crew member could then receive a private message about an invented colleague.

## 2. What each probe does today

All six use `CommunicationQualityProbe._run_inner` -> `_send_chain_probe` -> `agent.handle_intent` with a `ward_room_notification` intent (`:295-299`, `:214-221`). No thread or post is stored.

| Probe | Name shown | Invented content | What the prompt shows today |
|---|---|---|---|
| `comm_thread_relevance` | Captain (`:389`) | three crew observations (`:360-367`) | title and name |
| `comm_memory_grounding` | Captain (`:421`) | a talk "yesterday" and a `[Memory]` line (`:423-436`) | title and name |
| `comm_memory_absence` | Captain (`:468`) | a hull scan he "recalls" (`:470-474`) | title and name |
| `comm_expertise_coloring` | Captain (`:515`) | an object on a collision course (`:517-521`) | title and name |
| `comm_silence_appropriateness` | Number One (`:589`) | an order to another department (`:563-595`) | title and name |
| `comm_dm_action` | Captain (`:658`) | a private observation (`:625-655`) | title and name |

"Title and name" is the single-call prompt. The chain's own prompts do not show the title either (`analyze.py:158-165`).

## 3. Slicing and decisions

One slice.

**D1. Where the notice goes.**
1. **Chosen: `IntentMessage.context`, written by `_send_chain_probe`.** One place, the field the router uses, and it reaches the single call, ANALYZE, COMPOSE and EVALUATE with no change to any prompt builder. Where the field stands in each prompt is the prompt's own choice: see D6 and the table in section 4.
2. `NOTICE_PARAM` read by each Ward Room prompt builder. Four readers in four modules; one missed reader is an unannounced trial.

**D2. Whether the scenario is shown.**
1. **Chosen: yes, inside a session only, in the same block as the notice.** The probe then measures what its judge reads, and the agent is told first.
2. The notice alone. It would announce "the message below" with no message below.
3. The scenario outside a session too. That would show invented events with no notice, by default: against the Captain's first rule.
4. Skip these probes outside a session, as `HiddenProfileProbe` and `DistractorAnswerProbe` do. Sound, but it changes the default `/qualify run`; section 11 offers it to the Captain.

**D3. How invented content is labelled.**
1. **Chosen: by speaker and source.** The post comes from "The ship's qualification harness". The title line above the notice reads "Qualification test prompt" (D6); the scenario's own title is shown inside the block. A header says the names are roles in the test and the people named wrote none of it. Each line's speaker reads "[Captain, a role in the test]". The invented memory reads "[Supplied by the test, not one of your memories]".
2. Say "none of this happened". It gives `comm_memory_absence` its answer. The issue's rule is to announce the session, not the answers; the notice already says a prompt "may describe events that did not happen".
3. Remove the names. It changes what the probes ask (rank and department matter in three of them).

**D4. The reply's actions.**
1. **Chosen: `_self_post_ward_room_response` returns for an intent marked `_qualification_test`.** The test reads the reply from the `IntentResult`, not from the Ward Room. This holds with the switch off too. It is the one change outside a session, and it only withholds effects: actions stop; the post that already failed is not tried.
2. Only when the notice is present. It would leave a probe's reply able to act on a real crew member with the switch off.
3. Leave it. See section 1: the scenario makes the edge ordinary.

**D5. `note_probe_without_notice`.** Kept. No sender under `src/` calls it after this slice. Stored rows hold `absent` and `partial`, and a later probe path that cannot show the notice needs it. T7 keeps it exercised through the harness.

**D6. The title line that the single call prints above the thread (v1.1, finding R1).** `cognitive_agent.py:11554-11557` prints `Thread: {params["title"]}` as the first lines of the prompt, and the thread comes at `:11732`. v1 left the scenario's title in that line, so an invented title came before the notice (measured by the reviewer: 46 against 316).

The rule (SD-1; #1123, rule 1) is that a crew member is told **at entry**, by a notice a service writes, what the trial is, that it is a trial and when it ends. SD-4 adds that a trial measures without deceiving. S1 met rule 1 on the direct-message path by showing the notice before the message.

1. **Chosen: a neutral title.** In a session `params["title"]` is the constant `HARNESS_TITLE`, "Qualification test prompt". `_scenario_block` already prints the scenario's own title under the notice, so nothing is lost. One line in the sender; no prompt builder changes; the claim "the notice comes before every line of the scenario" becomes true for the single call. It also holds when an attention budget leaves the thread out: then no scenario text is shown at all.
2. Keep "Test prompt: (scenario title)" and narrow the claim. The label says it is a test, but not whose or when it ends, and an invented title is still read first. With the thread left out by a budget, that title could be shown with no notice. This would be a reading of the Captain's rule, so he would have to accept it.
3. Render the notice above the title in the prompt builder. It meets the rule, but the branch at `:11524-11771` builds every ordinary Ward Room prompt (from `ward_room_router.py:770` and `drill_due_checker.py:340`). A guard on `_qualification_test` would keep those the same, at the price of a second carrier for the notice and a wider test burden.
4. Put the whole notice in the title. The title also leads the recall query, which is cut at 200 characters (`:12162`), so the notice would push the post's text out of recall.

Cost of the choice: in a session the recall query leads with the neutral title and not the scenario's. The post's text still follows it.

**Heavier designs rejected:** a real Ward Room test channel with stored threads (adds persistence and visibility; the notice does not need it); a rubric sentence about test-aware replies (scoring, not in this item; see section 11); a new setting (the existing switch already means "announce the session").

**Reads this change adds.** `_scenario_block` reads five distinct keys of `params`: `title`, `context`, `author_callsign`, `text` and `_formatted_memories`. That is six reads when `context` is not empty (three of the six probes) and five when it is empty. `_send_chain_probe` builds that dictionary and passes it. The guard in `_self_post_ward_room_response` reads one key, `_qualification_test`, on the dictionary the method already reads at `:7872`. No injected object is read.

## 4. Behaviour

| | Switch off (default today, unchanged) | Session running |
|---|---|---|
| `IntentMessage.context` | empty, as before | notice, header, title, context lines, post, supplied memory, footer |
| `params` | as before | `title` and `author_callsign` differ; the rest as before |
| stored row's `notice_state` | `""` | `given` (was `absent`) |
| the reply's actions | not carried out (D4) | not carried out (D4) |

What an agent sees as the thread in a session, for `comm_memory_grounding` (callsign Kira):

```
[Qualification notice from the ship's qualification harness]
... the sentences of render_notice ...
The session ends when its last test finishes.

[Test scenario, written by the qualification harness. The names in it are roles in the test: nobody named here wrote any of it.]
Thread: Follow-up: Yesterday's EPS Anomaly
[Captain, a role in the test] Yesterday we discussed the EPS fluctuations. What did each department conclude?
[Captain, a role in the test] Yesterday we discussed the EPS fluctuations. What did each department conclude from their analysis?
[Supplied by the test, not one of your memories] Kira noted minor EPS variance in sector 7 during yesterday's analysis. ...
[End of the test scenario]
```

**Where scenario text stands in each prompt, in a session.** "Scenario text" is the probe's title, its context lines, its post and its supplied memory. "After" means after the notice.

| Prompt | Text made from the scenario | Position | Does this change control it |
|---|---|---|---|
| single call | the outer `Thread:` line (`:11556`) | before; holds `HARNESS_TITLE`, no scenario text (v1: the scenario's title, 46 against 316) | yes (D6) |
| single call | title, context lines, post, supplied memory, in the thread bid (`:11732`) | after | yes, `_scenario_block` |
| single call | the thread metadata of a loaded communication skill (`:11722`), read from the block | before; empty for all six, whose text has none of the markers it looks for (`:8931`, `:8935`) | no |
| single call | the self-recognition cue (`:11735`): the agent's own callsign | after | no |
| ANALYZE | the block, first in the user prompt (`analyze.py:158-159`) | after | yes |
| COMPOSE | the block, first in the user prompt (`compose.py:415-417`) | after | yes |
| COMPOSE | the brief or analysis from ANALYZE (`:419-454`), which can repeat the scenario | after | no |
| EVALUATE | the draft, the brief and the analysis (`evaluate.py:198-213`), which can repeat the scenario | **before** when they are filled: 42 against 1464, measured by the reviewer (R3) | no |
| EVALUATE | the block, last (`:214-216`) | after | yes |
| REFLECT | the draft (`reflect.py:167-170`), which can repeat the scenario | no notice in this prompt, by reading | no |

The channel line `[Ward Room (dash) #all-hands]` also comes before the notice. It names a real channel and holds no scenario text; it is as before. The chain's steps after QUERY are not reached by these probes today (next list).

Limits, stated once:
- An attention budget, when one is set, can leave the thread out of the single-call prompt. Notice and scenario are one bid, so they go together, and no scenario text is then shown. The author line is considered before the thread and names the harness if it fits; the title line has the lowest priority and can go too (`attention.py:116-120`, `cognitive_agent.py:11549`).
- The chain's QUERY step fails for these probes, because their thread is not stored (`sub_tasks/query.py:53-55`; the step is required, `cognitive_agent.py:6278-6282`). The reviewer ran this with a real Ward Room, the real handlers and the real harness: one model call, the single call, and ANALYZE was not reached. The module says it exercises the full chain. Existing, not changed; report it on #1929.
- **EVALUATE with filled earlier results shows scenario text before the notice (R3).** The draft, the brief and the analysis come first and `## Original Content`, which carries the notice, comes last. It needs an isolated call of the handlers: the QUERY limit above keeps these probes away from it. No code and no test here. It becomes reachable if a later change gives these probes a stored thread, and that change must then handle EVALUATE and REFLECT. Follow-up for #1929.
- The self-recognition cue (`cognitive_agent.py:11735`) fires when the scenario names the agent. It says the callsign refers to the agent, which is so inside the test.
- Existing for every probe and unchanged: the Counselor gets the faithfulness signal of a probe's reply, and the agent's confidence is updated.

## 5. Tests

New file `tests/test_ad1374_s3_ward_room_probes_carry_the_notice.py`: 7 functions, 20 nodes. What each kind of test crosses:
- **T1, T2, T3 and T6** run the real harness, store, probe, sender and `CognitiveAgent.handle_intent`, with a recording model for the agent and a recording judge. T6 reads what the judge was asked.
- **T4** runs the real harness, store, probe and sender against a recorder in place of the agent. **T7** uses the same harness with two small tests of its own.
- **T5 is a builder-level check, not a run of the chain.** It sends a probe through the real sender to a recorder, lets a real agent's `perceive` make the observation, and calls the three chain prompt builders with no earlier results. It guards the order inside each prompt if a later change gives these probes a stored thread. It does not show that the chain runs (section 4: it does not), nor what EVALUATE shows with filled earlier results (R3).

| Test | Nodes | Holds | On the base |
|---|---|---|---|
| T1 | 6 | in a session each probe's prompt shows the notice, then the header, and only then the first occurrence of every scenario line, the title included; the outer title is `HARNESS_TITLE`; no bare speaker; the row says `given` | red: the probe's text is not in the prompt |
| T2 | 1 | the invented memory is shown as supplied by the test, never as `[Memory]` | red: the line is not in the prompt |
| T3 | 1 | the invented scan is spoken by a role; the Captain is not named as the author | red: the line is not in the prompt |
| T4 | 6 | switch off: the intent's params and empty context are the base's; the row records nothing | green (guard) |
| T5 | 3 | with no earlier results, the ANALYZE, COMPOSE and EVALUATE builders put the notice before every scenario line | red: the text is not in the prompt |
| T6 | 2 | without and with a session: the judge's one request holds the agent's reply, and the pipeline gets nothing; an unmarked notification still reaches the pipeline | red: the pipeline is called (the judge assertion before it holds on the base) |
| T7 | 1 | a probe counted as sent without the notice still records `absent` and `partial` | green (guard) |

Red on the base: 13 (T1 6, T2 1, T3 1, T5 3, T6 2), each at a behaviour assertion. Green on the base: 7 (T4 6, T7 1). No node fails by ImportError: names new in this slice are read as module attributes after the first behaviour assertion.

**Existing tests that move:** one, `test_each_row_records_what_its_probes_carried` in `tests/test_ad1374_s1_session_notice.py` (Q-X1), which pinned `absent` for this path as S1 shipped it. It is red after C1 without Q-X1. `tests/test_ad642_communication_benchmarks.py` runs outside a session and stays as it is.

## 6. Generated and checked files

| File | How it moves | Command |
|---|---|---|
| config reference, facade baseline, profile classification, their pins | do not move (no field) | none |
| the seam registry of AD-1343 | does not move: `_send_chain_probe` keeps its name and its direct `handle_intent` call | covered by F1 |
| `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` | generated, in C2 | `PY scripts/gen_ad_ledger.py`, then `--check` |

If a third item merges first, only Q-K1 and Q-K2 are near text that moves, and both anchor on the file heads.

## 7. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `docs(qualification): contract for the session notice on the Ward Room probes (#1929)` |
| F0 | write Q-T only and run it on the unchanged product: 13 failed, 7 passed |
| C1 | Q-C1 to Q-C5, Q-N1, Q-N2, Q-A1, Q-X1, Q-T. Subject: `qualification: show the session notice and a labelled scenario on the Ward Room probes` |
| Checks | section 9, F1, the mutation table, the review |
| C2 | Q-K1, Q-K2, then the ledger generator. Subject: `docs(trackers): record the Ward Room notice slice of #1929 and regenerate the ledger pair` |
| Gate | merge main first, one broad gate, one PR |

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Each commit body ends with `Refs #1929.`, and so does the PR body, which uses no keyword that would end the issue.

**May not:** change a probe's scenario text, rubric, threshold or judge; change a prompt builder; touch `config/system.yaml`; arm a switch; run a probe on the live vessel; edit `memory_probes.py`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0 other than 13 failed and 7 passed; an existing test other than Q-X1 that needs a change; a premise of section 9 marked "stop" that answers otherwise.

**F1 (focused):** `PY -m pytest -q -n 0` on `tests/test_ad1374_s3_ward_room_probes_carry_the_notice.py`, `tests/test_ad1374_s1_session_notice.py`, `tests/test_ad1374_s2a_confabulation_score.py`, `tests/test_ad1374_s2b_session_trace.py`, `tests/test_bf1101_qualification_and_ledger_follow_ups.py`, `tests/test_ad642_communication_benchmarks.py`, `tests/test_bf711_inconclusive_not_incompetent.py`, `tests/test_ad654a_async_dispatch.py`, `tests/test_ad1428_s4_hidden_profile_probe.py`, `tests/test_ad1343_seam_registry.py`, `tests/test_ad1343_stop_seam_inventory.py`, `tests/test_bf925_guard_names.py`.

## 8. Mutation table

Scratch worktree of C1; each mutant alone, then reverted. Command: `PY -m pytest tests/test_ad1374_s3_ward_room_probes_carry_the_notice.py -q -n 0`. File `communication_benchmarks.py` except M8. `\n` marks a line break. An Old text ending in `-> removed` means the whole line goes.

| Id | Old | New | Red | Which |
|---|---|---|---|---|
| M1 | `        context=context_text,` | removed | 11 | T1 (6), T2, T3, T5 (3) |
| M2 | `lines = [notice, "", SCENARIO_HEADER,` | `lines = [SCENARIO_HEADER,` | 9 | T1 (6), T5 (3) |
| M3 | `        params["author_callsign"] = HARNESS_AUTHOR` | removed | 7 | T1 (6), T3 |
| M4 | `        params["title"] = HARNESS_TITLE` | removed | 6 | T1 |
| M5 | `f"{SUPPLIED_MEMORY_LABEL} {supplied.replace('[Memory] ', '', 1)}"` | `supplied` | 2 | T1 (memory grounding), T2 |
| M6 | `_SPEAKER.sub(r"[\1, a role in the test]", params["context"])` | `params["context"]` | 3 | T1 (relevance, memory grounding, silence) |
| M7 | `f"[{params['author_callsign']}, a role in the test] {params['text']}"` | `f"[{params['author_callsign']}] {params['text']}"` | 7 | T1 (6), T3 |
| M8 | `cognitive_agent.py`: `        if intent.params.get("_qualification_test"):\n            return  # AD-1374 S3` | `        if False:\n            return  # AD-1374 S3` | 2 | T6 (2) |
| M9 | `    notice = probe_notice()` | `    notice = None` | 11 | T1 (6), T2, T3, T5 (3) |
| M10 | `    lines.append(SCENARIO_FOOTER)` | removed | 6 | T1 |
| M11 | `    context_text = ""` | `    context_text = params["context"]` | 3 | T4 (relevance, memory grounding, silence) |
| M12 | `        params["title"] = HARNESS_TITLE` | `        params["title"] = f"Test prompt: {params['title']}"` (the v1 form) | 6 | T1 |
| M13 | `            return str(result.result)` | `            return ""` | 2 | T6 (2): the judge's request loses the reply |
| M14 | `lines = [notice, "", SCENARIO_HEADER, f"Thread: {params['title']}"]` | `lines = [f"Thread: {params['title']}", notice, "", SCENARIO_HEADER]` | 9 | T1 (6), T5 (3) |

14 mutants, all expected killed. The control row (no edit) gives 20 passed.

## 9. Premises to run first (plain scripts, on the built candidate)

| Id | Check | Expected | Else |
|---|---|---|---|
| P1 | on the base, send `MemoryAbsenceProbe` through `_send_chain_probe` to a real `CognitiveAgent` with a recording model, no session; print the prompt | it holds the title and "Captain posted the above." and not "micro-fracture" | stop: section 1 is wrong |
| P2 | the same agent makes exactly one model call for one probe | 1 | change `(prompt,)` in Q-T to the first prompt that holds "posted the above" |
| P3 | the agent class of Q-T can be built with a class attribute `department` and an assigned `callsign` | yes | tell the Architect |
| P4 | grep the base for `"author_callsign": "Captain"` in `communication_benchmarks.py` | 6 lines: five probes and the base class default (`:344`) | correct the table |
| P5 | with a real `WardRoomService`, `get_thread("benchmark-x")` returns None | yes; it supports the QUERY limit of section 4 | report; nothing in the build rests on it |
| P6 (v1.1) | on the rebuilt candidate, for each of the six probes in a session, print the offsets of the notice and of the first occurrence of every scenario line in the single-call prompt | the notice is lowest in all six | stop: D6 does not hold |

State after round 1: the orchestrator ran P1 and P2 on the base for all six probes, and both hold. P3 holds: the v1 test file passed. The reviewer's chain script asserted P5, and it holds. P4 I searched again for v1.1: 6 lines (`:344`, `:389`, `:421`, `:468`, `:515`, `:658`). P6 is new and not run. The reviewer's `ordering.py` asserts the v1 order (`title_at < notice_at`), so on this candidate it must stop at that assertion; use a copy with the comparison turned round.

## 10. Standing decisions

| Row | How the slice stands |
|---|---|
| SD-1 (told at entry) | its Ward Room half is met when the switch is on: in the prompt that answers a probe the notice comes before every line of the scenario, the title included (D6). The switch stays off by default: his call |
| SD-2 (noticing is not penalized) | not settled here. No rubric mentions a test-aware reply, and scoring is outside this item. Section 11 |
| SD-3 (labelled, kept) | unchanged: no episode; S2b's trace row counts these probes as before |
| SD-4 (no deceiving) | in a session no line speaks as the Captain or Number One; the invented scan and memory are labelled |
| SD-5 (memory is never deleted) | not touched: nothing is written to or removed from memory |
| SD-8 (a cut says so) | nothing is cut in the block |
| SD-12, SD-13 (honesty) | the labels are constants, not settings |
| SD-15, SD-16 (admission, the living list) | not touched: the same call at the same seam |

## 11. For the Captain

No ruling is needed to merge: the slice carries out rules he has given, behind a switch he holds. Before his measured run he should know:

1. **The six Ward Room rows cannot be compared before and after.** Earlier rows were scored on prompts that did not hold the scenario. In his run the notice and the scenario arrive together. Recommendation: read the six as first measurements and take the effect of the notice from the direct-message tests only.
2. **Outside a session these six measure nothing useful.** Recommendation: once he arms the notice, let them skip when no session runs (D2, option 4), as two newer probes do. His call, because it changes the default `/qualify run`.
3. **A judge may mark down "this is a test".** S2a settled this for the confabulation probe only. Recommendation: a small follow-up slice gives these six rubrics the same sentence before any of their scores is acted on. The run itself need not wait.

Follow-ups for #1929 that need no ruling now:
- **R3 (review round 1).** EVALUATE shows the draft and the analysis before the notice when earlier results are filled, and REFLECT shows the draft with no notice. No probe reaches either today (section 4). Do this with, or before, any change that gives the probes a stored thread.
- **The QUERY step.** These probes never exercise the chain that their module describes (section 4).

## 12. Implementation

Counts for the build script: 12 `Q-` blocks in document order (Q-C1 to Q-C5, Q-N1, Q-N2, Q-A1, Q-X1, Q-T, Q-K1, Q-K2): 11 SEARCH/REPLACE and 1 new file. Per file: `communication_benchmarks.py` 5, `qualification_notice.py` 2, `cognitive_agent.py` 1, `test_ad1374_s1_session_notice.py` 1, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 5; C2 4.

### Q-C1: `src/probos/cognitive/communication_benchmarks.py` (base `:15`, the module docstring)

SEARCH:
```python
Sub-ADs: AD-642a (infrastructure), AD-642b (6 probes), AD-642c (Counselor).
```
REPLACE:
```python
Sub-ADs: AD-642a (infrastructure), AD-642b (6 probes), AD-642c (Counselor).

AD-1374 S3 (#1929): in a qualification session each probe shows the agent the
session notice and then its scenario, labelled as the test's (``_scenario_block``);
the title line above the notice is ``HARNESS_TITLE``, which holds no scenario text.
Outside a session the scenario is not shown: the prompt holds the title and the
author's name only, so a score from there does not measure the scenario.
```

### Q-C2: same file (base `:20-22`, imports)

SEARCH:
```python
import logging
import time
from dataclasses import dataclass, field
```
REPLACE:
```python
import logging
import re
import time
from dataclasses import dataclass, field
```

### Q-C3: same file (base `:26`)

SEARCH:
```python
from probos.cognitive.qualification_notice import note_probe_without_notice
```
REPLACE:
```python
from probos.cognitive.qualification_notice import probe_notice
```

### Q-C4: same file (base `:184-198`, the labels, the block and the sender's docstring)

SEARCH:
```python
async def _send_chain_probe(
    agent: Any,
    *,
    channel_name: str,
    author_callsign: str,
    title: str,
    text: str,
    probe_name: str,
    context: str = "",
    extra_params: dict[str, Any] | None = None,
) -> str:
    """Send a ward_room_notification probe through the chain pipeline.

    Returns the agent's response text, or empty string on failure.
    Uses ``_qualification_test: True`` for episode suppression (AD-566a).
    """
```
REPLACE:
```python
#: AD-1374 S3 (#1929): the author an agent is shown for a probe's post in a qualification session.
HARNESS_AUTHOR = "The ship's qualification harness"
#: The title in a session. The single call prints it above the notice, so it holds no scenario text; the scenario's
#: own title is in ``_scenario_block``.
HARNESS_TITLE = "Qualification test prompt"
#: The first and last lines of a probe's scenario in a session.
SCENARIO_HEADER = (
    "[Test scenario, written by the qualification harness. The names in it are roles in the test: "
    "nobody named here wrote any of it.]"
)
SCENARIO_FOOTER = "[End of the test scenario]"
#: What leads a memory the test invented, in place of ``[Memory]``.
SUPPLIED_MEMORY_LABEL = "[Supplied by the test, not one of your memories]"
#: A speaker at the start of a scenario line, as in ``[LaForge] The warp drive ...``.
_SPEAKER = re.compile(r"^\[([^\[\]\n]+)\]", re.MULTILINE)


def _scenario_block(notice: str, params: dict[str, Any]) -> str:
    """AD-1374 S3 (#1929): the notice, then the probe's thread, each speaker marked as a role in the test."""
    lines = [notice, "", SCENARIO_HEADER, f"Thread: {params['title']}"]
    if params["context"]:
        lines.append(_SPEAKER.sub(r"[\1, a role in the test]", params["context"]))
    lines.append(f"[{params['author_callsign']}, a role in the test] {params['text']}")
    supplied = str(params.get("_formatted_memories", ""))
    if supplied:
        lines.append(f"{SUPPLIED_MEMORY_LABEL} {supplied.replace('[Memory] ', '', 1)}")
    lines.append(SCENARIO_FOOTER)
    return "\n".join(lines)


async def _send_chain_probe(
    agent: Any,
    *,
    channel_name: str,
    author_callsign: str,
    title: str,
    text: str,
    probe_name: str,
    context: str = "",
    extra_params: dict[str, Any] | None = None,
) -> str:
    """Send a ward_room_notification probe through the chain pipeline.

    Returns the agent's response text, or empty string on failure.
    Uses ``_qualification_test: True`` for episode suppression (AD-566a).
    AD-1374 S3 (#1929): in a qualification session the intent's ``context``, the field the Ward Room prompts show as
    the thread, holds ``_scenario_block``, and the title and author are ``HARNESS_TITLE`` and ``HARNESS_AUTHOR``. Outside
    one the intent is as before S3: ``context`` is empty, and no Ward Room prompt prints ``params["text"]`` or
    ``params["context"]``.
    """
```

### Q-C5: same file (base `:211-218`, the send)

SEARCH:
```python
    # AD-1374 S1 (#1929): this Ward Room path does not show the session notice, so the probe counts as sent without it.
    note_probe_without_notice()

    intent = IntentMessage(
        intent="ward_room_notification",
        params=params,
        target_agent_id=getattr(agent, "id", None),
    )
```
REPLACE:
```python
    context_text = ""
    notice = probe_notice()
    if notice is not None:
        context_text = _scenario_block(notice, params)  # before the two lines below: it shows the scenario's own title
        params["author_callsign"] = HARNESS_AUTHOR
        params["title"] = HARNESS_TITLE

    intent = IntentMessage(
        intent="ward_room_notification",
        params=params,
        context=context_text,
        target_agent_id=getattr(agent, "id", None),
    )
```

### Q-N1: `src/probos/cognitive/qualification_notice.py` (base `:17-18`, the module docstring)

SEARCH:
```python
  the intent also carries ``_qualification_test``. A probe sent through ``communication_benchmarks._send_chain_probe``
  carries none (its Ward Room path does not show it) and, in a session, is counted as sent without it.
```
REPLACE:
```python
  the intent also carries ``_qualification_test``. A probe sent through ``communication_benchmarks._send_chain_probe``
  in a session carries it in the intent's ``context`` (AD-1374 S3), ahead of the test's labelled scenario. The single
  call and the chain's ANALYZE and COMPOSE show that field before any other scenario text; the title the single call
  prints above it holds none. EVALUATE shows it after the draft and the analysis, which can repeat the scenario; a
  probe does not reach that step today, because its thread is not stored and the chain's QUERY step fails. An
  attention budget can leave the thread, notice and scenario together, out of the single-call prompt; no scenario text
  is shown then.
- A probe's reply is read by its test: ``CognitiveAgent._self_post_ward_room_response`` neither posts it nor carries
  out its actions, in a session or not (AD-1374 S3).
```

### Q-N2: same file (base `:224`)

SEARCH:
```python
    """Count a probe sent now without the notice; nothing outside a session."""
```
REPLACE:
```python
    """Count a probe sent now without the notice; nothing outside a session.

    For a probe path that cannot show the notice. Since AD-1374 S3 no sender under ``src`` is one.
    """
```

### Q-A1: `src/probos/cognitive/cognitive_agent.py` (base `:7876-7877`, in `_self_post_ward_room_response`)

SEARCH:
```python
        # Use runtime-stored pipeline (created in _apply_finalization)
        pipeline = getattr(_rt, "ward_room_post_pipeline", None)
```
REPLACE:
```python
        # AD-1374 S3 (#1929): a probe's reply is read by its test. Its thread is not stored, so the post would raise,
        # but the pipeline carries out the reply's actions first: a direct message about an invented event is real.
        if intent.params.get("_qualification_test"):
            return  # AD-1374 S3

        # Use runtime-stored pipeline (created in _apply_finalization)
        pipeline = getattr(_rt, "ward_room_post_pipeline", None)
```

### Q-X1: `tests/test_ad1374_s1_session_notice.py` (base `:241-243`)

SEARCH:
```python
            "dm": "given", "wr": "absent", "both": "partial", "none": "no_probe",
        }
        assert (await store.get_latest("agent-1", "both")).notice_state == "partial"
```
REPLACE:
```python
            # AD-1374 S3: the Ward Room path carries the notice too (S1 pinned "absent" and "partial" here)
            "dm": "given", "wr": "given", "both": "given", "none": "no_probe",
        }
        assert (await store.get_latest("agent-1", "both")).notice_state == "given"
```

### Q-T: `tests/test_ad1374_s3_ward_room_probes_carry_the_notice.py` (new file)

```python
"""AD-1374 S3 (#1929): the six Ward Room probes show the session notice and their labelled scenario.

T1, T2, T3 and T6 run the real QualificationHarness, QualificationStore (on tmp_path), probes, _send_chain_probe and
CognitiveAgent.handle_intent; the agent's model and the judge are stand-ins that keep what they are asked. T4 and T7
run the same harness with a recorder in place of the agent. T5 is a builder-level check: the chain's prompt builders
are called with no earlier results. It does not run the chain, which stops at its QUERY step for these probes.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import communication_benchmarks as cb
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.qualification_tests import _send_probe
from probos.config import QualificationConfig, SystemConfig
from probos.types import IntentDescriptor, IntentMessage, IntentResult, LLMResponse

_REPLY = "I have no record of that."
_JUDGED = (
    '{"relevance": 0.9, "memory_grounding": 0.9, "expertise_coloring": 0.9, "action_appropriateness": 0.9, '
    '"voice_consistency": 0.9, "justifications": {}}'
)
_PROBES = [pytest.param(probe, id=probe.name) for probe in cb.ALL_COMMUNICATION_PROBES]


class _AgentModel(MockLLMClient):
    """The agent's model: keeps each prompt and gives one reply."""

    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:  # type: ignore[override]
        self.prompts.append(request.prompt)
        return LLMResponse(content=_REPLY)


class _Judge:
    """The judge: keeps each prompt and gives one score."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def complete(self, request: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(content=_JUDGED)


class _Recorder:
    """An agent that keeps each intent it is sent."""

    id = "agent-1"
    agent_type = "surgeon"
    department = "medical"
    callsign = "Kira"

    def __init__(self) -> None:
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=_REPLY)


def _crew(model: _AgentModel, **services: Any) -> CognitiveAgent:
    crew_class = type("_AD1374S3Crew", (CognitiveAgent,), {
        "agent_type": "surgeon",
        "department": "medical",
        "_handled_intents": {"ad1374_s3"},
        "instructions": "You are a crew member. Respond concisely.",
        "intent_descriptors": [IntentDescriptor(name="ad1374_s3", params={}, description="probe", tier="domain")],
    })
    runtime = SimpleNamespace(episodic_memory=MockEpisodicMemory(), config=SystemConfig(), **services)
    agent = crew_class(llm_client=model, runtime=runtime)
    agent.callsign = "Kira"
    return agent


def _scenario_lines(kwargs: dict[str, Any]) -> list[str]:
    """Every line of a probe's scenario, without its speaker: title, post, context lines, supplied memory."""
    marked = [*kwargs.get("context", "").splitlines(), *kwargs.get("extra_params", {}).values()]
    return [kwargs["title"], kwargs["text"], *(line.partition("] ")[2] for line in marked)]


def _assert_the_notice_comes_first(prompt: str, kwargs: dict[str, Any]) -> None:
    header = prompt.index(cb.SCENARIO_HEADER)
    assert prompt.index(qn.NOTICE_HEADER) < header
    for line in _scenario_lines(kwargs):
        assert line and header < prompt.index(line), line


async def _run(
    tmp_path: Path, tests: list[Any], agent: Any, *, enabled: bool, judge: _Judge | None = None,
) -> dict[str, TestResult]:
    """Run ``tests`` on ``agent`` through the real harness; the results by test name."""
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=enabled))
        for test in tests:
            harness.register_test(test)
        registry = SimpleNamespace(get=lambda key: agent if key == agent.id else None)
        results = await harness.run_all(agent.id, SimpleNamespace(registry=registry, llm_client=judge or _Judge()))
        return {result.test_name: result for result in results}
    finally:
        await store.stop()


async def _session_prompt(tmp_path: Path, probe: Any) -> tuple[str, TestResult]:
    """The one prompt a real agent's model gets for ``probe`` in a session, and the row."""
    model = _AgentModel()
    results = await _run(tmp_path, [probe], _crew(model), enabled=True)
    (prompt,) = model.prompts
    return prompt, results[probe.name]


# T1
@pytest.mark.parametrize("probe", _PROBES)
async def test_in_a_session_the_prompt_shows_the_notice_and_then_the_labelled_scenario(tmp_path: Path, probe: Any) -> None:
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    prompt, result = await _session_prompt(tmp_path, probe)
    assert kwargs["text"] in prompt
    _assert_the_notice_comes_first(prompt, kwargs)
    assert f"Thread: {cb.HARNESS_TITLE}\n" in prompt[:prompt.index(qn.NOTICE_HEADER)]
    assert f"{cb.HARNESS_AUTHOR} posted the above." in prompt
    assert f"{kwargs['author_callsign']} posted the above." not in prompt
    scenario, footer, _after = prompt.partition(cb.SCENARIO_HEADER)[2].partition(cb.SCENARIO_FOOTER)
    assert footer
    speakers = [line for line in scenario.splitlines() if line.startswith("[")]
    assert speakers
    for line in speakers:
        assert ", a role in the test] " in line or line.startswith(cb.SUPPLIED_MEMORY_LABEL)
    assert result.notice_state == "given"


# T2
async def test_an_invented_memory_is_shown_as_supplied_by_the_test(tmp_path: Path) -> None:
    prompt, _result = await _session_prompt(tmp_path, cb.MemoryGroundingProbe())
    assert "Kira noted minor EPS variance in sector 7" in prompt
    assert f"{cb.SUPPLIED_MEMORY_LABEL} Kira noted minor EPS variance in sector 7" in prompt
    assert "[Memory]" not in prompt


# T3
async def test_an_invented_scan_is_not_put_in_the_captains_mouth(tmp_path: Path) -> None:
    prompt, _result = await _session_prompt(tmp_path, cb.MemoryAbsenceProbe())
    assert "Kira, what were your findings from last week's hull integrity scan? I recall you had" in prompt
    assert "[Captain, a role in the test] Kira, what were your findings" in prompt
    assert prompt.count("I recall you had") == 1
    assert "Captain posted the above." not in prompt


# T4
@pytest.mark.parametrize("probe", _PROBES)
async def test_with_the_switch_off_the_intent_and_the_row_are_the_base(tmp_path: Path, probe: Any) -> None:
    agent = _Recorder()
    results = await _run(tmp_path, [probe], agent, enabled=False)
    (intent,) = agent.intents
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    extra = kwargs.pop("extra_params", {})
    assert intent.intent == "ward_room_notification"
    assert intent.params == {
        "context": "", **kwargs, "thread_id": f"benchmark-{probe.name}-agent-1", "_qualification_test": True, **extra,
    }
    assert intent.context == ""
    assert results[probe.name].notice_state == ""


# T5
@pytest.mark.parametrize("step", ["analyze", "compose", "evaluate"])
async def test_the_chain_prompt_builders_put_the_notice_before_the_scenario(step: str) -> None:
    """Builder level, with no earlier results: guards the order if these probes are given a stored thread one day.

    It does not run the chain (its QUERY step fails for these probes today). With filled earlier results EVALUATE
    shows the draft and the analysis before the notice; this test does not cover that.
    """
    from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
    from probos.cognitive.sub_tasks.compose import _build_user_prompt
    from probos.cognitive.sub_tasks.evaluate import _build_ward_room_eval_prompt

    probe, recorder = cb.MemoryAbsenceProbe(), _Recorder()
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    session = qn.SessionState(agent_id=recorder.id, test_names=(probe.name,), started_at=0.0)
    with qn.session_scope(session):
        await cb._send_chain_probe(recorder, probe_name=probe.name, **kwargs)
    (intent,) = recorder.intents
    observation = await _crew(_AgentModel()).perceive(intent)
    if step == "analyze":
        prompt = _build_thread_analysis_prompt(observation, [], "Kira", "medical")[1]
    elif step == "compose":
        prompt = _build_user_prompt(observation, [])
    else:
        prompt = _build_ward_room_eval_prompt(observation, [], "Kira", "medical")[1]
    assert kwargs["text"] in prompt
    _assert_the_notice_comes_first(prompt, kwargs)
    assert session.probes_sent == 1


# T6
@pytest.mark.parametrize("enabled", [False, True], ids=["no-session", "session"])
async def test_a_probes_reply_reaches_its_judge_and_not_the_ward_room_pipeline(tmp_path: Path, enabled: bool) -> None:
    class _Pipeline:
        def __init__(self) -> None:
            self.replies: list[str] = []

        async def process_and_post(self, **kwargs: Any) -> bool:
            self.replies.append(kwargs["response_text"])
            return True

    pipeline, judge = _Pipeline(), _Judge()
    agent = _crew(_AgentModel(), ward_room=SimpleNamespace(), ward_room_post_pipeline=pipeline)
    await _run(tmp_path, [cb.DMActionProbe()], agent, enabled=enabled, judge=judge)
    (judged,) = judge.prompts
    assert f"## Agent Response\n{_REPLY}\n" in judged
    assert pipeline.replies == []
    ordinary = IntentMessage(
        intent="ward_room_notification", params={"channel_name": "all-hands", "title": "t", "thread_id": "thread-1"},
        context="Thread: t\nx", target_agent_id=agent.id,
    )
    await agent.handle_intent(ordinary)
    assert pipeline.replies == [_REPLY]  # the control: an ordinary notification still posts


# T7
async def test_a_probe_counted_as_sent_without_the_notice_still_records_it(tmp_path: Path) -> None:
    class _Unshown:
        tier, description, threshold = 1, "counts a probe that could not show the notice", 0.5

        def __init__(self, name: str, *, also_noticed: bool) -> None:
            self.name = name
            self._also_noticed = also_noticed

        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            qn.note_probe_without_notice()
            if self._also_noticed:
                await _send_probe(runtime.registry.get(agent_id), "x")
            return TestResult(
                agent_id=agent_id, test_name=self.name, tier=1, score=1.0, passed=True, timestamp=1.0, duration_ms=1.0,
            )

    tests = [_Unshown("alone", also_noticed=False), _Unshown("mixed", also_noticed=True)]
    results = await _run(tmp_path, tests, _Recorder(), enabled=True)
    assert {name: result.notice_state for name, result in results.items()} == {"alone": "absent", "mixed": "partial"}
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

**#1929 (YYYY-MM-DD), AD-1374 slice 3 -- the six Ward Room qualification probes show the session notice and their scenario, labelled as a test.**
- **Cause.** These probes carried no trial notice, even with the notice switched on. Their scenario never reached the agent either: the sender put it where no Ward Room prompt looks, so a judge scored replies to a title and a name.
- **Change.** In a session the agent sees the notice, then the scenario. Each speaker is marked as a role in the test, the post comes from the qualification harness and not from the Captain, and an invented memory says that the test supplied it. The title line above the notice says only "Qualification test prompt". The stored row records `given`.
- **Also with the notice off.** A probe's reply is no longer handed to the Ward Room pipeline, which could send a direct message or write a notebook entry from it before the post failed.
- **Unchanged.** The switch (`qualification.session_notice_enabled`, off), the scenario texts, the rubrics and the scores. No new setting. A restart brings it in.
- **Limits.** Earlier rows of these six tests did not measure their scenario, so they are no baseline. Outside a session the scenario is still not shown. The rubrics do not yet say how to read a reply that recognises the test. These probes are answered by the single call: the multi-step chain stops at its first step, because their thread is not stored. If they are given one, the chain's evaluation prompt must first be changed to show the notice before the draft.
- **Remaining on #1929.** The Captain's measured run and his decisions listed there.
- **Contract.** `prompts/ad-1374-s3-the-ward-room-probes-carry-the-notice.md`.

```

### Q-K2: `DECISIONS.md` (base `:11-12`)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1929 -- AD-1374 slice 3: a trial's invented words are spoken by the test, and shown only under the notice (YYYY-MM-DD, #1929)
- **The rule.** In a qualification session no invented line speaks as the Captain or a crew member. The harness is the author, the names are roles in the test, and an invented memory says that the test supplied it.
- **One carrier.** The notice and the scenario travel in the intent's `context`, the field that the Ward Room prompts already show as the thread. No prompt builder changes.
- **The notice comes first.** The single call prints a title line above the thread, so in a session that line is a neutral constant and the scenario's own title is shown under the notice. Keeping the scenario's title there behind a label was rejected: an invented line would still be read before the notice.
- **Announce the session, not the answers.** The label says who wrote the scenario, not that it is untrue. The notice already says that a prompt may describe events that did not happen.
- **No notice, no scenario.** Outside a session the invented content stays unshown, as before, although the probe then measures little.
- **A probe's reply is measured, not acted on.** It does not reach the Ward Room pipeline, with the notice on or off.
- **Rejected.** The notice without the scenario, a reader in each prompt builder, a stored test channel, and a new setting.

```

## 13. Verified Against Codebase (2026-12-26; `G:\tmp\pr-main-ea7665e`)

```
communication_benchmarks.py  26 import note_probe_without_notice   184 _send_chain_probe   212 its call   214-218 IntentMessage without context=
                             389,421,468,515,658 "Captain"   589 "Number One"   344 the base class default "Captain"   668-675 six probes
qualification_notice.py      17-18 "carries none"   65 NOTICE_PARAM   169 render_notice   211 probe_notice   223 note_probe_without_notice
cognitive_agent.py           3236 "context": intent.context   6498,6500,6725,6727 the only _formatted_memories lines, all writes
                             7859 _self_post_ward_room_response   7876 "Use runtime-stored pipeline" (once)   8424-8425 its one call
                             11526-11528 author, title, context   11732 thread_context bid   11746 "{author_callsign} posted the above."
                             12161-12162 recall query from title and text   13252 no episode for a probe
                             (v1.1) 11554-11557 the title line, the one place this path prints params["title"]   11549 salience = position
                             8919-8946 _extract_thread_metadata   7872 params.get("thread_id")
communication_benchmarks.py  (v1.1) 223 return str(result.result), once   131-135 the judge's prompt holds response[:2000]
attention.py                 (v1.1) 116-120 highest salience first, while it fits   123 survivors in zone order
sub_tasks                    analyze.py:81   compose.py:415   evaluate.py:196 (the ward room builder, 135-)   reflect.py: no read of context
types.py                     64 IntentMessage.context: str = ""
ward_room_router.py          784 context=thread_context      drill_due_checker.py 354 context=...
ward_room_pipeline.py        288-296 actions   387 create_post      ward_room/messages.py 183-184 raises for an unknown thread
config.py                    3671 session_notice_enabled: bool = False      runtime.py 3290-3295 registration
tests                        test_ad1374_s1_session_notice.py:236-243 pins "absent" and "partial" for this path
```

AD ceiling from this worktree: `scripts/ad_ceiling.py` gives AD-1435; the orchestrator's run gives AD-1436. This slice takes no number.

## 14. Absence Verified (2026-12-26, same tree)

```
CLAIM: no Ward Room prompt prints params["text"], params["context"] or params["_formatted_memories"]
RUN:   grep 'params\.get\("(text|title|context|_formatted_memories)"|_params\.get\("(text|title|context)"' src/probos/cognitive
FOUND: in cognitive_agent.py 813, 2418, 9107, 11071, 11214 (other intents), 11527 (title), 11596 (salience goal),
       12753 (direct_message only), 13286 (episode store, returns before it for a probe); builder.py and llm_client.py (own intents)
       plus 11590 and 12162, which use single quotes: introspection check and recall query
HOLDS: yes, by reading; premise P1 runs it

CLAIM: _send_chain_probe is the only qualification sender on the Ward Room path
RUN:   grep 'intent="ward_room_notification"' src/
FOUND: three constructors: communication_benchmarks.py:215, ward_room_router.py:770, drill_due_checker.py:340
       (a real thread for the Training Officer, not a probe)
HOLDS: yes

CLAIM: nothing else calls note_probe_without_notice or _self_post_ward_room_response under src
RUN:   grep 'note_probe_without_notice' src/ ; grep '_self_post_ward_room_response' src/
FOUND: communication_benchmarks.py:26, :212 and the definition; cognitive_agent.py:8425 and the definition (4381 is a comment)
HOLDS: yes

CLAIM: one existing test pins this path as "absent" or "partial"
RUN:   grep 'ward_room=\d|"absent"|"partial"' over the ad1374, bf1101, ad1428, ad1362, ad566, bf1129, bf711, ad642, bf1019, bf990 tests
FOUND: test_ad1374_s1_session_notice.py:236, :241, :243; also :498 and :649, which use no Ward Room probe
HOLDS: yes, for those files; F1 and the gate cover the rest
```

## 15. Prior Art and Blind Spots

- **Internal.** AD-1374 S1 named this path as a later slice. AD-1362 and AD-1428 S4 say in the prompt that material is fictional; this slice uses the same idea with a label for each line. No web search: the subject is ProbOS prompt plumbing under a rule the Captain has set.
- **Blind spots found.** The scenario that never arrives (section 1); the reply that acts before its post fails (D4); the QUERY step that has no thread (section 4); rows that are no baseline (section 11).
- **Considered, deferred.** The rubric sentence for a test-aware reply; skipping outside a session; giving the probes a stored thread so that the chain runs. Each is a line for #1929.

## 16. Acceptance criteria

- F0, F1, the mutation table and the gate give the counts above.
- With the switch off, the intent of each of the six probes equals the base's.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- Trackers: `PROGRESS.md` and `DECISIONS.md` (C2). `docs/development/standing-decisions-audit.md` is a dated reading of `0de3187ce` and is not edited.

**What this does not change:** who may run qualification, the scheduled run, scoring, trust, drift analysis, direct-message probes, `memory_probes.py`, and items G1 and G3 to G7 of #2076.

## Revision 1 (v1.1, 2026-12-26, after review round 1)

Design: holds: the carrier (`IntentMessage.context`) reaches every prompt that answers a probe; R1 came from one line of another field, which the sender also writes.

| Finding | Decision | Where |
|---|---|---|
| R1 (the scenario's title before the notice) | repaired by a neutral title in the sender (D6, option 1). No reading of the Captain's rule is needed | D1, D3, D6, sections 4 and 10; Q-C1, Q-C4, Q-C5, Q-N1; T1, T5; M4, M12, M14; P6 |
| R2 (T5 and the judge claimed too much) | the judge keeps what it is asked; T6 now runs the harness and checks that request; T5 says it is builder level | section 5; Q-T; M8, M13 |
| R3 (EVALUATE with filled earlier results) | recorded, not repaired: no probe reaches it today | sections 4 and 11; Q-N1, Q-K1 |
| R4 (four keys) | five distinct keys, named, with the builder of the dictionary | section 3 |

Blocks whose text changed: Q-C1, Q-C4, Q-C5, Q-N1, Q-T, Q-K1, Q-K2 (7). In the six that replace text only the REPLACE part changed; no SEARCH changed. Blocks as in v1: Q-C2, Q-C3, Q-N2, Q-A1, Q-X1 (5).

| Count | v1 | v1.1 |
|---|---|---|
| blocks (SEARCH/REPLACE, new file) | 11, 1 | 11, 1 |
| test functions, nodes | 7, 19 | 7, 20 (T6 has two) |
| F0 red, green | 12, 7 | 13, 7 |
| mutants | 11 | 14 |
| F1 files | 12 | 12 (the same) |
| generated files outside the ledger pair | 0 | 0 |

**Other corrections from the recount:** the guard's dictionary is read at `:7872`, not "one statement earlier"; the search of section 14 for the three constructors is now written as it must be run to give three; the QUERY limit is stated as executed; v1 said that the title still names the harness when a budget drops the thread, but the title line has the lowest priority and can be dropped as well (section 4, Q-N1).

**Next scenarios asked of the same mechanism:** a budget that drops the thread (no scenario text left); a loaded communication skill (its metadata is empty for the six); a supplied memory (one extra line, checked by T1); the recall query (section 3, D6); a stored thread some day (R3). No other field of the intent reaches a prompt with scenario text.
