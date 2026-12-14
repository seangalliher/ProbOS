# BF-1062 slice 3: the skill descriptions, the ANALYZE trigger list and the SkillBridge profile follow the Captain's per-agent skill switch (#2150)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2150 (OPEN). Severity **Medium**, inside the Delegated AD Execution envelope (decision: #2150 comment 7689239189, Option D; S3 scope restated in #2150 comment 7690625440). Slice 1 = `prompts/bf-1062-s1-use-skill-agent-overlay.md`, slice 2 = `prompts/bf-1062-s2-skill-paths-agent-overlay.md`.
**Base read:** scratch `8df4ed9e` = main `aa64f7df` + BF-1061's three commits (#2146) + slice 1's emit + slice 2's emit, each laid as a commit. Every anchor below is against that tree. Slices 1 and 2 must be merged (or be the base) before this slice: it calls S1's `_admit_for_agent` and `effective_entries_for_agent`, sits beside S2's predicates, and its tests import S2's test helpers.
**Number:** none allocated (a slice of BF-1062). `prompts/bf-1062-s3*`, `tests/test_bf1062_s3*` and `_advertises_triggers` did not exist before this file (section 11).
**Status:** ready to build after slice 2. **Estimated tests:** 21 new functions (21 collected) in `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py`; three assertions in `tests/test_cognitive_skill_596b.py` gain one keyword each (D7).

## 1. Problem

Slices 1 and 2 made the readers that **activate** a skill follow the switch. The readers that **say which skills an agent has** still read department and rank only:

| Reader | Catalog call | Consumer | What it tells |
|---|---|---|---|
| skill descriptions | `get_descriptions` (`skill_catalog.py:452-462`, `list_entries` only) | `standing_orders.compose_instructions` `:528-550` | the `<available_skills>` block of a crew member's composed instructions |
| | | `acm.py:535-547` (`get_consolidated_profile`, block 7) | the Service Record's cognitive skills (`GET /api/crew/{id}/record`, `routers/crew.py:235-265`; HXI `ServiceRecord.tsx:263,331`) |
| | | `proactive.py:2739-2763` | the proactive context's `cognitive_skills` key (discarded today: F2) |
| ANALYZE trigger list | `get_eligible_triggers` (`:590-616`) | `cognitive_agent.py:6548-6560` -> `analyze._format_trigger_awareness` (`analyze.py:40-52`) | "Declare ALL actions ... `notebook` -> loads: ..." in the ANALYZE prompt |
| SkillBridge unified profile | `list_entries` (`skill_bridge.py:106-117`) | `SkillBridge.get_unified_profile` | `SkillProfile.cognitive_skills` (AD-887) |

So the Captain switches a skill Off in Personnel, the Personnel capability panel drops it (`routers/agents.py:1294`, already the effective set), but the Service Record still lists it, the crew member's instructions still advertise it, and ANALYZE is still told that `notebook` loads it (slice 2 then loads nothing for it). A skill switched On outside the department appears in none of them.

**What is in hand at each call site (read, not assumed):**

| Call site | Agent id | Result cached per type? | Cost the overlay adds | Degrade today | Decision |
|---|---|---|---|---|---|
| `acm.py:537` | `agent_id`, the method's parameter (`:443-444`); the routes pass the registry key (`routers/crew.py:259,265`; `routers/acm.py:37-42`), the key the switch writes rows under (`routers/agents.py:1842`, S2 section 1) | no: computed per request | one in-memory grant scan per Service Record read | inside `try`, `logger.debug` (`:546-547`) | **thread** |
| `proactive.py:2753` | `agent.id` (the same id `:2749` reads trust with) | no | one scan per agent per proactive cycle, inside an existing `try` | inside `try`, `logger.debug` (`:2762-2763`) | **thread**; the block's output is discarded today (F2), so nothing changes live there |
| `standing_orders.py:529` | **none today**: `compose_instructions` takes `agent_type` (`:445-456`). Its three crew callers hold `self.id` (`cognitive_agent.py:4202,4224,4496`) | **no**: the composed text is not cached; only `_load_file` (keyed by path, `:151-152`) and `_build_personality_block` (type, department, callsign, `:231-232`) are `lru_cache`d, and the skill block is recomputed on every call (`:317`: "called per decide() cycle") | one scan per one-shot decide | no `try` around `:529` | **thread** a keyword through `compose_instructions` and `get_step_instructions`; the three `CognitiveAgent` sites pass `self.id`. The six chain-step sites (`analyze.py:63,245,474`, `compose.py:81,201,244`) are out (D9, F1); the type-level callers are out (F4) |
| `cognitive_agent.py:6555` | `self.id` (`substrate/agent.py:47`) | no | one scan per routed chain | no `try` (`:6548-6560` sit at method level, before the triage `try`) | **thread**, and clear a stale list (D6) |
| `skill_bridge.py:108` | `agent_id`, the method's first parameter (`:84-90`) | no | none on the vessel: **no `src` caller** (section 11) | inside `try`, `logger.warning`, developmental-only profile (`:111-117`) | **thread** (use the effective set) |

Department and rank at these sites: `compose_instructions` resolves department from the static map when none is passed (`:481`, `get_department(agent_type)`), and the three crew callers pass `agent_rank=getattr(self, "rank", None)`, which is `None` live (S2 section 11; `yeoman.py:135` sets only `department`, on one class). The chain passes `_department` (the same static-map fallback, `:6448-6452`) and `_agent_rank` (`None` live, `:6489`). The ACM reads both from the crew profile store (`:466-473`). So on the vessel these readers **do** filter by department: **a grant outside the department adds a skill there, unlike S2's paths for every crew member but the Yeoman.** This slice is correct whatever department and rank turn out to be (S4); it does not set them.

## 2. Solution

`get_descriptions` and `get_eligible_triggers` gain a keyword-only `agent_id: str | None = None`. With an id, `get_descriptions` returns the agent's **effective set** (`effective_entries_for_agent`: S1's overlay on the same department/rank defaults; the list has no activation rule of its own), and `get_eligible_triggers` passes its own filtered list through `_admit_for_agent` and then re-applies **its own rule** (one new module predicate, `_advertises_triggers`, used both in the loop and after the overlay, as S2 did). `compose_instructions` and `get_step_instructions` gain the same keyword and pass it on. Six call sites pass the id: the three `CognitiveAgent` compositions, the ANALYZE trigger list, the ACM lens and the proactive context. `SkillBridge.get_unified_profile` reads `effective_entries_for_agent` with the id it already has. No agent id, or no rows: today's output.

**Heavier designs rejected (one line each):**
- A path rule on the descriptions (e.g. only discovery skills): today's list holds every activation mode the department sees (`:461`); narrowing it is a new policy, not this switch.
- Threading the id into the six chain-step compositions here: two more files outside the decision's named set (D9, F1); `get_step_instructions` forwards the id after this slice, so F1 is six one-line call-site edits.
- A per-agent cache of the composed skill block: nothing caches it today and the overlay adds one zero-I/O list scan (`skill_grants.py:195-215`).
- A new `try` at any call site: the overlay's only new failure (the grant read) is caught inside `_admit_for_agent` and logged at warning (S2 D5).

## 3. Decisions

**D1. Signatures.** `get_descriptions(department=None, agent_rank=None, *, agent_id=None)`, `get_eligible_triggers(department=None, agent_rank=None, *, agent_id=None)`, `compose_instructions(..., agent_id=None)` and `get_step_instructions(..., agent_id=None)` (both already keyword-only after `*`). `get_unified_profile(agent_id, *, department, agent_rank)` keeps its signature. Keyword-only so no positional caller passes an id by accident; every existing caller stays byte-identical.

