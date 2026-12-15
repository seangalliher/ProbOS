"""BF-1062 slice 3 (#2150): the readers that tell a crew member, a prompt or the
Captain which skills an agent has follow the Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
AD-983b's ``_api_runtime``) over a real DB-less ``SkillGrantStore`` and a real
``CognitiveSkillCatalog`` scanning ``SKILL.md`` files written here (slice 2's
writer). Each reader is driven through its consumer:

- composed instructions: ``standing_orders.compose_instructions`` and
  ``get_step_instructions``, plus an AST check that the three compositions in
  ``cognitive_agent.py`` pass ``agent_id=self.id`` (``_decide_via_llm`` needs a
  model client);
- Service Record: the real ``AgentCapitalService.get_consolidated_profile`` over
  AD-885's lens runtime;
- proactive context: no skill read since BF-1069 (#2143 I1) deleted the block
  whose output was discarded (the contract's F2);
- ANALYZE trigger list: the real ``_execute_chain_with_intent_routing`` on slice
  2's chain rig; the stand-in ANALYZE records the ``_eligible_triggers`` it is
  handed, the value ``analyze._format_trigger_awareness`` renders;
- SkillBridge unified profile: the real ``SkillBridge.get_unified_profile``.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import re
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from probos.acm import AgentCapitalService
from probos.cognitive import cognitive_agent as cognitive_agent_module
from probos.cognitive import standing_orders
from probos.cognitive.skill_bridge import SkillBridge
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.skill_framework import SkillProfile
from tests import test_ad885_acm_unified_lens as ad885
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_cognitive_skill_596b as ad596b
from tests.test_ad983b_capability_enablement import _api_runtime

# name, activation, department, intents, triggers. AD-983b's rig adds
# science-skill (discovery, science) and eng-skill (discovery, engineering),
# neither with triggers.
_S3_SKILLS: tuple[tuple[str, str, str, str, str], ...] = (
    ("all-note", "augmentation", "*", "", "notebook"),
    ("sci-note", "augmentation", "science", "", "notebook"),
    ("eng-note", "augmentation", "engineering", "", "notebook"),
    ("eng-endorse", "augmentation", "engineering", "", "endorse"),
    ("eng-scan", "discovery", "engineering", "do_scan", "scan"),
)
_SCIENCE_DEFAULTS = ["all-note", "sci-note", "science-skill"]
_SCIENCE_TRIGGERS = {"notebook": ["all-note", "sci-note"]}
_EVERY_SKILL = [
    "all-note", "eng-endorse", "eng-note", "eng-scan", "eng-skill", "sci-note", "science-skill",
]
_AGENT_TYPE = "scout"  # standing_orders._AGENT_DEPARTMENTS maps it to science
_CATALOG_LOGGER = "probos.cognitive.skill_catalog"

_switch = s2._switch
_rows = s2._rows


def _rig(tmp_path: Path) -> tuple[Any, TestClient]:
    """AD-983b's runtime (real stores, real catalog) over the skills above."""
    from probos.api import create_app

    for row in _S3_SKILLS:
        s2._write_skill_md(tmp_path / "skills", *row)
    runtime, _agent = _api_runtime(tmp_path)
    return runtime, TestClient(create_app(runtime))


# --- composed instructions (standing orders, tier 7) ---------------------------


