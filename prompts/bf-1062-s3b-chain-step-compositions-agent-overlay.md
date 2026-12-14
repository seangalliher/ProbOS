# BF-1062 slice 3b: the six chain-step compositions follow the Captain's per-agent skill switch (#2150)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Owning issue:** #2150 (OPEN). Severity **Medium**, inside the Delegated AD Execution envelope (decision: #2150 comment 7689239189, Option D). This is slice 3's follow-up F1 (`prompts/bf-1062-s3-descriptions-and-profile-agent-overlay.md` section 15).
**Base read:** scratch `b85590403` = main `aa64f7df` + BF-1061's three commits (#2146) + the emits of slices 1, 2 and 3, each laid as a commit. Every anchor below is against that tree. Slice 3 must be merged (or be the base) first: this slice relies on `get_step_instructions(..., agent_id=)` (S3 P-SO-1/P-SO-2) and its tests import S3's and S2's test helpers.
**Number:** none allocated (a slice of BF-1062). `prompts/bf-1062-s3b*` and `tests/test_bf1062_s3b*` did not exist before this file (section 9).
**Status:** ready to build after slice 3. **Estimated tests:** 4 new functions, 14 collected cases, in `tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py`.
**Files changed:** `src/probos/cognitive/sub_tasks/analyze.py`, `src/probos/cognitive/sub_tasks/compose.py`, `docs/development/capability-affordance-layer.md` (lines 196-198 only), the new test file. Slice 4 touches neither `analyze.py` nor `compose.py`, and edits the doc's lines 187-189 only, so the two slices apply in either order.

## 1. Problem

A communication chain composes its ANALYZE and COMPOSE system prompts through `get_step_instructions` at six sites. None passes the agent id, so their `<available_skills>` block lists the department and rank defaults, not the skills the Captain's switch allows for this crew member:

| Site | Builder | Mode key |
|---|---|---|
| `analyze.py:63-70` | `_build_thread_analysis_prompt` | `thread_analysis` (`analyze.py:545`) |
| `analyze.py:245-252` | `_build_situation_review_prompt` | `situation_review` (`:546`) |
| `analyze.py:474-481` | `_build_dm_comprehension_prompt` | `dm_comprehension` (`:547`) |
| `compose.py:81-88` | `_build_ward_room_compose_prompt` | `ward_room_response` (`compose.py:603`) |
| `compose.py:201-208` | `_build_dm_compose_prompt` | `dm_response` (`:604`) |
| `compose.py:244-251` | `_build_proactive_compose_prompt` | `proactive_observation` (`:605`) |

After slice 3 `get_step_instructions` forwards `agent_id` to `compose_instructions` (`standing_orders.py:366,386`), which passes it to `get_descriptions` (tier 7). So each site needs one line.

**Where the id comes from (read, not assumed).** The handlers read the chain context, which is the observation `CognitiveAgent` fills before it runs a chain:
- `_execute_sub_task_chain` sets `observation["_agent_id"] = self.id` (`cognitive_agent.py:6281`) and again `= getattr(self, 'id', '') or getattr(self, 'agent_type', '')` (`:6314`);
- `_execute_chain_with_intent_routing` does the same at `:6448` and `:6489`.
- Every `SubTaskExecutor.execute` call in `src` found by `git grep -n -E '(self\._sub_task_executor|self\._executor)\.execute\(' -- src` is one of these two methods, a one-step chain they start on the same observation (`cognitive_agent.py:5989, 6056, 6337, 6591, 6806`; section 9), or the predictive-branching executor (`predictive_branching/executor.py:94`, AD-633). That last call passes no `agent_id`, a required keyword-only argument of `SubTaskExecutor.execute`, so `execute` raises `TypeError` when it is called, before any handler runs; `SpeculationExecutor.dispatch` catches it (`predictive_branching/executor.py:95-100`), logs a warning and returns `None`. The call never reaches the ANALYZE or COMPOSE handlers today, it predates BF-1062 and this slice does not touch it (recorded as a follow-up). The ANALYZE and COMPOSE handlers are registered in `startup/finalize.py:6333,6339` and reached through the other five calls.
- The executor's per-step filter keeps every key that starts with `_` (`sub_task.py:613-617`), so `_agent_id` reaches every handler, `context_keys` or not.