**D2. Descriptions = the effective set.** With an id, `get_descriptions` reads `effective_entries_for_agent(agent_id, department=, min_rank=)`: Off removes, On adds any skill (no activation rule: a granted discovery skill and a granted augmentation skill are both listed). This is the set the Personnel capability panel already shows (`routers/agents.py:1294`), so the Service Record and that panel agree on the switch. (They may still disagree on department and rank: the record reads the crew profile store, the panel `_rank_dept_for_agent`; pre-existing, `routers/crew.py:250`, S4's concern.)

**D3. The trigger list: department/rank filter, then the overlay, then its own rule.** `_advertises_triggers(entry)` = activation `augmentation` or `both` and at least one trigger: the existing loop rule (`:602-605`) lifted out. So a grant advertises only an augmentation skill that declares triggers (a granted discovery skill with a trigger, or a granted skill without triggers, adds nothing), and a restriction always removes. `_triggered_by` is not reused: it needs an action set and an intent, a different rule. Without an id the loop's list is used unchanged, so the dict (tag order and name order) is identical to today's.

**D4. Each caller (section 1's table).** Thread at six sites; the proactive one changes nothing live (F2) and is threaded so the reader is right when F2 is settled. Per-cycle cost: one `get_active_grants_sync` (a list scan of the store's in-memory rows: no I/O, no await) plus one dict over the department's entries, per one-shot decide, per routed chain, per agent per proactive cycle, per Service Record read.

**D5. Degrade: no new handler; follow the surrounding code.** The grant-read failure is caught inside `_admit_for_agent` (Tier 2, logged at warning since S2, returns the defaults). `effective_entries_for_agent` raises nothing `list_entries` did not raise before. At the ACM, proactive and bridge sites any other catalog exception lands in the existing `try` as today; at `standing_orders.py:529` and `cognitive_agent.py:6555` it propagates as today. T-R5 pins the warning and the defaults on the Service Record.

**D6. A reused observation never carries an older trigger list.** `cognitive_agent.py:6559-6560` sets `_eligible_triggers` only when the list is non-empty. With the switch, the Captain can empty it (switch Off every advertised skill); a reused observation dict would then keep the old list, the case BF-934 already guards for `_intended_actions` at `:6441-6442`. One `observation.pop("_eligible_triggers", None)` before the lookup. T-T5 pins it.

**D7. Three existing assertions gain `agent_id=None`.** `tests/test_cognitive_skill_596b.py:108-111,120-123,132-135` assert `get_descriptions.assert_called_once_with(department=..., agent_rank=...)`; `compose_instructions` now always passes `agent_id` (None there). The assertions pin the call shape, which legitimately changes; each edit says why inline. No other test asserts these calls (section 11).

**D8. Severity Medium, in the envelope.** An existing control (the switch) takes effect on more readers; nothing weakens, no authority changes.

**D9. Out of scope, named.** `skill_bridge.py:237` (`find_by_intent(intent)` in `resolve_skill_for_gap`) and `commands_skill.py:82` (`/skill loaded`) by decision: neither has an agent id, and both keep working unchanged (the keyword defaults to `None`). The six chain-step compositions (F1) and the type-level compositions `code_reviewer.py:85`, `copilot_adapter.py:490`, `swe_harness/native_builder.py:244` (F4) are not edited. How agents get `department` and `rank` (S4) is not touched: no line here sets either.

## 4. Consumers

| Consumer | Effect |
|---|---|
| `cognitive_agent.py:4202,4224,4496` (recreation, conversational and task compositions in `_decide_via_llm`) | pass `agent_id=self.id`: the `<available_skills>` block lists the effective set |
| `cognitive_agent.py:6555` | passes `agent_id=self.id`; pops a stale list first (D6) |
| `acm.py:537` | passes `agent_id`: the Service Record follows the switch; `cognitive_skill_count` with it |
| `proactive.py:2753` | passes `agent.id` (output discarded today, F2) |
| `skill_bridge.py:108` | reads the effective set |
| `analyze.py:63,245,474`, `compose.py:81,201,244` (`get_step_instructions`) | unchanged calls, unchanged output (no id: F1) |
| `code_reviewer.py:85`, `copilot_adapter.py:490`, `native_builder.py:244` | unchanged (F4) |
| `commands_skill.py:82`, `skill_bridge.py:237` | unchanged (D9) |
| `tests/test_cognitive_skill_596b.py` | three assertions gain `agent_id=None` (D7); `:216-234` (`call_args.kwargs.get`) and the 2-tuple mock at `:186-202` are unaffected |
| `tests/test_ad887_skill_library_unification.py` | catalogs have no grant store: unchanged output; `:246-266` monkeypatches `list_entries`, which `effective_entries_for_agent` calls, so the degrade still holds |
| `tests/test_ad885_acm_unified_lens.py`, `tests/test_ad625_comm_discipline.py`, `tests/test_ad631_skill_effectiveness.py`, `tests/test_trigger_learning.py`, `tests/test_cognitive_skill_catalog.py`, `tests/test_standing_orders.py` | no agent id or a mock catalog: unchanged; `test_trigger_learning` and `test_ad625:232-250` use `__new__` catalogs without `_grant_store` and call without an id, so they guard D1's no-id branch (M8, M9) |
| `docs/development/capability-affordance-layer.md:190-191` | P-DOC-1 |

## 5. Tests

New file `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py`. Switch: the real route through AD-983b's `_api_runtime` (real DB-less `SkillGrantStore`, real `CognitiveSkillCatalog` over on-disk `SKILL.md`), as slices 1 and 2; skills are written with slice 2's `_write_skill_md`. Skills: `all-note`/`sci-note`/`eng-note` (augmentation, trigger `notebook`, departments `*`/science/engineering), `eng-endorse` (augmentation, engineering, trigger `endorse`), `eng-scan` (**discovery**, engineering, trigger `scan`); the rig adds `science-skill` and `eng-skill` (discovery, no triggers). A science ensign's defaults: descriptions `all-note, sci-note, science-skill`; trigger list `{notebook: [all-note, sci-note]}`.

**Consumers driven:**
- composed instructions: `standing_orders.compose_instructions` and `get_step_instructions` (agent type `scout`, science by `_AGENT_DEPARTMENTS`, `:55`), with the catalog wired as `runtime.py:3640-3642` does and the other module globals set to `None`; skills read from the `<skill name="...">` lines (`:548`). `_decide_via_llm` needs a model client, so the caller seam is **T-S6**: an AST check that all three `compose_instructions` calls in `cognitive_agent.py` pass `agent_id=self.id`.
- Service Record: the real `AgentCapitalService.get_consolidated_profile` (not started: lifecycle reads answer `REGISTERED`, `acm.py:184-185`) over AD-885's `_LensRuntime` with a science ensign's crew profile. The behaviour tests fail if the ACM drops the id (M15).
- proactive context: AD-596b's loop rig (`test_cognitive_skill_596b.py:146-182`) with a mock catalog returning `[]` (the branch that does not hit F2's unpack); the call-argument assertion is the whole evidence (T-P1). Nothing reaches the vessel from this block today.
- ANALYZE trigger list: the real `_execute_chain_with_intent_routing` on slice 2's chain rig (`_crew`, `_Query`); the stand-in ANALYZE records the `_eligible_triggers` it receives, the value `analyze._format_trigger_awareness` renders. The behaviour tests fail if the caller drops the id (M13).
- SkillBridge: the real `SkillBridge.get_unified_profile`; the T3 side is a stand-in with no developmental skills (not under test).

