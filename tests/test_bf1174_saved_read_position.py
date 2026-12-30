"""BF-1174 (#2312): with ``saved``, an agent's read marker passes only posts it was shown or was told were left out.

Cases A to D are #2312's, driven through ``_think_for_agent``, because the position now moves after the think. The ship
is AD-1438's: real WardRoomService, CognitiveJournal and ProactiveCognitiveLoop, a controlled clock, an agent that
records its context. ``_saved`` sets the loop's switch directly, so that on a tree without the repair each case goes
red on the marker or on what was shown, and not on a missing method.
"""

from __future__ import annotations

import ast
import inspect
import logging
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.config import SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import _wire_ward_room_read_shadow, finalize_startup
from probos.ward_room.unread import MAX_WINDOW_ITEMS
from tests.test_ad1438_ward_room_read_shadow import AGENT, DEPARTMENT, Ship, answer, one_slot_agent, open_ship
from tests.test_ad1393_s3a_shadow_attention_policy import _router


def _saved(ship: Ship) -> None:
    ship.loop._from_saved_position = True


def _notices(ship: Ship) -> list[str]:
    return ship.agent.contexts[-1].get("ward_room_left_out", [])


async def _counts(ship: Ship) -> list[tuple[int, ...]]:
    """The counter's rows as (items, shown, left out, missed)."""
    return [(row["items"], row["shown"], row["left_out"], row["missed"]) for row in await ship.rows()]


@pytest.mark.parametrize("case", ["A-busy", "B-older-than-the-window", "C-all-hands-notice", "D-idle"])
async def test_the_marker_passes_only_what_was_shown_or_counted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        if case == "A-busy":
            made = [await ship.thread(DEPARTMENT, f"T{number}") for number in range(12)]
            await ship.think()
            assert ship.shown() == {thread.id for thread in made[-5:]}
            assert _notices(ship) == ["[not shown: 7 more unread posts are in Engineering; the oldest was made 12s ago.]"]
            assert await ship.unread(DEPARTMENT) == 0
        elif case == "B-older-than-the-window":
            old = await ship.thread(DEPARTMENT, "OLD")
            ship.clock.now += 400
            new = await ship.thread(DEPARTMENT, "NEW")
            await ship.think()
            assert ship.shown() == {old.id, new.id} and _notices(ship) == []
            assert await ship.unread(DEPARTMENT) == 0
        elif case == "C-all-hands-notice":
            notice = await ship.thread("All Hands", "NOTICE", author="captain", mode="inform")
            await ship.think()
            assert ship.shown() == {notice.id}
            (item,) = ship.agent.contexts[-1]["ward_room_activity"]
            assert item["body"].endswith("\n[notice: no reply needed]") and item["channel"] == "All Hands"
            assert await ship.unread("All Hands") == 0
        else:
            waiting = await ship.thread(DEPARTMENT, "IDLE")
            ship.make_idle()
            await ship.think()
            assert ship.agent.contexts == [] and await ship.unread(DEPARTMENT) == 1
            ship.loop._duty_tracker = None
            ship.clock.now += 1000
            await ship.think()
            assert ship.shown() == {waiting.id} and await ship.unread(DEPARTMENT) == 0


@pytest.mark.parametrize("ending", ["no-answer", "raises"])
async def test_a_think_without_an_answer_moves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "KEPT")
        if ending == "raises":
            ship.agent.answers = [ValueError("the think broke")]
            with pytest.raises(ValueError):
                await ship.think()
        else:
            ship.agent.answers = [answer("", success=False)]
            await ship.think()
        assert await ship.unread(DEPARTMENT) == 1
        ship.clock.now += 1000
        await ship.think()
        assert ship.shown() == {made.id} and await ship.unread(DEPARTMENT) == 0


async def test_a_think_the_agent_sheds_moves_nothing_and_the_next_one_shows_the_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real agent's only slot is taken: its result reads [NO_RESPONSE], and no model saw the post (AD-672)."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        ship.agent, llm = one_slot_agent()
        await ship.thread(DEPARTMENT, "SHED-POST")
        held = await llm.manager.acquire("direct_message", 8)
        await ship.think()
        await llm.manager.release(held)
        assert llm.calls == [], "premise: no model was asked"
        assert await ship.unread(DEPARTMENT) == 1
        ship.clock.now += 1000
        await ship.think()
        assert len(llm.calls) == 1 and "SHED-POST" in llm.calls[0][0]
        assert await ship.unread(DEPARTMENT) == 0


