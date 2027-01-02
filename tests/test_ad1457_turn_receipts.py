"""AD-1457 (#2325): each think outside the proactive loop leaves one receipt of what came with it, and no text in it.

Real objects: CognitiveJournal, CognitiveAgent.handle_intent, WardRoomService, WardRoomRouter, the chat route of an agent,
the group chat and the journal's route; one whole start and stop of the ship, a start that is broken off, with receipts on
and with them off, and the real stop on a bare runtime. The lifecycle of the agent is replaced by one that answers, so no
model runs.
"""

from __future__ import annotations

import ast
import asyncio
import functools
import inspect
import json
import logging
import re
import time
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiosqlite
import pytest
import yaml

from probos.cognitive import perception_receipts as receipts_module
from probos.cognitive.cognitive_agent import _DECISION_CACHES, CognitiveAgent
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
from probos.config import MemoryConfig, NatsConfig, SystemConfig
from probos.config_profiles import ProfileConflictError, load_profile
from probos.cycle_trace import current_cycle_id
from probos.mesh.intent import IntentBus
from probos.routers import thread_fanout
from probos.runtime import ProbOSRuntime
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.types import IntentMessage, IntentResult
from probos.ward_room_router import WardRoomRouter
from tests import test_bf864_decision_cache_key as cache_rig
from tests import test_bf1020_s4_notification_replies as notice_rig
from tests import test_temporal_context as prompt_rig
from tests.fixtures.runtime_lifecycle import BareRuntime
from tests.test_ad914_group_chat_fanout import _build_env
from tests.test_ad1393_s1a_cycle_causes import _AGENT, _agent, _intent, _wr
from tests.test_ad1454_perception_receipts import _committed, _receipts
from tests.test_api_profile import client, mock_agent, mock_runtime  # noqa: F401
from tests.test_bf1020_s4_notification_replies import (
    OPENING,
    TITLE,
    _crew,
    _notice_to_tucker,
    _replies,
    _stop_started_services,  # noqa: F401
)

WRITER = "probos.cognitive.perception_receipts"
SRC = Path(finalize_module.__file__).parents[1]
WRITTEN = 1_798_000_000.0
#: A sender's note as it stands in the parameters of an intent.
NOTE: dict[str, Any] = {
    "shown": 6, "left_out": 3, "read_at": 1_797_999_000.5, "at_limit": False, "label": "00112233aabbccdd",
}
HISTORY = [{"role": "captain", "text": f"turn {number}"} for number in range(4)]


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _turn_on(runtime: Any, journal: Any, **clock: Any) -> None:
    """Put the writer on the runtime, as the startup does."""
    from probos.cognitive.perception_receipts import PerceptionReceipts

    runtime.perception_receipts = PerceptionReceipts(journal=journal, **clock)


def _dm(history: list[dict[str, str]], **note: Any) -> IntentMessage:
    """A direct message with a history; ``note`` holds what differs from NOTE, and without it there is none."""
    noted = {"_view_note": {**NOTE, **note}} if note else {}
    return _intent("direct_message", text="status?", session_history=history, **noted)


async def _turn(agent: Any, intent: IntentMessage, ending: Exception | tuple[bool, str] = (True, "Reported.")) -> Any:
    """One whole turn through ``handle_intent``; the lifecycle ends as ``ending`` says."""
    async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
        if isinstance(ending, Exception):
            raise ending
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=ending[0], result=ending[1])

    agent._handled_intents = {*agent._handled_intents, intent.intent}
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        return await agent.handle_intent(intent)


async def _rows(journal: CognitiveJournal) -> list[dict[str, Any]]:
    cursor = await journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


async def _until(reached: asyncio.Event, turn: asyncio.Task[Any]) -> None:
    """Wait for the event, or for the turn's end, which then comes too early."""
    waiter = asyncio.create_task(reached.wait())
    try:
        await asyncio.wait({turn, waiter}, timeout=30, return_when=asyncio.FIRST_COMPLETED)
    finally:
        waiter.cancel()
    assert reached.is_set(), "the turn ended without the write of a receipt"