| # | Test | Red at base `8df4ed9e`? Fails with |
|---|---|---|
| T-S1 | `test_composed_instructions_off_removes_a_department_default` | red: `TypeError: compose_instructions() got an unexpected keyword argument 'agent_id'` on its first (premise) call |
| T-S2 | `test_composed_instructions_on_after_off_returns_the_skill` | red: same `TypeError`, first compose call |
| T-S3 | `test_composed_instructions_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: same `TypeError` |
| T-S4 | `test_composed_instructions_grant_outside_department_lists_the_skill` | red: same `TypeError` |
| T-S5 | `test_step_instructions_forward_the_agent_id` | red: `TypeError: get_step_instructions() got an unexpected keyword argument 'agent_id'` |
| T-S6 | `test_the_three_compositions_of_a_turn_pass_the_agent_id` | red: `AssertionError`, `None == 'self.id'` |
| T-R1 | `test_service_record_off_removes_a_department_default` | red: `AssertionError`, `['all-note', 'sci-note', 'science-skill'] == ['all-note', 'sci-note']` |
| T-R2 | `test_service_record_on_after_off_returns_the_skill` | red: `AssertionError` at the post-Off assert (same values) |
| T-R3 | `test_service_record_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert (`sci-2`'s hold) |
| T-R4 | `test_service_record_grant_outside_department_lists_the_skill` | red: `AssertionError`, missing `eng-skill` |
| T-R5 | `test_a_grant_store_read_failure_leaves_the_service_record_on_the_defaults_and_warns` | red: `AssertionError`, `0 == 1` warnings (the defaults premise holds) |
| T-P1 | `test_the_proactive_context_passes_the_agent_id` | red: `AssertionError`, `None == 'sci-1'` |
| T-T1 | `test_trigger_list_off_removes_a_department_default` | red: `AssertionError`, `{'notebook': ['all-note', 'sci-note']} == {'notebook': ['all-note']}` |
| T-T2 | `test_trigger_list_on_after_off_returns_the_skill` | red: `AssertionError` at the post-Off assert |
| T-T3 | `test_trigger_list_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert |
| T-T4 | `test_trigger_list_grant_adds_only_an_augmentation_skill_that_declares_triggers` | red: `AssertionError`, missing `'endorse': ['eng-endorse']` |
| T-T5 | `test_a_reused_observation_never_carries_an_older_trigger_list` | red: `AssertionError`, `{'notebook': [...]} == {}` (base ignores the switch) |
| T-B1 | `test_unified_profile_off_removes_and_on_after_off_returns_the_skill` | red: `AssertionError` at the post-Off assert |
| T-B2 | `test_unified_profile_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert |
| T-B3 | `test_unified_profile_grant_outside_department_enters_it` | red: `AssertionError`, missing `eng-skill` |
| T-N1 | `test_without_an_agent_id_every_reader_answers_as_before` | **green** by construction (today's output); guard for D1 and D9 |

**Red-first expectation:** 20 red, 1 green (T-N1). Reds: 15 `AssertionError` on the first post-switch (or seam, or warning) assertion named above, 5 `TypeError` (T-S1..S5) on their **first** call, which is the premise line: the parameter is what the slice adds, so these five cannot reach a premise at base (stated here so it is not read as a rig fault). Every other premise line must pass at base; a red elsewhere, an error in the rig, or a different count is a finding to report, not to adjust.

Where a grant changes nothing, said plainly: T-T4 (a granted discovery skill with a trigger, and a granted skill without triggers, add nothing to the trigger list); T-B3's unfiltered call (with no department or rank the profile already holds every skill, so only a restriction changes it).

**Focused command** (after the slice; the worktree's `src` must be the imported `probos`, see section 12):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_bf1062_s1_use_skill_agent_overlay.py tests/test_cognitive_skill_596b.py tests/test_ad625_comm_discipline.py tests/test_ad631_skill_effectiveness.py tests/test_ad885_acm_unified_lens.py tests/test_ad887_skill_library_unification.py tests/test_ad596c_skill_bridge.py tests/test_trigger_learning.py tests/test_cognitive_skill_catalog.py tests/test_standing_orders.py tests/test_bf186_compose_standing_orders.py tests/test_ad643a_intent_routing.py tests/test_ad1347_s4_chain_lookup.py tests/test_bf934_s1_decision_routing.py tests/test_ad983b_capability_enablement.py -q -n 0
```

## 6. Implementation

Each SEARCH occurs exactly once in its base file.

### Section 1: `src/probos/cognitive/skill_catalog.py`

**P-CAT-1** (`:242-249`, the trigger list's rule as a module predicate after S2's `_triggered_by`)

SEARCH:
```python
    if entry.activation not in ("augmentation", "both"):
        return False
    if entry.triggers:
        return bool(action_set.intersection(entry.triggers))
    return intent_name in entry.intents


class CognitiveSkillCatalog:
```

REPLACE:
```python
    if entry.activation not in ("augmentation", "both"):
        return False
    if entry.triggers:
        return bool(action_set.intersection(entry.triggers))
    return intent_name in entry.intents


def _advertises_triggers(entry: CognitiveSkillEntry) -> bool:
    """AD-643b: the ANALYZE trigger list's rule, department and rank aside:
    an augmentation skill that declares at least one trigger."""
    return entry.activation in ("augmentation", "both") and bool(entry.triggers)


class CognitiveSkillCatalog:
```

**P-CAT-2** (`:452-462`, `get_descriptions`)

SEARCH:
```python
    def get_descriptions(
        self,
        department: str | None = None,
        agent_rank: str | None = None,
    ) -> list[tuple[str, str, str]]:
        """Return (name, description, skill_id) tuples for progressive disclosure.

        Only skills the agent is allowed to see (department + rank filtering).
        """
        entries = self.list_entries(department=department, min_rank=agent_rank)
        return [(e.name, e.description, e.skill_id) for e in entries]
```

REPLACE:
```python
    def get_descriptions(
        self,
        department: str | None = None,
        agent_rank: str | None = None,
        *,
        agent_id: str | None = None,
    ) -> list[tuple[str, str, str]]:
        """Return (name, description, skill_id) tuples for progressive disclosure.

        Only skills the agent is allowed to see (department + rank filtering).

        BF-1062 slice 3 (#2150): with *agent_id*, the skills the agent
        effectively holds (``effective_entries_for_agent``: the Captain's
        per-agent skill switch on the same defaults). The list has no
        activation rule of its own, so a skill switched On is listed whatever
        its activation, and a skill switched Off is not. Without an agent id,
        or with no rows for it, the answer is as before.
        """
        if agent_id is None:
            entries = self.list_entries(department=department, min_rank=agent_rank)
        else:
            entries = self.effective_entries_for_agent(
                agent_id, department=department, min_rank=agent_rank,
            )
        return [(e.name, e.description, e.skill_id) for e in entries]
```

**P-CAT-3** (`:590-616`, `get_eligible_triggers`)

SEARCH:
```python
    def get_eligible_triggers(
        self,
        department: str | None = None,
        agent_rank: str | None = None,
    ) -> dict[str, list[str]]:
        """AD-643b: Return {action_tag: [skill_names]} for eligible skills.

        Filters by department and rank. Used to inject trigger awareness
        into ANALYZE so agents know what actions load quality skills.
        """
        result: dict[str, list[str]] = {}
        for entry in self._cache.values():
            if entry.activation not in ("augmentation", "both"):
                continue
            if not entry.triggers:
                continue
            # Department gate
            if department and entry.department != "*" and entry.department != department:
                continue
            # Rank gate
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            for tag in entry.triggers:
                result.setdefault(tag, []).append(entry.name)
        return result
```

REPLACE:
```python
    def get_eligible_triggers(
        self,
        department: str | None = None,
        agent_rank: str | None = None,
        *,
        agent_id: str | None = None,
    ) -> dict[str, list[str]]:
        """AD-643b: Return {action_tag: [skill_names]} for eligible skills.

        Filters by department and rank. Used to inject trigger awareness
        into ANALYZE so agents know what actions load quality skills.

        BF-1062 slice 3 (#2150): with *agent_id*, the Captain's per-agent skill
        switch applies to that list (``_admit_for_agent``), then this list's
        rule again, so a grant advertises only an augmentation skill that
        declares triggers and a skill switched Off is not advertised. Without
        an agent id, or with no rows for it, the answer is as before.
        """
        eligible: list[CognitiveSkillEntry] = []
        for entry in self._cache.values():
            if not _advertises_triggers(entry):
                continue
            # Department gate
            if department and entry.department != "*" and entry.department != department:
                continue
            # Rank gate
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            eligible.append(entry)
        if agent_id is not None:
            eligible = [
                e for e in self._admit_for_agent(eligible, agent_id)
                if _advertises_triggers(e)
            ]
        result: dict[str, list[str]] = {}
        for entry in eligible:
            for tag in entry.triggers:
                result.setdefault(tag, []).append(entry.name)
        return result
```

### Section 2: `src/probos/cognitive/standing_orders.py`

**P-SO-1** (`:364-367`, `get_step_instructions` signature)

SEARCH:
```python
    agent_rank: str | None = None,
    skill_profile: object | None = None,
) -> str:
    """Compose instructions filtered for a specific chain step.
```

REPLACE:
```python
    agent_rank: str | None = None,
    skill_profile: object | None = None,
    agent_id: str | None = None,  # BF-1062: the Captain's per-agent skill switch
) -> str:
    """Compose instructions filtered for a specific chain step.
```

**P-SO-2** (`:383-386`, its composition)

SEARCH:
```python
        agent_rank=agent_rank,
        skill_profile=skill_profile,
    )
    if _step_router is not None:
```

REPLACE:
```python
        agent_rank=agent_rank,
        skill_profile=skill_profile,
        agent_id=agent_id,
    )
    if _step_router is not None:
```

**P-SO-3** (`:453-457`, `compose_instructions` signature)

SEARCH:
```python
    skill_profile: object | None = None,  # AD-625: SkillProfile for proficiency display
    task_type: str | None = None,
    task_context: Any | None = None,
) -> str:
```

REPLACE:
```python
    skill_profile: object | None = None,  # AD-625: SkillProfile for proficiency display
    task_type: str | None = None,
    task_context: Any | None = None,
    agent_id: str | None = None,  # BF-1062: the Captain's per-agent skill switch (tier 7)
) -> str:
```

**P-SO-4** (`:529-532`, tier 7)

SEARCH:
```python
        skill_descs = _skill_catalog.get_descriptions(
            department=dept,
            agent_rank=agent_rank,
        )
```

REPLACE:
```python
        # BF-1062 (#2150): with an agent id, the skills it effectively holds.
        skill_descs = _skill_catalog.get_descriptions(
            department=dept,
            agent_rank=agent_rank,
            agent_id=agent_id,
        )
```

### Section 3: `src/probos/cognitive/cognitive_agent.py`

**P-AGT-1** (`:4206-4209`, the recreation-turn composition)

SEARCH:
```python
                agent_rank=getattr(self, "rank", None),
                skill_profile=getattr(self, "_skill_profile", None),
                task_type=_task_type,
            )
```

REPLACE:
```python
                agent_rank=getattr(self, "rank", None),
                skill_profile=getattr(self, "_skill_profile", None),
                task_type=_task_type,
                agent_id=self.id,  # BF-1062: the Captain's per-agent skill switch
            )
```

**P-AGT-2** (`:4228-4232`, the conversational composition)

SEARCH:
```python
                agent_rank=getattr(self, "rank", None),  # AD-596b
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
            )
            if observation.get("intent") == "ward_room_notification":
```

REPLACE:
```python
                agent_rank=getattr(self, "rank", None),  # AD-596b
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
                agent_id=self.id,  # BF-1062: the Captain's per-agent skill switch
            )
            if observation.get("intent") == "ward_room_notification":
```

**P-AGT-3** (`:4498-4503`, the task composition)

SEARCH:
```python
                hardcoded_instructions=self.instructions or "",
                callsign=self._resolve_callsign(),
                agent_rank=getattr(self, "rank", None),  # AD-596b
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
            )
```

REPLACE:
```python
                hardcoded_instructions=self.instructions or "",
                callsign=self._resolve_callsign(),
                agent_rank=getattr(self, "rank", None),  # AD-596b
                skill_profile=getattr(self, '_skill_profile', None),  # AD-625
                task_type=_task_type,
                agent_id=self.id,  # BF-1062: the Captain's per-agent skill switch
            )
```

**P-AGT-4** (`:6548-6560`, the ANALYZE trigger list)

SEARCH:
```python
        # AD-643b: Inject eligible trigger awareness for ANALYZE prompt
        catalog = getattr(self, '_cognitive_skill_catalog', None)
        if catalog:
            _dept = observation.get("_department")
            _rank_val = observation.get("_agent_rank")
            if hasattr(_rank_val, 'value'):
                _rank_val = _rank_val.value
            eligible = catalog.get_eligible_triggers(
                department=_dept,
                agent_rank=_rank_val,
            )
            if eligible:
                observation["_eligible_triggers"] = eligible
```

REPLACE:
```python
        # AD-643b: Inject eligible trigger awareness for ANALYZE prompt
        # BF-1062 (#2150): the list follows the Captain's per-agent skill switch, and
        # a reused observation never carries an older list forward (the BF-934 rule
        # above): a switch can empty the list, and an empty list is not written.
        observation.pop("_eligible_triggers", None)
        catalog = getattr(self, '_cognitive_skill_catalog', None)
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
            if eligible:
                observation["_eligible_triggers"] = eligible
