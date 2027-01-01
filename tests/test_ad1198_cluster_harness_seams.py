"""AD-1198 (#1135) M6 and #1876 G4, G5: the cluster harness's own seams, checked with no node running.

``tests/test_ad1198_cluster_gate.py`` marks its whole module ``slow`` and ``heavy_fixture``, because each of its tests
boots two real ProbOS processes. The tests here boot none (a derived config, a proxy relaying to a closed port or to
a ROUTER the test binds, a harness that is never entered, the node runner's inbound marks on subclasses and a fake
socket), so they carry no mark and a ``-m 'not slow'`` run keeps them. No test reaches the real OS keyring (AD-1196's
autouse guard is imported, H5).
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
import zmq

from probos.federation.signed_transport import SignedFederationTransport
from probos.federation.transport import FederationTransport
from probos.types import FederationMessage
from tests.fixtures.federation_cluster import NODES, ClusterHarness, WireProxy, derive_node_config
from tests.fixtures.federation_cluster_node import InboundMarks, _answer
from tests.test_ad1196_did_key_binding import (  # noqa: F401 -- importing the autouse guard applies it here (H5)
    _no_real_os_keyring,
)
from tests.test_ad1198_cluster_gate import _SUCCESS_BUDGET, _send_raw


def test_m6_a_pinned_extra_overrides_the_harness_forward_budget(tmp_path: Path) -> None:
    """#1876 G4 (b): ``_SUCCESS_BUDGET`` reaches node-1 only because a pinned boot merges its extras after the harness's
    own ``forward_timeout_ms=2000`` (``derive_node_config``); without extras the harness's value stands."""
    kept = derive_node_config(
        "node-1", tmp_path / "kept", bind_port=50001, peer_port=50002, phase="pinned", pinned_public_key="pin",
    )
    raised = derive_node_config(
        "node-1", tmp_path / "raised", bind_port=50001, peer_port=50002, phase="pinned", pinned_public_key="pin",
        extra=_SUCCESS_BUDGET["node-1"],
    )
    assert yaml.safe_load(kept.read_text(encoding="utf-8"))["federation"]["forward_timeout_ms"] == 2000
    assert yaml.safe_load(raised.read_text(encoding="utf-8"))["federation"]["forward_timeout_ms"] == 10000


def test_m6_the_proxy_wait_counts_a_request_the_relay_records_late(monkeypatch: pytest.MonkeyPatch) -> None:
    """#1876 G4: ``WireProxy.wait_seen`` returns once the relay thread has recorded the counted payload, even one that
    arrives after the wait began (a sender's timeout does not prove the relay has recorded its request), and returns
    the short count at its deadline when the payload never arrives. The request is sent only after the wait has looked
    once and seen nothing, so the late arrival is what is tested whatever the scheduling (a sleep before the send did
    not prove that the waiting thread had started). No node runs: the partition is on, so nothing is relayed to the
    back port, which is closed (port 9, as ``CLOSED_PORT_URL``)."""
    proxy = WireProxy({"1to2": 9})
    try:
        proxy.set_drop(True)
        # Before the spy is installed, so that this wait's empty looks cannot release the send below.
        assert proxy.wait_seen("1to2", "intent_request", 1, timeout=0.2) == 0  # never sent: the short count, no raise
        request = json.dumps({"type": "intent_request", "message_id": "late"}).encode()
        recorded = proxy.seen
        looked_empty = threading.Event()

        def seen(lane: str, topic: str | None = None) -> list[bytes]:
            payloads = recorded(lane, topic)
            if not payloads:
                looked_empty.set()
            return payloads

        monkeypatch.setattr(proxy, "seen", seen)
        with ThreadPoolExecutor(max_workers=1) as pool:
            waiting = pool.submit(proxy.wait_seen, "1to2", "intent_request", 1, 10.0)
            assert looked_empty.wait(10.0), "premise: the wait saw nothing before the request was sent"
            _send_raw(proxy.front_port("1to2"), request, b"node-1")
            assert waiting.result(timeout=20.0) == 1
        assert recorded("1to2", "intent_request") == [request]
    finally:
        proxy.close()


