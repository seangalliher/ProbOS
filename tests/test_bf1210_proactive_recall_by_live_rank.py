"""BF-1210 (#2165, K3): with ``recall_rank: live`` a proactive think recalls by the rank of the member's trust.

The members have their posts of the default organization, through the real ontology. The memory is a stand-in that
returns as many episodes as it is asked for, so what it was asked and what reaches the agent can both be read.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from probos.config import ProactiveCognitiveConfig, SystemConfig
from probos.crew_profile import Rank
from probos.ontology import VesselOntologyService
from probos.proactive import ProactiveCognitiveLoop
from probos.types import Episode, IntentMessage, IntentResult, RecallScore
from tests.test_bf1020_s3_episode_sources import _Recaller
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

_ONTOLOGY = Path(__file__).parents[1] / "config" / "ontology"
_ENHANCED, _FULL, _ORACLE = (5, 4000), (8, 6000), (10, 8000)  # k and the budget of a tier
_LIVE = ProactiveCognitiveConfig(recall_rank="live")

#: What a tier says to the memory. The other arguments of the call say who asks and what for.
_TIER_KEYS = (
    "k", "context_budget", "anchor_confidence_gate", "composite_score_floor", "max_recall_episodes",
    "recall_quality_floor",
)


async def _remembers(_agent_id: str, _query: str, *, k: int, **_asked_too: Any) -> list[RecallScore]:
    return [
        RecallScore(episode=Episode(id=f"ep-{n}", user_input=f"memory {n}"), composite_score=0.5) for n in range(k)
    ]


async def _ship(tmp_path: Path, agent_type: str, trust: float) -> SimpleNamespace:
    """One member at its post in the default organization, with the trust that it has now."""
    shutil.copytree(_ONTOLOGY, tmp_path / "ontology")
    ontology = VesselOntologyService(tmp_path / "ontology", data_dir=tmp_path / "ontology-data")
    await ontology.initialize()
    agent = _make_mock_agent(agent_type, f"{agent_type}-1")
    rt = _make_mock_runtime(agents=[agent], trust_scores={agent.id: trust})
    rt.ontology = ontology
    rt.config.memory = SystemConfig().memory
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=50)
    rt.episodic_memory.recall_weighted = AsyncMock(side_effect=_remembers)
    post = ontology.get_post_for_agent(agent_type)
    assert post is not None
    return SimpleNamespace(agent=agent, rt=rt, clearance=post.clearance)


def _loop(ship: SimpleNamespace, config: ProactiveCognitiveConfig | None) -> ProactiveCognitiveLoop:
    loop = _make_loop()
    if config is not None:
        loop.set_config(config)
    loop.set_runtime(ship.rt)
    return loop


def _asked(ship: SimpleNamespace) -> dict[str, Any]:
    """What the one recall since the last reset asked the memory for."""
    recall = ship.rt.episodic_memory.recall_weighted
    recall.assert_awaited_once()
    return {key: recall.await_args.kwargs[key] for key in _TIER_KEYS}


async def _direct_message(ship: SimpleNamespace) -> None:
    """The same member, memory, posts and trust through the real recall of a direct message."""
    config = SystemConfig()
    config.question_adaptive.enabled = False  # its strategies bring a k of their own; compared is the tier's
    agent: Any = _Recaller.__new__(_Recaller)
    agent.id, agent.sovereign_id, agent.agent_type = ship.agent.id, ship.agent.id, ship.agent.agent_type
    agent._runtime = SimpleNamespace(
        config=config, episodic_memory=ship.rt.episodic_memory, ontology=ship.rt.ontology, registry=None,
        trust_network=ship.rt.trust_network,
    )
    agent._question_classifier = agent._retrieval_strategy_selector = agent._spreading_activation = None
    intent = IntentMessage(intent="direct_message", params={"text": "Hello there."}, target_agent_id=agent.id)
    await agent._recall_relevant_memories(intent, {"intent": "direct_message", "params": intent.params})


# -- live --------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("agent_type", "clearance", "trust", "tier"),
    [
        pytest.param("surgeon", "ENHANCED", 0.55, _ENHANCED, id="lieutenant"),
        pytest.param("surgeon", "ENHANCED", 0.7, _FULL, id="commander"),
        pytest.param("surgeon", "ENHANCED", 0.9, _ORACLE, id="senior"),
        pytest.param("diagnostician", "FULL", 0.9, _ORACLE, id="chief-senior"),
        pytest.param("counselor", "ORACLE", 0.55, _ORACLE, id="post-above-rank"),
    ],
)
async def test_live_the_higher_of_rank_and_post_sets_the_recall(
    tmp_path: Path, agent_type: str, clearance: str, trust: float, tier: tuple[int, int],
) -> None:
    ship = await _ship(tmp_path, agent_type, trust)
    assert ship.clearance == clearance  # the premise
    context = await _loop(ship, _LIVE)._gather_context(ship.agent, trust)
    asked = _asked(ship)
    assert (asked["k"], asked["context_budget"]) == tier
    assert len(context["recent_memories"]) == tier[0]


@pytest.mark.parametrize("trust", [0.55, 0.7, 0.9], ids=["lieutenant", "commander", "senior"])
async def test_live_a_think_and_a_direct_message_recall_at_one_tier(tmp_path: Path, trust: float) -> None:
    ship = await _ship(tmp_path, "surgeon", trust)
    await _loop(ship, _LIVE)._gather_context(ship.agent, trust)
    proactive = _asked(ship)
    ship.rt.episodic_memory.recall_weighted.reset_mock()
    await _direct_message(ship)
    assert proactive == _asked(ship)


async def test_live_a_real_cycle_hands_the_agent_the_memories_of_its_rank(tmp_path: Path) -> None:
    """From the trust network, through the cycle and the think, to the intent that the agent gets."""
    ship = await _ship(tmp_path, "surgeon", 0.9)
    ship.agent.handle_intent.return_value = IntentResult(
        intent_id="x", agent_id=ship.agent.id, success=True, result="[NO_RESPONSE]",
    )
    await _loop(ship, _LIVE)._run_cycle()
    ship.agent.handle_intent.assert_awaited_once()
    params = ship.agent.handle_intent.await_args.args[0].params
    assert params["rank"] == Rank.SENIOR.value  # the premise
    assert len(params["context_parts"]["recent_memories"]) == _ORACLE[0]


async def test_live_an_ensign_still_has_no_proactive_think_and_no_recall(tmp_path: Path) -> None:
    """So the tier under today's, which an Ensign's rank would give, is not met in the loop."""
    ship = await _ship(tmp_path, "surgeon", 0.4)
    await _loop(ship, _LIVE)._run_cycle()
    ship.agent.handle_intent.assert_not_called()
    ship.rt.episodic_memory.recall_weighted.assert_not_called()
    ship.rt.episodic_memory.recall_for_agent.assert_not_called()


# -- unranked ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "config",
    [None, ProactiveCognitiveConfig(), ProactiveCognitiveConfig(recall_rank="unranked")],
    ids=["no-config", "default", "named"],
)
async def test_unranked_a_senior_recalls_as_before(tmp_path: Path, config: ProactiveCognitiveConfig | None) -> None:
    ship = await _ship(tmp_path, "surgeon", 0.9)
    context = await _loop(ship, config)._gather_context(ship.agent, 0.9)
    assert _asked(ship) == {
        "k": 5, "context_budget": 4000, "anchor_confidence_gate": 0.3, "composite_score_floor": 0.35,
        "max_recall_episodes": 0, "recall_quality_floor": 0.40,
    }
    assert len(context["recent_memories"]) == 5


@pytest.mark.parametrize(
    ("recall_rank", "tier"), [("unranked", _ORACLE), ("live", _ENHANCED)], ids=["unranked", "live"],
)
async def test_a_rank_attribute_counts_only_while_unranked(
    tmp_path: Path, recall_rank: Any, tier: tuple[int, int],
) -> None:
    """No code sets the attribute. Here the test does, on a member whose trust makes it a Lieutenant."""
    ship = await _ship(tmp_path, "surgeon", 0.55)
    ship.agent.rank = Rank.SENIOR
    await _loop(ship, ProactiveCognitiveConfig(recall_rank=recall_rank))._gather_context(ship.agent, 0.55)
    asked = _asked(ship)
    assert (asked["k"], asked["context_budget"]) == tier


def test_the_setting_takes_two_words_and_is_unranked_by_default() -> None:
    assert SystemConfig().proactive_cognitive.recall_rank == "unranked"
    loaded = SystemConfig.model_validate({"proactive_cognitive": {"recall_rank": "live"}})
    assert loaded.proactive_cognitive.recall_rank == "live"
    for value in ("off", "senior", "", False, True):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(recall_rank=value)  # type: ignore[arg-type]
