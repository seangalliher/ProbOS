"""#1969 and #2089 (follow-ups of BF-1009 and BF-1017): a Ward Room write returns once its commit completed.

``ThreadManager.create_thread`` and ``MessageStore.create_post`` run their steps after the commit under one guard that
logs and degrades an ``Exception``; a cancellation propagates. ``WardRoomRouter.post_bridge_alert`` counts a return as
posted and an ``Exception`` as not posted, with no thread lookup and no post count. The records-history alert keeps
one ring-log entry per key until ``resolve_alert`` (#1969 F2), and a read of an unlocked repository leaves its index
as it was (#1969 F6). Every Ward Room here is a real ``WardRoomService`` on a database under ``tmp_path``, and every
repository a temporary one with git isolated from the host's configuration; no test waits on a clock.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from probos.events import EventType
from probos.knowledge.records_git_reading import read_records_git
from probos.ward_room import WardRoomService
from tests.test_bf1009_records_history_alert import (
    STOPPED,
    _Clock,
    _EventLog,
    _real_router,
    _records,
    _store,
    _watch,
)
from tests.test_bf1017_thread_ownership import TITLE, _alert, _captain_posts, _ship_threads
from tests.test_bf957_records_git_signal import _git, _isolate_git, _plant_lock

BODY = "the aft coolant loop pressure keeps rising past the evening watch limit"  # test value
STORE_LOGGERS = {"thread": "probos.ward_room.threads", "post": "probos.ward_room.messages"}
STORED_AFTER_A_FAILED_STEP = "is stored; a step after its commit failed"
ROUTER_LOGGER = "probos.ward_room_router"


class _Emit:
    """The Ward Room's event sink. It records each event type and raises ``error`` for the types in ``failing``."""

    def __init__(self) -> None:
        self.failing: set[Any] = set()
        self.error: BaseException = RuntimeError("a listener failed")
        self.seen: list[Any] = []

    def __call__(self, event_type: Any, data: dict[str, Any]) -> None:
        self.seen.append(event_type)
        if event_type in self.failing:
            raise self.error


@pytest.fixture(autouse=True)
def _hermetic_git(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    _isolate_git(monkeypatch, tmp_path_factory.mktemp("issue1969-git-home"))


@contextlib.asynccontextmanager
async def _ward_room(tmp_path: Path, emit: _Emit) -> AsyncIterator[WardRoomService]:
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=emit)
    await ward_room.start()
    try:
        yield ward_room
    finally:
        await ward_room.stop()


async def _ship_id(ward_room: WardRoomService) -> str:
    ship = await ward_room.get_channel_by_type("ship")
    assert ship is not None
    return ship.id


# ---------------------------------------------------------------- the store's receipt


@pytest.mark.parametrize(
    ("entry", "event"),
    [
        ("thread", EventType.WARD_ROOM_THREAD_CREATED),
        ("thread", EventType.PEER_REPETITION_DETECTED),
        ("post", EventType.WARD_ROOM_POST_CREATED),
        ("post", EventType.PEER_REPETITION_DETECTED),
    ],
    ids=["thread-created", "thread-peer", "post-created", "post-peer"],
)
async def test_a_raise_after_the_commit_returns_the_stored_row(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, entry: str, event: Any
) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        ship_id = await _ship_id(ward_room)
        first = await ward_room.create_thread(ship_id, "agent-a", "first", BODY)
        emit.seen.clear()
        emit.failing = {event}
        caplog.set_level(logging.WARNING, logger=STORE_LOGGERS[entry])

        if entry == "thread":  # agent-b repeats agent-a's body: a peer match
            row = await ward_room.create_thread(ship_id, "agent-b", "second", BODY)
            assert row.id in {t.id for t in await ward_room.list_threads(ship_id)}
        else:
            row = await ward_room.create_post(first.id, "agent-b", BODY)
            assert await ward_room.get_post(row.id) is not None

        assert event in emit.seen  # premise: the step that raised ran after the commit
        assert any(
            r.name == STORE_LOGGERS[entry] and STORED_AFTER_A_FAILED_STEP in r.getMessage() and row.id in r.getMessage()
            for r in caplog.records
        )


async def test_a_cancellation_after_the_commit_propagates_and_the_thread_is_stored(tmp_path: Path) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        ship_id = await _ship_id(ward_room)
        emit.failing, emit.error = {EventType.WARD_ROOM_THREAD_CREATED}, asyncio.CancelledError()

        with pytest.raises(asyncio.CancelledError):
            await ward_room.create_thread(ship_id, "agent-a", "cancelled after its commit", BODY)

        titles = [t.title for t in await ward_room.list_threads(ship_id)]
        assert titles.count("cancelled after its commit") == 1


# ---------------------------------------------------------------- the router reads the receipt


