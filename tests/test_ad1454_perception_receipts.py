"""AD-1454 (#2325): each proactive think leaves a receipt of what the crew member was shown, and no text in it.

Real objects: WardRoomService, CognitiveJournal, ProactiveCognitiveLoop, BridgeAlertService, EventLog, the counter of
AD-1438 and the journal's routes. The ship, its clock and its stand-in runtime are those of
tests/test_ad1438_ward_room_read_shadow.py, stocked by tests/test_ad1444_context_ages.py with one post, one alert and one
event of known ages. The agent records what it is given and answers; no model runs and nothing sleeps.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import ANY, AsyncMock

import aiosqlite
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from pydantic import ValidationError

from probos.cognitive import journal as journal_module
from probos.cognitive.journal import CognitiveJournal
from probos.config import ProactiveCognitiveConfig, SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup import finalize as finalize_module
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from tests.test_ad1438_ward_room_read_shadow import (
    AGENT,
    DEPARTMENT,
    START,
    Agent,
    Ship,
    _get,
    _journal_row,
    _vessel,
    answer,
    one_slot_agent,
    open_ship,
)
from tests.test_ad1444_context_ages import EVENT_AGE, POST_AGE, _break, _prompts, _stocked_ship
from tests.test_bf925_event_log_window import _write_at

WRITER = "probos.cognitive.perception_receipts"
#: What the columns of a receipt hold in a row that belongs to none.
NO_RECEIPT = {
    "source": "ward_room", "cycle_id": "", "read_at": None, "read_up_to": None, "read_failed": 0, "at_limit": None,
    "label": None,
}
COUNTS = ("items", "shown", "left_out", "pushed", "missed", "recovered")
COUNTER_INSERT = (
    "INSERT INTO ward_room_reads (at, agent_id, channel_id, outcome, items, shown, left_out, pushed, missed, recovered) "
    "VALUES ("
)


def _turn_on(ship: Ship) -> None:
    """Attach the writer. Imported late, so that a tree without the change fails case by case."""
    from probos.cognitive.perception_receipts import PerceptionReceipts

    ship.loop.set_perception_receipts(PerceptionReceipts(journal=ship.journal, clock=ship.clock))


@asynccontextmanager
async def _ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, on: bool = True, saved: bool = False, ages: bool = False,
) -> AsyncIterator[Ship]:
    """The stocked ship with the counter on, an agent that records its contexts, and, with ``on``, the receipts."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=ages) as (ship, _llm):
        ship.agent = Agent()
        ship.loop.set_ward_room_read_shadow(ship.shadow)
        ship.loop.set_read_from_saved_position(saved)
        if on:
            _turn_on(ship)
        yield ship


def _answer_of_cycle(cycle_id: str) -> SimpleNamespace:
    reply = answer()
    reply.metadata = {"correlation_id": cycle_id}
    return reply


async def _rows(ship: Ship) -> list[dict[str, Any]]:
    cursor = await ship.journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


