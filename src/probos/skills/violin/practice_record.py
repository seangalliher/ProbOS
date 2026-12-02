"""AD-1378 S0 — the practice record: one Ship's Records entry per take, with the Captain's next words as its verdict (contract section 9).

``PracticeRecordService`` is told when a take is requested (``open_take``) and how it ended (``close_take``, or ``discard_take``
when nothing sounded). A closed take is written once, at ``creative/{callsign}/music-take-{UTC stamp}-{take id}.md``, with its
verdict ``pending``. When the next take is requested in the same thread, the pending take's verdict is bound and the same path is
written again. The verdict is the Captain's own messages in that thread, read from the thread store and copied word for word:
no call takes verdict text, so nothing else can reach it. The pending takes live in memory only, so a restart leaves them pending.

A take starts when it is requested: the tool opens it right before it plays. The record keeps the note events as sent, the intent
with its defaults filled, the performer's rules and curve hashes, and the host's setup. It keeps no audio, no audio path, no curve
point and no plug-in state, and its ``recording`` stays null outside a lesson. Inside one (AD-1378 S2), ``close_take(lesson=...)``
fills the four fields the lesson gives it: ``round``, ``session``, ``measured`` and ``recording`` (a reference by id, never a
path); ``audio_kept`` stays false. The lesson service also asks where a take's record will be (``record_path``, before the take is
closed) and what its verdict shows (``verdict_status``). When the Captain removes a recording, the lesson service has the take's
``recording`` marked removed through ``mark_recording_removed``: the one other write to a take's record, which keeps its figures
and its verdict.
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import math
import re
import time
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Literal, Protocol

from probos.audio.expressive.phrase import Phrase
from probos.skills.violin.intent import Interpretation
from probos.skills.violin.performer import Performance, summarise

if TYPE_CHECKING:
    # Annotation only: the host client's module loads its whole dependency tree.
    from probos.audio.expressive.host_client import HostDescription

    # Annotation only (AD-1378 S2, A78): the lesson port holds the fields a lesson gives ``close_take``.
    from probos.tools.lesson_port import TakeLessonFields

logger = logging.getLogger(__name__)

RECORDED_OUTCOMES = ("played", "silent", "cancelled", "host_failed", "timeout")
MAX_PENDING_PER_THREAD = 20
MAX_TIED_ROWS = 2_000  # a full tied page at this size ends the read: the window is called unreadable
RESTORE_TIMEOUT_S = 5.0
MAX_VERDICT_MESSAGES = 3
MAX_VERDICT_CHARS = 2000
MEDIUM = "music"
SKILL_ID = "violin_by_ear"
CAPTAIN_ROLE = "captain"  # one of the thread store's three roles: captain, agent, system
# The HXI chat routes' `metadata.source` values (measured 2026-11-29). The Captain's own DM path writes no source. Any other
# source on a captain-role row (AD-839's "work_item_dispatch" is agent-authored) is not his words; a new channel is added here.
CAPTAIN_SOURCES = frozenset({"inline_callsign", "multi_agent_chat", "captain_chat_vision"})

_FORMAT = "probos.music.take"
_VERSION = 1
_LABEL = "creative/music"
_VERDICT_SOURCE = "captain_chat"
_UNTITLED = "untitled phrase"
_PAGE = 200  # the thread store's own page size
_ERROR_LOG_CHARS = 300
_BLANKS = re.compile(r"\s+")
_TAKE_PATH = re.compile(r"creative/(?P<callsign>[^/\\]+)/(?P<slug>music-take-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8})\.md")
_JSON_BLOCK = re.compile(r"^```json\r?\n(.*?)\r?\n```[ \t]*\r?$", re.MULTILINE | re.DOTALL)


class ThreadMessage(Protocol):
    """The five things this module reads from a chat thread message."""

    @property
    def id(self) -> str: ...

    @property
    def role(self) -> str: ...

    @property
    def body(self) -> str: ...

    @property
    def created_at(self) -> float: ...

    @property
    def metadata(self) -> Mapping[str, object]: ...


class ThreadReader(Protocol):
    """``ChatThreadStore.list_messages``: synchronous, and by default the OLDEST ``limit`` rows; ``before`` is an upper bound."""

    def list_messages(
        self, thread_id: str, *, limit: int = 200, before: float | None = None, newest: bool = False
    ) -> Sequence[ThreadMessage]: ...


class RecordWriter(Protocol):
    """``CreativeOutputWriter.publish``: writes ``creative/{author_callsign}/{topic_slug}.md`` and returns that path."""

    async def publish(
        self,
        author_callsign: str,
        topic_slug: str,
        content: str,
        *,
        medium: str,
        skill_id: str,
        department: str = "",
        classification: str | None = None,
    ) -> str: ...


class RecordReader(Protocol):
    """``RecordsStore.read_entry``: the entry at ``path`` as ``{"frontmatter", "content", "path"}``, or ``None``."""

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> dict[str, Any] | None: ...


class CallsignSource(Protocol):
    """``CallsignRegistry.get_callsign``: the display callsign for an agent type, or an empty string."""

    def get_callsign(self, agent_type: str) -> str: ...


@dataclass(eq=False)
class Take:
    """A requested take. ``take_id`` names it; the rest is what its record is made of, held until the take is settled."""

    take_id: str
    agent_id: str
    agent_type: str
    thread_id: str
    requested_at: float
    started_at: float
    phrase: Phrase
    interpretation: Interpretation
    performance: Performance
    host: HostDescription
    settled: bool = False  # closed, discarded or failed to write: it takes no further call
    path: str | None = None
    upper: float | None = None  # the first request in the thread after this take ended: where its verdict window closes


@dataclass
class _Written:
    """A take whose record is written with its verdict pending: all that binding the verdict needs, and no more."""

    take_id: str
    thread_id: str
    callsign: str
    slug: str
    path: str
    requested_at: float
    started_at: float
    record: dict[str, Any]
    upper: float | None = None


@dataclass(frozen=True)
class _Ending:
    outcome: str
    ended_at: float
    played_s: float | None
    peak_dbfs: float | None
    peak_scaled: bool
    control_events: int


def _iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _stamp(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _callsign_of(callsigns: CallsignSource, take: Take) -> str:
    return callsigns.get_callsign(take.agent_type) or take.agent_type


def _slug_of(take: Take) -> str:
    return f"music-take-{_stamp(take.requested_at)}-{take.take_id[:8]}"


def _path_of(callsign: str, slug: str) -> str:
    return f"creative/{callsign}/{slug}.md"


def _finite(value: float | None) -> float | None:
    return None if value is None or not math.isfinite(value) else float(value)


def _one_line(text: str) -> str:
    return _BLANKS.sub(" ", text).strip()


def _cell(text: str) -> str:
    return _one_line(text).replace("|", "\\|")


def _pending_verdict() -> dict[str, Any]:
    return {"status": "pending", "source": _VERDICT_SOURCE, "messages": []}


def _verdict(messages: Sequence[ThreadMessage]) -> dict[str, Any]:
    kept = [
        {
            "id": message.id,
            "at": _iso(message.created_at),
            "text": message.body[:MAX_VERDICT_CHARS],
            "truncated": len(message.body) > MAX_VERDICT_CHARS,
        }
        for message in messages[:MAX_VERDICT_MESSAGES]
    ]
    return {"status": "bound" if kept else "none", "source": _VERDICT_SOURCE, "messages": kept}


def _take_record(take: Take, callsign: str, ending: _Ending) -> dict[str, Any]:
    host = take.host
    phrase = take.phrase
    return {
        "format": _FORMAT,
        "v": _VERSION,
        "label": _LABEL,
        "skill": SKILL_ID,
        "framing": f"{callsign}, playing a synthesizer voice",
        "audio_kept": False,
        "recording": None,
        "take_id": take.take_id,
        "agent_type": take.agent_type,
        "callsign": callsign,
        "thread_id": take.thread_id,
        "requested_at": _iso(take.requested_at),
        "started_at": _iso(take.started_at),
        "ended_at": _iso(ending.ended_at),
        "outcome": ending.outcome,
        "played_seconds": ending.played_s,
        "instrument": {
            "name": host.instrument,
            "engine": host.engine,
            "engine_version": host.engine_version,
            "control_map": dict(host.control_map),
            "control_rate_hz": host.control_rate_hz,
            "legato_overlap_s": host.legato_overlap_s,
            "state_sha256": host.state_sha256,
            "sample_rate": host.sample_rate,
        },
        "phrase": {
            "title": phrase.title,
            "key": phrase.key,
            "tempo_bpm": phrase.tempo_bpm,
            "time_signature": phrase.time_signature,
            "count_in_beats": phrase.count_in_beats,
            "click": phrase.click,
            "intent": asdict(take.interpretation.intent),
            "notes": [
                {"pitch": note.pitch, "beat": note.beat, "beats": note.beats, "velocity": note.velocity, "marks": list(marks)}
                for note, marks in zip(phrase.notes, take.interpretation.marks, strict=True)
            ],
        },
        "performer": summarise(take.performance),
        "render": {
            "peak_dbfs": ending.peak_dbfs,
            "peak_scaled": ending.peak_scaled,
            "control_events": ending.control_events,
        },
        "verdict": _pending_verdict(),
        "measured": None,
        "round": None,
        "session": None,
        "practice": None,
    }


def _in_lesson(record: dict[str, Any], lesson: TakeLessonFields) -> dict[str, Any]:
    """``record`` with the four fields of the lesson it was played in (section 5, A78, A126), each a deep copy so that the
    lesson's own state is never shared with the record. ``audio_kept`` and ``practice`` are not touched, and the fields keep their
    place in the record."""
    return {
        **record,
        "round": copy.deepcopy(dict(lesson.round)),
        "session": lesson.session,
        "measured": None if lesson.measured is None else copy.deepcopy(dict(lesson.measured)),
        "recording": None if lesson.recording is None else copy.deepcopy(dict(lesson.recording)),
    }


def _render(record: dict[str, Any]) -> str:
    """The entry's Markdown: heading, one line, a short table and the record as one fenced ``json`` block."""
    phrase = record["phrase"]
    verdict = record["verdict"]
    played = record["played_seconds"]
    outcome = record["outcome"] if played is None else f"{record['outcome']} ({played:.1f} s)"
    said = " / ".join(message["text"] for message in verdict["messages"]) or "-"
    rows = (
        ("Time", record["requested_at"]),
        ("Key", phrase["key"]),
        ("Tempo", f"{phrase['tempo_bpm']:g} bpm, {phrase['time_signature']}"),
        ("Notes", str(len(phrase["notes"]))),
        ("Outcome", outcome),
        ("Verdict", verdict["status"]),
        ("Verdict text", said),
    )
    lines = [
        f"# {_one_line(record['framing'])}: {_one_line(phrase['title'] or _UNTITLED)}",
        "",
        f"Synthesizer voice: {_one_line(record['instrument']['name'])}. Note events as sent; no audio kept.",
        "",
        "| Field | Value |",
        "|---|---|",
        *(f"| {name} | {_cell(value)} |" for name, value in rows),
        "",
        "```json",
        json.dumps(record, indent=2, ensure_ascii=False, allow_nan=False),
        "```",
        "",
    ]
    return "\n".join(lines)