def _real_ship(data_dir: Path, monkeypatch: pytest.MonkeyPatch, *, receipts: bool = True) -> ProbOSRuntime:
    """A whole runtime, not started, with the proactive loop off. Its crew's own check is due at once."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data_dir))  # for what does not take the runtime's data_dir
    monkeypatch.setattr(ProbOSRuntime, "is_cold_start", property(lambda self: False))  # a new crew is not checked
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.memory = MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0)
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.proactive_cognitive.perception_receipts_enabled = receipts
    config.qa.enabled = False
    config.archive.enabled = False  # an empty archive path is not under data_dir
    config.qualification.drift_check_auto_run = True
    config.qualification.drift_check_settle_seconds = 0.001
    config.qualification.drift_check_tiers = [1]
    config.qualification.test_timeout_seconds = 600.0
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    return ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())


def _bare_ship(tmp_path: Path, agent: Any, journal: CognitiveJournal) -> Any:
    """The runtime double that the real shutdown runs on, with the journal, the writer and the agent."""
    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    vessel: Any = BareRuntime(tmp_path / "data", config=config)
    vessel.cognitive_journal = journal
    vessel.cycle_registry = agent._runtime.cycle_registry
    _turn_on(vessel, journal)
    agent._runtime = vessel
    return vessel


async def _noticed(crew: SimpleNamespace, replies: int) -> Any:
    """A new thread with ``replies`` replies and then one of the Captain; returns the notice that Tucker gets."""
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    await _replies(crew, thread.id, replies)
    await crew.ward_room.create_post(thread.id, "captain", "Loop 1 again, please.", author_callsign="Captain")
    return await _notice_to_tucker(crew)


@pytest.mark.parametrize(("intent", "source", "counts", "at_limit", "noted"), [
    pytest.param(_wr(is_captain=True, _view_note=NOTE), "thread", (9, 6, 3), 0, True, id="notice"),
    pytest.param(_wr(is_captain=True), "request", (1, 1, 0), None, False, id="notice-without-a-note"),
    pytest.param(
        _dm(HISTORY, shown=4, left_out=15, at_limit=None), "history", (19, 4, 15), None, True, id="direct-message",
    ),
    pytest.param(_dm(HISTORY, shown=4, left_out=16, at_limit=True), "history", (20, 4, 16), 1, True, id="list-full"),
    pytest.param(_dm(HISTORY), "history", (4, 4, 0), None, False, id="direct-message-without-a-note"),
    pytest.param(_dm(HISTORY, shown=2), "history", (4, 4, 0), None, False, id="history-that-grew"),
    pytest.param(_dm([], shown=0, left_out=0), "request", (1, 1, 0), None, False, id="first-message"),
    pytest.param(
        _intent("move_required", game_id="g1", thread_id="thread-game"), "request", (1, 1, 0), None, False,
        id="game-move",
    ),
    pytest.param(_intent("design_feature", feature="a gauge"), "request", (1, 1, 0), None, False, id="other-request"),
    pytest.param(
        _wr(is_captain=True, _view_note={**NOTE, "shown": "6"}), "request", (1, 1, 0), None, False,
        id="malformed-note",
    ),
])
async def test_a_turn_writes_one_row_that_says_what_it_was_given(
    tmp_path: Path, intent: IntentMessage, source: str, counts: tuple[int, int, int], at_limit: int | None, noted: bool,
) -> None:
    """Every column. The cycle and its start are those of the row that says why the cycle ran (AD-1393)."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal, clock=lambda: WRITTEN)
        result = await _turn(agent, intent)
        (row,) = await _rows(journal)
        cursor = await journal._db.execute("SELECT * FROM cycle_causes")
        (cause,) = [dict(found) for found in await cursor.fetchall()]
        items, shown, left_out = counts
        assert row == {
            "at": WRITTEN, "agent_id": _AGENT, "channel_id": "", "outcome": "thought", "items": items, "shown": shown,
            "left_out": left_out, "pushed": 0, "missed": 0, "recovered": 0, "source": source,
            "cycle_id": result.metadata["correlation_id"], "read_at": cause["started_at"],
            "read_up_to": NOTE["read_at"] if noted else intent.created_at.timestamp(), "read_failed": 0,
            "at_limit": at_limit, "label": NOTE["label"] if noted else None,
        }
        assert row["cycle_id"] == cause["cycle_id"] and row["cycle_id"]


