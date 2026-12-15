# BF-1069: one standing read for the skill defaults, the proactive context's dead skill block, onboarding's once-per-wire limit, and the Captain's switch in `/skill loaded` (#2143, J2, I1, J8, J6)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Owning issue:** #2143 (OPEN), items **J2** (P4), **I1** (P4), **J8** (P3), **J6** (P4). Wave 2, slice A of three under one gate (the Architect's read-only consult, #2143 comment 7719038986: design holds).
**Number:** BF-1069, allocated in #2143 comment 7721096983 (that enumeration: highest BF-1068 from issue titles; next free BF-1072). `prompts/bf-1069*` and `tests/test_bf1069*` did not exist before this file (section 11, A9).
**Base read:** `d0cd7e786` (main `20005080a7e6` plus wave 1: BF-1065, BF-1066, BF-1067). The oracle re-applies section 6 to the merge commit of wave 1. Wave 1 touches `routers/agents.py` only at `:1804-1812` and `:1858-1865` (two comments); this slice's blocks there are at `:1221-1242` and `:1283-1285`. The siblings BF-1070 (`acm.py`, `skill_framework.py`, `routers/crew.py`) and BF-1071 (`predictive_branching/executor.py`) touch none of this slice's files.
**Status:** ready to build. **Estimated tests:** 8 new functions, 10 collected cases, in `tests/test_bf1069_standing_read_and_skill_loaded.py`; 3 existing tests updated (two in `tests/test_cognitive_skill_596b.py`, one in `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py`), each with its reason inline.
**Files changed:** `src/probos/agent_onboarding.py`, `src/probos/routers/agents.py`, `src/probos/proactive.py`, `src/probos/experience/commands/commands_skill.py`, `src/probos/cognitive/skill_catalog.py` (a docstring), the two test files above, the new test file. Nothing persisted changes.

## 1. Problem

- **J2.** Three places made their own department-and-rank read for an agent's skill defaults, the two reads `skill_catalog.read_skill_standing` (`skill_catalog.py:255-295`) makes: the Personnel capability route's helper `_rank_dept_for_agent` (`routers/agents.py:1221-1239`, called once at `:1284`), the proactive context (`proactive.py:2740-2752`) and onboarding (`agent_onboarding.py:224-234`).
- **I1.** The proactive copy feeds a block that unpacks two names (`proactive.py:2758-2762`: `for name, desc in skill_descs`) from `get_descriptions`, which returns `(name, description, skill_id)` (`skill_catalog.py:560`). A non-empty list raises `ValueError`, swallowed at debug (`:2763-2764`); the empty list sets nothing. So with a real catalog `context["cognitive_skills"]` is never set, and nothing reads it (section 11, A1). The prompt already gets the agent's skill list from `compose_instructions` (`standing_orders.py:530-555`, with `agent_id`).
- **J8.** Onboarding adds the intents of the agent's effective skills to its intent-bus subscription once per wire (`agent_onboarding.py:219-247`); a promotion or a Captain switch reaches the subscription only at the next wire. No event names a rank change (A3). The step runs only once a catalog is set, which startup does in finalize (`startup/finalize.py:6204-6210`; its comment: agents are created in Phase 2, the catalog in Phase 7).
- **J6.** `/skill loaded` reads the live department and rank (`commands_skill.py:78-84`) but calls `find_augmentation_skills` without `agent_id` (`:86-88`), while the loader passes it (`cognitive_agent.py:8685-8687`, in `_load_augmentation_skills`). The Captain's per-agent switch is not shown.

## 2. Solution

