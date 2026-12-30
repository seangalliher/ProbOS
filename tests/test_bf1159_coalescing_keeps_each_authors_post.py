"""BF-1159 (#2165 M22): in the Ward Room's coalescing window a post replaces a waiting post of its own author only.

The contract is ``prompts/bf-1159-a-later-post-in-the-coalescing-window-no-longer-replaces-an-earlier-post-of-another-author.md``.
Real objects: the Ward Room on tmp_path, the router and the callsign registry (BF-1072's rig). Forge, LaForge and Tucker
are stand-ins subscribed to Engineering; the bus records each notice and admits it. Every event is the one the Ward Room
emitted for a stored post, handed to the router's production entry.

The clock: the window is the default 200 ms. Two events handed over one after the other are always inside it, however slow
the host is, because ``route_event_coalesced`` does not give way to the loop when it only sets a timer, so no timer can
run out between them. ``_settle`` then waits for the timers and the routings to end; a slow host makes that longer, and
after 30 s it fails with a TimeoutError, not with a wrong reading. The last test sets a window of ten minutes and ends
each window by hand, so the clock has no part in it.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.config import SystemConfig
from tests.test_bf1072_ward_room_cap_mentions_mode import _POST_EVENT, _create, _rig as _bf1072_rig

_ROUND_LIMIT = SystemConfig().ward_room.max_agent_rounds


@contextlib.asynccontextmanager
async def _rig(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """BF-1072's rig, with the router stopped before the stores end. That rig leaves the router running, so a case that
    fails or runs out of time would otherwise leave a routing at work on a Ward Room that has ended."""
    async with _bf1072_rig(tmp_path) as rig:
        try:
            yield rig
        finally:
            routings = list(rig.router._coalesce_fire_tasks)  # taken first: stop() cancels them and empties the set
            rig.router.stop()
            await asyncio.gather(*routings, return_exceptions=True)


async def _thread(rig: SimpleNamespace) -> str:
    """The id of a new Captain thread in Engineering. Its own event is not routed."""
    created = await _create(rig, "captain", "Captain", "Coolant loop, please.")
    return str(created["thread_id"])


async def _post(
    rig: SimpleNamespace, thread_id: str, author_id: str, callsign: str, body: str, **kwargs: Any,
) -> dict[str, Any]:
    """Store one post through the real Ward Room and return the event it emitted."""
    post = await rig.ward_room.create_post(thread_id, author_id, body, author_callsign=callsign, **kwargs)
    [event] = [data for name, data in rig.events if name == _POST_EVENT and data["post_id"] == post.id]
    return event


async def _arrive(rig: SimpleNamespace, *events: dict[str, Any]) -> None:
    """Hand the events to the router's production entry, all inside one window."""
    for event in events:
        await rig.router.route_event_coalesced(_POST_EVENT, event)


async def _settle(rig: SimpleNamespace) -> None:
    """Wait until no post waits for its timer and no routing runs."""
    async with asyncio.timeout(30.0):
        while rig.router._coalesce_timers or rig.router._coalesce_fire_tasks:
            await asyncio.sleep(0.01)


async def _routed(rig: SimpleNamespace) -> None:
    """Wait until no routing runs. A post may still wait for its timer."""
    async with asyncio.timeout(30.0):
        while rig.router._coalesce_fire_tasks:
            await asyncio.sleep(0.01)


def _end_window(rig: SimpleNamespace, thread_id: str) -> Callable[[], None]:
    """Run the callback of the thread's timer now, as the loop does when the window ends, and return it. The timer is
    cancelled, so the loop does not run it again."""
    timer = rig.router._coalesce_timers[thread_id]
    callback: Callable[[], None] = timer._callback  # read first: cancel() drops it
    timer.cancel()
    callback()
    return callback


