# AD-1379 slice 3a -- an agent reads, in its own prompt, which of its skills have a use on record

**Drafted by:** `claude-architect (Opus 5.6), 2026-12-29`

Design: holds: one new module builds the text and two call sites append it after composition, so `compose_instructions`, `get_step_instructions` and `agent._skill_profile` stay as they are. Evidence: the same shape is on main as AD-1421's own trace (`own_trace.py`, `cognitive_agent.py:6536-6570`, `sub_tasks/compose.py:522`), and the proficiency gate reads only the profile it is handed (`skill_bridge.py:139-174`).

**Status:** ready to build, after #1557 merges. **Issue:** #1945, which stays open (3b, 3c, the Captain's decay ruling).
**Number:** AD-1379, the issue's own. None allocated.
**Dependencies:** #1557 (AD-1335) merges first. No product file is shared. U-5, T-2 and T-4 stand next to its lines (section 4).
**Base:** `G:\tmp\arch-oracle-1532`, commit `26bfcafee`. Line numbers are readings of that tree; the blocks go by text.
**Size:** 1 new product file (about 100 lines), 3 changed ones, 1 new test file (15 functions, 38 cases), 3 existing test files, `config-profiles.yaml`, two generated documents, the trackers and the ledger pair.
**Not run.** The author ran no test, probe or mutant, and imported nothing. Each "red before" and mutant result is read from the code; your run is the first measurement.

## 1. Problem

1. **An agent cannot see that a skill it holds has never been used on record.** Slice 1 made the record say so (`skill_framework.py:708-741`), but only the API shows it.
2. **What an agent does read is a level.** `Your skills: threat_analysis: level 1 (FOLLOW)` reads the same for a used and an unused skill (`proactive.py:2577-2583`).
3. **That line reaches the single-call proactive message only** (`cognitive_agent.py:11947-11949`). A proactive think normally takes the chain, and no chain step reads the `skill_profile` entry of `context_parts` (section 11).
4. **The profile on the agent is a copy made at onboarding** (`agent_onboarding.py:272-275`), so a use after the start would not show.

## 2. Decisions

**2.1 The switch: `communications.own_skills_context_enabled`, default off.** This corrects my consult, which ranked "on".

| Rank | Option | Verdict |
|---|---|---|
| 1 | off; the Captain arms it after his measured run of #1929 | **chosen** |
| 2 | on at merge | changes the prompt of every crew member that has skill records, in both arms of that run |
| 3 | off, with no word on when it goes on | leaves the slice built and inert with nobody told |

- **What "on" would do to #1929.** Both arms would carry the section, so they could still be compared, but absolute numbers could move. The arms may also differ from each other: a probe records a `practice` exercise when a skill loads (`cognitive_agent.py:8177`, `:8191`; `skill_bridge.py:209`), so the first arm can change the section that the second arm reads.
- **Not a decision for the Captain.** With the switch off a merge changes no prompt. I tested "Still requires the Captain" (`.github/agents/orchestrator.agent.md:162-169`) again for the prompt change: with the switch on none of the six would apply either, since the issue asks for this view. What is his is the act of arming it on his vessel, and the time of it.
- The convention that pure prompt text ships on (`config_models/integrations.py:516-543`) is set aside for that run only.

**2.2 The read: one profile read for each prompt that is composed.** `runtime.skill_service.get_profile(agent_id)`, one `SELECT` on the service's own connection (`skill_framework.py:1753-1774`).

