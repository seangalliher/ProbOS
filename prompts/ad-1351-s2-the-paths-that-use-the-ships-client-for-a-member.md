# AD-1351 slice 2 -- the paths that use the ship's client for a member, and the end of #1650

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28

**One slice ends the issue.** The census on the slice-1 tree finds what section 3.1 of `prompts/ad-1351-per-crew-model-profile.md` lists, with **one row wrong**: of the five callers of the judges' policy, four take the profile models and one must not. The procedure judge keeps the ship's set, because the wider set would loosen its gate (2.2).

**Status:** v1.0, ready for the build. **Issue:** #1650. **Number:** AD-1351, as the issue gives it. No new number.
**Dependencies:** slice 1 of AD-1351; AD-1327, AD-1326, AD-1428 S3, AD-1358 S3 and S4 (all merged but slice 1).
**Base:** main `627fc77d7` plus #1531 (AD-1329) plus slice 1, read at `G:\tmp\bld-ad1351g`. Every line number is a reading of that tree; the blocks go by text.
**Size:** 14 product files (none new), 3 new test files (49 nodes), 2 existing test files with one block each, 2 generated docs.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## 1. Problem

After slice 1 a member with a model profile speaks with her model on her own client only. Dispatched and delegated work, chain steps, the second passes of a direct message and her one-sentence revision still use the ship's client. Work she delegates runs on **her** model instead of the delegate's. And a judge of crew work is compared with the ship's three tier models only, so it could read as independent of a model that a member runs on.

## 2. Decisions

### 2.1 (a) Census of the paths, on the slice-1 tree

`crew_client(client, id)` gives the ship's own client object when the member has no profile. So nothing about her requests, events or cache keys can differ. The proof stays `tests/test_ad1351_no_profile_golden.py`, unchanged. T-2 adds the same check at each new site.

