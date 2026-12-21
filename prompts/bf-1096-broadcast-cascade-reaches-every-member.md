# BF-1096 (#2214): a broadcast question is answered by every member once

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21, after review round 1 (one P2): D4, the section 5 rows T3, T4 and T7, section 6's M6 and M12 cells and its closing paragraph, section 8's brief and S1 line, the acceptance line for T3/T4/T7, two asserts and a shadow double in Q-11's T4 and T7 (and T3's comment), new rows in sections 14 and 15. The round-0 seed is kept as on the base; the text now says what the S1 record reads.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. The expected counts in the tests were derived by reading; the executed oracle and the mutation campaign run later in separate calls, and a count that differs is a hard stop to the Architect. **Owning issue:** #2214 (BF-1096). Commit bodies end with `Refs #2214.`
**Base:** main `0a9c0a3637d5a6e82a69b5b2e5a2b0c23a01384e` (#2207's merge, #2219), read in `G:\tmp\main-read-0a9c0a363`. `src/probos/routers/thread_fanout.py` there is the blob the design consult of 2026-12-21 12:20Z read at `6acc42523` (the orchestrator's statement; not re-diffed in this call). Every line number below is on `0a9c0a363`.
**Number:** BF-1096, from #2214 (its enumeration of 2026-12-21 10:10Z). `prompts/bf-1097-hearing-ui-validation-gaps.md:549` records that BF-1096 went to #2214 first and that item was renumbered BF-1097. No new AD.
**Design:** decided by the read-only consult of 2026-12-21 12:20Z (design 1: a `convergence_gated` argument plus the decline rule). This contract carries it out and does not reopen it.
**Kind:** one slice: one source file, one new test file, one test docstring, two trackers. One review, one gate, one PR.
**Estimated size:** 9 blocks in `thread_fanout.py` (about 30 added lines), 1 docstring block in `tests/test_bf1093_captain_turn_converged_chat.py`, 1 new test file (7 functions, 8 cases), 2 tracker blocks.
**Text:** all new text is ASCII. No added prose line (comment, docstring, tracker, commit or PR text, this contract) holds the three banned stems. The one non-ASCII character in the contract is the em dash of the existing `DECISIONS.md` heading that Q-K2 anchors on.

## 1. Problem

AD-963a's broadcast mode asks every crew member of a group room once when the Captain asks the whole room ("what do you all think?") and ends when all have been heard (`DECISIONS.md:7247`: the convergence stop is "correct for a DISCUSSION, but wrong for a BROADCAST ... where the Captain wants EACH relevant crew member to answer once"). Two stops still cut it short. Read on `0a9c0a363`:

| Step | Where | What it does |
|---|---|---|
| Broadcast mode | `thread_fanout.py:1794-1797` | `broadcast_terminator_enabled` and `classify_broadcast(captain_body)` (or the policy's `turn_mode == "broadcast"`) |
| Exclusion and bound | `:1802-1804`, `:1838-1839`, `:1852-1854` | `broadcast_spoke` seeded with round 0's repliers; every round excludes it; the loop ends when `len(broadcast_spoke) >= len(agent_ids)` |
| The gate in every round | `:1864-1878`, `:620-630` | each cascade round calls `_fan_one_round`, which hands the last 12 persisted messages' agent rows (`:76`) to `facilitator.facilitate` |
| Converged means mentioned only | `cognitive/chat_facilitator.py:370-372` | `if converged: return FacilitationResult(speaking_order=list(mentioned), ...)` |
| The `broadcast` argument is only a weight tilt | `thread_fanout.py:612-616`, `:1740`, `:1872` | `broadcast=broadcast_weights` is `policy_on and turn_mode == "broadcast"` (`:1690`), not `broadcast_mode` |
| An empty round ends the turn | `:1885-1886` | `if not nxt: break  # facilitator converged / suppressed everyone / all declined` |
| An empty round 0 ends it before it starts | `:1809-1811` | `if not spoke_ids: break` |
| A decline is not a reply | `:1049-1051`, `:1129`, `:758-759` | `[NO_RESPONSE]` (and a stopped agent, AD-1343) returns `_declined`, dropped from the round's replies |

With `max_speakers_per_turn: 1` (`config/system.yaml:2503`; a room of five or more is gated, `:2543-2544`), four agreeing replies make the fifth round converged and the fifth member is never asked; on a thread that already agreed, round 1 is converged and only round 0's member answers. The reviewer of #2209 measured 4 of 5 and 1 of 5 (the issue's Evidence; not re-run here). One `[NO_RESPONSE]` with a cap of one empties a round and ends the turn the same way.

## 2. Decisions

**D1, the gate (the consult's design 1).** `_fan_one_round` gains `convergence_gated: bool = True`. The broadcast cascade call passes `convergence_gated=not broadcast_mode`; the gate's input line becomes `if not convergence_gated or (captain_turn and not any(s.mentioned for s in signals)): recent_agent_msgs = []`, so such a round is facilitated as a room that has not converged (the same order AD-1428 S3 already names for that room, `:607-609`, `:634`). Round 0 never passes it (its default True), so a broadcast that mentions a member keeps round 0's gate. Discussion rounds pass True. In a broadcast round the pool already holds only members not yet heard (`:1839`).

**D2, the decline rule.** A member asked has been heard, whether it replied or declined. `_fan_one_round` gains `_dispatched: set[str] | None = None`, filled from the final `speaking_order` just before the dispatch (`:1121-1125`), the same out-parameter shape as `_semantic_replies` (`:563`, `:1130-1135`) and `_independence_readings` (`:567`, `:647-648`). Broadcast mode:
- seeds `broadcast_spoke` with round 0's repliers and every agent round 0 asked;
- continues past a round with no reply while that round asked someone; stops when every member has been heard or a round asked nobody;
- adds every agent a round asked to `broadcast_spoke`;
- triggers the next round with the last round that had replies, or with `"<round-0 speaker>: <Captain's text>"` when none had (`round0_trigger_speaker`, `:1721-1723`).

Bound: `speaking_order` is drawn from `candidate_pool` (`:592`, `:631`, `:634`, `:641`), and in broadcast mode the pool excludes `broadcast_spoke`, so every round that continues adds at least one member: at most one cascade round per member, the bound AD-963a designed (`:1848-1851`). Asking a member who declined again would let a member who always declines hold the turn without end.

**D3, the trigger fallback keeps `captain_turn` on round 0 only.** The fallback embeds the speaker label in the body, as every cascade trigger does, and passes `trigger_speaker=""` as the cascade call already does, so the AD-1378 S0 census (`tests/test_ad1378_s0_turn_provenance.py:339-354`) still finds `captain_turn` on round 0 alone.

**D4, the S1 round ends.** Round 0 keeps its seed entry, `round_ends = [len(semantic_replies)]` (`:1750`, written before `broadcast_mode` is known, `:1794`), whether or not round 0 had a reply, as on the base. A cascade round appends an entry only when it had replies (`if nxt:` in Q-9), as on the base, where a cascade round with no reply ended the loop. So the deliberation shadow's `round_count` (`deliberation_metrics.py:120`, `len(ends)`) is 1 (round 0) plus the cascade rounds that had replies. For a broadcast whose round 0 nobody answered, the S1 record has `round_ends[0] == 0`: `round_count` counts that empty round 0; `round0_spread` (`:121-122`, over `pairs[:ends[0]]`) is None (`reply_spread` gives None for fewer than two texts, `:66-70`, as it does for a round 0 with one reply); `first_converged_round` (`:125`) numbers rounds with the empty round 0 as round 0. T4 pins `[0, 1, 2, 3, 4]`, T7 `[0]`, T3 `[1, 2, 3, 4]`. Rejected: omitting the seed when a broadcast round 0 is empty (it changes what `round_ends[0]` means for the S1 record and moves the seed after `broadcast_mode` for a measurement no agent sees); an entry for every cascade round asked (it changes what a cascade entry means today).

**D5, no config field, no Captain decision.** `broadcast_terminator_enabled` already turns broadcast mode off; a new flag would keep the defect by default. The change carries out the ratified AD-963a and BF-1079's every-member-once bound (`DECISIONS.md:320`). No public signature (`_fan_one_round` is private; `group_chat_fanout`'s signature is unchanged), schema, security control or spend changes.

**D6, a DECISIONS entry: yes, for the decline rule.** It defines what "every member once" means for a member who declines or is stopped, which a later change could reverse without noticing. The new argument is an implementation detail and is not recorded beyond the rule.

Heavier designs rejected (one line each, from the consult): the flag on `facilitate`/`is_converged` (widens a pure scorer for a router policy); retrying unheard members after an empty round without the gate change (the retry reads the same converged window); keeping the stop and documenting it (AD-963a's text calls it wrong).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2214.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:124-132` matches.

0. **C0, the contract.** Subject: `Build prompt for a broadcast question that every member answers (#2214)`. Path: `prompts/bf-1096-broadcast-cascade-reaches-every-member.md`.
1. **C1, the change and its tests.** Apply Q-1 to Q-11. Run F1 and F2 (section 7). Subject: `Every member answers a broadcast question once, even when the replies agree (#2214)`. Body: broadcast cascade rounds skip the convergence gate; a member asked counts as heard, a decline included; the trigger after a round with no reply; seven new tests. Paths: `src/probos/routers/thread_fanout.py`, `tests/test_bf1096_broadcast_cascade_every_member.py`, `tests/test_bf1093_captain_turn_converged_chat.py`.
2. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: every member answers a broadcast question once (#2214)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round** over C1 and C2 (section 8), then the gate (section 7), then the PR (section 10).

**May not:** edit `cognitive/chat_facilitator.py`, `cognitive/independent_convergence.py`, `config_models/`, `config/system.yaml`, `routers/threads.py`, or any test other than the new file and the one docstring of Q-10.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a count in T1 to T7 that differs from section 9; a mutant marked killed in section 6 that survives; any focused test red outside the new file.

## 4. Check: the consumer census

Enumerated in this call on `0a9c0a363` (each search named):

1. **Callers of `_fan_one_round`.** Grep `_fan_one_round` over the checkout (prompts excluded). Source: round 0 (`thread_fanout.py:1730`) and the cascade (`:1864`), the only two. Direct test callers, each passing neither new argument (defaults True and None, so unchanged): `tests/test_ad933_group_chat_escalation.py:1358`, `tests/test_ad1343_agent_stop.py:1279`, `tests/test_ad1346_admission_shadow_routing.py:141` (the last two pass `broadcast=True`, the weight tilt). Spies that wrap it with `*args, **kwargs` and pass every keyword through: `test_ad933_group_chat_escalation.py:688` (reads `candidate_ids`, `exclude_ids`), `test_ad1428_s1_deliberation_shadow.py:606`, `test_ad1428_s3_independent_convergence.py:658` (reads `independent_convergence`, `_independence_readings`), `test_bf1093_captain_turn_converged_chat.py:130` (reads `captain_turn`). The AST census `test_ad1378_s0_turn_provenance.py:339-354` asserts two calls and `captain_turn` on round 0 only: still true (the new keywords are not `captain_turn`). Registries keyed by function (`ad1343_seam_registry.py:28,53,103,215` on `_send_one_impl`; `test_ad1248_slice_b.py:261`; `test_ad1156_plan_mode_learning.py:946`) name functions this change keeps.
2. **Tests that can run broadcast mode.** Broadcast mode needs `broadcast_terminator_enabled` True (default False, `config_models/experience.py:563`) and reactivity on (default False, `:514`). Grep `broadcast_terminator_enabled|classify_broadcast|broadcast_mode|broadcast_spoke` in `tests/`: 6 files. Set True in 4: `test_ad963a_broadcast_terminator.py:138,158`, `test_ad963b_broadcast_weight_tilt.py:157`, `test_bf1057_s2b_handoff_parsers.py:304`, `test_bf1079_same_round_addressee.py:49`; `test_ad933_group_chat_escalation.py:683` sets it False; `test_ad1270e2c_experience_models.py:158` is the model's default table. A loaded `config/system.yaml` (which sets it True, `:2537`) is the other way in: Grep `load_config\(|system\.yaml` and Grep `ProbOSRuntime\(|from_yaml|safe_load` over every test file whose name the 45 fan-out test files of item 4 match: the only loader that reaches the fan-out is `test_ad1346_admission_shadow_routing.py:93`, which calls `_fan_one_round` directly (item 1); the `ProbOSRuntime(` hits among the 45 (`test_ad914:529`, `test_ad916:985`, `test_ad1427_s2b1:732`, `test_ad1428_s1:448`, `test_ad1428_s3:355`) pass `config=` explicitly.
3. **What each broadcast test pins, read in this call.** `test_ad963a:130-147` (3 crew, distinct replies, no decline: every round asks one member who replies; the window never holds four agreeing rows): unchanged. `test_ad963b:162-202` (the same room and replies): unchanged. `test_bf1079:121-131` (gated room of five, `_QUIET_FIVE`, whose first script entries are replies, `:33-39`; the five replies differ): unchanged. `test_bf1057:297-309` (a directed turn with the policy on, so discussion mode): unchanged. None asserts that a broadcast stops on convergence or on a decline, so no test is rewritten. With broadcast mode off, the changed cascade terms are inert: `broadcast_mode and ...` is False, `convergence_gated=not broadcast_mode` is True (the default), `trigger_round` equals `last` (a discussion round with no reply breaks before it is used), and `if nxt:` is always true where it is reached.
4. **Readers of the fan-out.** Grep `group_chat_fanout|_fan_one_round` in `tests/`: 47 files, 45 test files and 2 data files (`ad1343_seam_registry.py`, `file_durations.json`). F1 runs 26 of the 45. The 19 outside F1 run only in the gate: `test_storage_gate_owner_scope.py`, `test_bf938_episode_source_guard.py`, `test_bf932_s1_scene_refresh_background.py`, `test_bf868_erasure_declared_fields.py`, `test_bf790_fanout_denial_not_retried.py`, `test_ad986a_987_group_memory_enrichment.py`, `test_ad975_turn_taking_self_knowledge.py`, `test_ad977_group_recall.py`, `test_ad978_group_perception.py`, `test_ad967_room_roster.py`, `test_ad948_group_intent_tag_strip.py`, `test_ad933a_group_episode.py`, `test_ad933b_group_image_gen.py`, `test_ad916_chat_file_sharing.py`, `test_ad1427_s2b1_settle_and_retraction_rule.py`, `test_ad1357_context_manifest.py`, `test_ad1293_turn_record_reaches_episode.py`, `test_ad1192_owned_steps_dm.py`, `test_ad1156_plan_mode_scope.py`. None of the 19 is among item 2's files, so none runs broadcast mode, and their round 0 differs only by a filled `round0_dispatched` set that no discussion path reads. A red there is a gate failure.
5. **Source readers of `thread_fanout.py`.** Grep `thread_fanout\.py` in `tests/` and `scripts/`: the registries of item 1; `test_ad1346_admission_service.py:648,661,681` and `test_bf791_bf792_bypass_egress.py:348` (file lists of the egress census); `test_ad1428_s2_credit_census.py:33` (credit calls; this change adds none); `test_ad933_group_chat_escalation.py:313,744,829` (`inspect.getfile`); `test_ad1378_s0_turn_provenance.py:211,341`; prose line references in docstrings (`test_bf1074_fanout_log_level_announce_name_queue_order.py:42,56`, `test_bf868_erasure_declared_fields.py:279`, `test_ad978_group_perception.py:6`, `test_storage_gate_owner_scope.py:155`). No reader reads the comment or docstring text this change edits.
6. **The pins the request named.**
   - *A broadcast cascade stopping:* item 3; none pins it.
   - *A directed turn's gate:* round 0 passes no `convergence_gated`, so `test_bf1093:N3`, `test_ad915:469-491` and AD-958's third turn (`test_ad958_conversation_trust.py:432-446`) are unchanged; with the policy on a directed turn is not broadcast mode (`:1796`).
   - *The AD-1428 S3 assessor:* reached only when `result.converged` (`:633`). On a broadcast cascade round the window is empty, so no reading and no enforce reorder; S3's tests (`test_ad1428_s3_independent_convergence.py`, T16 to T25) never enable the broadcast terminator (item 2), so none changes. In enforce, the order S3 would have dispatched for a dependent convergence (`_open_order`, `:634`) is the order a round with `convergence_gated=False` dispatches; an independent convergence no longer stops a broadcast. Shadow loses readings of a stop that broadcast mode does not apply.
   - *AD-958's credit:* `_record_conversation_trust` (`:1246-1303`) is unchanged and reads `semantic_replies`; a broadcast turn whose replies agree can now give more replies to it, credited under `conversation_trust_max_outcomes` (default 4) per fan-out, as a broadcast on a fresh thread already is. The Captain's pending decision on AD-958 (`test_ad1428_s2_credit_census.py:100-104`) is about whether that credit stays armed; this change neither arms nor disarms it.
   - *BF-1079's exclusion:* `_exclude = broadcast_spoke` (`:1838-1839`) is unchanged; the set now also holds members who declined.

## 5. Check: what each new test proves

| Test | Proves |
|---|---|
| T1 | five members who all give the same reply, cap one: each is asked once and answers; one ask per round (the 4-of-5 defect) |
| T2 | the same on a thread that already agreed (the 1-of-5 defect) |
| T3 | a member who declines in round 1 is not asked again, the other three are heard, the round after the declined one answers round 0's reply, and the declined cascade round adds no S1 round end (`[1, 2, 3, 4]`) |
| T4 | round 0's only member declines: the other four are heard, round 1 answers the Captain's question, and round 0 keeps its S1 seed entry with no reply (`[0, 1, 2, 3, 4]`) |
| T5 (2 cases) | a discussion cascade stays convergence-gated: a discussion turn with the terminator on, and a broadcast cue with the terminator off |
| T6 | a broadcast that mentions a member keeps round 0's gate (the addressee alone under a cap of two), then hears the other four |
| T7 | every member declines: each is asked exactly once, the turn ends with no reply, every cascade trigger is the Captain's question, and the S1 round ends are round 0's seed alone (`[0]`) |

**Campaign of record:** record the C1 tree id and the sha256 of the three C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 6. The round-1 campaign ran on a test file without the T4 and T7 `round_ends` asserts; those asserts come after each test's existing ones, so they can add a killer but cannot remove one. Rerun T4 and T7 alone under each of the 12 mutants and on the base, and record the new campaign with the rebuilt C1 tree.

## 6. Mutation table (run on the C1 tree; each mutant alone, then reverted)

Every mutant edits `src/probos/routers/thread_fanout.py` with one (old, new) pair; each old text occurs once in the C1 file.

| Label | Old text | New text | Killed by (file `tests/test_bf1096_broadcast_cascade_every_member.py`) |
|---|---|---|---|
| M1 | `convergence_gated=not broadcast_mode,` | `convergence_gated=True,` | T1 (4 replies), T2 (1), T6 (1) |
| M2 | `convergence_gated=not broadcast_mode,` | `convergence_gated=False,` | T5 both cases (rounds `[(1, 1), (1, 1), (1, 1)]`) |
| M3 | `if not nxt and not (broadcast_mode and nxt_dispatched):` | `if not nxt:` | T3 (2 asks), T7 (2 asks) |
| M4 | `broadcast_spoke \|= nxt_dispatched \| {` | `broadcast_spoke \|= {` | T3 (the decliner is asked again: 6 asks), T7 (more than 5 asks) |
| M5 | `if not spoke_ids and not (broadcast_mode and last_dispatched):` | `if not spoke_ids:` | T3, T4 (1 ask), T7 |
| M6 | `_dispatched.update(speaking_order)` | `_dispatched.update(candidate_pool)` | T1 (1 reply), T2, T3, T4, T6, T7 |
| M7 | `_dispatched=round0_dispatched,` | `_dispatched=round0_dispatched, convergence_gated=False,` | T6 (round 0 asks two) |
| M8 | `for r in trigger_round` | `for r in last` | T3 (round 2's trigger becomes the Captain's question) |
| M9 | `\| round0_dispatched) if broadcast_mode` | `) if broadcast_mode` | T4 (round 0's decliner asked again: 6 asks), T7 |
| M10 | `if not convergence_gated or (captain_turn and not any(s.mentioned for s in signals)):` | `if captain_turn and not any(s.mentioned for s in signals):` | T1, T2, T6 |
| M11 | `) or f"{round0_trigger_speaker}: {captain_body}"` | `)` | T4 (round 1's trigger is empty), T7 |
| M12 | `if nxt:\n                all_replies.extend(nxt)\n                round_ends.append(len(semantic_replies))` (12 and 16 spaces) | `round_ends.append(len(semantic_replies))\n            if nxt:\n                all_replies.extend(nxt)` (12, 12, 16 spaces) | T3 (round ends `[1, 1, 2, 3, 4]`), T7 (round ends `[0, 0, 0, 0, 0]`; T7 by reading, the new assert) |

12 mutants, 12 expected killed, no accepted survivor. (In the table `\|` is a literal `|`.) M4 and M9 terminate because of what the handler (Q-11) declines: in T3 and T4 only the ask whose number is in `decline_calls` ({2} and {1}) declines, and a repeat ask always has a later number, so it answers; in T7 only each member's first ask declines. A mutant that asks a member again therefore gets a reply and the turn ends. By reading, the new T4 and T7 asserts add one killer (T7 for M12): every other mutant either already fails T4 or T7 on an earlier assert or leaves their round ends as pinned (M1, M7 and M10 gate a window of fewer than four rows, M2 changes discussion rounds only, M8's `last` equals `trigger_round` whenever a reply exists).

## 7. Focused commands, gate

Single-process windows, from the worktree root:

- **F1 (C1), the slice and its neighbours:** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1096_broadcast_cascade_every_member.py tests/test_bf1093_captain_turn_converged_chat.py tests/test_ad963a_broadcast_terminator.py tests/test_ad963b_broadcast_weight_tilt.py tests/test_bf1079_same_round_addressee.py tests/test_bf1057_s2b_handoff_parsers.py tests/test_ad914_group_chat_fanout.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad933_group_chat_escalation.py tests/test_ad935_group_reactivity.py tests/test_ad951_next_speaker_selection.py tests/test_ad955_room_awareness.py tests/test_ad956_scale_aware_facilitation.py tests/test_ad958_conversation_trust.py tests/test_ad958a_exploration.py tests/test_ad958c_peer_correction.py tests/test_ad961_cascade_extend.py tests/test_ad970_agent_kickoff.py tests/test_bf636_empty_result_thinning.py tests/test_bf866_artifact_channel_seams.py tests/test_ad1428_s1_deliberation_shadow.py tests/test_ad1428_s3_independent_convergence.py tests/test_ad1428_s2_credit_census.py tests/test_ad1378_s0_turn_provenance.py tests/test_ad1378_s0_entry_points.py tests/test_ad1343_agent_stop.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad1346_admission_service.py tests/test_bf791_bf792_bypass_egress.py tests/test_ad1156_plan_mode_learning.py tests/test_ad1248_slice_b.py tests/test_ad1130_outcome_only_room_trust.py -q -n 0`
- **F2 (C1), architecture:** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no config field, store or registry changes).
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`
- `git diff --check` before each commit.

F1 names 32 files: the new file; 26 of census item 4's 45 reader test files (every file of census item 2 that runs the fan-out, the direct callers and spies of item 1, the cascade and turn neighbours AD-935/951/955/956/958/958c/961/963a/963b/970, BF-636, BF-866, BF-1057, BF-1079, BF-1093); and 5 files outside the 45: `test_ad958a_exploration.py` (facilitator weights), `test_ad1428_s2_credit_census.py`, `test_ad1346_admission_service.py`, `test_bf791_bf792_bypass_egress.py` (readers of the file, item 5) and `test_ad1130_outcome_only_room_trust.py` (imports `_record_conversation_trust`). The other 19 reader test files run only in the gate (item 4).

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1096 --receipt logs/gates/bf-1096.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (one round over C1 and C2)

"#2214: AD-963a's broadcast mode (a Captain question to the whole room) is meant to ask every member once, but each cascade round went through the AD-915 convergence gate and a round with no reply ended the turn, so agreeing replies or one [NO_RESPONSE] left members unheard. The change adds `convergence_gated` (default True) and `_dispatched` to `_fan_one_round`; the broadcast cascade passes `convergence_gated=False`, counts every member asked as heard (a decline included), continues while a round asked someone, and after a round with no reply triggers on the last round that had replies or the Captain's question. Verify: round 0 and every discussion round keep the gate (round 0 passes no `convergence_gated`; the cascade passes `not broadcast_mode`); the loop is bounded by one cascade round per member (`speaking_order` is drawn from a pool that excludes `broadcast_spoke`); with broadcast mode off every changed cascade term is inert; `captain_turn` is still passed by round 0 alone; an all-decline cascade round adds no `round_ends` entry and round 0 keeps its seed entry with or without a reply (as on the base); AD-1428 S3 is skipped on broadcast cascade rounds (empty window); AD-958's crediting code is unchanged; F1 is the 32 files section 7 names and the other 19 reader test files run only in the gate; no config field, schema or public signature changed; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:**
- **The endpoint:** `routers/threads.py:594` (`per_agent_replies`): a longer list for a broadcast, same shape.
- **AD-1428 S1:** `_shadow.record(..., round_ends=round_ends)` (`thread_fanout.py:1901-1904`): strictly increasing ends; round 0's seed entry (0 when nobody answered round 0, as on the base) and one entry per cascade round that had replies, so `round_count` is 1 plus those rounds (D4).
- **AD-1428 S3:** `independent_convergence.assess` (`:645-650`), reached only on a converged read.
- **AD-958:** `_record_conversation_trust` (`:1893`, `:1246-1303`), bounded per fan-out.
- **The `captain_turn` census:** `tests/test_ad1378_s0_turn_provenance.py:339-354`.

## 9. Implementation

### Q-1: `src/probos/routers/thread_fanout.py` (base `:565-568`, the signature's tail; commit C1)

SEARCH:
```python
    captain_turn: bool = False,
    independent_convergence: Any = None,
    _independence_readings: list[Any] | None = None,
) -> list[dict[str, Any]]:
```
REPLACE:
```python
    captain_turn: bool = False,
    independent_convergence: Any = None,
    _independence_readings: list[Any] | None = None,
    convergence_gated: bool = True,
    _dispatched: set[str] | None = None,
) -> list[dict[str, Any]]:
```

### Q-2: `src/probos/routers/thread_fanout.py` (base `:588-591`, the docstring's last paragraph; commit C1)

SEARCH:
```python
    ``independent_convergence`` (AD-1428 S3) is the runtime's assessor, or None; when the gate reads converged it
    assesses the window, appends the reading to ``_independence_readings``, and in enforce may replace the order
    (cognitive/independent_convergence.py states the rule).
    """
```
REPLACE:
```python
    ``independent_convergence`` (AD-1428 S3) is the runtime's assessor, or None; when the gate reads converged it
    assesses the window, appends the reading to ``_independence_readings``, and in enforce may replace the order
    (cognitive/independent_convergence.py states the rule).

    ``convergence_gated`` False (BF-1096, #2214) facilitates the round as a room that has not converged: a broadcast
    cascade round (AD-963a) asks members not yet heard, whatever the thread agreed. ``_dispatched``, when given,
    receives every agent the round asks, a member who declines included.
    """
```

### Q-3: `src/probos/routers/thread_fanout.py` (base `:624-630`, the gate's input; commit C1)

SEARCH:
```python
        # BF-1093 (#2209): a Captain turn that mentions no member is a new question. Its window ends before the
        # Captain's message, so agreement among the replies before it would let only mentioned members speak, and
        # nobody would answer. Round 0 of such a turn is facilitated as a room that has not converged (no recent
        # message); a turn that mentions a member, and every cascade round, stay convergence-gated.
        if captain_turn and not any(s.mentioned for s in signals):
            recent_agent_msgs = []
        result = facilitator.facilitate(signals, recent_agent_msgs)
```
REPLACE:
```python
        # BF-1093 (#2209): a Captain turn that mentions no member is a new question. Its window ends before the
        # Captain's message, so agreement among the replies before it would let only mentioned members speak, and
        # nobody would answer. Round 0 of such a turn is facilitated as a room that has not converged (no recent
        # message); a turn that mentions a member, and every discussion cascade round, stay convergence-gated.
        # BF-1096 (#2214): a broadcast cascade round passes convergence_gated=False. AD-963a ends a broadcast when
        # every member has been heard once, not when the replies agree, and its pool holds only members not yet heard.
        if not convergence_gated or (captain_turn and not any(s.mentioned for s in signals)):
            recent_agent_msgs = []
        result = facilitator.facilitate(signals, recent_agent_msgs)
```

### Q-4: `src/probos/routers/thread_fanout.py` (base `:1121-1123`, before the dispatch; commit C1)

SEARCH:
```python
    await _maybe_force_describe_frame(runtime)
    raw = await asyncio.gather(*[
        _send_one(reply_index, agent_id)
```
REPLACE:
```python
    await _maybe_force_describe_frame(runtime)
    # BF-1096 (#2214): the agents this round asks, read by the broadcast cascade, which counts a decline as heard.
    if _dispatched is not None:
        _dispatched.update(speaking_order)
    raw = await asyncio.gather(*[
        _send_one(reply_index, agent_id)
```

### Q-5: `src/probos/routers/thread_fanout.py` (base `:1608-1611`, `group_chat_fanout`'s docstring; commit C1)

SEARCH:
```python
    ``per_agent_replies``. The cascade is bounded by the round cap, the AD-915
    convergence gate (empty ``speaking_order`` once the exchange converges),
    exclude-prior-speakers, and all-decline. Each cascade round degrades Tier-2:
    a round failure returns the replies gathered so far. (Async/streaming
```
REPLACE:
```python
    ``per_agent_replies``. A discussion cascade is bounded by the round cap, the AD-915
    convergence gate (empty ``speaking_order`` once the exchange converges),
    exclude-prior-speakers, and all-decline; a broadcast cascade (AD-963a) by the
    participant count, each member heard once (BF-1096). Each cascade round degrades Tier-2:
    a round failure returns the replies gathered so far. (Async/streaming
```

### Q-6: `src/probos/routers/thread_fanout.py` (base `:1729-1748`, the round-0 call; commit C1)

SEARCH:
```python
    _independence_readings: list[Any] | None = [] if _independence is not None else None
    round0 = await _fan_one_round(
        runtime, store, thread_id,
        trigger_body=captain_body,
        trigger_speaker=round0_trigger_speaker,
        candidate_ids=agent_ids,
        exclude_ids=({opener_id} if opener_id else set()),
        vision_messages=vision_messages, sanity_gate=sanity_gate, t_start=t_start,
        before=captain_msg.created_at,
        room_roster=room_roster,
        grounding_cue=grounding_cue,
        broadcast=broadcast_weights,
        max_speakers_override=_speakers_override,
        _semantic_replies=semantic_replies,
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
        independent_convergence=_independence,
        _independence_readings=_independence_readings,
    )
    all_replies.extend(round0)
```
REPLACE:
```python
    _independence_readings: list[Any] | None = [] if _independence is not None else None
    # BF-1096 (#2214): every agent round 0 asks, a decline included; broadcast mode counts them as heard.
    round0_dispatched: set[str] = set()
    round0 = await _fan_one_round(
        runtime, store, thread_id,
        trigger_body=captain_body,
        trigger_speaker=round0_trigger_speaker,
        candidate_ids=agent_ids,
        exclude_ids=({opener_id} if opener_id else set()),
        vision_messages=vision_messages, sanity_gate=sanity_gate, t_start=t_start,
        before=captain_msg.created_at,
        room_roster=room_roster,
        grounding_cue=grounding_cue,
        broadcast=broadcast_weights,
        max_speakers_override=_speakers_override,
        _semantic_replies=semantic_replies,
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
        independent_convergence=_independence,
        _independence_readings=_independence_readings,
        _dispatched=round0_dispatched,
    )
    all_replies.extend(round0)
```

### Q-7: `src/probos/routers/thread_fanout.py` (base `:1757-1760`, the cascade comment; commit C1)

SEARCH:
```python
    # Broadcast mode excludes every member who has spoken (AD-963a). Rounds are
    # gated by the AD-915 convergence gate, [NO_RESPONSE] declines, and the
    # round cap. The
    # cap is the hard backstop; the convergence gate is the semantic terminator
```
REPLACE:
```python
    # Broadcast mode excludes every member who has been heard, a decline
    # included, and ends once every member has been heard (AD-963a; BF-1096,
    # #2214): its rounds skip the convergence gate. Discussion rounds are
    # gated by the AD-915 convergence gate, [NO_RESPONSE] declines, and the
    # round cap. The
    # cap is the hard backstop; the convergence gate is the semantic terminator
```

### Q-8: `src/probos/routers/thread_fanout.py` (base `:1798-1811`, the broadcast seed and the loop's first stop; commit C1)

SEARCH:
```python
        # AD-963a: cumulative set of EVERY agent who has spoken. Broadcast mode
        # excludes them ALL each round so each speaks exactly once; discussion
        # mode excludes only the last round's speakers (preserving the AD-935
        # back-and-forth). Seeded with round 0's speakers.
        broadcast_spoke: set[str] = (
            {r["agent_id"] for r in round0 if r.get("agent_id")} if broadcast_mode else set()
        )
        last = round0
        rounds_done = 0
        addr_ext_used = 0
        while True:
            spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
            if not spoke_ids:
                break  # nothing new to react to
```
REPLACE:
```python
        # AD-963a: cumulative set of EVERY agent who has spoken. Broadcast mode
        # excludes them ALL each round so each speaks exactly once; discussion
        # mode excludes only the last round's speakers (preserving the AD-935
        # back-and-forth). Seeded with round 0's speakers.
        # BF-1096 (#2214): in broadcast mode the set holds every member heard: a member asked who declined has
        # answered the turn and is not asked again. A round that asked someone continues the broadcast even when
        # every reply was a decline; ``trigger_round`` keeps the last round that had replies for the next trigger.
        broadcast_spoke: set[str] = (
            ({r["agent_id"] for r in round0 if r.get("agent_id")} | round0_dispatched) if broadcast_mode else set()
        )
        last = round0
        last_dispatched = round0_dispatched
        trigger_round = round0
        rounds_done = 0
        addr_ext_used = 0
        while True:
            spoke_ids = {r["agent_id"] for r in last if r.get("agent_id")}
            if not spoke_ids and not (broadcast_mode and last_dispatched):
                break  # nothing new to react to
```

### Q-9: `src/probos/routers/thread_fanout.py` (base `:1860-1892`, the trigger, the cascade call and the round's bookkeeping; commit C1)

SEARCH:
```python
            trigger = "\n".join(
                f"{r['callsign'] or r['agent_id']}: {r['text']}" for r in last
            )
            try:
                nxt = await _fan_one_round(
                    runtime, store, thread_id,
                    trigger_body=trigger, trigger_speaker="", candidate_ids=agent_ids,
                    exclude_ids=_exclude,
                    vision_messages=None, sanity_gate=sanity_gate, t_start=t_start,
                    addressed_callsigns=addressed or None,
                    room_roster=room_roster,
                    grounding_cue=grounding_cue,
                    broadcast=broadcast_weights,
                    max_speakers_override=_speakers_override,
                    _semantic_replies=semantic_replies,
                    current_input_hashes=current_input_hashes,
                    independent_convergence=_independence,
                    _independence_readings=_independence_readings,
                )
            except Exception:
                logger.warning(
                    "AD-935: reactivity round failed for thread=%s; returning "
                    "replies gathered so far", thread_id, exc_info=True,
                )
                break
            if not nxt:
                break  # facilitator converged / suppressed everyone / all declined
            all_replies.extend(nxt)
            round_ends.append(len(semantic_replies))
            last = nxt
            if broadcast_mode:
                broadcast_spoke |= {r["agent_id"] for r in nxt if r.get("agent_id")}
            rounds_done += 1
```
REPLACE:
```python
            # BF-1096 (#2214): after a broadcast round in which everyone declined, the next round answers the last
            # round that had replies, or the turn that began the fan-out when none had.
            trigger = "\n".join(
                f"{r['callsign'] or r['agent_id']}: {r['text']}" for r in trigger_round
            ) or f"{round0_trigger_speaker}: {captain_body}"
            nxt_dispatched: set[str] = set()
            try:
                nxt = await _fan_one_round(
                    runtime, store, thread_id,
                    trigger_body=trigger, trigger_speaker="", candidate_ids=agent_ids,
                    exclude_ids=_exclude,
                    vision_messages=None, sanity_gate=sanity_gate, t_start=t_start,
                    addressed_callsigns=addressed or None,
                    room_roster=room_roster,
                    grounding_cue=grounding_cue,
                    broadcast=broadcast_weights,
                    max_speakers_override=_speakers_override,
                    _semantic_replies=semantic_replies,
                    current_input_hashes=current_input_hashes,
                    independent_convergence=_independence,
                    _independence_readings=_independence_readings,
                    convergence_gated=not broadcast_mode,
                    _dispatched=nxt_dispatched,
                )
            except Exception:
                logger.warning(
                    "AD-935: reactivity round failed for thread=%s; returning "
                    "replies gathered so far", thread_id, exc_info=True,
                )
                break
            if not nxt and not (broadcast_mode and nxt_dispatched):
                break  # discussion: converged / suppressed everyone / all declined; broadcast: nobody asked
            if nxt:
                all_replies.extend(nxt)
                round_ends.append(len(semantic_replies))
                trigger_round = nxt
            last = nxt
            last_dispatched = nxt_dispatched
            if broadcast_mode:
                broadcast_spoke |= nxt_dispatched | {r["agent_id"] for r in nxt if r.get("agent_id")}
            rounds_done += 1
```

### Q-10: `tests/test_bf1093_captain_turn_converged_chat.py` (base `:5-7`, the module docstring's last lines; commit C1)

SEARCH:
```python
turn is now facilitated as a room that has not converged; a turn that mentions a member, and every cascade round,
stay convergence-gated. The real group_chat_fanout runs over a real ChatThreadStore and IntentBus; no LLM is called.
"""
```
REPLACE:
```python
turn is now facilitated as a room that has not converged; a turn that mentions a member, and every discussion cascade
round, stay convergence-gated (a broadcast cascade round is not: BF-1096, #2214). The real group_chat_fanout runs
over a real ChatThreadStore and IntentBus; no LLM is called.
"""
```

### Q-11: `tests/test_bf1096_broadcast_cascade_every_member.py` (new file; commit C1)

```python
"""BF-1096 (#2214): a broadcast question is answered by every member once.

AD-963a's broadcast mode asks every crew member of the room once ("what do you all think?") and ends when all have been
heard. Its cascade rounds still read the thread through the AD-915 convergence gate, so agreeing replies stopped the
round-robin before the last members were asked, and a round in which everyone declined ended it too. Broadcast cascade
rounds now skip the gate, a member who declines counts as heard, and the round after one with no reply answers the
last round that had replies (or the Captain's question). Round 0 and discussion rounds stay gated. The real
group_chat_fanout runs over a real ChatThreadStore and IntentBus; no LLM is called.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.config import CommunicationsConfig, GroupChatConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult

_AGENTS = {
    "scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer",
    "troi1": "counselor",
}
_CALLSIGNS = {
    "scout": "Scout", "diagnostician": "Bones", "architect": "Arch", "operations_officer": "Ops", "counselor": "Troi",
}
# Every member gives the same words: mean pairwise Jaccard 1.0, so four of them from two or more members read as
# converged at the default threshold (0.6) and minimums (four messages, two members).
_AGREED = "status nominal all systems green"
_DECLINE = "[NO_RESPONSE]"
_BROADCAST = "what do you all think?"


class _Agent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type


class _Registry:
    def __init__(self, agents: dict[str, _Agent]) -> None:
        self._agents = agents

    def get(self, agent_id: str) -> _Agent | None:
        return self._agents.get(agent_id)


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return _CALLSIGNS.get(agent_type, "")

    def all_callsigns(self) -> dict[str, str]:
        return dict(_CALLSIGNS)


class _Shadow:
    """Stands in for the AD-1428 S1 deliberation shadow and keeps the round ends the fan-out reports."""

    def __init__(self) -> None:
        self.round_ends: list[int] | None = None

    async def record(self, config: Any, **kwargs: Any) -> None:
        self.round_ends = list(kwargs["round_ends"])

    async def record_retractions(self, **kwargs: Any) -> None:
        return None


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _clock() -> float:
        n["t"] += 1
        return float(n["t"])

    return _clock


def _gc(**overrides: Any) -> GroupChatConfig:
    """Reactivity and the broadcast terminator on, one speaker a round (the tracked cap for a room of five)."""
    values: dict[str, Any] = {
        "agent_reactivity_enabled": True, "broadcast_terminator_enabled": True, "max_speakers_per_turn": 1,
    }
    values.update(overrides)
    return GroupChatConfig(**values)


def _env(
    root: Path, gc: GroupChatConfig, *, decline_calls: frozenset[int] = frozenset(), decline_first_ask: bool = False,
) -> tuple[ChatThreadStore, SimpleNamespace, list[str]]:
    """Five crew agents answering _AGREED. The asks numbered in ``decline_calls`` (1 is the fan-out's first ask) and,
    with ``decline_first_ask``, each member's first ask answer [NO_RESPONSE]; any other ask answers, so a build that
    asks a member twice still ends. Returns the store, the runtime and the agent ids asked, in order."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus,
        registry=_Registry({agent_id: _Agent(agent_type) for agent_id, agent_type in _AGENTS.items()}),
        ontology=None, callsign_registry=_Callsigns(), project_store=None, trust_network=TrustNetwork(),
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=None, independent_convergence=None,
    )
    calls: list[str] = []

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            first_ask = agent_id not in calls
            calls.append(agent_id)
            declines = len(calls) in decline_calls or (decline_first_ask and first_ask)
            text = _DECLINE if declines else _AGREED
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=text)

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, _handler(agent_id), intent_names=["direct_message"])
    return store, runtime, calls


def _record_rounds(monkeypatch: pytest.MonkeyPatch, calls: list[str]) -> list[tuple[int, int, str]]:
    """Each _fan_one_round call of the fan-out as (members asked, replies, trigger_body)."""
    real = thread_fanout._fan_one_round
    rounds: list[tuple[int, int, str]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        asked_before = len(calls)
        result = await real(*args, **kwargs)
        rounds.append((len(calls) - asked_before, len(result), kwargs["trigger_body"]))
        return result

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    return rounds


def _counts(rounds: list[tuple[int, int, str]]) -> list[tuple[int, int]]:
    return [(asked, answered) for asked, answered, _ in rounds]


def _line(reply: dict[str, Any]) -> str:
    """How a reply appears in the next round's trigger."""
    return f"{reply['callsign'] or reply['agent_id']}: {reply['text']}"


async def _ask(
    store: ChatThreadStore, runtime: SimpleNamespace, body: str = _BROADCAST, *, agreed_history: bool = False,
) -> list[dict[str, Any]]:
    """A room of the five members (each having said _AGREED first when ``agreed_history``), then the Captain turn
    ``body`` fanned out."""
    thread = store.create_thread(title="status round", participants=list(_AGENTS))
    if agreed_history:
        for agent_id in _AGENTS:
            store.append_message(thread.id, author_id=agent_id, role="agent", body=_AGREED)
        # Premise: the gate reads this history as converged.
        assert ChatFacilitator.from_config(runtime.config).is_converged([(agent_id, _AGREED) for agent_id in _AGENTS])
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    return await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)


async def test_five_members_who_agree_are_each_heard_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T1
    assert thread_fanout.classify_broadcast(_BROADCAST)  # premise: a broadcast turn
    store, runtime, calls = _env(tmp_path, _gc())
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    # Before BF-1096 the fifth round read the four agreeing replies as converged and the fifth member was never asked.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)
    assert _counts(rounds) == [(1, 1)] * 5  # one ask a round under the cap of one


async def test_on_a_thread_that_already_agreed_every_member_is_heard_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T2
    store, runtime, calls = _env(tmp_path, _gc())
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, agreed_history=True)
    # Before BF-1096 round 1 read the agreement as converged and only round 0's member answered.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)
    assert _counts(rounds) == [(1, 1)] * 5


async def test_a_member_who_declines_is_not_asked_again_and_the_rest_are_heard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T3
    store, runtime, calls = _env(tmp_path, _gc(), decline_calls=frozenset({2}))
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert sorted(calls) == sorted(_AGENTS)  # five asks, one per member: the decline counts as heard
    assert len(replies) == 4 and calls[1] not in {reply["agent_id"] for reply in replies}
    assert _counts(rounds) == [(1, 1), (1, 0), (1, 1), (1, 1), (1, 1)]
    # Round 2 follows the declined round, so it answers round 0's reply, the last round that had one.
    assert [trigger for _, _, trigger in rounds[1:]] == [
        _line(replies[0]), _line(replies[0]), _line(replies[1]), _line(replies[2]),
    ]
    assert shadow.round_ends == [1, 2, 3, 4]  # the declined cascade round adds no round end


async def test_when_round_zero_declines_the_others_answer_the_captains_question(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T4
    store, runtime, calls = _env(tmp_path, _gc(), decline_calls=frozenset({1}))
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert sorted(calls) == sorted(_AGENTS)
    assert len(replies) == 4 and calls[0] not in {reply["agent_id"] for reply in replies}
    assert _counts(rounds) == [(1, 0), (1, 1), (1, 1), (1, 1), (1, 1)]
    # Nobody answered round 0, so round 1 answers the Captain's question; round 2 answers round 1's reply.
    assert rounds[1][2] == f"Captain: {_BROADCAST}"
    assert rounds[2][2] == _line(replies[0])
    # Round 0 keeps its seed entry with no reply, as before BF-1096; each cascade round that had a reply adds one.
    assert shadow.round_ends == [0, 1, 2, 3, 4]


@pytest.mark.parametrize(
    ("terminator", "body"), [(True, "anything else?"), (False, _BROADCAST)], ids=["discussion-turn", "terminator-off"],
)
async def test_a_discussion_cascade_stays_convergence_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, terminator: bool, body: str,
) -> None:  # T5
    # Premise: discussion mode either way (no broadcast cue with the terminator on; a cue with it off).
    assert thread_fanout.classify_broadcast(body) is not terminator
    store, runtime, calls = _env(tmp_path, _gc(broadcast_terminator_enabled=terminator))
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, body, agreed_history=True)
    # Round 0 answers (BF-1093). Round 1 is a discussion round: it reads the agreement as converged, nobody is
    # mentioned, and the cascade stops there.
    assert _counts(rounds) == [(1, 1), (0, 0)]
    assert len(replies) == 1 and len(calls) == 1


async def test_a_broadcast_that_mentions_a_member_keeps_round_zero_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T6
    body = "@Scout what do you all think?"
    assert thread_fanout.classify_broadcast(body)  # premise: still a broadcast turn
    store, runtime, calls = _env(tmp_path, _gc(max_speakers_per_turn=2))
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime, body, agreed_history=True)
    # Round 0 mentions Scout on a converged thread, so the gate gives the addressee alone, as before (an ungated
    # round 0 would add a second member under the cap of two). The cascade then hears the other four, two a round.
    assert replies[0]["agent_id"] == "scout1"
    assert _counts(rounds) == [(1, 1), (2, 2), (2, 2)]
    assert sorted(calls) == sorted(_AGENTS)


async def test_when_every_member_declines_each_is_asked_once_and_the_turn_ends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T7
    store, runtime, calls = _env(tmp_path, _gc(), decline_first_ask=True)
    shadow = _Shadow()
    runtime.deliberation_shadow = shadow
    rounds = _record_rounds(monkeypatch, calls)
    replies = await _ask(store, runtime)
    assert replies == []
    assert sorted(calls) == sorted(_AGENTS)  # five asks: each decline counts as heard, so nobody is asked twice
    assert _counts(rounds) == [(1, 0)] * 5
    assert [trigger for _, _, trigger in rounds] == [_BROADCAST] + [f"Captain: {_BROADCAST}"] * 4
    assert shadow.round_ends == [0]  # round 0's seed entry alone: no cascade round had a reply
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1096 (YYYY-MM-DD), #2214 -- a broadcast question to a group room is answered by every member once, even when the replies agree or a member declines.**
- **Cause.** AD-963a's broadcast mode ends when every member has been heard, but each cascade round still went through the AD-915 convergence gate, and a round with no reply ended the cascade. Agreeing replies let only mentioned members speak, so later members were never asked; one `[NO_RESPONSE]` under a cap of one ended the turn the same way.
- **Change.** `_fan_one_round` takes `convergence_gated` (default True) and `_dispatched`. The broadcast cascade passes `convergence_gated=False`, counts every member asked as heard (a decline included) and goes on while a round asked someone, at most one round per member; after a round with no reply the next trigger is the last round that had replies, or the Captain's question. Round 0, discussion rounds and directed turns keep the gate. Seven new tests (eight cases) in `tests/test_bf1096_broadcast_cascade_every_member.py`. No config field. Contract `prompts/bf-1096-broadcast-cascade-reaches-every-member.md`.
- **The Captain sees.** "What do you all think?" in a room of five gets one answer from each member, also after a status round in which everyone agreed. AD-1428 S3 takes no reading on broadcast cascade rounds; with conversation trust on, agreeing replies are credited under the existing per-turn cap.

```

### Q-K2: `DECISIONS.md` (base `:9-12`; the entry goes above whatever `### ` heading is first; commit C2)

SEARCH:
```markdown
---

## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
---

## Era V — Civilization (Phases 31-36)

### BF-1096 -- a broadcast turn hears every member once; a decline counts as heard (YYYY-MM-DD, #2214)
- **The rule.** In AD-963a's broadcast mode a member asked has been heard, whether it replied or declined, and is not asked again. Broadcast cascade rounds read no convergence window; the turn ends when every member has been heard or a round asks nobody. Round 0 and discussion rounds keep the AD-915 gate.
- **Why.** AD-963a's ratified text calls the convergence stop wrong for a broadcast, and BF-1079 kept the every-member-once bound. Counting a decline as heard keeps that bound at one ask per member; asking a member who declined again would let one who always declines hold the turn.
- **Limits.** No config flag (`broadcast_terminator_enabled` already turns broadcast mode off). AD-1428 S3 takes no reading on broadcast cascade rounds.

```

## 10. PR body paragraph

> **BF-1096 (#2214): a broadcast question is answered by every member once.** AD-963a's broadcast mode ("what do you all think?") is meant to ask every member of a group room once, but each cascade round went through the AD-915 convergence gate and a round with no reply ended the turn, so agreeing replies or one `[NO_RESPONSE]` left members unheard (the #2209 reviewer measured 4 of 5, and 1 of 5 on a thread that had agreed). `_fan_one_round` now takes `convergence_gated` and `_dispatched`: broadcast cascade rounds skip the gate, every member asked counts as heard (a decline included), the cascade goes on while a round asked someone (at most one round per member), and the round after one with no reply answers the last round that had replies or the Captain's question. Round 0, discussion rounds and directed turns keep the gate; AD-1428 S3 takes no reading on broadcast cascade rounds. Seven new tests (eight cases); no existing assertion pinned the early stop, so none is rewritten. No config field, schema or public signature changes. Refs #2214.

## 11. What this does not change

- `cognitive/chat_facilitator.py` (`facilitate`, `is_converged`, `rank`), `cognitive/independent_convergence.py`, `config_models/experience.py`, `config/system.yaml`, `routers/threads.py` and the endpoint's response shape.
- Round 0's gate (BF-1093's rule included), the discussion cascade (AD-935's round cap, AD-951 hand-offs, AD-961 extensions, BF-1079's exemption), AD-963b's weight tilt, AD-956's cap override, the AD-970 kickoff's round 0, `_build_session_history`, AD-958's crediting code.
- The kickoff's opener is still not seeded into `broadcast_spoke` (as before); a kickoff classed broadcast still offers the opener a cascade turn.
- Earlier tracker entries (BF-1093's `PROGRESS.md` and `DECISIONS.md` text says every cascade round stays gated); they are append-only history, and this entry narrows the rule for broadcast rounds.
- **Shared files:** `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2, D6); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (BF-1093's contract records that the Bug Tracker holds no BF-108x or BF-109x rows). No new AD.

## 13. Acceptance criteria

- [ ] A broadcast in a room of five whose members give the same reply is answered by each member once, with an empty history and with an agreed one (T1, T2).
- [ ] A member who declines is asked once and the rest are heard; after a round with no reply the next trigger is the last round with replies or the Captain's question; an all-decline cascade round adds no S1 round end and round 0 keeps its seed entry with or without a reply (T3 `[1, 2, 3, 4]`, T4 `[0, 1, 2, 3, 4]`, T7 `[0]`).
- [ ] Discussion cascades stay gated (T5); a broadcast that mentions a member keeps round 0's gate (T6).
- [ ] M1 to M12 killed as section 6 states; results recorded with the C1 tree id and the three files' sha256.
- [ ] F1, F2 and F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] No config field, persisted schema or public signature changed; only the three C1 paths and the four C2 paths staged.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:124-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** Two keyword-only arguments with defaults that keep every other caller as it is; the out-parameter follows `_semantic_replies`; no private attribute across a module boundary (the test monkeypatches `thread_fanout._fan_one_round` in its own module's namespace, as BF-1093's N4 and S3's T23 do); tests are order-independent (each builds its own store under `tmp_path`); boundary cases: empty and agreed history, a decline mid-turn, in round 0 and from everyone, a mention, discussion mode.

**Counts for the build script:** 13 `Q-` headings (Q-1 to Q-11, Q-K1, Q-K2): 12 SEARCH/REPLACE blocks and 1 new file (Q-11). Staged paths: C1 3 (`src/probos/routers/thread_fanout.py`, `tests/test_bf1096_broadcast_cascade_every_member.py`, `tests/test_bf1093_captain_turn_converged_chat.py`); C2 4. Tests: 7 new functions, 8 collected cases (T5 has 2); 0 renamed or rewritten (Q-10 edits a module docstring only). Mutants: 12, 12 expected killed.

## 14. Verified Against Codebase (2026-12-21; main `0a9c0a363` as read in `G:\tmp\main-read-0a9c0a363`)

```
src/probos/routers/thread_fanout.py:76          _CONVERGENCE_WINDOW = 12 (cited by the issue; unchanged)
src/probos/routers/thread_fanout.py:141-162     _BROADCAST_CUE_RE ("you all|y'all|everyone|...") and classify_broadcast
src/probos/routers/thread_fanout.py:183-190     crew_agent_participants -> is_crew_agent (crew_utils.py:58-76: architect, scout, counselor, operations_officer, ...)
src/probos/routers/thread_fanout.py:252-289     mention set from captain_body (leading mentions, find_mentions); mentioned = cl in mention_callsigns or addressed
src/probos/routers/thread_fanout.py:545-568     _fan_one_round signature; captain_turn :565; independent_convergence :566; _independence_readings :567 (Q-1 anchor :565-568)
src/probos/routers/thread_fanout.py:584-591     captain_turn and independent_convergence docstring paragraphs (Q-2 anchor :588-591)
src/probos/routers/thread_fanout.py:592-594     candidate_pool; if not candidate_pool: return []
src/probos/routers/thread_fanout.py:607-650     S3 comment; from_config(broadcast=...) :612-616; recent_agent_msgs :620-623; BF-1093 gate :624-630 (Q-3 anchor); speaking_order :631; S3 :633-650
src/probos/routers/thread_fanout.py:758-759     a stopped agent returns _declined
src/probos/routers/thread_fanout.py:1049-1051   [NO_RESPONSE] or empty -> _declined
src/probos/routers/thread_fanout.py:1121-1135   _maybe_force_describe_frame; gather over speaking_order; replies drop _declined; _semantic_replies.extend (Q-4 anchor :1121-1123)
src/probos/routers/thread_fanout.py:1243        return replies (the only top-level return after :594 in _fan_one_round)
src/probos/routers/thread_fanout.py:1246-1303   _record_conversation_trust (conversation_trust_enabled gate; max_outcomes 4)
src/probos/routers/thread_fanout.py:1606-1612   group_chat_fanout docstring (Q-5 anchor :1608-1611; the em dash on :1607 is outside it)
src/probos/routers/thread_fanout.py:1690        broadcast_weights = policy_on and turn_mode == "broadcast"
src/probos/routers/thread_fanout.py:1721-1723   round0_trigger_speaker "Captain" or the opener's callsign
src/probos/routers/thread_fanout.py:1729-1748   _independence_readings; round 0 call; captain_turn=opener_id is None :1744 (Q-6 anchor)
src/probos/routers/thread_fanout.py:1752-1762   cascade comment (Q-7 anchor :1757-1760)
src/probos/routers/thread_fanout.py:1794-1811   broadcast_mode; broadcast_spoke seed; last; while True; if not spoke_ids: break (Q-8 anchor :1798-1811)
src/probos/routers/thread_fanout.py:1838-1858   _exclude = broadcast_spoke; broadcast bound len(broadcast_spoke) >= len(agent_ids); discussion cap
src/probos/routers/thread_fanout.py:1860-1892   trigger; cascade call (no captain_turn); except: break; if not nxt: break; bookkeeping (Q-9 anchor)
src/probos/routers/thread_fanout.py:1893-1912   trust, corrections, S1 record(round_ends=...), S3 record
src/probos/routers/thread_fanout.py:1750        round_ends = [len(semantic_replies)] (re-read 2026-12-21 round 1: seeded unconditionally)
src/probos/routers/thread_fanout.py:1888        round_ends.append(len(semantic_replies)) after `if not nxt: break` (re-read round 1)
src/probos/routers/thread_fanout.py:1899-1907   _shadow = getattr(runtime, "deliberation_shadow", None); record() when not None and no task_id; no replies guard (re-read round 1)
src/probos/cognitive/deliberation_metrics.py:66-70    reply_spread -> None for fewer than two texts (re-read round 1)
src/probos/cognitive/deliberation_metrics.py:97,120-125  ends clamped; round_count=len(ends); round0_spread over pairs[:ends[0]]; first_converged_round = first k with _converged(ends[k]) (re-read round 1)
src/probos/cognitive/chat_facilitator.py:359-376  facilitate: converged -> mentioned only :370-372; cap applies to others :373-376
src/probos/cognitive/chat_facilitator.py:338-357  is_converged (min messages, min agents, mean Jaccard >= threshold)
src/probos/config_models/experience.py:453,456-457,514-515,523,563,576,592,606  cap 0; min 4 / 2; reactivity False; max_agent_rounds 2; next-speaker False; broadcast_terminator False; turn_mode_policy False; scale_aware False; independent_convergence "off"
config/system.yaml:2493,2503,2537,2543-2544     reactivity true; cap 1; broadcast_terminator true; scale-aware threshold 5 (cited by the issue; not re-read here)
pyproject.toml:184                              asyncio_mode = "auto"
tests/test_bf1093_captain_turn_converged_chat.py:1-7,9-98  module docstring (Q-10 anchor :5-7); imports and _env pattern reused by Q-11
tests/test_ad963a_broadcast_terminator.py:95-181  distinct replies; broadcast every-member-once; discussion cap; flag off
tests/test_ad963b_broadcast_weight_tilt.py:146-202  distinct replies; broadcast tests with the policy on and off
tests/test_bf1079_same_round_addressee.py:26-53,121-131  _GATED_ROOM, _QUIET_FIVE, _tracked; broadcast keeps every member once
tests/test_bf1057_s2b_handoff_parsers.py:297-309  directed turn with the policy on (discussion mode)
tests/test_ad1378_s0_turn_provenance.py:339-354  two _fan_one_round calls; captain_turn on round 0 only
tests/test_ad933_group_chat_escalation.py:683-694  terminator False; spy passes **kwargs
tests/test_ad1428_s3_independent_convergence.py:652-668  T23 spy reads kwargs and passes them on
tests/test_ad1428_s1_deliberation_shadow.py:602-619  C16 spy passes **kwargs
tests/test_ad1343_agent_stop.py:1275-1291      direct _fan_one_round call (broadcast=True, the tilt)
tests/test_ad1346_admission_shadow_routing.py:93,141-144  load_config(system.yaml); direct _fan_one_round call
tests/test_ad1428_s2_credit_census.py:29-33,100-104  credit methods; AD-958 row pending the Captain
DECISIONS.md:7247                               AD-963a: convergence stop "wrong for a BROADCAST"; EACH member answers once
DECISIONS.md:320                                BF-1079 heading
DECISIONS.md:9-13                               --- / blank / ## Era V -- Civilization (Phases 31-36) (em dash in the file) / blank / ### BF-1097 ...
PROGRESS.md:1-3                                 # ProbOS Progress / blank / **BF-1092 (2026-12-21) ...
scripts/gen_ad_ledger.py:124-132                status patterns (cited from the request; not re-read here)
prompts/bf-1097-hearing-ui-validation-gaps.md:549  BF-1096 went to #2214 first
docs/research/reference-projects.md:46          AutoGen last reviewed 2026-11-02
```

## 15. Absence Verified (2026-12-21)

```
A1  CLAIM: no existing test asserts that a broadcast cascade stops on convergence or on a decline
    RUN:   Grep "broadcast_terminator_enabled|classify_broadcast|broadcast_mode|broadcast_spoke" in tests/ (6 files);
           read every broadcast case in them; Grep "load_config\(|system\.yaml" and "ProbOSRuntime\(|from_yaml|safe_load"
           over test files by name globs that cover all 45 fan-out test files
    FOUND: broadcast cases at ad963a:130, ad963b:162,177, bf1079:121-131 (distinct replies, no decline);
           bf1057:297 is directed; the only system.yaml loader among the 45 calls _fan_one_round directly
    HOLDS: yes

A2  CLAIM: the names convergence_gated, round0_dispatched, trigger_round and the _dispatched argument are new
    RUN:   Grep "convergence_gated|\b_dispatched\b|round0_dispatched|trigger_round" in src/, tests/, scripts/
    FOUND: tests/test_ad1343_agent_stop.py:1097 defines a test-local helper _dispatched(bus) (another scope);
           nothing else
    HOLDS: yes

A3  CLAIM: _fan_one_round has no top-level return between building speaking_order and the dispatch
    RUN:   Grep "^    return" in thread_fanout.py
    FOUND: :1243 is the only hit in :545-1243 (others are outside the function)
    HOLDS: yes; _dispatched is filled for every round that reaches the dispatch

A4  CLAIM: no test or script reads the text of the edited comments and docstrings
    RUN:   Grep "thread_fanout\.py" in tests/ and scripts/; read the AST census at ad1378:339-354
    FOUND: census item 5's readers (registries keyed by function, file lists, getfile, a keyword census, prose line
           references in docstrings)
    HOLDS: yes

A5  CLAIM: no S1 or S3 test runs broadcast mode
    RUN:   A1's Grep (no hit in test_ad1428_s1_* or test_ad1428_s3_*); GroupChatConfig default broadcast_terminator_enabled
           False (experience.py:563)
    FOUND: none
    HOLDS: yes

A6  CLAIM: the new test file name is free
    RUN:   Glob tests/test_bf1096*
    FOUND: no files
    HOLDS: yes

A7  CLAIM (2026-12-21, round 1): group_chat_fanout reaches the S1 record when no member replied (T7)
    RUN:   Grep "^\s+return\b" in thread_fanout.py (base); Grep "deliberation_shadow" in thread_fanout.py (base)
    FOUND: returns at :1619 (before round 0) and :1912 (the end) only, in :1606-1912; deliberation_shadow read at :1899 only
    HOLDS: yes; the record at :1901-1904 is not conditional on replies
```

## 16. Prior Art and Blind Spots

- **Internal.** #897 item 2 ("Completeness vs convergence", the design AD-963a built); AD-963a (`DECISIONS.md:7247`); BF-1079 (`DECISIONS.md:320`, the broadcast bound); BF-1093 (round 0's empty window, reused here); AD-1428 S3 (`_open_order` is the same "room that has not converged" order).
- **External (one search, 2026-12-21).** AutoGen AgentChat's `RoundRobinGroupChat` bounds a round-robin by a turn count (`max_turns`), with content stops as separate termination conditions checked after each reply ([termination tutorial](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html), [teams reference](https://microsoft.github.io/autogen/0.4.9/reference/python/autogen_agentchat.teams.html); read through the search summary, not fetched). We adopt the same split: a broadcast is bounded by the member count, and the content stop (convergence) is not applied to it. `docs/research/reference-projects.md`: AutoGen last reviewed 2026-11-02, interval 180 days per BF-1093's contract, not overdue on 2026-12-21; row update: none needed. No overdue project was searched.
- **Blind spots, each decided.** (1) A member stopped by AD-1343 returns a decline (`:758-759`), so it counts as heard and is not asked again: kept (the bound needs it). (2) An AD-1346 admission refusal is a shadow decision that blocks nothing (`:756-757`): no effect. (3) A round that raises still ends the cascade (`:1879-1884`): kept. (4) More replies in a broadcast mean more AD-958 credit candidates, bounded by `conversation_trust_max_outcomes` per fan-out; the Captain's pending AD-958 decision is untouched. (5) Shadow S3 loses readings of broadcast cascade rounds, which measured a stop broadcast mode does not apply. (6) A broadcast in a small room (AD-956 advisory, cap off) asks every member in round 0 and so rarely reaches the cascade; unchanged. (7) A kickoff classed broadcast still leaves the opener out of `broadcast_spoke` (section 11): considered, not taken here (outside #2214).