```

### Section 4: `src/probos/acm.py`

**P-ACM-1** (`:536-540`, block 7 of the Service Record lens)

SEARCH:
```python
            try:
                descriptions = runtime.cognitive_skill_catalog.get_descriptions(
                    department=profile.get("department"),
                    agent_rank=profile.get("rank"),
                )
```

REPLACE:
```python
            try:
                descriptions = runtime.cognitive_skill_catalog.get_descriptions(
                    department=profile.get("department"),
                    agent_rank=profile.get("rank"),
                    agent_id=agent_id,  # BF-1062: the Captain's per-agent skill switch
                )
```

### Section 5: `src/probos/proactive.py`

**P-PRO-1** (`:2753-2756`)

SEARCH:
```python
                skill_descs = rt.cognitive_skill_catalog.get_descriptions(
                    department=_dept,
                    agent_rank=_rank_str,
                )
```

REPLACE:
```python
                skill_descs = rt.cognitive_skill_catalog.get_descriptions(
                    department=_dept,
                    agent_rank=_rank_str,
                    agent_id=agent.id,  # BF-1062: the Captain's per-agent skill switch
                )
```

### Section 6: `src/probos/cognitive/skill_bridge.py`

**P-BRG-1** (`:95-99`, docstring)

SEARCH:
```python
        ``acquired_skills``. Cognitive (T2) skills come from the
        ``CognitiveSkillCatalog`` (instruction-defined ``SKILL.md`` entries),
        optionally filtered by ``department``/``agent_rank`` (defaults to all
        visible entries), and are appended to ``SkillProfile.cognitive_skills``
        each tagged ``kind="cognitive"``.
```

REPLACE:
```python
        ``acquired_skills``. Cognitive (T2) skills come from the
        ``CognitiveSkillCatalog`` (instruction-defined ``SKILL.md`` entries):
        the agent's effective set (``effective_entries_for_agent``, BF-1062:
        the ``department``/``agent_rank`` defaults, every entry when neither is
        given, with the Captain's per-agent skill switch applied), appended to
        ``SkillProfile.cognitive_skills`` each tagged ``kind="cognitive"``.
```

**P-BRG-2** (`:106-110`)

SEARCH:
```python
        profile = await self._service.get_profile(agent_id)
        try:
            entries = self._catalog.list_entries(
                department=department, min_rank=agent_rank
            )
```

REPLACE:
```python
        profile = await self._service.get_profile(agent_id)
        try:
            # BF-1062 slice 3 (#2150): a skill switched Off leaves the profile, a
            # skill switched On enters it.
            entries = self._catalog.effective_entries_for_agent(
                agent_id, department=department, min_rank=agent_rank,
            )
```

### Section 7: `docs/development/capability-affordance-layer.md`

**P-DOC-1** (`:190-191`, slice 2's text)

SEARCH:
```
  The prompt's skill descriptions and the ANALYZE trigger list do not read
  the switch yet (slice 3, #2150).
```

REPLACE:
```
  BF-1062 slice 3: the skill descriptions (the Service Record's cognitive
  skills and the `<available_skills>` block of a crew member's composed
  instructions) list the agent's effective set, so a skill switched Off
  leaves them and a skill switched On appears; the ANALYZE trigger list
  applies the switch and then its own rule (an augmentation skill that
  declares triggers); the SkillBridge unified profile lists the effective
  set. The ANALYZE and COMPOSE steps of a communication chain compose their
  prompts without the agent id yet, so they still list the department
  defaults (tracked on #2150).
```

### Section 8: existing assertions (D7), `tests/test_cognitive_skill_596b.py`

**P-T596B-1** (`:107-111`)

SEARCH:
```python
        compose_instructions("builder", "", department="engineering")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank=None,
        )
```

REPLACE:
```python
        compose_instructions("builder", "", department="engineering")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank=None,
            agent_id=None,  # BF-1062: compose passes the agent id; none was given here
        )
```

**P-T596B-2** (`:119-123`)

SEARCH:
```python
        compose_instructions("builder", "", agent_rank="lieutenant")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank="lieutenant",
        )
```

REPLACE:
```python
        compose_instructions("builder", "", agent_rank="lieutenant")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank="lieutenant",
            agent_id=None,  # BF-1062: compose passes the agent id; none was given here
        )
```

**P-T596B-3** (`:131-135`)

SEARCH:
```python
        compose_instructions("builder", "")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank=None,
        )
```

REPLACE:
```python
        compose_instructions("builder", "")
        catalog.get_descriptions.assert_called_once_with(
            department="engineering",
            agent_rank=None,
            agent_id=None,  # BF-1062: compose passes the agent id; none was given here
        )
```

### Section 9: `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` (new file, full) (P-NEW-1)

```python
"""BF-1062 slice 3 (#2150): the readers that tell a crew member, a prompt or the
Captain which skills an agent has follow the Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
AD-983b's ``_api_runtime``) over a real DB-less ``SkillGrantStore`` and a real
``CognitiveSkillCatalog`` scanning ``SKILL.md`` files written here (slice 2's
writer). Each reader is driven through its consumer:

- composed instructions: ``standing_orders.compose_instructions`` and
  ``get_step_instructions``, plus an AST check that the three compositions in
  ``cognitive_agent.py`` pass ``agent_id=self.id`` (``_decide_via_llm`` needs a
  model client);
- Service Record: the real ``AgentCapitalService.get_consolidated_profile`` over
  AD-885's lens runtime;
- proactive context: the call argument only (the block's output is discarded
  today: the contract's F2);
- ANALYZE trigger list: the real ``_execute_chain_with_intent_routing`` on slice
  2's chain rig; the stand-in ANALYZE records the ``_eligible_triggers`` it is
  handed, the value ``analyze._format_trigger_awareness`` renders;
- SkillBridge unified profile: the real ``SkillBridge.get_unified_profile``.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import re
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from probos.acm import AgentCapitalService
from probos.cognitive import cognitive_agent as cognitive_agent_module
from probos.cognitive import standing_orders
from probos.cognitive.skill_bridge import SkillBridge
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.skill_framework import SkillProfile
from tests import test_ad885_acm_unified_lens as ad885
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_cognitive_skill_596b as ad596b
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, intents, triggers. AD-983b's rig adds
# science-skill (discovery, science) and eng-skill (discovery, engineering),
# neither with triggers.
_S3_SKILLS: tuple[tuple[str, str, str, str, str], ...] = (
    ("all-note", "augmentation", "*", "", "notebook"),
    ("sci-note", "augmentation", "science", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "", "notebook"),
    ("eng-endorse", "augmentation", "engineering", "", "endorse"),
    ("eng-scan", "discovery", "engineering", "do_scan", "scan"),
)
_SCIENCE_DEFAULTS = ["all-note", "sci-note", "science-skill"]
_SCIENCE_TRIGGERS = {"notebook": ["all-note", "sci-note"]}
_EVERY_SKILL = [
    "all-note", "eng-endorse", "eng-note", "eng-scan", "eng-skill", "sci-note", "science-skill",
]
_AGENT_TYPE = "scout"  # standing_orders._AGENT_DEPARTMENTS maps it to science
_CATALOG_LOGGER = "probos.cognitive.skill_catalog"

_switch = s2._switch
_rows = s2._rows


def _rig(tmp_path: Path) -> tuple[Any, TestClient]:
    """AD-983b's runtime (real stores, real catalog) over the skills above."""
    from probos.api import create_app

    for row in _S3_SKILLS:
        s2._write_skill_md(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


# --- composed instructions (standing orders, tier 7) ---------------------------


def _wire_standing_orders(monkeypatch: pytest.MonkeyPatch, runtime: Any) -> None:
    """The catalog the runtime wires at startup (runtime.py:3640-3642); no other module state."""
    monkeypatch.setattr(standing_orders, "_skill_catalog", runtime.cognitive_skill_catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", None)
    monkeypatch.setattr(standing_orders, "_billet_registry", None)
    monkeypatch.setattr(standing_orders, "_step_router", None)


def _listed(text: str) -> list[str]:
    """The skills an ``<available_skills>`` block lists (AD-631)."""
    return sorted(re.findall(r'<skill name="([^"]+)"', text))


def _composed(tmp_path: Path, agent_id: str | None = None) -> str:
    kwargs: dict[str, Any] = {} if agent_id is None else {"agent_id": agent_id}
    return standing_orders.compose_instructions(
        _AGENT_TYPE, "", orders_dir=tmp_path / "orders", **kwargs,
    )


def test_composed_instructions_off_removes_a_department_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    assert _listed(_composed(tmp_path, "sci-1")) == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_composed_instructions_on_after_off_returns_the_skill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _listed(_composed(tmp_path, "sci-1")) == _SCIENCE_DEFAULTS
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on again")]


def test_composed_instructions_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _composed(tmp_path, "sci-2") == _composed(tmp_path)
    assert _listed(_composed(tmp_path, "sci-2")) == _SCIENCE_DEFAULTS
    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-2") == []


def test_composed_instructions_grant_outside_department_lists_the_skill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    for skill in ("eng-skill", "eng-endorse"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # The list has no activation rule: a granted discovery skill and a granted
    # augmentation skill are both listed.
    assert _listed(_composed(tmp_path, "sci-1")) == [
        "all-note", "eng-endorse", "eng-skill", "sci-note", "science-skill",
    ]
    assert _listed(_composed(tmp_path, "sci-2")) == _SCIENCE_DEFAULTS


def test_step_instructions_forward_the_agent_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "off")

    def step(agent_id: str) -> list[str]:
        return _listed(standing_orders.get_step_instructions(
            _AGENT_TYPE, "", "analyze", orders_dir=tmp_path / "orders", agent_id=agent_id,
        ))

    assert step("sci-1") == ["all-note", "sci-note"]
    assert step("sci-2") == _SCIENCE_DEFAULTS


def test_the_three_compositions_of_a_turn_pass_the_agent_id() -> None:
    # _decide_via_llm needs a model client, so the caller seam is held here.
    tree = ast.parse(inspect.getsource(cognitive_agent_module))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "compose_instructions"
    ]
    assert len(calls) == 3
    for call in calls:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        assert keywords.get("agent_id") == "self.id", keywords


# --- Service Record (ACM consolidated profile, block 7) ------------------------


def _service_record(tmp_path: Path, runtime: Any, agent_id: str) -> list[str]:
    """The cognitive skills ``GET /api/crew/{id}/record`` shows for a science ensign."""
    acm = AgentCapitalService(data_dir=tmp_path / "acm")  # not started: lifecycle reads answer REGISTERED
    lens = ad885._LensRuntime(
        cognitive_skill_catalog=runtime.cognitive_skill_catalog,
        profile_store=ad885._ProfileStore(ad885._CrewProfile(department="science", rank="ensign")),
    )
    record = asyncio.run(acm.get_consolidated_profile(agent_id, lens))
    names = sorted(s["name"] for s in record["cognitive_skills"])
    assert record["cognitive_skill_count"] == len(names)
    return names


def test_service_record_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]


