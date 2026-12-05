"""BF-1013 S2 (#1900): a reply that reports a lookup an earlier turn ran gets no empty-record sentence.

Contract: prompts/bf-1013-s2-earlier-turn-lookup.md. Real objects: the route's reconstruction over the real producer
chain (``_ctx_for_turn``), a real ``ChatThreadStore`` on SQLite, traces built by the real producer
(``build_tool_trace_payload``) and the real pipeline. The attachment store is a stand-in with the real read contract
(the bytes, or ``FileNotFoundError``; ``attachments/store.py:59-61``). Nothing here imports ``earlier_lookup`` at module
level, so the file runs against the unfixed code.
"""

from __future__ import annotations

import asyncio
import hashlib
import itertools
import logging
import threading
from types import SimpleNamespace

import pytest

from probos.cognitive.dm.lookup_claim import LOOKUP_DISCLOSURE
from probos.cognitive.dm.reply_pipeline import DmReplyPipeline
from probos.cognitive.dm.write_ledger import (
    WRITE_CHANNEL_NOTEBOOK,
    ClaimVerdict,
    WriteLedger,
    disclosure_for,
)
from probos.cognitive.swe_harness.agentic_loop import build_tool_trace_payload
from probos.dm_reply import ToolInvocations
from probos.threads import ChatThreadStore
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS
from tests.test_ad1295_tool_success_ledger import _CapturingEpisodicMemory, _agentic_result, _runtime
from tests.test_ad1358_s2_lookup_claim import _ctx_for_turn

_LOGGER = "probos.cognitive.dm.reply_pipeline"
#: Ezri's reply (#1900, second comment, 2026-11-28 20:30 MST), on a turn that ran no tool.
_EZRI = "The lookup returned the entry's title and its first line..."
_HERE, _ELSEWHERE = "here", "elsewhere"


class _Blobs:
    """The AttachmentStore read contract: the bytes, or FileNotFoundError when absent."""

    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}
        self.reads: list[str] = []

    def put_trace(self, *calls: tuple[str, bool], ref: str | None = None) -> str:
        result = _agentic_result(list(calls))
        _entries, blob = build_tool_trace_payload(
            result.tool_calls, result.tool_results, output_max_chars=2000, blob_max_bytes=0,
        )
        return self.put_raw(blob, ref=ref)

    def put_raw(self, blob: bytes, *, ref: str | None = None) -> str:
        key = ref if ref is not None else hashlib.sha256(blob).hexdigest()
        self.blobs[key] = blob
        return key

    async def read(self, content_hash: str) -> bytes:
        self.reads.append(content_hash)
        if content_hash not in self.blobs:
            raise FileNotFoundError(content_hash)
        return self.blobs[content_hash]


class _Threads:
    """A real ChatThreadStore whose ``list_messages`` calls are recorded, with the thread each ran on."""

    def __init__(self, store: ChatThreadStore) -> None:
        self.store = store
        self.calls: list[tuple[str, dict]] = []
        self.threads: list[int] = []

    def list_messages(self, thread_id: str, **kwargs):
        self.calls.append((thread_id, kwargs))
        self.threads.append(threading.get_ident())
        return self.store.list_messages(thread_id, **kwargs)


class _BrokenThreads:
    def list_messages(self, thread_id: str, **kwargs):
        raise RuntimeError("thread store down")


_TRACES = {
    "lookup": lambda b: b.put_trace(("oracle_query", True), ("oracle_query", True)),
    "failed": lambda b: b.put_trace(("oracle_query", False)),
    "web": lambda b: b.put_trace(("web_search", True)),
    "write": lambda b: b.put_trace(("ward_room_post", True)),
    "missing": lambda b: "0" * 64,
    "garbage": lambda b: b.put_raw(b"not json"),
    "not-a-hash": lambda b: b.put_trace(("oracle_query", True), ref="trace-1"),
}


