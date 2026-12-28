# AD-1351 slice 1 -- a model profile per crew member, over the ship's tier table

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1 to v1.5)

**One slice is not bounded.** The whole change is 15 product files and about 1,800 contract lines, past both bounds of the request (about 12 and about 700). Since v1.1 slice 2 has small edits in six more files, one of them (`startup/finalize.py`) also in slice 1. It is split in two:

| Slice | What | Product files | Crew sites served |
|---|---|---|---|
| **1, this contract** | setting, router, client, cache, record, settings route, each agent's own client, the code reviewer | 8 | 12 |
| **2, ends #1650** | first the judges' crew set takes the profile models; then the paths that use the ship's client for a member: tool loop, four chain steps, two passes of a direct message, her one-sentence revision (section 3.1) | 7, and 6 with one line or one method each | 10 |

Main works after each slice with no profile set. **Set no profile before slice 2 is merged.** Until then a profile holds in part. Her own tool turns follow it, because those executors get her client (`cognitive_agent.py:2704, 5175, 6018`). Dispatched work and chain steps do not (`finalize.py:2616, 3897`). Work she delegates runs on **her** model instead of the delegate's (`agentic_dispatch.py:3604`). This file is still longer than 700 lines: the code and test text to build is most of it. A smaller first slice would be a setting that nothing obeys.

**Status:** v1.5, ready for the rebuild. Revision 5 (section 20) answers the broad gate: the reply's model name is shown in a form that encodes as UTF-8. From v1.4 one block of U-2 and one node of T-2 change (with one import), nothing else that is built. Sections 16 to 19 keep revisions 1 to 4.
**Issue:** #1650. **Number:** AD-1351, as the issue gives it. No new number.
**Dependencies:** AD-463, BF-886, AD-1324, AD-1327 (all merged). In flight beside it: the slice of #1750 (`shared_history.py`), and the batch in `perception/consumer.py` and `bridge_alerts.py`. This slice touches none of those files.
**Base:** current main `cbe8c6679`, read at `G:\tmp\bld-gatec4`. Every line number is a reading of that tree; the blocks go by text. What v1.2 adds was read at `919f5528d` (`G:\tmp\bld-main-base3`) and on the v1.1 candidate (`G:\tmp\bld-ad1351b`). What v1.3 adds was read on the v1.2 candidate (`G:\tmp\bld-ad1351c`). Main is now `627fc77d7`: it moved seven paths, of which the blocks touch only `PROGRESS.md` and `DECISIONS.md` (C2). What v1.4 adds was read on the v1.3 candidate (`G:\tmp\bld-ad1351d`, tree `c687926d`) and its base `627fc77d7` (`G:\tmp\bld-main-base4`). What v1.5 adds was read on the v1.4 candidate (`G:\tmp\bld-ad1351e`, tree `995473a9`, head `b06dd174`), on the same base.
**Size:** 8 product files (1 new, 7 changed), 2 new test files, 6 existing test files, 2 generated docs.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## 1. Problem, and the rulings kept

The router picks a model by tier only. Two crew members who ask for `standard` get the same model, so a crew reviewer and a crew builder cannot differ, and a model cannot be tried on one member.

Rulings 1 to 6 of `queue13` stand; the census proves none of them wrong. Two are made exact here:

- **Ruling 2** (set `agent_id` only with a profile) is met without touching the request at each site: a client wrapper sets it, and exists only for a member with a profile (2.2).
- **Ruling 4** ("takes the existing fallback"): her model is **one attempt in front of today's chain**. If it does not answer, today's whole chain runs, starting with the ship's model of the same tier (2.3).

## 2. Decisions

### 2.1 (a) The setting

`model_routing.crew_model_profiles`: agent type -> tier -> model id. Default `{}`. It lives in `ModelRoutingConfig` (`config_models/operations.py:631`), beside the ceiling it obeys. Tiers are `Literal["fast", "standard", "deep"]`, so a vision tier does not parse. A blank or padded name, an empty tier map, and a profile with `enabled: false` do not parse either.

| Key | Verdict |
|---|---|
| **agent type** | **chosen**: set in code, stable, one per post |
| callsign | rejected: a crew member picks her own callsign at commissioning (`agent_onboarding.py:657-698`), so she could pick the profile |
| agent id | rejected: carries a pool, an index and a hash; hard to write by hand |

An id gives its type through `parse_agent_id` (`substrate/identity.py:54`), filled by `generate_agent_id` for each pool agent. An id that does not parse is taken as the type itself: the build pipeline's reviewer has the id `code_reviewer` (`builder.py:3578-3581`).

**The name.** v1 called it `crew_models`. That word is taken: `VerifierJudgePolicy.crew_models` and the argument of `classify_independence` are the flat list of models the crew runs on (`verifier_independence.py:68, 102`). `crew_profiles` is taken too (personality files and their store). `crew_model_profiles` is free, so one scan for the word finds every reader of the setting.

**Where the logic lives.** A class of its own, `CrewModelProfiles`, in `model_router.py`. `ModelRouter` builds it with its own ceiling and event sink and holds it as `profiles`.

| Rank | Option | Verdict |
|---|---|---|
| **1** | A second class in the same module | **chosen**: `ModelRouter` stays at its 12 direct methods; the import graph does not change; it shares `_within_ceiling`, `_priced` and `_correlation_payload` without reaching into another module |
| 2 | A class in a new module | the router builds it and it needs the router's module: an import cycle, or private names read across modules |
| 3 | Two of the five methods as functions, so `ModelRouter` has 15 | meets the count, not the principle; the next method trips it |
| 4 | A row in the architecture baseline | new debt that the code can avoid |

### 2.2 How a call says whose it is

`crew_client(client, agent_id)` gives the ship's own client object when that member has no profile, and a `CrewModelClient` when she has one. The wrapper sets `agent_id` on a request that has none and passes everything else through. It always starts from the ship's client, so wherever it is called a wrapper of another member is taken off: in a review now, in a delegation with slice 2.

| Rank | Option | Verdict |
|---|---|---|
| **1** | A wrapper where a member takes her client | **chosen**: 1 line in `CognitiveAgent.__init__` covers 11 text sites; with no profile it is the same object |
| 2 | `agent_id=` at each construction site | more sites, collides with `**_tier_extra` of the agentic loop, and each new site must remember it |
| 3 | A context variable | crosses tasks silently; a ship service called inside her turn would go out on her model |

**The stop table (AD-1343).** That table lists every model call in the `crew_*` modules, so that no call under a crew member's name can start after the Captain stopped her: each needs a stop question before it, with no await between. The wrapper's `complete` is such a call by its text, but it starts nothing: it passes on a call that someone else made.

| Rank | Option | Verdict |
|---|---|---|
| **1** | A row of a new class, `forward:`, and a check of what that word claims (T-6, T-7) | **chosen**. Two facts keep the protection. The method is itself named `complete`, so whoever calls it is a `complete` call site of its own, seen by the same census. And its one model call is its only await, so a caller's stop question still has no await between it and the ship's client. A second model call or another await in it turns the test red (M25) |
| 2 | A module name outside `crew_*` | passes with no test change, but the file then falls to the report that gates nothing: a real model call added to it later would not be seen |
| 3 | A `ship:` row | false: that class means no crew identity, and the wrapper puts her id on the request |
| 4 | A stop question inside the wrapper | only members with a profile would have it; a new stop site and shadow row for a rule that each caller already holds |

**The gateway's census (AD-1346, test SK8).** The work ticket is checked at one place for every model call: the first statement of `OpenAICompatibleClient.complete`. SK8 lists every class in `src` whose base is `BaseLLMClient`, because such a class with a transport of its own would go round that check. It also holds that only the gateway calls `_complete_inner`, `_call_openai` and `_call_ollama_native`. The wrapper is a third such class, without a transport.

| Rank | Option | Verdict |
|---|---|---|
| **1** | SK8 lists the wrapper, with the reason (T-8) | **chosen**. The census stays complete and names what is there. What the wrapper may do is held in three places: the `forward:` row (one model call, `self.ship.complete`, and no other await), SK8's own two call sets (it may not call the gateway's internals, M26), and the egress census of AD-1346 (an `httpx`, `aiohttp` or `urllib` call in any file of `src` needs a row). No product code changes |
| 2 | The wrapper drops the base and only forwards | every test passes, because the census no longer sees the class: a transport added to it later would not be seen here either. It also stops being what its receivers declare: the builder's functions, the tool loop, the native builder and the compactor all take a `BaseLLMClient`. M27 turns this option red |
| 3 | SK8 counts only classes that call a transport | the list would then follow from the calls it is there to guard; a new client with an unknown transport would pass |
| 4 | SK8 repeats the wrapper's own check | the same rule in two tests; the `forward:` row holds it, and that row cannot be dropped, since each model call in a `crew_*` module must have one |

### 2.3 (b) The attempt, the ceiling, the floor

- Her model is tried at the **first tier the floor admits**, on that tier's endpoint, key and timeout. An exact-tier request stays in its tier.
- **An unpriced model under a ceiling is refused**, as BF-886 does for the ship's models. So is one priced above it. The ship's model of the same tier then serves, and the event names the ceiling. No price means no way to show that it fits.
- **Her attempt does not count in the tier's health**, for or against, and an empty answer of hers does not count toward the endpoint's breaker. Otherwise a wrong model name for one member would report a tier as unreachable for the whole ship after three calls.
- **An empty reply of hers is no answer, on a native (Ollama) endpoint too.** The ship's own native attempts keep today's rule, where an empty reply is an answer.

| Rank | Option for her empty native reply | Verdict |
|---|---|---|
| **1** | It fails her attempt at once, and the ship's chain runs | **chosen**: one condition; the ship's model gets its turn |
| 2 | The same, after one more try on a new socket as BF-612 does for the other formats | that retry is for a proxy's rotated session; a native server is local and has none (`test_bf612_empty_content_retry.py:306-308` says so). It would cost a second local generation and recycle a pool the ship shares |
| 3 | An empty native reply is a failure for the ship's attempts too | changes the ship's chain with no profile set |

### 2.4 (c) The cache

The key is today's key when no profile model was chosen, byte for byte. Otherwise it ends in `:model=<id>`. When the ship's model answered in her place, the entry stands under her key and names the model that answered. A replay counts as hers when the entry's model is the one her profile names.

### 2.5 (d) What records the model that answered

| Path | Record |
|---|---|
| Every answered text-tier call of a member with a profile: live, or a cached reply on either path | one INFO line and one event, with `agent_id`, `request_id` and the new keys `answered_model` and `cached`; the kind is in the next table |
| The one-shot call | the journal's `model` column, already `answered_model_name(response)` (`cognitive_agent.py:4960`) |
| The chain steps (slice 2) | the same column, already so (`sub_task.py:717`) |

| Who answered | Event | WARNING |
|---|---|---|
| the model her profile names | `MODEL_ROUTED` | no |
| the ship's, in place of a model her profile names (it did not answer, or the ceiling refuses it) | `MODEL_FALLBACK` | once per tier, model and reason |
| the ship's, at a tier her profile leaves out | `MODEL_ROUTED`, reason `the crew model profile names no model for tier <tier>` | no: that is what the profile says |

The ship's own choice emits its routing event beside these, as today; `answered_model` tells the two apart. A cached reply follows the same table, by the model that made it, with `cached` true. An entry under the ship's own key may have been made by another member's call; the report names the member who got it now.

**The rule of v1.1 stays, and the code now meets it.** Its one limit is made exact: text tiers. No profile can name a vision or verifier model, so nothing of hers is decided there. Not reported either: a call that nobody answered, and any call of a member with no profile, whose events must stay what they are. This meets the issue's "recorded per call": every call that a profile can steer has its record, and on every path the response itself names `answered_model`.

| Rank | Option for cached replies and left-out tiers | Verdict |
|---|---|---|
| **1** | Report both | **chosen**: the log can then answer "which model spoke for her" for each request |
| 2 | Report live answers only, and state it | smaller, but a replayed answer has no line under its request id, and a gap in the log would mean either "cached" or "lost" |
| 3 | A left-out tier as `MODEL_FALLBACK` | false: nothing fell back; a sparse profile would warn on every normal setup |

`classify_independence` takes names, so it reads `response.answered_model` with no change. When the reply names another model than the one asked for, one WARNING per pair says so. It can be a dated name of the same model, and the text says that.

**A name is compared whole and shown short (v1.4).** The provider chooses the name in the reply, and nothing limits its length. Three uses, three rules:

- **Compared:** the whole name, normalised, against the whole name sent.
- **Remembered:** the SHA-256 of the whole name, 64 characters, as part of the repeat key. Two different names have two keys; one name has one, whatever its length.
- **Shown:** first made writable, then cut to 200 characters, in the event's `answered_model`, the INFO line and the WARNING. Writable means that it encodes as UTF-8: half a surrogate pair stands as its escape, the six characters `\ud800` (v1.5). Every other name is shown as it is. Neither step decides anything.

| Rank | Option | Correct | Safe | Compatible, reversible | Fit | Cost to validate |
|---|---|---|---|---|---|---|
| **1** | Compare whole, remember a digest, show 200 characters. **Chosen** | all three cases | memory stays small | event and signatures as in v1.3; private to one module | one rule per use | 4 nodes, 6 mutants |
| 2 | Compare whole, remember the whole name | all three cases | up to 256 names of any length are held | the same | the memory's limit counts entries, not size | the same |
| 3 | Cut the name where the reply is read | no: the same fault, one step earlier | small | changes `LLMResponse.answered_model`, which the judges and the journal read | the reader keeps it verbatim on purpose (AD-1327) | every reader |
| 4 | Limit a profile's model id to 200 characters | no: a reply's name can still differ after the cut | small | refuses a setting that works | a rule for the wrong party | config tests |
| 5 | A higher limit | no: it moves the fault | grows | larger events | none | 1 node |

**The memory's limit holds.** `_is_new` keeps at most 256 keys and then starts empty again (BF-886), so after that a pair can warn once more. Of a key's three parts, one is a tier and one is the model id sent. The third is a digest, or the ship-in-her-place reason, which is built from ids in the config. So no part grows with a reply.

**A model id in the config has no length limit, and needs none.** The validator refuses blank and padded ids only. A profile's id is the Captain's own text, there are at most three per profile, and it goes out as written. Events and lines show it whole, as they do the ship's tier models today.

**Declared:** two names that differ only after 200 characters give two WARNING lines that read alike. So do a name with half a surrogate pair and one that holds the same escape as plain text. The whole name, as the provider sent it, stands on the response.

`MODEL_ROUTED` and `MODEL_FALLBACK` are live events, not stored ones (`event_persistence.py:305-306`). For a tool-using turn the stored record is the log line. A stored row for each step of that loop does not exist for any model today and is not added here.

### 2.6 (e) Who can write the map

| Writer | Reaches it? |
|---|---|
| The Captain, in the config file | yes; read at boot |
| `POST /api/config` (the settings screen) | **refused by this slice** (U-6): the route takes any path that is not a secret, so without the block it could |
| An agent's file tools | no: `protected_write_refusal` covers the loaded config, the checkout's and `~/.probos/config.yaml` (BF-911) |
| A prompt, a tool, a directive | no: nothing reads the name (section 10) |

**Declared:** a shell command that the Captain or the consensus gate approves can edit the file, as it can edit every setting.

### 2.7 Declared

- A model that fails slowly costs its tier's timeout before the ship's model is asked, and a rate-limited one its retries.
- If her call is the breaker's single recovery probe and her model fails, the cooldown starts again (15 s), as for any call.
- The spend record's price is empty for a profile model that is not also a tier model of the ship. Tokens are charged as before.
- If her profile names the same model as the ship's tier, a cached reply of it reads as hers, whichever attempt got it. The model named is right in both cases.
- No context-window check: the router has none for any model.
- **The shadow ticket check now compares her id.** The gateway presents `request.agent_id` to the work ticket's check (`llm_client.py:1509`). Without an id it compares no principal; with the wrapper it compares hers. On her own turns that is the ticket's own principal. For work she delegates in slice 1, the ticket is the delegate's and the id is hers, so the check counts `ticket_principal_mismatch` where it counted `ticket_live`. The finding is true: the delegate is speaking with her client. The check blocks nothing (AD-1346 is in shadow), but the count is stored and stands in the shadow report (`admission/report.py:58-59`). Slice 2 ends it, since the delegate then gets a client of its own. With no profile set, nothing changes. A reading, not run.
- A change needs a restart. A Ship Trial before an unproven model is the Captain's step, not a gate in code.
- **The judges' crew set does not hold the profile models yet.** `VerifierJudgePolicy.from_cognitive` lists the ship's three tier models. A judge on the model of a member with a profile could read as `independent`. Ruling: slice 2 adds them, before any judged work runs on a profile. Slice 1 cannot mislabel a verdict, by what each reader judges:

