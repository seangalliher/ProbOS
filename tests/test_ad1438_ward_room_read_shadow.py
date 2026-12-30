"""AD-1438 (#2311): the counter of Ward Room posts an agent's read marker passed without the agent being shown them.

Real objects: WardRoomService, CognitiveJournal and ProactiveCognitiveLoop on temporary databases, with a controlled
clock. The runtime is the minimal stand-in of #2312's reproduction, and the agent records what it is given and answers
[NO_RESPONSE]; where the agent sheds a think, it is a real CognitiveAgent with a real ConcurrencyManager, and only its
model is a double. The report is read through the real route over httpx's ASGI transport. No model runs and nothing
sleeps. ``open_ship`` and ``one_slot_agent`` are also used by tests/test_bf1174_saved_read_position.py.
"""

from __future__ import annotations

import ast
import inspect
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from probos.cognitive import journal as journal_module
from probos.cognitive import ward_room_read_shadow as shadow_module
from probos.cognitive.concurrency_manager import ConcurrencyManager
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.ward_room_read_shadow import READ_SKIPPED, READ_THOUGHT, WardRoomReadShadow
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.duty_schedule import DutyScheduleTracker
from probos.proactive import ProactiveCognitiveLoop
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup.finalize import _wire_ward_room_read_shadow, finalize_startup
from probos.ward_room.service import WardRoomService
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from probos.ward_room_router import WardRoomRouter, _notice_post_ids
from tests.test_ad1228_standing_interest_e2e import _agent_class, _RecordingLLM
from tests.test_ad1393_s3a_shadow_attention_policy import _router

START = 1_800_000_000.0
AGENT = "a1"
DEPARTMENT = "Engineering"


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> float:
        return self.now


def answer(text: str = "[NO_RESPONSE]", *, success: bool = True) -> SimpleNamespace:
    return SimpleNamespace(success=success, result=text, error="", metadata={})


class Agent:
    """Records the context of each think; answers from ``answers`` first, then [NO_RESPONSE]."""

    id = AGENT
    agent_type = "engineering_officer"

    def __init__(self) -> None:
        self.contexts: list[dict[str, Any]] = []
        self.answers: list[Any] = []
        self.during: Callable[[], Awaitable[None]] | None = None

    async def handle_intent(self, intent: Any) -> Any:
        self.contexts.append(intent.params["context_parts"])
        if self.during is not None:
            await self.during()
        reply = self.answers.pop(0) if self.answers else answer()
        if isinstance(reply, Exception):
            raise reply
        return reply


def one_slot_agent() -> tuple[Any, _RecordingLLM]:
    """A real CognitiveAgent with one slot and no queue (AD-672), and its model, which records each prompt."""
    llm = _RecordingLLM()
    agent = _agent_class(Agent.agent_type)(llm_client=llm, agent_id=AGENT)
    llm.manager = ConcurrencyManager(AGENT, max_concurrent=1, queue_max_size=0)
    agent.set_concurrency_manager(llm.manager)
    return agent, llm