| Rank | Option | Verdict |
|---|---|---|
| 1 | a function in a new module, called where a prompt is composed; its text is appended after composition | **chosen** |
| 2 | a new argument of `compose_instructions` and `get_step_instructions` (my consult's form) | changes two shared calls and six chain call sites, for the same text |
| 3 | refresh `agent._skill_profile` | refused: the proficiency gate reads it, so other skills would load |
| 4 | a method on `AgentSkillService` | widens a shared class for one caller |

- **On the chain:** one read for each run of `_execute_sub_task_chain`, which holds COMPOSE. The triage before it reads nothing. A chain that falls back to the single call reads once more. `test_a_reply_prompt_shows_the_record` counts one read on each path.
- **On failure:** no section and one warning, and the prompt is what it would be without the service (`test_a_failed_read_leaves_the_prompt_as_it_was`). A cancellation passes through.
- **The cached profile is not touched:** `test_the_gate_keeps_the_profile_it_was_given`.
- **No time limit.** `proactive.py:2577` already waits for the same read without one on each proactive cycle.

**2.3 Where it shows.**

| Prompt | Section | Shown by |
|---|---|---|
| direct message, single call | yes | `test_a_reply_prompt_shows_the_record[dm]` |
| Ward Room and proactive, single call | yes | the same, `[ward-room]`, `[proactive]` |
| the chain's COMPOSE step, every mode | yes | the same, `[ward-room-chain]`, `[proactive-chain]` |
| a task (any other intent) | no | `test_a_task_prompt_does_not_show_it` |
| QUERY and ANALYZE | no | the chain cases above: the key is not in their context |
| EVALUATE and REFLECT, a recreation move, the code reviewer, the build sessions | no; not changed | recorded, not verified |

Only COMPOSE of the chain writes what the crew member says, so only it gets the text.

**The line `Your skills: ...` stays.** With the switch off the prompt must be today's, and removing the line would change the single-call proactive prompt. A mutant that removes its renderer (`cognitive_agent.py:11949`) turns `test_bf037_ontology_rendering.py:94` red. For the producer (`proactive.py:2577-2583`) I found no test that would turn red (section 11). Slice 3c can fold the two together.

**2.4 The text.** At most 600 characters, heading included.

```text
## Your Skill Record

The ship keeps this record; it is not your memory, and it can miss a use.
Used, on record: Communication (real work), Notebook Analytical Quality (practice).
No use on record: Audit Procedures, Threat Analysis. You may know about these; if asked, say that your record shows no use yet.
```

- **"It can miss a use" is new.** With the shipped config no automatic path records a use of a commissioned role skill (my consult, Q1c; read from source, not verified live). Without it an officer who does threat analysis every day would read the record as proof that she does not.
- **"If asked" is new.** Without it the line tells her to volunteer it.
- A line with nothing to show is left out, and with neither line there is no section.
- Sources are `real work`, `practice`, `dreams`, `source not on record`. No count, date or level, so the text changes only when a state, a source or a holding does.
- Role skills first, then acquired, then core skills, each by skill id. Suspended skills are left out.
- Over the limit, the longer list loses its last entry until the text fits, and that line ends "and N more". A name is one line of at most 60 characters.

**2.5 One slice.** 3a ends: her own view of used and unused skills, behind a switch. #1945 stays open for 3b (one role-skill drill), 3c (`proven`) and the Captain's decay ruling. Its "Done when" line 3 is not met by 3a alone: it also asks for `proven`.

**Heavier designs not taken.** A `self_query` skills domain (she must think to ask; deferred); a cache with invalidation (one small read needs none); a stored text (it would go stale).

## 3. Return-path table

| # | Event | The prompt gets | Shown by (T-1) |
|---|---|---|---|
| 1 | switch off | nothing; nothing is read | `test_with_the_switch_off_nothing_is_read` |
| 2 | no runtime, no service, no record, or all suspended | nothing, no warning | `test_no_record_to_show_gives_no_section` |
| 3 | records | the section | `test_the_section_is_exactly`, `test_a_reply_prompt_shows_the_record` |
| 4 | the read or the rendering raises | nothing, one warning | `test_a_failed_read_leaves_the_prompt_as_it_was` |
| 5 | too many skills | the section, cut, with "and N more" | `test_the_section_has_a_limit` |

**Limits, recorded and not verified.** A locked `skills.db` delays the turn by the connection's own lock wait. EVALUATE and REFLECT do not see the section, so a model there could judge a sentence such as "my record shows no use yet" without its evidence. An answer replayed from the decision cache (off by default) carries the section of its first run.

## 4. Operation order and commits

1. **C0**: this contract.
2. **F0** (scratch): T-1 on the base with U-1 and U-2 only. For the red-before readings.
3. **C1**: U-1 to U-5, T-1 to T-4, then `scripts/gen_config_reference.py`, `scripts/check_config_facade.py --update-baseline`, `scripts/check_config_profiles.py --update-baseline`. Body: `Refs #1945.`
4. **C2**: U-K1, U-K2 and the ledger pair by `scripts/gen_ad_ledger.py`.

**With #1557.** Its contract changes none of the product files here. Three blocks stand on text that it writes: U-5 (blocks 1 and 2, the counts) and T-2 (the field count). T-4 is in a file that it changes, at another place. If `main` moved these counts again, add this slice's one flag and one field to what is there.

**May not:** change `standing_orders.py`, `step_instruction_router.py`, `skill_framework.py`, `skill_bridge.py`, `agent_onboarding.py`, `proactive.py` or `config/system.yaml`; assign `_skill_profile`.
**Hard stops:** a SEARCH text that does not stand exactly once (but for the counts above); an existing test outside section 7's census that needs a change; a T-1 case that differs from section 5.

## 5. Tests

The red-before tree is section 4's F0: the field and the module exist, and nothing calls the module.

| T-1 case | On F0 |
|---|---|
| `test_a_reply_prompt_shows_the_record` (5) | **red** |
| `test_a_use_after_start_is_in_the_next_prompt` (2) | **red** |
| `test_the_gate_keeps_the_profile_it_was_given` (2) | **red**: its premise is that the prompt shows the section |
| `test_a_failed_read_leaves_the_prompt_as_it_was` (5) | **red**: nothing is read, so there is no warning |
| `test_the_section_is_exactly` (3) | passes: U-2 |
| `test_a_use_says_what_it_was` (5), `test_every_source_has_a_word_of_its_own` | pass: U-2 |
| `test_no_record_to_show_gives_no_section` (4), `test_a_suspended_skill_is_left_out` | pass: U-2 |
| `test_the_section_has_a_limit`, `test_role_skills_come_first_in_a_fixed_order`, `test_a_name_cannot_start_a_line` | pass: U-2 |
| `test_with_the_switch_off_nothing_is_read` (5) | passes: it pins today's prompt |
| `test_a_task_prompt_does_not_show_it` | passes: it pins the reach |
| `test_the_switch_is_off_by_default` | passes: U-1 |

Fifteen functions, 38 cases: 14 red, 24 green.

What each pins: the wording (`..._is_exactly`), the source words (`..._what_it_was`, `..._word_of_its_own`), the cap (`..._has_a_limit`), a prompt that does not move without cause (`..._in_a_fixed_order`), the reach (`..._shows_the_record`, `..._task_prompt...`), the fresh read across the seam from the skill bridge's write to the next system prompt (`..._in_the_next_prompt`), the gate, the failure, the switch.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks of section 8. A function in Red goes red in at least one case. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/own_skills.py` | `is not True:` | `is None:` | `test_with_the_switch_off_nothing_is_read` |
| M2 | `src/probos/cognitive/own_skills.py` | `if record.suspended:` | `if False:` | `test_no_record_to_show_gives_no_section`, `test_a_suspended_skill_is_left_out` |
| M3 | `src/probos/cognitive/own_skills.py` | `SECTION_MAX = 600` | `SECTION_MAX = 6000` | `test_the_section_has_a_limit` |
| M4 | `src/probos/cognitive/own_skills.py` | `[:_NAME_MAX]` | `[:600]` | `test_the_section_has_a_limit` |
| M5 | `src/probos/cognitive/own_skills.py` | `" ".join(name.split())` | `name` | `test_a_name_cannot_start_a_line` |
| M6 | `src/probos/cognitive/own_skills.py` | `(profile.role_skills, profile.acquired_skills, profile.pccs)` | `(profile.pccs, profile.acquired_skills, profile.role_skills)` | `test_role_skills_come_first_in_a_fixed_order` |
| M7 | `src/probos/cognitive/own_skills.py` | `sorted(held, key=lambda item: item.skill_id)` | `held` | `test_role_skills_come_first_in_a_fixed_order` |
| M8 | `src/probos/cognitive/own_skills.py` | `if record.state == "exercised":` | `if record.exercise_sources:` | `test_a_use_says_what_it_was` |
| M9 | `src/probos/cognitive/own_skills.py` | `if sum(tally["count"] for tally in tallies.values()) < record.exercise_count:` | `if not tallies:` | `test_a_use_says_what_it_was` |
| M10 | `src/probos/cognitive/own_skills.py` | `"dream": "dreams"` | `"dream": "practice"` | `test_a_use_says_what_it_was`, `test_every_source_has_a_word_of_its_own` |
| M11 | `src/probos/cognitive/own_skills.py` | `say that your record shows no use yet.` | `say that you have not done it yet.` | `test_the_section_is_exactly` |
| M12 | `src/probos/cognitive/own_skills.py` | `logger.warning(` | `logger.debug(` | `test_a_failed_read_leaves_the_prompt_as_it_was` |
| M13 | `src/probos/cognitive/own_skills.py` | `except Exception:` | `except KeyError:` | `test_a_failed_read_leaves_the_prompt_as_it_was` |
| M14 | `src/probos/cognitive/own_skills.py` | `shown_used if len(shown_used) > len(shown_unused) else shown_unused` | `shown_used or shown_unused` | `test_the_section_has_a_limit` |
| M15 | `src/probos/cognitive/own_skills.py` | `f"and {hidden} more"` | `"and more"` | `test_the_section_has_a_limit` |
| M16 | `src/probos/cognitive/cognitive_agent.py` | `if own_skills := await own_skills_section(runtime, self.id):` | `if own_skills := "":` | `test_a_reply_prompt_shows_the_record`, `test_a_use_after_start_is_in_the_next_prompt`, `test_the_gate_keeps_the_profile_it_was_given`, `test_a_failed_read_leaves_the_prompt_as_it_was` |
| M17 | `src/probos/cognitive/cognitive_agent.py` | `own_skills = await own_skills_section(_rt, self.id)` | `own_skills = ""` | `test_a_reply_prompt_shows_the_record`, `test_a_use_after_start_is_in_the_next_prompt`, `test_the_gate_keeps_the_profile_it_was_given`, `test_a_failed_read_leaves_the_prompt_as_it_was` |
| M18 | `src/probos/cognitive/cognitive_agent.py` | `observation.pop("_own_skills_context", None)` | `pass` | `test_a_reply_prompt_shows_the_record`, `test_a_use_after_start_is_in_the_next_prompt`, `test_the_gate_keeps_the_profile_it_was_given` |
| M19 | `src/probos/cognitive/cognitive_agent.py` | `composed += f"\n\n{own_skills}"` | `composed += f"\n\n{own_skills}"; self._skill_profile = await runtime.skill_service.get_profile(self.id)` | `test_a_reply_prompt_shows_the_record`, `test_the_gate_keeps_the_profile_it_was_given` |
| M20 | `src/probos/cognitive/cognitive_agent.py` | `observation["_own_skills_context"] = own_skills` | `observation["_own_skills_context"] = own_skills; self._skill_profile = await _rt.skill_service.get_profile(self.id)` | `test_a_reply_prompt_shows_the_record`, `test_the_gate_keeps_the_profile_it_was_given` |
| M21 | `src/probos/cognitive/cognitive_agent.py` | `# AD-596b: Append cognitive skill instructions when activated` | `composed += await own_skills_section(runtime, self.id)` | `test_a_task_prompt_does_not_show_it`, `test_a_reply_prompt_shows_the_record`, `test_a_failed_read_leaves_the_prompt_as_it_was` |
| M22 | `src/probos/cognitive/sub_tasks/compose.py` | `system_prompt += f"\n\n{own_skills}"` | `pass` | `test_a_reply_prompt_shows_the_record`, `test_a_use_after_start_is_in_the_next_prompt`, `test_the_gate_keeps_the_profile_it_was_given` |
| M23 | `src/probos/config_models/integrations.py` | `own_skills_context_enabled: bool = Field(default=False,` | `own_skills_context_enabled: bool = Field(default=True,` | `test_the_switch_is_off_by_default` |
| M24 | `src/probos/config_models/integrations.py` | `own_skills_context_enabled: bool = Field(default=False, strict=True,` | `own_skills_context_enabled: bool = Field(default=False,` | `test_the_switch_is_off_by_default` |
| control | `src/probos/cognitive/own_skills.py` | `Nothing here writes.` | `Nothing in here writes.` | none |

No mutant is slow.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 this slice | `test_ad1379_s3a_own_skill_record` |
| G2 chain | `test_ad632d_compose_handler`, `test_bf186_compose_standing_orders`, `test_bf1016_one_decision_per_think`, `test_bf1016_s2_compose_reads_the_decision`, `test_bf1016_s3_the_chain_compose_carries_the_decision`, `test_bf1062_s3b_chain_step_compositions_agent_overlay`, `test_bf1078_reused_observation_context`, `test_ad1347_s2_chain_tags`, `test_ad1421_s3_own_work_trace`, `test_bf922_output_grounding` |
| G3 single call | `test_ad1357_context_manifest`, `test_ad1421_s1_own_trace`, `test_ad1436_call_guidance`, `test_bf922_fallback_gate`, `test_ad1070_capability_suppression`, `test_ad700c_diagnostician_tier_routing`, `test_bf037_ontology_rendering` |
| G4 skills | `test_ad1379_s1_a_skill_says_whether_it_was_exercised`, `test_ad1379_s2_idleness_is_reported_in_shadow`, `test_ad596c_skill_bridge`, `test_ad625_comm_discipline`, `test_bf1062_s3_descriptions_and_profile_agent_overlay`, `test_bf1062_s4_department_and_rank_for_the_skill_loaders` |
| G5 config | `test_ad1270e1_config_facade`, `test_ad1270e2d_integrations_models`, `test_ad1185_config_profiles`, `test_ad1152_agentic_correlation`; also what `-k config_reference` selects |
| G6 censuses | `test_layer_boundaries`, `test_bf925_guard_names`, `test_ad680_public_runtime_api`, `test_ad1156_plan_mode_scope`, `test_ad1343_stop_seam_inventory`, `test_ad1375_s1a_conclusions_and_census`, `test_ad1248_slice_b`, `test_ad1270e2g_crew_models`, `test_ad1328_s1_policy_evaluation`, `test_ad1328_s2a_startup_and_doctor`, and what `-k "ad1346_admission"` selects |
| G7 ledger | your ledger group |

**Census: what moves.**

| Census | Why | Block |
|---|---|---|
| `tests/test_ad1270e1_config_facade.py` | the count of config fields, plus one | T-2 |
| `tests/test_ad1270e2d_integrations_models.py` | it lists each default of `CommunicationsConfig` | T-3 |
| `tests/test_ad1152_agentic_correlation.py` | a digest of the whole default `SystemConfig`; by the file's own rule a new default is asserted and taken out, and the golden stays | T-4 |
| `docs/development/config-profiles.yaml` | one flag | U-5 |
| `config-facade-baseline.yaml`, `config-reference.md` | one field | the generators |

**Census: what must not move, by changed source file.** I searched `tests/` for every scan of `src/probos` (`rglob`) and for each test that names a changed file, and read the filter of each scan as far as section 11 says. By that reading none flags the new code; G6 and the broad gate are the measurement.

| Source file | Tests that could flag it | Why they should not |
|---|---|---|
| `cognitive/own_skills.py` (new) | `test_layer_boundaries` (imports) | its one `probos` import is `probos.skill_framework`, a top-level module, for annotations |
| | `test_bf925_guard_names` (`getattr` with a default on `runtime`) | the five names are defined in `src`: `config`, `communications`, `own_skills_context_enabled`, `skill_service`, `skill_registry` |
| | `test_ad680_public_runtime_api` (private runtime access) | it reads public names only |
| | `test_ad1379_s1`, T14, and `test_ad1379_s2`, U12 (callers of `record_exercise`; setters of the decay report) | it calls neither |
| | `test_ad1375_s1a` (wall-clock reads) | it reads no clock |
| | the token scans (`"CommandPolicyGate"`, `"admission_service"`, `"Episode("`, `"dream_cycle"`, `"direct_message"`, `"gather("` and the like) | none of these tokens is in it |
| `cognitive/cognitive_agent.py` | `test_ad1343_stop_seam_inventory`, `test_ad1346_*`, `test_ad1156_plan_mode_scope`, `test_ad1270_boot_camp_*`, `test_ad1164`, `test_ad1204`, `test_ad590`, `test_ad591`, `test_ad584c`, `test_bf157`, `test_bf798` | they count named calls or look for named text; the four blocks add none of it and remove none |
| `cognitive/sub_tasks/compose.py` | none names it but `test_issue1419_failed_start_rollback`, in a docstring | |
| `config_models/integrations.py` | the three above; `test_bf_codebase_index_config_models` | that one looks for class names |

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check` (its baseline should not move: `CognitiveAgent` has its row already, and no class is added); the generators' `--check`; `gen_ad_ledger.py --check` (C2).

## 8. Implementation

Every added line is ASCII except U-K2's heading, which repeats the file's own.

### U-1: `src/probos/config_models/integrations.py` (one block)

SEARCH:
```python
    dream_interpretation_enabled: bool = False
```
REPLACE:
```python
    dream_interpretation_enabled: bool = False
    # AD-1379 S3a (#1945): prompt text only, yet it ships OFF: on, it would change both arms of the Captain's measured
    # run of #1929. He turns it on after that run.
    own_skills_context_enabled: bool = Field(default=False, strict=True, description=(
        "AD-1379: shows an agent the ship's record of its own skills when it replies in a conversation, in the Ward "
        "Room or on its own initiative: which skills have a use on record, and what kind of use, and which have "
        "none. At most 600 characters, no counts, dates or levels. Adds one read of the skill records for each "
        "prompt that is composed, and no model call. Off by default: nothing is read and the prompt is unchanged."
    ))
```

### U-2: new file `src/probos/cognitive/own_skills.py`

```python
"""AD-1379 S3a (#1945): the ship's record of an agent's own skills, as one short section of its system prompt.

An agent holds each core and role skill from its first day, whether it has used the skill or not. The section says
which skills have a use on record, and what kind of use, and which have none. It never says that the agent has not
done something: the record can miss a use.

``own_skills_section`` reads the records for each prompt. It does not touch ``agent._skill_profile``, the copy from
onboarding that the proficiency gate reads: a fresh copy there would change which skills load. Nothing here writes.

Layer: COGNITIVE. Imports the stdlib, and ``probos.skill_framework`` for annotations.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.skill_framework import AgentSkillRecord

__all__ = ["SECTION_MAX", "own_skills_section"]

logger = logging.getLogger(__name__)

#: Characters of the whole section, its heading included.
SECTION_MAX = 600
#: Characters of one skill's name.
_NAME_MAX = 60
#: ``ExerciseSource`` value -> the words the agent reads, in the order shown.
_SOURCE_WORDS = {"duty": "real work", "practice": "practice", "dream": "dreams"}
_NO_SOURCE = "source not on record"

_HEADING = "## Your Skill Record"
_INTRO = "The ship keeps this record; it is not your memory, and it can miss a use."
_USED = "Used, on record"
_UNUSED = "No use on record"
_RULE = "You may know about these; if asked, say that your record shows no use yet."


def _name(registry: Any, skill_id: str) -> str:
    """The skill's display name on one line, or its id when no definition is registered."""
    definition = registry.get_skill(skill_id) if registry is not None else None
    name = skill_id if definition is None else definition.name
    return " ".join(name.split())[:_NAME_MAX]


def _sources(record: AgentSkillRecord) -> str:
    """What the uses on record were."""
    tallies = record.exercise_sources
    words = [word for source, word in _SOURCE_WORDS.items() if source in tallies]
    if sum(tally["count"] for tally in tallies.values()) < record.exercise_count:
        words.append(_NO_SOURCE)
    return ", ".join(words)


def _line(label: str, shown: list[str], total: int) -> str:
    hidden = total - len(shown)
    return f"{label}: {', '.join([*shown, f"and {hidden} more"] if hidden else shown)}."


def _text(shown_used: list[str], used: int, shown_unused: list[str], unused: int) -> str:
    lines = [_HEADING, "", _INTRO]
    if used:
        lines.append(_line(_USED, shown_used, used))
    if unused:
        lines.append(f"{_line(_UNUSED, shown_unused, unused)} {_RULE}")
    return "\n".join(lines)


def _render(used: list[str], unused: list[str]) -> str:
    """The section within ``SECTION_MAX``, or "" with nothing to show. The longer list gives up its last entry first."""
    if not used and not unused:
        return ""
    shown_used, shown_unused = list(used), list(unused)
    while len(text := _text(shown_used, len(used), shown_unused, len(unused))) > SECTION_MAX:
        longer = shown_used if len(shown_used) > len(shown_unused) else shown_unused
        longer.pop()
    return text


async def own_skills_section(runtime: Any, agent_id: str) -> str:
    """The section for ``agent_id``'s next prompt, or "".

    "" while ``communications.own_skills_context_enabled`` is not ``True`` (then nothing is read), without a skill
    service, and without a record that is not suspended. An ``Exception`` gives "" and one warning, so that a prompt
    never fails for this text.
    """
    try:
        communications = getattr(getattr(runtime, "config", None), "communications", None)
        if getattr(communications, "own_skills_context_enabled", False) is not True:
            return ""
        service = getattr(runtime, "skill_service", None)
        if service is None:
            return ""
        profile = await service.get_profile(agent_id)
        registry = getattr(runtime, "skill_registry", None)
        used: list[str] = []
        unused: list[str] = []
        for held in (profile.role_skills, profile.acquired_skills, profile.pccs):
            for record in sorted(held, key=lambda item: item.skill_id):
                if record.suspended:
                    continue
                name = _name(registry, record.skill_id)
                if record.state == "exercised":
                    used.append(f"{name} ({_sources(record)})")
                else:
                    unused.append(name)
        return _render(used, unused)
    except Exception:
        logger.warning(
            "AD-1379: agent %s gets this prompt without its skill record: the record could not be read or shown",
            agent_id, exc_info=True,
        )
        return ""
```

### U-3: `src/probos/cognitive/cognitive_agent.py` (four blocks)

**1.** SEARCH:
```python
from probos.cognitive.live_call import LIVE_CALL_PARAM, VISUAL_FOLLOW_THROUGH_PARAM, live_call_block  # AD-1436
```
REPLACE:
```python
from probos.cognitive.live_call import LIVE_CALL_PARAM, VISUAL_FOLLOW_THROUGH_PARAM, live_call_block  # AD-1436
from probos.cognitive.own_skills import own_skills_section  # AD-1379 S3a
```

**2.** SEARCH:
```python
            if observation.get("intent") == "ward_room_notification":
                # BF (2026-05-11): When the notification is for a DM channel,
```
REPLACE:
```python
            # AD-1379 S3a (#1945): the agent's own skill record, read for this prompt; "" unless its switch is on.
            if own_skills := await own_skills_section(runtime, self.id):
                composed += f"\n\n{own_skills}"
            if observation.get("intent") == "ward_room_notification":
                # BF (2026-05-11): When the notification is for a DM channel,
```

**3.** SEARCH:
```python
        _own_work = await own_work_trace_for_prompt(self, observation)
        if _own_work:
            observation["_own_work_trace_context"] = "\n".join(_own_work)
```
REPLACE:
```python
        _own_work = await own_work_trace_for_prompt(self, observation)
        # AD-1379 S3a (#1945): the agent's own skill record, for COMPOSE of this execution; the ``finally`` removes it.
        # Both reads end before a key is set, so a cancelled read leaves neither key behind.
        own_skills = await own_skills_section(_rt, self.id)
        if _own_work:
            observation["_own_work_trace_context"] = "\n".join(_own_work)
        if own_skills:
            observation["_own_skills_context"] = own_skills
```

**4.** SEARCH:
```python
            observation.pop("_own_work_trace_context", None)
```
REPLACE:
```python
            observation.pop("_own_work_trace_context", None)
            observation.pop("_own_skills_context", None)
```

### U-4: `src/probos/cognitive/sub_tasks/compose.py` (one block)

SEARCH:
```python
        # AD-1347 S2: the agent-work tags, taught only while the Ship's Computer's service exists, so the prompt is
```
REPLACE:
```python
        # AD-1379 S3a (#1945): the agent's own skill record, in every mode; the text brings its own heading.
        own_skills = context.get("_own_skills_context", "")
        if own_skills:
            system_prompt += f"\n\n{own_skills}"
        # AD-1347 S2: the agent-work tags, taught only while the Ship's Computer's service exists, so the prompt is
```

### U-5: `docs/development/config-profiles.yaml` (three blocks; 1 and 2 stand on #1557's text; then its generator)

**1.** SEARCH:
```yaml
  measured_at_commit: AD-1335 (issue 1557) adds execution.build_sandbox_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1333 slice 2 (issue 1537); every other count is unchanged
    (that entry measured 466, 246, 220, 86 and 160)
```
REPLACE:
```yaml
  measured_at_commit: AD-1379 slice 3a (issue 1945) adds communications.own_skills_context_enabled, default-False and
    not armed by config/system.yaml, to the counts of AD-1335 (issue 1557); every other count is unchanged
    (that entry measured 467, 247, 220, 86 and 161)
```

**2.** SEARCH:
```yaml
  boolean_fields_reachable: 467
  default_false: 247
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 161
```
REPLACE:
```yaml
  boolean_fields_reachable: 468
  default_false: 248
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 162
```

**3.** SEARCH:
```yaml
- path: dm_agentic.shared_history_check_enabled
  kind: consent-gate
```
REPLACE:
```yaml
- path: communications.own_skills_context_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it changes what each crew member reads about its own skills
    before it replies (AD-1379 slice 3a, issue 1945), and it would change both arms of the Captain's measured run of
    issue 1929; arming it after that run is the Captain's decision. tests/test_ad1379_s3a_own_skill_record.py proves
    that a use recorded after the start is in the next prompt when it is on, and that nothing is read when it is off.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: dm_agentic.shared_history_check_enabled
  kind: consent-gate
```

### T-1: new file `tests/test_ad1379_s3a_own_skill_record.py`

```python
"""AD-1379 S3a (#1945): an agent reads, in its own prompt, which of its skills have a use on record.

Contract: prompts/ad-1379-s3a-an-agent-reads-which-of-its-skills-have-a-use-on-record.md. The prompt tests run a real
agent and, on the chain, the real executor and COMPOSE handler; QUERY and ANALYZE are stand-ins, and so is the model,
which keeps the requests it gets. ``own_skills`` is imported inside the tests, so the file also collects without it.
"""

from __future__ import annotations

import contextlib
import logging
import re
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.skill_bridge import SkillBridge
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import ComposeHandler
from probos.config import CommunicationsConfig
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ExerciseSource,
    ProficiencyLevel,
    SkillProfile,
    builtin_skill_definitions,
)
from tests.test_ad1357_context_manifest import AGENT_ID, _agent, _OneReply, _runtime

