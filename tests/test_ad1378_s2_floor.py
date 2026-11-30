"""AD-1378 S2 (L2): the audio floor (S2 contract sections 3 D10-D11 and 8).

The clock is injected and frozen: it moves only when a test advances it, so no
assertion depends on how long the test thread is delayed. A wait that has to run its
budget out uses the real clock and a ``tts_wait_s`` of 50 ms; the guards that catch a
hang are 10 s. The lease lengths are pinned here as the contract states them (2 s of
padding, 30 s by default, 90 s at most), not read from the module.
"""

from __future__ import annotations

import ast
import asyncio
import math
import sys
from pathlib import Path

import pytest

from probos.audio import floor as floor_module
from probos.audio.floor import AudioFloor, FloorBusy, FloorGrant

GUARD_S = 10.0
#: Announced long enough for a 90 s lease: only an end signal can release a hold within a guard.
LONG_S = 600.0


class _Clock:
    """A clock that stands still until a test moves it."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _Holder:
    """A task that holds the floor until told to let go."""

    def __init__(self, floor: AudioFloor, kind: str = "capture") -> None:
        self.grant: FloorGrant | None = None
        self.granted = asyncio.Event()
        self._release = asyncio.Event()
        self.task = asyncio.create_task(self._run(floor, kind))

    async def _run(self, floor: AudioFloor, kind: str) -> None:
        async with floor.hold(kind, agent_id="agent-ezri") as grant:
            self.grant = grant
            self.granted.set()
            await self._release.wait()

    async def wait_granted(self) -> FloorGrant:
        await asyncio.wait_for(self.granted.wait(), GUARD_S)
        assert self.grant is not None
        return self.grant

    async def finish(self) -> None:
        self._release.set()
        await asyncio.wait_for(self.task, GUARD_S)


async def _spin(times: int = 10) -> None:
    for _ in range(times):
        await asyncio.sleep(0)


async def _grant_tts(floor: AudioFloor, kind: str = "capture") -> str:
    async with asyncio.timeout(GUARD_S):
        async with floor.hold(kind, agent_id="agent-ezri") as grant:
            return grant.tts


async def _enter(floor: AudioFloor, kind: str) -> None:
    async with floor.hold(kind, agent_id="agent-ezri"):
        pass


async def test_second_hold_is_busy_at_once():
    floor = AudioFloor()
    async with floor.hold("play", agent_id="agent-ezri"):
        assert floor.held == "play"
        for kind in ("capture", "play"):
            with pytest.raises(FloorBusy) as busy:
                await asyncio.wait_for(_enter(floor, kind), GUARD_S)
            assert busy.value.held_kind == "play"
        assert floor.held == "play"
    assert floor.held is None
    async with floor.hold("capture", agent_id="agent-ezri"):
        assert floor.held == "capture"


async def test_floor_is_claimed_while_the_hold_waits_for_speech():
    floor = AudioFloor(clock=_Clock())
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=LONG_S)
    waiting = _Holder(floor, "play")
    await _spin()
    assert not waiting.granted.is_set()
    assert floor.held == "play"
    assert floor.snapshot()["waiting_for_speech"] is True
    with pytest.raises(FloorBusy):
        await asyncio.wait_for(_enter(floor, "capture"), GUARD_S)
    floor.tts_ended(utterance_id="u1")
    await waiting.wait_granted()
    assert floor.snapshot()["waiting_for_speech"] is False
    await waiting.finish()
    assert floor.held is None
    assert floor.snapshot()["waiting_for_speech"] is False


async def test_a_speech_start_during_the_wait_is_recorded_on_the_grant():
    floor = AudioFloor(clock=_Clock())
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=LONG_S)  # before the hold
    waiting = _Holder(floor, "play")
    await _spin()
    assert floor.snapshot()["waiting_for_speech"] is True
    floor.tts_started(utterance_id="u2", agent_id="agent-ezri", expected_s=LONG_S)  # while it waits
    floor.tts_ended(utterance_id="u1")
    await _spin()
    assert not waiting.granted.is_set()  # u2 is still sounding
    assert floor.snapshot()["waiting_for_speech"] is True
    floor.tts_ended(utterance_id="u2")
    grant = await waiting.wait_granted()
    assert floor.snapshot()["waiting_for_speech"] is False
    await waiting.finish()
    assert grant.tts == "idle"  # what the wait found: the speech had ended
    assert grant.tts_started_during is True  # read after the hold, as the dataclass says


async def test_a_speech_start_before_the_hold_is_not_a_start_during_it():
    floor = AudioFloor(clock=_Clock())
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=LONG_S)
    waiting = _Holder(floor, "capture")
    await _spin()
    floor.tts_ended(utterance_id="u1")
    grant = await waiting.wait_granted()
    await waiting.finish()
    assert grant.tts_started_during is False


async def test_capture_waits_for_tts_lease():
    floor = AudioFloor(clock=_Clock())
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=LONG_S)
    capture = _Holder(floor, "capture")
    await _spin()
    assert not capture.granted.is_set()
    floor.tts_ended(utterance_id="u1")
    grant = await capture.wait_granted()
    assert grant.tts == "idle"
    assert grant.tts_started_during is False
    await capture.finish()


async def test_hold_waits_for_every_lease_and_a_new_speech_start_extends_the_wait():
    floor = AudioFloor(clock=_Clock())
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=LONG_S)
    floor.tts_started(utterance_id="u2", agent_id="agent-other", expected_s=LONG_S)
    capture = _Holder(floor)
    await _spin()
    floor.tts_ended(utterance_id="u1")
    await _spin()
    assert not capture.granted.is_set()  # u2 is still sounding
    floor.tts_ended(utterance_id="u2")
    floor.tts_started(utterance_id="u3", agent_id="agent-ezri", expected_s=LONG_S)  # before the waiter resumes
    await _spin()
    assert not capture.granted.is_set()
    floor.tts_ended(utterance_id="u3")
    assert (await capture.wait_granted()).tts == "idle"
    await capture.finish()


async def test_tts_lease_expires_when_end_never_arrives():
    clock = _Clock()
    floor = AudioFloor(clock=clock)  # the default wait is 20 s: only the lease's own expiry can release it in time
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=3.0)
    clock.advance(5.1)  # past 3 s and 2 s of padding
    assert await _grant_tts(floor) == "idle"
    assert floor.snapshot()["leases"] == []


@pytest.mark.parametrize(
    ("expected_s", "lease_s"),
    [
        (10.0, 12.0),
        (0, 2.0),
        (None, 30.0),
        (-1, 30.0),
        (math.nan, 30.0),
        (math.inf, 30.0),
        (True, 30.0),
        ("7", 30.0),
        (88.0, 90.0),
        (600.0, 90.0),
    ],
)
async def test_lease_length_follows_the_announced_length(expected_s, lease_s):
    """2 s of padding, 30 s when the length is unknown, never more than 90 s (the contract's values)."""
    clock = _Clock()
    floor = AudioFloor(tts_wait_s=0, clock=clock)  # a wait of zero: the hold answers at once, with no real waiting
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=expected_s)
    (lease,) = floor.snapshot()["leases"]
    assert lease["remaining_s"] == lease_s
    clock.advance(lease_s - 0.1)
    assert await _grant_tts(floor) == "lease_timed_out"  # 0.1 s left: still sounding, as far as the floor knows
    assert floor.snapshot()["leases"][0]["remaining_s"] == pytest.approx(0.1, abs=1e-6)
    clock.advance(0.2)
    assert await _grant_tts(floor) == "idle"
    assert floor.snapshot()["leases"] == []


