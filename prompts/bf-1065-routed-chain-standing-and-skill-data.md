# BF-1065: the routed chain's skill text and recall tier, the crew roster's ontology guard, and `leadership-feedback`'s declared rank (#2143, wave 1, slice 1)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2143 (OPEN), section J, items **J1** (P2, injected-only), **J9** (P2), **J11** (P2, injected-only), **J5** (P3, data). Design and slicing decided in #2143 comment 7718068487: wave 1 is three slices under one gate (BF-1065, BF-1066, BF-1067). There is no AD number.
**Number:** BF-1065 (allocated in that comment). `prompts/bf-106[5-7]*` and `tests/test_bf1065*` did not exist before this file (section 11).
**Base read:** main `f2c01b63c5fe3d1785774e68b2a885c29b0a8d89` (BF-1062 complete). Every anchor is against that tree. The sibling slices BF-1066 (`tools/permissions.py`, `tools/registry.py`, `routers/agents.py`) and BF-1067 (`fault_report.py`) touch none of this slice's files, so the three can be built in any order.
**Status:** ready to build. **Estimated tests:** 11 new functions, 18 collected cases, in `tests/test_bf1065_routed_chain_standing_and_skill_data.py`; two existing tests in `tests/test_ad630_leadership_feedback.py` change (one renamed).
**Files changed (4):** `src/probos/cognitive/cognitive_agent.py`, `config/skills/leadership-feedback/SKILL.md`, `tests/test_ad630_leadership_feedback.py`, the new test file.

## 1. Problem

| Item | Defect on this base | Anchors |
|---|---|---|
| J1 | `_execute_chain_with_intent_routing` writes `observation["_augmentation_skill_instructions"]` only when a load returns text: the no-decision load at `:6642-6644` and the trigger load at `:6708-6709`. Nothing removes the key, while the sibling `_eligible_triggers` is removed before its lookup (`:6585`). The key's readers take it as found: COMPOSE (`sub_tasks/compose.py:144` -> `_inject_skills`, `:377`), REFLECT (`sub_tasks/reflect.py:108`, `:196`, `:278`) and the single call's request builders (`cognitive_agent.py:11495`, `:11697`). `_decide_via_llm` loads afresh only when the key is absent (`:4138`). So when one observation is handled twice and the Captain switches every triggered skill Off in between, the second run reports no skill used (`:6712`) and still sends both bodies. | `cognitive_agent.py:6581-6594`, `:6639-6646`, `:6682-6714` |
| J9 | The routed chain's recall tier reads `getattr(self, "rank", None)` (`:6535`). No `src` code sets an agent's `rank` (section 11, A1), so the rank counts for nobody: with a `None` rank `effective_recall_tier` gives the rank-less `ENHANCED` (`earned_agency.py:114`) unless the billet clearance or an active grant raises it (`:6536-6544`). The one production reader of the key is the Oracle gate, which needs `ORACLE` (`sub_tasks/query.py:257-258`). A crew member who is `senior_officer` by trust but whose billet has no Oracle clearance is refused the Oracle query, and nothing escalates. The chain already reads the live rank for its skill readers: `_skill_dept, _skill_rank = _skill_standing(self)` (`:6521`, `Rank.from_trust(score).value`, `skill_catalog.py:286-292`). | `cognitive_agent.py:6526-6548`; BF-263's derivation `:12012-12025` |
| J11 | `_build_crew_complement` reads `getattr(rt, 'ontology', None)` at `:10540`, outside the function's `try` (`:10543-10548`). A runtime whose `ontology` property raises something other than `AttributeError` fails the caller. The caller is `_build_temporal_context` (`:9368`), which the direct-message request builder calls (`:11007`), so `decide` on a direct message fails. That is the BF-924 finding-4 shape. `read_runtime_skill_standing` already reads the same attribute inside a guard (`skill_catalog.py:315-319`). | `cognitive_agent.py:10533-10548` |
| J5 | `config/skills/leadership-feedback/SKILL.md:12` declares `probos-min-rank: lieutenant_commander`. The catalog's ranks are `ensign`, `lieutenant`, `commander` and `senior_officer` (`skill_catalog.py:30-35`). The loaders read an unknown value as `ensign` (`_RANK_ORDER.get(..., 0)`, `:466`, `:631`, `:678`, `:716`), and `/skill validate` reports `Invalid rank` (`skill_catalog.py:771-776`, with the context built at `commands_skill.py:303-311`). `tests/test_ad630_leadership_feedback.py:651-665` pins the invalid value, so the test enforces the defect. | as cited |

## 2. Solution

One change commit (section 14). Four local edits, each on the line the consult named:

- **J1:** remove the skill-text key next to the `_eligible_triggers` removal (`:6585`), before triage and before both writes. Any text the key holds after that line was loaded by this run.
- **J9:** `_rank = Rank(_skill_rank) if _skill_rank else None`. This uses the chain's one reading, so the routed chain makes no extra rank read. The agent-attribute fallback goes: no code sets it (A1).
- **J11:** move the ontology attribute read inside the existing `try`, and log at debug what the `except` drops (Tier 2).
- **J5:** `probos-min-rank: ensign`. Update the two pinning tests and give the reason inline.

Rejected (one line each):
- One shared recall-tier helper for the three derivations (routed chain, `_recall_relevant_memories` `:12012-12035`, `proactive.py:2025-2037`). `_recall_relevant_memories` already derives the live rank (BF-263); the proactive copy still reads the agent attribute, a defect of J9's kind that this slice does not touch, and a helper would change its behaviour. This slice adds no read (follow-up F3).
- Clearing the key in `decide`. That would also clear it for the external-chain preload (`:3975-3978`), which writes the key for the chain it runs on purpose.
- Rejecting an invalid `probos-min-rank` at parse time. That is a catalog behaviour change; the data change settles this skill.
- Guarding `_compose_dm_instructions` in this slice. It is a different function with a different consumer set (follow-up F1).

## 3. Decisions

- **D1 (J1 placement).** The removal sits at `:6585`, before triage. The triage handlers do not render skill text anyway (`tests/test_ad632c_analyze_handler.py:293`, `:446`), so the earliest point is the safest. On a fresh observation nothing changes: the key was absent there already.
- **D2 (J1 scope).** Only the routed chain. The one-shot path's own reuse case (`:4138` skips loading when the key is present) is follow-up F2.
- **D3 (J9 effect by rank, with a readable trust network).** Ensign `BASIC` (was `ENHANCED`), lieutenant `ENHANCED` (same), commander `FULL` (was `ENHANCED`), senior officer `ORACLE` (was `ENHANCED`). Billet clearance and Captain grants still raise the tier (`earned_agency.py:116-129`). With no readable trust network the rank is `None` and the tier stays `ENHANCED`, as on the base. The only visible effect on production paths is the senior-officer case: the other reader of `_recall_tier`, `oracle_refs` (`query.py:330-331`, `ENHANCED` and up), is requested by no `src` chain (A3).
- **D4 (J9, `Rank(...)` on a malformed value).** It cannot happen, because `_skill_rank` is always a `Rank` value or `None` (`skill_catalog.py:292`). If it did, the `ValueError` stays inside the existing `try`, which sets `_recall_tier = None`: the gate stays shut.
- **D5 (J11 claim, scoped).** After this slice, a runtime whose `ontology` property raises no longer fails `_build_crew_complement`, and a direct-message `decide` reaches the model. It does not cover the Ward Room one-shot path, the proactive one-shot path or the routed chain when the runtime also holds a `callsign_registry`. Those reach `_compose_dm_instructions` (`:3224`, `hasattr(_rt, 'ontology')`, which lets non-`AttributeError` exceptions through), at `:4295`, `:4350`, `:6348` and `:6524` (F1).
- **D6 (J5).** As decided in #2150 comment 7709041068. `ensign` matches live behaviour exactly, so nobody's skills change, and it removes the validator error. What actually limits the skill to Chiefs is the billet: `<subordinate_activity>` reaches only agents with subordinates (`proactive.py:2571`).

## 4. Consumers