def _sent(rig: SimpleNamespace) -> list[tuple[str, str, bool]]:
    """Each notice in the order sent, as (the post it is about, recipient, was_mentioned)."""
    return [(i.params["trigger_post_id"], i.target_agent_id, i.params["was_mentioned"]) for i in rig.sent]


async def test_the_captains_post_survives_a_members_post(tmp_path: Path) -> None:
    """The case of M22, in a thread at its limit of agent rounds. The Captain names Forge and Tucker posts right after
    him. Forge is notified as named, the count starts again, and Tucker's post is routed as its first round. Before,
    nobody was notified and the thread stayed at its limit."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge check the port loop.")
        reply = await _post(rig, thread_id, rig.tucker.id, "Tucker", "I can help.")
        rig.router._thread_rounds[thread_id] = _ROUND_LIMIT

        await _arrive(rig, order, reply)
        await _settle(rig)

        assert _sent(rig) == [
            (order["post_id"], rig.forge.id, True),
            (reply["post_id"], rig.forge.id, False),
            (reply["post_id"], rig.laforge.id, False),
        ]
        assert rig.router._thread_rounds[thread_id] == 1


async def test_a_members_post_survives_the_captains_post(tmp_path: Path) -> None:
    """The reverse order. LaForge is notified as named by Tucker, and the Captain's reset stands: the member's round is
    written before it, not after."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        reply = await _post(rig, thread_id, rig.tucker.id, "Tucker", "@LaForge bring the log.")
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge check the port loop.")
        rig.router._thread_rounds[thread_id] = 2

        await _arrive(rig, reply, order)
        await _settle(rig)

        assert _sent(rig) == [
            (reply["post_id"], rig.laforge.id, True),
            (reply["post_id"], rig.forge.id, False),
            (order["post_id"], rig.forge.id, True),
        ]
        assert rig.router._thread_rounds[thread_id] == 0


async def test_a_members_post_survives_another_members_post(tmp_path: Path) -> None:
    """Two members: the member whom the first one named is notified as named, and each post spends its round."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        first = await _post(rig, thread_id, rig.tucker.id, "Tucker", "@Forge check the valve.")
        second = await _post(rig, thread_id, rig.laforge.id, "LaForge", "The loop is steady.")

        await _arrive(rig, first, second)
        await _settle(rig)

        assert _sent(rig) == [
            (first["post_id"], rig.forge.id, True),
            (first["post_id"], rig.laforge.id, False),
            (second["post_id"], rig.forge.id, False),
            (second["post_id"], rig.tucker.id, False),
        ]
        assert rig.router._thread_rounds[thread_id] == 2


async def test_a_burst_of_two_authors_is_routed_once_for_each(tmp_path: Path) -> None:
    """Tucker, the Captain, Tucker again: the latest post of each is routed, in the order in which those two arrived."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        early = await _post(rig, thread_id, rig.tucker.id, "Tucker", "First reading.")
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge hold the pressure.")
        late = await _post(rig, thread_id, rig.tucker.id, "Tucker", "Second reading.")

        await _arrive(rig, early, order, late)
        await _settle(rig)

        assert _sent(rig) == [
            (order["post_id"], rig.forge.id, True),
            (late["post_id"], rig.forge.id, False),
            (late["post_id"], rig.laforge.id, False),
        ]
        assert rig.router._thread_rounds[thread_id] == 1


