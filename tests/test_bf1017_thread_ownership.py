"""BF-1017 S3 (#1909): a divergence advisory keeps its Ward Room thread, and its updates are posts in it.

``check_divergence`` writes the standing record at a raise and gives an update the thread of the record it
replaces. ``WardRoomRouter.post_bridge_alert`` posts a new alert as a thread and an update as a post in its thread,
and returns a thread id, the empty string or None. With a string, ``record_divergence_post`` keeps the record;
with a report of None while the raise's record is the key's record, it restores what the raise replaced.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.ward_room import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_bf1009_records_history_alert import _EventLog, _real_router
from tests.test_bf1017_divergence_standing import KEY_AK, ROWS_1909, _Clock, _detection

TITLE = "[ADVISORY] Cross-Department Divergence"
_GATE_WAIT = 5.0  # seconds a test waits on the gate double before it fails
UPDATE_FROM_013 = " [update: similarity was 0.13 at the last raise]"
UPDATE_FROM_040 = " [update: similarity was 0.40 at the last raise]"


class _WardRoom:
    """The Ward Room calls the router makes, in memory; a test switches failures on."""

    def __init__(self) -> None:
        self.threads: dict[str, dict[str, Any]] = {}
        self.posts: list[dict[str, Any]] = []
        self.post_error: Exception | None = None  # create_post raises it
        self.post_stores_first = False  # create_post stores the post before it raises post_error
        self.count_error: Exception | None = None  # count_posts_by_author raises it
        self.thread_error: Exception | None = None  # create_thread stores the thread, then raises it
        self.thread_entered: asyncio.Event | None = None
        self.thread_gate: asyncio.Event | None = None

    async def get_channel_by_type(self, channel_type: str) -> Any:
        return SimpleNamespace(id=f"{channel_type}-channel")

    async def get_channel_by_department(self, department: str) -> Any:
        return SimpleNamespace(id=f"{department}-channel")

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.thread_entered is not None:
            self.thread_entered.set()
        if self.thread_gate is not None:
            await self.thread_gate.wait()
        thread_id = f"thread-{len(self.threads) + 1}"
        self.threads[thread_id] = {**kwargs, "id": thread_id, "locked": False, "created_at": time.time()}
        if self.thread_error is not None:
            raise self.thread_error
        return SimpleNamespace(id=thread_id)

    async def list_threads(self, channel_id: str) -> list[Any]:
        return [SimpleNamespace(**t) for t in self.threads.values() if t["channel_id"] == channel_id]

    async def count_posts_by_author(self, thread_id: str, author_id: str) -> int:
        if self.count_error is not None:
            raise self.count_error
        return sum(1 for p in self.posts if p["thread_id"] == thread_id and p["author_id"] == author_id)

    async def create_post(
        self, thread_id: str, author_id: str, body: str, parent_id: str | None = None, author_callsign: str = ""
    ) -> Any:
        thread = self.threads.get(thread_id)
        if thread is None:
            raise ValueError(f"Thread {thread_id} not found")
        if thread["locked"]:
            raise ValueError("Thread is locked")
        if self.post_error is not None and not self.post_stores_first:
            raise self.post_error
        self.posts.append(
            {
                "thread_id": thread_id,
                "author_id": author_id,
                "body": body,
                "author_callsign": author_callsign,
                "parent_id": parent_id,
            }
        )
        if self.post_error is not None:
            raise self.post_error
        return SimpleNamespace(id=f"post-{len(self.posts)}")


class _ScriptedRouter:
    """``post_bridge_alert`` answers from a script: an exception is raised, a value is returned."""

    def __init__(self, *answers: Any) -> None:
        self.answers = list(answers)
        self.posted: list[BridgeAlert] = []

    async def post_bridge_alert(self, alert: BridgeAlert) -> str | None:
        self.posted.append(alert)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def _no_event(event_type: Any, data: dict[str, Any]) -> None:
    """The real Ward Room's event sink; these tests read the store."""


@contextlib.asynccontextmanager
async def _real_ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=_no_event)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


