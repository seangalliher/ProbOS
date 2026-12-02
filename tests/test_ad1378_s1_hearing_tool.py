"""AD-1378 S1 (#1935), H5a and H5b: the hearing tool ``listen_to_sound`` (contract section 8), its conversation-scope move, the
music host's ``playing`` property, and (H5b) the executor's offer of the tool with the note that tells her the state, and the
startup wiring and shutdown of hearing.

The listener is either a few lines of stand-in (``_Scripted``: it answers what a test scripts and calls the two callbacks as
the real one does) or the real ``HearingListener`` over ``tests/fixtures/fake_hearing_worker.py``. Nothing here opens a
device, plays a sound or starts the real worker. The pinned strings are typed out in this file, copied from section 8, so a
change to one of them in the tool is a change here as well.
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import inspect
import json
import logging
import math
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import MusicHostClient
from probos.audio.expressive.phrase import Phrase, validate_phrase
from probos.audio.hearing import listener as listener_module
from probos.audio.hearing.control import HearingControl
from probos.audio.hearing.features import FrameTrack, HeardNote, HeardPhrase
from probos.audio.hearing.listener import LISTEN_STATUSES, HearingListener, ListenOutcome
from probos.audio.hearing.protocol import CapturedEvent, ListenReply, ListeningEvent, ReplyAnalysis, ReplyWindow
from probos.cognitive import agentic_dispatch
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import (
    _BLOCK_ONLY_TOOL_IDS,
    CONFINEMENT_REFUSED,
    ToolCallConfinement,
    WorkItemAgenticExecutor,
    _announce_shared_session,
    _append_offer_note,
)
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.swe_harness.agentic_loop import PARALLEL_SAFE_TOOL_IDS
from probos.cognitive.swe_harness.tool_call import capture_tool_result, tool_registration_to_llm_definition
from probos.cognitive.tool_manifest import definition_bytes
from probos.config import SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore
from probos.events import EventType
from probos.execution.command_escalation import DISPATCHED_WORK_ITEM_RUN
from probos.execution.turn_provenance import captain_conversation
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.threads import ChatThreadStore
from probos.tools import hearing_tool as tool_module
from probos.tools.effect_tiers import ELEVATED_TOOL_IDS, ROUTINE_TOOL_IDS, TIER_CRITICAL, tool_tier
from probos.tools.hearing_tool import (
    DESCRIPTION,
    HEARING_MUTED_NOTE,
    HEARING_ON_NOTE,
    HEARING_TOOL_ID,
    HEARING_WITHHELD_CONTEXT_KEYS,
    MESSAGES,
    ListenToSoundTool,
    hearing_state_note,
)
from probos.tools.protocol import ToolType
from probos.tools.registry import ToolRegistry
from tests.test_ad1378_s0_synth_tool import Ontology, crew

REPO = Path(__file__).resolve().parents[1]
FAKE = REPO / "tests" / "fixtures" / "fake_hearing_worker.py"
FAKE_MUSIC = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
TRACKS = json.loads((REPO / "tests" / "fixtures" / "ad1378_hearing_tracks.json").read_text(encoding="utf-8"))
PYTHON = getattr(sys, "_base_executable", sys.executable)
HANG_GUARD_S = 30.0  # a call that never finishes fails here, long before the 180 s test timeout
EZRI = "counselor-0"
WORF = "security-0"

PINNED_DESCRIPTION = (
    "Listen to the instrument input the Captain set up, for one phrase. You do not receive sound. You receive numbers "
    "measured from it: each note's pitch (the nearest note name and how many cents sharp or flat, against A4 = 440 Hz), "
    "when it starts and how long it lasts, and its level at the input. You do not receive tone, bow noise, vibrato detail, "
    "chords, or anything from his speech microphone, so say that you measured the pitch and timing, not that you heard the "
    "tone. The input is read only while this tool runs. The Captain can mute hearing; while it is muted this tool reads "
    "nothing and says so. Every result states whether hearing is on or muted. Listening ends when the phrase ends, or after "
    "max_seconds. If the result says nothing was heard, that hearing is muted, or that you could not listen, tell the "
    "Captain plainly."
)
PINNED_ON_NOTE = (
    " Hearing is on: the Captain has not muted it. When you call this tool, his instrument input is read for one phrase; "
    "it is read at no other time."
)
PINNED_MUTED_NOTE = (
    " Hearing is muted: the Captain muted it, and it stays muted until he unmutes it. While it is muted, calling this tool "
    "reads nothing and tells you so."
)
PINNED_BAD_PARAMETERS_ON = " Hearing is on. Nothing was listened to."  # appended to the shared helper's refusal (section 8, step 1)
PINNED_BAD_PARAMETERS_MUTED = " Hearing is muted. Nothing was listened to."
PINNED_BANDWIDTH = (
    "Measured numbers only: pitch to about 2 cents on a steady note, onsets to about 25 ms on a struck or re-bowed note and "
    "up to about 60 ms on a bowed one, level at the input in dBFS. No tone, bow noise, vibrato detail, chords or speech."
)
PINNED_MESSAGES = {
    "muted": "The Captain has muted hearing for you, so the instrument input was not read. It stays muted until he unmutes it in the HXI.",
    "muted_while_listening": "The Captain muted hearing while you were listening. What was captured was discarded, and nothing was measured.",
    "busy": "Your instrument is playing or another listen is running, so nothing was listened to.",
    "host_unavailable": (
        "The hearing worker is not installed or did not start, so nothing was listened to. "
        "The Captain can run scripts/hearing_smoke.py --devices to check it."
    ),
    "device_unavailable": "Hearing is on, but the instrument input was not found, so nothing was measured.",
    "device_busy": "Hearing is on, but another program is holding the instrument input, so nothing was measured.",
    "device_lost": (
        "Hearing is on, but the instrument input stopped during the listen. What was captured was discarded, "
        "and nothing was measured."
    ),
    "shutdown": "The vessel is shutting down, so the listen was stopped and nothing was measured.",
    "analysis_failed": "Hearing is on, but the hearing worker failed during the listen, so nothing was measured.",
    "timeout": "Hearing is on, but the listen took longer than its limit and was stopped, so nothing was measured.",
    "no_sound": "Nothing sounded on the input above its gate during the window.",
}
# Section 8 steps 2 and 3 name these two reasons but pin no sentence for them: the Builder's wording, pinned here.
BUILDER_MESSAGES = {
    "not_enabled": "Hearing is not enabled for you, so nothing was listened to.",
    "not_in_conversation": "Hearing works only in a conversation with the Captain, so nothing was listened to.",
}
FAULTS = ("shutdown", "timeout", "host_unavailable", "device_unavailable", "device_busy", "device_lost", "analysis_failed")
NOT_LISTENED_KEYS = {"status", "reason", "message", "hearing", "input_read"}
LISTENING = ListeningEvent("fake input", 1, 2, 44100, False, "device", 1_700_000_000_000_000_000)
CAPTURED = CapturedEvent(3.4, "phrase_end")


def _frames(runs: list[list[Any]], hop_s: float = 0.01) -> FrameTrack:
    f0: list[Any] = []
    voiced: list[float] = []
    level: list[float] = []
    for count, hz, probability, rms in runs:
        f0 += [hz] * count
        voiced += [probability] * count
        level += [rms] * count
    return FrameTrack(hop_s, tuple(f0), tuple(voiced), tuple(level))


def _reply(runs: list[list[Any]] | None = None, *, gate: float = -50.0, onsets: tuple[float, ...] = (0.2,)) -> ListenReply:
    """A reply whose frames are the hand-made open-A track unless ``runs`` says otherwise (hop 441 / 44100 = 0.01 s)."""
    return ListenReply(
        engine="librosa",
        engine_version="1.0.1",
        analysis=ReplyAnalysis("pyin+yin", 4096, 441, 44100, 175.0, 1760.0, 1.0),
        window=ReplyWindow(3.4, "phrase_end", 0.2, -71.3, -9.8, False, 0, gate),
        frames=_frames(TRACKS["tracks"]["open_a"]["runs"] if runs is None else runs),
        onsets_s=onsets,
    )


OK_OPEN_A = ListenOutcome("ok", reply=_reply(), ended_by="phrase_end")


class _Events:
    def __init__(self) -> None:
        self.rows: list[tuple[EventType, dict[str, Any]]] = []

    def __call__(self, event: EventType, data: dict[str, Any]) -> None:
        self.rows.append((event, data))

    def listening(self) -> list[dict[str, Any]]:
        return [data for event, data in self.rows if event is EventType.HEARING_LISTENING_CHANGED]


class _Scripted:
    """A listener that answers what a test scripts and calls its callbacks as the real one does: ``listening``, then
    ``captured``. ``hold`` keeps the listen open after ``captured`` until the test sets it; ``during`` runs there."""

    def __init__(self, outcome: ListenOutcome | BaseException = OK_OPEN_A, *, reported: bool = True, captured: bool = True) -> None:
        self.outcome = outcome
        self.reported = reported
        self.captured = captured
        self.calls: list[dict[str, Any]] = []
        self.killed: list[str] = []
        self.listening = False
        self.hold: asyncio.Event | None = None
        self.during: Callable[[], None] | None = None
        self.inside = asyncio.Event()

    def kill(self, reason: str) -> None:
        self.killed.append(reason)

    async def listen(
        self, *, max_s: float, until: str, on_listening: Callable[[Any], None], on_captured: Callable[[Any], None]
    ) -> ListenOutcome:
        self.calls.append({"max_s": max_s, "until": until})
        self.listening = True
        try:
            if self.reported:
                on_listening(LISTENING)
            if self.captured:
                on_captured(CAPTURED)
            if self.during is not None:
                self.during()
            self.inside.set()
            if self.hold is not None:
                await self.hold.wait()
            if isinstance(self.outcome, BaseException):
                raise self.outcome
            return self.outcome
        finally:
            self.listening = False


class _Registry:
    def __init__(self, types: dict[str, str]) -> None:
        self.types = types

    def get(self, agent_id: str) -> Any:
        agent_type = self.types.get(agent_id)
        return None if agent_type is None else SimpleNamespace(agent_type=agent_type)


class _Runtime(SimpleNamespace):
    """The runtime the tool reads: every attribute name asked for is noted, found or not."""

    def __getattribute__(self, name: str) -> Any:
        if not name.startswith("_"):
            object.__getattribute__(self, "__dict__").setdefault("_reads", set()).add(name)
        return super().__getattribute__(name)


class Rig:
    """Ezri, a counselor on the allowlist, in her one-to-one thread, with her mute in a real profile store."""

    def __init__(self, tmp_path: Path, listener: Any, *, music_host: Any = None, enabled: bool = True) -> None:
        self.agent_id = EZRI
        self.threads = ChatThreadStore(tmp_path / "threads.db")
        self.thread_id = self.threads.get_or_create_default_for_agent(EZRI, "Ezri").id
        self.profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
        self.profiles.get_or_create(EZRI, agent_type="counselor", callsign="Ezri")
        self.events = _Events()
        self.control = HearingControl(self.events, profiles=self.profiles)
        self.listener = listener
        config = SystemConfig()
        config.hearing.enabled = enabled
        config.hearing.crew_allowlist = ["counselor"]
        self.runtime = _Runtime(
            config=config,
            registry=_Registry({EZRI: "counselor", WORF: "security_officer"}),
            chat_thread_store=self.threads,
            hearing_control=self.control,
            hearing_listener=listener,
        )
        if music_host is not None:
            self.runtime.music_host = music_host
        self.tool = ListenToSoundTool(runtime=self.runtime)

    def context(self, **over: Any) -> dict[str, Any]:
        return {"agent_id": self.agent_id, "thread_id": self.thread_id, **over}

    async def invoke(
        self, params: dict[str, Any] | None = None, context: dict[str, Any] | None = None, *, captain: bool = True
    ) -> Any:
        ctx = self.context() if context is None else context
        with captain_conversation(ctx.get("agent_id") if captain else None):  # the marker a Captain turn's route sets
            return await asyncio.wait_for(self.tool.invoke(dict(params or {}), ctx), HANG_GUARD_S)

    def add_worf(self) -> dict[str, Any]:
        """A second crew member, not on the allowlist, who would pass every other gate: a profile, a thread of his own."""
        self.profiles.get_or_create(WORF, agent_type="security_officer", callsign="Worf")
        return {"agent_id": WORF, "thread_id": self.threads.get_or_create_default_for_agent(WORF, "Worf").id}


@pytest.fixture
def made_listeners() -> Any:
    made: list[HearingListener] = []
    yield made
    for listener in made:
        listener.close()


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Every process the real listener starts."""
    real = subprocess.Popen
    made: list[Any] = []

    def recording(*args: Any, **kwargs: Any) -> Any:
        made.append(args[0])
        return real(*args, **kwargs)

    monkeypatch.setattr(listener_module.subprocess, "Popen", recording)
    return made


