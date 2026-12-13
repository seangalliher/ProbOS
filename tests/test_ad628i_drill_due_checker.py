"""AD-628i (#1928) S2: the periodic due-drill check executes a due drill or marks it missed, and the Training
Officer is told once per missed drill.

Every store lives in the test's own temporary directory: no test reads or writes the vessel's data directory.
Wall time is a settable function and each pass is called through ``run_once``; only the loop test starts the
task, on a calendar whose pass needs no I/O. The delivery tests build the real Ward Room, Ward Room router,
callsign registry and Training Officer intake.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive import drill_calendar_store as store_module
from probos.cognitive import qualification
from probos.cognitive.drill_calendar import DrillCalendar
from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB, DrillCalendarStore
from probos.cognitive.drill_due_checker import (
    CHECKER_ACTOR,
    GRACE_SECONDS,
    DrillDueChecker,
    DrillPass,
    notice_intent,
    start_drill_due_checker,
    training_officer_notify,
)
from probos.cognitive.readiness_reporter import ReadinessReporter
from probos.storage.sqlite_factory import default_factory
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock
from probos.types import DispatchAdmission

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a set wall epoch, as in tests/test_ad628i_drill_calendar_persistence.py


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _harness(wall: _Wall, *, error: Exception | None = None) -> Any:
    """A harness with one registered test, ``test_a``. ``run_test`` raises ``error`` when one is given."""
    harness = MagicMock()
    type(harness).registered_tests = property(lambda self: {"test_a": MagicMock()})
    if error is not None:
        harness.run_test = AsyncMock(side_effect=error)
    else:
        harness.run_test = AsyncMock(side_effect=lambda agent_id, test_name, runtime: qualification.TestResult(
            agent_id=agent_id, test_name=test_name, tier=1, score=0.9, passed=True,
            timestamp=wall.t, duration_ms=5.0,
        ))
    return harness


async def _calendar(
    db: Path, wall: _Wall, *, clock: VesselClock | None = None, factory: Any = None, error: Exception | None = None,
) -> tuple[DrillCalendar, DrillCalendarStore]:
    store = DrillCalendarStore(db_path=str(db), connection_factory=factory)
    calendar = DrillCalendar(_harness(wall, error=error), store=store, clock=clock, wall_fn=wall)
    await calendar.load()
    return calendar, store


def _checker(
    calendar: DrillCalendar, store: DrillCalendarStore | None, wall: _Wall, *,
    clock: VesselClock | None = None, notify: AsyncMock | None = None,
) -> tuple[DrillDueChecker, AsyncMock]:
    if notify is None:
        notify = AsyncMock(return_value=True)
    return DrillDueChecker(calendar, notify=notify, store=store, clock=clock, wall_fn=wall), notify


def _accepting(wall: _Wall, seconds: float) -> AsyncMock:
    """A ``notify`` that returns True after ``seconds`` of wall time, as a post and a dispatch take time."""

    async def accept(title: str, body: str) -> bool:
        wall.t += seconds
        return True

    return AsyncMock(side_effect=accept)


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _write(db: Path, *statements: tuple[str, tuple]) -> None:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        for sql, params in statements:
            conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


class _Connection:
    """A real connection whose INSERT into ``drill_notice`` raises."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def execute(self, sql: str, *args: Any) -> Any:
        if sql.startswith("INSERT OR IGNORE INTO drill_notice"):
            raise sqlite3.OperationalError("disk I/O error (injected)")
        return await self._inner.execute(sql, *args)

    async def executescript(self, sql: str) -> Any:
        return await self._inner.executescript(sql)

    async def commit(self) -> None:
        await self._inner.commit()

    async def close(self) -> None:
        await self._inner.close()


class _NoticeFailingFactory:
    """A ``ConnectionFactory`` whose connections refuse the notice INSERT."""

    async def connect(self, db_path: str, *, read_only: bool = False) -> _Connection:
        return _Connection(await default_factory.connect(db_path))