def _router(ward_room: Any) -> tuple[WardRoomRouter, _EventLog, list[dict[str, Any]]]:
    event_log = _EventLog()
    notified: list[dict[str, Any]] = []
    return _real_router(ward_room, event_log, notified), event_log, notified


def _loop(service: BridgeAlertService, router: Any) -> Any:
    from probos.proactive import ProactiveCognitiveLoop

    loop = ProactiveCognitiveLoop(interval=60, cooldown=60)
    loop.set_runtime(SimpleNamespace(bridge_alerts=service, ward_room_router=router))
    return loop


def _ak(similarity: float) -> dict[str, Any]:
    return _detection(("Anvil", "Keiko"), similarity)


def _service(clock: _Clock, **kwargs: Any) -> BridgeAlertService:
    kwargs.setdefault("cooldown_seconds", 1.0)
    return BridgeAlertService(clock=clock, **kwargs)


def _raise(service: BridgeAlertService, detection: dict[str, Any]) -> BridgeAlert:
    [alert] = service.check_divergence(detection)
    return alert


def _alert(thread_id: str | None = None, detail: str = "the advisory") -> BridgeAlert:
    return BridgeAlert(
        id="divergence-1",
        severity=AlertSeverity.ADVISORY,
        source="notebook_monitor",
        alert_type="divergence_detected",
        title="Cross-Department Divergence",
        detail=detail,
        department=None,
        dedup_key=KEY_AK,
        thread_id=thread_id,
    )


async def _ship_threads(ward_room: WardRoomService) -> list[Any]:
    ship = await ward_room.get_channel_by_type("ship")
    assert ship is not None
    return await ward_room.list_threads(ship.id)


async def _captain_posts(ward_room: WardRoomService, thread_id: str) -> list[str]:
    posts = await ward_room.get_posts_by_author("Ship's Computer", limit=20, thread_id=thread_id)
    return [p["body"] for p in posts]


# ---------------------------------------------------------------- the router


async def test_router_a_new_alert_opens_a_thread_and_returns_its_id() -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)

    assert await router.post_bridge_alert(_alert()) == "thread-1"
    assert await router.deliver_bridge_alert(_alert()) is True

    assert [(t["title"], t["thread_mode"]) for t in ward_room.threads.values()] == [(TITLE, "inform")] * 2
    assert ward_room.posts == []
    assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_router_an_update_is_a_post_in_its_thread() -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())

    assert await router.post_bridge_alert(_alert(first, "the update")) == first

    assert list(ward_room.threads) == [first]
    assert ward_room.posts == [
        {
            "thread_id": first,
            "author_id": "captain",
            "body": "the update",
            "author_callsign": "Ship's Computer",
            "parent_id": None,
        }
    ]
    assert (len(notified), len(event_log.rows)) == (2, 2)


@pytest.mark.parametrize("refusal", ["missing", "locked"])
async def test_router_a_thread_that_refuses_the_update_gives_way_to_a_new_thread(refusal: str) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    ward_room.threads[first]["locked"] = refusal == "locked"
    target = first if refusal == "locked" else "thread-gone"

    assert await router.post_bridge_alert(_alert(target, "the update")) == "thread-2"

    assert ward_room.threads["thread-2"]["body"] == "the update"
    assert ward_room.posts == []
    assert (len(notified), len(event_log.rows)) == (2, 2)