_KEY = "_own_skills_context"
_LOGGER = "probos.cognitive.own_skills"
_TOP = (
    "## Your Skill Record\n\n"
    "The ship keeps this record; it is not your memory, and it can miss a use.\n"
)
_HEADING = "## Your Skill Record"
_RULE = "You may know about these; if asked, say that your record shows no use yet."
_PATHS = ["dm", "ward-room", "proactive", "ward-room-chain", "proactive-chain"]


# -- the text ----------------------------------------------------------------------------------------------------


def _record(skill_id: str, uses: int = 0, sources: dict[str, int] | None = None, **fields: Any) -> AgentSkillRecord:
    return AgentSkillRecord(
        agent_id=AGENT_ID, skill_id=skill_id, exercise_count=uses,
        exercise_sources={name: {"count": count, "last": 1.0} for name, count in (sources or {}).items()}, **fields,
    )


async def _section(profile: SkillProfile | None, *, registry: Any = None) -> str:
    """The section for one profile, with the switch on; no profile means no skill service."""
    from probos.cognitive.own_skills import own_skills_section

    async def get_profile(agent_id: str) -> SkillProfile | None:
        assert agent_id == AGENT_ID
        return profile

    return await own_skills_section(
        SimpleNamespace(
            config=SimpleNamespace(communications=CommunicationsConfig(own_skills_context_enabled=True)),
            skill_service=None if profile is None else SimpleNamespace(get_profile=get_profile),
            skill_registry=registry,
        ),
        AGENT_ID,
    )