| Consumer | Why it is listed | Effect |
|---|---|---|
| `tests/test_bf1062_s2_skill_paths_agent_overlay.py` | drives the routed chain; its `_triggered` reads the key the chain writes (`:196-199`); imported by the new file | unchanged (a fresh observation each run); M2's killer |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py`, `tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py` | drive the routed chain | unchanged |
| `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py` | drives the routed chain; it sets `agent.rank = Rank.SENIOR` (`:339`) and asserts nothing about the tier; its AST check counts `_skill_standing(self)` calls in the routed chain (`:562-567`) | unchanged: P-AGT-2 adds no call; the new file imports its `_observation`, `_OneUnreadable` and `_called` |
| `tests/test_ad643a_intent_routing.py`, `test_ad1270_boot_camp_repair_a1.py`, `test_ad1270_boot_camp_trust.py`, `test_ad1347_s4_chain_lookup.py`, `test_ad644_phase1_duty_context.py`, `test_ad644_phase2_innate_faculties.py`, `test_ad666_sensorium.py`, `test_bf1016_one_decision_per_think.py`, `test_bf1016_s2_compose_reads_the_decision.py`, `test_bf1020_s2_whole_post_lookup.py`, `test_bf1020_s3_episode_sources.py`, `test_bf688_chain_priority_inheritance.py`, `test_bf934_s1_decision_routing.py` | call `_execute_chain_with_intent_routing` (grep, section 10). None asserts `_recall_tier` or the skill-text key (A6). `test_bf934_s1` intends `oracle_query` (`:43`, `:98`), but its ANALYZE supplies no `oracle_query_text`, so no lookup runs | unchanged |
| `tests/test_ad696_agentic_oracle_retrieval.py` | the Oracle gate and `_maybe_dispatch_oracle_lookup`; contexts built by hand (`:64-143`, `:165-237`) | unchanged |
| `tests/test_ad462f_memory_refs.py` | the other `_recall_tier` reader (`oracle_refs`, `:192-233`), contexts built by hand | unchanged |
| `tests/test_ad620_clearance_model.py`, `tests/test_ad622_clearance_grants.py` | `effective_recall_tier`, which P-AGT-2 now feeds with a `Rank` | unchanged (the function is untouched) |
| `tests/test_ad632f_activation_triggers.py` | the external-chain preload of the key (`:309-329`), which D2 leaves alone | unchanged |
| `tests/test_cognitive_crew_grounding.py` | calls `_build_crew_complement` with `MagicMock` runtimes (`:31-94`) and `None` (`:20-29`) | unchanged: the same single attribute read, now inside the `try` |
| `tests/test_temporal_context.py`, `tests/test_bf102_new_crew_awareness.py` | call the real `_build_temporal_context`, which calls `_build_crew_complement` | unchanged |
| `tests/test_ad984d_captain_timezone.py` (`:29`), `tests/test_ad588_telemetry_introspection.py` (`:560`) | stub `_build_crew_complement` | unchanged |
| `tests/test_ad513_phase2_manifest.py` | the ontology's `get_crew_manifest`, the input `_build_crew_complement` reads | unchanged |
| `tests/test_bf924_compilation_trust.py` | a runtime stand-in whose `trust_network` property raises (`:254-265`) and that drives `decide` (`:283`) | unchanged: P-AGT-2 reads no runtime attribute (it uses `_skill_rank`); P-AGT-3 reads only `ontology` (forwarded by `__getattr__`) |
| `tests/test_bf924_trust_inputs.py` | the BF-924 trust-input family (named in the consult) | unchanged |
| `tests/test_ad630_leadership_feedback.py` | pins the rank (`:651-665`) | two tests updated (P-T630-1) |
| `tests/test_ad634_notebook_quality.py` | parses `leadership-feedback` and scans `config/skills` (`:104-142`) for membership, not rank | unchanged |
| `tests/test_ad596e_skill_validation.py` | the validator `/skill validate` runs | unchanged |

Readers of the edited skill's `min_rank` in `src` only display it (`routers/skills.py:205`, `:231`, `:304`; `routers/agents.py:1306`; `routers/tools.py:124`; `skill_bridge.py:130`; `commands_skill.py:110`, `:220`) or filter with `.get(..., 0)` (section 1). Nothing in `src` or `config` reads `lieutenant_commander` apart from the line changed here. In `tests` it appears in one docstring of the test rewritten here (`tests/test_ad630_leadership_feedback.py:654`, which names the value the test used to pin), in a synthetic entry of `tests/test_ad643a_intent_routing.py` (`:431` and `:436`: the value is both the entry's minimum rank and the agent's rank, so the test passes at the head, where it reads as ensign) and in one docstring of `tests/test_ad634_notebook_quality.py` (`:121`) (section 11, A11; follow-up F5).

## 5. Tests

New file `tests/test_bf1065_routed_chain_standing_and_skill_data.py`. Rigs:
- **J1:** slice 2's (`s2._rig`, `s2._crew`, `s2._switch`: AD-983b's runtime, a real DB-less catalog, the Captain's switch through the real route).
- **J9:** a real `CognitiveAgent` on a real `SubTaskExecutor`. The QUERY handler passes the Oracle lookup step to the real `QueryHandler`, so the real tier gate decides.
- **J11:** slice 4's `_OneUnreadable("ontology")`.
- **J5:** the real catalog over `config/skills` and `/skill validate`'s own context builder.