class _Callsigns:
    """The two ``CallsignRegistry`` calls the notice and the Ward Room make, for one Training Officer."""

    def __init__(self, agent_id: str | None) -> None:
        self.agent_id = agent_id

    def get_callsign(self, agent_type: str) -> str:
        return "Tucker" if agent_type == "training_officer" else ""

    def resolve(self, callsign: str) -> dict[str, Any] | None:
        if callsign.lower() != "tucker":
            return None
        return {
            "callsign": "Tucker", "agent_type": "training_officer", "agent_id": self.agent_id,
            "display_name": "", "department": "operations",
        }


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, Ward Room router and callsign registry, with the real Training Officer intake.

    Tucker is a real ``TrainingAgent`` whose cognitive lifecycle records instead of thinking. O'Brien (Operations,
    subscribed to Tucker's department channel with him) and Forge (Engineering) are stand-ins. The intent bus
    records every intent and admits it; the Ward Room keeps the callsign registry (BF-1055: no mention TaskEvent). Every
    Ward Room event is recorded for ``_route``.
    """
    from probos.cognitive.training_officer import TrainingAgent
    from probos.config import SystemConfig
    from probos.crew_profile import CallsignRegistry
    from probos.ward_room.service import WardRoomService
    from probos.ward_room_router import WardRoomRouter

    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock(return_value=MagicMock(name="result"))
    officer._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    forge = SimpleNamespace(id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock())
    agents = [tucker, obrien, forge]
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        return DispatchAdmission(True, route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    ward_room.attach_callsign_registry(callsigns)  # as startup/finalize.py does (BF-1055 D2)
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in (tucker, obrien):
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, callsigns=callsigns, bus=bus, sent=sent, events=events,
        lifecycle=lifecycle, officer=officer, tucker=tucker, obrien=obrien, forge=forge,
        channel=channel,
    )


async def _route(crew: SimpleNamespace) -> None:
    """Route every recorded thread-created event through the real router, as the runtime's event path does."""
    for event_type, data in list(crew.events):
        if event_type == "ward_room_thread_created":
            await crew.router.route_event_coalesced(event_type, data)
    crew.events.clear()


# --- the pass -----------------------------------------------------------------------------------------


async def test_a_due_drill_is_executed_by_a_pass_with_the_checker_as_its_actor(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)  # no lead: due at once
        checker, notify = _checker(calendar, store, wall)
        done = await checker.run_once()
        assert done.executed == [did] and done.missed == [] and done.persistence == "intact"
        assert calendar.get_drill(did).status == "executed"
        assert checker.last_run_wall == B0 and checker.last_pass is done
        notify.assert_not_awaited()
        await store.flush()
        assert _rows(db, "SELECT kind, actor FROM drill_event ORDER BY seq") == [
            ("scheduled", "unattributed"), ("executed", CHECKER_ACTOR),
        ]
    finally:
        await store.stop()


