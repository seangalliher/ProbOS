# BF-1047 (#2106), slice 2a: working memory is saved at the start of a stop and again near its end

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24, v2 after review round 1
**Status:** Draft v2, for review round 2. Slice 2a of #2106. The issue stays with slice 2b after the merge.
**Base:** main `267615180b7c8453f1fd5d7f60e1e95f242c7aa5`. Every SEARCH block is meant to match exactly once on that main and also after the candidates in flight (the vision batch, AD-1390 S0/S1, the call-greeting slice): none of them touches `startup/shutdown.py` or the two edited test files. Blocks anchor on text; line numbers are a reading aid.
**Number:** BF-1047 is the number of #2106. No new number is allocated and no new issue is made.
**Kind:** one slice, three commits (C0 contract, C1 the change with its tests, C2 trackers).
**Dependencies:** none in code.
**Size:** one product file, one new test file (7 functions, 8 nodes), two edited pins, two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Names in code (`pytest.fixture`, `tests.fixtures`, `close_to_new_dispatches`) are not prose. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

---

## 1. Problem and reach

`shutdown()` writes the crew's working memory once, at `startup/shutdown.py:2162-2181`, after Phase 1 and nearly all of Phase 2. A stop that ends before that line saves nothing, and the next boot restores an older session as if it were the last one.

| Stop (live log, local time) | Where it stood when it ended | Freeze |
|---|---|---|
| 12-18 13:38 | Phase 2, after `ElasticTeamStore stopped` | lost |
| 12-18 15:12, the tab shut | Phase 1, inside `dream_scheduler.stop_gracefully` (inferred: no line between BF-602 and the 10 s bound) | lost |
| 12-24 13:17, the Bridge | ran to its end in 50 s | saved |

Both boots after the lost stops restored the state of 12-01. The issue counts ten lost stops of 22 before that.

**Why no other place or bound is enough.** The stalls sit in two phases. A dream may take 30 s to stop, and the cognitive queues stop one after another, each up to 10 s plus 5 s. The console and server paths end a stop after 10 s (`__main__.py:868`, `:1151`).

**Reach:** every stop of the vessel that does not run to its end. This slice covers those that end after the early write.

