"""AD-1393 S3b (#1973): the replay of the attention policy, the would-block report and multi-turn activities v1.

R tests use the pure functions; J tests a real ``CognitiveJournal`` on ``tmp_path``; H and E tests the routes through
httpx's ASGI transport in the test's own loop. E1 and E2 replay what AD-1393 S3a's own shadow recorded. No LLM runs,
nothing sleeps, no live data is read, and no test reads the clock: a route test that needs rows inside the window pins
the router's clock at ``NOW`` (and E1 and E2 the shadow's). J5 counts SQLite's VM instructions, not time.
"""

from __future__ import annotations

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.cognitive.crew_attention_policy import Decision, ShadowParams, WouldBe, shadow_row
from probos.cognitive.crew_attention_replay import (
    activity_report,
    replay,
    replay_report,
    would_be_from_cycle,
    would_block_report,
)
from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
from probos.cognitive.cycle_cause import CycleCause
from probos.cognitive.journal import CognitiveJournal
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.substrate.vessel_clock import VesselClock
from probos.types import IntentMessage

REPLAY = "/api/journal/crew-attention/replay"
ACTIVITIES = "/api/journal/crew-attention/activities"
P = ShadowParams()
NOW = 1_800_000_000.0


def _pin_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(journal_router, "time", SimpleNamespace(time=lambda: NOW))


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@asynccontextmanager
async def _client(journal: Any, clock: VesselClock | None = None) -> AsyncIterator[AsyncClient]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: SimpleNamespace(
        cognitive_journal=journal, ward_room=None, vessel_clock=clock,
    )
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client


def _wb(at: float, cause: str = "reaction", *, agent: str = "a1", thread: str = "", author: str = "",
        sub_kind: str = "", cost: int | None = None) -> WouldBe:
    return WouldBe(at=at, agent_id=agent, cause=cause, sub_kind=sub_kind, thread_id=thread,
                   trigger_author_id=author, cost_tokens=cost)


def _cycle_row(cycle_id: str, at: float, *, agent: str = "a1", cause: str = "reaction", thread: str = "",
               tokens: int = 0, sub_kind: str = "") -> dict[str, Any]:
    return {"cycle_id": cycle_id, "agent_id": agent, "cause": cause, "sub_kind": sub_kind, "intent_id": "",
            "trigger_thread_id": thread, "trigger_post_id": "", "trigger_author_id": "", "duty_id": "",
            "started_at": at, "tokens": tokens}


async def _cause(journal: CognitiveJournal, cycle_id: str, *, agent: str, cause: str, at: float,
                 sub_kind: str = "", thread: str = "") -> None:
    await journal.record_cycle_cause(
        cycle_id=cycle_id, agent_id=agent, agent_type="crew",
        cause=CycleCause(cause=cause, sub_kind=sub_kind, trigger_thread_id=thread),
        started_at=at, ended_at=at + 1.0, outcome="answered",
    )


async def _post(journal: CognitiveJournal, post_id: str, *, kind: str, thread: str, author: str, cycle_id: str,
                at: float) -> None:
    await journal.record_cycle_post(SimpleNamespace(
        post_id=post_id, kind=kind, cycle_id=cycle_id, thread_id=thread, parent_id="", author_id=author, created_at=at,
    ))


def _notice(agent: str, *, author: str, captain: bool = False, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": author, "is_captain": captain, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p",
    })


class _RaisingDb:
    async def execute(self, *args: Any) -> Any:
        raise sqlite3.OperationalError("no such table: crew_attention_shadow")


# -- R: the pure replay and reports ------------------------------------------------------------------------------


def test_replay_warms_on_rows_before_the_window_and_reports_only_those_in_it() -> None:
    warm = [_wb(float(n), thread=f"w{n}") for n in range(5)]
    late = _wb(10.0, thread="late")
    warmed = replay([*warm, late], P, since=10.0)
    cold = replay([late], P, since=10.0)
    assert [(wb.thread_id, d.reason) for wb, d in warmed] == [("late", "reaction_bucket")]
    assert [d.reason for _, d in cold] == ["reaction"]