| Reader of `from_cognitive` | What it does with the set | In slice 1 |
|---|---|---|
| `startup/finalize.py:2682` (crew verifier) | labels each verdict on crew work | right: that work runs on the ship's client (`finalize.py:2616`) |
| `procedure_challenger.py:691` (procedure judge) | labels, and counts only `independent` answers | right: the dream services that write procedures use the ship's client (section 3), and the model that wrote the challenger is added per call (`procedure_judge.py:223-224`) |
| `__main__.py:366`, `doctor/checks/verifier_check.py:37` | print the configured label | describe the ship's tiers only |
| `independent_convergence.py:348` | records a model signal that never counts toward independence (its docstring, lines 49-54) | can record `single_family` beside a profile of another family |

## 3. Census of `LLMRequest(` in `src/probos`

Run: Grep `LLMRequest\(`. 85 matches; 5 are no call (`llm_client.py:3505` and `skill_designer.py:44, 70` are prompt text, `routers/agents.py:3325, 3756` are comments). **80 sites: 23 crew voice, 45 ship service, 12 vision.** Of the 23, slice 1 serves 12, slice 2 serves 10, and 1 is left out. No site needs an `agent_id=` of its own. Today only the armed tier choice sets `agent_id` (`agentic_loop.py:1854`, through `_tier_extra`).

| Crew voice (text) | Sites | How it learns the member | Change |
|---|---|---|---|
| `cognitive_agent.py:4884, 4890, 7628, 7862, 9367, 13552` | 6 | `self._llm_client` | U-4 |
| `agent_onboarding.py:689` (she picks her name) | 1 | `agent._llm_client` | none: U-4 |
| `architect.py:300`, `builder.py:605, 858, 2250` | 4 | the agent's own client, passed on (`builder.py:2537`) | none: U-4 |
| `code_reviewer.py:118` | 1 | `self.id`; the client is an argument | U-5 |
| `swe_harness/agentic_loop.py:1869, 1885` | 2 | the executor's `agent_id` | slice 2; her own tool turns follow U-4 already |
| `swe_harness/session_compactor.py:123` | 1 | the loop's client: her own session, shortened | slice 2, with the loop |
| `sub_tasks/analyze.py:613`, `compose.py:696`, `evaluate.py:584`, `reflect.py:514` | 4 | `context["_agent_id"]`, set at `cognitive_agent.py:6455-6681` | slice 2 |
| `dm/reply_pipeline.py:1632, 2360` | 2 | `self.ctx.agent_id` | slice 2 |
| `dm/shared_history.py:462` | 1 | a new argument | slice 2 |
| `counselor.py:916` | 1 | -- | **left out**: line 918 reads `response.text`, which `LLMResponse` does not have, so the path always ends in `refinement_empty`. A separate defect; report it |

| Ship service, left on the ship's models | Sites |
|---|---|
| `agent_designer:298`, `agent_patcher:117`, `skill_designer:118`, `skill_forge:273`, `research:145, 264`: building agents and skills | 6 |
| `builder.py:3646`: the repair step of the approved build, run by the pipeline with the ship's client and no crew id. The native build loop is the same case (`native_builder.py:145`, no site of its own) | 1 |
| `causal_reasoning:311`, `correction_detector:104`, `insights:312`, `dreaming:2907`, `evidence_collector:365`, `guided_reminiscence:301, 437`, `relationship_inference:117`, `prober:139`, `procedures` x8, `nl_graph_query:225, 344`: analysis and memory services | 19 |
| `crew_synth:999, 1038`, `crew_verifier:1477, 1924`, `procedure_judge:249`, `escalation:299`: orchestration and judges; a judge has its own tier (AD-1327) | 6 |
| `communication_benchmarks:145`, `confab_probe:231`, `qualification_tests:155, 394`: tests and scoring; one scorer for all | 4 |
| `decomposer:414, 508`, `json_extract:169`, `schedule_parser:162`, `llm_decomposer:146`, `runtime.py:7386`, `routers/chat.py:1500, 1664`, `llm_classifier:144`: the Ship's Computer | 9 |

Sums: crew 6 + 1 + 4 + 1 + 2 + 1 + 4 + 2 + 1 + 1 = 23; ship 6 + 1 + 19 + 6 + 4 + 9 = 45; vision 12; together 80.

**Vision (12, ruling 5):** `cognitive_agent.py:4871`, `render_verification.py:287, 291`, `vision_intent_divergence.py:203, 207`, `self_render_verify.py:135, 139`, `perception/consumer.py:1247, 1326`, `routers/chat.py:774`, `browser/actions.py:1300`, `browser/compute_use.py:207`. The first goes out on her own client, so it carries her id; the client looks up no profile outside the text tiers.

### 3.1 Slice 2, for its own contract

**First commit: the judges' crew set (2.7).** The policy's crew models become the ship's text tier models and every model named in a profile. All of them, not the worker's own: the judge is then never called independent of a model the crew uses, and no caller has to say who did the work. Files: `verifier_independence.py` (the builder of the policy takes the profiles) and its five callers, one line each. `classify_independence` does not change. It goes first so that at no commit does judged work run on a model the label does not know.

Then each path takes `crew_client(<the ship's client>, <her id>)`, built here.

| File | Place | Her id |
|---|---|---|
| `agentic_dispatch.py` | the one `AgenticLoop(` construction, `llm_client=self._llm` | `agent_id` |
| `sub_tasks/{analyze,compose,evaluate,reflect}.py` | the one `await self._llm_client.complete(` in each | `context.get("_agent_id") or ""` |
| `dm/reply_pipeline.py` | `_synthesize_mesh_read` and `step_4j_deliberate_parse`, the line that reads `llm_client` | `self.ctx.agent_id` |
| `dm/shared_history.py`, **in its own commit** | `_revise` gains `agent_id`; its one call is in `check_shared_history` | the new argument |

The #1750 slice changes `_texts_support` only, so the last row does not overlap it; the anchors are the two function names. `cognitive_agent.py` is not touched by either in-flight item. Slice 2 also drops the last sentence of the setting's description (U-1).

## 4. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `prompts: the contract of AD-1351` |
| F0 | T-1 to T-8 only, on C0 (section 5) |
| C1 | U-1 to U-7, T-1 to T-8, the two generated docs. Subject: `routing: a model profile per crew member over the ship's tier table (AD-1351 slice 1)`. Body ends `Refs #1650.` |
| C2 | U-K1, U-K2, the ledger pair by its generator. Subject: `trackers: AD-1351 slice 1` |

Generated, never by hand: `PY scripts/gen_config_reference.py` and `PY scripts/check_config_facade.py --update-baseline`. What the facade baseline may move is in PK3.

**May not:** edit `config/system.yaml`; add an event type; change `ModelRouter.choose`, `preview` or `_decide`; register a profile model in the registry (it would become a candidate for the whole crew).

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a golden node that is red on C0; an existing test that needs a change other than T-3 to T-8; any change to the JSON golden of `test_ad1152_agentic_correlation.py`; an import cycle (PK1); a new row or a new trigger in the architecture check (PK4).

**No stop:** if main moved the field count before the build, T-4 counts one up from the number main has; report it.

## 5. Tests

| Id | File | Nodes | On C0 |
|---|---|---|---|
| T-1 | `tests/test_ad1351_no_profile_golden.py` (new) | 8 | 8 passed: it pins today's bytes and must pass before and after |
| T-2 | `tests/test_ad1351_crew_model_profile.py` (new) | 49 | 1 collection error (`probos.cognitive.crew_client` does not exist), 0 passed |
| T-3 | `tests/test_ad1270e2e_operations_models.py`, one line | 0 new | 2 failed, 191 passed: the dump tests of `ModelRoutingConfig` |
| T-4 | `tests/test_ad1270e1_config_facade.py`, one line and its comment | 0 new | 1 failed (`test_committed_baseline_records_the_measured_surface`), 132 passed |
| T-5 | `tests/test_ad1152_agentic_correlation.py`, three lines | 0 new | 3 failed with `KeyError: 'crew_model_profiles'`, the rest pass: `test_default_off_matches_pinned_base` and both nodes of `test_default_off_golden_pins_only_descriptor_owner_platform` |
| T-6 | the seam registry of AD-1343 (path in section 8), one row and its comment | 0 new | with T-7: 2 failed, 20 passed in `test_ad1343_stop_seam_inventory.py`: `test_every_crew_model_call_is_classified`, `test_each_attributed_crew_model_call_is_checked_with_no_await_between` (the row names a file that is not there yet) |
| T-7 | `tests/test_ad1343_stop_seam_inventory.py`, seven lines in one test | 0 new | see T-6 |
| T-8 | `tests/test_ad1346_admission_ticket_sinks.py`, the class list of SK8 and its docstring line | 0 new | 1 failed, 9 passed: `test_in_src_the_gateway_alone_calls_the_completion_internals_and_the_model_clients_are_the_two_known` (it lists a class that is not there yet) |

T-1 to T-8 were measured on v1.3 and came out as the table says; on v1.4 the two new files gave 57 passed. The one node that v1.5 changes is a reading. Each test's expected result on C1 is a pass: 57 in the two new files, at `-n 0` and at `-n 2` (section 6). SK8 keeps its name: the two clients that send a request themselves are still the two known.

| Finding of the first review | Node that is red without its change |
|---|---|
| scanner | the two of T-6 |
| R1 | the three of T-5 |
| R2 | `test_an_empty_native_answer_of_hers_goes_to_the_ships_model`; T-1's `test_an_empty_native_answer_of_the_ships_model_is_still_an_answer` holds the other side |
| R3 | `test_a_cached_reply_is_reported_as_the_call_that_got_it`, 4 nodes: both cache paths, her reply and the ship's |
| R4 | `test_a_tier_the_profile_does_not_name_is_the_ships_and_is_recorded` |
| F1 (second review) | `test_a_long_name_is_compared_whole_and_shown_short`, 3 nodes: `same`, `other-after-200`, `two-that-start-alike`. All three are red on the v1.3 product |
| the broad gate (v1.5) | `test_half_a_surrogate_pair_in_a_reply_name_does_not_cost_her_answer`: red on the v1.4 product, whose event and lines hold the raw name (M33) |

That node holds two things. A digest that raised on such a name would end her attempt (M32). A raw name in the event or in a line would be lost by its readers (M33). It captures INFO with `caplog.at_level` on the router's own logger, which sets that logger's level and the capture handler's for the block. So the INFO line does not depend on the level that a parent logger has, and it is there at `-n 0` and at `-n 2` alike. The other nodes that read this line do it the same way.

