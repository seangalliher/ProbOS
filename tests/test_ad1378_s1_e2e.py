"""AD-1378 S1 (#1935), H5b: Ezri hears the Captain's violin, end to end (contract sections 5, 7 and 8, D10, D17).

The seams are the shipped ones: the enabled config goes through ``_wire_hearing``, the Captain's turn through S0's vessel (the
real chat route, intent bus, counselor agent and ``WorkItemAgenticExecutor``, which registers and offers the tool), the mute and
state routes are called as functions, and the listener is the real ``HearingListener``. Real: the listener, the hearing control,
the tool registry, the executor's offer and the tool. The fake is the worker process, ``tests/fixtures/fake_hearing_worker.py``,
which prints hearing wire v1 lines with no device and no audio. Doubles: ``HearingLLM`` is scripted, and the runtime harness, the
ontology and the event collector are stand-ins. Three tests enter through ``vessel.chat`` (the chat route, the bus and the
counselor): hearing on by default, the mute route then the offer, and the worker crash. The other five enter the executor
directly through ``vessel.turn``: the Captain's speech, the violin out of the transcript, and the three mute-during-listen tests.
"""

from __future__ import annotations

import asyncio
import copy
import json
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.hearing.listener import HearingListener
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore
from probos.events import EventType
from probos.routers.hearing import get_hearing_state, mute_hearing
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.threads import ChatThreadStore
from probos.tools.hearing_tool import HEARING_MUTED_NOTE, HEARING_ON_NOTE, HEARING_TOOL_ID, MESSAGES
from tests.fixtures.fake_hearing_worker import DEFAULT_REPLY
from tests.test_ad1378_s0_e2e import RecordingRegistry, RouteOntology, ScriptedLLM, Vessel, _Response
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, crew
from tests.test_ad1378_s1_hearing_tool import FAKE, PYTHON, _Events

OPEN_A_HZ = 440.0 * 2 ** (-3 / 1200)  # an open A three cents flat
INPUT_PROFILE = {"label": "Electric violin", "input": {"device": "Scarlett 2i2 USB", "channel": 1}}
CRASH_EXIT_CODE = 9  # the stand-in worker's exit code for ``--crash-after``


def _open_a_reply(tmp_path: Path) -> Path:
    """The reply the stand-in worker sends: its own default reply with every voiced frame at the open A, three cents flat."""
    reply = copy.deepcopy(DEFAULT_REPLY)
    reply["frames"]["f0_hz"] = [OPEN_A_HZ] * len(reply["frames"]["f0_hz"])
    path = tmp_path / "open-a.json"
    path.write_text(json.dumps(reply), encoding="utf-8")
    return path