@pytest.mark.parametrize("case", ["waiting", "own"])
async def test_a_long_backlog_is_read_in_part_and_the_agent_is_told(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    """The list is full, so older posts may stand behind it: the line says so, even when none of the listed ones waits."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 3, author="peer" if case == "waiting" else AGENT)
        await ship.think()
        left = MAX_WINDOW_ITEMS - 5 if case == "waiting" else 0
        assert ship.shown() == (set(made[-5:]) if case == "waiting" else set())
        assert _notices(ship) == [
            f"[not shown: at least {left} more unread posts are in Engineering; only the newest 500 items were counted, "
            "back to 9s ago.]",
        ]
        assert await ship.unread(DEPARTMENT) == 0
        assert await _counts(ship) == ([(MAX_WINDOW_ITEMS, 5, left, 0)] if case == "waiting" else [])


async def test_a_thread_that_retention_deletes_during_the_think_makes_no_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The list was full. The older post that takes the deleted one's place has the same time as the oldest listed one,
    so only its id tells them apart; the agent's line covered it."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.fill(DEPARTMENT, MAX_WINDOW_ITEMS + 1)
        store = ship.ward_room._db
        await store.execute(
            "UPDATE threads SET created_at = (SELECT created_at FROM threads WHERE id = ?) WHERE id = ?",
            (made[1], made[0]),
        )
        await store.execute("UPDATE threads SET pinned = 1 WHERE id != ?", (made[1],))
        await store.commit()

        async def _retention() -> None:
            pruned = await ship.ward_room.prune_old_threads(retention_days=0)
            assert pruned["pruned_thread_ids"] == [made[1]], "premise: one listed thread is deleted"

        ship.agent.during = _retention
        await ship.think()
        assert await _counts(ship) == [(MAX_WINDOW_ITEMS - 1, 5, MAX_WINDOW_ITEMS - 6, 0)]


async def test_an_answer_the_router_forgets_during_the_think_makes_no_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real router: an answer older than 600 seconds is removed by its eviction pass during the think."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        router = _router(None)
        ship.runtime.ward_room_router = router
        talk = await ship.thread(DEPARTMENT, "TALK")
        await ship.ward_room.create_post(talk.id, AGENT, "my reply")
        router.record_agent_response(AGENT, talk.id)
        ship.clock.now += 1
        await ship.ward_room.create_post(talk.id, "peer", "a reply to it")
        ship.clock.now += 590
        new = await ship.thread(DEPARTMENT, "NEW")

        async def _next_event() -> None:
            assert router.has_agent_responded(AGENT, talk.id), "premise: remembered while the context was gathered"
            ship.clock.now += 20
            await router.route_event("ward_room_post_created", {"thread_id": talk.id, "wakes_crew": False})
            assert not router.has_agent_responded(AGENT, talk.id), "premise: forgotten before the count"

        ship.agent.during = _next_event
        await ship.think()
        assert ship.shown() == {new.id}
        assert await _counts(ship) == [(1, 1, 0, 0)]


@pytest.mark.parametrize(("case", "expected"), [("answered", (8, 5, 2, 1)), ("no-answer", (8, 0, 0, 8))])
async def test_a_marker_moved_past_the_list_during_the_think_still_counts_the_miss(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, expected: tuple[int, ...],
) -> None:
    """Somebody marks the channel read, as the PUT route does, after one more post: nobody accounted for that post. When
    the think has no answer, the agent was not told of the others either."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        for number in range(7):
            await ship.thread(DEPARTMENT, f"T{number}")

        async def _mark_as_read() -> None:
            await ship.thread(DEPARTMENT, "LATE")
            await ship.ward_room.update_last_seen(AGENT, ship.channels[DEPARTMENT].id)

        ship.agent.during = _mark_as_read
        if case == "no-answer":
            ship.agent.answers = [answer("", success=False)]
        await ship.think()
        assert await _counts(ship) == [expected]


async def test_an_agent_that_stays_silent_is_shown_a_post_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "ONCE")
        await ship.think()
        assert ship.shown() == {made.id}
        await ship.think()
        assert ship.shown() == set()


