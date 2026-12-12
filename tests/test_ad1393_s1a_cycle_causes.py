"""AD-1393 S1a (#1973): each cognitive cycle records why it ran, under the id its journal rows carry."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone, tzinfo
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cycle_cause import CAUSE_CALL, CAUSES, MAX_ID_CHARS, classify_cause, cycle_outcome, record_cycle_cause
from probos.cognitive.journal import CognitiveJournal
from probos.cycle_trace import CycleIdRegistry, current_cycle_id
from probos.types import IntentMessage, IntentResult
from tests.test_bf239_ward_room_engagement_tracking import _make_agent

_AGENT = "agent-test-1"  # _make_agent's id
_CREATED = datetime(2026, 12, 9, 8, 0, 0, tzinfo=timezone.utc)


def _intent(name: str, **params: Any) -> IntentMessage:
    return IntentMessage(intent=name, params=params, target_agent_id=_AGENT)


def _wr(**params: Any) -> IntentMessage:
    return _intent(
        "ward_room_notification", thread_id="thread-ad1393", author_id="agent-other",
        event_type="ward_room_post_created", **params,
    )


def _rows(path: str) -> list[dict[str, Any]]:
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute("SELECT * FROM cycle_causes ORDER BY started_at, cycle_id")]


@pytest.fixture
async def journal(tmp_path: Path) -> Any:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    yield store
    await store.stop()


class _Slots:
    """A concurrency manager that admits every intent: handle_intent's first lifecycle call site."""

    @contextlib.asynccontextmanager
    async def slot(self, intent: str, priority: Any) -> Any:
        yield


def _agent(journal_like: Any, *, slots: bool = False) -> Any:
    agent = _make_agent()
    agent._runtime = SimpleNamespace(cognitive_journal=journal_like, cycle_registry=CycleIdRegistry())
    if slots:
        agent._concurrency_manager = _Slots()
    return agent


# -- U: the classifier and the outcome ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_wr(is_captain=True, was_mentioned=False, is_dm_channel=False), ("priority", "captain")),
        (_wr(is_captain=True, was_mentioned=True), ("priority", "captain")),
        (_wr(is_captain=False, was_mentioned=True), ("priority", "mention")),
        (_wr(was_mentioned=True, is_dm_channel=True), ("priority", "mention")),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=True), ("priority", "crew_dm")),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=False), ("reaction", "")),
        (_intent("proactive_think", duty={"duty_id": "scan-7", "description": "scan"}), ("duty", "")),
        (_intent("proactive_think", duty=None), ("free", "")),
        (_intent("proactive_think", duty={}), ("free", "")),
        (_intent("move_required", game_id="g1", thread_id="thread-game"), ("free", "game")),
        (_intent("direct_message", text="status?"), ("priority", "dm")),
        (_intent("compound_step_replay"), ("other", "")),
    ],
    ids=[
        "captain", "captain-over-mention", "mention", "mention-over-crew-dm", "crew-dm", "reaction",
        "duty", "free", "empty-duty-is-free", "game", "dm", "other",
    ],
)
def test_each_intent_is_classified_by_its_cause(intent: IntentMessage, expected: tuple[str, str]) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind) == expected
    assert cause.intent == intent.intent and cause.intent_id == intent.id
    assert cause.cause in CAUSES and cause.cause != CAUSE_CALL  # call is reserved for AD-1390


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_wr(is_captain="yes"), ("reaction", "")),
        (_wr(was_mentioned=1), ("reaction", "")),
        (_wr(is_dm_channel=MagicMock()), ("reaction", "")),
        (IntentMessage(intent="ward_room_notification", params=["not", "a", "dict"]), ("reaction", "")),  # type: ignore[arg-type]
        (_intent("proactive_think", duty="scan-7"), ("free", "")),
        (MagicMock(), ("other", "")),
    ],
    ids=["truthy-str", "truthy-int", "mock-flag", "params-not-a-dict", "duty-not-a-dict", "mock-intent"],
)
def test_only_exact_values_make_a_priority_or_a_duty(intent: Any, expected: tuple[str, str]) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind) == expected
    assert cause.trigger_post_id == "" and cause.duty_id == ""