**The agent-type fallback.** `getattr(self, 'id', '') or getattr(self, 'agent_type', '')` would put a type string in `_agent_id` if `id` were empty. It cannot be empty for a constructed agent: `BaseAgent.__init__` sets `self.id = kwargs.pop("agent_id", None) or uuid.uuid4().hex` (`substrate/agent.py:47`). If a caller blanked it after construction, the overlay would look up switch rows under the type string. The switch route writes rows only under a registry key (`routers/agents.py:1842` resolves `runtime.registry.get(agent_id)`), so it finds none unless some agent's id equals a type string. The answer is then the defaults, today's output. **Decision: no guard in the six calls.** A guard would need the registry to tell an id from a type, and the handler has no registry. The calls pass `context.get("_agent_id") or None`: a missing or empty id becomes `None`, which takes `get_descriptions`' unchanged branch (`skill_catalog.py:476-477`).

**Can a handler run with no `_agent_id`?** Not through `src`: both chain methods set it before `execute` (above). A test or a future caller that hands a handler a context without the key gets `None`, the unchanged branch, and **today's output**. T-N1 pins that.

## 2. Solution

At each of the six sites, add `agent_id=context.get("_agent_id") or None,` to the `get_step_instructions` call. Nothing else changes.

**Heavier designs rejected (one line each):**
- Resolving the id inside `get_step_instructions` from a context object: that would change a public signature S3 just settled, and the six sites would still need editing.
- A shared `_step_kwargs(context)` helper for the six calls: it would add a new module surface for one keyword; the AST test already holds the six sites together.
- Guarding against a type-string id: the fallback cannot fire for a constructed agent, and if it did it would answer the defaults (section 1).

## 3. Decisions

- **D1.** The keyword value is `context.get("_agent_id") or None` at all six sites, identical, so the AST test pins one string.
- **D2.** No department is passed. The six sites resolve department as today, inside `compose_instructions` (`standing_orders.py:484`, the static map). Their rank still comes from `_agent_rank`, which slice 4 changes in `cognitive_agent.py`.
- **D3.** Degrade: no new handler. A grant-read failure is caught inside `_admit_for_agent`, logged at warning, and answers the defaults (S2 D5). Any other catalog exception propagates as today.
- **D4.** Severity Medium, in the envelope. An existing control takes effect on more readers.

## 4. Consumers

| Consumer | Effect |
|---|---|
| ANALYZE (`thread_analysis`, `situation_review`, `dm_comprehension`) and COMPOSE (`ward_room_response`, `dm_response`, `proactive_observation`) system prompts | `<available_skills>` lists the agent's effective set |
| `tests/test_bf186_compose_standing_orders.py:133-249`, `tests/test_bf189_chain_memory_context.py:160-221` | patch `get_step_instructions` with mocks and read `call_args` kwargs by name; one more keyword does not change those reads (section 9) |
| `tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py`, slices 1 and 2 | unchanged |

## 5. Tests

New file `tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py`. Rig: S3's `_rig` (AD-983b's runtime: real DB-less `SkillGrantStore`, real `CognitiveSkillCatalog` over `SKILL.md` on disk) and S3's `_wire_standing_orders` (the catalog wired as `runtime.py` does; directive store, billet registry and step router set to `None`). The switch runs through the real route (`s2._switch`). Each builder is called directly with a chain context, through the real `get_step_instructions` with **no patch**. Its skills are read from the `<skill name="...">` lines (S3's `_listed`). Agent type `scout` (science by `_AGENT_DEPARTMENTS`), so the defaults are S3's `all-note, sci-note, science-skill`.