@pytest.mark.parametrize(
    "error",
    [RuntimeError("the post-created listener failed"), ValueError("a check after the commit failed")],
    ids=["runtime_error", "value_error"],
)
async def test_router_an_update_stored_before_its_post_raised_counts_as_posted(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    ward_room.post_error, ward_room.post_stores_first = error, True
    caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

    assert await router.post_bridge_alert(_alert(first, "the update")) == first

    assert ([p["body"] for p in ward_room.posts], list(ward_room.threads)) == (["the update"], [first])
    assert (len(notified), len(event_log.rows)) == (2, 2)
    assert any(
        r.name == "probos.ward_room_router" and "create_post raised after its commit" in r.getMessage()
        for r in caplog.records
    )


@pytest.mark.parametrize("failure", ["post", "count"])
async def test_router_an_update_that_fails_posts_nothing(failure: str) -> None:
    ward_room = _WardRoom()
    router, event_log, notified = _router(ward_room)
    first = await router.post_bridge_alert(_alert())
    if failure == "post":
        ward_room.post_error = RuntimeError("database is locked")
    else:
        ward_room.count_error = RuntimeError("database is locked")

    assert await router.post_bridge_alert(_alert(first, "the update")) is None
    assert await router.deliver_bridge_alert(_alert(first, "the update")) is False

    assert (ward_room.posts, list(ward_room.threads)) == ([], [first])
    assert (len(notified), len(event_log.rows)) == (1, 1)


async def test_router_a_thread_stored_before_create_thread_raised_returns_its_id() -> None:
    ward_room = _WardRoom()
    ward_room.thread_error = RuntimeError("the thread-created listener failed")
    router, event_log, notified = _router(ward_room)

    assert await router.post_bridge_alert(_alert()) == "thread-1"
    assert (len(notified), len(event_log.rows)) == (1, 1)


@pytest.mark.parametrize("returned", [None, SimpleNamespace()], ids=["none", "no_id"])
async def test_router_a_created_thread_without_a_readable_id_counts_as_posted_with_no_thread(
    returned: Any, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    ward_room = _WardRoom()
    create_thread = ward_room.create_thread

    async def _returns_no_id(**kwargs: Any) -> Any:
        await create_thread(**kwargs)
        return returned

    monkeypatch.setattr(ward_room, "create_thread", _returns_no_id)
    router, event_log, notified = _router(ward_room)
    caplog.set_level(logging.WARNING, logger="probos.ward_room_router")

    assert await router.post_bridge_alert(_alert()) == ""
    assert await router.deliver_bridge_alert(_alert()) is True

    assert (len(ward_room.threads), ward_room.posts) == (2, [])
    assert (len(notified), len(event_log.rows)) == (2, 2)
    assert any(
        r.name == "probos.ward_room_router" and "no readable thread id" in r.getMessage() for r in caplog.records
    )


# ---------------------------------------------------------------- the service


@pytest.mark.parametrize("reason", ["similarity", "departments", "standing"])
def test_service_an_update_carries_the_thread_of_its_advisory(reason: str) -> None:
    clock = _Clock()
    service = _service(clock, divergence_standing_period=1000.0)
    first = _raise(service, _ak(0.13))
    assert first.thread_id is None
    service.record_divergence_post(first, "thread-1")
    clock.advance(600.0)
    if reason == "standing":
        assert service.check_divergence(_ak(0.13)) == []
        clock.advance(400.0)
        detection = _ak(0.13)
    elif reason == "departments":
        detection = _detection(("Anvil", "Keiko"), 0.13, ["engineering", "science"])
    else:
        detection = _ak(0.40)

    update = _raise(service, detection)

    assert update.thread_id == "thread-1"
    assert "[update" in update.detail


def test_service_a_first_raise_that_was_not_posted_leaves_no_record() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), None)
    clock.advance(10.0)

    again = _raise(service, _ak(0.13))

    assert (again.thread_id, "[update" in again.detail) == (None, False)


def test_service_an_update_that_was_not_posted_puts_back_the_record_it_replaced() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    service.record_divergence_post(_raise(service, _ak(0.40)), None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)
    service.record_divergence_post(retry, "thread-1")
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.40)) == []


def test_service_a_lapsed_advisory_opens_a_new_thread() -> None:
    clock = _Clock()
    service = _service(clock, divergence_standing_period=1000.0)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(1000.0)

    again = _raise(service, _ak(0.13))

    assert (again.thread_id, "[update" in again.detail) == (None, False)


@pytest.mark.parametrize("posted", [True, False], ids=["posted", "not_posted"])
def test_service_a_key_marked_done_while_its_update_is_awaited_keeps_no_record(posted: bool) -> None:
    clock = _Clock()
    service = _service(clock, resolve_clean_period=100.0)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    update = _raise(service, _ak(0.40))
    service.resolve_alert(KEY_AK)
    service.record_divergence_post(update, "thread-1" if posted else None)
    clock.advance(101.0)

    recurrence = _raise(service, _ak(0.40))

    assert (recurrence.thread_id, "[update" in recurrence.detail) == (None, False)