def test_the_cause_carries_the_trigger_ids_and_the_intent_time() -> None:
    wr = IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "thread-ad1393", "author_id": "agent-other", "trigger_post_id": "p" * 300},
        created_at=_CREATED,
    )
    cause = classify_cause(wr)
    assert (cause.trigger_thread_id, cause.trigger_author_id) == ("thread-ad1393", "agent-other")
    assert cause.trigger_post_id == "p" * MAX_ID_CHARS
    assert cause.intent_created_at == _CREATED.timestamp()
    duty = classify_cause(_intent("proactive_think", duty={"duty_id": "scan-7"}))
    assert duty.duty_id == "scan-7" and duty.trigger_thread_id == ""
    assert classify_cause(_intent("move_required", thread_id="thread-game")).trigger_thread_id == "thread-game"
    assert classify_cause(SimpleNamespace(intent="direct_message", params={}, id="x", created_at="2026")).intent_created_at == 0.0


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (None, "none"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=False, result="x"), "failed"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=MagicMock(), result="x"), "failed"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result="[NO_RESPONSE]"), "no_response"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result=" [NO_RESPONSE]\n"), "no_response"),
        (IntentResult(intent_id="i", agent_id=_AGENT, success=True, result="The coolant loop is within limits."), "answered"),
    ],
    ids=["none", "failed", "mock-success", "no-response", "no-response-padded", "answered"],
)
def test_the_outcome_names_what_the_cycle_returned(result: Any, expected: str) -> None:
    assert cycle_outcome(result) == expected


class _NoOffset(tzinfo):
    """A zone whose offset cannot be read, so ``timestamp()`` of an exact ``datetime`` in it raises on any host (a naive
    ``datetime.min`` raises OSError on Windows the same way)."""

    def utcoffset(self, dt: datetime | None) -> Any:
        raise ValueError("ad1393: no offset")

    def dst(self, dt: datetime | None) -> Any:
        return None

    def tzname(self, dt: datetime | None) -> Any:
        return None


class _OwnTime(datetime):
    """A ``datetime`` subclass: not counted, so its ``timestamp`` is never read."""

    def timestamp(self) -> float:
        return 1.0


class _Unreadable:
    """An intent whose name's getter raises RuntimeError (not AttributeError): ``classify_cause``'s guard makes it
    ``other``."""

    @property
    def intent(self) -> str:
        raise RuntimeError("ad1393: unreadable")


class _AbsentFields:
    """A Ward Room notice whose params, id and time getters raise AttributeError. They read as absent, as a missing
    field does (``getattr``'s default), so it is a ``reaction`` with time 0.0, not ``other``."""

    intent = "ward_room_notification"

    @property
    def params(self) -> dict[str, Any]:
        raise AttributeError("ad1393: params")

    @property
    def id(self) -> str:
        raise AttributeError("ad1393: id")

    @property
    def created_at(self) -> datetime:
        raise AttributeError("ad1393: created_at")


def _dm_at(created: Any) -> SimpleNamespace:
    return SimpleNamespace(intent="direct_message", params={}, id="x", created_at=created)


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (_dm_at(datetime(2026, 12, 9, tzinfo=_NoOffset())), ("priority", "dm", 0.0)),
        (_dm_at(_OwnTime(2026, 12, 9, tzinfo=timezone.utc)), ("priority", "dm", 0.0)),
        (_dm_at(MagicMock(spec=datetime)), ("priority", "dm", 0.0)),
        (_Unreadable(), ("other", "", 0.0)),
        (_AbsentFields(), ("reaction", "", 0.0)),
    ],
    ids=["offset-raises", "datetime-subclass", "spec-mock-datetime", "unreadable-intent", "attribute-error-reads-as-absent"],
)
def test_the_classifier_raises_no_exception_and_reads_only_an_exact_datetime(
    intent: Any, expected: tuple[str, str, float],
) -> None:
    cause = classify_cause(intent)
    assert (cause.cause, cause.sub_kind, cause.intent_created_at) == expected


