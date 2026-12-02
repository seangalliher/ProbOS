"""AD-1378 S2 (L4c1, #1935): the lesson hooks of ``listen_to_sound`` and ``play_synth_phrase`` (contract section 9; D7, D10, D12, D20,
D22; A38 to A42, A53, A77, A79, A80, A83, A85, A86, A97, A99, A125), and the two things both hooks share (``tools/lesson_hook.py``).

The tools run against the real ``LessonService`` over the real ``FilesystemRecordingStore``, the real ``AudioFloor`` and the real
``HearingControl``. The listener and the music host are either stand-ins that take ``record_to`` as the real ones do (and write the
file they report), or the real listener and host client over the stand-in workers (``--write-wav``, ``--write-fail``,
``--break-write``): those carry the two beats that cross every seam. Every call a tool makes of the service, the store and the floor is
noted in ``Lab.watch``, so a property ("the ticket was completed once", "the reservation was committed or discarded once") is read from
what happened, not from what the code says. A probe that finds nothing proves nothing: each negative check is made beside a case
that has the thing.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import logging
import os
import threading
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import PLAY_STATUSES, PlayOutcome, RecordingInfo
from probos.audio.floor import AudioFloor, FloorBusy, FloorGrant
from probos.audio.hearing.control import HearingControl
from probos.audio.hearing.listener import LISTEN_STATUSES, ListenOutcome
from probos.audio.hearing.protocol import RecordingWritten
from probos.audio.recordings import IO_THREAD_PREFIX, FilesystemRecordingStore, Reservation
from probos.cognitive.swe_harness.tool_call import ToolCallResult, capture_tool_result
from probos.config import LessonsConfig
from probos.crew_profile import ProfileStore
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin.lesson import PAUSE_SENTENCE, LessonService
from probos.skills.violin.lesson_state import NEXT_SENTENCES, LessonMachine
from probos.tools import hearing_tool, lesson_hook, synth_phrase_tool
from probos.tools.conversation_scope import in_conversation_thread
from probos.tools.lesson_port import LESSON_OPEN_NOTE, BeatTicket, LessonFeedback, LessonRefusal
from tests.test_ad1378_s0_practice_record import _performed
from tests.test_ad1378_s0_synth_tool import HOST_FAILED_SENTENCE, PLAYED, workers  # noqa: F401  (a fixture)
from tests.test_ad1378_s0_synth_tool import Client as SynthClient
from tests.test_ad1378_s0_synth_tool import Rig as SynthRig
from tests.test_ad1378_s1_hearing_tool import (  # noqa: F401  (made_listeners is a fixture)
    EZRI,
    OK_OPEN_A,
    TRACKS,
    _dir,
    _fake_listener,
    _not_listened,
    _phrases,
    _reply,
    _Scripted,
    _until,
    made_listeners,
)
from tests.test_ad1378_s1_hearing_tool import Rig as ListenRig
from tests.test_ad1378_s2_lesson_service import (
    BUSY,
    ELSEWHERE,
    _Callsigns,
    _heard,
    _request_of,
    _take_service,
    _write_wav,
)
from tests.test_ad1378_s2_lesson_service import _Records as Entries

LABEL = "Twinkle, phrase 1"
TIMELINE = "1a2b3c4d-0000-4000-8000-00000000000a"
GUARD_S = 30.0  # a call that never finishes fails here, long before the 180 s test timeout
LOGGER = lesson_hook.logger.name
# The attempt of the lesson: A4 then C5 (her second note a semitone above the B4 the Captain played), at 120 bpm.
PLAY_REQUEST = _request_of("A4", "C5")
SPEECH = {"utterance_id": "utterance-1", "agent_id": None, "expected_s": 30.0}  # her voice is sounding on the HXI
# What the synth tool answers a play that is refused while a listen holds the floor. Written out here so that the tool's own constant is not its own oracle.
LISTEN_RUNNING = "A listen is running, so nothing was played. Try again when it has finished."
# What the play tool logs when it releases a cancelled caller while its finish is still running (the bound elapsed, or a second cancellation).
RELEASED = "AD-1378: the caller of a cancelled lesson play was released while its finish was still running; the finish goes on"
PROCESS = pytest.mark.process_timing(
    reason="AD-1378 S2 L4c1: the real stand-in worker must start and answer inside the 30 s GUARD_S, or never be started"
)


# --------------------------------------------------------------------------- #
# The lab: the tool, the real service, the real store, the real floor, and a note of every call made of them
# --------------------------------------------------------------------------- #
@dataclass
class Watch:
    """What the tool did to the service, the store and the floor, in the order it did it."""

    reserved: list[Reservation] = field(default_factory=list)
    committed: list[Reservation] = field(default_factory=list)
    discarded: list[Reservation] = field(default_factory=list)
    tickets: list[BeatTicket] = field(default_factory=list)
    completions: list[SimpleNamespace] = field(default_factory=list)  # name, ticket, the keywords it was given, and ``answer``
    grants: list[FloorGrant] = field(default_factory=list)  # the grants her tool's own holds yielded
    inside: int = 0  # how many of her tool's own holds are entered now
    order: list[str] = field(default_factory=list)

    def clear(self) -> None:
        for item in dataclasses.fields(self):
            value = getattr(self, item.name)
            if isinstance(value, list):
                value.clear()


def _completing(watch: Watch, name: str, real: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
    async def completing(ticket: BeatTicket, **kwargs: Any) -> Any:
        record = SimpleNamespace(name=name, ticket=ticket, answer=None, inside=watch.inside, **kwargs)
        watch.completions.append(record)
        watch.order.append(f"{name}:begins")
        record.answer = await real(ticket, **kwargs)
        watch.order.append(f"{name}:ends")
        return record.answer

    return completing


def _watched(service: LessonService, store: FilesystemRecordingStore, floor: AudioFloor, agent_id: str) -> Watch:
    """Wrap, on the instances, the calls a tool makes of the service, the store and the floor, to note them."""
    watch = Watch()
    reserve, commit, discard = store.reserve, store.commit, store.discard_uncommitted
    begin, hold = service.begin_beat, floor.hold

    async def reserving(**kwargs: Any) -> Reservation:
        watch.reserved.append(await reserve(**kwargs))
        return watch.reserved[-1]

    async def committing(reservation: Reservation, **kwargs: Any) -> Any:
        watch.committed.append(reservation)
        return await commit(reservation, **kwargs)

    async def discarding(reservation: Reservation) -> Any:
        watch.discarded.append(reservation)
        return await discard(reservation)

    async def beginning(agent: str, thread: str, kind: str) -> Any:
        got = await begin(agent, thread, kind)
        if isinstance(got, BeatTicket):
            watch.tickets.append(got)
        return got

    @asynccontextmanager
    async def holding(kind: str, *, agent_id: str | None) -> Any:
        async with hold(kind, agent_id=agent_id) as grant:
            mine = agent_id == watch_agent
            if mine:
                watch.grants.append(grant)
                watch.inside += 1
            try:
                yield grant
            finally:
                if mine:
                    watch.inside -= 1

    watch_agent = agent_id
    store.reserve, store.commit, store.discard_uncommitted = reserving, committing, discarding  # type: ignore[method-assign]
    service.begin_beat = beginning  # type: ignore[method-assign]
    floor.hold = holding  # type: ignore[method-assign]
    for name in ("complete_listen", "complete_play"):
        setattr(service, name, _completing(watch, name, getattr(service, name)))
    return watch


@dataclass
class Outcome:
    result: Any  # the tool's ToolResult, or ``None`` when it raised its cancellation
    cancelled: bool  # whether it raised ``CancelledError``
    caller_cancelled: bool  # whether the caller was cancelled, or the listener's answer is one S1 raises as a cancellation


class Lab:
    """Ezri in her conversation, her tool, and the real lesson service, store, floor and mute behind it."""

    kind = ""  # "listen" or "play"

    def __init__(
        self,
        rig: Any,
        tmp_path: Path,
        stores: list[FilesystemRecordingStore],
        *,
        agent_id: str,
        thread_id: str,
        control: HearingControl,
        takes: Callable[[Entries], Any],
    ) -> None:
        self.rig, self.agent_id, self.thread_id, self.control = rig, agent_id, thread_id, control
        self.floor = AudioFloor()
        self.root = tmp_path / "lesson-recordings"
        self.store = FilesystemRecordingStore(self.root)
        stores.append(self.store)
        self.entries = Entries([])
        self.service = LessonService(
            recordings=self.store,
            practice_records=takes(self.entries),
            writer=self.entries,
            timeline=lambda: TIMELINE,
            emit=lambda event, data: None,
            floor=self.floor,
            hearing=control,
            threads=partial(in_conversation_thread, rig.runtime),
            callsigns=_Callsigns(),
            config=LessonsConfig(enabled=True, crew_allowlist=["counselor", "security_officer"]),
            stasis_s_at_boot=0.0,
        )
        self.lesson_id = ""
        self.ended: dict[asyncio.Task[Any], list[tuple[Any, bool]]] = {}
        self.watch = _watched(self.service, self.store, self.floor, agent_id)
        self.attach()

    def attach(self) -> None:
        """Wire the service and the floor into the runtime, where the tool looks them up."""
        self.rig.runtime.lessons, self.rig.runtime.audio_floor = self.service, self.floor

    def detach(self) -> None:
        for name in ("lessons", "audio_floor"):
            vars(self.rig.runtime).pop(name, None)

    async def start_lesson(self, *, retention: bool = False) -> str:
        started = await self.service.start(
            agent_id=self.agent_id, agent_type="counselor", thread_id=self.thread_id, phrase_label=LABEL, retention_check=retention
        )
        assert isinstance(started, dict), started  # premise: the lesson opened
        self.lesson_id = started["lesson_id"]
        return self.lesson_id

    def start(self, *args: Any, **kwargs: Any) -> asyncio.Task[Any]:
        """A call of the tool as a task of its own. What the tool itself did, a result or its cancellation, is noted from inside the task:
        the loop makes a task whose caller was cancelled end as cancelled even when the tool swallowed the cancellation and answered."""
        ended: list[tuple[Any, bool]] = []

        async def noting() -> Any:
            try:
                result = await self.rig.invoke(*args, **kwargs)
            except asyncio.CancelledError:
                ended.append((None, True))
                raise
            ended.append((result, False))
            return result

        task = asyncio.create_task(noting())
        self.ended[task] = ended
        return task

    def second_thread(self) -> str:
        """Another conversation of hers: a thread she is in, which is not the one her lesson is in."""
        return self.rig.threads.create_thread(title="Elsewhere", participants=[self.agent_id, "captain"]).id

    def another(self) -> tuple[str, str]:
        """Another crew member who is on the allowlist, and his conversation."""
        raise NotImplementedError

    async def start_lesson_of_another(self) -> str:
        agent_id, thread_id = self.another()
        started = await self.service.start(agent_id=agent_id, agent_type="security_officer", thread_id=thread_id, phrase_label=LABEL)
        assert isinstance(started, dict), started  # premise: his lesson opened
        return started["lesson_id"]

    def in_retention_check(self) -> None:
        """Her lesson, made to wait in its retention check, where a listen is out of turn (a lesson starts there only after an earlier one)."""
        beats = self.service._beats  # noqa: SLF001
        live = beats.live
        assert live is not None
        machine = LessonMachine(live.lesson_id, retention=True, phrase_label=LABEL)
        beats.live = dataclasses.replace(live, machine=machine, record={**live.record, "state": machine.state})

    async def invoke(self, *args: Any, **kwargs: Any) -> Any:
        return await asyncio.wait_for(self.rig.invoke(*args, **kwargs), GUARD_S)

    async def finish(self, task: asyncio.Task[Any], *, raises: bool = False) -> Outcome:
        """The end of a call: its result, or that it raised its cancellation (``raises``: the caller was cancelled, or S1 raises one for
        the listener's answer). Anything else it raised fails the test here."""
        done, _ = await asyncio.wait({task}, timeout=GUARD_S)
        assert done, "the call never finished"
        if not self.ended[task]:
            return Outcome(task.result(), False, raises)  # it raised something that is not a cancellation: ``result`` says what
        result, cancelled = self.ended[task][0]
        return Outcome(result, cancelled, raises)

    async def lesson_json(self) -> dict[str, Any]:
        """The one ``lesson.json`` under the store's root, as the store reads it back."""
        (record,) = await self.store.read_lessons()
        assert isinstance(record, dict), record
        return record

    async def give_back(self, ticket: BeatTicket) -> None:
        raise NotImplementedError


class ListenLab(Lab):
    kind = "listen"

    def __init__(self, tmp_path: Path, stores: list[FilesystemRecordingStore], listener: Any, **rig_options: Any) -> None:
        rig = ListenRig(tmp_path, listener, **rig_options)
        super().__init__(
            rig, tmp_path, stores, agent_id=rig.agent_id, thread_id=rig.thread_id, control=rig.control, takes=_take_service
        )
        self.listener = listener

    def another(self) -> tuple[str, str]:
        worf = self.rig.add_worf()
        return worf["agent_id"], worf["thread_id"]

    async def give_back(self, ticket: BeatTicket) -> None:
        await self.service.complete_listen(ticket, outcome=None, phrases=(), result=None)


class PlayLab(Lab):
    kind = "play"

    @classmethod
    async def build(cls, tmp_path: Path, stores: list[FilesystemRecordingStore], client: Any) -> PlayLab:
        rig = await SynthRig.build(tmp_path, client=client)
        profiles = ProfileStore(str(tmp_path / "crew_profiles.db"))
        for agent_type, callsign in (("counselor", "Ezri"), ("security_officer", "Worf")):
            profiles.get_or_create(rig.ids[agent_type], agent_type=agent_type, callsign=callsign)
        control = HearingControl(lambda event, data: None, profiles=profiles)
        return cls(
            rig, tmp_path, stores, agent_id=rig.agent_id, thread_id=rig.thread_id, control=control, takes=lambda entries: rig.records
        )

    @property
    def client(self) -> Any:
        return self.rig.client

    def another(self) -> tuple[str, str]:
        worf = self.rig.ids["security_officer"]
        return worf, self.rig.threads.get_or_create_default_for_agent(worf, "Worf").id

    async def in_attempt(self) -> str:
        """A lesson that has heard the Captain's phrase (the two notes of the ``slurred`` track, A4 then B4): it waits for her attempt."""
        lesson_id = await self.start_lesson()
        ticket = await self.service.begin_beat(self.agent_id, self.thread_id, "listen")
        assert isinstance(ticket, BeatTicket), ticket
        item = _heard(ticket, "slurred")
        feedback = await self.service.complete_listen(ticket, outcome=item.outcome, phrases=item.phrases, result=item.result)
        assert feedback.recorded is True  # premise: the phrase is stored, and its recording is kept
        self.watch.clear()
        return lesson_id

    async def give_back(self, ticket: BeatTicket) -> None:
        phrase = _performed(PLAY_REQUEST)[0]
        await self.service.complete_play(ticket, take=None, phrase=phrase, outcome=None)


@pytest.fixture
def stores() -> Any:
    made: list[FilesystemRecordingStore] = []
    yield made
    for store in made:
        store.close()
    for thread in [item for item in threading.enumerate() if item.name.startswith(IO_THREAD_PREFIX)]:
        thread.join(timeout=5)


# --------------------------------------------------------------------------- #
# The stand-ins: S1's scripted listener and S0's scripted host, taking ``record_to`` as the real ones do
# --------------------------------------------------------------------------- #
class Recorder(_Scripted):
    """S1's scripted listener with ``record_to``: an ok listen writes the capture there and reports it, as the worker does."""

    def __init__(self, outcome: ListenOutcome | BaseException = OK_OPEN_A, *, write: bool = True, **kwargs: Any) -> None:
        super().__init__(outcome, **kwargs)
        self.record_tos: list[str | None] = []
        self.write = write

    async def listen(self, *, record_to: str | None = None, **kwargs: Any) -> ListenOutcome:  # type: ignore[override]
        self.record_tos.append(record_to)
        outcome = await super().listen(**kwargs)
        if record_to is not None and self.write and outcome.status == "ok" and outcome.reply is not None:
            _write_wav(Path(record_to))
            written = RecordingWritten(record_to, 480, 48_000, 1, os.path.getsize(record_to))
            outcome = dataclasses.replace(outcome, reply=dataclasses.replace(outcome.reply, recording=written))
        return outcome


class Host(SynthClient):
    """S0's scripted host client with ``record_to``: a played phrase writes the file there and reports it, as the host does."""

    def __init__(self, outcome: Any = PLAYED, *, write: bool = True) -> None:
        super().__init__(outcome=outcome)
        self.record_tos: list[Path | None] = []
        self.write = write

    async def play(self, phrase: Any, performance: Any, *, record_to: Path | None = None) -> Any:  # type: ignore[override]
        self.record_tos.append(record_to)
        outcome = await super().play(phrase, performance)
        if record_to is not None and self.write and isinstance(outcome, PlayOutcome) and outcome.status == "played":
            _write_wav(record_to)
            info = RecordingInfo(path=str(record_to), frames=480, sample_rate=48_000, channels=1, bytes=record_to.stat().st_size)
            outcome = dataclasses.replace(outcome, recording=info)
        return outcome


def _reply_file(tmp_path: Path, track: str = "slurred") -> Path:
    """A reply file for the stand-in hearing worker's ``--frames``: the frames, the onsets and the gate of one track of the fixture."""
    data = TRACKS["tracks"][track]
    f0: list[Any] = []
    voiced: list[float] = []
    level: list[float] = []
    for count, hz, probability, rms in data["runs"]:
        f0 += [hz] * count
        voiced += [probability] * count
        level += [rms] * count
    body = {
        "ok": True,
        "engine": "librosa",
        "engine_version": "fake",
        "analysis": {
            "method": "pyin+yin", "frame_length": 4096, "hop_length": 441, "sample_rate": 44100, "fmin_hz": 175.0, "fmax_hz": 1760.0,
            "refined_fraction": 1.0,
        },
        "window": {
            "captured_s": len(f0) * TRACKS["hop_s"], "ended_by": "phrase_end", "waited_s": 0.1, "noise_floor_dbfs": -71.3,
            "peak_dbfs": -9.8, "clipped": False, "overflows": 0, "gate_dbfs": TRACKS["gate_dbfs"],
        },
        "frames": {"hop_s": TRACKS["hop_s"], "f0_hz": f0, "voiced_p": voiced, "rms_dbfs": level},
        "onsets_s": data["onsets_s"],
    }
    path = tmp_path / f"reply-{track}.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def _held(store: FilesystemRecordingStore) -> set[str]:
    """The recordings the store holds reserved and neither committed nor discarded: what a leak would leave behind."""
    return set(store._files._open)  # noqa: SLF001


def _tree(root: Path) -> dict[str, int]:
    return {str(path.relative_to(root)): path.stat().st_size for path in sorted(root.rglob("*")) if path.is_file()}


def _parked(monkeypatch: pytest.MonkeyPatch, target: Any, name: str) -> tuple[asyncio.Event, asyncio.Event]:
    """Park each call of ``target.<name>`` until ``release`` is set, before the real one runs; ``reached`` says one is parked."""
    reached, release = asyncio.Event(), asyncio.Event()
    real = getattr(target, name)

    async def parked(*args: Any, **kwargs: Any) -> Any:
        reached.set()
        await release.wait()
        return await real(*args, **kwargs)

    monkeypatch.setattr(target, name, parked)
    return reached, release


async def _within(awaitable: Awaitable[Any]) -> Any:
    return await asyncio.wait_for(awaitable, GUARD_S)


# --------------------------------------------------------------------------- #
# The two beats that cross every seam: the real tool, service, store, floor, worker and take record
# --------------------------------------------------------------------------- #
HEARD_KEYS = ["status", "hearing", "input_read", "listen_id", "input", "window", "phrases", "measured_with", "bandwidth", "truncated"]
PLAYED_KEYS = ["status", "take_id", "record", "seconds", "notes", "instrument", "heard", "rules", "dropped_controls", "note"]


@PROCESS
async def test_a_listen_beat_crosses_every_seam(tmp_path: Path, stores: Any, made_listeners: Any) -> None:
    request = tmp_path / "request.json"
    listener = _fake_listener(made_listeners, tmp_path, "--write-wav", "--frames", str(_reply_file(tmp_path)), "--record", str(request))
    lab = ListenLab(tmp_path, stores, listener)
    lesson_id = await lab.start_lesson()

    result = await lab.invoke()

    (ticket,) = lab.watch.tickets
    assert [(grant.kind, grant.agent_id) for grant in lab.watch.grants] == [("capture", EZRI)]  # the tool's own hold was a capture, and hers
    assert result.error is None and list(result.output) == [*HEARD_KEYS, "lesson"]  # S1's heard output, and the block, last
    assert result.output["status"] == "heard" and result.output["lesson"] == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True).as_result()
    assert result.output["lesson"]["records_audio"] is True and result.output["lesson"]["recording_note"] == LESSON_OPEN_NOTE
    assert json.loads(request.read_text(encoding="utf-8"))["record_to"] == str(ticket.reservation.path)  # the worker wrote where the ticket says
    record = await lab.lesson_json()
    phrase = record["rounds"][0]["phrase"]
    assert [note["note"] for note in phrase["heard"]] == ["A4", "B4"] and record["state"] == "awaiting_attempt"
    assert (phrase["listen_id"], phrase["window"], phrase["measured_with"]) == (
        result.output["listen_id"], result.output["window"], result.output["measured_with"],
    )  # the block holds what her result reported
    assert phrase["floor"] == {"tts": "no_signal", "tts_started_during": False}  # the grant the tool's hold yielded, read after the hold
    (meta,) = await lab.store.list_recordings(lesson_id=lesson_id)
    assert phrase["recording"]["recording_id"] == meta.recording_id == ticket.reservation.recording_id
    assert (meta.kind, meta.beat, meta.round, meta.agent_id) == ("captain_instrument", "phrase", 1, EZRI)
    assert ticket.reservation.path.is_file() and (ticket.reservation.path.parent / f"{meta.recording_id}.json").is_file()  # the WAV and its sidecar
    assert (lab.watch.committed, lab.watch.discarded, _held(lab.store)) == ([ticket.reservation], [], set())
    assert lab.floor.held is None and lab.watch.grants[0].tts == "no_signal"
    again = lab.control.begin_listen(EZRI, killer=lambda reason: None)
    assert not isinstance(again, str)  # S1's ticket was released too
    lab.control.finish_listen(again.listen_id)


