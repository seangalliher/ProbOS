# BF-1018 (#1927), slice 3: a start never makes an archived episode live again

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25
**Status:** Draft v1, for review round 1. Slice 3 of #1927. The issue stays open after the merge for its live checks.
**Base:** main `3c85daf087c580a5c0369ea09e4a692641309e69`. Every SEARCH block is meant to match exactly once on that main and also after the candidates in flight (AD-1390 S0/S1, AD-1436, the call-greeting slice). Blocks anchor on text; line numbers are a reading aid.
**Number:** BF-1018 is the number of #1927. No new number is allocated and no new issue is made.
**Kind:** one slice, three commits (C0 contract, C1 the change with its tests, C2 trackers).
**Dependencies:** none in code. By the Captain's direction it waits behind #1966 and #2262.
**Size:** one product file, one new test file (9 functions, 10 nodes), one line added to an existing test, two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

---

## 1. Problem and reach

At every start, warm boot loads up to 1,000 episode copies from the knowledge store and hands them to `EpisodicMemory.seed()` (`src/probos/warm_boot.py:217-225`). `seed()` (`cognitive/episodic.py:1908`) skips only ids that are live now. An episode that a dream pass has archived is not live, so its copy becomes live again. The next passes archive it once more, and the next start brings it back.

What the live log shows (local time, `probos.log` and `probos.log.1`):

| Start | `Warm boot restored: ... episodes(N)` | What the run before it had archived |
|---|---|---|
| 11-29 15:05 | 275 | 145 + 130 |
| 11-29 16:50 | 943 | 966 in eight passes |
| 11-29 17:45 | 492 | 183 + 166 + 150 = 499 |
| 11-29 18:05 | 187 | 187 |
| 12-24 12:35 | 962 | 1,147 in five passes (12-18) |

