# BF-1062 slice 4: the skill loaders take the agent's department from the ontology and its rank from live trust (#2150)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2150 (OPEN). Severity **P2**, decided in #2150 comment 7690625440: slice 2's finding F1 joined #2150 as a later slice. The design note recorded there is: department from the ontology and rank from live trust where the loaders read them, neither stored on the agent, the Yeoman's class attribute covered, and the slice's own live check.
**Base read:** scratch `b85590403` = main `aa64f7df` + BF-1061's three commits (#2146) + the emits of slices 1, 2 and 3. Every anchor below is against that tree. Slice 3b (`prompts/bf-1062-s3b-chain-step-compositions-agent-overlay.md`) edits `analyze.py`, `compose.py` and the doc's lines 196-198. This slice edits none of those, and the doc's lines 187-189 only, so **3b and 4 can be built in either order**.
**Number:** none allocated (a slice of BF-1062). `prompts/bf-1062-s4*`, `tests/test_bf1062_s4*`, `read_skill_standing`, `read_runtime_skill_standing` (Revision 5), `_skill_standing` and `_StandingRuntime` did not exist before this file (section 11).
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14 (Revision 5: the gate's G1)
**Status:** ready to build after slice 3. **Estimated tests:** 19 new functions, 21 collected cases (Revision 5), in `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py`. Two existing test helpers change: slice 2's `_crew` and the `/skill loaded` test's runtime.
**Files changed:** `src/probos/cognitive/skill_catalog.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/experience/commands/commands_skill.py`, `docs/development/capability-affordance-layer.md` (lines 187-189), `tests/test_bf1062_s2_skill_paths_agent_overlay.py` (helpers only), `tests/test_skill_loaded_command.py` (helper only), the new test file.

## 1. Problem

No `src` code sets `rank` on an agent. Only `YeomanAgent` sets `department` (`yeoman.py:135`, `"Bridge"`, a class attribute; S2 revision). Yet the agent-side skill readers read both from attributes, so on the vessel they filter by nothing, or by a different source than the reader beside them. Each reader that takes department or rank, as read here:

| # | Reader | Department today | Rank today | Decision |
|---|---|---|---|---|
| R1 | augmentation loader `_load_augmentation_skills` (`cognitive_agent.py:8648-8655`) | `getattr(self, 'department')`: `None` live (the Yeoman: `"Bridge"`) | `getattr(self, 'rank')`: `None` live | **in**: resolution |
| R2 | trigger load and the "missed skills" lookup in `_execute_chain_with_intent_routing` (`:6659-6666`, reused at `:6734-6737`) | same attribute | same | **in**: the chain's one resolution |
| R3 | ANALYZE trigger list (`:6556-6568`) | `observation["_department"]`: the attribute, else the static map `get_department(agent_type)`, else `"unassigned"` (`:6451-6455`) | `observation["_agent_rank"]`: the attribute (`:6492`) | **in**: the chain's one resolution |
| R4 | `observation["_agent_rank"]` (`:6317` in `_execute_sub_task_chain`, `:6492` in the routed chain). Read only by R3 and by the six chain-step compositions (`analyze.py:68,250,479`, `compose.py:79,206,249` → `get_step_instructions` → `compose_instructions` → `get_descriptions`) | n/a | attribute: `None` live, or a `Rank` enum, which `list_entries` cannot read (`_RANK_ORDER.get(<enum>, 0)` = ensign, `skill_catalog.py:384-389`) | **in**: the live rank as a string |
| R5 | the three one-shot compositions (`:4202-4210`, `:4225-4233`, `:4498-4506`) | none passed: `compose_instructions` uses the static map (`standing_orders.py:484`) | `agent_rank=getattr(self, "rank", None)` | **in for rank** (the live rank); department stays (D6) |
| R6 | `/skill loaded` (`commands_skill.py:78-84`), the Captain's view of R1 | agent attribute | agent attribute | **in**: it must show what R1 uses |
| R7 | `use_skill` (`use_skill_tool.py:113-114`) | `ctx["department"]`, set by agentic dispatch from `resolve_agentic_identity` (`agentic_dispatch.py:556-560`: ontology, then the static map) through `_resolve_agentic_identity` (`:576-603`, called at `:3057`) | `ctx["rank"]`: `Rank.from_trust(trust.get_score(id)).value` (`:564-568`) | **out**: already resolved |
| R8 | proactive context (`proactive.py:2742-2757`) | `rt.ontology.get_agent_department(agent.agent_type)` | `Rank.from_trust(rt.trust_network.get_score(agent.id)).value` | **out**: already resolved |
| R9 | onboarding intent subscriptions (`agent_onboarding.py:225-237`) | ontology | live trust at wire time | **out**: already resolved (F-S4-7) |
| R10 | Personnel capability panel (`routers/agents.py:1221-1239`, `:1294-1296`) | ontology | live trust | **out**: already resolved. It is this slice's reference resolution and the live check's data source |
| R11 | Service Record, ACM block 7 (`acm.py:466-473`, `:532-547`) | crew profile store | crew profile store (`crew_profile.rank`; no `src` code assigns it, section 11) | **out** (D7, F-S4-3) |
| R12 | `compose_instructions` department (`standing_orders.py:484`, `_AGENT_DEPARTMENTS` `:40-75`) | static map | from its callers (R4, R5) | **out for department** (D6, F-S4-2) |
| R13 | `SkillBridge.get_unified_profile` (`skill_bridge.py:84-117`) | argument | argument | **out**: no `src` caller (S3 F3) |

The consequence today: R1 and R2 offer every matching skill to every crew member except the Yeoman. R3 filters by the static map or by `"unassigned"`, so for a type missing from the map it advertises only `*` skills. R3 and R2, two halves of one routed turn, can therefore disagree (S2 F1). R4 and R5 filter by no rank.

## 2. Solution

Add one function in the catalog module, `skill_catalog.read_skill_standing(*, ontology, trust_network, agent_type, agent_id) -> (department | None, rank | None)`. It makes the same two reads as the capability panel, the proactive context and onboarding: `ontology.get_agent_department(agent_type)` and `Rank.from_trust(trust_network.get_score(agent_id)).value`. Each half is validated on its own, and a missing or failing half is `None`.

Beside it, `skill_catalog.read_runtime_skill_standing(runtime, *, agent_type, agent_id)` reads the two services off a runtime (`runtime.ontology`, `runtime.trust_network`, as BF-263's rank reads do at `:3533`, `:6243-6246`, `:11990`), each attribute read in its own `try` (Revision 5: a runtime property that raises, BF-924 finding 4, makes that service `None` and leaves the other half), and hands them to `read_skill_standing`. `cognitive_agent.py` gets a module-level `_skill_standing(agent)` that calls it with the agent's runtime.

- R1 calls it once per load.
- The routed chain calls it once and gives the answer to R3, R2 and R4.
- `_execute_sub_task_chain` takes its rank when it runs an independent chain. When it runs the routed chain's phase 2 (a seeded call), it keeps the routed chain's reading (D4).
- The three compositions take its rank.
- `/skill loaded` calls `read_runtime_skill_standing` with its runtime.

Nothing is stored on the agent, so each turn reads the current trust (an independent call reads afresh; the steps of one routed chain share one reading): a promotion counts from the next turn.

**Heavier designs rejected (one line each):**
- A `CognitiveAgent` method: the existing loader tests bind single methods to `MagicMock(spec=CognitiveAgent)` (`tests/test_ad626_skill_activation.py:279-287,471-477,498-504,519-525`). On such a mock a new method returns a `MagicMock`, unpacking it raises, and four test files would need edits. A module function reads `_runtime` with `getattr`, and a spec mock has none.
- Changing `observation["_department"]` to the ontology: it also feeds `evaluate.py:411`, `reflect.py:503`, `analyze.py:602` and `compose.py:672` (prompt text), not skill filters. That is outside this decision.
- Passing a department to `compose_instructions`: it also picks the department standing orders file there (F-S4-2).
- Converging the three existing copies (R8, R9, R10) on the new function now: three more files and no behaviour change (F-S4-1).
- Falling back to the static map when the ontology is absent: the ontology is wired on the vessel (`runtime.py:3570`). For an agent without one, the loaders filtered by nothing before this slice, and the rule here is that a missing service means no filter, never a narrowing.

## 3. Decisions

**D1. Source and reach.** Department comes from the ontology (`VesselOntologyService.get_agent_department`, `ontology/service.py:159`; `departments.py:65-73`: assignment, then post, then `department_id`). The static map calls itself the legacy fallback ("Ontology equivalent: VesselOntologyService.get_agent_department()", `standing_orders.py:37-39`). Rank comes from live trust (`TrustNetwork.get_score`, `consensus/trust.py:1017-1022`; `Rank.from_trust`, `crew_profile.py:43-52`: 0.85 senior_officer, 0.7 commander, 0.5 lieutenant, `config.py:219-221`). The agent reaches both through its runtime (`self._runtime`, `cognitive_agent.py:1469`); the runtime holds `trust_network` (`runtime.py:778`) and `ontology` (`runtime.py:1264,3570`). Each service's attribute read sits inside its own half's guard (`read_runtime_skill_standing`, Revision 5): a runtime whose `ontology` or `trust_network` property raises loses that half only, and no caller fails on it (`decide` must survive an unreadable `trust_network`, BF-924 finding 4, `tests/test_bf924_compilation_trust.py:308-320`). These are the vessel's authorities: the ontology assigns posts, and trust is what promotion reads (BF-263, `:3509-3537`).

**D2. Missing or malformed means no filter, never a refusal.** Each half is decided on its own:
- Department is `None` when the ontology is missing, its attribute read raises, its read raises, or it answers anything but a non-empty `str`.
- Rank is `None` when the trust network is missing, its attribute read raises, its read raises, or it answers anything but `int` or `float` (`bool` excluded; a `MagicMock` excluded).

`None` is "no filter on that half" in `list_entries` (`skill_catalog.py:378,384`), which is what R1 and R2 did on the vessel before this slice. For R3 it is a widening from the static map, never a narrowing. A failed read is logged at debug, as the panel's resolution is (`routers/agents.py:1230-1238`). This is Tier 2, and debug suffices because the degraded answer is the pre-slice behaviour, and the Captain's switch still applies on top (S1-S3).

**D3. One function, in the catalog module.** `read_skill_standing` lives in `skill_catalog.py` (with its runtime reader `read_runtime_skill_standing`, Revision 5, the one place the two attributes are read for skills), the module that owns the filter vocabulary (`_RANK_ORDER`, `:30-35`). Both the agent (`cognitive/`) and `/skill loaded` (`experience/`, which already imports `skill_catalog`, `commands_skill.py:304`) can import it. It needs no new cross-layer import: `probos.crew_profile` is imported lazily, as `cognitive_agent.py:3520`, `proactive.py:2748` and `agent_onboarding.py:231` already do, and `skill_catalog` imports nothing from `cognitive_agent` (its imports: `skill_catalog.py:9-22`). It is a plain function, not a method, so it is closed to edits and open to new callers (Open/Closed), and it reads no attribute of the agent.

**D4. One resolution per routed turn.** `_execute_chain_with_intent_routing` resolves once (where it sets `_agent_rank`) and hands the same pair to R3, R2 and the context's `_agent_rank`. Its phase 2 is a seeded call, `self._execute_sub_task_chain(execute_chain, observation, seed_results=triage_results)` (`:6702-6704`), and it does not resolve again. A seeded call keeps the `_agent_rank` already in the context, `None` included (P-AGT-5). So three things come from one answer even if trust moves mid-chain (the chain awaits between them): the list ANALYZE is shown, the skills the trigger load injects and the skill list COMPOSE renders. (Round 1 F1 measured the alternative: with phase 2 reading again, ANALYZE saw `ensign` and COMPOSE `commander`, and COMPOSE listed `cmd-note`.)

An unseeded call is an independent chain and resolves afresh. There are two (`:3967`, `:6620`; section 11):
- the non-routed decide path;
- the routed chain's no-decision fallback, which discards the triage and runs the full chain again. There, the augmentation load at `:6616` and the chain's own read run in one synchronous stretch, with no `await` between `:6616` and the read, so they agree.

**Form chosen for the seeded call, and the options weighed:**
- **Chosen: a seeded call does not read.** BF-1016 defines seeds as results of an earlier execution on this observation (`:6271-6273`). The one production producer is the routed chain (`:6702`, the only seeded call, section 11), and it sets `_agent_rank` before its triage runs. So a seeded call always finds the reading its seeds were triaged under. The change adds no parameter and no key, only one branch. The `seeds` tuple moves above the rank line, so the caller's sequence is still read once (BF-1016's rule, `:6330-6332`).
- Rejected: an explicit snapshot keyword (`agent_rank=`, with a sentinel to tell "not given" from `None`). It is a second parameter carrying what the context already holds. If it were also passed at the fallback, COMPOSE's rank would split from the fresh augmentation load beside it (`:6616`).
- Rejected: a marker key in the observation. The dict is used again across turns (the BF-934 note, `:6444`) and reaches every handler, so a marker outlives its turn unless every writer clears it.

**D5. What a turn pays.** One resolution is one `get_agent_department` (two in-memory dict reads, `departments.py:65-73`) and one `get_score` (one in-memory dict read through `_canonical_key`, `trust.py:1017-1022`): no I/O and no `await`. Neither owner caches, and neither needs to. The count:
- one per augmentation load;
- one per routed turn, covering its triage, its trigger load and its phase 2 (the seeded continuation reads no second time, D4);
- one in `_execute_sub_task_chain` per independent (unseeded) chain: the non-routed decide path, and the routed chain's no-decision fallback;
- one per one-shot composition (`_decide_via_llm` takes one of three branches).

**D6. Department at the compositions stays the static map.** `compose_instructions` resolves its own department (`standing_orders.py:484`) and uses it for the skill list and for the department standing orders. Passing the ontology's answer would change which department orders a crew member reads, which is a different decision. On the vessel the two sources agree for every assigned type except `architect` (static map `science`, `standing_orders.py:52`; ontology `bridge`, `organization.yaml:35-37,379-380`). With the shipped catalog (every skill `*`, section 5b) that has no effect on skills. Recorded as F-S4-2.

**D7. The Service Record is out.** ACM block 7 filters by the department and rank of the crew profile store, the same record block 2 shows as the agent's rank (`acm.py:466-473`). Its list is consistent with the rank it displays. Whether the record should show the live rank is a display decision: F-S4-3.

**D8. The Yeoman's class attribute: kept, and no longer read by any skill reader.** After this slice no skill reader reads `self.department` (T-X1 asserts it for R1-R5). The Yeoman then resolves through the ontology like everyone else, to `bridge` (`organization.yaml:76-78,387-388`). It is kept for three reasons:
- its own comment calls it documentation ("ontology is the source of truth", `yeoman.py:135`);
- non-skill readers still read it: workforce resources (`runtime.py:4474,4490`) and records search (`proactive.py:2975,3028,3060`);
- `tests/test_yeoman_agent.py:121` pins it.

Changing its case to `bridge` would move those readers, which is out of scope (F-S4-6). The effect on skills: today the Yeoman's `"Bridge"` matches no skill whose department is `bridge`; after this slice such skills reach it.

**D9. Severity P2, inside the envelope.** It makes an existing filter work as written. No control is weakened: a missing service answers as before, and the Captain's switch still applies on top. The live check (5b) shows the effect before the merge.

## 4. Consumers

| Consumer | Effect |
|---|---|
| R1, R2, R3 | filter by the ontology department and the live rank |
| R4 → the six chain-step compositions | their skill list filters by the live rank (a `str`, which `list_entries` reads) |
| R5 | the one-shot skill list filters by the live rank |
| R6 `/skill loaded` | its header and list show the department and rank R1 uses |
| `tests/test_bf1062_s2_skill_paths_agent_overlay.py` | `_crew` gives the agent a runtime holding a stand-in ontology (science) and trust network (an ensign's score) in place of the two attributes; the same expected values hold |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` | unchanged; its trigger-list tests use `s2._crew`, and R3 now reads the same science ensign through the runtime |
| `tests/test_skill_loaded_command.py` | the runtime helper gives the command an ontology and a trust network; its assertions are unchanged |
| `tests/test_ad626_skill_activation.py` (spec mocks), `tests/test_cognitive_skill_596b.py`, `tests/test_ad728d_self_image_awareness_skill.py` (`_FakeRuntime` without the two services), `tests/test_ad1347_s4_chain_lookup.py` (`runtime=None`), `tests/test_ad643a_intent_routing.py`, `tests/test_ad634_notebook_quality.py`, `tests/test_trigger_learning.py` | either no runtime, a runtime without the two services, or `MagicMock` services, so D2 gives `(None, None)`, as their attributes gave before. Their skills default to `*`/ensign (`test_ad626:31-32`), so their expected values do not move (section 11) |
| `tests/test_bf186_compose_standing_orders.py`, `test_ad644_*`, `test_ad645_*`, `test_ad646*`, `test_bf187_*`, `test_bf189_*`, `test_bf907_*`, `test_ad1258_*`, `test_ad1260_*` | build chain contexts by hand with `"_agent_rank"` and never call `_execute_*_chain`, so they are unaffected |
| `tests/test_bf924_compilation_trust.py` (Revision 5) | needs `decide` to survive a runtime whose `trust_network` property raises (BF-924 finding 4, `:254-265`, `:308-320`). `decide` reaches `_decide_via_llm`, whose task composition reads the standing; `read_runtime_skill_standing` reads the attribute inside its own `try`, so the read degrades to no rank filter and the test's Level 2 hold and warning are unchanged. Added to the focused command |
| `tests/test_bf1016_one_decision_per_think.py` | drives the routed chain and `_execute_sub_task_chain` directly, seeded (`:358`, a fresh observation with no `_agent_rank`: it stays absent there, and handlers read it with `.get`, so `None`). No line of it names a rank (section 11). Its "seeds read once at the call" test (`:348-366`) still holds: the tuple is taken before the chain runs, only earlier (P-AGT-5). Added to the focused command (Revision 2) |

## 5. Tests

New file `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py`.
- **Rig:** slice 2's. AD-983b's `_api_runtime` provides a real DB-less `SkillGrantStore` and a real `CognitiveSkillCatalog` over `SKILL.md` files written here, now with a min-rank, and the switch goes through the real route.
- **Agent:** a real `CognitiveAgent` of type `science_officer` (not in the static map). Its `_runtime` is `s2._StandingRuntime(ontology, trust_network)`, the two services the loaders read, as the loaders see them. Neither `department` nor `rank` is set, except in the tests that set them to contradict the services.
- **Skills:**
  - augmentation, intent `proactive_think`: `all-aug` (`*`, ensign), `sci-aug` (science), `eng-aug` (engineering), `cmd-aug` (`*`, commander);
  - augmentation, trigger `notebook`: `all-note`, `sci-note`, `eng-note`, `cmd-note`, in the same pattern.
- **Scores:** ensign 0.3, commander 0.75.

| # | Test | Red at base (with this contract's test edits, base `src`)? Fails with |
|---|---|---|
| T-F1 | `test_the_resolution_reads_the_ontology_and_live_trust` | red: `ImportError: cannot import name 'read_skill_standing'` (imported inside the test, so the file collects) |
| T-F2 | `test_a_missing_failing_or_malformed_service_means_no_filter` | red: same `ImportError` |
| T-A1 | `test_augmentation_offers_only_the_department_and_live_rank_defaults` | red: `AssertionError`, `['all-aug', 'cmd-aug', 'eng-aug', 'sci-aug'] == ['all-aug', 'sci-aug']` |
| T-A2 | `test_augmentation_promotion_counts_from_the_next_call` | red: the same, at the first assert |
| T-A3 | `test_augmentation_reads_neither_agent_attribute` | red: `['all-aug', 'cmd-aug', 'eng-aug'] == ['all-aug', 'sci-aug']` (the base reads `engineering`/senior) |
| T-A4 | `test_augmentation_with_one_service_filters_by_that_half_only` | red: `['all-aug', 'cmd-aug', 'eng-aug', 'sci-aug'] == ['all-aug', 'cmd-aug', 'sci-aug']` |
| T-SW | `test_the_switch_applies_after_the_live_defaults` | red: `['all-aug', 'cmd-aug', 'eng-aug'] == ['all-aug', 'cmd-aug']` |
| T-N1 | `test_without_an_ontology_or_trust_network_the_loader_answers_as_today` | **green** by construction: no runtime, `MagicMock` services and failing services all give every matching skill, as before |
| T-C1 | `test_the_routed_chain_reads_once_for_its_three_readers` | red: `{'notebook': ['all-note', 'cmd-note']} == {'notebook': ['all-note', 'sci-note']}` (the base's trigger list filters to `"unassigned"`) |
| T-C2 | `test_a_promotion_moves_the_chain_on_its_next_run` | red: `AssertionError` on the first tuple (`({'notebook': ['all-note', 'cmd-note']}, [all four], None) == ...`) |
| T-C3 | `test_the_chain_reads_neither_agent_attribute` | red: `({'notebook': ['all-note', 'cmd-note', 'eng-note']}, ...) == ({'notebook': ['all-note', 'sci-note']}, ...)` |
| T-C4 | `test_without_services_the_list_advertises_what_the_load_loads` | red: `{'notebook': ['all-note', 'cmd-note']} == {'notebook': ['all-note', 'cmd-note', 'eng-note', 'sci-note']}` |
| T-C5 | `test_phase_two_composes_on_the_routed_chain_s_one_reading` (Revision 2) | red: `AssertionError`, `(None, None) == ('ensign', 'ensign')` (the base's routed chain and phase 2 both read the attribute) |
| T-X1 | `test_every_skill_reader_of_the_agent_takes_the_resolution` | red: `AssertionError`, `Counter() == Counter({'_decide_via_llm': 3, ...})` |
| T-G1a | `test_an_unreadable_ontology_leaves_the_rank_filtering` (Revision 5) | red: `['all-aug', 'cmd-aug', 'eng-aug', 'sci-aug'] == ['all-aug', 'eng-aug', 'sci-aug']` (the base reads the absent attributes). Red at the v8 head too: `RuntimeError: ontology unavailable` |
| T-G1b | `test_an_unreadable_trust_network_leaves_the_department_filtering` (Revision 5) | red: `['all-aug', 'cmd-aug', 'eng-aug', 'sci-aug'] == ['all-aug', 'cmd-aug', 'sci-aug']`. v8 head: `RuntimeError: trust network unavailable` |
| T-G1c | `test_skill_loaded_finishes_and_filters_by_the_readable_half[ontology]`, `[trust_network]` (Revision 5) | red, both: `AssertionError` on the first header token (`rank=ensign`, resp. `department=science`; the base prints `?` for both). v8 head: `RuntimeError` from the command |
| T-G1d | `test_decide_runs_when_a_service_cannot_be_read[ontology]`, `[trust_network]` (Revision 5) | **green** at the base, both (its skill readers read no service; premise below). v8 head: red, both, `RuntimeError` from `_load_augmentation_skills` inside `_decide_via_llm` |
| T-G1e | `test_the_runtime_reader_reads_each_service_in_its_own_guard` (Revision 5) | red: `ImportError: cannot import name 'read_runtime_skill_standing'` (imported inside the test). v8 head: the same |

**Red-first expectation (the new file):** 19 functions, 21 cases: **18 red** (3 `ImportError`: T-F1, T-F2, T-G1e; 15 `AssertionError` as named), **3 green** (T-N1, T-G1d's two cases). Against the v8 head (the contract before Revision 5) the 7 new cases fail and the 14 earlier ones pass. A red elsewhere, an error in the rig, or a different count is a finding to report, not something to adjust.

**Premises of the Revision 5 tests (read, not run; measure first):**
- **Rig.** Each takes the file's own rig (`_rig`, `_officer`: a real `CognitiveAgent` holding the real catalog) and swaps its runtime for `_OneUnreadable(<attribute>)`, a local class whose two services are properties, one of which raises `RuntimeError` (BF-924's `_RuntimeWithUnreadableTrustNetwork` shape, `tests/test_bf924_compilation_trust.py:254-265`, not imported). A property that raises a non-`AttributeError` defeats `getattr(..., None)` and `hasattr`, which is the defect.
- **T-G1a/b.** `_load_augmentation_skills` reads the catalog first, then the standing (`cognitive_agent.py:8642-8650`); the trust half is ensign (0.3), so `cmd-aug` (commander) drops; the department half is science, so `eng-aug` drops. Red at the base because the base reads the absent attributes and filters by nothing.
- **T-G1c.** `cmd_skill` dispatches to `_skill_loaded` with no `try` (`commands_skill.py:17-28`), so a raise there reaches the test. `_CommandRuntime` adds the real catalog and a registry returning the agent under `sci-1`. The header is a `Table` title that may wrap, but only at spaces, so the single tokens asserted (`department=science,`, `rank=?,`) stay whole.
- **T-G1d (the cheap form of the `decide` check).** `decide` with a `MockLLMClient` set on the agent and a plain task intent (`bf1062_s4_task`): `_check_procedural_memory` returns early (no `procedure_store`, `:1869,1881-1883`); `_should_activate_chain` is false (no executor, intent not chain-eligible, `:5930`, `:411-413`); `_decide_via_llm` loads augmentation (`:4120-4123`), builds the generic user message (`:11819-11829`, no service read), takes the task composition (`:4498-4506`, which reads the standing) and calls the model. `_refresh_qualification_standing` reads the ontology inside its own `try` (`:1821-1837`). The only other unguarded `ontology` read found on the agent, `_build_crew_complement` (`:10516`), is reached only through `_build_temporal_context` on the DM, Ward Room and proactive branches (`:10983, :11311, :11553`), not the generic one. So both cases are green at the base, and `llm.call_count >= 1` proves the call passed every skill reader of the path. **If a case is red at the base,** another read of that service on the `decide` path is unguarded, outside this slice: report it, drop that case to T-G1a/b plus T-X1, and do not widen the slice. The BF-924 test stays the end-to-end check for `trust_network` on `decide` through its store rig.

**Expected side reds with this contract's test edits on the base `src`** (the helpers no longer carry the attributes the base reads; all go green with section 6's `src`):
- 8 tests in `test_bf1062_s2_*`: the augmentation and trigger tests at `:182, :192, :203, :218, :235, :245, :256, :269` (`eng-*` enters with no filter);
- 5 trigger-list tests in `test_bf1062_s3_*` (T-T1..T5: the base filters to `"unassigned"`);
- 1 in `test_skill_loaded_command.py` (`department=?` in the header).

**What the tests prove and do not prove.** They prove these things, through real loaders and a real catalog:
- R1, R2 and R3 filter by the ontology department and the live rank, and ignore the attributes;
- a promotion counts from the next turn with no restart (T-A2: the next augmentation load; T-C2: the next run of the routed chain);
- one service alone filters by its half only;
- a missing or broken service answers as before (R1), and R3 then advertises exactly what R2 loads;
- the switch still applies after the defaults;
- R4 carries the live rank as a string;
- the routed chain's phase 2 keeps the turn's one reading. T-C5 runs a communication triage through the real routed chain into phase 2 and moves trust inside ANALYZE. COMPOSE then renders its skill list with the real Ward Room builder (`compose.py:71-89` -> `get_step_instructions` -> `compose_instructions` -> `get_descriptions`, `standing_orders.py:531-555`), and that list stays on ANALYZE's rank. The next turn shows that the move took effect;
- R5 and `_execute_sub_task_chain`'s unseeded R4 take the resolution (AST);
- R6's header shows the resolved values (the edited command test);
- (Revision 5) a runtime whose `ontology` or `trust_network` property raises loses only that half: the augmentation load and `/skill loaded` still filter by the other half, and `decide` still reaches the model (T-G1a..e; the BF-924 test for `trust_network` end to end).

They do not prove the other five chain-step compositions' rendered list end to end (the handlers forward `_agent_rank` unchanged, `analyze.py:68,250,479`, `compose.py:207,251`; slice 3b's tests drive those builders). They do not drive the unseeded read of `_execute_sub_task_chain` behaviourally (M12, T-X1 only), and they prove nothing on the vessel (5b).

## 5b. What the Captain sees, and the live check

**What changes per crew member (read from the repository's catalog only):** `config/skills/` holds four skills, all `probos-department: "*"`:

| Skill | Department | Min rank | Effect of this slice |
|---|---|---|---|
| `communication-discipline` | `*` | ensign | none |
| `notebook-quality` | `*` | ensign | none |
| `self-image-awareness` | `*` | ensign | none |
| `leadership-feedback` | `*` | `lieutenant_commander` | **none**: not a catalog rank (`_RANK_ORDER`, `skill_catalog.py:30-35`), so `_RANK_ORDER.get(..., 0)` treats it as ensign (`:388`) and every crew member keeps it (F-S4-4) |

So **from the shipped catalog no crew member loses or gains a skill.** The vessel's catalog also holds whatever its database persisted (imported or authored skills, `skill_catalog.py:972-973`); I could not read the live vessel. The live check lists exactly what those would change. Gains are possible only for the Yeoman (skills whose department is `bridge`, D8).

**Live check: a read-only report** (GET requests only, against the running vessel; the API port is 18900 by default, `__main__.py:4710`). The capability panel (`GET /api/agent/{id}/capabilities`) already returns `effective_entries_for_agent` with the ontology department and the live rank (`routers/agents.py:1284-1296`), the same reads this slice puts in the loaders. So the skills a crew member holds there, against the unfiltered catalog (`GET /api/skills/catalog`, `routers/skills.py:183-213`), are the skills the augmentation and trigger loaders stop offering it. PowerShell:

```powershell
$base = "http://127.0.0.1:18900"
$catalog = (Invoke-RestMethod "$base/api/skills/catalog").skills
foreach ($m in (Invoke-RestMethod "$base/api/crew/roster").crew) {
  $caps = Invoke-RestMethod "$base/api/agent/$($m.agent_id)/capabilities"
  $held = @($caps.skills | Where-Object { $_.granted } | ForEach-Object { $_.name })
  $off  = @($caps.skills | Where-Object { -not $_.granted } | ForEach-Object { $_.name })
  $lost = @($catalog | Where-Object { $held -notcontains $_.name -and $off -notcontains $_.name } |
            ForEach-Object { "$($_.name) [$($_.department)/$($_.min_rank)]" })
  "{0} ({1}): stops being offered: {2}" -f $m.callsign, $m.agent_id, $(if ($lost) { $lost -join ', ' } else { 'nothing' })
}
```

The report is about the augmentation and trigger loaders, which filter by nothing today. For the descriptions and the trigger list, which already filter by the static-map department, it can name a skill outside the department that was already absent there; only the rank half is new for them.

**Pass and fail, as properties to verify:**
- **PF1, read-only:** the procedure issues GET requests only. Each crew member's capabilities response is identical before and after it runs.
- **PF2, prediction, before the merge:** each line names only catalog skills whose department is neither `*` nor that crew member's ontology department, or whose min-rank is a catalog rank above its live rank. With only the shipped catalog every line reads `nothing`.
- **PF3, after the merge and a restart:** for each crew member with an ontology assignment, `/skill loaded <agent_id> proactive_think` shows `department=` the panel's department and `rank=` the live rank, never `?`. Its list holds exactly the catalog's augmentation skills for that intent that the panel lists as held (the command does not apply the switch, F-S4-5, so a skill switched Off still appears there).
- **PF4, no surprise:** no skill missing from a crew member's report line disappears from its loaded set, and no skill the Captain switched On disappears.
- **Fail** if any of PF1-PF4 does not hold. `rank=?` for every crew member means the command cannot reach the trust network. A loss PF2 did not predict means a reader resolves differently from the panel.

## 6. Implementation

Each SEARCH occurs exactly once in its base file, and also after slice 3b's emit, which touches none of these files except the doc's lines 196-198. Files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/cognitive/skill_catalog.py`

**P-CAT-1** (`:249-255`: the function goes before the class)

SEARCH:
```python
def _advertises_triggers(entry: CognitiveSkillEntry) -> bool:
    """AD-643b: the ANALYZE trigger list's rule, department and rank aside:
    an augmentation skill that declares at least one trigger."""
    return entry.activation in ("augmentation", "both") and bool(entry.triggers)


class CognitiveSkillCatalog:
```

REPLACE:
```python
def _advertises_triggers(entry: CognitiveSkillEntry) -> bool:
    """AD-643b: the ANALYZE trigger list's rule, department and rank aside:
    an augmentation skill that declares at least one trigger."""
    return entry.activation in ("augmentation", "both") and bool(entry.triggers)


def read_skill_standing(
    *,
    ontology: Any,
    trust_network: Any,
    agent_type: str,
    agent_id: str,
) -> tuple[str | None, str | None]:
    """BF-1062 slice 4 (#2150): the department and rank an agent's skill defaults filter by.

    Department: ``ontology.get_agent_department(agent_type)``. Rank: the live rank,
    ``Rank.from_trust(trust_network.get_score(agent_id)).value`` (BF-263). These are
    the reads the Personnel capability panel, the proactive context and onboarding
    already make. Read on every call and never stored, so a promotion counts from the
    next call.

    Each half degrades on its own to ``None``, meaning no filter on that half, which
    is what the loaders did before this slice. That happens when its service is
    missing, raises, or answers something other than a non-empty ``str``
    (department) or an ``int``/``float`` (score). It never refuses. Tier 2: a failed
    read is logged at debug.
    """
    department: str | None = None
    rank: str | None = None
    if ontology is not None:
        try:
            answer = ontology.get_agent_department(agent_type)
        except Exception:
            logger.debug("BF-1062: department resolve failed for %s", agent_id, exc_info=True)
        else:
            if type(answer) is str and answer:
                department = answer
    if trust_network is not None:
        try:
            score = trust_network.get_score(agent_id)
            if type(score) in (int, float):
                from probos.crew_profile import Rank

                rank = Rank.from_trust(float(score)).value
        except Exception:
            logger.debug("BF-1062: rank resolve failed for %s", agent_id, exc_info=True)
    return department, rank


def read_runtime_skill_standing(
    runtime: Any,
    *,
    agent_type: str,
    agent_id: str,
) -> tuple[str | None, str | None]:
    """BF-1062 slice 4 (#2150): ``read_skill_standing`` over the two services a runtime holds.

    Reads ``runtime.ontology`` and ``runtime.trust_network``, each attribute read in
    its own guard: a read that raises (a runtime property that fails, the shape of
    BF-924 finding 4) makes that service ``None``, so the other half still answers
    and no caller (``decide``, the skill loaders, ``/skill loaded``) fails on it.
    A ``None`` runtime gives ``(None, None)`` and logs nothing. Tier 2: a failed
    read is logged at debug.
    """
    if runtime is None:
        return None, None
    try:
        ontology = getattr(runtime, "ontology", None)
    except Exception:
        logger.debug("BF-1062: ontology read failed for %s", agent_id, exc_info=True)
        ontology = None
    try:
        trust_network = getattr(runtime, "trust_network", None)
    except Exception:
        logger.debug("BF-1062: trust network read failed for %s", agent_id, exc_info=True)
        trust_network = None
    return read_skill_standing(
        ontology=ontology,
        trust_network=trust_network,
        agent_type=agent_type,
        agent_id=agent_id,
    )


class CognitiveSkillCatalog:
```

(`Any` is bound at module level, `skill_catalog.py:981`, and `from __future__ import annotations`, `:9`, keeps the annotation unevaluated. `logger` is defined at `:27`. Revision 5: `read_runtime_skill_standing` is the one place the two attributes are read for skills; `read_skill_standing`'s signature is unchanged, T-F1 and T-F2 call it directly.)

### Section 2: `src/probos/cognitive/cognitive_agent.py`

**P-AGT-1** (`:396-399`, the module helper)

SEARCH:
```python
# and catalog state. Toggle on to diagnose skill injection issues.
_SKILL_DEBUG = os.environ.get("PROBOS_SKILL_DEBUG", "").lower() in ("1", "true", "yes")
```

REPLACE:
```python
# and catalog state. Toggle on to diagnose skill injection issues.
_SKILL_DEBUG = os.environ.get("PROBOS_SKILL_DEBUG", "").lower() in ("1", "true", "yes")


def _skill_standing(agent: Any) -> tuple[str | None, str | None]:
    """BF-1062 slice 4 (#2150): the department and live rank an agent's skill readers filter by.

    The ontology and the trust network its runtime holds, read on every call, each
    in its own guard (``read_runtime_skill_standing``: an unreadable one costs its
    half only); nothing is stored on the agent. A module function, not a method, so
    a test double built as ``MagicMock(spec=CognitiveAgent)`` with one loader bound
    reads no runtime and gets ``(None, None)``.
    """
    from probos.cognitive.skill_catalog import read_runtime_skill_standing

    return read_runtime_skill_standing(
        getattr(agent, "_runtime", None),
        agent_type=getattr(agent, "agent_type", ""),
        agent_id=getattr(agent, "id", ""),
    )
```

**P-AGT-2** (`:4205-4207`, recreation composition)

SEARCH:
```python
                callsign=self._resolve_callsign(),
                agent_rank=getattr(self, "rank", None),
                skill_profile=getattr(self, "_skill_profile", None),
```

REPLACE:
```python
                callsign=self._resolve_callsign(),
                agent_rank=_skill_standing(self)[1],  # BF-1062 slice 4: the live rank (BF-263)
                skill_profile=getattr(self, "_skill_profile", None),
```

**P-AGT-3** (`:4229-4234`, conversational composition)

SEARCH:
```python
                agent_rank=getattr(self, "rank", None),  # AD-596b
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
                agent_id=self.id,  # BF-1062: the Captain's per-agent skill switch
            )
            if observation.get("intent") == "ward_room_notification":
```

REPLACE:
```python
                agent_rank=_skill_standing(self)[1],  # AD-596b; BF-1062 slice 4: the live rank (BF-263)
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
                agent_id=self.id,  # BF-1062: the Captain's per-agent skill switch
            )
            if observation.get("intent") == "ward_room_notification":
```

**P-AGT-4** (`:4500-4502`, task composition)

SEARCH:
```python
                hardcoded_instructions=self.instructions or "",
                callsign=self._resolve_callsign(),
                agent_rank=getattr(self, "rank", None),  # AD-596b
```

REPLACE:
```python
                hardcoded_instructions=self.instructions or "",
                callsign=self._resolve_callsign(),
                agent_rank=_skill_standing(self)[1],  # AD-596b; BF-1062 slice 4: the live rank (BF-263)
```

**P-AGT-5** (`:6316-6335`, `_execute_sub_task_chain`; Revision 2: a seeded call keeps the routed chain's reading, D4)

SEARCH:
```python
        # BF-186: Thread rank, skill_profile, and crew manifest into chain context
        observation["_agent_rank"] = getattr(self, "rank", None)
        observation["_skill_profile"] = getattr(self, '_skill_profile', None)
        observation["_crew_manifest"] = self._compose_dm_instructions()

        # BF-189: Pre-format memories for chain handlers (AD-567b/568c/592 compliance)
        raw_memories = observation.get("recent_memories", [])
        if raw_memories and isinstance(raw_memories, list):
            source_framing = observation.get("_source_framing")
            formatted_lines = self._format_memory_section(raw_memories, source_framing=source_framing)
            observation["_formatted_memories"] = "\n".join(formatted_lines)
        else:
            observation["_formatted_memories"] = ""

        # BF-1016 (#1907): the caller's seeds, read once before the chain runs; the keyword, both
        # counts and the brief read this tuple, never the caller's sequence again.
        seeds = tuple(seed_results)
        # BF-1016 (#1907): the keyword goes only with seeds, so an unseeded call is the base call
        # and an injected executor whose execute() predates seed_results still runs it.
        seed_kwargs = {"seed_results": seeds} if seeds else {}
```

REPLACE:
```python
        # BF-1016 (#1907): the caller's seeds, read once before the chain runs; the keyword, both
        # counts, the brief and the rank below read this tuple, never the caller's sequence again.
        seeds = tuple(seed_results)

        # BF-186: Thread rank, skill_profile, and crew manifest into chain context
        # BF-1062 slice 4 (#2150): the live rank from trust (BF-263), as a string; the
        # chain-step compositions filter their skill list by it. A seeded call is the
        # routed chain's phase 2: that chain set the rank before its triage and showed it
        # to ANALYZE, so phase 2 keeps that one reading, None included, and COMPOSE lists
        # the skills of the rank this turn was triaged at. An unseeded call is an
        # independent chain and reads afresh.
        if not seeds:
            observation["_agent_rank"] = _skill_standing(self)[1]
        observation["_skill_profile"] = getattr(self, '_skill_profile', None)
        observation["_crew_manifest"] = self._compose_dm_instructions()

        # BF-189: Pre-format memories for chain handlers (AD-567b/568c/592 compliance)
        raw_memories = observation.get("recent_memories", [])
        if raw_memories and isinstance(raw_memories, list):
            source_framing = observation.get("_source_framing")
            formatted_lines = self._format_memory_section(raw_memories, source_framing=source_framing)
            observation["_formatted_memories"] = "\n".join(formatted_lines)
        else:
            observation["_formatted_memories"] = ""

        # BF-1016 (#1907): the keyword goes only with seeds, so an unseeded call is the base call
        # and an injected executor whose execute() predates seed_results still runs it.
        seed_kwargs = {"seed_results": seeds} if seeds else {}
```

(Uniqueness: the first line occurs once in the file, and `seeds = tuple(seed_results)` once (section 10). The routed chain's block at `:6491` reads `# BF-186: Thread rank, skill_profile, crew manifest`, without "and ... into chain context". Nothing between the old and new place of `seeds = tuple(seed_results)` reads `seed_results`.)

**P-AGT-6** (`:6491-6492`, the routed chain's one resolution)

SEARCH:
```python
        # BF-186: Thread rank, skill_profile, crew manifest
        observation["_agent_rank"] = getattr(self, "rank", None)
```

REPLACE:
```python
        # BF-186: Thread rank, skill_profile, crew manifest
        # BF-1062 slice 4 (#2150): one resolution per routed chain, department from the
        # ontology and rank from live trust (BF-263). The ANALYZE trigger list, the
        # trigger loads and the chain-step compositions all filter by this answer.
        _skill_dept, _skill_rank = _skill_standing(self)
        observation["_agent_rank"] = _skill_rank
```

**P-AGT-7** (`:6557-6566`, the ANALYZE trigger list)

SEARCH:
```python
        if catalog:
            _dept = observation.get("_department")
            _rank_val = observation.get("_agent_rank")
            if hasattr(_rank_val, 'value'):
                _rank_val = _rank_val.value
            eligible = catalog.get_eligible_triggers(
                department=_dept,
                agent_rank=_rank_val,
                agent_id=self.id,
            )
```

REPLACE:
```python
        if catalog:
            eligible = catalog.get_eligible_triggers(
                department=_skill_dept,
                agent_rank=_skill_rank,
                agent_id=self.id,
            )
```

**P-AGT-8** (`:6657-6663`, the trigger load; `:6734-6737` reuses `department` and `rank_val`)

SEARCH:
```python
        catalog = getattr(self, '_cognitive_skill_catalog', None)
        if catalog:
            department = getattr(self, 'department', None)
            rank = getattr(self, 'rank', None)
            rank_val = rank.value if hasattr(rank, 'value') else rank
            # BF-1062 (#2150): the Captain's per-agent skill switch applies.
            entries = catalog.find_triggered_skills(
```

REPLACE:
```python
        catalog = getattr(self, '_cognitive_skill_catalog', None)
        if catalog:
            # BF-1062 slice 4 (#2150): the chain's one resolution (above).
            department, rank_val = _skill_dept, _skill_rank
            # BF-1062 (#2150): the Captain's per-agent skill switch applies.
            entries = catalog.find_triggered_skills(
```

**P-AGT-9** (`:8648-8653`, the augmentation loader)

SEARCH:
```python
        department = getattr(self, 'department', None)
        rank = getattr(self, 'rank', None)
        rank_val = rank.value if hasattr(rank, 'value') else rank

        # BF-1062 (#2150): the Captain's per-agent skill switch applies.
        entries = catalog.find_augmentation_skills(
```

REPLACE:
```python
        # BF-1062 slice 4 (#2150): department from the ontology, rank from live trust.
        department, rank_val = _skill_standing(self)

        # BF-1062 (#2150): the Captain's per-agent skill switch applies.
        entries = catalog.find_augmentation_skills(
```

(Uniqueness: P-AGT-8 is indented 12 spaces and is followed directly by the comment; P-AGT-9 is indented 8 spaces and followed by a blank line. Neither matches the other. `rank` is read nowhere else in either function, section 10.)

### Section 3: `src/probos/experience/commands/commands_skill.py`

**P-CMD-1** (`:78-82`)

SEARCH:
```python
    department = getattr(agent, "department", None)
    rank = getattr(agent, "rank", None)
    rank_val = rank.value if hasattr(rank, "value") else rank

    entries = catalog.find_augmentation_skills(
```

REPLACE:
```python
    # BF-1062 slice 4 (#2150): the department and live rank the loader filters by,
    # each service read in its own guard, so an unreadable one costs its half only.
    from probos.cognitive.skill_catalog import read_runtime_skill_standing

    department, rank_val = read_runtime_skill_standing(
        runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id,
    )

    entries = catalog.find_augmentation_skills(
```

(`agent_id` is the registry key the command looked the agent up by, `:65,73`, the key trust is read under, BF-263. Revision 5: the command reads the two attributes only through `read_runtime_skill_standing`, as the agent does.)

### Section 4: `docs/development/capability-affordance-layer.md` (P-DOC-1, `:186-191`)

**P-DOC-1** (`:186-191`)

SEARCH:
```
  intended action triggers it. The intent path has no department or rank
  filter, so a grant changes nothing there. No code sets a `rank` on a live
  agent and only the Yeoman has a `department`, so for every other crew
  member the augmentation and trigger paths filter by neither today and a
  grant adds nothing there either (tracked separately); the Yeoman filters
  by its department, so a grant outside it adds a skill there.
```

REPLACE:
```
  intended action triggers it. The intent path has no department or rank
  filter, so a grant changes nothing there. BF-1062 slice 4: the agent's skill
  readers (augmentation, trigger, the ANALYZE trigger list, and the rank of
  its composed skill lists) take the department from the ontology and the
  rank from live trust, read afresh for each turn (the steps of one routed
  chain share one reading), so a grant outside the department or above the
  rank adds a skill, and a promotion counts from the next turn. A missing
  or unreadable ontology or trust network filters by nothing on that half.
```

### Section 5: `tests/test_bf1062_s2_skill_paths_agent_overlay.py` (helpers only)

**P-T2-1** (`:16-19`, module docstring)

SEARCH:
```python
``department`` and ``rank`` are set on the agent here. The two calls read them
with ``getattr(self, ..., None)``; no ``src`` code sets ``rank`` on a live agent
and only ``YeomanAgent`` sets ``department``, so the department cases hold where
the attributes are set.
"""
```

REPLACE:
```python
``department`` and ``rank`` come from the agent's runtime (BF-1062 slice 4):
``_crew`` gives it a stand-in ontology (science) and trust network (an
ensign's score), the two services the loaders read.
"""
```

**P-T2-2** (`:35-37`)

SEARCH:
```python
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.crew_profile import Rank
from probos.types import IntentMessage
```

REPLACE:
```python
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.types import IntentMessage
```

**P-T2-3** (`:104-112`)

SEARCH:
```python
def _crew(runtime: Any, agent_id: str) -> Any:
    """A real science ensign holding the real catalog (attached as onboarding does)."""
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = "science_officer"
    agent.callsign = agent_id
    agent.department = "science"
    agent.rank = Rank.ENSIGN
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    return agent
```

REPLACE:
```python
_ENSIGN_TRUST = 0.3  # below TRUST_LIEUTENANT (0.5): Rank.from_trust gives ensign


class _Ontology:
    """The one ontology read the skill loaders make (BF-1062 slice 4)."""

    def __init__(self, departments: dict[str, str]) -> None:
        self._departments = departments

    def get_agent_department(self, agent_type: str) -> str | None:
        return self._departments.get(agent_type)


class _Trust:
    """The one trust read the skill loaders make; a test may move a score (a promotion)."""

    def __init__(self, scores: dict[str, Any]) -> None:
        self.scores = scores

    def get_score(self, agent_id: str) -> Any:
        return self.scores.get(agent_id, 0.5)


class _StandingRuntime:
    """A runtime holding only the two services the skill loaders read; nothing else is wired."""

    def __init__(self, ontology: Any = None, trust_network: Any = None) -> None:
        self.ontology = ontology
        self.trust_network = trust_network


def _crew(runtime: Any, agent_id: str) -> Any:
    """A real science ensign holding the real catalog (attached as onboarding does).

    BF-1062 slice 4: the loaders read department from the ontology and rank from
    live trust through the agent's runtime; the agent carries neither attribute.
    """
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = "science_officer"
    agent.callsign = agent_id
    agent._runtime = _StandingRuntime(
        _Ontology({"science_officer": "science"}), _Trust({agent_id: _ENSIGN_TRUST}),
    )
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    return agent
```

### Section 6: `tests/test_skill_loaded_command.py` (helper only, P-T3-1, `:26-37`)

**P-T3-1** (`:26-37`)

SEARCH:
```python
    # Build agent stub with the structural fields find_augmentation_skills reads.
    agent = SimpleNamespace(
        agent_id=agent_id,
        agent_type="counselor",
        department=department,
        rank=SimpleNamespace(value=rank),
    )
    registry = SimpleNamespace(get=lambda _id: agent if _id == agent_id else None)
    return SimpleNamespace(
        cognitive_skill_catalog=catalog,
        registry=registry,
    )
```

REPLACE:
```python
    # BF-1062 slice 4 (#2150): the command reads department from the ontology and
    # rank from live trust, as the loader does; the agent stub carries neither.
    agent = SimpleNamespace(agent_id=agent_id, agent_type="counselor")
    registry = SimpleNamespace(get=lambda _id: agent if _id == agent_id else None)
    scores = {"ensign": 0.3, "lieutenant": 0.6}
    return SimpleNamespace(
        cognitive_skill_catalog=catalog,
        registry=registry,
        ontology=SimpleNamespace(get_agent_department=lambda _type: department),
        trust_network=SimpleNamespace(get_score=lambda _id: scores[rank]),
    )
```

### Section 7: `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py` (new file, full) (P-NEW-1)

```python
"""BF-1062 slice 4 (#2150): the skill loaders read an agent's department from
the ontology and its rank from live trust on each independent call (a routed
chain's steps share one reading), never from an attribute on the agent.

Rig: slice 2's. AD-983b's runtime provides a real DB-less ``SkillGrantStore`` and a
real ``CognitiveSkillCatalog`` over ``SKILL.md`` files written here, and the
Captain's switch goes through the real route. The agent is a real
``CognitiveAgent`` whose runtime holds a stand-in ontology and trust network,
the two services the loaders read (``s2._StandingRuntime``). Readers driven:

- augmentation: ``_load_augmentation_skills``;
- the routed chain (``_execute_chain_with_intent_routing``): the ANALYZE trigger
  list and the ``_agent_rank`` the chain-step compositions read (a stand-in
  ANALYZE records both), then the trigger load;
- the routed chain's phase 2: a communication triage moves trust inside ANALYZE,
  and COMPOSE renders its skill list with the real Ward Room builder; the list
  keeps the turn's one reading;
- the three one-shot compositions and ``_execute_sub_task_chain``'s unseeded
  rank: an AST check (``_decide_via_llm`` needs a model client);
- a runtime one of whose two service attributes raises (the shape of BF-924
  finding 4): the augmentation load, ``/skill loaded`` and ``decide`` (with a
  ``MockLLMClient``) keep the other half and finish.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import io
import logging
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from rich.console import Console

from probos.cognitive import cognitive_agent as cognitive_agent_module
from probos.cognitive import standing_orders
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from probos.crew_profile import Rank
from probos.experience.commands.commands_skill import cmd_skill
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, min rank, intents, triggers. AD-983b's rig adds
# science-skill and eng-skill (discovery, ensign, no triggers), which no path
# here loads.
_S4_SKILLS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("all-aug", "augmentation", "*", "ensign", "proactive_think", ""),
    ("sci-aug", "augmentation", "science", "ensign", "proactive_think", ""),
    ("eng-aug", "augmentation", "engineering", "ensign", "proactive_think", ""),
    ("cmd-aug", "augmentation", "*", "commander", "proactive_think", ""),
    ("all-note", "augmentation", "*", "ensign", "", "notebook"),
    ("sci-note", "augmentation", "science", "ensign", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "ensign", "", "notebook"),
    ("cmd-note", "augmentation", "*", "commander", "", "notebook"),
)
_EVERY_AUG = ["all-aug", "cmd-aug", "eng-aug", "sci-aug"]
_EVERY_NOTE = ["all-note", "cmd-note", "eng-note", "sci-note"]
_AGENT_TYPE = "science_officer"  # not in standing_orders._AGENT_DEPARTMENTS
_DEPARTMENTS = {_AGENT_TYPE: "science"}
_ENSIGN = 0.3  # below TRUST_LIEUTENANT (0.5)
_COMMANDER = 0.75  # TRUST_COMMANDER (0.7) <= score < TRUST_SENIOR (0.85)


def _write_skill(
    root: Path, name: str, activation: str, department: str, min_rank: str,
    intents: str, triggers: str,
) -> None:
    folder = root / name
    folder.mkdir(parents=True)
    lines = [
        "---",
        f"name: {name}",
        f"description: The {name} skill.",
        "metadata:",
        f"  probos-activation: {activation}",
        f'  probos-department: "{department}"',
        f"  probos-min-rank: {min_rank}",
    ]
    if intents:
        lines.append(f'  probos-intents: "{intents}"')
    if triggers:
        lines.append(f'  probos-triggers: "{triggers}"')
    lines += ["---", f"# {name} body", "Body.", ""]
    (folder / "SKILL.md").write_text("\n".join(lines), encoding="utf-8")


def _rig(tmp_path: Path) -> tuple[Any, TestClient]:
    """AD-983b's runtime (real stores, real catalog) over the skills above."""
    from probos.api import create_app

    for row in _S4_SKILLS:
        _write_skill(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


def _officer(
    runtime: Any, agent_id: str = "sci-1", *,
    ontology: bool = True, trust: bool = True, score: float = _ENSIGN,
) -> tuple[CognitiveAgent, Any]:
    """A real science_officer with no department or rank attribute; its runtime holds the services."""
    trust_network = s2._Trust({agent_id: score})
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = agent_id
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    agent._runtime = s2._StandingRuntime(
        s2._Ontology(dict(_DEPARTMENTS)) if ontology else None,
        trust_network if trust else None,
    )
    return agent, trust_network


class _Down:
    """An ontology and a trust network whose reads fail."""

    def get_agent_department(self, agent_type: str) -> str:
        raise RuntimeError("ontology down")

    def get_score(self, agent_id: str) -> float:
        raise RuntimeError("trust down")


class _OneUnreadable:
    """A runtime holding the two services the skill readers read, one of whose attribute reads raises.

    The shape of BF-924 finding 4 (a runtime property that fails). Its own copy, not
    an import from that test module. The readable half is a science ensign (sci-1).
    """

    def __init__(self, unreadable: str) -> None:
        assert unreadable in ("ontology", "trust_network")
        self._unreadable = unreadable
        self._ontology = s2._Ontology(dict(_DEPARTMENTS))
        self._trust = s2._Trust({"sci-1": _ENSIGN})

    @property
    def ontology(self) -> Any:
        if self._unreadable == "ontology":
            raise RuntimeError("ontology unavailable")
        return self._ontology

    @property
    def trust_network(self) -> Any:
        if self._unreadable == "trust_network":
            raise RuntimeError("trust network unavailable")
        return self._trust


class _CommandRuntime(_OneUnreadable):
    """``/skill loaded``'s runtime: the real catalog, a registry holding one agent, and the two services."""

    def __init__(self, unreadable: str, agent: Any, catalog: Any) -> None:
        super().__init__(unreadable)
        self.cognitive_skill_catalog = catalog
        self.registry = SimpleNamespace(get=lambda agent_id: agent if agent_id == agent.id else None)


# --- the resolution -------------------------------------------------------------


def test_the_resolution_reads_the_ontology_and_live_trust() -> None:
    from probos.cognitive.skill_catalog import read_skill_standing

    ontology = s2._Ontology(dict(_DEPARTMENTS))
    trust = s2._Trust({"sci-1": _ENSIGN})

    def standing(agent_type: str = _AGENT_TYPE) -> tuple[str | None, str | None]:
        return read_skill_standing(
            ontology=ontology, trust_network=trust, agent_type=agent_type, agent_id="sci-1",
        )

    assert standing() == ("science", "ensign")
    for score, rank in ((0.5, "lieutenant"), (0.7, "commander"), (0.85, "senior_officer"), (1, "senior_officer")):
        trust.scores["sci-1"] = score
        assert standing() == ("science", rank)
    assert standing("unassigned_type") == (None, "senior_officer")


def test_a_missing_failing_or_malformed_service_means_no_filter() -> None:
    from probos.cognitive.skill_catalog import read_skill_standing

    def standing(ontology: Any, trust_network: Any) -> tuple[str | None, str | None]:
        return read_skill_standing(
            ontology=ontology, trust_network=trust_network, agent_type=_AGENT_TYPE, agent_id="sci-1",
        )

    assert standing(None, None) == (None, None)
    assert standing(_Down(), _Down()) == (None, None)
    assert standing(MagicMock(), MagicMock()) == (None, None)
    assert standing(s2._Ontology({_AGENT_TYPE: ""}), s2._Trust({"sci-1": True})) == (None, None)
    # Each half on its own.
    assert standing(s2._Ontology(dict(_DEPARTMENTS)), None) == ("science", None)
    assert standing(None, s2._Trust({"sci-1": _ENSIGN})) == (None, "ensign")


# --- augmentation loader --------------------------------------------------------


def test_augmentation_offers_only_the_department_and_live_rank_defaults(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)

    assert s2._augmented(agent) == ["all-aug", "sci-aug"]


def test_augmentation_promotion_counts_from_the_next_call(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    assert s2._augmented(agent) == ["all-aug", "sci-aug"]
    trust.scores["sci-1"] = _COMMANDER

    assert s2._augmented(agent) == ["all-aug", "cmd-aug", "sci-aug"]


def test_augmentation_reads_neither_agent_attribute(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent.department = "engineering"  # type: ignore[attr-defined]
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    assert s2._augmented(agent) == ["all-aug", "sci-aug"]


def test_augmentation_with_one_service_filters_by_that_half_only(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)

    assert s2._augmented(_officer(runtime, trust=False)[0]) == ["all-aug", "cmd-aug", "sci-aug"]
    assert s2._augmented(_officer(runtime, ontology=False)[0]) == ["all-aug", "eng-aug", "sci-aug"]


def test_the_switch_applies_after_the_live_defaults(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    s2._switch(client, "sci-1", "cmd-aug", True, "above rank, for this agent")
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")

    assert s2._augmented(_officer(runtime, "sci-1")[0]) == ["all-aug", "cmd-aug"]
    assert s2._augmented(_officer(runtime, "sci-2")[0]) == ["all-aug", "sci-aug"]


def test_without_an_ontology_or_trust_network_the_loader_answers_as_today(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    bare, _trust = _officer(runtime)
    bare._runtime = None
    assert s2._augmented(bare) == _EVERY_AUG

    for services in ((MagicMock(), MagicMock()), (_Down(), _Down())):
        agent, _trust = _officer(runtime)
        agent._runtime = s2._StandingRuntime(*services)
        assert s2._augmented(agent) == _EVERY_AUG


# --- the routed chain: trigger list, rank in the context, trigger load ------------


class _Seeing:
    """ANALYZE with no model call: it records the trigger list and the rank it is handed."""

    def __init__(self) -> None:
        self.triggers: dict[str, list[str]] | None = None
        self.rank: object = "not reached"

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.triggers = context.get("_eligible_triggers")
        self.rank = context.get("_agent_rank")
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["notebook"]}, success=True,
        )


def _observation() -> dict:
    """A Ward Room notification from Pike: the intent the routed chain serves."""
    return {
        "intent": s2._CHAIN_INTENT,
        "intent_id": "bf1062-s4",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }


def _chain(agent: Any) -> tuple[dict[str, list[str]], list[str], object]:
    """One routed chain: (the trigger list ANALYZE sees, the skills the load loads, the rank in the context)."""
    seeing = _Seeing()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, seeing)
    agent.set_sub_task_executor(executor)
    # notebook is not a communication action: the chain loads, then hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(_observation())) is None
    advertised = {tag: sorted(names) for tag, names in (seeing.triggers or {}).items()}
    loaded = sorted(e.name for e in agent._augmentation_skills_used)
    return advertised, loaded, seeing.rank


def test_the_routed_chain_reads_once_for_its_three_readers(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)

    advertised, loaded, rank = _chain(agent)

    assert advertised == {"notebook": ["all-note", "sci-note"]}
    assert loaded == ["all-note", "sci-note"]
    assert rank == "ensign"


def test_a_promotion_moves_the_chain_on_its_next_run(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    assert _chain(agent) == ({"notebook": ["all-note", "sci-note"]}, ["all-note", "sci-note"], "ensign")
    trust.scores["sci-1"] = _COMMANDER

    assert _chain(agent) == (
        {"notebook": ["all-note", "cmd-note", "sci-note"]},
        ["all-note", "cmd-note", "sci-note"],
        "commander",
    )


def test_the_chain_reads_neither_agent_attribute(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent.department = "engineering"  # type: ignore[attr-defined]
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    assert _chain(agent) == ({"notebook": ["all-note", "sci-note"]}, ["all-note", "sci-note"], "ensign")


def test_without_services_the_list_advertises_what_the_load_loads(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = None

    advertised, loaded, rank = _chain(agent)

    assert advertised == {"notebook": loaded}
    assert loaded == _EVERY_NOTE
    assert rank is None


# --- the routed chain's phase 2: one reading for the whole turn -------------------


class _TriagedThenPromoted(_Seeing):
    """ANALYZE intends a reply and a notebook entry, then trust moves: a promotion lands mid-turn."""

    def __init__(self, trust: Any) -> None:
        super().__init__()
        self._trust = trust

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.triggers = context.get("_eligible_triggers")
        self.rank = context.get("_agent_rank")
        self._trust.scores["sci-1"] = _COMMANDER
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["ward_room_reply", "notebook"]}, success=True,
        )


class _Composing:
    """COMPOSE with no model call: it renders the real Ward Room prompt and records its skill list and rank."""

    def __init__(self) -> None:
        self.rank: object = "not reached"
        self.skills: list[str] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.rank = context.get("_agent_rank")
        system_prompt, _user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        self.skills = sorted(re.findall(r'<skill name="([^"]+)"', system_prompt))
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _turn(agent: Any, trust: Any) -> tuple[object, object, list[str], list[str]]:
    """One routed turn through phase 2: (ANALYZE's rank, COMPOSE's rank, COMPOSE's skill list, the trigger load)."""
    analyze, compose = _TriagedThenPromoted(trust), _Composing()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, analyze)
    executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    # ward_room_reply is a communication action: phase 2 runs on the triage's seeds.
    decision = asyncio.run(agent._execute_chain_with_intent_routing(_observation()))
    # REFLECT has no handler here and yields an empty result, which the decision prefers to COMPOSE's output:
    # the decision's text is not the evidence; COMPOSE's own record says it ran.
    assert decision is not None and compose.rank != "not reached"
    loaded = sorted(e.name for e in agent._augmentation_skills_used)
    return analyze.rank, compose.rank, compose.skills, loaded


def _commander_skills(names: list[str]) -> list[str]:
    return [name for name in names if name.startswith("cmd-")]


def test_phase_two_composes_on_the_routed_chain_s_one_reading(tmp_path: Path) -> None:
    """Trust moves between ANALYZE and COMPOSE; the turn's composed skill list keeps the turn's one reading."""
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    standing_orders.set_skill_catalog(runtime.cognitive_skill_catalog)
    try:
        first = _turn(agent, trust)
        second = _turn(agent, trust)
    finally:
        standing_orders.set_skill_catalog(None)

    analyze_rank, compose_rank, composed, loaded = first
    assert (analyze_rank, compose_rank) == ("ensign", "ensign")
    assert loaded == ["all-note", "sci-note"]
    assert "all-note" in composed
    assert _commander_skills(composed) == []
    # The move was real: the next turn reads it, and COMPOSE then lists the commander's skills.
    analyze_rank, compose_rank, composed, loaded = second
    assert (analyze_rank, compose_rank) == ("commander", "commander")
    assert loaded == ["all-note", "cmd-note", "sci-note"]
    assert _commander_skills(composed) == ["cmd-aug", "cmd-note"]


# --- a service that cannot be read costs its half only (BF-924 finding 4's shape) ---


def test_the_runtime_reader_reads_each_service_in_its_own_guard(caplog: Any) -> None:
    from probos.cognitive.skill_catalog import read_runtime_skill_standing

    def standing(runtime: Any) -> tuple[str | None, str | None]:
        return read_runtime_skill_standing(runtime, agent_type=_AGENT_TYPE, agent_id="sci-1")

    def logged() -> list[str]:
        return [r.getMessage() for r in caplog.records if r.getMessage().startswith("BF-1062: ")]

    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.skill_catalog"):
        assert standing(None) == (None, None)
        assert standing(object()) == (None, None)
        assert standing(s2._StandingRuntime(s2._Ontology(dict(_DEPARTMENTS)), s2._Trust({"sci-1": _ENSIGN}))) == (
            "science", "ensign",
        )
        assert logged() == []
        assert standing(_OneUnreadable("ontology")) == (None, "ensign")
        assert standing(_OneUnreadable("trust_network")) == ("science", None)
    assert logged() == [
        "BF-1062: ontology read failed for sci-1",
        "BF-1062: trust network read failed for sci-1",
    ]


def test_an_unreadable_ontology_leaves_the_rank_filtering(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable("ontology")

    assert s2._augmented(agent) == ["all-aug", "eng-aug", "sci-aug"]
    assert cognitive_agent_module._skill_standing(agent) == (None, "ensign")


def test_an_unreadable_trust_network_leaves_the_department_filtering(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable("trust_network")

    assert s2._augmented(agent) == ["all-aug", "cmd-aug", "sci-aug"]
    assert cognitive_agent_module._skill_standing(agent) == ("science", None)


@pytest.mark.parametrize(
    ("unreadable", "header", "offered", "withheld"),
    [
        ("ontology", ("rank=ensign", "department=?"), ("all-aug", "eng-aug", "sci-aug"), "cmd-aug"),
        ("trust_network", ("department=science", "rank=?"), ("all-aug", "cmd-aug", "sci-aug"), "eng-aug"),
    ],
    ids=["ontology", "trust_network"],
)
def test_skill_loaded_finishes_and_filters_by_the_readable_half(
    tmp_path: Path, unreadable: str, header: tuple[str, ...], offered: tuple[str, ...], withheld: str,
) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    buf = io.StringIO()

    asyncio.run(cmd_skill(
        _CommandRuntime(unreadable, agent, runtime.cognitive_skill_catalog),
        Console(file=buf, force_terminal=False, width=160),
        "loaded sci-1 proactive_think",
    ))

    out = buf.getvalue()
    for token in header + offered:
        assert token in out, out
    assert withheld not in out, out


@pytest.mark.parametrize("unreadable", ["ontology", "trust_network"])
def test_decide_runs_when_a_service_cannot_be_read(tmp_path: Path, unreadable: str) -> None:
    """``decide`` on a plain task intent passes the augmentation load and the task composition, then calls the model."""
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable(unreadable)
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({"intent": "bf1062_s4_task", "params": {"message": "Log the coolant reading."}}))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1


# --- caller side ----------------------------------------------------------------


def _owned_nodes(tree: ast.AST) -> list[tuple[str, ast.AST]]:
    """Every node, with the name of the innermost function that holds it."""
    found: list[tuple[str, ast.AST]] = []

    def visit(node: ast.AST, owner: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else owner
            found.append((inner, child))
            visit(child, inner)

    visit(tree, "<module>")
    return found


def _called(node: ast.AST) -> str:
    if not isinstance(node, ast.Call):
        return ""
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def test_every_skill_reader_of_the_agent_takes_the_resolution() -> None:
    nodes = _owned_nodes(ast.parse(inspect.getsource(cognitive_agent_module)))
    calls = [(owner, node) for owner, node in nodes if isinstance(node, ast.Call)]

    standing = Counter(
        owner for owner, call in calls
        if _called(call) == "_skill_standing" and [ast.unparse(a) for a in call.args] == ["self"]
    )
    assert standing == Counter({
        "_decide_via_llm": 3,
        "_execute_sub_task_chain": 1,
        "_execute_chain_with_intent_routing": 1,
        "_load_augmentation_skills": 1,
    })

    def filters(call: ast.Call) -> tuple[str | None, str | None]:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        return keywords.get("department"), keywords.get("agent_rank")

    readers = Counter(
        (owner, _called(call), filters(call)) for owner, call in calls
        if _called(call) in {
            "compose_instructions", "get_eligible_triggers",
            "find_triggered_skills", "find_augmentation_skills",
        }
    )
    assert readers == Counter({
        ("_decide_via_llm", "compose_instructions", (None, "_skill_standing(self)[1]")): 3,
        ("_execute_chain_with_intent_routing", "get_eligible_triggers", ("_skill_dept", "_skill_rank")): 1,
        ("_execute_chain_with_intent_routing", "find_triggered_skills", ("department", "rank_val")): 2,
        ("_load_augmentation_skills", "find_augmentation_skills", ("department", "rank_val")): 1,
    })

    assigns = {(owner, ast.unparse(node)) for owner, node in nodes if isinstance(node, ast.Assign)}
    for binding in (
        ("_load_augmentation_skills", "department, rank_val = _skill_standing(self)"),
        ("_execute_chain_with_intent_routing", "_skill_dept, _skill_rank = _skill_standing(self)"),
        ("_execute_chain_with_intent_routing", "department, rank_val = (_skill_dept, _skill_rank)"),
        ("_execute_sub_task_chain", "observation['_agent_rank'] = _skill_standing(self)[1]"),
        ("_execute_chain_with_intent_routing", "observation['_agent_rank'] = _skill_rank"),
    ):
        assert binding in assigns, binding

    attribute_reads = [
        owner for owner, call in calls
        if _called(call) == "getattr" and len(call.args) >= 2
        and ast.unparse(call.args[0]) == "self"
        and ast.unparse(call.args[1]) in ("'department'", "'rank'")
        and owner in ("_load_augmentation_skills", "_decide_via_llm")
    ]
    assert attribute_reads == []
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | `read_skill_standing`: ignore the ontology (department always `None`) | T-F1, T-A1, T-C1 |
| M2 | ignore the trust network (rank always `None`) | T-F1, T-A2, T-C2 |
| M3 | return the `Rank` enum, not `.value` | T-F1 (`== "ensign"`), T-A2 (an enum reads as ensign in `list_entries`: no `cmd-aug`) |
| M4 | drop the department type check | T-F2 (`MagicMock`, `""`), T-N1 (a `MagicMock` department leaves only `*` skills) |
| M5 | drop the score type check (`float(score)` for anything) | T-F2 (`MagicMock` gives 1.0 and `True` gives 1.0: senior) |
| M6 | let either read's exception propagate | T-F2, T-N1 (`_Down`) |
| M7 | `_skill_standing`: prefer `agent.department`/`agent.rank` when set | T-A3, T-C3 (rerun: Revision 5 changed the body) |
| M8 | P-AGT-9 back to the attributes | T-A1..A4, T-SW, T-X1 |
| M9 | P-AGT-7 back to `_department`/`_agent_rank` | T-C1, T-C3, T-C4, T-X1 |
| M10 | P-AGT-8 back to the attributes | T-C1..C4, T-X1 |
| M11 | P-AGT-6: `_agent_rank` back to the attribute | T-C1 (`None == 'ensign'`), T-C2, T-X1 |
| M12 | P-AGT-5 back to the attribute | T-X1 only (no behaviour test drives the unseeded read of `_execute_sub_task_chain`; T-C5 drives the seeded call, which does not read; stated) |
| M13a/b/c | P-AGT-2 / P-AGT-3 / P-AGT-4 back to `getattr(self, "rank", None)` | T-X1 only (`_decide_via_llm` needs a model client; stated) |
| M14 | P-CMD-1 back to the attributes | `tests/test_skill_loaded_command.py::test_skill_loaded_lists_augmentation_skills_for_direct_message` (`department=medical`), T-G1c (both) (rerun: Revision 5 changed the block) |
| M15 | cache the resolution on the agent at the first call | T-A2, T-C2 |
| M16 | P-AGT-5: drop the `if not seeds:` guard, so the seeded continuation reads again (round 1 F1) (Revision 2) | T-C5 (`('ensign', 'commander') == ('ensign', 'ensign')`) |
| M17 | `read_runtime_skill_standing`: the `trust_network` read moved out of its `try` (Revision 5) | `tests/test_bf924_compilation_trust.py::test_a_runtime_whose_trust_network_cannot_be_read_is_held_to_level_2_and_warned`, T-G1b, T-G1c[trust_network], T-G1d[trust_network], T-G1e |
| M18 | the `ontology` read moved out of its `try` (Revision 5) | T-G1a, T-G1c[ontology], T-G1d[ontology], T-G1e |
| M19 | both reads in one `try`, whose `except` sets both services to `None` (Revision 5) | T-G1a (`(None, None) == (None, 'ensign')`, and `cmd-aug` returns), T-G1b, T-G1c (both), T-G1e |
| M20 | P-CMD-1: the direct `getattr(runtime, "ontology"/"trust_network", None)` reads into `read_skill_standing` put back (the v8 form) (Revision 5) | T-G1c (both) |

**Equivalent:** none known. **Totals:** 22 to kill (M1-M12, M13a-c, M14, M15, M16, M17-M20). M12 and M13a-c are killed by the AST check alone, as stated. One campaign of record against the overlay of section 6, on the base the oracle names, with each file's sha256. A Builder whose files match does not repeat it. **Since Revision 2:** `cognitive_agent.py` differs from the overlay of the Revision's campaign (item 4) in P-AGT-5 only, and the new test file differs by T-C5 and the `_observation()` helper; no other block or test changed. Rerun M12 (its line now sits under the guard) and M16 (new). The other 16 stand from that record: the lines they mutate are unchanged, and their named killers are unchanged tests (a new test can only add kills).

**Since Revision 5:** `skill_catalog.py` gains `read_runtime_skill_standing` (`read_skill_standing` unchanged), `cognitive_agent.py` differs in P-AGT-1's body only, `commands_skill.py` in P-CMD-1, the doc in one line of P-DOC-1, and the new test file adds T-G1a..e with `_OneUnreadable` and `_CommandRuntime`. Rerun M7 and M14 (their blocks changed) and run M17-M20 (new). M1-M6 and M8-M13c, M15, M16 stand from Revision 3's record: the lines they mutate are byte for byte the same. The campaign's test set adds `tests/test_bf924_compilation_trust.py` (a named killer of M17).

## 8. What This Does NOT Change

- `observation["_department"]` (`cognitive_agent.py:6284-6288, 6451-6455`) and its non-skill readers; `compose_instructions`' department (D6); the ACM (D7); `use_skill`, the proactive context, onboarding, the panel (already resolved); `SkillBridge` (no caller).
- `yeoman.py:135` (D8). `cognitive_agent.py:6505` (the recall tier's `getattr(self, "rank", None)`, not a skill reader: F-S4-8).
- `analyze.py`, `compose.py` (slice 3b), `standing_orders.py`, the route, the stores, slices 1-3. S3's F2, F3 and F4 stay as recorded.
- No event, schema, config field or new cross-layer import.

## 9. Acceptance Criteria

1. Section 6 applies to the base and to the base plus slice 3b's emit: every SEARCH once. After the build `git status` shows only the seven files listed in the header.
2. Red-first (the new file, the contract's test edits on the base `src`): 18 red, 3 green (T-N1 and T-G1d's two cases), each as section 5 names it. The 13 side reds measured in the Revision (item 3) and no others. Against the v8 head the 7 Revision 5 cases are red and the other 14 green.
3. The focused command passes at `-n 0`, `tests/test_bf924_compilation_trust.py` included.
4. The campaign kills M1-M20 (22 mutants), with M7 and M14 rerun and M17-M20 run on Revision 5's overlay (section 7).
5. `uvx ruff check` on the changed Python files is clean. `scripts/check_architecture_principles.py --check` reports nothing new: three module functions are added and no class method.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (the worktree's `src` first on the path, section 12):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_bf1062_s1_use_skill_agent_overlay.py tests/test_skill_loaded_command.py tests/test_ad626_skill_activation.py tests/test_cognitive_skill_596b.py tests/test_ad728d_self_image_awareness_skill.py tests/test_ad643a_intent_routing.py tests/test_ad634_notebook_quality.py tests/test_trigger_learning.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf934_s1_decision_routing.py tests/test_bf186_compose_standing_orders.py tests/test_yeoman_agent.py tests/test_cognitive_skill_catalog.py tests/test_bf1016_one_decision_per_think.py tests/test_bf924_compilation_trust.py -q -n 0
```

(Revision 2 adds `tests/test_bf1016_one_decision_per_think.py`: P-AGT-5 moves BF-1016's seeds line and that file drives `_execute_sub_task_chain` seeded and unseeded. Revision 5 adds `tests/test_bf924_compilation_trust.py`, the consumer that needs `decide` to survive an unreadable `trust_network`: 18 files. Expected: Revision 3's 376 (item 6), plus the 7 Revision 5 cases, plus that file's own count.)

## 10. Verified Against Codebase (2026-12-14, `b85590403`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git log --oneline -5: b85590403 S3 emit; 8df4ed9ea S2; 788598c95 S1; 158621b80/f82d1f4b0 (#2146)
grep -n "BF-263|getattr(self, [\"'](department|rank)[\"']|[\"_agent_rank\"]|[\"_department\"]|[\"_agent_id\"]|Rank.from_trust|..." cognitive_agent.py:
  3509-3537 (BF-263 live rank), 4206, 4229, 4502 (agent_rank=getattr), 6281/6314 and 6448/6489 (_agent_id), 6284/6451 (_department),
  6317/6492 (_agent_rank), 6505 (recall tier), 6659-6660, 8648-8649, 11988-12001
read cognitive_agent.py:394-405, 3500-3554, 4196-4235, 4490-4507, 6265-6324, 6430-6577, 6650-6690, 6716-6739, 8630-8669
grep -n "[^_.a-zA-Z\"']rank[^_a-zA-Z\"']" cognitive_agent.py: within routing only 6660-6661; within the loader only 8649-8650
grep -n "^    (async )?def " cognitive_agent.py: 4037 _decide_via_llm .. 4843; 6259 _execute_sub_task_chain .. 6432 _execute_chain_with_intent_routing .. 6771; 8633 _load_augmentation_skills .. 8691
grep -n "find_triggered_skills\(|find_augmentation_skills\(|find_by_intent\(|get_eligible_triggers\(|compose_instructions\(" cognitive_agent.py:
  4202, 4225, 4498, 6562, 6663, 6734, 8403 (find_by_intent: no dept/rank), 8653
grep -n "^from typing import|^from __future__" cognitive_agent.py: 3, 21 (Any imported)
grep -n "self\._runtime = " cognitive_agent.py: 1469 (instance attribute only)
read skill_catalog.py:28-35 (_RANK_ORDER), 150-162 (min_rank parsed as given), 218-257, 366-414 (list_entries, effective_entries_for_agent)
grep -n "^logger|^from|^import" skill_catalog.py: 27 logger; 9-22 imports (none from cognitive_agent); 981 `from typing import Any`
read crew_profile.py:35-52 (Rank values; from_trust); config.py:219-222 (0.85/0.7/0.5; TRUST_DEFAULT 0.5)
read consensus/trust.py:1017-1031 (get_score: in-memory record or prior)
read ontology/service.py:159-160, ontology/departments.py:65-73 (in-memory lookups)
grep -n "self\.(ontology|trust_network)\s*[:=]" runtime.py: 778, 1264, 3570
read proactive.py:2739-2765; agent_onboarding.py:215-247; routers/agents.py:1218-1321 (panel resolution and response shape)
read agentic_dispatch.py:532-603, 2856-2858, 3057-3063, 4272-4277; use_skill_tool.py:113-132 (grep)
read commands_skill.py:55-99, 299-307 (imports skill_catalog at :304)
read standing_orders.py:36-89 (_AGENT_DEPARTMENTS, "Legacy fallback"), 354-390; grep agent_rank|dept: 484 dept = department or get_department
grep -n "agent_rank" compose.py: 79, 86, 206, 249; analyze.py: 68, 250, 479 (the only _agent_rank readers outside cognitive_agent)
read analyze.py:596-607 (the handler's department goes to the builder, not get_step_instructions)
read acm.py:455-484; grep "\.rank = |rank=Rank|profile\.rank\b" src: only issuer_rank kwargs, acm.py:473 read, crew_profile.py:578 load
read yeoman.py:126-139; config/ontology/organization.yaml (grep): yeoman post :76-78 bridge; first_officer :35-37 bridge; assignments :378-440 (architect -> first_officer)
grep -n "probos-department|probos-min-rank" config/skills/**/SKILL.md: four skills, all "*"; leadership-feedback min-rank lieutenant_commander
read routers/skills.py:180-213 (GET /api/skills/catalog), routers/crew.py:84-105 (roster: agent_id, agent_type, callsign)
grep -n "APIRouter(prefix" routers: /api/skills, /api/crew, /api/agent; __main__.py:4710 port 18900
read tests/test_bf1062_s2_skill_paths_agent_overlay.py:1-40, 100-114 (Rank used only at :110); grep test names :182-401
read tests/test_skill_loaded_command.py:1-105; tests/test_ad626_skill_activation.py:25-54, 268-327, 460-534
read tests/test_ad983b_capability_enablement.py:28-77, 193-236 (_api_runtime: runtime.ontology = None, trust_network = None)
grep -n "_FakeRuntime|ontology|trust" test_ad728d: _FakeRuntime (config, recreation_service) without the two services
```

**Revision 2 (2026-12-14, worktree at slice 3b's tracker commit `907bd894809c`):**

```
grep -n "_execute_sub_task_chain\(" src: cognitive_agent.py:3967 (chain, observation), 6259 (def), 6620 (full_chain, observation), 6702-6703 (execute_chain, observation, seed_results=triage_results)
read cognitive_agent.py:6259-6348: signature with seed_results (6264); docstring 6271-6273 (seeds = an earlier execution on this observation); no await before 6337; 6316-6319 rank/profile/manifest; 6330-6335 seeds tuple and seed_kwargs
read cognitive_agent.py:6432-6451, 6518-6620: routed chain sets _agent_rank at 6492 before triage executes at 6591; fallback 6613-6620 (_load_augmentation_skills at 6616, then the unseeded call)
read cognitive_agent.py:6640-6769: _COMM_ACTIONS 6641 (ward_room_reply); trigger load 6656-6689; seeded phase 2 6691-6704; undeclared scan 6728 (_action_markers_in)
grep count "seeds = tuple\(seed_results\)|BF-186: Thread rank, skill_profile, and crew manifest into chain context" cognitive_agent.py: 2 (one each)
read cognitive_agent.py:6114-6147: ward_room_notification chain; EVALUATE (6136) and REFLECT (6143) required=False; COMPOSE prompt_template="ward_room_response" (6130)
read cognitive_agent.py:3198-3228 (_compose_dm_instructions: hasattr-guarded), 6221-6251 (_refresh_boot_camp_relaxation: getattr/hasattr-guarded)
grep sub_task.py: can_execute 309-314 (required steps only); optional step with no handler skipped 592-600
read compose.py:40-56 (_should_short_circuit), 71-89 (_build_ward_room_compose_prompt -> get_step_instructions(agent_rank=context.get("_agent_rank"))), 616-680 (ComposeHandler picks the builder by prompt_template)
read standing_orders.py:29, 139-142 (set_skill_catalog), 531-555 (<available_skills>, <skill name="...">); grep cache: only _load_file and _build_personality_block (151, 231)
read skill_catalog.py:458-482 (get_descriptions: every activation, department and rank filter, agent_id rows)
read consensus/trust.py:250-262, 372-458 (TrustNetwork; record_outcome applies AD-558 dampening)
grep tests "set_skill_catalog": test_ad631_skill_effectiveness.py:127, 148 (sets, then restores None)
read tests/test_bf1016_one_decision_per_think.py:320-367 (seeded direct call at 358, fresh observation)
```

**Revision 5 (2026-12-14, worktree at slice 3b's tracker commit `fad3adc0dcd4`):**

```
grep -n "^def _advertises_triggers|^class CognitiveSkillCatalog|^from typing import|^logger" skill_catalog.py: 249, 255, 18 (TYPE_CHECKING), 981 (Any), 27
read commands_skill.py:17-42 (cmd_skill dispatches "loaded" with no try), 53-89 (P-CMD-1 anchor :78-84 as laid)
read tests/test_bf924_compilation_trust.py:37-75, 110-133, 190-320: _RuntimeWithUnreadableTrustNetwork 254-265 (property raises RuntimeError);
  finding-4 test 308-320 (decide through the guided path, which calls _decide_via_llm at cognitive_agent.py:2631)
read tests/test_skill_loaded_command.py:1-80 (cmd_skill, Console(file=buf, force_terminal=False, width=160))
grep -n "def _augmented|^def _switch|^_CHAIN_INTENT|^class _Query" tests/test_bf1062_s2_skill_paths_agent_overlay.py: 116-121 (_augmented), 90, 54, 124
read cognitive_agent.py:3866-4035 (decide: no-client return 3873; procedural 3928; chain gates 3953, 3980; _decide_via_llm 4013)
read cognitive_agent.py:4043-4212, 4490-4660 (speculation via getattr; augmentation load 4120-4123; generic user message; task composition 4498-4506)
read cognitive_agent.py:1808-1837 (_refresh_qualification_standing: ontology read inside try), 1866-1883 (_procedure_store hasattr; early None)
read cognitive_agent.py:5911-5932 (_should_activate_chain: no executor -> False), 411-413 (_CHAIN_ELIGIBLE_INTENTS)
read cognitive_agent.py:4929-4998 (agentic DM gate: direct_message only), 8538-8552 (_resolve_callsign: callsign set, no service read)
read cognitive_agent.py:10915-10932, 11817-11829 (generic user message: no service read); 9267-9348 (_build_temporal_context -> _build_crew_complement 9344)
read cognitive_agent.py:10509-10519 (_build_crew_complement: getattr(rt, 'ontology', None) outside a try)
grep -n "_build_crew_complement\(|_build_temporal_context\(" cognitive_agent.py: 9344, 9522, 10983 (DM), 11311 (WR), 11553 (proactive)
grep -n "_llm_client\s*=" cognitive_agent.py: 1466 (instance attribute from kwargs)
grep -n "call_count" llm_client.py: 3095 (MockLLMClient.call_count)
```

## 11. Absence Verified (2026-12-14)

```
CLAIM: no src code sets rank on an agent; department only on YeomanAgent
RUN:   grep "^\s+(department|rank)\s*[:=]" **/{cognitive_agent,agent,yeoman}.py ; grep "\.rank = |rank=Rank|profile\.rank\b" src
FOUND: yeoman.py:135 (class attribute); cognitive_agent.py locals only (2917, 2919, 2955, 2957, 3532, 3537, 6659, 6660,
       7577, 7578, 7587, 7589, 8648, 8649, keyword args 6563, 6665, 6736, 12750, 12779, 13078); src: issuer_rank kwargs
       (commands_procedure.py:218, counselor.py:2692, commands_directives.py:122, routers/crew.py:743, routers/procedures.py:92),
       acm.py:473 (read), crew_profile.py:578 (load)
HOLDS: yes (crew profile rank is loaded, never assigned by code)

CLAIM: the agent-side readers of an agent's department/rank attribute that feed skills are R1-R5 (and R6 in experience)
RUN:   grep "getattr\([a-z_]+, [\"'](department|rank)[\"']" src
FOUND: proactive.py:2027, 2975, 3028, 3060; runtime.py:4474, 4490; commands_skill.py:78, 79; finalize.py:1329, 1935;
       clinical_telemetry.py:365; communication_benchmarks.py:281; anchor_provenance.py:47; crew_verifier.py:1559, 1560;
       cognitive_agent.py:4206, 4229, 4502, 6284, 6317, 6451, 6492, 6505, 6659, 6660, 7587, 7588, 8648, 8649, 12001;
       crew_finalizer.py:1689, 1690, 2722, 2723; orientation.py:269; procedures.py:490; qualification_tests.py:683;
       retroactive_evolver.py:164, 165; spreading_activation.py:134; social_verification.py:410, 614
HOLDS: yes. The skill readers are 4206, 4229, 4502, 6317, 6492, 6659-6660, 8648-8649 and commands_skill.py:78-79. 6284/6451 feed
       _department (non-skill readers too: D6, section 8); 6505 and 12001 are the recall tier; the rest are anchors, workforce,
       records, finalizers and benchmarks, not catalog filters

CLAIM: _agent_rank has no reader outside R3 and the six step compositions
RUN:   grep "\"_agent_rank\"|\"_department\"|'_department'|\"_agent_id\"|'_agent_id'" src
FOUND: cognitive_agent.py:6317, 6492 (writers), 6559 (R3); compose.py:79, 206, 249; analyze.py:68, 250, 479; the _department and
       _agent_id hits (reflect.py:503, evaluate.py:411, 484, query.py, compose.py:149, 311, 672, analyze.py:602, others)
HOLDS: yes

CLAIM: no test pins the attribute reads or asserts a loader's department/rank call arguments
RUN:   grep "(find_augmentation_skills|find_triggered_skills|get_eligible_triggers)(\.assert|\.call_args|\s*=\s*MagicMock)" tests ;
       grep "_agent_rank|kwargs\.get\([\"']agent_rank|agent_rank[\"']\]" tests ; grep "\.(rank|department) = " tests
FOUND: first: nothing. second: hand-built chain contexts (test_ad644*, ad645, ad646*, bf186, bf187, bf189, bf907, ad1258, ad1260)
       and tool-context asserts (ad1129, ad423c, ad1213); test_cognitive_skill_596b.py:127, 237 (compose_instructions direct,
       proactive). third: agents setting attributes and driving R1 or R2: test_ad626:282-283, 474-475, 501-502, 522-523 (spec
       mocks, "*"/ensign skills), test_bf1062_s2:109-110 (edited here), test_cognitive_skill_596b.py:328 (rank None); the
       rest drive agentic or other subsystems
HOLDS: yes

CLAIM: no test asserts YeomanAgent skill filtering by "Bridge"
RUN:   grep "\.department == [\"']Bridge|YeomanAgent\.department|department.*\"Bridge\"" tests
FOUND: test_yeoman_agent.py:121 (asserts the attribute value only); test_ad683 (department summaries)
HOLDS: yes (the attribute is kept, D8)

CLAIM (Revision 2): the routed chain's phase 2 is the only seeded call of _execute_sub_task_chain in src
RUN:   grep "_execute_sub_task_chain\(" src
FOUND: cognitive_agent.py:3967 (no seeds), 6259 (def), 6620 (no seeds), 6702-6703 (seed_results=triage_results)
HOLDS: yes

CLAIM (Revision 2): no test pins the lines P-AGT-5 moves, and no test reads a rank around the seeded call
RUN:   grep "Thread rank, skill_profile|Pre-format memories for chain|if not seeds|getattr\(self, \"rank\", None\)" tests ;
       grep "tuple\(seed_results\)|read once before the chain runs|seed_kwargs|seed_results=" tests ;
       grep -c "_agent_rank|rank" tests/test_bf1016_one_decision_per_think.py ;
       grep "\[._agent_rank.\]\s*(==|is)|get\(._agent_rank.\)\s*(==|is)" tests
FOUND: first: nothing. second: test_bf1016_one_decision_per_think.py executor-level seeds (173-250) and the direct seeded call (358),
       test_ad1152 (an unrelated seed_results kwarg). third: 0. fourth: test_bf186_compose_standing_orders.py:85 (a hand-built context)
HOLDS: yes

CLAIM: the new names are free
RUN:   grep "read_skill_standing|_skill_standing|_StandingRuntime|test_bf1062_s4|bf-1062-s4|bf-1062-s3b|test_bf1062_s3b" (worktree, files)
FOUND: nothing (before these two files)
HOLDS: yes

CLAIM (Revision 5): the Revision 5 names are free
RUN:   grep "read_runtime_skill_standing|_OneUnreadable|_CommandRuntime" (worktree fad3adc0dcd4, files)
FOUND: nothing
HOLDS: yes

CLAIM (Revision 5): on T-G1d's path (decide, plain task intent, no executor, no procedure store) no read of
       runtime.ontology or runtime.trust_network sits outside a try, apart from the skill readers this slice changes
RUN:   grep "ontology|trust_network" cognitive_agent.py (every hit), then read each hit's function where it lies on the path
FOUND: 1825 (_refresh_qualification_standing, inside the try at 1821); 2838 (_check_procedural_memory's clamp: not reached,
       the store is absent, 1881-1883); 2918/2956, 3051, 3206, 3533, 6243, 6508, 7356, 9574 (promotion, chain, recall and
       other paths, not called from decide's generic branch); 9647 (_sensorium_ontology_baseline, inside the try at 9645);
       10516 (_build_crew_complement, NOT guarded, reached via _build_temporal_context only from 10983/11311/11553, the DM,
       Ward Room and proactive branches of _build_user_message, not the generic branch 11819-11829); 11855-12088,
       12597-13015 (recall and episode paths)
HOLDS: yes by reading; to be measured (T-G1d green at the base, section 5). 10516 is a latent unguarded read for the
       DM, Ward Room and proactive branches, outside this slice (F-S4-9)
```

**Not verified:**
- No test ran (no pytest while drafting, by instruction).
- That a routed chain runs with an agent whose `_runtime` is `_StandingRuntime` (two attributes, nothing else) is read from the chain's runtime reads, not run. They are all `getattr(..., None)` or `hasattr`-guarded (`:3200-3243`, `:6232-6247`, `:6484-6517`); `resolve_billet_clearance` with the stand-in ontology falls into the `try` at `:6500-6518`.
- The live vessel's catalog and crew were not read: 5b's per-member effect beyond the shipped catalog is the live check's to show.

## 12. Check again at build time (probes for the orchestrator)

- **Import path:** run red-first, focused and campaign with the worktree's `src` first (for example `PYTHONPATH=<worktree>/src`).
- **P1:** red-first of the new file is 18 red, 3 green as named (Revision 5). The side reds are exactly the 13 the Revision measured (item 3). **Measure first:** T-G1d's two cases at the base (section 5's premise); a red there is another unguarded read of that service on `decide`'s path, to report, not to widen into. An `AttributeError` on `_StandingRuntime` from the chain path means a runtime read that is not guarded: report it, and do not add attributes silently.
- **P2:** no nested `def` holds a `compose_instructions` call inside `_decide_via_llm` (T-X1 counts by innermost function). `grep -n "^        def \|^        async def " cognitive_agent.py` between 4037 and 4843 should show none around 4202-4506.
- **P3:** `ast.unparse(ast.parse("department, rank_val = _skill_dept, _skill_rank").body[0])` gives `department, rank_val = (_skill_dept, _skill_rank)` on the venv's Python (T-X1 pins that string).
- **Live:** section 5b, before the merge and after the merge with a restart.

## 13. Prior Art and Blind Spots

**Internal:** BF-263 (the live rank from trust, `cognitive_agent.py:3509-3537, 11988-12001`); AD-983b's panel resolution (`routers/agents.py:1221-1239`); AD-596b's proactive and onboarding resolutions; `resolve_agentic_identity` (AD-1213 line, strict, for authority, `agentic_dispatch.py:532-573`). It was not reused because it raises when any service is missing and requires a registry entry; the skill readers must degrade. S2 F1 and #2150 comment 7690625440. **External prior art:** skipped: ProbOS-specific plumbing. `docs/research/reference-projects.md` was not consulted (a BF slice).

**Blind spots:**
- `leadership-feedback`'s min-rank is not a catalog rank, so the rank filter never removes it (F-S4-4). The Captain may have expected this slice to restrict it.
- `TRUST_DEFAULT` equals `TRUST_LIEUTENANT` (0.5, `config.py:221-222`), so an agent with no trust record reads as a lieutenant, not an ensign. With AD-640's role-based initial trust, most crew start at or above lieutenant.
- The ontology and the static map disagree for `architect` (D6, F-S4-2).
- The Service Record can trail the live rank (F-S4-3).
- Onboarding's intent subscriptions are not refreshed on promotion (F-S4-7).
- (Revision 2) The routed chain's no-decision fallback runs the full chain again with the observation's `_eligible_triggers` from the routed chain's reading (`:6555-6568`; `_execute_sub_task_chain` does not rewrite it), while its compose rank is read afresh. The two differ only if trust moves during the triage. No trigger load follows in the fallback, so the list there is prompt text only. Considered, deferred: it existed before this slice (the list was static-map against an attribute rank), and the fallback is a second chain, not phase 2.
- (Revision 2) T-C5 moves trust through `s2._Trust` (a scores dict), not a real `TrustNetwork`. The rank read uses only `get_score`, and the real `record_outcome` applies AD-558 dampening (`trust.py:435-458`), whose exact score after one update I could not predict without a run. Round 1 F1 reproduced the defect with the real `VesselOntologyService` and `TrustNetwork`.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2150: the build prompt of slice 4: department from the ontology and rank from live trust for the skill loaders (Refs #2150)` (this file).
2. `#2150: the skill loaders read the crew member's department from the ontology and its rank from live trust, so a promotion counts from the next turn (Refs #2150)` (three `src` files, the doc, the two test helpers, the new test file).
3. `#2150: the tracker entries of slice 4 (Refs #2150)`.

If the Revision 5 repair lands as its own commit on the built head rather than inside commit 2: `#2150: the skill readers read each runtime service in its own guard, so an unreadable ontology or trust network costs one half and decide still runs (Refs #2150)` (the three `src` files, the doc line, the new test file, this file). Revision 5 took the `BF-` token out of the subjects of commits 1 and 3 (none may carry one).

PROGRESS.md entry:
```
**BF-1062 slice 4 (2026-12-14), #2150 -- the skill loaders take department from the ontology and rank from live trust.**
- **Cause.** No code sets `rank` on an agent, and only the Yeoman class sets `department`, so the augmentation and trigger loaders filtered by neither, and the ANALYZE trigger list filtered by a different source than the load it advertised.
- **Change.** One resolution (`skill_catalog.read_skill_standing`: the ontology's department, the rank from live trust) read afresh by each independent call through the agent's runtime (`read_runtime_skill_standing`, which reads each service in its own guard). The augmentation load, the routed chain (trigger list, trigger load, the rank the chain-step compositions read; one reading per turn, its phase 2 included), the rank of the one-shot compositions and `/skill loaded` use it. A missing, failing or unreadable service filters by nothing on that half, and no caller fails on it. Nothing is stored on the agent; the Yeoman's attribute is no longer read by a skill reader.
- **The Captain sees.** With the shipped skills, nothing: all four are for every department, and `leadership-feedback`'s `lieutenant_commander` is not a catalog rank (finding recorded). A skill the vessel holds for one department, or above a rank, now reaches only that department or rank, and a promotion counts on the next turn. `/skill loaded` shows the department and rank the loader uses. The live check in the slice's prompt lists the effect per crew member, read-only.
- Tests `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py` (19; 21 collected). Slice 2's `_crew` and the `/skill loaded` test's runtime now supply the two services.
```

**PROGRESS.md, slice 2's entry:** in its "The Captain sees" line, the sentence slice 2 wrote about a skill switched On is replaced, by the two blocks below that the tracker tooling reads. The old text is slice 2's sentence as its tracker commit lays it (after slice 2's review repairs, which state the Yeoman exception). If slice 2's entry is not yet in `PROGRESS.md` when this slice lands, make the change in slice 2's tracker commit instead.

PROGRESS.md replace (old):
```
A skill switched On shows no change on these paths today, except for the Yeoman: no code sets a rank on a live agent and only the Yeoman has a department, so these paths already load every matching skill for every other crew member, and a skill switched On outside the Yeoman's department is added for the Yeoman (separate finding).
```

PROGRESS.md replace (new):
```
A skill switched On loads on these paths outside the crew member's department or above its rank (since slice 4, which reads both from the ontology and live trust).
```

DECISIONS.md entry:
```
### BF-1062 slice 4 -- skill readers read department and rank live, never store them (2026-12-14, #2150)
- **The rule.** An agent's skill readers take its department from the ontology and its rank from live trust (`read_skill_standing`), read afresh by each independent call. Each service is read off the runtime in its own guard (`read_runtime_skill_standing`); each half that cannot be read, whether its service is missing, its attribute read raises or its answer is malformed, filters by nothing, never refuses, and no caller fails on it. No department or rank attribute on an agent is read for skills. The routed chain reads once and gives the answer to all its readers, its phase 2 included: a seeded continuation keeps the reading its triage ran under.
- **Rejected.** A method on `CognitiveAgent` (spec-mock tests bind single methods); changing `_department` or `compose_instructions`' department (they also select prompts and department orders); the static map as a fallback for a missing ontology (a narrowing where the loaders filtered by nothing); converging the panel, proactive and onboarding copies now (follow-up).
```

**The PR:** for example `#2150 slice 4: the skill loaders take department from the ontology and rank from live trust` (no `BF-` token, in case the title becomes a squash subject). Body: `Refs #2150`, what it proves (among it: the routed chain's phase 2 composes on the turn's one reading, even when trust moves mid-turn, T-C5; a runtime whose ontology or trust network cannot be read costs only that half, and the augmentation load, `/skill loaded` and `decide` still finish, T-G1a..e and the BF-924 finding-4 test), the focused result, the red-first count, the campaign record, the gate receipt, and the live check's before-and-after output if the Captain ran it.

## 15. Follow-ups (recorded, not filed)

- **F-S4-1:** converge `_rank_dept_for_agent` (`routers/agents.py:1221-1239`), the proactive block (`proactive.py:2742-2750`) and onboarding (`agent_onboarding.py:225-234`) on `read_skill_standing`. One call each, no behaviour change (DRY).
- **F-S4-2:** `compose_instructions` resolves department from the static map (`standing_orders.py:484`), for the skill list and the department standing orders, and the static map disagrees with the ontology for `architect` (science vs bridge). Decide whether the composed department follows the ontology.
- **F-S4-3:** the Service Record filters and shows the crew profile store's rank (`acm.py:466-473`), which no code updates. Decide whether it shows the live rank, as the panel does.
- **F-S4-4 (data, for the Captain):** `config/skills/leadership-feedback/SKILL.md:12` declares `probos-min-rank: lieutenant_commander`, which is not a catalog rank (`skill_catalog.py:30-35`). It is treated as ensign, and `/skill validate` would flag it (`commands_skill.py:307`). Which rank should it require?
- **F-S4-5:** `/skill loaded` still omits the switch (S2 F3), though it holds the agent id.
- **F-S4-6:** the Yeoman's `department = "Bridge"` differs in case from the ontology's `bridge`. Its non-skill readers (workforce, records search) and `tests/test_yeoman_agent.py:121` keep it as is.
- **F-S4-7:** onboarding subscribes an agent's intents once, from its rank at wire time (`agent_onboarding.py:225-247`). A promotion adds no higher-rank discovery intents until a re-wire.
- **F-S4-9 (Revision 5, for the orchestrator to weigh; number by the BF rule if filed):** `_build_crew_complement` reads `getattr(rt, 'ontology', None)` outside its `try` (`cognitive_agent.py:10516`), so a runtime whose `ontology` property raises fails the DM, Ward Room and proactive prompt builds (through `_build_temporal_context`, `:9344`). It is not a skill reader and is out of this slice; the same shape BF-924 finding 4 met for `trust_network`.
- **F-S4-8 (new finding for the orchestrator to file; number by the BF rule at filing):** the recall-tier resolution in the routed chain reads `getattr(self, "rank", None)` (`cognitive_agent.py:6505`), which is `None` live, while the one at `:11988-12001` derives the live rank (BF-263). It is not a skill reader and is out of this slice.

## Revision (2026-12-14, build time, by the orchestrator: measured results, corrections and a re-anchoring; no design change)

Measured by the orchestrator on 2026-12-14 on scratch checkouts of the repaired batch A head (`90dabf35`: slices 1 to 3 on main `5227abd0`, with slices 2 and 3 repaired after their first review round) plus slice 3b, one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked. The red-first, side-file, green and focused runs were made on both that head and the batch A head before its repair (`a7279d7a`) with the same results; the campaign was run on the earlier head only. The repair changes text only (slice 2's docs paragraph and test docstring, which this slice's fourth and fifth blocks anchor on), and the files this slice emits are byte for byte the same on both bases.

1. **The oracle, as laid** (after slice 3b): 16 edits and one new file in 7 files (the oracle prints "17 edits (1 new files)"): `docs/development/capability-affordance-layer.md` +6 -5; `src/probos/cognitive/cognitive_agent.py` +36 -17; `src/probos/cognitive/skill_catalog.py` +43; `src/probos/experience/commands/commands_skill.py` +9 -3; `tests/test_bf1062_s2_skill_paths_agent_overlay.py` +42 -8; `tests/test_skill_loaded_command.py` +6 -7; the new test file 378 lines. Applied together with slice 3b's blocks, in either order, the emitted files are identical.
2. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`cognitive_agent.py` 139 and 19, `skill_catalog.py` 6 and 0, `commands_skill.py` 1 and 0, the two edited test files 0 and 0) and 0 and 0 on the new test file; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first, run.** The new file against the parent's `src/`: **12 failed and 1 passed** of 13 (T-N1 passes), as section 5 says. **The side reds are 13, not 14.** With the contract's test edits laid on the base `src/`: 8 fail in `test_bf1062_s2_*`, 4 in `test_bf1062_s3_*` and 1 in `test_skill_loaded_command.py`. The fifth slice 3 test that section 5 names, `test_trigger_list_on_after_off_returns_the_skill` (T-T2), passes at the base with the edited helper: the base then filters the list by department `unassigned`, so the science skill is absent after the switch Off, and the grant that follows adds it back, so both of its assertions hold. Where section 5, acceptance criterion 2 and P1 say 14, they mean 13.
4. **The mutation campaign, run** with the new file, `tests/test_bf1062_s2_skill_paths_agent_overlay.py`, `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` and `tests/test_skill_loaded_command.py` for each mutant (control: 55 passed). All 17 mutants (M1-M12, M13a-c, M14, M15) are killed. For all but M10 every named kill test fails. **M10** (P-AGT-8 back to the attributes) is killed by 8 tests, among them T-C1, T-C2, T-C3 and T-X1; T-C4, which the table also names, passes under M10: with no services the resolution and the attributes both give no filter, so the list and the load agree either way. The table's entry for M10 is corrected: killers T-C1, T-C2, T-C3, T-X1 and four others.
5. **The focused command (section 5)**, at `-n 0`: **359 passed, 54 warnings in 46 s** (its 16 test files; the same count on the batch A head before its repair).
6. **Form.** The oracle reads a label line before each block: section 6's fourth and sixth blocks now carry `**P-DOC-1**` and `**P-T3-1**` (they were in the headings only). The two tracker entries of section 14 are laid as plain fenced blocks after the lines `PROGRESS.md entry:` and `DECISIONS.md entry:`, the form the tracker tooling reads, and the paragraph about slice 2's entry is two fenced blocks (`PROGRESS.md replace (old):` and `PROGRESS.md replace (new):`); the old text is slice 2's sentence as its tracker commit lays it. Their words are unchanged.
7. **The base.** Slice 2's review round 1 corrected its docs paragraph and its test docstring to the Yeoman exception. Section 6's fourth and fifth blocks (P-DOC-1 and P-T2-1) now search for that repaired text (the docs block is 6 lines, was 4; the docstring block 4 lines, was 3); their REPLACE texts are unchanged.

**Unchanged:** every decision, every `src/` block, the test functions, the acceptance criteria apart from the side-red count (13), and the mutation table apart from M10's killers.

## Revision 2 (2026-12-14, by `claude-architect`: the repair of round 1's F1, P2)

**The finding.** The routed chain's phase 2, `_execute_sub_task_chain(execute_chain, observation, seed_results=triage_results)` (`:6702-6704`), read the standing again. If trust moved during the triage, COMPOSE listed skills for a different rank than ANALYZE was shown, which broke D4.

**Design.** A seeded call does not read; it keeps the `_agent_rank` the routed chain set, `None` included. An unseeded call (the decide path `:3967`, the no-decision fallback `:6620`) reads afresh. Why this form, and the two options rejected (a snapshot keyword with a sentinel; a marker key): D4's "Form chosen" list.

**What changed:**
- D4 (one resolution per routed turn, phase 2 included; the fallback's consistency; the options weighed) and D5 (the count). Section 2's bullet on `_execute_sub_task_chain`.
- P-AGT-5 now spans `:6316-6335`. `seeds = tuple(seed_results)` moves above the rank line, and the read sits under `if not seeds:`. The BF-1016 comment names the rank as a reader of the tuple. No other `src` block changed.
- P-DOC-1's REPLACE says "read afresh for each turn (the steps of one routed chain share one reading)" and "counts from the next turn", in place of "on every call" and "next call". The block's REPLACE grows by one line (doc +7 -6).
- The new test file gains T-C5, `test_phase_two_composes_on_the_routed_chain_s_one_reading`, with its helpers `_TriagedThenPromoted`, `_Composing`, `_turn` and `_commander_skills`. `_observation()` is pulled out of `_chain` (same dict, same behaviour), and three imports are added (`re`, `standing_orders`, `_build_ward_room_compose_prompt`). T-C5 sets the module skill catalog and restores `None` in a `finally`, as `test_ad631_skill_effectiveness.py:127,148` does.
- Counts: 14 functions, 14 cases. Red-first is 13 red (2 `ImportError`, 11 `AssertionError`) and 1 green; the side reds stay 13. The mutation table adds M16 (killer T-C5), for 18 mutants, with M12 and M16 to rerun. M12's parenthetical now says it is the unseeded read that no behaviour test drives.
- Acceptance criteria 2 and 4, and P1, carry the new counts; criterion 2 and P1 also carry the Revision's 13 side reds. The focused command adds `tests/test_bf1016_one_decision_per_think.py`.
- Section 4 adds that file's row. Section 5 adds T-C5's row and its proof bullet. Sections 10 and 11 add the Revision 2 evidence, and section 13 adds two blind spots. In section 14, the PROGRESS entry's count and one clause, the DECISIONS rule's last sentence and the PR body change.

**Not run:** no test (by instruction). T-C5's red at the base and its kill of M16 are predictions from the code read (section 10, Revision 2), to be confirmed by the red-first run and the campaign.

## Revision 3 (2026-12-14, by the orchestrator, on the amended contract: one correction to T-C5 and the results measured)

Measured on scratch checkouts of main `c47b0f51` (the merge of slices 1 to 3) plus slice 3b plus this slice's emit, one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked.

1. **A correction to T-C5's premise.** The first run of the amended contract failed T-C5 on its own premise: `_turn` asserted that the decision's `llm_output` equals COMPOSE's text. It is empty, because the chain's optional REFLECT step has no handler in this rig and an unregistered optional step returns an empty successful result (`sub_task.py:597-607`), which the decision builder prefers over COMPOSE's output (`cognitive_agent.py`, "prefer REFLECT > COMPOSE"). The assertion now reads `assert decision is not None and compose.rank != "not reached"`: COMPOSE's own record says it ran. Nothing else in the test changed. The red-first run then failed T-C5 for the reason section 5 predicts, `(None, None) == ('ensign', 'ensign')`.
2. **The oracle, as laid** (after slice 3b): 16 edits and one new file in 7 files (the oracle prints "17 edits (1 new files)"): `docs/development/capability-affordance-layer.md` +7 -5; `src/probos/cognitive/cognitive_agent.py` +45 -20; `src/probos/cognitive/skill_catalog.py` +43; `src/probos/experience/commands/commands_skill.py` +9 -3; `tests/test_bf1062_s2_skill_paths_agent_overlay.py` +42 -8; `tests/test_skill_loaded_command.py` +6 -7; the new test file 470 lines (the first Revision's numbers for `cognitive_agent.py` (+36 -17), the docs (+6 -5) and the new test file (378 lines) are superseded).
3. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`cognitive_agent.py` 139 and 19, `skill_catalog.py` 6 and 0, `commands_skill.py` 1 and 0, the two edited test files 0 and 0) and 0 and 0 on the new test file; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
4. **Red-first, run.** The new file against the parent's `src/`: **13 failed and 1 passed** of 14 (T-N1 passes), as section 5 says; the side reds are the 13 of the first Revision (8 in `test_bf1062_s2_*`, 4 in `test_bf1062_s3_*`, 1 in `test_skill_loaded_command.py`); against the head the new file passes 14.
5. **The mutation campaign, run on the amended overlay** with the new file, `tests/test_bf1062_s2_skill_paths_agent_overlay.py`, `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` and `tests/test_skill_loaded_command.py` for each mutant (control: **56 passed**). All 18 mutants (M1-M12, M13a-c, M14, M15, M16) are killed, every named kill test failing except as follows: **M10** is killed by 9 tests and T-C4, which the table also names, passes under it (as in the first Revision); **M16** (the guard dropped) is killed by T-C5 alone (1 failed), as the table says; M12 is killed by T-X1 alone (1 failed).
6. **The focused command (section 9)**, at `-n 0`: **376 passed, 55 warnings in 41 s** (its 17 test files: the first Revision's 359, plus T-C5, plus the 16 cases of `tests/test_bf1016_one_decision_per_think.py`).

**Unchanged:** every decision, every `src/` block, every test function apart from T-C5's one assertion, and the acceptance criteria apart from the numbers above.

## Revision 4 (2026-12-14, by the orchestrator, after review round 2: one correction to three summaries and one docstring; text only)

**The finding.** Round 2 (a delta review of Revision 2's amendment, the Diff Reviewer, gpt-6.1-sol) found F2 (P3, ordinary reach, a regression of the amendment): three generic summaries still promised freshness on the next call. They were section 2's closing sentence ("each call reads the current trust: a promotion counts from the next call"), the first proof bullet of section 5 ("a promotion counts from the next call") and the second commit subject of section 14. By D4 the seeded continuation of the routed chain keeps the routed chain's reading, so for a promotion during ANALYZE it is the next turn that counts, not the next call. The reviewer's probe on the real ontology and trust network showed the intended behaviour: trust moved during ANALYZE, ANALYZE and COMPOSE stayed on `ensign`, and the next turn read `commander`.

**What changed (text only).** Section 2's sentence, section 5's bullet and section 14's commit subject now say "the next turn", with the distinction that an independent call reads afresh and the steps of one routed chain share one reading. The module docstring of the new test file (section 6, the first lines of its block) said "on every call"; it now says "on each independent call (a routed chain's steps share one reading)", so it no longer reads against the list of readers below it (the block keeps its 472 lines). The function-level statements stay as they are: `read_skill_standing` and `_skill_standing` read on every call they are given (round 2 found them accurate), and the tests named after the next call of the augmentation load and the next run of the routed chain keep their names.

**One count corrected.** Revision 3, item 2, gives the new test file as 470 lines. The file the oracle lays has 472 (the oracle prints "lines 472", and `git diff --numstat` of the slice's change commit says 472); every other line count and every `+`/`-` count of that item is as measured.

**Unchanged:** every decision, every `src/` block, every test function and every number of the first three revisions.

## Revision 5 (2026-12-14, by `claude-architect`: the repair of the gate's G1, P2; decided "continue" at the round-three brake)

**The finding.** The broad gate b20b-a (exit 1, one failure of 61,978): `tests/test_bf924_compilation_trust.py::test_a_runtime_whose_trust_network_cannot_be_read_is_held_to_level_2_and_warned`. A runtime whose `trust_network` property raises must not fail `decide` (BF-924 finding 4). At the v8 head `decide` reached `_decide_via_llm` and `_skill_standing`, whose `getattr(runtime, "trust_network", None)` sat outside `read_skill_standing`'s per-half `try` blocks and raised; `/skill loaded` made the same two reads. Run alone: the head failed 1 and passed 18 in that file, the parent passed 19.

**Design (holds).** The two attribute reads move into the guard they belong to: a new `skill_catalog.read_runtime_skill_standing(runtime, *, agent_type, agent_id)` reads `ontology` and `trust_network` each in its own `try` (a raise makes that service `None` and is logged at debug; a `None` runtime gives `(None, None)` and logs nothing), then calls `read_skill_standing` unchanged. `_skill_standing` and `/skill loaded` both call it. D1 and D2 now say where the attribute reads sit. No other decision moves; the agent's own attributes (`_runtime`, `agent_type`, `id`) stay unguarded.

**What changed:**
- Section 6: P-CAT-1's REPLACE adds `read_runtime_skill_standing` after `read_skill_standing`; P-AGT-1's REPLACE gives `_skill_standing` a one-call body; P-CMD-1's REPLACE calls the new function with `runtime`; P-DOC-1's last sentence says "missing or unreadable" (same line count). Every SEARCH is unchanged, so each still occurs once in the base `fad3adc0dcd4`. The six `_skill_standing(self)` call sites are unchanged (T-X1 pins them).
- The new test file: imports (`io`, `logging`, `SimpleNamespace`, `pytest`, `Console`, `MockLLMClient`, `cmd_skill`), a docstring bullet, the local `_OneUnreadable` (BF-924's raising-property shape, not imported) and `_CommandRuntime`, and five functions: T-G1e (the runtime reader's unit test: `None`, a bare object, both services, each one unreadable, and the two debug messages), T-G1a, T-G1b, T-G1c (two cases) and T-G1d (two cases; `decide` with a `MockLLMClient` on a plain task intent, the cheapest honest form the file's rig allows, without the BF-924 store rig).
- Counts: 19 functions, 21 cases. Red-first against the parent: 18 red (3 `ImportError`, 15 `AssertionError`), 3 green (T-N1, T-G1d x2); the side reds stay 13. Against the v8 head: the 7 new cases red, the 14 earlier green.
- Section 7: M7 and M14 rerun (their blocks changed; M14 gains T-G1c as a killer); M17-M20 added: 22 mutants. The campaign's test set adds the BF-924 file.
- Sections 2, 3 (D1, D2, D3), 4 (the BF-924 row), 5 (rows, premises, a proof bullet), 9 (criteria 2-5; the focused command adds `tests/test_bf924_compilation_trust.py`: 18 files), 10 and 11 (Revision 5 evidence, including the absence claim behind T-G1d), 12 (P1), 14 and 15 (F-S4-9).
- Section 14: the PROGRESS entry's "Change" line and test count, the DECISIONS rule's first two sentences and the PR text, so each states exactly when the standing is read (an independent call reads afresh; the routed chain's seeded continuation keeps its reading) and that an unreadable service costs one half. Commits 1 and 3 lose the `BF-` token from their subjects; a subject is given for the repair if it lands as its own commit.

**Check first (not run):** T-G1d's two cases must be green at the base. That rests on reading `decide`'s generic path (section 11's last claim). A red there means another unguarded read of that service on the path, outside this slice: report it and narrow T-G1d as section 5 says. F-S4-9 records the one such read found on the DM, Ward Room and proactive branches (`_build_crew_complement`, `:10516`).

## Revision 6 (2026-12-14, by the orchestrator, on the repaired contract: the results measured)

Measured on 2026-12-14 on scratch checkouts of main `c47b0f51` (the merge of slices 1 to 3) plus slice 3b plus this slice's emit (contract v9), one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked. Another lane's gate was running on the host.

1. **The oracle, as laid** (after slice 3b): 16 edits and one new file in 7 files (the oracle prints "17 edits (1 new files)"): `docs/development/capability-affordance-layer.md` +7 -5; `src/probos/cognitive/cognitive_agent.py` +44 -20; `src/probos/cognitive/skill_catalog.py` +78; `src/probos/experience/commands/commands_skill.py` +7 -3; `tests/test_bf1062_s2_skill_paths_agent_overlay.py` +42 -8; `tests/test_skill_loaded_command.py` +6 -7; the new test file 604 lines. These supersede the numbers of Revision 3 and 4 for `cognitive_agent.py` (+45 -20), `skill_catalog.py` (+43), `commands_skill.py` (+9 -3) and the new test file (472 lines).
2. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`cognitive_agent.py` 139 and 19, `skill_catalog.py` 6 and 0, `commands_skill.py` 1 and 0, the two edited test files 0 and 0) and 0 and 0 on the new test file; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **The check Revision 5 asked for.** T-G1d's two cases are green at the base: the red-first run gave 18 failed and 3 passed, the three being T-N1 and T-G1d's two cases. The 13 side reds are as before (8 in `test_bf1062_s2_*`, 4 in `test_bf1062_s3_*`, 1 in `test_skill_loaded_command.py`). Against the v8 head's `src` (the head of the red gate) the new file fails 7 cases (T-G1a, T-G1b, T-G1c twice, T-G1d twice, T-G1e) and passes 14; against this head it passes 21.
4. **The mutation campaign, run** with the new file, `tests/test_skill_loaded_command.py`, the slice 2 and slice 3 test files and `tests/test_bf924_compilation_trust.py` for each mutant (control: 82 passed). All 22 mutants are killed, and every named kill test failed except as in Revision 3 (M10 is killed by 9 tests; T-C4, which the table also names, passes under it). M7 and M14 were rerun on the new blocks, and M15 too, because its anchor (the body of `_skill_standing`) changed with P-AGT-1 (killed by T-A2 and T-C2). M17 is killed by 5 tests, among them the BF-924 test, M18 by 4, M19 by 5 and M20 by 2 (T-G1c, both cases), each exactly the tests the table names.
5. **The focused command (section 9)**, at `-n 0`: **402 passed, 61 warnings in 60 s** (its 18 test files: Revision 3's 376, plus the 7 new cases, plus the 19 cases of `tests/test_bf924_compilation_trust.py`).

**Unchanged:** every decision, every `src/` block of Revision 5, every test function, and the acceptance criteria apart from the numbers above.