def _fake_listener(made: list[HearingListener], tmp_path: Path, *options: str) -> HearingListener:
    """The real listener over the stand-in worker, started through a one-line launcher that hands it its options."""
    script = tmp_path / "worker.py"
    script.write_text(
        f"import runpy, sys\nsys.argv[1:1] = {list(options)!r}\nrunpy.run_path({str(FAKE)!r}, run_name='__main__')\n", encoding="utf-8"
    )
    listener = HearingListener(python_path=PYTHON, profile_path=str(tmp_path / "hearing.json"), worker_script=str(script))
    made.append(listener)
    return listener


def _dir(tmp_path: Path, name: str) -> Path:
    path = tmp_path / name
    path.mkdir()
    return path


def _not_listened(reason: str, *, hearing: str = "on", input_read: bool = False, message: str | None = None) -> dict[str, Any]:
    text = message or PINNED_MESSAGES.get(reason) or BUILDER_MESSAGES[reason]
    return {"status": "not_listened", "reason": reason, "message": text, "hearing": hearing, "input_read": input_read}


# --------------------------------------------------------------------------- #
# What the agent is shown
# --------------------------------------------------------------------------- #
def test_description_notes_and_messages_pinned() -> None:
    assert DESCRIPTION == PINNED_DESCRIPTION
    assert HEARING_ON_NOTE == PINNED_ON_NOTE and HEARING_MUTED_NOTE == PINNED_MUTED_NOTE
    assert tool_module.BANDWIDTH == PINNED_BANDWIDTH
    assert tool_module.BAD_PARAMETERS_ON_NOTE == PINNED_BAD_PARAMETERS_ON
    assert tool_module.BAD_PARAMETERS_MUTED_NOTE == PINNED_BAD_PARAMETERS_MUTED
    assert dict(MESSAGES) == {**PINNED_MESSAGES, **BUILDER_MESSAGES}
    assert hearing_state_note(False) == PINNED_ON_NOTE and hearing_state_note(True) == PINNED_MUTED_NOTE
    for not_a_bool in (None, 0, "off", 1):  # a state that is not exactly False reads as muted: the privacy-safe side
        assert hearing_state_note(not_a_bool) == PINNED_MUTED_NOTE  # type: ignore[arg-type]
    tool = ListenToSoundTool(runtime=SimpleNamespace())
    assert (tool.tool_id, tool.name, tool.tool_type, tool.description) == (
        "listen_to_sound", "Listen to sound", ToolType.UTILITY_AGENT, PINNED_DESCRIPTION,
    )
    assert HEARING_TOOL_ID == "listen_to_sound"
    assert HEARING_WITHHELD_CONTEXT_KEYS == {"_delegation_depth", "_crew_session_id", "_crew_work_item_id", "_dispatched_work_item_id"}
    assert tool_tier(HEARING_TOOL_ID, reads_confined=True) == tool_tier(HEARING_TOOL_ID, reads_confined=False) == TIER_CRITICAL  # serial


def test_notes_and_messages_do_not_read_as_a_capability_gap() -> None:
    assert _CAPABILITY_GAP_RE.search("I cannot hear it, and that is not available to me")  # premise: the regex bites
    texts = [DESCRIPTION, HEARING_ON_NOTE, HEARING_MUTED_NOTE, tool_module.BANDWIDTH, *MESSAGES.values()]
    texts += [DESCRIPTION + HEARING_ON_NOTE, DESCRIPTION + HEARING_MUTED_NOTE, PINNED_BAD_PARAMETERS_ON, PINNED_BAD_PARAMETERS_MUTED]
    for text in texts:
        match = _CAPABILITY_GAP_RE.search(text)
        assert match is None, f"tripped on {match.group(0)!r} in: {text}"


async def test_schema_offers_two_parameters_and_the_configured_ceiling(tmp_path: Path) -> None:
    rig = Rig(tmp_path, _Scripted())
    schema = rig.tool.input_schema
    assert set(schema["properties"]) == {"max_seconds", "until"}  # no device, channel, range, gate or mute
    assert schema["properties"]["max_seconds"]["maximum"] == rig.runtime.config.hearing.max_listen_seconds == 30.0
    assert (schema["properties"]["max_seconds"]["minimum"], schema["properties"]["max_seconds"]["default"]) == (1, 15)
    assert schema["properties"]["until"]["enum"] == ["phrase_end", "window_end"]
    rig.runtime.config.hearing.max_listen_seconds = 10.0
    assert rig.tool.input_schema["properties"]["max_seconds"]["maximum"] == 10.0
    assert rig.tool.input_schema["properties"]["max_seconds"]["default"] == 10  # never a default above the ceiling


async def test_undeclared_parameters_are_refused_before_anything_else(tmp_path: Path) -> None:
    listener = _Scripted()
    rig = Rig(tmp_path, listener)
    for extra in ("device", "channel", "gate", "muted"):
        result = await rig.invoke({extra: 1})
        text = f"listen_to_sound: unknown parameter(s) {extra}. Accepted: max_seconds, until.{PINNED_BAD_PARAMETERS_ON}"
        assert result.output == _not_listened("bad_parameters", message=text) and result.error == f"bad_parameters: {text}"
    assert listener.calls == [] and rig.events.rows == []


async def test_the_agent_is_shown_the_state_with_an_undeclared_parameter_refusal(
    tmp_path: Path, made_listeners: list[HearingListener], spawned: list[Any]
) -> None:
    record = tmp_path / "request.json"
    rig = Rig(tmp_path, _fake_listener(made_listeners, tmp_path, "--record", str(record)))
    registry = ToolRegistry()
    registry.register(rig.tool)
    worf = rig.add_worf()

    async def seen(context: dict[str, Any]) -> tuple[Any, str]:
        with captain_conversation(context["agent_id"]):  # the Captain's turn, through the registry the loop calls
            result = await registry.check_and_invoke(context["agent_id"], HEARING_TOOL_ID, {"channel": 1}, context=dict(context))
        captured = capture_tool_result("call", result, 1.0, max_chars=6000).legacy_result()
        assert captured.is_error is True
        return result, captured.output

    helper = "listen_to_sound: unknown parameter(s) channel. Accepted: max_seconds, until."
    result, shown = await seen(rig.context())
    assert shown == f"bad_parameters: {helper}{PINNED_BAD_PARAMETERS_ON}"
    assert result.output["hearing"] == "on" and result.output["input_read"] is False
    rig.control.set_muted(EZRI, True)
    result, shown = await seen(rig.context())
    assert shown == f"bad_parameters: {helper}{PINNED_BAD_PARAMETERS_MUTED}"
    assert result.output["hearing"] == "muted" and result.output["input_read"] is False
    result, shown = await seen(worf)  # not on the allowlist: hearing is not on for him, whatever his profile says
    assert shown == f"bad_parameters: {helper}{PINNED_BAD_PARAMETERS_MUTED}" and result.output["hearing"] == "muted"
    assert not record.exists() and spawned == [] and rig.events.listening() == []  # nothing was read, no process, no indicator