def test_service_record_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS


def test_service_record_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _service_record(tmp_path, runtime, "sci-2") == _SCIENCE_DEFAULTS
    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-2") == []


def test_service_record_grant_outside_department_lists_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")

    assert _service_record(tmp_path, runtime, "sci-1") == [
        "all-note", "eng-skill", "sci-note", "science-skill",
    ]
    assert _service_record(tmp_path, runtime, "sci-2") == _SCIENCE_DEFAULTS


def test_a_grant_store_read_failure_leaves_the_service_record_on_the_defaults_and_warns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, _client = _rig(tmp_path)

    def _down(*_args: Any, **_kwargs: Any) -> list[Any]:
        raise RuntimeError("grant store down")

    monkeypatch.setattr(runtime.skill_grant_store, "get_active_grants_sync", _down)
    caplog.clear()
    caplog.set_level(logging.WARNING, logger=_CATALOG_LOGGER)

    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS

    warnings = [
        r for r in caplog.records
        if r.name == _CATALOG_LOGGER and r.levelno == logging.WARNING
        and "skill grant read failed" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "sci-1" in warnings[0].getMessage()


# --- proactive context ---------------------------------------------------------


def test_the_proactive_context_passes_the_agent_id() -> None:
    # An empty list: the block's non-empty branch discards its output today (F2).
    catalog = ad596b._make_catalog_mock(descriptions=[])
    loop, rt = ad596b.TestGatherContextSkills()._make_loop_and_rt(catalog=catalog)
    rt.ontology.get_agent_department.return_value = "science"
    rt.trust_network.get_score.return_value = 0.5
    agent = MagicMock()
    agent.id = "sci-1"
    agent.agent_type = _AGENT_TYPE

    asyncio.run(loop._gather_context(agent, 0.5))

    assert catalog.get_descriptions.call_args is not None
    assert catalog.get_descriptions.call_args.kwargs.get("agent_id") == "sci-1"


# --- ANALYZE trigger list ------------------------------------------------------


class _SeeingAnalysis:
    """ANALYZE with no model call; it records the trigger list it is handed."""

    def __init__(self) -> None:
        self.seen: dict[str, list[str]] | None = None

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.seen = context.get("_eligible_triggers")
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["notebook"]}, success=True,
        )


def _observation() -> dict:
    return {
        "intent": s2._CHAIN_INTENT,
        "intent_id": "bf1062-s3",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }


def _advertised(agent: Any, observation: dict | None = None) -> dict[str, list[str]]:
    """The trigger list ANALYZE is given on one routed chain (AD-643b)."""
    analysis = _SeeingAnalysis()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, analysis)
    agent.set_sub_task_executor(executor)
    obs = _observation() if observation is None else observation
    # notebook is not a communication action: the chain hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(obs)) is None
    return {tag: sorted(names) for tag, names in (analysis.seen or {}).items()}


def test_trigger_list_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    assert _advertised(agent) == _SCIENCE_TRIGGERS
    _switch(client, "sci-1", "sci-note", False, "off for this agent")

    assert _advertised(agent) == {"notebook": ["all-note"]}
    assert _rows(runtime, "sci-1") == [("sci-note", True, "off for this agent")]


def test_trigger_list_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-note", False, "off")
    assert _advertised(agent) == {"notebook": ["all-note"]}
    _switch(client, "sci-1", "sci-note", True, "on again")

    assert _advertised(agent) == _SCIENCE_TRIGGERS


def test_trigger_list_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.get_eligible_triggers(
        department="science", agent_rank="ensign",
    )

    assert _advertised(s2._crew(runtime, "sci-2")) == {
        tag: sorted(names) for tag, names in unattributed.items()
    }
    assert _advertised(s2._crew(runtime, "sci-2")) == _SCIENCE_TRIGGERS
    assert _advertised(s2._crew(runtime, "sci-1")) == {"notebook": ["all-note"]}
    assert _rows(runtime, "sci-2") == []


