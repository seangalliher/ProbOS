"""#2116 G1: a dream's retrieval_practice_concern updates the profile of the live agent it names.

Step 11 keys a concern by the episode's agent id, the memory key (the sovereign id, BF-989); the Counselor's profiles,
its wellness sweep and the reminiscence cooldown key by the live agent's slot id (BF-907). Before this change the
handler wrote the profile under the memory key, where the sweep never reads it. It now resolves the slot as the
reminiscence trigger does, writes nothing for a key with no live agent, and still hands the session the memory key.

The seam test runs a real DreamingEngine's Step 11 with a real RetrievalPracticeEngine, the unmodified runtime emission
methods on a minimal host and a real CounselorAgent subscribed through initialize(); the recall LLM and the
reminiscence engine are doubles.
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.guided_reminiscence import ReminiscenceResult
from probos.cognitive.llm_client import BaseLLMClient
from probos.cognitive.retrieval_practice import RetrievalPracticeEngine
from probos.config import DreamingConfig
from probos.substrate.registry import AgentRegistry
from probos.types import Episode
from tests.test_issue2116_g1_dream_events import _drain, _EmitHost

_MEMORY_KEY = "sovereign-a"
_SLOT = "slot-a"


async def _counselor(host: _EmitHost, reminiscence: Any) -> CounselorAgent:
    """A real Counselor subscribed through initialize(); one live agent, slot-a, whose memory key is sovereign-a."""
    registry = AgentRegistry()
    agent = MagicMock()
    agent.id = _SLOT
    agent.agent_type = "science_officer"
    agent.pool = "science"
    agent.callsign = "alpha"
    await registry.register(agent)
    counselor = CounselorAgent(llm_client=AsyncMock(spec=BaseLLMClient))
    await counselor.initialize(registry=registry, add_event_listener_fn=host.add_event_listener)
    counselor.set_reminiscence_engine(reminiscence, resolve_slot={_MEMORY_KEY: _SLOT}.get)
    counselor.configure_reminiscence(concern_threshold=1)
    return counselor


def _episode() -> Episode:
    return Episode(
        id="ep-1",
        timestamp=time.time(),
        user_input="What is the ship status?",
        agent_ids=[_MEMORY_KEY],
        source="direct",
        reflection="Warp drive recalibrated successfully",
        outcomes=[{"intent": "recalibrate_warp", "status": "completed"}],
    )


async def test_a_dream_retrieval_concern_updates_the_live_agents_profile_and_hands_the_session_the_memory_key() -> None:
    host = _EmitHost()
    reminiscence = MagicMock()
    reminiscence.run_session = AsyncMock(return_value=ReminiscenceResult(agent_id=_MEMORY_KEY, episodes_tested=0))
    counselor = await _counselor(host, reminiscence)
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

    result = await engine._step_11_retrieval_practice([_episode()])
    await _drain(host)

    assert result["concerns"] == 1  # premise: one failed recall, a streak of one
    profile = counselor.get_profile(_SLOT)
    assert profile is not None and profile.retrieval_concerns == 1
    assert counselor.get_profile(_MEMORY_KEY) is None
    reminiscence.run_session.assert_awaited_once_with(_MEMORY_KEY)


async def test_a_concern_for_a_key_with_no_live_agent_writes_no_profile_and_runs_no_session() -> None:
    host = _EmitHost()
    reminiscence = MagicMock()
    reminiscence.run_session = AsyncMock()
    counselor = await _counselor(host, reminiscence)

    await counselor._on_event_async({
        "type": "retrieval_practice_concern",
        "data": {"agent_id": "sovereign-gone", "episodes_at_risk": 3, "avg_recall_accuracy": 0.1},
    })

    assert counselor.get_profile("sovereign-gone") is None
    assert counselor.all_profiles() == []
    reminiscence.run_session.assert_not_awaited()