def _wire_standing_orders(monkeypatch: pytest.MonkeyPatch, runtime: Any) -> None:
    """The catalog the runtime wires at startup (runtime.py:3640-3642); no other module state."""
    monkeypatch.setattr(standing_orders, "_skill_catalog", runtime.cognitive_skill_catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", None)
    monkeypatch.setattr(standing_orders, "_billet_registry", None)
    monkeypatch.setattr(standing_orders, "_step_router", None)


def _listed(text: str) -> list[str]:
    """The skills an ``<available_skills>`` block lists (AD-631)."""
    return sorted(re.findall(r'<skill name="([^"]+)"', text))


def _composed(tmp_path: Path, agent_id: str | None = None) -> str:
    kwargs: dict[str, Any] = {} if agent_id is None else {"agent_id": agent_id}
    return standing_orders.compose_instructions(
        _AGENT_TYPE, "", orders_dir=tmp_path / "orders", **kwargs,
    )


def test_composed_instructions_off_removes_a_department_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    assert _listed(_composed(tmp_path, "sci-1")) == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_composed_instructions_on_after_off_returns_the_skill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _listed(_composed(tmp_path, "sci-1")) == _SCIENCE_DEFAULTS
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on again")]


def test_composed_instructions_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _composed(tmp_path, "sci-2") == _composed(tmp_path)
    assert _listed(_composed(tmp_path, "sci-2")) == _SCIENCE_DEFAULTS
    assert _listed(_composed(tmp_path, "sci-1")) == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-2") == []


def test_composed_instructions_grant_outside_department_lists_the_skill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    for skill in ("eng-skill", "eng-endorse"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # The list has no activation rule: a granted discovery skill and a granted
    # augmentation skill are both listed.
    assert _listed(_composed(tmp_path, "sci-1")) == [
        "all-note", "eng-endorse", "eng-skill", "sci-note", "science-skill",
    ]
    assert _listed(_composed(tmp_path, "sci-2")) == _SCIENCE_DEFAULTS


def test_step_instructions_forward_the_agent_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    _switch(client, "sci-1", "science-skill", False, "off")

    def step(agent_id: str) -> list[str]:
        return _listed(standing_orders.get_step_instructions(
            _AGENT_TYPE, "", "analyze", orders_dir=tmp_path / "orders", agent_id=agent_id,
        ))

    assert step("sci-1") == ["all-note", "sci-note"]
    assert step("sci-2") == _SCIENCE_DEFAULTS


def test_the_three_compositions_of_a_turn_pass_the_agent_id() -> None:
    # _decide_via_llm needs a model client, so the caller seam is held here.
    tree = ast.parse(inspect.getsource(cognitive_agent_module))
    calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "compose_instructions"
    ]
    assert len(calls) == 3
    for call in calls:
        keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
        assert keywords.get("agent_id") == "self.id", keywords


# --- Service Record (ACM consolidated profile, block 7) ------------------------


def _service_record(tmp_path: Path, runtime: Any, agent_id: str) -> list[str]:
    """The cognitive skills ``GET /api/crew/{id}/record`` shows for a science ensign."""
    acm = AgentCapitalService(data_dir=tmp_path / "acm")  # not started: lifecycle reads answer REGISTERED
    lens = ad885._LensRuntime(
        cognitive_skill_catalog=runtime.cognitive_skill_catalog,
        profile_store=ad885._ProfileStore(ad885._CrewProfile(department="science", rank="ensign")),
    )
    record = asyncio.run(acm.get_consolidated_profile(agent_id, lens))
    names = sorted(s["name"] for s in record["cognitive_skills"])
    assert record["cognitive_skill_count"] == len(names)
    return names


def test_service_record_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]


def test_service_record_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS


def test_service_record_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")

    assert _service_record(tmp_path, runtime, "sci-2") == _SCIENCE_DEFAULTS
    assert _service_record(tmp_path, runtime, "sci-1") == ["all-note", "sci-note"]
    assert _rows(runtime, "sci-2") == []


def test_service_record_grant_outside_department_lists_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")

    assert _service_record(tmp_path, runtime, "sci-1") == [
        "all-note", "eng-skill", "sci-note", "science-skill",
    ]
    assert _service_record(tmp_path, runtime, "sci-2") == _SCIENCE_DEFAULTS


def test_a_grant_store_read_failure_leaves_the_service_record_on_the_defaults_and_warns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    runtime, _client = _rig(tmp_path)

    def _down(*_args: Any, **_kwargs: Any) -> list[Any]:
        raise RuntimeError("grant store down")

    monkeypatch.setattr(runtime.skill_grant_store, "get_active_grants_sync", _down)
    caplog.clear()
    caplog.set_level(logging.WARNING, logger=_CATALOG_LOGGER)

    assert _service_record(tmp_path, runtime, "sci-1") == _SCIENCE_DEFAULTS

    warnings = [
        r for r in caplog.records
        if r.name == _CATALOG_LOGGER and r.levelno == logging.WARNING
        and "skill grant read failed" in r.getMessage()
    ]
    assert len(warnings) == 1
    assert "sci-1" in warnings[0].getMessage()