async def test_a_proactive_think_is_left_to_the_loop(tmp_path: Path) -> None:
    """AD-1454 writes its rows after the gather; here there would be a second receipt for one think."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        await _turn(agent, _intent("proactive_think", duty=None))
        assert await _rows(journal) == []


def test_every_start_of_a_think_passes_the_seam_that_writes_the_receipt() -> None:
    """Each call of the lifecycle in the whole source, and the one place that starts a proactive think.

    ``_run_recreation_turn`` calls the lifecycle again, and only the lifecycle calls it: it runs inside a bound cycle.
    A new row here is a think that starts outside the seam, and then it leaves no receipt.
    """
    names = {"_run_cycle_bound_lifecycle", "_run_cognitive_lifecycle", "_run_recreation_turn"}
    found: Counter[tuple[str, str, str]] = Counter()
    proactive: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        place = path.relative_to(SRC).as_posix()
        if re.search(r'\bintent="proactive_think"', text):
            proactive.add(place)
        if not any(name in text for name in names):
            continue
        for owner in ast.walk(ast.parse(text)):
            if isinstance(owner, ast.FunctionDef | ast.AsyncFunctionDef):
                for node in ast.walk(owner):
                    if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in names:
                        found[place, owner.name, node.func.attr] += 1
    agent = "cognitive/cognitive_agent.py"
    assert found == {
        (agent, "_handle_admitted_intent", "_run_cycle_bound_lifecycle"): 2,
        (agent, "_run_cycle_bound_lifecycle", "_run_cognitive_lifecycle"): 1,
        (agent, "_run_cognitive_lifecycle", "_run_recreation_turn"): 1,
        (agent, "_run_recreation_turn", "_run_cognitive_lifecycle"): 1,
    }
    assert proactive == {"proactive.py"}


@pytest.mark.parametrize(("ending", "expected"), [
    pytest.param((True, "[NO_RESPONSE]"), ("thought", 9, 6, 3), id="no-response"),
    pytest.param((True, ""), ("failed", 9, 0, 0), id="no-text"),
    pytest.param((False, "Reported."), ("failed", 9, 0, 0), id="not-a-success"),
    pytest.param(ValueError("the think broke"), ("failed", 9, 0, 0), id="raises"),
])
async def test_a_turn_without_an_answer_was_shown_nothing(
    tmp_path: Path, ending: Exception | tuple[bool, str], expected: tuple[str, int, int, int],
) -> None:
    """[NO_RESPONSE] is an answer: the agent read the thread and kept silent. An exception goes on to the caller."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        turn = _turn(agent, _wr(is_captain=True, _view_note=NOTE), ending)
        if isinstance(ending, Exception):
            with pytest.raises(ValueError, match="the think broke"):
                await turn
        else:
            await turn
        (row,) = await _rows(journal)
        assert (row["outcome"], row["items"], row["shown"], row["left_out"]) == expected


