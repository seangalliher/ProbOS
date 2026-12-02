"""AD-1378 S2 (#1935), L5b: the lesson loop, end to end (contract sections 12 and 16; D7, D9, D13, D18, D20, D21; A52, A62, A65).

The Captain's side is real: the lessons router and S1's hearing router behind the crew-scope token over an ASGI transport, and the
chat route (``agent_chat``, the bus and the counselor). Her side is real too: the executor offers ``listen_to_sound`` and
``play_synth_phrase``, the agentic loop calls them, and they reach the lesson service, the recording store, the practice record
service and the Ship's Records store through the shipped wiring (``_wire_creative_expression``, ``_wire_music``,
``_wire_audio_floor`` and ``_wire_lessons``). What stands in is the model (``LessonLLM``, scripted), the two worker processes (the
stand-ins ``fake_hearing_worker.py``, which replies with Twinkle phrase 1 and writes a short WAV, and ``fake_musichost_worker.py``,
which writes one for each play) and the runtime harness, a ``SimpleNamespace`` the shipped functions fill in. The assertions read
what was written (``lesson.json``, the sidecars and WAVs, the take records and the published lesson entry) and what the routes
answer; where a test is about what she was told, they read her tools' results and the definitions she was offered.
"""

from __future__ import annotations

import asyncio
import gc
import hashlib
import json
import subprocess
import threading
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from probos.audio.hearing import listener as listener_module
from probos.audio.hearing.features import segment
from probos.audio.hearing.listener import HearingListener, ListenOutcome
from probos.audio.hearing.protocol import ListenReply, decode_line
from probos.audio.recordings import IO_THREAD_PREFIX
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import AuthConfig, RecordsConfig
from probos.events import EventType
from probos.knowledge.records_store import RecordsStore
from probos.routers import hearing as hearing_routes
from probos.routers import lessons as lessons_routes
from probos.skills.violin.lesson_state import NEXT_SENTENCES
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.tools.hearing_tool import HEARING_MUTED_NOTE, HEARING_TOOL_ID
from probos.tools.lesson_port import LESSON_OPEN_NOTE, LESSON_PAUSED_NOTE
from probos.tools.synth_phrase_tool import SYNTH_TOOL_ID
from tests.test_ad1378_s0_e2e import STEP_S, RecordingRegistry, RouteOntology, ScriptedLLM, _Response
from tests.test_ad1378_s0_synth_tool import HANG_GUARD_S, REPO, music_config, record_of, workers  # noqa: F401  (``workers`` is a fixture)
from tests.test_ad1378_s1_e2e import HearingVessel, _spawns, _until  # noqa: F401  (``_spawns`` is an autouse fixture)
from tests.test_ad1378_s1_hearing_tool import FAKE, PYTHON, _Events

TOKEN = "lessons-e2e-token"
LABEL = "Twinkle, phrase 1"
PHRASE_KEY = "twinkle-phrase-1"
TIMELINE = "5c1d7e90-0000-4000-8000-0000000000a1"
TWINKLE = REPO / "tests" / "fixtures" / "ad1378_s2_twinkle_reply.json"
LAUNCHER = "lesson-worker.py"
HEARD = [69, 69, 76, 76, 78, 78, 76]  # A4 A4 E5 E5 F#5 F#5 E5: Suzuki's phrase 1 in A, as the fixture is heard
RIGHT = ("A4", "A4", "E5", "E5", "F#5", "F#5", "E5")
WRONG_AT = ((0, "B4"), (2, "D5"), (4, "G5"))  # the first one, two or three of these replace right notes in a wrong take
CAPTAIN = ("Ezri, listen to the phrase.", "Your turn: play it back.", "Now listen to the correction.", "Play it again, with the correction.")
TIMING = pytest.mark.process_timing(
    reason="AD-1378 S2 (#1935): the stand-in workers must start and answer inside the listener's 45 s deadline (DEFAULT_MAX_SECONDS 15 s plus "
    "ANALYSIS_MARGIN_S 30 s) and each chat turn inside the route's 60 s bus timeout; in the test that mutes, the listener's deadline is moved "
    "beyond the worker's 120 s hold, so only the mute's stop, or a cancellation of the turn, ends the worker before the hold runs out, and the "
    "worker must reach its hold and exit inside the 30 s HANG_GUARD_S."
)


# --------------------------------------------------------------------------- #
# Her side: the model, her phrase, the listener
# --------------------------------------------------------------------------- #
class LessonLLM(ScriptedLLM):
    """The model: each step is ``("listen", arguments)`` (a ``listen_to_sound`` call), ``("play", arguments)`` (a ``play_synth_phrase``
    call) or the text of an answer."""

    TOOLS = {"listen": HEARING_TOOL_ID, "play": SYNTH_TOOL_ID}

    def __init__(self, *steps: tuple[str, dict[str, Any]] | str) -> None:
        super().__init__()
        self.steps = list(steps)  # type: ignore[assignment]

    async def complete(self, request: Any, **_kwargs: Any) -> _Response:
        self.requests.append(request)
        step = self.steps.pop(0)
        if isinstance(step, tuple):
            kind, arguments = step
            call = ToolCallRequest(id=f"call-{len(self.requests)}", name=self.TOOLS[kind], arguments=arguments)
            return _Response([TextBlock(text="One moment."), ToolUseBlock(tool_call=call)], "One moment.")
        return _Response([TextBlock(text=step)], step)

    def description(self, index: int, tool_id: str) -> str:
        """The description of ``tool_id`` as the model request ``index`` offered it."""
        [definition] = [d for d in self.requests[index].tools or [] if (d.get("function") or {}).get("name") == tool_id]
        return str(definition["function"]["description"])