@PROCESS
async def test_a_play_beat_crosses_every_seam(tmp_path: Path, stores: Any, workers: Any) -> None:
    lab = await PlayLab.build(tmp_path, stores, workers("--write-wav"))
    lesson_id = await lab.in_attempt()
    records = lab.rig.records
    close_take = records.close_take

    async def closing(take: Any, outcome: str, **facts: Any) -> Any:
        lab.watch.order.append("close_take")
        return await close_take(take, outcome, **facts)

    records.close_take = closing  # type: ignore[method-assign]

    result = await lab.invoke(PLAY_REQUEST)

    (ticket,) = lab.watch.tickets
    assert [(grant.kind, grant.agent_id) for grant in lab.watch.grants] == [("play", lab.agent_id)]  # the tool's own hold was a play, and hers
    assert result.error is None and list(result.output) == [*PLAYED_KEYS, "lesson"]  # S0's played output, and the block, last
    block = result.output["lesson"]
    assert result.output["status"] == "played" and block["recorded"] is True and block["records_audio"] is True
    assert block["recording_note"] == LESSON_OPEN_NOTE and block["next"] == NEXT_SENTENCES["awaiting_model"]
    assert block["measured"]["against"]["beat"] == "phrase" and block["measured"]["stats"]["note_errors"] == 1  # her C5 is not the B4
    assert lab.watch.order.index("complete_play:ends") < lab.watch.order.index("close_take")  # the fields come from the completion
    record = await lab.lesson_json()
    attempt = record["rounds"][0]["attempt"]
    assert record["state"] == "awaiting_model"
    assert (attempt["take_id"], attempt["record"]) == (result.output["take_id"], result.output["record"])
    assert attempt["measured"] == block["measured"] and attempt["recording"]["recording_id"] == ticket.reservation.recording_id
    (take_record,) = lab.rig.writer.records()  # S0's record of the take: the lesson's four fields are in it
    assert take_record["outcome"] == "played" and take_record["audio_kept"] is False
    assert take_record["round"] == {"lesson_id": lesson_id, "round": 1, "beat": "attempt"} and take_record["session"] == lesson_id
    assert (take_record["measured"], take_record["recording"]) == (block["measured"], attempt["recording"])
    (closed,) = [facts for name, _args, facts in records.calls if name == "close_take"]
    assert closed["lesson"] == lab.watch.completions[0].answer[0] and closed["lesson"].recording == attempt["recording"]
    (meta,) = [item for item in await lab.store.list_recordings(lesson_id=lesson_id) if item.kind == "agent_synth"]
    assert meta.recording_id == ticket.reservation.recording_id and ticket.reservation.path.is_file()  # the host wrote where the ticket says
    assert (lab.watch.committed, lab.watch.discarded, _held(lab.store)) == ([ticket.reservation], [], set())
    assert lab.floor.held is None and lab.rig.tool._closing == set()


