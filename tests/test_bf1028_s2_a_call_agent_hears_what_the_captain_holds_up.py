"""BF-1028 slice 2 (#1963): in a call, a visual question speaks for the Captain's next few turns, and the quiet default holds.

The route tests run the production chain of ``tests/test_ad1378_s0_e2e.py``: the real ``agent_chat`` route, thread store, bus,
agent, sanity gate and reply pipeline, and for the replay the real held-turn queue and its startup wiring. Only the model is
scripted, and the assertions read the request it was sent. The camera is two observations in the agent's real working memory, with
the novelty the can frames had on 2026-11-29. The budget tests compose the real ``AttentionFaculty`` with a budget the configuration
accepts. Names the change adds are imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.attention import estimate_tokens
from probos.config_models.cognition import AttentionConfig
from probos.perception import consumer as consumer_module
from probos.perception.consumer import get_or_create_working_memory
from probos.perception.working_memory import VisionObservation
from probos.routers import chat as chat_module
from probos.routers.agents import agent_chat
from probos.routers.thread_fanout import _fan_one_round
from probos.threads import ChatThreadStore, ProjectStore
from tests.test_ad1031_camera_bid import _dm_obs, _make_on_agent, _render_scene
from tests.test_ad1357_context_manifest import _OneReply
from tests.test_ad1378_s0_e2e import ScriptedLLM, Vessel
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, workers  # noqa: F401  (``workers`` is requested by name)

_CAN = "A person holds a can of sparkling grapefruit drink up to the camera."
_BLOCK = "--- Current Visual Context ---"
_LINE = "[Live camera]"
_KEY = "_visual_follow_through"
_ASK = "What am I holding in my hand?"
_REPLIES = (
    "Quiet so far, Captain.", "Still quiet down here.", "Nothing new since we spoke.", "The crew is in good spirits.",
    "All is well tonight.",
)
_AN_HOUR = 3600.0


class _Clock:
    """The thread store's clock: always moves forward, and can be set back, or ahead, to write an earlier or a later row."""

    def __init__(self) -> None:
        self.back = 0.0
        self._start = time.time() - 1.0  # behind the ship's clock, so that its ticks do not pass it
        self._count = 0

    def __call__(self) -> float:
        self._count += 1
        return self._start - self.back + self._count * 0.001


def _one_clock(clock: _Clock, monkeypatch: pytest.MonkeyPatch) -> None:
    """From here on the ship's clock is set back and put right together with the store's."""
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() - clock.back)


def _seen(novelty: float) -> VisionObservation:
    return VisionObservation(timestamp=time.time(), attachment_ref="sha-can", description=_CAN, novelty_score=novelty)


async def _vessel(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, *, call: bool = True, suppress_below: float = 0.15,
) -> tuple[Vessel, _Clock]:
    """A vessel whose agent has just seen the can twice, in a scene that hardly changed; in a call that began an hour ago unless told otherwise."""
    monkeypatch.setattr(consumer_module, "_WORKING_MEMORIES", {})
    monkeypatch.setattr(consumer_module, "_WM_STORE", None)
    vessel = await Vessel.build(tmp_path, workers)
    clock = _Clock()
    vessel.threads = vessel.runtime.chat_thread_store = ChatThreadStore(tmp_path / "threads.db", clock=clock)
    vessel.runtime.config.perception.enabled = True
    vessel.runtime.config.memory.attention.camera_recessive_suppress_threshold = suppress_below
    clock.back = _AN_HOUR
    vessel.threads.set_meeting_active(vessel.thread_id, call)
    clock.back = 0.0
    ring = get_or_create_working_memory(vessel.agent_id)
    for novelty in (0.08, 0.06):
        ring.append(_seen(novelty))
    return vessel, clock


def _sent(request: Any) -> str:
    return (request.prompt or "") + json.dumps(request.messages or [], default=str)


