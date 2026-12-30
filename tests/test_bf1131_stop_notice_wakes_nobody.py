"""BF-1131 (#2165 M1): the notice that a named member is stopped wakes nobody and spends no agent round.

Real objects: the Ward Room on tmp_path, the router, the callsign registry and the stop service (BF-1072's rig), and
the runner of agent work. Forge, LaForge and Tucker are stand-ins subscribed to Engineering; the bus records each
notification and admits it. The post events are the ones the Ward Room emitted.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.agent_work_runner import AgentWorkRunner
from probos.workforce import AGENT_WORK_METADATA_KEY
from tests.test_bf1072_ward_room_cap_mentions_mode import (
    _POST_EVENT,
    _STOP_REASON,
    _THREAD_EVENT,
    _create,
    _notices,
    _rig,
)
from tests.test_bf1074_fanout_log_level_announce_name_queue_order import _item

_QUESTION = "@Forge @LaForge coolant loop status?"


def _posts(rig: SimpleNamespace) -> list[dict[str, Any]]:
    """The data of each post event since the thread was created, in the order emitted."""
    return [data for name, data in rig.events if name == _POST_EVENT]


@pytest.mark.parametrize("cap", [0, 1])
async def test_a_stop_notice_wakes_nobody_and_spends_no_round(tmp_path: Path, cap: int) -> None:
    """D3: a Captain thread names Forge, who is stopped, and LaForge. LaForge is notified once, by the thread; the
    notice about Forge, sent through JSON as JetStream sends it, notifies nobody. Before, it notified LaForge again
    (and Tucker without a cap), spent a round and counted a second refusal."""
    async with _rig(tmp_path) as rig:
        issued = await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION, max_responders=cap)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.laforge.id, True)]  # premise
        [notice] = _posts(rig)
        assert notice["author_id"] == "system"  # premise: the router's own post
        rig.sent.clear()

        await rig.router.route_event(_POST_EVENT, json.loads(json.dumps(notice)))

        assert rig.sent == []
        assert rig.router._thread_rounds.get(created["thread_id"], 0) == 0
        assert rig.stops.refused_counts(issued.record.stop_id) == {"ward_room": 1}


async def test_a_stop_notice_does_not_take_the_place_of_a_post_that_waits(tmp_path: Path) -> None:
    """D4: the Captain's reply waits in the coalescing window when the notice arrives. The reply is still routed. Since
    BF-1159 a post on the timer replaces only its own author's; that contract's test shows what a notice could replace."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION)
        reply = await rig.ward_room.create_post(
            created["thread_id"], "captain", "The port loop, I mean.", author_callsign="Captain",
        )
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        waiting, notice = _posts(rig)
        assert (waiting["post_id"], notice["author_id"]) == (reply.id, "system")  # premise
        rig.sent.clear()

        await rig.router.route_event_coalesced(_POST_EVENT, waiting)
        await rig.router.route_event_coalesced(_POST_EVENT, notice)
        async with asyncio.timeout(10.0):  # the window is 200 ms
            while not rig.sent:
                await asyncio.sleep(0.01)

        assert {intent.params["trigger_post_id"] for intent in rig.sent} == {reply.id}


async def test_only_the_stop_notice_says_that_it_wakes_nobody(tmp_path: Path) -> None:
    """D2: the key is on the notice's event and on no other, so every other post event keeps its shape."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", _QUESTION)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        for author_id, callsign in (("captain", "Captain"), ("system", "Ship's Computer")):
            await rig.ward_room.create_post(created["thread_id"], author_id, "Any news?", author_callsign=callsign)

        notice, reply, computer = _posts(rig)

        assert notice.get("wakes_crew") is False
        assert "wakes_crew" not in reply and "wakes_crew" not in computer


async def test_a_work_notice_in_the_same_kind_of_thread_still_wakes_the_crew(tmp_path: Path) -> None:
    """D6, the control: a post of the Ship's Computer has the author id of the stop notice. The real runner reports a
    declined work item in the thread, and the members of the channel are notified, as before."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant log, please.")
        item = _item()
        item.metadata[AGENT_WORK_METADATA_KEY]["origin"]["thread_id"] = created["thread_id"]
        member = SimpleNamespace(slot_id="forge-1", department="engineering")
        runner = AgentWorkRunner(
            service=SimpleNamespace(
                crew_member=lambda key: member, notice_recipients=AsyncMock(return_value=("pulaski-1",)),
            ),
            store=SimpleNamespace(
                get_work_item=AsyncMock(return_value=item), claim_work_notice=AsyncMock(return_value=True),
            ),
            ward_room=rig.ward_room, tools=object(), requests=object(), parking=object(), executor=object(),
            runtime=None, agents=object(), callsign_of={"forge-1": "Forge", "pulaski-1": "Pulaski"}.__getitem__,
        )
        assert (await runner.decline("forge-1", item.id, "on the warp core"))[0] == "declined"
        [posted] = _posts(rig)
        assert (posted["author_id"], posted["thread_id"]) == ("system", created["thread_id"])  # premise

        await rig.router.route_event(_POST_EVENT, posted)

        assert [recipient for recipient, _named in _notices(rig)] == [rig.forge.id, rig.laforge.id, rig.tucker.id]
