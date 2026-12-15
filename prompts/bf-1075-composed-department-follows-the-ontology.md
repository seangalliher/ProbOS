# BF-1075: the department a composition uses follows the ontology: the architect is a Bridge officer in the static map and its seed profile, and the two architect-only sections of the Science protocols move into its own standing orders (#2143 J3)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1075 (allocated on #2143, comment 7724092772, for wave 4 slice A = J3). `prompts/bf-1075*` and `tests/test_bf1075*` match nothing on this base and `git log --all -i --grep=BF-1075` is empty (section 11). AD ceiling for the record: AD-1431 (`scripts/ad_ceiling.py`, GitHub issue titles); no AD is allocated here.

**Base:** `c8139984a25d` (main `312bbe1bb890` plus wave 2, BF-1069 to BF-1071, plus wave 3, BF-1072 to BF-1074). Wave 4 builds on the merged result of both; none of the files of section 6 is touched by waves 2 or 3 (probe 2). Siblings on the same base: BF-1076 (J7: `cognitive/yeoman.py`, `runtime.py`, `proactive.py`, `tests/test_yeoman_agent.py`) and BF-1077 (B1: `workforce.py`, `routers/workforce.py` and tests) share no file with this slice. The only file a sibling could plausibly also touch is `src/probos/cognitive/standing_orders.py` if BF-1076 edits the `yeoman` entry (`:74`); no SEARCH below contains `:74` (the three pairs sit at `:38-40`, `:50-53`, `:71-73`).

**Status:** ready to build. **Dependencies:** none. **Estimated tests:** one new file, `tests/test_bf1075_composed_department_follows_the_ontology.py`, 6 functions / 9 cases; six existing functions edited in four files (`test_standing_orders.py` 1, `test_ad429e_dict_migration.py` 1, `test_ad893_standing_orders_api.py` 2 plus a comment, `test_ward_room_identity_keys.py` 2; the last two found at build time, Revision 1).

**Shared contracts changed (each consumer in section 4):**
1. The value `standing_orders.get_department("architect")` returns (`"science"` -> `"bridge"`): every map reader in `src` (section 4 table A), about 20 sites.
2. The seed profile value `department` of `config/standing_orders/crew_profiles/architect.yaml` (`"science"` -> `"bridge"`): `CallsignRegistry` and its readers (table B).
3. Standing-orders text every agent of a type reads: `config/standing_orders/science.md` (read by scout, data_analyst, systems_analyst, research_specialist, emergent_detector, codebase_index, and by the architect until this slice) loses two sections and one name; `config/standing_orders/architect.md` (read by the architect) gains the same two sections verbatim.

No event payload, persisted schema, config field or API shape changes. One persisted VALUE changes going forward: new Ward Room episode anchors of the architect carry `bridge` (blind spot B2).

## 1. Problem

`compose_instructions` (`src/probos/cognitive/standing_orders.py:447-563`) takes the department from the static map when its caller passes none (`:484` `dept = department or get_department(agent_type)`), and uses it four times: the identity line of the personality block (`:485`, built at `:258` and `:271-272`), the department tier (`:500-503`, file `{dept}.md`, heading `## {Dept} Department Protocols`), the runtime directives (`:522` `get_active_for_agent(agent_type, dept)`) and the skill list (`:533-537` `get_descriptions(department=dept, ...)`). No crew composition passes a department: the three `CognitiveAgent` sites (`cognitive_agent.py:4220-4228`, `:4243-4251`, `:4516-4524`), the six chain-step sites through `get_step_instructions` (`sub_tasks/compose.py:81`, `:202`, `:246`; `sub_tasks/analyze.py:63`, `:246`, `:476`) and `code_reviewer.py:85`, `copilot_adapter.py:490`; only `swe_harness/native_builder.py:244-248` passes `department="engineering"`.

The map (`:40-75`) has `"architect": "science"` (`:52`). The ontology assigns `architect` to post `first_officer` (`config/ontology/organization.yaml:379-380`), whose department is `bridge` (`:35-37`). The comparison of the whole map against the ontology, re-run on this tree (section 10): the ontology has 16 assignments (`organization.yaml:379-442`); for 15 the map gives the ontology's department; only `architect` differs. So the architect composes the Science protocols, a Science identity line ("department chief of Science department"), science-targeted directives and a science-filtered skill list, while every ontology-first reader (proactive, the Ward Room router, the directive commands, tool authority in `agentic_dispatch.py:556`, onboarding, crew enrollment, the crew router) and the BF-1062 skill readers already treat it as Bridge.

Sources that still say science for the architect, on this tree:
1. `config/standing_orders/crew_profiles/architect.yaml:3` `department: "science"` -- the only one of the 15 seed profiles with an assignment that disagrees with the ontology (`^department:` over `crew_profiles/`, section 11 A7). Readers: `CallsignRegistry.load_from_profiles` (`crew_profile.py:737-739`) and `resolve` (`:765`), which feed the agent profile API (`routers/agents.py:240-242`, then `:252` the seed itself) and the shell's 1:1 session (`experience/commands/session.py:54`); and `_build_personality_block`'s fallback (`standing_orders.py:258`), which is dead for the architect once the map answers. **It would disagree with the new composed department** (the HXI profile and the shell session would show Science while the protocols say Bridge), so this slice changes it (D2).
2. `src/probos/startup/fleet_organization.py:199-206`: the `science` PoolGroup holds the `architect` pool (startup phase 3, scaler exclusion, pool grouping). It is a pool grouping, not a department reader of any composition; changing it moves the architect's startup phase (the bridge group is phase 1, `:223`). Left as is (F1).
3. `src/probos/cognitive/yeoman.py:532-539` `DELEGATION_MAP["science"] = "Number One"`: the Yeoman's keyword fallback sends science requests to Number One. This is consistent with the documented dual hat (the architect is "First Officer (also Chief Science Officer)", `docs/agents/inventory.md:30`; `docs/development/roadmap.md:113`; the `chief_science` post `organization.yaml:149` has no assignment, and `ontology/graph_snapshot.py:104-106` walks Science crew up to the dual-hatted first officer). It reads no department. Left as is; it is BF-1076's file.

Text sources: `architect.md:3` "You are the Chief Science Officer and First Officer." (kept: it states the dual hat, D4); `science.md:3` lists the Architect among the Science agents (edited); `cognitive/architect.py:3` and `:48` docstrings say "Science team" (sealed module, `config/sealed_modules.yaml:18`; F2); `docs/architecture/substrate.md:41` lists the pool group (true, unchanged).

## 2. Solution

The ontology wins (decided in the wave plan, #2143 comment 7722303623). The static map moves `architect` from its Science group to its Bridge group (`"architect": "bridge"`); the architect's seed profile says `bridge`; the two sections of `science.md` that describe only the architect's own work move verbatim into `architect.md`, so the architect keeps them and the other Science agents stop reading them. One new test file pins the map to the ontology for every assignment and every type-specific seed profile (15 of the 16 assigned types have one; the Yeoman has none and reads the default profile, whose department is empty) to it, and crosses the composition seam (department tier, identity line, directives, skill list).

**Map entry vs reading the ontology in `compose_instructions`** (the item left it open):
- **Map entry (chosen).** Changes the answer of every map reader for `architect` (table A): the map-only readers move from science to bridge, which is what the ontology-first readers already answer. `get_order_tiers` (`:164-203`) and the standing-orders API (`routers/agents.py:1739-1745`) keep showing the same department file that the composition reads, because both read the same map. Enough because, after it, the map gives the ontology's department for all 16 assignments, and T1 fails the day they part again.
- **Ontology in `compose_instructions` (rejected).** `standing_orders` holds no runtime; it would need a sixth module-level setter (`set_ontology`, beside `:133-148` and `:332-353`), and every map-only reader of table A would keep answering science, so the composed department would disagree with `get_order_tiers`, the standing-orders API, the Ward Room anchors and the self-facts unless each were changed too. More code for a less consistent result.
- **Retire the map (rejected).** Its own comment (`:37`) defers that until the ontology is mandatory; the no-ontology paths (`ward_room/channels.py:81-87`) and the dynamic designs (`register_department`, `:83-88`) still use it.
- **A type both lack** (neither the map nor the ontology lists it): unchanged by either design. `get_department` returns `None`, so no department tier, the personality block falls back to the seed profile's department (`:258`; `_default.yaml:3` is empty), directives get `None`, and the skill list is not filtered by department (`skill_catalog.py:457` `if department:`). T6 pins it.

Rejected heavier designs: a census test over every reader of table A (the readers are unchanged code; T1 pins their common source); moving the generic Science sections (Analytical Pyramid, Analytical Standards, Cross-Department Coordination, Research Output) into `architect.md` as well (they are department-wide, not architect work; D4 and F3 record the dual-hat question).

## 3. Decisions

- **D1 (decided in the wave plan).** `architect: "bridge"` in the static map; the "Architecture Review" bullets move from `science.md` into `architect.md`.
- **D2 (this contract, inside the envelope).** `crew_profiles/architect.yaml` says `bridge` too. Same fact, same rule (the ontology wins); without it the agent profile API and the shell session keep showing Science for Number One while the protocols say Bridge. One data line, reversible; no test pins the old value (section 11 A1).
- **D3 (this contract, inside the envelope).** "Context Budget Awareness" (`science.md:34-38`) moves with "Architecture Review". Its four numbers are the architect's own design pipeline and nobody else's: 8 LLM-selected files (`cognitive/architect.py:319`), 12 with imports (`:348`), the 2000-line budget (`:354`), the 300-line file cap (`:365-366`); `source_budget` occurs in no other `src` file (A8). Both sections move verbatim, em dash included.
- **D4.** `architect.md:3` ("Chief Science Officer and First Officer") stays: the dual hat is the documented design (`docs/agents/inventory.md:30`). The architect stops reading the generic Science protocols; whether a dual-hatted billet should compose two department tiers is F3.
- **What the Captain sees (flagged so the Captain can overrule).** Number One's composed protocols change from Science to Bridge (`bridge.md`: Ship's Computer identity, command protocol, counselor protocol), and its identity line reads "department chief of Bridge department" (the seed `role: "chief"` is unchanged). Its skill list and its runtime directives are now picked by `bridge`: no shipped skill is department-specific (all four declare `"*"`, A2), so the shipped skill list is the same; a directive the Captain targeted at the Science department no longer reaches Number One, one targeted at the Bridge does (B3). The agent profile and the shell session show Bridge. Number One keeps the Architecture Review and Context Budget text in its personal orders; the other Science agents no longer read those two sections. Ward Room subscriptions do not change: as a bridge officer reporting to the Captain it already joins every department channel (`startup/communication.py:568-574`). Tool authority does not change: its department is already the ontology's (`agentic_dispatch.py:556`, `agent_onboarding.py:569-571`).