| Site | Client today | Who passes it | Her id | With a profile |
|---|---|---|---|---|
| `agentic_dispatch.py:4442-4443`, the one `AgenticLoop(` there | `self._llm` | six constructions: `cognitive_agent.py:2705, 5176, 6019` (hers already), `finalize.py:2616, 3897` (the ship's), `delegate_task_tool.py:467` (the client of the first executor that offered the tool) | `agent_id` | the runner's model, for each step and for the shortening of her session (`agentic_loop.py:2427`) |
| `sub_tasks/analyze.py:622`, `compose.py:705`, `evaluate.py:591`, `reflect.py:521` | `self._llm_client` | `finalize.py:6429-6447`, the ship's | `context.get("_agent_id") or ""`, set at `cognitive_agent.py:6456, 6489, 6641, 6682` | her model at the step's tier |
| `dm/reply_pipeline.py:1623`, `:2352` | `runtime.llm_client` | read in place | `self.ctx.agent_id` | her model for the answer over search results and for the second look at a draft |
| `dm/shared_history.py:471` | `runtime.llm_client` | read in place | a new argument of `_revise` | her model for the one sentence |

Eight lines serve ten of the 23 crew-voice sites; slice 1 served 12 and one is left out (2.4). The count of `LLMRequest(` in `src/probos` is still 85 matches in 51 files. The other `AgenticLoop(`, `native_builder.py:145`, is the ship's build loop and stays.

| Rank | Option | Verdict |
|---|---|---|
| **1** | `crew_client(...)` at the one line of each path | **chosen**: it takes off another member's wrapper, so the delegate gets a client of her own |
| 2 | Wrap where the executor is constructed | the construction does not know who will run; a delegation would keep the first member's client |
| 3 | `agent_id=` on each request | does not take a wrapper off, and names members who have no profile |

**An empty or missing id** gives the ship's client: no agent type is empty, so no profile matches.

### 2.2 (b) The judges' crew set

`VerifierJudgePolicy.from_config(config)` is the policy with the ship's text tier models and every model that a profile names. All of them, not the worker's own: no caller has to say who did the work. `from_cognitive` and `classify_independence` do not change.

| Rank | Option | Verdict |
|---|---|---|
| **1** | A second constructor that takes the whole config | **chosen**: a caller cannot forget the profiles; one more file reads the setting, not five; the 13 calls of `from_cognitive` in the tests stand |
| 2 | An optional second argument of `from_cognitive` | a caller that leaves it out is silently wrong, which is today's fault |
| 3 | A required second argument | 13 existing test calls would change |

| Caller | What it does with the set | Slice 2 |
|---|---|---|
| `startup/finalize.py:2682`, the crew verifier | labels each verdict on crew work | `from_config` |
| `__main__.py:367`, `doctor/checks/verifier_check.py:37` | print the configured label | `from_config` |
| `independent_convergence.py:348` | records the model signal of a group chat; it never counts | `from_config` |
| `procedure_challenger.py:691`, the procedure judge | labels, **and decides whether only independent answers count** | **stays** on `from_cognitive`, with a comment and a test |

**Why the procedure judge stays (3.1 is wrong here).** `ProcedureJudge` sets `requires_independent` from `policy.assess()` (`procedure_judge.py:197`). While that is `independent`, a fallback answer is recorded and not counted (`:235-238`). With the profile models in the set, one member's profile on the judge's family would make `assess()` give `same_model` or `same_family`. The requirement would then be off, and an answer of the ship's standard model, which writes procedures, would count toward a promotion. The set it has is the right one: procedures are written by the dream services on the ship's client (`runtime.py:3362`, `startup/dreaming.py:177, 192`, `dreaming.py:690-696, 2062-2069`), and the model that wrote the challenger is added per call (`procedure_judge.py:223-224`).

| Rank | Option for the procedure judge | Verdict |
|---|---|---|
| **1** | The ship's set, as today | **chosen**: compared with the models that write procedures; the gate stays as strict as it is |
| 2 | The wide set | loosens the gate as above |
| 3 | The wide set for labels, the ship's for the requirement | with a profile on the judge's family no answer would ever count, and challengers would never be decided |

**The order.** C1 is the judges' set. C2 and C3 move the paths. So at no commit does judged work run on a model that the label does not know.

**The words for the operator.** The report said "a crew tier"; a judge can now match a profile's model, so four lines say "a model the crew runs on". The outcome words and the start of each message are unchanged.

### 2.3 (c) Shared history and the reply pipeline

- **Her id.** Both come from the pipeline's own `ctx.agent_id`. `check_shared_history` has `agent_id` already and hands it to `_revise`.
- **Why her model.** The prompt says "You are {callsign}" and asks for the sentence "in your own voice" (`shared_history.py:474-487`). It replaces one sentence of a reply that her model wrote.
- **The bound.** The revision keeps its one wait of 20 s and its `exact_tier=True`: her model, then the ship's of the same tier, inside that wait.
- **#1750.** Its slice 4 is merged (`778a254d1`, in `627fc77d7`). It changed `_texts_support` and its helpers. The blocks here touch the import, `_revise` and its one call. There is no overlap left. The path keeps its own commit.

### 2.4 What is left after this slice

| Left | Why |
|---|---|
| `counselor.py`, the avatar refinement: it reads `response.text`, which does not exist | a separate item, recorded on #1650 |
| Vision tiers | ruling 5: text tiers only |
| Ship services, and the build pipeline's repair step | they speak for the ship |
| The procedure judge's set | 2.2 |

Two limits of slice 1 end: the judges' crew set, and `ticket_principal_mismatch` for delegated work. A delegate's request now names the delegate or nobody (T-2, both delegation nodes).

**Declared:** a profile on the judge's own model or family, or on a family the ship does not know, makes every crew verdict read `same_model`, `same_family` or `unknown` (T-1). The families it knows are in `model_registry.py:107-118`; Grok and MAI are not among them.

## 3. Commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `prompts: the contract of AD-1351 slice 2` |
| C1 | U-1 to U-6, T-1, T-4. Subject: `judges: a judge of crew work is compared with every model the crew runs on (AD-1351 slice 2)` |
| C2 | U-7 to U-12, T-2, T-5. Subject: `routing: dispatched work, chain steps and second passes use the member's own model (AD-1351 slice 2)` |
| C3 | U-13, U-14, T-3, the generated docs. Subject: `dm: the one-sentence revision uses her own model (AD-1351 slice 2)` |
| C4 | U-K1, U-K2, the ledger pair by its generator. Subject: `trackers: AD-1351 slice 2` |

Bodies end `Refs #1650.` Generated, never by hand, in C3: `PY scripts/gen_config_reference.py` and `PY scripts/check_config_facade.py --update-baseline`.

**May not:** edit `config/system.yaml`; change `classify_independence`, `from_cognitive`, `ProcedureJudge`, `crew_client.py`, the router or the client; add a setting or an event type.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a red node in `test_ad1351_no_profile_golden.py`; an existing test that needs a change other than T-4 and T-5; an import cycle (PK1); a new row or trigger in the architecture check.

## 4. Tests

| Id | File | Nodes | Before its product blocks (reading) |
|---|---|---|---|
| T-1 | `tests/test_ad1351_s2_judges_crew_set.py` (new) | 16 | on C0: 13 failed, 3 passed |
| T-2 | `tests/test_ad1351_s2_paths_of_a_member.py` (new) | 31 | on C1: 9 failed, 22 passed |
| T-3 | `tests/test_ad1351_s2_shared_history_model.py` (new) | 2 | on C2: 1 failed, 1 passed |
| T-4 | `tests/test_ad1351_crew_model_profile.py`, one block | 0 new | on C0: 1 failed (`test_only_these_files_name_the_setting`: it lists a file that does not name the setting yet) |
| T-5 | `tests/test_bf688_chain_priority_inheritance.py`, one line | 0 new | passes before and after; without it `test_the_handler_list_matches_reality` is red on C2 |

All counts are readings; I ran nothing. After the blocks every node passes, at `-n 0` and at `-n 2 --dist=loadfile -p scripts._gate_pytest_plugin`. No new test puts text into a log or output that does not encode as UTF-8.

| T-1 test | Nodes | On C0 |
|---|---|---|
| `test_the_set_is_the_ships_tiers_and_every_profile_model` | 1 | red |
| `test_without_a_profile_the_policy_is_what_it_was` | 1 | red |
| `test_a_judge_is_never_independent_of_a_profile_model` | 4 | red |
| `test_the_doctor_compares_the_judge_with_the_profiles` | 4 | 3 red; `another-family` passes |
| `test_the_boot_banner_compares_the_judge_with_the_profiles` | 1 | red |
| `test_the_crew_verifier_is_given_the_profile_models` | 1 | red |
| `test_the_model_signal_of_a_group_chat_reads_the_profiles` | 2 | `profile` red; `none` passes |
| `test_a_profile_does_not_loosen_the_procedure_judge` | 1 | passes; M6 turns it red |
| `test_only_the_procedure_judge_takes_the_ships_set_alone` | 1 | red |

| T-2 test | Nodes | On C1 |
|---|---|---|
| `test_each_path_asks_her_model` | 7 | red |
| `test_each_path_is_the_ships_without_a_profile_of_hers` | 14 | pass: it pins today's calls, events and cache keys |
| `test_a_step_without_an_agent_id_uses_the_ships_model` | 8 | pass |
| `test_delegated_work_runs_on_the_delegates_model` | 2 | red |

| Acceptance line of #1650 | Named tests |
|---|---|
| 1. With no profile, routing is byte-identical (golden test) | `test_ad1351_no_profile_golden.py` (8); `test_each_path_is_the_ships_without_a_profile_of_hers` |
| 2. A member with a profile gets her model for each tier, within the ceiling and the floor, and the answered model is recorded | slice 1: `test_a_profile_names_the_model_of_each_tier`, `test_a_profile_does_not_pass_the_cost_ceiling`, `test_the_floor_picks_the_tier_of_her_model`; here `test_each_path_asks_her_model`, `test_delegated_work_runs_on_the_delegates_model`, `test_the_revision_asks_her_model`, each with its check of the record |
| 3. A reviewer on another family is `independent`; on the same model it is not | slice 1: `test_independence_reads_the_models_that_answered`; here T-1 |
| 4. The Engineering Principles hold | section 12, the architecture check, the diff review |

## 5. Mutation table (scratch worktree of C3; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1351_s2_judges_crew_set.py tests/test_ad1351_s2_paths_of_a_member.py tests/test_ad1351_s2_shared_history_model.py -q -n 0`. `\n` is a line break. Paths under `src/probos/`. The scan of T-1 reads the disk, so M2 to M6 are disk mutants. Red counts are readings.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| M1 | `cognitive/verifier_independence.py` | `crew_models=(*policy.crew_models, *named)` | `crew_models=policy.crew_models` | 10 | the set; judge 3; doctor 3; banner; verifier; group chat |
| M2 | `startup/finalize.py` | `VerifierJudgePolicy.from_config(config)` | `VerifierJudgePolicy.from_cognitive(config.cognitive)` | 2 | verifier, scan |
| M3 | `__main__.py` | `VerifierJudgePolicy.from_config(config)` | `VerifierJudgePolicy.from_cognitive(cog)` | 2 | banner, scan |
| M4 | `doctor/checks/verifier_check.py` | `VerifierJudgePolicy.from_config(ctx.config)` | `VerifierJudgePolicy.from_cognitive(cognitive)` | 4 | doctor 3, scan |
| M5 | `cognitive/independent_convergence.py` | `VerifierJudgePolicy.from_config(config).crew_models` | `VerifierJudgePolicy.from_cognitive(config.cognitive).crew_models` | 2 | group chat, scan |
| M6 | `cognitive/procedure_challenger.py` | `VerifierJudgePolicy.from_cognitive(config.cognitive)` | `VerifierJudgePolicy.from_config(config)` | 2 | procedure judge, scan |
| M7 | `cognitive/agentic_dispatch.py` | `llm_client=crew_client(self._llm, agent_id),` | `llm_client=self._llm,` | 3 | agentic run; delegation, both |
| M8 | `cognitive/agentic_dispatch.py` | `llm_client=crew_client(self._llm, agent_id),` | `llm_client=crew_client(self._llm, thread_id),` | 2 | agentic run; delegation, `own` |
| M9 | `cognitive/sub_tasks/analyze.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `self._llm_client` | 1 | analyze |
| M10 | `cognitive/sub_tasks/compose.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `self._llm_client` | 1 | compose |
| M11 | `cognitive/sub_tasks/evaluate.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `self._llm_client` | 1 | evaluate |
| M12 | `cognitive/sub_tasks/reflect.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `self._llm_client` | 1 | reflect |
| M13 | `cognitive/sub_tasks/analyze.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `crew_client(self._llm_client, context.get("_callsign") or "")` | 1 | analyze |
| M14 | `cognitive/sub_tasks/compose.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `crew_client(self._llm_client, context.get("_agent_type") or "")` | 4 | compose: her id in the record; another's profile; both empty ids |
| M15 | `cognitive/sub_tasks/evaluate.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `crew_client(self._llm_client, context["_agent_id"])` | 1 | evaluate, id missing |
| M16 | `cognitive/sub_tasks/reflect.py` | `crew_client(self._llm_client, context.get("_agent_id") or "")` | `crew_client(self._llm_client, context["_agent_id"])` | 1 | reflect, id missing |
| M17 | `cognitive/dm/reply_pipeline.py` | `client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.agent_id)  # AD-1351\n        if client is None or not rendered.strip():` | `client = getattr(self.ctx.runtime, "llm_client", None)\n        if client is None or not rendered.strip():` | 1 | mesh answer |
| M18 | `cognitive/dm/reply_pipeline.py` | `client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.agent_id)  # AD-1351\n        if client is None:` | `client = getattr(self.ctx.runtime, "llm_client", None)\n        if client is None:` | 1 | second look |
| M19 | `cognitive/dm/reply_pipeline.py` | `client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.agent_id)  # AD-1351\n        if client is None:` | `client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.callsign)\n        if client is None:` | 1 | second look |
| M20 | `cognitive/dm/shared_history.py` | `client = crew_client(getattr(runtime, "llm_client", None), agent_id)  # AD-1351` | `client = getattr(runtime, "llm_client", None)` | 1 | revision, her model |
| M21 | `cognitive/dm/shared_history.py` | `runtime, agent_id=agent_id, callsign=callsign or agent_id, message=message, draft=text, claim=first.text,` | `runtime, agent_id=callsign, callsign=callsign or agent_id, message=message, draft=text, claim=first.text,` | 1 | revision, her model |
| N1 | `cognitive/dm/shared_history.py` | `_REVISION_TOKENS: Final = 160` | `_REVISION_TOKENS: Final = 161` | 0 | control |

