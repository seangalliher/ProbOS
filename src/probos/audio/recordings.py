"""AD-1378 S2 (L2): the recordings the Captain keeps, and each lesson's durable record.

Under ``<root>/<lesson_id>/`` a lesson keeps its recordings, each a 24-bit WAV
(``<recording_id>.wav``) with a JSON sidecar (``<recording_id>.json``, format
``probos.audio.recording`` v1), and its own ``lesson.json`` (S2 contract sections 5, 7
and 3 D7 to D9, D21). Four rules shape the store:

* **Nothing is removed but at the Captain's word.** ``remove_by_captain`` writes the
  tombstone into the sidecar first and unlinks the WAV after. A file the system will
  not release (a Windows lock) stays ``pending_unlink`` and is retried at the next
  list or reconcile. ``audio_path`` never serves a tombstoned recording.
* **A discarded capture is never kept (D7, D20).** ``discard_uncommitted`` removes the
  ``.part`` and the WAV of a reservation that has no sidecar. A file that will not go
  (a lock) gets a ``<recording_id>.discard`` marker instead, created under its final name
  (existence is the intent): ``commit`` refuses that
  reservation, a marked WAV is never adopted, and the next list or reconcile finishes
  the removal and then removes the marker. A marker beside a sidecar is stale, and only
  the marker is removed.
* **Reconcile never destroys a recording.** It adopts a WAV that has no sidecar and no
  marker, and removes only partial files (``.wav.part`` and ``.tmp``) and the files a
  marker names. It reports a sidecar whose WAV is missing without a tombstone and
  repairs nothing.
* **``lesson.json`` is never removed** by any method here, and it is written atomically.

The store is four classes: ``FilesystemRecordingStore``, the async facade that owns the
I/O thread; ``_RecordingLayout``, where the files live and how a sidecar or a marker is
read and written; ``_RecordingFiles``, the synchronous operations and the reservations
still open; and ``_RecordingRecovery``, the sweep that ``reconcile`` makes. Every file
operation is one synchronous function run on the store's own single thread
(``probos-recordings``, BF-280), so operations never interleave with each other and
never block the event loop. A cancelled caller waits for the call it already started
and then re-raises. Standard library only; this module imports no skill, no router and
no other probos module.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import dataclasses
import hashlib
import json
import logging
import os
import re
import secrets
import struct
import time
import wave
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar, runtime_checkable

logger = logging.getLogger(__name__)

_T = TypeVar("_T")

RECORDING_FORMAT = "probos.audio.recording"
RECORDING_FORMAT_VERSION = 1
SAMPLE_FORMAT = "pcm_s24le"
SAMPLE_WIDTH_BYTES = 3
#: The lesson's durable JSON, beside its recordings. Nothing in this module removes it.
LESSON_FILE = "lesson.json"
RECORDING_KINDS = ("captain_instrument", "agent_synth")
RECORDING_BEATS = ("phrase", "model", "attempt", "retry", "retention")
#: BF-280: the name prefix of the store's own I/O thread.
IO_THREAD_PREFIX = "probos-recordings"

_STAMP = r"[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}"
#: ``lesson-YYYYMMDDTHHMMSSZ-<8 hex>``; match with ``fullmatch``.
LESSON_ID_RE = re.compile(rf"lesson-{_STAMP}")
#: ``rec-YYYYMMDDTHHMMSSZ-<8 hex>``; match with ``fullmatch``.
RECORDING_ID_RE = re.compile(rf"rec-{_STAMP}")
_WAV_NAME_RE = re.compile(rf"(?P<rid>rec-{_STAMP})\.wav")
_SIDECAR_NAME_RE = re.compile(rf"(?P<rid>rec-{_STAMP})\.json")
#: A discarded capture whose file would not go: ``<recording_id>.discard`` (see ``discard_uncommitted``).
_DISCARD_MARKER_RE = re.compile(rf"(?P<rid>rec-{_STAMP})\.discard")
_PARTIAL_NAME_RE = re.compile(rf"(?:(?P<rid>rec-{_STAMP})\.(?:wav\.part|json\.tmp|discard\.tmp)|lesson\.json\.tmp)")
_HASH_BLOCK_BYTES = 1 << 20
_ID_TRIES = 16
_NoneType = type(None)

RemoveOutcome = Literal["removed", "already_removed", "pending_unlink", "not_found"]
#: ``committed``: a sidecar exists and nothing was removed. ``discarded``: the files are gone. ``discard_pending``: a
#: file would not go and a marker holds the discard open. Only ``committed`` means the file is kept.
DiscardOutcome = Literal["discarded", "discard_pending", "committed"]


class RecordingMissing(Exception):
    """The reserved file is absent or is not a usable 24-bit WAV."""


class RecordingRemoved(Exception):
    """The recording was removed by the Captain; its audio is never served again."""


class RecordingNotFound(Exception):
    """No such recording, or its audio file is not there."""


@dataclass(frozen=True)
class Reservation:
    """A reserved path: the worker writes the WAV there, then the service commits it."""

    recording_id: str
    lesson_id: str
    kind: str
    path: Path


@dataclass(frozen=True)
class RecordingMeta:
    """One recording's sidecar. ``removed_by_captain_at`` is the tombstone."""

    recording_id: str
    lesson_id: str
    round: int | None
    beat: str | None
    kind: str | None
    agent_id: str | None
    callsign: str | None
    timeline_id: str | None
    label: str | None
    created_at: str
    sample_rate: int
    channels: int
    frames: int
    seconds: float
    sample_format: str
    bytes: int
    sha256: str
    source: dict[str, Any]
    note: str | None
    removed_by_captain_at: str | None
    pending_unlink: bool

    def as_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> RecordingMeta:
        """Parse and validate a sidecar; ``ValueError`` when it is not a v1 sidecar."""
        if not isinstance(data, dict):
            raise ValueError("a sidecar must be a JSON object")
        if data.get("format") != RECORDING_FORMAT or data.get("v") != RECORDING_FORMAT_VERSION:
            raise ValueError(f"not a {RECORDING_FORMAT} v{RECORDING_FORMAT_VERSION} sidecar")
        recording_id = _typed(data, "recording_id", str)
        lesson_id = _typed(data, "lesson_id", str)
        if not RECORDING_ID_RE.fullmatch(recording_id) or not LESSON_ID_RE.fullmatch(lesson_id):
            raise ValueError("recording_id or lesson_id does not match its pattern")
        beat = _typed(data, "beat", str, _NoneType)
        kind = _typed(data, "kind", str, _NoneType)
        if beat is not None and beat not in RECORDING_BEATS:
            raise ValueError(f"beat: unknown value {beat!r}")
        if kind is not None and kind not in RECORDING_KINDS:
            raise ValueError(f"kind: unknown value {kind!r}")
        source = _typed(data, "source", dict, _NoneType)
        return cls(
            recording_id=recording_id,
            lesson_id=lesson_id,
            round=_typed(data, "round", int, _NoneType),
            beat=beat,
            kind=kind,
            agent_id=_typed(data, "agent_id", str, _NoneType),
            callsign=_typed(data, "callsign", str, _NoneType),
            timeline_id=_typed(data, "timeline_id", str, _NoneType),
            label=_typed(data, "label", str, _NoneType),
            created_at=_typed(data, "created_at", str),
            sample_rate=_typed(data, "sample_rate", int),
            channels=_typed(data, "channels", int),
            frames=_typed(data, "frames", int),
            seconds=float(_typed(data, "seconds", int, float)),
            sample_format=_typed(data, "sample_format", str),
            bytes=_typed(data, "bytes", int),
            sha256=_typed(data, "sha256", str),
            source=dict(source) if source else {},
            note=_typed(data, "note", str, _NoneType),
            removed_by_captain_at=_typed(data, "removed_by_captain_at", str, _NoneType),
            pending_unlink=_typed(data, "pending_unlink", bool),
        )


