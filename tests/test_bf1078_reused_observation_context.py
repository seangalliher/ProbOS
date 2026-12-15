"""BF-1078 (#2143, wave 5 slice 1): a reused observation, and a runtime whose reads raise.

- K1: ``_compose_dm_instructions`` reads the callsign registry and the ontology once
  each, inside a guard: an unreadable ontology costs the department grouping (the flat
  list stays), an unreadable registry costs the roster; the single calls and the
  chains no longer fail on a runtime property that raises.
- K2: ``decide`` starts each run without the skill text, so a single call after the
  Captain's switch loads this run's skills, and a chain's fallback still reuses the
  chain's own load, an empty one included (BF-180).
- K10: the routed chain's Oracle lookup hands back the context it replaced on the next
  run, so a refused lookup (a rank that fell) passes no earlier records to ANALYZE,
  COMPOSE or the single call, while a context preloaded since is kept.

Rigs: BF-1065's (a real ``CognitiveAgent`` on a real ``SubTaskExecutor`` whose QUERY
step passes the Oracle lookup to the real ``QueryHandler`` and its tier gate) for K10;
BF-1062 slice 2's (AD-983b's runtime, the real catalog, the Captain's switch through
the real route) for K2; a runtime holding a callsign registry whose ontology or
registry read raises (the BF-924 finding-4 shape) for K1.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s4_department_and_rank_for_the_skill_loaders as s4
from tests import test_bf1065_routed_chain_standing_and_skill_data as w1

_AGENT_TYPE = "science_officer"
_SENIOR = 0.9  # Rank.from_trust: senior, recall tier ORACLE (BF-1065's J9 table)
_ENSIGN = 0.3  # ensign, recall tier BASIC: the lookup is refused at its tier gate
_RECORDS = f"[records: {w1._QUERY_TEXT}]"  # what BF-1065's stand-in Oracle answers
_RECALL = "[recall preload: coolant loop]"
_NOTEBOOK = ("oracle_query", "notebook")  # no communication action: the chain returns None after triage
_REPLY = ("oracle_query", "ward_room_reply")  # phase 2 runs COMPOSE on the triage's seeds
_FLAT_ROSTER = "Available crew to DM: @Chapel, @Forge\n"


# --- K1: the DM roster's runtime reads are guarded -------------------------------------


class _Roster:
    """The one callsign registry read the roster makes."""

    def all_callsigns(self) -> dict[str, str]:
        return {_AGENT_TYPE: "sci-1", "engineering_officer": "Forge", "medical_officer": "Chapel"}


class _RosterRuntime:
    """A callsign registry, an ontology and a trust network; the ontology or the registry read may raise.

    Each property counts its reads and returns one object, so a second read renders the
    same text and only the count tells it apart (T13).
    """

    def __init__(self, unreadable: str = "") -> None:
        assert unreadable in ("", "ontology", "callsign_registry")
        self._unreadable = unreadable
        self.trust_network = s2._Trust({"sci-1": _ENSIGN})
        self.reads = {"ontology": 0, "callsign_registry": 0}
        self._ontology = s2._Ontology({
            _AGENT_TYPE: "science", "engineering_officer": "engineering", "medical_officer": "medical",
        })
        self._registry = _Roster()

    @property
    def ontology(self) -> Any:
        self.reads["ontology"] += 1
        if self._unreadable == "ontology":
            raise RuntimeError("ontology unavailable")
        return self._ontology

    @property
    def callsign_registry(self) -> Any:
        self.reads["callsign_registry"] += 1
        if self._unreadable == "callsign_registry":
            raise RuntimeError("registry unavailable")
        return self._registry


def _bare_agent(runtime: Any) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent.agent_type = _AGENT_TYPE
    agent._runtime = runtime
    return agent


def _crew_agent(runtime: Any) -> CognitiveAgent:
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = runtime
    return agent


def test_the_dm_roster_falls_back_to_the_flat_list_when_the_ontology_cannot_be_read() -> None:
    text = _bare_agent(_RosterRuntime("ontology"))._compose_dm_instructions()

    assert _FLAT_ROSTER in text, text
    assert "Engineering:" not in text


def test_an_unreadable_callsign_registry_costs_only_the_roster() -> None:
    text = _bare_agent(_RosterRuntime("callsign_registry"))._compose_dm_instructions(brief=True)

    assert "[DM @callsign]" in text
    assert "Available crew to DM" not in text


def test_the_routed_chain_carries_the_flat_roster_when_the_ontology_cannot_be_read() -> None:
    agent = _crew_agent(_RosterRuntime("ontology"))
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, s2._Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    observation = s4._observation()

    # notebook is not a communication action: the chain hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    assert _FLAT_ROSTER in observation["_crew_manifest"]


def test_a_proactive_single_call_reaches_the_model_when_the_ontology_cannot_be_read() -> None:
    agent = _crew_agent(_RosterRuntime("ontology"))
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({
        "intent": "proactive_think", "intent_id": "bf1078-k1", "context": "",
        "params": {"context_parts": {}},
    }))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1
    assert "@Forge" in repr(llm.last_request)


def test_the_dm_roster_reads_each_runtime_attribute_once() -> None:
    """One read each, the loop included: a property with a cost or a side effect is not read per crew member."""
    runtime = _RosterRuntime()

    text = _bare_agent(runtime)._compose_dm_instructions()

    assert "Engineering: @Forge" in text and "Medical: @Chapel" in text, text  # premise: grouped
    assert runtime.reads == {"ontology": 1, "callsign_registry": 1}


# --- K2: the skill text is this run's on every path ------------------------------------


def _think() -> dict:
    """A free proactive think showing one Ward Room thread, so the single call frames the skill text (AD-626)."""
    return {
        "intent": "proactive_think",
        "intent_id": "bf1078-k2",
        "context": "",
        "params": {"context_parts": {"ward_room_activity": [
            {"type": "thread", "thread_id": "t-1", "author": "Pike", "body": "Coolant reading is high."},
        ]}},
    }


def test_a_switch_between_two_single_calls_leaves_no_earlier_skill_text(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    llm = MockLLMClient()
    agent._llm_client = llm
    observation = _think()
    asyncio.run(agent.decide(observation))
    first = observation.get("_augmentation_skill_instructions", "")
    assert "# all-aug body" in first and "# sci-aug body" in first, first  # premise: run 1 loads both
    assert "# sci-aug body" in repr(llm.last_request)  # premise: the request carries the text
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")

    asyncio.run(agent.decide(observation))

    second = observation.get("_augmentation_skill_instructions", "")
    assert "# sci-aug body" not in second, second
    assert "# all-aug body" in second, second
    assert "# sci-aug body" not in repr(llm.last_request)
    assert sorted(e.name for e in agent._augmentation_skills_used) == ["all-aug"]


def test_a_chain_fallback_still_reuses_the_chain_s_own_skill_load(tmp_path: Path) -> None:
    """External chain (AD-632f): the preload loads once, the chain falls back, the single call reuses it."""
    runtime, _client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    llm = MockLLMClient()
    agent._llm_client = llm
    loads: list[str] = []
    real_load = agent._load_augmentation_skills

    def counting_load(intent: str) -> str:
        loads.append(intent)
        return real_load(intent)

    agent._load_augmentation_skills = counting_load  # type: ignore[method-assign]
    agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")
    agent._execute_sub_task_chain = AsyncMock(return_value=None)  # type: ignore[method-assign]

    asyncio.run(agent.decide(_think()))

    assert loads == ["proactive_think"]
    assert "# sci-aug body" in repr(llm.last_request)


@pytest.mark.parametrize("reused", [False, True], ids=["fresh", "reused"])
def test_an_external_chain_s_empty_preload_is_not_loaded_again_by_the_fallback(tmp_path: Path, reused: bool) -> None:
    """External chain (AD-632f) whose preload loads nothing: the fallback reuses that empty load (BF-180)."""
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    agent._llm_client = MockLLMClient()
    lengths: list[int] = []
    real_load = agent._load_augmentation_skills

    def counting_load(intent: str) -> str:
        text = real_load(intent)
        lengths.append(len(text))
        return text

    agent._load_augmentation_skills = counting_load  # type: ignore[method-assign]
    agent._execute_sub_task_chain = AsyncMock(return_value=None)  # type: ignore[method-assign]
    observation = _think()
    if reused:
        agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")
        asyncio.run(agent.decide(observation))
        assert lengths and lengths[0] > 0, lengths  # premise: run 1's preload loads both skills
    s2._switch(client, "sci-1", "all-aug", False, "off for this agent")
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")
    lengths.clear()
    agent._pending_sub_task_chain = SimpleNamespace(source="bf1078-external")

    asyncio.run(agent.decide(observation))

    assert lengths == [0], lengths


# --- K10: the Oracle context is this run's ---------------------------------------------


class _SeesTheRecords:
    """ANALYZE with no model call: it keeps the Oracle context it is shown, then asks Ship's Records."""

    def __init__(self, actions: tuple[str, ...]) -> None:
        self._actions = list(actions)
        self.seen: list[Any] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.seen.append(context.get("_oracle_context"))
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": list(self._actions), "oracle_query_text": w1._QUERY_TEXT},
            success=True,
        )


