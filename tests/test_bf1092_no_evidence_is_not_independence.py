"""BF-1092 (#2207): no evidence is not independence.

compute_anchor_independence returns None, unknown, for fewer than two episodes. The cascade check
reports that as its own risk level, "unknown", which emits no event and raises no Bridge alert; it
never reads as "none" with "independent anchoring". The other callers keep what they did: the
corroboration check credits nothing, the Ship's Records convergence scan keeps its not-assessed
defaults, the echo analyzer reports no echo for a source alone, and the anchor metric skips the
thread.

Production objects: SocialVerificationService, ThreadManager and MessageStore (the Ward Room call
sites), BridgeAlertService, RecordsStore, ThreadEchoAnalyzer and BehavioralMetricsEngine. Doubles:
the episodic store, the Ward Room router and the thread post source.
"""

from __future__ import annotations

import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, create_autospec

import pytest

from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.anchor_quality import compute_anchor_confidence
from probos.cognitive.behavioral_metrics import BehavioralMetricsEngine
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.social_verification import SocialVerificationService, compute_anchor_independence
from probos.config import BehavioralMetricsConfig, SocialVerificationConfig
from probos.knowledge.records_store import RecordsStore
from probos.types import AnchorFrame, Episode
from probos.ward_room.messages import MessageStore
from probos.ward_room.thread_echo import ThreadEchoAnalyzer
from probos.ward_room.threads import ThreadManager

CASCADE = "cascade_confabulation_detected"
VERIFIED = "corroboration_verified"
_SHARED = "warp core plasma temperature elevated to critical levels"


class _Memory:
    """Episodic store double: recall answers the given episodes, or raises the given exception."""

    def __init__(self, answer: list[Episode] | Exception) -> None:
        self._answer = answer

    async def recall(self, text: str, k: int = 3) -> list[Episode]:
        if isinstance(self._answer, Exception):
            raise self._answer
        return list(self._answer)


