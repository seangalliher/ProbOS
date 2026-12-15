"""BF-1065 (#2143, wave 1 slice 1): the routed chain's skill text and recall tier,
the crew roster's ontology guard, and the rank ``leadership-feedback`` declares.

- J1: a reused observation never carries an earlier run's skill bodies into the
  next request (the routed chain removes the key before its lookup).
- J9: the routed chain's recall tier comes from the live rank the chain already
  reads for its skill readers (BF-263, BF-1062 slice 4): a senior officer by trust
  with no Oracle billet passes the Oracle query, and an ensign reads BASIC.
- J11: ``_build_crew_complement`` reads the ontology inside its guard, so a runtime
  whose ``ontology`` property raises costs the roster, not a direct-message ``decide``.
- J5: the shipped ``leadership-feedback`` skill declares a catalog rank.

Rigs: slice 2's (AD-983b's runtime, a real catalog, the Captain's switch through
the real route) for J1; a real ``CognitiveAgent`` on a real ``SubTaskExecutor``
whose QUERY step passes the Oracle lookup to the real ``QueryHandler`` for J9;
slice 4's ``_OneUnreadable`` runtime for J11; the real catalog over
``config/skills`` and ``/skill validate``'s own context for J5.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import textwrap
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.skill_catalog import _RANK_ORDER, CognitiveSkillCatalog
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from probos.cognitive.sub_tasks.query import QueryHandler
from probos.crew_profile import Rank
from probos.earned_agency import RecallTier
from probos.experience.commands.commands_skill import _build_shell_validation_context
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s4_department_and_rank_for_the_skill_loaders as s4

_SHIPPED_SKILLS = Path(__file__).resolve().parent.parent / "config" / "skills"
_AGENT_TYPE = "science_officer"
_NOTE_BODIES = ("# all-note body", "# sci-note body")  # slice 2's notebook skills for a science ensign
_QUERY_TEXT = "coolant loop history"


# --- J1: a run's skill text is this run's ------------------------------------------


class _Replying:
    """ANALYZE with no model call: a reply and a notebook entry, so phase 2 runs on the seeds."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["ward_room_reply", "notebook"]}, success=True,
        )


class _ComposeRequest:
    """COMPOSE with no model call: it builds the real Ward Room compose request and keeps its system prompt."""

    def __init__(self) -> None:
        self.system_prompt: str | None = None

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.system_prompt, _user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _compose_request(agent: Any, observation: dict) -> str:
    """One routed turn through phase 2 on ``observation``: the system prompt COMPOSE built."""
    compose = _ComposeRequest()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, _Replying())
    executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    decision = asyncio.run(agent._execute_chain_with_intent_routing(observation))
    assert decision is not None and compose.system_prompt is not None
    return compose.system_prompt


def _notebook_run(agent: Any, observation: dict) -> None:
    """One routed run on ``observation`` whose triage intends ``notebook`` only."""
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, s2._Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    # notebook is not a communication action: the chain loads, then hands the turn to the single call (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None


def _switch_the_notebook_skills_off(client: Any) -> None:
    for skill in ("all-note", "sci-note"):
        s2._switch(client, "sci-1", skill, False, "off for this agent")


def test_a_switch_between_two_runs_leaves_no_skill_body_in_the_compose_request(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = s4._observation()
    first = _compose_request(agent, observation)
    assert all(body in first for body in _NOTE_BODIES), first  # premise: run 1 sends both bodies
    _switch_the_notebook_skills_off(client)

    second = _compose_request(agent, observation)

    assert agent._augmentation_skills_used == []
    assert not any(body in second for body in _NOTE_BODIES), second
    assert "_augmentation_skill_instructions" not in observation


def test_a_second_run_that_loads_no_triggered_skill_carries_no_earlier_body(tmp_path: Path) -> None:
    runtime, client = s2._rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = s4._observation()
    _notebook_run(agent, observation)
    text = observation.get("_augmentation_skill_instructions", "")
    assert all(body in text for body in _NOTE_BODIES), text  # premise: run 1 wrote both bodies
    _switch_the_notebook_skills_off(client)

    _notebook_run(agent, observation)

    assert agent._augmentation_skills_used == []
    assert "_augmentation_skill_instructions" not in observation


# --- J9: the recall tier is the live rank's ----------------------------------------


class _Oracle:
    """Ship's Records with no store: it answers every query and records it."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query_formatted(
        self, *, query_text: str, agent_id: str, k_per_tier: int, tiers: Any, max_chars: int,
    ) -> str:
        self.queries.append(query_text)
        return f"[records: {query_text}]"


class _Ontology:
    """The two ontology reads the routed chain makes: department (skills) and post (billet clearance)."""

    def __init__(self, clearance: str = "") -> None:
        self._clearance = clearance

    def get_agent_department(self, agent_type: str) -> str | None:
        return "science" if agent_type == _AGENT_TYPE else None

    def get_post_for_agent(self, agent_type: str) -> Any:
        return SimpleNamespace(clearance=self._clearance) if agent_type == _AGENT_TYPE else None


class _ShipRuntime:
    """A runtime holding the ontology, the trust network and the Oracle; nothing else is wired."""

    def __init__(self, ontology: Any, trust_network: Any, oracle: Any) -> None:
        self.ontology = ontology
        self.trust_network = trust_network
        self.oracle = oracle


class _RecordsQuery:
    """QUERY: the triage's step reads nothing; the Oracle lookup step goes to the real QueryHandler and its tier gate."""

    def __init__(self, runtime: Any) -> None:
        self._real = QueryHandler(runtime)

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        if spec.name == "oracle-agentic-lookup":
            return await self._real(spec, context, prior_results)
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name, result={}, success=True)