def _shown(requests: list[Any]) -> list[str]:
    """What each request holds of the scene: the ``full`` block, the quiet ``line`` or ``none``."""
    found = []
    for request in requests:
        text = _sent(request)
        full, line = _BLOCK in text, _LINE in text
        assert not (full and line)
        assert (_CAN in text) is (full or line)
        found.append("full" if full else "line" if line else "none")
    return found


def _model(path: str, turns: int) -> Any:
    return ScriptedLLM(*_REPLIES[:turns]) if path == "agentic" else _OneReply(_REPLIES[0])


async def _connected(vessel: Vessel, path: str, turns: int) -> tuple[Any, Any]:
    """The model and the agent, on the agentic path or the single pass."""
    model = _model(path, turns)
    agent = await vessel.connect(model)
    vessel.runtime.config.dm_agentic.enabled = path == "agentic"
    return model, agent


async def _on_a_budget(vessel: Vessel, path: str, **options: Any) -> tuple[Any, Any]:
    """The model and the agent for one turn, with the smallest budget the configuration accepts and the real faculty deciding."""
    vessel.runtime.config.memory.attention = AttentionConfig(
        enabled=True, token_budget=1000, camera_recessive_suppress_threshold=0.0, **options,
    )
    model, agent = await _connected(vessel, path, 1)
    agent._compose_attention_organ()
    assert agent._active_attention_faculty() is not None  # premise: the real faculty decides
    return model, agent


async def _turns(vessel: Vessel, *steps: str | Callable[[], object], path: str = "agentic") -> list[str]:
    """The Captain says each text of ``steps`` through the real route, and each callable runs in its place; what the model was shown."""
    said = [step for step in steps if isinstance(step, str)]
    model, _agent = await _connected(vessel, path, len(said))
    for step in steps:
        if isinstance(step, str):
            await vessel.chat(model, step)
        else:
            step()
    assert len(model.requests) == len(said)  # premise: one request for each turn
    return _shown(model.requests)


# --- the follow-through -------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
async def test_plain_follow_ups_to_a_visual_question_carry_the_full_scene(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, path: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    shown = await _turns(
        vessel, _ASK, "Try again.", "Try it now.", "Once more, please.", "How goes the day?", path=path,
    )
    assert shown == ["full", "full", "full", "full", "none"]
    params = [intent.params for intent in vessel.delivered]
    assert [turn.get("live_call") for turn in params] == [True] * 5  # premise: every turn was in the call
    assert [turn.get(_KEY) for turn in params] == [None, True, True, True, None]


@pytest.mark.parametrize(("suppress_below", "wanted"), [(0.15, "none"), (0.0, "line")], ids=["suppressed", "one_line"])
async def test_an_unchanged_scene_on_ordinary_call_turns_stays_quiet(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, suppress_below: float, wanted: str,
) -> None:
    # The BF-632 guard the Captain asked for on #1963: a call by itself never makes the scene prominent.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, suppress_below=suppress_below)
    shown = await _turns(vessel, "How goes the day?", "And the evening?", "Any news from the crew?", "Thank you, Ezri.")
    assert shown == [wanted] * 4


async def test_an_ordinary_see_does_not_start_a_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    assert await _turns(vessel, "I see what you mean.", "How goes the day?") == ["full", "none"]


@pytest.mark.parametrize(("suppress_below", "wanted"), [(0.15, "none"), (0.0, "line")], ids=["suppressed", "one_line"])
async def test_a_text_chat_has_no_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, suppress_below: float, wanted: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, call=False, suppress_below=suppress_below)
    reads: list[str] = []

    def _read(thread_id: str, *_args: Any, **_options: Any) -> list[Any]:
        reads.append(thread_id)
        return []

    monkeypatch.setattr(vessel.threads, "messages_after", _read, raising=False)
    assert await _turns(vessel, "Can you see this?", "Try it now.") == ["full", wanted]
    assert [_KEY in intent.params for intent in vessel.delivered] == [False, False]
    assert reads == []  # outside a call the thread is not read for this


