# BF-1159: a later post in the coalescing window no longer replaces an earlier post of another author

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-29; revised after the round 1 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2165, item M22 (a register: it stays open).
**Dependencies:** none. **Base:** main `060c11f77`, tree `b9753b2057c753c221f8a22d5fd30cba3f0fba80`, read at `G:\tmp\gatewt-bf1158`. The router and the three existing test files are the same at the candidate's base `c517d984d` (`git diff --stat` over them is empty). SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1159, claimed on #2173 by the orchestrator. In the base tree only `docs/development/open-ads-report.md:32` names it, as the next free number.
**Kind:** one source file, one new test file, two existing test files. **Size:** 6 edit blocks in `src/probos/ward_room_router.py`, 3 in the two test files, 2 tracker blocks, 1 new file of 9 test functions (10 cases).

Design: holds: one timer per thread stays, and behind it waits the latest post of each author; they are routed one after another in the order of arrival. AD-616's own spec says coalescing "only defers, never loses events" (`prompts/archive/ad-616-router-hot-path.md:243`), and a timer per author would let a member's routing overwrite the Captain's round reset (section 2.2).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

`WardRoomRouter.route_event_coalesced` (`ward_room_router.py:366`) holds a post event for 200 ms. A second post in the same thread cancels the first one's timer (`:391-393`) and starts its own, whose callback knows only the second event (`:398-431`). The first event is never routed, whoever wrote it.

If the first post is the Captain's and a member posts right after it:

- the members he named get no notice that names them, and with no other notice in the thread none at all;
- the thread's round count is not reset, because only `route_event` does that, for the Captain's own event (`:475-485`). In a thread at its limit of agent rounds the member's post is then silenced too (`:518-527`), so nobody is notified.

The post itself is stored. If the later post notifies someone, that notice's context shows the last five replies (`:597`, `:609-615`), the Captain's among them.

## 2. Decisions

### 2.1 Is it a defect, and how far does it reach

Yes, on reading; run R1 of section 4 is the probe. One premise of the issue is narrower than the code: the loss is not special to the Captain.

| Question | Answer |
|---|---|
| Who calls it | The JetStream consumer (`startup/finalize.py:6063`) and the path without NATS (`startup/communication.py:514`). Both hand it every `ward_room_*` event |
| Which events can be dropped | Any `ward_room_post_created` that has a thread id and does not say `wakes_crew: False`: the Captain's, a member's, a `system` post |
| Which cannot | A new thread, any other event type, a post that wakes nobody (BF-1131): these are routed at once (`:381-388`). The unread-DM check calls `route_event` itself (`proactive.py:1368`) |
| What drops them | Any later such post in the thread that reaches the router before the timer runs out. In a chain of posts, each less than 200 ms after the one before, only the last is routed |
| The clock | Arrival at the router, not the time of the post |

| First, then second, inside the window | What is lost today |
|---|---|
| Captain, then a member | the notices to the members he named; the reset of the round count, of the round's participants and of BF-236's record of who has posted |
| Member, then the Captain | the notices to the members that member named, and to the member's peers |
| Member, then another member | the same |
| Any author, then a `system` post that wakes the crew | the first author's notices |
| One author twice | the first post's notices. That is what AD-616 is for; it stays |

BF-1131 took the stop notice out of this: it skips the timer. Every other post kept it.

How often two authors post within 200 ms on the vessel is not measured.

### 2.2 The repair

| # | Option | AD-616's purpose | Round count and named members | Order |
|---|---|---|---|---|
| 1 | **Chosen.** One timer per thread; the latest post of each author waits; when the timer runs out they are routed one after another | a burst of one member is still one routing | both posts are routed. A member's round is written before the Captain's reset begins, so the reset stands | order of arrival, by construction |
| 2 | A timer per author, which is also what "coalesce only the same author" comes to | the same | the two routings can overlap. `route_event` reads the count (`:624`), awaits the dispatch and then writes the count plus one (`:858`). A Captain's reset in between is overwritten, and a thread at its limit stays silent | order of the timers, which can tie |
| 3 | Route the waiting post at once when another author posts | two members who alternate are routed at every post: no coalescing | the overlap of 2 remains when a third author posts | order of arrival |
| 4 | Keep only the Captain's post apart from the rest | as today for members | a member's named members are still lost | as 1 |
| 5 | One notice for all, with the names of every post | fewest notices | a notice has one author and one trigger post (`:777-782`), so it would credit names to a member who did not write them | none |

