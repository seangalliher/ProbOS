"""AD-1378 S2 (L2): the recording store and each lesson's durable record (S2 contract sections 3 D7-D9, D21 and 7).

WAV fixtures are built here with ``wave``. Every test runs in ``tmp_path`` with an
injected clock. The locked-file tests keep a real handle open: Windows refuses to
delete a file that is open, and that refusal is what ``pending_unlink`` answers, and
what makes a discard leave its ``<recording_id>.discard`` marker (revision 2a, A4). The marker is
created under its final name (revision 2b, A7), so a failed rename can never leave a capture unmarked.
"""

from __future__ import annotations

import ast
import asyncio
import dataclasses
import errno
import hashlib
import inspect
import json
import logging
import os
import re
import subprocess
import sys
import threading
import wave
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from probos.audio import recordings as recordings_module
from probos.audio.recordings import (
    IO_THREAD_PREFIX,
    FilesystemRecordingStore,
    LessonProblem,
    ReconcileReport,
    RecordingMeta,
    RecordingMissing,
    RecordingNotFound,
    RecordingRemoved,
    RecordingStore,
)

LESSON = "lesson-20261129T180000Z-0123abcd"
LESSON_B = "lesson-20261130T180000Z-89abcdef"
LESSON_C = "lesson-20261201T180000Z-aaaaaaaa"
LESSON_D = "lesson-20261202T180000Z-bbbbbbbb"
T0 = 1_700_000_000.0  # 2023-11-14T22:13:20Z
COMMIT = {
    "round": 1,
    "beat": "phrase",
    "agent_id": "agent-ezri",
    "callsign": "Ezri",
    "label": "The Captain's violin",
    "timeline_id": "timeline-aaaa",
    "source": None,
}


class _Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> float:
        return self.now


def _io_threads() -> list[threading.Thread]:
    return [t for t in threading.enumerate() if t.name.startswith(IO_THREAD_PREFIX)]


@pytest.fixture
def clock() -> _Clock:
    return _Clock()


@pytest.fixture
def root(tmp_path: Path) -> Path:
    return tmp_path / "lesson-recordings"


@pytest.fixture
def store(root: Path, clock: _Clock):
    created = FilesystemRecordingStore(root, clock=clock)
    yield created
    created.close()
    for thread in _io_threads():
        thread.join(timeout=5)
    assert not _io_threads(), "the recording store left its I/O thread running"


