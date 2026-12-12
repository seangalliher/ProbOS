"""BF-1048 (#2119): a BF-082 unread-DM notice is from the unread post's author, not the thread's.

The real Ward Room, Ward Room router and ``ProactiveCognitiveLoop._check_unread_dms``, with the AD-628i crew harness
(Tucker is the agent whose unread DMs are checked; O'Brien and Forge are peers) and a fresh Ward Room per test. T1, T2
and T3 cross the seam end to end: the Ward Room's unread query, the reroute, the router's targeting and the intent bus;
T1 and T2 also read the dispatched intent as AD-1393's cycle record does (``classify_cause``). T9 to T11 add the
router's own System notice, written by its BF-200 writer, as the thread's last post (T11: a thread with no other
post) and cross the seam end to end as well.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.cycle_cause import classify_cause
from probos.config import SystemConfig
from probos.proactive import ProactiveCognitiveLoop
from tests.test_ad628i_drill_due_checker import _crew


def _tucker(crew: SimpleNamespace) -> SimpleNamespace:
    """Tucker as the proactive loop sees an agent."""
    return SimpleNamespace(id=crew.tucker.id, agent_type=crew.tucker.agent_type, callsign="Tucker")


async def _reroute(crew: SimpleNamespace, loop: ProactiveCognitiveLoop) -> list[Any]:
    """Run Tucker's unread-DM check once; return the intents the real router dispatched."""
    crew.sent.clear()
    rt = SimpleNamespace(config=SystemConfig(), ward_room=crew.ward_room, ward_room_router=crew.router)
    await loop._check_unread_dms(_tucker(crew), rt)
    return list(crew.sent)


async def _peer_replied(crew: SimpleNamespace) -> tuple[Any, Any]:
    """Tucker opened a DM thread to Forge, and Forge replied last."""
    channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.forge.id, "Tucker", "Forge")
    thread = await crew.ward_room.create_thread(
        channel_id=channel.id, author_id=crew.tucker.id, title="[DM to @Forge]", body="Can you check the relays?",
        author_callsign="Tucker",
    )
    post = await crew.ward_room.create_post(
        thread_id=thread.id, author_id=crew.forge.id, body="Relays checked.", author_callsign="Forge",
    )
    return thread, post


async def _captain_replied(crew: SimpleNamespace, captain_callsign: str = "Captain") -> tuple[Any, Any]:
    """Tucker opened a thread in its Captain DM channel, named as AD-485's writer names it; the Captain replied last.

    ``captain_callsign`` is the reply's callsign; "" is a Captain post from an API client that names none.
    """
    channel = await crew.ward_room.create_channel(
        name=f"dm-captain-{crew.tucker.id[:8]}", channel_type="dm", created_by=crew.tucker.id,
        description="DM: Tucker -> Captain",
    )
    thread = await crew.ward_room.create_thread(
        channel_id=channel.id, author_id=crew.tucker.id, title="[DM to Captain from @Tucker]",
        body="The drill schedule is ready.", author_callsign="Tucker",
    )
    post = await crew.ward_room.create_post(
        thread_id=thread.id, author_id="captain", body="Send it over.", author_callsign=captain_callsign,
    )
    return thread, post


async def test_a_peer_reply_in_a_thread_the_agent_opened_notifies_the_agent_from_the_peer(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["thread_id"], params["author_id"], params["author_callsign"]) == (thread.id, crew.forge.id, "Forge")
    assert (params["is_captain"], params["is_dm_channel"], params["trigger_post_id"]) == (False, True, post.id)
    assert sent[0].ttl_seconds == 30.0
    cause = classify_cause(sent[0])
    assert (cause.cause, cause.sub_kind, cause.trigger_post_id, cause.trigger_author_id) == (
        "priority", "crew_dm", post.id, crew.forge.id,
    )