_USED = [_record("communication", 2, {"duty": 2}), _record("notebook-quality", 1, {"practice": 1})]
_UNUSED = [_record("audit_procedures"), _record("threat_analysis")]


@pytest.mark.parametrize(
    ("profile", "lines"),
    [
        (
            SkillProfile(AGENT_ID, pccs=_USED),
            "Used, on record: Communication (real work), Notebook Analytical Quality (practice).",
        ),
        (
            SkillProfile(AGENT_ID, role_skills=_UNUSED),
            f"No use on record: Audit Procedures, Threat Analysis. {_RULE}",
        ),
        (
            SkillProfile(AGENT_ID, pccs=_USED, role_skills=_UNUSED),
            "Used, on record: Communication (real work), Notebook Analytical Quality (practice).\n"
            f"No use on record: Audit Procedures, Threat Analysis. {_RULE}",
        ),
    ],
    ids=["only-used", "only-unused", "mixed"],
)
async def test_the_section_is_exactly(profile: SkillProfile, lines: str) -> None:
    registry = SimpleNamespace(get_skill={item.skill_id: item for item in builtin_skill_definitions()}.get)

    section = await _section(profile, registry=registry)

    assert section == _TOP + lines
    assert not is_capability_gap(section)  # a reply that repeats it is not read as a missing capability


