"""BF-1062 slice 2 (#2150): the augmentation, trigger and intent paths follow the
Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
AD-983b's ``_api_runtime``) over a real DB-less ``SkillGrantStore`` and a real
``CognitiveSkillCatalog`` scanning ``SKILL.md`` files written here. Each path is
then driven through its real consumer on ``CognitiveAgent``:

- augmentation: ``_load_augmentation_skills``;
- trigger: ``_execute_chain_with_intent_routing`` on a real ``SubTaskExecutor``
  whose QUERY and ANALYZE are stand-ins with no model call (the AD-1347 S4 rig).
  Its undeclared-action lookup runs only after a communication chain's COMPOSE,
  so it is held by an AST check and by the catalog call with its arguments;
- intent: ``handle_intent`` on AD-596b's agent rig (perceive and decide mocked).

``department`` and ``rank`` come from the agent's runtime (BF-1062 slice 4):
``_crew`` gives it a stand-in ontology (science) and trust network (an
ensign's score), the two services the loaders read.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import textwrap
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.types import IntentMessage
from tests import test_cognitive_skill_596b as ad596b
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, intents, triggers. AD-983b's rig adds
# science-skill (discovery, science, do_science) and eng-skill (discovery,
# engineering, do_engineering).
_PATH_SKILLS: tuple[tuple[str, str, str, str, str], ...] = (
    ("all-aug", "augmentation", "*", "proactive_think", ""),
    ("sci-aug", "augmentation", "science", "proactive_think", ""),
    ("eng-aug", "augmentation", "engineering", "proactive_think", ""),
    ("all-note", "augmentation", "*", "", "notebook"),
    ("sci-note", "augmentation", "science", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "", "notebook"),
    ("eng-endorse", "augmentation", "engineering", "", "endorse"),
)
_CHAIN_INTENT = "ward_room_notification"
_CATALOG_LOGGER = "probos.cognitive.skill_catalog"


def _write_skill_md(
    root: Path, name: str, activation: str, department: str, intents: str, triggers: str,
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
        "  probos-min-rank: ensign",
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

    for row in _PATH_SKILLS:
        _write_skill_md(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


def _switch(client: TestClient, agent: str, skill: str, enabled: bool, reason: str) -> None:
    resp = client.post(
        f"/api/agent/{agent}/capabilities/set",
        json={"kind": "skill", "id": skill, "enabled": enabled, "reason": reason},
    )
    assert resp.status_code == 200, resp.text


def _rows(runtime: Any, agent: str) -> list[tuple[str, bool, str]]:
    return sorted(
        (g.skill_name, g.is_restriction, g.reason)
        for g in runtime.skill_grant_store.get_active_grants_sync(agent)
    )


_ENSIGN_TRUST = 0.3  # below TRUST_LIEUTENANT (0.5): Rank.from_trust gives ensign


class _Ontology:
    """The one ontology read the skill loaders make (BF-1062 slice 4)."""

    def __init__(self, departments: dict[str, str]) -> None:
        self._departments = departments

    def get_agent_department(self, agent_type: str) -> str | None:
        return self._departments.get(agent_type)


class _Trust:
    """The one trust read the skill loaders make; a test may move a score (a promotion)."""

    def __init__(self, scores: dict[str, Any]) -> None:
        self.scores = scores

    def get_score(self, agent_id: str) -> Any:
        return self.scores.get(agent_id, 0.5)


class _StandingRuntime:
    """A runtime holding only the two services the skill loaders read; nothing else is wired."""

    def __init__(self, ontology: Any = None, trust_network: Any = None) -> None:
        self.ontology = ontology
        self.trust_network = trust_network


def _crew(runtime: Any, agent_id: str) -> Any:
    """A real science ensign holding the real catalog (attached as onboarding does).

    BF-1062 slice 4: the loaders read department from the ontology and rank from
    live trust through the agent's runtime; the agent carries neither attribute.
    """
    agent = CognitiveAgent(agent_id=agent_id, instructions="Test instructions.", runtime=None)
    agent.agent_type = "science_officer"
    agent.callsign = agent_id
    agent._runtime = _StandingRuntime(
        _Ontology({"science_officer": "science"}), _Trust({agent_id: _ENSIGN_TRUST}),
    )
    agent._cognitive_skill_catalog = runtime.cognitive_skill_catalog
    return agent


def _augmented(agent: Any, intent: str = "proactive_think") -> list[str]:
    """The augmentation skills one turn loads (AD-626), checked against the text it injects."""
    text = agent._load_augmentation_skills(intent)
    names = sorted(e.name for e in agent._augmentation_skills_used)
    assert all(f"# {name} body" in text for name in names), text
    return names


class _Query:
    """QUERY with no reads: the triage needs a result, not thread context."""

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(sub_task_type=SubTaskType.QUERY, name=spec.name, result={}, success=True)


class _Analysis:
    """ANALYZE's JSON contract with no model call."""

    def __init__(self, actions: list[str]) -> None:
        self._actions = actions

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": list(self._actions)}, success=True,
        )