def test_trigger_list_grant_adds_only_an_augmentation_skill_that_declares_triggers(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-endorse", "eng-scan", "eng-skill"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # eng-scan declares a trigger but is a discovery skill; eng-skill declares none.
    assert _advertised(s2._crew(runtime, "sci-1")) == {
        "endorse": ["eng-endorse"], "notebook": ["all-note", "sci-note"],
    }
    assert _advertised(s2._crew(runtime, "sci-2")) == _SCIENCE_TRIGGERS


def test_a_reused_observation_never_carries_an_older_trigger_list(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = _observation()
    assert _advertised(agent, observation) == _SCIENCE_TRIGGERS
    for skill in ("all-note", "sci-note"):
        _switch(client, "sci-1", skill, False, "off")

    assert _advertised(agent, observation) == {}


# --- SkillBridge unified profile -----------------------------------------------


class _NoDevelopmentalSkills:
    """The T3 side, not under test here: an agent with no developmental skills."""

    async def get_profile(self, agent_id: str) -> SkillProfile:
        return SkillProfile(agent_id=agent_id)


def _profiled(
    runtime: Any, agent_id: str, department: str | None = "science", agent_rank: str | None = "ensign",
) -> list[str]:
    bridge = SkillBridge(
        catalog=runtime.cognitive_skill_catalog,
        skill_registry=None,  # type: ignore[arg-type]  # not read by get_unified_profile
        skill_service=_NoDevelopmentalSkills(),  # type: ignore[arg-type]
    )
    profile = asyncio.run(bridge.get_unified_profile(
        agent_id, department=department, agent_rank=agent_rank,
    ))
    assert all(c["kind"] == "cognitive" for c in profile.cognitive_skills)
    return sorted(c["name"] for c in profile.cognitive_skills)


def test_unified_profile_off_removes_and_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _profiled(runtime, "sci-1") == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _profiled(runtime, "sci-1") == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _profiled(runtime, "sci-1") == _SCIENCE_DEFAULTS


def test_unified_profile_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.list_entries(
        department="science", min_rank="ensign",
    )

    assert _profiled(runtime, "sci-2") == sorted(e.name for e in unattributed)
    assert _profiled(runtime, "sci-2") == _SCIENCE_DEFAULTS
    assert _profiled(runtime, "sci-1") == ["all-note", "sci-note"]


def test_unified_profile_grant_outside_department_enters_it(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")
    _switch(client, "sci-1", "sci-note", False, "off")

    assert _profiled(runtime, "sci-1") == ["all-note", "eng-skill", "science-skill"]
    assert _profiled(runtime, "sci-2") == _SCIENCE_DEFAULTS
    # With no department or rank the profile already holds every skill: the
    # grant adds nothing there, the restriction still removes.
    every_but_sci_note = [name for name in _EVERY_SKILL if name != "sci-note"]
    assert _profiled(runtime, "sci-1", None, None) == every_but_sci_note


# --- no agent id ---------------------------------------------------------------


def test_without_an_agent_id_every_reader_answers_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    catalog = runtime.cognitive_skill_catalog

    def answers() -> tuple[Any, Any, str]:
        return (
            catalog.get_descriptions(department="science", agent_rank="ensign"),
            catalog.get_eligible_triggers(department="science", agent_rank="ensign"),
            _composed(tmp_path),
        )

    before = answers()
    for skill in ("science-skill", "sci-note"):
        _switch(client, "sci-1", skill, False, "off")
    _switch(client, "sci-1", "eng-endorse", True, "on")

    assert answers() == before
    assert sorted(name for name, _desc, _sid in before[0]) == _SCIENCE_DEFAULTS
    assert {tag: sorted(names) for tag, names in before[1].items()} == _SCIENCE_TRIGGERS
    assert _listed(before[2]) == _SCIENCE_DEFAULTS
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | `get_descriptions`: always `list_entries` (ignore `agent_id`) | T-S1..S5, T-R1..R5 |
| M2 | `get_descriptions`: re-apply the department filter to the effective set | T-S4, T-R4 (`eng-skill` dropped) |
| M3 | `get_eligible_triggers`: no overlay | T-T1..T5 |
| M4 | `get_eligible_triggers`: drop the rule after the overlay | T-T4 (`scan: [eng-scan]` appears) |
| M5 | `get_eligible_triggers`: re-apply department/rank after the overlay | T-T4 (`endorse` dropped) |
| M6 | `_advertises_triggers`: drop the activation check | T-T4 (`eng-scan` via the grant) |
| M7 | `_advertises_triggers`: drop the triggers check | `tests/test_trigger_learning.py::TestGetEligibleTriggers::test_no_triggers_excluded` |
| M8 | `get_descriptions`: delete the `agent_id is None` branch (always the effective set) | `tests/test_ad625_comm_discipline.py` `test_get_descriptions_returns_3_tuples` (a `__new__` catalog has no `_grant_store`: `AttributeError`) |
| M9 | `get_eligible_triggers`: overlay even when `agent_id is None` | `tests/test_trigger_learning.py::TestGetEligibleTriggers` (same `AttributeError`) |
| M10 | `compose_instructions`: do not pass `agent_id` to `get_descriptions` | T-S1..S5 |
| M11 | `get_step_instructions`: do not forward `agent_id` | T-S5 |
| M12a/b/c | `cognitive_agent.py` P-AGT-1 / P-AGT-2 / P-AGT-3: drop `agent_id=self.id` | T-S6 (each) |
| M13 | P-AGT-4: drop `agent_id=self.id` | T-T1..T5 |
| M14 | P-AGT-4: drop the `observation.pop("_eligible_triggers", None)` | T-T5 |
| M15 | P-ACM-1: drop `agent_id=agent_id` | T-R1..R5 |
| M16 | P-PRO-1: drop `agent_id=agent.id` | T-P1 |
| M17 | P-BRG-2: back to `list_entries` | T-B1..B3 |

**Equivalent:** none known. **Survivor by design:** none (S2's SV1, fail-closed in the helper, is S2's and unchanged here). **Totals:** 19 to kill. One campaign of record against the overlay of section 6 on the base the oracle names, with each file's sha256; a Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- The chain-step compositions (`analyze.py`, `compose.py`): until F1, a communication chain's ANALYZE and COMPOSE prompts list the department defaults.
- `skill_bridge.py:237`, `commands_skill.py:82` (both keep working with no agent id), `use_skill_tool.py`, the three activation paths of S2, S1's helper, the route, the stores, BF-1061's row semantics.
- The proactive block's unpack (F2), the type-level compositions (F4).
- How agents get `department` and `rank` (S4): no line here sets either; `yeoman.py:135` untouched.
- No event, schema, config field or new import. No new cross-layer import (`acm.py`, `proactive.py`, `cognitive_agent.py` and `skill_bridge.py` already call the catalog; `standing_orders.py` already holds it).

## 9. Acceptance Criteria

1. Section 6 applies to the base: every SEARCH once; after the build `git status` shows `skill_catalog.py`, `standing_orders.py`, `cognitive_agent.py`, `acm.py`, `proactive.py`, `skill_bridge.py`, the doc, `tests/test_cognitive_skill_596b.py` and the new test file only.
2. Red-first: 20 red, 1 green (T-N1), each red as section 5 names it.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M17 (19 mutants).
5. `uvx ruff check` on the changed Python files is clean; `scripts/check_architecture_principles.py --check` reports nothing new (`CognitiveSkillCatalog` and `ProactiveCognitiveLoop` already carry `[lines, methods]`, `architecture-baseline.yaml:649-653,870-873`; no method is added to a class; `AgentCapitalService` spans `acm.py:139-617` and grows by one line, under `SRP_MAX_BODY_LINES = 500`, `check_architecture_principles.py:187`).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-14, `8df4ed9e`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git log --oneline -6: 8df4ed9ea scratch S2 emit; 788598c95 scratch S1 emit; 158621b80/f82d1f4b0/579bc7cb0 (#2146); aa64f7dfa
git show --stat HEAD: S2 emit touches the doc, cognitive_agent.py, skill_catalog.py, test_ad626, test_bf1062_s2 (new), test_cognitive_skill_596b
git status --short: only the two untracked S1/S2 prompts (before this file)
git ls-files --eol: the touched files are i/lf w/crlf
grep -n "def |_admit_for_agent|_grant_store" skill_catalog.py
  224 _discovers; 229 _augments; 234 _triggered_by; 249 class; 277 _grant_store; 364 list_entries; 387 effective_entries_for_agent;
  409 _admit_for_agent; 452 get_descriptions; 590 get_eligible_triggers
read skill_catalog.py:60-167 (entry defaults: activation "discovery", triggers []), 222-249, 355-479, 586-616
grep -n "get_descriptions|get_eligible_triggers|list_entries\(|effective_entries_for_agent" src
  acm.py:537; proactive.py:2753; standing_orders.py:529; cognitive_agent.py:6555; skill_bridge.py:55,108; agent_onboarding.py:235;
  routers/agents.py:1294; (other list_entries hits are records stores or other consumers)
read acm.py:443-601 (block 2 :466-473 dept/rank from profile_store; block 7 :532-547 in try/debug; no-db branches :184-185)
read acm.py:146-166 (__init__ stores the path and a default connection factory; only start() touches disk)
grep -n "department|rank" yeoman.py: 135 `department = "Bridge"` (class attribute); 110, 114, 343, 559-561 (text, delegation map)
grep -n "get_consolidated_profile\(" src: acm.py:443, routers/acm.py:42, routers/crew.py:265
read routers/crew.py:235-265 (registry.get(agent_id) :259), :336-357 (standing-orders route reads tiers, not compose)
read routers/acm.py:37-42; ui ServiceRecord.tsx:8-10,263,331 (record route; cognitive block)
read proactive.py:2739-2765 (agent.id :2749; `for name, desc in skill_descs` :2759 over 3-tuples; try/debug :2762-2763)
grep -n "cognitive_skills" src (section 11, B)
read standing_orders.py:20-35 (_directive_store, _skill_catalog, _task_context), 151-162 (_load_file), 231-232, 300-388, 445-558
grep -n "@lru_cache" -A1 standing_orders.py: 151 _load_file, 231 _build_personality_block
grep -n "_AGENT_DEPARTMENTS|def get_department" standing_orders.py: 40, 55 "scout": "science", 78
grep -n "compose_instructions\(" src: code_reviewer.py:85, copilot_adapter.py:490, cognitive_agent.py:4202,4224,4496,
  standing_orders.py:377,445, swe_harness/native_builder.py:244
grep -n -A7 "compose_instructions(" code_reviewer.py copilot_adapter.py native_builder.py (type-level: no agent id)
grep -n "get_step_instructions\(" src: analyze.py:63,245,474; compose.py:81,201,244; standing_orders.py:356
read analyze.py:36-75 (_format_trigger_awareness :40-52 reads _eligible_triggers)
grep -n "available_skills|skill" step_instruction_router.py: none; read its route/parse (untagged sections always kept)
read cognitive_agent.py:4180-4244, 4485-4509, 6440-6494, 6540-6569, 6658-6669
grep -n "skill_profile=getattr(self, [\"']_skill_profile" cognitive_agent.py: 4207 (double quotes), 4229, 4501
grep -n "hardcoded_instructions=self.instructions or \"\"|if observation.get(\"intent\") == \"ward_room_notification\":" : 4498, 4232
grep -n "agent_type=self.agent_type," cognitive_agent.py: 4203 among 14 hits (not used as a SEARCH anchor alone)
grep -n "^    def |^    async def " cognitive_agent.py: 3866 decide, 4037 _decide_via_llm
grep -n "_eligible_triggers" src: cognitive_agent.py:6555,6560; skill_catalog.py:590; analyze.py:42
read skill_bridge.py:1-250 (get_unified_profile :84-132; check_proficiency_gate reads agent_profile.all_skills :161)
read skill_framework.py:655-684 (all_skills = pccs + role_skills + acquired_skills; cognitive_skills separate)
read agent_onboarding.py:220-259 (_skill_profile = _service.get_profile(agent.id) :254-255)
grep -n "_skill_profile\s*=|_skill_bridge\s*=" src: agent_onboarding.py:177,251,255,257; runtime.py:3546,3550 (qual bridge)
grep -n "_profile = getattr(self, '_skill_profile'" cognitive_agent.py: 6661, 8401, 8616, 8660
read routers/agents.py:1276-1305 (capability panel: effective_entries_for_agent with _rank_dept_for_agent)
read tests/test_ad983b_capability_enablement.py:1-80, 193-236 (_api_runtime)
read tests/test_bf1062_s2_skill_paths_agent_overlay.py:40-170 (_write_skill_md, _switch, _rows, _crew, _Query, chain rig)
read tests/test_cognitive_skill_596b.py:30-234 (mock catalog; three assert_called_once_with :108,:120,:132; loop rig :146-182)
read tests/test_ad885_acm_unified_lens.py:1-200 (_CrewProfile, _ProfileStore, _LensRuntime; ACM fixture)
read tests/test_ad887_skill_library_unification.py:1-135, 200-267 (list_entries monkeypatch :258)
read tests/test_trigger_learning.py:40-167 (__new__ catalog without _grant_store :56-61; test_no_triggers_excluded :144-150)
read tests/test_ad625_comm_discipline.py:196-250 (patch of _skill_catalog; __new__ catalog get_descriptions() :232-250)
read tests/test_ad643a_intent_routing.py:340-355 (source scans: other strings)
read tests/test_ad1001_ships_locker.py:45-64, tests/test_ad1041_catalog_projector.py:62-76 (fake catalogs for other consumers)
grep -n "^pythonpath|^testpaths|^addopts" pyproject.toml: testpaths ["tests"]; addopts "-n 16 --dist=loadfile"; no pythonpath
grep -n "skill_catalog|..." architecture-baseline.yaml: 649-654 CognitiveSkillCatalog [lines, methods]; 870-873 ProactiveCognitiveLoop
grep -n "SRP_MAX_" scripts/check_architecture_principles.py: 187 = 500, 188 = 15
grep -c "" acm.py skill_bridge.py: 617, 249; grep -n "^class " acm.py: 139 AgentCapitalService (last class)
gh issue view 2150 --comments | grep standing_orders: line 13 "S3: get_descriptions (acm.py:537, proactive.py:2753,
  cognitive/standing_orders.py:529; compose_instructions has no agent id yet) and the SkillBridge profile (skill_bridge.py:108)"
pytest.exe (venv) tests/test_bf1062_s2... test_cognitive_skill_596b test_ad885... test_ad887... test_trigger_learning -q -n 0:
  15 failed, 72 passed. The 15 are exactly S2's predicted reds (section 12): the venv imports D:\ProbOS\src, not this
  worktree's src. All rigs this file reuses (S2 chain rig, 596b loop rig, 885 lens, 887 bridge) ran without errors.
```

## 11. Absence Verified (2026-12-14)

```
CLAIM: SkillBridge.get_unified_profile has no src caller
RUN:   grep "get_unified_profile|unified_profile" (worktree, files) ; grep "get_unified_profile|check_proficiency_gate|\.cognitive_skills\b" src
FOUND: files: tests/test_ad887_skill_library_unification.py, src/probos/skill_framework.py (comment :669),
       src/probos/cognitive/skill_bridge.py (def :84, docstring :98), prompts/archive/ad-885-890-...md, PROGRESS.md, DECISIONS.md;
       src lines: cognitive_agent.py:6665, 8402, 8664 (check_proficiency_gate calls), skill_bridge.py:84, 98, 120, 136, skill_framework.py:669
HOLDS: yes: no production caller; only tests call it

CLAIM: the proficiency gate never reads the unified profile's cognitive list
RUN:   grep "_skill_profile\s*=|_skill_bridge\s*=" src ; grep "_profile = getattr(self, '_skill_profile'" cognitive_agent.py
FOUND: agent_onboarding.py:177 (bridge on the service), 251 (bridge on the agent), 255 (_skill_profile = _service.get_profile), 257 (None);
       runtime.py:3546, 3550 (_qual_skill_bridge, a different bridge); cognitive_agent.py:6661, 8401, 8616, 8660 (read _skill_profile)
HOLDS: yes: the gate gets AgentSkillService.get_profile's T3 profile and reads all_skills (skill_bridge.py:161; skill_framework.py:676-677)

CLAIM: nothing reads the proactive context's "cognitive_skills" key
RUN:   grep "cognitive_skills" src ; grep "context_parts\.items\(\)|for \w+, \w+ in context_parts" src
FOUND: acm.py:541 (ACM's own key), proactive.py:2758 (the producer), startup/communication.py:759 (db file name),
       skill_framework.py:673 (field), skill_bridge.py:98, 120; no generic iteration over context_parts
HOLDS: yes (from source; a reader by a computed key name is not excluded by grep)

CLAIM: the composed instructions are not cached per agent type
RUN:   grep "lru_cache|functools\.cache|_compose_cache|_instructions_cache" src/probos/cognitive
FOUND: standing_orders.py:18 (import), 151 (_load_file), 231 (_build_personality_block)
HOLDS: yes: the skill block (tier 7) is recomputed on every call

CLAIM: no test fake with a fixed signature for get_descriptions, get_eligible_triggers, compose_instructions or get_step_instructions
       reaches a changed call
RUN:   grep "def get_descriptions|def get_eligible_triggers|def list_entries|def effective_entries_for_agent|set_skill_catalog\(" tests ;
       grep "get_descriptions\s*=|get_eligible_triggers\s*=|get_eligible_triggers\.(return_value|side_effect)" tests ;
       grep "standing_orders\.compose_instructions|\"compose_instructions\"" tests ; grep "compose_instructions[\"']?[,)]|...get_step_instructions..." tests
FOUND: def list_entries in test_ad1001:56 and test_ad1041:72 (catalog fakes for the ships-locker and projector consumers; neither
       file calls SkillBridge, the ACM, compose or _gather_context: count 0 for test_ad1001), and eight records-store fakes
       (test_ad1138:697, test_ad1341_s4_lessons:820, test_ad1341_s4_stand_down:441,487,1022, test_ad562_*:16/16/17, test_ad563:16,
       test_bf932_residual_c:29, test_issue1368:32: async records stores, not the skill catalog);
       set_skill_catalog: test_ad631:127,148 (MagicMock), test_cognitive_skill_596b.py (MagicMock or None);
       no assignment fakes; compose patches: test_copilot_adapter.py:61 (MagicMock), test_code_reviewer.py:171 (wraps lambda **kw,
       call site unchanged); get_step_instructions patches in test_bf186:133-249 and test_bf189:160-221 (call sites unchanged)
HOLDS: yes

CLAIM: only the three 596b assertions pin get_descriptions' exact call
RUN:   grep "get_descriptions|cognitive_skills" tests
FOUND: test_cognitive_skill_596b.py:39 (return_value), 108, 120, 132 (assert_called_once_with: P-T596B-1..3), 230 (call_args.kwargs.get);
       test_ad625:202, 220 (return_value), 245 (direct call, no id); test_ad631:124 (return_value); test_cognitive_skill_catalog.py:330
       (direct call); test_ad885:158-197 and test_ad887 (results, no call shape); test_ad1341_s6:48, test_ad1378_s2b:149 (db file names)
HOLDS: yes

CLAIM: no test drives _execute_chain_with_intent_routing with a catalog lacking _grant_store
RUN:   grep "_cognitive_skill_catalog|_execute_chain_with_intent_routing|_make_catalog_with_entries\(" tests
FOUND: chain drivers test_ad1270_boot_camp_repair_a1, test_ad1347_s4, test_ad666, test_bf1016*, test_bf1020_s2/s3, test_bf934_s1
       (no catalog set), test_bf1062_s2 (real catalog with a store); catalog setters test_ad626:295-530 (S2 gave _make_catalog
       _grant_store = None; drives _load_augmentation_skills), test_bf239:41 (None), test_cognitive_skill_596b:319, 450, 508, 574;
       _make_catalog_with_entries only inside test_trigger_learning (catalog calls, no agent)
HOLDS: yes

CLAIM: no source scan reads the changed lines
RUN:   grep "AD-643b: Inject eligible trigger awareness|_eligible_triggers|get_eligible_triggers" tests (excluding test_trigger_learning)
FOUND: nothing; test_ad643a:344-354 scans other strings; S2's AST test counts find_triggered_skills only
HOLDS: yes

CLAIM: the new names are free
RUN:   grep "_advertises_triggers|test_bf1062_s3|bf-1062-s3" (worktree)
FOUND: nothing
HOLDS: yes
```

**Not verified:** none of the new tests ran (the file is drafted here; the oracle, red-first and campaign are the orchestrator's). That `AgentCapitalService` answers `get_consolidated_profile` without `start()` is read from `acm.py:184-185, 454` and the hasattr guards of `_LensRuntime`, not run. That the executor hands ANALYZE a context holding `_eligible_triggers` is inferred from `cognitive_agent.py:6560` setting it on the observation before the triage and S2's rig reading the observation after the run. That a reused observation reaches the second ANALYZE is inferred from `test_bf934_s1_decision_routing.py:86`. No live data read.

## 12. Check again at build time (probes for the orchestrator)

- **Import path.** `d:/ProbOS/.venv` imports `probos` from `D:\ProbOS\src` (no `pythonpath` in `pyproject.toml`): the run in section 10 executed this worktree's tests against main's source and reproduced S2's predicted 15 reds line for line. Run the red-first, focused and campaign runs with the worktree's `src` first on the path (for example `PYTHONPATH=<worktree>/src`), or every number here is measured against the wrong tree.
- Slices 1 and 2 merged as emitted: `_admit_for_agent`, `effective_entries_for_agent` and `_triggered_by`'s tail match P-CAT-1's SEARCH; `tests/test_bf1062_s2_skill_paths_agent_overlay.py` keeps `_write_skill_md`, `_switch`, `_rows`, `_crew`, `_Query`, `_CHAIN_INTENT`.
- Red-first: the five `TypeError` reds fail on their first call; every other premise passes at base.
- The S2 rig emits BF-326 `UserWarning`s ("created a 'MagicMock/' directory in the repo root (auto-cleaned)") from `create_app` over the `MagicMock` runtime; this file reuses the rig and will emit them too. Warnings, not failures; noted for S2's review.
- Live probe (read-only, after the merge and a restart): switch a skill Off for one crew member in Personnel; its Service Record's cognitive block drops it; a DM to that crew member (a one-shot turn) no longer carries it in `<available_skills>` (prompt trace, if captured). A Ward Room reply through a communication chain still lists it (F1).

## 13. Prior Art and Blind Spots

**Internal:** S1's `_admit_for_agent` and `effective_entries_for_agent` (the overlay), S2's predicate pattern and D5 (degrade), AD-983b (grant adds, restriction wins), AD-643b (trigger awareness), AD-885 (the Service Record lens), AD-887 (the unified profile), BF-934 (a reused observation carries nothing forward). **External prior art:** skipped: ProbOS-specific grant plumbing with no outside analogue; `docs/research/reference-projects.md` not consulted (a BF slice).

**Blind spots:**
- The chain's ANALYZE and COMPOSE compose their own prompts without the agent id (F1): the most-used crew path keeps listing department defaults until F1.
- The proactive block discards its output (F2): threading the id there is consistency, not an effect.
- The Service Record and the Personnel panel resolve department and rank from different sources, so they can still differ on defaults (S4).
- Grants appear after the defaults in S1's set order (S2 F4): the order of skills in `<available_skills>` and of names under a trigger tag can vary between runs when two grants apply; tests sort.
- An emptied trigger list on a reused observation (D6), taken in.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2150: the build prompt of BF-1062 slice 3: the skill descriptions, the ANALYZE trigger list and the SkillBridge profile follow the Captain's per-agent skill switch (Refs #2150)` (this file).
2. `#2150: the skill descriptions, the ANALYZE trigger list and the SkillBridge profile follow the Captain's per-agent skill switch: the Service Record and a crew member's instructions list what the switch allows (Refs #2150)` (six `src` files, the doc, `tests/test_cognitive_skill_596b.py`, the new test file).
3. `#2150: the tracker entries of BF-1062 slice 3 (Refs #2150)` (PROGRESS, DECISIONS, and the regenerated ledger pair if the tooling asks).

PROGRESS.md entry:
```
**BF-1062 slice 3 (2026-12-14), #2150 -- the skill descriptions, the ANALYZE trigger list and the SkillBridge profile follow the Captain's per-agent skill switch.**
- **Cause.** The readers that say which skills an agent has (the Service Record, the skill list in a crew member's composed instructions, the ANALYZE trigger list, the unified skill profile) read department and rank only, so a skill switched Off was still listed and a skill switched On outside the department was not.
- **Change.** D1-D9 of `prompts/bf-1062-s3-descriptions-and-profile-agent-overlay.md`: the descriptions list the agent's effective set; the trigger list applies the switch and then its own rule; `compose_instructions` and `get_step_instructions` take the agent id; the three compositions of a crew member's turn, the trigger list, the ACM lens and the proactive context pass it; the unified profile reads the effective set; a reused observation drops an older trigger list. No agent id, or no rows: as before.
- **The Captain sees.** In the Service Record a skill switched Off leaves the cognitive skills and a skill switched On appears, matching the Personnel capability panel. A crew member's one-shot turns (DMs, a routed turn handed back to the single call) list only the skills the switch allows; ANALYZE is told only the triggers of skills the switch allows. The ANALYZE and COMPOSE steps of a communication chain still list the department defaults (follow-up on #2150).
- Tests `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` (21; 21 collected); three assertions in `tests/test_cognitive_skill_596b.py` gain `agent_id=None`.
```

DECISIONS.md entry:
```
### BF-1062 slice 3 -- the skill lists show the effective set (2026-12-14, #2150)
- **The rule.** A reader that lists an agent's skills reads its effective set (the department and rank defaults with the Captain's per-agent switch applied); a list with a rule of its own (the ANALYZE trigger list: augmentation skills that declare triggers) applies the switch and then that rule again. The composed instructions take the agent id; the result is not cached per type, so per-agent output costs one in-memory scan per composition.
- **Rejected.** An activation rule on the descriptions (a new policy); a per-agent cache of the composed skill block (nothing caches it today); threading the chain-step compositions here (outside the named files; follow-up).
```

**The PR:** for example `BF-1062 slice 3 (#2150): the skill lists follow the Captain's per-agent skill switch`. Body: `Refs #2150` (F1 and S4 remain), what it proves, the focused result, the red-first count, the campaign record, the gate receipt.

**What the PR proves:** through the real route and store and a real catalog: the composed instructions (`compose_instructions`, `get_step_instructions`) list the effective set, and the three compositions in `cognitive_agent.py` pass the agent id (AST); the Service Record (real ACM lens) follows Off, On after Off, a grant, and stays on the defaults with a warning when the grant read fails; the ANALYZE trigger list on the real routed chain follows Off, On after Off and a grant only where the rule matches, and a reused observation drops an older list; the unified profile follows the switch; a peer without rows is unchanged on every reader; no agent id answers as before. The proactive context passes the id (call argument).
**What it does not prove:** anything on the vessel; the chain-step prompts (F1); that the proactive context's skills reach a prompt (they do not, F2); department and rank resolution (S4).

## 15. Follow-ups (recorded, not filed)

- **F1 (next, before or with S4):** the six chain-step compositions (`analyze.py:63,245,474`, `compose.py:81,201,244`) pass `agent_id=context.get("_agent_id") or None` (set at `cognitive_agent.py:6445/6486`); `get_step_instructions` already forwards it after this slice. Two files outside this slice's named set. Tests: one per handler through the real `get_step_instructions` (no patch), plus an AST check of the six calls. Until then a communication chain's ANALYZE and COMPOSE prompts list department defaults.
- **F2 (new finding for the orchestrator to file, number by the BF rule at filing):** `proactive.py:2757-2761` unpacks two names from `get_descriptions`' three-tuples (`for name, desc in skill_descs`), so every non-empty list raises `ValueError`, swallowed at debug (`:2762-2763`), and `context["cognitive_skills"]` is never set; nothing reads that key either (section 11). `tests/test_cognitive_skill_596b.py:186-202` mocks two-tuples and so pins the defect. Decide: delete the block, or unpack three and give the key a reader.
- **F3:** `SkillBridge.get_unified_profile` (AD-887) has no production caller; the HXI reads the ACM lens. Wire it or retire it (a separate decision).
- **F4:** the type-level compositions (`code_reviewer.py:85`, `copilot_adapter.py:490`, `native_builder.py:244`) compose for a type or a visiting builder with no crew id: no rows apply; left as is.
- **S4 (already on #2150):** department from the ontology and rank from live trust at the readers that use `getattr(self, 'department'/'rank')`; S1-S3 take both as arguments and apply the overlay after them, so S4 changes only the arguments. S4 must update `capability-affordance-layer.md:187-191` and the S2 PROGRESS line "a skill switched On shows no change on these paths today".

## Revision (2026-12-14, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-14 on scratch checkouts (base: slices 1 and 2 applied on a tree whose `src/` tree, BF-1061 test file and docs file are byte for byte those of the head of pull request #2155, `62628427`), one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked.

1. **The oracle, as laid.** `src/probos/acm.py` +1; `src/probos/cognitive/cognitive_agent.py` +8; `src/probos/cognitive/skill_bridge.py` +9 -6; `src/probos/cognitive/skill_catalog.py` +39 -5; `src/probos/cognitive/standing_orders.py` +5; `src/probos/proactive.py` +1; `docs/development/capability-affordance-layer.md` +9 -2; `tests/test_cognitive_skill_596b.py` +3; the new test file 476 lines.
2. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`acm.py` 3 and 0, `cognitive_agent.py` 139 and 19, `skill_bridge.py` 1 and 0, `skill_catalog.py` 6 and 0, `standing_orders.py` 16 and 5, `proactive.py` 63 and 4, `tests/test_cognitive_skill_596b.py` 15 and 12) and 0 and 0 on the new test file; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first, run.** The new file, with the edited `tests/test_cognitive_skill_596b.py`, against the parent's `src/`: 20 failed and 1 passed of 21, as the table says: 15 on an assertion and 5 on a `TypeError` at the premise line (`compose_instructions()` or `get_step_instructions()` takes no `agent_id`); the one that passes is T-N1.
4. **The mutation campaign, run** on a scratch checkout holding the emit, with the new file, `tests/test_trigger_learning.py` and `tests/test_ad625_comm_discipline.py` for each mutant (control: 101 passed). Eighteen of the 19 mutants (M1-M6, M8-M11, M12a, M12b, M12c, M13-M17) are killed, every named kill test failing. **M7** (`_advertises_triggers` without its triggers check) **survives: 0 failed.** It is an equivalent mutant, contrary to the table: an entry without triggers adds no tag to the dict that `get_eligible_triggers` builds, so whether the predicate admits it is not observable, with or without an agent id, and `test_no_triggers_excluded` passes under M7. The clause is the rule the loop already held (an augmentation skill that declares at least one trigger), lifted unchanged into the predicate. The section 7 line "Equivalent: none known" is corrected to M7.
5. **The focused command (section 5)**, at `-n 0`: **365 passed, 50 warnings in 40 s** (its 17 test files).
6. **Form.** The two tracker entries of section 14 are laid as plain fenced blocks after the lines `PROGRESS.md entry:` and `DECISIONS.md entry:`, the form the tracker tooling reads; their words are unchanged.
7. **Review round 1 (the Diff Reviewer, gpt-6.1-sol): one wording correction.** Section 2 and D4 said five call sites pass the id; the list they give has six (the three `CognitiveAgent` compositions, the ANALYZE trigger list, the ACM lens, the proactive context), and an AST census of the production calls agrees: four in `cognitive_agent.py`, one in `acm.py`, one in `proactive.py`. Both sentences now say six. No code, test or behaviour changes.
8. **The Yeoman exception and a pointer (the Architect's sweep at slice 2's round-three brake).** Section 1 said a grant outside the department adds a skill at these readers "unlike S2's paths"; on slice 2's paths the Yeoman also filters by its department (`yeoman.py:135`), so the sentence now reads "unlike S2's paths for every crew member but the Yeoman". Section 15's pointer for slice 4 named the docs lines `:187-189`; slice 2's paragraph is two lines longer after its repair, so it now names `:187-191`. No code, test or behaviour changes.

**Unchanged:** D1-D9, every `src/` and docs block, the test file, the mutation table apart from M7, and the acceptance criteria apart from the numbers above.