| ID | Test | Premise (checked against the code it drives) | Base | Head |
|---|---|---|---|---|
| T-J1a | `test_a_switch_between_two_runs_leaves_no_skill_body_in_the_compose_request` | A triage of `ward_room_reply` + `notebook` runs phase 2 on the triage's seeds (`:6717-6729`). The trigger load writes both bodies on run 1 (`:6709`). COMPOSE's real Ward Room builder injects the key (`compose.py:144`, `:377-401`). On run 2, with both skills Off, `find_triggered_skills` returns nothing, so `:6712` runs and nothing is written | **red**: `AssertionError` on `not any(body in second ...)` (the second request carries `# all-note body`) | green |
| T-J1b | `test_a_second_run_that_loads_no_triggered_skill_carries_no_earlier_body` | `notebook` is not a communication action: the chain returns `None` after the load and hands the observation to the single call | **red**: `AssertionError` on `'_augmentation_skill_instructions' not in observation` | green |
| T-J9a | `test_the_oracle_query_follows_the_live_rank[senior_officer]` | trust 0.9 -> `senior_officer` (`crew_profile.py:46-47`); the post has clearance `""`; `oracle_query` with `oracle_query_text` triggers `_maybe_dispatch_oracle_lookup` (`:6636-6637`, `:5979-5988`); QUERY context is not filtered (`sub_task.py:613`); the gate needs `ORACLE` (`query.py:258`) | **red**: `AssertionError: [] == ['coolant loop history']` | green |
| | `...[ensign]` (trust 0.3) | `BASIC`, refused | green (refused as `ENHANCED`) | green |
| T-J9b | `test_the_recall_tier_is_the_live_rank_s[ensign/lieutenant/commander/senior_officer]` | trust 0.3 / 0.6 / 0.75 / 0.9 -> `BASIC` / `ENHANCED` / `FULL` / `ORACLE` (`earned_agency.py:64-71`) | **red** x3: `ENHANCED == BASIC`, `ENHANCED == FULL`, `ENHANCED == ORACLE`; lieutenant green | green |
| T-J9c | `test_an_agent_rank_attribute_is_not_read` | no trust network -> `_skill_rank` is `None` (`skill_catalog.py:286`); `agent.rank = Rank.SENIOR` is set | **red**: `RecallTier.ORACLE == RecallTier.ENHANCED` | green |
| T-J9d | `test_an_oracle_billet_still_grants_the_oracle_to_an_ensign` | trust 0.3 + post clearance `ORACLE` -> `ORACLE` (`earned_agency.py:119-123`) | green (guard) | green |
| T-J9e | `test_the_recall_tier_takes_the_chain_s_one_reading` | AST of `_execute_chain_with_intent_routing`: no `getattr(self, 'rank', ...)`, no `from_trust` call, exactly one `_skill_standing` call, and the P-AGT-2 assignment present | **red**: `["getattr(self, 'rank', None)"] == []` | green |
| T-J11a | `test_the_crew_complement_is_empty_when_the_ontology_cannot_be_read` | `_OneUnreadable("ontology")` raises `RuntimeError` (`s4:148-152`), which `getattr(..., None)` does not catch | **red**: `RuntimeError: ontology unavailable` raised from `_build_crew_complement` (`:10540`) | green (`""`) |
| T-J11b | `test_a_direct_message_decide_returns_a_decision_when_the_ontology_cannot_be_read` | `decide` -> `_decide_via_llm` -> `_build_user_message` (DM branch) -> `_build_temporal_context` (`:11007`) -> `_build_crew_complement` (`:9368`). `decide` has no catch that turns an exception into an error decision (A9). The DM branch does not call `_compose_dm_instructions` (`:4252-4297`) | **red**: `RuntimeError: ontology unavailable` (same frame) | green (probe P1) |
| T-J5a | `test_no_shipped_skill_declares_a_rank_the_catalog_does_not_know` | `validate_all` with `_build_shell_validation_context(SimpleNamespace())` checks `min_rank` against `_RANK_ORDER` (`commands_skill.py:311`, `skill_catalog.py:771-776`) | **red**: `[('leadership-feedback', "Invalid rank 'lieutenant_commander' ...")] == []` | green |
| T-J5b | `test_leadership_feedback_reaches_every_rank_as_before[commander/ensign/lieutenant/senior_officer]` | an unknown rank already reads as 0, and `ensign` is 0 | green x4 (guard: nobody's skills change) | green |

**Red-first** (the new file and P-T630-1 against the base `src` and `config`): **13 red, 7 green of 20 cases**.
- New file: 11 red (T-J1a, T-J1b, T-J9a[senior_officer], T-J9b x3, T-J9c, T-J9e, T-J11a, T-J11b, T-J5a) and 7 green (T-J9a[ensign], T-J9b[lieutenant], T-J9d, T-J5b x4).
- P-T630-1: `test_skill_loads_for_chief_rank` is red with `'lieutenant_commander' == 'ensign'`, and `test_skill_kept_for_every_rank` is red with `KeyError: 'lieutenant_commander'`.
- No other test is expected to turn red (section 4).

**Focused command:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1065_routed_chain_standing_and_skill_data.py tests/test_ad630_leadership_feedback.py tests/test_ad634_notebook_quality.py tests/test_ad596e_skill_validation.py tests/test_ad643a_intent_routing.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad462f_memory_refs.py tests/test_ad620_clearance_model.py tests/test_ad622_clearance_grants.py tests/test_ad632f_activation_triggers.py tests/test_cognitive_crew_grounding.py tests/test_temporal_context.py tests/test_bf102_new_crew_awareness.py tests/test_ad984d_captain_timezone.py tests/test_ad588_telemetry_introspection.py tests/test_ad513_phase2_manifest.py tests/test_bf924_trust_inputs.py tests/test_bf924_compilation_trust.py tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_ad1270_boot_camp_repair_a1.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1347_s4_chain_lookup.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_ad666_sensorium.py tests/test_bf1016_one_decision_per_think.py tests/test_bf1016_s2_compose_reads_the_decision.py tests/test_bf1020_s2_whole_post_lookup.py tests/test_bf1020_s3_episode_sources.py tests/test_bf688_chain_priority_inheritance.py tests/test_bf934_s1_decision_routing.py -q -n 0`

### What this proves

- J1: a run of the routed chain sends no skill body loaded by an earlier run. This holds for the phase 2 COMPOSE request (T-J1a, the real compose builder) and for the observation handed to the single call (T-J1b), after the Captain's switch through the real route.
- J9: the routed chain's tier is the live rank's for every rank band (T-J9b). A senior officer by trust with no Oracle billet gets an answer from the real Oracle gate (T-J9a), billets still count (T-J9d), and no agent attribute or extra rank read is used (T-J9c, T-J9e).
- J11: a raising `ontology` property costs the roster block, and a direct-message `decide` reaches the model (T-J11a, T-J11b).
- J5: no shipped skill fails `/skill validate`'s rank check, and every rank keeps `leadership-feedback` (T-J5a, T-J5b).

### What this does not prove

- The Ward Room and proactive one-shot paths, and the routed chain, under a raising `ontology` when the runtime holds a `callsign_registry` (D5, F1).
- The one-shot path's own reuse case (D2, F2).
- That production ever reuses an observation across routed runs (J1 is injected-only; not checked on the vessel).
- The vessel's count of senior officers by trust without an Oracle billet (section 5b).

## 5b. What the Captain sees, and the live check

- A crew member at `senior_officer` by trust (0.85 and up) can now use the Oracle lookup in Ward Room and proactive routed turns when its triage asks for it, with one `ORACLE_LOOKUP_DISPATCHED` event per answered lookup (`query.py:292-302`). Before, that crew member was refused unless the billet carried Oracle clearance (`config/ontology/organization.yaml:30`, `:41`, `:59`, `:82`). The extra cost is one Oracle query per such turn, at most once per chain (`:5972`, `:6549`).
- `/skill validate` no longer reports `leadership-feedback`, and the skill panels and API show its minimum rank as `ensign`. Nobody gains or loses the skill.
- J1 and J11 are injected-only, so the vessel shows no change.
- **Live check (optional, read-only, not run):** after the Captain's restart, list the crew whose trust is 0.85 or more and whose post clearance is not `ORACLE`. Those are the crew members for whom this slice changes the Oracle outcome.

## 6. Implementation

Each SEARCH occurs exactly once in its base file. The files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/cognitive/cognitive_agent.py`

**P-AGT-1** (J1, `:6581-6586`)

SEARCH:
```python
        # AD-643b: Inject eligible trigger awareness for ANALYZE prompt
        # BF-1062 (#2150): the list follows the Captain's per-agent skill switch, and
        # a reused observation never carries an older list forward (the BF-934 rule
        # above): a switch can empty the list, and an empty list is not written.
        observation.pop("_eligible_triggers", None)
        catalog = getattr(self, '_cognitive_skill_catalog', None)
```

REPLACE:
```python
        # AD-643b: Inject eligible trigger awareness for ANALYZE prompt
        # BF-1062 (#2150): the list follows the Captain's per-agent skill switch, and
        # a reused observation never carries an older list forward (the BF-934 rule
        # above): a switch can empty the list, and an empty list is not written.
        observation.pop("_eligible_triggers", None)
        # BF-1065 (#2143): the same rule for this run's skill text. The no-decision
        # load and the trigger load below write it only when they load something, and
        # COMPOSE, REFLECT and the single call read it as found, so text from an
        # earlier run (a skill since switched Off) would reach the next request.
        observation.pop("_augmentation_skill_instructions", None)
        catalog = getattr(self, '_cognitive_skill_catalog', None)
```

**P-AGT-2** (J9, `:6526-6548`)

SEARCH:
```python
        # AD-696: Resolve recall tier for the agentic-oracle gate (DLog #6).
        # Mirrors the existing AD-620 resolver call at cognitive_agent.py:5007-5019
        # line-for-line — same import, same narrowed args (ontology + clearance_grant_store,
        # NOT _rt itself).
        try:
            from probos.earned_agency import (
                effective_recall_tier, resolve_billet_clearance,
                resolve_active_grants, RecallTier,
            )
            _rank = getattr(self, "rank", None)
            _billet_clearance = resolve_billet_clearance(
```

REPLACE:
```python
        # AD-696: Resolve recall tier for the agentic-oracle gate (DLog #6).
        # BF-1065 (#2143): the rank is the live one this chain read above for its skill
        # readers (``_skill_standing``: trust through ``Rank.from_trust``, BF-263), not an
        # agent ``rank`` attribute, which no code sets. With no readable trust network it
        # is None and the tier is the rank-less default. Billet clearance and grants are
        # read as before (ontology + clearance_grant_store, NOT _rt itself).
        try:
            from probos.crew_profile import Rank
            from probos.earned_agency import (
                effective_recall_tier, resolve_billet_clearance,
                resolve_active_grants, RecallTier,
            )
            _rank = Rank(_skill_rank) if _skill_rank else None
            _billet_clearance = resolve_billet_clearance(
```

**P-AGT-3** (J11, `:10539-10548`)

SEARCH:
```python
        rt = getattr(self, '_runtime', None)
        if not rt or not getattr(rt, 'ontology', None):
            return ""

        try:
            manifest = rt.ontology.get_crew_manifest(
                callsign_registry=getattr(rt, 'callsign_registry', None),
            )
        except Exception:
            return ""
```

REPLACE:
```python
        rt = getattr(self, '_runtime', None)
        if not rt:
            return ""

        # BF-1065 (#2143): the ontology attribute read sits inside the guard too, so a
        # runtime whose ``ontology`` property raises costs this block, not the caller's
        # ``decide`` (the BF-924 finding-4 shape; ``read_runtime_skill_standing`` reads
        # the attribute the same way). Tier 2: the roster is left out, logged at debug.
        try:
            ontology = getattr(rt, 'ontology', None)
            if not ontology:
                return ""
            manifest = ontology.get_crew_manifest(
                callsign_registry=getattr(rt, 'callsign_registry', None),
            )
        except Exception:
            logger.debug(
                "BF-1065: crew complement unavailable for %s",
                getattr(self, 'agent_type', ''), exc_info=True,
            )
            return ""
```

### Section 2: `config/skills/leadership-feedback/SKILL.md`

**P-SKL-1** (J5, `:11-13`)

SEARCH:
```
  probos-min-proficiency: 1
  probos-min-rank: lieutenant_commander
  probos-intents: "proactive_think"
```

REPLACE:
```
  probos-min-proficiency: 1
  probos-min-rank: ensign
  probos-intents: "proactive_think"
```

### Section 3: `tests/test_ad630_leadership_feedback.py`

**P-T630-1** (J5, `:651-665`). Both tests enforced the defect. They are updated with the reason inline, not deleted; the second is renamed because its old name asserts the opposite of the shipped behaviour.

SEARCH:
```python
    def test_skill_loads_for_chief_rank(self):
        from probos.cognitive.skill_catalog import parse_skill_file
        entry = parse_skill_file(self._SKILL_PATH)
        assert entry is not None
        assert entry.min_rank == "lieutenant_commander"

    def test_skill_not_loaded_for_ensign(self):
        """Ensign rank is below lieutenant_commander -- skill should be filtered."""
        from probos.cognitive.skill_catalog import parse_skill_file
        entry = parse_skill_file(self._SKILL_PATH)
        rank_order = ["ensign", "lieutenant_junior", "lieutenant", "lieutenant_commander", "commander", "captain"]
        min_rank = entry.min_rank
        min_idx = rank_order.index(min_rank) if min_rank in rank_order else 0
        ensign_idx = rank_order.index("ensign")
        assert ensign_idx < min_idx, "Ensign should be below lieutenant_commander"
```

REPLACE:
```python
    def test_skill_loads_for_chief_rank(self):
        """BF-1065 (#2143): the declared rank is a catalog rank, ``ensign``.

        This test pinned ``lieutenant_commander``, which is not one of the catalog's
        ranks (``skill_catalog._RANK_ORDER``): the loaders read an unknown value as
        ensign and ``/skill validate`` reported it. The skill now declares ``ensign``,
        the behaviour it already had. A Chief still gets it; what scopes it to Chiefs
        is the billet (it acts only on ``<subordinate_activity>``), not the rank.
        """
        from probos.cognitive.skill_catalog import _RANK_ORDER, parse_skill_file
        entry = parse_skill_file(self._SKILL_PATH)
        assert entry is not None
        assert entry.min_rank == "ensign"
        assert entry.min_rank in _RANK_ORDER

    def test_skill_kept_for_every_rank(self):
        """BF-1065 (#2143): was ``test_skill_not_loaded_for_ensign``, which compared the
        invalid rank against a rank list the catalog does not use. Every catalog rank,
        ensign included, is at or above the declared minimum."""
        from probos.cognitive.skill_catalog import _RANK_ORDER, parse_skill_file
        entry = parse_skill_file(self._SKILL_PATH)
        floor = _RANK_ORDER[entry.min_rank]
        assert all(order >= floor for order in _RANK_ORDER.values())
```

### Section 4: `tests/test_bf1065_routed_chain_standing_and_skill_data.py` (new file, full) (P-NEW-1)

```python
"""BF-1065 (#2143, wave 1 slice 1): the routed chain's skill text and recall tier,
the crew roster's ontology guard, and the rank ``leadership-feedback`` declares.

- J1: a reused observation never carries an earlier run's skill bodies into the
  next request (the routed chain removes the key before its lookup).
- J9: the routed chain's recall tier comes from the live rank the chain already
  reads for its skill readers (BF-263, BF-1062 slice 4): a senior officer by trust
  with no Oracle billet passes the Oracle query, and an ensign reads BASIC.
- J11: ``_build_crew_complement`` reads the ontology inside its guard, so a runtime
  whose ``ontology`` property raises costs the roster, not a direct-message ``decide``.
- J5: the shipped ``leadership-feedback`` skill declares a catalog rank.

Rigs: slice 2's (AD-983b's runtime, a real catalog, the Captain's switch through
the real route) for J1; a real ``CognitiveAgent`` on a real ``SubTaskExecutor``
whose QUERY step passes the Oracle lookup to the real ``QueryHandler`` for J9;
slice 4's ``_OneUnreadable`` runtime for J11; the real catalog over
``config/skills`` and ``/skill validate``'s own context for J5.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import textwrap
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.skill_catalog import _RANK_ORDER, CognitiveSkillCatalog
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from probos.cognitive.sub_tasks.query import QueryHandler
from probos.crew_profile import Rank
from probos.earned_agency import RecallTier
from probos.experience.commands.commands_skill import _build_shell_validation_context
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s4_department_and_rank_for_the_skill_loaders as s4

_SHIPPED_SKILLS = Path(__file__).resolve().parent.parent / "config" / "skills"
_AGENT_TYPE = "science_officer"
_NOTE_BODIES = ("# all-note body", "# sci-note body")  # slice 2's notebook skills for a science ensign
_QUERY_TEXT = "coolant loop history"


# --- J1: a run's skill text is this run's ------------------------------------------


class _Replying:
    """ANALYZE with no model call: a reply and a notebook entry, so phase 2 runs on the seeds."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["ward_room_reply", "notebook"]}, success=True,
        )


class _ComposeRequest:
    """COMPOSE with no model call: it builds the real Ward Room compose request and keeps its system prompt."""

    def __init__(self) -> None:
        self.system_prompt: str | None = None

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.system_prompt, _user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _compose_request(agent: Any, observation: dict) -> str:
    """One routed turn through phase 2 on ``observation``: the system prompt COMPOSE built."""
    compose = _ComposeRequest()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, _Replying())
    executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    decision = asyncio.run(agent._execute_chain_with_intent_routing(observation))
    assert decision is not None and compose.system_prompt is not None
    return compose.system_prompt


def _notebook_run(agent: Any, observation: dict) -> None:
    """One routed run on ``observation`` whose triage intends ``notebook`` only."""
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, s2._Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    # notebook is not a communication action: the chain loads, then hands the turn to the single call (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None


def _switch_the_notebook_skills_off(client: Any) -> None:
    for skill in ("all-note", "sci-note"):
        s2._switch(client, "sci-1", skill, False, "off for this agent")


def test_a_switch_between_two_runs_leaves_no_skill_body_in_the_compose_request(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = s4._observation()
    first = _compose_request(agent, observation)
    assert all(body in first for body in _NOTE_BODIES), first  # premise: run 1 sends both bodies
    _switch_the_notebook_skills_off(client)

    second = _compose_request(agent, observation)

    assert agent._augmentation_skills_used == []
    assert not any(body in second for body in _NOTE_BODIES), second
    assert "_augmentation_skill_instructions" not in observation


def test_a_second_run_that_loads_no_triggered_skill_carries_no_earlier_body(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = s4._observation()
    _notebook_run(agent, observation)
    text = observation.get("_augmentation_skill_instructions", "")
    assert all(body in text for body in _NOTE_BODIES), text  # premise: run 1 wrote both bodies
    _switch_the_notebook_skills_off(client)

    _notebook_run(agent, observation)

    assert agent._augmentation_skills_used == []
    assert "_augmentation_skill_instructions" not in observation


# --- J9: the recall tier is the live rank's ----------------------------------------


class _Oracle:
    """Ship's Records with no store: it answers every query and records it."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query_formatted(
        self, *, query_text: str, agent_id: str, k_per_tier: int, tiers: Any, max_chars: int,
    ) -> str:
        self.queries.append(query_text)
        return f"[records: {query_text}]"


class _Ontology:
    """The two ontology reads the routed chain makes: department (skills) and post (billet clearance)."""

    def __init__(self, clearance: str = "") -> None:
        self._clearance = clearance

    def get_agent_department(self, agent_type: str) -> str | None:
        return "science" if agent_type == _AGENT_TYPE else None

    def get_post_for_agent(self, agent_type: str) -> Any:
        return SimpleNamespace(clearance=self._clearance) if agent_type == _AGENT_TYPE else None


class _ShipRuntime:
    """A runtime holding the ontology, the trust network and the Oracle; nothing else is wired."""

    def __init__(self, ontology: Any, trust_network: Any, oracle: Any) -> None:
        self.ontology = ontology
        self.trust_network = trust_network
        self.oracle = oracle


class _RecordsQuery:
    """QUERY: the triage's step reads nothing; the Oracle lookup step goes to the real QueryHandler and its tier gate."""

    def __init__(self, runtime: Any) -> None:
        self._real = QueryHandler(runtime)

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        if spec.name == "oracle-agentic-lookup":
            return await self._real(spec, context, prior_results)
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name, result={}, success=True)


class _AsksTheRecords:
    """ANALYZE with no model call: it asks Ship's Records and intends a notebook entry (no phase 2)."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["oracle_query", "notebook"], "oracle_query_text": _QUERY_TEXT},
            success=True,
        )


def _officer_with_records(score: float | None, clearance: str = "") -> tuple[CognitiveAgent, _Oracle]:
    """A real science_officer; ``score`` None means no trust network on its runtime."""
    oracle = _Oracle()
    trust = None if score is None else s2._Trust({"sci-1": score})
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = _ShipRuntime(_Ontology(clearance), trust, oracle)
    return agent, oracle


def _records_run(agent: CognitiveAgent) -> dict:
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, _RecordsQuery(agent._runtime))
    executor.register_handler(SubTaskType.ANALYZE, _AsksTheRecords())
    agent.set_sub_task_executor(executor)
    observation = s4._observation()
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    return observation


@pytest.mark.parametrize(("score", "answered"), [(0.9, True), (0.3, False)], ids=["senior_officer", "ensign"])
def test_the_oracle_query_follows_the_live_rank(score: float, answered: bool) -> None:
    """No Oracle billet (post clearance ""): the live rank alone decides the gate."""
    agent, oracle = _officer_with_records(score)

    observation = _records_run(agent)

    if answered:
        assert oracle.queries == [_QUERY_TEXT]
        assert observation.get("_oracle_context") == f"[records: {_QUERY_TEXT}]"
    else:
        assert oracle.queries == []
        assert "_oracle_context" not in observation


@pytest.mark.parametrize(
    ("score", "tier"),
    [(0.3, RecallTier.BASIC), (0.6, RecallTier.ENHANCED), (0.75, RecallTier.FULL), (0.9, RecallTier.ORACLE)],
    ids=["ensign", "lieutenant", "commander", "senior_officer"],
)
def test_the_recall_tier_is_the_live_rank_s(score: float, tier: RecallTier) -> None:
    agent, _oracle = _officer_with_records(score)

    assert _records_run(agent)["_recall_tier"] == tier


def test_an_agent_rank_attribute_is_not_read() -> None:
    """No trust network: the rank-less default (ENHANCED); an attribute on the agent never counts."""
    agent, oracle = _officer_with_records(None)
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    observation = _records_run(agent)

    assert observation["_recall_tier"] == RecallTier.ENHANCED
    assert oracle.queries == []


def test_an_oracle_billet_still_grants_the_oracle_to_an_ensign() -> None:
    agent, oracle = _officer_with_records(0.3, clearance="ORACLE")

    observation = _records_run(agent)

    assert observation["_recall_tier"] == RecallTier.ORACLE
    assert oracle.queries == [_QUERY_TEXT]


def test_the_recall_tier_takes_the_chain_s_one_reading() -> None:
    """No agent rank attribute, no extra trust read: the tier uses the chain's one ``_skill_standing``."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(CognitiveAgent._execute_chain_with_intent_routing)))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]

    rank_reads = [
        ast.unparse(call) for call in calls
        if s4._called(call) == "getattr" and len(call.args) >= 2 and ast.unparse(call.args[1]) == "'rank'"
    ]
    assert rank_reads == []
    assert [s4._called(call) for call in calls].count("_skill_standing") == 1
    assert "from_trust" not in [s4._called(call) for call in calls]
    assigns = {ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.Assign)}
    assert "_rank = Rank(_skill_rank) if _skill_rank else None" in assigns


# --- J11: the roster's ontology read is guarded -------------------------------------


def test_the_crew_complement_is_empty_when_the_ontology_cannot_be_read() -> None:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent.agent_type = _AGENT_TYPE
    agent._runtime = s4._OneUnreadable("ontology")

    assert agent._build_crew_complement() == ""


def test_a_direct_message_decide_returns_a_decision_when_the_ontology_cannot_be_read() -> None:
    """The direct-message request builds its temporal block, which holds the roster (BF-924 finding-4 shape)."""
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = s4._OneUnreadable("ontology")
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({
        "intent": "direct_message", "params": {"text": "What is the coolant reading?"},
    }))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1


# --- J5: the shipped skills declare catalog ranks -----------------------------------


def _shipped_catalog() -> CognitiveSkillCatalog:
    catalog = CognitiveSkillCatalog(skills_dir=_SHIPPED_SKILLS)  # no DB: the scan fills the cache
    asyncio.run(catalog.scan_and_register())
    return catalog


def test_no_shipped_skill_declares_a_rank_the_catalog_does_not_know() -> None:
    """``/skill validate``'s own context (no skill registry, no callsigns): no rank error on any shipped skill."""
    results = asyncio.run(_shipped_catalog().validate_all(_build_shell_validation_context(SimpleNamespace())))

    assert "leadership-feedback" in {r.skill_name for r in results}
    rank_errors = [(r.skill_name, e) for r in results for e in r.errors if e.startswith("Invalid rank")]
    assert rank_errors == []


@pytest.mark.parametrize("rank", sorted(_RANK_ORDER))
def test_leadership_feedback_reaches_every_rank_as_before(rank: str) -> None:
    """An unknown rank already read as ensign, so declaring ensign changes nobody's skills."""
    found = _shipped_catalog().find_augmentation_skills(intent_name="proactive_think", agent_rank=rank)

    assert "leadership-feedback" in {entry.name for entry in found}
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-AGT-1: drop the new `pop` | T-J1a, T-J1b |
| M2 | P-AGT-1: move the `pop` to just before `# --- Phase 2` (after the trigger load) | T-J1a (run-1 premise), T-J1b (premise), `tests/test_bf1062_s2_skill_paths_agent_overlay.py::test_trigger_off_removes_a_department_default` (its `_triggered` text check) |
| M3 | P-AGT-1: `pop` only inside the trigger load's `if entries:` | T-J1a, T-J1b (run 2 has no entries) |
| M4 | P-AGT-2 back to `_rank = getattr(self, "rank", None)` | T-J9a[senior_officer], T-J9b[ensign, commander, senior_officer], T-J9c, T-J9e |
| M5 | P-AGT-2 with BF-263's fallback: `Rank(_skill_rank) if _skill_rank else getattr(self, "rank", None)` | T-J9c, T-J9e |
| M6 | P-AGT-2 as a separate read: `_rank = Rank.from_trust(_rt.trust_network.get_score(self.id))` | T-J9e; T-J9c (no trust network: `AttributeError` -> `_recall_tier = None`) |
| M7 | P-AGT-2: `_rank = None` | T-J9a[senior_officer], T-J9b[ensign, commander, senior_officer], T-J9e |
| M8 | P-AGT-3: the `ontology` read moved back out of the `try` | T-J11a, T-J11b |
| M9 | P-SKL-1 back to `lieutenant_commander` | T-J5a, `test_ad630...::TestSkillContent::test_skill_loads_for_chief_rank`, `::test_skill_kept_for_every_rank` |
| M10 | P-SKL-1 to `commander` | T-J5b[ensign], T-J5b[lieutenant], `test_ad630...::test_skill_loads_for_chief_rank` |

**Equivalent (not run):** P-AGT-3 without `if not ontology: return ""`. A `None` ontology then raises `AttributeError` inside the `try` and returns `""`, so the output is the same (only a debug line differs).
**Totals:** 10 to kill. One campaign of record against the overlay of section 6, on the base named in the header, recording each changed file's sha256. A Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- `_compose_dm_instructions` (`:3216-3240`, F1); `_decide_via_llm`'s preload rule (`:4135-4141`) and the external-chain preload (`:3975-3978`) (F2).
- The recall-tier derivations of `_recall_relevant_memories` (`:12009-12035`) and `proactive.py:2025-2037`; `effective_recall_tier`, `recall_tier_from_rank`; the Oracle and refs gates (`query.py`).
- The skill catalog's parsing and filtering; the other three shipped skills; `docs/development/roadmap-era-5-completed.md:5321` (a historical record that names the old minimum).
- No event, schema, config field, doc or new cross-layer import. `cognitive_agent.py` gains a function-local import of `probos.crew_profile.Rank`, as `:12018` already has.

## 9. Acceptance Criteria

1. Section 6 applies to the base: every SEARCH occurs once. After the build `git status` shows only the four files in the header.
2. Red-first as section 5 states: 13 red and 7 green of 20, each red with the failure named there.
3. The focused command is green at the head.
4. The mutation campaign of section 7 kills M1-M10, recorded once.
5. The broad gate is run once for the wave (three slices), with a receipt, by the orchestrator.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-14, `f2c01b63c`)

