# BF-1026 (#1960), slice 1 (candidate cause 1): a grant or a revoke of ambient vision takes effect live

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Status:** Draft v1, for review. Not built. First of the two slices of the batch "ambient vision and the late call greeting" (the second is `prompts/bf-1023-s2-a-call-greeting-the-captain-spoke-over-is-not-saved.md`, #1956).
**Base:** main `b09c9e5be8866d77a445722161d761a784af3c5e`. SEARCH blocks anchor on text; the line numbers are a reading aid only.
**Number:** BF-1026 is the number of #1960. This is a parent-backed slice of that issue. No new number is allocated and no new issue is made.
**Kind:** one slice, three commits (C0 contract, C1 change and tests, C2 trackers).
**Dependencies:** none. Build this slice FIRST; the second contract is built on this one's tip.
**Size:** two product files (about 28 added lines), one new test file (6 functions, 8 nodes), two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`.

**The Captain's standing rules (2026-12-22):**
1. Never pipe long inline Python through PowerShell. Save a `.py` file and run it.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded or retried in another form. Defender settings and exclusions are never changed.

---

## 1. Problem and reach

#1960: the Captain gave a crew member ambient vision while the vessel ran, and the member saw nothing until the next restart. The issue lists four candidate causes. **This slice is cause 1 only.** By reading, on the base:

- `VisionConsumer._observer_agent_ids` (`src/probos/perception/consumer.py:304`) is the set of members who get described frames. Its one writer is `register_observer` (`:392`), and that has one caller in `src/probos`: `startup/finalize.py:6998`, which runs once at startup over the members whose type is `vision_capable`.
- There is no way to take a member out of the set.
- Both routes that change the setting change the callsign registry only: `POST /{agent_id}/vision-capability/approve` (`src/probos/routers/agents.py:1096-1104`) and `POST /{agent_id}/vision-capability/set` (`:1167-1177`, which also writes the override file). Neither touches the running consumer.
- **The revoke half is real in full.** The delivery path (`consumer.py:843-877`) reads the observer set, the frame's agent binding and the member's source binding. It never reads `vision_capable`. So a member whose vision was revoked keeps getting frames in working memory, keeps being named on perception episodes, and keeps being asked for proactive notices, until a restart.
- The notices loop (`consumer.py:888`) goes over every observer, not over the members the frame was delivered to. A frame that is bound to one member therefore asks every other observer to speak about a scene that member was never shown. #1960 does not name this; it is the same set read in the wrong place, and a live grant makes it more common.

**Reach:** ordinary use (the HXI toggle in the service record and in the profile panel). **Severity: P2**: the setting is a privacy control in the revoke direction, and in the grant direction the member truthfully says it cannot see while the HXI says it can.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How does the running consumer learn of the change? | The two routes tell it, through one helper, `_apply_vision_to_observers`. Ranked below. |
| D2 | Which members does a change reach? | Every agent in the live registry with the same `agent_type`. The setting is held per type: `CallsignRegistry.set_vision_capable` (`crew_profile.py:815`) turns the id into a type and flips the profile of the TYPE, `vision_overrides` is keyed by type, and startup registers every agent of a capable type. The live registry already applies the setting to all of them; the consumer now does as well. |
| D3 | An id that is not an observer is revoked | Accepted (`discard`). A member of the type that joined after startup is in the registry and not in the set, so a strict `remove` would answer the Captain's revoke with an error. |
| D4 | Who gets a proactive notice? | Only the members the frame was delivered to (`fan_out_targets`). |
| D5 | No consumer (perception off, or its start failed) | Nothing to update. The setting is still changed and saved, and the next start applies it. |
| D6 | Order inside the routes | After the registry accepted the change, so a 404 changes nothing. In `/set` it comes before the override is written: a failed file write must not leave a revoked member watching. |

**D1 ranked:**

| Rank | Design | Evidence for and against |
|---|---|---|
| 1 (chosen) | `unregister_observer`, one route helper over every agent of the type, notices to the delivery targets | Smallest. The set stays the one thing the fan-out reads. Races: routes and consumer share one event loop and the set is read after the describe's wait (`consumer.py:797` then `:843`), so a change made during a describe already holds for that frame. Restart: startup reads the same registry with the override applied. Several agents of a type: D2. |
| 2 | The consumer asks the registry on every delivery and keeps no set of its own | One source of truth, and it would also cover an agent that joins late. But many existing tests register observers by hand on stand-in runtimes that have no callsign registry, so existing tests would have to change, and the consumer gains a dependency on the crew directory. |
| 3 | A callback on `CallsignRegistry`, called on each flip | Covers every flip, also `set_vision_capable_by_type`. A new concept across layers for two live callers; the third caller runs at boot, before the consumer exists. |
| 4 | The consumer listens to `VISION_CAPABILITY_RESOLVED` | The emission is allowed to fail with a log line, and the two routes send different payloads. A privacy control may not hang on it. |

Heavier designs left out: a periodic comparison of the set and the registry (work for a case no caller reaches); emptying the member's vision working memory on a revoke (agents never delete memory, and it ages out by itself).

## 3. Operation order and commits

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Work in the Builder's own worktree. In PowerShell set `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

1. **C0.** Commit this file alone. Subject: `Build prompt for a live grant and revoke of ambient vision (#1960)`.
2. **C1.** Apply Q-6 (the test file) first and run it on the base: expect **4 failed, 4 passed** (section 5). Then apply Q-1 to Q-5, stage the three paths, and run F1. Subject: `A grant or a revoke of ambient vision reaches the running consumer (#1960)`. Paths: `src/probos/perception/consumer.py`, `src/probos/routers/agents.py`, `tests/test_bf1026_ambient_vision_live.py`.
3. **Mutants** (section 6) in a detached scratch worktree of C1.
4. **C2.** Apply Q-K1 and Q-K2 with the build date in place of `YYYY-MM-DD`. Run `PY scripts/gen_ad_ledger.py`, then F2. Subject: `Trackers: a live grant and revoke of ambient vision (#1960)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and the two generated ledger files only when the script changed them.

Before each commit: explicit paths only, `git diff --cached --stat`, and a stop on any file with more than 200 deletions. Each commit body says in one or two sentences what changed and ends with `Refs #1960.`

**The Builder may not:** change any file not named above, change an existing test, touch `ui/`, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than 4 failed and 4 passed; a mutant whose red count differs from its cell; a focused test that is red after C1; an existing test that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and consumers

No part of this slice needs the Captain. It makes an existing setting do what the HXI already says it does. No authority is widened: a grant reaches exactly the members startup would have registered. A revoke gets stronger, not weaker.

| Consumer | What it must accept |
|---|---|
| `VisionConsumer` fan-out (`consumer.py:843-877`) | The set may now change between two frames. It is read once per frame, into a list. |
| `ProactiveVisionObserver.maybe_emit` | Called for fewer members. Its budget is kept per session and member, so a member who is skipped spends nothing. |
| `latest_shared_observation` (`consumer.py:356-390`) | Reads the observer set only while there is no last observation. No change. |
| The HXI toggles (`ServiceRecord.tsx:439`, `AgentProfilePanel.tsx:254`) | The answers of both routes are unchanged. |
| BF-312 backfill at startup | Reads the set at startup. No change. |

Licence posture: no dependency, no copied code.

## 5. Tests

New file `tests/test_bf1026_ambient_vision_live.py`: the real routes over ASGI, the real agent and callsign registries, the real `VisionConsumer`, `ProactiveVisionObserver` and working memories, and the real override and proposal files in a temp directory. The model, the bus and the episode store are the recording stand-ins of `tests/test_ad733a_vision_consumer.py`.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_grant_brings_the_next_frame_to_every_member_of_the_type` | 2 | red 2 | A grant by `/set` and by `/approve` reaches both members of the type at the next frame, in working memory and on the episode, and no other type. |
| T2 | `test_a_revoke_ends_delivery_at_the_next_frame` | 1 | red 1 | After a revoke neither member of the type gets the next frame, in either place, also when one agent of the type never was an observer. |
| T3 | `test_a_notice_goes_only_to_the_members_who_get_the_frame` | 1 | red 1 | A frame bound to one member asks only that member for a notice. |
| T4 | `test_an_unbound_frame_still_tells_every_observer` | 1 | green | Control: an unbound frame asks every observer. |
| T5 | `test_a_refused_change_leaves_the_observers_alone` | 2 | green | A denied proposal and an unknown agent change nothing. |
| T6 | `test_a_change_is_accepted_without_a_consumer` | 1 | green | With perception off the setting is still changed. |

6 functions, 8 nodes. **Red-before: 4 failed, 4 passed** (T1 both nodes, T2, T3).

Where each red node stops on the base: T1 at the second `_seen` (0 where 1 is expected for both counselors); T2 at the second `_seen` (2 where 1 is expected); T3 at `_told` (three members where one is expected). None fails at import or in the rig: T1's and T2's first `_seen` and their 200 pass on the base.

Existing tests: none needs a change. The two files that call these routes (`tests/test_ad982a_vision_overrides.py`, `tests/test_ad720d_2_1_vision_approval.py`) use a stand-in runtime whose `registry.all` returns a list and whose `vision_consumer` accepts any call.

## 6. Mutation table

One command for every row: `PY -m pytest tests/test_bf1026_ambient_vision_live.py -q -n 0`.

**In `src/probos/perception/consumer.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 revoke does nothing in the consumer | `self._observer_agent_ids.discard(agent_id)` | `pass` | T2: 1 |
| M2 revoke is strict about an unknown id | `self._observer_agent_ids.discard(agent_id)` | `self._observer_agent_ids.remove(agent_id)` | T2: 1 |
| M3 notices go to every observer | `for agent_id in fan_out_targets:  # BF-1026` | `for agent_id in list(self._observer_agent_ids):  # BF-1026` | T3: 1 |
| N1 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/routers/agents.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M4 the approve route does not tell the consumer | `_apply_vision_to_observers(runtime, agent_id, True)` | `pass` | T1 approve: 1 |
| M5 the set route does not tell the consumer | `_apply_vision_to_observers(runtime, agent_id, req.enabled)` | `pass` | T1 set, T2: 2 |
| M6 the set route always grants | `_apply_vision_to_observers(runtime, agent_id, req.enabled)` | `_apply_vision_to_observers(runtime, agent_id, True)` | T2: 1 |
| M7 only the named agent is updated | `if member.agent_type == agent_type:` | `if member.id == agent_id:` | T1 2, T2: 3 |
| M8 every agent is updated | `if member.agent_type == agent_type:` | `if True:` | T1 2, T2: 3 |
| M9 a missing consumer is not expected | `if consumer is None:` | `if False:` | T6: 1 |
| M10 a denied proposal grants | `if req.approve:` | `if True:` | T5 denied: 1 |
| N2 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

10 mutants, 2 controls. Each Old text occurs exactly once in its file after C1. Campaign of record: the orchestrator's, on C1, with the C1 tree id and the sha256 of the two product files and the test file. A Builder whose files match does not repeat it.

## 7. Focused commands

**F1**, on the staged C1 tree, one group at a time:

- **F1a, this slice and its routes:** `PY -m pytest tests/test_bf1026_ambient_vision_live.py tests/test_ad982a_vision_overrides.py tests/test_ad720d_2_1_vision_approval.py tests/test_ad733a_vision_consumer.py tests/test_ad733b_proactive_observer.py -q -n 0`
- **F1b, bindings:** `PY -m pytest tests/test_ad742c_per_agent_camera.py tests/test_ad746_source_binding.py tests/test_bf1086_shared_frame_bindings.py tests/test_bf1028_junk_vision_output_is_discarded.py tests/test_ad720d2_vision_capable.py -q -n 0`
- **F1c, shared meeting vision:** `PY -m pytest tests/test_bf617_shared_meeting_vision.py tests/test_bf620_shared_meeting_vision_restart.py tests/test_bf624_stale_meeting_vision_refresh.py tests/test_ad978_group_perception.py tests/test_bf666_force_describe_cache_expiry.py -q -n 0`
- **F1d, modes:** `PY -m pytest tests/test_ad733c1_force_describe.py tests/test_ad733c2_mode_controller.py tests/test_ad733c3_engage_endpoint.py tests/test_ad733c4_idle_drop_back.py tests/test_ad733c6_engaged_budget_enforcement.py -q -n 0`
- **F1e, tiers and identity:** `PY -m pytest tests/test_ad742a_vision_fast_tier.py tests/test_ad742b_face_embedding_identity.py tests/test_ad742d_pluggable_supervisor.py tests/test_ad742e_vision_budget.py tests/test_ad742f_wm_persistence.py -q -n 0`
- **F1f, aggregation and erasure:** `PY -m pytest tests/test_ad746a_force_describe_mirror.py tests/test_ad746_vision_aggregator.py tests/test_ad741_integration.py tests/test_bf869_fused_frame_refs.py tests/test_bf868_erasure_declared_fields.py -q -n 0`
- **F1g, frame entry:** `PY -m pytest tests/test_ad733_frame_endpoint.py tests/test_ad733_2_screen_source.py tests/test_ad744_explicit_share.py tests/test_camera_frame_origin.py tests/test_wave171_acceptance.py -q -n 0`
- **F1h, the DM's use of the scene:** `PY -m pytest tests/test_bf932_reply_path_timing.py tests/test_bf932_s1_scene_refresh_background.py tests/test_dm_camera_hook_deadline.py tests/test_ad1031_camera_bid.py tests/test_ad986a_987_group_memory_enrichment.py -q -n 0`
- **F1i, the agents router:** `PY -m pytest tests/test_ad791a_chat_threads_wiring.py tests/test_ad794_auto_name.py tests/test_ad809_personality.py tests/test_agents_router_game_move.py tests/test_project_context_injection.py -q -n 0`
- **F1j, router text pins, one:** `PY -m pytest tests/test_ad1203_turn_provenance.py tests/test_ad1230_deferred_turns.py tests/test_bf714_degrade_diagnosis.py tests/test_bf289_agent_chat_empty_classification.py tests/test_ad636_llm_priority_scheduling.py -q -n 0`
- **F1k, router text pins, two:** `PY -m pytest tests/test_ad1378_s0_turn_provenance.py tests/test_ad722b4_fleet_telemetry.py tests/test_ad1259_one_source_of_truth.py tests/test_bf791_bf792_bypass_egress.py tests/test_ad1156_plan_mode_scope.py -q -n 0`
- **F1l, architecture and stop seams:** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1343_stop_crossing.py -q -n 0`
- **F1m, admission censuses, one:** `PY -m pytest tests/test_ad1346_admission_service.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py -q -n 0`
- **F1n, admission censuses, two:** `PY -m pytest tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1346_admission_tickets.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1346_admission_ticket_sinks.py -q -n 0`
- **F1o, admission censuses, three:** `PY -m pytest tests/test_ad1346_admission_egress_sinks.py tests/test_ad1346_admission_build_test_sink.py tests/test_ad1346_admission_subprocess_plumbing.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad1346_identity_service.py -q -n 0`
- **F1p, episode producers:** `PY -m pytest tests/test_ad1360_s2b_direct_producer_guard.py tests/test_ad1360_s2b_entry_chains.py tests/test_ad1360_s2a_producers.py tests/test_bf938_episode_source_guard.py tests/test_ad1375_s1a_conclusions_and_census.py -q -n 0`
- **F1q, seam and store registries:** `PY -m pytest tests/test_ad1270b_seam_contracts.py tests/test_ad1270_dormant_classes.py tests/test_bf926_config_readers.py tests/test_ad1256_store_registry.py tests/test_ad1248_slice_b.py -q -n 0`
- **F1r, one-shape and event censuses:** `PY -m pytest tests/test_ad1248_slice_c_one_shape.py tests/test_ad1428_s2_credit_census.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_bf925_guard_names.py tests/test_ad1433_eventtype_declarations.py -q -n 0`
- **F1s, violin boundaries and claims:** `PY -m pytest tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s2_boundaries.py tests/test_ad1378_s2_lesson_service.py tests/test_ad1302_s1_claim_currency.py -q -n 0`
- **F1t, public surfaces:** `PY -m pytest tests/test_ad620_clearance_model.py tests/test_ad680_public_runtime_api.py tests/test_ad722_avatar_telemetry.py tests/test_bf810_811_consumers.py tests/test_bf908_crew_scope_token.py -q -n 0`
- **F1u, source scans, one:** `PY -m pytest tests/test_ad1156_plan_mode_learning.py tests/test_ad1180_agentic_disposition.py tests/test_ad1234_captain_card_contract.py tests/test_ad1265_backup_coverage.py tests/test_ad1270a_startup_receipts.py -q -n 0`
- **F1v, source scans, two:** `PY -m pytest tests/test_ad1271_scaffolding_is_not_work.py tests/test_ad1287_slot_qualification.py tests/test_ad1288_s1_commission_chain.py tests/test_ad1299_s1b_repair_evidence_store.py tests/test_ad1299_s2a_approval_chain.py -q -n 0`
- **F1w, source scans, three:** `PY -m pytest tests/test_ad1320_agentic_budget_awareness.py tests/test_ad1326_procedure_challenger.py tests/test_ad1328_s1_policy_evaluation.py tests/test_ad1328_s2a_startup_and_doctor.py tests/test_ad1337_executor_seam.py -q -n 0`
- **F1x, source scans, four:** `PY -m pytest tests/test_ad1337_per_run.py tests/test_ad1337_reflect_route.py tests/test_ad1337_render_seam.py tests/test_ad1337_secret_masking.py tests/test_ad1340_s1_erasure.py -q -n 0`
- **F1y, source scans, five:** `PY -m pytest tests/test_ad1340_s2b_restore_route.py tests/test_ad1341_s1_promotion.py tests/test_ad1341_s1_reset_and_erase.py tests/test_ad1341_s2_inherited_label.py tests/test_ad1341_s3_erasure_cascade.py -q -n 0`
- **F1z, source scans, six:** `PY -m pytest tests/test_ad1341_s3_veto_store.py tests/test_ad1341_s4_exit_note_erasure.py tests/test_ad1341_s5_continuous_promotion.py tests/test_ad1341_s6_clean_slate.py tests/test_ad1341_s6_records_snapshot.py -q -n 0`
- **F1aa, source scans, seven:** `PY -m pytest tests/test_ad1374_s2b_session_trace.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad738g_kokoro_voice.py tests/test_bf1030_process_timing_marker.py tests/test_bf1073_challenge_tag_and_backlinks.py -q -n 0`
- **F1ab, source scans, eight:** `PY -m pytest tests/test_bf875_mcp_inbound_auth.py tests/test_bf877_unapproved_design_is_refused.py tests/test_bf892_spawn_env_guard.py tests/test_bf927_boot_claims.py tests/test_bf941_cold_start_detector.py -q -n 0`
- **F1ac, source scans, nine:** `PY -m pytest tests/test_bf949_notebook_reader_identity.py tests/test_bf984_recall_gate_coverage.py tests/test_bf987_drain_prunes_finished_tasks.py tests/test_ad1135_provider_setup.py tests/test_ad1137_doctor.py -q -n 0`
- **F1ad, source scans, ten:** `PY -m pytest tests/test_ad1240_workspace_result_lifecycle.py tests/test_bf781_isolation_claims.py tests/test_ad1197_envelope_wiring.py tests/test_ad685c_phantom_type_shape.py tests/test_ad685d_phantom_field_name.py -q -n 0`

Then `PY scripts/check_architecture_principles.py` on the staged tree.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What could move, and why it should not:**

| Pin | Reading |
|---|---|
| `test_ad742c_per_agent_camera.py:178-191` reads `consumer.py` as text for `bound_agent_ids`, `fan_out_targets` and `anchor_agent_ids = list(fan_out_targets)` | All three stay. |
| `srp-size` in `scripts/check_architecture_principles.py`, baseline row `docs/development/architecture-baseline.yaml:836` | `VisionConsumer` already has both triggers there; one more method moves no row. `routers/agents.py` has no class row. |
| `tests/fixtures/ad1343_seam_registry.py`, `test_ad1343_stop_seam_inventory.py:244-270` | Read the DM route. Not touched here. |
| `ad1346_file_write_census.py:173` | Names a write in another function of the router. No write is added. |
| `test_bf925_guard_names.py`, `test_ad685c`, `test_ad685d` | The one new `getattr` names `vision_consumer`, which `startup/finalize.py:7033` sets on the runtime. |
| Statement or argument index pins | None found for these two files (section 15). |

**Gate:** one canonical broad gate for the whole batch, run by the orchestrator after the second slice is committed, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

- (a) After a grant by either route, the next described frame reaches every registered agent of that type, in working memory and on the episode.
- (b) After a revoke, the next described frame reaches no agent of that type, in either place, and asks none of them for a notice.
- (c) A refused request (404, 400, a denied proposal) changes neither the registry nor the observer set.
- (d) The set of members who get frames after a grant equals the set a restart would build from the same registry.
- (e) A notice goes only to a member the frame was delivered to. An unbound frame behaves as before.
- (f) With no consumer both routes answer as before.
- (g) No existing test, census or baseline row had to change.

**The consumer that must accept this change:** `VisionConsumer._process` at the next frame, and the HXI toggle that posts to `/set`.

Accepted limits: a revoke that arrives while the episode is being stored, or while another member's notice is being sent, can still let one notice go out for a frame that was already delivered. A revoked member keeps what it already saw.

Out of scope: everything in section 11.

Findings: give severity, reach (ordinary, or injected only), whether it is a regression, and a size tag. Do not run the broad gate, change files or touch Defender settings.

## 9. Implementation

### Q-1: `src/probos/perception/consumer.py` (base `:392`)

SEARCH:
```python
    def register_observer(self, agent_id: str) -> None:
        self._observer_agent_ids.add(agent_id)
```

REPLACE:
```python
    def register_observer(self, agent_id: str) -> None:
        self._observer_agent_ids.add(agent_id)

    def unregister_observer(self, agent_id: str) -> None:  # BF-1026 (#1960): an id that is not registered is accepted
        self._observer_agent_ids.discard(agent_id)
```

### Q-2: `src/probos/perception/consumer.py` (base `:887`)

SEARCH:
```python
                self._sessions_with_observations.add(session_id)
            for agent_id in list(self._observer_agent_ids):
                try:
```

REPLACE:
```python
                self._sessions_with_observations.add(session_id)
            for agent_id in fan_out_targets:  # BF-1026 (#1960): only the members this frame was delivered to
                try:
```

### Q-3: `src/probos/routers/agents.py` (base `:1068`)

SEARCH:
```python
@router.post("/{agent_id}/vision-capability/approve")
async def approve_vision_capability(
```

REPLACE:
```python
def _apply_vision_to_observers(runtime: Any, agent_id: str, enabled: bool) -> None:
    """BF-1026 (#1960): a grant or a revoke reaches the running vision consumer, not only the next start.

    The setting is held per agent type, so every registered agent of that type starts or stops receiving described
    frames, as at startup (``startup/finalize.py``). Without a consumer (perception off) there is nothing to update.
    """
    consumer = getattr(runtime, "vision_consumer", None)
    if consumer is None:
        return
    agent_type = runtime.registry.get(agent_id).agent_type
    for member in runtime.registry.all():
        if member.agent_type == agent_type:
            if enabled:
                consumer.register_observer(member.id)
            else:
                consumer.unregister_observer(member.id)


@router.post("/{agent_id}/vision-capability/approve")
async def approve_vision_capability(
```

### Q-4: `src/probos/routers/agents.py` (base `:1103`)

SEARCH:
```python
                detail=f"Agent {agent_id} not found in registry",
            )

    try:
```

REPLACE:
```python
                detail=f"Agent {agent_id} not found in registry",
            )
        _apply_vision_to_observers(runtime, agent_id, True)  # BF-1026 (#1960): the running consumer too

    try:
```

### Q-5: `src/probos/routers/agents.py` (base `:1176`)

SEARCH:
```python
    # 2) persist the override (survives restart; re-applied at boot).
```

REPLACE:
```python
    _apply_vision_to_observers(runtime, agent_id, req.enabled)  # BF-1026 (#1960): the running consumer too
    # 2) persist the override (survives restart; re-applied at boot).
```

### Q-6: `tests/test_bf1026_ambient_vision_live.py` (new file)

```python
"""BF-1026 slice 1 (#1960): a grant or a revoke of ambient vision reaches the running vision consumer.

The routes, the two registries, the consumer, the observer that sends notices, the working memories and the override
and proposal files are real. The model, the bus and the episode store record what they are given.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.avatars import vision_proposal_history
from probos.crew_profile import CallsignRegistry
from probos.perception import vision_overrides
from probos.perception.consumer import (
    VisionConsumer,
    get_or_create_working_memory,
    reset_working_memories_for_tests,
)
from probos.perception.observer import ProactiveVisionObserver
from probos.routers import agents as agents_router
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.routers.deps import get_runtime
from probos.substrate.registry import AgentRegistry
from probos.types import IntentMessage
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame

REED, EZRI, TWIN, WORF = "architect-0", "counselor-0", "counselor-1", "security-0"
CREW = {REED: "architect", EZRI: "counselor", TWIN: "counselor", WORF: "security_officer"}
EVERYONE = (EZRI, TWIN, REED, WORF)


@asynccontextmanager
async def _ship(tmp_path: Path, *, counselor_sees: bool) -> AsyncIterator[SimpleNamespace]:
    """A vessel whose architect sees at start, whose two counselors may, and whose security officer does not."""
    reset_working_memories_for_tests()
    runtime = _build_runtime(tmp_path)
    runtime.profile_store = None
    runtime.perception_mode_controller = None
    runtime.registry = AgentRegistry()
    for agent_id, agent_type in CREW.items():
        await runtime.registry.register(SimpleNamespace(id=agent_id, agent_type=agent_type, pool=agent_type))

    profiles = tmp_path / "profiles"
    profiles.mkdir()
    sees = {"architect": True, "counselor": counselor_sees, "security_officer": False}
    for agent_type, capable in sees.items():
        text = f"callsign: {agent_type}\nvision_capable: {str(capable).lower()}\n"
        (profiles / f"{agent_type}.yaml").write_text(text, encoding="utf-8")
    runtime.callsign_registry = CallsignRegistry()
    runtime.callsign_registry.load_from_profiles(str(profiles))
    runtime.callsign_registry.bind_registry(runtime.registry)

    consumer = VisionConsumer(runtime, min_interval_seconds=0.0, supervisor_strategy_name="always")
    for member in runtime.registry.all():  # as startup does
        if runtime.callsign_registry.get_profile(member.agent_type)["vision_capable"]:
            consumer.register_observer(member.id)
    consumer.wire_proactive_observer(ProactiveVisionObserver(runtime))
    runtime.vision_consumer = consumer

    vision_overrides.configure(tmp_path / "vision_overrides.json")
    vision_proposal_history.configure(tmp_path / "vision_proposals.json")
    vision_overrides.reset_all()
    vision_proposal_history.reset_all()
    app = FastAPI()
    app.include_router(agents_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://vessel.test",
        ) as client:
            yield SimpleNamespace(runtime=runtime, consumer=consumer, client=client)
    finally:
        vision_overrides.reset_all()
        vision_proposal_history.reset_all()
        vision_overrides.configure(None)
        vision_proposal_history.configure(None)
        reset_working_memories_for_tests()
        _ATTACHMENT_STORE_CACHE.clear()


async def _frame(ship: SimpleNamespace, *bound: str) -> None:
    """One camera frame reaches the consumer, bound to ``bound`` when any member is named."""
    params: dict[str, Any] = {
        "attachment_ref": await _store_frame(ship.runtime, _make_jpeg()), "session_id": "session-1",
    }
    if bound:
        params["bound_agent_ids"] = list(bound)
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=params))


async def _change(ship: SimpleNamespace, route: str, enabled: bool, agent_id: str = EZRI) -> int:
    """The Captain sets the member's vision, or answers the member's own proposal. Returns the HTTP status."""
    base = f"/api/agent/{agent_id}/vision-capability"
    if route == "set":
        return (await ship.client.post(f"{base}/set", json={"enabled": enabled})).status_code
    proposal = await ship.client.post(f"{base}/propose", json={"rationale": "I would like to see the bridge."})
    answer = await ship.client.post(
        f"{base}/approve", params={"proposal_id": proposal.json()["proposal_id"]}, json={"approve": enabled},
    )
    return answer.status_code


def _seen(*agent_ids: str) -> list[int]:
    return [len(get_or_create_working_memory(agent_id).entries()) for agent_id in agent_ids]


def _owners(ship: SimpleNamespace) -> list[str]:
    return sorted(ship.runtime.episodic_memory.store.await_args.args[0].agent_ids)


def _told(ship: SimpleNamespace) -> list[str]:
    return sorted(call.args[0].target_agent_id for call in ship.runtime.intent_bus.send.await_args_list)


@pytest.mark.parametrize("route", ["set", "approve"])
async def test_a_grant_brings_the_next_frame_to_every_member_of_the_type(tmp_path: Path, route: str) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        await _frame(ship)
        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert await _change(ship, route, True) == 200

        await _frame(ship)

        assert _seen(*EVERYONE) == [1, 1, 2, 0]
        assert _owners(ship) == [REED, EZRI, TWIN]


async def test_a_revoke_ends_delivery_at_the_next_frame(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        # A member of the type that joined after startup: in the registry, never an observer.
        await ship.runtime.registry.register(SimpleNamespace(id="counselor-9", agent_type="counselor", pool="counselor"))
        await _frame(ship)
        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert await _change(ship, "set", False) == 200

        await _frame(ship)

        assert _seen(*EVERYONE) == [1, 1, 2, 0]
        assert _owners(ship) == [REED]


async def test_a_notice_goes_only_to_the_members_who_get_the_frame(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        await _frame(ship, EZRI)

        assert _seen(*EVERYONE) == [1, 0, 0, 0]
        assert _told(ship) == [EZRI]


async def test_an_unbound_frame_still_tells_every_observer(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        await _frame(ship)

        assert _told(ship) == [REED, EZRI, TWIN]


@pytest.mark.parametrize(
    ("route", "enabled", "agent_id", "status"),
    [("approve", False, EZRI, 200), ("set", True, "counselor-404", 404)],
    ids=["denied", "unknown_agent"],
)
async def test_a_refused_change_leaves_the_observers_alone(
    tmp_path: Path, route: str, enabled: bool, agent_id: str, status: int,
) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        assert await _change(ship, route, enabled, agent_id) == status

        await _frame(ship)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]


async def test_a_change_is_accepted_without_a_consumer(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        ship.runtime.vision_consumer = None

        assert await _change(ship, "set", True) == 200
        assert ship.runtime.callsign_registry.get_profile("counselor")["vision_capable"] is True
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```

REPLACE:
```markdown
# ProbOS Progress

**#1960 (YYYY-MM-DD), BF-1026 slice 1 -- a grant or a revoke of ambient vision takes effect at the next frame.**
- **Cause.** The vision consumer took its list of members once, at startup. Both routes that change the setting changed the crew directory only, so a granted member saw nothing until a restart, and a revoked member kept getting frames in working memory and on episodes.
- **Change.** Both routes now tell the running consumer, for every agent of the type, as startup does. A proactive notice goes only to a member who got the frame. No UI change, no new setting. Tests: `tests/test_bf1026_ambient_vision_live.py`. Contract `prompts/bf-1026-s1-a-grant-or-revoke-of-ambient-vision-takes-effect-live.md`.
- **Not in this slice.** The other causes that #1960 lists: a stale camera binding, the shared frame in a 1:1, and the wait on a forced describe. The approve route still does not save its grant for the next start. The live check of #1960 is still to pass.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```

REPLACE:
```markdown
Civilization (Phases 31-36)

### #1960 -- BF-1026 slice 1: a change of ambient vision holds at the next frame, for the whole type (YYYY-MM-DD, #1960)
- **The rule.** A route that changes a member's ambient vision also changes the running consumer's list, for every registered agent of that type. The list after a change is the list a restart would build. A revoke may not wait for a restart.
- **Why the type.** The crew directory, the override file and startup all hold the setting per agent type; the consumer was the one place that did not follow.
- **Notices follow delivery.** A member is asked to speak about a frame only when that frame was delivered to it.
- **Rejected.** A question to the crew directory on every delivery: existing tests register members by hand, and the consumer would depend on the directory. A listener on the audit event: its emission may fail with a log line, and a privacy control may not hang on that.

```

## 10. PR paragraph

> **Ambient vision takes effect live (slice 1 of the vision issue).** The vision consumer took its list of members once, at startup, so a grant did nothing until a restart, and a revoked member kept getting camera frames. Both routes that change the setting now tell the running consumer, for every agent of the type. A proactive notice goes only to a member who got the frame. The issue stays with the Captain for the live check. Refs #1960.

## 11. What this does not change

- A stale camera binding (cause 2), and sending frames to the member in a 1:1 call despite the binding. That needs the Captain.
- One setting for call vision and ambient vision (#1962).
- The shared frame in a 1:1 (cause 3) and the 4-second forced describe (cause 4, BF-977).
- Every file under `ui/`.
- `perception/vision_overrides.py`, `crew_profile.py` and `startup/finalize.py`. The approve route still does not save its grant (section 12).
- What a member already saw: its working memory and episodes stay. The DM prompt shows a scene only while it is fresh (`prompt_freshness_seconds`).
- The room's shared frame in a meeting, which reaches every participant by design (BF-617, BF-1086).
- The scene introduction: it is used up by the first frame of a session, so a member granted later gets no introduction in that session.
- Frames are still described when no member may see them.

## 12. Tracking

`PROGRESS.md` and `DECISIONS.md` (Q-K1, Q-K2). `docs/development/roadmap.md`: no row. The orchestrator notes on #1960 by hand: what was built, the gate evidence, the live check, and these neighbours (no new issue):

| # | Neighbour | Severity, reach | Anchors |
|---|---|---|---|
| 1 | The approve route changes the crew directory and does not write the override, so a grant the Captain approved is lost at the next start. Confirmed by reading: only `/set` calls `set_override`. | P3. API callers only; nothing in `ui/src` calls the approve route. | `routers/agents.py:1096-1104` against `:1177` |
| 2 | An agent that joins after startup (a respawn takes a new id) is no observer until a restart or another grant of its type. | P3, seldom. Read, not run. | `substrate/pool.py:528-536`, `startup/finalize.py:6992-6998` |
| 3 | A forced describe builds its frame message with no agent binding, so a frame the uploader bound to one member can reach every observer whose source binding admits it, with a notice. | P3, ordinary (any DM that refreshes the scene). It needs a routing decision. | `perception/consumer.py:1047-1057` |
| 4 | An episode of a frame that nobody received has no agent ids, and the BF-312 backfill gives it to whoever is an observer at the next start. A member granted later can then recall scenes from before its grant. | P3. Read, not run. | `startup/finalize.py:7065-7075`, `perception/backfill.py` |

Live check for the Captain, after a restart onto the merged build: with the camera on, grant a member vision in the service record and ask what it sees at the next scene change; revoke it, change the scene, and ask again.

## 13. Acceptance criteria

1. Q-1 to Q-6 applied; the red-before run gave 4 failed, 4 passed; F1 and F2 are green.
2. Each mutant's red count equals its cell; both controls are 0.
3. No existing test, census, fixture or baseline file changed.
4. Three commits with the subjects of section 3, each ending `Refs #1960.`
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
6. The batch's one broad gate is green on the final tree, with its receipt.

**Counts for the build script:** 8 blocks (Q-1, Q-2, Q-3, Q-4, Q-5, Q-6, Q-K1, Q-K2): 7 SEARCH/REPLACE and 1 new file. Paths per commit: C0 1, C1 3, C2 2 (plus generated ledger files when they change). New test functions 6, nodes 8. Existing tests edited 0. Mutants 10, controls 2. Red-before 4 failed, 4 passed. F1 groups 30, files 150.

## 14. Verified Against Codebase (2026-12-24)

By Read and grep at `b09c9e5be`:

```
src/probos/perception/consumer.py
  304: self._observer_agent_ids ...
  392: def register_observer(self, agent_id: str) -> None:
  843-848: fan_out_targets from self._observer_agent_ids and _bound; no read of vision_capable
  859-861: wm.append(obs) per target
  871-877: _anchor_episode(..., agent_ids=anchor_agent_ids)
  887-889: _sessions_with_observations.add / for agent_id in list(self._observer_agent_ids): / try:
  1047-1057: force_describe message without bound_agent_ids
src/probos/routers/agents.py
  69: router = APIRouter(prefix="/api/agent", tags=["agents"])
  1068: @router.post("/{agent_id}/vision-capability/approve")
  1096: if req.approve:      (the only match)
  1103: detail=f"Agent {agent_id} not found in registry",   (16 spaces; :1174 has 12)
  1168: set_vision_capable(agent_id, req.enabled, ...)
  1176: # 2) persist the override (survives restart; re-applied at boot).   (once)
src/probos/crew_profile.py:815-850: id to type, then the type's profile
src/probos/startup/finalize.py:6992-6998: the startup loop over runtime.registry.all(); :7033 vision_consumer; :7208 None on failure
src/probos/substrate/registry.py:29 async register, :58 get, :71 all
src/probos/perception/supervisor.py:322-348: "always" admits each frame with novelty 1.0
src/probos/perception/observer.py:195-218: direct_message with target_agent_id, sent by intent_bus.send
pyproject.toml:194: asyncio_mode = "auto"
```

**What differs from the request's premise:** the approve route ends at `:1122`; the consult's line on the revoke half is confirmed in full, so the slice is not smaller than it said. The notices loop is a third, separate reading of the same set.

**Executed while drafting:** read-only commands only: `git log`, `git status`, `gh issue view 1960`, grep, ls, and file reads. No pytest, no import of the package, no script. Every count above is from reading the test code in Q-6.

## 15. Absence Verified (2026-12-24)

```
CLAIM: nothing takes an observer out of the consumer's set, and the new names are free
RUN:   grep unregister_observer|remove_observer|_apply_vision_to_observers|BF-1026 in src, tests, scripts, ui
FOUND: no match
HOLDS: yes

CLAIM: register_observer has one caller in the product
RUN:   grep register_observer in src/probos
FOUND: perception/consumer.py:392 (the method), startup/finalize.py:6998 (the call)
HOLDS: yes

CLAIM: only the HXI's two toggles call /set, and nothing in ui, desktop or src calls /approve or /propose
RUN:   grep vision-capability/approve|vision-capability/propose in src/probos, ui/src, desktop (py, ts, tsx, js)
FOUND: routers/agents.py:1013 and :1068, the routes themselves
HOLDS: yes for this repository; callers outside it are unknown

CLAIM: only two Python test files drive these routes
RUN:   grep -rl for the two paths and the two handler names in tests, scripts, src, ui/src
FOUND: tests/test_ad720d_2_1_vision_approval.py, tests/test_ad982a_vision_overrides.py (the rest are ui files)
HOLDS: yes

CLAIM: no test, script or fixture pins a statement index, an argument index or a line number of these two files
RUN:   grep over tests, scripts and src for the two file names beside ast.parse, getsource, read_text, body[ and file:line keys
FOUND: text pins only (section 7, "What could move")
HOLDS: by reading; the F1 groups are the check
```

**Not verified:** anything by execution. Callers of `/approve` outside the repository. The state of the live vessel.

## 16. Prior Art and Blind Spots

- **Internal.** AD-982a (`/set` and the override file) and AD-720d-2.1 (propose and approve) made the setting live for the crew directory; AD-733a built the consumer's own set; BF-1085 and BF-1086 made the source and agent bindings hold on every path. This slice adopts their rule that the delivery list is the one place that decides who saw a frame.
- **External.** Not searched: this is plumbing between two ProbOS components with no outside analogue. `docs/research/reference-projects.md` was not examined in this run; any overdue row stays "considered, deferred".
- **Blind spots looked at.** A change during a describe (holds for that frame); an agent of the type that never was an observer (D3, T2); a failed override write (D6); episodes that belong to nobody (neighbour 4); a forced describe (neighbour 3).
