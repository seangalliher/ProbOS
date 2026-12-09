"""BF-1036 (#2010), slice 2: a correction of a designed skill reaches the skill agent; the runtime asks first.

Before this slice no correction ran in the live system: the correction detector and the agent patcher read the
model's ``LLMResponse`` as a string, the interactive shell never recorded the request text ``/correct`` needs, a
skill record was looked up by an agent type the detector cannot name, and the patcher checked a skill with
``CodeValidator``, which needs a ``BaseAgent`` subclass. A correction the runtime detects on its own had no
approval check (#2116, Part Y1); it now passes the design's approval policy after the detector's classification call
and before the patch-generation call, and a refusal reads as not run to the task scheduler, cron and persistent tasks.
"""

from __future__ import annotations

import asyncio
import functools
import json
import logging
import tempfile
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.cognitive.agent_patcher import AgentPatcher
from probos.cognitive.code_validator import CodeValidator
from probos.cognitive.correction_detector import CorrectionDetector, CorrectionSignal
from probos.cognitive.self_mod import (
    APPROVAL_UNAVAILABLE,
    CORRECTION_APPROVAL_UNAVAILABLE_DETAIL,
    CORRECTION_DECLINED,
    CORRECTION_DECLINED_DETAIL,
    DesignedAgentRecord,
    SelfModificationPipeline,
    approval_refusal,
)
from probos.cognitive.skill_validator import SkillValidator
from probos.cognitive.task_scheduler import TaskScheduler
from probos.config import KnowledgeConfig, SelfModConfig
from probos.experience.commands import commands_plan
from probos.experience.renderer import ExecutionRenderer
from probos.knowledge.store import KnowledgeStore
from probos.persistent_tasks import PersistentTaskStore
from probos.runtime import ProbOSRuntime
from probos.self_mod_manager import SelfModManager
from probos.substrate.skill_agent import SkillBasedAgent
from probos.types import IntentDescriptor, IntentMessage, IntentResult, LLMResponse, Skill
from probos.utils.response_formatter import extract_response_text

from tests.fixtures.experience_shell import runtime  # noqa: F401 -- pytest fixture (a booted runtime)

PREVIOUS_REQUEST = "fetch https://example.org"
CORRECTION_TEXT = "no, use http not https"
OTHER_REQUEST = "count the words on example.org"
EXPLANATION = "Use http, not https"
ORIGINAL_SOURCE = (
    "from probos.types import IntentResult\n"
    "\n"
    "\n"
    "async def handle_fetch_page(intent, llm_client=None):\n"
    '    return IntentResult(intent_id=intent.id, agent_id="skill", success=True, result="https")'
)
PATCHED_SOURCE = ORIGINAL_SOURCE.replace('result="https"', 'result="http"')
DETECTION = json.dumps({
    "is_correction": True, "confidence": 0.9, "correction_type": "url_fix",
    "target_intent": "fetch_page", "target_agent_type": "fetch_page",
    "corrected_values": {"scheme": "http"}, "explanation": EXPLANATION,
})


@pytest.fixture(autouse=True)
def _reset_skill_agent_class():
    """SkillBasedAgent keeps attached intents and descriptors on the class; each test starts from none."""
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []
    yield
    SkillBasedAgent._handled_intents = set()
    SkillBasedAgent.intent_descriptors = []


class _Model:
    """A model client that returns the queued replies in order, as ``LLMResponse`` objects, and keeps each request."""

    def __init__(self, *replies: LLMResponse) -> None:
        self._replies = list(replies)
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        return self._replies.pop(0)


class _PastTheCorrectionCheck(Exception):
    """Raised where ``process_natural_language`` goes on towards decomposition, after the correction check."""


def _answer(scheme: str) -> Any:
    """A skill handler that answers *scheme*."""

    async def handle_fetch_page(intent: IntentMessage, llm_client: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="skill", success=True, result=scheme)

    return handle_fetch_page


def _skill_record(intent_name: str = "fetch_page") -> DesignedAgentRecord:
    """A designed-skill record as ``SelfModificationPipeline.handle_add_skill`` stores it."""
    return DesignedAgentRecord(
        intent_name=intent_name, agent_type="skill_agent", class_name=f"handle_{intent_name}",
        source_code=ORIGINAL_SOURCE, created_at=0.0, pool_name="skills", status="active", strategy="skill",
    )