async def test_a_routing_that_fails_does_not_stop_the_next_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """The first read of the thread fails, as on a database that has shut down. That post's routing is given up with
    BF-602's warning, and the next author's post is routed."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge check the port loop.")
        reply = await _post(rig, thread_id, rig.tucker.id, "Tucker", "I can help.")
        read, failures = rig.ward_room.get_thread, [ValueError("no active connection")]

        async def _get_thread(wanted: str) -> Any:
            if failures:
                raise failures.pop()
            return await read(wanted)

        monkeypatch.setattr(rig.ward_room, "get_thread", _get_thread)
        with caplog.at_level(logging.WARNING, logger="probos.ward_room_router"):
            await _arrive(rig, order, reply)
            await _settle(rig)

        assert _sent(rig) == [(reply["post_id"], rig.forge.id, False), (reply["post_id"], rig.laforge.id, False)]
        assert len([r for r in caplog.records if r.getMessage().startswith("BF-602: coalesced")]) == 1


@pytest.mark.parametrize("author", ["captain", "tucker"])
async def test_two_posts_of_one_author_are_routed_as_the_latest(tmp_path: Path, author: str) -> None:
    """AD-616's purpose, unchanged: a burst of one author is one routing, that of the last post."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        author_id, callsign = ("captain", "Captain") if author == "captain" else (rig.tucker.id, "Tucker")
        first = await _post(rig, thread_id, author_id, callsign, "@Forge check the port loop.")
        second = await _post(rig, thread_id, author_id, callsign, "@LaForge check the port loop.")

        await _arrive(rig, first, second)
        await _settle(rig)

        assert _sent(rig)[0] == (second["post_id"], rig.laforge.id, True)
        assert {post_id for post_id, _recipient, _named in _sent(rig)} == {second["post_id"]}


async def test_a_post_after_the_window_is_routed_by_itself(tmp_path: Path) -> None:
    """A post that was routed is not kept: the next window routes its own post and not the earlier one again."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge check the port loop.")
        reply = await _post(rig, thread_id, rig.tucker.id, "Tucker", "I can help.")

        await _arrive(rig, order)
        await _settle(rig)
        assert _sent(rig) == [(order["post_id"], rig.forge.id, True)]
        await _arrive(rig, reply)
        await _settle(rig)

        assert _sent(rig)[1:] == [(reply["post_id"], rig.forge.id, False), (reply["post_id"], rig.laforge.id, False)]


async def test_a_post_that_wakes_nobody_does_not_replace_a_waiting_system_post(tmp_path: Path) -> None:
    """BF-1131's stop notice has the author id of the Ship's Computer. It still skips the window, so the computer's own
    post, which waits there, is routed."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        report = await _post(rig, thread_id, "system", "Ship's Computer", "Work item wi-1 is declined.")
        notice = await _post(rig, thread_id, "system", "System", "[System] Forge is stopped.", wakes_crew=False)

        await _arrive(rig, report, notice)
        await _settle(rig)

        assert _sent(rig) == [(report["post_id"], agent.id, False) for agent in (rig.forge, rig.laforge, rig.tucker)]


async def test_a_post_that_arrives_as_the_window_ends_has_its_own_window(tmp_path: Path) -> None:
    """Tucker's post arrives after the Captain's timer has run out and before the routing's task takes its first step.
    The first window routes the Captain's post only. Tucker's timer stays with the router, also when the callback of
    the first one runs again, and his post is routed once, when his own window ends."""
    async with _rig(tmp_path) as rig:
        thread_id = await _thread(rig)
        order = await _post(rig, thread_id, "captain", "Captain", "@Forge check the port loop.")
        reply = await _post(rig, thread_id, rig.tucker.id, "Tucker", "I can help.")
        rig.router._coalesce_ms = 600_000  # no timer runs out by itself

        await _arrive(rig, order)
        first_callback = _end_window(rig, thread_id)
        await _arrive(rig, reply)
        reply_timer = rig.router._coalesce_timers[thread_id]
        await asyncio.sleep(0)  # the routing's task takes its first step

        assert rig.router._coalesce_timers.get(thread_id) is reply_timer
        first_callback()
        assert rig.router._coalesce_timers.get(thread_id) is reply_timer
        await _routed(rig)
        assert _sent(rig) == [(order["post_id"], rig.forge.id, True)]

        _end_window(rig, thread_id)
        await _settle(rig)
        assert _sent(rig)[1:] == [(reply["post_id"], rig.forge.id, False), (reply["post_id"], rig.laforge.id, False)]
        assert rig.router._thread_rounds[thread_id] == 1