**Where the early write stands.** After the existing preamble (the session record, the crew orchestrator's stop, the long-run settle of at most 2 s, and the `stopping` event row) and before the Ward Room post, the grace waits and Phase 1. "The start of the stop" means that place in this contract and in the log line.

**What this does not promise:** a stop that is cut short before that place is not covered: it saves nothing, as today. A stop cut short after it still loses what changed after the early write: at most the rest of the 10 s on the bounded paths, longer on a Bridge stop that something else ends. A crash, a hard kill or a power loss with no stop at all saves nothing, as today.

## 1a. Review round 1 (NOT READY)

All nine properties of section 8 were verified for an early write that was committed. Two findings; neither changes a code line or a test.

| Finding | Decision | Changed |
|---|---|---|
| F2 (P3, ordinary reach, new prose): the text said that the early write comes before every wait and before anything that can hold the stop. The crew orchestrator's stop (`:1130`), the long-run settle (`:1135`) and the event row (`:1150`) are awaited before it. | Repaired in the prose. D2 keeps its place; an earlier place was ranked and is worse (section 2, "The place of the early call"). | Sections 1, 2, 4, 8, 14 and 16; Q-1 (docstring), Q-2 (comment), Q-K1, Q-K2, section 10 |
| F1 (P2, injected only, on the base too): `save_all` returns without a word when the store has no connection, and startup keeps the store object after its start failed. A stop can then log `Saved` and `Froze` and write nothing. | Not repaired here: it is no regression and has no live case. The claim of section 4 now names its condition. The defect is recorded with its reach and its smallest repair for a comment on #2106. | Sections 4, 8, 11, 12, 14 and 15 |

## 2. Decisions

D1 to D3, D5, and that a rollback writes nothing, were decided on 2026-12-24 (recorded on #2106). The rest is settled here.

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Early, late or both? | Both. The early write covers a stop that is cut short after it; the late one keeps what the last turns added on a normal stop. `INSERT OR REPLACE` keyed by `agent_id` (`working_memory_store.py:22-26`, `:85`) makes the second write a plain replacement. |
| D2 | Where is the early call? | Directly after the `stopping` event row (`:1149-1152`) and before the Ward Room post (`:1154`), the grace waits and Phase 1. Two earlier places are ranked below. |
| D3 | How is it shared? | One module helper, `_freeze_working_memory(runtime, *, rollback, early)`, holds today's block. |
| D4 | How does it know about a rollback? | `shutdown()` passes its own `rollback` parameter. One guard in the helper covers both calls, so the two cannot drift apart. |
| D5 | A timeout around the early write? | None. `save_all` rolls back on `Exception`, not on `CancelledError` (`:90-92`). A timeout would cancel it in mid-transaction, and the late write would then fail at `BEGIN IMMEDIATE` on the same connection. |
| D6 | A failing early write? | Logged as a WARNING and passed over; the late write runs as before. A cancellation is no `Exception` and still ends the stop. |
| D7 | A `steps(...)` label? | No. An INFO line is enough, `_ALL_STEPS` in `tests/test_issue1419_failed_start_rollback.py` stays as it is, and today's freeze has no label either. |
| D8 | What does the early line say? | `Saved`, not `Froze` (section 4). The issue's acceptance counts `Froze` lines against stop records, so that count keeps its meaning. |

**Heavier designs rejected:**
- A periodic save while the vessel runs: covers a crash too, but it is a new loop with its own stop, and the issue is about stops. Considered, not taken here.
- A larger bound: slower stops, still cut by a long dream or by Windows.
- Refusing an old snapshot at boot: throws away the only copy.
- Saving each member in a transaction of its own: today one member whose state cannot be written fails the whole write. The late write behaves the same on the base, no live line shows it, and it is not this defect.

### The place of the early call, ranked

1. **After the `stopping` row (D2, kept).** The started guard (`:1137`) has passed, the crew orchestrator's own work has ended and the long runs have had their 2 s. Both stops of 12-18 ended after this place, in Phase 1 and in Phase 2.
2. **Between the stop line (`:1147`) and the `stopping` row.** Sound, but it gains only the wait for one event row. Not worth moving a reviewed anchor.
3. **Before `crew_stop()` (`:1128`).** It would also cover a stop held in the crew orchestrator's stop. Worse on balance:
   - It stands ahead of the started guard. A stop of a boot that has not finished would replace the last session's rows with memory that was not restored yet: the restore (`finalize.py:6831`) runs after `_started` is set (`:6784`), and an empty member is written too. It would need a second copy of that guard.
   - It reads the states while the crew orchestrator still runs and before the long runs settle, so a stop cut short right after it misses what they add.
   - The `Saved` line would come before the `ProbOS shutting down...` line, which the live check and T3 use as the start.
   - No live stop is known to have been held there. The log cannot rule one out: such a stop would leave no stop line.

### The early call: what it waits for, and what it can miss

- **Before it**, only what already ran on the base: the synchronous gates and the session record, the crew orchestrator's stop, the long-run settle (up to 2 s, only with a run in flight) and the event row. The crew orchestrator's stop has no bound of its own: it waits for its cancelled tasks to end and holds a cancellation back until they have (`crew_orchestrator.py:612-636`, `:680-685`). A stop that is held or cut there never reaches the early write.
- **`to_dict()` has no `await`** (`agent_working_memory.py:946-1023`; the file has none at all). The states of all members are taken in one uninterrupted pass of the event loop. A few nested values (an entry's `metadata`, an engagement's `state`) are live references, and the store writes one member at a time, so such a value can be a moment newer than its neighbours. The late write replaces it.
- **It runs before `_stop_working_memory_cognition`** (`:1854`) and before the turns end. It misses what the finishing turns, the last consolidation and one last cognition cycle add. The late write has all of it.
- **Cost.** 16 members (live log). In the stop of 12-24 the late write shares its logged second with the 16 lines around it, so it took at most about a second. The size of the rows was not measured.

### Who reads the result

| Reader | With two writes |
|---|---|
| The boot restore (`finalize.py:6831-6869`) | Reads one row per member, as before; the row is from the last write that was committed. |
| The 24 h stale rule | Reads each entry's own time in vessel-active time, not the row's. Unchanged. |
| The row's `updated` column | No reader (section 15). |
| The stasis record of #2068 | Unchanged: the clean mark is still written after the late freeze (`:2183-2192`), so a stop cut short reads unclean, now with fresher memory. Its sentence that the memory "may be older than the previous session" stays true. |
| `shutdown_status.json` (AD-820) | Unchanged. Phase 1's clock starts after the early write. |
| Counters of `AD-573` log lines in `src`, `scripts`, `ui/src` | None. In `tests`, one pin (Q-6) and one comment. |
| `perception_wm.db` (AD-742f) | Another store with the same class name. Not touched. |

## 3. Operation order and commits

1. **C0:** this file only. Subject: `Build prompt: working memory is saved at the start of a stop and again near its end (#2106)`
2. **C1:** Q-1 to Q-6. Apply Q-4 to Q-6 alone first and run the red-before:
   - `tests/test_bf1047_s2a_working_memory_saved_twice.py`: **6 failed, 2 passed**.
   - The two edited pins: **2 failed**.

   Then Q-1 to Q-3. Subject: `Save working memory at the start of a stop as well as near its end (#2106)`
3. **C2:** Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `Trackers: working memory is saved at both ends of a stop (#2106)`

Each commit body ends with `Refs #2106.` and the Co-authored-by trailer. `git diff --check` before each commit. Stop on any unexpected file with more than 200 deletions. Stage files by name, never `git add -A`.

**The Builder may not:** change any file not named above, change an existing test other than the two pins, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than the above; a mutant whose red count differs from its cell; a focused test that is red after C1; another existing test that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and the live check

No Captain condition is met: no setting, default, prompt text, permission, stored format or retention changes, no control is weakened and no dependency is added. The bound and the Ctrl+C case stay with slice 2b.

**Actions only the Captain can do:**

1. **Until this build runs:** stop the vessel through the Bridge once and wait until the process ends (50 s on 12-24). Do not press it again and do not shut the terminal tab. The stop that loads this build still runs the old code: `routers/system.py:28` imports the shutdown module at boot.
2. Restart and let the crew work a few minutes.
3. Shut the terminal tab.
4. In `%LOCALAPPDATA%\ProbOS\data\logs\probos.log`, look for the first line below, within about 1 s of the stop line:

```text
ProbOS shutting down...
AD-573: Saved working memory of 16 agents at the start of the stop
```

5. If the stop runs to its freeze, this line follows as well. If the 10 s bound ends it, the line is missing and a `BF-1047: the 10 s bound ended runtime.stop()` line stands there instead. Both are right for this slice:

```text
AD-573: Froze working memory for 16 agents
```

6. Boot again and expect `AD-573: Restored working memory for 16 agents`. That line alone proves nothing: it also came on 12-18 and 12-24 with rows of 12-01. The proof is the `Saved` line of the stop before it. It is written after the store's write has returned, and **that means rows on disk only when the store had started**. To tell: the log of the session that was stopped (its boot, step 2) must hold no line `AD-573: WorkingMemoryStore failed to start:`. With such a line, neither `Saved` nor `Froze` proves anything; report it on #2106 (section 12). The live logs hold no such line today. To see it in practice, ask a crew member about something from those few minutes.

**A failed early write** reads `AD-573: Working memory save at the start of the stop failed: <error>`. Report it on #2106.

**No `ProbOS shutting down...` line at all** after a stop means that it ended ahead of the early write: in the preamble, or before the vessel's stop began. This slice does not cover that; report it on #2106 too.

**He cannot check** on this slice that the next boot's `Stop:` line reads clean. A tab that is shut may still give an unclean stop; that is slice 2b.

## 5. Tests

One new file; two existing pins edited. The real `shutdown()` runs on `BareRuntime` with a real `WorkingMemoryStore` in `tmp_path`, which already holds a row of the previous session. No assertion compares a measured time with a threshold.

`tests/test_bf1047_s2a_working_memory_saved_twice.py` (C1), 7 functions, 8 nodes: on the base **6 failed, 2 passed**.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_stop_cut_short_in_a_held_step_keeps_this_sessions_working_memory` | 2 | red 2 | The stop is held in the dream scheduler's stop, or in a cognitive queue's, and cancelled there. The store, read again, has this session's entry for the crew member and nothing for the other agent. Only the early line was written. |
| T2 | `test_a_normal_stop_saves_before_the_all_hands_post_and_keeps_what_came_after_it` | 1 | red 1 | At the post the first write is already on disk. An entry added then is in the final row. |
| T3 | `test_each_stop_writes_one_freeze_line_after_its_early_line` | 1 | red 1 | The order of the four log lines, and exactly one `Froze` line. |
| T4 | `test_a_rollback_writes_no_working_memory` | 1 | green | The previous row stays and no `AD-573` line is written. |
| T5 | `test_a_first_save_that_fails_stops_neither_the_teardown_nor_the_freeze` | 1 | red 1 | A state that cannot be turned into JSON makes the real store roll back. The WARNING is written, the late write works on the same connection and the teardown ends. |
| T6 | `test_a_slow_first_save_is_waited_for` | 1 | red 1 | The first write is held while the event loop's clock moves a day ahead, so any timeout would fire. None does; the write then completes before the post. |
| T7 | `test_a_cancellation_during_the_first_save_ends_the_stop` | 1 | green | A cancellation is not swallowed and the previous row stays. |

**How the red counts follow from the code.** On the base the only write is the late one. T1's stop never reaches it, so the row still holds the previous session. T2 sees the previous row at the post. T3 finds no early line. T5 repairs the entry at the post, before the base's only write, so no WARNING comes. T6's held write is the late one, so the post has already happened. T4 is the base's behaviour. In T7 the held write is the late one, and its cancellation passes `except Exception` too.

**Why this is deterministic on a loaded host.** A held step sets an event and then waits for ever. The test waits until that event is set or the stop has ended, whichever comes first, reads no clock, and cancels the stop task, as `asyncio.wait_for` does at the 10 s bound. T6 needs only turns of the loop: with the clock a day ahead, a timer of any shorter length is due in the next turn. The suite's own 180 s limit is the only clock left.

**Existing pins edited:**

| Block | Test | Why it changes |
|---|---|---|
| Q-5 | `tests/test_ad1270_working_memory_cognition.py::test_shutdown_stops_the_cycle_before_working_memory_is_frozen` | Counts `save_all` calls inside `shutdown()`; the call moved into the helper. It now pins two helper calls with the cycle's stop between them. |
| Q-6 | `tests/test_bf1041_unclean_stop.py::test_shutdown_stops_the_vessel_clock_after_the_working_memory_freeze_and_before_the_pools` | Looks for the freeze message inside `shutdown()`; it now looks for the late helper call. |

## 6. Mutation table

Each Old text is on one line and occurs exactly once in its file after the commit.

One command for every row: `PY -m pytest tests/test_bf1047_s2a_working_memory_saved_twice.py -q -n 0`. (The two edited pins are not in this command. Q-5 would also be red for M1 and M2, and Q-6 for M2.)

**In `src/probos/startup/shutdown.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 no early write | `await _freeze_working_memory(runtime, rollback=rollback, early=True)` | `pass` | T1 2, T2, T3, T5, T6: 6 |
| M2 no late write | `await _freeze_working_memory(runtime, rollback=rollback, early=False)` | `pass` | T2, T3, T5, T6: 4 |
| M3 the early write comes after the Ward Room post | `await _freeze_working_memory(runtime, rollback=rollback, early=True)` | `await (runtime.ward_room.create_thread() if runtime.ward_room else asyncio.sleep(0)); await _freeze_working_memory(runtime, rollback=rollback, early=True)` | T2, T5, T6: 3 |
| M4 the early write comes after the dream scheduler's stop | `await _freeze_working_memory(runtime, rollback=rollback, early=True)` | `await (runtime.dream_scheduler.stop_gracefully(timeout=1.0) if runtime.dream_scheduler else asyncio.sleep(0)); await _freeze_working_memory(runtime, rollback=rollback, early=True)` | T1 dream-drain: 1 |
| M5 a rollback writes | `if rollback or not getattr(runtime, "working_memory_store", None):` | `if not getattr(runtime, "working_memory_store", None):` | T4: 1 |
| M6 a failing write ends the stop | `logger.warning(failed, exc)` | `raise` | T5: 1 |
| M7 the write has a timeout | `await runtime.working_memory_store.save_all(states)` | `await asyncio.wait_for(runtime.working_memory_store.save_all(states), timeout=60.0)` | T6: 1 |
| M8 a cancellation is swallowed | `except Exception as exc:  # a cancellation is no Exception: it ends the stop` | `except BaseException as exc:` | T7: 1 |
| M9 the early line counts as a freeze | `done = "AD-573: Saved working memory of %d agents at the start of the stop"` | `done = "AD-573: Froze working memory for %d agents"` | T1 2, T2, T3: 4 |
| N1 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 control | `_LAST_RESORT_SECONDS: float = 5.0` | `_LAST_RESORT_SECONDS: float = 5.0  # control` | 0 |

Why some cells read as they do:
- **M1 leaves T7 green**: the late write is then the held one, and its cancellation ends the stop in the same way.
- **M2 leaves T1 green**: a stop cut short never reaches the late write.
- **M3 and M4 stand for a move in one line**: they put the step in front of the early call. The post then happens twice in M3; T2 and T6 count posts, and T5's entry is repaired before the first write. T1, T3, T4 and T7 have no Ward Room.
- **M9 leaves T5 and T6 green**: T5's early write fails, and T6 checks lines only while the write is held.

## 7. Focused commands

**F0, on the staged C1 tree** (`PY -m pytest <files> -q -n 0`):
- `tests/test_bf1047_s2a_working_memory_saved_twice.py tests/test_ad1270_working_memory_cognition.py tests/test_bf1041_unclean_stop.py tests/test_bf1047_shutdown_freeze.py tests/test_issue1419_failed_start_rollback.py`

**F1, on the staged C1 tree**, the groups below, one line at a time. A name `x` stands for `tests/test_x.py`.

Groups 01 to 12 name `startup/shutdown.py` or import it: its text, its AST and its behaviour. Groups 13 to 16 are the store, the working memory and the boot side, and real boots with a stop. Groups 17 to 36 scan the whole package, or the whole test tree, by glob.

```text
01: bf207_shutdown_episodic_integrity bf296_shutdown_phase_ordering bf598_shutdown_idempotency bf602_ward_room_shutdown_quiesce bf663_confab_probe_shutdown
02: ad1270f_shutdown_grace ad1278_audit_durability ad654a_async_dispatch ad654d_internal_emitters ad722b_5a_federation_telemetry_relay
03: ad738g_s2_kokoro_prewarm ad959_shutdown_light_consolidation bf918_attachment_io bf918_tts_latency bf781_isolation_claims
04: ad1195_eventlog_pair_freeze ad1195_durable_event_seam ad1240_workspace_result_lifecycle ad1246_long_run_promotion bf1017_alert_persistence
05: issue1417_run_python_child_ownership issue1452_stop_leftovers bf932_d2_loop_stall_sampler bf291_shutdown_field_absence ad820_shutdown_integrity
06: ad824_shutdown_hygiene ad825_drain_shutdown ad828_startup_incomplete ad1127_crew_session_lifecycle_recovery ad1131_crew_session_delivery_metrics
07: ad1198_fork_resolution ad1198_identity_continuity ad1213_delegated_approvals ad1214_decision_pre_clearance ad1228_standing_interests
08: ad1286_wiring ad1326_procedure_ledger ad1337_executor_seam ad1346_admission_service ad1346_identity_service_boot
09: ad1378_s0_synth_tool ad1378_s1_e2e ad1378_s1_hearing_tool ad1378_s2_e2e ad1378_s2_wiring
10: ad1378_s2b_nature ad1378_s2b_skill cognitive_skill_596b ad1343_stop_crossing bf297_rebuilt_clean
11: ad1343_seam_registry ad1343_stop_seam_inventory ad1270b_seam_contracts ad1270b_architecture_fitness layer_boundaries
12: ad1346_admission_file_write_census ad1346_admission_store_census ad1346_admission_store_family_census ad1346_admission_store_writes ad1346_admission_effect_census
13: working_memory_store bf127_crew_only_wm_persistence agent_working_memory ad1427_s1_held_conflicts ad1427_s2b2_hold_and_list_actions
14: ad1375_s1a_conclusions_and_census ad1375_s1c_metabolism ad742f_wm_persistence bf1033_stasis_record_one_instant bf1018_vessel_clock
15: bf1018_s2_record_a_past_stasis bf989_guided_reminiscence_recall restart_announcements ad1346_admission_service_boot ad1270a_startup_receipts
16: runtime experience_panels bf1002_full_dream_complete_event bf919_archive_isolation bf906_crew_enrollment_boot
17: ad1346_admission_egress_census ad1346_admission_egress_sinks ad1346_admission_build_test_sink ad1346_admission_subprocess_plumbing ad1346_admission_ticket_issue
18: ad1346_admission_ticket_sinks ad1346_admission_ticket_offers ad1346_admission_tickets ad1346_admission_shadow_recorder ad1346_identity_service
19: ad1135_provider_setup ad1137_doctor ad1156_plan_mode_learning ad1156_plan_mode_scope ad1180_agentic_disposition
20: ad1234_captain_card_contract ad1248_slice_b ad1248_slice_c_one_shape ad1256_store_registry ad1265_backup_coverage
21: ad1270_night_orders_recall ad1270_boot_camp_tracker_retired ad1270e2g_crew_models ad1270f_codebase_index_memo ad1270f_phantom_helper_memo
22: ad1271_scaffolding_is_not_work ad1287_slot_qualification ad1288_s1_commission_chain ad1299_s1b_repair_evidence_store ad1299_s2a_approval_chain
23: ad1302_s1_claim_currency ad1320_agentic_budget_awareness ad1326_procedure_challenger ad1328_s1_policy_evaluation ad1328_s2a_startup_and_doctor
24: ad1337_per_run ad1337_reflect_route ad1337_render_seam ad1337_secret_masking ad1344_constitution_write_refusal
25: ad1340_s1_erasure ad1340_s2b_restore_route ad1341_s1_promotion ad1341_s1_reset_and_erase ad1341_s2_inherited_label
26: ad1341_s3_erasure_cascade ad1341_s3_veto_store ad1341_s4_exit_note_erasure ad1341_s5_continuous_promotion ad1341_s6_clean_slate
27: ad1341_s6_records_snapshot ad1355_birth_chamber_removed ad1360_s2b_direct_producer_guard ad1374_s2b_session_trace ad1378_s0_turn_provenance
28: ad1378_s1_boundaries ad1378_s2_boundaries ad1378_s2_lesson_service ad1427_s2b3_episode_citations ad1428_s2_credit_census
29: ad1433_eventtype_declarations ad620_clearance_model ad680_public_runtime_api ad722_avatar_telemetry ad738g_kokoro_voice
30: ad742a_vision_fast_tier ad747_conversation_config bf1030_process_timing_marker bf1073_challenge_tag_and_backlinks bf791_bf792_bypass_egress
31: bf810_811_consumers bf875_mcp_inbound_auth bf877_unapproved_design_is_refused bf892_spawn_env_guard bf908_crew_scope_token
32: bf925_guard_names bf927_boot_claims bf938_episode_source_guard bf941_cold_start_detector bf949_notebook_reader_identity
33: bf984_recall_gate_coverage bf987_drain_prunes_finished_tasks events phantom_api_precheck_kwargs bf926_config_readers
34: bf906_acm_commissioning codebase_index bf880_codebase_index_test_discovery bf_codebase_index_config_models ad833_grounding_gate
35: ad1270e2e_operations_models ad1270e2f_knowledge_models ad1270e2h_emergence_models ad1270e2i_agentic_models medical_team
36: ad1270f_impact_selector ad1270f_duration_scheduler ci_shards ad1391_map_capture run_test_gate
```

Then `PY scripts/check_architecture_principles.py`.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_bf1049_progress_entry_sections.py tests/test_codebase_index.py -q -n 0`.

**What could move, and why it should not:**

| Pin on `startup/shutdown.py` | Why it stays |
|---|---|
| `test_issue1419...:1415-1498` (guarded steps, components, `keep_failed` and `on_failure` calls) | No `steps(...)`, `keep_failed` or sidecar call is added or moved. `:593-616` compares sets of calls, so a second `save_all` is allowed in a normal stop and none in a rollback. |
| `test_ad654d_internal_emitters.py:352-385` | Executes the four statements after `from probos.recreation.turns import`. They are untouched; it finds them by that import, not by a number. |
| `test_bf207...:187-288`, `test_ad1278...:247-283`, `test_ad654a...:612-619`, `test_ad722b_5a...:2064-2069` | Look for literals and their order inside `shutdown()`. The moved block and the new comments hold none of them. |
| `test_bf918_*`, `test_ad738g_s2_kokoro_prewarm.py:370-379` | AST: named calls and the lines of two of them, relative to each other. |
| `test_bf598...:230-237`, `test_ad959...:231-233`, `test_bf602...:187-190`, `test_bf781...:250-369` | Literals that stay, or stay absent, in the module. |
| `test_ad1195_eventlog_pair_freeze.py` | Keyed by event pair; no event row is added. |
| `test_ad1270f_shutdown_grace.py:569-577`, `:658-661` | The log line next to each sleep. The early line comes before the grace line, not between it and its sleep. |
| AD-1346 file-write census (`tests/fixtures/ad1346_file_write_census.py:235`) and store census (`ad1346_store_census.py:128`) | Keyed by file. The SQL stays in `working_memory_store.py`; no file write is added. |
| AD-1343 registry and stop seams | Keyed by function and call; the helper calls none of the recorded names. |
| `docs/development/seams/p0-manifest.yaml:79` | Names the symbol `probos.startup.shutdown.shutdown`, which stays. |
| `check_architecture_principles.py`, `srp-size` | Counts classes only. A module function adds nothing. |
| `test_bf781...:357-369` | Reads the comment about the 10 s bound, which is not touched. |

**Globs that name `shutdown.py`:** of the tests that scan the package, only `ad1195_eventlog_pair_freeze`, `ad1346_admission_service` (`:649`, a list of modules) and the file-write census name it. `bf781_isolation_claims` reads it by path. The others apply one rule to every file. The new test file itself is seen by the four scans of `tests/` (`ad1248_slice_c_one_shape`, `ad1270e2g_crew_models`, `ad1270f_shutdown_grace`, `bf987_drain_prunes_finished_tasks`): it uses no `fast_teardown`, no `gather`, no literal path of `config.py` and no crew-execution key set.

**A design choice for pins:** in `shutdown()` one statement is added (the early call) and one is replaced by a call. No docstring changed. The added statement stands before every later statement of the function, which could not be avoided; no pin uses a statement index from the top (the AD-654d one is relative).

**Gate:** one canonical broad gate, run by the orchestrator after C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

1. A stop that ends at any point after the early write leaves this session's working memory committed on disk, when the store had started (section 12 has the other case).
2. A stop that runs to its end leaves the state as it was at the late write, and the late write replaces the early one.
3. A rollback writes nothing, by one guard that covers both calls.
4. No failure of the early write stops the teardown or prevents the late write; a cancellation still ends the stop.
5. No timeout stands around either write.
6. Nothing that can hold the stop runs between the `stopping` event row and the early write. The preamble ahead of that row can hold it, and no text of this slice says otherwise.
7. The late line has today's text, and no other line holds the words `Froze working memory`.
8. The two edited pins still protect what they protected: the cognition cycle ends before the last write, and the vessel's clean mark comes after it.
9. No other observable behaviour of a stop changes: order of steps, step names, waits, the AD-820 marker, the event rows.

**The consumer that must accept this change:** the AD-573 restore in `startup/finalize.py:6831-6869`.

## 9. Implementation

### Q-1: `src/probos/startup/shutdown.py` (base `:118`)

SEARCH:
```python
        label="AD-1270 WorkingMemoryCognition",
    )


def _close_voice_synthesis(runtime: Any) -> None:
```
REPLACE:
```python
        label="AD-1270 WorkingMemoryCognition",
    )