class Ship:
    def __init__(self, clock: Clock, ward_room: WardRoomService, journal: CognitiveJournal, channels: dict[str, Any]) -> None:
        self.clock, self.ward_room, self.journal, self.channels = clock, ward_room, journal, channels
        self.agent: Any = Agent()
        self.shadow = WardRoomReadShadow(journal=journal, ward_room=ward_room, clock=clock)
        self.loop = ProactiveCognitiveLoop(interval=120, cooldown=300)
        self.runtime = SimpleNamespace(
            ward_room=ward_room, ontology=SimpleNamespace(get_agent_department=lambda _type: "engineering"),
        )
        self.loop._runtime = self.runtime

    async def thread(self, channel: str, title: str, *, author: str = "peer", mode: str = "discuss") -> Any:
        made = await self.ward_room.create_thread(
            self.channels[channel].id, author, title, "body", author_callsign=author, thread_mode=mode,
        )
        self.clock.now += 1
        return made

    async def fill(self, channel: str, count: int, *, author: str = "peer") -> list[str]:
        """Make ``count`` threads a millisecond apart, in one statement; returns their ids, oldest first."""
        made = [(f"fill-{number}", self.clock.now + number / 1000) for number in range(count)]
        await self.ward_room._db.executemany(
            "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, author_callsign) "
            "VALUES (?, ?, ?, 'T', 'body', ?, ?, ?)",
            [(post_id, self.channels[channel].id, author, at, at, author) for post_id, at in made],
        )
        await self.ward_room._db.commit()
        self.clock.now += 10
        return [post_id for post_id, _at in made]

    async def think(self) -> None:
        """One think, then one tick, so that a later post is not made at the very time the marker holds."""
        await self.loop._think_for_agent(self.agent, Rank.COMMANDER, 0.9)
        self.clock.now += 1

    def make_idle(self) -> None:
        """No duty is due and the last thought is recent, so the loop returns before it asks the agent."""
        self.loop._duty_tracker = DutyScheduleTracker({})
        self.loop._last_proactive[AGENT] = time.monotonic()

    def shown(self) -> set[str]:
        return {item["post_id"] for item in self.agent.contexts[-1].get("ward_room_activity", [])}

    async def unread(self, channel: str) -> int:
        return (await self.ward_room.get_unread_counts(AGENT))[self.channels[channel].id]

    async def rows(self) -> list[dict[str, Any]]:
        cursor = await self.journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
        names = {channel.id: name for name, channel in self.channels.items()}
        return [{**dict(row), "channel": names[row["channel_id"]]} for row in await cursor.fetchall()]


@asynccontextmanager
async def open_ship(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, counting: bool = True) -> AsyncIterator[Ship]:
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await ward_room.start()
    await journal.start()
    try:
        by_name = {channel.name: channel for channel in await ward_room.list_channels()}
        channels = {name: by_name[name] for name in (DEPARTMENT, "All Hands", "Recreation")}
        for channel in channels.values():
            await ward_room.subscribe(AGENT, channel.id)
        clock.now += 10
        ship = Ship(clock, ward_room, journal, channels)
        if counting:
            ship.loop.set_ward_room_read_shadow(ship.shadow)
        yield ship
    finally:
        await journal.stop()
        await ward_room.stop()


