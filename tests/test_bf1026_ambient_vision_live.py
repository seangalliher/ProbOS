"""BF-1026 slice 1 (#1960): a grant or a revoke of ambient vision reaches the running vision consumer.

The routes, the two registries, the consumer, the observer that sends notices, the working memories and the override
and proposal files are real. The model, the bus and the episode store record what they are given.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.avatars import vision_proposal_history
from probos.crew_profile import CallsignRegistry
from probos.perception import vision_overrides
from probos.perception.consumer import (
    VisionConsumer,
    get_or_create_working_memory,
    reset_working_memories_for_tests,
)
from probos.perception.observer import ProactiveVisionObserver
from probos.routers import agents as agents_router
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.routers.deps import get_runtime
from probos.substrate.registry import AgentRegistry
from probos.types import IntentMessage
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame

REED, EZRI, TWIN, WORF = "architect-0", "counselor-0", "counselor-1", "security-0"
CREW = {REED: "architect", EZRI: "counselor", TWIN: "counselor", WORF: "security_officer"}
EVERYONE = (EZRI, TWIN, REED, WORF)


@asynccontextmanager
async def _ship(tmp_path: Path, *, counselor_sees: bool) -> AsyncIterator[SimpleNamespace]:
    """A vessel whose architect sees at start, whose two counselors may, and whose security officer does not."""
    reset_working_memories_for_tests()
    runtime = _build_runtime(tmp_path)
    runtime.profile_store = None
    runtime.perception_mode_controller = None
    runtime.registry = AgentRegistry()
    for agent_id, agent_type in CREW.items():
        await runtime.registry.register(SimpleNamespace(id=agent_id, agent_type=agent_type, pool=agent_type))

    profiles = tmp_path / "profiles"
    profiles.mkdir()
    sees = {"architect": True, "counselor": counselor_sees, "security_officer": False}
    for agent_type, capable in sees.items():
        text = f"callsign: {agent_type}\nvision_capable: {str(capable).lower()}\n"
        (profiles / f"{agent_type}.yaml").write_text(text, encoding="utf-8")
    runtime.callsign_registry = CallsignRegistry()
    runtime.callsign_registry.load_from_profiles(str(profiles))
    runtime.callsign_registry.bind_registry(runtime.registry)

    consumer = VisionConsumer(runtime, min_interval_seconds=0.0, supervisor_strategy_name="always")
    for member in runtime.registry.all():  # as startup does
        if runtime.callsign_registry.get_profile(member.agent_type)["vision_capable"]:
            consumer.register_observer(member.id)
    consumer.wire_proactive_observer(ProactiveVisionObserver(runtime))
    runtime.vision_consumer = consumer

    vision_overrides.configure(tmp_path / "vision_overrides.json")
    vision_proposal_history.configure(tmp_path / "vision_proposals.json")
    vision_overrides.reset_all()
    vision_proposal_history.reset_all()
    app = FastAPI()
    app.include_router(agents_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://vessel.test",
        ) as client:
            yield SimpleNamespace(runtime=runtime, consumer=consumer, client=client)
    finally:
        vision_overrides.reset_all()
        vision_proposal_history.reset_all()
        vision_overrides.configure(None)
        vision_proposal_history.configure(None)
        reset_working_memories_for_tests()
        _ATTACHMENT_STORE_CACHE.clear()


async def _frame(ship: SimpleNamespace, *bound: str) -> None:
    """One camera frame reaches the consumer, bound to ``bound`` when any member is named."""
    params: dict[str, Any] = {
        "attachment_ref": await _store_frame(ship.runtime, _make_jpeg()), "session_id": "session-1",
    }
    if bound:
        params["bound_agent_ids"] = list(bound)
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=params))


async def _change(ship: SimpleNamespace, route: str, enabled: bool, agent_id: str = EZRI) -> int:
    """The Captain sets the member's vision, or answers the member's own proposal. Returns the HTTP status."""
    base = f"/api/agent/{agent_id}/vision-capability"
    if route == "set":
        return (await ship.client.post(f"{base}/set", json={"enabled": enabled})).status_code
    proposal = await ship.client.post(f"{base}/propose", json={"rationale": "I would like to see the bridge."})
    answer = await ship.client.post(
        f"{base}/approve", params={"proposal_id": proposal.json()["proposal_id"]}, json={"approve": enabled},
    )
    return answer.status_code


def _seen(*agent_ids: str) -> list[int]:
    return [len(get_or_create_working_memory(agent_id).entries()) for agent_id in agent_ids]


def _owners(ship: SimpleNamespace) -> list[str]:
    return sorted(ship.runtime.episodic_memory.store.await_args.args[0].agent_ids)


def _told(ship: SimpleNamespace) -> list[str]:
    return sorted(call.args[0].target_agent_id for call in ship.runtime.intent_bus.send.await_args_list)


@pytest.mark.parametrize("route", ["set", "approve"])
async def test_a_grant_brings_the_next_frame_to_every_member_of_the_type(tmp_path: Path, route: str) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        await _frame(ship)
        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert await _change(ship, route, True) == 200

        await _frame(ship)

        assert _seen(*EVERYONE) == [1, 1, 2, 0]
        assert _owners(ship) == [REED, EZRI, TWIN]


async def test_a_revoke_ends_delivery_at_the_next_frame(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        # A member of the type that joined after startup: in the registry, never an observer.
        await ship.runtime.registry.register(SimpleNamespace(id="counselor-9", agent_type="counselor", pool="counselor"))
        await _frame(ship)
        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert await _change(ship, "set", False) == 200

        await _frame(ship)

        assert _seen(*EVERYONE) == [1, 1, 2, 0]
        assert _owners(ship) == [REED]


async def test_a_notice_goes_only_to_the_members_who_get_the_frame(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        await _frame(ship, EZRI)

        assert _seen(*EVERYONE) == [1, 0, 0, 0]
        assert _told(ship) == [EZRI]


async def test_an_unbound_frame_still_tells_every_observer(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=True) as ship:
        await _frame(ship)

        assert _told(ship) == [REED, EZRI, TWIN]


@pytest.mark.parametrize(
    ("route", "enabled", "agent_id", "status"),
    [("approve", False, EZRI, 200), ("set", True, "counselor-404", 404)],
    ids=["denied", "unknown_agent"],
)
async def test_a_refused_change_leaves_the_observers_alone(
    tmp_path: Path, route: str, enabled: bool, agent_id: str, status: int,
) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        assert await _change(ship, route, enabled, agent_id) == status

        await _frame(ship)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]


async def test_a_change_is_accepted_without_a_consumer(tmp_path: Path) -> None:
    async with _ship(tmp_path, counselor_sees=False) as ship:
        ship.runtime.vision_consumer = None

        assert await _change(ship, "set", True) == 200
        assert ship.runtime.callsign_registry.get_profile("counselor")["vision_capable"] is True