# -- J: the journal table ----------------------------------------------------------------------------------------------


async def test_the_journal_keeps_the_first_row_for_a_cycle(journal: CognitiveJournal) -> None:
    first = classify_cause(IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "thread-ad1393", "author_id": "agent-other", "is_captain": True, "trigger_post_id": "post-1"},
        created_at=_CREATED,
    ))
    await journal.record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent", cause=first,
        started_at=10.0, ended_at=12.5, outcome="answered",
    )
    await journal.record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent", cause=classify_cause(_intent("direct_message")),
        started_at=20.0, ended_at=21.0, outcome="error",
    )
    assert _rows(journal.db_path) == [{
        "cycle_id": "aaaaaaaaaaaa", "agent_id": _AGENT, "agent_type": "test_agent", "cause": "priority",
        "sub_kind": "captain", "intent": "ward_room_notification", "intent_id": first.intent_id,
        "trigger_thread_id": "thread-ad1393", "trigger_post_id": "post-1", "trigger_author_id": "agent-other",
        "duty_id": "", "intent_created_at": _CREATED.timestamp(), "started_at": 10.0, "ended_at": 12.5,
        "outcome": "answered",
    }]


async def test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    path = str(tmp_path / "cognitive_journal.db")
    first = CognitiveJournal(db_path=path)
    await first.start()
    await first.record(entry_id="row-1", timestamp=100.0, agent_id=_AGENT, total_tokens=321, correlation_id="bbbbbbbbbbbb")
    await first.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:  # the database as the code before AD-1393 left it
        db.execute("DROP TABLE cycle_causes")
        db.commit()
    second = CognitiveJournal(db_path=path)
    await second.start()
    await second.record_cycle_cause(
        cycle_id="bbbbbbbbbbbb", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("proactive_think", duty=None)), started_at=100.0, ended_at=101.0, outcome="answered",
    )
    await second.stop()
    third = CognitiveJournal(db_path=path)
    await third.start()
    await third.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT id, total_tokens, correlation_id FROM journal").fetchall() == [("row-1", 321, "bbbbbbbbbbbb")]
        assert db.execute("SELECT cycle_id, cause, outcome FROM cycle_causes").fetchall() == [("bbbbbbbbbbbb", "free", "answered")]
        indexes = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'cycle_causes'")}
    assert {"idx_cycle_causes_started_at", "idx_cycle_causes_agent", "idx_cycle_causes_trigger_post"} <= indexes


async def _cause_row(journal: CognitiveJournal, cycle_id: str, started: float) -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("proactive_think", duty=None)), started_at=started, ended_at=started + 1.0,
        outcome="no_response",
    )


async def test_prune_drops_cause_rows_past_the_retention(journal: CognitiveJournal) -> None:
    now = time.time()
    await _cause_row(journal, "cccccccccccc", now - 15 * 86_400)
    await _cause_row(journal, "dddddddddddd", now - 60)
    assert await journal.prune(retention_days=14, max_rows=0) == 1
    assert [row["cycle_id"] for row in _rows(journal.db_path)] == ["dddddddddddd"]


async def test_prune_caps_cause_rows_oldest_first(journal: CognitiveJournal) -> None:
    now = time.time()
    await _cause_row(journal, "eeeeeeeeeeee", now - 60)   # newest, written first
    await _cause_row(journal, "ffffffffffff", now - 600)  # oldest
    await _cause_row(journal, "000000000000", now - 300)
    assert await journal.prune(retention_days=0, max_rows=2) == 1
    assert {row["cycle_id"] for row in _rows(journal.db_path)} == {"eeeeeeeeeeee", "000000000000"}