@pytest.mark.parametrize(
    ("seconds_ago", "wanted"), [(300.0, "full"), (700.0, "none"), (-120.0, "none")],
    ids=["five_minutes_ago", "past_ten_minutes", "ahead_of_the_clock"],
)
async def test_a_visual_question_counts_for_ten_minutes(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, seconds_ago: float, wanted: str,
) -> None:
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    clock.back = seconds_ago
    vessel.say("captain", "Can you see this?")
    clock.back = 0.0
    assert await _turns(vessel, "Good evening, Ezri.") == [wanted]


async def test_a_clock_set_back_in_a_call_gives_no_extra_turn(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The three turns are dated before the question, and by more than ten minutes. They were still said after it, so they use
    # it up: neither their order nor their number may come from a date.
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    _one_clock(clock, monkeypatch)
    shown = await _turns(
        vessel, "Can you see this?", lambda: setattr(clock, "back", 900.0), "Try again.", "Try it now.", "Once more, please.",
        lambda: setattr(clock, "back", 0.0), "How goes the day?",
    )
    assert shown == ["full", "none", "none", "none", "none"]


@pytest.mark.parametrize("before", ["text_chat", "last_call", "last_call_clock_set_back"])
async def test_a_visual_question_from_before_the_call_does_not_count(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, before: str,
) -> None:
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch, call=before != "text_chat")

    def _a_new_call() -> None:
        vessel.say("captain", "Can you see this now?")  # his last words before Start, with no reply after them
        vessel.threads.set_meeting_active(vessel.thread_id, False)
        clock.back = 120.0 if before == "last_call_clock_set_back" else 0.0
        vessel.threads.set_meeting_active(vessel.thread_id, True)
        clock.back = 0.0

    assert await _turns(vessel, "Can you see this?", _a_new_call, "Good evening, Ezri.") == ["full", "none"]
    params = vessel.delivered[-1].params
    assert params.get("live_call") is True and _KEY not in params


async def test_a_question_asked_while_the_clock_is_behind_counts_in_its_own_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The question is dated before the last call's last message, and it is a question of this call all the same.
    vessel, clock = await _vessel(tmp_path, workers, monkeypatch)
    _one_clock(clock, monkeypatch)
    vessel.say("captain", "Good evening, Ezri.")

    def _a_new_call_with_the_clock_back() -> None:
        clock.back = 120.0
        vessel.threads.set_meeting_active(vessel.thread_id, False)
        vessel.threads.set_meeting_active(vessel.thread_id, True)

    shown = await _turns(
        vessel, _a_new_call_with_the_clock_back, "Can you see this?", "Try again.", lambda: setattr(clock, "back", 0.0),
        "Try it now.", "Once more, please.", "How goes the day?",
    )
    assert shown == ["full", "full", "full", "full", "none"]


@pytest.mark.parametrize(
    ("role", "metadata"), [("captain", {"source": "work_item_dispatch"}), ("agent", {})], ids=["work_item", "agent"],
)
async def test_only_the_captains_own_words_start_a_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, role: str, metadata: dict[str, Any],
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    vessel.say(role, "Look at this and describe it.", **metadata)
    assert await _turns(vessel, "How goes the day?") == ["none"]


@pytest.mark.parametrize("rows", ["work_items", "agent_rows"])
async def test_rows_of_others_do_not_use_up_the_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, rows: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)

    def _others_write() -> None:
        if rows == "agent_rows":
            for count in range(45):
                vessel.say("agent", f"Log entry {count}.")
            return
        for count in range(20):  # the two rows a dispatched work item leaves (``_handle_work_item_dispatch``)
            vessel.say("captain", f"Routine work item {count}.", source="work_item_dispatch", work_item_id=f"job-{count}")
            vessel.say("agent", f"Routine work item {count} is complete.", work_item_id=f"job-{count}")

    assert await _turns(vessel, "Can you see this?", _others_write, "Try it now.") == ["full", "full"]


