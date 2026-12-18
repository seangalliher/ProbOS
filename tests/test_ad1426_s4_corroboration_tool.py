"""AD-1426 S4 (#2074): ``corroboration_query`` says whether crew memories corroborate a claim and who holds them.

The answer names holders by callsign and department and carries none of their memories' content, ids, channels or
participants (A3). Where a step crosses a store the real one is used: a ChromaDB-backed EpisodicMemory under tmp_path
(S2's setup), a started AgentIdentityRegistry and a CallsignRegistry read from profile files. The agentic executor is
the consumer that offers the tool to an agent's turn.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import probos.startup.finalize as finalize_module
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.social_verification import CorroborationResult, SocialVerificationService, verification_summary
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SocialVerificationConfig, SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.identity import AgentIdentityRegistry
from probos.runtime import ProbOSRuntime
from probos.tools import corroboration_tool as module
from probos.tools import drill_query_tool
from probos.tools.corroboration_tool import (
    DEPARTMENTS,
    INVALID_CLAIM,
    MAX_CLAIM_CHARS,
    NO_ASKER,
    PRIVACY_NOTE,
    RANK_PERMISSIONS,
    RECALL_K,
    TOOL_ID,
    UNAVAILABLE,
    UNKNOWN_PARAMETER,
    CorroborationQueryTool,
    register_corroboration_tool,
)
from probos.tools.effect_tiers import TIER_ROUTINE, tool_tier
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, is_caller_input_error
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from probos.types import AnchorFrame, Episode, LLMResponse
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _agentic_runtime

CLAIM = "the port nacelle coolant pressure dropped during the alpha watch"
MARK = "SENTINEL"  # in every peer field the answer must not carry: text, reflection, id, channel, thread, participants
SHIP = "ad1426-s4-ship"
VESSEL = "Ad1426s4"
# (slot id, agent type, birth callsign, live callsign). Troi asks; get_department maps each type.
CREW = (
    ("troi-0", "counselor", "Deanna", "Troi"),
    ("bones-0", "surgeon", "Leonard", "Bones"),
    ("scotty-0", "engineering_officer", "Montgomery", "Scotty"),
)
EMPTY_ANSWER = "\n".join([
    f"Corroboration of your claim in other crew members' memories: the check read up to {RECALL_K} crew memories "
    "nearest to the claim, yours among them, and left yours out.",
    "[UNVERIFIED: no independent corroboration found \u2014 treat as unconfirmed]",
    "Corroborated: no (score 0.00).",
    "Memories with an independent anchor: 0. Cascade risk (an echo without independent evidence): no.",
    "Holders: none.",
    PRIVACY_NOTE,
])


class _Recalls:
    """An episodic memory that answers ``episodes`` (or raises ``error``) and counts its recalls."""

    def __init__(self, episodes: tuple[Episode, ...] = (), error: BaseException | None = None) -> None:
        self.episodes, self.error, self.calls = episodes, error, 0

    async def recall(self, query: str, k: int = 5) -> list[Episode]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return list(self.episodes)


def _plain(memory: _Recalls) -> CorroborationQueryTool:
    """The tool over a real service on ``memory``, with no registries."""
    service = SocialVerificationService(episodic_memory=memory, config=SocialVerificationConfig())
    return CorroborationQueryTool(service=service, identity_registry=None, callsign_registry=None, ontology=None)


def _memory_of(owner: str, n: int, *, department: str, channel: str = "ward_room") -> Episode:
    """A memory matching CLAIM held by ``owner``, with MARK in its text, reflection, id, channel id, thread, trigger and
    participants. Each ``n`` is its own duty cycle and thread, ten minutes apart, so the memories are independent."""
    return Episode(
        id=f"{MARK}-episode-{n}",
        timestamp=1_000.0 + 600.0 * n,
        user_input=f"{CLAIM} ({MARK}-text-{n})",
        reflection=f"{MARK}-reflection-{n}",
        agent_ids=[owner],
        anchors=AnchorFrame(
            duty_cycle_id=f"dc-{n}", channel=channel, channel_id=f"{MARK}-channel-{n}", department=department,
            participants=[f"{MARK}-participant-{n}"], trigger_agent=f"{MARK}-trigger-{n}", trigger_type="observation",
            thread_id=f"{MARK}-thread-{n}",
        ),
    )


@asynccontextmanager
async def _crew(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """Three certified crew, profiles naming their live callsigns, and a seeded memory: Troi (the asker) under her slot
    id and her sovereign id; Bones under his sovereign id and his slot id; Scotty under his sovereign id, from a direct
    message; and an id with no certificate."""
    identities = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    memory = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=200, relevance_threshold=0.3)
    await identities.start(instance_id=SHIP, vessel_name=VESSEL, version="1")
    await memory.start()
    try:
        profiles = tmp_path / "profiles"
        profiles.mkdir()
        uuids: dict[str, str] = {}
        for slot, agent_type, born, live in CREW:
            cert = await identities.issue_birth_certificate(
                agent_type=agent_type, callsign=born, instance_id=SHIP, vessel_name=VESSEL, department="crew",
                post_id=agent_type, baseline_version="v1", slot_id=slot,
            )
            uuids[slot] = cert.agent_uuid
            (profiles / f"{agent_type}.yaml").write_text(f"callsign: {live}\n", encoding="utf-8")
        callsigns = CallsignRegistry()
        callsigns.load_from_profiles(str(profiles))
        assert await memory.seed([
            _memory_of("troi-0", 0, department="bridge"),
            _memory_of(uuids["troi-0"], 1, department="bridge"),
            _memory_of(uuids["bones-0"], 2, department="medical"),
            _memory_of("bones-0", 3, department="medical"),
            _memory_of(uuids["scotty-0"], 4, department="engineering", channel="dm"),
            _memory_of("ghost-7", 5, department="science"),
        ]) == 6  # premise
        service = SocialVerificationService(episodic_memory=memory, config=SocialVerificationConfig())
        yield SimpleNamespace(
            memory=memory, uuids=uuids, service=service, identities=identities, callsigns=callsigns,
            tool=CorroborationQueryTool(
                service=service, identity_registry=identities, callsign_registry=callsigns, ontology=None,
            ),
        )
    finally:
        await memory.stop()
        await identities.stop()


class _AskLLM:
    """One corroboration_query call with CLAIM, then a final answer; ``requests`` holds every request the loop sent."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments={"claim": CLAIM}, id="corroboration-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="checked", tokens_used=1, content_blocks=[TextBlock(text="checked")])


