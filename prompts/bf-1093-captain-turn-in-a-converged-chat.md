# BF-1093 (#2209): a Captain question in a converged group chat is answered when it addresses no member

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-21
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-21: review round 1 of the candidate found two documentation claims (F1's coverage; the directed-turn wording in enforce) and one separate defect; this revision corrects the two and records where the third goes (a new issue, section 4 item 3). That revision changed the text of Q-K1 (the directed-turn sentence). Review round 2 found two documentation regressions of that revision (a ledger status word in the tracker text; this note's own assurance that no block changed), and this revision corrects both: the directed-turn phrase now reads "may still let other members speak" in D1, the brief, Q-K1, the PR paragraph and blind spot 1.
**Status:** ready to build. Nothing in this contract was executed while drafting it: no pytest, no python. The expected counts in the tests were derived by reading; the executed oracle and the mutation campaign run later in separate calls, and a count that differs is a hard stop to the Architect. **Owning issue:** #2209 (BF-1093). Commit bodies end with `Refs #2209.`
**Base:** main `b36f50ccea4d44226133ffe70cb53dbd9ff41e8d` (holds AD-1428 S3), read in `G:\tmp\main-read-b36f50cce`. #2211 (BF-1094) touches none of this item's files except `PROGRESS.md` and `DECISIONS.md`; Q-K1 and Q-K2 anchor on the file headings.
**Number:** BF-1093, from #2209 (its enumeration of 2026-12-20 22:08Z). No new AD.
**Kind:** one slice: one source file, three changed test files, one new test file, two trackers. One review, one gate, one PR.
**Estimated size:** 2 blocks in `src/probos/routers/thread_fanout.py` (about 8 added lines, one condition), 4 blocks in 3 test files, 1 new test file (4 tests), 2 tracker blocks.
**Estimated tests:** 4 new (N1 to N4). Rewritten: T25 of AD-1428 S3 (1 node, renamed), `test_fanout_converged_thread_suppresses` of AD-915 (1 node, renamed), `test_substantive_convergence_preserves_trust_and_mention_override` of AD-958 (1 function, 20 parametrized nodes, name kept). No test removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, tracker, commit or PR text, this contract) holds the three banned stems; existing code names in the test files are values, not prose. The one non-ASCII character in the contract is the em dash of the existing `DECISIONS.md` heading that Q-K2 anchors on.

## 1. Problem

