"""AD-1378 S2 (#1935), L3b: ``record_to`` on the hearing wire: the request, the worker's refusals and its write, the decoder's check of what the
worker says it wrote, the listener's check of that against the request, and the stand-in worker's ``--write-wav`` and ``--write-fail``.

The worker's own loop (``worker.main``) runs in this process over a capture and an analysis that are stand-ins, as S1's tests run it: no device and
no librosa. Everything that is a process is ``tests/fixtures/fake_hearing_worker.py``, started by the real listener or on its own. The music
host's side is L3a's (``test_ad1378_s2_wire_synth.py``).
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import importlib.util
import io
import json
import logging
import os
import subprocess
import sys
import time
import uuid
import warnings
import wave
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

from probos.audio.hearing import listener as listener_module
from probos.audio.hearing import protocol
from probos.audio.hearing.listener import HearingListener, ListenOutcome
from probos.audio.hearing.protocol import (
    ListenRefusal,
    ListenReply,
    RecordingFailed,
    RecordingWritten,
    decode_line,
    encode_listen,
)
from tests.fixtures.fake_hearing_worker import DEFAULT_REPLY
from tests.test_ad1378_s1_worker import Session

REPO = Path(__file__).resolve().parents[1]
WORKER_PATH = REPO / "scripts" / "hearing_worker.py"
SYNTH_WORKER_PATH = REPO / "scripts" / "musichost_worker.py"
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_hearing_worker.py"
PYTHON = getattr(sys, "_base_executable", sys.executable)  # a venv's python.exe is a launcher in front of the real process: a kill must reach the real one
NAME = "rec-20261130T101500Z-0a1b2c3d.wav"
OTHER_NAME = "rec-20261130T101501Z-aaaaaaaa.wav"
REQUEST_ID = "0123456789abcdef" * 2
RATE = 44100
RECORDING_KEYS = {"path", "frames", "sample_rate", "channels", "bytes"}
S1_REPLY_KEYS = ["v", "id", "ok", "engine", "engine_version", "analysis", "window", "frames", "onsets_s"]  # in S1's order, before this change
PROFILE = {
    "v": 1,
    "input": {"device": "Analog (3+4) (RME Babyface Pro)", "host_api": "wasapi", "channel": 1, "exclusive": False, "sample_rate": None},
    "label": "the Captain's electric violin",
    "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
    "gate": {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5},
}
SAMPLES = np.array([0.5, -0.5, 1.0, -1.0, 0.0, 0.25], dtype=np.float32)
SAMPLES_PCM24 = bytes.fromhex("ffff3f" "0100c0" "ffff7f" "010080" "000000" "ffff1f")  # 24-bit little-endian, truncated toward zero


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = _load("hearing_worker_for_the_recording_tests", WORKER_PATH)
synth = _load("musichost_worker_for_the_recording_tests", SYNTH_WORKER_PATH)


def _part(path: Path) -> Path:
    return Path(str(path) + ".part")


def _files(directory: Path) -> list[str]:
    return sorted(entry.name for entry in directory.iterdir())


def _recording_dir(parent: Path) -> Path:
    directory = parent / "rec"
    directory.mkdir(exist_ok=True)
    return directory


def _read_wav(path: Path) -> tuple[tuple[int, int, int, int], bytes]:
    with wave.open(str(path), "rb") as reader:
        shape = (reader.getnchannels(), reader.getsampwidth(), reader.getframerate(), reader.getnframes())
        return shape, reader.readframes(reader.getnframes())


def _s1_line(request_id: str, max_s: float, until: str, fmin_hz: float | None, fmax_hz: float | None) -> bytes:
    """S1's listen request exactly as ``encode_listen`` wrote it before this change."""
    body = {"v": 1, "id": request_id, "op": "listen", "max_s": max_s, "until": until, "fmin_hz": fmin_hz, "fmax_hz": fmax_hz}
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"


def _request(**fields: Any) -> bytes:
    """A listen request line as a client could write it: S1's six fields, with ``fields`` added or replacing them."""
    body: dict[str, Any] = {"v": 1, "id": REQUEST_ID, "op": "listen", "max_s": 5.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None}
    body.update(fields)
    return json.dumps(body).encode("ascii") + b"\n"


# --------------------------------------------------------------------------- #
# The worker's own loop in this process, over stand-ins for the capture and the analysis
# --------------------------------------------------------------------------- #
class _Capture:
    def __init__(self, owner: _Listen) -> None:
        self.owner = owner

    def start(self, max_s: float, gate: Any) -> dict[str, Any]:
        self.owner.note("start")
        return {"channel": 1, "channels_open": 2, "sample_rate": self.owner.rate, "exclusive": False, "source": "device", "started_ns": 1}

    def finish(self, stop: Any) -> Any:
        self.owner.note("finish")
        if self.owner.finish_error is not None:
            raise self.owner.finish_error
        return worker.Recording(self.owner.samples, self.owner.rate, 0.5, "phrase_end", 0.1, 0)

    def close(self) -> str | None:
        self.owner.note("close")
        return None


class _Analysis:
    def __init__(self, owner: _Listen) -> None:
        self.owner = owner

    def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]:
        self.owner.note("analyse")
        if self.owner.on_analyse is not None:
            self.owner.on_analyse()
        if self.owner.analysis_error is not None:
            raise self.owner.analysis_error
        count = self.owner.frames
        return {
            "engine_version": "1.0.1",
            "analysis": {
                "frame_length": 4096, "hop_length": 512, "sample_rate": sample_rate, "fmin_hz": fmin_hz, "fmax_hz": fmax_hz,
                "refined_fraction": 0.5,
            },
            "levels": {"peak_dbfs": -12.0, "noise_floor_dbfs": -80.0, "clipped": False},
            "f0_hz": [440.0] * count,
            "voiced_p": [0.9] * count,
            "rms_dbfs": [-20.0] * count,
            "onsets_s": [0.01],
        }