def _agent_record() -> DesignedAgentRecord:
    """A designed-agent record as ``SelfModificationPipeline.handle_unhandled_intent`` stores it."""
    return DesignedAgentRecord(
        intent_name="wipe_disk", agent_type="wipe_disk", class_name="WipeDiskAgent",
        source_code="# agent", created_at=0.0, pool_name="designed_wipe_disk", status="active",
    )


def _signal(**overrides: Any) -> CorrectionSignal:
    fields: dict[str, Any] = dict(
        correction_type="url_fix", target_intent="fetch_page", target_agent_type="fetch_page",
        corrected_values={"scheme": "http"}, explanation=EXPLANATION, confidence=0.9,
    )
    fields.update(overrides)
    return CorrectionSignal(**fields)


def _patch() -> SimpleNamespace:
    return SimpleNamespace(
        success=True, handler=_answer("http"), patched_source=PATCHED_SOURCE,
        changes_description="URL scheme set to http",
    )


def _dag() -> SimpleNamespace:
    """The last execution: one fetch_page node that the designed skill answered."""
    return SimpleNamespace(nodes=[SimpleNamespace(
        intent="fetch_page", status="completed", result={}, params={"url": "https://example.org"},
    )])


def _pipeline(*records: DesignedAgentRecord, require_user_approval: bool = True, approval: Any = None):
    """A real pipeline holding *records*; only its approval policy and records are used."""
    pipeline = SelfModificationPipeline(
        designer=None, validator=None, sandbox=None, monitor=None,
        config=SelfModConfig(enabled=True, require_user_approval=require_user_approval),
        register_fn=None, create_pool_fn=None, set_trust_fn=None, user_approval_fn=approval,
    )
    pipeline._records.extend(records)
    return pipeline


def _manager(pipeline: Any = None, *, attach: Any = None, collect: Any = list, store: Any = None,
             runtime: Any = None, retry: Any = None) -> SelfModManager:
    """A real manager; the services a correction does not use are absent."""
    return SelfModManager(
        self_mod_pipeline=pipeline, knowledge_store=store, trust_network=None, intent_bus=None,
        capability_registry=None, registry=None, pools={}, spawner=SimpleNamespace(_templates={}),
        decomposer=None, feedback_engine=None, llm_client=None, event_emitter=None, config=None,
        semantic_layer=None, collect_intent_descriptors_fn=collect,
        process_natural_language_fn=retry or AsyncMock(return_value={}), add_skill_to_agents_fn=attach,
        register_agent_type_fn=None, unregister_agent_type_fn=None, create_pool_fn=None, runtime=runtime,
    )


def _bare_runtime(*, detect: Any, manager: Any, pipeline: Any, patcher: Any) -> ProbOSRuntime:
    """A runtime wired for ``process_natural_language`` up to its correction check (as test_correction_runtime)."""
    rt = ProbOSRuntime.__new__(ProbOSRuntime)
    rt._last_feedback_applied = False
    rt._last_execution_text = PREVIOUS_REQUEST
    rt._last_execution = {"dag": _dag()}
    rt._previous_execution = None
    rt._last_request_time = 0
    rt.dream_scheduler = None
    rt.attention = MagicMock()
    rt.working_memory = MagicMock()
    rt.episodic_memory = None
    rt.capability_registry = SimpleNamespace(_capabilities={})
    rt.registry = MagicMock()
    rt.trust_network = MagicMock()
    rt.hebbian_router = MagicMock()
    rt._correction_detector = SimpleNamespace(detect=detect)
    rt.self_mod_manager = manager
    rt.self_mod_pipeline = pipeline
    rt._agent_patcher = patcher
    rt._build_system_self_model = MagicMock(side_effect=_PastTheCorrectionCheck())
    return rt


def _patcher(model: _Model, *, skill_validator: Any = "real") -> AgentPatcher:
    return AgentPatcher(
        llm_client=model, code_validator=CodeValidator(SelfModConfig()), sandbox=SimpleNamespace(),
        skill_validator=SkillValidator(SelfModConfig()) if skill_validator == "real" else skill_validator,
    )