The four nodes of R3 take the place of `test_a_rate_limited_call_replays_her_own_reply`: they check the same replay and its record.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1351_crew_model_profile.py tests/test_ad1351_no_profile_golden.py -q -n 0`. **M25 alone** runs `tests/test_ad1343_stop_seam_inventory.py` in their place: the scan reads the source and calls nothing, so the name `asyncio` need not exist there. **M26 and M27** run `tests/test_ad1346_admission_ticket_sinks.py` in their place. These three are disk mutants: the scan reads the file's text, so the change must be on disk. `\n` is a line break. Paths under `src/probos/`.

**A standing step of every candidate (v1.5):** its new and changed test files run under `-n 2 --dist=loadfile -p scripts._gate_pytest_plugin` as well as at `-n 0`, before the review. The gate's workers send each test's captured output over a channel that takes valid UTF-8 only; a run at `-n 0` has no such channel, so it cannot show this fault. Mutants stay at `-n 0`: a red row whose captured line holds a raw name (M33) would stop a run with workers.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| M1 | `cognitive/model_router.py` | `if not _within_ceiling(descriptor, self._cost_ceiling):` | `if False:` | 2 | ceiling: above, unpriced |
| M2 | `cognitive/llm_client.py` | `first = next((t for t in order if _floor_ok(t, floor)), None)` | `first = order[0]` | 2 | both floor nodes |
| M3 | `cognitive/llm_client.py` | `return f"{key}:model={model}" if model else key` | `return key` | 2 | cache replay, cache key |
| M4 | `cognitive/llm_client.py` | `            cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)\n            cached = ` | `            cache_key = self._cache_key(tier, request.prompt, request.system_prompt)\n            cached = ` | 3 | cache replay; cached report, `unavailable`, both |
| M5 | `cognitive/llm_client.py` | `                    cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)\n                    cached = ` | `                    cache_key = self._cache_key(tier, request.prompt, request.system_prompt)\n                    cached = ` | 2 | cached report, `rate-limited`, both |
| M6 | `cognitive/llm_client.py` | `        if own:\n            return\n        self._consecutive_failures[tier] += 1` | `        self._consecutive_failures[tier] += 1` | 6 | health, all six |
| M7 | `cognitive/llm_client.py` | `count_when_closed=not own,` | `count_when_closed=True,` | 1 | health `silent` |
| M8 | `cognitive/llm_client.py` | `                        if own:\n                            # AD-1351: her` | `                        if False:\n                            # AD-1351: her` | 1 | her answer does not clear the tier |
| M9 | `cognitive/llm_client.py` | `attempts.insert(0, (crew[1].requested_tier, True))` | `attempts = [(crew[1].requested_tier, True)]` | 12 | unavailable, exact, floor second node, health all six; empty native; cached report, `ships`, both |
| M10 | `cognitive/crew_client.py` | `if request.agent_id is None:` | `if True:` | 1 | a stated agent id stays |
| M11 | `cognitive/crew_client.py` | `ship = client.ship if isinstance(client, CrewModelClient) else client` | `ship = client` | 2 | reviewer without a profile; no-profile client |
| M12 | `cognitive/model_router.py` | `return bool(self._models_of(agent_id))` | `return True` | 3 | no-profile client; golden agent client, golden reviewer |
| M13 | `cognitive/cognitive_agent.py` | `crew_client(kwargs.get("llm_client"), self.id)` | `kwargs.get("llm_client")` | 1 | the agent's own client |
| M14 | `cognitive/code_reviewer.py` | `await crew_client(llm_client, self.id).complete(request)` | `await llm_client.complete(request)` | 2 | both reviewer nodes |
| M15 | `routers/config.py` | `if isinstance(routing, dict) and "crew_model_profiles" in routing:` | `if False:` | 1 | the route |
| M16 | `config_models/operations.py` | `if self.crew_model_profiles and not self.enabled:` | `if False:` | 1 | config `routing-off` |
| M17 | `cognitive/model_router.py` | `if own:\n            decision = profile` | `if True:\n            decision = profile` | 7 | unavailable; ceiling, both; left-out tier; empty native; cached report, `ships`, both |
| M18 | `cognitive/llm_client.py` | `and (own or api_format != "ollama")` | `and api_format != "ollama"` | 1 | empty native, hers |
| M19 | `cognitive/llm_client.py` | `and (own or api_format != "ollama")` | `and True` | 1 | golden: the ship's empty native answer |
| M20 | `cognitive/llm_client.py` | `                        if crew is not None:\n                            crew[0].report_cached(` | `                        if False:\n                            crew[0].report_cached(` | 2 | cached report, `rate-limited`, both |
| M21 | `cognitive/llm_client.py` | `                if crew is not None:\n                    crew[0].report_cached(` | `                if False:\n                    crew[0].report_cached(` | 2 | cached report, `unavailable`, both |
| M22 | `cognitive/model_router.py` | `own = bool(profile.chosen_model) and reply.model == profile.chosen_model` | `own = True` | 2 | cached report, `ships`, both |
| M23 | `cognitive/model_router.py` | `        if descriptor is None:\n` | `        if descriptor is None:\n            return None\n        if False:\n` | 1 | left-out tier |
| M24 | `cognitive/model_router.py` | `fallback=profile.fallback or bool(profile.chosen_model),` | `fallback=True,` | 1 | left-out tier |
| M25 | `cognitive/crew_client.py` | `        return await self.ship.complete(request, priority=priority)` | `        await asyncio.sleep(0)\n        return await self.ship.complete(request, priority=priority)` | 1 | the seam inventory: no await between |
| M26 | `cognitive/crew_client.py` | `await self.ship.complete(request, priority=priority)` | `await self.ship._complete_inner(request)` | 1 | SK8: the wrapper goes round the gateway's check |
| M27 | `cognitive/crew_client.py` | `class CrewModelClient(BaseLLMClient):` | `class CrewModelClient:` | 1 | SK8: the wrapper leaves the census |
| M28 | `cognitive/model_router.py` | `normalise_model_id(name) != normalise_model_id(sent_model)` | `normalise_model_id(answered) != normalise_model_id(sent_model)` | 2 | long name: `same`, `other-after-200` |
| M29 | `cognitive/model_router.py` | `{_name_digest(name)}` | `{_name_digest(answered)}` | 1 | long name: `two-that-start-alike` |
| M30 | `cognitive/model_router.py` | `answered = name.encode("utf-8", "backslashreplace").decode("utf-8")[:_ANSWERED_CHARS]` | `answered = name.encode("utf-8", "backslashreplace").decode("utf-8")` | 3 | long name, all three: the event shows it whole |
| M31 | `cognitive/model_router.py` | `{_name_digest(name)}` | `{name}` | 2 | long name: `other-after-200`, `two-that-start-alike` (the memory holds a provider's text) |
| M32 | `cognitive/model_router.py` | `name.encode("utf-8", "surrogatepass")` | `name.encode("utf-8")` | 1 | half a surrogate pair |
| M33 | `cognitive/model_router.py` | `answered = name.encode("utf-8", "backslashreplace").decode("utf-8")[:_ANSWERED_CHARS]` | `answered = name[:_ANSWERED_CHARS]` | 1 | half a surrogate pair: the event shows it raw |
| N1 | `cognitive/model_router.py` | `_REPORTED_LIMIT = 256` | `_REPORTED_LIMIT = 257` | 0 | control |

**N1 has a new text.** Up to v1.3 it was `_ANSWERED_CHARS = 201`. The long-name nodes now pin that limit, so it would be red in all three. The size of the repeat memory is read by no test of these two files.

**Run the thirteen rows on the router: M1, M12, M17, M22, M23, M24, M28 to M33, N1.** The campaign of v1.4 is the one of record for the other rows, M2 to M11, M13 to M16, M18 to M21 and M25 to M27: every count equalled this table. It stands if the other seven product files, T-1 and T-3 to T-8 have the same sha256 on the new C1 as on the v1.4 candidate (tree `995473a9`), and T-2 differs only in its one import and the surrogate node. None of those rows turned that node red on v1.4, and by reading none of them changes what it now asserts. If another file differs, rerun its rows. The counts of M30 and M33 are readings; the other eleven were measured on v1.4 and are expected again. A mutant with 0 red comes back to the Architect; one with another count above 0 is reported and is no stop.

## 7. Focused groups and premises

`PY -m pytest <files> -q -n 0`. C1 must equal C0. On v1.3 every group passed: G1 to G4 (242, 277, 319, 514), G6 (215) and the ledger group (79) equalled the clean base; G7 gave 902 passed, 1 skipped; G8 (88 files) 6,746 passed, 40 skipped.

**What v1.5 must run again.** It is the list of v1.4, plus the run with workers. On v1.4 every row passed. The product change is one module, `cognitive/model_router.py`: one line of `report_answer`, which runs only for a member with a profile, and its docstring.

| Run on C1 | Why | Expected |
|---|---|---|
| T-1 and T-2, at `-n 0` | the change and its node | 57 passed |
| T-1 and T-2, at `-n 2 --dist=loadfile -p scripts._gate_pytest_plugin` | the gate's way to run them (section 6) | 57 passed, no `INTERNALERROR` |
| G1 | drives the router | 242 passed |
| `test_ad1324_amendment5 test_ad1324_audit test_ad1324_delegation_tripwire` | they import the router and are not in G1 | 1,601 passed, as on v1.4; a failure is rerun on C0 |
| G7, and `test_ad1346_admission_ticket_sinks` (SK8) | they read the text of all of `src` | 902 passed, 1 skipped; 10 passed |
| of G8, only the 15 files it names | the censuses and the layer rules read this module's text | 372 passed, 1 skipped, as on v1.4 |
| PK4, PK6 | the module changed; the second review's two probes | as stated below |
| G5, on C2 | the ledger pair is generated again | 79 passed |

**Not again:** G2, G3, G4, the rest of G6 and the files of G8 that its search found. No file they pin changed, and no test pins this module's imports (section 10). The broad gate of the batch still runs over the final tree.

- **G1 routing:** `test_ad463_model_routing test_bf886_model_routing_config test_ad1324_router_floor test_ad1324_exact_tier test_ad1324_router_fault test_ad1324_provenance_concurrency test_ad1324_tier_choice_e2e test_ad1324_loop_tier_choice test_ad1324_tier_policy test_ad1325_completion_chain test_ad1327_verifier_tier`
- **G2 client:** `test_llm_client test_per_tier_llm test_ad617_llm_rate_governance test_ad636_llm_priority_scheduling test_ad732_vision_tier test_ad742a_vision_fast_tier test_ad835_tier_adaptation test_ad1200_repository_instruction_transport test_bf069_llm_health test_bf246_llm_health_probe test_bf674_llm_endpoint_cooldown test_bf731_captain_llm_lane test_commands_llm`
- **G3 agents:** `test_cognitive_agent test_code_reviewer test_builder_agent test_ad1359_followup_review_suggestions test_bf808_recycle_keeps_dependencies`
- **G4 config:** `test_ad1270e2e_operations_models test_ad1270e1_config_facade test_config_reference_current test_ad741_config_api test_ad741_integration test_ad741_section_registry test_ad741_secret_redaction test_ad1270a_startup_receipts test_bf911_protected_config_write_refusal`
- **G5 ledger:** your standing ledger group, on C2.
- **G6 pins and seams:** `test_ad1152_agentic_correlation test_ad1343_stop_seam_inventory test_ad1343_seam_registry test_ad1346_admission_ticket_sinks test_bf612_empty_content_retry test_ad1185_config_profiles`. On the clean base 215 passed; on v1.2 1 failed, 214 passed. Expected on C1: 215 passed.
- **G7 scanner:** your 35 source-scanning files. On v1.2: 902 passed, 1 skipped. Expected on C1: the same.
- **G8 the other source readers:** each file below that is not among your 35: `test_ad1346_admission_effect_census test_ad1346_admission_sink_wiring test_ad1346_admission_store_writes test_ad1346_admission_service test_ad1346_admission_ticket_issue test_ad1346_admission_ticket_offers test_ad1346_admission_tickets test_ad1346_identity_service test_ad1337_reflect_route test_ad1302_s1_claim_currency test_ad1270_dormant_classes test_ad1270b_seam_contracts test_ad1256_store_registry test_bf926_config_readers test_layer_boundaries`. Then the search: Grep `rglob\(|src_sources\(|census\(|os\.walk\(` in `tests/test_*.py`; run on C1 each file it lists that no group holds, and report how many. A failure there is rerun on C0 before it counts as ours.

| Id | Premise (plain scripts, scratch folder) | Expected |
|---|---|---|
| PK1 | fresh interpreters, one each, on C1: `import probos.cognitive.crew_client`; `import probos.cognitive.llm_client`; `import probos.cognitive.cognitive_agent`; `import probos.runtime` | no cycle |
| PK2 | on C1, load the reference `config/system.yaml` | `model_routing.crew_model_profiles == {}` |
| PK3 | `git diff C0 C1 -- docs/development/config-facade-baseline.yaml` | three places move: `field_definitions` 1931 to 1932, the entry of `ModelRoutingConfig`, and the `schema_sha256` of `SystemConfig`, whose schema holds the child's. The last two are measured on v1 |
| PK4 | `PY scripts/check_architecture_principles.py --check` on C1, all files staged | passes with no change to its baseline; `ModelRouter` has 12 direct methods, `CrewModelProfiles` 6 |
| PK5 | the reviewer's probes `p01`, `p02`, `p06`, `p07` on C1. `p07` pins v1.1 in two asserts; change them first: line 49 to `assert router.profiles.decide(agent_id='code_reviewer', tier='standard').chosen_model == ''`, line 72 to `'CrewModelProfiles': 6` | `p01`: 1 report and 1 INFO line for each of its four calls. `p02`: the digest equals the golden once the key is popped, as T-5 does. `p06`: 1 and 1 for the real limiter's replay. `p07`: 1 and 1 for the sparse reviewer; the native part sends `gpt-5.1`, then the ship's model, and returns `usable ship answer` |
| PK6 | copies of the second review's `p04` and `p06`, with `ROOT` set to the new C1. They pin v1.3, so change them first. `p04`: line 134 to expect 0 warnings, line 135 to expect 1, and delete lines 138 to 154 and 156. `p06`: line 133 to expect 2, and delete lines 125 to 131 and 135 to 147 | `p04`: each case has as many warnings as expected. `p06`: 2 distinct pairs, 2 warnings, 2 repeat keys |

PK1, PK2, PK4 and PK5 held on v1.2. Of them only PK4 runs again: the module gains no import of `probos`, no setting and no report path, and the nodes of R3 and R4 hold what PK5 showed.

**Host time:** no estimate; use the times of your v1.4 run. This one adds one mutant row and the run with two workers.

## 8. Implementation

Blocks apply in document order.

### U-1: `src/probos/config_models/operations.py`

SEARCH:
```python
    """Model routing configuration (AD-463)."""

    enabled: bool = True
    cost_ceiling_per_million_output_tokens: float | None = None  # USD; None disables
```
REPLACE:
```python
    """Model routing configuration (AD-463).

    AD-1351, a model profile per crew member; the ship's tier models serve every tier it does not name::

        model_routing:
          crew_model_profiles:
            code_reviewer:
              standard: gpt-6.1-sol
    """

    enabled: bool = True
    cost_ceiling_per_million_output_tokens: float | None = None  # USD; None disables
    crew_model_profiles: dict[str, dict[Literal["fast", "standard", "deep"], str]] = Field(
        default_factory=dict,
        description=(
            "Models for single crew members: agent type, then tier (fast, standard, deep), then model id, for example "
            "{code_reviewer: {standard: gpt-6.1-sol}}. Empty: every crew member uses the ship's tier models. Her model "
            "is asked on that tier's endpoint, within the cost ceiling (a model without a known price fits none); if "
            "it does not answer, the ship's models are asked as before. Set in this file only; read at start. "
            "Dispatched and delegated work, chain steps and the second passes of a direct message do not follow it yet."
        ),
    )

    @model_validator(mode="after")
    def _check_crew_model_profiles(self) -> ModelRoutingConfig:
        """AD-1351: a profile that could not take effect as written is refused when the file is read."""
        for agent_type, models in self.crew_model_profiles.items():
            if not agent_type or agent_type != agent_type.strip():
                raise ValueError(f"model_routing.crew_model_profiles: {agent_type!r} is not an agent type")
            if not models or any(not name or name != name.strip() for name in models.values()):
                raise ValueError(
                    f"model_routing.crew_model_profiles: {agent_type!r} needs at least one tier, each with a model id "
                    "without spaces around it"
                )
        if self.crew_model_profiles and not self.enabled:
            raise ValueError("model_routing.crew_model_profiles needs model_routing.enabled: true")
        return self
```

### U-2: `src/probos/cognitive/model_router.py` (seven blocks)

SEARCH:
```python
obeys the policy a completion does. ``build_model_routing`` builds the router
the same way for the boot factory, startup wiring and ``probos doctor``.
```
REPLACE:
```python
obeys the policy a completion does. ``build_model_routing`` builds the router
the same way for the boot factory, startup wiring and ``probos doctor``.

AD-1351: a crew member can have a model profile (tier -> model id, keyed by
agent type). ``CrewModelProfiles.decide`` says which model her call asks first,
under the same ceiling; ``ModelRouter`` does not know profiles and stays the
ship's table. It only holds them, as ``profiles``.
```

SEARCH:
```python
import logging
from collections.abc import Iterable
```
REPLACE:
```python
import hashlib
import logging
from collections.abc import Iterable, Mapping
```

SEARCH:
```python
from probos.cognitive.model_registry import ModelDescriptor, ModelRegistry, catalog
from probos.events import EventType

if TYPE_CHECKING:
    from probos.config import SystemConfig
```
REPLACE:
```python
from probos.cognitive.model_registry import ModelDescriptor, ModelRegistry, catalog, normalise_model_id
from probos.events import EventType
from probos.substrate.identity import parse_agent_id

if TYPE_CHECKING:
    from probos.config import SystemConfig
    from probos.types import LLMResponse
```

SEARCH:
```python
_SKIPPED = "the tier attempt is skipped and the caller's tier fallback chain continues"
```
REPLACE:
```python
_SKIPPED = "the tier attempt is skipped and the caller's tier fallback chain continues"
# AD-1351: the most characters of a provider's own model name that an event or a log line carries.
_ANSWERED_CHARS = 200
```

SEARCH:
```python
        cost_ceiling: float | None = None,
    ) -> None:
        self._registry = registry
        self._emit_event = emit_event
        self._cost_ceiling = cost_ceiling
        self._reported: set[tuple[str, str, str]] = set()
```
REPLACE:
```python
        cost_ceiling: float | None = None,
        crew_model_profiles: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        self._registry = registry
        self._emit_event = emit_event
        self._cost_ceiling = cost_ceiling
        self._reported: set[tuple[str, str, str]] = set()
        # AD-1351: built here, so a profile obeys this router's ceiling and reports to this router's event sink.
        self.profiles = CrewModelProfiles(crew_model_profiles or {}, emit_event=emit_event, cost_ceiling=cost_ceiling)
```

SEARCH:
```python
class ModelRouter:
    """Composes ModelRegistry into selection.
```
REPLACE:
```python
def _is_new(reported: set[tuple[str, str, str]], key: tuple[str, str, str]) -> bool:
    """Whether ``key`` is not in ``reported`` yet; it is then added. The memory is bounded (BF-886)."""
    if key in reported:
        return False
    if len(reported) >= _REPORTED_LIMIT:
        reported.clear()
    reported.add(key)
    return True


def _name_digest(name: str) -> str:
    """A short key for a name of any length. JSON text can hold half a surrogate pair, which plain UTF-8 refuses."""
    return hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()


def _emit(
    emit_event: Any | None, kind: EventType, decision: RoutingDecision, extra: dict[str, Any] | None,
) -> None:
    """One routing event. A sink that raises is logged and never reaches the call."""
    if not emit_event:
        return
    try:
        emit_event(
            kind,
            {
                "chosen_model": decision.chosen_model,
                "tier": decision.requested_tier,
                "reason": decision.reason,
                **(extra or {}),
            },
        )
    except Exception:
        logger.warning(
            "AD-463: %s emit failed (model=%s, tier=%s)",
            kind.name, decision.chosen_model, decision.requested_tier, exc_info=True,
        )


class CrewModelProfiles:
    """AD-1351: the models of single crew members, and the record of which model answered for one.

    ``ModelRouter`` builds it and holds it as ``profiles``. Its models are priced as the registry prices a tier model
    but are in no registry: an entry there is a candidate for the whole crew.
    """

    def __init__(
        self, profiles: Mapping[str, Mapping[str, str]], *, emit_event: Any | None = None,
        cost_ceiling: float | None = None,
    ) -> None:
        # Agent type -> tier -> model.
        self._profiles: dict[str, dict[str, ModelDescriptor]] = {
            agent_type: {d.tier: d for d in ModelRegistry.from_tier_models(models).all()}
            for agent_type, models in profiles.items()
        }
        self._emit_event = emit_event
        self._cost_ceiling = cost_ceiling
        self._reported: set[tuple[str, str, str]] = set()

    def _models_of(self, agent_id: str) -> Mapping[str, ModelDescriptor]:
        """The models of the member with this id, by tier; empty when she has no profile.

        An id that does not parse is read as an agent type: the build pipeline's reviewer is ``code_reviewer``.
        """
        if not self._profiles or type(agent_id) is not str:
            return {}
        parsed = parse_agent_id(agent_id)
        return self._profiles.get(parsed["agent_type"] if parsed else agent_id, {})

    def has_profile(self, agent_id: str) -> bool:
        """Whether this member has a model profile."""
        return bool(self._models_of(agent_id))

    def decide(self, *, agent_id: str, tier: str) -> RoutingDecision | None:
        """What her profile says for ``tier``; None when she has no profile.

        A decision without a model means that the ship's models serve the call: her profile leaves the tier out, or
        the ceiling does not admit her model (flagged ``excluded_by_cost_ceiling``).
        Logs nothing and emits no event: ``report_answer`` does, once a model has answered.
        """
        models = self._models_of(agent_id)
        if not models:
            return None
        descriptor = models.get(tier)
        if descriptor is None:
            return RoutingDecision(
                chosen_model="", requested_tier=tier, reason=f"the crew model profile names no model for tier {tier}",
            )
        if not _within_ceiling(descriptor, self._cost_ceiling):
            return RoutingDecision(
                chosen_model="",
                requested_tier=tier,
                reason=(
                    f"cost ceiling {self._cost_ceiling:.2f} USD per million output tokens excludes the crew model "
                    f"profile's {_priced([descriptor])}"
                ),
                fallback=True,
                excluded_by_cost_ceiling=True,
            )
        return RoutingDecision(
            chosen_model=descriptor.name, requested_tier=tier, reason="crew model profile", chosen_tier=tier,
        )

    def report_answer(
        self, profile: RoutingDecision, *, own: bool, correlation: dict[str, Any] | None, min_tier: str | None,
        sent_model: str, answered_tier: str, answered_model: str | None, cached: bool = False,
    ) -> None:
        """Records which model answered a text-tier call of a member with a profile.

        ``own`` is True when her profile's model was the one that answered. ``answered_model`` is the name the
        provider's reply gave. A name other than the one sent, and a ship's model in place of hers, are each a
        WARNING once per pair of models; every call has its INFO line and its event. The ship's model at a tier her
        profile leaves out is what the profile says: MODEL_ROUTED, and no WARNING.

        The provider's name can have any length: it is compared whole, remembered as a digest, and shown cut,
        with half a surrogate pair as its escape.
        """
        name = answered_model or ""
        answered = name.encode("utf-8", "backslashreplace").decode("utf-8")[:_ANSWERED_CHARS]
        if own:
            decision = profile
            if name and normalise_model_id(name) != normalise_model_id(sent_model) and _is_new(
                self._reported, (answered_tier, sent_model, f"answered as {_name_digest(name)}"),
            ):
                logger.warning(
                    "AD-1351: a crew model profile asked for %s and the reply names %s: another model, or a dated "
                    "name of the same one; the call's record carries the name in the reply",
                    sent_model, answered,
                )
        else:
            decision = RoutingDecision(
                chosen_model=sent_model,
                requested_tier=profile.requested_tier,
                reason=(
                    f"the crew model profile's {profile.chosen_model} did not answer" if profile.chosen_model
                    else profile.reason
                ),
                fallback=profile.fallback or bool(profile.chosen_model),
                chosen_tier=answered_tier,
            )
            if decision.fallback and _is_new(
                self._reported, (decision.requested_tier, sent_model, decision.reason),
            ):
                logger.warning(
                    "AD-1351: tier %s of a crew model profile: %s; the ship's %s answered in its place",
                    decision.requested_tier, decision.reason, sent_model,
                )
        extra = {
            **_correlation_payload(correlation, decision, min_tier), "answered_model": answered, "cached": cached,
        }
        _emit(
            self._emit_event, EventType.MODEL_FALLBACK if decision.fallback else EventType.MODEL_ROUTED, decision, extra,
        )
        logger.info(
            "AD-1351: crew model call agent=%s request=%s tier=%s sent=%s answered=%s own=%s cached=%s",
            extra.get("agent_id", ""), extra.get("request_id", ""), answered_tier, sent_model,
            answered or "not named", own, cached,
        )

    def report_cached(
        self, profile: RoutingDecision, reply: LLMResponse, *, correlation: dict[str, Any] | None,
        min_tier: str | None,
    ) -> None:
        """``report_answer`` for a reply from the cache: hers when the model asked for it is the one her profile names."""
        own = bool(profile.chosen_model) and reply.model == profile.chosen_model
        self.report_answer(
            profile, own=own, correlation=correlation, min_tier=min_tier, sent_model=reply.model,
            answered_tier=reply.answered_tier or "", answered_model=reply.answered_model, cached=True,
        )


class ModelRouter:
    """Composes ModelRegistry into selection.
```

SEARCH:
```python
        if key in self._reported:
            level = logging.DEBUG
        else:
            if len(self._reported) >= _REPORTED_LIMIT:
                self._reported.clear()
            self._reported.add(key)
            level = logging.WARNING if decision.fallback else logging.INFO
        logger.log(
```
REPLACE:
```python
        level = logging.DEBUG
        if _is_new(self._reported, key):
            level = logging.WARNING if decision.fallback else logging.INFO
        logger.log(
```

### U-2b: `src/probos/cognitive/model_router.py` (two blocks)

The first block gives both events one body, `_emit`, which the profiles use too. The payload, the log text and the behavior with no sink stay as they are.

SEARCH:
```python
    def _emit_routed(self, decision: RoutingDecision, extra: dict[str, Any] | None = None) -> None:
        if not self._emit_event:
            return
        try:
            self._emit_event(
                EventType.MODEL_ROUTED,
                {
                    "chosen_model": decision.chosen_model,
                    "tier": decision.requested_tier,
                    "reason": decision.reason,
                    **(extra or {}),
                },
            )
        except Exception:
            logger.warning(
                "AD-463: MODEL_ROUTED emit failed (model=%s, tier=%s)",
                decision.chosen_model, decision.requested_tier, exc_info=True,
            )

    def _emit_fallback(self, decision: RoutingDecision, extra: dict[str, Any] | None = None) -> None:
        if not self._emit_event:
            return
        try:
            self._emit_event(
                EventType.MODEL_FALLBACK,
                {
                    "chosen_model": decision.chosen_model,
                    "tier": decision.requested_tier,
                    "reason": decision.reason,
                    **(extra or {}),
                },
            )
        except Exception:
            logger.warning(
                "AD-463: MODEL_FALLBACK emit failed (model=%s, tier=%s)",
                decision.chosen_model, decision.requested_tier, exc_info=True,
            )
```
REPLACE:
```python
    def _emit_routed(self, decision: RoutingDecision, extra: dict[str, Any] | None = None) -> None:
        _emit(self._emit_event, EventType.MODEL_ROUTED, decision, extra)

    def _emit_fallback(self, decision: RoutingDecision, extra: dict[str, Any] | None = None) -> None:
        _emit(self._emit_event, EventType.MODEL_FALLBACK, decision, extra)
```

SEARCH:
```python
        cost_ceiling=config.model_routing.cost_ceiling_per_million_output_tokens,
    )
```
REPLACE:
```python
        cost_ceiling=config.model_routing.cost_ceiling_per_million_output_tokens,
        crew_model_profiles=config.model_routing.crew_model_profiles,
    )
```

### U-3: `src/probos/cognitive/llm_client.py` (nineteen blocks)

SEARCH:
```python
from typing import Any, NamedTuple
```
REPLACE:
```python
from typing import TYPE_CHECKING, Any, NamedTuple
```

SEARCH:
```python
from probos.knowledge.claim_currency import mark_shown  # AD-1302 S1
```
REPLACE:
```python
from probos.knowledge.claim_currency import mark_shown  # AD-1302 S1

if TYPE_CHECKING:
    from probos.cognitive.model_router import CrewModelProfiles, RoutingDecision
```

SEARCH:
```python
    def _probe_model(self, tier: str) -> str | None:
```
REPLACE:
```python
    def _crew_route(
        self, request: LLMRequest, tier: str, floor: str | None, exact: bool,
    ) -> tuple[CrewModelProfiles, RoutingDecision] | None:
        """AD-1351: what the model profile of the request's agent says for this request, and the profiles it is from.

        None when the request names no agent or no text tier, no router is wired, she has no profile, or the stakes
        floor admits no tier. The profile is asked for the first tier the floor admits. That is the chain's first tier,
        so her model never stands in for a higher one. A decision without a model leaves the call to the ship's chain.
        """
        if not request.agent_id or tier not in TEXT_TIERS:
            return None
        from probos.cognitive.model_router import ModelRouter  # at use: that module reads this one's tiers

        router = getattr(self, "model_router", None)
        if not isinstance(router, ModelRouter):
            return None
        order = (tier,) if exact else (tier, *TEXT_TIERS)
        first = next((t for t in order if _floor_ok(t, floor)), None)
        decision = None if first is None else router.profiles.decide(agent_id=request.agent_id, tier=first)
        return None if decision is None else (router.profiles, decision)

    def _count_tier_failure(self, tier: str, *, own: bool) -> None:
        """One failed attempt in the tier's health. AD-1351: a crew profile's model is not the tier's own, so not hers."""
        if own:
            return
        self._consecutive_failures[tier] += 1
        self._consecutive_successes[tier] = 0  # BF-240: Reset dwell counter
        self._last_failure[tier] = time.monotonic()

    def _probe_model(self, tier: str) -> str | None:
```

SEARCH:
```python
        self, tier: str, prompt: str, system_prompt: str | None = None,
    ) -> str:
        if not system_prompt:
            return f"{tier}:{hash(prompt)}"
        material = json.dumps([prompt, system_prompt], separators=(",", ":"))
        return f"{tier}:system-v1:{hashlib.sha256(material.encode('utf-8')).hexdigest()}"
```
REPLACE:
```python
        self, tier: str, prompt: str, system_prompt: str | None = None, model: str = "",
    ) -> str:
        """The reply cache's key. ``model`` (AD-1351) is the crew profile's model the request asks first, or ""."""
        if not system_prompt:
            key = f"{tier}:{hash(prompt)}"
        else:
            material = json.dumps([prompt, system_prompt], separators=(",", ":"))
            key = f"{tier}:system-v1:{hashlib.sha256(material.encode('utf-8')).hexdigest()}"
        return f"{key}:model={model}" if model else key
```

SEARCH:
```python
                "tier_reason": request.tier_choice_reason,
            }
```
REPLACE:
```python
                "tier_reason": request.tier_choice_reason,
            }
        crew = self._crew_route(request, tier, floor, exact)  # AD-1351: None without a model profile
        own_model = crew[1].chosen_model if crew is not None else ""
```

SEARCH:
```python
                    cache_key = self._cache_key(tier, request.prompt, request.system_prompt)
                    cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
                    if cached is not None:
```
REPLACE:
```python
                    cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
                    cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
                    if cached is not None:
                        if crew is not None:
                            crew[0].report_cached(crew[1], cached, correlation=correlation, min_tier=floor)
```

SEARCH:
```python
        route_faults = 0
        for attempt_tier in fallback_tiers:
```
REPLACE:
```python
        route_faults = 0
        # AD-1351: a crew profile's model is one attempt in front of the chain; what follows is the ship's own chain.
        attempts = [(t, False) for t in fallback_tiers]
        if crew is not None and own_model:
            attempts.insert(0, (crew[1].requested_tier, True))
        for attempt_tier, own in attempts:
```

SEARCH:
```python
                if exact:
                    _override, _served = self._resolve_route_for_tier(
```
REPLACE:
```python
                if own:
                    _override, _served = own_model, attempt_tier
                elif exact:
                    _override, _served = self._resolve_route_for_tier(
```

SEARCH:
```python
                            and api_format != "ollama"
                        ):
                            stop_endpoint_fallback = (
```
REPLACE:
```python
                            and (own or api_format != "ollama")  # AD-1351: an empty reply of hers is no answer
                        ):
                            stop_endpoint_fallback = (
```

SEARCH:
```python
                                    count_when_closed=True,
                                )
                            )
                            last_error = (
                                "Persistent empty LLM response for "
                                f"tier={attempt_tier} model={model}"
                            )
                            self._consecutive_failures[attempt_tier] += 1
                            self._consecutive_successes[attempt_tier] = 0
                            self._last_failure[attempt_tier] = time.monotonic()
```
REPLACE:
```python
                                    count_when_closed=not own,
                                )
                            )
                            last_error = (
                                "Persistent empty LLM response for "
                                f"tier={attempt_tier} model={model}"
                            )
                            self._count_tier_failure(attempt_tier, own=own)
```

SEARCH:
```python
                            self._consecutive_failures[attempt_tier] += 1
                            self._consecutive_successes[attempt_tier] = 0
                            self._last_failure[attempt_tier] = time.monotonic()
                            logger.warning(
                                "LLM response error (tier=%s, model=%s, consecutive_failures=%d/%d); attempting "
```
REPLACE:
```python
                            self._count_tier_failure(attempt_tier, own=own)
                            logger.warning(
                                "LLM response error (tier=%s, model=%s, consecutive_failures=%d/%d); attempting "
```

SEARCH:
```python
                            cache_key = self._cache_key(tier, request.prompt, request.system_prompt)
                            # Provenance is the tier whose model SERVED THIS request, read with its
```
REPLACE:
```python
                            cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
                            # Provenance is the tier whose model SERVED THIS request, read with its
```

SEARCH:
```python
                        prev_failures = self._consecutive_failures[attempt_tier]
                        self._consecutive_successes[attempt_tier] += 1
```
REPLACE:
```python
                        if crew is not None:
                            crew[0].report_answer(
                                crew[1], own=own, correlation=correlation, min_tier=floor, sent_model=model,
                                answered_tier=attempt_tier, answered_model=response.answered_model,
                            )
                        if own:
                            # AD-1351: her model's answer does not show that the tier's own model is well.
                            self._consecutive_429s[attempt_tier] = 0
                            return response
                        prev_failures = self._consecutive_failures[attempt_tier]
                        self._consecutive_successes[attempt_tier] += 1
```

SEARCH:
```python
                        last_error = f"LLM endpoint unreachable at {tc['base_url']}"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._consecutive_failures[attempt_tier] += 1
                        self._consecutive_successes[attempt_tier] = 0  # BF-240: Reset dwell counter
                        self._last_failure[attempt_tier] = time.monotonic()
```
REPLACE:
```python
                        last_error = f"LLM endpoint unreachable at {tc['base_url']}"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._count_tier_failure(attempt_tier, own=own)
```

SEARCH:
```python
                        last_error = f"LLM request timed out after {tc['timeout']:.0f}s"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._consecutive_failures[attempt_tier] += 1
                        self._consecutive_successes[attempt_tier] = 0  # BF-240: Reset dwell counter
                        self._last_failure[attempt_tier] = time.monotonic()
```
REPLACE:
```python
                        last_error = f"LLM request timed out after {tc['timeout']:.0f}s"
                        stop_endpoint_fallback = (
                            await self._record_endpoint_failure(
                                attempt_tier,
                                endpoint_admission,
                                count_when_closed=False,
                            )
                        )
                        self._count_tier_failure(attempt_tier, own=own)
```

SEARCH:
```python
                            self._consecutive_failures[attempt_tier] += 1
                            self._consecutive_successes[attempt_tier] = 0  # BF-240: Reset dwell counter
                            self._last_failure[attempt_tier] = time.monotonic()
                            logger.warning(
                                "%s (tier=%s, model=%s, consecutive_failures=%d/%d); "
```
REPLACE:
```python
                            self._count_tier_failure(attempt_tier, own=own)
                            logger.warning(
                                "%s (tier=%s, model=%s, consecutive_failures=%d/%d); "
```

SEARCH:
```python
                        self._consecutive_failures[attempt_tier] += 1
                        self._consecutive_successes[attempt_tier] = 0  # BF-240: Reset dwell counter
                        self._last_failure[attempt_tier] = time.monotonic()
                        logger.warning(
                            "LLM call failed (tier=%s, model=%s, consecutive_failures=%d/%d, exception_type=%s); "
```
REPLACE:
```python
                        self._count_tier_failure(attempt_tier, own=own)
                        logger.warning(
                            "LLM call failed (tier=%s, model=%s, consecutive_failures=%d/%d, exception_type=%s); "
```

SEARCH:
```python
        if request.messages is None:
            cache_key = self._cache_key(tier, request.prompt, request.system_prompt)
            cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
            if cached is not None:
```
REPLACE:
```python
        if request.messages is None:
            cache_key = self._cache_key(tier, request.prompt, request.system_prompt, own_model)
            cached = _cache_get(self, cache_key, floor=floor, exact=exact_tier)
            if cached is not None:
                if crew is not None:
                    crew[0].report_cached(crew[1], cached, correlation=correlation, min_tier=floor)
```

SEARCH:
```python
        elif ceiling_refusals == len(fallback_tiers):
```
REPLACE:
```python
        elif ceiling_refusals == len(fallback_tiers) and not attempted_transport:
```

The last block: without a profile, a chain whose every tier the ceiling refused attempted no transport, so the added test is always true there. With one, her model may have been asked and failed; that is an ERROR again.

### U-N1: new file `src/probos/cognitive/crew_client.py`

```python
"""AD-1351 (#1650): the ship's LLM client as one crew member uses it.

A crew member can have a model profile (the crew map of the ``model_routing`` settings). The router finds it by the
``agent_id`` of a request. ``crew_client`` gives the client to send her requests with: the ship's own client object when
she has no profile, so nothing about her requests changes, or a wrapper that puts her id on them.

Use it wherever a request speaks for one crew member and the client at hand is the ship's. An agent's own client
(``CognitiveAgent``) is already hers. Ship services keep the ship's client.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.model_router import ModelRouter
from probos.types import LLMRequest, LLMResponse, Priority


class CrewModelClient(BaseLLMClient):
    """The ship's client with one crew member's id on each request that names no agent; all else is the ship's."""

    def __init__(self, ship: Any, agent_id: str) -> None:
        self.ship = ship
        self._agent_id = agent_id

    async def complete(self, request: LLMRequest, *, priority: Priority = Priority.NORMAL) -> LLMResponse:
        if request.agent_id is None:
            request = replace(request, agent_id=self._agent_id)
        return await self.ship.complete(request, priority=priority)

    def get_health_status(self) -> dict[str, Any]:
        return self.ship.get_health_status()

    async def close(self) -> None:
        """Nothing: the ship owns its client."""

    def __getattr__(self, name: str) -> Any:
        if name == "ship":  # not set yet (a copy being built): no endless lookup
            raise AttributeError(name)
        return getattr(self.ship, name)


def crew_client(client: Any, agent_id: str) -> Any:
    """The client for requests of the member ``agent_id``; the ship's own when she has no model profile.

    A wrapper of another member is taken off first, so a delegate or a reviewer never speaks with the caller's model.
    """
    ship = client.ship if isinstance(client, CrewModelClient) else client
    router = getattr(ship, "model_router", None)
    if isinstance(router, ModelRouter) and router.profiles.has_profile(agent_id):
        return CrewModelClient(ship, agent_id)
    return ship
```

### U-4: `src/probos/cognitive/cognitive_agent.py` (two blocks)

SEARCH:
```python
from probos.cognitive.concurrency_manager import ConcurrencyManager
```
REPLACE:
```python
from probos.cognitive.concurrency_manager import ConcurrencyManager
from probos.cognitive.crew_client import crew_client  # AD-1351
```

SEARCH:
```python
        self._llm_client = kwargs.get("llm_client")
```
REPLACE:
```python
        self._llm_client = crew_client(kwargs.get("llm_client"), self.id)  # AD-1351: hers when she has a model profile
```

### U-5: `src/probos/cognitive/code_reviewer.py` (two blocks)

SEARCH:
```python
from probos.cognitive.cognitive_agent import CognitiveAgent
```
REPLACE:
```python
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.crew_client import crew_client  # AD-1351
```
SEARCH:
```python
            response = await llm_client.complete(request)
```
REPLACE:
```python
            response = await crew_client(llm_client, self.id).complete(request)
```

### U-6: `src/probos/routers/config.py` (one block)

SEARCH:
```python
        return JSONResponse(status_code=400, content={"error": "patch_required"})
```
REPLACE:
```python
        return JSONResponse(status_code=400, content={"error": "patch_required"})

    # AD-1351: which model a crew member runs on is set in the config file, which no agent tool may write (BF-911).
    routing = patch.get("model_routing")
    if isinstance(routing, dict) and "crew_model_profiles" in routing:
        logger.warning("AD-1351 rejected a patch of model_routing.crew_model_profiles; it is set in the config file only.")
        return JSONResponse(
            status_code=400, content={"error": "file_only_field", "blocked": ["model_routing.crew_model_profiles"]},
        )
```

### U-7: `src/probos/startup/finalize.py` (one block)

SEARCH:
```python
        "unset" if ceiling is None else f"{ceiling:.2f} USD per million output tokens",
    )
```
REPLACE:
```python
        "unset" if ceiling is None else f"{ceiling:.2f} USD per million output tokens",
    )
    profiles = config.model_routing.crew_model_profiles
    if profiles:
        logger.info("AD-1351: crew model profiles: %s", "; ".join(
            f"{agent_type} ({', '.join(f'{tier}={name}' for tier, name in models.items())})"
            for agent_type, models in profiles.items()
        ))
        templates = getattr(getattr(runtime, "spawner", None), "list_templates", None)
        # The build pipeline makes its reviewer by hand (builder.py), so its type is in no template list.
        unknown = sorted(set(profiles) - set(templates()) - {"code_reviewer"}) if templates is not None else []
        if unknown:
            logger.warning(
                "AD-1351: model_routing.crew_model_profiles names %s, and no agent type of that name is registered yet; "
                "the entry has no effect until one is", ", ".join(unknown),
            )
```

### T-3: `tests/test_ad1270e2e_operations_models.py` (one block; it pins the model's dump, which gains a field)

SEARCH:
```python
        "cost_ceiling_per_million_output_tokens": None,
```
REPLACE:
```python
        "cost_ceiling_per_million_output_tokens": None,
        "crew_model_profiles": {},  # AD-1351
```

### T-4: `tests/test_ad1270e1_config_facade.py` (one block; it pins the number of config fields, which gains one)

SEARCH:
```python
    assert counts["field_definitions"] == 1931  # AD-1358 S3 (#1750): 1930 -> 1931; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1351 (#1650) adds ModelRoutingConfig.crew_model_profiles (1931 -> 1932).
    assert counts["field_definitions"] == 1932  # AD-1351 (#1650): 1931 -> 1932; AD-1206 intentionally adds github_repository.
```

### T-5: `tests/test_ad1152_agentic_correlation.py` (one block; it pins the digest of the whole default configuration, and its own rule for an added field is to pop it here)

SEARCH:
```python
    assert config["records"].pop("claim_currency_shadow_enabled") is False
```
REPLACE:
```python
    assert config["records"].pop("claim_currency_shadow_enabled") is False
    # AD-1351 (#1650) adds the crew model profiles to the model routing section after this capture. The map is empty by
    # default, and while it is empty no request, event or cache key changes; this observation names no profile.
    assert config["model_routing"].pop("crew_model_profiles") == {}
```

### T-6: `tests/fixtures/ad1343_seam_registry.py` (one block; the wrapper's row, 2.2)

SEARCH:
```python
    ("src/probos/cognitive/crew_synth.py", "CrewSynthesizer._synthesize_output"): "ship: the generic _SYSTEM_PROMPT, no crew identity or instructions",
```
REPLACE:
```python
    ("src/probos/cognitive/crew_synth.py", "CrewSynthesizer._synthesize_output"): "ship: the generic _SYSTEM_PROMPT, no crew identity or instructions",
    # AD-1351: it passes a caller's call on with her id. Each caller is itself a ``complete`` call that the census sees.
    ("src/probos/cognitive/crew_client.py", "CrewModelClient.complete"): "forward: starts no call; its only await is the ship client's complete",
```

### T-7: `tests/test_ad1343_stop_seam_inventory.py` (one block; what a `forward:` row must show, 2.2)

SEARCH:
```python
        if how.startswith("ship:"):
            continue
        fn = _function(rel, qualname)
```
REPLACE:
```python
        if how.startswith("ship:"):
            continue
        fn = _function(rel, qualname)
        if how.startswith("forward:"):
            # AD-1351: its name is the callee the census reads, so each caller is a call site of its own; and its one model
            # call is its only await, so nothing can run between a caller's stop question and the ship's client.
            sent = [n for n in ast.walk(fn) if _calls("complete")(n)]
            assert fn.name == "complete" and [ast.unparse(n.func) for n in sent] == ["self.ship.complete"], qualname
            assert [n.value for n in ast.walk(fn) if isinstance(n, ast.Await)] == sent, qualname
            continue
```

### T-8: `tests/test_ad1346_admission_ticket_sinks.py` (two blocks; SK8 lists the wrapper, 2.2)

SEARCH:
```python
- SK8  in ``src``, the classes whose base is named ``BaseLLMClient`` are ``OpenAICompatibleClient`` and
       ``MockLLMClient``, no class's base is named ``OpenAICompatibleClient``, ``_complete_inner`` is called only in
```
REPLACE:
```python
- SK8  in ``src``, the classes whose base is named ``BaseLLMClient`` are ``OpenAICompatibleClient``,
       ``MockLLMClient`` and, from AD-1351, ``CrewModelClient``, which sends only through the ship client's ``complete``;
       no class's base is named ``OpenAICompatibleClient``, ``_complete_inner`` is called only in
```

SEARCH:
```python
    assert bases == {(_LLM, "OpenAICompatibleClient", "BaseLLMClient"), (_LLM, "MockLLMClient", "BaseLLMClient")}, sorted(bases)
```
REPLACE:
```python
    # AD-1351: the third class has no transport. Its one model call is the ship client's ``complete``: the ``forward:`` row
    # of the AD-1343 seam registry holds it to that, so a call through it meets the gateway's first statement as any other.
    assert bases == {
        (_LLM, "OpenAICompatibleClient", "BaseLLMClient"), (_LLM, "MockLLMClient", "BaseLLMClient"),
        ("src/probos/cognitive/crew_client.py", "CrewModelClient", "BaseLLMClient"),
    }, sorted(bases)
```

### T-1: new file `tests/test_ad1351_no_profile_golden.py`

```python
"""AD-1351: with no crew model profile, routing is what it was before. This file passes before and after the change."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from probos.cognitive.code_reviewer import CodeReviewAgent
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.events import EventType
from probos.types import LLMRequest
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES, _cognitive, _FakeEndpoints, _wired

TIERS = ("fast", "standard", "deep")


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _FakeEndpoints:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    endpoints = _FakeEndpoints()

    def build(client: OpenAICompatibleClient, tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=client._tier_configs[tier]["base_url"], transport=httpx.MockTransport(endpoints.handle),
        )

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", build)
    return endpoints


def _routed(tier: str) -> tuple[Any, dict[str, Any]]:
    return EventType.MODEL_ROUTED, {"chosen_model": _NAMES[tier], "tier": tier, "reason": "single candidate"}


@pytest.mark.parametrize("tier", TIERS)
async def test_a_tier_call_sends_the_ships_model_and_says_what_it_said(fake: _FakeEndpoints, tier: str) -> None:
    runtime, client = _wired(_cognitive())
    response = await client.complete(LLMRequest(prompt="ping", tier=tier))
    await client.close()

    assert fake.calls == [(_HOSTS[tier], _NAMES[tier])]
    assert runtime.events == [_routed(tier)]
    assert list(client._cache) == [f"{tier}:{hash('ping')}"]
    assert (response.model, response.answered_model, response.answered_tier) == (_NAMES[tier], _NAMES[tier], tier)


async def test_a_named_agent_without_a_profile_adds_only_the_correlation(fake: _FakeEndpoints) -> None:
    runtime, client = _wired(_cognitive())
    request = LLMRequest(prompt="ping", tier="fast", agent_id="agent-1")
    await client.complete(request)
    await client.close()

    kind, data = _routed("fast")
    assert runtime.events == [(kind, {
        **data, "request_id": request.id, "agent_id": "agent-1", "requested_tier": "fast", "chosen_tier": "fast",
    })]
    assert list(client._cache) == [f"fast:{hash('ping')}"]


async def test_the_fallback_chain_keeps_its_order(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive())
    fake.down.update({_HOSTS["standard"], _HOSTS["fast"]})
    await client.complete(LLMRequest(prompt="ping", tier="standard"))
    await client.close()

    assert fake.models == [_NAMES["standard"], _NAMES["fast"], _NAMES["deep"]]
    assert [client._consecutive_failures[tier] for tier in TIERS] == [1, 1, 0]


async def test_an_empty_native_answer_of_the_ships_model_is_still_an_answer(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive(llm_api_format_standard="ollama"))
    response = await client.complete(LLMRequest(prompt="ping", tier="standard"))  # the fake's reply has no native text
    await client.close()

    assert fake.models == [_NAMES["standard"]]
    assert (response.content, response.error, response.answered_tier) == ("", None, "standard")


async def test_an_agent_holds_the_ships_client_itself(fake: _FakeEndpoints) -> None:
    _, client = _wired(_cognitive())
    agent = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent", llm_client=client)
    await client.close()

    assert agent.llm_client is client


async def test_a_review_names_no_agent_in_its_routing(fake: _FakeEndpoints) -> None:
    runtime, client = _wired(_cognitive())
    reviewer = CodeReviewAgent(agent_id="code_reviewer", name="CodeReviewAgent")
    await reviewer.review(file_changes=[], spec_title="t", llm_client=client)
    await client.close()

    assert fake.models == [_NAMES["standard"]]
    assert runtime.events == [_routed("standard")]
```

### T-2: new file `tests/test_ad1351_crew_model_profile.py`

```python
"""AD-1351 (#1650): a model profile per crew member over the ship's tier table.

The real client, router and wiring over an in-process transport (the AD-1327 rig); no network, no live model.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

import probos
from probos.cognitive.code_reviewer import CodeReviewAgent
from probos.cognitive.crew_client import CrewModelClient, crew_client
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.cognitive.verifier_independence import classify_independence
from probos.config import CognitiveConfig, LLMRateConfig, ModelRoutingConfig, SystemConfig
from probos.events import EventType
from probos.startup.finalize import _wire_model_routing
from probos.substrate.identity import generate_agent_id
from probos.types import LLMRequest, LLMResponse
from probos.ws_event_stream import detach_json_value
from tests.test_ad741_config_api import _build_runtime, _client
from tests.test_ad1324_router_floor import _Runtime
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES, _cognitive, _FakeEndpoints

OWN = {"fast": "gpt-5.1-mini", "standard": "gpt-5.1", "deep": "gemini-3-pro"}
CREW = generate_agent_id("counselor", "counselor", 0)
SCOUT = generate_agent_id("scout", "scout", 0)
BUILDER = generate_agent_id("builder", "builder", 0)
REVIEWER = "code_reviewer"  # the id the build pipeline gives it


class _Models(_FakeEndpoints):
    """Answers with the model's name, in the OpenAI and the native shape at once.

    ``missing`` models get a 404, ``silent`` ones an empty reply, ``renamed`` ones another name; ``fail`` hits all.
    """

    def __init__(self) -> None:
        super().__init__()
        self.missing: set[str] = set()
        self.silent: set[str] = set()
        self.renamed: dict[str, str] = {}
        self.fail = ""

    def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        model = body["model"]
        self.calls.append((request.url.host, model))
        self.bodies.append(body)
        if self.fail == "down":
            raise httpx.ConnectError("down", request=request)
        if self.fail == "slow":
            raise httpx.ReadTimeout("slow", request=request)
        if self.fail == "broken":
            return httpx.Response(200, text="not json")
        if self.fail == "missing" or model in self.missing:
            return httpx.Response(404, json={})
        content = "" if self.fail == "silent" or model in self.silent else f"pong from {model}"
        return httpx.Response(200, json={
            "message": {"content": content},
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 2, "prompt_tokens": 1},
            "model": self.renamed.get(model, model),
        })


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _Models:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    endpoints = _Models()

    def build(client: OpenAICompatibleClient, tier: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=client._tier_configs[tier]["base_url"], transport=httpx.MockTransport(endpoints.handle),
        )

    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", build)
    return endpoints


def _ship(
    profiles: dict[str, dict[str, str]] | None = None, *, ceiling: float | None = None,
    cognitive: CognitiveConfig | None = None, spawner: Any = None,
) -> tuple[Any, OpenAICompatibleClient]:
    config = SystemConfig(
        cognitive=cognitive or _cognitive(),
        model_routing=ModelRoutingConfig(
            cost_ceiling_per_million_output_tokens=ceiling,
            crew_model_profiles={"counselor": OWN} if profiles is None else profiles,
        ),
    )
    client = OpenAICompatibleClient(config=config.cognitive, rate_config=LLMRateConfig())
    client._endpoint_failopen_jitter_seconds = 0.0  # the pause after an empty answer is not under test
    runtime = _Runtime(client)
    if spawner is not None:
        runtime.spawner = spawner
    _wire_model_routing(runtime=runtime, config=config)
    return runtime, client


async def _ask(client: Any, agent_id: str = CREW, tier: str = "standard", **fields: Any) -> LLMResponse:
    return await crew_client(client, agent_id).complete(LLMRequest(prompt="ping", tier=tier, **fields))


def _reports(runtime: Any) -> list[tuple[Any, dict[str, Any]]]:
    """The events that say which model answered, oldest first; the ship's own routing events name none."""
    return [(kind, data) for kind, data in runtime.events if "answered_model" in data]


# -- the model of each tier ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("tier", list(OWN))
async def test_a_profile_names_the_model_of_each_tier(fake: _Models, tier: str) -> None:
    runtime, client = _ship()
    request = LLMRequest(prompt="ping", tier=tier)
    response = await crew_client(client, CREW).complete(request)

    assert fake.calls == [(_HOSTS[tier], OWN[tier])]
    assert (response.model, response.answered_model, response.answered_tier) == (OWN[tier], OWN[tier], tier)
    assert runtime.events == [(EventType.MODEL_ROUTED, {
        "chosen_model": OWN[tier], "tier": tier, "reason": "crew model profile", "request_id": request.id,
        "agent_id": CREW, "requested_tier": tier, "chosen_tier": tier, "answered_model": OWN[tier], "cached": False,
    })]


async def test_a_tier_the_profile_does_not_name_is_the_ships_and_is_recorded(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, client = _ship({"counselor": {"deep": OWN["deep"]}})
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        response = await _ask(client, tier="fast")

    assert fake.models == [_NAMES["fast"]]
    assert list(client._cache) == [f"fast:{hash('ping')}"]  # the ship's own key
    assert _reports(runtime) == [(EventType.MODEL_ROUTED, {
        "chosen_model": _NAMES["fast"], "tier": "fast",
        "reason": "the crew model profile names no model for tier fast", "request_id": response.request_id,
        "agent_id": CREW, "requested_tier": "fast", "chosen_tier": "fast", "answered_model": _NAMES["fast"],
        "cached": False,
    })]
    assert [r.levelname for r in caplog.records if "AD-1351" in r.getMessage()] == ["INFO"]  # no WARNING


async def test_a_member_without_a_profile_gets_the_ships_client_itself(fake: _Models) -> None:
    _, client = _ship()
    assert crew_client(client, SCOUT) is client
    assert crew_client(client, "") is client
    assert crew_client(crew_client(client, CREW), SCOUT) is client
    assert crew_client(None, CREW) is None


# -- ceiling, floor, exact tier -----------------------------------------------------------------------------------


@pytest.mark.parametrize("model", ["claude-opus-4-6", "gpt-5.1"], ids=["above", "unpriced"])
async def test_a_profile_does_not_pass_the_cost_ceiling(fake: _Models, model: str) -> None:
    runtime, client = _ship({"counselor": {"standard": model}}, ceiling=20.0)
    await _ask(client)

    assert fake.models == [_NAMES["standard"]]
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["chosen_model"] == report["answered_model"] == _NAMES["standard"]
    assert report["reason"].startswith("cost ceiling 20.00") and model in report["reason"]


async def test_a_priced_model_within_the_ceiling_is_asked(fake: _Models) -> None:
    _, client = _ship({"counselor": {"standard": _NAMES["fast"]}}, ceiling=20.0)
    await _ask(client)
    assert fake.models == [_NAMES["fast"]]


async def test_the_floor_picks_the_tier_of_her_model(fake: _Models) -> None:
    _, client = _ship()
    await _ask(client, tier="fast", min_tier="deep")
    assert fake.calls == [(_HOSTS["deep"], OWN["deep"])]


async def test_below_the_floor_nothing_is_asked_when_her_model_fails(fake: _Models) -> None:
    _, client = _ship()
    fake.missing.add(OWN["deep"])
    await _ask(client, tier="fast", min_tier="deep")
    assert fake.calls == [(_HOSTS["deep"], OWN["deep"]), (_HOSTS["deep"], _NAMES["deep"])]


async def test_an_exact_request_stays_in_its_tier(fake: _Models) -> None:
    _, client = _ship()
    fake.missing.update({OWN["standard"], _NAMES["standard"]})
    response = await _ask(client, exact_tier=True)
    assert fake.models == [OWN["standard"], _NAMES["standard"]]
    assert response.error_kind == "tier_unavailable"


# -- a model that does not answer ---------------------------------------------------------------------------------


async def test_the_ships_model_answers_when_hers_does_not_and_the_record_says_so(fake: _Models) -> None:
    runtime, client = _ship()
    fake.missing.add(OWN["standard"])
    response = await _ask(client)

    assert fake.calls == [(_HOSTS["standard"], OWN["standard"]), (_HOSTS["standard"], _NAMES["standard"])]
    assert response.answered_model == _NAMES["standard"]
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["reason"] == "the crew model profile's gpt-5.1 did not answer"
    assert (report["agent_id"], report["answered_model"]) == (CREW, _NAMES["standard"])


async def test_an_empty_native_answer_of_hers_goes_to_the_ships_model(fake: _Models) -> None:
    runtime, client = _ship(cognitive=_cognitive(llm_api_format_standard="ollama"))
    fake.silent.add(OWN["standard"])
    response = await _ask(client)

    assert fake.models == [OWN["standard"], _NAMES["standard"]]  # hers once: no second try on a native endpoint
    assert (response.content, response.error) == (f"pong from {_NAMES['standard']}", None)
    [report] = runtime.of(EventType.MODEL_FALLBACK)
    assert report["answered_model"] == _NAMES["standard"]


@pytest.mark.parametrize("fail", ["missing", "silent", "down", "slow", "broken", "error"])
async def test_her_failed_attempt_is_not_the_tiers_failure(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, fail: str,
) -> None:
    _, client = _ship()
    fake.fail = fail
    if fail == "error":
        async def _refuse(*_args: Any, **_kwargs: Any) -> LLMResponse:
            return LLMResponse(content="", error="refused")

        monkeypatch.setattr(client, "_call_api", _refuse)
    for prompt in ("one", "two"):
        await crew_client(client, CREW).complete(LLMRequest(prompt=prompt, tier="standard"))

    assert client._consecutive_failures["standard"] == 2  # the ship's own model, once in each call
    if fail == "silent":
        assert client._endpoint_failure_states[client._client_key("standard")].failures == 2


async def test_her_answer_does_not_clear_the_tiers_failures(fake: _Models) -> None:
    _, client = _ship()
    client._consecutive_failures["standard"] = 3
    for _ in range(3):
        await _ask(client)
    assert client._consecutive_failures["standard"] == 3


async def test_a_reply_that_names_another_model_is_reported_once(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, client = _ship()
    fake.renamed[OWN["standard"]] = "gpt-4o-mini"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.model_router"):
        await _ask(client)
        response = await _ask(client)

    assert response.answered_model == "gpt-4o-mini"
    assert [e["answered_model"] for e in runtime.of(EventType.MODEL_ROUTED)] == ["gpt-4o-mini"] * 2
    assert len([r for r in caplog.records if "the reply names gpt-4o-mini" in r.getMessage()]) == 1


LONG = "crew-" + "x" * 195  # 200 characters: as much of a provider's name as a report shows


@pytest.mark.parametrize(
    ("sent", "named", "warnings"),
    [
        (LONG + "a", [LONG + "a"], 0),
        (LONG, [LONG + "a"], 1),
        (OWN["standard"], [LONG + "a", LONG + "b", LONG + "a"], 2),
    ],
    ids=["same", "other-after-200", "two-that-start-alike"],
)
async def test_a_long_name_is_compared_whole_and_shown_short(
    fake: _Models, caplog: pytest.LogCaptureFixture, sent: str, named: list[str], warnings: int,
) -> None:
    assert len(LONG) == 200
    runtime, client = _ship({"counselor": {"standard": sent}})
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        for name in named:
            fake.renamed[sent] = name
            response = await _ask(client)
            assert (response.model, response.answered_model, response.cached) == (sent, name, False)

    assert fake.models == [sent] * len(named)
    assert [data["answered_model"] for _, data in _reports(runtime)] == [LONG] * len(named)
    lines = [(r.levelname, r.getMessage()) for r in caplog.records if r.name == "probos.cognitive.model_router"]
    assert len([text for level, text in lines if level == "INFO" and f" answered={LONG} own=True" in text]) == len(named)
    warned = [text for level, text in lines if level == "WARNING"]
    assert len(warned) == warnings and all(f"the reply names {LONG}: another model" in text for text in warned)
    # The repeat memory holds no text whose length a provider chose.
    assert all(len(part) <= 200 for key in runtime.model_router.profiles._reported for part in key)


async def test_half_a_surrogate_pair_in_a_reply_name_does_not_cost_her_answer(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    named = "gpt-5.1\ud800"  # valid as a JSON escape, not as UTF-8
    shown = "gpt-5.1\\ud800"  # the escape as plain text
    body = json.dumps({
        "choices": [{"message": {"content": "pong"}, "finish_reason": "stop"}],
        "usage": {"total_tokens": 2, "prompt_tokens": 1}, "model": named,
    })
    monkeypatch.setattr(fake, "handle", lambda _request: httpx.Response(200, content=body))
    runtime, client = _ship()
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        response = await _ask(client)

    assert (response.model, response.answered_model) == (OWN["standard"], named)
    [(kind, data)] = _reports(runtime)
    assert (kind, data["answered_model"]) == (EventType.MODEL_ROUTED, shown)
    assert detach_json_value(data) == data  # the HXI's event stream drops an event that this refuses
    lines = [(r.levelname, r.getMessage()) for r in caplog.records if r.name == "probos.cognitive.model_router"]
    [warned] = [text for level, text in lines if level == "WARNING"]
    [logged] = [text for level, text in lines if level == "INFO" and f" answered={shown} own=True" in text]
    assert f"the reply names {shown}: another model" in warned
    assert warned.encode("utf-8") and logged.encode("utf-8")  # the log file and the gate's workers take no other text


# -- the cache ----------------------------------------------------------------------------------------------------


async def test_a_cached_reply_is_never_another_models(fake: _Models) -> None:
    _, client = _ship({"counselor": {"standard": "gpt-5.1"}, "scout": {"standard": "gemini-3-pro"}})
    asked = {CREW: "gpt-5.1", SCOUT: "gemini-3-pro", BUILDER: _NAMES["standard"]}
    for agent_id in asked:
        await _ask(client, agent_id)
    fake.fail = "down"

    for agent_id, model in asked.items():
        replay = await _ask(client, agent_id)
        assert (replay.cached, replay.answered_model, replay.content) == (True, model, f"pong from {model}")


def test_the_cache_key_changes_only_with_a_profile_model(fake: _Models) -> None:
    _, client = _ship()
    assert client._cache_key("standard", "p") == client._cache_key("standard", "p", "", "") == f"standard:{hash('p')}"
    keys = {client._cache_key("standard", "p", rules, model) for rules in ("", "r") for model in ("", "a", "b")}
    assert len(keys) == 6


@pytest.mark.parametrize("hers", [True, False], ids=["hers", "ships"])
@pytest.mark.parametrize("limited", [True, False], ids=["rate-limited", "unavailable"])
async def test_a_cached_reply_is_reported_as_the_call_that_got_it(
    fake: _Models, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, limited: bool, hers: bool,
) -> None:
    runtime, client = _ship()
    if not hers:
        fake.missing.add(OWN["standard"])
    await _ask(client)

    async def _refuse(*_args: Any, **_kwargs: Any) -> bool:
        return False

    if limited:
        monkeypatch.setattr(client, "_wait_for_rate_limit", _refuse)
    else:
        fake.fail = "down"
    with caplog.at_level(logging.INFO, logger="probos.cognitive.model_router"):
        replay = await _ask(client)

    assert (replay.cached, replay.answered_model) == (True, OWN["standard"] if hers else _NAMES["standard"])
    (first_kind, first), (kind, report) = _reports(runtime)
    assert first_kind == kind == (EventType.MODEL_ROUTED if hers else EventType.MODEL_FALLBACK)
    assert report == {**first, "request_id": replay.request_id, "cached": True}
    [line] = [r.getMessage() for r in caplog.records if "crew model call" in r.getMessage()]
    assert replay.request_id in line and line.endswith(f"own={hers} cached=True")


# -- what a profile does not reach --------------------------------------------------------------------------------


@pytest.mark.parametrize("tier, model", [("vision", "qwen-vl"), ("verifier", "gpt-judge")])
async def test_vision_and_the_verifier_tier_ignore_profiles(fake: _Models, tier: str, model: str) -> None:
    _, client = _ship(cognitive=_cognitive(llm_model_vision="qwen-vl", llm_model_verifier="gpt-judge"))
    await _ask(client, tier=tier)
    assert fake.models == [model]


# -- the reviewer, and independence -------------------------------------------------------------------------------


@pytest.mark.parametrize("own, asked", [(True, "gpt-5.1"), (False, "claude-sonnet-4-6")], ids=["profile", "none"])
async def test_a_reviewer_never_speaks_with_the_builders_model(fake: _Models, own: bool, asked: str) -> None:
    profiles = {"builder": {"standard": "claude-opus-4-6"}}
    if own:
        profiles["code_reviewer"] = {"standard": "gpt-5.1"}
    _, client = _ship(profiles)
    reviewer = CodeReviewAgent(agent_id=REVIEWER, name="CodeReviewAgent")
    await reviewer.review(file_changes=[], spec_title="t", llm_client=crew_client(client, BUILDER))
    assert fake.models == [asked]


@pytest.mark.parametrize("model, outcome", [("gpt-5.1", "independent"), ("claude-opus-4-6", "same_model")])
async def test_independence_reads_the_models_that_answered(fake: _Models, model: str, outcome: str) -> None:
    _, client = _ship({"builder": {"standard": "claude-opus-4-6"}, "code_reviewer": {"standard": model}})
    built, reviewed = await _ask(client, BUILDER), await _ask(client, REVIEWER)
    assert classify_independence(reviewed.answered_model or "", [built.answered_model or ""]) == outcome


# -- the crew's paths ---------------------------------------------------------------------------------------------


async def test_an_agent_with_a_profile_holds_her_own_client(fake: _Models) -> None:
    _, client = _ship({"code_reviewer": OWN})
    hers = CodeReviewAgent(agent_id=REVIEWER, name="CodeReviewAgent", llm_client=client).llm_client
    assert isinstance(hers, CrewModelClient) and hers.ship is client
    assert hers.model_router is client.model_router
    assert hers.get_health_status() == client.get_health_status()

    await hers.close()  # the ship's client stays open
    await hers.complete(LLMRequest(prompt="ping", tier="deep"))
    assert fake.models == [OWN["deep"]]


async def test_a_request_that_names_its_agent_keeps_that_name(fake: _Models) -> None:
    _, client = _ship({"counselor": OWN, "scout": {"standard": "gemini-3-pro"}})
    await crew_client(client, CREW).complete(LLMRequest(prompt="ping", tier="standard", agent_id=SCOUT))
    assert fake.models == ["gemini-3-pro"]


# -- the setting, and who writes it -------------------------------------------------------------------------------


@pytest.mark.parametrize("fields", [
    {"crew_model_profiles": {"counselor": {"vision": "m"}}},
    {"crew_model_profiles": {"counselor": {"fast": ""}}},
    {"crew_model_profiles": {"counselor": {"fast": " m"}}},
    {"crew_model_profiles": {"counselor": {}}},
    {"crew_model_profiles": {" ": {"fast": "m"}}},
    {"crew_model_profiles": {"counselor": {"fast": "m"}}, "enabled": False},
], ids=["vision-tier", "no-name", "padded-name", "no-tier", "no-agent", "routing-off"])
def test_a_profile_that_could_not_work_is_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ModelRoutingConfig(**fields)


def test_the_default_is_no_profile() -> None:
    assert SystemConfig().model_routing.crew_model_profiles == {}
    assert ModelRoutingConfig(enabled=False).crew_model_profiles == {}


def test_the_wiring_names_the_profiles_and_an_unknown_agent_type(
    fake: _Models, caplog: pytest.LogCaptureFixture,
) -> None:
    spawner = SimpleNamespace(list_templates=lambda: {"counselor": object})
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        _ship({"counselor": {"fast": "m"}, "code_reviewer": {"deep": "n"}, "counsellor": {"fast": "o"}}, spawner=spawner)

    said = [(r.levelname, r.getMessage()) for r in caplog.records if "AD-1351" in r.getMessage()]
    assert [level for level, _ in said] == ["INFO", "WARNING"]
    assert "counselor (fast=m); code_reviewer (deep=n)" in said[0][1]
    assert "names counsellor, and" in said[1][1]


def test_the_settings_route_does_not_write_profiles(tmp_path: Path) -> None:
    runtime = _build_runtime(tmp_path)
    before = Path(runtime.config_path).read_bytes()
    client = _client(runtime)
    for value in ({}, {"counselor": {"fast": "m"}}):
        csrf = client.get("/api/config").json()["csrf_token"]
        answer = client.post(
            "/api/config", json={"patch": {"model_routing": {"crew_model_profiles": value}}},
            headers={"X-Probos-CSRF": csrf},
        )
        assert (answer.status_code, answer.json()["error"]) == (400, "file_only_field")
    assert Path(runtime.config_path).read_bytes() == before
    assert runtime.config.model_routing.crew_model_profiles == {}


def test_only_these_files_name_the_setting() -> None:
    """A new name here is a new reader or writer: say in the change why an agent cannot reach it."""
    source = Path(probos.__file__).parent
    named = {
        path.relative_to(source).as_posix() for path in source.rglob("*.py")
        if re.search(r"\bcrew_model_profiles\b", path.read_text(encoding="utf-8"))
    }
    assert named == {
        "config_models/operations.py", "cognitive/model_router.py", "startup/finalize.py", "routers/config.py",
    }
```

### U-K1: `PROGRESS.md` (commit C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1650 (YYYY-MM-DD), AD-1351 slice 1 -- a crew member can have her own model.**
- **Why.** The router picked a model by tier alone, so a crew reviewer and a crew builder always shared one, and a model could not be tried on one member.
- **Change.** `model_routing.crew_model_profiles` maps an agent type to a model per tier (fast, standard, deep). Her model is asked first on that tier's endpoint; if it does not answer, the ship's chain runs as before. The cost ceiling and the stakes floor hold, and a model without a known price fits no ceiling.
- **Record.** Each text-tier call of a member with a profile logs and reports which model answered, a cached reply too. The reply cache keeps models apart. Her model's failures do not count in the tier's health.
- **Off by default.** No profile ships. With none, requests, events and cache keys are what they were. The map is set in the config file only; the settings route refuses it.
- **Still to come, slice 2.** Dispatched and delegated work, chain steps and the second passes of a direct message do not follow a profile yet, and the judges' list of crew models does not name one. Set no profile before that slice; it ends #1650.
- **Contract.** `prompts/ad-1351-per-crew-model-profile.md`. Tests: `tests/test_ad1351_crew_model_profile.py`, `tests/test_ad1351_no_profile_golden.py`.

```

### U-K2: `DECISIONS.md` (commit C2; the top of Era V)

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1650 -- AD-1351: a model profile per crew member over the ship's tier table (YYYY-MM-DD, #1650)
- **The rule.** A profile's model is one attempt in front of the ship's fallback chain, at the first tier the stakes floor admits, and only within the cost ceiling. A model without a known price fits no ceiling.
- **Keyed by agent type.** Crew members pick their own callsigns, so a callsign key would let a member pick her model.
- **A client wrapper carries the identity**, and only for a member with a profile. Without one she holds the ship's client object itself.
- **Not in the registry.** A profile model registered there would be a candidate for the whole crew.
- **Her model is not the tier.** Its failures and answers stay out of the tier's health. An empty reply of hers is no answer, on a native endpoint too.
- **The stop table knows a forwarder.** The wrapper passes a caller's model call on, so its row in the AD-1343 table is `forward:`. The test holds that it makes one call and awaits nothing else. It stays a `BaseLLMClient`, so the AD-1346 list of model clients names it too.
- **The config file is the only way in.** The settings route refuses the map.
- **Judges.** A judge is compared with every model the crew uses. Slice 2 adds the profile models to that set before judged work runs on them.
- **Accepted.** A slow model costs its timeout before the ship's model is asked; the spend record has no price for a model that is not also a ship tier model.

```

## 9. Verified Against Codebase (2026-12-27, `G:\tmp\bld-gatec4`)

Paths under `src/probos/` unless given.

| Claim | Evidence |
|---|---|
| Correlation, fallback chain, attempt loop, success and failure accounting | `cognitive/llm_client.py:1506-1516, 1574-1580, 1599-1650, 1784-1994` |
| Cache key and its three uses | `llm_client.py:1109-1115, 1529, 1842, 2004` |
| Tier health: three failures read as unreachable | `llm_client.py:2571-2593` |
| Breaker counting; a recovery probe always reopens | `llm_client.py:562-611` |
| `model` is the id sent, `answered_model` the name in the reply | `llm_client.py:2445-2456`; `types.py:358-364` |
| Ceiling refuses a price of 0.0; catalog prices 15, 15, 75 | `model_router.py:101-110`; `model_registry.py:51-87` |
| `from_tier_models` prices and re-tiers a model | `model_registry.py:175-196` |
| Router built in one function, for boot, wiring and doctor | `model_router.py:456-476`; `__main__.py:338-340`; `startup/finalize.py:4404-4419` |
| The boot client has its router before an agent is made | `__main__.py:338-340, 700` |
| `self.id` stands before line 1558 | `cognitive_agent.py:1555` (`super().__init__`); `substrate/agent.py:208-225` |
| The executor's `agent_id` reaches the loop's construction | `agentic_dispatch.py:2902-2905, 4442-4443` |
| `delegate_task` keeps the first executor's client | `agentic_dispatch.py:3600-3604`; `tools/delegate_task_tool.py:467` |
| Chain steps get the ship's client and `_agent_id` in the context | `startup/finalize.py:6416-6434`; `cognitive_agent.py:6455, 6488, 6640, 6681` |
| `classify_independence` takes names only | `verifier_independence.py:68-88` |
| The settings route takes any path that is not a secret | `routers/config.py:260-322` |
| Protected config writes | `security/file_access.py:459-473, 563-582`; used in `file_writer.py`, `swe_harness/tools.py`, `skill_framework.py` |
| The dump test pins the model | `tests/test_ad1270e2e_operations_models.py:187-190, 405-409` |
| The reference generator prints the summary paragraph and field descriptions | `scripts/gen_config_reference.py:155-173` |
| Source scans of `_complete_inner` keep their strings | `tests/test_ad742a_vision_fast_tier.py:127-139`: `fallback_tiers = [tier]` and both vision branches are untouched |
| `cognitive_agent.py` and the in-flight items | U-4 is its only change; neither item touches that file |
| v1.2: the two native exceptions; both cache returns (base tree) | `llm_client.py:1725, 1782`; `llm_client.py:1528-1532, 2003-2008` |
| v1.2: `model` is the id sent on both transports | `llm_client.py:2484-2496, 2552-2561` (candidate) |
| v1.2: BF-612's retry leaves native endpoints out on purpose | `tests/test_bf612_empty_content_retry.py:305-330` |
| v1.2: the crew census, its two tests and its rows | `tests/test_ad1343_stop_seam_inventory.py:183-200`; the registry `:133-140` |
| v1.2: outside `crew_*` a model call is reported and gated by nothing | `tests/test_ad1343_seam_registry.py:127-134` |
| v1.2: the pinned digest, its rule and its three nodes | `tests/test_ad1152_agentic_correlation.py:55-63, 247-453, 664-680, 684-734` |
| v1.3: SK8, its scan and its docstring | `tests/test_ad1346_admission_ticket_sinks.py:39-42, 257-284, 532-542`; both SEARCH texts once in the base file (`:39-40`, `:536`) |
| v1.3: the gateway's check is the first statement and presents `request.agent_id` | `llm_client.py:1509`; the comparison `admission/tickets.py:284-286`; no id, no comparison `admission/service.py:279` |
| v1.3: receivers that declare a `BaseLLMClient` | `builder.py:512, 822, 899, 1274`; `swe_harness/agentic_loop.py:1381`, `native_builder.py:72`, `session_compactor.py:75` |
| v1.3: any `httpx`, `aiohttp`, `urllib` call in `src` needs a row | the effect census of AD-1346, its lines 24-28 and 157-162 |
| v1.3: T-2 drives the wrapper through the real gateway | `tests/test_ad1351_crew_model_profile.py:80-100`: a real `OpenAICompatibleClient`; only its HTTP client is replaced |
| v1.4: the cut came before the comparison and the key | `model_router.py:239-243` of the v1.3 candidate; reproduced by the second review's `p04` and `p06` and by the orchestrator |
| v1.4: the reply's name is kept verbatim and without a limit | `llm_client.py:142-149` (candidate) |
| v1.4: the repeat memory holds 256 keys, then starts empty | `model_router.py:62, 131-138` (candidate) |
| v1.4: the comparison strips, drops a vendor path and folds case | `model_registry.py:121-126` |
| v1.4: the report runs inside her attempt, so an exception in it ends the attempt | `llm_client.py:1892-1896, 2017-2035` (candidate) |
| v1.4: the encoding with `surrogatepass` before a digest is the usual form here | `cognitive/belief_shadow.py:251`, `swe_harness/turn_diff.py:355` |
| v1.4: the two import lines of U-2's second block stand once, side by side, on the base | `model_router.py:40-41` (base) |
| v1.4: the test's own body text is needed for half a surrogate pair | `httpx/_content.py:177-178` writes `json=` with `ensure_ascii=False`, which cannot encode it |
| v1.5: one binding, `answered`, feeds the event, the WARNING and the INFO line | `model_router.py:248`, read at `:257, 278, 286` (candidate) |
| v1.5: the HXI's event stream encodes each string strictly, and drops an event it refuses with a WARNING | `ws_event_stream.py:140-153, 181-182, 416-445, 480` (candidate) |
| v1.5: it demands no set of keys for the two routing events | `ws_event_stream.py:43-62, 484-487`: neither is in those tables (candidate) |
| v1.5: the hub gets every live event | `api.py:174-183` (candidate) |
| v1.5: the vessel's log file is strict UTF-8 | `__main__.py:176-180`: `encoding="utf-8"`, no `errors=` (candidate) |
| v1.5: the same encode and decode is used here for text that is shown | `execution/command_escalation.py:155`; `knowledge/claim_currency.py:244-245` for a name in a log line (candidate) |
| v1.5: pytest writes a red row's raw line at `-n 0` | `_pytest/_io/terminalwriter.py:169-176`: it falls back to an escaped form |

**Run by the orchestrator (v1.5):** `detach_json_value` on the raw name raises `WireValueError("wire_string_invalid")`, and it returns the escaped name equal; a strict UTF-8 stream handler writes 0 bytes for a line with the raw name and 31 for the escaped one; the expression of the new line gives the six-character escape.

**Read only, not run:** what else is new in v1.5, and every count that sections 5 to 7 call a reading. I ran no pytest and imported nothing. The commit id of the base is the request's.

## 10. Absence Verified (2026-12-27)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing names the new setting | Grep `crew_model_profiles\|CrewModelProfiles\|crew_profiles` in `*.py, *.ts, *.tsx, *.yaml` | only `crew_profiles` (personality files and their store) | yes. The v1 row said the same of `crew_models` and was wrong: that word stands in `verifier_independence.py`, `independent_convergence.py` and `procedure_judge.py` |
| No other builder of the judge policy | Grep `VerifierJudgePolicy\|from_cognitive\(` in `src/probos` | five callers of `from_cognitive`: `__main__.py:366`, `verifier_check.py:37`, `finalize.py:2682`, `procedure_challenger.py:691`, `independent_convergence.py:348`; one `replace` of it, `procedure_judge.py:224` | yes |
| No test pins the text or the private names the router's change touches | Grep `emit failed\|AD-463: model routing for tier` and `_reported\b\|_emit_routed\|_emit_fallback\|\._report\(` in the `ad463`, `bf886`, `ad1324`, `ad1325`, `ad1327` tests | none; `test_bf886_model_routing_config.py:504` sets `_REPORTED_LIMIT` in the module, which `_is_new` reads there | yes, in those files |
| No settings-screen field for `model_routing` | Grep `FieldDescriptor\("model_routing` in `*.py` | none | yes |
| No other code writes the loaded config | Grep `write_config_atomic\(\|load_config\(` | setup (`__main__.py:1995`), load sites; `routers/config.py:346` has its own writer | yes, with U-6 |
| The new names are free | Grep `crew_client\|CrewModelClient` in `*.py` | none | yes |
| No agent's client is type-tested | Grep `isinstance\([^\n]*(LLMClient\|CompatibleClient)` | `commands_llm.py:26, 77, 138`, `runtime.py:3553`: all the ship's client | yes |
| No second caller of `_revise` | Grep `_revise\(` in `*.py` | the definition and one call | yes |
| No price or journal row per loop step to extend | Grep `journal\.record\(` | 6 sites, none in the loop | yes |
| v1.2: only T-5 pins the whole default dump against a stored value | in `tests`, `*.py`: Grep `(SystemConfig\|load_config\|default_config\|system_config\|cfg\|config)(\([^\n]*\))?\.(model_dump\|model_dump_json\|json\|dict)\(`, and `config_sha\|config_digest\|config_hash`; in `*.json, *.yaml`: `config_sha\|config_digest\|config_hash` | the table below | yes |
| v1.2: only T-3 pins a whole `ModelRoutingConfig` | Grep `ModelRoutingConfig\|cost_ceiling_per_million_output_tokens\|"model_routing"` in `tests` | the dump table at `test_ad1270e2e_operations_models.py:187-190`; every other hit builds one or reads one field | yes |
| v1.2: only the AD-1343 pair counts calls in `crew_*` modules as a group | Grep `crew_\*\|cognitive/crew_` in `tests`; `"crew_"\|glob\([^\n]*crew` in `tests, scripts, src` | the census helper, its two test files; the rest name single files | yes |
| v1.2: nothing in the product or the HXI reads the two events | Grep `MODEL_ROUTED\|MODEL_FALLBACK\|model_routed\|model_fallback` in `src, ui/src` | the enum, the live-event list, the router | yes: a second `MODEL_ROUTED` per call confuses no reader |
| v1.4: the cut is used once, and for show only | Grep `_ANSWERED_CHARS` and `answered\b` in the candidate's `model_router.py` | the constant, one slice; after the repair `answered` stands in the WARNING, the event and the INFO line | yes |
| v1.4: no test pins this module's imports or its new function | Grep `["']hashlib` in `tests`; `model_router` in `tests`; `_name_digest` in the module | import lists of other modules only (AD-1145, AD-1270, AD-1299, AD-1328, AD-1346, AD-1378, AD-1391); users of the router; none | yes |
| v1.4: no test of T-1 or T-2 reads the memory's size (N1) | Grep `_REPORTED_LIMIT` in `*.py` | the router, and `test_bf886_model_routing_config.py:504` | yes |
| v1.5: no other text of the two new test files can stop a gate worker this way | Grep `\\ud[89a-f]`, `surrogate`, `record_property`, `user_properties`, `print\(` in `tests/test_ad1351_*.py` of the candidate | the surrogate node only: its name and its one literal | yes, by reading; the run at `-n 2` shows it |

| Reader of the whole default dump or schema | Pins | Handled by |
|---|---|---|
| `test_ad1152_agentic_correlation.py` | a stored digest | T-5 |
| `test_ad1270e2e_operations_models.py` | `ModelRoutingConfig` field by field | T-3 |
| `test_ad1270e1_config_facade.py`, `scripts/check_config_facade.py` | field count, schema digests | T-4; the generated baseline (PK3) |
| `test_config_reference_current.py`, `scripts/gen_config_reference.py` | the reference page | generated |
| `test_ad1185_config_profiles.py`, `scripts/check_config_profiles.py` | two dumps of one process, compared with each other; no stored value (its `:99-103`) | nothing; now in G6 |
| `test_ad1270e2*_models.py`, the other files | one section each, none of them model routing | nothing |
| `test_ad1135_*`, `test_ad1258_self_knowledge.py`, `test_ad1270f_shutdown_grace.py` | before against after | nothing |

**v1.3: what can see the wrapper, its module, or a second `complete`.** Read on the v1.2 candidate, `*.py`.

| By | Run | Consumer and what it pins | Handled by |
|---|---|---|---|
| subclass of `BaseLLMClient` | Grep `class \w+\(.*(LLMClient\|OpenAICompatibleClient)`, and `BaseLLMClient` as a string in `tests, scripts` | SK8, the only list of them. Every other hit is a test's own client | T-8, M27 |
| type test of a client | Grep `isinstance\(.*LLMClient\|issubclass\(.*LLMClient\|__subclasses__`; `type\(self\.llm_client\)` | `commands_llm.py`, `runtime.py:2316, 3553, 6726`, `escalation.py:208`: the ship's client each time | nothing |
| `complete` call in a `crew_*` module | Grep `"complete"` beside `callee`, `name`, `attr`, `calls` in `tests` | the seam inventory, `:185, 191-207` | T-6, T-7, M25 |
| `complete` call elsewhere | the same | the AD-1343 report, `model_call_report`: it leaves `crew_*` out and gates nothing. The two changed call lines (U-4, U-5) are in modules it reports | nothing; G6 |
| `_complete_inner`, `_call_openai`, `_call_ollama_native` | Grep of the three names | SK8's call sets; the wrapper names none | nothing; M26 |
| `check_at` | the same census | SK7: the sinks; the wrapper has none | nothing |
| `LLMRequest(` | Grep `LLMRequest\(` as a string in `tests` | `test_ad1337_reflect_route.py:255-282`: two files only, neither changed. `test_ad727_safety_constraints.py:51`: one other file. The wrapper uses `replace`, no constructor | nothing; G8 |
| a file name that starts with `crew_` | Grep `crew_\*\|"crew_"\|cognitive/crew_` in `tests, scripts` | the seam census (its line 44) and the seam inventory; the rest name single files | T-6 |
| `agent_id` of a model request | Grep `request\.agent_id\|getattr\(request, "agent_id"` in `src/probos` | in the client: the profile, the correlation and the ticket check. The other hits are requests of another kind | sections 2.2 to 2.5; the ticket check: declared in 2.7 |
| egress and store calls | the effect and store censuses of AD-1346 | the wrapper opens nothing | nothing; G8 |
| repository scripts | Grep `LLMClient\|LLMRequest\|"complete"\|\.complete\(\|agent_id` in `scripts/check_*, phantom_*, select_tests, gen_*` | none | nothing |

## 11. License posture

No dependency is added, removed or upgraded. No third-party code, text or data is copied. `THIRD_PARTY_LICENSES` does not change.

## 12. Prior Art and Blind Spots

- **Internal:** AD-463 left per-agent routing open until a request could name its agent; AD-1324 gave it `agent_id`; AD-1327 gave the judge its own tier and the answered model; BF-886 the ceiling. All four are used, none is changed.
- **External (one search, 2026-12-27):** LiteLLM keeps fallbacks as a list per model and treats a budget fallback apart from a provider failure ([reliability](https://docs.litellm.ai/docs/proxy/reliability), [budget fallbacks](https://docs.litellm.ai/docs/proxy/budget_fallbacks)). Adopted: the same split in the recorded reason. Not adopted: a fallback list per profile; the ship's chain is that list. `reference-projects.md`: no overdue project was examined; considered, deferred.
- **Blind spots found while drafting:** one member's wrong model name would have marked a tier unreachable for the ship (2.3); a callsign key would have let a member pick her model (2.1); a builder's client passed to the reviewer (2.2); the settings route could write the map (2.6). Found by the first run: the judges' crew set does not know profiles (2.7). Found by the second run and the first review: the stop table, a second whole-dump pin, native empty replies, and two answered paths with no record (section 17). Found by the second review: a limit for show that decided identity. Found while repairing it: a digest that refuses half a surrogate pair would lose her answer (section 19). Found by the broad gate: a name that is rightly kept as it came was also shown as it came, and strict UTF-8 readers lose it (section 20).
- **Considered, later:** a price for profile models in the spend record; a stored row per loop step. Neither is needed for the issue's lines.

## 13. Acceptance criteria

- [ ] With no profile, T-1 passes before and after, unchanged.
- [ ] A member with a profile gets its model for each tier, within the ceiling and the floor, and the model that answered is recorded: live or cached, hers or the ship's, also at a tier the profile leaves out.
- [ ] An empty reply of her model, on any endpoint format, goes to the ship's chain.
- [ ] The stop table classifies the wrapper, and M25 is red. The gateway's census lists it, and M26 and M27 are red. The JSON golden of AD-1152 is unchanged.
- [ ] A reviewer on another family is `independent` by `classify_independence`; on the same model it is `same_model`. That function is unchanged.
- [ ] A reply's model name is compared whole at any length, and an event or a line shows at most 200 characters of it, always as valid UTF-8.
- [ ] T-1 and T-2 pass at `-n 0` and at `-n 2` with the gate's plugin.
- [ ] Each mutant is red; the control is not. PK1 to PK6 as stated.
- [ ] `config/system.yaml` is unchanged and no profile ships.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** SEARCH/REPLACE blocks: U-1 1, U-2 7, U-2b 2, U-3 19, U-4 2, U-5 2, U-6 1, U-7 1, T-3 1, T-4 1, T-5 1, T-6 1, T-7 1, T-8 2, U-K1 1, U-K2 1: 44, of which 42 in C1 and 2 in C2. New files 3 (U-N1, T-1, T-2). Paths 23: C0 1 (this contract); C1 18 (8 product, 8 test, 2 generated docs); C2 4 (`PROGRESS.md`, `DECISIONS.md`, the ledger pair). Nodes: 8 + 49 = 57. Mutants 33 (M25 to M27 on disk), controls 1; v1.5 runs 12 of the mutants and the control. Placeholders: the date, twice.

## 14. Pull request paragraph and ending comment

> **#1650, AD-1351 slice 1 of 2.** A crew member can now have her own model. `model_routing.crew_model_profiles` maps an agent type to a model for the fast, standard and deep tiers. Her model is asked first on that tier's endpoint. When it does not answer, the ship's models are asked in today's order. The cost ceiling and the stakes floor hold for it, and a model without a known price fits no ceiling. Each text-tier call of such a member records the model that answered, a cached reply too, and the reply cache keeps models apart. Her model's failures do not count in the tier's health. No profile ships: without one, requests, events and cache keys are unchanged. The map is set in the config file only, and the settings route refuses it. Vision tiers are not part of this. This slice covers each agent's own client and the code reviewer. Dispatched and delegated work, chain steps and the second passes of a direct message follow in slice 2. So does the crew verifier's list of crew models, which names the ship's models only until then. Set no profile before that slice is merged. Refs #1650.

Ending comment for #1650, **to post after slice 2 only**:

> AD-1351 is merged. The acceptance lines are met: with no profile, routing is unchanged (a golden test holds it); a member with a profile gets her model for each tier within the cost ceiling and the stakes floor, and the model that answered is recorded; a reviewer on another model family reads as `independent`, and on the same model it does not.
>
> **To use it:** name an agent type and its models under `model_routing.crew_model_profiles` in the config file, then restart. Example: `code_reviewer: {standard: gpt-6.1-sol}`. No model is chosen by default; that is the Captain's pick, and a Ship Trial comes before an unproven model. From the design input of 2026-12-24: tell a member before her model changes.
>
> **For the HXI lane:** show a member's model profile on her crew profile, read-only. `GET /api/config` already carries it under `model_routing.crew_model_profiles`, by agent type. An empty map means the ship's tier models. The settings route refuses to write it.
>
> **Not part of this:** elastic workers with a profile (#1335), model combinations as trial arms (#1889), vision tiers.

## 15. Review brief (GPT Diff Reviewer): properties to verify

**Round four reviews the delta from `b06dd174`** (the v1.4 candidate, tree `995473a9`): one line and one docstring sentence of `cognitive/model_router.py`, one import and one node of T-2, this contract, and the ledger pair if it moved. Three properties:

- **A.** Every shown form of a reply's model name (the event's `answered_model`, the WARNING, the INFO line) encodes as UTF-8 and is at most 200 characters, live or cached, hers or the ship's.
- **B.** The comparison, the digest in the repeat key and `LLMResponse.answered_model`, also in the cache entry, are what they were in v1.4: they use the whole name as it came.
- **C.** A name without half a surrogate pair is shown exactly as in v1.4.

The whole slice's properties, 1 to 17, stand for reference; only 17 has new words.

1. With an empty map, each request, routing event, cache key and health count is what it was on the base, and an agent holds the ship's client object itself.
2. With a profile, her model is sent only at the first tier the floor admits, only when the ceiling admits it, and at most as one attempt (with the retries any attempt has) before the ship's chain.
3. An exact-tier request asks no other tier. A vision or verifier request asks no profile model.
4. Her attempt changes no per-tier failure or success count. An empty answer of hers does not count toward the breaker while it is not open.
5. A cached reply is given only to a request with the same tier, text and profile model, and names the model that answered.
6. Each answered text-tier call of a member with a profile gives one report and one INFO line, on all three return paths: a live answer, a cached reply when the rate limit refuses, a cached reply when every attempt failed. It names the model sent and the name in the reply, tells hers from the ship's, and says if the reply is cached. A call nobody answered gives none.
7. A wrapper of one member never serves another: `crew_client` starts from the ship's client each time, also in a review. A delegation is the stated exception until slice 2.
8. A profile model is in no registry and is never a candidate for another member.
9. Nothing but the config file writes the map. The route's refusal covers an empty map too.
10. Section 2.7 states the accepted costs and the judges' crew set, which slice 2 extends. Report them only if the code does more or less than it says.
11. `ModelRouter`'s own events, log lines and repeat rule are what they were on the base. The profiles use the router's ceiling and sink, and a repeat memory of their own.
12. A tier her profile leaves out: no attempt of hers, the ship's own cache key, a `MODEL_ROUTED` report, no WARNING.
13. An empty reply of her model ends her attempt and starts the ship's chain, for both endpoint formats. An empty native reply of the ship's model is an answer, as on the base, with and without a profile.
14. The wrapper's `complete` makes one model call and awaits nothing else, so a caller's stop question keeps its place. The census still sees every caller, and the new row class excuses no other function.
15. With the new key popped at its default, the default configuration's digest is the stored one; the stored golden did not change.
16. Every model call through the wrapper passes the gateway's first statement. The wrapper has no transport and calls none of the gateway's internals, and the list of model clients in `src` names it.
17. The name in a reply is compared with the name sent at full length, and the repeat memory tells any two different names apart without holding their text. The limit of 200 characters changes only what the event, the INFO line and the WARNING show, and every shown form is valid UTF-8, so the event's data passes the HXI stream's check whole. No name a reply can carry makes the report raise.

## 16. Revision 1 (v1.1, 2026-12-27)

From the first run of v1 (sha256 `91587d610af84e1c`) on `cbe8c6679`; the orchestrator ran it, I read the results.

| # | What the run showed | What changed |
|---|---|---|
| 1 | The architecture check failed: `ModelRouter` had 17 direct methods, the limit is 15 | The profile logic is a class of its own, `CrewModelProfiles` (2.1). U-2, U-2b, U-3, U-N1, M12, PK4. `report_crew_call`, `crew_decision` and `has_crew_models` are now `profiles.report_answer`, `.decide` and `.has_profile`. The router's two event methods share one body with it |
| 2 | One T-2 test passed `agent_id` twice to a helper | The test builds its request itself |
| 3 | The scan for `crew_models` found three files that use the word for the judges' crew set | The setting is `crew_model_profiles` everywhere. The judges' set gets a ruling: slice 2, first commit (2.7, 3.1) |
| 4 | A second existing test pins the number of config fields | T-4 |
| 5 | PK3 read too narrow | Restated as measured |

One log line differs from v1: when the ship's model answers in place of hers, the WARNING starts with `AD-1351`, comes once per tier, model and reason, and is not repeated at DEBUG. The INFO line of each call still says so. No test pins the old line.

## 17. Revision 2 (v1.2, 2026-12-27)

From the run of v1.1 (sha256 `bbcdbc646aad9e27`) on `919f5528d` and the first review; the orchestrator ran both and repeated each probe. I read the code and the results.

| # | Finding | Decision | What changed |
|---|---|---|---|
| Scanner | The stop table does not list the wrapper's `complete` | A row of a new class, `forward:`, with a check of its claim (2.2) | T-6, T-7, M25, G6 |
| R1 | The new field moves a stored digest of the default configuration | Pop it with its default asserted, as that test's own rule says | T-5, G6, section 10's table |
| R2 | An empty native reply of her model ended the call | It is no answer; the ship's chain runs. No second try on a native endpoint. The ship's own attempts keep their rule (2.3) | U-3 (one new block), M18, M19, one node each in T-1 and T-2 |
| R3 | Both cache returns reported nothing | The rule of 2.5 stays; the code meets it. The report says `cached` | U-2 (`report_cached`), U-3 (two blocks grew), M20 to M22, 4 nodes |
| R4 | A tier her profile leaves out was not reported | The same rule. `decide` gives a decision without a model in place of None; the kind is `MODEL_ROUTED`, with no WARNING | U-2, M23, M24, 1 node |

The rule of 2.5 is narrowed in words only: it now says text tiers, which is all that v1.1 or this version reports. The new event key `cached` stands in every report. `report_answer` keeps its arguments and gains `cached` with a default.

## 18. Revision 3 (v1.3, 2026-12-27)

From the run of v1.2 (sha256 `da15dc7eab8fb048`) on `919f5528d`; the orchestrator ran it, I read the code and the results. All of v1.2 held but one node.

| Finding | Decision | What changed |
|---|---|---|
| SK8 of AD-1346 lists the classes on `BaseLLMClient` in `src`, and the wrapper is a third | SK8 lists it with the reason; the wrapper keeps its base (2.2) | T-8, M26, M27, G6, the hard-stop list, property 16, one sentence in U-K2 |
| The search for other readers found one effect that v1.2 did not state: the shadow ticket check compares her id | Declared; it blocks nothing, and slice 2 ends the one case that differs | 2.7, section 10's last table |
| Two runs in a row each found one repository-wide test that no group held | One search over all of them before the gate | G8 |

U-1 to U-7, U-N1 and T-1 to T-7 are byte for byte those of v1.2.

## 19. Revision 4 (v1.4, 2026-12-27)

From the run of v1.3 (sha256 `7ce30614286380f5`) on `627fc77d7` and the second review, of the whole candidate; the orchestrator ran both and repeated the two probes. I read the code and the report. All of v1.3 held but one finding.

| Finding | Decision | What changed |
|---|---|---|
| F1 (P2, with a profile and long model ids): the reply's name was cut to 200 characters before it was compared and remembered. A false WARNING, a missing one, and two names taken for one | Repaired: compare the whole name, remember its digest, cut only what is shown (2.5) | U-2, its second block (one import) and its sixth (`_name_digest`, `report_answer`); T-2, 4 nodes; M28 to M32; N1 has a new text; PK6; property 17 |
| F2: `counselor.py:918` reads `response.text` | Not this slice, as section 3 says; it stays in the follow-up | nothing |

**What another component can see.** The repair changes no public signature, no return shape, no event key, no setting and no stored field, and no test that another component reads. The event's `answered_model` keeps its limit of 200 characters and its meaning. What changes is when the mismatch WARNING comes, for names longer than 200 characters only. So the next review can be of the delta.

**The same bytes as v1.3:** U-1, U-2b, U-3, U-N1, U-4 to U-7, U-K1, U-K2, T-1 and T-3 to T-8, and in U-2 the other five blocks. On the rebuilt candidate only `cognitive/model_router.py`, T-2 and this contract differ from the reviewed tree. The ledger pair may differ if its generator reads this contract.

## 20. Revision 5 (v1.5, 2026-12-27)

From the run of v1.4 (sha256 `7cbd9f5a6a376326`) on `627fc77d7` and its broad gate; the orchestrator ran both. I read the output and the code. v1.4 had passed the third review round; the gate found one thing.

**Gate finding G1** (a finding, not the group G1 of section 7). The gate stopped at about 55% with an `INTERNALERROR`, after 35,965 passed and no test failed. The surrogate node passes, but its captured WARNING held the reply's name with half a surrogate pair. A gate worker cannot send such text: `UnicodeEncodeError`, then `execnet.gateway_base.DumpError: strings must be utf-8 encodable`. T-2 alone at `-n 2` stops the same way in seconds. At `-n 0` it passes, which is why no earlier run showed it.

It is a fault of the product, not of the test: the same text is lost in the vessel. Where the name goes, by reading (the two rows marked * were also executed on their function, section 9):

| Reader of the name | With half a surrogate pair, v1.4 | v1.5 |
|---|---|---|
| comparison (`normalise_model_id`), repeat key (`_name_digest`) | holds | unchanged |
| the WARNING and the INFO line in the vessel's log file * | the line is lost | the line is written, with the escape |
| the event to the HXI's stream * | the event is dropped, with a WARNING each time | it passes whole, with the escape |
| the event over NATS | `json.dumps` escapes it; the reader gets the raw name back, and the stream drops it there | it arrives as shown |
| `LLMResponse.answered_model`, the cache entry | hold it as it came, on purpose (AD-1327) | unchanged |
| judge and optimizer records | store an empty name instead (`crew_verdict.py`) | unchanged |
| the journal's `model` column | SQLite cannot bind it; the row is lost at DEBUG (`journal.py:561-583`) | unchanged: follow-up |
| the results of the four chain steps (`sub_tasks/`) | not traced | unchanged: follow-up |

**Decision** (the round-three brake, recorded on #1650; `Design: holds`): continue, with a delta review as round four. One expression where the shown name is made.

| Rank | Option | Verdict |
|---|---|---|
| **1** | Escape at the one binding that the event and both lines read, then cut | **chosen**: one line serves all three, and 200 stays the limit of what is shown |
| 2 | Escape in the two log calls only | the gate would pass, and the event would still be dropped |
| 3 | Escape where the reply is read | changes `LLMResponse.answered_model`, which readers get as it came (AD-1327), and the comparison with it |
| 4 | Change the test only | hides a loss that the vessel has too |

**What changed.** U-2, its sixth block: one line and one docstring sentence of `report_answer`. T-2: one import and the surrogate node. M30 has a new text, M33 is new. The step with two workers (section 6). Property 17, the "Shown" rule of 2.5, the counts of sections 5 to 7 and 13, the brief of round four (section 15).

**What another component can see.** This changes no public signature, no return shape, no event key, no setting and no stored field. The event's `answered_model` keeps its bound of 200 characters and its meaning; its text for half a surrogate pair is now the escape.

**The same bytes as v1.4:** every other block: U-1, U-2b, U-3, U-N1, U-4 to U-7, U-K1, U-K2, T-1 and T-3 to T-8, and in U-2 the other six. Nothing else of v1.4 changes.

**Follow-up records, not this slice:**

- The journal's `model` column loses the row of a reply that names half a surrogate pair. P2, injected-only: it needs a malformed reply of a provider. Older than this slice, and it affects members without a profile too.
- The four chain-step handlers put the same name in their results' `model` field. Where it goes from there is untraced.