async def _freeze_working_memory(runtime: Any, *, rollback: bool, early: bool) -> None:
    """AD-573: write every crew member's working memory to its store. Raises no ``Exception``.

    BF-1047 slice 2a (#2106): ``shutdown()`` calls this twice. The early write runs after the
    session record, the crew orchestrator's stop, the long-run settle (at most 2 s) and the
    ``stopping`` event row, and before the Ward Room post, the grace waits and Phase 1. A stop that
    is cut short after it keeps this session; one that ends before it is not covered. The later
    write, after the crew's turns have ended, replaces every row. Only the later line says "Froze":
    the count of those lines is the count of stops that got that far. A rollback writes nothing: a
    boot that never completed has no session state to keep (BF-882).
    """
    if rollback or not getattr(runtime, "working_memory_store", None):
        return
    if early:
        done = "AD-573: Saved working memory of %d agents at the start of the stop"
        failed = "AD-573: Working memory save at the start of the stop failed: %s"
    else:
        done = "AD-573: Froze working memory for %d agents"
        failed = "AD-573: Working memory freeze failed: %s"
    try:
        states: dict[str, dict[str, Any]] = {}
        for agent in runtime.registry.all():
            # BF-127: Only persist working memory for sovereign crew agents
            if not is_crew_agent(agent, getattr(runtime, "ontology", None)):
                continue
            wm = getattr(agent, "working_memory", None)
            if wm:
                states[agent.id] = wm.to_dict()
        if states:
            # No timeout: the store rolls back on an Exception, not on a cancellation, so a write
            # that is cancelled half way would leave its transaction in the way of the next one.
            await runtime.working_memory_store.save_all(states)
            logger.info(done, len(states))
    except Exception as exc:  # a cancellation is no Exception: it ends the stop
        logger.warning(failed, exc)