async def test_a_post_that_lands_during_the_read_stays_unread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        first = await ship.thread(DEPARTMENT, "FIRST")
        read = ship.ward_room.get_recent_activity
        late: list[str] = []

        async def _with_a_late_post(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            found = await read(channel_id, since, limit)
            if channel_id == ship.channels[DEPARTMENT].id and not late:
                late.append((await ship.thread(DEPARTMENT, "LATE")).id)
            return found

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", _with_a_late_post)
        await ship.think()
        assert ship.shown() == {first.id} and await ship.unread(DEPARTMENT) == 1
        await ship.think()
        assert ship.shown() == set(late) and await ship.unread(DEPARTMENT) == 0


async def test_a_post_of_the_same_clock_tick_waits_for_the_next_think(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        first = await ship.thread(DEPARTMENT, "FIRST")
        same_tick = await ship.thread(DEPARTMENT, "SAME-TICK")
        ship.clock.now -= 1
        await ship.think()
        assert ship.shown() == {first.id} and await ship.unread(DEPARTMENT) == 1
        await ship.think()
        assert ship.shown() == {same_tick.id}


async def test_a_channel_whose_chosen_posts_cannot_be_fetched_is_not_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        await ship.thread(DEPARTMENT, "WAITING")
        monkeypatch.setattr(ship.ward_room, "get_recent_activity", AsyncMock(return_value=[]))
        await ship.think()
        assert ship.shown() == set() and _notices(ship) == []
        assert await ship.unread(DEPARTMENT) == 1


async def test_own_answered_and_deleted_items_are_passed_without_being_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-226's reason holds: no unread count stays behind for items that are not shown. The answer is older than the
    router remembers; the Ward Room still has it."""
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        answered = await ship.thread(DEPARTMENT, "ANSWERED")
        await ship.ward_room.create_post(answered.id, AGENT, "my reply")
        await ship.thread("All Hands", "MINE", author=AGENT)
        mine = await ship.thread("Recreation", "MINE TOO", author=AGENT)
        gone = await ship.ward_room.create_post(mine.id, "peer", "a reply that is deleted")
        await ship.ward_room._db.execute("UPDATE posts SET deleted = 1 WHERE id = ?", (gone.id,))
        await ship.ward_room._db.commit()
        ship.clock.now += 1000
        assert await ship.unread(DEPARTMENT) == 1, "premise: something is unread"
        await ship.think()
        assert ship.shown() == set() and _notices(ship) == []
        assert [await ship.unread(name) for name in ship.channels] == [0, 0, 0]


async def test_a_position_moves_forward_only_and_mark_as_read_still_means_now(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        channel_id = ship.channels[DEPARTMENT].id

        async def _position() -> float:
            return (await ship.ward_room.get_last_seen(AGENT))[channel_id]

        start = await _position()
        await ship.ward_room.update_last_seen(AGENT, channel_id, up_to=start + 5)
        await ship.ward_room.update_last_seen(AGENT, channel_id, up_to=start + 2)
        assert await _position() == start + 5
        await ship.ward_room.update_last_seen(AGENT, channel_id)
        assert await _position() == ship.clock.now


async def test_the_counter_reads_no_miss_and_counts_what_was_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        for number in range(12):
            await ship.thread(DEPARTMENT, f"T{number}")
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        rows = {row["channel"]: (row["items"], row["shown"], row["left_out"], row["missed"]) for row in await ship.rows()}
        assert rows == {DEPARTMENT: (12, 5, 7, 0), "All Hands": (1, 1, 0, 0)}


async def test_the_read_position_never_reaches_the_agent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        await ship.thread(DEPARTMENT, "ONE")
        await ship.think()
        assert not [key for key in ship.agent.contexts[-1] if key.startswith("_")]


async def test_a_position_that_cannot_be_saved_is_logged_and_the_post_is_shown_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        _saved(ship)
        made = await ship.thread(DEPARTMENT, "AGAIN")
        with monkeypatch.context() as patched, caplog.at_level(logging.WARNING, logger="probos.proactive"):
            patched.setattr(ship.ward_room, "update_last_seen", AsyncMock(side_effect=RuntimeError("locked")))
            await ship.think()
        assert len([r for r in caplog.records if r.getMessage().startswith("BF-1174: the read position")]) == 1
        ship.clock.now += 1000
        await ship.think()
        assert ship.shown() == {made.id}


async def test_both_prompts_say_what_was_left_out() -> None:
    notice = "[not shown: 2 more unread posts are in Engineering; the oldest was made 5m 0s ago.]"
    item = {"type": "thread", "author": "peer", "body": "T", "post_id": "p", "thread_id": "p"}
    agent = CognitiveAgent.__new__(CognitiveAgent)
    agent._agent_type, agent._id = "scout", "scout-1"
    for items, notices in (([item], []), ([item], [notice]), ([], [notice])):
        shown = {"ward_room_activity": items} if items else {}
        parts: dict[str, Any] = {**shown, **({"ward_room_left_out": notices} if notices else {})}
        chain = agent._sensorium_situation_ward_room_activity({"_context_parts": parts})
        single = await agent._build_user_message({
            "intent": "proactive_think",
            "params": {"context_parts": parts, "trust_score": 0.7, "agency_level": "Lieutenant", "duty": None},
        })
        assert (chain.count(notice), single.count(notice)) == (len(notices), len(notices))


async def test_off_keeps_the_reads_and_the_marking_of_today(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with open_ship(tmp_path, monkeypatch) as ship:
        made = [await ship.thread(DEPARTMENT, f"T{number}") for number in range(7)]
        await ship.thread("All Hands", "NOTICE", mode="inform")
        await ship.think()
        assert ship.shown() == {thread.id for thread in made[-5:]} and _notices(ship) == []
        assert [await ship.unread(name) for name in ship.channels] == [0, 0, 0]


async def test_saved_builds_the_counter_too_and_startup_sets_the_switch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = SystemConfig.model_validate({"proactive_cognitive": {"ward_room_read_positions": "saved"}})
    async with open_ship(tmp_path, monkeypatch) as ship:
        ship.runtime.cognitive_journal = ship.journal
        assert _wire_ward_room_read_shadow(runtime=ship.runtime, config=config) is not None
    loop = ProactiveCognitiveLoop()
    assert loop._from_saved_position is False
    loop.set_read_from_saved_position(True)
    assert loop._from_saved_position is True
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    switch = [node for node in calls if getattr(node.func, "attr", None) == "set_read_from_saved_position"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(switch) == 1 and switch[0].lineno < starts[0].lineno
    assert ast.unparse(switch[0].args[0]) == "config.proactive_cognitive.ward_room_read_positions == 'saved'"