**Why 1.** Two posts of different authors inside the window are now treated like two posts further apart: each is routed, each member's post that notifies someone spends its round, and the Captain's post resets the count.

**Who owns a window (review round 1, F1).** The timer's callback takes the thread's timer entry and its waiting posts itself, and gives the posts to the routing's task as an argument. It is the one place that runs when the window ends and has no suspension point. The task's first step runs later, behind whatever already stands in the loop's queue; state taken there can belong to a newer window. The timer entry had this gap before this change (`:399`); the shared waiting posts would have widened it. So:

- a post that arrives between the callback and the task's first step starts its own window, with a timer the router knows, and is routed once, by that window;
- a callback whose timer is no longer the thread's takes nothing. The loop skips a cancelled timer, so this is a second guard and not a path in use;
- `stop()` finds in its two maps only what still waits. A batch already taken goes with its task: cancelled before its first step, it is dropped without routing.

**The cost, stated.** When several members post inside one window, each spends a round, where today they spend one together. `max_agent_rounds` is 3 in `config/system.yaml:905` and 5 by default. Members who post 200 ms apart already pay this.

**What does not change:** the signature of `route_event_coalesced` and of `route_event`, both callers, the setting `event_coalesce_ms` (0 still turns the window off), the timer that starts again on every post, and what one routing does. No new setting.

**The timer is per thread, so a post can wait longer than 200 ms** when others keep posting. Today it would be dropped instead.

### 2.3 Out of scope, recorded

| Item | Effect of this change (by reading, not verified) |
|---|---|
| M1: which `system` posts wake the crew | not decided here. Better: such a post no longer takes the place of a member's or the Captain's. Worse: one that a later post would have replaced is now routed |
| M2: a notice the bus refuses keeps its cap slot | the same for each post |
| M21: the DM exchange-limit notice wakes the next member | the same two effects as M1. Whether that notice should wake anyone stays the Captain's policy |

Repairing M21 would not remove the need for this change, and this change does not decide M21.

### 2.4 Consumers and tests that touch the coalescing

| Who | What happens |
|---|---|
| `startup/finalize.py:6063`, `startup/communication.py:514` | no change |
| `stop()` (`:156-172`), called by `startup/shutdown.py` (BF-602) | also drops the posts that wait |
| `tests/test_bf602_ward_room_shutdown_quiesce.py` | **needs one line**: its bare router is built attribute by attribute (`:28-33`) and lacks the new one. Its other checks of `_coalesce_timers`, keyed by thread, hold as written: none looks at the entry between the callback and the task's first step, and the two tests that let a real timer run out (`:135-155`, `:158-180`) go through the registered timer |
| `tests/test_bf1131_stop_notice_wakes_nobody.py:60-80` (T2) | passes unchanged. Its docstring gives a reason that is no longer true, so one block rewrites it |
| `tests/test_ad616_router_hot_path.py:80-99` | passes: a new thread returns before the new code |
| `tests/test_ad637c_wardroom_nats.py` | uses a mock router |
| `test_bf1056_...`, `test_bf1057_...`, `test_bf1072_...`, `test_ad628i_...` | send new threads only |
| Tests that set `event_coalesce_ms = 200` on a mock config (AD-621, AD-623, AD-1393 S3a, BF-198, BF-236, `test_promotion_post_identity`) | call `route_event` or a target finder, not the coalesced entry |

No existing test pins that a second author replaces the first.

### 2.5 One slice

It holds in one. #2165 stays open because it is a register with other unticked lines. The edit of M22's line is in section 9.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/ward_room_router.py`, the new test, the two existing tests. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Nine paths. Bodies end `Refs #2165.`

C1's subject: `ward room router: a waiting post is replaced by its own author only (#2165 M22)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test, other than T-2's file, that needs a change to pass; any second file under `src/`.

Keep the new text in the source file ASCII: `tests/test_bf156_dm_delivery.py:56` and `tests/test_bf157_mention_response.py:13` read it with the platform's default encoding.

### Q-1: `src/probos/ward_room_router.py` (six blocks, base `:121`, `:168-169`, `:371-372`, `:380`, `:390-391`, `:398-423`)