A mutant with 0 red comes back to the Architect. One with another count above 0 is reported and is no stop.

## 6. Focused groups, premises and repository checks

`PY -m pytest <files> -q -n 0`. Each group on C3 must equal C0, except the rows of section 4. I give no counts of my own: take them on C0. G4 to G8 and their file lists are those of slice 1's contract, section 7.

- **S1 judges:** `test_ad1327_verifier_independence test_ad1327_verifier_tier test_ad1326_procedure_judge test_ad1326_procedure_challenger test_ad1326_challenger_e2e test_ad1326_dreaming_challenger test_ad1428_s3_independent_convergence test_ad1137_doctor test_ad1135_setup_chain test_ad1135_provider_setup test_ad867_crew_orchestrator test_ad1125_room_bound_execution test_ad1126_verified_finalization test_ad1127_crew_session_lifecycle_recovery test_ad1152_crew_token_usage`
- **S2 steps:** `test_ad632a_sub_task_foundation test_ad632c_analyze_handler test_ad632d_compose_handler test_ad632e_evaluate_reflect test_bf184_evaluate_social_bypass test_bf190_bf191_route_evaluate test_bf688_chain_priority_inheritance test_ad1347_s2_chain_tags test_ad1270_boot_camp_repair_a1 test_ad1337_reflect_route`
- **S3 replies:** `test_ad934_deliberate test_bf629_mesh_synthesis test_ad869_mesh_read_inline test_ad1358_s3_shared_history_check test_ad1358_s1_head_to_head test_ad1248_slice_b test_ad1285_write_claim_guard test_ad1156_plan_mode_side_effects test_ad1156_plan_mode_reply_tags test_ad1156_plan_mode_learning test_ad933_group_chat_escalation test_ad933b_group_image_gen test_ad811a_a2ui_choice test_ad791a_chat_threads_wiring test_bf296_dm_outbound_in_reply test_ad722_avatar_telemetry test_ad730_3_agent_image_gen`
- **S4 loop:** `test_ad859a_agentic_executor test_ad1072_agentic_tools test_ad1190_delegation_tree_budget test_ad1191_delegation_wire test_ad1155_loop_until_done test_ad1142_crew_child_compaction test_ad1156_plan_execute_mode test_ad1180_agentic_disposition test_ad1189_deferred_tool_schemas test_ad1229_message_receipts test_ad1229_message_receipts_e2e test_ad1239_mcp_before_the_browser test_ad1240_tool_result_delivery test_ad1241_mcp_offer_budget test_ad1248_slice_a_crossing test_ad1279_fault_finds_its_trace test_ad1320_agentic_budget_awareness test_ad1322_economic_judgment_integration test_ad1324_srp_layout test_ad1324_delegation_tripwire test_ad1324_tier_choice_e2e test_ad1337_render_seam test_ad1337_executor_seam test_ad1346_admission_ticket_issue test_ad1258_self_knowledge test_bf731_captain_llm_lane test_bf754_mcp_callable_definitions test_bf755_mid_turn_tool_discovery test_ad1007_capability_gate`
- **S5 slice 1:** `test_ad1351_no_profile_golden test_ad1351_crew_model_profile`: 57 passed on C3
- **G4** config, **G6** and **G7** pins and scanners, the 15 files that **G8** names, and **G5** the ledger group on C4.

| Id | Premise | Expected |
|---|---|---|
| PK1 | fresh interpreters, one each, on C3: `import` of `probos.cognitive.agentic_dispatch`, `probos.cognitive.sub_tasks`, `probos.cognitive.dm.shared_history`, `probos.cognitive.dm.reply_pipeline`, `probos.cognitive.verifier_independence`, `probos.runtime` | no cycle |
| PK2 | `git diff C2 C3 -- docs/development/config-facade-baseline.yaml` | digests of `ModelRoutingConfig` and of the `SystemConfig` schema that holds it; `field_definitions` stays 1932 |
| PK3 | the three new test files at `-n 2 --dist=loadfile -p scripts._gate_pytest_plugin` | 49 passed, no `INTERNALERROR` |

| Repository check | Touched? |
|---|---|
| `gen_config_reference.py --check` | yes: the setting's description (U-14) |
| `check_config_facade.py --check` | yes: the same text is in the schema digest |
| `gen_ad_ledger.py --check` | yes: C4, by its generator |
| `check_architecture_principles.py --check` | no row moves. `VerifierJudgePolicy` goes from 5 to 6 direct methods. The other classes gain no method and no line in their bodies. `WorkItemAgenticExecutor` and `DmReplyPipeline` have rows that record triggers, not sizes. The new imports stay inside `cognitive` |
| `check_seam_contracts.py`, `check_store_registry.py`, `check_config_profiles.py` | no: no seam, store, table or setting is added, and no default changes |
| `compileall` | runs over the changed files |

**Host time (a reading, no measurement of mine):** the 22 rows of section 5 run three small files each, so less than slice 1's table of 34. S1 and S4 hold the long files. Use your slice-1 times for G4 to G8.

## 7. Implementation

Blocks apply in document order. Every added line is ASCII.

### U-1: `src/probos/cognitive/verifier_independence.py` (eight blocks)

SEARCH:
```python
classifies the judge's model against the models of the text tiers crew workers
run on (``llm_client.TEXT_TIERS``):
```
REPLACE:
```python
classifies the judge's model against the models crew workers run on: the text
tiers' (``llm_client.TEXT_TIERS``) and those of the crew model profiles (AD-1351):
```

SEARCH:
```python
from dataclasses import dataclass
```
REPLACE:
```python
from dataclasses import dataclass, replace
```

SEARCH:
```python
    from probos.config import CognitiveConfig
```
REPLACE:
```python
    from probos.config import CognitiveConfig, SystemConfig
```

SEARCH:
```python
    "Set cognitive.llm_model_verifier to a model of a different family from the fast, "
    "standard and deep tiers' models (with llm_base_url_verifier and llm_api_key_verifier "
```
REPLACE:
```python
    "Set cognitive.llm_model_verifier to a model of a different family from every model the crew runs on: the fast, "
    "standard and deep tiers' and the crew model profiles' (with llm_base_url_verifier and llm_api_key_verifier "
```

