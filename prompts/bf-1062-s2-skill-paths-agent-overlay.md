# BF-1062 slice 2: the augmentation, trigger and intent skill paths follow the Captain's per-agent skill switch (#2150)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2150 (OPEN). Severity **Medium**, inside the Delegated AD Execution envelope (decision: #2150 comment 7689239189, Option D, three slices; slice 1 = `prompts/bf-1062-s1-use-skill-agent-overlay.md`).
**Base read:** scratch `788598c9` = main `aa64f7df` + BF-1061's three commits (#2146) + slice 1's emit laid as a commit. Every anchor below is against that tree. Slice 1 must be merged (or be the base) before this slice: P-CAT-1 edits S1's `_admit_for_agent`.
**Number:** none allocated (a slice of BF-1062). `prompts/bf-1062-s2*` and `tests/test_bf1062_s2*` did not exist before this file.
**Status:** ready to build after slice 1. **Estimated tests:** 16 new functions (16 collected) in `tests/test_bf1062_s2_skill_paths_agent_overlay.py`; two existing test helpers edited by one line each (section 4, D7).

## 1. Problem

Slice 1 made `use_skill` follow the switch. The three catalog paths that decide which skills a crew member's turn **activates** still read department and rank only:

| Path | Catalog method | Caller (`cognitive_agent.py`) | What it decides |
|---|---|---|---|
| augmentation | `find_augmentation_skills` (`skill_catalog.py:464-489`) | `_load_augmentation_skills` `:8640-8642` | instructions injected for a handled intent (AD-626) |
| trigger | `find_triggered_skills` (`:491-529`) | `_execute_chain_with_intent_routing` `:6654-6657` (load) and `:6725-6728` (undeclared-action "missed skills") | instructions injected for ANALYZE's intended actions (AD-643a/b) |
| intent | `find_by_intent` (`:453-462`) | `_handle_admitted_intent` `:8391` | which skill takes an intent the agent does not handle; empty = self-deselect (AD-596b) |

So a skill the Captain switched **Off** for a crew member still loads on its turns through all three, and a skill switched **On** outside its department is not loaded by the augmentation or trigger path.

**What is in hand at the call sites (read, not assumed):**
- **agent id:** `self.id`, set in `BaseAgent.__init__` (`substrate/agent.py:47`); it is the registry key the switch route resolves (`routers/agents.py:1842`) and writes rows under (`:1893-1894`). So `self.id` matches the rows.
- **department and rank:** read as `getattr(self, 'department', None)` / `getattr(self, 'rank', None)` (`:6651-6653`, `:8636-8638`). **No `src` code sets `rank` on an agent, and `department` only on `YeomanAgent` (`yeoman.py:135`, a class attribute; section 11).** On the live vessel both are therefore `None` at these two paths for every other crew member, which then filter by no department and no rank at all (the Yeoman filters by department `Bridge`); the code next door knows it and falls back for its own use (`:6448-6451`: `get_department(self.agent_type)`). This is pre-existing and out of this slice (D8, follow-up F1). Consequence stated plainly: **on the vessel today a grant adds nothing on the augmentation and trigger paths (every matching skill already loads for every agent, the Yeoman excepted); a restriction removes one.** The department cases in the tests set `department`/`rank` on the agent to exercise the code path where they are in hand.

## 2. Solution

Each method gains a keyword-only `agent_id: str | None = None`. With an agent id it passes its own department/rank result through S1's `_admit_for_agent` (grants added from the whole catalog, restrictions dropped last) and then re-applies **its own path rule** (activation plus intents, or activation plus triggers/intents fallback). The four call sites pass `agent_id=self.id`. Each path rule becomes one module-level predicate used both inside the loop and after the overlay, so the two can never drift. The helper's read-failure log goes from debug to warning (D5).

**Heavier designs rejected (one line each):**
- A public `admit_for_agent` or per-path `*_for_agent` methods: three new public surfaces for one rule; an optional keyword keeps every existing caller (`commands_skill.py:82`, tests) byte-identical.
- Re-applying department and rank after the overlay: would erase every grant outside the department, i.e. the switch's On would do nothing.
- Setting `department`/`rank` on live agents in this slice: changes which skills load for every crew member (F1); a separate decision.
- A `try/except` around each call: the overlay adds no raise outside the helper's own `try` (D5); a new handler would only hide catalog defects that propagate today.

## 3. Decisions

**D1. Signature.** `find_by_intent(intent_name, *, agent_id=None)`, `find_augmentation_skills(intent_name, department=None, agent_rank=None, *, agent_id=None)`, `find_triggered_skills(intended_actions, intent_name, department=None, agent_rank=None, *, agent_id=None)`. Keyword-only so no positional caller can pass an id by accident. `get_eligible_triggers` and `get_descriptions` are not touched (S3).