def _standing_of(entry: Mapping[str, Any]) -> dict[str, str] | None:
    """The classification and department an entry already has, as the keywords ``publish`` takes to keep them, or ``None``.

    ``None`` when the standing cannot be read safely, so a mark would have to guess it: frontmatter that is not a mapping or
    is empty (the store reads an entry whose frontmatter does not parse as ``{}``, which is private), no ``classification``, or a
    ``department`` classification without a text department. A classification that is present but empty or not text reads as
    ``private`` (BF-966), so it is kept as ``private`` rather than let ``publish`` fall back to its default."""
    frontmatter = entry.get("frontmatter")
    if not isinstance(frontmatter, Mapping) or "classification" not in frontmatter:
        return None
    value = frontmatter["classification"]
    standing = {"classification": value if isinstance(value, str) and value else "private"}
    department = frontmatter.get("department")
    if isinstance(department, str) and department:
        standing["department"] = department
    elif standing["classification"] == "department":
        return None
    return standing


def _take_of(text: str) -> dict[str, Any] | None:
    """The take record in an entry's Markdown (the one fenced ``json`` block ``_render`` writes), or ``None``."""
    blocks = _JSON_BLOCK.findall(text)
    if len(blocks) != 1:
        return None
    try:
        record = json.loads(blocks[0])
    except ValueError:
        return None
    return record if isinstance(record, dict) and record.get("format") == _FORMAT and record.get("v") == _VERSION else None


