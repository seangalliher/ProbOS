"""AD-1378 S2 -- the lesson service (L4b1 to L4b2b4; contract sections 3 to 7, 12 and 15).

``LessonService`` is the one object the routes, the tools and the wiring talk to. Behind it, ``_LessonHistory`` works on
lessons that are already written: it lists them, computes progress, removes recordings at the Captain's word, settles the
lessons a restart left open, and reads the history a lesson's start-of-session check needs. That check repairs, adopts,
rewrites and removes nothing of its own; it reads the store's listing, which finishes what the Captain already decided (a
pending unlink, a declined capture). ``_LessonBeats`` drives the one lesson that is open: it starts it, ends it, moves it to
its next round, skips its retention check, lets it run out (idle or maximum minutes, checked when it is next touched) and
answers its snapshot. It also binds her tool calls to it: ``begin_beat`` hands out the ticket of one beat (the recording
reserved for it, the idle clock reset), ``observe_muted`` says the lesson is paused, and ``offer_note`` is the sentence her tools
are offered with. ``complete_listen`` completes a listen: under the lock it reads the mute again, keeps or discards the recording
and stores the beat, or the failure, in the record, and a heard model is measured against her attempt there too; ``complete_play``
does the same for a play, measuring her attempt against the phrase she heard, her retry against the model and the play of the
retention check against the previous lesson's last model heard, else its last phrase, which the start carried in memory when
the lesson carries one (A90, A124). It names the path of the take's record in the beat's block and applies, in the same write,
a close the Captain's End or an expiry held back while she played (A118). Both complete through the one skeleton
``_settle_beat``, which is handed the plan of its beat (A113). What a finished beat means for the record, and what a beat
measures, is ``lesson_beats``'s, in pure functions. A verdict still pending is refreshed from its take record whenever a lesson
record is rewritten (A62), except the write of a close's qualification, which carries the record just refreshed.

``<root>/<lesson_id>/lesson.json`` is the authority for every one of those, and it is read through the recording store; the
Ship's Records entry is rendered from the same state and published after it, never before (D21). This module writes no
file and removes none: a removal is the store's (``remove_by_captain``, called from ``_LessonHistory.remove_recordings`` and
nowhere else, D9) and the entry is the records writer's. Both sides write a lesson record through the one ``_persist_lesson``.
History is culture (D21): a lesson of another crew, or of none, is an earlier crew's, and no figure here ever mixes two
timelines.

This service is the only emitter of ``lesson_changed`` and ``lesson_recordings_removed``, through the ``emit`` it is given,
always from the event loop; the routes emit nothing, and an event is announced after the state it reports is written. A
change of the open lesson is made whole or not at all: its ``lesson.json`` is written, the lesson is held in memory and the
event follows as one unit that a cancelled caller cannot split. The skill hooks (``SkillHooks``) run last, in that same unit: she is
given the skill when a lesson opens, a completed round is an exercise of it, and a close is graded, its qualification written into
the record just written with no event (A140). A beat that begins changes memory only (its ticket, the idle
clock, A88): nothing is written for it, so a restart closes the lesson as it does after a crash (D7, D18). The mute is the
Captain's: the service reads it through ``HearingControl.muted`` and never changes it (D2, D20). Reconcile (D18) is the boot-time
pass and must run before the first lesson starts. Nothing closes a lesson at shutdown, so there is no stop here.
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
import logging
import math
import re
import secrets
import time
import unicodedata
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from functools import partial
from typing import TYPE_CHECKING, Any, Literal, Protocol, TypeVar

from probos.audio.hearing.protocol import RecordingFailed, RecordingWritten
from probos.audio.recordings import (
    LESSON_ID_RE,
    LessonProblem,
    RecordingMeta,
    RecordingNotFound,
    RecordingRemoved,
    RecordingStore,
    RemoveOutcome,
    Reservation,
)
from probos.events import EventType
from probos.skills.violin import lesson_beats
from probos.skills.violin.lesson_record import (
    CAPTAIN_LABEL,
    FORMAT,
    LABEL,
    SKILL,
    VERSION,
    RecordProblem,
    agent_label,
    parse_lesson,
    recording_ref,
    render_lesson,
)
from probos.skills.violin.lesson_state import ATTEMPTS, NEXT_SENTENCES, Event, LessonMachine, Refusal, Transition
from probos.skills.violin.progress import progress as progress_series
from probos.tools.lesson_port import (
    LESSON_OPEN_NOTE,
    LESSON_PAUSED_NOTE,
    BeatKind,
    BeatTicket,
    LessonFeedback,
    LessonRefusal,
    TakeLessonFields,
)

if TYPE_CHECKING:
    from probos.audio.expressive.host_client import PlayOutcome, RecordingInfo
    from probos.audio.expressive.phrase import Phrase
    from probos.audio.floor import FloorGrant
    from probos.audio.hearing.features import HeardPhrase
    from probos.audio.hearing.listener import ListenOutcome
    from probos.config import LessonsConfig
    from probos.skills.violin.practice_record import CallsignSource, RecordWriter, Take

logger = logging.getLogger(__name__)

MEDIUM = "music"
MAX_LIST = 100  # the most lessons one list answers
MAX_REMOVE = 50  # the most recordings one removal names (the route's own cap, kept here too)
MAX_EVENT_IDS = 25  # the most recording ids one removal event carries: the durable projection keeps 31 items of a list
MAX_LABEL = 60  # the most characters a phrase label holds once trimmed (the route's own cap, kept here too)
# The most characters a normalised phrase key holds. NFKD can expand one label character into many (U+FDFA gives 18), and the
# key rides in every lesson_changed payload, which the durable log cuts at 512 characters a string and 4,096 bytes a row
# (substrate/event_log.py): a key is refused, never cut, and this keeps the longest of the worst characters whole.
MAX_KEY = 256
UNKNOWN_TIMELINE = "unknown"
TIMELINES = ("current", "all")
_IDS_NAMED = 5  # recording ids a finding names before it says "and N more"
PAUSED = "hearing_muted"  # `paused` in a snapshot and in lesson_changed while the Captain has muted hearing (D20)
# D20: what a muted agent is told by ``begin_beat`` (the refusal's message) and by ``observe_muted`` (the block's ``next``).
PAUSE_SENTENCE = (
    "The Captain has muted hearing, so the lesson is paused: nothing is listened to or recorded until he unmutes it. "
    "The lesson resumes where it stopped."
)
_SEEN_BY = "status"  # who saw a pause when it is not named: a route call; the beats name themselves (A82)
_BEGIN_BEAT = "begin_beat"
_OBSERVE_MUTED = "observe_muted"
_COMPLETE_LISTEN = "complete_listen"
_COMPLETE_PLAY = "complete_play"
# The beat a lesson waits for in each of its open states: what a pause seen then is recorded against.
_AWAITED_BEAT = {
    "retention_check": "retention",
    "awaiting_phrase": "phrase",
    "awaiting_attempt": "attempt",
    "awaiting_model": "model",
    "awaiting_retry": "retry",
}
# The kind of recording each beat reserves (D6, D7): his instrument input for a listen, her synthesizer for a play.
_RECORDING_KIND = {"listen": "captain_instrument", "play": "agent_synth"}

_T = TypeVar("_T")
Timeline = Literal["current", "all"]
Crew = Literal["current", "earlier", "not_attributed"]


class TakeRecordMarker(Protocol):
    """``PracticeRecordService``'s three calls the lesson service makes: ``mark_recording_removed`` (a take record's recording
    marked removed, its figures kept), ``verdict_status`` (the verdict status the take record shows now, read-only; ``None`` when
    it cannot be told; it never raises) and ``record_path`` (where a take's record will be written, known before it is)."""

    async def mark_recording_removed(self, record_path: str, recording_id: str, *, at: str, note: str) -> bool: ...

    async def verdict_status(self, record_path: str) -> Literal["pending", "bound", "none"] | None: ...

    def record_path(self, take: Any) -> str:
        """Where ``close_take`` will write ``take``'s record (A63, A76), known before the take is closed so that the lesson record
        can name it. Synchronous, with nothing read or written; a callsign registry that raises raises here (A127)."""


class MuteReader(Protocol):
    """``HearingControl.muted``: the one call the lesson service makes of the hearing control (D20). The mute is the Captain's:
    the service reads it, every time it needs it, and never changes it."""

    def muted(self, agent_id: str) -> bool: ...


class SpeechSignal(Protocol):
    """``AudioFloor.signal_seen``: whether the HXI has ever posted a speech start, which a lesson record says as ``tts_signal``."""

    @property
    def signal_seen(self) -> bool: ...


class SkillHooks(Protocol):
    """The violin skill's three moments in a lesson (``ViolinSkillChain``, built by the wiring), which the lesson service calls once a
    change of the open lesson is written (A140): ``opened`` when the change opened the lesson, ``round_completed`` for each round it
    completed and ``closed`` when it closed the lesson. Each takes a deep copy of the record as written. ``closed`` answers what the
    closed record keeps as ``summary.qualification``, or ``None`` for nothing. A hook that raises is logged; it neither undoes the
    change nor keeps the next hook from running."""

    async def opened(self, record: Mapping[str, Any]) -> None: ...

    async def round_completed(self, record: Mapping[str, Any]) -> None: ...

    async def closed(self, record: Mapping[str, Any]) -> Mapping[str, Any] | None: ...


@dataclass(frozen=True)
class TakeMark:
    """A take record whose recording the Captain removed: where it is, which recording, and what to write into it."""

    record_path: str
    recording_id: str
    at: str
    note: str


@dataclass(frozen=True)
class RemovalMarks:
    """What ``apply_removals`` did to a lesson record: whether it changed, and the take records left to mark."""

    changed: bool
    takes: tuple[TakeMark, ...]


@dataclass(frozen=True)
class ReconcileFindings:
    """What a boot-time reconcile settled, as ids.

    Recording ids, except ``partials_removed`` (``<lesson_id>/<file name>``) and these lesson ids: ``restarted`` (open lessons
    closed as ``restart``), ``unreadable`` (``lesson.json`` files left alone, ``"?"`` for one that names no id) and
    ``failed`` (lessons that could not be closed, so they stay open for the next boot).
    """

    adopted: tuple[str, ...] = ()
    partials_removed: tuple[str, ...] = ()
    unlinks_completed: tuple[str, ...] = ()
    missing_unexplained: tuple[str, ...] = ()
    restarted: tuple[str, ...] = ()
    unreadable: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()

    def merged(self, other: ReconcileFindings) -> ReconcileFindings:
        """Both passes' findings, each id once, in the order first seen."""
        return ReconcileFindings(
            **{
                field.name: tuple(dict.fromkeys((*getattr(self, field.name), *getattr(other, field.name))))
                for field in dataclasses.fields(self)
            }
        )

    def as_dict(self) -> dict[str, list[str]]:
        return {field.name: list(getattr(self, field.name)) for field in dataclasses.fields(self)}


@dataclass(frozen=True)
class HistoryCheck:
    """The read half of a lesson's start-of-session check (section 12, items 1 to 3 and 5) for one agent and phrase.

    The check repairs, adopts, rewrites and removes nothing of its own. It reads the store's listing, which finishes what the
    Captain already decided (a pending unlink, a declined capture); that is not a finding.

    ``ok`` is true when ``findings`` (plain sentences for the Captain) is empty. ``previous`` is the last lesson on the
    phrase of the current timeline, or ``None``: ``lesson_id``, ``started_at``, ``date`` (local), ``callsign``,
    ``rounds_completed`` and ``retention_against``, the ``{"lesson_id", "round", "beat"}`` of the last model her retention
    check is measured against (the last phrase when no model was heard; ``None`` when it has neither). ``lessons_on_phrase``
    counts this crew's lessons on it. ``earlier_crews`` is the same for the lessons of other or no timeline (``lessons``,
    ``last_at``, ``last_date``, ``callsign``). ``retention_unavailable`` is the reason when a newer record that could not be
    read means the previous lesson is not known. ``reconcile`` is what the boot-time reconcile settled since boot.

    ``retention_model`` is what the retention check is measured against, kept in the open lesson's memory only (A90): the notes
    of the block that ``previous["retention_against"]`` names, as ``{"against": {"lesson_id", "round", "beat", "listen_id"},
    "heard": [...]}`` with ``heard`` a copy of the stored list. It is ``None`` exactly when ``previous`` is ``None`` or has
    nothing to check against, and ``as_dict()`` leaves it out: ``start`` copies that whole into the lesson record's
    ``start_check``, which never holds what she heard.
    """

    ok: bool
    findings: tuple[str, ...]
    previous: dict[str, Any] | None
    lessons_on_phrase: int
    earlier_crews: dict[str, Any]
    retention_unavailable: str | None
    reconcile: dict[str, list[str]]
    retention_model: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        record = dataclasses.asdict(self)
        del record["retention_model"]  # memory only: what this returns is the record's start_check, and lesson.json holds that
        return {**record, "findings": list(self.findings)}


@dataclass(frozen=True)
class _Unreadable:
    """A ``lesson.json`` that is not a record we can use, with what it says about whose lesson and which phrase it is."""

    lesson_id: str | None
    agent_id: str | None
    phrase_key: str | None


@dataclass(frozen=True)
class _Loaded:
    records: tuple[dict[str, Any], ...]
    unreadable: tuple[_Unreadable, ...]


@dataclass(frozen=True)
class _Open:
    """The open lesson as the service holds it: its machine and its record exactly as last written, when it started and when its
    last beat came (the start counts as the first; epoch seconds of the injected clock), and ``muted_seen``, which only says
    whether the mute now in force has been written into the record's ``pauses`` (a mute is read afresh whenever it is needed,
    D20). ``ticket`` is the beat she has begun and not yet completed (at most one; memory only), and only a beat moves ``active``,
    so while it is out ``active`` is when it began. ``closing`` is the close a play in progress held back, the machine's event
    (``captain_end`` or ``expired``) that completing the play applies (A88); a listen in progress holds nothing back.
    ``retention_model`` is what the retention check is measured against (``HistoryCheck.retention_model``): set at the start, and
    only when the lesson begins in its retention check, then never replaced, cleared or written (A90: memory only, so it is not
    rebuilt after a restart, which closes the lesson, A64 rule 4). Never changed in place: a change builds the next ``_Open``, so
    what a write is serialising is never altered under it."""

    lesson_id: str
    machine: LessonMachine
    record: dict[str, Any]
    started: float
    active: float
    muted_seen: bool = False
    ticket: BeatTicket | None = None
    closing: str | None = None
    retention_model: Mapping[str, Any] | None = None


@dataclass
class _Settled:
    """What a completion's store work did with its beat's reservation (``_keep_or_discard``), held by the completion that asked for
    it so that it can still say what happened when the step ended without a move. ``record`` is the lesson record the work found
    (before the move), ``stale`` that the ticket was not the live slot, ``muted`` the one reading of the mute the call made,
    ``ref`` the recording ref a taken beat stores, ``measured`` the measured block of a taken beat that measures something (A114:
    ``None`` for one that measures nothing, for a measurement that failed and for a beat that did not stand, the double fault),
    ``committed`` that the sidecar was written (the file is kept), ``discard_failed`` the scrubbed text of a discard that raised
    (D7's double fault) and ``done`` that the reservation was committed or its discard was asked for: the one of the two it gets."""

    record: dict[str, Any] | None = None
    stale: bool = False
    muted: bool = False
    ref: dict[str, Any] | None = None
    measured: dict[str, Any] | None = None
    committed: bool = False
    discard_failed: str | None = None
    done: bool = False


@dataclass(frozen=True)
class _Move:
    """One change to the open lesson, built and not yet written: ``after`` is the lesson to hold once ``record`` is written
    (``None`` when the lesson ended), ``record`` what to write (``None`` for a change of memory only), ``paused`` the mute as it
    was read for the move and ``announce`` whether ``lesson_changed`` follows the write."""

    after: _Open | None
    record: dict[str, Any] | None
    paused: str | None
    announce: bool = True


# Builds the move one call makes of the open lesson (``None``) at ``now`` (epoch seconds) with the mute as read; a refusal, no
# move at all (``None``) or a move.
_Build = Callable[[_Open | None, float, bool], _Move | LessonRefusal | None]
# A completion's store work (A103): run under the lock after the expiry and before the build, with the open lesson and the mute as
# read; what it answers is handed to the build as ``settled``.
_Prepare = Callable[[_Open | None, bool], Awaitable[Any]]
# What a completion hands ``_settle_beat`` (A113): a call with no arguments that answers the build and the store work of its beat.
# It is called inside the completion's clean-up, so that whatever it derives from the tool's report is covered by it.
_Plan = Callable[[], tuple[Callable[..., _Move | None], _Prepare]]
_Step = Callable[..., Awaitable[_Move | LessonRefusal | None]]  # ``_LessonBeats._step``, handed to the module's functions
_NOT_SAVED = LessonRefusal("lesson_not_saved", "The lesson record could not be written, so nothing was changed. Try again.")
# What a completion tells her when the record of her beat could not be written (A104); the sentence of what comes next follows.
_NOT_STORED = "The lesson record could not be written, so this beat was not stored."
# What her tools are refused with while a lesson is open (D12, section 4); a mute is refused with ``PAUSE_SENTENCE``.
_ELSEWHERE = LessonRefusal("lesson_elsewhere", "A lesson is running in another conversation.")
_MUTED = LessonRefusal(PAUSED, PAUSE_SENTENCE)
_BUSY = LessonRefusal("busy", "The lesson is busy with another beat. Wait until it has finished, then try again.")
# The Captain's controls while she listens or plays (A88): the HXI shows any refusal generically.
_BEAT_IN_PROGRESS = LessonRefusal(
    "beat_in_progress", "A beat is in progress: she is listening or playing. Wait for it to finish, then try again."
)
_NOT_RESERVED = LessonRefusal(
    "lesson_not_saved", "The recording for this beat could not be set aside, so nothing was listened to or played. Try again."
)


def normalise_timeline(raw: object) -> str | None:
    """The vessel's instance id as a lesson stores it: ``None`` for a missing, empty or ``"unknown"`` id (D21-1)."""
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    return None if not text or text.lower() == UNKNOWN_TIMELINE else text


def lesson_slug(lesson_id: str) -> str:
    """The Ship's Records slug of a lesson, ``music-lesson-<UTC stamp>-<8 hex>``: built from the lesson's own id, so every
    rewrite of its record lands on one entry. ``ValueError`` for a string that is not a lesson id."""
    if not (isinstance(lesson_id, str) and LESSON_ID_RE.fullmatch(lesson_id)):
        raise ValueError(f"not a lesson id: {lesson_id!r}")
    return f"{MEDIUM}-{lesson_id}"


def lesson_changed_payload(record: Mapping[str, Any], *, paused: str | None = None) -> dict[str, Any]:
    """The ``lesson_changed`` payload (contract Section 0) of a lesson record: ids, labels and states, never a path."""
    return {
        "lesson_id": record["lesson_id"],
        "agent_id": record["agent_id"],
        "thread_id": record.get("thread_id"),
        "timeline_id": record.get("timeline_id"),
        "phrase_key": record["phrase_key"],
        "status": record["status"],
        "state": record.get("state"),
        "round": _round_of(record),
        "paused": paused,
        "records_audio": True,
        "ended_by": record.get("ended_by"),
    }


def apply_removals(record: dict[str, Any], metas: Mapping[str, RecordingMeta], *, tz: tzinfo | None = None) -> RemovalMarks:
    """Mark, in place, each recording ref of ``record`` whose sidecar in ``metas`` carries the Captain's tombstone.

    A ref keeps its figures (kind, seconds, sha256) and the lesson keeps its measured blocks; the ref gains the removal's
    ``status`` (``removed`` whatever a file lock is doing: the Captain's decision is made), ``removed_by_captain_at`` and
    ``removed_note``. The result names the take records of the beats that hold such a ref, so the caller can have them
    marked too. It is idempotent, and L4b2's live lesson can use it to bring its own state level with the sidecars.
    """
    changed = False
    takes: list[TakeMark] = []
    for ref, owner in _refs(record):
        meta = metas.get(ref["recording_id"])
        if meta is None or meta.removed_by_captain_at is None:
            continue
        marked = recording_ref(dataclasses.replace(meta, pending_unlink=False), tz=tz)
        fields = {key: marked[key] for key in ("status", "removed_by_captain_at", "removed_note")}
        if any(ref.get(key) != value for key, value in fields.items()):
            ref.update(fields)
            changed = True
        path = None if owner is None else owner.get("record")
        if isinstance(path, str):
            takes.append(TakeMark(path, meta.recording_id, fields["removed_by_captain_at"], fields["removed_note"]))
    return RemovalMarks(changed, tuple(takes))


def _refs(node: Any, owner: Mapping[str, Any] | None = None) -> Iterator[tuple[dict[str, Any], Mapping[str, Any] | None]]:
    """Each recording ref in a lesson record, with the mapping that holds it (a dict naming a ``recording_id`` and a ``status``)."""
    if isinstance(node, dict):
        if isinstance(node.get("recording_id"), str) and "status" in node:
            yield node, owner
            return
        for value in node.values():
            yield from _refs(value, node)
    elif isinstance(node, list):
        for item in node:
            yield from _refs(item, owner)


def _round_of(record: Mapping[str, Any]) -> int:
    stated = record.get("round")
    if isinstance(stated, int) and not isinstance(stated, bool):
        return stated
    numbers = [item.get("round") for item in record.get("rounds") or () if isinstance(item, Mapping)]
    numbers = [number for number in numbers if isinstance(number, int) and not isinstance(number, bool)]
    if numbers:
        return max(numbers)
    return 0 if record.get("state") == "retention_check" else 1


def _closed_as_restart(record: Mapping[str, Any]) -> dict[str, Any]:
    """The record of a lesson a restart cut short: closed as ``restart``, its open round closed as ``lesson_end``.

    Nothing else is touched and nothing is reconstructed: a figure the lesson never measured stays unmeasured, and no time is
    made up, so ``ended_at`` of the lesson and of its open round stays null (``ended_by`` says why).
    """
    closed = copy.deepcopy(dict(record))
    closed.update(status="closed", state="closed", ended_by="restart")
    for item in closed.get("rounds") or ():
        if isinstance(item, dict) and not item.get("closed_by"):
            item["closed_by"] = "lesson_end"
            if item.get("completed") is not True:
                item["completed"] = False
    return closed


def _field_of(result: object, key: str) -> Any:
    """``result[key]`` when ``result`` is a mapping, else ``None``: a malformed report is no report (as ``listen_event`` reads it)."""
    return result.get(key) if isinstance(result, Mapping) else None


async def _refresh_verdicts(record: dict[str, Any], takes: TakeRecordMarker, *, restart: bool) -> None:
    """Refresh, in place, each round's verdict that is still ``pending`` and whose retry take has a record, from what that take
    record shows now (A62, A121, D13). The take record is asked once for each such round: ``bound`` or ``none`` is written as it
    answers (the verdict keeps its ``take_id``). Any other answer, ``pending`` or ``None``, keeps the last status: while the lesson
    is live a verdict not bound yet may still be, so it is never turned into ``none`` here. A reader that raises, while the lesson
    is live, also keeps the last status (a WARNING); with ``restart`` it is not caught: the close fails and the lesson stays open
    for the next start's reconcile, as before. With ``restart`` (the close of a lesson a restart cut short) a verdict still pending
    is lost, the pending takes living in memory only, and shows ``none`` with the reason. A round with no retry record yet is left
    as it is."""
    for item in record.get("rounds") or ():
        verdict = item.get("verdict") if isinstance(item, dict) else None
        retry = item.get("retry") if isinstance(item, dict) else None
        path = retry.get("record") if isinstance(retry, dict) else None
        if not (isinstance(verdict, dict) and verdict.get("status") == "pending" and isinstance(path, str)):
            continue
        try:
            status = await takes.verdict_status(path)
        except Exception:  # tier 2: a verdict that cannot be read keeps its last status, but a restart close must not misreport it
            if restart:
                raise
            logger.warning(
                "AD-1378 S2: the verdict of round %s of lesson %s could not be read from its take record, so it keeps its last "
                "status",
                item.get("round"),
                record.get("lesson_id"),
                exc_info=True,
            )
            status = None
        if status in ("bound", "none"):
            item["verdict"] = {**verdict, "status": status}
        elif restart:
            item["verdict"] = {
                "take_id": verdict.get("take_id"),
                "status": "none",
                "reason": "not bound before the restart (S0 follow-up 7)",
            }


def _read_record(data: Mapping[str, Any]) -> dict[str, Any] | RecordProblem:
    """``lesson.json`` as a v1 lesson record (the checks ``parse_lesson`` makes of a record's JSON block), or why it is not one.

    The id must be a lesson id and ``started_at`` a time, so a list can order it and a write can name its directory.
    """
    checked = parse_lesson(f"```json\n{json.dumps(data)}\n```")
    if isinstance(checked, RecordProblem):
        return checked
    if not LESSON_ID_RE.fullmatch(checked["lesson_id"]):
        return RecordProblem("bad_lesson_id", "The record's lesson_id is not a lesson id.")
    try:
        _when(checked["started_at"])
    except ValueError:
        return RecordProblem("bad_started_at", "The record's started_at is not a time.")
    return checked


def _when(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _id_time(lesson_id: str | None) -> datetime:
    """The UTC stamp a lesson id carries, or the earliest time for an id that is missing or not one."""
    if lesson_id and LESSON_ID_RE.fullmatch(lesson_id):
        stamp = lesson_id[len("lesson-") : len("lesson-") + len("YYYYMMDDTHHMMSSZ")]
        return datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return datetime.min.replace(tzinfo=timezone.utc)


def _iso_z(epoch_s: float) -> str:
    return datetime.fromtimestamp(epoch_s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _local_date(text: str, tz: tzinfo | None) -> str:
    return _when(text).astimezone(tz).date().isoformat()


def _order(record: Mapping[str, Any]) -> tuple[datetime, str]:
    return _when(record["started_at"]), record["lesson_id"]


def _crew(timeline_id: str | None, current: str | None) -> Crew:
    if not timeline_id:
        return "not_attributed"
    return "current" if timeline_id == current else "earlier"


def _rounds_completed(record: Mapping[str, Any]) -> int:
    return sum(1 for item in record.get("rounds") or () if isinstance(item, Mapping) and item.get("completed") is True)


def _retention_source(record: Mapping[str, Any]) -> tuple[dict[str, Any], Mapping[str, Any]] | None:
    """The beat a retention check measures against, and its block: the last model she heard, else the last phrase (D3); ``None``
    if there is none. Only a block that holds notes counts. The one finder of both what the start check names
    (``_retention_against``) and what the lesson holds in memory (``_retention_model``), so the two never disagree."""
    rounds = [item for item in record.get("rounds") or () if isinstance(item, Mapping)]
    for beat in ("model", "phrase"):
        for item in reversed(rounds):
            block = item.get(beat)
            if isinstance(block, Mapping) and block.get("heard"):
                return {"lesson_id": record["lesson_id"], "round": item.get("round"), "beat": beat}, block
    return None


def _retention_against(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """The beat a retention check measures against: the last model she heard, else the last phrase (D3); ``None`` if none."""
    found = _retention_source(record)
    return None if found is None else found[0]


def _retention_model(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """What a retention check measures against, for the lesson's memory only (A90): the block ``_retention_against`` names as
    ``{"against": {"lesson_id", "round", "beat", "listen_id"}, "heard": [...]}``, with ``heard`` a deep copy of the stored list;
    ``None`` when ``_retention_against`` is ``None``."""
    found = _retention_source(record)
    if found is None:
        return None
    against, block = found
    return {"against": {**against, "listen_id": block.get("listen_id")}, "heard": copy.deepcopy(block["heard"])}


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _removal_ids(recording_ids: Sequence[str]) -> list[str]:
    if isinstance(recording_ids, (str, bytes)) or not isinstance(recording_ids, Sequence):
        raise ValueError("recording_ids is a list of recording ids")
    if not recording_ids or not all(isinstance(rid, str) for rid in recording_ids):
        raise ValueError("recording_ids names at least one recording, each by its id")
    if len(recording_ids) > MAX_REMOVE:
        raise ValueError(f"at most {MAX_REMOVE} recordings can be removed at once")
    return list(dict.fromkeys(recording_ids))


def _newly_removed(
    outcomes: Mapping[str, RemoveOutcome], before: Mapping[str, RecordingMeta]
) -> list[RecordingMeta]:
    """The recordings this request removed: tombstoned now, not by an earlier request."""
    return [
        before[rid]
        for rid, outcome in outcomes.items()
        if outcome in ("removed", "pending_unlink") and rid in before and before[rid].removed_by_captain_at is None
    ]


async def _run_to_the_end(work: Coroutine[Any, Any, _T]) -> tuple[asyncio.Task[_T], bool]:
    """Run ``work`` in a task of its own to its end whatever cancels the caller meanwhile: the finished task, and whether the
    caller was cancelled meanwhile (A73). ``asyncio.wait`` neither cancels the task nor raises its outcome, so a
    ``CancelledError`` out of it means only that the caller was cancelled (``asyncio.shield`` cannot say which of the two it
    was); it is held back, and the caller decides what to do with it."""
    task = asyncio.create_task(work)
    cancelled = False
    while not task.done():
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            cancelled = True
    return task, cancelled


async def _finish_despite_cancel(work: Coroutine[Any, Any, None]) -> bool:
    """Run ``work`` to its end whatever else cancels the caller meanwhile; a failure is logged and never raised, so the caller
    can re-raise the cancellation it is handling. ``True`` when the caller was cancelled meanwhile (and it was absorbed) or
    the work itself was cancelled before it finished (logged). One consequence: if only the work's task is cancelled, the
    caller raises ``CancelledError`` although nobody called ``cancel()`` on it; since Python 3.11 that still ends the
    caller's task as cancelled, and a ``TaskGroup`` treats a cancelled child as non-fatal."""
    task, cancelled = await _run_to_the_end(work)
    if task.cancelled():
        logger.error(
            "AD-1378 S2: settling a removal request was cancelled before it finished; a repeat of the request marks what is missing"
        )
        return True
    if task.exception() is not None:
        logger.error(
            "AD-1378 S2: settling a removal request failed; a repeat of the request marks what is missing",
            exc_info=task.exception(),
        )
    return cancelled


def _lesson_row(record: Mapping[str, Any], current: str | None) -> dict[str, Any]:
    return {
        "lesson_id": record["lesson_id"],
        "agent_id": record["agent_id"],
        "phrase_key": record["phrase_key"],
        "phrase_label": record.get("phrase_label"),
        "started_at": record["started_at"],
        "ended_at": record.get("ended_at"),
        "status": record["status"],
        "timeline_id": record.get("timeline_id"),
        "crew": _crew(record.get("timeline_id"), current),
        "rounds_completed": _rounds_completed(record),
    }


def _series_of(
    hers: Sequence[Mapping[str, Any]], phrase_key: str, timeline_id: str | None, current: str | None, tz: tzinfo | None
) -> dict[str, Any]:
    series = progress_series(hers, phrase_key=phrase_key, timeline_id=timeline_id, tz=tz)
    return {
        "timeline_id": timeline_id,
        "crew": _crew(timeline_id, current),
        "phrase_key": phrase_key,
        "rows": series["rows"],
        "direction": series["direction"],
        "caveat": series["caveat"],
    }


def _previous_of(record: Mapping[str, Any], tz: tzinfo | None) -> dict[str, Any]:
    return {
        "lesson_id": record["lesson_id"],
        "started_at": record["started_at"],
        "date": _local_date(record["started_at"], tz),
        "callsign": record.get("callsign"),
        "rounds_completed": _rounds_completed(record),
        "retention_against": _retention_against(record),
    }


def _earlier_of(records: Sequence[Mapping[str, Any]], tz: tzinfo | None) -> dict[str, Any]:
    last = records[-1] if records else None
    return {
        "lessons": len(records),
        "last_at": None if last is None else last["started_at"],
        "last_date": None if last is None else _local_date(last["started_at"], tz),
        "callsign": None if last is None else last.get("callsign"),
    }


def _naming(ids: Sequence[str]) -> str:
    shown = ", ".join(ids[:_IDS_NAMED])
    return shown if len(ids) <= _IDS_NAMED else f"{shown} and {len(ids) - _IDS_NAMED} more"


def _unreadable_findings(unreadable: Sequence[_Unreadable]) -> list[str]:
    left_out = "so it is left out of the lists and of progress. It was not changed."
    return [
        f"The lesson record {item.lesson_id} could not be read, {left_out}"
        if item.lesson_id
        else f"A lesson record that names no lesson could not be read, {left_out}"
        for item in unreadable
    ]


def _boot_findings(found: ReconcileFindings) -> list[str]:
    findings: list[str] = []
    if found.adopted:
        findings.append(
            f"Since the ship started, {len(found.adopted)} recording(s) whose beat did not complete were kept "
            f"({_naming(found.adopted)}). The Captain can list and delete them."
        )
    if found.partials_removed:
        findings.append(f"Since the ship started, {len(found.partials_removed)} unfinished capture file(s) were removed.")
    return findings


def _retention_unavailable(unreadable: Sequence[_Unreadable], previous: Mapping[str, Any] | None) -> str | None:
    """Why retention cannot be measured when a record newer than the previous lesson could not be read, else ``None``."""
    ids = (item.lesson_id for item in unreadable if item.lesson_id and LESSON_ID_RE.fullmatch(item.lesson_id))
    newest = max(ids, default=None)
    if newest is None or (previous is not None and newest < previous["lesson_id"]):
        return None
    return "A newer lesson record on this phrase could not be read, so the previous lesson is not known."


def _guarded(emit: Callable[[EventType, dict[str, Any]], None]) -> Callable[[EventType, dict[str, Any]], None]:
    """An emitter that never raises: a state already written must not turn into an error because its event failed."""

    def send(event: EventType, data: dict[str, Any]) -> None:
        try:
            emit(event, data)
        except Exception:  # tier 2: log and continue; the state is already written
            logger.error("AD-1378 S2: the %s event could not be emitted", event.value, exc_info=True)

    return send


def phrase_key_of(label: str) -> str:
    """The key a phrase label stands for (A72): NFKD, every mark (Unicode category ``M``) dropped, casefolded, each run of
    non-alphanumerics one ``-``, none at either end. ``""`` for a label with no letter or digit in it."""
    plain = "".join(char for char in unicodedata.normalize("NFKD", label) if not unicodedata.category(char).startswith("M"))
    return "-".join(re.findall(r"[^\W_]+", plain.casefold()))


def _label_of(raw: object) -> str | None:
    """The phrase label a start accepts, trimmed: 1 to ``MAX_LABEL`` characters that stand for a key of 1 to ``MAX_KEY``
    characters; else ``None``."""
    label = raw.strip() if isinstance(raw, str) else ""
    return label if 0 < len(label) <= MAX_LABEL and 0 < len(phrase_key_of(label)) <= MAX_KEY else None


def _new_lesson_id(now: float) -> str:
    """``lesson-<UTC stamp of now>-<8 hex>``, which ``LESSON_ID_RE`` matches."""
    return f"lesson-{datetime.fromtimestamp(now, timezone.utc):%Y%m%dT%H%M%SZ}-{secrets.token_hex(4)}"


def _stasis_before(stasis_s: float, previous: Mapping[str, Any] | None, built_at: float) -> bool:
    """Section 12, item 4: this boot followed a stasis, and the previous lesson on the phrase started before the service did.
    ``lesson.json`` keeps whole seconds, so the two are compared at that resolution."""
    return stasis_s > 0 and previous is not None and _when(previous["started_at"]).timestamp() < math.floor(built_at)


def _retention_of(check: HistoryCheck, *, wanted: bool) -> dict[str, Any] | None:
    """The record's retention block at the start (D3, D15, D21-5), measuring nothing: ``None`` when the Captain turned the check
    off; ``pending`` when this crew has a previous lesson on the phrase with a model or phrase to measure against, with the
    ``events`` that a failed retention play is recorded in (A91: the check is no round, so no round holds them); else
    ``not_applicable`` with the reason."""
    if not wanted:
        return None
    previous = check.previous
    if check.retention_unavailable is not None:
        reason = check.retention_unavailable
    elif previous is None:
        reason = "first lesson of this crew"
    elif previous["retention_against"] is None:
        reason = "the previous lesson has no phrase or model she heard to check against"
    else:
        return {
            "status": "pending",
            "previous_lesson_id": previous["lesson_id"],
            "against": dict(previous["retention_against"]),
            "given": "phrase label only",
            "events": [],
        }
    return {"status": "not_applicable", "reason": reason}


def _round_opened(number: int, at: str) -> dict[str, Any]:
    return {"round": number, "started_at": at, "ended_at": None, "completed": None, "closed_by": None, "events": []}


def _new_record(
    *,
    lesson_id: str,
    now: float,
    agent_id: str,
    agent_type: str,
    callsign: str,
    thread_id: str,
    label: str,
    timeline_id: str | None,
    tts_signal: str,
    start_check: dict[str, Any],
    retention: dict[str, Any] | None,
    machine: LessonMachine,
) -> dict[str, Any]:
    """A lesson record at its start (section 5): open, with its first round open unless the retention check comes first. It
    carries the header ``render_lesson`` puts in the entry (``format`` and the rest), so that ``lesson.json``, the same JSON
    block, is a record ``parse_lesson`` reads: a list, a progress figure and a restart close all read it back."""
    started_at = _iso_z(now)
    return {
        "format": FORMAT,
        "v": VERSION,
        "label": LABEL,
        "skill": SKILL,
        "framing": agent_label(callsign),
        "lesson_id": lesson_id,
        "agent_id": agent_id,
        "agent_type": agent_type,
        "callsign": callsign,
        "thread_id": thread_id,
        "phrase_key": phrase_key_of(label),
        "phrase_label": label,
        "started_at": started_at,
        "ended_at": None,
        "status": "open",
        "ended_by": None,
        "state": machine.state,
        "timeline_id": timeline_id,
        "pauses": [],
        "tts_signal": tts_signal,
        "start_check": start_check,
        "retention": retention,
        "rounds": [_round_opened(machine.round, started_at)] if machine.round > 0 else [],
        "summary": {"rounds_completed": 0, "first_attempt": None, "best_retry": None},
    }


def _pause_entry(current: _Open, at: str, seen_by: str) -> dict[str, str]:
    """A pause seen for the first time, against the beat the lesson is waiting for and by the call that saw it (D20, A82)."""
    return {"seen_at": at, "beat": _AWAITED_BEAT[current.machine.state], "seen_by": seen_by}


def _after(
    current: _Open, transition: Transition, at: str, *, muted: bool, seen_at: str, seen_by: str = _SEEN_BY
) -> dict[str, Any]:
    """The record once the machine's ``transition`` (a control or an expiry) has been applied at ``at``; ``current`` is unchanged.

    A mute the call read and the record has not seen is one entry in ``pauses``, against the beat the lesson was waiting for
    before the transition and seen by ``seen_by`` (the call that read it); ``seen_at`` is when the call read it, which may follow
    ``at`` (an expiry ends at its deadline). The open round (the one with no ``closed_by``) is closed as the transition says (and is
    ``completed`` when the retry closes it, A112, or when it already was), a skipped retention check is marked, the next round is
    opened and, when the lesson ends, ``status``, ``ended_by`` and ``ended_at`` say so. A round is opened only for a round
    number above 0: round 0 is the retention check, no round (A124), and what a failed retention play leaves is for
    ``lesson_beats.with_failure`` to put in the retention block's own events (A91).
    """
    after = copy.deepcopy(dict(current.record))
    rounds = after["rounds"]
    if muted and not current.muted_seen:
        after["pauses"].append(_pause_entry(current, seen_at, seen_by))
    if transition.round_closed is not None:
        for item in rounds:
            if item.get("closed_by") is None:
                completed = transition.round_closed == "retry" or item.get("completed") is True
                item.update(ended_at=at, closed_by=transition.round_closed, completed=completed)
    if transition.retention == "skipped":
        after["retention"] = {**after["retention"], "status": "skipped"}
    after["state"] = transition.state
    if transition.state == "closed":
        after.update(status="closed", ended_by=transition.ended_by, ended_at=at)
    elif transition.round > 0 and not any(item["round"] == transition.round for item in rounds):
        rounds.append(_round_opened(transition.round, at))
    after["summary"] = {**after["summary"], "rounds_completed": _rounds_completed(after)}
    return after


def _snapshot_of(record: Mapping[str, Any], paused: str | None) -> dict[str, Any]:
    """The snapshot (section 10): the ``lesson_changed`` payload plus the label, the start and the last measurement (A122: the
    figures of the newest round that holds some, else the retention check's as round 0, derived from the record; ``None`` until a
    beat measures)."""
    return {
        **lesson_changed_payload(record, paused=paused),
        "phrase_label": record["phrase_label"],
        "started_at": record["started_at"],
        "last_measured": lesson_beats.last_measured(record),
    }


def _paused_of(muted: bool) -> str | None:
    return PAUSED if muted else None


def _in_progress(current: _Open) -> LessonRefusal:
    record = current.record
    return LessonRefusal(
        "lesson_in_progress",
        f"A lesson is already in progress ({record['callsign']}, '{record['phrase_label']}'). "
        "Only one lesson runs at a time; end it before starting another.",
    )


async def _in_thread(threads: Callable[[str, str], Awaitable[bool]], agent_id: str, thread_id: str) -> bool:
    """Whether the conversation is one the agent is in; a check that cannot be made counts as no (it fails closed)."""
    try:
        return bool(await threads(agent_id, thread_id))
    except Exception:  # tier 2: no lesson starts in a conversation that cannot be confirmed
        logger.warning(
            "AD-1378 S2: whether thread %s includes %s could not be checked, so no lesson starts there",
            thread_id,
            agent_id,
            exc_info=True,
        )
        return False


def _due(current: _Open, *, idle_s: float, max_s: float) -> float:
    """When the open lesson runs out (A60): ``idle_s`` after its last beat or ``max_s`` after its start, whichever comes first."""
    return min(current.active + idle_s, current.started + max_s)


def _overdue(current: _Open, now: float, config: LessonsConfig) -> bool:
    """Whether the open lesson has run out at ``now``, for a call that cannot close it (an unlocked look, or a synchronous one):
    it is not treated as open meanwhile (A92)."""
    return now >= _due(current, idle_s=config.idle_minutes * 60, max_s=config.max_minutes * 60)


def _hers(current: _Open | None, agent_id: str, thread_id: str) -> bool:
    """Whether ``current`` is the lesson open for ``agent_id`` in the conversation ``thread_id``."""
    return current is not None and current.record["agent_id"] == agent_id and current.record["thread_id"] == thread_id


def _expired(
    current: _Open | None, now: float, muted: bool, *, idle_s: float, max_s: float, seen_by: str = _SEEN_BY
) -> _Move | None:
    """The move that ends a lesson which has run out (D2, A60): ``idle_s`` after its last activity or ``max_s`` after its start,
    whichever came first. It ends at that real moment, not at the time of this check; a mute this call read and the record has
    not seen is one entry in the closing record's ``pauses``, seen at the time of this check by ``seen_by``.

    A beat in progress changes that (A88). A listen is left to end on its own: the lesson closes at once, and the file is for
    ``complete_listen`` or the restart's reconcile. A play that began less than ``idle_s`` ago finishes first: the close is held
    back (``closing``, a change of memory only, made once) until ``complete_play`` applies it. A beat of either kind begun more
    than ``idle_s`` ago was abandoned (its tool died or its caller left): it is ignored, and an ERROR names it. If the Captain's
    End was held back meanwhile it is not lost: the lesson closes as his End, ended at the time of this check."""
    if current is None:
        return None
    due = _due(current, idle_s=idle_s, max_s=max_s)
    if now < due:
        return None
    ticket = current.ticket
    abandoned = ticket is not None and now - current.active > idle_s
    if ticket is not None and ticket.kind == "play" and not abandoned:
        if current.closing is not None:
            return None
        return _Move(dataclasses.replace(current, closing="expired"), None, _paused_of(muted), announce=False)
    if ticket is not None and abandoned:
        logger.error(
            "AD-1378 S2: lesson %s ran out with the %s beat %s of round %d (recording %s) begun at %s and never completed; the "
            "lesson is closed without it, and a file the beat left is adopted as a kept recording at the next restart (D7)",
            current.lesson_id,
            ticket.kind,
            ticket.beat,
            ticket.round,
            ticket.reservation.recording_id,
            _iso_z(current.active),
        )
    at, event = _iso_z(due), "expired"
    if abandoned and current.closing == "captain_end":
        at, event = _iso_z(now), "captain_end"  # the Captain's End was accepted: it closes the lesson when the bound forces it
    outcome = copy.copy(current.machine).apply(Event(event, at=at))
    assert isinstance(outcome, Transition)  # an open lesson always accepts it
    return _Move(None, _after(current, outcome, at, muted=muted, seen_at=_iso_z(now), seen_by=seen_by), _paused_of(muted))


def _control(
    current: _Open | None, now: float, muted: bool, *, lesson_id: str, event: str, seen_by: str = _SEEN_BY
) -> _Move | LessonRefusal:
    """The move one of the Captain's controls makes, or why it is refused. All three are allowed while paused (D20); a mute that
    this call sees for the first time is written into the record with the change itself. A control is not activity: the idle
    minutes run from the lesson's last beat, and its start counts as the first (A60).

    While she listens or plays (A88) the next round and the skip are refused ``beat_in_progress``. The End of a lesson in the
    middle of a listen closes it at once, as it does with no beat. The End in the middle of a play is held back until the play
    completes: the lesson stays open, ``closing`` says why, and the answer is the lesson as it stands (a mute this call sees is
    still settled)."""
    if current is None or current.lesson_id != lesson_id:
        return LessonRefusal("lesson_not_found", "No open lesson has that id.")
    ticket = current.ticket
    if ticket is not None and event != "captain_end":
        return _BEAT_IN_PROGRESS
    if ticket is not None and ticket.kind == "play":
        return _observed(dataclasses.replace(current, closing=event), now, muted, seen_by=seen_by)
    at = _iso_z(now)
    machine = copy.copy(current.machine)
    outcome = machine.apply(Event(event, at=at))
    if isinstance(outcome, Refusal):
        return LessonRefusal("not_allowed_now", outcome.sentence)
    record = _after(current, outcome, at, muted=muted, seen_at=at, seen_by=seen_by)
    after = None
    if outcome.state != "closed":
        after = dataclasses.replace(current, machine=machine, record=record, muted_seen=muted)
    return _Move(after, record, _paused_of(muted))


def _observed(current: _Open | None, now: float, muted: bool, *, seen_by: str = _SEEN_BY) -> _Move | None:
    """What a status read does with the mute (D20): a mute seen for the first time is one entry in ``pauses``, seen by
    ``seen_by``, and an unmute seen makes the next mute a new one (a change of memory only). Nothing else changes while the mute
    is as it was last seen; the move says in ``paused`` how the mute read, so the answer comes from the same reading as the
    record."""
    if current is None:
        return None
    if muted == current.muted_seen:
        return _Move(current, None, _paused_of(muted))
    if not muted:
        return _Move(dataclasses.replace(current, muted_seen=False), None, None)
    record = copy.deepcopy(current.record)
    record["pauses"].append(_pause_entry(current, _iso_z(now), seen_by))
    return _Move(dataclasses.replace(current, record=record, muted_seen=True), record, PAUSED, announce=False)


def _refuse_when_open(current: _Open | None, now: float, muted: bool) -> LessonRefusal | None:
    """A start's first move: it changes nothing, and refuses when a lesson is open once the lazy expiry has run."""
    return _in_progress(current) if current is not None else None


def _opening(current: _Open | None, now: float, muted: bool, *, lesson: _Open) -> _Move | LessonRefusal:
    """The move that opens ``lesson``, refused if another lesson is open by the time the lock is taken (one lesson ship-wide).
    The mute of the agent it opens for was read under the same lock, immediately before this ran (``_step``'s ``unless_muted``)."""
    return _in_progress(current) if current is not None else _Move(lesson, lesson.record, None)


def _asked(current: _Open, muted: bool, *, thread_id: str, kind: str) -> LessonRefusal | Transition:
    """What a ``listen`` or a ``play`` from the agent whose lesson ``current`` is meets (D12), before anything is reserved: why it
    is refused, in this order (the conversation, the mute, a beat already begun, the turn) or the machine's transition for the
    beat it would be. The machine is asked on a copy: nothing changes."""
    if current.record["thread_id"] != thread_id:
        return _ELSEWHERE
    if muted:
        return _MUTED
    if current.ticket is not None:
        return _BUSY
    outcome = copy.copy(current.machine).apply(Event(kind))
    return LessonRefusal("out_of_turn", outcome.sentence) if isinstance(outcome, Refusal) else outcome


def _beat(
    current: _Open | None, now: float, muted: bool, *, agent_id: str, thread_id: str, kind: str, taken: Reservation | None
) -> _Move | LessonRefusal | None:
    """The move that begins a beat of ``kind`` for ``agent_id`` (A88): ``None`` when the open lesson is not hers (her tool runs
    unrecorded, as S0 and S1 do, and ``_step`` settles the mute that call read like any call that makes no move), why it is
    refused (``_asked``), or the lesson with the ticket in its slot and its idle clock at ``now``. The mute was read unmuted, so
    an unmute that is new is seen too. It changes memory only. ``taken`` is the reservation made for the beat before the lock
    was taken; with none, or one made in a lesson that is no longer the open one (it ended and another began meanwhile),
    nothing can begin, whatever the lesson has become since."""
    if current is None or current.record["agent_id"] != agent_id:
        return None
    asked = _asked(current, muted, thread_id=thread_id, kind=kind)
    if isinstance(asked, LessonRefusal):
        return asked
    if taken is None or taken.lesson_id != current.lesson_id:
        return _BUSY
    ticket = BeatTicket(current.lesson_id, asked.beat_round, asked.beat, kind, taken)
    return _Move(dataclasses.replace(current, ticket=ticket, active=now, muted_seen=False), None, None, announce=False)


def _hushed(current: _Open | None, now: float, muted: bool, *, agent_id: str, thread_id: str) -> _Move | None:
    """What ``observe_muted`` does: settle the mute of the lesson open for ``agent_id`` in this conversation (a pause seen by
    ``observe_muted`` if it is new). ``None`` when the lesson is not hers by the time the lock is taken: ``_step`` then settles
    the mute that call read, like any call that makes no move, and ``observe_muted`` answers ``None``."""
    return _observed(current, now, muted, seen_by=_OBSERVE_MUTED) if _hers(current, agent_id, thread_id) else None


def _released(
    current: _Open | None, now: float, muted: bool, *, ticket: BeatTicket, seen_by: str
) -> _Move | LessonRefusal | None:
    """The move that takes ``ticket`` back, when the call it was made for was cancelled before it received it or when the
    completion that held it could not write its move: no beat began or none was stored, so the slot is cleared, but only if it
    still holds this ticket (otherwise ``None``, and ``_step`` settles the mute of the lesson that is live, like any call that makes
    no move). A close the beat held back is no longer held back: it ends the lesson now. The mute it read is settled as the
    take-back's own, in the closing record or on its own, and ``seen_by`` names the call that saw it (A74(j), A82, A119):
    ``begin_beat`` for a ticket given back, the completion's own name for one whose move could not be written."""
    if current is None or current.ticket is not ticket:
        return None
    free = dataclasses.replace(current, ticket=None)
    if free.closing is None:
        settled = _observed(free, now, muted, seen_by=seen_by)
        assert settled is not None  # the lesson is open
        return dataclasses.replace(settled, announce=False)
    return _control(free, now, muted, lesson_id=free.lesson_id, event=free.closing, seen_by=seen_by)


def _cleared(current: _Open | None, now: float, muted: bool, *, ticket: BeatTicket) -> _Move | None:
    """The move that clears ``ticket``'s slot in memory only, for a take-back whose own move could not be written: a slot must
    not stay taken because a pause could not be saved. It clears the slot only while it still holds this ticket and no close was
    held back, and otherwise makes no move (a held-back close stays with its ticket: clearing the slot would lose it, and the
    abandoned-ticket bound then ends the lesson, as the Captain's End if he gave one). Nothing is written, so the record stays as
    last written and ``muted_seen`` is left alone: a mute this call read stays unacknowledged, and the next call that reads it
    records it, as a status read does. A mute that lifts before then is never recorded."""
    if current is None or current.ticket is not ticket or current.closing is not None:
        return None
    return _Move(dataclasses.replace(current, ticket=None), None, _paused_of(muted), announce=False)


def _listened(
    current: _Open | None,
    now: float,
    muted: bool,
    *,
    ticket: BeatTicket,
    settled: _Settled,
    outcome: ListenOutcome | None,
    phrases: Sequence[HeardPhrase],
    result: Mapping[str, Any] | None,
    floor: FloorGrant | None,
) -> _Move | None:
    """The move a finished listen makes of the lesson that holds its ``ticket`` (D6, D7, D20, A88, A102, A105, A107); ``settled`` is
    what the store work did (``_keep_or_discard``), under the same lock and the same reading of the mute. ``None`` when the ticket
    is stale: it changes nothing, and ``_step`` settles the mute of the lesson that is live.

    A beat is taken (the machine's ``listen_ok``: the block is stored, the state moves and ``lesson_changed`` follows) only when
    ``lesson_beats.listen_event`` says so and the discard did not fail; a failure, a mute and a double fault are an entry in the
    round's ``events`` with the state unchanged and nothing announced. The block of the model beat carries ``attempt_vs_model``,
    the figure the store work made (``settled.measured``: ``None`` when the round holds no attempt notes, A128). Whichever it is,
    the slot is cleared, the idle clock reads ``now`` and a mute first seen is one pause, by ``complete_listen`` (built through
    ``_after``, which settles it)."""
    if settled.stale or current is None:
        return None
    at = _iso_z(now)
    if settled.discard_failed is not None:
        event = Event("listen_failed", at=at, status="discard_failed", reason=settled.discard_failed)
    else:
        event = lesson_beats.listen_event(outcome, result, phrases, muted=muted, at=at)
    machine = copy.copy(current.machine)
    transition = machine.apply(event)
    assert isinstance(transition, Transition)  # the beat the ticket was handed out for is the one the state still awaits
    record = _after(current, transition, at, muted=muted, seen_at=at, seen_by=_COMPLETE_LISTEN)
    taken = event.kind == "listen_ok"
    if taken:
        assert result is not None and settled.ref is not None  # a beat is a heard listen, and its file was kept or refused
        block = lesson_beats.listen_block(
            result, phrases, floor, settled.ref, beat=transition.beat, attempt_vs_model=settled.measured
        )
        record = lesson_beats.with_listen(record, transition, block)
    else:
        record = lesson_beats.with_failure(record, transition)
    after = dataclasses.replace(current, machine=machine, record=record, ticket=None, active=now, muted_seen=muted)
    return _Move(after, record, _paused_of(muted), announce=taken)


def _played(
    current: _Open | None,
    now: float,
    muted: bool,
    *,
    ticket: BeatTicket,
    settled: _Settled,
    outcome: PlayOutcome | None,
    phrase: Phrase,
    take_id: str | None,
    record_path: str | None,
) -> _Move | LessonRefusal | None:
    """The move a finished play makes of the lesson that holds its ``ticket`` (D6, D7, D20, A88, A115, A118, A123 to A125);
    ``settled`` is what the store work did (``_keep_or_discard``), under the same lock and the same reading of the mute. ``None``
    when the ticket is stale: it changes nothing, and ``_step`` settles the mute of the lesson that is live.

    A beat is taken (the machine's ``play_ok``: the block is stored, the state moves and ``lesson_changed`` follows) only when
    ``lesson_beats.play_event`` says so and the discard did not fail; a failure, a mute and a double fault are an entry in the
    ``events`` of the round (of the retention block, for the retention check) with the state unchanged and nothing announced. The
    block names the take (``take_id`` and the path of its ``record``, ``None`` for a play with no take or whose path could not be
    made) and holds the figures and the recording ref the store work made (``settled``). A retry also sets the verdict of the round
    it has just closed, pending, and only when there is a path to read it from (A125). The retention check's play goes this way
    too (A124): its ``play_ok`` stores the block in the retention block (``status: "measured"``) and opens round 1, and a failure
    leaves the lesson in ``retention_check``, round 0, with no round made (``_after`` opens none for round 0). Whichever it is,
    the slot is cleared, the idle clock reads ``now`` and a mute first seen is one pause, by ``complete_play`` (built through
    ``_after``, which settles it). A close the Captain's End or an expiry held back while she played is applied by this very move
    (A118): the beat is stored first, then one ``_control`` ends the lesson, so there is one record, ``ended_at`` is the completion
    time, ``lesson_changed`` follows once and the mute is not seen twice (the beat's own move settled it)."""
    if settled.stale or current is None:
        return None
    at = _iso_z(now)
    if settled.discard_failed is not None:
        event = Event("play_failed", at=at, status="discard_failed", reason=settled.discard_failed)
    else:
        event = lesson_beats.play_event(outcome, muted=muted, at=at)
    machine = copy.copy(current.machine)
    transition = machine.apply(event)
    assert isinstance(transition, Transition)  # the beat the ticket was handed out for is the one the state still awaits
    record = _after(current, transition, at, muted=muted, seen_at=at, seen_by=_COMPLETE_PLAY)
    taken = event.kind == "play_ok"
    if taken:
        block = lesson_beats.play_block(
            beat=ticket.beat,
            take_id=take_id,
            record=record_path,
            notes=phrase.notes,
            measured=settled.measured,
            recording=settled.ref,
        )
        verdict = {"take_id": take_id, "status": "pending"} if isinstance(record_path, str) else None
        record = lesson_beats.with_play(record, transition, block, verdict=verdict)
    else:
        record = lesson_beats.with_failure(record, transition)
    after = dataclasses.replace(
        current, machine=machine, record=record, ticket=None, closing=None, active=now, muted_seen=muted
    )
    if current.closing is None:
        return _Move(after, record, _paused_of(muted), announce=taken)
    return _control(after, now, muted, lesson_id=current.lesson_id, event=current.closing, seen_by=_COMPLETE_PLAY)


def _answered(outcome: _Move | LessonRefusal | None, **extra: Any) -> dict[str, Any] | LessonRefusal:
    """What a call answers: its refusal, or the snapshot of the lesson as the call wrote it (as it stands, when the call changed
    nothing in the record, like an End held back), with the ``extra`` fields."""
    if isinstance(outcome, LessonRefusal):
        return outcome
    assert outcome is not None  # a call that answers a snapshot always makes a move
    record = outcome.record if outcome.record is not None else outcome.after.record
    return {**_snapshot_of(record, outcome.paused), **extra}


async def _complete_despite_cancel(work: Coroutine[Any, Any, _T]) -> _T:
    """Run ``work`` to its end in a task of its own whatever cancels the caller meanwhile, and answer what it answered.

    A cancellation of the caller is held back until the task is done and then raised, so it falls between two states and never
    inside one. A task that was itself cancelled is a cancellation too; its caller raises it although nobody cancelled the
    caller, which still ends it as cancelled. The cancellation takes precedence over a failure of the work, which is logged here.
    """
    task, cancelled = await _run_to_the_end(work)
    if task.cancelled():
        logger.error(
            "AD-1378 S2: writing a lesson change was cancelled before it finished; memory follows what lesson.json holds, and "
            "the Ship's Records entry or the event may be missing"
        )
        raise asyncio.CancelledError
    if cancelled:
        if task.exception() is not None:
            logger.error("AD-1378 S2: writing a lesson change failed after its caller was cancelled", exc_info=task.exception())
        raise asyncio.CancelledError
    return task.result()


async def _discard(recordings: RecordingStore, reservation: Reservation | None) -> str | None:
    """Discard a reservation that no ticket holds (D7). What was reserved and never written leaves nothing behind; a store that
    fails is logged and never raised, because the refusal or the cancellation that led here is what the caller has to see. It
    answers ``None`` when the store did what was asked, and else the failure's text with every path scrubbed (D7's double fault,
    which a completion writes into the round's events)."""
    if reservation is None:
        return None
    try:
        await recordings.discard_uncommitted(reservation)
    except Exception as error:  # tier 2: the beat is refused or taken back whatever the store says
        logger.error(
            "AD-1378 S2: the reservation %s of lesson %s could not be discarded; a file the worker wrote there is adopted as a "
            "kept recording at the next restart (D7)",
            reservation.recording_id,
            reservation.lesson_id,
            exc_info=True,
        )
        return recording_ref(None, error=f"{type(error).__name__}: {error}")["reason"]
    return None


async def _begin_unit(
    step: _Step,
    recordings: RecordingStore,
    *,
    lesson_id: str | None,
    kind: BeatKind,
    build: Callable[..., _Move | LessonRefusal | None],
    issued: list[BeatTicket],
) -> BeatTicket | LessonRefusal | None:
    """One ``begin_beat`` from its reservation to its slot (A88). ``lesson_id`` is the lesson the unlocked look found a beat worth
    reserving a recording for (``None``: nothing is reserved); ``build`` then decides everything again under the lock, and a
    reservation that no ticket holds is discarded here, whichever way the call ends. ``issued`` receives the ticket as soon as
    the slot holds it, so that a caller cancelled meanwhile can take it back. A recording that cannot be reserved refuses the
    beat: a tool that ran unrecorded inside a lesson would take no beat and say nothing."""
    reservation = None
    if lesson_id is not None:
        try:
            reservation = await recordings.reserve(lesson_id=lesson_id, kind=_RECORDING_KIND[kind])
        except Exception:  # tier 2: with no recording to write to, no beat begins
            logger.error(
                "AD-1378 S2: no recording could be reserved in lesson %s, so the beat was refused and nothing was written",
                lesson_id,
                exc_info=True,
            )
            return _NOT_RESERVED
    try:
        outcome = await step(partial(build, taken=reservation), seen_by=_BEGIN_BEAT)
    except BaseException:
        await _discard(recordings, reservation)
        raise
    after = outcome.after if isinstance(outcome, _Move) else None
    ticket = after.ticket if after is not None else None
    if ticket is not None and reservation is not None and ticket.reservation is reservation:
        issued.append(ticket)
        return ticket
    await _discard(recordings, reservation)
    return outcome if isinstance(outcome, LessonRefusal) else None


async def _release(step: _Step, ticket: BeatTicket, *, seen_by: str) -> None:
    """Give ``ticket``'s slot back (A108), whatever the record can be made to say: the two steps and nothing else. A slot's
    release never depends on a write, so ``_cleared`` follows ``_released`` when that answers a refusal (its pause, or the close it
    ends the lesson with, could not be written), raises, or has its owned write task cancelled: that cancellation is the
    ``CancelledError`` ``_complete_despite_cancel`` raises in a caller nobody cancelled, and it is a failure of the step like any
    other. A cancellation of the caller itself that lands in a step is absorbed the same way, so both steps still run; deciding
    whether to raise it is the caller's. A take-back that worked is the last step. A close the beat held back whose write failed
    is the exception: its ticket and ``closing`` stay (``_cleared`` makes no move), so the Captain's End is not lost, and the
    abandoned-ticket bound ends the lesson at its next check (as his End if he gave one). ``seen_by`` is the call that read the
    mute (A119, A109): a pause or an expiry the steps write names it, as the call's own name."""
    for build in (partial(_released, ticket=ticket, seen_by=seen_by), partial(_cleared, ticket=ticket)):
        try:
            outcome = await step(build, seen_by=seen_by)
        except (Exception, asyncio.CancelledError):  # tier 2: the abandoned-ticket bound is the backstop (A88)
            logger.error(
                "AD-1378 S2: the ticket of lesson %s could not be taken back, or its write was cancelled; the abandoned-ticket bound "
                "ends it",
                ticket.lesson_id,
                exc_info=True,
            )
            continue
        if not isinstance(outcome, LessonRefusal):
            break


async def _give_back(step: _Step, recordings: RecordingStore, ticket: BeatTicket) -> None:
    """Take back a ticket whose caller was cancelled before it received it, and discard its reservation: nobody will complete
    it. A failure is logged and never raised, because the caller is re-raising its cancellation.

    It runs under ``_run_to_the_end`` and nobody reads its result, so it raises nothing, and it absorbs these cancellations:
    that of an owned write task in a take-back step (``_release``), which makes ``step`` raise ``CancelledError`` in a task
    nobody cancelled; a real ``cancel()`` of this task landing in a take-back step (``_release``); and a real ``cancel()`` landing
    in the final discard, which the store finishes before it raises, so the reservation is discarded and the cancellation only
    logged. The release itself is ``_release``'s (A108): the slot is cleared in memory when its take-back cannot be written, and a
    pause it writes names ``begin_beat`` (A119): the call that was cancelled."""
    await _release(step, ticket, seen_by=_BEGIN_BEAT)
    try:
        await _discard(recordings, ticket.reservation)
    except asyncio.CancelledError:  # the store finishes the discard it was in before it raises: nothing is left of the reservation
        logger.error(
            "AD-1378 S2: the clean-up of lesson %s was cancelled while its reservation %s was being discarded; the store finishes "
            "the call it was in before it raises, so the discard is taken as done",
            ticket.lesson_id,
            ticket.reservation.recording_id,
        )


async def _begin_beat(
    step: _Step,
    recordings: RecordingStore,
    *,
    lesson_id: str | None,
    kind: BeatKind,
    build: Callable[..., _Move | LessonRefusal | None],
) -> BeatTicket | LessonRefusal | None:
    """Run ``_begin_unit`` to its end whatever cancels the caller meanwhile (A73's pattern), and answer what it answered. A caller
    cancelled before it received its ticket would never complete it, so the ticket is taken back, and its reservation
    discarded, before the cancellation is raised: no reservation leaks and no slot stays taken."""
    issued: list[BeatTicket] = []
    try:
        return await _complete_despite_cancel(
            _begin_unit(step, recordings, lesson_id=lesson_id, kind=kind, build=build, issued=issued)
        )
    except asyncio.CancelledError:
        if issued:
            await _run_to_the_end(_give_back(step, recordings, issued[0]))
        raise


def _unkept_reason(outcome: ListenOutcome | None, path: str) -> dict[str, str] | str | None:
    """Why the file a listen reported is not one to keep, in the form ``recording_ref`` takes a reason, or ``None`` when ``outcome``
    reports a file written at ``path`` (the reserved path, as text, as the worker was asked to write it): the worker's own failure
    (``{"error", "detail"}``), no report at all, or a file at another path (D7, A102)."""
    reported = getattr(getattr(outcome, "reply", None), "recording", None)
    if isinstance(reported, RecordingFailed):
        return {"error": reported.error, "detail": reported.detail}
    if reported is None:
        return "no recording reported"
    if not isinstance(reported, RecordingWritten) or reported.path != path:
        return "recording at another path"
    return None


def _unkept_play(recording: RecordingInfo | None, path: str) -> dict[str, str] | str | None:
    """Why the file a play reported is not one to keep, in the form ``recording_ref`` takes a reason, or ``None`` when
    ``recording`` reports a file written at ``path`` (the reserved path, as text, as the host was asked to write it): the host's
    own failure (``{"error", "detail"}``), no report at all, or a file at another path (D7, A114). The fixed reasons are
    ``_unkept_reason``'s, and the report is read by its attributes, for ``RecordingInfo`` is S0's and is named here in
    annotations only."""
    if recording is None:
        return "no recording reported"
    if getattr(recording, "error", None) is not None:
        return {"error": recording.error, "detail": getattr(recording, "detail", "")}
    if getattr(recording, "path", None) != path:
        return "recording at another path"
    return None


async def _commit_file(
    recordings: RecordingStore, record: Mapping[str, Any], ticket: BeatTicket, *, label: str, source: dict[str, Any]
) -> RecordingMeta | str:
    """Commit the file of a beat as its recording (D7, A98, A114): the store's sidecar, or why it could not be written (the beat
    then stands without its recording). ``label`` and ``source`` are what the sidecar says of whose sound it is and where it came
    from: they differ between a listen and a play."""
    try:
        return await recordings.commit(
            ticket.reservation,
            round=ticket.round,
            beat=ticket.beat,
            agent_id=record["agent_id"],
            callsign=record["callsign"],
            label=label,
            timeline_id=record["timeline_id"],
            source=source,
        )
    except Exception as error:  # tier 2: the commit failed; the file's discard is requested next (D7)
        logger.error(
            "AD-1378 S2: recording %s of lesson %s could not be committed, so its beat is stored without it and the file is discarded",
            ticket.reservation.recording_id,
            ticket.lesson_id,
            exc_info=True,
        )
        return str(error) or type(error).__name__


def _attempt_vs_model(
    record: Mapping[str, Any], *, ticket: BeatTicket, phrases: Sequence[HeardPhrase], result: Mapping[str, Any] | None
) -> dict[str, Any] | None:
    """The measured block of the round's attempt against the model she has just heard (A116, A128): the first of ``phrases``
    against the notes ``record``'s round holds for her attempt, as ``lesson_beats.measure`` makes it. ``None`` when the round holds
    no attempt notes to measure (a lesson built or written by an earlier slice, or an attempt block with no notes)."""
    item = next((item for item in record["rounds"] if item.get("round") == ticket.round), None)
    played = lesson_beats.played_notes(None if item is None else item.get("attempt"))
    if not played:
        return None
    against = {"lesson_id": ticket.lesson_id, "round": ticket.round, "beat": "model", "listen_id": _field_of(result, "listen_id")}
    return lesson_beats.measure(phrases[0], played, against)


def _play_measured(record: Mapping[str, Any], *, ticket: BeatTicket, notes: Sequence[Any]) -> dict[str, Any] | None:
    """The measured block of the play of ``ticket`` (A116): the ``notes`` she played against the heard phrase the round's
    standing block holds, which is its ``phrase`` for the attempt and its ``model`` for the retry, as ``lesson_beats.measure``
    makes it; ``against`` names that block (the lesson, the round, ``phrase`` or ``model``, and the ``listen_id`` the block
    holds). ``None``, with no log, when the round holds no such block or its block holds no ``heard`` (a lesson built or written
    by an earlier slice): that is no measurement, as it is for ``_attempt_vs_model``. A ``heard`` that is not a heard phrase
    raises, and ``_figures`` makes that an ERROR and ``None``."""
    item = next((item for item in record["rounds"] if item.get("round") == ticket.round), None)
    beat = "phrase" if ticket.beat == "attempt" else "model"
    block = None if item is None else item.get(beat)
    heard = block.get("heard") if isinstance(block, Mapping) else None
    if not heard:
        return None
    against = {"lesson_id": ticket.lesson_id, "round": ticket.round, "beat": beat, "listen_id": block.get("listen_id")}
    return lesson_beats.measure(lesson_beats.heard_phrase(heard), notes, against)


def _retention_measured(
    record: Mapping[str, Any], *, model: Mapping[str, Any] | None, notes: Sequence[Any]
) -> dict[str, Any] | None:
    """The measured block of the retention check's play (A90, A116): the ``notes`` she played from memory against the heard
    phrase of ``model``, what the lesson carried from its start (``_Open.retention_model``, not the ``record`` it is handed: the
    previous lesson's notes are not in this one), as ``lesson_beats.measure`` makes it; ``against`` is the model's own (the
    previous lesson, its round, ``model`` or ``phrase``, and the ``listen_id`` of that block). ``None``, with no log, when there is
    no model, which is no measurement. A ``heard`` that is not a heard phrase raises, and ``_figures`` makes that an ERROR and
    ``None``: the beat stands with ``measured`` null (A114)."""
    if model is None:
        return None
    return lesson_beats.measure(lesson_beats.heard_phrase(model["heard"]), notes, model["against"])


def _figures(
    measure: Callable[[dict[str, Any]], dict[str, Any] | None] | None, record: dict[str, Any], ticket: BeatTicket
) -> dict[str, Any] | None:
    """What ``measure`` makes of ``record`` for the beat of ``ticket`` (``None``: the beat measures nothing). A measurement that
    raises is an ERROR and gives ``None``: the beat stands without its figures (A114), as it does without its file."""
    if measure is None:
        return None
    try:
        return measure(record)
    except Exception:  # tier 2: the beat is stored all the same, without the figure it could not make
        logger.error(
            "AD-1378 S2: the %s of round %d of lesson %s could not be measured, so it is stored without its figures",
            ticket.beat,
            ticket.round,
            ticket.lesson_id,
            exc_info=True,
        )
        return None


async def _keep_or_discard(
    current: _Open | None,
    muted: bool,
    *,
    recordings: RecordingStore,
    ticket: BeatTicket,
    taken: bool,
    unkept: dict[str, str] | str | None,
    label: str,
    source: dict[str, Any],
    measure: Callable[[dict[str, Any]], dict[str, Any] | None] | None,
    tz: tzinfo | None,
    into: _Settled,
) -> _Settled:
    """The store work of a finished beat (D7, D20, A87, A102, A105, A114): its file is committed or discarded, once, and ``into``
    says which. ``_step`` runs it under the lock, after the expiry and with its one reading of the mute, so a mute that landed
    after the capture is caught before anything is kept. The completion's plan decides before the step what the beat is, inside the
    clean-up that covers the step (``_settle_beat``, A113): ``taken`` (the pure predicate of its kind, read at ``muted=False``, so
    the reading made here only has to say whether a mute came), ``unkept`` (why the file it reported is not one to keep, or
    ``None``), and ``label`` and ``source`` for the sidecar.

    The file is committed only when the beat is ``taken`` with no mute at the reading, the worker reported a file written at the
    reserved path (``unkept`` is ``None``) and the store's commit succeeds. Otherwise it is discarded: a beat taken whose file cannot
    be kept stands, with a ``not_kept`` ref and the reason; a failure, a mute and a stale ticket (the lesson ended, or the slot no
    longer holds it) keep nothing. A discard that raises (D7's double fault) is logged by ``_discard`` and left in
    ``into.discard_failed`` for the move to write. ``into.done`` is set as soon as the commit has returned or the discard is asked
    for, so a clean-up that follows a cancellation does not ask the store twice.

    A beat taken that stands is also measured, here under the lock (``measure`` is given the record the work found and answers the
    measured block, or ``None`` for a beat that measures nothing): ``into.measured``, which the move stores and the answer carries.
    A beat that does not stand (the double fault) has none."""
    into.muted = muted
    into.stale = current is None or current.ticket is not ticket
    measured = None
    if current is not None and not into.stale:
        into.record = current.record
        if not muted and taken:
            measured = _figures(measure, current.record, ticket)
            filed: RecordingMeta | Mapping[str, str] | str | None = unkept
            if filed is None:  # a file at the reserved path: the sidecar, or why it could not be written
                filed = await _commit_file(recordings, current.record, ticket, label=label, source=source)
            if isinstance(filed, RecordingMeta):
                into.committed = into.done = True
                into.ref = recording_ref(filed, tz=tz)
                into.measured = measured
                return into
            into.ref = recording_ref(None, error=filed, tz=tz)
            logger.warning(
                "AD-1378 S2: the %s of round %d of lesson %s is a beat, but its recording %s is not kept (%s); the beat stands "
                "and the file is discarded",
                ticket.kind,
                ticket.round,
                ticket.lesson_id,
                ticket.reservation.recording_id,
                into.ref["reason"],
            )
    into.done = True
    into.discard_failed = await _discard(recordings, ticket.reservation)
    if into.discard_failed is None:
        into.measured = measured
    return into


def _listen_plan(
    ticket: BeatTicket,
    settled: _Settled,
    *,
    recordings: RecordingStore,
    tz: tzinfo | None,
    outcome: ListenOutcome | None,
    phrases: Sequence[HeardPhrase],
    result: Mapping[str, Any] | None,
    floor: FloorGrant | None,
) -> tuple[Callable[..., _Move | None], _Prepare]:
    """The plan of a finished listen (A113): the move it makes of the lesson (``_listened``) and its store work
    (``_keep_or_discard``), with everything derived from the tool's report. ``taken`` is the listen's pure predicate read at
    ``muted=False``, ``unkept`` is why the file it reported is not one to keep, the sidecar's ``source`` is the input the tool read,
    and only the model beat measures (her attempt against the model she has just heard). ``_settle_beat`` calls it inside its
    clean-up, so a derivation that raises releases the slot, asks the store to discard the reservation once (a discard that raises
    is D7's double fault: the file stays for the next restart to adopt) and is then the caller's."""
    listened = partial(_listened, ticket=ticket, outcome=outcome, phrases=phrases, result=result, floor=floor)
    measuring = partial(_attempt_vs_model, ticket=ticket, phrases=phrases, result=result)
    keeping = partial(
        _keep_or_discard,
        recordings=recordings,
        ticket=ticket,
        taken=lesson_beats.listen_event(outcome, result, phrases, muted=False, at=None).kind == "listen_ok",
        unkept=_unkept_reason(outcome, str(ticket.reservation.path)),
        label=CAPTAIN_LABEL,
        source={"input_label": _field_of(result, "input")},
        measure=measuring if ticket.beat == "model" else None,  # only the model beat has her attempt to be measured against
        tz=tz,
        into=settled,
    )
    return listened, keeping


def _play_plan(
    ticket: BeatTicket,
    settled: _Settled,
    *,
    recordings: RecordingStore,
    practice_records: TakeRecordMarker,
    tz: tzinfo | None,
    live: _Open | None,
    take: Take | None,
    phrase: Phrase,
    outcome: PlayOutcome | None,
) -> tuple[Callable[..., _Move | LessonRefusal | None], _Prepare]:
    """The plan of a finished play (A113): the move it makes of the lesson (``_played``) and its store work
    (``_keep_or_discard``), with everything derived from the tool's report. ``taken`` is the play's pure predicate read at
    ``muted=False``, the same for every beat she plays (the retention check's, the attempt's and the retry's); ``unkept`` is why
    the file the host reported is not one to keep. The sidecar names the voice (``agent_label`` of the callsign of ``live``, the
    lesson as it stands before the step: the label only names it, and a stale ticket commits nothing) and its ``source`` is the
    instrument, its state and the take, each ``None`` for a play with no take (A125: the commit is not skipped). The attempt is
    measured against the phrase she heard and the retry against the model (``_play_measured``), and the retention check's play
    against the previous lesson's last model heard, else its last phrase, which the lesson carried from its start
    (``_retention_measured``): that is read from ``live`` when it is the ticket's lesson, else there is none. A lesson never
    changes what it carried, so this is what the step meets, and a stale ticket measures nothing. The path of the take's record
    is made here, guarded: it is not asked for when there is no take (A80), and one that cannot be made is a WARNING and ``None``
    (A127): the beat stands without it. ``_settle_beat`` calls this inside its clean-up, so a derivation that raises releases the
    slot, asks the store to discard the reservation once (a discard that raises is D7's double fault: the file stays for the next
    restart to adopt) and is then the caller's."""
    record_path = None
    if take is not None:
        try:
            record_path = practice_records.record_path(take)
        except Exception:  # tier 2: the beat stands without the path of its take's record
            logger.warning(
                "AD-1378 S2: the path of the record of take %s could not be made, so the %s of round %d of lesson %s is stored "
                "without it and its verdict is not followed; the beat stands",
                take.take_id,
                ticket.beat,
                ticket.round,
                ticket.lesson_id,
                exc_info=True,
            )
    playing = partial(
        _played,
        ticket=ticket,
        outcome=outcome,
        phrase=phrase,
        take_id=None if take is None else take.take_id,
        record_path=record_path,
    )
    source: dict[str, Any] = {"instrument": None, "state_sha256": None, "take_id": None}
    if take is not None:
        source = {"instrument": take.host.instrument, "state_sha256": take.host.state_sha256, "take_id": take.take_id}
    if ticket.beat == "retention":
        model = live.retention_model if live is not None and live.lesson_id == ticket.lesson_id else None
        measuring = partial(_retention_measured, model=model, notes=phrase.notes)
    else:
        measuring = partial(_play_measured, ticket=ticket, notes=phrase.notes)
    keeping = partial(
        _keep_or_discard,
        recordings=recordings,
        ticket=ticket,
        taken=lesson_beats.play_event(outcome, muted=False, at=None).kind == "play_ok",
        unkept=_unkept_play(getattr(outcome, "recording", None), str(ticket.reservation.path)),
        label=agent_label(live.record["callsign"]) if live is not None else "",
        source=source,
        measure=measuring,
        tz=tz,
        into=settled,
    )
    return playing, keeping


async def _unstored(
    step: _Step, recordings: RecordingStore, ticket: BeatTicket, settled: _Settled, *, holding: bool, seen_by: str
) -> None:
    """The clean-up of a completion that did not run whole (A104, A108, A119): when its move was not written the ticket cannot
    stay in the slot (``holding``), so it is released through ``_release`` and an ERROR names the recording; the mute that release
    reads is the completion's to name, ``seen_by`` being its own name. When the store work never got to the reservation it is
    discarded, once (a discard that raises is D7's double fault: ``_discard`` logs it and the file stays for the next restart
    to adopt). A recording that was committed stays: nothing but the Captain removes a file (D7)."""
    if holding:
        logger.error(
            "AD-1378 S2: the record of lesson %s could not be written after the %s of round %d, so the beat was not stored; "
            "recording %s %s",
            ticket.lesson_id,
            ticket.kind,
            ticket.round,
            ticket.reservation.recording_id,
            "was committed and stays; the Captain can delete it" if settled.committed else "was not kept",
        )
        await _release(step, ticket, seen_by=seen_by)
    if not settled.done:
        await _discard(recordings, ticket.reservation)


def _feedback_of(settled: _Settled, live: _Open | None, ticket: BeatTicket, *, stored: bool) -> LessonFeedback:
    """What a finished beat tells her tool (D12, D22-2, A99, A100, A102, A104, A120): ``recorded`` is true only when the file was
    committed, and the sentence is the machine's for the state the lesson is in now, or the pause sentence when the mute read
    at completion, with D21-5's sentence in front of it until the first beat is stored (decided on the record as the work found it,
    before its own move). A ticket that was stale answers the closed sentence and nothing recorded. A lesson that has ended, or
    that is no longer the ticket's (``live`` is read after the clean-up's awaits, so another lesson may have begun), answers the
    closed sentence, and a file that was committed stays ``recorded``; so does a lesson that still holds a close (``closing``: a
    held close whose write and release both failed keeps its ticket, and ``begin_beat`` is busy until the abandoned-ticket bound
    ends it). Whenever the move was not ``stored`` the sentence says so first, whatever follows it. ``measured`` is the figure
    the work made, if any (A110): the listen of the model and the plays of the attempt, the retry and the retention check make
    one."""
    if settled.stale:
        return LessonFeedback(NEXT_SENTENCES["closed"], recorded=False)
    if live is None or live.lesson_id != ticket.lesson_id or live.closing is not None:
        sentence = NEXT_SENTENCES["closed"]
    else:
        sentence = PAUSE_SENTENCE if settled.muted else live.machine.next_sentence
        if settled.record is not None:
            sentence = lesson_beats.lesson_next(settled.record, sentence)
    if not stored:
        sentence = f"{_NOT_STORED} {sentence}"
    return LessonFeedback(sentence, recorded=settled.committed, measured=settled.measured)


def _lesson_fields(settled: _Settled, ticket: BeatTicket, take: Take | None) -> TakeLessonFields | None:
    """What the take record keeps of the lesson its play was in (A78, A117), for ``close_take(lesson=)``: ``None`` when there is
    no take or the ticket was stale. Otherwise the round (``{"lesson_id", "round", "beat"}``: the retention check's is round 0 and
    ``retention``), the session (the lesson) and, only for a block that stood, the figures and the recording ref the store work
    made (``settled``): the double fault sets the ref before its discard fails and its move is a failure, so a block that did not
    stand has no figures and no recording, like a mute or a failure. They are the take record's whether or not the lesson's own
    write succeeded: the take record is S0's authority and the figures are true."""
    if take is None or settled.stale:
        return None
    stood = settled.ref is not None and settled.discard_failed is None
    return TakeLessonFields(
        round={"lesson_id": ticket.lesson_id, "round": ticket.round, "beat": ticket.beat},
        session=ticket.lesson_id,
        measured=settled.measured if stood else None,
        recording=settled.ref if stood else None,
    )


async def _is_written(recordings: RecordingStore, record: Mapping[str, Any]) -> bool:
    """Whether ``lesson.json`` now holds ``record``: asked after a cancellation, because the store finishes the write it was in
    before it raises, and so cannot say whether the write landed."""
    try:
        found = await recordings.read_lessons()
    except Exception:  # tier 2: with no answer, the change is taken as not written
        logger.error("AD-1378 S2: lesson.json of %s could not be read back after a cancellation", record["lesson_id"], exc_info=True)
        return False
    return any(isinstance(item, dict) and item == dict(record) for item in found)


async def _persist_lesson(
    recordings: RecordingStore, writer: RecordWriter, record: Mapping[str, Any], *, tz: tzinfo | None
) -> bool:
    """The one write path of a lesson record, for both sides: ``lesson.json`` first (the authority), then its Ship's Records
    entry (the readable publication); the caller announces after. ``False`` when ``lesson.json`` could not be written, in
    which case nothing was; a failed publication is logged and is not one."""
    lesson_id = record["lesson_id"]
    try:
        await recordings.write_lesson(lesson_id, dict(record))
    except Exception:
        logger.error(
            "AD-1378 S2: lesson.json of %s could not be written; it and its Ship's Records entry are unchanged",
            lesson_id,
            exc_info=True,
        )
        return False
    try:
        await writer.publish(
            record["callsign"], lesson_slug(lesson_id), render_lesson(record, tz=tz), medium=MEDIUM, skill_id=SKILL
        )
    except Exception:
        logger.warning(
            "AD-1378 S2: the Ship's Records entry of lesson %s could not be published; lesson.json is written and is the "
            "authority, and the entry stays as it was",
            lesson_id,
            exc_info=True,
        )
    return True


async def _with_removals(
    recordings: RecordingStore, record: dict[str, Any], *, tz: tzinfo | None
) -> tuple[dict[str, Any], RemovalMarks]:
    """``record`` as the next write should hold it, with the Captain's removals made since it was last written applied (A106, A64
    rule 3): a copy, so the record a move holds is not changed, and the take records still to mark. The metas are the sidecars of
    this lesson, by recording id. A store that cannot be listed is a WARNING and the record is written as it is: the sidecar's
    tombstone is the authority, and the next rewrite applies it."""
    refreshed = copy.deepcopy(record)
    try:
        metas = {meta.recording_id: meta for meta in await recordings.list_recordings(lesson_id=record["lesson_id"])}
    except Exception:  # tier 2: the write goes ahead unrefreshed
        logger.warning(
            "AD-1378 S2: the recordings of lesson %s could not be listed, so its record is written without the removals made since "
            "it was last written; the next write applies them",
            record["lesson_id"],
            exc_info=True,
        )
        return refreshed, RemovalMarks(False, ())
    return refreshed, apply_removals(refreshed, metas, tz=tz)


async def _mark_takes(practice_records: TakeRecordMarker, takes: Sequence[TakeMark]) -> None:
    """Mark the take records of what the Captain removed, each as removed with its figures kept. A failure is logged and never
    raised: the removal is done, and the take record still shows the recording as kept until a repeat of the request marks it."""
    for take in takes:
        try:
            await practice_records.mark_recording_removed(take.record_path, take.recording_id, at=take.at, note=take.note)
        except Exception:
            logger.error(
                "AD-1378 S2: the take record of recording %s could not be marked as removed; it still shows the recording as kept",
                take.recording_id,
                exc_info=True,
            )


async def _run_hook(
    lesson_id: str, name: str, hook: Callable[[dict[str, Any]], Awaitable[Any]], record: dict[str, Any]
) -> Any:
    """One skill hook, handed a deep copy of ``record`` of its own (so that it can change nothing the service holds), and what it
    answers. A hook that fails is one ERROR naming the lesson and the hook, and answers ``None``: the move stands and the hooks
    after it still run (A140 (d)). A cancellation is not a failure and passes through."""
    try:
        return await hook(copy.deepcopy(record))
    except Exception:  # tier 2: a hook is never worth undoing or failing a written move, or the hooks that follow it
        logger.error(
            "AD-1378 S2: the %s skill hook of lesson %s failed after its change was written; the change stands and the hook is "
            "not run again for it",
            name,
            lesson_id,
            exc_info=True,
        )
        return None


async def _after_commit_skills(
    skills: SkillHooks,
    before: Mapping[str, Any] | None,
    record: dict[str, Any],
    *,
    recordings: RecordingStore,
    writer: RecordWriter,
    tz: tzinfo | None,
) -> None:
    """The skill hooks of a move that ``_LessonBeats._commit`` has written and held (A140 (d) to (g)). ``before`` is the open
    lesson's record as it stood when the move began (``None`` with none open), and ``record`` is what the move wrote.

    In this order: ``opened`` when the move opened the lesson (none was open); ``round_completed`` once for each round that
    ``summary.rounds_completed`` gained over ``before``; and, when the move closed the lesson, ``closed``, whose answer, when it
    is not ``None``, is written into ``summary.qualification`` by one more write of the record through ``_persist_lesson``, with
    no event. That record is the one ``_commit`` has just refreshed, so the write refreshes nothing. A close that a retry's
    completion applies is one move, so its exercise comes before its qualification. Each hook runs on its own (``_run_hook``):
    one that fails does not keep the next from running; a rewrite that cannot be written is ``_persist_lesson``'s own ERROR. A
    cancellation is not a failure and passes through, here and in every hook (``_commit`` says what it leaves)."""
    lesson_id = record["lesson_id"]
    if before is None and record["status"] == "open":
        await _run_hook(lesson_id, "opened", skills.opened, record)
    for _ in range(record["summary"]["rounds_completed"] - (0 if before is None else before["summary"]["rounds_completed"])):
        await _run_hook(lesson_id, "round_completed", skills.round_completed, record)
    if record["status"] == "closed":
        qualification = await _run_hook(lesson_id, "closed", skills.closed, record)
        if qualification is not None:
            kept = copy.deepcopy(record)
            kept["summary"] = {**kept["summary"], "qualification": qualification}
            await _persist_lesson(recordings, writer, kept, tz=tz)


class _LessonHistory:
    """The lessons that are written: list, progress, removal, reconcile and the start check's read half.

    ``lock`` is the shared lock (the beats side holds it for every change of the open lesson and for the skill hooks that follow
    a written one): every read-modify-write of a ``lesson.json`` takes it, and this side holds it for nothing else. Those are the
    marking of removed recordings and the restart close; reconcile, the boot pass, reads the lessons without it and takes it
    again, and re-reads, for each lesson it closes, and asks ``live_lesson_id`` (the beats side's open lesson, if any) under it: a
    lesson the beats side holds open is never closed as a restart. A removal request has its own lock, ``_removal``, held from its
    listing of the store through its
    announcement and then through its marking (which takes the shared lock inside it, never the other way round): two
    overlapping requests cannot both announce one removal.
    """

    def __init__(
        self,
        *,
        recordings: RecordingStore,
        practice_records: TakeRecordMarker,
        writer: RecordWriter,
        timeline: Callable[[], str | None],
        emit: Callable[[EventType, dict[str, Any]], None],
        clock: Callable[[], float],
        tz: tzinfo | None,
        lock: asyncio.Lock,
        live_lesson_id: Callable[[], str | None],
    ) -> None:
        self._recordings = recordings
        self._practice_records = practice_records
        self._writer = writer
        self._timeline = timeline
        self._emit = _guarded(emit)
        self._clock = clock
        self._tz = tz
        self._lock = lock
        self._live_lesson_id = live_lesson_id
        self._removal = asyncio.Lock()
        self._since_boot = ReconcileFindings()

    def current_timeline(self) -> str | None:
        """The vessel's instance id as lessons store it (``None``: crew not attributed)."""
        try:
            return normalise_timeline(self._timeline())
        except Exception:  # tier 2: lessons are shown with no crew attributed rather than not at all
            logger.warning(
                "AD-1378 S2: the vessel's instance id could not be read, so no lesson is attributed to this crew", exc_info=True
            )
            return None

    async def list_lessons(self, *, agent_id: str | None, limit: int) -> dict[str, Any]:
        if type(limit) is not int or limit < 1:
            raise ValueError("limit is a positive whole number")
        loaded = await self._load()
        current = self.current_timeline()
        rows = sorted(
            (record for record in loaded.records if agent_id is None or record["agent_id"] == agent_id),
            key=_order,
            reverse=True,
        )
        unreadable = sorted(
            (item for item in loaded.unreadable if agent_id is None or item.agent_id in (None, agent_id)),
            key=lambda item: (_id_time(item.lesson_id), item.lesson_id or ""),
            reverse=True,
        )
        return {
            "lessons": [_lesson_row(record, current) for record in rows[: min(limit, MAX_LIST)]],
            "unreadable": [
                {"lesson_id": item.lesson_id, "problem": "This lesson record could not be read. It was not changed."}
                for item in unreadable[:MAX_LIST]
            ],
        }

    async def progress(self, *, agent_id: str, phrase_key: str, timeline: str) -> dict[str, Any]:
        if timeline not in TIMELINES:
            raise ValueError(f"timeline is one of {', '.join(TIMELINES)}")
        if not (isinstance(phrase_key, str) and phrase_key):
            raise ValueError("phrase_key is a non-empty string")
        hers = [record for record in (await self._load()).records if record["agent_id"] == agent_id]
        current = self.current_timeline()
        if timeline == "current":
            return _series_of(hers, phrase_key, current, current, self._tz)
        first_seen: dict[str | None, datetime] = {}
        for record in hers:
            if record["phrase_key"] == phrase_key:
                moment = _when(record["started_at"])
                first_seen[record.get("timeline_id")] = min(moment, first_seen.get(record.get("timeline_id"), moment))
        ordered = sorted(first_seen, key=lambda timeline_id: (first_seen[timeline_id], timeline_id or ""))
        return {"phrase_key": phrase_key, "series": [_series_of(hers, phrase_key, tid, current, self._tz) for tid in ordered]}

    async def remove_recordings(self, recording_ids: Sequence[str]) -> dict[str, RemoveOutcome]:
        ids = _removal_ids(recording_ids)
        async with self._removal:
            now = self._clock()
            before = {meta.recording_id: meta for meta in await self._recordings.list_recordings()}
            outcomes: dict[str, RemoveOutcome] = {}
            failure: Exception | None = None
            for rid in ids:
                try:
                    outcomes[rid] = await self._recordings.remove_by_captain(rid, at=now)
                except asyncio.CancelledError:
                    # The store finishes the call it was in before it raises, so this recording may be removed.
                    await _finish_despite_cancel(self._settle(outcomes, before, now, in_flight=rid))
                    raise
                except Exception as exc:  # what is already removed is announced and marked below, then this is raised
                    logger.error(
                        "AD-1378 S2: removing recording %s failed; the rest of the request is not attempted", rid, exc_info=True
                    )
                    failure = exc
                    break
            if await _finish_despite_cancel(self._settle(outcomes, before, now)):
                raise asyncio.CancelledError
            if failure is not None:
                raise failure
            return outcomes

    async def _settle(
        self,
        outcomes: dict[str, RemoveOutcome],
        before: Mapping[str, RecordingMeta],
        now: float,
        in_flight: str | None = None,
    ) -> None:
        """Announce what a removal request removed, then mark its records. ``in_flight`` is the recording whose removal was
        cut short by a cancellation: the store's listing says whether it was removed."""
        if in_flight is not None:
            meta = {item.recording_id: item for item in await self._recordings.list_recordings()}.get(in_flight)
            if meta is not None and meta.removed_by_captain_at is not None:
                outcomes[in_flight] = "removed"
        self._announce(_newly_removed(outcomes, before), now)
        settled = {rid: outcome for rid, outcome in outcomes.items() if outcome != "not_found"}
        if settled:
            await self._mark_records(settled)

    def _announce(self, newly: Sequence[RecordingMeta], now: float) -> None:
        """One ``lesson_recordings_removed`` event per ``MAX_EVENT_IDS`` recordings, in the order removed: the durable
        projection keeps 31 items of a list, so a longer one would lose ids."""
        for start in range(0, len(newly), MAX_EVENT_IDS):
            chunk = newly[start : start + MAX_EVENT_IDS]
            self._emit(
                EventType.LESSON_RECORDINGS_REMOVED,
                {
                    "recording_ids": [meta.recording_id for meta in chunk],
                    "removed_at": _iso_z(now),
                    "lesson_ids": list(dict.fromkeys(meta.lesson_id for meta in chunk)),
                },
            )

    async def reconcile(self) -> ReconcileFindings:
        report = await self._recordings.reconcile()
        loaded = await self._load()
        restarted: list[str] = []
        failed: list[str] = []
        for record in loaded.records:
            if record["status"] != "open":
                continue
            outcome = await self._close_as_restart(record["lesson_id"])
            if outcome == "closed":
                restarted.append(record["lesson_id"])
            elif outcome == "failed":
                failed.append(record["lesson_id"])
        found = ReconcileFindings(
            adopted=report.adopted,
            partials_removed=report.partials_removed,
            unlinks_completed=report.unlinks_completed,
            missing_unexplained=report.missing_unexplained,
            restarted=tuple(restarted),
            unreadable=tuple(item.lesson_id or "?" for item in loaded.unreadable),
            failed=tuple(failed),
        )
        self._since_boot = self._since_boot.merged(found)
        counts = [f"{len(ids)} {name}" for name, ids in found.as_dict().items() if ids]
        if counts:
            logger.warning("AD-1378 S2: reconcile settled %s", ", ".join(counts))
        else:
            logger.info("AD-1378 S2: reconcile found nothing to settle")
        return found

    async def check(self, *, agent_id: str, phrase_key: str) -> HistoryCheck:
        """The read half of the start-of-session check, which L4b2's ``start`` calls (it is not a facade method: the facade
        keeps to its 15). It repairs, adopts, rewrites and removes nothing of its own, and a finding blocks nothing. It reads
        the store's listing, and the listing finishes what the Captain already decided (a pending unlink, a declined capture):
        that is the store's, not a finding and not a change the check chose. The notes her retention check is measured against
        come from the record of the previous lesson it has already loaded (this crew's only)."""
        loaded = await self._load()
        current = self.current_timeline()
        mine = [r for r in loaded.records if r["agent_id"] == agent_id and r["phrase_key"] == phrase_key]
        this_crew = sorted((r for r in mine if _crew(r.get("timeline_id"), current) == "current"), key=_order)
        earlier = sorted((r for r in mine if _crew(r.get("timeline_id"), current) != "current"), key=_order)
        previous = this_crew[-1] if this_crew else None
        unclear = [u for u in loaded.unreadable if u.agent_id in (None, agent_id) and u.phrase_key in (None, phrase_key)]
        findings = [*_unreadable_findings(unclear), *await self._missing_recordings(mine), *_boot_findings(self._since_boot)]
        return HistoryCheck(
            ok=not findings,
            findings=tuple(findings),
            previous=None if previous is None else _previous_of(previous, self._tz),
            lessons_on_phrase=len(this_crew),
            earlier_crews=_earlier_of(earlier, self._tz),
            retention_unavailable=_retention_unavailable(unclear, previous),
            reconcile=self._since_boot.as_dict(),
            retention_model=None if previous is None else _retention_model(previous),
        )

    async def _load(self) -> _Loaded:
        records: list[dict[str, Any]] = []
        unreadable: list[_Unreadable] = []
        for item in await self._recordings.read_lessons():
            if isinstance(item, LessonProblem):
                unreadable.append(_Unreadable(item.lesson_id, None, None))  # the store has logged why
                continue
            record = _read_record(item)
            if isinstance(record, RecordProblem):
                logger.warning(
                    "AD-1378 S2: lesson record %s is not a readable v1 record (%s); it is left out of lists and progress "
                    "and is not changed",
                    item.get("lesson_id"),
                    record.reason,
                )
                unreadable.append(
                    _Unreadable(_text(item.get("lesson_id")), _text(item.get("agent_id")), _text(item.get("phrase_key")))
                )
            else:
                records.append(record)
        return _Loaded(tuple(records), tuple(unreadable))

    async def _missing_recordings(self, records: Sequence[Mapping[str, Any]]) -> list[str]:
        """A sentence for each recording that a record names and that is neither there nor removed by the Captain. It repairs
        nothing; the store's listing it reads finishes a pending unlink or declined capture the Captain already decided."""
        refs = {(record["lesson_id"], ref["recording_id"]) for record in records for ref, _ in _refs(record)}
        known = {meta.recording_id: meta for meta in await self._recordings.list_recordings()}
        if not refs:
            return []
        findings: list[str] = []
        for lesson_id, rid in sorted(refs):
            meta = known.get(rid)
            if meta is None:
                findings.append(
                    f"Lesson {lesson_id} names the recording {rid}, but its sidecar is missing. Nothing was repaired."
                )
            elif meta.removed_by_captain_at is None:
                try:
                    size = await self._recordings.audio_size(rid)
                except RecordingNotFound:
                    findings.append(
                        f"The recording {rid} of lesson {lesson_id} is missing: its audio file is gone and the Captain did not "
                        "remove it. Nothing was repaired."
                    )
                except RecordingRemoved:
                    pass  # removed since the listing: explained
                else:
                    if size != meta.bytes:
                        findings.append(
                            f"The recording {rid} of lesson {lesson_id} has {size} bytes where {meta.bytes} were recorded. "
                            "Nothing was repaired."
                        )
        return findings

    async def _mark_records(self, settled: Mapping[str, RemoveOutcome]) -> None:
        """Mark the records of what the Captain removed: each lesson's ``lesson.json`` first, then its Ship's Records entry,
        then the take records. A failure is logged and never raised: the removal is done, and a repeat of the request
        completes what is missing (the marks are idempotent, and a repeat publishes the entry again)."""
        after = {meta.recording_id: meta for meta in await self._recordings.list_recordings()}
        by_lesson: dict[str, dict[str, RecordingMeta]] = {}
        for rid in settled:
            if rid in after:
                by_lesson.setdefault(after[rid].lesson_id, {})[rid] = after[rid]
            else:
                logger.warning(
                    "AD-1378 S2: recording %s is removed but its sidecar cannot be listed; no record is marked for it", rid
                )
        async with self._lock:
            records = {record["lesson_id"]: record for record in (await self._load()).records}
            for lesson_id, metas in by_lesson.items():
                record = records.get(lesson_id)
                if record is None:
                    logger.warning(
                        "AD-1378 S2: lesson %s has no readable lesson record, so no record is marked there", lesson_id
                    )
                    continue
                marks = apply_removals(record, metas, tz=self._tz)
                if marks.changed or any(settled[rid] == "already_removed" for rid in metas):
                    await _refresh_verdicts(record, self._practice_records, restart=False)  # every rewrite refreshes them (A62)
                    await self._write_lesson(record)
                await _mark_takes(self._practice_records, marks.takes)

    async def _write_lesson(self, record: Mapping[str, Any]) -> bool:
        """The history side's use of the one write path: ``lesson.json`` first, then the entry; ``False`` when ``lesson.json``
        could not be written."""
        return await _persist_lesson(self._recordings, self._writer, record, tz=self._tz)

    async def _close_as_restart(self, lesson_id: str) -> Literal["closed", "skipped", "failed"]:
        """Close an open lesson as ``restart``, from a fresh read taken under the lock so a mark written since reconcile's own
        load is kept. ``skipped``: it is gone, no longer open or the live lesson, which the beats side holds open (asked under
        the lock, so a lesson it opens meanwhile is seen). ``failed``: it can no longer be read or written."""
        async with self._lock:
            if self._live_lesson_id() == lesson_id:
                return "skipped"
            loaded = await self._load()
            record = next((item for item in loaded.records if item["lesson_id"] == lesson_id), None)
            if record is None:
                if any(item.lesson_id == lesson_id for item in loaded.unreadable):
                    logger.error(
                        "AD-1378 S2: lesson %s was open when the last run stopped and can no longer be read; it is left as it is",
                        lesson_id,
                    )
                    return "failed"
                return "skipped"
            if record["status"] != "open":
                return "skipped"
            closed = _closed_as_restart(record)
            await _refresh_verdicts(closed, self._practice_records, restart=True)
            written = await self._write_lesson(closed)
        if not written:
            logger.error(
                "AD-1378 S2: lesson %s was open when the last run stopped and could not be closed; it stays open and the next "
                "start's reconcile tries again",
                lesson_id,
            )
            return "failed"
        logger.info("AD-1378 S2: lesson %s was open when the last run stopped; it is closed as 'restart'", lesson_id)
        self._emit(EventType.LESSON_CHANGED, lesson_changed_payload(closed))
        return "closed"


class _LessonBeats:
    """The one open lesson (contract D1, D2, D20; L4b2a to L4b2b4): it starts it, ends it, moves it to its next round, skips its
    retention check, lets it run out and answers its snapshot, and it binds her tool calls to it (``begin_beat``,
    ``observe_muted``, ``offer_note``) and completes her beats (``complete_listen``, ``complete_play``).

    ``live`` is the open lesson in memory (``None`` when none is open): the other classes read it, and only this one sets it.
    Every change goes through ``_step``, which holds the shared ``lock`` for the write (and, for a completion, for its store work
    first: the commit or the discard of its file, the measuring of its beat, the refresh reads and the take marks, A87), for the
    skill hooks of a written move (``skills``) and for nothing else: what it decides is decided on the lesson as it is when the
    lock is taken, and the write, the memory, the event and the hooks are one unit that runs to its end whatever cancels the
    caller (``_complete_despite_cancel``; ``_commit`` says what a cancellation of the unit's own task leaves), so disk and memory
    never part company. Nothing here is kept from the mute: it is read when it is needed (D20), and ``_Open.muted_seen`` only
    decides what the record's ``pauses`` still lack. The lock is never held while the history is read, the thread is checked or a
    recording is reserved.
    """

    def __init__(
        self,
        *,
        history: _LessonHistory,
        recordings: RecordingStore,
        practice_records: TakeRecordMarker,
        writer: RecordWriter,
        floor: SpeechSignal,
        hearing: MuteReader,
        threads: Callable[[str, str], Awaitable[bool]],
        callsigns: CallsignSource,
        emit: Callable[[EventType, dict[str, Any]], None],
        config: LessonsConfig,
        stasis_s_at_boot: float,
        clock: Callable[[], float],
        tz: tzinfo | None,
        lock: asyncio.Lock,
        skills: SkillHooks | None,
    ) -> None:
        self._history = history
        self._recordings = recordings
        self._practice_records = practice_records
        self._writer = writer
        self._floor = floor
        self._hearing = hearing
        self._threads = threads
        self._callsigns = callsigns
        self._emit = _guarded(emit)
        self._config = config
        self._stasis_s = float(stasis_s_at_boot)
        self._clock = clock
        self._built_at = clock()
        self._tz = tz
        self._lock = lock
        self._skills = skills
        self.live: _Open | None = None

    async def start(
        self, *, agent_id: str, agent_type: str, thread_id: str, phrase_label: str, retention_check: bool = True
    ) -> dict[str, Any] | LessonRefusal:
        """Start the Captain's lesson (D2): its snapshot plus ``start_check``, or why not. Nothing is written for the new lesson
        until its record is. In this order: the mute (a muted agent gets ``hearing_muted``; nothing is written, emitted or read
        besides it, not even the expiry of a lesson that ran out, A64 rule 1); a lesson that ran out, closed; a lesson already
        open (``lesson_in_progress``), the label (``bad_label``), the conversation (``thread_not_with_agent``), and the
        start-of-session check, the stasis and the retention decision; then ``lesson.json``, the entry and ``lesson_changed``.
        The mute is read again under the lock that admits the lesson, so a mute that came meanwhile still refuses."""
        if not (isinstance(agent_id, str) and agent_id and isinstance(agent_type, str) and agent_type):
            raise ValueError("agent_id and agent_type are non-empty strings")
        callsign = self._callsigns.get_callsign(agent_type) or agent_type
        muted = (
            agent_id,
            LessonRefusal(
                "hearing_muted",
                f"Hearing is muted for {callsign}. Unmute it in the HXI to start a lesson; the lesson service never unmutes it.",
            ),
        )
        # The lesson in progress is refused inside the step, so that the refusal settles that lesson's mute like any other call.
        # The refusals below are for a call that found no lesson open (this step answered None), so there is no mute of an open
        # lesson for them to settle. A muted start is the one refusal that settles nothing: it is made before anything is read
        # or written (A64 rule 1).
        if isinstance(expiry := await self._step(_refuse_when_open, unless_muted=muted), LessonRefusal):
            return expiry
        label = _label_of(phrase_label)
        if label is None:
            return LessonRefusal(
                "bad_label",
                f"A phrase label is 1 to {MAX_LABEL} characters, holds at least one letter or digit, and is not too long once "
                "it is normalised.",
            )
        if not await _in_thread(self._threads, agent_id, thread_id):
            return LessonRefusal(
                "thread_not_with_agent", f"That conversation does not include {callsign}, so a lesson cannot start in it."
            )
        check = await self._history.check(agent_id=agent_id, phrase_key=phrase_key_of(label))
        now = self._clock()
        lesson_id = _new_lesson_id(now)
        timeline_id = self._history.current_timeline()
        if timeline_id is None:
            logger.warning(
                "AD-1378 S2: lesson %s starts with no vessel instance id, so it is attributed to no crew (crew not attributed)",
                lesson_id,
            )
        retention = _retention_of(check, wanted=retention_check)
        machine = LessonMachine(
            lesson_id, retention=retention is not None and retention["status"] == "pending", phrase_label=label
        )
        start_check = {**check.as_dict(), "stasis_before": _stasis_before(self._stasis_s, check.previous, self._built_at)}
        record = _new_record(
            lesson_id=lesson_id,
            now=now,
            agent_id=agent_id,
            agent_type=agent_type,
            callsign=callsign,
            thread_id=thread_id,
            label=label,
            timeline_id=timeline_id,
            tts_signal="seen" if self._floor.signal_seen else "none_seen",
            start_check=start_check,
            retention=retention,
            machine=machine,
        )
        retained = check.retention_model if machine.state == "retention_check" else None  # what only a retention check can use
        opened = _Open(lesson_id, machine, record, started=now, active=now, retention_model=retained)
        answer = _answered(
            await self._step(partial(_opening, lesson=opened), unless_muted=muted), start_check=copy.deepcopy(start_check)
        )
        if isinstance(answer, LessonRefusal):
            return answer
        if check.ok:
            logger.info("AD-1378 S2: lesson %s started for %s on %r; the start check found nothing", lesson_id, agent_id, label)
        else:
            logger.warning(
                "AD-1378 S2: lesson %s started for %s on %r; the start check found %d thing(s): %s",
                lesson_id,
                agent_id,
                label,
                len(check.findings),
                " | ".join(check.findings),
            )
        return answer

    async def end(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """End the open lesson at the Captain's word (``captain_end``): its open round closed ``lesson_end``, ``ended_by``
        ``captain`` and ``ended_at`` now, and the lesson cleared. Allowed while paused (D20)."""
        return _answered(await self._step(partial(_control, lesson_id=lesson_id, event="captain_end")))

    async def next_round(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """Close the open round early (``captain_next_round``: ``completed`` false, ``closed_by`` ``captain``) and open the
        next. During the retention check it moves on without the check. Allowed while paused (D20)."""
        return _answered(await self._step(partial(_control, lesson_id=lesson_id, event="captain_next_round")))

    async def skip_retention(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """Skip the retention check (``captain_skip_retention``): the retention block is ``skipped`` and the lesson waits for
        its phrase. Allowed while paused (D20); refused with ``not_allowed_now`` when there is no check to skip."""
        return _answered(await self._step(partial(_control, lesson_id=lesson_id, event="captain_skip_retention")))

    async def expire(self) -> None:
        """Close the open lesson if it ran out: the common first step of every public call (the same one a control and a status
        read take), which also settles the mute it reads, as a status read does. Nothing is raised for a closing that could not
        be written; the lesson then stays open and the next call tries again."""
        if self.live is not None:
            await self._step(_observed)

    async def snapshot(self) -> dict[str, Any] | None:
        """The open lesson as a snapshot (section 10), or ``None``. A lesson that ran out is closed first. ``paused`` comes from
        the one reading of the hearing control that this call's ``_step`` made, the reading a mute first seen here is written
        into the record's ``pauses`` from (an unmute seen makes the next mute a new entry); no event is emitted for it (D20)."""
        if self.live is None:
            return None
        outcome = await self._step(_observed)
        live = self.live
        if live is None:
            return None
        if isinstance(outcome, _Move) and outcome.after is not None and outcome.after.lesson_id == live.lesson_id:
            return _snapshot_of(live.record, outcome.paused)
        # The move could not be written (nothing changed) or another lesson has opened since: this is a reading of its own.
        return _snapshot_of(live.record, _paused_of(self._hearing.muted(live.record["agent_id"])))

    async def begin_beat(self, agent_id: str, thread_id: str, kind: BeatKind) -> BeatTicket | LessonRefusal | None:
        """Bind a tool call to a beat of the lesson open for ``agent_id`` (D12, A88): ``None`` when no lesson of hers is open (her
        tool runs unrecorded, as S0 and S1 do), a refusal (``lesson_elsewhere``, ``hearing_muted``, ``busy`` or ``out_of_turn``,
        decided in that order, or ``lesson_not_saved`` when the recording, an expiry or a pause it settles could not be written)
        or the ticket, whose reservation is the recording the service now owns until it commits or
        discards it. ``ValueError`` for a ``kind`` that is neither ``listen`` nor ``play``.

        An unlocked look decides only whether a recording is worth reserving (a muted agent reserves nothing, D20); then
        ``_step`` decides everything again under the lock (the lazy expiry first, the lesson, the mute, a ticket already out, the
        turn) and discards the reservation of a beat it refuses. An allowed beat changes memory only: its ticket takes the slot
        and the idle clock is reset, which is the one thing that makes a beat activity. A refusal settles the mute like any
        call's (a first pause names ``begin_beat``) and never changes it. Another agent's call settles the mute it read: while a
        lesson of someone else is open it takes the lock to run the lazy expiry and reserves nothing. From the reservation to the
        slot the call is one unit that a cancelled caller cannot split (``_begin_beat``)."""
        if kind not in ATTEMPTS:
            raise ValueError(f"a beat is a listen or a play, not {kind!r}")
        live = self.live
        if live is None:
            return None
        worth = (
            live.record["agent_id"] == agent_id
            and not _overdue(live, self._clock(), self._config)
            and isinstance(_asked(live, self._hearing.muted(agent_id), thread_id=thread_id, kind=kind), Transition)
        )
        build = partial(_beat, agent_id=agent_id, thread_id=thread_id, kind=kind)
        return await _begin_beat(
            self._step, self._recordings, lesson_id=live.lesson_id if worth else None, kind=kind, build=build
        )

    async def observe_muted(self, agent_id: str, thread_id: str) -> LessonFeedback | None:
        """What a muted tool call is told about the lesson (D20): ``None`` outside the lesson open for ``agent_id`` in this
        conversation. Otherwise the mute is settled like any call's (a first sighting is one pause, seen by ``observe_muted``,
        with no event and no beat) and the block says the lesson is paused; if the mute has lifted since the tool read it, the
        block says what comes next instead. Either sentence carries D21-5's in front of it until the lesson's first beat is
        stored (A100). Nothing is reserved or recorded."""
        if not _hers(self.live, agent_id, thread_id):
            return None
        outcome = await self._step(partial(_hushed, agent_id=agent_id, thread_id=thread_id), seen_by=_OBSERVE_MUTED)
        live = self.live
        if live is None or not _hers(live, agent_id, thread_id):  # it ran out while the call waited
            return None
        # A pause that could not be saved leaves no move to read the mute from: it is read again.
        muted = outcome.paused == PAUSED if isinstance(outcome, _Move) else self._hearing.muted(agent_id)
        sentence = PAUSE_SENTENCE if muted else live.machine.next_sentence
        return LessonFeedback(lesson_beats.lesson_next(live.record, sentence), recorded=False)

    def offer_note(self, agent_id: str, thread_id: str) -> str | None:
        """The sentence her lesson tools are offered with on this run (D22-1), synchronous and with no I/O: ``LESSON_OPEN_NOTE``
        while a lesson is open for ``agent_id`` in this conversation, ``LESSON_PAUSED_NOTE`` while the Captain has muted hearing,
        and ``None`` when there is no such lesson, or the one open has run out (A92: only a call that waits can close it, so it
        is not offered meanwhile)."""
        live = self.live
        if not _hers(live, agent_id, thread_id) or _overdue(live, self._clock(), self._config):
            return None
        return LESSON_PAUSED_NOTE if self._hearing.muted(agent_id) else LESSON_OPEN_NOTE

    async def complete_listen(
        self,
        ticket: BeatTicket,
        *,
        outcome: ListenOutcome | None,
        phrases: Sequence[HeardPhrase],
        result: Mapping[str, Any] | None,
        floor: FloorGrant | None = None,
    ) -> LessonFeedback:
        """Complete the listen a ticket was handed out for, whatever became of it (D6, D7, D20, A85, A97, A102 to A108): the
        ``lesson`` block for the tool's result, exactly once per ticket. ``outcome`` and ``result`` are the tool's and may be
        ``None`` (a cancelled call, or S1 refusing before it listened), ``phrases`` the capped phrases it reports and ``floor``
        its grant, read here (``None`` records no grant). ``ValueError`` for a ticket that is not a listen's.

        Under the lock, after the lazy expiry and with ``_step``'s one reading of the mute (it makes no second one), and with every
        discard asked of the store (one that raises is D7's double fault, below): a ticket the slot no longer holds has its
        reservation discarded and is answered that the lesson ended; a mute at the reading discards it, records
        ``muted_while_listening`` and a pause, and is answered with the pause sentence; a heard phrase with an ok outcome is a
        beat, stored and the state moved, whether or not its recording is kept (committed only when the worker reported it at the
        reserved path and the store takes it, else a ``not_kept`` ref with the reason and the file discarded); anything else is an
        entry in the round's ``events`` with the state unchanged and the file discarded, and so is a discard that raises (D7's
        double fault, ``discard_failed``), which leaves the file where the worker wrote it for the next restart to adopt. Every
        completion of the live ticket resets the idle clock, taken or not.

        The listen of the model beat that is taken also measures her attempt against the model she has just heard (A116, A128),
        under the same lock: the figure is stored in the model block as ``attempt_vs_model`` (``None`` when the round holds no
        attempt notes, or when the measurement raised: that is an ERROR and the beat stands) and the answer carries it as
        ``measured`` (A110). The phrase beat measures nothing.

        The unit is whole whatever cancels the caller (``_settle_beat``, the one skeleton of both completions, A113), and what is
        derived from the tool's report (``_listen_plan``) is derived inside its clean-up: a derivation that raises releases the slot,
        asks the store to discard the reservation once (a discard that raises leaves the file for the next restart, D7) and is then
        the caller's. If the record could not be written the slot is released through ``_release``, naming this call as the one
        that saw the mute (A119), the state is unchanged, the answer says the beat was not stored and a committed recording
        stays. A cancellation of the caller is raised once all of that is done; a cancellation of the owned write task is only a
        failed write."""
        if not isinstance(ticket, BeatTicket) or ticket.kind != "listen":
            raise ValueError("complete_listen takes the ticket of a listen")
        settled = _Settled()
        plan = partial(
            _listen_plan,
            ticket,
            settled,
            recordings=self._recordings,
            tz=self._tz,
            outcome=outcome,
            phrases=phrases,
            result=result,
            floor=floor,
        )
        stored = await self._settle_beat(ticket, plan, settled, _COMPLETE_LISTEN)
        return _feedback_of(settled, self.live, ticket, stored=stored)

    async def complete_play(
        self,
        ticket: BeatTicket,
        *,
        take: Take | None,
        phrase: Phrase,
        outcome: PlayOutcome | None,
    ) -> tuple[TakeLessonFields | None, LessonFeedback]:
        """Complete the play a ticket was handed out for, whatever became of it (D6, D7, D20, A85, A88, A115 to A118, A124, A125):
        the fields of the lesson for the take record (``close_take(lesson=)``) and the ``lesson`` block for the tool's result,
        exactly once per ticket. ``take`` is ``None`` when ``open_take`` failed, ``phrase`` is the one she played and ``outcome``
        is the host's, or ``None`` (a cancelled call). The fields are ``None`` with no take and for a stale ticket; for a beat that
        stood they hold its figures and recording ref, and they are given whether or not the lesson's own write succeeded: the
        take record is S0's authority. ``ValueError`` for a ticket that is not a play's.

        It completes as ``complete_listen`` does (``_settle_beat``, here through ``_play_plan``), with every discard asked of the
        store (one that raises is D7's double fault, below): a ticket the slot no longer holds has its reservation discarded and
        is answered that the lesson ended; a mute at the one reading discards it, records ``play_failed`` (``muted``) and a
        pause, and is answered with the pause sentence; a play that was played and is not silent is a beat, stored and the state
        moved whether or not its recording is kept (committed only when the host reported it at the reserved path and the store
        takes it, else a ``not_kept`` ref with the reason and the file discarded), and a retry also completes its round with its
        verdict pending; anything else is an entry in the round's ``events`` with the state unchanged and the file discarded,
        and so is a discard that raises (D7's double fault, ``discard_failed``), which leaves the file where the worker wrote it
        for the next restart to adopt. Every completion of the live ticket resets the idle clock. The attempt is measured
        against the phrase she heard and the retry against the model, under the same lock: the figure is stored in the block and
        answered as ``measured`` (``None`` when the round holds no such block, or when the measurement raised: an ERROR, and the
        beat stands).

        The play of the retention check (round 0) completes the same way (A91, A124): a beat is stored in the retention block
        (``status: "measured"``), measured against what the start carried, the previous lesson's last model heard, else its last
        phrase (``None`` when it carried none, or when the measurement raised), and the lesson moves to ``awaiting_phrase``,
        round 1, which opens; anything else is an entry in the retention block's ``events``, the lesson stays in its check and no
        round 0 is made.

        A close the Captain's End or an expiry held back while she played (A88) is applied by the same write: the lesson ends
        at the completion time, ``lesson_changed`` follows once and the answer is the closed sentence (A118).
        The unit is whole whatever cancels the caller, and what is derived from the tool's report is derived inside its
        clean-up, as the listen's is; it raises nothing but the caller's cancellation, or such a derivation's error, once all
        of that is done."""
        if not isinstance(ticket, BeatTicket) or ticket.kind != "play":
            raise ValueError("complete_play takes the ticket of a play")
        settled = _Settled()
        plan = partial(
            _play_plan,
            ticket,
            settled,
            recordings=self._recordings,
            practice_records=self._practice_records,
            tz=self._tz,
            live=self.live,
            take=take,
            phrase=phrase,
            outcome=outcome,
        )
        stored = await self._settle_beat(ticket, plan, settled, _COMPLETE_PLAY)
        return _lesson_fields(settled, ticket, take), _feedback_of(settled, self.live, ticket, stored=stored)

    async def _settle_beat(self, ticket: BeatTicket, plan: _Plan, settled: _Settled, seen_by: str) -> bool:
        """One completion's change of the open lesson, whole, with what became of its beat cleaned up (A85, A103, A104, A108, A113),
        for both completions: whether its move was stored. ``seen_by`` names the completion for a pause or an expiry it writes.

        ``plan`` is called here, inside the clean-up, and answers the build and the store work of the beat, so whatever it derives
        from the tool's report is covered: an exception of its own is raised to the caller once the slot is released and the
        reservation's discard asked of the store. The store work and the move are ``_step``'s unit, run to its end in a task of
        its own whatever cancels the caller meanwhile, so a cancelled caller cannot split the disk from memory. A move that was
        not written leaves the ticket in the slot, which ``_unstored`` releases (the beat is then not stored), and a reservation
        the store work never got to is discarded there, once. A discard that raises (D7's double fault) is logged and leaves the
        file where the worker wrote it for the next restart to adopt. A cancellation of the caller, counted from the baseline
        taken at the start (a cancellation of the owned write task is only a failed write), is raised once all of that is done."""
        task = asyncio.current_task()
        assert task is not None  # a coroutine runs in a task
        asked = task.cancelling()  # cancellations asked of the caller before this call are not this call's
        try:
            build, prepare = plan()
            await _complete_despite_cancel(self._step(build, prepare=prepare, seen_by=seen_by))
        except asyncio.CancelledError:  # the caller's, or the owned write task's: told apart by the count below, after the clean-up
            pass
        finally:
            live = self.live
            holding = not settled.stale and live is not None and live.ticket is ticket  # the move was not written: the slot still has it
            if holding or not settled.done:
                await _unstored(self._step, self._recordings, ticket, settled, holding=holding, seen_by=seen_by)
        if task.cancelling() > asked:
            raise asyncio.CancelledError
        return not holding

    async def _step(
        self,
        build: _Build,
        *,
        unless_muted: tuple[str, LessonRefusal] | None = None,
        seen_by: str = _SEEN_BY,
        prepare: _Prepare | None = None,
    ) -> _Move | LessonRefusal | None:
        """One call's change to the open lesson, whole: under the lock, the lazy expiry (every call starts with it) and then
        ``build``'s move, each written and announced by ``_commit`` as one unit that the caller's cancellation cannot split.
        Answers the last move, the refusal that ended the call, or ``None`` when nothing changed. A move that cannot be
        written leaves the lesson as it was and answers ``lesson_not_saved``. A move of memory only (a ticket, a close held
        back, an unmute seen) is held and nothing is written.

        Every mute is read here, under the lock, once for each agent: the open lesson's, which both builders are handed (the
        ``paused`` a call answers, ``muted_seen`` and the ``pauses`` written all follow it), and ``unless_muted``'s agent, whose
        refusal ends the call before anything is expired, written or emitted. That agent's mute is read once more, fresh,
        immediately before ``build`` runs (the expiry before it awaits, and a mute can come meanwhile), and refuses the same
        way. A refusal ``build`` makes first settles the mute this call saw (a pause in the record, no event, not a beat; an
        unmute seen makes the next mute a new pause) and is then answered; a call whose ``build`` makes no move while a lesson
        is live settles it too, so no builder can read the mute and drop it (A74(j)). A pause the expiry or that settling writes
        names ``seen_by``, the call that saw it (A82).

        ``prepare`` (A103) is a completion's store work: it is awaited under the lock after the expiry and before ``build``, with
        the lesson then open and the reading of the mute already made (it adds none), and what it answers is handed to ``build``
        as ``settled``. A store call must follow the mute reading and precede the move (D20), and the lock is not reentrant, so
        a completion cannot make it from outside this step."""
        async with self._lock:
            now = self._clock()
            readings: dict[str, bool] = {}

            def heard(agent_id: str) -> bool:
                if agent_id not in readings:
                    readings[agent_id] = self._hearing.muted(agent_id)
                return readings[agent_id]

            if unless_muted is not None and heard(unless_muted[0]):
                return unless_muted[1]
            lesson = self.live
            muted = lesson is not None and heard(lesson.record["agent_id"])
            expiry = partial(
                _expired, idle_s=self._config.idle_minutes * 60, max_s=self._config.max_minutes * 60, seen_by=seen_by
            )
            outcome: _Move | LessonRefusal | None = None
            for builder in (expiry, build):
                live = self.live
                if builder is build and unless_muted is not None and self._hearing.muted(unless_muted[0]):
                    move = unless_muted[1]  # a mute that came while the expiry was written: read again, not the memoised reading
                elif builder is build and prepare is not None:
                    move = build(live, now, muted, settled=await prepare(live, muted))
                else:
                    move = builder(live, now, muted)
                refusal = move if isinstance(move, LessonRefusal) else None
                # A refusal, or no move at all, from ``build`` settles the mute this call read; the expiry's ``None`` is "not due".
                if refusal is not None or (move is None and builder is build):
                    move = _observed(live, now, muted, seen_by=seen_by) if builder is build else None
                if isinstance(move, _Move):
                    if move.record is None:
                        self.live = move.after
                    elif not await _complete_despite_cancel(self._commit(move)):
                        return refusal or _NOT_SAVED
                    outcome = move
                if refusal is not None:
                    return refusal
            return outcome

    async def _commit(self, move: _Move) -> bool:
        """Write the move, hold it in memory and announce it (D1, D21): the removals the Captain made since the record was last
        written applied to it (A106: ``_with_removals``) and each verdict still pending refreshed from its take record (A62, A121:
        ``_refresh_verdicts``, never ``none`` while the lesson is live); the refreshed record is what is written, held and announced,
        then ``lesson.json``, the entry, the memory, ``lesson_changed``, the take records those removals name and, when ``skills``
        is set, its hooks (``_after_commit_skills``), all under the lock. ``False`` when ``lesson.json`` could not be written: no
        hook ran. ``_step`` runs this in a task of its own, to its end whatever cancels the caller; a cancellation of that task
        itself stops it at the await it is in, and nothing retries it (A140 (d)). Only its initial write is read back: cancelled
        while the records are read, nothing was written and memory is as it was; cancelled in the write, the store finishes the
        write it was in before it raises, so ``lesson.json`` is read back and memory follows what it holds, and the entry and the
        event may be missing. A cancellation in a later await (a take mark, a hook, the qualification rewrite) leaves the move
        written, memory following it, and nothing after that await runs."""
        assert move.record is not None  # a change of memory only is not written
        before = None if self.live is None else self.live.record
        record, marks = await _with_removals(self._recordings, move.record, tz=self._tz)
        await _refresh_verdicts(record, self._practice_records, restart=False)
        after = None if move.after is None else dataclasses.replace(move.after, record=record)
        try:
            written = await _persist_lesson(self._recordings, self._writer, record, tz=self._tz)
        except asyncio.CancelledError:
            if await _is_written(self._recordings, record):
                self.live = after
            raise
        if not written:
            return False
        self.live = after
        if record["status"] == "closed":
            logger.info("AD-1378 S2: lesson %s ended (%s)", record["lesson_id"], record["ended_by"])
        if move.announce:
            self._emit(EventType.LESSON_CHANGED, lesson_changed_payload(record, paused=move.paused))
        if marks.changed:
            await _mark_takes(self._practice_records, marks.takes)
        if self._skills is not None:
            await _after_commit_skills(
                self._skills, before, record, recordings=self._recordings, writer=self._writer, tz=self._tz
            )
        return True


class LessonService:
    """The lesson service's facade (contract D1): the history side (``_LessonHistory``, L4b1) and the lesson that is open
    (``_LessonBeats``, L4b2a to L4b2b4).

    ``recordings`` is the recording store, ``practice_records`` marks a take's recording removed, ``writer`` publishes the
    Ship's Records entries, ``timeline`` returns the vessel's instance id (``"unknown"`` and empty read as ``None``: crew not
    attributed), ``emit`` is ``runtime.emit_event``, ``floor`` says whether the HXI has ever signalled speech, ``hearing`` is
    read for the mute and for nothing else (D2, D20), ``threads`` says whether an agent is in a conversation, ``callsigns`` names
    an agent type, ``config`` is ``LessonsConfig`` (``idle_minutes`` and ``max_minutes`` are read when a lesson is touched),
    ``stasis_s_at_boot`` is the stasis the vessel woke from (seconds), ``clock`` gives epoch seconds and ``tz`` is the zone
    dates are local to (the machine's own when ``None``). ``skills`` is the violin skill's three hooks (``SkillHooks``), called
    once a change of the open lesson is written, and ``None`` runs none. One lock guards every change of the open lesson and the
    hooks that follow it. Every public call but ``reconcile`` (the boot pass) first closes a lesson that ran out.
    """

    def __init__(
        self,
        *,
        recordings: RecordingStore,
        practice_records: TakeRecordMarker,
        writer: RecordWriter,
        timeline: Callable[[], str | None],
        emit: Callable[[EventType, dict[str, Any]], None],
        floor: SpeechSignal,
        hearing: MuteReader,
        threads: Callable[[str, str], Awaitable[bool]],
        callsigns: CallsignSource,
        config: LessonsConfig,
        stasis_s_at_boot: float,
        clock: Callable[[], float] = time.time,
        tz: tzinfo | None = None,
        skills: SkillHooks | None = None,
    ) -> None:
        self._lock = asyncio.Lock()
        self._history = _LessonHistory(
            recordings=recordings,
            practice_records=practice_records,
            writer=writer,
            timeline=timeline,
            emit=emit,
            clock=clock,
            tz=tz,
            lock=self._lock,
            live_lesson_id=lambda: None if self._beats.live is None else self._beats.live.lesson_id,
        )
        self._beats = _LessonBeats(
            history=self._history,
            recordings=recordings,
            practice_records=practice_records,
            writer=writer,
            floor=floor,
            hearing=hearing,
            threads=threads,
            callsigns=callsigns,
            emit=emit,
            config=config,
            stasis_s_at_boot=stasis_s_at_boot,
            clock=clock,
            tz=tz,
            lock=self._lock,
            skills=skills,
        )

    async def start(
        self, *, agent_id: str, agent_type: str, thread_id: str, phrase_label: str, retention_check: bool = True
    ) -> dict[str, Any] | LessonRefusal:
        """Start the Captain's lesson (D2): its snapshot plus ``start_check``, or a ``LessonRefusal`` (``hearing_muted``,
        ``lesson_in_progress``, ``bad_label``, ``thread_not_with_agent``, or ``lesson_not_saved`` when its record could not be
        written). Starting opens nothing and records nothing: the lesson is the record, and the mute is never changed."""
        return await self._beats.start(
            agent_id=agent_id,
            agent_type=agent_type,
            thread_id=thread_id,
            phrase_label=phrase_label,
            retention_check=retention_check,
        )

    async def end(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """End the open lesson: the snapshot of the closed lesson, or ``lesson_not_found`` (it is not the open lesson's id),
        ``not_allowed_now`` or ``lesson_not_saved``. Allowed while paused."""
        return await self._beats.end(lesson_id)

    async def next_round(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """Close the open round early and open the next: the snapshot, or the refusals of ``end``. Allowed while paused."""
        return await self._beats.next_round(lesson_id)

    async def skip_retention(self, lesson_id: str) -> dict[str, Any] | LessonRefusal:
        """Skip the retention check: the snapshot, or the refusals of ``end`` (``not_allowed_now`` when there is no check to
        skip). Allowed while paused."""
        return await self._beats.skip_retention(lesson_id)

    async def snapshot(self) -> dict[str, Any] | None:
        """The open lesson's snapshot (the ``lesson_changed`` payload plus ``phrase_label``, ``started_at`` and
        ``last_measured``, which is ``None`` until the beats measure), or ``None``. A lesson that ran out is closed first;
        ``paused`` is ``"hearing_muted"`` while the Captain has muted hearing."""
        return await self._beats.snapshot()

    async def begin_beat(self, agent_id: str, thread_id: str, kind: BeatKind) -> BeatTicket | LessonRefusal | None:
        """Bind a tool call to a beat of the lesson open for ``agent_id`` (D12): ``None`` when no lesson of hers is open (the
        tool runs as S0 and S1 do; another agent's call settles the mute it read of the lesson that is open), a
        ``LessonRefusal`` (``lesson_elsewhere``, ``hearing_muted``, ``busy``, ``out_of_turn``, or
        ``lesson_not_saved`` when the recording, an expiry or a pause it settles could not be written) or a ``BeatTicket``. A
        muted agent reserves nothing. The beat is completed by ``complete_listen`` for a listen and by ``complete_play`` for a
        play, exactly once for the ticket."""
        return await self._beats.begin_beat(agent_id, thread_id, kind)

    async def complete_listen(
        self,
        ticket: BeatTicket,
        *,
        outcome: ListenOutcome | None,
        phrases: Sequence[HeardPhrase],
        result: Mapping[str, Any] | None,
        floor: FloorGrant | None = None,
    ) -> LessonFeedback:
        """Complete the listen a ticket was handed out for (D12), whatever became of it: the ``lesson`` block for the tool's result.
        The mute is read again under the lock before anything is kept (D20); a heard phrase with an ok outcome is a beat, stored in
        the lesson record, and its recording is kept only if the worker reported it at the reserved path and the store takes it
        (``recorded`` says so); every other result, a mute and a ticket the lesson no longer holds discard the file and store
        no beat, except that a discard that raises (D7's double fault) leaves the file for the next restart to adopt. A heard
        model is also measured against her attempt of the round: the answer carries the measured block as ``measured`` (A110),
        and the model block stores it as ``attempt_vs_model``. ``outcome`` and ``result`` may be ``None``.
        Exactly once per ticket, on every exit of the tool: it runs whole whatever cancels the caller. ``ValueError`` for a
        ticket that is not a listen's."""
        return await self._beats.complete_listen(ticket, outcome=outcome, phrases=phrases, result=result, floor=floor)

    async def complete_play(
        self,
        ticket: BeatTicket,
        *,
        take: Take | None,
        phrase: Phrase,
        outcome: PlayOutcome | None,
    ) -> tuple[TakeLessonFields | None, LessonFeedback]:
        """Complete the play a ticket was handed out for (D12), whatever became of it: the fields of the lesson for the take
        record (``close_take(lesson=)``: ``None`` with no take and for a ticket the lesson no longer holds) and the ``lesson``
        block for the tool's result. The mute is read again under the lock before anything is kept (D20); a play that was played
        and is not silent is a beat, stored in the lesson record, and its recording is kept only if the host reported it at the
        reserved path and the store takes it (``recorded`` says so); every other result, a mute and a ticket the lesson no longer
        holds discard the file and store no beat, except that a discard that raises (D7's double fault) leaves the file for the
        next restart to adopt. The attempt is measured against the phrase she heard and the retry against the model, and the play
        of the retention check against the previous lesson's last model heard, else its last phrase, which the start carried in
        memory (when the lesson carries one): the answer carries the figure as ``measured``, and the fields and the block store
        it. A close the Captain's End or an expiry held back while she played is applied here, and the answer says the lesson
        ended. ``take`` may be ``None`` (``open_take`` failed), ``outcome`` may be ``None``. Exactly once per ticket, on every
        exit of the tool: it runs whole whatever cancels the caller. ``ValueError`` for a ticket that is not a play's."""
        return await self._beats.complete_play(ticket, take=take, phrase=phrase, outcome=outcome)

    async def observe_muted(self, agent_id: str, thread_id: str) -> LessonFeedback | None:
        """The ``lesson`` block for a muted tool call (D20): ``None`` outside the lesson open for ``agent_id`` in this
        conversation."""
        return await self._beats.observe_muted(agent_id, thread_id)

    def offer_note(self, agent_id: str, thread_id: str) -> str | None:
        """The sentence her lesson tools are offered with (D22-1): ``LESSON_OPEN_NOTE``, ``LESSON_PAUSED_NOTE`` or ``None``.
        Synchronous, with no I/O."""
        return self._beats.offer_note(agent_id, thread_id)

    async def list_lessons(self, *, agent_id: str | None = None, limit: int = MAX_LIST) -> dict[str, Any]:
        """``{"lessons": [...], "unreadable": [...]}``. ``lessons`` are the readable ``lesson.json`` files, newest first (at
        most ``MAX_LIST``), each with ``crew`` (``current``, ``earlier`` or ``not_attributed``, D21) and ``rounds_completed``.
        ``unreadable`` reports each file that cannot be read, beside the list and never as a row of it, as ``{"lesson_id"
        (``None`` when it names none), "problem"}``: newest first, at most ``MAX_LIST``, and for an agent filter it also holds
        the files that name no agent."""
        await self._beats.expire()
        return await self._history.list_lessons(agent_id=agent_id, limit=limit)

    async def progress(self, *, agent_id: str, phrase_key: str, timeline: Timeline = "current") -> dict[str, Any]:
        """One agent's progress on a phrase (section 6), computed from the ``lesson.json`` files and written nowhere.

        ``current`` answers this crew's series as ``{"timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"}``;
        ``all`` answers ``{"phrase_key", "series": [...]}``: one such series per timeline, oldest first, never joined.
        """
        await self._beats.expire()
        return await self._history.progress(agent_id=agent_id, phrase_key=phrase_key, timeline=timeline)

    async def remove_recordings(self, recording_ids: Sequence[str]) -> dict[str, RemoveOutcome]:
        """Remove recordings at the Captain's word (D9): the only caller of the store's ``remove_by_captain``.

        The store tombstones and unlinks each recording; then its lesson record, the lesson's Ship's Records entry and the
        take record are marked removed with the figures kept, and ``lesson_recordings_removed`` is emitted for what this call
        removed: one event per ``MAX_EVENT_IDS`` recordings, in the order removed. Overlapping requests run one after the other.
        A request cancelled after the store removed something still announces and marks it, then re-raises the cancellation.
        Answers each id's outcome. At most ``MAX_REMOVE`` ids; ``ValueError`` otherwise.
        """
        await self._beats.expire()
        return await self._history.remove_recordings(recording_ids)

    async def reconcile(self) -> ReconcileFindings:
        """Settle what a restart left (D7, D18): the store's sweep, then every open lesson record closed as ``restart``
        (``lesson_changed`` is emitted for each). Nothing is repaired or reconstructed. Run once at boot, before any lesson."""
        return await self._history.reconcile()
