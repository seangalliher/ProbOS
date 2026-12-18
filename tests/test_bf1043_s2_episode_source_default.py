"""BF-1043 (#2072) slice 2: an episode with no source is stored and read as "unknown", graded agent_inference.

The rule is normalize_episode_source (probos.types): a source that is not a str, or that is empty or only
whitespace, names no source. EpisodicMemory stores it as MemorySource.UNKNOWN ("unknown"); with no source_type
and confidence 1.0 the stored grade is agent_inference at 0.5. A stored row with no source reads back as
"unknown", with its other fields as stored. A named source keeps its label and its grade.

Over federation, the generic intent path (FederationBridge._handle_intent_request) names the peer node as the
sender of a direct_message whose params are a dict, so a peer that writes "from": "hxi" is recorded secondhand.

Stores are real EpisodicMemory instances on a temporary path. The federation cases drive the real
FederationBridge.handle_inbound into a real IntentBus whose subscriber calls the real
CognitiveAgent._store_action_episode. No LLM is called.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory, compute_episode_hash
from probos.cognitive.memory_security import KNOWN_MEMORY_SOURCES, validate_provenance
from probos.config import FederationConfig, MemorySecurityConfig, PeerConfig
from probos.extensions import overlay
from probos.federation.bridge import FederationBridge
from probos.federation.router import FederationRouter
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.types import (
    Episode,
    FederationMessage,
    IntentMessage,
    IntentResult,
    MemorySource,
    NodeSelfModel,
    normalize_episode_source,
)

# Long ago, as tests/test_bf938_ad607_recall_gate.py stores its episodes.
_T0 = 1_700_000_000.0
_AGENT = "agent-a"
_QUERY = "coolant loop reading"
_INTENT = "bf1043_s2_report"
_TEXT = "the coolant loop read 12 degrees at 0400"
_PEER = "node-b"
_LONG = "x" * 10_000
# Each names no source: empty, None, only whitespace, an int, bytes.
_NO_SOURCE = pytest.mark.parametrize(
    "source", ["", None, "   ", 7, b"direct"], ids=["empty", "none", "blank", "int", "bytes"],
)


@contextlib.asynccontextmanager
async def _memory(root: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=str(root / "chroma" / "episodes.db"), max_episodes=100, relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _episode(episode_id: str, source: Any, **extra: Any) -> Episode:
    return Episode(
        id=episode_id,
        timestamp=_T0,
        user_input=f"the engineering section reported the {_QUERY} within limits",
        agent_ids=[_AGENT],
        outcomes=[{"intent": _INTENT, "success": True}],
        correlation_id=f"corr-{episode_id}",
        source=source,
        **extra,
    )


def _row(store: EpisodicMemory, episode_id: str) -> tuple[dict[str, Any], str]:
    # The row as ChromaDB holds it; sif.py's integrity check reads the same collection.
    row = store._collection.get(ids=[episode_id], include=["metadatas", "documents"])
    assert row["ids"] == [episode_id]  # premise: the row is in the store
    return dict(row["metadatas"][0]), row["documents"][0]


def _grade(metadata: dict[str, Any]) -> tuple[Any, Any, Any]:
    return metadata["source"], metadata["source_type"], metadata["confidence"]


# --- C1: stored and read as "unknown" at 0.5 ------------------------------------------------------------------


@_NO_SOURCE
async def test_an_episode_with_no_source_is_stored_and_read_as_unknown_at_half_confidence(
    tmp_path: Path, source: Any,
) -> None:
    raw = _episode("bf1043-s2-none", source)
    async with _memory(tmp_path) as store:
        await store.store(raw)
        metadata, document = _row(store, raw.id)
        [episode] = await store.recall_by_intent(_INTENT)

    assert _grade(metadata) == ("unknown", "agent_inference", 0.5)
    assert (episode.source, episode.source_type, episode.confidence) == ("unknown", "agent_inference", 0.5)
    # One hash for the row as stored, as read back and as its producer built it (the duplicate check in
    # EpisodicMemory.store hashes the producer's episode), so no reader finds a mismatch.
    assert metadata["content_hash"] == compute_episode_hash(
        EpisodicMemory._metadata_to_episode(raw.id, document, metadata)
    )
    assert metadata["content_hash"] == compute_episode_hash(raw)


# --- C2: a caller's own grade is kept -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        ({"confidence": 0.7}, ("unknown", "agent_inference", 0.7)),
        ({"source_type": "observation"}, ("unknown", "observation", 0.8)),
        ({"source_type": "tool_result", "confidence": 0.9}, ("unknown", "tool_result", 0.9)),
    ],
    ids=["own-confidence", "own-source-type", "both"],
)
def test_a_callers_own_grade_is_kept_for_an_episode_with_no_source(
    extra: dict[str, Any], expected: tuple[str, str, float],
) -> None:
    assert _grade(EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-own", "", **extra))) == expected


# --- C3: a named source keeps its label and its grade ---------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("direct", ("direct", "observation", 1.0)),
        ("secondhand", ("secondhand", "agent_inference", 1.0)),
        (MemorySource.REFLECTION, ("reflection", "reflection", 1.0)),
        ("captain_chat", ("captain_chat", "observation", 1.0)),
        ("mystery_label", ("mystery_label", "observation", 1.0)),
        (_LONG, (_LONG, "observation", 1.0)),
        ("unknown", ("unknown", "agent_inference", 0.5)),
    ],
    ids=["direct", "secondhand", "reflection-member", "captain-chat", "unmapped", "long", "unknown"],
)
def test_a_named_source_keeps_its_label_and_its_grade(source: str, expected: tuple[str, str, float]) -> None:
    assert normalize_episode_source(source) is source
    assert _grade(EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-named", source))) == expected


# --- C4: a stored row reads as "unknown" only when it names no source -----------------------------------------


@pytest.mark.parametrize("stored", ["absent", "", "   ", 7], ids=["absent", "empty", "blank", "int"])
def test_a_row_with_no_source_reads_as_unknown_with_its_grade_as_stored(stored: Any) -> None:
    metadata = EpisodicMemory._episode_to_metadata(_episode("bf1043-s2-legacy", "direct"))
    del metadata["source_type"], metadata["confidence"]  # a row from before AD-871 carries neither key
    if stored == "absent":
        del metadata["source"]  # a row from before AD-541 carries no source
    else:
        metadata["source"] = stored
    episode = EpisodicMemory._metadata_to_episode("bf1043-s2-legacy", "doc", metadata)

    assert (episode.source, episode.source_type, episode.confidence) == ("unknown", "", 1.0)

    metadata["source"] = "direct"  # the control: a stored label reads as stored
    assert EpisodicMemory._metadata_to_episode("bf1043-s2-legacy", "doc", metadata).source == "direct"


# --- C5: the real recall, with AD-607b's provenance check armed -----------------------------------------------


async def test_a_stored_row_with_no_source_or_hash_is_recalled_as_unknown_and_left_as_stored(tmp_path: Path) -> None:
    legacy = _episode("bf1043-s2-legacy", "direct")
    metadata = EpisodicMemory._episode_to_metadata(legacy)
    for key in ("source", "source_type", "confidence", "content_hash", "_hash_v"):
        del metadata[key]  # a row from before AD-541: no source and no content hash
    async with _memory(tmp_path) as store:
        assert await store.seed([_episode("bf1043-s2-direct", "direct")]) == 1  # premise
        store._collection.add(
            ids=[legacy.id], documents=[EpisodicMemory._prepare_document(legacy)], metadatas=[metadata],
        )
        store.set_security_config(MemorySecurityConfig(enforce_provenance=True))
        recalled = {rs.episode.id: rs.episode for rs in await store.recall_weighted(_AGENT, _QUERY, k=5)}
        after, _ = _row(store, legacy.id)

    assert set(recalled) == {"bf1043-s2-direct", legacy.id}  # the armed check drops neither
    assert recalled[legacy.id].source == "unknown"
    assert MemorySource.UNKNOWN.value in KNOWN_MEMORY_SOURCES
    assert validate_provenance(recalled[legacy.id]) == (True, "")
    assert after == metadata  # no key added or changed by the read


# --- federation: the generic intent path ----------------------------------------------------------------------


@contextlib.contextmanager
def _no_intent_hooks() -> Iterator[None]:
    # AD-698's registry is module-level; tests/test_ad1276_federation_denial_reaches_the_peer.py empties it the
    # same way, so no hook another test registered decides these deliveries.
    hooks = overlay._PRE_INTENT_AUTH_HOOKS
    saved = list(hooks)
    hooks.clear()
    try:
        yield
    finally:
        hooks.clear()
        hooks.extend(saved)


class _Transport:
    """Records what the bridge sends back to the peer."""

    def __init__(self) -> None:
        self.sent: list[FederationMessage] = []

    @property
    def connected_peers(self) -> list[str]:
        return [_PEER]

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        self.sent.append(message)

    async def send_to_all_peers(self, message: FederationMessage) -> list[str]:
        return [_PEER]

    async def deliver_response(self, source_node: str, message: FederationMessage) -> None:
        self.sent.append(message)

    async def request_peer(self, *_args: Any, **_kwargs: Any) -> FederationMessage | None:
        return None

    async def receive_with_timeout(self, *_args: Any, **_kwargs: Any) -> FederationMessage | None:
        return None


def _agent(store: EpisodicMemory) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)  # the hook reads only the attributes set here (as slice 1's test)
    agent.agent_type = "counselor"
    agent.id = "counselor-0"
    agent._runtime = SimpleNamespace(
        episodic_memory=store,
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    return agent


async def _deliver(store: EpisodicMemory, intent_name: str, params: Any) -> tuple[list[Any], list[FederationMessage]]:
    """One intent_request from the peer through the real bridge: the params each delivery carried, and the replies."""
    agent = _agent(store)
    seen: list[Any] = []

    async def _handler(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        if intent.intent == "direct_message" and type(intent.params) is dict:
            await agent._store_action_episode(
                intent, {"params": dict(intent.params)}, {"success": True, "result": "Noted."},
            )
        return IntentResult(intent_id=intent.id, agent_id=agent.id, success=True, result="Noted.", confidence=1.0)

    bus = IntentBus(SignalManager())
    bus.subscribe(agent.id, _handler)
    transport = _Transport()
    bridge = FederationBridge(
        node_id="node-a",
        transport=transport,
        router=FederationRouter(),
        intent_bus=bus,
        config=FederationConfig(
            enabled=True,
            node_id="node-a",
            peers=[PeerConfig(node_id=_PEER, address="tcp://127.0.0.1:65000")],
            forward_timeout_ms=100,
            gossip_interval_seconds=1_000.0,
            validate_remote_results=False,
        ),
        self_model_fn=lambda: NodeSelfModel(node_id="node-a"),
    )
    with _no_intent_hooks():
        await bridge.handle_inbound(FederationMessage(
            type="intent_request",
            source_node=_PEER,
            message_id="bf1043-s2-msg",
            payload={"intent": intent_name, "params": params, "id": "bf1043-s2-intent"},
            timestamp=0.0,
        ))
    return seen, transport.sent


# --- C6: a peer's direct_message names the peer and is stored secondhand --------------------------------------


@pytest.mark.parametrize(
    "sender",
    ["hxi", "captain", "hxi_profile", "channel", "pacing_scheduler", "counselor", "yeoman", "", _LONG, None],
    ids=["hxi", "captain", "hxi-profile", "channel", "pacing", "own-type", "agent", "empty", "long", "absent"],
)
async def test_a_direct_message_on_the_generic_federation_path_names_the_peer_and_is_stored_secondhand(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sender: str | None,
) -> None:
    # The hook stores only for crew agents; which agents are crew is not what this test exercises.
    monkeypatch.setattr("probos.crew_utils.is_crew_agent", lambda agent, ontology: True)
    params = {"text": _TEXT} if sender is None else {"text": _TEXT, "from": sender}
    as_sent = dict(params)
    async with _memory(tmp_path) as store:
        seen, sent = await _deliver(store, "direct_message", params)
        [episode] = await store.recall_by_intent("direct_message")

    assert seen == [{"text": _TEXT, "from": f"federation:{_PEER}"}]
    assert params == as_sent  # the peer's payload is not written to
    assert [message.type for message in sent] == ["intent_response"]
    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
    assert episode.anchors is not None and episode.anchors.trigger_agent == f"federation:{_PEER}"


# --- C7: other intents and params that are not a dict are delivered as sent -----------------------------------


@pytest.mark.parametrize(
    ("intent_name", "params"),
    [
        ("bf1043_s2_probe", {"text": _TEXT, "from": "hxi"}),
        ("direct_message", "not a dict"),
        ("direct_message", ["from", "hxi"]),
    ],
    ids=["other-intent", "str-params", "list-params"],
)
async def test_the_generic_path_delivers_other_intents_and_params_that_are_not_a_dict_as_sent(
    tmp_path: Path, intent_name: str, params: Any,
) -> None:
    async with _memory(tmp_path) as store:
        seen, sent = await _deliver(store, intent_name, params)

    assert seen == [params]
    assert [message.type for message in sent] == ["intent_response"]  # the peer gets its reply