```
Grep "_augmentation_skill_instructions|_eligible_triggers|_recall_tier|_skill_rank|getattr\(self, \"rank\"|effective_recall_tier|def _build_crew_complement|def _execute_chain_with_intent_routing|read_runtime_skill_standing" src/probos/cognitive/cognitive_agent.py
  3978: observation["_augmentation_skill_instructions"] = _aug
  4138: if "_augmentation_skill_instructions" not in observation:
  4141: observation["_augmentation_skill_instructions"] = _aug_instructions
  6458: async def _execute_chain_with_intent_routing(self, observation: dict) -> dict | None:
  6521: _skill_dept, _skill_rank = _skill_standing(self)
  6535: _rank = getattr(self, "rank", None)
  6544: observation["_recall_tier"] = effective_recall_tier(
  6548: observation["_recall_tier"] = None  # Gate-closed by default
  6585: observation.pop("_eligible_triggers", None)
  6644: observation["_augmentation_skill_instructions"] = _aug
  6709: observation["_augmentation_skill_instructions"] = "".join(parts)
  10533: def _build_crew_complement(self) -> str:
  11495: _aug_skill = observation.get("_augmentation_skill_instructions")
  11697: _aug_skill = observation.get("_augmentation_skill_instructions")
Read cognitive_agent.py:6458-6732 (the routed chain), :402-417 (_skill_standing), :10533-10572, :9291-9372, :4170-4297, :3884-3933, :3998-4022, :5962-6028, :12000-12037
Grep "if not rt or not getattr\(rt, 'ontology', None\)|AD-696: Resolve recall tier|manifest = rt\.ontology\.get_crew_manifest|^logger = " cognitive_agent.py
  74: logger = logging.getLogger(__name__)    6526: # AD-696: Resolve recall tier ...    10540, 10544 (once each)
Grep "_compose_dm_instructions\(" cognitive_agent.py -> 4295, 4350, 6348, 6524 (def 3216; hasattr(_rt, 'ontology') at 3224)
Grep "_build_crew_complement" src tests -> cognitive_agent.py:1248 (sensorium inventory), :9368 (only call), :10533; tests: test_ad588:560, test_ad984d:29, test_cognitive_crew_grounding:23-94
Read earned_agency.py:60-170 -> recall_tier_from_rank 64-71; effective_recall_tier 103-131 (None rank -> ENHANCED at 114); resolve_billet_clearance 134-149 (catches); resolve_active_grants 152-169
Grep "class Rank|def from_trust" crew_profile.py -> 35-52 (ENSIGN/LIEUTENANT/COMMANDER/SENIOR="senior_officer")
Read skill_catalog.py:255-330 -> read_skill_standing (rank = Rank.from_trust(score).value, 292), read_runtime_skill_standing (ontology read guarded 315-319)
Read skill_catalog.py:30-35 (_RANK_ORDER), :367-402 (start, scan_and_register), :416-418 (register: cache first), :735-776 (validate_skill, Invalid rank), :813-825 (validate_all)
Read commands_skill.py:303-339 -> _build_shell_validation_context: valid_ranks = set(_RANK_ORDER.keys()) at 311
Read sub_tasks/query.py:240-378, :494-591 -> oracle gate 257-262; refs gate 330-335; QueryHandler(runtime) 506; ops table 473-474
Read sub_tasks/compose.py:71-145, :375-404 -> _inject_skills at 144 reads the key at 377
Grep "_augmentation_skill_instructions" src -> reflect.py:108, 196, 278; compose.py:377 (plus the cognitive_agent lines above)
Grep "context_keys" sub_task.py -> 613: filter skipped for QUERY
Grep "def decided_actions|def normalise_intended_actions" sub_task.py -> 104-128 (list items kept, lowercased)
Read config/skills/leadership-feedback/SKILL.md:1-25 -> 12: probos-min-rank: lieutenant_commander; 20: "You are a Department Chief."
Read tests/test_ad630_leadership_feedback.py:640-679 -> 651-665 pin lieutenant_commander
Read tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py:1-605 -> _OneUnreadable 135-158, _observation 283-294, _turn 396-410, decide test 512-524, _called 544-551, AST counts 554-604
Read tests/test_bf1062_s2_skill_paths_agent_overlay.py:1-313 -> _rig 78, _switch 88, _Trust 116, _StandingRuntime 126, _crew 134-147, _Query 158, _Analysis 165, _triggered 178-200, trigger tests 270-313
Read tests/test_bf924_compilation_trust.py:250-299 -> _RuntimeWithUnreadableTrustNetwork 254-265
Grep "_execute_chain_with_intent_routing" tests -> 17 files (section 4 rows 1-5)
git ls-files --eol -> cognitive_agent.py, SKILL.md, test_ad630: i/lf w/crlf
```