def _close_voice_synthesis(runtime: Any) -> None:
```

### Q-2: `src/probos/startup/shutdown.py` (base `:1149`)

SEARCH:
```python
        await runtime.event_log.log(category="system", event="stopping")
    except (asyncio.CancelledError, Exception):
        pass  # event log may be unavailable during shutdown

```
REPLACE:
```python
        await runtime.event_log.log(category="system", event="stopping")
    except (asyncio.CancelledError, Exception):
        pass  # event log may be unavailable during shutdown

    # BF-1047 slice 2a (#2106): save working memory here, before the Ward Room post, the grace waits
    # and Phase 1. A stop that ends in the steps above is not covered. Live stops ended in Phase 1
    # and in Phase 2, before the freeze near the end was reached.
    await _freeze_working_memory(runtime, rollback=rollback, early=True)

```

### Q-3: `src/probos/startup/shutdown.py` (base `:2162`)

SEARCH:
```python
    # AD-573: Freeze all agent working memory before pools stop (not in a rollback: a boot
    # that never completed has no session state to freeze, BF-882)
    if not rollback and hasattr(runtime, 'working_memory_store') and runtime.working_memory_store:
        # BF-127 / BF-882: is_crew_agent is the module-level import. A function-local
        # re-import here made the name local to all of shutdown(), so the session record
        # above raised UnboundLocalError (logged at debug) whenever the registry had agents.
        try:
            states: dict = {}
            for agent in runtime.registry.all():
                # BF-127: Only persist working memory for sovereign crew agents
                if not is_crew_agent(agent, getattr(runtime, 'ontology', None)):
                    continue
                wm = getattr(agent, 'working_memory', None)
                if wm:
                    states[agent.id] = wm.to_dict()
            if states:
                await runtime.working_memory_store.save_all(states)
                logger.info("AD-573: Froze working memory for %d agents", len(states))
        except Exception as e:
            logger.warning("AD-573: Working memory freeze failed: %s", e)