SEARCH:
```python
        self._coalesce_timers: dict[str, asyncio.TimerHandle] = {}  # AD-616: thread_id -> pending timer
```
REPLACE:
```python
        self._coalesce_timers: dict[str, asyncio.TimerHandle] = {}  # AD-616: thread_id -> pending timer
        # BF-1159 (#2165 M22): the posts behind that timer: thread_id -> author_id -> the author's latest event
        self._coalesce_waiting: dict[str, dict[str, dict[str, Any]]] = {}
```

SEARCH:
```python
            handle.cancel()
        self._coalesce_timers.clear()
```
REPLACE:
```python
            handle.cancel()
        self._coalesce_timers.clear()
        self._coalesce_waiting.clear()
```

SEARCH:
```python
        same thread within the window, the timer resets and only the latest
        event is routed.
```
REPLACE:
```python
        same thread within the window, the timer resets. When it runs out, the
        latest post of each author is routed, one after another in the order
        of arrival (BF-1159).
```

SEARCH:
```python
        # ignores it, and on the timer below it would take the place of a post of this thread that waits to be routed.
```
REPLACE:
```python
        # ignores it, and below it would take the place of a waiting post of its own author ("system").
```

SEARCH:
```python
        # Cancel any pending timer for this thread
        existing = self._coalesce_timers.pop(thread_id, None)
```
REPLACE:
```python
        # BF-1159 (#2165 M22): a post takes the place of a waiting post of its own author only, and goes to the end, so
        # the posts that wait stand in the order in which they arrived.
        waiting = self._coalesce_waiting.setdefault(thread_id, {})
        author = data.get("author_id", "")
        waiting.pop(author, None)
        waiting[author] = data

        # Cancel any pending timer for this thread
        existing = self._coalesce_timers.pop(thread_id, None)
```

SEARCH:
```python
        async def _fire() -> None:
            self._coalesce_timers.pop(thread_id, None)
            # BF-602: A coalesce timer can fire during shutdown after the
            # ward_room DB connection is closed. Guard + log-and-degrade so a
            # late post can't crash with "no active connection" as an
            # unretrieved task exception.
            if self._stopping:
                return
            try:
                await self.route_event(event_type, data)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning(
                    "BF-602: coalesced Ward Room routing for thread %s failed "
                    "(likely shutdown race); degrading",
                    thread_id,
                    exc_info=True,
                )

        def _spawn_fire() -> None:
            # BF-602: Hold a reference to the task so its exception is retrieved
            # and it can be cancelled by stop(); drop the reference on done.
            if self._stopping:
                return
            task = asyncio.create_task(_fire())
```
REPLACE:
```python
        async def _fire(batch: dict[str, dict[str, Any]]) -> None:
            # BF-602: A coalesce timer can fire during shutdown after the
            # ward_room DB connection is closed. Guard + log-and-degrade so a
            # late post can't crash with "no active connection" as an
            # unretrieved task exception.
            if self._stopping:
                return
            # BF-1159: one after another. A member's routing writes the round count after its dispatch, so one that ran
            # beside the Captain's would overwrite his reset.
            for post in batch.values():
                try:
                    await self.route_event(event_type, post)
                except asyncio.CancelledError:
                    raise
                except Exception:  # BF-1159: the next author's post is still routed
                    logger.warning(
                        "BF-602: coalesced Ward Room routing for thread %s failed "
                        "(likely shutdown race); degrading",
                        thread_id,
                        exc_info=True,
                    )

        def _spawn_fire() -> None:
            # BF-602: Hold a reference to the task so its exception is retrieved
            # and it can be cancelled by stop(); drop the reference on done.
            if self._stopping:
                return
            # BF-1159: the window ends here, not at the task's first step. A post that arrives between the two starts a
            # window of its own, which this one must not take. A timer that is no longer the thread's takes nothing.
            if self._coalesce_timers.get(thread_id) is not handle:
                return
            del self._coalesce_timers[thread_id]
            batch = self._coalesce_waiting.pop(thread_id, {})
            task = asyncio.create_task(_fire(batch))
```

### T-1: new file `tests/test_bf1159_coalescing_keeps_each_authors_post.py`

```python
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
```

### T-2: `tests/test_bf602_ward_room_shutdown_quiesce.py` (two blocks: the bare router has the new attribute; the stop empties it)