## 11. Absence Verified (2026-12-14)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | no `src` code sets an agent's `rank` | Grep `\.rank\s*=[^=]\|setattr\([^)]*"rank"` in `src` | no matches | yes |
| A2 | `_recall_tier` has two readers in `src`, both gates | Grep `_recall_tier` in `src` | writers `cognitive_agent.py:6544,6548`; readers `query.py:257,330`; other hits are a local variable (`:12035`, `proactive.py:2037`) or prose | yes |
| A3 | no production chain requests `oracle_refs` | Grep `oracle_refs` outside `tests/`, `prompts/`, `docs/`, `Reviews/` | `query.py` (definition + table) and `decisions-era-4-evolution.md` only | yes |
| A4 | the skill-text key's writers and readers are the ones in section 1 | Grep `_augmentation_skill_instructions` in `src` | 3978, 4138, 4141, 6644, 6709, 11495, 11697; reflect.py 108/196/278; compose.py 377 | yes |
| A5 | the file names are new | Glob `prompts/bf-106[5-7]*`, `tests/test_bf1065*` | none | yes |
| A6 | no routed-chain test asserts `_recall_tier` or the key | Grep `_recall_tier\|RecallTier\|_augmentation_skill_instructions\|oracle_query` over the 16 routed files other than s2 | `test_ad643a` docstrings (515, 523), `test_bf934_s1` intended lists (43, 98, 164) | yes |
| A7 | no other shipped skill has a rank outside the catalog | Glob `config/skills/**/SKILL.md`; Grep `probos-min-rank` | 4 skills; 3 `ensign`, 1 `lieutenant_commander` | yes |
| A8 | `validate_all` does not run at boot | Grep `validate_all\(` in `src` | `commands_skill.py:339`, `routers/skills.py:367` (+ definition) | yes |
| A9 | `decide` turns no exception into an error decision | Grep `"action": "error"` in `cognitive_agent.py` | 3892 only (no LLM client) | yes |
| A10 | tests with a raising `ontology` or `trust_network` property | Grep `def (ontology\|trust_network)\(self\)` in `tests` | s4 149/155, `test_bf924_compilation_trust.py:264` | yes; both in the focused command |
| A11 | `lieutenant_commander` appears nowhere else in `src`, `config` or `tests` that reads it | `git grep -n -I lieutenant_commander -- src config tests` at the head (the enumeration of review round 1, R3) | none in `src` or `config`; in `tests`: `test_ad630_leadership_feedback.py:654` (a docstring in the test rewritten here, naming the value it used to pin), `test_ad643a_intent_routing.py:431,436` (executable: a synthetic entry and an agent rank) and `test_ad634_notebook_quality.py:121` (a docstring) | **no as first written**; corrected (docs: one historical line, section 8; follow-up F5) |
| A12 | nothing in the routed chain reads `runtime.oracle` except the query ops | Grep `["']oracle["']\)\|\.oracle\b` in `cognitive_agent.py` | none | yes |