```
REPLACE:
```python
    # AD-573: Freeze all agent working memory before pools stop. BF-1047 slice 2a (#2106): this is
    # the second write of the stop. It replaces what the early one saved, so a stop that gets here
    # keeps what the last turns added.
    await _freeze_working_memory(runtime, rollback=rollback, early=False)
```

### Q-4: `tests/test_bf1047_s2a_working_memory_saved_twice.py` (new file)

```python
"""BF-1047 (#2106), slice 2a: shutdown() saves working memory at its start and freezes it near its end.

The real shutdown() runs on a bare runtime with a real SQLite working-memory store, which already holds a row of the
previous session. A stop that is cut short in a held step keeps this session's entry; a normal stop also keeps what
came after the first write; a rollback writes nothing. No test waits for a length of time: a held step sets an event
and waits for ever, and the test then cancels the stop, as the 10 s bound of the console and server paths does.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.working_memory_store import WorkingMemoryStore
from probos.config import MemoryConfig, SystemConfig
from probos.startup.shutdown import shutdown
from probos.storage.sqlite_factory import SQLiteConnectionFactory
from tests.fixtures.runtime_lifecycle import BareRuntime

_SHUTDOWN_LOGGER = "probos.startup.shutdown"
_EARLY = "AD-573: Saved working memory of 1 agents at the start of the stop"
_EARLY_FAILED = "AD-573: Working memory save at the start of the stop failed: "
_LATE = "AD-573: Froze working memory for 1 agents"

_PREVIOUS = "held in the previous session"
_THIS = "held in this session"
_LAST = "added after the first write"
_A_DAY = 86_400.0


def _memory(content: str) -> AgentWorkingMemory:
    memory = AgentWorkingMemory()
    memory.record_action(content, source="proactive")
    return memory


class _Vessel:
    """A bare runtime with one crew member, one agent that is not crew, and a real store on disk."""

    def __init__(self, tmp_path: Path) -> None:
        config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
        self.runtime = BareRuntime(tmp_path / "data", config=config, started=True)
        self._db_path = str(tmp_path / "working_memory.db")
        self.store = self._new_store()
        self.runtime.working_memory_store = self.store
        self.memory = _memory(_THIS)

    def _new_store(self) -> WorkingMemoryStore:
        return WorkingMemoryStore(connection_factory=SQLiteConnectionFactory(), db_path=self._db_path)

    async def start(self) -> None:
        await self.store.start()
        await self.store.save_all({"crew-1": _memory(_PREVIOUS).to_dict()})
        members = (("crew-1", "counselor", self.memory), ("tool-1", "calculator", _memory("not a crew member's")))
        for agent_id, agent_type, memory in members:
            await self.runtime.registry.register(SimpleNamespace(
                id=agent_id, agent_type=agent_type, pool="p", is_alive=False, working_memory=memory,
            ))

    async def on_disk(self) -> dict[str, list[str]]:
        """What the next boot would load, read through a second connection: the actions by agent."""
        reader = self._new_store()
        await reader.start()
        try:
            rows = await reader.load_all()
        finally:
            await reader.stop()
        return {agent_id: [entry["content"] for entry in state["recent_actions"]] for agent_id, state in rows.items()}


@pytest.fixture
async def vessel(tmp_path: Path) -> AsyncIterator[_Vessel]:
    built = _Vessel(tmp_path)
    await built.start()
    yield built
    await built.store.stop()  # a stop that was cut short leaves it running


class _WardRoom:
    """The Ward Room as shutdown() uses it; ``on_post`` runs inside the All Hands post."""

    is_started = True

    def __init__(self, on_post: Callable[[], Awaitable[None]]) -> None:
        self._on_post = on_post

    async def get_channel_by_name(self, name: str) -> Any:
        return SimpleNamespace(id="all-hands")

    async def create_thread(self, **kwargs: Any) -> None:
        await self._on_post()

    async def stop_prune_loop(self) -> None:
        return None

    async def stop(self) -> None:
        return None


class _HeldStep:
    """A step of the stop that sets ``entered`` and never returns by itself."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def __call__(self, **kwargs: Any) -> None:
        self.entered.set()
        await asyncio.Event().wait()


class _HeldSave:
    """The store's real ``save_all``, held until ``release`` is set."""

    def __init__(self, store: WorkingMemoryStore) -> None:
        self._save_all = store.save_all
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, states: dict[str, dict[str, Any]]) -> None:
        self.entered.set()
        await self.release.wait()
        await self._save_all(states)


def _last_turn_during_the_post(vessel: _Vessel) -> list[dict[str, list[str]]]:
    """Give the vessel a Ward Room. Each post notes what is on disk, then the crew member adds one more entry."""
    posts: list[dict[str, list[str]]] = []

    async def on_post() -> None:
        posts.append(await vessel.on_disk())
        vessel.memory.record_action(_LAST, source="proactive")

    vessel.runtime.ward_room = _WardRoom(on_post)
    return posts


async def _reached(event: asyncio.Event, stop: asyncio.Task[None]) -> bool:
    """Wait until ``event`` is set or the stop has ended, whichever comes first. No clock is read."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, stop}, return_when=asyncio.FIRST_COMPLETED)
    waiter.cancel()
    return event.is_set()


def _memory_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage() for record in caplog.records
        if record.name == _SHUTDOWN_LOGGER and record.getMessage().startswith("AD-573:")
    ]


@pytest.mark.parametrize("held_step", ["dream-drain", "cognitive-queue"])
async def test_a_stop_cut_short_in_a_held_step_keeps_this_sessions_working_memory(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture, held_step: str,
) -> None:
    """The live cases: one stop ended in Phase 1 while a dream ran, others in Phase 2 before the freeze."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    held = _HeldStep()
    if held_step == "dream-drain":
        vessel.runtime.dream_scheduler = SimpleNamespace(stop_gracefully=held)
    else:
        vessel.runtime.intent_bus = SimpleNamespace(
            close_to_new_dispatches=lambda: None, _agent_queues={"crew-1": SimpleNamespace(shutdown=held)},
        )

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="cut short"))
    try:
        assert await _reached(held.entered, stop)
    finally:
        stop.cancel()
        await asyncio.wait({stop})

    assert stop.cancelled()
    await vessel.store.stop()  # as when the process ends: a write that was not committed is gone
    assert await vessel.on_disk() == {"crew-1": [_THIS]}
    assert _memory_lines(caplog) == [_EARLY]


