# BF-1070: the Service Record shows the live rank, filters by the live standing, and counts only active skills (#2143, J4, H1, H2)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Owning issue:** #2143 (OPEN), items **J4** (P3), **H1** (P4), **H2** (P4). Wave 2, slice B of three under one gate (plan: #2143 comment 7719038986, the Architect's read-only consult: design holds; numbers: comment 7721096983).
**Number:** BF-1070, allocated in comment 7721096983. `prompts/bf-1070*` and `tests/test_bf1070*` did not exist before this file (section 11, A8).
**Base read:** `d0cd7e786c1b` (main `20005080a7e6` plus wave 1: BF-1065, BF-1066, BF-1067). Every anchor is against that tree. Wave 1 touches none of this slice's files (`git diff 20005080a7e6 d0cd7e786c1b --stat`: `cognitive_agent.py`, `fault_report.py`, `routers/agents.py`, `tools/permissions.py`, `tools/registry.py`, their tests, trackers), so the SEARCH blocks re-apply unchanged to wave 1's merge commit. Sibling slices: BF-1069 (`routers/agents.py`, `proactive.py`, `agent_onboarding.py`, `commands_skill.py` and their tests) and BF-1071 (`predictive_branching/executor.py`); no file in common with section 6.
**Status:** ready to build. **Estimated tests:** 11 new functions, 18 collected cases, in `tests/test_bf1070_service_record_live_rank_and_active_skills.py`; 4 existing test files updated (section 4).
**Files changed:** `src/probos/acm.py`, `src/probos/skill_framework.py`, `src/probos/routers/crew.py`, `tests/test_bf1050_acm_skill_summary.py`, `tests/test_bf1052_crew_record_agency_level.py`, `tests/test_ad892_crew_record_api.py`, `tests/test_ad885_acm_unified_lens.py` (docstring only), the new test file. Nothing persisted changes. No `ui/` file (the HXI lane owns `ServiceRecord.tsx`, BF-1068 #2159).

## 1. Problem

**J4.** `AgentCapitalService.get_consolidated_profile` (`acm.py:443-602`), the body of `GET /api/crew/{id}/record` (`routers/crew.py:265`) and `GET /api/acm/agents/{id}/profile` (`routers/acm.py:42`):

- Block 2 sends `profile["rank"] = crew_profile.rank.value` (`acm.py:473`). `CrewProfile.rank` defaults to `Rank.ENSIGN` (`crew_profile.py:453`). No `src` code writes it after a profile is created (A1): the three `profile_store.get_or_create` callers (`routers/agents.py:473, 830, 951`) pass no rank, and `CrewProfile.from_dict` (`crew_profile.py:578`) only reads a persisted one back. A crew member with no crew profile gets no `rank` key at all.
- The roster derives rank from the live trust score: `ontology/service.py:550-552`, `Rank.from_trust(trust_network.get_score(assignment.agent_id))`, read by `routers/crew.py:68-71, 101`. So the two surfaces disagree, and the Service Record panel shows the record's rank first: `ServiceRecord.tsx:378` `const rank = rec.rank || summary?.rank || null;`, drawn at `:472` (`labelRow('Rank', ...)`). (The consult cited `:326`; the line moved to `:378` on this tree.)
- Block 7 filters the record's cognitive skills by `department=profile.get("department")`, `agent_rank=profile.get("rank")` (`acm.py:537-540`); block 8 filters the tool list by the same pair (`acm.py:558-559`). The skill loaders filter by `read_skill_standing` (`cognitive/skill_catalog.py:255-295`): the ontology's department for the agent's type and `Rank.from_trust(score)`. Two effects, derived from code: a stored ensign hides every `probos-min-rank` above ensign (`skill_catalog.py:462-467`); a stored department that is empty (the `CrewProfile.department` default, `crew_profile.py:441`, which no `src` code sets: section 10) or absent applies no department filter at all (`skill_catalog.py:456`, `if department:`), so the record lists every department's skills, and in block 8 a department-scoped tool is refused (`tools/registry.py:300-309`).
- Block 4's comment says so itself: "The record's "rank" (block 2) comes from the profile store, so it can disagree with this trust-derived level." (`acm.py:491-492`).

**H1, H2.** Block 5 counts and averages `skill_profile.all_skills` (`acm.py:514-520`); the roster counts `len(profile.all_skills)` (`routers/crew.py:128`). `all_skills` is PCC + role + acquired, suspended ones included (`skill_framework.py:675-677`); `SkillProfile.breadth` (`:687-693`) and `get_proficiency` (`:695-700`) leave suspended skills out. Suspension is the Captain's "remove skill" action, soft and reversible (`routers/crew.py:934-945`, AD-902; reinstate through PATCH, `:923-928`). The issue's H2 says "not checked: whether any crew member holds a suspended skill on the vessel". This contract does not read the vessel either: probe L2 (section 12) is the Captain's live check, and no count is claimed here.

## 2. Solution

1. **Live rank (J4).** After block 3 reads the trust score, the record sets `profile["rank"]` to `_live_rank(trust_score)`: `Rank.from_trust(float(score)).value` when the score is an `int` or `float` (the type check of `read_skill_standing`, `skill_catalog.py:289`), else `None`, in which case block 2's stored rank (or no key) stays. One score read serves block 3's trust, block 4's agency level and the rank, so the rank and the agency level cannot come from different reads.
2. **Live department for the filters (J4).** Before block 7, `skill_department = _live_department(runtime, agent, agent_id) or profile.get("department")`. `_live_department` reads the ontology's department for the registered agent's type through `read_skill_standing(ontology=..., trust_network=None, ...)` (the rank half is not read there: point 1 already has it). Block 7 passes `skill_department` and `profile.get("rank")` (now the live rank); block 8 passes the same pair. Each half falls back on its own: the rank when there is no numeric score, the department when the ontology gives nothing.
3. **Active skills (H1, H2).** New property `SkillProfile.active_skills` = `[s for s in all_skills if not s.suspended]`. Block 5 counts and averages it; the roster counts it. `all_skills` is untouched.
4. Both helpers are module functions in `acm.py`: `AgentCapitalService` already has 15 direct methods, the architecture check's ceiling (section 4, size budget).
5. Comments and docstrings that would turn false are rewritten in the same blocks: `acm.py:482, 488-492, 533-534, 551-553`, `routers/crew.py:12-15, 124, 248-250`.

**Rejected, heavier:** writing the live rank back into `CrewProfile.rank` (a second copy of a derived value, and it needs a rank-change event that does not exist: J8 of the same plan); removing `CrewProfile.rank` (changes a persisted schema); reusing `read_runtime_skill_standing` for both halves (a second `get_score` read, so the rank could differ from block 4's level within one record); a `count` property instead of a list (the mean needs the records too); changing the record's displayed department (not decided by the consult; follow-up F-1).

## 3. Decisions

- **D1.** The record's displayed department stays the profile store's (`acm.py:472`). The filters use the ontology's. The panel already shows `rec.department || summary?.department` (`ServiceRecord.tsx:377`), so an empty stored department already displays the roster's (ontology) department, which is what now filters. A non-empty stored department that differs from the ontology's would display one department and filter by another: F-1.
- **D2.** A trust score that is not an `int` or `float` (a `MagicMock`, a `bool`) gives no live rank: the same rule as the skill loaders (`skill_catalog.py:289`). A real `TrustNetwork.get_score` returns a `float` (`consensus/trust.py:1017-1022`).
- **D3.** The rank is derived for any id the trust network scores, registered or not, as block 3 shows trust for any id. Block 4's agency level still requires a registered agent (`acm.py:493-494`), unchanged.
- **D4.** `active_skills` returns a new list each call, in `all_skills` order. No caching (the profile is built per request, `skill_framework.py:1562-1583`).

## 4. Consumers (by enumeration; each listed file is in the focused command)

Changed symbols: `get_consolidated_profile` (its `rank`, `cognitive_skills`, `tools`, `skill_count`, `avg_proficiency`), the roster's `skill_count`, `SkillProfile.active_skills` (new), the two new module functions.

| File | Why it is a consumer | Effect | Action |
|---|---|---|---|
| `tests/test_bf1050_acm_skill_summary.py` | Real skill service; agent-1 holds a suspended skill (`:116-121`). `:43` mean over 4, `:147-150` count 4 ("every one counts"), `:178-179` record and roster 4, `:203` `AttributeError` matching `all_skills` | Red at the head unedited | Edited (P-T1050-1..6) |
| `tests/test_bf1052_crew_record_agency_level.py` | `:151-161` pins `profile["rank"] == "ensign"` beside trust 0.9: the stale rank as the contract. Not in the consult's list | Red unedited (`senior_officer`) | Edited (P-T1052-1) |
| `tests/test_ad892_crew_record_api.py` | Roster stand-in `_Profile` has only `all_skills` (`:60-62`, `:123-125`); `:211` asserts `skill_count == 3`. The roster's `except Exception` would swallow the `AttributeError` and omit the key | Red unedited (`KeyError: 'skill_count'`) | Edited (P-T892-1, -2) |
| `tests/test_ad885_acm_unified_lens.py` | `:220-247` treats the profile store's rank as the real rank. `_LensRuntime` has no `trust_network`, `registry` or `ontology` (`:105-120`), so the head takes both fallbacks and the test passes unchanged | Green | Docstring only (P-T885-1) |
| `tests/test_acm.py` | `MagicMock(spec=ProbOSRuntime)` runtimes with numeric `get_score` (`:163-169`, `:179-185`, `:215-221`, `:236-243`, `:339-345`) and `MagicMock(spec=[])` (`:252`). Registry is an empty `AgentRegistry`, so `agent` is `None` and the ontology is not read; scores are floats, so the live rank is set; no test asserts on `rank`. `:229-230` real skill profile with no suspended skill | Green | None |
| `tests/test_ad891_duty_lens.py` | `_LensRuntime` with a registry of stub agents (`:30-61`), no `ontology` attribute: `_live_department` reads `None` | Green | None |
| `tests/test_bf992_slot_id_readers.py` | `:89-99` `SimpleNamespace` registry holding a member with a `str` `agent_type`, no ontology | Green | None |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` | `:191-201` drives block 7 through `ad885._LensRuntime` (no registry, trust or ontology): both fallbacks, the stored `science`/`ensign` | Green. BF-1069 edits this file (not this slice); the focused run on the merged tree covers both | None |
| `tests/test_skill_framework.py` | `SkillProfile` unit tests (`:250`, `:264`, `:450` read `all_skills`) | Green | None |
| `tests/test_bf906_crew_enrollment_boot.py` | `:512-540` drives the roster through a real runtime (`create_app`); reads `lifecycle_state`, and the roster now calls `active_skills` on a real `SkillProfile` | Green | None |
| `tests/test_bf906_acm_commissioning.py::test_agent_capital_service_is_within_the_srp_limits` | `:540-580` AST size budget of `AgentCapitalService` (500 lines, 15 methods) | Green: span 480 -> 486, methods 15 -> 15 (below) | None |

Read and not consumers: `tests/test_ad1344_constitution_write_refusal.py:738-782`, `tests/test_bf911_protected_config_write_refusal.py:953-956`, `tests/test_bf943_captain_document_write_refusal.py:63-64, 539` (AST scans of `skill_framework.py` for file writes in four document agents; the new property writes nothing); `tests/fixtures/ad1346_store_census.py:136, 178` (store labels; no new store or connection); `tests/test_ad596c_skill_bridge.py:72` (`SkillBridge`, not the record); `tests/test_ad887*`, `test_ad889*`, `test_ad1378_s2b_skill.py` (read `all_skills`, which is unchanged); `tests/test_communications_settings.py`, `tests/test_ward_room_dms.py` (their `crew_roster` is a prompt section, not the route).

`src` consumers: `get_consolidated_profile` is called only at `routers/crew.py:265` and `routers/acm.py:42` (A5). `all_skills` readers left as they are: `crew_enrollment.py:135, 313`, `commissioning.py:63, 103, 124`, `proactive.py:2550, 3083`, `cognitive_agent.py:8660`, `skills/violin/skill.py:91, 220, 334`, `routers/skills.py:93`, `standing_orders.py:542`, `qual_skill_bridge.py:91`, `skill_readiness.py:80`, `skill_bridge.py:164`; `SkillProfile`'s own `depth`, `breadth`, `get_proficiency` (`skill_framework.py:682-698`). None is in scope (H1/H2 name only the record and the roster).

**The tool list's derivation** (lesson: re-derive). Block 8 lists each `tool_registry.list_tools()` registration for which `check_permission(agent_id, tool_id, READ, agent_department=..., agent_rank=...)` holds (`acm.py:560-570`). `check_permission` -> `resolve_permission` (`tools/registry.py:276-343`): disabled or unknown -> none; layer 1 department scope (`:300-309`: `reg.department` must equal the department; `allowed_departments` needs a `str` department in the set and a known rank); layer 2 `restricted_to` against `[agent_id] + agent_types` (`:312-315`; block 8 passes no `agent_types`, so only the agent id counts: F-2); layer 3 the rank matrix (`:318-326`; no matrix -> READ for all ranks); layer 4 the Captain's grant and restriction rows from `get_active_grants_sync(agent_id, tool_id)` in issue order (`:331-341`, wave 1's BF-1066). This slice changes the department and rank fed to layers 1 and 3. Layers 2 and 4 read no rank or department and are unchanged; there is no clearance layer in this path.

**Size budget (lesson 5).** Measured by the checker's rule (`check_architecture_principles.py:558-569`: span = `end_lineno - lineno + 1`, methods = direct `FunctionDef`/`AsyncFunctionDef`, triggers above 500 lines or 15 methods):

| Class / module | Before | After | Fits |
|---|---|---|---|
| `acm.py::AgentCapitalService` (`:139-618`) | 480 lines, 15 methods | 486 lines (+4 P-ACM-2, +2 P-ACM-4), 15 methods | yes (500 / 15) |
| `skill_framework.py::SkillProfile` (`:662-761`) | 100 lines, 7 methods | 108 lines, 8 methods | yes |
| `routers/crew.py` | no class (module functions) | unchanged | n/a |

Measured by grep line numbers (`^class `/`^    (async )?def ` in each file), not by running the script: the bridge refused `python -P scripts/check_architecture_principles.py --check` (section 12, P0).

## 5. Tests

New file `tests/test_bf1070_service_record_live_rank_and_active_skills.py`. Real: `AgentCapitalService` (temp SQLite), `TrustNetwork`, `ProfileStore` (in memory), `AgentRegistry`, `CognitiveSkillCatalog` over four SKILL.md files, `ToolRegistry`, `SkillRegistry` and `AgentSkillService` (temp SQLite), the crew router through `httpx.ASGITransport`. Stand-ins: the runtime (`SimpleNamespace`), the agent (dataclass), the ontology (one method), and one trust network that answers a mock.

Shared setup (the `ship` fixture): crew-1, type `engineering_officer` (in `crew_utils._WARD_ROOM_CREW`, `crew_utils.py:58-66`, so the roster lists it without an ontology). Skills: `all-note` (`*`, ensign), `sci-note` (science), `eng-note` (engineering), `cmd-note` (`*`, min rank commander). Tools: `ship-wide` (no matrix: READ), `cmd-tool` (matrix: none below commander, read from commander), `eng-tool` (`department="engineering"`), `sci-tool` (`department="science"`). The profile store holds crew-1 in science at the rank the test names; the ontology answers engineering. Trust priors: (1,3) 0.25 ensign, (1,1) 0.5 lieutenant, (3,1) 0.75 commander, (9,1) 0.9 senior (`crew_profile.py:43-52`, thresholds 0.5/0.7/0.85 inclusive, as `test_bf1052_crew_record_agency_level.py:90-103` measures).

| # | Test | Premise (checked by reading) | Base | Head |
|---|---|---|---|---|
| T1 | `test_the_record_shows_the_rank_the_live_trust_score_earns[0.25-ensign, 0.5-lieutenant, 0.75-commander, 0.9-senior]` | Stored rank ensign (block 2, `acm.py:473`); score read at `:485`; agency at `:493-497` | **red x3**: `assert 'ensign' == 'lieutenant'` / `'commander'` / `'senior_officer'`; ensign green | green |
| T2 | `test_a_crew_member_with_no_crew_profile_gets_the_live_rank` | `ProfileStore.get` -> `None` (`crew_profile.py:639-641`), so block 2 sends no `callsign` and no `rank` | **red**: `KeyError: 'rank'` | green |
| T3 | `test_without_a_trust_network_the_record_keeps_the_profile_store_rank` | No `trust_network` attribute: block 3 skipped (`:484`); stored commander filters block 7 and 8 | green | green |
| T4 | `test_a_trust_score_that_is_not_a_number_keeps_the_profile_store_rank` | `round(MagicMock(), 4)` returns a mock (`MagicMock` configures `__round__`; asserted in the test), so block 3 does not raise; registry does not hold crew-1, so block 4 is skipped | green | green |
| T5 | `test_the_record_skills_and_tools_follow_the_live_rank` | Stored ensign, score 0.75 | **red**: `assert 'cmd-note' in ['all-note', 'sci-note']` | green |
| T6 | `test_the_record_skills_and_tools_follow_the_ontology_department` | Stored science, ontology engineering, score 0.25 (rank ensign either way) | **red**: `assert ['all-note', 'sci-note'] == ['all-note', 'eng-note']` | green |
| T7 | `test_without_an_ontology_answer_the_filters_keep_the_profile_store_department[no-ontology, none, not-a-string, raises, not-registered]` | `read_skill_standing` degrades each case to `None` (`skill_catalog.py:278-285`); not-registered: `agent` is `None` (`acm.py:493`) | green x5 | green x5 |
| T8 | `test_active_skills_leaves_out_suspended_skills_and_all_skills_keeps_them` | Unit on `SkillProfile` | **red**: `AttributeError: 'SkillProfile' object has no attribute 'active_skills'` | green |
| T9 | `test_the_record_and_the_roster_count_and_average_only_active_skills` | Levels 1, 3, 5, 2; the 2 suspended (`suspend_skill`, `skill_framework.py:1612-1630`); routes `/api/crew/crew-1/record` and `/api/crew/roster` | **red**: `assert 4 == 3` | green |
| T10 | `test_a_crew_member_whose_skills_are_all_suspended_counts_zero_and_has_no_mean` | All four suspended; the mean key is left out on no skills (`acm.py:516`) | **red**: `assert 4 == 0` | green |
| T11 | `test_a_reinstated_skill_counts_again` | `suspend_skill(..., suspended=False)` reinstates (AD-902) | green | green |

**Red-first (the new file on the base `src`): 9 red, 9 green of 18.** The edited existing tests also fail on the base `src`: `test_bf1050` (3: the record count/mean `assert 4 == 3`, the record/roster dict, the `match="active_skills"` regex), `test_bf1052::test_the_agency_level_follows_the_trust_score_and_not_the_stored_rank` (`'ensign' == 'senior_officer'`), `test_ad892::test_roster_carries_lifecycle_skill_and_tool_counts` (`KeyError: 'skill_count'`).

### What the tests prove and do not prove

Prove: the record's rank is the live score's on the ACM call and the record route (T9-T11 go through the route; T1-T7 through the ACM, which both routes return as is); the rank and the agency level agree (T1); each half of the filter standing comes from the live read and falls back on its own (T3-T7); count and mean skip suspended skills on both surfaces and count a reinstated one again (T9-T11).
Do not prove: what the panel draws (no `ui/` test; the HXI lane); what the vessel's profile store and skill store hold (probes L1, L2); that the loaders and the record serve the same list for a real crew member (they share `read_skill_standing`'s department rule and `Rank.from_trust`, not one call); `GET /api/acm/agents/{id}/profile` is not driven by a new test (`test_bf1052` drives it, `:164-181`).

## 6. Implementation

Each SEARCH occurs exactly once in its base file. Keep LF. One block keeps an em dash of the base in its SEARCH and its REPLACE (`routers/crew.py:14`, P-CREW-1); the oracle matches it byte for byte. All new text is ASCII.

### Section 1: `src/probos/acm.py`

**P-ACM-1** (`:132-135`, after `_add_template_fingerprint_column`: two module functions)

SEARCH:
```python
    cursor = await db.execute("PRAGMA table_info(commissioning_records)")
    columns = {row[1] for row in await cursor.fetchall()}
    if "template_fingerprint" not in columns:
        await db.execute("ALTER TABLE commissioning_records ADD COLUMN template_fingerprint TEXT")
```

REPLACE:
```python
    cursor = await db.execute("PRAGMA table_info(commissioning_records)")
    columns = {row[1] for row in await cursor.fetchall()}
    if "template_fingerprint" not in columns:
        await db.execute("ALTER TABLE commissioning_records ADD COLUMN template_fingerprint TEXT")


def _live_rank(trust_score: Any) -> str | None:
    """BF-1070 (#2143 J4): the rank the record's trust score earns, or ``None``.

    ``Rank.from_trust`` (BF-263) over a real number, as the roster's manifest
    (``ontology/service.py``) and the skill loaders (``read_skill_standing``)
    derive it. Only an ``int`` or ``float`` counts, the type check of
    ``read_skill_standing``: anything else (no trust network, a stand-in that
    answers a mock) gives ``None``, and the record keeps the profile store's
    rank, which no code updates after the profile is created. A module function
    to keep the service within its SRP budget.
    """
    if type(trust_score) not in (int, float):
        return None
    from probos.crew_profile import Rank

    return Rank.from_trust(float(trust_score)).value


def _live_department(runtime: Any, agent: Any, agent_id: str) -> str | None:
    """BF-1070 (#2143 J4): the department the skill loaders filter this agent by, or ``None``.

    The ontology's department for the agent's type, read through
    ``read_skill_standing`` (BF-1062 slice 4), the read the skill loaders make.
    ``None`` when ``agent`` is ``None`` (the registry does not hold the id), its
    ``agent_type`` is not a non-empty ``str``, the runtime has no ``ontology``,
    or the read raises or answers anything but a non-empty ``str``; the caller
    then filters by the profile store's department. The rank half is not read
    here (``trust_network=None``): the record takes its rank from the one score
    block 3 reads. Tier 2: a failed read is logged at debug.
    """
    try:
        agent_type = getattr(agent, "agent_type", None)
        ontology = getattr(runtime, "ontology", None)
    except Exception:
        logger.debug("BF-1070: standing read failed for %s", agent_id, exc_info=True)
        return None
    if type(agent_type) is not str or not agent_type:
        return None
    from probos.cognitive.skill_catalog import read_skill_standing

    department, _ = read_skill_standing(
        ontology=ontology, trust_network=None, agent_type=agent_type, agent_id=agent_id,
    )
    return department
```

**P-ACM-2** (`:482-492`, block 3 and block 4's comment)

SEARCH:
```python
        # 3. Trust (Phase 17). The raw score is kept for block 4, so it is read once.
        trust_score: float | None = None
        if hasattr(runtime, 'trust_network'):
            trust_score = runtime.trust_network.get_score(agent_id)
            profile["trust"] = format_trust(trust_score)

        # 4. Earned Agency (AD-357), from the live trust score of block 3: BF-1052 (#2135). No agent has a
        #    rank attribute (BF-263), so the level is derived as the agent profile route and the proactive
        #    loop derive it, from the raw score. Agency belongs to a live agent: an id the registry does not
        #    hold, or a runtime with no trust network, gets no key. The record's "rank" (block 2) comes from
        #    the profile store, so it can disagree with this trust-derived level.
```

REPLACE:
```python
        # 3. Trust (Phase 17). The raw score is kept for block 4, so it is read once. BF-1070 (#2143 J4): the
        #    record's rank is the one this score earns, as the roster's is; block 2's stored rank stays without one.
        trust_score: float | None = None
        if hasattr(runtime, 'trust_network'):
            trust_score = runtime.trust_network.get_score(agent_id)
            profile["trust"] = format_trust(trust_score)
        live_rank = _live_rank(trust_score)
        if live_rank is not None:
            profile["rank"] = live_rank

        # 4. Earned Agency (AD-357), from the live trust score of block 3: BF-1052 (#2135). No agent has a
        #    rank attribute (BF-263), so the level is derived as the agent profile route and the proactive
        #    loop derive it, from the raw score. Agency belongs to a live agent: an id the registry does not
        #    hold, or a runtime with no trust network, gets no key. The record's "rank" (block 3, BF-1070)
        #    comes from the same score, so the two agree whenever both are sent.
```

**P-ACM-3** (`:512-515`, block 5)

SEARCH:
```python
                from probos.skill_framework import ProficiencyLevel

                skills = skill_profile.all_skills  # PCC + role + acquired: the roster's skill_count
                profile["skill_count"] = len(skills)
```

REPLACE:
```python
                from probos.skill_framework import ProficiencyLevel

                skills = skill_profile.active_skills  # BF-1070 (#2143 H1, H2): not suspended, as the roster counts
                profile["skill_count"] = len(skills)
```

**P-ACM-4** (`:533-539`, block 7)

SEARCH:
```python
        #    AD-885: filtered by the agent's crew identity (department + rank) so the
        #    lens shows what THIS agent can actually see, not the ship-wide catalogue.
        if hasattr(runtime, 'cognitive_skill_catalog') and runtime.cognitive_skill_catalog:
            try:
                descriptions = runtime.cognitive_skill_catalog.get_descriptions(
                    department=profile.get("department"),
                    agent_rank=profile.get("rank"),
```

REPLACE:
```python
        #    AD-885: filtered by the agent's standing (department + rank) so the lens shows what THIS
        #    agent can actually see. BF-1070 (#2143 J4): the standing the skill loaders read, the
        #    ontology's department and block 3's rank, each falling back to the profile store's value.
        skill_department = _live_department(runtime, agent, agent_id) or profile.get("department")
        if hasattr(runtime, 'cognitive_skill_catalog') and runtime.cognitive_skill_catalog:
            try:
                descriptions = runtime.cognitive_skill_catalog.get_descriptions(
                    department=skill_department,
                    agent_rank=profile.get("rank"),
```

(`agent` is block 4's local, assigned unconditionally at `:493`.)

**P-ACM-5** (`:551-559`, block 8)

SEARCH:
```python
        #    through the real permission chain using the agent's true rank/department
        #    (from block 2 crew identity); falling back to ensign-level would understate
        #    a senior agent's grants.
        if hasattr(runtime, 'tool_registry') and runtime.tool_registry:
            try:
                from probos.tools.protocol import ToolPermission

                agent_rank = profile.get("rank") or "ensign"
                agent_department = profile.get("department")
```

REPLACE:
```python
        #    through the real permission chain using block 7's standing (BF-1070, #2143 J4: block 3's
        #    rank, the ontology's department); falling back to ensign-level would understate
        #    a senior agent's grants.
        if hasattr(runtime, 'tool_registry') and runtime.tool_registry:
            try:
                from probos.tools.protocol import ToolPermission

                agent_rank = profile.get("rank") or "ensign"
                agent_department = skill_department
```

### Section 2: `src/probos/skill_framework.py`

**P-SKL-1** (`:675-680`, `SkillProfile`)

SEARCH:
```python
    @property
    def all_skills(self) -> list[AgentSkillRecord]:
        return self.pccs + self.role_skills + self.acquired_skills

    @property
    def depth(self) -> int:
```

REPLACE:
```python
    @property
    def all_skills(self) -> list[AgentSkillRecord]:
        return self.pccs + self.role_skills + self.acquired_skills

    @property
    def active_skills(self) -> list[AgentSkillRecord]:
        """BF-1070 (#2143 H1, H2): the skills held and not suspended, as ``breadth`` and
        ``get_proficiency`` leave suspended ones out. The Service Record's skill count and mean
        proficiency and the roster's skill count are taken over it. ``all_skills`` still lists
        suspended skills: enrollment, commissioning and the violin skill read every record held."""
        return [s for s in self.all_skills if not s.suspended]

    @property
    def depth(self) -> int:
```

### Section 3: `src/probos/routers/crew.py`

**P-CREW-1** (`:12-15`, module docstring; keeps the base's em dash)

SEARCH:
```python
Because the roster reads org-chart facets from the ontology and the record
reads role facets from the ACM (CrewProfileStore), department/rank can drift
between the two surfaces. This is intentional and not reconciled here — each
surface reports its own source of truth.
```

REPLACE:
```python
Because the roster reads org-chart facets from the ontology and the record
reads role facets from the ACM (CrewProfileStore), department can drift
between the two surfaces. This is intentional and not reconciled here — each
surface reports its own source of truth. Rank does not drift for a billeted
agent while the runtime has a trust network: both surfaces derive it from the
live trust score (BF-1070, #2143 J4).
```

**P-CREW-2** (`:124-128`, the roster's skill count)

SEARCH:
```python
        # Cheap skill_count from the skill service profile.
        if skill_service is not None and agent_id:
            try:
                profile = await skill_service.get_profile(agent_id)
                entry["skill_count"] = len(profile.all_skills)
```

REPLACE:
```python
        # Cheap skill_count from the skill service profile: the skills held and not
        # suspended, as the Service Record counts them (BF-1070, #2143 H1).
        if skill_service is not None and agent_id:
            try:
                profile = await skill_service.get_profile(agent_id)
                entry["skill_count"] = len(profile.active_skills)
```

**P-CREW-3** (`:248-250`, the record route's docstring)

SEARCH:
```python
    Authority note: this endpoint is ACM-authoritative for the agent's
    consolidated HR record; the roster endpoint is ontology-authoritative for
    org-chart facets. Department/rank may differ between the two surfaces.
```

REPLACE:
```python
    Authority note: this endpoint is ACM-authoritative for the agent's
    consolidated HR record; the roster endpoint is ontology-authoritative for
    org-chart facets. Department may differ between the two surfaces; rank is
    derived from the live trust score on both (BF-1070, #2143 J4).
```

### Section 4: `tests/test_bf1050_acm_skill_summary.py` (its pins move with H1, H2; each edit says why inline)

**P-T1050-1** (`:11-13`)

SEARCH:
```python
read, as in ``tests/test_ad892_crew_record_api.py``) and, in the two failure tests only, a skill service that raises
or that returns a profile without ``all_skills``. Nothing faked sits between the real profile and the number in the
response, so a read of an attribute the real profile lacks cannot pass here.
```

REPLACE:
```python
read, as in ``tests/test_ad892_crew_record_api.py``) and, in the two failure tests only, a skill service that raises
or that returns a profile without ``active_skills``. Nothing faked sits between the real profile and the number in the
response, so a read of an attribute the real profile lacks cannot pass here. BF-1070 (#2143 H1, H2): the count and
the mean leave suspended skills out, as ``SkillProfile.breadth`` does, on the record and the roster alike.
```

**P-T1050-2** (`:41-43`)

SEARCH:
```python
# agent-1 holds four skills at levels 1, 3, 5 and 2 (the last one suspended): a mean level of 2.75 of a scale that
# tops out at 7. Written out, so a test that read the divisor from the module could not catch a changed one.
_AGENT_1_MEAN = (1 + 3 + 5 + 2) / 4 / 7
```

REPLACE:
```python
# agent-1 holds four skills at levels 1, 3, 5 and 2; the last one is suspended, so it is neither counted nor averaged
# (BF-1070, #2143 H2): a mean level of 3 of a scale that tops out at 7. Written out, so a test that read the divisor
# from the module could not catch a changed one.
_AGENT_1_MEAN = (1 + 3 + 5) / 3 / 7
```

**P-T1050-3** (`:68-72`)

SEARCH:
```python
class _ProfileWithoutSkills:
    """A skill service whose profile has no ``all_skills``: what the ACM would meet if it read a wrong name."""

    async def get_profile(self, agent_id: str) -> Any:
        return SimpleNamespace(agent_id=agent_id)
```

REPLACE:
```python
class _ProfileWithoutSkills:
    """A skill service whose profile has no ``active_skills``: what the ACM would meet if it read a wrong name."""

    async def get_profile(self, agent_id: str) -> Any:
        return SimpleNamespace(agent_id=agent_id)
```

**P-T1050-4** (`:147-149`)

SEARCH:
```python
    # Four skills held, from all three lists, one of them suspended: every one counts, as in the roster.
    assert one["skill_count"] == 4 and type(one["skill_count"]) is int
    assert type(one["avg_proficiency"]) is float
```

REPLACE:
```python
    # Four skills held, from all three lists, one of them suspended: the three active ones count, as in the roster
    # (BF-1070, #2143 H1, H2).
    assert one["skill_count"] == 3 and type(one["skill_count"]) is int
    assert type(one["avg_proficiency"]) is float
```

**P-T1050-5** (`:176-178`)

SEARCH:
```python
        records = {a: (await client.get(f"/api/crew/{a}/record")).json() for a in ("agent-1", "agent-2", "agent-3")}
    record_counts = {a: record["skill_count"] for a, record in records.items()}
    assert record_counts == {"agent-1": 4, "agent-2": 1, "agent-3": 0}
```

REPLACE:
```python
        records = {a: (await client.get(f"/api/crew/{a}/record")).json() for a in ("agent-1", "agent-2", "agent-3")}
    record_counts = {a: record["skill_count"] for a, record in records.items()}
    # agent-1's suspended skill counts on neither surface (BF-1070, #2143 H1).
    assert record_counts == {"agent-1": 3, "agent-2": 1, "agent-3": 0}
```

**P-T1050-6** (`:202-204`)

SEARCH:
```python
    runtime = SimpleNamespace(skill_service=_ProfileWithoutSkills())
    with pytest.raises(AttributeError, match="all_skills"):
        await world.acm.get_consolidated_profile("agent-1", runtime)
```

REPLACE:
```python
    runtime = SimpleNamespace(skill_service=_ProfileWithoutSkills())
    with pytest.raises(AttributeError, match="active_skills"):  # BF-1070: the attribute block 5 reads
        await world.acm.get_consolidated_profile("agent-1", runtime)
```

### Section 5: `tests/test_bf1052_crew_record_agency_level.py`

**P-T1052-1** (`:156-161`; the test pinned the stale rank as the contract)

SEARCH:
```python
        profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime(profile_store=store))
    finally:
        store.close()

    assert profile["rank"] == "ensign"  # the profile store's rank, block 2
    assert profile["agency_level"] == "unrestricted"  # the live score's level: the two can disagree
```

REPLACE:
```python
        profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime(profile_store=store))
    finally:
        store.close()

    # BF-1070 (#2143 J4): the record's rank is the one the live score earns, not the stored ensign, so it and the
    # agency level now agree.
    assert profile["rank"] == "senior_officer"
    assert profile["agency_level"] == "unrestricted"
```

### Section 6: `tests/test_ad892_crew_record_api.py` (the roster's stand-in profile)

**P-T892-1** (`:60-62`)

SEARCH:
```python
@dataclass
class _Profile:
    all_skills: list[Any] = field(default_factory=list)
```

REPLACE:
```python
@dataclass
class _Profile:
    # BF-1070 (#2143 H1): the roster counts SkillProfile.active_skills, the skills not suspended.
    active_skills: list[Any] = field(default_factory=list)
```

**P-T892-2** (`:123-125`)

SEARCH:
```python
class _FakeSkillService:
    async def get_profile(self, agent_id: str) -> _Profile:
        return _Profile(all_skills=["s1", "s2", "s3"])
```

REPLACE:
```python
class _FakeSkillService:
    async def get_profile(self, agent_id: str) -> _Profile:
        return _Profile(active_skills=["s1", "s2", "s3"])
```

### Section 7: `tests/test_ad885_acm_unified_lens.py` (docstring only)

**P-T885-1** (`:220-224`)

SEARCH:
```python
    async def test_tools_use_real_rank_not_ensign(self, acm):
        """A rank-gated tool is granted to a commander but not an ensign.

        Proves block 8 passes the agent's REAL rank, not the ensign default.
        """
```

REPLACE:
```python
    async def test_tools_use_real_rank_not_ensign(self, acm):
        """A rank-gated tool is granted to a commander but not an ensign.

        Proves block 8 passes the profile store's rank, not the ensign default, when the
        runtime has no trust network. BF-1070 (#2143 J4): with one, the rank the live score
        earns is passed instead (tests/test_bf1070_service_record_live_rank_and_active_skills.py).
        """
```

### Section 8: `tests/test_bf1070_service_record_live_rank_and_active_skills.py` (new file, full) (P-NEW-1)

```python
"""BF-1070 (#2143 J4, H1, H2): the Service Record's rank, its skill and tool filters, and its skill count and mean.

J4: ``AgentCapitalService.get_consolidated_profile`` sent ``CrewProfile.rank`` as the record's rank. No code writes
that field after a profile is created (default ``ensign``), and the stored rank and department also filtered the
record's cognitive skills (block 7) and tools (block 8). The record now sends the rank the live trust score earns
(``Rank.from_trust``, as the roster does) and filters by the ontology's department and that rank, each falling back
to the profile store's value. H1, H2: the record's skill count and mean proficiency, and the roster's skill count,
leave suspended skills out (``SkillProfile.active_skills``), as ``SkillProfile.breadth`` and ``get_proficiency`` do.

Real here: ``AgentCapitalService`` (temporary SQLite), ``TrustNetwork``, ``ProfileStore`` (in memory),
``AgentRegistry``, ``CognitiveSkillCatalog`` over four SKILL.md files, ``ToolRegistry``, ``SkillRegistry`` and
``AgentSkillService`` (temporary SQLite), and the crew router driven in process through ``httpx.ASGITransport``.
Stand-ins: the runtime (a ``SimpleNamespace`` holding those services), the agent (a dataclass with the attributes the
registry and the roster read), the ontology (the one method the record's filter reads) and, in one test, a trust
network that answers a mock. Expected ranks, names and numbers are written out, not computed by the code under test.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.cognitive.skill_catalog import CognitiveSkillCatalog
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore, Rank
from probos.earned_agency import agency_from_rank
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillProfile,
    SkillRegistry,
)
from probos.substrate.registry import AgentRegistry
from probos.tools.registry import ToolRegistry
from tests.test_ad885_acm_unified_lens import _StubTool

_AGENT = "crew-1"
_TYPE = "engineering_officer"  # in crew_utils._WARD_ROOM_CREW: the roster lists it without an ontology
_ABSENT = object()  # leaves a runtime attribute out, so the record's hasattr/getattr reads find nothing
_SKILLS = (
    ("bf1070-pcc", SkillCategory.PCC),
    ("bf1070-role-a", SkillCategory.ROLE),
    ("bf1070-role-b", SkillCategory.ROLE),
    ("bf1070-acquired", SkillCategory.ACQUIRED),
)


@dataclass
class _Agent:
    id: str
    agent_type: str
    pool: str = "crew"
    callsign: str = ""


class _Ontology:
    """The one ontology read the record's filters make. Raises when its answer is an exception."""

    def __init__(self, answer: Any) -> None:
        self._answer = answer

    def get_agent_department(self, agent_type: str) -> Any:
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer


def _write_skill(root: Path, name: str, *, department: str = "*", min_rank: str = "ensign") -> None:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\n"
        f"name: {name}\n"
        f"description: {name} of the BF-1070 tests\n"
        "metadata:\n"
        f'  probos-department: "{department}"\n'
        f'  probos-min-rank: "{min_rank}"\n'
        "---\n\nBody.\n",
        encoding="utf-8",
    )


@dataclass
class _Ship:
    acm: AgentCapitalService
    registry: AgentRegistry
    trust: TrustNetwork
    store: ProfileStore
    catalog: CognitiveSkillCatalog
    tools: ToolRegistry
    skills: AgentSkillService

    async def crew_member(
        self, *, alpha: int | None = None, beta: int | None = None,
        stored_rank: Rank | None = Rank.ENSIGN, registered: bool = True,
    ) -> None:
        """crew-1, an engineering officer, onboarded; its trust prior set when given. Unless ``stored_rank`` is None
        the profile store holds a crew profile for it at that rank, in department science."""
        await self.acm.onboard(_AGENT, _TYPE, "crew", "engineering")
        if alpha is not None and beta is not None:
            self.trust.create_with_prior(_AGENT, alpha, beta)
        if stored_rank is not None:
            self.store.get_or_create(
                _AGENT, _TYPE, "crew", callsign="Scotty", department="science", rank=stored_rank,
            )
        if registered:
            await self.registry.register(_Agent(_AGENT, _TYPE))

    def runtime(self, **overrides: Any) -> SimpleNamespace:
        """Every service the record reads; the ontology answers engineering. ``_ABSENT`` leaves one out."""
        attributes: dict[str, Any] = {
            "acm": self.acm,
            "registry": self.registry,
            "trust_network": self.trust,
            "profile_store": self.store,
            "ontology": _Ontology("engineering"),
            "cognitive_skill_catalog": self.catalog,
            "tool_registry": self.tools,
            "skill_service": self.skills,
        }
        attributes.update(overrides)
        return SimpleNamespace(**{name: value for name, value in attributes.items() if value is not _ABSENT})

    async def record(self, **overrides: Any) -> dict[str, Any]:
        return await self.acm.get_consolidated_profile(_AGENT, self.runtime(**overrides))


@pytest_asyncio.fixture
async def ship(tmp_path: Path):
    skills_dir = tmp_path / "skills"
    _write_skill(skills_dir, "all-note")
    _write_skill(skills_dir, "sci-note", department="science")
    _write_skill(skills_dir, "eng-note", department="engineering")
    _write_skill(skills_dir, "cmd-note", min_rank="commander")
    catalog = CognitiveSkillCatalog(skills_dir=skills_dir, db_path=None)
    await catalog.start()
    tools = ToolRegistry()
    tools.register(_StubTool("ship-wide"))
    tools.register(
        _StubTool("cmd-tool"),
        default_permissions={"ensign": "none", "lieutenant": "none", "commander": "read", "senior_officer": "read"},
    )
    tools.register(_StubTool("eng-tool"), department="engineering")
    tools.register(_StubTool("sci-tool"), department="science")
    skill_registry = SkillRegistry(db_path=str(tmp_path / "skill_registry.db"))
    await skill_registry.start()
    skills = AgentSkillService(db_path=str(tmp_path / "skills.db"), registry=skill_registry)
    await skills.start()
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    store = ProfileStore()  # in memory
    try:
        for skill_id, category in _SKILLS:
            await skill_registry.register_skill(SkillDefinition(skill_id=skill_id, name=skill_id, category=category))
        yield _Ship(
            acm=acm, registry=AgentRegistry(), trust=TrustNetwork(), store=store,
            catalog=catalog, tools=tools, skills=skills,
        )
    finally:
        store.close()
        await acm.stop()
        await skills.stop()
        await skill_registry.stop()


def _names(profile: dict[str, Any]) -> list[str]:
    return sorted(skill["name"] for skill in profile["cognitive_skills"])


def _client(runtime: SimpleNamespace) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# --- J4: the rank -------------------------------------------------------------------------------------------------

# (alpha, beta) of the Beta prior and the rank its score earns: 0.25, 0.5, 0.75, 0.9 against the inclusive
# thresholds 0.5 (lieutenant), 0.7 (commander) and 0.85 (senior), crew_profile.py Rank.from_trust.
_RANKS = [
    pytest.param(1, 3, "ensign", id="0.25-ensign"),
    pytest.param(1, 1, "lieutenant", id="0.5-lieutenant"),
    pytest.param(3, 1, "commander", id="0.75-commander"),
    pytest.param(9, 1, "senior_officer", id="0.9-senior"),
]


@pytest.mark.parametrize(("alpha", "beta", "rank"), _RANKS)
async def test_the_record_shows_the_rank_the_live_trust_score_earns(
    ship: _Ship, alpha: int, beta: int, rank: str,
) -> None:
    """Fixture: the profile store holds crew-1 at ensign, the CrewProfile default that no code updates."""
    await ship.crew_member(alpha=alpha, beta=beta)

    profile = await ship.record()

    assert profile["rank"] == rank
    # The rank and block 4's agency level come from the same score, so they agree.
    assert profile["agency_level"] == agency_from_rank(Rank(rank)).value


async def test_a_crew_member_with_no_crew_profile_gets_the_live_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds no profile for crew-1; its trust score is 0.9."""
    await ship.crew_member(alpha=9, beta=1, stored_rank=None)

    profile = await ship.record()

    assert "callsign" not in profile, "premise: block 2 found no crew profile"
    assert profile["rank"] == "senior_officer"


async def test_without_a_trust_network_the_record_keeps_the_profile_store_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at commander; the runtime has no trust network."""
    await ship.crew_member(stored_rank=Rank.COMMANDER)

    profile = await ship.record(trust_network=_ABSENT)

    assert "trust" not in profile, "premise: block 3 read no score"
    assert profile["rank"] == "commander"
    assert "cmd-note" in _names(profile) and "cmd-tool" in profile["tools"]  # the stored rank still filters


async def test_a_trust_score_that_is_not_a_number_keeps_the_profile_store_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at commander, the registry does not hold it, and the trust network
    answers a MagicMock. ``round`` accepts a mock, so block 3 does not raise; with no registered agent block 4 is
    skipped. The rank must not be read off the mock."""
    assert isinstance(round(MagicMock(), 4), MagicMock), "premise: format_trust accepts a mock"
    await ship.crew_member(stored_rank=Rank.COMMANDER, registered=False)

    profile = await ship.record(trust_network=SimpleNamespace(get_score=lambda agent_id: MagicMock()))

    assert "agency_level" not in profile, "premise: block 4 did not run"
    assert profile["rank"] == "commander"


# --- J4: the skill and tool filters -------------------------------------------------------------------------------


async def test_the_record_skills_and_tools_follow_the_live_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at ensign; its trust score is 0.75 (commander)."""
    await ship.crew_member(alpha=3, beta=1)

    profile = await ship.record()

    assert "cmd-note" in _names(profile)  # probos-min-rank: commander
    assert "cmd-tool" in profile["tools"]  # the rank matrix grants read from commander


async def test_the_record_skills_and_tools_follow_the_ontology_department(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 in science at ensign; the ontology answers engineering; trust 0.25."""
    await ship.crew_member(alpha=1, beta=3)

    profile = await ship.record()

    assert _names(profile) == ["all-note", "eng-note"]
    assert set(profile["tools"]) == {"ship-wide", "eng-tool"}
    assert profile["department"] == "science"  # the record still shows the profile store's department


_NO_ONTOLOGY_ANSWER = [
    pytest.param({"ontology": _ABSENT}, True, id="no-ontology"),
    pytest.param({"ontology": _Ontology(None)}, True, id="none"),
    pytest.param({"ontology": _Ontology(MagicMock())}, True, id="not-a-string"),
    pytest.param({"ontology": _Ontology(RuntimeError("ontology down"))}, True, id="raises"),
    pytest.param({}, False, id="not-registered"),
]


@pytest.mark.parametrize(("overrides", "registered"), _NO_ONTOLOGY_ANSWER)
async def test_without_an_ontology_answer_the_filters_keep_the_profile_store_department(
    ship: _Ship, overrides: dict[str, Any], registered: bool,
) -> None:
    """Fixture: the profile store holds crew-1 in science at ensign; trust 0.25. The ontology gives no department."""
    await ship.crew_member(alpha=1, beta=3, registered=registered)

    profile = await ship.record(**overrides)

    assert _names(profile) == ["all-note", "sci-note"]
    assert set(profile["tools"]) == {"ship-wide", "sci-tool"}


# --- H1, H2: active skills ----------------------------------------------------------------------------------------


def test_active_skills_leaves_out_suspended_skills_and_all_skills_keeps_them() -> None:
    pcc = AgentSkillRecord(agent_id="a", skill_id="p", proficiency=ProficiencyLevel.FOLLOW)
    role = AgentSkillRecord(agent_id="a", skill_id="r", proficiency=ProficiencyLevel.APPLY, suspended=True)
    acquired = AgentSkillRecord(agent_id="a", skill_id="q", proficiency=ProficiencyLevel.ADVISE)
    profile = SkillProfile(agent_id="a", pccs=[pcc], role_skills=[role], acquired_skills=[acquired])

    assert profile.active_skills == [pcc, acquired]
    assert profile.all_skills == [pcc, role, acquired]  # enrollment, commissioning and the violin skill read this
    assert SkillProfile(agent_id="a").active_skills == []


async def _hold_four_skills(ship: _Ship, *, suspended: tuple[str, ...]) -> None:
    """crew-1 holds four skills at levels 1, 3, 5 and 2, one per list plus a second role skill; ``suspended`` are
    suspended through the Captain's path (AD-902)."""
    for skill_id, level in (
        ("bf1070-pcc", ProficiencyLevel.FOLLOW),
        ("bf1070-role-a", ProficiencyLevel.APPLY),
        ("bf1070-acquired", ProficiencyLevel.ADVISE),
        ("bf1070-role-b", ProficiencyLevel.ASSIST),
    ):
        await ship.skills.acquire_skill(_AGENT, skill_id, proficiency=level)
    for skill_id in suspended:
        assert await ship.skills.suspend_skill(_AGENT, skill_id, suspended=True) is not None


async def _record_and_roster(ship: _Ship) -> tuple[dict[str, Any], dict[str, Any]]:
    """The record route's body and crew-1's roster entry. No ontology: the roster lists crew-1 by the crew set."""
    async with _client(ship.runtime(ontology=_ABSENT)) as client:
        record = await client.get(f"/api/crew/{_AGENT}/record")
        roster = await client.get("/api/crew/roster")
    assert record.status_code == 200 and roster.status_code == 200
    mine = [entry for entry in roster.json()["crew"] if entry["agent_id"] == _AGENT]
    assert len(mine) == 1, "premise: the roster lists crew-1 once"
    return record.json(), mine[0]


async def test_the_record_and_the_roster_count_and_average_only_active_skills(ship: _Ship) -> None:
    """Fixture: crew-1 holds skills at levels 1, 3, 5 and 2; the one at 2 is suspended (the Captain's "remove")."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=("bf1070-role-b",))

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 3
    assert record["avg_proficiency"] == pytest.approx((1 + 3 + 5) / 3 / 7)
    assert roster["skill_count"] == 3


async def test_a_crew_member_whose_skills_are_all_suspended_counts_zero_and_has_no_mean(ship: _Ship) -> None:
    """Fixture: crew-1 holds four skills, every one suspended."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=tuple(skill_id for skill_id, _ in _SKILLS))

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 0
    assert "avg_proficiency" not in record  # no active skill: nothing to average
    assert roster["skill_count"] == 0


async def test_a_reinstated_skill_counts_again(ship: _Ship) -> None:
    """Fixture: crew-1's skill at level 2 is suspended and then reinstated (AD-902's PATCH path)."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=("bf1070-role-b",))
    assert await ship.skills.suspend_skill(_AGENT, "bf1070-role-b", suspended=False) is not None

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 4 and roster["skill_count"] == 4
    assert record["avg_proficiency"] == pytest.approx((1 + 3 + 5 + 2) / 4 / 7)
```

## 7. Mutation table (to execute; not run)

Each killer was checked by reading the code path it drives (section 5's premises).

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | `_live_rank` returns `None` always | T1 (3 cases: stored ensign), T2 (`KeyError`), T5 (`cmd-note` hidden at ensign); `test_bf1052` P-T1052-1 |
| M2 | P-ACM-2: drop `if live_rank is not None` (always assign) | T3, T4 (rank `None`; T3 also loses `cmd-tool`: block 8 falls to `"ensign"`) |
| M3 | `_live_rank`: drop the type check (`Rank.from_trust(float(trust_score))` always) | T4 (`float(MagicMock())` is 1.0: `senior_officer`), T3 (`float(None)` raises `TypeError`); also `test_acm.py::test_profile_graceful_when_subsystems_unavailable` (score `None`) |
| M4 | P-ACM-4: `skill_department = profile.get("department")` (no ontology read) | T6 (names `sci-note`, not `eng-note`) |
| M5 | P-ACM-4: `skill_department = _live_department(...)` (no fallback) | T7 x5 (department `None`: no filter, `eng-note` listed; `sci-tool` refused) |
| M6 | P-ACM-5: `agent_department = profile.get("department")` | T6 (`eng-tool` refused, `sci-tool` granted) |
| M7 | P-ACM-4: block 7 passes `profile.get("department")` while block 8 keeps `skill_department` | T6 (names) |
| M8 | `active_skills` returns `self.all_skills` | T8, T9 (`4 == 3`), T10 (`4 == 0`); `test_bf1050` (3 edited tests) |
| M9 | `active_skills` filters `if s.suspended` (inverted) | T8, T9, T10, T11 (`0 == 4`) |
| M10 | `active_skills` copies `breadth`'s rule (ASSIST and up, not suspended) | T8 (`pcc` at FOLLOW dropped), T9 (count 2), T11 (count 3) |
| M11 | P-CREW-2: the roster keeps `len(profile.all_skills)` | T9 roster (`4 == 3`), T10 roster (`4 == 0`); `test_ad892::test_roster_carries_lifecycle_skill_and_tool_counts` (`KeyError`); `test_bf1050::test_the_record_and_the_roster_report_the_same_skill_count_for_every_agent` |
| M12 | P-ACM-3: count over `active_skills`, mean over `skill_profile.all_skills` | T9 (mean `(1+3+5+2)/3/7`), `test_bf1050` first test (mean) |

**Totals:** 12 to kill. One campaign of record against the overlay of section 6 on `d0cd7e786c1b` (or wave 1's merge: section 6 touches no wave 1 file), with each changed file's sha256; a Builder whose files match does not repeat it. Campaign test set: the new file, `tests/test_bf1050_acm_skill_summary.py`, `tests/test_bf1052_crew_record_agency_level.py`, `tests/test_ad892_crew_record_api.py`, `tests/test_acm.py`.

## 8. What This Does NOT Change

- `CrewProfile.rank`, `rank_since`, `promotions`, `demotions` and the persisted profile schema; `ProfileStore.by_rank` (no callers, A3).
- The record's displayed `department` (D1), its `agency_level` rule (block 4), episodes, duties, lifecycle.
- `SkillProfile.all_skills`, `depth`, `breadth`, `get_proficiency`, `to_dict`, and every `all_skills` reader listed in section 4.
- The roster's rank, department and `tool_count` (grants, `routers/crew.py:135-144`); the record route's billet and vision blocks.
- `read_skill_standing` and the skill loaders; the tool permission chain and its Captain layer (wave 1's BF-1066).
- `ui/` (the HXI lane; the cognitive skills heading `ServiceRecord.tsx:384` is BF-1068's, #2159). J2, I1, J8, J6 (BF-1069), J10 (BF-1071).

## 9. Acceptance Criteria

1. Section 6 applies to `d0cd7e786c1b` and to wave 1's merge: every SEARCH once. After the build, `git status` shows only the eight files of the header.
2. Red-first (the new file on the base `src`): 9 red, 9 green, each as section 5 names it; the five edited existing tests fail on the base `src` as section 5 says.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M12.
5. `uvx ruff check` on the changed Python files reports no new finding. `scripts/check_architecture_principles.py --check` and `scripts/check_store_registry.py --check` report nothing new: `AgentCapitalService` 486 lines and 15 methods, `SkillProfile` 108 lines and 8 methods (section 4).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (the worktree's `src` first on the path):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1070_service_record_live_rank_and_active_skills.py tests/test_bf1050_acm_skill_summary.py tests/test_bf1052_crew_record_agency_level.py tests/test_ad892_crew_record_api.py tests/test_ad885_acm_unified_lens.py tests/test_acm.py tests/test_ad891_duty_lens.py tests/test_bf992_slot_id_readers.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_skill_framework.py tests/test_bf906_crew_enrollment_boot.py "tests/test_bf906_acm_commissioning.py::test_agent_capital_service_is_within_the_srp_limits" -q -n 0
```

(12 targets: the consult's 5 (`test_bf1050`, `test_ad885`, `test_acm`, `test_ad892`, the size budget), the new file, and 6 added in section 4: `test_bf1052`, `test_ad891`, `test_bf992`, `test_bf1062_s3`, `test_skill_framework`, `test_bf906_crew_enrollment_boot`.)

## 10. Verified Against Codebase (2026-12-15, `d0cd7e786c1b`)

```
git rev-parse HEAD
  d0cd7e786c1b18b573025bce89f48e7e769a7a17
rg -n "profile\[\"rank\"\] = crew_profile.rank.value|trust_score = runtime.trust_network.get_score|agent = runtime.registry.get\(agent_id\) if hasattr" src/probos/acm.py
  473 / 485 / 493
rg -n "skills = skill_profile.all_skills|department=profile.get\(\"department\"\)|agent_department = profile.get\(\"department\"\)" src/probos/acm.py
  514 / 538 / 559
rg -n "^class |^    (async )?def " src/probos/acm.py      -> class AgentCapitalService at 139; 15 methods; file 618 lines (wc -l)
rg -n "^class |^    (async )?def " src/probos/skill_framework.py -> SkillProfile 662; methods 676,680,687,695,702,717,753; QualificationRecord decorator 764
rg -n "SRP_MAX_BODY_LINES = 500|SRP_MAX_DIRECT_METHODS = 15|span = \(node.end_lineno" scripts/check_architecture_principles.py
  187 / 188 / 559
rg -n "rank: Rank = Rank.ENSIGN|department: str = \"\"|def from_trust|def get\(|def get_or_create|\"rank\": self.rank.value" src/probos/crew_profile.py
  453 / 441 / 43 / 639 / 643 / 549
rg -n "entry\[\"rank\"\] = Rank.from_trust\(trust_score\).value" src/probos/ontology/service.py
  552
rg -n "def read_skill_standing|type\(score\) in \(int, float\)|type\(answer\) is str and answer" src/probos/cognitive/skill_catalog.py
  255 / 289 / 284
rg -n "if department:|_RANK_ORDER.get\(e.min_rank, 0\) <= agent_rank_order|probos-department|probos-min-rank" src/probos/cognitive/skill_catalog.py
  456 / 466 / 158 / 161
rg -n "def resolve_permission|reg.department is not None and agent_department|restricted_to is not None|rank_perm_str = reg.default_permissions|get_active_grants_sync\(agent_id, tool_id\)" src/probos/tools/registry.py
  276 / 300 / 312 / 319 / 332
rg -n "def all_skills|not s.suspended|record.suspended" src/probos/skill_framework.py
  676 / 691 / 698
rg -n "entry\[\"skill_count\"\] = len\(profile.all_skills\)|async def crew_suspend_skill|profile = await acm.get_consolidated_profile" src/probos/routers/crew.py
  128 / 935 / 265
rg -n "return await runtime.acm.get_consolidated_profile" src/probos/routers/acm.py
  42
rg -n "_WARD_ROOM_CREW = \{|\"engineering_officer\"" src/probos/crew_utils.py
  58 / 60
rg -n "skills_db = str\(data_dir / \"skills.db\"\)" src/probos/startup/communication.py
  745
rg -n "self.profile_store = ProfileStore|crew_profiles.db" src/probos/runtime.py
  797 / 798
rg -n "const rank = rec.rank|labelRow\('Rank'|labelRow\('Developmental skills'|Avg proficiency|COGNITIVE SKILLS VISIBLE" ui/src/components/personnel/ServiceRecord.tsx
  378 / 472 / 549 / 552 / 384
rg -n "asyncio_mode" pyproject.toml
  181: asyncio_mode = "auto"
rg -n "assert profile\[\"rank\"\] == \"ensign\"" tests/test_bf1052_crew_record_agency_level.py
  160
rg -n "all_skills|skill_count" tests/test_ad892_crew_record_api.py
  62 / 125 / 211
git diff 20005080a7e6 d0cd7e786c1b --stat   -> 18 files; none of section 6's files
```

## 11. Absence Verified (2026-12-15)

```
A1 CLAIM: no src code writes CrewProfile.rank after a profile is created
   RUN:   rg -n "\.rank\s*=[^=]" src/  ;  rg -n "profile_store\.get_or_create\(|setattr\([^)]*[\"']rank[\"']" src/
   FOUND: no ".rank =" assignment; get_or_create callers routers/agents.py:473, 830, 951 (no rank kwarg), http_fetch.py:962 (another store);
          no setattr of rank; crew_profile.py:578 is from_dict (reads a persisted rank)
   HOLDS: yes
A1b CLAIM: no src code sets CrewProfile.department
   RUN:   rg -n "\.department\s*=" src/
   FOUND: shell.py:457 and commands/session.py:65, 213 (session objects), expertise_directory.py:64 (its own profile), skill_catalog.py:938 (an entry)
   HOLDS: yes (none on a CrewProfile); the three get_or_create callers pass no department
A2 CLAIM: the new names are unused
   RUN:   rg -n "active_skills|_live_rank|_live_department|skill_department" --glob "*.{py,md,ts,tsx,yaml}" .
   FOUND: only test names containing the substring live_rank (test_ad1128_crew_session_ingress_dedup.py:1897, test_bf1065_...:221, 240,
          test_bf1062_s4_...:211) and prompt text quoting them
   HOLDS: yes (no identifier collides)
A3 CLAIM: ProfileStore.by_rank has no callers
   RUN:   rg -n "\.by_rank\(" src tests
   FOUND: none
   HOLDS: yes
A4 CLAIM (first draft; WITHDRAWN in Revision 2): the Service Record panel does not draw the record's tools or tool_count
   RUN:   rg -n "\.tool_count|rec\.tools|record\.tools|cognitive_skill_count" ui/src --glob "!**/*.test.tsx"
   FOUND: ServiceRecord.tsx:105, 212-213 (type and validator), :385 (cognitive count); McpServersPanel.tsx:698 (another payload)
   HOLDS: NO. The pattern missed the helper that reads the key: rg -n "toolAccessFromRecord|ToolAccessList|TOOL ACCESS" ui/src/components
          finds ServiceRecord.tsx:589 (`<ToolAccessList tools={toolAccessFromRecord(rec)} />`), profile/ProfileServiceTab.tsx:127 and :177,
          crew/crewTruth.ts:63 (the helper) and crew/ToolAccessList.tsx:6,17 (`TOOL ACCESS ({tools.length})`), added by the HXI lane's AD-1312 slices.
          The panel and the Service tab of the agent's profile panel draw the record's `tools` array (the tab reads the same record route, `ProfileServiceTab.tsx:126`); the count they show is its length, not `tool_count`. (Round 1, R1.)
A5 CLAIM: get_consolidated_profile has two src callers
   RUN:   rg -n "get_consolidated_profile" src
   FOUND: acm.py:443 (definition), routers/crew.py:265, routers/acm.py:42
   HOLDS: yes
A6 CLAIM: no record test asserts "rank" is absent or the key set of the record
   RUN:   rg -n "\"rank\" not in|'rank' not in|set\(profile\)|profile\.keys\(\)" tests/test_{acm,ad892,ad891,ad885,bf1050,bf1052,bf1062_s3,bf992}*
   FOUND: none
   HOLDS: yes
A7 CLAIM: no raw source scan pins a line this slice changes
   RUN:   rg -n "acm\.py|routers[/\\\"', ]+crew\.py|skill_framework\.py" tests
   FOUND: test_bf906_acm_commissioning.py:563 (AST size), fixtures/ad1346_store_census.py:136, 178 (labels), write-refusal AST scans
          (test_ad1344:738-782, test_bf911:953-956, test_bf943:63-64, 539: four document agents' writes), test_ad1270e2g:63 (config_models/crew.py)
   HOLDS: yes
A8 CLAIM: prompts/bf-1070* and tests/test_bf1070* did not exist
   RUN:   glob {prompts/bf-1070*,tests/test_bf1070*}
   FOUND: none
   HOLDS: yes
A9 CLAIM: the roster tests that use a stand-in skill profile are only test_ad892
   RUN:   rg -n "crew_roster|crew/roster" tests  ;  rg -n "skill_count|all_skills" tests (15 files, each read)
   FOUND: roster driven by test_ad892 (stand-in), test_bf1050 (real), test_bf906_crew_enrollment_boot.py:524 (real runtime);
          test_communications_settings / test_ward_room_dms name a prompt section, not the route
   HOLDS: yes
```

## 12. Check again at build time (probes for the orchestrator)

- **P0 (run first).** `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the base and the head. Asserts: no new finding; `AgentCapitalService` stays below both ceilings. A `TRIGGER DRIFT [srp-size] probos.acm::AgentCapitalService` would mean the span count in section 4 is wrong (the bridge refused the script during drafting; the numbers are from line numbers). Remedy, if ever needed: shorten P-ACM-2's comment, not the code.
- **P1.** `python -c "from unittest.mock import MagicMock; print(type(round(MagicMock(), 4)))"`. Asserts T4's premise (prints `MagicMock`). If it raises `TypeError`, T4 errors at the head and must use an unregistered agent with a `float` subclass instead; M3 then keeps T3 as its killer.
- **P2.** Red-first: the new file against the base `src`. Asserts 9 failed, 9 passed, failures as section 5 names them. A different red set means a premise of section 5 is wrong; report it before building further.
- **P3.** `git diff --stat` after applying section 6 on wave 1's merge commit. Asserts eight files and no conflict with wave 1, BF-1069 or BF-1071 (if BF-1069 lands first, `test_bf1062_s3_...` carries its edit; the focused run covers both).
- **L1 (live, for the Captain; read only).** On the vessel's `crew_profiles.db` (`runtime.py:797-799`, under `%LOCALAPPDATA%\ProbOS\data`): `SELECT agent_id, json_extract(data, '$.rank'), json_extract(data, '$.department') FROM crew_profiles;` Shows how many records carried a stored rank (expected `ensign`) and a department (expected empty), so how many crew records change on screen.
- **L2 (live, for the Captain; read only; H2's unchecked premise).** On `skills.db` (`startup/communication.py:745`): `SELECT agent_id, skill_id, proficiency FROM agent_skills WHERE suspended = 1;` Each row is a skill whose crew member's Developmental skills count and roster count drop after this slice, and whose Avg proficiency is recomputed over the skills that remain (it can rise or fall). No number is claimed here.

## 13. Prior Art and Blind Spots

- **Internal.** `read_skill_standing` (BF-1062 slice 4, `skill_catalog.py:255-295`) is the standing the loaders read; reused for the department half. BF-1052 (#2135) derived the agency level from the live score in this same function; the rank follows the same score. BF-263 records that agents carry no `rank` attribute. Absorbed.
- **External.** Skipped: ProbOS plumbing (which of two stored or derived values a record shows) with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for that reason.
- **Blind spots.** (1) The record's department filter can now narrow the cognitive skills list for crew whose stored department was empty: a visible change the issue did not name (section 14). (2) The rank is shown for an id the registry does not hold (D3), as trust already is. (3) `routers/acm.py:42` returns the same profile, so the ACM route changes too (driven by `test_bf1052`). (4) The record's tool list is drawn by the panel (`TOOL ACCESS (n)`, `ServiceRecord.tsx:589`) and by the Service tab of the agent's profile panel (`ProfileServiceTab.tsx:127,177`, which reads the same record route), so J4's tool half is visible on screen, and the count shown is the array's length (the first draft's absence claim A4 missed `toolAccessFromRecord`; Revision 2). (5) Block 8 passes no `agent_types` (F-2).

## 14. What the Captain sees (Rollout)

From code, not from vessel data (L1, L2 measure that):

- **Service Record, "Rank" row** (`ServiceRecord.tsx:472`): the rank the live trust score earns (ensign below 0.5, lieutenant from 0.5, commander from 0.7, senior_officer from 0.85), the same as the roster's for a billeted crew member. Before: the stored `ensign` whenever a crew profile existed (the panel's `rec.rank || summary?.rank`, `:378`, preferred it), else the roster's.
- **Service Record, cognitive skills list** (heading text `:384` is the HXI lane's, BF-1068 #2159): the skills of the crew member's own department (ontology) and of all departments (`*`), at its live rank. Before: with an empty or missing stored department, every department's skills; with the stored ensign, none above ensign. Per-agent switches still apply (BF-1062).
- **The record's tool list** (`tools`, `tool_count` in `GET /api/crew/{id}/record` and `GET /api/acm/agents/{id}/profile`; drawn by the panel as `TOOL ACCESS (n)`, `ServiceRecord.tsx:589`, and by the Service tab of the agent's profile panel, `ProfileServiceTab.tsx:127,177`, where `n` is the array's length): the department-scoped tools of the crew member's own department (ontology) appear, and rank-matrix tools follow the live rank.
- **"Developmental skills" count** (`:549`), **"Avg proficiency" bar** (`:552`) and the **roster's skill count**: for a crew member holding a suspended skill the count drops and the bar is recomputed over the skills that remain (it can rise or fall, and it is left out when none remain); unchanged for everyone else.
- Commits (no number token in a subject): `#2143: the build prompt of wave 2 slice B: the Service Record's live rank and active skills (Refs #2143)` (this file); `#2143: the Service Record shows the live rank, filters skills and tools by the live standing, and counts only active skills (Refs #2143)` (section 6); `#2143: the tracker entries of wave 2 slice B (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1070 (2026-12-15), #2143 J4, H1 and H2 -- the Service Record shows the live rank and counts only active skills.**
- **Cause.** The Service Record sent `CrewProfile.rank` as the crew member's rank. No code writes that field after a profile is created, so it stayed at its default, ensign, while the roster derives the rank from the live trust score. The stored rank and department also filtered the record's cognitive skills and tool list. The record's skill count and mean proficiency, and the roster's skill count, included suspended skills, which `SkillProfile.breadth` and `get_proficiency` leave out.
- **Change.** The record's rank is `Rank.from_trust` of the trust score it already reads, as the roster's is; without a numeric score it keeps the profile store's rank. Its cognitive skills and tool list filter by the ontology's department and that rank, each half falling back to the profile store's value. A new `SkillProfile.active_skills` (held and not suspended) feeds the record's count and mean and the roster's count; `all_skills` is unchanged.
- **The Captain sees.** The Service Record's Rank row matches the roster's rank. Its cognitive skills list holds the skills of the crew member's own department at its live rank (before, a missing or empty stored department listed every department's skills, and a stored ensign hid the higher-rank ones). The record's tool list, which the Service Record and the Service tab of the agent's profile panel draw as TOOL ACCESS, follows the same standing. For a crew member with a suspended skill, the Developmental skills count and the roster's count drop and the Avg proficiency bar is recomputed over the skills that remain (it can rise or fall); for everyone else they are unchanged.
- Tests `tests/test_bf1070_service_record_live_rank_and_active_skills.py` (11; 18 collected); four existing test files updated.
```

DECISIONS.md entry:
```
### BF-1070 -- the Service Record reads the live standing and counts active skills (2026-12-15, #2143)
- **The rule.** The Service Record's rank is the rank the live trust score earns (`Rank.from_trust`, as the roster, the agency level and the skill loaders derive it). Its cognitive skills and tool list filter by the standing the skill loaders read: the ontology's department for the agent's type and that rank. Each half falls back to the profile store's value when the live read gives nothing. Developmental skill counts and the mean proficiency, on the record and the roster, are taken over `SkillProfile.active_skills`, the skills held and not suspended.
- **Kept.** `CrewProfile.rank` stays in the persisted profile (removing it would change a stored schema); no code writes it after creation, so it is only a fallback. `SkillProfile.all_skills` still lists suspended skills: enrollment, commissioning and the violin skill read every record held. The record still shows the profile store's department.
- **Rejected.** Writing the live rank back into `CrewProfile.rank` on every trust change: a second copy of a derived value, and it needs a rank-change event that does not exist. A second trust read for the rank: the rank and the agency level could then come from different scores.
```

Roadmap Bug Tracker: no row (as wave 1; the tracker has no entry from BF-1060).

## 15. Follow-ups (recorded, not filed)

- **F-1:** the record displays the profile store's department (`acm.py:472`) and filters by the ontology's. With an empty stored department the panel already shows the roster's (`ServiceRecord.tsx:377`); a non-empty stored department that differs would show one and filter by another. Whether the record should send the ontology's department: not decided here.
- **F-2:** block 8 passes no `agent_types` to `check_permission` (`acm.py:563-569`), so a tool `restricted_to` an agent type (layer 2, `tools/registry.py:312-315`) is not listed for an agent of that type. Whether the invocation paths pass `agent_types` was not read.
- **F-3:** withdrawn in Revision 2: the first draft said the panel does not draw the record's `tools`; it does (A4, Revision 2).
- **F-4:** `CrewProfile.rank`, `rank_since`, `promotions`, `demotions` are never written and `ProfileStore.by_rank` has no caller (A1, A3): candidates for a schema review, not removal here.
- **Premise drift:** the consult's `ServiceRecord.tsx:326` is `:378` on this tree, and "Avg proficiency" is `:552` (the issue says `:427`). `acm.py:473, 514-520, 537-540, 558-559`, `routers/crew.py:128, 934-945`, `skill_framework.py:676-677, 691, 698`, `crew_profile.py:453` hold as cited.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to `d0cd7e786c1b` as 20 edits in 8 files (one of them the new test file); every SEARCH occurs once, and the result is byte-identical to the build.
- Red-first (the new file on the base `src`): 9 failed, 9 passed of 18, each failing as section 5 names it; 5 of the edited existing tests fail on the base `src` (3 in `test_bf1050_acm_skill_summary.py`, 1 in `test_bf1052_crew_record_agency_level.py`, 1 in `test_ad892_crew_record_api.py`); all 18 pass at the head.
- The campaign: control 87 cases over the five killer files; M1 to M12 are all killed, and every named killer failed.
- The focused command: its 11 test files pass (165 passed) and the size-budget node of the service passes.
- Static checks on the stacked head (the bridge refused them during drafting): the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, both as at the parent; no new pyflakes finding; the ledger is current.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: two text corrections; no design change)

1. **R1 (P3, ordinary reach, documentation).** The first draft's absence claim A4 ("the Service Record panel does not draw the record's tools") was wrong: `ServiceRecord.tsx:589` and `ProfileServiceTab.tsx:127,177` draw the record's `tools` as `TOOL ACCESS (n)` through `toolAccessFromRecord` and `ToolAccessList` (added by the HXI lane's AD-1312 slices), and the grep pattern of A4 did not match that helper. Corrected: section 11 A4 (withdrawn, with the enumeration that finds the helper), section 13 blind spot (4), section 14 (the tool-list bullet and the PROGRESS entry's "The Captain sees"), section 15 (F-3 withdrawn). The tool-list change is therefore visible in Personnel and in the Service tab of the agent's profile panel; no code or test changes, because the panels already render whatever the record sends (the count they show is the array's length).
2. **R2 (P3, ordinary reach, documentation).** Leaving a suspended skill out of the mean does not necessarily lower the Avg proficiency bar (a level-2 skill suspended out of levels 1, 3, 5, 2 moves the mean from 0.3929 to 0.4286, measured by the reviewer with real services). Corrected: section 12 L2 and section 14 (the count and bar bullet and the PROGRESS entry): the count drops, and the bar is recomputed over the skills that remain (it can rise or fall, and it is left out when none remain). T9's expectation, `(1 + 3 + 5) / 3 / 7`, is unchanged.

**Unchanged:** section 6, every `src` block, every test function, the mutation table, the acceptance criteria and the numbers of Revision 1.