@pytest.mark.parametrize(
    ("uses", "sources", "words"),
    [
        (1, {"duty": 1}, "real work"),
        (1, {"practice": 1}, "practice"),
        (2, {"dream": 2}, "dreams"),
        (3, {}, "source not on record"),
        (3, {"dream": 1, "duty": 1}, "real work, dreams, source not on record"),
    ],
)
async def test_a_use_says_what_it_was(uses: int, sources: dict[str, int], words: str) -> None:
    profile = SkillProfile(AGENT_ID, pccs=[_record("sensors", uses, sources)])

    assert await _section(profile) == f"{_TOP}Used, on record: sensors ({words})."


async def test_every_source_has_a_word_of_its_own() -> None:
    shown = {
        await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors", 1, {source.value: 1})]))
        for source in ExerciseSource
    }

    assert len(shown) == len(ExerciseSource)
    assert not [section for section in shown if "sensors ()" in section]


@pytest.mark.parametrize("case", ["no-runtime", "no-service", "no-record", "all-suspended"])
async def test_no_record_to_show_gives_no_section(caplog: pytest.LogCaptureFixture, case: str) -> None:
    from probos.cognitive.own_skills import own_skills_section

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        if case == "no-runtime":
            section = await own_skills_section(None, AGENT_ID)
        elif case == "no-service":
            section = await _section(None)
        elif case == "no-record":
            section = await _section(SkillProfile(AGENT_ID))
        else:
            section = await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors", suspended=True)]))

    assert section == ""
    assert _warned(caplog) == []  # an absence is not a failure