async def test_a_normal_stop_saves_before_the_all_hands_post_and_keeps_what_came_after_it(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    posts = _last_turn_during_the_post(vessel)

    await shutdown(vessel.runtime, reason="normal")

    assert posts == [{"crew-1": [_THIS]}]  # the first write was on disk before the post began
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}
    assert _memory_lines(caplog) == [_EARLY, _LATE]
    assert vessel.runtime._started is False


async def test_each_stop_writes_one_freeze_line_after_its_early_line(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """#2106 counts the "Froze working memory" lines against the stop records, so the early line must not be one."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)

    await shutdown(vessel.runtime, reason="normal")

    messages = [record.getMessage() for record in caplog.records if record.name == _SHUTDOWN_LOGGER]
    expected = ["ProbOS shutting down...", _EARLY, "Shutdown grace period (0s)...", _LATE]
    assert [message for message in messages if message in expected] == expected
    assert sum("Froze working memory" in message for message in messages) == 1


async def test_a_rollback_writes_no_working_memory(vessel: _Vessel, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    vessel.runtime._started = False

    await shutdown(vessel.runtime, reason="startup_failed", rollback=True)

    assert await vessel.on_disk() == {"crew-1": [_PREVIOUS]}
    assert _memory_lines(caplog) == []


async def test_a_first_save_that_fails_stops_neither_the_teardown_nor_the_freeze(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """A real failure of the real store: a state that is not JSON raises inside its transaction, which it rolls
    back. The cause is gone by the time of the freeze, which then writes on the same connection."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    parts: list[object] = [object()]  # record_action copies the metadata but keeps this list
    vessel.memory.record_action(_LAST, source="proactive", metadata={"parts": parts})
    posts: list[dict[str, list[str]]] = []

    async def on_post() -> None:
        posts.append(await vessel.on_disk())
        parts.clear()

    vessel.runtime.ward_room = _WardRoom(on_post)

    await shutdown(vessel.runtime, reason="normal")

    assert posts == [{"crew-1": [_PREVIOUS]}]
    lines = _memory_lines(caplog)
    assert len(lines) == 2 and lines[0].startswith(_EARLY_FAILED) and lines[1] == _LATE
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}
    assert "llm_client.close" in vessel.runtime.calls
    assert vessel.runtime._started is False


async def test_a_slow_first_save_is_waited_for(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No timeout stands around the first write: a cancelled write leaves its transaction in the way of the freeze.
    The event loop's clock is moved a day ahead while the write is held, so a timer of any shorter length is due."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    posts = _last_turn_during_the_post(vessel)
    held = _HeldSave(vessel.store)
    vessel.store.save_all = held  # type: ignore[method-assign]
    loop = asyncio.get_running_loop()
    clock = loop.time

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="normal"))
    try:
        assert await _reached(held.entered, stop)
        with monkeypatch.context() as patch:
            patch.setattr(loop, "time", lambda: clock() + _A_DAY)
            for _ in range(20):
                await asyncio.sleep(0)
        assert not stop.done()
        assert posts == [] and _memory_lines(caplog) == []
        held.release.set()
        await stop
    finally:
        held.release.set()
        stop.cancel()
        await asyncio.wait({stop})

    assert posts == [{"crew-1": [_THIS]}]
    assert await vessel.on_disk() == {"crew-1": [_THIS, _LAST]}


async def test_a_cancellation_during_the_first_save_ends_the_stop(
    vessel: _Vessel, caplog: pytest.LogCaptureFixture,
) -> None:
    """The bound can expire inside the write itself: the stop ends there and the previous row stays."""
    caplog.set_level(logging.INFO, logger=_SHUTDOWN_LOGGER)
    held = _HeldSave(vessel.store)
    vessel.store.save_all = held  # type: ignore[method-assign]

    stop = asyncio.create_task(shutdown(vessel.runtime, reason="cut short"))
    try:
        assert await _reached(held.entered, stop)
    finally:
        stop.cancel()
        held.release.set()  # after the cancellation, so it matters only to a stop that swallowed it
        await asyncio.wait({stop})

    assert stop.cancelled()
    assert await vessel.on_disk() == {"crew-1": [_PREVIOUS]}
    assert _memory_lines(caplog) == []
```

### Q-5: `tests/test_ad1270_working_memory_cognition.py` (base `:852`)

SEARCH:
```python
def test_shutdown_stops_the_cycle_before_working_memory_is_frozen() -> None:
    """Source scan of production source (a shared contract), parsed from bytes."""
    calls = _calls_in(_SRC / "startup" / "shutdown.py", "shutdown")
    stops = [line for line, name in calls if name == "_stop_working_memory_cognition"]
    freezes = [line for line, name in calls if name == "save_all"]

    assert len(stops) == 1 and len(freezes) == 1
    assert stops[0] < freezes[0]
```
REPLACE:
```python
def test_shutdown_stops_the_cycle_before_working_memory_is_frozen() -> None:
    """Source scan of production source (a shared contract), parsed from bytes.

    BF-1047 slice 2a (#2106): shutdown() writes working memory twice through one helper, which holds the only
    ``save_all`` call. The first write comes before the cycle is stopped on purpose, for a stop that is cut short.
    The order protected here is that of the last write, which replaces the first.
    """
    path = _SRC / "startup" / "shutdown.py"
    calls = _calls_in(path, "shutdown")
    stops = [line for line, name in calls if name == "_stop_working_memory_cognition"]
    freezes = [line for line, name in calls if name == "_freeze_working_memory"]

    assert len(stops) == 1 and len(freezes) == 2
    assert freezes[0] < stops[0] < freezes[1]
    assert "save_all" not in [name for _, name in calls]
    assert [name for _, name in _calls_in(path, "_freeze_working_memory")].count("save_all") == 1
```

### Q-6: `tests/test_bf1041_unclean_stop.py` (base `:354`)

SEARCH:
```python
    freeze = source.index('"AD-573: Froze working memory for %d agents"')