@dataclass(frozen=True)
class ReconcileReport:
    """What ``reconcile`` found: recording ids, except ``partials_removed``, which are ``<lesson_id>/<file name>``.

    Those are the partial files removed and the marker of each pending discard finished.
    """

    adopted: tuple[str, ...] = ()
    partials_removed: tuple[str, ...] = ()
    unlinks_completed: tuple[str, ...] = ()
    missing_unexplained: tuple[str, ...] = ()


@dataclass(frozen=True)
class LessonProblem:
    """A ``lesson.json`` that could not be read, returned in place of its lesson, never skipped."""

    lesson_id: str
    reason: str


@runtime_checkable
class RecordingStore(Protocol):
    """What the lesson service needs from a recording store."""

    async def reserve(self, *, lesson_id: str, kind: str) -> Reservation: ...

    async def commit(
        self,
        reservation: Reservation,
        *,
        round: int | None,
        beat: str | None,
        agent_id: str,
        callsign: str,
        label: str,
        timeline_id: str | None,
        source: dict[str, Any] | None,
    ) -> RecordingMeta: ...

    async def discard_uncommitted(self, reservation: Reservation) -> DiscardOutcome: ...

    async def list_recordings(
        self, *, lesson_id: str | None = None, agent_id: str | None = None
    ) -> list[RecordingMeta]: ...

    async def audio_path(self, recording_id: str) -> Path: ...

    async def audio_size(self, recording_id: str) -> int: ...

    async def remove_by_captain(self, recording_id: str, *, at: float | datetime) -> RemoveOutcome: ...

    async def reconcile(self) -> ReconcileReport: ...

    async def total_bytes(self) -> int: ...

    async def write_lesson(self, lesson_id: str, data: dict[str, Any]) -> None: ...

    async def read_lessons(self, *, agent_id: str | None = None) -> list[dict[str, Any] | LessonProblem]: ...