class _Pipe(io.BytesIO):
    """The protocol pipe: each line written is noted in the owner's events by its kind. With ``broken_pipe`` the reply line is refused, as a pipe
    the listener has closed refuses it."""

    def __init__(self, owner: _Listen) -> None:
        super().__init__()
        self.owner = owner

    def write(self, data: Any) -> int:
        for line in bytes(data).splitlines():
            body = json.loads(line)
            step = body.get("event") or ("reply" if body.get("ok") else "refusal")
            self.owner.note(step)
            if step == "reply" and self.owner.broken_pipe:
                raise BrokenPipeError("the listener closed the pipe")
        return super().write(data)


class _Listen:
    """``worker.main`` over a stand-in capture (it hands back ``samples`` at ``rate``) and analysis (``frames`` frames). ``events`` is what happened,
    in order: the capture's steps, the analysis, the write, and each line the pipe was given by its kind. ``seen[step]`` is the recording directory
    at that step: its files, whether the target exists and whether its ``.part`` does."""

    def __init__(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        *,
        samples: Any = SAMPLES,
        rate: int = RATE,
        frames: int = 3,
        finish_error: Exception | None = None,
        analysis_error: Exception | None = None,
        broken_pipe: bool = False,
    ) -> None:
        self.directory = _recording_dir(tmp_path)
        self.target = self.directory / NAME
        self.profile = tmp_path / "hearing.json"
        self.profile.write_text(json.dumps(PROFILE), encoding="utf-8")
        self.samples, self.rate, self.frames = samples, rate, frames
        self.finish_error, self.analysis_error, self.broken_pipe = finish_error, analysis_error, broken_pipe
        self.on_analyse: Callable[[], None] | None = None
        self.events: list[str] = []
        self.seen: dict[str, tuple[list[str], bool, bool]] = {}
        self.pipe = _Pipe(self)
        real_write = worker.write_recording

        def noting(path: str, data: Any, sample_rate: int) -> dict[str, Any]:
            self.note("write")
            return real_write(path, data, sample_rate)

        monkeypatch.setattr(worker, "write_recording", noting)

    def note(self, step: str) -> None:
        self.events.append(step)
        self.seen[step] = (_files(self.directory), self.target.exists(), _part(self.target).exists())

    def run(self, request: bytes) -> tuple[int, list[dict[str, Any]], str]:
        """The exit code, the protocol lines this run wrote, and its log."""
        self.events, self.seen, self.pipe = [], {}, _Pipe(self)
        log = io.StringIO()
        code = worker.main(
            ["--profile", str(self.profile)],
            stdin=io.BytesIO(request),
            stdout=self.pipe,
            log=log,
            capture_loader=lambda profile: _Capture(self),
            analysis_loader=lambda: _Analysis(self),
            find_spec=lambda name: object(),  # this venv has no librosa; the preflight has tests of its own
        )
        return code, [json.loads(line) for line in self.pipe.getvalue().splitlines()], log.getvalue()

    def last_line(self) -> bytes:
        return self.pipe.getvalue().splitlines()[-1]


# --------------------------------------------------------------------------- #
# The request
# --------------------------------------------------------------------------- #
def test_record_to_absent_is_byte_identical_request(monkeypatch: pytest.MonkeyPatch) -> None:
    fixed = uuid.UUID(int=0x1234)
    expected = _s1_line(fixed.hex, 10.0, "phrase_end", None, None)
    with monkeypatch.context() as patched:
        patched.setattr(protocol.uuid, "uuid4", lambda: fixed)
        assert encode_listen(max_s=10, until="phrase_end") == (fixed.hex, expected)
        assert encode_listen(max_s=10, until="phrase_end", record_to=None) == (fixed.hex, expected)  # None is left out, never sent as null
        ranged = encode_listen(max_s=60.0, until="window_end", fmin_hz=175, fmax_hz=1760.5)[1]
        assert ranged == _s1_line(fixed.hex, 60.0, "window_end", 175.0, 1760.5)
        named = encode_listen(max_s=10, until="phrase_end", fmax_hz=880.0, record_to="C:\\rec\\x.wav")[1]
    assert b"record_to" not in expected
    body = json.loads(named)
    assert list(body) == ["v", "id", "op", "max_s", "until", "fmin_hz", "fmax_hz", "record_to"]  # added after the limits
    assert body == json.loads(_s1_line(fixed.hex, 10.0, "phrase_end", None, 880.0)) | {"record_to": "C:\\rec\\x.wav"}
    # the worker reads S1's line as it always did: the parsed request has no record_to
    assert worker.parse_request(_s1_line(REQUEST_ID, 5.0, "phrase_end", None, None)) == {
        "id": REQUEST_ID, "max_s": 5.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None,
    }


def test_encode_listen_record_to_bounds() -> None:
    for bad in (5, b"x", ["x"], True, 1.5, "p" * 1025):
        with pytest.raises(ValueError, match="record_to"):
            encode_listen(max_s=5.0, until="phrase_end", record_to=bad)  # type: ignore[arg-type]
    assert json.loads(encode_listen(max_s=5.0, until="phrase_end", record_to="p" * 1024)[1])["record_to"] == "p" * 1024
    path = "C:\\Users\\Zo\u00eb\\rec\\" + NAME  # a non-ASCII character is escaped, so the line stays ASCII and the worker reads the same text
    _, line = encode_listen(max_s=5.0, until="phrase_end", record_to=path)
    assert line.isascii() and json.loads(line)["record_to"] == path
    with pytest.raises(ValueError, match="max_s"):  # the S1 checks come first
        encode_listen(max_s=0.5, until="phrase_end", record_to="x" * 2000)


def test_the_parsed_request_has_record_to_only_when_the_request_has_it(tmp_path: Path) -> None:
    target = str(_recording_dir(tmp_path) / NAME)
    plain = worker.parse_request(_request())
    assert plain == {"id": REQUEST_ID, "max_s": 5.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None}
    assert worker.parse_request(_request(record_to=target)) == {**plain, "record_to": target}
    with pytest.raises(worker.RequestError, match="unknown request field 'extra'"):  # still exactly one listen
        worker.parse_request(_request(extra=1, record_to=target))
    assert worker._OPTIONAL_REQUEST_KEYS == ("record_to",) and not set(worker._OPTIONAL_REQUEST_KEYS) & set(worker._REQUEST_KEYS)