```
REPLACE:
```python
    # BF-1047 slice 2a (#2106): the freeze and its line moved into a helper that shutdown() calls twice. The clean
    # mark must follow the last of the two writes.
    freeze = source.index("await _freeze_working_memory(runtime, rollback=rollback, early=False)")
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#2106 (YYYY-MM-DD), BF-1047 slice 2a -- a stop that is cut short after its first write keeps the crew's working memory.**
- **Cause.** A stop wrote working memory once, near its end. A stop that ended earlier, at the 10 s bound for example, saved nothing, and the next boot restored an older session. Two live stops of 2026-12-18 were lost that way, one while a dream was ending and one later, so no single later place and no reasonable bound would have saved both.
- **Change.** `shutdown()` now writes working memory twice through one helper: directly after the `stopping` event row and before the All Hands post, the grace waits and Phase 1, and again where it did before. The second write replaces the first, so a normal stop keeps what the last turns added. The early line reads `AD-573: Saved working memory of N agents at the start of the stop`; the `Froze` line keeps its text and is written once per stop that gets that far. A rollback writes nothing, a failing early write is logged and the stop goes on, and neither write has a timeout. Restart; no UI change, no new setting. The stop that loads this build still runs the old code. Tests: `tests/test_bf1047_s2a_working_memory_saved_twice.py`, and two source pins that followed the moved call. Contract `prompts/bf-1047-s2a-working-memory-is-saved-at-the-start-of-a-stop-and-again-near-its-end.md`.
- **Not in this slice.** The session record, the crew orchestrator's stop, the long-run settle of at most 2 s and the `stopping` event row still come before the early write, so a stop that ends there is not covered. A stop cut short later still loses what changed after the early write, and the next boot still calls it unclean. Stopping the cognitive queues together, the bound, and Ctrl+C during a Bridge stop are slice 2b.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #2106 -- BF-1047 slice 2a: working memory is written at the start of a stop and again near its end (YYYY-MM-DD, #2106)
- **The rule.** A stop writes the crew's working memory directly after the `stopping` event row, before the Ward Room post, the grace waits and Phase 1, and once more after the turns have ended. The second write replaces the first. The session record, the crew orchestrator's stop and the long-run settle (at most 2 s) come before that row, so a stop that ends in them is not covered. The first write stays behind the started guard: ahead of it, a stop during a boot could replace the last session's rows with memory that was not restored yet. Work added to `shutdown()` that can wait does not go between the `stopping` event row and the first write.
- **Why both.** The first alone would lose the last turns of every stop; the last alone lost whole sessions. Live stops ended in two different phases, so there was no single later place that would have saved them all.
- **No timeout around the write.** The store rolls back on an error, not on a cancellation. A write cancelled half way would leave its transaction in the way of the second one.
- **Two log lines, one count.** The early line says `Saved`; only the later one says `Froze`, so the count of `Froze` lines still equals the count of stops that got that far.
- **Rejected.** A larger bound, which a long dream or Windows still cuts; refusing an old snapshot at boot, which throws away the only copy; a periodic save, which would also cover a crash but is a new loop and another question.