def _typed(data: dict[str, Any], name: str, *types: type) -> Any:
    value = data.get(name)
    if isinstance(value, bool) and bool not in types:
        raise ValueError(f"{name}: a boolean is not allowed")
    if not isinstance(value, types):
        raise ValueError(f"{name}: unexpected {type(value).__name__}")
    return value


def _stamp(epoch_s: float) -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(epoch_s))


def _iso_utc(value: float | int | datetime) -> str:
    if isinstance(value, datetime):
        moment = value.astimezone(timezone.utc)  # a naive datetime is read as local time
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        moment = datetime.fromtimestamp(value, tz=timezone.utc)
    else:
        raise TypeError(f"expected a datetime or epoch seconds, got {type(value).__name__}")
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _write_json_atomic(path: str, payload: Any) -> None:
    """Write ``payload`` as JSON: ``.tmp``, flush, fsync, then ``os.replace``.

    A failure leaves the previous file untouched and the ``.tmp`` removed. An
    unserialisable payload fails before any file is touched.
    """
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _hash_file(path: str) -> tuple[str, int]:
    """The file's sha256 (read in 1-MiB blocks) and its size in bytes."""
    digest = hashlib.sha256()
    size = 0
    with open(path, "rb") as handle:
        while block := handle.read(_HASH_BLOCK_BYTES):
            digest.update(block)
            size += len(block)
    return digest.hexdigest(), size


def _wav_facts(path: str) -> tuple[int, int, int]:
    """``(sample_rate, channels, frames)`` of a 24-bit WAV with audio in it, else ``RecordingMissing``."""
    try:
        with wave.open(path, "rb") as reader:
            width, rate = reader.getsampwidth(), reader.getframerate()
            channels, frames = reader.getnchannels(), reader.getnframes()
    except (wave.Error, EOFError, struct.error) as exc:
        raise RecordingMissing(f"not a valid WAV file: {exc}") from exc
    if width != SAMPLE_WIDTH_BYTES or rate <= 0 or channels <= 0 or frames <= 0:
        raise RecordingMissing(
            f"not a 24-bit WAV with audio in it (sample width {width}, {channels} channel(s), {frames} frames)"
        )
    return rate, channels, frames


def _names(directory: str) -> list[str]:
    try:
        return sorted(os.listdir(directory))
    except OSError as exc:
        logger.warning("Recording store: %s could not be listed (%s); it is skipped this time", directory, exc)
        return []


def _unlink_all(paths: Iterable[str]) -> None:
    """Unlink each path in turn. A path already gone is fine; any other ``OSError`` stops the run and is raised."""
    for path in paths:
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass


async def _finish_cancelled(call: asyncio.Future[Any]) -> None:
    """Wait for an I/O call whose caller was cancelled: a thread cannot be stopped."""
    while not call.done():
        try:
            await asyncio.wait((call,))
        except asyncio.CancelledError:
            pass  # cancelled again: keep waiting; the caller re-raises the first cancellation
    if not call.cancelled() and call.exception() is not None:
        logger.warning("Recording store: a call failed after its caller was cancelled: %r", call.exception())