def test_service_a_report_for_an_alert_without_an_entry_changes_nothing() -> None:
    clock = _Clock()
    service = _service(clock)
    first = _raise(service, _ak(0.13))
    service.record_divergence_post(first, "thread-1")
    service.record_divergence_post(first, None)  # reported before
    service.record_divergence_post(dataclasses.replace(first, id="not-raised"), None)
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.13)) == []
    clock.advance(10.0)

    update = _raise(service, _ak(0.40))

    assert update.thread_id == "thread-1"


def test_service_a_post_reported_with_an_empty_thread_id_keeps_the_record_without_a_thread() -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "")
    clock.advance(10.0)
    assert service.check_divergence(_ak(0.13)) == []
    clock.advance(10.0)

    update = _raise(service, _ak(0.40))

    assert (update.thread_id, update.detail.endswith(UPDATE_FROM_013)) == (None, True)


@pytest.mark.parametrize("order", ["earlier_first", "later_first"])
def test_service_two_unposted_updates_put_back_the_posted_record_in_either_report_order(order: str) -> None:
    clock = _Clock()
    service = _service(clock)
    service.record_divergence_post(_raise(service, _ak(0.13)), "thread-1")
    clock.advance(10.0)
    earlier = _raise(service, _ak(0.40))
    clock.advance(10.0)
    later = _raise(service, _ak(0.70))
    for update in [earlier, later] if order == "earlier_first" else [later, earlier]:
        service.record_divergence_post(update, None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    assert (retry.thread_id, retry.detail.endswith(UPDATE_FROM_013)) == ("thread-1", True)


@pytest.mark.parametrize("first_report", ["thread-1", None], ids=["first_posted", "first_not_posted"])
def test_service_an_unposted_update_raised_while_the_first_post_waits_follows_the_first_report(
    first_report: str | None,
) -> None:
    clock = _Clock()
    service = _service(clock)
    first = _raise(service, _ak(0.13))
    clock.advance(10.0)
    update = _raise(service, _ak(0.40))
    assert update.thread_id is None  # D9: the first raise's record had no thread yet
    service.record_divergence_post(first, first_report)
    service.record_divergence_post(update, None)
    clock.advance(10.0)

    retry = _raise(service, _ak(0.40))

    expected = ("thread-1", True) if first_report else (None, False)
    assert (retry.thread_id, "[update" in retry.detail) == expected


def test_service_thread_id_is_the_last_field_of_bridge_alert() -> None:
    last = dataclasses.fields(BridgeAlert)[-1]
    assert (last.name, last.default) == ("thread_id", None)


# ---------------------------------------------------------------- through the proactive loop


async def test_loop_an_update_is_a_post_in_the_first_thread(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.40))

        threads = await _ship_threads(ward_room)
        assert [t.title for t in threads] == [TITLE]
        bodies = await _captain_posts(ward_room, threads[0].id)
        assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
        assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_loop_after_a_failed_first_post_an_unmuted_detection_past_the_cooldown_opens_the_advisory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        create_thread = ward_room.create_thread
        failures = [RuntimeError("database is locked")]

        async def _fails_first(**kwargs: Any) -> Any:
            if failures:
                raise failures.pop()
            return await create_thread(**kwargs)

        monkeypatch.setattr(ward_room, "create_thread", _fails_first)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        clock.advance(100.0)
        await loop._emit_divergence_bridge_alert(_ak(0.13))  # inside the 300 s cooldown
        assert await _ship_threads(ward_room) == []
        clock.advance(300.0)
        await loop._emit_divergence_bridge_alert(_ak(0.13))

        threads = await _ship_threads(ward_room)
        assert [t.title for t in threads] == [TITLE]
        assert "[update" not in threads[0].body
        assert (len(notified), len(event_log.rows)) == (1, 1)