async def test_a_blank_cycle_id_or_an_unstarted_journal_records_nothing(journal: CognitiveJournal) -> None:
    cause = classify_cause(_intent("direct_message"))
    await record_cycle_cause(
        journal, cycle_id="", agent_id=_AGENT, agent_type="", cause=cause, started_at=1.0, ended_at=2.0, outcome="answered",
    )
    assert _rows(journal.db_path) == []
    await CognitiveJournal(db_path=None).record_cycle_cause(
        cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="", cause=cause, started_at=1.0, ended_at=2.0, outcome="answered",
    )


# -- W: the writer's guard ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "journal_like",
    [None, MagicMock(), MagicMock(spec=CognitiveJournal), AsyncMock(spec=CognitiveJournal)],
    ids=["none", "mock", "spec-mock", "spec-async-mock"],
)
async def test_anything_but_a_real_journal_is_passed_over(journal_like: Any) -> None:
    await record_cycle_cause(
        journal_like, cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("direct_message")), started_at=1.0, ended_at=2.0, outcome="answered",
    )
    if journal_like is not None:
        assert journal_like.record_cycle_cause.call_count == 0


class _FailingJournal(CognitiveJournal):
    async def record_cycle_cause(self, **fields: Any) -> None:  # type: ignore[override]
        raise RuntimeError("ad1393: the journal failed")


async def test_a_journal_that_raises_is_logged_and_passed_over(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="probos.cognitive.cycle_cause")
    await record_cycle_cause(
        _FailingJournal(db_path=None), cycle_id="aaaaaaaaaaaa", agent_id=_AGENT, agent_type="test_agent",
        cause=classify_cause(_intent("direct_message")), started_at=1.0, ended_at=2.0, outcome="answered",
    )
    assert "AD-1393 S1a: the cause of cycle aaaaaaaaaaaa was not recorded" in caplog.text


# -- I: crossing handle_intent, the bound cycle and the journal ------------------------------------------------------------


class _StepClock:
    """``cognitive_agent``'s ``time`` in I1: ``time()`` moves 10 ms at every call; every other name is the real module's.

    The order of a cycle's recorded times is then decided by the order of the calls, never by the host clock's tick
    (about 1 ms on Windows, 15.6 ms nominal) or by the microsecond rounding of ``IntentMessage.created_at``.
    """

    def __init__(self, start: float) -> None:
        self.now = start

    def time(self) -> float:
        self.now += 0.01
        return self.now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


