"""BF-1072 (#2143 C2, C3, C5): the Ward Room router's responder cap counts the notices that pass its filters, a name
written twice is one target, and the thread API takes only the ontology's thread modes.

Contract: prompts/bf-1072-ward-room-cap-duplicate-mention-thread-mode.md. The router tests run the real
WardRoomService on tmp_path, the real WardRoomRouter, the real CallsignRegistry and a real AgentStopService, built as
tests/test_bf1056_thread_creation_responder_cap.py builds them. Forge and LaForge (Engineering) and Tucker (a
cross-department member, AD-621) are stand-ins subscribed to the Engineering channel, in that registry order. The bus
records each notice and admits it. The API tests drive the real app over a real WardRoomService through httpx in the
test's own loop. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import yaml

from probos.agent_stop import AgentStopService
from probos.api import create_app
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.runtime import ProbOSRuntime
from probos.types import DispatchAdmission
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
_POST_EVENT = "ward_room_post_created"
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py), as BF-1056 writes it.
_WORK_NOTICE = (
    '@Forge @LaForge Pulaski asks engineering for work with event_log_query: "Coolant log". Reason: audit. '
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_COMMUNICATION = Path(__file__).absolute().parents[1] / "config" / "ontology" / "communication.yaml"
#: The ontology's thread modes, read at collection: a mode added there and not to the API turns N8 and N10 red.
_ONTOLOGY_MODES = [mode["id"] for mode in yaml.safe_load(_COMMUNICATION.read_text(encoding="utf-8"))["thread_modes"]]
_STOP_REASON = "BF-1072 test"


@contextlib.asynccontextmanager
async def _rig(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real Ward Room, router, callsign registry and stop service; Forge, LaForge and Tucker subscribed to
    Engineering. Both services are stopped when the block ends, a failed assertion included."""
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    stops = AgentStopService(data_dir=tmp_path / "stops")
    await ward_room.start()
    try:
        await stops.start()
        try:
            forge = SimpleNamespace(
                id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock(),
            )
            laforge = SimpleNamespace(
                id="laforge-000000000000", agent_type="engineering_officer", is_alive=True, handle_intent=AsyncMock(),
            )
            tucker = SimpleNamespace(
                id="tucker-0000000000000", agent_type="training_officer", is_alive=True, handle_intent=AsyncMock(),
            )
            agents = [forge, laforge, tucker]  # registry order: the first target is the one a cut before the filters kept
            registry = MagicMock()
            registry.all.return_value = agents
            registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
            registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
            callsigns = CallsignRegistry()
            callsigns.load_from_profiles()
            callsigns.bind_registry(registry)
            sent: list[Any] = []

            async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
                sent.append(intent)
                return DispatchAdmission(True, route="queue")

            bus = MagicMock()
            bus.dispatch_async = dispatch_async
            trust = MagicMock()
            trust.get_score.return_value = 0.95
            router = WardRoomRouter(
                ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
                callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
                config=SystemConfig(), notify_fn=None, agent_stops=stops,
            )
            channel = await ward_room.get_channel_by_department("engineering")
            assert channel is not None  # made by WardRoomService.start
            for agent in agents:
                await ward_room.subscribe(agent.id, channel.id)
            await router.populate_membership_cache()
            yield SimpleNamespace(
                ward_room=ward_room, router=router, stops=stops, events=events, sent=sent, channel=channel,
                forge=forge, laforge=laforge, tucker=tucker,
            )
        finally:
            await stops.stop()
    finally:
        await ward_room.stop()