SEARCH:
```python
    "same_model": "the same model as a crew tier, so its verdicts are not independent",
    "same_family": "a model of the same family as a crew tier, so its verdicts are not independent",
```
REPLACE:
```python
    "same_model": "a model the crew runs on, so its verdicts are not independent",
    "same_family": "a model of the same family as a model the crew runs on, so its verdicts are not independent",
```

SEARCH:
```python
    "independent": "a model of a different family from every crew tier",
```
REPLACE:
```python
    "independent": "a model of a different family from every model the crew runs on",
```

SEARCH:
```python
    Built once from ``CognitiveConfig`` when the crew orchestrator is wired and
```
REPLACE:
```python
    Built once from the config when the crew orchestrator is wired and
```

SEARCH:
```python
        return cls(_STANDARD_TIER, cognitive.tier_config(_STANDARD_TIER)["model"] or "", crew)
```
REPLACE:
```python
        return cls(_STANDARD_TIER, cognitive.tier_config(_STANDARD_TIER)["model"] or "", crew)

    @classmethod
    def from_config(cls, config: SystemConfig) -> VerifierJudgePolicy:
        """AD-1351: the policy for a judge of crew work, compared with every model a crew member can run on.

        ``from_cognitive`` names the ship's tier models alone. This adds each model of a crew model profile, whoever
        did the work, so no caller has to say whose work is judged.
        """
        policy = cls.from_cognitive(config.cognitive)
        profiles = config.model_routing.crew_model_profiles.values()
        named = dict.fromkeys(name for models in profiles for name in models.values())
        return replace(policy, crew_models=(*policy.crew_models, *named))
```

### U-2: `src/probos/startup/finalize.py` (one block)

SEARCH:
```python
    judge_policy = VerifierJudgePolicy.from_cognitive(config.cognitive)
```
REPLACE:
```python
    judge_policy = VerifierJudgePolicy.from_config(config)
```

### U-3: `src/probos/__main__.py` (one block)

SEARCH:
```python
        independence, detail = verifier_independence_report(VerifierJudgePolicy.from_cognitive(cog))
```
REPLACE:
```python
        independence, detail = verifier_independence_report(VerifierJudgePolicy.from_config(config))
```

### U-4: `src/probos/doctor/checks/verifier_check.py` (two blocks)

SEARCH:
```python
it on: OK when the judge model is of a different family from every crew tier's
model; WARN for the same model, the same family, or a family not known. Never
```
REPLACE:
```python
it on: OK when the judge model is of a different family from every model the crew
runs on; WARN for the same model, the same family, or a family not known. Never
```

SEARCH:
```python
        independence, detail = verifier_independence_report(VerifierJudgePolicy.from_cognitive(cognitive))
```
REPLACE:
```python
        independence, detail = verifier_independence_report(VerifierJudgePolicy.from_config(ctx.config))
```

### U-5: `src/probos/cognitive/independent_convergence.py` (two blocks)

SEARCH:
```python
  behind the crew text tiers, read once at boot: ``single_family``, ``several_families``, or ``unknown`` (a tier
```
REPLACE:
```python
  behind the crew text tiers and the crew model profiles (AD-1351), read once at boot: ``single_family``,
  ``several_families``, or ``unknown`` (a tier
```

SEARCH:
```python
    model_state, families = model_diversity(VerifierJudgePolicy.from_cognitive(config.cognitive).crew_models)
```
REPLACE:
```python
    model_state, families = model_diversity(VerifierJudgePolicy.from_config(config).crew_models)
```

### U-6: `src/probos/cognitive/procedure_challenger.py` (one block)

SEARCH:
```python
    policy = VerifierJudgePolicy.from_cognitive(config.cognitive)
```
REPLACE:
```python
    # AD-1351: the ship's tiers alone, on purpose. The dream services write procedures on the ship's client, never on a
    # crew member's own model. A profile of the judge's family in this set would end the rule below that only
    # independent judgements count.
    policy = VerifierJudgePolicy.from_cognitive(config.cognitive)
```

### T-4: `tests/test_ad1351_crew_model_profile.py` (one block; it lists the files that name the setting, and the judges' policy now reads it)

SEARCH:
```python
        "config_models/operations.py", "cognitive/model_router.py", "startup/finalize.py", "routers/config.py",
```
REPLACE:
```python
        "config_models/operations.py", "cognitive/model_router.py", "startup/finalize.py", "routers/config.py",
        "cognitive/verifier_independence.py",  # slice 2: reads the names a judge is compared with, writes nothing
```

### T-1: new file `tests/test_ad1351_s2_judges_crew_set.py`

