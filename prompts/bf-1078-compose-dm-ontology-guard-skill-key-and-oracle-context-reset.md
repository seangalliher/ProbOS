# BF-1078: the DM roster reads the ontology inside its guard, and a reused observation carries no earlier run's skill text or Oracle answer (#2143 K1, K2, K10)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15 (Revision 1, after review round 1; section 16)

**Number:** BF-1078 (allocated on #2143, comment 7727581141, wave 5 slice 1 = K1, K2 and K10). `prompts/bf-1078*` and `tests/test_bf1078*` match nothing on this base; the only repository hit for `BF-1078` is the "next BF" column of `docs/development/open-ads-report.md:32` (section 11). AD ceiling for the record: AD-1431 (`scripts/ad_ceiling.py`, GitHub issue titles); no AD is allocated here.

**Base:** `2c8c44492ecabe7346bb760dcbaf230c4fc62127` (main `798d32bf` plus wave 3, BF-1072 to BF-1074, plus slices A and B of wave 4, BF-1075 and BF-1076; Revision 2: wave 4's slice C, BF-1077, left the stack at its round-three brake, so this slice no longer sits on it). The contract was drafted on `a5d62fd2aed1`; Revision 1 moved its record to `2d4fcbc65` (the old wave 4 head, which held slice C); Revision 2 moved it to `2c8c44492`. Every SEARCH below occurs once in its file on `2c8c44492` (the oracle's run of Revision 2). Line numbers in sections 1 to 5, 8, 11, 13 and 15 are the drafting base's, and the ones marked `2d4fcbc65` are that head's; all are orientation only and no SEARCH depends on a line number. On `2c8c44492`, `cognitive_agent.py` differs from the drafting base's in two places only (`git diff -U0 a5d62fd2 2c8c44492`): 20 lines removed at the drafting `:1179` (the module function `_claim_dispatched_item` of the first slice C draft) and the AD-839 handler's claim call (the drafting `:2527-2528`, 2 lines) back in its base form (4 lines). So lines before `:1179` are the drafting base's, the class starts at `:1179` (drafting `:1199`), lines up to the drafting `:2526` are 20 lower, and every line after the AD-839 handler is 18 lower (`:3234`→`:3216`, `:3908`→`:3890`, `:3996`→`:3978`, `:4156`→`:4138`, `:6045`→`:6027`, `:6570`→`:6552`, `:11532`→`:11514`, `:11734`→`:11716`). Section 6's location notes, section 9 and section 10's dated blocks name the base they were measured on.

**Wave 4 slice C (BF-1077) left the stack** at its round-three brake (2026-12-15, comment 7731736552 on #2143) and is redrafted narrower; the redraft is built on top of this slice's commit and edits `cognitive_agent.py` in the AD-839 handler region and `workforce.py`. No SEARCH here reaches that region (the module function `_claim_dispatched_item` and the handler's claim call named above are gone from this base). The closest anchors: P-CA-1 (`:122-127`, the tail of `_attach_run_provenance`, module level, about 2,190 lines before the handler, which spans `:2311-2543` on `2c8c44492`) and P-CA-2 (`:3222`, about 680 lines after it). If that slice lands first, line numbers shift; the SEARCH texts do not.

**Status:** ready to build. **Dependencies:** none. **Siblings (same base, same gate):** BF-1079 (`src/probos/routers/thread_fanout.py` and its tests) and BF-1080 (`src/probos/fault_report.py` and its tests). No file is shared with either: this slice edits only `src/probos/cognitive/cognitive_agent.py` and adds one test file. **Estimated tests:** one new file, `tests/test_bf1078_reused_observation_context.py`, 13 functions / 15 cases; no existing test edited.

**Review risk:** medium. K1 and K10 are P2 injected-only, K2 is P3 injected-only (section 1, "Reach").

---

## 1. Problem

All three items re-checked on this base by reading the code (not recalled). Line numbers moved; every premise still holds.

**K1.** `_compose_dm_instructions` (`cognitive_agent.py:3234`) tests `hasattr(_rt, 'callsign_registry') and hasattr(_rt, 'ontology') and _rt.ontology` at `:3242`, outside its `try` (`:3243`). `hasattr` swallows only `AttributeError`, so a runtime whose `ontology` property raises anything else fails the caller. The four callers, all unguarded around the call: the Ward Room single call (`:4313`, `brief=True`), the proactive single call (`:4368`), the external chain (`_execute_sub_task_chain`, `:6366`) and the routed chain (`_execute_chain_with_intent_routing`, `:6542`). The issue's `:3224`, `:4295`, `:4350`, `:6348`, `:6524` are these lines before wave 4. The same line reads `callsign_registry` the same way. BF-1065 guarded `_build_crew_complement` (`:10569-10585`) only.

**K2.** `_decide_via_llm` loads augmentation skills only while `_augmentation_skill_instructions` is absent (`:4156-4159`; BF-180's guard so a chain's preload is not loaded twice). The external chain's preload writes the key only when it loads something (`:3993-3996`). BF-1065 made the routed chain pop the key (`:6611`); no other path does. So a dict passed to `decide` a second time keeps the first run's text on the single call and the external chain, even after the Captain switched that skill Off. `decide` already resets one per-run key at entry for the same reason (`:3908`, BF-934 `_intended_actions`).

**K10.** AD-696's lookup (`_maybe_dispatch_oracle_lookup`, `:5980`) writes `_oracle_context` only on a non-empty answer (`:6041-6046`; the issue's `:6027`). The routed chain resets the lookup's once-per-chain flag (`:6570`) but never the key. A second run of the same observation whose lookup is refused at the tier gate (`sub_tasks/query.py:255-262`: rank fell, clearance revoked) still hands the first run's records to ANALYZE (`sub_tasks/analyze.py:134`), COMPOSE (`sub_tasks/compose.py:499`) and, if the next run is a single call, the Ward Room and DM requests (`:11499`, `:11199`). The key cannot simply be popped at the routed entry: the recall preload (`_recall_relevant_memories`, `:12285` ORACLE tier, `:12318` graph only) writes it before `decide` in the same lifecycle (`:7846` then `:7881`).

**Reach.** Production builds a new observation per intent: `perceive` returns a fresh dict literal (`:3155`), `_run_cognitive_lifecycle` calls `decide` once (`:7881`), the routed chain is entered only from `decide` (`:4030`) and the lookup only from the routed chain (`:6663`). So K2 and K10 reach only a caller that passes one dict to `decide` twice (tests, probes, a future caller). K1 needs a runtime property that raises: `ProbOSRuntime.ontology` and `.callsign_registry` are plain attributes (`runtime.py:766`, `:1265`, `:3571`; no `def ontology` or `def callsign_registry`). All three are injected-only, as filed.

## 2. Solution

- **K1.** Read each runtime attribute once, inside its own guard, then branch on the locals. An unreadable ontology costs the department grouping (the flat list still renders); an unreadable registry costs the roster (the DM syntax still renders). The loop calls the local `_ontology`, not `_rt.ontology` again. Output text unchanged for every readable runtime.
- **K2.** `decide` pops `_augmentation_skill_instructions` at entry, beside BF-934's pop. Everything after that line in the same `decide` is this run's load, so the external and routed chains' fallback into `_decide_via_llm` still reuses the chain's own text (BF-180 holds). The external chain's preload writes the key even when it loads nothing (P-CA-6, Revision 1): BF-180's check is key presence, so an empty preload left the key absent and the fallback loaded a second time (on every fresh observation at the base, and after the entry pop on a reused one too). Every reader tests the text for truth, so an empty value renders nothing (section 4).
- **K10.** The lookup records the pair it wrote, (its own text, the value it replaced), under a private key. A new module helper `_restore_oracle_context_before_lookup(observation)` runs at `decide` entry and at the routed chain's entry (the BF-934 precedent: `_intended_actions` is popped at both, `:3908` and `:6489`). While `_oracle_context` is still the lookup's own text (the same object), the replaced value comes back, or the key goes when there was none. A context written since (a caller's fresh recall preload) is another object and is kept. Every reader of `_oracle_context` is unchanged. The new key is read by the helper only; one handler copies the whole context (`compose.py:597`, `composer_world_text`, called by EVALUATE at `evaluate.py:477`) and so carries the pair into its copy, but renders only the keys `_build_user_prompt` names, which do not include it (section 4).

Rejected designs, one line each:
- K1: wrap the whole roster in one `try` and return no roster on any error (drops the flat list the registry can still give).
- K2: always reload in `_decide_via_llm` (a second load per turn, BF-180, and on a routed fallback the triggered skills would be replaced by the full augmentation list, the behaviour `:4044` relies on).
- K2: make the external preload pop on an empty load (leaves the pure single call stale).
- K2 empty preload (Revision 1): a separate private marker key, dropped at `decide` entry and read by `_decide_via_llm` beside the text key (one more key that every sub-task context and the `compose.py:597` copy carry, and a two-key check where one suffices).
- K2 empty preload: the fallback's own load records its attempt by writing `""` (changes the pure single call's observation state, which must stay as it is, and does not stop the second load, which happens before that write).
- K10: pop `_oracle_context` at the routed entry or at `decide` entry (drops this run's recall preload; breaks every preset-context test, for example `test_ad696:232`).
- K10: a separate key for the lookup's answer (five readers in three files change: `compose.py:499`, `analyze.py:134`, `cognitive_agent.py:11199`, `:11499`, `:12355`; a shared key contract).
- K10: compare by equality (an identical fresh preload would be taken for the lookup's write and dropped; T9's `equal_text` case pins identity).

## 3. Decisions (the items' directions were suggestions; settled here)

| Item | Options considered | Pick | Why |
|---|---|---|---|
| K1 | (a) two guarded reads, flat-list fallback; (b) one guard around the roster, no fallback; (c) move only the `hasattr` into the existing `try` | (a) | Keeps the BF-052 flat list for a readable registry; mirrors BF-1065's `_build_crew_complement`; the registry read is on the same line with the same shape, so it is guarded too (one more test, T4). |
| K2 | (a) pop at `decide` entry; (b) always reload; (c) preload pops on empty; (d) an ownership marker | (a) | `decide` is the one entry to all three paths; one line; BF-934 precedent; preserves the chain-fallback reuse. A "reused observation" here means one dict passed to `decide` twice (section 1, Reach). |
| K2, empty external preload (Revision 1, F1) | (a) the preload writes its text under the same key even when empty; (b) a private marker key beside the text key; (c) the fallback's load records its attempt | (a) | Key presence already means "this run loaded" (BF-180); one write, no new key. Every reader tests truth (`compose.py:378`, `reflect.py:152,234,314`, `cognitive_agent.py:11572`, `:11774` on `2d4fcbc65`; `_build_user_message` frames only through those two); only `:4195` tests presence. The routed chain (pop `:6650`, writes `:6709`, `:6774`) and the single call (`:4195-4198`) are untouched. The only test asserting absence after an external-chain `decide` uses an ineligible intent (`test_ad632f:329`), where the preload does not run. |
| K10 | (a) the lookup records (text, replaced), restored at `decide` and routed entry by identity; (b) a separate lookup key; (c) pop at entry; (d) recall clears the key at its start | (a) | Tells the lookup's own state from a fresh preload without changing any reader; restoring (not popping) gives back exactly what the caller left. (d) is not reached on a `decide`-only reuse and is the recall's own staleness, recorded as F1. |

No item is split out: all three are per-run hygiene in one file.

## 4. Consumers (by enumeration; section 11 shows the commands)

**Changed symbols:** `CognitiveAgent._compose_dm_instructions` (behaviour on a raising runtime only), `CognitiveAgent.decide` (two lines at entry), `CognitiveAgent._execute_chain_with_intent_routing` (one call at its per-chain reset), `CognitiveAgent._maybe_dispatch_oracle_lookup` (records the pair), new module function `_restore_oracle_context_before_lookup`, new module constant `_ORACLE_LOOKUP_WRITE_KEY`.

**Shared contracts.** None changes shape. The observation keys:

| Key | Writers (base) | Readers | Change |
|---|---|---|---|
| `_augmentation_skill_instructions` | `cognitive_agent.py:3996`, `:4159`, `:6670`, `:6735`; pop `:6611` | `cognitive_agent.py:4156`, `:11532`, `:11734`; `sub_tasks/reflect.py:108`, `:196`, `:278`; `sub_tasks/compose.py:377` | one more pop, at `decide` entry; the external preload (`:3994-3996`) now writes it even when empty (P-CA-6); every reader tests the text for truth (`compose.py:378`, `reflect.py:152`, `:234`, `:314`, `cognitive_agent.py:11532`/`:11734` via `if _aug_skill and ...`), so `""` renders nothing; only `_decide_via_llm` (`:4156`) tests presence; readers unchanged |
| `_oracle_context` | `cognitive_agent.py:6045`, `:12285`, `:12318` | `sub_tasks/compose.py:499`, `sub_tasks/analyze.py:134`, `cognitive_agent.py:11199`, `:11499`, `:12355` | restored to the pre-lookup value at the next run; readers unchanged |
| `_oracle_lookup_write` (new) | the lookup (P-CA-5) | the helper only (P-CA-1) | new private key; underscore keys pass the executor's context filter (`sub_task.py:613-617`). One handler copies the context: `compose.py:597` (`composer_world_text`, called by EVALUATE at `evaluate.py:477`) copies every key but `_ward_room_lookup_context` and hands the copy to `_build_user_prompt` (`compose.py:407`), which reads named keys through `context.get`, not this one: the pair is carried, not rendered. No other `src/probos/cognitive` code iterates a context (section 11, A10; compose.py `:459` and analyze.py `:89` iterate QUERY results) |
| `_crew_manifest` | `cognitive_agent.py:6366`, `:6542` | `sub_tasks/compose.py:139`, `:227`, `:359` | text unchanged for readable runtimes |

**Test consumers** (grep of every changed symbol and key across `tests/`; why each runs):

| File | Why |
|---|---|
| `tests/test_bf1065_routed_chain_standing_and_skill_data.py` | imported rig (`_officer_with_records`, `_RecordsQuery`, `_QUERY_TEXT`); J1 pops the skill key in the routed chain; J9 asserts `_oracle_context` after one routed run (`:229`, `:232`); J11 decide on a raising ontology |
| `tests/test_bf1062_s2_skill_paths_agent_overlay.py` | imported rig (`_rig`, `_crew`, `_switch`, `_Query`, `_Analysis`, `_Trust`, `_Ontology`); reads the skill key after a routed run (`:198`); `getsource` of the routed chain (`:337`) |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` | drives the routed chain |
| `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py` | imported rig (`_observation`); AST census over the whole module source (`:554-602`) |
| `tests/test_ad696_agentic_oracle_retrieval.py` | the lookup's writer, bound to a `MagicMock(spec=CognitiveAgent)` (`:206-261`); asserts `_oracle_context` values and that `_oracle_lookup` is not written (`:262`) |
| `tests/test_communications_settings.py` | seven direct calls of `_compose_dm_instructions` on a `MagicMock(spec=ProbOSRuntime)` (`:110-199`), grouped and flat |
| `tests/test_ad632f_activation_triggers.py` | `decide` with the external preload; asserts the skill key passed to the chain (`:312`) and absent (`:329`) |
| `tests/test_ad643a_intent_routing.py` | `getsource` of `decide` (`:324`, `:338`) and of the routed chain (`:344`, `:350`) |
| `tests/test_ad1270_boot_camp_trust.py` | classifies every function of the module that executes a chain (`:243-279`; `_maybe_dispatch_oracle_lookup` is in `_LOOKUP_PHASES`); the new helper executes nothing |
| `tests/test_ad1270_boot_camp_repair_a1.py` | drives the routed chain |
| `tests/test_ad1347_s4_chain_lookup.py` | drives the routed chain; the Ward Room lookup's flag sits on the line after the new call |
| `tests/test_bf1016_one_decision_per_think.py`, `tests/test_bf1016_s2_compose_reads_the_decision.py` | drive the routed chain's phase 2 on seeds |
| `tests/test_bf1020_s2_whole_post_lookup.py`, `tests/test_bf1020_s3_episode_sources.py` | drive the routed chain |
| `tests/test_bf688_chain_priority_inheritance.py` | `getsource` of both chain entries (`:121-135`) |
| `tests/test_bf922_fallback_gate.py` | `decide` through the chain fallback with `_load_augmentation_skills` mocked (`:185`) |
| `tests/test_bf934_s1_decision_routing.py` | `decide` at the entry line this slice extends; drives the routed chain |
| `tests/test_ad646b_chain_parity.py` | handler readers of `_oracle_context` (`:315`, `:375`) |
| `tests/test_bf922_output_grounding.py` | `_oracle_context` among the grounding sources (`:229`) |
| `tests/test_ad666_sensorium.py::TestTrackSensoriumBudget::test_tracking_preserves_chain_prompt_context_and_makes_no_llm_call` | routed chain run plus an AST count over its source (`:956-967`) |

Added by Revision 1 (F2): every other test file that calls the real `CognitiveAgent.decide` (section 11, A9; line numbers on `2d4fcbc65`):

| File | Why (receiver) |
|---|---|
| `tests/test_cognitive_agent.py` | `SampleCogAgent` and local subclasses (`:175`, `:185`, `:334-468`); `CognitiveAgent.decide` (`:318`) |
| `tests/test_cognitive_journal.py` | `_TestAgent(CognitiveAgent)` (`:234-312`) |
| `tests/test_bf864_decision_cache_key.py` | `_CacheProbeAgent(CognitiveAgent)` (`:123-385`); Builder's override falling through (`:403`) |
| `tests/test_ad632a_sub_task_foundation.py` | `CognitiveAgent` (`:613`, `:636`) |
| `tests/test_ad1192_owned_steps_dm.py` | `_OwnedViewAgent(CognitiveAgent)` (`:1349`, `:2269`, `:2271`) |
| `tests/test_ad573_memory_budget.py` | `CognitiveAgent` (`:176`) |
| `tests/test_ad595e_qualification_gate.py` | `CognitiveAgent` (`:313`, `:339`) |
| `tests/test_bf010_conversational_prompt.py` | `_TestCrewAgent(CognitiveAgent)` (`:56-115`) |
| `tests/test_bf901_s2_journal_token_provenance.py` | `_TestAgent(CognitiveAgent)` (`:137-238`) |
| `tests/test_bf924_compilation_trust.py` | a real `CognitiveAgent` (`:86-314`) |
| `tests/test_bf989_guided_reminiscence_recall.py` | `CognitiveAgent.decide(self, ...)` in `_chain_class` (`:552`) |
| `tests/test_replay_dispatch.py` | `ReplayTestAgent(CognitiveAgent)` (`:443-556`) |
| `tests/test_bf769_blocked_search_fails.py` | `WebSearchAgent` (`web_agents.py:591`, `_BundledMixin, CognitiveAgent`; `super().decide` at `:702`) |
| `tests/test_bf772_fetch_failures_are_honest.py` | `web_agents` agents (`super().decide` at `web_agents.py:452`) |
| `tests/test_bf807_truncation_reaches_readers.py` | `web_agents` agents (`:545`, `:572`) |
| `tests/test_bf889_read_page_sections.py` | `PageReaderAgent`, `WeatherAgent` (`web_agents`; `:110`, `:753`) |
| `tests/test_bf904b_dispatch_and_visiting.py` | `BuilderAgent` (`builder.py:2613` falls through to `super().decide`) |
| `tests/test_ward_room.py::TestEndorsementActivation::test_endorsement_prompt_in_ward_room_notification` | `_TestAgent(CognitiveAgent)` (`:1800`) |
| `tests/test_ward_room.py::TestEndorsementActivation::test_endorsement_prompt_in_proactive_think` | `_TestAgent(CognitiveAgent)` (`:1836`) |

Every test that calls the routed chain or `_compose_dm_instructions` is already in the first table (A9). Callers of `decide` on another class are not run: `BaseAgent` subclasses with their own `decide` (`ShellCommandAgent` in `test_ad1328_s2a_shell_agent.py`, `test_ad1328_s2b_seam_and_wiring.py`, `test_ad1328_s2b_tool_router_shell.py`; `FederationRecallAgent` in `test_ad479_federation_hardening.py`; `RedTeamAgent` in `test_red_team.py`; `CodeSearchAgent`, `FileSearchAgent`, `DirectoryListAgent`, `FileReaderAgent` in `test_bf895_rg_line_parse.py`, `test_bf908_floor_and_children.py`, `test_search_threads_and_running_code.py`; `BaseAgent` in `test_agent.py`), a source string scanned by `test_ad1343_seam_registry.py:105-110`, and every store, service, organ or gate `decide`. Tests that reach `decide` only through `handle_intent` (a fresh `perceive` dict each time) run in the broad gate.

Not run, with the reason: `tests/test_ward_room_dms.py:279-296` (a stand-in that rebuilds the flat-list string itself; calls no source); `tests/test_ad632c_analyze_handler.py`, `tests/test_ad632d_compose_handler.py`, `tests/test_ad632e_evaluate_reflect.py` (handler tests on a hand-built context; no agent code); `tests/test_ad626_skill_activation.py` and `tests/test_ad631_skill_effectiveness.py` (`_load_augmentation_skills` and `_decide_via_llm` are unchanged); `tests/fixtures/ad1028_golden/_capture_golden.py` (presets `_oracle_context` and renders the user message directly; no `decide`, no lookup). No standing-orders file, config file or doc is changed; `docs/research/ad-646-universal-cognitive-baseline.md` and `docs/development/roadmap-era-5-completed.md` name the keys historically and pin nothing.

## 5. Tests

New file `tests/test_bf1078_reused_observation_context.py` (section 6, Section 2). Red-first is measured on the base `src` with the new file.

| # | Test | Premise (checked by reading) | Base | Head |
|---|---|---|---|---|
| T1 | `test_the_dm_roster_falls_back_to_the_flat_list_when_the_ontology_cannot_be_read` | `hasattr(_rt, 'ontology')` at `:3242` calls the raising property | **red**: `RuntimeError: ontology unavailable` | green |
| T2 | `test_an_unreadable_callsign_registry_costs_only_the_roster` | `hasattr(_rt, 'callsign_registry')` at `:3242` calls the raising property | **red**: `RuntimeError: registry unavailable` | green |
| T3 | `test_the_routed_chain_carries_the_flat_roster_when_the_ontology_cannot_be_read` | before `:6542` the routed chain's ontology reads are guarded (`_skill_standing`, BF-1062 slice 4); `:6542` is not; `:6550-6569` is | **red**: `RuntimeError: ontology unavailable` out of `asyncio.run` | green |
| T4 | `test_a_proactive_single_call_reaches_the_model_when_the_ontology_cannot_be_read` | proactive is a conversation intent (`:4228`); `:4368` calls the roster unconditionally; `_decide_via_llm:4048-4051` has no `except`; the other ontology reads on the path are guarded (`:1859-1875`, `:9695-9739`, `:10573-10585`) | **red**: `RuntimeError: ontology unavailable` | green |
| T5 | `test_a_switch_between_two_single_calls_leaves_no_earlier_skill_text` | no executor, so `_should_activate_chain` is False (`:5966`); the proactive request frames the skill text when `ward_room_activity` is non-empty (`:11734-11740`, `_frame_task_with_skill:8776`) | **red**: `AssertionError` on `'# sci-aug body' not in second` | green |
| T6 | `test_a_chain_fallback_still_reuses_the_chain_s_own_skill_load` | external chain: preload `:3993-3996`, chain mocked to `None`, fallback `:4049`; the load is counted | green (1 load) | green (1 load) |
| T7 | `test_a_refused_second_lookup_hands_compose_no_earlier_records` | phase 2 COMPOSE on seeds (`:6743-6755`); the tier gate refuses at 0.3 (`query.py:258`) and returns `""`, which the lookup does not write (`:6044`) | **red**: `AssertionError` on the records text in run 2's COMPOSE user prompt | green |
| T8 | `test_the_recall_context_a_lookup_replaced_comes_back_on_the_next_run` | ANALYZE sees underscore keys (`sub_task.py:613-617`) | **red**: `AssertionError`, run 2's ANALYZE saw the records text, not the preload | green |
| T9 | `test_a_context_preloaded_between_runs_is_kept[other_text]`, `[equal_text]` | `equal_text` is a new object equal to the lookup's text (built by `"".join`) | green | green |
| T10 | `test_a_preloaded_context_with_no_lookup_survives_two_runs` | ensign: both lookups refused, no pair is written | green | green |
| T11 | `test_a_single_call_after_a_routed_lookup_renders_no_earlier_records` | executor removed, so `decide` takes the Ward Room single call, which renders `_oracle_context` (`:11499-11511`) | **red**: `AssertionError` on the records text in the model request | green |
| T12 | `test_an_external_chain_s_empty_preload_is_not_loaded_again_by_the_fallback[fresh]`, `[reused]` (Revision 1, F1) | external chain, chain mocked to `None`, every applicable skill (`all-aug`, `sci-aug`) switched Off before the counted run; the preload loads `""` (`:3993-3996`); the fallback loads again only while the key is absent (`:4156`). `reused`: run 1, with both On, wrote the text into the same dict | `fresh` **red**: `[0, 0]` (the base loads twice: the empty preload writes nothing); `reused` green: `[0]` (the stale run-1 key blocks the reload; the K2 staleness T5 pins) | green `[0]` both |
| T13 | `test_the_dm_roster_reads_each_runtime_attribute_once` (Revision 1, the loop mutant) | `_RosterRuntime` counts each property read and returns one object per attribute; the base reads `ontology` through `hasattr`, `_rt.ontology` and once per listed crew member (two) at `:3242`, `:3250`, and `callsign_registry` through `hasattr` and `.all_callsigns()` | **red**: `{'ontology': 4, 'callsign_registry': 2} != {'ontology': 1, 'callsign_registry': 1}` | green |

**Red-first count:** new file 15 cases, 10 red (T1, T2, T3, T4, T5, T7, T8, T11, T12 `fresh`, T13), 5 green guards (T6, T9 x2, T10, T12 `reused`). Edited existing tests: none.

**Against the candidate as reviewed** (`92c4e177c`, the new file of this revision on its `src`): T12 `fresh` and `reused` **red** (`[0, 0]`: the entry pop leaves an empty preload's key absent); every other case green, T13 included (the reviewed code reads each attribute once). **Against the repair:** all 15 green.

**Rig premises I could not execute** (no test run while drafting): T12 switches `all-aug` (department `*`) Off for one agent through the same route T5 uses for `sci-aug` (the reviewer's F1 probe switched every applicable skill Off on this rig). T4, T5, T6, T11 and T12 drive `decide` on bare runtimes (`_RosterRuntime`, BF-1062 slice 2's `_StandingRuntime`, BF-1065's `_ShipRuntime`). BF-1065's J11 drives `decide` on a bare runtime for a direct message and BF-1062 slice 4 (`:512-525`) for a task intent; the proactive and Ward Room branches read the runtime through `getattr`/`hasattr` (section 10), but this is a reading, not a run. T7 runs phase 2 on `_ShipRuntime`; BF-1065's `_compose_request` runs phase 2 on BF-1062 slice 2's runtime. If the red-first run shows any red other than the one named above (an `AttributeError` from a rig), stop and hand it to the Architect: that is a rig premise, not the change.

## 6. Implementation

### Section 1: `src/probos/cognitive/cognitive_agent.py`

**P-CA-1** (`:122-127`, the module helper after `_attach_run_provenance`)

SEARCH:
```python
    invocations = observation.get("_dm_tool_invocations")
    if invocations is not None:
        decision["_dm_tool_invocations"] = invocations


def _accumulate_pass_failures(observation: dict, outcome: Any) -> None:
```

REPLACE:
```python
    invocations = observation.get("_dm_tool_invocations")
    if invocations is not None:
        decision["_dm_tool_invocations"] = invocations


#: BF-1078 (#2143): the observation key holding the pair AD-696's Oracle lookup wrote:
#: (its own text, the ``_oracle_context`` value it replaced, or None).
_ORACLE_LOOKUP_WRITE_KEY = "_oracle_lookup_write"


def _restore_oracle_context_before_lookup(observation: dict) -> None:
    """BF-1078 (#2143): hand back the Oracle context an observation held before an earlier lookup.

    AD-696's lookup writes ``_oracle_context`` only when it succeeds, over whatever the
    recall preload left there, and keeps the pair under ``_ORACLE_LOOKUP_WRITE_KEY``. A
    later run of the same observation calls this before anything reads the key: while it
    still holds the lookup's own text (the same object), the replaced value comes back,
    or the key goes when there was none, so a refused lookup (a rank that fell, a
    clearance revoked) never passes on an earlier answer. A context written since (a
    fresh recall preload) is another object and is kept.
    """
    written = observation.pop(_ORACLE_LOOKUP_WRITE_KEY, None)
    if written is None:
        return
    lookup_text, replaced = written
    if observation.get("_oracle_context") is not lookup_text:
        return
    if replaced is None:
        observation.pop("_oracle_context", None)
    else:
        observation["_oracle_context"] = replaced


def _accumulate_pass_failures(observation: dict, outcome: Any) -> None:
```

**P-CA-2** (`:3240-3279`, K1: each runtime attribute read once, inside a guard)

SEARCH:
```python
        # Build department-grouped roster
        _dm_crew_list = ""
        if hasattr(_rt, 'callsign_registry') and hasattr(_rt, 'ontology') and _rt.ontology:
            try:
                _all_cs = _rt.callsign_registry.all_callsigns()
                _self_atype = getattr(self, 'agent_type', '')
                dept_groups: dict[str, list[str]] = {}
                for atype, cs in _all_cs.items():
                    if atype == _self_atype or not cs:
                        continue
                    dept_id = _rt.ontology.get_agent_department(atype)
                    dept_name = (dept_id or "bridge").capitalize()
                    dept_groups.setdefault(dept_name, []).append(f"@{cs}")
                if dept_groups:
                    parts = []
                    for dn in sorted(dept_groups):
                        members = ", ".join(sorted(dept_groups[dn]))
                        parts.append(f"{dn}: {members}")
                    _dm_crew_list = "Available crew to DM:\n" + "\n".join(parts) + "\n"
            except Exception:
                logger.debug("Cognitive agent context failed", exc_info=True)
                try:
                    _all_cs = _rt.callsign_registry.all_callsigns()
                    _self_atype = getattr(self, 'agent_type', '')
                    _crew_entries = [f"@{cs}" for atype, cs in _all_cs.items()
                                     if atype != _self_atype and cs]
                    if _crew_entries:
                        _dm_crew_list = f"Available crew to DM: {', '.join(sorted(_crew_entries))}\n"
                except Exception:
                    logger.debug("Crew list building failed", exc_info=True)
        elif hasattr(_rt, 'callsign_registry'):
            try:
                _all_cs = _rt.callsign_registry.all_callsigns()
                _self_atype = getattr(self, 'agent_type', '')
                _crew_entries = [f"@{cs}" for atype, cs in _all_cs.items()
                                 if atype != _self_atype and cs]
                if _crew_entries:
                    _dm_crew_list = f"Available crew to DM: {', '.join(sorted(_crew_entries))}\n"
            except Exception:
                logger.debug("Crew list building failed", exc_info=True)
```

REPLACE:
```python
        # Build department-grouped roster
        _dm_crew_list = ""
        # BF-1078 (#2143): each runtime attribute is read once, inside a guard (the
        # BF-1065 ``_build_crew_complement`` shape). ``hasattr`` lets every exception but
        # AttributeError through, so a runtime whose ``ontology`` property raised failed
        # every caller of this block: the Ward Room and proactive single calls and both
        # chains. Tier 2, logged at debug: an unreadable ontology costs the department
        # grouping (the flat list below), an unreadable registry costs the roster.
        try:
            _registry = getattr(_rt, 'callsign_registry', None)
        except Exception:
            logger.debug("BF-1078: callsign registry unreadable for the DM roster", exc_info=True)
            _registry = None
        _ontology = None
        if _registry is not None:
            try:
                _ontology = getattr(_rt, 'ontology', None) or None
            except Exception:
                logger.debug("BF-1078: ontology unreadable; the DM roster is not grouped", exc_info=True)
        if _registry is not None and _ontology is not None:
            try:
                _all_cs = _registry.all_callsigns()
                _self_atype = getattr(self, 'agent_type', '')
                dept_groups: dict[str, list[str]] = {}
                for atype, cs in _all_cs.items():
                    if atype == _self_atype or not cs:
                        continue
                    dept_id = _ontology.get_agent_department(atype)
                    dept_name = (dept_id or "bridge").capitalize()
                    dept_groups.setdefault(dept_name, []).append(f"@{cs}")
                if dept_groups:
                    parts = []
                    for dn in sorted(dept_groups):
                        members = ", ".join(sorted(dept_groups[dn]))
                        parts.append(f"{dn}: {members}")
                    _dm_crew_list = "Available crew to DM:\n" + "\n".join(parts) + "\n"
            except Exception:
                logger.debug("Cognitive agent context failed", exc_info=True)
                try:
                    _all_cs = _registry.all_callsigns()
                    _self_atype = getattr(self, 'agent_type', '')
                    _crew_entries = [f"@{cs}" for atype, cs in _all_cs.items()
                                     if atype != _self_atype and cs]
                    if _crew_entries:
                        _dm_crew_list = f"Available crew to DM: {', '.join(sorted(_crew_entries))}\n"
                except Exception:
                    logger.debug("Crew list building failed", exc_info=True)
        elif _registry is not None:
            try:
                _all_cs = _registry.all_callsigns()
                _self_atype = getattr(self, 'agent_type', '')
                _crew_entries = [f"@{cs}" for atype, cs in _all_cs.items()
                                 if atype != _self_atype and cs]
                if _crew_entries:
                    _dm_crew_list = f"Available crew to DM: {', '.join(sorted(_crew_entries))}\n"
            except Exception:
                logger.debug("Crew list building failed", exc_info=True)
```

Behaviour kept, by case: registry present and ontology truthy: grouped (as `:3242`). Ontology `None` or falsy: flat (as `:3270`). Registry attribute present but `None`: the old code entered a branch, raised `AttributeError` on `.all_callsigns()` and caught it, leaving no roster; the new code skips both branches, leaving no roster. A `MagicMock(spec=ProbOSRuntime)` (`test_communications_settings.py:116`) behaves as before: both attributes are set or auto-created.

**P-CA-3** (`:3908-3910`, K2 and K10 at `decide` entry)

SEARCH:
```python
        observation.pop("_intended_actions", None)  # BF-934: the key holds this turn's triage or nothing; a dict that is decided on again never carries an older decision in
        if not self._llm_client:
            return {"action": "error", "reason": "No LLM client available"}
```

REPLACE:
```python
        observation.pop("_intended_actions", None)  # BF-934: the key holds this turn's triage or nothing; a dict that is decided on again never carries an older decision in
        # BF-1078 (#2143): the same rule for this run's skill text and Oracle answer. The
        # single call loads skills only while the key is absent and the external chain's
        # preload writes it only when it loads something, so a dict decided on again kept
        # an earlier run's text (a skill since switched Off). Whatever this decide loads
        # below is this run's, so a chain's fallback still reuses the chain's own load.
        observation.pop("_augmentation_skill_instructions", None)
        _restore_oracle_context_before_lookup(observation)
        if not self._llm_client:
            return {"action": "error", "reason": "No LLM client available"}
```

**P-CA-4** (`:6568-6571`, K10 at the routed chain's per-chain reset, before triage reads the key)

SEARCH:
```python
        except Exception:
            observation["_recall_tier"] = None  # Gate-closed by default
        observation["_oracle_lookup_fired"] = False  # AD-696 (DLog #4)
        observation["_ward_room_lookup_fired"] = False  # AD-1347 S4 (once per chain)
```

REPLACE:
```python
        except Exception:
            observation["_recall_tier"] = None  # Gate-closed by default
        # BF-1078 (#2143): the lookup below is this chain's; an earlier run's answer goes first.
        _restore_oracle_context_before_lookup(observation)
        observation["_oracle_lookup_fired"] = False  # AD-696 (DLog #4)
        observation["_ward_room_lookup_fired"] = False  # AD-1347 S4 (once per chain)
```

**P-CA-5** (`:6041-6046`, K10: the lookup records the pair it writes)

SEARCH:
```python
        for r in results:
            if r.sub_task_type == SubTaskType.QUERY and r.success and r.result:
                formatted = r.result.get("oracle_lookup", "")
                if formatted:
                    observation["_oracle_context"] = formatted
                break
```

REPLACE:
```python
        for r in results:
            if r.sub_task_type == SubTaskType.QUERY and r.success and r.result:
                formatted = r.result.get("oracle_lookup", "")
                if formatted:
                    # BF-1078 (#2143): what this run wrote and replaced, for the next run's restore.
                    observation[_ORACLE_LOOKUP_WRITE_KEY] = (formatted, observation.get("_oracle_context"))
                    observation["_oracle_context"] = formatted
                break
```

**P-CA-6** (Revision 1, F1; `2d4fcbc65` `:4031-4035`, in `decide`'s external-chain branch: the preload records an empty load)

SEARCH:
```python
            # External chains get all augmentation skills (pre-AD-643 behavior)
            if observation.get("intent") in _CHAIN_ELIGIBLE_INTENTS:
                _aug = self._load_augmentation_skills(observation.get("intent", ""))
                if _aug:
                    observation["_augmentation_skill_instructions"] = _aug
```

REPLACE:
```python
            # External chains get all augmentation skills (pre-AD-643 behavior)
            if observation.get("intent") in _CHAIN_ELIGIBLE_INTENTS:
                # BF-1078 (#2143): written even when empty, so the key records that this run
                # loaded and the fallback's single call (BF-180's presence check) does not load
                # again. Every reader tests the text for truth, so empty renders nothing.
                observation["_augmentation_skill_instructions"] = self._load_augmentation_skills(
                    observation.get("intent", ""),
                )
```

SEARCH 5 lines, REPLACE 8 lines: +3, inside the class. The comment line `# External chains get all augmentation skills` occurs once (`:4031`; the routed chain's `if _aug:` at `:6708` has no such comment). `_load_augmentation_skills` returns `str` on every path (`:8723-8778`), so the key is always a string. An ineligible intent writes nothing, as before (`test_ad632f:329`).

### Section 2: `tests/test_bf1078_reused_observation_context.py` (new file, full)

```python
"""BF-1078 (#2143, wave 5 slice 1): a reused observation, and a runtime whose reads raise.

- K1: ``_compose_dm_instructions`` reads the callsign registry and the ontology once
  each, inside a guard: an unreadable ontology costs the department grouping (the flat
  list stays), an unreadable registry costs the roster; the single calls and the
  chains no longer fail on a runtime property that raises.
- K2: ``decide`` starts each run without the skill text, so a single call after the
  Captain's switch loads this run's skills, and a chain's fallback still reuses the
  chain's own load, an empty one included (BF-180).
- K10: the routed chain's Oracle lookup hands back the context it replaced on the next
  run, so a refused lookup (a rank that fell) passes no earlier records to ANALYZE,
  COMPOSE or the single call, while a context preloaded since is kept.

Rigs: BF-1065's (a real ``CognitiveAgent`` on a real ``SubTaskExecutor`` whose QUERY
step passes the Oracle lookup to the real ``QueryHandler`` and its tier gate) for K10;
BF-1062 slice 2's (AD-983b's runtime, the real catalog, the Captain's switch through
the real route) for K2; a runtime holding a callsign registry whose ontology or
registry read raises (the BF-924 finding-4 shape) for K1.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s4_department_and_rank_for_the_skill_loaders as s4
from tests import test_bf1065_routed_chain_standing_and_skill_data as w1

_AGENT_TYPE = "science_officer"
_SENIOR = 0.9  # Rank.from_trust: senior, recall tier ORACLE (BF-1065's J9 table)
_ENSIGN = 0.3  # ensign, recall tier BASIC: the lookup is refused at its tier gate
_RECORDS = f"[records: {w1._QUERY_TEXT}]"  # what BF-1065's stand-in Oracle answers
_RECALL = "[recall preload: coolant loop]"
_NOTEBOOK = ("oracle_query", "notebook")  # no communication action: the chain returns None after triage
_REPLY = ("oracle_query", "ward_room_reply")  # phase 2 runs COMPOSE on the triage's seeds
_FLAT_ROSTER = "Available crew to DM: @Chapel, @Forge\n"


# --- K1: the DM roster's runtime reads are guarded -------------------------------------


class _Roster:
    """The one callsign registry read the roster makes."""

    def all_callsigns(self) -> dict[str, str]:
        return {_AGENT_TYPE: "sci-1", "engineering_officer": "Forge", "medical_officer": "Chapel"}


class _RosterRuntime:
    """A callsign registry, an ontology and a trust network; the ontology or the registry read may raise.

    Each property counts its reads and returns one object, so a second read renders the
    same text and only the count tells it apart (T13).
    """

    def __init__(self, unreadable: str = "") -> None:
        assert unreadable in ("", "ontology", "callsign_registry")
        self._unreadable = unreadable
        self.trust_network = s2._Trust({"sci-1": _ENSIGN})
        self.reads = {"ontology": 0, "callsign_registry": 0}
        self._ontology = s2._Ontology({
            _AGENT_TYPE: "science", "engineering_officer": "engineering", "medical_officer": "medical",
        })
        self._registry = _Roster()

    @property
    def ontology(self) -> Any:
        self.reads["ontology"] += 1
        if self._unreadable == "ontology":
            raise RuntimeError("ontology unavailable")
        return self._ontology

    @property
    def callsign_registry(self) -> Any:
        self.reads["callsign_registry"] += 1
        if self._unreadable == "callsign_registry":
            raise RuntimeError("registry unavailable")
        return self._registry


def _bare_agent(runtime: Any) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent.agent_type = _AGENT_TYPE
    agent._runtime = runtime
    return agent


def _crew_agent(runtime: Any) -> CognitiveAgent:
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = runtime
    return agent


def test_the_dm_roster_falls_back_to_the_flat_list_when_the_ontology_cannot_be_read() -> None:
    text = _bare_agent(_RosterRuntime("ontology"))._compose_dm_instructions()

    assert _FLAT_ROSTER in text, text
    assert "Engineering:" not in text


def test_an_unreadable_callsign_registry_costs_only_the_roster() -> None:
    text = _bare_agent(_RosterRuntime("callsign_registry"))._compose_dm_instructions(brief=True)

    assert "[DM @callsign]" in text
    assert "Available crew to DM" not in text


def test_the_routed_chain_carries_the_flat_roster_when_the_ontology_cannot_be_read() -> None:
    agent = _crew_agent(_RosterRuntime("ontology"))
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, s2._Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    observation = s4._observation()

    # notebook is not a communication action: the chain hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    assert _FLAT_ROSTER in observation["_crew_manifest"]


def test_a_proactive_single_call_reaches_the_model_when_the_ontology_cannot_be_read() -> None:
    agent = _crew_agent(_RosterRuntime("ontology"))
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({
        "intent": "proactive_think", "intent_id": "bf1078-k1", "context": "",
        "params": {"context_parts": {}},
    }))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1
    assert "@Forge" in repr(llm.last_request)


def test_the_dm_roster_reads_each_runtime_attribute_once() -> None:
    """One read each, the loop included: a property with a cost or a side effect is not read per crew member."""
    runtime = _RosterRuntime()

    text = _bare_agent(runtime)._compose_dm_instructions()

    assert "Engineering: @Forge" in text and "Medical: @Chapel" in text, text  # premise: grouped
    assert runtime.reads == {"ontology": 1, "callsign_registry": 1}


# --- K2: the skill text is this run's on every path ------------------------------------


def _think() -> dict:
    """A free proactive think showing one Ward Room thread, so the single call frames the skill text (AD-626)."""
    return {
        "intent": "proactive_think",
        "intent_id": "bf1078-k2",
        "context": "",
        "params": {"context_parts": {"ward_room_activity": [
            {"type": "thread", "thread_id": "t-1", "author": "Pike", "body": "Coolant reading is high."},
        ]}},
    }


def test_a_switch_between_two_single_calls_leaves_no_earlier_skill_text(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    llm = MockLLMClient()
    agent._llm_client = llm
    observation = _think()
    asyncio.run(agent.decide(observation))
    first = observation.get("_augmentation_skill_instructions", "")
    assert "# all-aug body" in first and "# sci-aug body" in first, first  # premise: run 1 loads both
    assert "# sci-aug body" in repr(llm.last_request)  # premise: the request carries the text
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")

    asyncio.run(agent.decide(observation))

    second = observation.get("_augmentation_skill_instructions", "")
    assert "# sci-aug body" not in second, second
    assert "# all-aug body" in second, second
    assert "# sci-aug body" not in repr(llm.last_request)
    assert sorted(e.name for e in agent._augmentation_skills_used) == ["all-aug"]


def test_a_chain_fallback_still_reuses_the_chain_s_own_skill_load(tmp_path: Path) -> None:
    """External chain (AD-632f): the preload loads once, the chain falls back, the single call reuses it."""
    runtime, _client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    llm = MockLLMClient()
    agent._llm_client = llm
    loads: list[str] = []
    real_load = agent._load_augmentation_skills

    def counting_load(intent: str) -> str:
        loads.append(intent)
        return real_load(intent)

    agent._load_augmentation_skills = counting_load  # type: ignore[method-assign]
    agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")
    agent._execute_sub_task_chain = AsyncMock(return_value=None)  # type: ignore[method-assign]

    asyncio.run(agent.decide(_think()))

    assert loads == ["proactive_think"]
    assert "# sci-aug body" in repr(llm.last_request)


@pytest.mark.parametrize("reused", [False, True], ids=["fresh", "reused"])
def test_an_external_chain_s_empty_preload_is_not_loaded_again_by_the_fallback(tmp_path: Path, reused: bool) -> None:
    """External chain (AD-632f) whose preload loads nothing: the fallback reuses that empty load (BF-180)."""
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    agent._llm_client = MockLLMClient()
    lengths: list[int] = []
    real_load = agent._load_augmentation_skills

    def counting_load(intent: str) -> str:
        text = real_load(intent)
        lengths.append(len(text))
        return text

    agent._load_augmentation_skills = counting_load  # type: ignore[method-assign]
    agent._execute_sub_task_chain = AsyncMock(return_value=None)  # type: ignore[method-assign]
    observation = _think()
    if reused:
        agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")
        asyncio.run(agent.decide(observation))
        assert lengths and lengths[0] > 0, lengths  # premise: run 1's preload loads both skills
    s2._switch(client, "sci-1", "all-aug", False, "off for this agent")
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")
    lengths.clear()
    agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")

    asyncio.run(agent.decide(observation))

    assert lengths == [0], lengths


# --- K10: the Oracle context is this run's ---------------------------------------------


class _SeesTheRecords:
    """ANALYZE with no model call: it keeps the Oracle context it is shown, then asks Ship's Records."""

    def __init__(self, actions: tuple[str, ...]) -> None:
        self._actions = list(actions)
        self.seen: list[Any] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.seen.append(context.get("_oracle_context"))
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": list(self._actions), "oracle_query_text": w1._QUERY_TEXT},
            success=True,
        )


class _ComposeSees:
    """COMPOSE with no model call: it builds the real Ward Room compose request and keeps its user prompt."""

    def __init__(self) -> None:
        self.user_prompts: list[str] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        _system_prompt, user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        self.user_prompts.append(user_prompt)
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _routed(
    agent: CognitiveAgent, observation: dict, actions: tuple[str, ...], compose: _ComposeSees | None = None,
) -> tuple[_SeesTheRecords, Any]:
    """One routed run on ``observation``: (the ANALYZE stand-in, the chain's decision)."""
    analyze = _SeesTheRecords(actions)
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, w1._RecordsQuery(agent._runtime))
    executor.register_handler(SubTaskType.ANALYZE, analyze)
    if compose is not None:
        executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    return analyze, asyncio.run(agent._execute_chain_with_intent_routing(observation))


def _rank_falls(agent: CognitiveAgent) -> None:
    agent._runtime.trust_network.scores[agent.id] = _ENSIGN


def test_a_refused_second_lookup_hands_compose_no_earlier_records() -> None:
    agent, oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    compose = _ComposeSees()
    _first, decision = _routed(agent, observation, _REPLY, compose)
    assert decision is not None and _RECORDS in compose.user_prompts[-1]  # premise: run 1's COMPOSE has them
    _rank_falls(agent)

    second, decision = _routed(agent, observation, _REPLY, compose)

    assert decision is not None and len(compose.user_prompts) == 2
    assert oracle.queries == [w1._QUERY_TEXT]  # run 2's lookup was refused at the tier gate
    assert second.seen == [None]
    assert _RECORDS not in compose.user_prompts[-1], compose.user_prompts[-1]


def test_the_recall_context_a_lookup_replaced_comes_back_on_the_next_run() -> None:
    agent, oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    observation["_oracle_context"] = _RECALL  # the recall preload, as _recall_relevant_memories writes it
    first, _ = _routed(agent, observation, _NOTEBOOK)
    assert first.seen == [_RECALL] and observation["_oracle_context"] == _RECORDS  # premise: replaced
    _rank_falls(agent)

    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert oracle.queries == [w1._QUERY_TEXT]
    assert second.seen == [_RECALL]
    assert observation.get("_oracle_context") == _RECALL


@pytest.mark.parametrize("which", ["other_text", "equal_text"])
def test_a_context_preloaded_between_runs_is_kept(which: str) -> None:
    """A caller's fresh preload is kept, even when its text equals the lookup's (identity, not equality)."""
    agent, _oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    _routed(agent, observation, _NOTEBOOK)
    assert observation["_oracle_context"] == _RECORDS  # premise: run 1's lookup wrote
    fresh = "[recall preload: a later recall]" if which == "other_text" else "".join(["[records: ", w1._QUERY_TEXT, "]"])
    observation["_oracle_context"] = fresh
    _rank_falls(agent)

    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert second.seen == [fresh]
    assert observation["_oracle_context"] == fresh


def test_a_preloaded_context_with_no_lookup_survives_two_runs() -> None:
    agent, oracle = w1._officer_with_records(_ENSIGN)
    observation = s4._observation()
    observation["_oracle_context"] = _RECALL

    first, _ = _routed(agent, observation, _NOTEBOOK)
    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert oracle.queries == []
    assert first.seen == [_RECALL] and second.seen == [_RECALL]
    assert observation["_oracle_context"] == _RECALL


def test_a_single_call_after_a_routed_lookup_renders_no_earlier_records() -> None:
    agent, _oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    _routed(agent, observation, _NOTEBOOK)
    assert observation["_oracle_context"] == _RECORDS  # premise: run 1's lookup wrote
    agent.set_sub_task_executor(None)  # the next decide takes the Ward Room single call
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide(observation))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1
    assert _RECORDS not in repr(llm.last_request)
    assert "_oracle_context" not in observation
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-CA-2: the ontology read moved out of its `try` (`_ontology = getattr(_rt, 'ontology', None) or None` before the `if`, unguarded) | T1, T3, T4 (`RuntimeError`) |
| M2 | P-CA-2: the ontology `except` also sets `_registry = None` (no roster on an unreadable ontology) | T1 (`_FLAT_ROSTER` missing), T3 |
| M3 | P-CA-2: the registry read without its `try` | T2 (`RuntimeError`) |
| M4 | P-CA-3: the skill-text pop deleted | T5 |
| M5 | P-CA-3's skill-text pop moved to the first line of `_decide_via_llm` | T6 (`loads == ['proactive_think', 'proactive_think']`) |
| M6 | P-CA-4 deleted (no restore at the routed entry) | T7, T8 (both drive the routed chain directly, not through `decide`) |
| M7 | P-CA-3's restore call deleted | T11 |
| M8 | P-CA-5's pair line deleted | T7, T8, T11 |
| M9 | the helper's identity check deleted (restore whenever a pair exists) | T9 `other_text` and `equal_text` (run 2's ANALYZE sees `None`) |
| M10 | the helper pops `_oracle_context` instead of restoring `replaced` | T8 (run 2 sees `None`, not the preload) |
| M11 | the helper pops `_oracle_context` before reading the pair (unconditional) | T10, T8 (run 1's ANALYZE sees `None`) |
| M12 | the helper compares with `!=` instead of `is not` | T9 `equal_text` (the equal copy is restored away) |
| M13 | P-CA-6 made conditional again (`if _aug:` around the write, as the base) | T12 `fresh` and `reused` (`[0, 0]`) |
| M14 | P-CA-2's loop calling `_rt.ontology.get_agent_department` instead of `_ontology.get_agent_department` (Revision 1: was listed as equivalent; same text, three reads) | T13 (`reads["ontology"] == 3`) |

**Equivalent:** none known. **Totals:** 14 to kill. Killers are predictions from the code read. M5 (the pop moved into `_decide_via_llm`) is still killed by T6 with P-CA-6 in place: the preload writes, the moved pop drops it, the fallback loads again. One campaign of record on the overlay of section 6, recording the sha256 of `cognitive_agent.py` and the new test file; rerun only the mutants whose file differs. Revision 2 holds the campaign of record, run on `2c8c44492`. Test set: the new file, `tests/test_communications_settings.py`, `tests/test_ad696_agentic_oracle_retrieval.py`, `tests/test_bf1065_routed_chain_standing_and_skill_data.py`, `tests/test_ad632f_activation_triggers.py`.

**What this proves.** A raising `ontology` or `callsign_registry` costs only the roster's grouping or the roster, on the unit, the routed chain and the proactive single call (T1 to T4), and the roster reads each attribute once (T13); a reused observation on the single call loads this run's skills after the Captain's switch, and a chain's fallback still loads once, when its preload loaded nothing too (T5, T6, T12); a refused second lookup leaves no earlier records in ANALYZE, COMPOSE or the single call's request, the context a lookup replaced comes back, and a preload written since or never replaced is kept (T7 to T11). **What it does not prove.** The Ward Room single call and the external chain with a raising ontology (same function, covered by T1, not driven); the external chain's rendered text after a switch on a reused dict (same entry line as T5; T12 `reused` counts its loads, not its text); the recall preload's own staleness when a caller reruns recall (F1); anything about the live vessel, where each intent gets a new observation.

## 8. What This Does NOT Change

- No reader of `_oracle_context`, `_augmentation_skill_instructions` or `_crew_manifest`; the roster's text for a readable runtime; `_build_crew_complement`.
- The recall preload (`_recall_relevant_memories`, `:12261-12321`), AD-696's tier gate (`sub_tasks/query.py`), `_load_augmentation_skills`, the skill catalog, the Captain's switch.
- BF-1065's routed pop (`:6611`) and BF-934's pops stay as they are; the routed chain still writes the skill key only when it loads something (`:6670`, `:6735`); `_decide_via_llm`'s BF-180 presence check (`:4156-4159`) is unchanged.
- No event type, config field, store, API shape, standing-orders text or HXI file. No file of BF-1079 or BF-1080.

## 9. Acceptance Criteria

1. Section 6 applies to base `2d4fcbc65` and, as Revision 2 measured, to `2c8c44492`: every SEARCH occurs once in its file. After the build `git status` shows only `src/probos/cognitive/cognitive_agent.py` and the new test file (plus this prompt and the trackers in their own commits).
2. Red-first (the new file on the base `src`): 15 cases, 10 red with the failures named in section 5 (T1, T2, T3, T4 `RuntimeError`; T5, T7, T8, T11, T12 `fresh`, T13 `AssertionError`), 5 green (T6, T9 x2, T10, T12 `reused`). On the candidate as reviewed (`92c4e177c` `src`): T12 `fresh` and `reused` red (`[0, 0]`), the other 13 green. Any other failure is a rig premise: stop and hand it to the Architect.
3. The focused command passes at `-n 0`.
4. The campaign kills M1 to M14.
5. `uvx ruff check src/probos/cognitive/cognitive_agent.py tests/test_bf1078_reused_observation_context.py` is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans on `2c8c44492` (Revision 2's AST measurement, matched by `wc -l` = 13,500 and `grep -c -E "^    (async )?def "` = 209): `CognitiveAgent` is `:1179-13500`, the last top-level statement, 12,322 lines, 209 direct methods, baselined with triggers `[lines, methods]` (`architecture-baseline.yaml:424-428`). The candidate (the oracle's emit on `2c8c44492`; AST, `wc -l` = 13,559, grep count 209): `:1207-13559`, 12,353 lines, 209 methods (+28 before the class from P-CA-1; +31 inside: P-CA-2 +17, P-CA-3 +7, P-CA-4 +2, P-CA-5 +2, P-CA-6 +3 (SEARCH 5 lines, REPLACE 8; it adds no `def`, the helper is module level)); the file is 13,559 lines. Both triggers were already in the baselined set at 12,322 lines and 209 methods, so 12,353 changes neither the set nor its members (P1). Earlier records measured other trees and are superseded: the drafting base's `:1199-13518` (12,320 lines), and Revision 1's `:1221-13557` (12,337 lines) and `:1249-13616` (12,368), which review round 2 measured as `:1240-13575` (12,336 lines) on `e67ddf06a` and `:1268-13634` (12,367) for the candidate on it. No `asyncio.create_task`, no private cross-object access added. New test classes: `_Roster` 1 method, `_RosterRuntime` 3, `_SeesTheRecords` 2, `_ComposeSees` 2.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (38 files, then 3 quoted node ids last: 41 entries; Revision 1 added 17 files and 2 node ids, section 4):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1078_reused_observation_context.py tests/test_bf1065_routed_chain_standing_and_skill_data.py tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_communications_settings.py tests/test_ad632f_activation_triggers.py tests/test_ad643a_intent_routing.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1270_boot_camp_repair_a1.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf1016_one_decision_per_think.py tests/test_bf1016_s2_compose_reads_the_decision.py tests/test_bf1020_s2_whole_post_lookup.py tests/test_bf1020_s3_episode_sources.py tests/test_bf688_chain_priority_inheritance.py tests/test_bf922_fallback_gate.py tests/test_bf934_s1_decision_routing.py tests/test_ad646b_chain_parity.py tests/test_bf922_output_grounding.py tests/test_cognitive_agent.py tests/test_cognitive_journal.py tests/test_bf864_decision_cache_key.py tests/test_ad632a_sub_task_foundation.py tests/test_ad1192_owned_steps_dm.py tests/test_ad573_memory_budget.py tests/test_ad595e_qualification_gate.py tests/test_bf010_conversational_prompt.py tests/test_bf901_s2_journal_token_provenance.py tests/test_bf924_compilation_trust.py tests/test_bf989_guided_reminiscence_recall.py tests/test_replay_dispatch.py tests/test_bf769_blocked_search_fails.py tests/test_bf772_fetch_failures_are_honest.py tests/test_bf807_truncation_reaches_readers.py tests/test_bf889_read_page_sections.py tests/test_bf904b_dispatch_and_visiting.py "tests/test_ad666_sensorium.py::TestTrackSensoriumBudget::test_tracking_preserves_chain_prompt_context_and_makes_no_llm_call" "tests/test_ward_room.py::TestEndorsementActivation::test_endorsement_prompt_in_ward_room_notification" "tests/test_ward_room.py::TestEndorsementActivation::test_endorsement_prompt_in_proactive_think" -q -n 0
```

Expected: 15 cases in the new file, all green; every other file at its base count, all green.

## 10. Verified Against Codebase (2026-12-15: the drafting base `a5d62fd2aed1`, then Revision 1 on `2d4fcbc65` below)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                           a5d62fd2aed109d8dec848d3a1d678d196d69495
git ls-files --eol src/probos/cognitive/cognitive_agent.py   i/lf w/crlf
wc -l src/probos/cognitive/cognitive_agent.py                13518
grep -c -E "^    (async )?def " cognitive_agent.py            209  (first at :1494 __init__; none before :1199)
grep -n -E "^class " cognitive_agent.py                        638, 646, 680, 1199 CognitiveAgent (last top-level)

grep -n "def _compose_dm_instructions|hasattr(_rt, 'ontology')|_compose_dm_instructions(" cognitive_agent.py
  3234 def _compose_dm_instructions; 3242 the unguarded hasattr line; 4313 (WR, brief); 4368 (proactive); 6366; 6542
grep -n "is_conversation =" cognitive_agent.py               4228 ... ("direct_message", "ward_room_notification", "proactive_think")
grep -n "_augmentation_skill_instructions" cognitive_agent.py
  3994-3996 external preload (writes only if _aug); 4156-4159 single-call load only if absent; 6611 pop (BF-1065);
  6668-6670, 6735 routed writes; 11532 WR read; 11734 proactive read (with wr_activity)
grep -n "_oracle_context|_oracle_lookup_fired" src/
  cognitive_agent 5990, 6006 (flag), 6045 (lookup write, only if formatted), 6570 (flag reset), 11199, 11499 (single-call renders),
  12285, 12318 (recall writes), 12355; compose.py:499; analyze.py:134; tools/oracle_query_tool.py:5 (docstring)
grep -n "BF-934: the key holds this turn" cognitive_agent.py  3908 (decide entry)
grep -n "_intended_actions" (routed)                          6489 observation.pop("_intended_actions", None)
grep -n "_recall_relevant_memories(|await self.decide(" cognitive_agent.py   7846 recall, 7881 decide (lifecycle)
Read cognitive_agent.py:3143-3172                            perceive builds a new dict literal at :3155
grep -n "_execute_chain_with_intent_routing(observation|_maybe_dispatch_oracle_lookup(" src/   4030 only; 6663 only
Read cognitive_agent.py:5947-5978                            gate 1: executor None -> False (:5966)
Read sub_tasks/query.py:238-306                              tier gate :258 returns {"oracle_lookup": ""}; oracle.query_formatted
Read sub_task.py:609-617                                     underscore keys pass the step filter; QUERY gets full context
Read cognitive_agent.py:10559-10609                          BF-1065 guard shape in _build_crew_complement
grep -n "ontology" cognitive_agent.py                         (every hit; see section 11 A6)
grep -n "def ontology|def callsign_registry|self.callsign_registry =|self.ontology" runtime.py
  766 self.callsign_registry = CallsignRegistry(); 1265 self.ontology: ... = None; 3571 self.ontology = comm.ontology
grep -n "cache" cognitive/oracle_service.py                  only _ref_cache of OracleResult (:488, :943-964); no formatted-text cache
Read cognitive_agent.py:13449-13465                          decision cache off unless a real bool True
Read llm_client.py:3094-3100                                 MockLLMClient.call_count, .last_request
grep -n "CognitiveAgent" docs/development/architecture-baseline.yaml   424 key ...::CognitiveAgent, triggers [lines, methods]
tests/test_bf1065_...py:141-217                               _Oracle answers f"[records: {query_text}]"; _ShipRuntime; _RecordsQuery; _officer_with_records(score)
tests/test_bf1062_s2_...py:43-175                             proactive_think augmentation skills all-aug, sci-aug, eng-aug; _rig, _switch, _crew (_StandingRuntime), _Trust.scores
tests/test_bf1062_s4_...py:283-294                            _observation(): ward_room_notification from Pike
```

Revision 1, on `2d4fcbc65` (Grep tool, Read tool and Bash):

```
git rev-parse HEAD                                           2d4fcbc65f462e55b13ecd74eb0ea146be070c42
wc -l src/probos/cognitive/cognitive_agent.py                13557
grep -c -E "^    (async )?def " cognitive_agent.py            209
grep -n "^class CognitiveAgent" cognitive_agent.py           1221
grep -n "_push_delivery_is_current|_claim_dispatched_item"   1179, 1201 (module functions); 2370-2373, 2566-2567 (AD-839 handler)
grep -n (one hit each) cognitive_agent.py                     124 decision["_dm_tool_invocations"] = invocations; 127 def _accumulate_pass_failures;
                                                              3279 # Build department-grouped roster; 3947 BF-934 entry pop;
                                                              4031 # External chains get all augmentation skills; 6084 observation["_oracle_context"] = formatted;
                                                              6609 observation["_oracle_lookup_fired"] = False  # AD-696 (DLog #4)
grep -n "if _aug:" cognitive_agent.py                         4034 (external preload), 6708 (routed)
grep -n "_augmentation_skill_instructions" src/               cognitive_agent 4035, 4195 (presence check), 4198, 6650 (pop), 6709, 6774, 11571, 11773;
                                                              compose.py:377; reflect.py:108, 196, 278
grep -n "skill_instructions\b|_aug_skill\b" cognitive/        truth tests: compose.py:378 (if not), reflect.py:152, 234, 314 (if), cognitive_agent 11572, 11774 (if _aug_skill and ...)
grep -n "_frame_task_with_skill(" src/                        8780 def; 11575, 11776 (the two truth-gated framings)
Read cognitive_agent.py:8723-8778                             _load_augmentation_skills returns str on every path
grep -n "_CHAIN_ELIGIBLE_INTENTS" cognitive_agent.py          429-431 ward_room_notification, proactive_think, ...
Read cognitive_agent.py:3273-3339                             base reads: hasattr x2 + _rt.ontology + loop per member; registry hasattr + .all_callsigns()
Read sub_tasks/compose.py:580-598, 407-417                    composer_world_text copies context.items() minus one key; _build_user_prompt reads context.get(<named>)
grep -n "composer_world_text(" src/                           evaluate.py:477 only
grep -n "set_agent_context(" src/                             agent_working_memory.py:397 def only (no caller)
grep -n "_compute_cache_key|_CACHE_KEY_FIELDS" cognitive_agent.py   3960 key computed before the preload; 13481-13483 allowlisted fields
Read tests/test_ad632f_activation_triggers.py:297-329         :329 asserts absence after an ineligible intent (direct_message)
Read tests/test_bf922_fallback_gate.py:179-189                external chain with the load mocked to "": asserts the suppression only
grep -n "^class |async def decide|super().decide" src/probos  WebSearchAgent(_BundledMixin, CognitiveAgent) web_agents.py:591, decide :691 -> super :702;
                                                              web_agents.py:442 -> super :452; builder.py:2607 -> super :2613; ShellCommandAgent, RedTeamAgent,
                                                              FederationRecallAgent, CodeSearchAgent, FileSearchAgent, DirectoryListAgent, FileReaderAgent, HttpFetchAgent: BaseAgent
grep -n "CognitiveAgent" docs/development/architecture-baseline.yaml   424-428 triggers [lines, methods]
```

## 11. Absence Verified (2026-12-15)

| # | Claim | Run (pattern, paths) | Found | Why the pattern could have failed | Holds |
|---|---|---|---|---|---|
| A1 | no writer of `_augmentation_skill_instructions` outside `cognitive_agent.py` | Grep `_augmentation_skill_instructions` over the repo, excluding `cognitive_agent.py` | src: `reflect.py:108,196,278`, `compose.py:377` (all `context.get`); the rest are tests, prompts, docs | any literal writer or module constant holding the string contains this substring | yes (a key built at run time is not seen: probe P3) |
| A2 | `_oracle_context` has three writers | Grep `_oracle_context` over `src` | writes at `cognitive_agent.py:6045, 12285, 12318`; the rest are reads and one docstring | same as A1 | yes (P3) |
| A3 | no test presets the skill key into an observation passed to `decide` | Grep the key over `tests` | handler contexts (`test_ad632c:295,448`, `test_ad632d:244,265,513`, `test_ad632e:514`); asserts (`test_ad632f:312,329`, `test_bf1065:120,128,135`); a read (`test_bf1062_s2:198`) | every preset contains the literal | yes |
| A4 | the new names are unused | Grep `_oracle_lookup_write|_restore_oracle_context_before_lookup|bf1078|BF-1078` over the repo | `docs/development/open-ads-report.md:32` (next-BF column) only | the exact names | yes |
| A5 | no source scan pins `_compose_dm_instructions` or its log lines | Grep `_compose_dm_instructions` and `hasattr\(_rt|Cognitive agent context failed|Crew list building failed` over `tests` | direct calls in `test_communications_settings.py` only; no log-text pin | the method name and the exact log strings | yes |
| A6 | on the four paths, `:3242` is the only unguarded ontology read | Grep `ontology` in `cognitive_agent.py` | `:1863` in `try` (`:1859-1875`); `:2954`, `:2992` in procedure announcements (not on these paths); `:6559` in `try`; `:9697-9699` in `try`; `:10574` in `try` (BF-1065); `:11916-11919`, `:12065`, `:12658`, `:13056-13076` recall and episode paths (lifecycle, not `decide`); `:11643` reads `context_parts` | the attribute name; a read through another alias would be missed (none seen in the reads of `_skill_standing` and `action_accounting.record_declared`, which has no `ontology` hit) | yes |
| A7 | the property shape is injected-only | Grep `def ontology|def callsign_registry` in `runtime.py` | none; plain assignments at `:766`, `:1265`, `:3571` | a `@property` would carry `def ontology` | yes |
| A8 | no `getsource` scan of `decide` or the routed chain counts the lines this slice adds | Grep `getsource\(CognitiveAgent\.(decide|_decide_via_llm|_execute_chain_with_intent_routing|_maybe_dispatch_oracle_lookup|_compose_dm_instructions)` over `tests` | `test_ad643a:324,338,344,350` (substring finds), `test_ad666:957` (`_track_sensorium_budget` count), `test_bf1062_s2:337` (`find_triggered_skills` count), `test_bf1065:268` (`_skill_standing`, `rank`, `from_trust`), `test_bf688:125-126` (`CHAIN_PRIORITY_KEY`), `test_ad631:238` | the method names | yes: none of the counted names is added |

| A9 (Revision 1) | every test calling the real `CognitiveAgent.decide`, the routed chain or `_compose_dm_instructions` is in the focused command | Grep `[\w\]\)]+\.decide\(` (`-o`) over `tests/`: 335 calls, each receiver classified by its class (the file's imports and class lines, and `src` class bases); Grep `_execute_chain_with_intent_routing\(|_compose_dm_instructions\(` over `tests/` | `decide` on a `CognitiveAgent` or a subclass reaching its `decide`: 22 files and 2 node ids (5 files already in the first table of section 4: `test_ad632f`, `test_bf922_fallback_gate`, `test_bf934_s1`, `test_bf1062_s4`, `test_bf1065`; 17 files and the 2 node ids added in its second); routed chain or roster: 13 files, all in the first table; the rest: `BaseAgent` subclasses, stores, services, organs, gates, a source string (section 4) | a call through an alias of the bound method, `getattr(agent, "decide")`, a receiver whose class differs from the file's imports, or `decide` reached through `handle_intent` (out of scope: the broad gate runs those) | yes, by a regex and reading; P6 is the AST scan |
| A10 (Revision 1) | one `src/probos/cognitive` site copies a sub-task context whole | Grep `context\.items\(\)|context\.keys\(\)|context\.values\(\)|\*\*context|for \w+ in context\b|dict\(context\)|context\.copy\(\)` over `src/probos/cognitive` | `compose.py:597` (the copier); `sub_task.py:615` (the executor's own step filter); `agent_working_memory.py:399` (`set_agent_context`, no caller); `process_chains.py:163` and `swe_harness/agentic_loop.py:1605`, `:2720` (their own contexts, not an observation) | a copy under another name (`ctx`, `obs`) | yes for the name `context`; the original line 61 claim ("no handler iterates the context") was false and is corrected in section 4 |

AST scans by me: none (the bridge allows no Python other than `scripts/ad_ceiling.py`); P3 and P6 are the AST scans for the orchestrator.

## 12. Check again at build time (probes for the orchestrator)

- **P1** `python -P scripts/check_architecture_principles.py --check`: asserts no new finding, no COUNT or TRIGGER drift (expected: `CognitiveAgent` stays `[lines, methods]`). A failure means a category I did not foresee; report it, do not update the baseline.
- **P2** `python -P scripts/check_store_registry.py --check`: asserts nothing new (no store touched). A failure is unrelated to this slice or a tree difference.
- **P3** the AST scan of writers, following module constants (run before and after the build):

```
d:/ProbOS/.venv/Scripts/python.exe -I -c "import ast,pathlib;K={'_augmentation_skill_instructions','_oracle_context','_oracle_lookup_write'}
for p in pathlib.Path('src').rglob('*.py'):
 t=ast.parse(p.read_text(encoding='utf-8'));N={g.id for n in ast.walk(t) if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and n.value.value in K for g in n.targets if isinstance(g,ast.Name)}
 for n in ast.walk(t):
  k=n.slice if isinstance(n,ast.Subscript) and isinstance(n.ctx,ast.Store) else (n.args[0] if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ('pop','setdefault') and n.args else None)
  if k is not None and ((isinstance(k,ast.Constant) and k.value in K) or (isinstance(k,ast.Name) and k.id in N)): print(p,n.lineno,ast.unparse(n)[:90])"
```

  Asserts: at base, writers and pops only at `cognitive_agent.py` 3996, 4159, 6045, 6611, 6670, 6735, 12285, 12318. After the build: those (shifted) plus the `decide` pop, the helper's pops and assignment, and the lookup's pair write through `_ORACLE_LOOKUP_WRITE_KEY`. Any other file in the output is a writer this contract missed: stop. It cannot see `dict.update()` with a computed dict or a key built at run time.
- **P4** red-first: the new file against the base `src` (section 9, item 2). A red other than the named ones is a rig premise (section 5): stop.
- **P5** `git diff --stat` after the build: only the two files of section 6.
- **P6** (Revision 1) the AST scan of the test callers (A9):

```
d:/ProbOS/.venv/Scripts/python.exe -I -c "import ast,pathlib
for p in sorted(pathlib.Path('tests').rglob('*.py')):
 t=ast.parse(p.read_text(encoding='utf-8'))
 for n in ast.walk(t):
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ('decide','_execute_chain_with_intent_routing','_compose_dm_instructions'): print(p,n.lineno,ast.unparse(n.func.value)[:40])"
```

  Asserts: every printed file is in the focused command or in section 4's list of callers on another class, with that class. A file in neither is a consumer this contract missed: add it to the command, or name its receiver class in section 4.

## 13. Prior Art and Blind Spots

- A bug fix in ProbOS-specific plumbing (per-run state in a reused observation dict); no outside analogue worth a search, so no external review and no `reference-projects.md` row examined. Internal precedent adopted: BF-934 (`decide` entry and routed entry both reset `_intended_actions`), BF-1062 and BF-1065 (the routed chain pops its per-run keys), AD-1270 (`_refresh_boot_camp_relaxation`: "a reused observation carries an old answer"), BF-1065's guard shape for the crew complement.
- **Blind spots named.** (1) The recall preload never clears `_oracle_context` (F1). (2) `_augmentation_skills_used` is an agent attribute, not an observation key; after this change the single call reloads, so it is fresh on that path too (T5 asserts it). (3) A subclass `decide` that sets either key before `super().decide` would lose it: none does (A1, A2). (4) Identity is safe because `OracleService` caches `OracleResult` objects, not formatted text (section 10), and the lookup stores one local object in both places.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 5 slice 1: the DM roster guard, and the skill text and Oracle context of a reused observation (Refs #2143)` (this file).
2. `#2143: the DM roster reads the ontology inside its guard, and a reused observation keeps no earlier skill text or Oracle answer (Refs #2143)` (`src/probos/cognitive/cognitive_agent.py`, `tests/test_bf1078_reused_observation_context.py`).
3. `#2143: the tracker entries of wave 5 slice 1 (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1078 (2026-12-15), #2143 K1, K2 and K10 -- the DM roster reads the ontology inside its guard, and a reused observation carries no earlier run's skill text or Oracle answer.**
- **Cause.** Three injected-only gaps in `cognitive_agent.py`. K1: `_compose_dm_instructions` tested `hasattr(_rt, 'ontology')` outside its `try`, so a runtime whose `ontology` property raised failed the Ward Room and proactive single calls and both chains. K2: the single call loads augmentation skills only while `_augmentation_skill_instructions` is absent, so a dict decided on again kept an earlier run's skill text after the Captain switched a skill Off. K10: the routed chain's Oracle lookup writes `_oracle_context` only when it succeeds, so a second run whose lookup was refused (a rank that fell) still handed the first run's records to ANALYZE and COMPOSE.
- **Change.** The roster reads the registry and the ontology once each, inside a guard: an unreadable ontology costs the department grouping, an unreadable registry costs the roster. `decide` drops the skill text at entry, beside the BF-934 rule, so whatever it loads below is this run's; the external chain's preload writes the text even when it loads nothing, so the chain's fallback does not load a second time. The lookup records the text it wrote and the value it replaced; at the next `decide` and at the routed chain's entry, a key still holding the lookup's own text gets the replaced value back, and a context written since (a fresh recall preload) is kept. Contract `prompts/bf-1078-compose-dm-ontology-guard-skill-key-and-oracle-context-reset.md`.
- **Scope.** Production builds a new observation per intent, so K2 and K10 reach only callers that pass one dict to `decide` twice; K1 needs a runtime property that raises. The second skill load after an external chain's empty preload was a cost on any observation, never a change of text (both loads return the same empty text). No prompt text, event, config field or store changes.
- **Recorded, not done.** The recall preload writes `_oracle_context` only on a non-empty answer and never clears it, so a caller that runs recall again on a reused observation keeps the earlier answer.
- Tests `tests/test_bf1078_reused_observation_context.py` (13 functions, 15 cases, new).
```

DECISIONS.md entry:
```
### BF-1078 -- per-run observation keys: the skill text goes at decide entry, the Oracle lookup restores what it replaced (2026-12-15, #2143 K2 and K10)
- **The rule.** `decide` starts each run without `_augmentation_skill_instructions` (beside `_intended_actions`, BF-934), so the single call, the external chain and the routed chain each load this run's skills and a chain's fallback reuses its own load. The external chain's preload writes the key even when it loads nothing: the key's presence means this run loaded, and every reader tests the text, so an empty value renders nothing. AD-696's Oracle lookup keeps the pair it wrote (its text, the value it replaced) under a private key; the next `decide` and the routed chain's entry hand the replaced value back while `_oracle_context` still holds the lookup's own text (the same object), and keep any context written since.
- **Why.** Both keys have two writers in one run: the skill text comes from a chain's load and is reused by the fallback; the Oracle context comes from the recall preload before `decide` and from the lookup inside it. Dropping either key at entry would lose this run's preload or the fallback's reuse; telling the lookup's own write apart keeps both, and no reader changes.
- **Rejected.** Always reloading in the single call (a second load per turn, and the routed chain's targeted skills replaced by the full list on fallback); a separate marker key for an empty load (one more key every sub-task context carries); a separate key for the lookup's answer (five readers in three files change); dropping `_oracle_context` at the routed entry (loses this run's recall preload); comparing text by equality (an identical fresh preload would be taken for the lookup's).
- **The Captain can overrule.** Nothing here is visible on the live vessel, where each intent gets a new observation; the Architect decided it inside the delegated envelope.
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, carry no angle-bracket placeholder, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 5 slice 1: the DM roster guard and a reused observation's per-run keys` (no `BF-` token). Body: `Refs #2143`, the observation keys and their readers (section 4), what it proves (section 7), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed; for the tracking issue of comment 7727581141)

- **F1 (P4, injected-only).** `_recall_relevant_memories` writes `_oracle_context` only on a non-empty answer (`:12284`, `:12317`) and never clears it, so a caller that reruns recall on a reused observation after the tier fell keeps the earlier ORACLE answer. Production runs recall once per new observation (`:3155`, `:7846`). Trigger: the next change to the recall preload.
- **F2 (P4).** `tests/test_ward_room_dms.py:279-296` rebuilds the flat-list string itself and tests no source; replace with a call of `_compose_dm_instructions` when that file is next touched.
- **F3 (P4).** The Ward Room single call (`:4313`) and the external chain (`:6366`) with a raising ontology are covered by T1 at the function, not driven end to end; add if either call site changes.

## 16. Revision 1 (2026-12-15, after review round 1)

**Review round 1** (gpt-6.1-sol, by execution on base `2d4fcbc65` and the candidate `92c4e177c`; slice commits `503acae8b`, `5d0ead716`, `31ef60518`): NOT READY on three P3 findings and one mutant. (The review's F1-F3 are not section 15's follow-ups F1-F3; below they are "review F1" to "review F3".)

| Finding | Decision | Changed |
|---|---|---|
| Review F1 (P3, injected-only, a regression): with P-CA-3's entry pop, an external chain whose preload loads nothing leaves the key absent and the fallback loads again (`[0, 0]`). | The preload writes its text under the same key even when empty (P-CA-6). Options (b) a marker key and (c) the fallback recording its attempt are rejected in section 2. Read differently: the reviewer's base `[0]` holds on a reused observation only. On a fresh observation the base also loads twice (empty preload `:4033-4035`, then `:4195-4198`), so the double load is older than this slice and the repair removes it on both paths; T12 `fresh` is red at the base. | Header; sections 2 (K2 bullet, two rejected designs), 3 (new row), 4 (skill-key row), 5 (T12, counts, candidate column), 6 (P-CA-6; T12; module docstring), 7 (M13; what it proves), 8, 9, 10, 14 (PROGRESS, DECISIONS) |
| Review F2 (P3, the record): the focused inventory missed callers of the real `decide`; line 61's "no handler iterates the context" was false. | Enumerated every test calling `decide` on a `CognitiveAgent` or a subclass reaching it, the routed chain and `_compose_dm_instructions` (A9; P6 is the AST scan for the orchestrator); added 17 files and 2 node ids; documented `compose.py:597` (`composer_world_text`, via `evaluate.py:477`): it copies the context and renders only named keys, so the new pair is carried and not rendered (A10). | Sections 2 (K10 bullet), 4 (key table; second consumer table; callers on other classes), 9 (focused command: 38 files and 3 node ids, 41 entries), 11 (A9, A10), 12 (P6) |
| Review F3 (P3, the record): spans from the drafting base; no Revision heading. | Base set to `2d4fcbc65`; spans `:1221-13557` (12,337 lines, 209 methods) at the base, `:1249-13613` (12,365, 209) as reviewed, `:1249-13616` (12,368, 209) after this revision (P-CA-6 +3, counted from its SEARCH 5 and REPLACE 8 lines, no `def`); triggers `[lines, methods]` unchanged. This section is the Revision heading. (Superseded by Revision 2: the spans of this row were one line off and the base has moved; the current ones are in section 9, item 6.) | Header (base, line map, wave 4 anchors); sections 7 (campaign base), 9 (items 1, 2, 4, 6), 10 |
| Recorded mutant (P3, injected-only): the loop rereading `_rt.ontology` is not equivalent (3 reads for 1, same text). | `_RosterRuntime` counts each property read and returns one object; T13 asserts one read each; the mutant is M14 with T13 its killer. "Equivalent: none known"; 14 to kill. | Sections 5 (T13), 6 (`_RosterRuntime`, T13), 7 (M14, totals) |

**Counts now.** New file: 13 functions, 15 cases. Red-first on the base `src`: 10 red, 5 green. On the candidate as reviewed: T12 `fresh` and `reused` red, 13 green. On the repair: 15 green. Mutants: 14 to kill, none equivalent. Focused command: 41 entries.

**Unchanged:** P-CA-1 to P-CA-5, T1 to T11 (only their shared `_RosterRuntime` now counts reads and returns one object per attribute; their assertions are as reviewed), the commits' subjects and section 13. The base anchors closest to wave 4 slice C's next revision are P-CA-1 and P-CA-2 (header).

**Measured results pending.** Red-first on the three trees, the mutation campaign of record and the focused command are not run here (no test run under this call); the orchestrator adds them after the build as a later revision.

**The next review (round 2) re-checks:** review F1 in both directions (T12 red on the candidate as reviewed, `[0, 0]`; green on the repair, `[0]`; `fresh` red and `reused` green on the base, as section 5 states) and an external chain whose preload loads text still loads once (T6); that `""` under the key renders nothing on every reader (section 4); M13 and M14 killed; the focused command's 41 entries against P6's output; the spans after the build (12,368 lines, 209 methods; superseded by Revision 2: 12,353 lines, 209 methods on `2c8c44492`).

## Revision 2 (2026-12-15, by the orchestrator, after review round 2 (NOT READY on two P3 findings of the record): the base moves, the record is corrected and the build results are measured; no code, test or design change)

1. **Review round 2, F1 (P3, the record): the base and the spans were wrong.** The header, section 9 item 6 and Revision 1's rows named `2d4fcbc65` and spans that the reviewer measured as one line off (`:1240-13575`, 12,336 lines on `e67ddf06a`; `:1268-13634`, 12,367 for the candidate on it). Wave 4's slice C (BF-1077) has since left the stack at its round-three brake (comment 7731736552 on #2143), so the base is now `2c8c44492ecabe7346bb760dcbaf230c4fc62127` (main `798d32bf` plus wave 3 plus slices A and B of wave 4), and the record is moved to it: the header (the base, and a line map: on this base the file differs from the drafting base's in two places only, the first slice C's module function and the handler's claim call), the paragraph about slice C, section 7's campaign sentence, section 9 items 1 and 6 (spans measured on `2c8c44492`, by AST and by `wc -l` and `grep -c`: base `:1179-13500`, 12,322 lines, 209 direct methods; candidate `:1207-13559`, 12,353 lines, 209 methods, the file 13,500 and 13,559 lines), and Revision 1's two rows that gave the older numbers, which are marked superseded.
2. **F2 (P3, the record): the prompt commit's message said the prompt carries the measured results while they were pending.** They are measured now (below), and the message says the prompt carries them as revisions.
3. **The oracle** applies section 6 to `2c8c44492` as 7 edits in 2 files, one of them the new test file; every SEARCH occurs once (no BF-1078 block reaches the region slice C had changed).
4. **Red-first** (the new file on the base `src`): 10 failed, 5 passed of 15. The ten failing cases are exactly the ones section 5 names (T1, T2, T3, T4, T5, T7, T8, T11, T12 `fresh`, T13); the five that pass are the guards (T6, T9 twice, T10, T12 `reused`). All 15 pass at the head.
5. **The campaign** (control: 100 cases over the five files of the test set, 0 failed): all 14 mutants are killed and every named killer failed. Cases failed per mutant: M1 3, M2 3, M3 1, M4 1, M5 3, M6 2, M7 1, M8 3, M9 2, M10 1, M11 4, M12 1, M13 2, M14 1.
6. **The focused command** (41 entries: 38 files and 3 quoted node ids, last, run as one command) passes at `-n 0`: 1152 passed in 143 s.
7. **Size.** `src` +68 -9 in one file (`cognitive_agent.py`; the file grows by 59 lines: +28 before the class, +31 inside it); tests +378 in the new file. The architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`.

**The next review (round 3, a delta review) re-checks:** that the code and test files of the stack equal the oracle's emit on `2c8c44492` and that the change commit is patch-identical to round 2's; the header base and line map against `git diff -U0 a5d62fd2 2c8c44492` (two hunks), the spans above by AST, and Revision 1's rows now marked superseded; the numbers of items 3 to 7 against the lab logs; and that the three commit messages say what the stack holds.