SEARCH:
```python
    router._coalesce_ms = coalesce_ms
```
REPLACE:
```python
    router._coalesce_waiting = {}  # BF-1159
    router._coalesce_ms = coalesce_ms
```

SEARCH:
```python
        assert router._coalesce_timers == {}
        assert handle.cancelled() is True
```
REPLACE:
```python
        assert router._coalesce_timers == {}
        assert router._coalesce_waiting == {}  # BF-1159
        assert handle.cancelled() is True
```

### T-3: `tests/test_bf1131_stop_notice_wakes_nobody.py` (one block: the docstring's reason; no code)

SEARCH:
```python
    """D4: the Captain's reply waits in the coalescing window when the notice arrives. The reply is still routed. A
    notice that took over the thread's timer would leave the reply unrouted."""
```
REPLACE:
```python
    """D4: the Captain's reply waits in the coalescing window when the notice arrives. The reply is still routed. Since
    BF-1159 a post on the timer replaces only its own author's; that contract's test shows what a notice could replace."""
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1159 (YYYY-MM-DD), #2165 M22 -- a later post in the coalescing window no longer replaces an earlier post of another author.**
- **Why.** The router holds a post for 200 ms and routed only the thread's last one. When a member posted right after the Captain, the members he named were not notified as named and the round count was not reset.
- **Change.** The latest post of each author waits, and they are routed one after another in the order of arrival. A burst of one author is still one routing.
- **Cost.** Members who post inside one window each spend an agent round, as they do when they post further apart.
- **Shown by.** `tests/test_bf1159_coalescing_keeps_each_authors_post.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1159 -- the Ward Room's coalescing window keeps the latest post of each author (YYYY-MM-DD, #2165 M22)

**Decision.** One timer per thread, and behind it the latest post of each author. When the timer runs out they are routed one after another in the order of arrival. This narrows AD-616's "only last event routes" to the posts of one author.

**Rejected.** A timer per author: two routings can overlap, and a member's then writes the round count over the Captain's reset. Routing the waiting post at once: two members who alternate are no longer coalesced. Keeping only the Captain's post apart: a member's named members are still lost.