def _triggered(agent: Any) -> list[str]:
    """The skills one routed chain loads for ``notebook`` (AD-643a), checked against the text."""
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, _Query())
    executor.register_handler(SubTaskType.ANALYZE, _Analysis(["notebook"]))
    agent.set_sub_task_executor(executor)
    observation: dict = {
        "intent": _CHAIN_INTENT,
        "intent_id": "bf1062-s2",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }
    # notebook is not a communication action: the chain loads the triggered
    # skills, then hands the turn back to the single call (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(observation)) is None
    names = sorted(e.name for e in agent._augmentation_skills_used)
    text = observation.get("_augmentation_skill_instructions", "")
    assert all(f"# {name} body" in text for name in names), text
    return names


def _discovered(runtime: Any, agent_id: str, intent: str = "do_science") -> str | None:
    """The skill ``handle_intent`` activates for an intent the agent does not handle, or None."""
    agent = ad596b.TestHandleIntentSkills()._make_agent(catalog=runtime.cognitive_skill_catalog)
    agent.id = agent_id
    result = asyncio.run(agent.handle_intent(IntentMessage(intent=intent, target_agent_id=None)))
    if not agent.decide.called:
        assert result is None
        return None
    return agent.decide.call_args[0][0]["cognitive_skill_name"]


# --- augmentation path -------------------------------------------------------


def test_augmentation_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    assert _augmented(agent) == ["all-aug", "sci-aug"]
    _switch(client, "sci-1", "sci-aug", False, "off for this agent")

    assert _augmented(agent) == ["all-aug"]
    assert _rows(runtime, "sci-1") == [("sci-aug", True, "off for this agent")]


def test_augmentation_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-aug", False, "off")
    assert _augmented(agent) == ["all-aug"]
    _switch(client, "sci-1", "sci-aug", True, "on again")

    assert _augmented(agent) == ["all-aug", "sci-aug"]
    assert _rows(runtime, "sci-1") == [("sci-aug", False, "on again")]


def test_augmentation_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-aug", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.find_augmentation_skills(
        "proactive_think", department="science", agent_rank="ensign",
    )

    assert _augmented(_crew(runtime, "sci-2")) == sorted(e.name for e in unattributed)
    assert _augmented(_crew(runtime, "sci-2")) == ["all-aug", "sci-aug"]
    assert _augmented(_crew(runtime, "sci-1")) == ["all-aug"]
    assert _rows(runtime, "sci-2") == []