## 4. Consumers (by enumeration; section 11 shows the commands)

**Table A: readers of `get_department` / `_AGENT_DEPARTMENTS` in `src`** (`get_department\(|_AGENT_DEPARTMENTS|register_department\(` over `src`, plus an import-resolving AST scan for the alias `get_department as _get_dept`; Revision 2).

| Reader | Order | What changes for the architect |
|---|---|---|
| `standing_orders.py:484` (compose), `:183` (`get_order_tiers`) | map only | the subject of this slice: Bridge tier, identity, directives, skills; the personnel tier view shows `bridge.md` |
| `routers/agents.py:1743` (standing-orders API, AD-893) | map only | `department: "bridge"` and the Bridge tier |
| `experience/commands/commands_tool_access.py:262` | map only | the shell's permission check now uses the department live authority already uses |
| `ward_room/_helpers.py:23` (`resolve_author_department`, AD-567g anchors) | map only | new episode anchors of the architect's posts carry `bridge` (B2) |
| `cognitive/cognitive_agent.py:6305`, `:6480` (`observation["_department"]` when no `department` attribute) | map only | `bridge` |
| `cognitive/cognitive_agent.py:8630` (self-facts when no birth certificate) | map only | `bridge` |
| `cognitive/orientation.py:250`, `cognitive/domain_tests.py:47` | map only | `bridge` |
| `cognitive/behavioral_metrics.py:316`, `:438`; `cognitive/emergence_metrics.py:557-558` | map only, called with author ids | an id is not a map key; only a bare-type author changes |
| `startup/communication.py:565` (department channel at startup) | map only | subscribes the Bridge channel instead of Science; no net change, `:572-574` already subscribes every department channel for the architect |
| `startup/finalize.py:1329` (boot camp roster) | attribute, then map | `bridge` |
| `agent_onboarding.py:571`, `crew_enrollment.py:283`, `ward_room_router.py:1036`, `:1113`, `proactive.py:2348`, `:3100`, `:3166`, `routers/crew.py:741`, `experience/commands/commands_directives.py:124`, `:132`, `:146`, `:212`, `cognitive/agentic_dispatch.py:560` | ontology first | none on a booted ship (the ontology answers `bridge`); the map fallback now agrees |
| `agent_onboarding.py:450` and `:512`, `cognitive/cognitive_agent.py:13081`, `proactive.py:1573` and `:1832`, `startup/communication.py:966`: each calls the map through the alias `get_department as _get_dept` (imported at `agent_onboarding.py:449` and `:511`, `cognitive_agent.py:13080`, `proactive.py:1572` and `:1831`, `communication.py:960`), so a search for `get_department\(` does not find them (an import-resolving AST scan of `src` finds these six calls and no other aliased one; Revision 2) | ontology first, then the map | none on a booted ship (the ontology answers `bridge`); the map fallback now agrees. They feed the department of the birth certificate (`resolve_or_issue(department=...)`, `agent_onboarding.py:455-464`, `communication.py:969-978`), the `agent_wired` event (`agent_onboarding.py:513-514`) and the AD-567a department anchor of an episode (`cognitive_agent.py:13073-13083`, `proactive.py:1565-1575`, `:1829-1834`) |
| `experience/commands/commands_skill.py:311-314`, `routers/skills.py:317-319`, `ward_room/channels.py:81-87` | the set of map values | none: `science` and `bridge` both stay in the set |
| `startup/finalize.py:5868`, `cognitive/dreaming.py:212` | the ontology's own function | none |

**Table B: readers of the seed profile `department`.** `crew_profile.py:739` and `:765` (`CallsignRegistry`), then `routers/agents.py:242` (agent profile API), `experience/commands/session.py:54`, `:86`, `:147`, `:185` (shell 1:1 session label and its episode department), `cognitive/drill_due_checker.py:391-394` (training officer only, not the architect); `routers/agents.py:252` and `standing_orders.py:258` (seed fallbacks).

**Tests that exercise a changed symbol or file** (patterns in section 11 A1, A9, A10):

| Test file | Why | Change |
|---|---|---|
| `tests/test_standing_orders.py:139-140` | pins `get_department("architect") == "science"` | edited (P-T1) |
| `tests/test_ad429e_dict_migration.py:107-114` | ontology returns None, then the map: pins `"science"` | edited (P-T2) |
| `tests/test_ad893_standing_orders_api.py:40`, `:62-77`, `:80-90` | `get_order_tiers("architect")` with a temporary `science.md`: pins the department tier `science.md` | edited (P-T3 to P-T5) |
| `tests/test_ad910_yeoman_standing_orders.py` | real composition, the map's Bridge entries, `get_department("counselor") == "bridge"` | unchanged; in the focused command |
| `tests/test_bf936_crew_code_change_orders.py:27`, `:127-131`, `:167-175` | composes every crew type (architect included) from the real orders and scans every orders file, `architect.md` and `science.md` included, for unqualified build claims | unchanged; the moved text holds no claim (`_CLAIM`, `:40`) |
| `tests/test_ad1359_agent_size_rules.py:33-37` | pins `architect.md:10` "Specify the smallest design that settles the spec." in the architect's composition | unchanged; P-ARC-1 inserts after `:19`, `:10` untouched |
| `tests/test_personality_wiring.py:91-103` | composes the real architect: hardcoded < personality < federation | unchanged |
| `tests/test_science_team.py:302-314`, `:258-275`, `:371-386` | reads the real `science.md` (Analytical Pyramid; Data Analyst, Systems Analyst, Research Specialist, Scout), the three science seed profiles, three map entries | unchanged: none of those strings or entries moves |
| `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py:69` | a type both lack (`science_officer`) through the skill readers | unchanged |
| `tests/test_ad521_swe_pipeline_separation.py:170-176` | reads `_AGENT_DEPARTMENTS` (builder) | unchanged |
| `tests/test_ward_room_agents.py:236-240`, `:357-362`; `tests/test_proactive.py:396`; `tests/test_bf874_dm_callsign_and_fail_closed.py:50-55`, `:84-89`; `tests/test_bf874_dm_e2e.py:28`, `:76-81`, `:125-130` | stand-ins: each patches `get_department` or passes its own ontology with `architect: science` (bf874 even gives Troi `medical`) | unchanged: they never read the real map; listed by the wave plan, kept in the focused command as confirmation |
| `tests/test_callsign_registry.py`, `tests/test_crew_profile.py:239-242`, `tests/test_ad720d2_vision_capable.py:47`, `:62`, `tests/test_session_mode.py:26-27`, `:74-77` | read the real `architect.yaml` (callsign, vision) or load every profile; the session test asserts Wesley's `science` | unchanged: no assertion on the architect's department |
| `tests/test_ward_room_identity_keys.py:256-277` | `resolve_author_department` on builder, code_reviewer, research_specialist, surgeon | unchanged |
| `tests/test_ward_room_identity_keys.py:282-288`, `:304-315` | the architect is the peer Quill (`_PEERS[1]`, `:71`, a production-shaped slot id): her reply episode and her thread participation read `resolve_author_department`, which reads the map; the two assertions pin `science` | edited (P-T6, P-T7); found at build time, Revision 1 |
| `tests/test_ad845_yeo_chat_task_creation.py:232`, `:248` | comments "Number One (science)" over its own registry and the Yeoman's keyword map | unchanged (comment only; F4) |
| `tests/test_ad520_graph_endpoint.py:196`, `tests/test_ad1343_agent_stop_verify.py:212` | hand-built payloads or comments | unchanged |