def _checkpoint(directory: Path, dag_id: str) -> Path:
    """A DAG checkpoint of the correction text with one node still pending (the shape test_bf817 writes)."""
    path = directory / f"{dag_id}.json"
    path.write_text(json.dumps({
        "dag_id": dag_id, "source_text": CORRECTION_TEXT, "created_at": 0.0,
        "dag_json": {"nodes": [{"id": "a", "intent": "noop", "params": {}, "depends_on": [], "use_consensus": False}]},
        "node_states": {"a": {"status": "pending", "result": None}},
    }), encoding="utf-8")
    return path


class TestThePatcher:
    """A skill patch is read from the reply's text and checked with the skill validator."""

    async def test_a_skill_patch_is_checked_with_the_skill_validator(self):
        model = _Model(LLMResponse(content=PATCHED_SOURCE))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error, result.patched_source) == (True, None, PATCHED_SOURCE)
        reply = await result.handler(IntentMessage(intent="fetch_page"), llm_client=None)
        assert reply.result == "http"
        assert [request.tier for request in model.requests] == ["standard"]

    async def test_a_skill_patch_the_skill_validator_refuses_is_not_compiled(self):
        model = _Model(LLMResponse(content="import subprocess\n\n\n" + PATCHED_SOURCE))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.handler) == (False, None)
        assert result.error.startswith("Validation failed: ")
        assert "Forbidden import: subprocess" in result.error

    async def test_with_no_skill_validator_wired_a_skill_patch_is_refused(self):
        model = _Model(LLMResponse(content=PATCHED_SOURCE))

        result = await _patcher(model, skill_validator=None).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.handler) == (False, None)
        assert result.error == "Validation failed: no skill validator is wired"

    async def test_an_agent_patch_is_still_checked_with_the_code_validator(self):
        code_validator = SimpleNamespace(validate=MagicMock(return_value=["No BaseAgent subclass found"]))
        skill_validator = SimpleNamespace(validate=MagicMock(return_value=[]))
        patcher = AgentPatcher(
            llm_client=_Model(LLMResponse(content="class WipeDiskAgent: pass")),
            code_validator=code_validator, sandbox=SimpleNamespace(), skill_validator=skill_validator,
        )

        result = await patcher.patch(_agent_record(), _signal(), "wipe the spare disk")

        assert result.error == "Validation failed: No BaseAgent subclass found"
        code_validator.validate.assert_called_once_with("class WipeDiskAgent: pass")
        skill_validator.validate.assert_not_called()

    async def test_a_model_error_reply_is_a_failed_patch(self):
        model = _Model(LLMResponse(content="", error="rate limited"))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error) == (False, "LLM call failed: rate limited")

    async def test_a_skill_patch_with_non_ascii_text_is_compiled_from_a_utf8_file(self, monkeypatch):
        opened: list[Any] = []
        make_temporary_file = tempfile.NamedTemporaryFile

        def record_the_encoding(*args: Any, **kwargs: Any) -> Any:
            opened.append(kwargs.get("encoding"))
            return make_temporary_file(*args, **kwargs)

        monkeypatch.setattr(tempfile, "NamedTemporaryFile", record_the_encoding)
        text = "caf\u00e9 \u65e5\u672c\u8a9e"
        model = _Model(LLMResponse(content=PATCHED_SOURCE.replace('result="http"', f'result="{text}"')))

        result = await _patcher(model).patch(_skill_record(), _signal(), PREVIOUS_REQUEST)

        assert (result.success, result.error) == (True, None)
        reply = await result.handler(IntentMessage(intent="fetch_page"), llm_client=None)
        assert reply.result == text
        assert opened == ["utf-8"]


class TestTheDetector:
    async def test_the_detector_reads_the_reply_text(self):
        model = _Model(LLMResponse(content=DETECTION))

        signal = await CorrectionDetector(llm_client=model).detect(
            user_text=CORRECTION_TEXT, last_execution_text=PREVIOUS_REQUEST,
            last_execution_dag={"dag": _dag()}, last_execution_success=True,
        )

        assert signal is not None
        assert (signal.target_intent, signal.target_agent_type, signal.explanation) == (
            "fetch_page", "fetch_page", EXPLANATION,
        )
        assert [request.tier for request in model.requests] == ["fast"]
        assert PREVIOUS_REQUEST in model.requests[0].prompt and CORRECTION_TEXT in model.requests[0].prompt