# --------------------------------------------------------------------------- #
# Exactly once, on every way out (A85): the listen
# --------------------------------------------------------------------------- #
RAISED = None  # a case's ``says`` when the tool raises its CancelledError: it has no result


@dataclass(frozen=True)
class Case:
    run: Callable[[Any, pytest.MonkeyPatch], Awaitable[Outcome]]
    committed: bool  # the reservation was committed (else it was discarded)
    says: tuple[str, str | None] | None  # the result's ``status`` and ``reason``; None: the tool raised its cancellation instead
    options: Callable[[Path], tuple[str, ...]] | None = None  # the real stand-in worker, started with these (None: the scripted stand-in)
    take: str | None = None  # play: how the take ended, "discarded" for a take dropped, or None for no take or one that was never settled
    fields: bool = True  # play: the take record carries the lesson's fields (the completion answered them)
    warned: str | None = None  # play: a WARNING the tool logs, so that the caller's release or the finish's loss is said
    told: str | None = None  # the status of the outcome the tool handed the completion (``None``: not pinned); a busy floor is told as ``busy``
    message: str | None = None  # the result's ``message``, when the case pins it: what the agent is told of a play that did not sound


async def _exactly_once(lab: Lab, outcome: Outcome, case: Case, monkeypatch: pytest.MonkeyPatch) -> None:
    """The ticket the tool was handed was completed once, after its hold was released; its reservation was committed or discarded once, as
    the case says; nothing is left held (a reservation, the floor, the service's lock, the slot); the tool raised only a cancellation, when
    the caller had one; and its result says what the case says and carries the service's block exactly when the service answered one."""
    watch = lab.watch
    assert outcome.cancelled == outcome.caller_cancelled  # a cancellation is neither swallowed nor made up
    (ticket,) = watch.tickets  # premise: the tool was handed one ticket
    assert [(item.name, item.ticket) for item in watch.completions] == [(f"complete_{lab.kind}", ticket)]
    if case.told is not None:
        handed = watch.completions[0].outcome  # what the tool told the service of the beat: a busy floor is a ``busy`` outcome (A85)
        assert handed is not None and handed.status == case.told
    assert watch.completions[0].inside == 0  # completed after the tool's own hold was released
    assert watch.reserved == [ticket.reservation]
    assert (watch.committed, watch.discarded) == (([ticket.reservation], []) if case.committed else ([], [ticket.reservation]))
    assert _held(lab.store) == set() and lab.floor.held is None and not lab.service._lock.locked()  # noqa: SLF001
    answered = watch.completions[0].answer
    feedback = answered if lab.kind == "listen" or answered is None else answered[1]
    if case.says is None:
        assert outcome.result is None
    else:
        output = outcome.result.output
        assert (output["status"], output.get("reason")) == case.says
        assert case.message is None or output["message"] == case.message
        assert output.get("lesson") == (None if feedback is None else feedback.as_result())  # the block is the service's, or absent
    if lab.kind == "listen":
        assert watch.completions[0].floor is (watch.grants[0] if watch.grants else None)  # the grant of a hold that was entered, else none
    else:
        _the_take_ended_once(lab, case)
        await asyncio.sleep(0)
        assert lab.rig.tool._closing == set()  # a finish that ran as a task of its own is done, and dropped  # noqa: SLF001
    monkeypatch.undo()  # what a case patched is the case's: the next beat is the real service's
    lab.control.set_muted(lab.agent_id, False)  # the service refuses a muted agent before it reads the slot: only an unmuted one shows ``busy``
    again = await lab.service.begin_beat(lab.agent_id, lab.thread_id, lab.kind)
    assert not (isinstance(again, LessonRefusal) and again.code == "busy")  # the slot is free
    if isinstance(again, BeatTicket):
        await lab.give_back(again)


