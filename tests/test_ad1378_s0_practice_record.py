"""AD-1378 S0 (M4b): the practice record. No hardware and no network; the clock is injected.

A real ``ChatThreadStore`` on ``tmp_path`` and the real ``CreativeOutputWriter`` over a records store that keeps every call: the
tags, the path and the republish are what the writer makes of the service's arguments. The clock is injected and starts in 2001,
so a read of the real clock cannot pass for it (one test reads the default clock, with a 0.1 s tolerance). The Captain's words go
into the store with exact timestamps. No test here bounds
a duration: the only waits are held writes, which the test releases and which are guarded only against a hang.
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
import re
import sqlite3
import threading
import time
from collections import defaultdict
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import HostDescription
from probos.audio.expressive.phrase import PhraseProblem
from probos.config import RecordsConfig
from probos.creative.output_writer import CreativeOutputWriter
from probos.knowledge.records_store import RecordsStore
from probos.skills.violin import practice_record as pr
from probos.skills.violin.intent import read_take_request
from probos.skills.violin.performer import CONTROL_NAMES, canonical_json, perform, summarise
from probos.skills.violin.practice_record import RECORDED_OUTCOMES, PracticeRecordService
from probos.threads import ChatThreadStore
from probos.tools.lesson_port import TakeLessonFields

EPOCH = 1_000_000_000.0  # 2001-09-09T01:46:40Z
SERVICE_LOGGER = "probos.skills.violin.practice_record"
HANG_GUARD_S = 30.0
CLOCK_TOLERANCE_S = 0.1

REQUEST: dict[str, Any] = {
    "tempo_bpm": 80,
    "key": "D major",
    "title": "Twinkle",
    "time_signature": "4/4",
    "count_in_beats": 4,
    "click": True,
    "intent": {"dynamics": "mf", "shape": "crescendo", "shape_amount": "slight", "articulation": "legato"},
    "notes": [
        {"pitch": "D4", "beat": 0, "beats": 1, "velocity": 80, "marks": ["accent"]},
        {"pitch": "D4", "beat": 1, "beats": 1, "velocity": 80},
        {"pitch": "A4", "beat": 2, "beats": 1, "velocity": 84, "marks": ["vibrato"]},
        {"pitch": "A4", "beat": 3, "beats": 1},
        {"pitch": "B4", "beat": 4, "beats": 2},
    ],
}

HOST = HostDescription(
    engine="pedalboard",
    engine_version="0.9.26",
    instrument="SWAM Violin 3",
    controls=("bow_pressure", "expression", "vibrato_depth", "vibrato_rate"),
    control_map=MappingProxyType(
        {"bow_pressure": "param:bow_pressure", "expression": "cc11", "vibrato_depth": "cc1", "vibrato_rate": "cc19"}
    ),
    control_rate_hz=100.0,
    legato_overlap_s=0.02,
    state_sha256="ab" * 32,
    pitch_range=(36, 96),
    sample_rate=44100,
    output="Analog (3+4)",
    exclusive=False,
    max_peak_dbfs=-6.0,
)

PLAYED = {"played_s": 12.4, "peak_dbfs": -14.2, "peak_scaled": False, "control_events": 3120}


def _performed(request: dict[str, Any] | None = None, overrides: dict[str, float] | None = None, controls=HOST.controls):
    parsed = read_take_request(REQUEST if request is None else request, pitch_range=(36, 96), max_seconds=45.0)
    assert not isinstance(parsed, PhraseProblem), parsed
    phrase, interpretation = parsed
    return phrase, interpretation, perform(phrase, interpretation, controls=controls, overrides=overrides)


def _record_of(content: str) -> dict[str, Any]:
    start = content.index("\n```json\n") + len("\n```json\n")
    return json.loads(content[start : content.rindex("\n```")])


def _table_rows(content: str) -> list[str]:
    lines = content.splitlines()
    start = lines.index("| Field | Value |")
    end = lines.index("", start)
    return lines[start:end]


def _logged(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == SERVICE_LOGGER and record.levelno >= logging.WARNING]


class _Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


class _Callsigns:
    def __init__(self, names: dict[str, str]) -> None:
        self.names = dict(names)

    def get_callsign(self, agent_type: str) -> str:
        return self.names.get(agent_type, "")


class _RecordsStore:
    """What ``CreativeOutputWriter`` hands ``write_entry`` to. It keeps every call, and can fail, hold or gate one.

    Like the real store (``records_store.py``, ``write_entry``), a write is visible in ``writes`` BEFORE the call awaits its
    git and indexing work; ``completed`` lists the calls that returned. ``hold_call`` waits on ``release``; each call in
    ``gated`` waits on its own ``gate[call]``, and ``arrived[call]`` is set when that call's write is visible.
    """

    def __init__(self) -> None:
        self.attempts: list[dict[str, Any]] = []
        self.writes: list[dict[str, Any]] = []
        self.completed: list[int] = []
        self.fail_calls: set[int] = set()
        self.hold_call: int | None = None
        self.gated: set[int] = set()
        self.arrived: defaultdict[int, asyncio.Event] = defaultdict(asyncio.Event)
        self.gate: defaultdict[int, asyncio.Event] = defaultdict(asyncio.Event)
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def write_entry(self, author: str, path: str, content: str, message: str, **kwargs: Any) -> str:
        call = len(self.attempts) + 1
        entry = {"author": author, "path": path, "content": content, "message": message, **kwargs}
        self.attempts.append(entry)
        if call in self.fail_calls:
            raise OSError("disk full")
        self.writes.append(entry)
        self.arrived[call].set()
        if call == self.hold_call:
            self.entered.set()
            await self.release.wait()
        if call in self.gated:
            await self.gate[call].wait()
        self.completed.append(call)
        return path


class _RealRecords:
    """A real ``RecordsStore`` in a temp directory; its semantic indexer is the held await after the file is written."""

    def __init__(self, root: Path) -> None:
        self.store = RecordsStore(RecordsConfig(repo_path=str(root), auto_commit=False))
        self.store.set_semantic_indexer(self)
        self.paths: list[str] = []
        self.hold_call: int | None = None
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def index_record(self, *, path: str, **_unused: Any) -> None:
        self.paths.append(path)
        if len(self.paths) == self.hold_call:
            self.entered.set()
            await self.release.wait()


class _SpyThreads:
    """The real store behind a spy: it notes every read, and can ignore ``before``, fail, or stop a runaway read."""

    def __init__(
        self, real: ChatThreadStore, *, ignore_before: bool = False, fail: Exception | None = None, max_calls: int = 1000
    ) -> None:
        self.real = real
        self.ignore_before = ignore_before
        self.fail = fail
        self.max_calls = max_calls
        self.calls: list[SimpleNamespace] = []
        self.reading = threading.Event()
        self.gate: threading.Event | None = None  # a read waits here, in its worker thread, while the test holds it

    def list_messages(self, thread_id: str, *, limit: int = 200, before: float | None = None, newest: bool = False):
        self.calls.append(SimpleNamespace(thread=threading.get_ident(), limit=limit, before=before, newest=newest))
        self.reading.set()
        if self.gate is not None:
            assert self.gate.wait(HANG_GUARD_S), "the test never released the read"
        if self.fail is not None:
            raise self.fail
        if len(self.calls) > self.max_calls:
            raise AssertionError("the thread was read more often than the test allows")
        return self.real.list_messages(thread_id, limit=limit, before=None if self.ignore_before else before, newest=newest)


class Rig:
    def __init__(
        self, tmp_path: Path, *, names: dict[str, str] | None = None, spy: dict[str, Any] | None = None, real: bool = False
    ) -> None:
        self.clock = _Clock(EPOCH)
        self.store = ChatThreadStore(tmp_path / "threads.db")
        self.reader: Any = self.store if spy is None else _SpyThreads(self.store, **spy)
        self.records: Any = _RealRecords(tmp_path / "ship-records") if real else _RecordsStore()
        self.callsigns = _Callsigns({"counselor": "Ezri"} if names is None else names)
        writer = CreativeOutputWriter(
            None, SimpleNamespace(default_classification="ship"), records_store=self.records.store if real else self.records
        )
        self.service = PracticeRecordService(writer, self.reader, self.callsigns, clock=self.clock)
        self.thread_id = self.new_thread()
        self._said = 0

    def new_thread(self) -> str:
        return self.store.create_thread(title="Ezri", participants=["agent-1", "captain"]).id

    def say(
        self,
        role: str,
        body: str,
        at: float,
        *,
        thread_id: str | None = None,
        message_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        self._said += 1
        message_id = message_id or f"m{self._said}"
        author = {"captain": "captain", "agent": "agent-1", "system": "system"}[role]
        self.store.append_message_once(
            thread_id or self.thread_id,
            message_id=message_id,
            author_id=author,
            role=role,
            body=body,
            created_at=at,
            metadata=metadata,
        )
        return message_id

    async def open(self, at: float, *, thread_id: str | None = None, performed=None, host: HostDescription = HOST):
        self.clock.now = at
        phrase, interpretation, performance = performed or _performed()
        return await self.service.open_take(
            "agent-1", "counselor", thread_id or self.thread_id, phrase, interpretation, performance, host
        )

    async def close(self, take, at: float, outcome: str = "played", **facts: Any):
        self.clock.now = at
        return await self.service.close_take(take, outcome, **facts)

    async def play(self, start: float, *, thread_id: str | None = None):
        take = await self.open(start, thread_id=thread_id)
        return take, await self.close(take, start + 2.0, "played", **PLAYED)

    def record(self, index: int = -1) -> dict[str, Any]:
        return _record_of(self.records.writes[index]["content"])

    async def persisted(self, path: str) -> dict[str, Any]:
        """The record as the store holds it now: read back through ``read_entry`` (real store), or its last write (double)."""
        if isinstance(self.records, _RealRecords):
            entry = await self.records.store.read_entry(path, "captain")
            assert entry is not None
            return _record_of(entry["content"])
        return _record_of([write for write in self.records.writes if write["path"] == path][-1]["content"])


def _walk(node: Any):
    yield node
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _walk(value)
    elif isinstance(node, list):
        for item in node:
            yield from _walk(item)


@pytest.mark.asyncio
async def test_record_v1_fields_and_path(tmp_path):
    rig = Rig(tmp_path)
    phrase, interpretation, performance = _performed()
    take = await rig.open(EPOCH + 0.5, performed=(phrase, interpretation, performance))
    path = await rig.close(take, EPOCH + 13.0, "played", **PLAYED)

    assert re.fullmatch(r"[0-9a-f]{32}", take.take_id)
    assert path == f"creative/Ezri/music-take-20010909T014640Z-{take.take_id[:8]}.md"
    (write,) = rig.records.writes
    assert (write["author"], write["path"], write["topic"], write["classification"]) == (
        "Ezri",
        path,
        f"music-take-20010909T014640Z-{take.take_id[:8]}",
        "ship",
    )
    assert write["tags"] == ["creative", "music", "violin_by_ear"]
    assert rig.record() == {
        "format": "probos.music.take",
        "v": 1,
        "label": "creative/music",
        "skill": "violin_by_ear",
        "framing": "Ezri, playing a synthesizer voice",
        "audio_kept": False,
        "recording": None,
        "take_id": take.take_id,
        "agent_type": "counselor",
        "callsign": "Ezri",
        "thread_id": rig.thread_id,
        "requested_at": "2001-09-09T01:46:40.500Z",
        "started_at": "2001-09-09T01:46:40.500Z",
        "ended_at": "2001-09-09T01:46:53.000Z",
        "outcome": "played",
        "played_seconds": 12.4,
        "instrument": {
            "name": "SWAM Violin 3",
            "engine": "pedalboard",
            "engine_version": "0.9.26",
            "control_map": {
                "bow_pressure": "param:bow_pressure",
                "expression": "cc11",
                "vibrato_depth": "cc1",
                "vibrato_rate": "cc19",
            },
            "control_rate_hz": 100.0,
            "legato_overlap_s": 0.02,
            "state_sha256": "ab" * 32,
            "sample_rate": 44100,
        },
        "phrase": {
            "title": "Twinkle",
            "key": "D major",
            "tempo_bpm": 80.0,
            "time_signature": "4/4",
            "count_in_beats": 4,
            "click": True,
            "intent": {
                "dynamics": "mf",
                "shape": "crescendo",
                "shape_amount": "slight",
                "articulation": "legato",
                "vibrato": "long_notes",
                "vibrato_width": "medium",
                "vibrato_speed": "medium",
                "bow": "normal",
            },
            "notes": [
                {"pitch": 62, "beat": 0.0, "beats": 1.0, "velocity": 80, "marks": ["accent"]},
                {"pitch": 62, "beat": 1.0, "beats": 1.0, "velocity": 80, "marks": []},
                {"pitch": 69, "beat": 2.0, "beats": 1.0, "velocity": 84, "marks": ["vibrato"]},
                {"pitch": 69, "beat": 3.0, "beats": 1.0, "velocity": 80, "marks": []},
                {"pitch": 71, "beat": 4.0, "beats": 2.0, "velocity": 80, "marks": []},
            ],
        },
        "performer": json.loads(json.dumps(summarise(performance))),
        "render": {"peak_dbfs": -14.2, "peak_scaled": False, "control_events": 3120},
        "verdict": {"status": "pending", "source": "captain_chat", "messages": []},
        "measured": None,
        "round": None,
        "session": None,
        "practice": None,
    }


@pytest.mark.asyncio
async def test_framing_line_and_label(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    untitled = {key: value for key, value in REQUEST.items() if key != "title"}
    take = await rig.open(EPOCH + 10, performed=_performed(untitled))
    await rig.close(take, EPOCH + 12, "silent", played_s=2.0, peak_dbfs=-80.0)

    titled, plain = (write["content"].splitlines() for write in rig.records.writes[:1] + rig.records.writes[-1:])
    assert titled[0] == "# Ezri, playing a synthesizer voice: Twinkle"
    assert titled[2] == "Synthesizer voice: SWAM Violin 3. Note events as sent; no audio kept."
    assert plain[0] == "# Ezri, playing a synthesizer voice: untitled phrase"
    for record in (rig.record(0), rig.record(-1)):
        assert (record["label"], record["framing"]) == ("creative/music", "Ezri, playing a synthesizer voice")


@pytest.mark.asyncio
async def test_the_table_summarises_the_take_and_its_verdict(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 0.5)
    rig.say("captain", "Lovely tone.\nA bit slower, please.", EPOCH + 5)
    rig.say("captain", "Thank you", EPOCH + 6)
    await rig.open(EPOCH + 10)

    head = ["| Field | Value |", "|---|---|"]
    take_rows = [
        "| Time | 2001-09-09T01:46:40.500Z |",
        "| Key | D major |",
        "| Tempo | 80 bpm, 4/4 |",
        "| Notes | 5 |",
        "| Outcome | played (12.4 s) |",
    ]
    pending, bound = (_table_rows(write["content"]) for write in rig.records.writes)
    assert pending == head + take_rows + ["| Verdict | pending |", "| Verdict text | - |"]
    assert bound == head + take_rows + [
        "| Verdict | bound |",
        "| Verdict text | Lovely tone. A bit slower, please. / Thank you |",
    ]


@pytest.mark.asyncio
async def test_no_audio_field_and_audio_kept_false(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    rig.say("captain", "Lovely.", EPOCH + 5)
    await rig.open(EPOCH + 10)

    audio_words = re.compile(r"audio|wav|samples|pcm|buffer|raw_state|state_bytes", re.I)
    a_path = re.compile(r"^[A-Za-z]:[\\/]|^/|\\\\|\.(wav|flac|mp3|ogg|aiff)$", re.I)
    for record in (rig.record(0), rig.record(1)):
        assert record["audio_kept"] is False
        assert "recording" in record and record["recording"] is None
        assert [key for key in _walk(record) if isinstance(key, str) and audio_words.search(key)] == ["audio_kept"]
        assert [text for text in _walk(record) if isinstance(text, str) and a_path.search(text)] == []
        assert not any(isinstance(item, (bytes, bytearray)) for item in _walk(record))


def test_no_parameter_accepts_verdict_text_or_audio():
    forbidden = {"text", "verdict", "messages", "message", "body", "audio", "samples", "wav", "recording", "path", "note"}
    for method in (PracticeRecordService.open_take, PracticeRecordService.close_take, PracticeRecordService.discard_take):
        assert not set(inspect.signature(method).parameters) & forbidden, method.__name__


@pytest.mark.asyncio
async def test_verdict_binds_captain_messages_verbatim_in_window(tmp_path):
    rig = Rig(tmp_path)
    rig.say("captain", "play me something", EPOCH + 0.2)
    take = await rig.open(EPOCH + 1.0)
    await rig.close(take, EPOCH + 3.0, "played", **PLAYED)
    first = "Lovely tone.\n\n| the | pipe |\n```json\n{\"a\": 1}\n```\n  Ünïcode ♪ 🎻"
    second = "  a bit slower, please  "
    first_id = rig.say("captain", first, EPOCH + 5.0)
    second_id = rig.say("captain", second, EPOCH + 6.5)
    await rig.open(EPOCH + 10.0)

    pending, bound = rig.records.writes
    assert pending["path"] == bound["path"]
    assert _record_of(bound["content"])["verdict"] == {
        "status": "bound",
        "source": "captain_chat",
        "messages": [
            {"id": first_id, "at": "2001-09-09T01:46:45.000Z", "text": first, "truncated": False},
            {"id": second_id, "at": "2001-09-09T01:46:46.500Z", "text": second, "truncated": False},
        ],
    }
    assert "| Verdict | bound |" in bound["content"]


@pytest.mark.asyncio
async def test_verdict_ignores_agent_and_system_roles(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    rig.say("agent", "Did you like it?", EPOCH + 4.0)
    rig.say("system", "[the thread was renamed]", EPOCH + 4.5)
    captain_id = rig.say("captain", "Yes, nicely done", EPOCH + 5.0)
    rig.say("agent", "Thank you!", EPOCH + 5.5)
    take = await rig.open(EPOCH + 10)
    await rig.close(take, EPOCH + 12, "played", **PLAYED)
    rig.say("agent", "Shall I play it again?", EPOCH + 14.0)
    rig.say("system", "[a note]", EPOCH + 15.0)
    await rig.open(EPOCH + 20)

    assert [message["id"] for message in rig.record(1)["verdict"]["messages"]] == [captain_id]
    only_others = rig.record(-1)
    assert only_others["take_id"] == take.take_id
    assert only_others["verdict"] == {"status": "none", "source": "captain_chat", "messages": []}


class _StubThreads:
    """A thread reader whose rows are exactly what the test hands it: the real store cannot hold a non-mapping ``metadata``."""

    def __init__(self, rows: list[Any]) -> None:
        self.rows = rows

    def list_messages(self, thread_id: str, *, limit: int = 200, before: float | None = None, newest: bool = False):
        rows = [row for row in self.rows if before is None or row.created_at < before]
        return sorted(rows, key=lambda row: (row.created_at, row.id))[-limit:]


def _row(message_id: str, at: float, *, role: str = "captain", **extra: Any) -> SimpleNamespace:
    return SimpleNamespace(id=message_id, role=role, body=f"body {message_id}", created_at=at, **extra)


async def _bind_stub_rows(tmp_path, rows: list[Any]) -> dict[str, Any]:
    rig = Rig(tmp_path)
    service = PracticeRecordService(
        CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records),
        _StubThreads(rows),
        rig.callsigns,
        clock=rig.clock,
    )
    phrase, interpretation, performance = _performed()
    rig.clock.now = EPOCH + 1
    take = await service.open_take("agent-1", "counselor", rig.thread_id, phrase, interpretation, performance, HOST)
    rig.clock.now = EPOCH + 3
    await service.close_take(take, "played", **PLAYED)
    rig.clock.now = EPOCH + 20
    await service.open_take("agent-1", "counselor", rig.thread_id, phrase, interpretation, performance, HOST)
    return rig.record()["verdict"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "other",
    [{"source": "work_item_dispatch", "work_item_id": "w-1"}, {"source": "future_channel"}, {"source": ""}, "text", None],
    ids=["work_item_dispatch", "unknown_source", "empty_source", "string_metadata", "none_metadata"],
)
async def test_verdict_skips_captain_role_rows_from_other_sources(tmp_path, other):
    rows = [_row("skipped", EPOCH + 4.0, metadata=other)] + [
        _row(f"kept-{number}", EPOCH + 5.0 + number, metadata={}) for number in range(3)
    ]
    verdict = await _bind_stub_rows(tmp_path, rows)

    assert [message["id"] for message in verdict["messages"]] == ["kept-0", "kept-1", "kept-2"]
    assert verdict["status"] == "bound"


@pytest.mark.asyncio
async def test_verdict_skips_a_captain_role_row_whose_metadata_attribute_is_absent(tmp_path):
    verdict = await _bind_stub_rows(tmp_path, [_row("bare", EPOCH + 4.0), _row("kept", EPOCH + 5.0, metadata={})])
    assert [message["id"] for message in verdict["messages"]] == ["kept"]


@pytest.mark.asyncio
async def test_verdict_accepts_any_mapping_as_metadata(tmp_path):
    verdict = await _bind_stub_rows(
        tmp_path,
        [
            _row("proxy", EPOCH + 4.0, metadata=MappingProxyType({"source": "inline_callsign"})),
            _row("foreign", EPOCH + 5.0, metadata=MappingProxyType({"source": "work_item_dispatch"})),
        ],
    )
    assert [message["id"] for message in verdict["messages"]] == ["proxy"]


@pytest.mark.asyncio
async def test_a_take_with_only_other_source_rows_has_no_verdict(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    rig.say("captain", "Implement the thing", EPOCH + 5, metadata={"source": "work_item_dispatch", "work_item_id": "w-1"})
    await rig.open(EPOCH + 10)
    assert rig.record(1)["verdict"] == {"status": "none", "source": "captain_chat", "messages": []}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {"client_message_id": "c-1"},
        {"slash_command": "x"},
        *({"source": source} for source in sorted(pr.CAPTAIN_SOURCES)),
    ],
    ids=["empty", "client_message_id", "slash_command", *sorted(pr.CAPTAIN_SOURCES)],
)
async def test_verdict_binds_captain_rows_without_a_source_or_from_a_captain_source(tmp_path, metadata):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    message_id = rig.say("captain", "  Lovely tone | really  ", EPOCH + 5, metadata=metadata)
    await rig.open(EPOCH + 10)

    assert rig.record(1)["verdict"]["messages"] == [
        {"id": message_id, "at": "2001-09-09T01:46:45.000Z", "text": "  Lovely tone | really  ", "truncated": False}
    ]


def test_the_captain_sources_are_the_hxi_chat_routes():
    assert pr.CAPTAIN_SOURCES == frozenset({"inline_callsign", "multi_agent_chat", "captain_chat_vision"})


@pytest.mark.asyncio
async def test_verdict_caps_three_messages_and_truncates(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    bodies = ["a" * 2000, "b" * 2001, "c" * 5000, "fourth", "fifth"]
    ids = [rig.say("captain", body, EPOCH + 5 + index) for index, body in enumerate(bodies)]
    await rig.open(EPOCH + 20)

    messages = rig.record()["verdict"]["messages"]
    assert [message["id"] for message in messages] == ids[:3]
    assert [message["text"] for message in messages] == ["a" * 2000, "b" * 2000, "c" * 2000]
    assert [message["truncated"] for message in messages] == [False, True, True]


@pytest.mark.asyncio
async def test_unbound_take_is_pending_and_empty_window_is_none(tmp_path):
    rig = Rig(tmp_path)
    take, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Lovely.", EPOCH + 5)
    assert len(rig.records.writes) == 1
    assert rig.record()["verdict"] == {"status": "pending", "source": "captain_chat", "messages": []}

    other = rig.new_thread()
    rig.say("captain", "before the take", EPOCH + 0.5, thread_id=other)
    _, other_path = await rig.play(EPOCH + 1, thread_id=other)
    rig.say("captain", "after the next take was requested", EPOCH + 11, thread_id=other)
    await rig.open(EPOCH + 10, thread_id=other)

    assert [write["path"] for write in rig.records.writes] == [path, other_path, other_path]
    assert rig.record()["verdict"] == {"status": "none", "source": "captain_chat", "messages": []}
    assert "| Verdict | none |" in rig.records.writes[-1]["content"]


@pytest.mark.asyncio
async def test_write_failure_returns_none_and_logs(tmp_path, caplog):
    rig = Rig(tmp_path)
    rig.records.fail_calls = {1}
    take = await rig.open(EPOCH + 1)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        path = await rig.close(take, EPOCH + 3, "played", **PLAYED)

    assert path is None
    assert rig.records.writes == []
    logged = _logged(caplog)
    assert len(logged) == 1 and take.take_id[:8] in logged[0].getMessage() and rig.thread_id in logged[0].getMessage()
    assert logged[0].exc_info is not None
    rig.say("captain", "hello", EPOCH + 4)
    await rig.open(EPOCH + 10)
    assert len(rig.records.attempts) == 1
    assert rig.service._publishing == {}


@pytest.mark.asyncio
async def test_rebind_updates_the_same_path(tmp_path):
    rig = Rig(tmp_path)
    _, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    rig.callsigns.names["counselor"] = "Ezri-II"
    await rig.open(EPOCH + 10)
    await rig.open(EPOCH + 20)

    first, second = rig.records.writes
    assert first["path"] == second["path"] == path
    assert first["author"] == second["author"] == "Ezri"
    before, after = rig.record(0), rig.record(1)
    assert (before["verdict"]["status"], after["verdict"]["status"]) == ("pending", "bound")
    assert {key: value for key, value in after.items() if key != "verdict"} == {
        key: value for key, value in before.items() if key != "verdict"
    }
    assert first["content"].splitlines()[0] == second["content"].splitlines()[0]


@pytest.mark.asyncio
async def test_record_carries_intent_rules_and_curves_summary(tmp_path):
    rig = Rig(tmp_path)
    performed = _performed()
    performance = performed[2]
    take = await rig.open(EPOCH + 1, performed=performed)
    await rig.close(take, EPOCH + 3, "played", **PLAYED)

    record = rig.record()
    assert record["phrase"]["intent"] == {
        "dynamics": "mf",
        "shape": "crescendo",
        "shape_amount": "slight",
        "articulation": "legato",
        "vibrato": "long_notes",
        "vibrato_width": "medium",
        "vibrato_speed": "medium",
        "bow": "normal",
    }
    assert [note["marks"] for note in record["phrase"]["notes"]] == [["accent"], [], ["vibrato"], [], []]
    performer = record["performer"]
    assert performer["rules"] == "violin/builtin/1"
    assert performer["rules_version"] == 1
    assert re.fullmatch("[0-9a-f]{64}", performer["rules_sha256"])
    assert performer["rules_sha256"] == performance.rules_sha256
    assert performer["overrides"] == {}
    assert performer["joins"] == sum(performance.joins) > 0
    assert performer["dropped_controls"] == []
    assert set(performer["curves"]) == set(CONTROL_NAMES)
    for curve in performance.curves:
        values = [value for _, value in curve.points]
        assert performer["curves"][curve.name] == {
            "interp": curve.interp,
            "points": len(curve.points),
            "min": min(values),
            "max": max(values),
            "sha256": hashlib.sha256(canonical_json(curve.points)).hexdigest(),
        }


@pytest.mark.asyncio
async def test_record_stores_control_map_and_state_hash_from_hello(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    bare = dataclasses.replace(
        HOST, state_sha256=None, control_map=MappingProxyType({"expression": "cc11"}), control_rate_hz=50.0, sample_rate=48000
    )
    take = await rig.open(EPOCH + 10, host=bare, performed=_performed(controls=("expression",)))
    await rig.close(take, EPOCH + 12, "played", **PLAYED)

    first, second = rig.record(0)["instrument"], rig.record(-1)["instrument"]
    assert first["control_map"] == {
        "bow_pressure": "param:bow_pressure",
        "expression": "cc11",
        "vibrato_depth": "cc1",
        "vibrato_rate": "cc19",
    }
    assert (first["state_sha256"], first["control_rate_hz"], first["sample_rate"]) == ("ab" * 32, 100.0, 44100)
    assert second["control_map"] == {"expression": "cc11"}
    assert (second["state_sha256"], second["control_rate_hz"], second["sample_rate"]) == (None, 50.0, 48000)
    assert rig.record(-1)["performer"]["dropped_controls"] == ["bow_pressure", "vibrato_depth", "vibrato_rate"]


@pytest.mark.asyncio
async def test_record_reserves_practice_measured_round_session_as_null(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    await rig.open(EPOCH + 10)

    for record in (rig.record(0), rig.record(1)):
        for name in ("measured", "round", "session", "practice", "recording"):
            assert name in record and record[name] is None


@pytest.mark.asyncio
async def test_record_holds_no_curve_points_and_curves_reproduce_from_record(tmp_path):
    rig = Rig(tmp_path)
    performed = _performed(overrides={"accent": 1.5})
    take = await rig.open(EPOCH + 1, performed=performed)
    await rig.close(take, EPOCH + 3, "played", **PLAYED)

    record = rig.record()
    performer = record["performer"]
    assert performer["overrides"] == {"accent": 1.5}
    for summary in performer["curves"].values():
        assert set(summary) == {"interp", "points", "min", "max", "sha256"}
        assert type(summary["points"]) is int
    assert not [item for item in _walk(record) if isinstance(item, list) and any(isinstance(i, list) for i in item)]

    shown = record["phrase"]
    request = {key: shown[key] for key in ("tempo_bpm", "key", "time_signature", "count_in_beats", "click", "intent", "notes")}
    request["title"] = shown["title"]
    controls = [name for name in CONTROL_NAMES if name not in performer["dropped_controls"]]
    again = _performed(request, overrides=performer["overrides"], controls=controls)
    assert summarise(again[2]) == performer
    assert summarise(_performed(request, controls=controls)[2])["rules_sha256"] != performer["rules_sha256"]


@pytest.mark.asyncio
async def test_discard_take_writes_nothing(tmp_path, caplog):
    assert not inspect.iscoroutinefunction(PracticeRecordService.discard_take)
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)
    assert rig.service.discard_take(take) is None
    assert rig.records.attempts == []
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        assert await rig.close(take, EPOCH + 3, "played", **PLAYED) is None
    assert rig.records.attempts == []
    rig.say("captain", "hello", EPOCH + 4)
    await rig.open(EPOCH + 10)
    assert rig.records.attempts == []

    _, path = await rig.play(EPOCH + 20)
    busy = await rig.open(EPOCH + 30)
    assert len(rig.records.attempts) == 2 and rig.records.writes[1]["path"] == path
    rig.service.discard_take(busy)
    await rig.open(EPOCH + 40)
    assert len(rig.records.attempts) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["busy", "host_unavailable", "no_instrument", "unknown", "", None])
async def test_close_take_refuses_an_unrecorded_outcome(tmp_path, outcome):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)
    with pytest.raises(ValueError):
        await rig.service.close_take(take, outcome)
    assert rig.records.attempts == []
    assert await rig.close(take, EPOCH + 3, "cancelled") is not None


@pytest.mark.asyncio
async def test_every_recorded_outcome_is_written_as_given(tmp_path):
    assert RECORDED_OUTCOMES == ("played", "silent", "cancelled", "host_failed", "timeout")
    rig = Rig(tmp_path)
    records = []
    for number, outcome in enumerate(RECORDED_OUTCOMES):
        take = await rig.open(EPOCH + 10 * number)
        await rig.close(take, EPOCH + 10 * number + 2, outcome)
        records.append(rig.record())
    assert [record["outcome"] for record in records] == list(RECORDED_OUTCOMES)
    assert all(record["played_seconds"] is None for record in records)
    assert all(record["render"] == {"peak_dbfs": None, "peak_scaled": False, "control_events": 0} for record in records)


@pytest.mark.asyncio
async def test_non_finite_figures_are_recorded_as_null(tmp_path):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)
    path = await rig.close(take, EPOCH + 3, "played", played_s=float("nan"), peak_dbfs=float("-inf"))
    assert path is not None
    assert (rig.record()["played_seconds"], rig.record()["render"]["peak_dbfs"]) == (None, None)


@pytest.mark.asyncio
async def test_render_facts_are_recorded_as_given(tmp_path):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)
    await rig.close(take, EPOCH + 5, "played", played_s=3.25, peak_dbfs=-6.0, peak_scaled=True, control_events=7)

    record = rig.record()
    assert record["played_seconds"] == 3.25
    assert record["render"] == {"peak_dbfs": -6.0, "peak_scaled": True, "control_events": 7}


@pytest.mark.asyncio
async def test_marks_that_do_not_match_the_notes_are_not_recorded(tmp_path, caplog):
    rig = Rig(tmp_path)
    phrase, interpretation, performance = _performed()
    short = dataclasses.replace(interpretation, marks=interpretation.marks[:-1])
    take = await rig.open(EPOCH + 1, performed=(phrase, short, performance))
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        assert await rig.close(take, EPOCH + 3, "played", **PLAYED) is None
    assert rig.records.attempts == [] and len(_logged(caplog)) == 1


@pytest.mark.asyncio
async def test_pending_takes_are_capped_at_twenty_and_the_oldest_is_dropped_with_a_log_line(tmp_path, caplog):
    rig = Rig(tmp_path)
    takes = [await rig.open(EPOCH + 10 * number) for number in range(21)]
    paths = []
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        for number, take in enumerate(takes):
            paths.append(await rig.close(take, EPOCH + 10 * number + 5, "played", **PLAYED))
    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and takes[0].take_id[:8] in logged[0] and paths[0] in logged[0]
    assert len(rig.records.writes) == 21

    rig.say("captain", "about the second take", EPOCH + 12)
    await rig.open(EPOCH + 1000)
    rebound = rig.records.writes[21:]
    assert [write["path"] for write in rebound] == paths[1:]
    verdicts = [_record_of(write["content"])["verdict"] for write in rebound]
    assert [verdict["status"] for verdict in verdicts] == ["bound"] + ["none"] * 19
    assert verdicts[0]["messages"][0]["text"] == "about the second take"


@pytest.mark.asyncio
async def test_open_take_binds_only_its_own_thread(tmp_path):
    rig = Rig(tmp_path)
    other = rig.new_thread()
    _, path = await rig.play(EPOCH + 1)
    _, other_path = await rig.play(EPOCH + 1, thread_id=other)
    await rig.open(EPOCH + 10)
    assert [write["path"] for write in rig.records.writes] == [path, other_path, path]
    await rig.open(EPOCH + 20, thread_id=other)
    assert [write["path"] for write in rig.records.writes][3:] == [other_path]


@pytest.mark.asyncio
async def test_successive_takes_in_one_thread_each_bind_their_own_window(tmp_path):
    rig = Rig(tmp_path)
    first = await rig.open(EPOCH + 1)
    await rig.close(first, EPOCH + 4, "played", **PLAYED)
    before_second = rig.say("captain", "after the first take began, before the second request", EPOCH + 3)
    second = await rig.open(EPOCH + 5)
    await rig.close(second, EPOCH + 8, "played", **PLAYED)
    after_second = rig.say("captain", "after the second request", EPOCH + 12)
    await rig.open(EPOCH + 20)

    rebound = [_record_of(write["content"]) for write in rig.records.writes]
    rebound = [record for record in rebound if record["verdict"]["status"] != "pending"]
    assert [(record["take_id"], [message["id"] for message in record["verdict"]["messages"]]) for record in rebound] == [
        (first.take_id, [before_second]),
        (second.take_id, [after_second]),
    ]


@pytest.mark.asyncio
async def test_a_long_thread_still_binds_the_captains_next_words(tmp_path):
    rig = Rig(tmp_path, spy={})
    for number in range(230):
        rig.say("system", f"filler {number}", EPOCH - 500 + number)
    await rig.play(EPOCH + 1)
    rig.say("captain", "lovely", EPOCH + 5)
    await rig.open(EPOCH + 10)

    assert [message["text"] for message in rig.record()["verdict"]["messages"]] == ["lovely"]
    assert all(call.newest for call in rig.reader.calls)
    assert rig.reader.calls[0].before == EPOCH + 10
    assert len(rig.reader.calls) == 1


@pytest.mark.asyncio
async def test_a_window_longer_than_one_page_binds_its_first_words(tmp_path):
    rig = Rig(tmp_path, spy={})
    await rig.play(EPOCH + 1)
    rig.say("captain", "first words", EPOCH + 5)
    for number in range(450):
        rig.say("system", f"chatter {number}", EPOCH + 6 + number * 0.01)
    rig.say("captain", "much later", EPOCH + 100)
    await rig.open(EPOCH + 200)

    assert [message["text"] for message in rig.record()["verdict"]["messages"]] == ["first words", "much later"]
    assert len(rig.reader.calls) == 3


@pytest.mark.asyncio
async def test_messages_tied_at_a_page_edge_are_not_lost(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    for letter in "abc":
        rig.say("captain", f"tied {letter}", EPOCH + 5, message_id=f"tie-{letter}")
    for number in range(198):
        rig.say("system", f"chatter {number}", EPOCH + 6 + number * 0.01)
    await rig.open(EPOCH + 200)

    messages = rig.record()["verdict"]["messages"]
    assert [message["id"] for message in messages] == ["tie-a", "tie-b", "tie-c"]


@pytest.mark.asyncio
async def test_a_full_page_of_tied_messages_cannot_loop_the_read(tmp_path):
    rig = Rig(tmp_path, spy={"max_calls": 20})
    await rig.play(EPOCH + 1)
    for number in range(205):
        rig.say("system", f"chatter {number}", EPOCH + 5)
    rig.say("captain", "tied with the chatter", EPOCH + 5)
    take = await rig.open(EPOCH + 200)

    assert take.thread_id == rig.thread_id
    assert len(rig.reader.calls) <= 3


@pytest.mark.asyncio
async def test_a_page_that_reaches_the_window_start_ends_the_read(tmp_path):
    rig = Rig(tmp_path, spy={})
    await rig.play(EPOCH + 1)
    rig.say("system", "exactly at the start", EPOCH + 1.0)
    for number in range(198):
        rig.say("system", f"chatter {number}", EPOCH + 2 + number * 0.01)
    rig.say("captain", "nice", EPOCH + 5)
    await rig.open(EPOCH + 10)

    assert [message["text"] for message in rig.record()["verdict"]["messages"]] == ["nice"]
    assert len(rig.reader.calls) == 1


@pytest.mark.asyncio
async def test_captain_messages_at_the_window_edges_are_outside_it(tmp_path):
    rig = Rig(tmp_path, spy={"ignore_before": True})
    await rig.play(EPOCH + 1)
    rig.say("captain", "exactly at the start", EPOCH + 1.0)
    inside_low = rig.say("captain", "just after the start", EPOCH + 1.001)
    inside_high = rig.say("captain", "just before the next request", EPOCH + 9.999)
    rig.say("captain", "exactly at the next request", EPOCH + 10.0)
    rig.say("captain", "after the next request", EPOCH + 10.5)
    await rig.open(EPOCH + 10.0)

    assert [message["id"] for message in rig.record()["verdict"]["messages"]] == [inside_low, inside_high]


@pytest.mark.asyncio
async def test_restart_leaves_an_unbound_take_pending(tmp_path):
    rig = Rig(tmp_path)
    _, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    restarted = PracticeRecordService(
        CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records),
        rig.store,
        rig.callsigns,
        clock=rig.clock,
    )
    rig.clock.now = EPOCH + 10
    phrase, interpretation, performance = _performed()
    await restarted.open_take("agent-1", "counselor", rig.thread_id, phrase, interpretation, performance, HOST)

    assert [write["path"] for write in rig.records.writes] == [path]
    assert rig.record()["verdict"]["status"] == "pending"


@pytest.mark.asyncio
async def test_the_injected_clock_is_the_only_clock(tmp_path):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1.25)
    await rig.close(take, EPOCH + 3.5, "played", **PLAYED)

    assert (take.requested_at, take.started_at) == (EPOCH + 1.25, EPOCH + 1.25)
    record = rig.record()
    assert (record["requested_at"], record["started_at"], record["ended_at"]) == (
        "2001-09-09T01:46:41.250Z",
        "2001-09-09T01:46:41.250Z",
        "2001-09-09T01:46:43.500Z",
    )
    assert "20010909T014641Z" in rig.records.writes[0]["path"]


@pytest.mark.asyncio
async def test_without_a_clock_the_service_reads_wall_time(tmp_path):
    rig = Rig(tmp_path)
    writer = CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records)
    service = PracticeRecordService(writer, rig.store, rig.callsigns)
    phrase, interpretation, performance = _performed()
    before = time.time()
    take = await service.open_take("agent-1", "counselor", rig.thread_id, phrase, interpretation, performance, HOST)
    assert before - CLOCK_TOLERANCE_S <= take.requested_at <= time.time() + CLOCK_TOLERANCE_S


@pytest.mark.asyncio
async def test_thread_store_is_read_off_the_event_loop(tmp_path):
    rig = Rig(tmp_path, spy={})
    first = await rig.open(EPOCH + 1)
    assert rig.reader.calls == []
    await rig.close(first, EPOCH + 3, "played", **PLAYED)
    await rig.open(EPOCH + 10)
    assert rig.reader.calls and all(call.thread != threading.get_ident() for call in rig.reader.calls)


@pytest.mark.asyncio
async def test_callsign_falls_back_to_the_agent_type(tmp_path):
    rig = Rig(tmp_path, names={})
    take, path = await rig.play(EPOCH + 1)
    assert path == f"creative/counselor/music-take-20010909T014641Z-{take.take_id[:8]}.md"
    assert rig.records.writes[0]["content"].splitlines()[0] == "# counselor, playing a synthesizer voice: Twinkle"
    assert rig.record()["callsign"] == "counselor"


@pytest.mark.asyncio
async def test_title_and_verdict_cannot_break_the_table_or_the_json_block(tmp_path):
    rig = Rig(tmp_path)
    title = "Evil | title\n# heading ```"
    request = dict(REQUEST, title=title, key="D | major")
    take = await rig.open(EPOCH + 1, performed=_performed(request))
    await rig.close(take, EPOCH + 3, "played", **PLAYED)
    body = "x | y\n```\n# not a heading\n```json\n{\"oops\": 1}"
    rig.say("captain", body, EPOCH + 5)
    await rig.open(EPOCH + 10)

    for write in rig.records.writes:
        content = write["content"]
        assert [line for line in content.splitlines() if line.startswith("# ")] == [content.splitlines()[0]]
        rows = _table_rows(content)
        assert len(rows) == 9 and all(len(re.findall(r"(?<!\\)\|", row)) == 3 for row in rows)
        assert _record_of(content)["phrase"]["title"] == title
    assert rig.record()["verdict"]["messages"][0]["text"] == body
    assert rig.record()["phrase"]["key"] == "D | major"


@pytest.mark.asyncio
async def test_a_second_close_writes_nothing_more(tmp_path, caplog):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)
    first = await rig.close(take, EPOCH + 3, "played", **PLAYED)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        again = await rig.close(take, EPOCH + 4, "cancelled")
    assert first is not None and again == first
    assert len(rig.records.attempts) == 1 and rig.record()["outcome"] == "played"
    assert [record.levelno for record in _logged(caplog)] == [logging.WARNING]

    rig.records.fail_calls = {3}
    failed = await rig.open(EPOCH + 10)
    assert await rig.close(failed, EPOCH + 12, "played", **PLAYED) is None
    assert await rig.close(failed, EPOCH + 13, "played", **PLAYED) is None
    assert len(rig.records.attempts) == 3


@pytest.mark.asyncio
async def test_error_text_is_logged_and_never_written(tmp_path, caplog):
    rig = Rig(tmp_path)
    said = "the worker exited with code 3 (C:\\tools\\musichost\\worker.py)"
    take = await rig.open(EPOCH + 1)
    with caplog.at_level(logging.INFO, logger=SERVICE_LOGGER):
        await rig.close(take, EPOCH + 3, "host_failed", error=said)
    assert any(said in record.getMessage() and take.take_id[:8] in record.getMessage() for record in caplog.records)
    assert "worker" not in rig.records.writes[0]["content"] and rig.record()["outcome"] == "host_failed"


@pytest.mark.asyncio
async def test_concurrent_opens_bind_a_pending_take_once(tmp_path):
    rig = Rig(tmp_path)
    await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    rig.records.hold_call = 2
    first = asyncio.create_task(rig.open(EPOCH + 10))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    second = await rig.open(EPOCH + 11)
    rig.records.release.set()
    await asyncio.wait_for(first, HANG_GUARD_S)

    assert len(rig.records.writes) == 2 and rig.record()["verdict"]["status"] == "bound"
    assert second.take_id != first.result().take_id


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["double", "real"])
async def test_a_cancelled_binding_leaves_the_persisted_record_pending_and_the_take_queued(tmp_path, kind):
    rig = Rig(tmp_path, real=kind == "real")
    _, path = await rig.play(EPOCH + 1)
    saying = rig.say("captain", "Nice", EPOCH + 5)
    rig.records.hold_call = 2
    task = asyncio.create_task(rig.open(EPOCH + 10))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    assert (await rig.persisted(path))["verdict"]["status"] == "bound"  # the store writes the file before it awaits
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert (await rig.persisted(path))["verdict"]["status"] == "pending"

    rig.say("captain", "after the cancelled request", EPOCH + 15)
    await rig.open(EPOCH + 20)
    verdict = (await rig.persisted(path))["verdict"]
    assert verdict["status"] == "bound" and [message["id"] for message in verdict["messages"]] == [saying]


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["unreadable_thread", "failed_republish"])
async def test_a_failed_binding_is_logged_and_not_retried(tmp_path, caplog, failure):
    spy = {"fail": sqlite3.OperationalError("database is locked")} if failure == "unreadable_thread" else None
    rig = Rig(tmp_path, spy=spy)
    take, _ = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    if failure == "failed_republish":
        rig.records.fail_calls = {2}
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        opened = await rig.open(EPOCH + 10)
    assert opened.thread_id == rig.thread_id
    logged = _logged(caplog)
    assert len(logged) == 1 and take.take_id[:8] in logged[0].getMessage() and "stays pending" in logged[0].getMessage()

    attempts = len(rig.records.attempts)
    if spy:
        rig.reader.fail = None
    rig.records.fail_calls = set()
    await rig.open(EPOCH + 20)
    assert len(rig.records.attempts) == attempts
    assert len(rig.records.writes) == 1 and rig.record()["verdict"]["status"] == "pending"


@pytest.mark.asyncio
async def test_a_cancelled_binding_puts_its_takes_back_oldest_first(tmp_path, caplog):
    rig = Rig(tmp_path)
    takes = [await rig.open(EPOCH + 10 * number) for number in range(21)]
    for number, take in enumerate(takes[:20]):
        await rig.close(take, EPOCH + 10 * number + 5, "played", **PLAYED)
    rig.records.hold_call = len(rig.records.attempts) + 1
    binding = asyncio.create_task(rig.open(EPOCH + 1000))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    binding.cancel()
    with pytest.raises(asyncio.CancelledError):
        await binding

    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        await rig.close(takes[20], EPOCH + 1005, "played", **PLAYED)
    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and takes[0].take_id[:8] in logged[0]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["double", "real"])
async def test_a_request_made_while_a_take_is_publishing_closes_its_window_even_when_discarded(tmp_path, kind):
    rig = Rig(tmp_path, real=kind == "real")
    rig.records.hold_call = 1
    take = await rig.open(EPOCH + 1)
    closing = asyncio.create_task(rig.close(take, EPOCH + 3, "played", **PLAYED))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    before = rig.say("captain", "before the request", EPOCH + 5)
    busy = await rig.open(EPOCH + 10)
    rig.service.discard_take(busy)
    rig.say("captain", "after the request", EPOCH + 11)
    rig.records.release.set()
    path = await asyncio.wait_for(closing, HANG_GUARD_S)
    await rig.open(EPOCH + 20)

    verdict = (await rig.persisted(path))["verdict"]
    assert verdict["status"] == "bound" and [message["id"] for message in verdict["messages"]] == [before]
    assert rig.service._publishing == {}  # a settled write leaves no take behind in the registry


@pytest.mark.asyncio
async def test_a_request_made_while_a_take_is_still_playing_does_not_close_its_window(tmp_path):
    rig = Rig(tmp_path)
    first = await rig.open(EPOCH + 1)
    busy = await rig.open(EPOCH + 4)
    rig.service.discard_take(busy)
    path = await rig.close(first, EPOCH + 6, "played", **PLAYED)
    after_it_ended = rig.say("captain", "after it ended", EPOCH + 8)
    await rig.open(EPOCH + 10)

    verdict = (await rig.persisted(path))["verdict"]
    assert [message["id"] for message in verdict["messages"]] == [after_it_ended]


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["double", "real"])
async def test_a_take_published_after_several_requests_is_bound_with_the_window_the_first_of_them_closed(tmp_path, kind):
    rig = Rig(tmp_path, real=kind == "real")
    rig.records.hold_call = 1
    first = await rig.open(EPOCH + 1)
    closing = asyncio.create_task(rig.close(first, EPOCH + 3, "played", **PLAYED))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    mid = rig.say("captain", "while the first was publishing, before the next request", EPOCH + 5)
    for at in (EPOCH + 10, EPOCH + 15):
        rig.service.discard_take(await rig.open(at))
        rig.say("captain", f"after the request at {at - EPOCH}", at + 1)
    rig.records.release.set()
    path = await asyncio.wait_for(closing, HANG_GUARD_S)
    await rig.open(EPOCH + 20)

    assert [message["id"] for message in (await rig.persisted(path))["verdict"]["messages"]] == [mid]


@pytest.mark.asyncio
async def test_earlier_captain_messages_behind_a_full_page_of_tied_rows_are_bound(tmp_path):
    rig = Rig(tmp_path, spy={})
    await rig.play(EPOCH + 1)
    earlier = [rig.say("captain", f"earlier {number}", EPOCH + 5 + number) for number in range(3)]
    for number in range(205):
        rig.say("system", f"tied {number}", EPOCH + 9)
    await rig.open(EPOCH + 20)

    verdict = rig.record()["verdict"]
    assert verdict["status"] == "bound" and [message["id"] for message in verdict["messages"]] == earlier
    assert [call.limit for call in rig.reader.calls] == [200, 400]


@pytest.mark.asyncio
async def test_more_tied_rows_than_the_cap_leave_the_record_pending_and_log_it(tmp_path, caplog, monkeypatch):
    monkeypatch.setattr(pr, "MAX_TIED_ROWS", 400)
    rig = Rig(tmp_path, spy={})
    take, path = await rig.play(EPOCH + 1)
    rig.say("captain", "earlier", EPOCH + 5)
    for number in range(450):
        rig.say("system", f"tied {number}", EPOCH + 9)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        await rig.open(EPOCH + 20)

    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and take.take_id[:8] in logged[0] and take.thread_id in logged[0]
    assert len(rig.records.writes) == 1 and (await rig.persisted(path))["verdict"]["status"] == "pending"
    assert [call.limit for call in rig.reader.calls] == [200, 400]


@pytest.mark.asyncio
async def test_exactly_the_cap_of_tied_rows_leaves_the_record_pending_and_says_at_least(tmp_path, caplog, monkeypatch):
    monkeypatch.setattr(pr, "MAX_TIED_ROWS", 400)
    rig = Rig(tmp_path, spy={}, real=True)
    take, path = await rig.play(EPOCH + 1)
    rig.say("captain", "earlier", EPOCH + 5)
    for number in range(400):
        rig.say("system", f"tied {number}", EPOCH + 9)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        await rig.open(EPOCH + 20)

    logged = _logged(caplog)
    assert len(logged) == 1 and take.take_id[:8] in logged[0].getMessage()
    assert "at least 400 rows share one timestamp" in str(logged[0].exc_info[1])
    assert len(rig.records.paths) == 1 and (await rig.persisted(path))["verdict"]["status"] == "pending"
    assert [call.limit for call in rig.reader.calls] == [200, 400]


@pytest.mark.asyncio
async def test_with_publications_ending_out_of_order_the_cap_drops_the_oldest_requested_take(tmp_path, caplog):
    rig = Rig(tmp_path)
    rig.records.gated = set(range(1, 22))
    takes, closing = [], []
    for number in range(21):
        takes.append(await rig.open(EPOCH + 10 * number))
        closing.append(asyncio.create_task(rig.close(takes[-1], EPOCH + 10 * number + 5, "played", **PLAYED)))
        await asyncio.wait_for(rig.records.arrived[number + 1].wait(), HANG_GUARD_S)
    said = rig.say("captain", "about the second take", EPOCH + 12)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        for number in reversed(range(21)):
            rig.records.gate[number + 1].set()
            await asyncio.wait_for(closing[number], HANG_GUARD_S)
    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and takes[0].take_id[:8] in logged[0] and takes[0].path in logged[0]

    await rig.open(EPOCH + 1000)
    verdicts = [(await rig.persisted(take.path))["verdict"] for take in takes]
    assert [verdict["status"] for verdict in verdicts] == ["pending", "bound"] + ["none"] * 19
    assert [message["id"] for message in verdicts[1]["messages"]] == [said]


@pytest.mark.asyncio
async def test_a_take_closed_while_a_binding_is_cancelled_does_not_save_the_oldest_from_the_cap(tmp_path, caplog):
    rig = Rig(tmp_path)
    takes = [await rig.open(EPOCH + 10 * number) for number in range(20)]
    for number, take in enumerate(takes):
        await rig.close(take, EPOCH + 10 * number + 5, "played", **PLAYED)
    rig.records.hold_call = len(rig.records.attempts) + 1
    binding = asyncio.create_task(rig.open(EPOCH + 1000))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    newest = await rig.open(EPOCH + 1001)
    newest_path = await rig.close(newest, EPOCH + 1003, "played", **PLAYED)

    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        binding.cancel()
        with pytest.raises(asyncio.CancelledError):
            await binding
    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and takes[0].take_id[:8] in logged[0]
    assert (await rig.persisted(takes[0].path))["verdict"]["status"] == "pending"

    await rig.open(EPOCH + 2000)
    assert (await rig.persisted(newest_path))["verdict"]["status"] == "none"
    assert (await rig.persisted(takes[0].path))["verdict"]["status"] == "pending"
    assert (await rig.persisted(takes[1].path))["verdict"]["status"] == "none"


@pytest.mark.asyncio
async def test_a_cancellation_before_the_bound_write_started_restores_nothing(tmp_path):
    rig = Rig(tmp_path, spy={})
    _, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    rig.reader.gate = threading.Event()
    binding = asyncio.create_task(rig.open(EPOCH + 10))
    assert await asyncio.wait_for(asyncio.to_thread(rig.reader.reading.wait, HANG_GUARD_S), HANG_GUARD_S)
    binding.cancel()
    rig.reader.gate.set()
    with pytest.raises(asyncio.CancelledError):
        await binding
    assert len(rig.records.attempts) == 1

    await rig.open(EPOCH + 20)
    assert len(rig.records.attempts) == 2 and (await rig.persisted(path))["verdict"]["status"] == "bound"


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["fails", "times_out"])
async def test_a_restore_that_fails_or_times_out_is_logged_and_the_cancellation_still_propagates(
    tmp_path, caplog, monkeypatch, failure
):
    rig = Rig(tmp_path)
    take, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    rig.records.hold_call = 2
    if failure == "fails":
        rig.records.fail_calls = {3}
    else:
        rig.records.gated = {3}
        monkeypatch.setattr(pr, "RESTORE_TIMEOUT_S", 0.05)
    binding = asyncio.create_task(rig.open(EPOCH + 10))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        binding.cancel()
        done, _ = await asyncio.wait({binding}, timeout=HANG_GUARD_S)
        rig.records.gate[3].set()  # only a restore that was not bounded still waits here
        assert done, "the restore was not bounded"
        with pytest.raises(asyncio.CancelledError):
            binding.result()
    logged = [record.getMessage() for record in _logged(caplog)]
    assert len(logged) == 1 and take.take_id[:8] in logged[0] and "restore" in logged[0] and path in logged[0]

    await rig.open(EPOCH + 20)
    assert (await rig.persisted(path))["verdict"]["status"] == "bound"


@pytest.mark.asyncio
async def test_a_second_cancellation_waits_for_the_restore_to_finish(tmp_path, monkeypatch):
    rig = Rig(tmp_path)
    # The restore stays gated here, so its own deadline must not end it on a loaded host before the assertions below.
    monkeypatch.setattr(pr, "RESTORE_TIMEOUT_S", None)
    _, path = await rig.play(EPOCH + 1)
    rig.say("captain", "Nice", EPOCH + 5)
    rig.records.hold_call = 2
    rig.records.gated = {3}
    binding = asyncio.create_task(rig.open(EPOCH + 10))
    await asyncio.wait_for(rig.records.entered.wait(), HANG_GUARD_S)
    binding.cancel()
    await asyncio.wait_for(rig.records.arrived[3].wait(), HANG_GUARD_S)
    binding.cancel()
    # The restore stays gated while the second cancellation is processed: a done caller would have abandoned it.
    done, _ = await asyncio.wait({binding}, timeout=1.0)
    assert not done and 3 not in rig.records.completed

    rig.records.gate[3].set()
    with pytest.raises(asyncio.CancelledError):
        await binding
    assert 3 in rig.records.completed and (await rig.persisted(path))["verdict"]["status"] == "pending"
    assert [task for task in asyncio.all_tasks() if task is not asyncio.current_task() and not task.done()] == []


def test_module_imports_only_what_it_needs():
    allowed = {
        "__future__",
        "asyncio",
        "collections",
        "copy",  # AD-1378 S2 L4b2b3a (A126): the take's lesson fields are deep copies of what the lesson gave it
        "dataclasses",
        "datetime",
        "json",
        "logging",
        "math",
        "re",
        "time",
        "typing",
        "uuid",
    }
    tree = ast.parse(Path(pr.__file__).read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.add(node.module)
    assert modules
    for module in modules:
        # ``probos.tools.lesson_port`` is S2's (A78): the ``TakeLessonFields`` annotation of ``close_take``; asserted type-only below.
        assert (
            module.split(".")[0] in allowed
            or module.startswith(("probos.audio.expressive.", "probos.skills.violin."))
            or module == "probos.tools.lesson_port"
        ), module
    assert "probos.audio.expressive.host_client" not in {
        node.module for node in tree.body if isinstance(node, ast.ImportFrom)
    }
    assert "probos.tools.lesson_port" not in {node.module for node in tree.body if isinstance(node, ast.ImportFrom)}  # annotation only
    assert any(  # premise: the import is there, inside ``if TYPE_CHECKING:``
        isinstance(node, ast.If) and ast.unparse(node.test) == "TYPE_CHECKING"
        and any(isinstance(item, ast.ImportFrom) and item.module == "probos.tools.lesson_port" for item in node.body)
        for node in tree.body
    )


# -- AD-1378 S2 L4b2b3a: the record's path before the take is closed (A63, A127) and the lesson's four fields (A78, A126) --------------

LESSON_ID = "lesson-20010909T014000Z-aaaaaaaa"
LESSON_REF = {
    "recording_id": "rec-20010909T014640Z-aaaaaaaa", "kind": "agent_synth", "seconds": 12.4, "sha256": "ab" * 32, "status": "kept",
    "reason": None, "removed_by_captain_at": None, "removed_note": None,
}


def _in_a_lesson(*, measured: Any = "figures", recording: Any = "ref", beat: str = "attempt") -> TakeLessonFields:
    """What the lesson service hands ``close_take`` for a take played in its round 1: the measured block and the recording ref."""
    figures = {
        "against": {"lesson_id": LESSON_ID, "round": 1, "beat": "phrase", "listen_id": "listen-1"},
        "method": "probos.audio.hearing.compare v1",
        "comparison": {"offset_s": 0.1, "matched": [{"model_index": 0, "attempt_index": 0, "cents_error": 0.0}], "missed": [], "extra": []},
        "stats": {"n_model": 1, "wrong_notes": 0, "note_errors": 0, "median_abs_onset_ms": 12.5},
        "note": "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error.",
    }
    return TakeLessonFields(
        {"lesson_id": LESSON_ID, "round": 1, "beat": beat},
        LESSON_ID,
        figures if measured == "figures" else measured,
        dict(LESSON_REF) if recording == "ref" else recording,
    )


def _with_a_reader(rig: Rig) -> PracticeRecordService:
    """A service over the rig's real store that can read its records back (``mark_recording_removed`` and ``verdict_status``)."""
    writer = CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records.store)
    return PracticeRecordService(writer, rig.reader, rig.callsigns, clock=rig.clock, records=rig.records.store)