@pytest.mark.parametrize(("when", "expected"), [
    pytest.param("while-it-runs", ("failed", 9, 0, 0), id="while-it-runs"),
    pytest.param("in-the-write", ("thought", 9, 6, 1), id="in-the-write"),
])
async def test_a_cancelled_turn_keeps_its_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, when: str, expected: tuple[str, int, int, int],
) -> None:
    """The turn is cancelled during the think, or between the receipt's INSERT and its commit (the second commit of a
    turn; the first is the cause's). The cancellation still ends the turn, and a second connection sees the row. The last
    number is the count of causes: the earlier cancellation leaves none (AD-1393), the later one came after it."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        reached, go = asyncio.Event(), asyncio.Event()
        commit = journal._db.commit
        commits: list[int] = []

        async def _held_commit() -> None:
            commits.append(1)
            if when == "in-the-write" and len(commits) == 2:
                reached.set()
                await go.wait()
            await commit()

        async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
            if when == "while-it-runs":
                reached.set()
                await asyncio.Event().wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

        monkeypatch.setattr(journal._db, "commit", _held_commit)
        with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
            task = asyncio.create_task(agent.handle_intent(_wr(is_captain=True, _view_note=NOTE)))
            waiter = asyncio.create_task(reached.wait())
            try:
                await asyncio.wait({task, waiter}, timeout=30, return_when=asyncio.FIRST_COMPLETED)
                assert reached.is_set(), "the turn ended without the write of a receipt"
                task.cancel()
                if when == "in-the-write":
                    for _ in range(20):  # the cancellation lands while the commit waits
                        await asyncio.sleep(0)
                    assert not task.done(), "the turn did not wait for the receipt"
            finally:
                go.set()
                waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        cursor = await journal._db.execute("SELECT cycle_id FROM cycle_causes")
        causes = len(list(await cursor.fetchall()))
        found = [(row["outcome"], row["items"], row["shown"], causes) for row in await _committed(tmp_path)]
        assert found == [expected]


@pytest.mark.parametrize(("receipts_on", "receipt"), [
    pytest.param(True, ("request", "thought"), id="receipts-on"),
    pytest.param(False, None, id="receipts-off"),
])
async def test_a_think_while_the_fleet_is_built_is_in_the_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, receipts_on: bool, receipt: tuple[str, str] | None,
) -> None:
    """The order of the start, without a clock. The real start waits at the pool of the Diagnostician, the first agent that
    the vitals monitor can call, until one whole answer to an alert has ended. Then the start is broken off, so nothing
    that comes later in it can have written the rows. The cause is there with receipts on and off, the receipt only with
    them on."""
    data_dir = tmp_path / "data"
    vessel = _real_ship(data_dir, monkeypatch, receipts=receipts_on)

    async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any, **_named: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    make_pool = vessel.create_pool
    answers: list[IntentResult] = []

    async def _create_pool(name: str, *rest: Any, **named: Any) -> Any:
        pool = await make_pool(name, *rest, **named)
        if name == "medical_diagnostician":
            alert = IntentMessage(intent="medical_alert", params={"severity": "warning", "metric": "pool_health"})
            answers.extend(await vessel.intent_bus.broadcast(alert, timeout=60))
            raise RuntimeError("the start ends here")
        return pool

    monkeypatch.setattr(CognitiveAgent, "_run_cognitive_lifecycle", _lifecycle)
    monkeypatch.setattr(vessel, "create_pool", _create_pool)
    with pytest.raises(RuntimeError, match="the start ends here"):
        await vessel.start()  # a start that fails stops what it had started
    assert [answer.result for answer in answers] == ["Reported."], "premise: one member answered the alert"
    cycle = answers[0].metadata["correlation_id"]
    assert (data_dir / "cognitive_journal.db").exists(), "the journal was not open while the fleet was built"
    receipts = {row["cycle_id"]: (row["source"], row["outcome"]) for row in await _committed(data_dir)}
    async with aiosqlite.connect(data_dir / "cognitive_journal.db") as other:
        cursor = await other.execute("SELECT cycle_id, intent FROM cycle_causes")
        causes = {row[0]: row[1] for row in await cursor.fetchall()}
    assert causes.get(cycle) == "medical_alert"
    assert receipts.get(cycle) == receipt


async def test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """A whole start and stop. The second turn of the scheduled check waits until the stop cancels it, so the stop cannot
    come before it. Both turns leave a receipt, and the stop logs no failed write. Of the start this says nothing: the
    settling time only makes the check due at once."""
    data_dir = tmp_path / "data"
    lifecycle = CognitiveAgent._run_cognitive_lifecycle
    turns: list[str | None] = []
    second = asyncio.Event()

    async def _lifecycle(self: Any, intent: IntentMessage, *rest: Any, **named: Any) -> IntentResult | None:
        if not intent.params.get("_qualification_test"):
            return await lifecycle(self, intent, *rest, **named)
        turns.append(current_cycle_id())
        if len(turns) > 1:
            second.set()
            await asyncio.Event().wait()
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    monkeypatch.setattr(CognitiveAgent, "_run_cognitive_lifecycle", _lifecycle)
    vessel = _real_ship(data_dir, monkeypatch)
    try:
        await vessel.start()
        await asyncio.wait_for(second.wait(), timeout=90)
    finally:
        await vessel.stop()
    rows = {row["cycle_id"]: (row["source"], row["outcome"]) for row in await _committed(data_dir)}
    assert [rows.get(turn) for turn in turns[:2]] == [("request", "thought"), ("request", "failed")]
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


@pytest.mark.parametrize(("ends", "expected"), [
    pytest.param("after-the-journal", [], id="after-the-journal"),
    pytest.param("before-the-journal", ["direct_message"], id="before-the-journal"),
])
async def test_a_turn_that_outlives_the_writer_logs_no_failed_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, ends: str, expected: list[str],
) -> None:
    """The real shutdown, while a turn that it does not know still runs: the turn then ends with its answer. It has no
    receipt, and that is not logged as a write that failed. The stop takes the writer away first and the journal later: a
    turn that ends in between can still have its cause, so a missing receipt says nothing about the cause."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        vessel = _bare_ship(tmp_path, agent, journal)
        begun, go = asyncio.Event(), asyncio.Event()
        stop = journal.stop
        between: list[tuple[bool, bool]] = []

        async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
            begun.set()
            await go.wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

        async def _stop() -> None:
            """The stop has come to the journal: the turn ends now, and only then the journal stops. What is noted here
            is asserted below, because the stop may contain what its steps raise."""
            go.set()
            await asyncio.wait({task}, timeout=30)
            between.append((vessel.perception_receipts is None, task.done()))
            await stop()

        if ends == "before-the-journal":
            monkeypatch.setattr(journal, "stop", _stop)
        agent._handled_intents = {*agent._handled_intents, "direct_message"}
        with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
            task = asyncio.create_task(agent.handle_intent(_dm(HISTORY)))
            try:
                await asyncio.wait_for(begun.wait(), timeout=30)
                await shutdown_module.shutdown(vessel, reason="test")
                assert vessel.cognitive_journal is None, "premise: the journal was stopped"
            finally:
                go.set()
                result = await task
        if ends == "before-the-journal":
            assert between == [(True, True)], "the turn did not end between the writer and the journal"
    assert result.result == "Reported."
    assert await _committed(tmp_path) == []
    async with aiosqlite.connect(tmp_path / "cognitive_journal.db") as other:
        cursor = await other.execute("SELECT intent FROM cycle_causes")
        assert [row[0] for row in await cursor.fetchall()] == expected
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