def test_m6_explain_renders_an_outcome_it_cannot_serialize_and_assembles_the_rest(tmp_path: Path) -> None:
    """#1876 G4: ``explain`` renders a part it cannot read or serialize as unavailable and still assembles the others,
    so the assertion it explains is never masked (a circular outcome made ``json.dumps`` raise before any evidence was
    assembled). The harness is not entered: no node or proxy runs, and each node's log tail is empty."""
    circular: dict[str, Any] = {"unknown": 1}
    circular["self"] = circular
    shown = ClusterHarness(tmp_path, topology="direct").explain(circular)
    assert shown.startswith("forward outcome unavailable (ValueError: "), shown
    for name in NODES:
        assert f"{name} run 0 log, last 0 lines:" in shown, shown


class _TextRaises(Exception):
    """An exception whose own text raises."""

    def __str__(self) -> str:
        raise RuntimeError("exception text unavailable")


class _Unrenderable:
    """An outcome value whose ``str`` (``json.dumps``'s ``default``) raises ``_TextRaises``."""

    def __str__(self) -> str:
        raise _TextRaises


class _FormatRaises(str):
    """A ``str`` whose ``__format__`` raises: an f-string that interpolates it raises."""

    def __format__(self, spec: str) -> str:
        raise RuntimeError("diagnostic text formatting failed")


class _TextFormatRaises(Exception):
    """An exception whose own text is a ``_FormatRaises`` (review round 3)."""

    def __str__(self) -> str:
        return _FormatRaises("original diagnostic")


class _Unformattable:
    """An outcome value whose ``str`` (``json.dumps``'s ``default``) raises ``_TextFormatRaises``."""

    def __str__(self) -> str:
        raise _TextFormatRaises


class _NameFormatRaises(Exception):
    """An exception whose type name is a ``_FormatRaises``: nothing that quotes its name can be interpolated."""


_NameFormatRaises.__name__ = _FormatRaises("_NameFormatRaises")