# --- proactive context ---------------------------------------------------------


def test_the_proactive_context_reads_no_skill_list() -> None:
    # BF-1069 (#2143 I1): this test asserted the agent id of the block's
    # get_descriptions call. That block never delivered its result (F2) and is
    # deleted, so the context makes no skill read at all.
    catalog = ad596b._make_catalog_mock(descriptions=[])
    loop, rt = ad596b.TestGatherContextSkills()._make_loop_and_rt(catalog=catalog)
    rt.ontology.get_agent_department.return_value = "science"
    rt.trust_network.get_score.return_value = 0.5
    agent = MagicMock()
    agent.id = "sci-1"
    agent.agent_type = _AGENT_TYPE

    asyncio.run(loop._gather_context(agent, 0.5))

    catalog.get_descriptions.assert_not_called()


# --- ANALYZE trigger list ------------------------------------------------------


class _SeeingAnalysis:
    """ANALYZE with no model call; it records the trigger list it is handed."""

    def __init__(self) -> None:
        self.seen: dict[str, list[str]] | None = None

    async def __call__(self, spec: Any, context: dict, prior_results: list) -> SubTaskResult:
        self.seen = context.get("_eligible_triggers")
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name,
            result={"intended_actions": ["notebook"]}, success=True,
        )


def _observation() -> dict:
    return {
        "intent": s2._CHAIN_INTENT,
        "intent_id": "bf1062-s3",
        "context": "Pike: log the coolant reading.",
        "params": {
            "thread_id": "t-1", "channel_name": "Science", "is_dm_channel": False,
            "author_id": "pike-1", "author_callsign": "Pike",
            "title": "Coolant", "text": "Log the coolant reading.",
        },
    }


def _advertised(agent: Any, observation: dict | None = None) -> dict[str, list[str]]:
    """The trigger list ANALYZE is given on one routed chain (AD-643b)."""
    analysis = _SeeingAnalysis()
    executor = SubTaskExecutor(config=None)
    executor.register_handler(SubTaskType.QUERY, s2._Query())
    executor.register_handler(SubTaskType.ANALYZE, analysis)
    agent.set_sub_task_executor(executor)
    obs = _observation() if observation is None else observation
    # notebook is not a communication action: the chain hands the turn back (None).
    assert asyncio.run(agent._execute_chain_with_intent_routing(obs)) is None
    return {tag: sorted(names) for tag, names in (analysis.seen or {}).items()}