class _AsksTheRecords:
    """ANALYZE with no model call: it asks Ship's Records and intends a notebook entry (no phase 2)."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["oracle_query", "notebook"], "oracle_query_text": _QUERY_TEXT},
            success=True,
        )


def _officer_with_records(score: float | None, clearance: str = "") -> tuple[CognitiveAgent, _Oracle]:
    """A real science_officer; ``score`` None means no trust network on its runtime."""
    oracle = _Oracle()
    trust = None if score is None else s2._Trust({"sci-1": score})
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = _ShipRuntime(_Ontology(clearance), trust, oracle)
    return agent, oracle


def _records_run(agent: CognitiveAgent) -> dict:
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, _RecordsQuery(agent._runtime))
    executor.register_handler(SubTaskType.ANALYZE, _AsksTheRecords())
    agent.set_sub_task_executor(executor)
    observation = s4._observation()
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    return observation


@pytest.mark.parametrize(("score", "answered"), [(0.9, True), (0.3, False)], ids=["senior_officer", "ensign"])
def test_the_oracle_query_follows_the_live_rank(score: float, answered: bool) -> None:
    """No Oracle billet (post clearance ""): the live rank alone decides the gate."""
    agent, oracle = _officer_with_records(score)

    observation = _records_run(agent)

    if answered:
        assert oracle.queries == [_QUERY_TEXT]
        assert observation.get("_oracle_context") == f"[records: {_QUERY_TEXT}]"
    else:
        assert oracle.queries == []
        assert "_oracle_context" not in observation


@pytest.mark.parametrize(
    ("score", "tier"),
    [(0.3, RecallTier.BASIC), (0.6, RecallTier.ENHANCED), (0.75, RecallTier.FULL), (0.9, RecallTier.ORACLE)],
    ids=["ensign", "lieutenant", "commander", "senior_officer"],
)
def test_the_recall_tier_is_the_live_rank_s(score: float, tier: RecallTier) -> None:
    agent, _oracle = _officer_with_records(score)

    assert _records_run(agent)["_recall_tier"] == tier


def test_an_agent_rank_attribute_is_not_read() -> None:
    """No trust network: the rank-less default (ENHANCED); an attribute on the agent never counts."""
    agent, oracle = _officer_with_records(None)
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    observation = _records_run(agent)

    assert observation["_recall_tier"] == RecallTier.ENHANCED
    assert oracle.queries == []


def test_an_oracle_billet_still_grants_the_oracle_to_an_ensign() -> None:
    agent, oracle = _officer_with_records(0.3, clearance="ORACLE")

    observation = _records_run(agent)

    assert observation["_recall_tier"] == RecallTier.ORACLE
    assert oracle.queries == [_QUERY_TEXT]


def test_the_recall_tier_takes_the_chain_s_one_reading() -> None:
    """No agent rank attribute, no extra trust read: the tier uses the chain's one ``_skill_standing``."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(CognitiveAgent._execute_chain_with_intent_routing)))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]

    rank_reads = [
        ast.unparse(call) for call in calls
        if s4._called(call) == "getattr" and len(call.args) >= 2 and ast.unparse(call.args[1]) == "'rank'"
    ]
    assert rank_reads == []
    assert [s4._called(call) for call in calls].count("_skill_standing") == 1
    assert "from_trust" not in [s4._called(call) for call in calls]
    assigns = {ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.Assign)}
    assert "_rank = Rank(_skill_rank) if _skill_rank else None" in assigns


# --- J11: the roster's ontology read is guarded -------------------------------------


def test_the_crew_complement_is_empty_when_the_ontology_cannot_be_read() -> None:
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent.agent_type = _AGENT_TYPE
    agent._runtime = s4._OneUnreadable("ontology")

    assert agent._build_crew_complement() == ""


def test_a_direct_message_decide_returns_a_decision_when_the_ontology_cannot_be_read() -> None:
    """The direct-message request builds its temporal block, which holds the roster (BF-924 finding-4 shape)."""
    agent = CognitiveAgent(agent_id="sci-1", instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = "sci-1"
    agent._runtime = s4._OneUnreadable("ontology")
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({
        "intent": "direct_message", "params": {"text": "What is the coolant reading?"},
    }))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1


# --- J5: the shipped skills declare catalog ranks -----------------------------------


def _shipped_catalog() -> CognitiveSkillCatalog:
    catalog = CognitiveSkillCatalog(skills_dir=_SHIPPED_SKILLS)  # no DB: the scan fills the cache
    asyncio.run(catalog.scan_and_register())
    return catalog


def test_no_shipped_skill_declares_a_rank_the_catalog_does_not_know() -> None:
    """``/skill validate``'s own context (no skill registry, no callsigns): no rank error on any shipped skill."""
    results = asyncio.run(_shipped_catalog().validate_all(_build_shell_validation_context(SimpleNamespace())))

    assert "leadership-feedback" in {r.skill_name for r in results}
    rank_errors = [(r.skill_name, e) for r in results for e in r.errors if e.startswith("Invalid rank")]
    assert rank_errors == []


@pytest.mark.parametrize("rank", sorted(_RANK_ORDER))
def test_leadership_feedback_reaches_every_rank_as_before(rank: str) -> None:
    """An unknown rank already read as ensign, so declaring ensign changes nobody's skills."""
    found = _shipped_catalog().find_augmentation_skills(intent_name="proactive_think", agent_rank=rank)

    assert "leadership-feedback" in {entry.name for entry in found}