No `?raw` or `getsource` scan reads `standing_orders.py` or the map's lines (A6). No test pins a line number of the files of section 6.

## 5. Tests

New file `tests/test_bf1075_composed_department_follows_the_ontology.py` (6 functions, 9 cases). An autouse stand-in (copied from `test_bf936_crew_code_change_orders.py:76-82`) points `_DEFAULT_ORDERS_DIR` at the repository's orders, sets the five module stores (`_directive_store`, `_skill_catalog`, `_billet_registry`, `_task_context`, `_step_router`) to `None` and clears the caches, so no other test's wiring leaks in.

| # | Function | Premise (checked by reading) | Red at base | Green at head |
|---|---|---|---|---|
| T1 | `test_the_static_map_agrees_with_the_ontology_for_every_assignment` | `VesselOntologyService(config/ontology)` with no `data_dir` writes nothing (`loader.py:153-162`: no data_dir -> an in-memory uuid); `get_all_assignments` (`departments.py:57-59`) and `get_agent_department` (`:65-73`) give the post's department | `AssertionError: {'architect': ('science', 'bridge')} == {}` | all 16 agree |
| T2 | `test_every_crew_profile_names_its_ontology_department` | reads `crew_profiles/{type}.yaml` directly (not `load_seed_profile`, which falls back to `_default.yaml` for the Yeoman, `crew_profile.py:877`) | `{'architect': ('science', 'bridge')} == {}` | 15 profiles agree |
| T3 | `test_the_architect_composition_reads_the_bridge_tier_and_hands_bridge_to_its_stores` | temporary `bridge.md` and `science.md` with markers; stand-in catalog and directive store record the department they get (`:522`, `:533-537`); a stand-in seed profile still says `science`, so the identity must take the composed department (`:485` passes `dept`; `:258` prefers it) | the first assertion: the Bridge heading and marker are absent (the Science tier is composed) | Bridge tier, no Science marker, "department chief of Bridge department.", `["bridge"]` twice |
| T4 | `test_the_architect_reads_the_bridge_protocols_and_keeps_the_moved_sections` | real orders and real seed profile; the personal tier is the text between `## Personal Standing Orders` and the next `\n\n---\n\n` (`:506-508`, `:557`) | first assertion: no `## Bridge Department Protocols` | Bridge tier and `bridge.md`'s text present, no Science tier, Bridge identity, both moved lines inside the personal tier |
| T5 x4 | `test_the_science_crew_no_longer_read_the_architect_sections[scout, data_analyst, systems_analyst, research_specialist]` | the four are the ontology's Science assignments; the moved lines occur in no other `config` file (A3) | second assertion lists both moved lines | the Science tier is composed without them |
| T6 | `test_a_type_the_map_and_the_ontology_both_lack_composes_no_department` | `get_department` gives None and the ontology has no assignment (asserted as premises) | green (behaviour unchanged) | green |

**Red-first count.** New file at the base `src` and base `config`: 9 cases, 8 red (T1, T2, T3, T4, T5 x4), 1 green (T6). Edited existing tests at the base (with their edits laid on the base `src`): 6 functions, 5 red (`test_department_lookup_architect`: `'science' == 'bridge'`; `test_department_lookup_ontology_returns_none_falls_back`: same; `test_get_order_tiers_returns_four_named_tiers`: at the base the department tier file is `science.md`, which the edited test no longer writes, so `assert by_tier["department"]["present"] is True` fails; and the two Ward Room tests that Revision 1 adds: `test_r1_thread_and_reply_episodes_carry_their_authors_departments` (`{'Quill': 'science', ...}` against `{'Quill': 'bridge', ...}`) and `test_r1_thread_priority_reads_the_departments_of_production_shaped_authors` (`['engineering', 'science']` against `['engineering', 'bridge']`)), 1 green either way (`test_get_order_tiers_missing_agent_file_present_false`, which reads only the agent tier).

## 6. Implementation

Every file below has LF in the index and CRLF in the working tree (`git ls-files --eol`); the SEARCH text is exact apart from line endings.

### Section 1: `src/probos/cognitive/standing_orders.py`