# --------------------------------------------------------------------------- #
# What the worker refuses before it opens anything
# --------------------------------------------------------------------------- #
REFUSALS = {
    "relative": (lambda d: f"rec/{NAME}", "absolute"),
    "null": (lambda d: None, "text"),
    "number": (lambda d: 7, "text"),
    "not_wav": (lambda d: str(d / "rec" / "rec-20261130T101500Z-0a1b2c3d.mp3"), "end in .wav"),
    "lesson_name": (lambda d: str(d / "rec" / "lesson.wav"), "name"),
    "uppercase_hex": (lambda d: str(d / "rec" / "rec-20261130T101500Z-0A1B2C3D.wav"), "name"),
    "short_hex": (lambda d: str(d / "rec" / "rec-20261130T101500Z-0a1b2c3.wav"), "name"),
    "no_z": (lambda d: str(d / "rec" / "rec-20261130T101500-0a1b2c3d.wav"), "name"),
    "prefixed": (lambda d: str(d / "rec" / "xrec-20261130T101500Z-0a1b2c3d.wav"), "name"),
    "unicode_digit": (lambda d: str(d / "rec" / "rec-\u06620261130T101500Z-0a1b2c3d.wav"), "name"),
    "id_then_wav": (lambda d: str(d / "rec" / "rec-20261130T180000Z-abcdef01.wav.wav"), "name"),  # a valid id, then more, and still .wav
    "id_then_a_character": (lambda d: str(d / "rec" / "rec-20261130T180000Z-abcdef01x.wav"), "name"),
    "missing_parent": (lambda d: str(d / "nope" / NAME), "directory"),
    "parent_is_a_file": (lambda d: str(d / "afile" / NAME), "directory"),
    "file_exists": (lambda d: str(d / "rec" / NAME), "exists"),
    "part_exists": (lambda d: str(d / "rec" / NAME), "exists"),
}


@pytest.mark.parametrize("case", list(REFUSALS))
def test_worker_refuses_record_to_outside_pattern(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str) -> None:
    session = _Listen(tmp_path, monkeypatch)
    recordings = session.directory
    (tmp_path / "afile").write_bytes(b"not a directory")
    if case == "file_exists":
        (recordings / NAME).write_bytes(b"keep")
    if case == "part_exists":
        _part(recordings / NAME).write_bytes(b"keep")
    before = {name: (recordings / name).read_bytes() for name in _files(recordings)}
    value, fragment = REFUSALS[case]

    code, lines, log = session.run(_request(record_to=value(tmp_path)))

    assert code == 0 and log == ""
    (refusal,) = lines
    assert refusal == {"v": 1, "id": REQUEST_ID, "ok": False, "error": "bad_request", "detail": refusal["detail"]}, refusal
    assert fragment in refusal["detail"], refusal["detail"]
    assert session.events == ["refusal"]  # nothing was opened and nothing analysed
    assert {name: (recordings / name).read_bytes() for name in _files(recordings)} == before  # nothing written, nothing overwritten
    good = recordings / OTHER_NAME  # premise: the same directory takes a well-formed name
    _, answered, _ = session.run(_request(record_to=str(good)))
    assert answered[-1]["ok"] is True and answered[-1]["recording"]["path"] == str(good) and good.exists(), answered[-1]


def test_the_script_refuses_a_bad_record_to_without_opening_anything(tmp_path: Path) -> None:
    profile = tmp_path / "hearing.json"
    profile.write_text(json.dumps(PROFILE), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-I", str(WORKER_PATH), "--profile", str(profile)], input=_request(record_to=f"rec/{NAME}"), capture_output=True, timeout=60,
    )
    assert result.returncode == 0 and result.stderr == b"" and result.stdout.count(b"\n") == 1 and result.stdout.isascii()
    reply = json.loads(result.stdout)
    assert (reply["ok"], reply["error"], reply["id"]) == (False, "bad_request", REQUEST_ID) and "absolute" in reply["detail"]


# --------------------------------------------------------------------------- #
# When the worker writes
# --------------------------------------------------------------------------- #
OUTCOMES = {
    "written": ({}, {}, None),
    "analysis_failed": ({"analysis_error": RuntimeError("librosa blew up")}, {}, "analysis_failed"),
    "unsupported_rate": ({"rate": 4000}, {}, "unsupported"),  # build_reply refuses an input outside 8000 to 192000 Hz
    "too_many_frames": ({"frames": 8001}, {}, "unsupported"),
    "device_lost": ({"finish_error": worker.WorkerError("device_lost", "the stream died")}, {}, "device_lost"),
    "pitch_range_refused": ({}, {"fmin_hz": 100.0}, "bad_request"),  # outside the profile's range: refused before the input opens
}


@pytest.mark.parametrize("outcome", list(OUTCOMES))
def test_worker_writes_after_success_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, outcome: str) -> None:
    options, fields, refusal = OUTCOMES[outcome]
    session = _Listen(tmp_path, monkeypatch, **options)

    code, lines, _log = session.run(_request(record_to=str(session.target), **fields))

    assert code == 0
    if refusal is not None:
        assert lines[-1]["ok"] is False and lines[-1]["error"] == refusal, lines[-1]
        assert "write" not in session.events and _files(session.directory) == []  # a refused listen keeps neither the file nor a .part
        return
    # the device is closed, the analysis has run, and then the file is written, and only then is the reply sent
    assert session.events == ["start", "listening", "finish", "close", "captured", "analyse", "write", "reply"]
    assert session.seen["reply"] == ([NAME], True, False)  # on disk, and no .part left, when the reply line is written
    assert lines[-1]["ok"] is True
    assert lines[-1]["recording"] == {"path": str(session.target), "frames": 6, "sample_rate": RATE, "channels": 1, "bytes": 44 + 18}
    assert _read_wav(session.target) == ((1, 3, RATE, 6), SAMPLES_PCM24)


