"""AD-1393 S2b (#1973): recording coverage, reply share and latency to the Captain, served on the journal router.

A real ``WardRoomService`` and a real ``CognitiveJournal`` on ``tmp_path``; Ward Room rows with chosen times are written
through a second connection, because the service stamps ``created_at`` with the clock. The route runs through httpx's
ASGI transport in the test's own loop. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_metrics import (
    DAY_SECONDS,
    MAX_LATENCY_ROWS,
    NOT_CREW_AUTHORS,
    captain_post_latency,
    coverage,
    direct_message_latency,
    latency_summary,
    reply_share,
)
from probos.cognitive.cycle_cause import CycleCause
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.ward_room import WardRoomService
from probos.ward_room.threads import ThreadManager

ROUTE = "/api/journal/crew-attention/conversation"
BASE = 1000 * DAY_SECONDS  # the start of UTC day 1000
POST = "INSERT INTO posts (id, thread_id, author_id, body, created_at, deleted) VALUES (?, ?, ?, '', ?, ?)"
THREAD = "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity) VALUES (?, 'c', ?, '', '', ?, ?)"
VOTE = "INSERT INTO endorsements (id, target_id, target_type, voter_id, direction, created_at) VALUES (?, ?, 'post', ?, ?, 0)"


@asynccontextmanager
async def _ward_room(tmp_path: Path) -> AsyncIterator[WardRoomService]:
    service = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await service.start()
    try:
        yield service
    finally:
        await service.stop()


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any, ward_room: Any) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(cognitive_journal=journal, ward_room=ward_room)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _write(tmp_path: Path, sql: str, rows: list[tuple[Any, ...]]) -> None:
    async with aiosqlite.connect(str(tmp_path / "ward_room.db")) as db:
        await db.executemany(sql, rows)
        await db.commit()


async def _spoken(ward_room: WardRoomService, since: float = BASE, until: float = BASE + 2 * DAY_SECONDS) -> Any:
    return await ward_room.get_conversation_counts(since, until, not_crew=NOT_CREW_AUTHORS, limit=MAX_LATENCY_ROWS)


async def _dm_cycle(journal: CognitiveJournal, cycle_id: str, *, started_at: float, created_at: float,
                    sub_kind: str = "dm") -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id="a1", agent_type="crew",
        cause=CycleCause(cause="priority", sub_kind=sub_kind, intent_created_at=created_at),
        started_at=started_at, ended_at=started_at + 4.0, outcome="answered",
    )


async def _recorded(journal: CognitiveJournal, post_id: str, kind: str, at: float) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id="", thread_id="t", parent_id="", author_id="a1", created_at=at,
    ))


class _RaisingWardRoomDb:
    def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: posts")


class _RaisingJournalDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: cycle_posts")


# -- A: the pure report ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("values", "expected"), [
    ([10.0, 1.0, 9.0, 2.0, 8.0, 3.0, 7.0, 4.0, 6.0, 5.0], {"count": 10, "median": 5.0, "p90": 9.0, "max": 10.0}),
    ([], {"count": 0, "median": None, "p90": None, "max": None}),
])
def test_latency_summary_takes_the_nearest_rank_median_and_p90(values: list[float], expected: dict[str, Any]) -> None:
    assert latency_summary(values) == expected


def test_coverage_lines_up_days_and_kinds_and_divides_recorded_by_ward_room() -> None:
    spoken = {"posts_by_day": [{"day": 1000, "count": 4}, {"day": 1001, "count": 2}],
              "threads_by_day": [{"day": 1000, "count": 1}]}
    recorded = {"recorded_by_day": [{"day": 1000, "kind": "post", "count": 3}, {"day": 1000, "kind": "thread", "count": 1},
                                    {"day": 1001, "kind": "post", "count": 2}, {"day": 1002, "kind": "odd", "count": 1}]}
    report = coverage(spoken, recorded)
    assert report["available"] is True
    assert [day["day_start"] for day in report["days"]] == [BASE, BASE + DAY_SECONDS, BASE + 2 * DAY_SECONDS]
    first, second, third = report["days"]
    assert (first["post_coverage"], first["thread_coverage"]) == (0.75, 1.0)
    assert (second["post_coverage"], second["thread_coverage"]) == (1.0, None)
    assert third["recorded_other"] == 1 and third["post_coverage"] is None
    assert report["totals"]["ward_room_posts"] == 6 and report["totals"]["post_coverage"] == 0.8333


@pytest.mark.parametrize("missing", ["spoken", "recorded"])
def test_coverage_without_either_store_is_unavailable(missing: str) -> None:
    counts = {"posts_by_day": [], "threads_by_day": [], "recorded_by_day": []}
    spoken, recorded = (None, counts) if missing == "spoken" else (counts, None)
    assert coverage(spoken, recorded) == {"available": False}


def test_reply_share_leaves_out_non_crew_authors_and_ranks_the_top_three() -> None:
    report = reply_share([
        {"author_id": "captain", "replies": 50}, {"author_id": "system", "replies": 9}, {"author_id": "", "replies": 3},
        {"author_id": "b", "replies": 4}, {"author_id": "a", "replies": 4}, {"author_id": "c", "replies": 1},
        {"author_id": "d", "replies": 1},
    ])
    assert report["total"] == 10 and report["authors"] == 4 and report["top3_share"] == 0.9
    assert [agent["author_id"] for agent in report["agents"]] == ["a", "b", "c", "d"]
    assert report["agents"][0]["share"] == 0.4


def test_captain_post_latency_counts_answered_unanswered_and_endorsed() -> None:
    report = captain_post_latency([
        {"kind": "post", "thread_id": "t1", "created_at": 100.0, "first_reply_at": 130.0, "first_endorsed_at": 160.0},
        {"kind": "thread", "thread_id": "t2", "created_at": 200.0, "first_reply_at": 210.0, "first_endorsed_at": None},
        {"kind": "post", "thread_id": "t3", "created_at": 300.0, "first_reply_at": None, "first_endorsed_at": None},
    ])
    assert (report["posts"], report["answered"], report["unanswered"], report["capped"]) == (3, 2, 1, False)
    assert report["first_reply_s"] == {"count": 2, "median": 10.0, "p90": 30.0, "max": 30.0}
    assert report["first_endorsed_reply_s"]["count"] == 1 and report["first_endorsed_reply_s"]["max"] == 60.0


def test_direct_message_latency_takes_duration_and_queue_wait() -> None:
    report = direct_message_latency([
        {"started_at": 110.0, "ended_at": 130.0, "intent_created_at": 100.0},
        {"started_at": 210.0, "ended_at": 220.0, "intent_created_at": 0.0},
    ])
    assert report["cycles"] == 2 and report["without_created_at"] == 1
    assert report["duration_s"]["max"] == 20.0 and report["duration_s"]["median"] == 10.0
    assert report["queue_wait_s"] == {"count": 1, "median": 10.0, "p90": 10.0, "max": 10.0}


def test_a_section_at_the_row_limit_says_it_is_capped() -> None:
    posts = [{"kind": "post", "thread_id": "t", "created_at": 1.0, "first_reply_at": None, "first_endorsed_at": None}]
    cycles = [{"started_at": 1.0, "ended_at": 2.0, "intent_created_at": 0.0}]
    assert captain_post_latency(posts * MAX_LATENCY_ROWS)["capped"] is True
    assert direct_message_latency(cycles * MAX_LATENCY_ROWS)["capped"] is True
    assert captain_post_latency(posts * (MAX_LATENCY_ROWS - 1))["capped"] is False


# -- W: the Ward Room's read -------------------------------------------------------------------------------------


async def test_the_ward_room_counts_posts_and_threads_by_day_in_the_window(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, POST, [
            ("p1", "t1", "a1", BASE + 10.0, 0), ("p2", "t1", "a2", BASE + 20.0, 1),
            ("p3", "t2", "captain", BASE + DAY_SECONDS + 5.0, 0), ("p4", "t1", "a1", BASE - 1.0, 0),
            ("p5", "t1", "a1", BASE + 2 * DAY_SECONDS, 0),
        ])
        await _write(tmp_path, THREAD, [("t1", "a1", BASE, BASE), ("t2", "captain", BASE + DAY_SECONDS, BASE + DAY_SECONDS)])
        spoken = await _spoken(ward_room)
    assert spoken["posts_by_day"] == [{"day": 1000, "count": 2}, {"day": 1001, "count": 1}]
    assert spoken["threads_by_day"] == [{"day": 1000, "count": 1}, {"day": 1001, "count": 1}]
    assert sorted((r["author_id"], r["replies"]) for r in spoken["replies_by_author"]) == [("a1", 1), ("captain", 1)]


async def test_the_first_reply_is_the_first_crew_post_after_the_captains_that_is_not_deleted(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, THREAD, [("T", "a1", BASE, BASE), ("T2", "captain", BASE + 200.0, BASE + 200.0)])
        await _write(tmp_path, POST, [
            ("early", "T", "a5", BASE + 50.0, 0), ("c1", "T", "captain", BASE + 100.0, 0),
            ("sys", "T", "system", BASE + 110.0, 0), ("gone", "T", "a2", BASE + 120.0, 1),
            ("first", "T", "a3", BASE + 130.0, 0), ("later", "T", "a4", BASE + 140.0, 0),
            ("t2-reply", "T2", "a1", BASE + 260.0, 0),
        ])
        spoken = await _spoken(ward_room)
    assert spoken["captain_posts"] == [
        {"kind": "post", "thread_id": "T", "created_at": BASE + 100.0, "first_reply_at": BASE + 130.0,
         "first_endorsed_at": None},
        {"kind": "thread", "thread_id": "T2", "created_at": BASE + 200.0, "first_reply_at": BASE + 260.0,
         "first_endorsed_at": None},
    ]


async def test_the_first_endorsed_reply_needs_the_captains_up_vote(tmp_path: Path) -> None:
    async with _ward_room(tmp_path) as ward_room:
        await _write(tmp_path, THREAD, [("T2", "captain", BASE + 200.0, BASE + 200.0)])
        await _write(tmp_path, POST, [("r1", "T2", "a1", BASE + 260.0, 0), ("r2", "T2", "a2", BASE + 300.0, 0)])
        await _write(tmp_path, VOTE, [("v1", "r1", "captain", "down"), ("v2", "r1", "a9", "up"), ("v3", "r2", "captain", "up")])
        spoken = await _spoken(ward_room)
    assert spoken["captain_posts"][0]["first_reply_at"] == BASE + 260.0
    assert spoken["captain_posts"][0]["first_endorsed_at"] == BASE + 300.0


@pytest.mark.parametrize("db", ["none", "raising"])
async def test_the_ward_room_read_without_a_database_or_with_a_raising_statement_gives_none(db: str) -> None:
    threads = ThreadManager(db=None if db == "none" else _RaisingWardRoomDb(), emit_fn=lambda *args: None)
    assert await threads.get_conversation_counts(0.0, 1.0, not_crew=NOT_CREW_AUTHORS, limit=10) is None


# -- J: the journal's read ---------------------------------------------------------------------------------------


async def test_the_journal_counts_recorded_posts_by_day_and_kind_and_reads_the_dm_cycles(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _recorded(journal, "p1", "post", BASE + 1.0)
        await _recorded(journal, "p2", "post", BASE + 2.0)
        await _recorded(journal, "t1", "thread", BASE + 3.0)
        await _recorded(journal, "p3", "post", BASE + DAY_SECONDS + 1.0)
        await _recorded(journal, "p0", "post", BASE - 1.0)
        await _dm_cycle(journal, "d2", started_at=BASE + 50.0, created_at=0.0)
        await _dm_cycle(journal, "d1", started_at=BASE + 10.0, created_at=BASE + 8.0)
        await _dm_cycle(journal, "cap", started_at=BASE + 20.0, created_at=BASE, sub_kind="captain")
        await _dm_cycle(journal, "d0", started_at=BASE - 5.0, created_at=BASE - 6.0)
        recorded = await journal.get_conversation_counts(BASE, BASE + 2 * DAY_SECONDS, limit=MAX_LATENCY_ROWS)
    assert sorted((r["day"], r["kind"], r["count"]) for r in recorded["recorded_by_day"]) == [
        (1000, "post", 2), (1000, "thread", 1), (1001, "post", 1),
    ]
    assert recorded["dm_cycles"] == [
        {"started_at": BASE + 10.0, "ended_at": BASE + 14.0, "intent_created_at": BASE + 8.0},
        {"started_at": BASE + 50.0, "ended_at": BASE + 54.0, "intent_created_at": 0.0},
    ]


@pytest.mark.parametrize("state", ["unstarted", "raising"])
async def test_the_journal_read_unstarted_or_with_a_raising_statement_gives_none(state: str) -> None:
    journal = CognitiveJournal(db_path=None)
    if state == "raising":
        journal._db = _RaisingJournalDb()  # the owning class's own test: a SELECT that raises
    assert await journal.get_conversation_counts(0.0, 1.0, limit=10) is None


# -- H: the route ------------------------------------------------------------------------------------------------


async def test_the_route_reports_both_stores_for_the_last_hours(tmp_path: Path) -> None:
    now = time.time()
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, THREAD, [("T", "captain", now - 600.0, now - 600.0)])
        await _write(tmp_path, POST, [("r1", "T", "a1", now - 540.0, 0), ("old", "T", "a2", now - 7200.0, 0)])
        await _recorded(journal, "T", "thread", now - 600.0)
        await _recorded(journal, "r1", "post", now - 540.0)
        await _dm_cycle(journal, "d1", started_at=now - 300.0, created_at=now - 302.0)
        async with _client(journal, ward_room) as client:
            response = await client.get(ROUTE, params={"hours": 1})
    body = response.json()
    assert response.status_code == 200 and body["hours"] == 1
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(3600.0)
    assert body["coverage"]["totals"]["post_coverage"] == 1.0 and body["coverage"]["totals"]["thread_coverage"] == 1.0
    assert body["replies"]["agents"] == [{"author_id": "a1", "replies": 1, "share": 1.0}]
    assert body["captain_posts"]["answered"] == 1 and body["captain_posts"]["first_reply_s"]["max"] == 60.0
    assert body["direct_messages"]["queue_wait_s"]["max"] == 2.0


@pytest.mark.parametrize("hours", ["0", "169", "x"])
async def test_hours_outside_one_to_168_are_refused(hours: str) -> None:
    async with _client(None, None) as client:
        response = await client.get(ROUTE, params={"hours": hours})
    assert response.status_code == 422


async def test_without_either_store_each_section_is_unavailable() -> None:
    async with _client(None, None) as client:
        body = (await client.get(ROUTE)).json()
    assert body["hours"] == 24
    for section in ("coverage", "replies", "captain_posts", "direct_messages"):
        assert body[section] == {"available": False}


# -- E: across S1b's listener, the two stores and the route ------------------------------------------------------


async def test_a_post_the_s1b_listener_did_not_record_lowers_coverage_below_one(tmp_path: Path) -> None:
    now = time.time()
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, POST, [("seen", "T", "a1", now - 120.0, 0), ("lost", "T", "a2", now - 60.0, 0)])
        record_post = cycle_post_listener(journal)
        await record_post({"type": EventType.WARD_ROOM_POST_CREATED.value, "timestamp": now - 120.0,
                           "data": {"post_id": "seen", "thread_id": "T", "author_id": "a1", "cycle_id": "c1"}})
        async with _client(journal, ward_room) as client:
            body = (await client.get(ROUTE, params={"hours": 1})).json()
    totals = body["coverage"]["totals"]
    assert (totals["ward_room_posts"], totals["recorded_posts"], totals["post_coverage"]) == (2, 1, 0.5)


async def test_a_post_whose_two_stamps_straddle_a_utc_midnight_counts_on_each_side(tmp_path: Path) -> None:
    # The limit the contract states as D11, held here as a statement, not as a requirement: the Ward Room stamps a post
    # before its write, the runtime stamps the post's event after the commit, and each store is counted by its own
    # stamp. A read that matched post ids would change this test.
    midnight = BASE + DAY_SECONDS
    later = BASE + 2 * DAY_SECONDS
    async with _ward_room(tmp_path) as ward_room, _journal(tmp_path) as journal:
        await _write(tmp_path, POST, [("p", "T", "a1", midnight - 0.01, 0)])
        event = {"type": EventType.WARD_ROOM_POST_CREATED.value, "timestamp": midnight + 0.01,
                 "data": {"post_id": "p", "thread_id": "T", "author_id": "a1"}}
        await cycle_post_listener(journal)(event)
        whole = coverage(await _spoken(ward_room), await journal.get_conversation_counts(BASE, later, limit=10))
        edge = coverage(await _spoken(ward_room, midnight), await journal.get_conversation_counts(midnight, later, limit=10))
    day_keys = ("day_start", "ward_room_posts", "recorded_posts", "post_coverage")
    assert [tuple(day[k] for k in day_keys) for day in whole["days"]] == [(BASE, 1, 0, 0.0), (midnight, 0, 1, None)]
    total_keys = ("ward_room_posts", "recorded_posts", "post_coverage")
    assert tuple(whole["totals"][k] for k in total_keys) == (1, 1, 1.0)
    assert tuple(edge["totals"][k] for k in total_keys) == (0, 1, None)
