"""BF-1026 slice 2 (#1960): in a live call, camera frames and proactive notices reach the member in the call.

The ship is slice 1's: real routes, registries, consumer, observer and working memories. The thread store is real, and a
call is started and ended the way the threads route does it. The model, the bus and the episode store are stand-ins.
The last test runs the real direct-message route over the BF-932 timing harness.
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

from probos.config import PerceptionConfig
from probos.perception import consumer as consumer_module
from probos.perception.consumer import get_or_create_working_memory, reset_working_memories_for_tests
from probos.perception.working_memory import VisionObservation
from probos.routers import perception as perception_router
from probos.routers.agents import agent_chat
from probos.threads import ChatThreadStore
from probos.types import IntentMessage
from tests.test_ad733a_vision_consumer import _make_jpeg, _store_frame
from tests.test_bf1026_ambient_vision_live import (
    EVERYONE,
    EZRI,
    REED,
    TWIN,
    WORF,
    _change,
    _owners,
    _seen,
    _ship,
    _told,
)
from tests.test_bf932_reply_path_timing import _CREW_PATCH, _req, _runtime, drain_scene_refreshes
from tests.test_bf932_s1_scene_refresh_background import _StuckConsumer

SESSION = "session-1"


@pytest.fixture(autouse=True)
def _time_for_the_read(monkeypatch: pytest.MonkeyPatch) -> None:
    """BF-1196: a read of the live calls that is late counts as no call, and most tests here ask what a call changes.

    D14, the test of the late read, sets a short limit of its own afterwards.
    """
    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 30.0)


def _call(ship: SimpleNamespace, tmp_path: Path, *members: str) -> str:
    """The Captain starts a call with ``members``. Returns the thread's id."""
    if not isinstance(ship.runtime.chat_thread_store, ChatThreadStore):
        ship.runtime.chat_thread_store = ChatThreadStore(tmp_path / "threads.db")
    store = ship.runtime.chat_thread_store
    thread = store.create_thread(title="a call", participants=list(members))
    store.set_meeting_active(thread.id, True)
    return thread.id


async def _send(ship: SimpleNamespace, *bound: str, **params: Any) -> None:
    """One frame reaches the consumer, bound to ``bound`` when any member is named."""
    message: dict[str, Any] = {
        "attachment_ref": await _store_frame(ship.runtime, _make_jpeg()), "session_id": SESSION, **params,
    }
    if bound:
        message["bound_agent_ids"] = list(bound)
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=message))


async def test_the_member_in_the_call_gets_a_frame_bound_to_another(tmp_path: Path) -> None:
    """D1: the issue's stale binding."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [1, 0, 1, 0]
        assert _owners(ship) == [REED, EZRI]
        assert _told(ship) == [EZRI]


async def test_an_unbound_frame_in_a_call_tells_only_the_member_in_it(tmp_path: Path) -> None:
    """D2: the other observers get the frame as before."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == [EZRI]


@pytest.mark.parametrize("how", ["ended", "archived"])
async def test_without_a_running_call_the_binding_decides(tmp_path: Path, how: str) -> None:
    """D3: the control."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        thread_id = _call(ship, tmp_path, EZRI)
        if how == "ended":
            ship.runtime.chat_thread_store.set_meeting_active(thread_id, False)
        else:
            ship.runtime.chat_thread_store.update_thread(thread_id, archived=True)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]


async def test_a_member_without_vision_gets_nothing_from_a_call(tmp_path: Path) -> None:
    """D4: the call is no grant, and nobody outside it is told instead."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, WORF)
        await _send(ship)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == []


async def test_a_call_does_not_undo_a_revoke(tmp_path: Path) -> None:
    """D5."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        assert await _change(ship, "set", False) == 200
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


async def test_an_explicit_share_during_a_call_goes_to_its_member(tmp_path: Path) -> None:
    """D6: the control. Forced and bound is AD-744's explicit share."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED, force=True)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]


@pytest.mark.parametrize("sources", [["screen"], ["camera", "screen"]], ids=["screen", "fused"])
async def test_a_bound_screen_stays_with_its_binding(tmp_path: Path, sources: list[str]) -> None:
    """D7: a call overrides a camera binding only."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED, sources=sources)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


async def test_the_members_own_source_binding_still_holds(tmp_path: Path) -> None:
    """D8: Ezri's profile takes the screen only."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        eyes = SimpleNamespace(perception=SimpleNamespace(bound_sources=["screen"]))
        ship.runtime.profile_store = SimpleNamespace(get=lambda agent_id: eyes if agent_id == EZRI else None)
        _call(ship, tmp_path, EZRI)
        await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == []


@pytest.mark.parametrize(("session_id", "told"), [(SESSION, [EZRI]), (None, [])], ids=["session", "no_session"])
async def test_a_forced_describe_without_a_binding(tmp_path: Path, session_id: str | None, told: list[str]) -> None:
    """D9: each observer gets it, as before. The DM route and the group round give no session id."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        sha = await _store_frame(ship.runtime, _make_jpeg())
        ship.consumer.record_uploaded_frame(sha, SESSION, time.time())

        assert await ship.consumer.force_describe_current_frame(session_id, timeout_s=30.0) == "A glass of water."

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == told


async def test_a_thread_store_that_fails_counts_as_no_call(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """D10."""
    def _fail() -> list[Any]:
        raise RuntimeError("the thread store cannot be read")

    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_fail)
        with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
            await _send(ship, REED)

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]
        [line] = [record for record in caplog.records if "BF-1026" in record.getMessage()]
        assert line.levelno == logging.WARNING


@pytest.mark.parametrize("calls", [[(REED, EZRI)], [(REED,), (EZRI,)]], ids=["a_group", "two_calls"])
async def test_each_member_in_a_call_gets_the_frame_and_the_notice(
    tmp_path: Path, calls: list[tuple[str, ...]],
) -> None:
    """D11: the camera is bound to the second counselor, who is in no call."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        for members in calls:
            _call(ship, tmp_path, *members)
        await _send(ship, TWIN)

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert _told(ship) == [REED, EZRI]