def test_killed_listen_leaves_no_recording(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A kill lands while the input is open or while the analysis runs, and by then the worker has written nothing: the file comes after the
    analysis, and the reply after the file. (What a kill after the write leaves is the vessel's to discard: see the listener tests below.)"""
    session = _Listen(tmp_path, monkeypatch)
    code, lines, _log = session.run(_request(record_to=str(session.target)))
    assert code == 0 and lines[-1]["ok"] is True and session.target.exists()  # premise: this listen does write, in the end
    assert session.events.index("write") > session.events.index("analyse")
    for moment in ("start", "listening", "finish", "close", "captured", "analyse", "write"):
        assert session.seen[moment] == ([], False, False), moment  # neither the file nor a .part at any moment before the write


@pytest.mark.parametrize("how", ["encode_unsupported", "encode_value_error", "client_gone"])
def test_a_failed_listen_after_the_write_removes_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    """The write comes before the reply is sent, so a listen that fails after it must take the file back: a refusal carries no recording, and a
    reply nobody is left to read has no file behind it."""
    session = _Listen(tmp_path, monkeypatch, broken_pipe=how == "client_gone")
    written: list[str] = []
    refusal_for = {
        "encode_unsupported": (worker.WorkerError("unsupported", "a reply line would be too long"), "unsupported"),
        "encode_value_error": (ValueError("a number the wire cannot carry"), "analysis_failed"),
    }
    real_write, real_encode = worker.write_recording, worker.encode_line

    def writing(path: str, data: Any, sample_rate: int) -> dict[str, Any]:
        recording = real_write(path, data, sample_rate)
        written.append(path)
        return recording

    def encode(body: Any) -> bytes:  # the reply the analysis alone gives is carried; the same reply with the recording is not
        if "recording" in body and how in refusal_for:
            raise refusal_for[how][0]
        return real_encode(body)

    monkeypatch.setattr(worker, "write_recording", writing)
    monkeypatch.setattr(worker, "encode_line", encode)

    code, lines, log = session.run(_request(record_to=str(session.target)))

    assert code == 0 and written == [str(session.target)], "premise: the file was written before the reply failed"
    assert _files(session.directory) == []
    if how == "client_gone":
        assert "the listener closed the pipe" in log and lines[-1].get("event") == "captured"  # the reply never reached the pipe
    else:
        assert lines[-1]["ok"] is False and "recording" not in lines[-1] and lines[-1]["error"] == refusal_for[how][1]


@pytest.mark.parametrize("breaker", ["part_is_a_directory", "fsync", "replace", "conversion"])
def test_write_failure_keeps_the_job_result(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, breaker: str) -> None:
    session = _Listen(tmp_path, monkeypatch)
    _, plain, _ = session.run(_request())  # the same listen with no record_to: what the job's result is
    assert "recording" not in plain[-1]

    def refuse(*_args: Any) -> None:
        raise OSError("the disk is full " * 40)

    def explode(np_: Any, samples: Any) -> bytes:
        raise MemoryError("a capture too large to convert")

    if breaker == "part_is_a_directory":  # a .part that appears after the request was checked: the exclusive open refuses it
        session.on_analyse = lambda: os.mkdir(_part(session.target))
    elif breaker == "conversion":
        monkeypatch.setattr(worker, "_pcm24_bytes", explode)
    else:
        monkeypatch.setattr(os, breaker, refuse)

    code, lines, _log = session.run(_request(record_to=str(session.target)))

    reply = lines[-1]
    assert code == 0 and reply["ok"] is True and set(reply) == set(S1_REPLY_KEYS) | {"recording"}
    assert set(reply["recording"]) == {"error", "detail"} and reply["recording"]["error"] == "write_failed"
    assert 0 < len(reply["recording"]["detail"]) <= 300
    assert {key: value for key, value in reply.items() if key != "recording"} == plain[-1]  # the measurements are the job, and the job succeeded
    decoded = decode_line(session.last_line(), REQUEST_ID)
    assert isinstance(decoded, ListenReply) and decoded.recording == RecordingFailed("write_failed", reply["recording"]["detail"])
    assert not session.target.exists()
    # no .part of the worker's is left; a .part it did not make is not its to remove
    assert _files(session.directory) == ([NAME + ".part"] if breaker == "part_is_a_directory" else [])


# --------------------------------------------------------------------------- #
# The WAV helper
# --------------------------------------------------------------------------- #
def test_the_recording_is_written_to_part_synced_then_renamed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = _recording_dir(tmp_path) / NAME
    events: list[tuple[Any, ...]] = []
    real_fsync, real_replace = os.fsync, os.replace

    def fsync(descriptor: int) -> None:
        events.append(("fsync", _part(target).exists(), target.exists()))
        real_fsync(descriptor)

    def replace(source: Any, destination: Any) -> None:
        events.append(("replace", str(source), str(destination), Path(source).exists(), target.exists()))
        real_replace(source, destination)

    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "replace", replace)
    recording = worker.write_recording(str(target), SAMPLES, RATE)
    assert events == [("fsync", True, False), ("replace", str(_part(target)), str(target), True, False)]
    assert recording == {"path": str(target), "frames": 6, "sample_rate": RATE, "channels": 1, "bytes": 44 + 18}
    assert _files(target.parent) == [NAME] and _read_wav(target) == ((1, 3, RATE, 6), SAMPLES_PCM24)


def test_an_empty_capture_is_a_valid_recording(tmp_path: Path) -> None:
    target = _recording_dir(tmp_path) / NAME
    recording = worker.write_recording(str(target), np.zeros(0, dtype=np.float32), 8000)
    assert recording == {"path": str(target), "frames": 0, "sample_rate": 8000, "channels": 1, "bytes": 44}
    assert _read_wav(target) == ((1, 3, 8000, 0), b"")


def test_the_recording_is_written_with_wave_and_not_soundfile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("write_clip is soundfile's: a recording is written with wave, as the music host's is")

    monkeypatch.setattr(worker, "write_clip", forbidden)
    monkeypatch.setitem(sys.modules, "soundfile", None)  # `import soundfile` raises ImportError
    target = _recording_dir(tmp_path) / NAME
    assert worker.write_recording(str(target), SAMPLES, RATE)["bytes"] == 44 + 18


@pytest.mark.parametrize("breaker", ["fsync", "replace", "conversion", "missing_directory"])
def test_a_failed_write_is_reported_and_leaves_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, breaker: str) -> None:
    target = _recording_dir(tmp_path) / NAME

    def refuse(*_args: Any) -> None:
        raise OSError("the disk is full " * 40)

    def explode(np_: Any, samples: Any) -> bytes:
        raise MemoryError("a capture too large to convert")

    if breaker == "conversion":
        monkeypatch.setattr(worker, "_pcm24_bytes", explode)
    elif breaker == "missing_directory":
        target = tmp_path / "gone" / NAME
    else:
        monkeypatch.setattr(os, breaker, refuse)
    recording = worker.write_recording(str(target), SAMPLES, RATE)
    assert set(recording) == {"error", "detail"} and recording["error"] == "write_failed"
    assert 0 < len(recording["detail"]) <= 300
    if breaker == "fsync":
        assert recording["detail"].startswith("OSError: the disk is full") and len(recording["detail"]) == 300  # cut at the wire's limit
    assert _files(tmp_path / "rec") == []