A group chat whose last agent messages agree (mean pairwise word overlap at or above the facilitator's threshold) gives no reply to the Captain's next question unless that question addresses a member. Read on `b36f50cce`:

| Step | Where | What it does |
|---|---|---|
| Round 0 window | `thread_fanout.py:1723-1740` | round 0 is called with `before=captain_msg.created_at` (`:1730`) and `captain_turn=opener_id is None` (`:1737`) |
| The gate's input | `thread_fanout.py:597`, `:619-623` | `prior = store.list_messages(..., before=before)`; `recent_agent_msgs` are the agent rows among the last `_CONVERGENCE_WINDOW` (12, `:76`) messages before the Captain's; `facilitator.facilitate(signals, recent_agent_msgs)` |
| The gate | `cognitive/chat_facilitator.py:370-372` | `if converged: return FacilitationResult(speaking_order=list(mentioned), ...)`: only mentioned members speak |
| Small rooms too | `thread_fanout.py:1684-1696` | AD-956's advisory mode widens only the per-turn cap; its comment says the round stays convergence-gated |
| The stop | `thread_fanout.py:1801-1804`, `:1758` | `if not spoke_ids: break` when reactivity is on; with reactivity off there is no cascade at all |

Reach: `POST /api/threads/{thread_id}/messages` (`routers/threads.py:594` calls `group_chat_fanout`). `config/system.yaml` sets `agent_reactivity_enabled: true` (`:2493`), `max_speakers_per_turn: 1` (`:2503`), `scale_aware_facilitation_enabled: true` (`:2543`) and `conversation_trust_enabled: true` (`:2552`). After a status round in which every member says the same thing, the next unaddressed Captain question gets nobody.

**Origin (found in this call).** This was AD-915's designed behaviour, not an accident: its build prompt's test 18 (`prompts/archive/ad-915-turn-taking-facilitator.md:470`, `test_fanout_converged_thread_suppresses`) and its DECISIONS entry (`DECISIONS.md:7798`: "convergence is single-turn suppression, not a self-feeding loop") were written when the Captain's turn was the only round, so suppressing the next Captain turn was the only way an exchange could stop. AD-935 later added the agent cascade, bounded by `max_agent_rounds` and gated per round (`thread_fanout.py:1745-1755`); since then the round-0 suppression of a Captain turn stops nothing the cascade does not already stop, and only silences the Captain. AD-915 is an Architect-drafted AD; no Captain decision on record asks for the silence (`DECISIONS.md:7790-7798` read whole).

**Pinned by three tests on main** (section 9 rewrites each):
- `tests/test_ad915_turn_taking_facilitator.py:441-466` asserts `replies == []` for an unaddressed turn after four agreeing messages.
- `tests/test_ad958_conversation_trust.py:420-430` (inside the 20-node `test_substantive_convergence_preserves_trust_and_mention_override`, `:320-465`) asserts the second, unaddressed turn returns `[]`.
- `tests/test_ad1428_s3_independent_convergence.py:682-705` (T25) asserts `(0, 0)` replies and calls, with the note at `:697-703` "rewrite T25 in the same change".

## 2. Decisions

**D1, the repair (Delegated AD Execution Mode: options ranked).**

| Option | What changes | Correctness | Safety | Compatibility | Architectural fit | Reversibility | Validation cost |
|---|---|---|---|---|---|---|---|
| **(b) chosen:** round 0 of a Captain turn that addresses no member is facilitated as a room that has not converged (the gate gets an empty window) | only turns that get zero replies today | settles the defect as stated ("no reply unless it addresses a member") | the per-turn cap, `[NO_RESPONSE]` thinning, `max_agent_rounds` and the cascade's gate are untouched | inverts 3 assertions (the three pins above); a directed turn on a converged thread keeps its existing gate behaviour (the addressee alone when the S3 assessor is off or in shadow; in enforce S3 may still let other members speak, as T25 shows), so AD-915's `:469-491` and AD-958's third turn (`:432-446`) stay as they are | one condition at the gate's input; reuses the order AD-1428 S3 already names for "a room that has not converged" (`thread_fanout.py:606-608`, `:627`) | revert one condition | 4 new tests, 3 rewrites |
| (a) the issue's: round 0 of every Captain turn is facilitated as not converged | also adds voices to a directed turn on a converged thread (addressee first, then others under the cap) | settles the defect; also changes a turn that already gets its answer | same | inverts 5 assertions (adds AD-915 `:485-491` and AD-958 `:442-446`) | equally small | same | slightly more |
| (b-late) keep the gate's read, then dispatch the not-converged order when the result is empty | as (b) for dispatch | as (b) | as (b) | as (b) | worse: AD-1428 S3 would still assess and store a converged reading (`thread_fanout.py:626-643`) for a round whose order the gate no longer decides, so shadow rows would show `continued 0` for turns that ran on | same | same |
| (c) the gate reads only agent messages after the latest Captain message, in every round | round 0 as (a); cascade rounds no longer see the agreement before the Captain's turn | settles round 0, but changes when every cascade with history stops | widens AD-935's stop | changes S1 and S3 windows and every cascade over a thread with history | larger contract change | harder | larger |
| (d) round 0 reads the window including the Captain's message (`before=None`) | nothing useful | does not settle it: the gate keeps only `role == "agent"` rows (`:621`), so the agreeing rows still converge; and the Captain's message would enter its own session history (`:598-600`, AD-914) | n/a | breaks AD-914's history | n/a | n/a | rejected |

Ranked: (b) > (a) > (b-late) > (c) > (d). (b) is chosen: it changes only the silent case, keeps AD-915's directed-turn rule and keeps AD-1428 S3's round-0 reading reachable (a directed Captain turn on a converged thread is still read, assessed and, in enforce, opened up; `round0=before is not None`, `:639`).

**D2, the switch.** `captain_turn` is already True for round 0 of a Captain-opened fan-out and for no other call (`thread_fanout.py:1737`, the cascade call `:1857-1871` passes none, default False `:565`); `tests/test_ad1378_s0_turn_provenance.py:339-354` pins exactly that. (b) reads it a second time; "addresses a member" is `SpeakerSignals.mentioned` (`thread_fanout.py:286-289`: an `@`-mention in the turn), the same set the gate honours. A new parameter would duplicate a fact the function already has.

**D3, no config flag.** The flags beside this code (`scale_aware_facilitation_enabled`, `turn_mode_policy_enabled`, `agent_reactivity_enabled`, `broadcast_terminator_enabled`, `independent_convergence`; `config_models/experience.py:514`, `:523`, `:563`, `:576`, `:592`, `:606`) each gate a new behaviour that shipped off. This is a defect repair: the old behaviour (the Captain asks, nobody answers) is not one an operator would choose, a flag would add a config field (facade and profile checks) and a branch that keeps the defect, and the change is reversible by revert. `docs/development/engineering-principles.md` sets no flag rule beyond "every field has a default" (searched for "flag": one unrelated hit, `:56`).

**D4, Captain conditions.** None met. No public API changes (`group_chat_fanout`'s signature is unchanged; `_fan_one_round` is private), no persisted schema (the S3 table keeps its columns), no security control, no spending decision, no OSS/commercial boundary. Two facts the PR states plainly: (1) the change reverses AD-915's designed suppression (section 1, Origin); (2) with `conversation_trust_enabled: true` in `system.yaml`, an answered unaddressed turn whose replies agree is credited by AD-958 as any other turn is (`thread_fanout.py:1239-1299`, bounded by `conversation_trust_max_outcomes`); on a thread that had not converged this already happens today, so no new crediting path is added.

**D5, AD-1428 S3.** After (b) an unaddressed Captain turn gives no round-0 reading (its gate never reads converged); a directed one still does. T25 is rewritten to show both, in shadow and enforce (Q-3). `cognitive/independent_convergence.py:22-24` ("round0 is True for the first round of a fan-out, whose window ends before the message that opened it") stays true and is not edited.

Heavier designs rejected (one line each): a per-thread "new topic" detector (not needed: a Captain turn is the topic boundary already); moving the round-0 decision into `ChatFacilitator` (it would need to know about Captain turns, a router concept); option (c) (section above).

## 3. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Subjects carry no `AD-` or `BF-` token; every body ends with `Refs #2209.`. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

0. **C0, the contract.** Subject: `Build prompt for a Captain question in a converged group chat (#2209)`. Path: `prompts/bf-1093-captain-turn-in-a-converged-chat.md`.
1. **C1, the repair and its tests** (one commit: T25's first assertion inverts with the source line). Apply Q-1 to Q-7. Run F1 and F2 (section 7). Subject: `A Captain question that addresses no member is answered after the room agreed (#2209)`. Body: the gate's empty window for an unaddressed Captain turn; the three rewritten pins; the four new tests. Paths: `src/probos/routers/thread_fanout.py`, `tests/test_bf1093_captain_turn_converged_chat.py`, `tests/test_ad1428_s3_independent_convergence.py`, `tests/test_ad915_turn_taking_facilitator.py`, `tests/test_ad958_conversation_trust.py`.
2. **C2, the trackers.** Apply Q-K1 and Q-K2 (replace `YYYY-MM-DD` with the commit date), regenerate the ledger pair with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`; run F3. Subject: `Trackers: a Captain question in a converged group chat (#2209)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
3. **One Diff Reviewer round** over C1 and C2 (section 8), then the gate (section 7), then the PR (section 10).

**May not:** edit `cognitive/chat_facilitator.py`, `cognitive/independent_convergence.py`, `config_models/`, `config/system.yaml`, the cascade loop of `group_chat_fanout`, or any test other than the four blocks named.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once after normalising line endings; a count in N1 to N4, T25 or the AD-958 rewrite that differs from section 9; a mutant marked killed in section 6 that survives; any focused test red outside the changed nodes (section 5 names the files that can change).

## 4. Check: the consumer census

Enumerated in this call on `b36f50cce` (each search named):

1. **Files naming the fan-out or the gate.** Grep `group_chat_fanout|_fan_one_round|\.facilitate\(|is_converged|ChatFacilitator` in `tests/`: 49 files, of them 47 test files and 2 data files (`ad1343_seam_registry.py`, `file_durations.json`).
2. **A converged history before a Captain turn needs at least four agent rows from at least two members in the 12-message window** (`experience.py:456-457`, `thread_fanout.py:76`). Seeds: Grep `role="agent"` in those 47 files: 10 files (`test_ad1275_sink_side_composition.py`, `test_ad1357_context_manifest.py`, `test_ad1378_s0_entry_points.py`, `test_ad1428_s3_independent_convergence.py`, `test_ad791_chat_threads.py`, `test_ad914_group_chat_fanout.py`, `test_ad915_turn_taking_facilitator.py`, `test_ad935_group_reactivity.py`, `test_ad963b_broadcast_weight_tilt.py`, `test_ad970_agent_kickoff.py`); every hit read. Only `test_ad915:441` and `:469` and S3 T25 (`:690-693`) seed a converging history before a Captain fan-out; the others seed one member, fewer than four rows, a kickoff opening, or call `is_converged` directly. A non-literal `role=` argument: Grep `append_message\([^)]*role=[a-z_]` (multiline) in `tests/`: 2 hits, both in files outside the 47.
3. **A second Captain turn after a fan-out on the same thread** (the other way to reach a converged history). Found by reading: `test_ad958_conversation_trust.py:420-446` (pins the defect, rewritten), `test_ad933_group_chat_escalation.py:567-645` (the first turn's four rows do not converge as the gate reads them, `:598-599`; its 4 replies are unchanged by (b)), `:1757-1806` (two prior agent rows, below the minimum). The other files were not read whole for this shape. F1 names 28 files (27 base files plus the new one); 24 of them are among the 47 reader test files, and the other 23 reader test files run only in the whole gate, where a red is a gate failure. Those 23, by group (re-enumerated 2026-12-21 in the candidate `G:\tmp\bld-bf1093`): (i) name only, no fan-out run (`test_storage_gate_owner_scope.py`, `test_bf938_episode_source_guard.py`, `test_bf868_erasure_declared_fields.py`, `test_ad1427_s2b1_settle_and_retraction_rule.py`, `test_ad975_turn_taking_self_knowledge.py`: the episode source string or a docstring); (ii) `is_converged` called directly, no fan-out (`test_ad1275_sink_side_composition.py`, `test_ad791_chat_threads.py`); (iii) a direct `_fan_one_round` call with the default `captain_turn` False (`test_ad1346_admission_shadow_routing.py:141`), so the changed branch is unreachable; (iv) one Captain fan-out per call site on a thread with no literal agent seed beyond those search 2 read (`test_ad1156_plan_mode_scope.py`, `test_ad1192_owned_steps_dm.py`, `test_ad1293_turn_record_reaches_episode.py`, `test_ad1357_context_manifest.py`, `test_ad948_group_intent_tag_strip.py`, `test_bf1057_s2b_handoff_parsers.py`, `test_bf790_fanout_denial_not_retried.py`, `test_bf932_s1_scene_refresh_background.py`, `test_ad916_chat_file_sharing.py`, `test_ad933a_group_episode.py`, `test_ad933b_group_image_gen.py`, `test_ad967_room_roster.py`, `test_ad977_group_recall.py`, `test_ad978_group_perception.py`, `test_ad986a_987_group_memory_enrichment.py`): their call sites were read, not every test body, so a converged history from a second turn inside one test is ruled out by the call sites' spacing, not by reading. Their window before round 0 holds at most the seeds search 2 read, so (b) adds speakers only where the gate read converged, which search 2 found nowhere in them. Review round 1 also found that broadcast questions on a converged thread still stop early in the cascade (1 of 5 members with this repair, 0 of 5 without, the reviewer's in-memory probe); the cascade is outside this slice (D1, section 11), so it is filed as its own issue, not repaired here.
4. **Direct callers of `_fan_one_round`**: `test_ad933_group_chat_escalation.py:1358`, `test_ad1343_agent_stop.py:1279` and `test_ad1346_admission_shadow_routing.py:141` each pass no `captain_turn` (default False): unchanged. (The last two were added after review round 1.)
5. **Source and AST readers of `thread_fanout.py`**: Grep `thread_fanout\.py` in `tests/` and `scripts/`: `test_ad1378_s0_turn_provenance.py:341` (the `captain_turn` census, unchanged: still only round 0 passes it), `ad1343_seam_registry.py:28,53,103,215` (seams in `_send_one_impl`, not touched), `test_ad1156_plan_mode_learning.py:946`, `test_ad1248_slice_b.py:261` (an exemption register keyed by function), `test_ad1346_admission_service.py:648,661,681` and `test_bf791_bf792_bypass_egress.py:348` (file lists of the egress census), `test_ad1428_s2_credit_census.py:33`, `test_ad933_group_chat_escalation.py:313,744,829` (`inspect.getfile` checks). `docs/development/architecture-baseline.yaml` holds no `thread_fanout` entry.

**What the change can alter:** the three pinned assertions (rewritten), and any test of the 47 that reaches a Captain round 0 over a converged history unaddressed (none found beyond the three).

## 5. Check: what each new and rewritten test proves

| Test | Proves |
|---|---|
| N1 | an unaddressed member answers in round 0 after four agreeing messages (the defect) |
| N2 | round 0 keeps `max_speakers_per_turn` |
| N3 | a turn that addresses a member stays gated: the addressee alone |
| N4 | the cascade round after it is attempted and stays convergence-gated: `[(True, 2), (False, 0)]` |
| T25 (rewritten) | AD-1428 S3: an unaddressed turn answers under the cap in shadow and enforce with no reading; a directed turn keeps S3's round-0 behaviour (shadow: the addressee alone and one stored reading `round0 1, window 4, (0, 0)`; enforce: two replies and `(0, 1)`) |
| AD-915 rewrite | the same as N1 on AD-915's own minimal runtime (no config: cap off, reactivity off) |
| AD-958 rewrite | the second, unaddressed turn is answered by all four and credited as the first was; the third, directed turn still reads the substantive agreement (only the addressees answer), as before |

**Campaign of record:** record the C1 tree id and the sha256 of the five C1 files with the oracle and mutation results; a later Builder whose files match does not repeat section 6.

## 6. Mutation table (run on the C1 tree; each mutant alone, then reverted)

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M1 | Q-2 | the two-line branch removed (`if captain_turn and ...: recent_agent_msgs = []`) | N1, N2 (0 replies), T25 unaddressed, AD-915 rewrite, AD-958 rewrite |
| M2 | Q-2 | `and not any(s.mentioned for s in signals)` removed (option a) | N3 (4 replies), T25 shadow directed (2, not 1), AD-958 third turn (4, not 2) |
| M3 | Q-2 | `captain_turn and` removed (every unaddressed round gets an empty window) | N4 (round 1 answers: `(False, 2)`) |
| M4 | Q-2 | `captain_turn` replaced by `before is not None` | none: survives, accepted. It differs only for an AD-970 kickoff's round 0, and a kickoff opens a new thread whose window before the opening is empty (`proactive.py:4854-4857`), so no reachable history converges there |
| M5 | Q-2 | `not any(...)` becomes `not all(...)` | N3 (one of four mentioned: window emptied, 4 replies), T25 shadow directed |
| M6 | Q-2 | `not any(...)` becomes `any(...)` (inverted) | N1 (0 replies), N3 (4 replies) |
| M7 | Q-2 | the condition reads `addressed_callsigns` instead of `signals` (`if captain_turn and not addressed_callsigns`); round 0 passes none, so every Captain turn is emptied | N3, T25 shadow directed |
| M8 | Q-2 | the branch also turns the cap off for that facilitator (`max_speakers_override=0`) | N2 (4, not 2), T25 unaddressed (4, not 2) |
| M9 | thread_fanout.py `:626` | `if result.converged and independent_convergence is not None` becomes `if independent_convergence is not None` | T25 unaddressed (rows appear) |
| M10 | thread_fanout.py `:1857-1871` | the cascade call passes `captain_turn=True` | N4 (round 1 answers), `test_ad1378_s0_turn_provenance.py::test_only_the_captains_round_zero_passes_captain_turn` |
| M11 | thread_fanout.py `:639` | `round0=before is not None` becomes `round0=False` | T25 directed (`round0 0`) |

10 of 11 expected killed; M4 is the one accepted survivor (reason in its row). M9 and M11 mutate lines this change does not edit; they show T25's rewrite still guards S3's behaviour.

## 7. Focused commands, gate

Single-process windows, from the worktree root:

- **F1 (C1), the slice and its neighbours:** `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1093_captain_turn_converged_chat.py tests/test_ad1428_s3_independent_convergence.py tests/test_ad915_turn_taking_facilitator.py tests/test_ad958_conversation_trust.py tests/test_ad1428_s1_deliberation_shadow.py tests/test_ad1428_s2_credit_census.py tests/test_ad1378_s0_turn_provenance.py tests/test_ad1378_s0_entry_points.py tests/test_ad914_group_chat_fanout.py tests/test_ad933_group_chat_escalation.py tests/test_ad935_group_reactivity.py tests/test_ad951_next_speaker_selection.py tests/test_ad955_room_awareness.py tests/test_ad956_scale_aware_facilitation.py tests/test_ad958a_exploration.py tests/test_ad958c_peer_correction.py tests/test_ad961_cascade_extend.py tests/test_ad963a_broadcast_terminator.py tests/test_ad963b_broadcast_weight_tilt.py tests/test_ad970_agent_kickoff.py tests/test_bf1079_same_round_addressee.py tests/test_bf636_empty_result_thinning.py tests/test_bf866_artifact_channel_seams.py tests/test_ad1343_agent_stop.py tests/test_ad1346_admission_service.py tests/test_bf791_bf792_bypass_egress.py tests/test_ad1156_plan_mode_learning.py tests/test_ad1248_slice_b.py -q -n 0`
- **F2 (C1), architecture:** `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no config field, store or registry changes, so no config facade, profile or store registry check applies).
- **F3 (C2):** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check`, then `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`
- `git diff --check` before each commit.

Why these: the changed files; every file of census search 2 and 3 that runs a fan-out, except `test_ad1357_context_manifest.py` (its seed was read in search 2 and cannot converge; it runs in the gate); the `captain_turn` census (`test_ad1378_s0_turn_provenance.py`); the seam, egress and credit censuses that read `thread_fanout.py` (search 5); AD-956 (small rooms), AD-935, AD-951, AD-961, AD-963 and BF-1079 (cascade and turn rules beside the gate). F1 names 28 files: 24 of the 47 reader test files of census search 1, the new file, and 3 readers of `thread_fanout.py` by search 5 (`test_ad1428_s2_credit_census.py`, `test_ad1346_admission_service.py`, `test_bf791_bf792_bypass_egress.py`). The other 23 reader test files run only in the gate, grouped and justified in section 4 item 3; a red there is a gate failure.

**Gate (main session):** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1093 --receipt logs/gates/bf-1093.receipt.json`, at the count **Gate workers** sets, after `--preflight-only` against the committed candidate.

## 8. Review brief (one round over C1 and C2)

"#2209: in a group chat whose last agent messages agree, a Captain question that addresses no member got no reply, because round 0's convergence gate reads the window before the Captain's message and lets only mentioned members speak. The change gives the gate an empty window for round 0 of a Captain turn that mentions no member, so that round is facilitated as a room that has not converged. Verify: the condition is reached only by round 0 of a Captain-opened fan-out (captain_turn, thread_fanout.py, passed only at the round-0 call) and only when no SpeakerSignals is mentioned; the per-turn cap, the [NO_RESPONSE] thinning, max_agent_rounds and the cascade rounds' gate are unchanged; a directed Captain turn on a converged thread keeps its existing gate behaviour (the addressee alone when the S3 assessor is off or in shadow; in enforce S3 may still let other members speak, as T25 shows) and is still assessed by AD-1428 S3 (round0 reading); F1 is the 28 files section 7 names and the other reader test files run only in the gate (section 4 item 3); the three rewritten tests keep everything they asserted except the silence, and each new assertion is a count the source produces; no config field, schema or public signature changed; tracker and commit text hold none of gen_ad_ledger.py's status words."

**Consumers that must accept it:**
- **The endpoint:** `routers/threads.py:594` (`per_agent_replies`); the UI renders the list as before, now non-empty for this case.
- **AD-1428 S3:** `independent_convergence.assess` is reached only when the gate reads converged (`thread_fanout.py:626-643`); its store and table are unchanged (T16, T17, T20 to T24 unchanged).
- **AD-958 conversation trust:** `_record_conversation_trust` (`thread_fanout.py:1239-1299`) credits an answered turn whose replies agree; bounded per fan-out.
- **The `captain_turn` census:** `tests/test_ad1378_s0_turn_provenance.py:339-354`.
- **The censuses that read the file:** census search 5.

## 9. Implementation

### Q-1: `src/probos/routers/thread_fanout.py` (base `:584-587`, the `captain_turn` docstring paragraph; commit C1)

SEARCH:
```python
    ``captain_turn`` (AD-1378 S0) marks each send as the Captain's own words to the addressed agent; only round 0
    of a Captain-opened fan-out passes it.

    ``independent_convergence`` (AD-1428 S3) is the runtime's assessor, or None; when the gate reads converged it
```
REPLACE:
```python
    ``captain_turn`` (AD-1378 S0) marks each send as the Captain's own words to the addressed agent; only round 0
    of a Captain-opened fan-out passes it. When that turn mentions no member, the round is facilitated as a room that
    has not converged (BF-1093, #2209).

    ``independent_convergence`` (AD-1428 S3) is the runtime's assessor, or None; when the gate reads converged it
```

### Q-2: `src/probos/routers/thread_fanout.py` (base `:619-623`, the gate's input; commit C1)

SEARCH:
```python
        recent_agent_msgs = [
            (m.author_id, project_persisted_convergence_body(m.body, m.metadata))
            for m in prior[-_CONVERGENCE_WINDOW:] if m.role == "agent"
        ]
        result = facilitator.facilitate(signals, recent_agent_msgs)
```
REPLACE:
```python
        recent_agent_msgs = [
            (m.author_id, project_persisted_convergence_body(m.body, m.metadata))
            for m in prior[-_CONVERGENCE_WINDOW:] if m.role == "agent"
        ]
        # BF-1093 (#2209): a Captain turn that mentions no member is a new question. Its window ends before the
        # Captain's message, so agreement among the replies before it would let only mentioned members speak, and
        # nobody would answer. Round 0 of such a turn is facilitated as a room that has not converged (no recent
        # message); a turn that mentions a member, and every cascade round, stay convergence-gated.
        if captain_turn and not any(s.mentioned for s in signals):
            recent_agent_msgs = []
        result = facilitator.facilitate(signals, recent_agent_msgs)
```

### Q-3: `tests/test_ad1428_s3_independent_convergence.py` (base `:682-705`, T25 whole; commit C1)

SEARCH:
```python
async def test_round_zero_on_a_converged_thread_is_assessed_and_enforce_lets_the_crew_answer(tmp_path: Path) -> None:  # T25
    seen: dict[str, Any] = {}
    for mode in ("shadow", "enforce"):
        root = tmp_path / mode
        root.mkdir()
        gc = GroupChatConfig(max_speakers_per_turn=2, deliberation_metrics_enabled=True, independent_convergence=mode)
        store, runtime, _tn, ids, calls = _fanout_env(root, gc=gc)
        await _armed(root, runtime, _empty_memory())
        thread = store.create_thread(title="release planning", participants=ids)
        for aid in ids:
            store.append_message(thread.id, author_id=aid, role="agent", body=_CONV)
        cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
        replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
        (row,) = await _independence_rows(root)
        seen[mode] = (len(replies), calls["n"], row[3], row[4], row[-2:])
    # Existing behaviour, not S3's contract: round 0's window ends before the Captain's message, so a converged history
    # silences a fresh Captain question that addresses no one (#2209, BF-1093). Repairing that defect fails the next
    # line on purpose: rewrite T25 in the same change.
    assert seen["shadow"][:2] == (0, 0), (
        "a fresh Captain question on a converged thread now gets replies: #2209 (BF-1093) is merged, so rewrite T25 "
        "with it"
    )
    assert seen["shadow"][2:] == (1, 4, (0, 0))
    assert seen["enforce"] == (2, 2, 1, 4, (0, 1))  # a dependent convergence: enforce lets the crew answer
```
REPLACE:
```python
async def test_round_zero_on_a_converged_thread_answers_and_only_a_directed_turn_is_assessed(tmp_path: Path) -> None:  # T25
    seen: dict[tuple[str, str], Any] = {}
    for mode in ("shadow", "enforce"):
        for label, body in (("unaddressed", "status team?"), ("directed", "@Scout status team?")):
            root = tmp_path / f"{mode}-{label}"
            root.mkdir()
            gc = GroupChatConfig(
                max_speakers_per_turn=2, deliberation_metrics_enabled=True, independent_convergence=mode,
            )
            store, runtime, _tn, ids, calls = _fanout_env(root, gc=gc)
            await _armed(root, runtime, _empty_memory())
            thread = store.create_thread(title="release planning", participants=ids)
            for aid in ids:
                store.append_message(thread.id, author_id=aid, role="agent", body=_CONV)
            cap = store.append_message(thread.id, author_id="captain", role="captain", body=body)
            replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=cap)
            rows = await _independence_rows(root)
            seen[(mode, label)] = (len(replies), calls["n"], [(row[3], row[4], row[-2:]) for row in rows])
    # BF-1093 (#2209): a Captain turn that mentions no member is facilitated as a room that has not converged, so the
    # converged history no longer silences it. Two members answer under the per-turn cap, and with no converged
    # reading there is nothing to assess, in either mode.
    assert seen[("shadow", "unaddressed")] == (2, 2, [])
    assert seen[("enforce", "unaddressed")] == (2, 2, [])
    # A directed turn stays gated, as before BF-1093: shadow keeps the gate's order (the addressee alone) and stores
    # the round-0 reading; enforce lets the crew answer a dependent convergence.
    assert seen[("shadow", "directed")] == (1, 1, [(1, 4, (0, 0))])
    assert seen[("enforce", "directed")] == (2, 2, [(1, 4, (0, 1))])
```

### Q-4: `tests/test_ad915_turn_taking_facilitator.py` (base `:441-461`, the test up to its last two assertions, which stay; commit C1)

SEARCH:
```python
async def test_fanout_converged_thread_suppresses(tmp_path):
    store, runtime, received = _build_env(
        tmp_path,
        agents={"scout1": "scout", "counselor1": "counselor"},
        callsigns={"scout": "Scout", "counselor": "Troi"},
    )
    t = store.create_thread(title="room", participants=["scout1", "counselor1"])
    body = "status nominal all systems green"
    for author in ("scout1", "counselor1", "scout1", "counselor1"):
        store.append_message(t.id, author_id=author, role="agent", body=body)
    cap = store.append_message(
        t.id, author_id="captain", role="captain", body="anything else?"
    )
    pre = len([m for m in store.list_messages(t.id, limit=1000) if m.role == "agent"])
    replies = await group_chat_fanout(
        runtime, t.id, captain_body="anything else?", captain_msg=cap
    )
    assert replies == []
    assert received == {}
    post = len([m for m in store.list_messages(t.id, limit=1000) if m.role == "agent"])
    assert post == pre  # no NEW agent rows written
```
REPLACE:
```python
async def test_fanout_converged_thread_answers_an_unaddressed_captain_turn(tmp_path):
    # BF-1093 (#2209): AD-915 suppressed this turn when the Captain's turn was the only round. Since AD-935's cascade
    # stops agent exchanges, a Captain turn that mentions no member is facilitated as a room that has not converged,
    # so both members answer; a turn that mentions a member stays gated (the next test).
    store, runtime, received = _build_env(
        tmp_path,
        agents={"scout1": "scout", "counselor1": "counselor"},
        callsigns={"scout": "Scout", "counselor": "Troi"},
    )
    t = store.create_thread(title="room", participants=["scout1", "counselor1"])
    body = "status nominal all systems green"
    for author in ("scout1", "counselor1", "scout1", "counselor1"):
        store.append_message(t.id, author_id=author, role="agent", body=body)
    cap = store.append_message(
        t.id, author_id="captain", role="captain", body="anything else?"
    )
    pre = len([m for m in store.list_messages(t.id, limit=1000) if m.role == "agent"])
    replies = await group_chat_fanout(
        runtime, t.id, captain_body="anything else?", captain_msg=cap
    )
    assert {r["agent_id"] for r in replies} == {"scout1", "counselor1"}
    assert {aid: len(texts) for aid, texts in received.items()} == {"scout1": 1, "counselor1": 1}
    post = len([m for m in store.list_messages(t.id, limit=1000) if m.role == "agent"])
    assert post == pre + 2  # one new agent row per member
```

### Q-5: `tests/test_ad958_conversation_trust.py` (base `:420-446`, the second and third turns; commit C1)

SEARCH:
```python
    captain = store.append_message(
        thread.id, author_id="captain", role="captain", body="Reconsider the alternatives.",
    )
    prior = store.list_messages(thread.id, before=captain.created_at)
    signals = _assemble_speaker_signals(runtime, captain.body, list(agents), prior)
    assert len(signals) == 4 and all(not signal.mentioned for signal in signals)
    assert await group_chat_fanout(
        runtime, thread.id, captain_body=captain.body, captain_msg=captain,
    ) == []
    assert len(recorder.stored) == 4
    assert producer.calls == ([raw] * 4 if writes else [])

    captain = store.append_message(
        thread.id, author_id="captain", role="captain", body="@Scout reconsider the alternatives.",
    )
    prior = store.list_messages(thread.id, before=captain.created_at)
    signals = _assemble_speaker_signals(runtime, captain.body, list(agents), prior)
    mentioned = {signal.agent_id for signal in signals if signal.mentioned}
    assert mentioned == {"voice1", "voice3"}
    mentioned_replies = await group_chat_fanout(
        runtime, thread.id, captain_body=captain.body, captain_msg=captain,
    )
    assert len(mentioned_replies) == 2
    assert {reply["agent_id"] for reply in mentioned_replies} == mentioned
    assert len(recorder.stored) == 6
    assert producer.calls == ([raw] * 6 if writes else [])
    assert len([message for message in store.list_messages(thread.id) if message.role == "agent"]) == 6
```
REPLACE:
```python
    captain = store.append_message(
        thread.id, author_id="captain", role="captain", body="Reconsider the alternatives.",
    )
    prior = store.list_messages(thread.id, before=captain.created_at)
    signals = _assemble_speaker_signals(runtime, captain.body, list(agents), prior)
    assert len(signals) == 4 and all(not signal.mentioned for signal in signals)
    # BF-1093 (#2209): this turn mentions no member, so its round 0 is facilitated as a room that has not converged
    # and all four answer (AD-915 had suppressed it). Their agreement is credited as the first turn's was.
    second = await group_chat_fanout(
        runtime, thread.id, captain_body=captain.body, captain_msg=captain,
    )
    assert len(second) == 4 and {reply["agent_id"] for reply in second} == set(agents)
    assert all(reply["text"] == expected_body for reply in second)
    assert len(recorder.stored) == 8
    assert producer.calls == ([raw] * 8 if writes else [])
    events = runtime.trust_network.get_recent_events()
    assert len(events) == 8 * int(trust_enabled)
    for reply in second:
        assert reply["message"]["id"] not in receipt_ids
        receipt_ids.add(reply["message"]["id"])

    # A directed turn still reads the substantive agreement: only the addressees answer.
    captain = store.append_message(
        thread.id, author_id="captain", role="captain", body="@Scout reconsider the alternatives.",
    )
    prior = store.list_messages(thread.id, before=captain.created_at)
    signals = _assemble_speaker_signals(runtime, captain.body, list(agents), prior)
    mentioned = {signal.agent_id for signal in signals if signal.mentioned}
    assert mentioned == {"voice1", "voice3"}
    mentioned_replies = await group_chat_fanout(
        runtime, thread.id, captain_body=captain.body, captain_msg=captain,
    )
    assert len(mentioned_replies) == 2
    assert {reply["agent_id"] for reply in mentioned_replies} == mentioned
    assert len(recorder.stored) == 10
    assert producer.calls == ([raw] * 10 if writes else [])
    assert len([message for message in store.list_messages(thread.id) if message.role == "agent"]) == 10
```

### Q-6: `tests/test_ad958_conversation_trust.py` (base `:462-465`, the receipt count; commit C1)

SEARCH:
```python
        assert receipt["id"] not in receipt_ids
        receipt_ids.add(receipt["id"])
    assert len(receipt_ids) == len(messages) == 6
    assert runtime.trust_network.get_recent_events() == events
```
REPLACE:
```python
        assert receipt["id"] not in receipt_ids
        receipt_ids.add(receipt["id"])
    assert len(receipt_ids) == len(messages) == 10
    assert runtime.trust_network.get_recent_events() == events  # the directed turn's two replies credit no one
```

### Q-7: `tests/test_bf1093_captain_turn_converged_chat.py` (new file; commit C1)

```python
"""BF-1093 (#2209): a Captain question in a converged group chat is answered.

Round 0 of a Captain turn reads the window before the Captain's message. When the last agent messages there agreed,
the AD-915 gate let only the members the turn mentions speak, so a turn that mentioned no member got no reply. Such a
turn is now facilitated as a room that has not converged; a turn that mentions a member, and every cascade round,
stay convergence-gated. The real group_chat_fanout runs over a real ChatThreadStore and IntentBus; no LLM is called.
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

_AGENTS = {"scout1": "scout", "bones1": "diagnostician", "arch1": "architect", "ops1": "operations_officer"}
_CALLSIGNS = {"scout": "Scout", "diagnostician": "Bones", "architect": "Arch", "operations_officer": "Ops"}
# The same words from four members: mean pairwise Jaccard 1.0, at or above the default 0.6, with at least four
# messages from at least two members, so the gate reads the history as converged.
_AGREED = "status nominal all systems green"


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


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _clock() -> float:
        n["t"] += 1
        return float(n["t"])

    return _clock


def _env(root: Path, gc: GroupChatConfig) -> tuple[ChatThreadStore, SimpleNamespace, list[str]]:
    """Four crew agents; each answers every direct_message with _AGREED. Returns the store, the runtime and the
    agent ids dispatched, in call order."""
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
            calls.append(agent_id)
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=_AGREED)

        return _h

    for agent_id in _AGENTS:
        bus.subscribe(agent_id, _handler(agent_id), intent_names=["direct_message"])
    return store, runtime, calls


async def _ask_after_agreement(store: ChatThreadStore, runtime: SimpleNamespace, body: str) -> list[dict[str, Any]]:
    """A thread whose four members each said _AGREED, then the Captain turn ``body`` fanned out."""
    thread = store.create_thread(title="status round", participants=list(_AGENTS))
    for agent_id in _AGENTS:
        store.append_message(thread.id, author_id=agent_id, role="agent", body=_AGREED)
    # Premise: the gate reads this history as converged.
    assert ChatFacilitator.from_config(runtime.config).is_converged([(agent_id, _AGREED) for agent_id in _AGENTS])
    captain = store.append_message(thread.id, author_id="captain", role="captain", body=body)
    return await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=captain)


async def test_an_unaddressed_captain_question_after_agreement_is_answered(tmp_path: Path) -> None:  # N1
    store, runtime, calls = _env(tmp_path, GroupChatConfig())
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    # Before BF-1093 the gate read the four agreeing messages as converged and nobody answered.
    assert sorted(reply["agent_id"] for reply in replies) == sorted(_AGENTS)
    assert sorted(calls) == sorted(_AGENTS)  # each member once: the per-turn cap is off by default


async def test_round_zero_of_that_turn_keeps_the_per_turn_cap(tmp_path: Path) -> None:  # N2
    store, runtime, calls = _env(tmp_path, GroupChatConfig(max_speakers_per_turn=2))
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    assert len(replies) == 2 and len(calls) == 2
    assert len({reply["agent_id"] for reply in replies}) == 2


async def test_a_turn_that_mentions_a_member_stays_gated(tmp_path: Path) -> None:  # N3
    store, runtime, calls = _env(tmp_path, GroupChatConfig())
    replies = await _ask_after_agreement(store, runtime, "@Scout anything else?")
    assert [reply["agent_id"] for reply in replies] == ["scout1"]
    assert calls == ["scout1"]


async def test_the_cascade_round_after_it_stays_convergence_gated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # N4
    real = thread_fanout._fan_one_round
    rounds: list[tuple[bool, int]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        result = await real(*args, **kwargs)
        rounds.append((bool(kwargs.get("captain_turn", False)), len(result)))
        return result

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    store, runtime, calls = _env(
        tmp_path, GroupChatConfig(agent_reactivity_enabled=True, max_agent_rounds=2, max_speakers_per_turn=2),
    )
    replies = await _ask_after_agreement(store, runtime, "anything else?")
    # Round 0 answers under the cap. Its two agreeing replies join the agreed history, so round 1's gate reads the
    # exchange as converged; nobody is mentioned, and the cascade stops there.
    assert rounds == [(True, 2), (False, 0)]
    assert len(replies) == 2 and len(calls) == 2
```

### Q-K1: `PROGRESS.md` (base `:1-2`, the heading; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1093 (YYYY-MM-DD), #2209 -- a Captain question that mentions no member is answered in a group chat whose last agent messages agreed; directed turns and cascade rounds stay convergence-gated.**
- **Cause.** Round 0 of a Captain turn reads the window before the Captain's message. When the agent messages there agreed, the AD-915 gate let only mentioned members speak, so an unaddressed question got no reply. AD-915 designed that suppression when the Captain's turn was the only round; AD-935's cascade now stops agent exchanges on its own.
- **Change.** `_fan_one_round` gives the gate an empty window for round 0 of a Captain turn that mentions no member, so that round is facilitated as a room that has not converged. The per-turn cap, `[NO_RESPONSE]` thinning, `max_agent_rounds` and the gate of every cascade round are unchanged; a directed turn keeps its existing gate behaviour (the addressee alone when the AD-1428 S3 assessor is off or in shadow; in enforce S3 may still let other members speak) and is still assessed by S3. Three tests that pinned the silence (AD-915, AD-958, AD-1428 S3 T25) are rewritten; four new tests in `tests/test_bf1093_captain_turn_converged_chat.py`. No config field. Contract `prompts/bf-1093-captain-turn-in-a-converged-chat.md`.
- **The Captain sees.** After a status round in which everyone agreed, the next question to the room is answered under the room's usual cap; with conversation trust on, agreeing replies to it are credited as on any other turn.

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

### BF-1093 -- the convergence gate ends agent exchanges, not the Captain's questions (YYYY-MM-DD, #2209)
- **The rule.** Round 0 of a Captain turn that mentions no member is facilitated as a room that has not converged: the agreement before a new Captain question does not silence it. A turn that mentions a member, and every cascade round, stay convergence-gated.
- **Why.** AD-915 suppressed the next Captain turn after the agents agreed, because then the Captain's turn was the only round and suppression was the only stop. AD-935's cascade has its own stops (round cap, per-round gate, all-decline), so the round-0 suppression only silenced the Captain. Options ranked in the contract: this one changes only turns that got no reply; the issue's wider option (every Captain turn ungated) would also add voices to directed turns, and a "since the last Captain message" window would change when every cascade with history stops.
- **Limits.** No config flag (a defect repair; reversible by revert). AD-1428 S3 assesses no reading for an unaddressed Captain turn's round 0 (its gate never reads converged); directed turns keep their round-0 reading. AD-958 credits an answered turn whose replies agree, as on a thread that had not converged.

```

## 10. PR body paragraph

> **BF-1093 (#2209): a Captain question in a converged group chat is answered.** In a group chat whose last agent messages agreed, a Captain question that mentioned no member got no reply: round 0's convergence gate reads the window before the Captain's message and lets only mentioned members speak. That suppression was AD-915's design from before AD-935's cascade existed; the cascade now stops agent exchanges on its own. `_fan_one_round` now gives the gate an empty window for round 0 of a Captain turn that mentions no member, so the room answers under its usual per-turn cap. Directed turns keep their existing gate behaviour (the addressee alone when the S3 assessor is off or in shadow; in enforce S3 may still let other members speak), every cascade round stays gated, and AD-1428 S3 still assesses a directed turn's round 0. Three tests that pinned the silence are rewritten (AD-915, AD-958, S3 T25) and four new tests cover the answered turn, the cap, the directed turn and the gated cascade round. No config field, schema or public signature changes. Refs #2209.

## 11. What this does not change

- `cognitive/chat_facilitator.py` (`facilitate`, `is_converged`, `rank`), `cognitive/independent_convergence.py`, `config_models/experience.py`, `config/system.yaml`.
- The cascade loop of `group_chat_fanout` (`thread_fanout.py:1758-1885`), the cascade rounds' gate, the AD-970 kickoff (round 0 with `opener_id`, `captain_turn` False), AD-956's advisory cap, AD-963's turn modes, AD-958's crediting rule, `_build_session_history`.
- `routers/threads.py` and the endpoint's response shape.
- Other tests of the four test files.
- **Shared files:** `PROGRESS.md`, `DECISIONS.md` and the ledger pair: top insertions; regenerate the pair after any merge, never hand-merge.

## 12. Tracking

`PROGRESS.md` (Q-K1) and `DECISIONS.md` (Q-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (BF-1094's contract records that the Bug Tracker holds no BF-108x or BF-109x rows). No new AD.

## 13. Acceptance criteria

- [ ] An unaddressed Captain question after four agreeing messages is answered (N1, the AD-915 rewrite, the AD-958 rewrite, T25).
- [ ] Round 0 keeps `max_speakers_per_turn` (N2, T25); a directed turn keeps its existing gate behaviour (N3, T25 shadow, AD-958's third turn: the addressee alone; T25 enforce: S3 opens it); the cascade round after it stays gated (N4).
- [ ] AD-1428 S3: the directed turn's round-0 reading is stored in shadow and opens the room in enforce (T25); T16, T17, T20 to T24 unchanged.
- [ ] M1 to M11 as section 6 states (M4 the one survivor); results recorded with the C1 tree id and the five files' sha256.
- [ ] F1, F2 and F3 green; `gen_ad_ledger.py --check` current; the gate green.
- [ ] No config field, persisted schema or public signature changed; only the five C1 paths and the four C2 paths staged.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Engineering principles checklist.** One condition at the gate's input; no new parameter (D2); no private attribute across a module boundary (the new test monkeypatches `thread_fanout._fan_one_round` in its own module's namespace, as S3 T23 does at `:655-662`); tests are order-independent (each builds its own store under `tmp_path`); boundary cases: unaddressed, capped, directed, cascade.

**Counts for the build script:** 9 `Q-` headings (Q-1 to Q-7, Q-K1, Q-K2): 8 SEARCH/REPLACE blocks and 1 new file (Q-7). Staged paths: C1 5 (`src/probos/routers/thread_fanout.py`, `tests/test_bf1093_captain_turn_converged_chat.py`, `tests/test_ad1428_s3_independent_convergence.py`, `tests/test_ad915_turn_taking_facilitator.py`, `tests/test_ad958_conversation_trust.py`); C2 4. Tests: 4 new, 3 functions rewritten (22 nodes: T25 1, AD-915 1, AD-958 20). Mutants: 11, 10 expected killed.

## 14. Verified Against Codebase (2026-12-21; main `b36f50cce` as read in `G:\tmp\main-read-b36f50cce`)

```
src/probos/routers/thread_fanout.py:76          _CONVERGENCE_WINDOW = 12
src/probos/routers/thread_fanout.py:227-309     _assemble_speaker_signals; mention set :252-260; mentioned = callsign in mention_callsigns or addressed_callsigns :286-289
src/probos/routers/thread_fanout.py:545-568     _fan_one_round signature; before :557; captain_turn: bool = False :565; independent_convergence :566
src/probos/routers/thread_fanout.py:584-589     the captain_turn and independent_convergence docstring paragraphs (Q-1 anchor :584-587)
src/probos/routers/thread_fanout.py:597-600     prior = store.list_messages(..., before=before); session history
src/probos/routers/thread_fanout.py:606-628     S3 comment on _open_order; from_config; signals; recent_agent_msgs :619-622; facilitate :623; converged and assessor :626-628
src/probos/routers/thread_fanout.py:635-643     assess(_converged_window, round0=before is not None) :639; continues_chat -> _open_order
src/probos/routers/thread_fanout.py:862         captain_conversation(agent_id if captain_turn else None)
src/probos/routers/thread_fanout.py:1239-1299   _record_conversation_trust (AD-958; per fan-out; conversation_trust_enabled gate)
src/probos/routers/thread_fanout.py:1580-1606   group_chat_fanout signature and docstring
src/probos/routers/thread_fanout.py:1660-1663   round-0 comment (before=captain_msg.created_at; opener excluded)
src/probos/routers/thread_fanout.py:1684-1713   AD-956 comment and _speakers_override
src/probos/routers/thread_fanout.py:1723-1740   round 0 call: before :1730, captain_turn=opener_id is None :1737, independent_convergence :1738
src/probos/routers/thread_fanout.py:1745-1804   cascade comment; agent_reactivity_enabled :1758; max_agent_rounds :1759; if not spoke_ids: break :1802-1804
src/probos/routers/thread_fanout.py:1857-1879   cascade call (no captain_turn); if not nxt: break :1878-1879
src/probos/cognitive/chat_facilitator.py:231-280  from_config: None -> defaults; cap override; convergence knobs
src/probos/cognitive/chat_facilitator.py:338-376  is_converged (min messages, min agents, mean Jaccard >= threshold); facilitate: converged -> mentioned only :370-372; cap :373-376
src/probos/cognitive/independent_convergence.py:8-24   modes; enforce replaces the order; round0 definition :22-24
src/probos/cognitive/independent_convergence.py:123-125  continues_chat = enforce and not independent
src/probos/config_models/experience.py:453-457  max_speakers_per_turn 0; convergence_enabled True; threshold 0.6 :455; min_messages 4; min_agents 2
src/probos/config_models/experience.py:485,514-515,523,563,576,592,606  conversation_trust_enabled False; agent_reactivity_enabled False; max_agent_rounds 2; next-speaker False; broadcast_terminator False; turn_mode_policy False; scale_aware False; independent_convergence "off"
config/system.yaml:2493,2503,2543,2552          agent_reactivity_enabled true; max_speakers_per_turn 1; scale_aware_facilitation_enabled true; conversation_trust_enabled true
src/probos/callsign_grammar.py:41-67            mention_pattern: with no names r"@(\w+)"; find_mentions
src/probos/consensus/trust.py:1037-1040         get_recent_events(n=50)
src/probos/proactive.py:4850-4865               AD-970 kickoff: the opening "was just persisted by create_group_chat"; group_chat_fanout(..., opener_id=opener_id)
src/probos/routers/threads.py:594               per_agent_replies = await group_chat_fanout(  (Grep hit only)
tests/test_ad1428_s3_independent_convergence.py:1-67,144-150,554-705  imports; _independence_rows; _fanout_env (calls dict, _manifest); _armed; T20-T25 (T25 :682-705)
tests/test_ad1428_s1_deliberation_shadow.py:51-55,459-542  _CONV, _CASCADE; _CREW_TYPES; _FakeCallsigns (get_callsign only) :475-480; _seq_clock; _cascade_gc; _env; _run (fresh thread)
tests/test_ad915_turn_taking_facilitator.py:395-491  _recording_handler; _build_env (no config); the AD-914 test; :441-466 suppresses; :469-491 mention only
tests/test_ad958_conversation_trust.py:300-465  the 20-node test (params :320-325); first turn :367-418; second :420-430; third :432-446; receipts :447-465
tests/test_ad933_group_chat_escalation.py:306-318,554-731,1296-1375,1757-1806  getfile checks; second-turn test :567-645; cascade test; direct _fan_one_round; round isolation
tests/test_ad1378_s0_turn_provenance.py:339-354  only round 0 passes captain_turn; default False
tests/test_ad1275_sink_side_composition.py:285-313  is_converged directly; no fan-out
tests/test_ad1248_slice_b.py:255-269            exemption register keyed by function name
scripts/check_architecture_principles.py:154,1192-1217  baseline path; --check
scripts/gen_ad_ledger.py:124-132                _STATUS_PATTERNS
docs/development/engineering-principles.md:56   the only "flag" hit (gate's serial pass)
docs/research/reference-projects.md:13-20,46    overdue rule; AutoGen last reviewed 2026-11-02 (180-day interval)
prompts/archive/ad-915-turn-taking-facilitator.md:1-22,442,470  AD-915 problem; converged-no-mentions -> []; test 18
DECISIONS.md:7790-7798                          AD-915 decision and boundaries ("convergence is single-turn suppression")
DECISIONS.md:9-13                               --- / blank / ## Era V -- Civilization (Phases 31-36) (em dash in the file) / blank / ### AD-1428 S3 ...
PROGRESS.md:1-3                                 # ProbOS Progress / blank / **AD-1428 S3 (2026-12-20) ...
```

## 15. Absence Verified (2026-12-21)

```
A1  CLAIM: no other test reaches an unaddressed Captain round 0 over a converged history
    RUN:   census searches 1 to 3 of section 4 (Grep fan-out names in tests/; Grep role="agent" in the 47 files and
           read every hit; Grep non-literal role= arguments; read the second-turn sites of ad933 and ad958)
    FOUND: ad915:441 and :469, ad958:420-446, S3 T25
    HOLDS: for literal seeds, yes. A second fan-out on a thread whose first fan-out produced four agreeing replies was
           searched by reading only in ad933 and ad958; F1 runs 24 of the 47 reader test files and the gate runs all of them; a red in F1 is a
           hard stop, a red elsewhere is a gate failure (section 4 item 3 groups the 23 outside F1)

A2  CLAIM: only round 0 of a Captain-opened fan-out passes captain_turn
    RUN:   Grep "_fan_one_round|group_chat_fanout\(|captain_turn" in src/
    FOUND: thread_fanout.py:565 (default False), :584, :862 (send marking), :1737 (round 0), :1857 (cascade call, none
           passed); chat.py:397 is a comment; proactive.py:4861 passes opener_id
    HOLDS: yes; tests/test_ad1378_s0_turn_provenance.py:339-354 pins it

A3  CLAIM: no test or script pins the text of the two changed source spans
    RUN:   Grep "thread_fanout\.py|getsource\(.*thread_fanout|getsource\(.*_fan_one_round|chat_facilitator\.py" in
           tests/, scripts/, config/ JSON and docs/development JSON
    FOUND: the readers of census search 5 (seams in _send_one_impl, a captain_turn keyword census, file lists,
           getfile checks, an exemption register); none reads the docstring paragraph or the gate's input lines
    HOLDS: yes

A4  CLAIM: the architecture baseline holds nothing for thread_fanout
    RUN:   Grep "thread_fanout" in docs/development/architecture-baseline.yaml; Grep "_fan_one_round|thread_fanout"
           in scripts/*architecture*
    FOUND: no matches
    HOLDS: yes

A5  CLAIM: the renamed test names are pinned nowhere else
    RUN:   Grep the three test names across the checkout, prompts/ excluded
    FOUND: their own definitions only
    HOLDS: yes

A6  CLAIM: no Captain decision on record asks for the silence
    RUN:   Read DECISIONS.md:7790-7798 (AD-915); Grep "converged.*(captain|round 0|suppress)|captain.*converged|fresh|
           new topic|silence" in the AD-915 prompt
    FOUND: AD-915's design text and test 18 (Architect-drafted); no Captain ruling
    HOLDS: for AD-915's records; DECISIONS.md was not searched whole for a later ruling

A7  CLAIM: the engineering principles set no rule on flags for a defect repair
    RUN:   Grep "flag" (case-insensitive) in docs/development/engineering-principles.md
    FOUND: :56 only (the gate's serial pass)
    HOLDS: yes
```

## 16. Prior Art and Blind Spots

- **Internal.** AD-915 (the gate and its single-turn suppression, `DECISIONS.md:7790-7798`), AD-935 (the cascade that made the suppression redundant), AD-956 (small rooms; their comment says round 0 stays gated, and after this change that holds for directed turns and cascade rounds), AD-963 (#897, turn order when the Captain addresses the whole room), AD-1428 S3 (T25's note asked for this rewrite), AD-958 (credit per fan-out).
- **External (one search, 2026-12-21).** AutoGen AgentChat's termination conditions are stateful, are reset after each run, and in group chats are called after each agent's reply with only the messages since the last call ([termination tutorial](https://microsoft.github.io/autogen/stable/user-guide/agentchat-user-guide/tutorial/termination.html), read through the search summary, not fetched). A new task does not inherit the last run's stop. We adopt the same principle for round 0 (a new Captain question starts fresh) and reject its delta-window form for cascade rounds (option c), which would change when every cascade with history stops. `docs/research/reference-projects.md`: AutoGen last reviewed 2026-11-02, interval 180 days, not overdue on 2026-12-21; row update: none needed (nothing new beyond this citation). No overdue project was searched.
- **Blind spots, each decided.** (1) A directed Captain turn on a converged thread keeps its existing gate behaviour (the addressee alone when the S3 assessor is off or in shadow; in enforce S3 may still let other members speak): kept (option a rejected). (2) With `scale_aware_facilitation_enabled: true`, a room of two to four members answers an unaddressed question with every member (cap off); that is the room's usual turn, now also after agreement. (3) With `conversation_trust_enabled: true`, an answered turn whose replies agree earns AD-958 credit; bounded per fan-out, the same rule as any turn on a thread that had not converged (D4). (4) AD-1428 S3 loses round-0 readings of unaddressed Captain turns only; they measured a stop that no longer exists. (5) The AD-970 kickoff keeps the gate on round 0; its thread is new, so its window is empty (M4's row); if kickoffs ever post into an existing thread, the same silence could recur there: considered, deferred (no reachable case found). (6) The second-turn test at `test_ad933_group_chat_escalation.py:567-645` no longer exercises the projection on round 0, since round 0 of that unaddressed turn reads no window; the projection stays exercised on cascade rounds by `:650-731` (its `convergent` cases stop round 1) and on directed turns by the AD-958 third turn.