def _sources(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The rows of whole sources, by source."""
    return {row["source"]: row for row in rows if not row["channel_id"]}


async def _receipts(vessel: SimpleNamespace, query: str = "") -> Response:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/api/journal/perception-receipts" + query)


def _report_from(body: dict[str, Any]) -> dict[tuple[str, str], dict[str, int]]:
    """#2311's numbers for each agent and channel, from one answer of the receipts' route and nothing else."""
    sums: dict[tuple[str, str], dict[str, int]] = {}
    for row in body["receipts"] + body["without_receipt"]:
        if row["channel_id"]:
            found = sums.setdefault((row["agent_id"], row["channel_id"]), dict.fromkeys((*COUNTS, "missed_no_think"), 0))
            for name in COUNTS:
                found[name] += row[name]
            found["missed_no_think"] += 0 if row["outcome"] == "thought" else row["missed"]
    return {key: {**found, "never_shown": max(0, found["missed"] - found["recovered"])} for key, found in sums.items()}


async def _statements(ship: Ship) -> dict[str, Counter[str]]:
    """One think: its statements by their first word, in the journal, the Ward Room and the event log."""
    stores = {"journal": ship.journal, "ward_room": ship.ward_room, "event_log": ship.runtime.event_log}
    sent: dict[str, list[str]] = {name: [] for name in stores}
    for name, store in stores.items():
        await store._db.set_trace_callback(sent[name].append)
    await ship.think()
    return {name: Counter(text.split()[0] for text in texts) for name, texts in sent.items()}


async def _committed(tmp_path: Path) -> list[dict[str, Any]]:
    """The rows that a second connection to the journal's file sees: what was committed."""
    async with aiosqlite.connect(tmp_path / "cognitive_journal.db") as other:
        other.row_factory = aiosqlite.Row
        cursor = await other.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
        return [dict(row) for row in await cursor.fetchall()]


@pytest.mark.parametrize(("saved", "at_limit", "marker_age"), [
    pytest.param(False, None, 0.0, id="one-cooldown-back"),
    pytest.param(True, 0, POST_AGE, id="from-the-saved-position"),
])
async def test_a_think_writes_one_row_for_each_source_and_channel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, at_limit: int | None, marker_age: float,
) -> None:
    """Every column. The marker stands at the post that was read, or, without saved positions, at the time of the read."""
    async with _ship(tmp_path, monkeypatch, saved=saved) as ship:
        ship.agent.answers = [_answer_of_cycle("cycle-1")]
        read_at = ship.clock.now
        await ship.think()

        def row(source: str, channel_id: str, read_up_to: float, limit: int | None) -> dict[str, Any]:
            return {
                "at": read_at, "agent_id": AGENT, "channel_id": channel_id, "outcome": "thought", "items": 1, "shown": 1,
                "left_out": 0, "pushed": 0, "missed": 0, "recovered": 0, "source": source, "cycle_id": "cycle-1",
                "read_at": read_at, "read_up_to": read_up_to, "read_failed": 0, "at_limit": limit,
                "label": None if channel_id else ANY,  # AD-1459: tests/test_ad1459_labels_and_added_sources.py
            }

        assert await _rows(ship) == [
            row("alerts", "", read_at, 0),
            row("events", "", read_at, 0),
            row("ward_room", "", read_at, at_limit),
            row("ward_room", ship.channels[DEPARTMENT].id, read_at - marker_age, 0),
        ]


async def test_a_receipt_says_what_was_left_out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """13 posts, 12 alerts and 12 events. The numbers of alerts and events shown are the gather's own limits."""
    async with _ship(tmp_path, monkeypatch, saved=True) as ship:
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        alerts = ship.runtime.bridge_alerts
        for _ in range(11):
            alerts._record(alerts.get_recent_alerts()[0])
            await _write_at(ship.runtime.event_log, ship.clock.now - EVENT_AGE)
        await ship.think()
        found = {
            (row["source"], bool(row["channel_id"])):
                (row["items"], row["shown"], row["left_out"], row["missed"], row["at_limit"])
            for row in await _rows(ship)
        }
        assert found == {
            ("alerts", False): (5, 5, 0, 0, 1),
            ("events", False): (10, 10, 0, 0, 1),
            ("ward_room", False): (13, 5, 8, 0, 0),
            ("ward_room", True): (13, 5, 8, 0, 0),
        }


@pytest.mark.parametrize(("saved", "shortened", "whole"), [
    pytest.param(False, False, None, id="one-cooldown-back"),
    pytest.param(True, False, 1, id="from-the-saved-position"),
    pytest.param(True, True, 1, id="shortened-during-the-think"),
])
async def test_a_channel_with_more_than_one_list_holds_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, shortened: bool, whole: int | None,
) -> None:
    """At most the newest 500 items of a channel are listed, and what stands behind them is not counted. In the last case
    retention takes ten of them during the think, so the counter's own list, made after it, is no longer full."""
    async with _ship(tmp_path, monkeypatch, saved=saved) as ship:
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3)
        old = made[10:20]
        store = ship.ward_room._db
        await store.execute(f"UPDATE threads SET pinned = 1 WHERE id NOT IN ({', '.join('?' * len(old))})", old)
        await store.commit()

        async def _retention() -> None:
            pruned = await ship.ward_room.prune_old_threads(retention_days=0)
            assert set(pruned["pruned_thread_ids"]) == set(old), "premise: ten listed threads are deleted"

        if shortened:
            ship.agent.during = _retention
        await ship.think()
        limits = {bool(row["channel_id"]): row["at_limit"] for row in await _rows(ship) if row["source"] == "ward_room"}
        assert limits == {False: whole, True: 1}