class FilesystemRecordingStore:
    """The recordings under ``root``, one directory per lesson (see the module docstring)."""

    def __init__(self, root: str | os.PathLike[str], *, clock: Callable[[], float] = time.time) -> None:
        layout = _RecordingLayout(Path(os.path.abspath(root)))
        self._files = _RecordingFiles(layout, clock)
        self._recovery = _RecordingRecovery(layout, self._files)
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix=IO_THREAD_PREFIX)

    def close(self) -> None:
        """Stop the I/O thread once its queued work is done. Idempotent; never blocks or raises."""
        self._executor.shutdown(wait=False)

    async def reserve(self, *, lesson_id: str, kind: str) -> Reservation:
        """Reserve ``<root>/<lesson_id>/<recording_id>.wav`` (nothing is created at the path itself)."""
        return await self._run(self._files.reserve, lesson_id, kind)

    async def commit(
        self,
        reservation: Reservation,
        *,
        round: int | None,
        beat: str | None,
        agent_id: str,
        callsign: str,
        label: str,
        timeline_id: str | None,
        source: dict[str, Any] | None,
    ) -> RecordingMeta:
        """Write the sidecar for a reserved WAV that a worker finished; ``RecordingMissing`` if it did not.

        ``timeline_id`` has no default: a caller that forgot it would store ``None``, and the lesson would read
        as "crew not attributed". ``ValueError`` for a reservation that is spent, foreign or marked for discard.
        """
        return await self._run(
            self._files.commit, reservation, round, beat, agent_id, callsign, label, timeline_id, source
        )

    async def discard_uncommitted(self, reservation: Reservation) -> DiscardOutcome:
        """Remove what is at the reserved path, only if it has no sidecar.

        ``"committed"``: a sidecar exists, so nothing is removed (a committed recording is never discarded).
        ``"discarded"``: the ``.part`` and the file are gone. ``"discard_pending"``: a file would not go (a
        Windows lock), so ``<recording_id>.discard`` marks the capture: ``commit`` refuses it, no reconcile
        adopts it, and the next list or reconcile finishes the removal. The marker is created under its final
        name, so one that exists but was not fully written still holds the discard. If no marker can be created
        at all (the double fault), the error is logged at ERROR and propagates, the capture stays and may be
        adopted after a restart, and the beat is not recorded.
        """
        return await self._run(self._files.discard, reservation)

    async def list_recordings(
        self, *, lesson_id: str | None = None, agent_id: str | None = None
    ) -> list[RecordingMeta]:
        """Every sidecar that reads (removed ones included), newest first. Finishes pending unlinks and discards."""
        return await self._run(self._files.list_recordings, lesson_id, agent_id)

    async def audio_path(self, recording_id: str) -> Path:
        """The WAV's path, or ``RecordingRemoved`` / ``RecordingNotFound``."""
        return await self._run(self._files.audio_path, recording_id)

    async def audio_size(self, recording_id: str) -> int:
        """The WAV's size in bytes, with the errors of ``audio_path``."""
        return await self._run(self._files.audio_size, recording_id)

    async def remove_by_captain(self, recording_id: str, *, at: float | datetime) -> RemoveOutcome:
        """Tombstone the sidecar, then unlink the WAV. Only the Captain's route calls this.

        ``at`` is epoch seconds or a datetime (a naive one is local time), stored as UTC.
        """
        return await self._run(self._files.remove, recording_id, at)

    async def reconcile(self) -> ReconcileReport:
        """Adopt orphans, remove partial files, finish pending unlinks and discards, report missing files."""
        return await self._run(self._recovery.reconcile)

    async def total_bytes(self) -> int:
        """The size of every WAV file on disk under the root."""
        return await self._run(self._files.total_bytes)

    async def write_lesson(self, lesson_id: str, data: dict[str, Any]) -> None:
        """Write ``<root>/<lesson_id>/lesson.json`` atomically (the previous one survives a failure)."""
        await self._run(self._files.write_lesson, lesson_id, data)

    async def read_lessons(self, *, agent_id: str | None = None) -> list[dict[str, Any] | LessonProblem]:
        """Every ``lesson.json`` (oldest first); one that does not parse comes back as a ``LessonProblem``."""
        return await self._run(self._files.read_lessons, agent_id)

    async def _run(self, fn: Callable[..., _T], *args: Any) -> _T:
        call = asyncio.get_running_loop().run_in_executor(self._executor, fn, *args)
        try:
            return await asyncio.shield(call)
        except asyncio.CancelledError:
            await _finish_cancelled(call)
            raise