async def test_a_receipt_that_is_being_written_is_kept_by_the_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """The real shutdown, while a chat turn that no queue holds is between its receipt's INSERT and the commit (the second
    commit of the turn; the first is the cause's). The stop waits for it and stops the journal after it."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        vessel = _bare_ship(tmp_path, agent, journal)
        writing, go, stopping = asyncio.Event(), asyncio.Event(), asyncio.Event()
        order: list[str] = []
        commits: list[int] = []
        commit, drain, stop = journal._db.commit, vessel.perception_receipts.drain, journal.stop

        async def _held_commit() -> None:
            commits.append(1)
            held = len(commits) == 2
            if held:
                writing.set()
                await go.wait()
            await commit()
            if held:
                order.append("receipt")

        async def _drain() -> None:
            order.append("drain")
            stopping.set()
            await drain()

        async def _stop() -> None:
            order.append("journal")
            stopping.set()
            await stop()

        monkeypatch.setattr(journal._db, "commit", _held_commit)
        monkeypatch.setattr(vessel.perception_receipts, "drain", _drain)
        monkeypatch.setattr(journal, "stop", _stop)
        turn = asyncio.create_task(_turn(agent, _dm(HISTORY)))
        ending: asyncio.Task[None] | None = None
        try:
            await _until(writing, turn)
            ending = asyncio.create_task(shutdown_module.shutdown(vessel, reason="test"))
            await asyncio.wait_for(stopping.wait(), timeout=30)
            for _ in range(20):  # a stop that does not wait comes to the journal in these
                await asyncio.sleep(0)
            assert order == ["drain"], "the stop did not wait for the receipt"
        finally:
            go.set()
            result = await turn
            if ending is not None:
                await ending
        assert order == ["drain", "receipt", "journal"]
    assert result.result == "Reported."
    assert [(row["source"], row["outcome"]) for row in await _committed(tmp_path)] == [("history", "thought")]
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


async def test_the_drain_waits_only_so_long_for_a_write_that_hangs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A journal that does not answer. ``drain`` ends at its limit and leaves the write alone, which then still ends; a
    write that ended is not waited for again. This is the limit of ``drain`` and not one of the ship's stop."""
    monkeypatch.setattr(receipts_module, "DRAIN_SECONDS", 0.01)
    writing, go = asyncio.Event(), asyncio.Event()

    async def _hangs(rows: list[dict[str, Any]]) -> int:
        writing.set()
        await go.wait()
        return len(rows)

    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, SimpleNamespace(record_perception_receipts=_hangs))
        writer = agent._runtime.perception_receipts
        turn = asyncio.create_task(_turn(agent, _dm(HISTORY)))
        try:
            await _until(writing, turn)
            await asyncio.wait_for(writer.drain(), timeout=10)
            assert not turn.done(), "premise: the write still hangs"
        finally:
            go.set()
            result = await turn
        assert result.result == "Reported."
        assert writer._writes == set()


