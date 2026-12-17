"""BF-1087 (#2173): SemanticKnowledgeLayer.stop() releases its chromadb client.

An open chromadb 1.5.8 PersistentClient holds four C-runtime stdio streams until it is closed; the table holds 512
(509 usable). S1 to S4 pin the call and its order with a spy client; C1 measures the stdio table around a real
start, query and stop (Windows only); R1 proves a start after a stop on one path reads what was indexed.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path
from typing import Any

import pytest

from probos.knowledge.semantic import SemanticKnowledgeLayer

_LOGGER = "probos.knowledge.semantic"
_EMFILE = 24


class _SpyClient:
    """Stands in for a chromadb client: records the layer's state at each ``close()`` call."""

    def __init__(self, layer: SemanticKnowledgeLayer, *, error: Exception | None = None) -> None:
        self._layer = layer
        self._error = error
        self.calls: list[tuple[Any, int]] = []

    def close(self) -> None:
        self.calls.append((self._layer._client, len(self._layer._collections)))
        if self._error is not None:
            raise self._error


def _held(tmp_path: Path, *, error: Exception | None = None) -> tuple[SemanticKnowledgeLayer, _SpyClient]:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    spy = _SpyClient(layer, error=error)
    layer._client = spy
    layer._collections = {"agents": object(), "records": object()}
    return layer, spy


def _stdio_capacity() -> tuple[int, int]:
    """How many more C-runtime stdio streams this process can open, and the errno that stopped the count.

    Opens the null device with the universal C runtime's ``fopen`` until it fails, then ``fclose``s every stream it
    opened, so the process is left as it found it. Python's file objects (pytest's capture files among them) use
    low-level descriptors, not stdio streams, so they are not in this count.
    """
    crt = ctypes.CDLL("ucrtbase")
    crt.fopen.restype = ctypes.c_void_p
    crt.fopen.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
    crt.fclose.restype = ctypes.c_int
    crt.fclose.argtypes = (ctypes.c_void_p,)
    crt._errno.restype = ctypes.POINTER(ctypes.c_int)
    streams: list[int] = []
    error = 0
    try:
        while len(streams) < 9000:
            stream = crt.fopen(b"NUL", b"rb")
            if not stream:
                error = crt._errno().contents.value
                break
            streams.append(stream)
    finally:
        for stream in streams:
            crt.fclose(stream)
    return len(streams), error


async def _index_and_find(layer: SemanticKnowledgeLayer) -> list[str]:
    await layer.index_agent(
        agent_type="news_fetcher",
        intent_name="fetch_news",
        description="Fetches news from RSS feeds",
        strategy="new_agent",
    )
    return [r["id"] for r in await layer.search("news", types=["agents"], include_episodes=False)]


async def test_bf1087_stop_closes_the_client_it_held_once_after_dropping_its_references(tmp_path: Path) -> None:
    layer, spy = _held(tmp_path)
    await layer.stop()
    assert spy.calls == [(None, 0)], "close() runs once, after the layer dropped its client and its collections"
    assert layer._client is None and layer._collections == {}


async def test_bf1087_a_second_stop_closes_nothing(tmp_path: Path) -> None:
    layer, spy = _held(tmp_path)
    await layer.stop()
    await layer.stop()
    assert len(spy.calls) == 1


async def test_bf1087_stop_before_start_is_quiet(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        await layer.stop()
    assert layer._client is None and layer._collections == {}
    assert [r for r in caplog.records if r.name == _LOGGER and r.levelno >= logging.WARNING] == []


async def test_bf1087_a_raising_close_is_a_warning_and_stop_completes(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    layer, spy = _held(tmp_path, error=RuntimeError("bf1087-boom"))
    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        await layer.stop()  # must not raise
    assert len(spy.calls) == 1
    assert layer._client is None and layer._collections == {}, "a failed close leaves no stale client"
    warned = [r for r in caplog.records if r.name == _LOGGER and r.levelno == logging.WARNING]
    assert len(warned) == 1 and "BF-1087" in warned[0].getMessage() and warned[0].exc_info is not None


@pytest.mark.skipif(sys.platform != "win32", reason="BF-1087: the C runtime's stdio table is measured on Windows")
async def test_bf1087_a_started_queried_and_stopped_layer_gives_back_every_stdio_stream(tmp_path: Path) -> None:
    # One warm cycle on another path first: what the first start opens once (the embedding function, chromadb's
    # lazy imports) is not a leak and must not enter the measurement. With the leak, this cycle leaks too.
    warm = SemanticKnowledgeLayer(db_path=tmp_path / "warm")
    await warm.start()
    try:
        await _index_and_find(warm)
    finally:
        await warm.stop()

    before, error = _stdio_capacity()
    assert error == _EMFILE and before >= 8, f"premise: the probe stops at the table's limit with room to see 4 ({before}, errno {error})"
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    await layer.start()
    try:
        assert await _index_and_find(layer) == ["agent_news_fetcher"], "premise: the query reached the collection"
    finally:
        await layer.stop()
    after, _ = _stdio_capacity()
    assert after == before, f"stdio capacity {before} before start, {after} after stop: the layer kept {before - after}"


async def test_bf1087_a_layer_restarted_on_its_path_reads_what_it_indexed(tmp_path: Path) -> None:
    layer = SemanticKnowledgeLayer(db_path=tmp_path / "semantic")
    await layer.start()
    try:
        assert await _index_and_find(layer) == ["agent_news_fetcher"], "premise: indexed and found before the restart"
    finally:
        await layer.stop()
    await layer.start()
    try:
        found = [r["id"] for r in await layer.search("news", types=["agents"], include_episodes=False)]
        assert found == ["agent_news_fetcher"], "the restarted layer reads its path through a live chromadb system"
    finally:
        await layer.stop()
