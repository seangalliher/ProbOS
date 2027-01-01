"""BF-1028 slice 3 (#1963): a vision model that keeps failing is raised on the Bridge, and a busy drop is no baseline.

The consumer, supervisor, alert service, Ward Room router, working memory and attachment store are real. The model and
the Ward Room are stand-ins, and the alert service's clock is set by the test.
"""

from __future__ import annotations

import asyncio
import logging
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Iterator
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from probos.bridge_alerts import BridgeAlertService
from probos.perception.consumer import VisionConsumer, get_or_create_working_memory, reset_working_memories_for_tests
from probos.routers.chat import _ATTACHMENT_STORE_CACHE
from probos.types import IntentMessage, LLMResponse
from tests.test_ad733a_vision_consumer import _build_runtime, _make_jpeg, _store_frame
from tests.test_bf1009_records_history_alert import _EventLog, _real_router, _WardRoom

JUNK = "!" * 31
MUG = "A mug."
SESSION = "s-bf1028-s3"
COOLDOWN = 300.0  # the alert service's default


@pytest.fixture(autouse=True)
def _fresh_module_state() -> Iterator[None]:
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()
    yield
    reset_working_memories_for_tests()
    _ATTACHMENT_STORE_CACHE.clear()


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class _Room(_WardRoom):
    """The Ward Room behind the real router. ``gate`` keeps a post waiting; ``no_channels`` makes the lookup raise."""

    def __init__(self) -> None:
        super().__init__()
        self.gate: asyncio.Event | None = None
        self.entered = asyncio.Event()
        self.no_channels = False

    async def get_channel_by_type(self, channel_type: str) -> Any:
        if self.no_channels:
            raise RuntimeError("the channel table cannot be read")
        return await super().get_channel_by_type(channel_type)

    async def create_thread(self, **kwargs: Any) -> Any:
        if self.gate is not None:
            self.entered.set()
            await self.gate.wait()
        return await super().create_thread(**kwargs)


async def _ship(tmp_path: Path, *answers: str | Exception, strategy: str = "always") -> SimpleNamespace:
    """One observer (Ezri), one stored frame, a model that gives ``answers`` in turn, and the alert path."""
    runtime = _build_runtime(tmp_path)
    runtime.profile_store = None
    runtime.llm_client.complete = AsyncMock(side_effect=[
        answer if isinstance(answer, Exception) else LLMResponse(content=answer, model="vision-fake")
        for answer in answers
    ])
    clock, room = _Clock(), _Room()
    notified: list[dict[str, Any]] = []
    runtime.bridge_alerts = BridgeAlertService(cooldown_seconds=COOLDOWN, clock=clock)
    runtime.ward_room_router = _real_router(room, _EventLog(), notified)
    consumer = VisionConsumer(
        runtime, min_interval_seconds=0.0, baseline_max_age_seconds=0.0, supervisor_strategy_name=strategy,
    )
    consumer.register_observer("ezri")
    sha = await _store_frame(runtime, _make_jpeg())
    return SimpleNamespace(runtime=runtime, consumer=consumer, clock=clock, room=room, notified=notified, sha=sha)


async def _send(ship: SimpleNamespace, sha: str, **params: Any) -> None:
    message = {"attachment_ref": sha, "session_id": SESSION, **params}
    await ship.consumer._handle(IntentMessage(intent="vision_observation", params=message))


async def _frames(ship: SimpleNamespace, count: int) -> None:
    for _ in range(count):
        await _send(ship, ship.sha)


def _posts(ship: SimpleNamespace) -> int:
    return len(ship.room.threads)


def _rows() -> list[str]:
    return [row.description for row in get_or_create_working_memory("ezri").entries()]