def test_trigger_list_off_removes_a_department_default(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    assert _advertised(agent) == _SCIENCE_TRIGGERS
    _switch(client, "sci-1", "sci-note", False, "off for this agent")

    assert _advertised(agent) == {"notebook": ["all-note"]}
    assert _rows(runtime, "sci-1") == [("sci-note", True, "off for this agent")]


def test_trigger_list_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    _switch(client, "sci-1", "sci-note", False, "off")
    assert _advertised(agent) == {"notebook": ["all-note"]}
    _switch(client, "sci-1", "sci-note", True, "on again")

    assert _advertised(agent) == _SCIENCE_TRIGGERS


def test_trigger_list_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "sci-note", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.get_eligible_triggers(
        department="science", agent_rank="ensign",
    )

    assert _advertised(s2._crew(runtime, "sci-2")) == {
        tag: sorted(names) for tag, names in unattributed.items()
    }
    assert _advertised(s2._crew(runtime, "sci-2")) == _SCIENCE_TRIGGERS
    assert _advertised(s2._crew(runtime, "sci-1")) == {"notebook": ["all-note"]}
    assert _rows(runtime, "sci-2") == []


def test_trigger_list_grant_adds_only_an_augmentation_skill_that_declares_triggers(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    for skill in ("eng-endorse", "eng-scan", "eng-skill"):
        _switch(client, "sci-1", skill, True, "cross-train")

    # eng-scan declares a trigger but is a discovery skill; eng-skill declares none.
    assert _advertised(s2._crew(runtime, "sci-1")) == {
        "endorse": ["eng-endorse"], "notebook": ["all-note", "sci-note"],
    }
    assert _advertised(s2._crew(runtime, "sci-2")) == _SCIENCE_TRIGGERS


def test_a_reused_observation_never_carries_an_older_trigger_list(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    agent = s2._crew(runtime, "sci-1")
    observation = _observation()
    assert _advertised(agent, observation) == _SCIENCE_TRIGGERS
    for skill in ("all-note", "sci-note"):
        _switch(client, "sci-1", skill, False, "off")

    assert _advertised(agent, observation) == {}


# --- SkillBridge unified profile -----------------------------------------------


class _NoDevelopmentalSkills:
    """The T3 side, not under test here: an agent with no developmental skills."""

    async def get_profile(self, agent_id: str) -> SkillProfile:
        return SkillProfile(agent_id=agent_id)


def _profiled(
    runtime: Any, agent_id: str, department: str | None = "science", agent_rank: str | None = "ensign",
) -> list[str]:
    bridge = SkillBridge(
        catalog=runtime.cognitive_skill_catalog,
        skill_registry=None,  # type: ignore[arg-type]  # not read by get_unified_profile
        skill_service=_NoDevelopmentalSkills(),  # type: ignore[arg-type]
    )
    profile = asyncio.run(bridge.get_unified_profile(
        agent_id, department=department, agent_rank=agent_rank,
    ))
    assert all(c["kind"] == "cognitive" for c in profile.cognitive_skills)
    return sorted(c["name"] for c in profile.cognitive_skills)


def test_unified_profile_off_removes_and_on_after_off_returns_the_skill(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    assert _profiled(runtime, "sci-1") == _SCIENCE_DEFAULTS
    _switch(client, "sci-1", "science-skill", False, "off")
    assert _profiled(runtime, "sci-1") == ["all-note", "sci-note"]
    _switch(client, "sci-1", "science-skill", True, "on again")

    assert _profiled(runtime, "sci-1") == _SCIENCE_DEFAULTS


def test_unified_profile_agent_without_rows_unchanged_beside_a_switched_off_peer(
    tmp_path: Path,
) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "peer off")
    unattributed = runtime.cognitive_skill_catalog.list_entries(
        department="science", min_rank="ensign",
    )

    assert _profiled(runtime, "sci-2") == sorted(e.name for e in unattributed)
    assert _profiled(runtime, "sci-2") == _SCIENCE_DEFAULTS
    assert _profiled(runtime, "sci-1") == ["all-note", "sci-note"]


def test_unified_profile_grant_outside_department_enters_it(tmp_path: Path) -> None:
    runtime, client = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")
    _switch(client, "sci-1", "sci-note", False, "off")

    assert _profiled(runtime, "sci-1") == ["all-note", "eng-skill", "science-skill"]
    assert _profiled(runtime, "sci-2") == _SCIENCE_DEFAULTS
    # With no department or rank the profile already holds every skill: the
    # grant adds nothing there, the restriction still removes.
    every_but_sci_note = [name for name in _EVERY_SKILL if name != "sci-note"]
    assert _profiled(runtime, "sci-1", None, None) == every_but_sci_note


# --- no agent id ---------------------------------------------------------------


def test_without_an_agent_id_every_reader_answers_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = _rig(tmp_path)
    _wire_standing_orders(monkeypatch, runtime)
    catalog = runtime.cognitive_skill_catalog

    def answers() -> tuple[Any, Any, str]:
        return (
            catalog.get_descriptions(department="science", agent_rank="ensign"),
            catalog.get_eligible_triggers(department="science", agent_rank="ensign"),
            _composed(tmp_path),
        )

    before = answers()
    for skill in ("science-skill", "sci-note"):
        _switch(client, "sci-1", skill, False, "off")
    _switch(client, "sci-1", "eng-endorse", True, "on")

    assert answers() == before
    assert sorted(name for name, _desc, _sid in before[0]) == _SCIENCE_DEFAULTS
    assert {tag: sorted(names) for tag, names in before[1].items()} == _SCIENCE_TRIGGERS
    assert _listed(before[2]) == _SCIENCE_DEFAULTS
