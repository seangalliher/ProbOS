"""AD-1378 S2 L4b1 (#1935): the lesson service's history side, over the real recording store and stand-ins for the writer, the
records store and the event bus. Contract sections 3 to 7, 12 and 15 of prompts/ad-1378-s2-the-lesson-loop.md.

Every lesson here is a real ``lesson.json`` in a real ``FilesystemRecordingStore`` over ``tmp_path``, with real committed WAVs.
The clock is injected and the zone is fixed (UTC-7), so the removal time of 2026-12-01T03:00:00Z is the local date 2026-11-30:
a note that says the UTC date would fail. A probe that finds nothing proves nothing, so a test that asserts an absence first
asserts the same probe finds the thing in a case built to have it.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import hashlib
import json
import logging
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

from probos.audio.hearing.compare import compare_attempt
from probos.audio.hearing.features import HeardNote, HeardPhrase
from probos.audio.recordings import IO_THREAD_PREFIX, FilesystemRecordingStore, RecordingMeta
from probos.event_persistence import ROUTED_CATEGORY
from probos.events import EventType
from probos.skills.violin import lesson as lesson_module
from probos.skills.violin import practice_record as pr
from probos.skills.violin.lesson import (
    MAX_EVENT_IDS,
    LessonService,
    ReconcileFindings,
    apply_removals,
    lesson_changed_payload,
    lesson_slug,
    normalise_timeline,
)
from probos.skills.violin.lesson_record import parse_lesson, recording_ref
from probos.skills.violin.practice_record import PracticeRecordService
from probos.skills.violin.progress import lesson_stats
from probos.substrate.durable_events import DurableEventRouter
from probos.substrate.event_log import EventLog

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ad1378_s2_comparisons.json").read_text(encoding="utf-8"))
HEARD = FIXTURE["phrase"]["heard"]
CASES = FIXTURE["cases"]
SRC = Path(__file__).resolve().parents[1] / "src" / "probos"

AGENT = "agent-ezri"
OTHER_AGENT = "agent-other"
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
        self._order = order

    def __call__(self, event: EventType, data: dict[str, Any]) -> None:
        self._order.append(f"emit:{event.value}")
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


@dataclass
class World:
    root: Path
    store: FilesystemRecordingStore
    records: _Records
    events: _Events
    timeline: _Timeline
    service: LessonService
    order: list[str]


def _io_threads() -> list[threading.Thread]:
    return [thread for thread in threading.enumerate() if thread.name.startswith(IO_THREAD_PREFIX)]


@pytest.fixture
def world(tmp_path: Path) -> World:
    order: list[str] = []
    root = tmp_path / "lesson-recordings"
    store = FilesystemRecordingStore(root, clock=_Clock(STORE_T0))
    records, events, timeline = _Records(order), _Events(order), _Timeline(TIMELINE)
    takes = PracticeRecordService(records, _NoThreads(), _Callsigns(), clock=_Clock(NOW), records=records)
    service = LessonService(
        recordings=store, practice_records=takes, writer=records, timeline=timeline, emit=events, clock=_Clock(NOW), tz=UTC_MINUS_7
    )
    yield World(root, store, records, events, timeline, service, order)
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
    assert _changed(before, after) == {base + "status", base + "removed_by_captain_at", base + "removed_note"}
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

        takes = PracticeRecordService(world.records, _NoThreads(), _Callsigns(), clock=_Clock(NOW), records=world.records)
        service = LessonService(
            recordings=world.store, practice_records=takes, writer=world.records, timeline=world.timeline, emit=emit,
            clock=_Clock(NOW), tz=UTC_MINUS_7,
        )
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
    assert names == {"list_lessons", "progress", "remove_recordings", "reconcile"}  # no stop, close or shutdown: D18
    assert not [name for name in names if re.search(r"close|stop|shutdown|end", name)]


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
        if rel in ("events.py", "event_persistence.py"):  # the declarations: the enum member and its DURABLE row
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
    assert owners == {"_LessonHistory"}  # the service's own history side, through its injected emit
    emits = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "_emit" and node.args
        and isinstance(node.args[0], ast.Attribute) and node.args[0].attr in names
    ]
    assert sorted(call.args[0].attr for call in emits) == sorted(names)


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