@pytest.mark.parametrize(
    ("before", "slow", "later", "scenes", "keys"),
    [
        (
            [], "How goes the day?", ["Can you see this?", "Try again.", "Try it now.", "Once more, please."],
            ["full", "full", "full", "full", "none"], [None, True, True, True, None],
        ),
        (
            ["Can you see this?"], "Try again.", ["Try it now.", "Once more, please.", "How goes the day?"],
            ["full", "full", "full", "none", "full"], [None, True, True, None, True],
        ),
    ],
    ids=["later_question", "first_follow_up"],
)
async def test_a_turn_answered_late_keeps_its_place_among_the_captains_messages(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, before: list[str], slow: str, later: list[str],
    scenes: list[str], keys: list[bool | None],
) -> None:
    # One message waits for its attachment to be read, and the later ones are answered first. Each counts where he sent it.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _connected(vessel, "agentic", 5)
    vessel.runtime.config.attachments.attachments_dir = str(tmp_path / "attachments")
    files = chat_module._get_attachment_store(vessel.runtime)
    blob = b"Routine attachment data."
    sha = hashlib.sha256(blob).hexdigest()
    await files.write(sha, blob, "text/plain")
    read, reading, released = files.read, asyncio.Event(), asyncio.Event()

    async def _held(content_hash: str) -> bytes:
        reading.set()
        await released.wait()
        return await read(content_hash)

    monkeypatch.setattr(files, "read", _held)
    for text in before:
        await vessel.chat(model, text)
    turn = SimpleNamespace(message=slow, history=[], attachment_ids=[sha], thread_id=None, system_trigger=False)
    waiting = asyncio.create_task(agent_chat(vessel.agent_id, turn, vessel.runtime))
    try:
        await asyncio.wait_for(reading.wait(), timeout=HANG_GUARD_S)
        for text in later:
            await vessel.chat(model, text)
        released.set()
        await asyncio.wait_for(waiting, timeout=HANG_GUARD_S)
    finally:
        waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)
    assert [intent.params["captain_message"] for intent in vessel.delivered] == [*before, *later, slow]  # premise: answered last
    assert blob.decode() in _sent(model.requests[-1])  # premise: with its attachment
    assert _shown(model.requests) == scenes
    assert [intent.params.get(_KEY) for intent in vessel.delivered] == keys