def test_write_recording_never_overwrites_or_removes_a_part_it_did_not_create(tmp_path: Path) -> None:
    target = _recording_dir(tmp_path) / NAME
    _part(target).write_bytes(b"someone else's")
    recording = worker.write_recording(str(target), SAMPLES, RATE)
    assert recording["error"] == "write_failed"
    assert _part(target).read_bytes() == b"someone else's" and not target.exists()


PCM24_BATTERY = [0.0, -0.0, 1.0, -1.0, 0.5, -0.5, 0.25, 0.123456789, -0.987654321, 1e-9, -1e-9, 2.0, -2.0, float("inf"), float("-inf"), float("nan")]


def test_both_workers_write_identical_pcm24(tmp_path: Path) -> None:
    rng = np.random.default_rng(1378)
    arrays = [
        SAMPLES,
        np.array(PCM24_BATTERY, dtype=np.float32),
        np.array(PCM24_BATTERY, dtype=np.float64),
        rng.uniform(-1.2, 1.2, 4096).astype(np.float32),
        rng.uniform(-1.0, 1.0, (512, 2)),  # a stereo render, read in C order
        np.zeros(0, dtype=np.float32),
    ]
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # a NaN is turned into silence, not cast to an integer with a warning
        for samples in arrays:
            assert worker._pcm24_bytes(np, samples) == synth._pcm24_bytes(np, samples)
        assert worker._pcm24_bytes(np, SAMPLES) == SAMPLES_PCM24  # and what both write is the right bytes, not merely the same ones
    assert (worker.PCM24_BYTES, worker.PCM24_FULL_SCALE) == (synth.PCM24_BYTES, synth.PCM24_FULL_SCALE) == (3, 8388607.0)
    hearing_file, synth_file = tmp_path / "hearing.wav", tmp_path / "musichost.wav"
    worker.write_recording(str(hearing_file), arrays[3], RATE)
    synth.write_recording(str(synth_file), synth._pcm24_bytes(np, arrays[3]), RATE, 1)
    assert hearing_file.read_bytes() == synth_file.read_bytes()  # the same samples are the same file, header and all


def test_the_pcm24_helper_uses_the_numpy_it_is_given() -> None:
    used: list[str] = []

    class _Counting:
        def __getattr__(self, name: str) -> Any:
            used.append(name)
            return getattr(np, name)

    worker._pcm24_bytes(_Counting(), np.zeros(2))
    assert "clip" in used  # this file imports no numpy at module level, and the helper takes the caller's


def test_the_workers_copies_of_the_recording_constants_equal_the_protocols() -> None:
    assert worker.RECORDING_CHANNELS == protocol.RECORDING_CHANNELS == 1
    assert worker.RECORDING_NAME.pattern == synth.RECORDING_NAME.pattern
    assert worker.DETAIL_MAX_CHARS == protocol._DETAIL_MAX_CHARS == 300
    assert protocol._PATH_MAX_CHARS == 1024 and protocol._RECORDING_ERRORS == ("write_failed",)


# --------------------------------------------------------------------------- #
# The reply and the decoder
# --------------------------------------------------------------------------- #
GOOD = {"path": "C:\\rec\\x.wav", "frames": 22050, "sample_rate": 44100, "channels": 1, "bytes": 66194}
ERROR_FORM = {"error": "write_failed", "detail": "the disk is full"}


def _line(body: dict[str, Any]) -> bytes:
    return json.dumps(body, separators=(",", ":")).encode("ascii") + b"\n"


def _reply_body(**changes: Any) -> dict[str, Any]:
    return {"v": 1, "id": REQUEST_ID, **copy.deepcopy(DEFAULT_REPLY), **changes}


def _decode(recording: Any) -> ListenReply:
    decoded = decode_line(_line(_reply_body(recording=recording)), REQUEST_ID)
    assert isinstance(decoded, ListenReply)
    return decoded