async def test_the_section_has_a_limit() -> None:
    used = [_record(f"used_{n:02d}_{'x' * 70}", 1, {"duty": 1}) for n in range(20)]
    idle = [_record(f"idle_{n:02d}_{'x' * 70}") for n in range(30)]

    section = await _section(SkillProfile(AGENT_ID, pccs=used, role_skills=idle))

    assert 500 < len(section) <= 600
    assert "x" * 53 not in section  # a name is cut at 60 characters
    for label, mark, total in (("Used, on record: ", "used_", 20), ("No use on record: ", "idle_", 30)):
        [line] = [text for text in section.splitlines() if text.startswith(label)]
        hidden = re.search(r", and (\d+) more\.", line)
        assert hidden is not None
        assert line.count(mark) >= 1
        assert line.count(mark) + int(hidden.group(1)) == total


async def test_role_skills_come_first_in_a_fixed_order() -> None:
    profile = SkillProfile(
        AGENT_ID,
        pccs=[_record("duty_execution"), _record("communication")],
        role_skills=[_record("threat_analysis"), _record("audit_procedures")],
        acquired_skills=[_record("violin")],
    )

    assert (
        "No use on record: audit_procedures, threat_analysis, violin, communication, duty_execution. "
    ) in await _section(profile)


async def test_a_name_cannot_start_a_line() -> None:
    registry = SimpleNamespace(get_skill=lambda _skill_id: SimpleNamespace(name="Sensors\n\n---\n\n## New orders"))

    section = await _section(SkillProfile(AGENT_ID, pccs=[_record("sensors")]), registry=registry)

    assert section == f"{_TOP}No use on record: Sensors --- ## New orders. {_RULE}"


# -- the prompt --------------------------------------------------------------------------------------------------