class TestTheManager:
    """The record a correction names, what is stored, and the retry guard."""

    def test_a_skill_record_is_found_by_its_intent_not_its_agent_type(self):
        fetch, count, agent = _skill_record("fetch_page"), _skill_record("count_words"), _agent_record()
        manager = _manager(_pipeline(fetch, count, agent))

        assert manager.find_designed_record("skill_agent", intent_name="fetch_page") is fetch
        assert manager.find_designed_record("fetch_page", intent_name="fetch_page") is fetch
        assert manager.find_designed_record("skill_agent") is None
        assert manager.find_designed_record("wipe_disk") is agent

    async def test_a_skill_correction_writes_no_agent_record(self):
        store = SimpleNamespace(store_agent=AsyncMock())
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        manager = _manager(attach=AsyncMock(), store=store, runtime=SimpleNamespace(oracle=oracle))

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert result.success is True
        store.store_agent.assert_not_awaited()
        oracle.write_semantic.assert_not_awaited()

    async def test_an_agent_correction_still_writes_its_agent_record(self):
        store = SimpleNamespace(store_agent=AsyncMock())
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        manager = _manager(attach=AsyncMock(), store=store, runtime=SimpleNamespace(oracle=oracle))
        record = _agent_record()
        patch = SimpleNamespace(agent_class=object, patched_source="# patched", changes_description="device path set")

        result = await manager.apply_correction(_signal(target_agent_type="wipe_disk"), patch, record)

        assert result.success is True
        store.store_agent.assert_awaited_once_with(record, "# patched")
        assert [call.args[0] for call in oracle.write_semantic.await_args_list] == ["agent"]

    async def test_the_retry_runs_with_correction_checks_suspended(self):
        seen: list[bool] = []

        async def retry(text: str, on_event: Any = None) -> dict:
            seen.append(manager.retrying_correction)
            raise RuntimeError("retry failed")

        manager = _manager(attach=AsyncMock(), retry=AsyncMock(side_effect=retry))
        manager._last_execution_text = PREVIOUS_REQUEST  # as the runtime and /correct set it

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert seen == [True]
        assert manager.retrying_correction is False
        assert (result.success, result.retry_result) == (True, {"error": "retry failed"})

    @pytest.mark.parametrize("how", ["returns", "raises", "cancelled"])
    async def test_overlapping_retries_keep_correction_checks_suspended_until_the_last_one_ends(self, how):
        # Round 2, R2-F1: the first of two overlapping retries to end must not lift the guard for the other.
        texts = ("first corrected request", "second corrected request")
        entered = {text: asyncio.Event() for text in texts}
        release = {text: asyncio.Event() for text in texts}

        async def retry(text: str, on_event: Any = None) -> dict:
            entered[text].set()
            await release[text].wait()
            if text == texts[1]:
                return await rt.process_natural_language(text, on_event=on_event)
            if how == "raises":
                raise RuntimeError("retry failed")
            return {"node_count": 1, "completed_count": 1}

        detect = AsyncMock(return_value=None)
        manager = _manager(attach=AsyncMock(), retry=AsyncMock(side_effect=retry))
        rt = _bare_runtime(detect=detect, manager=manager, pipeline=_pipeline(), patcher=SimpleNamespace(patch=AsyncMock()))

        manager._last_execution_text = texts[0]  # as the first correction's caller sets it
        first = asyncio.create_task(manager.apply_correction(_signal(), _patch(), _skill_record()))
        await entered[texts[0]].wait()
        manager._last_execution_text = texts[1]  # as the second correction's caller sets it
        second = asyncio.create_task(manager.apply_correction(_signal(), _patch(), _skill_record()))
        await entered[texts[1]].wait()
        assert manager.retrying_correction is True

        if how == "cancelled":
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
        else:
            release[texts[0]].set()
            await first
        assert manager.retrying_correction is True  # the second retry still runs

        release[texts[1]].set()
        result = await second

        detect.assert_not_awaited()  # the second retry passed the runtime's correction check unchecked
        assert manager.retrying_correction is False
        assert (result.success, result.retried) == (True, True)

    async def test_a_correction_retries_the_request_set_before_it_when_another_is_set_during_its_attach(self):
        async def attach(skill: Any, *, target_agent_type: str) -> None:
            manager._last_execution_text = OTHER_REQUEST  # a second correction's caller, while this attach awaits

        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        manager = _manager(attach=attach, retry=retry)
        manager._last_execution_text = PREVIOUS_REQUEST  # as the runtime and /correct set it

        result = await manager.apply_correction(_signal(), _patch(), _skill_record())

        assert (result.success, result.retried) == (True, True)
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)