**Open.** Which `system` posts may wake the crew (#2165 M1, M21).

```

No roadmap line, as for the BF-115x items before it. **Ledger, after both:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1159_coalescing_keeps_each_authors_post.py -n 0 -q -rf` | 6 failed, 4 passed (section 5) |
| R2 | C1 | the same | 10 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 uses nothing that this change adds (`stop()`, the timers, the tasks and `_coalesce_ms` are all in the base), so F0 needs no block of Q-1.

In R1 the first five red cases must fail on their `_sent` assertion. The sixth, `test_a_post_that_arrives_as_the_window_ends_has_its_own_window`, must fail on its first assertion about `reply_timer`: the base's `_fire` removes the thread's entry at its first step (`:399`), so the router has lost the reply's timer and the entry reads `None`. What the base should send in the five:

| Case | On F0 `_sent` holds |
|---|---|
| `test_the_captains_post_survives_a_members_post` | nothing: the reply alone is routed, in a thread at its limit |
| `test_a_members_post_survives_the_captains_post` | the Captain's notice to Forge only |
| `test_a_members_post_survives_another_members_post` | the two notices of LaForge's post |
| `test_a_burst_of_two_authors_is_routed_once_for_each` | the two notices of Tucker's last post |
| `test_a_routing_that_fails_does_not_stop_the_next_one` | nothing: the reply is the only post routed, and it takes the failure |

If the first two pass on F0, M22 is not a defect: stop, and bring the output to the Architect.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_the_captains_post_survives_a_members_post` | **red** |
| `test_a_members_post_survives_the_captains_post` | **red** |
| `test_a_members_post_survives_another_members_post` | **red** |
| `test_a_burst_of_two_authors_is_routed_once_for_each` | **red** |
| `test_a_routing_that_fails_does_not_stop_the_next_one` | **red** |
| `test_two_posts_of_one_author_are_routed_as_the_latest` (2) | passes: it pins what stays |
| `test_a_post_after_the_window_is_routed_by_itself` | passes: it pins what stays |
| `test_a_post_that_wakes_nobody_does_not_replace_a_waiting_system_post` | passes: it pins what stays |
| `test_a_post_that_arrives_as_the_window_ends_has_its_own_window` | **red** |

Nine functions, 10 cases: 6 red, 4 green.

**The end of a window.** The last case runs the timer's callback by hand and hands over the second post before the loop gets a turn. `await` on a coroutine that does not suspend gives the loop none, so the routing's task has not started. `asyncio.sleep(0)` then lets it take exactly its first step, since it stood in the queue before the test did. The window of 600 s is longer than the file's limit of 180 s for one test (`pyproject.toml:203`), so no real timer can take part on any host. The second call of the first callback is what holds the guard against a timer that is no longer the thread's: without the guard it would take the reply's timer.

**The end of a case (F2).** T-1's own `_rig` wraps the borrowed one. Its `finally` runs inside the borrowed context, so the router is stopped and its cancelled routings have ended before the stop service and the Ward Room stop, also when a case fails or runs out of time. Every assertion stands inside the `async with` block, so none reads a router that `stop()` has emptied. The BF-1072 file does not change.

**The clock.** `route_event_coalesced` has no point at which it gives way to the loop when it only sets a timer (`:390-431`), so two events handed over in turn are in one window on any host. After that the tests poll until the router is idle, for at most 30 s; the expected wait is one window. The 200 ms is real, about 2 s for the file. A loaded host makes the file slower and can end it in a `TimeoutError`; it cannot make a dropped post look routed or the reverse.

**Traced by reading, each case against the code:** the imports exist in the BF-1072 file; `create_post` takes `wakes_crew` by keyword (`ward_room/service.py:491-495`); `trigger_post_id` is the event's `post_id` (`ward_room_router.py:708`, `:782`); the recipients follow registry order after the named ones (`:1090-1140`), and a Captain's post that names someone goes to those only (`:1011-1013`); nothing in the rig sets a cooldown; the router calls `get_thread` with one positional argument (`:493`). The three ambient recipients of a `system` post are the ones BF-1131's last test already asserts.

The seam from the Ward Room's emitter to the router is not driven here: the events are the emitted ones, handed over by the test. `test_ad637c_wardroom_nats` holds that seam.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after Q-1. A function in Red goes red in at least one case. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/ward_room_router.py` | `waiting = self._coalesce_waiting.setdefault(thread_id, {})` | `waiting = self._coalesce_waiting[thread_id] = {}` | `test_the_captains_post_survives_a_members_post`, `test_a_members_post_survives_the_captains_post`, `test_a_members_post_survives_another_members_post`, `test_a_burst_of_two_authors_is_routed_once_for_each`, `test_a_routing_that_fails_does_not_stop_the_next_one` |
| M2 | `src/probos/ward_room_router.py` | `waiting.pop(author, None)` | `pass` | `test_a_burst_of_two_authors_is_routed_once_for_each` |
| M3 | `src/probos/ward_room_router.py` | `author = data.get("author_id", "")` | `author = data.get("post_id", "")` | `test_a_burst_of_two_authors_is_routed_once_for_each`, `test_two_posts_of_one_author_are_routed_as_the_latest` |
| M4 | `src/probos/ward_room_router.py` | `batch = self._coalesce_waiting.pop(thread_id, {})` | `batch = self._coalesce_waiting.get(thread_id, {})` | `test_a_post_after_the_window_is_routed_by_itself`, `test_a_post_that_arrives_as_the_window_ends_has_its_own_window` |
| M5 | `src/probos/ward_room_router.py` | `await self.route_event(event_type, post)` | `(t := asyncio.create_task(self.route_event(event_type, post)), self._coalesce_fire_tasks.add(t), t.add_done_callback(self._coalesce_fire_tasks.discard))` | `test_a_members_post_survives_the_captains_post`, `test_a_routing_that_fails_does_not_stop_the_next_one` |
| M6 | `src/probos/ward_room_router.py` | `except Exception:  # BF-1159: the next author's post is still routed` | `except ImportError:  # BF-1159: the next author's post is still routed` | `test_a_routing_that_fails_does_not_stop_the_next_one` |
| M7 | `src/probos/ward_room_router.py` | `self._coalesce_ms <= 0 or data.get("wakes_crew") is False:` | `self._coalesce_ms <= 0:` | `test_a_post_that_wakes_nobody_does_not_replace_a_waiting_system_post` |
| M8 | `src/probos/ward_room_router.py` | `for post in batch.values():` | `for post in [self._coalesce_timers.pop(thread_id, None), {**batch, **self._coalesce_waiting.pop(thread_id, {})}][1].values():` | `test_a_post_that_arrives_as_the_window_ends_has_its_own_window` |
| control | `src/probos/ward_room_router.py` | `AD-616: Coalesce rapid-fire post events per thread.` | `AD-616: Coalesces rapid-fire post events per thread.` | none |

Eight mutants and the control; none is slow. M5 is option 2's overlap at its shortest: the two routings run side by side, and the member's round lands on the Captain's reset. M8 gives the ownership back to `_fire`: its first step again takes the thread's timer entry and whatever waits by then, as in the candidate of round 1. M4 turns the last case red as well, because the first window's batch is then the dictionary the reply is added to. `stop()`'s new line is held by T-2's second block, not by a mutant here.

**Campaign of record:** one run, with C1's tree id and the sha256 of `ward_room_router.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 coalescing and router | `test_bf1159_coalescing_keeps_each_authors_post`, `test_bf602_ward_room_shutdown_quiesce`, `test_bf1131_stop_notice_wakes_nobody`, `test_ad616_router_hot_path`, `test_ad637c_wardroom_nats`, `test_bf1072_ward_room_cap_mentions_mode`, `test_bf1056_thread_creation_responder_cap`, `test_bf1057_registry_aware_mentions`, `test_ad628i_drill_due_checker`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1393_s1b_cycle_posts`, `test_ad621_channel_visibility`, `test_ad623_dm_convergence`, `test_bf198_router_proactive_dedup`, `test_bf236_dispatch_dedup_gate`, `test_bf193_parallel_captain_dispatch`, `test_bf200_thread_cap_awareness`, `test_bf201_thread_post_cap`, `test_bf771_intent_authorization`, `test_bf815_dispatch_admission`, `test_ad654a_async_dispatch`, `test_ward_room_agents`, `test_promotion_post_identity` |
| G2 censuses | `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1346_admission_service`, `test_ad1195_eventlog_pair_freeze`, `test_ad1428_s2_credit_census`, `test_bf156_dm_delivery`, `test_bf157_mention_response`, `test_bf190_bf191_route_evaluate`, `test_ad1270a_startup_receipts`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries`, `test_bf987_drain_prunes_finished_tasks` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what names `ward_room_router.py` or reads its source, and could flag the change.** None should move; if one wants a change, stop.

| Check | Why it stays |
|---|---|
| `tests/fixtures/ad1343_seam_registry.py:26`, `:51`, `:101`, `:212` | they name `_route_to_agents` and its calls; the change is in three other functions and adds no call the census records (`ad1343_seam_census.py:35-43`) |
| `tests/test_ad1195_eventlog_pair_freeze.py:141`, `tests/test_ad1428_s2_credit_census.py:117` | `post_bridge_alert` and `record_outcome`: not touched, and keyed by name, not by line |
| `tests/test_ad1346_admission_service.py:662` | a list of files that take the admission service |
| `test_bf156_dm_delivery.py:56`, `:68`; `test_bf157_mention_response.py:13`, `:20`, `:45` | look for texts that stay; the file must decode in the default encoding, so the new text is ASCII |
| `test_ad616_router_hot_path.py:25`, `test_bf190_bf191_route_evaluate.py:26-42`, `test_ad621_channel_visibility.py:496`, `:508` | read the source of `route_event`, `_route_to_agents` and the target finders, which do not change |
| Bare routers (`__new__`): `test_ad616...:85`, `test_ad654a...:885`, `test_bf193...:28`, `test_bf771...:604`, `test_ad1270a...:245` | none sets `_coalesce_fire_tasks`, so none reaches the timer or `stop()` today; only `test_bf602...:28` does |
| `docs/development/architecture-baseline.yaml:1029-1033` | holds `WardRoomRouter`'s triggers (lines, methods), not counts; no method is added |
| `scripts/check_architecture_principles.py:651-678` | an unowned task: the one `create_task` gets an argument and is still assigned to `task`, which the set holds |
| Tests that read `_fire`'s or `_spawn_fire`'s text | none: no test reads the source of `route_event_coalesced`, and the whole-file readers above look for other texts |

The other tests that read every file under `src/probos` were listed by search and not opened one by one (section 14): recorded, not verified. The broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `scripts/check_store_registry.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes, so the config generators do not move.

**Reviewer's checklist (properties to verify).** (a) No signature changed, and both callers of `route_event_coalesced` are as they were. (b) A waiting post is replaced only by a post of the same thread and author. (c) The posts of one window are routed one after another, in the order of arrival. (d) A routing that fails leaves the next one running and logs BF-602's warning; a cancelled one ends the batch. (e) A window's timer entry and its posts are taken once, by its own timer's callback and before the task exists; a post that arrives after that has a window of its own, and `stop()` empties both maps. (f) The stop notice still skips the window. (g) The two existing test files changed only as T-2 and T-3 say. (h) Every T-1 case stops the router and waits for its routings before the stores stop.

Declared, not findings: two quick posts of one author still lose the first; several members in one window spend a round each; a waiting post waits longer while others keep posting.

## 8. Pull request paragraph

> **BF-1159 (#2165 M22): in the Ward Room's coalescing window a post replaces a waiting post of its own author only.** The router holds a post for 200 ms so that a burst is routed once. It kept only the thread's last post, whoever wrote it. When a member posted right after the Captain, the members he named were not notified as named, and the thread's count of agent rounds was not reset. The latest post of each author now waits, and when the timer runs out they are routed one after another in the order of arrival. One after another matters: a member's routing writes the round count after its dispatch, so one that ran beside the Captain's would overwrite his reset. The timer's callback now takes its window's timer and posts itself, so a post that arrives at that moment has a window of its own. A burst of one author is still routed once. Members who post inside one window each spend a round, as they do when they post further apart. No signature and no setting changes. Refs #2165.

## 9. Comment for #2165 (after the merge; fill the brackets from the runs)

> M22 is done by BF-1159 (pull request [number], merge commit [commit]). **Changed:** in the 200 ms window a post replaces a waiting post of its own author only; the latest post of each author is routed, one after another in the order of arrival. **Proven:** with the real router and Ward Room, a Captain's post followed by a member's inside the window notifies the member he named and resets the round count, also in a thread at its limit. The same holds in the reverse order and for two members. A post that arrives just as a window ends has a window of its own. [6] of [10] cases failed before the change, and each of [8] mutants turned the named test red. **Unchanged:** a burst of one author is still routed as its last post; the stop notice still skips the window. **Cost:** members who post inside one window each spend an agent round. **Not measured:** how often two authors post within 200 ms on the vessel. **Not decided here:** M1's wider question and M21 (which `system` posts may wake the crew), and M2. This register stays open for its other items.

**The edit of M22's line in the issue body** (this line only):

- `- [ ] **M22 (P3,` becomes `- [x] **M22 (P3,`.
- After its last sentence (`Nearest neighbour: M1 and AD-616.`) append: ` **Repaired YYYY-MM-DD by BF-1159, a slice of this issue (pull request #[number], merge commit [commit]).** The latest post of each author now waits, and they are routed one after another in the order of arrival. Two quick posts of one author are still routed as the last one.`

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 and C2 shows the nine paths, and one under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] M22's line is ticked with the edit of section 9; #2165 is still open.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 11 SEARCH/REPLACE blocks (Q-1 six, T-2 two, T-3 one, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks (and 1 in section 9's edit); T-1 9 functions, 10 cases (6 red, 4 green); mutants 8 (M1 to M8), control 1, slow 0.

