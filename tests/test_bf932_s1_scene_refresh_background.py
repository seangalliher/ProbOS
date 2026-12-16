"""BF-932 (#1670) S1: the Captain's DM starts the camera describe and does not wait for it; a group round waits for it.

The stand-in consumers have the real method name and signature. The stuck describe waits on an Event that the test
sets only in ``finally``: a describe that ignores its own deadline. The route is the real ``agent_chat`` over the
BF-932 timing harness. A guard timeout fails a hung test; no assertion bounds a duration.

W1 crosses the seam review round 2 found broken (R2-F1): the real DM route, one real ``VisionConsumer`` over a real
attachment store, the real group fan-out with visual binding on, and the real embedding text of each episode; the
DM's describe is held by a gate the test opens once the round is waiting. W1c is its control: a DM whose describe has
ended before the round. W2-W4 pin the group round's wait for refreshes in flight and its one deadline; H1 and H2 pin
the helper itself.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image

from probos.cognitive.episodic import EpisodicMemory
from probos.config import CommunicationsConfig, GroupChatConfig, MemoryConfig, PerceptionConfig
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.perception import consumer as consumer_module
from probos.perception.consumer import VisionConsumer, get_or_create_working_memory, reset_working_memories_for_tests
from probos.perception.working_memory import VisionObservation
from probos.routers import thread_fanout
from probos.routers.agents import agent_chat
from probos.routers.chat import _ATTACHMENT_STORE_CACHE, _get_attachment_store, close_attachment_store
from probos.routers.thread_fanout import _maybe_force_describe_frame, group_chat_fanout
from probos.threads import ChatThreadStore
from probos.types import IntentMessage, IntentResult, LLMResponse
from tests.test_bf932_reply_path_timing import (
    _CREW_PATCH,
    _ROUTE,
    _dm,
    _field,
    _lines,
    _one,
    _req,
    _runtime,
    drain_scene_refreshes,
)

_GUARD_S = 10.0


class _StuckConsumer:
    """A describe that never returns until the test releases it."""

    def __init__(self) -> None:
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.timeouts: list[float] = []

    async def force_describe_current_frame(self, session_id: str | None = None, *, timeout_s: float = 4.0) -> str | None:
        self.timeouts.append(timeout_s)
        self.entered.set()
        await self.release.wait()
        return "scene"


@pytest.mark.asyncio
async def test_v1_a_describe_that_never_returns_does_not_hold_the_captains_reply(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.routers.agents")
    runtime = _runtime([])
    consumer = _StuckConsumer()
    runtime.vision_consumer = consumer
    try:
        with _CREW_PATCH:
            answer = await asyncio.wait_for(agent_chat("test-id", _req(), runtime), _GUARD_S)
        await asyncio.wait_for(consumer.entered.wait(), _GUARD_S)  # the refresh did start
        assert answer["response"] == "Acknowledged."
        runtime.intent_bus.send.assert_awaited_once()
        assert not consumer.release.is_set()  # the reply went out while the describe was still blocked
        assert consumer.timeouts == [4.0]
        assert _field(_one(_lines(caplog, _ROUTE)), "hook") == "scheduled"
    finally:
        consumer.release.set()
        await drain_scene_refreshes()


@pytest.mark.asyncio
async def test_v3_the_refresh_is_held_until_it_ends_and_its_failure_is_logged_once(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from probos.perception.consumer import refresh_scene_in_background  # here, so the base fails this test alone

    caplog.set_level(logging.WARNING, logger="probos.perception.consumer")
    release = asyncio.Event()
    seen: list[float] = []

    class _Failing:
        async def force_describe_current_frame(self, *, timeout_s: float = 4.0) -> str | None:
            seen.append(timeout_s)
            await release.wait()
            raise RuntimeError("vision down")

    task = refresh_scene_in_background(_Failing(), timeout_s=2.5)
    try:
        await asyncio.sleep(0)
        assert task in consumer_module._SCENE_REFRESH_TASKS and not task.done()
        release.set()
        await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), _GUARD_S)
        await asyncio.sleep(0)
    finally:
        release.set()
    assert task not in consumer_module._SCENE_REFRESH_TASKS
    assert seen == [2.5]
    failures = [r for r in caplog.records if r.getMessage().startswith("BF-932: background scene refresh failed")]
    assert len(failures) == 1


class _Unschedulable:
    """A consumer whose method returns no coroutine, so the route cannot start a task from it (the review's F3)."""

    def __init__(self) -> None:
        self.calls = 0

    def force_describe_current_frame(self, session_id: str | None = None, *, timeout_s: float = 4.0) -> None:
        self.calls += 1
        return None


@pytest.mark.asyncio
async def test_v4_a_describe_that_cannot_be_started_says_hook_failed_and_the_reply_still_goes_out(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.routers.agents")
    runtime = _runtime([])
    consumer = _Unschedulable()
    runtime.vision_consumer = consumer
    answer = await asyncio.wait_for(_dm(runtime), _GUARD_S)
    line = _one(_lines(caplog, _ROUTE))
    # BF-932 S1 (round-1 F3): the label says what happened; scheduled would claim a describe that never started.
    assert _field(line, "hook") == "failed"
    assert answer["response"] == "Acknowledged." and _field(line, "sent") == "yes"
    runtime.intent_bus.send.assert_awaited_once()
    assert consumer.calls == 1  # the route did try
    loop = asyncio.get_running_loop()
    assert [task for task in consumer_module._SCENE_REFRESH_TASKS if task.get_loop() is loop] == []  # no task started


@pytest.mark.asyncio
async def test_v5_the_background_describe_starts_after_the_dms_engagement_notification() -> None:
    # BF-932 S1 (round-1 F2, accepted by the Architect, 2026-11-27; narrowed in round 2, R2-F2): the describe a DM
    # starts runs after note_dm_activity(). This test pins that order and nothing else. Which budget the call counts
    # against is AD-733c-6's unchanged rule: the caps are enforced on the primary controller only, so the call is ENGAGED
    # accounting only when the primary controller is engaged, and the counters add up successful calls in any mode.
    # A change that describes before the notification again must revisit that decision.
    order: list[str] = []
    runtime = _runtime(order)
    runtime.perception_engagement_registry = None
    runtime.perception_mode_controller = SimpleNamespace(note_dm_activity=lambda: order.append("notify"))
    answer = await asyncio.wait_for(_dm(runtime), _GUARD_S)
    assert answer["response"] == "Acknowledged."
    assert order.count("notify") == 1 and order.count("consumer") == 1, order
    assert order.index("notify") < order.index("consumer"), order


# ----- the group round waits for the refreshes in flight (batch 2, design C; review round 2, R2-F1) -----

_OLD = "Old blue mug."
_NEW = "New green book."
_AGENTS = {"scout1": SimpleNamespace(agent_type="scout"), "bones1": SimpleNamespace(agent_type="diagnostician")}
_CALLSIGNS = {"scout": "Scout", "diagnostician": "Bones"}


class _RecordingConsumer:
    """The round's own describe: records each deadline it is given and returns at once."""

    def __init__(self) -> None:
        self.timeouts: list[float] = []

    async def force_describe_current_frame(self, session_id: str | None = None, *, timeout_s: float = 4.0) -> None:
        self.timeouts.append(timeout_s)


class _RecordingEM:
    """The episodic store's boundary: records each stored Episode (no MagicMock)."""

    def __init__(self) -> None:
        self.stored: list[Any] = []

    async def store(self, episode: Any) -> None:
        self.stored.append(episode)


def _gate_runtime(consumer: Any) -> SimpleNamespace:
    """The group round's describe gate open (perception on, the DM describe enabled), as test_ad978 builds it."""
    return SimpleNamespace(config=SimpleNamespace(perception=PerceptionConfig(enabled=True)), vision_consumer=consumer)


def _seq_clock():
    n = {"t": 0}

    def _c() -> float:
        n["t"] += 1
        return float(n["t"])

    return _c


def _jpeg(color: tuple[int, int, int]) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (16, 16), color=color).save(buf, "JPEG", quality=80)
    return buf.getvalue()


def _group_runtime(tmp_path: Path, complete: Any) -> SimpleNamespace:
    """A two-agent group room (test_ad978's construction) with visual binding on and a vision LLM stand-in."""
    (tmp_path / "attachments").mkdir(parents=True, exist_ok=True)
    return SimpleNamespace(
        chat_thread_store=ChatThreadStore(tmp_path / "threads.db", clock=_seq_clock()),
        intent_bus=IntentBus(SignalManager(reap_interval=1.0)),
        registry=SimpleNamespace(get=_AGENTS.get),
        ontology=None,
        callsign_registry=SimpleNamespace(get_callsign=_CALLSIGNS.get),
        project_store=None,
        vision_consumer=None,  # set once the consumer is built over this runtime
        perception_mode_controller=None,
        perception_engagement_registry=None,
        episodic_memory=_RecordingEM(),
        llm_client=SimpleNamespace(complete=complete),
        config=SimpleNamespace(
            group_chat=GroupChatConfig(max_speakers_per_turn=0, agent_reactivity_enabled=False),
            communications=CommunicationsConfig(),
            attachments=SimpleNamespace(enabled=False, attachments_dir=str(tmp_path / "attachments")),
            perception=PerceptionConfig(enabled=True),
            memory=MemoryConfig(episode_visual_binding_enabled=True),
        ),
    )


def _reply(agent_id: str, consumer: VisionConsumer, prompts: dict[str, str], built: asyncio.Event):
    async def _handle(intent: IntentMessage) -> IntentResult:
        prompts[agent_id] = intent.params.get("text") or ""
        built.set()  # W1 watches for the first prompt the round composes
        # The reply lasts as long as any describe still running (BF-977's set of them; there is no public view), so
        # one the round did not wait for lands before the episode is written: the round-2 candidate's order. On the
        # base and on design C none is running here.
        running = [task for task in list(consumer._force_describe_work) if not task.done()]
        if running:
            await asyncio.wait(running, timeout=_GUARD_S)
        return IntentResult(intent_id=intent.id, agent_id=agent_id, success=True, result=f"reply::{agent_id}")

    return _handle


def _seam(tmp_path: Path, complete: Any) -> SimpleNamespace:
    """W1 and W1c's world: one real consumer that the DM route and the group round share; both rings hold _OLD."""
    reset_working_memories_for_tests()
    group_rt = _group_runtime(tmp_path, complete)
    consumer = VisionConsumer(group_rt, min_interval_seconds=0.0)
    group_rt.vision_consumer = consumer
    prompts: dict[str, str] = {}
    built = asyncio.Event()
    for agent_id in _AGENTS:
        consumer.register_observer(agent_id)
        handler = _reply(agent_id, consumer, prompts, built)
        group_rt.intent_bus.subscribe(agent_id, handler, intent_names=["direct_message"])
        get_or_create_working_memory(agent_id).append(
            VisionObservation(timestamp=time.time() - 5.0, attachment_ref="sha-old", description=_OLD, novelty_score=0.9)
        )
    dm_rt = _runtime([])
    dm_rt.vision_consumer = consumer  # the one consumer both routes share, as on the vessel
    return SimpleNamespace(rt=group_rt, consumer=consumer, prompts=prompts, built=built, dm_rt=dm_rt)


async def _upload(seam: SimpleNamespace) -> str:
    """Store the new frame and make it the latest; return its sha256."""
    frame = _jpeg((30, 160, 60))
    sha_new = hashlib.sha256(frame).hexdigest()
    await _get_attachment_store(seam.rt).write(sha_new, frame, "image/jpeg")
    seam.consumer.record_uploaded_frame(sha_new, "s1", time.time())
    return sha_new


async def _dm_turn(seam: SimpleNamespace) -> None:
    with _CREW_PATCH:
        answer = await asyncio.wait_for(agent_chat("test-id", _req(), seam.dm_rt), _GUARD_S)
    assert answer["response"] == "Acknowledged."  # premise: the DM finished before the round starts


async def _group_round(seam: SimpleNamespace) -> None:
    rooms = seam.rt.chat_thread_store
    thread = rooms.create_thread(title="room", participants=list(_AGENTS))
    message = rooms.append_message(thread.id, author_id="captain", role="captain", body="what am I holding?")
    await group_chat_fanout(seam.rt, thread.id, captain_body="what am I holding?", captain_msg=message)


def _in_flight(consumer: VisionConsumer) -> list[asyncio.Future[Any]]:
    """The describes running on this loop; base-safe (the base has no _SCENE_REFRESH_TASKS, BF-977's set it has)."""
    loop = asyncio.get_running_loop()
    started = [*getattr(consumer_module, "_SCENE_REFRESH_TASKS", ()), *consumer._force_describe_work]
    return [task for task in started if task.get_loop() is loop and not task.done()]


def _assert_bound_to_the_new_frame(seam: SimpleNamespace, sha_new: str) -> None:
    episodes = {e.agent_ids[0]: e for e in seam.rt.episodic_memory.stored if e.source == "group_chat_fanout"}
    assert sorted(seam.prompts) == sorted(_AGENTS) and sorted(episodes) == sorted(_AGENTS)  # premise: both spoke, both stored
    for agent_id, episode in episodes.items():
        seen = episode.anchors.visual_description
        assert episode.anchors.visual_attachment_ref == sha_new and seen == _NEW, (agent_id, seen)  # premise: bound
        assert seen in seam.prompts[agent_id] and _OLD not in seam.prompts[agent_id], (agent_id, seam.prompts[agent_id])
        assert f"[saw: {seen}]" in EpisodicMemory._prepare_document(episode)


async def _close_seam(seam: SimpleNamespace) -> None:
    leftover = _in_flight(seam.consumer)
    if leftover:
        await asyncio.wait(leftover, timeout=_GUARD_S)
    close_attachment_store(seam.rt)
    _ATTACHMENT_STORE_CACHE.pop(id(seam.rt), None)
    reset_working_memories_for_tests()


@pytest.mark.asyncio
async def test_w1_a_group_round_after_a_dm_binds_to_each_episode_the_frame_its_prompt_saw(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # BF-932 S1 (review round 2, R2-F1; review round 3, F1): a DM's background refresh still running when a group round
    # starts must land before the round composes its prompts, so each episode's visual binding and its embedded
    # [saw: ...] text are the frame its prompt carried. The describe the DM starts is held by a gate the test opens only
    # once the round is waiting, so no premise depends on timing: the refresh is pending and holds BF-977's permit when
    # the round starts, and no prompt is composed while the gate is closed. Red on the round-2 sources and under S1M11
    # (a prompt composed from the old frame), under S1M12 (the round's wait returned while the refresh ran), and where
    # the DM awaits its describe inline (the base, B19, S1M1: no refresh is pending). W1c is the inline case's control.
    release = asyncio.Event()  # the gate: a describe cannot end until the test opens it
    in_vision = asyncio.Event()

    async def _complete(request: Any) -> LLMResponse:
        in_vision.set()
        await release.wait()
        return LLMResponse(content=_NEW, model="vision-fake")

    seam = _seam(tmp_path, _complete)
    real_wait = getattr(consumer_module, "await_scene_refreshes", None)  # absent on the base and the round-2 sources
    round_waiting = asyncio.Event()
    waits: list[asyncio.Future[float]] = []

    async def _watched_wait(*, timeout_s: float) -> float:
        inner = asyncio.create_task(real_wait(timeout_s=timeout_s))
        waits.append(inner)
        round_waiting.set()
        return await inner

    # P42 imports the helper from its module at call time, so the round awaits this wrapper. Where the helper is absent
    # nothing calls it; raising=False only lets the base and the round-2 sources reach the assertions below.
    monkeypatch.setattr(consumer_module, "await_scene_refreshes", _watched_wait, raising=False)
    round_task: asyncio.Task[None] | None = None
    watchers: list[asyncio.Task[Any]] = []
    try:
        sha_new = await _upload(seam)
        await _dm_turn(seam)
        await asyncio.wait_for(in_vision.wait(), _GUARD_S)  # premise: the DM's describe reached the vision call
        loop = asyncio.get_running_loop()
        refreshes = [
            task for task in getattr(consumer_module, "_SCENE_REFRESH_TASKS", ())
            if task.get_loop() is loop and not task.done()
        ]
        # Premise: the DM's refresh is still running. Red where the DM awaited its describe inline (BF-977's 4 s
        # deadline cancelled it; no refresh task exists: the base, B19, S1M1) or where the task is not held (S1M3).
        assert len(refreshes) == 1, refreshes
        assert seam.consumer._force_describe_lock.locked()  # premise: the refresh holds BF-977's permit
        round_task = asyncio.create_task(_group_round(seam))
        watchers = [asyncio.create_task(round_waiting.wait()), asyncio.create_task(seam.built.wait())]
        await asyncio.wait(watchers, timeout=_GUARD_S, return_when=asyncio.FIRST_COMPLETED)
        # The round has entered its wait or composed a prompt. asyncio runs ready callbacks in the order they were
        # scheduled, so the wait's first step has run before this test resumes: a wait that returns at once is done.
        assert seam.prompts == {}, seam.prompts  # no prompt composed while the gate is closed (R2-F1: R2, S1M11)
        assert len(waits) == 1 and not waits[0].done(), waits  # the round is waiting for the refresh (S1M12)
        assert not refreshes[0].done() and not release.is_set()  # premise unchanged: the refresh is still running
        release.set()
        await asyncio.wait_for(round_task, _GUARD_S)
        _assert_bound_to_the_new_frame(seam, sha_new)
    finally:
        release.set()
        for watcher in watchers:
            watcher.cancel()
        await asyncio.gather(*watchers, return_exceptions=True)
        if round_task is not None:
            if not round_task.done():
                await asyncio.wait({round_task}, timeout=_GUARD_S)
                round_task.cancel()
            await asyncio.gather(round_task, return_exceptions=True)
        await _close_seam(seam)


@pytest.mark.asyncio
async def test_w1c_a_dm_whose_describe_ended_before_the_round_gives_prompts_and_episodes_the_same_frame(
    tmp_path: Path,
) -> None:
    # A control (review round 3, F1): the base's inline-describe case. The DM's describe has ended before the round
    # starts (inline on the base and B19; drained here where it runs in the background, R2 and C), so nothing is in
    # flight and every tree binds the new frame to the prompts and the episodes alike.
    vision_calls: list[str] = []

    async def _complete(request: Any) -> LLMResponse:
        vision_calls.append(request.tier)
        return LLMResponse(content=_NEW, model="vision-fake")

    seam = _seam(tmp_path, _complete)
    try:
        sha_new = await _upload(seam)
        await _dm_turn(seam)
        started = _in_flight(seam.consumer)
        if started:  # the DM's background refresh (R2, C): let it end before the round starts
            await asyncio.wait(started, timeout=_GUARD_S)
        assert vision_calls  # premise: the DM's describe ran
        assert _in_flight(seam.consumer) == []  # premise: no describe is in flight when the round starts
        await asyncio.wait_for(_group_round(seam), _GUARD_S)
        _assert_bound_to_the_new_frame(seam, sha_new)
    finally:
        await _close_seam(seam)


@pytest.mark.asyncio
async def test_w2_a_refresh_that_never_ends_costs_the_round_its_deadline_and_skips_the_rounds_own_describe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.perception.consumer import refresh_scene_in_background  # here, so the base fails this test alone

    monkeypatch.setattr(thread_fanout, "_GROUP_DESCRIBE_DEADLINE_S", 0.2)  # the production 4.0, shortened
    stuck = _StuckConsumer()
    recorder = _RecordingConsumer()
    task = refresh_scene_in_background(stuck, timeout_s=4.0)
    try:
        await asyncio.wait_for(stuck.entered.wait(), _GUARD_S)
        assert not task.done()  # premise: the refresh is running when the round starts
        await asyncio.wait_for(_maybe_force_describe_frame(_gate_runtime(recorder)), _GUARD_S)
        assert recorder.timeouts == []  # no time left: the round's own describe is skipped
        assert not task.done() and task.cancelling() == 0  # the round neither ended nor cancelled the refresh
    finally:
        stuck.release.set()
        await drain_scene_refreshes()


@pytest.mark.asyncio
async def test_w3_after_a_refresh_ends_the_rounds_own_describe_gets_only_the_time_left() -> None:
    from probos.perception.consumer import refresh_scene_in_background  # here, so the base fails this test alone

    stuck = _StuckConsumer()
    recorder = _RecordingConsumer()
    refresh_scene_in_background(stuck, timeout_s=4.0)
    try:
        await asyncio.wait_for(stuck.entered.wait(), _GUARD_S)
        assert not stuck.release.is_set()  # premise: the refresh is running when the round starts
        asyncio.get_running_loop().call_later(0.05, stuck.release.set)  # it ends while the round waits for it
        await asyncio.wait_for(_maybe_force_describe_frame(_gate_runtime(recorder)), _GUARD_S)
    finally:
        stuck.release.set()
        await drain_scene_refreshes()
    deadline = thread_fanout._GROUP_DESCRIBE_DEADLINE_S
    assert deadline == 4.0  # the base's bound for the round's describe
    assert len(recorder.timeouts) == 1, recorder.timeouts
    assert 0 < recorder.timeouts[0] < deadline, recorder.timeouts  # the time left, not the whole deadline again


@pytest.mark.asyncio
async def test_w4_with_no_refresh_running_the_round_describes_once_with_the_whole_deadline() -> None:
    # A control: green on the base, which passes 4.0 too; no refresh is started on this test's loop.
    recorder = _RecordingConsumer()
    await asyncio.wait_for(_maybe_force_describe_frame(_gate_runtime(recorder)), _GUARD_S)
    assert recorder.timeouts == [4.0]


@pytest.mark.asyncio
async def test_h1_the_helper_returns_at_its_timeout_and_leaves_the_refresh_running_and_held() -> None:
    from probos.perception.consumer import await_scene_refreshes, refresh_scene_in_background

    stuck = _StuckConsumer()
    task = refresh_scene_in_background(stuck, timeout_s=4.0)
    try:
        await asyncio.wait_for(stuck.entered.wait(), _GUARD_S)
        left = await asyncio.wait_for(await_scene_refreshes(timeout_s=0.05), _GUARD_S)
        assert left == 0.0  # still running at the timeout: no time left
        assert not task.done() and task.cancelling() == 0  # not ended, not cancelled
        assert task in consumer_module._SCENE_REFRESH_TASKS  # still held
        stuck.release.set()
        assert await asyncio.wait_for(await_scene_refreshes(timeout_s=_GUARD_S), _GUARD_S) > 0  # one that ends
        assert task.done()
    finally:
        stuck.release.set()
        await drain_scene_refreshes()


@pytest.mark.asyncio
async def test_h2_the_helper_does_not_wait_for_a_refresh_of_another_loop() -> None:
    from probos.perception.consumer import await_scene_refreshes

    other = asyncio.new_event_loop()
    foreign = other.create_future()  # stands in for a refresh another loop started and never ended
    consumer_module._SCENE_REFRESH_TASKS.add(foreign)
    try:
        assert not foreign.done() and foreign.get_loop() is other  # premise
        assert await asyncio.wait_for(await_scene_refreshes(timeout_s=0.05), _GUARD_S) == 0.05
    finally:
        consumer_module._SCENE_REFRESH_TASKS.discard(foreign)
        other.close()


@pytest.mark.asyncio
async def test_bf1086_a_forced_describe_in_a_group_round_does_not_reach_a_participant_bound_to_one_source(
    tmp_path: Path,
) -> None:
    # BF-1086 (#2171), the reviewer's probe end to end: the round's own forced describe has no known source, so the real
    # consumer fans it out only to the observers whose binding covers every source, and the room's shared copy (BF-617) is
    # appended only for the same participants. scout1 is bound to the screen alone: its ring, its prompt and its episode
    # (BF-1085) stay on its own latest frame. bones1 keeps the default binding: the control. The typed profile store is the
    # one the consumer's fan-out filter and the router both read, as on the vessel.
    from tests.test_bf1086_shared_frame_bindings import _Profiles, _typed_profile

    async def _complete(request: Any) -> LLMResponse:
        return LLMResponse(content=_NEW, model="vision-fake")

    seam = _seam(tmp_path, _complete)
    try:
        seam.rt.profile_store = _Profiles(
            {"scout1": _typed_profile("scout1", ["screen"]), "bones1": _typed_profile("bones1", None)}
        )
        sha_new = await _upload(seam)
        await asyncio.wait_for(_group_round(seam), _GUARD_S)

        episodes = {e.agent_ids[0]: e for e in seam.rt.episodic_memory.stored if e.source == "group_chat_fanout"}
        assert sorted(seam.prompts) == sorted(_AGENTS) and sorted(episodes) == sorted(_AGENTS)  # premise: both spoke, both stored
        scout_ring = get_or_create_working_memory("scout1").latest()
        assert scout_ring is not None and scout_ring.attachment_ref == "sha-old"
        assert _NEW not in seam.prompts["scout1"] and _OLD in seam.prompts["scout1"]
        assert episodes["scout1"].anchors.visual_attachment_ref == "sha-old"
        assert f"[saw: {_NEW}]" not in EpisodicMemory._prepare_document(episodes["scout1"])
        # The control: the default binding covers every source, so the fan-out and the shared append both reach bones1.
        assert episodes["bones1"].anchors.visual_attachment_ref == sha_new
        assert _NEW in seam.prompts["bones1"]
        # The field premise comes last: on a tree without BF-1086 the assertions above are the red ones.
        shared = seam.consumer.latest_shared_observation()
        assert shared.capture_sources == ("force_describe",)
        assert shared.bound_agent_ids is None
    finally:
        await _close_seam(seam)