def test_the_would_block_report_ranks_threads_by_blocks_and_links_each() -> None:
    pairs = [
        (_wb(1.0, thread="b", agent="x"), Decision("defer", "once_per_thread")),
        (_wb(2.0, thread="b", agent="y"), Decision("digest", "reaction_to_reaction")),
        (_wb(3.0, thread="b", agent="y"), Decision("admit", "reaction")),
        (_wb(4.0, thread="a", agent="x"), Decision("drop", "loop_signature")),
        (_wb(5.0, thread="a", agent="x"), Decision("drop", "loop_signature")),
        (_wb(6.0, thread="c"), Decision("admit", "reaction")),
        (_wb(7.0), Decision("defer", "reaction_bucket")),
    ] + [(_wb(8.0, thread=f"z{n:02d}"), Decision("defer", "reaction_bucket")) for n in range(25)]
    report = would_block_report(pairs)
    assert report["evaluated"] == 32 and report["decisions"] == {"admit": 2, "defer": 27, "digest": 1, "drop": 2}
    assert [t["thread_id"] for t in report["threads"][:3]] == ["a", "b", "z00"]
    first, second = report["threads"][0], report["threads"][1]
    assert (first["blocked"], first["agents"], first["reasons"]) == (2, 1, {"loop_signature": 2})
    assert (second["evaluated"], second["blocked"], second["agents"]) == (3, 2, 2)
    assert first["thread_url"] == "/api/wardroom/threads/a"
    assert len(report["threads"]) == 20 and report["threads_blocked"] == 27 and report["agreement"] is None


def test_agreement_counts_the_recorded_decisions_the_replay_repeats() -> None:
    pairs = [(_wb(1.0), Decision("admit", "reaction")), (_wb(2.0), Decision("defer", "reaction_bucket"))]
    assert would_block_report(pairs, recorded=["admit", "admit"])["agreement"] == {"compared": 2, "same": 1, "share": 0.5}
    assert would_block_report([], recorded=[])["agreement"] == {"compared": 0, "same": 0, "share": None}


def test_a_measured_cost_can_defer_a_reaction_the_estimate_admits() -> None:
    rows = [_cycle_row("c1", 1.0, thread="t1", tokens=300_000), _cycle_row("c2", 2.0, thread="t2", tokens=10)]
    estimated = replay([would_be_from_cycle(r, measured=False) for r in rows], P, since=0.0)
    measured = replay([would_be_from_cycle(r, measured=True) for r in rows], P, since=0.0)
    assert [d.reason for _, d in estimated] == ["reaction", "reaction"]
    assert [d.reason for _, d in measured] == ["reaction_bucket", "reaction"]
    assert measured[1][1].cost_tokens == 10


def test_the_replay_report_compares_shadow_rows_and_not_cycle_rows() -> None:
    rows = [shadow_row(_wb(at, thread="t"), Decision(word, "x"), seam="ward_room", params_version="provisional-1")
            for at, word in ((5.0, "admit"), (15.0, "admit"), (16.0, "admit"))]
    shadow = replay_report(rows, P, source="shadow", measured=False, since=10.0)
    cycles = replay_report([_cycle_row("c", 15.0, thread="t")], P, source="cycles", measured=False, since=10.0)
    assert (shadow["rows_read"], shadow["evaluated"], shadow["truncated"], shadow["replay_start"]) == (3, 2, False, 5.0)
    assert replay_report(rows, P, source="shadow", measured=False, since=10.0, limit=3)["truncated"] is True
    assert replay_report([], P, source="cycles", measured=False, since=10.0)["replay_start"] is None
    # Boots at 10.0 and 12.0 fall between the rows at 5.0 and 15.0: one new ledger at 15.0, so 16.0 is a second reply
    # within 600 s again. The boots at 1.0 and 99.0 are outside the rows and are not counted.
    booted = replay_report(rows, P, source="shadow", measured=False, since=10.0, boots=(99.0, 12.0, 10.0, 1.0))
    assert (booted["restarts"], booted["first_restart"]) == (2, 10.0)
    assert booted["reasons"] == {"once_per_thread": 1, "reaction": 1}
    # The warm-up row at 5.0 is admitted, so 15.0 and 16.0 are second replies in t within 600 s: both deferred,
    # against the two admits the rows recorded.
    assert shadow["agreement"] == {"compared": 2, "same": 0, "share": 0.0}
    assert shadow["reasons"] == {"once_per_thread": 2}
    assert cycles["agreement"] is None and cycles["evaluated"] == 1