| # | Test | Red at base `b85590403`? Fails with |
|---|---|---|
| T-H1 | `test_each_step_composition_follows_the_switch[<mode>]` (6 cases: the six mode keys) | red, each: `AssertionError`, `['all-note', 'sci-note', 'science-skill'] == ['all-note', 'sci-note']` at the post-switch assert (the premise passes at base) |
| T-H2 | `test_the_six_step_compositions_pass_the_agent_id` | red: `AssertionError` on the first call: `None == "context.get('_agent_id') or None"` |
| T-N1 | `test_without_an_agent_id_each_step_composition_answers_as_before[<mode>]` (6 cases) | **green** by construction, guarding D1's `None` branch |
| T-H0 | `test_the_builders_are_the_six_this_slice_names` | **green**: pins the six mode keys the parametrization covers |

**Red-first expectation:** 4 functions, 14 collected cases: 7 red (6 T-H1 cases and T-H2), 7 green (6 T-N1 cases and T-H0). A red elsewhere, an error in the rig, or a different count is a finding to report, not something to adjust.

**Focused command** (after the slice; the worktree's `src` must come first on the path, see section 10):

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py tests/test_bf186_compose_standing_orders.py tests/test_bf189_chain_memory_context.py tests/test_ad645_composition_briefs.py tests/test_ad644_phase1_duty_context.py -q -n 0
```

## 6. Implementation

Each SEARCH occurs exactly once in its base file. Files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/cognitive/sub_tasks/analyze.py`

**P-AN-1** (`:68-71`, thread analysis)

SEARCH:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
    )
    system_prompt += (
        "\n\nYour task is to ANALYZE the following content. Do NOT compose a response.\n"
```

REPLACE:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )
    system_prompt += (
        "\n\nYour task is to ANALYZE the following content. Do NOT compose a response.\n"
```

**P-AN-2** (`:250-254`, situation review)

SEARCH:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
    )
    system_prompt += (
        "\n\nYour task is to ASSESS the current situation. Do NOT compose a response.\n"
```

REPLACE:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )
    system_prompt += (
        "\n\nYour task is to ASSESS the current situation. Do NOT compose a response.\n"
```

**P-AN-3** (`:479-483`, DM comprehension)

SEARCH:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
    )
    system_prompt += (
        "\n\nYour task is to UNDERSTAND the following direct message. Do NOT compose\n"
```

REPLACE:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )
    system_prompt += (
        "\n\nYour task is to UNDERSTAND the following direct message. Do NOT compose\n"
```

### Section 2: `src/probos/cognitive/sub_tasks/compose.py`

**P-CO-1** (`:86-90`, Ward Room)

SEARCH:
```python
        agent_rank=agent_rank,
        skill_profile=skill_profile,
    )

    # AD-649: Communication context and register adaptation
```

REPLACE:
```python
        agent_rank=agent_rank,
        skill_profile=skill_profile,
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )

    # AD-649: Communication context and register adaptation
```

**P-CO-2** (`:206-210`, DM)

SEARCH:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
    )

    # AD-649: Dynamic recipient awareness
```

REPLACE:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )

    # AD-649: Dynamic recipient awareness
```

**P-CO-3** (`:249-253`, proactive)

SEARCH:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
    )

    # AD-644 Phase 1: Duty-aware framing
```

REPLACE:
```python
        agent_rank=context.get("_agent_rank"),
        skill_profile=context.get("_skill_profile"),
        agent_id=context.get("_agent_id") or None,  # BF-1062: the Captain's per-agent skill switch
    )

    # AD-644 Phase 1: Duty-aware framing
