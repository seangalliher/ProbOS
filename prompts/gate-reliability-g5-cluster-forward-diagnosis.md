# #1876 G5 slice 1: the cluster harness marks what the relay sent, what node-2 read and what it is dispatching (diagnosis only)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-10 -- read-only consult, to be saved by the orchestrator as `prompts/gate-reliability-g5-cluster-forward-diagnosis.md`
**Status:** Ready to build from main `9730e673`. Re-check the anchors in section 12 at build time.
**Number:** none. This is a filed item (#1876 G5) with a test-only change, recorded without a number like the gate-reliability batch (`prompts/gate-reliability-f1-g2-g3-g4.md:9`). Nothing is allocated.
**Dependencies:** none. AD-1373/BF-1039 S1 and AD-1375 S1 (in flight) touch none of these four files.
**Estimated tests:** 8 new functions in `tests/test_ad1198_cluster_harness_seams.py` (T7 has 5 parametrized cases); 1 changed test in `tests/test_ad1198_cluster_gate.py` (T9).
**Scope:** one candidate, one commit, one review, one canonical full gate. Nothing under `src/` or `scripts/` changes.
**Line endings:** the working copies are CRLF (`git ls-files --eol`: `i/lf w/crlf` for all four files). The blocks below are LF, so match after normalising. All new text is ASCII.

## 1. Problem

Gate `bf1018b` failed `test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance` at its 10 s budget. `explain` showed the following (`gate-flake-record.json:116`):
- `proxy alive True: 1to2 intent_request 1, 2to1 intent_response 0`;
- `node-2 intents_received 0`.

The proxy records a frame (`tests/fixtures/federation_cluster.py:317`) before it sends it (`:325`). Node-2's counter is taken on entry to `_handle_intent_request` (`src/probos/federation/bridge.py:1654`). Between those two points the frame passes through several stages where it can stop without a log line:
- the proxy's back send;
- the link;
- node-2's receive loop. It reads the next frame only after the previous dispatch returns (`src/probos/federation/transport.py:278-290`). A parse failure there is logged at debug only (`:294-295`), and the runner logs at INFO (`tests/fixtures/federation_cluster_node.py:252`);
- the signed seam: admission and topic checks (`src/probos/federation/signed_transport.py:187-190`), and the guard (`:194`), which takes `_accept_lock` and writes the store (`src/probos/federation/envelope.py:768-770`).

The second half of G5 has to choose between two repairs: a readiness handshake if the link lost the frame, or a #1523 load finding if node-2 held it. The current evidence cannot make that choice.

## 2. Solution

Three marks, each rendered by `ClusterHarness.explain` in its own guard:

1. **Proxy:** `WireProxy` records each copy it sends on a back socket in `_sent`, only after `send` returns, for relayed and injected sends alike. `sent(lane, topic)` mirrors `seen`.
2. **Node-2, frames read:** the node runner wraps `FederationTransport._deserialize` in its own process. The receive loop calls it once per frame the ROUTER delivered, and the frame is counted before it is parsed.
3. **Node-2, dispatching:** the node runner also wraps `SignedFederationTransport._on_inbound`, which holds each dispatch from entry to return, with its type and age.

The `status` op reports both node-2 marks as `inbound`. `explain` renders:
- `proxy sent 1to2 intent_request a of N, 2to1 intent_response b`;
- `node-2 inbound (status in t s): intent_request r of F frames read; dispatching ...; last read ... ago; by type ...`.

Rejected, heavier designs:
- **A production counter in `federation_status`:** a `src/` change; the class wraps in the test process give the same count.
- **A zmq socket monitor on the proxy's back DEALER:** it splits libzmq from TCP inside "link", which the second half's handshake needs, not this diagnosis. Deferred to slice 2.
- **Reading `ZMQ_EVENTS` on node-2's ROUTER from the status op:** reading it from outside zmq.asyncio's handler can swallow the edge-triggered readiness signal and stall the very loop being measured.
- **Wrapping pyzmq's `recv_multipart`:** it returns futures; patching a third-party class is more fragile than wrapping this repository's own method.
- **A larger budget:** it would repeat G4's untested premise (#1876, comment of 2026-12-07).

## 3. Decisions

- **D1.** The node-side wraps are installed before `ProbOSRuntime(...)` is built. The bridge binds `_on_inbound` in `start` (`bridge.py:1059` -> `signed_transport.py:88`), so a later install would never see a dispatch.
- **D2.** `install` is soft. If either method is missing, it wraps nothing and the node reports `inbound: None`, which `explain` renders as unavailable. The seam tests (T3-T5) fail on such a rename instead of 13 cluster tests.
- **D3.** Every new `explain` part has its own guard and uses the existing `unavailable()`. Existing lines keep their exact text. There is one status read, and its answer time is shown.
- **D4.** The new fields come before the log tails, so the record's 500-character failure message keeps them (`scripts/gate_flake_record.py:47,238`). T7 pins `shown.index("; last read ") <= 440`.
- **D5.** No tracker blocks and no flake-record edit. The record entry already names this step (`gate-flake-record.json:88`). #1876 G5 stays open.

## 4. Consumers

- Importers of `tests.fixtures.federation_cluster` (search `fixtures\.federation_cluster|federation_cluster_node` over the repo outside `logs/`):
  - `tests/test_ad1198_cluster_gate.py`
  - `tests/test_ad1198_cluster_harness_seams.py`
  - `tests/test_ad1198_identity_gate.py`
  - `tests/test_ad1198_fork_recovery_gate.py`
  - `tests/test_ad1198_peer_http_gate.py`
  - `tests/test_ad1198_peer_reset_gate.py`
  - `tests/test_ad1198_a2a_peer_gate.py`
  - (`tests/conftest.py:235` names the runner in a docstring only.)
- Every `explain(` call site keeps its meaning:
  - the success-path assertions at cluster gate 132, 166, 173, 178, 188 and 302;
  - `fork_recovery_gate:171`, `identity_gate:61,68`, `peer_http_gate:92`, `peer_reset_gate:90`;
  - seams 80, 139 and 160.
  - All use `in`, `startswith` or a message, never whole-text equality.
- Status consumers read keys only: `_received` at `test_ad1198_cluster_gate.py:109`, plus `:191`, `identity_gate:51`, `fork_recovery_gate:129,131,164-167` and `peer_reset_gate:70`.

## 5. Tests

| # | Name (in `test_ad1198_cluster_harness_seams.py` unless stated) | Asserts |
|---|---|---|
| T1 | `test_g5_the_proxy_marks_a_payload_sent_only_once_its_back_socket_send_returns` | While the relay's send is held: recorded, not in `sent`, `alive()`. After release: in `sent`. |
| T2 | `test_g5_the_proxy_marks_each_copy_it_sends_and_no_payload_it_drops` | The sink receives `first`, then `second` twice, then `injected`; `sent` equals that list; `seen` has `dropped`, and `sent` does not. |
| T3 | `test_g5_inbound_marks_count_each_frame_the_router_delivers_before_it_is_parsed` | The real `_recv_loop` with a fake ROUTER: `frames == 3`, read types are request and response, only the request is dispatched, the real classes are unwrapped. |
| T4 | `test_g5_inbound_marks_hold_a_dispatch_from_entry_until_it_returns_or_raises` | The dispatch is shown while held, cleared after return and after a raise; the exception propagates. |
| T5 | `test_g5_inbound_marks_wrap_nothing_when_a_seam_is_missing` | `install` returns False, wraps nothing, leaves the real classes untouched; the snapshot is empty. |
| T6 | `test_g5_the_status_op_reports_the_inbound_marks` | `_answer` status carries `inbound` = snapshot, or None when no marks are installed. |
| T7 | `test_g5_explain_splits_a_missing_reply` (5 cases) | Exact proxy lines, the `intents_received` line and the inbound tail per case; the new fields fit within the record's 500 characters. |
| T8 | `test_g5_explain_renders_every_part_when_a_mark_is_unavailable` | A relay without `sent` and a node without `inbound` each render as unavailable while the other lines stand; a status read that raises renders both node-2 lines as unavailable; the log parts are still assembled. |
| T9 | `test_ad1198_cluster_gate.py::test_m6_partition_admits_nothing_and_heals_without_rekeying` (changed) | The explanation also carries `proxy sent 1to2 intent_request 1 of `, `node-2 inbound (status in ` and ` s): intent_request 1 of `. This is the real two-node seam with `set_drop(True)`. |

**Focused check.** The second command boots real clusters. Never run it while a gate runs on this host.
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1198_cluster_harness_seams.py -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_ad1198_cluster_gate.py::test_m6_partition_admits_nothing_and_heals_without_rekeying" "tests/test_ad1198_cluster_gate.py::test_m6_pinned_cluster_does_cross_ship_work_with_signed_provenance" -q -n 0
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad1198_cluster_gate.py tests/test_ad1198_identity_gate.py tests/test_ad1198_fork_recovery_gate.py tests/test_ad1198_peer_http_gate.py tests/test_ad1198_peer_reset_gate.py tests/test_ad1198_a2a_peer_gate.py --collect-only -q -n 0
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
The other cluster tests run in the broad gate.

## 6. Implementation

### Section 1 (commit 1): `tests/fixtures/federation_cluster.py`

**P-FC-1** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
def _topic(payload: bytes) -> str | None:
    with contextlib.suppress(ValueError, AttributeError):
        message = json.loads(payload)
        kind = message.get("type")
        return kind if type(kind) is str else None
    return None
```
REPLACE:
```python
def _topic(payload: bytes) -> str | None:
    with contextlib.suppress(ValueError, AttributeError):
        message = json.loads(payload)
        kind = message.get("type")
        return kind if type(kind) is str else None
    return None


def _inbound_text(marks: Any) -> str:
    """node-2's inbound marks (``InboundMarks.snapshot`` in the node runner, #1876 G5) as one line: the intent requests
    among the frames its receive loop read, the dispatch it is in, the age of its last read and the frames by type.
    Raises ``LookupError`` when the node reported none, or what a malformed snapshot raises; ``explain`` renders it."""
    if marks is None:
        raise LookupError("the node reported no inbound marks")
    read = marks["read"]
    dispatching = ", ".join(f"{kind} for {seconds} s" for kind, seconds in marks["dispatching"]) or "none"
    last = "never" if marks["last_read_s"] is None else f"{marks['last_read_s']} s ago"
    by_type = ", ".join(f"{kind} {count}" for kind, count in sorted(read.items())) or "none"
    return (
        f"intent_request {read.get('intent_request', 0)} of {marks['frames']} frames read; "
        f"dispatching {dispatching}; last read {last}; by type {by_type}"
    )
```

**P-FC-2** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
    DEALER with routing id ``mitm-<lane>``. Every payload is recorded in ``seen`` before it is dropped,
    duplicated or passed on whole.
    """
```
REPLACE:
```python
    DEALER with routing id ``mitm-<lane>``. Every payload is recorded in ``seen`` before it is dropped,
    duplicated or passed on whole, and each copy sent on a back socket, relayed or injected, is recorded in ``sent``
    once that send has returned (#1876 G5).
    """
```

**P-FC-3** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
        self._seen: dict[str, list[bytes]] = {lane: [] for lane in lanes}
```
REPLACE:
```python
        self._seen: dict[str, list[bytes]] = {lane: [] for lane in lanes}
        self._sent: dict[str, list[bytes]] = {lane: [] for lane in lanes}  # #1876 G5: once a back send has returned
```

**P-FC-4** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
                    if not drop:
                        for _ in range(copies):
                            backs[lane].send(payload)
                while True:
                    try:
                        lane, payload, sent = self._injections.get_nowait()
                    except queue.Empty:
                        break
                    backs[lane].send(payload)
                    sent.set()
```
REPLACE:
```python
                    if not drop:
                        for _ in range(copies):
                            backs[lane].send(payload)
                            with self._lock:  # #1876 G5: marked only once the send has returned
                                self._sent[lane].append(payload)
                while True:
                    try:
                        lane, payload, sent = self._injections.get_nowait()
                    except queue.Empty:
                        break
                    backs[lane].send(payload)
                    with self._lock:
                        self._sent[lane].append(payload)
                    sent.set()
```

**P-FC-5** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
    def seen(self, lane: str, topic: str | None = None) -> list[bytes]:
        """A copy of every payload ``lane`` received, in order; only those of JSON ``type`` ``topic`` if given."""
        with self._lock:
            payloads = list(self._seen[lane])
        return payloads if topic is None else [payload for payload in payloads if _topic(payload) == topic]
```
REPLACE:
```python
    def seen(self, lane: str, topic: str | None = None) -> list[bytes]:
        """A copy of every payload ``lane`` received, in order; only those of JSON ``type`` ``topic`` if given."""
        with self._lock:
            payloads = list(self._seen[lane])
        return payloads if topic is None else [payload for payload in payloads if _topic(payload) == topic]

    def sent(self, lane: str, topic: str | None = None) -> list[bytes]:
        """#1876 G5: a copy of every payload sent on ``lane``'s back socket, relayed or injected, one per copy, in
        order; only those of JSON ``type`` ``topic`` if given. A payload is added once its ``send`` has returned
        (queued by ZeroMQ for the receiving node, not proof that the node read it), so one in ``seen`` and not here
        was dropped, or its send has not returned."""
        with self._lock:
            payloads = list(self._sent[lane])
        return payloads if topic is None else [payload for payload in payloads if _topic(payload) == topic]
```

**P-FC-6** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
        """Send ``payload`` down ``lane``'s back socket; returns once the proxy thread has sent it."""
```
REPLACE:
```python
        """Send ``payload`` down ``lane``'s back socket; returns once the proxy thread has sent it and marked it in
        ``sent``."""
```

**P-FC-7** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
        """A forward's whole outcome as text, which pytest never shortens (a dict message is cut to 240 characters),
        and the state that splits a missing reply three ways (#1876 G4): no ``intent_request`` on the 1to2 lane
        (node-1 or the proxy thread), a request node-2 did not receive (the proxy or the ROUTER), or a request
        received with no ``intent_response`` (node-2's loop or its reply). The lane counts run from the proxy's start.
```
REPLACE:
```python
        """A forward's whole outcome as text, which pytest never shortens (a dict message is cut to 240 characters),
        and the state that splits a missing reply (#1876 G4, G5): no ``intent_request`` recorded on the 1to2 lane
        (node-1 or the proxy thread); one recorded and not sent on the lane's back socket (dropped, or its send has
        not returned); one sent that node-2's receive loop never read (lost on the link when nothing is dispatching,
        or held behind the dispatch shown); one read that ``intents_received`` never counted (held in the dispatch
        shown, or refused); or one counted with no ``intent_response`` (node-2's loop or its reply). The lane counts
        run from the proxy's start, node-2's inbound marks from its process's start; both node-2 lines come from one
        status read, whose answer time is shown.
```

**P-FC-8** (`tests/fixtures/federation_cluster.py`)

SEARCH:
```python
        if self.proxy is not None:
            try:
                parts.append(
                    f"proxy alive {self.proxy.alive()}: "
                    f"1to2 intent_request {len(self.proxy.seen('1to2', 'intent_request'))}, "
                    f"2to1 intent_response {len(self.proxy.seen('2to1', 'intent_response'))}"
                )
            except Exception as error:  # noqa: BLE001 -- rendered in place of the lane counts
                parts.append(f"proxy {unavailable(error)}")
        if "node-2" in self._runs:
            try:
                parts.append(f"node-2 intents_received {self.status('node-2')['federation']['intents_received']}")
            except Exception as error:  # noqa: BLE001 -- rendered in place of the read, never raised over the assertion
                parts.append(f"node-2 intents_received {unavailable(error)}")
```
REPLACE:
```python
        if self.proxy is not None:
            try:
                parts.append(
                    f"proxy alive {self.proxy.alive()}: "
                    f"1to2 intent_request {len(self.proxy.seen('1to2', 'intent_request'))}, "
                    f"2to1 intent_response {len(self.proxy.seen('2to1', 'intent_response'))}"
                )
            except Exception as error:  # noqa: BLE001 -- rendered in place of the lane counts
                parts.append(f"proxy {unavailable(error)}")
            try:  # #1876 G5: in its own guard, so the lane counts above stand without it
                parts.append(
                    f"proxy sent 1to2 intent_request {len(self.proxy.sent('1to2', 'intent_request'))} "
                    f"of {len(self.proxy.sent('1to2'))}, "
                    f"2to1 intent_response {len(self.proxy.sent('2to1', 'intent_response'))}"
                )
            except Exception as error:  # noqa: BLE001 -- rendered in place of the sent counts
                parts.append(f"proxy sent {unavailable(error)}")
        if "node-2" in self._runs:
            status: Mapping[str, Any] | None = None
            asked = 0.0
            try:
                began = time.monotonic()
                status = self.status("node-2")
                asked = round(time.monotonic() - began, 2)
                parts.append(f"node-2 intents_received {status['federation']['intents_received']}")
            except Exception as error:  # noqa: BLE001 -- rendered in place of the read, never raised over the assertion
                parts.append(f"node-2 intents_received {unavailable(error)}")
            try:  # #1876 G5: node-2's inbound marks, from the same status read, in their own guard
                if status is None:
                    raise LookupError("no status was read")
                parts.append(f"node-2 inbound (status in {asked} s): {_inbound_text(status.get('inbound'))}")
            except Exception as error:  # noqa: BLE001 -- rendered in place of the marks
                parts.append(f"node-2 inbound {unavailable(error)}")
```

### Section 2 (commit 1): `tests/fixtures/federation_cluster_node.py`

**P-FN-1** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
Run as a script by ``tests/fixtures/federation_cluster.py`` (the parent harness), never imported by a test::
```
REPLACE:
```python
Run as a script by ``tests/fixtures/federation_cluster.py`` (the parent harness)::
```

**P-FN-2** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
Import-safe: everything runs only when this file is run as a script.
```
REPLACE:
```python
Import-safe: everything runs only when this file is run as a script. ``tests/test_ad1198_cluster_harness_seams.py``
imports ``InboundMarks`` and ``_answer`` to check them with no node running (#1876 G5).
```

**P-FN-3** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
async def _answer(command: dict[str, Any], runtime: Any) -> tuple[str, dict[str, Any]]:
    """The event that answers one op."""
```
REPLACE:
```python
def _kind(message: Any) -> str:
    """A message's ``type`` when it is a ``str``, else ``"?"``."""
    kind = getattr(message, "type", None)
    return kind if type(kind) is str else "?"


class InboundMarks:
    """#1876 G5: what this node read from its federation ROUTER and what it is dispatching, for ``ClusterHarness.explain``.

    ``install`` wraps, in this process only, two seams an inbound message crosses before the envelope guard:
    ``_deserialize``, which the ZeroMQ receive loop calls once for each frame its ROUTER delivered (``frames`` counts
    it before it is parsed, ``read`` counts the parsed ones by ``type``), and the signed seam's ``_on_inbound``, which
    that loop awaits for every message other than an ``intent_response`` before it reads the next frame
    (``dispatching`` holds each call from entry to return, with its ``type``). Nothing is logged, sent or locked: the
    wrappers run on the node's event loop thread, as the status op that reads them does.
    """

    def __init__(self) -> None:
        self.frames = 0
        self.read: dict[str, int] = {}
        self.last_read: float | None = None
        self._dispatching: dict[int, tuple[str, float]] = {}
        self._calls = 0

    def install(self, transport_cls: Any, signed_cls: Any) -> bool:
        """Wrap ``transport_cls._deserialize`` and ``signed_cls._on_inbound``, before the bridge starts (it binds
        ``_on_inbound`` then); ``False``, wrapping nothing, when either is missing."""
        deserialize = getattr(transport_cls, "_deserialize", None)
        on_inbound = getattr(signed_cls, "_on_inbound", None)
        if not callable(deserialize) or not callable(on_inbound):
            return False
        marks = self

        def counted(transport: Any, data: bytes) -> Any:
            marks.frames += 1  # before the parse, which may raise
            marks.last_read = time.monotonic()
            message = deserialize(transport, data)
            kind = _kind(message)
            marks.read[kind] = marks.read.get(kind, 0) + 1
            return message

        async def dispatched(transport: Any, message: Any) -> None:
            marks._calls += 1
            call = marks._calls
            marks._dispatching[call] = (_kind(message), time.monotonic())
            try:
                await on_inbound(transport, message)
            finally:
                del marks._dispatching[call]

        transport_cls._deserialize = counted
        signed_cls._on_inbound = dispatched
        return True

    def snapshot(self) -> dict[str, Any]:
        """The marks as JSON: ``frames``, ``read``, ``last_read_s`` (seconds since the last frame, or ``None``) and
        ``dispatching`` (``[type, seconds]`` per call in progress)."""
        now = time.monotonic()
        return {
            "frames": self.frames,
            "read": dict(self.read),
            "last_read_s": None if self.last_read is None else round(now - self.last_read, 2),
            "dispatching": [[kind, round(now - began, 2)] for kind, began in self._dispatching.values()],
        }


async def _answer(command: dict[str, Any], runtime: Any, inbound: InboundMarks | None) -> tuple[str, dict[str, Any]]:
    """The event that answers one op; ``inbound`` is this node's installed ``InboundMarks``, if any (#1876 G5)."""
```

**P-FN-4** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
    if op == "status":
        federation = None if bridge is None else bridge.federation_status()
        return "status", {"federation": federation, **await _key_fields(binding)}
```
REPLACE:
```python
    if op == "status":
        federation = None if bridge is None else bridge.federation_status()
        return "status", {
            "federation": federation, "inbound": None if inbound is None else inbound.snapshot(),
            **await _key_fields(binding),
        }
```

**P-FN-5** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
    import probos
    from probos.cognitive.llm_client import MockLLMClient
    from probos.config import load_config
    from probos.runtime import ProbOSRuntime

    began = time.monotonic()
```
REPLACE:
```python
    import probos
    from probos.cognitive.llm_client import MockLLMClient
    from probos.config import load_config
    from probos.federation.signed_transport import SignedFederationTransport
    from probos.federation.transport import FederationTransport
    from probos.runtime import ProbOSRuntime

    marks = InboundMarks()  # #1876 G5: before the runtime exists, so the bridge's start binds the wrapped seam
    inbound = marks if marks.install(FederationTransport, SignedFederationTransport) else None
    began = time.monotonic()
```

**P-FN-6** (`tests/fixtures/federation_cluster_node.py`)

SEARCH:
```python
                kind, data = await _answer(command, runtime)
```
REPLACE:
```python
                kind, data = await _answer(command, runtime, inbound)
```

### Section 3 (commit 1): `tests/test_ad1198_cluster_harness_seams.py`

**P-TS-1** (`tests/test_ad1198_cluster_harness_seams.py`)

SEARCH:
```python
"""AD-1198 (#1135) M6 and #1876 G4: the cluster harness's own seams, checked with no node running.

``tests/test_ad1198_cluster_gate.py`` marks its whole module ``slow`` and ``heavy_fixture``, because each of its tests
boots two real ProbOS processes. The tests here boot none (a derived config, a proxy relaying to a closed port, a
harness that is never entered), so they carry no mark and a ``-m 'not slow'`` run keeps them. No test reaches the
real OS keyring (AD-1196's autouse guard is imported, H5).
"""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
import yaml

from tests.fixtures.federation_cluster import NODES, ClusterHarness, WireProxy, derive_node_config
```
REPLACE:
```python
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
```

**P-TS-2** (`tests/test_ad1198_cluster_harness_seams.py`)

SEARCH:
```python
    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unformattable()})
    assert shown.startswith("forward outcome unavailable (_TextFormatRaises: original diagnostic)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (an exception whose name and text could not be rendered)" in shown, shown
```
REPLACE:
```python
    monkeypatch.setattr(harness, "run_of", run_of)
    shown = harness.explain({"unknown": 1, "value": _Unformattable()})
    assert shown.startswith("forward outcome unavailable (_TextFormatRaises: original diagnostic)\n"), shown
    for name in NODES:
        assert f"{name} log unavailable (an exception whose name and text could not be rendered)" in shown, shown


# -- #1876 G5: what the relay sent, what node-2 read and what it is dispatching --------------------------------------


def _request(tag: str) -> bytes:
    return json.dumps({"type": "intent_request", "message_id": tag}).encode()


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
        _send_raw(proxy.front_port("1to2"), first, b"node-1")
        assert _sink_payloads(sink, 1) == [first]  # relayed before the duplicate is armed
        proxy.duplicate_next("1to2")
        _send_raw(proxy.front_port("1to2"), second, b"node-1")
        assert _sink_payloads(sink, 2) == [second, second]
        proxy.set_drop(True)
        _send_raw(proxy.front_port("1to2"), dropped, b"node-1")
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
```

### Section 4 (commit 1): `tests/test_ad1198_cluster_gate.py`

**P-TG-1** (`tests/test_ad1198_cluster_gate.py`)

SEARCH:
```python
        # #1876 G4 regression check: an unanswered forward (the partition stalls node-2 for node-1) fails with its
        # whole explanation; pytest would cut a dict message to 240 characters.
        with pytest.raises(AssertionError) as unanswered:
            assert cut["ok"], cluster.explain(cut)
        shown = str(unanswered.value)
        for needle in (
            '"unknown": 1', '"seconds": ', '"results": ', "1to2 intent_request 2, 2to1 intent_response 1",
            "node-2 intents_received 1", _FORWARD_BEGAN, _FORWARD_ENDED,
        ):
```
REPLACE:
```python
        # #1876 G4 and G5 regression check: an unanswered forward (the partition stalls node-2 for node-1) fails with
        # its whole explanation; pytest would cut a dict message to 240 characters.
        with pytest.raises(AssertionError) as unanswered:
            assert cut["ok"], cluster.explain(cut)
        shown = str(unanswered.value)
        for needle in (
            '"unknown": 1', '"seconds": ', '"results": ', "1to2 intent_request 2, 2to1 intent_response 1",
            "node-2 intents_received 1", _FORWARD_BEGAN, _FORWARD_ENDED,
            # G5: the relay sent the first request (its mark precedes its relay of the answer that forward_ok got) and
            # dropped the second, and node-2's receive loop read only the first
            "proxy sent 1to2 intent_request 1 of ", "node-2 inbound (status in ", " s): intent_request 1 of ",
        ):
```

**Commit:** one commit. Paths (stage explicitly; never `git add -A`):
- `tests/fixtures/federation_cluster.py`
- `tests/fixtures/federation_cluster_node.py`
- `tests/test_ad1198_cluster_harness_seams.py`
- `tests/test_ad1198_cluster_gate.py`

Subject: `Cluster harness marks what the relay sent and what node-2 read and is dispatching (#1876 G5 slice 1)`. Body ends `Refs #1876.`

## 7. Mutation table (campaign of record: overlay of the four files on `9730e673`)

| # | Mutant | Killed by |
|---|---|---|
| M1 | `_run`: append to `_sent` before `backs[lane].send` | T1 |
| M2 | no `_sent` append after a relayed send | T2 (T9) |
| M3 | `_sent` appended at record time, so dropped payloads are marked too | T2, T1 (T9) |
| M4 | one `_sent` append per payload, not per copy | T2 |
| M5 | no `_sent` append after an injected send | T2 |
| M6 | `frames` incremented after the parse | T3 |
| M7 | counting moved from `_deserialize` into `_on_inbound` | T3 |
| M8 | `install` patches `FederationTransport` / `SignedFederationTransport` instead of its arguments | T3 |
| M9 | dispatch mark removed without `finally` | T4 |
| M10 | dispatch mark removed before the awaited call | T4 |
| M11 | `install` wraps `_deserialize` before checking `_on_inbound` | T5 |
| M12 | status op omits `inbound` | T6 (T9) |
| M13 | sent counts rendered inside the lane-count `try` | T8 |
| M14 | inbound rendered inside the `intents_received` `try` | T8 |
| M15 | `_inbound_text(None)` returns text instead of raising | T8 |
| M16 | `dispatching` dropped from `_inbound_text`, or moved after `last read` | T7 |
| M17 | `main` installs nothing (`inbound = None`) | T9 only (one real-cluster run, about 1 to 2 min) |
| M18 | `main` installs after `runtime.start()` | **Not killed.** The dispatch wrap would never bind (`bridge.py:1059` -> `signed_transport.py:88`), but node-2 is idle at T9's explain time, so `dispatching none` reads the same. Guarded by Diff Reviewer property 4. |

Rerun rule: a mutant is rerun if the file it changes differs by sha256 from the campaign's overlay.

## 8. What This Does NOT Change

- Nothing under `src/`, `scripts/`, `config/`, the gate wrapper or any runtime file.
- No forward budget, worker count or `process_timing` mark.
- `docs/development/gate-flake-record.json`: unchanged.
- PROGRESS.md and DECISIONS.md: unchanged (D5).
- G5's second half (a readiness handshake or a #1523 load finding) stays open.
- The 2to1 side (node-1's inbound marks) is not rendered.
- No socket monitor (slice 2).

## 9. Acceptance Criteria

- T1-T8 pass at `-n 0`; T9 and the m6 test pass at `-n 0` (not while a gate runs on this host).
- The six gate files collect; `check_architecture_principles.py --check` is green.
- M1-M17 are each killed by the named test.
- One canonical full gate, with a receipt.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Properties for the Diff Reviewer**
1. Only the four test files change; there is no new dependency (pyzmq and pytest are already imported by these files).
2. `WireProxy` appends to `_sent` under `_lock` only after `send` returns: once per copy, once per injection, never for a dropped payload. `seen`, `set_drop`, `duplicate_next` and `wait_seen` behave as before. `inject` returns after the mark.
3. Every existing `explain` line keeps its exact text. The two new parts each have their own guard and use `unavailable()`. Node-2's status is read once.
4. The node runner installs the marks before `ProbOSRuntime(...)` is built; they wrap only the classes passed, and nothing when either method is missing. The wrappers log, send, lock and write nothing; the dispatch mark is removed in `finally`.
5. The node runner stays import-safe: no `probos` import at module level.
6. The status event only gains the key `inbound`.
7. ASCII only; CRLF preserved in the working copies.

**PR body:** "#1876 G5 slice 1 (diagnosis, test-only). `ClusterHarness.explain` now splits a missing reply at the relay's back send, node-2's ROUTER read and node-2's dispatch: marks are taken in the proxy and, by class wraps inside the node process, at `_deserialize` and `_on_inbound`. Nothing under `src/` changes. It does not repair the flake. The next red's explanation chooses between a readiness handshake and a #1523 load finding. Refs #1876."

**Tracking:** a G5 sub-bullet on #1876 (section 14). No tracker blocks, no ledger regeneration.

## 10. Verified Against Codebase (2026-12-10, base `9730e673`; line numbers are the base's)

```
git rev-parse HEAD -> 9730e6738e89392d9392ad55c48d5cc8003d2282
tests/fixtures/federation_cluster.py
  257-262 def _topic ...; 270-272 WireProxy docstring tail; 279 self._seen ...; 315 recv_multipart()[-1];
  316-318 lock, _seen append, drop = self._drop; 323-325 if not drop / backs[lane].send(payload); 331-332 inject send,
  sent.set(); 342-345 set_drop; 352-356 seen; 375 inject docstring; 429 self.proxy: WireProxy | None = None;
  437 self._runs; 445-446 __enter__ -> _new_ports; 496 WireProxy({"1to2": ports["node-2"], ...});
  712-714 status -> control.wait(name, "status", OP_TIMEOUT_S); 815 def explain; 816-819 docstring;
  827-835 unavailable(); 842-855 proxy and node-2 parts; 40 import time; 42 Mapping imported
tests/fixtures/federation_cluster_node.py
  3 "never imported by a test::"; 27 "Import-safe: ..."; 38 import time; 61-62 async def _answer(command, runtime);
  97-99 status op; 193-196 imports in main; 198 began = time.monotonic(); 227 await _answer(command, runtime); 252 basicConfig INFO
src/probos/federation/transport.py
  116-119 ROUTER, ROUTER_HANDOVER; 175-182 send_to_peer; 273-295 _recv_loop (278 recv_multipart, 279-280 len<2,
  284 self._deserialize(payload), 286-290 response vs _inbound_handler, 294-295 logger.debug); 310 def _deserialize
src/probos/federation/signed_transport.py
  85-88 _inbound_handler setter binds self._on_inbound; 111-116 send_to_peer seals; 125-146 receive_with_timeout;
  182-196 _on_inbound (187 admission, 189 PEER_REQUEST_TOPICS, 191 RESPONSE_TOPICS, 194 guard.admit)
src/probos/federation/bridge.py
  1059 transport._inbound_handler = self.handle_inbound; 1173 forward_intent; 1214 send_to_peer; 1223 receive_with_timeout;
  1500-1501 intent_request dispatch; 1625 relay rate (relay_one_way only); 1654 intents_received += 1; 1805-1811 intent_response send;
  2267-2271 gossip loop sleeps gossip_interval_seconds first; 2367/2386 federation_status intents_received
src/probos/federation/envelope.py
  70 RESPONSE_TOPICS; 73 PEER_REQUEST_TOPICS; 90 STORE_WRITE_SETTLE_S = 6.0; 747-784 admit (768-770 _accept_lock, 777 WARNING)
src/probos/federation/admission.py 102-127 admits_message and _refused
config/node-1.yaml:97, config/node-2.yaml:97 gossip_interval_seconds: 10
src/probos/config_models/core.py:160-161 loop_stall_warn_seconds default 1.0; tests/conftest.py:230-236 children run the real sampler
src/probos/utils/loop_stall.py:195-200 "BF-932: event loop blocked ..." WARNING
tests/test_ad1198_cluster_gate.py
  26 imports probos.federation.envelope at module top; 88-99 _send_raw; 109 _received; 132 the m6 assertion; 150, 192 refusal_lines == [];
  163 set_drop(True); 175-184 the G4 regression needles
tests/test_ad1198_cluster_harness_seams.py 1-24 docstring and imports; 74-163 explain seam tests (159-163 the last block)
tests/test_ad1197_signed_envelopes.py:2154 precedent: a SignedFederationTransport subclass overriding _on_inbound
docs/development/gate-flake-record.json 14, 16 watch window 481c182d completed; 80-88 the entry; 116 bf1018b message
scripts/gate_flake_record.py 47 _MESSAGE_LIMIT = 500; 238 message[:_MESSAGE_LIMIT]
scripts/check_architecture_principles.py 1194-1197 --check
pyproject.toml 181 asyncio_mode = "auto"; 196 addopts "-n 16 --dist=loadfile"
d:/ProbOS/.venv/Lib/site-packages/zmq/sugar/socket.py 80 class Socket; 623 def send (the 578-613 entries are overloads)
git ls-files --eol: all four files i/lf w/crlf
```

## 11. Absence Verified (2026-12-10)

| Claim | Search run | Found | Holds |
|---|---|---|---|
| `FederationTransport._deserialize` has one caller in `src` | `_deserialize\(\|recv_multipart\|\.recv\(` in `src/probos/federation` | `transport.py:278,284,310`; NATS at `nats_transport.py:255,283,303` (another class) | yes |
| Only the signed setter replaces the inner handler | `_inbound_handler` in `src/probos` | `bridge.py:1059`; `signed_transport.py:82-88`; transports' own fields | yes |
| No HWM or size option on federation sockets | `setsockopt\|HWM\|MAXMSGSIZE\|_relay_rate\[\|RCVTIMEO` in `src/probos/federation` | `transport.py:118,126`; `bridge.py:1625`; multicast only | yes |
| No inbound-frame counter in `src` | `frames_read\|inbound_frames\|frames_received` in `src/probos` | none | yes |
| No `sent` / `InboundMarks` / `_inbound_text` / `"inbound"` name in use | `InboundMarks\|def sent\(\|\.sent\(\|_inbound_text\|"inbound"` in `tests` | `test_ad1327_verifier_tier.py:121` (an unrelated class) | yes |
| No test compares the whole status event | `\.status\(\|"ready"\|\["key_status"\]\|== \{"federation"` in `tests/test_ad1198_*.py` | key reads only | yes |
| `_answer` has one caller | `_answer\(` in the node runner | 61, 227 | yes |
| No test imports the node runner today | `federation_cluster_node` in `tests` (excluding the 1197 file) | conftest docstring (235), harness (6, 55), the runner itself | yes |
| `intent_request` is no peer-request or response topic | `PEER_REQUEST_TOPICS =\|RESPONSE_TOPICS =` | `envelope.py:70,73` | yes |
| No ruff config pins import order | Glob `{ruff.toml,.ruff.toml,setup.cfg,.flake8}`; grep `[tool.ruff` in `pyproject.toml` | none | yes |

## 12. Check again at build time

- Re-grep every SEARCH anchor in section 6 on the build base. Each must match once in the CRLF-normalised file.
- If main has moved, rerun the consumer search (`fixtures\.federation_cluster|federation_cluster_node`) and the `explain(` call sites.

## 13. Prior Art and Blind Spots

- **External prior art:** skipped. This is ProbOS-specific test-harness plumbing.
- **ZeroMQ's `zmq_socket_monitor`:** considered, deferred to slice 2 (the handshake). It splits libzmq from TCP inside "link".
- **Blind spot 1, the proxy's back DEALER connects early.** It connects to node-2's port at `__enter__` (`federation_cluster.py:445-446,496`), minutes before node-2 binds it. Nothing ties node-2's "ready" event to that connection being up. Slice 1 makes this visible: a request is sent, but node-2's frame count is below the proxy's 1to2 total and nothing is dispatching.
- **Blind spot 2, the loop-stall sampler is already evidence.** Node-2 runs the real sampler (`conftest.py:230-236`). bf1018b's tail has no "event loop blocked" line (`loop_stall.py:195-200`), which points away from a synchronous block of node-2's loop.
- **Blind spot 3, silent drops.** A frame that fails to parse, and a signed-seam drop without a handler or of a peer-request topic, leave no log line at INFO (`transport.py:294-295`; `signed_transport.py:185-190`). The dispatch mark catches both: read 1, dispatching none, no refusal line.
- **Considered, deferred:** node-1's inbound marks for the 2to1 side, and a load loop on this host (G4's 432-forward storm did not reproduce).

## 14. Rollout

There is nothing to deploy. On the next red of a cluster forward:
1. The gate log holds the whole `explain` text.
2. The flake record's evidence pair keeps the first 500 characters, which T7 shows carry the new lines.
3. The weekly flake check adds that pair to the class R entry. It reopens nothing, because the #1967 window completed on 2026-12-04.
4. The Architect classifies it from this table:

| Proxy recorded / sent | Node-2 read (`intent_request` r of F) | Dispatching | `intents_received` | Reading | Second half |
|---|---|---|---|---|---|
| 0 | - | - | 0 | node-1 or its socket | look at node-1; neither repair |
| 1 / 0 (alive) | - | - | 0 | the relay's send has not returned | harness repair |
| 1 / 1 | 0, F below the proxy's 1to2 total | none | 0 | lost or held on the link | readiness handshake |
| 1 / 1 | 0 | another message for about 10 s | 0 | held behind that message | #1523 load finding |
| 1 / 1 | 1 | `intent_request` for about 10 s | 0 | held in admission or the guard (lock or store) | #1523 load finding |
| 1 / 1 | 1 | none | 0 | refused (refusal line) or dropped silently | a refusal is a finding; a silent drop is a bug to file |
| 1 / 1 | 1 | `intent_request` | 1 | the handler is slow | #1523 load finding |

**On #1876, after the merge:** add under G5: "Slice 1 (diagnosis) merged in PR #<n> (`<merge>`): `explain` now shows what the relay sent on its back socket, how many frames node-2's receive loop read (by type, with the last read's age) and what node-2 is dispatching, all test-side; nothing under `src/` changed. It does not repair the flake and proves nothing until the next red. Open: the second half -- a readiness handshake through the lane or a #1523 load finding -- chosen from the first red these fields explain (contract section 14)." G5 stays unticked.