def test_reply_still_carries_no_samples(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    samples = np.random.default_rng(1378).uniform(-0.9, 0.9, 5 * RATE).astype(np.float32)
    samples[1000] = np.float32(0.123456789)
    session = _Listen(tmp_path, monkeypatch, samples=samples)
    _, lines, _log = session.run(_request(record_to=str(session.target)))
    raw = session.last_line()
    reply = lines[-1]
    assert list(reply) == [*S1_REPLY_KEYS, "recording"] and set(reply["recording"]) == RECORDING_KEYS  # the one new key, last
    assert all(type(value) in (int, str) for value in reply["recording"].values())  # a path and four whole numbers
    assert len(raw) < 2000 and reply["recording"]["bytes"] > 100 * len(raw)  # the audio is on disk, not on the pipe
    decoded = decode_line(raw, REQUEST_ID)
    assert isinstance(decoded, ListenReply) and isinstance(decoded.recording, RecordingWritten)
    assert {field.name for field in dataclasses.fields(RecordingWritten)} == RECORDING_KEYS
    assert "0.1234567" not in raw.decode("ascii") and "0.1234567" not in repr(decoded)  # no sample value reaches the wire or the result


def test_a_path_with_non_ascii_characters_is_written_and_echoed_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "Zo\u00eb").mkdir()
    session = _Listen(tmp_path / "Zo\u00eb", monkeypatch)
    asked = str(session.target)
    assert not asked.isascii()  # premise
    _, lines, _log = session.run(_request(record_to=asked))
    raw = session.last_line()
    assert raw.isascii() and lines[-1]["recording"]["path"] == asked and session.target.exists()  # escaped on the wire, the same text off it
    decoded = decode_line(raw, REQUEST_ID)
    assert isinstance(decoded, ListenReply) and decoded.recording == RecordingWritten(asked, 6, RATE, 1, 44 + 18)
    assert listener_module._recording_matches(decoded.recording, asked)  # so the listener's comparison holds


def test_decoder_validates_recording_field() -> None:
    assert _decode(GOOD).recording == RecordingWritten(**GOOD)
    assert _decode(ERROR_FORM).recording == RecordingFailed(**ERROR_FORM)
    assert _decode(None).recording is None
    assert _decode({**GOOD, "frames": 0}).recording == RecordingWritten(**{**GOOD, "frames": 0})  # an empty capture is a valid WAV
    assert _decode({**GOOD, "path": "p" * 1024}).recording == RecordingWritten(**{**GOOD, "path": "p" * 1024})
    assert _decode({**ERROR_FORM, "detail": "x" * 300}).recording == RecordingFailed("write_failed", "x" * 300)
    assert _decode({**GOOD, "sha256": "ignored"}).recording == RecordingWritten(**GOOD)  # a later worker may add fields
    assert _decode({**ERROR_FORM, "hint": "ignored"}).recording == RecordingFailed(**ERROR_FORM)
    assert type(_decode(GOOD).recording) is RecordingWritten and dataclasses.is_dataclass(RecordingFailed)
    bad: list[Any] = [[], "x", 7, True, {}, {"samples": [0.1]}, {**GOOD, "path": 5}, {**GOOD, "path": "p" * 1025}]
    for key in ("frames", "sample_rate", "channels", "bytes"):
        bad += [{**GOOD, key: value} for value in (-1, True, 1.5, "100", None)]
        bad.append({name: value for name, value in GOOD.items() if name != key})
    bad += [{**GOOD, "bytes": 0}, {**GOOD, "sample_rate": 48000}, {**GOOD, "channels": 2}, {**GOOD, "channels": 0}]
    bad += [
        {"error": "write_failed"}, {"detail": "x"}, {"error": "other", "detail": "x"}, {"error": None, "detail": "x"},
        {"error": "write_failed", "detail": 5}, {"error": "write_failed", "detail": "x" * 301}, {**GOOD, **ERROR_FORM},
    ]
    for recording in bad:
        with pytest.raises(ValueError):
            _decode(recording)
    with pytest.raises(ValueError, match="recording.sample_rate"):
        _decode({**GOOD, "sample_rate": 48000})  # the rate of the analysis, which the file must be at
    with pytest.raises(ValueError, match="recording.channels"):
        _decode({**GOOD, "channels": 2})


def test_a_refusal_ignores_a_recording_and_a_reply_without_one_decodes_as_before() -> None:
    refusal = {"v": 1, "id": REQUEST_ID, "ok": False, "error": "analysis_failed", "detail": "x"}
    for recording in (GOOD, ERROR_FORM, None, "not even an object", [1, 2, 3]):
        assert decode_line(_line({**refusal, "recording": recording}), REQUEST_ID) == ListenRefusal("analysis_failed", "x")
    plain = decode_line(_line(_reply_body()), REQUEST_ID)
    assert isinstance(plain, ListenReply) and plain.recording is None