## 12. Check again at build time (probes for the orchestrator)

- **P1.** Run T-J11b against the base: it must fail with `RuntimeError: ontology unavailable`, and the traceback must pass through `_build_crew_complement`. At the head it must pass. If at the head it fails later in the direct-message path, stop and return to the Architect: D5's claim does not hold.
- **P2.** T-J1a at the base must fail at the second-run body assertion, not at the run-1 premise or with an error from reusing the dict. The same applies to T-J1b.
- **P3.** T-J9a[senior_officer] at the head: `oracle.queries == ['coolant loop history']`. This confirms the executor passes `_recall_tier` to the QUERY step and that `_RecordsQuery` matches the step name `oracle-agentic-lookup` (`:5997`).
- **P4.** T-J5a at the head: `_build_shell_validation_context(SimpleNamespace())` runs, and only rank errors are compared.

## 13. Prior Art and Blind Spots

- This is a bug-fix slice made of four local corrections. The prior-art review applies to new capability and design work, so no external search was run. Internal precedent used: BF-934 and BF-1062's removal of the keys the routed chain writes (`_intended_actions` and `_eligible_triggers`) before the lookups that write them (`:6470-6471`, `:6581-6585`); BF-263's live-rank derivation; BF-924 finding 4's guarded attribute read; and #2150 comment 7709041068 for J5.
- **Blind spots recorded:**
  - (1) The issue's J1 named only the two request builders. COMPOSE (`compose.py:377`) and REFLECT (`reflect.py:108`, `:196`, `:278`) read the key too, and T-J1a crosses the COMPOSE seam.
  - (2) The issue's J9 said nothing reads the ensign over-grant. `oracle_refs` does read it (`query.py:330`, `ENHANCED` and up), but no `src` chain requests it (A3). If one ever does, ensigns are refused in the routed chain after this slice, which matches AD-462f's design ("Lieutenant+").
  - (3) The issue's J11 named the direct-message, Ward Room and proactive paths. Only the direct-message path is settled by moving this one read (D5, F1).