@pytest.mark.asyncio
@pytest.mark.parametrize("real", [False, True], ids=["double_store", "real_store"])
async def test_record_path_is_the_path_close_take_returns_and_is_known_before_the_take_is_closed(tmp_path, real):
    rig = Rig(tmp_path, real=real)
    take = await rig.open(EPOCH + 0.5)

    expected = rig.service.record_path(take)

    assert expected == f"creative/Ezri/music-take-20010909T014640Z-{take.take_id[:8]}.md"
    assert not inspect.iscoroutinefunction(PracticeRecordService.record_path)  # synchronous: the lesson names it before the take closes
    assert pr._TAKE_PATH.fullmatch(expected)  # the shape ``mark_recording_removed`` accepts
    if not real:
        assert rig.records.attempts == []  # nothing was read or written to know it
    path = await rig.close(take, EPOCH + 13.0, "played", **PLAYED)
    assert path == expected  # the one the real writer returned
    assert rig.service.record_path(take) == expected  # and it does not move once the take is closed


@pytest.mark.asyncio
async def test_record_path_uses_the_callsign_close_take_does_and_raises_when_the_registry_does(tmp_path):
    rig = Rig(tmp_path, names={})  # no callsign for the agent type: the type stands in
    take = await rig.open(EPOCH + 1)
    expected = rig.service.record_path(take)
    assert expected.startswith("creative/counselor/music-take-")
    assert await rig.close(take, EPOCH + 2, "played", **PLAYED) == expected

    class _Raises:
        def get_callsign(self, agent_type: str) -> str:
            raise RuntimeError("the registry is down")

    writer = CreativeOutputWriter(None, SimpleNamespace(default_classification="ship"), records_store=rig.records)
    service = PracticeRecordService(writer, rig.reader, _Raises(), clock=rig.clock)
    with pytest.raises(RuntimeError, match="the registry is down"):  # not swallowed: whoever names the path decides what that means
        service.record_path(take)