@pytest.mark.parametrize("slots", [False, True], ids=["no-slot", "slot"])
async def test_each_cycle_through_handle_intent_writes_one_row_under_its_own_id(
    journal: CognitiveJournal, slots: bool, monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = [
        (_wr(is_captain=True, was_mentioned=False, is_dm_channel=False), ("priority", "captain"), "answered"),
        (_wr(is_captain=False, was_mentioned=False, is_dm_channel=False), ("reaction", ""), "no_response"),
        (_intent("proactive_think", duty=None), ("free", ""), "no_response"),
        (_intent("proactive_think", duty={"duty_id": "scan-7", "description": "scan"}), ("duty", ""), "answered"),
        (_intent("move_required", game_id="g1", thread_id="thread-game"), ("free", "game"), "answered"),
        (_intent("direct_message", text="status?"), ("priority", "dm"), "answered"),
    ]
    bodies = {intent.id: ("[NO_RESPONSE]" if outcome == "no_response" else "Reported.") for intent, _, outcome in run}
    seen: dict[str, tuple[str, float]] = {}
    clock = _StepClock(start=max(intent.created_at.timestamp() for intent, _, _ in run) + 1.0)

    async def _lifecycle(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        seen[intent.id] = (current_cycle_id(), clock.time())
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=bodies[intent.id])

    agent = _agent(journal, slots=slots)
    monkeypatch.setattr("probos.cognitive.cognitive_agent.time", clock)  # after the agent is built: the cycle's reads only
    results: dict[str, Any] = {}
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        for intent, _, _ in run:
            results[intent.id] = await agent.handle_intent(intent)
    rows = {row["intent_id"]: row for row in _rows(journal.db_path)}
    assert len(rows) == len(run)
    for intent, (cause, sub_kind), outcome in run:
        row = rows[intent.id]
        cycle_id, inside = seen[intent.id]
        assert row["cycle_id"] == cycle_id == results[intent.id].metadata["correlation_id"]
        assert (row["cause"], row["sub_kind"], row["outcome"]) == (cause, sub_kind, outcome)
        assert (row["agent_id"], row["agent_type"], row["intent"]) == (_AGENT, "test_agent", intent.intent)
        assert row["intent_created_at"] < row["started_at"] < inside < row["ended_at"]
    assert len({row["cycle_id"] for row in rows.values()}) == len(run)
    assert current_cycle_id() == ""


async def test_a_lifecycle_that_raises_writes_an_error_row_and_raises(journal: CognitiveJournal) -> None:
    async def _raises(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        raise RuntimeError("ad1393: the lifecycle failed")

    agent = _agent(journal)
    intent = _intent("proactive_think", duty=None)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _raises):
        with pytest.raises(RuntimeError, match="ad1393"):
            await agent.handle_intent(intent)
    [row] = _rows(journal.db_path)
    assert (row["intent_id"], row["cause"], row["outcome"]) == (intent.id, "free", "error")
    assert current_cycle_id() == ""


async def test_a_cycle_cancelled_while_its_lifecycle_runs_writes_no_row(journal: CognitiveJournal) -> None:
    entered = asyncio.Event()

    async def _waits(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        entered.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    agent = _agent(journal)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _waits):
        task = asyncio.create_task(agent.handle_intent(_intent("direct_message", text="status?")))
        await asyncio.wait_for(entered.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert _rows(journal.db_path) == []


async def test_the_cause_row_joins_its_cycles_journal_rows_by_id(journal: CognitiveJournal) -> None:
    spend = {"ward_room_notification": (1200, 300), "proactive_think": (400,)}

    async def _spends(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        for n, tokens in enumerate(spend[intent.intent]):  # model calls recorded as decide() records them (AD-492 id)
            await journal.record(
                entry_id=f"{intent.id}-{n}", timestamp=time.time(), agent_id=self.id, total_tokens=tokens,
                intent=intent.intent, correlation_id=current_cycle_id(),
            )
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(journal)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _spends):
        await agent.handle_intent(_wr(is_captain=False, was_mentioned=False, is_dm_channel=False))
        await agent.handle_intent(_intent("proactive_think", duty=None))
    with contextlib.closing(sqlite3.connect(journal.db_path)) as db:
        by_cause = dict(db.execute(
            "SELECT c.cause, SUM(j.total_tokens) FROM cycle_causes c "
            "JOIN journal j ON j.correlation_id = c.cycle_id GROUP BY c.cause"
        ).fetchall())
    assert by_cause == {"reaction": 1500, "free": 400}


@pytest.mark.parametrize("journal_like", [None, MagicMock()], ids=["no-journal", "mock-runtime-journal"])
async def test_without_a_real_journal_the_cycle_returns_its_result_unchanged(journal_like: Any) -> None:
    expected = IntentResult(intent_id="x", agent_id=_AGENT, success=True, result="Reported.")

    async def _lifecycle(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return expected

    agent = _agent(journal_like)
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        got = await agent.handle_intent(_intent("direct_message", text="status?"))
    assert got is expected and got.result == "Reported."
    if journal_like is not None:
        assert journal_like.record_cycle_cause.call_count == 0


class _HoldsAfterTheWrite(CognitiveJournal):
    """A real journal whose first cause write commits its row and then holds, so the cancellation lands in the cycle's
    await of the write after ``CognitiveJournal.record_cycle_cause`` has returned (I7 lands one inside that method).
    A later write, which only a mutant makes, returns at once, so a write in a cancelled cycle's cleanup cannot hold
    the test."""

    def __init__(self, db_path: str) -> None:
        super().__init__(db_path=db_path)
        self.written = asyncio.Event()

    async def record_cycle_cause(self, **fields: Any) -> None:
        await super().record_cycle_cause(**fields)
        if self.written.is_set():
            return
        self.written.set()
        await asyncio.Event().wait()


async def test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_cycles_answered_row(tmp_path: Path) -> None:
    store = _HoldsAfterTheWrite(str(tmp_path / "cognitive_journal.db"))
    await store.start()

    async def _answers(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(store)
    intent = _intent("direct_message", text="status?")
    try:
        with patch.object(type(agent), "_run_cognitive_lifecycle", _answers):
            task = asyncio.create_task(agent.handle_intent(intent))
            await asyncio.wait_for(store.written.wait(), timeout=10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
    finally:
        await store.stop()
    [row] = _rows(store.db_path)
    assert (row["intent_id"], row["cause"], row["outcome"]) == (intent.id, "priority", "answered")


class _BlocksInTheInsert(CognitiveJournal):
    """A real journal whose first INSERT into ``table`` stops on aiosqlite's worker thread until ``release`` is set.

    A SQLite trace callback (aiosqlite's public ``set_trace_callback``) runs on that thread as each statement starts.
    On the first INSERT into ``table`` it signals ``inside`` to the loop and waits for ``release``, 10 s at most, so a
    failed test cannot hold the thread. A cancellation then lands while the journal's own ``try`` awaits the INSERT.
    Shared with S1b's L5.
    """

    def __init__(self, db_path: str, table: str) -> None:
        super().__init__(db_path=db_path)
        self.statement = f"INTO {table}"
        self.inside = asyncio.Event()
        self.release = threading.Event()
        self.held = False
        self.loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        await super().start()
        self.loop = asyncio.get_running_loop()
        db: Any = self._db
        await db.set_trace_callback(self._trace)

    def _trace(self, statement: str) -> None:  # on aiosqlite's worker thread
        if self.held or self.loop is None or self.statement not in statement:
            return
        self.held = True
        self.loop.call_soon_threadsafe(self.inside.set)
        self.release.wait(timeout=10)


async def test_a_cancel_inside_the_journals_insert_goes_on_through_its_handler(tmp_path: Path) -> None:
    """The cancellation lands while the INSERT runs on aiosqlite's thread, inside ``CognitiveJournal.record_cycle_cause``'s
    own ``try`` (I6's lands after that method returned). It goes on; released, the INSERT finishes, and the next commit
    (another cycle's row) keeps the cancelled cycle's ``answered`` row."""
    store = _BlocksInTheInsert(str(tmp_path / "cognitive_journal.db"), "cycle_causes")
    await store.start()

    async def _answers(self: Any, intent: Any, csi: Any = None, se: Any = None) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    agent = _agent(store)
    intent = _intent("direct_message", text="status?")
    try:
        with patch.object(type(agent), "_run_cognitive_lifecycle", _answers):
            task = asyncio.create_task(agent.handle_intent(intent))
            await asyncio.wait_for(store.inside.wait(), timeout=10)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        store.release.set()
        await store.record_cycle_cause(
            cycle_id="cccccccccccc", agent_id=_AGENT, agent_type="test_agent",
            cause=classify_cause(_intent("proactive_think", duty=None)), started_at=1.0, ended_at=2.0, outcome="none",
        )
    finally:
        store.release.set()
        await store.stop()
    rows = _rows(store.db_path)
    [cycle] = [row for row in rows if row["intent_id"] == intent.id]
    assert (cycle["cause"], cycle["outcome"]) == ("priority", "answered")
    assert {row["cycle_id"] for row in rows} == {cycle["cycle_id"], "cccccccccccc"}