All 363 episodes archived on 12-24 had been archived before, and 988 of the 1,000 files in the knowledge store name an archived episode (the counts of comment 8046032213 on #1927).

**What it costs:**
- The dream pass takes at most 10% of the eligible episodes. The returned copies fill that share first.
- The copies carry fewer fields than the archived records (no anchors, importance, stored time, Shapley values or trust deltas).
- A start spends time on them. On 12-24 the line before the warm-boot line came 15 s earlier with 962 episodes seeded. Two starts with nothing to seed took 2 s and 3 s.

**Reach:** every start of a vessel with archive mode (the default) and a knowledge store.

## 1a. What the code says against the request

The design of comment 8046032213 stands. Five of its premises, or of the request's, need a correction.

| # | Premise | What I found | Effect |
|---|---|---|---|
| P1 | With the lookup first and no await between the existing-id check and the add, an id archived meanwhile cannot be seeded. | Not so. An episode that is live when the archive is read, and is archived while that read is awaited, is in neither answer: the lookup said "not archived", and the later check says "not live". It is seeded. | `seed()` also holds the store write lock from the lookup to the add (D2). Every eviction, restore, erase and `store()` add already takes that lock. |
| P2 | After a skip, nothing else loads the knowledge-store file. | Three readers do: the Oracle's operational tier (`oracle_service.py:1274`) and the tiered knowledge loader (`tiered_knowledge.py:156`, `:212`). They read text for an answer and make nothing live. | None on this slice. As today, such a copy can still be read there. |
| P3 | Live check 1 passes in the first hour after a start on this build. | Not on the **first** start. Of the 962 copies that came back on 12-24, 363 were archived again; about 599 are still live and have an earlier `archived` row. The first run on this build archives those as repeats, in passes of up to 10%. | Check 1 leaves out ids that were live when the build started (section 4). |
| P4 | Warm boot is `startup/warm_boot.py`. | It is `src/probos/warm_boot.py`. It is not changed. | None. |
| P5 | The aggressive tier is off at `config/system.yaml:266`. | True of the Captain's local file `D:\ProbOS\config\system.yaml:266`. The tracked file reads `true` at `:263`. | Neither file is touched. |

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Where is the rule? | In `seed()`, as decided on 2026-12-24. It is the only bulk path into the live store, so the rule holds for every caller. |
| D2 | How is the gap between the lookup and the add shut? | `seed()` holds the store write lock from the lookup to the add. Inside it the order is lookup, existing-id check, add; the lookup is the only await. The lock is `_get_store_write_lock()`, taken before the archive read as `restore_from_archive` does. `archived_keys()` takes no lock, so no lock order is added. Neither caller of `seed()` holds the lock. |
| D3 | Which archive? | `_archive_or_none()`: the archive that is running, `None` when there is none, an error when it did not start. In delete mode with a file left from archive mode, the archive is running and is read too. |
| D4 | The archive cannot be read? | Nothing is seeded, one WARNING, return 0. The memories stay in the archive and in the knowledge store, and the next start tries again. Warm boot goes on. |
| D5 | How are the counts given? | One INFO line for each call that got past the lookup. An id that is live and also has an archive row (a restored episode keeps its row) counts as already live. |
| D6 | The index rows (FTS, participants)? | Written after the lock is released, as today. Holding the lock through up to 1,000 single inserts would hold up `store()`. |

**Heavier or weaker designs rejected (ranked):**
1. Filtering in warm boot first: warm boot would need the archive, and `seed()` would still be able to break the rule for any other caller.
2. Retiring episode warm boot: it still fills a new or lost live store from the knowledge store.
3. Deleting the knowledge-store file when an episode is archived: two stores to keep in step, and it takes away a copy that the Oracle reads.
4. The literal order without the lock: P1.
5. No lock, but a second existing-id check before the lookup: it covers P1 with one more read of up to 1,000 rows, and its proof depends on no caller storing the same id meanwhile. The lock is one line and states the rule.
6. Raising from `seed()` when the archive cannot be read: clearer for the probes (section 12), but the decision of 2026-12-24 is to return 0.

### What `seed()` does with one id

| The id is | Before | After |
|---|---|---|
| live only | skipped | skipped, counted as already live |
| archived only | made live again | skipped, counted as archived |
| neither | added | added |
| both (restored) | skipped | skipped, counted as already live |
| erased (no row anywhere, a file still in the knowledge store) | added | added: the erasure gap of #1568, not this slice |
| archived earlier, now in delete mode without an archive file | added | added: a known limit |

### Who calls `seed()`

| Caller | What it does | After this slice |
|---|---|---|
| `src/probos/warm_boot.py:222` | Seeds the knowledge store's newest copies at every start, before the dream scheduler exists | Archived ids stay archived. The `episodes(N)` in its log line is the smaller true number. |
| `src/probos/cognitive/memory_probes.py:72` | Six recall probes seed `_qtest_*` episodes with constant ids, then ERASE them | Works as before: ERASE removes the archive rows too, so the next run can seed the same ids. T9 pins it. |
| `cognitive/episodic_mock.py` | The in-memory double; it has no archive | Unchanged |

**What restores:** only `restore_from_archive()` makes an archived id live. The Captain's crew-scope route is its one caller (`routers/security.py`, pinned by `test_only_the_route_restores_and_only_restore_reads_get_records`). It writes to the collection itself and never goes through `seed()`, so the pending restore of about 181 episodes works before and after this slice.

### How the archive is read

`archived_keys()` (`episode_archive.py:583`) is async. It splits the ids into groups of 500 and runs one `SELECT ... WHERE episode_id IN (...)` for each, so two statements for 1,000 ids. The primary key is `(episode_id, content_hash)`, so each id is an index search and not a scan, and no payload is decoded. The statements run on the connection's own thread, so the lookup yields to the event loop. The time was not measured. If a stop of the vessel ends the archive meanwhile, the read raises `EpisodeArchiveUnavailable`, and D4 applies.

### The next dream pass, for an id that was skipped

A pass chooses its candidates from the live collection (`get_episode_ids_older_than`), so a skipped id is no candidate. It gets no second archive row and no second audit row.

### Log lines

| Line | State |
|---|---|
| `BF-1018: episode seed added N, skipped A archived and L already live` | New, INFO, logger `probos.cognitive.episodic`. A probe writes one as well. |
| `BF-1018: the episode archive could not be read; none of the N offered episode(s) was seeded` | New, WARNING |
| `Warm boot restored: ... episodes(N) ...` | Same text, smaller N |
| `AD-567d Step 12: Standard pruned N episodes` | Unchanged |

Nothing in `src`, `scripts`, `tests` or `ui/src` parses any of the four (section 15).

## 3. Operation order and commits

1. **C0:** this file only. Subject: `Build prompt: a start never makes an archived episode live again (#1927)`
2. **C1:** Q-1 to Q-4. Apply Q-3 and Q-4 alone first and run the red-before:
   - `tests/test_bf1018_s3_seed_leaves_archived_episodes.py`: **8 failed, 2 passed**.
   - `tests/test_ad605_enhanced_embedding.py` with Q-4: all green (the added line sets an attribute that the base does not read in `seed()`).

   Then Q-1 and Q-2. Subject: `A start leaves archived episodes in the archive (#1927)`
3. **C2:** Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `Trackers: a start leaves archived episodes in the archive (#1927)`

Each commit body ends with `Refs #1927.` and the Co-authored-by trailer. `git diff --check` before each commit. Stop on any unexpected file with more than 200 deletions. Stage files by name, never `git add -A`.

**The Builder may not:** change any file not named above, change an existing test other than the one line of Q-4, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than the above; a mutant whose red count differs from its cell; a focused test that is red after C1; another existing test that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and the live checks

No Captain condition is met: no setting, default, prompt text, permission, stored format or retention changes, no control is weakened and no dependency is added. Pruning, the knowledge store and the archive schema are untouched, and nothing is deleted.

**What the Captain does:** restart the vessel onto the merged build. Nothing else.

**What stays the Captain's, and is not part of this slice:**
- Turning the aggressive pruning tier back on. It stays off in his local `config/system.yaml:266` (his setting of 2026-11-29) until check 1 passes.
- The restore of about 181 episodes. The recommendation on record is comment 8046352977 on #1927, which for this one set replaced "no mass restore". A decision either way does not depend on this slice.

**What the orchestrator reads**, read-only and as aggregates, without episode text: `eviction_audit.db`, `episode_archive.db`, `vessel_clock.db`, `activation.db` and `logs/probos.log` under `%LOCALAPPDATA%\ProbOS\data`, and the ids in the live collection.

**The pre-registration of these checks is written before the next start on this build.** They replace "not hundreds".

1. **No repeats.** In the first hour after a start on the slice 3 build, no episode is archived that already had an `archived` audit row, unless it was restored in between.
   - *Correction (P3).* On the first start, copies that an older build made live are still live. While the vessel is stopped, count the ids that are live and have an archive row: the leftover set, about 599 by the numbers above. Leave those ids out of check 1. Expect `Standard pruned` to report them in the first passes, about as many per pass as on 12-24. That is the leftover set leaving, not a failure.
   - An id outside that set which is archived twice is a failure.
   - No dream pass within the hour means "not evaluable", not a pass.
2. **Stasis does not age memory.** No episode is archived while its vessel-active age is under 24 hours. It counts only if at least 20 non-mirrored episodes have wall age over 24 h, active age under 24 h and wall-clock activation below -2.0. (Comment 8046352977 tightens it: a selection recomputed with wall-clock ages must pick at least one of those ids, otherwise the result is "not evaluable".)
3. **The counts reconcile per agent.** For each agent: live before, plus stored, seeded and restored, less archived and erased, equals live after.

**The query of check 1** (`eviction_audit.db`; `:t0` is the start in epoch seconds; leave out the leftover ids and any id with an `archive_access` row of purpose `restore` in between):

```sql
SELECT COUNT(DISTINCT a.episode_id) FROM eviction_audit a
WHERE a.disposition = 'archived' AND a.timestamp >= :t0 AND a.timestamp < :t0 + 3600
  AND EXISTS (SELECT 1 FROM eviction_audit b
              WHERE b.episode_id = a.episode_id AND b.disposition = 'archived' AND b.timestamp < a.timestamp);
```

**At the start itself** look for the new INFO line. `added + archived + already live` equals the number of files that warm boot loaded (at most 1,000), and `episodes(N)` in the next warm-boot line equals `added`. A WARNING `the episode archive could not be read` means that no copy was seeded in that run: report it on #1927.

## 5. Tests

One new file; one line added to an existing test. A real `EpisodicMemory` with a real archive, audit and sidecars in `tmp_path`, built by the rig of `tests/test_ad1340_s1_eviction.py`. No test sleeps and no assertion compares a measured time.

`tests/test_bf1018_s3_seed_leaves_archived_episodes.py` (C1), 9 functions, 10 nodes: on the base **8 failed, 2 passed**.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_only_an_episode_that_is_neither_live_nor_archived_is_seeded` | 1 | red 1 | Live, archived and new ids together: only the new one is added; the live record, the archive rows and the archived id's index rows are untouched. |
| T2 | `test_one_line_gives_the_counts_and_a_restored_episode_counts_as_live` | 1 | red 1 | The exact INFO line, once. |
| T3 | `test_a_second_seed_of_the_same_list_adds_nothing` | 1 | red 1 | The first call adds the two new ids, the second adds none. |
| T4 | `test_an_archive_that_cannot_be_read_seeds_nothing` | 2 | red 2 | The archive did not start, or its read raises: 0, nothing added, one WARNING, no INFO line. |
| T5 | `test_delete_mode_without_an_archive_seeds_as_before` | 1 | green | The known limit: with no archive, a deleted id comes back. |
| T6 | `test_an_archive_from_an_earlier_mode_is_still_read_in_delete_mode` | 1 | red 1 | D3. |
| T7 | `test_a_warm_boot_leaves_an_archived_episode_in_the_archive` | 1 | red 1 | The real `WarmBootService` with a real `KnowledgeStore`, across two runs. The next eviction finds nothing and writes no audit row. |
| T8 | `test_an_episode_archived_while_the_archive_is_read_stays_archived` | 1 | red 1 | P1: an eviction starts while the lookup is held. It waits for the seed, and the episode ends in the archive only. |
| T9 | `test_a_probe_seeds_its_constant_ids_again_after_its_cleanup` | 1 | green | The second caller: seed, archived meanwhile, ERASE, seed again. |

**How the red counts follow from the code.** On the base `seed()` adds every id that is not live.
- T1 returns 2 instead of 1.
- T2 finds no such line.
- T3's first call returns 3 instead of 2.
- Both nodes of T4 return 2 instead of 0.
- T6 returns 2 instead of 1.
- T7 finds the archived id live.
- In T8 the base never reads the archive, so the held read is never reached and the first assertion fails; the test does not wait for ever, because it also ends when the seed ends.
- T5 and T9 describe what the base does too.

**Existing test edited (Q-4):** `test_ad605_enhanced_embedding.py::TestStoreUsesEnrichedDocument::test_seed_uses_prepare_document` builds the class with `__new__` and so has no archive state. `seed()` would take the missing attribute for an archive that cannot be read, and add nothing. One line gives the double the state "absent". It is the only such double that calls `seed()` (section 15).

## 6. Mutation table

Each Old text is on one line and occurs exactly once in its file after the commit.

One command for every row: `PY -m pytest tests/test_bf1018_s3_seed_leaves_archived_episodes.py -q -n 0`.

**In `src/probos/cognitive/episodic.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 the archive lookup removed | `if archive is not None:  # BF-1018 slice 3: None is delete mode without an archive file` | `if False:` | T1, T2, T3, T4 read-raises, T6, T7, T8: 7 |
| M2 the answer comes too late for the add | `episodes = [ep for ep in episodes if ep.id not in archived_ids]` | `pass` | T1, T2, T3, T6, T7: 5 |
| M3 the existing-id check removed | `existing_ids = set(result["ids"])` | `pass` | T1, T2, T3, T5, T7, T8: 6 |
| M4 no lock from the lookup to the add | `async with self._get_store_write_lock():  # BF-1018 slice 3: nothing is archived between the lookup and the add` | `if True:` | T8: 1 |
| M5 the failure path seeds anyway | `return 0  # BF-1018 slice 3: an archived id must not pass for a new one` | `pass` | T4 2: 2 |
| M6 the delete-mode branch removed | `if archive is not None:  # BF-1018 slice 3: None is delete mode without an archive file` | `if True:` | T5: 1 |
| M7 the INFO line removed | `logger.info("BF-1018: episode seed added %d, skipped %d archived and %d already live", seeded, len(archived_ids), len(existing_ids))` | `pass` | T2: 1 |
| M8 a restored episode counts as archived | `archived_ids -= existing_ids  # a restored episode is live and keeps its archive row: it counts as live` | `pass` | T2: 1 |
| M9 the warning does not say what happened | `"BF-1018: the episode archive could not be read; none of the %d offered episode(s) was seeded",` | `"%d",` | T4 2: 2 |
| N1 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |
| N2 control | `_FTS_RECONCILE_PAGE = 500` | `_FTS_RECONCILE_PAGE = 500  # control` | 0 |

Why some cells read as they do:
- **M2 stands for "the lookup runs after the add"**: in one line the same outcome is that the add does not use the answer. T8 stays green, because its episode is live at the check.
- **M1 leaves one node of T4 green**: an archive that did not start already raises in `_archive_or_none()`, before the mutated line.
- **M3 relies on Chroma's documented rule** that `add` ignores an id that exists and raises nothing, so the call counts ids it did not add.
- **An await between the existing-id check and the add is not a row.** Under the lock it changes nothing that a test could see: every writer that moves an id in or out of the live store waits for the lock. A stop of the vessel does not take it, and then the add fails and the count is 0, with or without the await. M4 is the row for that property: it is the literal order of 2026-12-24 without the lock, and T8 kills it.

## 7. Focused commands

**F0, on the staged C1 tree** (`PY -m pytest <files> -q -n 0`):
- `tests/test_bf1018_s3_seed_leaves_archived_episodes.py tests/test_ad605_enhanced_embedding.py tests/test_participant_index.py tests/test_ad1340_s2b_eviction_locking.py tests/test_ad1340_s2b_restore.py tests/test_bf656_boot_log_hygiene.py`

**F1, on the staged C1 tree**, the groups below, one line at a time. A name `x` stands for `tests/test_x.py`.

Groups 01 to 04 read `episodic.py` or `warm_boot.py` as text or AST, or hold a row for them. Groups 05 to 08 call `seed()`, its callers or warm boot. Groups 09 to 17 are the archive, eviction, decay, erasure, the doubles made with `__new__`, and real boots. Groups 18 to 37 scan the whole package, or the whole test tree, by glob.

```text
01: ad1346_admission_store_census ad1346_admission_store_family_census ad1346_admission_file_write_census ad1346_admission_store_writes ad1346_admission_effect_census
02: bf984_recall_gate_coverage bf984_rebuild_binding ad1426_s2_episode_contradictions ad593_pruning_acceleration self_monitoring
03: ad541b_reconsolidation ad1360_s2b_direct_producer_guard bf938_episode_source_guard ad1340_s2b_restore_route ad1346_admission_service
04: ad1270b_architecture_fitness ad1270b_seam_contracts ad1343_seam_registry ad1343_stop_seam_inventory layer_boundaries
05: knowledge_store episodic_chromadb ad605_enhanced_embedding participant_index ad567b_anchor_recall
06: ad1360_s1_cycle_trace ad1375_s1b_recall_and_practice ad1426_s4_corroboration_tool ad1427_s2b1_settle_and_retraction_rule bf1043_s2_episode_source_default
07: bf657_local_embedding_fallback bf938_ad607_binding bf938_ad607_recall_gate bf992_boot_camp_episode_owner bf992_drift_skipped_rows
08: bf992_slot_id_readers ad582_memory_probes bf1129_s2_failed_judge_in_tier_2_probes ad566a_qualification_harness bf656_boot_log_hygiene
09: ad1340_s1_archive_store ad1340_s1_erasure ad1340_s1_eviction ad1340_s1_restore_reset ad1340_s2a_archive_lookup
10: ad1340_s2a_lookup_route ad1340_s2b_archive_reads ad1340_s2b_eviction_locking ad1340_s2b_restore ad541f_eviction_audit
11: bf902_fts_reconciliation bf905_erasure_live_scan erasure_manager ad873_episode_decay bf1018_vessel_clock
12: bf1018_s2_record_a_past_stasis bf907_trust_identity dreaming bf932_d1_dream_yields ad598_importance_scoring
13: ad590_composite_score_floor ad591_quality_aware_budget ad584c_scoring_rebalance ad603_anchor_recall_composite_scoring ad1037_affect_capture
14: episodic bf155_temporal_merge combo_a_ad655_contrastive episode_clustering ad821_hnsw_sync_threshold
15: ad818_schema_versions ad818a_paginated_migrations ad818a2_paginated_migrations ad819_rebuild_episodic ad585_tiered_knowledge
16: runtime bf1002_full_dream_complete_event bf919_archive_isolation ad1270a_startup_receipts persistent_identity
17: finalize bf923_episodic_recall_callers semantic_knowledge bf950_oracle_result_age ad1270_boot_camp_repair_a1
18: ad1346_admission_egress_census ad1346_admission_egress_sinks ad1346_admission_build_test_sink ad1346_admission_subprocess_plumbing ad1346_admission_ticket_issue
19: ad1346_admission_ticket_sinks ad1346_admission_ticket_offers ad1346_admission_tickets ad1346_admission_shadow_recorder ad1346_identity_service
20: ad1135_provider_setup ad1137_doctor ad1156_plan_mode_learning ad1156_plan_mode_scope ad1180_agentic_disposition
21: ad1234_captain_card_contract ad1248_slice_b ad1248_slice_c_one_shape ad1256_store_registry ad1265_backup_coverage
22: ad1270_night_orders_recall ad1270_boot_camp_tracker_retired ad1270e2g_crew_models ad1270f_codebase_index_memo ad1270f_phantom_helper_memo
23: ad1271_scaffolding_is_not_work ad1287_slot_qualification ad1288_s1_commission_chain ad1299_s1b_repair_evidence_store ad1299_s2a_approval_chain
24: ad1302_s1_claim_currency ad1320_agentic_budget_awareness ad1326_procedure_challenger ad1328_s1_policy_evaluation ad1328_s2a_startup_and_doctor
25: ad1337_per_run ad1337_reflect_route ad1337_render_seam ad1337_secret_masking ad1344_constitution_write_refusal
26: ad1270f_shutdown_grace ad1195_eventlog_pair_freeze ad1341_s1_promotion ad1341_s1_reset_and_erase ad1341_s2_inherited_label
27: ad1341_s3_erasure_cascade ad1341_s3_veto_store ad1341_s4_exit_note_erasure ad1341_s5_continuous_promotion ad1341_s6_clean_slate
28: ad1341_s6_records_snapshot ad1355_birth_chamber_removed ad1337_executor_seam ad1374_s2b_session_trace ad1378_s0_turn_provenance
29: ad1378_s1_boundaries ad1378_s2_boundaries ad1378_s2_lesson_service ad1427_s2b3_episode_citations ad1428_s2_credit_census
30: ad1433_eventtype_declarations ad620_clearance_model ad680_public_runtime_api ad722_avatar_telemetry ad738g_kokoro_voice
31: ad742a_vision_fast_tier ad747_conversation_config bf1030_process_timing_marker bf1073_challenge_tag_and_backlinks bf791_bf792_bypass_egress
32: bf810_811_consumers bf875_mcp_inbound_auth bf877_unapproved_design_is_refused bf892_spawn_env_guard bf908_crew_scope_token
33: bf925_guard_names bf927_boot_claims bf781_isolation_claims bf941_cold_start_detector bf949_notebook_reader_identity
34: bf987_drain_prunes_finished_tasks events phantom_api_precheck_kwargs bf926_config_readers bf906_acm_commissioning
35: codebase_index bf880_codebase_index_test_discovery bf_codebase_index_config_models ad833_grounding_gate medical_team
36: ad1270e2e_operations_models ad1270e2f_knowledge_models ad1270e2h_emergence_models ad1270e2i_agentic_models ad1375_s1a_conclusions_and_census
37: ad1270f_impact_selector ad1270f_duration_scheduler ci_shards ad1391_map_capture run_test_gate
```

Then `PY scripts/check_architecture_principles.py`.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_bf1049_progress_entry_sections.py tests/test_codebase_index.py -q -n 0`.

**What could move, and why it should not:**

| Pin on `cognitive/episodic.py` | Why it stays |
|---|---|
| SQL-write census (`tests/fixtures/ad1346_store_census.py:259`) and ChromaDB-write census (`ad1346_store_family_census.py:142`) | Both hold a row for `EpisodicMemory.seed`. Its one `INSERT` and its one `add(ids=...)` stay in that function. No new SQL string and no new call with an `ids` keyword that writes. This is why the locked part is not moved into a helper: a helper would need rows of its own. |
| `test_bf984_recall_gate_coverage.py:63-196` | Classifies public methods by return annotation; `seed()` still returns `int`. |
| `test_ad1340_s2b_restore_route.py:576-588` | Counts calls to `restore_from_archive` and `get_records` over the package. `seed()` calls neither; `archived_keys` is not counted. |
| `test_ad1340_s1_erasure.py:525-532` | Looks for `EvictionDisposition.ERASE` over the package; none is added. |
| `test_ad1360_s2b_direct_producer_guard.py:28`, `test_bf938_episode_source_guard.py:35` | Keyed by function and expression, both in other functions. |
| `test_ad1426_s2_episode_contradictions.py:517`, `test_ad541b_reconsolidation.py:681` | AST of `link_contradiction` and of `store`. |
| `test_ad593_pruning_acceleration.py:117`, `test_self_monitoring.py:746` | Literals (two and one) that stand outside `seed()`. |
| `test_ad1346_admission_service.py:669` | A list of modules that import the admission package; no import changes. |
| `srp-size` (`docs/development/architecture-baseline.yaml:554`) | `EpisodicMemory` is already recorded with both triggers, `lines` and `methods`. The triggers are compared, not the counts. No method is added. |
| `docs/development/bf-mutation-corpus-v1.json:1044` | Its search text is one line of `_reconcile_fts_index`, which is not touched. |

**Pins on `warm_boot.py`:** the file is not changed. The file-write census has a row for it (`ad1346_file_write_census.py:237`), and `docs/development/seams/p0-manifest.yaml:96` names `WarmBootService.restore`.

**Globs over the test tree** (`ad1248_slice_c_one_shape`, `ad1270e2g_crew_models`, `ad1270f_shutdown_grace`, `bf987_drain_prunes_finished_tasks`) see the new test file: it uses no `fast_teardown`, no loop around a `gather`, no literal path of `config.py` and no crew-execution key set.

**A design choice for pins:** one docstring sentence is extended and no docstring is added. The new statements stand before the old ones of `seed()`, which could not be avoided; no pin reads `seed()` by statement index or line.

**Gate:** one canonical broad gate, run by the orchestrator after C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

1. After `seed()` returns, no id that has an archive row is live, unless it was live before the call.
2. That holds when an eviction, a restore, an erase or a `store()` runs at the same time.
3. An id that is live is never altered by `seed()`.
4. When the archive cannot be read, nothing is added, one WARNING is written and warm boot goes on.
5. With no archive, the result is that of the base.
6. No code path takes the store write lock twice: neither caller of `seed()` holds it, and nothing inside the locked part takes it.
7. The INFO line's three numbers add up to the ids offered whenever the add succeeded.
8. The index rows (FTS, participants) are written for the added ids only.
9. `restore_from_archive()` still makes an archived id live, and a later `seed()` leaves it alone.
10. The one line added to the existing test gives the double a state and changes no assertion.

**The consumer that must accept this change:** `WarmBootService.restore()` step 5 (`src/probos/warm_boot.py:217-225`); then the dream pass's Step 12.

## 9. Implementation

### Q-1: `src/probos/cognitive/episodic.py` (base `:1913`)

SEARCH:
```python
        already exist in the collection.  Returns count of episodes seeded.
        """
```
REPLACE:
```python
        already exist in the collection and, from BF-1018 slice 3 (#1927), those the
        AD-1340 archive holds: only ``restore_from_archive`` makes an archived episode
        live again. When the archive cannot be read, nothing is seeded.  Returns count
        of episodes seeded.
        """
```

### Q-2: `src/probos/cognitive/episodic.py` (base `:1924`)

SEARCH:
```python
        # Check which IDs already exist
        existing_ids: set[str] = set()
        try:
            all_ids = [ep.id for ep in episodes]
            result = self._collection.get(ids=all_ids)
            if result and result["ids"]:
                existing_ids = set(result["ids"])
        except Exception:
            logger.debug("Checking existing episode IDs failed", exc_info=True)

        for ep in episodes:
            if ep.id in existing_ids:
                continue
            batch_ids.append(ep.id)
            batch_docs.append(self._prepare_document(ep))
            batch_metas.append(self._episode_to_metadata(ep))
            seeded += 1

        if batch_ids:
            try:
                self._collection.add(
                    ids=batch_ids,
                    documents=batch_docs,
                    metadatas=batch_metas,
                )
            except Exception as e:
                logger.warning("Seed batch add failed: %s", e)
                seeded = 0
```
REPLACE:
```python
        all_ids = [ep.id for ep in episodes]
        async with self._get_store_write_lock():  # BF-1018 slice 3: nothing is archived between the lookup and the add
            # BF-1018 slice 3 (#1927): an archived episode stays archived. The knowledge store keeps a copy of it, and
            # warm boot offers those copies at every start.
            archived_ids: set[str] = set()
            try:
                archive = self._archive_or_none()
                if archive is not None:  # BF-1018 slice 3: None is delete mode without an archive file
                    archived_ids = {key[0] for key in await archive.archived_keys(all_ids)}
            except Exception:
                logger.warning(
                    "BF-1018: the episode archive could not be read; none of the %d offered episode(s) was seeded",
                    len(episodes), exc_info=True,
                )
                return 0  # BF-1018 slice 3: an archived id must not pass for a new one

            # Check which IDs already exist
            existing_ids: set[str] = set()
            try:
                result = self._collection.get(ids=all_ids)
                if result and result["ids"]:
                    existing_ids = set(result["ids"])
            except Exception:
                logger.debug("Checking existing episode IDs failed", exc_info=True)

            archived_ids -= existing_ids  # a restored episode is live and keeps its archive row: it counts as live
            episodes = [ep for ep in episodes if ep.id not in archived_ids]
            for ep in episodes:
                if ep.id in existing_ids:
                    continue
                batch_ids.append(ep.id)
                batch_docs.append(self._prepare_document(ep))
                batch_metas.append(self._episode_to_metadata(ep))
                seeded += 1

            if batch_ids:
                try:
                    self._collection.add(
                        ids=batch_ids,
                        documents=batch_docs,
                        metadatas=batch_metas,
                    )
                except Exception as e:
                    logger.warning("Seed batch add failed: %s", e)
                    seeded = 0
        logger.info("BF-1018: episode seed added %d, skipped %d archived and %d already live", seeded, len(archived_ids), len(existing_ids))
```

### Q-3: `tests/test_bf1018_s3_seed_leaves_archived_episodes.py` (new file)

```python
"""BF-1018 (#1927), slice 3: seed() leaves an archived episode in the archive.

At every start warm boot offers the knowledge store's episode copies to ``EpisodicMemory.seed()``. Before this slice a
copy of an archived episode became live again, and the next dream pass archived it once more. Here a real memory with
a real archive, audit and sidecars runs on ``tmp_path`` (the rig of ``test_ad1340_s1_eviction.py``). Every test states
its premise first. No test sleeps: the held read is an event the test sets.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.episode_archive import ARCHIVE_FILENAME
from probos.cognitive.memory_probes import _cleanup_test_episodes, _seed_test_episodes
from probos.config import KnowledgeConfig, SystemConfig
from probos.knowledge.store import KnowledgeStore
from probos.types import EpisodeStoreOutcome
from probos.warm_boot import WarmBootService
from tests.test_ad1340_s1_eviction import (
    _archive_rows,
    _audit_rows,
    _episode,
    _ids,
    _memory,
    _raw,
    _Rig,
    _sidecar_counts,
)
from tests.test_ad1340_s1_restore_reset import _cancel_all, _ObservedLock

_LOGGER = "probos.cognitive.episodic"
_WARM_BOOT_LOGGER = "probos.warm_boot"
_DECAY = "activation_decay"
_UNREADABLE = "BF-1018: the episode archive could not be read; none of the 3 offered episode(s) was seeded"


def _live(rig: _Rig) -> set[str]:
    return set(_raw(rig.em, _ids(6))["ids"])


async def _store(rig: _Rig, *numbers: int) -> None:
    for i in numbers:
        assert await rig.em.store(_episode(i)) is EpisodeStoreOutcome.STORED
    assert {_episode(i).id for i in numbers} <= _live(rig)  # premise: live


async def _archive(rig: _Rig, *numbers: int) -> None:
    """Store these episodes, then let an eviction move them to the archive, as a dream pass does."""
    await _store(rig, *numbers)
    ids = [_episode(i).id for i in numbers]
    assert await rig.em.evict_by_ids(ids, reason=_DECAY) == len(ids)
    assert not set(ids) & _live(rig)  # premise: no longer live ...
    assert set(ids) <= {row["episode_id"] for row in _archive_rows(rig.root)}  # ... and in the archive


def _messages(caplog: pytest.LogCaptureFixture, logger: str, level: int) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == logger and r.levelno == level]


def _seed_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [line for line in _messages(caplog, _LOGGER, logging.INFO) if line.startswith("BF-1018: episode seed")]


def _change_archive_file(root: Path, sql: str) -> None:
    with contextlib.closing(sqlite3.connect(root / "chroma" / ARCHIVE_FILENAME, timeout=5)) as connection:
        connection.execute(sql)
        connection.commit()


async def _reached(event: asyncio.Event, task: asyncio.Task[Any]) -> bool:
    """Wait until ``event`` is set or ``task`` has ended, whichever comes first."""
    waiter = asyncio.create_task(event.wait())
    await asyncio.wait({waiter, task}, return_when=asyncio.FIRST_COMPLETED, timeout=10)
    waiter.cancel()
    return event.is_set()


async def test_only_an_episode_that_is_neither_live_nor_archived_is_seeded(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _store(rig, 0)
        await _archive(rig, 1)
        live_record, archive_rows = _raw(rig.em, ["ep-000"]), _archive_rows(rig.root)

        assert await rig.em.seed([_episode(0), _episode(1), _episode(2)]) == 1

        assert _live(rig) == {"ep-000", "ep-002"}
        assert _raw(rig.em, ["ep-000"]) == live_record
        assert _archive_rows(rig.root) == archive_rows
        assert _sidecar_counts(rig.root, "ep-001") == {"fts": 0, "activation": 0, "participants": 0}
        added = _sidecar_counts(rig.root, "ep-002")
        assert added["fts"] == 1 and added["participants"] > 0


async def test_one_line_gives_the_counts_and_a_restored_episode_counts_as_live(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _store(rig, 0)
        await _archive(rig, 1, 2, 3)
        await rig.em.restore_from_archive("ep-003")
        assert "ep-003" in _live(rig)  # premise: live again ...
        assert "ep-003" in {row["episode_id"] for row in _archive_rows(rig.root)}  # ... and its archive row is kept
        caplog.set_level(logging.INFO, logger=_LOGGER)
        caplog.clear()

        await rig.em.seed([_episode(i) for i in range(5)])

        assert _seed_lines(caplog) == ["BF-1018: episode seed added 1, skipped 2 archived and 2 already live"]
        assert _live(rig) == {"ep-000", "ep-003", "ep-004"}


async def test_a_second_seed_of_the_same_list_adds_nothing(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 2)
        offered = [_episode(i) for i in range(3)]

        assert await rig.em.seed(offered) == 2
        assert await rig.em.seed(offered) == 0

        assert _live(rig) == {"ep-000", "ep-001"}
        assert _sidecar_counts(rig.root, "ep-000")["fts"] == 1


@pytest.mark.parametrize("failure", ["not-started", "read-raises"])
async def test_an_archive_that_cannot_be_read_seeds_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, failure: str,
) -> None:
    """Two real failures of the real archive: its start refuses a schema number it does not know, or its table is gone."""
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 0)
        await _store(rig, 1)
    if failure == "not-started":
        _change_archive_file(tmp_path, "PRAGMA user_version = 99")

    async with _memory(tmp_path, "archive") as rig:
        assert rig.em.archive_available is (failure == "read-raises")  # premise
        if failure == "read-raises":
            _change_archive_file(tmp_path, "DROP TABLE episode_archive")
        assert _live(rig) == {"ep-001"}  # premise
        caplog.set_level(logging.INFO, logger=_LOGGER)
        caplog.clear()

        assert await rig.em.seed([_episode(i) for i in range(3)]) == 0

        assert _live(rig) == {"ep-001"}
        assert _messages(caplog, _LOGGER, logging.WARNING) == [_UNREADABLE]
        assert _seed_lines(caplog) == []


async def test_delete_mode_without_an_archive_seeds_as_before(tmp_path: Path) -> None:
    """A known limit: delete mode keeps no record of what it removed, so a copy of it comes back."""
    async with _memory(tmp_path, "delete") as rig:
        await _store(rig, 0)
        offered = [_episode(0), _episode(1)]

        assert await rig.em.seed(offered) == 1
        assert await rig.em.evict_by_ids(["ep-001"], reason=_DECAY) == 1
        assert not (tmp_path / "chroma" / ARCHIVE_FILENAME).exists()  # premise: no archive
        assert await rig.em.seed(offered) == 1

        assert _live(rig) == {"ep-000", "ep-001"}


async def test_an_archive_from_an_earlier_mode_is_still_read_in_delete_mode(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _archive(rig, 0)

    async with _memory(tmp_path, "delete") as rig:
        assert rig.em.archive_available  # premise: the file from archive mode is in use, for ERASE

        assert await rig.em.seed([_episode(0), _episode(1)]) == 1

        assert _live(rig) == {"ep-001"}


def _warm_boot(store: KnowledgeStore, episodic_memory: Any) -> WarmBootService:
    return WarmBootService(
        knowledge_store=store,
        trust_network=SimpleNamespace(),
        hebbian_router=SimpleNamespace(),
        episodic_memory=episodic_memory,
        workflow_cache=None,
        config=SystemConfig(),
        register_designed_agent_fn=AsyncMock(),
        create_designed_pool_fn=AsyncMock(),
        add_skill_to_agents_fn=AsyncMock(),
        qa_reports={},
        pools={},
    )


async def test_a_warm_boot_leaves_an_archived_episode_in_the_archive(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """The live case, from end to end: one run archives an episode, and the next start is offered its copy."""
    store = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
    await store.initialize()
    for i in range(3):
        await store.store_episode(_episode(i))
    assert {episode.id for episode in await store.load_episodes()} == set(_ids(3))  # premise: a copy of each

    async with _memory(tmp_path, "archive") as rig:  # the run before
        await _archive(rig, 0)
        await _store(rig, 1)

    async with _memory(tmp_path, "archive") as rig:  # the next start
        audited = _audit_rows(rig.root)
        assert [row["episode_id"] for row in audited] == ["ep-000"]  # premise: archived once
        caplog.set_level(logging.INFO, logger=_WARM_BOOT_LOGGER)

        await _warm_boot(store, rig.em).restore()

        assert _live(rig) == {"ep-001", "ep-002"}
        assert "Warm boot restored: episodes(1)" in _messages(caplog, _WARM_BOOT_LOGGER, logging.INFO)
        assert await rig.em.evict_by_ids(["ep-000"], reason=_DECAY) == 0  # the next dream pass finds nothing to archive
        assert _audit_rows(rig.root) == audited


async def test_an_episode_archived_while_the_archive_is_read_stays_archived(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The lookup has answered "not archived" for a live episode, and an eviction of that episode starts. The eviction
    waits for the seed, so the seed still sees the episode live and leaves it alone."""
    async with _memory(tmp_path, "archive") as rig:
        em = rig.em
        await _store(rig, 0)
        lock = _ObservedLock()
        em._store_write_lock = lock  # test-only private access: the store write lock, observed
        archive = em._episode_archive  # test-only private access
        assert archive is not None  # premise
        read = archive.archived_keys
        answered, release = asyncio.Event(), asyncio.Event()

        async def _held(episode_ids: Sequence[str]) -> Any:
            keys = await read(episode_ids)
            answered.set()
            await release.wait()
            return keys

        monkeypatch.setattr(archive, "archived_keys", _held)
        seed: asyncio.Task[Any] = asyncio.create_task(em.seed([_episode(0)]))
        tasks = [seed]
        try:
            assert await _reached(answered, seed)
            evict: asyncio.Task[Any] = asyncio.create_task(em.evict_by_ids(["ep-000"], reason=_DECAY))
            tasks.append(evict)
            # The eviction meets the seed's lock. Were there none, it would run to its end here.
            await asyncio.wait({lock.contended, evict}, return_when=asyncio.FIRST_COMPLETED, timeout=10)
            release.set()
            assert await asyncio.wait_for(seed, timeout=10) == 0
            assert await asyncio.wait_for(evict, timeout=10) == 1
        finally:
            release.set()
            await _cancel_all(tasks)

        assert _live(rig) == set()
        assert [row["episode_id"] for row in _archive_rows(rig.root)] == ["ep-000"]


async def test_a_probe_seeds_its_constant_ids_again_after_its_cleanup(tmp_path: Path) -> None:
    """The other caller of seed(): a recall probe uses the same ids in every run and erases them afterwards."""
    async with _memory(tmp_path, "archive") as rig:
        for _ in range(2):
            ids = await _seed_test_episodes(rig.em, [_episode(0)])
            assert _live(rig) == {"ep-000"}
            assert await rig.em.evict_by_ids(ids, reason=_DECAY) == 1  # premise: archived while the probe ran
            await _cleanup_test_episodes(rig.em, ids)
            assert _archive_rows(rig.root) == []
```

### Q-4: `tests/test_ad605_enhanced_embedding.py` (base `:156`)

SEARCH:
```python
        em._participant_index = None

        ep = _make_episode(
            user_input="seeded episode",
```
REPLACE:
```python
        em._participant_index = None
        em._archive_state = "absent"  # BF-1018 slice 3 (#1927): seed() asks whether there is an archive to read

        ep = _make_episode(
            user_input="seeded episode",
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1927 (YYYY-MM-DD), BF-1018 slice 3 -- a start no longer brings archived episodes back to live memory.**
- **Cause.** At every start warm boot offers up to 1,000 episode copies from the knowledge store to `EpisodicMemory.seed()`, which skipped only the ids that were live. An episode that a dream pass had archived became live again as a copy with fewer fields, and the next passes archived it once more. All 363 episodes archived on 2026-12-24 were such repeats.
- **Change.** `seed()` looks the ids up in the episode archive first and leaves the archived ones there. It holds the store write lock from that lookup to the add, so an episode archived in between is not brought back either. Only `restore_from_archive`, the Captain's route, makes an archived episode live. When the archive cannot be read, nothing is seeded and one warning says so. A new line gives the counts: `BF-1018: episode seed added N, skipped A archived and L already live`. Restart; no UI change, no new setting. Pruning, the knowledge store and the archive schema are unchanged. Tests: `tests/test_bf1018_s3_seed_leaves_archived_episodes.py`. Contract `prompts/bf-1018-s3-a-start-never-makes-an-archived-episode-live-again.md`.
- **What to expect.** Copies that an earlier build brought back are still live, about 600 of them. The first run on this build archives them again, in passes of up to 10%, and after that they stay in the archive.
- **Not in this slice.** Delete mode keeps no archive, so a deleted episode still comes back from its copy. An erased episode whose copy is left in the knowledge store does too (#1568).

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1927 -- BF-1018 slice 3: only a restore makes an archived episode live (YYYY-MM-DD, #1927)
- **The rule.** `EpisodicMemory.seed()` never adds an id that the episode archive holds. `restore_from_archive` is the one way back to live memory. A new bulk path into the live store has to keep the same rule.
- **Under the store write lock.** The lookup, the check for live ids and the add run under one hold of that lock. The order alone was not enough: an episode that is live at the lookup and archived while the lookup is awaited would pass both checks.
- **When the archive cannot be read, nothing is seeded.** The copies stay in the knowledge store for the next start. Seeding them would undo the archive's work without a trace.
- **Rejected.** Filtering in warm boot, which leaves the rule to each caller; ending the episode warm boot, which still fills a new or lost store; deleting the knowledge store's copy at archiving, which makes two stores depend on each other.

```

## 10. PR paragraph

> **A start leaves archived episodes in the archive (Refs #1927, BF-1018 slice 3).** At every start warm boot offers up to 1,000 episode copies from the knowledge store to `EpisodicMemory.seed()`. It skipped only live ids, so copies of archived episodes became live again and the dream pass archived them once more: 363 of 363 on 2026-12-24. `seed()` now looks the ids up in the archive first, and holds the store write lock from that lookup to the add, so an eviction in between cannot slip past. When the archive cannot be read it seeds nothing, logs one warning and returns 0. One INFO line gives the counts. With no archive (delete mode) it behaves as before. The Captain's restore route does not use `seed()` and is unchanged. Pruning, the knowledge store, the archive schema and all settings are unchanged. One existing test double gets the archive state it lacked. On the first start about 600 copies from earlier starts are still live; the next passes archive them once more, and they then stay there.

## 11. What this does not change

- Pruning: the age gate, the threshold, the 10% share, both tiers and their settings.
- `src/probos/warm_boot.py`, the knowledge store and its files, and who reads them.
- The archive's schema, its rows and its lookups; `restore_from_archive` and its route.
- The FTS and participant inserts of `seed()`, which still run after the add and without the lock.
- What an erased episode's leftover file does at the next start (#1568).
- Delete mode without an archive file.
- Episodes that an earlier build made live again: they are not removed by this slice.
- `MockEpisodicMemory`.

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none: BF-1018 is an existing number and gets no new row |
| AD ledger | regenerated in C2 by `PY scripts/gen_ad_ledger.py` |
| #1927 | stays for the live checks; the orchestrator records the merge, the correction of check 1 (P3) and the pre-registration there |

**Known limit, for one line in the #1927 comment (injected reach only): recall probes on a vessel whose archive did not start.**
- **What.** The memory probes ignore the count that `seed()` returns (`memory_probes.py:72`). With an archive that cannot be read, a probe now runs without its episodes and scores the agent 0 instead of reporting "not measured". On the base the episodes were seeded in that state.
- **Reach.** Only while the archive cannot be read, which already logs a WARNING at every start. No retained live log holds that line.
- **Smallest repair, if it is ever seen.** Let `seed()` raise in that case: warm boot catches it and logs its own line, and a probe's `run()` turns it into an error result. A check for "0 seeded" in the probe helper would be wrong, because two agents' probes share their ids.

## 13. Acceptance criteria

1. Red-before: the new file 8 failed and 2 passed; `test_ad605_enhanced_embedding.py` with Q-4 all green.
2. After C1 the new file passes with 10 nodes, and `test_ad605_enhanced_embedding.py` passes whole.
3. Every mutant's red count equals its cell; the two controls are green.
4. F0, F1 and F2 are green, and no existing test other than the one of Q-4 was edited.
5. `PY scripts/check_architecture_principles.py` reports nothing new.
6. The broad gate is green on the final tree, with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
8. Live: the three checks of section 4, pre-registered before the first start on this build.

**Counts for the build script:** 6 blocks (Q-1 to Q-4, Q-K1, Q-K2): 5 SEARCH/REPLACE and 1 new file. Paths per commit: C0 1, C1 3, C2 2 (plus generated ledger files when they change). New test functions 9, nodes 10. Existing tests edited 1. Mutants 9, controls 2. Red-before 8 of 10. F0 groups 1 (6 files); F1 groups 37 (185 files). Q-1 and Q-2 are in one file and do not overlap; any order gives the same file.

## 14. Verified Against Codebase (2026-12-25)

`git rev-parse HEAD` in this worktree: `3c85daf087c580a5c0369ea09e4a692641309e69`; `git status --short` was empty before this file.

| Claim | Evidence |
|---|---|
| Warm boot loads and seeds | `warm_boot.py:217-225`; its line `:259`; called from `startup/cognitive_services.py:602-619` |
| Up to 1,000 copies | `config/system.yaml:770-775`; `knowledge/store.py:176-214` loads the newest by timestamp |
| The copies omit fields | `knowledge/store.py:156-168` |
| `seed()` today | `episodic.py:1908-1982`; the only awaits follow the add (`:1960`, `:1964`, `:1978`) |
| The lookup | `episode_archive.py:583-601`; group size `:70`; primary key `:88`; the read without a lock, typed at a stop, `:304-324` |
| The archive's states | `episodic.py:2794-2825`; an unknown schema number is refused, `episode_archive.py:473-477` |
| Who holds the store write lock | `store()` `episodic.py:2088-2089`; erase `:3038`; restore `:3209`; dream eviction `:3357-3361`; `_remove_from_live` says that every caller holds it `:2956`; the lock is made lazily `:2042-2050` |
| Lock order | store write lock, then the archive's own: `episode_archive.py:451-455` |
| A restore keeps the archive row and does not use `seed()` | `episodic.py:3181-3224`, live add `:3259` |
| Candidates of a pass come from the live collection | `dreaming.py:1698-1723`; `episodic.py:3380-3386` |
| Eviction of an id that is not live is a no-op | `episodic.py:3362-3364` |
| Stop clears the collection before it ends the archive | `episodic.py:1805-1828` |
| Probe ids are constant and cleanup is an ERASE | `memory_probes.py:285`, `:451`, `:460`, `:604`, `:800`, `:937`; `:81-86` |
| The probes' run() turns an exception into an error result | `memory_probes.py:264-269` |
| The test double without an archive state | `test_ad605_enhanced_embedding.py:148-163` |
| The rig, its proxies and the observed lock | `test_ad1340_s1_eviction.py:62-171`; `test_ad1340_s1_restore_reset.py:413-418`, `:711-724` |
| How a warm boot service is built in tests | `test_bf656_boot_log_hygiene.py:105-132` |
| The AD-1390 candidate does not touch `seed()` | Its blocks in `episodic.py` are Q-32 to Q-39, at `:19`, `:1388`, `:1506`, `:1829`, `:2048`, `:4250`, `:4346` and `:4405`. A Grep of its contract for `seed(` and `archived_keys` finds nothing. `:1829` is in `stop()`, and `:2048` is the end of `_get_store_write_lock()`, whose text stays. |
| The archived and restored counts of section 1 | `probos.log:4009-4030`, `:4661-4682`, `:14745-14766`, `:15859`, `:19246`; `probos.log.1:18764-18785`, `:21307-30112`, `:32801-35476`, `:36896-38209` |

**Executed while drafting:** read-only commands only: `git status`, `git rev-parse`, `git log`, `git ls-files`, `gh issue view 1927`, `ls`, `grep -rl`, Grep and Read over this worktree, the AD-1390 and BF-1047 contracts and the live logs, and one web search. No pytest, no import of the package, no script. The bridge denied Python scripts, so no scratch file was made. Every count above is from reading.

**How the windows were found:** Grep over `tests`, `scripts`, `src`, `docs/development`, `config` and `ui/src` for (1) `episodic\.py|warm_boot\.py`, (2) `getsource`, `__file__` and `signature` reads of the two modules, (3) `\.seed\(` and `\.seed\b`, (4) `EpisodicMemory\.__new__`, (5) `WarmBootService|warm_boot|load_episodes\(`, (6) `rglob\(|walk_packages|iter_modules|ls-files|src_sources`, (7) reads of the whole test tree. Every file of (1), (2), (4) and (5) that runs or parses the two modules is in F0 or F1, and so is every caller of (3) on an episodic memory. For (6) the package scanners of the BF-1047 S2a window were taken over.

**Left to the broad gate:** about 90 more files that build an `EpisodicMemory` for recall or boot a runtime and never call `seed()` with an archived id.

## 15. Absence Verified (2026-12-25)

```
CLAIM: seed() of the episodic memory has two production callers
RUN:   Grep `\.seed\(` over *.py, *.ts and *.tsx of the worktree, then `\.seed\b|"seed"|def seed\b` over src, scripts, tests, ui/src
FOUND: src: warm_boot.py:222, memory_probes.py:72; the definitions in episodic.py and episodic_mock.py; scripts and
       ui/src: no call. The other `seed` hits in src are work-item and personality seeds.
HOLDS: yes

CLAIM: nothing parses the seed, warm-boot or `Standard pruned` lines
RUN:   Grep `Standard pruned|Warm boot restored|Seed batch add failed|Checking existing episode IDs` over src, scripts, tests, ui/src
FOUND: the writers only: dreaming.py:1726, warm_boot.py:259, episodic.py:1932 and :1950
HOLDS: yes, for the repository

CLAIM: one double made with __new__ calls seed()
RUN:   Grep `EpisodicMemory\.__new__` over tests, read against the list of seed() callers in tests
FOUND: 13 files use __new__ (one of them on the mock); of those, two also call seed(): test_ad605 on the double (:163), and
       test_ad1375_s1b on started memories (:117, :132, :158, :176; its double is at :193)
HOLDS: yes

CLAIM: neither caller of seed() holds the store write lock
RUN:   Grep `_get_store_write_lock|_store_write_lock` over src
FOUND: episodic.py only
HOLDS: yes

CLAIM: nothing outside episodic.py and episode_archive.py calls archived_keys in the product
RUN:   Grep `archived_keys` over src
FOUND: episode_archive.py:583, :595, :680 and episodic.py:3059-3060
HOLDS: yes

CLAIM: no retained live log holds an archive that failed to start
RUN:   Grep `failed to open at` over the live logs folder
FOUND: none; the same search with other patterns finds lines in probos.log and probos.log.1
HOLDS: yes, for the logs that are kept

CLAIM: the new names and texts are free
RUN:   Grep `BF-1018 slice 3|bf1018_s3|episode seed added|bf-1018-s3` over the worktree
FOUND: none
HOLDS: yes
```

**Not verified:** anything by execution. In particular:
- The time of the lookup at the live size.
- That Chroma's `add` ignores existing ids in the installed version (documented, and M3's cells rest on it).
- That a second connection can drop the archive's table while the archive is in use (T4, node `read-raises`). An existing archive test writes in that state. If the drop fails, the node is an error and not a silent pass.
- Whether the live archive holds a leftover `_qtest_*` row. Such a row would keep a probe episode out for one run, until that run's ERASE removes it. Read-only check: `SELECT COUNT(*) FROM episode_archive WHERE episode_id LIKE '\_qtest%' ESCAPE '\'`.
- That `rebuild-episodic` never brings an archived id back. It is an operator's command that builds a new store, and it does not use `seed()`.
- The size of the leftover set today (599 is 962 less 191 less 172).

## 16. Prior Art and Blind Spots

**Internal.** AD-1340 decided that eviction archives and that only a restore brings an episode back; BF-902 already treats an id that is only in the archive as not live. This slice makes warm boot follow the same rule. Slices 1 and 2 of this issue gave the vessel a clock that leaves out a stasis; they are unchanged.

**External.** The pattern is known from replicated stores: a node that missed a delete hands the old value back. [Apache Cassandra's documentation on tombstones](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html) calls the returned record a zombie and prevents it by keeping a marker of the delete that a repair must read first. Adopted: the archive row is that marker, and `seed()` reads it first. Its expiry of markers is not adopted, since the archive keeps every row. One search; the rest is ProbOS plumbing with no outside analogue, and no reference project was examined.

**Blind spots.**
- The first run on this build still archives hundreds of repeats (P3). Without the correction, check 1 would read as a failure of a change that works.
- The live store starts smaller, by up to about 1,000 episodes. Counts shown to the crew at a start drop with it. Nothing is lost.
- `episodes(0)` in the warm-boot line becomes ordinary and is not a fault.
- Each recall probe writes one more INFO line.
- If the live store is lost and refilled from the knowledge store, archived ids stay in the archive, restored ones included. They can be restored again.
- The lock is also held while the new episodes are embedded. That work blocks the event loop today as well, so no `store()` waits longer than before, except for the lookup.