```python
"""AD-1351 slice 2 (#1650): a judge of crew work is compared with every model a crew member can run on."""

from __future__ import annotations

import re
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from rich.console import Console

import probos
import probos.__main__ as main_mod
import probos.cognitive.crew_verifier as crew_verifier_mod
from probos.cognitive.crew_verifier import SubtaskVerifier
from probos.cognitive.independent_convergence import build_independent_convergence
from probos.cognitive.llm_client import _LLM_TIERS
from probos.cognitive.verifier_independence import VerifierJudgePolicy
from probos.config import CognitiveConfig, GroupChatConfig, ModelRoutingConfig, SystemConfig
from probos.doctor.checks import verifier_check
from tests.test_ad1137_doctor import _Connectivity
from tests.test_ad1326_procedure_challenger import (
    _build,
    _champion,
    _episodes,
    _FakeJudgeLLM,
    _fix_result,
    _Script,
    store,  # noqa: F401  (a fixture)
)
from tests.test_ad1327_verifier_independence import _doctor_ctx, _report_config

JUDGE = "gpt-5.1"  # independent of the ship's tiers in every test here, which all run Claude models
CASES = [
    pytest.param("gpt-5.1", "same_model", id="the-judges-model"),
    pytest.param("gpt-6.1-sol", "same_family", id="the-judges-family"),
    pytest.param("grok-4.7", "unknown", id="a-family-not-known"),
    pytest.param("gemini-3-pro", "independent", id="another-family"),
]


def _config(model: str = "") -> SystemConfig:
    """The orchestrator on, a Claude ship, the judge ``JUDGE``; ``model`` is one member's model at one tier."""
    config = _report_config(orchestrator=True, verifier_model=JUDGE)
    if model:
        config.model_routing = ModelRoutingConfig(crew_model_profiles={"counselor": {"deep": model}})
    assert VerifierJudgePolicy.from_cognitive(config.cognitive).assess() == "independent"  # premise
    return config


def test_the_set_is_the_ships_tiers_and_every_profile_model() -> None:
    config = _config()
    config.model_routing = ModelRoutingConfig(crew_model_profiles={
        "counselor": {"fast": "gpt-5.1-mini", "deep": "gemini-3-pro"}, "scout": {"standard": "gemini-3-pro"},
    })
    ship, policy = VerifierJudgePolicy.from_cognitive(config.cognitive), VerifierJudgePolicy.from_config(config)

    assert policy.crew_models == (*ship.crew_models, "gpt-5.1-mini", "gemini-3-pro")
    assert (policy.request_tier, policy.configured_model) == (ship.request_tier, ship.configured_model)


def test_without_a_profile_the_policy_is_what_it_was() -> None:
    for cognitive in (CognitiveConfig(), CognitiveConfig(llm_model_verifier=JUDGE)):
        config = SystemConfig(cognitive=cognitive)
        assert VerifierJudgePolicy.from_config(config) == VerifierJudgePolicy.from_cognitive(cognitive)


@pytest.mark.parametrize("model, outcome", CASES)
def test_a_judge_is_never_independent_of_a_profile_model(model: str, outcome: str) -> None:
    policy = VerifierJudgePolicy.from_config(_config(model))

    assert policy.assess() == outcome
    verdict = policy.provenance(answered_tier="verifier", answered_model=JUDGE)
    assert (verdict.independence, verdict.fallback) == (outcome, False)


@pytest.mark.parametrize("model, outcome", CASES)
async def test_the_doctor_compares_the_judge_with_the_profiles(model: str, outcome: str, tmp_path: Path) -> None:
    result = await verifier_check._VerifierIndependenceCheck().run(_doctor_ctx(_config(model), tmp_path))
    assert result.message.startswith(f"Crew verifier: {outcome} --")


async def test_the_boot_banner_compares_the_judge_with_the_profiles(monkeypatch: pytest.MonkeyPatch) -> None:
    answer = {tier: True for tier in _LLM_TIERS}
    monkeypatch.setattr(main_mod, "OpenAICompatibleClient", lambda **kwargs: _Connectivity(answer))
    said = StringIO()
    await main_mod._create_llm_client(_config(JUDGE), Console(file=said, width=240))
    assert "Crew verifier: same_model --" in said.getvalue()


def test_the_crew_verifier_is_given_the_profile_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.startup.finalize import _wire_crew_orchestrator

    given: list[Any] = []

    class _Recording(SubtaskVerifier):
        def __init__(self, **kwargs: Any) -> None:
            given.append(kwargs["judge_policy"])
            super().__init__(**kwargs)

    monkeypatch.setattr(crew_verifier_mod, "SubtaskVerifier", _Recording)
    config = _config(JUDGE)
    config.attachments.attachments_dir = str(tmp_path / "attachments")
    services = (
        "work_item_store", "registry", "capability_registry", "ontology", "trust_network", "llm_client",
        "crew_session_service", "chat_thread_store", "artifact_store", "order_manager", "episodic_memory",
    )
    runtime = SimpleNamespace(
        config=config, emit_event=lambda *a, **k: None, **{name: MagicMock() for name in services},
    )

    assert _wire_crew_orchestrator(runtime=runtime, config=config) is True
    [policy] = given
    assert policy.provenance(answered_tier="verifier", answered_model=JUDGE).independence == "same_model"


@pytest.mark.parametrize(
    "model, expected", [(JUDGE, ("several_families", 2)), ("", ("single_family", 1))], ids=["profile", "none"],
)
async def test_the_model_signal_of_a_group_chat_reads_the_profiles(model: str, expected: tuple[str, int]) -> None:
    config = _config(model)
    config.group_chat = GroupChatConfig(independent_convergence="shadow")
    assessor = build_independent_convergence(
        config, store=MagicMock(), episodic_memory=None, registry=None, ontology=None, identity_registry=None,
    )
    assert assessor is not None
    reading = await assessor.assess([], round0=False)
    assert (reading.model_state, reading.model_families) == expected


async def test_a_profile_does_not_loosen_the_procedure_judge(store: Any) -> None:  # noqa: F811
    """The ship's standard model writes procedures. Its answer in the judge's place stays uncounted, profile or not."""
    config = SystemConfig(
        cognitive=CognitiveConfig(llm_model_verifier=JUDGE),
        model_routing=ModelRoutingConfig(crew_model_profiles={"counselor": {"standard": JUDGE}}),
    )
    champion = _champion()
    await store.save(champion)
    llm = _FakeJudgeLLM(_Script("challenger-fallback"), model=JUDGE)
    challenger = _build(config, store, llm=llm)
    assert challenger is not None
    plan = await challenger.prepare(champion, _episodes())
    assert plan is not None and await challenger.submit(plan, _fix_result("ch-a")) is not None

    report = await challenger.run_cycle()

    assert llm.requests  # premise: the judge was asked
    assert report.promoted == 0


def test_only_the_procedure_judge_takes_the_ships_set_alone() -> None:
    """A new name here compares a judge with the ship's tiers only: say in the change why a profile cannot matter."""
    source = Path(probos.__file__).parent
    named = {
        path.relative_to(source).as_posix() for path in source.rglob("*.py")
        if re.search(r"\.from_cognitive\(", path.read_text(encoding="utf-8"))
    }
    assert named == {"cognitive/verifier_independence.py", "cognitive/procedure_challenger.py"}
```

### U-7: `src/probos/cognitive/agentic_dispatch.py` (two blocks)

SEARCH:
```python
from probos.cognitive.agentic_disposition import AGENTIC_DISPOSITION  # AD-1180
```
REPLACE:
```python
from probos.cognitive.agentic_disposition import AGENTIC_DISPOSITION  # AD-1180
from probos.cognitive.crew_client import crew_client  # AD-1351
```

SEARCH:
```python
        loop = AgenticLoop(
            llm_client=self._llm,
```
REPLACE:
```python
        loop = AgenticLoop(
            llm_client=crew_client(self._llm, agent_id),  # AD-1351: the runner's, not the client of who delegated
```

### U-8: `src/probos/cognitive/sub_tasks/analyze.py` (two blocks)

SEARCH:
```python
from probos.cognitive.standing_orders import get_step_instructions
from probos.cognitive.sub_task import (
```
REPLACE:
```python
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.standing_orders import get_step_instructions
from probos.cognitive.sub_task import (
```

SEARCH:
```python
            response = await self._llm_client.complete(
```
REPLACE:
```python
            response = await crew_client(self._llm_client, context.get("_agent_id") or "").complete(  # AD-1351
```

### U-9: `src/probos/cognitive/sub_tasks/compose.py` (two blocks)

SEARCH:
```python
from probos.cognitive.standing_orders import get_step_instructions
from probos.cognitive.sub_task import (
```
REPLACE:
```python
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.standing_orders import get_step_instructions
from probos.cognitive.sub_task import (
```

SEARCH:
```python
            response = await self._llm_client.complete(
```
REPLACE:
```python
            response = await crew_client(self._llm_client, context.get("_agent_id") or "").complete(  # AD-1351
```

### U-10: `src/probos/cognitive/sub_tasks/evaluate.py` (two blocks)

SEARCH:
```python
from probos.cognitive.output_grounding import (
    PATH_CHAIN,
```
REPLACE:
```python
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.output_grounding import (
    PATH_CHAIN,
```

SEARCH:
```python
            response = await self._llm_client.complete(
```
REPLACE:
```python
            response = await crew_client(self._llm_client, context.get("_agent_id") or "").complete(  # AD-1351
```

### U-11: `src/probos/cognitive/sub_tasks/reflect.py` (two blocks)

SEARCH:
```python
from probos.cognitive.sub_task import (
    SubTaskResult,
```
REPLACE:
```python
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.sub_task import (
    SubTaskResult,
```

SEARCH:
```python
            response = await self._llm_client.complete(
```
REPLACE:
```python
            response = await crew_client(self._llm_client, context.get("_agent_id") or "").complete(  # AD-1351
```

### U-12: `src/probos/cognitive/dm/reply_pipeline.py` (three blocks)

SEARCH:
```python
from probos.callsign_grammar import CHALLENGE_TAG_PATTERN  # BF-1073 (#2143 F12)
```
REPLACE:
```python
from probos.callsign_grammar import CHALLENGE_TAG_PATTERN  # BF-1073 (#2143 F12)
from probos.cognitive.crew_client import crew_client  # AD-1351
```

SEARCH:
```python
        client = getattr(self.ctx.runtime, "llm_client", None)
        if client is None or not rendered.strip():
```
REPLACE:
```python
        client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.agent_id)  # AD-1351
        if client is None or not rendered.strip():
```

SEARCH:
```python
        client = getattr(self.ctx.runtime, "llm_client", None)
        if client is None:
            self.ctx.response_text = draft
```
REPLACE:
```python
        client = crew_client(getattr(self.ctx.runtime, "llm_client", None), self.ctx.agent_id)  # AD-1351
        if client is None:
            self.ctx.response_text = draft
```