def test_the_slug_and_the_path_are_each_built_in_one_place_and_the_marking_regex_reads_what_they_build():
    tree = ast.parse(Path(pr.__file__).read_text(encoding="utf-8"))
    holders: dict[str, set[str]] = {"music-take-": set(), "creative/": set()}
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(function):
                if isinstance(node, ast.JoinedStr):
                    text = "".join(part.value for part in node.values if isinstance(part, ast.Constant))
                    for prefix in holders:
                        if text.startswith(prefix):
                            holders[prefix].add(function.name)
    # A127: the slug rule and the path rule are each one module function, used by ``record_path``, ``close_take`` and ``_write``.
    assert holders == {"music-take-": {"_slug_of"}, "creative/": {"_path_of"}}
    users = {name: set() for name in ("_callsign_of", "_slug_of", "_path_of")}
    for function in ast.walk(tree):
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(function):
                if isinstance(node, ast.Name) and node.id in users:
                    users[node.id].add(function.name)
    assert users == {
        "_callsign_of": {"close_take", "record_path"}, "_slug_of": {"close_take", "record_path"}, "_path_of": {"record_path", "_write"},
    }
    take = SimpleNamespace(agent_type="counselor", requested_at=EPOCH + 0.5, take_id="0123456789abcdef0123456789abcdef")
    path = pr._path_of(pr._callsign_of(_Callsigns({"counselor": "Ezri"}), take), pr._slug_of(take))
    found = pr._TAKE_PATH.fullmatch(path)
    assert found is not None and (found["callsign"], found["slug"]) == ("Ezri", pr._slug_of(take))  # what ``mark_recording_removed`` passes on


