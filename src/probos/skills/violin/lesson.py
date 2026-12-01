"""AD-1378 S2 -- the lesson service: its history side (L4b1; contract sections 3 to 7, 12 and 15).

``LessonService`` is the one object the routes, the tools and the wiring talk to. Behind it, ``_LessonHistory`` works on
lessons that are already written: it lists them, computes progress, removes recordings at the Captain's word, settles the
lessons a restart left open, and reads the history a lesson's start-of-session check needs. That check repairs, adopts,
rewrites and removes nothing of its own; it reads the store's listing, which finishes what the Captain already decided (a
pending unlink, a declined capture). The beats side, which drives a
lesson that is open, joins the facade in L4b2.

``<root>/<lesson_id>/lesson.json`` is the authority for every one of those, and it is read through the recording store; the
Ship's Records entry is rendered from the same state and published after it, never before (D21). This module writes no
file and removes none: a removal is the store's (``remove_by_captain``, called from ``_LessonHistory.remove_recordings`` and
nowhere else, D9) and the entry is the records writer's. History is culture (D21): a lesson of another crew, or of none, is an
earlier crew's, and no figure here ever mixes two timelines.

This service is the only emitter of ``lesson_changed`` and ``lesson_recordings_removed``, through the ``emit`` it is given,
always from the event loop; the routes emit nothing, and an event is announced after the state it reports is written.
Reconcile (D18) is the boot-time pass and must run before the first lesson starts. Nothing closes a lesson at shutdown, so
there is no stop here.
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
import logging
import time
from collections.abc import Callable, Coroutine, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone, tzinfo
from typing import TYPE_CHECKING, Any, Literal, Protocol

from probos.audio.recordings import (
    LESSON_ID_RE,
    LessonProblem,
    RecordingMeta,
    RecordingNotFound,
    RecordingRemoved,
    RecordingStore,
    RemoveOutcome,
)
from probos.events import EventType
from probos.skills.violin.lesson_record import SKILL, RecordProblem, parse_lesson, recording_ref, render_lesson
from probos.skills.violin.progress import progress as progress_series

if TYPE_CHECKING:
    from probos.skills.violin.practice_record import RecordWriter

logger = logging.getLogger(__name__)

MEDIUM = "music"
MAX_LIST = 100  # the most lessons one list answers
MAX_REMOVE = 50  # the most recordings one removal names (the route's own cap, kept here too)
MAX_EVENT_IDS = 25  # the most recording ids one removal event carries: the durable projection keeps 31 items of a list
UNKNOWN_TIMELINE = "unknown"
TIMELINES = ("current", "all")
_IDS_NAMED = 5  # recording ids a finding names before it says "and N more"

Timeline = Literal["current", "all"]
Crew = Literal["current", "earlier", "not_attributed"]


class TakeRecordMarker(Protocol):
    """``PracticeRecordService``'s two calls the lesson service makes: ``mark_recording_removed`` (a take record's recording
    marked removed, its figures kept) and ``verdict_status`` (the verdict status the take record shows now, read-only;
    ``None`` when it cannot be told; it never raises)."""

    async def mark_recording_removed(self, record_path: str, recording_id: str, *, at: str, note: str) -> bool: ...

    async def verdict_status(self, record_path: str) -> Literal["pending", "bound", "none"] | None: ...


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
    """

    ok: bool
    findings: tuple[str, ...]
    previous: dict[str, Any] | None
    lessons_on_phrase: int
    earlier_crews: dict[str, Any]
    retention_unavailable: str | None
    reconcile: dict[str, list[str]]

    def as_dict(self) -> dict[str, Any]:
        return {**dataclasses.asdict(self), "findings": list(self.findings)}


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


