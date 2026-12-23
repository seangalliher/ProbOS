"""BF-1117 (#2238): a federated peer's result is masked with the receiving runtime's masker before anything reads it.

A peer masks with its own masker, which does not know a value only the origin registered. The chain tests run the
production ZeroMQ transport's JSON codec on an in-memory transport, two real bridges, two real intent buses and the
build and design routers; ``organize_fleet`` and a real runtime cover the wiring.
"""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.startup.fleet_organization as fleet_organization_module
from probos.api_models import BuildRequest, DesignRequest
from probos.config import (
    FederationConfig,
    MedicalConfig,
    PeerConfig,
    ScalingConfig,
    SelfModConfig,
    SystemConfig,
    UtilityAgentsConfig,
)
from probos.dm_reply import DM_REPLY_METADATA_KEY
from probos.events import EventType
from probos.federation.bridge import _DIRECTED_RESULT_MAX_STRING_CHARS, FederationBridge
from probos.federation.mock_transport import MockFederationTransport, MockTransportBus
from probos.federation.router import FederationRouter
from probos.federation.transport import FederationTransport
from probos.mesh.intent import IntentBus
from probos.mesh.nats_bus import MockNATSBus
from probos.mesh.signal import SignalManager
from probos.routers import build as build_router
from probos.routers import design as design_router
from probos.security.secret_masking import MASKING_FAILED_TEXT, SecretMasker, SecretRegistry, secret_masker_of
from probos.substrate.pool_group import PoolGroupRegistry
from probos.types import FederationMessage, IntentMessage, IntentResult, NodeSelfModel
from probos.ws_event_stream import MAX_STRING_CHARS, WireValueError, WSEventStreamHub
from tests.test_ad1337_secret_masking import _masker, _no_builtin_env, _store  # noqa: F401 -- _no_builtin_env is autouse

VALUE = "ORIGIN-ONLY-TEST-VALUE-1"
MASKED = "<secret:origin>"
SHORT = "SHORT-01"  # long enough to be masked, and shorter than its placeholder
PEER_TEXT = "<secret:peer-db>"  # what the peer's own masker left
PEER_AGENT = "peer_builder_001"

_Answer = Callable[[IntentMessage], IntentResult]


def _origin_masker(tmp_path: Path, value: str = VALUE, **kwargs: Any) -> SecretMasker:
    registry = SecretRegistry()
    registry.register("origin", value)
    return _masker(_store(tmp_path / "origin"), registry=registry, **kwargs)


def _failing_masker(tmp_path: Path) -> SecretMasker:
    def refuse() -> Any:
        raise RuntimeError(f"no config, near {VALUE}")

    return _origin_masker(tmp_path, config_values=refuse)


def _codec(node_id: str) -> FederationTransport:
    """The production transport, never started: only its JSON codec is used, so it holds no socket."""
    return FederationTransport(node_id=node_id, bind_address="tcp://127.0.0.1:65530", peers=[])


class _WireTransport(MockFederationTransport):
    """In-memory delivery of what the production codec writes and reads back."""

    def __init__(self, node_id: str, bus: MockTransportBus) -> None:
        super().__init__(node_id, bus)
        self._wire_codec = _codec(node_id)
        self.frames: list[bytes] = []

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        frame = self._wire_codec._serialize(message)
        self.frames.append(frame)
        await super().send_to_peer(peer_node_id, self._wire_codec._deserialize(frame))


class _CannedTransport:
    """One peer whose generic reply is ``results``, as the production codec hands it over."""

    connected_peers = ["node-b"]

    def __init__(self, *results: dict[str, Any]) -> None:
        codec = _codec("node-b")
        self._reply = codec._deserialize(codec._serialize(FederationMessage(
            type="intent_response", source_node="node-b", payload={"admitted": True, "results": list(results)},
        )))

    async def send_to_peer(self, peer_node_id: str, message: FederationMessage) -> None:
        return None

    async def receive_with_timeout(self, peer_node_id: str, timeout_ms: int) -> FederationMessage:
        return self._reply


class _Trust:
    """Stands in for the trust network: keeps each outcome recorded for a peer."""

    def __init__(self) -> None:
        self.outcomes: list[tuple[str, bool]] = []

    def record_outcome(self, record_id: str, *, success: bool, **_: Any) -> None:
        self.outcomes.append((record_id, success))