def _stand_in_listener(tmp_path: Path, *options: str, crash_once: bool = False) -> HearingListener:
    """The real listener over the stand-in worker, started through a launcher that hands the worker its options; with
    ``crash_once`` the first process it starts also crashes after ``captured`` and later ones do not."""
    marker = tmp_path / "crashed-once"
    launcher = tmp_path / "worker.py"
    launcher.write_text(
        "import os, runpy, sys\n"
        f"options = {[*options, '--frames', str(_open_a_reply(tmp_path))]!r}\n"
        f"if {crash_once!r} and not os.path.exists({str(marker)!r}):\n"
        f"    open({str(marker)!r}, 'w').close()\n"
        "    options += ['--crash-after', 'captured']\n"
        "sys.argv[1:1] = options\n"
        f"runpy.run_path({str(FAKE)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    return HearingListener(python_path=PYTHON, profile_path=str(tmp_path / "hearing.json"), worker_script=str(launcher))


class HearingLLM(ScriptedLLM):
    """The model: each step is either a dict (the arguments of a ``listen_to_sound`` call) or the text of an answer."""

    async def complete(self, request: Any, **_kwargs: Any) -> _Response:
        self.requests.append(request)
        step = self.steps.pop(0)
        if isinstance(step, dict):
            call = ToolCallRequest(id=f"call-{len(self.requests)}", name=HEARING_TOOL_ID, arguments=step)
            return _Response([TextBlock(text="Listening."), ToolUseBlock(tool_call=call)], "Listening.")
        return _Response([TextBlock(text=step)], step)

    def offered_definition(self, index: int = 0) -> dict[str, Any]:
        [definition] = [d for d in self.requests[index].tools or [] if (d.get("function") or {}).get("name") == HEARING_TOOL_ID]
        return definition


class HearingVessel(Vessel):
    """S0's vessel, wired for hearing in place of music: the enabled config goes through ``_wire_hearing`` over a real crew
    profile store, and only then is the listener the wiring built swapped for one over the stand-in worker."""

    events: _Events
    profiles: ProfileStore

    @classmethod
    async def assemble(cls, tmp_path: Path, *worker_options: str, crash_once: bool = False) -> HearingVessel:
        vessel = cls()
        vessel.delivered = []
        agents, callsigns, vessel.ids = await crew()
        vessel.agent_id = vessel.ids["counselor"]
        vessel.threads = ChatThreadStore(tmp_path / "threads.db")
        vessel.thread_id = vessel.threads.get_or_create_default_for_agent(vessel.agent_id, "Ezri").id
        vessel.profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
        vessel.profiles.get_or_create(vessel.agent_id, agent_type="counselor", callsign="Ezri")
        vessel.events = _Events()
        vessel.registry = RecordingRegistry()
        (tmp_path / "hearing.json").write_text(json.dumps(INPUT_PROFILE), encoding="utf-8")
        config = SystemConfig()
        config.hearing.enabled = True
        config.hearing.crew_allowlist = ["counselor"]
        config.hearing.profile_path = str(tmp_path / "hearing.json")
        vessel.runtime = SimpleNamespace(
            config=config, tool_registry=vessel.registry, registry=agents, callsign_registry=callsigns, ontology=RouteOntology(),
            trust_network=TrustNetwork(), chat_thread_store=vessel.threads, profile_store=vessel.profiles, emit_event=vessel.events,
        )
        assert finalize_module._wire_hearing(runtime=vessel.runtime, config=config) is True
        vessel.runtime.hearing_listener.close()  # the unstarted listener the wiring built
        vessel.runtime.hearing_listener = _stand_in_listener(tmp_path, *worker_options, crash_once=crash_once)
        return vessel


@pytest.fixture(autouse=True)
def _spawns(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    """Every worker process the listener starts, in order."""
    spawned: list[subprocess.Popen[bytes]] = []
    real_popen = subprocess.Popen

    def spy(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real_popen(argv, **kwargs)
        spawned.append(proc)
        return proc

    monkeypatch.setattr(subprocess, "Popen", spy)
    return spawned


@pytest.fixture
async def vessel_factory(tmp_path: Path) -> Any:
    """Builds a hearing vessel and, at teardown, shuts its hearing down the way the vessel's shutdown does."""
    built: list[HearingVessel] = []

    async def make(*worker_options: str, crash_once: bool = False) -> HearingVessel:
        vessel = await HearingVessel.assemble(tmp_path, *worker_options, crash_once=crash_once)
        built.append(vessel)
        return vessel

    yield make
    for vessel in built:
        shutdown_module._close_hearing(vessel.runtime)


async def _until(predicate: Callable[[], Any], what: str) -> None:
    deadline = time.monotonic() + HANG_GUARD_S
    while not predicate():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        await asyncio.sleep(0.01)


def _description(definition: dict[str, Any]) -> str:
    return str(definition["function"]["description"])


def _not_listened(reason: str, *, hearing: str, input_read: bool) -> dict[str, Any]:
    return {"status": "not_listened", "reason": reason, "message": MESSAGES[reason], "hearing": hearing, "input_read": input_read}


def _agent_entry(state: dict[str, Any]) -> dict[str, Any]:
    [entry] = state["agents"]
    return entry


def _hearing_events(vessel: HearingVessel) -> list[EventType]:
    """What the vessel's emitter heard from hearing, in order (the agentic loop reports through the same emitter)."""
    return [event for event, _data in vessel.events.rows if event.value.startswith("hearing_")]


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the stand-in worker must answer inside the listener's 45 s deadline (DEFAULT_MAX_SECONDS 15 s plus ANALYSIS_MARGIN_S 30 s), and the whole chat inside the route's 60 s bus timeout"
)
async def test_e2e_hearing_on_by_default_ezri_hears_an_open_a(vessel_factory: Any) -> None:
    vessel = await vessel_factory()
    before = await get_hearing_state(runtime=vessel.runtime)
    entry = _agent_entry(before)
    assert (entry["agent_id"], entry["hearing"], entry["muted"], entry["listening"], entry["mute_durable"], entry["problem"]) == (
        vessel.agent_id, "on", False, False, True, None,
    )  # on by default: nobody muted it
    assert before["input"] == {"label": "Electric violin", "device": "Scarlett 2i2 USB", "channel": 1} and "input_problem" not in before

    llm = HearingLLM({}, "That was an A, a little flat.")
    reply = await vessel.chat(llm, "Ezri, listen to my open A.")
    assert reply["response"].startswith("That was an A, a little flat.")
    assert HEARING_TOOL_ID in llm.offered(0)  # the offer: with the note that says hearing is on
    assert _description(llm.offered_definition(0)).endswith(HEARING_ON_NOTE)
    [call] = vessel.registry.calls
    assert call.tool_id == HEARING_TOOL_ID and call.params == {}
    assert (call.context["agent_id"], call.context["thread_id"]) == (vessel.agent_id, vessel.thread_id)
    output = call.result.output
    assert call.result.error is None and (output["status"], output["hearing"], output["input_read"]) == ("heard", "on", True)
    [note] = output["phrases"][0]["notes"]
    assert (note["note"], note["cents"]) == ("A4", -3)
    told = llm.transcript(1)  # what the model was shown after the call
    assert "'note': 'A4'" in told and "'cents': -3" in told and "'hearing': 'on'" in told

    rows = vessel.events.listening()  # the indicator: on, then off once, for the same listen
    assert [(row["listening"], row["ended_by"]) for row in rows] == [(True, None), (False, "phrase_end")]
    assert rows[0]["listen_id"] == rows[1]["listen_id"] == output["listen_id"]
    entry = _agent_entry(await get_hearing_state(runtime=vessel.runtime))  # GET matches the last event
    assert (entry["listening"], entry["listen_id"], entry["hearing"]) == (rows[-1]["listening"], None, "on")


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the stand-in worker must start and open the listen, and the turn must finish after its 1.5 s hold, inside the 30 s HANG_GUARD_S"
)
async def test_captains_speech_reaches_ezri_as_speech_while_he_plays(vessel_factory: Any) -> None:
    vessel = await vessel_factory("--hold", "1.5")
    llm = HearingLLM({}, "I heard the A, and I heard you.")
    turn = asyncio.create_task(vessel.turn(llm))
    await _until(lambda: vessel.events.listening() and vessel.runtime.hearing_listener.listening, "the listen to open")
    words = "Ezri, is the second string flat?"
    said = vessel.say("captain", words)  # the Captain speaks while he plays: his words reach the thread as speech
    assert vessel.runtime.hearing_listener.listening  # and the listen is still in flight, held open by the stand-in worker
    stored = [m for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "captain"]
    assert [(m.id, m.body, m.author_id) for m in stored] == [(said.id, words, "captain")]  # verbatim, as the Captain's
    await asyncio.wait_for(turn, HANG_GUARD_S)
    [call] = vessel.registry.calls
    assert call.result.error is None and call.result.output["status"] == "heard"  # the listen still returned its result
    assert [(m.id, m.body) for m in vessel.threads.list_messages(vessel.thread_id) if m.role == "captain"] == [(said.id, words)]


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the stand-in worker must answer inside the listener's 45 s deadline (DEFAULT_MAX_SECONDS 15 s plus ANALYSIS_MARGIN_S 30 s); the turn is awaited without a deadline of its own"
)
async def test_violin_never_appears_in_the_transcript(vessel_factory: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    vessel = await vessel_factory()
    said = vessel.say("captain", "Listen to this one.")
    appended: list[Any] = []
    real = vessel.threads.append_message

    def spy(*args: Any, **kwargs: Any) -> Any:
        appended.append((args, kwargs))
        return real(*args, **kwargs)

    monkeypatch.setattr(vessel.threads, "append_message", spy)
    llm = HearingLLM({}, "I measured an A, three cents flat.")
    await vessel.turn(llm)  # the model listens and answers; the executor does not write the thread
    [call] = vessel.registry.calls
    assert call.result.output["status"] == "heard" and call.result.output["phrases"]  # premise: she did hear the violin
    assert appended == []  # nothing in the transcript path wrote a message
    assert [(m.id, m.role, m.body) for m in vessel.threads.list_messages(vessel.thread_id)] == [(said.id, "captain", "Listen to this one.")]


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the stand-in worker must start and open the listen, and be killed by the mute, inside the 30 s HANG_GUARD_S, well before its 30 s hold ends"
)
async def test_muting_mid_listen_kills_discards_and_tells_her(vessel_factory: Any, _spawns: list[subprocess.Popen[bytes]]) -> None:
    vessel = await vessel_factory("--hold", "30")
    llm = HearingLLM({}, "Hearing was muted, so nothing was measured.")
    turn = asyncio.create_task(vessel.turn(llm))
    await _until(lambda: vessel.events.listening() and vessel.runtime.hearing_listener.listening, "the listen to open")
    [on] = vessel.events.listening()
    live = _agent_entry(await get_hearing_state(runtime=vessel.runtime))  # GET agrees with the event while it listens
    assert (live["listening"], live["listen_id"]) == (True, on["listen_id"])
    muted = await mute_hearing(vessel.agent_id, runtime=vessel.runtime)
    assert (muted["muted"], muted["changed"], muted["durable"]) == (True, True, True)
    await asyncio.wait_for(turn, HANG_GUARD_S)

    [call] = vessel.registry.calls
    assert call.result.output == _not_listened("muted_while_listening", hearing="muted", input_read=True) and call.result.error is None
    assert "phrases" not in call.result.output and "window" not in call.result.output  # no numbers: the capture was discarded
    [proc] = _spawns
    assert proc.wait(timeout=HANG_GUARD_S) != 0  # killed: it never reached its end
    assert [row["listening"] for row in vessel.events.listening()] == [True, False]
    assert vessel.events.listening()[1]["ended_by"] == "muted"
    assert _hearing_events(vessel) == [
        EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_MUTE_CHANGED,
    ]  # the indicator goes off before the mute is announced
    entry = _agent_entry(await get_hearing_state(runtime=vessel.runtime))
    assert (entry["hearing"], entry["muted"], entry["listening"], entry["mute_durable"]) == ("muted", True, False, True)
    told = llm.transcript(1)
    assert "muted_while_listening" in told and "A4" not in told  # she is told, and has no numbers to repeat