**P-SO-1** (`:38-40`, the map's comment names its guard)

SEARCH:
```python
# Department mapping: agent_type -> department name
# Ontology equivalent: VesselOntologyService.get_agent_department()
_AGENT_DEPARTMENTS: dict[str, str] = {
```

REPLACE:
```python
# Department mapping: agent_type -> department name
# Ontology equivalent: VesselOntologyService.get_agent_department()
# Every agent type the ontology assigns maps here to the ontology's department
# (tests/test_bf1075_composed_department_follows_the_ontology.py checks it).
_AGENT_DEPARTMENTS: dict[str, str] = {
```

**P-SO-2** (`:50-53`, the architect leaves the Science group)

SEARCH:
```python
    "data_swe": "engineering",
    # Science
    "architect": "science",
    "emergent_detector": "science",
```

REPLACE:
```python
    "data_swe": "engineering",
    # Science
    "emergent_detector": "science",
```

**P-SO-3** (`:71-73`, the architect heads the Bridge group, as its post does in `organization.yaml:35-37`; `:74`, the Yeoman's line, is not in the block)

SEARCH:
```python
    "training_officer": "operations",  # AD-628 Tucker
    # Bridge
    "counselor": "bridge",
```

REPLACE:
```python
    "training_officer": "operations",  # AD-628 Tucker
    # Bridge
    "architect": "bridge",  # BF-1075: the First Officer's post (organization.yaml)
    "counselor": "bridge",
```

### Section 2: `config/standing_orders/science.md` (standing-orders markdown, edited by SEARCH/REPLACE)

**P-SCI-1** (`:1-3`, the Architect no longer reads these protocols)

SEARCH:
```markdown
# Science Department Protocols

Standards for all agents in the Science department (Architect, Scout, Data Analyst, Systems Analyst, Research Specialist).
```

REPLACE:
```markdown
# Science Department Protocols

Standards for all agents in the Science department (Scout, Data Analyst, Systems Analyst, Research Specialist).
```

**P-SCI-2** (`:15-23`, "Architecture Review" leaves; it moves to `architect.md` in P-ARC-1)

SEARCH:
```markdown
| Scout | External reconnaissance, technology scanning | Surfaces opportunities from outside the ship |

## Architecture Review
- Every design proposal must reference specific files, line numbers, and existing patterns
- Enhancement proposals for partially-existing features must produce FULL proposals, not punt
- Never reference an unverified method or attribute in a design proposal
- Verify API surfaces against CodebaseIndex before proposing integrations

## Analytical Standards
```

REPLACE:
```markdown
| Scout | External reconnaissance, technology scanning | Surfaces opportunities from outside the ship |

## Analytical Standards
```

**P-SCI-3** (`:32-40`, "Context Budget Awareness" leaves; the em dash on `:38` is in the file)

SEARCH:
```markdown
- When multiple departments report related observations, Science (specifically the Systems Analyst) should identify whether they share a common systemic cause.

## Context Budget Awareness
- Source budget: 2000 lines total across selected files
- Per-file cap: 300 lines (truncate with note)
- Import expansion: up to 12 files (8 LLM-selected + 4 import-traced)
- Total context target: ~60K-100K chars — exceeding this will timeout through the proxy

## Research Output
```

REPLACE:
```markdown
- When multiple departments report related observations, Science (specifically the Systems Analyst) should identify whether they share a common systemic cause.

## Research Output
```

### Section 3: `config/standing_orders/architect.md` (standing-orders markdown, edited by SEARCH/REPLACE)

**P-ARC-1** (`:18-21`, the two sections arrive verbatim after "Build Prompt Verification"; `:10`, pinned by `test_ad1359`, is not in the block)

SEARCH:
```markdown
5. Enum vs string constants, casing (e.g. `EventType` members are lowercase).
Never draft from memory. Always read the actual code. A prompt with wrong signatures wastes the Builder's entire build cycle.

## Wave Planning and Evidence
```

REPLACE:
```markdown
5. Enum vs string constants, casing (e.g. `EventType` members are lowercase).
Never draft from memory. Always read the actual code. A prompt with wrong signatures wastes the Builder's entire build cycle.

## Architecture Review
- Every design proposal must reference specific files, line numbers, and existing patterns
- Enhancement proposals for partially-existing features must produce FULL proposals, not punt
- Never reference an unverified method or attribute in a design proposal
- Verify API surfaces against CodebaseIndex before proposing integrations

## Context Budget Awareness
- Source budget: 2000 lines total across selected files
- Per-file cap: 300 lines (truncate with note)
- Import expansion: up to 12 files (8 LLM-selected + 4 import-traced)
- Total context target: ~60K-100K chars — exceeding this will timeout through the proxy

## Wave Planning and Evidence
```

### Section 4: `config/standing_orders/crew_profiles/architect.yaml`

**P-YML-1** (`:1-4`)

SEARCH:
```yaml
display_name: "Architect"
callsign: "Number One"
department: "science"
role: "chief"
```

REPLACE:
```yaml
display_name: "Architect"
callsign: "Number One"
department: "bridge"
role: "chief"
```

### Section 5: `tests/test_standing_orders.py`

**P-T1** (`:139-140`)

SEARCH:
```python
    def test_department_lookup_architect(self):
        assert get_department("architect") == "science"
```

REPLACE:
```python
    def test_department_lookup_architect(self):
        # BF-1075: the ontology's department, the First Officer's post on the Bridge.
        assert get_department("architect") == "bridge"
```

### Section 6: `tests/test_ad429e_dict_migration.py`

**P-T2** (`:111-114`)

SEARCH:
```python
        ont = _mock_ontology(dept_map={})  # returns None for everything
        result = (ont.get_agent_department("architect") if ont else None) or get_department("architect")
        # Legacy dict has architect -> science
        assert result == "science"
```

REPLACE:
```python
        ont = _mock_ontology(dept_map={})  # returns None for everything
        result = (ont.get_agent_department("architect") if ont else None) or get_department("architect")
        # Legacy dict has architect -> bridge (BF-1075: it agrees with the ontology)
        assert result == "bridge"
```

### Section 7: `tests/test_ad893_standing_orders_api.py`

**P-T3** (`:39-41`, the comment)

SEARCH:
```python
async def _register(rt: _Runtime) -> None:
    # "architect" maps to the "science" department in _AGENT_DEPARTMENTS.
    await rt.registry.register(_Agent("agent-arch", "architect", callsign="ARCH"))
```

REPLACE:
```python
async def _register(rt: _Runtime) -> None:
    # "architect" maps to the "bridge" department in _AGENT_DEPARTMENTS.
    await rt.registry.register(_Agent("agent-arch", "architect", callsign="ARCH"))
```

**P-T4** (`:62-77`)

SEARCH:
```python
def test_get_order_tiers_returns_four_named_tiers(tmp_path: Path) -> None:
    (tmp_path / "federation.md").write_text("fed text", encoding="utf-8")
    (tmp_path / "ship.md").write_text("ship text", encoding="utf-8")
    (tmp_path / "science.md").write_text("science dept text", encoding="utf-8")
    # No architect.md -> agent tier absent.

    tiers = standing_orders.get_order_tiers("architect", orders_dir=tmp_path)

    assert [t["tier"] for t in tiers] == ["federation", "ship", "department", "agent"]
    by_tier = {t["tier"]: t for t in tiers}
    assert by_tier["federation"]["present"] is True
    assert by_tier["federation"]["text"] == "fed text"
    assert by_tier["ship"]["present"] is True
    assert by_tier["department"]["present"] is True
    assert by_tier["department"]["source_file"] == "science.md"
    assert by_tier["department"]["text"] == "science dept text"
```

REPLACE:
```python
def test_get_order_tiers_returns_four_named_tiers(tmp_path: Path) -> None:
    (tmp_path / "federation.md").write_text("fed text", encoding="utf-8")
    (tmp_path / "ship.md").write_text("ship text", encoding="utf-8")
    (tmp_path / "bridge.md").write_text("bridge dept text", encoding="utf-8")
    # No architect.md -> agent tier absent.

    tiers = standing_orders.get_order_tiers("architect", orders_dir=tmp_path)

    assert [t["tier"] for t in tiers] == ["federation", "ship", "department", "agent"]
    by_tier = {t["tier"]: t for t in tiers}
    assert by_tier["federation"]["present"] is True
    assert by_tier["federation"]["text"] == "fed text"
    assert by_tier["ship"]["present"] is True
    assert by_tier["department"]["present"] is True
    assert by_tier["department"]["source_file"] == "bridge.md"
    assert by_tier["department"]["text"] == "bridge dept text"
```

**P-T5** (`:80-83`)

SEARCH:
```python
def test_get_order_tiers_missing_agent_file_present_false(tmp_path: Path) -> None:
    (tmp_path / "federation.md").write_text("fed", encoding="utf-8")
    (tmp_path / "ship.md").write_text("ship", encoding="utf-8")
    (tmp_path / "science.md").write_text("sci", encoding="utf-8")
```

REPLACE:
```python
def test_get_order_tiers_missing_agent_file_present_false(tmp_path: Path) -> None:
    (tmp_path / "federation.md").write_text("fed", encoding="utf-8")
    (tmp_path / "ship.md").write_text("ship", encoding="utf-8")
    (tmp_path / "bridge.md").write_text("bridge", encoding="utf-8")
```

### Section 8: `tests/test_bf1075_composed_department_follows_the_ontology.py` (new file, full)

```python
"""BF-1075 (#2143 J3): the department a composition uses follows the ontology.

``compose_instructions`` takes the department from the static map
``standing_orders._AGENT_DEPARTMENTS`` when its caller passes none, which every
crew composition does. The ontology puts ``architect`` on the Bridge (the First
Officer's post) while the map and its seed profile said science. These tests
read the shipped ontology, crew profiles and standing orders, and stand in only
for the module-level stores a composition consults.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from probos.cognitive import standing_orders
from probos.cognitive.standing_orders import compose_instructions, get_department
from probos.ontology import VesselOntologyService

_REPO = Path(__file__).resolve().parents[1]
_ORDERS = _REPO / "config" / "standing_orders"
_PROFILES = _ORDERS / "crew_profiles"

# One line of each section that moved from science.md into architect.md.
_MOVED = (
    "- Never reference an unverified method or attribute in a design proposal",
    "- Source budget: 2000 lines total across selected files",
)

_UNLISTED = "bf1075_unlisted_type"


@pytest.fixture(autouse=True)
def _the_repository_orders_alone(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The loader reads this repository's orders, and nothing another test wired into the module is in the way.

    The caches are cleared after each test too: T3 builds a personality block from a stand-in seed profile, and
    ``_build_personality_block`` is cached by (agent type, department, callsign), so it must not outlive the test.
    """
    monkeypatch.setattr(standing_orders, "_DEFAULT_ORDERS_DIR", _ORDERS)
    for name in ("_directive_store", "_skill_catalog", "_billet_registry", "_task_context", "_step_router"):
        monkeypatch.setattr(standing_orders, name, None)
    standing_orders.clear_cache()
    yield
    standing_orders.clear_cache()


def _assignments() -> dict[str, str | None]:
    """agent_type -> the ontology's department, for every assignment of the shipped ontology."""
    ontology = VesselOntologyService(_REPO / "config" / "ontology")  # no data_dir: the load writes nothing
    asyncio.run(ontology.initialize())
    return {a.agent_type: ontology.get_agent_department(a.agent_type) for a in ontology.get_all_assignments()}


class _Catalog:
    """Stands in for the skill catalog: records the department of each skill-list request."""

    def __init__(self) -> None:
        self.departments: list[str | None] = []

    def get_descriptions(
        self, department: str | None = None, agent_rank: str | None = None, *, agent_id: str | None = None,
    ) -> list[tuple[str, str, str]]:
        self.departments.append(department)
        return []


class _Directives:
    """Stands in for the directive store: records the department of each lookup."""

    def __init__(self) -> None:
        self.departments: list[str | None] = []

    def get_active_for_agent(self, agent_type: str, department: str | None) -> list[Any]:
        self.departments.append(department)
        return []


def _two_tiers(folder: Path) -> None:
    (folder / "bridge.md").write_text("MARKER-BF1075-BRIDGE", encoding="utf-8")
    (folder / "science.md").write_text("MARKER-BF1075-SCIENCE", encoding="utf-8")


def test_the_static_map_agrees_with_the_ontology_for_every_assignment() -> None:
    """T1: for every agent type the ontology assigns, the static map gives the same department."""
    assigned = _assignments()
    assert {"architect", "counselor", "scout"} <= set(assigned), "premise: the shipped ontology's assignments were read"

    disagree = {t: (get_department(t), d) for t, d in assigned.items() if get_department(t) != d}

    assert disagree == {}


def test_every_crew_profile_names_its_ontology_department() -> None:
    """T2: every seed profile of an assigned type names the ontology's department."""
    assigned = _assignments()
    seeds = {
        t: yaml.safe_load((_PROFILES / f"{t}.yaml").read_text(encoding="utf-8")) or {}
        for t in assigned
        if (_PROFILES / f"{t}.yaml").is_file()
    }
    assert "architect" in seeds, "premise: the architect's seed profile was read"

    disagree = {t: (s.get("department"), assigned[t]) for t, s in seeds.items() if s.get("department") != assigned[t]}

    assert disagree == {}


def test_the_architect_composition_reads_the_bridge_tier_and_hands_bridge_to_its_stores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3: the seam. One department picks the tier file, the identity line, the directives and the skill list."""
    _two_tiers(tmp_path)
    catalog, directives = _Catalog(), _Directives()
    monkeypatch.setattr(standing_orders, "_skill_catalog", catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", directives)
    # A seed profile that still says science: the composed department must not come from it.
    monkeypatch.setattr(
        standing_orders, "load_seed_profile",
        lambda agent_type: {"callsign": "Number One", "display_name": "Architect", "role": "chief", "department": "science"},
    )

    composed = compose_instructions("architect", "", orders_dir=tmp_path)

    assert "## Bridge Department Protocols\n\nMARKER-BF1075-BRIDGE" in composed
    assert "MARKER-BF1075-SCIENCE" not in composed
    assert "department chief of Bridge department." in composed
    assert catalog.departments == ["bridge"]
    assert directives.departments == ["bridge"]


def test_the_architect_reads_the_bridge_protocols_and_keeps_the_moved_sections() -> None:
    """T4: the shipped orders. Bridge protocols, no Science protocols, and both moved sections in the personal tier."""
    composed = compose_instructions("architect", "")

    assert "## Bridge Department Protocols\n\n" in composed
    assert "Bridge officers have ship-wide cross-department authority" in composed
    assert "## Science Department Protocols" not in composed
    assert "department chief of Bridge department." in composed
    assert "## Personal Standing Orders\n\n" in composed, "premise: architect.md is composed"
    personal = composed.split("## Personal Standing Orders\n\n", 1)[1].split("\n\n---\n\n", 1)[0]
    assert [line for line in _MOVED if line not in personal] == []


@pytest.mark.parametrize("agent_type", ["scout", "data_analyst", "systems_analyst", "research_specialist"])
def test_the_science_crew_no_longer_read_the_architect_sections(agent_type: str) -> None:
    """T5: the two sections moved, not copied: the Science crew compose the Science tier without them."""
    composed = compose_instructions(agent_type, "")

    assert "## Science Department Protocols\n\n" in composed, "premise: the science tier is composed"
    assert [line for line in _MOVED if line in composed] == []


def test_a_type_the_map_and_the_ontology_both_lack_composes_no_department(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T6: unchanged behaviour. No department tier, and the stores are asked with no department."""
    assert get_department(_UNLISTED) is None, "premise: the map lacks the type"
    assert _UNLISTED not in _assignments(), "premise: the ontology lacks the type"
    _two_tiers(tmp_path)
    catalog, directives = _Catalog(), _Directives()
    monkeypatch.setattr(standing_orders, "_skill_catalog", catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", directives)

    composed = compose_instructions(_UNLISTED, "", orders_dir=tmp_path)

    assert "Department Protocols" not in composed
    assert "MARKER-BF1075" not in composed
    assert catalog.departments == [None]
    assert directives.departments == [None]
```

### Section 9: `tests/test_ward_room_identity_keys.py` (edited by SEARCH/REPLACE; added by Revision 1)

The two tests below put the architect (the peer Quill, `_PEERS[1]`, a production-shaped slot id certificated in the registry) through the Ward Room's `resolve_author_department`, which reads the static map: they pinned `science` and now pin the ontology's `bridge`. The mechanism they test (a slot id finds its type's department) is unchanged; only the architect's value moves.

**P-T6** (`:287`, the reply episodes' departments)

SEARCH:
```python
    assert replies == {"Quill": "science", "Marrow": "medical", "Forge": "engineering"}
```

REPLACE:
```python
    assert replies == {"Quill": "bridge", "Marrow": "medical", "Forge": "engineering"}  # BF-1075: Quill is the architect
```

**P-T7** (`:315`, the thread priority's participant departments, in the order the posts were made)

SEARCH:
```python
    assert built.participant_departments == ["engineering", "science"]
```

REPLACE:
```python
    assert built.participant_departments == ["engineering", "bridge"]  # BF-1075: Forge, then Quill (the architect)
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-SO-3 reverted, P-SO-2 kept (the architect in no group: `get_department` gives None) | T1 (`None` vs `bridge`), T3 (no Bridge tier; `[None]`), T4, P-T1, P-T2, P-T4, P-T6, P-T7 |
| M2 | P-SO-2 and P-SO-3 reverted (`architect: science`) | T1, T3, T4, P-T1, P-T2, P-T4, P-T6, P-T7 |
| M3 | P-SO-3 with `"Bridge"` (capital) | T1 (`'Bridge' != 'bridge'`), T3 (`['Bridge'] == ['bridge']`; on a case-insensitive disk `Bridge.md` still opens, so the tier assertion alone would not kill it), P-T6, P-T7 |
| M4 | `compose_instructions:533-537`: `department=department` instead of `department=dept` | T3 (`[None] == ['bridge']`) |
| M5 | `compose_instructions:522`: `get_active_for_agent(agent_type, department)` | T3 (`[None] == ['bridge']`) |
| M6 | `compose_instructions:485`: `_build_personality_block(agent_type, department, callsign)` | T3 (the stand-in profile says science: "of Science department"). T4 does not kill it: after P-YML-1 the real profile also says bridge |
| M7 | `compose_instructions:500-503`: the tier reads `department` instead of `dept` | T3, T4 (no department tier) |
| M8 | P-SCI-2 not applied (Architecture Review copied, not moved) | T5 x4 |
| M9 | P-SCI-3 not applied (Context Budget copied, not moved) | T5 x4 |
| M10 | P-ARC-1 without the Architecture Review section | T4 |
| M11 | P-ARC-1 without the Context Budget section | T4 |
| M12 | P-YML-1 not applied | T2 |

**Equivalent:** none known. **Totals:** 12 to kill. Killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `c8139984a25d`, recording the sha256 of `standing_orders.py`, `science.md`, `architect.md`, `architect.yaml`, the new test file and the four edited test files; rerun only the mutants whose file differs. Test set: the new file, `tests/test_standing_orders.py`, `tests/test_ad429e_dict_migration.py`, `tests/test_ad893_standing_orders_api.py`, `tests/test_ward_room_identity_keys.py`.

**What this proves.** The map gives the ontology's department for every shipped assignment (T1) and every type-specific seed profile does (T2: 15 of the 16 assigned types have one; the Yeoman reads the default profile, whose department is empty); one composition hands that department to the tier file, the identity line, the directive store and the skill catalog (T3); with the shipped files the architect composes the Bridge tier and keeps both moved sections, and the Science crew no longer compose them (T4, T5); a type both lack behaves as before (T6). **What it does not prove.** Anything about the vessel's persisted directives or episode anchors (B2, B3); that the other readers of table A behave well with `bridge` (their code is unchanged and already serves the counselor and the yeoman with it); the LLM's behaviour under the new text.

## 8. What This Does NOT Change

- `compose_instructions`, `get_order_tiers`, `get_department` and `register_department`: no code change; only map data.
- The ontology (`config/ontology/*.yaml`), `bridge.md`, the Science pool group (`startup/fleet_organization.py:199-206`, F1), the Yeoman's `DELEGATION_MAP` (BF-1076's file), `cognitive/architect.py` (sealed, F2), `architect.md:3`, the seed `role: "chief"`.
- The generic Science protocols (`science.md` Department Structure, Analytical Standards, Cross-Department Coordination, Research Output) stay where they are and the Science crew keep reading them.
- Every reader of table A, the skill catalog, the directive store and its persisted rows, episode anchors already written.
- No event type, config field, store, API shape or HXI file.

## 9. Acceptance Criteria

1. Section 6 applies to base `c8139984a25d`: every SEARCH occurs once in its file. After the build `git status` shows only the nine files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (the new file on the base `src` and `config`): 9 cases, 8 red at the assertions named in section 5, 1 green (T6). Edited existing tests on the base: 5 of 6 red (P-T1, P-T2, P-T4, P-T6, P-T7), P-T5 green.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M12.
5. `uvx ruff check src/probos/cognitive/standing_orders.py tests/test_bf1075_composed_department_follows_the_ontology.py tests/test_standing_orders.py tests/test_ad429e_dict_migration.py tests/test_ad893_standing_orders_api.py tests/test_ward_room_identity_keys.py` is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans: `standing_orders.py` has no class (`^class ` count 0), so no class span moves; the module grows by 2 lines (P-SO-1 +2, P-SO-2 -1, P-SO-3 +1). The new test file has two stand-in classes of 2 methods each (`__init__` plus one), far under 500 lines / 15 methods. The edited test classes keep their method counts (`TestDepartmentLookup` in `test_standing_orders.py:133-155`: 5; in `test_ad429e_dict_migration.py:86-114`: 3); P-T1 adds one comment line. No `src` import is added.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1075_composed_department_follows_the_ontology.py tests/test_standing_orders.py tests/test_ad429e_dict_migration.py tests/test_ad893_standing_orders_api.py tests/test_ad910_yeoman_standing_orders.py tests/test_bf936_crew_code_change_orders.py tests/test_ad1359_agent_size_rules.py tests/test_personality_wiring.py tests/test_science_team.py tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_ad521_swe_pipeline_separation.py tests/test_ward_room_agents.py "tests/test_proactive.py::TestProactiveWardRoomPosting" tests/test_bf874_dm_callsign_and_fail_closed.py tests/test_bf874_dm_e2e.py tests/test_callsign_registry.py tests/test_crew_profile.py tests/test_ad720d2_vision_capable.py tests/test_session_mode.py tests/test_ward_room_identity_keys.py -q -n 0
```

Expected: 9 cases in the new file, all green; every other file at its base count, all green.

## 10. Verified Against Codebase (2026-12-15, `c8139984a25d`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                    c8139984a25dccb39f8fa8419489f0f555e19a85
git ls-files --eol (the seven existing files of section 6)   i/lf w/crlf
Read standing_orders.py:30-89      37 legacy comment  38-40 comment+map head  40-75 _AGENT_DEPARTMENTS  52 "architect": "science"
                                   71 training_officer  72 # Bridge  73 counselor  74 yeoman  78-80 get_department  83-88 register_department
Read standing_orders.py:128-161    133-148 set_directive_store / set_skill_catalog / set_task_context  151-161 _load_file (strip)
Read standing_orders.py:160-311    164-203 get_order_tiers (183 get_department)  231-309 _build_personality_block
                                   243 load_seed_profile(agent_type)  258 dept = department or profile.get("department")  271-272 identity
grep -n "load_seed_profile|^from |^import" standing_orders.py   21 from probos.crew_profile import load_seed_profile
Read standing_orders.py:440-563    447-459 signature  484 dept = department or get_department(agent_type)  485 personality
                                   500-503 department tier  506-508 personal tier  522 directives  533-537 get_descriptions  557 join
grep -n "compose_instructions\(" src (-A8)   cognitive_agent.py:4220, 4243, 4516 (no department)  code_reviewer.py:85
                                   copilot_adapter.py:490  native_builder.py:244-248 (department="engineering")  standing_orders.py:378
grep -n "get_step_instructions\(" src (-A7)  compose.py:81, 202, 246  analyze.py:63, 246, 476 (no department)
Read organization.yaml:1-60, 340-443   35-37 first_officer bridge  379-380 architect -> first_officer  379-442 16 assignments
grep -n "^  - id: |^    department: " organization.yaml   posts and their departments (149 chief_science: science, no assignment)
  comparison: architect bridge/science (differs); counselor, yeoman bridge; engineering_officer, builder engineering;
  scout, data_analyst, systems_analyst, research_specialist science; diagnostician, surgeon, pharmacist, pathologist medical;
  security_officer security; operations_officer, training_officer operations (15 agree)
grep -n "def get_agent_department" ontology   departments.py:65-73 (post.department_id)  service.py:159-160
Read ontology/loader.py:45-214     153-162 no data_dir -> uuid in memory, nothing written  164-213 _load_organization
Read ontology/service.py:61-80     55 __init__(config_dir, data_dir=None)  61-75 initialize
grep -n "def get_all_assignments" departments.py   57-59
Read science.md (44 lines)         3 agent list  17-21 Architecture Review  34-38 Context Budget Awareness  38 em dash
Read architect.md (55 lines)       3 CSO and First Officer  10 smallest design (pinned)  18-21 P-ARC-1 anchor
Read bridge.md (25 lines)          3 "First Officer/Architect"  13 "Bridge officers have ship-wide cross-department authority"
grep -n "department|role|display_name|callsign" crew_profiles/architect.yaml   1-4
grep -n "^department:" crew_profiles    16 files; only architect.yaml differs from the ontology (yeoman has no profile)
Read crew_profile.py:705-774, 863-884   737-739 registry profile department  765 resolve  877 _default.yaml fallback
Read routers/agents.py:232-261     240-242 resolved department  252 seed fallback
grep -n "department" experience/commands/session.py   22, 54, 86, 147, 185, 202
Read startup/fleet_organization.py:175-224   199-206 science group with architect  217-224 bridge group phase 1
Read startup/communication.py:566-581   565-567 dept channel  568-574 AD-621 all department channels
Read cognitive/yeoman.py:520-549   532-539 DELEGATION_MAP science -> Number One
Read ontology/graph_snapshot.py:96-115   104-106 dual-hatted first_officer when chief_science is vacant
Read cognitive/architect.py:300-369   319 >= 8  348 >= 12  354 source_budget = 2000  365-366 300-line cap
grep -n "[Ss]cience|department|Bridge|First Officer" cognitive/architect.py   3, 48 "Science team"
Read cognitive/agentic_dispatch.py:540-563   556 ontology first  557-560 map fallback
Read experience/commands/commands_tool_access.py:250-275   262 map only
Read ward_room/_helpers.py:1-30    11-25 resolve_author_department (map only)
grep (-B3) get_department in agent_onboarding / crew_enrollment / ward_room_router   569-571, 282-283, 1035-1036, 1112-1113 ontology first
grep (-B4) get_department in routers   crew.py:738-742 ontology first  agents.py:1739-1745 map only (standing-orders API)
grep (-B3) get_department in cognitive_agent / behavioral_metrics / domain_tests / emergence_metrics / orientation / agentic_dispatch
Read skill_catalog.py:440-469, 537-561   457-461 department filter only when truthy  555-561 get_descriptions
grep -n "probos-department" config     4 skills, all "*"
Read tests: test_standing_orders.py:120-159; test_ad429e_dict_migration.py:95-199; test_ad893_standing_orders_api.py:30-119;
  test_ward_room_agents.py:225-252, 345-384; test_proactive.py:360-401; test_bf874_dm_callsign_and_fail_closed.py:40-79;
  test_personality_wiring.py:80-119; test_science_team.py:258-315; test_ad910_yeoman_standing_orders.py:1-65;
  test_bf936_crew_code_change_orders.py:27-190; test_ad1359_agent_size_rules.py:1-47; test_crew_profile.py:236-249;
  test_api_profile.py:80-113; test_session_mode.py:20-79; test_bf1070_...:255-273; test_ad845_...:220-264
git ls-files / Glob prompts/bf-107*.md   bf-1070 ... bf-1074 (no bf-1075)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1431, NEXT AD-1432
```

## 11. Absence Verified (2026-12-15)

```
A1 CLAIM: no test pins the architect to science through the real map or the real seed profile, except the four edited files (the enumeration below found three; Revision 1 found the fourth, listed last)
   RUN:   rg -i "architect.{0,80}science|science.{0,80}architect|Number One.{0,80}science|science.{0,80}Number One" tests
          rg "(department.{0,10}==\s*[\"']science|==\s*[\"']science[\"'])" tests
   FOUND: test_standing_orders.py:140, test_ad429e_dict_migration.py:113-114, test_ad893_standing_orders_api.py:40 (edited);
          test_ward_room_agents.py:239, 361, test_proactive.py:385, test_bf874_dm_callsign_and_fail_closed.py:52, test_bf874_dm_e2e.py:28
          (stand-ins, read); test_ad520_graph_endpoint.py:196, test_ad845_yeo_chat_task_creation.py:232, 248, test_ad1343_agent_stop_verify.py:212,
          test_ad694a_graph_snapshot.py:121, test_cognitive_skill_catalog.py:287 (payloads, comments, a temporary skill);
          the second pattern's hits name other agents or stand-ins (each read where it could reach the architect: test_api_profile.py:110 is Wesley,
          test_session_mode.py:77 is Wesley, test_bf1070...:272 is a stand-in store, test_ad423c / test_ad1261 do not name the architect);
          NOT FOUND BY EITHER PATTERN, found at build time (Revision 1): test_ward_room_identity_keys.py:287 and :315, two assertions on Quill, the
          architect peer (`_PEERS[1]`, :71), which named only the callsign and the string "science" in a dict and a list (edited as P-T6 and P-T7)
   WHY:   the first pattern matches any line naming both, in either order, either name; the second matches any equality assertion on "science";
          neither matches a line that names the architect by callsign, which is how the fourth file was missed
   HOLDS: no as first written (three files); yes with Revision 1's fourth file: the edited files are test_standing_orders.py, test_ad429e_dict_migration.py,
          test_ad893_standing_orders_api.py and test_ward_room_identity_keys.py
A2 CLAIM: no shipped cognitive skill is limited to science or bridge, so the shipped skill list does not change
   RUN:   rg "probos-department" config
   FOUND: communication-discipline, self-image-awareness, leadership-feedback, notebook-quality: all "*"
   WHY:   every SKILL.md declares its department under this key (skill_catalog parses it); a missing key would be "*" as well
   HOLDS: yes
A3 CLAIM: the moved lines occur in no other config file
   RUN:   rg "Source budget|Never reference an unverified method|## Architecture Review|## Context Budget Awareness" config
   FOUND: science.md:17, 20, 34, 35 only
   HOLDS: yes (T5's premise)
A4 CLAIM: no crew composition passes a department (only the visiting/native builder does)
   RUN:   rg -A8 "compose_instructions\(" src ; rg -A7 "get_step_instructions\(" src
   FOUND: section 10; only native_builder.py:247 department="engineering"; standing_orders.py:378-382 forwards its own argument
   HOLDS: yes
A5 CLAIM: standing_orders.py defines no class
   RUN:   rg -c "^class " src/probos/cognitive/standing_orders.py
   FOUND: 0
   HOLDS: yes
A6 CLAIM: no source scan reads standing_orders.py or pins the map's lines
   RUN:   rg "standing_orders\.py|getsource\([^)]*standing|_AGENT_DEPARTMENTS" tests
   FOUND: file_durations.json (names only), test_ad429e:146 (docstring), test_ad521:170-176, test_ad625:4, 181 (comments),
          test_ad893:40, 94 (comments), test_bf1062_s3:63, test_bf1062_s4:69 (comments), test_science_team.py:374-386 (three entries), test_standing_orders.py:13, 154
   WHY:   a ?raw or getsource scan must name the file or the module; the map is read by name everywhere else
   HOLDS: yes
A7 CLAIM: only architect.yaml disagrees with the ontology among the seed profiles
   RUN:   rg "^department:" config/standing_orders/crew_profiles
   FOUND: 16 lines; architect "science" vs ontology bridge; the other 14 assigned types agree; _default.yaml ""
   HOLDS: yes (T2's head state)
A8 CLAIM: the Context Budget numbers describe only the architect's code
   RUN:   rg "source_budget|len\(selected_paths\) >= 12" src
   FOUND: cognitive/architect.py:348, 354, 357, 368, 369 only
   HOLDS: yes
A9 CLAIM: the only tests that compose the real architect are the two in section 4
   RUN:   rg "compose_instructions\(\s*[\"']architect|get_order_tiers\(\s*[\"']architect|agent_type=[\"']architect[\"']|[\"']architect[\"'],\s*[\"']" tests
          rg "compose_instructions\(\s*(agent_type=)?(agent_type|at|t|name)\b" tests
   FOUND: test_personality_wiring.py:95; test_ad893 (temporary dirs); test_ad1359_agent_size_rules.py:44 and test_bf936:128 (parametrized, architect included)
   HOLDS: yes
A10 CLAIM: no doc states the map entry or the science seed value as a rule
   RUN:   rg -i "architect[^\n]{0,60}science|science[^\n]{0,60}architect" docs
   FOUND: docs/agents/inventory.md:30 (the dual hat, true), docs/architecture/substrate.md:41 (the pool group, true),
          docs/development/roadmap.md:72, 113 and design-principles.md:131 and era-5 history (the dual hat or history)
   HOLDS: yes; no doc edit
A11 CLAIM: BF-1075 is unused
   RUN:   Glob prompts/bf-107*.md ; git log --all -i --grep=BF-1075
   FOUND: bf-1070 to bf-1074 ; (empty)
   HOLDS: yes
```

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: 3.12 and the worktree's own `src`. Otherwise the run measures another tree.
2. `git diff --stat 312bbe1bb890 HEAD -- src/probos/cognitive/standing_orders.py config/standing_orders tests/test_standing_orders.py tests/test_ad429e_dict_migration.py tests/test_ad893_standing_orders_api.py tests/test_ward_room_identity_keys.py` on the merged base of waves 2 and 3: empty. A hunk means a wave touched a file of section 6; re-check each SEARCH before building.
3. Red-first: the new file on the base: 8 failed, 1 passed (T6), each red at section 5's assertion. T1 or T6 failing at a premise line means the ontology load differs from `loader.py` as read; report it, do not adjust the test.
4. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: both clean (no class span moves). Not run here: the bridge refuses both scripts.
5. After the focused run, `git status --short`: only section 6's files. `test_ad429e_dict_migration.py:187` initialises an ontology with `data_dir=tests/`, which may leave `tests/ontology/instance_id` (pre-existing behaviour, not this slice); if it appears untracked, do not stage it.
6. BF-1076's head against this slice's head for `src/probos/cognitive/standing_orders.py`: no overlapping hunk (this slice: `:38-40`, `:50-53`, `:71-73`). An overlap at `:72-74` means the second to merge rebases.
7. Optional, read-only, for the Captain's record: on the vessel, list the active runtime directives (the shell's directive commands, `experience/commands/commands_directives.py`) and note any whose target department is `science` or `bridge`: after the restart the first stop reaching Number One and the second start (B3).

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: which file of a three-tier prompt composition an agent reads is ProbOS plumbing with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for the same reason. Internal precedent applied: AD-910 (the Yeoman joined the Bridge by the same kind of map entry, with real-composition tests, `tests/test_ad910_yeoman_standing_orders.py`), AD-429e (the ontology first, the map as fallback), AD-621 (bridge officers observe every department channel), AD-893 (the tier view reads the same map), BF-1062 slice 4 (the skill readers take the ontology's department; it left this composition alone on purpose), the dual hat (`docs/agents/inventory.md:30`, `ontology/graph_snapshot.py:104-106`).

**Blind spots:**
- **B1.** The architect stops reading the generic Science protocols although it is the acting Chief Science Officer (D4, F3).
- **B2.** `ward_room/_helpers.py:23` writes the department into new episode anchors (AD-567g): the architect's new Ward Room episodes carry `bridge`, older ones keep `science`, with no migration. A department-scoped recall of Number One's own history splits across the two values. Not measured on the vessel.
- **B3.** Persisted runtime directives targeted at the Science department stop reaching Number One; Bridge-targeted ones start (probe 7). Not checked on the vessel.
- **B4.** A skill installed on the vessel with `probos-department: science` (not shipped; A2 covers only the repository) would leave Number One's composed skill list; one with `bridge` would join it. The BF-1062 skill readers already used `bridge`, so the composed list and the activation path now agree.
- **B5.** The identity line says "department chief of Bridge department" because the seed `role` is `chief`; the First Officer is not the Bridge's department chief in the ontology (the Captain heads the Bridge chain). Text accuracy only (F5).
- **B6.** `register_department` (dynamic designs) can still write a department the ontology does not know; T1 checks only the ontology's assignments.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 4 slice A: the composed department follows the ontology (Refs #2143)` (this file).
2. `#2143: the architect composes the Bridge protocols, as the ontology assigns it, and keeps its two Science sections in its own orders (Refs #2143)` (`src/probos/cognitive/standing_orders.py`, `config/standing_orders/science.md`, `config/standing_orders/architect.md`, `config/standing_orders/crew_profiles/architect.yaml`, `tests/test_bf1075_composed_department_follows_the_ontology.py`, `tests/test_standing_orders.py`, `tests/test_ad429e_dict_migration.py`, `tests/test_ad893_standing_orders_api.py`, `tests/test_ward_room_identity_keys.py`).
3. `#2143: the tracker entries of wave 4 slice A (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1075 (2026-12-15), #2143 J3 -- the department a composition uses follows the ontology: the architect composes the Bridge protocols.**
- **Cause.** `compose_instructions` takes the department from the static map `_AGENT_DEPARTMENTS` when its caller passes none, and no crew composition passes one. The map said `architect: science` while the ontology puts the architect on the First Officer's post in the Bridge (`config/ontology/organization.yaml`), so Number One composed the Science protocols, a Science identity line, science-targeted directives and a science-filtered skill list, while the ontology-first readers already treated it as Bridge. Of the 16 ontology assignments only this one disagreed with the map; its seed profile said science too.
- **Change.** The static map lists `architect: bridge`, and `crew_profiles/architect.yaml` says `bridge`. The two sections of `science.md` that describe only the architect's own work, Architecture Review and Context Budget Awareness, move word for word into `architect.md`, and the Architect leaves the list of Science agents. A new test checks the map against the ontology for every assignment and every type-specific seed profile against it (15 of the 16 assigned types have one), and drives one composition across the tier file, the identity line, the directives and the skill list. Contract `prompts/bf-1075-composed-department-follows-the-ontology.md`.
- **The Captain sees (the Architect's call, flagged so the Captain can overrule).** Number One's protocols and identity line change from Science to Bridge, and its agent profile and shell session show Bridge. It keeps the Architecture Review and Context Budget text in its personal orders; the other Science crew no longer read those two sections. Directives aimed at the Science department no longer reach Number One and Bridge directives do. Its skill list is picked by Bridge; every shipped skill is ship-wide, so the shipped list is the same. Channel subscriptions and tool authority do not change.
- **Recorded, not done.** The Science pool group still holds the architect pool; the sealed architect module's docstrings say Science team; new Ward Room episode anchors of Number One carry bridge while older ones keep science; whether a dual-hatted billet should compose two department tiers.
- Tests `tests/test_bf1075_composed_department_follows_the_ontology.py` (6 functions, 9 cases, new); one function each in `tests/test_standing_orders.py` and `tests/test_ad429e_dict_migration.py`, two and a comment in `tests/test_ad893_standing_orders_api.py`, two in `tests/test_ward_room_identity_keys.py`.
```

DECISIONS.md entry:
```
### BF-1075 -- the department a composition uses follows the ontology; the architect is a Bridge officer (2026-12-15, #2143 J3)
- **The rule.** For every agent type the ontology assigns, the static department map `standing_orders._AGENT_DEPARTMENTS` gives the ontology's department, and so does the seed profile of each type that has one (15 of the 16 assigned types; the Yeoman has none and reads the default profile, whose department is empty), so `compose_instructions`, `get_order_tiers` and every other map reader agree with the ontology-first readers. The architect fills the First Officer's post and composes the Bridge tier. A test fails the day the map or a type-specific seed profile parts from the ontology. A type both lack still composes no department tier.
- **Why.** The map was the only source of the composed department and the one source that disagreed with the ontology, for one type. The dual hat stays as documented: Number One's personal orders still call it the Chief Science Officer and First Officer, and the Yeoman still sends science requests to it while the Chief Science post is vacant. Architecture Review and Context Budget Awareness describe only the architect's design pipeline, so they move into its personal orders rather than stay where every Science agent reads them.
- **Rejected.** Reading the ontology inside `compose_instructions` (a sixth module-level setter, and the tier view, the standing-orders API, the Ward Room anchors and the self-facts would keep answering science); retiring the map (the no-ontology paths and dynamic designs still use it); moving the generic Science protocols into the architect's orders as well (they are department-wide; whether a dual-hatted billet composes two department tiers is a separate design question); moving the architect's pool to the Bridge group (it changes the startup phase and is not a department reader).
- **The Captain can overrule.** Number One's protocols and identity line change from Science to Bridge; the Architect decided it inside the delegated envelope.
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, carry no angle-bracket placeholder, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 4 slice A: the composed department follows the ontology` (no `BF-` token). Body: `Refs #2143`, the shared contracts (the map value, the seed profile value, the two standing-orders texts) and their consumers (section 4), what it proves (section 7), the focused result, the red-first count, the campaign record, the gate receipt, and the "Captain sees" paragraph of D4 so the Captain can overrule.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** `startup/fleet_organization.py:199-206` keeps the `architect` pool in the Science pool group (startup phase 3); moving it to the Bridge group (phase 1) changes boot order and pool views. Decide with the boot owner.
- **F2 (P4).** `cognitive/architect.py:3` and `:48` docstrings say "Science team"; the module is sealed (`config/sealed_modules.yaml:18`), so the wording waits for the next sanctioned change to it.
- **F3 (P3).** A dual-hatted billet (First Officer acting as Chief Science Officer while `chief_science` is vacant) composes one department tier. Decide whether it should also compose the Science protocols, or whether the Science chief post should be filled.
- **F4 (P4).** `tests/test_ad845_yeo_chat_task_creation.py:232` and `:248` comment "Number One (science)"; true of the Yeoman's keyword map, misleading about the department. Reword when that file is next touched.
- **F5 (P4).** The identity line for Number One reads "department chief of Bridge department" (seed `role: "chief"`). A role label for the First Officer would read better; a seed or personality-block change.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results and two consumers the first draft missed)

- The oracle applies section 6 to the head of wave 3 (`dc10a8ae0836`; the labs of the measurements are at `fea7e84a8397`, which holds the same code) as 16 edits in 9 files (one of them the new test file); every SEARCH occurs once.
- **Two consumers the first draft missed.** Section 4 listed `tests/test_ward_room_identity_keys.py:256-277` as unchanged and no more. The file has two more tests that put the architect (the peer Quill, `_PEERS[1]`, `:71`) through the Ward Room's `resolve_author_department`, which reads the map: `test_r1_thread_and_reply_episodes_carry_their_authors_departments` (it expected `replies == {"Quill": "science", ...}`) and `test_r1_thread_priority_reads_the_departments_of_production_shaped_authors` (it expected `participant_departments == ["engineering", "science"]`). Both passed at the base and failed at the head until edited; section 6 now edits them (P-T6, P-T7), and sections 4, 7 and 9 list them. They were found when the whole focused command ran: the prep script's file pattern had stopped at the quoted node `"tests/test_proactive.py::TestProactiveWardRoomPosting"`, so the node and the files after it, this one among them, were not in the first run.
- Red-first (the new file on the base `src` and `config`): 8 failed, 1 passed of 9 (T1 to T5 at the assertions of section 5; T6 is the green characterization); the edited existing tests with their edits laid on the base `src`: 5 failed, 39 passed in their four files (P-T1, P-T2, P-T4, P-T6 and P-T7 are red; P-T5 passes); all 9 cases pass at the head.
- The campaign: control 53 cases over the five killer files; M1 to M12 are all killed, and every named killer failed.
- The focused command (20 entries: 19 files and one node) passes: 399 passed.
- The test files that name a changed symbol of the three wave 4 slices (107 files, on the cumulative tree of the slices) pass: 5,834 passed, 15 skipped, 7 subtests passed in 528 s at 8 workers.
- Line counts: `src` +3 -1 in one file; config +14 -14 in three files; tests +186 -10 in five files.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: three claims of the added text corrected; no design change)

1. **R1 (P3, a claim of the new text).** The DECISIONS rule said that the seed profile of every assigned type gives the ontology's department. The Yeoman has no seed profile (`load_seed_profile("yeoman")` falls back to `_default.yaml`, whose department is empty, `crew_profile.py:877`), and T2 reads the existing type-specific profiles only (15 of the 16 assigned types). The DECISIONS rule (the seed profile of each type that has one: 15 of the 16 assigned types; the Yeoman has none and reads the default profile, whose department is empty), section 2 and "What this proves" now qualify the claim and name the Yeoman's case; the PROGRESS entry says "every type-specific seed profile" and gives the count (15 of the 16 assigned types have one) without naming the Yeoman. No code or test changes.
2. **R2 (P3).** Section 5's red-first count said four edited functions and three red; with the two Ward Room tests of Revision 1 it is six and five (acceptance criterion 2 already said so). Corrected.
3. **R3 (P3).** Table A claimed to list every reader of the map but missed the six calls through the alias `get_department as _get_dept` (`agent_onboarding.py:450` and `:512`, `cognitive/cognitive_agent.py:13081`, `proactive.py:1573` and `:1832`, `startup/communication.py:966`), which a search for `get_department\(` does not match; an import-resolving AST scan of `src` (calls through an alias of `get_department` or `_AGENT_DEPARTMENTS` imported from `standing_orders`, and module-attribute calls) finds these six and one module-attribute call (`routers/crew.py:741`, already listed). All six are ontology first with the map as the fallback, so nothing changes on a booted ship; the table has a row for them and states the method.

The reviewer confirmed the rest by execution: the 16 assignments, the map and the 15 profiles, one real composition of the architect through the LLM request, the Ward Room anchors and the priority input, byte-identical moved sections, and 9 new cases (8 reject the reverted source, T6 accepts both).

**Unchanged:** section 6's blocks, every test, the mutation table, the acceptance criteria and the numbers of Revision 1.

## Revision 3 (2026-12-15, by the orchestrator, after review round 2: two claims of the text corrected; no design change)

1. **R2-1 (P3).** Absence check A1 still said "except the three edited files" and "HOLDS: yes", although Revision 1 had found the fourth file. A1 now names the four edited files, records that its two patterns do not match the two assertions on Quill (they name the architect by callsign, not by the word), and reads "HOLDS: no as first written; yes with Revision 1's fourth file".
2. **R2-2 (P3, introduced by Revision 2).** Revision 2 said that the PROGRESS entry names the Yeoman's case. It does not: the DECISIONS rule, section 2 and "What this proves" name it, and the PROGRESS entry says "every type-specific seed profile" and gives the count (15 of the 16 assigned types have one). Revision 2 now says so.

The reviewer confirmed the rest by execution in round 2: the six aliased calls and the one module-attribute call (an AST scan of 1,149 source files), the 16 assignments, the 15 type-specific profiles and the Yeoman's empty default, six edited functions in four files (44 cases in the four existing files, 53 with the new file), source, config and tests identical to round 1, the tracker blocks equal to the committed entries, the slice's ledger artifacts and the three commit messages.

**Unchanged:** section 6's blocks, every test, the mutation table, the acceptance criteria and the numbers of Revision 1.