### T-5: `tests/test_bf688_chain_priority_inheritance.py` (one block; it finds the model-calling steps by the old spelling of the call. Any `.complete(` counts now, so the list is wider than before)

SEARCH:
```python
        if "_llm_client.complete(" in path.read_text(encoding="utf-8")
```
REPLACE:
```python
        if ".complete(" in path.read_text(encoding="utf-8")  # AD-1351: whichever client the step asks
```

### T-2: new file `tests/test_ad1351_s2_paths_of_a_member.py`

```python
"""AD-1351 slice 2 (#1650): each path that speaks for a crew member through the ship's client asks her model.

The real client, router and wiring over slice 1's in-process transport; each path is driven through its own entry.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.crew_client import crew_client
from probos.cognitive.dm.reply_pipeline import DmReplyContext, DmReplyPipeline
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import AnalyzeHandler, ComposeHandler, EvaluateHandler, ReflectHandler
from probos.dm_reply import DmReply
from probos.events import EventType
from probos.substrate.identity import generate_agent_id
from probos.tools.delegate_task_tool import DelegateTaskTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from tests.test_ad859a_agentic_executor import _make_runtime
from tests.test_ad934_deliberate import _runtime as _deliberate_runtime
from tests.test_ad1072_agentic_tools import _Agent, _callsign_registry, _delegation_runtime
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES
from tests.test_ad1351_crew_model_profile import (
    CREW,
    OWN,
    SCOUT,
    _Models,
    _reports,
    _ship,
    fake,  # noqa: F401  (a fixture)
)
from tests.test_ad1351_no_profile_golden import _routed
from tests.test_bf629_mesh_synthesis import _runtime as _mesh_runtime

DELEGATE = generate_agent_id("diagnostician", "bashir", 0)
_STEPS: dict[str, tuple[Any, SubTaskType]] = {
    "analyze": (AnalyzeHandler, SubTaskType.ANALYZE),
    "compose": (ComposeHandler, SubTaskType.COMPOSE),
    "evaluate": (EvaluateHandler, SubTaskType.EVALUATE),
    "reflect": (ReflectHandler, SubTaskType.REFLECT),
}


async def _step(name: str, client: Any, **ids: str) -> None:
    handler, kind = _STEPS[name]
    context = {
        "context": "Lynx: I observed latency spikes.", "_agent_type": "counselor", "_callsign": "Ezri",
        "_department": "medical", **ids,
    }
    draft = SubTaskResult(sub_task_type=SubTaskType.COMPOSE, name="draft", result={"output": "Draft response text."})
    prior = [draft] if name in ("evaluate", "reflect") else []
    await handler(llm_client=client, runtime=None)(SubTaskSpec(sub_task_type=kind, name=name), context, prior)


def _on_step(name: str) -> Callable[[Any, str], Awaitable[None]]:
    async def drive(client: Any, agent_id: str) -> None:
        await _step(name, client, _agent_id=agent_id)

    return drive


async def _agentic_run(client: Any, agent_id: str) -> None:
    runtime = _make_runtime(registry=ToolRegistry(), perm_store=ToolPermissionStore(), gap_driver=None)
    await WorkItemAgenticExecutor(llm_client=client).run(
        agent_id=agent_id, instructions="You are a crew member.", task_text="Report the state of sickbay.",
        runtime=runtime, department="medical", tier="standard",
    )


def _dm(runtime: Any, agent_id: str, reply: str) -> DmReplyPipeline:
    return DmReplyPipeline(DmReplyContext(
        runtime=runtime, agent=SimpleNamespace(id=agent_id, agent_type="counselor"), agent_id=agent_id,
        callsign="Ezri", req_message="What is new?", reply=DmReply(body=reply), has_image_attachment=False,
        per_attachment=[], sanity_gate=DmSanityGate(), params={}, message_text="What is new?", sampling_state=None,
        avatar_event_bus=None,
    ))


async def _mesh_answer(client: Any, agent_id: str) -> None:
    runtime = _mesh_runtime(result_text="Result 1:\nTitle: A probe", llm=client)
    await _dm(runtime, agent_id, "[MESH web_search query=probe]").step_4h_mesh_read_parse()


async def _second_look(client: Any, agent_id: str) -> None:
    runtime = _deliberate_runtime(enabled=True, llm_client=client)
    await _dm(runtime, agent_id, "Quick take. [THINK]").step_4j_deliberate_parse()


PATHS: dict[str, tuple[Callable[[Any, str], Awaitable[None]], str]] = {
    **{name: (_on_step(name), "standard") for name in _STEPS},
    "agentic-run": (_agentic_run, "standard"),
    "mesh-answer": (_mesh_answer, "standard"),
    "second-look": (_second_look, "deep"),
}


@pytest.mark.parametrize("path", list(PATHS))
async def test_each_path_asks_her_model(fake: _Models, path: str) -> None:  # noqa: F811
    drive, tier = PATHS[path]
    runtime, client = _ship()
    await drive(client, CREW)

    assert set(fake.calls) == {(_HOSTS[tier], OWN[tier])}
    said = {(kind, data["agent_id"], data["answered_model"]) for kind, data in _reports(runtime)}
    assert said == {(EventType.MODEL_ROUTED, CREW, OWN[tier])}


@pytest.mark.parametrize("profiles", [{}, {"counselor": OWN}], ids=["no-profile-set", "a-profile-of-another"])
@pytest.mark.parametrize("path", list(PATHS))
async def test_each_path_is_the_ships_without_a_profile_of_hers(
    fake: _Models, path: str, profiles: dict[str, dict[str, str]],  # noqa: F811
) -> None:
    drive, tier = PATHS[path]
    runtime, client = _ship(profiles)
    await drive(client, SCOUT)

    assert set(fake.calls) == {(_HOSTS[tier], _NAMES[tier])}
    assert runtime.events and all(event == _routed(tier) for event in runtime.events)  # no event names an agent
    assert not [key for key in client._cache if ":model=" in key]


@pytest.mark.parametrize("ids", [{"_agent_id": ""}, {}], ids=["empty", "missing"])
@pytest.mark.parametrize("name", list(_STEPS))
async def test_a_step_without_an_agent_id_uses_the_ships_model(
    fake: _Models, name: str, ids: dict[str, str],  # noqa: F811
) -> None:
    runtime, client = _ship()
    await _step(name, client, **ids)

    assert set(fake.calls) == {(_HOSTS["standard"], _NAMES["standard"])}
    assert _reports(runtime) == []


@pytest.mark.parametrize("own", [True, False], ids=["own", "none"])
async def test_delegated_work_runs_on_the_delegates_model(fake: _Models, own: bool, tmp_path: Path) -> None:  # noqa: F811
    """The tool holds the client of the member who delegates; the run speaks for the delegate."""
    profiles = {"counselor": OWN, **({"diagnostician": {"standard": "gemini-3-pro"}} if own else {})}
    runtime, client = _ship(profiles)
    callsigns, agents = _callsign_registry(tmp_path, [_Agent(
        DELEGATE, "bashir", instructions="You are Dr. Bashir.", agent_type="diagnostician", department="medical",
        rank="lieutenant",
    )])
    tool = DelegateTaskTool(
        runtime=_delegation_runtime(tmp_path, cs=callsigns, agent_registry=agents),
        llm_client=crew_client(client, CREW), max_depth=1, max_iterations=3, tier="standard",
    )
    result = await tool.invoke({"task": "check sickbay", "to": "bashir"}, {"agent_id": CREW, "thread_id": "t"})

    assert result.error is None and result.output["delegated"] is True
    assert set(fake.models) == {"gemini-3-pro" if own else _NAMES["standard"]}
    named = {data["agent_id"] for _, data in runtime.events if "agent_id" in data}
    assert named == ({DELEGATE} if own else set())  # the delegator is never named
```