async def test_e2e_mute_route_then_offer_says_muted_and_nothing_spawns(
    tmp_path: Path, vessel_factory: Any, _spawns: list[subprocess.Popen[bytes]]
) -> None:
    record = tmp_path / "request.json"
    vessel = await vessel_factory("--record", str(record))
    muted = await mute_hearing(vessel.agent_id, runtime=vessel.runtime)
    assert (muted["muted"], muted["changed"], muted["durable"]) == (True, True, True)
    entry = _agent_entry(await get_hearing_state(runtime=vessel.runtime))
    assert (entry["hearing"], entry["muted"]) == ("muted", True)

    llm = HearingLLM({}, "Hearing is muted, so I could not listen.")
    await vessel.chat(llm, "Ezri, listen to my A.")  # the next Captain turn, through the real route
    assert HEARING_TOOL_ID in llm.offered(0)  # still offered: that is where she is told
    assert _description(llm.offered_definition(0)).endswith(HEARING_MUTED_NOTE)
    [call] = vessel.registry.calls
    assert call.result.output == _not_listened("muted", hearing="muted", input_read=False) and call.result.error is None
    assert MESSAGES["muted"] in llm.transcript(1)  # and she was shown the pinned sentence
    assert _spawns == [] and not record.exists()  # no worker was started, so the instrument input was never opened
    assert vessel.events.listening() == []  # and the indicator never lit


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the first worker must crash after captured, and the second answer, each inside the listener's 45 s deadline (DEFAULT_MAX_SECONDS 15 s plus ANALYSIS_MARGIN_S 30 s) and its chat's 60 s bus timeout; the first worker's exit is then awaited inside the 30 s HANG_GUARD_S"
)
async def test_e2e_worker_crash_leaves_runtime_running_and_agent_told(
    vessel_factory: Any, _spawns: list[subprocess.Popen[bytes]]
) -> None:
    vessel = await vessel_factory(crash_once=True)
    llm = HearingLLM({}, "The listen failed; I measured nothing.", {}, "Now I heard it: an A.")
    crashed = await vessel.chat(llm, "Ezri, listen to my A.")  # the worker exits after `captured`: the run still finishes
    assert crashed["response"].startswith("The listen failed; I measured nothing.")
    [call] = vessel.registry.calls
    sentence = MESSAGES["analysis_failed"]
    assert call.result.error == f"analysis_failed: {sentence}"
    assert call.result.output == _not_listened("analysis_failed", hearing="on", input_read=True)
    assert f"[tool_result:call-1 error=True]\nanalysis_failed: {sentence}" in llm.transcript(1)  # the loop shows her the error alone
    assert "'phrases'" not in llm.transcript(1)  # told what happened, and given no numbers
    [first] = _spawns
    assert first.wait(timeout=HANG_GUARD_S) == CRASH_EXIT_CODE
    assert [row["listening"] for row in vessel.events.listening()] == [True, False]  # the indicator is off, not stuck on
    assert _agent_entry(await get_hearing_state(runtime=vessel.runtime))["listening"] is False

    after = await vessel.chat(llm, "Again, please.")  # the vessel is still running: the next call starts a new worker
    assert after["response"] == "Now I heard it: an A."
    assert vessel.registry.calls[1].result.error is None and vessel.registry.calls[1].result.output["status"] == "heard"
    assert len(_spawns) == 2 and _spawns[1].pid != first.pid
    assert [row["listening"] for row in vessel.events.listening()] == [True, False, True, False]


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the worker must start and finish its capture inside the 30 s HANG_GUARD_S, and the mute must land while it is still inside its 2 s reply delay"
)
async def test_e2e_mute_during_analysis_kills_and_discards(vessel_factory: Any, _spawns: list[subprocess.Popen[bytes]]) -> None:
    vessel = await vessel_factory("--reply-delay", "2")
    llm = HearingLLM({}, "It was muted during the analysis, so nothing was measured.")
    turn = asyncio.create_task(vessel.turn(llm))
    await _until(lambda: len(vessel.events.listening()) == 2, "the capture to end")  # `captured` is in: the worker is analysing
    [proc] = _spawns
    assert proc.poll() is None  # premise: the worker is still running, its reply two seconds away
    muted = await mute_hearing(vessel.agent_id, runtime=vessel.runtime)
    assert (muted["muted"], muted["changed"]) == (True, True)
    await asyncio.wait_for(turn, HANG_GUARD_S)

    [call] = vessel.registry.calls
    assert call.result.output == _not_listened("muted_while_listening", hearing="muted", input_read=True) and call.result.error is None
    assert "phrases" not in call.result.output and "window" not in call.result.output
    assert proc.wait(timeout=HANG_GUARD_S) != 0  # the process was killed, not allowed to send its reply
    rows = vessel.events.listening()
    assert [(row["listening"], row["ended_by"]) for row in rows] == [(True, None), (False, "phrase_end")]  # once each; the capture ended on its own
    assert _hearing_events(vessel) == [
        EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_LISTENING_CHANGED, EventType.HEARING_MUTE_CHANGED,
    ]
    entry = _agent_entry(await get_hearing_state(runtime=vessel.runtime))
    assert (entry["hearing"], entry["listening"]) == ("muted", False)