## 14. Rollout

J1, J9, J11 and J5 land as **one change commit**. They are disjoint lines in three files plus one test file, and they share one focused command and one gate. Splitting them would add commits without separating any risk.

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 1 slice 1: the routed chain's skill text and recall tier, the crew roster's ontology guard and a skill's declared rank (Refs #2143)` (this file).
2. `#2143: the routed chain starts each run without an earlier run's skill text and takes its recall tier from the live rank, the crew roster survives an unreadable ontology, and leadership-feedback declares a catalog rank (Refs #2143)` (`cognitive_agent.py`, `SKILL.md`, `test_ad630_leadership_feedback.py`, the new test file).
3. `#2143: the tracker entries of wave 1 slice 1 (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1065 (2026-12-14), #2143 wave 1 slice 1 -- the routed chain's skill text and recall tier, the crew roster's ontology guard, and leadership-feedback's rank.**
- **Cause.** (J1) The routed chain wrote a run's skill text only when it loaded something and never removed it, so a reused observation handed an earlier run's skill bodies to COMPOSE and the single call after the Captain switched them Off. (J9) Its recall tier read an agent `rank` attribute that no code sets, so the rank counted for no crew member, and a senior officer by trust without an Oracle billet was refused the Oracle query. (J11) `_build_crew_complement` read the ontology outside its guard, so a runtime whose `ontology` property raised failed a direct-message `decide`. (J5) `leadership-feedback` declared `lieutenant_commander`, which is not a catalog rank.
- **Change.** The routed chain removes the skill-text key before its lookup, as it already does the trigger list. Its recall tier takes the live rank the chain already reads for its skill readers; billet clearance and grants still count. The roster's ontology read moved inside its existing guard. The skill declares `ensign`.
- **The Captain sees.** A crew member at senior officer by trust can use the Oracle lookup in Ward Room and proactive turns when its triage asks for it (it was refused unless the billet carried Oracle clearance). `/skill validate` no longer reports `leadership-feedback`, and the skill panels show its minimum rank as ensign; nobody's skills change, because an unknown rank already read as ensign. The other two are injected-only cases, not seen on the vessel.
- Tests `tests/test_bf1065_routed_chain_standing_and_skill_data.py` (11; 18 collected). `tests/test_ad630_leadership_feedback.py`: two tests that pinned the old rank now pin a catalog rank (reasons inline).
```

DECISIONS.md entry:
```
### BF-1065 -- the routed chain's skill text and recall tier come from this run (2026-12-14, #2143)
- **The rule.** The routed chain removes the two keys it writes only when a lookup succeeds, the trigger list (since BF-1062) and the skill text (since BF-1065), before the lookups that write them, so a reused observation carries neither from an earlier run; other keys the chain writes on success, such as the Oracle lookup's context, are not reset (recorded as a follow-up). Its recall tier takes the live rank the chain already read for its skill readers, never an agent attribute; billet clearance and Captain grants still raise it, and with no readable trust network it is the rank-less default.
- **Rejected.** One shared recall-tier helper for the three derivations now (follow-up: `_recall_relevant_memories` already derives the live rank, while the proactive context's copy still reads the agent attribute, a defect of the same kind that this slice leaves alone and a helper would change); keeping the agent-attribute fallback (no code sets it); limiting `leadership-feedback` by rank (`commander` would take it from cold-start Chiefs; the billet already scopes it).
```

**The PR:** one for the wave (the orchestrator's). Its body names this slice as `Refs #2143` and states what it proves (section 5), the focused result, the red-first count, the campaign record and the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P2, injected-only):** `_compose_dm_instructions` (`cognitive_agent.py:3224`) tests `hasattr(_rt, 'ontology')` outside its `try`. `hasattr` lets a non-`AttributeError` exception through, so with a runtime that holds a `callsign_registry` and whose `ontology` property raises, the Ward Room one-shot path (`:4295`), the proactive one-shot path (`:4350`) and both chains (`:6348`, `:6524`) still fail. The direction is the same as P-AGT-3: read the attribute once, inside the `try`. This is J11's other half.
- **F2 (P3, injected-only):** the one-shot path loads augmentation skills only when the key is absent (`:4138`), and the external-chain preload writes it only when non-empty (`:3975-3978`). A reused observation on a path that is not routed (a direct message) therefore keeps an earlier run's skill text. This is J1's class on the other paths.
- **F3 (P3, ordinary reach; reclassified by review round 2, N1; first drafted as P4 cleanup):** the proactive context's recall tier (`proactive.py:2025-2037`) reads only `getattr(agent, 'rank', None)`, which no code sets (A1), so the rank contributes only the rank-less ENHANCED floor there, and the effective tier is ENHANCED unless the post's billet clearance or an active grant raises it (the default organization gives its Chiefs FULL, its bridge crew ORACLE and its other posts ENHANCED): for a crew member at trust 0.9 whose post has ENHANCED clearance it computes ENHANCED (k=5, context budget 4000) where the live rank gives ORACLE (k=10, budget 8000), and the parameters feed `recall_weighted` (`:2131-2132`), reached through `_think_for_agent` and `_gather_context`. The defect is J9's kind, in a path J9 does not name. `_recall_relevant_memories` (`cognitive_agent.py:12028-12054`) already derives the live rank (BF-263) with the attribute only as a fallback. Direction: the proactive copy takes the live rank (a behaviour change: recall by rank for every proactive think, which needs its own decision), and the three copies converge on one helper over `_skill_standing` afterwards (DRY, alongside J2).
- **F4 (P2, injected-only, not a regression; found by review round 1, R2):** `observation["_oracle_context"]` is written only on a successful lookup (`cognitive_agent.py:6027`) and by the recall preload (`:12267`, `:12300`), and the routed chain never resets it, so after a lookup in one run, a second run of the same observation whose lookup is refused (a rank that fell, a clearance revoked) still hands the earlier context to COMPOSE (`sub_tasks/compose.py:499`). The repair has to tell the lookup's own state from a freshly preloaded recall context.
- **F5 (P4, tests):** `tests/test_ad643a_intent_routing.py:431` and `:436` use `lieutenant_commander`, which is not a catalog rank, as an entry's minimum rank and an agent's rank (the test passes because both read as ensign); `tests/test_ad634_notebook_quality.py:121` names it in a docstring. Use a catalog rank when either test is next touched (found by review round 1, R3).

## Revision (2026-12-15, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-15 on scratch checkouts of main `f2c01b63c5fe` (the red base) and of main plus the emits of this wave's three slices (the green lab; the oracle applied to each prompt alone and to the three together gives identical files), one process at a time per checkout at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked. The three slices were measured in parallel, each in its own pair of checkouts, after another lane's gate had ended.

1. **The oracle, as laid:** 5 edits and one new file in 4 files (the oracle prints "6 edits (1 new files)"): `src/probos/cognitive/cognitive_agent.py` +25 -6; `config/skills/leadership-feedback/SKILL.md` +1 -1; `tests/test_ad630_leadership_feedback.py` +19 -11; the new test file 333 lines.
2. **Lint and architecture.** ruff and pyflakes report `cognitive_agent.py` 139 and 19 at the parent and 138 and 19 at the head (one finding fewer, none new), `tests/test_ad630_leadership_feedback.py` 6 and 2 at both, and 0 and 0 on the new test file. `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` at the head (as at the parent); the store registry check passes (29 declarations, 75 store modules); the three config checks pass (profiles, facade, reference).
3. **Red-first, run.** The new file against the parent's `src`: **11 failed and 7 passed** of 18, each red with the failure the table names. T-J1a: the second COMPOSE request still holds the body (`assert not True`). T-J1b: `'_augmentation_skill_instructions' not in {...}`. T-J9a[senior_officer]: `[] == ['coolant loop history']`. T-J9b: `ENHANCED` against `BASIC`, `FULL` and `ORACLE`. T-J9c: `ORACLE == ENHANCED`. T-J9e: `["getattr(self, 'rank', None)"] == []`. T-J11a and T-J11b: `RuntimeError: ontology unavailable` raised at `cognitive_agent.py:10540` in `_build_crew_complement` (for T-J11b through `_build_temporal_context`, `:9368`). T-J5a: the `Invalid rank 'lieutenant_commander'` report. With the contract's edits of `tests/test_ad630_leadership_feedback.py` laid on the base `src`, 2 of its 28 tests fail and 26 pass: 13 red and 7 green of the 20 cases, as section 5 says.
4. **Probes.** P1: T-J11b passes at the head (the direct-message path reaches the model). P2: T-J1a and T-J1b fail at the base at their second-run assertion, not at the run-1 premise. P3: T-J9a[senior_officer] passes at the head (`oracle.queries == ['coolant loop history']`). P4: T-J5a runs at the head and compares only the rank error.
5. **The mutation campaign, run** with the new file, `tests/test_ad630_leadership_feedback.py` and `tests/test_bf1062_s2_skill_paths_agent_overlay.py` for each mutant (control: 62 passed). All 10 mutants are killed and every named kill test failed, `test_trigger_off_removes_a_department_default` (M2's third killer) included.
6. **The focused command (section 5)**, at `-n 0`: **891 passed, 68 warnings in 102 s** (its 34 test files). The two J1 tests inherit slice 2's rig, which prints BF-326's "created a MagicMock/ directory" warning (auto-cleaned) exactly as the BF-1062 tests do.

**Unchanged:** every decision, every `src` block, every test function, and the acceptance criteria apart from the numbers above.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: three text corrections and one finding not taken; no design change)

Round 1 (a Diff Reviewer on `gpt-6.1-sol`, 17.9 min) returned NOT READY on one P2 and three P3 findings (`Size findings: 0`). Each was reproduced before it was acted on.

1. **R2, the rule of the DECISIONS entry (P3, ordinary reach, text).** The entry said the routed chain "removes each key it writes only on success before the lookup that writes it ... so a reused observation carries nothing from an earlier run". That is wider than the code: a probe through the real executor, query handler and compose handler showed that after a lookup in run 1, run 2 (its lookup refused at a lower tier) still hands run 1's `_oracle_context` to COMPOSE. The entry, its title and the commit message of the tracker commit now name the two keys the routed chain resets (the trigger list and the skill text) and say that other keys, the Oracle context among them, are not reset; the prior-art line of section 13 now names the keys BF-934 and BF-1062 reset (`_intended_actions` and `_eligible_triggers`) in place of a general rule. The finding is recorded as follow-up F4 (P2, injected-only, pre-existing).
2. **R3, the absence record (P3, ordinary reach, text).** Section 4's last paragraph and row A11 said nothing else reads `lieutenant_commander`. `git grep -n -I lieutenant_commander -- src config tests` at the head finds, besides the docstring of the test rewritten here (`tests/test_ad630_leadership_feedback.py:654`), `tests/test_ad643a_intent_routing.py:431` and `:436` (executable: a synthetic entry's minimum rank and an agent rank; the test passes at the head) and a docstring at `tests/test_ad634_notebook_quality.py:121`. Nothing in `src` or `config`. Both places are corrected; follow-up F5 (P4) records the two tests.
3. **R4, a count in the prompt commit's message (P3, ordinary reach, records).** The message of the prompt commit said ruff, pyflakes and the architecture check "report the same counts as the parent"; the measured ruff count of `cognitive_agent.py` is 139 at the parent and 138 at the head (Revision, item 2). The message now says no new finding and one ruff finding fewer.
4. **R1, not taken (P2, injected-only, flagged as a regression).** The new debug record in `_build_crew_complement` carries the exception text because it logs with `exc_info=True`. The reviewer's reproduction is right (a probe with a raising property printed the exception text). Its premise, "agent_type only, no payload", came from the orchestrator's brief and is not in this contract or in the repository's standards: P-AGT-3 specifies the form (`logger.debug(..., exc_info=True)`; "logs at debug what it drops"), the sibling `read_runtime_skill_standing` logs the same ontology read the same way (`skill_catalog.py`, BF-1062), and the logging standard bars secrets (keys, tokens, file contents, credentials), not exception text. The code is unchanged and the delta review is asked to confirm the precedent.