async def test_wait_gives_up_after_tts_wait_and_says_so(caplog):
    floor = AudioFloor(tts_wait_s=0.05)
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=30.0)
    with caplog.at_level("WARNING", logger=floor_module.logger.name):
        assert await _grant_tts(floor) == "lease_timed_out"
    assert any("speech lease still active" in record.getMessage() for record in caplog.records)
    assert floor.held is None


async def test_no_signal_never_waits():
    floor = AudioFloor(tts_wait_s=20.0)
    assert floor.signal_seen is False
    assert await _grant_tts(floor) == "no_signal"  # a hold that waited would trip the guard
    assert floor.signal_seen is False


async def test_a_signal_once_seen_makes_an_idle_floor_report_idle_not_no_signal():
    floor = AudioFloor()
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=1.0)
    floor.tts_ended(utterance_id="u1")
    assert floor.signal_seen is True
    assert await _grant_tts(floor) == "idle"


async def test_tts_start_during_hold_is_recorded():
    floor = AudioFloor()
    async with floor.hold("play", agent_id="agent-ezri") as grant:
        assert grant.tts == "no_signal"
        assert grant.tts_started_during is False
        floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=2.0)
        assert grant.tts_started_during is True
        assert grant.tts == "no_signal"  # what was found when it was granted does not change
        assert floor.signal_seen is True
    floor.tts_ended(utterance_id="u1")
    async with floor.hold("play", agent_id="agent-ezri") as quiet:
        assert quiet.tts_started_during is False  # a grant starts clean
    floor.tts_started(utterance_id="u2", agent_id="agent-ezri", expected_s=2.0)  # after that hold ended
    assert quiet.tts_started_during is False