def _bridge(node_id: str, peer: str, transport: Any, bus: Any, **kwargs: Any) -> FederationBridge:
    return FederationBridge(
        node_id=node_id,
        transport=transport,
        router=FederationRouter(),
        intent_bus=bus,
        config=FederationConfig(
            enabled=True, node_id=node_id, peers=[PeerConfig(node_id=peer, address="tcp://127.0.0.1:65530")],
            forward_timeout_ms=2_000, gossip_interval_seconds=100.0,
        ),
        self_model_fn=lambda: NodeSelfModel(node_id=node_id),
        **kwargs,
    )


def _answering(answer: _Answer) -> Callable[[IntentMessage], Any]:
    async def handler(intent: IntentMessage) -> IntentResult:
        return answer(intent)

    return handler


def _no_file_blocks(intent: IntentMessage) -> IntentResult:
    return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=False, error="no file blocks")


@asynccontextmanager
async def _two_nodes(
    remote: _Answer, *, masker: SecretMasker | None, local: _Answer = _no_file_blocks, **bridge_kwargs: Any,
) -> AsyncIterator[SimpleNamespace]:
    """An origin (runtime double, bus, bridge) and a peer whose agent answers with ``remote``."""
    wire = MockTransportBus()
    origin_bus, peer_bus = IntentBus(SignalManager()), IntentBus(SignalManager())
    origin_bus.subscribe("origin-builder", _answering(local), ["build_code", "design_feature"])
    peer_bus.subscribe(PEER_AGENT, _answering(remote), ["build_code", "design_feature", "direct_message"])
    events: list[tuple[Any, dict[str, Any]]] = []
    runtime = SimpleNamespace(secret_masker=masker, intent_bus=origin_bus)
    runtime.emit_event = lambda event, payload: events.append((event, payload))
    peer_transport = _WireTransport("node-b", wire)
    origin = _bridge(
        "node-a", "node-b", _WireTransport("node-a", wire), origin_bus,
        secret_masker_fn=lambda: secret_masker_of(runtime), **bridge_kwargs,
    )
    peer = _bridge("node-b", "node-a", peer_transport, peer_bus)
    origin_bus.set_federation_handler(origin.forward_intent)
    await origin.start()
    await peer.start()
    try:
        yield SimpleNamespace(runtime=runtime, bridge=origin, events=events, peer_frames=peer_transport.frames)
    finally:
        await peer.stop()
        await origin.stop()


async def _build(nodes: SimpleNamespace) -> None:
    await build_router._run_build(BuildRequest(title="t", description="d"), "build-1", nodes.runtime)


def _payloads(nodes: SimpleNamespace, event: EventType) -> list[dict[str, Any]]:
    return [payload for kind, payload in nodes.events if kind == event]


def _peer_build() -> dict[str, Any]:
    return {
        "file_changes": [{"path": "a.py", "content": f"KEY = '{VALUE}'\n"}],
        "change_count": 1,
        "llm_output": f"wrote {VALUE} and {PEER_TEXT}",
        "builder_source": "native",
        "turn_diff": {"files": [], "text": f"+{VALUE}"},
    }


# -- T1, T2, T6, T10: the chain to the build router's events ---------------------------------------------------------


