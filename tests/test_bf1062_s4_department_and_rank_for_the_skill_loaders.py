"""BF-1062 slice 4 (#2150): the skill loaders read an agent's department from
the ontology and its rank from live trust on each independent call (a routed
chain's steps share one reading), never from an attribute on the agent.

Rig: slice 2's. AD-983b's runtime provides a real DB-less ``SkillGrantStore`` and a
real ``CognitiveSkillCatalog`` over ``SKILL.md`` files written here, and the
Captain's switch goes through the real route. The agent is a real
``CognitiveAgent`` whose runtime holds a stand-in ontology and trust network,
the two services the loaders read (``s2._StandingRuntime``). Readers driven:

- augmentation: ``_load_augmentation_skills``;
- the routed chain (``_execute_chain_with_intent_routing``): the ANALYZE trigger
  list and the ``_agent_rank`` the chain-step compositions read (a stand-in
  ANALYZE records both), then the trigger load;
- the routed chain's phase 2: a communication triage moves trust inside ANALYZE,
  and COMPOSE renders its skill list with the real Ward Room builder; the list
  keeps the turn's one reading;
- the three one-shot compositions and ``_execute_sub_task_chain``'s unseeded
  rank: an AST check (``_decide_via_llm`` needs a model client);
- a runtime one of whose two service attributes raises (the shape of BF-924
  finding 4): the augmentation load, ``/skill loaded`` and ``decide`` (with a
  ``MockLLMClient``) keep the other half and finish.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import io
import logging
import re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from rich.console import Console

from probos.cognitive import cognitive_agent as cognitive_agent_module
from probos.cognitive import standing_orders
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_ward_room_compose_prompt
from probos.crew_profile import Rank
from probos.experience.commands.commands_skill import cmd_skill
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, min rank, intents, triggers. AD-983b's rig adds
# science-skill and eng-skill (discovery, ensign, no triggers), which no path
# here loads.
_S4_SKILLS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("all-aug", "augmentation", "*", "ensign", "proactive_think", ""),
    ("sci-aug", "augmentation", "science", "ensign", "proactive_think", ""),
    ("eng-aug", "augmentation", "engineering", "ensign", "proactive_think", ""),
    ("cmd-aug", "augmentation", "*", "commander", "proactive_think", ""),
    ("all-note", "augmentation", "*", "ensign", "", "notebook"),
    ("sci-note", "augmentation", "science", "ensign", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "ensign", "", "notebook"),
    ("cmd-note", "augmentation", "*", "commander", "", "notebook"),
)
_EVERY_AUG = ["all-aug", "cmd-aug", "eng-aug", "sci-aug"]
_EVERY_NOTE = ["all-note", "cmd-note", "eng-note", "sci-note"]
_AGENT_TYPE = "science_officer"  # not in standing_orders._AGENT_DEPARTMENTS
_DEPARTMENTS = {_AGENT_TYPE: "science"}
_ENSIGN = 0.3  # below TRUST_LIEUTENANT (0.5)
_COMMANDER = 0.75  # TRUST_COMMANDER (0.7) <= score < TRUST_SENIOR (0.85)


def _write_skill(
    root: Path, name: str, activation: str, department: str, min_rank: str,
    intents: str, triggers: str,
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
        f"  probos-min-rank: {min_rank}",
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

    for row in _S4_SKILLS:
        _write_skill(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


def _officer(
    runtime: Any, agent_id: str = "sci-1", *,
    ontology: bool = True, trust: bool = True, score: float = _ENSIGN,
) -> tuple[CognitiveAgent, Any]:
    """A real science_officer with no department or rank attribute; its runtime holds the services."""
    trust_network = s2._Trust({agent_id: score})
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = _AGENT_TYPE
    agent.callsign = agent_id
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    agent._runtime = s2._StandingRuntime(
        s2._Ontology(dict(_DEPARTMENTS)) if ontology else None,
        trust_network if trust else None,
    )
    return agent, trust_network


class _Down:
    """An ontology and a trust network whose reads fail."""

    def get_agent_department(self, agent_type: str) -> str:
        raise RuntimeError("ontology down")

    def get_score(self, agent_id: str) -> float:
        raise RuntimeError("trust down")


class _OneUnreadable:
    """A runtime holding the two services the skill readers read, one of whose attribute reads raises.

    The shape of BF-924 finding 4 (a runtime property that fails). Its own copy, not
    an import from that test module. The readable half is a science ensign (sci-1).
    """

    def __init__(self, unreadable: str) -> None:
        assert unreadable in ("ontology", "trust_network")
        self._unreadable = unreadable
        self._ontology = s2._Ontology(dict(_DEPARTMENTS))
        self._trust = s2._Trust({"sci-1": _ENSIGN})

    @property
    def ontology(self) -> Any:
        if self._unreadable == "ontology":
            raise RuntimeError("ontology unavailable")
        return self._ontology

    @property
    def trust_network(self) -> Any:
        if self._unreadable == "trust_network":
            raise RuntimeError("trust network unavailable")
        return self._trust


class _CommandRuntime(_OneUnreadable):
    """``/skill loaded``'s runtime: the real catalog, a registry holding one agent, and the two services."""

    def __init__(self, unreadable: str, agent: Any, catalog: Any) -> None:
        super().__init__(unreadable)
        self.cognitive_skill_catalog = catalog
        self.registry = SimpleNamespace(get=lambda agent_id: agent if agent_id == agent.id else None)