async def _create(rig: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await rig.ward_room.create_thread(
        rig.channel.id, author_id, "Coolant loop", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in rig.events if name == _THREAD_EVENT]
    rig.events.clear()
    return created


def _notices(rig: SimpleNamespace) -> list[tuple[str, bool]]:
    """Each notice in the order sent, as (recipient, was_mentioned)."""
    assert {i.intent for i in rig.sent} <= {"ward_room_notification"}
    return [(i.target_agent_id, i.params["was_mentioned"]) for i in rig.sent]


async def _stop_notices(rig: SimpleNamespace, thread_id: str) -> list[str]:
    """The bodies of the posts the router wrote into the thread as the system."""
    detail = await rig.ward_room.get_thread(thread_id)
    return [post["body"] for post in detail["posts"] if post["author_id"] == "system"]


async def test_a_target_on_cooldown_leaves_its_slot_to_the_next_at_creation(tmp_path: Path) -> None:
    """C2: a Captain thread with cap 1 and no @mention, Forge (the first target) on cooldown. The cap counts the
    notices that pass the filters, so LaForge takes the slot; before, the list was cut to Forge and nobody was told."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
        assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (1, "discuss", [])  # premise
        rig.router.update_cooldown(rig.forge.id)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.laforge.id, False)]


async def test_a_stopped_named_member_takes_no_slot_and_its_thread_is_told(tmp_path: Path) -> None:
    """C2 with AD-1343: a Captain thread naming Forge and LaForge with cap 1, Forge stopped. Forge's stop notice is
    posted in the thread, and LaForge takes the slot."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", "@Forge @LaForge coolant loop status?", max_responders=1)
        assert (created["max_responders"], created["mentions"]) == (1, ["Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        [notice] = await _stop_notices(rig, created["thread_id"])
        assert notice.startswith("[System] forge-00 is stopped by the Captain's order")
        assert _notices(rig) == [(rig.laforge.id, True)]


async def test_a_work_notice_whose_named_member_is_stopped_gives_the_slot_to_a_peer(tmp_path: Path) -> None:
    """D3, the decided consequence for AD-1347's shape (Ship's Computer author, cap = the number named): with Forge
    stopped, his slot passes to the next eligible target, Tucker, a subscribed peer the notice does not name; the stop
    notice still tells the thread. AgentWorkConfig is off by default, so no vessel reaches this today."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
        assert (created["max_responders"], created["mentions"]) == (2, ["Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert len(await _stop_notices(rig, created["thread_id"])) == 1
        assert _notices(rig) == [(rig.laforge.id, True), (rig.tucker.id, False)]


async def test_a_reply_follows_the_same_rule(tmp_path: Path) -> None:
    """C2 on the reply path: the cap of a stored discuss thread is read from its row. A Captain reply in a thread
    with cap 1, Forge on cooldown, notifies LaForge."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
        await rig.ward_room.create_post(created["thread_id"], "captain", "Any news?", author_callsign="Captain")
        [posted] = [data for name, data in rig.events if name == _POST_EVENT]
        rig.events.clear()
        assert "max_responders" not in posted  # premise: the reply's cap comes from the thread row
        rig.router.update_cooldown(rig.forge.id)
        await rig.router.route_event(_POST_EVENT, posted)  # the coalesced entry would delay a post by its window
        assert _notices(rig) == [(rig.laforge.id, False)]


async def test_a_target_past_the_cap_is_not_visited(tmp_path: Path) -> None:
    """The loop stops once the cap is reached, so a stopped member named after it is not asked: no stop notice and
    no refusal counted. Filtering every target and cutting afterwards would post LaForge's stop notice."""
    async with _rig(tmp_path) as rig:
        issued = await rig.stops.issue_stop(rig.laforge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", "@Forge @LaForge coolant loop status?", max_responders=1)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True)]
        assert await _stop_notices(rig, created["thread_id"]) == []
        assert rig.stops.refused_counts(issued.record.stop_id) == {}


async def test_a_name_written_twice_gets_one_notice(tmp_path: Path) -> None:
    """C3: "@Forge @Forge" is one target. The thread-created event keeps both mentions: the router drops the repeat,
    not the parser."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "@Forge @Forge coolant loop status?")
        assert created["mentions"] == ["Forge", "Forge"]  # the event's shape is unchanged
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True)]


async def test_a_repeated_name_takes_one_slot_under_a_cap(tmp_path: Path) -> None:
    """C2 with C3: "@Forge @Forge @LaForge" with cap 2 notifies Forge and LaForge once each."""
    async with _rig(tmp_path) as rig:
        created = await _create(
            rig, "captain", "Captain", "@Forge @Forge @LaForge coolant loop status?", max_responders=2,
        )
        assert (created["max_responders"], created["mentions"]) == (2, ["Forge", "Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True), (rig.laforge.id, True)]


@pytest.mark.parametrize(
    ("finder", "expected"),
    [("find_targets", ["forge"]), ("find_targets_for_agent", ["forge", "laforge", "tucker"])],
)
async def test_one_agent_named_in_two_spellings_is_one_target(
    tmp_path: Path, finder: str, expected: list[str],
) -> None:
    """C3 on the agent id each name maps to, in both target finders: "Forge" and "forge" name one agent (the callsign
    registry ignores case), so a check on the text as written would keep both."""
    async with _rig(tmp_path) as rig:
        targets = getattr(rig.router, finder)(rig.channel, "system", mentions=["Forge", "forge"])
        assert targets == [getattr(rig, name).id for name in expected]


@contextlib.asynccontextmanager
async def _api(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real app over a real WardRoomService, called through httpx in the test's own loop."""
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    try:
        runtime = MagicMock(spec=ProbOSRuntime)
        runtime.ward_room = ward_room
        runtime.add_event_listener = MagicMock()
        runtime._data_dir = None  # create_app makes model folders under a truthy data directory (api.py:441-447)
        runtime.data_dir = None
        channel = (await ward_room.list_channels())[0]
        transport = httpx.ASGITransport(app=create_app(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://probos.test") as client:
            yield SimpleNamespace(client=client, ward_room=ward_room, channel=channel)
    finally:
        await ward_room.stop()


@pytest.mark.parametrize("mode", ["chat", "memory_query", "multi_agent", "Discuss", ""])
async def test_the_api_refuses_a_thread_mode_outside_the_ontology_at_creation(tmp_path: Path, mode: str) -> None:
    """C5: a mode outside the ontology's four is refused with 422 and nothing is stored. Before, it was stored and,
    being neither inform nor discuss, routed to every target with no cap. memory_query and multi_agent are created
    in process only."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "Mode probe", "body": "b", "thread_mode": mode},
        )
        assert response.status_code == 422, response.text
        assert [error["loc"] for error in response.json()["detail"]] == [["body", "thread_mode"]]
        assert "Mode probe" not in [t.title for t in await api.ward_room.list_threads(api.channel.id)]


@pytest.mark.parametrize("mode", _ONTOLOGY_MODES)
async def test_the_api_takes_each_ontology_mode_at_creation(tmp_path: Path, mode: str) -> None:
    """C5: each mode of config/ontology/communication.yaml is accepted and stored as sent."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "Mode probe", "body": "b", "thread_mode": mode},
        )
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == mode


async def test_a_creation_without_a_mode_is_a_discuss_thread(tmp_path: Path) -> None:
    """The HXI's call (WardRoomThreadList.tsx sends no thread_mode) still creates a discuss thread."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "No mode", "body": "b", "author_callsign": "Captain"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == "discuss"


@pytest.mark.parametrize("mode", ["chat", "memory_query"])
async def test_the_api_refuses_a_thread_mode_outside_the_ontology_on_patch(tmp_path: Path, mode: str) -> None:
    """C5 on PATCH: the same 422, and the stored mode is unchanged."""
    async with _api(tmp_path) as api:
        thread = await api.ward_room.create_thread(api.channel.id, "captain", "Patch probe", "b", author_callsign="Captain")
        response = await api.client.patch(f"/api/wardroom/threads/{thread.id}", json={"thread_mode": mode})
        assert response.status_code == 422, response.text
        assert [error["loc"] for error in response.json()["detail"]] == [["body", "thread_mode"]]
        detail = await api.ward_room.get_thread(thread.id)
        assert detail["thread"]["thread_mode"] == "discuss"


@pytest.mark.parametrize("mode", _ONTOLOGY_MODES)
async def test_the_api_takes_each_ontology_mode_on_patch(tmp_path: Path, mode: str) -> None:
    """C5 on PATCH: each ontology mode is accepted and stored."""
    async with _api(tmp_path) as api:
        thread = await api.ward_room.create_thread(api.channel.id, "captain", "Patch probe", "b", author_callsign="Captain")
        response = await api.client.patch(f"/api/wardroom/threads/{thread.id}", json={"thread_mode": mode})
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == mode