def test_augmentation_grant_outside_department_adds_only_a_skill_that_augments_the_intent(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-aug", "eng-skill", "eng-note"):
        _switch(client, "sci-1", skill, True, "cross-train")
    agent = _crew(runtime, "sci-1")

    # eng-skill is a discovery skill and eng-note declares no intent: granted, not augmenting.
    assert _augmented(agent) == ["all-aug", "eng-aug", "sci-aug"]
    assert _augmented(agent, "direct_message") == []
    assert _augmented(_crew(runtime, "sci-2")) == ["all-aug", "sci-aug"]


# --- trigger path ------------------------------------------------------------


def test_trigger_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    assert _triggered(agent) == ["all-note", "sci-note"]
    _switch(client, "sci-1", "sci-note", False, "off for this agent")

    assert _triggered(agent) == ["all-note"]
    assert _rows(runtime, "sci-1") == [("sci-note", True, "off for this agent")]


def test_trigger_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = _crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-note", False, "off")
    assert _triggered(agent) == ["all-note"]
    _switch(client, "sci-1", "sci-note", True, "on again")

    assert _triggered(agent) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-1") == [("sci-note", False, "on again")]


def test_trigger_agent_without_rows_unchanged_beside_a_switched_off_peer(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.find_triggered_skills(
        ["notebook"], _CHAIN_INTENT, department="science", agent_rank="ensign",
    )

    assert _triggered(_crew(runtime, "sci-2")) == sorted(e.name for e in unattributed)
    assert _triggered(_crew(runtime, "sci-2")) == ["all-note", "sci-note"]
    assert _triggered(_crew(runtime, "sci-1")) == ["all-note"]
    assert _rows(runtime, "sci-2") == []


def test_trigger_grant_outside_department_adds_only_a_skill_an_intended_action_triggers(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-note", "eng-endorse", "eng-aug"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # eng-endorse is triggered by endorse, eng-aug by no action and not by this intent.
    assert _triggered(_crew(runtime, "sci-1")) == ["all-note", "eng-note", "sci-note"]
    assert _triggered(_crew(runtime, "sci-2")) == ["all-note", "sci-note"]


def test_the_undeclared_action_lookup_does_not_name_a_switched_off_skill_as_missed(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "off")
    catalog = runtime.cognitive_skill_catalog

    # The arguments cognitive_agent.py passes for one undeclared tag (AD-643b).
    def missed(agent_id: str) -> list[str]:
        return sorted(e.name for e in catalog.find_triggered_skills(
            ["notebook"], _CHAIN_INTENT,
            department="science", agent_rank="ensign", agent_id=agent_id,
        ))

    assert missed("sci-1") == ["all-note"]
    assert missed("sci-2") == ["all-note", "sci-note"]


def test_both_trigger_lookups_of_the_routing_chain_pass_the_agent_id() -> None:
    # The undeclared-action lookup runs only after a communication chain's
    # COMPOSE, which the rig above does not reach; the caller seam is held here.
    source = textwrap.dedent(inspect.getsource(CognitiveAgent._execute_chain_with_intent_routing))
    calls = [
        node for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "find_triggered_skills"
    ]
    assert len(calls) == 2
    for call in calls:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        assert keywords.get("agent_id") == "self.id", keywords


# --- intent path -------------------------------------------------------------


def test_intent_off_makes_the_agent_self_deselect(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _discovered(runtime, "sci-1") == "science-skill"
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _discovered(runtime, "sci-1") is None
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_intent_on_after_off_activates_the_skill_again(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _discovered(runtime, "sci-1") is None
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _discovered(runtime, "sci-1") == "science-skill"
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on again")]


def test_intent_agent_without_rows_unchanged_beside_a_switched_off_peer(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _discovered(runtime, "sci-2") == "science-skill"
    assert _discovered(runtime, "sci-1") is None
    assert _rows(runtime, "sci-2") == []


def test_intent_grant_adds_nothing_and_the_path_rule_still_holds(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-skill", "eng-aug"):
        _switch(client, "sci-1", skill, True, "cross-train")
    catalog = runtime.cognitive_skill_catalog

    def names(intent: str, agent_id: str) -> list[str]:
        return [e.name for e in catalog.find_by_intent(intent, agent_id=agent_id)]

    # The path has no department filter: a peer without the grant gets eng-skill too.
    assert names("do_science", "sci-1") == ["science-skill"]
    assert names("do_engineering", "sci-1") == ["eng-skill"]
    assert names("do_engineering", "sci-2") == ["eng-skill"]
    # eng-aug is granted but augmentation-only: never discovered.
    assert names("proactive_think", "sci-1") == []
    assert _discovered(runtime, "sci-2", "do_engineering") == "eng-skill"


# --- no agent id; read failure -------------------------------------------------


def test_without_an_agent_id_every_path_answers_as_before(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    catalog = runtime.cognitive_skill_catalog

    def answers() -> tuple[list[Any], list[Any], list[Any]]:
        return (
            catalog.find_augmentation_skills("proactive_think", department="science", agent_rank="ensign"),
            catalog.find_triggered_skills(["notebook"], _CHAIN_INTENT, department="science", agent_rank="ensign"),
            catalog.find_by_intent("do_science"),
        )

    before = answers()
    for skill in ("sci-aug", "sci-note", "science-skill"):
        _switch(client, "sci-1", skill, False, "off")
    _switch(client, "sci-1", "eng-aug", True, "on")

    assert answers() == before
    assert [sorted(e.name for e in found) for found in before] == [
        ["all-aug", "sci-aug"], ["all-note", "sci-note"], ["science-skill"],
    ]


def test_a_grant_store_read_failure_is_logged_at_warning_and_the_turn_continues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, _client = _rig(tmp_path)

    def _down(*_args: Any, **_kwargs: Any) -> list[Any]:
        raise RuntimeError("grant store down")

    monkeypatch.setattr(runtime.skill_grant_store, "get_active_grants_sync", _down)
    caplog.clear()
    caplog.set_level(logging.WARNING, logger=_CATALOG_LOGGER)

    _augmented(_crew(runtime, "sci-1"))  # answers; does not raise

    warnings = [
        r for r in caplog.records
        if r.name == _CATALOG_LOGGER and r.levelno == logging.WARNING
        and "skill grant read failed" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "sci-1" in warnings[0].getMessage()