def _reply(trace: str | None = None, *, author: str = "a1", role: str = "agent", where: str = _HERE) -> tuple:
    return (where, author, role, trace)


_ASK = (_HERE, "captain", "captain", None)


def _turn(tmp_path, rows, *, reply: str = _EZRI, calls=()):
    """A thread holding ``rows`` (oldest first), then this turn's context: ``reply`` with ``calls`` in its record."""
    store = ChatThreadStore(tmp_path / "threads.db", clock=itertools.count(1000.0).__next__)
    threads, blobs = _Threads(store), _Blobs()
    ids = {
        _HERE: store.create_thread(title="Ezri", participants=["a1"]).id,
        _ELSEWHERE: store.create_thread(title="Ezri, earlier", participants=["a1"]).id,
    }
    for where, author, role, trace in rows:
        metadata = {"intent_id": "i-0"}
        if trace is not None:
            metadata["tool_trace_ref"] = _TRACES[trace](blobs)
        store.append_message(
            ids[where], author_id=author, role=role,
            body="Hello Ezri" if role == "captain" else "Noted.", metadata=metadata,
        )
    runtime = _runtime(episodic=_CapturingEpisodicMemory())
    runtime.chat_thread_store = threads
    runtime.attachment_store = blobs
    ctx = _ctx_for_turn(_agentic_result(list(calls)), reply, runtime=runtime)
    ctx.chat_thread_id = ids[_HERE]
    return ctx, threads, blobs


def _messages(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records]


def test_ezri_reporting_the_previous_turns_lookup_gets_no_sentence(tmp_path, caplog) -> None:
    caplog.set_level(logging.INFO, logger=_LOGGER)
    ctx, _threads, blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    assert ctx.tool_invocations == ToolInvocations(), "premise: this turn's record is empty"

    asyncio.run(DmReplyPipeline(ctx).run())

    assert ctx.response_text == _EZRI
    assert DmReplyPipeline(ctx).build_response()["response"] == _EZRI
    assert ctx.runtime.episodic_memory.stored[0].outcomes[0]["response"] == _EZRI
    messages = _messages(caplog)
    assert any("AD-1358: lookup-claim check" in m and "The lookup returned" in m for m in messages)
    assert any(m.startswith("BF-1013:") and "oracle_query" in m for m in messages)
    assert len(blobs.reads) == 1


_ROWS = [
    pytest.param([_reply("lookup"), _ASK, _reply(), _ASK, _reply(), _ASK], False, id="three-back"),
    pytest.param([_reply("lookup"), _ASK, _reply(), _ASK, _reply(), _ASK, _reply(), _ASK], True, id="four-back"),
    pytest.param([_ASK, _reply(), _ASK, _reply(), _ASK], True, id="no-recent-lookup"),
    pytest.param([_ASK, _reply("write"), _ASK], True, id="write-only"),
    pytest.param([_ASK, _reply("failed"), _ASK], False, id="failed-lookup"),
    pytest.param([_ASK, _reply("web"), _ASK], False, id="elevated-read"),
    pytest.param([_ASK, _reply("lookup", author="a2"), _reply(), _ASK], True, id="other-agent"),
    pytest.param([_reply("lookup", where=_ELSEWHERE), _ASK, _reply(), _ASK], True, id="other-thread"),
    pytest.param([_ASK, _reply("lookup", role="system"), _ASK], True, id="system-row"),
    pytest.param([_ASK, _reply("missing"), _ASK], True, id="missing-blob"),
    pytest.param([_ASK, _reply("garbage"), _ASK], True, id="undecodable-blob"),
    pytest.param([_ASK, _reply("not-a-hash"), _ASK], True, id="ref-not-a-hash"),
    pytest.param([_ASK, _reply()] * 8 + [_ASK, _reply("lookup"), _ASK], False, id="long-thread"),
]