def test_the_activity_report_counts_games_and_conversations_and_names_no_agent() -> None:
    report = activity_report({
        "games": [{"thread_id": "g1", "moves": 3, "players": 2}, {"thread_id": "g2", "moves": 1, "players": 1}],
        "conversations": [
            {"thread_id": "T1", "created_at": 1.0, "replies": 1, "dm_replies": 0, "returns": 1},
            {"thread_id": "T2", "created_at": 2.0, "replies": 1, "dm_replies": 1, "returns": 0},
            {"thread_id": "T4", "created_at": 3.0, "replies": 0, "dm_replies": 0, "returns": 0},
            {"thread_id": "T5", "created_at": 4.0, "replies": 2, "dm_replies": 2, "returns": 1},
        ],
    })
    assert report["games"] == {"threads": 2, "moves": 4, "with_two_or_more_players": 1, "completion": None}
    assert report["conversations"] == {"opened_in_free_time": 4, "answered": 3, "conversations": 2,
                                       "kinds": {"dm": 1, "thread": 1}}
    assert report["capped"] is False and "agent_id" not in repr(report)


# -- J: the journal's reads --------------------------------------------------------------------------------------


async def test_the_shadow_rows_read_is_windowed_ordered_and_limited(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        rows = [shadow_row(_wb(at, agent=agent), Decision("admit", "reaction"), seam="ward_room", params_version="p")
                for at, agent in ((20.0, "late"), (10.0, "first"), (10.0, "second"), (5.0, "early"), (30.0, "out"))]
        await journal.record_crew_attention_shadow(rows)
        read = await journal.get_crew_attention_shadow_rows(30.0, limit=10)
        limited = await journal.get_crew_attention_shadow_rows(30.0, limit=2)
    # AD-1393 S3c: rows come back in write order, the order the replay follows within a run; this batch was written
    # out of time order, as a clock that steps back writes it.
    assert [r["agent_id"] for r in read] == ["late", "first", "second", "early"]
    # The limit still keeps the newest rows by time, so a cut drops the oldest and never the end of the window.
    assert [r["agent_id"] for r in limited] == ["late", "second"]
    assert set(read[0]) == set(rows[0])


async def test_the_cycle_rows_read_sums_each_cycles_uncached_tokens(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _cause(journal, "c2", agent="a2", cause="duty", at=20.0)
        await _cause(journal, "c1", agent="a1", cause="reaction", at=10.0, thread="t1")
        await _cause(journal, "c0", agent="a1", cause="free", at=5.0)
        await _cause(journal, "c3", agent="a1", cause="duty", at=30.0)  # at the end: not read
        for entry, cycle, tokens, cached in (("e1", "c1", 100, False), ("e2", "c1", 50, False), ("e3", "c1", 999, True),
                                             ("e4", "c0", 7, False)):
            await journal.record(entry_id=entry, timestamp=11.0, agent_id="a1", total_tokens=tokens, cached=cached,
                                 correlation_id=cycle)
        read = await journal.get_crew_attention_cycle_rows(30.0, limit=10)
        limited = await journal.get_crew_attention_cycle_rows(30.0, limit=2)
    assert [(r["cycle_id"], r["tokens"], r["trigger_thread_id"]) for r in read] == [
        ("c0", 7, ""), ("c1", 150, "t1"), ("c2", 0, ""),
    ]
    assert [r["cycle_id"] for r in limited] == ["c1", "c2"]


async def test_the_activity_read_groups_game_moves_and_finds_conversations_opened_in_free_time(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        for cycle, agent, at, thread in (("m1", "a1", 10.0, "g1"), ("m2", "a2", 11.0, "g1"), ("m3", "a1", 12.0, "g1"),
                                         ("m4", "a1", 13.0, "g2"), ("m0", "a1", 1.0, "g0")):
            await _cause(journal, cycle, agent=agent, cause="free", sub_kind="game", at=at, thread=thread)
        await _cause(journal, "x9", agent="a1", cause="free", sub_kind="x", at=14.0, thread="g9")  # not a game move
        # T1: opened in a1's free cycle; a2 replies in its own reaction cycle; a1 returns.
        await _cause(journal, "cf1", agent="a1", cause="free", at=20.0)
        await _post(journal, "T1", kind="thread", thread="T1", author="a1", cycle_id="cf1", at=20.0)
        await _cause(journal, "r1", agent="a2", cause="reaction", at=21.0)
        await _post(journal, "p1", kind="post", thread="T1", author="a2", cycle_id="r1", at=22.0)
        # A post by a8 that carries a2's cycle (S1b D2): not a reply by its author's own cycle.
        await _post(journal, "p1b", kind="post", thread="T1", author="a8", cycle_id="r1", at=22.5)
        await _cause(journal, "r2", agent="a1", cause="reaction", at=23.0)
        await _post(journal, "p2", kind="post", thread="T1", author="a1", cycle_id="r2", at=24.0)
        # T2: opened in a3's free cycle; a4 replies from a crew DM cycle; no return.
        await _cause(journal, "cf3", agent="a3", cause="free", at=30.0)
        await _post(journal, "T2", kind="thread", thread="T2", author="a3", cycle_id="cf3", at=30.0)
        await _cause(journal, "d4", agent="a4", cause="priority", sub_kind="crew_dm", at=31.0)
        await _post(journal, "p3", kind="post", thread="T2", author="a4", cycle_id="d4", at=32.0)
        # T3: opened in a duty cycle (not counted). T4: free, but the only reply is the Captain's (no cycle of its own).
        await _cause(journal, "cd5", agent="a5", cause="duty", at=40.0)
        await _post(journal, "T3", kind="thread", thread="T3", author="a5", cycle_id="cd5", at=40.0)
        await _cause(journal, "cf6", agent="a6", cause="free", at=50.0)
        await _post(journal, "T4", kind="thread", thread="T4", author="a6", cycle_id="cf6", at=50.0)
        await _post(journal, "p4", kind="post", thread="T4", author="captain", cycle_id="hxi-1", at=51.0)
        # T6: an opening post by a7 that carries a1's free cycle: not opened by its author's own cycle.
        await _post(journal, "T6", kind="thread", thread="T6", author="a7", cycle_id="cf1", at=55.0)
        counts = await journal.get_multi_turn_activity_counts(10.0, 100.0, limit=10)
    assert counts["games"] == [{"thread_id": "g1", "moves": 3, "players": 2}, {"thread_id": "g2", "moves": 1, "players": 1}]
    assert [(c["thread_id"], c["replies"], c["dm_replies"], c["returns"]) for c in counts["conversations"]] == [
        ("T1", 1, 0, 1), ("T2", 1, 1, 0), ("T4", 0, 0, 0),
    ]


async def test_the_activity_read_finds_each_conversations_first_reply_once(tmp_path: Path) -> None:
    # One conversation: 200 crew replies and 200 returns, alternating. SQLite's VM instructions are counted with a
    # progress handler called every 1,000 of them (no clock): finding the opening's first reply once keeps the read
    # linear in the thread's posts; finding it again for each candidate return (the shape before Revision 3) does not.
    async with _journal(tmp_path) as journal:
        await _cause(journal, "cf", agent="a1", cause="free", at=10.0)
        await _cause(journal, "rx", agent="a2", cause="reaction", at=10.0)
        await _post(journal, "T", kind="thread", thread="T", author="a1", cycle_id="cf", at=10.0)
        for n in range(200):
            await _post(journal, f"r{n}", kind="post", thread="T", author="a2", cycle_id="rx", at=11.0 + 2 * n)
            await _post(journal, f"b{n}", kind="post", thread="T", author="a1", cycle_id=f"x{n}", at=12.0 + 2 * n)
        ticks: list[int] = []

        def tick() -> int:
            ticks.append(1)
            return 0

        db = journal._db  # the owning class's own test: count the VM instructions of its statements
        await db.set_progress_handler(tick, 1000)
        counts = await journal.get_multi_turn_activity_counts(0.0, 100.0, limit=10)
        await db.set_progress_handler(None, 0)
    assert [(c["replies"], c["dm_replies"], c["returns"]) for c in counts["conversations"]] == [(200, 0, 200)]
    assert len(ticks) < 200, len(ticks)


@pytest.mark.parametrize("state", ["unstarted", "raising"])
async def test_the_reads_unstarted_or_raising_give_none(state: str) -> None:
    journal = CognitiveJournal(db_path=None)
    if state == "raising":
        journal._db = _RaisingDb()  # the owning class's own test: a SELECT that raises
    assert await journal.get_crew_attention_shadow_rows(1.0, limit=1) is None
    assert await journal.get_crew_attention_cycle_rows(1.0, limit=1) is None
    assert await journal.get_multi_turn_activity_counts(0.0, 1.0, limit=1) is None


# -- H: the routes -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("query", [
    {"params": "x"}, {"params": "[1]"}, {"params": '{"nope": 1}'}, {"params": '{"free_floor": 2}'},
    {"source": "shadow", "cost": "measured"}, {"source": "other"},
    # Revision 2: JSON reads NaN and Infinity as floats; S3a's Revision 3 refuses them and an int above its bound.
    {"params": '{"free_floor": NaN}'}, {"params": '{"spend_window_seconds": Infinity}'},
    {"params": '{"reaction_burst_tokens": 1000000000001}'},
])
async def test_the_replay_route_refuses_a_bad_parameter_set_source_or_cost(tmp_path: Path, query: dict[str, str]) -> None:
    async with _journal(tmp_path) as journal, _client(journal) as client:
        response = await client.get(REPLAY, params=query)
    assert response.status_code == 422


async def test_the_replay_route_over_cycles_changes_its_decisions_with_an_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        # One cycle 25 hours before the hour's window (read, since the replay starts at the oldest row it reads, and not
        # reported), then three in it.
        await _cause(journal, "w", agent="a1", cause="reaction", at=NOW - 3600.0 - 90_000.0, thread="tw")
        for n in range(3):
            await _cause(journal, f"c{n}", agent="a1", cause="reaction", at=NOW - 300.0 + n, thread=f"t{n}")
        async with _client(journal) as client:
            default = (await client.get(REPLAY, params={"hours": 1, "source": "cycles"})).json()
            tight = (await client.get(REPLAY, params={
                "hours": 1, "source": "cycles",
                "params": '{"reaction_burst_tokens": 52000, "reaction_tokens_per_hour": 0}',
            })).json()
    assert default["available"] is True and (default["rows_read"], default["evaluated"]) == (4, 3)
    assert (default["replay_start"], default["truncated"]) == (NOW - 3600.0 - 90_000.0, False)
    assert default["decisions"]["admit"] == 3 and default["params"]["free_floor"] == 0.2
    # The warm-up cycle empties the one-reaction burst, which never refills, so all three in the window are deferred.
    assert tight["decisions"] == {"admit": 0, "defer": 3, "digest": 0, "drop": 0}
    assert tight["reasons"] == {"reaction_bucket": 3} and tight["params"]["reaction_burst_tokens"] == 52000
    assert [t["thread_id"] for t in tight["threads"]] == ["t0", "t1", "t2"]


@pytest.mark.parametrize("route", [REPLAY, ACTIVITIES])
async def test_without_a_journal_both_routes_report_unavailable(route: str) -> None:
    async with _client(None) as client:
        body = (await client.get(route)).json()
    assert body["available"] is False and body["hours"] == 24
    assert body["window"]["until"] - body["window"]["since"] == pytest.approx(24 * 3600.0)


@pytest.mark.parametrize("route", [REPLAY, ACTIVITIES])
async def test_hours_outside_one_to_168_are_refused_on_both_routes(route: str) -> None:
    async with _client(None) as client:
        assert (await client.get(route, params={"hours": 169})).status_code == 422
        assert (await client.get(route, params={"hours": 0})).status_code == 422


async def test_the_activities_route_reports_the_window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        await _cause(journal, "m1", agent="a1", cause="free", sub_kind="game", at=NOW - 60.0, thread="g1")
        await _cause(journal, "m2", agent="a2", cause="free", sub_kind="game", at=NOW - 7200.0, thread="g0")
        async with _client(journal) as client:
            body = (await client.get(ACTIVITIES, params={"hours": 1})).json()
    assert body["available"] is True and body["games"]["threads"] == 1 and body["games"]["completion"] is None


# -- E: across S3a's shadow, its writer and this slice's route ----------------------------------------------------


async def test_a_replay_of_what_the_online_shadow_recorded_repeats_every_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _pin_clock(monkeypatch)
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: NOW - 60.0)
        shadow.observe(_notice("a2", author="a0"), seam="ward_room")      # admit: reaction
        shadow.observe(_notice("a1", author="a2"), seam="ward_room")      # digest: a reaction to a2's reaction
        shadow.observe(_notice("a2", author="a0"), seam="ward_room")      # defer: a2's second reply in t1
        shadow.observe(_notice("a3", author="captain", captain=True), seam="ward_room")  # admit: bypass
        assert await shadow.flush() == 4
        async with _client(journal) as client:
            body = (await client.get(REPLAY, params={"hours": 1, "source": "shadow"})).json()
    assert body["available"] is True and body["rows_read"] == 4
    assert body["agreement"] == {"compared": 4, "same": 4, "share": 1.0}
    assert body["decisions"] == {"admit": 2, "defer": 1, "digest": 1, "drop": 0}
    assert body["threads"][0]["thread_id"] == "t1" and body["threads"][0]["blocked"] == 2