async def test_router_a_thread_whose_event_raises_after_the_commit_returns_its_own_id(tmp_path: Path) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        earlier = await router.post_bridge_alert(_alert())  # another advisory's thread, with the same title
        emit.failing = {EventType.WARD_ROOM_THREAD_CREATED}

        returned = await router.post_bridge_alert(_alert(detail="the second advisory"))

        threads = {t.id: t.body for t in await _ship_threads(ward_room) if t.title == TITLE}
        assert earlier in threads and returned in threads and returned != earlier
        assert threads[returned] == "the second advisory"
        assert (len(notified), len(event_log.rows)) == (2, 2)


@pytest.mark.parametrize(
    "error",
    [RuntimeError("the post-created listener failed"), ValueError("a check after the commit failed")],
    ids=["runtime_error", "value_error"],
)
async def test_router_an_update_whose_event_raises_after_the_commit_is_one_post_in_its_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    emit = _Emit()
    async with _ward_room(tmp_path, emit) as ward_room:
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        first = await router.post_bridge_alert(_alert())
        assert first  # premise: the advisory's thread
        emit.failing, emit.error = {EventType.WARD_ROOM_POST_CREATED}, error

        async def _no_count(*args: Any, **kwargs: Any) -> int:
            raise AssertionError("the router counts no posts")

        monkeypatch.setattr(ward_room, "count_posts_by_author", _no_count)

        assert await router.post_bridge_alert(_alert(first, "the update")) == first

        assert [t.id for t in await _ship_threads(ward_room) if t.title == TITLE] == [first]
        assert await _captain_posts(ward_room, first) == ["the update"]
        assert (len(notified), len(event_log.rows)) == (2, 2)


async def test_router_an_id_read_that_raises_counts_as_posted_with_no_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async with _ward_room(tmp_path, _Emit()) as ward_room:
        create_thread = ward_room.create_thread

        class _Unreadable:
            @property
            def id(self) -> str:
                raise RuntimeError("the id cannot be read")

        async def _returns_unreadable(**kwargs: Any) -> Any:
            await create_thread(**kwargs)
            return _Unreadable()

        monkeypatch.setattr(ward_room, "create_thread", _returns_unreadable)
        event_log, notified = _EventLog(), []
        router = _real_router(ward_room, event_log, notified)
        caplog.set_level(logging.WARNING, logger=ROUTER_LOGGER)

        assert await router.post_bridge_alert(_alert()) == ""

        assert [t.title for t in await _ship_threads(ward_room)].count(TITLE) == 1
        assert (len(notified), len(event_log.rows)) == (1, 1)
        assert any(r.name == ROUTER_LOGGER and "no readable thread id" in r.getMessage() for r in caplog.records)


# ---------------------------------------------------------------- the records-history alert


async def test_a_delivery_refused_across_rechecks_keeps_one_ring_log_entry(tmp_path: Path) -> None:
    repo = (await _store(tmp_path)).repo_path
    _plant_lock(repo)
    clock = _Clock()
    watch, service, delivered = _watch(tmp_path, _records(tmp_path), clock)

    for _ in range(3):  # the router refused the post at three rechecks
        delivered.refuse_next = True
        await watch.recheck()
        clock.advance(600.0)  # past the 300 s cooldown
    assert [a.dedup_key for a in service.get_recent_alerts()] == [STOPPED]

    await watch.recheck()  # accepted
    assert watch.raised_key == STOPPED
    assert [a.id for a in service.get_recent_alerts()] == [a.id for a in delivered]

    service.resolve_alert(STOPPED)  # the Captain marks it done; a later build of the key is a new entry
    clock.advance(4000.0)  # past the 3600 s clean period, counted from the last detection
    assert watch.last_reading is not None
    [again] = service.check_records_history(watch.last_reading)
    assert [a.id for a in service.get_recent_alerts()] == [delivered[0].id, again.id]


async def test_a_read_of_an_unlocked_repository_leaves_its_index_unchanged(tmp_path: Path) -> None:
    repo = (await _store(tmp_path)).repo_path
    tracked = repo / "reports" / "tracked.md"
    tracked.parent.mkdir(parents=True, exist_ok=True)
    tracked.write_text("kept\n", encoding="utf-8")
    _git(repo, "add", "reports/tracked.md")
    _git(repo, "commit", "-m", "a tracked file")
    later = tracked.stat().st_mtime_ns + 5_000_000_000
    os.utime(tracked, ns=(later, later))  # the same content with a newer time: git status would refresh the entry
    index = repo / ".git" / "index"
    assert not (repo / ".git" / "index.lock").exists()  # premise: no lock masks an index write
    before = (index.read_bytes(), index.stat().st_mtime_ns)

    reading = read_records_git(repo, _records(tmp_path))

    assert reading.complete  # premise: both git commands ran
    assert (index.read_bytes(), index.stat().st_mtime_ns) == before