def twinkle(wrong: int = 0) -> dict[str, Any]:
    """The arguments of her ``play_synth_phrase``: Twinkle phrase 1 in A at 120 bpm, with the first ``wrong`` of ``WRONG_AT`` in place
    of the right notes."""
    pitches = list(RIGHT)
    for position, pitch in WRONG_AT[:wrong]:
        pitches[position] = pitch
    notes: list[dict[str, Any]] = []
    beat = 0
    for pitch, beats in zip(pitches, (1, 1, 1, 1, 1, 1, 2), strict=True):
        notes.append({"pitch": pitch, "beat": beat, "beats": beats})
        beat += beats
    return {"tempo_bpm": 120, "key": "A major", "count_in_beats": 2, "notes": notes}


def round_steps(wrong: int = 1) -> list[tuple[str, dict[str, Any]] | str]:
    """Her side of one round: the phrase is listened to, played back with ``wrong`` wrong notes, the correction is listened to and
    the phrase is played again, every note right."""
    return [
        ("listen", {}), "I measured the phrase.", ("play", twinkle(wrong)), "I played it back.",
        ("listen", {}), "I measured the correction.", ("play", twinkle(0)), "I played it with the correction.",
    ]


def _write_launcher(launcher: Path, frames: Path, options: tuple[str, ...]) -> None:
    """Write the launcher the listener starts each worker through: it hands the stand-in worker ``options`` and ``--frames <frames>``.
    S1's ``_stand_in_listener`` (tests/test_ad1378_s1_e2e.py:57-72) cannot serve: it appends ``--frames <open-A>`` after the caller's
    options (:64), and the stand-in's argparse keeps the last ``--frames`` (tests/fixtures/fake_hearing_worker.py:104), so a
    ``--frames`` given through it is overridden. The pattern is the same, with one ``--frames``. The listener starts a new worker for
    every listen and reads the launcher when it does, so a rewrite gives the next worker other options."""
    launcher.write_text(
        "import runpy, sys\n"
        f"sys.argv[1:1] = {[*options, '--frames', str(frames)]!r}\n"
        f"runpy.run_path({str(FAKE)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )


class _ObservedListener(HearingListener):
    """The real listener, which also keeps what each of its listens returned, in order, as ``(status, ended_by)`` of the outcome: a listen
    that is cancelled raises, so nothing is kept for it. ``listen`` takes and passes on whatever the tool gives it."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.outcomes: list[tuple[str, str | None]] = []

    async def listen(self, **kwargs: Any) -> ListenOutcome:
        outcome = await super().listen(**kwargs)
        self.outcomes.append((outcome.status, outcome.ended_by))
        return outcome


def _lesson_listener(tmp_path: Path, frames: Path) -> _ObservedListener:
    """The real listener over the stand-in worker, whose reply is ``frames``, started through the launcher ``_write_launcher`` writes, with
    ``--write-wav``. It is observed: ``outcomes`` keeps ``(status, ended_by)`` of what each of its listens returned."""
    launcher = tmp_path / LAUNCHER
    _write_launcher(launcher, frames, ("--write-wav",))
    return _ObservedListener(python_path=PYTHON, profile_path=str(tmp_path / "hearing.json"), worker_script=str(launcher))


# --------------------------------------------------------------------------- #
# The vessel: music, hearing and lessons on one runtime, and the Captain's routes
# --------------------------------------------------------------------------- #
class _LessonOntology(RouteOntology):
    """The route's ontology, which also tells the vessel's instance id: the timeline a lesson is attributed to (D21)."""

    def __init__(self, instance_id: str) -> None:
        self.instance_id = instance_id

    def get_vessel_identity(self) -> SimpleNamespace:
        return SimpleNamespace(instance_id=self.instance_id)


class LessonVessel(HearingVessel):
    """S1's vessel (the chat route, the bus, the counselor, the executor, the crew profile store) with S0's music config merged into
    it, lessons enabled, and the lessons and hearing routers mounted behind the crew-scope token. The shipped ``_wire_*`` functions
    build the practice record service, the audio floor, the recording store and the lesson service; the music client's worker and the
    hearing listener's are then the stand-ins."""

    plays: Path
    records_root: Path
    data_dir: Path
    launcher: Path
    ontology: _LessonOntology
    app: FastAPI
    client: httpx.AsyncClient
    runtimes: list[SimpleNamespace]

    @classmethod
    async def assemble(cls, tmp_path: Path, workers: Any) -> LessonVessel:  # type: ignore[override]
        vessel = await super().assemble(tmp_path)
        assert isinstance(vessel, cls)
        runtime = vessel.runtime
        config = runtime.config
        config.music = music_config().music
        config.lessons.enabled = True
        config.lessons.crew_allowlist = ["counselor"]
        config.auth = AuthConfig(crew_scope_token=TOKEN)
        vessel.ontology = _LessonOntology(TIMELINE)
        runtime.ontology = vessel.ontology
        vessel.data_dir = tmp_path / "data"
        vessel.records_root = tmp_path / "ship-records"
        vessel.plays = tmp_path / "plays.jsonl"
        vessel.launcher = tmp_path / LAUNCHER
        runtime.data_dir = vessel.data_dir
        runtime.records_store = RecordsStore(RecordsConfig(repo_path=str(vessel.records_root), auto_commit=False))
        assert finalize_module._wire_creative_expression(runtime=runtime, config=config) is True
        assert finalize_module._wire_music(runtime=runtime, config=config) is True
        runtime.music_host.close()  # the unstarted client the wiring built; the stand-in's client takes its place
        runtime.music_host = workers("--write-wav", "--record", str(vessel.plays))
        runtime.hearing_listener.close()  # S1's stand-in listener, which replies with an open A
        runtime.hearing_listener = _lesson_listener(tmp_path, TWINKLE)
        assert finalize_module._wire_audio_floor(runtime=runtime, config=config) is True
        assert await finalize_module._wire_lessons(runtime=runtime, config=config) is True
        vessel.app = FastAPI()
        vessel.app.include_router(hearing_routes.router)
        vessel.app.include_router(lessons_routes.router)
        vessel.app.state.runtime = runtime
        vessel.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=vessel.app), base_url="http://test", headers={"Authorization": f"Bearer {TOKEN}"}
        )
        vessel.runtimes = [runtime]
        return vessel

    async def connect(self, llm: Any) -> Any:
        agent = await super().connect(llm)
        self.runtime.ontology = self.ontology  # ``connect`` installs the route's own ontology, which cannot name the instance id
        return agent

    def listen_with(self, *options: str) -> None:
        """Give the workers the listener starts from now on ``options``, with ``--write-wav``, by rewriting the launcher. A worker that is
        already running keeps the options it was started with, and the rewrite is asserted to happen while no listen is in flight."""
        assert not self.runtime.hearing_listener.listening
        _write_launcher(self.launcher, TWINKLE, ("--write-wav", *options))

    async def restart(self) -> SimpleNamespace:
        """What the next boot does with lessons: the stop (which writes nothing, D18), then a second runtime over the same directories,
        given its own Ship's Records store, practice record service, audio floor, recording store and lesson service by the shipped
        functions (``_wire_creative_expression``, ``_wire_music``, ``_wire_audio_floor``, ``_wire_lessons``), whose boot reconcile
        settles what the first left, and a new tool registry, so that her tools are registered again, bound to it. It becomes the
        vessel's runtime and the routes', and the vessel forgets its model: the bus and the agent the last ``connect`` built belong to the
        runtime this one replaces, so the next chat connects again whatever model it is given. Its music host and hearing listener are the
        first runtime's stand-ins."""
        shutdown_module._close_lessons(self.runtime)
        events = _Events()
        registry = RecordingRegistry()
        second = SimpleNamespace(**{**vars(self.runtime), "emit_event": events, "tool_registry": registry})
        config = second.config
        second.records_store = RecordsStore(RecordsConfig(repo_path=str(self.records_root), auto_commit=False))
        assert finalize_module._wire_creative_expression(runtime=second, config=config) is True
        assert finalize_module._wire_music(runtime=second, config=config) is True
        second.music_host.close()  # the unstarted client the wiring built; the first runtime's stand-in takes its place
        second.music_host = self.runtimes[0].music_host
        assert finalize_module._wire_audio_floor(runtime=second, config=config) is True
        assert await finalize_module._wire_lessons(runtime=second, config=config) is True
        self.events = events
        self.registry = registry
        self.llm = None
        self.runtime = second
        self.app.state.runtime = second
        self.runtimes.append(second)
        return second

    async def close(self) -> None:
        """Every runtime's recording store, then hearing; the ``workers`` fixture closes the music client."""
        await self.client.aclose()
        for runtime in self.runtimes:
            shutdown_module._close_lessons(runtime)
        shutdown_module._close_hearing(self.runtimes[0])
        self.profiles.close()
        gc.collect()  # ChatThreadStore has no close(): its connections close when collected, and Windows keeps threads.db locked until then