class TestTheRuntimeApproval:
    """A correction the runtime detects on its own passes the design's approval policy before any patch."""

    @pytest.mark.parametrize("strategy", ["skill", "new_agent"])
    async def test_with_approval_required_and_no_callback_a_detected_correction_is_refused(self, strategy, caplog):
        record = _skill_record() if strategy == "skill" else _agent_record()
        pipeline = _pipeline(record)
        patcher = SimpleNamespace(patch=AsyncMock())
        detect = AsyncMock(return_value=_signal(target_intent=record.intent_name, target_agent_type=record.agent_type))
        rt = _bare_runtime(detect=detect, manager=_manager(pipeline), pipeline=pipeline, patcher=patcher)

        with caplog.at_level(logging.WARNING, logger="probos.cognitive.self_mod"):
            reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert (reply["correction"]["success"], reply["correction"]["agent_type"]) == (False, record.agent_type)
        assert reply["self_mod"] == {"status": APPROVAL_UNAVAILABLE, "error": CORRECTION_APPROVAL_UNAVAILABLE_DETAIL}
        assert approval_refusal(reply) == CORRECTION_APPROVAL_UNAVAILABLE_DETAIL
        assert extract_response_text(reply) == CORRECTION_APPROVAL_UNAVAILABLE_DETAIL
        assert (record.status, rt._last_execution_text) == ("active", PREVIOUS_REQUEST)
        assert detect.await_args.kwargs["last_execution_text"] == PREVIOUS_REQUEST
        assert detect.await_args.kwargs["last_execution_success"] is True  # its node completed; the manager holds no copy
        assert "BF-1036: refused a correction" in caplog.text

    @pytest.mark.parametrize("how", ["declines", "raises"])
    async def test_a_declined_correction_is_refused_with_the_declined_marker(self, how):
        asked: list[str] = []

        async def ask(description: str) -> bool:
            asked.append(description)
            if how == "raises":
                raise RuntimeError("console closed")
            return False

        record = _skill_record()
        pipeline = _pipeline(record, approval=ask)
        patcher = SimpleNamespace(patch=AsyncMock())
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert (reply["response"], reply["correction"]["changes"]) == (CORRECTION_DECLINED_DETAIL, CORRECTION_DECLINED_DETAIL)
        assert reply["self_mod"] == {"status": CORRECTION_DECLINED, "error": CORRECTION_DECLINED_DETAIL}
        assert approval_refusal(reply) == CORRECTION_DECLINED_DETAIL
        assert len(asked) == 1
        assert "skill_agent" in asked[0] and "fetch_page" in asked[0] and EXPLANATION in asked[0]

    async def test_an_approved_correction_is_patched_and_retries_the_previous_request_once(self):
        approve = AsyncMock(return_value=True)
        record = _skill_record()
        pipeline = _pipeline(record, approval=approve)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=_patch()))
        # A second detection would read the retried request as a correction; the guard must not ask.
        detect = AsyncMock(side_effect=[_signal(), None])

        async def through_the_runtime(text: str, on_event: Any = None) -> dict:
            return await rt.process_natural_language(text, on_event=on_event)

        retry = AsyncMock(side_effect=through_the_runtime)
        rt = _bare_runtime(
            detect=detect, manager=_manager(pipeline, attach=AsyncMock(), retry=retry),
            pipeline=pipeline, patcher=patcher,
        )

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        approve.assert_awaited_once()
        assert patcher.patch.await_args.args[2] == PREVIOUS_REQUEST
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)
        assert detect.await_count == 1
        assert (reply["correction"]["success"], reply["correction"]["retried"]) == (True, True)
        assert "self_mod" not in reply
        assert record.status == "patched"

    async def test_without_required_approval_no_callback_is_needed(self):
        record = _skill_record()
        pipeline = _pipeline(record, require_user_approval=False)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=SimpleNamespace(success=False)))
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )

        with pytest.raises(_PastTheCorrectionCheck):
            await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_awaited_once()

    @pytest.mark.parametrize("concurrent", ["different", "equal"])
    async def test_a_refused_correction_does_not_restore_over_a_request_that_ran_during_its_detection(self, concurrent):
        record = _skill_record()
        pipeline = _pipeline(record)
        patcher = SimpleNamespace(patch=AsyncMock())
        # Round 3, R3-F1: an equal text in a distinct string object is what tells `is` from `==`.
        other = OTHER_REQUEST if concurrent == "different" else "".join(list(CORRECTION_TEXT))
        if concurrent == "equal":
            assert other == CORRECTION_TEXT and other is not CORRECTION_TEXT
        checked: list[str] = []

        async def detect(*, user_text: str, **_kwargs: Any) -> CorrectionSignal | None:
            checked.append(user_text)
            if len(checked) > 1:
                return None  # the concurrent request's own check
            # Another request starts and runs while this detection waits on the model (round 2).
            with pytest.raises(_PastTheCorrectionCheck):
                await rt.process_natural_language(other)
            return _signal()

        rt = _bare_runtime(detect=detect, manager=_manager(pipeline), pipeline=pipeline, patcher=patcher)

        reply = await rt.process_natural_language(CORRECTION_TEXT)

        patcher.patch.assert_not_awaited()
        assert reply["self_mod"] == {"status": APPROVAL_UNAVAILABLE, "error": CORRECTION_APPROVAL_UNAVAILABLE_DETAIL}
        assert len(checked) == 2
        assert rt._last_execution_text is other


