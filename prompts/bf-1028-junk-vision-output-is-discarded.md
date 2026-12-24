# BF-1028 slice 1 (#1963): junk vision-model output is discarded, not stored or shown as sight

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (v2, after review round 1). F1: the check judged the whole reply, but an observation keeps only its first 400 characters, which could be junk by themselves; decision: both texts are judged (D10). F2: the text about a failed call was wrong; it now says two WARNING lines and no charge (D3, D9, section 8).
**Status:** v2, ready to build. What was executed is stated once, at the end of section 14. **Owning issue:** #1963 (BF-1028), which stays open after this slice. The authored part of each commit body ends with `Refs #1963.`; only the repository's standing attribution trailer follows it.
**Base:** main `01641c2da` (the merge of #2247). Every SEARCH anchors on text. The `base :N` line numbers in section 9 are a reading aid.
**Number:** BF-1028, existing. This is slice 1 of #1963: part 1 of the issue, "Reject degenerate descriptions". No new BF or AD.
**Decision:** one pure check on the model's text in `VisionConsumer._process` (consult `nextitem4`, 2026-12-24 02:59Z).
**Kind:** one item, three commits (contract, change, trackers): one review, one gate, one PR. No flake-record commit.
**Size:** product `perception/consumer.py` and `perception/supervisor.py`; one new test file. No existing test changes. Blocks, nodes, mutants and paths are counted once, at the end of section 13.
**Text:** all new text is ASCII. No added line of the product, test, tracker, commit or PR text holds the three banned stems (`fix`, `clos`, `resolv`); tracker and commit text hold none of the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**Captain's standing rules (2026-12-22), for every Builder, orchestrator and reviewer command in this item:**
1. Never pipe long inline Python through PowerShell: a script is a `.py` file in the scratch folder, run as a file.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded until it gets through. Defender settings and exclusions are never changed.

## 1. Problem

On 2026-11-29 the local vision model (`qwen2.5vl:3b`) answered `!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!` for about a minute. ProbOS stored eight of those answers as things Ezri had seen, and the preview showed them as descriptions (#1963).

- **The path.** `_describe` returns `(response.content or "").strip()` (`src/probos/perception/consumer.py:1170`). The only check on it is `if not description` (`:779`). Any other text becomes a `VisionObservation` (`:797`) and reaches:
  - the shared meeting observation (`:812`), which a group round hands to participants who are no observers (`routers/thread_fanout.py:507-520`);
  - every observer's working memory and, through it, the database on disk (`:829-831`);
  - an episode (`:842`), so it can be recalled later;
  - the proactive observer (`:854-870`), which may send the agent a DM about it.
- **One path for every description.** Ambient frames arrive through `_handle` (`:636`), also from the aggregator. A forced describe builds a synthetic intent and calls the same `_process` with `force=True` (`:1017-1032`). `_describe` has no other caller (A2), so one check after it covers all.
- **The supervisor keeps the junk frame as its baseline.** `admit` stores the frame's hash and the time before the model is asked (`supervisor.py:118-120`, also `:83-84`, `:95-96`). So after a bad answer an unchanged scene is `low_novelty` and is not described again until the baseline ages out: 15 s when engaged, 30 s by the configured default, 120 s in ambient mode, and never in dormant mode (`mode_controller.py:56-70`). On the base this went unnoticed because the junk stood in for a description. With a discard alone, the agent would stay blind for that long after the model had recovered.
- **An empty reply has the same effect today** and is visible only as an INFO line.
- **Two texts are kept from one reply.** The observation holds `description[:400]` (`:800`), and a forced caller gets that text (`:1073`). The episode holds the whole reply (`:843`, `:1304`). A reply can pass as a whole while its first 400 characters are only exclamation marks (review round 1, F1), so a check on one of the two leaves the other unjudged.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | What is junk | **`is_usable_description(text)`, a pure function in `consumer.py`.** White space aside, a text is not usable when it holds no letter of any script (`str.isalpha`), or when it has four or more characters and at least four in five are the same one. |
| D2 | Why these numbers | **"No letter" is the issue's case; the share catches the same failure in letters** (`GGGG...`, reported for another model under Ollama, section 16). Four in five leaves alone real sentences that carry a long run ("A sign that reads AAAA...", 62 percent). The minimum of four keeps one-character answers in scripts that need no more. |
| D3 | An empty reply | **The same branch.** The issue lists it with the others, and the agent's position is the same: nothing was seen. That includes a call that failed: `_describe` logs its own WARNING and answers "", and the discard then logs one additional WARNING. |
| D4 | What a discard leaves out | **Everything after the check:** no shared observation, working-memory row, episode or DM, and no identity check. The session's "first observation" is also not used up, so the first real description still introduces the scene. |
| D5 | What it shows | **A decision `unusable_description` in `recent_decisions`** (after the frame's own admission entry, as `busy` is today), **a count since start, `unusable_descriptions`, in `get_budget_snapshot()`** (so also in `GET /api/perception/budget`), **and one WARNING** with the frame's short hash, the reply's length and the count, never its text. |
| D6 | The novelty baseline | **An admitted frame whose description is discarded is no baseline: `VisionSupervisor.forget_baseline()`.** The minimum interval keeps running. So the next frame after the interval is described, also when the scene has not changed. |
| D7 | A forced frame | **Leaves the baseline alone.** The supervisor never admitted it, so its baseline is still the last ambient frame it let through. |
| D8 | Strategies | **The three that hold a baseline (`ahash`, `motion`, `scene_change`) get the method; `never` and `always` hold none.** The wrapper asks with `getattr`, because `SupervisorStrategy` is a pluggable protocol with one required method, and test strategies implement only that. |
| D9 | Single flight and call count | **Unchanged.** The describe lock is released before the check. A call that returned was charged by `_describe`, whatever it answered; a call that failed is not charged, as on the base (`consumer.py:1162-1176`). |
| D10 | Which text is judged | **Both texts that are kept: the whole reply (the episode's) and its first 400 characters (the observation's, so also the forced caller's).** If either is not usable, the reply is discarded. The 400 characters are taken once, as `shown`, and that same value is stored. |

**The options for D10, ranked.** None changes an authority, a default or a wire format.

| Rank | Option | Junk in the first 400 characters, words later | Words first, then a long run of junk | A usable reply over 400 characters | Why this rank |
|---|---|---|---|---|---|
| 1, chosen | Judge the whole reply and `shown` | discarded | discarded once the run is four fifths of the whole, as in v1 | as before | every kept text was judged as it is kept; no usable description changes; one more call of a pure function |
| 2 | Judge `shown` only | discarded | kept: 400 usable characters in the observation, but the mostly-junk whole in the episode | as before | leaves the episode unjudged, the same gap in the other place |
| 3 | Cut the reply to 400 characters first, then judge and use only that | discarded | kept, cut | the episode loses its end | one text everywhere, but it shortens long-term memory: the `vision` tier may answer up to 80 words in 220 tokens, which can pass 400 characters |
| 4 | Judge inside `VisionObservation` | discarded | as rank 2 | as before | the loader builds the same class from stored rows, and the episode is not one; it would need an error path in both |

What each consumer gets under the chosen option: working memory (RAM and disk), the shared observation, `GET /recent`, the prompt block and the forced caller all read the observation, so they get a judged `shown`; the episode gets the judged whole reply; the proactive observer reads only the novelty and sends the agent to its working memory. D1's rule needs no other numbers for 400 characters: it is a share, so length does not move it, and in ordinary prose no character comes near four in five.

**The options for D6, ranked.** None adds a setting.

| Rank | Option | After a bad answer | Cost while the model stays bad | Why this rank |
|---|---|---|---|---|
| 1, chosen | Forget the baseline, keep the interval | described at the next interval (2, 5 or 10 s) | one call per interval, as for a moving scene; the session cap of AD-733c-6 still counts each call that returns | the scene comes back as soon as the model does; uses the branch each strategy already has for a missing baseline |
| 2 | Put the previous baseline back | the same after a `novel` admission, but not after a `baseline_refresh` of an unchanged scene | less | leaves the commonest case of a call, a person sitting still, unseen for another window |
| 3 | Leave the baseline | nothing for 15 to 120 s, or never in dormant mode | least | trades junk for blindness |

**Accepted effect of D6.** The next description carries novelty 1.0, the value for "nothing to compare with". A `baseline_refresh` gives an unchanged scene the same 1.0 every window today, so this brings such a frame forward and adds no new kind. The observer's limits (three per session, 30 s apart) stay.

**The Captain's constraint** (his comment on #1963: keep the "don't narrate every reply" tuning of AD-1031 and AD-1060) is about how prominent a stored scene is in a prompt. This slice changes neither the bid, nor the taper, nor a threshold; it only keeps junk from being stored.

Heavier designs rejected, one line each:
- **"Far shorter than the floor" (the issue's fourth criterion):** it would drop true short answers such as "A mug.".
- **A compression-ratio or repeated-phrase test:** no such answer was seen here, and it can reject real text; it can join D1's function later.
- **A vision-health alert and a model reload:** a separate feature; reloading the Captain's Ollama model is his call. It stays on #1963.
- **A second model call on the spot:** the model answered junk for a minute; the next interval is the retry.
- **Cleaning rows and episodes already stored:** deleting memory is the Captain's call (section 11).
- **A new setting or event:** nothing would read it.
- **The check inside `_describe`:** the baseline, the decision and the novelty belong to `_process`.

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token. Every pytest run from the build worktree root first sets `$env:PYTHONPATH = (Resolve-Path .\src).Path` and uses `d:/ProbOS/.venv/Scripts/python.exe` (`PY` below).

0. **C0, the contract.** Subject: `Build prompt for discarding junk vision-model output (#1963)`. Path: this file.
1. **C1, the change.** Create Q-14's file first and run it on the unchanged product (the red-before run, the command of section 6): 36 nodes fail and 4 pass (section 5). Then apply Q-1 to Q-13, stage, and run F1 (section 7). Subject: `Junk vision-model output is discarded, not stored as sight (#1963)`. Paths: `src/probos/perception/consumer.py`, `src/probos/perception/supervisor.py`, `tests/test_bf1028_junk_vision_output_is_discarded.py`.
2. **Mutants (section 6)** in a detached scratch worktree of C1 at `G:\probos-scratch\bf-1028\mut`, removed afterwards.
3. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date); `PY scripts/gen_ad_ledger.py`, then `--check`; run F2. Subject: `Trackers: junk vision-model output is discarded (#1963)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. Diff Reviewer (section 8), the gate (section 7), the PR (section 10).

**May not:** edit `wm_store.py`, `working_memory.py`, `observer.py`, `mode_controller.py`, `routers/`, any configuration file, an existing test, or any file under `ui/` (the other lane's); add a dependency.

**Hard stops (to the Architect):**
- A SEARCH does not match exactly once.
- The red-before run gives anything but 36 failed and 4 passed.
- A mutant cell differs from section 6, or a focused test is red.
- An existing test needs a change.
- "Access is denied (os error 5)" before a command starts (standing rule 2).

## 4. Captain boundary and licence posture

- **Captain boundary.** Inside the Delegated AD Execution envelope: a bad model answer is no longer recorded. No authority, approval rule, default, flag, setting, schema or stored row changes. `GET /api/perception/budget` gains one key and `GET /api/perception/recent` one reason word.
- **It would need the Captain** only if someone wants to delete stored junk, reload his model automatically, or make the scene more prominent in prompts (slice 2, within the limits of his comment).
- **License posture.** No new dependency; no change to `pyproject.toml` or `uv.lock`. Nothing crosses the OSS/commercial boundary.

## 5. Tests

New file `tests/test_bf1028_junk_vision_output_is_discarded.py` (Q-14). The consumer, supervisor, observer, working memory and attachment store are real; the model's reply, the intent bus and the episode store are stand-ins, from `tests/test_ad733a_vision_consumer.py`. T9 uses the real `OpenAICompatibleClient` over an in-memory transport. Nothing in the file depends on the operating system or on waiting.

| Id | Node(s) | Claim | On the base |
|---|---|---|---|
| T1 (20) | `test_what_counts_as_a_description[...]` | D1: nine texts are usable (`short`, `one-character`, `another-script`, `three-alike`, `a-long-a`, `a-run-among-words`, `words-then-a-run`, `digits-and-a-word`, `under-the-share`), eleven are not (`the-issues`, `empty`, `white-space`, `digits`, `punctuation`, `emoji`, `one-letter-repeated`, `spaced-out`, `a-letter-then-marks`, `four-alike`, `at-the-share`) | 20 fail |
| T2 (10) | `test_junk_is_neither_stored_nor_shared_and_is_reported[...]`: `ambient-` and `forced-`, each with `marks`, `letters`, `empty`, `junk-then-words`, `words-then-junk` | D3 to D5: no shared observation, row, episode or DM; a forced caller gets `None`; one decision, one count, one BF-1028 WARNING with the whole reply's length and without its text. D10: `junk-then-words` (579 characters) is usable as a whole but not in its first 400; `words-then-junk` (979) is usable in its first 400 but not as a whole | 10 fail |
| T3 (1) | `test_a_description_is_stored_and_shared_as_before` | the control: "A mug." gives one row, one shared observation, one episode, one DM | 1 passes |
| T4 (3) | `test_an_unchanged_scene_is_described_again_after_junk[ahash]`, `[motion]`, `[scene_change]` | D6: junk, then the same frame described, then the same frame held back as `low_novelty`; the first real description introduces the scene | 3 fail |
| T5 (1) | `test_a_discard_does_not_shorten_the_interval` | D6: within the minimum interval the next frame is `throttled` and the model is not asked | 1 passes |
| T6 (1) | `test_junk_from_a_forced_frame_leaves_the_baseline` | D7 | 1 passes |
| T7 (1) | `test_a_strategy_without_a_baseline_goes_on` | D8: with `always`, junk raises nothing and the next frame is described | 1 fails |
| T8 (1) | `test_the_routes_show_the_failure_and_no_text` | `/recent` lists no observation and the decision; `/budget` gives the count | 1 fails |
| T9 (1) | `test_junk_through_the_real_client` | the issue's string in a real HTTP reply is discarded; the next reply is stored | 1 fails |
| T10 (1) | `test_a_long_description_is_kept_as_before` | the control for D10: a usable reply of 503 characters gives the forced caller, the row and the shared observation its first 400, and the episode all of it | 1 passes |

On the base the new file gives 36 failed and 4 passed. No existing test pins today's behaviour for a text that would now be discarded (A1).

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each is a literal replacement that must match exactly once (the script asserts the count before writing). In the table, `\n` in Old or New is a line break. One command for every row and for the red-before run, with the scratch tree's own `PYTHONPATH`:

`PY -m pytest tests/test_bf1028_junk_vision_output_is_discarded.py -q -n 0`

It collects 40 nodes. The count is pytest's number of failed nodes.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 no check at all | `perception/consumer.py` | `if not (is_usable_description(description) and is_usable_description(shown)):` | `if False:` | T2 (10), T4 (3), T7, T8, T9: 16 |
| M2 the defect: only an empty reply is refused | same | `if not (is_usable_description(description) and is_usable_description(shown)):` | `if not description:` | T2 all but `empty` (8), T4 (3), T7, T8, T9: 14 |
| M3 short true answers are dropped | same | `return len(marks) < 4 or 5 * most < 4 * len(marks)` | `return len(marks) >= 10 and 5 * most < 4 * len(marks)` | T1 short, one-character, another-script, three-alike, digits-and-a-word; T3, T4 (3), T6, T7, T9: 12 |
| M4 no minimum length | same | `return len(marks) < 4 or 5 * most` | `return 5 * most` | T1 one-character, three-alike: 2 |
| M5 a repeated letter passes | same | `return len(marks) < 4 or 5 * most < 4 * len(marks)` | `return True` | T1 one-letter-repeated, spaced-out, a-letter-then-marks, four-alike, at-the-share; T2 letters (2) and words-then-junk (2): 9 |
| M6 half is enough | same | `5 * most < 4 * len(marks)` | `2 * most < len(marks)` | T1 a-run-among-words, words-then-a-run, under-the-share: 3 |
| M7 the share is exclusive | same | `5 * most < 4 * len(marks)` | `5 * most <= 4 * len(marks)` | T1 at-the-share: 1 |
| M8 text without letters passes | same | `if not any(char.isalpha() for char in marks):` | `if not marks:` | T1 digits, punctuation, emoji: 3 |
| M9 only ASCII letters count | same | `any(char.isalpha() for char in marks)` | `any(char.isascii() and char.isalpha() for char in marks)` | T1 one-character, another-script: 2 |
| M10 white space counts | same | `for char in text if not char.isspace()]` | `for char in text]` | T1 spaced-out: 1 |
| M11 not counted | same | `self._unusable_descriptions += 1` | `self._unusable_descriptions += 0` | T2 (10), T8: 11 |
| M12 no decision | same | `self._recent_decisions.append((time.time(), "unusable_description", sha[:8], novelty_score))` | `pass` | T2 (10), T8: 11 |
| M13 logged quietly | same | `logger.warning(\n                "BF-1028: ` | `logger.debug(\n                "BF-1028: ` | T2 (10): 10 |
| M14 the log carries the text | same | `sha[:8], len(description), self._unusable_descriptions,` | `sha[:8], description, self._unusable_descriptions,` | T2 (10): 10 |
| M15 the junk frame stays the baseline | same | `if not is_forced:` | `if False:` | T4 (3), T9: 4 |
| M16 a forced frame clears the baseline | same | `if not is_forced:` | `if True:` | T6: 1 |
| M17 the count is not shown | same | `"unusable_descriptions": self._unusable_descriptions,` | `"unusable_descriptions": 0,` | T2 (10), T8: 11 |
| M18 `ahash` keeps its baseline | `perception/supervisor.py` | `self._last_hash = None` | `pass` | T4 ahash, T9: 2 |
| M19 `motion` keeps its baseline | same | `self._last_pixels = None` | `pass` | T4 motion: 1 |
| M20 `scene_change` keeps its baseline | same | `self._last_hist = None` | `pass` | T4 scene_change: 1 |
| M21 the interval is forgotten too | same | `self._last_hash = None` | `self._last_hash = None\n        self._last_allow_at = 0.0` | T5: 1 |
| M22 every strategy must have a baseline | same | `if callable(forget):` | `if True:` | T7: 1 |
| M23 only the whole reply is judged (v1) | `perception/consumer.py` | `is_usable_description(description) and is_usable_description(shown)` | `is_usable_description(description)` | T2 junk-then-words (2): 2 |
| M24 only the stored text is judged | same | `is_usable_description(description) and is_usable_description(shown)` | `is_usable_description(shown)` | T2 words-then-junk (2): 2 |
| M25 the observation keeps the whole reply | same | `description=shown,` | `description=description,` | T10: 1 |
| M26 the episode is cut too | same | `sha, description, novelty_score, session_id,` | `sha, shown, novelty_score, session_id,` | T10: 1 |
| M27 the log gives the stored length | same | `sha[:8], len(description), self._unusable_descriptions,` | `sha[:8], len(shown), self._unusable_descriptions,` | T2 junk-then-words (2), words-then-junk (2): 4 |
| M28 another length is kept | same | `shown = description[:400]` | `shown = description[:200]` | T10: 1 |
| N1 no-op control | `perception/consumer.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 no-op control | `perception/supervisor.py` | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**Campaign of record:** one run of the whole table on C1. Record the C1 tree id, the sha256 of the two product files and the test file, and the results. A Builder whose files match does not repeat it; if one product file differs later, rerun that file's rows, and if the test file differs, all of them.

**What the longer replies do under the rule mutants, by reading.** `junk-then-words`: whole, 400 of 535 marks (2000 < 2140, usable); first 400, no letter. `words-then-junk`: whole, 800 of 935 marks (4000 against 3740, not usable, and with white space counted 4000 against 3916, still not); first 400, 221 of 356 (1105 < 1424, usable). So M3, M4 and M6 to M10 leave T2 green, and M5 alone lets `words-then-junk` through.

**Executed:** see the last paragraph of section 14.

## 7. Focused commands, gate

One process at a time on a quiet host. If one command passes 10 minutes, split it by file.

- **F1 (C1, staged):** `PY -m pytest tests/test_bf1028_junk_vision_output_is_discarded.py tests/test_ad733a_vision_consumer.py tests/test_ad733b_proactive_observer.py tests/test_ad733c1_force_describe.py tests/test_ad733c2_mode_controller.py tests/test_ad733c6_engaged_budget_enforcement.py tests/test_ad733_frame_endpoint.py tests/test_ad741_integration.py tests/test_ad742a_vision_fast_tier.py tests/test_ad742b_face_embedding_identity.py tests/test_ad742c_per_agent_camera.py tests/test_ad742d_pluggable_supervisor.py tests/test_ad742e_vision_budget.py tests/test_ad742f_wm_persistence.py tests/test_ad746a_force_describe_mirror.py tests/test_ad746_source_binding.py tests/test_ad746_vision_aggregator.py tests/test_ad978_group_perception.py tests/test_ad1031_camera_bid.py tests/test_ad1360_s2b_entry_chains.py tests/test_bf617_shared_meeting_vision.py tests/test_bf620_shared_meeting_vision_restart.py tests/test_bf624_stale_meeting_vision_refresh.py tests/test_bf632_dm_recall_query.py tests/test_bf666_force_describe_cache_expiry.py tests/test_bf813_denial_consumers.py tests/test_bf869_fused_frame_refs.py tests/test_bf932_s1_scene_refresh_background.py tests/test_bf1008_c1_residual_repairs.py tests/test_bf1086_shared_frame_bindings.py tests/test_dm_camera_hook_deadline.py tests/test_wave171_acceptance.py tests/test_bf925_guard_names.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py -q -n 0`. The new file passes whole. The existing tests of the "don't narrate" tuning are among these: `test_ad1031_camera_bid.py` and the taper tests of `test_ad733a_vision_consumer.py`.
- **F2 (C2):** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`.
- `git diff --check` before each commit.
- **After the merge and a restart:** nothing to stage on purpose; the model's failure cannot be ordered. If `unusable_descriptions` in `GET /api/perception/budget` is ever above 0, the WARNING lines say when: record that on #1963, where the health alert is still to be decided.

**Gate (main session):** one full canonical broad gate over all three commits, `PY scripts/run_test_gate.py --label bf-1028 --receipt logs/gates/bf-1028.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate. **Selected gate status** reads "not in effect" (`.github/agents/orchestrator.agent.md:181`); **Broad-gate currency** applies (`:176`).

## 8. Review brief (GPT Diff Reviewer, round 2)

"Item #1963 (BF-1028), slice 1, round 2: the repair of round 1's two findings, in the candidate of three commits. F1: the whole reply and its first 400 characters are now both judged, and the judged 400 characters are what the observation stores (contract D10). F2: the text about a failed call now says what the code does; the code there is as it was. The delta against round 1 is Q-10 (a comment), Q-11, Q-12, the test file, one sentence or two in each tracker entry and the PR paragraph. Verify (a), (b), (c) and (i) on it, and any other property the delta can reach. The vision model sometimes answers with junk such as a row of exclamation marks, and ProbOS stored it as something the crew had seen. A pure function, `is_usable_description`, now judges in `VisionConsumer._process` each text that is kept from a reply; if either is unusable the reply is discarded, counted, logged and listed as a decision, and the supervisor forgets the frame as its baseline. For each finding give severity, reach (ordinary or injected-only), whether it is a regression, and a size tag where it applies. Verify these properties. (a) Every text kept from a reply, ambient or forced, was judged in the form in which it is kept, before any consumer sees it: the first 400 characters in the observation (working memory, the shared frame, `/recent`, the forced return) and the whole reply in the episode; find any path that does not. (b) After a discard, whichever of the two texts caused it, there is no shared observation, no working-memory row in RAM or on disk, no episode and no proactive DM; the session's identity check and first-observation introduction are still due; a forced caller gets `None`. (c) The rule keeps short true answers, text in any script and sentences that hold a long run, and refuses text without letters and text that is almost all one character; the docstring says what the code does. (d) A usable description is stored, shared and announced exactly as before, also one over 400 characters: the observation has its first 400, the episode all of it. (e) After a discarded ambient frame the next frame past the minimum interval is described, also when the scene is unchanged, with each strategy that holds a baseline; the interval itself is not shortened; a discarded forced frame leaves the baseline alone; a strategy with only `evaluate` still works. (f) The describe lock and the call budget behave as before, and a model that stays bad costs at most one ambient call per interval. (g) The WARNING and the decision carry no text from the model. (h) `recent_decisions` keeps its shape, and no reader of it or of the budget snapshot breaks on the new word or key (contract A3). (i) The tracker entries and the PR paragraph claim no more than the diff does, say that the issue stays open, and carry the commit date. Accepted effects to check, intended: the description after a discard carries novelty 1.0, as after a baseline refresh; an empty reply and a failed call take the same branch, so a failed call logs one additional WARNING after the one `_describe` already logs (two lines), counts in `unusable_descriptions`, is not charged to the call budget (`_describe` charges a call only when it returns, as before) and is retried at the interval; a reply that mixes junk and words is kept with its words while no character has four fifths of either judged text, so a shorter excerpt taken from it later (episode recall shows 200 characters) can be mostly junk; junk stored before this change stays. Consumers: `_force_describe_owned`, `routers/perception.py` (`/recent`, `/budget`), `routers/thread_fanout.py`, `routers/agents.py`, `ProactiveVisionObserver`, the preview panel in `ui/`. Out of scope: slice 2 (the scene in a call, the agentic path, the prompt budget), the health alert and model reload, any file under `ui/`. Standing rules for any command you run: never pipe long inline Python through PowerShell (save a .py file and run it); a command that fails with 'Access is denied (os error 5)' before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed."

**Consumers that must accept it:** `_force_describe_owned` (already returns `None` when `_process` gives none, `consumer.py:1068-1072`); `GET /recent` and the preview panel (a reason it does not know counts as a drop and is shown by name); `VisionBudgetBadge.tsx` (reads named keys only).

## 9. Implementation

### Q-1: `src/probos/perception/supervisor.py` (base `:33-34`, the protocol's docstring)

SEARCH:
```python
class SupervisorStrategy(Protocol):
```
REPLACE:
```python
class SupervisorStrategy(Protocol):
    # BF-1028: a strategy that compares frames with a baseline also has ``forget_baseline()``
    # (``VisionSupervisor.forget_baseline``). It is optional: one without a baseline needs only ``evaluate``.
```

### Q-2: `src/probos/perception/supervisor.py` (base `:70`, `PerceptualHashStrategy`)

SEARCH:
```python
    def evaluate(self, frame_bytes: bytes, *, now: float) -> SupervisorDecision:
        # Tier-2: if hash computation fails (corrupt JPEG, PIL not available),
```
REPLACE:
```python
    def forget_baseline(self) -> None:
        """BF-1028: compare the next frame with nothing; the minimum interval keeps running."""
        self._last_hash = None

    def evaluate(self, frame_bytes: bytes, *, now: float) -> SupervisorDecision:
        # Tier-2: if hash computation fails (corrupt JPEG, PIL not available),
```

### Q-3: `src/probos/perception/supervisor.py` (base `:172`, `MotionStrategy`)

SEARCH:
```python
    def _extract(self, frame_bytes: bytes) -> bytes | None:
```
REPLACE:
```python
    def forget_baseline(self) -> None:
        """BF-1028: compare the next frame with nothing; the minimum interval keeps running."""
        self._last_pixels = None

    def _extract(self, frame_bytes: bytes) -> bytes | None:
```

### Q-4: `src/probos/perception/supervisor.py` (base `:240`, `SceneChangeStrategy`)

SEARCH:
```python
    def _hist(self, frame_bytes: bytes) -> tuple[int, ...] | None:
```
REPLACE:
```python
    def forget_baseline(self) -> None:
        """BF-1028: compare the next frame with nothing; the minimum interval keeps running."""
        self._last_hist = None

    def _hist(self, frame_bytes: bytes) -> tuple[int, ...] | None:
```

### Q-5: `src/probos/perception/supervisor.py` (base `:388`, `VisionSupervisor`)

SEARCH:
```python
        return self._strategy.evaluate(frame_bytes, now=time.monotonic())
```
REPLACE:
```python
        return self._strategy.evaluate(frame_bytes, now=time.monotonic())

    def forget_baseline(self) -> None:
        """BF-1028 (#1963): the last admitted frame got no usable description, so it is no baseline.

        Without this an unchanged scene would count as already described until the baseline ages out. The minimum
        interval between model calls still holds. A strategy that keeps no baseline has nothing to forget.
        """
        forget = getattr(self._strategy, "forget_baseline", None)
        if callable(forget):
            forget()
```

### Q-6: `src/probos/perception/consumer.py` (base `:24`, the import)

SEARCH:
```python
from collections.abc import Collection
```
REPLACE:
```python
from collections import Counter
from collections.abc import Collection
```

### Q-7: `src/probos/perception/consumer.py` (base `:108`, the rule goes above this class)

SEARCH:
```python
class _ForceDescribeProgress:
```
REPLACE:
```python
def is_usable_description(text: str) -> bool:
    """BF-1028 (#1963): can ``text``, a vision model's reply, be a description at all?

    No, when it holds no letter of any script (nothing, digits, punctuation, emoji), or when it has four or more
    characters and at least four in five are the same one. White space does not count. A short answer ("A mug.") and
    a sentence with a long run in it are usable. Only the form is judged, not whether the text is true. Pure.
    """
    marks = [char for char in text if not char.isspace()]
    if not any(char.isalpha() for char in marks):
        return False
    [(_, most)] = Counter(marks).most_common(1)
    return len(marks) < 4 or 5 * most < 4 * len(marks)


class _ForceDescribeProgress:
```

### Q-8: `src/probos/perception/consumer.py` (base `:283`, the counter)

SEARCH:
```python
        self._recent_decisions: _deque[tuple[float, str, str, float]] = _deque(maxlen=32)
```
REPLACE:
```python
        self._recent_decisions: _deque[tuple[float, str, str, float]] = _deque(maxlen=32)
        # BF-1028 (#1963): descriptions discarded since start (``is_usable_description``).
        self._unusable_descriptions: int = 0
```

### Q-9: `src/probos/perception/consumer.py` (base `:381`, `recent_decisions`' docstring)

SEARCH:
```python
        reason ('first_frame'|'novel'|'low_novelty'|'throttled'|'forced'|'busy')
```
REPLACE:
```python
        reason ('first_frame'|'novel'|'low_novelty'|'throttled'|'forced'|'busy'
        |'unusable_description', which follows the frame's own admission entry)
```

### Q-10: `src/probos/perception/consumer.py` (base `:510`, the budget snapshot)

SEARCH:
```python
            "next_allowed_in_seconds": round(next_allowed_in, 2),
```
REPLACE:
```python
            "next_allowed_in_seconds": round(next_allowed_in, 2),
            "unusable_descriptions": self._unusable_descriptions,  # BF-1028: frames that gave no sight, since start
```

### Q-11: `src/probos/perception/consumer.py` (base `:779-781`, the check in `_process`)

SEARCH:
```python
        if not description:
            logger.info("AD-733a: vision LLM returned empty for sha=%s", sha[:8])
            return None
```
REPLACE:
```python
        shown = description[:400]  # what an observation holds; the episode holds the whole reply, so both are judged
        if not (is_usable_description(description) and is_usable_description(shown)):
            # BF-1028 (#1963): a model that fails can answer "!!!!!!!!", or nothing. That is not sight: it reaches no
            # observation, episode or DM. The operator sees the count and the decision; the text is not logged.
            self._unusable_descriptions += 1
            self._recent_decisions.append((time.time(), "unusable_description", sha[:8], novelty_score))
            logger.warning(
                "BF-1028: the vision model gave no usable description for sha=%s (%s characters, number %d since "
                "start); nothing was stored and a later frame is described instead",
                sha[:8], len(description), self._unusable_descriptions,
            )
            if not is_forced:
                self._supervisor.forget_baseline()  # an unchanged scene is still undescribed
            return None
```

### Q-12: `src/probos/perception/consumer.py` (base `:800`, the observation stores the judged text)

SEARCH:
```python
            description=description[:400],
```
REPLACE:
```python
            description=shown,
```

### Q-13: `src/probos/perception/consumer.py` (base `:1355-1356`, `__all__`)

SEARCH:
```python
    "get_or_create_working_memory",
    "parse_bound_agent_ids",
```
REPLACE:
```python
    "get_or_create_working_memory",
    "is_usable_description",
    "parse_bound_agent_ids",
```

### Q-14: `tests/test_bf1028_junk_vision_output_is_discarded.py` (new file)

```python
"""BF-1028 slice 1 (#1963): junk from the vision model is discarded, never stored or shared as sight.

The consumer, supervisor, proactive observer, working memory and attachment store are real. The model's reply, the
intent bus and the episode store are the stand-ins of the AD-733a tests. The frame is the same in every step, so a scene
that did not change is the ordinary case here.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import AsyncMock

import httpx
import pytest

from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.perception import consumer as consumer_module
from probos.perception.consumer import VisionConsumer, get_or_create_working_memory, reset_working_memories_for_tests
from probos.perception.observer import ProactiveVisionObserver
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.routers.perception import get_recent_observations, get_vision_budget
from probos.types import IntentMessage, LLMResponse
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame

JUNK = "!" * 31  # the text of the issue's eight rows
MUG = "A mug."
SENTENCE = "A person sits at a desk with a mug."
LONG = " ".join([SENTENCE] * 14)  # 503 characters; an observation holds 400
JUNK_THEN_WORDS = "!" * 400 + " ".join([SENTENCE] * 5)  # usable as a whole, not in its first 400 characters
WORDS_THEN_JUNK = " ".join([SENTENCE] * 5) + "!" * 800  # usable in its first 400 characters, not as a whole
SESSION = "s-bf1028"
DISCARDED = "unusable_description"


@pytest.fixture(autouse=True)
def _fresh_module_state() -> Iterator[None]:
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()
    yield
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()


async def _ship(tmp_path: Path, *replies: str, min_interval: float = 0.0, strategy: str = "ahash") -> SimpleNamespace:
    """One observer (Ezri), one stored frame and a model that gives ``replies`` in turn. The baseline never ages out."""
    runtime = _build_runtime(tmp_path)
    model = AsyncMock(side_effect=[LLMResponse(content=text, model="vision-fake") for text in replies])
    runtime.llm_client.complete = model
    consumer = VisionConsumer(
        runtime, min_interval_seconds=min_interval, baseline_max_age_seconds=0.0, supervisor_strategy_name=strategy,
    )
    consumer.register_observer("ezri")
    consumer.wire_proactive_observer(ProactiveVisionObserver(runtime))
    runtime.vision_consumer = consumer
    sha = await _store_frame(runtime, _make_jpeg())
    return SimpleNamespace(runtime=runtime, consumer=consumer, model=model, sha=sha)


async def _frame(ship: SimpleNamespace) -> None:
    """The camera sends the frame."""
    params = {"attachment_ref": ship.sha, "session_id": SESSION}
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=params))


async def _forced_frame(ship: SimpleNamespace) -> str | None:
    """A DM asks for the frame to be described now."""
    ship.consumer.record_uploaded_frame(ship.sha, SESSION, time.time())
    return await ship.consumer.force_describe_current_frame(SESSION, timeout_s=30.0)


def _seen(ship: SimpleNamespace) -> dict[str, Any]:
    """What the crew got: the observer's rows, the shared frame, the episodes and the DMs."""
    shared = ship.consumer.latest_shared_observation()
    return {
        "rows": [row.description for row in get_or_create_working_memory("ezri").entries()],
        "shared": None if shared is None else shared.description,
        "episodes": [call.args[0].reflection for call in ship.runtime.episodic_memory.store.await_args_list],
        "messages": [call.args[0].params["proactive_reason"] for call in ship.runtime.intent_bus.send.await_args_list],
    }


NOTHING: dict[str, Any] = {"rows": [], "shared": None, "episodes": [], "messages": []}
ONE_MUG: dict[str, Any] = {
    "rows": [MUG], "shared": MUG, "episodes": [f"Vision observation: {MUG}"], "messages": ["scene_introduction"],
}


def _reasons(ship: SimpleNamespace) -> list[str]:
    """The operator's list of decisions, newest first."""
    return [entry["reason"] for entry in ship.consumer.recent_decisions()]


@pytest.mark.parametrize(
    ("text", "usable"),
    [
        pytest.param(MUG, True, id="short"),
        pytest.param("\u732b", True, id="one-character"),
        pytest.param("\u4eba\u304c\u5ea7\u3063\u3066\u3044\u307e\u3059\u3002", True, id="another-script"),
        pytest.param("AAA", True, id="three-alike"),
        pytest.param("Aaaaah, a coffee mug on a desk", True, id="a-long-a"),
        pytest.param("A sign that reads " + "A" * 20, True, id="a-run-among-words"),
        pytest.param("A person holding a can" + "!" * 30, True, id="words-then-a-run"),
        pytest.param("3 cans", True, id="digits-and-a-word"),
        pytest.param("a" * 15 + "bcde", True, id="under-the-share"),
        pytest.param(JUNK, False, id="the-issues"),
        pytest.param("", False, id="empty"),
        pytest.param(" \n\t ", False, id="white-space"),
        pytest.param("1234567890", False, id="digits"),
        pytest.param("?!. ,;", False, id="punctuation"),
        pytest.param("\U0001f964\U0001f600", False, id="emoji"),
        pytest.param("G" * 31, False, id="one-letter-repeated"),
        pytest.param("G " * 8, False, id="spaced-out"),
        pytest.param("A" + "!" * 30, False, id="a-letter-then-marks"),
        pytest.param("aaaa", False, id="four-alike"),
        pytest.param("a" * 8 + "bc", False, id="at-the-share"),
    ],
)
def test_what_counts_as_a_description(text: str, usable: bool) -> None:
    """T1: the rule by itself."""
    assert consumer_module.is_usable_description(text) is usable


@pytest.mark.parametrize(
    "reply",
    [JUNK, "G" * 31, "", JUNK_THEN_WORDS, WORDS_THEN_JUNK],
    ids=["marks", "letters", "empty", "junk-then-words", "words-then-junk"],
)
@pytest.mark.parametrize("forced", [False, True], ids=["ambient", "forced"])
async def test_junk_is_neither_stored_nor_shared_and_is_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, forced: bool, reply: str,
) -> None:
    """T2: junk reaches no agent, and the operator can see that it happened. A long reply is junk when all of it is, or
    when the 400 characters an observation would hold are."""
    ship = await _ship(tmp_path, reply)
    with caplog.at_level(logging.DEBUG, logger="probos.perception.consumer"):
        if forced:
            assert await _forced_frame(ship) is None
        else:
            await _frame(ship)
    assert ship.model.await_count == 1  # premise: the model was asked
    assert _seen(ship) == NOTHING
    assert _reasons(ship) == [DISCARDED, "forced" if forced else "first_frame"]
    newest = ship.consumer.recent_decisions()[0]
    assert (newest["sha"], newest["novelty_score"]) == (ship.sha[:8], 1.0)
    assert ship.consumer.get_budget_snapshot()["unusable_descriptions"] == 1
    [line] = [record for record in caplog.records if "BF-1028" in record.getMessage()]
    assert line.levelno == logging.WARNING
    assert f"({len(reply)} characters" in line.getMessage()  # the length, never the text


async def test_a_description_is_stored_and_shared_as_before(tmp_path: Path) -> None:
    """T3: the control. A short true answer goes everywhere a description went before."""
    ship = await _ship(tmp_path, MUG)
    await _frame(ship)
    assert _seen(ship) == ONE_MUG
    assert _reasons(ship) == ["first_frame"]


@pytest.mark.parametrize("strategy", ["ahash", "motion", "scene_change"])
async def test_an_unchanged_scene_is_described_again_after_junk(tmp_path: Path, strategy: str) -> None:
    """T4: a frame without a description is no baseline, so the same scene is described once the model answers. Then it
    is a baseline again. The first real description is the one that introduces the scene."""
    ship = await _ship(tmp_path, JUNK, MUG, strategy=strategy)
    await _frame(ship)
    await _frame(ship)
    assert _seen(ship) == ONE_MUG
    await _frame(ship)
    assert _reasons(ship)[0] == "low_novelty"
    assert ship.model.await_count == 2


async def test_a_discard_does_not_shorten_the_interval(tmp_path: Path) -> None:
    """T5: a model that keeps failing is asked no more often than the interval allows."""
    ship = await _ship(tmp_path, JUNK, MUG, min_interval=3600.0)
    await _frame(ship)
    await _frame(ship)
    assert _reasons(ship)[0] == "throttled"
    assert ship.model.await_count == 1


async def test_junk_from_a_forced_frame_leaves_the_baseline(tmp_path: Path) -> None:
    """T6: the supervisor did not admit the forced frame, so what it compares with is still the described one."""
    ship = await _ship(tmp_path, MUG, JUNK)
    await _frame(ship)
    await _forced_frame(ship)
    await _frame(ship)
    assert _reasons(ship)[0] == "low_novelty"
    assert ship.model.await_count == 2


async def test_a_strategy_without_a_baseline_goes_on(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """T7: ``always`` compares nothing and has nothing to forget."""
    ship = await _ship(tmp_path, JUNK, MUG, strategy="always")
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frame(ship)
        await _frame(ship)
    assert [record for record in caplog.records if record.exc_info] == []
    assert _seen(ship) == ONE_MUG


async def test_the_routes_show_the_failure_and_no_text(tmp_path: Path) -> None:
    """T8: what the preview panel and the budget badge read."""
    ship = await _ship(tmp_path, JUNK)
    await _frame(ship)
    recent = await get_recent_observations(limit=16, runtime=ship.runtime)
    assert recent["observations"] == []
    assert [entry["reason"] for entry in recent["recent_decisions"]] == [DISCARDED, "first_frame"]
    budget = await get_vision_budget(runtime=ship.runtime)
    assert (budget["unusable_descriptions"], budget["consumer_wired"]) == (1, True)


async def test_junk_through_the_real_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """T9: from the model server's HTTP reply to the crew: the junk is dropped, the next description is kept."""
    ship = await _ship(tmp_path)
    replies = [JUNK, MUG]
    asked: list[str] = []

    def _answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        message = {"role": "assistant", "content": replies[len(asked) - 1]}
        return httpx.Response(200, json={"choices": [{"message": message, "finish_reason": "stop"}]})

    def _in_memory(_client: OpenAICompatibleClient, _tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url="http://vision.test/v1/", transport=httpx.MockTransport(_answer))

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", _in_memory)
    cognitive = ship.runtime.config.cognitive
    cognitive.llm_base_url_vision_fast = "http://vision.test/v1"
    cognitive.llm_model_vision_fast = "a-vision-model"
    cognitive.llm_api_format_vision_fast = "openai"
    ship.runtime.llm_client = OpenAICompatibleClient(config=cognitive, attachment_store=ship.runtime._attachment_store)
    await _frame(ship)
    await _frame(ship)
    assert asked == ["/v1/chat/completions"] * 2  # premise: both replies came over HTTP
    assert _seen(ship) == ONE_MUG


async def test_a_long_description_is_kept_as_before(tmp_path: Path) -> None:
    """T10: the control. The caller and the observation get the first 400 characters, the episode the whole reply."""
    ship = await _ship(tmp_path, LONG)
    assert await _forced_frame(ship) == LONG[:400]
    assert _seen(ship) == {
        "rows": [LONG[:400]],
        "shared": LONG[:400],
        "episodes": [f"Vision observation: {LONG}"],
        "messages": ["scene_introduction"],
    }
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1963 (YYYY-MM-DD), BF-1028 slice 1 -- junk from the vision model is discarded instead of being stored as something the crew saw.**
- **Cause.** The only check on a camera description was that it was not empty. When the local vision model failed and answered with a row of exclamation marks, that text became Ezri's sight: a working-memory row, the frame shared in a meeting, an episode, and possibly a DM.
- **Change.** `is_usable_description` in `perception/consumer.py` refuses a text without a letter of any script, and one of four or more characters of which at least four in five are the same. Short true answers ("A mug.") and other scripts pass. Both texts that are kept are judged: the whole reply, which the episode holds, and its first 400 characters, which the observation holds. A refused or empty answer (a failed call counts as empty) is stored nowhere; it is counted (`unusable_descriptions` in `GET /api/perception/budget`), listed in the preview's decisions as `unusable_description`, and logged without its text. The supervisor forgets that frame as its baseline, so an unchanged scene is described again after the usual interval. Restart; no UI change, no new setting. Tests: `tests/test_bf1028_junk_vision_output_is_discarded.py`. Contract `prompts/bf-1028-junk-vision-output-is-discarded.md`.
- **Not in this item.** The second half of #1963 stays there: the scene following a visual question in a call, the agentic path and the prompt budget, and an alert or model reload when the model keeps failing. When the scene is prominent in a prompt is as the Captain tuned it. Junk stored before this change is left alone.
- **The Captain sees.** When the vision model fails, the preview keeps the last real description with its age and can name `unusable_description` as the last drop; the agent gets no junk.

```

### Q-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH (the ASCII tail of the heading at `:11`; it occurs once, and the heading itself does not change):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1963 -- BF-1028 slice 1: a model's answer is not sight until it can be a description (YYYY-MM-DD, #1963)
- **The rule.** A vision model's text is judged by its form before anything stores or shares it, in each form in which it is kept: the whole reply for the episode, the first 400 characters for the observation. No letter of any script, or four in five characters the same, means nothing was seen. The rule says nothing about whether a description is true.
- **Length is no criterion.** The issue proposed to refuse answers far below a floor. "A mug." is a complete answer, so the rule has no floor.
- **A frame without a description is no baseline.** The supervisor takes its baseline when it admits a frame, before the model answers. After a discard it forgets that baseline and keeps the interval, so a person who sits still is seen again as soon as the model recovers, at the cost of one call per interval while it does not. A forced frame was never the baseline and changes nothing.
- **Reported, not repaired.** The ship counts and names the failure. Reloading the model, or raising an alert, is a separate choice that stays on the issue.
- **Rejected.** Cleaning junk already stored: that deletes memory, which is the Captain's to decide. A repeated-phrase test: no such answer was seen, and it can refuse real text.

```

## 10. PR body paragraph

> **BF-1028 slice 1 (#1963): junk from the vision model is discarded, not stored as sight.** When the local vision model failed and answered `!!!!!!!!`, `VisionConsumer` stored that as an observation: in each observer's working memory, in the shared meeting frame, in an episode, and possibly in a proactive DM. A pure check, `is_usable_description`, now refuses a text without a letter of any script, and a text of four or more characters of which at least four in five are the same; short true answers and other scripts pass. It judges both texts that are kept, the whole reply (the episode's) and its first 400 characters (the observation's), and either one can refuse the reply. A refused or empty answer (a failed call counts as empty) is stored nowhere. It is counted (`unusable_descriptions` in `GET /api/perception/budget`), listed as `unusable_description` in the decisions of `GET /api/perception/recent`, and logged at WARNING without its text. The supervisor also forgets that frame as its novelty baseline and keeps its minimum interval, so an unchanged scene is described again as soon as the model answers; while it does not, the cost is at most one ambient call per interval. No setting, schema or UI file changes, no existing test changed, and each mutant of the contract's table is detected. The rest of #1963 (the scene in a call, the agentic path, the prompt budget, an alert or model reload) stays on the issue, rows stored earlier stay as they are, and how prominent the scene is in a prompt is untouched. Not shown by any test: what the ship's own model answers. Refs #1963.

## 11. What this does not change

- **Slice 2 of #1963:** the camera bid, `visual_reference_score`, the taper, the agentic path and the prompt budget. The Captain's "don't narrate every reply" tuning is untouched; its tests run in F1.
- **Rows already stored (a limit).** `WorkingMemoryStore.load_for_agent` (`wm_store.py:98-144`) loads an agent's newest eight rows at start without judging them. A junk row among them can still appear in `GET /recent`, which has no age limit, until eight newer rows push it out. In a prompt it is replaced by the "camera not active" text once it is older than `prompt_freshness_seconds` (120 s by default). Episodes with junk stay as well and can be recalled.
- **The preview panel (a follow-up for the HXI lane, not in this item).** `CameraPreviewPanel.tsx:149-164` counts a reason it does not know as a drop and prints it: "last drop: unusable_description 0.06". It needs no change to work. It does count the frame's admission entry as "described", as it does before `busy`; its description area keeps the last real text; and the next `throttled` entry takes the "last drop" place. The issue's wording ("vision model returned no usable description") needs a UI change. **Text for #1963:** "HXI follow-up: show the discard in the preview's description area (`unusable_description` in `recent_decisions`, the count in `/api/perception/budget`), and do not count such a frame as described."
- **A frame dropped as `busy`** has also become the baseline without a description (`consumer.py:764-771`). Same family, other cause, not in the issue's part 1. **Text for #1963:** "By reading: a frame dropped as `busy` (BF-304) was admitted first, so it is the baseline although nobody described it; an unchanged scene then waits for the baseline to age out. `VisionSupervisor.forget_baseline()` would settle it, but the describe in flight may be about to describe the same scene."
- **How much is kept:** an observation still holds 400 characters and an episode the whole reply.
- **A mix of junk and words under four fifths (a limit, D1).** It is kept with its words, whichever comes first. Episode recall shows an agent the first 200 characters (`cognitive_agent.py:12546`, `:12855`), so such an excerpt can be mostly junk. A stricter rule would refuse true sentences that hold a long run.
- `_describe`, its prompts, tiers, token limits, timeout and its own WARNING for a failed call; the identity check; `_record_vision_call` (a failed call stays uncharged) and the caps; the describe lock; the force permit.
- What a model says in words, true or not. Text in which a phrase repeats, or a placeholder such as `<unk>`, still passes.
- **Shared files:** the four tracker files, by top insertion; regenerate the ledger pair after any merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. Both entries start with `#1963`, so `scripts/gen_ad_ledger.py` reads neither as an entry head, as for #2238. No roadmap row. On #1963 after the merge: part 1 is recorded as done, the two texts of section 11 are added, and the issue stays open for slice 2 and for the alert.

## 13. Acceptance criteria

- [ ] The red-before run gave 36 failed and 4 passed; every Q block applied, each SEARCH matched once.
- [ ] Every text kept from a reply is judged as it is kept (D10): T2's two long replies and T10.
- [ ] The new file collects 40 nodes and passes; F1 green on the staged tree; no existing test changed.
- [ ] The mutants and controls give section 6's counts; the campaign recorded.
- [ ] `git diff` of `consumer.py` leaves everything after the check in `_process` as it was, except the observation's one line (`description=shown,`, the same value).
- [ ] No file under `ui/` or `config/` in the diff.
- [ ] The trackers carry the commit date and hold none of the status words; `--check` passes.
- [ ] #1963 is still open after the merge, with section 12's record.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 16 `Q-` headings in document order (Q-1 to Q-14, Q-K1, Q-K2): 15 SEARCH/REPLACE blocks and 1 new file (Q-14). Blocks per file: `supervisor.py` 5, `consumer.py` 8, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths per commit: C0 1; C1 3; C2 4. Placeholders: the date in C2 (2). New test functions 10, new nodes 40; existing test functions changed 0. Mutants 28, no-op controls 2. Scripts outside the repository: 0.

**Against v1:**
- Blocks: Q-10 (one word of its comment: "frames", because a failed call is counted but not charged), Q-11 (`shown` and the condition), Q-12 (new: the observation's line), Q-13 (v1's Q-12, only renumbered), Q-14 (v1's Q-13: four constants, two more replies in T2 and its docstring, T10), Q-K1 (one sentence and one parenthesis), Q-K2 (the first sentence of "The rule"). Q-1 to Q-9 are as in v1.
- Mutant cells: the Old text of M1 and M2; the counts of M1 (12 to 16), M2 (10 to 14), M5 (7 to 9), M11, M12 and M17 (7 to 11), M13 and M14 (6 to 10), all because T2 has four more nodes. M23 to M28 are new. M3, M4, M6 to M10, M15, M16, M18 to M22, N1 and N2 are as in v1.

## 14. Verified Against Codebase (2026-12-24; `01641c2da`, this worktree)

```
src/probos/perception/consumer.py:650-871     _process: the gate :739-757, single flight :764-778, the only check :779, the four consumers :812-870
consumer.py:614-648                           _handle catches what _process raises and logs "dropped frame" with the traceback
consumer.py:873-1073                          force_describe_current_frame, _force_describe_owned: the same _process; None gives None (:1068-1072)
consumer.py:1090-1176                         _describe: strip :1170; "" after a WARNING for any exception; "" when the attachment is no image
consumer.py:339-373                           latest_shared_observation: the last observation, else the newest row of an observer
consumer.py:378-390                           recent_decisions: (time, reason, sha8, novelty) becomes a dict; any reason word passes
consumer.py:410-511                           the call count, the session cap, the snapshot
src/probos/perception/supervisor.py:70-120    PerceptualHashStrategy.evaluate: hash and time stored at admission; :105 a missing baseline is admitted after the interval
supervisor.py:181-208,257-285                 the same order in MotionStrategy and SceneChangeStrategy
supervisor.py:288-325                         never and always: no baseline
supervisor.py:31-34,384-388                   the protocol's one method; the wrapper
src/probos/perception/mode_controller.py:56-70,204-211   the presets (60/10/2 s; 0/120/15 s) are pushed into the strategy
src/probos/perception/observer.py:36-41,100-154          three messages per session, 30 s apart, novelty 0.5; the introduction
src/probos/perception/wm_store.py:98-144      rows load without a check on the text
src/probos/perception/working_memory.py:105-139          the freshness rule and the "camera not active" text
src/probos/routers/perception.py:280-319,629-653         /recent and /budget
src/probos/routers/thread_fanout.py:490-525   the shared frame in a group round
config/system.yaml:63-67,1782-1789            qwen2.5vl:3b as vision_fast; 5 s, 0.15, 30 s, ahash
src/probos/cognitive/llm_client.py:858-875,2384-2399     _build_client; the reply's content
ui/src/components/perception/CameraPreviewPanel.tsx:118-171,321-323   unknown reasons count as drops and are printed
ui/src/components/perception/VisionBudgetBadge.tsx:45-85              named keys only
tests/test_ad733a_vision_consumer.py:45-116,182-192      the stand-ins; a strategy with only evaluate must satisfy the protocol
tests/test_ad742e_vision_budget.py:112-130    the snapshot's keys are checked as a subset
docs/development/architecture-baseline.yaml:835-843      VisionConsumer is already listed for lines and methods; no method is added to it
docs/development/bf-mutation-corpus-v1.json:202-204      one line of supervisor.py (in _ahash_jpeg_bytes), not touched
PROGRESS.md:1-2; DECISIONS.md:11-12           the two tracker anchors, one occurrence each
.github/agents/orchestrator.agent.md:176,181  Broad-gate currency; Selected gate status: not in effect
```

**Read for v2 (2026-12-24, `01641c2da`):**

```
consumer.py:800,843,1073                      the observation's description[:400]; the whole reply to the episode; the forced return is the observation's text
consumer.py:1162-1176                         _record_vision_call only after complete() returned; any exception: a WARNING, then ""
consumer.py:1123-1142,248                     100 tokens for vision_fast; "under 80 words" and 220 tokens for vision
consumer.py:1268-1325                         _anchor_episode: reflection = "Vision observation: " and the text it is given (:1304)
consumer.py:61-90                             source_binding_admits: a stand-in profile store admits a forced frame (T10's row)
working_memory.py:41,153; wm_store.py:162     the field's comment "truncated to ~400 chars"; the prompt block; the row on disk
observer.py:88-154,182-206                    reads only the novelty; the DM text holds no description
routers/perception.py:297; routers/agents.py:1288,1301,3634   read the observation's text
cognitive_agent.py:12546,12855; proactive.py:2240,2296        recall shows 200, 200, 500 and 300 characters of an episode
```

**Executed.** On v1's candidate, by the orchestrator: the red-before run (32 failed, 3 passed), the new file (35 passed), F1 (487 passed), F2 (79 passed) and v1's mutation table with its exact counts. Review round 1 reproduced F1 and F2 on that candidate and F1 also on the base. **For v2 nothing was executed:** its counts are by reading, and the arithmetic of the long replies is at the end of section 6. F1 of section 7 should give 492 passed (487 and five new nodes).

## 15. Absence Verified (2026-12-24)

```
A1  CLAIM: no existing test feeds the consumer a description that would now be discarded and expects it to be kept
    RUN:   grep "content=|complete" over the 20 test files that build a VisionConsumer or hold its describe; rg
           "!!!|returned empty|unusable" over tests, src/probos/perception and src/probos/routers
    FOUND: every fed description holds words. One feeds "": test_bf666_force_describe_cache_expiry.py:820-843, which expects None, an
           unchanged working memory and an unchanged frame cache, as D3 gives. "returned empty" is asserted by no test
    HOLDS: yes, by search; F1 is the check by execution
A2  CLAIM: every description passes _process, and only the consumer makes observations
    RUN:   rg "_describe\b|VisionObservation\(" over src/probos; rg "vision_observation" over src/probos
    FOUND: _describe: its definition and one call (consumer.py:778). VisionObservation: consumer.py:797 and the loader wm_store.py:133.
           The intent's handlers: the consumer and the aggregator, which forwards to the consumer's _handle
    HOLDS: yes
A3  CLAIM: no reader breaks on a new reason word or snapshot key
    RUN:   rg "recent_decisions|get_budget_snapshot|perception/budget" over src, tests, ui/src and scripts
    FOUND: routers/perception.py:310-318 and :651, which pass both on; CameraPreviewPanel.tsx:123; VisionBudgetBadge.tsx:29; tests that
           read named reasons or a subset of the keys
    HOLDS: yes on main. The HXI lane's unmerged branches were not read
A4  CLAIM: nothing checks a vision model's output today, and the new names are free
    RUN:   rg "forget_baseline|is_usable_description|unusable_description" over src, tests, scripts and ui/src; rg "bf1028|BF-1028" over
           src/probos/perception, src/probos/routers, tests, scripts, config and prompts
    FOUND: none
    HOLDS: yes
A5  CLAIM: only the episode keeps more than the first 400 characters of a reply, and nothing relies on a long reply whose first 400
           characters are junk being kept
    RUN:   rg "description|400" over consumer.py; rg "\[:\s*\d{2,}\]|\b400\b" over src/probos/perception; rg "\.description\b" over
           src/probos/perception, routers/perception.py, routers/thread_fanout.py, routers/agents.py; in the test files of F1 that use
           perception: rg "content=", "description=", "\* ?\d{2,}", "\b400\b" and string literals of more than 200 characters
    FOUND: _describe's text is used at consumer.py:779 (the check), :800 (cut to 400) and :843 (whole, to the episode), nowhere else. 400
           is a bound on a description only at consumer.py:800; working_memory.py:41 says so in a comment. Every other reader takes the
           observation's text. No test feeds a description over 200 characters, and none asserts the cut
    HOLDS: yes, by search; the episode's whole reply is judged as such (D10)
```

**Not verified:**
- Anything of v2 by execution: the red-before run, the new file, F1, F2, the mutation table, the broad gate.
- Whether the ship's own model ever gives a long reply that mixes junk and words; round 1 used made-up replies.
- The live vessel: whether the model still answers junk, how often, and whether it ever does so in words or in repeated phrases. The issue's eight rows are the only sample.
- The running vessel's configuration; only the repository's `config/system.yaml` was read.
- The unmerged branches of the HXI lane (A3).

## 16. Prior Art and Blind Spots

- **Internal.** BF-294 (an agent must be told when there is nothing to see) is why a discard leaves the "camera not active" text in charge; kept. BF-309 (the ageing baseline) and the strategies' branch for a missing baseline; D6 uses that branch. BF-306 (the operator sees why a frame was dropped); D5 extends it. BF-304 and AD-733c-6 bound the cost; kept.
- **External.** Two searches. (1) Whisper's `compression_ratio_threshold` rejects a repetitive decode by its form and tries again (https://github.com/openai/whisper/discussions/679). The idea, judge the form and retry, is adopted; the ratio is not, because it is weak on very short text and a character count is enough for what was seen. (2) A report of `GGGGGGGG` from another model under Ollama (https://forums.developer.nvidia.com/t/llama3-2-3b-randomly-outputting-gggggggg-when-running-under-ollama-on-jetson-orin-nano-super-jp6-2/342786) shows the failure is not limited to punctuation: D2, T2 `letters`. Read as search results, not in full.
- **Reference projects.** None of the listed projects works on vision-model output; no row was examined or updated.
- **Blind spots, each decided.** (0) The text that is judged is not the text that is kept: found by review round 1, missed in v1; D10. (1) The baseline: D6. (2) The first junk frame would have used up the scene introduction and, with an identity reference set, the session's identity check: D4, T4. (3) Scripts without ASCII letters: `str.isalpha`, M9. (4) Persistent failure while engaged reaches the session cap of 200 calls sooner than a still scene does today (about seven minutes at 2 s), and the mode then drops to ambient; a moving scene costs the same, so it is accepted; this holds for junk answers, since a failed call is not charged (D9). (5) An outage takes the same branch and logs one more line per call, so two: accepted, because the preview should name it too. (6) Junk beside real words ("A person holding a can!!!!"), before or after them, is kept with its words until the run is four fifths of the whole reply or of its first 400 characters: accepted (section 11). (7) `busy` frames and the panel's wording: section 11, considered, deferred.