async def test_from_the_upload_to_what_the_member_is_shown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """D12: the HXI uploads a frame bound to Reed while Ezri is in the call."""
    async with _ship(tmp_path, counselor_sees=True) as ship:
        _call(ship, tmp_path, EZRI)
        sha = await _store_frame(ship.runtime, _make_jpeg())

        async def _stored(*_args: Any, **_options: Any) -> tuple[bool, dict[str, Any]]:
            return True, {"attachment_id": sha}

        monkeypatch.setattr(perception_router, "_validate_and_store_attachment", _stored)
        monkeypatch.setattr(perception_router, "_check_rate", lambda *_args, **_options: True)
        ship.runtime.config.perception.camera.enabled = True
        ship.runtime.intent_bus.broadcast = AsyncMock(side_effect=ship.consumer._handle)
        app = FastAPI()
        app.include_router(perception_router.router)
        app.dependency_overrides[perception_router.get_runtime] = lambda: ship.runtime
        app.dependency_overrides[perception_router.require_crew_scope] = lambda: None
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://vessel.test",
        ) as client:
            answer = await client.post(
                "/api/perception/camera/frame",
                files={"file": ("frame.jpg", _make_jpeg(), "image/jpeg")},
                data={"session_id": SESSION, "agent_ids": REED},
            )

        assert answer.status_code == 200
        assert "A glass of water." in get_or_create_working_memory(EZRI).render_for_prompt()
        assert _told(ship) == [EZRI]


async def test_a_forced_describe_that_tells_nobody_reads_no_thread(tmp_path: Path) -> None:
    """D13: the control. What the DM refresh and a group round send: no binding and no session id."""
    reads: list[str] = []

    def _read() -> list[Any]:
        reads.append("read")
        return []

    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_read)
        sha = await _store_frame(ship.runtime, _make_jpeg())
        ship.consumer.record_uploaded_frame(sha, SESSION, time.time())

        assert await ship.consumer.force_describe_current_frame(timeout_s=30.0) == "A glass of water."

        assert _seen(*EVERYONE) == [1, 1, 1, 0]
        assert reads == []


async def test_a_read_that_hangs_does_not_cost_the_frame(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D14: the read ends only when the test lets it, after the frame was delivered."""
    release = threading.Event()

    def _hang() -> list[Any]:
        release.wait(10.0)
        return []

    monkeypatch.setattr(consumer_module, "_CALL_READ_LIMIT_S", 0.05, raising=False)  # absent on the base
    async with _ship(tmp_path, counselor_sees=True) as ship:
        ship.runtime.chat_thread_store = SimpleNamespace(list_threads=_hang)
        try:
            with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
                await _send(ship, REED)
        finally:
            release.set()

        assert _seen(*EVERYONE) == [0, 0, 1, 0]
        assert _told(ship) == [REED]
        [line] = [record for record in caplog.records if "BF-1026" in record.getMessage()]
        assert line.exc_info is not None and line.exc_info[0] is TimeoutError


@pytest.mark.parametrize("bid", [False, True], ids=["prepended", "bid"])
@pytest.mark.parametrize(("age_s", "shown"), [(30.0, True), (130.0, False)], ids=["recent", "old"])
async def test_a_describe_that_never_returns_leaves_a_recent_scene(age_s: float, shown: bool, bid: bool) -> None:
    """D15: the issue's describe timeout. The old scene is the control: past the freshness window it is not shown.

    ``bid`` is ``camera_scene_bid_enabled``: off, the scene stands before the text; on, it goes beside it.
    """
    reset_working_memories_for_tests()
    sent: list[dict[str, Any]] = []

    async def _keep(intent: IntentMessage) -> None:
        sent.append(dict(intent.params))

    runtime = _runtime([], forward=_keep)
    runtime.config.perception.prompt_freshness_seconds = PerceptionConfig().prompt_freshness_seconds
    runtime.config.memory = SimpleNamespace(attention=SimpleNamespace(camera_scene_bid_enabled=bid))
    consumer = _StuckConsumer()
    runtime.vision_consumer = consumer
    get_or_create_working_memory("test-id").append(VisionObservation(
        timestamp=time.time() - age_s, attachment_ref="0" * 64, description="A red mug.", novelty_score=0.5,
    ))
    try:
        with _CREW_PATCH:
            await asyncio.wait_for(agent_chat("test-id", _req("What do you see?"), runtime), 10.0)
        await asyncio.wait_for(consumer.entered.wait(), 10.0)  # the describe did start
        assert not consumer.release.is_set()  # and it was still running when the message went out
    finally:
        consumer.release.set()
        await drain_scene_refreshes()
        reset_working_memories_for_tests()

    scene = sent[0]["_visual_scene"] if bid else sent[0]["text"]
    assert ("A red mug." in scene) is shown
    assert ("Camera not active" in scene) is not shown
