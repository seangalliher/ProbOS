"""BF-1062 slice 3b (#2150): the six chain-step compositions (ANALYZE and COMPOSE
of a communication chain) follow the Captain's per-agent skill switch.

The switch runs through the real route over slice 3's rig (a real DB-less
``SkillGrantStore`` and a real ``CognitiveSkillCatalog`` over ``SKILL.md`` files).
Each prompt builder is called with a chain context and composes through the real
``get_step_instructions``: nothing is patched but the module wiring the runtime
does at startup. The chain fills ``_agent_id`` before any handler runs
(``CognitiveAgent._execute_sub_task_chain`` and ``_execute_chain_with_intent_routing``).
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.sub_tasks import analyze, compose
from tests import test_bf1062_s2_skill_paths_agent_overlay as s2
from tests import test_bf1062_s3_descriptions_and_profile_agent_overlay as s3

_BUILDERS: dict[str, Any] = {**analyze._ANALYSIS_MODES, **compose._COMPOSITION_MODES}
_MODES = sorted(_BUILDERS)
_ID_KEYWORD = "context.get('_agent_id') or None"


def _context(agent_id: str | None) -> dict[str, Any]:
    """The chain context a science crew member's handlers read (keys set by CognitiveAgent)."""
    context: dict[str, Any] = {
        "_agent_type": s3._AGENT_TYPE,
        "_callsign": "Scout",
        "_department": "science",
        "_agent_rank": None,
        "_skill_profile": None,
        "context": "Pike: log the coolant reading.",
        "params": {"author_callsign": "Pike", "channel_name": "Science", "text": "Log it."},
    }
    if agent_id is not None:
        context["_agent_id"] = agent_id
    return context


def _skills(mode: str, agent_id: str | None) -> list[str]:
    system_prompt, _user_prompt = _BUILDERS[mode](_context(agent_id), [], "Scout", "science")
    return s3._listed(system_prompt)


def test_the_builders_are_the_six_this_slice_names() -> None:
    assert _MODES == [
        "dm_comprehension", "dm_response", "proactive_observation",
        "situation_review", "thread_analysis", "ward_room_response",
    ]


@pytest.mark.parametrize("mode", _MODES)
def test_each_step_composition_follows_the_switch(
    mode: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = s3._rig(tmp_path)
    s3._wire_standing_orders(monkeypatch, runtime)
    assert _skills(mode, "sci-1") == s3._SCIENCE_DEFAULTS
    s2._switch(client, "sci-1", "science-skill", False, "off for this agent")

    assert _skills(mode, "sci-1") == ["all-note", "sci-note"]
    assert _skills(mode, "sci-2") == s3._SCIENCE_DEFAULTS


def test_the_six_step_compositions_pass_the_agent_id() -> None:
    # The caller-side seam: every get_step_instructions call in the two step modules.
    for module, expected in ((analyze, 3), (compose, 3)):
        tree = ast.parse(inspect.getsource(module))
        calls = [
            node for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "get_step_instructions"
        ]
        assert len(calls) == expected, module.__name__
        for call in calls:
            keywords = {kw.arg: ast.unparse(kw.value) for kw in call.keywords}
            assert keywords.get("agent_id") == _ID_KEYWORD, (module.__name__, keywords)


@pytest.mark.parametrize("mode", _MODES)
def test_without_an_agent_id_each_step_composition_answers_as_before(
    mode: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime, client = s3._rig(tmp_path)
    s3._wire_standing_orders(monkeypatch, runtime)
    s2._switch(client, "sci-1", "science-skill", False, "off")

    assert _skills(mode, None) == s3._SCIENCE_DEFAULTS
    empty = _context("")
    system_prompt, _user = _BUILDERS[mode](empty, [], "Scout", "science")
    assert s3._listed(system_prompt) == s3._SCIENCE_DEFAULTS