async def _turn(llm: Any, runtime: Any, agent_id: str, department: str) -> Any:
    return await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id=agent_id, instructions="Work the task.", task_text="Is the coolant reading corroborated?",
        runtime=runtime, department=department, rank="ensign", max_iterations=3, tier="standard",
    )


# --- A3: holders named, nothing else ------------------------------------------------------------------------------


async def test_the_answer_names_each_holder_once_and_carries_no_content_id_channel_or_participant(  # C1
    tmp_path: Path,
) -> None:
    """Field by field: the output and metadata, serialised, hold no MARK, no holder id and no birth callsign. Troi is
    not a holder of her own claim under either id (rule l); Bones, stored under two ids, is one holder and one count."""
    async with _crew(tmp_path) as crew:
        with patch.object(crew.memory, "recall", wraps=crew.memory.recall) as recall:
            result = await crew.tool.invoke({"claim": f"  {CLAIM}  "}, {"agent_id": "troi-0"})
        uuids = crew.uuids
    assert result.error is None, result.error
    assert recall.await_count == 1 and recall.await_args.args == (CLAIM,) and recall.await_args.kwargs == {"k": RECALL_K}
    lines = result.output.splitlines()
    assert lines[1] == "[VERIFIED: 3 crew independently observed this across 3 departments]"
    assert "Holders: Bones (medical), Scotty (engineering)." in lines
    assert "Holders with no callsign on record, not named: 1." in lines and lines[-1] == PRIVACY_NOTE
    assert result.metadata["holders"] == [
        {"callsign": "Bones", "department": "medical"}, {"callsign": "Scotty", "department": "engineering"},
    ]
    assert (result.metadata["corroborating_agent_count"], result.metadata["unnamed_holders"]) == (3, 1)
    shown = json.dumps({"output": result.output, "metadata": result.metadata})
    banned = [MARK, "ghost-7", "Troi", "Deanna", "Leonard", "Montgomery", *uuids, *uuids.values()]
    assert [word for word in banned if word in shown] == []


# --- the consumer: the agentic executor's offer, grant and permission ----------------------------------------------


async def test_the_executor_offers_the_tool_in_scope_once_registered_and_hands_its_answer_on(tmp_path: Path) -> None:  # C2
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _crew(tmp_path) as crew:
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            before = _NoToolLLM()
            await _turn(before, runtime, "troi-0", "bridge")
            assert before.requests[0].tools == []  # not registered (the flag off): not offered
            missing = await registry.check_and_invoke("troi-0", TOOL_ID, {"claim": CLAIM}, agent_department="bridge")
            assert missing.error == f"Tool '{TOOL_ID}' not found"
            assert register_corroboration_tool(
                registry, enabled=True, service=crew.service, identity_registry=crew.identities,
                callsign_registry=crew.callsigns, ontology=None,
            )
            llm = _AskLLM()
            with patch.object(crew.memory, "recall", wraps=crew.memory.recall) as recall:
                outcome = await _turn(llm, runtime, "troi-0", "bridge")
            offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
            assert "It shows no memory's content" in offered[TOOL_ID]
            assert recall.await_count == 1 and len(llm.requests) == 2
            answer = llm.requests[1].prompt
            assert "Holders: Bones (medical), Scotty (engineering)." in answer
            assert MARK not in answer and "Troi (" not in answer
            assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"
            outsider = _NoToolLLM()
            await _turn(outsider, runtime, "guest-1", "hospitality")
            assert outsider.requests[0].tools == []
    finally:
        await permissions.stop()


