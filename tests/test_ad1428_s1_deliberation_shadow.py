"""AD-1428 S1 (#2076): the deliberation shadow measures each group chat fan-out and changes nothing.

Where a step crosses a store or a service, the real one is used: a real ``ChatThreadStore`` and ``IntentBus`` behind
the real ``group_chat_fanout`` (the harness of tests/test_ad958_conversation_trust.py:180-251, copied and given a
per-call answer list), a real ``TrustNetwork``, and a real ``DeliberationShadowStore`` under tmp_path.
"""

from __future__ import annotations

import ast
import asyncio
import logging
import os
import stat
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.chat_facilitator import ChatFacilitator
from probos.cognitive.conversation_trust import extract_conversation_trust_outcomes
from probos.cognitive.deliberation_metrics import MAX_SPREAD_PARTICIPANTS, measure_deliberation, reply_spread
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    SCHEMA_VERSION,
    DeliberationShadowRow,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_rule import Judgement, Reason, RetractionRule, SourceKind, SourceVerdict
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_NOW = 1_000_000.0
_CONV = "we should ship the release this sprint"  # seven distinct words
_NEAR_A = _CONV + " alpha"  # Jaccard 7/8 with _CONV, 7/9 with _NEAR_B
_NEAR_B = _CONV + " bravo"
_APART = ["alpha bravo charlie delta", "echo foxtrot golf hotel", "india juliet kilo lima", "mike november oscar papa"]
_CASCADE = [_NEAR_A, _NEAR_B, _CONV, _CONV]  # round 0: two near replies; round 1: two agreeing ones
_FINAL_SPREAD = 1 - (7 / 9 + 4 * 7 / 8 + 1) / 6  # the four replies of _CASCADE, one per participant


def _r(agent_id: str, text: str) -> dict[str, str]:
    return {"agent_id": agent_id, "callsign": "", "text": text}


# --- the measure ---------------------------------------------------------------------------------------------------


def test_spread_is_one_minus_the_mean_pairwise_jaccard_and_none_below_two_replies() -> None:  # C1
    assert reply_spread([]) is None and reply_spread([_CONV]) is None
    assert reply_spread([_CONV, _CONV]) == 0.0
    assert reply_spread(_APART[:2]) == 1.0
    assert reply_spread([_NEAR_A, _NEAR_B, _CONV]) == pytest.approx(1 - (7 / 9 + 7 / 8 + 7 / 8) / 3)


def test_one_reply_and_no_reply_give_counts_and_nothing_else() -> None:  # C2
    one = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    assert (one.reply_count, one.participant_count, one.round_count) == (1, 1, 1)
    assert (one.round0_spread, one.final_spread, one.first_converged_round, one.converged_final, one.dissent_count) == (
        None, None, None, False, None,
    )
    none = measure_deliberation([], [0], facilitator=ChatFacilitator(), convergence_window=12)
    assert (none.reply_count, none.participant_count, none.round_count, none.converged_final) == (0, 0, 1, False)


def test_a_chat_that_never_converges_has_no_first_round_and_no_dissent() -> None:  # C3
    replies = [_r(f"a{i}", text) for i, text in enumerate(_APART)]
    m = measure_deliberation(replies, [2, 4], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.round0_spread, m.final_spread) == (1.0, 1.0)
    assert (m.first_converged_round, m.converged_final, m.dissent_count) == (None, False, None)


@pytest.mark.parametrize(
    "texts",
    [[_CONV] * 4, _APART, _CASCADE, _APART * 2 + [_CONV] * 12, [_CONV] * 12 + _APART * 2],
    ids=["agree", "apart", "cascade", "window-reads-the-last-12", "window-drops-the-first-12"],
)
def test_the_final_reading_is_the_reading_ad958_makes_of_the_same_replies(texts: list[str]) -> None:  # C4
    replies = [_r(f"a{i % 4}", text) for i, text in enumerate(texts)]
    facilitator = ChatFacilitator()
    m = measure_deliberation(replies, [len(replies)], facilitator=facilitator, convergence_window=12)
    credited = extract_conversation_trust_outcomes(
        replies, facilitator=facilitator, intent_type="t", positive_weight=0.05, max_outcomes=4, convergence_window=12,
    )
    assert m.converged_final is bool(credited)