@pytest.fixture
async def lesson_vessel(tmp_path: Path, workers: Any) -> Any:
    """Builds lesson vessels (``where`` is the directory of a second one in the same test) and closes them at teardown, before the
    ``workers`` fixture closes the music clients. No recording-store I/O thread is left once every vessel is closed."""
    built: list[LessonVessel] = []

    async def make(*, where: Path | None = None) -> LessonVessel:
        vessel = await LessonVessel.assemble(tmp_path if where is None else where, workers)
        built.append(vessel)
        return vessel

    yield make
    for vessel in built:
        await vessel.close()
    for thread in [t for t in threading.enumerate() if t.name.startswith(IO_THREAD_PREFIX)]:
        thread.join(timeout=HANG_GUARD_S)
    assert [t.name for t in threading.enumerate() if t.name.startswith(IO_THREAD_PREFIX)] == []


@pytest.fixture(autouse=True)
def _every_worker_exits(_spawns: list[subprocess.Popen[bytes]]) -> Any:
    """Torn down after the vessels and the music clients: every process the test started has exited by then."""
    yield
    for proc in _spawns:
        proc.wait(timeout=HANG_GUARD_S)


# --------------------------------------------------------------------------- #
# The Captain's side, and reading what was written
# --------------------------------------------------------------------------- #
async def _start(vessel: LessonVessel, *, retention: bool = False) -> dict[str, Any]:
    """The Captain's start through the route, which must be accepted: the snapshot with ``start_check``."""
    answer = await vessel.client.post(
        f"/api/lessons/{vessel.agent_id}/start",
        json={"thread_id": vessel.thread_id, "phrase_label": LABEL, "retention_check": retention},
    )
    assert answer.status_code == 200, answer.text
    return answer.json()