@pytest.mark.parametrize("as_text", [False, True], ids=["dict", "json-text"])
async def test_a_peers_build_result_is_masked_before_build_generated(tmp_path: Path, as_text: bool) -> None:
    """T1: the router selects the peer's success; what it emits holds the origin's placeholder and no value."""
    result: Any = json.dumps(_peer_build()) if as_text else _peer_build()

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=result)

    async with _two_nodes(remote, masker=_origin_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    [payload] = _payloads(nodes, EventType.BUILD_GENERATED)
    assert payload["llm_output"] == f"wrote {MASKED} and {PEER_TEXT}"
    assert payload["file_changes"] == [{"path": "a.py", "content": f"KEY = '{MASKED}'\n"}]
    assert "turn_diff" not in payload  # the slice-2 gate stays: a peer's diff is about files on the peer's disk
    assert VALUE not in repr(nodes.events)


async def test_a_peers_error_is_masked_before_build_failure(tmp_path: Path) -> None:
    """T2: a failed peer build; the router joins the errors into the failure event."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=False, error=f"denied for {VALUE}")

    async with _two_nodes(remote, masker=_origin_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    [payload] = _payloads(nodes, EventType.BUILD_FAILURE)
    assert payload["error"] == f"no file blocks; denied for {MASKED}"
    assert VALUE not in repr(nodes.events)


async def test_a_withheld_build_is_a_build_failure_not_a_generated_build(tmp_path: Path) -> None:
    """T6: a pass that fails withholds the peer's build, and the router does not announce it as generated."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=_peer_build())

    async with _two_nodes(remote, masker=_failing_masker(tmp_path)) as nodes:
        await _build(nodes)
    assert _payloads(nodes, EventType.BUILD_GENERATED) == []
    [payload] = _payloads(nodes, EventType.BUILD_FAILURE)
    assert payload["error"] == f"no file blocks; {MASKING_FAILED_TEXT}"
    assert VALUE not in repr(nodes.events)


async def test_a_local_result_on_a_federated_bus_is_not_touched(tmp_path: Path) -> None:
    """T10: the mask sits at the ingress, so the local build's own objects reach the event."""
    own = {"file_changes": [{"path": "b.py", "content": "x = 1\n"}], "change_count": 1, "llm_output": "local"}

    def local(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id="origin-builder", success=True, result=own)

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=_peer_build())

    async with _two_nodes(remote, masker=_origin_masker(tmp_path), local=local) as nodes:
        await _build(nodes)
    [payload] = _payloads(nodes, EventType.BUILD_GENERATED)
    assert payload["file_changes"] is own["file_changes"] and payload["llm_output"] == "local"


# -- T11: a placeholder longer than the value it replaces ----------------------------------------------------------------


def _ingress(event: EventType, payload: dict[str, Any]) -> None:
    """The HXI stream's own check of one event: it raises where the stream would drop the event."""
    WSEventStreamHub(SimpleNamespace())._prepare_ingress({"type": event, "timestamp": 1.0, "data": payload})


@pytest.mark.parametrize("failed", [False, True], ids=["generated", "failure"])
@pytest.mark.parametrize("route", ["build", "design"])
async def test_a_result_that_outgrows_the_stream_when_masked_is_announced_as_a_failure(
    tmp_path: Path, route: str, failed: bool,
) -> None:
    """T11: a peer's text whose string in the event is at the stream's bound. The event is sent as it is while the
    origin does not know the value inside it; when it does, the longer placeholder would make the stream drop the
    event, so the router sends the failure event with constant text."""
    label = route.capitalize()
    generated, failure = EventType[f"{route.upper()}_GENERATED"], EventType[f"{route.upper()}_FAILURE"]
    field, lead = ("message", f"{label} failed: no file blocks; ") if failed else ("llm_output", "")
    text = "x" * (MAX_STRING_CHARS - len(lead) - len(SHORT)) + SHORT

    def remote(intent: IntentMessage) -> IntentResult:
        if failed:
            return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=False, error=text)
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"llm_output": text})

    async def last_event(registered: str) -> tuple[EventType, dict[str, Any], dict[str, Any]]:
        pending: dict[str, Any] = {}
        async with _two_nodes(remote, masker=_origin_masker(tmp_path / registered, registered)) as nodes:
            if route == "design":
                await design_router._run_design(DesignRequest(feature="f"), "id-1", nodes.runtime, pending)
            else:
                await build_router._run_build(BuildRequest(title="t", description="d"), "id-1", nodes.runtime)
        event, payload = nodes.events[-1]
        return event, payload, pending

    event, payload, pending = await last_event(VALUE)  # the control: nothing in the text is known here
    assert event == (failure if failed else generated) and payload[field] == lead + text
    assert bool(pending) is (route == "design" and not failed)
    _ingress(event, payload)
    with pytest.raises(WireValueError, match="wire_string_too_long"):  # premise: with the placeholder it is dropped
        _ingress(event, {**payload, field: payload[field].replace(SHORT, MASKED)})

    event, payload, pending = await last_event(SHORT)
    reason = build_router.RESULT_DOES_NOT_FIT
    assert event == failure
    assert payload == {f"{route}_id": "id-1", "message": f"{label} failed: {reason}", "error": reason}
    assert pending == {}
    _ingress(event, payload)