@pytest.mark.parametrize(("source", "how"), [
    pytest.param("alerts", "alerts", id="alerts"),
    pytest.param("events", "events", id="events"),
    pytest.param("ward_room", "ward-room", id="ward-room"),
    pytest.param("events", "stopped", id="events-not-open"),
])
async def test_a_failed_source_keeps_the_time_of_the_last_reading_that_was_had(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, how: str,
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        read_at = ship.clock.now
        await ship.think()
        before = len(await _rows(ship))
        now = ship.clock.now = read_at + 600
        if how == "stopped":
            await ship.runtime.event_log.stop()
        else:
            _break(ship, monkeypatch, how)
        await ship.think()
        found = _sources((await _rows(ship))[before:])
        good = {"alerts": (0, now, 0), "events": (0, now, 0), "ward_room": (0, now, None)}
        assert {name: (row["read_failed"], row["read_up_to"], row["at_limit"]) for name, row in found.items()} == {
            **good, source: (1, read_at, None),
        }


async def test_a_source_that_was_never_read_without_an_error_has_no_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        _break(ship, monkeypatch, "alerts")
        await ship.think()
        row = _sources(await _rows(ship))["alerts"]
        assert (row["read_failed"], row["read_up_to"]) == (1, None)


@pytest.mark.parametrize("ending", ["no-answer", "raises"])
async def test_a_think_without_an_answer_was_shown_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    """Eight posts wait, five are gathered. Nothing was shown and nobody was told of the other three."""
    async with _ship(tmp_path, monkeypatch, saved=True) as ship:
        for number in range(7):
            await ship.thread(DEPARTMENT, f"T{number}")
        if ending == "raises":
            ship.agent.answers = [ValueError("the think broke")]
            with pytest.raises(ValueError):
                await ship.think()
        else:
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        rows = await _rows(ship)
        assert {(row["outcome"], row["cycle_id"]) for row in rows} == {("failed", "")}
        assert {name: (row["items"], row["shown"], row["left_out"]) for name, row in _sources(rows).items()} == {
            "alerts": (1, 0, 0), "events": (1, 0, 0), "ward_room": (8, 0, 0),
        }
        assert len(rows) == 3, "premise: no marker moved, so the counter has nothing to say"


async def test_a_think_that_is_skipped_has_no_receipt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Nobody was asked. The counter's row, for the marker that moved in the gather, stays what it was."""
    async with _ship(tmp_path, monkeypatch) as ship:
        ship.make_idle()
        await ship.think()
        (row,) = await _rows(ship)
        assert row["outcome"] == "skipped" and {name: row[name] for name in NO_RECEIPT} == NO_RECEIPT
        body = (await _receipts(_vessel(ship))).json()
        assert body["receipts"] == [] and [found["outcome"] for found in body["without_receipt"]] == ["skipped"]


async def test_a_source_that_is_not_read_has_no_row(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ship without bridge alerts, and an agent without a department, for whom the Ward Room is not read."""
    async with _ship(tmp_path, monkeypatch) as ship:
        ship.runtime.bridge_alerts = None
        ship.runtime.ontology.get_agent_department = lambda _type: None
        monkeypatch.setattr("probos.cognitive.standing_orders.get_department", lambda _type: None)
        await ship.think()
        assert [row["source"] for row in await _rows(ship)] == ["events"]


@pytest.mark.parametrize("broken", ["nothing", "alerts", "events", "ward-room"])
async def test_on_the_agent_gets_what_it_gets_when_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, broken: str,
) -> None:
    """Two thinks at one time, first off and then on: the same context, and the same two prompts from it."""
    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        if broken != "nothing":
            _break(ship, monkeypatch, broken)
        now = ship.clock.now
        await ship.think()
        _turn_on(ship)
        ship.clock.now = now
        await ship.think()
        off, on = ship.agent.contexts
        assert on == off
        ship.agent, _llm = one_slot_agent()
        await _prompts(ship, off)  # the first rendering may note things in the agent's working memory
        assert await _prompts(ship, on) == await _prompts(ship, off)


async def test_off_the_counter_writes_the_statement_of_today(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        sent: list[str] = []
        await ship.journal._db.set_trace_callback(sent.append)
        await ship.think()
        (statement,) = [text for text in sent if text.startswith("INSERT")]
        assert statement.startswith(COUNTER_INSERT)


async def test_the_receipt_itself_adds_one_write_and_no_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The counter runs in both arms, so the difference is the receipt alone."""
    counts: list[dict[str, Counter[str]]] = []
    for on in (False, True):
        folder = tmp_path / str(on)
        folder.mkdir()
        async with _ship(folder, monkeypatch, on=on) as ship:
            counts.append(await _statements(ship))
    off, on_counts = counts
    assert off["ward_room"] and off["event_log"], "premise: both were read"
    assert (on_counts["ward_room"], on_counts["event_log"]) == (off["ward_room"], off["event_log"])
    assert on_counts["journal"]["INSERT"] - off["journal"]["INSERT"] == 1
    assert on_counts["journal"]["SELECT"] == off["journal"]["SELECT"]


async def test_the_one_setting_also_brings_the_counters_reads_and_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The startup's own wiring, with ``ward_room_read_positions`` off in both arms: the whole difference of the setting.
    The counter reads the positions twice and lists each channel whose marker moved (that statement begins with WITH)."""
    counts: list[dict[str, Counter[str]]] = []
    moved = 0
    for on in (False, True):
        folder = tmp_path / str(on)
        folder.mkdir()
        async with _ship(folder, monkeypatch, on=False) as ship:
            config = SystemConfig()
            if on:
                config.proactive_cognitive.perception_receipts_enabled = True
            vessel = _vessel(ship, config=config)
            ship.loop.set_perception_receipts(finalize_module._wire_perception_receipts(runtime=vessel, config=config))
            ship.loop.set_ward_room_read_shadow(finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config))
            before = await ship.ward_room.get_last_seen(AGENT)
            counts.append(await _statements(ship))
            after = await ship.ward_room.get_last_seen(AGENT)
            moved = sum(after[channel_id] > before[channel_id] for channel_id in before)
    off, on_counts = counts
    assert moved and off["ward_room"] and off["event_log"], "premise: both were read, and a marker moved"
    assert off["journal"] == Counter()
    assert on_counts["journal"] == Counter(BEGIN=2, INSERT=2, COMMIT=2)
    assert on_counts["ward_room"] - off["ward_room"] == Counter(SELECT=2, WITH=moved)
    assert on_counts["event_log"] == off["event_log"]


async def test_with_the_ages_on_the_line_for_a_failed_source_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _ship(tmp_path, monkeypatch, ages=True) as ship:
        _break(ship, monkeypatch, "alerts")
        await ship.think()
        (context,) = ship.agent.contexts
        assert context["sources_not_read"] == {"alerts": "none since the ship started"}
        assert _sources(await _rows(ship))["alerts"]["read_failed"] == 1


@pytest.mark.parametrize(("case", "expected"), [
    pytest.param("answered", (8, 8, []), id="answered"),
    pytest.param("skipped", (13, 0, ["skipped"]), id="skipped"),
    pytest.param("shown-later", (8, 13, ["recovery"]), id="shown-later"),
])
async def test_the_count_of_missed_posts_comes_from_the_receipts_route(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[int, int, list[str]],
) -> None:
    """#2311's report with its own setting off, and the same numbers from one answer of the receipts' route alone.

    13 posts wait. A think that answers is shown five. A skipped one is shown none. In the last case the first think
    fails, and the next one is shown five of its misses. ``expected``: the posts never shown, the misses that stand in
    receipts, and the outcomes of the rows that belong to none.
    """
    async with _ship(tmp_path, monkeypatch) as ship:
        config = SystemConfig()
        config.proactive_cognitive.perception_receipts_enabled = True
        assert config.proactive_cognitive.ward_room_read_positions == "off"
        vessel = _vessel(ship, config=config)
        counter = finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config)
        counter._clock = ship.clock
        ship.loop.set_ward_room_read_shadow(counter)
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        if case == "skipped":
            ship.make_idle()
        elif case == "shown-later":
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        await ship.think()
        report = (await _get(vessel)).json()
        body = (await _receipts(vessel)).json()
        assert [(row["channel"], row["items"]) for row in report["channels"]] == [(DEPARTMENT, 13)]
        assert _report_from(body) == {
            (row["agent_id"], row["channel_id"]): {name: row[name] for name in (*COUNTS, "missed_no_think", "never_shown")}
            for row in report["channels"]
        }
        assert body["limit_reached"] is False
        in_receipts = sum(row["missed"] for row in body["receipts"])
        others = [row["outcome"] for row in body["without_receipt"]]
        assert (report["never_shown"], in_receipts, others) == expected


async def test_erasing_a_thread_leaves_nothing_of_it_in_a_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Captain's own erase, after a think that was shown the thread, an alert and an event."""
    async with _ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "Heliotrope", author="zenobia")
        await ship.think()
        assert "Heliotrope" in repr(ship.agent.contexts), "premise: it was shown"
        ship.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await ship.ward_room.erase_record("thread", made.id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        rows = await _rows(ship)
        assert set(_sources(rows)) == {"alerts", "events", "ward_room"}
        kept = repr(rows)
        for word in (made.id, "Heliotrope", "zenobia", "Relay", "peer", "Trust drop", "trust_network", "backdated"):
            assert word not in kept


async def _columns(journal: CognitiveJournal) -> list[tuple[Any, ...]]:
    """Name, type, not-null and default of each column, in table order."""
    cursor = await journal._db.execute("PRAGMA table_info(ward_room_reads)")
    return [tuple(row)[1:5] for row in await cursor.fetchall()]


@pytest.mark.parametrize("had", [pytest.param(0, id="none-of-the-columns"), pytest.param(2, id="two-of-the-columns")])
async def test_an_older_journal_gains_the_columns_and_keeps_its_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, had: int,
) -> None:
    """The older journal has the table of AD-1438 and one row, or its first start with the change failed at the third
    column. It is started twice, and then looks like a new one."""
    older = CognitiveJournal(db_path=str(tmp_path / "older.db"))
    fresh = CognitiveJournal(db_path=str(tmp_path / "fresh.db"))
    try:
        with monkeypatch.context() as patched:
            begun = journal_module._RECEIPT_COLUMNS[:had]
            broken = (("broken", "NOT A STATEMENT", ""),) if had else ()
            patched.setattr(journal_module, "_RECEIPT_COLUMNS", begun + broken)
            await older.start()
            names = [column[0] for column in await _columns(older)]
            assert names == [
                *journal_module._WARD_ROOM_READ_COLUMNS, *(column[0] for column in begun),
            ], "premise: the table as it was"
            assert await older.record_ward_room_reads([_journal_row(START)]) == 1
        for _ in range(2):
            await older.stop()
            await older.start()
        await fresh.start()
        assert await _columns(older) == await _columns(fresh)
        cursor = await older._db.execute("SELECT * FROM ward_room_reads")
        (row,) = [dict(found) for found in await cursor.fetchall()]
        assert row == {**_journal_row(START), **NO_RECEIPT}
        assert [found["read_at"] for found in await older.get_perception_rows(0.0, START + 1)] == [None]
    finally:
        await older.stop()
        await fresh.stop()


async def test_without_the_columns_the_counter_goes_on_and_no_receipt_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(journal_module, "_RECEIPT_COLUMNS", (("source", "NOT A STATEMENT", ""),))
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    row = {**_journal_row(START), "read_at": START}
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        assert [record.getMessage()[:7] for record in caplog.records if record.name == journal_module.__name__] == [
            "AD-1454",
        ]
        assert await journal.record_perception_receipts([row]) == 0
        assert await journal.record_ward_room_reads([row]) == 1
        assert await journal.get_perception_rows(0.0, START + 1) is None
    finally:
        await journal.stop()


@pytest.mark.parametrize("failure", ["raises", "kept-nothing"])
async def test_a_receipt_that_cannot_be_written_changes_no_think_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str,
) -> None:
    """The counter's row of the first think is still written, with the time of its read."""
    async with _ship(tmp_path, monkeypatch) as ship:
        broken = AsyncMock(side_effect=RuntimeError("no store")) if failure == "raises" else AsyncMock(return_value=0)
        monkeypatch.setattr(ship.journal, "record_perception_receipts", broken)
        first = ship.clock.now
        with caplog.at_level(logging.DEBUG, logger=WRITER):
            for _ in range(2):
                await ship.think()
        assert len(ship.agent.contexts) == 2
        assert [record.levelno for record in caplog.records if record.name == WRITER] == [logging.WARNING, logging.DEBUG]
        assert [row["read_at"] for row in await _rows(ship)] == [first]


