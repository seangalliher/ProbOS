"""AD-1453 (#2316): a source that could not be read says how old the agent's last reading is, and an age shows a stop.

Real objects, the clock and the stand-ins are those of tests/test_ad1444_context_ages.py, whose stocked ship and prompt
helpers are used here. The vessel clock is a real one without a database: its one stop is given to ``start``. Where a
case is about a think that fails or never asks, the agent is the stand-in of tests/test_ad1438_ward_room_read_shadow.py,
which has the same id. Nothing sleeps. The loop's switch and its clock are set directly, so that on a tree without the
change a case goes red on the prompt and not on a missing method.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
from pathlib import Path
from typing import Any

import pytest

from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import finalize_startup
from probos.substrate.vessel_clock import VesselClock
from tests.test_ad1438_ward_room_read_shadow import Agent, answer
from tests.test_ad1444_context_ages import NOW, SOURCES, _ages, _blocks, _break, _gather, _prompts, _stocked_ship

READINGS = "_source_readings"
NONE_YET = "none since the ship started"
#: The marks of the stocked ship's post, alert and event (252, 65 and 7200 s old) after a stop of 30 s.
MARKS_AFTER_A_STOP = (
    " [4m 12s ago; the ship ran 3m 42s of that]",
    " [1m 5s ago; the ship ran 35s of that]",
    " [2h 0m ago; the ship ran 1h 59m of that]",
)


def _line(source: str, last: str) -> str:
    """What both prompts say under the heading of a source that could not be read."""
    return f"{SOURCES[source][2]} [Your last reading here without an error: {last}.]"


async def _clock_with_a_stop(start: float, end: float) -> VesselClock:
    """A vessel clock that recorded one stop of the ship."""
    clock = VesselClock(wall_fn=lambda: end)
    interval = await clock.start(previous_shutdown_wall=start)
    assert interval is not None and interval.seconds == end - start, "premise: the stop was recorded"
    return clock


@pytest.mark.parametrize(("source", "saved"), [
    pytest.param("ward-room", False, id="ward-room"),
    pytest.param("ward-room", True, id="ward-room-from-the-saved-position"),
    pytest.param("alerts", False, id="alerts"),
    pytest.param("events", False, id="events"),
])
async def test_a_failed_source_says_how_old_the_last_reading_is(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str, saved: bool,
) -> None:
    """From an answered think, over a read that fails ten minutes later, to the prompt that the model gets."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._from_saved_position = saved
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, source)
        chain, _single = await _prompts(ship, await _gather(ship))
        await ship.think()
        asked, _snapshot = llm.calls[-1]
        chain_heading, single_heading, _first = SOURCES[source]
        assert f"{chain_heading}\n  {_line(source, '10m 0s ago')}" in chain
        assert f"{single_heading}\n  {_line(source, '10m 0s ago')}" in asked


@pytest.mark.parametrize("between", ["failed-think", "idle", "answered-with-a-failed-read"])
async def test_a_reading_that_no_answered_think_had_is_not_the_last_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, between: str,
) -> None:
    """Five minutes after an answered think comes one that gives the agent no reading of the events."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        reader, ship.agent = ship.agent, Agent()
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 300
        if between == "failed-think":
            ship.agent.answers.append(answer("", success=False))
        elif between == "idle":
            ship.make_idle()
        else:
            _break(ship, monkeypatch, "events")
        await ship.think()
        assert len(ship.agent.contexts) == (1 if between == "idle" else 2), "premise: who was asked"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        ship.agent = reader
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt


@pytest.mark.parametrize("step", ["standing-notices", "read-positions"])
async def test_a_think_that_is_cancelled_after_its_answer_keeps_its_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, step: str,
) -> None:
    """The loop is stopped, as active shedding pauses it, while the answered think waits in one of its next steps.

    This ship has no read counter (AD-1438), so the case says nothing about what a cancellation does to its counts.
    """
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._from_saved_position = True
        reached = asyncio.Event()

        async def held(*_args: Any, **_wanted: Any) -> None:
            reached.set()
            await asyncio.Event().wait()

        read_at = ship.clock.now
        with monkeypatch.context() as patched:
            if step == "standing-notices":
                patched.setattr(ship.loop, "_settle_standing_interest_notices", held)
            else:
                patched.setattr(ship.ward_room, "update_last_seen", held)
            try:
                task = ship.loop._task = asyncio.create_task(ship.think())
                await asyncio.wait_for(reached.wait(), 30)
            finally:  # also when the step is not reached: the think ends before the patches and the stores go
                await ship.loop.stop()
        assert task.cancelled() and len(llm.calls) == 1, "premise: cancelled after the one answer"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt


async def test_without_an_earlier_reading_the_line_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        _break(ship, monkeypatch, "alerts")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("alerts", NONE_YET) in prompt


@pytest.mark.parametrize("source", ["events", "ward-room"])
async def test_a_store_that_is_not_open_is_not_a_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    """Nothing is patched to raise: the store itself was stopped after the last answered think."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        read_at = ship.clock.now
        await ship.think()
        ship.clock.now = read_at + 600
        await (ship.runtime.event_log if source == "events" else ship.ward_room).stop()
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line(source, "10m 0s ago") in prompt