@pytest.mark.parametrize(("rows", "appended"), _ROWS)
def test_the_sentence_follows_the_agents_recent_replies(rows, appended, tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    ctx, _threads, _blobs = _turn(tmp_path, rows)

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == (_EZRI + LOOKUP_DISCLOSURE if appended else _EZRI)
    assert any("AD-1358: lookup-claim check" in m and "The lookup returned" in m for m in _messages(caplog))


@pytest.mark.parametrize(("reply", "calls"), [
    pytest.param("Good morning, Captain.", (), id="no-claim"),
    pytest.param(_EZRI, (("oracle_query", True),), id="this-turn-ran-a-lookup"),
])
def test_a_turn_with_no_claim_to_disclose_reads_nothing(reply, calls, tmp_path) -> None:
    ctx, threads, blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK], reply=reply, calls=calls)

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == reply
    assert threads.calls == [] and blobs.reads == []


def test_reads_are_bounded(tmp_path) -> None:
    ctx, threads, blobs = _turn(tmp_path, [_ASK, _reply("write")] * 5 + [_ASK])

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + LOOKUP_DISCLOSURE
    assert threads.calls == [(ctx.chat_thread_id, {"limit": 12, "newest": True})]
    assert 1 <= len(blobs.reads) <= 3


def test_a_failing_thread_store_keeps_todays_sentence(tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING)
    ctx, _threads, _blobs = _turn(tmp_path, [_ASK])
    ctx.runtime.chat_thread_store = _BrokenThreads()

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + LOOKUP_DISCLOSURE
    assert ctx.write_disclosure_suffix == LOOKUP_DISCLOSURE
    messages = _messages(caplog)
    assert any(m.startswith("BF-1013:") for m in messages)
    assert not any("write-claim guard raised" in m for m in messages)


def test_the_lookup_tools_are_the_effect_tables_reads() -> None:
    from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS  # here, so the file collects on the unfixed code

    assert LOOKUP_TOOL_IDS == ROUTINE_TOOL_IDS | ELEVATED_TOOL_IDS
    assert {"oracle_query", "web_search"} <= LOOKUP_TOOL_IDS
    assert "ward_room_post" not in LOOKUP_TOOL_IDS


class _StoreCannotBeBuilt(SimpleNamespace):
    """A runtime whose ``attachment_store`` property raises, as the real one can (``runtime.py:2354-2362``)."""

    @property
    def attachment_store(self):
        raise OSError("the attachments directory cannot be created")


def test_an_attachment_store_that_cannot_be_built_keeps_both_sentences(tmp_path, caplog) -> None:
    caplog.set_level(logging.WARNING)
    # A real lookup in the previous reply: the lookup sentence survives only because the store read failed.
    ctx, _threads, _blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    ctx.runtime = _StoreCannotBeBuilt(**{k: v for k, v in vars(ctx.runtime).items() if k != "attachment_store"})
    ctx.write_ledger = WriteLedger().consulted_with(WRITE_CHANNEL_NOTEBOOK, wrote=False)
    both = disclosure_for(ClaimVerdict.MARKER_WROTE_NOTHING) + LOOKUP_DISCLOSURE
    assert disclosure_for(ClaimVerdict.MARKER_WROTE_NOTHING), "premise: the AD-1285 write sentence applies"

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI + both
    assert ctx.write_disclosure_suffix == both
    messages = _messages(caplog)
    assert any(m.startswith("BF-1013:") for m in messages)
    assert not any("write-claim guard raised" in m for m in messages)


def test_the_history_read_runs_off_the_event_loop_thread(tmp_path) -> None:
    ctx, threads, _blobs = _turn(tmp_path, [_ASK, _reply("lookup"), _ASK])
    loop_thread = threading.get_ident()

    asyncio.run(DmReplyPipeline(ctx).step_4m_write_claim_guard())

    assert ctx.response_text == _EZRI, "premise: the read ran and found the earlier lookup"
    assert len(threads.threads) == 1 and threads.threads[0] != loop_thread