def _is_captain_words(message: ThreadMessage) -> bool:
    """A ``role == "captain"`` row whose ``metadata`` is a mapping with no ``source`` or one of ``CAPTAIN_SOURCES``."""
    if message.role != CAPTAIN_ROLE:
        return False
    metadata = getattr(message, "metadata", None)
    return isinstance(metadata, Mapping) and metadata.get("source") in (None, *CAPTAIN_SOURCES)


class _IncompleteWindow(Exception):
    """The verdict window could not be read to its start: a binding that raises this leaves its record pending."""


def _captain_window(threads: ThreadReader, thread_id: str, lower: float, upper: float) -> list[ThreadMessage]:
    """Every Captain message with ``lower < created_at < upper``, oldest first. Synchronous: run it off the event loop.

    The store has no lower bound, so the thread is read newest page first, backwards from ``upper``, until a page reaches
    ``lower`` or the thread ends. A page's oldest timestamp is read again with the next page, so rows tied on it are not lost.
    A full page that holds one timestamp cannot move the cursor, so it is read again from the same cursor with twice the
    limit, up to ``MAX_TIED_ROWS``; a full tied page at the cap leaves the window unreadable (``_IncompleteWindow``), never an
    empty one.
    """
    found: dict[str, ThreadMessage] = {}
    cursor = upper
    limit = _PAGE
    while True:
        page = threads.list_messages(thread_id, limit=limit, before=cursor, newest=True)
        for message in page:
            if _is_captain_words(message) and lower < message.created_at < upper:
                found.setdefault(message.id, message)
        if len(page) < limit or page[0].created_at <= lower:
            break
        reread = math.nextafter(page[0].created_at, math.inf)
        if page[0].created_at == page[-1].created_at:
            if limit >= MAX_TIED_ROWS:
                raise _IncompleteWindow(f"at least {MAX_TIED_ROWS} rows share one timestamp")
            limit = min(limit * 2, MAX_TIED_ROWS)
        else:
            limit = _PAGE
        cursor = min(cursor, reread)
    return sorted(found.values(), key=lambda message: (message.created_at, message.id))