- J2: onboarding calls `read_skill_standing` with the two services it holds; the route calls `read_runtime_skill_standing` and the helper `_rank_dept_for_agent` is deleted (one caller, no test: A2).
- I1: delete the proactive block; a three-line comment says why, so it is not rebuilt.
- J8: a docstring paragraph on `wire_agent` and a pointer in the inline comment state the limit (and that it applies to the Captain's switch too).
- J6: pass `agent_id=agent_id`.
- The standing read's own docstring names its callers again.

Rejected: unpacking three names and giving the proactive key a reader (the prompt would carry the list twice: the consult's I1 choice); re-subscribing on a rank change (needs an event that does not exist, and changes nothing on the tracked skills: A4); keeping `_rank_dept_for_agent` as a wrapper (a second name for one call).

## 3. Decisions

- **D1 (consult, not reopened).** The four design choices of comment 7719038986.
- **D2: the route's call.** `read_runtime_skill_standing(runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id)`, the form `commands_skill.py:82-84` already uses. The `getattr` default keeps the old degrade for an agent object without `agent_type` (the old helper read it inside its `try`). The trust key moves from `agent.id` to the path's `agent_id`: equal wherever the registry is keyed by id (`substrate/registry.py:31` stores `self._agents[agent.id]`, `:58-59` reads by the key), and it is the key the route's grant reads already use (`:1290`, `:1294`).
- **D3: the error paths, corrected from the consult.** Derived from `read_skill_standing` (`skill_catalog.py:276-295`) against the deleted code:
  - (a) **A malformed half.** A department that is not a non-empty `str`, or a score whose type is not exactly `int` or `float`, now reads as `None`, meaning no filter on that half, at both sites. For the score this changes only types that compare with a float: `bool`, `Decimal`, NumPy floats now give no rank filter where the old code computed a rank; a `str` or `MagicMock` score already gave `None` (the comparison in `Rank.from_trust`, `crew_profile.py:46-51`, raised inside the old `try`). For the department, the old code passed any non-`None` answer through as a filter that matched only `*` skills. No real service answers either way: `get_agent_department` returns `str | None` (`ontology/departments.py:65-73`) and `TrustNetwork.get_score` a float (`consensus/trust.py:1017-1022`, `:97-99`).
  - (b) **A department read that raises, in onboarding.** The skill step no longer raises. The consult's sentence "becomes non-fatal" holds for that step only: `wire_agent` reads the department again, unguarded, for its `agent_wired` log (`agent_onboarding.py:493-495`), so an ontology that keeps raising still fails the wire, now after the subscription (`:242`), the trust initialization (`:261-270`) and the two events (`:273`, `:282`) instead of before them. With the real service a raising read means `_dept` is `None` (before `initialize()`: `ontology/service.py:57`, `:159-160`), and then the crew check at `:294` raises first (`get_crew_agent_types`, same `_dept`, `crew_utils.py:74-75`). Reach: onboarding gets its ontology in finalize (`finalize.py:6148`), after the communication phase initialized it (`startup/communication.py:845-848`); a wire with an uninitialized ontology was not found in the startup order read here. The remaining unguarded read is follow-up F1, not this slice.
- **D4: I1's runtime effect.** With a real catalog: none on the context (the key was never set). Two things stop: one `get_descriptions` call per proactive gather (with its grant-store read, `skill_catalog.py:508-519`) and, for an agent holding a skill, the debug line `AD-596b: Cognitive skill context failed for <id>`. With a `MagicMock` catalog (test runtimes), the old block set `context["cognitive_skills"] = []` (a truthy mock that iterates empty); nothing reads that key (A1).
- **D5: J8 is text.** No code re-subscribes. The docstring also states that a Captain switch reaches the subscription at the next wire.
- **D6: J6.** `agent_id=agent_id`: the id the command already holds, the one the standing read takes on the line above, and the registry key (D2).

## 4. Consumers

Changed symbols: `AgentOnboardingService.wire_agent` (skill step and docstring), `_rank_dept_for_agent` (deleted), `get_agent_capabilities` (its skill read), `ProactiveCognitiveLoop._gather_context` (section 7 deleted), `_skill_loaded`, the `read_skill_standing` docstring. Every file below is in the focused command.

| Test file | Exercises | Why it is listed |
|---|---|---|
| `tests/test_bf1069_standing_read_and_skill_loaded.py` | all of it | new |
| `tests/test_cognitive_skill_596b.py` | `_gather_context` with a two-tuple catalog mock (`:187-205`, pins I1) and a department-and-rank assertion (`:219-237`); `wire_agent` on the `__new__` stand-in with a `MagicMock` ontology (`"engineering"`) and trust (`0.5`) (`:441-630`) | consult-named; two tests updated (section 6); the wiring tests read the same values through the new call |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` | asserts `_gather_context` calls `get_descriptions` with `agent_id` (`:268-281`) | consult-named; updated (section 6) |
| `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py` | `/skill loaded` over `_CommandRuntime` with a raising property (`:135-167`, `:485-509`): real catalog with a grant store, no rows for `sci-1`, so `agent_id` changes nothing there; `read_runtime_skill_standing` (`:443-464`) | consult-named |
| `tests/test_bf1062_s2_skill_paths_agent_overlay.py` | the rig, `_switch`, `_Ontology`, `_Trust` imported by s4 and the new file | added: import consumer of the rig |
| `tests/test_skill_loaded_command.py` | `/skill loaded` over the shipped catalog with no grant store (`:20-36`): `_admit_for_agent` returns its input | consult-named |
| `tests/test_ad983b_capability_enablement.py` | GET capabilities with `ontology = trust_network = None` (`:230-231`): `(None, None)` before and after | consult-named |
| `tests/test_bf1061_capability_switch_effect.py` | GET capabilities (`:409-474`), same `None` services (`:143-144`) | consult-named |
| `tests/test_ad1006_capability_serves.py` | calls `get_agent_capabilities` directly on a `SimpleNamespace` runtime with no catalog and agents without `agent_type` (`:47-50`, `:54-60`): the skill block is skipped | added: direct caller of the changed route |
| `tests/test_ad1000a_capability_provenance.py` | imports `_mesh_intents`, `_tool_origin` from the router (`:15`) | consult-named; module import only |
| `tests/test_onboarding.py` | the real constructor (`:81-98`); catalog unset, so the skill step is skipped | consult-named |
| `tests/test_ad423c_onboarding.py` | `wire_agent`'s ToolContext path; no catalog | consult-named |
| `tests/test_ad490_agent_wiring_security_logs.py` | `wire_agent` with a `MagicMock` ontology (`:99`); no catalog | added: a driver of the changed method |
| `tests/test_proactive.py` | 13 `_gather_context` drivers on mock runtimes (base set `cognitive_skills: []` where the catalog was a mock, D4) | added: the main driver of the changed method |
| `tests/test_bf156_dm_delivery.py`, `tests/test_bf163_dm_send_flood.py`, `tests/test_bf164_stale_unread_dm.py`, `tests/test_bf257_dm_receive_rate_limiter.py`, `tests/test_ad590_composite_score_floor.py`, `tests/test_ad591_quality_aware_budget.py`, `tests/test_ad631_skill_effectiveness.py` | read `proactive.py`'s text (`read_text()` / `getsource`) | consult-named raw scans; none asserts a string of the deleted block (A5) |

Checked and not listed: `test_ad626_skill_activation.py`, `test_ad634_notebook_quality.py`, `test_ad728d_self_image_awareness_skill.py` call the catalog's `find_augmentation_skills` directly (unchanged). `test_ad596d_external_skill_import.py` and `test_ad596e_skill_validation.py` run other `/skill` verbs. `test_ad635f_clinical_proactive_context.py:48`, `test_ad630_leadership_feedback.py:475`, `test_ad1260_wellness_domain.py:166`, `test_ad1258_self_knowledge.py:1117`, `test_bf925_silent_guards.py:279` set `cognitive_skill_catalog = None`, so the deleted block never ran there. No test asserts the full key set of a `_gather_context` result with a mock catalog (A6). `tests/fixtures/ad1343_seam_registry.py` keys `proactive.py` and `routers/agents.py` by function name, not line. Test comments that name `proactive.py` lines after `:2739` go stale by 24 lines (`test_ad1229_message_receipts.py:234`, `test_bf1020_s2_whole_post_lookup.py:607`): comments only, F5.

## 5. Tests

New file `tests/test_bf1069_standing_read_and_skill_loaded.py`. Rig: AD-983b's `_api_runtime` (a real DB-less `SkillGrantStore` and a real `CognitiveSkillCatalog`, `test_ad983b_capability_enablement.py:193-236`) over three added skills: `cmd-skill` (discovery, `*`, commander, `do_command`), `sci-aug` (augmentation, science, ensign, `proactive_think`), `eng-aug` (augmentation, engineering, ensign, `proactive_think`); the rig itself adds `science-skill` (science, ensign, `do_science`) and `eng-skill` (engineering, ensign, `do_engineering`), both discovery. The agent is `sci-1`, type `scientist`, department science; ensign = 0.3, commander = 0.75.

| Test | Premise (read in the code it drives) | Base | Head |
|---|---|---|---|
| **T1** `test_onboarding_subscribes_the_skill_intents_of_the_live_standing` | `wire_agent` on AD-596b's stand-in service (`test_cognitive_skill_596b.py:446-483`) with the real catalog; the subscription is `intent_names` of the `MagicMock` intent bus (`agent_onboarding.py:242-247`). Ensign, then a promotion and a second wire (J8: the next wire picks it up). | green | green: `[do_science, proactive_think]`, then `[do_command, do_science, proactive_think]`. Guard for D2's keys (M2, M3) |
| **T2** `test_onboarding_completes_when_the_department_read_raises_once` | Stand-in ontology whose first department read raises, later reads answer (a transient fault; with this service the only other read in the wire is `:495`, because identity registry and tool registry are `None`). | **red**: `RuntimeError: ontology down` out of `wire_agent` (`:227` has no guard) | green: `[do_engineering, do_science, proactive_think]` (no department filter, ensign) |
| **T3** `test_onboarding_reads_a_malformed_half_as_no_filter[department_not_text, score_not_int_or_float]` | Stand-in answers `["science"]` (department) or `Decimal("0.3")` (score); no real service answers these (D3 (a)). | **2 red**: `assert [] == ['do_engineering', 'do_science', 'proactive_think']` (the list filter keeps only `*` skills; `cmd-skill` is above ensign); `assert ['do_science', 'proactive_think'] == ['do_command', 'do_science', 'proactive_think']` (`Rank.from_trust(Decimal)` gives ensign) | green |
| **T4** `test_the_panel_lists_the_live_department_and_rank_defaults` | `GET /api/agent/sci-1/capabilities` with stand-in ontology and trust set on the rig's runtime; granted skill ids. Ensign, then the score moves to commander. | green | green: `[sci-aug, science-skill]`, then `[cmd-skill, sci-aug, science-skill]`. Guard (M5, M6, M10) |
| **T5** `test_the_panel_reads_a_malformed_half_as_no_filter[department_not_text, score_not_int_or_float]` | As T3, through the route. | **2 red**: `assert [] == ['eng-aug', 'eng-skill', 'sci-aug', 'science-skill']`; `assert ['sci-aug', 'science-skill'] == ['cmd-skill', 'sci-aug', 'science-skill']` | green |
| **T6** `test_the_proactive_context_reads_no_skill_list` | AD-596b's loop stand-in (`test_cognitive_skill_596b.py:149-185`) with a catalog mock returning the real three-tuple shape. | **red**: `AssertionError: Expected 'get_descriptions' to not have been called. Called 1 times.` (the key assert passes at the base: I1) | green |
| **T7** `test_skill_loaded_applies_the_captains_switch` | Through the real route, `eng-aug` On and `sci-aug` Off for `sci-1`; `/skill loaded <id> proactive_think` over a runtime holding the real catalog, a registry with `sci-1` and `sci-2`, and the stand-in services. `sci-2` has no rows. | **red**: `assert 'eng-aug' in out` fails (the base lists the defaults: `sci-aug`) | green: `sci-1` lists `eng-aug`, not `sci-aug`; `sci-2` lists `sci-aug`, not `eng-aug` |
| **T8** `test_skill_loaded_says_none_when_the_switch_removes_every_match` | `sci-aug` Off for `sci-1` (its only augmentation match). | **red**: `assert 'no augmentation matches' in out` fails (the base prints the `sci-aug` table) | green |

**Red-first** (the new file on the base `src`): **8 red** (T2, T3 x2, T5 x2, T6, T7, T8), **2 green** (T1, T4). The three updated existing tests are red on the base too (`assert_not_called`), green on the head.

**Why each red is red for the right reason.** T2: the only difference is whether the skill step's department read is guarded. T3 and T5: the stand-in answers one malformed half and a valid other half, so the list differs only by that half's filter. T6: the key assert passes on both sides; only the read differs. T7 and T8: the defaults (department science, ensign) are the same on both sides; only the rows applied differ.

### What the tests prove and do not prove

Proves: onboarding and the route filter by the same standing read, ensign and commander (T1, T4); each malformed half reads as no filter at both sites (T3, T5); a department read that raises in the skill step no longer stops the wire there (T2); the proactive context makes no skill read (T6); `/skill loaded` applies the switch per agent, including the empty result (T7, T8).

Does not prove: a wire whose ontology keeps raising (it still fails at `:495`, D3 (b), F1); re-subscription after a promotion without a re-wire (there is none, J8); the live vessel's subscriptions (not read); which crew are wired before finalize sets the catalog (F2).

## 6. Implementation

Each SEARCH occurs exactly once in its base file. Files are `i/lf w/crlf` (`git ls-files --eol`); keep LF.

### Section 1: `src/probos/agent_onboarding.py`

**P-ONB-1** (`:183-185`, `wire_agent` docstring, J8)

```
<<<<<<< SEARCH
    async def wire_agent(self, agent: Any) -> None:
        """Connect an agent to the mesh infrastructure."""
        # BF-1053 (#2116 N2): AgentSpawner.recycle marks the instance it builds (BaseAgent.is_replacement). The mark
=======
    async def wire_agent(self, agent: Any) -> None:
        """Connect an agent to the mesh infrastructure.

        BF-1069 (#2143 J8), a known limit: the intent-bus subscription adds the
        intents of the cognitive skills the agent holds when it is wired
        (``effective_entries_for_agent`` over the standing read, department and
        live rank, then the Captain's per-agent switch). It is computed once per
        wire, so a later promotion or a later Captain switch reaches the
        subscription only when the agent is wired again. Nothing re-subscribes:
        ``EventType`` has ``TRUST_UPDATE`` and no rank event. The step runs only
        once a catalog is set (``set_cognitive_skill_catalog``; startup sets it in
        finalize).
        """
        # BF-1053 (#2116 N2): AgentSpawner.recycle marks the instance it builds (BaseAgent.is_replacement). The mark
>>>>>>> REPLACE
```

**P-ONB-2** (`:223-235`, the skill step, J2)

```
<<<<<<< SEARCH
            # AD-596b: Add intents from cognitive skills available to this agent
            if self._cognitive_skill_catalog:
                _dept = None
                if self._ontology:
                    _dept = self._ontology.get_agent_department(agent.agent_type)
                _rank_str = None
                try:
                    _trust = self._trust_network.get_score(agent.id)
                    from probos.crew_profile import Rank
                    _rank_str = Rank.from_trust(_trust).value
                except Exception:
                    pass
                for entry in self._cognitive_skill_catalog.effective_entries_for_agent(
=======
            # AD-596b: Add intents from cognitive skills available to this agent
            if self._cognitive_skill_catalog:
                # BF-1069 (#2143 J2): the shared standing read: department from the
                # ontology, rank from live trust. Each half degrades on its own to
                # None, meaning no filter on that half, so a read that raises no
                # longer stops the wire at this step. Read once per wire (J8: the
                # docstring above).
                from probos.cognitive.skill_catalog import read_skill_standing

                _dept, _rank_str = read_skill_standing(
                    ontology=self._ontology,
                    trust_network=self._trust_network,
                    agent_type=agent.agent_type,
                    agent_id=agent.id,
                )
                for entry in self._cognitive_skill_catalog.effective_entries_for_agent(
>>>>>>> REPLACE
```

### Section 2: `src/probos/routers/agents.py`

**P-AGT-1** (`:1218-1242`, delete `_rank_dept_for_agent`)

```
<<<<<<< SEARCH
    return "built_in"


def _rank_dept_for_agent(runtime: Any, agent: Any) -> tuple[str | None, str | None]:
    """Resolve (department, rank) for an agent the way onboarding does, for the
    dept/rank skill defaults. Tier-2: returns (None, None) on any failure."""
    dept: str | None = None
    rank: str | None = None
    try:
        ontology = getattr(runtime, "ontology", None)
        if ontology is not None:
            dept = ontology.get_agent_department(agent.agent_type)
    except Exception:
        logger.debug("AD-983b: department resolve failed for %s", agent.id, exc_info=True)
    try:
        trust_net = getattr(runtime, "trust_network", None)
        if trust_net is not None:
            from probos.crew_profile import Rank
            rank = Rank.from_trust(trust_net.get_score(agent.id)).value
    except Exception:
        logger.debug("AD-983b: rank resolve failed for %s", agent.id, exc_info=True)
    return dept, rank


@router.get("/{agent_id}/capabilities")
=======
    return "built_in"


@router.get("/{agent_id}/capabilities")
>>>>>>> REPLACE
```

**P-AGT-2** (`:1283-1285`, the route's skill read)

```
<<<<<<< SEARCH
    if catalog is not None:
        dept, rank = _rank_dept_for_agent(runtime, agent)
        # Explicit grants/restrictions for source tagging.
=======
    if catalog is not None:
        # BF-1069 (#2143 J2): the shared standing read the skill loaders make
        # (department from the ontology, rank from live trust), each half
        # degrading on its own to None, meaning no filter on that half.
        from probos.cognitive.skill_catalog import read_runtime_skill_standing

        dept, rank = read_runtime_skill_standing(
            runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id,
        )
        # Explicit grants/restrictions for source tagging.
>>>>>>> REPLACE
```

### Section 3: `src/probos/proactive.py`

**P-PRO-1** (`:2737-2766`, delete section 7 of `_gather_context`, I1). The SEARCH line 3 holds an em dash (U+2014), as in the file.

```
<<<<<<< SEARCH
                context["conn_authority"] = night_ctx

        # 7. Cognitive skill catalog (AD-596b) — available skills for this agent
        if hasattr(rt, 'cognitive_skill_catalog') and rt.cognitive_skill_catalog:
            try:
                _dept = None
                if hasattr(rt, 'ontology') and rt.ontology:
                    _dept = rt.ontology.get_agent_department(agent.agent_type)
                _rank_str = None
                if hasattr(rt, 'trust_network') and rt.trust_network:
                    try:
                        from probos.crew_profile import Rank
                        _trust = rt.trust_network.get_score(agent.id)
                        _rank_str = Rank.from_trust(_trust).value
                    except Exception:
                        pass
                skill_descs = rt.cognitive_skill_catalog.get_descriptions(
                    department=_dept,
                    agent_rank=_rank_str,
                    agent_id=agent.id,  # BF-1062: the Captain's per-agent skill switch
                )
                if skill_descs:
                    context["cognitive_skills"] = [
                        {"name": name, "description": desc}
                        for name, desc in skill_descs
                    ]
            except Exception:
                logger.debug("AD-596b: Cognitive skill context failed for %s", agent.id, exc_info=True)

        return context
=======
                context["conn_authority"] = night_ctx

        # BF-1069 (#2143 I1): no skill list here. The block that stood here unpacked
        # two names from get_descriptions, which returns three, so it never set its
        # key; the prompt's skill list comes from compose_instructions (standing_orders).
        return context
>>>>>>> REPLACE
```

### Section 4: `src/probos/experience/commands/commands_skill.py`

**P-CMD-1** (`:82-88`, J6)

```
<<<<<<< SEARCH
    department, rank_val = read_runtime_skill_standing(
        runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id,
    )

    entries = catalog.find_augmentation_skills(
        intent, department=department, agent_rank=rank_val,
    )
=======
    department, rank_val = read_runtime_skill_standing(
        runtime, agent_type=getattr(agent, "agent_type", ""), agent_id=agent_id,
    )

    # BF-1069 (#2143 J6): with the agent id, as the loader passes it
    # (CognitiveAgent._load_augmentation_skills), so the list applies the
    # Captain's per-agent skill switch too: a skill switched On is listed if it
    # augments the intent, and one switched Off is not.
    entries = catalog.find_augmentation_skills(
        intent, department=department, agent_rank=rank_val, agent_id=agent_id,
    )
>>>>>>> REPLACE
```

### Section 5: `src/probos/cognitive/skill_catalog.py` (docstring only)

**P-CAT-1** (`:264-268`)

```
<<<<<<< SEARCH
    Department: ``ontology.get_agent_department(agent_type)``. Rank: the live rank,
    ``Rank.from_trust(trust_network.get_score(agent_id)).value`` (BF-263). These are
    the reads the Personnel capability panel, the proactive context and onboarding
    already make. Read on every call and never stored, so a promotion counts from the
    next call.
=======
    Department: ``ontology.get_agent_department(agent_type)``. Rank: the live rank,
    ``Rank.from_trust(trust_network.get_score(agent_id)).value`` (BF-263). The skill
    loaders, ``/skill loaded`` and the Personnel capability panel read through
    ``read_runtime_skill_standing``, onboarding through this function (BF-1069).
    Read on every call and never stored, so a promotion counts from the next call;
    onboarding reads once per wire (``AgentOnboardingService.wire_agent``).
>>>>>>> REPLACE
```

### Section 6: `tests/test_cognitive_skill_596b.py` (two tests updated, reason inline)

**P-T596-1** (`:146-149`, class docstring)

```
<<<<<<< SEARCH
class TestGatherContextSkills:
    """Cognitive skill descriptions in proactive _gather_context()."""

    def _make_loop_and_rt(self, catalog=None):
=======
class TestGatherContextSkills:
    """Proactive _gather_context() and the skill catalog (BF-1069: it reads no skill list)."""

    def _make_loop_and_rt(self, catalog=None):
>>>>>>> REPLACE
```

**P-T596-2** (`:187-205`)

```
<<<<<<< SEARCH
    def test_gather_context_includes_cognitive_skills(self):
        """Context dict has cognitive_skills key when catalog exists."""
        catalog = _make_catalog_mock(
            descriptions=[("my-skill", "Does things")]
        )
        loop, rt = self._make_loop_and_rt(catalog=catalog)
        rt.ontology.get_agent_department.return_value = "engineering"
        rt.trust_network.get_score.return_value = 0.5

        agent = MagicMock()
        agent.id = "test-agent"
        agent.agent_type = "builder"

        context = asyncio.run(loop._gather_context(agent, 0.5))

        assert "cognitive_skills" in context
        assert context["cognitive_skills"] == [
            {"name": "my-skill", "description": "Does things"}
        ]
=======
    def test_gather_context_has_no_cognitive_skills_key(self):
        """BF-1069 (#2143 I1): ``_gather_context`` reads no skill list.

        This test pinned a ``cognitive_skills`` key built from two-tuples, a shape
        ``get_descriptions`` does not return: it returns ``(name, description,
        skill_id)``, on which the deleted block raised ``ValueError`` and set
        nothing. The prompt's skill list comes from ``compose_instructions``.
        """
        catalog = _make_catalog_mock(
            descriptions=[("my-skill", "Does things", "my_skill")]
        )
        loop, rt = self._make_loop_and_rt(catalog=catalog)
        rt.ontology.get_agent_department.return_value = "engineering"
        rt.trust_network.get_score.return_value = 0.5

        agent = MagicMock()
        agent.id = "test-agent"
        agent.agent_type = "builder"

        context = asyncio.run(loop._gather_context(agent, 0.5))

        assert "cognitive_skills" not in context
        catalog.get_descriptions.assert_not_called()
>>>>>>> REPLACE
```

**P-T596-3** (`:219-237`)

```
<<<<<<< SEARCH
    def test_gather_context_filters_by_department_and_rank(self):
        """Department and rank are passed to get_descriptions."""
        catalog = _make_catalog_mock(descriptions=[])
        loop, rt = self._make_loop_and_rt(catalog=catalog)
        rt.ontology.get_agent_department.return_value = "engineering"
        rt.trust_network.get_score.return_value = 0.7

        agent = MagicMock()
        agent.id = "test-agent"
        agent.agent_type = "builder"

        asyncio.run(loop._gather_context(agent, 0.7))

        # Verify department and rank were passed
        call_args = catalog.get_descriptions.call_args
        assert call_args is not None
        assert call_args.kwargs.get("department") == "engineering"
        # Rank is resolved from trust score via Rank.from_trust()
        assert call_args.kwargs.get("agent_rank") is not None
=======
    def test_gather_context_makes_no_skill_read(self):
        """BF-1069 (#2143 I1): no skill read, so no department or rank is passed.

        This test asserted the department and rank of the ``get_descriptions``
        call; the block that made it never delivered its result and is deleted.
        """
        catalog = _make_catalog_mock(descriptions=[])
        loop, rt = self._make_loop_and_rt(catalog=catalog)
        rt.ontology.get_agent_department.return_value = "engineering"
        rt.trust_network.get_score.return_value = 0.7

        agent = MagicMock()
        agent.id = "test-agent"
        agent.agent_type = "builder"

        asyncio.run(loop._gather_context(agent, 0.7))

        catalog.get_descriptions.assert_not_called()
>>>>>>> REPLACE
```

### Section 7: `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` (one test updated, reason inline)

**P-TS3-1** (`:13-17`, module docstring)

```
<<<<<<< SEARCH
- Service Record: the real ``AgentCapitalService.get_consolidated_profile`` over
  AD-885's lens runtime;
- proactive context: the call argument only (the block's output is discarded
  today: the contract's F2);
- ANALYZE trigger list: the real ``_execute_chain_with_intent_routing`` on slice
=======
- Service Record: the real ``AgentCapitalService.get_consolidated_profile`` over
  AD-885's lens runtime;
- proactive context: no skill read since BF-1069 (#2143 I1) deleted the block
  whose output was discarded (the contract's F2);
- ANALYZE trigger list: the real ``_execute_chain_with_intent_routing`` on slice
>>>>>>> REPLACE
```

**P-TS3-2** (`:268-281`)

```
<<<<<<< SEARCH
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
=======
def test_the_proactive_context_reads_no_skill_list() -> None:
    # BF-1069 (#2143 I1): this test asserted the agent id of the block's
    # get_descriptions call. That block never delivered its result (F2) and is
    # deleted, so the context makes no skill read at all.
    catalog = ad596b._make_catalog_mock(descriptions=[])
    loop, rt = ad596b.TestGatherContextSkills()._make_loop_and_rt(catalog=catalog)
    rt.ontology.get_agent_department.return_value = "science"
    rt.trust_network.get_score.return_value = 0.5
    agent = MagicMock()
    agent.id = "sci-1"
    agent.agent_type = _AGENT_TYPE

    asyncio.run(loop._gather_context(agent, 0.5))

    catalog.get_descriptions.assert_not_called()
>>>>>>> REPLACE
```

### Section 8: `tests/test_bf1069_standing_read_and_skill_loaded.py` (new file, full) (P-NEW-1)

```python
"""BF-1069 (#2143 J2, I1, J8, J6): one standing read for the skill defaults, the
proactive context's dead skill block, onboarding's once-per-wire limit, and the
Captain's switch in ``/skill loaded``.

Rig: AD-983b's runtime (``_api_runtime``: a real DB-less ``SkillGrantStore`` and a
real ``CognitiveSkillCatalog`` over ``SKILL.md`` files written here) with the skills
of ``_SKILLS`` added. The Captain's switch goes through the real route. Readers
driven:

- onboarding (J2, J8): ``AgentOnboardingService.wire_agent`` on AD-596b's stand-in
  service (``__new__`` plus the attributes the wire reads); its intent bus is a
  ``MagicMock``, and the test reads the ``intent_names`` it was subscribed with;
- the Personnel capability panel (J2): ``GET /api/agent/{id}/capabilities``;
- the proactive context (I1): ``ProactiveCognitiveLoop._gather_context`` on
  AD-596b's loop stand-in;
- ``/skill loaded`` (J6): ``cmd_skill`` over a runtime holding the real catalog.

The ontology and trust network are stand-ins throughout; T2, T3 and T5 make them
answer what no real service answers (a read that raises once, a department that is
not text, a score that is not an int or float), and say so.
"""

from __future__ import annotations

import asyncio
import io
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from rich.console import Console

from probos.experience.commands.commands_skill import cmd_skill
from probos.types import HandlerLatencyClass
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s4_department_and_rank_for_the_skill_loaders as s4
from tests import test_cognitive_skill_596b as ad596b
from tests.test_ad983b_capability_enablement import _api_runtime

_AGENT_TYPE = "scientist"  # the agent type of _api_runtime's sci-1
_DEPARTMENTS = {_AGENT_TYPE: "science"}
_ENSIGN = 0.3  # below TRUST_LIEUTENANT (0.5)
_COMMANDER = 0.75  # TRUST_COMMANDER (0.7) <= score < TRUST_SENIOR (0.85)

# name, activation, department, min rank, intents, triggers. _api_runtime adds
# science-skill (science, ensign, do_science) and eng-skill (engineering, ensign,
# do_engineering), both discovery.
_SKILLS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("cmd-skill", "discovery", "*", "commander", "do_command", ""),
    ("sci-aug", "augmentation", "science", "ensign", "proactive_think", ""),
    ("eng-aug", "augmentation", "engineering", "ensign", "proactive_think", ""),
)

# Malformed answers (D3 (a)): a department that is not text, a score whose type is
# neither int nor float. The other half answers validly (science, an ensign).
_MALFORMED = pytest.mark.parametrize(
    ("department", "score", "panel", "intents"),
    [
        (
            ["science"], _ENSIGN,
            ["eng-aug", "eng-skill", "sci-aug", "science-skill"],
            ["do_engineering", "do_science", "proactive_think"],
        ),
        (
            "science", Decimal("0.3"),
            ["cmd-skill", "sci-aug", "science-skill"],
            ["do_command", "do_science", "proactive_think"],
        ),
    ],
    ids=["department_not_text", "score_not_int_or_float"],
)


def _rig(tmp_path: Path) -> tuple[Any, TestClient]:
    """AD-983b's runtime (real stores, real catalog) over the skills above."""
    from probos.api import create_app

    for row in _SKILLS:
        s4._write_skill(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


def _by_type(agent_type: str) -> Any:
    return _DEPARTMENTS.get(agent_type)


# --- onboarding (J2, J8) ------------------------------------------------------------


def _onboarding(catalog: Any, department: Callable[[str], Any], scores: dict[str, Any]) -> Any:
    """AD-596b's stand-in service (``test_cognitive_skill_596b.py:446-483``) with the real catalog.

    The ontology answers ``get_agent_department`` through *department*; the trust
    network answers ``get_score`` from *scores*, 0.5 for an id it does not hold (as
    ``s2._Trust``). Identity registry and tool registry are ``None``, so the wire
    reads the department twice: the skill step and the ``agent_wired`` log.
    """
    from probos.agent_onboarding import AgentOnboardingService

    svc = AgentOnboardingService.__new__(AgentOnboardingService)
    svc._rehydrators = {}
    svc._crew_enroller = None
    svc._cognitive_skill_catalog = catalog
    svc._callsign_registry = MagicMock()
    svc._callsign_registry.get_callsign.return_value = "TestBot"
    svc._intent_bus = MagicMock()
    svc._trust_network = MagicMock()
    svc._trust_network.get_or_create.return_value = None
    svc._trust_network.get_score.side_effect = lambda agent_id: scores.get(agent_id, 0.5)
    svc._registry = MagicMock()
    svc._ontology = MagicMock()
    svc._ontology.get_agent_department.side_effect = department
    svc._ontology.get_post_for_agent.return_value = None
    svc._ontology.get_assignment.return_value = None
    svc._config = MagicMock()
    svc._config.system = MagicMock()
    svc._config.system.crew_agents = []
    svc._config.onboarding.enabled = False
    svc._capability_registry = MagicMock()
    svc._gossip = MagicMock()
    svc._event_emitter = MagicMock()
    svc._event_log = AsyncMock()
    svc._acm = None
    svc._identity_registry = None
    svc._records_store = None
    svc._ward_room = None
    svc._tool_registry = None
    svc._llm_client = None
    svc._start_time_wall = 0.0
    svc._orientation_service = None
    svc._skill_bridge = None
    svc._billet_registry = None
    svc._qualification_store = None
    return svc


def _crew_agent() -> Any:
    agent = MagicMock()
    agent.id = "sci-1"
    agent.agent_type = _AGENT_TYPE
    agent.intent_descriptors = []
    agent.handler_latency_class = HandlerLatencyClass.COGNITIVE
    agent.callsign = None
    agent.sovereign_id = None
    return agent


def _subscribed(svc: Any, agent: Any) -> list[str]:
    """Wire *agent* and return the intent names of its subscription (``None`` reads as none)."""
    asyncio.run(svc.wire_agent(agent))
    return sorted(svc._intent_bus.subscribe.call_args.kwargs["intent_names"] or [])


def test_onboarding_subscribes_the_skill_intents_of_the_live_standing(tmp_path: Path) -> None:
    """Department from the ontology, rank from live trust; a promotion counts from the next wire (J8)."""
    runtime, _client = _rig(tmp_path)
    scores: dict[str, Any] = {"sci-1": _ENSIGN}
    svc = _onboarding(runtime.cognitive_skill_catalog, _by_type, scores)
    agent = _crew_agent()

    assert _subscribed(svc, agent) == ["do_science", "proactive_think"]

    scores["sci-1"] = _COMMANDER  # a promotion between two wires
    assert _subscribed(svc, agent) == ["do_command", "do_science", "proactive_think"]


def test_onboarding_completes_when_the_department_read_raises_once(tmp_path: Path) -> None:
    """A stand-in ontology whose first department read raises and whose later reads answer.

    The first read is the skill step's; it now degrades to no department filter.
    The later read is the ``agent_wired`` log's (``agent_onboarding.py:493-495``),
    which has no guard: an ontology that kept raising would still fail the wire
    there (the contract's D3 (b) and F1), which is why this stand-in answers it.
    """
    runtime, _client = _rig(tmp_path)
    calls: list[str] = []

    def department(agent_type: str) -> Any:
        calls.append(agent_type)
        if len(calls) == 1:
            raise RuntimeError("ontology down")
        return _DEPARTMENTS.get(agent_type)

    svc = _onboarding(runtime.cognitive_skill_catalog, department, {"sci-1": _ENSIGN})

    assert _subscribed(svc, _crew_agent()) == ["do_engineering", "do_science", "proactive_think"]


@_MALFORMED
def test_onboarding_reads_a_malformed_half_as_no_filter(
    tmp_path: Path, department: Any, score: Any, panel: list[str], intents: list[str],
) -> None:
    """A stand-in answers one malformed half (no real service does); that half means no filter."""
    runtime, _client = _rig(tmp_path)
    svc = _onboarding(runtime.cognitive_skill_catalog, lambda _type: department, {"sci-1": score})

    assert _subscribed(svc, _crew_agent()) == intents


# --- the Personnel capability panel (J2) --------------------------------------------


class _Answering:
    """An ontology and a trust network in one object, answering fixed values of any type."""

    def __init__(self, department: Any, score: Any) -> None:
        self._department = department
        self._score = score

    def get_agent_department(self, agent_type: str) -> Any:
        return self._department

    def get_score(self, agent_id: str) -> Any:
        return self._score


def _panel(client: TestClient) -> list[str]:
    resp = client.get("/api/agent/sci-1/capabilities")
    assert resp.status_code == 200, resp.text
    return sorted(s["id"] for s in resp.json()["skills"] if s["granted"])


def test_the_panel_lists_the_live_department_and_rank_defaults(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    trust = s2._Trust({"sci-1": _ENSIGN})
    runtime.ontology = s2._Ontology(dict(_DEPARTMENTS))
    runtime.trust_network = trust

    assert _panel(client) == ["sci-aug", "science-skill"]

    trust.scores["sci-1"] = _COMMANDER  # a promotion counts from the next read
    assert _panel(client) == ["cmd-skill", "sci-aug", "science-skill"]


@_MALFORMED
def test_the_panel_reads_a_malformed_half_as_no_filter(
    tmp_path: Path, department: Any, score: Any, panel: list[str], intents: list[str],
) -> None:
    """A stand-in answers one malformed half (no real service does); that half means no filter."""
    runtime, client = _rig(tmp_path)
    runtime.ontology = runtime.trust_network = _Answering(department, score)

    assert _panel(client) == panel


# --- the proactive context (I1) -----------------------------------------------------


def test_the_proactive_context_reads_no_skill_list() -> None:
    """With the three-tuples ``get_descriptions`` returns, the deleted block set nothing; now it reads nothing."""
    catalog = ad596b._make_catalog_mock(descriptions=[("sci-aug", "The sci-aug skill.", "sci_aug")])
    loop, rt = ad596b.TestGatherContextSkills()._make_loop_and_rt(catalog=catalog)
    rt.ontology.get_agent_department.return_value = "science"
    rt.trust_network.get_score.return_value = _ENSIGN
    agent = MagicMock()
    agent.id = "sci-1"
    agent.agent_type = _AGENT_TYPE

    context = asyncio.run(loop._gather_context(agent, _ENSIGN))

    assert "cognitive_skills" not in context
    catalog.get_descriptions.assert_not_called()


# --- /skill loaded (J6) -------------------------------------------------------------


def _command_runtime(runtime: Any, scores: dict[str, float]) -> SimpleNamespace:
    """``/skill loaded``'s runtime: the real catalog, a registry of science officers, the two services."""
    agents = {aid: SimpleNamespace(id=aid, agent_type=_AGENT_TYPE) for aid in scores}
    return SimpleNamespace(
        cognitive_skill_catalog=runtime.cognitive_skill_catalog,
        registry=SimpleNamespace(get=agents.get),
        ontology=s2._Ontology(dict(_DEPARTMENTS)),
        trust_network=s2._Trust(dict(scores)),
    )


def _loaded(command_runtime: Any, agent_id: str) -> str:
    buf = io.StringIO()
    asyncio.run(cmd_skill(
        command_runtime,
        Console(file=buf, force_terminal=False, width=160),
        f"loaded {agent_id} proactive_think",
    ))
    return buf.getvalue()


def test_skill_loaded_applies_the_captains_switch(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    s2._switch(client, "sci-1", "eng-aug", True, "captain on")
    s2._switch(client, "sci-1", "sci-aug", False, "captain off")
    command_runtime = _command_runtime(runtime, {"sci-1": _ENSIGN, "sci-2": _ENSIGN})

    own = _loaded(command_runtime, "sci-1")
    assert "eng-aug" in own, own
    assert "sci-aug" not in own, own

    peer = _loaded(command_runtime, "sci-2")  # no rows: the department and rank defaults
    assert "sci-aug" in peer, peer
    assert "eng-aug" not in peer, peer


def test_skill_loaded_says_none_when_the_switch_removes_every_match(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    s2._switch(client, "sci-1", "sci-aug", False, "captain off")

    out = _loaded(_command_runtime(runtime, {"sci-1": _ENSIGN}), "sci-1")

    assert "no augmentation matches" in out, out
    assert "sci-aug" not in out, out
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-ONB-2: restore the base block (own reads) | T2 (`RuntimeError`), T3 (both cases) |
| M2 | P-ONB-2: `agent_type=agent.id` | T1 (`_by_type("sci-1")` is `None`: no department filter adds `do_engineering`) |
| M3 | P-ONB-2: `agent_id=agent.agent_type` | T1 second wire (`scores.get("scientist", 0.5)` is a lieutenant: no `do_command`) |
| M4 | P-AGT-2: restore `_rank_dept_for_agent`'s body inline | T5 (both cases) |
| M5 | P-AGT-2: `agent_type=""` | T4 (no department filter adds `eng-aug`, `eng-skill`) |
| M6 | P-AGT-2: `dept, rank = None, None` | T4 |
| M7 | P-PRO-1: keep the `get_descriptions` call, drop only the key write | T6; `test_cognitive_skill_596b.py` (both updated tests); `test_bf1062_s3_...::test_the_proactive_context_reads_no_skill_list` |
| M8 | P-CMD-1: drop `agent_id=agent_id` | T7, T8 |
| M9 | P-CMD-1: `agent_id=getattr(agent, "agent_type", "")` | T7 (no rows for `scientist`: `sci-aug` listed), T8 |
| M10 | P-AGT-2: `agent_id=getattr(agent, "agent_type", "")` | T4 second read (`s2._Trust` gives 0.5 for `scientist`: no `cmd-skill`) |

**Equivalent for these tests:** P-AGT-2 with `agent.agent_type` in place of the `getattr` (every agent that reaches the skill block in a test has the attribute; an agent without it would make the route raise, D2). P-ONB-1, P-CAT-1 and the comments are text. **Totals:** 10 to kill. One campaign of record against the overlay of section 6 on `d0cd7e786` (or the wave-1 merge commit; the changed files' sha256 recorded), test set: the new file, `test_cognitive_skill_596b.py`, `test_bf1062_s3_descriptions_and_profile_agent_overlay.py`, `test_bf1062_s4_department_and_rank_for_the_skill_loaders.py`, `test_skill_loaded_command.py`. A Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- The proactive context's RECALL TIER (`proactive.py:2025-2037`, an attribute no code sets): K3 of #2143, its own decision.
- `compose_instructions` and its skill list (`standing_orders.py:530-555`), the loaders in `cognitive_agent.py` (wave 1's file), `read_skill_standing`'s code.
- `wire_agent`'s other department and rank reads: the identity block (`:430-433`, inside a `try`), the `agent_wired` log (`:493-498`, F1), the ToolContext (`:555-568`, F4).
- No re-subscription on promotion (J8 documented, not built). No new event, config field, store, or import across layers (`agent_onboarding` and `routers` are unranked; `experience` already imports `cognitive`).
- `/skill loaded`'s header and its other verbs.
- J4, H1, H2 (BF-1070), J10 (BF-1071), J3, J7 (wave 3).

## 9. Acceptance Criteria

1. Section 6 applies to `d0cd7e786` and to the wave-1 merge commit: every SEARCH once. After the build, `git status` shows only the files of the header.
2. Red-first (the new file on the base `src`): 8 red, 2 green, each failing as section 5 names it; the three updated tests red on the base `src`.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M10.
5. `uvx ruff check` on the changed Python files is clean. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new: no method is added to any class; `AgentOnboardingService` (baselined `lines`) grows from 727 to about 741 lines and keeps 14 direct methods (the `methods` trigger is at 15); `ProactiveCognitiveLoop` (baselined `lines`, `methods`; `748` to end of file, about 4620 lines) shrinks by 24 lines (29 become 5); the router and command module change module-level functions only.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command** (the worktree's `src` first on the path):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1069_standing_read_and_skill_loaded.py tests/test_cognitive_skill_596b.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_bf1062_s2_skill_paths_agent_overlay.py tests/test_skill_loaded_command.py tests/test_ad983b_capability_enablement.py tests/test_bf1061_capability_switch_effect.py tests/test_ad1006_capability_serves.py tests/test_ad1000a_capability_provenance.py tests/test_onboarding.py tests/test_ad423c_onboarding.py tests/test_ad490_agent_wiring_security_logs.py tests/test_proactive.py tests/test_bf156_dm_delivery.py tests/test_bf163_dm_send_flood.py tests/test_bf164_stale_unread_dm.py tests/test_bf257_dm_receive_rate_limiter.py tests/test_ad590_composite_score_floor.py tests/test_ad591_quality_aware_budget.py tests/test_ad631_skill_effectiveness.py -q -n 0
```

(21 files: the consult's 16, the new file, and 4 added in section 4: `test_bf1062_s2`, `test_ad1006`, `test_ad490`, `test_proactive`.)

## 10. Verified Against Codebase (2026-12-15, `d0cd7e786`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git log --oneline -2
  d0cd7e786 #2143: the tracker entries of wave 1 slice 3 ...
git diff 20005080a7e6 d0cd7e786c1b --stat
  src: cognitive_agent.py, fault_report.py, routers/agents.py (11 lines), tools/permissions.py, tools/registry.py
git ls-files --eol <the four src files, the two edited tests>      i/lf w/crlf for all
Read src/probos/cognitive/skill_catalog.py:240-330
  255-295 read_skill_standing: type(answer) is str and answer; type(score) in (int, float); each half in its own try
  264-268 the docstring P-CAT-1 edits
  298-329 read_runtime_skill_standing: each attribute read in its own guard
Read skill_catalog.py:448-470 list_entries (if department: ... == "*" or == department), 471-534 effective_entries_for_agent,
  _admit_for_agent (grants add, restrictions drop), 536-560 get_descriptions returns (e.name, e.description, e.skill_id),
  602-639 find_augmentation_skills(..., agent_id=None) -> _admit_for_agent then _augments
grep -n "def _augments" skill_catalog.py         229-231
Read src/probos/routers/agents.py:1205-1346
  1221-1239 _rank_dept_for_agent; 1284 its call; 1290, 1294 grant reads keyed by agent_id
Read routers/agents.py:1795-1914   wave 1's comments at 1804-1812, 1858-1865
Read src/probos/agent_onboarding.py:1-70, 140-307, 410-569, 755-766
  79 self._cognitive_skill_catalog = None; 183-184 wire_agent; 219-247 the skill step and subscribe;
  260-288 initialize_trust and two events; 294 is_crew_agent; 493-495 unguarded get_agent_department; 555-568 ToolContext
grep -n "^    (async )?def " agent_onboarding.py   14 methods; class spans 40-766
Read src/probos/proactive.py:2730-2774; grep -n "^class |def _gather_context"   748 ProactiveCognitiveLoop, 1927 _gather_context
Read src/probos/experience/commands/commands_skill.py:53-116
grep -n "find_augmentation_skills\(" src/   commands_skill.py:86, cognitive_agent.py:8685 (agent_id=self.id), skill_catalog.py:602
Read src/probos/cognitive/standing_orders.py:525-557   530-555 the composed skill list, agent_id passed
Read src/probos/crew_profile.py:35-52   Rank values ensign/lieutenant/commander/senior_officer; from_trust thresholds
grep -n "def get_score" src/probos/consensus/trust.py   1017-1022; record.score 97-99
Read src/probos/ontology/service.py:155-166, departments.py:60-74   str | None
grep -n "def is_crew_agent" crew_utils.py   69-76 (get_crew_agent_types)
Read src/probos/startup/finalize.py:6140-6221   6148 onboarding._ontology; 6204-6210 catalog and backfill
grep -n "self\._agents\[" substrate/registry.py   31; get 58-59
Read scripts/check_architecture_principles.py:550-584   span = end_lineno - lineno + 1; triggers lines > 500, methods > 15
grep -n "key: probos\.(proactive|routers|experience|cognitive\.skill_catalog|agent_onboarding)" docs/development/architecture-baseline.yaml
  274 AgentOnboardingService [lines]; 649 CognitiveSkillCatalog [lines, methods]; 870 ProactiveCognitiveLoop [lines, methods]
Read tests/test_cognitive_skill_596b.py:1-269, 425-630; test_bf1062_s3_...:1-40, 262-283;
  test_bf1062_s4_...:1-172, 440-600; test_bf1062_s2_...:1-175, 236-251; test_skill_loaded_command.py (whole);
  test_ad983b_capability_enablement.py:1-249; test_ad1006_capability_serves.py:20-64; test_ad1000a_capability_provenance.py:1-80;
  test_onboarding.py:60-109; test_ad631_skill_effectiveness.py:270-281
grep -n "probos-activation|probos-intents|probos-min-rank|probos-department" config/skills/   (A4)
gh issue view 2143 --comments; --json body   sections I and J; comments 7719038986, 7721096983
```

The Bash tool was denied for `python -P scripts/check_architecture_principles.py --check` and `check_store_registry.py --check` under this bridge; the spans above are measured from line numbers (P2 runs the scripts).

## 11. Absence Verified (2026-12-15)

```
A1 CLAIM: nothing reads the proactive context's "cognitive_skills" key
   RUN:   grep -n "cognitive_skills" over src/, config/, tests/, ui/src/
   FOUND: src: skill_bridge.py:100,123 (SkillProfile field), acm.py:542 (the Service Record dict), communication.py:759
          (a database file name), skill_framework.py:673 (field), proactive.py:2759 (the writer); ui/src: the Service Record
          payload; tests: test_ad1341_s6:48, test_ad1378_s2b:149 (file name), test_ad887 and test_ad885 and test_bf1062_s3:199,
          410-411 (SkillProfile, ACM record), test_cognitive_skill_596b.py:187-217 (the proactive key: updated here)
   HOLDS: yes: the only proactive-key references are the writer and 596b's tests

A2 CLAIM: _rank_dept_for_agent has one caller and no test or doc names it
   RUN:   grep -n "_rank_dept_for_agent|AD-983b: (department|rank) resolve" over the repository except prompts/; docs/
   FOUND: routers/agents.py:1221 (def), 1231, 1238 (its logs), 1284 (the call)
   HOLDS: yes

A3 CLAIM: no event names a rank change
   RUN:   grep -n "RANK|PROMOT|DEMOT|TRUST_UPDATE|TRUST_CHANGE" src/probos/events.py;
          grep -n -i "rank_change|rank_changed|on_promotion|_promoted\b|PROMOTION" src/probos;
          grep -n "old_rank|new_rank|prev_rank|previous_rank|rank_before|rank_after" src/probos
   FOUND: events.py:54 TRUST_UPDATE, :465 AGENT_VERSION_PROMOTED (agent versions, AD-482g); the second grep: procedure,
          archive and turn promotion (AD-536, AD-1341) only; the third: none
   HOLDS: yes: a trust event exists, no rank event

A4 CLAIM: the four tracked skills declare department "*" and min-rank ensign, so the rank at wire time changes nothing for them
   RUN:   grep -n "probos-activation|probos-intents|probos-min-rank|probos-department" config/skills/
   FOUND: notebook-quality, self-image-awareness, leadership-feedback (ensign since wave 1), communication-discipline:
          department "*", min-rank ensign, activation augmentation, intents proactive_think / direct_message /
          ward_room_notification
   HOLDS: yes. (The consult's reason, "augmentation, so no intents", is not the mechanism: the loop at
          agent_onboarding.py:235-240 adds every effective skill's intents whatever its activation; F3.)

A5 CLAIM: no test pins the text or the lines this contract edits
   RUN:   grep -n "Connect an agent to the mesh|Cognitive skill catalog \(AD-596b\)|Cognitive skill context failed|
          AD-983b: (department|rank) resolve|already make|BF-1062 slice 4 \(#2150\): the department and live rank the loader"
          over tests/, docs/, src/; grep -n "(agent_onboarding|proactive|commands_skill|skill_catalog)\.py:\d|agents\.py:12\d\d" tests/;
          grep -n "cognitive_skill|_gather_context|AD-596|# 7|return context|\.count\(|index\(" in the six raw-scan files
   FOUND: only the source lines themselves (and unrelated "already makes" prose); line-number hits are comments
          (test_ad1229:234, test_ad572e:143, test_bf1020_s2:607, test_bf976:161, test_cognitive_skill_596b:168,
          test_combo_c:14) and one description string (test_ad1344:774, commands_skill.py:293, a line this slice does not move)
   HOLDS: yes

A6 CLAIM: no test asserts the full key set of a _gather_context result while its catalog is a mock
   RUN:   grep -n "set\((ctx|context|result)\b|(ctx|context|result)\.keys\(\)|len\((ctx|context)\)|(ctx|context) == \{|
          sorted\((ctx|context)\)|list\((ctx|context)\)|cognitive_skill" in the 20 files that call _gather_context
   FOUND: test_ad1260:187, 409-410 (catalog None at :166), test_ad630:425 (another result), test_ad1258:603 (a tool output);
          catalog None at test_ad635f:48, test_ad630:475, test_ad1258:1117, test_bf925:279
   HOLDS: yes

A7 CLAIM: no test or src calls read_skill_standing or read_runtime_skill_standing other than those named
   RUN:   grep -n "read_skill_standing|read_runtime_skill_standing" src/
   FOUND: cognitive_agent.py:406-413 (_skill_standing), commands_skill.py:80-82, skill_catalog.py (definitions)
   HOLDS: yes (tests: test_bf1062_s4:443-464 only)

A8 CLAIM: the onboarding skill step runs only for wires after finalize sets the catalog
   RUN:   grep -n "self\._cognitive_skill_catalog\b.*=" agent_onboarding.py; grep -n "set_cognitive_skill_catalog" src/
   FOUND: agent_onboarding.py:79 (None), :173 (the setter); finalize.py:6206 (the only call)
   HOLDS: yes

A9 CLAIM: the prompt and test names are new
   RUN:   Glob {prompts/bf-1069*, prompts/bf-107*, tests/test_bf1069*}
   FOUND: none
   HOLDS: yes
```

## 12. Check again at build time (probes for the orchestrator)

- **P1 (first): red-first.** Run the new file on the base `src`. Asserts: 8 red and 2 green, with the failures of section 5. A green T2, T3 or T5 would mean the base already degrades that half (the premise is wrong: stop and report). A red T1 or T4 means the rig or stand-in is wrong, not the design: report the failure text.
- **P2: the static checks.** `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` (denied to this drafting call). Asserts: nothing new. A failure on `AgentOnboardingService` would mean a methods trigger (a method was added: not this contract) or a stale row; report it.
- **P3: the Decimal premise.** `d:/ProbOS/.venv/Scripts/python.exe -c "from decimal import Decimal; from probos.crew_profile import Rank; print(Rank.from_trust(Decimal('0.3')))"`. Asserts `Rank.ENSIGN` (the base computes a rank from a `Decimal`, so T3 and T5's score case are red at the base). A `TypeError` would mean the base already gives `None`: those two cases would be green at the base, and the red count becomes 6.
- **P4: AD-596b's stand-in still wires.** `pytest tests/test_cognitive_skill_596b.py -k TestOnboardingWiring -q -n 0` on the base. Asserts green: the new file copies that stand-in; a red here means `wire_agent` reads an attribute the stand-in lacks, and `_onboarding` needs it too.
- **P5: application.** On the wave-1 merge commit, every SEARCH of section 6 once; after the build `git diff --stat` lists the header's files only.

## 13. Prior Art and Blind Spots

- **Internal.** BF-1062 slice 4 (`prompts/bf-1062-s4-department-and-rank-for-the-skill-loaders.md`) built `read_skill_standing` and `read_runtime_skill_standing` and recorded J2, J6 and J8 as its follow-ups; slice 3 recorded the dead proactive block (its F2, I1 here). The consult chose the call shapes.
- **External, not searched.** A bug and DRY slice on ProbOS plumbing with no outside analogue; `docs/research/reference-projects.md` was not consulted (no design AD).
- **Blind spots.** (1) The consult's "non-fatal" holds for the skill step only (D3 (b)). (2) The onboarding step never runs for agents wired before finalize (A8, F2), so J8's limit matters for agents wired later (recycles, re-wires, new crew). (3) The step adds augmentation skills' intents to the subscription filter (F3). (4) A `bool`, `Decimal` or NumPy score now means no rank filter (D3 (a)); no real trust network returns one.

## 14. Rollout

Commits (no `AD-` or `BF-` token in any subject):

1. `#2143: the build prompt of wave 2 slice A: one standing read for the skill defaults and the Captain's switch in /skill loaded (Refs #2143)` (this file).
2. `#2143: the panel and onboarding read the skill standing through the shared read, the proactive context drops its dead skill block, /skill loaded applies the Captain's switch (Refs #2143)` (the five `src` files, the two updated test files, the new test file).
3. `#2143: the tracker entries of wave 2 slice A (Refs #2143)`.

**What the Captain sees.** `/skill loaded <agent> [intent]` now lists a skill the Captain switched On for that agent when it augments the intent, and no longer lists one switched Off. When the switch removes every match it prints its existing line `  (none — skill catalog returned no augmentation matches)`. The header (`Loaded augmentation skills for agent=<id> (department=<d>, rank=<r>, intent=<i>)`) is unchanged. The Personnel panel and onboarding show nothing new with the real services; the panel's debug log for a failed read reads `BF-1062: department resolve failed for <id>` (from the shared read) instead of the `AD-983b:` form. The proactive context's debug line `AD-596b: Cognitive skill context failed for <id>` no longer appears.

PROGRESS.md entry:
```
**BF-1069 (2026-12-15), #2143 J2, I1, J8 and J6 -- one standing read for the skill defaults, and /skill loaded shows the Captain's switch.**
- **Cause.** The Personnel capability panel, the proactive context and onboarding each made their own department-and-rank read for an agent's skill defaults (J2). The proactive copy fed a block that unpacked two names from three-part entries, so it raised on every non-empty list and never set its key; nothing read the key (I1). Onboarding adds skill intents to an agent's subscription once per wire (J8). /skill loaded filtered by department and live rank but not by the Captain's per-agent switch (J6).
- **Change.** The panel and onboarding read through the shared standing read in skill_catalog.py. The proactive block is deleted; the prompt's skill list comes from compose_instructions, as before. The wire's docstring states the once-per-wire limit. /skill loaded passes the agent id, as the loader does.
- **The Captain sees.** /skill loaded now lists a skill switched On for the agent when it augments the intent and drops one switched Off; with nothing left it prints its "(none -- skill catalog returned no augmentation matches)" line. No change on the panel or in onboarding with the real services. Two degrade paths change: a department that is not text, or a score that is not an int or float, now means no filter on that half; a department read that raises no longer stops onboarding's skill step, though the wire still fails at a later read in the same method.
- Tests `tests/test_bf1069_standing_read_and_skill_loaded.py` (8; 10 collected); two tests of `tests/test_cognitive_skill_596b.py` and one of `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py` updated.
```

DECISIONS.md entry:
```
### BF-1069 -- the skill defaults have one standing read; the proactive context carries no skill list (2026-12-15, #2143)
- **The rule.** Code that filters an agent's cognitive skills by department and rank reads them through `skill_catalog.read_skill_standing` (with the services in hand) or `read_runtime_skill_standing` (with a runtime), not through its own ontology and trust reads. Each half degrades on its own to None, meaning no filter on that half. The prompt's skill list has one source, `compose_instructions`; the proactive context builds none. Onboarding computes an agent's skill intents once per wire: a promotion or a Captain switch reaches the subscription at the agent's next wire.
- **Rejected.** Unpacking three names and giving the proactive key a reader: the prompt would carry the list twice. Re-subscribing on a rank change: no event names one, and on the tracked skills every rank gets the same set (all four declare department `*` and `probos-min-rank: ensign`). Keeping onboarding's raising read: the shared read is Tier 2 by design, and a department read that keeps raising still stops the wire at its later, unguarded read (a recorded follow-up).
```

**The PR:** for example `#2143 wave 2: one standing read for the skill defaults and the Captain's switch in /skill loaded` (with the sibling slices' titles if one PR carries the wave). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count and P3's outcome, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** `wire_agent` reads the department for its `agent_wired` log without a guard (`agent_onboarding.py:493-495`); an ontology that keeps raising fails the wire there, after the subscription. Direction: the shared read, or a guard, in a slice that owns the wire's failure path.
- **F2 (P3, not checked on the vessel).** The skill step runs only once finalize sets the catalog (`finalize.py:6204-6210`); its backfill gives earlier agents the catalog attribute, not the subscription. Agents wired in Phase 2 get no skill intents from onboarding. Whether that matters depends on whether those intents (`proactive_think`, `direct_message`, `ward_room_notification` on the tracked skills) are already in the agents' own descriptors: not checked.
- **F3 (P4).** The step adds the intents of every effective skill whatever its activation (`:235-240`), so augmentation skills' intents enter the subscription filter; for an agent with no descriptors of its own, `intent_names=None` (all intents) becomes a list. Not checked whether any wired agent has empty descriptors.
- **F4 (P4).** The ToolContext block reads department and rank a fourth way (`:555-568`: static map fallback, `ensign` default). Not part of J2.
- **F5 (P4, comments).** Test comments naming `proactive.py` lines after `:2739` shift by 24 (`test_ad1229_message_receipts.py:234`, `test_bf1020_s2_whole_post_lookup.py:607`).

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to `d0cd7e786c1b` as 13 edits in 8 files (one of them the new test file); every SEARCH occurs once, and the result is byte-identical to the build.
- Red-first (the new file on the base `src`): 8 failed, 2 passed of 10 (T1 and T4 are the guards), each failing as section 5 names it; the three updated tests fail on the base `src` (two in `test_cognitive_skill_596b.py`, one in `test_bf1062_s3_descriptions_and_profile_agent_overlay.py`); all 10 pass at the head. P3 held: `Rank.from_trust(Decimal('0.3'))` computes a rank on the base, so the two score cases of T3 and T5 are red there. P4 held: AD-596b's wiring tests pass on the base.
- The campaign: control 78 cases over the five killer files; M1 to M10 are all killed, and every named killer failed.
- The focused command (21 files) passes: 368 passed.
- Static checks on the stacked head (the bridge refused them during drafting): the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, as at the parent (`AgentOnboardingService` stays at 14 methods and is baselined on `lines`); no new pyflakes finding; the ledger is current.
- Review round 1: READY, no finding to repair; the reviewer confirmed F1 above as the one open follow-up of the slice.