def test_the_first_converged_round_counts_from_zero_and_dissent_counts_latest_replies_outside() -> None:  # C5
    agreeing = [_r("a", _NEAR_A), _r("b", _NEAR_B), _r("c", _CONV), _r("d", _CONV), _r("f", _CONV), _r("g", _CONV)]
    replies = agreeing[:4] + [_r("e", _APART[0])] + agreeing[4:]
    m = measure_deliberation(replies, [2, 4, 7], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.round0_spread, m.first_converged_round, m.converged_final) == (pytest.approx(2 / 9), 1, True)
    assert (m.participant_count, m.dissent_count, m.convergence_threshold) == (7, 1, 0.6)
    later = measure_deliberation(replies + [_r("e", _CONV)], [2, 4, 7, 8], facilitator=ChatFacilitator(), convergence_window=12)
    assert (later.converged_final, later.dissent_count) == (True, 0)  # e's latest reply now agrees
    strict = ChatFacilitator(convergence_similarity_threshold=0.9)
    assert strict.convergence_threshold == 0.9
    assert measure_deliberation(replies, [2, 4, 7], facilitator=strict, convergence_window=12).dissent_count is None


def test_a_repeated_speaker_counts_once_by_its_last_reply_in_both_spreads() -> None:  # C20
    # Two replies from one speaker and one from another, all in round 0 (a duplicate roster dispatches an agent twice).
    unchanged = [_r("a", _APART[0]), _r("a", _APART[0]), _r("b", _APART[1])]
    m = measure_deliberation(unchanged, [3], facilitator=ChatFacilitator(), convergence_window=12)
    assert (m.participant_count, m.round0_spread, m.final_spread) == (2, 1.0, 1.0)  # one pair sharing no word
    moved = [_r("a", _NEAR_A), _r("b", _CONV), _r("a", _CONV)]
    m = measure_deliberation(moved, [3], facilitator=ChatFacilitator(), convergence_window=12)
    # a's last reply is b's text, so both spreads are 0.0; every reply would give 1 - (7/8 + 7/8 + 1) / 3, and a's
    # first reply 1 - 7/8.
    assert (m.round0_spread, m.final_spread) == (0.0, 0.0)


def test_the_measure_module_imports_no_llm_and_no_io() -> None:  # C6
    tree = ast.parse((_COGNITIVE / "deliberation_metrics.py").read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert imported == {
        "__future__", "collections.abc", "dataclasses", "typing",
        "probos.cognitive.similarity", "probos.cognitive.chat_facilitator",
    }


# --- the store -----------------------------------------------------------------------------------------------------


class _BlockedConnection:
    """A connection whose INSERT never returns, as a SQLite call that waits; it records each statement it is given
    and whether it was released."""

    def __init__(self) -> None:
        self.statements: list[str] = []
        self.released = False

    async def execute(self, sql: str, params: Any = ()) -> None:
        self.statements.append(sql)
        if sql.startswith("INSERT"):
            await asyncio.Event().wait()

    async def close(self) -> None:
        self.released = True


class _Factory:
    """A ConnectionFactory over the default one: ``mode`` "refuse" raises at connect, "block" hands out
    ``self.blocked``."""

    def __init__(self) -> None:
        self.mode = "ok"
        self.blocked: Any = _BlockedConnection()

    async def connect(self, db_path: str) -> Any:
        if self.mode == "refuse":
            raise OSError("the data directory is not writable")
        if self.mode == "block":
            return self.blocked
        return await default_factory.connect(db_path)


async def _store(root: Path, *, factory: Any = default_factory, wall: Callable[[], float] = lambda: _NOW,
                 retention_days: int = 90) -> DeliberationShadowStore:
    store = DeliberationShadowStore(
        db_path=str(root / DELIBERATION_SHADOW_DB), retention_days=retention_days, connection_factory=factory,
        wall_fn=wall,
    )
    assert await store.start()
    return store


async def test_a_record_writes_its_measure_and_an_append_prunes_rows_past_retention(tmp_path: Path) -> None:  # C7
    clock = {"now": _NOW}
    store = await _store(tmp_path, wall=lambda: clock["now"], retention_days=1)
    replies = [_r(f"a{i}", text) for i, text in enumerate(_CASCADE)]
    assert await store.record(None, thread_id="t-1", replies=replies, round_ends=[2, 4], convergence_window=12)
    (first,) = await store.read()
    assert (first.recorded_wall, first.thread_id) == (_NOW, "t-1")
    assert first.measure == measure_deliberation(replies, [2, 4], facilitator=ChatFacilitator(), convergence_window=12)
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record(None, thread_id="t-2", replies=replies[:1], round_ends=[1], convergence_window=12)
    assert [row.thread_id for row in await store.read()] == ["t-2"]  # t-1 is older than one day at the second write


async def test_start_refuses_another_schema_version_and_a_file_it_did_not_create(tmp_path: Path) -> None:  # C8
    for name, script in (("newer", f"PRAGMA user_version = {SCHEMA_VERSION + 1};"), ("foreign", "CREATE TABLE unrelated (x INTEGER);")):
        root = tmp_path / name
        root.mkdir()
        db = await default_factory.connect(str(root / DELIBERATION_SHADOW_DB))
        await db.executescript(script)
        await db.close()
        store = DeliberationShadowStore(db_path=str(root / DELIBERATION_SHADOW_DB), retention_days=90)
        assert await store.start() is False and store.ready is False, name
        assert await store.record(None, thread_id="t", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12) is False


async def test_an_unwritable_store_records_nothing_and_raises_nothing(tmp_path: Path, caplog: Any) -> None:  # C9
    factory = _Factory()
    factory.mode = "refuse"
    refused = DeliberationShadowStore(db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory)
    assert await refused.start() is False
    factory.mode = "ok"
    store = await _store(tmp_path, factory=factory)
    factory.mode = "refuse"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12) is False
    assert "AD-1428" in caplog.text
    factory.mode = "ok"
    assert await store.read() == []