async def test_a_turn_whose_message_was_not_stored_has_no_follow_through(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    # Three messages of his came after the question, so this one is the fourth, although the thread does not hold it.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    for text in ("Can you see this?", "Try again.", "Try it now.", "Once more, please."):
        vessel.say("captain", text)
    append = vessel.threads.append_message

    def _busy(thread_id: str, *, role: str, **options: Any) -> Any:
        if role == "captain":
            raise RuntimeError("the thread store is busy")
        return append(thread_id, role=role, **options)

    monkeypatch.setattr(vessel.threads, "append_message", _busy)
    model = ScriptedLLM(_REPLIES[0])
    with caplog.at_level(logging.WARNING, logger="probos.routers.agents"):
        reply = await vessel.chat(model, "How goes the day?")
    warned = [record.getMessage() for record in caplog.records]
    assert len([text for text in warned if text.startswith("AD-791a: append captain message failed")]) == 1  # premise
    assert reply["response"] == _REPLIES[0]
    assert _shown(model.requests) == ["none"] and _KEY not in vessel.delivered[-1].params
    assert [text for text in warned if text.startswith("BF-1028")] == []


@pytest.mark.parametrize("trouble", ["busy", "undated"])
async def test_a_thread_that_cannot_be_read_costs_the_follow_through_only(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any, trouble: str,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, suppress_below=0.0)
    if trouble == "busy":
        def _busy(*_args: Any, **_options: Any) -> Any:
            raise RuntimeError("the thread store is busy")

        monkeypatch.setattr(vessel.threads, "messages_after", _busy, raising=False)
    else:  # a visual question of this call has a text for a date
        asked = vessel.say("captain", "Can you see this?")
        with sqlite3.connect(tmp_path / "threads.db") as database:
            database.execute("UPDATE chat_thread_messages SET created_at = 'unknown' WHERE id = ?", (asked.id,))
        assert vessel.threads.list_messages(vessel.thread_id)[-1].created_at == "unknown"  # premise: the store returns it as it is
    model = ScriptedLLM(_REPLIES[0])
    with caplog.at_level(logging.WARNING, logger="probos.routers.agents"):
        reply = await vessel.chat(model, "How goes the day?")
    assert reply["response"] == _REPLIES[0]
    assert _shown(model.requests) == ["line"]  # what this message earns by itself
    assert len([record for record in caplog.records if record.getMessage().startswith("BF-1028: could not read")]) == 1


# --- a held turn, and the mark of the call ------------------------------------------------------------


@pytest.mark.parametrize(
    ("call", "novelty", "path"),
    [
        ("running", 0.06, "agentic"), ("ended", 0.06, "agentic"), ("ended", 0.8, "agentic"), ("ended", 0.8, "single_pass"),
        ("unreadable", 0.8, "agentic"), ("unreadable", 0.8, "single_pass"),
    ],
    ids=[
        "running", "ended", "ended_new_scene-agentic", "ended_new_scene-single_pass", "unreadable-agentic",
        "unreadable-single_pass",
    ],
)
async def test_a_held_follow_up_is_replayed_for_the_call_as_it_is_then(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: Any, call: str, novelty: float, path: str,
) -> None:
    caplog.set_level(logging.WARNING, logger="probos.startup.finalize")
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _connected(vessel, path, 2)
    await vessel.chat(model, "Can you see this?")
    get_or_create_working_memory(vessel.agent_id).append(_seen(novelty))
    queue = vessel.hold_degraded_turns()
    vessel.empty_deliveries = 1
    try:
        await vessel.chat(model, "Try it now.")
        assert queue.held_for(vessel.thread_id) is not None and len(model.requests) == 1  # premise: held, never sent to the model
        held = vessel.delivered[-1].params
        assert held.get(_KEY) is True and held["_visual_novelty"] == novelty  # premise: it was held in a follow-through
        vessel.threads.set_meeting_active(vessel.thread_id, call != "ended")
        if call == "unreadable":  # the call runs on, but the replay's own read of its thread fails
            real = vessel.threads.get_thread
            failed: list[str] = []

            def _busy_once(thread_id: str) -> Any:
                if not failed:
                    failed.append(thread_id)
                    raise RuntimeError("the thread store is busy")
                return real(thread_id)

            monkeypatch.setattr(vessel.threads, "get_thread", _busy_once)
        vessel.recover()
        assert await asyncio.wait_for(queue.drain_once(), timeout=HANG_GUARD_S) == 1  # the reply was sent
    finally:
        await queue.stop()
    warned = [record for record in caplog.records if record.getMessage().startswith("AD-1436: could not read thread")]
    assert len(warned) == (1 if call == "unreadable" else 0)  # premise: it was the replay's read that failed, and no other
    replayed = vessel.delivered[-1].params
    assert [replayed.get("live_call") is True, replayed.get(_KEY) is True] == [call == "running"] * 2
    assert (_KEY in replayed) is (call != "unreadable")  # False says that the call ended, which nobody knows here
    assert _shown(model.requests) == ["full", "line" if call == "ended" else "full"]


async def test_an_uploaded_image_does_not_bring_back_the_scene_of_an_ended_call() -> None:
    from probos.cognitive.live_call import mark_live_call

    scene, latest = _render_scene(_CAN, 0.06)
    observation = _dm_obs(
        captain_msg="Try it now.", scene=scene, novelty=latest.novelty_score, summary=latest.description, has_image=True,
    )
    params = observation["params"]
    params["vision_messages"] = image = [{"role": "user", "content": [{"type": "image", "ref": "sha-upload"}]}]
    params["live_call"] = params[_KEY] = True
    mark_live_call(params, SimpleNamespace(metadata={}))  # what the replay does once the call has ended
    prompt = await _make_on_agent()._build_user_message(observation)
    assert [mark for mark in (_BLOCK, _LINE) if mark in prompt] == [_LINE]
    assert params["has_image_attachment"] is True and params["vision_messages"] is image


@pytest.mark.parametrize(("call", "wanted"), [(True, _BLOCK), (False, _LINE)], ids=["call", "text"])
async def test_the_agent_heeds_the_key_only_in_a_live_call(call: bool, wanted: str) -> None:
    scene, latest = _render_scene(_CAN, 0.06)
    observation = _dm_obs(
        captain_msg="Try it now.", scene=scene, novelty=latest.novelty_score, summary=latest.description,
    )
    observation["params"][_KEY] = True
    if call:
        observation["params"]["live_call"] = True
    prompt = await _make_on_agent()._build_user_message(observation)
    assert [mark for mark in (_BLOCK, _LINE) if mark in prompt] == [wanted]


def test_a_call_keeps_its_start_until_it_ends(tmp_path: Path) -> None:
    store = ChatThreadStore(tmp_path / "threads.db", clock=_Clock())
    room = store.create_thread(title="call", participants=["a1"]).id

    def _press(active: bool) -> Any:
        thread = store.set_meeting_active(room, active)
        assert thread is not None
        return thread

    assert _press(True).metadata["meeting_started_after"] == 0  # nothing was said yet
    store.append_message(room, author_id="captain", role="captain", body="Good evening.")
    assert _press(True).metadata["meeting_started_after"] == 0  # a Start from another tab
    ended = _press(False)
    assert ended.metadata == {}
    again = _press(True)
    assert again.metadata["meeting_started_after"] > 0

    from probos.cognitive.live_call import live_call_started_after

    assert live_call_started_after(again) == again.metadata["meeting_started_after"]
    assert live_call_started_after(ended) is None
    assert live_call_started_after(SimpleNamespace(metadata={"meeting_active": True})) is None  # running since before the upgrade
    for value in (True, 1.0, "1", None):
        strange = SimpleNamespace(metadata={"meeting_active": True, "meeting_started_after": value})
        assert live_call_started_after(strange) is None


async def test_a_thread_deleted_during_the_call_changes_nothing(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # SQLite gives the row numbers of deleted newest rows out again, so a call's start is counted in its own thread.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    other = vessel.threads.create_thread(title="Other", participants=[vessel.ids["security_officer"]]).id
    for count in range(9):
        vessel.threads.append_message(other, author_id="captain", role="captain", body=f"Entry {count}.")
    vessel.threads.set_meeting_active(vessel.thread_id, False)
    vessel.threads.set_meeting_active(vessel.thread_id, True)
    assert vessel.threads.delete_thread(other) is True
    assert await _turns(vessel, "Can you see this?", "Try it now.") == ["full", "full"]


# --- the budget ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("shape", "path", "call"),
    [
        ("line", "agentic", True), ("line", "single_pass", True), ("block", "agentic", True), ("block", "single_pass", True),
        ("line", "agentic", False),
    ],
    ids=["line-agentic", "line-single_pass", "block-agentic", "block-single_pass", "line-text_chat"],
)
async def test_a_tight_budget_keeps_the_scene_and_the_captains_words_in_a_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, shape: str, path: str, call: bool,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch, call=call)
    opening = "Can you see this? " if shape == "block" else ""
    said = (opening + "The engineering status is unchanged. " * 200)[: 4 * 990 - len("Captain says: ")]
    assert estimate_tokens(f"Captain says: {said}") == 990  # premise: no room for the scene beside it
    model, _agent = await _on_a_budget(vessel, path)
    await vessel.chat(model, said)
    [request] = model.requests
    assert said in _sent(request)
    assert _shown([request]) == [{"line": "line", "block": "full"}[shape] if call else "none"]