async def test_unknown_end_ignored():
    floor = AudioFloor()
    before = floor.snapshot()
    floor.tts_ended(utterance_id="never-started")
    assert floor.snapshot() == before
    assert floor.signal_seen is False
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=5.0)
    floor.tts_ended(utterance_id="never-started")
    assert [lease["utterance_id"] for lease in floor.snapshot()["leases"]] == ["u1"]
    floor.tts_ended(utterance_id="u1")
    floor.tts_ended(utterance_id="u1")  # a second end for the same utterance is unknown too
    assert floor.snapshot()["leases"] == []


async def test_signal_calls_never_raise_on_bad_input():
    floor = AudioFloor()
    floor.tts_started(utterance_id="", agent_id="agent-ezri", expected_s=1.0)
    floor.tts_started(utterance_id=None, agent_id="agent-ezri", expected_s=1.0)  # type: ignore[arg-type]
    floor.tts_ended(utterance_id=None)  # type: ignore[arg-type]
    assert floor.signal_seen is False
    assert floor.snapshot()["leases"] == []
    floor.tts_started(utterance_id="u1", agent_id=42, expected_s=1.0)  # type: ignore[arg-type]
    assert floor.snapshot()["leases"][0]["agent_id"] is None


async def test_hold_is_released_by_an_error_and_by_cancellation():
    floor = AudioFloor(clock=_Clock())
    with pytest.raises(RuntimeError):
        async with floor.hold("play", agent_id="agent-ezri"):
            raise RuntimeError("the tool failed")
    assert floor.held is None
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=5.0)
    waiting = _Holder(floor)
    await _spin()
    assert floor.held == "capture"
    assert floor.snapshot()["waiting_for_speech"] is True
    waiting.task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiting.task
    assert floor.held is None
    assert floor.snapshot()["waiting_for_speech"] is False
    floor.tts_started(utterance_id="u2", agent_id="agent-ezri", expected_s=5.0)  # nothing is left to mark
    floor.tts_ended(utterance_id="u1")
    floor.tts_ended(utterance_id="u2")
    assert await _grant_tts(floor) == "idle"


async def test_unknown_kind_and_a_negative_wait_are_refused():
    floor = AudioFloor()
    with pytest.raises(ValueError):
        await _enter(floor, "speak")
    assert floor.held is None
    with pytest.raises(ValueError):
        AudioFloor(tts_wait_s=-1.0)


async def test_snapshot_reports_the_floor():
    floor = AudioFloor(tts_wait_s=7.0, clock=_Clock())
    assert floor.snapshot() == {
        "held": None,
        "held_by": None,
        "waiting_for_speech": False,
        "signal_seen": False,
        "tts_wait_s": 7.0,
        "leases": [],
    }
    floor.tts_started(utterance_id="u1", agent_id="agent-ezri", expected_s=10.0)
    snap = floor.snapshot()
    assert snap["signal_seen"] is True
    assert snap["leases"] == [{"utterance_id": "u1", "agent_id": "agent-ezri", "remaining_s": 12.0}]
    floor.tts_ended(utterance_id="u1")
    async with floor.hold("play", agent_id="agent-ezri"):
        snap = floor.snapshot()
        assert (snap["held"], snap["held_by"], snap["waiting_for_speech"]) == ("play", "agent-ezri", False)


def test_floor_imports_stdlib_only():
    tree = ast.parse(Path(floor_module.__file__).read_text(encoding="utf-8"))
    roots: set[str] = set()
    relative = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            relative = relative or node.level > 0
            if node.module:
                roots.add(node.module.split(".")[0])
    assert roots
    assert roots <= set(sys.stdlib_module_names)
    assert not relative