@pytest.mark.parametrize(("on", "held"), [
    pytest.param(True, 1, id="the-receipt"),
    pytest.param(True, 2, id="the-channel-rows"),
    pytest.param(False, 1, id="off"),
])
async def test_a_stop_of_the_loop_waits_for_both_records_of_a_think(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, on: bool, held: int,
) -> None:
    """The loop is stopped after an answer, between the INSERT of one record and its commit (the first is the receipt's,
    the second the counter's). With receipts on, both are committed before the think ends as cancelled. Off, there is the
    counter alone, and the stop does not wait for it, as before this change."""
    async with _ship(tmp_path, monkeypatch, on=on) as ship:
        reached, go = asyncio.Event(), asyncio.Event()
        commit = ship.journal._db.commit
        commits: list[int] = []

        async def _held_commit() -> None:
            commits.append(len(commits) + 1)
            if len(commits) == held:
                reached.set()
                await go.wait()
            await commit()

        monkeypatch.setattr(ship.journal._db, "commit", _held_commit)
        task = ship.loop._task = asyncio.create_task(ship.think())
        stop: asyncio.Task[None] | None = None
        try:
            await asyncio.wait_for(reached.wait(), 30)
            stop = asyncio.create_task(ship.loop.stop())
            for _ in range(20):  # the cancellation lands while the commit waits
                await asyncio.sleep(0)
            assert stop.done() is not on
        finally:
            go.set()
            await (stop or asyncio.create_task(ship.loop.stop()))
        assert task.cancelled(), "the cancellation still ends the think"
        assert len(ship.agent.contexts) == 1, "premise: cancelled after the one answer"
        kept = [(row["source"], bool(row["channel_id"]), row["read_at"] is not None) for row in await _committed(tmp_path)]
        assert kept == ([
            ("alerts", False, True), ("events", False, True), ("ward_room", False, True), ("ward_room", True, True),
        ] if on else [])