async def test_a_captain_reply_in_a_thread_the_agent_opened_notifies_the_agent_as_from_the_captain(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _captain_replied(crew)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["thread_id"], params["author_id"], params["author_callsign"]) == (thread.id, "captain", "Captain")
    assert (params["is_captain"], params["trigger_post_id"]) == (True, post.id)
    assert sent[0].ttl_seconds == 120.0
    cause = classify_cause(sent[0])
    assert (cause.cause, cause.sub_kind, cause.trigger_author_id) == ("priority", "captain", "captain")


async def test_a_thread_with_no_reply_is_still_from_the_peer_who_opened_it(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.obrien.id, "Tucker", "O'Brien")
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id=crew.obrien.id, title="[DM to @Tucker]", body="Drill at 0900?",
            author_callsign="O'Brien",
        )
        [row] = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert (row["author_id"], row["last_author_id"], row["last_author_callsign"], row["last_post_id"]) == (
        crew.obrien.id, crew.obrien.id, "O'Brien", "",
    )
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (
        params["thread_id"], params["author_id"], params["author_callsign"], params["is_captain"],
        params["trigger_post_id"],
    ) == (thread.id, crew.obrien.id, "O'Brien", False, "")


async def test_the_unread_row_keeps_the_threads_author_and_adds_the_last_posts(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        rows_tucker = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        rows_forge = await crew.ward_room.get_unread_dms(crew.forge.id, limit=10)
    finally:
        await crew.ward_room.stop()
    assert [
        (r["thread_id"], r["author_id"], r["author_callsign"], r["last_author_id"], r["last_author_callsign"],
         r["last_post_id"])
        for r in rows_tucker
    ] == [(thread.id, crew.tucker.id, "Tucker", crew.forge.id, "Forge", post.id)]
    assert rows_forge == []


async def test_a_captain_reply_is_routed_when_the_agents_dm_budget_is_spent(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    # premise: this budget holds back a reply that is not the Captain's
    assert (loop._dm_response_budget_exceeded(crew.tucker.id, crew.forge.id, config) or "").startswith("agent_budget")
    try:
        await _captain_replied(crew)
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [(intent.target_agent_id, intent.params["is_captain"]) for intent in sent] == [(crew.tucker.id, True)]


async def test_a_peer_reply_charges_the_agent_and_the_real_pair(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    try:
        await _peer_replied(crew)
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert len(sent) == 1
    assert list(loop._dm_pair_counts) == [":".join(sorted([crew.tucker.id, crew.forge.id]))]
    assert len(loop._dm_response_counts[crew.tucker.id]) == 1


async def test_a_peer_reply_over_the_pair_budget_is_held_back_and_the_log_names_the_peer(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.proactive")
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    pair_budget = SystemConfig().ward_room.dm_pair_exchange_budget
    try:
        thread, _ = await _peer_replied(crew)
        loop._dm_pair_counts[":".join(sorted([crew.tucker.id, crew.forge.id]))] = [time.monotonic()] * pair_budget
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert sent == []
    assert thread.id not in loop._notified_dm_threads  # retried once the window passes, as BF-257 intends
    messages = [record.getMessage() for record in caplog.records if record.name == "probos.proactive"]
    assert any("BF-257: Tucker DM response to @Forge throttled (pair_budget" in m for m in messages), messages


async def test_a_silent_agent_is_told_of_a_captain_reply_again_only_after_the_hourly_reset(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    try:
        thread, _ = await _captain_replied(crew)
        first = await _reroute(crew, loop)
        again = await _reroute(crew, loop)
        loop._notified_dm_threads_reset = time.monotonic() - 3601  # an hour has passed
        after_reset = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [(intent.target_agent_id, intent.params["is_captain"]) for intent in first] == [(crew.tucker.id, True)]
    assert again == []
    assert [(intent.target_agent_id, intent.params["thread_id"]) for intent in after_reset] == [
        (crew.tucker.id, thread.id),
    ]


async def _system_notice(crew: SimpleNamespace, thread_id: str) -> None:
    """The router's own BF-200 notice in the thread (author ``system``), written by the router's writer."""
    await crew.router._post_cap_notification(thread_id, "", "dm_convergence")
    assert await crew.ward_room.count_posts_by_author(thread_id, "system") == 1  # premise: the notice was written


async def test_a_system_notice_after_a_captain_reply_leaves_the_notice_from_the_captain(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _captain_replied(crew)
        await _system_notice(crew, thread.id)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [intent.target_agent_id for intent in sent] == [crew.tucker.id]
    params = sent[0].params
    assert (params["author_id"], params["author_callsign"], params["is_captain"], params["trigger_post_id"]) == (
        "captain", "Captain", True, post.id,
    )
    assert sent[0].ttl_seconds == 120.0


async def test_a_system_notice_after_a_peer_reply_is_unread_only_for_the_agent_the_peer_answered(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread, post = await _peer_replied(crew)
        await _system_notice(crew, thread.id)
        rows_tucker = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        rows_forge = await crew.ward_room.get_unread_dms(crew.forge.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert [
        (r["thread_id"], r["last_author_id"], r["last_author_callsign"], r["last_post_id"]) for r in rows_tucker
    ] == [(thread.id, crew.forge.id, "Forge", post.id)]
    assert rows_forge == []
    assert [
        (intent.target_agent_id, intent.params["author_id"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, crew.forge.id, post.id)]


async def test_a_captain_thread_whose_only_post_is_a_system_notice_is_from_the_captain(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        channel = await crew.ward_room.create_channel(
            name=f"dm-captain-{crew.tucker.id[:8]}", channel_type="dm", created_by=crew.tucker.id,
            description="DM: Tucker -> Captain",
        )
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id="captain", title="[DM from Captain]", body="Report when ready.",
            author_callsign="Captain",
        )
        await _system_notice(crew, thread.id)
        [row] = await crew.ward_room.get_unread_dms(crew.tucker.id, limit=10)
        sent = await _reroute(crew, ProactiveCognitiveLoop())
    finally:
        await crew.ward_room.stop()
    assert (row["last_author_id"], row["last_author_callsign"], row["last_post_id"]) == ("captain", "Captain", "")
    assert [
        (intent.target_agent_id, intent.params["is_captain"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, True, "")]
    assert sent[0].ttl_seconds == 120.0


async def test_a_captain_reply_without_a_callsign_is_routed_when_the_agents_dm_budget_is_spent(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    # premise: without the Captain exemption this budget holds the reply back
    assert (loop._dm_response_budget_exceeded(crew.tucker.id, "captain", config) or "").startswith("agent_budget")
    try:
        _, post = await _captain_replied(crew, captain_callsign="")
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert [
        (intent.target_agent_id, intent.params["is_captain"], intent.params["trigger_post_id"]) for intent in sent
    ] == [(crew.tucker.id, True, post.id)]
    assert sent[0].ttl_seconds == 120.0


async def test_a_peer_reply_in_a_thread_the_captain_opened_is_held_by_the_agents_dm_budget(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.proactive")
    crew = await _crew(tmp_path)
    loop = ProactiveCognitiveLoop()
    config = SystemConfig().ward_room
    loop._dm_response_counts[crew.tucker.id] = [time.monotonic()] * config.dm_response_budget
    try:
        channel = await crew.ward_room.get_or_create_dm_channel(crew.tucker.id, crew.forge.id, "Tucker", "Forge")
        thread = await crew.ward_room.create_thread(
            channel_id=channel.id, author_id="captain", title="[DM]", body="Compare your relay notes.",
            author_callsign="Captain",
        )
        await crew.ward_room.create_post(
            thread_id=thread.id, author_id=crew.forge.id, body="Notes attached.", author_callsign="Forge",
        )
        sent = await _reroute(crew, loop)
    finally:
        await crew.ward_room.stop()
    assert sent == []
    assert thread.id not in loop._notified_dm_threads
    messages = [record.getMessage() for record in caplog.records if record.name == "probos.proactive"]
    assert any("BF-257: Tucker DM response to @Forge throttled (agent_budget" in m for m in messages), messages