@pytest.mark.parametrize("path", ["agentic", "single_pass"])
@pytest.mark.parametrize("size", ["fits", "too_long"])
async def test_a_project_description_competes_as_before_beside_the_scene(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, size: str, path: str,
) -> None:
    # The route puts the project's description before the Captain's words, in one text. The scene takes no room from it, and
    # gives it none: a description past the budget stays out of the prompt in a call too.
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    said = "How is engineering?"
    around = f"Captain says: --- Project: Refit ---\n\n--- End Project Context ---\n\n{said}"
    cost = 990 if size == "fits" else 1900
    about = ("The refit of the forward array goes on. " * 250)[: 4 * cost - len(around)].strip()
    assert estimate_tokens(around + about) == cost  # premise
    projects = vessel.runtime.project_store = ProjectStore(tmp_path / "threads.db")
    vessel.threads.update_thread(vessel.thread_id, project_id=projects.create_project(name="Refit", description=about).id)
    model, _agent = await _on_a_budget(vessel, path)
    turn = SimpleNamespace(message=said, history=[], attachment_ids=[], thread_id=vessel.thread_id, system_trigger=False)
    await agent_chat(vessel.agent_id, turn, vessel.runtime)
    [request] = model.requests
    assert vessel.delivered[-1].params.get("live_call") is True and about in vessel.delivered[-1].params["text"]  # premise
    assert _shown([request]) == ["line"]
    if size == "fits":
        assert about in _sent(request) and said in _sent(request)
    else:
        assert about not in _sent(request)