async def test_a_receipt_costs_a_turn_one_write_and_nothing_when_off(tmp_path: Path) -> None:
    """The statements that one direct message sends to the journal, off and then on."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        sent: list[str] = []
        await journal._db.set_trace_callback(sent.append)
        counts: list[Counter[str]] = []
        in_table: list[int] = []
        for on in (False, True):
            if on:
                _turn_on(agent._runtime, journal)
            sent.clear()
            await _turn(agent, _dm(HISTORY, shown=4))
            counts.append(Counter(text.split()[0] for text in sent))
            in_table.append(sum("ward_room_reads" in text for text in sent))
        off, on_counts = counts
        assert off["INSERT"] == 1, "premise: the cause of the cycle is written in both arms"
        assert on_counts - off == Counter(BEGIN=1, INSERT=1, COMMIT=1)
        assert off - on_counts == Counter()
        assert in_table == [0, 1]


async def test_a_stand_in_for_the_writer_is_not_called(tmp_path: Path) -> None:
    """Many tests give an agent a mock for its runtime, and each attribute of a mock is there."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        stand_in = agent._runtime.perception_receipts = MagicMock()
        result = await _turn(agent, _wr(is_captain=True, _view_note=NOTE))
        assert result.result == "Reported."
        assert stand_in.mock_calls == [] and await _rows(journal) == []


@pytest.mark.parametrize("failure", ["raises", "kept-nothing"])
async def test_a_receipt_that_cannot_be_written_changes_no_turn_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, failure: str,
) -> None:
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        broken = AsyncMock(side_effect=RuntimeError("no store")) if failure == "raises" else AsyncMock(return_value=0)
        monkeypatch.setattr(journal, "record_perception_receipts", broken)
        with caplog.at_level(logging.DEBUG, logger=WRITER):
            results = [await _turn(agent, _dm(HISTORY)) for _ in range(2)]
        assert [result.result for result in results] == ["Reported.", "Reported."]
        assert [record.levelno for record in caplog.records if record.name == WRITER] == [logging.WARNING, logging.DEBUG]


@pytest.mark.parametrize(("replies", "shown", "left_out"), [
    pytest.param(0, 2, 0, id="whole-thread"),
    pytest.param(7, 6, 3, id="long-thread"),
])
async def test_a_notice_says_what_it_shows_of_its_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replies: int, shown: int, left_out: int,
) -> None:
    """The opening and at most five replies are shown. The Captain's reply comes after ``replies`` others."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    before = time.time()
    notice = await _noticed(crew, replies)
    note = dict(notice.params["_view_note"])
    assert before <= note.pop("read_at") <= time.time()
    assert re.fullmatch(r"[0-9a-f]{16}", note.pop("label"))  # AD-1459
    assert note == {"shown": shown, "left_out": left_out, "at_limit": False}


async def test_off_a_notice_is_what_it_was(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two threads of the same length, the second with the notes on: one parameter more, and the same line in the text."""
    crew = await _crew(tmp_path, monkeypatch)
    off = await _noticed(crew, 7)
    crew.router._note_views = True
    on = await _noticed(crew, 7)
    assert "_view_note" not in off.params
    assert set(on.params) == {*off.params, "_view_note"}
    assert on.context.split("\n")[2] == off.context.split("\n")[2]