def _the_take_ended_once(lab: PlayLab, case: Case) -> None:
    """S0's take is closed once (as the case says, with the lesson's fields when the completion answered them) or dropped once, never both."""
    calls = lab.rig.records.calls
    closes = [(args, facts) for name, args, facts in calls if name == "close_take"]
    drops = [name for name, _args, _facts in calls if name == "discard_take"]
    if case.take is None:
        assert (closes, drops) == ([], [])
    elif case.take == "discarded":
        assert (closes, len(drops)) == ([], 1)
    else:
        [((_take, closed_as), facts)] = closes
        (record,) = lab.rig.writer.records()  # the take record is written once
        assert (closed_as, record["outcome"], drops) == (case.take, case.take, [])
        answered = lab.watch.completions[0].answer
        if case.fields:
            assert answered is not None and answered[0] is not None and facts["lesson"] == answered[0]
            assert record["session"] == lab.lesson_id and record["round"]["beat"] == "attempt"
        else:
            assert facts["lesson"] is None and record["session"] is None and record["round"] is None


async def _kept(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    return await lab.finish(lab.start())


async def _floor_busy(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    async with lab.floor.hold("capture" if lab.kind == "play" else "play", agent_id="the-other-tool"):
        return await lab.finish(lab.start(*(() if lab.kind == "listen" else (PLAY_REQUEST,))))


async def _s1_busy(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """S1's own ticket is out when the tool asks for one: its ``begin_listen`` answers busy."""
    held = lab.control.begin_listen(lab.agent_id, killer=lambda reason: None)
    assert not isinstance(held, str)
    try:
        return await lab.finish(lab.start())
    finally:
        lab.control.finish_listen(held.listen_id)


async def _s1_muted(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """The Captain mutes while the hold waits for her voice to finish: S1's ``begin_listen`` then answers muted."""
    lab.floor.tts_started(**SPEECH)
    task = lab.start()
    await _until(lambda: lab.floor.snapshot()["waiting_for_speech"], "the hold's wait for speech")
    lab.control.set_muted(lab.agent_id, True)
    lab.floor.tts_ended(utterance_id=SPEECH["utterance_id"])
    return await lab.finish(task)


async def _listener_raises(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.listener.outcome = RuntimeError("the hearing worker blew up")
    return await lab.finish(lab.start())


def _status(status: str) -> Callable[[ListenLab, pytest.MonkeyPatch], Awaitable[Outcome]]:
    async def run(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
        lab.listener.outcome = ListenOutcome(status, detail="the worker says so")
        return await lab.finish(lab.start(), raises=status == "cancelled")  # S1 raises a ``cancelled`` outcome as a cancellation

    return run


async def _muted_while_listening(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.listener.during = lambda: lab.control.set_muted(lab.agent_id, True)  # after ``captured``: S1's latch discards the numbers
    return await lab.finish(lab.start())


async def _nothing_heard(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.listener.outcome = ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]), ended_by="max_seconds")
    return await lab.finish(lab.start())


async def _cancelled_in_the_hold_wait(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.floor.tts_started(**SPEECH)
    task = lab.start(*(() if lab.kind == "listen" else (PLAY_REQUEST,)))
    await _until(lambda: lab.floor.snapshot()["waiting_for_speech"], "the hold's wait for speech")
    task.cancel()
    return await lab.finish(task, raises=True)


async def _cancelled_in_the_listen(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.listener.hold = asyncio.Event()
    task = lab.start()
    await _within(lab.listener.inside.wait())
    task.cancel()
    return await lab.finish(task, raises=True)


async def _cancelled_at_the_lock(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """The service is busy when the completion asks for its lock: the caller is cancelled while it waits there."""
    lab.listener.hold = asyncio.Event()
    task = lab.start()
    await _within(lab.listener.inside.wait())
    await lab.service._lock.acquire()  # noqa: SLF001
    try:
        lab.listener.hold.set()
        await _until(lambda: bool(lab.service._lock._waiters), "the completion at the service's lock")  # noqa: SLF001
        task.cancel()
    finally:
        lab.service._lock.release()  # noqa: SLF001
    return await lab.finish(task, raises=True)


async def _cancelled_at_the_write(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    reached, release = _parked(monkeypatch, lab.store, "write_lesson")
    task = lab.start()
    await _within(reached.wait())
    task.cancel()
    release.set()
    return await lab.finish(task, raises=True)


async def _cancelled_right_after_begin_beat(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """A cancellation that lands at the first moment the tool yields after it is handed its ticket: nothing may await before the
    ``try`` that completes it."""
    if lab.kind == "listen":
        lab.listener.hold = asyncio.Event()
    else:
        lab.client.hold = asyncio.Event()
    begin = lab.service.begin_beat

    async def cancelling(agent: str, thread: str, kind: str) -> Any:
        got = await begin(agent, thread, kind)
        asyncio.get_running_loop().call_soon(asyncio.current_task().cancel)  # type: ignore[union-attr]
        return got

    monkeypatch.setattr(lab.service, "begin_beat", cancelling)
    return await lab.finish(lab.start(*(() if lab.kind == "listen" else (PLAY_REQUEST,))), raises=True)


def _raising_event(name: str) -> Callable[..., Any]:
    def raising(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError(f"lesson_beats.{name} raised")

    return raising


async def _plan_raises(lab: Lab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    monkeypatch.setattr(lesson_module.lesson_beats, f"{lab.kind}_event", _raising_event(f"{lab.kind}_event"))
    return await lab.finish(lab.start(*(() if lab.kind == "listen" else (PLAY_REQUEST,))))


async def _plan_raises_as_the_caller_is_cancelled(lab: ListenLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """The plan fails and the caller is cancelled while the service gives the ticket back (it waits for the service's lock): that clean-up
    absorbs the cancellation and the service raises the plan's error in its place, so the hook must still raise the cancellation."""
    monkeypatch.setattr(lesson_module.lesson_beats, "listen_event", _raising_event("listen_event"))
    lab.listener.hold = asyncio.Event()
    task = lab.start()
    await _within(lab.listener.inside.wait())
    await lab.service._lock.acquire()  # noqa: SLF001
    try:
        lab.listener.hold.set()
        await _until(lambda: bool(lab.service._lock._waiters), "the give-back of the ticket at the service's lock")  # noqa: SLF001
        task.cancel()
    finally:
        lab.service._lock.release()  # noqa: SLF001
    return await lab.finish(task, raises=True)


LISTEN_CASES: dict[str, Case] = {
    "kept": Case(_kept, committed=True, says=("heard", None)),
    "floor_busy": Case(_floor_busy, committed=False, says=("not_listened", "busy"), told="busy"),
    "s1_begin_listen_busy": Case(_s1_busy, committed=False, says=("not_listened", "busy")),
    "s1_begin_listen_muted": Case(_s1_muted, committed=False, says=("not_listened", "muted")),
    "listener_raises": Case(_listener_raises, committed=False, says=("not_listened", "analysis_failed")),
    **{
        f"status_{status}": Case(
            _status(status), committed=False, says=RAISED if status == "cancelled" else ("not_listened", hearing_tool._REASONS[status])  # noqa: SLF001
        )
        for status in LISTEN_STATUSES
        if status != "ok"
    },
    "muted_while_listening": Case(_muted_while_listening, committed=False, says=("not_listened", "muted_while_listening")),
    "nothing_heard": Case(_nothing_heard, committed=False, says=("nothing_heard", "no_sound")),
    "write_fail": Case(
        _kept, committed=False, says=("heard", None), options=lambda tmp: ("--write-fail", "--frames", str(_reply_file(tmp)))
    ),
    "cancelled_in_the_hold_wait": Case(_cancelled_in_the_hold_wait, committed=False, says=RAISED),
    "cancelled_in_the_listen": Case(_cancelled_in_the_listen, committed=False, says=RAISED),
    "cancelled_at_the_completions_lock": Case(_cancelled_at_the_lock, committed=True, says=RAISED),
    "cancelled_at_the_completions_write": Case(_cancelled_at_the_write, committed=True, says=RAISED),
    "cancelled_right_after_begin_beat": Case(_cancelled_right_after_begin_beat, committed=False, says=RAISED),
    "plan_raises": Case(_plan_raises, committed=False, says=("heard", None)),
    "plan_raises_as_the_caller_is_cancelled": Case(_plan_raises_as_the_caller_is_cancelled, committed=False, says=RAISED),
}


def _cases(table: dict[str, Case]) -> list[Any]:
    return [pytest.param(case, id=name, marks=[PROCESS] if case.options is not None else []) for name, case in table.items()]


def test_the_listen_cases_cover_every_status_the_tool_maps() -> None:
    assert set(hearing_tool._REASONS) <= {name.removeprefix("status_") for name in LISTEN_CASES}  # noqa: SLF001
    assert {name.removeprefix("status_") for name in LISTEN_CASES if name.startswith("status_")} == set(LISTEN_STATUSES) - {"ok"}


@pytest.mark.parametrize("case", _cases(LISTEN_CASES))
async def test_a_listen_completes_its_ticket_exactly_once_whichever_way_it_ends(
    tmp_path: Path, stores: Any, made_listeners: Any, monkeypatch: pytest.MonkeyPatch, case: Case
) -> None:
    listener = Recorder() if case.options is None else _fake_listener(made_listeners, tmp_path, *case.options(tmp_path))
    lab = ListenLab(tmp_path, stores, listener)
    await lab.start_lesson()

    outcome = await case.run(lab, monkeypatch)

    await _exactly_once(lab, outcome, case, monkeypatch)


# --------------------------------------------------------------------------- #
# Exactly once, on every way out (A85, A117): the play
# --------------------------------------------------------------------------- #
async def _play(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    return await lab.finish(lab.start(PLAY_REQUEST))


async def _played_unrecorded(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.client.write = False  # the host plays and reports no recording
    return await _play(lab, monkeypatch)


async def _silent(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.client.outcome = PlayOutcome("played", 3.0, -90.0, False, 4)
    return await _play(lab, monkeypatch)


def _host_status(status: str) -> Callable[[PlayLab, pytest.MonkeyPatch], Awaitable[Outcome]]:
    async def run(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
        lab.client.outcome = PlayOutcome(status, detail="the host says so")
        return await _play(lab, monkeypatch)

    return run


async def _open_take_fails(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.rig.records.fail_open = RuntimeError("a bug in the service")
    return await _play(lab, monkeypatch)


async def _client_raises(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.client.outcome = RuntimeError("the client is broken")
    return await _play(lab, monkeypatch)


async def _cancelled_in_open_take(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    reached, _release = _parked(monkeypatch, lab.rig.records, "open_take")
    task = lab.start(PLAY_REQUEST)
    await _within(reached.wait())
    task.cancel()
    return await lab.finish(task, raises=True)


async def _cancelled_in_play(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    lab.client.hold = asyncio.Event()
    task = lab.start(PLAY_REQUEST)
    await _within(lab.client.in_play.wait())
    task.cancel()
    return await lab.finish(task, raises=True)


async def _released_and_finished(lab: PlayLab, task: asyncio.Task[Any], release: asyncio.Event) -> Outcome:
    """The caller was cancelled while the finish runs, and the finish is held: the bound releases the caller, which raises its
    cancellation while the finish is still running (that is what the release after it proves); then the finish ends."""
    task.cancel()
    outcome = await lab.finish(task, raises=True)
    (finishing,) = lab.rig.tool._closing  # noqa: SLF001
    assert not finishing.done()  # the finish goes on without the caller
    release.set()
    await _within(asyncio.wait({finishing}))
    return outcome


async def _cancelled_in_complete_play(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    monkeypatch.setattr(synth_phrase_tool, "CANCEL_CLOSE_S", 0.2)
    reached, release = _parked(monkeypatch, lab.store, "write_lesson")  # the completion is held at its write
    task = lab.start(PLAY_REQUEST)
    await _within(reached.wait())
    return await _released_and_finished(lab, task, release)


async def _cancelled_in_close_take(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    monkeypatch.setattr(synth_phrase_tool, "CANCEL_CLOSE_S", 0.2)
    lab.rig.records.hold_close = asyncio.Event()  # S0's take record is held at its write
    task = lab.start(PLAY_REQUEST)
    await _within(lab.rig.records.close_entered.wait())
    return await _released_and_finished(lab, task, lab.rig.records.hold_close)


async def _the_finish_is_cancelled(lab: PlayLab, monkeypatch: pytest.MonkeyPatch) -> Outcome:
    """The finish, a task of its own, is cancelled (as at the loop's shutdown) while the service gives the ticket back after its plan
    failed (it waits for the service's lock): the clean-up absorbs the cancellation, the service raises the plan's error in its place,
    and the hook raises the cancellation, so the take is never settled. The caller, who was not cancelled, is told the phrase was stopped."""
    monkeypatch.setattr(lesson_module.lesson_beats, "play_event", _raising_event("play_event"))
    lab.client.hold = asyncio.Event()
    task = lab.start(PLAY_REQUEST)
    await _within(lab.client.in_play.wait())
    await lab.service._lock.acquire()  # noqa: SLF001
    try:
        lab.client.hold.set()
        await _until(lambda: bool(lab.service._lock._waiters), "the give-back of the ticket at the service's lock")  # noqa: SLF001
        (finishing,) = lab.rig.tool._closing  # noqa: SLF001
        finishing.cancel()
    finally:
        lab.service._lock.release()  # noqa: SLF001
    outcome = await lab.finish(task)
    assert outcome.result.output == {"status": "not_played", "reason": "cancelled", "message": synth_phrase_tool.MESSAGES["cancelled"]}
    return outcome


PLAY_CASES: dict[str, Case] = {
    "played_and_kept": Case(_play, committed=True, says=("played", None), take="played"),
    "played_with_no_recording_reported": Case(_played_unrecorded, committed=False, says=("played", None), take="played"),
    "silent": Case(_silent, committed=False, says=("not_played", "silent"), take="silent"),
    **{
        f"status_{status}": Case(
            _host_status(status),
            committed=False,
            says=("not_played", "host_failed" if status == "host_failed" else status),
            take="discarded" if status in ("busy", "host_unavailable", "no_instrument") else status,
        )
        for status in PLAY_STATUSES
        if status != "played"
    },
    "floor_busy": Case(
        _floor_busy,
        committed=False,
        says=("not_played", "busy"),
        take="discarded",
        told="busy",
        message=LISTEN_RUNNING,  # its hold is a capture: a listen holds the floor, and she is told so
    ),
    "open_take_fails": Case(_open_take_fails, committed=True, says=("played", None)),  # played and kept, with no take to close
    "client_raises": Case(_client_raises, committed=False, says=("not_played", "host_failed"), take="host_failed"),
    "host_could_not_write": Case(
        _play, committed=False, says=("played", None), take="played", options=lambda tmp: ("--write-wav", "--break-write")
    ),
    "cancelled_in_open_take": Case(_cancelled_in_open_take, committed=False, says=RAISED),
    "cancelled_in_the_hold_wait": Case(_cancelled_in_the_hold_wait, committed=False, says=RAISED, take="cancelled"),
    "cancelled_in_play": Case(_cancelled_in_play, committed=False, says=RAISED, take="cancelled"),
    "cancelled_in_complete_play": Case(_cancelled_in_complete_play, committed=True, says=RAISED, take="played", warned=RELEASED),
    "cancelled_in_close_take": Case(_cancelled_in_close_take, committed=True, says=RAISED, take="played", warned=RELEASED),
    "cancelled_right_after_begin_beat": Case(_cancelled_right_after_begin_beat, committed=False, says=RAISED, take="cancelled"),
    "complete_play_raises": Case(_plan_raises, committed=False, says=("played", None), take="played", fields=False),
    "the_finish_is_cancelled": Case(
        _the_finish_is_cancelled,
        committed=False,
        says=("not_played", "cancelled"),
        warned="the finish of a lesson play was cancelled before it ended",
    ),
}


@pytest.mark.parametrize("case", _cases(PLAY_CASES))
async def test_a_play_completes_its_ticket_exactly_once_whichever_way_it_ends(
    tmp_path: Path, stores: Any, workers: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: Case
) -> None:
    lab = await PlayLab.build(tmp_path, stores, Host() if case.options is None else workers(*case.options(tmp_path)))
    await lab.in_attempt()

    with caplog.at_level(logging.WARNING, logger=synth_phrase_tool.logger.name):
        outcome = await case.run(lab, monkeypatch)

    said = [record.getMessage() for record in caplog.records if record.name == synth_phrase_tool.logger.name]
    assert case.warned is None or any(case.warned in record.getMessage() for record in caplog.records)  # the caller was told why
    assert (RELEASED in said) is (case.warned == RELEASED)  # and told it was released only where its finish was still running
    await _exactly_once(lab, outcome, case, monkeypatch)


async def test_a_play_cancelled_twice_is_released_at_once_and_its_finish_goes_on(
    tmp_path: Path, stores: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """A caller cancelled a second time while it waits for the finish is released by that cancellation, not by the bound
    (``CANCEL_CLOSE_S``, left at its own value), and the WARNING says only what is true of both ways out."""
    lab = await PlayLab.build(tmp_path, stores, Host())
    await lab.in_attempt()
    reached, release = _parked(monkeypatch, lab.store, "write_lesson")  # the completion is held at its write
    task = lab.start(PLAY_REQUEST)
    await _within(reached.wait())
    (finishing,) = lab.rig.tool._closing  # noqa: SLF001

    with caplog.at_level(logging.WARNING, logger=synth_phrase_tool.logger.name):
        task.cancel()
        for _ in range(5):
            await asyncio.sleep(0)  # the first cancellation is delivered: the caller now waits for the finish, within the bound
        assert (task.done(), finishing.done(), task.cancelling()) == (False, False, 1)  # premise: not released, and the finish runs on
        asked = asyncio.get_running_loop().time()
        task.cancel()  # a second time (two in one turn of the loop would be delivered as one)
        outcome = await lab.finish(task, raises=True)
        released_in = asyncio.get_running_loop().time() - asked

    assert released_in < 1.0 < synth_phrase_tool.CANCEL_CLOSE_S  # premise: the bound is far off, so it did not release the caller
    assert [item.getMessage() for item in caplog.records if item.name == synth_phrase_tool.logger.name] == [RELEASED]
    assert not finishing.done()  # released while its finish goes on
    release.set()
    await _within(asyncio.wait({finishing}))
    await _exactly_once(lab, outcome, PLAY_CASES["cancelled_in_complete_play"], monkeypatch)  # the take closed once, nothing left running


# --------------------------------------------------------------------------- #
# Outside a lesson, a tool is what it was before lessons (D7; A41, A97)
# --------------------------------------------------------------------------- #
WORLDS = ("no service and no floor", "an idle service and a free floor", "a lesson of another agent")


def _told(result: Any) -> tuple[str, str | None]:
    """What an agent is told, as text, with the ids that differ from call to call replaced by whether the call has one."""
    ids = ("listen_id", "take_id", "record")
    output = {key: bool(value) if key in ids and value is not None else value for key, value in result.output.items()}
    return json.dumps(output, sort_keys=True, default=str), result.error


async def _in_world(lab: Lab, world: str) -> None:
    if world == WORLDS[0]:
        lab.detach()
    elif world == WORLDS[2]:
        await lab.start_lesson_of_another()


def _said(told: list[tuple[str, str | None]]) -> list[tuple[str, str | None]]:
    return [(item["status"], item.get("reason")) for item in (json.loads(text) for text, _error in told)]


async def test_outside_a_lesson_the_listen_is_what_it_was_before_lessons(tmp_path: Path, stores: Any) -> None:
    told: dict[str, list[tuple[str, str | None]]] = {}
    for index, world in enumerate(WORLDS):
        listener = _Scripted()  # S1's own double: a ``record_to`` that reached it would raise there, and the first call would not be heard
        lab = ListenLab(_dir(tmp_path, f"world-{index}"), stores, listener)
        await _in_world(lab, world)
        before = _tree(lab.root)
        told[world] = [_told(await lab.invoke())]
        for outcome in (ListenOutcome("timeout", detail="the worker says so"), ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]))):
            listener.outcome = outcome
            told[world].append(_told(await lab.invoke()))
        lab.control.set_muted(lab.agent_id, True)
        told[world].append(_told(await lab.invoke()))
        assert _tree(lab.root) == before  # nothing is written under the store's root
        assert (len(listener.calls), lab.watch.tickets, lab.watch.reserved, lab.watch.completions) == (3, [], [], []), world
    assert _said(told[WORLDS[0]]) == [
        ("heard", None), ("not_listened", "timeout"), ("nothing_heard", "no_sound"), ("not_listened", "muted"),
    ]  # premise: the script has a result of each kind, and the first is heard, so no ``record_to`` reached S1's double
    assert all("lesson" not in json.loads(text) for text, _error in told[WORLDS[0]])
    assert told[WORLDS[1]] == told[WORLDS[0]] and told[WORLDS[2]] == told[WORLDS[0]]  # byte for byte, error included


async def test_outside_a_lesson_the_synth_is_what_it_was_before_lessons(tmp_path: Path, stores: Any) -> None:
    told: dict[str, list[tuple[str, str | None]]] = {}
    closes: dict[str, list[tuple[str, list[str]]]] = {}
    for index, world in enumerate(WORLDS):
        client = SynthClient()  # S0's own double: ``play(phrase, performance)`` raises on a ``record_to``, and the first call would fail
        lab = await PlayLab.build(_dir(tmp_path, f"world-{index}"), stores, client)
        await _in_world(lab, world)
        before = _tree(lab.root)
        told[world] = [_told(await lab.invoke(PLAY_REQUEST))]
        for outcome in (
            PlayOutcome("busy", detail="x"), PlayOutcome("host_failed", detail="x"), PlayOutcome("played", 3.0, -90.0, False, 4),
            PlayOutcome("cancelled", detail="x"), PlayOutcome("timeout", detail="x"),
        ):
            client.outcome = outcome
            told[world].append(_told(await lab.invoke(PLAY_REQUEST)))
        closes[world] = [(args[1], sorted(facts)) for name, args, facts in lab.rig.records.calls if name == "close_take"]
        assert _tree(lab.root) == before  # nothing is written under the store's root
        assert (len(client.plays), lab.watch.tickets, lab.watch.reserved, lab.watch.completions) == (6, [], [], []), world
    assert _said(told[WORLDS[0]]) == [
        ("played", None), ("not_played", "busy"), ("not_played", "host_failed"), ("not_played", "silent"),
        ("not_played", "cancelled"), ("not_played", "timeout"),
    ]  # premise: the script has a result of each kind, and the first is played, so no ``record_to`` reached S0's double
    assert all("lesson" not in json.loads(text) for text, _error in told[WORLDS[0]])
    assert told[WORLDS[1]] == told[WORLDS[0]] and told[WORLDS[2]] == told[WORLDS[0]]  # byte for byte, error included
    assert [outcome for outcome, _keys in closes[WORLDS[0]]] == ["played", "host_failed", "silent", "cancelled", "timeout"]  # premise
    assert all("lesson" not in keys for _outcome, keys in closes[WORLDS[0]])  # ``close_take`` is called as S0 called it
    assert closes[WORLDS[1]] == closes[WORLDS[0]] and closes[WORLDS[2]] == closes[WORLDS[0]]


async def test_the_hooks_pass_record_to_in_the_form_each_stand_in_takes_and_only_inside_a_lesson(tmp_path: Path, stores: Any) -> None:
    listener = Recorder()
    lab = ListenLab(_dir(tmp_path, "listen"), stores, listener)
    await lab.invoke()  # no lesson is open
    await lab.start_lesson()
    await lab.invoke()
    (outside, inside) = listener.record_tos
    (ticket,) = lab.watch.tickets
    assert outside is None and isinstance(inside, str) and inside == str(ticket.reservation.path)  # the listener takes text

    client = Host()
    play = await PlayLab.build(_dir(tmp_path, "play"), stores, client)
    await play.invoke(PLAY_REQUEST)
    await play.in_attempt()
    await play.invoke(PLAY_REQUEST)
    (outside, inside) = client.record_tos
    (ticket,) = play.watch.tickets
    assert outside is None and isinstance(inside, Path) and inside == ticket.reservation.path  # the music host takes a path


# --------------------------------------------------------------------------- #
# A muted agent (D20)
# --------------------------------------------------------------------------- #
async def test_a_muted_listen_in_her_lesson_is_s1s_answer_and_the_lessons_pause_block(tmp_path: Path, stores: Any) -> None:
    listener = Recorder()
    lab = ListenLab(tmp_path, stores, listener)
    await lab.start_lesson()
    lab.control.set_muted(lab.agent_id, True)

    result = await lab.invoke()

    output = dict(result.output)
    block = output.pop("lesson")
    assert (output, result.error) == (_not_listened("muted", hearing="muted"), None)  # S1's own answer, with the block added last
    assert list(result.output)[-1] == "lesson"
    assert block["recorded"] is False and block["next"].endswith(PAUSE_SENTENCE) and block["records_audio"] is True
    assert (listener.calls, listener.record_tos) == ([], [])  # the listener was never called
    assert (lab.watch.tickets, lab.watch.reserved, lab.watch.grants) == ([], [], [])  # nothing was begun, reserved or held
    record = await lab.lesson_json()
    assert [(item["seen_by"], item["beat"]) for item in record["pauses"]] == [("observe_muted", "phrase")]  # one pause, seen by this call
    again = await lab.invoke()
    assert (await lab.lesson_json())["pauses"] == record["pauses"] and again.output["lesson"] == block  # the same pause: it is not written twice


async def test_a_failing_observe_muted_leaves_s1s_muted_answer_and_an_error_in_the_log(
    tmp_path: Path, stores: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    listener = Recorder()
    lab = ListenLab(tmp_path, stores, listener)
    await lab.start_lesson()
    lab.control.set_muted(lab.agent_id, True)

    async def observe_muted(agent_id: str, thread_id: str) -> Any:
        raise RuntimeError("the lesson service failed")

    monkeypatch.setattr(lab.service, "observe_muted", observe_muted)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        result = await lab.invoke()

    assert (result.output, result.error) == (_not_listened("muted", hearing="muted"), None)  # S1's answer, no block
    (logged,) = [item for item in caplog.records if item.name == LOGGER]
    assert logged.levelno == logging.ERROR and "observe_muted" in logged.getMessage() and logged.exc_info is not None
    assert listener.calls == []


async def test_a_muted_synth_in_her_lesson_is_refused_with_the_pause_sentence_and_no_take(tmp_path: Path, stores: Any) -> None:
    lab = await PlayLab.build(tmp_path, stores, Host())
    await lab.in_attempt()
    lab.control.set_muted(lab.agent_id, True)

    result = await lab.invoke(PLAY_REQUEST)

    assert (result.output, result.error) == (
        {"status": "not_played", "reason": "hearing_muted", "message": PAUSE_SENTENCE}, None,
    )  # the service's sentence, and no fault
    assert (lab.rig.records.calls, lab.client.plays, lab.watch.grants, lab.watch.committed) == ([], [], [], [])  # no take, no sound, no hold
    assert lab.watch.reserved == lab.watch.discarded and _held(lab.store) == set()  # a recording the look reserved is given back
    record = await lab.lesson_json()
    assert [(item["seen_by"], item["beat"]) for item in record["pauses"]] == [("begin_beat", "attempt")]


# --------------------------------------------------------------------------- #
# A beat the service refuses, or cannot be asked about
# --------------------------------------------------------------------------- #
REFUSAL_CODES = ("lesson_elsewhere", "out_of_turn", "busy", "hearing_muted")


async def _lab_of(kind: str, tmp_path: Path, stores: Any) -> Any:
    return ListenLab(tmp_path, stores, Recorder()) if kind == "listen" else await PlayLab.build(tmp_path, stores, Host())


def _args(kind: str) -> tuple[Any, ...]:
    return () if kind == "listen" else (PLAY_REQUEST,)


async def _refusable(
    lab: Lab, code: str, monkeypatch: pytest.MonkeyPatch
) -> tuple[dict[str, Any] | None, str, BeatTicket | None]:
    """Her lesson, put in the state in which the next call of her tool is refused with ``code``: the context to call with (``None``:
    her own), the service's sentence for it and the ticket the test itself holds out, if any."""
    context, held = None, None
    if code == "lesson_elsewhere":
        await lab.start_lesson()
        context, message = lab.rig.context(thread_id=lab.second_thread()), ELSEWHERE
    elif code == "out_of_turn":
        await lab.start_lesson()
        if lab.kind == "listen":
            lab.in_retention_check()
        refusal = await lab.service.begin_beat(lab.agent_id, lab.thread_id, lab.kind)
        assert isinstance(refusal, LessonRefusal) and refusal.code == "out_of_turn", refusal  # premise: the beat is not hers to take
        message = refusal.message
    elif code == "busy":
        await (lab.start_lesson() if lab.kind == "listen" else lab.in_attempt())
        held = await lab.service.begin_beat(lab.agent_id, lab.thread_id, lab.kind)
        assert isinstance(held, BeatTicket), held  # premise: a beat of hers is out
        message = BUSY
    else:
        await lab.start_lesson()
        message = PAUSE_SENTENCE
        if lab.kind == "play":
            lab.control.set_muted(lab.agent_id, True)
        else:  # S1's own check reads the mute first, so only a mute that lands after it reaches the service: after its reservation
            reserve = lab.store.reserve

            async def reserving_then_muted(**kwargs: Any) -> Any:
                reservation = await reserve(**kwargs)
                lab.control.set_muted(lab.agent_id, True)
                return reservation

            monkeypatch.setattr(lab.store, "reserve", reserving_then_muted)
    lab.watch.clear()
    return context, message, held


@pytest.mark.parametrize("kind", ["listen", "play"])
@pytest.mark.parametrize("code", REFUSAL_CODES)
async def test_a_refused_beat_gives_the_reason_the_sentence_and_no_fault_and_nothing_ran(
    tmp_path: Path, stores: Any, monkeypatch: pytest.MonkeyPatch, kind: str, code: str
) -> None:
    lab = await _lab_of(kind, tmp_path, stores)
    context, message, held = await _refusable(lab, code, monkeypatch)

    result = await lab.invoke(*(_args(kind) or (None,)), context=context)

    expected = (
        {"status": "not_listened", "reason": code, "message": message, "hearing": "muted" if code == "hearing_muted" else "on", "input_read": False}
        if kind == "listen"
        else {"status": "not_played", "reason": code, "message": message}
    )
    assert (result.output, result.error) == (expected, None)
    assert (lab.watch.completions, lab.watch.grants, lab.watch.committed) == ([], [], [])  # no beat, no hold, nothing kept
    assert lab.watch.reserved == lab.watch.discarded  # a recording the service reserved to look is given back
    if code == "hearing_muted" and kind == "listen":
        assert len(lab.watch.reserved) == 1  # premise: the mute landed after the reservation, which the refusal then gave back
    if kind == "listen":
        assert (lab.listener.calls, lab.listener.record_tos) == ([], [])
        lab.control.set_muted(lab.agent_id, False)  # (the mute of the one case does not stand in for S1's ticket)
        free = lab.control.begin_listen(lab.agent_id, killer=lambda reason: None)
        assert not isinstance(free, str)  # S1's ticket was never taken
        lab.control.finish_listen(free.listen_id)
    else:
        assert (lab.client.plays, lab.rig.records.calls) == ([], [])  # no sound and no take
    if held is not None:
        await lab.give_back(held)
    assert _held(lab.store) == set() and lab.floor.held is None


@pytest.mark.parametrize("kind", ["listen", "play"])
async def test_a_failing_begin_beat_runs_nothing_and_the_tool_answers_as_it_did_before_lessons(
    tmp_path: Path, stores: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    lab = await _lab_of(kind, tmp_path, stores)
    await lab.start_lesson()

    async def begin_beat(agent_id: str, thread_id: str, beat: str) -> Any:
        raise RuntimeError("the lesson service failed")

    monkeypatch.setattr(lab.service, "begin_beat", begin_beat)
    with caplog.at_level(logging.ERROR):
        result = await lab.invoke(*(_args(kind) or (None,)))

    if kind == "listen":
        assert result.output == _not_listened("analysis_failed") and result.error.startswith("analysis_failed")  # S1's, as if it had failed
        assert (lab.listener.calls, lab.listener.record_tos) == ([], [])
    else:
        assert result.output == {"status": "not_played", "reason": "host_failed", "message": HOST_FAILED_SENTENCE}  # S0's
        assert result.error.startswith("host_failed") and (lab.client.plays, lab.rig.records.calls) == ([], [])
    assert (lab.watch.grants, lab.watch.reserved, lab.watch.completions) == ([], [], [])
    assert any(item.levelno == logging.ERROR and item.exc_info is not None for item in caplog.records)  # the fault is in the log
    monkeypatch.undo()
    again = await lab.service.begin_beat(lab.agent_id, lab.thread_id, kind if kind == "listen" else "play")
    assert not isinstance(again, LessonRefusal) or again.code != "busy"  # the lesson is as it was, with nothing out


@pytest.mark.parametrize("busy", ["the listener is listening", "the music host is playing"])
async def test_a_listen_s1_finds_busy_before_it_asks_the_service_takes_no_ticket(tmp_path: Path, stores: Any, busy: str) -> None:
    listener = Recorder()
    lab = ListenLab(tmp_path, stores, listener, music_host=SimpleNamespace(playing=busy == "the music host is playing"))
    await lab.start_lesson()
    listener.listening = busy == "the listener is listening"

    result = await lab.invoke()

    assert (result.output, result.error) == (_not_listened("busy"), None)  # S1's own answer, with no block
    assert (lab.watch.tickets, lab.watch.reserved, lab.watch.grants, listener.calls) == ([], [], [], [])  # the service was never asked
    listener.listening = False
    again = await lab.service.begin_beat(lab.agent_id, lab.thread_id, "listen")
    assert isinstance(again, BeatTicket)  # nothing is out: the next beat takes the slot
    await lab.give_back(again)


# --------------------------------------------------------------------------- #
# A lesson the Captain ended while the listen ran (A99)
# --------------------------------------------------------------------------- #
async def test_a_lesson_ended_mid_listen_answers_the_closed_block_and_the_file_is_discarded(tmp_path: Path, stores: Any) -> None:
    listener = Recorder()
    listener.hold = asyncio.Event()
    lab = ListenLab(tmp_path, stores, listener)
    lesson_id = await lab.start_lesson()
    task = lab.start()
    await _within(listener.inside.wait())
    assert isinstance(await lab.service.end(lesson_id), dict)  # premise: the Captain's End, with her listen out, closes the lesson at once
    listener.hold.set()

    outcome = await lab.finish(task)

    (ticket,) = lab.watch.tickets
    output = outcome.result.output
    assert output["status"] == "heard"  # what she measured is still hers
    assert output["lesson"] == LessonFeedback(NEXT_SENTENCES["closed"], recorded=False).as_result()  # but the lesson has ended
    assert (lab.watch.committed, lab.watch.discarded, _held(lab.store)) == ([], [ticket.reservation], set())
    assert not ticket.reservation.path.exists() and await lab.store.list_recordings(lesson_id=lesson_id) == []  # no recording of it is kept


# --------------------------------------------------------------------------- #
# The floor serialises the two tools, in a lesson or not (D10)
# --------------------------------------------------------------------------- #
async def test_the_floor_serialises_the_two_tools_outside_a_lesson(tmp_path: Path, stores: Any) -> None:
    floor = AudioFloor()
    listener, client = Recorder(), Host()
    listen_rig = ListenRig(_dir(tmp_path, "listen"), listener)
    play_rig = await SynthRig.build(_dir(tmp_path, "play"), client=client)
    listen_rig.runtime.audio_floor = play_rig.runtime.audio_floor = floor  # one floor, and no lesson service

    listener.hold = asyncio.Event()  # a listen holds the floor: a play is refused ``busy``, and its take is dropped
    listening = asyncio.create_task(listen_rig.invoke())
    await _within(listener.inside.wait())
    assert floor.held == "capture"  # the listen's own hold is a capture
    played = await _within(play_rig.invoke(PLAY_REQUEST))
    assert (played.output["status"], played.output["reason"]) == ("not_played", "busy") and played.error is None
    # a listen holds the floor: she is told that, not that a phrase is playing; and the sentence passes S0's check of what the agent is shown
    assert played.output["message"] == LISTEN_RUNNING
    lowered = played.output["message"].lower()
    assert "violin" not in lowered and "you heard" not in lowered and "you hear it" not in lowered
    assert client.plays == [] and play_rig.records.names() == ["open_take", "discard_take"]  # nothing sounded, the take was dropped
    listener.hold.set()
    assert (await _within(listening)).output["status"] == "heard" and floor.held is None

    calls = len(listener.calls)  # a play holds the floor: a listen is refused as S1 refuses a busy one
    client.hold = asyncio.Event()
    playing = asyncio.create_task(play_rig.invoke(PLAY_REQUEST))
    await _within(client.in_play.wait())
    assert floor.held == "play"  # the play's own hold is a play
    refused = await _within(listen_rig.invoke())
    assert (refused.output, refused.error) == (_not_listened("busy"), None) and len(listener.calls) == calls
    client.hold.set()
    assert (await _within(playing)).output["status"] == "played" and floor.held is None


async def test_a_floor_held_for_a_play_tells_the_synth_another_phrase_is_playing(tmp_path: Path) -> None:
    floor, client = AudioFloor(), Host()
    play_rig = await SynthRig.build(_dir(tmp_path, "play"), client=client)
    play_rig.runtime.audio_floor = floor  # a floor, and no lesson service

    async with floor.hold("play", agent_id="the-other-tool"):  # another tool's play holds the floor
        played = await _within(play_rig.invoke(PLAY_REQUEST))

    assert (played.output["status"], played.output["reason"], played.error) == ("not_played", "busy", None)
    assert played.output["message"] == synth_phrase_tool.MESSAGES["busy"]  # a phrase is playing, and she is told so
    assert client.plays == [] and play_rig.records.names() == ["open_take", "discard_take"]  # nothing sounded, the take was dropped


# --------------------------------------------------------------------------- #
# What the agent reads of a result: the agentic loop's two adapters (``swe_harness/tool_call.py``)
# --------------------------------------------------------------------------- #
def _rendered(result: Any) -> dict[str, ToolCallResult]:
    """What the loop hands the model for a tool's result by each of its two adapters, the direct one and the capture that the delivery
    path makes, at the context bound the loop ships with (0: none). A fault is shown as its ``error`` alone; a dict, with ``str()``."""
    return {
        "from_tool_result": ToolCallResult.from_tool_result("call-1", result, 1.0, max_chars=0),
        "capture_tool_result": capture_tool_result("call-1", result, 1.0, max_chars=0).legacy_result(),
    }


HEARING_FAULTS = {
    "analysis_failed": RuntimeError("the hearing worker blew up"),
    "timeout": ListenOutcome("timeout", detail="the worker says so"),
}
SYNTH_FAULTS = {
    "silent": PlayOutcome("played", 3.0, -90.0, False, 4),
    "host_unavailable": PlayOutcome("host_unavailable", detail="the music host is down"),
}


@pytest.mark.parametrize("reason", HEARING_FAULTS)
async def test_a_hearing_fault_in_her_lesson_reaches_the_agent_as_s1s_text_alone(tmp_path: Path, stores: Any, reason: str) -> None:
    lab = ListenLab(tmp_path, stores, Recorder(HEARING_FAULTS[reason]))
    await lab.start_lesson()
    text = f"{reason}: {hearing_tool.MESSAGES[reason]}"

    in_lesson = await lab.invoke()
    block = lab.watch.completions[0].answer  # premise: the call was a beat of the lesson, and the service answered it with a block
    assert isinstance(block, LessonFeedback) and in_lesson.output.get("lesson") == block.as_result()  # which is in ``output``, for the record
    lab.detach()
    lesson_free = await lab.invoke()
    assert "lesson" not in lesson_free.output  # premise: nothing of a lesson reached this one

    shown, bare = _rendered(in_lesson), _rendered(lesson_free)
    for adapter in shown:
        assert bare[adapter].output, adapter  # premise: a fault outside a lesson is shown, and not as nothing
        assert (bare[adapter].output, bare[adapter].is_error) == (text, True), adapter
        assert (shown[adapter].output, shown[adapter].is_error) == (text, True), adapter  # in her lesson it is the same text, alone
        assert block.next_sentence and block.next_sentence not in shown[adapter].output, adapter


@pytest.mark.parametrize("reason", SYNTH_FAULTS)
async def test_a_synth_fault_in_her_lesson_reaches_the_agent_as_s0s_text_alone(tmp_path: Path, stores: Any, reason: str) -> None:
    lab = await PlayLab.build(tmp_path, stores, Host(SYNTH_FAULTS[reason]))
    await lab.in_attempt()
    text = f"{reason}: {synth_phrase_tool.MESSAGES[reason]}"

    in_lesson = await lab.invoke(PLAY_REQUEST)
    _fields, block = lab.watch.completions[0].answer  # premise: the call was a beat of the lesson, and the service answered it with a block
    assert isinstance(block, LessonFeedback) and in_lesson.output.get("lesson") == block.as_result()  # which is in ``output``, for the record
    lab.detach()
    lesson_free = await lab.invoke(PLAY_REQUEST)
    assert "lesson" not in lesson_free.output  # premise: nothing of a lesson reached this one

    shown, bare = _rendered(in_lesson), _rendered(lesson_free)
    for adapter in shown:
        assert bare[adapter].output, adapter  # premise: a fault outside a lesson is shown, and not as nothing
        assert (bare[adapter].output, bare[adapter].is_error) == (text, True), adapter
        assert (shown[adapter].output, shown[adapter].is_error) == (text, True), adapter  # in her lesson it is the same text, alone
        assert block.next_sentence and block.next_sentence not in shown[adapter].output, adapter


async def test_the_lesson_block_reaches_the_agent_on_a_result_that_is_not_a_fault(tmp_path: Path, stores: Any) -> None:
    """The block is read from the text the adapters render for a result with no ``error``: a dict, shown with ``str()``, so each of its
    strings appears as its ``repr()`` (one with an apostrophe and no double quote, as ``awaiting_phrase``'s, in double quotes)."""
    listener = Recorder(ListenOutcome("ok", reply=_reply([[40, None, 0.0, -90.0]]), ended_by="max_seconds"))
    listen = ListenLab(_dir(tmp_path, "listen"), stores, listener)
    await listen.start_lesson()
    play = await PlayLab.build(_dir(tmp_path, "play"), stores, Host())
    await play.in_attempt()

    nothing_heard = await listen.invoke()  # no sound is not a fault: the lesson still waits for the Captain's phrase
    listen.control.set_muted(listen.agent_id, True)
    muted = await listen.invoke()
    listen.control.set_muted(listen.agent_id, False)
    listener.outcome = OK_OPEN_A
    heard = await listen.invoke()
    played = await play.invoke(PLAY_REQUEST)

    legs = {
        "nothing heard": (nothing_heard, NEXT_SENTENCES["awaiting_phrase"]),
        "muted": (muted, PAUSE_SENTENCE),
        "heard": (heard, NEXT_SENTENCES["awaiting_attempt"]),
        "played": (played, NEXT_SENTENCES["awaiting_model"]),
    }
    for leg, (result, sentence) in legs.items():
        block = result.output.get("lesson")
        assert result.error is None and block is not None and block["next"].endswith(sentence), leg  # premise: no fault, the state's sentence
        assert block["recording_note"] == LESSON_OPEN_NOTE, leg
        for adapter, shown in _rendered(result).items():
            assert shown.is_error is False, (leg, adapter)
            assert repr(block["next"]) in shown.output and repr(LESSON_OPEN_NOTE) in shown.output, (leg, adapter)
    assert f'"{NEXT_SENTENCES["awaiting_phrase"]}"' in _rendered(nothing_heard)["from_tool_result"].output  # an apostrophe: double quotes


# --------------------------------------------------------------------------- #
# What the lesson is given of a listen
# --------------------------------------------------------------------------- #
async def test_the_lesson_is_given_the_phrases_her_result_reports_and_no_more(
    tmp_path: Path, stores: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    cap = hearing_tool.MAX_PHRASES
    monkeypatch.setattr(hearing_tool, "segment", lambda *_args, **_kwargs: _phrases(*((1,) * (cap + 1))))
    lab = ListenLab(tmp_path, stores, Recorder())
    await lab.start_lesson()

    result = await lab.invoke()

    (completion,) = lab.watch.completions
    assert len(result.output["phrases"]) == cap and result.output["truncated"] is True  # premise: her result is cut at the cap
    assert len(completion.phrases) == cap  # the lesson measures what she was told, not what the listener heard
    assert (await lab.lesson_json())["rounds"][0]["phrase"]["extra_phrases"] == cap - 1


# --------------------------------------------------------------------------- #
# What the two hooks share
# --------------------------------------------------------------------------- #
async def test_lesson_call_answers_what_the_service_answered() -> None:
    async def complete_listen() -> int:
        return 7

    assert await lesson_hook.lesson_call(complete_listen()) == 7


async def test_lesson_call_answers_nothing_for_a_failure_and_says_so_in_the_log(caplog: pytest.LogCaptureFixture) -> None:
    async def complete_listen() -> int:
        raise RuntimeError("the service failed")

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert await lesson_hook.lesson_call(complete_listen()) is None
    (logged,) = [item for item in caplog.records if item.name == LOGGER]
    assert logged.levelno == logging.ERROR and "complete_listen" in logged.getMessage() and logged.exc_info is not None
    assert not asyncio.current_task().cancelling()  # type: ignore[union-attr]  # and no cancellation was made up


async def test_lesson_call_lets_the_cancellation_of_its_caller_through() -> None:
    gate = asyncio.Event()

    async def waits() -> None:
        await gate.wait()

    task = asyncio.create_task(lesson_hook.lesson_call(waits()))
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()


async def test_lesson_call_raises_the_cancellation_a_failure_arrived_instead_of() -> None:
    async def fails_as_it_is_cancelled() -> None:
        asyncio.current_task().cancel()  # type: ignore[union-attr]  # the service's clean-up fails, and its error replaces the cancellation
        raise RuntimeError("the clean-up failed")

    seen: list[str] = []

    async def caller() -> None:
        # What the call did is noted inside the task: the loop ends a task whose cancellation was asked as cancelled whatever it did.
        try:
            await lesson_hook.lesson_call(fails_as_it_is_cancelled())
        except asyncio.CancelledError:
            seen.append("raised the cancellation")
            raise
        seen.append("answered")

    with pytest.raises(asyncio.CancelledError):
        await asyncio.create_task(caller())
    assert seen == ["raised the cancellation"]


async def test_lesson_call_does_not_take_a_cancellation_asked_before_it_for_its_own() -> None:
    async def fails() -> None:
        raise RuntimeError("the service failed")

    async def caller() -> Any:
        asyncio.current_task().cancel()  # type: ignore[union-attr]
        with contextlib.suppress(asyncio.CancelledError):
            await asyncio.sleep(0)  # it is delivered here and swallowed, and the caller's count of cancellations stays at one
        return await lesson_hook.lesson_call(fails())

    assert await asyncio.create_task(caller()) is None


async def test_hold_floor_without_a_floor_holds_nothing() -> None:
    async with lesson_hook.hold_floor(None, "capture", "ezri") as grant:
        assert grant is None


async def test_hold_floor_is_the_floors_own_hold_and_busy_while_it_is_taken() -> None:
    floor = AudioFloor()
    async with lesson_hook.hold_floor(floor, "capture", "ezri") as grant:
        assert isinstance(grant, FloorGrant) and floor.held == "capture"
        with pytest.raises(FloorBusy):
            async with lesson_hook.hold_floor(floor, "play", "ezri"):
                pytest.fail("a second hold was granted")
    assert floor.held is None