# --------------------------------------------------------------------------- #
# The gates, in section 8's order
# --------------------------------------------------------------------------- #
async def test_invoke_rechecks_allowlist(tmp_path: Path) -> None:
    listener = _Scripted()
    rig = Rig(tmp_path, listener)
    expected = _not_listened("not_enabled", hearing="muted")  # hearing is on for no one in these cases
    cases: dict[str, dict[str, Any]] = {
        "not on the allowlist": rig.add_worf(),
        "no agent": rig.context(agent_id=""),
        "unregistered": rig.context(agent_id="nobody-9"),
    }
    for label, context in cases.items():
        result = await rig.invoke(context=context)
        assert result.output == expected and result.error is None, label
    rig.runtime.config.hearing.enabled = False  # the registry keeps a tool registered for an agent the run no longer offers it to
    assert (await rig.invoke()).output == expected
    rig.runtime.config.hearing.enabled = True
    rig.runtime.config.hearing.crew_allowlist = []
    assert (await rig.invoke()).output == expected
    rig.runtime.config.hearing.crew_allowlist = ["counselor"]
    for name in ("hearing_control", "hearing_listener"):  # startup has not wired the hearing half
        wired = getattr(rig.runtime, name)
        setattr(rig.runtime, name, None)
        assert (await rig.invoke()).output == expected, name
        setattr(rig.runtime, name, wired)
    assert listener.calls == [] and rig.events.rows == []
    assert (await rig.invoke()).output["status"] == "heard"  # premise: every gate but the one tested was open


async def test_refuses_outside_a_chat_thread(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    listener = _Scripted()
    rig = Rig(tmp_path, listener)
    other = rig.threads.create_thread(title="Worf", participants=[WORF]).id
    cases = {
        "no thread": rig.context(thread_id=""),
        "no thread key": {"agent_id": EZRI},
        "not a string": rig.context(thread_id=7),
        "unknown thread": rig.context(thread_id="no-such-thread"),
        "another agent's thread": rig.context(thread_id=other),
    }
    for label, context in cases.items():
        result = await rig.invoke(context=context)
        assert result.output == _not_listened("not_in_conversation") and result.error is None, label
    rig.runtime.chat_thread_store = None

    class _Unreadable:
        def get_thread(self, _thread_id: str) -> Any:
            raise OSError("database is locked")

    assert (await rig.invoke()).output["reason"] == "not_in_conversation"
    rig.runtime.chat_thread_store = _Unreadable()
    with caplog.at_level(logging.WARNING):
        assert (await rig.invoke()).output["reason"] == "not_in_conversation"
    assert any("could not be read" in record.getMessage() for record in caplog.records)
    assert listener.calls == [] and rig.events.rows == []  # not even a ticket: a scheduled run listens to nothing
    rig.runtime.chat_thread_store = rig.threads
    assert (await rig.invoke()).output["status"] == "heard"  # the one-to-one thread names her


@pytest.mark.parametrize("key", sorted(HEARING_WITHHELD_CONTEXT_KEYS))
async def test_refuses_a_granted_call_from_a_child_or_work_item_run(tmp_path: Path, key: str) -> None:
    listener = _Scripted()
    rig = Rig(tmp_path, listener)
    result = await rig.invoke(context=rig.context(**{key: "x"}))  # a crew child's context carries one of these keys
    assert result.output == _not_listened("not_in_conversation") and result.error is None
    token = DISPATCHED_WORK_ITEM_RUN.set(True)
    try:
        run = await rig.invoke()
    finally:
        DISPATCHED_WORK_ITEM_RUN.reset(token)
    assert run.output == _not_listened("not_in_conversation")
    assert (await rig.invoke(captain=False)).output == _not_listened("not_in_conversation")  # no Captain turn is running her
    with captain_conversation("counselor-1"):  # a Captain turn that is not hers
        assert (await rig.tool.invoke({}, rig.context())).output == _not_listened("not_in_conversation")
    assert listener.calls == [] and rig.events.rows == []
    assert (await rig.invoke()).output["status"] == "heard"  # the same call in her own conversation listens


@pytest.mark.process_timing(
    reason="AD-1378 S1: the real listener's stand-in worker must start and answer, or be proven never started, inside the 30 s HANG_GUARD_S"
)
async def test_refuses_while_muted_and_reads_nothing(tmp_path: Path, made_listeners: list[HearingListener], spawned: list[Any]) -> None:
    record = tmp_path / "request.json"
    listener = _fake_listener(made_listeners, tmp_path, "--record", str(record))
    rig = Rig(tmp_path, listener)
    assert rig.control.set_muted(EZRI, True).changed
    result = await rig.invoke()
    assert result.output == _not_listened("muted", hearing="muted") and result.error is None
    assert not record.exists() and spawned == []  # the double never saw a request: no process was started
    assert not listener.listening and rig.events.listening() == []
    rig.control.set_muted(EZRI, False)
    heard = await rig.invoke()  # premise: unmuted, the same call starts the double, which writes its record
    assert heard.output["status"] == "heard" and record.exists() and len(spawned) == 1


@pytest.mark.parametrize("busy_because", ["instrument", "listen_elsewhere", "ticket_held", "listener_says_busy"])
async def test_refuses_busy_while_the_instrument_plays(tmp_path: Path, busy_because: str) -> None:
    host = SimpleNamespace(playing=busy_because == "instrument")
    listener = _Scripted(ListenOutcome("busy"), reported=False, captured=False) if busy_because == "listener_says_busy" else _Scripted()
    rig = Rig(tmp_path, listener, music_host=host)
    if busy_because == "listen_elsewhere":
        listener.listening = True
    if busy_because == "ticket_held":
        assert not isinstance(rig.control.begin_listen(EZRI, killer=lambda _reason: None), str)
    result = await rig.invoke()
    assert result.output == _not_listened("busy") and result.error is None
    if busy_because != "listener_says_busy":
        assert listener.calls == []  # refused before the listener was asked
    if busy_because == "instrument":
        host.playing = False
        assert (await rig.invoke()).output["status"] == "heard"  # premise: the instrument was the only thing in the way
        host.playing = True
        rig.control.set_muted(EZRI, True)
        assert (await rig.invoke()).output == _not_listened("muted", hearing="muted")  # step 4 answers before step 5


async def test_listens_when_music_is_off(tmp_path: Path) -> None:
    rig = Rig(tmp_path, _Scripted())  # no ``music_host`` on the runtime at all: music is not enabled
    assert not hasattr(rig.runtime, "music_host")
    assert (await rig.invoke()).output["status"] == "heard"
    rig.runtime.music_host = None
    assert (await rig.invoke()).output["status"] == "heard"


# --------------------------------------------------------------------------- #
# Statuses and results
# --------------------------------------------------------------------------- #
# (what the listener answers, whether the worker's `listening` line arrived, tool reason, the fault code ToolResult.error leads with, or None)
TABLE = [
    ("muted", True, "muted_while_listening", None),
    ("shutdown", True, "shutdown", "shutdown"),
    ("shutdown", False, "shutdown", "shutdown"),
    ("timeout", True, "timeout", "timeout"),
    ("timeout", False, "timeout", "timeout"),
    ("host_unavailable", False, "host_unavailable", "host_unavailable"),
    ("device_unavailable", False, "device_unavailable", "device_unavailable"),
    ("device_busy", False, "device_busy", "device_busy"),
    ("device_lost", True, "device_lost", "device_lost"),
    ("analysis_failed", True, "analysis_failed", "analysis_failed"),
    ("analysis_failed", False, "analysis_failed", "analysis_failed"),
    ("failed", True, "analysis_failed", "analysis_failed"),
    ("failed", False, "analysis_failed", "analysis_failed"),
    ("busy", False, "busy", None),
]


def test_every_listen_status_has_a_row_in_the_table() -> None:
    covered = {row[0] for row in TABLE} | {"ok", "cancelled"}
    assert covered == set(LISTEN_STATUSES)


@pytest.mark.parametrize(("status", "reported", "reason", "error"), TABLE, ids=[f"{row[0]}-{'open' if row[1] else 'closed'}" for row in TABLE])
async def test_status_maps_to_result(tmp_path: Path, status: str, reported: bool, reason: str, error: str | None) -> None:
    rig = Rig(tmp_path, _Scripted(ListenOutcome(status, detail="log only"), reported=reported, captured=False))
    result = await rig.invoke()
    expected = _not_listened(reason, input_read=reported)
    assert result.output == expected
    assert result.error == (None if error is None else f"{error}: {expected['message']}")  # the fault code, then the pinned sentence
    assert set(result.output) == NOT_LISTENED_KEYS and "log only" not in json.dumps(result.output)  # the detail is for the log
    assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"  # the ticket was released
    ended = rig.events.listening()  # the indicator: lit by the worker's line, out when the listen ended without `captured`
    assert [row["listening"] for row in ended] == ([True, False] if reported else []) and (not reported or ended[-1]["ended_by"] == "failed")


async def test_the_agent_is_shown_the_fault_reason_and_sentence_or_the_state(tmp_path: Path) -> None:
    def shown(result: Any) -> Any:  # what the agentic loop hands the agent: the error text alone when `error` is set
        captured = capture_tool_result("call", result, 1.0, max_chars=6000).legacy_result()
        assert captured.is_error is (result.error is not None)
        return captured.output

    for index, reason in enumerate(FAULTS):
        status, reported = next((row[0], row[1]) for row in TABLE if row[2] == reason)
        result = await Rig(_dir(tmp_path, f"fault-{index}"), _Scripted(ListenOutcome(status), reported=reported, captured=False)).invoke()
        assert f"{reason}: " in shown(result) and PINNED_MESSAGES.get(reason, BUILDER_MESSAGES.get(reason)) in shown(result), reason
    muted = Rig(_dir(tmp_path, "muted"), _Scripted())
    muted.control.set_muted(EZRI, True)
    silent = _Scripted(ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]), ended_by="max_seconds"))
    results = {
        "muted": await muted.invoke(),
        "busy": await Rig(_dir(tmp_path, "busy"), _Scripted(ListenOutcome("busy"), reported=False)).invoke(),
        "no_sound": await Rig(_dir(tmp_path, "silent"), silent).invoke(),
        "heard": await Rig(_dir(tmp_path, "heard"), _Scripted()).invoke(),
    }
    for label, result in results.items():
        text = shown(result)
        assert result.error is None and "hearing" in text and "input_read" in text, label