@pytest.mark.parametrize(("speaker", "captain_turn"), [("Captain", True), ("", False)], ids=["captains_turn", "cascade"])
async def test_a_group_round_in_a_call_keeps_its_budget(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch, speaker: str, captain_turn: bool,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, _agent = await _on_a_budget(vessel, "single_pass")
    room = vessel.threads.create_thread(title="Briefing", participants=[vessel.agent_id, vessel.ids["security_officer"]])
    vessel.threads.set_meeting_active(room.id, True)
    body = ("The engineering status is unchanged. " * 180).strip()
    assert estimate_tokens(body) > 1000  # premise: more than the whole budget
    await _fan_one_round(
        vessel.runtime, vessel.threads, room.id, trigger_body=body, trigger_speaker=speaker, candidate_ids=[vessel.agent_id],
        exclude_ids=set(), vision_messages=None, sanity_gate=None, t_start=time.monotonic(), addressed_callsigns={"ezri"},
        captain_turn=captain_turn,
    )
    params = vessel.delivered[-1].params
    assert params["is_group_chat"] is True and params.get("live_call") is True and body in params["text"]  # premise
    [request] = model.requests
    assert body not in _sent(request)


async def test_an_alert_does_not_cut_the_scene_in_a_call(
    tmp_path: Path, workers: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    vessel, _clock = await _vessel(tmp_path, workers, monkeypatch)
    model, agent = await _on_a_budget(vessel, "agentic", arousal_enabled=True)
    agent.on_exogenous_event("alert", text="Shields are down on deck four.")  # red: ambient context goes, the budget is halved
    await vessel.chat(model, "How goes the day?")
    [request] = model.requests
    assert "Shields are down on deck four." in _sent(request)  # premise: the alert reached this turn
    assert _shown([request]) == ["line"]


# --- what counts as a question ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        _ASK,
        "Tell me what you see in my hand again and read the description.",
        "I'm holding a can, describe it.",
        "I\u2019m holding something.",
        "Can you see this?",
        "Look at this.",
        "Describe this for me.",
        "Wait, I will hold it up.",
        "What is on my screen?",
        "Is the camera on?",
    ],
    ids=[f"ask_{number}" for number in range(1, 11)],
)
def test_what_asks_about_what_the_captain_shows(text: str) -> None:
    from probos.cognitive.salience import visual_ask, visual_reference_score

    assert visual_ask(text) is True
    assert visual_reference_score(text) == 1.0


@pytest.mark.parametrize(
    "text",
    [
        "I see what you mean.",
        "Let me look into it.",
        "The numbers look good.",
        "See you tomorrow.",
        "How is the hull holding up?",
        "Describe the warp core status.",
        "Show me the report.",
        "The crew is in good hands.",
        "Try it now.",
        "",
    ],
    ids=[f"other_{number}" for number in range(1, 11)],
)
def test_what_does_not(text: str) -> None:
    from probos.cognitive.salience import visual_ask

    assert visual_ask(text) is False