**D2. No agent id, or no rows: today's output.** `agent_id is None` returns the loop's list before the helper is called (the shell's `/skill loaded`, `commands_skill.py:82-84`, passes none and keeps working unchanged). With an id and no rows, `_admit_for_agent` returns the same entries in the same order (S1 D2) and the re-applied rule keeps every one of them (they passed it in the loop). T-N1 and T-A3/T-T3/T-I3 pin it.

**D3. The order: department/rank filter, then the overlay, then the path rule.** So a grant adds a skill only where it matches the path (an augmentation skill for that intent; a skill triggered by an intended action, or without triggers declaring the intent), and a restriction always removes. Grants are appended after the defaults (S1's helper).

**D4. The intent path: only a restriction bites.** `find_by_intent` has no department or rank filter, so every skill that matches its rule is already in its result; a grant either matches (already present) or does not (dropped again by the rule). A grant changes nothing there **by construction**, not by omission: adding a department filter to the intent path would be a new policy for discovery skills, out of scope. T-I4 pins the no-op and the rule.

**D5. Degrade: no new handler at the call sites; the helper's read failure is logged at warning.** None of the four calls is inside a `try` today (`:6649-6680`, `:6723-6730`, `:8389-8411`, `:8636-8652`): a catalog exception propagates as it does now. The only failure the overlay adds is the grant-store read, already caught inside `_admit_for_agent` (Tier 2, returns the defaults, S1 D2). After this slice that branch sits on every turn's skill load, and on it a skill the Captain switched Off is served. Fail-closed was rejected: a failed read cannot tell restrictions from grants, so it would drop every skill on every path for every crew member. Decision: keep fail-open, raise the log from `debug` to `warning`, so the degrade is never silent. The read is a zero-I/O scan of an in-memory list (`skill_grants.py:195-215`), so the branch is near-unreachable. T-W1 pins the warning and only the warning (which skills load on that branch stays unpinned, as S1 SV2 declined).

**D6. Hot path cost.** The argument costs nothing. With an id, each call adds one `get_active_grants_sync` (a list scan of the store's in-memory rows, no I/O, no await, no lock), one dict over the path's matched entries (typically 0-5) and one predicate call per admitted entry. Calls per turn: `:8391` only for an intent the agent does not handle; `:8640` when augmentation loads; `:6654` once per routed chain; `:6725` once per undeclared action tag.

**D7. Two existing test helpers are edited (one line each), because they build objects the new call reaches.** `tests/test_ad626_skill_activation.py:49-52` builds the catalog with `__new__` (no `__init__`, so no `_grant_store`), and its agent tests now reach `_admit_for_agent` with `agent_id="test-agent-id"`: `AttributeError` without the edit. `tests/test_cognitive_skill_596b.py:46` mocks `find_by_intent` with `lambda i:`, which `handle_intent` now calls with `agent_id=`: `TypeError` without the edit. Both edits make the helpers model the real object; no assertion changes.

**D8. Severity Medium, in the envelope.** An existing control (the switch) takes effect on three more readers; nothing weakens. F1 (department/rank never set on agents, the Yeoman's department excepted) is a later slice of #2150, decided 2026-12-14 (#2150 comment 7690625440), not part of this slice.

## 4. Consumers

| Reader | Effect |
|---|---|
| `cognitive_agent.py:8640` `_load_augmentation_skills` | passes `agent_id=self.id`; loads the overlaid set |
| `cognitive_agent.py:6654` routed-chain load | passes `agent_id=self.id` |
| `cognitive_agent.py:6725` undeclared-action "missed skills" | passes `agent_id=self.id`: a skill switched Off is not named as missed |
| `cognitive_agent.py:8391` intent path | passes `agent_id=self.id`; a crew member whose only matching skill is switched Off self-deselects (`:8408-8409`) |
| `commands_skill.py:82` (`/skill loaded`) | unchanged call, unchanged output (no agent id): it shows department/rank defaults, not the switch (F3) |
| `skill_bridge.py:237` `find_by_intent(intent)` | unchanged (out of scope by decision) |
| `tests/test_ad626_skill_activation.py` | `_make_catalog` gains `_grant_store = None` (D7) |
| `tests/test_cognitive_skill_596b.py` | the `find_by_intent` mock accepts `agent_id` (D7) |
| `tests/test_ad643a_intent_routing.py`, `tests/test_trigger_learning.py`, `tests/test_ad634_notebook_quality.py`, `tests/test_ad728d_self_image_awareness_skill.py`, `tests/test_ad596d_external_skill_import.py`, `tests/test_cognitive_skill_catalog.py` | call the catalog without an agent id: unchanged; they guard the predicate refactor |
| source scans of the routing method (`test_ad643a:335-354`, `test_ad666_sensorium.py:956`, `test_bf688_chain_priority_inheritance.py:121-127`) | assert other strings/calls; the changed lines are not among them |
| `docs/development/capability-affordance-layer.md:182-183` | P-DOC-1 |

**Not touched (S3 / out of scope):** `get_descriptions` (`:424`), `get_eligible_triggers` (`:531`, the ANALYZE trigger list at `cognitive_agent.py:6555`: what the agent is told, not what activates; S1 section 8 listed it with S2, this slice moves it to S3), the SkillBridge profile, `skill_bridge.py:237`, `commands_skill.py:82`, `use_skill_tool.py`, `effective_entries_for_agent`.

## 5. Tests

New file `tests/test_bf1062_s2_skill_paths_agent_overlay.py`. Switch: the real route through AD-983b's `_api_runtime` (real DB-less `SkillGrantStore`, real `CognitiveSkillCatalog` over on-disk `SKILL.md`), as slice 1. Skills written here: `all-aug`/`sci-aug`/`eng-aug` (augmentation, intent `proactive_think`, departments `*`/science/engineering), `all-note`/`sci-note`/`eng-note` (augmentation, trigger `notebook`), `eng-endorse` (augmentation, trigger `endorse`); the rig adds `science-skill` (discovery, `do_science`) and `eng-skill` (discovery, `do_engineering`).

**Consumers driven:**
- augmentation: the real `CognitiveAgent._load_augmentation_skills` on a real `CognitiveAgent` (`department="science"`, `rank=Rank.ENSIGN` set, catalog attached as `agent_onboarding.py:599` does).
- trigger (`:6654`): the real `_execute_chain_with_intent_routing` over a real `SubTaskExecutor` with stand-in QUERY and ANALYZE (no model call; ANALYZE returns `intended_actions=["notebook"]`, a non-communication action, so the chain loads triggered skills and hands back `None`): the AD-1347 S4 rig (`tests/test_ad1347_s4_chain_lookup.py:99-113`).
- trigger (`:6725`): reached only after a communication chain's COMPOSE plus EVALUATE/REFLECT, which the cheap rig does not run. Held by **T-T6** (an AST check that both `find_triggered_skills` calls in the method pass `agent_id=self.id`; the same pattern as `test_ad666_sensorium.py:956-964`) plus **T-T5** (the catalog called with exactly the arguments `:6725` passes). T-T6 is the caller-side assertion for both trigger calls; T-T1..T4 prove `:6654` behaviourally as well.
- intent: the real `handle_intent` on AD-596b's agent rig (`tests/test_cognitive_skill_596b.py:306-346`, perceive/decide mocked), observed through `decide`'s `cognitive_skill_name` or the `None` self-deselect.

The caller seam is proven by the consumer tests themselves for `:8640`, `:6654` and `:8391` (each fails if the caller drops `agent_id`: M7, M8, M10), and by T-T6 for `:6725` (M9).

| # | Test | Red at base `788598c9`? Fails with |
|---|---|---|
| T-A1 | `test_augmentation_off_removes_a_department_default` | red: `AssertionError`, `['all-aug', 'sci-aug'] == ['all-aug']` |
| T-A2 | `test_augmentation_on_after_off_returns_the_skill` | red: `AssertionError` at the post-Off assert (same values) |
| T-A3 | `test_augmentation_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert (`sci-2`'s equality holds) |
| T-A4 | `test_augmentation_grant_outside_department_adds_only_a_skill_that_augments_the_intent` | red: `AssertionError`, `['all-aug', 'sci-aug'] == ['all-aug', 'eng-aug', 'sci-aug']` |
| T-T1 | `test_trigger_off_removes_a_department_default` | red: `AssertionError`, `['all-note', 'sci-note'] == ['all-note']` |
| T-T2 | `test_trigger_on_after_off_returns_the_skill` | red: `AssertionError` at the post-Off assert |
| T-T3 | `test_trigger_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert |
| T-T4 | `test_trigger_grant_outside_department_adds_only_a_skill_an_intended_action_triggers` | red: `AssertionError`, missing `eng-note` |
| T-T5 | `test_the_undeclared_action_lookup_does_not_name_a_switched_off_skill_as_missed` | red: `TypeError: ... unexpected keyword argument 'agent_id'` (base has no per-agent parameter) |
| T-T6 | `test_both_trigger_lookups_of_the_routing_chain_pass_the_agent_id` | red: `AssertionError`, `None == 'self.id'` |
| T-I1 | `test_intent_off_makes_the_agent_self_deselect` | red: `AssertionError`, `'science-skill' is None` |
| T-I2 | `test_intent_on_after_off_activates_the_skill_again` | red: `AssertionError` at the post-Off assert |
| T-I3 | `test_intent_agent_without_rows_unchanged_beside_a_switched_off_peer` | red: `AssertionError` on the `sci-1` assert |
| T-I4 | `test_intent_grant_adds_nothing_and_the_path_rule_still_holds` | red: `TypeError: ... unexpected keyword argument 'agent_id'` |
| T-N1 | `test_without_an_agent_id_every_path_answers_as_before` | **green** by construction (it is today's output); guard for D2 |
| T-W1 | `test_a_grant_store_read_failure_is_logged_at_warning_and_the_turn_continues` | red: `AssertionError`, `0 == 1` warnings (base never reads the store on this path) |

**Red-first expectation:** 15 red, 1 green (T-N1). Reds: 13 `AssertionError` on the first post-switch (or seam) assertion named above, 2 `TypeError` (T-T5, T-I4). Every premise assertion (the pre-switch default set) must pass at base; a red on a premise line, an error in the rig, or a different count is a finding to report, not to adjust.

**Focused command** (Builder, after the slice):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_bf1062_s1_use_skill_agent_overlay.py tests/test_ad626_skill_activation.py tests/test_ad643a_intent_routing.py tests/test_trigger_learning.py tests/test_cognitive_skill_596b.py tests/test_cognitive_skill_catalog.py tests/test_skill_loaded_command.py tests/test_ad634_notebook_quality.py tests/test_ad728d_self_image_awareness_skill.py tests/test_ad596d_external_skill_import.py tests/test_ad983b_capability_enablement.py tests/test_bf1061_capability_switch_effect.py tests/test_ad1347_s4_chain_lookup.py tests/test_ad666_sensorium.py tests/test_bf688_chain_priority_inheritance.py -q -n 0
```

## 6. Implementation

Each SEARCH occurs exactly once in its base file.

### Section 1: `src/probos/cognitive/skill_catalog.py`

**P-CAT-1** (`:394-407`, S1's helper: the read failure is logged at warning, D5)

SEARCH:
```python
        holds exactly ``entries`` in their order. Tier 2: a grant-store read
        failure returns ``entries``.
        """
        store = self._grant_store
        if store is None:
            return entries
        try:
            grants = store.get_active_grants_sync(agent_id)
        except Exception:
            logger.debug(
                "AD-983b: skill grant read failed for %s; using dept/rank defaults",
                agent_id, exc_info=True,
            )
            return entries
```

REPLACE:
```python
        holds exactly ``entries`` in their order. Tier 2: a grant-store read
        failure returns ``entries``, logged at warning (BF-1062 slice 2: every
        turn's skill loaders call this, and on that branch a skill the Captain
        switched Off for the agent is served, so the degrade must be visible).
        """
        store = self._grant_store
        if store is None:
            return entries
        try:
            grants = store.get_active_grants_sync(agent_id)
        except Exception:
            logger.warning(
                "AD-983b/BF-1062: skill grant read failed for %s; serving the "
                "dept/rank defaults without the agent's skill switches",
                agent_id, exc_info=True,
            )
            return entries
```

**P-CAT-2** (`:217-224`, the three path rules as module-level predicates before the class)

SEARCH:
```python
    # Compatibility length
    if entry.compatibility and len(entry.compatibility) > 500:
        errors.append("Compatibility exceeds 500 characters")

    return errors


class CognitiveSkillCatalog:
```

REPLACE:
```python
    # Compatibility length
    if entry.compatibility and len(entry.compatibility) > 500:
        errors.append("Compatibility exceeds 500 characters")

    return errors


def _discovers(entry: CognitiveSkillEntry, intent_name: str) -> bool:
    """AD-626: the intent (discovery) path's rule: a discovery skill declaring the intent."""
    return intent_name in entry.intents and entry.activation in ("discovery", "both")


def _augments(entry: CognitiveSkillEntry, intent_name: str) -> bool:
    """AD-626: the augmentation path's rule, department and rank aside."""
    return entry.activation in ("augmentation", "both") and intent_name in entry.intents


def _triggered_by(
    entry: CognitiveSkillEntry, action_set: set[str], intent_name: str,
) -> bool:
    """AD-643a: the trigger path's rule, department and rank aside.

    A skill that declares triggers matches when one of them is an intended
    action; one without triggers falls back to its intents (backward compat).
    """
    if entry.activation not in ("augmentation", "both"):
        return False
    if entry.triggers:
        return bool(action_set.intersection(entry.triggers))
    return intent_name in entry.intents


class CognitiveSkillCatalog:
```

**P-CAT-3** (`:453-462`, `find_by_intent`)

SEARCH:
```python
    def find_by_intent(self, intent_name: str) -> list[CognitiveSkillEntry]:
        """Reverse lookup: which skills handle a given intent (discovery mode).

        AD-626: Only returns skills with activation 'discovery' or 'both'.
        Augmentation-only skills are excluded from the discovery path.
        """
        return [
            e for e in self._cache.values()
            if intent_name in e.intents and e.activation in ("discovery", "both")
        ]
```

REPLACE:
```python
    def find_by_intent(
        self, intent_name: str, *, agent_id: str | None = None,
    ) -> list[CognitiveSkillEntry]:
        """Reverse lookup: which skills handle a given intent (discovery mode).

        AD-626: Only returns skills with activation 'discovery' or 'both'.
        Augmentation-only skills are excluded from the discovery path.

        BF-1062 (#2150): with *agent_id*, the Captain's per-agent skill switch
        applies (``_admit_for_agent``), then this path's rule again. The path
        has no department or rank filter, so every skill matching it is
        already listed: a skill switched Off is dropped and a grant adds
        nothing. Without an agent id, or with no rows for it, the answer is
        as before.
        """
        entries = [e for e in self._cache.values() if _discovers(e, intent_name)]
        if agent_id is None:
            return entries
        return [
            e for e in self._admit_for_agent(entries, agent_id)
            if _discovers(e, intent_name)
        ]
```

**P-CAT-4** (`:464-489`, `find_augmentation_skills`)

SEARCH:
```python
    def find_augmentation_skills(
        self,
        intent_name: str,
        department: str | None = None,
        agent_rank: str | None = None,
    ) -> list[CognitiveSkillEntry]:
        """AD-626: Find skills that augment an already-handled intent.

        Returns skills where activation is 'augmentation' or 'both',
        intent_name is in the skill's declared intents, and department/rank
        filters pass.
        """
        results = []
        for entry in self._cache.values():
            if entry.activation not in ("augmentation", "both"):
                continue
            if intent_name not in entry.intents:
                continue
            if department and entry.department != "*" and entry.department != department:
                continue
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            results.append(entry)
        return results
```

REPLACE:
```python
    def find_augmentation_skills(
        self,
        intent_name: str,
        department: str | None = None,
        agent_rank: str | None = None,
        *,
        agent_id: str | None = None,
    ) -> list[CognitiveSkillEntry]:
        """AD-626: Find skills that augment an already-handled intent.

        Returns skills where activation is 'augmentation' or 'both',
        intent_name is in the skill's declared intents, and department/rank
        filters pass.

        BF-1062 (#2150): with *agent_id*, the Captain's per-agent skill switch
        applies to that result (``_admit_for_agent``: a grant adds a skill from
        outside the department or rank, a restriction drops one), then this
        path's rule again, so a grant adds only a skill that augments
        *intent_name*. Without an agent id, or with no rows for it, the answer
        is as before.
        """
        results = []
        for entry in self._cache.values():
            if not _augments(entry, intent_name):
                continue
            if department and entry.department != "*" and entry.department != department:
                continue
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            results.append(entry)
        if agent_id is None:
            return results
        return [
            e for e in self._admit_for_agent(results, agent_id)
            if _augments(e, intent_name)
        ]
```

**P-CAT-5** (`:491-529`, `find_triggered_skills`)

SEARCH:
```python
    def find_triggered_skills(
        self,
        intended_actions: list[str],
        intent_name: str,
        department: str | None = None,
        agent_rank: str | None = None,
    ) -> list[CognitiveSkillEntry]:
        """AD-643a: Find augmentation skills matching specific action triggers.

        Unlike find_augmentation_skills() which matches by intent name,
        this matches by action trigger tags declared in probos-triggers.
        Falls back to intent matching for skills without triggers (backward compat).
        """
        if not intended_actions:
            return []

        action_set = set(intended_actions)
        results = []
        for entry in self._cache.values():
            if entry.activation not in ("augmentation", "both"):
                continue
            # AD-643a: Match by triggers if declared
            if entry.triggers:
                if not action_set.intersection(entry.triggers):
                    continue
            else:
                # No triggers declared — fall back to intent matching (backward compat)
                if intent_name not in entry.intents:
                    continue
            # Department gate
            if department and entry.department != "*" and entry.department != department:
                continue
            # Rank gate
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            results.append(entry)
        return results
```

REPLACE:
```python
    def find_triggered_skills(
        self,
        intended_actions: list[str],
        intent_name: str,
        department: str | None = None,
        agent_rank: str | None = None,
        *,
        agent_id: str | None = None,
    ) -> list[CognitiveSkillEntry]:
        """AD-643a: Find augmentation skills matching specific action triggers.

        Unlike find_augmentation_skills() which matches by intent name,
        this matches by action trigger tags declared in probos-triggers.
        Falls back to intent matching for skills without triggers (backward compat).

        BF-1062 (#2150): with *agent_id*, the Captain's per-agent skill switch
        applies to that result (``_admit_for_agent``), then this path's rule
        again, so a grant adds only a skill an intended action triggers (or,
        without triggers, one declaring the intent) and a restriction drops
        one. Without an agent id, or with no rows for it, the answer is as
        before.
        """
        if not intended_actions:
            return []

        action_set = set(intended_actions)
        results = []
        for entry in self._cache.values():
            # AD-643a: match by triggers if declared, else by intent (backward compat)
            if not _triggered_by(entry, action_set, intent_name):
                continue
            # Department gate
            if department and entry.department != "*" and entry.department != department:
                continue
            # Rank gate
            if agent_rank:
                agent_rank_order = _RANK_ORDER.get(agent_rank, 0)
                if _RANK_ORDER.get(entry.min_rank, 0) > agent_rank_order:
                    continue
            results.append(entry)
        if agent_id is None:
            return results
        return [
            e for e in self._admit_for_agent(results, agent_id)
            if _triggered_by(e, action_set, intent_name)
        ]
```

### Section 2: `src/probos/cognitive/cognitive_agent.py`

**P-AGT-1** (`:6653-6657`, the routed chain's triggered-skill load)

SEARCH:
```python
            rank_val = rank.value if hasattr(rank, 'value') else rank
            entries = catalog.find_triggered_skills(
                intended_actions, intent,
                department=department, agent_rank=rank_val,
            )
```

REPLACE:
```python
            rank_val = rank.value if hasattr(rank, 'value') else rank
            # BF-1062 (#2150): the Captain's per-agent skill switch applies.
            entries = catalog.find_triggered_skills(
                intended_actions, intent,
                department=department, agent_rank=rank_val, agent_id=self.id,
            )
```

**P-AGT-2** (`:6725-6728`, the undeclared-action "missed skills" lookup)

SEARCH:
```python
                            triggered = catalog.find_triggered_skills(
                                [tag], intent,
                                department=department, agent_rank=rank_val,
                            )
```

REPLACE:
```python
                            triggered = catalog.find_triggered_skills(
                                [tag], intent,
                                department=department, agent_rank=rank_val,
                                agent_id=self.id,  # BF-1062: never name a switched-off skill as missed
                            )
```

**P-AGT-3** (`:8389-8392`, the intent path)

SEARCH:
```python
            _catalog = getattr(self, '_cognitive_skill_catalog', None)
            if _catalog:
                _skill_entries = _catalog.find_by_intent(intent.intent)
                if _skill_entries:
```

REPLACE:
```python
            _catalog = getattr(self, '_cognitive_skill_catalog', None)
            if _catalog:
                # BF-1062 (#2150): a skill the Captain switched Off for this agent
                # does not take the intent; with none left the agent self-deselects.
                _skill_entries = _catalog.find_by_intent(intent.intent, agent_id=self.id)
                if _skill_entries:
```

**P-AGT-4** (`:8640-8644`, the augmentation path)

SEARCH:
```python
        entries = catalog.find_augmentation_skills(
            intent, department=department, agent_rank=rank_val,
        )
        if not entries:
            if _SKILL_DEBUG:
```

REPLACE:
```python
        # BF-1062 (#2150): the Captain's per-agent skill switch applies.
        entries = catalog.find_augmentation_skills(
            intent, department=department, agent_rank=rank_val, agent_id=self.id,
        )
        if not entries:
            if _SKILL_DEBUG:
```

### Section 3: `docs/development/capability-affordance-layer.md`

**P-DOC-1** (`:182-183`, slice 1's text)

SEARCH:
```
  skill switched On loads outside the department). The triggered,
  augmentation and intent loaders do not read it yet (#2150).
```

REPLACE:
```
  skill switched On loads outside the department). BF-1062 slice 2: the
  augmentation, trigger and intent loaders apply it to their own result and
  then re-apply their own rule, so a skill switched Off no longer loads on a
  turn, and a skill switched On loads only where it augments the intent or an
  intended action triggers it. The intent path has no department or rank
  filter, so a grant changes nothing there. No code sets a `rank` on a live
  agent and only the Yeoman has a `department`, so for every other crew
  member the augmentation and trigger paths filter by neither today and a
  grant adds nothing there either (tracked separately); the Yeoman filters
  by its department, so a grant outside it adds a skill there.
  The prompt's skill descriptions and the ANALYZE trigger list do not read
  the switch yet (slice 3, #2150).
```

### Section 4: existing test helpers (D7)

**P-T626** (`tests/test_ad626_skill_activation.py:49-52`)

SEARCH:
```python
def _make_catalog(*entries: CognitiveSkillEntry) -> CognitiveSkillCatalog:
    catalog = CognitiveSkillCatalog.__new__(CognitiveSkillCatalog)
    catalog._cache = {e.name: e for e in entries}
    return catalog
```

REPLACE:
```python
def _make_catalog(*entries: CognitiveSkillEntry) -> CognitiveSkillCatalog:
    catalog = CognitiveSkillCatalog.__new__(CognitiveSkillCatalog)
    catalog._cache = {e.name: e for e in entries}
    # BF-1062: __init__ sets this; the loaders read it when the agent passes its id.
    catalog._grant_store = None
    return catalog
```

**P-T596B** (`tests/test_cognitive_skill_596b.py:44-47`)

SEARCH:
```python
    catalog.effective_entries_for_agent.return_value = entries or []
    catalog.get_instructions.side_effect = lambda name: (instructions or {}).get(name)
    catalog.find_by_intent.side_effect = lambda i: (intent_map or {}).get(i, [])
    return catalog
```

REPLACE:
```python
    catalog.effective_entries_for_agent.return_value = entries or []
    catalog.get_instructions.side_effect = lambda name: (instructions or {}).get(name)
    # BF-1062: handle_intent passes the agent id (no grant store in this unit).
    catalog.find_by_intent.side_effect = lambda i, agent_id=None: (intent_map or {}).get(i, [])
    return catalog
```

### Section 5: `tests/test_bf1062_s2_skill_paths_agent_overlay.py` (new file, full) (P-NEW-1)

```python
"""BF-1062 slice 2 (#2150): the augmentation, trigger and intent paths follow the
Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
AD-983b's ``_api_runtime``) over a real DB-less ``SkillGrantStore`` and a real
``CognitiveSkillCatalog`` scanning ``SKILL.md`` files written here. Each path is
then driven through its real consumer on ``CognitiveAgent``:

- augmentation: ``_load_augmentation_skills``;
- trigger: ``_execute_chain_with_intent_routing`` on a real ``SubTaskExecutor``
  whose QUERY and ANALYZE are stand-ins with no model call (the AD-1347 S4 rig).
  Its undeclared-action lookup runs only after a communication chain's COMPOSE,
  so it is held by an AST check and by the catalog call with its arguments;
- intent: ``handle_intent`` on AD-596b's agent rig (perceive and decide mocked).

``department`` and ``rank`` are set on the agent here. The two calls read them
with ``getattr(self, ..., None)``; no ``src`` code sets ``rank`` on a live agent
and only ``YeomanAgent`` sets ``department``, so the department cases hold where
the attributes are set.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import textwrap
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.crew_profile import Rank
from probos.types import IntentMessage
from tests import test_cognitive_skill_596b as ad596b
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, intents, triggers. AD-983b's rig adds
# science-skill (discovery, science, do_science) and eng-skill (discovery,
# engineering, do_engineering).
_PATH_SKILLS: tuple[tuple[str, str, str, str, str], ...] = (
    ("all-aug", "augmentation", "*", "proactive_think", ""),
    ("sci-aug", "augmentation", "science", "proactive_think", ""),
    ("eng-aug", "augmentation", "engineering", "proactive_think", ""),
    ("all-note", "augmentation", "*", "", "notebook"),
    ("sci-note", "augmentation", "science", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "", "notebook"),
    ("eng-endorse", "augmentation", "engineering", "", "endorse"),
)
_CHAIN_INTENT = "ward_room_notification"
_CATALOG_LOGGER = "probos.cognitive.skill_catalog"


def _write_skill_md(
    root: Path, name: str, activation: str, department: str, intents: str, triggers: str,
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
        "  probos-min-rank: ensign",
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

    for row in _PATH_SKILLS:
        _write_skill_md(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


def _switch(client: TestClient, agent: str, skill: str, enabled: bool, reason: str) -> None:
    resp = client.post(
        f"/api/agent/{agent}/capabilities/set",
        json={"kind": "skill", "id": skill, "enabled": enabled, "reason": reason},
    )
    assert resp.status_code == 200, resp.text


def _rows(runtime: Any, agent: str) -> list[tuple[str, bool, str]]:
    return sorted(
        (g.skill_name, g.is_restriction, g.reason)
        for g in runtime.skill_grant_store.get_active_grants_sync(agent)
    )


def _crew(runtime: Any, agent_id: str) -> Any:
    """A real science ensign holding the real catalog (attached as onboarding does)."""
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = "science_officer"
    agent.callsign = agent_id
    agent.department = "science"
    agent.rank = Rank.ENSIGN
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    return agent


def _augmented(agent: Any, intent: str = "proactive_think") -> list[str]:
    """The augmentation skills one turn loads (AD-626), checked against the text it injects."""
    text = agent._load_augmentation_skills(intent)
    names = sorted(e.name for e in agent._augmentation_skills_used)
    assert all(f"# {name} body" in text for name in names), text
    return names


class _Query:
    """QUERY with no reads: the triage needs a result, not thread context."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name, result={}, success=True)


class _Analysis:
    """ANALYZE's JSON contract with no model call."""

    def __init__(self, actions: list[str]) -> None:
        self._actions = actions

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": list(self._actions)}, success=True,
        )


def _triggered(agent: Any) -> list[str]:
    """The skills one routed chain loads for ``notebook`` (AD-643a), checked against the text."""
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, _Query())
    executor.register_handler(SubTaskType.ANALYZE, _Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    observation: dict = {
        "intent": _CHAIN_INTENT,
        "intent_id": "bf1062-s2",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }
    # notebook is not a communication action: the chain loads the triggered
    # skills, then hands the turn back to the single call (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    names = sorted(e.name for e in agent._augmentation_skills_used)
    text = observation.get("_augmentation_skill_instructions", "")
    assert all(f"# {name} body" in text for name in names), text
    return names


def _discovered(runtime: Any, agent_id: str, intent: str = "do_science") -> str | None:
    """The skill ``handle_intent`` activates for an intent the agent does not handle, or None."""
    agent = ad596b.TestHandleIntentSkills()._make_agent(catalog=runtime.cognitive_skill_catalog)
    agent.id = agent_id
    result = asyncio.run(agent.handle_intent(IntentMessage(intent=intent, target_agent_id=None)))
    if not agent.decide.called:
        assert result is None
        return None
    return agent.decide.call_args[0][0]["cognitive_skill_name"]


# --- augmentation path -------------------------------------------------------


def test_augmentation_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    assert _augmented(agent) == ["all-aug", "sci-aug"]
    _switch(client, "sci-1", "sci-aug", False, "off for this agent")

    assert _augmented(agent) == ["all-aug"]
    assert _rows(runtime, "sci-1") == [("sci-aug", True, "off for this agent")]


def test_augmentation_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-aug", False, "off")
    assert _augmented(agent) == ["all-aug"]
    _switch(client, "sci-1", "sci-aug", True, "on again")

    assert _augmented(agent) == ["all-aug", "sci-aug"]
    assert _rows(runtime, "sci-1") == [("sci-aug", False, "on again")]


def test_augmentation_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-aug", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.find_augmentation_skills(
        "proactive_think", department="science", agent_rank="ensign",
    )

    assert _augmented(_crew(runtime, "sci-2")) == sorted(e.name for e in unattributed)
    assert _augmented(_crew(runtime, "sci-2")) == ["all-aug", "sci-aug"]
    assert _augmented(_crew(runtime, "sci-1")) == ["all-aug"]
    assert _rows(runtime, "sci-2") == []


def test_augmentation_grant_outside_department_adds_only_a_skill_that_augments_the_intent(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-aug", "eng-skill", "eng-note"):
        _switch(client, "sci-1", skill, True, "cross-train")
    agent = _crew(runtime, "sci-1")

    # eng-skill is a discovery skill and eng-note declares no intent: granted, not augmenting.
    assert _augmented(agent) == ["all-aug", "eng-aug", "sci-aug"]
    assert _augmented(agent, "direct_message") == []
    assert _augmented(_crew(runtime, "sci-2")) == ["all-aug", "sci-aug"]


# --- trigger path ------------------------------------------------------------


def test_trigger_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    assert _triggered(agent) == ["all-note", "sci-note"]
    _switch(client, "sci-1", "sci-note", False, "off for this agent")

    assert _triggered(agent) == ["all-note"]
    assert _rows(runtime, "sci-1") == [("sci-note", True, "off for this agent")]


def test_trigger_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-note", False, "off")
    assert _triggered(agent) == ["all-note"]
    _switch(client, "sci-1", "sci-note", True, "on again")

    assert _triggered(agent) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-1") == [("sci-note", False, "on again")]


def test_trigger_agent_without_rows_unchanged_beside_a_switched_off_peer(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.find_triggered_skills(
        ["notebook"], _CHAIN_INTENT, department="science", agent_rank="ensign",
    )

    assert _triggered(_crew(runtime, "sci-2")) == sorted(e.name for e in unattributed)
    assert _triggered(_crew(runtime, "sci-2")) == ["all-note", "sci-note"]
    assert _triggered(_crew(runtime, "sci-1")) == ["all-note"]
    assert _rows(runtime, "sci-2") == []


def test_trigger_grant_outside_department_adds_only_a_skill_an_intended_action_triggers(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-note", "eng-endorse", "eng-aug"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # eng-endorse is triggered by endorse, eng-aug by no action and not by this intent.
    assert _triggered(_crew(runtime, "sci-1")) == ["all-note", "eng-note", "sci-note"]
    assert _triggered(_crew(runtime, "sci-2")) == ["all-note", "sci-note"]


def test_the_undeclared_action_lookup_does_not_name_a_switched_off_skill_as_missed(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "off")
    catalog = runtime.cognitive_skill_catalog

    # The arguments cognitive_agent.py passes for one undeclared tag (AD-643b).
    def missed(agent_id: str) -> list[str]:
        return sorted(e.name for e in catalog.find_triggered_skills(
            ["notebook"], _CHAIN_INTENT,
            department="science", agent_rank="ensign", agent_id=agent_id,
        ))

    assert missed("sci-1") == ["all-note"]
    assert missed("sci-2") == ["all-note", "sci-note"]


def test_both_trigger_lookups_of_the_routing_chain_pass_the_agent_id() -> None:
    # The undeclared-action lookup runs only after a communication chain's
    # COMPOSE, which the rig above does not reach; the caller seam is held here.
    source = textwrap.dedent(inspect.getsource(CognitiveAgent._execute_chain_with_intent_routing))
    calls = [
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "find_triggered_skills"
    ]
    assert len(calls) == 2
    for call in calls:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        assert keywords.get("agent_id") == "self.id", keywords


# --- intent path -------------------------------------------------------------


def test_intent_off_makes_the_agent_self_deselect(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _discovered(runtime, "sci-1") == "science-skill"
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _discovered(runtime, "sci-1") is None
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_intent_on_after_off_activates_the_skill_again(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _discovered(runtime, "sci-1") is None
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _discovered(runtime, "sci-1") == "science-skill"
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on again")]


def test_intent_agent_without_rows_unchanged_beside_a_switched_off_peer(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _discovered(runtime, "sci-2") == "science-skill"
    assert _discovered(runtime, "sci-1") is None
    assert _rows(runtime, "sci-2") == []


def test_intent_grant_adds_nothing_and_the_path_rule_still_holds(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-skill", "eng-aug"):
        _switch(client, "sci-1", skill, True, "cross-train")
    catalog = runtime.cognitive_skill_catalog

    def names(intent: str, agent_id: str) -> list[str]:
        return [e.name for e in catalog.find_by_intent(intent, agent_id=agent_id)]

    # The path has no department filter: a peer without the grant gets eng-skill too.
    assert names("do_science", "sci-1") == ["science-skill"]
    assert names("do_engineering", "sci-1") == ["eng-skill"]
    assert names("do_engineering", "sci-2") == ["eng-skill"]
    # eng-aug is granted but augmentation-only: never discovered.
    assert names("proactive_think", "sci-1") == []
    assert _discovered(runtime, "sci-2", "do_engineering") == "eng-skill"


# --- no agent id; read failure -------------------------------------------------


def test_without_an_agent_id_every_path_answers_as_before(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    catalog = runtime.cognitive_skill_catalog

    def answers() -> tuple[list[Any], list[Any], list[Any]]:
        return (
            catalog.find_augmentation_skills("proactive_think", department="science", agent_rank="ensign"),
            catalog.find_triggered_skills(["notebook"], _CHAIN_INTENT, department="science", agent_rank="ensign"),
            catalog.find_by_intent("do_science"),
        )

    before = answers()
    for skill in ("sci-aug", "sci-note", "science-skill"):
        _switch(client, "sci-1", skill, False, "off")
    _switch(client, "sci-1", "eng-aug", True, "on")

    assert answers() == before
    assert [sorted(e.name for e in found) for found in before] == [
        ["all-aug", "sci-aug"], ["all-note", "sci-note"], ["science-skill"],
    ]


def test_a_grant_store_read_failure_is_logged_at_warning_and_the_turn_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, _client = _rig(tmp_path)

    def _down(*_args: Any, **_kwargs: Any) -> list[Any]:
        raise RuntimeError("grant store down")

    monkeypatch.setattr(runtime.skill_grant_store, "get_active_grants_sync", _down)
    caplog.clear()
    caplog.set_level(logging.WARNING, logger=_CATALOG_LOGGER)

    _augmented(_crew(runtime, "sci-1"))  # answers; does not raise

    warnings = [
        r for r in caplog.records
        if r.name == _CATALOG_LOGGER and r.levelno == logging.WARNING
        and "skill grant read failed" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "sci-1" in warnings[0].getMessage()
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | `find_augmentation_skills`: `return results` unconditionally (no overlay) | T-A1..A4, T-W1 |
| M2 | `find_triggered_skills`: `return results` unconditionally | T-T1..T5 |
| M3 | `find_by_intent`: `return entries` unconditionally | T-I1..I3 |
| M4 | augmentation: drop the rule after the helper (`return self._admit_for_agent(results, agent_id)`) | T-A4 (eng-skill, eng-note added; `direct_message` non-empty) |
| M5 | trigger: drop the rule after the helper | T-T4 (eng-endorse, eng-aug added) |
| M6 | intent: drop the rule after the helper | T-I4 (eng-skill under `do_science`, eng-aug under `proactive_think`) |
| M7 | `cognitive_agent.py` P-AGT-4: drop `agent_id=self.id` | T-A1..A4, T-W1 |
| M8 | P-AGT-1: drop `agent_id=self.id` | T-T1..T4, T-T6 |
| M9 | P-AGT-2: drop `agent_id=self.id` | T-T6 |
| M10 | P-AGT-3: drop `agent_id=self.id` | T-I1..I3 |
| M11 | P-CAT-1: `logger.warning` back to `logger.debug` | T-W1 |
| M12 | augmentation: re-apply department/rank after the helper | T-A4 (eng-aug removed) |
| M13 | trigger: re-apply department/rank after the helper | T-T4 (eng-note removed) |
| M14 | `_triggered_by`: ignore `entry.triggers` (always the intent fallback) | `test_ad643a_intent_routing.py::TestFindTriggeredSkills::test_matches_single_trigger`, `::test_no_match_returns_empty`, T-T1 |
| M15 | `_augments`: drop the activation check | `test_ad626_skill_activation.py::TestFindAugmentationSkills` (the discovery-excluded case) |
| M16 | `_discovers`: drop the activation check | `test_ad626_skill_activation.py::TestFindByIntentDiscoveryFilter` |

**Equivalent:** E1, delete `if agent_id is None: return ...` in any of the three (a `None` id reads no rows, `skill_grants.py:205`, and the re-applied rule keeps the list and its order; every catalog the suite builds now has `_grant_store`).
**Survivor by design:** SV1, fail-closed in the helper's `except` (T-W1 pins the warning, not which skills load on that branch; D5, S1 SV2).
**Totals:** 16 to kill, 1 equivalent, 1 survivor by design. One campaign of record against the overlay of section 6 on the base the oracle names, with each file's sha256; a Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- S3: `get_descriptions`, `get_eligible_triggers` (the ANALYZE trigger list), the SkillBridge profile. Until S3 the prompt can advertise a skill these paths no longer load, and ANALYZE can be told a trigger whose skill is switched Off (the action then loads nothing for it).
- `skill_bridge.py:237`, `commands_skill.py:82` (works unchanged with no agent id), `use_skill_tool.py`, `effective_entries_for_agent`, the route, the stores, BF-1061's row semantics.
- How live agents get `department`/`rank` (F1).
- No event, schema, config field or new import. No new cross-layer import (`cognitive_agent.py` already calls the catalog).

## 9. Acceptance Criteria

1. Section 6 applies to the base: every SEARCH once; after the build `git status` shows `skill_catalog.py`, `cognitive_agent.py`, the doc, the two edited test helpers and the new test file only.
2. Red-first: 15 red, 1 green (T-N1), each red as section 5 names it.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M16.
5. `uvx ruff check` on the changed Python files is clean; `scripts/check_architecture_principles.py --check` reports nothing new (`CognitiveSkillCatalog` is frozen with triggers `[lines, methods]`, `docs/development/architecture-baseline.yaml:649-653`; the predicates are module functions, so the method count does not move).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-14, `788598c9`)

Grep tool (shown as `grep -n`) and Read tool:

```
git log --oneline -6: 788598c95 scratch: BF-1062 slice 1 emit ... ; 158621b80/f82d1f4b0/579bc7cb0 (#2146); aa64f7dfa
grep -n "def \|_admit_for_agent" src/probos/cognitive/skill_catalog.py
  224 class CognitiveSkillCatalog; 252 self._grant_store: Any = None; 362 effective_entries_for_agent
  382 return self._admit_for_agent(entries, agent_id); 384 def _admit_for_agent; 424 get_descriptions
  453 find_by_intent; 464 find_augmentation_skills; 491 find_triggered_skills; 531 get_eligible_triggers
read skill_catalog.py:184-257 (_validate_spec ends :217-221 "Compatibility exceeds 500 characters" / return errors)
read skill_catalog.py:335-560 (the helper :397-407 logs at debug; the three loaders verbatim as in the SEARCH blocks)
read skill_catalog.py:94-167 (frontmatter: probos-activation, probos-intents, probos-triggers, probos-department, probos-min-rank)
grep -n "find_augmentation_skills|find_triggered_skills|find_by_intent|get_eligible_triggers" src
  cognitive_agent.py:6555 (eligible), :6654, :6725, :8391, :8640; commands_skill.py:82; skill_bridge.py:237
read cognitive_agent.py:6429-6444, 6444-6530 (:6448-6451 department fallback to get_department; :6489 _agent_rank)
read cognitive_agent.py:6530-6770 (:6582-6594 triage try; :6649-6680 trigger load, no try; :6719-6730 undeclared lookup)
read cognitive_agent.py:6769-6815 (_re_reflect_with_feedback inside try)
read cognitive_agent.py:8304-8343 (handle_intent -> _handle_admitted_intent; :8334 is_direct)
read cognitive_agent.py:8384-8411 (intent path, no try; :8408-8409 return None = self-deselect)
read cognitive_agent.py:8621-8676 (_load_augmentation_skills, no try around :8640)
grep -n "^class CognitiveAgent|^_SKILL_DEBUG" cognitive_agent.py: 399, 1161 class CognitiveAgent(BaseAgent)
grep -n "_ACTION_MARKER|def _action_markers_in" cognitive_agent.py: 417-429
grep -n "self\.id" src/probos/substrate/agent.py: 47 self.id: AgentID = kwargs.pop("agent_id", None) or uuid...; 225 _replace_id
read routers/agents.py:1840-1904 (:1842 runtime.registry.get(agent_id); :1881-1898 skill branch writes rows under agent_id)
read skill_grants.py:195-215 (get_active_grants_sync: in-memory scan, zero I/O)
read commands_skill.py:70-94 (find_augmentation_skills(intent, department=, agent_rank=), no agent id)
grep -n "_cognitive_skill_catalog\s*=" src: agent_onboarding.py:173,599; startup/finalize.py:6210
grep -n "def set_sub_task_executor" cognitive_agent.py: 1794
read sub_task.py:585-607 (a required step with no handler raises SubTaskStepError)
grep -n "^class Rank" src: crew_profile.py:35 (ENSIGN = "ensign")
read tests/test_ad626_skill_activation.py:1-70, 265-344 (_make_catalog via __new__ :49-52; agent rig binds _load_augmentation_skills)
read tests/test_cognitive_skill_596b.py:1-130 (:46 lambda i:), 299-427 (TestHandleIntentSkills._make_agent :306-346)
read tests/test_ad596c_skill_bridge.py:38-57 (SkillBridge mock; out of scope)
read tests/test_ad643a_intent_routing.py:166-250 (TestFindTriggeredSkills), 300-369 (source scans of other strings)
read tests/test_trigger_learning.py:40-89 (partial catalog, catalog-only calls)
read tests/test_ad625_comm_discipline.py:225-251 (partial catalog, get_descriptions only)
read tests/test_ad1347_s4_chain_lookup.py:1-245 (real agent + SubTaskExecutor rig; non-comm returns None)
read tests/test_ad632f_activation_triggers.py:1-60 (CognitiveAgent built in sync tests)
read tests/test_ad983b_capability_enablement.py:1-79, 190-236 (_api_runtime; registry.get returns the agent for any id)
read tests/test_bf1062_s1_use_skill_agent_overlay.py:1-30 (import order after the build correction)
read tests/test_ad666_sensorium.py:950-964 (AST walk over the routing method: precedent for T-T6)
read tests/test_bf688_chain_priority_inheritance.py:118-133 (scans another stamp)
grep -n "skill_catalog" docs/development/architecture-baseline.yaml: 649-653 triggers lines, methods
grep -n "BF-1062|do not read it yet" docs: capability-affordance-layer.md:180-183
grep -n "^asyncio_mode|^addopts" pyproject.toml: asyncio_mode = "auto"; -n 16 --dist=loadfile
```

## 11. Absence Verified (2026-12-14)

```
CLAIM: no src code sets department or rank on an agent, except `YeomanAgent.department` (a class attribute)
RUN:   grep -n "\.(rank|department)\s*=[^=]" src/probos ; grep -n "setattr\(.*(rank|department)" src/probos ;
       grep -n "def rank\(|def department\(" src/probos ; grep -n "setattr\(self|setattr\(agent" src/probos ;
       grep -n "^    (department|rank)\s*(:[^=]*)?=" src/probos
FOUND: shell.py:457, session.py:65/213 (shell session), expertise_directory.py:64 (profile), skill_catalog.py:767 (entry);
       no setattr; chat_facilitator.py:290 (unrelated method); no setattr(self/agent); dataclass fields; and
       yeoman.py:135, `department = "Bridge"` on `YeomanAgent` (read by the loaders through getattr: the Yeoman alone)
HOLDS: yes for `rank` and for `department` on every agent but the Yeoman (from source; a live-vessel probe is listed in section 12)

CLAIM: no test fake or side_effect for the three methods other than the two edited
RUN:   grep -n "(find_by_intent|find_triggered_skills|find_augmentation_skills)(\.side_effect)? ?=" tests ;
       grep -n "def find_augmentation_skills|def find_triggered_skills|def find_by_intent" tests
FOUND: test_ad596c_skill_bridge.py:46 (SkillBridge path, not changed), test_cognitive_skill_596b.py:46 (P-T596B); no defs
HOLDS: yes

CLAIM: no test asserts the call arguments of the three methods
RUN:   grep -n "(find_...)\.assert|(find_...)\.call_args" tests
FOUND: test_cognitive_skill_596b.py:396 find_by_intent.assert_not_called() (unaffected)
HOLDS: yes

CLAIM: of the partial catalogs (__new__), only test_ad626's reaches a call site that now passes an id
RUN:   grep -n "CognitiveSkillCatalog\.__new__|_grant_store" tests
FOUND: test_ad626:50 (agent rig: P-T626), test_ad625:236 (get_descriptions), test_ad643a:171,366 and
       test_trigger_learning:58 (catalog calls without an id)
HOLDS: yes

CLAIM: no source scan reads the changed lines
RUN:   grep -n "(cognitive_agent|skill_catalog)\.py[\"']\)?\.read_text|getsource\(CognitiveSkillCatalog|getsource\(CognitiveAgent\.(handle_intent|_load_augmentation_skills|_execute_chain_with_intent_routing)" tests ;
       grep -n "find_|agent_rank=|department=" in the files found
FOUND: test_ad591/590/584c/bf157 (read cognitive_agent.py for other strings; no find_ hits), test_ad643a:344,350,
       test_ad666:957, test_bf688:126 (other strings/calls)
HOLDS: yes

CLAIM: the new names are free
RUN:   grep -n "\b(_discovers|_augments|_triggered_by)\b|test_bf1062_s2" (worktree)
FOUND: nothing
HOLDS: yes

CLAIM: the log message text is asserted nowhere
RUN:   grep -n "skill grant read failed|using dept/rank defaults" (worktree)
FOUND: skill_catalog.py:404, routers/agents.py:1293 (its own debug line, unchanged), the S1 prompt
HOLDS: yes
```

**Not verified:** no Python ran for this draft (the bridge allows no new files; the oracle, red-first and campaign are the orchestrator's). That the S4-style chain rig reaches the triggered-skill load with a stand-in QUERY is inferred from `test_ad1347_s4_chain_lookup.py:218-230` (same branch, real QueryHandler there) and `sub_task.py:590-607`. That reusing `TestHandleIntentSkills._make_agent` with a real catalog activates the skill is inferred from `test_cognitive_skill_596b.py:398-417`. No live data read.

## 12. Check again at build time (probes for the orchestrator)

- Slice 1 merged as emitted: P-CAT-1's SEARCH is S1's helper text.
- Red-first run: every premise line (the pre-switch default sets) passes at base; reds are on the lines section 5 names.
- Live probe for F1 (read-only, the vessel's log under `%LOCALAPPDATA%\ProbOS\data`): lines `AD-626: Loaded augmentation skill '<name>'` or `AD-643a: Loaded triggered skill '<name>'` where `<name>` is a department skill and the agent belongs to another department confirm that department filtering is not in force live for that agent (the Yeoman's department is set, so this probe does not apply to it). Absence of such lines proves nothing (department-specific augmentation skills may not exist on the vessel).

## 13. Prior Art and Blind Spots

**Internal:** S1's `_admit_for_agent` (the rule), AD-983b (grant adds, restriction wins), AD-626/AD-643a/AD-596b (the three path rules, kept verbatim as predicates). **External prior art:** skipped, ProbOS-specific grant plumbing; `docs/research/reference-projects.md` not consulted (a BF slice).

**Blind spots:**
- Department/rank never set on live agents (F1; the Yeoman's department excepted): the main limit on what this slice changes live.
- The undeclared-action lookup names "missed skills" in re-reflect feedback: without this slice it would name a skill the agent was barred from (P-AGT-2).
- Two or more grants matching one path: their order follows S1's set iteration (hash-seed dependent), so the concatenated instructions' order can vary between runs (F4).
- The ANALYZE trigger list (S3) still advertises triggers of switched-off skills.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2150: the build prompt of BF-1062 slice 2: the augmentation, trigger and intent skill paths follow the Captain's per-agent skill switch (Refs #2150)` (this file).
2. `#2150: the augmentation, trigger and intent skill paths follow the Captain's per-agent skill switch: a skill switched Off no longer loads on a turn (Refs #2150)` (two `src` files, the doc, two test helpers, the new test file).
3. `#2150: the tracker entries of BF-1062 slice 2 (Refs #2150)` (PROGRESS, DECISIONS, and the regenerated ledger pair if the tooling asks).

PROGRESS.md entry:
```
**BF-1062 slice 2 (2026-12-14), #2150 -- the augmentation, trigger and intent skill paths follow the Captain's per-agent skill switch.**
- **Cause.** The three catalog paths that decide which skills a turn activates read department and rank only, so a skill switched Off still loaded on the crew member's turns.
- **Change.** D1-D8 of `prompts/bf-1062-s2-skill-paths-agent-overlay.md`: each path takes the agent id, applies slice 1's overlay to its own result and re-applies its own rule; the four call sites in `cognitive_agent.py` pass `self.id`; the overlay's read failure is logged at warning. No agent id, or no rows: as before.
- **The Captain sees.** A skill switched Off in Personnel no longer loads for that crew member as an augmentation, triggered or intent skill (with no other skill for the intent, the crew member stands down from it). A skill switched On shows no change on these paths today, except for the Yeoman: no code sets a rank on a live agent and only the Yeoman has a department, so these paths already load every matching skill for every other crew member, and a skill switched On outside the Yeoman's department is added for the Yeoman (separate finding). The prompt's skill list and the ANALYZE trigger list follow in slice 3.
- Tests `tests/test_bf1062_s2_skill_paths_agent_overlay.py` (16; 16 collected); one line each in `tests/test_ad626_skill_activation.py` and `tests/test_cognitive_skill_596b.py`.
```

DECISIONS.md entry:
```
### BF-1062 slice 2 -- the skill paths apply the per-agent overlay, then their own rule (2026-12-14, #2150)
- **The rule.** Each activation path (augmentation, trigger, intent) filters by department and rank, applies the per-agent overlay, then re-applies its own rule, so a grant only adds a skill that matches the path and a restriction always removes. The intent path has no department or rank filter, so a grant changes nothing there. The overlay's read failure stays fail-open and is logged at warning.
- **Rejected.** Per-path public `*_for_agent` methods (three surfaces for one rule); re-applying department and rank after the overlay (erases every grant); refusing every skill on a read failure (drops every skill ship-wide); setting department and rank on live agents here (changes every crew member's skills; separate finding).
```

**The PR:** for example `BF-1062 slice 2 (#2150): the skill paths follow the Captain's per-agent skill switch`. Body: `Refs #2150` (slice 3 remains), what it proves, the focused result, the red-first count, the campaign record, the gate receipt.

**What the PR proves:** through the real route and store, a real catalog and the real consumers (`_load_augmentation_skills`, the routed chain's triggered load, `handle_intent`), Off removes, On after Off returns, a peer without rows is unchanged, a grant adds only a skill matching the path's rule where department and rank are set, the undeclared-action lookup passes the agent id (AST) and drops a switched-off skill (catalog), no agent id answers as before, and a read failure is logged at warning.
**What it does not prove:** anything on the vessel; that live turns reach these paths with department or rank (they do not, F1; the Yeoman's department excepted); the prompt's skill list (slice 3).

## 15. Follow-ups (recorded, not filed)

- **F1 (decided: a later slice of #2150, #2150 comment 7690625440; severity P2):** no `src` code sets `rank` on an agent, and `department` only on `YeomanAgent` (section 11), so `_load_augmentation_skills` (`cognitive_agent.py:8636-8638`), the routed chain's trigger lookups (`:6651-6653`) and `/skill loaded` (`commands_skill.py:78-80`) filter by no department and no rank on the vessel for every other crew member, while the ANALYZE trigger list falls back to `get_department(agent_type)` (`:6448-6451`, `:6551-6558`): two halves of one turn disagree. Direction (the Architect's design note): look up the department from the ontology and the rank from live trust where the loaders read them (as `cognitive_agent.py:2919` and `:3537` do), never store either on the agent; the slice also covers the Yeoman's class attribute. Behaviour change for every crew member; needs its own live check.
- **F2 (S3):** `get_descriptions` (callers `acm.py:537`, `proactive.py:2753`, `standing_orders.py:529`), `get_eligible_triggers` (`cognitive_agent.py:6555`) and the SkillBridge profile: `self._admit_for_agent(<own filter>, agent_id)` then the method's own rule, the same shape as here. Touches none of S2's methods or call sites.
- **F3:** `/skill loaded` shows department/rank defaults, not the agent's switches (out of scope by decision).
- **F4:** S1's helper adds grants in set order; sort them if determinism of the concatenated instructions matters (one token, would edit S1's helper).

## Revision (2026-12-14, build time, by the orchestrator: corrections, no design change)

- Section 11's absence record said "dataclass fields only"; its own last grep also finds `yeoman.py:135` (`department = "Bridge"` on `YeomanAgent`). The record, section 1 and F1 now say so: the Yeoman's department filter is on, and `rank` is set nowhere.
- F1 is no longer "for the orchestrator to file": the Architect decided on 2026-12-14 that it is a later slice of #2150 (comment 7690625440).
- The focused command runs `python -m pytest`, the interpreter of the repository's other focused commands, not `pytest.exe`.
- Section 6 was not edited: the oracle applies it to the scratch base as 12 edits and one new file (this line said 13: a miscount; see Revision 3).

## Revision 2 (2026-12-14, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-14 on scratch checkouts (base: slice 1 applied on a tree whose `src/` tree, BF-1061 test file and docs file are byte for byte those of the head of pull request #2155, `62628427`), one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked.

1. **The oracle, as laid.** `src/probos/cognitive/cognitive_agent.py` +8 -3; `src/probos/cognitive/skill_catalog.py` +79 -20; `docs/development/capability-affordance-layer.md` +10 -2; `tests/test_ad626_skill_activation.py` +2; `tests/test_cognitive_skill_596b.py` +2 -1; the new test file 409 lines.
2. **Lint and architecture.** ruff and pyflakes report the same counts at the parent and at the head on every changed Python file (`cognitive_agent.py` 139 and 19, `skill_catalog.py` 6 and 0, `tests/test_ad626_skill_activation.py` 3 and 1, `tests/test_cognitive_skill_596b.py` 15 and 12) and 0 and 0 on the new test file; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first, run.** The new file, with the two edited helper files, against the parent's `src/`: 15 failed and 1 passed of 16; the one that passes is T-N1, as the table expects.
4. **The mutation campaign, run** on a scratch checkout holding the emit, with the new file, `tests/test_ad626_skill_activation.py` and `tests/test_ad643a_intent_routing.py` for each mutant (control: 112 passed). M1-M16 are all killed. For M1-M13, M15 and M16 every named kill test fails. **M14** (`_triggered_by` ignoring `entry.triggers`) is killed by 11 tests, among them two of the three the table names (`test_matches_single_trigger` and T-T1); the third, `test_no_match_returns_empty`, passes under M14. The table's entry for M14 is corrected here: killers `test_matches_single_trigger`, T-T1 and nine others.
5. **The focused command (section 5)**, at `-n 0`: **407 passed, 52 warnings in 33 s** (its 16 test files).
6. **Text.** The PROGRESS entry's sentence "live agents carry no department or rank attribute" is corrected to what sections 1 and 11 state: no code sets a rank on a live agent and only the Yeoman has a department.
7. **Form.** The two tracker entries of section 14 are laid as plain fenced blocks after the lines `PROGRESS.md entry:` and `DECISIONS.md entry:`, the form the tracker tooling reads; apart from item 6 their words are unchanged.

**Unchanged:** D1-D8, every `src/` and docs block, the test file, the mutation table apart from M14's killers, and the acceptance criteria apart from the numbers above.

## Revision 3 (2026-12-14, after review rounds 1 to 3 by the Diff Reviewer (gpt-6.1-sol), by the orchestrator: four wording corrections; no design change, no `src` change)

1. **The Yeoman, in the docs paragraph and the test docstring.** Section 6's third block said "Live agents carry no `department` or `rank` attribute", and the new test file's docstring said no `src` code sets them on a live agent. Both are wrong for the Yeoman, whose class attribute `department = "Bridge"` (`yeoman.py:135`) the two loaders read: the reviewer ran an initialized Yeoman and it loaded no outside-department skill before a grant and the granted skill after it. Both texts now say that no code sets a `rank` on a live agent and only the Yeoman has a `department`, and the docs paragraph adds that the Yeoman filters by its department, so a grant outside it adds a skill there. The docs hunk is now +12 -2 (Revision 2 item 1 said +10 -2) and the new test file is 410 lines (it said 409). The rest of the paragraph, including the two lines slice 3 anchors on, is unchanged.
2. **A forbidden word in the DECISIONS entry.** The "Rejected" bullet named the refusal of every skill on a failed read with a hyphenated term that contains a word the repository's public-text rule forbids; it now says "refusing every skill on a read failure". The meaning is unchanged.
3. **A miscount.** The first Revision said the oracle applies section 6 as "13 edits and one new file"; it is 12 edits and one new file (the reviewer's scratch run applied every SEARCH exactly once and reproduced the six emitted files; slice 2's first commit message says 12).
4. **The same exception in the conclusions about a skill switched On (review round 2).** The PROGRESS entry said "A skill switched On shows no change on these paths today", the commit bodies said that a grant adds nothing on the augmentation and trigger paths, or that a skill switched On shows no change, and section 14's "does not prove" line said live turns do not reach these paths with a department: each held for every crew member but the Yeoman. The reviewer ran an initialized Yeoman and an engineering agent through `_load_augmentation_skills` and the routed trigger chain: the Yeoman received the outside-department skill only after a grant on both paths, the engineering agent received it before and after. The PROGRESS entry, the commit bodies, section 14 and the section 12 log probe now carry the exception; slice 4's replacement of that PROGRESS sentence searches for the new text. Review round 3 found the same gap in D8's description of F1 (the Architect's sweep at the round-three brake found no other instance in this slice); D8 now says "the Yeoman's department excepted". No code, test or docs change.

**Unchanged:** D1-D8, every `src/` block, the test functions, the mutation table, the acceptance criteria, and every number other than the two named in item 1.