class _RecordingLayout:
    """Where each file of a recording lives under the root, and how its sidecar and discard marker are written."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def lesson_dir(self, lesson_id: str) -> str:
        return os.path.join(str(self._root), lesson_id)

    def wav(self, lesson_id: str, recording_id: str) -> str:
        return os.path.join(self.lesson_dir(lesson_id), recording_id + ".wav")

    def sidecar(self, lesson_id: str, recording_id: str) -> str:
        return os.path.join(self.lesson_dir(lesson_id), recording_id + ".json")

    def discard_marker(self, lesson_id: str, recording_id: str) -> str:
        return os.path.join(self.lesson_dir(lesson_id), recording_id + ".discard")

    def discard_paths(self, lesson_id: str, recording_id: str) -> list[str]:
        """The files a discard removes, in the order it removes them: the ``.part``, the WAV, then the marker."""
        wav = self.wav(lesson_id, recording_id)
        return [wav + ".part", wav, self.discard_marker(lesson_id, recording_id)]

    def inside_root(self, path: str | os.PathLike[str]) -> bool:
        root = os.path.normcase(os.path.realpath(self._root))
        target = os.path.normcase(os.path.realpath(path))
        try:
            return os.path.commonpath([root, target]) == root
        except ValueError:  # another drive
            return False

    def lesson_dirs(self) -> list[tuple[str, str]]:
        """``(lesson_id, path)`` of each lesson directory that really lies inside the root."""
        try:
            entries = list(os.scandir(self._root))
        except FileNotFoundError:
            return []
        found = []
        for entry in entries:
            if not LESSON_ID_RE.fullmatch(entry.name) or not entry.is_dir():
                continue
            if not self.inside_root(entry.path):
                logger.warning("Recording store: %s resolves outside the root and is ignored", entry.path)
                continue
            found.append((entry.name, entry.path))
        return sorted(found)

    def locate(self, recording_id: str) -> str | None:
        for lesson_id, directory in self.lesson_dirs():
            if os.path.isfile(os.path.join(directory, recording_id + ".json")):
                return lesson_id
        return None

    def write_sidecar(self, meta: RecordingMeta) -> None:
        payload = {"format": RECORDING_FORMAT, "v": RECORDING_FORMAT_VERSION, **meta.as_dict()}
        _write_json_atomic(self.sidecar(meta.lesson_id, meta.recording_id), payload)

    def read_sidecar(self, lesson_id: str, recording_id: str) -> RecordingMeta:
        with open(self.sidecar(lesson_id, recording_id), encoding="utf-8") as handle:
            meta = RecordingMeta.from_dict(json.load(handle))
        if meta.recording_id != recording_id or meta.lesson_id != lesson_id:
            raise ValueError("the sidecar names a different recording")
        return meta

    def write_discard_marker(self, lesson_id: str, recording_id: str, requested_at: str) -> None:
        """Mark a capture as discarded; only the marker's existence counts, its content names it.

        The marker is created under its final name, so a write that fails part way still leaves a marker.
        """
        payload = {"recording_id": recording_id, "requested_at": requested_at}
        text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
        # Existence is the intent, and a rename would open a window.
        with open(self.discard_marker(lesson_id, recording_id), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            with contextlib.suppress(OSError):
                os.fsync(handle.fileno())


class _RecordingFiles:
    """The store's synchronous operations, each run whole on its I/O thread, and the reservations still open."""

    def __init__(self, layout: _RecordingLayout, clock: Callable[[], float]) -> None:
        self._layout = layout
        self._clock = clock
        # Reserved and not yet committed or discarded. Touched only on the I/O thread.
        self._open: set[str] = set()

    def is_open(self, recording_id: str) -> bool:
        return recording_id in self._open

    def check_reservation(self, reservation: Reservation, *, must_be_open: bool) -> None:
        if not isinstance(reservation, Reservation):
            raise TypeError(f"expected a Reservation, got {type(reservation).__name__}")
        recording_id, lesson_id = reservation.recording_id, reservation.lesson_id
        if (
            not RECORDING_ID_RE.fullmatch(recording_id)
            or not LESSON_ID_RE.fullmatch(lesson_id)
            or reservation.kind not in RECORDING_KINDS
        ):
            raise ValueError("malformed reservation")
        expected = self._layout.wav(lesson_id, recording_id)
        same = os.path.normcase(os.path.realpath(reservation.path)) == os.path.normcase(os.path.realpath(expected))
        if not same or not self._layout.inside_root(expected):
            raise ValueError("the reservation's path is not the reserved path inside the root")
        if must_be_open and recording_id not in self._open:
            raise ValueError("not an open reservation of this store (committed, discarded or foreign)")

    def complete_unlink(self, meta: RecordingMeta) -> tuple[RecordingMeta, bool]:
        """Unlink a tombstoned recording's WAV; ``(meta, True)`` once it is gone."""
        try:
            os.unlink(self._layout.wav(meta.lesson_id, meta.recording_id))
        except FileNotFoundError:
            pass
        except OSError as exc:
            logger.warning(
                "Recording store: %s could not be removed yet (%s); it stays pending_unlink and "
                "is retried at the next list or reconcile",
                meta.recording_id,
                exc,
            )
            return meta, False
        done = dataclasses.replace(meta, pending_unlink=False)
        try:
            self._layout.write_sidecar(done)
        except OSError as exc:
            logger.warning(
                "Recording store: %s is gone but its sidecar still says pending_unlink (%s); "
                "the next list or reconcile clears it",
                meta.recording_id,
                exc,
            )
            return meta, True
        return done, True

    def reserve(self, lesson_id: str, kind: str) -> Reservation:
        if not isinstance(lesson_id, str) or not LESSON_ID_RE.fullmatch(lesson_id):
            raise ValueError(f"not a lesson id: {lesson_id!r}")
        if kind not in RECORDING_KINDS:
            raise ValueError(f"unknown recording kind {kind!r}; expected one of {RECORDING_KINDS}")
        directory = self._layout.lesson_dir(lesson_id)
        os.makedirs(directory, exist_ok=True)
        if not self._layout.inside_root(directory):
            raise ValueError("the lesson directory resolves outside the recordings root")
        for _ in range(_ID_TRIES):
            recording_id = f"rec-{_stamp(self._clock())}-{secrets.token_hex(4)}"
            taken = any(
                os.path.lexists(os.path.join(directory, recording_id + suffix))
                for suffix in (".wav", ".wav.part", ".json", ".json.tmp", ".discard", ".discard.tmp")
            )
            if recording_id in self._open or taken:
                continue
            self._open.add(recording_id)
            return Reservation(recording_id, lesson_id, kind, Path(self._layout.wav(lesson_id, recording_id)))
        raise RuntimeError("could not reserve a unique recording id")

    def commit(
        self,
        reservation: Reservation,
        round_: int | None,
        beat: str | None,
        agent_id: str,
        callsign: str,
        label: str,
        timeline_id: str | None,
        source: dict[str, Any] | None,
    ) -> RecordingMeta:
        self.check_reservation(reservation, must_be_open=True)
        if os.path.lexists(self._layout.discard_marker(reservation.lesson_id, reservation.recording_id)):
            raise ValueError("a discard is pending for this reservation (its marker exists); it is never committed")
        wav = os.fspath(reservation.path)
        if not os.path.isfile(wav):
            raise RecordingMissing(f"{reservation.recording_id}: no file at the reserved path")
        rate, channels, frames = _wav_facts(wav)
        digest, size = _hash_file(wav)
        meta = RecordingMeta(
            recording_id=reservation.recording_id,
            lesson_id=reservation.lesson_id,
            round=round_,
            beat=beat,
            kind=reservation.kind,
            agent_id=agent_id,
            callsign=callsign,
            timeline_id=timeline_id,
            label=label,
            created_at=_iso_utc(self._clock()),
            sample_rate=rate,
            channels=channels,
            frames=frames,
            seconds=frames / rate,
            sample_format=SAMPLE_FORMAT,
            bytes=size,
            sha256=digest,
            source=dict(source or {}),
            note=None,
            removed_by_captain_at=None,
            pending_unlink=False,
        )
        # What is written must read back: a sidecar the parser refuses would hide a kept file.
        RecordingMeta.from_dict(
            json.loads(json.dumps({"format": RECORDING_FORMAT, "v": RECORDING_FORMAT_VERSION, **meta.as_dict()}))
        )
        self._layout.write_sidecar(meta)
        self._open.discard(reservation.recording_id)
        return meta

    def discard(self, reservation: Reservation) -> DiscardOutcome:
        self.check_reservation(reservation, must_be_open=False)
        recording_id, lesson_id = reservation.recording_id, reservation.lesson_id
        if os.path.lexists(self._layout.sidecar(lesson_id, recording_id)):
            return "committed"
        try:
            _unlink_all(self._layout.discard_paths(lesson_id, recording_id))
        except OSError as exc:
            # The marker is what keeps this capture from ever being adopted. A marker that exists, even a
            # half-written one, is the intent on disk, so nothing is unlinked. With no marker at all (the double
            # fault) the error propagates before the id leaves the open set, so this run's reconcile leaves the
            # file alone.
            note = ""
            try:
                self._layout.write_discard_marker(lesson_id, recording_id, _iso_utc(self._clock()))
            except OSError as marker_exc:
                if not os.path.lexists(self._layout.discard_marker(lesson_id, recording_id)):
                    logger.error(
                        "Recording store: %s/%s could not be discarded (%s) and no discard marker could be "
                        "created (%s); it may be adopted as a kept recording after a restart",
                        lesson_id,
                        recording_id,
                        exc,
                        marker_exc,
                    )
                    raise
                note = f"; writing its marker was interrupted ({marker_exc}) but the marker exists"
            self._open.discard(recording_id)
            logger.warning(
                "Recording store: %s/%s could not be discarded now (%s)%s; a discard marker holds it and the "
                "next list or reconcile finishes the removal",
                lesson_id,
                recording_id,
                exc,
                note,
            )
            return "discard_pending"
        self._open.discard(recording_id)
        return "discarded"

    def finish_discard(self, lesson_id: str, recording_id: str) -> bool:
        """Remove a discarded capture's files, then its marker; True once nothing of it is left.

        A sidecar beside the marker means the recording was committed, so the marker is stale: only the
        marker is removed, never the audio.
        """
        layout = self._layout
        paths = layout.discard_paths(lesson_id, recording_id)
        if os.path.lexists(layout.sidecar(lesson_id, recording_id)):
            logger.warning(
                "Recording store: %s/%s has a discard marker beside its sidecar; the marker is stale and is "
                "removed, and the recording is kept",
                lesson_id,
                recording_id,
            )
            paths = [layout.discard_marker(lesson_id, recording_id)]
        try:
            _unlink_all(paths)
        except OSError as exc:
            logger.warning(
                "Recording store: the discard of %s/%s could not be finished now (%s); it stays pending and "
                "the next list or reconcile retries it",
                lesson_id,
                recording_id,
                exc,
            )
            return False
        return True

    def list_recordings(self, lesson_id: str | None, agent_id: str | None) -> list[RecordingMeta]:
        if lesson_id is not None and not (isinstance(lesson_id, str) and LESSON_ID_RE.fullmatch(lesson_id)):
            return []
        found: list[RecordingMeta] = []
        for lid, directory in self._layout.lesson_dirs():
            if lesson_id is not None and lid != lesson_id:
                continue
            for name in _names(directory):
                marker = _DISCARD_MARKER_RE.fullmatch(name)
                if marker is not None:
                    self.finish_discard(lid, marker["rid"])
                    continue
                matched = _SIDECAR_NAME_RE.fullmatch(name)
                if matched is None:
                    continue
                try:
                    meta = self._layout.read_sidecar(lid, matched["rid"])
                except (OSError, ValueError) as exc:
                    logger.warning(
                        "Recording store: sidecar %s/%s is unreadable (%s); it is left alone", lid, name, exc
                    )
                    continue
                if meta.removed_by_captain_at is not None and meta.pending_unlink:
                    meta, _ = self.complete_unlink(meta)
                if agent_id is None or meta.agent_id == agent_id:
                    found.append(meta)
        found.sort(key=lambda m: (m.created_at, m.recording_id), reverse=True)
        return found

    def audio_path(self, recording_id: str) -> Path:
        if not isinstance(recording_id, str) or not RECORDING_ID_RE.fullmatch(recording_id):
            raise RecordingNotFound(f"not a recording id: {recording_id!r}")
        lesson_id = self._layout.locate(recording_id)
        if lesson_id is None:
            raise RecordingNotFound(recording_id)
        try:
            meta = self._layout.read_sidecar(lesson_id, recording_id)
        except (OSError, ValueError) as exc:
            raise RecordingNotFound(f"{recording_id}: its sidecar is unreadable ({exc})") from exc
        if meta.removed_by_captain_at is not None:
            raise RecordingRemoved(recording_id)
        wav = self._layout.wav(lesson_id, recording_id)
        if not os.path.isfile(wav):
            raise RecordingNotFound(f"{recording_id}: its audio file is missing")
        return Path(wav)

    def audio_size(self, recording_id: str) -> int:
        path = self.audio_path(recording_id)
        try:
            return os.path.getsize(path)
        except OSError as exc:
            raise RecordingNotFound(f"{recording_id}: its audio file cannot be read ({exc})") from exc

    def remove(self, recording_id: str, at: float | datetime) -> RemoveOutcome:
        removed_at = _iso_utc(at)
        if not isinstance(recording_id, str) or not RECORDING_ID_RE.fullmatch(recording_id):
            return "not_found"
        lesson_id = self._layout.locate(recording_id)
        if lesson_id is None:
            return "not_found"
        try:
            meta = self._layout.read_sidecar(lesson_id, recording_id)
        except (OSError, ValueError) as exc:
            logger.warning("Recording store: %s cannot be removed, its sidecar is unreadable (%s)", recording_id, exc)
            return "not_found"
        if meta.removed_by_captain_at is None:
            meta = dataclasses.replace(meta, removed_by_captain_at=removed_at, pending_unlink=True)
            self._layout.write_sidecar(meta)  # the tombstone, before anything is unlinked; a failure stops here
        elif not meta.pending_unlink:
            return "already_removed"
        _, done = self.complete_unlink(meta)
        return "removed" if done else "pending_unlink"

    def total_bytes(self) -> int:
        total = 0
        for _, directory in self._layout.lesson_dirs():
            for name in _names(directory):
                if _WAV_NAME_RE.fullmatch(name):
                    try:
                        total += os.path.getsize(os.path.join(directory, name))
                    except OSError:
                        continue
        return total

    def write_lesson(self, lesson_id: str, data: dict[str, Any]) -> None:
        if not isinstance(lesson_id, str) or not LESSON_ID_RE.fullmatch(lesson_id):
            raise ValueError(f"not a lesson id: {lesson_id!r}")
        if not isinstance(data, dict):
            raise TypeError(f"a lesson record is a dict, got {type(data).__name__}")
        directory = self._layout.lesson_dir(lesson_id)
        os.makedirs(directory, exist_ok=True)
        if not self._layout.inside_root(directory):
            raise ValueError("the lesson directory resolves outside the recordings root")
        _write_json_atomic(os.path.join(directory, LESSON_FILE), data)

    def read_lessons(self, agent_id: str | None) -> list[dict[str, Any] | LessonProblem]:
        found: list[dict[str, Any] | LessonProblem] = []
        for lesson_id, directory in self._layout.lesson_dirs():
            path = os.path.join(directory, LESSON_FILE)
            if not os.path.lexists(path):
                continue
            try:
                with open(path, encoding="utf-8") as handle:
                    data = json.load(handle)
            except (OSError, ValueError) as exc:
                found.append(LessonProblem(lesson_id, f"unreadable: {type(exc).__name__}: {exc}"[:300]))
                logger.warning(
                    "Recording store: %s/%s does not parse (%s); it is reported, not skipped",
                    lesson_id,
                    LESSON_FILE,
                    exc,
                )
                continue
            if not isinstance(data, dict):
                found.append(LessonProblem(lesson_id, f"not a JSON object: {type(data).__name__}"))
                logger.warning(
                    "Recording store: %s/%s is not a JSON object; it is reported, not skipped", lesson_id, LESSON_FILE
                )
                continue
            if agent_id is None or data.get("agent_id") == agent_id:
                found.append(data)
        return found


