"""#2116 G1 round 1 (R2): the Counselor's memory-key -> slot resolver is wired whether or not reminiscence is on.

The retrieval-concern handler resolves a dream's memory key (the sovereign id, BF-989) to the live agent's slot id
(BF-907) through the resolver. Before this repair only the AD-541d reminiscence wiring set it, so with
dreaming.reminiscence_enabled false every concern was dropped as "no live agent". CounselorAgent.set_slot_resolver
wires it on its own, and startup calls it before initialize() and outside the reminiscence block.
"""

from __future__ import annotations

import ast
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import DreamingConfig
from probos.substrate.registry import AgentRegistry
from probos.types import Episode
from tests.test_issue2116_g1_dream_events import _drain, _EmitHost

_MEMORY_KEY = "sovereign-a"
_SLOT = "slot-a"
_FINALIZE = Path(__file__).resolve().parents[1] / "src" / "probos" / "startup" / "finalize.py"


async def _counselor_without_reminiscence(host: _EmitHost, *, wire_resolver: bool) -> CounselorAgent:
    """A real Counselor wired as startup wires it with reminiscence off: no engine, the resolver before initialize()."""
    registry = AgentRegistry()
    agent = MagicMock()
    agent.id = _SLOT
    agent.agent_type = "science_officer"
    agent.pool = "science"
    agent.callsign = "alpha"
    await registry.register(agent)
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    if wire_resolver:
        counselor.set_slot_resolver({_MEMORY_KEY: _SLOT}.get)
    await counselor.initialize(registry=registry, add_event_listener_fn=host.add_event_listener)
    return counselor


async def test_with_reminiscence_off_a_dream_retrieval_concern_updates_the_live_agents_profile() -> None:
    host = _EmitHost()
    counselor = await _counselor_without_reminiscence(host, wire_resolver=True)
    llm = MagicMock()
    llm.complete = AsyncMock(return_value=SimpleNamespace(content="completely unrelated banana smoothie"))
    engine = DreamingEngine(
        router=MagicMock(),
        trust_network=MagicMock(),
        episodic_memory=MagicMock(),
        config=DreamingConfig(active_retrieval_enabled=True),
        retrieval_practice_engine=RetrievalPracticeEngine(counselor_failure_streak=1),
        retrieval_llm_client=llm,
        emit_event_fn=host._emit_event,
    )
    episode = Episode(
        id="ep-1",
        timestamp=time.time(),
        user_input="What is the ship status?",
        agent_ids=[_MEMORY_KEY],
        source="direct",
        reflection="Warp drive recalibrated successfully",
        outcomes=[{"intent": "recalibrate_warp", "status": "completed"}],
    )

    result = await engine._step_11_retrieval_practice([episode])
    await _drain(host)

    assert result["concerns"] == 1  # premise: one failed recall, a streak of one
    profile = counselor.get_profile(_SLOT)
    assert profile is not None and profile.retrieval_concerns == 1
    assert counselor.get_profile(_MEMORY_KEY) is None


async def test_without_the_resolver_a_memory_keyed_concern_keeps_no_profile() -> None:
    """Fail closed: an unresolvable key is not a live agent; the profile is not parked under the memory key."""
    host = _EmitHost()
    counselor = await _counselor_without_reminiscence(host, wire_resolver=False)

    await counselor._on_event_async({
        "type": "retrieval_practice_concern",
        "data": {"agent_id": _MEMORY_KEY, "episodes_at_risk": 1, "avg_recall_accuracy": 0.1},
    })

    assert counselor.all_profiles() == []


def _ancestors(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> Iterator[ast.AST]:
    while node in parents:
        node = parents[node]
        yield node


def test_startup_wires_the_counselor_resolver_before_initialize_and_outside_the_reminiscence_block() -> None:
    tree = ast.parse(_FINALIZE.read_text(encoding="utf-8"))
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}

    def guards(node: ast.AST) -> list[str]:
        return [ast.unparse(a.test) for a in _ancestors(node, parents) if isinstance(a, ast.If)]

    calls = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name) and n.func.value.id == "counselor_agent"
    ]
    resolver_calls = [c for c in calls if c.func.attr == "set_slot_resolver"]
    initialize_calls = [c for c in calls if c.func.attr == "initialize"]
    assert len(resolver_calls) == 1 and len(initialize_calls) == 1
    (resolver_call,), (initialize_call,) = resolver_calls, initialize_calls

    assert [ast.unparse(a) for a in resolver_call.args] == ["reminiscence_resolve_slot"] and not resolver_call.keywords
    assert resolver_call.lineno < initialize_call.lineno  # wired before the Counselor subscribes
    assert not any("reminiscence_enabled" in g for g in guards(resolver_call))
    assert guards(resolver_call) == guards(initialize_call)

    binds = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "reminiscence_resolve_slot" for t in n.targets)
    ]
    assert len(binds) == 1  # one resolver, shared by the Counselor and the reminiscence recall (BF-989 R1)
    (bind,) = binds
    assert "resolve_slot_id" in ast.unparse(bind.value)
    assert bind.lineno < resolver_call.lineno and guards(bind) == guards(resolver_call)