@pytest.mark.parametrize(("overdue", "status"), [(GRACE_SECONDS, "executed"), (GRACE_SECONDS + 1.0, "missed")])
async def test_a_drill_is_executed_up_to_the_grace_and_marked_missed_beyond_it(
    tmp_path: Path, overdue: float, status: str,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + overdue
        checker, _notify = _checker(calendar, store, wall)
        await checker.run_once()
        assert calendar.get_drill(did).status == status
    finally:
        await store.stop()


async def test_a_failed_execution_stays_scheduled_and_its_error_is_in_the_reason_when_it_lapses(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall, error=RuntimeError("agent-1 is not aboard"))
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        checker, notify = _checker(calendar, store, wall)
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.drill_due_checker"):
            first = await checker.run_once()
            wall.t = B0 + 60.0
            second = await checker.run_once()
        assert first.failed == [did] == second.failed and calendar.get_drill(did).status == "scheduled"
        assert sum("could not be executed" in r.getMessage() for r in caplog.records) == 1
        notify.assert_not_awaited()
        wall.t = B0 + GRACE_SECONDS + 1.0
        await checker.run_once()
        entry = calendar.get_drill(did)
        assert entry.status == "missed"
        assert entry.reason.endswith("; last attempt: RuntimeError: agent-1 is not aboard")
        assert notify.await_count == 1
    finally:
        await store.stop()


# --- notices: once, durable, never silent -------------------------------------------------------------


async def test_a_missed_drill_is_reported_once_in_the_first_pass_digest_and_its_notice_is_stored(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 5.0
        checker, notify = _checker(calendar, store, wall, notify=_accepting(wall, 7.0))
        done = await checker.run_once()
        entry = calendar.get_drill(did)
        assert done.missed == [did] and done.notified == [did] and done.message_sent is True
        assert entry.status == "missed" and "(overdue by 3605 s)" in entry.reason
        title, body = notify.await_args.args
        assert title == "Drill digest after resume: 1 missed"
        assert f"- {did}: agent agent-1, test test_a, due at vessel-active time {B0:.0f}: {entry.reason}" in body
        assert "- agent-1 / test_a: missed 1 time(s)" in body
        await checker.run_once()
        assert notify.await_count == 1
    finally:
        await store.stop()
    # The notice carries the wall time read after notify returned, 7 s after the pass began.
    assert _rows(db, "SELECT drill_id, due_active, reason, notified_wall, notified_active FROM drill_notice") == [
        (did, B0, entry.reason, B0 + GRACE_SECONDS + 12.0, None),
    ]


async def test_a_reported_miss_is_not_reported_again_after_a_restart(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0)
    wall.t = B0 + GRACE_SECONDS + 5.0
    checker, notify = _checker(calendar, store, wall)
    await checker.run_once()
    await store.stop()
    assert notify.await_count == 1

    wall.t += HOUR
    again, store2 = await _calendar(db, wall)
    try:
        checker2, notify2 = _checker(again, store2, wall)
        done = await checker2.run_once()
        assert again.get_drill(did).status == "missed"
        assert done.missed == [] and done.notified == [] and done.message_sent is False
        notify2.assert_not_awaited()
    finally:
        await store2.stop()


async def test_misses_without_a_notice_are_reported_in_one_digest_after_a_restart_with_their_counts(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    one = calendar.schedule_drill("agent-1", "test_a", B0)
    two = calendar.schedule_drill("agent-1", "test_a", B0 + HOUR)
    calendar.mark_missed(one, reason="r1", actor="by hand")
    calendar.mark_missed(two, reason="r2", actor="by hand")
    await store.stop()  # no notice stored: as a stop between the mark and the message

    again, store2 = await _calendar(db, wall)
    try:
        checker, notify = _checker(again, store2, wall)
        done = await checker.run_once()
        assert done.missed == [] and done.notified == [one, two] and notify.await_count == 1
        title, body = notify.await_args.args
        assert title == "Drill digest after resume: 2 missed"
        assert f"- agent-1 / test_a: missed 2 time(s), first due at {B0:.0f}, last due at {B0 + HOUR:.0f}" in body
        assert "0 drill(s) came due on the wall clock during a recorded stasis" in body
    finally:
        await store2.stop()


async def test_a_stasis_gives_no_lapse_alert_and_a_real_lapse_after_it_gives_exactly_one(tmp_path: Path) -> None:
    db, ledger, wall = tmp_path / DRILL_CALENDAR_DB, tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start()
    calendar, store = await _calendar(db, wall, clock=clock)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    wall.t = B0 + 2 * HOUR
    await store.stop()
    await clock.stop()

    resume = B0 + 2 * HOUR + 4 * DAY  # the drill's wall due time, B0 + 1 d, fell inside the stasis
    wall.t = resume
    clock2 = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock2.start()
    calendar2, store2 = await _calendar(db, wall, clock=clock2)
    try:
        checker, notify = _checker(calendar2, store2, wall, clock=clock2)
        first = await checker.run_once()
        assert first.excused == 1 and first.missed == [] and first.executed == []
        notify.assert_not_awaited()  # the stasis alone: no lapse alert

        # The window: due 22 h of vessel-active time after the resume, then the grace, then one second more.
        wall.t = resume + 22 * HOUR + GRACE_SECONDS + 1.0
        lapse = await checker.run_once()
        assert lapse.missed == [did] and notify.await_count == 1
        assert notify.await_args.args[0] == "Missed drills: 1"
        await checker.run_once()
        assert notify.await_count == 1  # the metric: exactly one notice for the real lapse
    finally:
        await store2.stop()
        await clock2.stop()


async def test_an_unknown_calendar_executes_and_marks_nothing_and_tells_the_training_officer_once(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    db.write_bytes(b"not a sqlite database, " * 64)
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown"
        did = calendar.schedule_drill("agent-1", "test_a", B0 - 2 * GRACE_SECONDS)  # long overdue, in memory
        checker, notify = _checker(calendar, store, wall)
        done = await checker.run_once()
        await checker.run_once()
        assert done.persistence == "unknown" and done.executed == [] and done.missed == [] and done.message_sent
        assert calendar.get_drill(did).status == "scheduled"
        assert notify.await_count == 1 and notify.await_args.args[0] == "Drill readiness unknown"
    finally:
        await store.stop()


async def test_an_undelivered_notice_stays_pending_and_goes_out_at_a_later_pass(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        notify = AsyncMock(side_effect=[False, ConnectionError("ward room down"), True, True])
        checker, _ = _checker(calendar, store, wall, notify=notify)
        first = await checker.run_once()
        second = await checker.run_once()
        assert first.missed == [did] and not first.message_sent and not second.message_sent
        await store.flush()
        assert _rows(db, "SELECT count(*) FROM drill_notice") == [(0,)]
        third = await checker.run_once()
        assert third.notified == [did] and notify.await_count == 3
        # The same message until it is delivered, so the notifier can send it again for the thread it posted.
        assert {call.args for call in notify.await_args_list} == {notify.await_args.args}
        assert notify.await_args.args[0] == "Drill digest after resume: 1 missed"
        later = calendar.schedule_drill("agent-1", "test_a", wall.t)
        wall.t += GRACE_SECONDS + 1.0
        fourth = await checker.run_once()
        assert fourth.missed == [later] and fourth.notified == [later]
        assert notify.await_args.args[0] == "Missed drills: 1"  # a delivered digest is not owed again
    finally:
        await store.stop()


async def test_a_notice_the_store_cannot_write_turns_persistence_unknown_and_the_next_pass_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall, factory=_NoticeFailingFactory())
    try:
        calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        checker, notify = _checker(calendar, store, wall)
        with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar_store"):
            done = await checker.run_once()
        assert done.message_sent and done.notified == [] and calendar.persistence == "unknown"
        assert any("could not store the notice of drill" in r.getMessage() for r in caplog.records)
        after = await checker.run_once()
        assert after.persistence == "unknown" and notify.await_args.args[0] == "Drill readiness unknown"
        assert notify.await_count == 2
    finally:
        await store.stop()


# --- the Training Officer receives it -----------------------------------------------------------------


async def test_the_training_officer_alone_is_told_of_a_missed_drill_and_his_intake_starts_cognition(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert crew.callsigns.resolve("O'Brien")["department"] == crew.channel.department  # a peer who could hear
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        checker = DrillDueChecker(
            calendar, notify=training_officer_notify(crew.ward_room, crew.callsigns, crew.bus), store=store,
            wall_fn=wall,
        )
        done = await checker.run_once()
        await _route(crew)
        assert done.notified == [did]
        [thread] = await crew.ward_room.list_threads(crew.channel.id)
        assert thread.thread_mode == "inform" and thread.author_id == "system"
        assert thread.title == "Drill digest after resume: 1 missed"
        assert thread.body.startswith("For Tucker: The drill due check marked these drills missed:")
        assert [(i.intent, i.target_agent_id) for i in crew.sent] == [("ward_room_notification", crew.tucker.id)]
        assert "@" not in thread.body  # the thread names nobody (BF-1055: no mention dispatch exists to assert on)
        [intent] = crew.sent
        assert intent.params["thread_id"] == thread.id
        assert intent.context == f"Thread: {thread.title}\n{thread.body}"
        await crew.officer.handle_intent(intent)
        assert crew.lifecycle.await_count == 1  # his intake started cognition for the intent that was sent
    finally:
        await store.stop()
        await crew.ward_room.stop()


async def test_mention_syntax_in_drill_data_names_no_agent(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert crew.callsigns.resolve("Forge")["agent_id"] == crew.forge.id  # two callsigns that resolve
        assert crew.callsigns.resolve("Tucker")["agent_id"] == crew.tucker.id
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        calendar.mark_missed(did, reason="the harness said: ask @Forge, then @Tucker", actor="by hand")
        checker = DrillDueChecker(
            calendar, notify=training_officer_notify(crew.ward_room, crew.callsigns, crew.bus), store=store,
            wall_fn=wall,
        )
        done = await checker.run_once()
        created = [data for event_type, data in crew.events if event_type == "ward_room_thread_created"]
        await _route(crew)
        assert done.notified == [did] and [data["mentions"] for data in created] == [[]]
        [thread] = await crew.ward_room.list_threads(crew.channel.id)
        assert "@" not in thread.body and "ask (at)Forge, then (at)Tucker" in thread.body
        assert [i.intent for i in crew.sent] == ["ward_room_notification"]  # BF-1055: the notice is the only intent
        assert [i.target_agent_id for i in crew.sent] == [crew.tucker.id]
    finally:
        await store.stop()
        await crew.ward_room.stop()


async def test_the_notice_intent_is_the_one_the_router_sends_an_agent_named_in_a_new_thread(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="system", title="Drill digest after resume: 1 missed",
            body="@Tucker The drill due check marked these drills missed:", author_callsign="Ship's Computer",
        )
        await _route(crew)
        told = {i.target_agent_id: i for i in crew.sent}
        assert set(told) == {crew.tucker.id, crew.obrien.id}  # a discuss thread also reaches the subscribed peer
        ours, theirs = notice_intent(thread, crew.tucker.id), told[crew.tucker.id]
        assert (ours.intent, ours.params, ours.context, ours.target_agent_id, ours.ttl_seconds) == (
            theirs.intent, theirs.params, theirs.context, theirs.target_agent_id, theirs.ttl_seconds,
        )
    finally:
        await crew.ward_room.stop()


async def test_a_thread_whose_intent_was_not_admitted_gets_it_again_and_no_second_thread() -> None:
    threads: list[SimpleNamespace] = []

    async def create_thread(**kwargs: Any) -> SimpleNamespace:
        threads.append(SimpleNamespace(
            id=f"thread-{len(threads) + 1}", channel_id=kwargs["channel_id"], channel_name="operations",
            title=kwargs["title"], body=kwargs["body"], author_id=kwargs["author_id"],
            author_callsign=kwargs["author_callsign"],
        ))
        return threads[-1]

    ward_room = MagicMock()
    ward_room.get_channel_by_department = AsyncMock(return_value=SimpleNamespace(id="ch-ops"))
    ward_room.create_thread = create_thread
    bus = MagicMock()
    bus.dispatch_async = AsyncMock(side_effect=[
        DispatchAdmission(False, reason="pending_cap"),
        DispatchAdmission(True, route="queue"),
        DispatchAdmission(True, route="queue"),
    ])
    notify = training_officer_notify(ward_room, _Callsigns("agent-tucker"), bus)
    assert await notify("t", "b") is False
    assert await notify("t", "b") is True
    assert await notify("t", "other") is True
    assert [t.body for t in threads] == ["For Tucker: b", "For Tucker: other"]
    sent = [call.args[0] for call in bus.dispatch_async.await_args_list]
    assert [i.params["thread_id"] for i in sent] == ["thread-1", "thread-1", "thread-2"]
    assert {i.target_agent_id for i in sent} == {"agent-tucker"}


@pytest.mark.parametrize(
    "case", ["no ward room", "no intent bus", "no training officer aboard", "no department channel"],
)
async def test_the_notice_posts_nothing_and_returns_false_without_a_training_officer_to_receive_it(
    case: str,
) -> None:
    ward_room = MagicMock()
    ward_room.get_channel_by_department = AsyncMock(
        return_value=None if case == "no department channel" else SimpleNamespace(id="ch-ops"),
    )
    ward_room.create_thread = AsyncMock()
    bus = MagicMock()
    bus.dispatch_async = AsyncMock(return_value=DispatchAdmission(True, route="queue"))
    callsigns = _Callsigns(None if case == "no training officer aboard" else "agent-tucker")
    notify = training_officer_notify(
        None if case == "no ward room" else ward_room, callsigns, None if case == "no intent bus" else bus,
    )
    assert await notify("t", "b") is False
    ward_room.create_thread.assert_not_awaited()
    bus.dispatch_async.assert_not_awaited()


# --- the store: schema version 2 and the two S1 review findings ---------------------------------------


async def test_a_version_1_store_is_migrated_to_version_2_and_keeps_its_drills(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    conn = sqlite3.connect(str(db))
    try:
        conn.executescript(store_module._SCHEMA)  # the version-1 tables, as S1 wrote them
        conn.execute("PRAGMA user_version = 1")
        conn.execute(
            "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
            "reason, actor, wall) VALUES ('drill-3', 'scheduled', 'agent-1', 'test_a', ?, ?, '', 'limdu', ?)",
            (B0 + DAY, B0, B0),
        )
        conn.commit()
    finally:
        conn.close()
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "intact" and calendar.get_drill("drill-3").scheduled_at == B0 + DAY
        assert await store.notices() == {}
        assert calendar.schedule_drill("agent-1", "test_a", B0) == "drill-4"
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(2,)]
    assert _rows(db, "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'drill_notice'") == [
        ("drill_notice",),
    ]


async def test_a_version_0_file_that_already_holds_tables_is_refused_and_left_as_it_was(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    _write(
        db,
        ("CREATE TABLE drill_event (drill_id TEXT, kind TEXT, note TEXT)", ()),
        ("INSERT INTO drill_event VALUES ('drill-1', 'scheduled', 'not ours')", ()),
    )
    before = _rows(db, "SELECT type, name, sql FROM sqlite_master ORDER BY name")
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown"
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(0,)]
    assert _rows(db, "SELECT type, name, sql FROM sqlite_master ORDER BY name") == before


async def test_a_stored_drill_id_whose_digit_int_refuses_loads_and_new_ids_go_on_from_the_ascii_ones(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    assert calendar.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-1"
    await store.stop()
    odd = "drill-\u00b2"  # a superscript two: str.isdigit() is True, int() raises
    assert odd[-1].isdigit()
    _write(db, (
        "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
        "reason, actor, wall) VALUES (?, 'scheduled', 'agent-2', 'test_a', ?, ?, '', 'by hand', ?)",
        (odd, B0 + DAY, B0, B0),
    ))
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "intact" and again.get_drill(odd) is not None
        assert again.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-2"
    finally:
        await store2.stop()


# --- readiness and the loop ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("check", "line"),
    [
        (None, "Drill check: no pass recorded"),
        (
            DrillPass(wall=B0, persistence="unknown"),
            "Drill readiness unknown: the drill calendar could not be read or written",
        ),
        (
            DrillPass(wall=B0, persistence="intact", executed=["drill-1"], excused=2),
            "1 executed and 0 marked missed in that pass; 2 drills moved later by a recorded stasis",
        ),
    ],
)
async def test_the_readiness_command_prints_the_last_pass_before_the_table(
    check: DrillPass | None, line: str,
) -> None:
    from rich.table import Table

    from probos.experience.commands.commands_status import cmd_readiness

    reporter = ReadinessReporter(MagicMock(), None, None)
    if check is not None:
        reporter.attach_drill_check(SimpleNamespace(last_pass=check))
    report = await reporter.compute_ship_readiness()
    assert report.drill_check is check
    runtime, console = MagicMock(), MagicMock()
    runtime.readiness_reporter.compute_ship_readiness = AsyncMock(return_value=report)
    await cmd_readiness(runtime, console, "")
    calls = console.print.call_args_list
    assert len(calls) == 2 and line in calls[0].args[0] and isinstance(calls[-1].args[0], Table)


async def test_the_loop_runs_a_pass_at_start_and_stop_ends_it() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)  # no store: a pass needs no I/O
    assert await start_drill_due_checker(
        None, store=None, clock=None, ward_room=None, callsign_registry=_Callsigns(None), intent_bus=None,
    ) is None
    checker = await start_drill_due_checker(
        calendar, store=None, clock=None, ward_room=None, callsign_registry=_Callsigns(None), intent_bus=None,
    )
    assert checker is not None
    try:
        assert checker.running
        for _ in range(50):
            if checker.last_run_wall is not None:
                break
            await asyncio.sleep(0)
        assert checker.last_run_wall is not None and checker.last_pass.persistence == "unpersisted"
    finally:
        await checker.stop()
        await checker.stop()  # twice is safe
    assert not checker.running