async def test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole chain: the router's notice, the queue's JSON, the agent's turn, the journal, the route, and the Captain's
    erase of the thread. The report of #2311 does not count the row."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    notice = await _noticed(crew, 7)
    received = IntentBus._deserialize_intent(json.loads(json.dumps(IntentBus._serialize_intent(notice))))
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        agent.id = crew.tucker.id
        _turn_on(agent._runtime, journal, clock=lambda: time.time() - 1)
        result = await _turn(agent, received)
        vessel = SimpleNamespace(cognitive_journal=journal, config=SystemConfig())
        body = (await _receipts(vessel)).json()
        (row,) = body["receipts"]
        assert (row["agent_id"], row["cycle_id"]) == (crew.tucker.id, result.metadata["correlation_id"])
        assert (row["source"], row["items"], row["shown"], row["left_out"], row["at_limit"]) == ("thread", 9, 6, 3, 0)
        assert row["read_up_to"] == notice.params["_view_note"]["read_at"]
        assert body["without_receipt"] == []
        assert await journal.get_ward_room_read_totals(0.0, time.time()) == []

        thread_id = notice.params["thread_id"]
        crew.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await crew.ward_room.erase_record("thread", thread_id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        assert await _rows(journal) == [row]
        for word in (thread_id, TITLE, OPENING, "Loop", "captain", crew.obrien.id):
            assert word not in repr(row)


@pytest.mark.parametrize(("sent", "shown", "left_out"), [
    pytest.param(25, 10, 15, id="cut"), pytest.param(2, 2, 0, id="whole"),
])
def test_the_chat_route_says_what_its_cut_left_out(
    client: Any, mock_runtime: Any, sent: int, shown: int, left_out: int,  # noqa: F811
) -> None:
    """The same request twice, off and then on."""
    history = [{"role": "user", "text": f"turn {number}"} for number in range(sent)]

    def _posted() -> dict[str, Any]:
        answer = client.post("/api/agent/agent-123/chat", json={"message": "status?", "history": history})
        assert answer.status_code == 200
        params: dict[str, Any] = mock_runtime.intent_bus.send.call_args[0][0].params
        assert len(params["session_history"]) == shown, "premise: the route's own cut"
        return params

    assert "_view_note" not in _posted()
    _turn_on(mock_runtime, CognitiveJournal(db_path=None))
    before = time.time()
    note = dict(_posted()["_view_note"])
    assert before <= note.pop("read_at") <= time.time()
    assert note == {"shown": shown, "left_out": left_out, "at_limit": None, "label": None}


@pytest.mark.parametrize(("case", "at_limit"), [
    pytest.param("whole-list", False, id="whole-list"),
    pytest.param("list-full", True, id="list-full"),
    pytest.param("off", None, id="off"),
])
async def test_the_group_chat_says_what_its_cut_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, at_limit: bool | None,
) -> None:
    """25 messages before the Captain's question. In ``list-full`` the store's list takes no more than those."""
    if case == "list-full":
        monkeypatch.setattr(thread_fanout, "_FANOUT_PRIOR_LIMIT", 25, raising=False)
    members = {"scout1": "scout", "counselor1": "counselor"}
    store, runtime, _received = _build_env(tmp_path, agents=members, subscribe=[])
    if case != "off":
        _turn_on(runtime, CognitiveJournal(db_path=None))
    seen: list[dict[str, Any]] = []

    async def _declines(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        return IntentResult(
            intent_id=intent.id, agent_id=intent.target_agent_id or "", success=True, result="[NO_RESPONSE]",
        )

    for agent_id in members:
        runtime.intent_bus.subscribe(agent_id, _declines, intent_names=["direct_message"])
    room = store.create_thread(title="room", participants=list(members))
    for number in range(25):
        store.append_message(room.id, author_id="captain", role="captain", body=f"turn {number}")
    asked = store.append_message(room.id, author_id="captain", role="captain", body="status?")
    before = time.time()
    await thread_fanout.group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=asked)
    assert seen and all(len(params["session_history"]) == 20 for params in seen), "premise: the room's own cut"
    if case == "off":
        assert all("_view_note" not in params for params in seen)
        return
    for params in seen:
        note = dict(params["_view_note"])
        assert before <= note.pop("read_at") <= time.time()
        assert re.fullmatch(r"[0-9a-f]{16}", note.pop("label"))  # AD-1459
        assert note == {"shown": 20, "left_out": 5, "at_limit": at_limit}


@pytest.mark.parametrize("value", [
    pytest.param("6 of 9", id="text"),
    pytest.param({}, id="empty"),
    pytest.param({**NOTE, "shown": True}, id="shown-is-a-boolean"),
    pytest.param({**NOTE, "left_out": -1}, id="negative"),
    pytest.param({**NOTE, "left_out": "3"}, id="left-out-is-text"),
    pytest.param({**NOTE, "read_at": float("nan")}, id="not-a-number"),
    pytest.param({**NOTE, "read_at": 1_797_999_000}, id="time-is-a-whole-number"),
    pytest.param({**NOTE, "at_limit": 1}, id="flag-is-a-number"),
])
def test_a_note_that_is_not_whole_is_not_taken(value: Any) -> None:
    from probos.cognitive.view_note import ViewNote

    whole = ViewNote.from_params({"_view_note": NOTE})
    assert whole is not None and whole.as_param() == {"_view_note": NOTE}, "premise: a whole one is taken"
    assert ViewNote.from_params({"_view_note": value}) is None