async def test_a_reading_is_as_old_as_the_moment_before_it_began(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The read of the events takes 30 s, and the Ward Room is read after it."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        log = ship.runtime.event_log
        query = log.query

        async def slow(**wanted: Any) -> list[dict[str, Any]]:
            ship.clock.now += 30
            return await query(**wanted)

        read_at = ship.clock.now
        with monkeypatch.context() as patched:
            patched.setattr(log, "query", slow)
            await ship.think()
        assert ship.clock.now > read_at + 30, "premise: the read took its time"
        ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "events")
        _break(ship, monkeypatch, "ward-room")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", "10m 0s ago") in prompt
            assert _line("ward-room", "10m 0s ago") in prompt


async def test_a_gather_has_one_reading_for_each_source_and_the_agent_gets_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What a receipt of a think can store (#2325), and that it stays out of what the agent is handed."""
    reading = _ages().SourceReading
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.agent = Agent()
        read_at = ship.clock.now
        await ship.think()
        now = ship.clock.now = read_at + 600
        _break(ship, monkeypatch, "alerts")
        parts = await _gather(ship)
        assert parts[READINGS] == {
            "alerts": reading(read_at=now, failed=True, read_up_to=read_at),
            "events": reading(read_at=now, failed=False, read_up_to=now),
            "ward_room": reading(read_at=now, failed=False, read_up_to=now),
        }
        assert len(ship.agent.contexts) == 1 and READINGS not in ship.agent.contexts[0]


async def test_a_source_that_is_not_read_has_no_reading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ship without alerts and events, and an agent without a department, for whom the Ward Room is not read."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.runtime.bridge_alerts = ship.runtime.event_log = None
        ship.runtime.ontology.get_agent_department = lambda _type: None
        monkeypatch.setattr("probos.cognitive.standing_orders.get_department", lambda _type: None)
        parts = await _gather(ship)
        assert READINGS not in parts and "sources_not_read" not in parts


async def test_the_ages_after_a_stop_say_how_long_the_ship_ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """All three kinds of item, in both prompts, through the loop's own clock."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, llm):
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        parts = await _gather(ship)
        chain_blocks, single_blocks = _blocks(parts, MARKS_AFTER_A_STOP)
        chain, _single = await _prompts(ship, parts)
        await ship.think()
        asked, _snapshot = llm.calls[-1]
        for block in chain_blocks:
            assert block in chain
        for block in single_blocks:
            assert block in asked


@pytest.mark.parametrize(("made_at", "stop", "expected"), [
    pytest.param(NOW - 3600, (NOW - 3000, NOW - 600), "1h 0m ago; the ship ran 20m 0s of that", id="before-the-stop"),
    pytest.param(NOW - 1800, (NOW - 3000, NOW - 600), "30m 0s ago; the ship ran 10m 0s of that", id="during-the-stop"),
    pytest.param(NOW - 300, (NOW - 3000, NOW - 600), "5m 0s ago", id="after-the-stop"),
    pytest.param(NOW - 300, (NOW - 101, NOW - 100), "5m 0s ago; the ship ran 4m 59s of that", id="a-second-long"),
    pytest.param(NOW - 300, (NOW - 100.5, NOW - 100), "5m 0s ago", id="shorter-than-a-second"),
    pytest.param(
        NOW - 3630, (NOW - 101, NOW - 100), "1h 0m 30s ago; the ship ran 1h 0m 29s of that", id="hours-that-look-alike",
    ),
    pytest.param(
        NOW - 190_000, (NOW - 101, NOW - 100), "2d 4h 46m 40s ago; the ship ran 2d 4h 46m 39s of that",
        id="days-that-look-alike",
    ),
    pytest.param(NOW - 3630, (NOW - 9000, NOW - 8000), "1h 0m ago", id="hours-after-the-stop"),
])
async def test_an_age_over_a_stop_gives_both_times(made_at: float, stop: tuple[float, float], expected: str) -> None:
    """Two numbers that ``format_duration`` prints alike are told to the second; without a stop nothing is added."""
    assert _ages().item_age(made_at, NOW, await _clock_with_a_stop(*stop)) == expected


def test_a_number_that_no_float_can_hold_gives_no_number() -> None:
    """AD-1444's finding: it raised OverflowError."""
    assert _ages().item_age(10**400, NOW) == "age unknown"


def test_a_reading_belongs_to_the_agent_that_had_it() -> None:
    readings = _ages().SourceReadings()
    had: dict[str, Any] = {}
    readings.note(had, "a1", "alerts", NOW, failed=False)
    readings.keep("a1", had[READINGS])
    told = {}
    for agent_id in ("a1", "a2"):
        context: dict[str, Any] = {}
        readings.note(context, agent_id, "alerts", NOW + 60, failed=True)
        told[agent_id] = context["sources_not_read"]["alerts"]
    assert told == {"a1": "1m 0s ago", "a2": NONE_YET}


@pytest.mark.parametrize("back", [pytest.param(3600.0, id="an-hour"), pytest.param(0.5, id="half-a-second")])
def test_a_clock_that_was_set_back_gives_no_number(back: float) -> None:
    """One clock makes both times, so the second that an item's time may be ahead (AD-1444) does not apply."""
    readings = _ages().SourceReadings()
    had: dict[str, Any] = {}
    readings.note(had, "a1", "events", NOW, failed=False)
    readings.keep("a1", had[READINGS])
    context: dict[str, Any] = {}
    readings.note(context, "a1", "events", NOW - back, failed=True)
    assert context["sources_not_read"]["events"] == "age unknown"


async def test_off_nothing_is_kept_or_said(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Off since the start: a clock with a stop changes no byte of either prompt, and a think keeps nothing."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        await _gather(ship)  # the first gather may note things in the agent's working memory
        before = await _prompts(ship, await _gather(ship))
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        parts = await _gather(ship)
        assert await _prompts(ship, parts) == before
        assert READINGS not in parts and "sources_not_read" not in parts
        await ship.think()
        ship.loop._context_ages = True
        _break(ship, monkeypatch, "events")
        for prompt in await _prompts(ship, await _gather(ship)):
            assert _line("events", NONE_YET) in prompt


async def test_on_sends_no_statement_more_than_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The SQL that one gather sends to the Ward Room and to the event log, with the values in it."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        ship.loop._vessel_clock = await _clock_with_a_stop(ship.clock.now - 50, ship.clock.now - 20)
        sent: list[str] = []
        for database in (ship.ward_room._db, ship.runtime.event_log._db):
            await database.set_trace_callback(sent.append)
        await _gather(ship)
        off = list(sent)
        sent.clear()
        ship.loop._context_ages = True
        await _gather(ship)
        assert off and sent == off


def test_startup_hands_the_vessel_clock_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    clock = VesselClock()
    assert loop._vessel_clock is None
    loop.set_vessel_clock(clock)
    assert loop._vessel_clock is clock
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    given = [
        node for node in calls
        if getattr(node.func, "attr", None) == "set_vessel_clock" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(given) == 1 and given[0].lineno < starts[0].lineno
    assert ast.unparse(given[0].args[0]) == "getattr(runtime, 'vessel_clock', None)"