**Unchanged:** section 6, every `src` block, every test function, the acceptance criteria and the numbers of Revision 1.

## Revision 3 (2026-12-15, by the orchestrator, after review round 2: three text corrections; no design change)

Round 2 (a delta review on `gpt-6.1-sol`, 14.3 min) found R1 not standing under the repository's contract (P-AGT-3 specifies `exc_info=True`; the sibling at `skill_catalog.py:318` does the same; 71 DEBUG calls with `exc_info=True` in `cognitive_agent.py` and 2,153 occurrences in 475 source files), resolved R4 (ruff 139 to 138 and pyflakes 19 to 19 reproduced), confirmed R2's substance, and returned three P3 text findings, ordinary reach. Each was reproduced before it was corrected.

1. **N1, the other recall-tier copies (P3, ordinary reach, text; the finding is a defect, not only a wording).** The solution's rejected line, the DECISIONS entry and F3 called the other two recall-tier copies defect-free. `_recall_relevant_memories` (`cognitive_agent.py:12028-12054`) derives the live rank (BF-263), but the proactive context's copy (`proactive.py:2025-2037`) reads only `getattr(agent, 'rank', None)`, so it is J9's defect in a path J9 does not name: a probe with the real tier functions gave ENHANCED (k=5, budget 4000) at trust 0.9 for a post whose billet clearance is no higher than ENHANCED, where the live rank gives ORACLE (k=10, budget 8000), parameters that feed `recall_weighted`. The three places now say so, and F3 is reclassified from P4 cleanup to P3, ordinary reach, with its direction (the proactive copy takes the live rank, a behaviour change that needs its own decision). This slice does not change the proactive path.
2. **N2, the rank inventory (P3, ordinary reach, text; a regression of Revision 2).** Section 4's paragraph, row A11 and Revision 2 said the value appears in "the two tests changed here". At the head `tests/test_ad630_leadership_feedback.py` holds it once, at `:654`, in the docstring of the test rewritten here; the executable occurrences are `tests/test_ad643a_intent_routing.py:431` and `:436`. The three places now list exactly the four lines `git grep -n -I lieutenant_commander -- src config tests` prints.
3. **N3, an account of section 13 (P3, ordinary reach, text; a regression of Revision 2).** Revision 2 said section 13's prior-art line now names the skill text and records the Oracle exception. It names only the keys BF-934 and BF-1062 reset (`_intended_actions`, `_eligible_triggers`); the narrowed rule is in the DECISIONS entry, its title and the tracker commit's message. Revision 2's first item says so.

**Unchanged:** section 6, every `src` block, every test function, the acceptance criteria, the numbers of Revision 1 and the decision on R1.

## Revision 4 (2026-12-15, by the orchestrator, after review round 3 and the round-three brake: one finding and its matching sentences; no design change)

Round 3 (a delta review on `gpt-6.1-sol`, 8.0 min) confirmed N1, N2 and N3 resolved and returned one P3 finding, ordinary reach, a regression of Revision 3's text (`Size findings: 0`). The Architect decided the round-three brake through the bridge (read-only; `Design: holds`; decision: continue, a round 4 as a delta review of a text-only repair, its scope widened to the matching sentences already in the candidate; recorded on #2143).

1. **N4 (P3, ordinary reach, text).** F3 said the proactive context's copy gives "every crew member the rank-less ENHANCED tier". The reviewer ran the real organization loader, department service, agent and tier functions: the proactive expression applies billet clearance and active grants (`proactive.py:2028-2037`), so the architect, counselor and yeoman (default ORACLE posts) compute ORACLE, k=10, budget 8000, although their rank read is dead. A missing rank contributes only the rank-less ENHANCED floor, and the effective tier stays ENHANCED unless the post's billet clearance or an active grant raises it (the default organization gives its Chiefs FULL, its bridge crew ORACLE and its other posts ENHANCED). F3, Revision 3's first item and the follow-up item drafted for #2143 now say so.
2. **The matching sentences (the Architect's scope).** The same overstatement stood in this prompt's J9 row (section 1: the routed chain applies billet and grants exactly as the proactive copy does, `cognitive_agent.py:6536-6544`), in the Cause line of the PROGRESS entry (section 14, and so in `PROGRESS.md`) and in the prompt commit's message ("every crew member gets the rank-less default"). All three now say the rank counts for no crew member. They were in the prompt since round 1: round 3's finding is the first to reach them, and they are not a regression of any repair. Left as they are, because they are correct: the DECISIONS rule ("billet clearance and Captain grants still raise it"), the code comment at `cognitive_agent.py:6527-6531`, the new test's docstring (a case with no trust network and no billet), the code commit's message, and Revision 3's dated record of round 2's probe.

**Unchanged:** section 6, every `src` block, every test function, the acceptance criteria, the numbers of Revision 1 and the decision on R1.