# -- T3, T4, T5, T13: one reply record at the generic ingress ---------------------------------------------------------------


async def test_every_field_a_peer_writes_is_masked_before_the_validator_reads_it(tmp_path: Path) -> None:
    """T3: a peer decides what each member holds, so each is masked, the ones typed as bool and float too."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    masker = _origin_masker(tmp_path)
    transport = _CannedTransport({
        "intent_id": f"i-{VALUE}", "agent_id": f"a-{VALUE}", "success": f"yes {VALUE}",
        "result": {"a": [{"b": VALUE}], "c": f"{VALUE} {PEER_TEXT}", "n": 3}, "error": f"e {VALUE}",
        "confidence": f"c {VALUE}", "extra": VALUE,
    })
    bridge = _bridge(
        "node-a", "node-b", transport, IntentBus(SignalManager()), secret_masker_fn=lambda: masker, validate_fn=validate,
    )
    outcome = await bridge.forward_intent(IntentMessage(intent="read_file"))
    [result] = outcome
    assert (result.intent_id, result.agent_id, result.success) == (f"i-{MASKED}", f"a-{MASKED}", f"yes {MASKED}")
    assert result.result == {"a": [{"b": MASKED}], "c": f"{MASKED} {PEER_TEXT}", "n": 3}
    assert (result.error, result.confidence) == (f"e {MASKED}", f"c {MASKED}")
    assert outcome.peers_admitted == 1 and len(seen) == 1 and VALUE not in seen[0]


def _nested(depth: int, leaf: str = VALUE) -> Any:
    value: Any = leaf
    for _ in range(depth):
        value = [value]
    return value


@pytest.mark.parametrize(("case", "body"), [
    ("failing-masker", {"text": VALUE}),
    ("value-in-a-key", {VALUE: 1}),
    ("past-the-depth-bound", _nested(40)),
    ("past-the-node-bound", [0] * 10_001 + [VALUE]),
    ("no-masker-yet", {"text": VALUE}),
    ("lookup-raises", {"text": VALUE}),
], ids=[
    "failing-masker", "value-in-a-key", "past-the-depth-bound", "past-the-node-bound", "no-masker-yet", "lookup-raises",
])
async def test_a_result_that_cannot_be_masked_is_withheld(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str, body: Any,
) -> None:
    """T4: a withheld result is a failure with constant text and local ids; no log line holds the value, and the
    peer's record says what the peer reported."""
    caplog.set_level(logging.DEBUG)
    masker = {"failing-masker": _failing_masker, "no-masker-yet": lambda _: None}.get(case, _origin_masker)(tmp_path)

    def lookup() -> SecretMasker | None:
        if case == "lookup-raises":
            raise RuntimeError(f"no masker, near {VALUE}")
        return masker

    trust = _Trust()
    transport = _CannedTransport({
        "intent_id": "i", "agent_id": f"a-{VALUE}", "success": True, "result": body, "error": None, "confidence": 0.9,
    })
    bridge = _bridge(
        "node-a", "node-b", transport, IntentBus(SignalManager()), secret_masker_fn=lookup, trust_network=trust,
    )
    intent = IntentMessage(intent="read_file")
    outcome = await bridge.forward_intent(intent)
    [result] = outcome
    assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
    assert (result.intent_id, result.agent_id, result.confidence) == (intent.id, "node-b:remote", 0.0)
    assert outcome.peers_admitted == 1  # the peer did admit the intent: only its text is withheld
    assert trust.outcomes == [("federation_peer:node-b", True)]
    assert "BF-1117: a federated result from node-b is withheld: " in caplog.text
    assert VALUE not in caplog.text