class _RecordingRecovery:
    """What ``reconcile`` sweeps up: WAVs no sidecar names, partial files, and what a lock held back."""

    def __init__(self, layout: _RecordingLayout, files: _RecordingFiles) -> None:
        self._layout = layout
        self._files = files

    def reconcile(self) -> ReconcileReport:
        # One list per ReconcileReport field, filled under that field's own name.
        found: dict[str, list[str]] = {field.name: [] for field in dataclasses.fields(ReconcileReport)}
        for lesson_id, directory in self._layout.lesson_dirs():
            names = _names(directory)
            marked = {m["rid"] for m in map(_DISCARD_MARKER_RE.fullmatch, names) if m}
            for recording_id in sorted(marked):
                if self._files.finish_discard(lesson_id, recording_id):
                    found["partials_removed"].append(f"{lesson_id}/{recording_id}.discard")
            found["partials_removed"].extend(self.remove_partials(lesson_id, directory, names))
            recording_ids = {
                m["rid"] for m in (_WAV_NAME_RE.fullmatch(n) or _SIDECAR_NAME_RE.fullmatch(n) for n in names) if m
            }
            for recording_id in sorted(recording_ids):
                if self._files.is_open(recording_id):
                    continue
                reported = self.reconcile_recording(lesson_id, recording_id, marked)
                if reported:
                    found[reported].append(recording_id)
        return ReconcileReport(**{name: tuple(items) for name, items in found.items()})

    def remove_partials(self, lesson_id: str, directory: str, names: list[str]) -> list[str]:
        """Remove the partial files among ``names`` but an open reservation's; ``<lesson_id>/<name>`` of each."""
        removed: list[str] = []
        for name in names:
            partial = _PARTIAL_NAME_RE.fullmatch(name)
            if partial is None or (partial["rid"] and self._files.is_open(partial["rid"])):
                continue
            try:
                os.unlink(os.path.join(directory, name))
            except FileNotFoundError:
                continue
            except OSError as exc:
                logger.warning("Recording store: partial file %s/%s could not be removed (%s)", lesson_id, name, exc)
                continue
            removed.append(f"{lesson_id}/{name}")
            logger.warning("Recording store: removed partial file %s/%s (an unfinished write)", lesson_id, name)
        return removed

    def reconcile_recording(
        self, lesson_id: str, recording_id: str, marked: set[str]
    ) -> Literal["adopted", "unlinks_completed", "missing_unexplained", ""]:
        """Settle one recording id; the ``ReconcileReport`` field it is reported under, or ``""`` when it is not.

        A WAV whose id is in ``marked`` (a discard is pending for it) is never adopted.
        """
        layout = self._layout
        has_wav = os.path.isfile(layout.wav(lesson_id, recording_id))
        if not os.path.isfile(layout.sidecar(lesson_id, recording_id)):
            if has_wav and recording_id not in marked and self.adopt(lesson_id, recording_id):
                return "adopted"
            return ""
        try:
            meta = layout.read_sidecar(lesson_id, recording_id)
        except (OSError, ValueError) as exc:
            logger.warning(
                "Recording store: sidecar of %s/%s is unreadable (%s); its audio is left alone",
                lesson_id,
                recording_id,
                exc,
            )
            return ""
        if meta.removed_by_captain_at is None:
            if has_wav:
                return ""
            logger.warning(
                "Recording store: %s has a sidecar but no audio file and no tombstone; nothing is reconstructed",
                recording_id,
            )
            return "missing_unexplained"
        if has_wav or meta.pending_unlink:
            _, done = self._files.complete_unlink(dataclasses.replace(meta, pending_unlink=True))
            if done:
                return "unlinks_completed"
        return ""

    def adopt(self, lesson_id: str, recording_id: str) -> bool:
        """Give a WAV that has no sidecar one, so it is kept and the Captain can see it."""
        wav = self._layout.wav(lesson_id, recording_id)
        try:
            rate, channels, frames = _wav_facts(wav)
            digest, size = _hash_file(wav)
            meta = RecordingMeta(
                recording_id=recording_id,
                lesson_id=lesson_id,
                round=None,
                beat=None,
                kind=None,
                agent_id=None,
                callsign=None,
                timeline_id=None,
                label=None,
                created_at=_iso_utc(os.path.getmtime(wav)),
                sample_rate=rate,
                channels=channels,
                frames=frames,
                seconds=frames / rate,
                sample_format=SAMPLE_FORMAT,
                bytes=size,
                sha256=digest,
                source={},
                note="kept; its beat did not complete",
                removed_by_captain_at=None,
                pending_unlink=False,
            )
            self._layout.write_sidecar(meta)
        except (RecordingMissing, OSError) as exc:
            logger.warning(
                "Recording store: %s/%s has no sidecar and could not be adopted (%s); it is left alone",
                lesson_id,
                recording_id,
                exc,
            )
            return False
        logger.warning(
            "Recording store: adopted %s/%s, a recording whose beat did not complete", lesson_id, recording_id
        )
        return True