# --------------------------------------------------------------------------- #
# The listener over the stand-in worker
# --------------------------------------------------------------------------- #
@pytest.fixture
def listeners(tmp_path: Path) -> Iterator[Callable[..., HearingListener]]:
    """``make(*options)``: the real listener over the stand-in worker, started through a launcher that hands it its options."""
    made: list[HearingListener] = []

    def make(*options: str) -> HearingListener:
        script = tmp_path / f"worker-{len(made)}.py"
        script.write_text(
            f"import runpy, sys\nsys.argv[1:1] = {list(options)!r}\nrunpy.run_path({str(FAKE_PATH)!r}, run_name='__main__')\n", encoding="utf-8",
        )
        listener = HearingListener(python_path=PYTHON, profile_path=str(tmp_path / "hearing.json"), worker_script=str(script))
        made.append(listener)
        return listener

    yield make
    for listener in made:
        listener.close()


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[subprocess.Popen[bytes]]:
    """Every process the listener starts."""
    real = subprocess.Popen
    made: list[subprocess.Popen[bytes]] = []

    def recording(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real(*args, **kwargs)
        made.append(proc)
        return proc

    monkeypatch.setattr(listener_module.subprocess, "Popen", recording)
    return made


async def _listen(listener: HearingListener, *, record_to: Any = None, on_captured: Callable[[Any], None] | None = None) -> ListenOutcome:
    return await asyncio.wait_for(
        listener.listen(
            max_s=1.0,
            until="phrase_end",
            on_listening=lambda event: None,
            on_captured=on_captured or (lambda event: None),
            record_to=record_to,
        ),
        60,
    )


def _frames_with(tmp_path: Path, **changes: Any) -> Path:
    """A reply file for the stand-in's ``--frames``: its default reply, with ``changes`` on top."""
    path = tmp_path / "reply.json"
    path.write_text(json.dumps({**copy.deepcopy(DEFAULT_REPLY), **changes}), encoding="utf-8")
    return path


def _written(path: str) -> dict[str, Any]:
    return {"path": path, "frames": 2205, "sample_rate": 44100, "channels": 1, "bytes": 44 + 3 * 2205}


async def test_the_listener_asks_for_the_recording_and_returns_what_the_worker_wrote(tmp_path: Path, listeners: Any) -> None:
    target = _recording_dir(tmp_path) / NAME
    request = tmp_path / "request.json"
    outcome = await _listen(listeners("--write-wav", "--record", str(request)), record_to=str(target))
    sent = json.loads(request.read_text(encoding="utf-8"))
    assert sent.pop("record_to") == str(target) and sent.pop("id")
    assert sent == {"v": 1, "op": "listen", "max_s": 1.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None}
    assert outcome.status == "ok" and outcome.reply is not None and outcome.ended_by == "phrase_end"
    assert outcome.reply.recording == RecordingWritten(str(target), frames=2205, sample_rate=44100, channels=1, bytes=44 + 3 * 2205)
    assert len(outcome.reply.frames.f0_hz) == 43  # the measurements arrive as they did before
    assert _read_wav(target)[0] == (1, 3, 44100, 2205) and _files(target.parent) == [NAME]


async def test_a_write_failure_is_an_ok_listen_with_the_failure_form(tmp_path: Path, listeners: Any) -> None:
    target = _recording_dir(tmp_path) / NAME
    outcome = await _listen(listeners("--write-fail"), record_to=str(target))
    assert outcome.status == "ok" and outcome.reply is not None  # the listen succeeded
    assert outcome.reply.recording == RecordingFailed("write_failed", "fake hearing worker: the write failed")
    assert len(outcome.reply.frames.f0_hz) == 43 and _files(target.parent) == []


async def test_a_listen_without_record_to_sends_s1s_request_and_gets_s1s_reply(tmp_path: Path, listeners: Any) -> None:
    request = tmp_path / "request.json"
    outcome = await asyncio.wait_for(
        listeners("--write-wav", "--record", str(request)).listen(
            max_s=7.5, until="window_end", on_listening=lambda event: None, on_captured=lambda event: None,
        ),
        60,
    )  # a stand-in that can write is not asked to, and says nothing of it
    raw = request.read_bytes()
    assert raw == _s1_line(json.loads(raw)["id"], 7.5, "window_end", None, None) and b"record_to" not in raw
    assert outcome.status == "ok" and outcome.reply is not None and outcome.reply.recording is None


# the reply the stand-in sends as "recording" (None: none at all), whether record_to was given, and what the log must say
VIOLATIONS = {
    "a_recording_nobody_asked_for": (lambda target, other: {"recording": _written(other)}, False, "does not match the request"),
    "a_failure_nobody_asked_for": (lambda target, other: {"recording": ERROR_FORM}, False, "does not match the request"),
    "none_when_one_was_asked_for": (lambda target, other: {}, True, "does not match the request"),
    "null_when_one_was_asked_for": (lambda target, other: {"recording": None}, True, "does not match the request"),
    "a_file_at_another_path": (lambda target, other: {"recording": _written(other)}, True, "does not match the request"),
    "a_file_of_two_channels": (lambda target, other: {"recording": {**_written(target), "channels": 2}}, True, "fails the wire"),
}


@pytest.mark.parametrize("case", list(VIOLATIONS))
async def test_a_recording_that_does_not_match_the_request_is_a_violation(
    tmp_path: Path, listeners: Any, caplog: pytest.LogCaptureFixture, case: str,
) -> None:
    changes, asked, problem = VIOLATIONS[case]
    target, other = str(_recording_dir(tmp_path) / NAME), str(_recording_dir(tmp_path) / OTHER_NAME)
    listener = listeners("--frames", str(_frames_with(tmp_path, **changes(target, other))))
    with caplog.at_level(logging.WARNING, logger="probos.audio.hearing.listener"):
        outcome = await _listen(listener, record_to=target if asked else None)
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("failed", None, "failed")
    assert any("broke the protocol" in record.getMessage() and problem in record.getMessage() for record in caplog.records), caplog.text


def test_recording_matches_the_request_in_every_case() -> None:
    written = RecordingWritten("p", 1, 44100, 1, 50)
    failed = RecordingFailed("write_failed", "x")
    matches = listener_module._recording_matches
    cases = [
        (None, None, True), (written, None, False), (failed, None, False),  # nothing was asked for
        (None, "p", False), (written, "p", True), (dataclasses.replace(written, path="q"), "p", False), (failed, "p", True),
    ]
    assert [matches(recording, asked) for recording, asked, _ in cases] == [expected for _, _, expected in cases]


@pytest.mark.parametrize("bad", [5, b"x", ["x"], "x" * 1025])
async def test_an_invalid_record_to_never_starts_a_worker(
    tmp_path: Path, listeners: Any, monkeypatch: pytest.MonkeyPatch, bad: Any,
) -> None:
    def refuse_to_start(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("a worker must not be started for a request the encoder refuses")

    monkeypatch.setattr(listener_module.subprocess, "Popen", refuse_to_start)
    listener = listeners()
    outcome = await _listen(listener, record_to=bad)
    assert (outcome.status, outcome.reply) == ("failed", None) and "record_to" in outcome.detail and listener.listening is False


def _marked(timeline: Path, name: str) -> bool:
    """Whether the stand-in has written its ``--timeline`` mark ``name``."""
    try:
        return f'"{name}"' in timeline.read_text(encoding="utf-8")
    except OSError:
        return False


async def test_a_kill_during_the_analysis_keeps_no_recording(tmp_path: Path, listeners: Any, spawned: list[subprocess.Popen[bytes]]) -> None:
    target = _recording_dir(tmp_path) / NAME
    timeline = tmp_path / "timeline.jsonl"
    listener = listeners("--write-wav", "--reply-delay", "30", "--timeline", str(timeline))  # its analysis takes 30 s
    task = asyncio.create_task(_listen(listener, record_to=str(target)))
    deadline = time.monotonic() + 30
    while not _marked(timeline, "reply_delay_began_at"):  # the stand-in has captured and its analysis has begun
        assert time.monotonic() < deadline, "the stand-in never began its analysis"
        await asyncio.sleep(0.02)
    await asyncio.sleep(0.5)  # a stand-in that wrote its file ahead of the analysis would have done it by now
    listener.kill("muted")
    outcome = await asyncio.wait_for(task, 30)
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("muted", None, "muted")
    assert spawned[0].wait(timeout=10) != 0  # a kill, not an orderly exit
    assert _files(target.parent) == []


@pytest.mark.process_timing(
    reason="AD-1378 S2: the worker's reply line must reach the loop's queue within the 0.5 s the callback holds the loop after the file appears"
)
async def test_a_kill_after_the_write_still_discards_the_listen(tmp_path: Path, listeners: Any) -> None:
    """A kill after the reply is read is still the outcome (S1), so the caller discards: the listener leaves the file where the worker put it."""
    loop = asyncio.get_running_loop()
    target = _recording_dir(tmp_path) / NAME

    def on_captured(event: Any) -> None:
        deadline = time.monotonic() + 30
        while not target.exists() and time.monotonic() < deadline:
            time.sleep(0.01)  # the loop is held while the stand-in writes the file and sends its reply ...
        time.sleep(0.5)
        loop.call_soon(listener.kill, "muted")  # ... so this kill lands after the reply and before `listen` resumes

    listener = listeners("--write-wav")
    outcome = await _listen(listener, record_to=str(target), on_captured=on_captured)
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("muted", None, "muted")
    assert _files(target.parent) == [NAME]  # the listener removes nothing: the file is the caller's to discard


# --------------------------------------------------------------------------- #
# The stand-in worker
# --------------------------------------------------------------------------- #
@pytest.fixture
def double() -> Iterator[Callable[..., Session]]:
    sessions: list[Session] = []

    def start(*args: str) -> Session:
        sessions.append(Session(*args))
        return sessions[-1]

    yield start
    for session in sessions:
        session.kill()


def _three_lines(session: Session) -> dict[str, Any]:
    """The third line the stand-in prints: after ``listening`` and ``captured``, its reply or refusal."""
    lines = [session.next() for _ in range(3)]
    assert lines[-1] is not None and [line["event"] for line in lines[:2] if line] == ["listening", "captured"], lines
    return lines[-1]


def test_the_double_writes_a_wav_where_the_request_names_one(tmp_path: Path, double: Callable[..., Session]) -> None:
    target = _recording_dir(tmp_path) / NAME
    analysis = {**DEFAULT_REPLY["analysis"], "sample_rate": 48000}
    session = double("--write-wav", "--frames", str(_frames_with(tmp_path, analysis=analysis)))
    session.send(_request(record_to=str(target)))
    reply = _three_lines(session)
    assert reply["ok"] is True
    assert reply["recording"] == {"path": str(target), "frames": 2400, "sample_rate": 48000, "channels": 1, "bytes": 44 + 3 * 2400}
    assert reply["recording"]["sample_rate"] == reply["analysis"]["sample_rate"]  # the rate of the reply's own analysis
    shape, data = _read_wav(target)
    assert shape == (1, 3, 48000, 2400) and len(data) == 3 * 2400
    assert _files(target.parent) == [NAME]  # no .part left
    session.close_stdin()
    assert session.next() is None and session.finish() == 0


@pytest.mark.parametrize(
    ("options", "asked", "expected"),
    [
        (("--write-wav",), False, "nothing"),
        ((), True, "nothing"),
        (("--write-fail",), True, "failure"),
        (("--write-wav", "--write-fail"), True, "failure"),
        (("--write-wav", "--fail", "analysis_failed"), True, "refusal"),
    ],
    ids=["no_record_to", "no_write_option", "write_fail", "write_fail_wins", "refused"],
)
def test_the_double_writes_only_what_it_is_asked_and_never_for_a_refusal(
    tmp_path: Path, double: Callable[..., Session], options: tuple[str, ...], asked: bool, expected: str,
) -> None:
    target = _recording_dir(tmp_path) / NAME
    session = double(*options)
    session.send(_request(**({"record_to": str(target)} if asked else {})))
    reply = _three_lines(session)
    if expected == "refusal":
        assert reply["ok"] is False and "recording" not in reply
    elif expected == "failure":
        assert reply["ok"] is True and reply["recording"] == {"error": "write_failed", "detail": "fake hearing worker: the write failed"}
    else:
        assert reply["ok"] is True and "recording" not in reply  # a reply that says nothing of a recording that was asked for
    assert _files(target.parent) == []


def test_the_double_does_not_write_for_a_refusal_in_its_frames_file(tmp_path: Path, double: Callable[..., Session]) -> None:
    target = _recording_dir(tmp_path) / NAME
    session = double("--write-wav", "--frames", str(_frames_with(tmp_path, ok=False, error="analysis_failed", detail="from the file")))
    session.send(_request(record_to=str(target)))
    reply = _three_lines(session)
    assert reply["ok"] is False and reply["error"] == "analysis_failed" and "recording" not in reply
    assert _files(target.parent) == []


def test_the_double_and_the_worker_agree_on_a_recording_reply(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, double: Callable[..., Session]) -> None:
    session = _Listen(tmp_path, monkeypatch)
    _, lines, _log = session.run(_request(record_to=str(session.target)))
    real = lines[-1]
    other = tmp_path / "double-dir"
    other.mkdir()
    target = _recording_dir(other) / NAME
    stand_in = double("--write-wav")
    stand_in.send(_request(record_to=str(target)))
    fake = _three_lines(stand_in)
    assert list(fake) == list(real) and list(fake["recording"]) == list(real["recording"])  # the same fields, in the same order
    assert {key: type(value) for key, value in fake["recording"].items()} == {key: type(value) for key, value in real["recording"].items()}
    for body in (real, fake):
        decoded = decode_line(_line(body), REQUEST_ID)
        assert isinstance(decoded, ListenReply) and isinstance(decoded.recording, RecordingWritten)