def _write_wav(path: Path, *, frames: int = 480, rate: int = 48_000, channels: int = 1, width: int = 3) -> None:
    with wave.open(os.fspath(path), "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(width)
        writer.setframerate(rate)
        writer.writeframes(bytes(range(width)) * (frames * channels))


async def _record(
    store: FilesystemRecordingStore,
    lesson_id: str = LESSON,
    *,
    kind: str = "captain_instrument",
    beat: str = "phrase",
    agent_id: str = "agent-ezri",
    frames: int = 480,
    channels: int = 1,
    rate: int = 48_000,
) -> RecordingMeta:
    reservation = await store.reserve(lesson_id=lesson_id, kind=kind)
    _write_wav(reservation.path, frames=frames, channels=channels, rate=rate)
    return await store.commit(
        reservation,
        round=1,
        beat=beat,
        agent_id=agent_id,
        callsign="Ezri",
        label="The Captain's violin",
        source={"input_label": "Analog (1+2)", "channel": 0},
        timeline_id="timeline-aaaa",
    )


def _wav_of(root: Path, meta: RecordingMeta) -> Path:
    return root / meta.lesson_id / f"{meta.recording_id}.wav"


def _sidecar_of(root: Path, meta: RecordingMeta) -> Path:
    return root / meta.lesson_id / f"{meta.recording_id}.json"


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _warnings(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == recordings_module.logger.name and r.levelno == logging.WARNING]


def _lock(path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Open ``path`` and make sure it cannot be removed while open; return the release."""
    handle = open(path, "rb")  # noqa: SIM115 - the open handle is the point
    real_unlink = os.unlink
    try:
        if sys.platform == "win32":
            # The premise: Windows refuses to replace or delete a file that is open.
            with pytest.raises(PermissionError):
                os.replace(path, str(path) + ".probe")
        else:

            def refuse(target, *args, **kwargs):
                if os.fspath(target) == os.fspath(path):
                    raise PermissionError(errno.EACCES, "locked (simulated off Windows)")
                return real_unlink(target, *args, **kwargs)

            monkeypatch.setattr(os, "unlink", refuse)
    except BaseException:
        handle.close()
        raise

    def release() -> None:
        handle.close()
        monkeypatch.setattr(os, "unlink", real_unlink)

    return release


async def test_reserve_paths_inside_root_and_pattern(store, root, tmp_path):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    assert reservation.path.is_absolute()
    assert reservation.path.parent == root / LESSON
    assert re.fullmatch(r"rec-\d{8}T\d{6}Z-[0-9a-f]{8}\.wav", reservation.path.name)
    assert reservation.path.name == f"{reservation.recording_id}.wav"
    assert reservation.recording_id.startswith("rec-20231114T221320Z-")
    assert reservation.path.parent.is_dir()
    assert not reservation.path.exists()  # the worker creates the file; the store only reserves the name
    assert (reservation.lesson_id, reservation.kind) == (LESSON, "captain_instrument")
    for bad in ("../escape", "..\\escape", LESSON + "/..", "lesson-xyz", LESSON.upper(), "", LESSON + "\n"):
        with pytest.raises(ValueError):
            await store.reserve(lesson_id=bad, kind="agent_synth")
    with pytest.raises(ValueError):
        await store.reserve(lesson_id=LESSON, kind="somebody_else")
    assert [p.name for p in tmp_path.iterdir()] == ["lesson-recordings"]
    assert [p.name for p in root.iterdir()] == [LESSON]


async def test_reserve_never_hands_out_the_same_id_twice(store, monkeypatch):
    tokens = iter(["aaaaaaaa", "aaaaaaaa", "bbbbbbbb"])
    monkeypatch.setattr(recordings_module.secrets, "token_hex", lambda nbytes: next(tokens))
    first = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    second = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    assert first.recording_id.endswith("-aaaaaaaa")
    assert second.recording_id.endswith("-bbbbbbbb")


async def test_commit_writes_sidecar_with_sha256(store, root, clock):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path, frames=900_000)  # 2.7 MB: more than two 1-MiB hash blocks
    clock.now = T0 + 5
    meta = await store.commit(
        reservation,
        round=2,
        beat="attempt",
        agent_id="agent-ezri",
        callsign="Ezri",
        label="The Captain's violin",
        source={"input_label": "Analog (1+2)", "channel": 0},
        timeline_id="timeline-aaaa",
    )
    audio = reservation.path.read_bytes()
    assert len(audio) > 2 * (1 << 20)
    sidecar = _read_json(root / LESSON / f"{reservation.recording_id}.json")
    assert sidecar == {
        "format": "probos.audio.recording",
        "v": 1,
        "recording_id": reservation.recording_id,
        "lesson_id": LESSON,
        "round": 2,
        "beat": "attempt",
        "kind": "captain_instrument",
        "agent_id": "agent-ezri",
        "callsign": "Ezri",
        "timeline_id": "timeline-aaaa",
        "label": "The Captain's violin",
        "created_at": "2023-11-14T22:13:25Z",
        "sample_rate": 48_000,
        "channels": 1,
        "frames": 900_000,
        "seconds": 18.75,
        "sample_format": "pcm_s24le",
        "bytes": len(audio),
        "sha256": hashlib.sha256(audio).hexdigest(),
        "source": {"input_label": "Analog (1+2)", "channel": 0},
        "note": None,
        "removed_by_captain_at": None,
        "pending_unlink": False,
    }
    assert RecordingMeta.from_dict(sidecar) == meta
    assert not (root / LESSON / f"{reservation.recording_id}.json.tmp").exists()
    assert await store.list_recordings() == [meta]
    synth = await _record(store, kind="agent_synth", beat="attempt", channels=2, rate=44_100, frames=1000)
    assert (synth.kind, synth.channels, synth.sample_rate, synth.frames) == ("agent_synth", 2, 44_100, 1000)


async def test_commit_refuses_missing_or_invalid_wav(store, root):
    def sixteen_bit(path: Path) -> None:
        _write_wav(path, width=2)

    def no_frames(path: Path) -> None:
        _write_wav(path, frames=0)

    cases = {
        "absent": None,
        "not a wav": b"this is not a wav file",
        "empty file": b"",
        "truncated header": b"RIFF\x24\x00\x00\x00WAVEfmt ",
        "16-bit wav": sixteen_bit,
        "no frames": no_frames,
    }
    for name, content in cases.items():
        reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
        if callable(content):
            content(reservation.path)
        elif content is not None:
            reservation.path.write_bytes(content)
        with pytest.raises(RecordingMissing):
            await store.commit(reservation, **COMMIT)
        assert not (root / LESSON / f"{reservation.recording_id}.json").exists(), name
        assert await store.discard_uncommitted(reservation) == "discarded", name
        assert not reservation.path.exists(), name


async def test_commit_refuses_a_forged_foreign_or_spent_reservation(store, root, tmp_path, clock):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    outside = tmp_path / "outside.wav"
    _write_wav(outside)
    with pytest.raises(ValueError):
        await store.commit(dataclasses.replace(reservation, path=outside), **COMMIT)
    with pytest.raises(ValueError):
        await store.commit(dataclasses.replace(reservation, recording_id="rec-1"), **COMMIT)
    with pytest.raises(TypeError):
        await store.commit({"path": str(reservation.path)}, **COMMIT)  # type: ignore[arg-type]
    other = FilesystemRecordingStore(root, clock=clock)
    try:
        with pytest.raises(ValueError):  # reserved by another store: this one never opened it
            await other.commit(reservation, **COMMIT)
    finally:
        other.close()
    assert not list(root.glob("*/*.json"))
    meta = await store.commit(reservation, **COMMIT)
    with pytest.raises(ValueError):  # already committed
        await store.commit(reservation, **COMMIT)
    discarded = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(discarded.path)
    assert await store.discard_uncommitted(discarded) == "discarded"
    _write_wav(discarded.path)
    with pytest.raises(ValueError):  # discarded
        await store.commit(discarded, **COMMIT)
    assert [m.recording_id for m in await store.list_recordings()] == [meta.recording_id]


async def test_tombstone_written_before_unlink(store, root, monkeypatch):
    meta = await _record(store)
    wav, sidecar = _wav_of(root, meta), _sidecar_of(root, meta)
    audio = wav.read_bytes()
    seen: list[dict] = []
    real_unlink = os.unlink

    def spy(target, *args, **kwargs):
        if os.path.normcase(os.fspath(target)) == os.path.normcase(os.fspath(wav)):
            seen.append(_read_json(sidecar))
        return real_unlink(target, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", spy)
    monkeypatch.setattr(os, "remove", spy)
    assert await store.remove_by_captain(meta.recording_id, at=T0 + 500) == "removed"
    monkeypatch.undo()
    assert len(seen) == 1
    assert seen[0]["removed_by_captain_at"] == "2023-11-14T22:21:40Z"  # the tombstone was already on disk
    assert seen[0]["pending_unlink"] is True
    final = _read_json(sidecar)
    assert final["removed_by_captain_at"] == "2023-11-14T22:21:40Z"
    assert final["pending_unlink"] is False
    assert (final["sha256"], final["bytes"], final["seconds"]) == (
        hashlib.sha256(audio).hexdigest(),
        len(audio),
        meta.seconds,
    )
    assert not wav.exists()


async def test_locked_file_is_pending_unlink_then_completed(store, root, monkeypatch):
    meta = await _record(store)
    wav, sidecar = _wav_of(root, meta), _sidecar_of(root, meta)
    release = _lock(wav, monkeypatch)
    try:
        assert await store.remove_by_captain(meta.recording_id, at=T0 + 60) == "pending_unlink"
        assert wav.exists()
        tombstone = _read_json(sidecar)
        assert (tombstone["removed_by_captain_at"], tombstone["pending_unlink"]) == ("2023-11-14T22:14:20Z", True)
        (still,) = await store.list_recordings()  # still locked: the list retries and stays pending
        assert (still.pending_unlink, wav.exists()) == (True, True)
        assert await store.remove_by_captain(meta.recording_id, at=T0 + 90) == "pending_unlink"
    finally:
        release()
    (done,) = await store.list_recordings()  # released: the next list completes the unlink
    assert not wav.exists()
    assert done.pending_unlink is False
    assert done.removed_by_captain_at == "2023-11-14T22:14:20Z"  # the first word stands
    assert _read_json(sidecar)["pending_unlink"] is False
    assert await store.remove_by_captain(meta.recording_id, at=T0 + 120) == "already_removed"


async def test_reconcile_finishes_an_unlink_the_crash_interrupted(store, root):
    meta = await _record(store)
    wav, sidecar = _wav_of(root, meta), _sidecar_of(root, meta)
    interrupted = {**_read_json(sidecar), "removed_by_captain_at": "2023-11-14T22:30:00Z", "pending_unlink": True}
    sidecar.write_text(json.dumps(interrupted), encoding="utf-8")  # the tombstone landed; the crash came before the unlink
    report = await store.reconcile()
    assert report.unlinks_completed == (meta.recording_id,)
    assert not wav.exists()
    assert _read_json(sidecar)["pending_unlink"] is False
    assert _read_json(sidecar)["removed_by_captain_at"] == "2023-11-14T22:30:00Z"
    sidecar.write_text(json.dumps({**interrupted, "pending_unlink": True}), encoding="utf-8")  # unlinked, flag write lost
    assert (await store.reconcile()).unlinks_completed == (meta.recording_id,)
    assert _read_json(sidecar)["pending_unlink"] is False
    assert await store.reconcile() == ReconcileReport()


async def test_discard_only_without_sidecar(store, root):
    loose = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    _write_wav(loose.path)
    partial = Path(str(loose.path) + ".part")
    partial.write_bytes(b"half a wav")
    assert await store.discard_uncommitted(loose) == "discarded"
    assert not loose.path.exists()
    assert not partial.exists()
    untouched = await store.reserve(lesson_id=LESSON, kind="agent_synth")  # the worker never wrote anything
    assert await store.discard_uncommitted(untouched) == "discarded"
    committed = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(committed.path)
    meta = await store.commit(committed, **COMMIT)
    audio = committed.path.read_bytes()
    assert await store.discard_uncommitted(committed) == "committed"  # a committed recording is never discarded
    assert committed.path.read_bytes() == audio
    assert _sidecar_of(root, meta).exists()


async def test_discard_that_cannot_remove_a_locked_file_says_so_and_keeps_it(store, root, monkeypatch):
    reservation = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    release = _lock(reservation.path, monkeypatch)
    try:
        assert await store.discard_uncommitted(reservation) == "discard_pending"
        assert reservation.path.exists()
        assert marker.exists()
    finally:
        release()
    assert await store.discard_uncommitted(reservation) == "discarded"
    assert not reservation.path.exists()
    assert not marker.exists()  # a repeat that succeeds takes the marker with the file


async def test_locked_discard_is_completed_never_adopted(store, root, clock, caplog, monkeypatch):
    """Z48 (revision 2a, A4): a capture the Captain muted or declined must never become a kept recording."""
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    release = _lock(reservation.path, monkeypatch)
    restarted = FilesystemRecordingStore(root, clock=clock)  # a later run: nothing in memory, only the files
    try:
        with caplog.at_level("WARNING", logger=recordings_module.logger.name):
            assert await store.discard_uncommitted(reservation) == "discard_pending"
        assert len(_warnings(caplog)) == 1  # one warning for the discard, not one per file
        assert reservation.path.exists()
        assert _read_json(marker)["recording_id"] == reservation.recording_id
        assert "2023-11-14T22:13:20Z" in marker.read_text(encoding="utf-8")  # the marker names the id and the time
        assert await restarted.reconcile() == ReconcileReport()  # locked: neither adopted nor removed
        assert await restarted.list_recordings() == []
        assert reservation.path.exists() and marker.exists()
        assert not list(root.glob("*/*.json"))  # no sidecar: it was never a recording
        release()
        assert await restarted.reconcile() == ReconcileReport(
            partials_removed=(f"{LESSON}/{reservation.recording_id}.discard",)
        )
        assert list((root / LESSON).iterdir()) == []  # the file and the marker are both gone, and nothing was adopted
        assert await restarted.list_recordings() == []
        assert await restarted.reconcile() == ReconcileReport()
    finally:
        release()
        restarted.close()


async def test_discard_answers_committed_when_a_sidecar_exists_and_removes_nothing(store, root):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    meta = await store.commit(reservation, **COMMIT)
    audio, sidecar = reservation.path.read_bytes(), _sidecar_of(root, meta).read_bytes()
    stray = Path(str(reservation.path) + ".part")
    stray.write_bytes(b"not a part of anything")
    assert await store.discard_uncommitted(reservation) == "committed"
    assert reservation.path.read_bytes() == audio
    assert _sidecar_of(root, meta).read_bytes() == sidecar
    assert stray.read_bytes() == b"not a part of anything"  # nothing at all is removed
    kept_names = [reservation.path.name, stray.name, _sidecar_of(root, meta).name]
    assert sorted(p.name for p in (root / LESSON).iterdir()) == sorted(kept_names)
    assert await store.list_recordings() == [meta]


async def test_discard_answers_discarded_when_the_files_are_gone(store, root):
    nothing = await store.reserve(lesson_id=LESSON, kind="agent_synth")  # the worker never wrote anything
    assert await store.discard_uncommitted(nothing) == "discarded"
    both = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    _write_wav(both.path)
    part = Path(str(both.path) + ".part")
    part.write_bytes(b"half a wav")
    assert await store.discard_uncommitted(both) == "discarded"
    assert not both.path.exists() and not part.exists()
    assert await store.discard_uncommitted(both) == "discarded"  # and again: nothing is left to remove
    assert list((root / LESSON).iterdir()) == []  # a discard that finished leaves no marker


class _WriteFails:
    """A real file handle whose ``write`` raises: the file exists, and nothing of the payload reached it."""

    def __init__(self, handle) -> None:
        self._handle = handle

    def __enter__(self) -> _WriteFails:
        return self

    def __exit__(self, *exc_info) -> bool:
        self._handle.close()
        return False

    def write(self, text: str) -> int:
        raise OSError(errno.ENOSPC, "disk full (simulated)")

    def __getattr__(self, name: str):
        return getattr(self._handle, name)


def _break_marker_open(monkeypatch: pytest.MonkeyPatch, *, create: bool) -> None:
    """Make creating a ``.discard`` marker fail (``create``), or its first write; every other ``open`` is real."""
    real_open = open

    def broken(path, *args, **kwargs):
        if not os.fspath(path).endswith(".discard"):
            return real_open(path, *args, **kwargs)
        if create:
            raise OSError(errno.ENOSPC, "disk full (simulated)")
        return _WriteFails(real_open(path, *args, **kwargs))

    monkeypatch.setattr(recordings_module, "open", broken, raising=False)


def _hold_natively(path: Path) -> Callable[[], None]:
    """Open ``path`` with a native handle that shares nothing (Windows only); return the release."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    generic_read, open_existing, normal = 0x80000000, 3, 0x80
    handle = kernel32.CreateFileW(os.fspath(path), generic_read, 0, None, open_existing, normal, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    released = False

    def release() -> None:
        nonlocal released
        if not released:
            released = True
            kernel32.CloseHandle(handle)

    with pytest.raises(PermissionError):  # the premise: nothing else can delete, replace or open it now
        os.unlink(path)
    with pytest.raises(PermissionError):
        open(path, "rb").close()
    return release


async def test_a_marker_whose_rename_would_fail_is_still_a_marker(store, root, clock, monkeypatch):
    """Z49 (revision 2b, K1 F1): the marker is created under its final name, so no rename can leave it unpublished."""
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    real_replace = os.replace

    def refuse_the_marker(src, dst, *args, **kwargs):
        if os.fspath(dst).endswith(".discard"):
            raise PermissionError(errno.EACCES, "held (simulated)")
        return real_replace(src, dst, *args, **kwargs)

    release = _lock(reservation.path, monkeypatch)
    monkeypatch.setattr(os, "replace", refuse_the_marker)
    restarted = FilesystemRecordingStore(root, clock=clock)  # a later run: nothing in memory, only the files
    try:
        assert await store.discard_uncommitted(reservation) == "discard_pending"
        assert marker.exists()
        assert [p.name for p in (root / LESSON).iterdir() if p.name.endswith(".tmp")] == []  # no .discard.tmp either
        report = await restarted.reconcile()
        assert report.adopted == ()
        assert report == ReconcileReport()
        assert not list(root.glob("*/*.json"))  # nothing was kept
        assert reservation.path.exists()
        monkeypatch.setattr(os, "replace", real_replace)
        release()
        assert await restarted.reconcile() == ReconcileReport(
            partials_removed=(f"{LESSON}/{reservation.recording_id}.discard",)
        )
        assert list((root / LESSON).iterdir()) == []  # the file and the marker are gone, and nothing was adopted
    finally:
        monkeypatch.setattr(os, "replace", real_replace)
        release()
        restarted.close()


async def test_an_interrupted_marker_write_leaves_a_marker(store, root, clock, caplog, monkeypatch):
    """Z49: a marker that was created but not fully written still holds the discard; nothing is unlinked."""
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    release = _lock(reservation.path, monkeypatch)
    _break_marker_open(monkeypatch, create=False)
    restarted = FilesystemRecordingStore(root, clock=clock)
    try:
        with caplog.at_level("WARNING", logger=recordings_module.logger.name):
            assert await store.discard_uncommitted(reservation) == "discard_pending"
        assert marker.read_bytes() == b""  # created, and nothing of the payload written
        assert len(_warnings(caplog)) == 1
        assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert reservation.path.exists()
        assert sorted(p.name for p in (root / LESSON).iterdir()) == sorted([reservation.path.name, marker.name])
        assert (await restarted.reconcile()).adopted == ()
        assert not list(root.glob("*/*.json"))
        release()
        assert await restarted.reconcile() == ReconcileReport(
            partials_removed=(f"{LESSON}/{reservation.recording_id}.discard",)
        )
        assert list((root / LESSON).iterdir()) == []
    finally:
        release()
        restarted.close()


async def test_a_marker_whose_fsync_fails_is_still_a_clean_marker(store, root, caplog, monkeypatch):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    release = _lock(reservation.path, monkeypatch)
    real_fsync = os.fsync

    def refuse_fsync(fd):
        raise OSError(errno.EIO, "I/O error (simulated)")

    try:
        monkeypatch.setattr(os, "fsync", refuse_fsync)
        with caplog.at_level("WARNING", logger=recordings_module.logger.name):
            assert await store.discard_uncommitted(reservation) == "discard_pending"
    finally:
        monkeypatch.setattr(os, "fsync", real_fsync)
        release()
    (record,) = _warnings(caplog)
    assert "interrupted" not in record.getMessage()  # the marker was written whole; fsync is only a best effort
    assert _read_json(marker)["recording_id"] == reservation.recording_id


@pytest.mark.skipif(sys.platform != "win32", reason="a native handle that shares nothing is a Windows thing")
async def test_a_wav_held_by_a_native_handle_is_discarded_after_it_is_released(store, root, clock):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    restarted = FilesystemRecordingStore(root, clock=clock)
    release = _hold_natively(reservation.path)
    try:
        assert await store.discard_uncommitted(reservation) == "discard_pending"
        assert marker.exists()
        assert await restarted.reconcile() == ReconcileReport()  # held: neither removed nor adopted
        assert not list(root.glob("*/*.json"))
        release()
        assert await restarted.reconcile() == ReconcileReport(
            partials_removed=(f"{LESSON}/{reservation.recording_id}.discard",)
        )
        assert list((root / LESSON).iterdir()) == []
    finally:
        release()
        restarted.close()


@pytest.mark.skipif(sys.platform != "win32", reason="a native handle that shares nothing is a Windows thing")
async def test_a_marker_held_by_a_native_handle_still_holds_the_discard(store, root, clock, monkeypatch):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    marker.write_text("{}", encoding="utf-8")  # an earlier discard of this capture left it
    release_wav = _lock(reservation.path, monkeypatch)
    release_marker = _hold_natively(marker)
    restarted = FilesystemRecordingStore(root, clock=clock)
    try:
        assert await store.discard_uncommitted(reservation) == "discard_pending"  # the marker cannot be rewritten
        assert (await restarted.reconcile()).adopted == ()
        assert reservation.path.exists() and marker.exists()
        assert not list(root.glob("*/*.json"))
        release_marker()
        release_wav()
        assert await restarted.reconcile() == ReconcileReport(
            partials_removed=(f"{LESSON}/{reservation.recording_id}.discard",)
        )
        assert list((root / LESSON).iterdir()) == []
    finally:
        release_marker()
        release_wav()
        restarted.close()


async def test_the_double_fault_raises_logs_an_error_and_is_adopted_after_a_restart(
    store, root, clock, caplog, monkeypatch
):
    """Z50 (revision 2b, A8): no removal and no marker is a stated limit, and it is loud."""
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    release = _lock(reservation.path, monkeypatch)
    _break_marker_open(monkeypatch, create=True)
    restarted = FilesystemRecordingStore(root, clock=clock)
    try:
        with caplog.at_level("WARNING", logger=recordings_module.logger.name):
            with pytest.raises(OSError) as raised:
                await store.discard_uncommitted(reservation)
        assert raised.value.errno == errno.ENOSPC  # the caller sees it: it must treat the beat as not recorded
        (error,) = [r for r in caplog.records if r.levelno >= logging.ERROR]
        assert error.levelno == logging.ERROR
        assert error.args[:2] == (LESSON, reservation.recording_id)  # the line names the recording (not via the path)
        assert "adopted" in error.getMessage()
        assert not _warnings(caplog)  # the one line is the error: no marker was written and nothing is pending
        assert [p.name for p in (root / LESSON).iterdir()] == [reservation.path.name]  # no marker, no leftover
        assert await store.reconcile() == ReconcileReport()  # still reserved here: this run leaves the file alone
        assert reservation.path.exists() and not list(root.glob("*/*.json"))
        report = await restarted.reconcile()  # a later process: the file is an orphan, and orphans are kept
        assert report.adopted == (reservation.recording_id,)
        (meta,) = await restarted.list_recordings()
        assert meta.note == "kept; its beat did not complete"
        assert reservation.path.exists()
    finally:
        release()
        restarted.close()


async def test_a_double_fault_is_retried_once_the_volume_works(store, root, monkeypatch):
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(reservation.path)
    release = _lock(reservation.path, monkeypatch)
    try:
        _break_marker_open(monkeypatch, create=True)
        with pytest.raises(OSError):
            await store.discard_uncommitted(reservation)
        monkeypatch.delattr(recordings_module, "open")  # the volume works again
    finally:
        release()
    assert await store.discard_uncommitted(reservation) == "discarded"
    assert list((root / LESSON).iterdir()) == []


async def test_list_finishes_a_pending_discard(store, root, monkeypatch):
    kept = await _record(store)
    reservation = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    _write_wav(reservation.path)
    part = Path(str(reservation.path) + ".part")
    part.write_bytes(b"half a wav")
    marker = root / LESSON / f"{reservation.recording_id}.discard"
    release = _lock(part, monkeypatch)
    try:
        assert await store.discard_uncommitted(reservation) == "discard_pending"
        listed = [m.recording_id for m in await store.list_recordings()]
        assert listed == [kept.recording_id]  # still held: still pending
        assert part.exists() and marker.exists()
    finally:
        release()
    assert [m.recording_id for m in await store.list_recordings()] == [kept.recording_id]
    assert not part.exists() and not reservation.path.exists() and not marker.exists()
    assert _wav_of(root, kept).exists() and _sidecar_of(root, kept).exists()
    assert await store.reconcile() == ReconcileReport()  # nothing is left to adopt, remove or finish


async def test_a_stale_marker_beside_a_sidecar_removes_only_the_marker(store, root, caplog):
    first, second = await _record(store, LESSON), await _record(store, LESSON_B)
    held = {m.recording_id: (_wav_of(root, m).read_bytes(), _sidecar_of(root, m).read_bytes()) for m in (first, second)}
    marker_a = root / LESSON / f"{first.recording_id}.discard"
    # A committed recording is the Captain's, so this marker is stale (empty: an interrupted write left it).
    marker_a.write_text("", encoding="utf-8")
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        assert [m.recording_id for m in await store.list_recordings(lesson_id=LESSON)] == [first.recording_id]
    assert not marker_a.exists()
    marker_b = root / LESSON_B / f"{second.recording_id}.discard"
    marker_b.write_text("{}", encoding="utf-8")
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        report = await store.reconcile()
    assert report == ReconcileReport(partials_removed=(f"{LESSON_B}/{second.recording_id}.discard",))
    assert not marker_b.exists()
    for meta in (first, second):
        assert (_wav_of(root, meta).read_bytes(), _sidecar_of(root, meta).read_bytes()) == held[meta.recording_id]
    assert len([r for r in _warnings(caplog) if "stale" in r.getMessage()]) == 2


async def test_commit_refuses_a_marked_reservation(store, root, monkeypatch):
    spent = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    _write_wav(spent.path)
    release = _lock(spent.path, monkeypatch)
    try:
        assert await store.discard_uncommitted(spent) == "discard_pending"
        with pytest.raises(ValueError):
            await store.commit(spent, **COMMIT)
    finally:
        release()
    marked = await store.reserve(lesson_id=LESSON, kind="captain_instrument")  # still open, but a marker names it
    _write_wav(marked.path)
    (root / LESSON / f"{marked.recording_id}.discard").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="discard"):
        await store.commit(marked, **COMMIT)
    assert marked.path.exists()
    assert not list(root.glob("*/*.json"))


async def test_commit_requires_timeline_id_and_the_sidecar_carries_it(store, root):
    for signature in (inspect.signature(RecordingStore.commit), inspect.signature(FilesystemRecordingStore.commit)):
        assert signature.parameters["timeline_id"].default is inspect.Parameter.empty
        assert signature.parameters["timeline_id"].kind is inspect.Parameter.KEYWORD_ONLY
    without = {name: value for name, value in COMMIT.items() if name != "timeline_id"}
    for timeline_id in (None, "timeline-bbbb"):
        reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
        _write_wav(reservation.path)
        with pytest.raises(TypeError):  # a call that leaves it out writes nothing and does not spend the reservation
            await store.commit(reservation, **without)
        assert not (root / LESSON / f"{reservation.recording_id}.json").exists()
        meta = await store.commit(reservation, **{**COMMIT, "timeline_id": timeline_id})
        assert meta.timeline_id == timeline_id
        assert _read_json(_sidecar_of(root, meta))["timeline_id"] == timeline_id
        assert meta in await store.list_recordings()


async def test_reserve_never_reuses_an_id_that_a_discard_marker_holds(store, root, monkeypatch):
    tokens = iter(["aaaaaaaa", "bbbbbbbb", "cccccccc"])
    monkeypatch.setattr(recordings_module.secrets, "token_hex", lambda nbytes: next(tokens))
    (root / LESSON).mkdir(parents=True)
    (root / LESSON / "rec-20231114T221320Z-aaaaaaaa.discard").write_text("{}", encoding="utf-8")
    (root / LESSON / "rec-20231114T221320Z-bbbbbbbb.discard.tmp").write_text("{", encoding="utf-8")
    reservation = await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    assert reservation.recording_id == "rec-20231114T221320Z-cccccccc"


async def test_a_marker_that_cannot_be_removed_stays_and_is_retried(store, root, caplog, monkeypatch):
    directory = root / LESSON
    directory.mkdir(parents=True)
    recording_id = "rec-20261129T180100Z-aaaaaaaa"
    wav, marker = directory / f"{recording_id}.wav", directory / f"{recording_id}.discard"
    _write_wav(wav)
    marker.write_text("{}", encoding="utf-8")  # a discard an earlier run left pending
    real_unlink = os.unlink

    def refuse_the_marker(target, *args, **kwargs):
        if os.fspath(target).endswith(".discard"):
            raise PermissionError(errno.EACCES, "marker held (simulated)")
        return real_unlink(target, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", refuse_the_marker)
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        assert await store.reconcile() == ReconcileReport()  # the file went, the discard is not finished: not reported
    monkeypatch.setattr(os, "unlink", real_unlink)
    assert marker.exists() and not wav.exists()
    assert len([r for r in _warnings(caplog) if "could not be finished" in r.getMessage()]) == 1
    assert await store.reconcile() == ReconcileReport(partials_removed=(f"{LESSON}/{recording_id}.discard",))
    assert list(directory.iterdir()) == []


async def test_reconcile_removes_what_an_unfinished_marker_write_left(store, root):
    directory = root / LESSON
    directory.mkdir(parents=True)
    leftover = "rec-20261129T180100Z-aaaaaaaa.discard.tmp"
    (directory / leftover).write_text("{", encoding="utf-8")
    assert await store.reconcile() == ReconcileReport(partials_removed=(f"{LESSON}/{leftover}",))
    assert list(directory.iterdir()) == []


async def test_a_lost_flag_write_after_the_unlink_heals_at_the_next_list(store, root, monkeypatch):
    meta = await _record(store)
    wav, sidecar = _wav_of(root, meta), _sidecar_of(root, meta)
    real_replace = os.replace
    calls: list[int] = []

    def flaky_replace(src, dst, *args, **kwargs):
        calls.append(1)
        if len(calls) == 2:  # the tombstone (1) lands; the write that clears pending_unlink (2) fails
            raise OSError(errno.EIO, "I/O error (simulated)")
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", flaky_replace)
    assert await store.remove_by_captain(meta.recording_id, at=T0 + 60) == "removed"  # the file is gone
    monkeypatch.setattr(os, "replace", real_replace)
    assert not wav.exists()
    assert _read_json(sidecar)["pending_unlink"] is True  # the flag is stale
    (healed,) = await store.list_recordings()
    assert healed.pending_unlink is False
    assert _read_json(sidecar)["pending_unlink"] is False


async def test_reserve_gives_up_after_repeated_collisions(store, monkeypatch):
    monkeypatch.setattr(recordings_module.secrets, "token_hex", lambda nbytes: "aaaaaaaa")
    await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    with pytest.raises(RuntimeError):
        await store.reserve(lesson_id=LESSON, kind="captain_instrument")


async def test_reconcile_adopts_orphans_and_removes_partials(store, root):
    directory = root / LESSON
    directory.mkdir(parents=True)
    (root / "README.txt").write_text("not a lesson", encoding="utf-8")  # root entries that are not lesson directories
    stray = root / "not-a-lesson"
    stray.mkdir()
    _write_wav(stray / "rec-20261129T180500Z-77777777.wav")
    orphan = "rec-20261129T180100Z-aaaaaaaa"
    _write_wav(directory / f"{orphan}.wav", frames=600, rate=44_100, channels=2)
    os.utime(directory / f"{orphan}.wav", (T0 + 100, T0 + 100))
    audio = (directory / f"{orphan}.wav").read_bytes()
    part, tmp_sidecar = "rec-20261129T180200Z-bbbbbbbb.wav.part", "rec-20261129T180300Z-cccccccc.json.tmp"
    (directory / part).write_bytes(b"half a wav")
    (directory / tmp_sidecar).write_text("{", encoding="utf-8")
    (directory / "lesson.json.tmp").write_text("{", encoding="utf-8")
    (directory / "lesson.json").write_text('{"keep": true}', encoding="utf-8")
    (directory / "notes.txt").write_text("not ours", encoding="utf-8")
    _write_wav(directory / "foreign.wav")  # a name that is not a recording id: never touched
    garbage = "rec-20261129T180400Z-99999999.wav"  # a recording name with no audio in it: not adoptable, never removed
    (directory / garbage).write_bytes(b"garbage")

    report = await store.reconcile()

    assert report.adopted == (orphan,)
    assert sorted(report.partials_removed) == sorted(
        [f"{LESSON}/{part}", f"{LESSON}/{tmp_sidecar}", f"{LESSON}/lesson.json.tmp"]
    )
    assert report.unlinks_completed == () and report.missing_unexplained == ()
    assert sorted(p.name for p in directory.iterdir()) == sorted(
        [f"{orphan}.wav", f"{orphan}.json", "lesson.json", "notes.txt", "foreign.wav", garbage]
    )
    assert (directory / garbage).read_bytes() == b"garbage"
    assert [p.name for p in stray.iterdir()] == ["rec-20261129T180500Z-77777777.wav"]  # outside any lesson: ignored
    adopted = _read_json(directory / f"{orphan}.json")
    assert (adopted["beat"], adopted["round"], adopted["kind"]) == (None, None, None)
    assert adopted["note"] == "kept; its beat did not complete"
    assert adopted["lesson_id"] == LESSON
    assert (adopted["channels"], adopted["sample_rate"], adopted["frames"]) == (2, 44_100, 600)
    assert (adopted["sha256"], adopted["bytes"]) == (hashlib.sha256(audio).hexdigest(), len(audio))
    assert (adopted["created_at"], adopted["pending_unlink"], adopted["removed_by_captain_at"]) == (
        "2023-11-14T22:15:00Z",
        False,
        None,
    )
    assert (directory / f"{orphan}.wav").read_bytes() == audio
    assert [m.recording_id for m in await store.list_recordings()] == [orphan]
    assert await store.reconcile() == ReconcileReport()


async def test_reconcile_never_removes_a_committed_or_named_recording(store, root):
    committed = await _record(store, beat="phrase")
    gone = await _record(store, beat="model")
    await store.remove_by_captain(gone.recording_id, at=T0 + 60)
    directory = root / LESSON
    named = "rec-20261129T181000Z-dddddddd"  # a proper recording name that the lesson record names, with no sidecar
    _write_wav(directory / f"{named}.wav")
    await store.write_lesson(LESSON, {"lesson_id": LESSON, "rounds": [{"phrase": {"recording": {"recording_id": named}}}]})
    before = {p.name: p.read_bytes() for p in directory.iterdir()}

    report = await store.reconcile()

    assert report.adopted == (named,)
    after = {p.name: p.read_bytes() for p in directory.iterdir()}
    assert set(before) <= set(after)
    assert {name: after[name] for name in before} == before  # every file that existed is byte for byte the same
    assert _wav_of(root, committed).exists()
    assert (directory / f"{named}.wav").exists()
    assert not _wav_of(root, gone).exists()  # removed by the Captain earlier, and it stays removed


async def test_reconcile_reports_missing_audio_without_a_tombstone_and_repairs_nothing(store, root):
    lost = await _record(store)
    _wav_of(root, lost).unlink()
    removed = await _record(store)
    await store.remove_by_captain(removed.recording_id, at=T0)
    sidecar_before = _sidecar_of(root, lost).read_bytes()
    report = await store.reconcile()
    assert report.missing_unexplained == (lost.recording_id,)
    assert report.adopted == () and report.unlinks_completed == ()
    assert _sidecar_of(root, lost).read_bytes() == sidecar_before
    assert not _wav_of(root, lost).exists()


async def test_reconcile_skips_a_reservation_that_is_still_open(store):
    reservation = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    _write_wav(reservation.path)  # the worker finished; the service has not committed yet
    partial = Path(str(reservation.path) + ".part")
    partial.write_bytes(b"in flight")
    assert await store.reconcile() == ReconcileReport()
    assert reservation.path.exists() and partial.exists()
    assert await store.discard_uncommitted(reservation) == "discarded"
    assert not reservation.path.exists() and not partial.exists()


async def test_an_unreadable_sidecar_is_logged_and_its_audio_is_left_alone(store, root, caplog):
    meta = await _record(store)
    _sidecar_of(root, meta).write_text("{broken", encoding="utf-8")
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        assert await store.list_recordings() == []
        assert await store.reconcile() == ReconcileReport()
    assert any("unreadable" in record.getMessage() for record in caplog.records)
    assert _wav_of(root, meta).exists()
    assert await store.remove_by_captain(meta.recording_id, at=T0) == "not_found"
    with pytest.raises(RecordingNotFound):
        await store.audio_path(meta.recording_id)


async def test_a_sidecar_that_does_not_validate_is_unreadable(store, root):
    meta = await _record(store)
    sidecar = _sidecar_of(root, meta)
    valid = _read_json(sidecar)
    broken = {
        "another format": {**valid, "format": "something.else"},
        "another version": {**valid, "v": 2},
        "unknown beat": {**valid, "beat": "bogus"},
        "unknown kind": {**valid, "kind": "bogus"},
        "bad recording id": {**valid, "recording_id": "rec-1"},
        "another recording's id": {**valid, "recording_id": "rec-20261129T180000Z-ffffffff"},
        "missing hash": {k: v for k, v in valid.items() if k != "sha256"},
        "boolean for a count": {**valid, "frames": True},
        "text for the flag": {**valid, "pending_unlink": "yes"},
        "not an object": ["a", "list"],
    }
    for name, content in broken.items():
        sidecar.write_text(json.dumps(content), encoding="utf-8")
        assert await store.list_recordings() == [], name
    sidecar.write_text(json.dumps(valid), encoding="utf-8")
    assert [m.recording_id for m in await store.list_recordings()] == [meta.recording_id]


def _link_dir(link: Path, target: Path) -> None:
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            pytest.skip("cannot create a directory symlink here")
        made = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, check=False)
        if made.returncode != 0:
            pytest.skip("cannot create a directory link here")


async def test_a_lesson_directory_that_resolves_outside_the_root_is_never_used(store, root, tmp_path, caplog):
    root.mkdir()
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    orphan, part = "rec-20261129T180100Z-aaaaaaaa.wav", "rec-20261129T180200Z-bbbbbbbb.wav.part"
    _write_wav(outside / orphan)
    (outside / part).write_bytes(b"not ours")
    _link_dir(root / LESSON, outside)
    assert os.path.realpath(root / LESSON) == os.path.realpath(outside)  # the premise: the link really leaves the root
    with pytest.raises(ValueError):
        await store.reserve(lesson_id=LESSON, kind="captain_instrument")
    with pytest.raises(ValueError):
        await store.write_lesson(LESSON, {"lesson_id": LESSON})
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        assert await store.reconcile() == ReconcileReport()
        assert await store.list_recordings() == []
        assert await store.total_bytes() == 0
    assert sorted(p.name for p in outside.iterdir()) == sorted([orphan, part])  # nothing adopted, removed or created
    assert any("outside the root" in record.getMessage() for record in caplog.records)


async def test_removed_recording_audio_path_refused(store, root, monkeypatch):
    meta = await _record(store)
    assert await store.audio_path(meta.recording_id) == _wav_of(root, meta)
    for unknown in ("rec-20261129T180000Z-ffffffff", "../x", "", "rec-20261129T180000Z-ffffffff\n"):
        with pytest.raises(RecordingNotFound):
            await store.audio_path(unknown)
    pending = await _record(store, beat="model")
    release = _lock(_wav_of(root, pending), monkeypatch)
    try:
        assert await store.remove_by_captain(pending.recording_id, at=T0) == "pending_unlink"
        assert _wav_of(root, pending).exists()
        with pytest.raises(RecordingRemoved):  # still on disk, but the Captain removed it: never served
            await store.audio_path(pending.recording_id)
    finally:
        release()
    assert await store.remove_by_captain(meta.recording_id, at=T0) == "removed"
    with pytest.raises(RecordingRemoved):
        await store.audio_path(meta.recording_id)
    lost = await _record(store, beat="retry")
    _wav_of(root, lost).unlink()
    with pytest.raises(RecordingNotFound):  # no tombstone and no file: not removed, just not there
        await store.audio_path(lost.recording_id)


async def test_audio_size_is_the_size_of_the_committed_file(store, root, monkeypatch):
    meta = await _record(store)
    size = await store.audio_size(meta.recording_id)
    assert size == _wav_of(root, meta).stat().st_size == meta.bytes and size > 0
    for unknown in ("rec-20261129T180000Z-ffffffff", "../x", "", None):
        with pytest.raises(RecordingNotFound):
            await store.audio_size(unknown)  # type: ignore[arg-type]
    gone = await _record(store, beat="model")
    _wav_of(root, gone).unlink()
    with pytest.raises(RecordingNotFound):  # the same refusal as audio_path: no file, no tombstone
        await store.audio_size(gone.recording_id)
    real_getsize = recordings_module.os.path.getsize

    def refuse(path):
        if str(path).endswith(f"{meta.recording_id}.wav"):
            raise OSError("cannot stat")
        return real_getsize(path)

    monkeypatch.setattr(recordings_module.os.path, "getsize", refuse)
    with pytest.raises(RecordingNotFound):  # a file that goes between the check and the stat
        await store.audio_size(meta.recording_id)
    monkeypatch.undo()
    assert await store.remove_by_captain(meta.recording_id, at=T0) == "removed"
    with pytest.raises(RecordingRemoved):
        await store.audio_size(meta.recording_id)


async def test_remove_outcomes_and_the_time_it_records(store, root):
    meta = await _record(store)
    with pytest.raises(TypeError):
        await store.remove_by_captain(meta.recording_id, at="yesterday")  # type: ignore[arg-type]
    assert _read_json(_sidecar_of(root, meta))["removed_by_captain_at"] is None  # nothing was done
    west = timezone(timedelta(hours=-7))
    assert await store.remove_by_captain(meta.recording_id, at=datetime(2026, 11, 29, 21, 0, tzinfo=west)) == "removed"
    assert _read_json(_sidecar_of(root, meta))["removed_by_captain_at"] == "2026-11-30T04:00:00Z"
    assert await store.remove_by_captain(meta.recording_id, at=T0) == "already_removed"
    assert _read_json(_sidecar_of(root, meta))["removed_by_captain_at"] == "2026-11-30T04:00:00Z"
    for unknown in ("rec-20261129T180000Z-ffffffff", "../x", "", "rec-20261129T180000Z-ffffffff\n", None):
        assert await store.remove_by_captain(unknown, at=T0) == "not_found"  # type: ignore[arg-type]


async def test_list_includes_removed(store, clock):
    clock.now = T0
    first = await _record(store, beat="phrase")
    clock.now = T0 + 10
    second = await _record(store, beat="model", agent_id="agent-other")
    clock.now = T0 + 20
    third = await _record(store, LESSON_B, beat="phrase")
    await store.remove_by_captain(second.recording_id, at=T0 + 30)

    listed = await store.list_recordings()

    assert [m.recording_id for m in listed] == [third.recording_id, second.recording_id, first.recording_id]
    removed = listed[1]
    assert (removed.removed_by_captain_at, removed.pending_unlink) == ("2023-11-14T22:13:50Z", False)
    assert (removed.sha256, removed.bytes, removed.seconds) == (second.sha256, second.bytes, second.seconds)
    assert [m.recording_id for m in await store.list_recordings(lesson_id=LESSON)] == [
        second.recording_id,
        first.recording_id,
    ]
    assert [m.recording_id for m in await store.list_recordings(agent_id="agent-other")] == [second.recording_id]
    assert await store.list_recordings(lesson_id="lesson-nope") == []


async def test_total_bytes_counts_the_wav_files_on_disk(store, root):
    assert await store.total_bytes() == 0
    first = await _record(store, frames=480)
    second = await _record(store, LESSON_B, frames=960, channels=2)
    (root / LESSON / "notes.txt").write_bytes(b"x" * 1000)
    (root / LESSON / "rec-20261129T180000Z-eeeeeeee.wav.part").write_bytes(b"y" * 1000)
    assert await store.total_bytes() == first.bytes + second.bytes
    await store.remove_by_captain(first.recording_id, at=T0)
    assert await store.total_bytes() == second.bytes


async def test_lesson_json_atomic_and_never_removed(store, root, monkeypatch):
    first = {"format": "probos.music.lesson", "v": 1, "lesson_id": LESSON, "agent_id": "agent-ezri", "label": "Twinkle — 1"}
    await store.write_lesson(LESSON, first)
    path = root / LESSON / "lesson.json"
    assert _read_json(path) == first
    assert not (root / LESSON / "lesson.json.tmp").exists()
    original = path.read_bytes()
    second = {**first, "status": "closed"}
    real_replace = os.replace

    def failing_replace(src, dst, *args, **kwargs):
        raise OSError(errno.ENOSPC, "disk full (simulated)")

    monkeypatch.setattr(os, "replace", failing_replace)
    with pytest.raises(OSError):
        await store.write_lesson(LESSON, second)
    monkeypatch.setattr(os, "replace", real_replace)
    assert path.read_bytes() == original  # the swap is the last step: a failed one leaves the old record whole
    assert not (root / LESSON / "lesson.json.tmp").exists()

    at_swap: list[tuple[dict, dict]] = []

    def spying_replace(src, dst, *args, **kwargs):
        at_swap.append((_read_json(Path(dst)), _read_json(Path(src))))
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", spying_replace)
    await store.write_lesson(LESSON, second)
    monkeypatch.setattr(os, "replace", real_replace)
    assert at_swap == [(first, second)]  # at the instant of the swap: the old file whole, the new one complete
    assert _read_json(path) == second

    kept = path.read_bytes()
    meta = await _record(store)
    await store.remove_by_captain(meta.recording_id, at=T0)
    spare = await store.reserve(lesson_id=LESSON, kind="agent_synth")
    await store.discard_uncommitted(spare)
    await store.reconcile()
    assert path.read_bytes() == kept  # not removed by a removal, a discard or a reconcile


async def test_write_lesson_refuses_bad_input_and_touches_nothing(store, root):
    await store.write_lesson(LESSON, {"lesson_id": LESSON})
    path = root / LESSON / "lesson.json"
    original = path.read_bytes()
    with pytest.raises(TypeError):
        await store.write_lesson(LESSON, {"lesson_id": LESSON, "oops": object()})
    with pytest.raises(TypeError):
        await store.write_lesson(LESSON, ["not", "a", "dict"])  # type: ignore[arg-type]
    for bad in ("../escape", "lesson-xyz", ""):
        with pytest.raises(ValueError):
            await store.write_lesson(bad, {"lesson_id": bad})
    assert path.read_bytes() == original
    assert not (root / LESSON / "lesson.json.tmp").exists()
    assert [p.name for p in root.iterdir()] == [LESSON]


async def test_unparsable_lesson_json_reported_not_skipped(store, root, caplog):
    good = {"lesson_id": LESSON, "agent_id": "agent-ezri"}
    await store.write_lesson(LESSON, good)
    broken = {LESSON_B: b"{not json", LESSON_C: b"[1, 2]", LESSON_D: b"\xff\xfe\x00"}
    for lesson_id, content in broken.items():
        (root / lesson_id).mkdir()
        (root / lesson_id / "lesson.json").write_bytes(content)
    await _record(store, "lesson-20261203T180000Z-cccccccc")  # recordings but no lesson.json: nothing to read

    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        found = await store.read_lessons()

    assert found[0] == good
    problems = found[1:]
    assert [p.lesson_id for p in problems] == [LESSON_B, LESSON_C, LESSON_D]
    assert all(isinstance(p, LessonProblem) and 0 < len(p.reason) <= 300 for p in problems)
    assert any("reported, not skipped" in record.getMessage() for record in caplog.records)
    assert len(await store.read_lessons(agent_id="agent-ezri")) == 4  # a problem cannot be attributed: always reported
    assert [type(x) for x in await store.read_lessons(agent_id="someone-else")] == [LessonProblem] * 3
    for lesson_id, content in broken.items():
        assert (root / lesson_id / "lesson.json").read_bytes() == content


async def test_file_io_runs_on_the_stores_own_thread(store, monkeypatch):
    names: list[str] = []
    real_replace = os.replace

    def spy(src, dst, *args, **kwargs):
        names.append(threading.current_thread().name)
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", spy)
    await store.write_lesson(LESSON, {"lesson_id": LESSON})
    assert names
    assert all(name.startswith(IO_THREAD_PREFIX) for name in names)
    assert threading.current_thread().name not in names


async def test_cancelled_caller_waits_for_its_io_then_reraises(store, root, monkeypatch):
    started, release = threading.Event(), threading.Event()
    real_replace = os.replace

    def blocking_replace(src, dst, *args, **kwargs):
        started.set()
        release.wait(5)
        return real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", blocking_replace)
    task = asyncio.create_task(store.write_lesson(LESSON, {"lesson_id": LESSON}))
    try:
        assert await asyncio.get_running_loop().run_in_executor(None, started.wait, 5)
        task.cancel()
        for _ in range(10):
            await asyncio.sleep(0)
        assert not task.done()  # a thread cannot be stopped: the caller waits for the write it started
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert _read_json(root / LESSON / "lesson.json") == {"lesson_id": LESSON}


async def test_a_failed_write_reports_its_own_error_even_if_the_cleanup_fails(store, root, monkeypatch):
    real_unlink = os.unlink

    def failing_replace(src, dst, *args, **kwargs):
        raise OSError(errno.ENOSPC, "disk full (simulated)")

    def failing_unlink(target, *args, **kwargs):
        if os.fspath(target).endswith(".tmp"):
            raise PermissionError(errno.EACCES, "cleanup refused (simulated)")
        return real_unlink(target, *args, **kwargs)

    monkeypatch.setattr(os, "replace", failing_replace)
    monkeypatch.setattr(os, "unlink", failing_unlink)
    with pytest.raises(OSError) as raised:
        await store.write_lesson(LESSON, {"lesson_id": LESSON})
    monkeypatch.undo()
    assert raised.value.errno == errno.ENOSPC  # the caller sees the write's own failure
    leftover = root / LESSON / "lesson.json.tmp"
    assert leftover.exists()
    assert (await store.reconcile()).partials_removed == (f"{LESSON}/lesson.json.tmp",)
    assert not leftover.exists()


async def test_a_directory_that_cannot_be_listed_is_skipped_with_a_warning(store, caplog, monkeypatch):
    meta = await _record(store)
    real_listdir = os.listdir

    def failing_listdir(path="."):
        if os.fspath(path).endswith(LESSON):
            raise PermissionError(errno.EACCES, "no access (simulated)")
        return real_listdir(path)

    monkeypatch.setattr(os, "listdir", failing_listdir)
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        assert await store.list_recordings() == []
        assert await store.reconcile() == ReconcileReport()
        assert await store.total_bytes() == 0
    monkeypatch.undo()
    assert any("could not be listed" in record.getMessage() for record in caplog.records)
    assert [m.recording_id for m in await store.list_recordings()] == [meta.recording_id]


async def test_total_bytes_skips_a_file_that_cannot_be_measured(store, monkeypatch):
    first = await _record(store, frames=480)
    second = await _record(store, frames=960)
    real_getsize = os.path.getsize

    def failing_getsize(path):
        if os.fspath(path).endswith(first.recording_id + ".wav"):
            raise OSError(errno.EIO, "gone (simulated)")
        return real_getsize(path)

    monkeypatch.setattr(os.path, "getsize", failing_getsize)
    assert await store.total_bytes() == second.bytes


async def test_a_path_on_another_drive_is_outside_the_root(store, monkeypatch):
    def other_drive(paths):
        raise ValueError("Paths don't have the same drive")

    monkeypatch.setattr(os.path, "commonpath", other_drive)
    with pytest.raises(ValueError, match="outside"):
        await store.reserve(lesson_id=LESSON, kind="captain_instrument")


async def test_a_partial_that_cannot_be_removed_is_left_and_not_counted(store, root, caplog, monkeypatch):
    directory = root / LESSON
    directory.mkdir(parents=True)
    locked = directory / "rec-20261129T180200Z-bbbbbbbb.wav.part"
    vanished = directory / "rec-20261129T180300Z-cccccccc.json.tmp"
    for path in (locked, vanished, directory / "lesson.json.tmp"):
        path.write_bytes(b"x")
    real_unlink = os.unlink

    def vanishing_unlink(target, *args, **kwargs):
        if os.path.normcase(os.fspath(target)) == os.path.normcase(os.fspath(vanished)):
            real_unlink(target, *args, **kwargs)
            raise FileNotFoundError(errno.ENOENT, "gone already (simulated)")  # another remover won the race
        return real_unlink(target, *args, **kwargs)

    monkeypatch.setattr(os, "unlink", vanishing_unlink)
    release = _lock(locked, monkeypatch)
    try:
        with caplog.at_level("WARNING", logger=recordings_module.logger.name):
            report = await store.reconcile()
    finally:
        release()
    assert report.partials_removed == (f"{LESSON}/lesson.json.tmp",)
    assert locked.exists()
    assert any("could not be removed" in record.getMessage() for record in caplog.records)


async def test_reconcile_leaves_a_pending_unlink_pending_while_the_file_is_locked(store, root, monkeypatch):
    meta = await _record(store)
    wav = _wav_of(root, meta)
    release = _lock(wav, monkeypatch)
    try:
        assert await store.remove_by_captain(meta.recording_id, at=T0) == "pending_unlink"
        assert (await store.reconcile()).unlinks_completed == ()
        assert wav.exists()
    finally:
        release()
    assert (await store.reconcile()).unlinks_completed == (meta.recording_id,)
    assert not wav.exists()


async def test_cancelled_twice_still_waits_and_a_late_failure_is_logged(store, caplog, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def failing_after_block(src, dst, *args, **kwargs):
        started.set()
        release.wait(5)
        raise OSError(errno.EIO, "I/O error (simulated)")

    monkeypatch.setattr(os, "replace", failing_after_block)
    task = asyncio.create_task(store.write_lesson(LESSON, {"lesson_id": LESSON}))
    with caplog.at_level("WARNING", logger=recordings_module.logger.name):
        try:
            assert await asyncio.get_running_loop().run_in_executor(None, started.wait, 5)
            for _ in range(2):  # a second cancellation is absorbed while it waits
                task.cancel()
                for _ in range(10):
                    await asyncio.sleep(0)
            assert not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert any("failed after its caller was cancelled" in record.getMessage() for record in caplog.records)


async def test_store_satisfies_the_protocol(store):
    assert isinstance(store, RecordingStore)


def test_recordings_imports_stdlib_only():
    tree = ast.parse(Path(recordings_module.__file__).read_text(encoding="utf-8"))
    roots: set[str] = set()
    relative = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            relative = relative or node.level > 0
            if node.module:
                roots.add(node.module.split(".")[0])
    assert roots
    assert roots <= set(sys.stdlib_module_names)
    assert not relative