# The deadline the store tests patch in: far above one worker-thread hop (the measure runs before the write), so each
# verdict below is an outcome, never a duration.
_DEADLINE = 0.5


async def test_a_write_that_outlasts_the_deadline_returns_false_and_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:  # C10
    factory = _Factory()
    store = await _store(tmp_path, factory=factory)
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        written = await asyncio.wait_for(
            store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12), 10,
        )  # the outer wait_for is a guard against a hang only
    assert written is False and "AD-1428" in caplog.text  # only the deadline can end the blocked INSERT
    pragma = f"PRAGMA busy_timeout = {shadow_module.BUSY_TIMEOUT_MS}"
    assert factory.blocked.statements == [pragma, shadow_module._INSERT]
    assert factory.blocked.released is True  # the cancelled append reached its release
    factory.mode = "ok"
    assert await store.read() == []
    db = await shadow_module._open(default_factory, str(tmp_path / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute("PRAGMA busy_timeout")
        assert (await cursor.fetchone())[0] == shadow_module.BUSY_TIMEOUT_MS  # the setting takes on a real file
    finally:
        await db.close()


async def test_start_refuses_a_version_one_file_it_cannot_write(tmp_path: Path) -> None:  # C19
    first = await _store(tmp_path)
    assert await first.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12)
    path = tmp_path / DELIBERATION_SHADOW_DB
    path.chmod(stat.S_IREAD)
    try:
        if os.access(path, os.W_OK):
            pytest.skip("this user can write a read-only file")
        again = DeliberationShadowStore(db_path=str(path), retention_days=90)
        assert await again.start() is False and again.ready is False
    finally:
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
    assert [row.thread_id for row in await first.read()] == ["t-1"]  # the refused start changed nothing


def _long_chat() -> tuple[list[dict[str, str]], list[int]]:
    """65 replies from 44 participants in three rounds. Round 0: p0 to p43, no two sharing a word. Round 1: p0 to p8
    say _CONV; its window (the last three round-0 replies and those nine) reads 36 of 66 pairs as alike, below 0.6.
    Round 2: p9 to p20 say _CONV, so the last 12 replies converge."""
    round0 = [_r(f"p{i}", f"w{i}a w{i}b w{i}c") for i in range(44)]
    round1 = [_r(f"p{i}", _CONV) for i in range(9)]
    round2 = [_r(f"p{i}", _CONV) for i in range(9, 21)]
    return round0 + round1 + round2, [44, 53, 65]


async def test_a_fanout_above_the_participant_bound_writes_its_row_with_the_spreads_omitted(tmp_path: Path) -> None:  # C21
    replies, ends = _long_chat()
    assert MAX_SPREAD_PARTICIPANTS < 44  # premise: the default bound omits this chat's spreads
    store = await _store(tmp_path)
    assert await store.record(None, thread_id="long", replies=replies, round_ends=ends, convergence_window=12)
    (row,) = await store.read()
    m = row.measure
    assert (m.reply_count, m.participant_count, m.round_count) == (65, 44, 3)
    assert (m.first_converged_round, m.converged_final) == (2, True)  # the readings stand
    assert (m.round0_spread, m.final_spread, m.dissent_count, m.spreads_measured) == (None, None, None, False)
    # At the bound the same chat is measured in full; one below it, it is not.
    at = measure_deliberation(replies, ends, facilitator=ChatFacilitator(), convergence_window=12, max_participants=44)
    assert (at.spreads_measured, at.round0_spread, at.dissent_count) == (True, 1.0, 44)
    assert at.final_spread == pytest.approx(1 - 210 / 946)  # 21 latest replies alike: 210 of 946 pairs
    below = measure_deliberation(replies, ends, facilitator=ChatFacilitator(), convergence_window=12, max_participants=43)
    assert (below.spreads_measured, below.final_spread) == (False, None)


async def test_a_slow_measure_leaves_the_loop_free_and_is_abandoned_at_the_deadline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # C23
    store = await _store(tmp_path)
    entered, loop_ran, finish, left = (threading.Event() for _ in range(4))
    seen: dict[str, object] = {}
    reply = _r("a", _CONV)

    def _slow(*args: Any, **kwargs: Any) -> None:
        entered.set()
        seen["loop_ran"] = loop_ran.wait(5)  # a guard against a hang only
        finish.wait(5)  # a guard against a hang only
        seen["text"] = args[0][0]["text"]  # read after the caller's change below
        left.set()

    monkeypatch.setattr(shadow_module, "measure_deliberation", _slow)
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    task = asyncio.create_task(
        store.record(None, thread_id="t-1", replies=[reply], round_ends=[1], convergence_window=12),
    )
    try:
        assert await asyncio.to_thread(entered.wait, 5)  # the measure is inside its worker thread
        loop_ran.set()  # runs on the event loop while the measure waits for it
        assert await task is False  # only the deadline can end record() while the measure waits on `finish`
        assert not left.is_set()  # record() returned with the measure still inside: abandoned
        reply["text"] = "changed after record returned"  # the caller's change, before the worker reads
    finally:
        finish.set()
        await asyncio.to_thread(left.wait, 5)
    # On the loop, the measure would have waited for itself; the worker read its own copy of the reply.
    assert seen == {"loop_ran": True, "text": _CONV}
    assert await store.read() == []


class _QueuedConnection:
    """A connection modelled on aiosqlite's one thread per connection: its INSERT runs until ``finish`` is set, and its
    release, queued behind that statement, waits for it too. The await of the INSERT can be cancelled; the statement
    cannot."""

    def __init__(self) -> None:
        self.releasing = asyncio.Event()
        self.finish = asyncio.Event()
        self.released = False

    async def execute(self, sql: str, params: Any = ()) -> None:
        if sql.startswith("INSERT"):
            await self.finish.wait()

    async def close(self) -> None:
        self.releasing.set()
        await self.finish.wait()
        self.released = True


async def test_a_deadline_during_a_running_statement_returns_only_after_the_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # C24
    factory = _Factory()
    store = await _store(tmp_path, factory=factory)
    queued = _QueuedConnection()
    factory.blocked = queued
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", _DEADLINE)
    task = asyncio.create_task(
        store.record(None, thread_id="t-1", replies=[_r("a", _CONV)], round_ends=[1], convergence_window=12),
    )
    try:
        await asyncio.wait_for(queued.releasing.wait(), 10)  # a guard against a hang only
        assert not task.done()  # the deadline cancelled the INSERT's await; the release waits behind the statement
    finally:
        queued.finish.set()  # on every path, so a failed guard or assertion leaves no release waiting in teardown
    assert await task is False and queued.released is True


class _Watched:
    """A real connection that reports to its factory, a handshake with no clock. The second one's INSERT waits for the
    first one's INSERT to return; the first one's commit, when the second connection opened before it, waits for the
    second one's INSERT to return. Without the writer lock the second INSERT therefore meets the first one's open
    write; with it, the second connection opens after the first is released and neither wait holds."""

    def __init__(self, real: Any, factory: _PairFactory, index: int) -> None:
        self._real, self._factory, self._index = real, factory, index

    async def execute(self, sql: str, params: Any = ()) -> Any:
        insert = sql.startswith("INSERT")
        if insert and self._index == 1:
            await self._factory.inserted[0].wait()
        try:
            return await self._real.execute(sql, params)
        finally:
            if insert and self._index < 2:
                self._factory.inserted[self._index].set()

    async def commit(self) -> None:
        if self._index == 0 and self._factory.second_connecting:
            await self._factory.inserted[1].wait()
        await self._real.commit()

    async def close(self) -> None:
        await self._real.close()


class _PairFactory:
    """Real connections; once ``armed``, each is handed out as a ``_Watched`` numbered from 0."""

    def __init__(self) -> None:
        self.armed = False
        self.opened = 0
        self.second_connecting = False
        self.inserted = (asyncio.Event(), asyncio.Event())  # the INSERT of connection 0, of connection 1, returned

    async def connect(self, db_path: str) -> Any:
        if not self.armed:
            return await default_factory.connect(db_path)
        index = self.opened
        self.opened += 1
        self.second_connecting = self.second_connecting or index == 1
        return _Watched(await default_factory.connect(db_path), self, index)


async def test_two_appends_started_together_both_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C25
    factory = _PairFactory()
    store = await _store(tmp_path, factory=factory)
    factory.armed = True
    monkeypatch.setattr(shadow_module, "BUSY_TIMEOUT_MS", 0)  # a second writer on the file fails at once
    measure = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    first = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-1", measure)))
    second = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-2", measure)))
    assert await asyncio.wait_for(asyncio.gather(first, second), 10) == [True, True]  # the wait_for is a hang guard
    assert [row.thread_id for row in await store.read()] == ["t-1", "t-2"]


async def test_off_builds_nothing_and_creates_no_file(tmp_path: Path) -> None:  # C11
    assert await build_deliberation_shadow(GroupChatConfig(), data_dir=tmp_path) is None
    assert list(tmp_path.iterdir()) == []
    armed = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    assert isinstance(armed, DeliberationShadowStore) and armed.ready
    assert (tmp_path / DELIBERATION_SHADOW_DB).exists()


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_builds_the_runtime_store_only_when_armed(tmp_path: Path, armed: bool) -> None:  # C12
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(group_chat=GroupChatConfig(deliberation_metrics_enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.deliberation_shadow, DeliberationShadowStore) is armed
        assert (tmp_path / "data" / DELIBERATION_SHADOW_DB).exists() is armed
    finally:
        await rt.stop()


# --- the real fan-out (the seam) -----------------------------------------------------------------------------------

_CREW_TYPES = ["scout", "diagnostician", "architect", "operations_officer"]


class _FakeAgent:
    def __init__(self, agent_type: str) -> None:
        self.agent_type = agent_type


class _FakeRegistry:
    def __init__(self, agents: dict[str, _FakeAgent]) -> None:
        self._a = agents

    def get(self, agent_id: str) -> _FakeAgent | None:
        return self._a.get(agent_id)


class _FakeCallsigns:
    def __init__(self, mapping: dict[str, str]) -> None:
        self._m = mapping

    def get_callsign(self, agent_type: str) -> str:
        return self._m.get(agent_type, "")


def _seq_clock() -> Callable[[], float]:
    n = {"t": 0}

    def _c() -> float:
        n["t"] += 1
        return float(n["t"])

    return _c


def _cascade_gc(**extra: Any) -> GroupChatConfig:
    """Two speakers per round and up to two cascade rounds: round 0 gives two replies, round 1 the other two, and
    the AD-915 gate stops round 2 once the four persisted replies converge."""
    return GroupChatConfig(agent_reactivity_enabled=True, max_agent_rounds=2, max_speakers_per_turn=2, **extra)


def _env(
    root: Path, *, gc: GroupChatConfig, shadow: Any,
    on_call: Callable[[int], Awaitable[None]] | None = None,
) -> tuple[ChatThreadStore, SimpleNamespace, TrustNetwork, list[str]]:
    """Four crew agents; the n-th direct_message across all of them is answered with _CASCADE[n] (the last repeats).
    ``on_call(n)`` is awaited before the n-th answer."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    agents = {f"{t}_{i}": _FakeAgent(t) for i, t in enumerate(_CREW_TYPES)}
    tn = TrustNetwork()
    runtime = SimpleNamespace(
        chat_thread_store=store,
        intent_bus=bus,
        registry=_FakeRegistry(agents),
        ontology=None,
        callsign_registry=_FakeCallsigns({t: t.title() for t in _CREW_TYPES}),
        project_store=None,
        trust_network=tn,
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=shadow,
    )
    calls = {"n": 0}

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            n = calls["n"]
            calls["n"] += 1
            if on_call is not None:
                await on_call(n)
            text = _CASCADE[min(n, len(_CASCADE) - 1)]
            return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=text)

        return _h

    for aid in agents:
        bus.subscribe(aid, _handler(aid), intent_names=["direct_message"])
    return store, runtime, tn, list(agents)


async def _run(store: ChatThreadStore, runtime: SimpleNamespace, ids: list[str], *, task_id: str | None = None) -> tuple[Any, list[dict[str, Any]]]:
    thread = store.create_thread(title="release planning", participants=ids, task_id=task_id)
    cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
    replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
    return thread, replies


async def test_armed_a_real_cascade_writes_one_row_and_moves_no_trust(tmp_path: Path) -> None:  # C13
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    thread, replies = await _run(store, runtime, ids)
    assert sorted(r["text"] for r in replies) == sorted(_CASCADE)  # premise: four replies
    (row,) = await shadow.read()
    m = row.measure
    assert row.thread_id == thread.id
    assert (m.reply_count, m.participant_count, m.round_count) == (4, 4, 2)
    assert (m.round0_spread, m.final_spread) == (pytest.approx(2 / 9), pytest.approx(_FINAL_SPREAD))
    assert (m.first_converged_round, m.converged_final, m.dissent_count) == (1, True, 0)
    assert (m.convergence_threshold, m.convergence_window) == (0.6, 12)
    assert tn.get_recent_events() == []  # AD-958 is off by default here, and the shadow writes no trust


async def test_off_the_same_fanout_emits_what_armed_emits_and_creates_no_file(tmp_path: Path) -> None:  # C14
    seen: dict[str, Any] = {}
    for label in ("armed", "off"):
        root = tmp_path / label
        root.mkdir()
        gc = _cascade_gc(deliberation_metrics_enabled=(label == "armed"), conversation_trust_enabled=True)
        shadow = await build_deliberation_shadow(gc, data_dir=root)
        assert (shadow is None) is (label == "off")
        store, runtime, tn, ids = _env(root, gc=gc, shadow=shadow)
        thread, replies = await _run(store, runtime, ids)
        seen[label] = (
            [(r["agent_id"], r["callsign"], r["text"]) for r in replies],
            [(m.author_id, m.role, m.body) for m in store.list_messages(thread.id, limit=1000)],
            [(e.agent_id, e.success, e.weight, e.intent_type, e.verifier_id) for e in tn.get_recent_events()],
        )
    assert seen["off"] == seen["armed"]
    assert seen["armed"][2]  # premise: AD-958's credit ran in both, so its output is compared too
    assert not (tmp_path / "off" / DELIBERATION_SHADOW_DB).exists()
    assert (tmp_path / "armed" / DELIBERATION_SHADOW_DB).exists()


async def test_a_captain_message_during_the_cascade_is_not_measured(tmp_path: Path) -> None:  # C15
    holder: dict[str, Any] = {}

    async def _captain_speaks(n: int) -> None:
        if n == 2:  # the first answer of round 1
            holder["store"].append_message(holder["thread_id"], author_id="captain", role="captain", body="hold on, new figures")

    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow, on_call=_captain_speaks)
    thread = store.create_thread(title="release planning", participants=ids)
    holder.update(store=store, thread_id=thread.id)
    cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
    replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
    assert any(m.body == "hold on, new figures" for m in store.list_messages(thread.id, limit=1000))  # premise
    (row,) = await shadow.read()
    assert (row.measure.reply_count, row.measure.round_count) == (len(replies), 2)
    assert row.measure.round0_spread == pytest.approx(2 / 9)


async def test_a_failed_cascade_round_records_the_rounds_before_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C16
    real = thread_fanout._fan_one_round
    seen = {"n": 0}

    async def _second_round_fails(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        seen["n"] += 1
        if seen["n"] == 2:
            raise RuntimeError("the round was lost")
        return await real(*args, **kwargs)

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _second_round_fails)
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    _thread, replies = await _run(store, runtime, ids)
    assert len(replies) == 2  # premise: round 0 only
    (row,) = await shadow.read()
    assert (row.measure.reply_count, row.measure.round_count, row.measure.first_converged_round) == (2, 1, None)


async def test_a_cancelled_fanout_records_nothing_and_the_cancel_propagates(tmp_path: Path) -> None:  # C17
    entered = asyncio.Event()

    async def _round_one_waits(n: int) -> None:
        if n >= 2:
            entered.set()
            await asyncio.Event().wait()

    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow, on_call=_round_one_waits)
    task = asyncio.create_task(_run(store, runtime, ids))
    await asyncio.wait_for(entered.wait(), 10)  # a guard against a hang only
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await shadow.read() == []


class _WaitingShadow:
    """Stands in for the store: ``record`` signals it was reached, then waits until cancelled."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()

    async def record(self, *args: Any, **kwargs: Any) -> bool:
        self.entered.set()
        await asyncio.Event().wait()
        return True


async def test_a_cancel_at_the_shadow_await_propagates_after_ad958_has_run(tmp_path: Path) -> None:  # C22
    shadow = _WaitingShadow()
    gc = _cascade_gc(deliberation_metrics_enabled=True, conversation_trust_enabled=True)
    store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    task = asyncio.create_task(_run(store, runtime, ids))
    await asyncio.wait_for(shadow.entered.wait(), 10)  # a guard against a hang only
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert tn.get_recent_events()  # AD-958's credit ran before the shadow's await, and it stands


async def test_a_task_room_is_not_measured(tmp_path: Path) -> None:  # C18
    gc = _cascade_gc(deliberation_metrics_enabled=True)
    shadow = await build_deliberation_shadow(gc, data_dir=tmp_path)
    store, runtime, _tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert replies  # premise: the room answered
    assert await shadow.read() == []


async def test_armed_a_real_cascade_also_stores_the_retraction_reading_and_moves_no_trust(tmp_path: Path) -> None:  # S3b-T11
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        rule = RetractionRule(
            mode="shadow", captain_counts=False, episodic_memory=None, records_store=None, reader=None, event_log=log,
        )
        none_counted = Judgement((SourceVerdict("hearsay", SourceKind.UNCLASSIFIED, Reason.UNCLASSIFIED),))
        assert await rule.record(agent_id="a", conflict_id="c1", kept="other", outcome="settled", judgement=none_counted)
        gc = _cascade_gc(deliberation_metrics_enabled=True)
        shadow = await build_deliberation_shadow(gc, data_dir=tmp_path, event_log=log, retraction_rule="shadow")
        store, runtime, tn, ids = _env(tmp_path, gc=gc, shadow=shadow)
        thread, replies = await _run(store, runtime, ids)
        assert sorted(r["text"] for r in replies) == sorted(_CASCADE)  # premise: four replies
        assert [row.thread_id for row in await shadow.read()] == [thread.id]
        db = await shadow_module._open(default_factory, str(tmp_path / DELIBERATION_SHADOW_DB))
        try:
            cursor = await db.execute(
                "SELECT thread_id, state, retracted, retracted_without_source FROM retraction_shadow_event"
            )
            assert [tuple(row) for row in await cursor.fetchall()] == [(thread.id, "measured", 1, 1)]
        finally:
            await shadow_module._release(db)
        assert tn.get_recent_events() == []  # AD-958 is off here, so a trust event would be the reading's
    finally:
        await log.stop()


async def test_an_append_and_a_retraction_reading_started_together_both_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # S3b-T15
    factory = _PairFactory()
    store = await _store(tmp_path, factory=factory)
    factory.armed = True
    monkeypatch.setattr(shadow_module, "BUSY_TIMEOUT_MS", 0)  # a second writer on the file fails at once
    measure = measure_deliberation([_r("a", _CONV)], [1], facilitator=ChatFacilitator(), convergence_window=12)
    first = asyncio.create_task(store.append(DeliberationShadowRow(_NOW, "t-1", measure)))
    second = asyncio.create_task(store.record_retractions(thread_id="t-2"))
    assert await asyncio.wait_for(asyncio.gather(first, second), 10) == [True, True]  # the wait_for is a hang guard
    assert factory.opened == 2  # premise: each write opened its own connection