# --- wiring: registered before the proactive loop starts, and only when armed -------------------------------------


@pytest.mark.parametrize("armed", [True, False], ids=["armed", "off"])
async def test_the_runtime_registers_the_tool_before_phase_8_only_when_armed(  # C3
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, armed: bool,
) -> None:
    seen: list[bool] = []
    original = finalize_module.finalize_startup

    async def _recording(*, runtime: Any, config: Any) -> Any:
        seen.append(runtime.tool_registry.get(TOOL_ID) is not None)
        return await original(runtime=runtime, config=config)

    monkeypatch.setattr(finalize_module, "finalize_startup", _recording)
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    with caplog.at_level(logging.INFO, logger="probos.tools.corroboration_tool"):
        await rt.start()
    try:
        assert seen == [armed]  # at Phase 8's entry, before the proactive loop starts
        assert ("AD-1426 S4: corroboration_query registered" in caplog.text) is armed
        registration = rt.tool_registry.get(TOOL_ID)
        assert (registration is not None) is armed
        if armed:
            before = memory.recall.await_count
            answered = await registration.tool.invoke({"claim": CLAIM}, {"agent_id": "asker-1"})
            assert answered.error is None and answered.output == EMPTY_ANSWER
            assert memory.recall.await_count - before == 1  # the runtime's own service, one recall
            assert memory.recall.await_args.args == (CLAIM,) and memory.recall.await_args.kwargs == {"k": RECALL_K}
    finally:
        await rt.stop()


# --- inputs (rule e) ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params",
    [
        {}, {"claim": None}, {"claim": ""}, {"claim": "  \n\t "}, {"claim": "x" * (MAX_CLAIM_CHARS + 1)},
        {"claim": "x" * 10_000}, {"claim": math.nan}, {"claim": math.inf}, {"claim": 10**400}, {"claim": 7},
        {"claim": True}, {"claim": [CLAIM]}, {"claim": {"text": CLAIM}},
    ],
    ids=["missing", "none", "empty", "blank", "501", "10000", "nan", "inf", "huge-int", "int", "bool", "list", "dict"],
)
async def test_a_claim_the_tool_refuses_is_the_callers_error_and_reads_no_memory(params: dict[str, Any]) -> None:  # C4
    memory = _Recalls()
    result = await _plain(memory).invoke(params, {"agent_id": "asker-1"})
    assert result.error == INVALID_CLAIM and is_caller_input_error(TOOL_ID, result.error)
    assert result.output is None and memory.calls == 0


async def test_the_bounds_an_extra_parameter_a_missing_asker_and_concurrent_calls() -> None:  # C5
    memory = _Recalls()
    tool = _plain(memory)
    edge = await tool.invoke({"claim": " " + "x" * MAX_CLAIM_CHARS + " "}, {"agent_id": "asker-1"})
    assert edge.error is None and edge.output == EMPTY_ANSWER and memory.calls == 1  # 500 after trimming: accepted
    extra = await tool.invoke({"claim": CLAIM, "k": 50}, {"agent_id": "asker-1"})
    assert extra.error == UNKNOWN_PARAMETER and is_caller_input_error(TOOL_ID, extra.error)
    for context in (None, {}, {"agent_id": ""}, {"agent_id": 5}):
        missing = await tool.invoke({"claim": CLAIM}, context)
        assert missing.error == NO_ASKER and not is_caller_input_error(TOOL_ID, missing.error)
    assert memory.calls == 1  # neither an extra parameter nor a missing asker reached the recall
    both = await asyncio.gather(*(tool.invoke({"claim": CLAIM}, {"agent_id": "asker-1"}) for _ in range(2)))
    assert [answer.output for answer in both] == [EMPTY_ANSWER, EMPTY_ANSWER] and memory.calls == 3  # one recall each


# --- failure ------------------------------------------------------------------------------------------------------


async def test_a_failing_check_says_it_could_not_run_and_a_cancellation_propagates(caplog: Any) -> None:  # C6
    with caplog.at_level(logging.WARNING, logger="probos.tools.corroboration_tool"):
        failed = await _plain(_Recalls(error=RuntimeError("store down"))).invoke({"claim": CLAIM}, {"agent_id": "asker-1"})
    assert failed.error == UNAVAILABLE and failed.output is None and not is_caller_input_error(TOOL_ID, failed.error)
    assert "the corroboration check failed for agent asker-1" in caplog.text
    with pytest.raises(asyncio.CancelledError):
        await _plain(_Recalls(error=asyncio.CancelledError())).invoke({"claim": CLAIM}, {"agent_id": "asker-1"})