async def test_loop_a_locked_thread_moves_the_advisory_to_a_new_thread(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)

        await loop._emit_divergence_bridge_alert(_ak(0.13))
        [first] = await _ship_threads(ward_room)
        await ward_room.update_thread(first.id, locked=True)
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.40))
        clock.advance(400.0)
        await loop._emit_divergence_bridge_alert(_ak(0.70))

        threads = await _ship_threads(ward_room)
        [second] = [t for t in threads if t.id != first.id]
        assert len(threads) == 2
        assert second.body.endswith(UPDATE_FROM_013)
        assert await _captain_posts(ward_room, first.id) == []
        bodies = await _captain_posts(ward_room, second.id)
        assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_040)
        assert (len(notified), len(event_log.rows)) == (3, 3)


async def test_loop_a_repeat_that_the_standing_rule_holds_while_the_first_post_is_awaited_opens_no_thread() -> None:
    clock = _Clock()
    ward_room = _WardRoom()
    ward_room.thread_entered, ward_room.thread_gate = asyncio.Event(), asyncio.Event()
    router, _, _ = _router(ward_room)
    loop = _loop(BridgeAlertService(cooldown_seconds=0.0, clock=clock), router)

    first = asyncio.create_task(loop._emit_divergence_bridge_alert(_ak(0.13)))
    try:
        await asyncio.wait_for(ward_room.thread_entered.wait(), timeout=_GATE_WAIT)
        clock.advance(10.0)
        # A detection that opened a second thread would wait at the gate too: it fails here as a timeout, not a hang.
        await asyncio.wait_for(loop._emit_divergence_bridge_alert(_ak(0.13)), timeout=_GATE_WAIT)
    finally:
        ward_room.thread_gate.set()
    await first
    assert list(ward_room.threads) == ["thread-1"]
    clock.advance(10.0)
    await loop._emit_divergence_bridge_alert(_ak(0.40))

    assert ([p["thread_id"] for p in ward_room.posts], list(ward_room.threads)) == (["thread-1"], ["thread-1"])


async def test_loop_the_1909_rows_open_three_threads_and_an_update_is_a_post(tmp_path: Path) -> None:
    async with _real_ward_room(tmp_path) as ward_room:
        clock = _Clock()
        router, event_log, notified = _router(ward_room)
        loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
        start = clock()
        for offset, agents, similarity in ROWS_1909:
            clock.advance(start + offset - clock())
            await loop._emit_divergence_bridge_alert(_detection(agents, similarity))
        clock.advance(start + 18100.0 - clock())
        await loop._emit_divergence_bridge_alert(_ak(0.40))

        threads = await _ship_threads(ward_room)
        assert len(threads) == 3
        [anvil_keiko] = [t for t in threads if t.body.startswith("Anvil, Keiko from ")]
        for thread in threads:
            bodies = await _captain_posts(ward_room, thread.id)
            if thread.id == anvil_keiko.id:
                assert len(bodies) == 1 and bodies[0].endswith(UPDATE_FROM_013)
            else:
                assert bodies == []
        assert (len(notified), len(event_log.rows)) == (4, 4)


async def test_loop_a_raising_post_undoes_the_record_and_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    clock = _Clock()
    router = _ScriptedRouter(RuntimeError("the channel lookup failed"), "thread-1", "thread-1")
    loop = _loop(BridgeAlertService(cooldown_seconds=300.0, clock=clock), router)
    caplog.set_level(logging.WARNING, logger="probos.proactive")

    await loop._emit_divergence_bridge_alert(_ak(0.13))
    clock.advance(400.0)
    await loop._emit_divergence_bridge_alert(_ak(0.13))
    clock.advance(400.0)
    await loop._emit_divergence_bridge_alert(_ak(0.40))

    assert [(a.thread_id, "[update" in a.detail) for a in router.posted] == [
        (None, False),
        (None, False),
        ("thread-1", True),
    ]
    assert any(
        r.name == "probos.proactive"
        and r.levelno == logging.WARNING
        and "Divergence bridge alert delivery failed" in r.getMessage()
        for r in caplog.records
    )