@pytest.mark.parametrize("history", ["complete", "boot_unrecorded", "cut", "unmarked", "unmarked_boot_unrecorded"])
async def test_a_saturated_history_longer_than_a_day_is_repeated_from_each_run_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, history: str,
) -> None:
    # 294 reactions of a1, 590 s apart over 48 hours, each in a new thread: 52,000 tokens each against a refill of
    # 174,000 an hour, so a1's bucket never refills to its burst, and a ledger that starts anywhere but where the
    # shadow's started never meets the shadow's decisions again. The vessel stops after the 150th (its last heartbeat
    # 30 s before that row: an unclean stop) and boots 100 s before the 151st, with a new shadow and an empty ledger.
    # AD-1393 S3c: each shadow writes its own run marker; the two "unmarked" cases blank the markers, as a build before
    # S3c wrote its rows, so those rows are replayed from the boots the vessel clock recorded (S3b's cases).
    _pin_clock(monkeypatch)
    if history == "cut":
        monkeypatch.setattr(journal_router, "MAX_REPLAY_ROWS", 200)
    at = [NOW - 60.0 - 590.0 * (293 - n) for n in range(294)]
    boot = at[150] - 100.0
    clock = VesselClock(wall_fn=lambda: boot)
    await clock.start(previous_shutdown_wall=at[149] - 30.0)
    times = iter(at)
    async with _journal(tmp_path) as journal:
        for first, last in ((0, 150), (150, 294)):
            shadow = CrewAttentionShadow(journal=journal, clock=times.__next__)
            for n in range(first, last):
                shadow.observe(_notice("a1", author="a0", thread=f"t{n}"), seam="ward_room")
            assert await shadow.flush() == last - first
        if history.startswith("unmarked"):
            async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
                await db.execute("UPDATE crew_attention_shadow SET run_id = ''")
                await db.commit()
        async with _client(journal, None if history.endswith("boot_unrecorded") else clock) as client:
            body = (await client.get(REPLAY, params={"hours": 24, "source": "shadow"})).json()
    assert body["evaluated"] == 147
    if history.startswith("unmarked"):
        assert (body["run_ids"], body["rows_without_run"]) == (0, 294)
    else:
        assert (body["run_ids"], body["rows_without_run"], body["restarts"], body["first_restart"]) == (2, 0, 0, None)
    if history in ("complete", "boot_unrecorded"):
        # Both runs are read from their first rows and each starts its own ledger there: every decision is repeated,
        # whether the vessel clock recorded the boot or not.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (294, False, at[0])
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
        assert body["reasons"] == {"reaction": 84, "reaction_bucket": 63}
    elif history == "unmarked":
        # Rows without a marker and the boot recorded: every decision is repeated.
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
    elif history == "unmarked_boot_unrecorded":
        # Rows without a marker and no vessel clock: the replay carries the first run's ledger into the second, and
        # they part.
        assert (body["rows_read"], body["truncated"], body["restarts"], body["first_restart"]) == (294, False, 0, None)
        assert body["agreement"] == {"compared": 147, "same": 73, "share": 0.4966}
    else:
        # The newest 200 rows: the first run is read from its 95th row, so its three rows in the window may part; the
        # second run is read from its first row.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (200, True, at[94])
        assert body["agreement"] == {"compared": 147, "same": 144, "share": 0.9796}