```

## 10. PR paragraph

> **Working memory is saved at the start of a stop and again near its end (Refs #2106, BF-1047 slice 2a).** `shutdown()` wrote the crew's working memory once, late in Phase 2, so a stop ended by the 10 s bound saved nothing and the next boot restored an older session. One helper now holds that write and is called twice: directly after the `stopping` event row and before the All Hands post, the grace waits and Phase 1, and in its old place, where it replaces the early rows. A stop that ends before the early write (in the session record, the crew orchestrator's stop, the long-run settle of at most 2 s or the event row) is not covered. A rollback writes nothing, a failing early write is logged and the stop goes on, a cancellation still ends the stop, and there is no timeout around the write. The `Froze` line keeps its text and its count; the early line says `Saved`. Two source pins follow the moved call. No setting, stored format or UI changes. Slice 2b of the issue remains: the queues stop together, the bound, and Ctrl+C during a Bridge stop.

## 11. What this does not change

- The order of the teardown, its waits, its named steps, the AD-820 marker, the event rows and the vessel clock's clean mark.
- The 10 s bound of the console and server paths and the Bridge route's exit (slice 1; slice 2b).
- How the cognitive queues stop (slice 2b).
- `WorkingMemoryStore`, its schema and `AgentWorkingMemory`. A store without a connection still writes nothing and says nothing (section 12).
- What runs before the `stopping` event row, and that a stop which ends there saves no working memory.
- The restore at boot, its stale rule and the stasis record's text.
- What a crash, a hard kill or a power loss saves: nothing, as today.
- `perception_wm.db`.

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none: BF-1047 is an existing number and gets no new row |
| AD ledger | regenerated in C2 by `PY scripts/gen_ad_ledger.py` |
| #2106 | stays with slice 2b; the orchestrator records the merge and the Captain's live check there |
| #2106, one comment | the follow-up below, posted by the orchestrator; no new issue |

**Follow-up for #2106 (review round 1, F1; P2, injected only, on the base too): a stop can report a write that did not happen.**
- **What.** `WorkingMemoryStore.save_all()` returns without a word when it has no connection (`working_memory_store.py:78-79`), and `runtime.py:3324-3327` logs a failed start and keeps the store object. The stop then logs `Froze` (and, from this slice on, `Saved`) and the old rows stay.
- **Reach.** Only when the connection itself could not be made at boot. That boot logs the WARNING `AD-573: WorkingMemoryStore failed to start:`. No retained live log holds that line. When the connection was made and a later step of the start failed, the write is tried, and an error in it gives the WARNING of a failed save.
- **Smallest repair.** In that `except` branch of `runtime.py`: await the store's `stop()`, which ends a partial connection and swallows its errors, then set `self.working_memory_store = None`. The helper, the boot restore and the store's own stop step all skip a missing store. The no-op contract of `tests/test_working_memory_store.py:80` stays. One test: a factory whose `connect` raises, then a real stop with neither line.
- **When.** With slice 2b, or with the next change to that start block, whichever comes first. If neither has taken it when #2106 ends, it moves to the consolidated follow-up of that wave.

## 13. Acceptance criteria

1. Red-before: the new file 6 failed and 2 passed; the two edited pins 2 failed.
2. After C1 the new file passes with 8 nodes, and both edited files pass whole.
3. Every mutant's red count equals its cell; the two controls are green.
4. F0, F1 and F2 are green, and no existing test other than the two pins was edited.
5. `PY scripts/check_architecture_principles.py` reports nothing new.
6. The broad gate is green on the final tree, with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
8. Live (the Captain, section 4): after a stop by shutting the tab, the `Saved` line stands within about 1 s of the stop line.

**Counts for the build script:** 8 blocks (Q-1 to Q-6, Q-K1, Q-K2): 7 SEARCH/REPLACE and 1 new file. Paths per commit: C0 1, C1 4, C2 2 (plus generated ledger files when they change). New test functions 7, nodes 8. Existing tests edited 2. Mutants 9, controls 2. Red-before 6 of 8, plus the 2 pins. F0 groups 1 (5 files); F1 groups 36 (180 files). Q-1, Q-2 and Q-3 are in one file and do not overlap; any order gives the same file.

## 14. Verified Against Codebase (2026-12-24)

`git log -1 --format=%H` in this worktree: `267615180b7c8453f1fd5d7f60e1e95f242c7aa5`; `git status --short` was empty before this file. `git diff --stat a3c1122f5 267615180` over `src/probos/startup`, the store and the two edited tests: empty.

| Claim | Evidence |
|---|---|
| The one write today | `shutdown.py:2162-2181` |
| The order of the stop | `:1103-1126` session record, `:1128-1130` crew stop, `:1133-1135` long-run settle (up to `LONG_RUN_SETTLE_SECONDS`), `:1137` started guard, `:1149-1152` event row, `:1156-1178` Ward Room post, `:1187` write grace, `:1243` dispatch grace, `:1288` `stop_gracefully`, `:1590` on Phase 2's stops, `:1679-1693` queues one after another, `:1854` cognition stop, `:2162` freeze, `:2183-2192` clean mark, `:2197` pools |
| `rollback` is a keyword-only parameter of `shutdown()` | `:995-997`; pinned by `test_issue1419...:504-508` |
| The store's write | `working_memory_store.py:76-92`; primary key `:22-26`; `load_all` does not read `updated`, `:108-123` |
| The store's file and factory | `runtime.py:1110-1116`; `sqlite_factory.py:36-38` sets no journal mode and no timeout |
| `to_dict()` is synchronous | `agent_working_memory.py:946-1023` |
| The boot restore | `finalize.py:6831-6869`; the stale rule `agent_working_memory.py:1041-1064` |
| The stasis record's sentence | `orientation.py:193-194` |
| The bound | `__main__.py:868`, `:1151`; the server path first awaits its adapters, up to 5 s each (`:1139`) |
| The queue's two waits | `cognitive/queue.py:256`, `:259` |
| 16 members, and the late write's second | `probos.log:21308-21324`: 17 lines of the stop share 13:18:22, line 21317 is the freeze |
| The restore line does not prove a fresh row | `probos.log:4958` and `:15048` follow stops with no freeze line |
| `record_action` copies the metadata one level deep | `agent_working_memory.py:448` |
| The crew set without an ontology | `crew_utils.py:59`, `:69-76`; `calculator` is not in it (`test_issue1419...:783`) |
| `BareRuntime` runs `shutdown()` to its end with a real store | `tests/test_ad1270_working_memory_cognition.py:786-849` |
| A queue double and a dream double that `shutdown()` accepts | `tests/test_issue1419_failed_start_rollback.py:1356-1361`, `:526-533` |
| `asyncio_mode = "auto"`, `timeout = 180` | `pyproject.toml:194`, `:203` |
| v2: what is awaited before the `stopping` row is written | `shutdown.py:1130`, `:1135` (`LONG_RUN_SETTLE_SECONDS` is 2.0, `execution/long_runs.py:74`), `:1150` |
| v2: the crew orchestrator's stop holds a cancellation back until its drain ends | `cognitive/crew_orchestrator.py:612-636`; the drain has no bound, `:680-685` |
| v2: `_started` is set before the restore; an empty working memory is still written | `finalize.py:6784`, `:6831-6869`; `AgentWorkingMemory` (`agent_working_memory.py:290`) has no `__len__` or `__bool__`, so `if wm:` holds |
| v2: a store that failed to start stays on the runtime | `runtime.py:3324-3327`; `save_all` without a connection returns, `working_memory_store.py:78-79` |

**v2, pins on the changed text.** Q-1 changes docstring lines only and Q-2 comment lines only. `test_ad1270_working_memory_cognition.py:852` reads calls by AST. `test_bf1041_unclean_stop.py:351-357` looks for the late call and two step labels, none of which is in the new text. The text pins of `bf207`, `ad1278`, `ad654a`, `ad722b_5a`, `bf598`, `ad959`, `bf602` and `bf781` were read again: their literals are neither added nor removed. The Old texts of section 6 still occur once each.

**How the windows were found:** Grep over `tests`, `scripts`, `src` and `docs/development` for (1) `startup/shutdown|startup\.shutdown|shutdown\.py|startup import shutdown`, (2) `getsource\(.*shutdown|shutdown.*__file__|_calls_in\(|__code__`, (3) `save_all|working_memory_store|AD-573|Froze working memory`, (4) `BareRuntime\(|_shutdown_started|shutting down\.\.\.|working_memory\.db`, (5) `rglob\(|walk_packages|iter_modules|glob\(...\.py|os\.walk\(|ls-files|src_sources` and the census helpers. Every file of (1), (2) and (4) is in F0 or F1. Of (5), every file whose root is `src/probos` or the whole test tree is in F1; the rest scan a temporary folder or one other package.

**Left to the broad gate:** about 85 more files that boot a real runtime and stop it (Grep `started_runtime\(|runtime\.stop\(\)`). For them the change is one more commit on `working_memory.db`. Five of them are in group 16.

**Executed while drafting:** read-only commands only: `git log`, `git status`, `git diff --stat`, `git ls-files --eol`, `gh issue view 2106`, grep, ls, head, Grep, Glob and Read over this worktree, the AD-1390 contract, the saved consult and the live log, and two web searches. No pytest, no import of the package, no script, no scratch file. Every count above is from reading.

## 15. Absence Verified (2026-12-24)

```
CLAIM: nothing in src, scripts or ui/src counts or parses the AD-573 lines
RUN:   Grep `Froze working memory|AD-573:|working memory freeze` over src, scripts, ui/src, tests
FOUND: the writers in shutdown.py:2179, :2181 and finalize.py:6867, :6869; tests: test_bf1041_unclean_stop.py:354
       (Q-6) and a comment, test_bf127_crew_only_wm_persistence.py:80; scripts and ui/src: none
HOLDS: yes

CLAIM: save_all of this store has one production caller
RUN:   Grep `save_all` over src
FOUND: working_memory_store.py:76 (definition), shutdown.py:2178
HOLDS: yes

CLAIM: nothing reads the row's `updated` column
RUN:   Read of working_memory_store.py (the only module that holds the table's SQL)
FOUND: written at :67 and :85; `load` and `load_all` select state_json only
HOLDS: yes, for the product

CLAIM: agent_working_memory.py has no await and no lock
RUN:   Grep `await |threading|Lock` over the file
FOUND: none
HOLDS: yes

CLAIM: the new names and texts are free
RUN:   Grep `_freeze_working_memory|bf1047_s2a|Saved working memory|start of the stop` over *.py, *.md, *.ts, *.tsx, *.yaml
FOUND: none
HOLDS: yes

CLAIM: no pin of shutdown() uses a statement index from the top, a line number or a hash
RUN:   a read of each hit of windows grep (2): 23 reads of the function or module in 14 files
FOUND: literals, their order, named calls, relative lines; one slice of four statements, found by its import
HOLDS: yes, as far as text search shows

CLAIM: `except Exception as exc:` with the trailing comment, and `logger.warning(failed, exc)`, are unique after C1
RUN:   grep -n "except Exception as exc:" src/probos/startup/shutdown.py on the base
FOUND: none
HOLDS: yes

CLAIM: (v2) no retained live log holds a failed start of the working-memory store
RUN:   Grep `WorkingMemoryStore failed to start|the 10 s bound ended` over probos.log* in the live logs folder
FOUND: probos.log:14684, the bound of 12-18 (the second pattern, which shows that the search works); of the first, none
HOLDS: yes, for the logs that are kept
```

**Not verified:** anything by execution. In particular: the size of the live rows and the time of one early write; that a tab that is shut always leaves the process long enough for it (Microsoft documents 5 s for this event, and the stop of 12-18 lived 10 s); that `loop.time` can be replaced on the loop class the suite uses (it is an ordinary method of `BaseEventLoop`; if it cannot, T6 is an error and not a silent pass).

## 16. Prior Art and Blind Spots

**Internal.** BF-135 already writes the session record first, for the same reason (`shutdown.py:1092-1098`), and BF-207 moved the episodic persistence ahead of the service stops. This slice applies the same rule to working memory. The slice 1 contract planned the freeze "ahead of Phase 2"; the stop of 12-18 15:12 showed that Phase 1 is too late.

**External.**
- [Microsoft, HandlerRoutine](https://learn.microsoft.com/windows/console/handlerroutine): Windows gives a process about 5 s after its console window is shut. Adopted as a reason to write first and not to count on the 10 s bound. It is less than the queues alone may take.
- [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) and its [SHUTDOWN command](https://redis.io/docs/latest/commands/shutdown/): a snapshot at the stop, and periodic snapshots for every end that is not a stop. The first half is what this slice does. The second is considered, not taken here.
- No project in `docs/research/reference-projects.md` bears on this slice (searched on 2026-12-24 for checkpoint and persistence rows).

**Blind spots.**
- `Restored working memory for N agents` reads the same for fresh and for old rows, so it must not be used as the live proof. Section 4 uses the `Saved` line, on the condition that the store had started.
- The crew orchestrator's stop comes before the early write and has no bound of its own. A crew session that does not end when it is cancelled would hold the stop there, and its memory would be lost as today. No live stop is known to show it; it belongs to slice 2b's question about the bound.
- Before `runtime.stop()` the server path awaits its channel adapters, up to 5 s each. With an adapter that hangs, Windows could end the process before the early write. No live stop shows it; it belongs to slice 2b's question about the bound.
- A member whose state is not JSON fails the write for all members, at both ends of the stop, as on the base. The early WARNING now shows such a state even when the stop is cut short.
- A stop that was cut keeps engagements and tasks that were still running at the early write. The restore already checks games against the live service.