### U-13: `src/probos/cognitive/dm/shared_history.py` (four blocks)

SEARCH:
```python
from probos.cognitive.dm.lookup_claim import mask_quoted
```
REPLACE:
```python
from probos.cognitive.crew_client import crew_client  # AD-1351
from probos.cognitive.dm.lookup_claim import mask_quoted
```

SEARCH:
```python
async def _revise(runtime: Any, *, callsign: str, message: str, draft: str, claim: str) -> str | None:
    """One model call for one sentence; None when it fails, takes too long or gives no usable sentence."""
```
REPLACE:
```python
async def _revise(
    runtime: Any, *, agent_id: str, callsign: str, message: str, draft: str, claim: str,
) -> str | None:
    """One model call for one sentence; None when it fails, takes too long or gives no usable sentence."""
```

SEARCH:
```python
    client = getattr(runtime, "llm_client", None)
```
REPLACE:
```python
    client = crew_client(getattr(runtime, "llm_client", None), agent_id)  # AD-1351
```

SEARCH:
```python
        revised = await _revise(runtime, callsign=callsign or agent_id, message=message, draft=text, claim=first.text)
```
REPLACE:
```python
        revised = await _revise(
            runtime, agent_id=agent_id, callsign=callsign or agent_id, message=message, draft=text, claim=first.text,
        )
```

### U-14: `src/probos/config_models/operations.py` (one block)

SEARCH:
```python
            "Dispatched and delegated work, chain steps and the second passes of a direct message do not follow it yet."
```
REPLACE:
```python
            "Judges of crew work are compared with these models too."
```

### T-3: new file `tests/test_ad1351_s2_shared_history_model.py`

```python
"""AD-1351 slice 2 (#1650): the one-sentence revision of AD-1358 S3 is written by her own model."""

from __future__ import annotations

import json
from typing import Any

import pytest

from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES
from tests.test_ad1351_crew_model_profile import _Models, _reports, _ship, fake  # noqa: F401  (fake is a fixture)
from tests.test_ad1358_s1_head_to_head import AGENT_ID
from tests.test_ad1358_s3_shared_history_check import CLAIM, _check, ship  # noqa: F401  (ship is a fixture)


@pytest.mark.parametrize("own", [True, False], ids=["her-model", "no-profile-of-hers"])
async def test_the_revision_asks_her_model(ship: Any, fake: _Models, own: bool) -> None:  # noqa: F811
    # An id that is no generated id is read as an agent type (slice 1), so the profile is keyed by it here.
    runtime, client = _ship({AGENT_ID if own else "counselor": {"standard": "gpt-5.1"}})
    ship.runtime.llm_client = client
    await _check(ship.runtime, CLAIM)

    assert set(fake.calls) == {(_HOSTS["standard"], "gpt-5.1" if own else _NAMES["standard"])}
    assert "You are Ezri." in json.dumps(fake.bodies[0])
    assert {data["agent_id"] for _, data in _reports(runtime)} == ({AGENT_ID} if own else set())
```