@pytest.mark.asyncio
async def test_a_take_closed_in_a_lesson_records_the_lessons_four_fields_and_nothing_else_changes(tmp_path):
    rig = Rig(tmp_path)
    plain = await rig.open(EPOCH + 1)
    await rig.close(plain, EPOCH + 3, "played", **PLAYED)
    taken = await rig.open(EPOCH + 1)  # the same instant, so the two records differ in nothing but the take
    lesson = _in_a_lesson()

    path = await rig.close(taken, EPOCH + 3, "played", lesson=lesson, **PLAYED)

    with_lesson, without = rig.record(-1), rig.record(0)
    assert path == rig.service.record_path(taken)
    assert (with_lesson["round"], with_lesson["session"]) == ({"lesson_id": LESSON_ID, "round": 1, "beat": "attempt"}, LESSON_ID)
    assert with_lesson["measured"] == lesson.measured and with_lesson["recording"] == LESSON_REF
    assert with_lesson["audio_kept"] is False and with_lesson["practice"] is None  # a reference to a recording, and no audio in the record
    assert without["round"] is without["session"] is without["measured"] is without["recording"] is None  # outside a lesson: S0's own
    assert list(with_lesson) == list(without)  # the four fields keep their place in the record
    blank = {"round": None, "session": None, "measured": None, "recording": None}
    assert {**with_lesson, **blank, "take_id": "x"} == {**without, "take_id": "x"}  # and nothing else of the record is different
    assert all(isinstance(text, str) and "\\" not in text and ".wav" not in text for text in _walk(with_lesson["recording"]) if isinstance(text, str))