async def test_status_ok_is_heard_or_nothing_heard(tmp_path: Path) -> None:
    heard = await Rig(_dir(tmp_path, "heard"), _Scripted()).invoke()
    assert heard.error is None and heard.output["status"] == "heard"
    silent = ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]), ended_by="max_seconds")
    result = await Rig(_dir(tmp_path, "silent"), _Scripted(silent)).invoke()
    assert result.output == _not_listened("no_sound", input_read=True) | {"status": "nothing_heard"} and result.error is None
    assert set(result.output) == NOT_LISTENED_KEYS


async def test_cancelled_caller_reraises_after_the_ticket_is_released(tmp_path: Path) -> None:
    for name, outcome in (("raised", asyncio.CancelledError()), ("answered", ListenOutcome("cancelled"))):
        rig = Rig(_dir(tmp_path, name), _Scripted(outcome))
        with pytest.raises(asyncio.CancelledError):
            await rig.invoke()
        assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"
        assert [row["listening"] for row in rig.events.listening()] == [True, False]  # the indicator went out too


async def test_cancellation_before_captured_ends_the_indicator_in_the_finally(tmp_path: Path) -> None:
    """`captured` never came, so only the `finally`'s `end_listen` can put the lit indicator out and release the ticket."""
    rig = Rig(tmp_path, _Scripted(asyncio.CancelledError(), captured=False))
    with pytest.raises(asyncio.CancelledError):
        await rig.invoke()
    lit, out = rig.events.listening()
    assert (lit["listening"], out["listening"], out["ended_by"], out["listen_id"]) == (True, False, "failed", lit["listen_id"])
    state = rig.control.state(EZRI)
    assert state.listening is False and state.listen_id is None
    assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"  # the ticket was released, not held


async def test_the_tool_never_raises_except_for_cancellation(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    rig = Rig(tmp_path, _Scripted(RuntimeError("boom")))
    with caplog.at_level(logging.ERROR):
        result = await rig.invoke()
    assert result.output == _not_listened("analysis_failed", input_read=True)
    assert result.error == f"analysis_failed: {PINNED_MESSAGES['analysis_failed']}"
    assert any("failed unexpectedly" in record.getMessage() for record in caplog.records)
    assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"  # released: she is not stuck busy
    rig.runtime.music_host = SimpleNamespace()  # a host with no ``playing`` is a defect in the runtime, not a crash here
    broken = await rig.invoke()
    assert broken.output["status"] == "not_listened" and broken.output["input_read"] is False


async def test_every_result_states_hearing_and_input_read(tmp_path: Path) -> None:
    outcomes: dict[str, ListenOutcome | BaseException] = {"ok": OK_OPEN_A, "boom": RuntimeError("boom")}
    outcomes |= {status: ListenOutcome(status) for status in LISTEN_STATUSES if status not in ("ok", "cancelled")}
    seen: list[dict[str, Any]] = []
    for index, (label, outcome) in enumerate(outcomes.items()):
        for reported in (True, False):
            rig = Rig(_dir(tmp_path, f"{index}-{reported}"), _Scripted(outcome, reported=reported))
            seen.append((await rig.invoke()).output)
            rig.control.set_muted(EZRI, True)  # and again, refused for the mute
            seen.append((await rig.invoke()).output)
    rig = Rig(tmp_path, _Scripted(ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]))))
    seen.append((await rig.invoke()).output)
    refusals = [await rig.invoke(context=rig.context(thread_id="no-such-thread")), await rig.invoke(context=rig.context(agent_id=""))]
    seen += [refusal.output for refusal in refusals]
    assert {output["status"] for output in seen} >= {"heard", "nothing_heard", "not_listened"}
    for output in seen:
        assert output["hearing"] in ("on", "muted") and type(output["input_read"]) is bool, output


# --------------------------------------------------------------------------- #
# The heard result
# --------------------------------------------------------------------------- #
async def test_heard_result_shape_rounding_and_timing_source(tmp_path: Path) -> None:
    rig = Rig(tmp_path, _Scripted())
    result = await rig.invoke()
    output = result.output
    assert result.error is None and list(output) == [
        "status", "hearing", "input_read", "listen_id", "input", "window", "phrases", "measured_with", "bandwidth", "truncated",
    ]
    assert (output["status"], output["hearing"], output["input_read"], output["input"], output["truncated"]) == ("heard", "on", True, "fake input", False)
    assert output["bandwidth"] == PINNED_BANDWIDTH
    assert output["listen_id"] == rig.events.listening()[0]["listen_id"] and len(output["listen_id"]) == 32
    assert output["window"] == {
        "captured_s": 3.4, "ended_by": "phrase_end", "waited_s": 0.2, "noise_floor_dbfs": -71.3, "peak_dbfs": -9.8,
        "clipped": False, "overflows": 0, "gate_dbfs": -50.0, "sample_rate": 44100,
    }
    assert output["measured_with"] == {"engine": "librosa", "engine_version": "1.0.1", "method": "pyin+yin", "a4_hz": 440.0, "hop_s": 0.01}
    (phrase,) = output["phrases"]  # the hand-made open A, +3 cents: derived by hand in the fixture, not by this code
    assert (phrase["start_s"], phrase["end_s"]) == (0.2, 3.2)
    (note,) = phrase["notes"]
    assert note == {
        "note": "A4", "midi": 69, "cents": 3, "pitch_hz": 440.76, "pitch_spread_cents": 0, "start_s": 0.2, "dur_s": 3.0,
        "level_dbfs": -20.0, "onset": "voicing", "timed_by": "onset",  # R37: how the start was timed, beside what started it
    }
    json.dumps(output, allow_nan=False)  # plain JSON all the way down


def _note(index: int) -> HeardNote:
    return HeardNote("A4", 69, 0.0, 440.0, 0.0, float(index), 0.5, -20.0, "voicing", "frame")


def _phrases(*sizes: int) -> tuple[HeardPhrase, ...]:
    out, index = [], 0
    for size in sizes:
        notes = tuple(_note(index + step) for step in range(size))
        out.append(HeardPhrase(notes[0].start_s, notes[-1].start_s + notes[-1].dur_s, notes))
        index += size
    return tuple(out)


@pytest.mark.parametrize(
    ("sizes", "kept_phrases", "kept_notes", "truncated"),
    [
        ((1,), 1, 1, False),
        ((32,) * 8, 8, 256, False),  # exactly at both caps
        ((32,) * 8 + (1,), 8, 256, True),  # a ninth phrase
        ((200, 57), 2, 256, True),  # 257 notes: the last note of the second phrase is left out
        ((300,), 1, 256, True),
        ((1,) * 9, 8, 8, True),
        ((256, 1), 1, 256, True),  # a whole phrase left out for want of room
    ],
)
async def test_result_caps_and_truncated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sizes: tuple[int, ...], kept_phrases: int, kept_notes: int, truncated: bool
) -> None:
    monkeypatch.setattr(tool_module, "segment", lambda *_args, **_kwargs: _phrases(*sizes))
    output = (await Rig(tmp_path, _Scripted()).invoke()).output
    phrases = output["phrases"]
    assert len(phrases) == kept_phrases and sum(len(phrase["notes"]) for phrase in phrases) == kept_notes
    assert output["truncated"] is truncated
    for phrase in phrases:  # a phrase cut short ends where its last kept note does
        last = phrase["notes"][-1]
        assert phrase["end_s"] == round(last["start_s"] + last["dur_s"], 2)


async def test_segment_gets_the_gate_from_the_reply(tmp_path: Path) -> None:
    """R12: the gate the worker applied segments the frames. Frames at -35 dBFS are stable above a -45 gate, not above -30."""
    frames = [[20, None, 0.0, -90.0], [300, 440.0, 0.95, -35.0], [20, None, 0.0, -90.0]]
    quiet = Rig(_dir(tmp_path, "quiet"), _Scripted(ListenOutcome("ok", reply=_reply(frames, gate=-30.0))))
    result = await quiet.invoke()
    assert result.output["status"] == "nothing_heard" and result.output["reason"] == "no_sound"  # not one stable frame under -30
    loud = Rig(_dir(tmp_path, "loud"), _Scripted(ListenOutcome("ok", reply=_reply(frames, gate=-45.0))))
    heard = (await loud.invoke()).output  # premise: the same frames make a note when the gate is -45, which a constant would give
    assert heard["status"] == "heard" and heard["window"]["gate_dbfs"] == -45.0
    assert heard["phrases"][0]["notes"][0]["note"] == "A4" and heard["phrases"][0]["notes"][0]["level_dbfs"] == -35.0


# --------------------------------------------------------------------------- #
# The mute and the ticket (R11)
# --------------------------------------------------------------------------- #
async def test_mute_after_the_reply_before_the_result_discards(tmp_path: Path) -> None:
    """R11: the reply is in, the Captain mutes before the result is built: no number reaches her."""
    listener = _Scripted()
    listener.hold = asyncio.Event()
    rig = Rig(tmp_path, listener)
    call = asyncio.create_task(rig.invoke())
    await asyncio.wait_for(listener.inside.wait(), HANG_GUARD_S)  # `captured` has been reported; the listen yields to the loop
    assert [row["listening"] for row in rig.events.listening()] == [True, False]
    assert rig.control.set_muted(EZRI, True).changed  # the mute lands while the tool waits
    assert listener.killed == ["muted"]  # the tool registered the listener's own kill with the ticket
    listener.hold.set()
    result = await asyncio.wait_for(call, HANG_GUARD_S)
    assert result.output == _not_listened("muted_while_listening", hearing="muted", input_read=True) and result.error is None
    assert "phrases" not in result.output and "window" not in result.output
    rig.control.set_muted(EZRI, False)
    assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"  # the ticket was released, not held