async def _action(vessel: LessonVessel, lesson_id: str, action: str) -> dict[str, Any]:
    """``next-round``, ``skip-retention`` or ``end`` through the route as the HXI posts it: no body and no content type."""
    answer = await vessel.client.post(f"/api/lessons/{lesson_id}/{action}")
    assert answer.status_code == 200, answer.text
    return answer.json()


async def _get(vessel: LessonVessel, path: str, **query: Any) -> Any:
    answer = await vessel.client.get(path, params=query)
    assert answer.status_code == 200, (path, answer.text)
    return answer.json()


async def _progress(vessel: LessonVessel, *, timeline: str = "current") -> Any:
    return await _get(vessel, "/api/lessons/progress", agent_id=vessel.agent_id, phrase_key=PHRASE_KEY, timeline=timeline)


async def _tick() -> None:
    """Let the clock pass ``STEP_S``, the gap S0's e2e leaves between the steps that decide a verdict window (over six ticks of the
    15.6 ms clock)."""
    until = time.time() + STEP_S
    await _until(lambda: time.time() >= until, "the clock to pass the verdict window's tick")


def _stamp(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, timezone.utc).strftime("%Y%m%dT%H%M%SZ")


async def _past_the_second_of(lesson_id: str) -> None:
    """Lesson ids, ``started_at`` and the store's stamps keep whole seconds, and progress orders lessons by them: wait for the clock to
    leave the last lesson's second, so that the next lesson is never ordered by its random id."""
    stamp = lesson_id.removeprefix("lesson-")[:16]
    await _until(lambda: _stamp(time.time()) > stamp, "the clock to pass the last lesson's second")


async def _practise(vessel: LessonVessel, wrong: int) -> str:
    """One short lesson through the route and the real tools: it starts, the phrase is listened to, an attempt is played with ``wrong``
    wrong notes, and the Captain ends it. The lesson's id."""
    lesson_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(("listen", {}), "I measured the phrase.", ("play", twinkle(wrong)), "I played it back.")
    await vessel.chat(llm, CAPTAIN[0])
    await vessel.chat(llm, CAPTAIN[1])
    await _action(vessel, lesson_id, "end")
    return lesson_id


def _root(vessel: LessonVessel) -> Path:
    return vessel.data_dir / vessel.runtime.config.lessons.recordings_dir


def _lesson(vessel: LessonVessel, lesson_id: str) -> dict[str, Any]:
    """``lesson.json`` as it is on disk: the lesson's authority (D21)."""
    return json.loads((_root(vessel) / lesson_id / "lesson.json").read_text(encoding="utf-8"))


def _sidecar(vessel: LessonVessel, lesson_id: str, recording_id: str) -> dict[str, Any]:
    return json.loads((_root(vessel) / lesson_id / f"{recording_id}.json").read_text(encoding="utf-8"))


