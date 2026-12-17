"""AD-1378 S2 L4b1 to L4b2b4 (#1935): the lesson service's history side, its lesson that is open (start, end, next
round, skip retention, snapshot, expiry), the beat ticket (``begin_beat``, ``observe_muted``, ``offer_note``), the listen beat
(``complete_listen``) and the play beat (``complete_play``: the attempt, the retry and the retention check's play), over the real
recording store and stand-ins for the writer, the records store, the hearing control, the
floor and the event bus; the real writer, records store, hearing control, audio floor, conversation check and durable event
router where a stand-in would hide what they do. Contract sections 3 to 7, 12 and 15 of prompts/ad-1378-s2-the-lesson-loop.md.

Every lesson here is a real ``lesson.json`` in a real ``FilesystemRecordingStore`` over ``tmp_path``, with real committed WAVs.
The clock is injected and the zone is fixed (UTC-7), so the removal time of 2026-12-01T03:00:00Z is the local date 2026-11-30:
a note that says the UTC date would fail. A probe that finds nothing proves nothing, so a test that asserts an absence first
asserts the same probe finds the thing in a case built to have it.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import dataclasses
import hashlib
import inspect
import json
import logging
import math
import os
import re
import sys
import threading
import wave
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import PLAY_STATUSES, PlayOutcome, RecordingInfo
from probos.audio.expressive.protocol import SILENT_DBFS
from probos.audio.floor import AudioFloor, FloorGrant
from probos.audio.hearing.compare import compare_attempt
from probos.audio.hearing.features import HeardNote, HeardPhrase
from probos.audio.hearing.listener import ListenOutcome
from probos.audio.hearing.protocol import RecordingFailed, RecordingWritten
from probos.audio.recordings import IO_THREAD_PREFIX, LESSON_ID_RE, FilesystemRecordingStore, RecordingMeta, Reservation
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.config import LessonsConfig
from probos.event_persistence import ROUTED_CATEGORY
from probos.events import EventType
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin import practice_record as pr
from probos.skills.violin.lesson import (
    MAX_EVENT_IDS,
    PAUSE_SENTENCE,
    PAUSED,
    LessonService,
    ReconcileFindings,
    apply_removals,
    lesson_changed_payload,
    lesson_slug,
    normalise_timeline,
    phrase_key_of,
)
from probos.skills.violin.lesson_record import agent_label, parse_lesson, recording_ref, render_lesson
from probos.skills.violin.lesson_state import NEXT_SENTENCES, Event, LessonMachine, Transition
from probos.skills.violin.practice_record import PracticeRecordService
from probos.skills.violin.progress import lesson_stats
from probos.substrate.durable_events import DurableEventRouter
from probos.substrate.event_log import EventLog
from probos.tools.lesson_port import LESSON_OPEN_NOTE, LESSON_PAUSED_NOTE, BeatTicket, LessonFeedback, LessonRefusal, TakeLessonFields
from tests.test_ad1378_s0_practice_record import HOST, REQUEST as S0_REQUEST, _StubThreads, _performed, _row
from tests.test_ad1378_s2_lesson_beats import FAILURES, MODEL, RIGHT, WRONG_PITCH, as_s0_notes, heard_by, listened

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ad1378_s2_comparisons.json").read_text(encoding="utf-8"))
HEARD = FIXTURE["phrase"]["heard"]
CASES = FIXTURE["cases"]
SRC = Path(__file__).resolve().parents[1] / "src" / "probos"

AGENT = "agent-ezri"
OTHER_AGENT = "agent-other"
THREAD = "thread-1"
TIMELINE = "1a2b3c4d-0000-4000-8000-00000000000a"
EARLIER_TIMELINE = "5e6f7a8b-0000-4000-8000-00000000000b"
LESSON_A = "lesson-20261127T180000Z-0123abcd"
LESSON_B = "lesson-20261128T180000Z-89abcdef"
LESSON_C = "lesson-20261129T180000Z-aaaaaaaa"
LESSON_D = "lesson-20261130T180000Z-bbbbbbbb"
UTC_MINUS_7 = timezone(timedelta(hours=-7))
NOW = datetime(2026, 12, 1, 3, 0, 0, tzinfo=timezone.utc).timestamp()
NOW_ISO = "2026-12-01T03:00:00Z"
NOW_LOCAL_DATE = "2026-11-30"
STORE_T0 = 1_700_000_000.0
LOGGER = lesson_module.logger.name
HEADER = {
    "format": "probos.music.lesson",
    "v": 1,
    "label": "creative/music",
    "skill": "violin_by_ear",
    "framing": "Ezri, playing a synthesizer voice",
}


class _Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class _Timeline:
    """The vessel's instance id: a value the test can change, or an error."""

    def __init__(self, value: Any) -> None:
        self.value = value

    def __call__(self) -> Any:
        if isinstance(self.value, BaseException):
            raise self.value
        return self.value


class _Events:
    def __init__(self, order: list[str]) -> None:
        self.sent: list[tuple[EventType, dict[str, Any]]] = []
        self.fail: Exception | None = None
        self.on_emit: Callable[[EventType, dict[str, Any]], None] | None = None
        self._order = order

    def __call__(self, event: EventType, data: dict[str, Any]) -> None:
        self._order.append(f"emit:{event.value}")
        if self.on_emit is not None:
            self.on_emit(event, data)
        if self.fail is not None:
            raise self.fail
        self.sent.append((event, data))

    def of(self, event: EventType) -> list[dict[str, Any]]:
        return [data for kind, data in self.sent if kind is event]


class _Records:
    """Ship's Records as the writer and the reader see it: what is published is what is read back."""

    def __init__(self, order: list[str]) -> None:
        self.entries: dict[str, str] = {}
        self.published: list[dict[str, Any]] = []
        self.fail: Exception | None = None
        self.on_publish: Callable[[dict[str, Any]], None] | None = None
        self._order = order

    async def publish(
        self, author_callsign: str, topic_slug: str, content: str, *, medium: str, skill_id: str, **extra: Any
    ) -> str:
        path = f"creative/{author_callsign}/{topic_slug}.md"
        entry = {
            "path": path, "callsign": author_callsign, "slug": topic_slug, "content": content, "medium": medium,
            "skill_id": skill_id, "extra": extra,
        }
        self._order.append(f"publish:{path}")
        if self.on_publish is not None:
            self.on_publish(entry)
        if self.fail is not None:
            raise self.fail
        self.published.append(entry)
        self.entries[path] = content
        return path

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any] | None:
        content = self.entries.get(path)
        if content is None:
            return None
        extra = next((entry["extra"] for entry in reversed(self.published) if entry["path"] == path), {})
        frontmatter = {"classification": extra.get("classification", "ship"), **({"department": extra["department"]} if "department" in extra else {})}
        return {"frontmatter": frontmatter, "content": content, "path": path}


class _Callsigns:
    def get_callsign(self, agent_type: str) -> str:
        return "Ezri"


class _NoThreads:
    def list_messages(self, *args: Any, **kwargs: Any) -> list[Any]:
        raise AssertionError("the lesson service never reads a thread")


class _Hearing:
    """``HearingControl`` as the lesson service may use it: ``muted``, and nothing else. Any other attribute raises, so a test
    that runs the service shows it never calls ``set_muted`` or any other method of it."""

    def __init__(self) -> None:
        self.muted_agents: set[str] = set()
        self.reads: list[str] = []

    def muted(self, agent_id: str) -> bool:
        self.reads.append(agent_id)
        return agent_id in self.muted_agents

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the lesson service touched HearingControl.{name}; only muted() is its to call")


class _Floor:
    """``AudioFloor`` as the service may use it: ``signal_seen``, and nothing else."""

    def __init__(self) -> None:
        self.signal_seen = False

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the lesson service touched AudioFloor.{name}; only signal_seen is its to read")


class _Threads:
    """The conversation check the wiring hands the service: which agent is in which thread, and every question asked. While
    ``gate`` is set (an unset ``asyncio.Event``), every question waits for it."""

    def __init__(self) -> None:
        self.members: set[tuple[str, str]] = {(AGENT, THREAD), (OTHER_AGENT, THREAD)}
        self.asked: list[tuple[str, str]] = []
        self.error: Exception | None = None
        self.gate: asyncio.Event | None = None

    async def __call__(self, agent_id: str, thread_id: str) -> bool:
        self.asked.append((agent_id, thread_id))
        if self.gate is not None:
            await self.gate.wait()
        if self.error is not None:
            raise self.error
        return (agent_id, thread_id) in self.members


@dataclass
class World:
    root: Path
    store: FilesystemRecordingStore
    records: _Records
    events: _Events
    timeline: _Timeline
    service: LessonService
    order: list[str]
    clock: _Clock
    hearing: _Hearing
    floor: _Floor
    threads: _Threads
    config: LessonsConfig
    parts: dict[str, Any]  # what the service was built from: ``LessonService(**{**world.parts, "emit": ...})`` builds another


def _io_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if thread.name.startswith(IO_THREAD_PREFIX)]


@pytest.fixture
def world(tmp_path: Path) -> World:
    order: list[str] = []
    root = tmp_path / "lesson-recordings"
    store = FilesystemRecordingStore(root, clock=_Clock(STORE_T0))
    records, events, timeline = _Records(order), _Events(order), _Timeline(TIMELINE)
    clock, hearing, floor, threads = _Clock(NOW), _Hearing(), _Floor(), _Threads()
    config = LessonsConfig(enabled=True, crew_allowlist=["counselor"])
    takes = PracticeRecordService(records, _NoThreads(), _Callsigns(), clock=_Clock(NOW), records=records)
    parts: dict[str, Any] = {
        "recordings": store, "practice_records": takes, "writer": records, "timeline": timeline, "emit": events, "floor": floor,
        "hearing": hearing, "threads": threads, "callsigns": _Callsigns(), "config": config, "stasis_s_at_boot": 0.0,
        "clock": clock, "tz": UTC_MINUS_7,
    }
    yield World(root, store, records, events, timeline, LessonService(**parts), order, clock, hearing, floor, threads, config, parts)
    store.close()
    for thread in _io_threads():
        thread.join(timeout=5)
    assert not _io_threads(), "the recording store left its I/O thread running"


def _write_wav(path: Path, *, frames: int = 480) -> None:
    with wave.open(os.fspath(path), "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(3)
        writer.setframerate(48_000)
        writer.writeframes(bytes(range(3)) * frames)


async def _commit(world: World, lesson_id: str, beat: str, kind: str, *, agent_id: str = AGENT, timeline_id: str | None = TIMELINE) -> RecordingMeta:
    reservation = await world.store.reserve(lesson_id=lesson_id, kind=kind)
    _write_wav(reservation.path)
    return await world.store.commit(
        reservation,
        round=1,
        beat=beat,
        agent_id=agent_id,
        callsign="Ezri",
        label="The Captain's violin" if kind == "captain_instrument" else "Ezri, playing a synthesizer voice",
        timeline_id=timeline_id,
        source=None,
    )


def _started_at(lesson_id: str) -> str:
    stamp = lesson_id[len("lesson-") : len("lesson-") + 16]
    return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").strftime("%Y-%m-%dT%H:%M:%SZ")


def _measured(case: str, beat: str, lesson_id: str) -> dict[str, Any]:
    return {
        "against": {"lesson_id": lesson_id, "round": 1, "beat": beat, "listen_id": "listen-1"},
        "method": "probos.audio.hearing.compare v1",
        "comparison": copy.deepcopy(CASES[case]["comparison"]),
        "stats": copy.deepcopy(CASES[case]["stats"]),
        "note": "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error.",
    }


def _take_path(lesson_id: str, which: str) -> str:
    return f"creative/Ezri/music-take-{lesson_id[len('lesson-'):len('lesson-') + 16]}-{which * 8}.md"


def _take_record(take_id: str, ref: dict[str, Any] | None, measured: dict[str, Any], lesson_id: str) -> dict[str, Any]:
    """A take record with every field S0's ``_render`` reads, a verdict that holds the text that could break a record apart."""
    return {
        "format": "probos.music.take",
        "v": 1,
        "label": "creative/music",
        "skill": "violin_by_ear",
        "framing": "Ezri, playing a synthesizer voice",
        "audio_kept": False,
        "recording": ref,
        "take_id": take_id,
        "callsign": "Ezri",
        "requested_at": "2026-11-29T18:01:00.000Z",
        "outcome": "played",
        "played_seconds": 4.25,
        "instrument": {"name": "SWAM Violin 3"},
        "phrase": {"title": "Twinkle", "key": "D major", "tempo_bpm": 80, "time_signature": "4/4", "notes": [{"pitch": "D4"}]},
        "verdict": {
            "status": "bound",
            "source": "captain_chat",
            "messages": [{"id": "m1", "at": "2026-11-29T18:02:00.000Z", "text": "Lovely.\n| pipe |\n```json\n{\"a\": 1}\n```\nÜnï ♪", "truncated": False}],
        },
        "measured": measured,
        "round": {"lesson_id": lesson_id, "round": 1, "beat": "attempt"},
        "session": lesson_id,
        "practice": None,
    }


def _record_of(content: str) -> dict[str, Any]:
    start = content.index("\n```json\n") + len("\n```json\n")
    return json.loads(content[start : content.rindex("\n```")])


async def _lesson(
    world: World,
    lesson_id: str,
    *,
    shape: str = "full",
    status: str = "closed",
    timeline_id: str | None = TIMELINE,
    agent_id: str = AGENT,
    phrase_key: str = "twinkle-1",
) -> SimpleNamespace:
    """A lesson written as ``lesson.json``, with the recordings its refs name committed in the store.

    ``full``: one completed round (phrase, attempt, model, retry), the attempt and the retry with take records. ``open``: one
    open round (phrase and attempt). ``phrase``: a round that heard a phrase and no model. ``empty``: no round.
    """
    metas: dict[str, RecordingMeta] = {}
    rounds: list[dict[str, Any]] = []
    if shape in ("full", "open", "phrase"):
        beats = {"phrase": "captain_instrument"}
        if shape in ("full", "open"):
            beats["attempt"] = "agent_synth"
        if shape == "full":
            beats.update(model="captain_instrument", retry="agent_synth")
        for beat, kind in beats.items():
            metas[beat] = await _commit(world, lesson_id, beat, kind, agent_id=agent_id, timeline_id=timeline_id)
        block: dict[str, Any] = {"listen_id": "listen-1", "heard": copy.deepcopy(HEARD), "recording": recording_ref(metas["phrase"])}
        rnd: dict[str, Any] = {
            "round": 1,
            "started_at": _started_at(lesson_id),
            "ended_at": None,
            "completed": None,
            "closed_by": None,
            "phrase": block,
            "events": [],
        }
        if "attempt" in metas:
            rnd["attempt"] = {
                "take_id": "take-attempt",
                "record": _take_path(lesson_id, "a"),
                "notes": copy.deepcopy(CASES["one_wrong_note"]["attempt"]),
                "measured": _measured("one_wrong_note", "phrase", lesson_id),
                "recording": recording_ref(metas["attempt"]),
            }
            world.records.entries[_take_path(lesson_id, "a")] = pr._render(
                _take_record("take-attempt", recording_ref(metas["attempt"]), rnd["attempt"]["measured"], lesson_id)
            )
        if "model" in metas:
            rnd["model"] = {"listen_id": "listen-2", "heard": copy.deepcopy(HEARD), "recording": recording_ref(metas["model"])}
            rnd["retry"] = {
                "take_id": "take-retry",
                "record": _take_path(lesson_id, "b"),
                "notes": copy.deepcopy(CASES["all_right"]["attempt"]),
                "measured": _measured("all_right", "model", lesson_id),
                "recording": recording_ref(metas["retry"]),
            }
            world.records.entries[_take_path(lesson_id, "b")] = pr._render(
                _take_record("take-retry", recording_ref(metas["retry"]), rnd["retry"]["measured"], lesson_id)
            )
            rnd.update(ended_at=_started_at(lesson_id), completed=True, closed_by="retry", verdict={"take_id": "take-retry", "status": "pending"})
        rounds.append(rnd)
    state = {
        **HEADER,
        "lesson_id": lesson_id,
        "agent_id": agent_id,
        "agent_type": "counselor",
        "callsign": "Ezri",
        "thread_id": "thread-1",
        "phrase_key": phrase_key,
        "phrase_label": "Twinkle, phrase 1",
        "started_at": _started_at(lesson_id),
        "ended_at": None if status == "open" else _started_at(lesson_id),
        "status": status,
        "ended_by": None if status == "open" else "captain",
        "state": "awaiting_attempt" if status == "open" else "closed",
        "timeline_id": timeline_id,
        "pauses": [],
        "tts_signal": "seen",
        "start_check": {"ok": True, "findings": []},
        "retention": None,
        "rounds": rounds,
        "summary": {"rounds_completed": sum(1 for r in rounds if r["completed"])},
    }
    await world.store.write_lesson(lesson_id, state)
    return SimpleNamespace(state=state, metas=metas)


def _read_lesson(world: World, lesson_id: str) -> dict[str, Any]:
    return json.loads((world.root / lesson_id / "lesson.json").read_text(encoding="utf-8"))


def _tree(root: Path) -> dict[str, str]:
    """Every file under ``root`` by relative path, with its digest: what a test that must change nothing compares."""
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _changed(before: Any, after: Any, path: str = "") -> set[str]:
    """The leaf paths at which two JSON values differ."""
    if isinstance(before, dict) and isinstance(after, dict):
        found: set[str] = set()
        for key in before.keys() | after.keys():
            found |= _changed(before.get(key), after.get(key), f"{path}.{key}" if path else key)
        return found
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        return {leaf for index, (a, b) in enumerate(zip(before, after)) for leaf in _changed(a, b, f"{path}[{index}]")}
    return set() if before == after else {path}


def _check(world: World, agent_id: str = AGENT, phrase_key: str = "twinkle-1"):
    return world.service._history.check(agent_id=agent_id, phrase_key=phrase_key)


def _lock(path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Hold ``path`` open so that it cannot be removed (Windows refuses), or make ``os.unlink`` refuse it elsewhere."""
    handle = open(path, "rb")  # noqa: SIM115 - the open handle is the point
    real_unlink = os.unlink
    if sys.platform != "win32":

        def refuse(target, *args, **kwargs):
            if os.fspath(target) == os.fspath(path):
                raise PermissionError(13, "locked (simulated off Windows)")
            return real_unlink(target, *args, **kwargs)

        monkeypatch.setattr(os, "unlink", refuse)

    def release() -> None:
        handle.close()
        monkeypatch.setattr(os, "unlink", real_unlink)

    return release


def _wav_of(world: World, meta: RecordingMeta) -> Path:
    return world.root / meta.lesson_id / f"{meta.recording_id}.wav"


def _sidecar_of(world: World, meta: RecordingMeta) -> dict[str, Any]:
    return json.loads((world.root / meta.lesson_id / f"{meta.recording_id}.json").read_text(encoding="utf-8"))


# -- removal (D9) ----------------------------------------------------------------------------------------------------------


async def test_removal_keeps_figures_and_marks_record(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    attempt, retry = lesson.metas["attempt"], lesson.metas["retry"]
    before = _read_lesson(world, LESSON_C)
    series_before = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1")
    assert series_before["rows"][0]["first_attempt"]["note_errors"] == 1  # premise: the figure the removal must not touch

    outcomes = await world.service.remove_recordings([attempt.recording_id])

    assert outcomes == {attempt.recording_id: "removed"}
    assert not _wav_of(world, attempt).exists() and _wav_of(world, retry).exists()
    assert _sidecar_of(world, attempt)["removed_by_captain_at"] == NOW_ISO
    after = _read_lesson(world, LESSON_C)
    base = "rounds[0].attempt.recording."
    # L4b2b3a (A62, A121): a rewrite of the lesson record also refreshes each verdict still pending from its retry take record, and the
    # fixture's retry take record shows ``bound``: the removal's own change is the three fields of the ref, and nothing else moves.
    assert _changed(before, after) == {base + "status", base + "removed_by_captain_at", base + "removed_note", "rounds[0].verdict.status"}
    assert before["rounds"][0]["verdict"] == {"take_id": "take-retry", "status": "pending"}  # premise: it was pending
    assert after["rounds"][0]["verdict"] == {"take_id": "take-retry", "status": "bound"}  # and it keeps the take it names
    ref = after["rounds"][0]["attempt"]["recording"]
    assert (ref["status"], ref["removed_by_captain_at"]) == ("removed", NOW_ISO)
    assert ref["removed_note"] == f"removed by the Captain on {NOW_LOCAL_DATE}"  # the local date: the UTC date is 2026-12-01
    assert (ref["kind"], ref["seconds"], ref["sha256"]) == (attempt.kind, attempt.seconds, attempt.sha256)
    assert after["rounds"][0]["attempt"]["measured"] == before["rounds"][0]["attempt"]["measured"]
    assert await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1") == series_before


async def test_removal_republishes_the_lesson_entry_from_the_same_state(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    await world.service.remove_recordings([lesson.metas["model"].recording_id])

    (entry,) = world.records.published
    assert (entry["path"], entry["medium"], entry["skill_id"]) == (
        "creative/Ezri/music-lesson-20261129T180000Z-aaaaaaaa.md",
        "music",
        "violin_by_ear",
    )
    assert parse_lesson(entry["content"]) == _read_lesson(world, LESSON_C)
    assert "lesson 2026-11-29, Twinkle, phrase 1" in entry["content"]  # rendered in the service's zone (UTC-7)


async def test_removal_marks_the_take_record_and_keeps_the_verdict(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    path, other = _take_path(LESSON_C, "a"), _take_path(LESSON_C, "b")
    before, untouched = world.records.entries[path], world.records.entries[other]

    await world.service.remove_recordings([lesson.metas["attempt"].recording_id])

    after = _record_of(world.records.entries[path])
    expected = _record_of(before)
    expected["recording"] = {
        **expected["recording"],
        "status": "removed",
        "removed_by_captain_at": NOW_ISO,
        "removed_note": f"removed by the Captain on {NOW_LOCAL_DATE}",
    }
    assert after == expected  # the figures, the round, the session and the verdict's words are as they were
    assert "```json" in after["verdict"]["messages"][0]["text"]  # premise: the verdict holds the text that could break a record
    assert world.records.entries[other] == untouched  # another take's record is not touched
    assert _read_lesson(world, LESSON_C)["rounds"][0]["attempt"]["recording"]["removed_note"] == after["recording"]["removed_note"]


async def test_removal_emits_ids_time_and_lessons_never_a_path(world: World) -> None:
    first = await _lesson(world, LESSON_B)
    second = await _lesson(world, LESSON_C)
    ids = [first.metas["phrase"].recording_id, second.metas["phrase"].recording_id, second.metas["model"].recording_id]

    await world.service.remove_recordings(ids)

    assert world.events.sent == [
        (EventType.LESSON_RECORDINGS_REMOVED, {"recording_ids": ids, "removed_at": NOW_ISO, "lesson_ids": [LESSON_B, LESSON_C]})
    ]
    text = json.dumps(world.events.sent[0][1])
    assert not re.search(r"[\\/]|\.wav|lesson-recordings", text)


async def test_removing_what_is_already_removed_announces_nothing_and_changes_no_figure(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    rid = lesson.metas["phrase"].recording_id
    await world.service.remove_recordings([rid])
    marked = _read_lesson(world, LESSON_C)

    again = await world.service.remove_recordings([rid])

    assert again == {rid: "already_removed"}
    assert _read_lesson(world, LESSON_C) == marked
    assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1


async def test_a_repeat_completes_the_marks_a_failed_publication_left(world: World, caplog: pytest.LogCaptureFixture) -> None:
    lesson = await _lesson(world, LESSON_C)
    attempt = lesson.metas["attempt"]
    world.records.fail = RuntimeError("git is down")
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        outcomes = await world.service.remove_recordings([attempt.recording_id])

    assert outcomes == {attempt.recording_id: "removed"}  # the removal is done, so it is not turned into an error
    assert _read_lesson(world, LESSON_C)["rounds"][0]["attempt"]["recording"]["status"] == "removed"  # lesson.json is the authority
    texts = [record.getMessage() for record in caplog.records if record.name == LOGGER]
    assert any("Ship's Records entry of lesson" in text and LESSON_C in text for text in texts)
    assert any("take record of recording" in text and attempt.recording_id in text for text in texts)
    assert _record_of(world.records.entries[_take_path(LESSON_C, "a")])["recording"]["status"] == "kept"  # premise: still stale

    world.records.fail = None
    assert await world.service.remove_recordings([attempt.recording_id]) == {attempt.recording_id: "already_removed"}

    assert _record_of(world.records.entries[_take_path(LESSON_C, "a")])["recording"]["status"] == "removed"
    (lesson_entry,) = [entry for entry in world.records.published if "music-lesson-" in entry["path"]]
    assert parse_lesson(lesson_entry["content"]) == _read_lesson(world, LESSON_C)  # the repeat published the entry that failed
    assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1


async def test_removing_an_unknown_recording_does_nothing(world: World) -> None:
    await _lesson(world, LESSON_C)
    before = _tree(world.root)

    outcomes = await world.service.remove_recordings(["rec-20261129T180000Z-ffffffff", "not-a-recording-id"])

    assert outcomes == {"rec-20261129T180000Z-ffffffff": "not_found", "not-a-recording-id": "not_found"}
    assert _tree(world.root) == before
    assert world.events.sent == [] and world.records.published == []


async def test_removal_of_a_locked_recording_is_pending_and_marked(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    attempt = lesson.metas["attempt"]
    release = _lock(_wav_of(world, attempt), monkeypatch)
    try:
        outcomes = await world.service.remove_recordings([attempt.recording_id])
        assert outcomes == {attempt.recording_id: "pending_unlink"}
        assert _wav_of(world, attempt).exists()  # premise: the lock held the file back
        assert _sidecar_of(world, attempt)["pending_unlink"] is True
        assert _read_lesson(world, LESSON_C)["rounds"][0]["attempt"]["recording"]["status"] == "removed"
        assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1
    finally:
        release()

    assert await world.service.remove_recordings([attempt.recording_id]) == {attempt.recording_id: "already_removed"}
    assert not _wav_of(world, attempt).exists()  # the request's own listing finished the unlink the lock had held back
    assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1  # the unlink finishing is not another removal


async def test_an_unlink_that_finishes_on_a_repeat_is_not_announced_twice(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    attempt = lesson.metas["attempt"]
    release = _lock(_wav_of(world, attempt), monkeypatch)
    try:
        assert await world.service.remove_recordings([attempt.recording_id]) == {attempt.recording_id: "pending_unlink"}
        stale = [meta for meta in await world.store.list_recordings() if meta.recording_id == attempt.recording_id]
    finally:
        release()
    assert [meta.pending_unlink for meta in stale] == [True]  # premise: the listing the repeat will start from still says pending
    real = world.store.list_recordings
    listed: list[int] = []

    async def first_stale(**kwargs: Any) -> Any:
        listed.append(1)
        return stale if len(listed) == 1 else await real(**kwargs)

    monkeypatch.setattr(world.store, "list_recordings", first_stale)

    outcomes = await world.service.remove_recordings([attempt.recording_id])

    assert outcomes == {attempt.recording_id: "removed"}  # this request's unlink is the one that finished
    assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1  # it was tombstoned, and announced, by the first request


async def test_a_recording_with_no_lesson_record_is_removed_and_nothing_else_is_written(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    orphan = await _commit(world, LESSON_C, "phrase", "captain_instrument")  # a recording whose lesson has no lesson.json
    assert not (world.root / LESSON_C / "lesson.json").exists()

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        outcomes = await world.service.remove_recordings([orphan.recording_id])

    assert outcomes == {orphan.recording_id: "removed"}
    assert not (world.root / LESSON_C / "lesson.json").exists() and world.records.published == []  # nothing is reconstructed
    assert world.events.of(EventType.LESSON_RECORDINGS_REMOVED)[0]["lesson_ids"] == [LESSON_C]
    assert any("no readable lesson record" in record.getMessage() for record in caplog.records)


async def test_a_store_failure_part_way_settles_what_was_removed_then_raises(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    first, second = lesson.metas["phrase"], lesson.metas["model"]
    real = world.store.remove_by_captain

    async def flaky(recording_id: str, *, at: Any) -> Any:
        if recording_id == second.recording_id:
            raise OSError("the volume went away")
        return await real(recording_id, at=at)

    monkeypatch.setattr(world.store, "remove_by_captain", flaky)

    with pytest.raises(OSError, match="volume went away"):
        await world.service.remove_recordings([first.recording_id, second.recording_id])

    refs = _read_lesson(world, LESSON_C)["rounds"][0]
    assert refs["phrase"]["recording"]["status"] == "removed" and refs["model"]["recording"]["status"] == "kept"
    assert world.events.of(EventType.LESSON_RECORDINGS_REMOVED)[0]["recording_ids"] == [first.recording_id]
    assert _wav_of(world, second).exists()


async def test_a_recording_named_twice_in_one_request_is_removed_once(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    rid = lesson.metas["phrase"].recording_id
    calls: list[str] = []
    real = world.store.remove_by_captain

    async def counting(recording_id: str, *, at: Any) -> Any:
        calls.append(recording_id)
        return await real(recording_id, at=at)

    monkeypatch.setattr(world.store, "remove_by_captain", counting)

    outcomes = await world.service.remove_recordings([rid, rid])

    assert outcomes == {rid: "removed"} and calls == [rid]  # kills Lr1: a repeat would answer already_removed for it
    assert [event["recording_ids"] for event in world.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [[rid]]


async def test_a_store_failure_stops_the_request_and_the_ids_after_it_are_not_attempted(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    first, second, third = lesson.metas["phrase"], lesson.metas["model"], lesson.metas["attempt"]
    real = world.store.remove_by_captain
    attempted: list[str] = []

    async def flaky(recording_id: str, *, at: Any) -> Any:
        attempted.append(recording_id)
        if recording_id == second.recording_id:
            raise OSError("the volume went away")
        return await real(recording_id, at=at)

    monkeypatch.setattr(world.store, "remove_by_captain", flaky)

    with pytest.raises(OSError, match="volume went away"):
        await world.service.remove_recordings([first.recording_id, second.recording_id, third.recording_id])

    assert attempted == [first.recording_id, second.recording_id]  # kills Lr13: the third is never attempted
    refs = _read_lesson(world, LESSON_C)["rounds"][0]
    assert (refs["phrase"]["recording"]["status"], refs["model"]["recording"]["status"], refs["attempt"]["recording"]["status"]) == (
        "removed", "kept", "kept",
    )
    assert world.events.of(EventType.LESSON_RECORDINGS_REMOVED)[0]["recording_ids"] == [first.recording_id]
    assert _wav_of(world, third).exists() and not _wav_of(world, first).exists()


async def test_a_lesson_json_that_cannot_be_written_is_logged_and_the_removal_stands(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson = await _lesson(world, LESSON_C)
    before = _tree(world.root / LESSON_C)["lesson.json"]

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        outcomes = await world.service.remove_recordings([lesson.metas["phrase"].recording_id])

    assert outcomes == {lesson.metas["phrase"].recording_id: "removed"}
    assert _tree(world.root / LESSON_C)["lesson.json"] == before
    assert world.records.published == []  # no entry is published ahead of lesson.json
    assert any("lesson.json of" in record.getMessage() and LESSON_C in record.getMessage() for record in caplog.records)


async def test_a_failed_event_is_logged_and_never_undoes_the_removal(world: World, caplog: pytest.LogCaptureFixture) -> None:
    lesson = await _lesson(world, LESSON_C)
    world.events.fail = RuntimeError("bus closed")
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        outcomes = await world.service.remove_recordings([lesson.metas["phrase"].recording_id])

    assert outcomes[lesson.metas["phrase"].recording_id] == "removed"
    assert _read_lesson(world, LESSON_C)["rounds"][0]["phrase"]["recording"]["status"] == "removed"
    assert any("lesson_recordings_removed" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(
    "bad", [[], "rec-20261129T180000Z-ffffffff", [1], [None], ["rec-20261129T180000Z-ffffffff"] * 51, {"rec-20261129T180000Z-ffffffff"}, b"x"]
)
async def test_removal_refuses_what_is_not_a_list_of_one_to_fifty_ids(world: World, bad: Any) -> None:
    with pytest.raises(ValueError):
        await world.service.remove_recordings(bad)
    assert world.events.sent == []


async def test_removal_names_each_id_once_and_accepts_fifty(world: World) -> None:
    ids = [f"rec-20261129T180000Z-{index:08x}" for index in range(50)]
    outcomes = await world.service.remove_recordings(ids)
    assert list(outcomes) == ids and set(outcomes.values()) == {"not_found"}
    assert await world.service.remove_recordings([ids[0], ids[0]]) == {ids[0]: "not_found"}


@pytest.mark.process_timing(reason="the removal must reach its announcement within 5 s, and the held-back marking is watched for 0.5 s")
async def test_concurrent_removals_do_not_lose_a_mark(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    first, second = lesson.metas["phrase"], lesson.metas["model"]
    reads: list[int] = []
    real_read = world.store.read_lessons

    async def counting_read(**kwargs: Any) -> Any:
        reads.append(1)
        return await real_read(**kwargs)

    monkeypatch.setattr(world.store, "read_lessons", counting_read)
    await world.service._lock.acquire()  # what the beats side will hold while it writes the lesson
    task = asyncio.create_task(world.service.remove_recordings([first.recording_id]))
    for _ in range(500):
        await asyncio.sleep(0.01)
        if world.events.sent:  # the store has removed it and announced it; the marking is what must wait
            break
    assert world.events.sent, "the removal never reached its announcement"
    for _ in range(50):  # half a second, against the few milliseconds the marking takes when nothing holds it back
        await asyncio.sleep(0.01)
        if reads:
            break
    assert reads == [] and _read_lesson(world, LESSON_C)["rounds"][0]["phrase"]["recording"]["status"] == "kept"
    world.service._lock.release()
    await task
    await world.service.remove_recordings([second.recording_id])

    rounds = _read_lesson(world, LESSON_C)["rounds"][0]
    assert (rounds["phrase"]["recording"]["status"], rounds["model"]["recording"]["status"]) == ("removed", "removed")


@pytest.mark.parametrize("when", ["before_the_store_acts", "while_the_store_acts", "cancelled_again_while_settling"])
async def test_a_cancelled_removal_announces_and_marks_what_was_removed_then_re_raises(
    world: World, monkeypatch: pytest.MonkeyPatch, when: str
) -> None:
    lesson = await _lesson(world, LESSON_C)
    first, second, third = lesson.metas["attempt"], lesson.metas["phrase"], lesson.metas["model"]
    real, real_write = world.store.remove_by_captain, world.store.write_lesson
    attempted: list[str] = []

    async def cancelled_at_the_second(recording_id: str, *, at: Any) -> Any:
        attempted.append(recording_id)
        if recording_id == second.recording_id:
            asyncio.current_task().cancel()  # the client went away while the request was at its second recording
            if when == "before_the_store_acts":
                await asyncio.sleep(0)  # the cancellation lands here, before the store was called
        return await real(recording_id, at=at)  # otherwise it lands in the store, which finishes its call before it raises

    async def write_after_another_cancel(lesson_id: str, data: dict[str, Any]) -> None:
        task.cancel()
        await asyncio.sleep(0)
        await real_write(lesson_id, data)

    monkeypatch.setattr(world.store, "remove_by_captain", cancelled_at_the_second)
    if when == "cancelled_again_while_settling":
        monkeypatch.setattr(world.store, "write_lesson", write_after_another_cancel)
    task = asyncio.create_task(world.service.remove_recordings([first.recording_id, second.recording_id, third.recording_id]))

    with pytest.raises(asyncio.CancelledError):
        await task

    removed = [first] if when == "before_the_store_acts" else [first, second]
    assert attempted == [first.recording_id, second.recording_id]  # the third is never attempted
    assert [not _wav_of(world, meta).exists() for meta in (first, second)] == [True, when != "before_the_store_acts"]  # premise
    assert _wav_of(world, third).exists()
    assert [event["recording_ids"] for event in world.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [
        [meta.recording_id for meta in removed]
    ]
    rounds = _read_lesson(world, LESSON_C)["rounds"][0]
    assert (rounds["attempt"]["recording"]["status"], rounds["phrase"]["recording"]["status"], rounds["model"]["recording"]["status"]) == (
        "removed", "removed" if len(removed) == 2 else "kept", "kept",
    )
    assert _record_of(world.records.entries[_take_path(LESSON_C, "a")])["recording"]["status"] == "removed"  # the take record too


async def test_overlapping_removal_requests_announce_one_removal_once(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    attempt = (await _lesson(world, LESSON_C)).metas["attempt"]
    release = _lock(_wav_of(world, attempt), monkeypatch)
    try:
        results = await asyncio.gather(
            world.service.remove_recordings([attempt.recording_id]), world.service.remove_recordings([attempt.recording_id])
        )
        assert _wav_of(world, attempt).exists()  # premise: the held file keeps the unlink pending, so both requests see a removal
        assert {outcome for result in results for outcome in result.values()} <= {"pending_unlink", "already_removed"}
    finally:
        release()

    assert [event["recording_ids"] for event in world.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [[attempt.recording_id]]


async def test_the_start_check_changes_nothing_but_what_the_store_finishes_for_the_captain(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson = await _lesson(world, LESSON_C)
    removed = lesson.metas["attempt"]
    declined = await world.store.reserve(lesson_id=LESSON_C, kind="captain_instrument")
    _write_wav(declined.path)
    part = Path(str(declined.path) + ".part")
    part.write_bytes(b"half a wav")
    marker = world.root / LESSON_C / f"{declined.recording_id}.discard"
    orphan = await world.store.reserve(lesson_id=LESSON_C, kind="agent_synth")
    _write_wav(orphan.path)  # a capture no sidecar names: a reconcile would adopt it, the check must not
    release_wav, release_part = _lock(_wav_of(world, removed), monkeypatch), _lock(part, monkeypatch)
    try:
        assert await world.service.remove_recordings([removed.recording_id]) == {removed.recording_id: "pending_unlink"}
        assert await world.store.discard_uncommitted(declined) == "discard_pending"
    finally:
        release_part()
        release_wav()
    assert _wav_of(world, removed).exists() and part.exists() and marker.exists() and declined.path.exists()  # premise: both are pending
    before = _tree(world.root)
    sidecar = f"{LESSON_C}/{removed.recording_id}.json"
    events, entries = len(world.events.sent), len(world.records.published)

    check = await _check(world)

    after = _tree(world.root)
    assert check.ok and check.findings == ()  # what the Captain removed is explained, and a declined capture is no recording of a lesson
    assert sorted(set(before) - set(after)) == sorted(
        f"{LESSON_C}/{name}" for name in (f"{removed.recording_id}.wav", f"{declined.recording_id}.wav", f"{declined.recording_id}.wav.part", f"{declined.recording_id}.discard")
    )  # the store finished what was already decided
    assert set(after) - set(before) == set()  # nothing is created
    assert {path for path in after if after[path] != before[path]} == {sidecar}  # the one sidecar that said "pending"
    assert (len(world.events.sent), len(world.records.published)) == (events, entries)


async def _commit_many(world: World, count: int) -> list[RecordingMeta]:
    """``count`` real recordings committed through the real store, spread over two lessons that have no lesson.json."""
    return [await _commit(world, (LESSON_A, LESSON_B)[index % 2], "phrase", "captain_instrument") for index in range(count)]


@pytest.mark.parametrize(("count", "sizes"), [(1, [1]), (25, [25]), (26, [25, 1]), (50, [25, 25])])
async def test_a_removal_is_announced_in_events_of_at_most_twenty_five_recordings_in_the_order_removed(
    world: World, count: int, sizes: list[int]
) -> None:
    metas = await _commit_many(world, count)
    ids = [meta.recording_id for meta in metas]
    assert MAX_EVENT_IDS == 25 and len(set(ids)) == count  # premise: the recordings are real and distinct

    outcomes = await world.service.remove_recordings(ids)

    assert list(outcomes) == ids and set(outcomes.values()) == {"removed"}  # premise: the store removed each of them
    events = world.events.of(EventType.LESSON_RECORDINGS_REMOVED)
    assert [len(event["recording_ids"]) for event in events] == sizes
    assert [rid for event in events for rid in event["recording_ids"]] == ids  # exactly the ids asked, once each, in order
    lessons = {meta.recording_id: meta.lesson_id for meta in metas}
    assert [event["lesson_ids"] for event in events] == [
        list(dict.fromkeys(lessons[rid] for rid in event["recording_ids"])) for event in events
    ]
    assert all(set(event) == {"recording_ids", "removed_at", "lesson_ids"} for event in events)  # the payload keys are unchanged


async def test_a_fifty_recording_removal_reaches_the_durable_log_whole(world: World, tmp_path: Path) -> None:
    metas = await _commit_many(world, 50)
    ids = [meta.recording_id for meta in metas]
    log = EventLog(tmp_path / "events.db")
    await log.start()
    try:
        router = DurableEventRouter(log)
        router.bind_loop(asyncio.get_running_loop())

        def emit(event: EventType, data: dict[str, Any]) -> None:
            router.offer({"type": event.value, "data": data, "timestamp": NOW})

        service = LessonService(**{**world.parts, "emit": emit})
        assert set((await service.remove_recordings(ids)).values()) == {"removed"}  # premise: fifty ids, more than 31, were removed
        stats = await router.drain(wait_budget_s=5.0)
        rows = await log.query_structured(category=ROUTED_CATEGORY, event="lesson_recordings_removed", limit=10)
    finally:
        await log.stop()

    assert stats.written == 2 and len(rows) == 2
    stored = [rid for row in sorted(rows, key=lambda item: item["id"]) for rid in row["data"]["payload"]["recording_ids"]]
    assert stored == ids  # all fifty, once each: a single fifty-id event kept 31 of them and a truncation mark
    assert "_truncated" not in json.dumps([row["data"] for row in rows])


def test_apply_removals_is_idempotent_and_touches_only_the_ref() -> None:
    meta = RecordingMeta(
        recording_id="rec-20261129T180000Z-0a0a0a0a", lesson_id=LESSON_C, round=1, beat="attempt", kind="agent_synth",
        agent_id=AGENT, callsign="Ezri", timeline_id=TIMELINE, label=None, created_at="2026-11-29T18:00:00Z", sample_rate=48000,
        channels=1, frames=480, seconds=0.01, sample_format="pcm_s24le", bytes=1442, sha256="ab" * 32, source={}, note=None,
        removed_by_captain_at=NOW_ISO, pending_unlink=True,
    )
    kept = {**meta.as_dict(), "removed_by_captain_at": None}
    state = {
        "rounds": [
            {"attempt": {"record": "creative/Ezri/music-take-20261129T180000Z-aaaaaaaa.md", "measured": {"stats": {"note_errors": 1}}, "recording": recording_ref(kept)}},
            {"phrase": {"recording": recording_ref(kept)}, "earlier": [recording_ref(kept)]},
        ]
    }
    before = copy.deepcopy(state)

    marks = apply_removals(state, {meta.recording_id: meta}, tz=UTC_MINUS_7)

    assert marks.changed and [(take.record_path, take.recording_id) for take in marks.takes] == [
        ("creative/Ezri/music-take-20261129T180000Z-aaaaaaaa.md", meta.recording_id)
    ]
    assert {path.rsplit(".", 1)[-1] for path in _changed(before, state)} == {"status", "removed_by_captain_at", "removed_note"}
    assert len(_changed(before, state)) == 9  # three refs, three fields each
    assert state["rounds"][0]["attempt"]["recording"]["status"] == "removed"  # a lock does not make it "pending_unlink" in a record
    again = apply_removals(state, {meta.recording_id: meta}, tz=UTC_MINUS_7)
    assert not again.changed and again.takes == marks.takes


def _sidecar_meta(rid: str, *, removed: bool) -> RecordingMeta:
    return RecordingMeta(
        recording_id=rid, lesson_id=LESSON_C, round=1, beat="attempt", kind="agent_synth", agent_id=AGENT, callsign="Ezri",
        timeline_id=TIMELINE, label=None, created_at="2026-11-29T18:00:00Z", sample_rate=48000, channels=1, frames=480, seconds=0.01,
        sample_format="pcm_s24le", bytes=1442, sha256="ab" * 32, source={}, note=None,
        removed_by_captain_at=NOW_ISO if removed else None, pending_unlink=removed,
    )


def test_apply_removals_leaves_a_kept_recording_alone_when_given_every_sidecar_of_the_lesson() -> None:
    kept_id, removed_id = "rec-20261129T180000Z-0a0a0a0a", "rec-20261129T180000Z-0b0b0b0b"
    kept, removed = _sidecar_meta(kept_id, removed=False), _sidecar_meta(removed_id, removed=True)
    kept_path, removed_path = _take_path(LESSON_C, "a"), _take_path(LESSON_C, "b")
    state = {
        "rounds": [
            {"attempt": {"record": kept_path, "recording": recording_ref(kept)}},
            {"retry": {"record": removed_path, "recording": recording_ref(_sidecar_meta(removed_id, removed=False))}},
        ]
    }
    before = copy.deepcopy(state)

    marks = apply_removals(state, {kept_id: kept, removed_id: removed}, tz=UTC_MINUS_7)

    assert marks.changed and [(take.record_path, take.recording_id) for take in marks.takes] == [(removed_path, removed_id)]
    assert state["rounds"][0] == before["rounds"][0]  # kills Ln6: the kept ref has no mark and no take is named for it
    assert state["rounds"][1]["retry"]["recording"]["status"] == "removed"
    only_kept = apply_removals(copy.deepcopy(before), {kept_id: kept}, tz=UTC_MINUS_7)
    assert (only_kept.changed, only_kept.takes) == (False, ())


# -- lists, progress and the crews (D21) -----------------------------------------------------------------------------------


async def test_list_labels_each_lesson_current_earlier_or_not_attributed(world: World) -> None:
    await _lesson(world, LESSON_A, timeline_id=EARLIER_TIMELINE)
    await _lesson(world, LESSON_B, timeline_id=None)
    await _lesson(world, LESSON_C, status="open", shape="open")
    await _lesson(world, LESSON_D, agent_id=OTHER_AGENT)

    listing = await world.service.list_lessons(agent_id=AGENT)
    rows = listing["lessons"]

    assert listing["unreadable"] == []
    assert [(row["lesson_id"], row["crew"], row["timeline_id"], row["status"]) for row in rows] == [
        (LESSON_C, "current", TIMELINE, "open"),
        (LESSON_B, "not_attributed", None, "closed"),
        (LESSON_A, "earlier", EARLIER_TIMELINE, "closed"),
    ]
    assert list(rows[0]) == [
        "lesson_id", "agent_id", "phrase_key", "phrase_label", "started_at", "ended_at", "status", "timeline_id", "crew", "rounds_completed",
    ]
    assert [row["rounds_completed"] for row in rows] == [0, 1, 1]
    everyone = (await world.service.list_lessons())["lessons"]
    assert [row["lesson_id"] for row in everyone] == [LESSON_D, LESSON_C, LESSON_B, LESSON_A]
    assert [row["lesson_id"] for row in (await world.service.list_lessons(limit=2))["lessons"]] == [LESSON_D, LESSON_C]


@pytest.mark.parametrize("bad", [0, -1, True, "5", 2.5, None])
async def test_list_refuses_a_limit_that_is_not_a_positive_whole_number(world: World, bad: Any) -> None:
    with pytest.raises(ValueError):
        await world.service.list_lessons(limit=bad)


async def test_list_caps_at_a_hundred(world: World) -> None:
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    for index in range(101):
        lesson_id = f"lesson-{(start + timedelta(minutes=index)).strftime('%Y%m%dT%H%M%SZ')}-{index:08x}"
        record = {
            **HEADER, "lesson_id": lesson_id, "agent_id": AGENT, "callsign": "Ezri", "phrase_key": "twinkle-1",
            "phrase_label": "Twinkle", "started_at": _started_at(lesson_id), "status": "closed", "rounds": [],
        }
        await world.store.write_lesson(lesson_id, record)

    rows = (await world.service.list_lessons(limit=10_000))["lessons"]

    assert len(rows) == lesson_module.MAX_LIST == 100
    assert rows[0]["lesson_id"].endswith("00000064") and rows[-1]["lesson_id"].endswith("00000001")  # the newest hundred: the oldest is dropped


async def test_progress_current_and_all_never_mix_timelines(world: World) -> None:
    await _lesson(world, LESSON_A, timeline_id=EARLIER_TIMELINE)
    await _lesson(world, LESSON_B, timeline_id=None)
    await _lesson(world, LESSON_C)
    await _lesson(world, LESSON_D, phrase_key="other-phrase")
    await _lesson(world, "lesson-20261130T190000Z-cccccccc", agent_id=OTHER_AGENT)

    current = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1")
    everything = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1", timeline="all")

    assert list(current) == ["timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"]
    assert (current["timeline_id"], current["crew"], [row["lesson_id"] for row in current["rows"]]) == (TIMELINE, "current", [LESSON_C])
    assert list(everything) == ["phrase_key", "series"]
    assert [(s["timeline_id"], s["crew"], [r["lesson_id"] for r in s["rows"]]) for s in everything["series"]] == [
        (EARLIER_TIMELINE, "earlier", [LESSON_A]),
        (None, "not_attributed", [LESSON_B]),
        (TIMELINE, "current", [LESSON_C]),
    ]
    assert everything["series"][2]["rows"] == current["rows"]  # the all form leaves each series as it is
    with pytest.raises(ValueError):
        await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1", timeline="everything")
    with pytest.raises(ValueError):
        await world.service.progress(agent_id=AGENT, phrase_key="")


async def test_progress_all_orders_interleaved_timelines_by_each_ones_first_lesson(world: World) -> None:
    await _lesson(world, LESSON_A, timeline_id=EARLIER_TIMELINE)
    await _lesson(world, LESSON_B, timeline_id=TIMELINE)
    await _lesson(world, LESSON_C, timeline_id=EARLIER_TIMELINE)

    everything = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1", timeline="all")

    # not by last lesson (TIMELINE would lead) and not by id (TIMELINE sorts first): EARLIER began first
    assert [s["timeline_id"] for s in everything["series"]] == [EARLIER_TIMELINE, TIMELINE]


async def test_progress_writes_nothing_and_is_what_the_json_files_hold(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    before = _tree(world.root)

    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1")

    stored = lesson.state["rounds"][0]["attempt"]["measured"]["stats"]
    assert series["rows"][0]["first_attempt"] == stored
    assert (_tree(world.root), world.records.published, world.events.sent) == (before, [], [])


@pytest.mark.parametrize(
    ("raw", "stored"),
    [("unknown", None), ("UNKNOWN", None), ("", None), ("   ", None), (None, None), (7, None), (" abc ", "abc"), (TIMELINE, TIMELINE)],
)
def test_the_instance_id_is_stored_as_none_when_it_is_missing_empty_or_unknown(raw: Any, stored: str | None) -> None:
    assert normalise_timeline(raw) == stored


async def test_timeline_recorded_and_unknown_is_null(world: World, caplog: pytest.LogCaptureFixture) -> None:
    await _lesson(world, LESSON_B, timeline_id=TIMELINE)
    await _lesson(world, LESSON_C, timeline_id=None)

    crews = {row["lesson_id"]: (row["timeline_id"], row["crew"]) for row in (await world.service.list_lessons())["lessons"]}
    assert crews == {LESSON_B: (TIMELINE, "current"), LESSON_C: (None, "not_attributed")}  # recorded as it was at the start

    for unknown in ("unknown", "", None):
        world.timeline.value = unknown
        current = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1")
        assert (current["timeline_id"], current["crew"], [r["lesson_id"] for r in current["rows"]]) == (None, "not_attributed", [LESSON_C])
        crews = {row["lesson_id"]: row["crew"] for row in (await world.service.list_lessons())["lessons"]}
        assert crews == {LESSON_B: "earlier", LESSON_C: "not_attributed"}  # no lesson is this crew's while the crew is unknown

    world.timeline.value = RuntimeError("no identity yet")
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        assert {row["crew"] for row in (await world.service.list_lessons())["lessons"]} == {"earlier", "not_attributed"}
    assert any("instance id could not be read" in record.getMessage() for record in caplog.records)


async def test_a_torn_lesson_json_is_reported_in_every_view_and_never_changed(world: World) -> None:
    await _lesson(world, LESSON_B)
    await world.store.write_lesson(LESSON_A, {"format": "other"})  # valid JSON that is no lesson record and names no lesson
    await world.store.write_lesson(LESSON_C, {})
    (world.root / LESSON_C / "lesson.json").write_text('{"format": "probos.music.lesson", "v": 1, "lesson_id"', encoding="utf-8")  # torn
    await world.store.write_lesson(
        LESSON_D, {"format": "other", "v": 1, "lesson_id": LESSON_D, "agent_id": AGENT, "phrase_key": "twinkle-1"}
    )  # names its lesson, its agent and its phrase, but is not a v1 lesson record
    before = _tree(world.root)

    listing = await world.service.list_lessons(agent_id=AGENT)
    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-1")
    check = await _check(world)
    found = await world.service.reconcile()

    assert [row["lesson_id"] for row in listing["lessons"]] == [LESSON_B]  # the readable one only: no row has a null figure
    assert all(row["started_at"] and row["rounds_completed"] is not None for row in listing["lessons"])
    assert [item["lesson_id"] for item in listing["unreadable"]] == [LESSON_D, LESSON_C, None]  # newest first; the id-less one for any agent
    assert all(set(item) == {"lesson_id", "problem"} and item["problem"] for item in listing["unreadable"])
    assert [item["lesson_id"] for item in (await world.service.list_lessons(agent_id=OTHER_AGENT))["unreadable"]] == [LESSON_C, None]  # LESSON_D names AGENT
    assert [row["lesson_id"] for row in series["rows"]] == [LESSON_B]  # left out of progress, and said so below
    left_out = "so it is left out of the lists and of progress. It was not changed."
    assert not check.ok and sorted(check.findings) == sorted(
        [
            f"The lesson record {LESSON_C} could not be read, {left_out}",
            f"The lesson record {LESSON_D} could not be read, {left_out}",
            f"A lesson record that names no lesson could not be read, {left_out}",
        ]
    )
    assert sorted(found.unreadable) == sorted(["?", LESSON_C, LESSON_D])
    assert _tree(world.root) == before  # nothing was repaired, closed or rewritten
    assert world.records.published == []


async def test_an_unreadable_record_of_another_agent_is_listed_for_her_and_for_no_filter_but_not_for_this_agent(world: World) -> None:
    await _lesson(world, LESSON_B)
    await world.store.write_lesson(
        LESSON_D, {"format": "other", "v": 1, "lesson_id": LESSON_D, "agent_id": OTHER_AGENT, "phrase_key": "twinkle-1"}
    )  # parses, is no v1 lesson record, and names another agent

    hers = (await world.service.list_lessons(agent_id=OTHER_AGENT))["unreadable"]
    nobody = (await world.service.list_lessons())["unreadable"]
    mine = await world.service.list_lessons(agent_id=AGENT)

    assert [item["lesson_id"] for item in hers] == [LESSON_D] == [item["lesson_id"] for item in nobody]  # kills Ll5
    assert mine["unreadable"] == [] and [row["lesson_id"] for row in mine["lessons"]] == [LESSON_B]


# -- reconcile (D7, D18) ---------------------------------------------------------------------------------------------------


async def test_reconcile_closes_open_lesson_as_restart(world: World) -> None:
    lesson = await _lesson(world, LESSON_C, status="open", shape="open")
    closed_one = await _lesson(world, LESSON_B)
    before_open, before_closed = _read_lesson(world, LESSON_C), _tree(world.root / LESSON_B)
    assert before_open["status"] == "open" and before_open["rounds"][0]["closed_by"] is None  # premise: an open lesson with an open round

    found = await world.service.reconcile()

    assert found.restarted == (LESSON_C,) and found.failed == ()
    after = _read_lesson(world, LESSON_C)
    assert _changed(before_open, after) == {
        "status", "state", "ended_by", "rounds[0].closed_by", "rounds[0].completed",
    }
    assert (after["status"], after["state"], after["ended_by"], after["ended_at"]) == ("closed", "closed", "restart", None)  # no time is made up
    assert (after["rounds"][0]["closed_by"], after["rounds"][0]["completed"], after["rounds"][0]["ended_at"]) == ("lesson_end", False, None)
    assert after["rounds"][0]["attempt"] == before_open["rounds"][0]["attempt"]  # the figures are what the lesson measured
    assert _tree(world.root / LESSON_B) == before_closed  # a closed lesson is never rewritten
    assert closed_one.state["status"] == "closed"
    (entry,) = world.records.published
    assert entry["path"] == "creative/Ezri/music-lesson-20261129T180000Z-aaaaaaaa.md" and parse_lesson(entry["content"]) == after
    assert world.events.sent == [
        (
            EventType.LESSON_CHANGED,
            {
                "lesson_id": LESSON_C, "agent_id": AGENT, "thread_id": "thread-1", "timeline_id": TIMELINE, "phrase_key": "twinkle-1",
                "status": "closed", "state": "closed", "round": 1, "paused": None, "records_audio": True, "ended_by": "restart",
            },
        )
    ]
    assert lesson.state["status"] == "open"  # the fixture's own copy: the service worked on what it read

    assert (await world.service.reconcile()).restarted == () and len(world.events.sent) == 1 and len(world.records.published) == 1


def _take_entry_with(lesson_id: str, which: str, status: str) -> tuple[str, str]:
    """A take record's entry whose verdict shows ``status``: the path, and the Markdown ``Ship's Records`` holds."""
    record = _take_record(f"take-{which}", None, {}, lesson_id)
    record["verdict"] = {"status": status, "source": "captain_chat", "messages": []}
    return _take_path(lesson_id, which), pr._render(record)


async def test_reconcile_settles_each_rounds_pending_verdict_from_its_take_record(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    state = _read_lesson(world, LESSON_C)
    open_round = state["rounds"][0]
    open_round["round"] = 6

    def closed(number: int, which: str | None, status: str | None) -> dict[str, Any]:
        item: dict[str, Any] = {
            "round": number, "started_at": _started_at(LESSON_C), "ended_at": f"2026-11-29T18:0{number}:00Z", "completed": True,
            "closed_by": "retry", "events": [],
        }
        if which is not None:
            item["retry"] = {"take_id": f"take-{which}", "record": _take_path(LESSON_C, which)}
        if status is not None:
            item["verdict"] = {"take_id": f"take-{which or 'e'}", "status": status}
        return item

    for which, shown in (("a", "pending"), ("b", "bound"), ("d", "none")):  # "c" has no entry at all
        path, text = _take_entry_with(LESSON_C, which, shown)
        world.records.entries[path] = text
    rounds = [
        closed(1, "a", "pending"),  # the take record still shows pending: the restart lost it
        closed(2, "b", "pending"),  # it was bound after the lesson was written
        closed(3, "c", "pending"),  # no entry to read
        closed(4, None, "pending"),  # no retry yet, so nothing to ask
        closed(5, "d", "bound"),  # not pending: never asked, whatever the take record shows
        open_round,
    ]
    state["rounds"] = rounds
    await world.store.write_lesson(LESSON_C, state)
    asked: list[str] = []
    real = world.service._history._practice_records.verdict_status

    async def counting(record_path: str) -> Any:
        asked.append(record_path)
        return await real(record_path)

    monkeypatch.setattr(world.service._history._practice_records, "verdict_status", counting)
    before = copy.deepcopy(rounds)

    found = await world.service.reconcile()

    assert found.restarted == (LESSON_C,)
    after = _read_lesson(world, LESSON_C)["rounds"]
    lost = "not bound before the restart (S0 follow-up 7)"
    assert [item.get("verdict") for item in after] == [
        {"take_id": "take-a", "status": "none", "reason": lost},
        {"take_id": "take-b", "status": "bound"},
        {"take_id": "take-c", "status": "none", "reason": lost},
        {"take_id": "take-e", "status": "pending"},
        {"take_id": "take-d", "status": "bound"},
        None,
    ]
    assert asked == [_take_path(LESSON_C, which) for which in "abc"]  # once for each pending verdict that has a retry record
    assert [item["ended_at"] for item in after[:5]] == [item["ended_at"] for item in before[:5]]  # closed rounds keep their times
    assert (after[5]["closed_by"], after[5]["completed"], after[5]["ended_at"]) == ("lesson_end", False, None)
    assert (_read_lesson(world, LESSON_C)["ended_at"], len(world.events.of(EventType.LESSON_CHANGED))) == (None, 1)


async def test_a_reader_that_raises_at_a_restart_close_leaves_the_lesson_open_and_the_next_reconcile_binds_the_verdict(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    state = _read_lesson(world, LESSON_C)
    path, text = _take_entry_with(LESSON_C, "a", "bound")
    world.records.entries[path] = text
    take = {"take_id": "take-a"}
    state["rounds"] = [
        {
            "round": 1, "started_at": _started_at(LESSON_C), "ended_at": "2026-11-29T18:01:00Z", "completed": True,
            "closed_by": "retry", "events": [], "retry": {**take, "record": path}, "verdict": {**take, "status": "pending"},
        },
        state["rounds"][0] | {"round": 2},
    ]
    await world.store.write_lesson(LESSON_C, state)
    takes = world.service._history._practice_records
    real, failing = takes.verdict_status, [True]

    async def flaky(record_path: str) -> Any:
        if failing:
            failing.clear()
            raise RuntimeError("the records store is down")
        return await real(record_path)

    monkeypatch.setattr(takes, "verdict_status", flaky)
    before = _read_lesson(world, LESSON_C)

    # Not turned into the restart-lost "none" (a closed lesson is never asked again): the failure propagates and the lesson stays open.
    with pytest.raises(RuntimeError, match="records store is down"):
        await world.service.reconcile()

    assert _read_lesson(world, LESSON_C) == before and before["status"] == "open"
    assert not world.service._lock.locked()
    found = await asyncio.wait_for(world.service.reconcile(), timeout=5)  # the reader has recovered
    assert found.restarted == (LESSON_C,)
    closed = _read_lesson(world, LESSON_C)
    assert (closed["status"], closed["ended_by"]) == ("closed", "restart")
    assert closed["rounds"][0]["verdict"] == {"take_id": "take-a", "status": "bound"}


async def test_reconcile_holds_the_shared_lock_while_it_closes_a_lesson(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    reads: list[int] = []
    real_read = world.store.read_lessons

    async def counting_read(**kwargs: Any) -> Any:
        reads.append(1)
        return await real_read(**kwargs)

    monkeypatch.setattr(world.store, "read_lessons", counting_read)
    await world.service._lock.acquire()  # what the beats side holds while it writes the lesson
    task = asyncio.create_task(world.service.reconcile())
    for _ in range(500):
        await asyncio.sleep(0.01)
        if reads:
            break
    assert reads, "reconcile never loaded the lessons"
    await asyncio.sleep(0.3)

    assert _read_lesson(world, LESSON_C)["status"] == "open" and world.records.published == [] and world.events.sent == []  # kills Lc13
    assert not task.done()
    world.service._lock.release()
    assert (await task).restarted == (LESSON_C,)
    assert _read_lesson(world, LESSON_C)["status"] == "closed" and len(reads) == 2  # it read the lesson again, inside the lock


@pytest.mark.parametrize("meanwhile", ["mark", "closed", "gone", "torn"])
async def test_reconcile_closes_the_lesson_as_it_is_when_it_takes_the_lock(
    world: World, monkeypatch: pytest.MonkeyPatch, meanwhile: str
) -> None:
    lesson = await _lesson(world, LESSON_C, status="open", shape="open")
    ref = lesson.state["rounds"][0]["phrase"]["recording"]
    real_read, real_write = world.store.read_lessons, world.store.write_lesson
    reads: list[int] = []

    async def read_then_change(**kwargs: Any) -> Any:
        found = await real_read(**kwargs)
        reads.append(1)
        if len(reads) == 1:  # between reconcile's first load and its close
            state = _read_lesson(world, LESSON_C)
            if meanwhile == "mark":
                state["rounds"][0]["phrase"]["recording"] = {**ref, "status": "removed", "removed_by_captain_at": NOW_ISO, "removed_note": "n"}
            if meanwhile == "closed":
                state.update(status="closed", state="closed", ended_by="captain")
            if meanwhile == "gone":
                (world.root / LESSON_C / "lesson.json").unlink()
            elif meanwhile == "torn":
                (world.root / LESSON_C / "lesson.json").write_text("{torn", encoding="utf-8")
            else:
                await real_write(LESSON_C, state)
        return found

    monkeypatch.setattr(world.store, "read_lessons", read_then_change)

    found = await world.service.reconcile()

    if meanwhile == "mark":
        after = _read_lesson(world, LESSON_C)
        assert found.restarted == (LESSON_C,) and after["status"] == "closed"
        assert after["rounds"][0]["phrase"]["recording"]["status"] == "removed"  # kills Lc13's re-read: the mark survives the close
    elif meanwhile == "torn":
        assert (found.restarted, found.failed) == ((), (LESSON_C,))
        assert world.events.sent == [] and world.records.published == []
    else:
        assert (found.restarted, found.failed) == ((), ())  # gone or closed already: nothing to close, nothing to report
        assert world.events.sent == [] and world.records.published == []


async def test_reconcile_writes_lesson_json_then_the_entry_then_announces(world: World) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    seen: list[dict[str, Any]] = []
    world.records.on_publish = lambda entry: seen.append(_read_lesson(world, LESSON_C))

    await world.service.reconcile()

    assert [item["status"] for item in seen] == ["closed"]  # lesson.json already held the closed state when the entry was written
    assert world.order == [f"publish:creative/Ezri/music-lesson-20261129T180000Z-aaaaaaaa.md", "emit:lesson_changed"]


async def test_lesson_json_written_before_records_entry(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    calls: list[str] = []
    ref_status_on_disk: list[str] = []
    real = world.store.write_lesson

    async def spy(lesson_id: str, data: dict[str, Any]) -> None:
        calls.append(f"write_lesson:{lesson_id}")
        await real(lesson_id, data)

    def at_publish(entry: dict[str, Any]) -> None:
        calls.append("publish")
        ref_status_on_disk.append(_read_lesson(world, LESSON_C)["rounds"][0]["model"]["recording"]["status"])

    world.store.write_lesson = spy  # type: ignore[method-assign]
    world.records.on_publish = at_publish

    await world.service.remove_recordings([lesson.metas["model"].recording_id])

    assert calls == [f"write_lesson:{LESSON_C}", "publish"]
    assert ref_status_on_disk == ["removed"]  # the entry is written from a state lesson.json already holds


async def test_reconcile_leaves_a_lesson_open_when_it_cannot_be_written_and_retries_next_boot(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    before = _tree(world.root / LESSON_C)

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        found = await world.service.reconcile()

    assert (found.restarted, found.failed) == ((), (LESSON_C,))
    assert _tree(world.root / LESSON_C) == before and world.events.sent == [] and world.records.published == []
    assert any("could not be closed" in record.getMessage() and LESSON_C in record.getMessage() for record in caplog.records)

    monkeypatch.undo()
    assert (await world.service.reconcile()).restarted == (LESSON_C,)


async def test_reconcile_reports_the_stores_findings_and_the_start_check_carries_them(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    folder = world.root / LESSON_C
    orphan_id = "rec-20261129T180000Z-0badcafe"
    _write_wav(folder / f"{orphan_id}.wav")  # a capture a crash left: no sidecar, and no reservation in this process
    (folder / "rec-20261129T180000Z-deadbeef.wav.part").write_bytes(b"half")
    _wav_of(world, lesson.metas["phrase"]).unlink()  # a recording that vanished with no tombstone

    found = await world.service.reconcile()

    assert found.adopted == (orphan_id,)
    assert found.partials_removed == (f"{LESSON_C}/rec-20261129T180000Z-deadbeef.wav.part",)
    assert found.missing_unexplained == (lesson.metas["phrase"].recording_id,)
    check = await _check(world)
    assert not check.ok
    assert any(orphan_id in finding and "did not complete" in finding for finding in check.findings)
    assert any("1 unfinished capture file(s) were removed" in finding for finding in check.findings)
    assert check.reconcile["adopted"] == [orphan_id]
    again = await world.service.reconcile()
    assert again.adopted == () and check.reconcile == (await _check(world)).reconcile  # since boot: the first pass is kept


def test_the_service_has_no_shutdown_write() -> None:
    names = {name for name in dir(LessonService) if not name.startswith("__")}
    controls = {"start", "end", "next_round", "skip_retention", "snapshot"}  # L4b2a: the Captain's lesson, never a shutdown's
    beats = {"begin_beat", "observe_muted", "offer_note", "complete_listen", "complete_play"}  # L4b2b1 to L4b2b3b2: her tool calls bound to it, and the completion of each of her beats
    assert names == {"list_lessons", "progress", "remove_recordings", "reconcile"} | controls | beats  # no stop, close or shutdown: D18
    assert not [name for name in names if re.search(r"close|stop|shutdown", name)]
    assert not [name for name in names - controls if re.search(r"end", name)]


def test_findings_merge_keeps_each_id_once_in_the_order_first_seen() -> None:
    first = ReconcileFindings(adopted=("a", "b"), restarted=("l1",))
    second = ReconcileFindings(adopted=("b", "c"), restarted=("l1",), failed=("l2",))
    merged = first.merged(second)
    assert (merged.adopted, merged.restarted, merged.failed) == (("a", "b", "c"), ("l1",), ("l2",))
    assert set(merged.as_dict()) == {
        "adopted", "partials_removed", "unlinks_completed", "missing_unexplained", "restarted", "unreadable", "failed",
    }


# -- the start-of-session check's read half (section 12) --------------------------------------------------------------------


async def test_start_check_reports_missing_unexplained(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    clean = await _check(world)
    assert clean.ok and clean.findings == ()  # premise: the same probe finds nothing wrong in a whole lesson

    kept, vanished, removed, no_sidecar = (lesson.metas[beat] for beat in ("phrase", "attempt", "model", "retry"))
    _wav_of(world, vanished).unlink()
    await world.store.remove_by_captain(removed.recording_id, at=NOW)  # the Captain's removal: tombstoned, so explained
    (world.root / LESSON_C / f"{no_sidecar.recording_id}.json").unlink()
    assert not _wav_of(world, removed).exists() and _wav_of(world, kept).exists()  # premise: three of the four are gone one way or another

    check = await _check(world)

    assert not check.ok
    assert sorted(check.findings) == sorted(
        [
            f"The recording {vanished.recording_id} of lesson {LESSON_C} is missing: its audio file is gone and the Captain did not remove it. Nothing was repaired.",
            f"Lesson {LESSON_C} names the recording {no_sidecar.recording_id}, but its sidecar is missing. Nothing was repaired.",
        ]
    )


async def test_a_recording_whose_size_differs_from_the_one_recorded_is_a_finding_that_blocks_and_repairs_nothing(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    assert (await _check(world)).ok  # premise: the same probe finds nothing wrong while the sizes agree
    meta = lesson.metas["attempt"]
    _wav_of(world, meta).write_bytes(b"short")
    before = _tree(world.root)

    check = await _check(world)

    assert check.findings == (
        f"The recording {meta.recording_id} of lesson {LESSON_C} has 5 bytes where {meta.bytes} were recorded. Nothing was repaired.",
    )
    assert not check.ok and check.previous["lesson_id"] == LESSON_C  # a finding blocks nothing: the lesson's history is still read
    assert _tree(world.root) == before and _wav_of(world, meta).read_bytes() == b"short"  # nothing was repaired
    assert world.records.published == [] and world.events.sent == []

    _wav_of(world, meta).write_bytes(b"x" * (meta.bytes + 100))  # larger than recorded is a finding as well
    larger = await _check(world)
    assert larger.findings == (
        f"The recording {meta.recording_id} of lesson {LESSON_C} has {meta.bytes + 100} bytes where {meta.bytes} were recorded. Nothing was repaired.",
    )
    assert _wav_of(world, meta).read_bytes() == b"x" * (meta.bytes + 100)


async def test_the_previous_lesson_measures_retention_against_its_last_rounds_model(world: World) -> None:
    lesson = await _lesson(world, LESSON_C)
    first = lesson.state["rounds"][0]
    second = copy.deepcopy(first)
    second["round"] = 2
    await world.store.write_lesson(LESSON_C, {**lesson.state, "rounds": [first, second]})

    assert (await _check(world)).previous["retention_against"] == {"lesson_id": LESSON_C, "round": 2, "beat": "model"}  # kills Lk10

    del second["model"]  # the last round heard no model: an earlier round's model still wins over the last phrase
    await world.store.write_lesson(LESSON_C, {**lesson.state, "rounds": [first, second]})
    assert (await _check(world)).previous["retention_against"] == {"lesson_id": LESSON_C, "round": 1, "beat": "model"}


async def test_start_check_never_repairs(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson = await _lesson(world, LESSON_C)
    await _lesson(world, LESSON_B)
    await world.store.write_lesson(LESSON_D, {})
    (world.root / LESSON_D / "lesson.json").write_text("{torn", encoding="utf-8")
    _wav_of(world, lesson.metas["attempt"]).unlink()
    orphan = await world.store.reserve(lesson_id=LESSON_C, kind="captain_instrument")
    _write_wav(orphan.path)
    (world.root / LESSON_C / "rec-20261129T180000Z-deadbeef.wav.part").write_bytes(b"half")
    before = _tree(world.root)

    def forbidden(name: str):
        async def refuse(*args: Any, **kwargs: Any) -> None:
            raise AssertionError(f"the check called {name}")

        return refuse

    for name in ("write_lesson", "reconcile", "commit", "discard_uncommitted", "remove_by_captain", "reserve"):
        monkeypatch.setattr(world.store, name, forbidden(name))

    check = await _check(world)

    assert not check.ok and len(check.findings) == 2  # the torn record and the vanished recording are reported
    assert _tree(world.root) == before  # an orphan is not adopted, a partial not removed, a record not rewritten
    assert world.records.published == [] and world.events.sent == []


async def test_retention_ignores_earlier_crews(world: World) -> None:
    await _lesson(world, LESSON_A, timeline_id=TIMELINE)
    await _lesson(world, LESSON_B, timeline_id=EARLIER_TIMELINE)
    await _lesson(world, LESSON_C, timeline_id=None)
    await _lesson(world, LESSON_D, timeline_id=EARLIER_TIMELINE, phrase_key="other-phrase")

    check = await _check(world)

    assert check.previous["lesson_id"] == LESSON_A  # not the newer lessons of an earlier crew or of none
    assert check.lessons_on_phrase == 1
    assert check.previous["retention_against"] == {"lesson_id": LESSON_A, "round": 1, "beat": "model"}
    assert check.earlier_crews == {"lessons": 2, "last_at": "2026-11-29T18:00:00Z", "last_date": "2026-11-29", "callsign": "Ezri"}

    world.timeline.value = "7c8d9e0f-0000-4000-8000-0000000000cc"  # a crew with no lesson of its own on the phrase
    successor = await _check(world)
    assert (successor.previous, successor.lessons_on_phrase) == (None, 0)
    assert successor.earlier_crews["lessons"] == 3 and successor.ok


async def test_the_previous_lesson_says_what_retention_is_measured_against(world: World) -> None:
    await _lesson(world, LESSON_A, shape="phrase")
    phrase_only = await _check(world)
    assert phrase_only.previous["retention_against"] == {"lesson_id": LESSON_A, "round": 1, "beat": "phrase"}  # no model: its last phrase

    await _lesson(world, LESSON_B, shape="empty")
    nothing = await _check(world)
    assert nothing.previous["lesson_id"] == LESSON_B and nothing.previous["retention_against"] is None

    await _lesson(world, LESSON_C)
    full = await _check(world)
    assert full.previous["retention_against"] == {"lesson_id": LESSON_C, "round": 1, "beat": "model"}
    assert (full.previous["date"], full.previous["rounds_completed"], full.previous["callsign"]) == ("2026-11-29", 1, "Ezri")
    assert full.lessons_on_phrase == 3 and full.ok and full.retention_unavailable is None
    assert full.as_dict()["previous"] == full.previous and full.as_dict()["findings"] == []
    json.dumps(full.as_dict())


async def test_a_newer_record_that_cannot_be_read_means_the_previous_lesson_is_not_known(world: World) -> None:
    await _lesson(world, LESSON_B)
    await world.store.write_lesson(LESSON_A, {})
    (world.root / LESSON_A / "lesson.json").write_text("{torn", encoding="utf-8")
    older = await _check(world)
    assert older.retention_unavailable is None and older.previous["lesson_id"] == LESSON_B  # the torn one is older than the previous

    await world.store.write_lesson(LESSON_C, {})
    (world.root / LESSON_C / "lesson.json").write_text("{torn", encoding="utf-8")
    newer = await _check(world)
    assert newer.retention_unavailable == "A newer lesson record on this phrase could not be read, so the previous lesson is not known."
    assert newer.previous["lesson_id"] == LESSON_B and not newer.ok  # nothing is blocked: the lesson can still start


async def test_the_check_does_not_name_another_agents_or_phrases_unreadable_record(world: World) -> None:
    await _lesson(world, LESSON_B)
    await world.store.write_lesson(LESSON_C, {"format": "other", "agent_id": OTHER_AGENT, "phrase_key": "twinkle-1", "lesson_id": LESSON_C})
    await world.store.write_lesson(LESSON_D, {"format": "other", "agent_id": AGENT, "phrase_key": "other-phrase", "lesson_id": LESSON_D})

    check = await _check(world)

    assert check.ok and check.findings == () and check.retention_unavailable is None


# -- the shapes the other halves rely on ------------------------------------------------------------------------------------


def test_lesson_slug_is_built_from_the_lessons_own_id() -> None:
    assert lesson_slug(LESSON_C) == "music-lesson-20261129T180000Z-aaaaaaaa"
    for bad in ("lesson-1", "", "../lesson-20261129T180000Z-aaaaaaaa", None):
        with pytest.raises(ValueError):
            lesson_slug(bad)  # type: ignore[arg-type]


def test_lesson_changed_payload_has_the_contract_fields_and_no_path() -> None:
    record = {
        "lesson_id": LESSON_C, "agent_id": AGENT, "thread_id": "thread-1", "timeline_id": TIMELINE, "phrase_key": "twinkle-1",
        "status": "open", "state": "retention_check", "ended_by": None, "rounds": [],
    }
    payload = lesson_changed_payload(record, paused="hearing_muted")
    assert list(payload) == [
        "lesson_id", "agent_id", "thread_id", "timeline_id", "phrase_key", "status", "state", "round", "paused", "records_audio", "ended_by",
    ]
    assert (payload["round"], payload["paused"], payload["records_audio"]) == (0, "hearing_muted", True)
    assert lesson_changed_payload({**record, "state": "awaiting_phrase"})["round"] == 1
    assert lesson_changed_payload({**record, "rounds": [{"round": 1}, {"round": 2}]})["round"] == 2
    assert lesson_changed_payload({**record, "round": 3})["round"] == 3


# -- what S1's comparison gives the lesson (L1's fixture is built to its field list) ------------------------------------------


def test_compare_attempt_real_matches_fixture_shape() -> None:
    heard = [
        HeardNote(note=n["note"], midi=n["midi"], cents=n["cents"], pitch_hz=n["pitch_hz"], pitch_spread_cents=0.0, start_s=n["start_s"],
                  dur_s=n["dur_s"], level_dbfs=n["level_dbfs"], onset=n["onset"], timed_by="onset")
        for n in HEARD
    ]
    phrase = HeardPhrase(start_s=heard[0].start_s, end_s=heard[-1].start_s + heard[-1].dur_s, notes=tuple(heard))
    assert list(CASES) and "one_wrong_note" in CASES  # premise: the loop below has cases to compare

    for name, case in CASES.items():
        attempt = [SimpleNamespace(**note) for note in case["attempt"]]
        real = compare_attempt(phrase, attempt)
        record, fixture = real.as_record(), case["comparison"]
        assert set(record) == set(fixture), name
        assert set(record["summary"]) == set(fixture["summary"]), name
        assert [set(pair) for pair in record["matched"]] == [set(pair) for pair in fixture["matched"]], name
        assert (record["missed"], record["extra"]) == (fixture["missed"], fixture["extra"]), name
        assert [(m["model_index"], m["attempt_index"]) for m in record["matched"]] == [(m["model_index"], m["attempt_index"]) for m in fixture["matched"]], name
        stats_of_object = lesson_stats(heard, attempt, real)
        assert stats_of_object == lesson_stats(heard, attempt, record), name  # the object and its record give the same figures
        for key, value in case["stats"].items():
            assert stats_of_object[key] == pytest.approx(value, abs=1e-5), (name, key)


# -- the one emission owner, and file I/O only through the store -------------------------------------------------------------


def _members(tree: ast.AST, names: tuple[str, ...], values: tuple[str, ...]) -> list[ast.AST]:
    """Each use of an event member by attribute (``EventType.X``, ``.value`` included) or by its name or wire string."""
    return [
        node
        for node in ast.walk(tree)
        if (isinstance(node, ast.Attribute) and node.attr in names) or (isinstance(node, ast.Constant) and node.value in names + values)
    ]


def test_single_emission_owner() -> None:
    names = ("LESSON_CHANGED", "LESSON_RECORDINGS_REMOVED")
    values = ("lesson_changed", "lesson_recordings_removed")
    sample = ast.parse(
        "bus.emit(EventType.LESSON_CHANGED, {})\nbus.emit('lesson_recordings_removed', {})\ngetattr(EventType, 'LESSON_CHANGED')\n"
        "x = EventType.LESSON_RECORDINGS_REMOVED.value\n"
    )
    assert len(_members(sample, names, values)) == 4  # premise: the scan sees every way a route could name one
    trees: dict[str, ast.AST] = {}
    found: dict[str, list[ast.AST]] = {}
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        # AD-1433 (#1991): the member lines moved from events.py into event_registry/; they are declarations, not routes
        if rel in ("events.py", "event_persistence.py") or rel.startswith("event_registry/"):  # the enum member and its DURABLE row
            continue
        trees[rel] = ast.parse(path.read_text(encoding="utf-8"))
        if hits := _members(trees[rel], names, values):
            found[rel] = hits
    assert set(found) == {"skills/violin/lesson.py"}  # no route, tool or other module emits (or even names) them

    tree = trees["skills/violin/lesson.py"]
    owners = {
        cls.name
        for cls in ast.walk(tree)
        if isinstance(cls, ast.ClassDef) and any(node in found["skills/violin/lesson.py"] for node in ast.walk(cls))
    }
    assert owners == {"_LessonHistory", "_LessonBeats"}  # the service's own two sides, each through its injected emit
    emits = [
        (cls.name, node.args[0].attr)
        for cls in ast.walk(tree)
        if isinstance(cls, ast.ClassDef)
        for node in ast.walk(cls)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "_emit" and node.args
        and isinstance(node.args[0], ast.Attribute) and node.args[0].attr in names
    ]
    assert sorted(emits) == [  # one place each: a restart close and the removal chunks (history), every change of the open lesson (beats)
        ("_LessonBeats", "LESSON_CHANGED"),
        ("_LessonHistory", "LESSON_CHANGED"),
        ("_LessonHistory", "LESSON_RECORDINGS_REMOVED"),
    ]


def test_the_history_side_does_file_io_only_through_the_store() -> None:
    tree = ast.parse((SRC / "skills" / "violin" / "lesson.py").read_text(encoding="utf-8"))
    modules = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    modules |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert modules.isdisjoint({"os", "shutil", "pathlib", "tempfile", "io", "glob", "sqlite3"})
    sample = ast.parse("open('x')\nPath('y').unlink()\n")
    called = lambda t: {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in ast.walk(t) if isinstance(n, ast.Call)}  # noqa: E731
    assert {"open", "unlink"} <= called(sample)  # premise: the scan sees both forms
    assert not ({"open", "unlink", "write_text", "write_bytes", "rmtree", "rename", "mkdir"} & called(tree))


# -- PracticeRecordService.mark_recording_removed (S0's one edited module) --------------------------------------------------


REMOVAL = {"at": NOW_ISO, "note": f"removed by the Captain on {NOW_LOCAL_DATE}"}


def _take_service(records: _Records, *, with_reader: bool = True) -> PracticeRecordService:
    return PracticeRecordService(records, _NoThreads(), _Callsigns(), clock=_Clock(NOW), records=records if with_reader else None)


async def test_mark_recording_removed_rewrites_the_take_record_and_changes_only_the_ref(tmp_path: Path) -> None:
    records = _Records([])
    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    path = _take_path(LESSON_C, "a")
    original = pr._render(_take_record("take-1", ref, _measured("one_wrong_note", "phrase", LESSON_C), LESSON_C))
    records.entries[path] = original
    assert pr._take_of(original) == _record_of(original)  # premise: the record parses back to what was rendered

    assert await _take_service(records).mark_recording_removed(path, ref["recording_id"], **REMOVAL) is True

    marked = records.entries[path]
    assert marked != original and pr._render(_record_of(marked)) == marked  # a record that renders from itself, byte for byte
    assert _changed(_record_of(original), _record_of(marked)) == {f"recording.{key}" for key in ("status", "removed_by_captain_at", "removed_note")}
    assert records.published[-1]["path"] == path and records.published[-1]["medium"] == "music"


@pytest.mark.parametrize("case", ["another_recording", "no_recording", "already_marked", "no_entry", "not_a_take", "two_blocks", "other_format"])
async def test_mark_recording_removed_answers_false_and_writes_nothing_when_there_is_nothing_to_mark(case: str, caplog) -> None:
    records = _Records([])
    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 1.0, "sha256": "ab" * 32, "removed_by_captain_at": None})
    path = _take_path(LESSON_C, "a")
    take = _take_record("take-1", None if case == "no_recording" else ref, {}, LESSON_C)
    text = pr._render(take)
    if case == "already_marked":
        take["recording"] = {**ref, "status": "removed", "removed_by_captain_at": NOW_ISO, "removed_note": REMOVAL["note"]}
        text = pr._render(take)
    if case == "not_a_take":
        text = "# a note\n\nno record here\n"
    if case == "two_blocks":
        text = text + "\n```json\n{}\n```\n"
    if case == "other_format":  # one JSON block, so it parses, but it is another record's (Pr6)
        text = pr._render({**take, "format": "probos.music.lesson"})
    if case != "no_entry":
        records.entries[path] = text
    recording_id = "rec-20261129T180000Z-ffffffff" if case == "another_recording" else ref["recording_id"]

    with caplog.at_level(logging.WARNING, logger=pr.logger.name):
        assert await _take_service(records).mark_recording_removed(path, recording_id, **REMOVAL) is False

    assert records.published == [] and records.entries.get(path) == (None if case == "no_entry" else text)
    warned = [record.getMessage() for record in caplog.records if record.name == pr.logger.name]
    assert bool(warned) == (case in ("no_entry", "not_a_take", "two_blocks", "other_format"))  # a missing or unusable record is said, the rest is not news


@pytest.mark.parametrize(
    "path",
    [
        "creative/Ezri/music-lesson-20261129T180000Z-aaaaaaaa.md", "../x.md", "creative/Ezri/music-take-1.md",
        "creative/a/b/music-take-20261129T180000Z-aaaaaaaa.md", "", None,
        "creative/Ezri/music-take-20261129T180000Z-aaaaaaaa.md.bak",  # trailing text is not a take record's path (Pr6, Pr7)
        "creative/Ezri/music-take-20261129T180000Z-aaaaaaaa.md/x",
        "creative/Ezri/music-take-20261129T180000Z-aaaaaaaa.md\n",
    ],
)
async def test_mark_recording_removed_refuses_a_path_that_is_not_a_take_record(path: Any) -> None:
    with pytest.raises(ValueError, match="not a take record path"):
        await _take_service(_Records([])).mark_recording_removed(path, "rec-20261129T180000Z-0a0a0a0a", **REMOVAL)


async def test_mark_recording_removed_needs_a_records_reader() -> None:
    with pytest.raises(RuntimeError, match="no records reader"):
        await _take_service(_Records([]), with_reader=False).mark_recording_removed(_take_path(LESSON_C, "a"), "rec-20261129T180000Z-0a0a0a0a", **REMOVAL)


@pytest.mark.parametrize("status", ["pending", "bound", "none"])
async def test_verdict_status_reads_what_the_take_record_shows(status: str) -> None:
    records = _Records([])
    path, text = _take_entry_with(LESSON_C, "a", status)
    records.entries[path] = text
    before = dict(records.entries)

    assert await _take_service(records).verdict_status(path) == status

    assert records.entries == before and records.published == []  # read-only


class _FailingReads(_Records):
    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any] | None:
        raise OSError("the records store is down")


@pytest.mark.parametrize("case", ["no_reader", "no_entry", "not_a_take", "other_format", "unknown_status", "read_fails"])
async def test_verdict_status_answers_none_and_never_raises(case: str, caplog: pytest.LogCaptureFixture) -> None:
    records = _FailingReads([]) if case == "read_fails" else _Records([])
    path, text = _take_entry_with(LESSON_C, "a", "bound")
    if case == "not_a_take":
        text = "# a note\n\nno record here\n"
    if case == "other_format":
        text = pr._render({**_record_of(text), "format": "probos.music.lesson"})
    if case == "unknown_status":
        text = pr._render({**_record_of(text), "verdict": {"status": "maybe", "source": "captain_chat", "messages": []}})
    if case != "no_entry":
        records.entries[path] = text
    service = _take_service(records, with_reader=case != "no_reader")  # the same entry answers "bound" in the test above

    with caplog.at_level(logging.WARNING, logger=pr.logger.name):
        assert await service.verdict_status(path) is None

    warned = [record for record in caplog.records if record.name == pr.logger.name and record.levelno == logging.WARNING]
    assert bool(warned) == (case == "read_fails")


async def test_a_pending_take_binds_its_verdict_without_bringing_the_recording_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.creative.output_writer import CreativeOutputWriter
    from tests.test_ad1378_s0_practice_record import EPOCH, PLAYED, Rig

    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    real_take_record = pr._take_record
    monkeypatch.setattr(pr, "_take_record", lambda take, callsign, ending: {**real_take_record(take, callsign, ending), "recording": dict(ref)})
    rig = Rig(tmp_path, real=True)
    writer = CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records.store)
    rig.service = PracticeRecordService(writer, rig.reader, rig.callsigns, clock=rig.clock, records=rig.records.store)

    take, path = await rig.play(EPOCH + 1)  # closed: its verdict is pending, in memory
    assert (await rig.persisted(path))["recording"]["status"] == "kept"  # premise: the record holds the recording
    assert await rig.service.mark_recording_removed(path, ref["recording_id"], **REMOVAL) is True
    assert (await rig.persisted(path))["recording"]["status"] == "removed"

    rig.say("captain", "Lovely tone.", EPOCH + 5)
    await rig.open(EPOCH + 10)  # the next request in the thread binds the pending take's verdict, from memory

    bound = await rig.persisted(path)
    assert bound["verdict"]["status"] == "bound" and bound["verdict"]["messages"][0]["text"] == "Lovely tone."
    assert bound["recording"]["status"] == "removed" and bound["recording"]["removed_note"] == REMOVAL["note"]  # the mark survived the binding
    assert PLAYED["played_s"] == bound["played_seconds"] and take.take_id


@pytest.mark.parametrize(
    ("classification", "department", "writers_default"),
    [("private", "", "ship"), ("department", "Medical", "ship"), ("ship", "", "private")],
)
async def test_marking_a_recording_removed_keeps_the_take_records_classification_and_department(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, classification: str, department: str, writers_default: str
) -> None:
    from probos.creative.output_writer import CreativeOutputWriter
    from tests.test_ad1378_s0_practice_record import EPOCH, Rig

    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    real_take_record = pr._take_record
    monkeypatch.setattr(pr, "_take_record", lambda take, callsign, ending: {**real_take_record(take, callsign, ending), "recording": dict(ref)})
    rig = Rig(tmp_path, real=True)
    store = rig.records.store
    _, path = await rig.play(EPOCH + 1)
    entry = await store.read_entry(path, "captain")
    await store.write_entry(  # the entry as its author's standing choice made it
        author=entry["frontmatter"]["author"], path=path, content=entry["content"], message="test", classification=classification,
        status="published", department=department, topic="take", tags=["creative"],
    )
    before = (await store.read_entry(path, "captain"))["frontmatter"]
    assert (before["classification"], before.get("department", "")) == (classification, department)  # premise
    visible = classification == "ship"
    assert (await store.read_entry(path, "agent-other", "Science") is not None) == visible  # premise: who reads it
    marking = PracticeRecordService(  # a writer whose defaults are not the entry's
        CreativeOutputWriter(None, SimpleNamespace(default_classification=writers_default), records_store=store),
        rig.reader, rig.callsigns, clock=rig.clock, records=store,
    )

    assert await marking.mark_recording_removed(path, ref["recording_id"], **REMOVAL) is True

    after = (await store.read_entry(path, "captain"))["frontmatter"]
    assert (after["classification"], after.get("department", "")) == (classification, department)
    assert (await rig.persisted(path))["recording"]["status"] == "removed"  # premise: the record was rewritten
    assert (await store.read_entry(path, "agent-other", "Science") is not None) == visible  # no wider, no narrower
    if department:
        assert await store.read_entry(path, "agent-other", department) is not None


class _Framed(_Records):
    """A records reader whose entries carry the given frontmatter."""

    def __init__(self, order: list[str], frontmatter: dict[str, Any]) -> None:
        super().__init__(order)
        self.frontmatter = frontmatter

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any] | None:
        entry = await super().read_entry(path, reader_id, reader_department)
        return None if entry is None else {**entry, "frontmatter": self.frontmatter}


@pytest.mark.parametrize(
    ("frontmatter", "keywords"),
    [
        ({"classification": "ship", "department": ""}, {"classification": "ship"}),
        ({"classification": "department", "department": "Medical"}, {"classification": "department", "department": "Medical"}),
        ({"classification": "", "department": 7}, {"classification": "private"}),
        ({"classification": ["ship"]}, {"classification": "private"}),
        ({"classification": "secret"}, {"classification": "secret"}),
    ],
)
async def test_marking_passes_publish_the_entrys_own_classification_and_department_and_nothing_it_lacks(
    frontmatter: dict[str, Any], keywords: dict[str, Any]
) -> None:
    records = _Framed([], frontmatter)
    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    path = _take_path(LESSON_C, "a")
    records.entries[path] = pr._render(_take_record("take-1", ref, _measured("one_wrong_note", "phrase", LESSON_C), LESSON_C))

    assert await _take_service(records).mark_recording_removed(path, ref["recording_id"], **REMOVAL) is True

    assert records.published[-1]["extra"] == keywords


@pytest.mark.parametrize(
    "frontmatter",
    [{}, None, ["ship"], {"author": "Ezri"}, {"classification": "department"}, {"classification": "department", "department": ""}, {"classification": "department", "department": 7}],
)
async def test_marking_refuses_a_standing_it_cannot_read_and_says_the_recording_still_shows_as_kept(
    frontmatter: Any, caplog: pytest.LogCaptureFixture
) -> None:
    records = _Framed([], frontmatter)
    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    path = _take_path(LESSON_C, "a")
    original = pr._render(_take_record("take-1", ref, _measured("one_wrong_note", "phrase", LESSON_C), LESSON_C))
    records.entries[path] = original

    with caplog.at_level(logging.WARNING, logger=pr.logger.name):
        assert await _take_service(records).mark_recording_removed(path, ref["recording_id"], **REMOVAL) is False

    assert records.published == [] and records.entries[path] == original
    warned = [record.getMessage() for record in caplog.records if record.name == pr.logger.name and record.levelno == logging.WARNING]
    assert len(warned) == 1 and path in warned[0] and "kept" in warned[0]


@pytest.mark.parametrize("case", ["unparseable_frontmatter", "department_that_is_not_text", "no_classification"])
async def test_marking_never_widens_who_can_read_a_take_record_it_cannot_read_the_standing_of(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, case: str
) -> None:
    from probos.creative.output_writer import CreativeOutputWriter
    from probos.knowledge.records_store import FRONTMATTER_UNPARSED_KEY
    from tests.test_ad1378_s0_practice_record import EPOCH, Rig

    ref = recording_ref({"recording_id": "rec-20261129T180000Z-0a0a0a0a", "kind": "agent_synth", "seconds": 4.25, "sha256": "ab" * 32, "removed_by_captain_at": None})
    real_take_record = pr._take_record
    monkeypatch.setattr(pr, "_take_record", lambda take, callsign, ending: {**real_take_record(take, callsign, ending), "recording": dict(ref)})
    rig = Rig(tmp_path, real=True)
    store = rig.records.store
    _, path = await rig.play(EPOCH + 1)
    entry = await store.read_entry(path, "captain")
    frontmatter = {
        "unparseable_frontmatter": "classification: [unclosed\nauthor: Ezri",
        "department_that_is_not_text": "classification: department\ndepartment: 7\nauthor: Ezri",
        "no_classification": "author: Ezri\nstatus: published",
    }[case]
    file = tmp_path / "ship-records" / path
    file.write_bytes(f"---\n{frontmatter}\n---\n{entry['content']}".encode())  # the entry as another hand left it
    original = file.read_bytes()
    visible = case == "no_classification"
    assert (await store.read_entry(path, "agent-other", "") is not None) == visible  # premise: who reads it now
    assert pr._take_of((await store.read_entry(path, "captain"))["content"]) is not None  # premise: it is still a take record
    if case == "unparseable_frontmatter":
        listed = [item for item in await store.list_entries("creative") if item["path"] == path]
        assert [item.get(FRONTMATTER_UNPARSED_KEY) for item in listed] == [True]  # premise: the store knows it did not parse
    marking = PracticeRecordService(
        CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=store),
        rig.reader, rig.callsigns, clock=rig.clock, records=store,
    )

    with caplog.at_level(logging.WARNING, logger=pr.logger.name):
        assert await marking.mark_recording_removed(path, ref["recording_id"], **REMOVAL) is False

    assert file.read_bytes() == original  # not rewritten
    assert (await store.read_entry(path, "agent-other", "") is not None) == visible  # no wider
    assert any(path in record.getMessage() for record in caplog.records if record.levelno == logging.WARNING)


# -- a cancellation during the normal settlement (the review's finding 2) -----------------------------------------------------


@pytest.mark.parametrize("where", ["before_the_lesson_json_write", "during_the_lesson_json_write", "while_the_take_is_marked"])
async def test_a_cancellation_during_the_normal_settlement_still_marks_the_records_and_announces_once(
    world: World, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    lesson = await _lesson(world, LESSON_C)
    attempt = lesson.metas["attempt"]
    entered, release = asyncio.Event(), asyncio.Event()
    takes = world.service._history._practice_records
    real_write, real_mark = world.store.write_lesson, takes.mark_recording_removed

    async def write_lesson(lesson_id: str, data: dict[str, Any]) -> None:
        if where == "during_the_lesson_json_write":
            task.cancel()  # the request is cancelled while lesson.json is being written
            await asyncio.sleep(0)
        else:
            entered.set()
            if where == "before_the_lesson_json_write":
                await release.wait()
        await real_write(lesson_id, data)

    async def mark(*args: Any, **kwargs: Any) -> bool:
        entered.set()
        await release.wait()
        return await real_mark(*args, **kwargs)

    monkeypatch.setattr(world.store, "write_lesson", write_lesson)
    if where == "while_the_take_is_marked":
        monkeypatch.setattr(takes, "mark_recording_removed", mark)
    task = asyncio.create_task(world.service.remove_recordings([attempt.recording_id]))
    if where != "during_the_lesson_json_write":
        await asyncio.wait_for(entered.wait(), 5)
        assert not _wav_of(world, attempt).exists()  # premise: the recording is removed and the marking is under way
        task.cancel()
        await asyncio.sleep(0.01)
        assert not task.done()  # the settlement is finishing before the cancellation is raised
        release.set()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert task.cancelled()
    assert _read_lesson(world, LESSON_C)["rounds"][0]["attempt"]["recording"]["status"] == "removed"
    assert _record_of(world.records.entries[_take_path(LESSON_C, "a")])["recording"]["status"] == "removed"
    assert [event["recording_ids"] for event in world.events.of(EventType.LESSON_RECORDINGS_REMOVED)] == [[attempt.recording_id]]


# -- a cancelled settlement task (round 3 finding 1) -----------------------------------------------------------------------------

INCOMPLETE = "was cancelled before it finished"


async def _the_settlement_task() -> asyncio.Task[Any]:
    for _ in range(200):
        found = [
            task for task in asyncio.all_tasks()
            if not task.done() and getattr(task.get_coro(), "__qualname__", "") == "_LessonHistory._settle"
        ]
        if found:
            assert len(found) == 1
            return found[0]
        await asyncio.sleep(0)
    raise AssertionError("the settlement task never started")


def _incomplete_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage() for record in caplog.records
        if record.name == LOGGER and record.levelno == logging.ERROR and INCOMPLETE in record.getMessage()
    ]


@pytest.mark.parametrize("failure", [False, True])
@pytest.mark.parametrize("who", ["none", "request", "settlement", "both"])
async def test_the_request_is_cancelled_whichever_task_was_cancelled_in_the_normal_settlement(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, who: str, failure: bool
) -> None:
    # Fails against the round-3 helper for settlement and both, with or without a saved store failure: it returned False for a
    # cancelled settlement task, so the request returned its outcomes (or raised the store failure) and logged nothing.
    lesson = await _lesson(world, LESSON_C)
    first, second = lesson.metas["phrase"], lesson.metas["model"]
    real_remove, real_write = world.store.remove_by_captain, world.store.write_lesson
    entered, release = asyncio.Event(), asyncio.Event()

    async def remove(recording_id: str, *, at: Any) -> Any:
        if failure and recording_id == second.recording_id:
            raise OSError("the volume went away")
        return await real_remove(recording_id, at=at)

    async def write_lesson(lesson_id: str, data: dict[str, Any]) -> None:
        entered.set()
        await release.wait()
        await real_write(lesson_id, data)

    monkeypatch.setattr(world.store, "remove_by_captain", remove)
    monkeypatch.setattr(world.store, "write_lesson", write_lesson)
    task = asyncio.create_task(world.service.remove_recordings([first.recording_id, second.recording_id]))
    await asyncio.wait_for(entered.wait(), 5)  # the settlement is parked in the lesson.json write
    settlement = await _the_settlement_task()
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        if who in ("request", "both"):
            task.cancel()
        if who in ("settlement", "both"):
            settlement.cancel()  # in the same step, as a loop shutdown cancels both
        release.set()
        await asyncio.wait({task}, timeout=5)

    assert task.done()
    if who == "none" and not failure:
        assert task.result() == {first.recording_id: "removed", second.recording_id: "removed"}
    elif who == "none":
        with pytest.raises(OSError, match="volume went away"):
            task.result()
    else:
        assert task.cancelled()  # the store failure, if any, gave way to the cancellation
    assert len(_incomplete_lines(caplog)) == (1 if who in ("settlement", "both") else 0)
    if who == "request":
        assert _read_lesson(world, LESSON_C)["rounds"][0]["phrase"]["recording"]["status"] == "removed"  # the settlement finished
        assert len(world.events.of(EventType.LESSON_RECORDINGS_REMOVED)) == 1


@pytest.mark.parametrize("who", ["request", "both"])
async def test_the_request_is_cancelled_whichever_task_was_cancelled_while_a_recording_was_in_flight(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, who: str
) -> None:
    # A settlement-only cancel cannot be built here: the request has to be cancelled to be at this site at all.
    # The "both" cell fails against the round-3 helper on the log line alone (the request raises the cancellation either way).
    attempt = (await _lesson(world, LESSON_C)).metas["attempt"]
    real_list = world.store.list_recordings
    in_flight, settling, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
    listed = 0

    async def remove(recording_id: str, *, at: Any) -> Any:
        in_flight.set()
        await release.wait()
        raise AssertionError("the request was cancelled before the store could be called")

    async def list_recordings() -> Any:
        nonlocal listed
        listed += 1
        if listed > 1:  # the settlement's own listing
            settling.set()
            await release.wait()
        return await real_list()

    monkeypatch.setattr(world.store, "remove_by_captain", remove)
    monkeypatch.setattr(world.store, "list_recordings", list_recordings)
    task = asyncio.create_task(world.service.remove_recordings([attempt.recording_id]))
    await asyncio.wait_for(in_flight.wait(), 5)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        task.cancel()
        await asyncio.wait_for(settling.wait(), 5)  # the settlement is parked in its listing
        if who == "both":
            settlement = await _the_settlement_task()
            task.cancel()
            settlement.cancel()
        release.set()
        await asyncio.wait({task}, timeout=5)

    assert task.done() and task.cancelled()
    assert len(_incomplete_lines(caplog)) == (1 if who == "both" else 0)


# -- the start check and a pending unlink (the review's finding 5) -------------------------------------------------------------


async def test_the_start_check_of_another_phrase_still_finishes_a_pending_unlink(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    removed = (await _lesson(world, LESSON_C)).metas["attempt"]
    release = _lock(_wav_of(world, removed), monkeypatch)
    try:
        assert await world.service.remove_recordings([removed.recording_id]) == {removed.recording_id: "pending_unlink"}
    finally:
        release()
    assert _wav_of(world, removed).exists() and _sidecar_of(world, removed)["pending_unlink"] is True  # premise: the unlink is pending

    check = await _check(world, phrase_key="a-phrase-with-no-lesson")

    assert check.ok and check.previous is None  # premise: the phrase names no recording
    assert not _wav_of(world, removed).exists() and _sidecar_of(world, removed)["pending_unlink"] is False


# -- the lesson that is open: start, end, next round, skip retention, snapshot, expiry (L4b2a) -------------------------------------

HXI = SRC.parents[1] / "ui" / "src" / "__tests__" / "fixtures" / "ad1378"
START_ARGS = {"agent_id": AGENT, "agent_type": "counselor", "thread_id": THREAD, "phrase_label": "Twinkle, phrase 1"}
MUTED_SENTENCE = "Hearing is muted for Ezri. Unmute it in the HXI to start a lesson; the lesson service never unmutes it."
BAD_LABEL = "A phrase label is 1 to 60 characters, holds at least one letter or digit, and is not too long once it is normalised."
NOT_THERE = "The lesson record could not be written, so nothing was changed. Try again."
_MISSING = object()


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def _start(world: World, **overrides: Any) -> dict[str, Any]:
    """A start that must not be refused: its answer, a snapshot with ``start_check``."""
    answer = await world.service.start(**{**START_ARGS, **overrides})
    assert isinstance(answer, dict), f"the start was refused: {answer}"  # premise
    return answer


def _disk(world: World) -> dict[str, dict[str, Any]]:
    """Every ``lesson.json`` under the recordings root, by lesson id: what the authority holds."""
    return {path.parent.name: json.loads(path.read_text(encoding="utf-8")) for path in sorted(world.root.glob("*/lesson.json"))}


def _hxi_fixture(name: str) -> Any:
    return json.loads((HXI / f"{name}.json").read_text(encoding="utf-8"))


def _hxi_problems(value: Any, *, snapshot: bool = True) -> list[str]:
    """The fields ``isLessonSnapshot`` (``isLessonChanged`` when ``snapshot`` is false) of ``lessonsApi.ts`` refuses in ``value``:
    its field rules, ported. A field the value lacks fails, even one that may be null."""

    def text(item: Any) -> bool:
        return isinstance(item, str)

    def text_or_none(item: Any) -> bool:
        return item is None or isinstance(item, str)

    def number(item: Any) -> bool:
        return isinstance(item, (int, float)) and not isinstance(item, bool) and math.isfinite(item)

    def measured(item: Any) -> bool:
        stats = item.get("stats") if isinstance(item, dict) else None
        return item is None or (
            number(item.get("round")) and text(item.get("beat")) and isinstance(stats, dict)
            and all(key not in stats or stats[key] is None or number(stats[key]) for key in ("note_errors", "median_abs_onset_ms"))
        )

    rules = {
        "lesson_id": lambda item: text(item) and item != "",
        "agent_id": lambda item: text(item) and item != "",
        "thread_id": text_or_none,
        "timeline_id": text_or_none,
        "phrase_key": text,
        "status": text,
        "state": text,
        "round": number,
        "paused": text_or_none,
        "records_audio": lambda item: isinstance(item, bool),
        "ended_by": text_or_none,
    }
    if snapshot:
        rules |= {"phrase_label": text, "started_at": text, "last_measured": measured}
    if not isinstance(value, dict):
        return ["not an object"]
    return [key for key, rule in rules.items() if not rule(value.get(key, _MISSING))]


def _hxi_start_check_problem(value: Any) -> bool:
    """``readStartCheck``: ``ok`` is a boolean and ``findings`` a list of text."""
    return not (
        isinstance(value, dict) and isinstance(value.get("ok"), bool)
        and isinstance(value.get("findings"), list) and all(isinstance(item, str) for item in value["findings"])
    )


async def test_start_writes_the_section_5_record_and_answers_its_snapshot(world: World) -> None:
    world.floor.signal_seen = True
    answer = await _start(world, retention_check=False)
    lesson_id = answer["lesson_id"]
    assert LESSON_ID_RE.fullmatch(lesson_id) and lesson_id.startswith("lesson-20261201T030000Z-")  # the UTC stamp of the clock
    clean_check = {
        "ok": True, "findings": [], "previous": None, "lessons_on_phrase": 0,
        "earlier_crews": {"lessons": 0, "last_at": None, "last_date": None, "callsign": None},
        "retention_unavailable": None,
        "reconcile": {
            name: [] for name in ("adopted", "partials_removed", "unlinks_completed", "missing_unexplained", "restarted", "unreadable", "failed")
        },
        "stasis_before": False,
    }
    expected = {
        **HEADER,
        "lesson_id": lesson_id, "agent_id": AGENT, "agent_type": "counselor", "callsign": "Ezri", "thread_id": THREAD,
        "phrase_key": "twinkle-phrase-1", "phrase_label": "Twinkle, phrase 1", "started_at": NOW_ISO, "ended_at": None,
        "status": "open", "ended_by": None, "state": "awaiting_phrase", "timeline_id": TIMELINE, "pauses": [],
        "tts_signal": "seen", "start_check": clean_check, "retention": None,
        "rounds": [{"round": 1, "started_at": NOW_ISO, "ended_at": None, "completed": None, "closed_by": None, "events": []}],
        "summary": {"rounds_completed": 0, "first_attempt": None, "best_retry": None},
    }

    record = _read_lesson(world, lesson_id)

    assert record == expected and list(record) == list(expected)  # every key of section 5, in its order
    assert answer == {
        "lesson_id": lesson_id, "agent_id": AGENT, "thread_id": THREAD, "timeline_id": TIMELINE, "phrase_key": "twinkle-phrase-1",
        "status": "open", "state": "awaiting_phrase", "round": 1, "paused": None, "records_audio": True, "ended_by": None,
        "phrase_label": "Twinkle, phrase 1", "started_at": NOW_ISO, "last_measured": None, "start_check": clean_check,
    }
    (entry,) = world.records.published
    assert entry["path"] == f"creative/Ezri/music-{lesson_id}.md" and (entry["medium"], entry["skill_id"]) == ("music", "violin_by_ear")
    assert entry["content"] == render_lesson(record, tz=UTC_MINUS_7) and parse_lesson(entry["content"]) == record
    assert "lesson 2026-11-30, Twinkle, phrase 1" in entry["content"]  # the local date of 03:00Z in UTC-7, not the UTC date
    assert world.events.sent == [(EventType.LESSON_CHANGED, lesson_changed_payload(record))]
    extras = ("phrase_label", "started_at", "last_measured", "start_check")
    assert world.events.sent[0][1] == {key: value for key, value in answer.items() if key not in extras}


async def test_a_lesson_the_service_started_is_read_back_by_the_history_side_and_closed_by_a_restart(world: World) -> None:
    started = await _start(world)
    lesson_id = started["lesson_id"]

    listing = await world.service.list_lessons()

    assert listing["unreadable"] == []  # the record is one the store's reader and the list's parser accept
    assert [(row["lesson_id"], row["status"], row["crew"], row["phrase_label"]) for row in listing["lessons"]] == [
        (lesson_id, "open", "current", "Twinkle, phrase 1")
    ]
    restarted = LessonService(**world.parts)  # a new process over the same directories
    found = await restarted.reconcile()
    assert (found.restarted, found.failed, found.unreadable) == ((lesson_id,), (), ())
    after = _read_lesson(world, lesson_id)
    assert (after["status"], after["ended_by"], after["ended_at"]) == ("closed", "restart", None)
    assert (after["rounds"][0]["closed_by"], after["rounds"][0]["completed"]) == ("lesson_end", False)
    assert await restarted.snapshot() is None


async def test_start_and_end_write_lesson_json_then_the_entry_then_announce(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    real_write = world.store.write_lesson
    on_disk: list[tuple[str, str | None]] = []

    def status_on_disk() -> str | None:
        found = _disk(world)
        return next(iter(found.values()))["status"] if found else None

    async def spy(lesson_id: str, data: dict[str, Any]) -> None:
        world.order.append("write_lesson")
        await real_write(lesson_id, data)

    monkeypatch.setattr(world.store, "write_lesson", spy)
    world.records.on_publish = lambda entry: on_disk.append(("entry", status_on_disk()))
    world.events.on_emit = lambda event, data: on_disk.append(("event", status_on_disk()))

    started = await _start(world)
    await world.service.end(started["lesson_id"])

    path = f"creative/Ezri/music-{started['lesson_id']}.md"
    assert world.order == ["write_lesson", f"publish:{path}", "emit:lesson_changed"] * 2
    assert on_disk == [("entry", "open"), ("event", "open"), ("entry", "closed"), ("event", "closed")]  # already written when it ran


async def test_start_opens_nothing_and_end_closes_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    async def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the lesson service reserved, committed, discarded or removed a recording")

    for name in ("reserve", "commit", "discard_uncommitted", "remove_by_captain", "reconcile"):
        monkeypatch.setattr(world.store, name, refuse)

    started = await _start(world)
    folder = world.root / started["lesson_id"]
    assert sorted(path.name for path in folder.iterdir()) == ["lesson.json"]  # no capture, no recording, no marker

    await world.service.end(started["lesson_id"])

    assert sorted(path.name for path in folder.iterdir()) == ["lesson.json"]
    assert (set(world.hearing.reads), world.hearing.muted_agents) == ({AGENT}, set())  # muted() was the only call; the mute is as it was
    assert world.floor.signal_seen is False  # and the floor was only read, by a stand-in that raises on anything else


async def test_start_refused_while_muted_and_never_unmutes(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.hearing.muted_agents.add(AGENT)

    async def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a muted start read or wrote more than the mute")

    for name in ("read_lessons", "list_recordings", "audio_size", "write_lesson"):
        monkeypatch.setattr(world.store, name, refuse)

    refusal = await world.service.start(**START_ARGS)

    assert refusal == LessonRefusal("hearing_muted", MUTED_SENTENCE)
    assert MUTED_SENTENCE == _hxi_fixture("lessons-start-409-muted")["detail"]["message"]  # the HXI's own fixture says the same
    assert (world.hearing.reads, world.hearing.muted_agents) == ([AGENT], {AGENT})  # one read of the mute, which is still on
    assert world.threads.asked == []  # the conversation was not even asked about
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])
    assert await world.service.snapshot() is None  # no lesson is open
    monkeypatch.undo()
    world.hearing.muted_agents.clear()
    assert isinstance(await world.service.start(**START_ARGS), dict)  # premise: the same call opens a lesson once the mute is lifted


@pytest.mark.parametrize(
    ("field", "value", "code", "message", "asked"),
    [
        ("phrase_label", "", "bad_label", BAD_LABEL, []),
        ("phrase_label", "   ", "bad_label", BAD_LABEL, []),
        ("phrase_label", "x" * 61, "bad_label", BAD_LABEL, []),
        ("phrase_label", " ?!… ", "bad_label", BAD_LABEL, []),
        ("phrase_label", None, "bad_label", BAD_LABEL, []),
        ("phrase_label", 7, "bad_label", BAD_LABEL, []),
        ("thread_id", "elsewhere", "thread_not_with_agent", "That conversation does not include Ezri, so a lesson cannot start in it.", [(AGENT, "elsewhere")]),
    ],
)
async def test_a_refused_start_leaves_no_open_lesson_and_writes_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, field: str, value: Any, code: str, message: str, asked: list[tuple[str, str]]
) -> None:
    async def refuse(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a refused start read the history or wrote")

    for name in ("read_lessons", "list_recordings", "write_lesson"):
        monkeypatch.setattr(world.store, name, refuse)

    refusal = await world.service.start(**{**START_ARGS, field: value})

    assert refusal == LessonRefusal(code, message)
    assert world.threads.asked == asked  # the label is judged before the conversation, and both before the history is read
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])
    assert await world.service.snapshot() is None
    monkeypatch.undo()
    assert isinstance(await world.service.start(**START_ARGS), dict)  # premise: the arguments are otherwise good


async def test_start_refuses_a_thread_without_the_agent(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.threads.members.discard((AGENT, THREAD))

    refusal = await world.service.start(**START_ARGS)

    assert refusal == LessonRefusal("thread_not_with_agent", "That conversation does not include Ezri, so a lesson cannot start in it.")
    assert world.threads.asked == [(AGENT, THREAD)]
    world.threads.members.add((AGENT, THREAD))
    world.threads.error = RuntimeError("the thread store is down")  # a check that cannot be made fails closed
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        failed = await world.service.start(**START_ARGS)
    assert isinstance(failed, LessonRefusal) and failed.code == "thread_not_with_agent"
    assert any("could not be checked" in record.getMessage() and THREAD in record.getMessage() for record in caplog.records)
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])
    world.threads.error = None
    assert isinstance(await world.service.start(**START_ARGS), dict)  # premise: with the agent in it, the same start opens


@pytest.mark.parametrize("bad", [{"agent_id": ""}, {"agent_id": None}, {"agent_type": ""}, {"agent_type": 7}])
async def test_start_refuses_an_agent_it_cannot_name(world: World, bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        await world.service.start(**{**START_ARGS, **bad})
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])


async def test_one_lesson_ship_wide(world: World) -> None:
    first = await _start(world)

    other = await world.service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})
    same = await world.service.start(**START_ARGS)

    for refusal in (other, same):
        assert isinstance(refusal, LessonRefusal) and refusal.code == "lesson_in_progress"
        assert "Ezri" in refusal.message and "Twinkle, phrase 1" in refusal.message
    assert (len(_disk(world)), len(world.records.published), len(world.events.sent)) == (1, 1, 1)  # a refusal writes and says nothing
    assert (await world.service.snapshot())["lesson_id"] == first["lesson_id"]
    assert isinstance(await world.service.end(first["lesson_id"]), dict)
    second = await _start(world, agent_id=OTHER_AGENT)  # the slot is free again
    assert second["lesson_id"] != first["lesson_id"] and second["agent_id"] == OTHER_AGENT


async def test_two_starts_at_once_open_exactly_one_lesson(world: World) -> None:
    world.threads.gate = asyncio.Event()  # both starts are past "no lesson is open" before either writes
    tasks = [
        asyncio.create_task(world.service.start(**START_ARGS)),
        asyncio.create_task(world.service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})),
    ]
    for _ in range(500):
        if len(world.threads.asked) == 2:
            break
        await asyncio.sleep(0.01)
    assert len(world.threads.asked) == 2, "the two starts never both reached the conversation check"
    world.threads.gate.set()

    results = await asyncio.gather(*tasks)

    opened = [result for result in results if isinstance(result, dict)]
    refused = [result for result in results if isinstance(result, LessonRefusal)]
    assert (len(opened), [refusal.code for refusal in refused]) == (1, ["lesson_in_progress"])
    on_disk = _disk(world)
    assert list(on_disk) == [opened[0]["lesson_id"]] and on_disk[opened[0]["lesson_id"]]["status"] == "open"
    assert (len(world.records.published), len(world.events.sent)) == (1, 1)


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("Twinkle, phrase 1", "twinkle-phrase-1"),
        ("  Ode à la joie!  ", "ode-a-la-joie"),
        ("Ä--B__c  d", "a-b-c-d"),
        ("ＡＢＣ　１２", "abc-12"),
        ("Straße", "strasse"),
        ("★ Twinkle ★", "twinkle"),
        ("きらきら星", "きらきら星"),
        ("Twinkle²", "twinkle2"),
        ("A\u034fB", "ab"),  # U+034F is a mark (Mn) with a combining class of zero
        ("A\u0903B", "ab"),  # a spacing mark (Mc)
        ("A\u20ddB", "ab"),  # an enclosing mark (Me)
        ("???", ""),
        ("   ", ""),
        ("_-_", ""),
        ("", ""),
    ],
)
def test_the_label_becomes_the_phrase_key(label: str, key: str) -> None:
    assert phrase_key_of(label) == key


@pytest.mark.parametrize(
    ("label", "stored", "key"),
    [
        ("  Twinkle, phrase 1  ", "Twinkle, phrase 1", "twinkle-phrase-1"),
        ("Ode à la joie", "Ode à la joie", "ode-a-la-joie"),
        ("x" * 60, "x" * 60, "x" * 60),
        (" " + "y" * 60 + " ", "y" * 60, "y" * 60),
    ],
)
async def test_start_stores_the_trimmed_label_and_its_key(world: World, label: str, stored: str, key: str) -> None:
    answer = await _start(world, phrase_label=label)

    record = _read_lesson(world, answer["lesson_id"])
    assert (record["phrase_label"], record["phrase_key"]) == (stored, key)
    assert (answer["phrase_label"], answer["phrase_key"], world.events.sent[0][1]["phrase_key"]) == (stored, key, key)
    assert f", {stored}" in world.records.published[0]["content"].splitlines()[0]  # the entry's heading names the trimmed label


NO_MODEL_SENTENCE = "the previous lesson has no phrase or model she heard to check against"
UNREADABLE_NEWER = "A newer lesson record on this phrase could not be read, so the previous lesson is not known."


@pytest.mark.parametrize(
    "scenario",
    ["first_ever", "previous_with_a_model", "box_off", "previous_with_nothing_to_check", "newer_record_unreadable", "earlier_crew_only"],
)
async def test_the_start_check_and_the_retention_decision(world: World, caplog: pytest.LogCaptureFixture, scenario: str) -> None:
    phrase = {"phrase_key": "twinkle-phrase-1"}  # what the label "Twinkle, phrase 1" stands for
    if scenario in ("previous_with_a_model", "box_off"):
        await _lesson(world, LESSON_C, **phrase)
    elif scenario == "previous_with_nothing_to_check":
        await _lesson(world, LESSON_C, shape="empty", **phrase)
    elif scenario == "newer_record_unreadable":
        await _lesson(world, LESSON_B, **phrase)
        await world.store.write_lesson(LESSON_D, {})
        (world.root / LESSON_D / "lesson.json").write_text("{torn", encoding="utf-8")
    elif scenario == "earlier_crew_only":
        await _lesson(world, LESSON_A, timeline_id=EARLIER_TIMELINE, **phrase)
        await _lesson(world, LESSON_B, timeline_id=EARLIER_TIMELINE, **phrase)
    pending = {
        "status": "pending", "previous_lesson_id": LESSON_C, "against": {"lesson_id": LESSON_C, "round": 1, "beat": "model"},
        "given": "phrase label only",
        "events": [],  # L4b2b4 (A91): the check is no round, so a failed retention play has a list of its own to be written in
    }
    expected = {
        "first_ever": ({"status": "not_applicable", "reason": "first lesson of this crew"}, "awaiting_phrase", 1),
        "previous_with_a_model": (pending, "retention_check", 0),
        "box_off": (None, "awaiting_phrase", 1),
        "previous_with_nothing_to_check": ({"status": "not_applicable", "reason": NO_MODEL_SENTENCE}, "awaiting_phrase", 1),
        "newer_record_unreadable": ({"status": "not_applicable", "reason": UNREADABLE_NEWER}, "awaiting_phrase", 1),
        "earlier_crew_only": ({"status": "not_applicable", "reason": "first lesson of this crew"}, "awaiting_phrase", 1),
    }[scenario]

    with caplog.at_level(logging.INFO, logger=LOGGER):
        answer = await _start(world, retention_check=scenario != "box_off")

    record = _read_lesson(world, answer["lesson_id"])
    retention, state, round_number = expected
    assert (record["retention"], record["state"], answer["state"], answer["round"]) == (retention, state, state, round_number)
    assert record["tts_signal"] == "none_seen"  # the floor has been told of no speech yet
    assert [item["round"] for item in record["rounds"]] == ([] if state == "retention_check" else [1])  # no round opens before the check
    assert answer["start_check"] == record["start_check"] and not _hxi_start_check_problem(answer["start_check"])
    findings = answer["start_check"]["findings"]
    assert answer["start_check"]["ok"] is (scenario != "newer_record_unreadable") and bool(findings) is (scenario == "newer_record_unreadable")
    lines = [(r.levelno, r.getMessage()) for r in caplog.records if r.name == LOGGER and "started for" in r.getMessage()]
    assert len(lines) == 1  # one line says the start was checked: INFO when clean, WARNING on any finding
    assert lines[0][0] == (logging.WARNING if findings else logging.INFO) and all(finding in lines[0][1] for finding in findings)
    if scenario == "previous_with_a_model":
        assert answer["start_check"]["previous"]["lesson_id"] == LESSON_C and answer["start_check"]["lessons_on_phrase"] == 1
        assert (answer["state"], answer["round"]) == ("retention_check", 0) == (
            _hxi_fixture("lessons-start-200")["state"], _hxi_fixture("lessons-start-200")["round"]
        )  # the HXI's fixture for a start that opens with the check
    if scenario == "earlier_crew_only":
        assert (answer["start_check"]["earlier_crews"]["lessons"], answer["start_check"]["lessons_on_phrase"]) == (2, 0)


async def test_a_finding_blocks_nothing_and_start_changes_nothing_but_the_new_lesson(world: World, caplog: pytest.LogCaptureFixture) -> None:
    lesson = await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    vanished = lesson.metas["attempt"]
    _wav_of(world, vanished).unlink()  # a recording that went missing with no tombstone
    folder = world.root / LESSON_C
    _write_wav(folder / "rec-20261129T180000Z-0badcafe.wav")  # a capture a crash left: no sidecar
    (folder / "rec-20261129T180000Z-deadbeef.wav.part").write_bytes(b"half")
    before = _tree(world.root)

    with caplog.at_level(logging.INFO, logger=LOGGER):
        answer = await _start(world)

    sentence = (
        f"The recording {vanished.recording_id} of lesson {LESSON_C} is missing: its audio file is gone and the Captain did not "
        "remove it. Nothing was repaired."
    )
    assert answer["start_check"]["ok"] is False and answer["start_check"]["findings"] == [sentence]  # the HXI shows it amber
    assert answer["status"] == "open"  # a finding blocks nothing
    after = _tree(world.root)
    assert set(after) - set(before) == {f"{answer['lesson_id']}/lesson.json"}  # only the new lesson is written
    assert {path for path in before if after.get(path) != before[path]} == set()  # nothing was repaired, adopted, removed or rewritten
    (warning,) = [r for r in caplog.records if r.name == LOGGER and r.levelno == logging.WARNING and "started for" in r.getMessage()]
    assert sentence in warning.getMessage()


@pytest.mark.parametrize(
    ("stasis_s", "has_previous", "built_at", "expected"),
    [
        (0.0, True, NOW, False),
        (3600.0, True, NOW, True),
        (3600.0, False, NOW, False),
        (3600.0, True, datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc).timestamp(), False),  # the previous lesson began after the service did
    ],
)
async def test_the_start_check_says_when_a_stasis_lies_between(
    world: World, stasis_s: float, has_previous: bool, built_at: float, expected: bool
) -> None:
    if has_previous:
        await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")  # began 2026-11-29T18:00:00Z
    clock = _Clock(built_at)
    service = LessonService(**{**world.parts, "stasis_s_at_boot": stasis_s, "clock": clock})
    clock.now = NOW  # the vessel has run since it was built

    answer = await service.start(**START_ARGS)

    assert isinstance(answer, dict)
    assert answer["start_check"]["stasis_before"] is expected
    assert _read_lesson(world, answer["lesson_id"])["start_check"]["stasis_before"] is expected  # the record says so
    assert answer["start_check"]["ok"] is True  # a stasis is a fact the record carries, not a finding


async def test_a_started_lesson_records_the_timeline_it_began_in(world: World) -> None:
    answer = await _start(world)
    world.timeline.value = "7c8d9e0f-0000-4000-8000-0000000000cc"  # the vessel is another crew's by now

    await world.service.next_round(answer["lesson_id"])

    assert _read_lesson(world, answer["lesson_id"])["timeline_id"] == TIMELINE  # recorded as it was at the start
    assert [event["timeline_id"] for event in world.events.of(EventType.LESSON_CHANGED)] == [TIMELINE, TIMELINE]
    assert "timeline 1a2b3c4d:" in world.records.published[-1]["content"]


@pytest.mark.parametrize("value", ["unknown", "", None, RuntimeError("no identity yet")])
async def test_a_started_lesson_records_an_unknown_timeline_as_null_with_a_warning(
    world: World, caplog: pytest.LogCaptureFixture, value: Any
) -> None:
    world.timeline.value = value

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        answer = await _start(world)

    assert answer["timeline_id"] is None and _read_lesson(world, answer["lesson_id"])["timeline_id"] is None
    assert world.events.sent[0][1]["timeline_id"] is None
    assert "A lesson record of the crew of timeline not attributed: a record, not a memory." in world.records.published[0]["content"]
    assert any("attributed to no crew" in record.getMessage() for record in caplog.records)


@pytest.mark.parametrize(("retention", "beat"), [(False, "phrase"), (True, "retention")])
async def test_pauses_recorded_once_per_mute(world: World, retention: bool, beat: str) -> None:
    if retention:
        await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world, retention_check=retention))["lesson_id"]
    folder = world.root / lesson_id

    assert (await world.service.snapshot())["paused"] is None
    assert _read_lesson(world, lesson_id)["pauses"] == []  # no mute, no entry
    published = len(world.records.published)

    world.hearing.muted_agents.add(AGENT)
    assert (await world.service.snapshot())["paused"] == PAUSED == "hearing_muted"
    first = {"seen_at": NOW_ISO, "beat": beat, "seen_by": "status"}  # the beat the lesson is waiting for, as a route saw it
    assert _read_lesson(world, lesson_id)["pauses"] == [first]
    assert len(world.records.published) == published + 1  # the entry says so too, from the same state
    assert parse_lesson(world.records.published[-1]["content"])["pauses"] == [first]

    written = (folder / "lesson.json").read_bytes()
    for _ in range(3):
        assert (await world.service.snapshot())["paused"] == PAUSED  # still the same mute: seen again, not recorded again
    assert ((folder / "lesson.json").read_bytes(), len(world.records.published)) == (written, published + 1)

    world.hearing.muted_agents.clear()
    world.clock.now = NOW + 60
    assert (await world.service.snapshot())["paused"] is None  # the mute is read every time: no copy is kept
    assert (folder / "lesson.json").read_bytes() == written  # an unmute seen writes nothing
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = NOW + 120
    assert (await world.service.snapshot())["paused"] == PAUSED
    assert _read_lesson(world, lesson_id)["pauses"] == [first, {"seen_at": _iso(NOW + 120), "beat": beat, "seen_by": "status"}]
    assert len(world.events.sent) == 1  # the service emits nothing at a mute (D20): only the start is announced


async def test_two_status_reads_that_first_see_a_mute_record_one_pause(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(AGENT)

    snapshots = await asyncio.gather(world.service.snapshot(), world.service.snapshot())

    assert [snapshot["paused"] for snapshot in snapshots] == [PAUSED, PAUSED]
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1


@pytest.mark.parametrize("control", ["next_round", "skip_retention", "end"])
async def test_every_control_is_allowed_while_paused_and_records_the_pause_it_sees(world: World, control: str) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]  # the retention check comes first: all three controls apply to it
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = NOW + 30
    published, announced = len(world.records.published), len(world.events.sent)

    answer = await getattr(world.service, control)(lesson_id)

    assert isinstance(answer, dict) and answer["paused"] == PAUSED
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(NOW + 30), "beat": "retention", "seen_by": "status"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced + 1)  # the pause and the change: one write
    assert world.events.sent[-1][1]["paused"] == PAUSED
    if control != "end":
        written = (world.root / lesson_id / "lesson.json").read_bytes()
        assert (await world.service.snapshot())["paused"] == PAUSED
        assert (world.root / lesson_id / "lesson.json").read_bytes() == written  # the control recorded this mute: a status read adds nothing


async def test_a_pause_that_cannot_be_written_is_tried_again_by_the_next_status_read(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(AGENT)
    real_write = world.store.write_lesson

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)

    assert (await world.service.snapshot())["paused"] == PAUSED  # the status read still answers, with the mute as it reads now
    assert _read_lesson(world, lesson_id)["pauses"] == []  # and nothing was written
    monkeypatch.setattr(world.store, "write_lesson", real_write)

    assert (await world.service.snapshot())["paused"] == PAUSED
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1  # the next read recorded it, once


async def test_end_closes_the_open_round_and_clears_the_lesson(world: World, caplog: pytest.LogCaptureFixture) -> None:
    started = await _start(world, retention_check=False)
    lesson_id = started["lesson_id"]
    world.clock.now = NOW + 600
    at = _iso(NOW + 600)

    with caplog.at_level(logging.INFO, logger=LOGGER):
        ended = await world.service.end(lesson_id)

    assert any(record.levelno == logging.INFO and f"lesson {lesson_id} ended (captain)" in record.getMessage() for record in caplog.records)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", "captain", at)
    assert record["rounds"] == [{"round": 1, "started_at": NOW_ISO, "ended_at": at, "completed": False, "closed_by": "lesson_end", "events": []}]
    assert record["summary"] == {"rounds_completed": 0, "first_attempt": None, "best_retry": None}
    assert ended == {
        "lesson_id": lesson_id, "agent_id": AGENT, "thread_id": THREAD, "timeline_id": TIMELINE, "phrase_key": "twinkle-phrase-1",
        "status": "closed", "state": "closed", "round": 1, "paused": None, "records_audio": True, "ended_by": "captain",
        "phrase_label": "Twinkle, phrase 1", "started_at": NOW_ISO, "last_measured": None,
    }
    assert await world.service.snapshot() is None  # the open lesson is cleared
    assert world.events.sent[-1] == (EventType.LESSON_CHANGED, lesson_changed_payload(record))
    assert world.events.sent[-1][1]["status"] == "closed" and world.events.sent[-1][1]["ended_by"] == "captain"
    last = world.records.published[-1]
    assert last["path"] == world.records.published[0]["path"] and last["content"] == render_lesson(record, tz=UTC_MINUS_7)  # rewritten in place
    refusal = LessonRefusal("lesson_not_found", "No open lesson has that id.")
    assert await world.service.end(lesson_id) == refusal  # there is nothing left to end
    assert (len(world.records.published), len(world.events.sent)) == (2, 2)


async def test_ending_a_lesson_during_its_retention_check_closes_no_round_and_does_not_measure_it(world: World) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]
    assert _read_lesson(world, lesson_id)["rounds"] == []  # premise: no round is open yet

    await world.service.end(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["rounds"]) == ("closed", "captain", [])
    assert record["retention"]["status"] == "pending"  # it was never measured, and is not said to have been skipped


async def test_next_round_closes_the_round_as_the_captains_and_opens_the_next(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = NOW + 300
    second_at = _iso(NOW + 300)

    answer = await world.service.next_round(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert record["rounds"] == [
        {"round": 1, "started_at": NOW_ISO, "ended_at": second_at, "completed": False, "closed_by": "captain", "events": []},
        {"round": 2, "started_at": second_at, "ended_at": None, "completed": None, "closed_by": None, "events": []},
    ]
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("open", "awaiting_phrase", None, None)
    assert (answer["round"], answer["state"], answer["status"]) == (2, "awaiting_phrase", "open")
    assert world.events.sent[-1] == (EventType.LESSON_CHANGED, lesson_changed_payload(record)) and world.events.sent[-1][1]["round"] == 2
    world.clock.now = NOW + 900
    assert (await world.service.next_round(lesson_id))["round"] == 3  # again: round 2 closes, round 3 opens
    rounds = _read_lesson(world, lesson_id)["rounds"]
    assert [(item["round"], item["closed_by"], item["ended_at"]) for item in rounds] == [
        (1, "captain", second_at), (2, "captain", _iso(NOW + 900)), (3, None, None)
    ]


async def test_next_round_during_the_retention_check_moves_on_without_it(world: World) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]
    world.clock.now = NOW + 20

    answer = await world.service.next_round(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert record["retention"]["status"] == "skipped" and (record["state"], answer["state"], answer["round"]) == ("awaiting_phrase", "awaiting_phrase", 1)
    assert [(item["round"], item["started_at"]) for item in record["rounds"]] == [(1, _iso(NOW + 20))]  # no round was open to close


async def test_skip_retention_marks_the_block_skipped_and_waits_for_the_phrase(world: World) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]
    world.clock.now = NOW + 45

    answer = await world.service.skip_retention(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert record["retention"] == {
        "status": "skipped", "previous_lesson_id": LESSON_C, "against": {"lesson_id": LESSON_C, "round": 1, "beat": "model"},
        "given": "phrase label only",
        "events": [],  # L4b2b4 (A91): a skip keeps the events of the check (none here: no play failed)
    }  # the rest of the block is kept
    assert (record["state"], answer["state"], answer["round"]) == ("awaiting_phrase", "awaiting_phrase", 1)
    assert [(item["round"], item["started_at"], item["closed_by"]) for item in record["rounds"]] == [(1, _iso(NOW + 45), None)]
    assert world.events.sent[-1] == (EventType.LESSON_CHANGED, lesson_changed_payload(record))
    published, announced = len(world.records.published), len(world.events.sent)

    again = await world.service.skip_retention(lesson_id)  # there is no check left to skip

    assert again == LessonRefusal("not_allowed_now", NEXT_SENTENCES["awaiting_phrase"])  # the machine's own sentence
    assert (len(world.records.published), len(world.events.sent), _read_lesson(world, lesson_id)) == (published, announced, record)


@pytest.mark.parametrize("control", ["end", "next_round", "skip_retention"])
async def test_a_control_for_a_lesson_that_is_not_open_is_not_found_and_writes_nothing(world: World, control: str) -> None:
    call = getattr(world.service, control)
    refusal = LessonRefusal("lesson_not_found", "No open lesson has that id.")

    assert await call(LESSON_C) == refusal  # nothing is open at all
    started = await _start(world)
    before = (_tree(world.root), len(world.records.published), len(world.events.sent))
    assert await call(LESSON_C) == refusal  # another lesson's id
    assert await call("") == refusal and await call(None) == refusal  # type: ignore[arg-type]
    assert (_tree(world.root), len(world.records.published), len(world.events.sent)) == before
    assert (await world.service.snapshot())["lesson_id"] == started["lesson_id"]  # the open lesson is untouched
    await world.service.end(started["lesson_id"])
    assert await call(started["lesson_id"]) == refusal  # one that has ended


def _at(minutes: float, seconds: float = 0) -> float:
    return NOW + minutes * 60 + seconds


@pytest.mark.parametrize(
    ("idle", "longest", "checked", "ran_out"),
    [
        (20, 90, 45, 20),  # idle: the Captain came back much later, and the lesson ended when the idle minutes ran out
        (20, 90, 20, 20),  # at the very moment it ran out
        (120, 90, 100, 90),  # max: the idle minutes are longer than the lesson may be, so ninety ends it
        (20, 10, 25, 10),  # the maximum came before the idle minutes did
        (5, 90, 40, 5),  # and here the idle minutes came first
    ],
)
async def test_lazy_idle_and_max_expiry(world: World, idle: int, longest: int, checked: int, ran_out: int) -> None:
    world.config.idle_minutes, world.config.max_minutes = idle, longest  # both are read when the lesson is touched
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    if checked != ran_out:
        world.clock.now = _at(ran_out, -1)
        still = await world.service.snapshot()
        assert still is not None and still["status"] == "open"  # premise: one second short of the limit, it is open
        assert len(world.events.sent) == 1  # and nothing was announced for it
    world.clock.now = _at(checked)  # a status read at this time; nothing else touches the lesson

    assert await world.service.snapshot() is None

    ended_at = _iso(_at(ran_out))  # the moment the limit was reached, not the moment of the check
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", "expired", ended_at)
    assert (record["rounds"][-1]["ended_at"], record["rounds"][-1]["closed_by"], record["rounds"][-1]["completed"]) == (
        ended_at, "lesson_end", False
    )  # the open round ends with the lesson, at the same moment
    assert world.events.sent[-1] == (EventType.LESSON_CHANGED, lesson_changed_payload(record))
    assert world.events.sent[-1][1]["ended_by"] == "expired" and world.events.sent[-1][1]["status"] == "closed"
    assert world.records.published[-1]["content"] == render_lesson(record, tz=UTC_MINUS_7)  # the entry says so too


async def test_only_a_beat_is_activity_so_controls_and_status_reads_leave_the_idle_deadline(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]  # the start counts as the first activity (A60)
    world.clock.now = _at(5)
    assert (await world.service.snapshot()) is not None  # a status read
    world.clock.now = _at(10)
    assert isinstance(await world.service.next_round(lesson_id), dict)  # a control
    world.clock.now = _at(12)
    refused = await world.service.skip_retention(lesson_id)  # a refused control: there is no retention check to skip
    assert isinstance(refused, LessonRefusal) and refused.code == "not_allowed_now"
    world.clock.now = _at(19, 59)
    assert isinstance(await world.service.next_round(lesson_id), dict)  # premise: still open a second short of the idle minutes

    world.clock.now = _at(21)
    assert await world.service.snapshot() is None

    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(20))  # twenty minutes after the start, not after the last control


@pytest.mark.parametrize("call", ["snapshot", "start", "end", "next_round", "skip_retention"])
async def test_every_public_call_closes_a_lesson_that_ran_out_first(world: World, call: str) -> None:
    first = (await _start(world))["lesson_id"]
    world.clock.now = _at(25)
    arguments = {"start": ((), {**START_ARGS, "agent_id": OTHER_AGENT}), "snapshot": ((), {})}.get(call, ((first,), {}))

    answer = await getattr(world.service, call)(*arguments[0], **arguments[1])

    record = _read_lesson(world, first)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))  # not "captain", and not now
    states = [(event["lesson_id"], event["status"], event["ended_by"]) for event in (data for _, data in world.events.sent)]
    if call == "start":
        assert isinstance(answer, dict) and answer["agent_id"] == OTHER_AGENT  # the slot was free by the time the start looked
        assert states == [(first, "open", None), (first, "closed", "expired"), (answer["lesson_id"], "open", None)]  # expiry first
    elif call == "snapshot":
        assert answer is None and states == [(first, "open", None), (first, "closed", "expired")]
    else:
        assert answer == LessonRefusal("lesson_not_found", "No open lesson has that id.")
        assert states == [(first, "open", None), (first, "closed", "expired")]


async def test_a_muted_lesson_still_runs_out_and_the_record_and_the_event_both_say_the_mute_was_seen(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(AGENT)  # D20: a mute pauses the lesson and never ends it; the clock still does
    world.clock.now = _at(21)

    assert await world.service.snapshot() is None

    record = _read_lesson(world, lesson_id)
    assert (record["ended_by"], record["ended_at"]) == ("expired", _iso(_at(20)))  # the deadline, not the check
    assert record["pauses"] == [{"seen_at": _iso(_at(21)), "beat": "phrase", "seen_by": "status"}]  # seen by the check
    assert world.events.sent[-1][1]["paused"] == PAUSED  # the mute as read when the event was built


async def test_a_lesson_that_ran_out_during_its_retention_check_closes_no_round(world: World) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]
    world.clock.now = _at(21)

    assert await world.service.snapshot() is None

    record = _read_lesson(world, lesson_id)
    assert (record["ended_by"], record["rounds"], record["retention"]["status"]) == ("expired", [], "pending")


async def test_a_lesson_that_ran_out_stays_open_until_its_closing_can_be_written(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    first = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(25)
    real_write = world.store.write_lesson

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)

    still = await world.service.snapshot()  # a status read answers what the service holds, which is what the disk holds
    blocked = await world.service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})
    stuck = await world.service.next_round(first)

    assert still is not None and still["lesson_id"] == first and still["status"] == "open"
    assert blocked == stuck == LessonRefusal("lesson_not_saved", NOT_THERE)  # nothing can be said about a lesson that cannot be closed
    assert _read_lesson(world, first)["status"] == "open" and len(world.events.sent) == 1
    monkeypatch.setattr(world.store, "write_lesson", real_write)

    assert await world.service.snapshot() is None  # the next call closes it, as of the moment it ran out
    assert (_read_lesson(world, first)["ended_by"], _read_lesson(world, first)["ended_at"]) == ("expired", _iso(_at(20)))


async def test_a_failed_lesson_json_write_leaves_no_open_lesson_from_start_and_no_entry(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    real_write = world.store.write_lesson

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        refusal = await world.service.start(**START_ARGS)

    assert refusal == LessonRefusal("lesson_not_saved", NOT_THERE)
    assert (await world.service.snapshot(), world.records.published, world.events.sent, _disk(world)) == (None, [], [], {})
    assert any("could not be written" in record.getMessage() for record in caplog.records)
    monkeypatch.setattr(world.store, "write_lesson", real_write)
    assert isinstance(await _start(world), dict)  # nothing was left behind: the same start opens a lesson


@pytest.mark.parametrize("control", ["next_round", "skip_retention", "end"])
async def test_a_failed_lesson_json_write_leaves_a_control_unmade(world: World, monkeypatch: pytest.MonkeyPatch, control: str) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    lesson_id = (await _start(world))["lesson_id"]
    before = (await world.service.snapshot(), _tree(world.root), len(world.records.published), len(world.events.sent))
    real_write = world.store.write_lesson

    async def refuse(lesson_id: str, data: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)

    refusal = await getattr(world.service, control)(lesson_id)

    assert refusal == LessonRefusal("lesson_not_saved", NOT_THERE)
    assert (await world.service.snapshot(), _tree(world.root), len(world.records.published), len(world.events.sent)) == before
    monkeypatch.setattr(world.store, "write_lesson", real_write)
    assert isinstance(await getattr(world.service, control)(lesson_id), dict)  # the same call works once the disk does


async def test_a_failed_publication_is_logged_and_the_change_stands(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.records.fail = OSError("the records store is down")

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        started = await _start(world)

    assert _read_lesson(world, started["lesson_id"])["status"] == "open"  # lesson.json is the authority and was written
    assert (world.records.published, len(world.events.sent)) == ([], 1)  # the event follows the write, not the entry
    assert any("could not be published" in record.getMessage() for record in caplog.records)
    world.records.fail = None
    await world.service.end(started["lesson_id"])
    assert parse_lesson(world.records.published[-1]["content"])["status"] == "closed"  # the next write publishes the state it has


async def test_each_change_is_on_disk_when_it_is_announced(world: World) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    seen: list[tuple[dict[str, Any], dict[str, Any]]] = []
    world.events.on_emit = lambda event, data: seen.append((data, copy.deepcopy(_disk(world)[data["lesson_id"]])))

    first = (await _start(world))["lesson_id"]
    await world.service.skip_retention(first)
    world.clock.now = _at(1)
    await world.service.next_round(first)
    await world.service.end(first)
    second = (await _start(world, agent_id=OTHER_AGENT))["lesson_id"]
    world.clock.now = _at(30)
    await world.service.snapshot()  # the second lesson ran out

    assert [(payload["lesson_id"], payload["status"], payload["state"], payload["round"], payload["ended_by"]) for payload, _ in seen] == [
        (first, "open", "retention_check", 0, None),
        (first, "open", "awaiting_phrase", 1, None),
        (first, "open", "awaiting_phrase", 2, None),
        (first, "closed", "closed", 2, "captain"),
        (second, "open", "awaiting_phrase", 1, None),  # the other agent has no earlier lesson on the phrase to check retention against
        (second, "closed", "closed", 1, "expired"),
    ]
    for payload, on_disk in seen:
        assert payload == lesson_changed_payload(on_disk)  # the event says what lesson.json held at that moment


async def test_the_snapshot_passes_the_hxi_field_rules_in_every_state(world: World) -> None:
    status_lesson = _hxi_fixture("lessons-status-open")["lesson"]
    assert _hxi_problems(status_lesson) == []  # premise: the port accepts the HXI's own snapshot
    assert _hxi_problems({key: value for key, value in status_lesson.items() if key != "phrase_label"}) == ["phrase_label"]
    assert _hxi_problems({**status_lesson, "round": True, "paused": 1, "last_measured": {"round": 1}}) == ["round", "paused", "last_measured"]
    assert _hxi_problems({key: value for key, value in status_lesson.items() if key != "paused"}) == ["paused"]  # absent is not null

    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    started = await _start(world)
    lesson_id = started["lesson_id"]
    states = {"retention_check": started}
    states["awaiting_phrase"] = await world.service.skip_retention(lesson_id)
    states["next_round"] = await world.service.next_round(lesson_id)
    world.hearing.muted_agents.add(AGENT)
    states["paused"] = await world.service.snapshot()
    states["ended"] = await world.service.end(lesson_id)
    second = (await _start(world, agent_id=OTHER_AGENT, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.clear()
    world.clock.now = _at(30)
    assert await world.service.snapshot() is None  # the second lesson ran out: its event is checked below

    for name, snapshot in states.items():
        assert _hxi_problems(snapshot) == [], name
    assert _hxi_start_check_problem(started["start_check"]) is False
    assert [states[name]["paused"] for name in states] == [None, None, None, PAUSED, PAUSED] and PAUSED in {"hearing_muted"}
    assert "'hearing_muted'" in (SRC.parents[1] / "ui" / "src" / "components" / "profile" / "ProfileLessonsTab.tsx").read_text(encoding="utf-8")
    assert (states["retention_check"]["round"], states["awaiting_phrase"]["round"], states["next_round"]["round"]) == (0, 1, 2)
    assert (states["ended"]["status"], states["ended"]["state"], states["ended"]["ended_by"]) == ("closed", "closed", "captain")
    assert set(states["awaiting_phrase"]) == set(status_lesson)  # the keys of the HXI's fixture, no more and no fewer
    assert set(started) == set(_hxi_fixture("lessons-start-200")) == set(_hxi_fixture("lessons-start-200-amber"))
    payloads = [data for _, data in world.events.sent]
    assert len(payloads) == 6 and payloads[-1]["lesson_id"] == second and payloads[-1]["ended_by"] == "expired"  # a pause is no event
    for payload in payloads:
        assert _hxi_problems(payload, snapshot=False) == []
        assert set(payload) == set(_hxi_fixture("event-lesson-changed"))


async def test_a_lesson_round_trips_through_the_real_writer_and_records_store(world: World, tmp_path: Path) -> None:
    from probos.config import RecordsConfig
    from probos.creative.output_writer import CreativeOutputWriter
    from probos.knowledge.records_store import RecordsStore

    records = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    writer = CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=records)
    service = LessonService(**{**world.parts, "writer": writer})
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")  # a previous lesson, so this one opens with its retention check

    async def agrees(lesson_id: str) -> dict[str, Any]:
        """The entry the real store holds, read back, is the record ``lesson.json`` holds: rendered, and parsed."""
        entry = await records.read_entry(f"creative/Ezri/music-{lesson_id}.md", "captain")
        record = _read_lesson(world, lesson_id)
        assert entry is not None, "the entry was not published"
        assert entry["content"].rstrip("\n") == render_lesson(record, tz=UTC_MINUS_7).rstrip("\n")  # the store trims the last newline
        assert parse_lesson(entry["content"]) == record
        return record

    started = await service.start(**START_ARGS)
    assert isinstance(started, dict)
    lesson_id = started["lesson_id"]
    assert (await agrees(lesson_id))["state"] == "retention_check"
    world.hearing.muted_agents.add(AGENT)
    await service.snapshot()
    assert (await agrees(lesson_id))["pauses"] == [{"seen_at": NOW_ISO, "beat": "retention", "seen_by": "status"}]
    world.clock.now = _at(1)
    await service.skip_retention(lesson_id)
    assert (await agrees(lesson_id))["retention"]["status"] == "skipped"
    world.clock.now = _at(2)
    await service.next_round(lesson_id)
    assert [item["round"] for item in (await agrees(lesson_id))["rounds"]] == [1, 2]
    world.clock.now = _at(3)
    await service.end(lesson_id)
    ended = await agrees(lesson_id)
    assert (ended["status"], ended["ended_by"], ended["ended_at"]) == ("closed", "captain", _iso(_at(3)))

    path = f"creative/Ezri/music-{lesson_id}.md"
    assert [item["path"] for item in await records.list_entries("creative")].count(path) == 1  # one entry, rewritten in place
    frontmatter = (await records.read_entry(path, "captain"))["frontmatter"]
    assert (frontmatter["author"], frontmatter["classification"], frontmatter["tags"]) == (
        "Ezri", "ship", ["creative", "music", "violin_by_ear"]
    )


async def test_lesson_changed_payloads_reach_the_durable_log_whole(world: World, tmp_path: Path) -> None:
    await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")
    log = EventLog(tmp_path / "events.db")
    await log.start()
    emitted: list[dict[str, Any]] = []
    try:
        router = DurableEventRouter(log)
        router.bind_loop(asyncio.get_running_loop())

        def emit(event: EventType, data: dict[str, Any]) -> None:
            emitted.append(copy.deepcopy(data))
            router.offer({"type": event.value, "data": data, "timestamp": NOW})

        service = LessonService(**{**world.parts, "emit": emit})
        first = (await service.start(**START_ARGS))["lesson_id"]  # opens with its retention check
        await service.skip_retention(first)
        world.clock.now = _at(1)
        await service.next_round(first)
        await service.end(first)
        second = (await service.start(**{**START_ARGS, "agent_id": OTHER_AGENT, "phrase_label": "Another phrase"}))["lesson_id"]
        world.clock.now = _at(30)
        assert await service.snapshot() is None  # the second lesson ran out
        stats = await router.drain(wait_budget_s=5.0)
        rows = await log.query_structured(category=ROUTED_CATEGORY, event="lesson_changed", limit=20)
    finally:
        await log.stop()

    assert [(item["lesson_id"], item["status"], item["ended_by"]) for item in emitted] == [
        (first, "open", None), (first, "open", None), (first, "open", None), (first, "closed", "captain"),
        (second, "open", None), (second, "closed", "expired"),
    ]  # premise: start, skip, next round, end, start and an expiry were each announced
    assert stats.written == 6 and len(rows) == 6
    stored = [row["data"]["payload"] for row in sorted(rows, key=lambda item: item["id"])]
    assert stored == emitted  # every key and every value, as announced
    assert "_truncated" not in json.dumps([row["data"] for row in rows])


# -- a cancellation in the write path (the review's lesson: cancel at every await, then compare memory with disk) -----------------


async def _arranged(world: World, op: str) -> Callable[[], Any]:
    """The state before ``op``, and the call that makes the change."""
    if op == "start":
        return lambda: world.service.start(**START_ARGS)
    if op == "skip_retention":
        await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")  # the lesson opens with its retention check
    lesson_id = (await _start(world, retention_check=op == "skip_retention"))["lesson_id"]
    if op == "skip_retention":
        return lambda: world.service.skip_retention(lesson_id)
    world.clock.now = _at(1)
    if op == "next_round":
        return lambda: world.service.next_round(lesson_id)
    if op == "end":
        return lambda: world.service.end(lesson_id)
    if op == "expiry":
        world.clock.now = _at(25)
    else:
        world.hearing.muted_agents.add(AGENT)  # the pause is the change: a status read sees the mute for the first time
    return world.service.snapshot


def _gate(world: World, monkeypatch: pytest.MonkeyPatch, where: str) -> tuple[asyncio.Event, asyncio.Event]:
    """Park the write path of the next change at ``where``. ``reached`` is set when it gets there; ``release`` lets it go on. At
    ``failing_lesson_json_write`` the write then fails instead of landing; at ``after_the_lesson_json_landed`` the file has landed
    and the store's call has not yet returned (where a cancelled store call finishes before it raises)."""
    reached, release = asyncio.Event(), asyncio.Event()
    real_write, real_publish = world.store.write_lesson, world.records.publish

    async def write_lesson(lesson_id: str, data: dict[str, Any]) -> None:
        if where == "after_the_lesson_json_landed":
            await real_write(lesson_id, data)
        reached.set()
        await release.wait()
        if where == "failing_lesson_json_write":
            raise OSError("the disk went away")
        if where != "after_the_lesson_json_landed":
            await real_write(lesson_id, data)

    async def publish(*args: Any, **kwargs: Any) -> str:
        reached.set()
        await release.wait()
        return await real_publish(*args, **kwargs)

    if where == "in_the_publication":
        monkeypatch.setattr(world.records, "publish", publish)
    else:
        monkeypatch.setattr(world.store, "write_lesson", write_lesson)
    return reached, release


@pytest.mark.parametrize("op", ["start", "skip_retention", "next_round", "end", "expiry", "pause"])
@pytest.mark.parametrize(
    "where", ["before_the_lesson_json_write", "failing_lesson_json_write", "after_the_lesson_json_landed", "in_the_publication"]
)
async def test_a_call_cancelled_in_the_write_path_never_splits_memory_from_disk(
    world: World, monkeypatch: pytest.MonkeyPatch, op: str, where: str
) -> None:
    call = await _arranged(world, op)
    disk_before, announced = copy.deepcopy(_disk(world)), len(world.events.sent)
    reached, release = _gate(world, monkeypatch, where)
    task = asyncio.create_task(call())
    await asyncio.wait_for(reached.wait(), 5)  # the change is parked in the write path
    task.cancel()
    await asyncio.sleep(0.01)
    assert not task.done()  # it is finishing: the cancellation is raised once the change is whole
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()
    monkeypatch.undo()

    landed = where != "failing_lesson_json_write"
    after = _disk(world)
    assert (after != disk_before) is landed  # the write the cancelled caller was waiting for happened, or failed whole
    new_events = [data for _, data in world.events.sent[announced:]]
    assert len(new_events) == (1 if landed and op != "pause" else 0)  # an event only for a state that was written; a pause has none
    for data in new_events:
        assert data == lesson_changed_payload(after[data["lesson_id"]])  # what was announced is what was written
    live = world.service._beats.live  # the lesson as memory holds it, read without a call that could change it
    open_on_disk = [record for record in after.values() if record["status"] == "open"]
    if open_on_disk:  # an open lesson on disk is the one the service holds, with the very record lesson.json holds, and the reverse
        (record,) = open_on_disk
        assert live is not None and live.record == record
    else:
        assert live is None

    assert (await asyncio.wait_for(world.service.end("lesson-20261201T030000Z-00000000"), 5)).code == "lesson_not_found"  # the lock is free
    memory = await world.service.snapshot()
    if op == "pause":
        assert len(_disk(world)[open_on_disk[0]["lesson_id"]]["pauses"]) == 1  # recorded once, whichever way the cancelled call ended
    if memory is not None:
        assert isinstance(await world.service.end(memory["lesson_id"]), dict)  # and the lesson can be ended normally
    world.hearing.muted_agents.clear()
    assert isinstance(await _start(world), dict)  # a new lesson can be started


async def test_a_call_cancelled_while_it_waits_for_the_lock_changes_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    reached, release = _gate(world, monkeypatch, "before_the_lesson_json_write")
    holder = asyncio.create_task(world.service.next_round(lesson_id))
    await asyncio.wait_for(reached.wait(), 5)  # a change is being written, with the lock held
    waiter = asyncio.create_task(world.service.end(lesson_id))
    await asyncio.sleep(0.05)
    assert not waiter.done()  # premise: it is waiting for the lock

    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter
    release.set()
    assert (await holder)["round"] == 2

    monkeypatch.undo()
    record = _read_lesson(world, lesson_id)
    assert (record["status"], [item["round"] for item in record["rounds"]]) == ("open", [1, 2])  # the end never ran
    assert [data["round"] for _, data in world.events.sent] == [1, 2]
    assert isinstance(await asyncio.wait_for(world.service.end(lesson_id), 5), dict)  # the lock was not lost with the waiter


@pytest.mark.parametrize("stage", ["the_conversation_check", "the_history_check"])
async def test_a_start_cancelled_before_it_writes_anything_changes_nothing(world: World, monkeypatch: pytest.MonkeyPatch, stage: str) -> None:
    reached = asyncio.Event()
    if stage == "the_conversation_check":
        world.threads.gate = asyncio.Event()
    else:
        real_read, release = world.store.read_lessons, asyncio.Event()

        async def read_lessons(**kwargs: Any) -> Any:
            reached.set()
            await release.wait()
            return await real_read(**kwargs)

        monkeypatch.setattr(world.store, "read_lessons", read_lessons)
    task = asyncio.create_task(world.service.start(**START_ARGS))
    for _ in range(500):
        if reached.is_set() or world.threads.asked:
            break
        await asyncio.sleep(0.01)
    assert reached.is_set() or world.threads.asked  # premise: it is parked at the stage

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert (_tree(world.root), world.records.published, world.events.sent, await world.service.snapshot()) == ({}, [], [], None)
    monkeypatch.undo()
    world.threads.gate = None
    assert isinstance(await _start(world), dict)  # nothing was held back: the same start opens a lesson


async def _the_write_task() -> asyncio.Task[Any]:
    for _ in range(200):
        found = [task for task in asyncio.all_tasks() if not task.done() and getattr(task.get_coro(), "__qualname__", "") == "_LessonBeats._commit"]
        if found:
            assert len(found) == 1
            return found[0]
        await asyncio.sleep(0)
    raise AssertionError("the write task never started")


@pytest.mark.parametrize("who", ["the_task_and_its_caller", "the_task_alone"])
@pytest.mark.parametrize("where", ["before_the_lesson_json_write", "after_the_lesson_json_landed", "in_the_publication"])
@pytest.mark.parametrize("op", ["start", "end"])
async def test_a_write_task_that_is_itself_cancelled_is_logged_and_memory_follows_what_lesson_json_holds(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, op: str, where: str, who: str
) -> None:
    # The store finishes the write it was in before it raises, so a write task cancelled in it can leave the file written
    # without saying so: memory must follow the file, never leave an open lesson on disk that the service does not know.
    call = await _arranged(world, op)
    disk_before, announced = copy.deepcopy(_disk(world)), len(world.events.sent)
    reached, release = _gate(world, monkeypatch, where)
    task = asyncio.create_task(call())
    await asyncio.wait_for(reached.wait(), 5)
    unit = await _the_write_task()
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        if who == "the_task_and_its_caller":
            task.cancel()
        unit.cancel()  # in the same step, as a loop shutdown cancels both
        release.set()
        await asyncio.wait({task}, timeout=5)
    monkeypatch.undo()

    assert task.done() and task.cancelled()  # the caller raises the cancellation although nobody cancelled it, as A73 says
    assert len([record for record in caplog.records if "was cancelled before it finished" in record.getMessage()]) == 1
    assert world.events.sent[announced:] == []  # nothing was announced: the write task did not reach its event
    after = _disk(world)
    assert (after != disk_before) is (where != "before_the_lesson_json_write")  # the file landed or it did not
    live = world.service._beats.live
    open_on_disk = [record for record in after.values() if record["status"] == "open"]
    if open_on_disk:
        (record,) = open_on_disk
        assert live is not None and live.record == record  # the lesson on disk is the one in memory
    else:
        assert live is None
    assert (await asyncio.wait_for(world.service.end("lesson-20261201T030000Z-00000000"), 5)).code == "lesson_not_found"  # the lock is free
    if live is not None:
        assert isinstance(await world.service.end(live.lesson_id), dict)
    assert isinstance(await _start(world), dict)


async def test_a_write_task_cancelled_when_lesson_json_cannot_be_read_back_leaves_memory_as_it_was_and_says_so(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # The one case a cancellation can still part memory from disk: the file landed, and nothing can say so. It is logged, and a
    # lesson left open on disk is closed as a restart by the next boot's reconcile (D18).
    reached, release = _gate(world, monkeypatch, "after_the_lesson_json_landed")
    task = asyncio.create_task(world.service.start(**START_ARGS))
    await asyncio.wait_for(reached.wait(), 5)
    unit = await _the_write_task()

    async def refuse(**kwargs: Any) -> Any:
        raise OSError("the volume went away")

    monkeypatch.setattr(world.store, "read_lessons", refuse)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        unit.cancel()
        release.set()
        await asyncio.wait({task}, timeout=5)
    monkeypatch.undo()

    assert task.cancelled() and world.service._beats.live is None  # memory is as it was
    assert [record["status"] for record in _disk(world).values()] == ["open"]  # the file did land
    assert any("could not be read back" in record.getMessage() for record in caplog.records)
    assert (await asyncio.wait_for(world.service.end("lesson-20261201T030000Z-00000000"), 5)).code == "lesson_not_found"  # the lock is free
    assert (await LessonService(**world.parts).reconcile()).restarted == tuple(_disk(world))  # and the next boot settles it


@pytest.mark.parametrize("cancelled", [False, True])
async def test_a_write_task_that_fails_after_lesson_json_landed_is_raised_or_logged(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, cancelled: bool
) -> None:
    def boom(record: Any, *, paused: Any = None) -> None:
        raise RuntimeError("the payload could not be built")

    real_payload = lesson_module.lesson_changed_payload
    if cancelled:
        reached, release = _gate(world, monkeypatch, "in_the_publication")
    monkeypatch.setattr(lesson_module, "lesson_changed_payload", boom)
    task = asyncio.create_task(world.service.start(**START_ARGS))
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        if cancelled:
            await asyncio.wait_for(reached.wait(), 5)
            task.cancel()
            release.set()
        await asyncio.wait({task}, timeout=5)
    monkeypatch.setattr(lesson_module, "lesson_changed_payload", real_payload)

    assert task.done()
    if cancelled:
        assert task.cancelled()  # the cancellation takes precedence, and the failure is logged
        assert any("failed after its caller was cancelled" in record.getMessage() for record in caplog.records)
    else:
        assert isinstance(task.exception(), RuntimeError)  # the failure of the work is the caller's
    (record,) = [item for item in _disk(world).values() if item["status"] == "open"]
    memory = await asyncio.wait_for(world.service.snapshot(), 5)  # lesson.json had landed, and so had the memory: they agree
    assert memory is not None and memory["lesson_id"] == record["lesson_id"]
    assert isinstance(await asyncio.wait_for(world.service.end(memory["lesson_id"]), 5), dict)  # and the lock is free


# -- the live lesson is never closed as a restart (A64 rule 4) -----------------------------------------------------------------------


async def test_reconcile_skips_the_live_lesson_and_closes_another_open_record(world: World) -> None:
    other = await _lesson(world, LESSON_C, status="open", shape="open")
    started = await _start(world, phrase_label="Another phrase")
    live_id = started["lesson_id"]
    live_bytes = (world.root / live_id / "lesson.json").read_bytes()
    announced = len(world.events.sent)
    assert other.state["status"] == "open"  # premise: two lessons are open on disk

    found = await world.service.reconcile()

    assert (found.restarted, found.failed) == ((LESSON_C,), ())
    assert (world.root / live_id / "lesson.json").read_bytes() == live_bytes  # the live lesson was not rewritten
    assert (_read_lesson(world, LESSON_C)["status"], _read_lesson(world, LESSON_C)["ended_by"]) == ("closed", "restart")
    assert [data["lesson_id"] for _, data in world.events.sent[announced:]] == [LESSON_C]  # and no restart was announced for it
    assert (await world.service.snapshot())["lesson_id"] == live_id
    fresh = await LessonService(**world.parts).reconcile()  # premise: a service that is not holding it open does close it
    assert fresh.restarted == (live_id,)


async def test_reconcile_asks_which_lesson_is_live_under_the_shared_lock(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _lesson(world, LESSON_C, status="open", shape="open")
    asked: list[bool] = []

    def live_lesson_id() -> str | None:
        asked.append(world.service._lock.locked())
        return None

    monkeypatch.setattr(world.service._history, "_live_lesson_id", live_lesson_id)

    assert (await world.service.reconcile()).restarted == (LESSON_C,)

    assert asked == [True]  # asked once, for the one open lesson, with the lock held


# -- what the service may do to the hearing control and the floor ------------------------------------------------------------------


def test_the_service_reads_the_mute_and_the_speech_signal_and_changes_neither() -> None:
    tree = ast.parse((SRC / "skills" / "violin" / "lesson.py").read_text(encoding="utf-8"))

    def used_of(root: ast.AST, name: str) -> set[str]:
        """The attributes read from ``self.<name>``."""
        return {
            node.attr
            for node in ast.walk(root)
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) and node.value.attr == name
            and isinstance(node.value.value, ast.Name) and node.value.value.id == "self"
        }

    sample = ast.parse("self._hearing.muted(a)\nself._hearing.set_muted(a, True)\nself._floor.signal_seen\n")
    assert used_of(sample, "_hearing") == {"muted", "set_muted"} and used_of(sample, "_floor") == {"signal_seen"}  # premise: the scan sees both
    assert used_of(tree, "_hearing") == {"muted"}  # never set_muted, begin_listen or any other
    assert used_of(tree, "_floor") == {"signal_seen"}  # never hold, tts_started or tts_ended
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.Attribute) and node.attr == "set_muted"]


async def test_the_real_conversation_check_decides_where_a_lesson_may_start(world: World, tmp_path: Path) -> None:
    from probos.threads import ChatThreadStore
    from probos.tools.conversation_scope import in_conversation_thread

    store = ChatThreadStore(tmp_path / "threads.db")
    runtime = SimpleNamespace(chat_thread_store=store)
    hers = store.create_thread(title="Ezri", participants=[AGENT, "captain"]).id
    another = store.create_thread(title="Someone else", participants=[OTHER_AGENT, "captain"]).id

    async def threads(agent_id: str, thread_id: str) -> bool:  # what the wiring will hand the service
        return await in_conversation_thread(runtime, agent_id, thread_id)

    service = LessonService(**{**world.parts, "threads": threads})

    for elsewhere in (another, "no-such-thread", ""):
        refused = await service.start(**{**START_ARGS, "thread_id": elsewhere})
        assert isinstance(refused, LessonRefusal) and refused.code == "thread_not_with_agent", elsewhere
    assert (_tree(world.root), world.records.published) == ({}, [])
    started = await service.start(**{**START_ARGS, "thread_id": hers})

    assert isinstance(started, dict) and started["thread_id"] == hers
    assert _read_lesson(world, started["lesson_id"])["thread_id"] == hers


async def test_the_real_hearing_control_and_floor_drive_the_pause_and_the_signal(world: World) -> None:
    from probos.audio.floor import AudioFloor
    from probos.audio.hearing.control import HearingControl

    perception = SimpleNamespace(hearing_muted=False, hearing_mute_changed_at=0.0)
    crew = {AGENT: SimpleNamespace(perception=perception)}  # the other agent has no crew profile
    control = HearingControl(lambda event, data: None, profiles=SimpleNamespace(get=crew.get, update=lambda profile: None))
    floor = AudioFloor()
    service = LessonService(**{**world.parts, "hearing": control, "floor": floor})

    no_profile = await service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})  # no profile reads as muted (S1 5a-7)
    assert isinstance(no_profile, LessonRefusal) and no_profile.code == "hearing_muted"
    first = await service.start(**START_ARGS)
    assert isinstance(first, dict) and _read_lesson(world, first["lesson_id"])["tts_signal"] == "none_seen"
    perception.hearing_muted = True  # the Captain mutes hearing in the HXI
    assert (await service.snapshot())["paused"] == PAUSED
    assert _read_lesson(world, first["lesson_id"])["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "status"}]
    perception.hearing_muted = False
    assert (await service.snapshot())["paused"] is None
    assert (await service.end(first["lesson_id"]))["status"] == "closed" and perception.hearing_muted is False  # and the service never touched it

    floor.tts_started(utterance_id="utterance-1", agent_id=AGENT, expected_s=1.0)  # the HXI posted a speech start
    second = await service.start(**START_ARGS)
    assert isinstance(second, dict) and _read_lesson(world, second["lesson_id"])["tts_signal"] == "seen"


async def test_a_failed_event_is_logged_and_never_undoes_a_change(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.events.fail = RuntimeError("the bus is down")

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        started = await _start(world)

    assert _read_lesson(world, started["lesson_id"])["status"] == "open" and world.events.sent == []  # written, and nobody told
    assert any("lesson_changed event could not be emitted" in record.getMessage() for record in caplog.records)
    assert (await world.service.snapshot())["lesson_id"] == started["lesson_id"]  # the lesson is open all the same
    world.events.fail = None
    assert isinstance(await world.service.end(started["lesson_id"]), dict)  # and the lock and the service are as they were


async def test_a_start_names_the_agent_by_its_type_when_it_has_no_callsign(world: World) -> None:
    class _NoCallsigns:
        def get_callsign(self, agent_type: str) -> str:
            return ""

    service = LessonService(**{**world.parts, "callsigns": _NoCallsigns()})
    world.hearing.muted_agents.add(AGENT)
    refusal = await service.start(**START_ARGS)
    assert isinstance(refusal, LessonRefusal) and refusal.message.startswith("Hearing is muted for counselor. Unmute it")
    world.hearing.muted_agents.clear()

    answer = await service.start(**START_ARGS)

    assert isinstance(answer, dict)
    record = _read_lesson(world, answer["lesson_id"])
    assert (record["callsign"], record["framing"]) == ("counselor", "counselor, playing a synthesizer voice")
    assert world.records.published[0]["path"] == f"creative/counselor/music-{answer['lesson_id']}.md"


def test_a_rewrite_recomputes_the_summary_and_leaves_a_closed_round_alone() -> None:
    record = {
        "rounds": [
            {"round": 1, "started_at": "t1", "ended_at": "t2", "completed": True, "closed_by": "retry", "events": []},
            {"round": 2, "started_at": "t2", "ended_at": None, "completed": None, "closed_by": None, "events": []},
        ],
        "pauses": [], "retention": None, "state": "awaiting_phrase", "status": "open", "ended_by": None, "ended_at": None,
        "summary": {"rounds_completed": 0, "first_attempt": {"note_errors": 1}, "best_retry": None},
    }
    machine = LessonMachine(LESSON_C, retention=False)
    machine.apply("captain_next_round")  # the machine begins at round 1: this is round 2
    transition = machine.apply("captain_end")
    before = copy.deepcopy(record)
    started = lesson_module._Open(LESSON_C, machine, record, 0.0, 0.0)

    after = lesson_module._after(started, transition, "t3", muted=False, seen_at="t3")

    assert after["rounds"][0] == record["rounds"][0]  # a round the retry closed is left as it was
    assert after["rounds"][1] == {"round": 2, "started_at": "t2", "ended_at": "t3", "completed": False, "closed_by": "lesson_end", "events": []}
    assert after["summary"] == {"rounds_completed": 1, "first_attempt": {"note_errors": 1}, "best_retry": None}  # recounted; the rest is kept
    assert (after["status"], after["state"], after["ended_by"], after["ended_at"]) == ("closed", "closed", "captain", "t3")
    assert record == before  # the record it was given is not changed


async def test_the_lock_is_not_held_while_a_start_waits_on_the_conversation_check(world: World) -> None:
    world.threads.gate = asyncio.Event()
    task = asyncio.create_task(world.service.start(**START_ARGS))
    for _ in range(500):
        if world.threads.asked:
            break
        await asyncio.sleep(0.01)
    assert world.threads.asked  # premise: the start is waiting on the conversation check

    assert await asyncio.wait_for(world.service.end(LESSON_C), 2) == LessonRefusal("lesson_not_found", "No open lesson has that id.")

    world.threads.gate.set()
    assert isinstance(await task, dict)


# -- repair round 1 of the whole L4b2a review: the mute under the lock, A60, expiry in every call, the key and the stasis ------------


def _with_the_real_hearing_control(world: World) -> tuple[LessonService, SimpleNamespace]:
    """A service that reads the real ``HearingControl``, and the Ezri profile's perception the Captain's mute is set on."""
    service, perceptions = _with_the_real_hearing_control_for_the_crew(world)
    return service, perceptions[AGENT]


def _with_the_real_hearing_control_for_the_crew(world: World, **parts: Any) -> tuple[LessonService, dict[str, SimpleNamespace]]:
    """The same service (with ``parts`` replacing what it was built from), and the perception of each crew member the real
    control knows (an agent it does not know reads muted)."""
    from probos.audio.hearing.control import HearingControl

    perceptions = {agent: SimpleNamespace(hearing_muted=False, hearing_mute_changed_at=0.0) for agent in (AGENT, OTHER_AGENT)}
    crew = {agent: SimpleNamespace(perception=perception) for agent, perception in perceptions.items()}
    control = HearingControl(lambda event, data: None, profiles=SimpleNamespace(get=crew.get, update=lambda profile: None))
    return LessonService(**{**world.parts, "hearing": control, **parts}), perceptions


async def test_a_muted_start_refuses_before_any_expiry_and_leaves_the_overdue_lesson_as_it_was(world: World) -> None:
    first = (await _start(world))["lesson_id"]
    world.clock.now = _at(25)  # the lesson ran out at minute 20 and nothing has closed it yet
    world.hearing.muted_agents.add(OTHER_AGENT)
    on_disk, published, announced = (world.root / first / "lesson.json").read_bytes(), len(world.records.published), len(world.events.sent)

    refusal = await world.service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})

    assert refusal == LessonRefusal("hearing_muted", MUTED_SENTENCE)
    assert (world.root / first / "lesson.json").read_bytes() == on_disk  # not closed, not rewritten
    assert (len(world.records.published), len(world.events.sent)) == (published, announced)  # nothing published, nothing emitted
    assert world.service._beats.live is not None and world.service._beats.live.lesson_id == first  # and still the open lesson
    world.hearing.muted_agents.clear()
    assert isinstance(await world.service.start(**{**START_ARGS, "agent_id": OTHER_AGENT}), dict)  # premise: unmuted, the expiry runs and it opens
    assert _read_lesson(world, first)["ended_by"] == "expired"


async def test_a_mute_that_arrives_while_the_start_checks_the_conversation_still_refuses_and_writes_nothing(world: World) -> None:
    service, perception = _with_the_real_hearing_control(world)
    world.threads.gate = asyncio.Event()
    task = asyncio.create_task(service.start(**START_ARGS))
    for _ in range(500):
        if world.threads.asked:
            break
        await asyncio.sleep(0.01)
    assert world.threads.asked and perception.hearing_muted is False  # premise: past the mute check, waiting on the conversation
    perception.hearing_muted = True  # the Captain mutes hearing meanwhile
    world.threads.gate.set()

    refusal = await task

    assert refusal == LessonRefusal("hearing_muted", MUTED_SENTENCE)
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])
    assert await service.snapshot() is None
    perception.hearing_muted = False
    assert isinstance(await service.start(**START_ARGS), dict)  # premise: the same start opens once the mute is lifted


async def test_a_start_is_refused_in_the_order_mute_lesson_in_progress_label_conversation(world: World) -> None:
    await _start(world)
    world.threads.asked.clear()
    wrong = {**START_ARGS, "agent_id": OTHER_AGENT, "phrase_label": "?!", "thread_id": "elsewhere"}
    world.hearing.muted_agents.add(OTHER_AGENT)

    assert await world.service.start(**wrong) == LessonRefusal("hearing_muted", MUTED_SENTENCE)  # first, whatever else is wrong
    world.hearing.muted_agents.clear()
    refusal = await world.service.start(**wrong)
    assert isinstance(refusal, LessonRefusal) and refusal.code == "lesson_in_progress"  # then the open lesson
    assert world.threads.asked == []
    await world.service.end((await world.service.snapshot())["lesson_id"])
    assert await world.service.start(**wrong) == LessonRefusal("bad_label", BAD_LABEL)  # then the label, before the conversation
    assert world.threads.asked == []
    refusal = await world.service.start(**{**wrong, "phrase_label": "Twinkle"})
    assert isinstance(refusal, LessonRefusal) and refusal.code == "thread_not_with_agent"  # and last the conversation
    assert world.threads.asked == [(OTHER_AGENT, "elsewhere")]


@pytest.mark.parametrize("call", ["list_lessons", "progress", "remove_recordings", "reconcile"])
async def test_every_public_call_but_the_boot_pass_closes_a_lesson_that_ran_out(world: World, call: str) -> None:
    first = (await _start(world))["lesson_id"]
    world.clock.now = _at(25)
    arguments = {
        "progress": {"agent_id": AGENT, "phrase_key": "twinkle-phrase-1"},
        "remove_recordings": {"recording_ids": ["rec-20261129T180000Z-ffffffff"]},
    }.get(call, {})

    await getattr(world.service, call)(**arguments)

    record = _read_lesson(world, first)
    if call == "reconcile":  # the boot pass runs before any lesson, and leaves the live one to the beats side
        assert record["status"] == "open" and world.service._beats.live is not None
        return
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))
    assert world.service._beats.live is None


async def test_a_mute_seen_first_by_a_status_read_is_the_one_the_call_answers_and_the_record_holds(world: World) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**START_ARGS))["lesson_id"]
    perception.hearing_muted = True
    world.records.on_publish = lambda entry: setattr(perception, "hearing_muted", False)  # unmuted while the pause is published

    during = await service.snapshot()

    assert during["paused"] == PAUSED  # the reading the pause was written from, not a second one made afterwards
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1
    world.records.on_publish = None
    world.clock.now = NOW + 60
    assert (await service.snapshot())["paused"] is None  # the unmute is seen by the next call
    perception.hearing_muted = True
    world.clock.now = NOW + 120
    assert (await service.snapshot())["paused"] == PAUSED
    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [NOW_ISO, _iso(NOW + 120)]  # a new mute, a new pause


async def test_a_control_refused_while_muted_still_records_the_pause_it_saw_without_an_event_or_activity(world: World) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    perception.hearing_muted = True
    world.clock.now = _at(5)
    published, announced = len(world.records.published), len(world.events.sent)

    refusal = await service.skip_retention(lesson_id)  # there is no retention check to skip

    assert isinstance(refusal, LessonRefusal) and refusal.code == "not_allowed_now"
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(_at(5)), "beat": "phrase", "seen_by": "status"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # written and published; no event
    perception.hearing_muted = False
    world.clock.now = _at(6)
    assert (await service.snapshot())["paused"] is None
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1
    world.clock.now = _at(21)
    assert await service.snapshot() is None  # the refusal was not a beat
    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(20))


async def test_a_mute_is_recorded_once_whichever_path_sees_it_first_and_read_once_a_call(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(AGENT)
    world.hearing.reads.clear()

    assert (await world.service.snapshot())["paused"] == PAUSED
    assert world.hearing.reads == [AGENT]  # one reading for the whole call
    published = len(world.records.published)
    world.hearing.reads.clear()
    refused = await world.service.skip_retention(lesson_id)  # still muted, and the pause is already recorded
    assert isinstance(refused, LessonRefusal) and world.hearing.reads == [AGENT]
    answer = await world.service.next_round(lesson_id)

    assert answer["paused"] == PAUSED
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1  # not a second pause for the one mute
    assert len(world.records.published) == published + 1  # the control's own change, and nothing for a pause


def test_the_longest_key_a_label_may_stand_for_fits_the_durable_log_field() -> None:
    from probos.substrate.event_log import _MAX_JSON_STRING_CHARS

    assert lesson_module.MAX_KEY <= _MAX_JSON_STRING_CHARS  # a longer string is cut by the durable projection


def _label_of_key_length(length: int) -> str:
    """A label of at most 60 characters whose key has exactly ``length`` characters, made of the characters that cost the most:
    U+FDFA stands for 18 Arabic letters, and a four-byte letter ends it."""
    label = "\uFDFA" * (length // 18) + "\U00010428" * (length % 18)
    assert len(label) <= lesson_module.MAX_LABEL and len(phrase_key_of(label)) == length  # premise
    return label


async def test_a_label_whose_key_is_too_long_is_refused_and_the_longest_one_reaches_the_durable_log_whole(
    world: World, tmp_path: Path
) -> None:
    assert len(phrase_key_of("\uFDFA" * 60)) == 1080  # premise: sixty label characters can stand for over a thousand
    for label in ("\uFDFA" * 60, _label_of_key_length(lesson_module.MAX_KEY + 1)):
        assert await world.service.start(**{**START_ARGS, "phrase_label": label}) == LessonRefusal("bad_label", BAD_LABEL)
    assert (_tree(world.root), world.records.published, world.events.sent) == ({}, [], [])
    longest = _label_of_key_length(lesson_module.MAX_KEY)
    log = EventLog(tmp_path / "events.db")
    await log.start()
    emitted: list[dict[str, Any]] = []
    try:
        router = DurableEventRouter(log)
        router.bind_loop(asyncio.get_running_loop())

        def emit(event: EventType, data: dict[str, Any]) -> None:
            emitted.append(copy.deepcopy(data))
            router.offer({"type": event.value, "data": data, "timestamp": NOW})

        service = LessonService(**{**world.parts, "emit": emit})
        started = await service.start(**{**START_ARGS, "phrase_label": longest})
        assert isinstance(started, dict)  # premise: the longest key is accepted
        await service.end(started["lesson_id"])
        await router.drain(wait_budget_s=5.0)
        rows = await log.query_structured(category=ROUTED_CATEGORY, event="lesson_changed", limit=20)
    finally:
        await log.stop()

    key = phrase_key_of(longest)
    stored = [row["data"]["payload"] for row in sorted(rows, key=lambda item: item["id"])]
    assert [item["phrase_key"] for item in emitted] == [key, key] and stored == emitted
    assert "_truncated" not in json.dumps([row["data"] for row in rows]) and "[TRUNCATED]" not in json.dumps(stored)


async def test_a_lesson_started_after_the_service_in_the_same_second_is_not_the_one_a_stasis_came_before(world: World) -> None:
    clock = _Clock(NOW + 0.25)
    service = LessonService(**{**world.parts, "stasis_s_at_boot": 3600.0, "clock": clock})
    clock.now = NOW + 0.30
    first = await service.start(**START_ARGS)  # lesson.json keeps whole seconds, so it started "at" NOW
    assert isinstance(first, dict) and first["start_check"]["stasis_before"] is False  # premise: nothing came before it
    await service.end(first["lesson_id"])
    clock.now = NOW + 5

    second = await service.start(**START_ARGS)

    assert isinstance(second, dict) and second["start_check"]["stasis_before"] is False  # it began after the service was built
    await service.end(second["lesson_id"])
    later_clock = _Clock(NOW + 10.25)
    later = LessonService(**{**world.parts, "stasis_s_at_boot": 3600.0, "clock": later_clock})
    later_clock.now = NOW + 20

    third = await later.start(**START_ARGS)

    assert isinstance(third, dict) and third["start_check"]["stasis_before"] is True  # the one before began in an earlier second


# -- repair round 2: the mute is acted on every path (I1 admission, I2 observation) ----------------------------------------------------

_RECORDING_ID = "rec-20261129T180000Z-ffffffff"
# path -> (call, what its answer must be while the mute is `muted`, lesson_changed events it emits, whether it observes the mute)
_PATHS: dict[str, tuple[Callable[[LessonService, str], Awaitable[Any]], Callable[[Any, bool], bool], int, bool]] = {
    "snapshot": (lambda s, i: s.snapshot(), lambda a, muted: a["paused"] == (PAUSED if muted else None), 0, True),
    "list_lessons": (lambda s, i: s.list_lessons(), lambda a, muted: "lessons" in a, 0, True),
    "progress": (
        lambda s, i: s.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1"), lambda a, muted: "rows" in a, 0, True
    ),
    "remove_recordings": (
        lambda s, i: s.remove_recordings([_RECORDING_ID]), lambda a, muted: isinstance(a, dict), 0, True
    ),
    "reconcile": (lambda s, i: s.reconcile(), lambda a, muted: True, 0, False),
    "start_for_another_agent": (
        lambda s, i: s.start(**{**START_ARGS, "agent_id": OTHER_AGENT}),
        lambda a, muted: isinstance(a, LessonRefusal) and a.code == "lesson_in_progress",
        0,
        True,
    ),
    "next_round": (lambda s, i: s.next_round(i), lambda a, muted: a["paused"] == (PAUSED if muted else None), 1, True),
    "next_round_wrong_id": (
        lambda s, i: s.next_round(LESSON_D), lambda a, muted: isinstance(a, LessonRefusal) and a.code == "lesson_not_found", 0, True
    ),
    "skip_retention_out_of_turn": (
        lambda s, i: s.skip_retention(i), lambda a, muted: isinstance(a, LessonRefusal) and a.code == "not_allowed_now", 0, True
    ),
    "skip_retention_wrong_id": (
        lambda s, i: s.skip_retention(LESSON_D), lambda a, muted: isinstance(a, LessonRefusal) and a.code == "lesson_not_found", 0, True
    ),
    "end_wrong_id": (
        lambda s, i: s.end(LESSON_D), lambda a, muted: isinstance(a, LessonRefusal) and a.code == "lesson_not_found", 0, True
    ),
    "end": (lambda s, i: s.end(i), lambda a, muted: a["paused"] == (PAUSED if muted else None), 1, True),
    # L4b2b1: her tool calls settle the mute of her lesson as the routes do (they name themselves in ``seen_by``); a beat begun
    # while the mute is off takes a ticket, and a mute seen after it is a new pause.
    "begin_beat": (
        lambda s, i: s.begin_beat(AGENT, THREAD, "listen"),
        lambda a, muted: (isinstance(a, LessonRefusal) and a.code == "hearing_muted") if muted else isinstance(a, BeatTicket),
        0,
        True,
    ),
    "observe_muted": (
        lambda s, i: s.observe_muted(AGENT, THREAD),
        lambda a, muted: a == LessonFeedback(PAUSE_SENTENCE if muted else NEXT_SENTENCES["awaiting_phrase"], recorded=False),
        0,
        True,
    ),
    # L4b2b1 repair: a call of another agent that finds the lesson open reads its mute under the lock too, and settles it
    # (A74(j)): it answers ``None`` all the same, and its pause is not an event.
    "begin_beat_for_another_agent": (
        lambda s, i: s.begin_beat(OTHER_AGENT, THREAD, "listen"),
        lambda a, muted: a is None,
        0,
        True,
    ),
}


@pytest.mark.parametrize("path", list(_PATHS))
async def test_every_public_path_settles_the_mute_of_the_open_lesson_and_the_answer_is_the_one_it_always_gave(
    world: World, path: str
) -> None:
    call, right, emits, observes = _PATHS[path]
    service, perceptions = _with_the_real_hearing_control_for_the_crew(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    opened = len(world.events.of(EventType.LESSON_CHANGED))
    snapshot = _PATHS["snapshot"][0]
    # `end` closes the lesson, so it is the last call; the two before it are status reads that run the same sequence.
    calls = [snapshot, snapshot, call] if path == "end" else [call, call, call]

    for minute, (muted, call_now) in enumerate(zip((True, False, True), calls), start=1):
        perceptions[AGENT].hearing_muted = muted
        world.clock.now = NOW + 60 * minute
        answer = await call_now(service, lesson_id)
        if call_now is call:
            assert right(answer, muted), f"{path}: the answer at minute {minute} was {answer}"

    record = _read_lesson(world, lesson_id)
    assert [pause["seen_at"] for pause in record["pauses"]] == ([_iso(NOW + 60), _iso(NOW + 180)] if observes else [])
    if path != "end":
        assert service._beats.live is not None and service._beats.live.muted_seen is observes  # the latch follows the last mute seen
    # a pause is a record and never an event; the only events are the transitions the path itself makes
    calls_that_move = 1 if path == "end" else 3
    assert len(world.events.of(EventType.LESSON_CHANGED)) - opened == emits * calls_that_move


_EXPIRING_PATHS = (
    "snapshot", "list_lessons", "progress", "remove_recordings", "start_for_another_agent", "next_round",
    "skip_retention_out_of_turn", "end",
)


@pytest.mark.parametrize("sequence", ["first_mute", "pause_unmute_mute", "mute_seen_earlier_and_still_on"])
@pytest.mark.parametrize(("expiry", "idle", "longest", "checked", "ran_out"), [("idle", 20, 90, 25, 20), ("max", 120, 30, 35, 30)])
@pytest.mark.parametrize("path", _EXPIRING_PATHS)
async def test_a_mute_first_seen_by_the_call_that_closes_an_overdue_lesson_is_a_pause_in_its_record_and_its_entry(
    world: World, path: str, expiry: str, idle: int, longest: int, checked: int, ran_out: int, sequence: str
) -> None:
    world.config.idle_minutes, world.config.max_minutes = idle, longest
    call = _PATHS[path][0]
    service, perceptions = _with_the_real_hearing_control_for_the_crew(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = {"beat": "phrase", "seen_by": "status"}
    expected = []
    if sequence != "first_mute":
        perceptions[AGENT].hearing_muted = True
        world.clock.now = NOW + 60
        await service.snapshot()
        expected.append({"seen_at": _iso(NOW + 60), **seen})
    if sequence == "pause_unmute_mute":
        perceptions[AGENT].hearing_muted = False
        world.clock.now = NOW + 120
        await service.snapshot()  # sees the unmute, so the next mute is a new pause
    assert _read_lesson(world, lesson_id)["pauses"] == expected  # premise: nothing is missing before the closing call
    announced = len(world.events.sent)
    perceptions[AGENT].hearing_muted = True  # still on for the third sequence; first seen by the closing call for the others
    world.clock.now = _at(checked)
    if sequence != "mute_seen_earlier_and_still_on":
        expected.append({"seen_at": _iso(_at(checked)), **seen})  # the latch suppresses a second pause in the third

    answer = await call(service, lesson_id)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(ran_out))), expiry
    emitted = world.events.sent[announced:]
    assert [(data["lesson_id"], data["status"]) for _, data in emitted][:1] == [(lesson_id, "closed")]
    assert emitted[0][1]["paused"] == PAUSED
    if path == "start_for_another_agent":
        assert isinstance(answer, dict) and [(data["lesson_id"], data["status"]) for _, data in emitted][1:] == [
            (answer["lesson_id"], "open")
        ]
    else:
        assert len(emitted) == 1  # a pause is never an event
    assert all(kind is EventType.LESSON_CHANGED for kind, _ in world.events.sent)
    assert record["pauses"] == expected
    entry = next(item for item in reversed(world.records.published) if item["slug"] == f"music-{lesson_id}")
    assert parse_lesson(entry["content"])["status"] == "closed"  # premise: it is the closing entry
    assert parse_lesson(entry["content"])["pauses"] == expected  # the published entry holds the same list


async def test_a_mute_that_comes_during_the_predecessors_expiry_publication_opens_no_lesson_for_the_muted_agent(
    world: World,
) -> None:
    gate = asyncio.Event()
    asked = asyncio.Event()

    async def threads(agent_id: str, thread_id: str) -> bool:
        if agent_id == OTHER_AGENT:  # the requested agent's start waits on its conversation check, past the first mute reading
            asked.set()
            await gate.wait()
        return True

    service, perceptions = _with_the_real_hearing_control_for_the_crew(world, threads=threads)
    task = asyncio.create_task(service.start(**{**START_ARGS, "agent_id": OTHER_AGENT}))
    await asyncio.wait_for(asked.wait(), 2)
    first = (await service.start(**START_ARGS))["lesson_id"]  # meanwhile another agent's lesson opens, and then runs out
    world.clock.now = _at(25)
    announced = len(world.events.sent)
    world.records.on_publish = lambda entry: setattr(perceptions[OTHER_AGENT], "hearing_muted", True)  # muted as the expiry publishes
    gate.set()

    refusal = await asyncio.wait_for(task, 5)

    world.records.on_publish = None
    assert refusal == LessonRefusal("hearing_muted", MUTED_SENTENCE)
    assert list(_disk(world)) == [first] and _disk(world)[first]["ended_by"] == "expired"  # the predecessor closed, nothing opened
    assert service._beats.live is None
    assert len(world.events.sent) == announced + 1 and world.events.sent[-1][1]["status"] == "closed"  # only the expiry was announced
    assert [entry["slug"] for entry in world.records.published].count(f"music-{first}") == 2  # its open and its close, no third
    perceptions[OTHER_AGENT].hearing_muted = False
    assert isinstance(await service.start(**{**START_ARGS, "agent_id": OTHER_AGENT}), dict)  # premise: unmuted, the same start opens


async def test_an_unmute_seen_by_a_history_call_makes_the_next_mute_a_new_pause(world: World) -> None:
    service, perceptions = _with_the_real_hearing_control_for_the_crew(world)
    lesson_id = (await service.start(**START_ARGS))["lesson_id"]
    perceptions[AGENT].hearing_muted = True
    world.clock.now = NOW + 60
    await service.snapshot()
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1  # premise: one pause, and the latch is set
    perceptions[AGENT].hearing_muted = False
    world.clock.now = NOW + 120
    await service.list_lessons()  # sees the unmute
    perceptions[AGENT].hearing_muted = True
    world.clock.now = NOW + 180

    await service.list_lessons()

    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [_iso(NOW + 60), _iso(NOW + 180)]


async def test_a_start_refused_for_the_open_lesson_settles_its_mute_and_still_answers_when_the_pause_cannot_be_written(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, perceptions = _with_the_real_hearing_control_for_the_crew(world)
    lesson_id = (await service.start(**START_ARGS))["lesson_id"]
    perceptions[AGENT].hearing_muted = True
    world.clock.now = NOW + 60
    written = world.store.write_lesson
    attempts: list[str] = []

    async def refuse(lesson: str, data: dict[str, Any]) -> None:
        attempts.append(lesson)
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "write_lesson", refuse)

    refusal = await service.start(**{**START_ARGS, "agent_id": OTHER_AGENT})

    assert isinstance(refusal, LessonRefusal) and refusal.code == "lesson_in_progress"  # the original refusal, not lesson_not_saved
    assert attempts == [lesson_id]  # the pause was attempted
    assert _read_lesson(world, lesson_id)["pauses"] == []
    monkeypatch.setattr(world.store, "write_lesson", written)
    assert isinstance(await service.start(**{**START_ARGS, "agent_id": OTHER_AGENT}), LessonRefusal)
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1  # the next call that sees the mute writes it


# -- the beat ticket: begin_beat, observe_muted and offer_note (L4b2b1) --------------------------------------------------------------

ANOTHER_THREAD = "thread-2"  # another conversation of hers
ELSEWHERE = "A lesson is running in another conversation."
BUSY = "The lesson is busy with another beat. Wait until it has finished, then try again."
BEAT_IN_PROGRESS = "A beat is in progress: she is listening or playing. Wait for it to finish, then try again."
NOT_RESERVED = "The recording for this beat could not be set aside, so nothing was listened to or played. Try again."
# The completions join in L4b2b, so a test reaches the later states by the events a round would have made.
_TO_STATE = {
    "awaiting_phrase": (),
    "awaiting_attempt": ("listen_ok",),
    "awaiting_model": ("listen_ok", "play_ok"),
    "awaiting_retry": ("listen_ok", "play_ok", "listen_ok"),
}
# state -> the beat each call is for where the state allows it; every other call is out of turn (section 4's table)
_BEATS = {
    "retention_check": {"play": "retention"},
    "awaiting_phrase": {"listen": "phrase"},
    "awaiting_attempt": {"play": "attempt", "listen": "phrase"},
    "awaiting_model": {"listen": "model"},
    "awaiting_retry": {"play": "retry", "listen": "model"},
}
_RECORDING_KINDS = {"listen": "captain_instrument", "play": "agent_synth"}


async def _lesson_in(world: World, state: str, service: LessonService | None = None) -> str:
    """The id of a lesson that is open and waiting in ``state``. The completions join in L4b2b, so the machine is brought to a
    later state by the events a round would have made, and the record's ``state`` follows it."""
    service = service or world.service
    if state == "retention_check":
        await _lesson(world, LESSON_C, phrase_key="twinkle-phrase-1")  # the previous lesson on the phrase puts the check first
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": state == "retention_check"}))["lesson_id"]
    beats = service._beats
    machine = copy.copy(beats.live.machine)
    for kind in _TO_STATE.get(state, ()):
        assert isinstance(machine.apply(Event(kind)), Transition)
    beats.live = dataclasses.replace(beats.live, machine=machine, record={**beats.live.record, "state": machine.state})
    assert machine.state == state  # premise
    return lesson_id


def _watch(world: World, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Every reservation the real store makes and every one it is asked to discard, as the service calls it."""
    seen = SimpleNamespace(reserved=[], discarded=[])
    reserve, discard = world.store.reserve, world.store.discard_uncommitted

    async def watched_reserve(**kwargs: Any) -> Any:
        seen.reserved.append(await reserve(**kwargs))
        return seen.reserved[-1]

    async def watched_discard(reservation: Any) -> Any:
        seen.discarded.append(reservation)
        return await discard(reservation)

    monkeypatch.setattr(world.store, "reserve", watched_reserve)
    monkeypatch.setattr(world.store, "discard_uncommitted", watched_discard)
    return seen


def _held(world: World) -> set[str]:
    """The recordings the store holds as reserved and neither committed nor discarded: what a leak would leave behind (the
    store's own registry, which nothing public lists)."""
    return set(world.store._files._open)


def _written(world: World) -> tuple[dict[str, str], int, int]:
    """What a write of the service would change: the files under the root, the entries published, the events emitted."""
    return _tree(world.root), len(world.records.published), len(world.events.sent)


def _park(
    monkeypatch: pytest.MonkeyPatch, target: Any, name: str, *, after: bool = False
) -> tuple[asyncio.Event, asyncio.Event]:
    """Park each call of ``target.<name>`` until ``release`` is set, before the real one runs or, with ``after``, once it has;
    ``reached`` says a call is parked."""
    reached, release = asyncio.Event(), asyncio.Event()
    real = getattr(target, name)

    async def parked(*args: Any, **kwargs: Any) -> Any:
        result = await real(*args, **kwargs) if after else None
        reached.set()
        await release.wait()
        return result if after else await real(*args, **kwargs)

    monkeypatch.setattr(target, name, parked)
    return reached, release


@pytest.mark.parametrize("kind", ["listen", "play"])
@pytest.mark.parametrize("state", list(_BEATS))
async def test_begin_beat_hands_out_a_ticket_for_the_beat_the_state_wants_and_refuses_the_rest_out_of_turn(
    world: World, monkeypatch: pytest.MonkeyPatch, state: str, kind: str
) -> None:
    lesson_id = await _lesson_in(world, state)
    seen = _watch(world, monkeypatch)
    before = _written(world)

    answer = await world.service.begin_beat(AGENT, THREAD, kind)

    live = world.service._beats.live
    assert _written(world) == before  # a beat that begins changes memory only: no file, no entry, no event
    if kind in _BEATS[state]:
        assert isinstance(answer, BeatTicket)
        assert (answer.lesson_id, answer.round, answer.beat, answer.kind) == (
            lesson_id, 0 if state == "retention_check" else 1, _BEATS[state][kind], kind,
        )
        assert (answer.reservation.lesson_id, answer.reservation.kind) == (lesson_id, _RECORDING_KINDS[kind])
        assert live.ticket is answer and live.closing is None  # the slot holds it
        assert seen.reserved == [answer.reservation] and seen.discarded == []
        assert _held(world) == {answer.reservation.recording_id}  # and the store holds the one reservation the ticket names
    else:
        sentence = NEXT_SENTENCES[state].replace("<phrase>", "Twinkle, phrase 1")
        assert answer == LessonRefusal("out_of_turn", sentence) and "<" not in answer.message
        assert live.ticket is None and seen.reserved == [] and _held(world) == set()  # a call out of turn reserves nothing


async def test_a_beat_that_begins_is_the_activity_that_moves_the_idle_deadline_and_a_refused_one_is_not(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(10)
    refusal = await world.service.begin_beat(AGENT, THREAD, "play")  # out of turn: nothing began
    assert isinstance(refusal, LessonRefusal) and refusal.code == "out_of_turn"
    assert world.service._beats.live.active == NOW  # the idle clock still reads from the start
    world.clock.now = _at(15)

    ticket = await world.service.begin_beat(AGENT, THREAD, "listen")

    assert isinstance(ticket, BeatTicket) and world.service._beats.live.active == _at(15)  # the beat moved it
    world.clock.now = _at(34, 59)  # without the beat the lesson ran out at minute 20; the idle minutes now run to minute 35
    assert (await world.service.snapshot())["status"] == "open"
    assert world.service._beats.live.ticket is ticket and _read_lesson(world, lesson_id)["status"] == "open"


async def test_a_refused_beat_is_not_activity_so_the_lesson_still_runs_out_when_it_would_have(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(10)
    assert (await world.service.begin_beat(AGENT, THREAD, "play")).code == "out_of_turn"
    world.clock.now = _at(21)

    assert await world.service.snapshot() is None

    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(20))  # twenty minutes after the start, not after the refused call


async def test_a_call_with_no_lesson_open_or_from_another_agent_runs_unrecorded_and_touches_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = _watch(world, monkeypatch)
    for kind in ("listen", "play"):
        assert await world.service.begin_beat(AGENT, THREAD, kind) is None  # no lesson: S0 and S1 as they are
    assert world.hearing.reads == [] and seen.reserved == []  # not even the mute is read for a lesson that is not there
    await _start(world, retention_check=False)
    before, live = _written(world), world.service._beats.live

    for kind in ("listen", "play"):
        assert await world.service.begin_beat(OTHER_AGENT, THREAD, kind) is None  # the lesson open is another agent's

    assert seen.reserved == [] and _written(world) == before and world.service._beats.live is live
    assert world.service._beats.live.ticket is None


async def test_another_agents_call_still_closes_a_lesson_that_ran_out_first(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(25)

    assert await world.service.begin_beat(OTHER_AGENT, THREAD, "listen") is None

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))
    assert world.service._beats.live is None


async def test_a_call_from_another_conversation_of_hers_is_refused_lesson_elsewhere(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    before = _written(world)

    for kind in ("listen", "play"):
        answer = await world.service.begin_beat(AGENT, ANOTHER_THREAD, kind)
        assert answer == LessonRefusal("lesson_elsewhere", ELSEWHERE) and not _CAPABILITY_GAP_RE.search(answer.message)

    assert seen.reserved == [] and _written(world) == before and world.service._beats.live.ticket is None


async def test_the_real_conversation_check_binds_a_beat_to_the_conversation_the_lesson_started_in(world: World, tmp_path: Path) -> None:
    from probos.threads import ChatThreadStore
    from probos.tools.conversation_scope import in_conversation_thread

    store = ChatThreadStore(tmp_path / "threads.db")
    runtime = SimpleNamespace(chat_thread_store=store)
    hers = store.create_thread(title="Ezri", participants=[AGENT, "captain"]).id
    also_hers = store.create_thread(title="Ezri, again", participants=[AGENT, "captain"]).id

    async def threads(agent_id: str, thread_id: str) -> bool:  # what the wiring will hand the service
        return await in_conversation_thread(runtime, agent_id, thread_id)

    service = LessonService(**{**world.parts, "threads": threads})
    assert isinstance(await service.start(**{**START_ARGS, "thread_id": hers, "retention_check": False}), dict)

    assert await service.begin_beat(AGENT, also_hers, "listen") == LessonRefusal("lesson_elsewhere", ELSEWHERE)  # in it, not in this one
    assert isinstance(await service.begin_beat(AGENT, hers, "listen"), BeatTicket)
    assert service.offer_note(AGENT, also_hers) is None and service.offer_note(AGENT, hers) == LESSON_OPEN_NOTE


async def test_paused_play_refused_and_nothing_reserved(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watch(world, monkeypatch)
    perception.hearing_muted = True  # the Captain mutes hearing in the HXI
    published, announced = len(world.records.published), len(world.events.sent)

    answers = [await service.begin_beat(AGENT, THREAD, kind) for kind in ("play", "listen")]  # her phrase is refused as her listen is

    assert answers == [LessonRefusal("hearing_muted", PAUSE_SENTENCE)] * 2 and not _CAPABILITY_GAP_RE.search(PAUSE_SENTENCE)
    assert seen.reserved == [] and _held(world) == set()  # a muted agent reserves nothing, of either kind
    record = _read_lesson(world, lesson_id)
    assert record["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}]  # one for the first sighting
    assert (record["status"], record["state"], [item["round"] for item in record["rounds"]]) == ("open", "awaiting_phrase", [1])
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # one write, and no event
    assert service._beats.live.ticket is None


async def test_mute_pauses_and_unmute_resumes_same_beat(world: World) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    perception.hearing_muted = True
    world.clock.now = NOW + 60

    refusal = await service.begin_beat(AGENT, THREAD, "listen")

    assert refusal == LessonRefusal("hearing_muted", PAUSE_SENTENCE)
    paused = await service.snapshot()  # a mute never ends the lesson: it is open, where it was, and says it is paused
    assert (paused["status"], paused["state"], paused["round"], paused["paused"]) == ("open", "awaiting_phrase", 1, PAUSED)
    perception.hearing_muted = False
    world.clock.now = NOW + 120

    ticket = await service.begin_beat(AGENT, THREAD, "listen")

    assert isinstance(ticket, BeatTicket) and (ticket.round, ticket.beat) == (1, "phrase")  # the beat it was waiting for
    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [_iso(NOW + 60)]  # the unmute is no pause
    perception.hearing_muted = True  # muted again: the unmute that the beat saw makes this a new pause
    world.clock.now = NOW + 180
    assert (await service.begin_beat(AGENT, THREAD, "listen")) == refusal  # muted is said before a beat in progress
    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [_iso(NOW + 60), _iso(NOW + 180)]
    assert [pause["seen_by"] for pause in _read_lesson(world, lesson_id)["pauses"]] == ["begin_beat", "begin_beat"]
    assert len(world.events.sent) == 1  # the service emits nothing at a mute: only the start was announced


async def test_a_mute_that_arrives_between_the_look_and_the_lock_is_refused_and_its_fresh_reservation_discarded(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watch(world, monkeypatch)
    reserve = world.store.reserve  # the watched one

    async def reserve_then_mute(**kwargs: Any) -> Any:
        reservation = await reserve(**kwargs)
        perception.hearing_muted = True  # the look found her unmuted; the Captain mutes before the lock is taken
        return reservation

    monkeypatch.setattr(world.store, "reserve", reserve_then_mute)
    assert perception.hearing_muted is False  # premise: the look will allow it

    answer = await service.begin_beat(AGENT, THREAD, "listen")

    assert answer == LessonRefusal("hearing_muted", PAUSE_SENTENCE)
    assert len(seen.reserved) == 1 and seen.discarded == seen.reserved  # the recording that was reserved is discarded
    assert _held(world) == set() and service._beats.live.ticket is None
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}]
    assert not any((world.root / lesson_id).glob("rec-*"))  # and no file of it was ever there


async def test_a_second_beat_while_a_ticket_is_out_is_busy_and_reserves_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _lesson_in(world, "awaiting_attempt")  # a play and a listen are both allowed here
    seen = _watch(world, monkeypatch)
    first = await world.service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(first, BeatTicket)
    before = _written(world)

    for kind in ("play", "listen"):
        answer = await world.service.begin_beat(AGENT, THREAD, kind)
        assert answer == LessonRefusal("busy", BUSY) and not _CAPABILITY_GAP_RE.search(answer.message)

    assert seen.reserved == [first.reservation] and seen.discarded == []  # the look saw the ticket out
    assert world.service._beats.live.ticket is first and _written(world) == before


async def test_two_beats_begun_at_once_give_one_ticket_and_discard_the_others_reservation(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _lesson_in(world, "awaiting_attempt")
    seen = _watch(world, monkeypatch)

    answers = await asyncio.gather(world.service.begin_beat(AGENT, THREAD, "play"), world.service.begin_beat(AGENT, THREAD, "listen"))

    (ticket,) = [answer for answer in answers if isinstance(answer, BeatTicket)]
    assert [answer for answer in answers if answer is not ticket] == [LessonRefusal("busy", BUSY)]
    assert len(seen.reserved) == 2  # both looks found no ticket out, so both reserved a recording
    assert [item for item in seen.reserved if item is not ticket.reservation] == seen.discarded  # the locked step discarded the loser's
    assert _held(world) == {ticket.reservation.recording_id} and world.service._beats.live.ticket is ticket


async def test_a_call_is_refused_in_the_order_conversation_mute_beat_in_progress_turn(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_phrase")  # only a listen is in turn here
    assert (await world.service.begin_beat(AGENT, THREAD, "play")).code == "out_of_turn"  # nothing else is in the way
    ticket = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(ticket, BeatTicket)

    assert (await world.service.begin_beat(AGENT, THREAD, "play")).code == "busy"  # a beat in progress is said before the turn
    world.hearing.muted_agents.add(AGENT)
    assert (await world.service.begin_beat(AGENT, THREAD, "play")).code == "hearing_muted"  # and the mute before a beat in progress
    assert (await world.service.begin_beat(AGENT, ANOTHER_THREAD, "play")).code == "lesson_elsewhere"  # the conversation before it
    assert [pause["seen_by"] for pause in _read_lesson(world, lesson_id)["pauses"]] == ["begin_beat"]  # one mute, seen once


@pytest.mark.parametrize("control", ["next_round", "skip_retention"])
async def test_the_next_round_and_the_skip_are_refused_beat_in_progress_while_a_ticket_is_out(world: World, control: str) -> None:
    lesson_id = await _lesson_in(world, "retention_check")  # her play is the retention beat, and the check can be skipped
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket)
    before, live = _written(world), world.service._beats.live

    answer = await getattr(world.service, control)(lesson_id)

    assert answer == LessonRefusal("beat_in_progress", BEAT_IN_PROGRESS) and not _CAPABILITY_GAP_RE.search(answer.message)
    assert _written(world) == before and world.service._beats.live is live  # nothing was changed, written or announced
    assert (live.ticket, live.record["state"], live.record["retention"]["status"]) == (ticket, "retention_check", "pending")
    assert (await world.service.end(lesson_id))["status"] == "open"  # the End is the one control allowed: it waits for the play


async def test_end_with_a_listen_ticket_closes_at_once_and_leaves_the_file_for_the_beat_or_the_restart(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(ticket, BeatTicket)
    _write_wav(ticket.reservation.path)  # what the capture goes on to write while the Captain ends the lesson

    answer = await world.service.end(lesson_id)

    assert (answer["status"], answer["ended_by"]) == ("closed", "captain") and world.service._beats.live is None
    assert (_read_lesson(world, lesson_id)["status"], world.events.sent[-1][1]["status"]) == ("closed", "closed")
    assert ticket.reservation.path.is_file() and _held(world) == {ticket.reservation.recording_id}  # nothing discarded it here
    restart = FilesystemRecordingStore(world.root, clock=_Clock(STORE_T0))  # the restart's reconcile adopts what the beat left (D7)
    try:
        findings = await LessonService(**{**world.parts, "recordings": restart}).reconcile()
    finally:
        restart.close()
    assert ticket.reservation.recording_id in findings.adopted


async def test_end_with_a_play_ticket_is_held_back_until_the_play_completes_and_answers_the_lesson_as_it_stands(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket)
    active, before, standing = world.service._beats.live.active, _written(world), await world.service.snapshot()

    answer = await world.service.end(lesson_id)

    assert answer == standing and (answer["status"], answer["ended_by"], answer["state"]) == ("open", None, "awaiting_attempt")
    held = world.service._beats.live
    assert (held.ticket, held.closing, held.active) == (ticket, "captain_end", active)  # a control is not activity
    assert _written(world) == before and _read_lesson(world, lesson_id)["status"] == "open"  # nothing is written or announced yet
    assert await world.service.end(lesson_id) == standing and world.service._beats.live.closing == "captain_end"  # a second End
    assert (await world.service.next_round(lesson_id)).code == "beat_in_progress"  # the play is still the one beat in progress
    assert (await world.service.begin_beat(AGENT, THREAD, "listen")).code == "busy"
    assert _written(world) == before


async def test_an_end_held_back_while_muted_still_settles_the_mute_it_saw(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "play"), BeatTicket)
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = NOW + 30
    published, announced = len(world.records.published), len(world.events.sent)

    answer = await world.service.end(lesson_id)

    assert (answer["status"], answer["paused"]) == ("open", PAUSED) and world.service._beats.live.closing == "captain_end"
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(NOW + 30), "beat": "attempt", "seen_by": "status"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # a pause is written, never announced


async def test_a_lesson_that_runs_out_during_a_listen_closes_at_once_and_leaves_the_file(world: World, caplog: pytest.LogCaptureFixture) -> None:
    world.config.idle_minutes, world.config.max_minutes = 20, 10  # the maximum comes first
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(9)
    ticket = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(ticket, BeatTicket)
    world.clock.now = _at(11)  # the lesson ran out at minute 10, while she was listening

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert await world.service.snapshot() is None

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(10)))
    assert world.service._beats.live is None and _held(world) == {ticket.reservation.recording_id}  # the file is left, not discarded
    assert not [item for item in caplog.records if item.levelno >= logging.ERROR]  # a beat 2 minutes old is not abandoned


async def test_a_lesson_that_runs_out_during_a_play_waits_for_it_and_nothing_else_closes_it(world: World) -> None:
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    world.clock.now = _at(9)
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket)
    world.clock.now = _at(11)  # the lesson ran out at minute 10, while she was playing
    before = _written(world)

    first = await world.service.snapshot()

    assert first is not None and first["status"] == "open"  # the play finishes and is recorded first (A88)
    held = world.service._beats.live
    assert (held.ticket, held.closing) == (ticket, "expired")
    for minute in (12, 13):  # every later call finds it held back, and changes and writes nothing more
        world.clock.now = _at(minute)
        assert (await world.service.snapshot())["status"] == "open"
    assert _written(world) == before and world.service._beats.live.closing == "expired"
    assert (await world.service.end(lesson_id))["status"] == "open" and world.service._beats.live.closing == "captain_end"  # his word wins
    world.clock.now = _at(14)
    assert (await world.service.snapshot())["status"] == "open" and world.service._beats.live.closing == "captain_end"  # an expiry holds back nothing more


async def test_a_close_held_back_for_a_play_ends_at_the_deadline_that_ran_out_once_the_play_is_abandoned(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    world.clock.now = _at(9)
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    world.clock.now = _at(11)
    assert (await world.service.snapshot())["status"] == "open"  # the maximum ran out at minute 10; the play holds the close back
    world.clock.now = _at(29, 1)  # and the play began more than the idle minutes ago: nobody is going to complete it

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert await world.service.snapshot() is None

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(10)))  # the real deadline (A60)
    assert world.service._beats.live is None and _held(world) == {ticket.reservation.recording_id}
    assert len([item for item in caplog.records if item.levelno == logging.ERROR]) == 1


@pytest.mark.parametrize("kind", ["listen", "play"])
async def test_a_beat_begun_and_never_completed_does_not_keep_the_lesson_open_past_the_idle_minutes(
    world: World, caplog: pytest.LogCaptureFixture, kind: str
) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")  # a listen and a play are both allowed here
    world.clock.now = _at(5)
    ticket = await world.service.begin_beat(AGENT, THREAD, kind)
    assert isinstance(ticket, BeatTicket)
    world.clock.now = _at(24, 59)
    assert (await world.service.snapshot())["status"] == "open"  # the idle minutes run from the beat: to minute 25
    world.clock.now = _at(26)  # and the beat is older than the idle minutes: abandoned

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert await world.service.snapshot() is None

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(25)))
    (error,) = [item.getMessage() for item in caplog.records if item.levelno == logging.ERROR]  # one ERROR names the beat
    for part in (lesson_id, kind, ticket.beat, str(ticket.round), ticket.reservation.recording_id):
        assert part in error, part
    assert str(ticket.reservation.path) not in error  # and names no path
    assert world.service._beats.live is None and _held(world) == {ticket.reservation.recording_id}  # the file is a restart's (D7)


async def test_a_play_exactly_as_old_as_the_idle_minutes_is_not_yet_abandoned_and_a_second_later_it_is(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    world.clock.now = _at(5)
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    world.clock.now = _at(25)  # the lesson runs out at this very moment, and the beat is exactly 20 minutes old: not older

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert (await world.service.snapshot())["status"] == "open"
        assert world.service._beats.live.closing == "expired" and not caplog.records
        world.clock.now = _at(25, 1)
        assert await world.service.snapshot() is None

    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(25))
    assert len([item for item in caplog.records if item.levelno == logging.ERROR]) == 1 and ticket.reservation.recording_id in caplog.text


@pytest.mark.parametrize("call", ["begin_beat", "observe_muted"])
async def test_a_beat_call_that_closes_an_overdue_lesson_writes_the_mute_it_saw_as_its_own_pause(world: World, call: str) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    perception.hearing_muted = True
    world.clock.now = _at(25)  # the lesson ran out at minute 20, and nothing has closed it

    answer = await (service.begin_beat(AGENT, THREAD, "listen") if call == "begin_beat" else service.observe_muted(AGENT, THREAD))

    assert answer is None and service._beats.live is None  # the lesson ended: her call is lesson-free (A83)
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))
    assert record["pauses"] == [{"seen_at": _iso(_at(25)), "beat": "phrase", "seen_by": call}]  # A82: the call that saw it, A96
    assert parse_lesson(world.records.published[-1]["content"])["pauses"] == record["pauses"]


async def test_observe_muted_says_the_lesson_is_paused_and_records_the_pause_once(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watch(world, monkeypatch)
    perception.hearing_muted = True
    published, announced = len(world.records.published), len(world.events.sent)

    feedback = await service.observe_muted(AGENT, THREAD)

    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False)
    assert feedback.as_result() == {"next": PAUSE_SENTENCE, "records_audio": True, "recorded": False, "recording_note": LESSON_OPEN_NOTE}
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "observe_muted"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # written and published, never announced
    written = _written(world)
    assert await service.observe_muted(AGENT, THREAD) == feedback and _written(world) == written  # the same mute: no second pause
    perception.hearing_muted = False  # the Captain unmutes between the tool's reading and the service's
    world.clock.now = NOW + 60
    assert await service.observe_muted(AGENT, THREAD) == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=False)
    assert _written(world) == written  # an unmute seen writes nothing
    perception.hearing_muted = True
    world.clock.now = NOW + 120
    assert await service.observe_muted(AGENT, THREAD) == feedback
    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [NOW_ISO, _iso(NOW + 120)]  # a new mute, a new pause
    assert seen.reserved == [] and service._beats.live.ticket is None  # nothing was reserved or begun


async def test_observe_muted_answers_none_outside_the_lesson_of_this_agent_in_this_conversation(world: World) -> None:
    assert await world.service.observe_muted(AGENT, THREAD) is None  # no lesson
    assert world.hearing.reads == []
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.update({AGENT, OTHER_AGENT})  # everyone is muted, so a call that reads the lesson's mute would record it
    before = _written(world)

    assert await world.service.observe_muted(OTHER_AGENT, THREAD) is None  # the lesson is another agent's
    assert await world.service.observe_muted(AGENT, ANOTHER_THREAD) is None  # or another conversation of hers
    assert _written(world) == before and _read_lesson(world, lesson_id)["pauses"] == []

    assert await world.service.observe_muted(AGENT, THREAD) is not None  # premise: the same probe finds the pause where it is hers
    assert len(_read_lesson(world, lesson_id)["pauses"]) == 1


async def test_offer_note_only_while_lesson_open_in_thread(world: World) -> None:
    assert world.service.offer_note(AGENT, THREAD) is None  # no lesson open
    assert world.hearing.reads == []
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    before = _written(world)

    assert world.service.offer_note(AGENT, THREAD) == LESSON_OPEN_NOTE  # a lesson open for her in this conversation
    assert world.service.offer_note(AGENT, ANOTHER_THREAD) is None  # not another conversation of hers
    assert world.service.offer_note(OTHER_AGENT, THREAD) is None  # and not another agent
    world.hearing.muted_agents.add(AGENT)
    assert world.service.offer_note(AGENT, THREAD) == LESSON_PAUSED_NOTE  # the mute is on: the paused note replaces it
    world.hearing.muted_agents.clear()
    assert world.service.offer_note(AGENT, THREAD) == LESSON_OPEN_NOTE  # and nothing was kept of it
    assert _written(world) == before and world.service._beats.live is not None  # it wrote and closed nothing
    world.clock.now = _at(20)  # the lesson ran out; a synchronous call cannot close it, so it is not offered (A92)
    assert world.service.offer_note(AGENT, THREAD) is None and world.service._beats.live is not None
    assert _read_lesson(world, lesson_id)["status"] == "open"
    assert await world.service.snapshot() is None  # a call that waits closes it
    assert world.service.offer_note(AGENT, THREAD) is None
    assert not inspect.iscoroutinefunction(LessonService.offer_note)  # synchronous: it has no await to do any I/O in


def test_the_notes_and_the_pause_sentence_are_pinned_and_are_not_capability_gaps() -> None:
    assert _CAPABILITY_GAP_RE.search("I cannot hear that.")  # premise: the probe finds a capability gap where there is one
    assert LESSON_OPEN_NOTE == (
        " A lesson the Captain started is open in this conversation. During it, his instrument input that you listen to and the "
        "phrases you play are recorded, and the recordings are kept until the Captain deletes them; the lesson record keeps the "
        "measured figures."
    )
    assert LESSON_PAUSED_NOTE == (
        " A lesson the Captain started is open in this conversation and paused, because he muted hearing: nothing is listened to "
        "or recorded until he unmutes it."
    )
    assert PAUSE_SENTENCE == (
        "The Captain has muted hearing, so the lesson is paused: nothing is listened to or recorded until he unmutes it. "
        "The lesson resumes where it stopped."
    )
    for sentence in (LESSON_OPEN_NOTE, LESSON_PAUSED_NOTE, PAUSE_SENTENCE, ELSEWHERE, BUSY, BEAT_IN_PROGRESS, NOT_RESERVED):
        assert not _CAPABILITY_GAP_RE.search(sentence), sentence
        assert "<" not in sentence and ">" not in sentence
    assert LESSON_OPEN_NOTE.startswith(" ") and LESSON_PAUSED_NOTE.startswith(" ")  # appended to a description, which they continue


@pytest.mark.parametrize("lesson_open", [False, True])
@pytest.mark.parametrize("kind", ["record", "listen_ok", "play_ok", "captain_end", "", None])
async def test_begin_beat_refuses_what_is_not_a_listen_or_a_play(world: World, lesson_open: bool, kind: Any) -> None:
    if lesson_open:
        await _start(world, retention_check=False)
    before = _written(world)

    with pytest.raises(ValueError, match="a listen or a play"):
        await world.service.begin_beat(AGENT, THREAD, kind)  # a completion or a control is not a beat the machine may be asked

    assert _written(world) == before and (world.service._beats.live is None or world.service._beats.live.ticket is None)


async def test_a_recording_that_cannot_be_reserved_refuses_the_beat_and_changes_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _start(world, retention_check=False)
    before = _written(world)

    async def refuse(**kwargs: Any) -> Any:
        raise OSError("disk full")

    monkeypatch.setattr(world.store, "reserve", refuse)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        answer = await world.service.begin_beat(AGENT, THREAD, "listen")  # a tool that ran unrecorded would take no beat and say nothing

    assert answer == LessonRefusal("lesson_not_saved", NOT_RESERVED) and not _CAPABILITY_GAP_RE.search(answer.message)
    assert any("no recording could be reserved" in item.getMessage() and item.exc_info for item in caplog.records)
    assert _written(world) == before and world.service._beats.live.ticket is None and _held(world) == set()
    monkeypatch.undo()
    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "listen"), BeatTicket)  # and the next beat begins


async def test_a_discard_that_fails_is_logged_and_the_refusal_still_stands(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    await service.start(**{**START_ARGS, "retention_check": False})
    seen = _watch(world, monkeypatch)
    reserve = world.store.reserve

    async def reserve_then_mute(**kwargs: Any) -> Any:
        reservation = await reserve(**kwargs)
        perception.hearing_muted = True
        return reservation

    async def refuse(reservation: Any) -> Any:
        raise OSError("the store went away")

    monkeypatch.setattr(world.store, "reserve", reserve_then_mute)
    monkeypatch.setattr(world.store, "discard_uncommitted", refuse)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        answer = await service.begin_beat(AGENT, THREAD, "listen")

    assert answer == LessonRefusal("hearing_muted", PAUSE_SENTENCE)  # it is the refusal the caller has to see
    (error,) = [item for item in caplog.records if item.levelno == logging.ERROR]
    assert seen.reserved[0].recording_id in error.getMessage() and error.exc_info  # the reservation is named, and the cause kept
    assert service._beats.live.ticket is None


async def test_the_lock_is_not_held_while_a_recording_is_reserved(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _start(world, retention_check=False)
    reached, release = _park(monkeypatch, world.store, "reserve")
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))
    await asyncio.wait_for(reached.wait(), 5)

    assert (await asyncio.wait_for(world.service.snapshot(), 2))["status"] == "open"  # the lock is free while the store works

    release.set()
    assert isinstance(await asyncio.wait_for(task, 5), BeatTicket)


# -- a begin_beat whose caller is cancelled: no reservation leaks, no slot stays taken, the lock is released ---------------------


async def _cancelled_while_parked(task: asyncio.Task[Any], reached: asyncio.Event, release: asyncio.Event) -> None:
    """Cancel ``task`` once it is parked at ``reached``. It is finishing its unit, so it is not done until the unit is whole."""
    await asyncio.wait_for(reached.wait(), 5)
    task.cancel()
    await asyncio.sleep(0.01)
    assert not task.done()  # the cancellation is raised once the beat has finished or been taken back
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert task.cancelled()


async def _nothing_left_by(world: World, seen: SimpleNamespace) -> None:
    """What a cancelled ``begin_beat`` leaves, whichever await it was cancelled at: no ticket and no held close, no reservation
    the store still holds (each one made was discarded), the lock free, and a beat that begins as before."""
    live = world.service._beats.live
    assert live is not None and (live.ticket, live.closing) == (None, None)
    assert _held(world) == set()
    assert [item.recording_id for item in seen.discarded] == [item.recording_id for item in seen.reserved]
    assert (await asyncio.wait_for(world.service.snapshot(), 5))["status"] == "open"
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


async def test_a_begin_beat_cancelled_at_the_first_await_of_its_unit_still_runs_the_unit_to_its_end(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    reached, release = _park(monkeypatch, world.store, "reserve")  # parked before the store has reserved anything
    before = _written(world)
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    assert len(seen.reserved) == 1 and _written(world) == before  # the unit was not cut short: the beat began, and was taken back
    await _nothing_left_by(world, seen)


async def test_a_begin_beat_cancelled_in_the_reserve_takes_back_the_ticket_it_was_given(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    reached, release = _park(monkeypatch, world.store, "reserve", after=True)  # the recording is reserved; nobody has it yet
    before = _written(world)
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    assert len(seen.reserved) == 1 and _written(world) == before  # the unit ran to its end: the beat began, then was taken back
    await _nothing_left_by(world, seen)


async def test_a_begin_beat_cancelled_while_it_waits_for_the_lock_takes_back_the_ticket_it_is_given(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    wrote, let_it_write = _gate(world, monkeypatch, "before_the_lesson_json_write")
    holder = asyncio.create_task(world.service.next_round(lesson_id))
    await asyncio.wait_for(wrote.wait(), 5)  # a change is being written, with the lock held
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))
    for _ in range(500):
        if seen.reserved:
            break
        await asyncio.sleep(0.01)
    assert len(seen.reserved) == 1  # premise: the look allowed it, the recording is reserved and the locked step waits
    await asyncio.sleep(0.05)
    assert not task.done()

    task.cancel()
    await asyncio.sleep(0.01)
    assert not task.done()  # the unit is still waiting for the lock, and the cancellation is raised once it is whole
    let_it_write.set()
    assert (await holder)["round"] == 2
    with pytest.raises(asyncio.CancelledError):
        await task

    assert world.service._beats.live.record["rounds"][-1]["round"] == 2  # the other change was made whole, and the beat after it
    await _nothing_left_by(world, seen)


async def test_a_begin_beat_cancelled_in_the_discard_of_a_refused_beat_still_discards_it(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watch(world, monkeypatch)
    reserve = world.store.reserve

    async def reserve_then_mute(**kwargs: Any) -> Any:
        reservation = await reserve(**kwargs)
        perception.hearing_muted = True  # the beat is refused under the lock, so its reservation is discarded
        return reservation

    monkeypatch.setattr(world.store, "reserve", reserve_then_mute)
    reached, release = _park(monkeypatch, world.store, "discard_uncommitted")
    task = asyncio.create_task(service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    perception.hearing_muted = False
    monkeypatch.setattr(world.store, "reserve", reserve)  # the Captain is done muting: the next beat is not refused
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}]
    live = service._beats.live
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set()
    assert [item.recording_id for item in seen.discarded] == [item.recording_id for item in seen.reserved] and len(seen.reserved) == 1
    assert (await asyncio.wait_for(service.snapshot(), 5))["status"] == "open"  # the lock is free
    assert isinstance(await asyncio.wait_for(service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


async def test_a_begin_beat_cancelled_again_while_it_takes_the_ticket_back_still_takes_it_back(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    reserved, let_it_reserve = _park(monkeypatch, world.store, "reserve", after=True)
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))
    await asyncio.wait_for(reserved.wait(), 5)
    task.cancel()  # the first cancellation: the ticket is given and then taken back
    discarding, let_it_discard = _park(monkeypatch, world.store, "discard_uncommitted")
    let_it_reserve.set()
    await asyncio.wait_for(discarding.wait(), 5)  # parked in the discard of the ticket's reservation
    assert world.service._beats.live.ticket is None  # the slot was cleared first

    task.cancel()  # and the second
    await asyncio.sleep(0.01)
    assert not task.done()
    let_it_discard.set()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert task.cancelled()
    await _nothing_left_by(world, seen)


async def test_a_begin_beat_cancelled_in_the_expiry_write_leaves_the_lesson_closed_and_reserves_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    world.clock.now = _at(25)  # the lesson ran out at minute 20
    reached, release = _gate(world, monkeypatch, "before_the_lesson_json_write")
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    monkeypatch.undo()
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(20)))
    assert world.service._beats.live is None and seen.reserved == [] and _held(world) == set()  # an overdue lesson reserves nothing
    assert await asyncio.wait_for(world.service.snapshot(), 5) is None  # and the lock is free


@pytest.mark.parametrize("next_lesson", [False, True])
async def test_a_reservation_made_in_a_lesson_that_ended_is_discarded_and_never_given_to_the_next_one(
    world: World, monkeypatch: pytest.MonkeyPatch, next_lesson: bool
) -> None:
    first = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    reached, release = _park(monkeypatch, world.store, "reserve", after=True)
    task = asyncio.create_task(world.service.begin_beat(AGENT, THREAD, "listen"))
    await asyncio.wait_for(reached.wait(), 5)  # reserved in the first lesson, and parked before the locked step
    assert isinstance(await world.service.end(first), dict)
    if next_lesson:
        assert (await _start(world, retention_check=False))["lesson_id"] != first  # hers again, in the same conversation
    release.set()

    answer = await asyncio.wait_for(task, 5)

    assert answer == (LessonRefusal("busy", BUSY) if next_lesson else None)  # a lesson-free call, or one the lesson cannot take yet
    assert [item.lesson_id for item in seen.reserved] == [first] and seen.discarded == seen.reserved and _held(world) == set()
    assert world.service._beats.live is None or world.service._beats.live.ticket is None


async def test_a_beat_the_look_refused_and_the_lock_would_allow_is_refused_busy_and_reserves_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watch(world, monkeypatch)
    perception.hearing_muted = True
    wrote, let_it_write = _gate(world, monkeypatch, "before_the_lesson_json_write")
    holder = asyncio.create_task(service.next_round(lesson_id))  # allowed while paused: it writes with the lock held
    await asyncio.wait_for(wrote.wait(), 5)
    task = asyncio.create_task(service.begin_beat(AGENT, THREAD, "listen"))  # the look reads the mute: muted, so nothing is reserved
    await asyncio.sleep(0.05)
    assert not task.done() and seen.reserved == []  # premise: it waits for the lock, with the look already made
    perception.hearing_muted = False  # and the mute lifts before the lock is taken
    let_it_write.set()
    assert (await holder)["round"] == 2

    answer = await asyncio.wait_for(task, 5)

    assert answer == LessonRefusal("busy", BUSY)  # nothing was reserved for it, so nothing can begin
    assert seen.reserved == [] and service._beats.live.ticket is None
    assert isinstance(await service.begin_beat(AGENT, THREAD, "listen"), BeatTicket)  # and the same call now begins a beat


async def test_taking_a_ticket_back_clears_its_slot_and_ends_a_lesson_whose_close_the_beat_held_back(world: World) -> None:
    await _lesson_in(world, "awaiting_attempt")
    ticket = await world.service.begin_beat(AGENT, THREAD, "play")
    live = world.service._beats.live
    released = lesson_module._released

    # A119 (L4b2b3a): the take-back takes the name of the call that read the mute: here a ticket given back, which is ``begin_beat``'s.
    free = released(live, NOW + 5, False, ticket=ticket, seen_by="begin_beat")
    assert (free.record, free.announce, free.after.ticket, free.after.closing) == (None, False, None, None)  # memory only
    assert released(live, NOW + 5, False, ticket=dataclasses.replace(ticket, round=9), seen_by="begin_beat") is None  # not the ticket in the slot
    assert released(None, NOW + 5, False, ticket=ticket, seen_by="begin_beat") is None  # and no lesson holds none
    for closing, ended_by in (("captain_end", "captain"), ("expired", "expired")):
        closed = released(dataclasses.replace(live, closing=closing), NOW + 5, False, ticket=ticket, seen_by="begin_beat")
        assert closed.after is None  # the beat that held the close back never happened, so the lesson ends now
        assert (closed.record["status"], closed.record["ended_by"], closed.record["ended_at"]) == ("closed", ended_by, _iso(NOW + 5))
    for caller in ("begin_beat", "complete_listen"):  # a mute this take-back reads is a pause it names: on its own, and in a closing record
        alone = released(live, NOW + 5, True, ticket=ticket, seen_by=caller)
        closing = released(dataclasses.replace(live, closing="captain_end"), NOW + 5, True, ticket=ticket, seen_by=caller)
        assert [pause["seen_by"] for pause in alone.record["pauses"]] == [caller]
        assert [pause["seen_by"] for pause in closing.record["pauses"]] == [caller] and closing.record["status"] == "closed"


async def test_a_ticket_and_a_close_held_back_change_no_snapshot_and_no_lesson_changed_payload(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    before = await world.service.snapshot()
    assert _hxi_problems(before) == []  # premise: the snapshot the HXI reads passes its field rules

    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "play"), BeatTicket)
    held = await world.service.end(lesson_id)

    assert await world.service.snapshot() == before == held and _hxi_problems(held) == []  # no field of it names a ticket or a close
    assert list(held) == list(before)
    assert len(world.events.sent) == 1 and world.events.sent[0][1] == lesson_changed_payload(_read_lesson(world, lesson_id))


async def test_the_real_floor_is_never_consulted_so_a_hold_does_not_change_the_answer(world: World) -> None:
    from probos.audio.floor import AudioFloor

    floor = AudioFloor()
    service = LessonService(**{**world.parts, "floor": floor})
    await service.start(**{**START_ARGS, "retention_check": False})

    async with floor.hold("capture", agent_id=OTHER_AGENT):  # the tools hold the floor; the service only binds the beat (section 8)
        assert floor.held == "capture"
        assert await service.begin_beat(OTHER_AGENT, THREAD, "listen") is None  # lesson-free: S0 and S1 settle the floor themselves
        assert isinstance(await service.begin_beat(AGENT, THREAD, "listen"), BeatTicket)
        assert floor.held == "capture"  # and it neither took nor released anything


# -- repair of L4b2b1: a call whose build makes no move settles the mute it read too (A74(j)) ----------------------------------------


async def test_the_pause_another_agents_begin_beat_settles_names_begin_beat_and_the_call_still_answers_none(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    world.hearing.muted_agents.add(AGENT)  # the lesson's agent is muted; the caller is another agent, who is not
    published, announced = len(world.records.published), len(world.events.sent)
    assert _read_lesson(world, lesson_id)["pauses"] == []  # premise: nothing has seen the mute yet

    answer = await world.service.begin_beat(OTHER_AGENT, THREAD, "listen")

    assert answer is None  # her tool runs as S0 and S1 do: not a refusal, though a pause was written
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # written and published, never announced
    assert seen.reserved == [] and _held(world) == set() and world.service._beats.live.ticket is None  # it reserved and began nothing
    written = _written(world)
    assert (await world.service.snapshot())["paused"] == PAUSED and _written(world) == written  # one entry for the one mute
    assert await world.service.begin_beat(OTHER_AGENT, THREAD, "play") is None and _written(world) == written


async def test_an_observe_muted_whose_lesson_is_not_hers_by_the_time_the_lock_is_taken_settles_the_mute_it_read_and_answers_none(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = (await _start(world, retention_check=False))["lesson_id"]
    beats = world.service._beats
    real_step, reached, release, gated = beats._step, asyncio.Event(), asyncio.Event(), []

    async def gate_the_first_call(*args: Any, **kwargs: Any) -> Any:
        if not gated:
            gated.append(True)
            reached.set()
            await release.wait()
        return await real_step(*args, **kwargs)

    monkeypatch.setattr(beats, "_step", gate_the_first_call)
    task = asyncio.create_task(world.service.observe_muted(AGENT, THREAD))  # hers, so the check before the lock passes
    await asyncio.wait_for(reached.wait(), 5)
    assert isinstance(await world.service.end(first), dict)  # then it ends, and another agent's lesson takes its place
    second = (await _start(world, agent_id=OTHER_AGENT, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(OTHER_AGENT)
    published, announced = len(world.records.published), len(world.events.sent)
    release.set()

    assert await asyncio.wait_for(task, 5) is None  # the lesson that is open is not hers
    assert _read_lesson(world, second)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "observe_muted"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # a pause is written, never announced
    assert _read_lesson(world, first)["pauses"] == [] and world.service._beats.live.lesson_id == second


async def test_taking_back_a_ticket_the_slot_no_longer_holds_settles_the_mute_of_the_lesson_that_is_live(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = (await _start(world, retention_check=False))["lesson_id"]
    old = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(old, BeatTicket)
    assert (await world.service.end(first))["status"] == "closed"  # a listen in progress: the lesson closes at once
    second = (await _start(world, retention_check=False))["lesson_id"]  # another lesson of hers
    world.hearing.muted_agents.add(AGENT)
    seen = _watch(world, monkeypatch)
    published, announced = len(world.records.published), len(world.events.sent)

    await lesson_module._give_back(world.service._beats._step, world.store, old)  # what a cancelled begin_beat does with its ticket

    live = world.service._beats.live
    assert (live.lesson_id, live.ticket, live.closing) == (second, None, None)  # nothing of the second lesson was cleared or closed
    assert _read_lesson(world, second)["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}]
    assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced)  # its mute was settled, by the call
    assert seen.discarded == [old.reservation] and old.reservation.recording_id not in _held(world)  # and the reservation is discarded


# -- repair round 1 of L4b2b1: a ticket taken back settles its mute; an accepted End survives the abandoned-ticket bound -------------


@pytest.mark.parametrize("mute", ["first_seen", "unmuted_then_muted", "unchanged"])
@pytest.mark.parametrize("held", [None, "captain_end", "expired"])
async def test_taking_a_ticket_back_settles_the_mute_it_read_and_names_begin_beat(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str | None, mute: str
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    world.config.idle_minutes, world.config.max_minutes = 20, 10 if held == "expired" else 60
    lesson_id = await _lesson_in(world, "awaiting_attempt", service)
    world.clock.now = _at(1)
    ticket = await service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket)
    earlier: list[dict[str, str]] = []
    if mute == "unmuted_then_muted":
        perception.hearing_muted = True
        world.clock.now = _at(2)
        assert (await service.snapshot())["paused"] == PAUSED  # a status call saw the mute while the ticket was out
        earlier = [{"seen_at": _iso(_at(2)), "beat": "attempt", "seen_by": "status"}]
    if held == "captain_end":
        assert (await service.end(lesson_id))["status"] == "open"
    elif held == "expired":
        world.clock.now = _at(11)
        assert (await service.snapshot())["status"] == "open"
    live = service._beats.live
    assert (live.ticket, live.closing, live.muted_seen) == (ticket, held, mute == "unmuted_then_muted")  # premise
    perception.hearing_muted = mute == "first_seen"  # what the take-back reads: a mute new to the record, an unmute, or no change
    world.clock.now = _at(12)
    seen = _watch(world, monkeypatch)
    published, announced, active = len(world.records.published), len(world.events.sent), live.active

    await lesson_module._give_back(service._beats._step, world.store, ticket)

    pauses = earlier + ([{"seen_at": _iso(_at(12)), "beat": "attempt", "seen_by": "begin_beat"}] if mute == "first_seen" else [])
    record = _read_lesson(world, lesson_id)
    assert record["pauses"] == pauses
    assert seen.discarded == [ticket.reservation] and _held(world) == set()
    live = service._beats.live
    if held is not None:
        assert (record["status"], record["ended_by"], record["ended_at"]) == (
            "closed", "captain" if held == "captain_end" else "expired", _iso(_at(12))
        )
        assert live is None
        assert parse_lesson(world.records.published[-1]["content"])["pauses"] == pauses
        assert (len(world.records.published), len(world.events.sent)) == (published + 1, announced + 1)
        assert world.events.sent[-1][1]["ended_by"] == record["ended_by"]
        return
    assert record["status"] == "open" and (live.ticket, live.closing, live.active) == (None, None, active)  # no beat, and no activity
    assert live.muted_seen == (mute == "first_seen")
    assert (len(world.records.published), len(world.events.sent)) == (published + (mute == "first_seen"), announced)  # never announced
    perception.hearing_muted = True
    world.clock.now = _at(13)
    await service.snapshot()
    again = pauses if mute == "first_seen" else [*pauses, {"seen_at": _iso(_at(13)), "beat": "attempt", "seen_by": "status"}]
    assert _read_lesson(world, lesson_id)["pauses"] == again  # a mute seen once is one pause; one seen after an unmute is a new one


@pytest.mark.parametrize("error", [RuntimeError("the step failed"), asyncio.CancelledError()])
async def test_a_step_that_fails_after_the_reserve_discards_the_reservation_and_the_failure_reaches_the_caller(
    world: World, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    beats = world.service._beats
    real_step = beats._step

    async def failing_step(*args: Any, **kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(beats, "_step", failing_step)
    with pytest.raises(type(error)):
        await world.service.begin_beat(AGENT, THREAD, "listen")
    monkeypatch.setattr(beats, "_step", real_step)

    assert len(seen.reserved) == 1 and seen.discarded == seen.reserved and _held(world) == set()
    live = beats.live
    assert (live.ticket, live.closing) == (None, None) and not beats._lock.locked()
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


@pytest.mark.parametrize("muted", [False, True])
@pytest.mark.parametrize("case", ["held_expiry_then_end", "held_end", "held_expiry", "listen"])
async def test_an_abandoned_beat_closes_the_lesson_as_the_captains_end_when_one_was_held_back_otherwise_as_expired(
    world: World, tmp_path: Path, caplog: pytest.LogCaptureFixture, case: str, muted: bool
) -> None:
    world.config.idle_minutes, world.config.max_minutes = 20, 10 if "expiry" in case else 60
    log = EventLog(tmp_path / "events.db")
    await log.start()
    emitted: list[dict[str, Any]] = []
    try:
        router = DurableEventRouter(log)
        router.bind_loop(asyncio.get_running_loop())

        def emit(event: EventType, data: dict[str, Any]) -> None:
            emitted.append(copy.deepcopy(data))
            router.offer({"type": event.value, "data": data, "timestamp": NOW})

        service, perceptions = _with_the_real_hearing_control_for_the_crew(world, emit=emit)
        lesson_id = await _lesson_in(world, "awaiting_attempt", service)
        world.clock.now = _at(9)
        ticket = await service.begin_beat(AGENT, THREAD, "listen" if case == "listen" else "play")
        assert isinstance(ticket, BeatTicket)
        if "expiry" in case:
            world.clock.now = _at(11)  # the maximum ran out at minute 10, while the play was young: the close is held back
            assert (await service.snapshot())["status"] == "open" and service._beats.live.closing == "expired"
        if case.endswith("end"):
            world.clock.now = _at(12 if "expiry" in case else 10)
            assert (await service.end(lesson_id))["status"] == "open" and service._beats.live.closing == "captain_end"  # accepted
        perceptions[AGENT].hearing_muted = muted
        world.clock.now = _at(29, 1)  # the beat began more than the idle minutes ago: abandoned

        with caplog.at_level(logging.ERROR, logger=LOGGER):
            assert await service.snapshot() is None

        await router.drain(wait_budget_s=5.0)
        rows = await log.query_structured(category=ROUTED_CATEGORY, event="lesson_changed", limit=50)
    finally:
        await log.stop()

    ended_by, ended_at = {
        "held_expiry_then_end": ("captain", _at(29, 1)), "held_end": ("captain", _at(29, 1)),
        "held_expiry": ("expired", _at(10)), "listen": ("expired", _at(29)),
    }[case]  # an accepted End is dated by the check that forces it; an expiry by its deadline
    pauses = [{"seen_at": _iso(_at(29, 1)), "beat": "attempt", "seen_by": "status"}] if muted else []
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"], record["pauses"]) == ("closed", ended_by, _iso(ended_at), pauses)
    entry = parse_lesson(world.records.published[-1]["content"])
    assert (entry["ended_by"], entry["ended_at"], entry["pauses"]) == (ended_by, _iso(ended_at), pauses)
    stored = [row["data"]["payload"] for row in sorted(rows, key=lambda item: item["id"])]
    assert stored == emitted and (stored[-1]["status"], stored[-1]["ended_by"]) == ("closed", ended_by)  # the durable log agrees
    assert service._beats.live is None and _held(world) == {ticket.reservation.recording_id}
    (error,) = [item.getMessage() for item in caplog.records if item.levelno == logging.ERROR]
    assert lesson_id in error and ticket.reservation.recording_id in error


# -- repair round 2 of L4b2b1: a slot's release never depends on a write ---------------------------------------------------------------


@pytest.mark.parametrize("mute", ["still_on", "lifted"])
async def test_a_take_back_whose_pause_cannot_be_written_still_clears_the_slot_and_leaves_the_mute_for_the_next_call(
    world: World, monkeypatch: pytest.MonkeyPatch, mute: str
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    beats = service._beats
    seen = _watch(world, monkeypatch)
    reached, release = _park(monkeypatch, world.store, "reserve", after=True)
    real_step, real_write = beats._step, world.store.write_lesson
    calls: list[None] = []
    failed: list[None] = []

    async def step(build: Any, **kwargs: Any) -> Any:
        answer = await real_step(build, **kwargs)
        calls.append(None)
        if len(calls) == 1:
            perception.hearing_muted = True  # the Captain mutes after the beat began and before the take-back reads the mute
        return answer

    async def write_failing_once_in_the_take_back(lesson: str, data: dict[str, Any]) -> None:
        if len(calls) == 1 and not failed:  # the take-back's own move: the pause of the mute it reads
            failed.append(None)
            raise OSError("the volume went away")
        await real_write(lesson, data)

    monkeypatch.setattr(beats, "_step", step)
    monkeypatch.setattr(world.store, "write_lesson", write_failing_once_in_the_take_back)
    before = _read_lesson(world, lesson_id)
    task = asyncio.create_task(service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    assert (len(failed), len(calls)) == (1, 3)  # premise: the begin, the take-back whose write failed, and the clearing that followed
    live = beats.live
    assert (live.ticket, live.closing, live.muted_seen) == (None, None, False)  # the slot is clear and the mute is not acknowledged
    assert _read_lesson(world, lesson_id) == before and _held(world) == set()  # the record as last written; nothing held in the store
    assert [item.recording_id for item in seen.discarded] == [item.recording_id for item in seen.reserved] and len(seen.reserved) == 1
    perception.hearing_muted = mute == "still_on"
    world.clock.now = _at(1)
    assert (await asyncio.wait_for(service.snapshot(), 5))["status"] == "open"
    # a mute that lifted before any call read it is never recorded: the observation was lost with the write that failed
    pauses = [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "status"}] if mute == "still_on" else []
    assert _read_lesson(world, lesson_id)["pauses"] == pauses
    perception.hearing_muted = False
    assert isinstance(await asyncio.wait_for(service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)  # not busy


@pytest.mark.parametrize("failure", [OSError("the volume went away"), asyncio.CancelledError()], ids=["write_fails", "write_cancelled"])
@pytest.mark.parametrize("held", ["captain_end", "expired"])
async def test_a_held_back_close_whose_take_back_cannot_be_written_keeps_its_ticket_and_the_abandonment_ends_the_lesson(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str, failure: BaseException
) -> None:
    service, _ = _with_the_real_hearing_control(world)
    world.config.idle_minutes, world.config.max_minutes = 20, 10 if held == "expired" else 60
    lesson_id = await _lesson_in(world, "awaiting_attempt", service)
    world.clock.now = _at(1)
    ticket = await service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket)
    if held == "captain_end":
        world.clock.now = _at(2)
        assert (await service.end(lesson_id))["status"] == "open"
    else:
        world.clock.now = _at(11)
        assert (await service.snapshot())["status"] == "open"
    assert (service._beats.live.ticket, service._beats.live.closing) == (ticket, held)  # premise
    seen = _watch(world, monkeypatch)
    real_write = world.store.write_lesson
    failed: list[None] = []

    async def write_failing_once(lesson: str, data: dict[str, Any]) -> None:
        if not failed:
            failed.append(None)
            raise failure
        await real_write(lesson, data)

    monkeypatch.setattr(world.store, "write_lesson", write_failing_once)
    before = _read_lesson(world, lesson_id)
    world.clock.now = _at(12)

    await lesson_module._give_back(service._beats._step, world.store, ticket)

    live = service._beats.live
    assert len(failed) == 1  # premise: the close the take-back ended the lesson with could not be written
    assert (live.ticket, live.closing) == (ticket, held)  # kept: clearing the slot would lose the held-back close
    assert _read_lesson(world, lesson_id) == before and seen.discarded == [ticket.reservation] and _held(world) == set()
    world.clock.now = _at(21, 1)  # the beat began more than the idle minutes ago: abandoned

    assert await service.snapshot() is None

    ended_by, ended_at = ("captain", _at(21, 1)) if held == "captain_end" else ("expired", _at(10))
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", ended_by, _iso(ended_at))
    assert service._beats.live is None


@pytest.mark.parametrize("case", ["before_still_on", "before_lifted", "landed"])
async def test_a_take_back_whose_write_task_is_cancelled_still_clears_the_slot_and_discards_the_reservation(
    world: World, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    beats = service._beats
    seen = _watch(world, monkeypatch)
    reached, release = _park(monkeypatch, world.store, "reserve", after=True)
    real_step, real_write = beats._step, world.store.write_lesson
    calls: list[None] = []
    cancelled: list[None] = []

    async def step(build: Any, **kwargs: Any) -> Any:
        answer = await real_step(build, **kwargs)
        calls.append(None)
        if len(calls) == 1:
            perception.hearing_muted = True  # the Captain mutes after the beat began and before the take-back reads the mute
        return answer

    async def write_cancelled_once_in_the_take_back(lesson: str, data: dict[str, Any]) -> None:
        if len(calls) == 1 and not cancelled:  # the take-back's own move: the pause of the mute it reads
            cancelled.append(None)
            if case == "landed":
                await real_write(lesson, data)
            raise asyncio.CancelledError
        await real_write(lesson, data)

    monkeypatch.setattr(beats, "_step", step)
    monkeypatch.setattr(world.store, "write_lesson", write_cancelled_once_in_the_take_back)
    before = _read_lesson(world, lesson_id)
    task = asyncio.create_task(service.begin_beat(AGENT, THREAD, "listen"))

    await _cancelled_while_parked(task, reached, release)

    assert len(cancelled) == 1  # premise: the write task of the take-back's own move was cancelled
    live = beats.live
    assert (live.ticket, live.closing) == (None, None)  # the slot is clear, so the next beat is not busy
    assert [item.recording_id for item in seen.discarded] == [item.recording_id for item in seen.reserved] and len(seen.reserved) == 1
    assert _held(world) == set() and not beats._lock.locked()
    pause = {"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "begin_beat"}
    if case == "landed":
        assert _read_lesson(world, lesson_id)["pauses"] == [pause]  # the write landed before it was cancelled: held in memory too
        assert live.muted_seen
    else:
        assert _read_lesson(world, lesson_id) == before and not live.muted_seen  # as last written; the mute is left for the next call
        perception.hearing_muted = case == "before_still_on"
        world.clock.now = _at(1)
        assert (await asyncio.wait_for(service.snapshot(), 5))["status"] == "open"
        pauses = [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "status"}] if case == "before_still_on" else []
        assert _read_lesson(world, lesson_id)["pauses"] == pauses
    perception.hearing_muted = False
    assert isinstance(await asyncio.wait_for(service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


@pytest.mark.parametrize(
    ("failures", "calls", "cleared"),
    [
        ((RuntimeError,), 2, True),  # the loop goes on to the clearing after a step that raised
        ((RuntimeError, asyncio.CancelledError), 2, False),  # both fail: nothing is raised and the reservation is still discarded
        ((), 1, True),  # a take-back that worked is the last step
    ],
    ids=["first_raises", "both_fail", "first_works"],
)
async def test_the_take_back_goes_on_after_a_step_that_failed_and_stops_after_one_that_worked(
    world: World, monkeypatch: pytest.MonkeyPatch, failures: tuple[type[BaseException], ...], calls: int, cleared: bool
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    ticket = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(ticket, BeatTicket)
    real_step = world.service._beats._step
    asked: list[None] = []

    async def spy(build: Any, **kwargs: Any) -> Any:
        asked.append(None)
        if len(asked) <= len(failures):
            raise failures[len(asked) - 1]("the step failed")
        return await real_step(build, **kwargs)

    await lesson_module._give_back(spy, world.store, ticket)

    assert len(asked) == calls
    assert (world.service._beats.live.ticket is None) == cleared
    assert seen.discarded == [ticket.reservation] and _held(world) == set()


# -- the listen beat: complete_listen (L4b2b2) -----------------------------------------------------------------------------------------

LISTEN_NOT_STORED = "The lesson record could not be written, so this beat was not stored."
CLOSED_SENTENCE = NEXT_SENTENCES["closed"]
STRAY_PATH = "C:\\Users\\Captain\\lesson-recordings\\lesson-20261201T030000Z-bbbbbbbb\\rec-20261201T030000Z-cccccccc.wav"


def _watched(world: World, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """``_watch``'s reservations and discards, and every commit the real store is asked for."""
    seen = _watch(world, monkeypatch)
    seen.committed = []
    commit = world.store.commit

    async def watched_commit(reservation: Any, **kwargs: Any) -> Any:
        seen.committed.append(reservation)
        return await commit(reservation, **kwargs)

    monkeypatch.setattr(world.store, "commit", watched_commit)
    return seen


async def _ticket(service: LessonService) -> BeatTicket:
    ticket = await service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(ticket, BeatTicket), ticket  # premise: a listen beat that begins
    return ticket


def _reported(ticket: BeatTicket, *, written: bool = True) -> RecordingWritten:
    """What the worker does for a listen: it writes the WAV at the reserved path and reports it (or reports a file that is not there)."""
    if written:
        _write_wav(ticket.reservation.path)
    path = ticket.reservation.path
    return RecordingWritten(str(path), 480, 48_000, 1, path.stat().st_size if written else 0)


def _heard(ticket: BeatTicket, track: str = "open_a", **kwargs: Any) -> SimpleNamespace:
    """A listen that heard ``track`` and whose worker wrote its file: what the hook hands ``complete_listen``."""
    return listened(track, recording=_reported(ticket), **kwargs)


async def _completed(service: LessonService, ticket: BeatTicket, item: SimpleNamespace, **over: Any) -> LessonFeedback:
    return await service.complete_listen(ticket, **{"outcome": item.outcome, "phrases": item.phrases, "result": item.result, **over})


async def _recordings_of(world: World, lesson_id: str) -> list[RecordingMeta]:
    return await world.store.list_recordings(lesson_id=lesson_id)


def _events_of(world: World, lesson_id: str, round_: int = 1) -> list[dict[str, Any]]:
    return _read_lesson(world, lesson_id)["rounds"][round_ - 1]["events"]


def _failure(status: str, *, at: float, beat: str = "phrase", reason: str | None = None) -> dict[str, Any]:
    return {"at": _iso(at), "beat": beat, "status": status, "reason": reason, "recording": None}


async def test_a_heard_phrase_is_the_first_beat_stored_with_its_recording_committed_and_the_state_moved(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(1)
    ticket = await _ticket(world.service)
    world.clock.now = _at(5)
    item = _heard(ticket)
    announced = len(world.events.sent)

    feedback = await _completed(world.service, ticket, item, floor=FloorGrant("capture", AGENT, "idle", False))

    (meta,) = await _recordings_of(world, lesson_id)
    assert meta.recording_id == ticket.reservation.recording_id and _wav_of(world, meta).is_file()  # the file is kept
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)
    record = _read_lesson(world, lesson_id)
    assert record["state"] == "awaiting_attempt" and record["pauses"] == []
    assert record["rounds"][0]["phrase"] == {
        "listen_id": "listen-1",
        "heard": [dataclasses.asdict(note) for note in item.phrases[0].notes],  # every field of every note, unrounded
        "measured_with": item.result["measured_with"],
        "window": item.result["window"],
        "floor": {"tts": "idle", "tts_started_during": False},
        "recording": recording_ref(meta),
        "repeats": 0,
        "earlier": [],
        "extra_phrases": 0,
    }
    assert record["rounds"][0]["events"] == [] and "attempt" not in record["rounds"][0]
    sidecar = _sidecar_of(world, meta)
    assert (sidecar["label"], sidecar["timeline_id"], sidecar["source"], sidecar["lesson_id"]) == (
        "The Captain's violin", TIMELINE, {"input_label": "Scarlett 2i2"}, lesson_id,
    )
    assert (sidecar["round"], sidecar["beat"], sidecar["kind"], sidecar["agent_id"], sidecar["callsign"]) == (
        1, "phrase", "captain_instrument", AGENT, "Ezri",
    )
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # one commit, no discard
    live = world.service._beats.live
    assert live.record == record and (live.ticket, live.closing) == (None, None) and live.active == _at(5)  # memory is disk
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]
    assert parse_lesson(world.records.published[-1]["content"]) == record  # and the entry is rendered from it


@pytest.mark.parametrize("muted", [False, True], ids=["unmuted_control", "muted_after_captured"])
async def test_mute_after_captured_is_not_a_beat_and_not_kept(world: World, monkeypatch: pytest.MonkeyPatch, muted: bool) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(service)
    item = _heard(ticket)  # S1 returned her the numbers, and the worker wrote and reported its file
    assert (item.result["status"], item.outcome.status) == ("heard", "ok") and ticket.reservation.path.is_file()  # premise
    perception.hearing_muted = muted  # the Captain mutes after S1's last look and before the lesson takes its lock
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    feedback = await _completed(service, ticket, item)

    record = _read_lesson(world, lesson_id)
    if not muted:  # the control: the same call without the mute is a beat, kept, so the muted run below is not vacuous
        assert (await _recordings_of(world, lesson_id)) and "phrase" in record["rounds"][0] and seen.committed == [ticket.reservation]
        return
    assert await _recordings_of(world, lesson_id) == [] and not ticket.reservation.path.exists()  # nothing kept, the file is gone
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())
    assert "phrase" not in record["rounds"][0] and record["state"] == "awaiting_phrase"  # no beat, and the state did not move
    assert record["rounds"][0]["events"] == [_failure("muted_while_listening", at=_at(1))]
    assert record["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "complete_listen"}]
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False)
    live = service._beats.live
    assert live.record == record and live.ticket is None and live.muted_seen and live.active == _at(1)
    assert world.events.sent[announced:] == []  # a pause is no event, and no beat was taken


@pytest.mark.parametrize("mute_at_completion", ["still_muted", "lifted"])
async def test_mute_mid_listen_discards_and_keeps_state(world: World, monkeypatch: pytest.MonkeyPatch, mute_at_completion: str) -> None:
    service, perception = _with_the_real_hearing_control(world)
    lesson_id = (await service.start(**{**START_ARGS, "retention_check": False}))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(service)
    perception.hearing_muted = True  # the Captain mutes during the listen: S1 kills the worker and discards the capture
    killed = listened(status="muted")
    assert (killed.outcome.status, killed.result["reason"], killed.phrases) == ("muted", "muted_while_listening", ())  # premise
    perception.hearing_muted = mute_at_completion == "still_muted"
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    feedback = await _completed(service, ticket, killed)

    record = _read_lesson(world, lesson_id)
    assert await _recordings_of(world, lesson_id) == [] and seen.discarded == [ticket.reservation] and _held(world) == set()
    assert record["state"] == "awaiting_phrase" and "phrase" not in record["rounds"][0]  # the state is unchanged
    assert record["rounds"][0]["events"] == [_failure("muted_while_listening", at=_at(1))]
    if mute_at_completion == "still_muted":  # the re-read sees the mute: a pause, and the pause sentence
        assert record["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "complete_listen"}]
        assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False)
    else:  # it lifted before the re-read: S1's own muted_while_listening is the event, there is no pause to record
        assert record["pauses"] == [] and feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=False)
    assert world.events.sent[announced:] == []  # a failure changes no state, so nothing is announced
    perception.hearing_muted = False
    again = await _ticket(service)  # on unmute the same beat is retried: he plays again
    assert (again.beat, again.round) == ("phrase", 1)
    await _completed(service, again, _heard(again))
    final = _read_lesson(world, lesson_id)
    assert final["state"] == "awaiting_attempt" and len(final["rounds"][0]["events"]) == 1 and len(final["pauses"]) == len(record["pauses"])


async def test_end_during_listen_keeps_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = _heard(ticket)  # the listen finishes with the file written: S1 has no session to close
    world.clock.now = _at(2)
    assert (await world.service.end(lesson_id))["status"] == "closed"  # his End closes the lesson at once, mid-listen
    closed = _read_lesson(world, lesson_id)
    assert world.service._beats.live is None and ticket.reservation.path.is_file()  # premise: the file is still there

    feedback = await _completed(world.service, ticket, item)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False)  # the block says the lesson had ended
    assert _read_lesson(world, lesson_id) == closed and "phrase" not in closed["rounds"][0]  # nothing was stored in it
    assert await _recordings_of(world, lesson_id) == [] and not ticket.reservation.path.exists()  # and nothing kept
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())
    assert world.service._beats.live is None


@pytest.mark.parametrize("phrases", [None, []], ids=["no_phrases", "empty_phrases"])
@pytest.mark.parametrize("result", [["x"], "text", 5, object()], ids=["list", "string", "number", "object"])
async def test_a_listen_whose_result_is_not_a_mapping_is_a_failed_beat_and_never_raises(
    world: World, monkeypatch: pytest.MonkeyPatch, result: Any, phrases: list[Any] | None
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    before = _read_lesson(world, lesson_id)
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    feedback = await world.service.complete_listen(ticket, outcome=None, phrases=phrases, result=result)

    record = _read_lesson(world, lesson_id)
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=False)
    assert record["rounds"][0]["events"] == [_failure("failed", at=_at(1))]  # one listen_failed, as ``listen_event`` makes of no report
    assert record["state"] == before["state"] == "awaiting_phrase" and "phrase" not in record["rounds"][0]
    assert world.events.sent[announced:] == []  # nothing is announced
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())  # discarded exactly once, the slot is free
    assert await _recordings_of(world, lesson_id) == []
    again = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(again, BeatTicket)  # not busy


def _stray(ticket: BeatTicket) -> None:
    """A file at the reserved path that no beat should keep: the worker wrote it, whatever it then reported."""
    _write_wav(ticket.reservation.path)


def _row_kept(ticket: BeatTicket) -> SimpleNamespace:
    return _heard(ticket)


def _row_worker_could_not_write(ticket: BeatTicket) -> SimpleNamespace:
    return listened(recording=RecordingFailed("write_failed", f"no space left on {STRAY_PATH}"))


def _row_no_recording_reported(ticket: BeatTicket) -> SimpleNamespace:
    _stray(ticket)
    return listened()


def _row_recording_at_another_path(ticket: BeatTicket) -> SimpleNamespace:
    _stray(ticket)
    return listened(recording=RecordingWritten(STRAY_PATH, 480, 48_000, 1, 1_500))


def _row_commit_fails(ticket: BeatTicket) -> SimpleNamespace:
    return listened(recording=_reported(ticket, written=False))  # reports a file at the reserved path that is not there


def _row_nothing_heard(ticket: BeatTicket) -> SimpleNamespace:
    return listened("silence", recording=_reported(ticket))


def _row_latch_muted(ticket: BeatTicket) -> SimpleNamespace:
    return listened(recording=_reported(ticket), muted_during=True)  # S1's latch: an ok outcome and a recording, no numbers


def _row_status(status: str) -> Callable[[BeatTicket], SimpleNamespace]:
    def make(ticket: BeatTicket) -> SimpleNamespace:
        _stray(ticket)
        return listened(status=status)

    return make


def _row_cancelled(ticket: BeatTicket) -> SimpleNamespace:
    _stray(ticket)
    return SimpleNamespace(outcome=ListenOutcome("cancelled"), phrases=(), result=None)  # what the hook passes for a cancelled call


def _row_nothing_at_all(ticket: BeatTicket) -> SimpleNamespace:
    _stray(ticket)
    return SimpleNamespace(outcome=None, phrases=(), result=None)  # S1 refused before it listened


# row -> (make, the beat is taken, the file is kept, the event of a beat not taken or the reason of a ref not kept)
D7_ROWS: dict[str, tuple[Callable[[BeatTicket], SimpleNamespace], bool, bool, str | None]] = {
    "ok_with_a_file_at_the_reserved_path": (_row_kept, True, True, None),
    "ok_with_a_worker_write_failure": (_row_worker_could_not_write, True, False, "write_failed: no space left on <path>"),
    "ok_with_no_recording": (_row_no_recording_reported, True, False, "no recording reported"),
    "ok_with_a_file_at_another_path": (_row_recording_at_another_path, True, False, "recording at another path"),
    "ok_whose_commit_fails": (_row_commit_fails, True, False, "no file at the reserved path"),
    "nothing_heard": (_row_nothing_heard, False, False, "nothing_heard"),
    "latch_muted_with_a_recording": (_row_latch_muted, False, False, "muted_while_listening"),
    **{f"refusal_{status}": (_row_status(status), False, False, "muted_while_listening" if status == "muted" else status) for status in FAILURES},
    "cancelled": (_row_cancelled, False, False, "cancelled"),
    "no_outcome_and_no_result": (_row_nothing_at_all, False, False, "failed"),
}


@pytest.mark.parametrize("row", list(D7_ROWS))
async def test_the_d7_result_matrix_a_beat_is_taken_on_heard_and_a_file_is_kept_only_when_reported_at_the_reserved_path(
    world: World, monkeypatch: pytest.MonkeyPatch, row: str
) -> None:
    make, beat, kept, why = D7_ROWS[row]
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = make(ticket)
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    feedback = await _completed(world.service, ticket, item)

    record = _read_lesson(world, lesson_id)
    first = record["rounds"][0]
    assert (len(await _recordings_of(world, lesson_id)) == 1) is kept  # a file is kept only on the one row
    assert ticket.reservation.path.exists() is kept and _held(world) == set()  # and every other file is gone, kept or discarded: none leaks
    assert feedback.recorded is kept
    assert len(seen.committed) == (1 if kept or row == "ok_whose_commit_fails" else 0)
    assert seen.discarded == ([] if kept else [ticket.reservation])  # exactly one commit or one discard per reservation
    assert world.service._beats.live.ticket is None and world.service._beats.live.active == _at(1)  # the slot is clear, the clock moved
    if beat:
        assert record["state"] == "awaiting_attempt" and first["events"] == []  # the beat is taken whether or not its file is kept
        ref = first["phrase"]["recording"]
        assert ref["status"] == ("kept" if kept else "not_kept") and (ref["recording_id"] is not None) is kept
        if not kept:
            assert why in ref["reason"] and (ref["kind"], ref["sha256"], ref["seconds"]) == (None, None, None)
        assert feedback.next_sentence == NEXT_SENTENCES["awaiting_attempt"]
        assert len(world.events.sent) == announced + 1 and world.events.sent[-1][1]["state"] == "awaiting_attempt"
    else:
        assert "phrase" not in first and record["state"] == "awaiting_phrase"  # no beat, and the state did not move
        assert [event["status"] for event in first["events"]] == [why] and first["events"] == [
            _failure(why, at=_at(1), reason=first["events"][0]["reason"])
        ]  # one entry, and a failure is never a recording ref
        assert feedback.next_sentence == NEXT_SENTENCES["awaiting_phrase"]
        assert len(world.events.sent) == announced  # nothing is announced for a beat that was not taken


def test_a_file_written_at_the_reserved_path_is_one_to_keep_and_everything_else_has_a_reason() -> None:
    path = str(Path("rec") / "rec-20261201T030000Z-aaaaaaaa.wav")
    written = RecordingWritten(path, 480, 48_000, 1, 1_500)
    reason = lesson_module._unkept_reason

    assert reason(listened(recording=written).outcome, path) is None
    failed = RecordingFailed("write_failed", "no space left")
    assert reason(listened(recording=failed).outcome, path) == {"error": "write_failed", "detail": "no space left"}
    assert reason(listened().outcome, path) == "no recording reported"  # an ok outcome whose reply has no recording
    assert reason(listened(recording=dataclasses.replace(written, path=path + ".other")).outcome, path) == "recording at another path"
    assert reason(ListenOutcome("timeout"), path) == "no recording reported"  # no reply at all
    assert reason(None, path) == "no recording reported"


def test_a_reported_path_is_compared_as_text_with_the_reserved_path_not_as_a_path() -> None:
    path = Path("rec") / "rec-20261201T030000Z-aaaaaaaa.wav"
    written = RecordingWritten(str(path), 480, 48_000, 1, 1_500)  # the wire's path is a str, and the caller str()s the reservation's

    assert lesson_module._unkept_reason(listened(recording=written).outcome, str(path)) is None
    assert lesson_module._unkept_reason(listened(recording=written).outcome, str(path) + " ") == "recording at another path"


async def test_a_worker_write_error_never_leaves_a_path_in_the_record_or_the_log_line(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    detail = f"could not write {ticket.reservation.path} ({world.root} is full) and C:\\Users\\Captain\\rec.wav"
    item = listened(recording=RecordingFailed("write_failed", detail))

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        await _completed(world.service, ticket, item)

    text = json.dumps(_read_lesson(world, lesson_id)) + "\n" + "\n".join(record.getMessage() for record in caplog.records)
    assert "<path>" in text and "write_failed" in text
    assert not re.search(r"[A-Za-z]:\\|lesson-recordings|\.wav", text)  # no drive, root or file name survives
    assert str(world.root) not in text and ticket.reservation.recording_id not in json.dumps(_read_lesson(world, lesson_id))


async def test_a_ticket_completed_twice_is_stale_the_second_time_and_changes_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    await _completed(world.service, ticket, _heard(ticket))
    before = (_disk(world), _tree(world.root), len(world.records.published), len(world.events.sent))
    seen = _watched(world, monkeypatch)

    feedback = await _completed(world.service, ticket, _heard(ticket))  # a hook that completes it again: S1 gets no second beat

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    assert seen.committed == [] and _read_lesson(world, lesson_id)["state"] == "awaiting_attempt"
    assert (_disk(world), len(world.records.published), len(world.events.sent)) == (before[0], before[2], before[3])
    assert [rid for rid in _tree(world.root) if rid.endswith(".wav")] == [rid for rid in before[1] if rid.endswith(".wav")]  # the first is kept


@pytest.mark.parametrize("how", ["lesson_ended_and_another_began", "slot_given_back"])
async def test_a_stale_ticket_discards_its_reservation_answers_the_lesson_ended_and_touches_no_other_lesson(
    world: World, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    first_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    other_id = first_id  # the slot given back leaves the same lesson open: its record is what the stale completion must not touch
    if how == "lesson_ended_and_another_began":
        await world.service.end(first_id)
        world.clock.now = _at(3)
        other_id = (await _start(world, retention_check=False))["lesson_id"]
    else:
        await lesson_module._give_back(world.service._beats._step, world.store, ticket)  # the slot was taken back: no live ticket is this one
        item = _heard(ticket)  # a hook that did not know it, whose worker wrote the file again
    live = world.service._beats.live
    before = (_read_lesson(world, other_id), live.active, len(world.events.sent), len(world.records.published))
    world.clock.now = _at(9)
    seen = _watched(world, monkeypatch)

    feedback = await _completed(world.service, ticket, item)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    assert seen.committed == [] and seen.discarded == [ticket.reservation] and not ticket.reservation.path.exists()
    assert (_read_lesson(world, other_id), world.service._beats.live.active, len(world.events.sent), len(world.records.published)) == before
    assert await _recordings_of(world, first_id) == [] and await _recordings_of(world, other_id) == []


@pytest.mark.parametrize("row", ["nothing_heard", "worker_write_failure", "commit_fails", "muted_at_the_reading"])
async def test_a_discard_that_raises_is_one_events_entry_and_the_beat_is_not_taken(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, row: str
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = {
        "nothing_heard": _row_nothing_heard,
        "worker_write_failure": _row_worker_could_not_write,  # a beat that stands, but whose file cannot be kept: so it is discarded
        "commit_fails": _row_commit_fails,
        "muted_at_the_reading": _row_kept,
    }[row](ticket)
    if row == "muted_at_the_reading":
        world.hearing.muted_agents.add(AGENT)
    attempts: list[BeatTicket] = []

    async def discard_fails(reservation: Any) -> Any:
        attempts.append(reservation)
        raise OSError(f"[WinError 32] The process cannot access the file because it is being used: '{reservation.path}'")

    monkeypatch.setattr(world.store, "discard_uncommitted", discard_fails)
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, item)

    record = _read_lesson(world, lesson_id)
    (entry,) = record["rounds"][0]["events"]  # one entry, replacing the outcome's own
    assert attempts == [ticket.reservation]  # asked once
    assert (entry["status"], entry["beat"], entry["recording"], entry["at"]) == ("discard_failed", "phrase", None, _iso(_at(1)))
    assert entry["reason"].startswith("OSError: [WinError 32]") and "<path>" in entry["reason"] and str(ticket.reservation.path) not in entry["reason"]
    assert "phrase" not in record["rounds"][0] and record["state"] == "awaiting_phrase"  # the beat is not taken
    assert feedback.recorded is False and feedback.next_sentence == (PAUSE_SENTENCE if row == "muted_at_the_reading" else NEXT_SENTENCES["awaiting_phrase"])
    assert any(
        record.levelno == logging.ERROR and ticket.reservation.recording_id in record.getMessage() and "could not be discarded" in record.getMessage()
        for record in caplog.records
    )  # D7's double fault is logged at ERROR
    live = world.service._beats.live
    assert live.ticket is None and live.record == record and live.active == _at(1)
    assert record["pauses"] == ([{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "complete_listen"}] if row == "muted_at_the_reading" else [])
    world.hearing.muted_agents.clear()
    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "listen"), BeatTicket)  # the lesson goes on


async def test_a_stale_ticket_whose_discard_raises_is_logged_and_still_answers_the_lesson_ended(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    await world.service.end(lesson_id)
    closed = _read_lesson(world, lesson_id)

    async def discard_fails(reservation: Any) -> Any:
        raise OSError("the volume went away")

    monkeypatch.setattr(world.store, "discard_uncommitted", discard_fails)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, _heard(ticket))

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    assert _read_lesson(world, lesson_id) == closed  # a closed lesson has no round to put the entry in
    assert any("could not be discarded" in record.getMessage() for record in caplog.records)


class _Flaky:
    """``store.write_lesson`` that fails while ``failing`` is set: raising ``error`` after the write has landed (``lands``) or not.
    ``on_fail`` runs at each failing call; ``failures`` counts them."""

    def __init__(self, world: World, monkeypatch: pytest.MonkeyPatch) -> None:
        self.real = world.store.write_lesson
        self.failing, self.lands, self.failures = False, False, 0
        self.error: type[BaseException] = OSError
        self.on_fail: Callable[[], None] | None = None
        monkeypatch.setattr(world.store, "write_lesson", self)

    async def __call__(self, lesson_id: str, data: dict[str, Any]) -> None:
        if not self.failing:
            return await self.real(lesson_id, data)
        self.failures += 1
        if self.on_fail is not None:
            self.on_fail()
        if self.lands:
            await self.real(lesson_id, data)
        raise self.error("the volume went away") if self.error is OSError else self.error()


@pytest.mark.parametrize("mute", ["off", "on_at_the_release"])
@pytest.mark.parametrize("recovery", ["first_write_only", "until_recovered"])
@pytest.mark.parametrize("failure", ["write_fails", "write_cancelled_before_it_landed", "write_cancelled_after_it_landed"])
async def test_a_failed_record_write_after_the_commit_releases_the_slot_keeps_the_file_and_says_the_beat_was_not_stored(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str, recovery: str, mute: str
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    before = _read_lesson(world, lesson_id)
    flaky = _Flaky(world, monkeypatch)
    flaky.error = OSError if failure == "write_fails" else asyncio.CancelledError
    flaky.lands = failure == "write_cancelled_after_it_landed"

    def on_fail() -> None:
        if recovery == "first_write_only":
            flaky.failing = False
        if mute == "on_at_the_release":
            world.hearing.muted_agents.add(AGENT)  # the Captain mutes while the write fails: the release reads the mute

    flaky.on_fail, flaky.failing = on_fail, True
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, item)  # the write TASK was cancelled, not the caller: it is not raised

    live = world.service._beats.live
    (meta,) = await _recordings_of(world, lesson_id)  # the sidecar is written, so the file is kept whatever became of the record
    assert meta.recording_id == ticket.reservation.recording_id and _wav_of(world, meta).is_file()
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # one commit and no discard
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()  # the slot is released, the lock is free
    assert feedback.recorded is True
    if failure == "write_cancelled_after_it_landed":  # memory follows what lesson.json holds: the beat is stored
        landed = _read_lesson(world, lesson_id)
        assert landed["state"] == "awaiting_attempt" and landed["rounds"][0]["phrase"]["recording"]["recording_id"] == meta.recording_id
        assert live.record == landed and feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)
        assert landed["pauses"] == [] and not live.muted_seen  # nothing took the slot back, so nothing read the mute
    else:
        assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {NEXT_SENTENCES['awaiting_phrase']}", recorded=True)
        assert live.record["state"] == "awaiting_phrase" and "phrase" not in live.record["rounds"][0]  # the state is unchanged
        assert any(
            record.levelno == logging.ERROR and meta.recording_id in record.getMessage() and "not stored" in record.getMessage()
            for record in caplog.records
        )  # an ERROR names the recording id
        pause = [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "complete_listen"}]  # A119: the completion's own name, not begin_beat's
        if mute == "on_at_the_release" and recovery == "first_write_only":  # the take-back's pause could be written
            assert _read_lesson(world, lesson_id)["pauses"] == pause and live.muted_seen
        else:  # nothing was written (or the pause could not be): the record is as last written and the mute is not acknowledged
            assert _read_lesson(world, lesson_id) == before == live.record and not live.muted_seen
    flaky.failing = False
    world.hearing.muted_agents.clear()
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)  # not busy


async def test_a_mute_the_release_read_but_could_not_write_is_recorded_by_the_next_call_that_reads_it(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    flaky.on_fail = lambda: world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(1)
    await _completed(world.service, ticket, _heard(ticket))
    assert flaky.failures >= 2 and _read_lesson(world, lesson_id)["pauses"] == []  # premise: the completion's and the pause's writes failed
    flaky.failing = False
    world.clock.now = _at(2)

    assert (await world.service.snapshot())["paused"] == PAUSED

    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(_at(2)), "beat": "phrase", "seen_by": "status"}]


@pytest.mark.parametrize("failure", [OSError, asyncio.CancelledError], ids=["write_fails", "write_cancelled"])
@pytest.mark.parametrize("held", ["captain_end", "expired"])
async def test_a_held_back_close_keeps_its_ticket_when_the_completions_record_cannot_be_written_and_the_bound_ends_the_lesson(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str, failure: type[BaseException]
) -> None:
    world.config.idle_minutes, world.config.max_minutes = 20, 10 if held == "expired" else 60
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(1)
    ticket = await _ticket(world.service)
    # A listen never holds a close back (only a play does, A88), so this state is built by hand: it is what complete_play will meet.
    beats = world.service._beats
    beats.live = dataclasses.replace(beats.live, closing=held)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing, flaky.error = True, failure
    before = _read_lesson(world, lesson_id)
    world.clock.now = _at(2)

    feedback = await _completed(world.service, ticket, _heard(ticket))

    live = beats.live
    assert flaky.failures >= 2 and (live.ticket, live.closing) == (ticket, held)  # kept: clearing the slot would lose the close
    assert _read_lesson(world, lesson_id) == before and feedback.recorded is True and feedback.next_sentence.startswith(LISTEN_NOT_STORED)
    assert _held(world) == set() and len(await _recordings_of(world, lesson_id)) == 1  # the file the commit kept stays
    flaky.failing = False
    world.clock.now = _at(21, 1)  # the beat began more than the idle minutes ago: abandoned

    assert await world.service.snapshot() is None

    ended_by, ended_at = ("captain", _at(21, 1)) if held == "captain_end" else ("expired", _at(10))
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", ended_by, _iso(ended_at))


class _Spy:
    """A stand-in for ``_LessonBeats._step`` that fails the calls ``failures`` names, in order, and passes the rest to the real one.
    ``asked`` is each build it was handed and ``seen_by`` the name each call was given."""

    def __init__(self, real: Any, failures: tuple[Any, ...] = ()) -> None:
        self.real, self.failures, self.asked, self.seen_by = real, failures, [], []

    async def __call__(self, build: Any, **kwargs: Any) -> Any:
        self.asked.append(build)
        self.seen_by.append(kwargs.get("seen_by"))
        if len(self.asked) <= len(self.failures):
            failure = self.failures[len(self.asked) - 1]
            if isinstance(failure, LessonRefusal):
                return failure
            raise failure("the step failed")
        return await self.real(build, **kwargs)


@pytest.mark.parametrize(
    ("failures", "asked", "cleared"),
    [
        ((RuntimeError,), 2, True),  # a first step that raises still runs the second
        ((asyncio.CancelledError,), 2, True),  # a first step whose owned write task was cancelled does too
        ((LessonRefusal("lesson_not_saved", "x"),), 2, True),  # and one that answered a refusal
        ((RuntimeError, asyncio.CancelledError), 2, False),  # both fail: nothing is raised, and the slot stays as it was
        ((LessonRefusal("lesson_not_saved", "x"), LessonRefusal("lesson_not_saved", "x")), 2, False),
        ((), 1, True),  # a first step that worked is the last
    ],
    ids=["first_raises", "first_cancelled", "first_refused", "both_fail", "both_refused", "first_works"],
)
async def test_release_is_the_two_steps_and_nothing_else_so_it_never_depends_on_a_step_answering(
    world: World, monkeypatch: pytest.MonkeyPatch, failures: tuple[Any, ...], asked: int, cleared: bool
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    ticket = await _ticket(world.service)
    spy = _Spy(world.service._beats._step, failures)

    assert await lesson_module._release(spy, ticket, seen_by="complete_listen") is None  # nothing is answered or raised, whatever the steps did

    assert len(spy.asked) == asked
    assert (world.service._beats.live.ticket is None) == cleared
    assert seen.discarded == [] and _held(world) == {ticket.reservation.recording_id}  # the release discards nothing: that is the caller's
    # A119 (L4b2b3a): the call that read the mute names itself, so the release takes it as an argument and has no default for it.
    assert list(inspect.signature(lesson_module._release).parameters) == ["step", "ticket", "seen_by"]
    assert inspect.signature(lesson_module._release).parameters["seen_by"].kind is inspect.Parameter.KEYWORD_ONLY
    assert inspect.signature(lesson_module._release).parameters["seen_by"].default is inspect.Parameter.empty
    assert [build.func for build in spy.asked] == [lesson_module._released, lesson_module._cleared][: len(spy.asked)]  # and in this order
    assert spy.asked[0].keywords == {"ticket": ticket, "seen_by": "complete_listen"}  # the take-back says who saw the mute
    assert spy.seen_by == ["complete_listen"] * len(spy.asked)  # and so does every step it runs, for the pause or the expiry it writes


async def test_a_give_back_whose_steps_both_fail_still_discards_the_reservation(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    ticket = await _ticket(world.service)
    spy = _Spy(world.service._beats._step, (RuntimeError, LessonRefusal("lesson_not_saved", "x")))

    await lesson_module._give_back(spy, world.store, ticket)

    assert len(spy.asked) == 2 and seen.discarded == [ticket.reservation] and _held(world) == set()


async def test_the_slot_a_release_clears_is_cleared_in_memory_alone_and_only_while_it_still_holds_that_ticket() -> None:
    reservation = Reservation("rec-20261201T030000Z-aaaaaaaa", LESSON_D, "captain_instrument", Path("rec-a.wav"))
    ticket = BeatTicket(LESSON_D, 1, "phrase", "listen", reservation)
    other = BeatTicket(LESSON_D, 1, "phrase", "listen", dataclasses.replace(reservation, recording_id="rec-20261201T030000Z-bbbbbbbb"))
    lesson = lesson_module._Open(LESSON_D, LessonMachine(LESSON_D, retention=False), {"lesson_id": LESSON_D}, started=10.0, active=123.0,
                                 muted_seen=True, ticket=ticket)
    clear = lesson_module._cleared

    assert clear(None, 500.0, False, ticket=ticket) is None  # nothing open
    assert clear(dataclasses.replace(lesson, ticket=None), 500.0, False, ticket=ticket) is None  # an empty slot
    assert clear(dataclasses.replace(lesson, ticket=other), 500.0, False, ticket=ticket) is None  # another ticket's
    assert clear(dataclasses.replace(lesson, closing="captain_end"), 500.0, False, ticket=ticket) is None  # a held-back close stays
    assert clear(dataclasses.replace(lesson, closing="expired"), 500.0, True, ticket=ticket) is None
    for muted in (False, True):
        move = clear(lesson, 500.0, muted, ticket=ticket)
        assert move == lesson_module._Move(dataclasses.replace(lesson, ticket=None), None, PAUSED if muted else None, announce=False)
        assert move.record is None  # memory only: nothing is written
        assert (move.after.muted_seen, move.after.active, move.after.record) == (True, 123.0, lesson.record)  # and nothing else moved


async def test_a_give_back_and_a_completion_that_could_not_be_written_release_the_slot_through_the_same_function(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    tree = ast.parse((SRC / "skills" / "violin" / "lesson.py").read_text(encoding="utf-8"))
    holders: dict[str, set[str]] = {"_released": set(), "_cleared": set()}
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(function):
                if isinstance(node, ast.Name) and node.id in holders:
                    holders[node.id].add(function.name)
    # L4b2b4 deleted the retention interim (A124), the one other builder of ``_released``: every give-back of a slot is ``_release``'s
    # again, so ``_released`` and ``_cleared`` are each named in that one function and the sequence of the two steps is written once.
    assert holders == {"_released": {"_release"}, "_cleared": {"_release"}}

    real_release, calls = lesson_module._release, []

    async def release(step: Any, ticket: BeatTicket, *, seen_by: str) -> None:  # A119: the call that read the mute names itself
        calls.append(("release", ticket, seen_by))
        await real_release(step, ticket, seen_by=seen_by)

    monkeypatch.setattr(lesson_module, "_release", release)
    await _start(world, retention_check=False)
    given_back = await _ticket(world.service)
    await lesson_module._give_back(world.service._beats._step, world.store, given_back)  # the path of a cancelled begin_beat
    unwritten = await _ticket(world.service)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    await _completed(world.service, unwritten, _heard(unwritten))  # the path of a completion whose record could not be written

    assert [(ticket, seen_by) for _, ticket, seen_by in calls] == [(given_back, "begin_beat"), (unwritten, "complete_listen")]  # A119


async def test_a_real_cancel_of_the_clean_up_task_while_its_discard_runs_ends_normally_with_the_reservation_discarded_once(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    await _start(world, retention_check=False)
    seen = _watch(world, monkeypatch)
    ticket = await _ticket(world.service)
    inside, go = threading.Event(), threading.Event()
    discard = world.store._files.discard

    def held_in_the_store(reservation: Any) -> Any:  # on the store's own thread, as the real discard is
        inside.set()
        assert go.wait(10)
        return discard(reservation)

    monkeypatch.setattr(world.store._files, "discard", held_in_the_store)
    try:
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            task = asyncio.create_task(lesson_module._give_back(world.service._beats._step, world.store, ticket))
            for _ in range(500):
                if inside.is_set():
                    break
                await asyncio.sleep(0.01)
            assert inside.is_set() and not task.done()  # premise: the clean-up is in the store's discard
            task.cancel()  # a real cancel of the task, as nothing but a test or a shutdown does
            await asyncio.sleep(0.01)
            go.set()
            await asyncio.wait_for(task, 5)  # it ends normally: the store finished the discard before it raised
    finally:
        go.set()  # the store's thread is never left waiting, whatever the assertions above found

    assert not task.cancelled() and task.exception() is None
    assert seen.discarded == [ticket.reservation] and _held(world) == set()  # discarded once, and the store holds nothing
    assert not ticket.reservation.path.exists() and not world.service._beats._lock.locked()
    assert world.service._beats.live.ticket is None  # the slot is clear
    assert any("clean-up" in record.getMessage() and ticket.reservation.recording_id in record.getMessage() for record in caplog.records)
    assert (await asyncio.wait_for(world.service.snapshot(), 5))["status"] == "open"


async def _awaiting(task: asyncio.Task[Any], settled: Callable[[], bool]) -> None:
    """Wait for ``settled`` while ``task`` is still not done: the task is parked where the test wants it."""
    for _ in range(500):
        if settled():
            break
        await asyncio.sleep(0.01)
    assert settled() and not task.done()  # premise


@pytest.mark.parametrize("where", ["the_lock_wait", "the_commit", "the_discard", "before_the_write", "a_failing_write", "after_the_write_landed", "the_publication"])
async def test_a_complete_listen_cancelled_at_each_await_still_runs_its_unit_whole_and_leaks_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    taken = where != "the_discard"  # the discard is parked on a listen that heard nothing
    item = _heard(ticket) if taken else listened("silence", recording=_reported(ticket))
    lock, announced = world.service._lock, len(world.events.sent)
    if where == "the_lock_wait":
        await lock.acquire()  # another change holds the lock
        reached, release = asyncio.Event(), asyncio.Event()
        release.set()
    elif where in ("the_commit", "the_discard"):
        reached, release = _park(monkeypatch, world.store, "commit" if where == "the_commit" else "discard_uncommitted")
    else:
        reached, release = _gate(
            world,
            monkeypatch,
            {"before_the_write": "before_the_lesson_json_write", "a_failing_write": "failing_lesson_json_write",
             "after_the_write_landed": "after_the_lesson_json_landed", "the_publication": "in_the_publication"}[where],
        )
    task = asyncio.create_task(_completed(world.service, ticket, item))
    if where == "the_lock_wait":
        await asyncio.sleep(0.05)  # the unit waits for the lock
        assert not task.done() and lock.locked()
        task.cancel()
        await asyncio.sleep(0.01)
        assert not task.done()  # the cancellation is raised once the unit is whole
        lock.release()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert task.cancelled()
    else:
        await _cancelled_while_parked(task, reached, release)

    landed = where != "a_failing_write"
    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    assert live.record == record  # memory is disk, whichever await it was cancelled at
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set()  # the slot is clean and no reservation leaks
    assert ("phrase" in record["rounds"][0]) is (landed and taken) and record["state"] == ("awaiting_attempt" if landed and taken else "awaiting_phrase")
    assert not lock.locked()
    assert (await asyncio.wait_for(world.service.snapshot(), 5))["status"] == "open"  # the lock is free
    if taken:  # the file is kept: its commit ran once, and nothing was discarded
        assert (seen.committed, seen.discarded) == ([ticket.reservation], []) and len(await _recordings_of(world, lesson_id)) == 1
    else:
        assert (seen.committed, seen.discarded) == ([], [ticket.reservation]) and await _recordings_of(world, lesson_id) == []
    new_events = world.events.sent[announced:]
    assert len(new_events) == (1 if landed and taken else 0)  # lesson_changed for a state that was written, and for nothing else
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)  # and the slot is free


async def test_a_complete_listen_cancelled_while_it_releases_the_slot_still_releases_it_and_then_raises(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    flaky.on_fail = lambda: world.hearing.muted_agents.add(AGENT)  # the release will read a mute and try to write its pause
    real_list, listed = world.store.list_recordings, []
    reached, release = asyncio.Event(), asyncio.Event()

    async def list_recordings(**kwargs: Any) -> Any:
        listed.append(None)
        if len(listed) == 2:  # the first is the completion's own write; the second is the release's pause being written
            reached.set()
            await release.wait()
        return await real_list(**kwargs)

    monkeypatch.setattr(world.store, "list_recordings", list_recordings)
    task = asyncio.create_task(_completed(world.service, ticket, item))
    await asyncio.wait_for(reached.wait(), 5)  # the completion's write has failed, and the release is under way
    assert flaky.failures == 1 and world.service._beats.live.ticket is ticket  # premise
    task.cancel()  # the caller is cancelled while it releases the slot
    await asyncio.sleep(0.01)
    assert not task.done()  # the release is finished first
    release.set()

    with pytest.raises(asyncio.CancelledError):
        await task

    flaky.failing = False
    live = world.service._beats.live
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set() and not world.service._beats._lock.locked()
    assert len(await _recordings_of(world, lesson_id)) == 1  # the committed file stays
    world.hearing.muted_agents.clear()
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


async def test_complete_listen_reads_the_mute_once_and_acts_on_that_reading_whatever_changes_during_its_store_work(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    first = await _ticket(world.service)
    item = _heard(first)
    world.hearing.reads.clear()
    await _completed(world.service, first, item)
    assert world.hearing.reads == [AGENT]  # one reading of the mute for the whole call: the expiry, the store work and the move share it
    # The mute arrives while the commit is in progress: the reading was unmuted, so the beat is taken and the file kept; the pause
    # is the next call's to record.
    second = await _ticket(world.service)
    item = _heard(second)
    reached, release = _park(monkeypatch, world.store, "commit")
    task = asyncio.create_task(_completed(world.service, second, item))
    await asyncio.wait_for(reached.wait(), 5)
    world.hearing.muted_agents.add(AGENT)
    release.set()
    feedback = await task
    record = _read_lesson(world, lesson_id)
    assert record["pauses"] == [] and feedback.recorded is True and record["rounds"][0]["phrase"]["recording"]["status"] == "kept"
    monkeypatch.undo()
    world.clock.now = _at(1)
    await world.service.snapshot()
    assert _read_lesson(world, lesson_id)["pauses"][0]["seen_by"] == "status"  # the next call that reads it records it


async def test_a_mute_that_lifts_during_the_discard_still_leaves_the_pause_the_reading_saw(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    world.hearing.muted_agents.add(AGENT)
    reached, release = _park(monkeypatch, world.store, "discard_uncommitted")
    task = asyncio.create_task(_completed(world.service, ticket, item))
    await asyncio.wait_for(reached.wait(), 5)
    world.hearing.muted_agents.clear()  # the Captain unmutes while the file is being discarded
    release.set()

    feedback = await task

    record = _read_lesson(world, lesson_id)
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False) and "phrase" not in record["rounds"][0]  # not a beat: it was muted when read
    assert record["pauses"] == [{"seen_at": NOW_ISO, "beat": "phrase", "seen_by": "complete_listen"}]
    assert await _recordings_of(world, lesson_id) == []


async def test_step_awaits_prepare_under_the_lock_after_the_expiry_with_the_one_mute_reading_and_hands_its_answer_to_build(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    beats = world.service._beats
    seen: list[Any] = []

    async def prepare(live: Any, muted: bool) -> str:
        seen.append(("prepare", live is not None and live.lesson_id, muted, beats._lock.locked(), _read_lesson(world, lesson_id)["status"]))
        return "what prepare answered"

    def build(live: Any, now: float, muted: bool, *, settled: str) -> None:
        seen.append(("build", live is not None, muted, settled))

    world.hearing.muted_agents.add(AGENT)
    world.hearing.reads.clear()
    first = await beats._step(build, prepare=prepare)
    assert seen == [("prepare", lesson_id, True, True, "open"), ("build", True, True, "what prepare answered")]
    assert world.hearing.reads == [AGENT]  # prepare added no reading of its own
    assert first.paused == PAUSED  # build made no move, so the step settled the mute prepare and build were given
    # The lazy expiry runs first: prepare finds the lesson closed, and the write that closed it is already on disk.
    seen.clear()
    world.hearing.muted_agents.clear()
    world.clock.now = _at(25)
    await beats._step(build, prepare=prepare)
    assert seen == [("prepare", False, False, True, "closed"), ("build", False, False, "what prepare answered")]
    assert _read_lesson(world, lesson_id)["ended_by"] == "expired"


async def test_a_step_without_prepare_calls_build_with_the_three_arguments_alone(world: World) -> None:
    await _start(world, retention_check=False)
    seen: list[Any] = []

    def build(live: Any, now: float, muted: bool) -> None:  # a build that takes no ``settled``: the other calls' builders
        seen.append((live is not None, now, muted))

    await world.service._beats._step(build)

    assert seen == [(True, world.clock.now, False)]


@pytest.mark.parametrize("row", ["taken", "nothing_heard"])
async def test_a_completion_of_the_live_ticket_resets_the_idle_clock_taken_or_not(world: World, row: str) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    world.clock.now = _at(1)
    ticket = await _ticket(world.service)
    assert world.service._beats.live.active == _at(1)  # premise: the beat began at minute 1
    world.clock.now = _at(15)

    await _completed(world.service, ticket, _heard(ticket) if row == "taken" else listened("silence", recording=_reported(ticket)))

    assert world.service._beats.live.active == _at(15)  # the completion moved it, not the beat's start
    world.clock.now = _at(34, 59)  # without the completion the lesson ran out at minute 21; the idle minutes now run to minute 35
    assert (await world.service.snapshot())["status"] == "open"
    world.clock.now = _at(35, 1)
    assert await world.service.snapshot() is None
    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(35))


async def test_he_repeats_the_phrase_and_each_earlier_capture_is_kept_in_one_flat_earlier_list(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    tickets = []
    for number in range(3):
        ticket = await _ticket(world.service)
        assert ticket.beat == "phrase" and ticket.round == 1  # the first listen, and each repeat of it, is the phrase beat
        feedback = await _completed(world.service, ticket, _heard(ticket, "two_phrases" if number == 0 else "open_a"))
        assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)
        tickets.append(ticket)

    record = _read_lesson(world, lesson_id)
    phrase = record["rounds"][0]["phrase"]
    ids = [ticket.reservation.recording_id for ticket in tickets]
    assert record["state"] == "awaiting_attempt" and len(await _recordings_of(world, lesson_id)) == 3  # every capture is kept
    assert (phrase["recording"]["recording_id"], phrase["repeats"], phrase["extra_phrases"]) == (ids[2], 2, 0)
    assert [earlier["recording"]["recording_id"] for earlier in phrase["earlier"]] == ids[:2]  # oldest first, flat
    assert [earlier["recording"]["status"] for earlier in phrase["earlier"]] == ["kept", "kept"]
    assert all(not {"earlier", "repeats", "extra_phrases"} & set(earlier) for earlier in phrase["earlier"])
    assert len(world.events.of(EventType.LESSON_CHANGED)) == 4  # the start, and one for each beat taken


async def test_a_listen_that_heard_two_phrases_stores_the_first_and_counts_the_rest(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = _heard(ticket, "two_phrases")
    assert len(item.phrases) == 2  # premise: S1's own segmentation heard two phrases

    await _completed(world.service, ticket, item)

    phrase = _read_lesson(world, lesson_id)["rounds"][0]["phrase"]
    assert phrase["extra_phrases"] == 1
    assert [note["note"] for note in phrase["heard"]] == [note.note for note in item.phrases[0].notes]  # the first phrase's notes only


@pytest.mark.parametrize("state", ["awaiting_model", "awaiting_retry"])
async def test_the_model_beat_is_a_listen_too_and_a_repeat_of_the_correction_replaces_it(world: World, state: str) -> None:
    lesson_id = await _lesson_in(world, state)
    ticket = await _ticket(world.service)
    assert (ticket.beat, ticket.round) == ("model", 1)  # the listen of both states is the model beat
    feedback = await _completed(world.service, ticket, _heard(ticket))
    record = _read_lesson(world, lesson_id)
    model = record["rounds"][0]["model"]
    assert (model["recording"]["recording_id"], model["repeats"], model["earlier"]) == (ticket.reservation.recording_id, 0, [])
    assert record["state"] == "awaiting_retry" and feedback.next_sentence == NEXT_SENTENCES["awaiting_retry"] and "phrase" not in record["rounds"][0]
    # L4b2b3a (A128): a model block always carries ``attempt_vs_model``, and ``None`` when the round holds no attempt notes, as here:
    # ``_lesson_in`` builds the state by hand, so there is no attempt block to measure.
    assert "attempt_vs_model" in model and model["attempt_vs_model"] is None
    sidecar = _sidecar_of(world, (await _recordings_of(world, lesson_id))[0])
    assert (sidecar["beat"], sidecar["round"]) == ("model", 1)

    again = await _ticket(world.service)
    await _completed(world.service, again, _heard(again))  # he repeats the correction

    model = _read_lesson(world, lesson_id)["rounds"][0]["model"]
    assert (model["recording"]["recording_id"], model["repeats"]) == (again.reservation.recording_id, 1)
    assert [earlier["recording"]["recording_id"] for earlier in model["earlier"]] == [ticket.reservation.recording_id]
    assert _read_lesson(world, lesson_id)["state"] == "awaiting_retry"


EARLIER_CREW_TOLD = (
    "An earlier crew's Ezri had 1 lesson on 'Twinkle, phrase 1', the last on 2026-11-28. Those are records of an earlier crew, not your "
    "memories; this is your first lesson on it. "
)
PHRASE_KEY = phrase_key_of(START_ARGS["phrase_label"])  # the key a lesson started with START_ARGS is on: "twinkle-phrase-1"


async def test_the_first_lesson_on_a_phrase_only_an_earlier_crew_had_is_told_until_the_first_beat_is_stored(world: World) -> None:
    await _lesson(world, LESSON_B, timeline_id=EARLIER_TIMELINE, phrase_key=PHRASE_KEY)  # an earlier crew's lesson on the phrase, and none of this crew's
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    assert _read_lesson(world, lesson_id)["start_check"]["earlier_crews"]["lessons"] == 1  # premise
    world.hearing.muted_agents.add(AGENT)

    paused = await world.service.observe_muted(AGENT, THREAD)  # observe_muted's block carries it too, before any beat is stored

    assert paused == LessonFeedback(EARLIER_CREW_TOLD + PAUSE_SENTENCE, recorded=False)
    world.hearing.muted_agents.clear()
    first = await _ticket(world.service)
    told = await _completed(world.service, first, _heard(first))  # the block that stores the first beat still carries it
    assert told == LessonFeedback(EARLIER_CREW_TOLD + NEXT_SENTENCES["awaiting_attempt"], recorded=True)
    second = await _ticket(world.service)
    untold = await _completed(world.service, second, _heard(second))  # the next one does not: the first beat is stored
    assert untold == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)
    assert await world.service.observe_muted(AGENT, THREAD) is not None
    world.hearing.muted_agents.add(AGENT)
    assert await world.service.observe_muted(AGENT, THREAD) == LessonFeedback(PAUSE_SENTENCE, recorded=False)  # nor does observe_muted's
    assert not _CAPABILITY_GAP_RE.search(told.next_sentence)


async def test_a_failed_first_listen_still_carries_the_earlier_crew_sentence_because_no_beat_is_stored_yet(world: World) -> None:
    await _lesson(world, LESSON_B, timeline_id=EARLIER_TIMELINE, phrase_key=PHRASE_KEY)
    await _start(world, retention_check=False)
    ticket = await _ticket(world.service)

    nothing = await _completed(world.service, ticket, listened("silence", recording=_reported(ticket)))

    assert nothing == LessonFeedback(EARLIER_CREW_TOLD + NEXT_SENTENCES["awaiting_phrase"], recorded=False)


async def test_a_lesson_with_a_previous_lesson_of_this_crew_is_not_told_of_an_earlier_one(world: World) -> None:
    await _lesson(world, LESSON_B, timeline_id=EARLIER_TIMELINE, phrase_key=PHRASE_KEY)
    await _lesson(world, LESSON_C, timeline_id=TIMELINE, phrase_key=PHRASE_KEY)  # this crew has had a lesson on the phrase too
    await _start(world, retention_check=False)
    ticket = await _ticket(world.service)

    told = await _completed(world.service, ticket, _heard(ticket))

    assert told == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)


async def test_a_stored_beat_round_trips_through_parse_and_render_and_the_record_never_holds_a_path(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first, "two_phrases"), floor=FloorGrant("capture", AGENT, "lease_timed_out", True))
    second = await _ticket(world.service)
    await _completed(world.service, second, listened(recording=RecordingFailed("write_failed", f"no room at {second.reservation.path}")))
    await (await _ticket_nothing(world))  # a failure too

    record = _read_lesson(world, lesson_id)
    entry = world.records.published[-1]["content"]
    assert parse_lesson(render_lesson(record, tz=UTC_MINUS_7)) == record  # the record round trips through the entry's own format
    assert entry == render_lesson(record, tz=UTC_MINUS_7) and parse_lesson(entry) == record
    text = json.dumps(record) + entry
    assert not re.search(r"[A-Za-z]:\\|lesson-recordings|\.wav|[\\/]rec-", text) and str(world.root) not in text  # never a path
    assert record["rounds"][0]["phrase"]["earlier"][0]["floor"] == {"tts": "lease_timed_out", "tts_started_during": True}  # kept with it
    assert record["rounds"][0]["phrase"]["floor"] is None and record["rounds"][0]["phrase"]["recording"]["status"] == "not_kept"
    assert "| 1 |" in entry  # and the table of rounds still renders over a round that holds a phrase


async def _ticket_nothing(world: World) -> Any:
    ticket = await _ticket(world.service)
    return _completed(world.service, ticket, listened("silence", recording=_reported(ticket)))


async def test_a_grant_the_real_floor_gave_is_read_at_completion_so_a_speech_start_during_the_hold_is_recorded(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    floor = AudioFloor(tts_wait_s=0.0)
    async with floor.hold("capture", agent_id=AGENT) as grant:
        item = _heard(ticket)
        floor.tts_started(utterance_id="u-1", agent_id=AGENT, expected_s=2.0)  # her voice began while he played
    assert (grant.tts, grant.tts_started_during) == ("no_signal", True)  # premise: the floor set it, so it is read after the hold (A97)

    await _completed(world.service, ticket, item, floor=grant)

    assert _read_lesson(world, lesson_id)["rounds"][0]["phrase"]["floor"] == {"tts": "no_signal", "tts_started_during": True}


async def test_no_grant_records_a_null_floor(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)

    await _completed(world.service, ticket, _heard(ticket))  # FloorBusy and a call with no floor pass none

    phrase = _read_lesson(world, lesson_id)["rounds"][0]["phrase"]
    assert "floor" in phrase and phrase["floor"] is None


@pytest.mark.parametrize("next_write", ["a_repeat_beat", "a_failed_listen", "a_pause"])
async def test_a_removal_that_arrives_while_the_lesson_is_live_survives_the_next_write(world: World, next_write: str) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first))
    (meta,) = await _recordings_of(world, lesson_id)
    assert await world.service.remove_recordings([meta.recording_id]) == {meta.recording_id: "removed"}  # the Captain deletes it, mid-lesson
    held = world.service._beats.live.record["rounds"][0]["phrase"]["recording"]
    assert _read_lesson(world, lesson_id)["rounds"][0]["phrase"]["recording"]["status"] == "removed"  # premise: the history side marked the file
    assert held["status"] == "kept"  # premise: and the open lesson's own record has not heard of it: the next write would undo it
    world.clock.now = _at(1)

    if next_write == "a_repeat_beat":
        again = await _ticket(world.service)
        await _completed(world.service, again, _heard(again))
    elif next_write == "a_failed_listen":
        again = await _ticket(world.service)
        await _completed(world.service, again, listened("silence", recording=_reported(again)))
    else:
        world.hearing.muted_agents.add(AGENT)
        await world.service.snapshot()

    record = _read_lesson(world, lesson_id)
    old = record["rounds"][0]["phrase"]["earlier"][0]["recording"] if next_write == "a_repeat_beat" else record["rounds"][0]["phrase"]["recording"]
    assert (old["status"], old["removed_by_captain_at"], old["removed_note"]) == ("removed", NOW_ISO, f"removed by the Captain on {NOW_LOCAL_DATE}")
    assert (old["kind"], old["seconds"], old["sha256"]) == (meta.kind, meta.seconds, meta.sha256)  # the figures stay
    live = world.service._beats.live
    assert live.record == record  # the refreshed record is the one that is held
    assert parse_lesson(world.records.published[-1]["content"]) == record  # and the one the entry is rendered from
    if next_write == "a_repeat_beat":
        assert record["rounds"][0]["phrase"]["recording"]["status"] == "kept"  # the new capture is not marked
        assert world.events.sent[-1][1] == lesson_changed_payload(record)


async def test_a_removal_marks_the_take_records_the_refreshed_lesson_names_once_and_a_failed_mark_is_logged_not_raised(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    attempt = await _commit(world, lesson_id, "attempt", "agent_synth")
    path, ref = _take_path(lesson_id, "a"), recording_ref(attempt)
    world.records.entries[path] = pr._render(_take_record("take-attempt", ref, _measured("one_wrong_note", "phrase", lesson_id), lesson_id))
    beats = world.service._beats
    record = copy.deepcopy(beats.live.record)  # no take refs exist until slice 3: a round that names its take is built by hand, in memory only
    record["rounds"][0]["attempt"] = {"take_id": "take-attempt", "record": path, "notes": [], "recording": ref}
    beats.live = dataclasses.replace(beats.live, record=record)
    await world.service.remove_recordings([attempt.recording_id])
    marks = lambda: [entry for entry in world.records.published if entry["path"] == path]  # noqa: E731
    assert _record_of(world.records.entries[path])["recording"]["status"] == "kept" and marks() == []  # premise: lesson.json named no take

    ticket = await _ticket(world.service)
    await _completed(world.service, ticket, listened("silence", recording=_reported(ticket)))  # any write reapplies the removal

    assert _record_of(world.records.entries[path])["recording"] == {
        **ref, "status": "removed", "removed_by_captain_at": NOW_ISO, "removed_note": f"removed by the Captain on {NOW_LOCAL_DATE}",
    }
    assert _read_lesson(world, lesson_id)["rounds"][0]["attempt"]["recording"]["status"] == "removed" and len(marks()) == 1
    again = await _ticket(world.service)
    await _completed(world.service, again, listened("silence", recording=_reported(again)))
    assert len(marks()) == 1  # the take is marked when the lesson record changes, not at every write
    # A mark that fails is logged and never raised, and the write stands.
    record = copy.deepcopy(beats.live.record)
    record["rounds"][0]["attempt"]["recording"] = {**ref, "status": "kept", "removed_by_captain_at": None, "removed_note": None}
    beats.live = dataclasses.replace(beats.live, record=record)
    takes = world.parts["practice_records"]

    async def refuse(*args: Any, **kwargs: Any) -> bool:
        raise RuntimeError("the records store is down")

    monkeypatch.setattr(takes, "mark_recording_removed", refuse)
    third = await _ticket(world.service)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        await _completed(world.service, third, listened("silence", recording=_reported(third)))
    assert any("could not be marked as removed" in entry.getMessage() and attempt.recording_id in entry.getMessage() for entry in caplog.records)
    assert _read_lesson(world, lesson_id)["rounds"][0]["attempt"]["recording"]["status"] == "removed"


async def test_a_store_that_cannot_be_listed_is_a_warning_and_the_write_goes_ahead_and_the_next_one_reapplies_the_removal(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first))
    (meta,) = await _recordings_of(world, lesson_id)
    await world.service.remove_recordings([meta.recording_id])
    real_list = world.store.list_recordings

    async def unlistable(**kwargs: Any) -> Any:
        raise OSError("the directory is locked")

    monkeypatch.setattr(world.store, "list_recordings", unlistable)
    again = await _ticket(world.service)
    with caplog.at_level(logging.WARNING, logger=LOGGER):
        feedback = await _completed(world.service, again, _heard(again))

    assert feedback.recorded is True and _read_lesson(world, lesson_id)["state"] == "awaiting_attempt"  # the beat is stored all the same
    assert any(record.levelno == logging.WARNING and lesson_id in record.getMessage() and "could not be listed" in record.getMessage() for record in caplog.records)
    assert _read_lesson(world, lesson_id)["rounds"][0]["phrase"]["earlier"][0]["recording"]["status"] == "kept"  # written as it was held
    monkeypatch.setattr(world.store, "list_recordings", real_list)
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(1)
    await world.service.snapshot()  # a later write refreshes: the sidecar's tombstone is the authority
    assert _read_lesson(world, lesson_id)["rounds"][0]["phrase"]["earlier"][0]["recording"]["status"] == "removed"


async def test_a_write_task_cancelled_after_its_write_landed_follows_the_refreshed_record_it_wrote(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first))
    (meta,) = await _recordings_of(world, lesson_id)
    await world.service.remove_recordings([meta.recording_id])  # the open lesson's record is behind the file's tombstone
    flaky = _Flaky(world, monkeypatch)
    flaky.failing, flaky.lands, flaky.error = True, True, asyncio.CancelledError
    again = await _ticket(world.service)
    world.clock.now = _at(1)

    feedback = await _completed(world.service, again, _heard(again))  # the write lands, and then its task is cancelled

    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    assert record["rounds"][0]["phrase"]["earlier"][0]["recording"]["status"] == "removed"  # premise: what landed was refreshed
    assert live.record == record and (live.ticket, live.closing) == (None, None)  # memory follows what lesson.json holds, the refreshed record
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)


async def test_the_shapes_the_hxi_reads_do_not_change_after_a_beat_a_failure_or_a_pause(world: World) -> None:
    await _start(world, retention_check=False)
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first))
    second = await _ticket(world.service)
    await _completed(world.service, second, listened(status="timeout"))
    world.hearing.muted_agents.add(AGENT)
    third_muted = await world.service.snapshot()

    snapshot = await world.service.snapshot()

    assert _hxi_problems(snapshot) == [] and _hxi_problems(third_muted) == []  # the snapshot's field rules hold
    assert list(snapshot) == ["lesson_id", "agent_id", "thread_id", "timeline_id", "phrase_key", "status", "state", "round", "paused",
                              "records_audio", "ended_by", "phrase_label", "started_at", "last_measured"]
    assert snapshot["last_measured"] is None and snapshot["state"] == "awaiting_attempt"  # the figures are the later slices'
    for _, payload in world.events.sent:
        assert _hxi_problems(payload, snapshot=False) == []
        assert list(payload) == ["lesson_id", "agent_id", "thread_id", "timeline_id", "phrase_key", "status", "state", "round", "paused",
                                 "records_audio", "ended_by"]


def test_the_facade_and_the_beats_side_take_the_same_complete_listen_arguments() -> None:
    for owner in (LessonService, lesson_module._LessonBeats):
        signature = inspect.signature(owner.complete_listen)
        assert inspect.iscoroutinefunction(owner.complete_listen)
        assert list(signature.parameters) == ["self", "ticket", "outcome", "phrases", "result", "floor"]  # A97's names
        kinds = {name: parameter.kind for name, parameter in signature.parameters.items()}
        assert kinds["ticket"] is inspect.Parameter.POSITIONAL_OR_KEYWORD
        assert {kinds[name] for name in ("outcome", "phrases", "result", "floor")} == {inspect.Parameter.KEYWORD_ONLY}
        assert signature.parameters["floor"].default is None and signature.parameters["outcome"].default is inspect.Parameter.empty


async def test_complete_listen_takes_only_the_ticket_of_a_listen_and_touches_nothing_otherwise(world: World) -> None:
    await _lesson_in(world, "awaiting_attempt")
    play = await world.service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(play, BeatTicket) and play.kind == "play"  # premise
    before = _tree(world.root)

    for bad in (play, "not a ticket", None):
        with pytest.raises(ValueError):
            await world.service.complete_listen(bad, outcome=None, phrases=(), result=None)  # type: ignore[arg-type]

    assert world.service._beats.live.ticket is play and _tree(world.root) == before  # nothing was completed or discarded


@pytest.mark.parametrize("failure", [OSError("the volume went away at C:\\Users\\Captain\\rec.wav"), asyncio.CancelledError()], ids=["commit_raises", "commit_task_cancelled"])
async def test_a_commit_that_fails_or_is_cancelled_still_discards_the_reservation_once(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: BaseException
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = _heard(ticket)

    async def commit(*args: Any, **kwargs: Any) -> Any:
        raise failure

    monkeypatch.setattr(world.store, "commit", commit)
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, item)  # a cancelled task of the store's is not the caller's cancellation

    record = _read_lesson(world, lesson_id)
    assert seen.discarded == [ticket.reservation] and _held(world) == set() and not ticket.reservation.path.exists()  # discarded, once
    assert await _recordings_of(world, lesson_id) == [] and feedback.recorded is False
    live = world.service._beats.live
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()
    if isinstance(failure, OSError):  # the commit failed: the beat stands, with a not_kept ref that carries the (scrubbed) reason
        ref = record["rounds"][0]["phrase"]["recording"]
        assert record["state"] == "awaiting_attempt" and ref["status"] == "not_kept" and ref["reason"] == "the volume went away at <path>"
        assert feedback.next_sentence == NEXT_SENTENCES["awaiting_attempt"]
    else:  # the unit was cancelled before it wrote anything: the beat was not stored, and the answer says so
        assert record["state"] == "awaiting_phrase" and "phrase" not in record["rounds"][0]
        assert feedback.next_sentence == f"{LISTEN_NOT_STORED} {NEXT_SENTENCES['awaiting_phrase']}"
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


async def test_a_discard_whose_task_is_cancelled_releases_the_slot_and_asks_the_store_no_second_time(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watch(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = listened("silence", recording=_reported(ticket))
    discard = world.store.discard_uncommitted

    async def discard_then_cancelled(reservation: Any) -> Any:
        await discard(reservation)  # the store finishes its work, as it does before it raises a caller's cancellation
        raise asyncio.CancelledError

    monkeypatch.setattr(world.store, "discard_uncommitted", discard_then_cancelled)

    feedback = await _completed(world.service, ticket, item)

    assert seen.discarded == [ticket.reservation] and _held(world) == set() and not ticket.reservation.path.exists()  # once
    live = world.service._beats.live
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()
    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {NEXT_SENTENCES['awaiting_phrase']}", recorded=False)
    assert _read_lesson(world, lesson_id)["rounds"][0]["events"] == []  # the unit was cancelled before it wrote its entry


async def test_an_error_in_the_unit_still_releases_the_slot_and_keeps_the_committed_file_and_is_raised(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("a bug in a builder")

    monkeypatch.setattr(lesson_module.lesson_beats, "listen_block", broken)
    with pytest.raises(RuntimeError, match="a bug in a builder"):
        await _completed(world.service, ticket, _heard(ticket))

    live = world.service._beats.live
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()  # the slot is free, the lock released
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # the commit stands; nothing is asked twice
    assert len(await _recordings_of(world, lesson_id)) == 1 and _read_lesson(world, lesson_id)["state"] == "awaiting_phrase"
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5), BeatTicket)


async def test_a_call_that_was_already_cancelled_when_it_completes_its_ticket_is_answered_and_then_ends_cancelled(world: World) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    ticket.reservation.path.write_bytes(b"half a capture")  # what a cancelled listen leaves
    answers: list[LessonFeedback] = []

    async def hook() -> None:  # A51 and A85: the tool's cancelled path completes its ticket and re-raises
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            answers.append(await world.service.complete_listen(ticket, outcome=ListenOutcome("cancelled"), phrases=(), result=None))
            raise

    task = asyncio.create_task(hook())
    await asyncio.sleep(0.01)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    assert answers == [LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=False)]  # the cancellation it was handling is not its own
    record = _read_lesson(world, lesson_id)
    assert [event["status"] for event in record["rounds"][0]["events"]] == ["cancelled"] and not ticket.reservation.path.exists()
    assert world.service._beats.live.ticket is None and _held(world) == set()


async def test_a_lesson_that_runs_out_during_the_listen_closes_at_once_and_the_completion_discards_and_says_so(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    world.config.max_minutes = 10
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(9)
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    world.hearing.muted_agents.add(AGENT)  # and the Captain has muted hearing when the completion finds the lesson over
    world.clock.now = _at(10, 30)

    feedback = await _completed(world.service, ticket, item)

    record = _read_lesson(world, lesson_id)
    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and world.service._beats.live is None
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "expired", _iso(_at(10)))  # at its deadline
    assert record["pauses"] == [{"seen_at": _iso(_at(10, 30)), "beat": "phrase", "seen_by": "complete_listen"}]  # the call that saw the mute
    assert "phrase" not in record["rounds"][0] and (seen.committed, seen.discarded) == ([], [ticket.reservation]) and _held(world) == set()


async def test_a_stale_completion_settles_the_mute_of_the_lesson_that_is_live_and_names_complete_listen(world: World) -> None:
    first_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    await world.service.end(first_id)
    world.clock.now = _at(3)
    second_id = (await _start(world, retention_check=False))["lesson_id"]
    world.hearing.muted_agents.add(AGENT)
    before = _read_lesson(world, second_id)
    world.clock.now = _at(4)

    feedback = await _completed(world.service, ticket, item)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    after = _read_lesson(world, second_id)
    assert after["pauses"] == [{"seen_at": _iso(_at(4)), "beat": "phrase", "seen_by": "complete_listen"}]  # the mute it read is settled
    assert {key: value for key, value in after.items() if key != "pauses"} == {key: value for key, value in before.items() if key != "pauses"}
    assert world.service._beats.live.active == _at(3)  # and a stale completion is no activity


async def test_a_mute_the_lesson_already_recorded_is_not_recorded_again_and_an_unmute_the_completion_saw_makes_the_next_mute_new(
    world: World,
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(1)
    await world.service.snapshot()  # a status read sees the mute first
    assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "status"}]
    world.clock.now = _at(2)

    feedback = await _completed(world.service, ticket, listened(status="muted"))  # still muted when the completion reads it

    record = _read_lesson(world, lesson_id)
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False)
    assert [pause["seen_by"] for pause in record["pauses"]] == ["status"]  # one entry per first observation of a mute
    assert [event["status"] for event in record["rounds"][0]["events"]] == ["muted_while_listening"]
    again = await world.service.begin_beat(AGENT, THREAD, "listen")
    assert isinstance(again, LessonRefusal) and again.code == "hearing_muted"  # premise: still muted: nothing begins
    world.hearing.muted_agents.clear()
    third = await _ticket(world.service)
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(3)
    await world.service.snapshot()  # the second mute of the lesson, seen while the third beat is out
    assert [pause["seen_by"] for pause in _read_lesson(world, lesson_id)["pauses"]] == ["status", "status"]
    world.hearing.muted_agents.clear()
    world.clock.now = _at(4)

    await _completed(world.service, third, _heard(third))  # it reads the unmute: the lesson no longer holds a mute as seen

    assert world.service._beats.live.muted_seen is False
    world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(5)
    await world.service.snapshot()
    assert [pause["seen_at"] for pause in _read_lesson(world, lesson_id)["pauses"]] == [_iso(_at(1)), _iso(_at(3)), _iso(_at(5))]


async def test_the_take_records_a_refresh_names_are_marked_after_the_write_and_only_when_it_changed_the_record(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    attempt = await _commit(world, lesson_id, "attempt", "agent_synth")
    path, ref = _take_path(lesson_id, "a"), recording_ref(attempt)
    world.records.entries[path] = pr._render(_take_record("take-attempt", ref, _measured("one_wrong_note", "phrase", lesson_id), lesson_id))
    beats = world.service._beats
    record = copy.deepcopy(beats.live.record)
    record["rounds"][0]["attempt"] = {"take_id": "take-attempt", "record": path, "notes": [], "recording": ref}  # by hand: no take refs exist yet
    beats.live = dataclasses.replace(beats.live, record=record)
    await world.service.remove_recordings([attempt.recording_id])
    takes, calls = world.parts["practice_records"], []
    mark = takes.mark_recording_removed

    async def watched_mark(record_path: str, recording_id: str, **kwargs: Any) -> bool:
        calls.append((record_path, recording_id, _read_lesson(world, lesson_id)["rounds"][0]["attempt"]["recording"]["status"]))
        return await mark(record_path, recording_id, **kwargs)

    monkeypatch.setattr(takes, "mark_recording_removed", watched_mark)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    failed = await _ticket(world.service)
    await _completed(world.service, failed, listened("silence", recording=_reported(failed)))  # the write fails: nothing may be marked
    assert calls == [] and flaky.failures >= 1
    flaky.failing = False

    ticket = await _ticket(world.service)
    await _completed(world.service, ticket, listened("silence", recording=_reported(ticket)))
    again = await _ticket(world.service)
    await _completed(world.service, again, listened("silence", recording=_reported(again)))  # the record no longer changes: no second mark

    assert calls == [(path, attempt.recording_id, "removed")]  # once, and after lesson.json held the removal


async def test_a_completion_whose_lesson_ran_out_but_whose_expiry_cannot_be_written_discards_its_file_and_leaves_the_lesson_open(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    world.config.max_minutes = 10
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(9)
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    world.clock.now = _at(10, 30)  # the lesson ran out during the listen, and its closing record cannot be written

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, item)  # the store work never ran: the expiry comes before it

    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {NEXT_SENTENCES['awaiting_phrase']}", recorded=False)
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set()) and not ticket.reservation.path.exists()
    assert _read_lesson(world, lesson_id)["status"] == "open"  # nothing was written; every call retries the expiry (A74(f))
    assert any(ticket.reservation.recording_id in record.getMessage() and "not stored" in record.getMessage() for record in caplog.records)
    flaky.failing = False

    assert await world.service.snapshot() is None  # the next call closes it

    assert (_read_lesson(world, lesson_id)["ended_by"], _read_lesson(world, lesson_id)["ended_at"]) == ("expired", _iso(_at(10)))
    assert await _recordings_of(world, lesson_id) == []


async def test_a_reservation_the_store_work_never_reached_is_discarded_even_when_the_lesson_has_ended_by_then(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    world.config.max_minutes = 10
    world.clock.now = _at(10, 30)  # the expiry's write fails, so the unit ends before the store work ...
    real_step, ended = world.service._beats._step, []

    async def end_in_between(build: Any, **kwargs: Any) -> Any:
        answer = await real_step(build, **kwargs)
        if not ended and kwargs.get("prepare") is not None:
            ended.append(None)
            flaky.failing = False
            world.config.max_minutes = 90
            await world.service.end(lesson_id)  # ... and the Captain's End closes the lesson before the clean-up looks at the slot
        return answer

    monkeypatch.setattr(world.service._beats, "_step", end_in_between)

    feedback = await _completed(world.service, ticket, item)

    assert ended and world.service._beats.live is None and _read_lesson(world, lesson_id)["ended_by"] == "captain"
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set()) and not ticket.reservation.path.exists()
    assert feedback.recorded is False


# -- L4b2b3a: the model beat measures her attempt (A110, A114, A116, A128), the snapshot's last figure (A122) -----------------------------

METHOD_TEXT = "probos.audio.hearing.compare v1"
MEASURED_NOTE_TEXT = "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error."
ATTEMPT_RIGHT = ((69, 0.0, 0.5), (71, 0.5, 0.5))  # the two notes of the ``slurred`` track (A4 then B4), played as heard
ATTEMPT_WRONG = ((69, 0.0, 0.5), (72, 0.5, 0.5))  # her second note is a semitone high


def _attempt_of(lesson_id: str, *notes: tuple[int, float, float]) -> dict[str, Any]:
    """An attempt block as ``complete_play`` (L4b2b3b) will store it: its notes are what the listen of the model measures."""
    return {
        "take_id": "take-attempt", "record": _take_path(lesson_id, "a"),
        "notes": [{"pitch": pitch, "start_s": start, "dur_s": dur} for pitch, start, dur in notes], "measured": None, "recording": None,
    }


def _place(world: World, round_: int = 1, **blocks: Any) -> None:
    """Hand-place blocks in a round of the open lesson, in memory only: no beat of hers stores an attempt or a retry until L4b2b3b,
    so a round that holds one is built by hand, and the next write of the lesson puts it on disk."""
    beats = world.service._beats
    record = copy.deepcopy(beats.live.record)
    next(item for item in record["rounds"] if item["round"] == round_).update(blocks)
    beats.live = dataclasses.replace(beats.live, record=record)


def _expected_figures(lesson_id: str, model: HeardPhrase, played: tuple[tuple[int, float, float], ...], *, listen_id: str = "listen-1") -> dict[str, Any]:
    """What S1's comparison and ``progress.lesson_stats`` make of a heard phrase and what she played, asked directly and not through
    ``lesson_beats``: the block section 5 describes."""
    notes = [SimpleNamespace(pitch=pitch, start_s=start, dur_s=dur) for pitch, start, dur in played]
    comparison = compare_attempt(model, notes).as_record()
    return {
        "against": {"lesson_id": lesson_id, "round": 1, "beat": "model", "listen_id": listen_id},
        "method": METHOD_TEXT, "comparison": comparison, "stats": lesson_stats(model.notes, notes, comparison), "note": MEASURED_NOTE_TEXT,
    }


def _spy_on_measure(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    """Every call of ``lesson_beats.measure``, which then does what it does."""
    calls: list[tuple[Any, ...]] = []
    real = lesson_module.lesson_beats.measure

    def spy(*args: Any, **kwargs: Any) -> Any:
        calls.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(lesson_module.lesson_beats, "measure", spy)
    return calls


@pytest.mark.parametrize("state", ["awaiting_model", "awaiting_retry"])
async def test_the_listen_of_the_model_measures_her_attempt_against_it_stores_the_figure_and_answers_it(
    world: World, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    lesson_id = await _lesson_in(world, state)
    _place(world, attempt=_attempt_of(lesson_id, *ATTEMPT_WRONG))
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    assert (ticket.beat, ticket.round) == ("model", 1)  # premise
    item = _heard(ticket, "slurred")
    announced, reads = len(world.events.sent), len(world.hearing.reads)

    feedback = await _completed(world.service, ticket, item)

    record = _read_lesson(world, lesson_id)
    model = record["rounds"][0]["model"]
    expected = _expected_figures(lesson_id, item.phrases[0], ATTEMPT_WRONG)
    assert (expected["stats"]["wrong_notes"], expected["stats"]["note_errors"]) == (1, 1)  # premise: her second note is wrong
    assert model["attempt_vs_model"] == expected and list(model)[-1] == "attempt_vs_model"  # S1's own figures, last in the block
    assert model["attempt_vs_model"]["against"]["listen_id"] == model["listen_id"] == "listen-1"
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_retry"], recorded=True, measured=expected)
    result = feedback.as_result()
    assert result["measured"] == expected and result["measured"]["note"] == MEASURED_NOTE_TEXT  # the whole block, its note included
    assert list(result) == ["next", "records_audio", "recorded", "recording_note", "measured"]
    assert record["state"] == "awaiting_retry" and (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())
    assert len(world.hearing.reads) - reads == 1  # one reading of the mute for the call: measuring makes no second one
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]
    assert parse_lesson(world.records.published[-1]["content"]) == record  # the entry is rendered from the record with the figure in it
    snapshot = await world.service.snapshot()
    assert snapshot["last_measured"] == {"round": 1, "beat": "model", "stats": expected["stats"]} and _hxi_problems(snapshot) == []  # A122
    moved = await world.service.next_round(lesson_id)  # round 2 opens with no figure of its own: the newest round that has one is round 1's
    assert moved["round"] == 2 and moved["last_measured"] == snapshot["last_measured"] and _hxi_problems(moved) == []


async def test_the_model_beat_measures_her_attempt_against_the_first_phrase_the_listen_heard_and_no_other(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    attempt = ((69, 0.0, 0.5),)  # the A4 of the first phrase; the second phrase is a B4
    _place(world, attempt=_attempt_of(lesson_id, *attempt))
    ticket = await _ticket(world.service)
    item = _heard(ticket, "two_phrases")
    assert len(item.phrases) == 2  # premise: S1's own segmentation heard two phrases
    first, second = (_expected_figures(lesson_id, phrase, attempt) for phrase in item.phrases)
    assert first != second  # premise: the two phrases measure her attempt differently, so the one chosen shows

    feedback = await _completed(world.service, ticket, item)

    model = _read_lesson(world, lesson_id)["rounds"][0]["model"]
    assert model["extra_phrases"] == 1
    assert [note["note"] for note in model["heard"]] == [note.note for note in item.phrases[0].notes]  # the phrase that is stored
    assert model["attempt_vs_model"] == first != second  # the one that is stored is the one measured
    assert feedback.measured == first


@pytest.mark.parametrize("attempt", ["no_attempt_block", "attempt_without_notes", "attempt_with_no_note"])
async def test_a_model_beat_in_a_round_with_no_attempt_notes_stores_none_and_answers_no_figure(
    world: World, monkeypatch: pytest.MonkeyPatch, attempt: str
) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    if attempt != "no_attempt_block":
        block = _attempt_of(lesson_id)  # an attempt block whose notes are an empty list
        if attempt == "attempt_without_notes":
            del block["notes"]
        _place(world, attempt=block)
    calls = _spy_on_measure(monkeypatch)
    ticket = await _ticket(world.service)

    feedback = await _completed(world.service, ticket, _heard(ticket, "slurred"))

    record = _read_lesson(world, lesson_id)
    assert "attempt_vs_model" in record["rounds"][0]["model"] and record["rounds"][0]["model"]["attempt_vs_model"] is None  # A128
    assert record["state"] == "awaiting_retry" and calls == []  # the beat is stored, and nothing was compared
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_retry"], recorded=True) and feedback.measured is None
    assert "measured" not in feedback.as_result()  # the block is what it was before the field existed
    snapshot = await world.service.snapshot()
    assert snapshot["last_measured"] is None and _hxi_problems(snapshot) == []


async def test_the_phrase_beat_measures_nothing_whatever_her_attempt_holds(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")  # a listen here is he repeating the phrase
    _place(world, attempt=_attempt_of(lesson_id, *ATTEMPT_RIGHT))
    calls = _spy_on_measure(monkeypatch)
    ticket = await _ticket(world.service)
    assert ticket.beat == "phrase"  # premise

    feedback = await _completed(world.service, ticket, _heard(ticket, "slurred"))

    phrase = _read_lesson(world, lesson_id)["rounds"][0]["phrase"]
    assert "attempt_vs_model" not in phrase and calls == []
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True) and feedback.measured is None


async def test_a_repeat_of_the_correction_measures_again_and_keeps_the_earlier_figure_with_the_capture_it_belongs_to(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    _place(world, attempt=_attempt_of(lesson_id, *ATTEMPT_WRONG))
    first = await _ticket(world.service)
    await _completed(world.service, first, _heard(first, "slurred"))
    figure = _read_lesson(world, lesson_id)["rounds"][0]["model"]["attempt_vs_model"]
    again = await _ticket(world.service)
    item = _heard(again, "rebowed")  # he plays the correction again, and this time S1 hears four notes of it

    feedback = await _completed(world.service, again, item)

    model = _read_lesson(world, lesson_id)["rounds"][0]["model"]
    expected = _expected_figures(lesson_id, item.phrases[0], ATTEMPT_WRONG)
    assert (figure["stats"]["n_model"], expected["stats"]["n_model"]) == (2, 4) and expected != figure  # premise: not the same measurement
    assert model["attempt_vs_model"] == expected and feedback.measured == expected  # the capture that stands is the one measured
    assert (model["repeats"], [earlier["attempt_vs_model"] for earlier in model["earlier"]]) == (1, [figure])
    assert (await world.service.snapshot())["last_measured"]["stats"] == expected["stats"]


@pytest.mark.parametrize("how", ["measure_raises", "an_attempt_note_lacks_a_figure"])
async def test_a_measurement_that_raises_is_an_error_and_the_beat_stands_without_its_figure(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, how: str
) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    block = _attempt_of(lesson_id, *ATTEMPT_RIGHT)
    if how == "an_attempt_note_lacks_a_figure":
        del block["notes"][1]["dur_s"]  # the stored note cannot be rebuilt: the real code raises
    else:
        def refuse(*args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("the comparison failed")

        monkeypatch.setattr(lesson_module.lesson_beats, "measure", refuse)
    _place(world, attempt=block)
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        feedback = await _completed(world.service, ticket, _heard(ticket, "slurred"))

    record = _read_lesson(world, lesson_id)
    assert record["state"] == "awaiting_retry" and record["rounds"][0]["model"]["attempt_vs_model"] is None  # the beat is stored all the same
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_retry"], recorded=True)  # its file is kept, and there is no figure to carry
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())
    errors = [entry for entry in caplog.records if entry.name == LOGGER and entry.levelno == logging.ERROR and "could not be measured" in entry.getMessage()]
    assert len(errors) == 1 and lesson_id in errors[0].getMessage() and errors[0].exc_info is not None
    assert world.events.of(EventType.LESSON_CHANGED)[-1]["state"] == "awaiting_retry"  # and it was announced as any beat taken is


async def test_a_mute_at_the_reading_or_a_stale_ticket_means_no_measurement_and_no_figure(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    _place(world, attempt=_attempt_of(lesson_id, *ATTEMPT_RIGHT))
    calls = _spy_on_measure(monkeypatch)
    muted = await _ticket(world.service)
    item = _heard(muted, "slurred")
    world.hearing.muted_agents.add(AGENT)  # the Captain mutes after the capture and before the lesson reads the mute

    feedback = await _completed(world.service, muted, item)

    record = _read_lesson(world, lesson_id)
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False) and feedback.measured is None
    assert "model" not in record["rounds"][0] and record["state"] == "awaiting_model" and calls == []
    world.hearing.muted_agents.clear()
    stale = await _ticket(world.service)
    stale_item = _heard(stale, "slurred")
    await world.service.end(lesson_id)  # his End closes the lesson mid-listen: the ticket is not the live slot's

    stale_feedback = await _completed(world.service, stale, stale_item)

    assert stale_feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and stale_feedback.measured is None and calls == []


@pytest.mark.parametrize("row", ["worker_write_failure", "double_fault"])
async def test_a_beat_taken_whose_file_is_not_kept_is_still_measured_and_a_double_fault_has_no_figure(
    world: World, monkeypatch: pytest.MonkeyPatch, row: str
) -> None:
    lesson_id = await _lesson_in(world, "awaiting_model")
    _place(world, attempt=_attempt_of(lesson_id, *ATTEMPT_WRONG))
    ticket = await _ticket(world.service)
    item = listened("slurred", recording=RecordingFailed("write_failed", "no space left"))  # a beat that stands, whose file cannot be kept
    if row == "double_fault":
        async def discard_fails(reservation: Any) -> Any:
            raise OSError("the volume went away")

        monkeypatch.setattr(world.store, "discard_uncommitted", discard_fails)

    feedback = await _completed(world.service, ticket, item)

    record = _read_lesson(world, lesson_id)
    if row == "worker_write_failure":
        expected = _expected_figures(lesson_id, item.phrases[0], ATTEMPT_WRONG)
        assert record["rounds"][0]["model"]["recording"]["status"] == "not_kept" and record["rounds"][0]["model"]["attempt_vs_model"] == expected
        assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_retry"], recorded=False, measured=expected)
    else:  # the beat is not taken: an event, no block, and no figure for a beat that was not stored
        assert "model" not in record["rounds"][0] and record["rounds"][0]["events"][0]["status"] == "discard_failed"
        assert feedback.measured is None and feedback.recorded is False and record["state"] == "awaiting_model"


async def test_the_store_work_is_beat_agnostic_a_play_commits_under_its_own_label_and_source_and_is_measured_once(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_attempt")
    beats = world.service._beats

    async def a_play_ticket() -> BeatTicket:
        beats.live = dataclasses.replace(beats.live, ticket=None)  # the slot of the beat before is free again (memory only)
        ticket = await world.service.begin_beat(AGENT, THREAD, "play")
        assert isinstance(ticket, BeatTicket) and (ticket.beat, ticket.kind) == ("attempt", "play")  # premise
        _write_wav(ticket.reservation.path)  # the worker wrote its file
        return ticket

    ticket = await a_play_ticket()
    source = {"instrument": "SWAM Violin 3", "state_sha256": "ab" * 32, "take_id": "take-1"}
    live, given, figures = beats.live, [], {"stats": {"note_errors": 0}}

    def measure(record: dict[str, Any]) -> dict[str, Any]:
        given.append(record)
        return figures

    settled = lesson_module._Settled()
    await lesson_module._keep_or_discard(
        live, False, recordings=world.store, ticket=ticket, taken=True, unkept=None, label="Ezri, playing a synthesizer voice",
        source=source, measure=measure, tz=UTC_MINUS_7, into=settled,
    )

    (meta,) = await _recordings_of(world, lesson_id)
    sidecar = _sidecar_of(world, meta)
    assert (sidecar["label"], sidecar["source"], sidecar["kind"], sidecar["beat"]) == ("Ezri, playing a synthesizer voice", source, "agent_synth", "attempt")
    assert (settled.committed, settled.done, settled.measured, settled.stale, settled.muted) == (True, True, figures, False, False)
    assert settled.ref == recording_ref(meta, tz=UTC_MINUS_7) and settled.record is live.record and given == [live.record]  # the record found
    # A beat that is not taken, one muted at the reading and a ticket the slot no longer holds measure nothing and keep nothing.
    for taken, muted, stale in ((False, False, False), (True, True, False), (True, False, True)):
        other = await a_play_ticket()
        current = dataclasses.replace(beats.live, ticket=None) if stale else beats.live
        into = lesson_module._Settled()
        await lesson_module._keep_or_discard(
            current, muted, recordings=world.store, ticket=other, taken=taken, unkept=None, label="x", source={}, measure=measure,
            tz=None, into=into,
        )
        assert (into.committed, into.done, into.measured, into.stale, into.ref) == (False, True, None, stale, None)
        assert given == [live.record] and not other.reservation.path.exists()  # the one measure was the taken, unmuted, live beat's
    assert len(await _recordings_of(world, lesson_id)) == 1


# -- L4b2b3a: the verdict refresh (A62, A75, A106, A121) --------------------------------------------------------------------------------


def _pending_verdict(world: World, round_: int, which: str, shows: str | None) -> str:
    """A round of the open lesson, in memory, whose retry take wrote the record ``which`` and whose verdict is still pending, with that
    take record in Ship's Records showing ``shows`` (``None``: it has no entry). Answers the record's path."""
    lesson_id = world.service._beats.live.lesson_id
    if shows is not None:
        path, text = _take_entry_with(lesson_id, which, shows)
        world.records.entries[path] = text
    take = {"take_id": f"take-{which}"}
    _place(world, round_, retry={**take, "record": _take_path(lesson_id, which)}, verdict={**take, "status": "pending"})
    return _take_path(lesson_id, which)


def _asking(world: World, monkeypatch: pytest.MonkeyPatch, *, raises: str | None = None) -> list[str]:
    """Every record the lesson service asks the take records' service the verdict of; the one at ``raises`` fails instead."""
    takes, asked = world.parts["practice_records"], []
    real = takes.verdict_status

    async def asking(record_path: str) -> Any:
        asked.append(record_path)
        if record_path == raises:
            raise RuntimeError("the records store is down")
        return await real(record_path)

    monkeypatch.setattr(takes, "verdict_status", asking)
    return asked


async def test_a_write_refreshes_each_pending_verdict_from_its_take_record_and_one_not_bound_is_never_turned_into_none(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    for _ in range(6):
        assert isinstance(await world.service.next_round(lesson_id), dict)  # rounds 1 to 6 are closed by the Captain, round 7 is open
    shows = {1: "bound", 2: "none", 3: "pending", 4: None, 5: "bound"}  # round 5's read raises: its entry is never reached
    paths = {number: _pending_verdict(world, number, "abcde"[number - 1], shows[number]) for number in shows}
    _place(world, 6, retry={"take_id": "take-f", "record": _take_path(lesson_id, "f")}, verdict={"take_id": "take-f", "status": "bound"})
    path, text = _take_entry_with(lesson_id, "f", "pending")
    world.records.entries[path] = text  # it shows pending, but the lesson's verdict is bound already: it is not asked
    _place(world, 7, verdict={"take_id": "take-g", "status": "pending"})  # no retry yet, so nothing to ask
    asked = _asking(world, monkeypatch, raises=paths[5])
    sources: list[dict[str, Any]] = []
    real_payload = lesson_module.lesson_changed_payload

    def payload(record: Any, **kwargs: Any) -> Any:
        sources.append(copy.deepcopy(record))
        return real_payload(record, **kwargs)

    monkeypatch.setattr(lesson_module, "lesson_changed_payload", payload)
    ticket = await _ticket(world.service)
    assert asked == []  # premise: a beat that begins writes nothing, so reads nothing

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        await _completed(world.service, ticket, _heard(ticket))

    record = _read_lesson(world, lesson_id)
    assert [item.get("verdict") for item in record["rounds"]] == [
        {"take_id": "take-a", "status": "bound"},
        {"take_id": "take-b", "status": "none"},  # the take record's own answer: no Captain message in its window
        {"take_id": "take-c", "status": "pending"},
        {"take_id": "take-d", "status": "pending"},  # no entry to read: the last known status stays
        {"take_id": "take-e", "status": "pending"},  # a read that raised: so does this one
        {"take_id": "take-f", "status": "bound"},
        {"take_id": "take-g", "status": "pending"},
    ]
    assert asked == [paths[number] for number in range(1, 6)]  # once for each pending verdict that has a retry record
    live = world.service._beats.live
    assert live.record == record and record["state"] == "awaiting_attempt"  # memory holds the record that was written
    assert parse_lesson(world.records.published[-1]["content"]) == record  # and the entry is rendered from it
    assert sources[-1] == record  # and lesson_changed was announced from it
    rows = [line for line in world.records.published[-1]["content"].splitlines() if line.startswith("| 1 |") or line.startswith("| 2 |")]
    assert [row.split("|")[-2].strip() for row in rows] == ["bound", "none"]  # the table shows the refreshed statuses
    warned = [entry for entry in caplog.records if entry.name == LOGGER and entry.levelno >= logging.WARNING and "take record" in entry.getMessage()]
    assert [entry.levelno for entry in warned] == [logging.WARNING] and lesson_id in warned[0].getMessage() and "round 5" in warned[0].getMessage()


async def test_a_write_asks_only_a_pending_verdict_and_one_already_bound_or_none_is_never_asked_again(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    for _ in range(3):
        assert isinstance(await world.service.next_round(lesson_id), dict)  # rounds 1 to 3 are closed by the Captain, round 4 is open
    reason = "not bound in its window"
    held = {1: {"take_id": "take-a", "status": "pending"}, 2: {"take_id": "take-b", "status": "bound"}, 3: {"take_id": "take-c", "status": "none", "reason": reason}}
    for number, verdict in held.items():
        which = "abc"[number - 1]
        _place(world, number, retry={"take_id": f"take-{which}", "record": _take_path(lesson_id, which)}, verdict=verdict)
    answers = {_take_path(lesson_id, "a"): "bound", _take_path(lesson_id, "b"): "none", _take_path(lesson_id, "c"): "bound"}  # each would change a verdict
    asked: list[str] = []

    async def asking(record_path: str) -> Any:
        asked.append(record_path)
        return answers[record_path]

    monkeypatch.setattr(world.parts["practice_records"], "verdict_status", asking)
    ticket = await _ticket(world.service)
    assert asked == []  # premise: a beat that begins writes nothing, so reads nothing

    await _completed(world.service, ticket, _heard(ticket))

    assert asked == [_take_path(lesson_id, "a")]  # the pending verdict only: once
    expected = [{"take_id": "take-a", "status": "bound"}, held[2], held[3]]
    assert [item["verdict"] for item in world.service._beats.live.record["rounds"][:3]] == expected  # in memory
    assert [item["verdict"] for item in _read_lesson(world, lesson_id)["rounds"][:3]] == expected  # and on disk, the reason kept


@pytest.mark.parametrize("closing", ["captain_end", "expired"])
@pytest.mark.parametrize("shows", ["bound", "none", "pending", None])
async def test_the_write_that_ends_a_lesson_refreshes_its_pending_verdict_and_one_not_bound_stays_pending(
    world: World, monkeypatch: pytest.MonkeyPatch, closing: str, shows: str | None
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    path = _pending_verdict(world, 1, "a", shows)
    asked = _asking(world, monkeypatch)
    if closing == "captain_end":
        world.clock.now = _at(1)
        assert (await world.service.end(lesson_id))["status"] == "closed"
    else:
        world.clock.now = _at(25)  # past the idle minutes
        assert await world.service.snapshot() is None  # the call that finds it run out closes it

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"]) == ("closed", "captain" if closing == "captain_end" else "expired")
    # The take record is the authority, and the stated limit of A62: a verdict of the last round is bound only when a later take is
    # requested, usually after the lesson ended, so the record keeps ``pending`` (never ``none``: only a restart loses a verdict).
    assert record["rounds"][0]["verdict"] == {"take_id": "take-a", "status": shows or "pending"}
    assert asked == [path] and world.service._beats.live is None


async def test_a_removal_that_rewrites_a_lesson_record_refreshes_the_pending_verdicts_it_carries(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = await _lesson(world, LESSON_C), await _lesson(world, LESSON_B)  # each: a verdict pending and a take record that shows bound
    path, text = _take_entry_with(LESSON_B, "b", "pending")
    world.records.entries[path] = text  # but the second's take record shows pending
    asked = _asking(world, monkeypatch)

    outcomes = await world.service.remove_recordings([first.metas["model"].recording_id, second.metas["model"].recording_id])

    assert set(outcomes.values()) == {"removed"}
    assert _read_lesson(world, LESSON_C)["rounds"][0]["verdict"] == {"take_id": "take-retry", "status": "bound"}
    assert _read_lesson(world, LESSON_B)["rounds"][0]["verdict"] == {"take_id": "take-retry", "status": "pending"}  # not turned into none
    assert sorted(asked) == sorted([_take_path(LESSON_C, "b"), _take_path(LESSON_B, "b")])  # once for each record it rewrote
    entries = {entry["path"]: entry["content"] for entry in world.records.published if entry["path"].startswith("creative/Ezri/music-lesson-")}
    assert parse_lesson(entries[f"creative/Ezri/music-{LESSON_C}.md"]) == _read_lesson(world, LESSON_C)  # the entry holds what lesson.json does


async def test_a_write_task_cancelled_after_its_write_landed_follows_the_record_it_wrote_with_its_verdicts_refreshed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    _pending_verdict(world, 1, "a", "bound")
    flaky = _Flaky(world, monkeypatch)
    flaky.failing, flaky.lands, flaky.error = True, True, asyncio.CancelledError
    ticket = await _ticket(world.service)
    world.clock.now = _at(1)

    feedback = await _completed(world.service, ticket, _heard(ticket))  # the write lands, and then its task is cancelled

    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    assert record["rounds"][0]["verdict"] == {"take_id": "take-a", "status": "bound"}  # premise: what landed was refreshed
    assert live.record == record and (live.ticket, live.closing) == (None, None)  # memory follows what lesson.json holds, the refreshed record
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_attempt"], recorded=True)


@pytest.mark.parametrize("who", ["the_task_and_its_caller", "the_task_alone"])
async def test_a_write_cancelled_while_the_verdicts_are_read_writes_nothing_and_leaves_memory_as_it_was(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, who: str
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    _pending_verdict(world, 1, "a", "bound")
    world.hearing.muted_agents.add(AGENT)  # the change that is parked is the pause a status read records
    world.clock.now = _at(1)
    disk, live, written = copy.deepcopy(_disk(world)), world.service._beats.live, _written(world)
    reached, release = _park(monkeypatch, world.parts["practice_records"], "verdict_status")
    task = asyncio.create_task(world.service.snapshot())
    await asyncio.wait_for(reached.wait(), 5)  # the write is in its verdict read, before anything is written
    unit = await _the_write_task()

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        if who == "the_task_and_its_caller":
            task.cancel()
        unit.cancel()
        release.set()
        await asyncio.wait({task}, timeout=5)
    monkeypatch.undo()

    assert task.done() and task.cancelled()  # the caller raises the cancellation although nobody cancelled it, as A73 says
    assert len(_incomplete_lines(caplog)) == 1
    assert _written(world) == written and _disk(world) == disk  # nothing was written, announced or published
    assert world.service._beats.live is live and not live.muted_seen  # and memory is exactly as it was: nothing was held
    assert (await asyncio.wait_for(world.service.end("lesson-20261201T030000Z-00000000"), 5)).code == "lesson_not_found"  # the lock is free
    snapshot = await world.service.snapshot()  # the same change goes through whole when it is asked again
    assert snapshot["paused"] == PAUSED
    record = _read_lesson(world, lesson_id)
    assert [pause["seen_by"] for pause in record["pauses"]] == ["status"] and record["rounds"][0]["verdict"]["status"] == "bound"


async def test_a_completions_write_cancelled_while_the_verdicts_are_read_is_a_failed_write_not_a_stored_beat(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    _pending_verdict(world, 1, "a", "bound")
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    item = _heard(ticket)
    disk, written = copy.deepcopy(_disk(world)), _written(world)
    reached, release = _park(monkeypatch, world.parts["practice_records"], "verdict_status")
    task = asyncio.create_task(_completed(world.service, ticket, item))
    await asyncio.wait_for(reached.wait(), 5)
    unit = await _the_write_task()

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        unit.cancel()  # the write task alone: its caller is not cancelled, so the completion answers
        release.set()
        feedback = await asyncio.wait_for(task, 5)

    live = world.service._beats.live
    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {NEXT_SENTENCES['awaiting_phrase']}", recorded=True)  # the file the commit kept stays
    assert _disk(world) == disk and "phrase" not in live.record["rounds"][0] and live.record["state"] == "awaiting_phrase"
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()  # the slot is released, the lock is free
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set()) and len(await _recordings_of(world, lesson_id)) == 1
    assert _written(world)[1:] == written[1:] and _incomplete_lines(caplog)  # nothing was published or announced; the cancelled write is logged


# -- L4b2b3a: the release names the call that saw the mute (A119), the answer of a completion whose lesson is over (A120) --------------


@pytest.mark.parametrize("mute", [False, True], ids=["unmuted", "muted_meanwhile"])
async def test_a_failed_completions_release_that_ends_the_lesson_names_the_completion_in_its_pause_and_the_answer_says_not_stored(
    world: World, monkeypatch: pytest.MonkeyPatch, mute: bool
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    beats = world.service._beats
    # A listen never holds a close back (only a play does, A88), so this state is built by hand: it is what complete_play will meet.
    beats.live = dataclasses.replace(beats.live, closing="captain_end")
    flaky = _Flaky(world, monkeypatch)

    def recover() -> None:
        flaky.failing = False  # only the completion's own write fails
        if mute:
            world.hearing.muted_agents.add(AGENT)  # and the Captain mutes meanwhile: the release reads the mute afresh

    flaky.on_fail, flaky.failing = recover, True
    world.clock.now = _at(1)

    feedback = await _completed(world.service, ticket, _heard(ticket))

    record = _read_lesson(world, lesson_id)
    assert flaky.failures == 1 and beats.live is None  # the held-back close ended the lesson when the slot was given back
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "captain", _iso(_at(1)))
    assert record["pauses"] == ([{"seen_at": _iso(_at(1)), "beat": "phrase", "seen_by": "complete_listen"}] if mute else [])  # A119, A109
    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {CLOSED_SENTENCE}", recorded=True)  # A120: not stored, and the lesson is over
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # the file the commit kept stays
    assert "phrase" not in record["rounds"][0] and len(await _recordings_of(world, lesson_id)) == 1


async def test_the_answer_of_a_completion_never_borrows_the_next_sentence_of_another_lesson_that_began_meanwhile(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    beats = world.service._beats
    beats.live = dataclasses.replace(beats.live, closing="captain_end")
    flaky = _Flaky(world, monkeypatch)
    flaky.on_fail, flaky.failing = lambda: setattr(flaky, "failing", False), True  # the completion's write fails once: its slot is released
    real_unstored, began = lesson_module._unstored, []

    async def unstored_then_another_lesson(*args: Any, **kwargs: Any) -> None:
        await real_unstored(*args, **kwargs)
        began.append(await world.service.start(**START_ARGS))  # another lesson begins before the answer is built

    monkeypatch.setattr(lesson_module, "_unstored", unstored_then_another_lesson)
    world.clock.now = _at(1)

    feedback = await _completed(world.service, ticket, _heard(ticket))

    assert isinstance(began[0], dict) and began[0]["lesson_id"] != lesson_id and beats.live.lesson_id == began[0]["lesson_id"]  # premise
    assert _read_lesson(world, lesson_id)["ended_by"] == "captain"
    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {CLOSED_SENTENCE}", recorded=True)  # hers is over: not the other lesson's sentence


def test_a_feedback_says_the_beat_was_not_stored_whenever_it_was_not_stored_and_names_a_lesson_that_is_not_hers_closed() -> None:
    reservation = Reservation("rec-20261201T030000Z-aaaaaaaa", LESSON_D, "captain_instrument", Path("rec-a.wav"))
    ticket = BeatTicket(LESSON_D, 1, "phrase", "listen", reservation)
    mine = lesson_module._Open(LESSON_D, LessonMachine(LESSON_D, retention=False), {"lesson_id": LESSON_D}, started=10.0, active=123.0)
    other = lesson_module._Open(LESSON_C, LessonMachine(LESSON_C, retention=False), {"lesson_id": LESSON_C}, started=10.0, active=123.0)
    figures = {"stats": {"note_errors": 1}}
    feedback = lesson_module._feedback_of
    ready = NEXT_SENTENCES["awaiting_phrase"]  # what her own lesson would say it waits for

    def settled(**over: Any) -> Any:
        return lesson_module._Settled(committed=True, measured=figures, **over)

    for live, sentence in ((mine, ready), (None, CLOSED_SENTENCE), (other, CLOSED_SENTENCE)):
        assert feedback(settled(), live, ticket, stored=True) == LessonFeedback(sentence, recorded=True, measured=figures)
        assert feedback(settled(), live, ticket, stored=False) == LessonFeedback(f"{LISTEN_NOT_STORED} {sentence}", recorded=True, measured=figures)
    assert feedback(settled(muted=True), mine, ticket, stored=True).next_sentence == PAUSE_SENTENCE  # the mute at the reading, in her lesson
    assert feedback(settled(muted=True), other, ticket, stored=True).next_sentence == CLOSED_SENTENCE  # and never in another's
    # A ticket that was stale answers that the lesson ended, with nothing recorded and nothing measured, and is not a failed write.
    assert feedback(lesson_module._Settled(stale=True), mine, ticket, stored=True) == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    assert feedback(lesson_module._Settled(stale=True), None, ticket, stored=True) == LessonFeedback(CLOSED_SENTENCE, recorded=False)
    assert feedback(lesson_module._Settled(), mine, ticket, stored=True) == LessonFeedback(ready, recorded=False)  # nothing committed, nothing measured


# -- L4b2b3b1: one skeleton for a completion, which takes a plan (A113); a retry completes its round (A112); the play beat's pieces ----------


@pytest.mark.parametrize("ticket_is", ["live", "stale"])
@pytest.mark.parametrize("derivation", ["the_predicate", "the_unkept_reason"])
async def test_a_derivation_of_the_plan_that_raises_is_covered_by_the_clean_up_and_then_reaches_the_caller(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, derivation: str, ticket_is: str
) -> None:
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    seen = _watched(world, monkeypatch)
    ticket = await _ticket(world.service)
    if ticket_is == "stale":
        assert (await world.service.end(lesson_id))["status"] == "closed"  # his End closes the lesson mid-listen: the slot no longer holds it
    before = (_read_lesson(world, lesson_id), _written(world))  # taken before the worker writes its file: that file is what a discard removes
    item = _heard(ticket)  # the worker wrote its file at the reserved path, and S1 heard a phrase
    assert _held(world) == {ticket.reservation.recording_id} and ticket.reservation.path.is_file()  # premise: what a leak would leave behind

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("a bug in what the plan derives")

    if derivation == "the_predicate":
        monkeypatch.setattr(lesson_module.lesson_beats, "listen_event", broken)  # ``taken``, read at ``muted=False`` before the step
    else:
        monkeypatch.setattr(lesson_module, "_unkept_reason", broken)
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        with pytest.raises(RuntimeError, match="what the plan derives"):
            await _completed(world.service, ticket, item)

    beats = world.service._beats
    assert not beats._lock.locked() and (beats.live is None or (beats.live.ticket, beats.live.closing) == (None, None))  # the lock and the slot are free
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())  # discarded once, and never committed
    assert not ticket.reservation.path.exists() and await _recordings_of(world, lesson_id) == []
    assert (_read_lesson(world, lesson_id), _written(world)) == before  # nothing was written, published or announced
    errors = [entry for entry in caplog.records if entry.levelno == logging.ERROR and ticket.reservation.recording_id in entry.getMessage()]
    assert bool(errors) is (ticket_is == "live")  # a ticket still in the slot is released, and an ERROR names the recording it did not store
    monkeypatch.undo()
    if ticket_is == "live":
        again = await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen"), 5)
        assert isinstance(again, BeatTicket)  # the next beat is not busy
        await _completed(world.service, again, _heard(again))
        assert _read_lesson(world, lesson_id)["state"] == "awaiting_attempt"  # and the lesson goes on from where it was


def test_a_completion_is_cleaned_up_by_one_skeleton_that_takes_a_plan_and_a_listen_has_none_of_its_own() -> None:
    tree = ast.parse((SRC / "skills" / "violin" / "lesson.py").read_text(encoding="utf-8"))

    def holders(name: str, scanned: ast.AST) -> set[str]:
        """The functions of ``scanned`` that use ``name``, as a name or as an attribute."""
        return {
            function.name
            for function in ast.walk(scanned)
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef))
            and any(
                (isinstance(node, ast.Name) and node.id == name) or (isinstance(node, ast.Attribute) and node.attr == name)
                for node in ast.walk(function)
            )
        }

    sample = ast.parse("async def f(self):\n    try:\n        await g()\n    finally:\n        await _unstored(self._step)\n        self.h.cancelling()\n")
    assert holders("_unstored", sample) == {"f"} and holders("cancelling", sample) == {"f"}  # premise: the scan finds a use of each form
    assert holders("_unstored", tree) == {"_settle_beat"}  # the clean-up of a completion is written once
    assert holders("cancelling", tree) == {"_settle_beat"}  # and so is the count that tells the caller's cancellation from the task's
    # L4b2b3b2: ``complete_play`` is the second completion through the one skeleton, with a plan of its own.
    assert holders("_settle_beat", tree) == {"complete_listen", "complete_play"}
    assert holders("_listen_plan", tree) == {"complete_listen"} and holders("_play_plan", tree) == {"complete_play"}
    beats = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "_LessonBeats")
    for name in ("complete_listen", "complete_play"):
        completion = next(node for node in beats.body if isinstance(node, ast.AsyncFunctionDef) and node.name == name)
        assert not any(isinstance(node, ast.Try) for node in ast.walk(completion)), name  # moved, not copied: no try of its own
    assert {"_listen_plan", "_play_plan"} <= {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}  # module functions, as _begin_unit is
    signature = inspect.signature(lesson_module._LessonBeats._settle_beat)
    assert list(signature.parameters) == ["self", "ticket", "plan", "settled", "seen_by"] and inspect.iscoroutinefunction(lesson_module._LessonBeats._settle_beat)
    assert not any(parameter.kind is inspect.Parameter.KEYWORD_ONLY for parameter in signature.parameters.values())  # called as A113 writes it


def _round_record(*rounds: dict[str, Any]) -> dict[str, Any]:
    return {
        "rounds": list(rounds), "pauses": [], "retention": None, "state": "awaiting_retry", "status": "open", "ended_by": None, "ended_at": None,
        "summary": {"rounds_completed": 0, "first_attempt": None, "best_retry": None},
    }


def _open_round(number: int, **over: Any) -> dict[str, Any]:
    return {"round": number, "started_at": "t1", "ended_at": None, "completed": None, "closed_by": None, "events": [], **over}


def test_a_retry_completes_its_round_and_the_summary_counts_it() -> None:
    machine = LessonMachine(LESSON_C, retention=False)
    for kind in ("listen_ok", "play_ok", "listen_ok"):
        assert isinstance(machine.apply(Event(kind)), Transition)  # premise: she waits to play the correction again
    record = _round_record(_open_round(1))
    started = lesson_module._Open(LESSON_C, copy.copy(machine), record, 0.0, 0.0)
    transition = machine.apply(Event("play_ok", at="t3"))
    assert (transition.round_closed, transition.state, transition.round) == ("retry", "awaiting_phrase", 2)  # premise

    after = lesson_module._after(started, transition, "t3", muted=False, seen_at="t3")

    assert after["rounds"] == [
        {"round": 1, "started_at": "t1", "ended_at": "t3", "completed": True, "closed_by": "retry", "events": []},
        {"round": 2, "started_at": "t3", "ended_at": None, "completed": None, "closed_by": None, "events": []},
    ]
    assert after["summary"] == {"rounds_completed": 1, "first_attempt": None, "best_retry": None} and after["state"] == "awaiting_phrase"
    assert record == _round_record(_open_round(1))  # the record it was given is not changed


@pytest.mark.parametrize("event", ["captain_next_round", "captain_end"])
@pytest.mark.parametrize("held", [None, False, True])
def test_every_other_close_keeps_the_completed_flag_the_round_held_and_never_makes_one_up(event: str, held: bool | None) -> None:
    machine = LessonMachine(LESSON_C, retention=False)
    record = _round_record(_open_round(1, completed=held))
    started = lesson_module._Open(LESSON_C, copy.copy(machine), record, 0.0, 0.0)
    transition = machine.apply(Event(event, at="t3"))
    assert transition.round_closed in ("captain", "lesson_end")  # premise: a close that is not a retry's

    after = lesson_module._after(started, transition, "t3", muted=False, seen_at="t3")

    assert (after["rounds"][0]["closed_by"], after["rounds"][0]["completed"]) == (transition.round_closed, held is True)
    assert after["summary"]["rounds_completed"] == (1 if held is True else 0)


@pytest.mark.parametrize("held", [None, False, True])
def test_a_restart_close_keeps_a_round_that_was_completed_and_completes_no_other(held: bool | None) -> None:
    closed_before = _open_round(1, completed=True, closed_by="retry", ended_at="t2")
    record = _round_record(closed_before, _open_round(2, completed=held), _open_round(3))

    closed = lesson_module._closed_as_restart(record)

    assert closed["rounds"][0] == closed_before  # a round that was closed is left as it was
    assert (closed["rounds"][1]["completed"], closed["rounds"][1]["closed_by"]) == (held is True, "lesson_end")  # a True stays, no flag is made up
    assert (closed["rounds"][2]["completed"], closed["rounds"][2]["closed_by"]) == (False, "lesson_end")
    assert record == _round_record(closed_before, _open_round(2, completed=held), _open_round(3))  # and the record it was given is not changed


async def _play_ok(world: World, block: dict[str, Any] | None = None, *, verdict: dict[str, Any] | None = None) -> Any:
    """What the completion of a play will do (``complete_play`` is L4b2b3b2's), made from this slice's pieces and written by the real ``_step``:
    the machine takes a ``play_ok`` and ``_after`` applies it to the record (a retry closes its round), and when a ``block`` is given
    ``lesson_beats.with_play`` stores it."""

    def build(live: Any, now: float, muted: bool) -> Any:
        machine = copy.copy(live.machine)
        transition = machine.apply(Event("play_ok", at=_iso(now)))
        assert isinstance(transition, Transition)
        record = lesson_module._after(live, transition, _iso(now), muted=muted, seen_at=_iso(now))
        if block is not None:
            record = lesson_module.lesson_beats.with_play(record, transition, block, verdict=verdict)
        return lesson_module._Move(dataclasses.replace(live, machine=machine, record=record, ticket=None, active=now), record, None)

    return await world.service._beats._step(build)


async def test_a_retry_that_completes_its_round_is_a_completed_round_for_the_list_the_progress_and_the_next_lessons_start_check(world: World) -> None:
    lesson_id = await _lesson_in(world, "awaiting_retry")
    world.clock.now = _at(1)

    await _play_ok(world)

    record = _read_lesson(world, lesson_id)
    assert [(item["round"], item["completed"], item["closed_by"]) for item in record["rounds"]] == [(1, True, "retry"), (2, None, None)]
    assert (record["state"], record["summary"]["rounds_completed"]) == ("awaiting_phrase", 1)
    assert world.events.sent[-1] == (EventType.LESSON_CHANGED, lesson_changed_payload(record))  # announced once, as every move that is written
    assert [row["rounds_completed"] for row in (await world.service.list_lessons(agent_id=AGENT))["lessons"]] == [1]
    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1")
    assert [row["rounds_completed"] for row in series["rows"]] == [1]
    world.clock.now = _at(2)
    assert (await world.service.end(lesson_id))["status"] == "closed"  # the End closes round 2, which is not a round she completed
    ended = _read_lesson(world, lesson_id)
    assert [(item["completed"], item["closed_by"]) for item in ended["rounds"]] == [(True, "retry"), (False, "lesson_end")]
    assert ended["summary"]["rounds_completed"] == 1
    again = await _start(world)
    assert again["start_check"]["previous"]["lesson_id"] == lesson_id and again["start_check"]["previous"]["rounds_completed"] == 1


async def test_a_round_stored_with_the_play_beats_pieces_is_read_by_the_measure_the_verdict_the_record_the_progress_and_the_removal(
    world: World,
) -> None:
    beats = lesson_module.lesson_beats
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    phrase_ticket = await _ticket(world.service)
    await _completed(world.service, phrase_ticket, _heard(phrase_ticket, "slurred"))  # beat 1, the real listen: S1 hears the two notes of ``slurred``
    heard = beats.heard_phrase(_read_lesson(world, lesson_id)["rounds"][0]["phrase"]["heard"])  # as the attempt is measured against it (A116)
    attempt_meta = await _commit(world, lesson_id, "attempt", "agent_synth")
    notes = as_s0_notes(WRONG_PITCH)  # S0's own ``Note`` objects, as the take measured them
    attempt = beats.play_block(
        beat="attempt", take_id="take-a", record=_take_path(lesson_id, "a"), notes=notes,
        measured=beats.measure(heard, notes, {"lesson_id": lesson_id, "round": 1, "beat": "phrase", "listen_id": "listen-1"}),
        recording=recording_ref(attempt_meta, tz=UTC_MINUS_7),
    )
    world.clock.now = _at(1)

    await _play_ok(world, attempt)  # beat 2

    stored = _read_lesson(world, lesson_id)
    assert stored["state"] == "awaiting_model" and stored["rounds"][0]["attempt"] == attempt  # the block is what lesson.json holds, whole
    model_ticket = await _ticket(world.service)
    model_item = _heard(model_ticket, "slurred")
    world.clock.now = _at(2)

    feedback = await _completed(world.service, model_ticket, model_item)  # beat 3, the real listen: it reads her attempt out of the stored block

    expected = _expected_figures(lesson_id, model_item.phrases[0], WRONG_PITCH)  # S1's comparison asked directly, of the notes she played
    assert feedback.measured == expected and expected["stats"]["note_errors"] == 1  # premise: the figure is not an empty one
    model = _read_lesson(world, lesson_id)["rounds"][0]["model"]
    assert model["attempt_vs_model"] == expected
    take_path, take_text = _take_entry_with(lesson_id, "b", "bound")
    world.records.entries[take_path] = take_text  # the retry's take record shows its verdict bound
    retry_meta = await _commit(world, lesson_id, "retry", "agent_synth")
    retry_notes = as_s0_notes(RIGHT)
    retry = beats.play_block(
        beat="retry", take_id="take-b", record=take_path, notes=retry_notes,
        measured=beats.measure(beats.heard_phrase(model["heard"]), retry_notes, {"lesson_id": lesson_id, "round": 1, "beat": "model", "listen_id": "listen-1"}),
        recording=recording_ref(retry_meta, tz=UTC_MINUS_7),
    )
    world.clock.now = _at(3)

    await _play_ok(world, retry, verdict={"take_id": "take-b", "status": "pending"})  # beat 4: the round is complete

    record = _read_lesson(world, lesson_id)
    first, second = record["rounds"]
    assert (first["completed"], first["closed_by"], second["closed_by"], record["state"]) == (True, "retry", None, "awaiting_phrase")
    assert first["attempt"] == attempt and first["retry"] == retry and first["model"]["attempt_vs_model"] == expected
    assert first["verdict"] == {"take_id": "take-b", "status": "bound"}  # stored pending: the real take service said bound when the record was written
    assert record["summary"] == {"rounds_completed": 1, "first_attempt": attempt["measured"]["stats"], "best_retry": retry["measured"]["stats"]}
    assert (attempt["measured"]["stats"]["note_errors"], retry["measured"]["stats"]["note_errors"]) == (1, 0)  # premise: the two differ
    assert world.service._beats.live.record == record  # memory is disk
    content = world.records.published[-1]["content"]
    assert parse_lesson(content) == record  # the entry is rendered from it, and reads back to it
    (row,) = [line for line in content.splitlines() if line.startswith("| 1 |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[:3] == ["1", "1", "0"] and cells[-1] == "bound"  # the round, the note errors of the attempt and of the retry, the verdict
    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1")
    (progress_row,) = series["rows"]
    assert progress_row["first_attempt"] == record["summary"]["first_attempt"]  # progress reads the round blocks: the summary says the same
    assert (progress_row["rounds_completed"], progress_row["clean_retries"]) == (1, 1)
    assert (await world.service.snapshot())["last_measured"] == {"round": 1, "beat": "retry", "stats": retry["measured"]["stats"]}
    # The Captain removing either recording is found through the block's own ``record`` and ``recording``.
    for beat, meta in (("attempt", attempt_meta), ("retry", retry_meta)):
        removed = dataclasses.replace(meta, removed_by_captain_at=NOW_ISO, pending_unlink=True)
        marks = apply_removals(copy.deepcopy(record), {meta.recording_id: removed}, tz=UTC_MINUS_7)
        assert [(take.record_path, take.recording_id) for take in marks.takes] == [(record["rounds"][0][beat]["record"], meta.recording_id)]


# -- L4b2b3b2: the play beat, complete_play (A77, A80, A88, A110, A114 to A118, A120, A123 to A125, A127, A129) ------------------------------


def _request_of(*pitches: str) -> dict[str, Any]:
    """S0's own request with one note of one beat for each pitch, at 120 bpm: note ``n`` starts at ``n`` half seconds and lasts half a
    second, so its notes are the ``(pitch, start_s, dur_s)`` that ``RIGHT`` and ``WRONG_PITCH`` list."""
    return {**S0_REQUEST, "tempo_bpm": 120, "notes": [{"pitch": pitch, "beat": place, "beats": 1} for place, pitch in enumerate(pitches)]}


async def _a_take(world: World, *pitches: str, takes: PracticeRecordService | None = None) -> SimpleNamespace:
    """What S0's tool holds once a phrase is played: a real ``Take`` that S0's service opened (the world's own, unless ``takes`` is
    given) and the phrase it was opened for (S0's default phrase without ``pitches``)."""
    phrase, interpretation, performance = _performed(_request_of(*pitches) if pitches else None)
    take = await (takes or world.parts["practice_records"]).open_take(AGENT, "counselor", THREAD, phrase, interpretation, performance, HOST)
    return SimpleNamespace(take=take, phrase=phrase)


def _hosted(ticket: BeatTicket, *, status: str = "played", peak_dbfs: float | None = -14.2, recording: Any = "written") -> PlayOutcome:
    """What S0's client answers the tool for a play: by default a played phrase whose host wrote the WAV at the reserved path and
    reported it (``recording="written"``); ``None`` reports none and any other value is reported as it is. Its ``detail`` names a
    file, as a host's sentence can: the lesson never writes it."""
    if recording == "written":
        _write_wav(ticket.reservation.path)
        recording = RecordingInfo(
            path=str(ticket.reservation.path), frames=480, sample_rate=48_000, channels=1, bytes=ticket.reservation.path.stat().st_size
        )
    played = status == "played"
    return PlayOutcome(status, played_s=2.0 if played else 0.0, peak_dbfs=peak_dbfs, detail=f"the host says {STRAY_PATH}", recording=recording)


async def _finish(service: LessonService, ticket: BeatTicket, made: SimpleNamespace, outcome: Any, **over: Any) -> tuple[Any, LessonFeedback]:
    """What the tool does once its play is over: ``complete_play`` with the take, the phrase and the host's outcome."""
    return await service.complete_play(ticket, **{"take": made.take, "phrase": made.phrase, "outcome": outcome, **over})


async def _play_ticket(service: LessonService) -> BeatTicket:
    ticket = await service.begin_beat(AGENT, THREAD, "play")
    assert isinstance(ticket, BeatTicket), ticket  # premise: a play beat that begins
    return ticket


async def _in_attempt(world: World) -> str:
    """A lesson started with no retention check whose first beat is stored by the real listen (S1 hears the two notes of ``slurred``,
    A4 then B4): it waits for her attempt."""
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    ticket = await _ticket(world.service)
    await _completed(world.service, ticket, _heard(ticket, "slurred"))
    return lesson_id


async def _in_retry(world: World) -> str:
    """The same lesson one beat of each kind on: her attempt (its second note wrong) is stored by the real play and the model by the
    real listen, so it waits for her retry."""
    lesson_id = await _in_attempt(world)
    ticket = await _play_ticket(world.service)
    await _finish(world.service, ticket, await _a_take(world, "A4", "C5"), _hosted(ticket))
    model = await _ticket(world.service)
    await _completed(world.service, model, _heard(model, "slurred"))
    return lesson_id


def _expected_play_figures(lesson_id: str, played: tuple[tuple[int, float, float], ...], *, beat: str, listen_id: str = "listen-1") -> dict[str, Any]:
    """The measured block of what she played against the ``slurred`` phrase, asked of S1's comparison and ``progress.lesson_stats``
    directly (``_expected_figures``): the attempt is measured against the Captain's ``phrase`` and the retry against his ``model``."""
    figures = _expected_figures(lesson_id, MODEL, played, listen_id=listen_id)
    figures["against"]["beat"] = beat
    return figures


def _stored_notes(played: tuple[tuple[int, float, float], ...]) -> list[dict[str, Any]]:
    return [{"pitch": pitch, "start_s": start, "dur_s": dur} for pitch, start, dur in played]


async def test_a_played_attempt_is_the_second_beat_stored_measured_against_the_phrase_with_its_recording_kept_and_the_state_moved(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = await _in_attempt(world)
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(2)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    outcome = _hosted(ticket)
    world.clock.now = _at(5)
    announced = len(world.events.sent)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"]
    expected = _expected_play_figures(lesson_id, ATTEMPT_WRONG, beat="phrase")
    assert expected["stats"]["note_errors"] == 1  # premise: her second note is a semitone high
    ref = recording_ref(meta)
    record = _read_lesson(world, lesson_id)
    assert record["state"] == "awaiting_model" and record["rounds"][0]["events"] == [] and record["pauses"] == []
    path = world.parts["practice_records"].record_path(made.take)
    assert record["rounds"][0]["attempt"] == {
        "take_id": made.take.take_id, "record": path, "notes": _stored_notes(ATTEMPT_WRONG), "measured": expected, "recording": ref,
        "remarks_take_id": made.take.take_id,
    }
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_model"], recorded=True, measured=expected)
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "attempt"}, lesson_id, expected, ref)
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]
    live = world.service._beats.live
    assert live.record == record and (live.ticket, live.closing) == (None, None) and live.active == _at(5)


def _row_play_kept(ticket: BeatTicket) -> PlayOutcome:
    return _hosted(ticket)


def _row_play_no_peak_measured(ticket: BeatTicket) -> PlayOutcome:
    return _hosted(ticket, peak_dbfs=None)  # a peak the host did not measure is a played phrase (S0's own settlement)


def _row_play_at_the_silence_level(ticket: BeatTicket) -> PlayOutcome:
    return _hosted(ticket, peak_dbfs=SILENT_DBFS)  # not below it, so not silent


def _row_play_host_could_not_write(ticket: BeatTicket) -> PlayOutcome:
    return _hosted(ticket, recording=RecordingInfo(error="write_failed", detail=f"no space left on {STRAY_PATH}"))


def _row_play_no_recording_reported(ticket: BeatTicket) -> PlayOutcome:
    _stray(ticket)
    return _hosted(ticket, recording=None)


def _row_play_recording_at_another_path(ticket: BeatTicket) -> PlayOutcome:
    _stray(ticket)
    return _hosted(ticket, recording=RecordingInfo(path=STRAY_PATH, frames=480, sample_rate=48_000, channels=1, bytes=1_500))


def _row_play_commit_fails(ticket: BeatTicket) -> PlayOutcome:
    path = str(ticket.reservation.path)
    return _hosted(ticket, recording=RecordingInfo(path=path, frames=480, sample_rate=48_000, channels=1, bytes=1_500))  # not there


def _row_play_silent(ticket: BeatTicket) -> PlayOutcome:
    _stray(ticket)
    return _hosted(ticket, peak_dbfs=SILENT_DBFS - 10.0, recording=RecordingInfo(path=str(ticket.reservation.path), frames=480, sample_rate=48_000, channels=1, bytes=1_500))


def _row_play_status(status: str) -> Callable[[BeatTicket], PlayOutcome | None]:
    def make(ticket: BeatTicket) -> PlayOutcome:
        _stray(ticket)
        return _hosted(ticket, status=status, peak_dbfs=None, recording=None)

    return make


def _row_play_no_outcome(ticket: BeatTicket) -> None:
    _stray(ticket)  # a cancelled call, or S0 refusing before it played


# row -> (make, the beat is taken, the file is kept, the event of a beat not taken or the reason of a ref not kept)
D7_PLAY_ROWS: dict[str, tuple[Callable[[BeatTicket], PlayOutcome | None], bool, bool, str | None]] = {
    "played_with_a_file_at_the_reserved_path": (_row_play_kept, True, True, None),
    "played_with_no_peak_measured": (_row_play_no_peak_measured, True, True, None),
    "played_at_the_silence_level_itself": (_row_play_at_the_silence_level, True, True, None),
    "played_with_a_host_write_error": (_row_play_host_could_not_write, True, False, "write_failed: no space left on <path>"),
    "played_with_no_recording": (_row_play_no_recording_reported, True, False, "no recording reported"),
    "played_with_a_file_at_another_path": (_row_play_recording_at_another_path, True, False, "recording at another path"),
    "played_whose_commit_fails": (_row_play_commit_fails, True, False, "no file at the reserved path"),
    "silent": (_row_play_silent, False, False, "silent"),
    **{f"status_{status}": (_row_play_status(status), False, False, status) for status in PLAY_STATUSES if status != "played"},
    "no_outcome": (_row_play_no_outcome, False, False, "failed"),
}


def _the_take_path(take: Any) -> str:
    """Where the record of ``take`` is written: ``creative/<callsign>/music-take-<UTC stamp of its request>-<first 8 of its id>.md``."""
    return f"creative/Ezri/music-take-{datetime.fromtimestamp(take.requested_at, timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{take.take_id[:8]}.md"


@pytest.mark.parametrize("beat", ["attempt", "retry"])
@pytest.mark.parametrize("row", list(D7_PLAY_ROWS))
async def test_the_d7_play_matrix_a_beat_is_taken_on_a_played_phrase_that_is_not_silent_and_a_file_is_kept_only_when_reported_at_the_reserved_path(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, row: str, beat: str
) -> None:
    make, taken, kept, why = D7_PLAY_ROWS[row]
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    before = _read_lesson(world, lesson_id)
    kept_before = len(await _recordings_of(world, lesson_id))
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    assert ticket.beat == beat  # premise
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = make(ticket)
    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    world.clock.now = _at(1)
    announced, reads = len(world.events.sent), len(world.hearing.reads)

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    item = record["rounds"][0]
    state = "awaiting_model" if beat == "attempt" else "awaiting_phrase"
    stays = "awaiting_attempt" if beat == "attempt" else "awaiting_retry"
    assert len(world.hearing.reads) - reads == 1  # one reading of the mute for the whole call
    assert len(await _recordings_of(world, lesson_id)) - kept_before == (1 if kept else 0)  # a file is kept only on the rows that say so
    assert ticket.reservation.path.exists() is kept and _held(world) == set()  # every other file is gone, kept or discarded: none leaks
    assert feedback.recorded is kept and len(seen.committed) == (1 if kept or row == "played_whose_commit_fails" else 0)
    assert seen.discarded == ([] if kept else [ticket.reservation])  # exactly one commit or one discard for the reservation
    live = world.service._beats.live
    assert (live.ticket, live.closing, live.active, live.record) == (None, None, _at(1), record)  # the slot is clear, the clock moved
    assert STRAY_PATH not in json.dumps(record) and not re.search(r"[A-Za-z]:\\|lesson-recordings|\.wav", json.dumps(record))  # a host's sentence is never written
    if taken:
        assert (record["state"], item["events"]) == (state, before["rounds"][0]["events"])  # a beat stands whether or not its file is kept
        block = item[beat]
        assert (block["take_id"], block["record"], block["measured"]) == (made.take.take_id, _the_take_path(made.take), expected)
        assert block["notes"] == _stored_notes(played) and (block.get("remarks_take_id") == made.take.take_id) is (beat == "attempt")
        ref = block["recording"]
        assert ref["status"] == ("kept" if kept else "not_kept") and (ref["recording_id"] is not None) is kept
        if not kept:
            assert why in ref["reason"] and (ref["kind"], ref["sha256"], ref["seconds"]) == (None, None, None)
        assert feedback.measured == expected and "measured" in feedback.as_result()  # the answer carries the figure
        assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, expected, ref)  # the same ones the block holds
        assert len(world.events.sent) == announced + 1 and world.events.sent[-1][1]["state"] == state
        if beat == "retry":
            assert (item["completed"], item["closed_by"], item["verdict"]) == (True, "retry", {"take_id": made.take.take_id, "status": "pending"})
    else:
        assert (record["state"], beat in item) == (stays, beat in before["rounds"][0])  # no beat, and the state did not move
        assert item["events"] == [*before["rounds"][0]["events"], _failure(why, at=_at(1), beat=beat)]  # one entry, and a failure is never a ref
        assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, None, None)  # no figures, no recording
        assert feedback.measured is None and "measured" not in feedback.as_result()
        assert len(world.events.sent) == announced  # nothing is announced for a beat that was not taken
    assert feedback.next_sentence == NEXT_SENTENCES[state if taken else stays]
    if kept:
        (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
        sidecar = _sidecar_of(world, meta)
        assert (sidecar["kind"], sidecar["beat"], sidecar["round"], sidecar["agent_id"], sidecar["callsign"]) == ("agent_synth", beat, 1, AGENT, "Ezri")
        assert (sidecar["label"], sidecar["timeline_id"], sidecar["lesson_id"]) == (agent_label("Ezri"), TIMELINE, lesson_id)
        assert sidecar["source"] == {"instrument": HOST.instrument, "state_sha256": HOST.state_sha256, "take_id": made.take.take_id}


async def test_the_hosts_report_is_read_as_a_file_to_keep_only_when_it_is_at_the_reserved_path_and_everything_else_has_a_reason() -> None:
    path = str(Path("rec") / "rec-20261201T030000Z-aaaaaaaa.wav")
    written = RecordingInfo(path=path, frames=480, sample_rate=48_000, channels=1, bytes=1_500)
    reason = lesson_module._unkept_play

    assert reason(written, path) is None
    assert reason(RecordingInfo(error="write_failed", detail="no space left"), path) == {"error": "write_failed", "detail": "no space left"}
    assert reason(dataclasses.replace(written, error="write_failed", detail="no space left"), path) == {"error": "write_failed", "detail": "no space left"}
    assert reason(RecordingInfo(error="device_lost", detail="no such device"), path) == {"error": "device_lost", "detail": "no such device"}  # defensive: the protocol admits only write_failed today; this pins that the host's own text is passed through, not a constant
    assert reason(None, path) == "no recording reported"  # a play that was not given a file to write, or whose host did not answer for it
    assert reason(dataclasses.replace(written, path=path + ".other"), path) == "recording at another path"
    assert reason(RecordingInfo(), path) == "recording at another path"  # a report with neither a path nor an error
    assert reason(written, path + " ") == "recording at another path"  # compared as text with the reserved path, not as a path
    assert reason(SimpleNamespace(path=path, error=None), path) is None  # read by attributes: a stand-in is read as a report


async def test_a_mute_read_when_the_play_completes_discards_the_file_stores_no_beat_and_is_the_one_pause(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = await _in_attempt(world)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    outcome = _hosted(ticket)  # the host played, wrote its file and reported it at the reserved path
    assert outcome.status == "played" and ticket.reservation.path.is_file()  # premise: without the mute this is a beat that is kept
    world.hearing.muted_agents.add(AGENT)  # the Captain mutes hearing after the host's last look and before the lesson takes its lock
    world.clock.now = _at(1)
    announced, reads = len(world.events.sent), len(world.hearing.reads)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    assert len(world.hearing.reads) - reads == 1
    assert [recording for recording in await _recordings_of(world, lesson_id) if recording.kind == "agent_synth"] == []  # nothing of hers is kept
    assert not ticket.reservation.path.exists() and (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())
    assert "attempt" not in record["rounds"][0] and record["state"] == "awaiting_attempt"  # no beat, and the state did not move
    assert record["rounds"][0]["events"] == [_failure("muted", at=_at(1), beat="attempt")]
    assert record["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "attempt", "seen_by": "complete_play"}]  # one pause, by this call
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False)
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "attempt"}, lesson_id, None, None)
    live = world.service._beats.live
    assert live.record == record and live.ticket is None and live.muted_seen and live.active == _at(1)
    assert world.events.sent[announced:] == []  # a pause is no event, and no beat was taken
    world.hearing.muted_agents.clear()
    again = await _play_ticket(world.service)  # on unmute the same beat is played again
    assert (again.beat, again.round) == ("attempt", 1)
    await _finish(world.service, again, await _a_take(world, "A4", "C5"), _hosted(again))
    final = _read_lesson(world, lesson_id)
    assert final["state"] == "awaiting_model" and len(final["rounds"][0]["events"]) == 1 and final["pauses"] == record["pauses"]


@pytest.mark.parametrize("beat", ["attempt", "retry"])
@pytest.mark.parametrize("row", ["played_not_kept", "silent", "muted_at_the_reading", "no_outcome"])
async def test_a_discard_that_raises_is_one_events_entry_the_play_is_not_taken_and_its_fields_hold_no_figures_nor_recording(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, row: str, beat: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = {
        "played_not_kept": _row_play_no_recording_reported,  # a beat that stands, whose file cannot be kept: its ref is made before the discard fails
        "silent": _row_play_silent,
        "muted_at_the_reading": _row_play_kept,
        "no_outcome": _row_play_no_outcome,
    }[row](ticket)
    if row == "muted_at_the_reading":
        world.hearing.muted_agents.add(AGENT)
    attempts: list[Reservation] = []
    settlements: list[Any] = []
    real_keep = lesson_module._keep_or_discard

    async def watched_keep(*args: Any, **kwargs: Any) -> Any:
        settlements.append(await real_keep(*args, **kwargs))
        return settlements[-1]

    async def discard_fails(reservation: Reservation) -> Any:
        attempts.append(reservation)
        raise OSError(f"[WinError 32] The process cannot access the file because it is being used: '{reservation.path}'")

    monkeypatch.setattr(lesson_module, "_keep_or_discard", watched_keep)
    monkeypatch.setattr(world.store, "discard_uncommitted", discard_fails)
    kept_before = await _recordings_of(world, lesson_id)
    before = _read_lesson(world, lesson_id)["rounds"][0]
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    stays = "awaiting_attempt" if beat == "attempt" else "awaiting_retry"
    (entry,) = record["rounds"][0]["events"][len(before["events"]) :]  # one entry, replacing the outcome's own
    assert attempts == [ticket.reservation]  # asked once
    assert (entry["status"], entry["beat"], entry["recording"], entry["at"]) == ("discard_failed", beat, None, _iso(_at(1)))
    assert entry["reason"].startswith("OSError: [WinError 32]") and "<path>" in entry["reason"] and str(ticket.reservation.path) not in entry["reason"]
    assert (record["state"], beat in record["rounds"][0]) == (stays, False)  # the beat is not taken
    assert settlements[0].discard_failed == entry["reason"] and (settlements[0].ref is not None) is (row == "played_not_kept")  # premise: the ref was made
    assert feedback == LessonFeedback(PAUSE_SENTENCE if row == "muted_at_the_reading" else NEXT_SENTENCES[stays], recorded=False)  # and no figure is answered
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, None, None)  # none of the ref's, none of the figures'
    assert any(
        entry.levelno == logging.ERROR and ticket.reservation.recording_id in entry.getMessage() and "could not be discarded" in entry.getMessage()
        for entry in caplog.records
    )  # D7's double fault is logged at ERROR
    live = world.service._beats.live
    assert live.ticket is None and live.record == record and live.active == _at(1) and world.events.sent[announced:] == []
    assert await _recordings_of(world, lesson_id) == kept_before  # nothing was committed
    monkeypatch.undo()
    world.hearing.muted_agents.clear()
    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "play"), BeatTicket)  # the lesson goes on


@pytest.mark.parametrize("how", ["completed_twice", "slot_given_back", "abandoned_and_closed", "abandoned_and_another_began"])
async def test_a_stale_play_ticket_discards_its_reservation_answers_the_lesson_ended_with_no_fields_and_touches_no_other_lesson(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, how: str
) -> None:
    lesson_id = await _in_attempt(world)
    world.clock.now = _at(5)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    outcome = _hosted(ticket)
    other_id = lesson_id  # the lesson whose record a stale completion must not touch
    if how == "completed_twice":
        await _finish(world.service, ticket, made, outcome)  # the first completion is the live one's: a beat, kept
    elif how == "slot_given_back":
        await lesson_module._give_back(world.service._beats._step, world.store, ticket)  # nobody will complete it, and the hook did not know
        outcome = _hosted(ticket)  # the host wrote its file again
    else:
        world.clock.now = _at(26)  # begun more than the idle minutes ago: abandoned, and the bound closes the lesson without it
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            assert await world.service.snapshot() is None
        assert _read_lesson(world, lesson_id)["status"] == "closed" and ticket.reservation.path.is_file()  # premise: the file is still there
        if how == "abandoned_and_another_began":
            world.clock.now = _at(27)
            other_id = (await _start(world, retention_check=False))["lesson_id"]
    live = world.service._beats.live
    kept = [item.recording_id for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"]
    before = (_read_lesson(world, other_id), None if live is None else live.active, len(world.events.sent), len(world.records.published))
    world.clock.now = _at({"completed_twice": 6, "slot_given_back": 6, "abandoned_and_closed": 30, "abandoned_and_another_began": 28}[how])
    seen = _watched(world, monkeypatch)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and fields is None  # the lesson ended: nothing recorded, no fields
    assert seen.committed == [] and seen.discarded == [ticket.reservation] and _held(world) == set()
    after_live = world.service._beats.live
    assert (_read_lesson(world, other_id), None if after_live is None else after_live.active, len(world.events.sent), len(world.records.published)) == before
    assert [item.recording_id for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == kept  # only the first completion's
    assert ticket.reservation.path.exists() is (how == "completed_twice")  # the one kept file stays; every other is gone
    if how == "abandoned_and_another_began":
        assert after_live.lesson_id == other_id and after_live.ticket is None  # nothing of the new lesson was taken or closed


async def test_the_abandoned_play_is_closed_by_the_bound_and_its_late_completion_changes_nothing_in_the_closed_record(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = await _in_attempt(world)
    world.clock.now = _at(5)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    outcome = _hosted(ticket)  # the host played and wrote its file; its tool then did not complete the ticket for a long time
    world.clock.now = _at(26)
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert await world.service.snapshot() is None  # the bound ends the lesson: nobody completed the play in the idle minutes
    closed = _read_lesson(world, lesson_id)
    assert (closed["status"], closed["ended_by"], closed["ended_at"]) == ("closed", "expired", _iso(_at(25)))
    assert "attempt" not in closed["rounds"][0] and ticket.reservation.recording_id in caplog.text  # the beat was never stored, and an ERROR names it
    seen = _watched(world, monkeypatch)
    published, announced = len(world.records.published), len(world.events.sent)
    world.clock.now = _at(27)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and fields is None
    assert _read_lesson(world, lesson_id) == closed and (len(world.records.published), len(world.events.sent)) == (published, announced)
    assert (seen.committed, seen.discarded) == ([], [ticket.reservation]) and not ticket.reservation.path.exists() and _held(world) == set()


def _counting_writes(world: World, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The lesson id of every ``lesson.json`` the real store is asked to write."""
    calls: list[str] = []
    real = world.store.write_lesson

    async def counting(lesson_id: str, data: dict[str, Any]) -> None:
        calls.append(lesson_id)
        await real(lesson_id, data)

    monkeypatch.setattr(world.store, "write_lesson", counting)
    return calls


async def _hold_close(world: World, lesson_id: str, held: str) -> None:
    """Hold a close back while a play is in progress (A88): the Captain's End at minute 10, or the maximum minutes (10) running out
    at minute 11. The beat began at minute 9 and the lesson's idle minutes are 20."""
    assert world.service._beats.live.ticket is not None and world.service._beats.live.ticket.kind == "play"  # premise: a play is out
    if held == "captain_end":
        world.clock.now = _at(10)
        assert (await world.service.end(lesson_id))["status"] == "open"  # the lesson as it stands
    else:
        world.clock.now = _at(11)
        assert (await world.service.snapshot())["status"] == "open"
    assert world.service._beats.live.closing == held


async def _a_play_with_a_close_held_back(world: World, held: str, beat: str) -> SimpleNamespace:
    """A play out in ``beat`` with the close ``held`` held back, the host's report of it and the take: what ``complete_play`` meets."""
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    world.clock.now = _at(9)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = _hosted(ticket)
    await _hold_close(world, lesson_id, held)
    return SimpleNamespace(lesson_id=lesson_id, ticket=ticket, made=made, outcome=outcome)


@pytest.mark.parametrize("held", ["captain_end", "expired"])
@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_close_held_back_during_her_play_is_applied_by_the_completions_own_write_at_the_completion_time(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str, beat: str
) -> None:
    play = await _a_play_with_a_close_held_back(world, held, beat)
    lesson_id, ticket, made = play.lesson_id, play.ticket, play.made
    seen = _watched(world, monkeypatch)
    writes = _counting_writes(world, monkeypatch)
    live = world.service._beats.live
    assert (live.ticket, live.closing, live.active) == (ticket, held, _at(9))  # a control is not activity: the idle clock is where the beat put it
    before = _read_lesson(world, lesson_id)
    assert (before["status"], before["ended_at"]) == ("open", None)  # premise: nothing was written for the End
    published, announced = len(world.records.published), len(world.events.sent)
    world.clock.now = _at(12)

    fields, feedback = await _finish(world.service, ticket, made, play.outcome)

    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    record = _read_lesson(world, lesson_id)
    ended_by = "captain" if held == "captain_end" else "expired"
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", ended_by, _iso(_at(12)))  # when the play completed
    assert record["rounds"][0][beat]["measured"] == expected and record["rounds"][0][beat]["recording"]["status"] == "kept"  # the beat is stored first
    if beat == "attempt":
        assert [(item["round"], item["closed_by"], item["completed"], item["ended_at"]) for item in record["rounds"]] == [(1, "lesson_end", False, _iso(_at(12)))]
    else:  # the retry completed round 1 and opened round 2, and the close ends the round it opened, as an End after a retry does
        assert [(item["round"], item["closed_by"], item["completed"], item["ended_at"]) for item in record["rounds"]] == [
            (1, "retry", True, _iso(_at(12))), (2, "lesson_end", False, _iso(_at(12))),
        ]
        assert record["summary"]["rounds_completed"] == 1
    assert writes == [lesson_id] and len(world.records.published) == published + 1  # one record, written once
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]  # exactly one lesson_changed, for the close
    assert record["pauses"] == [] and world.service._beats.live is None
    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=True, measured=expected)  # the lesson ended, and her file was kept
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, expected, record["rounds"][0][beat]["recording"])
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())
    assert parse_lesson(world.records.published[-1]["content"]) == record  # the entry is the closed record


@pytest.mark.parametrize("held", ["captain_end", "expired"])
async def test_a_close_held_back_is_applied_by_a_completion_that_stores_no_beat_and_a_mute_it_reads_is_one_pause_then_closed(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str
) -> None:
    play = await _a_play_with_a_close_held_back(world, held, "attempt")
    lesson_id, ticket = play.lesson_id, play.ticket
    seen = _watched(world, monkeypatch)
    writes = _counting_writes(world, monkeypatch)
    world.hearing.muted_agents.add(AGENT)  # the Captain mutes hearing before the play completes
    announced, published = len(world.events.sent), len(world.records.published)
    world.clock.now = _at(12)

    fields, feedback = await _finish(world.service, ticket, play.made, play.outcome)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", "captain" if held == "captain_end" else "expired", _iso(_at(12)))
    assert record["pauses"] == [{"seen_at": _iso(_at(12)), "beat": "attempt", "seen_by": "complete_play"}]  # one pause, and not a second for the close
    assert "attempt" not in record["rounds"][0] and record["rounds"][0]["events"] == [_failure("muted", at=_at(12), beat="attempt")]
    assert [(item["closed_by"], item["completed"]) for item in record["rounds"]] == [("lesson_end", False)]
    assert writes == [lesson_id] and len(world.records.published) == published + 1  # one write
    assert world.events.sent[announced:] == [(EventType.LESSON_CHANGED, lesson_changed_payload(record, paused=PAUSED))]  # and one event, that says paused
    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "attempt"}, lesson_id, None, None)
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())  # discarded, once, and nothing of hers is kept
    assert [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == []


@pytest.mark.parametrize("failure", [OSError, asyncio.CancelledError], ids=["write_fails", "write_cancelled"])
@pytest.mark.parametrize("held", ["captain_end", "expired"])
@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_held_close_whose_combined_write_and_release_write_both_fail_keeps_its_ticket_and_the_bound_ends_the_lesson(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, beat: str, held: str, failure: type[BaseException]
) -> None:
    play = await _a_play_with_a_close_held_back(world, held, beat)
    lesson_id, ticket, made = play.lesson_id, play.ticket, play.made
    seen = _watched(world, monkeypatch)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing, flaky.error = True, failure
    before = _read_lesson(world, lesson_id)
    world.clock.now = _at(12)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, play.outcome)

    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]  # the commit kept the file
    live = world.service._beats.live
    assert flaky.failures >= 2 and (live.ticket, live.closing) == (ticket, held)  # the combined write and the release's: kept, or the End is lost
    assert _read_lesson(world, lesson_id) == before and live.record == before  # nothing was written
    assert feedback == LessonFeedback(f"{LISTEN_NOT_STORED} {CLOSED_SENTENCE}", recorded=True, measured=expected)  # not "play again": begin_beat is busy
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, expected, recording_ref(meta))  # the take record is S0's own
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set()) and _wav_of(world, meta).is_file()
    assert any(item.levelno == logging.ERROR and meta.recording_id in item.getMessage() and "not stored" in item.getMessage() for item in caplog.records)
    assert (await world.service.begin_beat(AGENT, THREAD, "listen")).code == "busy"  # the answer said so
    flaky.failing = False
    world.clock.now = _at(29, 1)  # the beat began more than the idle minutes ago: abandoned

    assert await world.service.snapshot() is None

    ended_by, ended_at = ("captain", _at(29, 1)) if held == "captain_end" else ("expired", _at(10))
    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["ended_by"], record["ended_at"]) == ("closed", ended_by, _iso(ended_at))
    assert "retry" not in record["rounds"][0] if beat == "retry" else "attempt" not in record["rounds"][0]  # the beat was never stored in it


@pytest.mark.parametrize("mute", ["off", "on_at_the_release"])
@pytest.mark.parametrize("recovery", ["first_write_only", "until_recovered"])
@pytest.mark.parametrize("failure", ["write_fails", "write_cancelled_before_it_landed", "write_cancelled_after_it_landed"])
@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_failed_record_write_after_the_commit_releases_the_slot_keeps_the_file_and_the_fields_and_says_the_beat_was_not_stored(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, beat: str, failure: str, recovery: str, mute: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = _hosted(ticket)
    before = _read_lesson(world, lesson_id)
    flaky = _Flaky(world, monkeypatch)
    flaky.error = OSError if failure == "write_fails" else asyncio.CancelledError
    flaky.lands = failure == "write_cancelled_after_it_landed"

    def on_fail() -> None:
        if recovery == "first_write_only":
            flaky.failing = False
        if mute == "on_at_the_release":
            world.hearing.muted_agents.add(AGENT)  # the Captain mutes while the write fails: the release reads the mute

    flaky.on_fail, flaky.failing = on_fail, True
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)  # the write TASK was cancelled, not the caller: it is not raised

    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    live = world.service._beats.live
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
    assert _wav_of(world, meta).is_file() and (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # one commit, no discard
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()  # the slot is released, the lock is free
    assert feedback.recorded is True and feedback.measured == expected
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, expected, recording_ref(meta))  # the take record is S0's authority
    stays = "awaiting_attempt" if beat == "attempt" else "awaiting_retry"
    if failure == "write_cancelled_after_it_landed":  # memory follows what lesson.json holds: the beat is stored
        landed = _read_lesson(world, lesson_id)
        assert beat in landed["rounds"][0] and live.record == landed
        assert feedback.next_sentence == NEXT_SENTENCES["awaiting_model" if beat == "attempt" else "awaiting_phrase"]
        assert landed["pauses"] == [] and not live.muted_seen  # nothing took the slot back, so nothing read the mute
    else:
        assert feedback.next_sentence == f"{LISTEN_NOT_STORED} {NEXT_SENTENCES[stays]}"
        assert live.record["state"] == stays and beat not in live.record["rounds"][0]  # the state is unchanged
        assert any(
            item.levelno == logging.ERROR and meta.recording_id in item.getMessage() and "not stored" in item.getMessage() for item in caplog.records
        )  # an ERROR names the recording id
        pause = [{"seen_at": _iso(_at(1)), "beat": beat, "seen_by": "complete_play"}]  # the completion's own name (A119), not begin_beat's
        if mute == "on_at_the_release" and recovery == "first_write_only":  # the take-back's pause could be written
            assert _read_lesson(world, lesson_id)["pauses"] == pause and live.muted_seen
        else:  # nothing was written (or the pause could not be): the record is as last written and the mute is not acknowledged
            assert _read_lesson(world, lesson_id) == before == live.record and not live.muted_seen
    flaky.failing = False
    world.hearing.muted_agents.clear()
    next_beat = "listen" if failure == "write_cancelled_after_it_landed" else "play"  # the beat that landed moved the state on; the one that did not is played again
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, next_beat), 5), BeatTicket)  # not busy


@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_play_with_no_take_stores_its_beat_with_no_take_id_record_or_verdict_gives_no_fields_and_keeps_its_file_all_the_same(
    world: World, monkeypatch: pytest.MonkeyPatch, beat: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    takes = world.parts["practice_records"]

    def record_path(take: Any) -> str:
        raise AssertionError("the path of a record was asked for a play that has no take")

    monkeypatch.setattr(takes, "record_path", record_path)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    phrase = _performed(_request_of("A4", "C5" if beat == "attempt" else "B4"))[0]
    outcome = _hosted(ticket)

    fields, feedback = await world.service.complete_play(ticket, take=None, phrase=phrase, outcome=outcome)

    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    record = _read_lesson(world, lesson_id)
    block = record["rounds"][0][beat]
    assert fields is None  # the take record is S0's, and there is none
    assert (block["take_id"], block["record"], block["measured"], block["notes"]) == (None, None, expected, _stored_notes(played))  # the figures are hers all the same
    assert block.get("remarks_take_id", "absent") == (None if beat == "attempt" else "absent")  # the attempt names no take whose messages are remarks
    if beat == "retry":
        assert record["rounds"][0]["verdict"] is None  # nothing to bind a verdict to, so none is followed
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
    assert _sidecar_of(world, meta)["source"] == {"instrument": None, "state_sha256": None, "take_id": None}  # the commit is not skipped
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set()) and block["recording"]["status"] == "kept"
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_model" if beat == "attempt" else "awaiting_phrase"], recorded=True, measured=expected)


@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_record_path_that_cannot_be_made_is_a_warning_and_the_beat_stands_without_it_and_without_a_verdict_to_follow(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, beat: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    takes = world.parts["practice_records"]

    def record_path(take: Any) -> str:
        raise RuntimeError("the callsign registry is down")

    asked = _asking(world, monkeypatch)
    monkeypatch.setattr(takes, "record_path", record_path)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = _hosted(ticket)

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)

    played, against = (ATTEMPT_WRONG, "phrase") if beat == "attempt" else (RIGHT, "model")
    expected = _expected_play_figures(lesson_id, played, beat=against)
    record = _read_lesson(world, lesson_id)
    block = record["rounds"][0][beat]
    assert (block["take_id"], block["record"], block["measured"]) == (made.take.take_id, None, expected)  # the take is named, the path is not
    assert record["state"] == ("awaiting_model" if beat == "attempt" else "awaiting_phrase") and block["recording"]["status"] == "kept"  # and the beat stands
    if beat == "retry":
        assert record["rounds"][0]["verdict"] is None  # a pending verdict with no path to read would show pending for ever
    assert asked == []  # so nothing is asked of a take record that has no path
    warned = [item.getMessage() for item in caplog.records if item.levelno == logging.WARNING and made.take.take_id in item.getMessage()]
    assert len(warned) == 1 and f"round 1 of lesson {lesson_id}" in warned[0] and beat in warned[0]  # a WARNING names the take and the round
    assert not [item for item in caplog.records if item.levelno >= logging.ERROR]
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": beat}, lesson_id, expected, block["recording"])
    assert feedback.recorded is True and feedback.measured == expected


@pytest.mark.parametrize("state", ["awaiting_attempt", "awaiting_retry"])
async def test_a_play_in_a_lesson_whose_round_holds_no_block_to_measure_against_stores_no_figure_and_logs_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, state: str
) -> None:
    lesson_id = await _lesson_in(world, state)  # a state built by hand: no phrase block, and no model block
    measured = _spy_on_measure(monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    beat = ticket.beat

    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, _hosted(ticket))

    block = _read_lesson(world, lesson_id)["rounds"][0][beat]
    assert measured == [] and block["measured"] is None and block["recording"]["status"] == "kept"  # nothing to measure against: not even asked
    assert feedback.measured is None and "measured" not in feedback.as_result() and fields.measured is None and fields.recording == block["recording"]
    assert [item for item in caplog.records if item.levelno >= logging.WARNING] == []  # no log at all: that is no measurement, not a failure


@pytest.mark.parametrize("held", [None, {"listen_id": "listen-1"}, {"listen_id": "listen-1", "heard": []}], ids=["no_block", "block_without_heard", "empty_heard"])
@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_block_that_holds_no_heard_phrase_is_no_measurement_and_no_log(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, beat: str, held: dict[str, Any] | None
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    _place(world, **{"phrase" if beat == "attempt" else "model": held})
    measured = _spy_on_measure(monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")

    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, _hosted(ticket))

    assert measured == [] and _read_lesson(world, lesson_id)["rounds"][0][beat]["measured"] is None and feedback.measured is None and fields.measured is None
    assert [item for item in caplog.records if item.levelno >= logging.WARNING] == []


@pytest.mark.parametrize("heard", [[{"note": "A4"}], ["not a note"], "text", 7], ids=["note_without_fields", "item_not_a_note", "text", "number"])
@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_stored_phrase_that_is_no_heard_phrase_is_an_error_and_the_beat_stands_without_its_figures(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, beat: str, heard: Any
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    _place(world, **{"phrase" if beat == "attempt" else "model": {"listen_id": "listen-1", "heard": heard}})
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, _hosted(ticket))

    record = _read_lesson(world, lesson_id)
    block = record["rounds"][0][beat]
    assert block["measured"] is None and block["recording"]["status"] == "kept" and block["take_id"] == made.take.take_id  # the beat stands
    assert record["state"] == ("awaiting_model" if beat == "attempt" else "awaiting_phrase")
    assert feedback.recorded is True and feedback.measured is None and fields.measured is None and fields.recording == block["recording"]
    errors = [item.getMessage() for item in caplog.records if item.levelno == logging.ERROR]
    assert len(errors) == 1 and "could not be measured" in errors[0] and lesson_id in errors[0] and beat in errors[0]  # and an ERROR says what was not


def test_a_live_lesson_that_still_holds_a_close_answers_the_closed_sentence_with_the_not_stored_prefix_when_applicable() -> None:
    reservation = Reservation("rec-20261201T030000Z-aaaaaaaa", LESSON_D, "agent_synth", Path("rec-a.wav"))
    ticket = BeatTicket(LESSON_D, 1, "attempt", "play", reservation)
    lesson = lesson_module._Open(LESSON_D, LessonMachine(LESSON_D, retention=False), {"lesson_id": LESSON_D}, started=0.0, active=0.0, ticket=ticket)
    figures = {"stats": {"note_errors": 1}}
    settled = lesson_module._Settled(committed=True, measured=figures)
    feedback = lesson_module._feedback_of

    assert feedback(settled, lesson, ticket, stored=True) == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=figures)  # control: no close held
    for closing in ("captain_end", "expired"):
        held = dataclasses.replace(lesson, closing=closing)
        assert feedback(settled, held, ticket, stored=True) == LessonFeedback(CLOSED_SENTENCE, recorded=True, measured=figures)  # begin_beat is busy: no beat comes next
        assert feedback(settled, held, ticket, stored=False) == LessonFeedback(f"{LISTEN_NOT_STORED} {CLOSED_SENTENCE}", recorded=True, measured=figures)
    assert feedback(lesson_module._Settled(stale=True), dataclasses.replace(lesson, closing="expired"), ticket, stored=True) == LessonFeedback(CLOSED_SENTENCE, recorded=False)


# -- L4b2b4: the retention beat (A90, A91, A117, A122, A124): the play of the check that opens a lesson on a phrase she has had lessons on ---------

RETENTION_SENTENCE = NEXT_SENTENCES["retention_check"].replace("<phrase>", "Twinkle, phrase 1")  # what she is told while the check is open
THE_MODEL = [dataclasses.asdict(note) for note in MODEL.notes]  # the ``slurred`` track as S1 segments it: every field of every note, as lesson.json holds them
RETENTION_ROUND_0 = {"round": 0, "beat": "retention"}  # what a retention take's ``round`` holds besides its lesson id


async def _previous_with_a_model(world: World, lesson_id: str = LESSON_C, *, shape: str = "full", **over: Any) -> SimpleNamespace:
    """The previous lesson on the phrase ``START_ARGS`` name, whose heard phrase and model are the ``slurred`` track as S1 segments it:
    ``_lesson``'s own ``HEARD`` lacks ``pitch_spread_cents`` and ``timed_by``, so ``heard_phrase`` cannot rebuild it, and a retention
    check over it takes the ERROR path. This is what a check is measured against with a figure. ``over`` goes to ``_lesson``."""
    lesson = await _lesson(world, lesson_id, shape=shape, **{"phrase_key": "twinkle-phrase-1", **over})
    for item in lesson.state["rounds"]:
        for beat in ("phrase", "model"):
            if beat in item:
                item[beat] = {**item[beat], "heard": copy.deepcopy(THE_MODEL)}
    await world.store.write_lesson(lesson_id, lesson.state)
    return lesson


async def _in_retention_check(world: World) -> str:
    """The id of a lesson open in its retention check, over a previous lesson whose model can be measured against."""
    await _previous_with_a_model(world)
    lesson_id = (await _start(world))["lesson_id"]
    assert world.service._beats.live.machine.state == "retention_check"  # premise
    return lesson_id


def _against_the_previous_model(played: tuple[tuple[int, float, float], ...]) -> dict[str, Any]:
    """The measured block of ``played`` against the model of ``_previous_with_a_model``: round 1's ``model`` block of ``_lesson``,
    whose listen id is ``listen-2``. Asked of S1's comparison and ``progress.lesson_stats`` directly (``_expected_figures``)."""
    return _expected_figures(LESSON_C, MODEL, played, listen_id="listen-2")


def _retention_fields(lesson_id: str, figures: dict[str, Any] | None, recording: dict[str, Any] | None) -> TakeLessonFields:
    return TakeLessonFields({"lesson_id": lesson_id, **RETENTION_ROUND_0}, lesson_id, figures, recording)


@pytest.mark.parametrize("case", ["unmuted", "muted", "host_busy"])
async def test_the_retention_play_stores_its_beat_when_it_was_played_and_is_an_event_of_the_check_when_it_was_not(
    world: World, monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    # L4b2b4 replaces A124's interim (a release with nothing stored): a played retention phrase is now stored in the retention block and
    # measured, and the two failure cases (a mute, a host that did not play) are one entry in the retention block's events and no round 0.
    lesson_id = await _in_retention_check(world)
    before = _read_lesson(world, lesson_id)
    assert (before["state"], before["rounds"], before["retention"]["status"], before["retention"]["events"]) == ("retention_check", [], "pending", [])  # premise: no round 0 exists
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(1)
    ticket = await _play_ticket(world.service)
    assert (ticket.beat, ticket.round) == ("retention", 0)
    made = await _a_take(world, "A4", "B4")
    outcome = _row_play_status("busy")(ticket) if case == "host_busy" else _hosted(ticket)  # the host played it and wrote its file, or it was busy
    if case == "muted":
        world.hearing.muted_agents.add(AGENT)
    world.clock.now = _at(5)
    published, announced = len(world.records.published), len(world.events.sent)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    assert (live.ticket, live.closing, live.active) == (None, None, _at(5)) and live.record == record  # the slot is released and the completion moved the idle clock
    assert len(world.records.published) == published + 1  # the record is written, an event only or a beat
    if case == "unmuted":
        figures = _against_the_previous_model(RIGHT)
        (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"]
        assert (record["state"], [item["round"] for item in record["rounds"]]) == ("awaiting_phrase", [1])  # the check is done, and round 1 opens
        assert record["retention"] == {
            **before["retention"], "status": "measured", "take_id": made.take.take_id, "record": _the_take_path(made.take),
            "notes": _stored_notes(RIGHT), "measured": figures, "recording": recording_ref(meta),
        }  # the beat is merged into the block, which keeps what it held
        assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=figures)
        assert fields == _retention_fields(lesson_id, figures, record["retention"]["recording"])
        assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set()) and _wav_of(world, meta).is_file()
        assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]
    else:
        status = "muted" if case == "muted" else "busy"
        assert (record["state"], record["rounds"], live.machine.state) == ("retention_check", [], "retention_check")  # no round 0, and the check is still open
        assert record["retention"] == {**before["retention"], "events": [_failure(status, at=_at(5), beat="retention")]}  # one entry, and no beat
        assert feedback == LessonFeedback(PAUSE_SENTENCE if case == "muted" else RETENTION_SENTENCE, recorded=False)
        assert fields == _retention_fields(lesson_id, None, None)  # a take was opened, so it has its fields: with no figure and no recording
        assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set()) and not ticket.reservation.path.exists()
        assert [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == []  # the file is discarded, never kept
        assert len(world.events.sent) == announced  # a pause is no event, and nothing was announced for a beat that was not taken
        # a first-seen mute is one pause, by this call, against the beat the lesson waits for
        assert record["pauses"] == ([{"seen_at": _iso(_at(5)), "beat": "retention", "seen_by": "complete_play"}] if case == "muted" else [])
    world.clock.now = _at(24, 59)  # without the completion the lesson ran out at minute 21; the idle minutes now run to minute 25
    assert (await world.service.snapshot())["status"] == "open"
    world.clock.now = _at(25, 1)
    assert await world.service.snapshot() is None and _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(25))


@pytest.mark.parametrize("outcome", ["a_beat", "no_beat"])
@pytest.mark.parametrize("held", ["captain_end", "expired"])
async def test_a_close_held_back_during_the_retention_play_is_applied_by_the_completions_own_write(
    world: World, monkeypatch: pytest.MonkeyPatch, held: str, outcome: str
) -> None:
    # L4b2b4 replaces A124's interim (the close was applied by the ticket's release): the retention play goes the way of the attempt's and
    # the retry's, so the beat, or the failure, is stored first and then the close ends the lesson in the same write (A118).
    world.config.idle_minutes, world.config.max_minutes = 20, 10
    lesson_id = await _in_retention_check(world)
    world.clock.now = _at(9)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    hosted = _hosted(ticket) if outcome == "a_beat" else _row_play_silent(ticket)
    await _hold_close(world, lesson_id, held)
    before = _read_lesson(world, lesson_id)
    seen = _watched(world, monkeypatch)
    writes = _counting_writes(world, monkeypatch)
    published, announced = len(world.records.published), len(world.events.sent)
    world.clock.now = _at(12)

    fields, feedback = await _finish(world.service, ticket, made, hosted)

    record = _read_lesson(world, lesson_id)
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", "captain" if held == "captain_end" else "expired", _iso(_at(12)))  # when the play completed
    assert writes == [lesson_id] and len(world.records.published) == published + 1  # one write
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]  # and one lesson_changed
    assert world.service._beats.live is None and parse_lesson(world.records.published[-1]["content"]) == record  # the entry is the closed record
    if outcome == "a_beat":
        figures = _against_the_previous_model(RIGHT)
        assert (record["retention"]["status"], record["retention"]["measured"], record["retention"]["recording"]["status"]) == ("measured", figures, "kept")  # the beat is stored first
        # round 1 was opened by the beat, and the close ends it as an End after any retry does: closed by the lesson's end, not completed
        assert [(item["round"], item["closed_by"], item["completed"], item["ended_at"]) for item in record["rounds"]] == [(1, "lesson_end", False, _iso(_at(12)))]
        assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=True, measured=figures)
        assert fields == _retention_fields(lesson_id, figures, record["retention"]["recording"])
        assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())
    else:
        # a lesson that ends in its retention check keeps it pending, has no round to close, and the failure is the check's own entry
        assert record["rounds"] == [] and record["retention"] == {**before["retention"], "events": [_failure("silent", at=_at(12), beat="retention")]}
        assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and fields == _retention_fields(lesson_id, None, None)
        assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())


async def test_complete_play_takes_the_ticket_of_a_play_and_nothing_else_and_leaves_what_it_was_given_untouched(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _start(world, retention_check=False)
    seen = _watched(world, monkeypatch)
    listen = await _ticket(world.service)
    phrase = _performed(_request_of("A4", "C5"))[0]

    for ticket in (listen, None, "a ticket", object()):
        for completing in (world.service, world.service._beats):
            with pytest.raises(ValueError, match="takes the ticket of a play"):
                await completing.complete_play(ticket, take=None, phrase=phrase, outcome=None)

    assert world.service._beats.live.ticket is listen and seen.discarded == [] and _held(world) == {listen.reservation.recording_id}  # the listen's ticket is as it was
    assert (await _completed(world.service, listen, _heard(listen))).recorded is True  # and still completes as a listen


@pytest.mark.parametrize("ticket_is", ["live", "stale"])
@pytest.mark.parametrize("derivation", ["the_predicate", "the_unkept_reason", "a_phrase_with_no_notes", "a_take_with_no_host"])
async def test_a_derivation_of_the_play_plan_that_raises_is_covered_by_the_clean_up_and_then_reaches_the_caller(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, derivation: str, ticket_is: str
) -> None:
    lesson_id = await _in_attempt(world)
    seen = _watched(world, monkeypatch)
    world.clock.now = _at(5)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    if ticket_is == "stale":
        world.clock.now = _at(26)
        assert await world.service.snapshot() is None  # begun more than the idle minutes ago: the bound closes the lesson, and the slot no longer holds it
        caplog.clear()  # its ERROR names the recording too: what the completion logs is what is asked below
    before = (_read_lesson(world, lesson_id), _written(world))  # taken before the host writes its file: that file is what a discard removes
    outcome = _hosted(ticket)
    assert _held(world) == {ticket.reservation.recording_id} and ticket.reservation.path.is_file()  # premise: what a leak would leave behind

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("a bug in what the plan derives")

    raised, over = RuntimeError, {}
    if derivation == "the_predicate":
        monkeypatch.setattr(lesson_module.lesson_beats, "play_event", broken)  # ``taken``, read at ``muted=False`` before the step
    elif derivation == "the_unkept_reason":
        monkeypatch.setattr(lesson_module, "_unkept_play", broken)
    elif derivation == "a_phrase_with_no_notes":
        raised, over = AttributeError, {"phrase": None}  # the notes she played are read inside the clean-up too
    else:
        raised, over = AttributeError, {"take": SimpleNamespace(take_id=made.take.take_id)}  # a take with no host to say what instrument sounded
    world.clock.now = _at(6 if ticket_is == "live" else 27)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        with pytest.raises(raised):
            await _finish(world.service, ticket, made, outcome, **over)

    beats = world.service._beats
    assert not beats._lock.locked() and (beats.live is None or (beats.live.ticket, beats.live.closing) == (None, None))  # the lock and the slot are free
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set())  # discarded once, and never committed
    assert not ticket.reservation.path.exists() and [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == []
    assert (_read_lesson(world, lesson_id), _written(world)) == before  # nothing was written, published or announced
    errors = [entry for entry in caplog.records if entry.levelno == logging.ERROR and ticket.reservation.recording_id in entry.getMessage()]
    assert bool(errors) is (ticket_is == "live")  # a ticket still in the slot is released, and an ERROR names the recording it did not store
    monkeypatch.undo()
    if ticket_is == "live":
        again = await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "play"), 5)
        assert isinstance(again, BeatTicket)  # the next beat is not busy
        await _finish(world.service, again, await _a_take(world, "A4", "C5"), _hosted(again))
        assert _read_lesson(world, lesson_id)["state"] == "awaiting_model"  # and the lesson goes on from where it was


@pytest.mark.parametrize("row", ["taken", "silent"])
async def test_a_completion_of_the_live_play_ticket_resets_the_idle_clock_taken_or_not_and_a_refusal_or_a_read_does_not(world: World, row: str) -> None:
    lesson_id = await _in_attempt(world)
    world.clock.now = _at(1)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    assert world.service._beats.live.active == _at(1)  # premise: the beat began at minute 1
    world.clock.now = _at(3)
    assert (await world.service.begin_beat(AGENT, THREAD, "play")).code == "busy"  # a refusal is not activity
    assert (await world.service.snapshot())["status"] == "open" and world.service._beats.live.active == _at(1)  # nor is a read
    world.clock.now = _at(15)

    await _finish(world.service, ticket, made, _hosted(ticket) if row == "taken" else _row_play_silent(ticket))

    assert world.service._beats.live.active == _at(15)  # the completion moved it, not the beat's start
    world.clock.now = _at(34, 59)  # without the completion the lesson ran out at minute 21; the idle minutes now run to minute 35
    assert (await world.service.snapshot())["status"] == "open"
    world.clock.now = _at(35, 1)
    assert await world.service.snapshot() is None
    assert _read_lesson(world, lesson_id)["ended_at"] == _iso(_at(35))


def _with_takes(world: World, rows: list[Any]) -> PracticeRecordService:
    """The world's lesson service rebuilt over a real take-record service that reads ``rows`` as the Captain's thread (it binds a verdict
    from them) at the lesson's clock; ``world.service`` and ``world.parts`` are the rebuilt ones."""
    takes = PracticeRecordService(world.records, _StubThreads(rows), _Callsigns(), clock=world.clock, records=world.records)
    world.parts = {**world.parts, "practice_records": takes}
    world.service = LessonService(**world.parts)
    return takes


def _expected_play_figures_in(lesson_id: str, round_: int, played: tuple[tuple[int, float, float], ...], *, beat: str, listen_id: str) -> dict[str, Any]:
    figures = _expected_play_figures(lesson_id, played, beat=beat, listen_id=listen_id)
    figures["against"]["round"] = round_
    return figures


async def test_a_whole_round_is_stored_measured_and_named_to_the_take_records_and_the_next_write_shows_the_verdict_s0_bound(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rows: list[Any] = []
    takes = _with_takes(world, rows)
    asked = _asking(world, monkeypatch)
    sources: list[dict[str, Any]] = []
    real_payload = lesson_module.lesson_changed_payload

    def payload(record: Any, **kwargs: Any) -> Any:
        sources.append(copy.deepcopy(record))
        return real_payload(record, **kwargs)

    monkeypatch.setattr(lesson_module, "lesson_changed_payload", payload)
    lesson_id = (await _start(world, retention_check=False))["lesson_id"]
    service = world.service

    # Beat 1: the Captain plays the phrase and she listens (S1 hears A4, then B4).
    world.clock.now = _at(1)
    ticket = await _ticket(service)
    item = _heard(ticket, "slurred")
    item.result["listen_id"] = "listen-phrase"
    await _completed(service, ticket, item)

    # Beat 2: her attempt, whose second note is wrong. S0 opens the take, the host plays, the lesson names its record and figures, S0 closes it.
    world.clock.now = _at(2)
    ticket = await _play_ticket(service)
    attempt = await _a_take(world, "A4", "C5", takes=takes)
    outcome = _hosted(ticket)
    world.clock.now = _at(2, 30)
    asked.clear()
    fields, feedback = await _finish(service, ticket, attempt, outcome)

    figures = _expected_play_figures(lesson_id, ATTEMPT_WRONG, beat="phrase", listen_id="listen-phrase")
    record = _read_lesson(world, lesson_id)
    block = record["rounds"][0]["attempt"]
    assert block["measured"] == figures and figures["against"] == {"lesson_id": lesson_id, "round": 1, "beat": "phrase", "listen_id": "listen-phrase"}
    assert block["record"] == _the_take_path(attempt.take) and block["recording"]["status"] == "kept" and asked == []  # no verdict is pending yet to read
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_model"], recorded=True, measured=figures)
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "attempt"}, lesson_id, figures, block["recording"])
    attempt_path = await takes.close_take(attempt.take, "played", played_s=outcome.played_s, peak_dbfs=outcome.peak_dbfs, lesson=fields)
    take_record = pr._take_of(world.records.entries[attempt_path])
    assert attempt_path == block["record"]  # the path the lesson named before the take wrote its record is the path it wrote it at
    assert (take_record["measured"], take_record["recording"]) == (block["measured"], block["recording"])  # one set of figures, one ref, in both records
    assert (take_record["round"], take_record["session"], take_record["audio_kept"], take_record["practice"]) == (fields.round, lesson_id, False, None)
    assert [data for _, data in world.events.sent][-1] == lesson_changed_payload(record) and (await service.snapshot())["last_measured"] == {
        "round": 1, "beat": "attempt", "stats": figures["stats"],
    }

    # Beat 3: the Captain plays the correction and she listens: her attempt is measured against it (the listen of S1's own tool answers it).
    world.clock.now = _at(3)
    ticket = await _ticket(service)
    item = _heard(ticket, "slurred")
    item.result["listen_id"] = "listen-model"
    feedback = await _completed(service, ticket, item)
    against_model = _expected_figures(lesson_id, MODEL, ATTEMPT_WRONG, listen_id="listen-model")
    record = _read_lesson(world, lesson_id)
    assert feedback.measured == against_model == record["rounds"][0]["model"]["attempt_vs_model"]
    assert (await service.snapshot())["last_measured"] == {"round": 1, "beat": "model", "stats": against_model["stats"]}

    # Beat 4: her retry, played right. The take record does not exist yet, so the verdict is pending, and read once, for this very path.
    world.clock.now = _at(4)
    ticket = await _play_ticket(service)
    retry = await _a_take(world, "A4", "B4", takes=takes)
    outcome = _hosted(ticket)
    world.clock.now = _at(4, 30)
    asked.clear()
    announced = len(world.events.sent)
    fields, feedback = await _finish(service, ticket, retry, outcome)

    retry_path = _the_take_path(retry.take)
    retry_figures = _expected_play_figures(lesson_id, RIGHT, beat="model", listen_id="listen-model")
    record = _read_lesson(world, lesson_id)
    first, second = record["rounds"]
    assert first["retry"]["measured"] == retry_figures and first["retry"]["record"] == retry_path and first["retry"]["take_id"] == retry.take.take_id
    assert first["verdict"] == {"take_id": retry.take.take_id, "status": "pending"}  # stored pending, read in this very write: the take has no record yet, so it stays
    assert asked == [retry_path]
    assert (first["completed"], first["closed_by"], first["ended_at"]) == (True, "retry", _iso(_at(4, 30)))  # the retry completes its round
    assert (second["round"], second["started_at"], second["closed_by"]) == (2, _iso(_at(4, 30)), None) and record["state"] == "awaiting_phrase"  # and opens the next
    assert record["summary"] == {"rounds_completed": 1, "first_attempt": figures["stats"], "best_retry": retry_figures["stats"]}
    assert (figures["stats"]["note_errors"], retry_figures["stats"]["note_errors"]) == (1, 0)  # premise: the two differ
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=retry_figures)
    assert fields == TakeLessonFields({"lesson_id": lesson_id, "round": 1, "beat": "retry"}, lesson_id, retry_figures, first["retry"]["recording"])
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)] and sources[-1] == record
    snapshot = await service.snapshot()
    assert snapshot["last_measured"] == {"round": 1, "beat": "retry", "stats": retry_figures["stats"]} and _hxi_problems(snapshot) == []
    assert snapshot["round"] == 2 and _hxi_problems(world.events.sent[-1][1], snapshot=False) == []
    content = world.records.published[-1]["content"]
    assert parse_lesson(content) == record  # the entry is rendered from the record, and reads back to it
    (row,) = [line for line in content.splitlines() if line.startswith("| 1 |")]
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert cells[:3] == ["1", "1", "0"] and cells[-1] == "pending"  # the round, the note errors of the attempt and of the retry, the verdict
    assert str(world.root) not in json.dumps(record) and ".wav" not in json.dumps(record) and ".wav" not in content  # a recording is its ref, never a path
    assert await takes.close_take(retry.take, "played", played_s=outcome.played_s, peak_dbfs=outcome.peak_dbfs, lesson=fields) == retry_path

    # The Captain answers the retry in the thread; a lesson write before the next take only finds the take record still pending.
    rows.append(_row("m1", _at(4, 45), metadata={}))
    world.clock.now = _at(5)
    ticket = await _ticket(service)
    asked.clear()
    item = _heard(ticket, "slurred")
    item.result["listen_id"] = "listen-phrase-2"
    await _completed(service, ticket, item)
    assert asked == [retry_path] and _read_lesson(world, lesson_id)["rounds"][0]["verdict"]["status"] == "pending"

    # Her next attempt: its take's request binds the retry take's verdict in S0, and the lesson write that follows shows it bound.
    world.clock.now = _at(6)
    ticket = await _play_ticket(service)
    following = await _a_take(world, "A4", "B4", takes=takes)  # S0 binds the Captain's words to the retry take as it opens this one
    assert pr._take_of(world.records.entries[retry_path])["verdict"]["status"] == "bound"  # premise: S0's own binding, not the lesson's
    world.clock.now = _at(6, 30)
    asked.clear()
    announced = len(world.events.sent)
    await _finish(service, ticket, following, _hosted(ticket))

    record = _read_lesson(world, lesson_id)
    assert record["rounds"][0]["verdict"] == {"take_id": retry.take.take_id, "status": "bound"} and asked == [retry_path]
    assert service._beats.live.record == record  # memory
    assert sources[-1] == record and [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]  # the record lesson_changed is made from
    assert parse_lesson(world.records.published[-1]["content"]) == record  # and the entry
    assert record["rounds"][1]["attempt"]["measured"] == _expected_play_figures_in(lesson_id, 2, RIGHT, beat="phrase", listen_id="listen-phrase-2")  # round 2's own phrase
    (row,) = [line for line in world.records.published[-1]["content"].splitlines() if line.startswith("| 1 |")]
    assert [cell.strip() for cell in row.strip("|").split("|")][-1] == "bound"
    for kind, data in world.events.sent:
        assert kind is not EventType.LESSON_CHANGED or _hxi_problems(data, snapshot=False) == []  # every lesson_changed is what the HXI reads
    assert not [item for item in caplog.records if item.levelno >= logging.ERROR]


_CANCEL_POINTS = (
    "the_lock_wait", "the_commit", "the_discard", "the_removal_listing", "the_verdict_read", "before_the_write", "a_failing_write",
    "after_the_write_landed", "the_publication",
)


@pytest.mark.parametrize(
    ("where", "beat"),
    [(where, beat) for where in _CANCEL_POINTS for beat in ("attempt", "retry") if (where, beat) != ("the_verdict_read", "attempt")],
)  # an attempt's write has no pending verdict to read: the retry's own is the one
async def test_a_complete_play_cancelled_at_each_await_of_its_unit_still_runs_the_unit_whole_and_leaks_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, where: str, beat: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    taken = where != "the_discard"  # the discard is parked on a play that was silent
    outcome = _hosted(ticket) if taken else _row_play_silent(ticket)
    lock, announced = world.service._lock, len(world.events.sent)
    before = _read_lesson(world, lesson_id)
    kept_before = len(await _recordings_of(world, lesson_id))
    if where == "the_lock_wait":
        await lock.acquire()  # another change holds the lock
        reached, release = asyncio.Event(), asyncio.Event()
        release.set()
    elif where in ("the_commit", "the_discard"):
        reached, release = _park(monkeypatch, world.store, "commit" if where == "the_commit" else "discard_uncommitted")
    elif where == "the_removal_listing":
        reached, release = _park(monkeypatch, world.store, "list_recordings")
    elif where == "the_verdict_read":
        reached, release = _park(monkeypatch, world.parts["practice_records"], "verdict_status")
    else:
        reached, release = _gate(
            world,
            monkeypatch,
            {"before_the_write": "before_the_lesson_json_write", "a_failing_write": "failing_lesson_json_write",
             "after_the_write_landed": "after_the_lesson_json_landed", "the_publication": "in_the_publication"}[where],
        )
    task = asyncio.create_task(_finish(world.service, ticket, made, outcome))
    if where == "the_lock_wait":
        await asyncio.sleep(0.05)  # the unit waits for the lock
        assert not task.done() and lock.locked()
        task.cancel()
        await asyncio.sleep(0.01)
        assert not task.done()  # the cancellation is raised once the unit is whole
        lock.release()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert task.cancelled()
    else:
        await _cancelled_while_parked(task, reached, release)

    landed = where != "a_failing_write"
    stored = landed and taken
    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    done, stays = ("awaiting_model" if beat == "attempt" else "awaiting_phrase"), ("awaiting_attempt" if beat == "attempt" else "awaiting_retry")
    assert live.record == record  # memory is disk, whichever await it was cancelled at
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set()  # the slot is clean and no reservation leaks
    assert (beat in record["rounds"][0]) is stored and record["state"] == (done if stored else stays)
    assert len(record["rounds"][0]["events"]) == len(before["rounds"][0]["events"]) + (1 if landed and not taken else 0)  # the silent play's failure, when it landed
    assert not lock.locked()
    assert (await asyncio.wait_for(world.service.snapshot(), 5))["status"] == "open"  # the lock is free
    recordings = len(await _recordings_of(world, lesson_id)) - kept_before
    if taken:  # the file is kept: its commit ran once, and nothing was discarded
        assert (seen.committed, seen.discarded, recordings) == ([ticket.reservation], [], 1)
    else:
        assert (seen.committed, seen.discarded, recordings) == ([], [ticket.reservation], 0)
    assert len(world.events.sent[announced:]) == (1 if stored else 0)  # lesson_changed for a beat that was written, and for nothing else
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen" if stored else "play"), 5), BeatTicket)  # and the slot is free


@pytest.mark.parametrize("beat", ["attempt", "retry"])
async def test_a_complete_play_cancelled_while_it_releases_the_slot_still_releases_it_and_then_raises(
    world: World, monkeypatch: pytest.MonkeyPatch, beat: str
) -> None:
    lesson_id = await (_in_attempt(world) if beat == "attempt" else _in_retry(world))
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5" if beat == "attempt" else "B4")
    outcome = _hosted(ticket)
    flaky = _Flaky(world, monkeypatch)
    flaky.failing = True
    flaky.on_fail = lambda: world.hearing.muted_agents.add(AGENT)  # the release will read a mute and try to write its pause
    real_list, listed = world.store.list_recordings, []
    reached, release = asyncio.Event(), asyncio.Event()

    async def list_recordings(**kwargs: Any) -> Any:
        listed.append(None)
        if len(listed) == 2:  # the first is the completion's own write; the second is the release's pause being written
            reached.set()
            await release.wait()
        return await real_list(**kwargs)

    monkeypatch.setattr(world.store, "list_recordings", list_recordings)
    task = asyncio.create_task(_finish(world.service, ticket, made, outcome))
    await asyncio.wait_for(reached.wait(), 5)  # the completion's write has failed, and the release is under way
    assert flaky.failures == 1 and world.service._beats.live.ticket is ticket  # premise
    task.cancel()  # the caller is cancelled while it releases the slot
    await asyncio.sleep(0.01)
    assert not task.done()  # the release is finished first
    release.set()

    with pytest.raises(asyncio.CancelledError):
        await task

    flaky.failing = False
    live = world.service._beats.live
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set() and not world.service._beats._lock.locked()
    assert ticket.reservation.recording_id in [item.recording_id for item in await _recordings_of(world, lesson_id)]  # the committed file stays
    world.hearing.muted_agents.clear()
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "play"), 5), BeatTicket)


# -- L4b2b4: the model the retention check is measured against (A90): its own field of the start check, never written -------------------------


def test_the_retention_model_is_the_last_field_of_the_start_check_and_of_the_open_lesson_and_defaults_to_none() -> None:
    names = [field.name for field in dataclasses.fields(lesson_module.HistoryCheck)]
    assert names == ["ok", "findings", "previous", "lessons_on_phrase", "earlier_crews", "retention_unavailable", "reconcile", "retention_model"]
    bare = lesson_module.HistoryCheck(ok=True, findings=(), previous=None, lessons_on_phrase=0, earlier_crews={}, retention_unavailable=None, reconcile={})
    assert bare.retention_model is None
    assert "retention_model" not in bare.as_dict() and "retention_model" not in dataclasses.replace(bare, retention_model={"heard": [1]}).as_dict()
    assert [field.name for field in dataclasses.fields(lesson_module._Open)][-1] == "retention_model"
    opened = lesson_module._Open(LESSON_D, LessonMachine(LESSON_D, retention=False), {}, 0.0, 0.0)
    assert opened.retention_model is None and dataclasses.replace(opened, closing="expired", active=1.0).retention_model is None
    model = {"against": {}, "heard": []}
    assert dataclasses.replace(dataclasses.replace(opened, retention_model=model), ticket=None, active=5.0).retention_model is model  # a change of the lesson keeps it


async def test_the_check_carries_the_notes_her_retention_is_measured_against_in_a_field_as_dict_leaves_out(world: World) -> None:
    lesson = await _previous_with_a_model(world)
    check = await _check(world, phrase_key="twinkle-phrase-1")

    expected = {"against": {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}, "heard": THE_MODEL}
    assert check.retention_model == expected  # the model block's notes: its listen id is listen-2, the phrase block's is listen-1
    assert {key: value for key, value in check.retention_model["against"].items() if key != "listen_id"} == check.previous["retention_against"]
    stored = lesson.state["rounds"][0]["model"]["heard"]
    assert check.retention_model["heard"] == stored and check.retention_model["heard"] is not stored  # what lesson.json holds; the check reads its record afresh, so only the test below pins the deep copy
    names = ["ok", "findings", "previous", "lessons_on_phrase", "earlier_crews", "retention_unavailable", "reconcile"]
    as_dict = check.as_dict()
    assert list(as_dict) == names  # exactly the keys it had: the start check, lesson.json and the start answer do not change
    assert as_dict == {**{name: getattr(check, name) for name in names}, "findings": []} and as_dict["previous"] == check.previous
    assert "heard" not in json.dumps(as_dict) and json.loads(json.dumps(as_dict)) == as_dict
    check.retention_model["heard"][0]["midi"] = 0  # a change of what the check carries
    check.retention_model["against"]["round"] = 9
    assert (await _check(world, phrase_key="twinkle-phrase-1")).retention_model == expected  # reaches neither a later check nor the record
    assert _read_lesson(world, LESSON_C)["rounds"][0]["model"]["heard"] == THE_MODEL


async def test_the_retention_model_is_a_deep_copy_of_the_stored_notes_that_shares_nothing_with_the_record_it_is_made_from(world: World) -> None:
    # The check hands ``_retention_model`` a record it has just read, and nothing else holds that object, so only a direct call keeps it: the
    # test above compares with fixture data and reloads, and it passes when ``heard`` is the stored list itself.
    record = (await _previous_with_a_model(world)).state  # a plain dict kept here: the very object the model is made from
    kept = copy.deepcopy(record)
    stored = record["rounds"][0]["model"]["heard"]
    expected = {"against": {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}, "heard": THE_MODEL}

    model = lesson_module._retention_model(record)

    assert model == expected and record == kept  # premise: the model block's notes, and making the model changed nothing
    assert model["heard"] is not stored and all(note is not own for note, own in zip(model["heard"], stored, strict=True))  # no list, no note is the record's
    count = len(stored)
    model["heard"][0]["probe"] = True  # a change inside a note of the model, ...
    model["heard"].append({"probe": True})  # ... one of its list ...
    model["against"]["probe"] = True  # ... and one of its ``against``
    assert model["heard"][0]["probe"] and len(model["heard"]) == count + 1 and model["against"]["probe"]  # premise: the changes took
    assert record == kept  # reaches nothing the previous lesson's record holds
    again = lesson_module._retention_model(record)
    stored[0]["probe"] = True  # and a change of the record afterwards ...
    stored.append({"probe": True})
    assert again == expected  # ... reaches no model already made from it
    bare = copy.deepcopy(kept)
    del bare["rounds"][0]["model"]["listen_id"]
    assert lesson_module._retention_model(bare)["against"]["listen_id"] is None  # a block that names no listen still gives a model: ``get``, not a KeyError


async def test_the_model_is_the_block_the_check_names_the_last_model_with_notes_else_the_last_phrase(world: World) -> None:
    lesson = await _previous_with_a_model(world)
    first = lesson.state["rounds"][0]
    other = [dataclasses.asdict(note) for note in heard_by("open_a")[0].notes]
    second = copy.deepcopy(first)
    second.update(round=2, phrase={**first["phrase"], "listen_id": "listen-3"}, model={**first["model"], "listen_id": "listen-4", "heard": copy.deepcopy(other)})

    async def check_with(*rounds: dict[str, Any]) -> Any:
        await world.store.write_lesson(LESSON_C, {**lesson.state, "rounds": [copy.deepcopy(item) for item in rounds]})
        check = await _check(world, phrase_key="twinkle-phrase-1")
        assert (check.retention_model is None) == (check.previous["retention_against"] is None)  # the same block: one finder serves both
        if check.retention_model is not None:
            assert {key: value for key, value in check.retention_model["against"].items() if key != "listen_id"} == check.previous["retention_against"]
        return check

    check = await check_with(first, second)  # the last round's model
    assert check.retention_model == {"against": {"lesson_id": LESSON_C, "round": 2, "beat": "model", "listen_id": "listen-4"}, "heard": other}
    check = await check_with(first, {k: v for k, v in second.items() if k != "model"})  # the last round heard no model: an earlier round's model wins over the last phrase
    assert check.retention_model == {"against": {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}, "heard": THE_MODEL}
    check = await check_with(first, {**second, "model": {"listen_id": "listen-4", "heard": []}})  # a model with no notes is no model
    assert check.retention_model["against"]["round"] == 1 and check.retention_model["heard"] == THE_MODEL
    check = await check_with({k: v for k, v in first.items() if k != "model"}, {k: v for k, v in second.items() if k != "model"})  # no model at all: the last phrase
    assert check.retention_model == {"against": {"lesson_id": LESSON_C, "round": 2, "beat": "phrase", "listen_id": "listen-3"}, "heard": THE_MODEL}
    check = await check_with(*({k: v for k, v in item.items() if k not in ("model", "phrase")} for item in (first, second)))  # nothing heard
    assert (check.retention_model, check.previous["retention_against"]) == (None, None)
    assert (await check_with()).retention_model is None  # a lesson with no round


async def test_a_previous_lesson_that_only_heard_a_phrase_is_the_model_with_beat_phrase(world: World) -> None:
    await _previous_with_a_model(world, LESSON_A, shape="phrase")

    check = await _check(world, phrase_key="twinkle-phrase-1")

    assert check.retention_model == {"against": {"lesson_id": LESSON_A, "round": 1, "beat": "phrase", "listen_id": "listen-1"}, "heard": THE_MODEL}
    assert check.previous["retention_against"] == {"lesson_id": LESSON_A, "round": 1, "beat": "phrase"}


async def test_there_is_no_model_without_a_previous_lesson_of_this_crew_or_with_nothing_heard_in_it_and_then_no_check(world: World) -> None:
    assert (await _check(world, phrase_key="twinkle-phrase-1")).retention_model is None  # no lesson on the phrase at all
    await _previous_with_a_model(world, LESSON_A, timeline_id=EARLIER_TIMELINE)  # lessons of an earlier crew, and of none, are records and not her memories (D21-5)
    await _previous_with_a_model(world, LESSON_B, timeline_id=None)
    check = await _check(world, phrase_key="twinkle-phrase-1")
    assert (check.previous, check.retention_model, check.earlier_crews["lessons"]) == (None, None, 2)  # Z40: an earlier crew's lesson is no model to check against

    started = await _start(world)

    assert (started["state"], started["round"], _read_lesson(world, started["lesson_id"])["retention"]) == (
        "awaiting_phrase", 1, {"status": "not_applicable", "reason": "first lesson of this crew"},
    )  # no check comes first
    assert world.service._beats.live.retention_model is None


async def test_the_model_is_this_crews_last_lesson_and_not_a_newer_lesson_of_an_earlier_crew(world: World) -> None:
    await _previous_with_a_model(world, LESSON_C)
    await _previous_with_a_model(world, LESSON_D, timeline_id=EARLIER_TIMELINE)  # newer, but an earlier crew's: a record, not her memory

    check = await _check(world, phrase_key="twinkle-phrase-1")

    assert check.previous["lesson_id"] == LESSON_C and check.retention_model["against"]["lesson_id"] == LESSON_C
    assert check.earlier_crews["lessons"] == 1


async def test_a_previous_lesson_that_heard_nothing_gives_no_model_and_the_check_is_not_applicable(world: World) -> None:
    await _lesson(world, LESSON_B, shape="empty", phrase_key="twinkle-phrase-1")

    check = await _check(world, phrase_key="twinkle-phrase-1")
    started = await _start(world)

    assert (check.previous["retention_against"], check.retention_model) == (None, None)
    assert _read_lesson(world, started["lesson_id"])["retention"] == {"status": "not_applicable", "reason": NO_MODEL_SENTENCE}
    assert (started["state"], world.service._beats.live.retention_model) == ("awaiting_phrase", None)


async def test_a_previous_lesson_whose_model_recording_the_captain_removed_still_gives_the_model(world: World) -> None:
    lesson = await _previous_with_a_model(world)
    model_meta = lesson.metas["model"]

    await world.service.remove_recordings([model_meta.recording_id])

    ref = _read_lesson(world, LESSON_C)["rounds"][0]["model"]["recording"]
    assert ref["status"] == "removed" and _read_lesson(world, LESSON_C)["rounds"][0]["model"]["heard"] == THE_MODEL  # premise: only the ref was marked
    check = await _check(world, phrase_key="twinkle-phrase-1")
    assert check.ok and check.retention_model == {
        "against": {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}, "heard": THE_MODEL,
    }  # an explained removal is no finding, and the record keeps what she heard
    started = await _start(world)
    assert started["state"] == "retention_check" and world.service._beats.live.retention_model == check.retention_model


@pytest.mark.parametrize(
    "scenario", ["previous_with_a_model", "box_off", "first_ever", "previous_with_nothing_to_check", "newer_record_unreadable", "earlier_crew_only"]
)
async def test_the_open_lesson_holds_the_model_only_when_it_begins_in_its_retention_check_and_never_changes_it(
    world: World, scenario: str
) -> None:
    phrase = {"phrase_key": "twinkle-phrase-1"}
    if scenario in ("previous_with_a_model", "box_off"):
        await _previous_with_a_model(world)
    elif scenario == "previous_with_nothing_to_check":
        await _lesson(world, LESSON_C, shape="empty", **phrase)
    elif scenario == "newer_record_unreadable":
        await _previous_with_a_model(world, LESSON_B)
        await world.store.write_lesson(LESSON_D, {})
        (world.root / LESSON_D / "lesson.json").write_text("{torn", encoding="utf-8")
    elif scenario == "earlier_crew_only":
        await _previous_with_a_model(world, LESSON_A, timeline_id=EARLIER_TIMELINE)
    check = await _check(world, phrase_key="twinkle-phrase-1")

    started = await _start(world, retention_check=scenario != "box_off")

    live = world.service._beats.live
    begins_in_the_check = scenario == "previous_with_a_model"
    assert (live.machine.state == "retention_check") is begins_in_the_check
    if begins_in_the_check:
        assert live.retention_model == check.retention_model and live.retention_model is not None
    else:
        assert live.retention_model is None  # not the machine's, so not the lesson's: the box off, or a check that is not applicable
    if scenario in ("box_off", "newer_record_unreadable"):
        assert check.retention_model is not None  # premise: the history has a model, and this lesson has none of it
    model = live.retention_model
    if begins_in_the_check:  # nothing replaces, clears or writes it: not the Captain's skip, nor the next round, nor the record's rewrites
        await world.service.skip_retention(started["lesson_id"])
        assert world.service._beats.live.machine.state == "awaiting_phrase" and world.service._beats.live.retention_model is model
        await world.service.next_round(started["lesson_id"])
        assert world.service._beats.live.retention_model is model
        assert '"heard"' not in json.dumps(_read_lesson(world, started["lesson_id"]))


async def test_start_puts_the_model_in_neither_the_start_check_nor_the_record_nor_the_entry_nor_the_event(world: World) -> None:
    await _previous_with_a_model(world)
    clean = {"ok", "findings", "previous", "lessons_on_phrase", "earlier_crews", "retention_unavailable", "reconcile", "stasis_before"}

    answer = await _start(world)

    record = _read_lesson(world, answer["lesson_id"])
    assert set(answer["start_check"]) == clean == set(record["start_check"]) and answer["start_check"] == record["start_check"]
    (entry,) = world.records.published
    assert world.service._beats.live.retention_model is not None  # premise: the lesson holds the model
    for where in (json.dumps(answer), json.dumps(record), entry["content"], json.dumps(world.events.sent[0][1])):
        assert "retention_model" not in where and '"heard"' not in where  # A90: carried in memory only
    assert record["retention"]["events"] == [] and "events" in record["retention"]  # A91: the one thing the block gained


# -- L4b2b4: round 0 is the retention stage, never a round (A124) --------------------------------------------------------------------------


def _checking(**over: Any) -> dict[str, Any]:
    """A record in its retention check: pending, with no round (A91)."""
    pending = {
        "status": "pending", "previous_lesson_id": LESSON_C, "against": {"lesson_id": LESSON_C, "round": 1, "beat": "model"},
        "given": "phrase label only", "events": [],
    }
    return {**_round_record(), "state": "retention_check", "retention": pending, **over}


@pytest.mark.parametrize("status", ["busy", "muted", "silent", "discard_failed"])
def test_a_failure_of_the_retention_check_opens_no_round_0(status: str) -> None:
    machine = LessonMachine(LESSON_C, retention=True)
    record = _checking()
    started = lesson_module._Open(LESSON_C, copy.copy(machine), record, 0.0, 0.0)
    transition = machine.apply(Event("play_failed", at="t3", status=status))
    assert (transition.state, transition.round, transition.beat_round, transition.failure["beat"]) == ("retention_check", 0, 0, "retention")  # premise: round 0

    after = lesson_module._after(started, transition, "t3", muted=False, seen_at="t3")

    assert after["rounds"] == [] and after["state"] == "retention_check"  # round 0 is the retention stage: no round is made for it
    assert after == record  # and nothing else is changed: the failure is for ``with_failure`` to write into the check's own events
    assert record == _checking()  # the record it was given is not changed
    paused = lesson_module._after(started, transition, "t3", muted=True, seen_at="t4")
    assert paused["pauses"] == [{"seen_at": "t4", "beat": "retention", "seen_by": "status"}] and paused["rounds"] == []  # a mute seen is still one pause


@pytest.mark.parametrize("event", ["play_ok", "captain_skip_retention", "captain_next_round"])
def test_the_play_that_measures_the_check_and_the_skip_of_it_open_round_1(event: str) -> None:
    machine = LessonMachine(LESSON_C, retention=True)
    record = _checking()
    started = lesson_module._Open(LESSON_C, copy.copy(machine), record, 0.0, 0.0)
    transition = machine.apply(Event(event, at="t3"))
    assert (transition.state, transition.round) == ("awaiting_phrase", 1)  # premise

    after = lesson_module._after(started, transition, "t3", muted=False, seen_at="t3")

    assert after["rounds"] == [{"round": 1, "started_at": "t3", "ended_at": None, "completed": None, "closed_by": None, "events": []}]
    assert after["state"] == "awaiting_phrase" and after["summary"]["rounds_completed"] == 0
    assert after["retention"]["status"] == ("pending" if event == "play_ok" else "skipped")  # a skip is marked here, a measured check by ``with_play``
    assert record == _checking()


@pytest.mark.parametrize("failed_first", [False, True])
async def test_a_lesson_open_in_its_retention_check_is_closed_by_a_restart_with_the_check_pending_and_no_round(
    world: World, failed_first: bool
) -> None:
    lesson_id = await _in_retention_check(world)
    if failed_first:  # a retention play that did not take place: the check's own events hold it
        ticket = await _play_ticket(world.service)
        await _finish(world.service, ticket, await _a_take(world, "A4", "B4"), _row_play_status("busy")(ticket))
    before = _read_lesson(world, lesson_id)
    assert (before["status"], before["state"], before["rounds"], len(before["retention"]["events"])) == ("open", "retention_check", [], int(failed_first))  # premise
    restarted = LessonService(**world.parts)  # the vessel came back: a new service over the same directories
    announced = len(world.events.sent)

    found = await restarted.reconcile()

    record = _read_lesson(world, lesson_id)
    assert (found.restarted, found.failed) == ((lesson_id,), ())
    assert (record["status"], record["state"], record["ended_by"], record["ended_at"]) == ("closed", "closed", "restart", None)
    assert record["rounds"] == [] and record["retention"] == before["retention"] and record["retention"]["status"] == "pending"  # no round opens, nothing is made up
    assert restarted._beats.live is None and await restarted.snapshot() is None  # and the model is not rebuilt: the lesson is closed
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]


# -- L4b2b4: the retention play is a beat like the others, stored in the retention block and measured against the model (A116, A124) ---------


async def test_the_retention_check_runs_through_every_seam_from_the_previous_lessons_model_to_the_take_record_and_the_progress_row(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    service, takes = world.service, world.parts["practice_records"]
    # Lesson 1, through the service: the Captain's phrase, her attempt, his model, her retry; then he ends it.
    world.clock.now = _at(1)
    first = (await _start(world))["lesson_id"]
    ticket = await _ticket(service)
    item = _heard(ticket, "slurred")
    item.result["listen_id"] = "listen-phrase"
    await _completed(service, ticket, item)
    ticket = await _play_ticket(service)
    await _finish(service, ticket, await _a_take(world, "A4", "C5"), _hosted(ticket))
    ticket = await _ticket(service)
    item = _heard(ticket, "slurred")
    item.result["listen_id"] = "listen-model"
    await _completed(service, ticket, item)
    ticket = await _play_ticket(service)
    await _finish(service, ticket, await _a_take(world, "A4", "B4"), _hosted(ticket))
    assert (await service.end(first))["status"] == "closed"
    stored_model = _read_lesson(world, first)["rounds"][0]["model"]
    assert (stored_model["listen_id"], stored_model["heard"]) == ("listen-model", THE_MODEL)  # premise: every field of the two notes S1 heard

    # Lesson 2: the check comes first, and the model it is measured against is in memory only.
    world.clock.now = _at(60)
    started = await _start(world)
    second = started["lesson_id"]
    record = _read_lesson(world, second)
    assert (started["state"], started["round"]) == ("retention_check", 0)
    assert record["retention"] == {
        "status": "pending", "previous_lesson_id": first, "against": {"lesson_id": first, "round": 1, "beat": "model"},
        "given": "phrase label only", "events": [],
    }
    assert started["start_check"] == record["start_check"] and "retention_model" not in json.dumps(record)  # the start answer and the record are what they were
    model = service._beats.live.retention_model
    assert model == {"against": {"lesson_id": first, "round": 1, "beat": "model", "listen_id": "listen-model"}, "heard": THE_MODEL}

    # Her play from memory: the host plays it right and writes its file at the reserved path, and S0 has opened its take.
    world.clock.now = _at(61)
    ticket = await _play_ticket(service)
    assert (ticket.lesson_id, ticket.round, ticket.beat, ticket.kind) == (second, 0, "retention", "play")
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)
    world.clock.now = _at(62)
    announced = len(world.events.sent)

    fields, feedback = await _finish(service, ticket, made, outcome)

    record = _read_lesson(world, second)
    retention = record["retention"]
    against = {"lesson_id": first, "round": 1, "beat": "model", "listen_id": "listen-model"}
    figures = lesson_module.lesson_beats.measure(lesson_module.lesson_beats.heard_phrase(stored_model["heard"]), made.phrase.notes, against)
    assert figures == _expected_figures(first, MODEL, RIGHT, listen_id="listen-model") and figures["stats"]["note_errors"] == 0  # premise: S1's comparison says the same
    assert (retention["status"], retention["against"]) == ("measured", {"lesson_id": first, "round": 1, "beat": "model"})
    assert retention["measured"] == figures and retention["measured"]["against"]["listen_id"] == stored_model["listen_id"]
    (meta,) = [item for item in await _recordings_of(world, second) if item.kind == "agent_synth"]
    assert retention["recording"] == recording_ref(meta) and retention["recording"]["status"] == "kept" and _wav_of(world, meta).is_file()
    assert (retention["take_id"], retention["record"], retention["notes"]) == (made.take.take_id, _the_take_path(made.take), _stored_notes(RIGHT))
    sidecar = _sidecar_of(world, meta)
    assert (sidecar["beat"], sidecar["round"], sidecar["kind"], sidecar["lesson_id"]) == ("retention", 0, "agent_synth", second)
    assert record["state"] == "awaiting_phrase" and retention["events"] == []
    assert [(item["round"], item["started_at"], item["closed_by"], item["events"]) for item in record["rounds"]] == [(1, _iso(_at(62)), None, [])]  # only round 1, and it is open
    assert [data for _, data in world.events.sent[announced:]] == [lesson_changed_payload(record)]  # exactly one lesson_changed
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=figures) and feedback.as_result()["measured"] == figures
    snapshot = await service.snapshot()
    assert snapshot["last_measured"] == {"round": 0, "beat": "retention", "stats": figures["stats"]} and snapshot["round"] == 1
    assert _hxi_problems(snapshot) == [] and _hxi_problems(world.events.sent[-1][1], snapshot=False) == []
    assert '"heard"' not in json.dumps(record) and service._beats.live.retention_model is model  # nothing of what she heard is copied, and the model is the lesson's own still

    # S0 closes the take with the lesson's fields.
    assert fields == _retention_fields(second, figures, retention["recording"])
    take_path = await takes.close_take(made.take, "played", played_s=outcome.played_s, peak_dbfs=outcome.peak_dbfs, lesson=fields)
    take_record = pr._take_of(world.records.entries[take_path])
    assert take_path == retention["record"]
    assert (take_record["round"], take_record["session"], take_record["measured"], take_record["recording"]) == (
        {"lesson_id": second, "round": 0, "beat": "retention"}, second, figures, retention["recording"],
    )

    # And progress reads it.
    series = await service.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1")
    row = next(row for row in series["rows"] if row["lesson_id"] == second)
    assert row["retention"] == figures["stats"] and row["first_attempt"] is None
    assert [item for item in caplog.records if item.name == LOGGER and item.levelno >= logging.WARNING] == []


@pytest.mark.parametrize("row", list(D7_PLAY_ROWS))
async def test_the_d7_play_matrix_holds_for_the_retention_play_a_beat_is_a_played_phrase_that_is_not_silent_and_a_file_is_kept_only_when_reported_at_the_reserved_path(
    world: World, monkeypatch: pytest.MonkeyPatch, row: str
) -> None:
    make, taken, kept, why = D7_PLAY_ROWS[row]
    lesson_id = await _in_retention_check(world)
    before = _read_lesson(world, lesson_id)
    kept_before = len(await _recordings_of(world, lesson_id))
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    assert (ticket.beat, ticket.round) == ("retention", 0)  # premise
    made = await _a_take(world, "A4", "C5")
    outcome = make(ticket)
    expected = _against_the_previous_model(ATTEMPT_WRONG)
    world.clock.now = _at(1)
    announced, reads = len(world.events.sent), len(world.hearing.reads)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    assert len(world.hearing.reads) - reads == 1  # one reading of the mute for the whole call
    assert len(await _recordings_of(world, lesson_id)) - kept_before == (1 if kept else 0)  # a file is kept only on the rows that say so
    assert ticket.reservation.path.exists() is kept and _held(world) == set()  # every other file is gone, kept or discarded: none leaks
    assert feedback.recorded is kept and len(seen.committed) == (1 if kept or row == "played_whose_commit_fails" else 0)
    assert seen.discarded == ([] if kept else [ticket.reservation])  # exactly one commit or one discard for the reservation
    live = world.service._beats.live
    assert (live.ticket, live.closing, live.active, live.record) == (None, None, _at(1), record)  # the slot is clear, the clock moved
    assert STRAY_PATH not in json.dumps(record) and not re.search(r"[A-Za-z]:\\|lesson-recordings|\.wav", json.dumps(record))  # a host's sentence is never written
    if taken:
        block = record["retention"]
        assert (record["state"], block["status"], block["events"]) == ("awaiting_phrase", "measured", [])  # a beat stands whether or not its file is kept
        assert (block["take_id"], block["record"], block["measured"], block["notes"]) == (
            made.take.take_id, _the_take_path(made.take), expected, _stored_notes(ATTEMPT_WRONG),
        )
        assert "remarks_take_id" not in block and [item["round"] for item in record["rounds"]] == [1]
        ref = block["recording"]
        assert ref["status"] == ("kept" if kept else "not_kept") and (ref["recording_id"] is not None) is kept
        if not kept:
            assert why in ref["reason"] and (ref["kind"], ref["sha256"], ref["seconds"]) == (None, None, None)
        assert feedback.measured == expected and "measured" in feedback.as_result()  # the answer carries the figure
        assert fields == _retention_fields(lesson_id, expected, ref)  # the same ones the block holds
        assert len(world.events.sent) == announced + 1 and world.events.sent[-1][1]["state"] == "awaiting_phrase"
    else:
        assert (record["state"], record["rounds"], record["retention"]["status"]) == ("retention_check", [], "pending")  # no beat, no round 0, and the check stays open
        assert record["retention"] == {**before["retention"], "events": [_failure(why, at=_at(1), beat="retention")]}  # one entry, and a failure is never a ref
        assert fields == _retention_fields(lesson_id, None, None)  # no figures, no recording
        assert feedback.measured is None and "measured" not in feedback.as_result()
        assert len(world.events.sent) == announced  # nothing is announced for a beat that was not taken
    assert feedback.next_sentence == (NEXT_SENTENCES["awaiting_phrase"] if taken else RETENTION_SENTENCE)
    if kept:
        (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
        sidecar = _sidecar_of(world, meta)
        assert (sidecar["kind"], sidecar["beat"], sidecar["round"], sidecar["agent_id"], sidecar["callsign"]) == ("agent_synth", "retention", 0, AGENT, "Ezri")
        assert (sidecar["label"], sidecar["timeline_id"], sidecar["lesson_id"]) == (agent_label("Ezri"), TIMELINE, lesson_id)
        assert sidecar["source"] == {"instrument": HOST.instrument, "state_sha256": HOST.state_sha256, "take_id": made.take.take_id}


@pytest.mark.parametrize("row", ["played_not_kept", "silent", "muted_at_the_reading", "no_outcome"])
async def test_a_discard_that_raises_during_the_retention_play_is_one_entry_in_the_checks_events_and_its_fields_hold_no_figures_nor_recording(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, row: str
) -> None:
    lesson_id = await _in_retention_check(world)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "C5")
    outcome = {
        "played_not_kept": _row_play_no_recording_reported,  # a beat that stands, whose file cannot be kept: its ref is made before the discard fails
        "silent": _row_play_silent,
        "muted_at_the_reading": _row_play_kept,
        "no_outcome": _row_play_no_outcome,
    }[row](ticket)
    if row == "muted_at_the_reading":
        world.hearing.muted_agents.add(AGENT)
    attempts: list[Reservation] = []
    settlements: list[Any] = []
    real_keep = lesson_module._keep_or_discard

    async def watched_keep(*args: Any, **kwargs: Any) -> Any:
        settlements.append(await real_keep(*args, **kwargs))
        return settlements[-1]

    async def discard_fails(reservation: Reservation) -> Any:
        attempts.append(reservation)
        raise OSError(f"[WinError 32] The process cannot access the file because it is being used: '{reservation.path}'")

    monkeypatch.setattr(lesson_module, "_keep_or_discard", watched_keep)
    monkeypatch.setattr(world.store, "discard_uncommitted", discard_fails)
    kept_before = await _recordings_of(world, lesson_id)
    before = _read_lesson(world, lesson_id)
    world.clock.now = _at(1)
    announced = len(world.events.sent)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    (entry,) = record["retention"]["events"]  # one entry, replacing the outcome's own
    assert attempts == [ticket.reservation]  # asked once
    assert (entry["status"], entry["beat"], entry["recording"], entry["at"]) == ("discard_failed", "retention", None, _iso(_at(1)))
    assert entry["reason"].startswith("OSError: [WinError 32]") and "<path>" in entry["reason"] and str(ticket.reservation.path) not in entry["reason"]
    assert (record["state"], record["rounds"], record["retention"]["status"]) == ("retention_check", [], "pending")  # the beat is not taken
    assert {key: value for key, value in record["retention"].items() if key != "events"} == {key: value for key, value in before["retention"].items() if key != "events"}
    assert settlements[0].discard_failed == entry["reason"] and (settlements[0].ref is not None) is (row == "played_not_kept")  # premise: the ref was made
    assert feedback == LessonFeedback(PAUSE_SENTENCE if row == "muted_at_the_reading" else RETENTION_SENTENCE, recorded=False)  # and no figure is answered
    assert fields == _retention_fields(lesson_id, None, None)  # none of the ref's, none of the figures'
    assert any(
        entry.levelno == logging.ERROR and ticket.reservation.recording_id in entry.getMessage() and "could not be discarded" in entry.getMessage()
        for entry in caplog.records
    )  # D7's double fault is logged at ERROR
    live = world.service._beats.live
    assert live.ticket is None and live.record == record and live.active == _at(1) and world.events.sent[announced:] == []
    assert await _recordings_of(world, lesson_id) == kept_before  # nothing was committed
    monkeypatch.undo()
    world.hearing.muted_agents.clear()
    assert isinstance(await world.service.begin_beat(AGENT, THREAD, "play"), BeatTicket)  # the check goes on


async def test_a_mute_read_when_the_retention_play_completes_is_one_pause_and_one_muted_entry_and_the_next_play_is_measured(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    lesson_id = await _in_retention_check(world)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)  # the host played, wrote its file and reported it at the reserved path
    assert outcome.status == "played" and ticket.reservation.path.is_file()  # premise: without the mute this is a beat that is kept
    world.hearing.muted_agents.add(AGENT)  # the Captain mutes hearing after the host's last look and before the lesson takes its lock
    world.clock.now = _at(1)
    announced, reads = len(world.events.sent), len(world.hearing.reads)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    record = _read_lesson(world, lesson_id)
    assert len(world.hearing.reads) - reads == 1
    assert [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == []  # nothing of hers is kept
    assert (seen.committed, seen.discarded, _held(world)) == ([], [ticket.reservation], set()) and not ticket.reservation.path.exists()
    assert (record["state"], record["rounds"], record["retention"]["status"]) == ("retention_check", [], "pending")
    assert record["retention"]["events"] == [_failure("muted", at=_at(1), beat="retention")]
    assert record["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "retention", "seen_by": "complete_play"}]  # one pause, by this call
    assert feedback == LessonFeedback(PAUSE_SENTENCE, recorded=False) and fields == _retention_fields(lesson_id, None, None)
    live = world.service._beats.live
    assert live.record == record and live.ticket is None and live.muted_seen and live.active == _at(1)
    assert world.events.sent[announced:] == []  # a pause is no event, and no beat was taken
    world.hearing.muted_agents.clear()
    again = await _play_ticket(world.service)  # on unmute the same beat is played again
    assert (again.beat, again.round) == ("retention", 0)
    fields, feedback = await _finish(world.service, again, await _a_take(world, "A4", "B4"), _hosted(again))
    final = _read_lesson(world, lesson_id)
    expected = _against_the_previous_model(RIGHT)
    assert (final["state"], final["retention"]["status"], final["retention"]["measured"]) == ("awaiting_phrase", "measured", expected)  # a later play is measured
    assert final["retention"]["events"] == record["retention"]["events"] and final["pauses"] == record["pauses"]  # the failure is kept, and the pause is not written twice
    assert feedback.measured == expected and fields.measured == expected


async def test_a_skip_after_a_failed_retention_play_keeps_the_checks_events_and_is_skipped(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    lesson_id = await _in_retention_check(world)
    ticket = await _play_ticket(world.service)
    world.clock.now = _at(1)
    await _finish(world.service, ticket, await _a_take(world, "A4", "B4"), _row_play_status("busy")(ticket))
    failed = _read_lesson(world, lesson_id)
    assert failed["retention"]["events"] == [_failure("busy", at=_at(1), beat="retention")]  # premise
    world.clock.now = _at(2)

    answer = await world.service.skip_retention(lesson_id)

    record = _read_lesson(world, lesson_id)
    assert record["retention"] == {**failed["retention"], "status": "skipped"}  # the failure stays in the block's events
    assert (answer["state"], answer["round"], record["state"]) == ("awaiting_phrase", 1, "awaiting_phrase")
    assert [(item["round"], item["started_at"], item["events"]) for item in record["rounds"]] == [(1, _iso(_at(2)), [])]  # the first round opens, and the failure is not its own
    assert answer["last_measured"] is None  # a skipped check measured nothing
    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1")
    assert next(row for row in series["rows"] if row["lesson_id"] == lesson_id)["retention"] is None


@pytest.mark.parametrize("how", ["completed_twice", "slot_given_back", "abandoned_and_closed", "abandoned_and_another_began"])
async def test_a_stale_retention_ticket_discards_its_reservation_answers_the_lesson_ended_with_no_fields_and_measures_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, how: str
) -> None:
    lesson_id = await _in_retention_check(world)
    world.clock.now = _at(5)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)
    other_id = lesson_id  # the lesson whose record a stale completion must not touch
    if how == "completed_twice":
        await _finish(world.service, ticket, made, outcome)  # the first completion is the live one's: a beat, kept
    elif how == "slot_given_back":
        await lesson_module._give_back(world.service._beats._step, world.store, ticket)  # nobody will complete it, and the hook did not know
        outcome = _hosted(ticket)  # the host wrote its file again
    else:
        world.clock.now = _at(26)  # begun more than the idle minutes ago: abandoned, and the bound closes the lesson without it
        with caplog.at_level(logging.ERROR, logger=LOGGER):
            assert await world.service.snapshot() is None
        assert _read_lesson(world, lesson_id)["status"] == "closed" and ticket.reservation.path.is_file()  # premise: the file is still there
        if how == "abandoned_and_another_began":
            world.clock.now = _at(27)
            other_id = (await _start(world, retention_check=False))["lesson_id"]
    live = world.service._beats.live
    kept = [item.recording_id for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"]
    before = (_read_lesson(world, other_id), None if live is None else live.active, len(world.events.sent), len(world.records.published))
    world.clock.now = _at({"completed_twice": 6, "slot_given_back": 6, "abandoned_and_closed": 30, "abandoned_and_another_began": 28}[how])
    seen = _watched(world, monkeypatch)
    measured = _spy_on_measure(monkeypatch)

    fields, feedback = await _finish(world.service, ticket, made, outcome)

    assert feedback == LessonFeedback(CLOSED_SENTENCE, recorded=False) and fields is None  # the lesson ended: nothing recorded, no fields
    assert seen.committed == [] and seen.discarded == [ticket.reservation] and _held(world) == set() and measured == []  # discarded, and measured against nothing
    after_live = world.service._beats.live
    assert (_read_lesson(world, other_id), None if after_live is None else after_live.active, len(world.events.sent), len(world.records.published)) == before
    assert [item.recording_id for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"] == kept  # only the first completion's
    assert ticket.reservation.path.exists() is (how == "completed_twice")  # the one kept file stays; every other is gone
    if how == "abandoned_and_another_began":
        assert after_live.lesson_id == other_id and after_live.ticket is None and after_live.retention_model is None  # nothing of the new lesson was taken or closed


@pytest.mark.parametrize("record_path", ["is_made", "cannot_be_made", "has_no_take"])
async def test_a_retention_play_without_the_path_of_a_take_record_stores_its_beat_all_the_same(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, record_path: str
) -> None:
    lesson_id = await _in_retention_check(world)
    takes = world.parts["practice_records"]

    def refused(take: Any) -> str:
        raise RuntimeError("the callsign registry is down") if record_path == "cannot_be_made" else AssertionError("the path of a record was asked for a play that has no take")

    if record_path != "is_made":
        monkeypatch.setattr(takes, "record_path", refused)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        if record_path == "has_no_take":
            fields, feedback = await world.service.complete_play(ticket, take=None, phrase=made.phrase, outcome=outcome)
        else:
            fields, feedback = await _finish(world.service, ticket, made, outcome)

    expected = _against_the_previous_model(RIGHT)
    record = _read_lesson(world, lesson_id)
    block = record["retention"]
    assert (record["state"], block["status"], block["measured"], block["notes"]) == ("awaiting_phrase", "measured", expected, _stored_notes(RIGHT))  # the figures are hers all the same
    assert (block["take_id"], block["record"]) == {
        "is_made": (made.take.take_id, _the_take_path(made.take)), "cannot_be_made": (made.take.take_id, None), "has_no_take": (None, None),
    }[record_path]
    assert "remarks_take_id" not in block and "verdict" not in block
    assert (fields is None) is (record_path == "has_no_take")  # the take record is S0's, and there is none
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
    source = {"instrument": None, "state_sha256": None, "take_id": None} if record_path == "has_no_take" else {
        "instrument": HOST.instrument, "state_sha256": HOST.state_sha256, "take_id": made.take.take_id,
    }
    assert _sidecar_of(world, meta)["source"] == source  # the commit is not skipped
    assert (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set()) and block["recording"]["status"] == "kept"
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=expected)
    warned = [item.getMessage() for item in caplog.records if item.levelno == logging.WARNING and item.name == LOGGER]
    assert len(warned) == (1 if record_path == "cannot_be_made" else 0)  # a path that could not be made is a WARNING, and no more than one


async def test_the_retention_measure_makes_no_figure_without_a_model_and_the_models_own_figure_with_one(monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    notes = _performed(_request_of("A4", "B4"))[0].notes
    measured = _spy_on_measure(monkeypatch)

    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        assert lesson_module._retention_measured({}, model=None, notes=notes) is None  # no model, no measurement
    assert measured == [] and [item for item in caplog.records if item.name == LOGGER] == []  # and no log: that is not a failure

    against = {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}
    model = {"against": against, "heard": THE_MODEL}
    before = copy.deepcopy(model)
    figures = lesson_module._retention_measured({"rounds": "never read"}, model=model, notes=notes)
    assert figures == _against_the_previous_model(RIGHT) and len(measured) == 1  # the record it is handed is not read
    assert model == before  # the model is not changed
    figures["against"]["round"] = 9
    figures["comparison"]["matched"].clear()
    assert model == before and lesson_module._retention_measured({}, model=model, notes=notes) == _against_the_previous_model(RIGHT)  # and not shared


async def test_a_previous_lesson_whose_heard_notes_cannot_be_rebuilt_gives_a_retention_beat_with_no_figure_an_error_and_a_progress_row_of_none(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    lesson_id = await _lesson_in(world, "retention_check")  # its previous lesson is ``_lesson``'s, whose HEARD lacks pitch_spread_cents and timed_by
    assert world.service._beats.live.retention_model is not None  # premise: the lesson holds a model, which cannot be rebuilt
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, _hosted(ticket))

    record = _read_lesson(world, lesson_id)
    block = record["retention"]
    assert (record["state"], block["status"], block["measured"], block["take_id"]) == ("awaiting_phrase", "measured", None, made.take.take_id)  # the beat stands
    assert block["recording"]["status"] == "kept"
    assert feedback == LessonFeedback(NEXT_SENTENCES["awaiting_phrase"], recorded=True, measured=None) and "measured" not in feedback.as_result()
    assert fields == _retention_fields(lesson_id, None, block["recording"])
    errors = [item.getMessage() for item in caplog.records if item.levelno == logging.ERROR]
    assert len(errors) == 1 and "could not be measured" in errors[0] and lesson_id in errors[0] and "retention" in errors[0]  # and an ERROR says what was not
    assert (await world.service.snapshot())["last_measured"] is None  # no figure to show
    series = await world.service.progress(agent_id=AGENT, phrase_key="twinkle-phrase-1")
    assert next(row for row in series["rows"] if row["lesson_id"] == lesson_id)["retention"] is None


@pytest.mark.parametrize("heard", [[{"note": "A4"}], ["not a note"], "text", 7], ids=["note_without_fields", "item_not_a_note", "text", "number"])
async def test_a_model_that_is_no_heard_phrase_is_an_error_and_the_retention_beat_stands_without_its_figures(
    world: World, caplog: pytest.LogCaptureFixture, heard: Any
) -> None:
    lesson_id = await _in_retention_check(world)
    beats = world.service._beats
    against = {"lesson_id": LESSON_C, "round": 1, "beat": "model", "listen_id": "listen-2"}
    beats.live = dataclasses.replace(beats.live, retention_model={"against": against, "heard": heard})
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")

    with caplog.at_level(logging.WARNING, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, _hosted(ticket))

    record = _read_lesson(world, lesson_id)
    block = record["retention"]
    assert block["measured"] is None and block["recording"]["status"] == "kept" and block["take_id"] == made.take.take_id  # the beat stands
    assert (record["state"], block["status"]) == ("awaiting_phrase", "measured")
    assert feedback.recorded is True and feedback.measured is None and fields.measured is None and fields.recording == block["recording"]
    errors = [item.getMessage() for item in caplog.records if item.levelno == logging.ERROR]
    assert len(errors) == 1 and "could not be measured" in errors[0] and lesson_id in errors[0]


async def test_the_captain_removing_the_retention_recording_marks_its_ref_and_names_its_take_record(world: World) -> None:
    lesson_id = await _in_retention_check(world)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)
    fields, _ = await _finish(world.service, ticket, made, outcome)
    take_path = await world.parts["practice_records"].close_take(made.take, "played", played_s=outcome.played_s, peak_dbfs=outcome.peak_dbfs, lesson=fields)
    record = _read_lesson(world, lesson_id)
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.kind == "agent_synth"]
    assert (take_path, record["retention"]["record"]) == (_the_take_path(made.take), take_path)  # premise: the block names the take record

    removed = dataclasses.replace(meta, removed_by_captain_at=NOW_ISO, pending_unlink=True)
    marks = apply_removals(copy.deepcopy(record), {meta.recording_id: removed}, tz=UTC_MINUS_7)  # the pure marking finds the retention ref, and its owner's record
    assert marks.changed and [(take.record_path, take.recording_id) for take in marks.takes] == [(take_path, meta.recording_id)]

    await world.service.remove_recordings([meta.recording_id])  # and the service does it end to end
    after = _read_lesson(world, lesson_id)
    assert after["retention"]["recording"]["status"] == "removed" and after["retention"]["recording"]["removed_by_captain_at"] is not None
    assert (after["retention"]["measured"], after["retention"]["status"]) == (record["retention"]["measured"], "measured")  # the figures stay
    marked = pr._take_of(world.records.entries[take_path])
    assert marked["recording"]["status"] == "removed" and marked["measured"] == record["retention"]["measured"]  # the take record is marked, its figures kept


@pytest.mark.parametrize("control", ["next_round", "skip_retention"])
async def test_next_round_and_skip_during_the_retention_play_are_refused_and_the_check_is_unchanged(world: World, control: str) -> None:
    lesson_id = await _in_retention_check(world)
    ticket = await _play_ticket(world.service)
    before = _read_lesson(world, lesson_id)

    refused = await getattr(world.service, control)(lesson_id)

    assert refused == LessonRefusal("beat_in_progress", BEAT_IN_PROGRESS)  # A88: she is playing, so the check is neither skipped nor moved past
    live = world.service._beats.live
    assert (live.ticket, live.closing, live.machine.state, _read_lesson(world, lesson_id)) == (ticket, None, "retention_check", before)


@pytest.mark.parametrize("mute", ["off", "on_at_the_release"])
@pytest.mark.parametrize("failure", ["write_fails", "write_cancelled_before_it_landed", "write_cancelled_after_it_landed"])
async def test_a_failed_record_write_after_the_commit_of_the_retention_play_releases_the_slot_keeps_the_file_and_says_the_beat_was_not_stored(
    world: World, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str, mute: str
) -> None:
    lesson_id = await _in_retention_check(world)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    outcome = _hosted(ticket)
    before = _read_lesson(world, lesson_id)
    flaky = _Flaky(world, monkeypatch)
    flaky.error = OSError if failure == "write_fails" else asyncio.CancelledError
    flaky.lands = failure == "write_cancelled_after_it_landed"

    def on_fail() -> None:
        flaky.failing = False  # only the first write fails: the release's own can land
        if mute == "on_at_the_release":
            world.hearing.muted_agents.add(AGENT)  # the Captain mutes while the write fails: the release reads the mute

    flaky.on_fail, flaky.failing = on_fail, True
    world.clock.now = _at(1)

    with caplog.at_level(logging.ERROR, logger=LOGGER):
        fields, feedback = await _finish(world.service, ticket, made, outcome)  # the write TASK was cancelled, not the caller: it is not raised

    expected = _against_the_previous_model(RIGHT)
    live = world.service._beats.live
    (meta,) = [item for item in await _recordings_of(world, lesson_id) if item.recording_id == ticket.reservation.recording_id]
    assert _wav_of(world, meta).is_file() and (seen.committed, seen.discarded, _held(world)) == ([ticket.reservation], [], set())  # one commit, no discard
    assert (live.ticket, live.closing) == (None, None) and not world.service._beats._lock.locked()  # the slot is released, the lock is free
    assert feedback.recorded is True and feedback.measured == expected
    assert fields == _retention_fields(lesson_id, expected, recording_ref(meta))  # the take record is S0's authority
    if failure == "write_cancelled_after_it_landed":  # memory follows what lesson.json holds: the beat is stored
        landed = _read_lesson(world, lesson_id)
        assert landed["retention"]["status"] == "measured" and live.record == landed
        assert feedback.next_sentence == NEXT_SENTENCES["awaiting_phrase"]
        assert landed["pauses"] == [] and not live.muted_seen  # nothing took the slot back, so nothing read the mute
    else:
        assert feedback.next_sentence == f"{LISTEN_NOT_STORED} {RETENTION_SENTENCE}"
        assert (live.record["state"], live.record["retention"]["status"], live.record["rounds"]) == ("retention_check", "pending", [])  # the check is as it was
        assert any(
            item.levelno == logging.ERROR and meta.recording_id in item.getMessage() and "not stored" in item.getMessage() for item in caplog.records
        )  # an ERROR names the recording id
        if mute == "on_at_the_release":  # the take-back's pause could be written: against the retention beat, by this call (A119)
            assert _read_lesson(world, lesson_id)["pauses"] == [{"seen_at": _iso(_at(1)), "beat": "retention", "seen_by": "complete_play"}] and live.muted_seen
        else:
            assert _read_lesson(world, lesson_id) == before == live.record and not live.muted_seen
    world.hearing.muted_agents.clear()
    next_beat = "listen" if failure == "write_cancelled_after_it_landed" else "play"  # the beat that landed moved the state on; the one that did not is played again
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, next_beat), 5), BeatTicket)  # not busy


@pytest.mark.parametrize("where", [point for point in _CANCEL_POINTS if point != "the_verdict_read"])  # the retention beat has no verdict to read
async def test_a_retention_complete_play_cancelled_at_each_await_of_its_unit_still_runs_the_unit_whole_and_leaks_nothing(
    world: World, monkeypatch: pytest.MonkeyPatch, where: str
) -> None:
    lesson_id = await _in_retention_check(world)
    seen = _watched(world, monkeypatch)
    ticket = await _play_ticket(world.service)
    made = await _a_take(world, "A4", "B4")
    taken = where != "the_discard"  # the discard is parked on a play that was silent
    outcome = _hosted(ticket) if taken else _row_play_silent(ticket)
    lock, announced = world.service._lock, len(world.events.sent)
    before = _read_lesson(world, lesson_id)
    kept_before = len(await _recordings_of(world, lesson_id))
    if where == "the_lock_wait":
        await lock.acquire()  # another change holds the lock
        reached, release = asyncio.Event(), asyncio.Event()
        release.set()
    elif where in ("the_commit", "the_discard"):
        reached, release = _park(monkeypatch, world.store, "commit" if where == "the_commit" else "discard_uncommitted")
    elif where == "the_removal_listing":
        reached, release = _park(monkeypatch, world.store, "list_recordings")
    else:
        reached, release = _gate(
            world,
            monkeypatch,
            {"before_the_write": "before_the_lesson_json_write", "a_failing_write": "failing_lesson_json_write",
             "after_the_write_landed": "after_the_lesson_json_landed", "the_publication": "in_the_publication"}[where],
        )
    task = asyncio.create_task(_finish(world.service, ticket, made, outcome))
    if where == "the_lock_wait":
        await asyncio.sleep(0.05)  # the unit waits for the lock
        assert not task.done() and lock.locked()
        task.cancel()
        await asyncio.sleep(0.01)
        assert not task.done()  # the cancellation is raised once the unit is whole
        lock.release()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert task.cancelled()
    else:
        await _cancelled_while_parked(task, reached, release)

    landed = where != "a_failing_write"
    stored = landed and taken
    record = _read_lesson(world, lesson_id)
    live = world.service._beats.live
    assert live.record == record  # memory is disk, whichever await it was cancelled at
    assert (live.ticket, live.closing) == (None, None) and _held(world) == set()  # the slot is clean and no reservation leaks
    assert (record["retention"]["status"], record["state"]) == (("measured", "awaiting_phrase") if stored else ("pending", "retention_check"))
    assert [item["round"] for item in record["rounds"]] == ([1] if stored else [])  # and no round 0 either way
    assert len(record["retention"]["events"]) == len(before["retention"]["events"]) + (1 if landed and not taken else 0)  # the silent play's failure, when it landed
    assert not lock.locked()
    assert (await asyncio.wait_for(world.service.snapshot(), 5))["status"] == "open"  # the lock is free
    recordings = len(await _recordings_of(world, lesson_id)) - kept_before
    if taken:  # the file is kept: its commit ran once, and nothing was discarded
        assert (seen.committed, seen.discarded, recordings) == ([ticket.reservation], [], 1)
    else:
        assert (seen.committed, seen.discarded, recordings) == ([], [ticket.reservation], 0)
    assert len(world.events.sent[announced:]) == (1 if stored else 0)  # lesson_changed for a beat that was written, and for nothing else
    assert isinstance(await asyncio.wait_for(world.service.begin_beat(AGENT, THREAD, "listen" if stored else "play"), 5), BeatTicket)  # and the slot is free