@pytest.mark.parametrize("unmuted_again", [False, True], ids=["muted", "muted-then-unmuted"])
@pytest.mark.parametrize("status", ["ok", "shutdown", "timeout", "device_lost", "analysis_failed", "failed", "busy"])
async def test_mute_during_the_listen_discards_whatever_the_outcome(tmp_path: Path, status: str, unmuted_again: bool) -> None:
    outcome = OK_OPEN_A if status == "ok" else ListenOutcome(status)
    listener = _Scripted(outcome)
    rig = Rig(tmp_path, listener)

    def mute() -> None:
        rig.control.set_muted(EZRI, True)
        if unmuted_again:
            rig.control.set_muted(EZRI, False)  # an unmute never brings the numbers back

    listener.during = mute
    result = await rig.invoke()
    expected_hearing = "on" if unmuted_again else "muted"
    assert result.output == _not_listened("muted_while_listening", hearing=expected_hearing, input_read=True) and result.error is None


class _Scheduling(HearingControl):
    """A control that schedules a mute for the loop's next turn at ``at``, so a yield at that step lets the mute run first."""

    def __init__(self, *args: Any, at: str, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.at, self.scheduled = at, 0

    def _schedule(self) -> None:
        self.scheduled += 1
        asyncio.get_running_loop().call_soon(self.set_muted, EZRI, True)

    def begin_listen(self, agent_id: str, *, killer: Callable[[str], None]) -> Any:
        ticket = super().begin_listen(agent_id, killer=killer)
        if self.at == "begin_listen":
            self._schedule()
        return ticket

    def finish_listen(self, listen_id: str) -> bool:
        latched = super().finish_listen(listen_id)
        if self.at == "finish_listen" and not self.scheduled:
            self._schedule()
        return latched


async def test_the_listener_is_entered_before_a_mute_scheduled_at_the_ticket_can_run(tmp_path: Path) -> None:
    """No await between the ticket and the listener's first step: a mute that lands at the ticket cannot get in first."""
    entered: list[bool] = []

    class _FirstStep(_Scripted):
        async def listen(self, **kwargs: Any) -> ListenOutcome:
            entered.append(control.muted(EZRI))  # the very first synchronous step
            return await super().listen(**kwargs)

    rig = Rig(tmp_path, _FirstStep())
    control = rig.runtime.hearing_control = _Scheduling(rig.events, profiles=rig.profiles, at="begin_listen")
    await rig.invoke()
    assert entered == [False]  # entered unmuted: the scheduled mute had not run
    await asyncio.sleep(0)
    assert control.scheduled == 1 and control.muted(EZRI)  # premise: the mute did run, after, so a yield would have shown it


async def test_the_result_is_built_before_a_mute_scheduled_at_finish_listen_can_run(tmp_path: Path) -> None:
    """No await between ``finish_listen`` and the return: a result that says ``heard`` cannot say ``muted``."""
    rig = Rig(tmp_path, _Scripted())
    control = rig.runtime.hearing_control = _Scheduling(rig.events, profiles=rig.profiles, at="finish_listen")
    result = await rig.invoke()
    assert result.output["status"] == "heard" and result.output["hearing"] == "on" and result.output["phrases"]
    await asyncio.sleep(0)
    assert control.scheduled == 1 and control.muted(EZRI)  # premise: the mute did run, after the result was built


def _forbidden_awaits(source: str) -> tuple[list[int], list[int]]:
    """The lines of every ``await`` in ``ListenToSoundTool._listen`` (1) between ``control.begin_listen`` and the
    ``await listener.listen(...)`` itself, and (2) in the statements after the listener's return, in the same ``try``."""
    (tool_class,) = (n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "ListenToSoundTool")
    (method,) = (n for n in tool_class.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_listen")
    (begin,) = (
        n for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "begin_listen"
    )
    (listen,) = (
        n for n in ast.walk(method)
        if isinstance(n, ast.Await) and isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", None) == "listen"
    )
    (guarded,) = (n for n in method.body if isinstance(n, ast.Try))
    after = guarded.body[next(i for i, s in enumerate(guarded.body) if listen in ast.walk(s)) + 1 :]
    assert (begin.end_lineno, begin.end_col_offset) < (listen.lineno, listen.col_offset) and after  # premise: the order and the region
    awaits = [n for n in ast.walk(method) if isinstance(n, ast.Await) and n is not listen]
    between = [n.lineno for n in awaits if (begin.end_lineno, begin.end_col_offset) <= (n.lineno, n.col_offset) < (listen.lineno, listen.col_offset)]
    return between, [n.lineno for statement in after for n in ast.walk(statement) if isinstance(n, ast.Await)]


def test_no_await_sits_at_either_atomic_boundary_of_the_listen() -> None:
    source = Path(tool_module.__file__).read_text(encoding="utf-8")
    assert _forbidden_awaits(source) == ([], [])
    settle = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "settle")
    assert type(settle) is ast.FunctionDef  # step 7's result is built by a synchronous function
    ticket_line, return_line = "        call.listen_id = ticket.listen_id\n", "            return call.settle(outcome, control.finish_listen(ticket.listen_id))\n"
    assert ticket_line in source and return_line in source  # premise: the mutants below change the source they claim to
    gap_at_ticket = source.replace(ticket_line, ticket_line + "        await asyncio.sleep(0)\n")
    gap_after_finish = source.replace(
        return_line,
        "            muted_during = control.finish_listen(ticket.listen_id)\n            await asyncio.sleep(0)\n"
        "            return call.settle(outcome, muted_during)\n",
    )
    assert [len(found) for found in _forbidden_awaits(gap_at_ticket)] == [1, 0]  # the check bites on each boundary
    assert [len(found) for found in _forbidden_awaits(gap_after_finish)] == [0, 1]


# --------------------------------------------------------------------------- #
# The request, the indicator and what the tool writes
# --------------------------------------------------------------------------- #
@pytest.mark.process_timing(
    reason="AD-1378 S1: the real listener's stand-in worker must start and answer a listen inside the 30 s HANG_GUARD_S"
)
async def test_the_tool_drives_the_ticket_and_the_indicator_through_the_real_listener(
    tmp_path: Path, made_listeners: list[HearingListener]
) -> None:
    record = tmp_path / "request.json"
    rig = Rig(tmp_path, _fake_listener(made_listeners, tmp_path, "--record", str(record)))
    result = await rig.invoke({"max_seconds": 5, "until": "window_end"})
    request = json.loads(record.read_text(encoding="utf-8"))
    assert (request["op"], request["max_s"], request["until"]) == ("listen", 5.0, "window_end")
    on, off = rig.events.listening()
    assert (on["listening"], on["input_label"], on["channel"], on["ended_by"]) == (True, "fake input", 1, None)
    assert (off["listening"], off["listen_id"], off["ended_by"]) == (False, on["listen_id"], "phrase_end")
    assert result.output["status"] == "heard" and result.output["listen_id"] == on["listen_id"]
    (note,) = result.output["phrases"][0]["notes"]  # the double's steady 440 Hz
    assert (note["note"], note["cents"]) == ("A4", 0)
    assert rig.control.begin_listen(EZRI, killer=lambda _reason: None) != "busy"


@pytest.mark.parametrize(
    ("params", "max_s", "until"),
    [
        ({}, 15.0, "phrase_end"),
        ({"max_seconds": 5, "until": "window_end"}, 5.0, "window_end"),
        ({"max_seconds": 500}, 30.0, "phrase_end"),  # the ceiling is the configured one
        ({"max_seconds": 0.2}, 1.0, "phrase_end"),
        ({"max_seconds": 7.5}, 7.5, "phrase_end"),
        ({"max_seconds": "ten", "until": "forever"}, 15.0, "phrase_end"),  # what is not a number or a choice reads as the default
        ({"max_seconds": True}, 15.0, "phrase_end"),
        ({"max_seconds": float("nan")}, 15.0, "phrase_end"),
        ({"max_seconds": float("inf")}, 15.0, "phrase_end"),
    ],
)
async def test_max_seconds_and_until_reach_the_listener_within_the_configured_bounds(
    tmp_path: Path, params: dict[str, Any], max_s: float, until: str
) -> None:
    listener = _Scripted()
    await Rig(tmp_path, listener).invoke(params)
    (call,) = listener.calls
    assert (call["max_s"], call["until"]) == (max_s, until) and not math.isnan(call["max_s"])


async def test_writes_nothing(tmp_path: Path) -> None:
    listener = _Scripted()
    rig = Rig(tmp_path, listener, music_host=SimpleNamespace(playing=False))
    for state in ("heard", "muted"):
        rig.control.set_muted(EZRI, state == "muted")
        assert (await rig.invoke()).output["status"] == ("heard" if state == "heard" else "not_listened")
    for outcome in (ListenOutcome("device_lost"), ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]))):
        rig.control.set_muted(EZRI, False)
        listener.outcome = outcome
        await rig.invoke()
    await rig.invoke(context=rig.context(thread_id="no-such-thread"))
    assert rig.threads.list_messages(rig.thread_id) == []  # nothing she heard is put in the conversation
    reads = rig.runtime.__dict__["_reads"]
    # AD-1378 S2 L4: the lesson hook and the floor are runtime attributes the tool may read; neither writes from the tool
    assert reads <= {"config", "registry", "chat_thread_store", "hearing_control", "hearing_listener", "music_host", "lessons", "audio_floor"}, reads
    assert {"chat_thread_store", "hearing_control", "hearing_listener"} <= reads  # premise: the spy saw the tool work


# --------------------------------------------------------------------------- #
# The music host's `playing` (5e)
# --------------------------------------------------------------------------- #
def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@dataclass(frozen=True)
class _Perf:
    """What ``encode_play`` reads from a performance: its curves and one join per note."""

    curves: tuple[Any, ...] = ()
    joins: tuple[bool, ...] = (False,)


