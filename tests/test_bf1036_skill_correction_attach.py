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