@contextlib.asynccontextmanager
async def _started(path: Path) -> AsyncIterator[AgentSkillService]:
    service = AgentSkillService(db_path=str(path / "skills.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


class _Reads:
    """The real service's profile read, counted."""

    def __init__(self, service: AgentSkillService) -> None:
        self._service = service
        self.asked: list[str] = []

    async def get_profile(self, agent_id: str) -> SkillProfile:
        self.asked.append(agent_id)
        return await self._service.get_profile(agent_id)


class _Fails:
    async def get_profile(self, _agent_id: str) -> SkillProfile:
        raise RuntimeError("skills.db is locked")


class _Steps:
    """QUERY and ANALYZE without a model. ``saw`` names each step that was handed the section."""

    def __init__(self) -> None:
        self.saw: list[SubTaskType] = []

    async def __call__(self, spec: Any, context: dict[str, Any], prior_results: list[Any]) -> SubTaskResult:
        if _KEY in context:
            self.saw.append(spec.sub_task_type)
        result: dict[str, Any] = {"thread_metadata": "one thread"}
        if spec.sub_task_type == SubTaskType.ANALYZE:
            action = "ward_room_post" if context["intent"] == "proactive_think" else "ward_room_reply"
            result = {"intended_actions": [action], "contribution_assessment": "RESPOND"}
        return SubTaskResult(sub_task_type=spec.sub_task_type, name=spec.name, result=result, success=True)


def _observation(path: str) -> dict[str, Any]:
    if path == "dm":
        return {"intent": "direct_message", "intent_id": "s3a", "params": {"text": "What are you good at?"}}
    if path == "task":
        return {"intent": "inspect_relay", "intent_id": "s3a", "params": {}}
    if path.startswith("proactive"):
        return {"intent": "proactive_think", "intent_id": "s3a", "context": "Ship status.", "params": {}}
    return {
        "intent": "ward_room_notification",
        "intent_id": "s3a",
        "context": "The relay drifted twice.",
        "params": {
            "thread_id": "t-1", "channel_name": "Medical", "is_dm_channel": False, "title": "Relay drift",
            "author_id": "captain", "author_callsign": "Captain", "was_mentioned": True,
        },
    }


class _Rig:
    """One agent, its skill service, a model that keeps each request, and the chain's executor."""

    def __init__(self, service: Any, *, on: bool = True) -> None:
        self.runtime = _runtime(skill_service=service, skill_registry=None)
        self.runtime.config.communications.own_skills_context_enabled = on
        self.model = _OneReply("Acknowledged.")
        self.steps = _Steps()
        self.agent: Any = _agent(self.runtime, self.model)
        executor = SubTaskExecutor(config=None)
        executor.register_handler(SubTaskType.QUERY, self.steps)
        executor.register_handler(SubTaskType.ANALYZE, self.steps)
        executor.register_handler(SubTaskType.COMPOSE, ComposeHandler(llm_client=self.model, runtime=self.runtime))
        self.agent.set_sub_task_executor(executor)

    async def prompt(self, path: str) -> str:
        """The system prompt of the one model call that writes this path's reply."""
        observation = _observation(path)
        before = len(self.model.requests)
        if path.endswith("-chain"):
            await self.agent._execute_chain_with_intent_routing(observation)
        else:
            await self.agent._decide_via_llm(observation)
        [request] = self.model.requests[before:]  # premise: the path reached its one call
        assert _KEY not in observation  # a later run on this observation does not find it
        return request.system_prompt


def _warned(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [item.getMessage() for item in caplog.records if item.name == _LOGGER and item.levelno >= logging.WARNING]


async def test_a_suspended_skill_is_left_out(tmp_path: Path) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        await service.acquire_skill(AGENT_ID, "writing")
        await service.suspend_skill(AGENT_ID, "sensors")
        section = await _section(await service.get_profile(AGENT_ID))

    assert section == f"{_TOP}No use on record: writing. {_RULE}"


@pytest.mark.parametrize("path", _PATHS)
async def test_a_reply_prompt_shows_the_record(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        await service.record_exercise(AGENT_ID, "sensors", source="duty")
        reads = _Reads(service)
        rig = _Rig(reads)
        prompt = await rig.prompt(path)

    assert prompt.count(f"\n\n{_TOP}Used, on record: sensors (real work).") == 1
    assert prompt.count(_HEADING) == 1
    assert reads.asked == [AGENT_ID]
    assert rig.steps.saw == []


@pytest.mark.parametrize("path", ["dm", "proactive-chain"])
async def test_a_use_after_start_is_in_the_next_prompt(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        rig = _Rig(service)
        rig.agent._skill_profile = await service.get_profile(AGENT_ID)  # as onboarding leaves it
        before = await rig.prompt(path)

        skill = SimpleNamespace(name="scan-well", skill_id="sensors")
        await SkillBridge(None, None, service).record_skill_exercise(AGENT_ID, skill)
        after = await rig.prompt(path)

    assert "No use on record: sensors." in before and "Used, on record" not in before
    assert "Used, on record: sensors (real work)." in after and "No use on record" not in after


@pytest.mark.parametrize("path", ["dm", "ward-room-chain"])
async def test_the_gate_keeps_the_profile_it_was_given(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        rig = _Rig(service)
        given = await service.get_profile(AGENT_ID)
        rig.agent._skill_profile = given
        await service.update_proficiency(AGENT_ID, "sensors", ProficiencyLevel.APPLY)
        bridge = SkillBridge(None, None, service)
        skill = SimpleNamespace(name="scan-well", skill_id="sensors", min_proficiency=3)
        assert bridge.check_proficiency_gate(AGENT_ID, skill, await service.get_profile(AGENT_ID))  # a fresh one opens it

        assert _HEADING in await rig.prompt(path)

        assert rig.agent._skill_profile is given
        assert not bridge.check_proficiency_gate(AGENT_ID, skill, rig.agent._skill_profile)


@pytest.mark.parametrize("path", _PATHS)
async def test_a_failed_read_leaves_the_prompt_as_it_was(caplog: pytest.LogCaptureFixture, path: str) -> None:
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        prompt = await _Rig(_Fails()).prompt(path)

    assert _warned(caplog) == [
        f"AD-1379: agent {AGENT_ID} gets this prompt without its skill record: the record could not be read or shown"
    ]
    assert prompt == await _Rig(None).prompt(path)


@pytest.mark.parametrize("path", _PATHS)
async def test_with_the_switch_off_nothing_is_read(tmp_path: Path, path: str) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        reads = _Reads(service)
        prompt = await _Rig(reads, on=False).prompt(path)

    assert reads.asked == []
    assert prompt == await _Rig(None).prompt(path)
    assert _HEADING not in prompt


async def test_a_task_prompt_does_not_show_it(tmp_path: Path) -> None:
    async with _started(tmp_path) as service:
        await service.acquire_skill(AGENT_ID, "sensors")
        reads = _Reads(service)
        prompt = await _Rig(reads).prompt("task")

    assert _HEADING not in prompt
    assert reads.asked == []


def test_the_switch_is_off_by_default() -> None:
    assert CommunicationsConfig().own_skills_context_enabled is False
    with pytest.raises(ValidationError):
        CommunicationsConfig(own_skills_context_enabled="yes")
```

### T-2: `tests/test_ad1270e1_config_facade.py` (one block; stands on #1557's count)

SEARCH:
```python
    assert counts["field_definitions"] == 1943  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1379 S3a (#1945) adds CommunicationsConfig.own_skills_context_enabled (1943 -> 1944).
    assert counts["field_definitions"] == 1944  # AD-1206 intentionally adds github_repository.
```

### T-3: `tests/test_ad1270e2d_integrations_models.py` (one block)

SEARCH:
```python
        "dream_interpretation_enabled": False,
```
REPLACE:
```python
        "dream_interpretation_enabled": False,
        "own_skills_context_enabled": False,  # AD-1379 S3a (#1945)
```

### T-4: `tests/test_ad1152_agentic_correlation.py` (one block; the golden file does not change)

SEARCH:
```python
    assert config["dreaming"].pop("skill_decay_shadow_enabled") is False
```
REPLACE:
```python
    assert config["dreaming"].pop("skill_decay_shadow_enabled") is False
    # AD-1379 S3a (#1945) adds the switch of the agent's own skill record after this capture. Off, nothing is read and
    # no prompt changes.
    assert config["communications"].pop("own_skills_context_enabled") is False
```

### U-K1: `PROGRESS.md` (C2; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1945 (YYYY-MM-DD), AD-1379 slice 3a -- an agent can read which of its skills have a use on record. #1945 stays open.**
- **Why.** An agent holds each core and role skill from its first day. Its record says whether a skill was ever used, but only the API showed that.
- **Change.** With `communications.own_skills_context_enabled` on, the prompt of a direct message, a Ward Room reply and a proactive think gets a section of at most 600 characters: skills with a use on record and what kind, and skills with none. The records are read for each prompt. The profile that the proficiency gate reads does not change.
- **Off by default.** On, it would change both arms of the Captain's measured run of #1929. He turns it on after that run.
- **Shown by.** `tests/test_ad1379_s3a_own_skill_record.py`.
- **Next on #1945.** Slice 3b (a drill that gives a role skill its first use), slice 3c (proof) and the Captain's ruling on decay.

```

### U-K2: `DECISIONS.md` (C2; the top of Era V; the heading line is the file's own and is not ASCII)

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### #1945 -- AD-1379 slice 3a: an agent's view of its skills says what the record shows, not what it has done (YYYY-MM-DD, #1945)
- **The wording.** "Used, on record" and "No use on record", and that the record can miss a use. It never says that the agent has not done something: most work of a role skill leaves no record today. This replaces the wording decided earlier, "I have not done it yet".
- **Read for each prompt, beside the cached profile.** The proficiency gate reads the profile from onboarding. A fresh one there would change which skills load, so the section has a read of its own.
- **Added after composition, in a module of its own.** The shared composition of standing orders keeps its signature and its other callers.
- **Off by default, for a measurement.** The switch waits for the Captain's run of #1929.
- **Rejected.** Levels, counts and dates in the text (the prompt would change with each use), and a tool that the agent must think to call.

```

## 9. Acceptance criteria

1. T-1 passes on C1; on the red-before tree its cases are as section 5 says.
2. G1 to G7 pass; only the three files of section 7's census changed among existing tests.
3. Each mutant of section 6 is killed by its tests, and the control survives.
4. The repository checks of section 7 pass, and `architecture-baseline.yaml` does not move.
5. Nothing in `src` outside `agent_onboarding.py` assigns `agent._skill_profile`.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
7. #1945 stays open.

**What this does not change:** `compose_instructions`, `get_step_instructions`, the step router, the skill records and who writes them, levels, the gate, the `Your skills:` line, the API, the UI, `config/system.yaml`.

## 10. Verified Against Codebase (2026-12-29, `G:\tmp\arch-oracle-1532`, Read and Grep)

```
src/probos/skill_framework.py
  607-611 ExerciseSource   625-646 one bad tally refuses them all   688 exercise_sources   708-714 state
  744-764 SkillProfile and its three lists   1104 builtin_skill_definitions   1377 get_skill, from memory
  1622-1651 record_exercise   1753-1774 get_profile, one SELECT; no definition -> acquired   1803 suspend_skill
src/probos/agent_onboarding.py              269-277 the cached profile
src/probos/cognitive/skill_bridge.py        139-182 the gate reads the profile it is handed   186-223 record_skill_exercise
src/probos/cognitive/cognitive_agent.py
  35 the import   4219 runtime   4366 the three conversation intents   4374-4394 a recreation move   4395-4407 the
  conversation branch   4409 the anchor of block 2   4676-4685 a task   4687 the anchor of M21   4744 the agentic turn
  sends the same composed text   6451-6470 _execute_sub_task_chain   6501 _rt   6533-6570 AD-1421's read, key and
  finally   6817-6841 the triage runs on the executor, not through that method   6943 phase 2 goes through it
  8177, 8191 a probe records practice   11946-11950 the "Your skills:" line
src/probos/cognitive/sub_tasks/compose.py   613-617 three modes   685-705 the builder's prompt, then the request
src/probos/cognitive/sub_task.py            613-616 a key that starts with "_" passes the context filter
  309-314 a step that is not required needs no handler
src/probos/cognitive/standing_orders.py     358-392 and 449-565: not changed
src/probos/cognitive/decomposer.py          53-60 the phrases of a capability gap; none is in the text
src/probos/proactive.py                     2574-2585 the same read on each cycle, no time limit
src/probos/runtime.py                       1230-1231, 3600-3601 skill_registry, skill_service
src/probos/config_models/integrations.py    456-557 CommunicationsConfig; its last field is the anchor of U-1
docs/development/config-profiles.yaml       15-25 the counts before #1557   618-639 two consent-gate rows
prompts/ad-1335-...md (draft)               U-15 and T-7: the counts that U-5 and T-2 stand on
tests/test_ad1357_context_manifest.py       60-72 _OneReply   122-132 _runtime   135-144 _agent
tests/test_ad1421_s3_own_work_trace.py      98-149 the same chain path with stand-ins for QUERY and ANALYZE
```

## 11. Absence Verified (2026-12-29, the same tree, Grep)

| Claim | Run | Found | Holds |
|---|---|---|---|
| The new names are free | `own_skills`, `_own_skills`, `OWN_SKILLS` in `*.py`, `*.md`, `*.yaml`, `*.ts`, `*.tsx` | nothing | yes |
| No chain step reads the `skill_profile` entry of `context_parts` | `skill_profile` in `src` | the producer `proactive.py:2583`; one reader, `cognitive_agent.py:11947`, in the single-call message; the chain's `_skill_profile` is the cached object | yes |
| `context_parts` has a reader in `sub_tasks/` (my consult said none) | `context_parts` there, counted | 1, in `analyze.py`; it is no `skill_profile` read, by the row above | corrected |
| No test pins the producer of the `Your skills:` line | `Your skills`, `skill_summary`, `"skill_profile"` in `tests` | `test_bf037_ontology_rendering.py:92-110` (the renderer), `test_bf186_compose_standing_orders.py:170` (the argument of composition) | yes, for these names |
| Onboarding is the one writer of `agent._skill_profile` | `skill_profile` in `src` | assignments at `agent_onboarding.py:275`, `:277`; else reads, and the key `observation["_skill_profile"]` | yes |
| `cognitive_agent.py` reads no `skill_service` today | `skill_service` in that file | nothing | yes: the reads that T-1 counts are this slice's |
| Three existing tests pin the defaults that move | the fields next to it (`dream_interpretation_enabled`, `room_awareness_enabled`, `recall_interpretation_enabled`) in `tests`; and the files that `5ca68886d` changed for one new flag | `test_ad1270e2d:184-186`; the others build the model or a stand-in with chosen values. That commit changed `test_ad1152`, `test_ad1270e1` and its own model test | yes |
| No scan of `src/probos` flags the new code | `rglob` in `tests`, with the lines after each hit | token and call scans; none of their tokens is in U-1 to U-4 | by reading, in part: I read the filter lines after each hit, not each test whole. G6 and the broad gate run them |
| No file of #1557 is a product file here | the block list of its contract | `operations.py`, `command_gate.py`, `container_sandbox.py`, `build_sandbox.py`, `copilot_adapter.py`, `build_queue.py`, `build_dispatcher.py`, `routers/build.py`, `finalize.py` | yes |

## 12. Prior Art and Blind Spots

**Internal.** AD-1421 (the own trace: a record of the ship in the agent's prompt, one guard, one warning) is the pattern followed. AD-1378's honest framing asks for the same tone. A count of `skill` over `docs/research` gave 30 files; I read none of them for this slice, so I do not claim that none bears on it.

**External** (two searches; results read from the search summaries, not from the papers). In `reference-projects.md`, against 2026-12-29, the rows Hermes Agent, AgentSkills.io and MCP Apps look overdue; none was examined: considered, deferred.
- [Do Large Language Models Know What They Are Capable Of?](https://iclr.cc/virtual/2026/poster/10010686) (ICLR 2026): every model tested was overconfident about its own success, and some, not all, became less so when they saw their earlier outcomes in context. Absorbed as support for putting the record in the prompt. It also says that a record alone need not be enough.
- [MUSE](https://arxiv.org/html/2411.13537v2): a learned estimate of success for a task, from past experience. Rejected here: a model to train, for a line of text.

**Blind spots.**
- **She may become too modest.** Most role skills show no use, so the section could make an officer hedge about her own work. "It can miss a use" and "if asked" are the answer in the text; whether it is enough is a question for a run with the switch on.
- **Slice 3b changes what this shows.** Until something records role work, the second line stays long.
- **A probe can change the section** (2.1). Any later A/B with the switch on must start both arms from the same skill records.
- Considered, deferred: the same text for tasks; for EVALUATE, so that it judges with the same record.

## 13. Text for GitHub

**Pull request paragraph:**

> An agent can now read, in its own prompt, which of its skills have a use on record (AD-1379 slice 3a, #1945). With `communications.own_skills_context_enabled`, the prompt of a direct message, a Ward Room reply and a proactive think gets a section of at most 600 characters: the skills with a use on record and what kind of use, and the skills with none. The text says that the record can miss a use, and never that the agent has not done something. The records are read for each prompt, so a use shows on the next turn; the profile that the proficiency gate reads is not touched. A read that fails gives no section and one warning. The switch is off by default, because on it would change both arms of the Captain's measured run of #1929; off, nothing is read and no prompt changes. Refs #1945, which stays open.

**Comment for #1945 (after the merge):**

> Slice 3a is on main. An agent's own view of its skills is built, and off by default: `communications.own_skills_context_enabled`. **For the Captain:** turn it on after your measured run of #1929, not before, since it adds a section to the prompts of both arms; and because a probe can itself record a practice use, start any later comparison of two arms from the same skill records. The wording I had recorded for this slice ("I have not done it yet") is replaced: the section says "No use on record" and that the record can miss a use, because most role work leaves no record today.
>
> **What stays open:** slice 3b (one drill that gives a role skill its first use on record), slice 3c (`proven`, bound to the model and the test, added to the same section) and your ruling on decay after about 30 active days of shadow reports.

**Comment for #1929 (after the merge):**

> For your measured run: AD-1379 slice 3a (#1945) is on main and off. Leave `communications.own_skills_context_enabled` off until the run is done; it adds a section about the agent's skills to its prompts.

## 14. Review brief: properties to verify

1. With the switch off, nothing is read and the system prompt of each of the five paths is what it is without a skill service.
2. `agent._skill_profile` is never assigned by this change, and the proficiency gate gives the same answer before and after a prompt that shows the section.
3. A use recorded through the skill bridge after the start is in the next system prompt, on the single call and on the chain.
4. Each composed reply prompt makes one profile read. The triage of the chain and a task make none.
5. The section is at most 600 characters whatever the names and the number of skills, and the loop that shortens it ends: with names of at most 60 characters, one entry in each list always fits.
6. The text never says that the agent has not done something, and "and N more" counts exactly what is left out.
7. An exception in the read or the rendering gives no section and one warning; a cancellation passes through.
8. `_own_skills_context` is gone from the observation when the chain returns, and no `await` stands between setting it (or AD-1421's key) and the `try` whose `finally` removes both.
9. `standing_orders.py`, `skill_framework.py`, `skill_bridge.py` and `proactive.py` are byte-identical to the base.
10. Only the three existing test files of section 7 change, by the lines shown.