def test_m6_explain_survives_a_failed_run_read_and_an_exception_whose_text_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G4: an outcome whose conversion raises an exception whose own text raises, and a run-number read that
    raises, are each rendered as unavailable, and the rest is still assembled: neither escapes ``explain``."""
    harness = ClusterHarness(tmp_path, topology="direct")

    def run_of(name: str) -> int:
        raise RuntimeError(f"no run number for {name}")

    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unrenderable()})
    assert shown.startswith("forward outcome unavailable (_TextRaises: its text could not be rendered)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (RuntimeError: no run number for {name})" in shown, shown


def test_m6_explain_survives_an_exception_whose_text_or_name_cannot_be_formatted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G4 (review round 3): an exception whose text is a ``str`` subtype that cannot be formatted is rendered
    with its text, and one whose type name cannot be formatted is rendered as a fixed text; neither escapes
    ``explain``, and the rest is still assembled."""
    with pytest.raises(RuntimeError, match="diagnostic text formatting failed"):
        f"{str(_TextFormatRaises())}"  # premise: the round-3 body's interpolation of the converted text raises
    assert type(_NameFormatRaises.__name__) is _FormatRaises  # premise: the type name kept its subtype
    harness = ClusterHarness(tmp_path, topology="direct")

    def run_of(name: str) -> int:
        raise _NameFormatRaises(f"no run number for {name}")

    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unformattable()})
    assert shown.startswith("forward outcome unavailable (_TextFormatRaises: original diagnostic)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (an exception whose name and text could not be rendered)" in shown, shown


# -- #1876 G5: what the relay sent, what node-2 read and what it is dispatching --------------------------------------


def _request(tag: str) -> bytes:
    return json.dumps({"type": "intent_request", "message_id": tag}).encode()


def _send_from_its_own_peer(proxy: WireProxy, payload: bytes) -> None:
    """BF-1196: ``payload`` on lane ``1to2``, from a connection whose identity is the payload's own ``message_id``.

    The proxy's front ROUTER takes nothing from a connection that claims an identity another one still holds, and
    ``_send_raw`` returns when its payload is flushed, not when the relay has let the connection go. So two sends in a
    row under one identity can lose the second payload.
    """
    _send_raw(proxy.front_port("1to2"), payload, json.loads(payload)["message_id"].encode())


def _sink_payloads(sink: zmq.Socket[bytes], count: int) -> list[bytes]:
    """The payloads of the next ``count`` messages the ROUTER ``sink`` receives, each within 10 s."""
    payloads: list[bytes] = []
    for _ in range(count):
        assert sink.poll(10_000, zmq.POLLIN), f"the sink received {len(payloads)} of {count} payloads within 10 s"
        payloads.append(sink.recv_multipart()[-1])
    return payloads


def test_g5_the_proxy_marks_a_payload_sent_only_once_its_back_socket_send_returns(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G5: a payload the relay has recorded is marked sent only once its back socket's ``send`` returns, so a
    send that does not return leaves it in ``seen`` and out of ``sent`` while the relay thread is alive. A spy on
    ``zmq.Socket.send`` holds the relay thread's send of one payload; no node runs, and the back port is closed (port
    9), where a connecting DEALER queues without blocking."""
    held = _request("held")
    entered, release = threading.Event(), threading.Event()
    original = zmq.Socket.send

    def send(self: Any, data: Any, *args: Any, **kwargs: Any) -> Any:
        if data == held and threading.current_thread().name == "ad1198-wire-proxy":
            entered.set()
            release.wait(20.0)
        return original(self, data, *args, **kwargs)

    monkeypatch.setattr(zmq.Socket, "send", send)
    proxy = WireProxy({"1to2": 9})
    try:
        _send_raw(proxy.front_port("1to2"), held, b"node-1")
        assert entered.wait(10.0), "premise: the relay thread reached its back socket's send"
        assert proxy.seen("1to2", "intent_request") == [held]
        assert proxy.sent("1to2") == [] and proxy.alive()  # the send has not returned: no mark
        release.set()
        deadline = time.monotonic() + 10.0
        while not proxy.sent("1to2") and time.monotonic() < deadline:
            time.sleep(0.05)
        assert proxy.sent("1to2", "intent_request") == [held]
    finally:
        release.set()
        proxy.close()


def test_g5_the_proxy_marks_each_copy_it_sends_and_no_payload_it_drops() -> None:
    """#1876 G5: ``sent`` holds each copy the relay sent on a lane's back socket -- a duplicated payload twice, an
    injected one once -- in the order the receiving ROUTER got them, and never a payload the partition dropped, which
    ``seen`` still records. The back port is a ROUTER the test binds; no node runs."""
    first, second, dropped, injected = (_request(tag) for tag in ("first", "second", "dropped", "injected"))
    context = zmq.Context()
    sink = context.socket(zmq.ROUTER)
    sink.setsockopt(zmq.LINGER, 0)
    proxy: WireProxy | None = None
    try:
        proxy = WireProxy({"1to2": sink.bind_to_random_port("tcp://127.0.0.1")})
        _send_from_its_own_peer(proxy, first)
        assert _sink_payloads(sink, 1) == [first]  # relayed before the duplicate is armed
        proxy.duplicate_next("1to2")
        _send_from_its_own_peer(proxy, second)
        assert _sink_payloads(sink, 2) == [second, second]
        proxy.set_drop(True)
        _send_from_its_own_peer(proxy, dropped)
        # The relay reads the drop flag under the same lock as it records the payload, so once it is recorded the
        # drop has been decided.
        assert proxy.wait_seen("1to2", "intent_request", 3, timeout=10.0) == 3
        proxy.set_drop(False)
        proxy.inject("1to2", injected)  # returns once the relay thread has sent and marked it
        assert _sink_payloads(sink, 1) == [injected]
        assert proxy.sent("1to2") == [first, second, second, injected]
        assert proxy.sent("1to2", "intent_request") == [first, second, second, injected]
        assert proxy.seen("1to2") == [first, second, dropped]
    finally:
        if proxy is not None:
            proxy.close()
        sink.close(linger=0)
        context.term()


def test_bf1196_a_send_from_its_own_peer_arrives_while_another_holds_node_1() -> None:
    """BF-1196 (#1523): the proxy records a payload sent by ``_send_from_its_own_peer`` while another connection holds
    the identity ``node-1``. The holder stays connected until the end, so the identity is held during the send whatever
    the timing. The test does not ask what becomes of a second ``node-1``. No node runs; the back port is not listening
    (port 9)."""
    held, own = (_request(tag) for tag in ("held", "own"))
    context = zmq.Context()
    holder = context.socket(zmq.DEALER)
    holder.setsockopt(zmq.LINGER, 0)
    holder.setsockopt(zmq.IDENTITY, b"node-1")
    proxy: WireProxy | None = None
    try:
        proxy = WireProxy({"1to2": 9})
        holder.connect(f"tcp://127.0.0.1:{proxy.front_port('1to2')}")
        holder.send(held)
        assert proxy.wait_seen("1to2", "intent_request", 1, timeout=10.0) == 1, "premise: the holder has the identity"
        _send_from_its_own_peer(proxy, own)
        assert proxy.wait_seen("1to2", "intent_request", 2, timeout=10.0) == 2
        assert proxy.seen("1to2") == [held, own]
    finally:
        if proxy is not None:
            proxy.close()
        holder.close(linger=0)
        context.term()


class _FakeRouter:
    """The receive loop's ROUTER socket: one message per ``recv_multipart``, then a cancellation, which ends the loop."""

    def __init__(self, messages: list[list[bytes]]) -> None:
        self._messages = list(messages)

    async def recv_multipart(self) -> list[bytes]:
        if not self._messages:
            raise asyncio.CancelledError
        return self._messages.pop(0)


def _wire(kind: str, message_id: str) -> bytes:
    """An unsigned message of ``kind`` from node-1 in ZeroMQ wire form (``transport.py`` ``_serialize``)."""
    return json.dumps({
        "type": kind, "source_node": "node-1", "message_id": message_id, "payload": {}, "timestamp": 1.0,
    }).encode()


async def test_g5_inbound_marks_count_each_frame_the_router_delivers_before_it_is_parsed() -> None:
    """#1876 G5: the real ZeroMQ receive loop, given a fake ROUTER socket, calls the wrapped ``_deserialize`` once per
    frame it reads. A request (dispatched), a response (queued, never dispatched) and a frame that does not parse
    (dropped with a debug line) are all counted, and only the parsed ones by ``type``. The marks are installed on
    subclasses, so the real classes stay unwrapped."""
    deserialize = FederationTransport.__dict__["_deserialize"]
    on_inbound = SignedFederationTransport.__dict__["_on_inbound"]

    class _Transport(FederationTransport):
        pass

    class _Signed(SignedFederationTransport):
        pass

    marks = InboundMarks()
    assert marks.install(_Transport, _Signed) is True
    assert FederationTransport.__dict__["_deserialize"] is deserialize
    assert SignedFederationTransport.__dict__["_on_inbound"] is on_inbound
    transport = _Transport(node_id="node-2", bind_address="tcp://127.0.0.1:0", peers=[])
    dispatched: list[str] = []

    async def handler(message: FederationMessage) -> None:
        dispatched.append(message.type)

    transport._inbound_handler = handler
    transport._router_socket = _FakeRouter([
        [b"mitm-1to2", _wire("intent_request", "m1")],
        [b"mitm-1to2", _wire("intent_response", "m2")],
        [b"mitm-1to2", b"not json"],
    ])
    transport._running = True
    await asyncio.wait_for(transport._recv_loop(), 5.0)
    assert dispatched == ["intent_request"]
    snapshot = marks.snapshot()
    assert (snapshot["frames"], snapshot["read"]) == (3, {"intent_request": 1, "intent_response": 1}), snapshot
    assert snapshot["last_read_s"] is not None and snapshot["dispatching"] == [], snapshot


async def test_g5_inbound_marks_hold_a_dispatch_from_entry_until_it_returns_or_raises() -> None:
    """#1876 G5: a dispatch is shown, with its ``type`` and age, from the wrapped ``_on_inbound``'s entry until it
    returns, and is cleared when it raises; the exception still propagates."""
    entered, release = asyncio.Event(), asyncio.Event()

    class _Transport(FederationTransport):
        pass

    class _Signed(SignedFederationTransport):
        async def _on_inbound(self, message: Any) -> None:  # stands in for admission, the guard and the handler
            entered.set()
            await release.wait()
            if message.payload.get("fail"):
                raise RuntimeError("the guard raised")

    marks = InboundMarks()
    assert marks.install(_Transport, _Signed) is True
    request = FederationMessage(type="intent_request", source_node="node-1", payload={}, timestamp=1.0)
    held = asyncio.create_task(_Signed._on_inbound(object(), request))
    await asyncio.wait_for(entered.wait(), 5.0)
    ((kind, seconds),) = marks.snapshot()["dispatching"]
    assert kind == "intent_request" and seconds >= 0.0
    release.set()
    await asyncio.wait_for(held, 5.0)
    assert marks.snapshot()["dispatching"] == []
    failing = FederationMessage(type="gossip_self_model", source_node="node-1", payload={"fail": True}, timestamp=1.0)
    with pytest.raises(RuntimeError, match="the guard raised"):
        await _Signed._on_inbound(object(), failing)
    assert marks.snapshot()["dispatching"] == []


def test_g5_inbound_marks_wrap_nothing_when_a_seam_is_missing() -> None:
    """#1876 G5: when either seam is missing, ``install`` wraps neither and returns ``False`` (the node then reports
    no marks, which ``explain`` renders as unavailable)."""
    deserialize = FederationTransport.__dict__["_deserialize"]
    on_inbound = SignedFederationTransport.__dict__["_on_inbound"]

    class _Transport(FederationTransport):
        pass

    class _Signed(SignedFederationTransport):
        pass

    marks = InboundMarks()
    assert marks.install(_Transport, object) is False
    assert marks.install(object, _Signed) is False
    assert "_deserialize" not in _Transport.__dict__ and "_on_inbound" not in _Signed.__dict__
    assert FederationTransport.__dict__["_deserialize"] is deserialize
    assert SignedFederationTransport.__dict__["_on_inbound"] is on_inbound
    assert marks.snapshot() == {"frames": 0, "read": {}, "last_read_s": None, "dispatching": []}


async def test_g5_the_status_op_reports_the_inbound_marks() -> None:
    """#1876 G5: the node runner's ``status`` event carries ``inbound``: the installed marks' snapshot, or ``None``."""
    runtime = SimpleNamespace(federation_bridge=None, identity_key_binding=None)
    marks = InboundMarks()
    kind, data = await _answer({"op": "status"}, runtime, marks)
    assert kind == "status" and data["federation"] is None and data["inbound"] == marks.snapshot(), data
    assert (await _answer({"op": "status"}, runtime, None))[1]["inbound"] is None


class _Relay:
    """What ``explain`` reads from a relay: per-lane ``seen`` and ``sent`` (``sent`` raises, as on an older relay, when
    ``sent`` is ``None``)."""

    def __init__(self, seen: dict[str, list[bytes]], sent: dict[str, list[bytes]] | None) -> None:
        self._seen = seen
        self._sent = sent

    def alive(self) -> bool:
        return True

    def seen(self, lane: str, topic: str | None = None) -> list[bytes]:
        return [p for p in self._seen.get(lane, []) if topic is None or json.loads(p)["type"] == topic]

    def sent(self, lane: str, topic: str | None = None) -> list[bytes]:
        if self._sent is None:
            raise AttributeError("'WireProxy' object has no attribute 'sent'")
        return [p for p in self._sent.get(lane, []) if topic is None or json.loads(p)["type"] == topic]


_REQUEST = json.dumps({"type": "intent_request"}).encode()
_GOSSIP = json.dumps({"type": "gossip_self_model"}).encode()
# bf1018b's unanswered outcome (docs/development/gate-flake-record.json), so the length check below is realistic.
_UNANSWERED: dict[str, Any] = {
    "admitted": 0, "answered": 0, "attempted": 1, "kind": "forwarded", "node": "node-1", "ok": False,
    "results": [], "seconds": 10.02, "unknown": 1,
}


def _explained(root: Path, monkeypatch: pytest.MonkeyPatch, relay: _Relay, status: Any) -> str:
    """``explain`` of the unanswered outcome by a harness that is never entered, with ``relay`` as its proxy, node-2
    counted as running and ``status`` answering node-2's status read."""
    harness = ClusterHarness(root, topology="mitm")
    monkeypatch.setattr(harness, "proxy", relay)
    monkeypatch.setattr(harness, "_runs", {"node-2": None})  # explain reads node-2's status only while it runs
    monkeypatch.setattr(harness, "status", status)
    return harness.explain(_UNANSWERED)


@pytest.mark.parametrize(
    ("seen", "sent", "inbound", "proxy_sent", "inbound_tail"),
    [
        pytest.param(
            [_GOSSIP], [_GOSSIP],
            {"frames": 1, "read": {"gossip_self_model": 1}, "last_read_s": 3.1, "dispatching": []},
            "proxy sent 1to2 intent_request 0 of 1, 2to1 intent_response 0",
            "intent_request 0 of 1 frames read; dispatching none; last read 3.1 s ago; by type gossip_self_model 1",
            id="no-request-on-the-wire",
        ),
        pytest.param(
            [_REQUEST], [],
            {"frames": 0, "read": {}, "last_read_s": None, "dispatching": []},
            "proxy sent 1to2 intent_request 0 of 0, 2to1 intent_response 0",
            "intent_request 0 of 0 frames read; dispatching none; last read never; by type none",
            id="recorded-never-sent",
        ),
        pytest.param(
            [_REQUEST], [_REQUEST],
            {"frames": 0, "read": {}, "last_read_s": None, "dispatching": []},
            "proxy sent 1to2 intent_request 1 of 1, 2to1 intent_response 0",
            "intent_request 0 of 0 frames read; dispatching none; last read never; by type none",
            id="sent-never-read-idle",
        ),
        pytest.param(
            [_GOSSIP, _REQUEST], [_GOSSIP, _REQUEST],
            {
                "frames": 1, "read": {"gossip_self_model": 1}, "last_read_s": 9.88,
                "dispatching": [["gossip_self_model", 9.87]],
            },
            "proxy sent 1to2 intent_request 1 of 2, 2to1 intent_response 0",
            "intent_request 0 of 1 frames read; dispatching gossip_self_model for 9.87 s; last read 9.88 s ago; "
            "by type gossip_self_model 1",
            id="sent-never-read-busy",
        ),
        pytest.param(
            [_REQUEST], [_REQUEST],
            {
                "frames": 1, "read": {"intent_request": 1}, "last_read_s": 9.91,
                "dispatching": [["intent_request", 9.9]],
            },
            "proxy sent 1to2 intent_request 1 of 1, 2to1 intent_response 0",
            "intent_request 1 of 1 frames read; dispatching intent_request for 9.9 s; last read 9.91 s ago; "
            "by type intent_request 1",
            id="read-never-handled",
        ),
    ],
)
def test_g5_explain_splits_a_missing_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seen: list[bytes], sent: list[bytes],
    inbound: dict[str, Any], proxy_sent: str, inbound_tail: str,
) -> None:
    """#1876 G5: ``explain`` renders what the relay recorded and sent and what node-2 read and is dispatching, so a
    missing reply's place is named. The new fields end within the first 440 characters, so the flake record's
    500-character failure message (scripts/gate_flake_record.py) keeps them after pytest's prefix and indents."""
    relay = _Relay({"1to2": seen}, {"1to2": sent})
    shown = _explained(
        tmp_path, monkeypatch, relay, lambda name: {"federation": {"intents_received": 0}, "inbound": inbound},
    )
    lines = shown.splitlines()
    requests = sum(1 for payload in seen if payload == _REQUEST)
    assert f"proxy alive True: 1to2 intent_request {requests}, 2to1 intent_response 0" in lines, shown
    assert proxy_sent in lines, shown
    assert "node-2 intents_received 0" in lines, shown
    (node_2_inbound,) = [line for line in lines if line.startswith("node-2 inbound (status in ")]
    assert node_2_inbound.endswith(f" s): {inbound_tail}"), shown
    assert shown.index("; last read ") <= 440, shown


def test_g5_explain_renders_every_part_when_a_mark_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1876 G5: a relay without ``sent`` and a node that reports no inbound marks each render as unavailable in their
    own line while the lane counts and ``intents_received`` still render, and a status read that raises renders both
    node-2 lines as unavailable; nothing escapes ``explain`` (the property of PR #1894's review round 3)."""
    relay = _Relay({"1to2": [_REQUEST]}, None)
    lines = _explained(
        tmp_path / "old", monkeypatch, relay, lambda name: {"federation": {"intents_received": 0}},
    ).splitlines()
    for line in (
        "proxy alive True: 1to2 intent_request 1, 2to1 intent_response 0",
        "proxy sent unavailable (AttributeError: 'WireProxy' object has no attribute 'sent')",
        "node-2 intents_received 0",
        "node-2 inbound unavailable (LookupError: the node reported no inbound marks)",
    ):
        assert line in lines, lines

    def status(name: str) -> dict[str, Any]:
        raise RuntimeError(f"no status from {name}")

    lines = _explained(tmp_path / "down", monkeypatch, relay, status).splitlines()
    for line in (
        "node-2 intents_received unavailable (RuntimeError: no status from node-2)",
        "node-2 inbound unavailable (LookupError: no status was read)",
    ):
        assert line in lines, lines
    for name in NODES:
        assert f"{name} run 0 log, last 0 lines:" in lines, lines
