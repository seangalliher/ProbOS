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