# --- the resolution -------------------------------------------------------------


def test_the_resolution_reads_the_ontology_and_live_trust() -> None:
    from probos.cognitive.skill_catalog import read_skill_standing

    ontology = s2._Ontology(dict(_DEPARTMENTS))
    trust = s2._Trust({"sci-1": _ENSIGN})

    def standing(agent_type: str = _AGENT_TYPE) -> tuple[str | None, str | None]:
        return read_skill_standing(
            ontology=ontology, trust_network=trust, agent_type=agent_type, agent_id="sci-1",
        )

    assert standing() == ("science", "ensign")
    for score, rank in ((0.5, "lieutenant"), (0.7, "commander"), (0.85, "senior_officer"), (1, "senior_officer")):
        trust.scores["sci-1"] = score
        assert standing() == ("science", rank)
    assert standing("unassigned_type") == (None, "senior_officer")


def test_a_missing_failing_or_malformed_service_means_no_filter() -> None:
    from probos.cognitive.skill_catalog import read_skill_standing

    def standing(ontology: Any, trust_network: Any) -> tuple[str | None, str | None]:
        return read_skill_standing(
            ontology=ontology, trust_network=trust_network, agent_type=_AGENT_TYPE, agent_id="sci-1",
        )

    assert standing(None, None) == (None, None)
    assert standing(_Down(), _Down()) == (None, None)
    assert standing(MagicMock(), MagicMock()) == (None, None)
    assert standing(s2._Ontology({_AGENT_TYPE: ""}), s2._Trust({"sci-1": True})) == (None, None)
    # Each half on its own.
    assert standing(s2._Ontology(dict(_DEPARTMENTS)), None) == ("science", None)
    assert standing(None, s2._Trust({"sci-1": _ENSIGN})) == (None, "ensign")


# --- augmentation loader --------------------------------------------------------


def test_augmentation_offers_only_the_department_and_live_rank_defaults(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)

    assert s2._augmented(agent) == ["all-aug", "sci-aug"]