@pytest.mark.parametrize(
    "answer", [JUNK, "", RuntimeError("the model server is down")], ids=["marks", "empty", "failed_call"],
)
async def test_three_unusable_answers_in_a_row_are_raised_once(tmp_path: Path, answer: str | Exception) -> None:
    """A1."""
    ship = await _ship(tmp_path, *[answer] * 13)
    await _frames(ship, 2)
    assert _posts(ship) == 0

    await _frames(ship, 1)

    [post] = ship.room.threads
    assert post["title"] == "[ADVISORY] Vision Model Gives No Usable Description"
    assert post["channel_id"] == "ship-channel"
    assert "last 3 answers" in post["body"]
    assert [note["notification_type"] for note in ship.notified] == ["info"]
    for _ in range(10):
        ship.clock.now += 3600.0
        await _frames(ship, 1)
    assert _posts(ship) == 1
    assert _rows() == []


async def test_a_usable_answer_ends_the_run(tmp_path: Path) -> None:
    """A2."""
    ship = await _ship(tmp_path, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK)
    await _frames(ship, 5)
    assert _posts(ship) == 0
    await _frames(ship, 1)
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 4)

    assert _posts(ship) == 2


async def test_a_run_inside_the_cooldown_is_raised_after_it(tmp_path: Path) -> None:
    """A3."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, JUNK)
    await _frames(ship, 3)
    assert _posts(ship) == 1
    await _frames(ship, 4)
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 2


@pytest.mark.parametrize("trouble", ["refused", "raises"])
async def test_a_post_that_fails_is_tried_again_and_the_frames_go_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, trouble: str,
) -> None:
    """A4: the router reports a refused post as False, and passes on what a channel lookup raises."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK, MUG)
    ship.room.locked = trouble == "refused"
    ship.room.no_channels = trouble == "raises"
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frames(ship, 3)
    assert _posts(ship) == 0
    assert [record for record in caplog.records if "dropped frame" in record.getMessage()] == []

    ship.room.locked = ship.room.no_channels = False
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 2)

    assert _posts(ship) == 1
    assert _rows() == [MUG]


async def test_the_captains_mute_holds_it_back(tmp_path: Path) -> None:
    """A5."""
    ship = await _ship(tmp_path, *[JUNK] * 6)
    ship.runtime.bridge_alerts.mute_alert("vision_health")
    await _frames(ship, 5)
    assert _posts(ship) == 0

    ship.runtime.bridge_alerts.unmute_alert("vision_health")
    await _frames(ship, 1)

    assert _posts(ship) == 1


@pytest.mark.parametrize("missing", ["bridge_alerts", "ward_room_router"])
async def test_without_an_alert_path_the_frames_go_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, missing: str,
) -> None:
    """A6: the control."""
    # BF-1196: as in T7 of slice 1, a late read of the live calls would log exception info.
    monkeypatch.setattr("probos.perception.consumer._CALL_READ_LIMIT_S", 30.0)
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK, MUG)
    setattr(ship.runtime, missing, None)
    with caplog.at_level(logging.WARNING, logger="probos.perception.consumer"):
        await _frames(ship, 5)
    assert [record for record in caplog.records if record.exc_info] == []
    assert _rows() == [MUG]


async def test_forced_describes_count(tmp_path: Path) -> None:
    """A7."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK)
    for _ in range(3):
        ship.consumer.record_uploaded_frame(ship.sha, SESSION, time.time())
        assert await ship.consumer.force_describe_current_frame(SESSION, timeout_s=30.0) is None
    assert _posts(ship) == 1


async def _third_answer_waits_in_the_post(ship: SimpleNamespace) -> asyncio.Task[None]:
    await _frames(ship, 2)
    ship.room.gate = asyncio.Event()
    third = asyncio.create_task(_frames(ship, 1))
    await asyncio.wait_for(ship.room.entered.wait(), 10.0)
    return third


async def test_a_recovery_during_the_post_starts_a_new_run(tmp_path: Path) -> None:
    """A8."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK)
    third = await _third_answer_waits_in_the_post(ship)
    await _frames(ship, 1)
    ship.room.gate.set()
    await third
    ship.room.gate = None
    assert _posts(ship) == 1

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 3)

    assert _posts(ship) == 2