def _summary(rows: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
    return [(r["channel"], r["outcome"], r["items"], r["shown"], r["pushed"], r["missed"], r["recovered"]) for r in rows]


def _taken_back(channel: str) -> tuple[Any, ...]:
    """The summary of a row that takes one miss back."""
    return (channel, "recovery", 0, 0, 0, 0, 1)


def _journal_row(at: float) -> dict[str, Any]:
    counts = dict.fromkeys(("items", "shown", "left_out", "pushed", "missed", "recovered"), 0)
    return {"at": at, "agent_id": AGENT, "channel_id": "c", "outcome": READ_THOUGHT, **counts}


async def _settle_nothing(ship: Ship) -> None:
    """Another agent's skipped think, which belongs to no channel: only the corrections that wait are written."""
    await ship.shadow.settle("a2", {}, outcome=READ_SKIPPED, own=set, shown=set(), router=None)


def _vessel(ship: Ship, **changes: Any) -> SimpleNamespace:
    config = SystemConfig()
    config.proactive_cognitive.ward_room_read_positions = "count"
    return SimpleNamespace(**{"cognitive_journal": ship.journal, "ward_room": ship.ward_room, "config": config, **changes})


async def _get(vessel: SimpleNamespace, query: str = "") -> Response:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get("/api/journal/ward-room-reads" + query)


@pytest.mark.parametrize(("case", "expected"), [
    ("busy", (DEPARTMENT, "thought", 12, 5, 0, 7, 0)),
    ("older-than-the-window", (DEPARTMENT, "thought", 2, 1, 0, 1, 0)),
    ("all-hands-notice", ("All Hands", "thought", 1, 0, 0, 1, 0)),
    ("idle", (DEPARTMENT, "skipped", 1, 0, 0, 1, 0)),
    ("not-qualified", (DEPARTMENT, "skipped", 1, 0, 0, 1, 0)),
])
async def test_a_think_counts_what_the_marker_passed_unshown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[Any, ...],
) -> None:
    """#2312's cases A to D, and the other early return: the marker reads 0 unread, and the counter says what was lost."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        if case == "busy":
            for number in range(12):
                await ship.thread(DEPARTMENT, f"T{number}")
        elif case == "older-than-the-window":
            await ship.thread(DEPARTMENT, "OLD")
            ship.clock.now += 400
            await ship.thread(DEPARTMENT, "NEW")
        elif case == "all-hands-notice":
            await ship.thread("All Hands", "NOTICE", author="captain", mode="inform")
        else:
            await ship.thread(DEPARTMENT, "WAITING")
            if case == "idle":
                ship.make_idle()
            else:
                duty = SimpleNamespace(duty_id="d1", description="d")
                ship.loop._duty_tracker = SimpleNamespace(get_due_duties=lambda _type: [duty])
                ship.loop._check_duty_qualification = AsyncMock(return_value=False)
        await ship.think()
        assert await ship.unread(expected[0]) == 0, "premise: today's marker passed everything"
        assert len(ship.agent.contexts) == (0 if expected[1] == "skipped" else 1)
        assert _summary(await ship.rows()) == [expected]


async def test_a_post_that_lands_while_the_channel_is_read_is_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread(DEPARTMENT, "FIRST")
        read = ship.ward_room.get_recent_activity

        async def _with_a_late_post(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            found = await read(channel_id, since, limit)
            if channel_id == ship.channels[DEPARTMENT].id:
                await ship.thread(DEPARTMENT, "LATE")
            return found

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", _with_a_late_post)
        await ship.think()
        assert _summary(await ship.rows()) == [(DEPARTMENT, "thought", 2, 1, 0, 1, 0)]


async def test_a_failed_think_counts_the_post_and_a_later_think_that_shows_it_takes_it_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "ONCE")
        ship.agent.answers = [answer("", success=False)]
        await ship.think()
        ship.clock.now += 10
        await ship.think()
        assert ship.shown() == {made.id}, "premise: today's window shows it again"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0), _taken_back(DEPARTMENT)]


async def test_a_think_the_agent_sheds_showed_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The real agent's only slot is taken: it answers [NO_RESPONSE] for the model, which never saw the post (AD-672)."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        ship.agent, llm = one_slot_agent()
        await ship.thread(DEPARTMENT, "SHED-POST")
        held = await llm.manager.acquire("direct_message", 8)
        await ship.think()
        await llm.manager.release(held)
        assert llm.calls == [], "premise: no model was asked"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0)]
        await ship.think()
        assert len(llm.calls) == 1 and "SHED-POST" in llm.calls[0][0], "premise: the next think shows it"
        assert _summary(await ship.rows()) == [(DEPARTMENT, "failed", 1, 0, 0, 1, 0), _taken_back(DEPARTMENT)]


async def test_a_long_window_is_counted_for_its_newest_items(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        channel_id = ship.channels[DEPARTMENT].id
        after = (await ship.ward_room.get_last_seen(AGENT))[channel_id]
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3)
        listed = await ship.ward_room.list_items_between(AGENT, channel_id, after, ship.clock.now)
        assert [item["post_id"] for item in listed] == made[3:]
        await ship.think()
        assert _summary(await ship.rows()) == [
            (DEPARTMENT, "thought", MAX_WINDOW_ITEMS, 5, 0, MAX_WINDOW_ITEMS - 5, 0),
        ]


async def test_own_posts_and_answered_threads_are_not_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread(DEPARTMENT, "MINE", author=AGENT)
        answered = await ship.thread(DEPARTMENT, "ANSWERED")
        await ship.ward_room.create_post(answered.id, AGENT, "my reply")
        ship.clock.now += 1
        remembered = await ship.thread(DEPARTMENT, "REMEMBERED")
        ship.clock.now += 400  # outside today's window: were these counted, they would be misses
        await ship.thread(DEPARTMENT, "NEW")
        ship.runtime.ward_room_router = SimpleNamespace(
            has_agent_responded=lambda agent_id, thread_id: (agent_id, thread_id) == (AGENT, remembered.id),
        )
        await ship.think()
        assert _summary(await ship.rows()) == [(DEPARTMENT, "thought", 1, 1, 0, 0, 0)]


async def test_a_pushed_post_is_counted_apart_and_a_late_push_takes_a_miss_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        for pushed_first in (True, False):
            old = await ship.thread(DEPARTMENT, "OLD")
            if pushed_first:
                ship.shadow.note_pushed(AGENT, ["", old.id])
            ship.clock.now += 400
            await ship.thread(DEPARTMENT, "NEW")
            await ship.think()
        ship.shadow.note_pushed(AGENT, [old.id])
        ship.clock.now += 400
        await ship.thread(DEPARTMENT, "LAST")
        await ship.think()
        assert _summary(await ship.rows()) == [
            (DEPARTMENT, "thought", 2, 1, 1, 0, 0),
            (DEPARTMENT, "thought", 2, 1, 0, 1, 0),
            (DEPARTMENT, "thought", 1, 1, 0, 0, 0),
            _taken_back(DEPARTMENT),
        ]


async def test_a_push_that_lands_while_the_counts_are_written_takes_the_miss_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        write = ship.journal.record_ward_room_reads

        async def _pushed_meanwhile(rows: list[dict[str, Any]]) -> int:
            ship.shadow.note_pushed(AGENT, [notice.id])
            return await write(rows)

        monkeypatch.setattr(ship.journal, "record_ward_room_reads", _pushed_meanwhile)
        await ship.think()
        await _settle_nothing(ship)
        assert _summary(await ship.rows()) == [("All Hands", "thought", 1, 0, 0, 1, 0), _taken_back("All Hands")]


async def test_a_correction_waits_until_the_journal_keeps_it_whoever_thinks_next(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        ship.shadow.note_pushed(AGENT, [notice.id])
        with monkeypatch.context() as patched:
            patched.setattr(ship.journal, "record_ward_room_reads", AsyncMock(return_value=0))
            await _settle_nothing(ship)
        assert len(await ship.rows()) == 1
        for _ in range(2):
            await _settle_nothing(ship)
        rows = await ship.rows()
        assert _summary(rows) == [("All Hands", "thought", 1, 0, 0, 1, 0), _taken_back("All Hands")]
        assert rows[1]["at"] == rows[0]["at"] < ship.clock.now
        assert rows[1]["agent_id"] == AGENT


async def test_a_miss_the_journal_did_not_keep_is_never_taken_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        notice = await ship.thread("All Hands", "NOTICE", mode="inform")
        with monkeypatch.context() as patched:
            patched.setattr(ship.journal, "record_ward_room_reads", AsyncMock(return_value=0))
            await ship.think()
        ship.shadow.note_pushed(AGENT, [notice.id])
        await _settle_nothing(ship)
        assert await ship.rows() == []


async def test_the_corrections_that_wait_are_bounded_and_written_in_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = [await ship.thread("All Hands", f"T{number}", mode="inform") for number in range(3)]
        await ship.think()
        monkeypatch.setattr(shadow_module, "MAX_REMEMBERED", 2)
        monkeypatch.setattr(shadow_module, "MAX_CORRECTIONS", 1)
        ship.shadow.note_pushed(AGENT, [thread.id for thread in made])
        for _ in range(3):
            await _settle_nothing(ship)
        assert _summary(await ship.rows()) == [
            ("All Hands", "thought", 3, 0, 0, 3, 0), _taken_back("All Hands"), _taken_back("All Hands"),
        ]


async def test_the_think_and_the_markers_are_the_same_with_the_counter_on_or_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[Any, ...]] = []
    for counting in (False, True):
        folder = tmp_path / str(counting)
        folder.mkdir()
        async with open_ship(folder, monkeypatch, counting=counting) as ship:
            for number in range(7):
                await ship.thread(DEPARTMENT, f"T{number}")
            await ship.thread("All Hands", "NOTICE", mode="inform")
            await ship.think()
            context = ship.agent.contexts[-1]
            positions = await ship.ward_room.get_last_seen(AGENT)
            seen.append((
                sorted(context), [(item["type"], item["author"], item["created_at"]) for item in context["ward_room_activity"]],
                {name: positions[channel.id] for name, channel in ship.channels.items()}, len(ship.agent.contexts),
            ))
            assert bool(await ship.rows()) is counting
    assert seen[0] == seen[1]


@pytest.mark.parametrize("broken", ["positions", "journal", "names"])
async def test_a_counter_that_raises_changes_no_think_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, broken: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        target, name = {
            "positions": (ship.ward_room, "get_last_seen"),
            "journal": (ship.journal, "record_ward_room_reads"),
            "names": (ship.loop, "_own_names"),
        }[broken]
        monkeypatch.setattr(target, name, MagicMock(side_effect=RuntimeError("no store")))
        with caplog.at_level(logging.DEBUG, logger=shadow_module.__name__):
            for title in ("ONE", "TWO"):
                await ship.thread("All Hands", title, mode="inform")
                await ship.think()
        assert len(ship.agent.contexts) == 2
        assert [r.levelno for r in caplog.records if r.name == shadow_module.__name__] == [logging.WARNING, logging.DEBUG]


async def test_left_out_posts_are_counted_apart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The column BF-1174 fills: a post the agent was told it was not shown is not a miss."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        before = await ship.ward_room.get_last_seen(AGENT)
        told = await ship.thread(DEPARTMENT, "TOLD")
        await ship.thread(DEPARTMENT, "LOST")
        await ship.ward_room.update_last_seen(AGENT, ship.channels[DEPARTMENT].id)
        await ship.shadow.settle(
            AGENT, before, outcome=READ_THOUGHT, own=lambda: {AGENT}, shown=set(), router=None, left_out={told.id},
        )
        (row,) = await ship.rows()
        assert (row["items"], row["left_out"], row["missed"]) == (2, 1, 1)


async def test_the_router_notes_only_admitted_notices_with_the_posts_their_context_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The Captain's post is routed after six later replies, as the coalescing window allows: no notice holds its text."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        thread = await ship.thread(DEPARTMENT, "TALK")
        made: list[str] = []
        for author in ["captain"] + ["peer"] * 6:
            made.append((await ship.ward_room.create_post(thread.id, author, "a reply", author_callsign=author)).id)
            ship.clock.now += 1
        router = _router(None)
        router._ward_room = ship.ward_room
        router.find_targets = MagicMock(return_value=["a1", "a2", "a3"])
        noted: list[tuple[str, list[str]]] = []
        router._read_shadow = SimpleNamespace(note_pushed=lambda agent_id, post_ids: noted.append((agent_id, post_ids)))
        refused = SimpleNamespace(admitted=False, reason="busy")
        router._intent_bus.dispatch_async = AsyncMock(side_effect=[None, refused, None])
        await router.route_event(
            "ward_room_post_created", {"thread_id": thread.id, "post_id": made[0], "author_id": "captain"},
        )
        context = router._intent_bus.dispatch_async.call_args_list[0].args[0].context
    assert [post_id for post_id in made if f"[{post_id[:8]}]" in context] == made[-5:], "premise: the trigger is not there"
    assert noted == [("a1", [thread.id, *made[-5:]]), ("a3", [thread.id, *made[-5:]])]


def test_a_notice_names_the_thread_and_the_last_five_replies() -> None:
    posts = [{"id": f"r{number}", "created_at": float(number), "children": []} for number in range(6)]
    posts[0]["children"] = [{"id": "r6", "created_at": 6.0, "children": []}]
    assert _notice_post_ids("t", {"posts": posts}) == ["t", "r2", "r3", "r4", "r5", "r6"]
    assert _notice_post_ids("t", None) == []


def test_the_router_keeps_the_counter_it_is_given() -> None:
    names = (
        "ward_room", "registry", "intent_bus", "trust_network", "ontology", "callsign_registry", "episodic_memory",
        "event_emitter", "event_log", "config",
    )
    counter = MagicMock()
    given = WardRoomRouter(**{name: MagicMock() for name in names}, read_shadow=counter)
    assert given._read_shadow is counter
    assert WardRoomRouter(**{name: MagicMock() for name in names})._read_shadow is None


@pytest.mark.parametrize("case", ["off", "count", "count-without-a-journal"])
async def test_the_wiring_builds_the_counter_only_for_count_with_a_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    assert SystemConfig().proactive_cognitive.ward_room_read_positions == "off"
    config = SystemConfig()
    if case != "off":
        config.proactive_cognitive.ward_room_read_positions = "count"
    async with open_ship(tmp_path, monkeypatch) as ship:
        runtime = SimpleNamespace(
            ward_room=ship.ward_room, cognitive_journal=None if case == "count-without-a-journal" else ship.journal,
        )
        built = _wire_ward_room_read_shadow(runtime=runtime, config=config)
    assert (type(built) is WardRoomReadShadow) is (case == "count")
    assert built is None or case == "count"


def test_startup_builds_the_counter_before_the_loop_starts_and_hands_it_to_both() -> None:
    tree = ast.parse(inspect.getsource(finalize_startup))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    built = [node for node in calls if getattr(node.func, "id", None) == "_wire_ward_room_read_shadow"]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_ward_room_read_shadow"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    routers = [node for node in calls if getattr(node.func, "id", None) == "WardRoomRouter"]
    assert (len(built), len(given), len(starts), len(routers)) == (1, 1, 1, 1)
    assert built[0].lineno < given[0].lineno < starts[0].lineno
    assert [argument.id for argument in given[0].args] == ["_ward_room_reads"]
    assert [keyword.value.id for keyword in routers[0].keywords if keyword.arg == "read_shadow"] == ["_ward_room_reads"]


async def test_an_older_journal_gains_the_table_and_prune_bounds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        journal, now = ship.journal, ship.clock.now
        await journal._db.execute("DROP TABLE ward_room_reads")
        await journal._db.commit()
        assert await journal.record_ward_room_reads([_journal_row(now)]) == 0
        await journal.stop()
        await journal.start()
        times = [now - 20 * 86400.0, now - 3.0, now - 2.0, now - 1.0]
        assert await journal.record_ward_room_reads([_journal_row(at) for at in times]) == 4

        async def _kept() -> list[float]:
            cursor = await journal._db.execute("SELECT at FROM ward_room_reads ORDER BY at")
            return [row["at"] for row in await cursor.fetchall()]

        await journal.prune(retention_days=14, max_rows=0)
        assert await _kept() == times[1:]
        await journal.prune(retention_days=0, max_rows=2)
        assert await _kept() == times[2:]


async def test_a_journal_that_cannot_make_the_table_starts_and_prunes_without_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(journal_module, "_SCHEMA_WARD_ROOM_READS", "NOT A STATEMENT;")
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        assert [r.levelno for r in caplog.records if r.getMessage().startswith("AD-1438")] == [logging.WARNING]
        assert await journal.record_ward_room_reads([_journal_row(START)]) == 0
        assert await journal.get_ward_room_read_totals(0.0, START) is None
        await journal.record(entry_id="old", timestamp=1.0, agent_id=AGENT)
        assert await journal.prune(retention_days=14, max_rows=1) == 1
    finally:
        await journal.stop()


async def test_the_report_sums_a_window_by_agent_and_channel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.thread(DEPARTMENT, "AGAIN")
        ship.agent.answers = [answer("", success=False)]
        await ship.think()
        ship.clock.now += 10
        await ship.think()
        answered = await _get(_vessel(ship))
    report = answered.json()
    assert (answered.status_code, report["available"], report["mode"], report["hours"]) == (200, True, "count", 168)
    assert (report["items"], report["never_shown"]) == (2, 1)
    assert {row["channel"]: (row["missed"], row["recovered"], row["missed_no_think"], row["never_shown"])
            for row in report["channels"]} == {DEPARTMENT: (1, 1, 1, 0), "All Hands": (1, 0, 1, 1)}


async def test_a_correction_counts_in_the_window_of_its_miss(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The early post is missed two hours before the later one and pushed after it: the last hour still has its miss."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        early = await ship.thread("All Hands", "EARLY", mode="inform")
        await ship.think()
        ship.clock.now += 7200
        await ship.thread("All Hands", "LATER", mode="inform")
        ship.shadow.note_pushed(AGENT, [early.id])
        await ship.think()
        found = []
        for query in ("?hours=1", "?hours=168"):
            (row,) = (await _get(_vessel(ship), query)).json()["channels"]
            found.append((row["missed"], row["recovered"], row["never_shown"]))
    assert found == [(1, 0, 1), (2, 1, 1)]


@pytest.mark.parametrize("case", ["no-journal", "the-read-raises"])
async def test_the_report_says_when_it_has_no_counts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        await ship.journal._db.execute("DROP TABLE ward_room_reads")
        answered = await _get(_vessel(ship, **({"cognitive_journal": None} if case == "no-journal" else {})))
    assert answered.status_code == 200
    assert answered.json()["available"] is False and "never_shown" not in answered.json()


@pytest.mark.parametrize("hours", [0, 169])
async def test_the_report_refuses_a_window_outside_one_hour_to_seven_days(hours: int) -> None:
    assert (await _get(SimpleNamespace(), f"?hours={hours}")).status_code == 422