def test_augmentation_promotion_counts_from_the_next_call(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    assert s2._augmented(agent) == ["all-aug", "sci-aug"]
    trust.scores["sci-1"] = _COMMANDER

    assert s2._augmented(agent) == ["all-aug", "cmd-aug", "sci-aug"]


def test_augmentation_reads_neither_agent_attribute(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent.department = "engineering"  # type: ignore[attr-defined]
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    assert s2._augmented(agent) == ["all-aug", "sci-aug"]


def test_augmentation_with_one_service_filters_by_that_half_only(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)

    assert s2._augmented(_officer(runtime, trust=False)[0]) == ["all-aug", "cmd-aug", "sci-aug"]
    assert s2._augmented(_officer(runtime, ontology=False)[0]) == ["all-aug", "eng-aug", "sci-aug"]


def test_the_switch_applies_after_the_live_defaults(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    s2._switch(client, "sci-1", "cmd-aug", True, "above rank, for this agent")
    s2._switch(client, "sci-1", "sci-aug", False, "off for this agent")

    assert s2._augmented(_officer(runtime, "sci-1")[0]) == ["all-aug", "cmd-aug"]
    assert s2._augmented(_officer(runtime, "sci-2")[0]) == ["all-aug", "sci-aug"]


def test_without_an_ontology_or_trust_network_the_loader_answers_as_today(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    bare, _trust = _officer(runtime)
    bare._runtime = None
    assert s2._augmented(bare) == _EVERY_AUG

    for services in ((MagicMock(), MagicMock()), (_Down(), _Down())):
        agent, _trust = _officer(runtime)
        agent._runtime = s2._StandingRuntime(*services)
        assert s2._augmented(agent) == _EVERY_AUG


# --- the routed chain: trigger list, rank in the context, trigger load ------------


class _Seeing:
    """ANALYZE with no model call: it records the trigger list and the rank it is handed."""

    def __init__(self) -> None:
        self.triggers: dict[str, list[str]] | None = None
        self.rank: object = "not reached"

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.triggers = context.get("_eligible_triggers")
        self.rank = context.get("_agent_rank")
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["notebook"]}, success=True,
        )


def _observation() -> dict:
    """A Ward Room notification from Pike: the intent the routed chain serves."""
    return {
        "intent": s2._CHAIN_INTENT,
        "intent_id": "bf1062-s4",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }


def _chain(agent: Any) -> tuple[dict[str, list[str]], list[str], object]:
    """One routed chain: (the trigger list ANALYZE sees, the skills the load loads, the rank in the context)."""
    seeing = _Seeing()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, seeing)
    agent.set_sub_task_executor(executor)
    # notebook is not a communication action: the chain loads, then hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(_observation())) is None
    advertised = {tag: sorted(names) for tag, names in (seeing.triggers or {}).items()}
    loaded = sorted(e.name for e in agent._augmentation_skills_used)
    return advertised, loaded, seeing.rank


def test_the_routed_chain_reads_once_for_its_three_readers(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)

    advertised, loaded, rank = _chain(agent)

    assert advertised == {"notebook": ["all-note", "sci-note"]}
    assert loaded == ["all-note", "sci-note"]
    assert rank == "ensign"


def test_a_promotion_moves_the_chain_on_its_next_run(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    assert _chain(agent) == ({"notebook": ["all-note", "sci-note"]}, ["all-note", "sci-note"], "ensign")
    trust.scores["sci-1"] = _COMMANDER

    assert _chain(agent) == (
        {"notebook": ["all-note", "cmd-note", "sci-note"]},
        ["all-note", "cmd-note", "sci-note"],
        "commander",
    )


def test_the_chain_reads_neither_agent_attribute(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent.department = "engineering"  # type: ignore[attr-defined]
    agent.rank = Rank.SENIOR  # type: ignore[attr-defined]

    assert _chain(agent) == ({"notebook": ["all-note", "sci-note"]}, ["all-note", "sci-note"], "ensign")


def test_without_services_the_list_advertises_what_the_load_loads(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = None

    advertised, loaded, rank = _chain(agent)

    assert advertised == {"notebook": loaded}
    assert loaded == _EVERY_NOTE
    assert rank is None


# --- the routed chain's phase 2: one reading for the whole turn -------------------


class _TriagedThenPromoted(_Seeing):
    """ANALYZE intends a reply and a notebook entry, then trust moves: a promotion lands mid-turn."""

    def __init__(self, trust: Any) -> None:
        super().__init__()
        self._trust = trust

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.triggers = context.get("_eligible_triggers")
        self.rank = context.get("_agent_rank")
        self._trust.scores["sci-1"] = _COMMANDER
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["ward_room_reply", "notebook"]}, success=True,
        )


class _Composing:
    """COMPOSE with no model call: it renders the real Ward Room prompt and records its skill list and rank."""

    def __init__(self) -> None:
        self.rank: object = "not reached"
        self.skills: list[str] = []

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.rank = context.get("_agent_rank")
        system_prompt, _user_prompt = _build_ward_room_compose_prompt(
            context, prior_results,
            context.get("_callsign", "agent"), context.get("_department", "unassigned"),
        )
        self.skills = sorted(re.findall(r'<skill name="([^"]+)"', system_prompt))
        return SubTaskResult(
            sub_task_type=SubTaskType.COMPOSE, name=spec.name,
            result={"output": "Logged, Pike."}, success=True,
        )


def _turn(agent: Any, trust: Any) -> tuple[object, object, list[str], list[str]]:
    """One routed turn through phase 2: (ANALYZE's rank, COMPOSE's rank, COMPOSE's skill list, the trigger load)."""
    analyze, compose = _TriagedThenPromoted(trust), _Composing()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, analyze)
    executor.register_handler(SubTaskType.COMPOSE, compose)  # EVALUATE and REFLECT are optional steps
    agent.set_sub_task_executor(executor)
    # ward_room_reply is a communication action: phase 2 runs on the triage's seeds.
    decision = asyncio.run(agent._execute_chain_with_intent_routing(_observation()))
    # REFLECT has no handler here and yields an empty result, which the decision prefers to COMPOSE's output:
    # the decision's text is not the evidence; COMPOSE's own record says it ran.
    assert decision is not None and compose.rank != "not reached"
    loaded = sorted(e.name for e in agent._augmentation_skills_used)
    return analyze.rank, compose.rank, compose.skills, loaded


def _commander_skills(names: list[str]) -> list[str]:
    return [name for name in names if name.startswith("cmd-")]


def test_phase_two_composes_on_the_routed_chain_s_one_reading(tmp_path: Path) -> None:
    """Trust moves between ANALYZE and COMPOSE; the turn's composed skill list keeps the turn's one reading."""
    runtime, _client = _rig(tmp_path)
    agent, trust = _officer(runtime)
    standing_orders.set_skill_catalog(runtime.cognitive_skill_catalog)
    try:
        first = _turn(agent, trust)
        second = _turn(agent, trust)
    finally:
        standing_orders.set_skill_catalog(None)

    analyze_rank, compose_rank, composed, loaded = first
    assert (analyze_rank, compose_rank) == ("ensign", "ensign")
    assert loaded == ["all-note", "sci-note"]
    assert "all-note" in composed
    assert _commander_skills(composed) == []
    # The move was real: the next turn reads it, and COMPOSE then lists the commander's skills.
    analyze_rank, compose_rank, composed, loaded = second
    assert (analyze_rank, compose_rank) == ("commander", "commander")
    assert loaded == ["all-note", "cmd-note", "sci-note"]
    assert _commander_skills(composed) == ["cmd-aug", "cmd-note"]


# --- a service that cannot be read costs its half only (BF-924 finding 4's shape) ---


def test_the_runtime_reader_reads_each_service_in_its_own_guard(caplog: Any) -> None:
    from probos.cognitive.skill_catalog import read_runtime_skill_standing

    def standing(runtime: Any) -> tuple[str | None, str | None]:
        return read_runtime_skill_standing(runtime, agent_type=_AGENT_TYPE, agent_id="sci-1")

    def logged() -> list[str]:
        return [r.getMessage() for r in caplog.records if r.getMessage().startswith("BF-1062: ")]

    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.skill_catalog"):
        assert standing(None) == (None, None)
        assert standing(object()) == (None, None)
        assert standing(s2._StandingRuntime(s2._Ontology(dict(_DEPARTMENTS)), s2._Trust({"sci-1": _ENSIGN}))) == (
            "science", "ensign",
        )
        assert logged() == []
        assert standing(_OneUnreadable("ontology")) == (None, "ensign")
        assert standing(_OneUnreadable("trust_network")) == ("science", None)
    assert logged() == [
        "BF-1062: ontology read failed for sci-1",
        "BF-1062: trust network read failed for sci-1",
    ]


def test_an_unreadable_ontology_leaves_the_rank_filtering(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable("ontology")

    assert s2._augmented(agent) == ["all-aug", "eng-aug", "sci-aug"]
    assert cognitive_agent_module._skill_standing(agent) == (None, "ensign")


def test_an_unreadable_trust_network_leaves_the_department_filtering(tmp_path: Path) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable("trust_network")

    assert s2._augmented(agent) == ["all-aug", "cmd-aug", "sci-aug"]
    assert cognitive_agent_module._skill_standing(agent) == ("science", None)


@pytest.mark.parametrize(
    ("unreadable", "header", "offered", "withheld"),
    [
        ("ontology", ("rank=ensign", "department=?"), ("all-aug", "eng-aug", "sci-aug"), "cmd-aug"),
        ("trust_network", ("department=science", "rank=?"), ("all-aug", "cmd-aug", "sci-aug"), "eng-aug"),
    ],
    ids=["ontology", "trust_network"],
)
def test_skill_loaded_finishes_and_filters_by_the_readable_half(
    tmp_path: Path, unreadable: str, header: tuple[str, ...], offered: tuple[str, ...], withheld: str,
) -> None:
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    buf = io.StringIO()

    asyncio.run(cmd_skill(
        _CommandRuntime(unreadable, agent, runtime.cognitive_skill_catalog),
        Console(file=buf, force_terminal=False, width=160),
        "loaded sci-1 proactive_think",
    ))

    out = buf.getvalue()
    for token in header + offered:
        assert token in out, out
    assert withheld not in out, out


@pytest.mark.parametrize("unreadable", ["ontology", "trust_network"])
def test_decide_runs_when_a_service_cannot_be_read(tmp_path: Path, unreadable: str) -> None:
    """``decide`` on a plain task intent passes the augmentation load and the task composition, then calls the model."""
    runtime, _client = _rig(tmp_path)
    agent, _trust = _officer(runtime)
    agent._runtime = _OneUnreadable(unreadable)
    llm = MockLLMClient()
    agent._llm_client = llm

    decision = asyncio.run(agent.decide({"intent": "bf1062_s4_task", "params": {"message": "Log the coolant reading."}}))

    assert isinstance(decision, dict) and decision.get("action") != "error", decision
    assert llm.call_count >= 1


# --- caller side ----------------------------------------------------------------


def _owned_nodes(tree: ast.AST) -> list[tuple[str, ast.AST]]:
    """Every node, with the name of the innermost function that holds it."""
    found: list[tuple[str, ast.AST]] = []

    def visit(node: ast.AST, owner: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else owner
            found.append((inner, child))
            visit(child, inner)

    visit(tree, "<module>")
    return found


def _called(node: ast.AST) -> str:
    if not isinstance(node, ast.Call):
        return ""
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def test_every_skill_reader_of_the_agent_takes_the_resolution() -> None:
    nodes = _owned_nodes(ast.parse(inspect.getsource(cognitive_agent_module)))
    calls = [(owner, node) for owner, node in nodes if isinstance(node, ast.Call)]

    standing = Counter(
        owner for owner, call in calls
        if _called(call) == "_skill_standing" and [ast.unparse(a) for a in call.args] == ["self"]
    )
    assert standing == Counter({
        "_decide_via_llm": 3,
        "_execute_sub_task_chain": 1,
        "_execute_chain_with_intent_routing": 1,
        "_load_augmentation_skills": 1,
    })

    def filters(call: ast.Call) -> tuple[str | None, str | None]:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        return keywords.get("department"), keywords.get("agent_rank")

    readers = Counter(
        (owner, _called(call), filters(call)) for owner, call in calls
        if _called(call) in {
            "compose_instructions", "get_eligible_triggers",
            "find_triggered_skills", "find_augmentation_skills",
        }
    )
    assert readers == Counter({
        ("_decide_via_llm", "compose_instructions", (None, "_skill_standing(self)[1]")): 3,
        ("_execute_chain_with_intent_routing", "get_eligible_triggers", ("_skill_dept", "_skill_rank")): 1,
        ("_execute_chain_with_intent_routing", "find_triggered_skills", ("department", "rank_val")): 2,
        ("_load_augmentation_skills", "find_augmentation_skills", ("department", "rank_val")): 1,
    })

    assigns = {(owner, ast.unparse(node)) for owner, node in nodes if isinstance(node, ast.Assign)}
    for binding in (
        ("_load_augmentation_skills", "department, rank_val = _skill_standing(self)"),
        ("_execute_chain_with_intent_routing", "_skill_dept, _skill_rank = _skill_standing(self)"),
        ("_execute_chain_with_intent_routing", "department, rank_val = (_skill_dept, _skill_rank)"),
        ("_execute_sub_task_chain", "observation['_agent_rank'] = _skill_standing(self)[1]"),
        ("_execute_chain_with_intent_routing", "observation['_agent_rank'] = _skill_rank"),
    ):
        assert binding in assigns, binding

    attribute_reads = [
        owner for owner, call in calls
        if _called(call) == "getattr" and len(call.args) >= 2
        and ast.unparse(call.args[0]) == "self"
        and ast.unparse(call.args[1]) in ("'department'", "'rank'")
        and owner in ("_load_augmentation_skills", "_decide_via_llm")
    ]
    assert attribute_reads == []