class _ComposeSees:
    """COMPOSE with no model call: it builds the real Ward Room compose request and keeps its user prompt."""

    def __init__(self) -> None:
        self.user_prompts: list[str] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        _system_prompt, user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        self.user_prompts.append(user_prompt)
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _routed(
    agent: CognitiveAgent, observation: dict, actions: tuple[str, ...], compose: _ComposeSees | None = None,
) -> tuple[_SeesTheRecords, Any]:
    """One routed run on ``observation``: (the ANALYZE stand-in, the chain's decision)."""
    analyze = _SeesTheRecords(actions)
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, w1._RecordsQuery(agent._runtime))
    executor.register_handler(SubTaskType.ANALYZE, analyze)
    if compose is not None:
        executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    return analyze, asyncio.run(agent._execute_chain_with_intent_routing(observation))


def _rank_falls(agent: CognitiveAgent) -> None:
    agent._runtime.trust_network.scores[agent.id] = _ENSIGN


def test_a_refused_second_lookup_hands_compose_no_earlier_records() -> None:
    agent, oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    compose = _ComposeSees()
    _first, decision = _routed(agent, observation, _REPLY, compose)
    assert decision is not None and _RECORDS in compose.user_prompts[-1]  # premise: run 1's COMPOSE has them
    _rank_falls(agent)

    second, decision = _routed(agent, observation, _REPLY, compose)

    assert decision is not None and len(compose.user_prompts) == 2
    assert oracle.queries == [w1._QUERY_TEXT]  # run 2's lookup was refused at the tier gate
    assert second.seen == [None]
    assert _RECORDS not in compose.user_prompts[-1], compose.user_prompts[-1]