def _files(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


def _marks(timeline: Path) -> list[str]:
    """The steps the stand-in worker has marked in its ``--timeline`` file, in order: only its complete lines, and none while the file
    does not exist."""
    if not timeline.exists():
        return []
    return [json.loads(line)["name"] for line in timeline.read_text(encoding="utf-8").split("\n")[:-1]]


def _local_date(stamp: str) -> str:
    """The local date of an ISO-8601 ``Z`` stamp, as the lesson service renders a date in a note or in what it tells her."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().date().isoformat()


def _take(vessel: LessonVessel, path: str) -> dict[str, Any]:
    """The take record in Ship's Records at ``path``: its json block."""
    return vessel.entry(path)[1]


def _changes(vessel: LessonVessel) -> list[dict[str, Any]]:
    return [data for event, data in vessel.events.rows if event is EventType.LESSON_CHANGED]


def _kept(vessel: LessonVessel, lesson_id: str, ref: dict[str, Any], *, round_: int, beat: str, kind: str, channels: int) -> None:
    """A kept recording as the lesson's ref names it: the WAV is on disk (24-bit PCM), the sidecar's figures are the file's, the ref's and
    the beat's, and its lineage is this vessel's timeline and the lesson's agent (D21)."""
    recording_id = ref["recording_id"]
    wav = _root(vessel) / lesson_id / f"{recording_id}.wav"
    sidecar = _sidecar(vessel, lesson_id, recording_id)
    assert ref["status"] == "kept" and ref["kind"] == kind
    assert (sidecar["lesson_id"], sidecar["round"], sidecar["beat"], sidecar["kind"]) == (lesson_id, round_, beat, kind)
    assert (sidecar["timeline_id"], sidecar["agent_id"]) == (TIMELINE, _lesson(vessel, lesson_id)["agent_id"]) == (TIMELINE, vessel.agent_id)
    assert sidecar["removed_by_captain_at"] is None
    assert wav.is_file() and sidecar["bytes"] == wav.stat().st_size
    assert sidecar["sha256"] == hashlib.sha256(wav.read_bytes()).hexdigest() == ref["sha256"]
    assert ref["seconds"] == sidecar["seconds"]
    with wave.open(str(wav), "rb") as audio:
        assert (audio.getsampwidth(), audio.getnchannels()) == (3, channels)


# --------------------------------------------------------------------------- #
# The fixture
# --------------------------------------------------------------------------- #
def test_twinkle_fixture_is_heard_as_seven_notes() -> None:
    """S1's own analysis hears the fixture as Twinkle phrase 1 in A: the reply goes through the protocol's decoder and ``segment``
    with the reply's own gate, as ``listen_to_sound`` reads a worker's reply."""
    reply = json.loads(TWINKLE.read_text(encoding="utf-8"))
    request_id = "0123456789abcdef0123456789abcdef"
    decoded = decode_line(json.dumps({"v": 1, "id": request_id, **reply}), request_id)
    assert isinstance(decoded, ListenReply)
    phrases = segment(decoded.frames, decoded.onsets_s, gate_dbfs=decoded.window.gate_dbfs)
    assert len(phrases) == 1
    assert [note.midi for note in phrases[0].notes] == HEARD
    assert [note.note for note in phrases[0].notes] == list(RIGHT)
    assert all(abs(note.cents) < 1 for note in phrases[0].notes)


# --------------------------------------------------------------------------- #
# The lesson
# --------------------------------------------------------------------------- #
@TIMING
async def test_e2e_one_full_lesson_on_twinkle_phrase_one(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    lesson_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(*round_steps(1), ("listen", {}), "I measured the phrase again.", ("play", twinkle(0)), "I played it back again.")

    for words in CAPTAIN:
        await _tick()  # the Captain pauses between his words, as S0's e2e does where a verdict window's edges are decided
        await vessel.chat(llm, words)
    calls = vessel.registry.calls
    assert [call.tool_id for call in calls] == [HEARING_TOOL_ID, SYNTH_TOOL_ID, HEARING_TOOL_ID, SYNTH_TOOL_ID]
    assert all(call.result.error is None and call.result.output["lesson"]["recorded"] is True for call in calls)
    assert [call.result.output["lesson"]["next"] for call in calls] == [
        NEXT_SENTENCES["awaiting_attempt"], NEXT_SENTENCES["awaiting_model"], NEXT_SENTENCES["awaiting_retry"], NEXT_SENTENCES["awaiting_phrase"],
    ]  # the sentence each result tells her comes next

    await _tick()
    said = vessel.say("captain", "Lovely.")  # the Captain's words after her retry
    await _tick()
    moved = await _action(vessel, lesson_id, "next-round")  # the retry completed round 1 and opened round 2: this closes that empty round
    assert (moved["state"], moved["round"]) == ("awaiting_phrase", 3)
    await _tick()
    await vessel.chat(llm, "Ezri, listen to the phrase again.")
    await _tick()
    await vessel.chat(llm, "Your turn.")  # her next take: S0 binds the retry's verdict at this request (A62)
    ended = await _action(vessel, lesson_id, "end")
    assert (ended["status"], ended["ended_by"]) == ("closed", "captain")
    assert _changes(vessel)[-1]["status"] == "closed" and _changes(vessel)[-1]["lesson_id"] == lesson_id

    lesson = _lesson(vessel, lesson_id)
    assert (lesson["status"], lesson["state"], lesson["ended_by"], lesson["timeline_id"]) == ("closed", "closed", "captain", TIMELINE)
    first, skipped, third = lesson["rounds"]
    assert (first["round"], first["completed"], first["closed_by"]) == (1, True, "retry")
    assert (skipped["round"], skipped["completed"], skipped["closed_by"]) == (2, False, "captain")
    assert (third["round"], third["closed_by"]) == (3, "lesson_end")

    assert [note["midi"] for note in first["phrase"]["heard"]] == HEARD
    assert first["attempt"]["measured"]["stats"]["note_errors"] == 1
    assert first["model"]["attempt_vs_model"]["stats"]["note_errors"] == 1
    assert first["retry"]["measured"]["stats"]["note_errors"] == 0
    wanted = (("phrase", "captain_instrument", 1), ("attempt", "agent_synth", 2), ("model", "captain_instrument", 1), ("retry", "agent_synth", 2))
    for beat, kind, channels in wanted:  # round 1's four refs are committed, each with its WAV
        _kept(vessel, lesson_id, first[beat]["recording"], round_=1, beat=beat, kind=kind, channels=channels)

    for block, beat, round_ in ((first["attempt"], "attempt", 1), (first["retry"], "retry", 1), (third["attempt"], "attempt", 3)):
        take = _take(vessel, block["record"])
        assert take["take_id"] == block["take_id"]
        assert take["round"] == {"lesson_id": lesson_id, "round": round_, "beat": beat}
        assert take["session"] == lesson_id
        assert take["measured"] == block["measured"]
        assert take["recording"] == block["recording"]

    assert first["verdict"] == {"take_id": first["retry"]["take_id"], "status": "bound"}  # the lesson record says it is bound...
    verdict = _take(vessel, first["retry"]["record"])["verdict"]  # ...and the take record keeps the Captain's words, verbatim
    assert (verdict["status"], verdict["source"]) == ("bound", "captain_chat")
    assert [(message["id"], message["text"]) for message in verdict["messages"]][0] == (said.id, "Lovely.")
    remarks = _take(vessel, first["attempt"]["record"])["verdict"]["messages"]  # D13: the attempt's words are his correction
    assert [message["text"] for message in remarks] == [CAPTAIN[2], CAPTAIN[3]]
    [entry] = (vessel.records_root / "creative" / "Ezri").glob("music-lesson-*.md")
    assert record_of(entry.read_text(encoding="utf-8")) == lesson  # the readable publication says what lesson.json says


@TIMING
async def test_e2e_three_sessions_show_whether_errors_fell(lesson_vessel: Any, tmp_path: Path) -> None:
    for errors, direction in (((3, 2, 1), "fell"), ((1, 1, 1), "unchanged")):
        where = tmp_path if direction == "fell" else tmp_path / "second"
        where.mkdir(exist_ok=True)
        vessel = await lesson_vessel(where=where)
        lessons: list[str] = []
        for wrong in errors:
            if lessons:
                await _past_the_second_of(lessons[-1])
            lessons.append(await _practise(vessel, wrong))
        answer = await _progress(vessel)
        assert [row["lesson_id"] for row in answer["rows"]] == lessons
        assert [row["first_attempt"]["note_errors"] for row in answer["rows"]] == list(errors)
        assert answer["direction"]["note_errors"] == direction


@TIMING
async def test_e2e_delete_then_progress_unchanged(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    lesson_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(*round_steps(1))
    for words in CAPTAIN:
        await vessel.chat(llm, words)
    await _action(vessel, lesson_id, "end")
    first = _lesson(vessel, lesson_id)["rounds"][0]
    refs = {beat: first[beat]["recording"] for beat in ("phrase", "attempt", "model", "retry")}
    ids = [ref["recording_id"] for ref in refs.values()]
    before = {rid: _sidecar(vessel, lesson_id, rid) for rid in ids}
    wavs = [_root(vessel) / lesson_id / f"{rid}.wav" for rid in ids]
    assert all(wav.is_file() for wav in wavs) and all(sidecar["removed_by_captain_at"] is None for sidecar in before.values())  # premise
    progress_before = await _progress(vessel)
    assert progress_before["rows"][0]["first_attempt"]["note_errors"] == 1  # premise: there is a figure to keep

    removed = await vessel.client.post("/api/lessons/recordings/delete", json={"recording_ids": ids, "confirmed": True})
    assert removed.status_code == 200, removed.text
    assert removed.json() == {"results": {rid: "removed" for rid in ids}}

    assert not any(wav.exists() for wav in wavs)  # the audio is gone...
    for rid, was in before.items():  # ...and each sidecar is tombstoned with its figures
        now = _sidecar(vessel, lesson_id, rid)
        assert isinstance(now["removed_by_captain_at"], str) and not now["pending_unlink"]
        assert {key: now[key] for key in ("sha256", "bytes", "seconds", "frames", "kind", "beat", "round")} == {
            key: was[key] for key in ("sha256", "bytes", "seconds", "frames", "kind", "beat", "round")
        }
    removed_on = _local_date(_sidecar(vessel, lesson_id, ids[0])["removed_by_captain_at"])
    note = f"removed by the Captain on {removed_on}"
    after = _lesson(vessel, lesson_id)["rounds"][0]
    for beat, ref in refs.items():  # lesson.json says so, and keeps the figures
        marked = after[beat]["recording"]
        assert (marked["status"], marked["removed_note"]) == ("removed", note)
        assert (marked["sha256"], marked["seconds"], marked["kind"]) == (ref["sha256"], ref["seconds"], ref["kind"])
    assert after["attempt"]["measured"] == first["attempt"]["measured"] and after["retry"]["measured"] == first["retry"]["measured"]
    for beat in ("attempt", "retry"):  # A65: the take record shows the removal too
        shown = _take(vessel, first[beat]["record"])["recording"]
        assert (shown["status"], shown["removed_note"], shown["recording_id"]) == ("removed", note, refs[beat]["recording_id"])
        assert shown["sha256"] == refs[beat]["sha256"]
    assert await _progress(vessel) == progress_before  # the progress is what it was

    listed = {entry["recording_id"]: entry["status"] for group in (await _get(vessel, "/api/lessons/recordings"))["lessons"] for entry in group["recordings"]}
    assert listed == {rid: "removed" for rid in ids}
    for rid in ids:
        assert (await vessel.client.get(f"/api/lessons/recordings/{rid}/audio")).status_code == 410
    announced = [data for event, data in vessel.events.rows if event is EventType.LESSON_RECORDINGS_REMOVED]
    assert [(sorted(data["recording_ids"]), data["lesson_ids"]) for data in announced] == [(sorted(ids), [lesson_id])]

    again = await vessel.client.post("/api/lessons/recordings/delete", json={"recording_ids": ids, "confirmed": True})
    assert again.json() == {"results": {rid: "already_removed" for rid in ids}}
    assert len([1 for event, _data in vessel.events.rows if event is EventType.LESSON_RECORDINGS_REMOVED]) == 1  # nothing more to announce

    # Ending the lesson did not close the retry's verdict window, so its take record is still pending. Her next take binds the verdict,
    # which writes the record again, and that write must carry the removal too (A65). The lesson is over, so the take is S0's plain one.
    retry_record = first["retry"]["record"]
    assert _take(vessel, retry_record)["verdict"]["status"] == "pending"  # premise: the later write has not happened
    await _tick()
    await vessel.chat(LessonLLM(("play", twinkle(0)), "I played it once more."), "Play it once more.")
    [call] = vessel.registry.calls[-1:]
    assert call.tool_id == SYNTH_TOOL_ID and call.result.output["status"] == "played" and "lesson" not in call.result.output  # premise
    bound = _take(vessel, retry_record)
    assert bound["verdict"]["status"] == "bound"  # the later write happened: the Captain's request is the retry's verdict
    assert [message["text"] for message in bound["verdict"]["messages"]] == ["Play it once more."]
    shown = bound["recording"]
    assert (shown["status"], shown["removed_note"], shown["recording_id"], shown["sha256"]) == (
        "removed", note, refs["retry"]["recording_id"], refs["retry"]["sha256"]
    )
    assert not any(wav.exists() for wav in wavs)
    assert await _progress(vessel) == progress_before


@TIMING
async def test_e2e_retention_check_next_lesson(lesson_vessel: Any) -> None:
    vessel = await lesson_vessel()
    first_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(("listen", {}), "I measured the phrase.", ("play", twinkle(1)), "I played it back.", ("listen", {}), "I measured the correction.")
    for words in CAPTAIN[:3]:
        await vessel.chat(llm, words)
    await _action(vessel, first_id, "end")
    heard_model = _lesson(vessel, first_id)["rounds"][0]["model"]
    assert heard_model["recording"]["status"] == "kept"  # premise: the first lesson has a model to check against
    await _past_the_second_of(first_id)

    started = await _start(vessel, retention=True)
    second_id = started["lesson_id"]
    assert (started["state"], started["round"]) == ("retention_check", 0)
    llm = LessonLLM(("play", twinkle(1)), "I played it from memory.")
    await vessel.chat(llm, "Ezri, play it from memory.")
    [call] = vessel.registry.calls[-1:]
    assert call.tool_id == SYNTH_TOOL_ID and call.result.error is None and call.result.output["lesson"]["recorded"] is True

    snapshot = (await _get(vessel, "/api/lessons/status"))["lesson"]
    assert (snapshot["lesson_id"], snapshot["state"], snapshot["round"]) == (second_id, "awaiting_phrase", 1)
    retention = _lesson(vessel, second_id)["retention"]
    assert (retention["status"], retention["previous_lesson_id"]) == ("measured", first_id)
    assert retention["measured"]["against"] == {"lesson_id": first_id, "round": 1, "beat": "model", "listen_id": heard_model["listen_id"]}
    assert retention["measured"]["stats"]["note_errors"] == 1
    assert _take(vessel, retention["record"])["round"] == {"lesson_id": second_id, "round": 0, "beat": "retention"}
    rows = (await _progress(vessel))["rows"]
    assert [row["lesson_id"] for row in rows] == [first_id, second_id]
    assert rows[0]["retention"] is None and rows[1]["retention"] is not None and rows[1]["retention"]["note_errors"] == 1


@TIMING
async def test_e2e_mute_mid_lesson_records_nothing_then_resumes(
    lesson_vessel: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, _spawns: list[subprocess.Popen[bytes]]
) -> None:
    vessel = await lesson_vessel()
    lesson_id = (await _start(vessel))["lesson_id"]
    llm = LessonLLM(
        ("listen", {}), "I measured the phrase.",
        ("play", twinkle(1)), "I played it back.",
        ("listen", {}), "Hearing was muted, so nothing was measured.",
        ("play", twinkle(0)), "The lesson is paused, so I did not play.",
        ("listen", {}), "I measured the correction.",
    )
    await vessel.chat(llm, CAPTAIN[0])
    await vessel.chat(llm, CAPTAIN[1])
    assert llm.description(0, SYNTH_TOOL_ID).endswith(LESSON_OPEN_NOTE)  # premise: while the lesson runs unmuted, the offer says it is open
    directory = _root(vessel) / lesson_id
    [round_one] = _lesson(vessel, lesson_id)["rounds"]
    kept = {round_one["phrase"]["recording"]["recording_id"], round_one["attempt"]["recording"]["recording_id"]}
    two_beats = sorted(["lesson.json", *(f"{rid}{suffix}" for rid in kept for suffix in (".wav", ".json"))])
    assert _files(directory) == two_beats

    # Beat 3: the Captain plays the correction and mutes while she listens. The worker the listener starts for this beat holds its capture
    # open for 120 s and marks its steps in ``timeline``; for this beat the listener's deadline is moved beyond that hold (the patched
    # ``ANALYSIS_MARGIN_S``), so only the mute's stop, or a cancellation of the turn, ends the worker before the hold runs out, and the
    # listener's own outcome (``_ObservedListener``) shows which: a mute is ``("muted", "muted")``, a cancelled listen leaves none. The test
    # waits for the hold to begin instead of aiming at a moment.
    timeline = tmp_path / "muted-worker.jsonl"
    vessel.listen_with("--hold", "120", "--timeline", str(timeline))
    with monkeypatch.context() as patched:
        patched.setattr(listener_module, "ANALYSIS_MARGIN_S", 600.0)  # ``_listen`` reads it each time it runs: set before the turn starts
        turn = asyncio.create_task(vessel.chat(llm, CAPTAIN[2]))
        await _until(
            lambda: len([row for row in vessel.events.listening() if row["listening"]]) == 2 and "hold_began_at" in _marks(timeline),
            "the third beat's worker to begin its hold",
        )
        muted = await vessel.client.post(f"/api/hearing/{vessel.agent_id}/mute")
        assert muted.status_code == 200 and muted.json()["muted"] is True
        # A mute that did not stop the worker leaves this turn waiting: the test fails here at the guard, at the timeline below if the hold
        # ran out and the worker went on to its capture, or at the listener's outcomes below if the turn was cancelled instead.
        await asyncio.wait_for(turn, HANG_GUARD_S)
    workers_started = [proc for proc in _spawns if str(vessel.launcher) in map(str, proc.args)]
    assert len(workers_started) == 2  # beat 1's worker and the third beat's
    for proc in workers_started:
        proc.wait(timeout=HANG_GUARD_S)  # no worker is left running
    assert _marks(timeline) == ["request_at", "listening_at", "hold_began_at"]  # the muted worker began its hold and never reached the capture
    listener = vessel.runtime.hearing_listener
    # What the real listener's ``listen`` returned, not the tool's answer, the control's event or the log: beat 1 heard, the muted beat was muted.
    assert [status for status, _ended_by in listener.outcomes] == ["ok", "muted"] and listener.outcomes[-1] == ("muted", "muted")
    heard = vessel.registry.calls[2]
    assert heard.tool_id == HEARING_TOOL_ID and heard.result.error is None
    assert (heard.result.output["status"], heard.result.output["reason"]) == ("not_listened", "muted_while_listening")
    assert _files(directory) == two_beats  # nothing was recorded for the beat: no WAV, no sidecar, no marker

    asked = len(llm.requests)
    await vessel.chat(llm, "Ezri, play it for me.")
    refused = vessel.registry.calls[3]
    assert refused.tool_id == SYNTH_TOOL_ID and refused.result.error is None
    assert (refused.result.output["status"], refused.result.output["reason"]) == ("not_played", "hearing_muted")
    assert len(vessel.recorded_plays()) == 1 and _files(directory) == two_beats  # only beat 2 was ever played, and no file appeared
    assert llm.description(asked, SYNTH_TOOL_ID).endswith(LESSON_PAUSED_NOTE)  # the next model request is offered the paused note
    assert llm.description(asked, HEARING_TOOL_ID).endswith(HEARING_MUTED_NOTE + LESSON_PAUSED_NOTE)

    unmuted = await vessel.client.post(f"/api/hearing/{vessel.agent_id}/unmute")
    assert unmuted.status_code == 200 and unmuted.json()["muted"] is False
    vessel.listen_with()  # the retried listen is not held
    await vessel.chat(llm, CAPTAIN[2])  # beat 3 is retried
    assert vessel.registry.calls[4].result.output["status"] == "heard"
    assert [status for status, _ended_by in listener.outcomes] == ["ok", "muted", "ok"]  # the retried listen, under the shipped deadline, heard
    lesson = _lesson(vessel, lesson_id)
    [round_one] = lesson["rounds"]
    _kept(vessel, lesson_id, round_one["model"]["recording"], round_=1, beat="model", kind="captain_instrument", channels=1)
    assert len(_files(directory)) == len(two_beats) + 2  # and now beat 3's WAV and sidecar are there too
    [pause] = lesson["pauses"]
    assert pause["beat"] == "model" and pause["seen_by"] in ("begin_beat", "observe_muted", "complete_listen", "complete_play", "status")
    assert [(event["status"], event["beat"], event["recording"]) for event in round_one["events"]] == [("muted_while_listening", "model", None)]
    await _action(vessel, lesson_id, "end")


async def test_e2e_start_refused_while_muted(lesson_vessel: Any, _spawns: list[subprocess.Popen[bytes]]) -> None:
    vessel = await lesson_vessel()
    muted = await vessel.client.post(f"/api/hearing/{vessel.agent_id}/mute")
    assert muted.status_code == 200 and muted.json()["muted"] is True
    answer = await vessel.client.post(
        f"/api/lessons/{vessel.agent_id}/start", json={"thread_id": vessel.thread_id, "phrase_label": LABEL, "retention_check": False}
    )
    assert answer.status_code == 409, answer.text
    detail = answer.json()["detail"]
    assert detail["code"] == "hearing_muted" and "Ezri" in detail["message"]
    assert list(_root(vessel).rglob("lesson.json")) == [] and _changes(vessel) == []
    assert (await _get(vessel, "/api/lessons/status"))["lesson"] is None
    [entry] = (await _get(vessel, "/api/hearing/state"))["agents"]
    assert entry["muted"] is True and vessel.runtime.hearing_control.muted(vessel.agent_id) is True  # the refused start left it muted
    assert _spawns == []  # and nothing was started


async def test_e2e_same_model_after_a_restart_chats_through_the_new_runtime(
    lesson_vessel: Any, _spawns: list[subprocess.Popen[bytes]]
) -> None:
    """``Vessel.chat`` connects only for a model other than the last one, and the ``connect`` before a restart built the bus and the agent
    over the runtime the restart replaces: a chat after the restart, given the same model object, must still reach the new registry."""
    vessel = await lesson_vessel()
    first = vessel.registry
    refused = ("play", {"unknown_parameter": 1})  # refused for a parameter the tool never declared, before anything is started
    llm = LessonLLM(refused, "That was refused.", refused, "That was refused again.")
    await vessel.chat(llm, "Ezri, play it for me.")
    [call] = first.calls
    assert call.tool_id == SYNTH_TOOL_ID and call.result.error is not None and "unknown parameter" in call.result.error  # premise

    await vessel.restart()
    assert vessel.registry is not first and vessel.registry.calls == []  # premise: the new runtime has a registry of its own, still empty
    await vessel.chat(llm, "Ezri, play it for me.")  # the same model object

    assert [call.tool_id for call in vessel.registry.calls] == [SYNTH_TOOL_ID]  # the new runtime's registry has the call...
    assert [call.tool_id for call in first.calls] == [SYNTH_TOOL_ID]  # ...and the first has only its own
    assert _spawns == []  # no worker was started, so nothing here depends on process timing