@pytest.mark.asyncio
@pytest.mark.parametrize("measured", [None, "figures"], ids=["not_measured", "measured"])
@pytest.mark.parametrize("recording", [None, "ref"], ids=["no_recording", "recording"])
async def test_a_lesson_take_with_no_figures_or_no_recording_records_null_for_what_it_has_not(tmp_path, measured, recording):
    rig = Rig(tmp_path)
    take = await rig.open(EPOCH + 1)

    await rig.close(take, EPOCH + 3, "played", lesson=_in_a_lesson(measured=measured, recording=recording, beat="retry"), **PLAYED)

    record = rig.record(-1)
    assert record["round"] == {"lesson_id": LESSON_ID, "round": 1, "beat": "retry"} and record["session"] == LESSON_ID
    assert (record["measured"] is None) == (measured is None) and (record["recording"] is None) == (recording is None)


@pytest.mark.asyncio
async def test_the_lesson_fields_are_copies_and_survive_the_binding_of_the_verdict_and_the_mark_of_a_removed_recording(tmp_path):
    rig = Rig(tmp_path, real=True)
    rig.service = _with_a_reader(rig)
    take = await rig.open(EPOCH + 1)
    lesson = _in_a_lesson()
    held = copy.deepcopy((lesson.round, lesson.measured, lesson.recording))
    path = await rig.close(take, EPOCH + 3, "played", lesson=lesson, **PLAYED)
    assert (lesson.round, lesson.measured, lesson.recording) == held  # close_take changed nothing it was given
    lesson.measured["stats"]["note_errors"] = 99  # and nothing it holds is the lesson's own: a later change of the lesson is not the take's
    lesson.round["round"], lesson.recording["status"] = 9, "removed"
    assert (await rig.persisted(path))["measured"]["stats"]["note_errors"] == 0

    rig.say("captain", "Lovely.", EPOCH + 5)
    await rig.open(EPOCH + 10)  # the next request binds the Captain's words to the take

    bound = await rig.persisted(path)
    assert bound["verdict"]["status"] == "bound" and bound["verdict"]["messages"][0]["text"] == "Lovely."
    assert (bound["round"], bound["session"], bound["measured"], bound["recording"]) == (held[0], LESSON_ID, held[1], held[2])  # kept by the rewrite
    assert bound["audio_kept"] is False and bound["practice"] is None

    assert await rig.service.mark_recording_removed(path, LESSON_REF["recording_id"], at="2001-09-09T02:00:00Z", note="removed by the Captain")
    marked = await rig.persisted(path)
    assert marked["recording"] == {**held[2], "status": "removed", "removed_by_captain_at": "2001-09-09T02:00:00Z", "removed_note": "removed by the Captain"}
    assert (marked["round"], marked["session"], marked["measured"], marked["verdict"]) == (held[0], LESSON_ID, held[1], bound["verdict"])  # and the mark
    assert await rig.service.verdict_status(path) == "bound"  # the lesson reads the verdict back from the same record


def test_close_take_takes_the_lesson_as_a_keyword_that_defaults_to_none():
    parameter = inspect.signature(PracticeRecordService.close_take).parameters["lesson"]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY and parameter.default is None
    assert not inspect.signature(PracticeRecordService.record_path).parameters.keys() - {"self", "take"}