async def _verdicts_after_restart(closed: dict[str, Any], takes: TakeRecordMarker) -> None:
    """Settle, in place, each round's verdict that is still ``pending`` and whose retry take has a record (D13).

    The take record is asked once: ``bound`` or ``none`` is written as it answers; anything else is a verdict the restart lost
    (the pending takes live in memory only), which shows ``none`` with the reason. A round with no retry yet is left as it is.
    """
    for item in closed.get("rounds") or ():
        verdict = item.get("verdict") if isinstance(item, dict) else None
        retry = item.get("retry") if isinstance(item, dict) else None
        path = retry.get("record") if isinstance(retry, dict) else None
        if not (isinstance(verdict, dict) and verdict.get("status") == "pending" and isinstance(path, str)):
            continue
        status = await takes.verdict_status(path)
        if status in ("bound", "none"):
            item["verdict"] = {**verdict, "status": status}
        else:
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


def _retention_against(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """The beat a retention check measures against: the last model she heard, else the last phrase (D3); ``None`` if none."""
    rounds = [item for item in record.get("rounds") or () if isinstance(item, Mapping)]
    for beat in ("model", "phrase"):
        for item in reversed(rounds):
            block = item.get(beat)
            if isinstance(block, Mapping) and block.get("heard"):
                return {"lesson_id": record["lesson_id"], "round": item.get("round"), "beat": beat}
    return None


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


async def _finish_despite_cancel(work: Coroutine[Any, Any, None]) -> bool:
    """Run ``work`` to its end whatever else cancels the caller meanwhile; a failure is logged and never raised, so the caller
    can re-raise the cancellation it is handling. ``True`` when the caller was cancelled meanwhile (and it was absorbed) or
    the work itself was cancelled before it finished (logged). ``asyncio.wait`` neither cancels the task nor raises its
    outcome, so a ``CancelledError`` out of it means only that the caller was cancelled. One consequence: if only the work's
    task is cancelled, the caller raises ``CancelledError`` although nobody called ``cancel()`` on it; since Python 3.11 that
    still ends the caller's task as cancelled, and a ``TaskGroup`` treats a cancelled child as non-fatal."""
    task = asyncio.create_task(work)
    cancelled = False
    while not task.done():
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            cancelled = True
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


class _LessonHistory:
    """The lessons that are written: list, progress, removal, reconcile and the start check's read half.

    ``lock`` is the shared lock (the beats side shares it in L4b2): every read-modify-write of a ``lesson.json`` takes it, and
    it is held for nothing else. Those are the marking of removed recordings and the restart close; reconcile, the boot pass,
    reads the lessons without it and takes it again, and re-reads, for each lesson it closes. A removal request has its own
    lock, ``_removal``, held from its listing of the store through its announcement and then through its marking (which takes
    the shared lock inside it, never the other way round): two overlapping requests cannot both announce one removal.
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
    ) -> None:
        self._recordings = recordings
        self._practice_records = practice_records
        self._writer = writer
        self._timeline = timeline
        self._emit = _guarded(emit)
        self._clock = clock
        self._tz = tz
        self._lock = lock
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
        that is the store's, not a finding and not a change the check chose."""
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
                    await self._write_lesson(record)
                for take in marks.takes:
                    try:
                        await self._practice_records.mark_recording_removed(
                            take.record_path, take.recording_id, at=take.at, note=take.note
                        )
                    except Exception:
                        logger.error(
                            "AD-1378 S2: the take record of recording %s could not be marked as removed; it still shows the "
                            "recording as kept",
                            take.recording_id,
                            exc_info=True,
                        )

    async def _write_lesson(self, record: Mapping[str, Any]) -> bool:
        """``lesson.json`` first (the authority), then its Ship's Records entry (the readable publication). ``False`` when
        ``lesson.json`` could not be written, in which case nothing was; a failed publication is logged and is not one."""
        lesson_id = record["lesson_id"]
        try:
            await self._recordings.write_lesson(lesson_id, dict(record))
        except Exception:
            logger.error(
                "AD-1378 S2: lesson.json of %s could not be written; it and its Ship's Records entry are unchanged",
                lesson_id,
                exc_info=True,
            )
            return False
        try:
            await self._writer.publish(
                record["callsign"], lesson_slug(lesson_id), render_lesson(record, tz=self._tz), medium=MEDIUM, skill_id=SKILL
            )
        except Exception:
            logger.warning(
                "AD-1378 S2: the Ship's Records entry of lesson %s could not be published; lesson.json is written and is the "
                "authority, and the entry stays as it was",
                lesson_id,
                exc_info=True,
            )
        return True

    async def _close_as_restart(self, lesson_id: str) -> Literal["closed", "skipped", "failed"]:
        """Close an open lesson as ``restart``, from a fresh read taken under the lock so a mark written since reconcile's own
        load is kept. ``skipped``: it is gone or no longer open. ``failed``: it can no longer be read or written."""
        async with self._lock:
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
            await _verdicts_after_restart(closed, self._practice_records)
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


class LessonService:
    """The lesson service's facade (contract D1). L4b1 builds its history side; the beats side joins it in L4b2.

    ``recordings`` is the recording store, ``practice_records`` marks a take's recording removed, ``writer`` publishes the
    Ship's Records entries, ``timeline`` returns the vessel's instance id (``"unknown"`` and empty read as ``None``: crew not
    attributed), ``emit`` is ``runtime.emit_event``, ``clock`` gives epoch seconds and ``tz`` is the zone dates are local to
    (the machine's own when ``None``).
    """

    def __init__(
        self,
        *,
        recordings: RecordingStore,
        practice_records: TakeRecordMarker,
        writer: RecordWriter,
        timeline: Callable[[], str | None],
        emit: Callable[[EventType, dict[str, Any]], None],
        clock: Callable[[], float] = time.time,
        tz: tzinfo | None = None,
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
        )

    async def list_lessons(self, *, agent_id: str | None = None, limit: int = MAX_LIST) -> dict[str, Any]:
        """``{"lessons": [...], "unreadable": [...]}``. ``lessons`` are the readable ``lesson.json`` files, newest first (at
        most ``MAX_LIST``), each with ``crew`` (``current``, ``earlier`` or ``not_attributed``, D21) and ``rounds_completed``.
        ``unreadable`` reports each file that cannot be read, beside the list and never as a row of it, as ``{"lesson_id"
        (``None`` when it names none), "problem"}``: newest first, at most ``MAX_LIST``, and for an agent filter it also holds
        the files that name no agent."""
        return await self._history.list_lessons(agent_id=agent_id, limit=limit)

    async def progress(self, *, agent_id: str, phrase_key: str, timeline: Timeline = "current") -> dict[str, Any]:
        """One agent's progress on a phrase (section 6), computed from the ``lesson.json`` files and written nowhere.

        ``current`` answers this crew's series as ``{"timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"}``;
        ``all`` answers ``{"phrase_key", "series": [...]}``: one such series per timeline, oldest first, never joined.
        """
        return await self._history.progress(agent_id=agent_id, phrase_key=phrase_key, timeline=timeline)

    async def remove_recordings(self, recording_ids: Sequence[str]) -> dict[str, RemoveOutcome]:
        """Remove recordings at the Captain's word (D9): the only caller of the store's ``remove_by_captain``.

        The store tombstones and unlinks each recording; then its lesson record, the lesson's Ship's Records entry and the
        take record are marked removed with the figures kept, and ``lesson_recordings_removed`` is emitted for what this call
        removed: one event per ``MAX_EVENT_IDS`` recordings, in the order removed. Overlapping requests run one after the other.
        A request cancelled after the store removed something still announces and marks it, then re-raises the cancellation.
        Answers each id's outcome. At most ``MAX_REMOVE`` ids; ``ValueError`` otherwise.
        """
        return await self._history.remove_recordings(recording_ids)

    async def reconcile(self) -> ReconcileFindings:
        """Settle what a restart left (D7, D18): the store's sweep, then every open lesson record closed as ``restart``
        (``lesson_changed`` is emitted for each). Nothing is repaired or reconstructed. Run once at boot, before any lesson."""
        return await self._history.reconcile()