async def test_a_run_whose_post_is_cancelled_is_raised_later(tmp_path: Path) -> None:
    """A9: a forced describe is cancelled at its caller's deadline, whatever step it is in."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, JUNK)
    third = await _third_answer_waits_in_the_post(ship)
    third.cancel()
    with pytest.raises(asyncio.CancelledError):
        await third
    ship.room.gate = None
    assert _posts(ship) == 0

    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 1


@pytest.mark.parametrize("ending", ["refused", "cancelled"])
async def test_an_older_post_that_fails_leaves_the_next_run_told(tmp_path: Path, ending: str) -> None:
    """A10: the model recovers while the post waits, the next run is told, and only then does the older post fail."""
    ship = await _ship(tmp_path, JUNK, JUNK, JUNK, MUG, JUNK, JUNK, JUNK, JUNK)
    older = await _third_answer_waits_in_the_post(ship)
    gate, ship.room.gate = ship.room.gate, None
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 4)
    assert _posts(ship) == 1

    if ending == "refused":
        ship.room.locked = True
        gate.set()
        await older
        ship.room.locked = False
    else:
        older.cancel()
        with pytest.raises(asyncio.CancelledError):
            await older
    ship.clock.now += COOLDOWN + 1.0
    await _frames(ship, 1)

    assert _posts(ship) == 1


def _other_scene() -> bytes:
    """Left half black, right half white: unlike the plain red frame in brightness, layout and colour."""
    image = Image.new("RGB", (16, 16), (0, 0, 0))
    image.paste((255, 255, 255), (8, 0, 16, 16))
    out = BytesIO()
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


async def _busy_ship(tmp_path: Path, strategy: str) -> SimpleNamespace:
    """The model is at work on the first scene until ``free`` is set; ``other`` is a second scene."""
    ship = await _ship(tmp_path, strategy=strategy)
    started, ship.free, ship.asked = asyncio.Event(), asyncio.Event(), []

    async def _answer(request: Any) -> LLMResponse:
        ship.asked.append(request)
        started.set()
        await ship.free.wait()
        return LLMResponse(content=MUG, model="vision-fake")

    ship.runtime.llm_client.complete = _answer
    ship.other = await _store_frame(ship.runtime, _other_scene())
    ship.first = asyncio.create_task(_send(ship, ship.sha))
    await asyncio.wait_for(started.wait(), 10.0)
    return ship


def _decisions(ship: SimpleNamespace) -> list[tuple[str, float]]:
    """The operator's list, newest first."""
    return [(entry["reason"], entry["novelty_score"]) for entry in ship.consumer.recent_decisions()]


@pytest.mark.parametrize("strategy", ["ahash", "motion", "scene_change"])
async def test_a_scene_dropped_as_busy_is_described_when_the_model_is_free(tmp_path: Path, strategy: str) -> None:
    """B1: compared with the described scene, so the score is not the 1.0 of no baseline. No minimum interval here."""
    ship = await _busy_ship(tmp_path, strategy)
    await _send(ship, ship.other)
    assert _decisions(ship)[0][0] == "busy"
    ship.free.set()
    await ship.first

    await _send(ship, ship.other)

    reason, score = _decisions(ship)[0]
    assert reason == "novel"
    assert 0.3 < score < 1.0
    assert len(ship.asked) == 2


async def test_a_frame_during_a_describe_has_one_entry(tmp_path: Path) -> None:
    """B2."""
    ship = await _busy_ship(tmp_path, "ahash")
    await _send(ship, ship.other)
    assert _decisions(ship) == [("busy", 0.0), ("first_frame", 1.0)]
    ship.free.set()
    await ship.first


async def test_a_forced_frame_during_a_describe_keeps_its_two_entries(tmp_path: Path) -> None:
    """B3: the control."""
    ship = await _busy_ship(tmp_path, "ahash")
    await _send(ship, ship.other, force=True)
    assert _decisions(ship) == [("busy", 1.0), ("forced", 1.0), ("first_frame", 1.0)]
    ship.free.set()
    await ship.first
