"""BF-1043 (#2072): the episode an agent records for a direct_message carries who the message came from.

A message from another agent (the Yeoman's broadcast, an agent of another ship over federation, or any sender
that names an agent other than the recipient) is stored SECONDHAND with source_type agent_inference, so the store
derives confidence 0.5. A message from the Captain or from the ship's own DM nudge is stored as before: DIRECT,
back-filled to observation, confidence 1.0.

Every test runs the real CognitiveAgent._store_action_episode into a real EpisodicMemory on a temporary path and
reads the episode back with recall_by_intent, so the store-time grading (resolve_provenance, called by
_episode_to_metadata) and the read (_metadata_to_episode) are both on the path. No LLM is called and nothing
waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory
from probos.types import Episode, IntentMessage

_TEXT = "the coolant loop read 12 degrees at 0400"


@pytest.fixture
async def memory(tmp_path: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=100, relevance_threshold=0.3)
    await store.start()
    yield store
    await store.stop()


@pytest.fixture(autouse=True)
def _every_agent_is_crew(monkeypatch: pytest.MonkeyPatch) -> None:
    # The hook stores only for crew agents; which agents are crew is not what these tests exercise.
    monkeypatch.setattr("probos.crew_utils.is_crew_agent", lambda agent, ontology: True)


def _agent(memory: EpisodicMemory, agent_type: str) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)  # the hook reads only the attributes set here
    agent.agent_type = agent_type
    agent.id = f"{agent_type}-0"
    agent._runtime = SimpleNamespace(
        episodic_memory=memory,
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    return agent


async def _record(memory: EpisodicMemory, agent: CognitiveAgent, intent_name: str, sender: str) -> list[Episode]:
    params: dict[str, str] = {"text": _TEXT}
    if sender:
        params["from"] = sender
    intent = IntentMessage(intent=intent_name, params=params, target_agent_id=agent.id)
    await agent._store_action_episode(intent, {"params": dict(params)}, {"success": True, "result": f"Noted: {_TEXT}"})
    return await memory.recall_by_intent(intent_name)


@pytest.mark.parametrize(
    ("recipient", "sender"),
    [
        ("counselor", "yeoman"),  # the Yeoman's broadcast names its sender by agent type
        ("yeoman", "counselor"),  # the other direction: a message naming the Counselor reaches the Yeoman
        ("counselor", "federation:uss-reliant"),  # the federation bridge names the sending ship
    ],
)
async def test_a_direct_message_from_another_agent_is_stored_secondhand_at_confidence_half(
    memory: EpisodicMemory, recipient: str, sender: str,
) -> None:
    [episode] = await _record(memory, _agent(memory, recipient), "direct_message", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
    assert episode.anchors is not None and episode.anchors.trigger_agent == sender


@pytest.mark.parametrize("sender", ["hxi", "channel", "pacing_scheduler", ""])
async def test_a_direct_message_from_a_first_hand_sender_stays_direct_at_full_confidence(
    memory: EpisodicMemory, sender: str,
) -> None:
    [episode] = await _record(memory, _agent(memory, "counselor"), "direct_message", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)


@pytest.mark.parametrize("sender", ["captain", "hxi_profile"])
async def test_the_captains_direct_message_stores_no_action_episode_and_the_captains_mention_stays_direct(
    memory: EpisodicMemory, sender: str,
) -> None:
    agent = _agent(memory, "counselor")

    # The shell and the HXI 1:1 store the Captain's DM on their own paths; this hook stores nothing for it.
    assert await _record(memory, agent, "direct_message", sender) == []

    [episode] = await _record(memory, agent, "direct_message", "hxi")
    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)
    assert episode.anchors is not None and episode.anchors.trigger_agent == "hxi"


async def test_an_agents_own_broadcast_echo_stays_direct(memory: EpisodicMemory) -> None:
    # A broadcast reaches its sender too; the sender's own type is one of its ids.
    [episode] = await _record(memory, _agent(memory, "yeoman"), "direct_message", "yeoman")

    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)


@pytest.mark.parametrize("sender", ["yeoman", "hxi"])
async def test_an_intent_other_than_a_direct_message_from_another_sender_is_secondhand_and_graded(
    memory: EpisodicMemory, sender: str,
) -> None:
    # AD-567b's rule for every other intent: any sender other than the agent itself. The first-hand senders
    # apply to direct_message only.
    [episode] = await _record(memory, _agent(memory, "counselor"), "analyze", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