class _Recorder:
    """One emitter shared by the service and the store, as the runtime is."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, event_type: Any, data: dict) -> None:
        self.calls.append((getattr(event_type, "value", event_type), data))

    def count(self, name: str) -> int:
        return sum(1 for event_type, _ in self.calls if event_type == name)


class _SeenBridge(BridgeAlertService):
    """The real Bridge alert service, recording each cascade result it is given and what it returned."""

    def __init__(self) -> None:
        super().__init__(clock=lambda: 1000.0)
        self.seen: list[dict[str, Any]] = []
        self.returned: list[list[Any]] = []

    def check_cascade_risk(self, cascade_result: dict) -> list[Any]:
        self.seen.append(cascade_result)
        alerts = super().check_cascade_risk(cascade_result)
        self.returned.append(alerts)
        return alerts


class _Posts:
    """ThreadManagerProtocol double: returns copies (the analyzer adds keys)."""

    def __init__(self, posts: list[dict]) -> None:
        self._posts = posts

    async def get_thread_posts_temporal(self, thread_id: str) -> list[dict]:
        return [dict(p) for p in self._posts]


def _peers(n: int) -> list[dict[str, Any]]:
    return [{"author_id": f"peer-{i}", "author_callsign": f"Peer{i}", "timestamp": 100.0 + i} for i in range(n)]


async def _note(store: RecordsStore, callsign: str, department: str, *, thread_id: str = "") -> None:
    """One notebook entry with the shared text, written by the production writer (it stamps `updated` now)."""
    await store.write_entry(
        author=callsign, path=f"notebooks/{callsign}/plasma-temp.md", content=_SHARED,
        message="BF-1092 seed", department=department,
        extra_frontmatter={"thread_id": thread_id} if thread_id else None,
    )


# --- the function -------------------------------------------------------------------------------


def test_fewer_than_two_episodes_is_unknown() -> None:
    """T1: no pair is unknown; a second episode gives a score again."""
    first = Episode(id="ep-1", agent_ids=["peer-0"], timestamp=100.0)
    second = Episode(id="ep-2", agent_ids=["peer-1"], timestamp=130.0)
    assert compute_anchor_independence([]) is None
    assert compute_anchor_independence([first]) is None
    assert compute_anchor_independence([first, second]) == 0.0  # control: a pair, no anchors, not time-separated


# --- the cascade check --------------------------------------------------------------------------


_NOT_TWO = {
    "recall-raises": RuntimeError("recall backend down"),
    "recall-empty": [],
    "only-other-owners": [Episode(id="ep-z", agent_ids=["someone-else"], timestamp=100.0)],
    "one-matched": [Episode(id="ep-p", agent_ids=["peer-0"], timestamp=100.0)],
}


@pytest.mark.asyncio
@pytest.mark.parametrize("peer_count", [1, 3])
@pytest.mark.parametrize("answer", list(_NOT_TWO), ids=list(_NOT_TWO))
async def test_cascade_without_two_matched_episodes_reports_unknown(answer: str, peer_count: int) -> None:
    """T2: whatever left fewer than two matched episodes, the level is unknown, never none."""
    emit = MagicMock()
    svc = SocialVerificationService(_Memory(_NOT_TWO[answer]), SocialVerificationConfig(), emit_event_fn=emit)
    result = await svc.check_cascade_risk(
        "author-0", "Author0", "the same unsupported claim", "ch-1", peer_matches=_peers(peer_count),
    )
    assert result is not None
    assert result.propagation_count == peer_count  # premise: every peer counted
    assert result.risk_level == "unknown"
    assert result.anchor_independence_score is None
    assert "not assessed" in result.detail
    assert "independent anchoring" not in result.detail
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_cascade_second_matched_episode_scores_again() -> None:
    """T3 control: the peer's and the author's episodes form a pair, so the levels apply as before."""
    episodes = [
        Episode(id="ep-p", agent_ids=["peer-0"], timestamp=100.0),
        Episode(id="ep-a", agent_ids=["author-0"], timestamp=105.0),
    ]
    svc = SocialVerificationService(_Memory(episodes), SocialVerificationConfig())
    result = await svc.check_cascade_risk("author-0", "Author0", "claim", "ch-1", peer_matches=_peers(1))
    assert result is not None
    assert result.anchor_independence_score == 0.0
    assert result.risk_level == "low"


@pytest.mark.asyncio
@pytest.mark.parametrize("store_cls", [ThreadManager, MessageStore])
async def test_unknown_reaches_the_bridge_as_unknown_and_alerts_nothing(store_cls: type) -> None:
    """T4 seam: Ward Room store -> helper -> service -> Bridge. The Bridge is given "unknown" and returns no alert."""
    recorder = _Recorder()
    router = SimpleNamespace(deliver_bridge_alert=AsyncMock())
    bridge = _SeenBridge()
    store = store_cls(db=None, emit_fn=recorder)
    store.set_social_verification(SocialVerificationService(
        _Memory(RuntimeError("recall backend down")), SocialVerificationConfig(), emit_event_fn=recorder,
    ))
    store.set_echo_services(bridge_alerts=bridge, ward_room_router=router)
    await store._check_cascade_risk(_peers(3), "author-0", "Author0", "the same unsupported claim", "ch-1")
    assert len(bridge.seen) == 1  # premise: the check ran and reached the Bridge
    assert bridge.seen[0]["risk_level"] == "unknown"
    assert bridge.seen[0]["anchor_independence_score"] is None
    assert bridge.returned == [[]]
    router.deliver_bridge_alert.assert_not_awaited()
    assert recorder.count(CASCADE) == 0


# --- the corroboration check --------------------------------------------------------------------


@pytest.mark.asyncio
async def test_corroboration_one_qualified_episode_credits_nothing() -> None:
    """T5: one qualified episode reports 0.0 independence; score, verdict and cascade flag are as before."""
    anchors = AnchorFrame(
        duty_cycle_id="dc-1", channel="ward_room", channel_id="ch-1", department="science",
        participants=["agent-b"], trigger_agent="agent-b", trigger_type="observation",
    )
    episode = Episode(id="ep-b", agent_ids=["agent-b"], anchors=anchors, timestamp=100.0)
    cfg = SocialVerificationConfig(corroboration_threshold=0.01)
    emit = MagicMock()
    result = await SocialVerificationService(_Memory([episode]), cfg, emit_event_fn=emit).check_corroboration(
        "agent-a", "test claim",
    )
    assert result.total_matching_episodes == 1  # premise: the episode passed the confidence gate
    assert result.anchor_independence_score == 0.0
    expected = min(0.5 * min(1 / cfg.corroboration_max_agents, 1.0) + 0.2 * compute_anchor_confidence(anchors), 1.0)
    assert result.corroboration_score == pytest.approx(expected)
    assert result.is_corroborated is True
    assert result.cascade_risk is False
    assert result.independent_anchor_count == 0
    payloads = [call.args[1] for call in emit.call_args_list if call.args[0] == VERIFIED]
    assert len(payloads) == 1 and payloads[0]["anchor_independence_score"] == 0.0


@pytest.mark.asyncio
async def test_corroboration_no_qualified_episode_credits_nothing() -> None:
    """T6: no qualified episode reports 0.0 independence and a 0.0 score."""
    result = await SocialVerificationService(_Memory([]), SocialVerificationConfig()).check_corroboration(
        "agent-a", "test claim",
    )
    assert result.total_matching_episodes == 0
    assert result.anchor_independence_score == 0.0
    assert result.corroboration_score == 0.0


# --- the Ship's Records convergence scan --------------------------------------------------------


@pytest.mark.asyncio
async def test_records_one_match_keeps_the_not_assessed_defaults(tmp_path: Path) -> None:
    """T7: one converging entry gives no pair; the scan keeps its defaults and nothing escalates."""
    store = RecordsStore(SimpleNamespace(repo_path=str(tmp_path), auto_commit=False))
    await _note(store, "laforge", "engineering")
    result = await store.check_cross_agent_convergence(
        anchor_callsign="chapel", anchor_department="medical", anchor_topic_slug="plasma-temp",
        anchor_content=_SHARED,
    )
    assert result["convergence_detected"] is True  # premise
    assert len(result["convergence_matches"]) == 1  # premise: one match, so no pair
    assert result["convergence_independence_score"] == 0.0
    assert result["convergence_is_independent"] is True
    assert BridgeAlertService(clock=lambda: 1000.0).check_wrong_convergence(result) == []


@pytest.mark.asyncio
async def test_records_two_same_thread_matches_still_escalate(tmp_path: Path) -> None:
    """T8 control: two matches form a pair; a same-thread pair scores 0.0 and escalates as before."""
    store = RecordsStore(SimpleNamespace(repo_path=str(tmp_path), auto_commit=False))
    await _note(store, "laforge", "engineering", thread_id="thread-abc")
    await _note(store, "kira", "science", thread_id="thread-abc")
    result = await store.check_cross_agent_convergence(
        anchor_callsign="chapel", anchor_department="medical", anchor_topic_slug="plasma-temp",
        anchor_content=_SHARED,
    )
    assert result["convergence_detected"] is True  # premise
    assert len(result["convergence_matches"]) == 2  # premise
    assert result["convergence_independence_score"] == 0.0
    assert result["convergence_is_independent"] is False
    alerts = BridgeAlertService(clock=lambda: 1000.0).check_wrong_convergence(result)
    assert [a.alert_type for a in alerts] == ["wrong_convergence_detected"]


# --- the echo analyzer --------------------------------------------------------------------------


def _post(pid: str, author: str, body: str, ts: float) -> dict[str, Any]:
    return {
        "id": pid, "thread_id": "thread-1", "author_id": author, "author_callsign": author.title(),
        "body": body, "created_at": ts,
    }


@pytest.mark.asyncio
async def test_echo_of_the_source_alone_is_not_an_echo() -> None:
    """T9: a chain length that admits the source alone scores no pair; nothing echoed, so no echo."""
    posts = [_post("p1", "alice", "the game state is broken and stale", 1000.0)]
    result = await ThreadEchoAnalyzer(_Posts(posts), min_chain_length=1).analyze("thread-1")
    assert result.echo_detected is False


@pytest.mark.asyncio
async def test_echo_with_one_echoer_still_scores() -> None:
    """T10 control: one echoing author forms a pair; a same-thread pair is an echo with 0.0 independence."""
    posts = [
        _post("p1", "alice", "the game state is broken and stale", 1000.0),
        _post("p2", "bob", "I agree the game state is broken stale", 1120.0),
    ]
    result = await ThreadEchoAnalyzer(_Posts(posts), min_chain_length=1).analyze("thread-1")
    assert result.echo_detected is True
    assert result.chain_length == 2  # premise: bob's post joined the chain
    assert result.anchor_independence_score == 0.0


# --- the anchor metric --------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_anchor_metric_skips_a_single_episode_without_a_failure(caplog: pytest.LogCaptureFixture) -> None:
    """T11: a minimum that admits one episode skips the thread; it is neither grounded nor a failure."""
    engine = BehavioralMetricsEngine(BehavioralMetricsConfig(anchor_independence_min_episodes=1))
    threads = [{
        "thread_id": "t1", "posts": [], "unique_authors": {"a1", "a2"},
        "channel_id": "ch-1", "channel_name": "science", "title": "Analysis",
    }]
    episode = Episode(id="ep-a1", agent_ids=["a1"], timestamp=100.0)
    memory = create_autospec(EpisodicMemory, instance=True)
    memory.recent_for_agent.side_effect = lambda agent_id, k: [episode] if agent_id == "a1" else []
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.behavioral_metrics"):
        result = await engine._compute_anchor_grounded_emergence(threads, memory)
    assert memory.recent_for_agent.await_count == 2  # premise: both authors were read
    assert result == {"grounded_rate": 0.0, "independence_score": 0.0, "analyzed_threads": 0}
    assert not [r for r in caplog.records if "BF-923" in r.getMessage()]
