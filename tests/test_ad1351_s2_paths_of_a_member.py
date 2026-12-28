"""AD-1351 slice 2 (#1650): each path that speaks for a crew member through the ship's client asks her model.

The real client, router and wiring over slice 1's in-process transport; each path is driven through its own entry.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.crew_client import crew_client
from probos.cognitive.dm.reply_pipeline import DmReplyContext, DmReplyPipeline
from probos.cognitive.dm_sanity_gate import DmSanityGate
from probos.cognitive.sub_task import SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks import AnalyzeHandler, ComposeHandler, EvaluateHandler, ReflectHandler
from probos.dm_reply import DmReply
from probos.events import EventType
from probos.substrate.identity import generate_agent_id
from probos.tools.delegate_task_tool import DelegateTaskTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from tests.test_ad859a_agentic_executor import _make_runtime
from tests.test_ad934_deliberate import _runtime as _deliberate_runtime
from tests.test_ad1072_agentic_tools import _Agent, _callsign_registry, _delegation_runtime
from tests.test_ad1327_verifier_tier import _HOSTS, _NAMES
from tests.test_ad1351_crew_model_profile import (
    CREW,
    OWN,
    SCOUT,
    _Models,
    _reports,
    _ship,
    fake,  # noqa: F401  (a fixture)
)
from tests.test_ad1351_no_profile_golden import _routed
from tests.test_bf629_mesh_synthesis import _runtime as _mesh_runtime

DELEGATE = generate_agent_id("diagnostician", "bashir", 0)
_STEPS: dict[str, tuple[Any, SubTaskType]] = {
    "analyze": (AnalyzeHandler, SubTaskType.ANALYZE),
    "compose": (ComposeHandler, SubTaskType.COMPOSE),
    "evaluate": (EvaluateHandler, SubTaskType.EVALUATE),
    "reflect": (ReflectHandler, SubTaskType.REFLECT),
}


async def _step(name: str, client: Any, **ids: str) -> None:
    handler, kind = _STEPS[name]
    context = {
        "context": "Lynx: I observed latency spikes.", "_agent_type": "counselor", "_callsign": "Ezri",
        "_department": "medical", **ids,
    }
    draft = SubTaskResult(sub_task_type=SubTaskType.COMPOSE, name="draft", result={"output": "Draft response text."})
    prior = [draft] if name in ("evaluate", "reflect") else []
    await handler(llm_client=client, runtime=None)(SubTaskSpec(sub_task_type=kind, name=name), context, prior)


def _on_step(name: str) -> Callable[[Any, str], Awaitable[None]]:
    async def drive(client: Any, agent_id: str) -> None:
        await _step(name, client, _agent_id=agent_id)

    return drive


async def _agentic_run(client: Any, agent_id: str) -> None:
    runtime = _make_runtime(registry=ToolRegistry(), perm_store=ToolPermissionStore(), gap_driver=None)
    await WorkItemAgenticExecutor(llm_client=client).run(
        agent_id=agent_id, instructions="You are a crew member.", task_text="Report the state of sickbay.",
        runtime=runtime, department="medical", tier="standard",
    )


def _dm(runtime: Any, agent_id: str, reply: str) -> DmReplyPipeline:
    return DmReplyPipeline(DmReplyContext(
        runtime=runtime, agent=SimpleNamespace(id=agent_id, agent_type="counselor"), agent_id=agent_id,
        callsign="Ezri", req_message="What is new?", reply=DmReply(body=reply), has_image_attachment=False,
        per_attachment=[], sanity_gate=DmSanityGate(), params={}, message_text="What is new?", sampling_state=None,
        avatar_event_bus=None,
    ))


async def _mesh_answer(client: Any, agent_id: str) -> None:
    runtime = _mesh_runtime(result_text="Result 1:\nTitle: A probe", llm=client)
    await _dm(runtime, agent_id, "[MESH web_search query=probe]").step_4h_mesh_read_parse()


async def _second_look(client: Any, agent_id: str) -> None:
    runtime = _deliberate_runtime(enabled=True, llm_client=client)
    await _dm(runtime, agent_id, "Quick take. [THINK]").step_4j_deliberate_parse()


PATHS: dict[str, tuple[Callable[[Any, str], Awaitable[None]], str]] = {
    **{name: (_on_step(name), "standard") for name in _STEPS},
    "agentic-run": (_agentic_run, "standard"),
    "mesh-answer": (_mesh_answer, "standard"),
    "second-look": (_second_look, "deep"),
}


@pytest.mark.parametrize("path", list(PATHS))
async def test_each_path_asks_her_model(fake: _Models, path: str) -> None:  # noqa: F811
    drive, tier = PATHS[path]
    runtime, client = _ship()
    await drive(client, CREW)

    assert set(fake.calls) == {(_HOSTS[tier], OWN[tier])}
    said = {(kind, data["agent_id"], data["answered_model"]) for kind, data in _reports(runtime)}
    assert said == {(EventType.MODEL_ROUTED, CREW, OWN[tier])}


@pytest.mark.parametrize("profiles", [{}, {"counselor": OWN}], ids=["no-profile-set", "a-profile-of-another"])
@pytest.mark.parametrize("path", list(PATHS))
async def test_each_path_is_the_ships_without_a_profile_of_hers(
    fake: _Models, path: str, profiles: dict[str, dict[str, str]],  # noqa: F811
) -> None:
    drive, tier = PATHS[path]
    runtime, client = _ship(profiles)
    await drive(client, SCOUT)

    assert set(fake.calls) == {(_HOSTS[tier], _NAMES[tier])}
    assert runtime.events and all(event == _routed(tier) for event in runtime.events)  # no event names an agent
    assert not [key for key in client._cache if ":model=" in key]


@pytest.mark.parametrize("ids", [{"_agent_id": ""}, {}], ids=["empty", "missing"])
@pytest.mark.parametrize("name", list(_STEPS))
async def test_a_step_without_an_agent_id_uses_the_ships_model(
    fake: _Models, name: str, ids: dict[str, str],  # noqa: F811
) -> None:
    runtime, client = _ship()
    await _step(name, client, **ids)

    assert set(fake.calls) == {(_HOSTS["standard"], _NAMES["standard"])}
    assert _reports(runtime) == []


@pytest.mark.parametrize("own", [True, False], ids=["own", "none"])
async def test_delegated_work_runs_on_the_delegates_model(fake: _Models, own: bool, tmp_path: Path) -> None:  # noqa: F811
    """The tool holds the client of the member who delegates; the run speaks for the delegate."""
    profiles = {"counselor": OWN, **({"diagnostician": {"standard": "gemini-3-pro"}} if own else {})}
    runtime, client = _ship(profiles)
    callsigns, agents = _callsign_registry(tmp_path, [_Agent(
        DELEGATE, "bashir", instructions="You are Dr. Bashir.", agent_type="diagnostician", department="medical",
        rank="lieutenant",
    )])
    tool = DelegateTaskTool(
        runtime=_delegation_runtime(tmp_path, cs=callsigns, agent_registry=agents),
        llm_client=crew_client(client, CREW), max_depth=1, max_iterations=3, tier="standard",
    )
    result = await tool.invoke({"task": "check sickbay", "to": "bashir"}, {"agent_id": CREW, "thread_id": "t"})

    assert result.error is None and result.output["delegated"] is True
    assert set(fake.models) == {"gemini-3-pro" if own else _NAMES["standard"]}
    named = {data["agent_id"] for _, data in runtime.events if "agent_id" in data}
    assert named == ({DELEGATE} if own else set())  # the delegator is never named