@pytest.mark.parametrize(("body", "lookup"), [
    ({"text": f"made {PEER_TEXT}", "n": [1, None, True]}, True),
    ({"deep": _nested(40, "x"), "flat": [0] * 10_001}, True),
    ({"text": VALUE}, False),
], ids=["peer-placeholder", "past-the-bounds-and-clean", "no-lookup"])
async def test_a_result_that_needs_no_mask_passes_unchanged(tmp_path: Path, body: Any, lookup: bool) -> None:
    """T5: without a hit nothing is rewritten or lost, past the masker's bounds too. ``no-lookup``: a bridge built
    without a masker lookup (no runtime) masks nothing, as every AD-1337 seam does for a holder without a masker."""
    masker = _origin_masker(tmp_path)
    kwargs: dict[str, Any] = {"secret_masker_fn": lambda: masker} if lookup else {}
    transport = _CannedTransport({
        "intent_id": "i", "agent_id": "a", "success": True, "result": body, "error": "note", "confidence": 0.5,
    })
    bridge = _bridge("node-a", "node-b", transport, IntentBus(SignalManager()), **kwargs)
    [result] = await bridge.forward_intent(IntentMessage(intent="read_file"))
    assert (result.intent_id, result.agent_id, result.success) == ("i", "a", True)
    assert (result.result, result.error, result.confidence) == (body, "note", 0.5)


@pytest.mark.parametrize("has_lookup", [False, True], ids=["no-lookup", "lookup"])
async def test_the_peers_record_follows_the_validator_unless_the_result_is_withheld(
    tmp_path: Path, has_lookup: bool,
) -> None:
    """T13: the validator may change the result it is given, and the peer's record is made from the result after it;
    only a withheld result (T4) is recorded as the peer reported it."""
    async def validate(result: IntentResult) -> bool:
        result.success = False
        return True

    masker = _origin_masker(tmp_path)
    kwargs: dict[str, Any] = {"secret_masker_fn": lambda: masker} if has_lookup else {}
    trust = _Trust()
    bridge = _bridge(
        "node-a", "node-b", _CannedTransport({"success": True, "result": "ordinary"}), IntentBus(SignalManager()),
        trust_network=trust, validate_fn=validate, **kwargs,
    )
    [result] = await bridge.forward_intent(IntentMessage(intent="read_file"))
    assert result.success is False and trust.outcomes == [("federation_peer:node-b", False)]


# -- T7, T12: the directed ingress --------------------------------------------------------------------------------------