def test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router() -> None:
    """The runtime's writer is taken in a step of its own, before the step that depends on the loop's setting. That
    the runtime has it by then is shown by the test of the fleet above."""
    tree = ast.parse(inspect.getsource(finalize_module.finalize_startup))
    steps = tree.body[0].body
    texts = [ast.unparse(step) for step in steps]
    made = texts.index("_receipts = perception_receipts_of(runtime)")
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_perception_receipts"]
    assert [ast.unparse(node.args[0]) for node in given] == ["_receipts"]
    (loop_step,) = [at for at, step in enumerate(steps) if any(node is given[0] for node in ast.walk(step))]
    assert made < loop_step
    routers = [node for node in calls if getattr(node.func, "id", None) == "WardRoomRouter"]
    values = [ast.unparse(word.value) for node in routers for word in node.keywords if word.arg == "note_views"]
    assert values == ["_receipts is not None"]


@pytest.mark.parametrize("kind", ["notice", "direct-message", "other-request"])
async def test_no_prompt_changes_with_the_note(kind: str) -> None:
    """What ``perceive`` makes of an intent with the note and without it, and the message to the model that comes of it;
    for a notice also the prompt of the chain's first step. Without a note the parameters are the same object."""
    agent = prompt_rig.TestTemporalInjectionPoints()._make_agent(_build_temporal_context=lambda: "")
    intent, params = {
        "notice": ("ward_room_notification", {
            "channel_name": "test", "author_callsign": "Worf", "title": TITLE, "author_id": "agent-1",
        }),
        "direct-message": ("direct_message", {"text": "status?", "session_history": HISTORY}),
        "other-request": ("design_feature", {"feature": "a gauge"}),
    }[kind]
    noted = {**params, "_view_note": NOTE}
    seen = [(await agent.perceive(IntentMessage(intent=intent, params=given)))["params"] for given in (params, noted)]
    assert seen[0] is params and seen[1] == params
    assert "_view_note" in noted, "premise: the intent's own parameters keep the note for the receipt"
    texts = [await agent._build_user_message({"intent": intent, "params": given}) for given in seen]
    assert texts[0] and texts[0] == texts[1]
    if kind == "notice":
        contexts = [{"context": OPENING, "params": given} for given in seen]
        first, second = [_build_thread_analysis_prompt(context, [], "Tucker", "Operations") for context in contexts]
        assert OPENING in first[1] and first == second


async def test_the_note_costs_no_model_call_where_decisions_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two equal requests with decisions kept: the second is answered without the model, also when each has a note of its
    own time."""
    monkeypatch.setitem(_DECISION_CACHES, "bf864_probe", {})
    for noted in (False, True):
        agent, llm = cache_rig._agent(cache_enabled=True)
        kept: list[bool] = []
        for read_at in (1.0, 2.0):
            note = {"_view_note": {**NOTE, "read_at": read_at}} if noted else {}
            params = {"q": f"noted {noted}", "session_history": HISTORY, **note}
            observed = await agent.perceive(IntentMessage(intent="bf864_probe_intent", params=params))
            kept.append(bool((await agent.decide(observed)).get("cached")))
        assert (kept, llm.call_count) == ([False, True], 1)


def test_a_profile_may_keep_receipts_while_the_loop_is_off(tmp_path: Path) -> None:
    """The real loader with the real manifest. The ages of AD-1444 show that such a rule still holds elsewhere."""
    for name, setting in (("ages", "context_ages_enabled"), ("receipts", "perception_receipts_enabled")):
        document = {
            "profile": {"id": name, "version": 1, "description": "The loop is off.", "arm": "experiment"},
            "overrides": {"proactive_cognitive": {"enabled": False, setting: True}},
        }
        (tmp_path / f"{name}.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    with pytest.raises(ProfileConflictError, match="requires proactive_cognitive.enabled"):
        load_profile("ages", profile_dir=tmp_path)
    loaded = load_profile("receipts", profile_dir=tmp_path).proactive_cognitive
    assert (loaded.enabled, loaded.perception_receipts_enabled) == (False, True)