```

### Section 3: `docs/development/capability-affordance-layer.md` (P-DOC-1, `:196-198`)

**P-DOC-1** (`:196-198`)

SEARCH:
```
  set. The ANALYZE and COMPOSE steps of a communication chain compose their
  prompts without the agent id yet, so they still list the department
  defaults (tracked on #2150).
```

REPLACE:
```
  set. BF-1062 slice 3b: the ANALYZE and COMPOSE steps of a communication
  chain compose their prompts with the agent id, so their skill list is the
  effective set too.
```

### Section 4: `tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py` (new file, full) (P-NEW-1)

```python
"""BF-1062 slice 3b (#2150): the six chain-step compositions (ANALYZE and COMPOSE
of a communication chain) follow the Captain's per-agent skill switch.

The switch runs through the real route over slice 3's rig (a real DB-less
``SkillGrantStore`` and a real ``CognitiveSkillCatalog`` over ``SKILL.md`` files).
Each prompt builder is called with a chain context and composes through the real
``get_step_instructions``: nothing is patched but the module wiring the runtime
does at startup. The chain fills ``_agent_id`` before any handler runs
(``CognitiveAgent._execute_sub_task_chain`` and ``_execute_chain_with_intent_routing``).
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.sub_tasks import analyze, compose
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s3_descriptions_and_profile_agent_overlay as s3

_BUILDERS: dict[str, Any] = {**analyze._ANALYSIS_MODES, **compose._COMPOSITION_MODES}
_MODES = sorted(_BUILDERS)
_ID_KEYWORD = "context.get('_agent_id') or None"


def _context(agent_id: str | None) -> dict[str, Any]:
    """The chain context a science crew member's handlers read (keys set by CognitiveAgent)."""
    context: dict[str, Any] = {
        "_agent_type": s3._AGENT_TYPE,
        "_callsign": "Scout",
        "_department": "science",
        "_agent_rank": None,
        "_skill_profile": None,
        "context": "Pike: log the coolant reading.",
        "params": {"author_callsign": "Pike", "channel_name": "Science", "text": "Log it."},
    }
    if agent_id is not None:
        context["_agent_id"] = agent_id
    return context


def _skills(mode: str, agent_id: str | None) -> list[str]:
    system_prompt, _user_prompt = _BUILDERS[mode](_context(agent_id), [], "Scout", "science")
    return s3._listed(system_prompt)


def test_the_builders_are_the_six_this_slice_names() -> None:
    assert _MODES == [
        "dm_comprehension", "dm_response", "proactive_observation",
        "situation_review", "thread_analysis", "ward_room_response",
    ]


@pytest.mark.parametrize("mode", _MODES)
def test_each_step_composition_follows_the_switch(
    mode: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = s3._rig(tmp_path)
    s3._wire_standing_orders(monkeypatch, runtime)
    assert _skills(mode, "sci-1") == s3._SCIENCE_DEFAULTS
    s2._switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _skills(mode, "sci-1") == ["all-note", "sci-note"]
    assert _skills(mode, "sci-2") == s3._SCIENCE_DEFAULTS


def test_the_six_step_compositions_pass_the_agent_id() -> None:
    # The caller-side seam: every get_step_instructions call in the two step modules.
    for module, expected in ((analyze, 3), (compose, 3)):
        tree = ast.parse(inspect.getsource(module))
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "get_step_instructions"
        ]
        assert len(calls) == expected, module.__name__
        for call in calls:
            keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
            assert keywords.get("agent_id") == _ID_KEYWORD, (module.__name__, keywords)


@pytest.mark.parametrize("mode", _MODES)
def test_without_an_agent_id_each_step_composition_answers_as_before(
    mode: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = s3._rig(tmp_path)
    s3._wire_standing_orders(monkeypatch, runtime)
    s2._switch(client, "sci-1", "science-skill", False, "off")

    assert _skills(mode, None) == s3._SCIENCE_DEFAULTS
    empty = _context("")
    system_prompt, _user = _BUILDERS[mode](empty, [], "Scout", "science")
    assert s3._listed(system_prompt) == s3._SCIENCE_DEFAULTS
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1-M6 | drop `agent_id=...` at P-AN-1, P-AN-2, P-AN-3, P-CO-1, P-CO-2, P-CO-3 (one mutant each) | T-H1 for that mode; T-H2 |
| M7 | pass `context.get("_agent_type")` instead of the id (all six) | T-H1 (all six: no rows under `scout`); T-H2 |
| M8 | drop `or None` (all six) | T-H2 only. **Behaviourally equivalent:** `""` goes through `_admit_for_agent`, whose `get_active_grants_sync("")` finds no rows, so the output is the defaults. Kept because D1 pins the branch. |

**Totals:** 8 to kill; M8 is killed by the AST test alone, and that is stated here. One campaign of record against the overlay of section 6, on the base the oracle names, with each file's sha256. A Builder whose files match does not repeat it.

## 8. What This Does NOT Change

- Department at the six sites (D2: still the static map inside `compose_instructions`). Their rank comes from `_agent_rank`, which slice 4 changes.
- `cognitive_agent.py`, `standing_orders.py`, `skill_catalog.py`, the route, the stores, slices 1-3, slice 4.
- S3's F2, F3 and F4 stay as recorded.
- No event, schema, config field or new import.

## 9. Verified Against Codebase (2026-12-14, `b85590403`)

```
git log --oneline -5: b85590403 scratch S3 emit; 8df4ed9ea S2; 788598c95 S1; 158621b80/f82d1f4b0 (#2146)
git status --short (before): only the three untracked S1-S3 prompts
read analyze.py:55-79, 236-260, 462-489 (the three get_step_instructions calls; no agent_id)
read compose.py:60-99, 190-259 (the three calls; no agent_id)
grep -n "^_ANALYSIS_MODES|^from probos.cognitive.standing_orders import" analyze.py compose.py:
  analyze.py:17 import, :544 _ANALYSIS_MODES; compose.py:19 import; compose.py:602-606 _COMPOSITION_MODES
read analyze.py:596-607 (handler: callsign/department from context, then builder(context, prior_results, callsign, department))
read standing_orders.py:354-390 (get_step_instructions: agent_id keyword, forwarded at :386)
read skill_catalog.py get_descriptions :458-481 (agent_id is None -> list_entries at :476-477)
read cognitive_agent.py:6265-6324 (_agent_id :6281, :6314), 6430-6514 (:6448, :6489)
read substrate/agent.py:46-47 (self.id = kwargs.pop("agent_id", None) or uuid.uuid4().hex)
read routers/agents.py:1838-1845 (route resolves registry.get(agent_id))
grep -n "context_keys|startswith" sub_task.py: 609-617 (step_context keeps k.startswith("_"))
grep -n "AnalyzeHandler\(|ComposeHandler\(" src: startup/finalize.py:6333, 6339
grep -n "<skill name=" config: 0 hits (the real standing orders contain no skill tags)
read tests/test_bf1062_s3_descriptions_and_profile_agent_overlay.py (_rig, _wire_standing_orders, _listed, _AGENT_TYPE, _SCIENCE_DEFAULTS)
grep -n "_agent_rank" tests: test_bf186:36-157 and test_bf189 patch get_step_instructions and read kwargs by name
```

### Absence Verified (2026-12-14)

```
CLAIM: no ANALYZE or COMPOSE handler runs outside the two chain methods that set _agent_id
RUN:   git grep -n -E "(self\._sub_task_executor|self\._executor)\.execute\(" -- src
FOUND: cognitive_agent.py:5989 (oracle QUERY chain), 6056 (Ward Room lookup QUERY chain), 6337 (_execute_sub_task_chain),
       6591 (triage in _execute_chain_with_intent_routing), 6806 (_re_reflect_with_feedback),
       predictive_branching/executor.py:94 (SpeculationExecutor.dispatch, AD-633; review round 1 added it)
HOLDS: yes for 6337 and 6591. 5989 and 6056 run one QUERY step on an observation the routing method already filled.
       6806 is _re_reflect_with_feedback, which this run did not open; it runs REFLECT, not ANALYZE or COMPOSE (name,
       and section 1's table lists every get_step_instructions caller). Probe P1 confirms it.
       predictive_branching/executor.py:94 calls execute(request.chain, context or {}) without the required keyword-only
       agent_id, so execute raises TypeError ("missing 1 required keyword-only argument: 'agent_id'") when it is called,
       before any handler runs. SpeculationExecutor.dispatch catches it (executor.py:95-100), logs a warning and returns
       None (the round 2 reviewer ran dispatch on real executor, budget, cache and accuracy objects: it returned None,
       no exception propagated, a registered handler was never called, and the warning carried the TypeError). The call
       does not reach ANALYZE or COMPOSE today. It predates BF-1062 and is recorded as a follow-up, not changed here.

CLAIM: no hard-indexed context key in the six builders (a direct call with a small context does not raise)
RUN:   grep "context\[[\"']" analyze.py compose.py
FOUND: nothing
HOLDS: yes (they read context.get(...) with defaults)

CLAIM: the get_step_instructions callers are exactly the six
RUN:   grep "get_step_instructions\(" src (S3 section 10, re-read here)
FOUND: analyze.py:63, 245, 474; compose.py:81, 201, 244; standing_orders.py:356 (def)
HOLDS: yes

CLAIM: the new names are free
RUN:   grep "test_bf1062_s3b|bf-1062-s3b" (worktree, files)
FOUND: nothing
HOLDS: yes
```

**Not verified:** no test ran (no pytest while drafting, by instruction). That each builder returns without error for the small context in `_context` is inferred from the absence of hard indexing; any builder that reaches a module service the test did not wire would show as a rig error in red-first (report it; do not widen the context silently).

## 10. Check again at build time (probes for the orchestrator)

- **Import path:** run red-first, focused and campaign with the worktree's `src` first (for example `PYTHONPATH=<worktree>/src`). The venv imports `D:\ProbOS\src` otherwise (S3 section 12).
- **P1:** `grep -n "get_step_instructions\|SubTaskType.ANALYZE\|SubTaskType.COMPOSE" src/probos/cognitive/cognitive_agent.py` around `:6771-6846` (`_re_reflect_with_feedback`) shows no ANALYZE or COMPOSE step there.
- **P2:** red-first is 7 red, 7 green, each red as section 5 names it.
- **Live (read-only, after merge and restart):** switch one skill Off for a crew member, then mention that crew member in a Ward Room thread (a communication chain). If prompt traces are captured, its ANALYZE and COMPOSE system prompts no longer list the skill.

## 11. Prior Art and Blind Spots

**Internal:** S3 (the keyword and the descriptions overlay), S2 D5 (degrade), BF-186 (full standing orders in chain prompts). **External prior art:** skipped. This is ProbOS-specific plumbing with no outside analogue, and `docs/research/reference-projects.md` was not consulted (a BF slice).
**Blind spots:** department at these sites is still the static map (D2). For the `architect` type the static map says `science` and the ontology says `bridge` (slice 4's F-S4-2). With the shipped catalog (every skill `*`) that has no effect.

## 12. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2150: the build prompt of BF-1062 slice 3b: the chain-step compositions follow the Captain's per-agent skill switch (Refs #2150)` (this file).
2. `#2150: the ANALYZE and COMPOSE steps of a communication chain list the skills the Captain's switch allows (Refs #2150)` (`analyze.py`, `compose.py`, the doc, the new test file).
3. `#2150: the tracker entries of BF-1062 slice 3b (Refs #2150)`.

PROGRESS.md entry:
```
**BF-1062 slice 3b (2026-12-14), #2150 -- the chain-step compositions follow the Captain's per-agent skill switch.**
- **Cause.** The six ANALYZE and COMPOSE prompt builders of a communication chain composed their instructions without the agent id, so their skill list was the department defaults.
- **Change.** Each passes the chain's `_agent_id` (or none) to `get_step_instructions`.
- **The Captain sees.** A skill switched Off for a crew member leaves the skill list of its Ward Room and DM chain prompts, and a skill switched On appears there. With no id, the output is as before.
- Tests `tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py` (4 functions, 14 collected).
```

**DECISIONS.md:** no entry (it applies slice 3's rule at six more call sites).

**What the PR proves:** each of the six builders, through the real `get_step_instructions` and a real catalog with the switch set through the real route, lists the effective set for the switched agent and the defaults for a peer. The six calls pass the id (AST). With no id or an empty one, the defaults. **What it does not prove:** anything on the vessel; that a chain reaches these builders with `_agent_id` set (read from source, section 1, not run here).

## 13. Follow-ups (recorded, not filed)

- **F-S3b-1 (P3, found in review round 1; pre-existing, AD-633):** `predictive_branching/executor.py:94` calls `self._executor.execute(request.chain, context or {})` without the required keyword-only `agent_id` of `SubTaskExecutor.execute`, so `execute` raises `TypeError` when it is called, before any handler runs; `SpeculationExecutor.dispatch` catches it (`executor.py:95-100`), logs a warning and returns `None` (the round 2 reviewer ran `dispatch` on real objects: it returned `None` and no handler was called). Not checked: whether predictive branching is enabled on the vessel (the call is inert if it is not). Not changed here: it is not a skill reader and it never reaches the ANALYZE or COMPOSE handlers.
- Department at the six sites is slice 4's F-S4-2.

## Revision (2026-12-14, build time, by the orchestrator: measured results and one format edit; no design change)

Measured by the orchestrator on 2026-12-14 on scratch checkouts of the batch A head (slices 1 to 3 on main `5227abd0`, which carries BF-1061), one process at a time at below-normal priority, with `PYTHONPATH` set to the checkout's `src` and the imported `probos.__file__` checked.

1. **The oracle.** Section 6 applies to that base as 7 edits and one new file (`tests/test_bf1062_s3b_chain_step_compositions_agent_overlay.py`, 98 lines); every SEARCH block occurs exactly once. `src/probos/cognitive/sub_tasks/analyze.py` +3; `src/probos/cognitive/sub_tasks/compose.py` +3; `docs/development/capability-affordance-layer.md` +3 -3. Applied together with slice 4's blocks, in either order, the emitted files are identical.
2. **Lint and architecture.** ruff reports 1 diagnostic on `analyze.py` and 3 on `compose.py` at the parent and at the head, and 0 on the new test file; pyflakes reports 0 on each; `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first, run.** The new file against the parent's `src/`: 7 failed and 7 passed of 14. The six `test_each_step_composition_follows_the_switch` cases and the AST check fail; the six no-agent-id cases and the mode-key check pass, as section 5 says.
4. **The mutation campaign, run** on a scratch checkout holding the emit, with the new file, `tests/test_bf186_compose_standing_orders.py` and `tests/test_bf189_chain_memory_context.py` for each mutant (control: 46 passed). M1-M8 are all killed, every named kill test failing; M8 (dropping `or None`) is killed by the AST check alone, as the table says.
5. **The focused command (section 5)**, at `-n 0`: **91 passed, 32 warnings in 17 s** (its 6 test files; the same count on the batch A head before its repair). Red-first (7 failed, 7 passed) and green (14 passed) were run on both bases with the same results; the campaign (control 46, M1-M8 killed) was run on the base before the repair only, and the emitted code and test files are byte for byte the same on both bases.
6. **Form.** Section 6's third section carries the label line `**P-DOC-1**` that the oracle reads (the label was in its heading only), and the PROGRESS entry of section 12 is laid as a plain fenced block after the line `PROGRESS.md entry:`, the form the tracker tooling reads; its words are unchanged. The slice has no DECISIONS entry, as section 12 says.

7. **Review round 1 (the Diff Reviewer, gpt-6.1-sol): one correction to the caller enumeration.** Section 1 and the section 11 absence record said every `SubTaskExecutor.execute` call in `src` is one of the two chain methods or a one-step chain they start. A grep of `(self._sub_task_executor|self._executor).execute(` finds six calls: the five in `cognitive_agent.py` and `predictive_branching/executor.py:94` (AD-633), which passes no `agent_id` (a required keyword-only argument), so `execute` raises `TypeError` before any handler runs (item 8 says what `dispatch` does with it). Both texts now list it and say why it does not reach the ANALYZE and COMPOSE handlers, and section 13 records it as F-S3b-1. No code, test or docs change.
8. **Review round 2 (a delta review by the Diff Reviewer, gpt-6.1-sol): one correction to the wording about that sixth call (R2-F1, P3, a text regression of item 7).** Section 13 said that `SpeculationExecutor.dispatch` raises `TypeError`, and the section 9 absence record said the reviewer ran `dispatch` as such. The reviewer's probe, on real executor, budget, cache and accuracy objects with a successful handler as control, shows otherwise: `execute` raises the `TypeError` (the missing keyword-only `agent_id`), and `dispatch` catches it (`predictive_branching/executor.py:95-100`), logs a warning and returns `None`; nothing propagates and no handler runs. Sections 1, 9 and 13 and item 7 now say that. No code, test or docs change.

**Unchanged:** D1-D4, every `src/` and docs block, the test file, the mutation table, the focused command and the acceptance criteria apart from the numbers above.