async def _until(predicate: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + HANG_GUARD_S
    while not predicate():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        await asyncio.sleep(0.01)


def _one_note_phrase() -> Phrase:
    raw = {"tempo_bpm": 240, "key": "C", "count_in_beats": 0, "click": False, "notes": [{"pitch": "A4", "beat": 0, "beats": 1}]}
    phrase = validate_phrase(raw, pitch_range=(30, 110), max_seconds=45.0)
    assert isinstance(phrase, Phrase), phrase
    return phrase


@pytest.mark.process_timing(
    reason="AD-1378 S1: the stand-in music worker must start and hold the host, and the cancelled play must release it, inside the 30 s HANG_GUARD_S"
)
async def test_music_host_playing_property_tracks_the_job_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _load("fake_musichost_worker_for_the_hearing_tool", FAKE_MUSIC)
    (tmp_path / "host-tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "host-tmp"))  # the client's private directory lands here
    script = tmp_path / "music-worker.py"
    script.write_text(
        f"import runpy, sys\nsys.argv[1:1] = ['--hang']\nrunpy.run_path({str(FAKE_MUSIC)!r}, run_name='__main__')\n", encoding="utf-8"
    )
    real, started = subprocess.Popen, []

    def spy(argv: list[str], **kwargs: Any) -> Any:
        started.append(argv)
        return real(argv, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", spy)
    client = MusicHostClient(python_path=sys.executable, host_config_path=str(fake.write_host_config(tmp_path)), worker_script=str(script))
    try:
        assert isinstance(MusicHostClient.playing, property)
        assert client.playing is False and started == []  # reading it spawns nothing, on a client that never started
        play = asyncio.create_task(client.play(_one_note_phrase(), _Perf()))
        await _until(lambda: client.playing, "the play to take the host")
        await _until(lambda: len(started) == 1, "the play to start the worker")
        assert [client.playing for _ in range(3)] == [True] * 3 and len(started) == 1  # held while it plays; reads spawn nothing
        refused = await client.probe()  # a probe is refused while the play holds the host: `playing` is what refuses it
        assert getattr(refused, "code", None) == "busy"
        play.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(play, HANG_GUARD_S)
        assert client.playing is False and len(started) == 1  # released with the play, and nothing started a second worker
    finally:
        client.close()


# --------------------------------------------------------------------------- #
# H5b: the offer (5b), the note it appends, the wiring (5c) and the shutdown (5d)
# --------------------------------------------------------------------------- #
class OfferRig:
    """Everything ``WorkItemAgenticExecutor`` reads to decide an offer: real registries over Ezri (a counselor, on the allowlist)
    and Worf (a security officer, not), a real tool registry, her one-to-one thread and her mute in a real profile store."""

    agent_id: str
    worf_id: str
    thread_id: str
    profiles: ProfileStore
    control: HearingControl
    events: _Events
    runtime: SimpleNamespace

    @classmethod
    async def build(cls, tmp_path: Path) -> OfferRig:
        rig = cls()
        agents, _callsigns, ids = await crew()
        rig.agent_id, rig.worf_id = ids["counselor"], ids["security_officer"]
        threads = ChatThreadStore(tmp_path / "threads.db")
        rig.thread_id = threads.get_or_create_default_for_agent(rig.agent_id, "Ezri").id
        profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
        profiles.get_or_create(rig.agent_id, agent_type="counselor", callsign="Ezri")
        rig.profiles = profiles
        rig.events = _Events()
        rig.control = HearingControl(rig.events, profiles=profiles)
        rig.runtime = SimpleNamespace(
            config=_hearing_config(), tool_registry=ToolRegistry(), registry=agents, ontology=Ontology(), trust_network=TrustNetwork(),
            chat_thread_store=threads, hearing_control=rig.control, hearing_listener=_Scripted(),
        )
        return rig

    def variant(self, **over: Any) -> SimpleNamespace:
        """The runtime with a fresh tool registry (so a case can show that nothing was registered) and ``over`` applied."""
        return SimpleNamespace(**{**vars(self.runtime), "tool_registry": ToolRegistry(), **over})


def _hearing_config(*, enabled: bool = True, allowlist: tuple[str, ...] = ("counselor",)) -> SystemConfig:
    config = SystemConfig()
    config.hearing.enabled = enabled
    config.hearing.crew_allowlist = list(allowlist)
    return config


async def _offered(
    monkeypatch: pytest.MonkeyPatch, runtime: Any, agent_id: str, *, captain: bool = True, **run: Any
) -> dict[str, Any]:
    """The definitions the real executor hands the model for one run, by tool name. The loop is a stand-in that records them."""
    import probos.cognitive.swe_harness.agentic_loop as loop_mod
    from probos.cognitive.llm_client import LLMResponse

    seen: dict[str, Any] = {}

    class _CaptureLoop:
        def __init__(self, **_kwargs: Any) -> None:
            pass

        async def run(self, **kwargs: Any) -> Any:
            seen["tools"] = list(kwargs.get("tools") or [])
            return loop_mod.AgenticResult(final_text="ok")

    class _LLM:
        async def complete(self, request: Any, **_kwargs: Any) -> Any:
            return LLMResponse(content="ok", model="m", tier="standard")

    monkeypatch.setattr(loop_mod, "AgenticLoop", _CaptureLoop)
    if "thread_id" not in run:
        run["thread_id"] = runtime.chat_thread_store.get_or_create_default_for_agent(agent_id, "Callsign").id
    with captain_conversation(agent_id if captain else None):  # the marker the route sets around a Captain turn
        await WorkItemAgenticExecutor(llm_client=_LLM()).run(agent_id=agent_id, instructions="i", task_text="t", runtime=runtime, **run)
    assert "tools" in seen, "premise: the run reached the loop"
    return {(d.get("function") or {}).get("name") or d.get("name"): d for d in seen["tools"]}


def _description(definition: dict[str, Any]) -> str:
    return str(definition["function"]["description"])


@pytest.mark.parametrize(
    "case", ["disabled", "truthy_not_true", "empty_allowlist", "another_type", "no_control", "no_listener", "no_tool_registry"]
)
async def test_absent_when_disabled_or_not_allowlisted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    rig = await OfferRig.build(tmp_path)
    agent_id = rig.worf_id if case == "another_type" else rig.agent_id
    assert HEARING_TOOL_ID in await _offered(monkeypatch, rig.variant(), rig.agent_id)  # premise: the rig offers it to Ezri
    over: dict[str, Any] = {
        "disabled": {"config": _hearing_config(enabled=False)},
        "truthy_not_true": {"config": SimpleNamespace(hearing=SimpleNamespace(enabled=1, crew_allowlist=["counselor"]))},
        "empty_allowlist": {"config": _hearing_config(allowlist=())},
        "another_type": {},
        "no_control": {"hearing_control": None},
        "no_listener": {"hearing_listener": None},
        "no_tool_registry": {"tool_registry": None},
    }[case]
    runtime = rig.variant(**over)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.agentic_dispatch"):
        offered = await _offered(monkeypatch, runtime, agent_id)
    assert HEARING_TOOL_ID not in offered
    assert runtime.tool_registry is None or runtime.tool_registry.get(HEARING_TOOL_ID) is None  # the block never armed: not even registered
    assert [r for r in caplog.records if "AD-1378" in r.getMessage()] == []  # and a gate that stays shut is not a failure


@pytest.mark.parametrize(
    "case",
    [
        "plan_mode", "confinement", *(f"child:{key}" for key in sorted(HEARING_WITHHELD_CONTEXT_KEYS)), "work_item_run",
        "not_a_captain_turn", "another_thread", "no_thread",
    ],
)
async def test_absent_in_plan_mode_confinement_and_child_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    rig = await OfferRig.build(tmp_path)
    assert HEARING_TOOL_ID in await _offered(monkeypatch, rig.variant(), rig.agent_id)  # premise: nothing but the case differs
    runtime, run, captain = rig.variant(), {}, True
    if case == "plan_mode":
        run["plan_mode_tool_ids"] = PLAN_MODE_TOOL_IDS
    elif case == "confinement":

        async def refuse(_agent: str, _tool: Any, _params: Any) -> str:
            return CONFINEMENT_REFUSED

        run["confinement"] = ToolCallConfinement(tool_ids=frozenset(), gate=refuse)
    elif case.startswith("child:"):
        key = case.removeprefix("child:")
        run["extra_context"] = {key: 1 if key == "_delegation_depth" else "child-1"}
    elif case == "not_a_captain_turn":
        captain = False
    elif case == "another_thread":
        run["thread_id"] = runtime.chat_thread_store.get_or_create_default_for_agent(rig.worf_id, "Worf").id
    elif case == "no_thread":
        run["thread_id"] = ""
    token = DISPATCHED_WORK_ITEM_RUN.set(True) if case == "work_item_run" else None
    try:
        offered = await _offered(monkeypatch, runtime, rig.agent_id, captain=captain, **run)
    finally:
        if token is not None:
            DISPATCHED_WORK_ITEM_RUN.reset(token)
    assert HEARING_TOOL_ID not in offered
    assert runtime.tool_registry.get(HEARING_TOOL_ID) is None


async def test_offered_while_muted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = await OfferRig.build(tmp_path)
    assert rig.control.set_muted(rig.agent_id, True).changed
    runtime = rig.variant()
    offered = await _offered(monkeypatch, runtime, rig.agent_id)
    assert HEARING_TOOL_ID in offered  # a muted agent is still offered it: the offer is where she is told
    assert _description(offered[HEARING_TOOL_ID]).endswith(HEARING_MUTED_NOTE)
    registration = runtime.tool_registry.get(HEARING_TOOL_ID)
    assert registration is not None and isinstance(registration.tool, ListenToSoundTool)
    with captain_conversation(rig.agent_id):  # and calling it while muted reads nothing
        result = await registration.tool.invoke({}, {"agent_id": rig.agent_id, "thread_id": rig.thread_id})
    assert result.output == _not_listened("muted", hearing="muted") and result.error is None
    assert runtime.hearing_listener.calls == [] and runtime.hearing_listener.listening is False


async def test_offer_note_states_on_or_muted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = await OfferRig.build(tmp_path)
    runtime = rig.variant()
    on = await _offered(monkeypatch, runtime, rig.agent_id)
    registration = runtime.tool_registry.get(HEARING_TOOL_ID)
    bare = tool_registration_to_llm_definition(registration)  # what the registry holds, without a note
    assert _description(on[HEARING_TOOL_ID]) == _description(bare) + HEARING_ON_NOTE == DESCRIPTION + HEARING_ON_NOTE
    assert HEARING_MUTED_NOTE not in _description(on[HEARING_TOOL_ID])
    assert _description(tool_registration_to_llm_definition(registration)) == DESCRIPTION  # the registered definition was not rewritten
    assert on[HEARING_TOOL_ID]["function"]["parameters"] == bare["function"]["parameters"]

    assert rig.control.set_muted(rig.agent_id, True).changed  # the state is read on each run
    muted = await _offered(monkeypatch, runtime, rig.agent_id)
    assert _description(muted[HEARING_TOOL_ID]) == DESCRIPTION + HEARING_MUTED_NOTE
    assert HEARING_ON_NOTE not in _description(muted[HEARING_TOOL_ID])
    assert rig.control.set_muted(rig.agent_id, False).changed
    again = await _offered(monkeypatch, runtime, rig.agent_id)
    assert _description(again[HEARING_TOOL_ID]) == DESCRIPTION + HEARING_ON_NOTE
    assert {name for name in on if name != HEARING_TOOL_ID} == {name for name in muted if name != HEARING_TOOL_ID}  # nothing else moved


class _Heavy:
    """A tool whose definition is far over the deferral threshold, to show that the threshold is armed."""

    tool_id = "heavy_probe"
    name = "Heavy probe"
    description = "A probe that exists only in tests. " + "It returns ranked records for a query. " * 20
    tool_type = ToolType.UTILITY_AGENT
    input_schema = {"type": "object", "properties": {"query": {"type": "string", "description": "What to find."}}}
    output_schema = {"type": "object"}

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> Any:
        raise AssertionError("never invoked")


class _Grants:
    """The permission store a Captain's grants land in: the executor reads each agent's active grants from it."""

    def __init__(self, *tool_ids: str) -> None:
        self.tool_ids = tool_ids

    def get_active_grants_sync(self, _agent_id: str) -> list[Any]:
        return [SimpleNamespace(tool_id=tool_id, is_restriction=False) for tool_id in self.tool_ids]


async def test_offer_note_survives_manifest_deferral(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rig = await OfferRig.build(tmp_path)
    runtime = rig.variant()
    runtime.config.agentic_tools.deferred_tool_schema_threshold_bytes = 300
    runtime.tool_registry.register(_Heavy(), provider="test", tags=["probe"])
    runtime.tool_permission_store = _Grants(_Heavy.tool_id)
    offered = await _offered(monkeypatch, runtime, rig.agent_id)
    assert "load_tools" in offered and _Heavy.tool_id not in offered  # premise: the deferral is armed and withholds a definition this size
    registered = tool_registration_to_llm_definition(runtime.tool_registry.get(HEARING_TOOL_ID))
    assert definition_bytes(registered) > 300  # premise: the hearing definition is over the threshold too, so only keeping it full spares it
    assert HEARING_TOOL_ID in offered and _description(offered[HEARING_TOOL_ID]) == DESCRIPTION + HEARING_ON_NOTE
    assert offered[HEARING_TOOL_ID]["function"]["parameters"] == registered["function"]["parameters"]  # whole, not a manifest line

    assert rig.control.set_muted(rig.agent_id, True).changed
    muted = await _offered(monkeypatch, runtime, rig.agent_id)
    assert _description(muted[HEARING_TOOL_ID]) == DESCRIPTION + HEARING_MUTED_NOTE  # kept full with the other note, too


async def test_the_hearing_note_goes_on_the_hearing_definition_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # AD-1378 S1 (#1935): the note is appended to listen_to_sound's definition only; every other offered tool is what hearing-off offers.
    rig = await OfferRig.build(tmp_path)
    runtime = rig.variant()
    runtime.tool_registry.register(_Heavy(), provider="test", tags=["probe"])
    runtime.tool_permission_store = _Grants(_Heavy.tool_id)
    off_runtime = rig.variant(config=_hearing_config(enabled=False))
    off_runtime.tool_registry.register(_Heavy(), provider="test", tags=["probe"])
    off_runtime.tool_permission_store = _Grants(_Heavy.tool_id)
    off = await _offered(monkeypatch, off_runtime, rig.agent_id)
    assert HEARING_TOOL_ID not in off and _Heavy.tool_id in off  # premise: hearing off offers the second tool and not this one

    def frozen(definitions: dict[str, Any]) -> dict[str, str]:
        return {name: json.dumps(definition) for name, definition in definitions.items() if name != HEARING_TOOL_ID}

    for muted, note in ((False, HEARING_ON_NOTE), (True, HEARING_MUTED_NOTE)):
        rig.control.set_muted(rig.agent_id, muted)
        offered = await _offered(monkeypatch, runtime, rig.agent_id)
        assert frozen(offered) == frozen(off)  # every other definition is byte-identical to the hearing-off offer
        assert [name for name, definition in offered.items() if note in _description(definition)] == [HEARING_TOOL_ID]
        assert [name for name, definition in offered.items() if HEARING_ON_NOTE in _description(definition) or HEARING_MUTED_NOTE in _description(definition)] == [HEARING_TOOL_ID]
        assert _description(offered[HEARING_TOOL_ID]) == DESCRIPTION + note  # exactly one note, appended once


async def test_hearing_tool_is_block_only_so_a_grant_never_adds_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert HEARING_TOOL_ID in _BLOCK_ONLY_TOOL_IDS and HEARING_TOOL_ID == "listen_to_sound"  # the literal and the constant are pinned equal
    rig = await OfferRig.build(tmp_path)
    runtime = rig.variant()
    assert HEARING_TOOL_ID in await _offered(monkeypatch, runtime, rig.agent_id)  # an eligible turn registers it
    runtime.tool_permission_store = _Grants(HEARING_TOOL_ID)  # the Captain grants it to Worf, who is off the allowlist
    assert HEARING_TOOL_ID not in await _offered(monkeypatch, runtime, rig.worf_id)
    monkeypatch.setattr(agentic_dispatch, "_BLOCK_ONLY_TOOL_IDS", frozenset())
    assert HEARING_TOOL_ID in await _offered(monkeypatch, runtime, rig.worf_id)  # premise: without the rule the same grant adds it


def test_hearing_tool_is_in_no_other_tool_set() -> None:
    for name, tool_ids in (
        ("PLAN_MODE_TOOL_IDS", PLAN_MODE_TOOL_IDS), ("ROUTINE_TOOL_IDS", ROUTINE_TOOL_IDS),
        ("ELEVATED_TOOL_IDS", ELEVATED_TOOL_IDS), ("PARALLEL_SAFE_TOOL_IDS", PARALLEL_SAFE_TOOL_IDS),
    ):
        assert HEARING_TOOL_ID not in tool_ids, name


async def test_the_offer_registers_once_and_follows_the_registrys_permission(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    rig = await OfferRig.build(tmp_path)
    runtime = rig.variant()
    first = await _offered(monkeypatch, runtime, rig.agent_id)
    registration = runtime.tool_registry.get(HEARING_TOOL_ID)
    assert registration is not None and registration.provider == "AD-1378" and HEARING_TOOL_ID in registration.tags
    with caplog.at_level(logging.WARNING, logger="probos.tools.registry"):
        second = await _offered(monkeypatch, runtime, rig.agent_id)
    assert runtime.tool_registry.get(HEARING_TOOL_ID) is registration and sorted(first) == sorted(second)  # registered once
    assert [r for r in caplog.records if "Replacing existing tool registration" in r.getMessage()] == []

    class _Refusing(ToolRegistry):
        def check_permission(self, agent_id: str, tool_id: str, *args: Any, **kwargs: Any) -> bool:
            return False if tool_id == HEARING_TOOL_ID else super().check_permission(agent_id, tool_id, *args, **kwargs)

    restricted = rig.variant(tool_registry=_Refusing())
    offered = await _offered(monkeypatch, restricted, rig.agent_id)
    assert restricted.tool_registry.get(HEARING_TOOL_ID) is not None  # registered, as for any eligible turn
    assert HEARING_TOOL_ID not in offered  # but not offered: the registry would refuse the call


@pytest.mark.parametrize("when", ["before_storing", "after_storing", "mute_unreadable"])
async def test_an_offer_registration_failure_degrades(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, when: str
) -> None:
    class _Refusing(ToolRegistry):
        def register(self, tool: Any, **kwargs: Any) -> Any:
            if tool.tool_id == HEARING_TOOL_ID:
                if when == "after_storing":
                    super().register(tool, **kwargs)
                raise RuntimeError("registration refused for the test")
            return super().register(tool, **kwargs)

    class _Unreadable(HearingControl):
        def muted(self, agent_id: str) -> bool:
            raise RuntimeError("the profile store is down")

    rig = await OfferRig.build(tmp_path)
    over = {"hearing_control": _Unreadable(rig.events, profiles=rig.profiles)} if when == "mute_unreadable" else {"tool_registry": _Refusing()}
    runtime = rig.variant(**over)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.agentic_dispatch"):
        offered = await _offered(monkeypatch, runtime, rig.agent_id)
    assert HEARING_TOOL_ID not in offered  # a block that failed offers nothing, whatever the registry holds
    assert (runtime.tool_registry.get(HEARING_TOOL_ID) is None) == (when == "before_storing")
    assert any(r.getMessage().startswith("AD-1378:") and r.levelno == logging.WARNING and r.exc_info for r in caplog.records)


def test_append_offer_note_returns_a_new_definition_and_warns_without_a_function_block(caplog: pytest.LogCaptureFixture) -> None:
    definition = {"type": "function", "function": {"name": "t", "description": "Does it.", "parameters": {"type": "object"}}}
    noted = _append_offer_note(definition, " Note.", warning="never logged %s")
    assert noted is not definition and noted["function"] is not definition["function"]
    assert noted["function"] == {"name": "t", "description": "Does it. Note.", "parameters": {"type": "object"}}
    assert definition["function"]["description"] == "Does it."  # the input is untouched
    for fn in ({"name": "t"}, {"name": "t", "description": 5}):
        assert _append_offer_note({"function": fn}, "N", warning="never logged %s")["function"]["description"] == "N"
    broken = {"type": "function", "function": "no block"}
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.agentic_dispatch"):
        assert _append_offer_note(broken, "N", warning="gone (shape %s)") is broken
        assert _announce_shared_session(broken, {"session_id": "s"}) is broken  # AD-1163's caller keeps its own warning
    logged = [r.getMessage() for r in caplog.records]
    assert logged[0] == "gone (shape str)" and logged[1].startswith("AD-1163: browser offer has no function block to annotate (shape str)")
    assert len(logged) == 2


def _wiring_runtime(tmp_path: Path, agents: Any, callsigns: Any, ids: dict[str, str], **over: Any) -> SimpleNamespace:
    profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
    profiles.get_or_create(ids["counselor"], agent_type="counselor", callsign="Ezri")
    attributes: dict[str, Any] = {"profile_store": profiles, "emit_event": _Events(), "registry": agents, "callsign_registry": callsigns}
    attributes.update(over)
    return SimpleNamespace(**attributes)


def _wired_lines(caplog: pytest.LogCaptureFixture, level: int = logging.INFO) -> list[str]:
    return [
        r.getMessage() for r in caplog.records
        if r.name == finalize_module.logger.name and r.levelno == level and "AD-1378" in r.getMessage()
    ]


async def test_wire_hearing_builds_the_control_and_the_listener_and_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def spawn(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("wiring started a process")

    monkeypatch.setattr(subprocess, "Popen", spawn)
    agents, callsigns, ids = await crew()
    runtime = _wiring_runtime(tmp_path, agents, callsigns, ids)
    config = _hearing_config(allowlist=("counselor", "security_officer", "no_such_role"))
    with caplog.at_level(logging.INFO, logger=finalize_module.logger.name):
        assert finalize_module._wire_hearing(runtime=runtime, config=config) is True
    try:
        assert isinstance(runtime.hearing_control, HearingControl) and isinstance(runtime.hearing_listener, HearingListener)
        assert [t for t in threading.enumerate() if t.name.startswith("probos-hearing")] == []
        lines = _wired_lines(caplog)
        assert len(lines) == 3  # one line per allowlisted type, naming its callsign and the state of her hearing
        by_role = {role: next(line for line in lines if f" {role} (" in line) for role in ("counselor", "security_officer", "no_such_role")}
        assert "counselor (Ezri): hearing on" in by_role["counselor"]
        assert "security_officer (Worf): profile missing: treated as muted" in by_role["security_officer"]
        assert "no_such_role ((no crew member)): profile missing: treated as muted" in by_role["no_such_role"]
        outcome = runtime.hearing_control.set_muted(ids["counselor"], True)  # the control reads and writes the runtime's profile store
        assert outcome.changed and outcome.durable and runtime.profile_store.get(ids["counselor"]).perception.hearing_muted is True
        assert [(event, data["agent_id"]) for event, data in runtime.emit_event.rows] == [(EventType.HEARING_MUTE_CHANGED, ids["counselor"])]
    finally:
        runtime.hearing_listener.close()
    caplog.clear()
    with caplog.at_level(logging.INFO, logger=finalize_module.logger.name):
        finalize_module._wire_hearing(runtime=runtime, config=config)  # a restart: the mute is still in force, and the line says since when
    try:
        [counselor] = [line for line in _wired_lines(caplog) if " counselor (" in line]
        assert re.search(r"counselor \(Ezri\): hearing muted since \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", counselor)
    finally:
        runtime.hearing_listener.close()


async def test_wire_hearing_gives_the_listener_the_configured_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    launched: list[list[str]] = []

    def spawn(argv: list[str], **_kwargs: Any) -> Any:
        launched.append(argv)
        raise OSError("no process in this test")

    monkeypatch.setattr(subprocess, "Popen", spawn)
    agents, callsigns, ids = await crew()
    runtime = _wiring_runtime(tmp_path, agents, callsigns, ids)
    config = _hearing_config()
    config.hearing.python_path = sys.executable
    config.hearing.profile_path = str(tmp_path / "my-hearing.json")
    assert finalize_module._wire_hearing(runtime=runtime, config=config) is True
    try:
        outcome = await runtime.hearing_listener.listen(max_s=1.0, until="phrase_end", on_listening=lambda _e: None, on_captured=lambda _e: None)
    finally:
        runtime.hearing_listener.close()
    assert outcome.status == "host_unavailable"
    [argv] = launched
    assert Path(argv[0]).resolve() == Path(sys.executable).resolve() and argv[1:2] == ["-I"] and Path(argv[2]).name == "hearing_worker.py"
    assert argv[3] == "--profile" and Path(argv[4]) == tmp_path / "my-hearing.json"


@pytest.mark.parametrize("case", ["disabled", "no_hearing_section", "no_profile_store"])
async def test_wire_hearing_stays_off_with_both_halves_none(tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str) -> None:
    agents, callsigns, ids = await crew()
    over: dict[str, Any] = {"profile_store": None} if case == "no_profile_store" else {}
    runtime = _wiring_runtime(tmp_path, agents, callsigns, ids, **over)
    config: Any = SimpleNamespace() if case == "no_hearing_section" else _hearing_config(enabled=case != "disabled")
    with caplog.at_level(logging.INFO, logger=finalize_module.logger.name):
        assert finalize_module._wire_hearing(runtime=runtime, config=config) is False
    assert runtime.hearing_control is None and runtime.hearing_listener is None  # declared, and None: the routes answer 503
    warned = _wired_lines(caplog, logging.WARNING)
    assert _wired_lines(caplog) == []
    if case == "no_profile_store":
        assert len(warned) == 1 and "hearing stays off" in warned[0]
    else:
        assert warned == []


async def test_close_hearing_ends_a_live_listen_then_closes_the_listener_and_keeps_the_mute(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    agents, callsigns, ids = await crew()
    runtime = _wiring_runtime(tmp_path, agents, callsigns, ids)
    order: list[str] = []

    class _Control(HearingControl):
        def close(self) -> None:
            order.append("control")
            super().close()

    class _Listener(HearingListener):
        def close(self) -> None:
            order.append("listener")
            super().close()

    ezri = ids["counselor"]
    control = _Control(runtime.emit_event, profiles=runtime.profile_store)
    listener = _Listener(python_path="python", profile_path="hearing.json")
    runtime.hearing_control, runtime.hearing_listener = control, listener
    killed: list[str] = []
    ticket = control.begin_listen(ezri, killer=killed.append)
    assert not isinstance(ticket, str)
    control.mark_listening(ticket.listen_id, input_label="fake input", channel=1, started_at=1.0)
    shutdown_module._close_hearing(runtime)
    assert order == ["control", "listener"]  # the control first: it ends the listen the listener's worker is serving
    assert killed == ["shutdown"]
    on, off = [data for event, data in runtime.emit_event.rows if event is EventType.HEARING_LISTENING_CHANGED]
    assert (on["listening"], off["listening"], off["ended_by"]) == (True, False, "shutdown")
    outcome = await listener.listen(max_s=1.0, until="phrase_end", on_listening=lambda _e: None, on_captured=lambda _e: None)
    assert outcome.status == "shutdown"  # the listener is closed: it starts nothing
    assert control.muted(ezri) is False  # the mute is not touched
    assert control.set_muted(ezri, True).changed
    shutdown_module._close_hearing(runtime)  # idempotent
    assert control.muted(ezri) is True and order == ["control", "listener", "control", "listener"]

    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_hearing(SimpleNamespace())  # hearing off: nothing to stop
        shutdown_module._close_hearing(SimpleNamespace(hearing_control=None, hearing_listener=None))
        shutdown_module._close_hearing(SimpleNamespace(hearing_control=object(), hearing_listener=object()))  # not ours: left alone
    assert [r for r in caplog.records if "AD-1378" in r.getMessage()] == []


async def test_close_hearing_never_raises_and_a_failing_control_does_not_skip_the_listener(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    agents, callsigns, ids = await crew()
    runtime = _wiring_runtime(tmp_path, agents, callsigns, ids)

    class _Failing(HearingControl):
        def close(self) -> None:
            raise RuntimeError("the control would not close")

    listener = HearingListener(python_path="python", profile_path="hearing.json")
    runtime.hearing_control = _Failing(runtime.emit_event, profiles=runtime.profile_store)
    runtime.hearing_listener = listener
    with caplog.at_level(logging.WARNING, logger=shutdown_module.logger.name):
        shutdown_module._close_hearing(runtime)
    assert any("AD-1378" in r.getMessage() and r.exc_info for r in caplog.records if r.levelno == logging.WARNING)
    outcome = await listener.listen(max_s=1.0, until="phrase_end", on_listening=lambda _e: None, on_captured=lambda _e: None)
    assert outcome.status == "shutdown"  # the listener was closed all the same


def _statement_calls(function: Callable[..., Any]) -> list[tuple[list[ast.stmt], int, str]]:
    """Every statement that is a bare call (or an awaited one) to a plain name, with its statement list and its index in it."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    found: list[tuple[list[ast.stmt], int, str]] = []
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(node, field, None)
            if not isinstance(body, list):
                continue
            for index, statement in enumerate(body):
                call = statement.value if isinstance(statement, ast.Expr) else None
                if isinstance(call, ast.Await):
                    call = call.value
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                    found.append((body, index, call.func.id))
    return found


@pytest.mark.parametrize(
    ("function", "before", "after"),
    [
        (finalize_module.finalize_startup, "_wire_music", "_wire_hearing"),
        (shutdown_module.shutdown, "_close_music_host", "_close_hearing"),
    ],
    ids=["wired_after_music", "closed_after_the_music_host"],
)
def test_hearing_is_wired_and_closed_on_the_line_after_music(function: Callable[..., Any], before: str, after: str) -> None:
    calls = _statement_calls(function)
    first = [(body, index) for body, index, name in calls if name == before]
    second = [(body, index) for body, index, name in calls if name == after]
    assert len(first) == len(second) == 1  # premise: the scan sees both calls, each once
    (body_a, index_a), (body_b, index_b) = first[0], second[0]
    assert body_a is body_b and index_b == index_a + 1