### U-K1: `PROGRESS.md` (commit C4; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1650 (YYYY-MM-DD), AD-1351 slice 2 -- a crew member's model speaks for her on every text path.**
- **Why.** After slice 1 a profile held on a member's own client only. Dispatched and delegated work, chain steps and the second passes of a direct message still used the ship's model or the delegator's.
- **Change.** The tool loop, the four chain steps, the answer over search results, the second look at a draft and the one-sentence revision ask the model of the member they speak for. Delegated work runs on the delegate's model.
- **Judges.** The crew verifier, its two reports and the group chat's model signal compare with every model a profile names. The procedure judge keeps the ship's tiers, so a profile cannot loosen its gate.
- **Off by default.** No profile ships, and with none nothing changes. The issue ends here; vision tiers, elastic workers (#1335) and model trials (#1889) are not part of it.
- **Contract.** `prompts/ad-1351-s2-the-paths-that-use-the-ships-client-for-a-member.md`. Tests: `tests/test_ad1351_s2_judges_crew_set.py`, `tests/test_ad1351_s2_paths_of_a_member.py`, `tests/test_ad1351_s2_shared_history_model.py`.

```

### U-K2: `DECISIONS.md` (commit C4; the top of Era V)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1650 -- AD-1351 slice 2: whose model speaks, and which models a judge is compared with (YYYY-MM-DD, #1650)
- **The one who runs, not the one who asked.** Each path takes the client of the member it speaks for at the place of the call, so a delegate never speaks with the delegator's model.
- **A judge of crew work is compared with every model the crew runs on**, whoever did the work: the ship's text tiers and all profile models.
- **The procedure judge is the exception.** The dream services write procedures on the ship's client. A wider set would switch off the rule that only independent judgements count as soon as one member runs on the judge's family.
- **Accepted.** A profile on the judge's family, or on a family the ship does not know, takes the word independent from every crew verdict.

```

## 8. Verified Against Codebase (2026-12-28, `G:\tmp\bld-ad1351g`)

Paths under `src/probos/` unless given. Each row was read or searched there.

| Claim | Evidence |
|---|---|
| The dispatch loop, the only use of `self._llm` beside the delegation tool | `cognitive/agentic_dispatch.py:2568, 3604, 4442-4443` |
| The delegation tool keeps the first client and runs as `target.id` | `cognitive/agentic_dispatch.py:3600-3604`; `tools/delegate_task_tool.py:458, 467, 494-495` |
| The compactor is given the loop's client | `cognitive/swe_harness/agentic_loop.py:1411, 2424-2427` |
| One `complete(` in each of the four steps, inside a `try` | `cognitive/sub_tasks/analyze.py:621-622`, `compose.py:704-705`, `evaluate.py:583-591`, `reflect.py:513-521` |
| `_agent_id` in the steps' context is the member's slot id | `cognitive/cognitive_agent.py:6456, 6489, 6641, 6682` |
| The two reads of the client in the reply pipeline, each with other text after it | `cognitive/dm/reply_pipeline.py:1623-1624, 2352-2354` |
| `_revise`, its client, its call | `cognitive/dm/shared_history.py:469-473, 530` |
| `crew_client` returns the ship's object without a profile, takes a wrapper off, passes None through | `cognitive/crew_client.py:45` and below; slice 1's contract, U-N1 |
| An id that does not parse is read as a type; an empty id finds nothing | `cognitive/model_router.py:190-202`; blank types are refused, `config_models/operations.py:658-660` |
| The policy, its fields and its methods | `cognitive/verifier_independence.py:91-144` |
| The five callers | `__main__.py:367`, `doctor/checks/verifier_check.py:37`, `startup/finalize.py:2682`, `cognitive/procedure_challenger.py:691`, `cognitive/independent_convergence.py:348` |
| The procedure judge's requirement and its count rule | `cognitive/procedure_judge.py:197, 203-206, 235-238` |
| Dream services and the challenger get the runtime's client | `runtime.py:3362`; `startup/dreaming.py:177, 192`; `cognitive/dreaming.py:161, 690-696, 2065-2069` |
| Known families | `cognitive/model_registry.py:107-118` |
| The tests that call the four callers pass a real `SystemConfig` | `tests/test_ad867_crew_orchestrator.py:177`, `test_ad1126_verified_finalization.py:718-719`, `test_ad1127_crew_session_lifecycle_recovery.py:3295, 3358`, `test_ad1125_room_bound_execution.py:362-367` with its `_config`, `test_ad1327_verifier_independence.py:764-770`, `test_ad1428_s3_independent_convergence.py:329-404` |
| The wiring equality of AD-1327 holds with no profile | `tests/test_ad1327_verifier_independence.py:894` |
| #1750's slice 4 is in main | `git log origin/main`: `778a254d1`, merged by `627fc77d7` |
| Six constructions of the executor, two of the loop, four of the steps | Grep `AgenticLoop\(\|WorkItemAgenticExecutor\(\|(Analyze\|Compose\|Evaluate\|Reflect)Handler\(` |
| The architecture baseline records triggers, not sizes | `scripts/check_architecture_principles.py:55-58`; `tests/test_ad1324_srp_layout.py:73-90` |
| The shipped config has no ceiling, the orchestrator on, no verifier model | `config/system.yaml:1336-1338, 2411`; Grep `llm_model_` lists none for the verifier |

**Read only, not run:** every count and every test here. I imported nothing and ran no pytest. In `test_ad1125_room_bound_execution.py` I read that `_runtime` calls `_config`, not the body of `_config`; S1 runs that file.

## 9. Absence Verified (2026-12-28)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No sixth caller of the policy's builder | Grep `from_cognitive\(\|VerifierJudgePolicy\(` in `*.py` | the five, the definition, and tests | yes |
| Only T-5 pins the old spelling of the steps' call | Grep `_llm_client\.complete\(\|llm_client=self\._llm\|runtime, ['"]llm_client` in `tests` | `test_bf688_chain_priority_inheritance.py:112`, and a comment in `test_ad1072_agentic_tools.py:611` | yes |
| No other file of `sub_tasks` calls a model | Grep `\.complete\(` in `cognitive/sub_tasks` | the four lines | yes: T-5's wider word finds the same four |
| No test pins the operator's words that U-1 changes | Grep `crew tier\|same model as\|different family` in `tests`, and `Until then each verdict\|every crew tier` in `src, tests, ui/src, docs/development` | comments in two tests; the product's own lines | yes |
| No test calls or names `_revise` | Grep `_revise\b\|_synthesize_mesh_read` in `tests` | none (`docx_revise` is another name) | yes |
| No caller passes a compactor with a client of its own | Grep `SessionCompactor\(` in `src/probos` | three, each without arguments | yes |

**Existing tests and generated documents that move:** T-4, T-5, `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, the ledger pair. The seam registry of AD-1343 and the class list SK8 of AD-1346 do not: no `crew_*` module and no client class changes.

## 10. License posture

No dependency is added, removed or upgraded. No third-party code, text or data is copied. `THIRD_PARTY_LICENSES` does not change.

## 11. Prior Art and Blind Spots

- **Internal:** slice 1 (`crew_client`), AD-1327 (the policy), AD-1326 (the requirement that decides 2.2). All used, none changed.
- **External:** none searched. This wires an existing helper into named call sites. `reference-projects.md`: considered, deferred.
- **Blind spots found:** the wider judges' set would loosen the procedure judge (2.2); a test finds the steps by the spelling of their call (T-5); the operator's report would have named a "crew tier" where it means a profile.
- **Rejected, heavier:** a judge's label per worker (needs the worker's id at three callers, and hides a shared family); a context variable for the member (slice 1, 2.2).
- **Considered, later:** more families in `_FAMILY_MARKERS`, so that a Grok or MAI profile does not read as `unknown`.

## 12. Acceptance criteria

- [ ] With no profile, `test_ad1351_no_profile_golden.py` passes unchanged and T-2's 14 no-profile nodes pass before and after.
- [ ] Each of the seven paths of T-2 and the revision ask her model, and the record names her id.
- [ ] Delegated work never uses or names the delegator's profile.
- [ ] A judge of crew work is not called independent of any profile model or its family. The procedure judge still does not count a fallback answer.
- [ ] Each mutant is red, the control is not. PK1 to PK3 as stated.
- [ ] `config/system.yaml` is unchanged and no profile ships.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** SEARCH/REPLACE blocks: U-1 8, U-2 1, U-3 1, U-4 2, U-5 2, U-6 1, T-4 1 (C1: 16); U-7 2, U-8 2, U-9 2, U-10 2, U-11 2, U-12 3, T-5 1 (C2: 14); U-13 4, U-14 1 (C3: 5); U-K1 1, U-K2 1 (C4: 2). Together 37. New files 3. Paths 26: this contract 1; product 14; tests 5; generated docs 2; trackers 2 and the ledger pair 2. Placeholders: the date, twice.

## 13. Review brief (GPT Diff Reviewer): properties to verify

1. With no profile for the member, each changed line gives the ship's client object itself, so requests, routing events and cache keys are what they were.
2. Each changed path passes the id of the member it speaks for. An empty or missing id gives the ship's client and raises nothing.
3. A delegated run speaks with the delegate's model or the ship's, and never names the delegator.
4. The four steps still pass the inherited priority, and their error paths are unchanged.
5. A missing client (`None`) still takes each path's existing branch.
6. The policy for crew work holds the ship's three tier models and every profile model. With no profile it equals the old policy.
7. The procedure judge's set, its requirement and its count rule are unchanged by any profile.
8. The revision keeps its one request, its exact tier and its wait.
9. In the commit order, no commit runs judged work on a model that the label does not know.
10. T-5 and T-4 are not weaker than before: T-5 finds at least the files it found, T-4 names one reader more.

## 14. Pull request paragraph and ending comment

> **#1650, AD-1351 slice 2 of 2.** A crew member's own model now speaks for her on every text path: dispatched and delegated work, the four chain steps, the answer over search results, the second look at a draft, and the one-sentence revision about a shared past. Delegated work runs on the delegate's model, not on the delegator's. Judges of crew work are compared with every model that a profile names, so a judge never reads as independent of a model that the crew uses. The procedure judge keeps the ship's tiers: procedures are written on the ship's client, and a wider set would have loosened its rule that only independent judgements count. No profile ships, and without one nothing changes. Vision tiers are not part of this. Refs #1650.

Ending comment for #1650, to post after the merge:

> AD-1351 is merged in two slices, and the four acceptance lines are met.
>
> **What you can do now.** Name an agent type and its models under `model_routing.crew_model_profiles` in the config file, for example `code_reviewer: {standard: gpt-6.1-sol}`, then restart. The tiers are fast, standard and deep. A tier you leave out stays with the ship's model. No profile ships: the choice is yours, and a Ship Trial comes before an unproven model. From the design input of 2026-12-24: tell a member before her model changes.
>
> **What the tests prove.**
> - With no profile, model choice, routing events and cache keys are unchanged.
> - A member with a profile gets her model for each tier, within the cost ceiling and the stakes floor, on every text path that speaks for her.
> - Each such call records which model answered. If hers does not answer, the ship's models are asked as before.
> - A reviewer on another model family reads as independent, and on the same model or family it does not. Judges are compared with every model that a profile names.
>
> **What only your live check shows.** The tests use a stand-in for the proxy. After the restart, look for the log line `AD-1351: crew model profiles:` with your entry, then talk to that member and look for `AD-1351: crew model call` with `own=True`. `own=False` means that the ship's model answered in her place. Whether a model suits a member is for the trial.
>
> **Good to know.**
> - With a cost ceiling set, a model without a known price is not asked. The shipped config sets none.
> - If a profile uses the crew verifier's own model or family, or a family the ship does not know (Grok and MAI today), verdicts on crew work no longer read as independent.
>
> **For the HXI lane:** show a member's model profile on her crew profile, read-only. `GET /api/config` carries it under `model_routing.crew_model_profiles`, by agent type. An empty map means the ship's tier models. The settings route refuses to write it.
>
> **Not part of this:** vision tiers, elastic workers with a profile (#1335), model combinations as trial arms (#1889). Recorded apart: the Counselor's avatar refinement reads a field that the model reply does not have.