class TestTheUnattendedConsumers:
    """A declined correction ran nothing: the consumers that read BF-877's marker record it as refused."""

    async def test_a_declined_correction_fails_its_scheduled_task_and_keeps_its_resume_checkpoint(self, tmp_path):
        asked: list[str] = []

        async def decline(description: str) -> bool:
            asked.append(description)
            return False

        record = _skill_record()
        pipeline = _pipeline(record, approval=decline)
        patcher = SimpleNamespace(patch=AsyncMock())
        rt = _bare_runtime(
            detect=AsyncMock(return_value=_signal()), manager=_manager(pipeline), pipeline=pipeline, patcher=patcher,
        )
        scheduler = TaskScheduler(process_fn=rt.process_natural_language)
        task = scheduler.schedule(CORRECTION_TEXT, delay_seconds=0)
        checkpoint = _checkpoint(tmp_path, "bf1036declined")
        store = PersistentTaskStore(process_fn=rt.process_natural_language, checkpoint_dir=str(tmp_path))

        await scheduler._execute_task(task)
        resumed = await store.resume_dag("bf1036declined")

        assert len(asked) == 2
        assert (task.status, approval_refusal(task.last_result)) == ("failed", CORRECTION_DECLINED_DETAIL)
        assert resumed == {"error": CORRECTION_DECLINED_DETAIL, "dag_id": "bf1036declined"}
        assert checkpoint.exists()
        patcher.patch.assert_not_awaited()
        assert record.status == "active"


class TestTheBootedShell:
    """A booted runtime: the shell records its request text, and startup wires the skill validator."""

    async def test_the_shell_records_the_request_its_last_execution_ran(self, runtime, tmp_path):  # noqa: F811
        target = tmp_path / "bf1036.txt"
        target.write_text("shell content")
        text = f"read the file at {target}"

        await ExecutionRenderer(Console(file=StringIO()), runtime).process_with_feedback(text)

        assert runtime._last_execution is not None
        assert runtime._last_execution_text == text

    async def test_startup_gives_the_patcher_the_skill_validator(self, runtime):  # noqa: F811
        assert isinstance(runtime._agent_patcher._skill_validator, SkillValidator)