async def test_the_captain_reads_the_receipts_newest_first(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        for number in range(2):
            ship.agent.answers.append(_answer_of_cycle(f"cycle-{number}"))
            await ship.think()
        vessel = _vessel(ship)
        vessel.config.proactive_cognitive.perception_receipts_enabled = True
        body = (await _receipts(vessel, "?hours=1")).json()
        assert (body["enabled"], body["available"], body["hours"]) == (True, True, 1)
        assert (body["limit_reached"], body["without_receipt"]) == (False, [])
        assert [(row["cycle_id"], row["source"], row["channel_id"]) for row in body["receipts"]] == [
            ("cycle-1", "alerts", ""), ("cycle-1", "events", ""), ("cycle-1", "ward_room", ""),
            ("cycle-0", "alerts", ""), ("cycle-0", "events", ""), ("cycle-0", "ward_room", ""),
            ("cycle-0", "ward_room", ship.channels[DEPARTMENT].id),
        ]
        cut = (await _receipts(vessel, "?limit=1")).json()
        assert (len(cut["receipts"]), cut["limit_reached"]) == (1, True)
        assert (await _receipts(vessel, "?agent_id=nobody")).json()["receipts"] == []


@pytest.mark.parametrize("case", ["no-journal", "the-query-fails"])
async def test_the_route_says_when_it_has_no_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    """The query fails because the table is gone; the log then says what the caller gets instead."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        if case == "the-query-fails":
            await ship.journal._db.execute("DROP TABLE ward_room_reads")
        vessel = _vessel(ship, **({"cognitive_journal": None} if case == "no-journal" else {}))
        with caplog.at_level(logging.DEBUG, logger=journal_module.__name__):
            body = (await _receipts(vessel)).json()
    assert (body["available"], body["enabled"], body["limit_reached"]) == (False, False, False)
    assert (body["receipts"], body["without_receipt"]) == ([], [])
    told = [record.getMessage() for record in caplog.records if record.getMessage().startswith("AD-1454")]
    assert ["given as unavailable" in text for text in told] == ([True] if case == "the-query-fails" else [])


@pytest.mark.parametrize("query", ["?hours=0", "?hours=169", "?limit=0", "?limit=1001"])
async def test_the_route_refuses_a_value_out_of_range(query: str) -> None:
    assert (await _receipts(SimpleNamespace(), query)).status_code == 422


async def test_a_receipt_stays_small(tmp_path: Path) -> None:
    """The average growth of a real database file over 1,000 receipts of three rows, with ids of the usual length."""
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))

    async def _size() -> int:
        pages = await (await journal._db.execute("PRAGMA page_count")).fetchone()
        page = await (await journal._db.execute("PRAGMA page_size")).fetchone()
        return int(pages[0]) * int(page[0])

    await journal.start()
    try:
        before = await _size()
        for batch in range(10):
            rows = [
                {
                    **_journal_row(at), "agent_id": "a" * 30, "channel_id": "", "items": 7, "shown": 5, "left_out": 2,
                    "source": source, "cycle_id": "c" * 12, "read_at": at, "read_up_to": at, "at_limit": 0,
                }
                for at in (START + batch * 100 + number for number in range(100))
                for source in ("alerts", "events", "ward_room")
            ]
            assert await journal.record_perception_receipts(rows) == 300
        cursor = await journal._db.execute("SELECT COUNT(*) FROM (SELECT DISTINCT agent_id, read_at FROM ward_room_reads)")
        assert (await cursor.fetchone())[0] == 1000, "premise: 1,000 receipts"
        grown = (await _size() - before) / 1000
        assert 0 < grown <= 600, f"{grown} bytes for each receipt"
    finally:
        await journal.stop()


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert ProactiveCognitiveConfig().perception_receipts_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(perception_receipts_enabled=value)


@pytest.mark.parametrize("case", ["off", "on", "on-without-a-journal"])
async def test_the_wiring_needs_the_setting_and_a_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The writer and the counter come together, with the counter's own setting off."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        config = SystemConfig()
        if case != "off":
            config.proactive_cognitive.perception_receipts_enabled = True
        vessel = _vessel(ship, config=config, **({"cognitive_journal": None} if "without" in case else {}))
        writer = finalize_module._wire_perception_receipts(runtime=vessel, config=config)
        counter = finalize_module._wire_ward_room_read_shadow(runtime=vessel, config=config)
        assert (writer is not None, counter is not None) == (case == "on", case == "on")


def test_startup_hands_the_writer_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    assert loop._perception_receipts is None
    writer = SimpleNamespace()
    loop.set_perception_receipts(writer)
    assert loop._perception_receipts is writer
    source = inspect.getsource(finalize_module.finalize_startup)
    calls = [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Call)]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_perception_receipts"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(given) == 1 and given[0].lineno < starts[0].lineno
    # AD-1457 (#2325): the runtime's own writer, which the other thinks have too when the loop is off.
    assert ast.unparse(given[0].args[0]) == "_receipts"