def test_the_recall_context_a_lookup_replaced_comes_back_on_the_next_run() -> None:
    agent, oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    observation["_oracle_context"] = _RECALL  # the recall preload, as _recall_relevant_memories writes it
    first, _ = _routed(agent, observation, _NOTEBOOK)
    assert first.seen == [_RECALL] and observation["_oracle_context"] == _RECORDS  # premise: replaced
    _rank_falls(agent)

    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert oracle.queries == [w1._QUERY_TEXT]
    assert second.seen == [_RECALL]
    assert observation.get("_oracle_context") == _RECALL


@pytest.mark.parametrize("which", ["other_text", "equal_text"])
def test_a_context_preloaded_between_runs_is_kept(which: str) -> None:
    """A caller's fresh preload is kept, even when its text equals the lookup's (identity, not equality)."""
    agent, _oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    _routed(agent, observation, _NOTEBOOK)
    assert observation["_oracle_context"] == _RECORDS  # premise: run 1's lookup wrote
    fresh = "[recall preload: a later recall]" if which == "other_text" else "".join(["[records: ", w1._QUERY_TEXT, "]"])
    observation["_oracle_context"] = fresh
    _rank_falls(agent)

    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert second.seen == [fresh]
    assert observation["_oracle_context"] == fresh


def test_a_preloaded_context_with_no_lookup_survives_two_runs() -> None:
    agent, oracle = w1._officer_with_records(_ENSIGN)
    observation = s4._observation()
    observation["_oracle_context"] = _RECALL

    first, _ = _routed(agent, observation, _NOTEBOOK)
    second, _ = _routed(agent, observation, _NOTEBOOK)

    assert oracle.queries == []
    assert first.seen == [_RECALL] and second.seen == [_RECALL]
    assert observation["_oracle_context"] == _RECALL


def test_a_single_call_after_a_routed_lookup_renders_no_earlier_records() -> None:
    agent, _oracle = w1._officer_with_records(_SENIOR)
    observation = s4._observation()
    _routed(agent, observation, _NOTEBOOK)
    assert observation["_oracle_context"] == _RECORDS  # premise: run 1's lookup wrote
    agent.set_sub_task_executor(None)  # the next decide takes the Ward Room single call
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide(observation))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1
    assert _RECORDS not in repr(llm.last_request)
    assert "_oracle_context" not in observation
