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