# --- the extracted summary (rule k) -------------------------------------------------------------------------------


def _result(count: int, departments: list[str], *, corroborated: bool, cascade: bool) -> CorroborationResult:
    return CorroborationResult(
        query=CLAIM, requesting_agent_id="asker-1", corroborating_agent_count=count, independent_anchor_count=0,
        total_matching_episodes=count, anchor_independence_score=0.0, corroboration_score=0.5,
        is_corroborated=corroborated, cascade_risk=cascade, matching_agents=[], matching_departments=departments,
        anchor_summary={},
    )


# What get_verification_context returned at 19bab3ec for each branch (social_verification.py:714-732).
_SUMMARIES: dict[str, tuple[CorroborationResult | None, str]] = {
    "cascade": (
        _result(3, ["medical"], corroborated=True, cascade=True),
        "[CASCADE RISK: 3 crew echo this claim but none have independent evidence]",
    ),
    "one-department": (
        _result(2, ["medical"], corroborated=True, cascade=False),
        "[VERIFIED: 2 crew independently observed this across 1 department]",
    ),
    "two-departments": (
        _result(2, ["medical", "science"], corroborated=True, cascade=False),
        "[VERIFIED: 2 crew independently observed this across 2 departments]",
    ),
    "unverified": (
        _result(0, [], corroborated=False, cascade=False),
        "[UNVERIFIED: no independent corroboration found \u2014 treat as unconfirmed]",
    ),
    "unavailable": (None, "[VERIFICATION UNAVAILABLE]"),
}


@pytest.mark.parametrize("case", list(_SUMMARIES))
async def test_the_extracted_summary_is_what_the_verification_context_gave_byte_for_byte(case: str) -> None:  # C7
    result, line = _SUMMARIES[case]
    service = SocialVerificationService(episodic_memory=_Recalls(), config=SocialVerificationConfig())
    branch = AsyncMock(return_value=result) if result is not None else AsyncMock(side_effect=RuntimeError("down"))
    service.check_corroboration = branch  # type: ignore[method-assign]  # the branch's input; the text is downstream
    assert await service.get_verification_context("asker-1", CLAIM) == line
    if result is not None:
        assert verification_summary(result) == line


# --- registration, grant and classification -----------------------------------------------------------------------


async def test_registration_needs_the_flag_and_the_service_and_scopes_the_tool_to_the_crew() -> None:  # C8
    service = SocialVerificationService(episodic_memory=_Recalls(), config=SocialVerificationConfig())
    parts: dict[str, Any] = {"identity_registry": None, "callsign_registry": None, "ontology": None}
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        assert register_corroboration_tool(None, enabled=True, service=service, **parts) is False
        assert register_corroboration_tool(registry, enabled=False, service=service, **parts) is False
        assert register_corroboration_tool(registry, enabled=True, service=None, **parts) is False
        assert registry.get(TOOL_ID) is None
        assert register_corroboration_tool(registry, enabled=True, service=service, **parts) is True
        assert register_corroboration_tool(registry, enabled=True, service=service, **parts) is False
        for department in DEPARTMENTS:
            for rank in RANK_PERMISSIONS:
                assert registry.check_permission(
                    f"{department}-1", TOOL_ID, ToolPermission.READ, agent_department=department, agent_rank=rank,
                ), (department, rank)
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "guest-1", TOOL_ID, {"claim": CLAIM}, agent_department="hospitality", agent_rank="ensign",
            )
    finally:
        await permissions.stop()


def test_the_tool_is_a_gated_routine_lookup_plan_mode_may_call_and_no_text_reads_as_a_gap() -> None:  # C9
    assert TOOL_ID == "corroboration_query"
    assert tool_tier(TOOL_ID, reads_confined=False) == TIER_ROUTINE
    assert TOOL_ID in PLAN_MODE_TOOL_IDS and TOOL_ID in _GATED_TOOL_IDS and TOOL_ID in LOOKUP_TOOL_IDS
    assert (DEPARTMENTS, RANK_PERMISSIONS) == (drill_query_tool.DEPARTMENTS, drill_query_tool.RANK_PERMISSIONS)
    texts = {name: value for name, value in vars(module).items() if name.isupper() and type(value) is str}
    texts["description"] = _plain(_Recalls()).description
    assert {"PRIVACY_NOTE", "UNKNOWN_PARAMETER", "INVALID_CLAIM", "NO_ASKER", "UNAVAILABLE"} <= set(texts)
    assert [name for name, text in texts.items() if _CAPABILITY_GAP_RE.search(text)] == []
