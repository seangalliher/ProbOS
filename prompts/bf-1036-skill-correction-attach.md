# BF-1036 (#2010), slice 1: a correction of a skill-strategy designed agent attaches the patched skill

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (bf1036), saved by the orchestrator
**Revised by:** the orchestrator, 2026-12-09 -- the oracle reads a new file from a `CREATE: <path>` line, not from the label line of block P-T-1, so it had applied 4 of the 5 blocks and left the new test file out; the label line now names the file in the form the oracle reads. The file's content and every other block are unchanged. Base: main `8b706d76` (BF-1020 S3 merged); `self_mod_manager.py`, `substrate/skill_agent.py` and the tests that name them are unchanged since `c87236d0`.
**Revised by:** the orchestrator, 2026-12-09 -- build review rounds 1 and 2 corrected what this contract says about persistence and the tool registration (D5 and the partial-attach bullet of section 18) and the file:line cites of `CognitiveAgent.add_skill`, the descriptor guards, the quarantine marker and the validator read range. No block of section 6 changed.
**Status:** Ready to build from main `8b706d76`.
**Number:** BF-1036 (#2010), already allocated. This item allocates none. Slice 1 of 2; slice 2 (section 13) stays under the same number and issue.
**Dependencies:** none.
**Estimated tests:** 1 new file, `tests/test_bf1036_skill_correction_attach.py`: 10 test functions, 10 cases (none parametrized). No existing test changes.

---

## 1. Problem

`SelfModManager._apply_skill_correction` (`src/probos/self_mod_manager.py:230-260`) builds the patched `Skill` and ends with:

```
        if self._add_skill_to_agents_fn:
            self._add_skill_to_agents_fn(new_skill)
```

- **The attach never runs.** The attribute is annotated `Callable[..., Awaitable]` (:57). It is wired to the async `ProbOSRuntime._add_skill_to_agents` (`startup/finalize.py:6521`; `runtime.py:6970`). The call creates a coroutine that is never awaited. So no agent receives the patched skill, the decomposer is not refreshed, `store_skill` does not run and the Oracle skill record is not written.
- **Success is still reported.** `apply_correction` (:89-188) then marks the record `patched` with the new source (:121-122) and returns `CorrectionResult(success=True)` (:181-188). The Captain is told the correction was applied.
- **Awaiting alone is not enough:**
  - **Target.** The call passes no `target_agent_type`. The design attached the skill with `target_agent_type=target_agent_type` (`cognitive/self_mod.py:642`) and stored that type as the record's `agent_type` (:666). A design can target a crew agent type (`cognitive/strategy.py:96-124`).
  - **Dispatch.** `SkillBasedAgent.add_skill` appends (`substrate/skill_agent.py:40`), and `handle_intent` runs the first skill whose name matches (:80-82). An appended corrected skill never runs.
  - **Descriptor.** The corrected skill gets a new `IntentDescriptor` with no params and the correction's explanation as its description (:248-251). `store_skill` would persist that descriptor (`runtime.py:7019-7026`). `remove_skill` would put it in the decomposer's place for the intent.

## 2. Solution

1. **`SelfModManager._apply_skill_correction`:**
   - It raises `ValueError` when no attach function is wired.
   - It takes the descriptor the intent already has from `collect_intent_descriptors_fn` (the first one whose name matches). With none, it builds the descriptor as before.
   - It awaits `add_skill_to_agents_fn(new_skill, target_agent_type=record.agent_type)`.
2. **`SkillBasedAgent.add_skill`** calls `remove_skill` first when a skill of the same name is attached, so the new skill and its descriptor replace the old ones.

Heavier designs rejected:
- **Removing the old skill from `SelfModManager`:** it would repeat the runtime's target search (`runtime.py:6989-7006`).
- **Changing the handler on the attached `Skill` object in place:** persistence, the decomposer refresh and the Oracle record would not run.
- **A new attach API on the runtime:** the existing function takes the target and `persist` already.

## 3. Decisions

- **D1. Await, and let failure propagate.** An exception from the attach reaches `apply_correction`'s `except Exception` (:111-118). That returns `CorrectionResult(success=False, changes_description="Hot-reload failed: <exc>")` before the record lines (:120-122), so the record keeps its `source_code` and `status`. The existing WARNING `apply_correction failed: <exc>` is the log line; no other is added.
- **D2. No attach function is a failure.** `ValueError("no skill attach function is wired")` gives the failure result. Skipping would report a patched skill no agent holds. Production always wires it (`startup/finalize.py:6521`); only tests pass `None` (A2).
- **D3. The target is `record.agent_type`.** It is the `target_agent_type` the design passed. `_add_skill_to_agents` falls back to the skills pool when no agent of that type is found (`runtime.py:6998-7006`), as it did for the design.
- **D4. `persist` stays True** (the default), as the design path uses it:
  - `store_skill` overwrites `skills/<name>.py` and `.json`, and removes a quarantine marker whose hash differs from the new source (`knowledge/store.py:332-341`). The design path stores through the same call.
  - Warm boot then attaches the corrected source (`warm_boot.py:509`).
  - `index_skill` upserts by id `skill_<name>` (`knowledge/semantic.py:289-299`), so a second write replaces the first.
- **D5. The descriptor is kept.** A correction changes the handler, not the intent's contract. The first descriptor of the name from `collect_intent_descriptors_fn` is the one the decomposer shows (`runtime.py:6746-6752`, first declaration wins). Reusing the same object keeps its params, description and flags in the decomposer. AD-886's tool registration reads only the description from it (`runtime.py:6954-6962`). `store_skill`'s descriptor dict carries only name, params, description, `requires_reflect` and `created_at` (`runtime.py:7019-7026`), and warm boot rebuilds the descriptor from the first four (`warm_boot.py:490-495`), so after a restart `requires_consensus`, `consensus_mode`, `tier` and `usage_hint` are back at their defaults. That predates this slice, holds for a designed skill as for a corrected one, and is not changed here (recorded for the follow-up). `CognitiveAgent.add_skill` adds no duplicate descriptor, because the descriptor is already in its list (`cognitive/cognitive_agent.py:8473-8474`, `:8479-8480`).
- **D6. A skill agent replaces by name.** This matches `CognitiveAgent.add_skill`, which keys `_skills` by name (`cognitive_agent.py:8469`). `remove_skill` cleans both instance and class state (`skill_agent.py:53-67`). The runtime attaches to every healthy `SkillBasedAgent` in the pool; each replace removes and re-adds the class-level descriptor, so the class lists end with one entry for the name.
- **D7. Method counts.** No method is added: `SelfModManager` and `SkillBasedAgent` keep their counts.
- **D8. Live behaviour after this slice:** unchanged for the Captain. `AgentPatcher.patch` refuses every patched skill before `apply_correction` (A3). Slice 2 makes the path reachable.

## 4. What reads the change

| Consumer | Where | Effect |
|---|---|---|
| Shell `/correct` | `experience/commands/commands_plan.py:292-328` | Success prints as before. A failed attach prints "Correction could not be applied to <type>" instead of a false success. Code unchanged. |
| Runtime correction reply | `runtime.py:5984-6009`, `utils/response_formatter.py:39-41` | The `correction` dict carries `success=False` and "Hot-reload failed: <exc>" on a failed attach. Code unchanged. |
| Runtime attach | `runtime.py:6970-7035` | Now runs for a skill correction. Code unchanged. |
| `SkillBasedAgent` callers | warm boot (`warm_boot.py:509`), design (`cognitive/self_mod.py:642`), via `runtime.py:6999-7006` | A second skill of an attached name replaces the first. Warm boot attaches each stored name once per agent; a design of an attached name now takes over dispatch instead of being shadowed. |
| AD-886 tool entry | `runtime.py:6923-6963` | Unchanged. The adapter re-broadcasts the intent on the bus, so it reaches the replaced handler. |

## 5. Builder

None. Section 6 is emit-complete: the oracle applies every block in order. Each SEARCH occurs exactly once at the base.

## 6. Implementation

### Section 1: `src/probos/self_mod_manager.py`

**P-SM-1** (`src/probos/self_mod_manager.py`): the attach is awaited, with the designed target and the intent's descriptor.

SEARCH:
```
        """Hot-swap a patched skill handler."""
        from probos.types import IntentDescriptor, Skill

        intent_name = correction.target_intent or record.intent_name
        handler = patch_result.handler

        if handler is None:
            raise ValueError("PatchResult has no handler")

        # Build a replacement skill
        new_skill = Skill(
            name=intent_name,
            descriptor=IntentDescriptor(
                name=intent_name,
                description=correction.explanation or record.intent_name,
            ),
            source_code=patch_result.patched_source,
            handler=handler,
            created_at=time.time(),
            origin="patched",
        )

        # Find agents with the old skill and replace it
        if self._add_skill_to_agents_fn:
            self._add_skill_to_agents_fn(new_skill)
```
REPLACE:
```
        """Attach a patched skill where the designed skill was attached (BF-1036).

        The skill keeps the descriptor the intent already has, so the decomposer keeps its
        description and params; with none found, the correction's explanation describes it.
        The attach is awaited: an exception from it reaches ``apply_correction``, which
        reports the failure and leaves the record as it was.
        """
        from probos.types import IntentDescriptor, Skill

        intent_name = correction.target_intent or record.intent_name
        handler = patch_result.handler

        if handler is None:
            raise ValueError("PatchResult has no handler")
        if self._add_skill_to_agents_fn is None:
            raise ValueError("no skill attach function is wired")

        descriptor = next(
            (d for d in self._collect_intent_descriptors_fn() if d.name == intent_name),
            None,
        )
        if descriptor is None:
            descriptor = IntentDescriptor(
                name=intent_name,
                description=correction.explanation or record.intent_name,
            )

        new_skill = Skill(
            name=intent_name,
            descriptor=descriptor,
            source_code=patch_result.patched_source,
            handler=handler,
            created_at=time.time(),
            origin="patched",
        )

        # The design attached the skill with target_agent_type=record.agent_type (cognitive/self_mod.py).
        await self._add_skill_to_agents_fn(new_skill, target_agent_type=record.agent_type)
```

### Section 2: `src/probos/substrate/skill_agent.py`

**P-SA-1** (`src/probos/substrate/skill_agent.py`): a skill of an attached name replaces it.

SEARCH:
```
        """Attach a skill to this agent.

        Updates BOTH instance-level AND class-level _handled_intents
        and intent_descriptors so that both the agent's own dispatch
        and the template-based descriptor collection path work.
        """
        self._skills.append(skill)
```
REPLACE:
```
        """Attach a skill to this agent.

        A skill with the name of an attached skill replaces it, with its
        descriptor (BF-1036): ``handle_intent`` runs the first skill whose
        name matches, so a second skill of one name appended after the
        first would never run. ``CognitiveAgent.add_skill`` replaces by
        name too.

        Updates BOTH instance-level AND class-level _handled_intents
        and intent_descriptors so that both the agent's own dispatch
        and the template-based descriptor collection path work.
        """
        if any(attached.name == skill.name for attached in self._skills):
            self.remove_skill(skill.name)
        self._skills.append(skill)
```

### Section 3: tests

**P-T-1**: the new test file.

CREATE: `tests/test_bf1036_skill_correction_attach.py`
```python
"""BF-1036 (#2010): a correction of a skill-strategy designed agent attaches the patched skill.

``SelfModManager._apply_skill_correction`` called the async ``add_skill_to_agents_fn`` without awaiting it, so no
agent received the patched skill, nothing was persisted, and ``apply_correction`` reported success and marked the
record ``patched``. A second skill of one name appended to a ``SkillBasedAgent`` never ran either, because
``handle_intent`` runs the first skill whose name matches.
"""

from __future__ import annotations

import functools
import gc
import logging
import warnings
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.runtime import ProbOSRuntime
from probos.self_mod_manager import SelfModManager
from probos.substrate.skill_agent import SkillBasedAgent
from probos.types import IntentDescriptor, IntentMessage, IntentResult, Skill

ORIGINAL_SOURCE = "async def handle_fetch_page(intent, llm_client=None):\n    return 'https'\n"
PATCHED_SOURCE = "async def handle_fetch_page(intent, llm_client=None):\n    return 'http'\n"
EXPLANATION = "Use http, not https"


@pytest.fixture(autouse=True)
def _reset_skill_agent_class():
    """SkillBasedAgent keeps attached intents and descriptors on the class; each test starts from none."""
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []
    yield
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []


class _Attach:
    """An async attach function with the signature of ``ProbOSRuntime._add_skill_to_agents``.

    Records each call and, when given *record*, the record's status and source at that moment; raises *error* if given."""

    def __init__(self, record: Any = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[Skill, str, bool]] = []
        self.record_at_call: list[tuple[str, str]] = []
        self._record = record
        self._error = error

    async def __call__(self, skill: Skill, target_agent_type: str = "skill_agent", *, persist: bool = True) -> None:
        self.calls.append((skill, target_agent_type, persist))
        if self._record is not None:
            self.record_at_call.append((self._record.status, self._record.source_code))
        if self._error is not None:
            raise self._error


def _answer(scheme: str) -> Any:
    """A skill handler that answers *scheme*."""

    async def handle_fetch_page(intent: IntentMessage, llm_client: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="skill", success=True, result=scheme)

    return handle_fetch_page


def _manager(attach: Any, collect: Any = list) -> SelfModManager:
    """A real manager with no store, decomposer, Oracle or retry text; *collect* lists the attached descriptors."""
    return SelfModManager(
        self_mod_pipeline=None, knowledge_store=None, trust_network=None, intent_bus=None,
        capability_registry=None, registry=None, pools={}, spawner=SimpleNamespace(_templates={}),
        decomposer=None, feedback_engine=None, llm_client=None, event_emitter=None, config=None,
        semantic_layer=None, collect_intent_descriptors_fn=collect,
        process_natural_language_fn=AsyncMock(return_value={}), add_skill_to_agents_fn=attach,
        register_agent_type_fn=None, unregister_agent_type_fn=None, create_pool_fn=None,
    )


def _record(agent_type: str = "skill_agent") -> SimpleNamespace:
    """A designed-skill record as ``SelfModificationPipeline.handle_add_skill`` stores it."""
    return SimpleNamespace(
        strategy="skill", agent_type=agent_type, intent_name="fetch_page",
        source_code=ORIGINAL_SOURCE, status="active",
    )


def _correction() -> SimpleNamespace:
    return SimpleNamespace(target_intent="fetch_page", explanation=EXPLANATION)


def _patch() -> SimpleNamespace:
    return SimpleNamespace(
        handler=_answer("http"), patched_source=PATCHED_SOURCE, changes_description="URL scheme set to http",
    )


class TestTheAttach:
    """The patched skill is awaited into the attach function, then the record is marked patched."""

    async def test_the_patched_skill_is_attached_once_with_its_source_and_handler(self):
        attach, record, patch = _Attach(), _record(), _patch()

        result = await _manager(attach).apply_correction(_correction(), patch, record)

        assert len(attach.calls) == 1
        [(skill, target, persist)] = attach.calls
        assert (skill.name, skill.source_code, skill.handler, skill.origin) == (
            "fetch_page", PATCHED_SOURCE, patch.handler, "patched",
        )
        # No descriptor is attached for the intent, so the correction's explanation describes it.
        assert (skill.descriptor.name, skill.descriptor.description) == ("fetch_page", EXPLANATION)
        assert (target, persist) == ("skill_agent", True)
        assert (result.success, result.strategy, result.changes_description) == (
            True, "skill", "URL scheme set to http",
        )
        assert (record.status, record.source_code) == ("patched", PATCHED_SOURCE)

    async def test_a_skill_designed_for_a_crew_agent_type_is_attached_to_that_type(self):
        attach = _Attach()

        await _manager(attach).apply_correction(_correction(), _patch(), _record(agent_type="data_analyst"))

        assert [(skill.name, target) for skill, target, _ in attach.calls] == [("fetch_page", "data_analyst")]

    async def test_the_record_is_marked_patched_only_after_the_attach_completes(self):
        record = _record()
        attach = _Attach(record=record)

        await _manager(attach).apply_correction(_correction(), _patch(), record)

        assert attach.record_at_call == [("active", ORIGINAL_SOURCE)]
        assert (record.status, record.source_code) == ("patched", PATCHED_SOURCE)

    async def test_the_descriptor_the_intent_already_has_is_kept(self):
        kept = IntentDescriptor(
            name="fetch_page", params={"url": "page address"}, description="Fetch a web page",
            requires_reflect=True,
        )
        other = IntentDescriptor(name="summarize_page", description="Summarize a web page")
        attach = _Attach()

        await _manager(attach, collect=lambda: [other, kept]).apply_correction(_correction(), _patch(), _record())

        [(skill, _, _)] = attach.calls
        assert skill.descriptor is kept

    async def test_no_coroutine_is_left_unawaited(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            await _manager(_Attach()).apply_correction(_correction(), _patch(), _record())
            gc.collect()

        assert [str(w.message) for w in caught if "was never awaited" in str(w.message)] == []

    async def test_a_designed_agent_correction_does_not_call_the_attach_function(self):
        attach = _Attach()
        record = SimpleNamespace(
            strategy="new_agent", agent_type="wipe_disk", intent_name="wipe_disk", source_code="", status="active",
        )
        patch = SimpleNamespace(agent_class=object, patched_source="# patched", changes_description="device path set")

        result = await _manager(attach).apply_correction(SimpleNamespace(), patch, record)

        assert (result.success, attach.calls, record.status) == (True, [], "patched")


class TestAFailedAttach:
    """A failed attach is reported as a failure and leaves the record as it was."""

    async def test_a_failed_attach_reports_failure_and_leaves_the_record(self, caplog):
        record = _record()
        attach = _Attach(error=RuntimeError("skills pool unavailable"))

        with caplog.at_level(logging.WARNING, logger="probos.self_mod_manager"):
            result = await _manager(attach).apply_correction(_correction(), _patch(), record)

        assert len(attach.calls) == 1
        assert (result.success, result.agent_type, result.strategy, result.changes_description) == (
            False, "skill_agent", "skill", "Hot-reload failed: skills pool unavailable",
        )
        assert (record.status, record.source_code) == ("active", ORIGINAL_SOURCE)
        assert "apply_correction failed: skills pool unavailable" in caplog.text

    async def test_with_no_attach_function_the_correction_fails_and_leaves_the_record(self):
        record = _record()

        result = await _manager(None).apply_correction(_correction(), _patch(), record)

        assert (result.success, result.changes_description) == (
            False, "Hot-reload failed: no skill attach function is wired",
        )
        assert (record.status, record.source_code) == ("active", ORIGINAL_SOURCE)


class TestTheSkillAgent:
    """A skill agent holds one skill per name: a second skill of an attached name replaces the first."""

    def test_a_skill_agent_replaces_a_skill_of_the_same_name(self):
        agent = SkillBasedAgent(pool="skills")
        other = Skill(
            name="summarize_page", descriptor=IntentDescriptor(name="summarize_page"), source_code="",
            handler=_answer("summary"),
        )
        first = Skill(
            name="fetch_page", descriptor=IntentDescriptor(name="fetch_page", description="Fetch a web page"),
            source_code=ORIGINAL_SOURCE, handler=_answer("https"),
        )
        second = Skill(
            name="fetch_page",
            descriptor=IntentDescriptor(name="fetch_page", description="Fetch a web page over http"),
            source_code=PATCHED_SOURCE, handler=_answer("http"), origin="patched",
        )

        agent.add_skill(other)
        agent.add_skill(first)
        agent.add_skill(second)

        assert agent.skills == [other, second]
        assert [d.description for d in SkillBasedAgent.intent_descriptors if d.name == "fetch_page"] == [
            "Fetch a web page over http",
        ]
        assert {"summarize_page", "fetch_page"} <= SkillBasedAgent._handled_intents


class TestThroughTheRuntimeAttach:
    """The manager, the runtime's own attach function and a real skill agent: the corrected handler answers."""

    async def test_a_corrected_skill_takes_over_dispatch_on_a_skill_agent(self):
        agent = SkillBasedAgent(pool="skills")
        designed = IntentDescriptor(
            name="fetch_page", params={"url": "page address"}, description="Fetch a web page",
            requires_reflect=True,
        )
        agent.add_skill(Skill(name="fetch_page", descriptor=designed, source_code=ORIGINAL_SOURCE, handler=_answer("https")))
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        runtime = SimpleNamespace(
            pools={"skills": SimpleNamespace(healthy_agents=[agent.id])},
            registry=SimpleNamespace(get={agent.id: agent}.get),
            decomposer=SimpleNamespace(refresh_descriptors=lambda descriptors: None),
            _collect_intent_descriptors=lambda: list(SkillBasedAgent.intent_descriptors),
            _knowledge_store=None,
            oracle=oracle,
        )
        attach = functools.partial(ProbOSRuntime._add_skill_to_agents, runtime)
        manager = _manager(attach, collect=runtime._collect_intent_descriptors)

        result = await manager.apply_correction(_correction(), _patch(), _record())
        reply = await agent.handle_intent(IntentMessage(intent="fetch_page", params={"url": "example.org"}))

        assert (result.success, reply.result) == (True, "http")
        assert [(s.name, s.origin) for s in agent.skills] == [("fetch_page", "patched")]
        assert agent.skills[0].descriptor is designed
        assert [d for d in SkillBasedAgent.intent_descriptors if d.name == "fetch_page"] == [designed]
        oracle.write_semantic.assert_awaited_once()
```

### Section 4: trackers

**P-TR-1** (`PROGRESS.md`): directly under the title line (`PROGRESS.md:1`, once).

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1036 (2026-12-08), #2010, slice 1 -- a correction of a skill-strategy designed agent attaches the patched skill: the attach is awaited, goes where the designed skill went, keeps the intent's descriptor, and replaces the skill of that name on a skill agent.**
- **Attach.** `SelfModManager._apply_skill_correction` awaits `add_skill_to_agents_fn(new_skill, target_agent_type=record.agent_type)`. It called the async function without awaiting it, so no agent received the patched skill, nothing was persisted, and `apply_correction` still marked the record `patched` and reported success. An exception from the attach now returns `CorrectionResult(success=False)` with the record unchanged; with no attach function wired the correction fails the same way.
- **Descriptor.** The patched skill takes the descriptor the intent already has (`collect_intent_descriptors_fn`), so the decomposer keeps its description and params and `store_skill` persists them. With none attached, the correction's explanation describes it, as before.
- **Replace.** `SkillBasedAgent.add_skill` replaces an attached skill of the same name with its descriptor, as `CognitiveAgent.add_skill` replaces by name. `handle_intent` runs the first match, so an appended second skill never ran.
- **Not in this slice.** `AgentPatcher.patch` checks every patched source with `CodeValidator` (`cognitive/agent_patcher.py:134`), which refuses a skill function ("No BaseAgent subclass found"), so no skill correction reaches `apply_correction` in the running system until slice 2. `apply_correction` still calls `store_agent` and the Oracle `agent` write for a skill record (slice 2). Guard: `tests/test_bf1036_skill_correction_attach.py` (10 tests). Contract `prompts/bf-1036-skill-correction-attach.md`.
```

**P-TR-2** (`DECISIONS.md`): directly under the Era V heading. The SEARCH is the ASCII part of the heading (`DECISIONS.md:11`, once).

SEARCH:
```
Civilization (Phases 31-36)
```
REPLACE:
```
Civilization (Phases 31-36)

### BF-1036 -- a skill correction awaits its attach, targets the designed type, keeps the intent's descriptor; a skill agent replaces by name (2026-12-08, #2010)

- **Await.** `_apply_skill_correction` awaits the attach. Its exception reaches `apply_correction`'s `except`, which returns the failure before the record is marked `patched`. No attach function wired is a failure (`ValueError`); rejected: skipping it, which reports a patched skill no agent holds.
- **Target.** `record.agent_type` is the `target_agent_type` the design passed (`cognitive/self_mod.py:642`, `:666`). Without it a skill designed for a crew agent type went to the skills pool beside the unpatched original.
- **Descriptor.** A correction changes the handler, not the intent's contract: the first attached descriptor of the name is reused. Rejected: the correction's explanation as the description with no params, which the decomposer and `store_skill` would then carry.
- **Replace by name.** The agent owns its skill list: `SkillBasedAgent.add_skill` calls `remove_skill` for an attached name, as `CognitiveAgent.add_skill` replaces by name. Rejected: removing the old skill from `SelfModManager` (it repeats the runtime's target search); changing the handler on the attached `Skill` in place (persistence, refresh and the Oracle record would not run).
- **Persist.** Default True, as the design path stores. `store_skill` overwrites the source and descriptor of the name; `index_skill` upserts by id.
- **Slice 2.** `AgentPatcher` checks a skill with `SkillValidator` (it uses `CodeValidator`, which needs a `BaseAgent` subclass), and `apply_correction` skips `store_agent` and the Oracle `agent` write for a skill record.
- **Reversal.** Revert the commit.
```

## 7. Tests

| # | Test | Result on the base source |
|---|---|---|
| T1 | `TestTheAttach::test_the_patched_skill_is_attached_once_with_its_source_and_handler` | FAILS: `attach.calls == []` (the coroutine body never runs) |
| T2 | `TestTheAttach::test_a_skill_designed_for_a_crew_agent_type_is_attached_to_that_type` | FAILS: no call |
| T3 | `TestTheAttach::test_the_record_is_marked_patched_only_after_the_attach_completes` | FAILS: `record_at_call == []` |
| T4 | `TestTheAttach::test_the_descriptor_the_intent_already_has_is_kept` | FAILS: no call |
| T5 | `TestTheAttach::test_no_coroutine_is_left_unawaited` | FAILS: "coroutine '_Attach.__call__' was never awaited" is recorded |
| T6 | `TestTheAttach::test_a_designed_agent_correction_does_not_call_the_attach_function` | passes; the control for the agent strategy |
| T7 | `TestAFailedAttach::test_a_failed_attach_reports_failure_and_leaves_the_record` | FAILS: the stub never runs, so success is True and the record is `patched` |
| T8 | `TestAFailedAttach::test_with_no_attach_function_the_correction_fails_and_leaves_the_record` | FAILS: the `if` skips the attach and success is True |
| T9 | `TestTheSkillAgent::test_a_skill_agent_replaces_a_skill_of_the_same_name` | FAILS: `agent.skills == [other, first, second]`; two `fetch_page` descriptors |
| T10 | `TestThroughTheRuntimeAttach::test_a_corrected_skill_takes_over_dispatch_on_a_skill_agent` | FAILS: the reply is `"https"` (the runtime attach never runs) |
| E1 | the files in section 9 | must pass unchanged |

10 test functions, 10 cases. No clock sleeps, no model calls, no store: the attach is a coroutine stub or the runtime's `_add_skill_to_agents` over a `SimpleNamespace` runtime.

## 8. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | `await` removed before `self._add_skill_to_agents_fn(...)` | T1, T2, T3, T4, T5, T7, T10 |
| M2 | the built skill carries `source_code=record.source_code` | T1 |
| M3 | the built skill carries `handler=None` | T1, T10 |
| M4 | `original_record.source_code = ...` and `original_record.status = "patched"` moved before the `try` in `apply_correction` | T3, T7, T8 |
| M5 | the awaited call wrapped in `try: ... except Exception: logger.warning(...)` inside `_apply_skill_correction` | T7 |
| M6 | `target_agent_type=record.agent_type` dropped from the call | T2 |
| M7 | the descriptor lookup removed (always a new `IntentDescriptor`) | T4, T10 |
| M8 | `raise ValueError("no skill attach function is wired")` replaced by `return` | T8 |
| M9 | the two lines before `self._skills.append(skill)` in `SkillBasedAgent.add_skill` deleted | T9, T10 |
| M10 | `self.remove_skill(skill.name)` replaced by `self._skills = []` | T9 |

## 9. Focused check and process facts

**Focused check:**
`d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1036_skill_correction_attach.py tests/test_skill_agent.py tests/test_runtime_skill_routing.py tests/test_correction_runtime.py tests/test_bf877_unapproved_design_is_refused.py tests/test_strategy_domain_aware.py tests/test_agent_tiers.py tests/test_ad886_selfmod_tool_registration.py tests/test_bf656_boot_log_hygiene.py tests/test_bf879_designed_agents_start_probationary.py tests/test_bf938_ad607_binding.py tests/test_bf907_trust_identity.py tests/test_bf1041_unclean_stop.py tests/test_bf1033_stasis_record_one_instant.py tests/test_bf1018_vessel_clock.py tests/test_ad600_transactive_memory.py tests/test_ad1340_s1_erasure.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1256_store_registry.py -q -n 0`

**How the set was built:**
- Grep over `tests/` for `_apply_skill_correction|\.apply_correction\(|SelfModManager|add_skill_to_agents_fn|SkillBasedAgent` gives 16 files.
- The new file is added, plus the checkers' own tests (`test_ad1270b_architecture_fitness.py`, `test_ad1256_store_registry.py`).
- **Limit:** a test that reaches `SkillBasedAgent.add_skill` through a booted runtime without naming these symbols is not in the set; the broad gate covers it.

**Expected counts after the change:**
- **Registry:** unchanged at `declarations=29, store modules=75, undeclared=46, baselined=46` (no store module added).
- **Architecture:** unchanged at `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`.
  - No method is added to `SelfModManager` or `SkillBasedAgent`.
  - No import is added to either file.
  - No connection or task is added.

**The ledger pair:** `scripts/gen_ad_ledger.py` regenerates it after the tracker blocks; it is not a block. No configuration setting.

## 10. Review properties

- `_apply_skill_correction` awaits `add_skill_to_agents_fn` exactly once per call, with the built skill and `target_agent_type=record.agent_type`.
- It raises `ValueError` when `patch_result.handler is None` or `add_skill_to_agents_fn is None`.
- The built skill's descriptor is the first item of `collect_intent_descriptors_fn()` whose `name` equals the skill name. With no such item, it is a new `IntentDescriptor(name, description=correction.explanation or record.intent_name)`.
- `apply_correction` sets the record's `source_code` and `status` only after `_apply_skill_correction` returns without raising. Its body is unchanged.
- `SkillBasedAgent.add_skill` calls `remove_skill(skill.name)` when, and only when, an attached skill has `name == skill.name`. The rest of the method is unchanged.
- `runtime.py`, `warm_boot.py`, `cognitive/self_mod.py`, `cognitive/agent_patcher.py` and `cognitive_agent.py` are unchanged.
- Only `self_mod_manager.py`, `substrate/skill_agent.py`, the new test file, `PROGRESS.md`, `DECISIONS.md` and this contract change.

## 11. What This Does NOT Change

- **The patcher's validation** (`cognitive/agent_patcher.py:133-141`, `CodeValidator` for every strategy): slice 2.
- **`apply_correction`'s `store_agent` and Oracle `agent` write** for a skill record (`self_mod_manager.py:133-150`): slice 2. Warm boot skips the written `agents/<type>.py` with a validation warning (`warm_boot.py:129-135`).
- **The agent-strategy correction** (`_apply_agent_correction`), the retry, feedback recording and the two callers' messages.
- **`ProbOSRuntime._add_skill_to_agents`, warm boot's attach (`persist=False`) and the design path's attach.**
- **`CognitiveAgent.add_skill` / `remove_skill`.**
- **`created_at=time.time()` on the patched skill.** The design uses `time.monotonic()`; this is outside this slice.
- **Live behaviour:** no live check for this slice; the path is unreachable until slice 2 (D8).

## 12. Tracking

- `PROGRESS.md` (P-TR-1) and `DECISIONS.md` (P-TR-2).
- The AD/BF ledger pair is regenerated by `scripts/gen_ad_ledger.py` after them.
- No roadmap row: recent BF contracts carry these two entries only.

## 13. Slice 2 (recorded here, built under its own contract)

1. `AgentPatcher` validates a `strategy == "skill"` patch with `SkillValidator.validate(source, intent_name)` (`cognitive/skill_validator.py:31`). Today `startup/cognitive_services.py:577-581` passes only `self_mod_pipeline._validator` (a `CodeValidator`, :282).
2. `apply_correction` skips `store_agent` and the Oracle `agent` write when the strategy is `skill`.
3. Slice 2 adds a live check: design a skill, correct it in the shell, and see the corrected answer before and after a restart.

## 14. Acceptance Criteria

1. Section 6 is applied as written; the oracle's files match it byte for byte.
2. The focused check (section 9) passes; T1-T5 and T7-T10 fail on the base source.
3. M1-M10 are each killed by the tests named in section 8.
4. Registry and architecture counts equal those in section 9.
5. One broad gate with a receipt (the orchestrator's).
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Verified Against Codebase (2026-12-08, main `c87236d0`)

- `src/probos/self_mod_manager.py`:
  - :11 `from collections.abc import Awaitable, Callable`
  - :55 `collect_intent_descriptors_fn: Callable`; :57 `add_skill_to_agents_fn: Callable[..., Awaitable]`; :77, :79
  - :89-118 `apply_correction`, `try` and `except Exception` returning `CorrectionResult(success=False, changes_description=f"Hot-reload failed: {exc}")`, with :112 `logger.warning("apply_correction failed: %s", exc)`
  - :120-122 record update; :133-150 `store_agent` and Oracle `agent` write; :152-163 retry only with `_last_execution_text`
  - :230-260 `_apply_skill_correction`; :259-260 the un-awaited call
- `src/probos/runtime.py`:
  - :101 `from probos.substrate.skill_agent import SkillBasedAgent`
  - :3101 `add_skill_to_agents_fn=self._add_skill_to_agents` (cognitive services: the pipeline and warm boot)
  - :5984-6009 correction caller and reply dict
  - :6717-6752 `_collect_intent_descriptors`, first declaration of a name wins
  - :6923-6963 AD-886 adapter re-broadcasts the intent
  - :6970-7035 `_add_skill_to_agents(skill, target_agent_type="skill_agent", *, persist=True)`: target search :6989-6996, skills-pool fallback :6999-7006, refresh :7009, `store_skill` :7012-7028, `oracle.write_semantic("skill", ...)` :7030-7035
- `src/probos/startup/finalize.py:6504-6526`: `SelfModManager(...)`, :6519 `collect_intent_descriptors_fn=runtime._collect_intent_descriptors`, :6521 `add_skill_to_agents_fn=runtime._add_skill_to_agents`
- `src/probos/startup/cognitive_services.py`: :282 `CodeValidator`; :286 `SkillValidator`; :299-317 pipeline with :312 `add_skill_fn=add_skill_to_agents_fn`; :577-581 `AgentPatcher(code_validator=self_mod_pipeline._validator, ...)`
- `src/probos/cognitive/self_mod.py`: :107 `self._validator = validator`; :626-638 the designed `Skill`; :642 `await self._add_skill_fn(skill, target_agent_type=target_agent_type)`; :664-673 record `agent_type=target_agent_type`, `strategy="skill"`
- `src/probos/cognitive/strategy.py:96-125`: `target_type` from `_find_best_skill_target`, may differ from `skill_agent`
- `src/probos/substrate/skill_agent.py`: :25-26 class-level state; :33-51 `add_skill` appends; :53-67 `remove_skill`; :74-83 `handle_intent` first match
- `src/probos/cognitive/cognitive_agent.py:8462-8481` (main `5180b85e`; `:8458-8477` at `c87236d0`, which has 35 fewer lines): `add_skill` keys `_skills` by `skill.descriptor.name`
- `src/probos/knowledge/store.py`: :258-277 `store_agent`; :321-343 `store_skill` overwrites and clears a quarantine marker of another hash
- `src/probos/knowledge/semantic.py:277-299`: `index_skill` upserts id `skill_<name>`
- `src/probos/cognitive/oracle_service.py:634-664`: `write_semantic` log-and-degrade
- `src/probos/warm_boot.py`: :118-135 designed agents validated with `CodeValidator`; :509 `await self._add_skill_to_agents_fn(skill_obj, persist=False)`
- `src/probos/cognitive/agent_patcher.py`: :42-63 `PatchResult`, `CorrectionResult`; :76 `self._validator = code_validator`; :133-141 validation; :144-147 skill branch; :186-248 `_patch_skill`
- `src/probos/cognitive/code_validator.py`: :61 schema check; :124-131 "No BaseAgent subclass found"
- `src/probos/cognitive/skill_validator.py`: :31 `validate(source_code, intent_name)`; :63-84 one top-level async `handle_<intent>`
- `src/probos/cognitive/correction_detector.py:57-65`: `CorrectionSignal` fields `target_intent`, `target_agent_type`, `explanation`
- `src/probos/experience/commands/commands_plan.py:292-328`; `src/probos/utils/response_formatter.py:39-41`
- `src/probos/types.py`: :57-74 `IntentMessage`; :77-86 `IntentResult`; :999-1035 `IntentDescriptor`; :1038-1053 `Skill` (`origin` default `"designed"`)
- `tests/test_bf877_unapproved_design_is_refused.py:738-749` (`_correction_manager`, the construction pattern) and :752-765
- `tests/test_skill_agent.py:24-31` (class-state reset pattern)
- `pyproject.toml:181` `asyncio_mode = "auto"`
- `PROGRESS.md:1` `# ProbOS Progress` (once); `DECISIONS.md:11` `## Era V -- Civilization (Phases 31-36)` (the ASCII part once)

## 16. Absence Verified (2026-12-08)

- **A1. CLAIM:** no other call of a wired async attach function is left un-awaited.
  - RUN: Grep `_add_skill_fn\(|_add_skill_to_agents\(|_add_skill_to_agents_fn\(` over `src/`.
  - FOUND: `warm_boot.py:509` (awaited), `cognitive/self_mod.py:642` (awaited), `runtime.py:6970` (definition), `self_mod_manager.py:260` (not awaited).
  - Also the orchestrator's AST scan (reported, not rerun here): 1,146 files, 27 classes, 32 awaited calls, one un-awaited call (`self_mod_manager.py:260`).
  - HOLDS: yes.
- **A2. CLAIM:** no existing test reaches `_apply_skill_correction`.
  - RUN: Grep `_apply_skill_correction` over `*.py`; Grep `strategy=.skill.` over `tests/`; Grep `SelfModManager\(` over `*.py`; Grep `"skill"|_add_skill_to_agents_fn|_collect_intent_descriptors_fn` in `tests/test_correction_runtime.py`.
  - FOUND:
    - `self_mod_manager.py:104`, `:230` only.
    - `test_agent_patcher.py:211` (patcher only); `test_skill_agent.py:499` (record field).
    - `startup/finalize.py:6504`; `test_bf877_unapproved_design_is_refused.py:740` (driven with `strategy="new_agent"`, :758).
    - `test_correction_runtime.py`: none.
  - HOLDS: yes. The other test files that pass `add_skill_to_agents_fn` pass it to other constructors.
- **A3. CLAIM:** no skill correction reaches `apply_correction` in the running system.
  - RUN: read `agent_patcher.py:79-151`, `code_validator.py:40-139`, `skill_validator.py:63-102`, `cognitive_services.py:577-581`.
  - FOUND:
    - Every patched source is checked by `CodeValidator` before the skill branch (:134, :144).
    - `CodeValidator` errors without a `BaseAgent`/`CognitiveAgent` subclass (:129-131).
    - A skill is one top-level async function (`skill_validator.py:63-84`).
    - `runtime.py:5992` and `commands_plan.py:280-289` call `apply_correction` only on `patch_result.success`.
  - HOLDS: yes, unless the model's patched skill also defines a full agent class; not observed.
- **A4. CLAIM:** no test relies on `SkillBasedAgent` keeping two skills of one name.
  - RUN: Grep `def test_|add_skill\(` in `tests/test_skill_agent.py`; Grep `_add_skill_to_agents\(` over `tests/`.
  - FOUND: `test_skill_agent.py` adds distinct names (:158-159 `skill_a`, `skill_b`); `test_runtime_skill_routing.py:80`, `:105`, `:124` and `test_skill_agent.py:519`, `:544`, `:575`, `:598` attach one skill each.
  - HOLDS: yes.
- **A5. CLAIM:** no other `SkillBasedAgent` subclass calls `add_skill`.
  - RUN: Grep `SkillBasedAgent` over `src/probos`; Grep `add_skill|_skills` in `skill_framework.py`.
  - FOUND: `DocxAgent`, `PptxAgent`, `XlsxAgent` (`skill_framework.py:73`, `:296`, `:478`); none calls `add_skill`.
  - HOLDS: yes.

## 17. Check again at build time

- `git diff --stat c87236d0 <build base> -- src/probos/self_mod_manager.py src/probos/substrate/skill_agent.py` is empty, or each SEARCH still occurs exactly once.
- `# ProbOS Progress` and `Civilization (Phases 31-36)` each occur once (BF-1010 and AD-1391 S3b-R2 add entries under the same anchors).
- `tests/test_bf1036_skill_correction_attach.py` does not exist.

## 18. Prior Art and Blind Spots

- **External:** mypy's default `unused-coroutine` check reports a discarded coroutine. Its optional `unused-awaitable` check covers any awaitable. The attribute's `Callable[..., Awaitable]` annotation returns an `Awaitable`, which the default check does not report ([mypy optional error codes](https://mypy.readthedocs.io/en/stable/error_code_list2.html)). Considered, deferred: enabling `unused-awaitable` repo-wide, which is outside this slice. No other external review: this is ProbOS plumbing.
- **Internal:** AD-515 moved this code out of the runtime (module docstring). The design path (`cognitive/self_mod.py:640-645`) awaits the same attach and catches its failure. This slice gives the correction path the same shape.
- **Blind spots:**
  - **A partial attach.** If `_add_skill_to_agents` raises after attaching, agents hold the patched skill while the record stays `active` and the result reports failure. What a restart restores depends on where it raised. The decomposer refresh (`runtime.py:7009`) runs before `store_skill` (`:7026`), so after a failure there this call persists nothing and a restart restores the designed source. The Oracle write (`:7030`, which a runtime without `oracle` also fails) runs after `store_skill`, so after a failure there a restart restores the patched skill if `store_skill` succeeded. `store_skill` failures are caught and logged (`:7027-7028`) and the Oracle write still runs, so if it failed a restart restores the last source that was persisted. The design path has the same order. No transaction is added here (recorded for the follow-up).
  - **Quarantine.** `store_skill` removes a quarantine marker whose hash differs from the new source (`knowledge/store.py:337-340`). The design path stores the same way.
  - **Warm boot's target.** Warm boot attaches every stored skill to the skills pool (`warm_boot.py:509`, no target). A skill designed for a crew type returns to the skills pool after a restart. This predates the slice.