class PracticeRecordService:
    """Writes each take's record and binds the Captain's next words to it as the verdict (section 9, D9, D10).

    ``writer`` is ``runtime.creative_output_writer``, ``threads`` is ``runtime.chat_thread_store`` and ``callsigns`` is
    ``runtime.callsign_registry``. The verdict of a pending take is the first three Captain messages in its thread (``role ==
    "captain"``, and a ``metadata.source`` that is absent or in ``CAPTAIN_SOURCES``: AD-839's agent-authored work-item rows are
    skipped and take no slot) with ``take.started_at < created_at <`` the take's ``upper``: the time of the first request in the
    thread after the take ended (a request counts whether or not it later sounds), each cut to 2,000 characters. It is bound
    when the next take is requested in that thread: a take with no such request stays pending. A verdict window that cannot
    be read to its start leaves the record pending. Callsigns are not validated here: the records store bounds the path.

    ``records`` (``runtime.records_store``) is read by ``mark_recording_removed`` and ``verdict_status`` only, which AD-1378 S2's
    lesson service calls when the Captain removes a recording and when it refreshes or closes a lesson record; a service built
    without it cannot mark a take record, and ``verdict_status`` answers ``None``. ``record_path`` says where a take's record
    will be written, before ``close_take`` writes it, so that a lesson can name it; ``close_take(lesson=...)`` writes the
    lesson's four fields into the record.
    """

    def __init__(
        self,
        writer: RecordWriter,
        threads: ThreadReader,
        callsigns: CallsignSource,
        *,
        clock: Callable[[], float] = time.time,
        records: RecordReader | None = None,
    ) -> None:
        self._writer = writer
        self._threads = threads
        self._callsigns = callsigns
        self._clock = clock
        self._records = records
        self._pending: dict[str, list[_Written]] = {}
        self._publishing: dict[str, list[Take]] = {}  # closed takes whose write has not ended: not yet in ``_pending``
        self._removals: dict[str, dict[str, dict[str, str]]] = {}  # record path -> recording id -> the removal's fields

    async def open_take(
        self,
        agent_id: str,
        agent_type: str,
        thread_id: str,
        phrase: Phrase,
        interpretation: Interpretation,
        performance: Performance,
        host: HostDescription,
    ) -> Take:
        """Request a take: close the windows of this thread's ended takes, bind those already written, return the new one."""
        now = self._clock()
        for ended in (*self._publishing.get(thread_id, ()), *self._pending.get(thread_id, ())):
            if ended.upper is None:
                ended.upper = now
        await self._bind_due(thread_id, now)
        return Take(uuid.uuid4().hex, agent_id, agent_type, thread_id, now, now, phrase, interpretation, performance, host)

    async def close_take(
        self,
        take: Take,
        outcome: str,
        *,
        played_s: float | None = None,
        peak_dbfs: float | None = None,
        peak_scaled: bool = False,
        control_events: int = 0,
        error: str | None = None,
        lesson: TakeLessonFields | None = None,
    ) -> str | None:
        """Write the take's record, its verdict pending, and return its path; ``None`` after a logged write failure.

        ``outcome`` is one of ``RECORDED_OUTCOMES`` (anything else is a ``ValueError``). ``error`` is logged and never written:
        a host's sentence can name a file. ``lesson`` is what the lesson the take was played in says of it (AD-1378 S2, A78,
        A126): the record's ``round``, ``session``, ``measured`` and ``recording`` are deep copies of its fields, ``audio_kept``
        stays false and ``practice`` stays null; outside a lesson all four stay null. A take settles once, so a second call writes
        nothing and returns the first path.
        """
        if outcome not in RECORDED_OUTCOMES:
            raise ValueError(f"a take is recorded as one of {', '.join(RECORDED_OUTCOMES)}, not {outcome!r}")
        if take.settled:
            logger.warning("AD-1378: take %s is already settled; nothing is written", take.take_id[:8])
            return take.path
        take.settled = True
        if error:
            logger.info("AD-1378: take %s ended as %s: %s", take.take_id[:8], outcome, error[:_ERROR_LOG_CHARS])
        try:
            callsign = _callsign_of(self._callsigns, take)
            ending = _Ending(
                outcome, self._clock(), _finite(played_s), _finite(peak_dbfs), bool(peak_scaled), int(control_events)
            )
            record = _take_record(take, callsign, ending)
            if lesson is not None:
                record = _in_lesson(record, lesson)
            slug = _slug_of(take)
            # Registered before the first await: a request made while the write runs still closes this take's window.
            publishing = self._publishing.setdefault(take.thread_id, [])
            publishing.append(take)
            try:
                path = await self._write(callsign, slug, record)
            finally:
                publishing.remove(take)
                if not publishing:
                    self._publishing.pop(take.thread_id, None)
        except Exception:
            logger.warning(
                "AD-1378: could not write the practice record for take %s in thread %s; the take is not recorded",
                take.take_id[:8],
                take.thread_id,
                exc_info=True,
            )
            return None
        take.path = path
        self._hold(
            take.thread_id,
            [
                _Written(
                    take.take_id, take.thread_id, callsign, slug, path, take.requested_at, take.started_at, record, take.upper
                )
            ],
        )
        return path

    def discard_take(self, take: Take) -> None:
        """Drop a take that never sounded (busy, no host, no instrument): nothing is written, now or later."""
        take.settled = True

    def record_path(self, take: Take) -> str:
        """Where ``close_take`` will write ``take``'s record, known before the take is closed (AD-1378 S2, A63), so that the lesson
        record can name it: ``creative/<callsign>/music-take-<UTC stamp>-<first 8 of the take id>.md``. It is the path ``close_take``
        returns, by the same callsign, slug and path rules (``close_take`` and ``_write`` use them too); if ``close_take`` then
        fails, the lesson names a path with no entry, and ``verdict_status`` answers ``None`` for it. Synchronous, and nothing is
        read or written; a callsign registry that raises raises here."""
        return _path_of(_callsign_of(self._callsigns, take), _slug_of(take))

    async def mark_recording_removed(self, record_path: str, recording_id: str, *, at: str, note: str) -> bool:
        """Mark the recording of the take record at ``record_path`` as removed by the Captain, and change nothing else.

        The take's ``recording`` keeps its figures and gains ``status: "removed"``, ``removed_by_captain_at`` (``at``, the time
        the recording's sidecar holds) and ``removed_note`` (``note``); the verdict, the measured figures and every other field
        stay as they were, and so do the entry's classification and department (it is republished with its own, not the writer's
        defaults). ``True`` when the record was rewritten, ``False`` when there was nothing to rewrite: no such entry,
        not a take record, no recording or another one, or already marked. A later write of the same record (the binding of its
        verdict, or a restore) carries the mark too, so a pending take never brings the recording back. ``ValueError`` for a path
        that is not a take record's, ``RuntimeError`` for a service built without a records reader; a failed read or write
        propagates.
        """
        found = _TAKE_PATH.fullmatch(record_path) if isinstance(record_path, str) else None
        if found is None:
            raise ValueError(f"not a take record path: {record_path!r}")
        if self._records is None:
            raise RuntimeError("the practice record service has no records reader, so it cannot mark a take record")
        removal = {"status": "removed", "removed_by_captain_at": at, "removed_note": note}
        self._removals.setdefault(record_path, {})[recording_id] = removal
        entry = await self._records.read_entry(record_path, CAPTAIN_ROLE)
        record = None if entry is None else _take_of(entry["content"])
        if record is None:
            logger.warning(
                "AD-1378: the take record at %s is missing or is not a take record, so its recording is not marked as removed",
                record_path,
            )
            return False
        ref = record.get("recording")
        if not isinstance(ref, dict) or ref.get("recording_id") != recording_id:
            return False
        if all(ref.get(key) == value for key, value in removal.items()):
            return False
        standing = _standing_of(entry)
        if standing is None:
            logger.warning(
                "AD-1378: the take record at %s has a classification that cannot be read safely, so it is not rewritten and "
                "still shows the recording as kept",
                record_path,
            )
            return False
        await self._write(found["callsign"], found["slug"], {**record, "recording": {**ref, **removal}}, standing=standing)
        return True

    async def verdict_status(self, record_path: str) -> Literal["pending", "bound", "none"] | None:
        """The verdict status the take record at ``record_path`` shows now, read from its Ship's Records entry.

        Read-only and never raises: ``None`` when this service has no records reader, there is no such entry, it is not a take
        record, its status is not ``pending``, ``bound`` or ``none``, or the read failed (a WARNING).
        """
        if self._records is None:
            return None
        try:
            entry = await self._records.read_entry(record_path, CAPTAIN_ROLE)
            record = None if entry is None else _take_of(entry["content"])
        except Exception:
            logger.warning("AD-1378: the take record at %s could not be read for its verdict status", record_path, exc_info=True)
            return None
        verdict = None if record is None else record.get("verdict")
        status = verdict.get("status") if isinstance(verdict, dict) else None
        return status if status in ("pending", "bound", "none") else None

    async def _write(
        self, callsign: str, slug: str, record: dict[str, Any], *, standing: Mapping[str, str] | None = None
    ) -> str:
        record = self._with_removal(_path_of(callsign, slug), record)
        return await self._writer.publish(
            callsign, slug, _render(record), medium=MEDIUM, skill_id=SKILL_ID, **(standing or {})
        )

    def _with_removal(self, path: str, record: dict[str, Any]) -> dict[str, Any]:
        ref = record.get("recording")
        recording_id = ref.get("recording_id") if isinstance(ref, dict) else None
        removal = self._removals.get(path, {}).get(recording_id) if isinstance(recording_id, str) else None
        return record if removal is None else {**record, "recording": {**ref, **removal}}

    def _hold(self, thread_id: str, takes: Iterable[_Written]) -> None:
        # Oldest request first, whatever order the writes ended in, so the cap drops the oldest take.
        queue = sorted([*self._pending.get(thread_id, ()), *takes], key=lambda written: written.requested_at)
        while len(queue) > MAX_PENDING_PER_THREAD:
            dropped = queue.pop(0)
            logger.warning(
                "AD-1378: thread %s holds more than %d pending takes; take %s is dropped and its record at %s stays pending",
                thread_id,
                MAX_PENDING_PER_THREAD,
                dropped.take_id[:8],
                dropped.path,
            )
        self._pending[thread_id] = queue

    async def _bind_due(self, thread_id: str, now: float) -> None:
        # The takes are taken out before the first await, so a concurrent request cannot bind them twice.
        due = self._pending.pop(thread_id, [])
        for index, written in enumerate(due):
            try:
                await self._bind(written, now if written.upper is None else written.upper)
            except asyncio.CancelledError:
                self._hold(thread_id, due[index:])
                raise
            except Exception:
                logger.warning(
                    "AD-1378: could not bind the Captain's words to take %s in thread %s; its record at %s stays pending",
                    written.take_id[:8],
                    thread_id,
                    written.path,
                    exc_info=True,
                )

    async def _bind(self, written: _Written, upper: float) -> None:
        messages = await asyncio.to_thread(_captain_window, self._threads, written.thread_id, written.started_at, upper)
        try:
            await self._write(written.callsign, written.slug, {**written.record, "verdict": _verdict(messages)})
        except asyncio.CancelledError:
            await self._restore(written)
            raise

    async def _restore(self, written: _Written) -> None:
        """Publish the pending record again after a cancelled binding: the store writes the file before it awaits.

        Shielded and bounded by ``RESTORE_TIMEOUT_S``; a second cancellation waits for it to end. It never raises.
        """
        restoring = asyncio.create_task(
            asyncio.wait_for(self._write(written.callsign, written.slug, written.record), RESTORE_TIMEOUT_S)
        )
        while not restoring.done():
            try:
                await asyncio.shield(restoring)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if restoring.cancelled() or restoring.exception() is not None:
            logger.warning(
                "AD-1378: could not restore the pending record of take %s in thread %s at %s after a cancelled binding; "
                "the record may stay bound until the take is bound again",
                written.take_id[:8],
                written.thread_id,
                written.path,
                exc_info=restoring.exception() if not restoring.cancelled() else None,
            )