@pytest.mark.parametrize("fails", [False, True], ids=["masked", "withheld"])
async def test_a_directed_reply_and_its_metadata_are_masked_or_withheld(tmp_path: Path, fails: bool) -> None:
    """T7: ``forward_direct_message`` through two bridges: the body and the DM metadata carried beside it."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(
            intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"text": f"hello {VALUE} {PEER_TEXT}"},
            metadata={DM_REPLY_METADATA_KEY: {"v": 1, "entries": [["k", VALUE]]}},
        )

    masker = (_failing_masker if fails else _origin_masker)(tmp_path)
    intent = IntentMessage(intent="direct_message", params={"text": "status?"}, target_agent_id=PEER_AGENT)
    async with _two_nodes(remote, masker=masker, validate_fn=validate) as nodes:
        result = await nodes.bridge.forward_direct_message("node-b", intent)
    assert any(VALUE.encode() in frame for frame in nodes.peer_frames)  # premise: the peer sent the value in clear
    assert (result.intent_id, result.agent_id) == (intent.id, PEER_AGENT)
    if fails:
        assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
        assert result.metadata == {} and seen == []
    else:
        assert (result.success, result.error) == (True, None)
        assert result.result == {"text": f"hello {MASKED} {PEER_TEXT}"}
        assert result.metadata == {DM_REPLY_METADATA_KEY: {"v": 1, "entries": [["k", MASKED]]}}
        assert len(seen) == 1 and VALUE not in seen[0]


@pytest.mark.parametrize("case", ["an-id", "past-a-bound"])
async def test_a_directed_reply_the_mask_makes_invalid_is_withheld(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """T12: the reply passes the directed checks as the peer sent it. A placeholder in its agent id, or one that
    makes its text longer than the directed bound, makes it a record those checks refuse: it is withheld."""
    seen: list[str] = []

    async def validate(result: IntentResult) -> bool:
        seen.append(repr(result))
        return True

    text = "x" * (_DIRECTED_RESULT_MAX_STRING_CHARS - len(SHORT)) + SHORT

    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result={"text": text})

    masker = _origin_masker(tmp_path, PEER_AGENT if case == "an-id" else SHORT)
    intent = IntentMessage(intent="direct_message", params={"text": "status?"}, target_agent_id=PEER_AGENT)
    async with _two_nodes(remote, masker=masker, validate_fn=validate) as nodes:
        result = await nodes.bridge.forward_direct_message("node-b", intent)
    assert (result.success, result.result, result.error) == (False, None, MASKING_FAILED_TEXT)
    assert (result.intent_id, result.agent_id) == (intent.id, PEER_AGENT) and seen == []
    assert "withheld: the mask changed an id or passed a bound" in caplog.text


# -- T8, T9: the wiring --------------------------------------------------------------------------------------------------


async def _organized(node_id: str, peer: str, bus: IntentBus, nats: MockNATSBus, **kwargs: Any) -> Any:
    return await fleet_organization_module.organize_fleet(
        config=SystemConfig(
            federation=FederationConfig(
                enabled=True, node_id=node_id, peers=[PeerConfig(node_id=peer, address="tcp://127.0.0.1:65530")],
                forward_timeout_ms=2_000, gossip_interval_seconds=100.0, validate_remote_results=False,
            ),
            scaling=ScalingConfig(enabled=False), utility_agents=UtilityAgentsConfig(enabled=False),
            medical=MedicalConfig(enabled=False), self_mod=SelfModConfig(enabled=False),
        ),
        pools={}, pool_groups=PoolGroupRegistry(), escalation_manager=SimpleNamespace(), intent_bus=bus,
        trust_network=SimpleNamespace(), llm_client=SimpleNamespace(), build_pool_intent_map_fn=dict,
        find_consensus_pools_fn=set, build_self_model_fn=lambda: NodeSelfModel(node_id=node_id),
        validate_remote_result_fn=None, attachment_resolver_fn=None, nats_bus=nats, **kwargs,
    )


async def test_fleet_organization_hands_the_lookup_to_the_bridge(tmp_path: Path) -> None:
    """T8: two nodes built by ``organize_fleet`` over one NATS bus; the origin's broadcast returns masked text."""
    def remote(intent: IntentMessage) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=PEER_AGENT, success=True, result=f"out {VALUE}")

    masker = _origin_masker(tmp_path)
    origin_bus, peer_bus = IntentBus(SignalManager()), IntentBus(SignalManager())
    peer_bus.subscribe(PEER_AGENT, _answering(remote), ["build_code"])
    nats = MockNATSBus()
    await nats.start()
    nodes: list[Any] = []
    try:
        nodes.append(await _organized("node-a", "node-b", origin_bus, nats, secret_masker_fn=lambda: masker))
        nodes.append(await _organized("node-b", "node-a", peer_bus, nats))
        [result] = await origin_bus.broadcast(IntentMessage(intent="build_code"))
    finally:
        for node in reversed(nodes):
            await node.federation_bridge.stop()
            await node.federation_transport.stop()
        await nats.stop()
    assert (result.agent_id, result.success, result.result) == (PEER_AGENT, True, f"out {MASKED}")


async def test_the_runtime_hands_fleet_organization_a_lookup_of_its_own_masker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T9: a real runtime. The lookup answers None while the fleet is organized (the masker is built later in
    startup) and the runtime's one masker once it has started."""
    from probos.cognitive.llm_client import MockLLMClient
    from probos.runtime import ProbOSRuntime

    received: list[tuple[Callable[[], Any], Any]] = []
    delegate = fleet_organization_module.organize_fleet

    async def recording(**kwargs: Any) -> Any:
        lookup = kwargs["secret_masker_fn"]
        received.append((lookup, lookup()))
        return await delegate(**kwargs)

    monkeypatch.setattr(fleet_organization_module, "organize_fleet", recording)
    runtime = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path / "data", llm_client=MockLLMClient())
    await runtime.start()
    try:
        [(lookup, early)] = received
        assert early is None
        assert isinstance(runtime.secret_masker, SecretMasker) and lookup() is runtime.secret_masker
    finally:
        await runtime.stop()