class TestTheShellCorrection:
    """The seam: /correct, the detector, the record lookup, the patcher with the real validators, the manager,
    the runtime's attach, the knowledge store and the skill agent."""

    async def test_a_shell_correction_of_a_designed_skill_reaches_the_skill_agent_and_the_store(self, tmp_path):
        store = KnowledgeStore(KnowledgeConfig(enabled=True, repo_path=str(tmp_path / "knowledge"), auto_commit=False))
        await store.initialize()
        agent = SkillBasedAgent(pool="skills")
        designed = IntentDescriptor(
            name="fetch_page", params={"url": "page address"}, description="Fetch a web page", requires_reflect=True,
        )
        agent.add_skill(Skill(name="fetch_page", descriptor=designed, source_code=ORIGINAL_SOURCE, handler=_answer("https")))
        oracle = SimpleNamespace(write_semantic=AsyncMock(return_value=True))
        model = _Model(LLMResponse(content=DETECTION), LLMResponse(content=PATCHED_SOURCE))
        record = _skill_record()
        host = SimpleNamespace(
            pools={"skills": SimpleNamespace(healthy_agents=[agent.id])},
            registry=SimpleNamespace(get={agent.id: agent}.get),
            decomposer=SimpleNamespace(refresh_descriptors=lambda descriptors: None),
            _collect_intent_descriptors=lambda: list(SkillBasedAgent.intent_descriptors),
            _knowledge_store=store,
            oracle=oracle,
            _last_execution={"dag": _dag()},
            _last_execution_text=PREVIOUS_REQUEST,
            _correction_detector=CorrectionDetector(llm_client=model),
            _agent_patcher=_patcher(model),
        )
        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        host.self_mod_manager = _manager(
            _pipeline(record), attach=functools.partial(ProbOSRuntime._add_skill_to_agents, host),
            collect=host._collect_intent_descriptors, store=store, runtime=host, retry=retry,
        )
        console = Console(file=StringIO(), width=200)

        await commands_plan.cmd_correct(host, console, "use http, not https")
        reply = await agent.handle_intent(IntentMessage(intent="fetch_page", params={"url": "example.org"}))

        output = console.file.getvalue()
        assert "Correction applied to skill_agent agent" in output
        assert "Retry successful — 1/1 tasks completed" in output
        assert reply.result == "http"
        assert [(skill.name, skill.origin) for skill in agent.skills] == [("fetch_page", "patched")]
        assert (record.status, record.source_code) == ("patched", PATCHED_SOURCE)
        repo = tmp_path / "knowledge"
        assert (repo / "skills" / "fetch_page.py").read_text(encoding="utf-8") == PATCHED_SOURCE
        assert list((repo / "agents").iterdir()) == []
        assert [call.args[0] for call in oracle.write_semantic.await_args_list] == ["skill"]
        assert [request.tier for request in model.requests] == ["fast", "standard"]
        assert "Execution success: yes" in model.requests[0].prompt  # the shell's execution, not the manager's copy
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)

    async def test_a_shell_correction_patches_and_retries_its_own_request_when_another_runs_during_detection(self):
        retry = AsyncMock(return_value={"node_count": 1, "completed_count": 1})
        manager = _manager(_pipeline(_skill_record()), attach=AsyncMock(), retry=retry)
        patcher = SimpleNamespace(patch=AsyncMock(return_value=_patch()))

        async def detect(**_kwargs: Any) -> CorrectionSignal:
            host._last_execution_text = OTHER_REQUEST  # another request starts while the detector waits on the model
            return _signal()

        host = SimpleNamespace(
            _last_execution={"dag": _dag()}, _last_execution_text=PREVIOUS_REQUEST,
            _correction_detector=SimpleNamespace(detect=detect), _agent_patcher=patcher, self_mod_manager=manager,
        )
        console = Console(file=StringIO(), width=200)

        await commands_plan.cmd_correct(host, console, "use http, not https")

        assert patcher.patch.await_args.args[2] == PREVIOUS_REQUEST
        retry.assert_awaited_once_with(PREVIOUS_REQUEST, on_event=None)
        assert "Retry successful — 1/1 tasks completed" in console.file.getvalue()