## 11. What this does not change

`route_event` and everything below it, both callers, the event and its keys, `event_coalesce_ms` and every other setting, the immediate routing of new threads, BF-1131's skip, the caps, cooldowns and round limits, the unread-DM check, the WebSocket events, and M1, M2 and M21.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-29, `G:\tmp\gatewt-bf1158`)

| Claim | Evidence |
|---|---|
| A second post cancels the first one's timer; the callback knows one event | `ward_room_router.py:390-431` |
| F1: `_fire` removes the thread's entry at its first step; `_spawn_fire` only creates the task | `:398-399`, `:418-425`; in round 1's candidate `:409-419`, `:432-439` |
| The loop skips a cancelled handle that is already in its queue; `cancel()` drops the handle's callback | CPython 3.12 `asyncio/base_events.py:1984-1986`, `asyncio/events.py:72-81` |
| F2: the borrowed rig stops the stop service and the Ward Room, not the router | `tests/test_bf1072_ward_room_cap_mentions_mode.py:102-105` |
| What skips the timer | `:381-388` |
| Only `route_event` resets the count, for the Captain's event | `:475-485` |
| A thread at its limit silences a member's post before the targets are chosen | `:518-527` |
| The count is read, the dispatch awaited, then the count written | `:624`, `:812`, `:857-858` |
| One notice has one author and one trigger post | `:777-782` |
| The context shows the last five replies | `:40`, `:597`, `:609-615` |
| A post's event: its keys, and that it is sent after the commit | `ward_room/messages.py:266-268`, `:285-294` |
| The HXI posts as `captain` | `ui/src/components/wardroom/WardRoomPostItem.tsx:29`, `WardRoomThreadDetail.tsx:128` |
| AD-616: "Coalescing only defers, never loses events", "only the last event is routed" | `prompts/archive/ad-616-router-hot-path.md:243`, `:160`; `decisions-era-4-evolution.md:4085` |
| The settings | `config/system.yaml:905`, `:917`; `config_models/crew.py:314`, `:327` |
| The rig, and the recipients of a `system` post in it | `tests/test_bf1072_ward_room_cap_mentions_mode.py:47-115`; `tests/test_bf1131_stop_notice_wakes_nobody.py:98-122` |
| The bare router of BF-602's tests | `tests/test_bf602_ward_room_shutdown_quiesce.py:25-34`, `:57-74`, `:118-126` |
| `asyncio.timeout` and Python 3.12 | `pyproject.toml:9`; `asyncio_mode = "auto"` at `:194` |

