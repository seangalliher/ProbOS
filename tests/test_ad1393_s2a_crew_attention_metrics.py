"""AD-1393 S2a (#1973): the crew attention metrics of a window, read from the journal and served on the API.

A real ``CognitiveJournal`` on ``tmp_path``, the real route through httpx's ASGI transport in the test's own loop, and,
in E1, S1a's and S1b's own writers. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_metrics import (
    MAX_THREADS,
    POST_CLASSES,
    TOKEN_CLASSES,
    crew_attention_report,
    loop_gain,
    token_shares,
)
from probos.cognitive.cycle_cause import CAUSES, CycleCause, classify_cause, record_cycle_cause
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.types import IntentMessage

ROUTE = "/api/journal/crew-attention"


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(cognitive_journal=journal)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


async def _call(
    journal: CognitiveJournal, *, entry_id: str, at: float, agent_id: str = "a1", tokens: int = 100,
    cycle_id: str = "", cached: bool = False, source: str = "measured",
) -> None:
    await journal.record(
        entry_id=entry_id, timestamp=at, agent_id=agent_id, agent_type="crew", total_tokens=tokens,
        cached=cached, correlation_id=cycle_id, token_source=source,
    )


async def _cycle(
    journal: CognitiveJournal, *, cycle_id: str, agent_id: str, cause: str, started_at: float,
    sub_kind: str = "", trigger_post_id: str = "", ended_at: float | None = None,
) -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=agent_id, agent_type="crew",
        cause=CycleCause(cause=cause, sub_kind=sub_kind, trigger_post_id=trigger_post_id),
        started_at=started_at, ended_at=started_at + 1.0 if ended_at is None else ended_at, outcome="answered",
    )


async def _post(
    journal: CognitiveJournal, *, post_id: str, thread_id: str, author_id: str, cycle_id: str, at: float,
    kind: str = "post",
) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id=cycle_id, thread_id=thread_id, parent_id="", author_id=author_id,
        created_at=at,
    ))


def _token_row(
    cls: str, tokens: int, *, agent_id: str = "a1", calls: int = 1, chains: int = 1, estimated: int = 0,
) -> dict[str, Any]:
    return {"agent_id": agent_id, "agent_type": "crew", "cls": cls, "calls": calls, "tokens": tokens,
            "estimated_tokens": estimated, "chains": chains}


def _post_row(thread_id: str, cls: str, posts: int, with_trigger: int = 0) -> dict[str, Any]:
    return {"thread_id": thread_id, "cls": cls, "posts": posts, "with_trigger": with_trigger}


def _counts(
    tokens: list[dict[str, Any]] | None = None, cycles: list[dict[str, Any]] | None = None,
    posts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {"tokens": tokens or [], "cycles": cycles or [], "posts": posts or [],
            "held_since": {"journal": None, "cycle_causes": None, "cycle_posts": None}}


class _RaisingDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: cycle_posts")


# -- A: the pure report ------------------------------------------------------------------------------------------


def test_token_shares_cover_every_class_and_add_to_one() -> None:
    shares = token_shares([
        _token_row("reaction", 600, estimated=100), _token_row("duty", 200, agent_id="a2"),
        _token_row("untagged", 100), _token_row("unbound", 100, chains=0),
    ])
    assert shares["total_tokens"] == 1000 and shares["estimated_tokens"] == 100
    assert set(shares["by_class"]) == set(TOKEN_CLASSES)
    assert shares["by_class"]["reaction"] == {"tokens": 600, "calls": 1, "chains": 1, "share": 0.6}
    assert shares["by_class"]["untagged"]["share"] == 0.1 and shares["by_class"]["unbound"]["share"] == 0.1
    assert shares["by_class"]["free"] == {"tokens": 0, "calls": 0, "chains": 0, "share": 0.0}
    assert sum(c["share"] for c in shares["by_class"].values()) == pytest.approx(1.0)


def test_an_empty_window_gives_every_class_at_zero_and_null_ratios() -> None:
    report = crew_attention_report(_counts(), since=0.0, until=3600.0)
    assert report["available"] is True and report["window"] == {"since": 0.0, "until": 3600.0}
    assert report["cycles"] == {"total": 0, "by_class": {c: 0 for c in CAUSES}, "by_sub_kind": {}}
    assert report["tokens"]["total_tokens"] == 0
    assert all(c["share"] is None for c in report["tokens"]["by_class"].values())
    assert report["posts"] == {"total": 0, "by_class": {c: 0 for c in POST_CLASSES}}
    assert report["loop_gain"] == {"g": None, "reaction_posts": 0, "posts": 0, "reaction_posts_with_trigger": 0}
    assert report["threads"] == [] and report["threads_with_reactions"] == 0 and report["agents"] == []


def test_loop_gain_is_reaction_posts_over_posts() -> None:
    gain = loop_gain([
        _post_row("t1", "reaction", 3, with_trigger=2), _post_row("t1", "unbound", 1),
        _post_row("t2", "not_author", 2, with_trigger=1), _post_row("t2", "duty", 2),
    ])
    assert gain["posts"]["total"] == 8 and gain["posts"]["by_class"]["not_author"] == 2
    assert gain["loop_gain"] == {"g": 0.375, "reaction_posts": 3, "posts": 8, "reaction_posts_with_trigger": 2}
    assert gain["threads"] == [{"thread_id": "t1", "posts": 4, "reaction_posts": 3, "g": 0.75}]
    assert gain["threads_with_reactions"] == 1


def test_threads_rank_by_reaction_posts_then_id_and_stop_at_the_limit() -> None:
    rows = [_post_row(f"t{i:02d}", "reaction", 1) for i in range(MAX_THREADS + 5)]
    rows += [_post_row("t00", "free", 9), _post_row("t99", "reaction", 4), _post_row("t98", "reaction", 4)]
    rows += [_post_row("t97", "free", 9)]
    gain = loop_gain(rows)
    ids = [t["thread_id"] for t in gain["threads"]]
    assert len(ids) == MAX_THREADS
    assert ids[:2] == ["t98", "t99"] and ids[2:] == [f"t{i:02d}" for i in range(MAX_THREADS - 2)]
    assert gain["threads_with_reactions"] == MAX_THREADS + 7


def test_each_agent_gets_its_tokens_cycles_and_shares() -> None:
    report = crew_attention_report(_counts(
        tokens=[_token_row("reaction", 300, agent_id="a2"), _token_row("free", 100, agent_id="a2"),
                _token_row("unbound", 50, agent_id="a1")],
        cycles=[{"agent_id": "a2", "cause": "priority", "sub_kind": "captain", "cycles": 2},
                {"agent_id": "a2", "cause": "priority", "sub_kind": "mention", "cycles": 3},
                {"agent_id": "a3", "cause": "duty", "sub_kind": "", "cycles": 1}],
    ), since=0.0, until=1.0)
    assert [a["agent_id"] for a in report["agents"]] == ["a1", "a2", "a3"]
    agents = {a["agent_id"]: a for a in report["agents"]}
    assert agents["a2"]["total_tokens"] == 400 and agents["a2"]["share"]["reaction"] == 0.75
    assert agents["a2"]["cycles"]["priority"] == 5 and agents["a2"]["agent_type"] == "crew"
    assert agents["a3"]["total_tokens"] == 0 and agents["a3"]["share"]["duty"] is None
    assert agents["a3"]["cycles"]["duty"] == 1
    assert report["cycles"]["by_sub_kind"] == {"duty": 1, "priority/captain": 2, "priority/mention": 3}
    assert report["cycles"]["total"] == 6


@pytest.mark.parametrize("part", ["tokens", "posts"])
def test_a_class_outside_the_lists_is_kept_under_its_own_name(part: str) -> None:
    if part == "tokens":
        report = crew_attention_report(_counts(tokens=[_token_row("later", 10)]), since=0.0, until=1.0)
        assert report["tokens"]["by_class"]["later"]["tokens"] == 10 and report["tokens"]["total_tokens"] == 10
    else:
        report = crew_attention_report(_counts(posts=[_post_row("t1", "later", 2)]), since=0.0, until=1.0)
        assert report["posts"]["by_class"]["later"] == 2 and report["posts"]["total"] == 2


def test_counts_that_are_unavailable_give_an_unavailable_report() -> None:
    assert crew_attention_report(None, since=1.0, until=2.0) == {
        "available": False, "window": {"since": 1.0, "until": 2.0},
    }


# -- J: the journal's read ---------------------------------------------------------------------------------------


async def test_each_uncached_call_in_the_window_takes_the_class_of_its_cycle(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-r", agent_id="a1", cause="reaction", started_at=1000.0)
        await _cycle(journal, cycle_id="c-d", agent_id="a1", cause="duty", started_at=1200.0)
        await _call(journal, entry_id="1", at=1000.0, cycle_id="c-r", tokens=300, source="estimated")
        await _call(journal, entry_id="2", at=1150.0, cycle_id="c-r", tokens=100)
        await _call(journal, entry_id="3", at=1200.0, cycle_id="c-d", tokens=200)
        await _call(journal, entry_id="4", at=1300.0, cycle_id="no-row", tokens=50)
        await _call(journal, entry_id="5", at=1400.0, cycle_id="", tokens=25)
        await _call(journal, entry_id="6", at=1500.0, cycle_id="c-r", tokens=999, cached=True)
        await _call(journal, entry_id="7", at=999.0, cycle_id="c-r", tokens=999)
        await _call(journal, entry_id="8", at=2000.0, cycle_id="c-r", tokens=999)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    rows = {row["cls"]: row for row in counts["tokens"]}
    assert set(rows) == {"reaction", "duty", "untagged", "unbound"} and set(rows) <= set(TOKEN_CLASSES)
    assert rows["reaction"] == {"agent_id": "a1", "agent_type": "crew", "cls": "reaction", "calls": 2,
                                "tokens": 400, "estimated_tokens": 300, "chains": 1}
    assert rows["duty"]["tokens"] == 200
    assert rows["untagged"]["tokens"] == 50 and rows["untagged"]["chains"] == 1
    assert rows["unbound"]["tokens"] == 25 and rows["unbound"]["chains"] == 0


async def test_a_cycle_that_started_before_the_window_classes_its_calls_in_it(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-f", agent_id="a1", cause="free", started_at=900.0, ended_at=1100.0)
        await _call(journal, entry_id="1", at=1050.0, cycle_id="c-f", tokens=70)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    assert [(r["cls"], r["tokens"]) for r in counts["tokens"]] == [("free", 70)]
    assert counts["cycles"] == []


async def test_cycles_count_by_start_cause_and_sub_kind(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="1", agent_id="a1", cause="priority", sub_kind="captain", started_at=1000.0)
        await _cycle(journal, cycle_id="2", agent_id="a1", cause="priority", sub_kind="captain", started_at=1500.0)
        await _cycle(journal, cycle_id="3", agent_id="a1", cause="priority", sub_kind="mention", started_at=1600.0)
        await _cycle(journal, cycle_id="4", agent_id="a2", cause="reaction", started_at=1700.0)
        await _cycle(journal, cycle_id="5", agent_id="a2", cause="reaction", started_at=2000.0)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    got = sorted((r["agent_id"], r["cause"], r["sub_kind"], r["cycles"]) for r in counts["cycles"])
    assert got == [("a1", "priority", "captain", 2), ("a1", "priority", "mention", 1), ("a2", "reaction", "", 1)]


async def test_a_post_takes_its_cycles_class_only_from_that_cycles_agent(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c-a", agent_id="a1", cause="reaction", trigger_post_id="p0", started_at=1100.0)
        await _cycle(journal, cycle_id="c-b", agent_id="a2", cause="reaction", started_at=1100.0)
        await _post(journal, post_id="p1", thread_id="t1", author_id="a1", cycle_id="c-a", at=1200.0)
        await _post(journal, post_id="p2", thread_id="t1", author_id="a2", cycle_id="c-b", at=1210.0)
        await _post(journal, post_id="p3", thread_id="t1", author_id="system", cycle_id="c-a", at=1220.0)
        await _post(journal, post_id="t2", thread_id="t2", author_id="captain", cycle_id="hxi-entry", at=1230.0,
                    kind="thread")
        await _post(journal, post_id="p5", thread_id="t2", author_id="a3", cycle_id="", at=1240.0)
        await _post(journal, post_id="p6", thread_id="t2", author_id="a1", cycle_id="c-a", at=2000.0)
        counts = await journal.get_crew_attention_counts(1000.0, 2000.0)
    assert counts is not None
    got = sorted((r["thread_id"], r["cls"], r["posts"], r["with_trigger"]) for r in counts["posts"])
    assert got == [("t1", "not_author", 1, 0), ("t1", "reaction", 2, 1), ("t2", "unbound", 1, 0),
                   ("t2", "untagged", 1, 0)]
    assert {r["cls"] for r in counts["posts"]} <= set(POST_CLASSES)


async def test_the_held_since_times_are_each_tables_oldest_row(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        empty = await journal.get_crew_attention_counts(0.0, 1.0)
        await _call(journal, entry_id="1", at=500.0)
        await _call(journal, entry_id="2", at=400.0)
        await _cycle(journal, cycle_id="c", agent_id="a1", cause="free", started_at=600.0)
        await _post(journal, post_id="p", thread_id="t", author_id="a1", cycle_id="c", at=700.0)
        counts = await journal.get_crew_attention_counts(0.0, 1.0)
    assert empty is not None and counts is not None
    assert empty["held_since"] == {"journal": None, "cycle_causes": None, "cycle_posts": None}
    assert counts["held_since"] == {"journal": 400.0, "cycle_causes": 600.0, "cycle_posts": 700.0}


@pytest.mark.parametrize("case", ["unstarted", "raises"])
async def test_an_unstarted_journal_or_a_query_that_raises_gives_none(
    tmp_path: Path, case: str, caplog: Any,
) -> None:
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    if case == "raises":
        journal._db = _RaisingDb()  # the owning class's own test: a SELECT that raises, on a journal never started
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.journal"):
        assert await journal.get_crew_attention_counts(0.0, 1.0) is None
    assert ("AD-1393 S2a" in caplog.text) is (case == "raises")


# -- H: the route ------------------------------------------------------------------------------------------------


async def test_the_route_reports_the_last_hours_from_the_journal(tmp_path: Path) -> None:
    now = time.time()
    async with _journal(tmp_path) as journal:
        await _cycle(journal, cycle_id="c", agent_id="a1", cause="duty", started_at=now - 7200.0)
        await _call(journal, entry_id="1", at=now - 7200.0, cycle_id="c", tokens=40)
        await _call(journal, entry_id="2", at=now - 4 * 3600.0, cycle_id="c", tokens=999)
        async with _client(journal) as client:
            response = await client.get(ROUTE, params={"hours": 3})
            default = await client.get(ROUTE)
    body = response.json()
    assert response.status_code == 200 and body["hours"] == 3 and body["available"] is True
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(3 * 3600.0)
    assert body["window"]["until"] >= now
    assert body["tokens"]["total_tokens"] == 40 and body["cycles"]["by_class"]["duty"] == 1
    assert default.json()["hours"] == 24 and default.json()["tokens"]["total_tokens"] == 1039


@pytest.mark.parametrize("hours", ["0", "169", "x"])
async def test_hours_outside_one_to_168_are_refused(tmp_path: Path, hours: str) -> None:
    async with _journal(tmp_path) as journal, _client(journal) as client:
        response = await client.get(ROUTE, params={"hours": hours})
    assert response.status_code == 422


async def test_without_a_journal_the_route_reports_unavailable() -> None:
    async with _client(None) as client:
        response = await client.get(ROUTE)
    body = response.json()
    assert response.status_code == 200 and body["available"] is False and body["hours"] == 24
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(24 * 3600.0)
    assert set(body) == {"hours", "available", "window"}


# -- E: across S1a, S1b and the route ----------------------------------------------------------------------------


def _event(event_type: EventType, at: float, **data: str) -> dict[str, Any]:
    return {"type": event_type.value, "timestamp": at, "data": dict(data)}


async def _reaction(journal: CognitiveJournal, cycle_id: str, agent_id: str, *, trigger_post_id: str, at: float) -> None:
    intent = IntentMessage(
        intent="ward_room_notification",
        params={"thread_id": "t1", "trigger_post_id": trigger_post_id, "author_id": "a0"},
    )
    cause = classify_cause(intent)
    assert cause.cause == "reaction" and cause.trigger_post_id == trigger_post_id
    await record_cycle_cause(journal, cycle_id=cycle_id, agent_id=agent_id, agent_type="crew", cause=cause,
                             started_at=at, ended_at=at + 5.0, outcome="answered")


async def test_a_reaction_to_a_reaction_recorded_by_the_s1_writers_gives_its_loop_gain_on_the_route(
    tmp_path: Path,
) -> None:
    t = time.time() - 600.0
    async with _journal(tmp_path) as journal:
        record_post = cycle_post_listener(journal)
        await record_post(_event(EventType.WARD_ROOM_THREAD_CREATED, t, thread_id="t1", author_id="a0", cycle_id=""))
        await _reaction(journal, "c-a", "a1", trigger_post_id="", at=t + 10.0)
        await record_post(_event(EventType.WARD_ROOM_POST_CREATED, t + 20.0, post_id="p1", thread_id="t1",
                                 author_id="a1", cycle_id="c-a"))
        await _reaction(journal, "c-b", "a2", trigger_post_id="p1", at=t + 30.0)
        await record_post(_event(EventType.WARD_ROOM_POST_CREATED, t + 40.0, post_id="p2", thread_id="t1",
                                 author_id="a2", cycle_id="c-b"))
        await _call(journal, entry_id="1", at=t + 15.0, agent_id="a1", cycle_id="c-a", tokens=300)
        await _call(journal, entry_id="2", at=t + 35.0, agent_id="a2", cycle_id="c-b", tokens=100)
        await _call(journal, entry_id="3", at=t + 50.0, agent_id="ship", cycle_id="", tokens=100)
        async with _client(journal) as client:
            body = (await client.get(ROUTE, params={"hours": 1})).json()
    assert body["loop_gain"] == {"g": 0.6667, "reaction_posts": 2, "posts": 3, "reaction_posts_with_trigger": 1}
    assert body["threads"] == [{"thread_id": "t1", "posts": 3, "reaction_posts": 2, "g": 0.6667}]
    assert body["posts"]["by_class"]["unbound"] == 1 and body["posts"]["by_class"]["reaction"] == 2
    assert body["tokens"]["by_class"]["reaction"]["share"] == 0.8
    assert body["tokens"]["by_class"]["unbound"]["share"] == 0.2
    assert body["cycles"]["by_class"]["reaction"] == 2