@pytest.mark.process_timing(
    reason="AD-1378 S1 (#1935): the worker must start and finish its capture inside the 30 s HANG_GUARD_S, and its reply (0.5 s delay) and exit must land inside the 1.5 s the loop is held, before the mute"
)
async def test_e2e_mute_landing_between_the_reply_and_the_result_still_discards(
    vessel_factory: Any, _spawns: list[subprocess.Popen[bytes]]
) -> None:
    """R11's narrowest window, through the real listener and a real process: the worker's reply is already in when the mute
    lands and the tool has not resumed yet. The loop is held while the worker replies, so the reply's line and the mute run in
    one pass of it (the mute queued behind the line) and the tool wakes after both. Two guards discard that reply, the
    listener's own rule that a kill after the reply still discards it and the ticket's latch, so this fails only when both
    are gone (each alone is killed at its own unit level: the listener's tests, ``test_mute_after_captured_latches_and_kills_the_analysis``)."""
    vessel = await vessel_factory("--reply-delay", "0.5")
    llm = HearingLLM({}, "It was muted before I could read it.")
    turn = asyncio.create_task(vessel.turn(llm))
    await _until(lambda: len(vessel.events.listening()) == 2, "the capture to end")  # `captured` is in; the reply is half a second away
    time.sleep(1.5)  # holds the loop on purpose: the worker replies and ends meanwhile, and the listener's reader queues both lines
    asyncio.get_running_loop().call_soon(vessel.runtime.hearing_control.set_muted, vessel.agent_id, True)  # behind the reply's line
    await asyncio.wait_for(turn, HANG_GUARD_S)

    [call] = vessel.registry.calls
    assert call.result.output == _not_listened("muted_while_listening", hearing="muted", input_read=True) and call.result.error is None
    assert "phrases" not in call.result.output and "window" not in call.result.output  # the reply was in, and none of it reached her
    [proc] = _spawns
    assert proc.wait(timeout=HANG_GUARD_S) == 0  # premise: the worker sent its reply and ended on its own; nothing killed it
    assert [(row["listening"], row["ended_by"]) for row in vessel.events.listening()] == [(True, None), (False, "phrase_end")]
    assert _hearing_events(vessel)[-1] is EventType.HEARING_MUTE_CHANGED
    entry = _agent_entry(await get_hearing_state(runtime=vessel.runtime))
    assert (entry["hearing"], entry["listening"]) == ("muted", False)