## 14. Absence Verified (2026-12-29, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Two callers of `route_event_coalesced` in `src/` | Grep `route_event_coalesced\|_coalesce_(timers\|ms\|fire)\|event_coalesce_ms` in `src/` | the calls at `communication.py:514` and `finalize.py:6063`; the rest is the router, the setting and one comment | yes |
| Nobody outside the router reads its timer state | the same | `_coalesce_*` only in `ward_room_router.py` | yes |
| `route_event` has one caller outside the router | Grep `\.route_event\(` in `src/probos` | `proactive.py:1368`; `ws_event_stream.py:568` is another class | yes |
| No name of this change exists yet | Grep `_coalesce_waiting`, `waiting\b`, `author = data` in the router | one log text ("waiting for Captain delivery") | yes |
| No test pins that another author's post replaces a waiting one | Grep of the first row in `tests/`; I opened BF-602, AD-616, BF-1131 and BF-1072 | two posts in one window occur in BF-1131's T2 only | yes, for the coalesced entry |
| No other test sets the state of a bare router | Grep `_coalesce_(timers\|ms\|fire)` and `WardRoomRouter\.__new__` in `tests/` | `test_ad616...` (a new thread only) and `test_bf602...` | yes |
| No test reads the text of `_fire` or `_spawn_fire` | Grep `_spawn_fire`, `route_event_coalesced` and `getsource` of the router in `tests/` | `getsource` of `route_event` only; `_fire` in BF-602's docstrings | yes |
| The router creates no other task | Grep `create_task\|ensure_future\|asyncio\.(gather\|shield)` in the router | the one `create_task` | yes |
| No check in `scripts/` names the router | Grep `ward_room_router\.py\|WardRoomRouter` in `scripts/` | none | yes |
| Tests that scan the tree | Grep `rglob\("\*\.py"\)` in `tests/` | every hit listed; I opened the ones named in section 7 | partly: see section 7 |

## 15. Prior Art and Blind Spots

No outside search: the question is the key of one debounce inside this repository. AD-616 (#200) set the window after a flood of direct messages and chose a timer that starts again on each post; its decision speaks of batching "rapid posts into a single routing decision" and does not mention two authors. BF-188 made member routing wait for the Captain's delivery; BF-1131 took the stop notice out of the window.

- **The Captain's post can wait behind a member's.** In one window a member's routing runs first when it arrived first, and that routing waits while a Captain's delivery in another thread is under way (BF-188, `:638-642`, at most 120 s). That delivery is only a dispatch. Recorded, not verified.
- **Two windows can still overlap.** A routing that takes longer than 200 ms can run beside the thread's next one, as today.
- **The attention baseline (#1973).** Notices that were dropped are now sent, so the count of reactions can rise a little. Recorded, not verified.
- **Two quick posts of one author that name different members** still notify only the second one's. Considered, deferred: that is AD-616's choice, and no report asks for more.
