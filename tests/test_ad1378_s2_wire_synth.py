"""AD-1378 S2 (#1935), L3a: ``record_to`` on the music host's ``play``, the WAV it writes, and the client's check of what it says it wrote.

The worker runs as ``tests/fixtures/fake_musichost_worker.py`` runs it: the real serve loop with a stand-in engine, whose ``--write-wav`` writes
through the worker's own ``write_recording`` (the real ``.part``, fsync and rename). The part that is the real engine's (``PedalboardEngine.play``)
runs in this process with its device and render stubbed, as S0's tests stub them. No audio device, plug-in or ``pedalboard`` is touched. The
hearing side is L3b's (``test_ad1378_s2_wire_hearing.py``).
"""

from __future__ import annotations

import dataclasses
import importlib.util
import io
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import wave
import warnings
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

import probos.audio.expressive.host_client as hc
import probos.audio.expressive.protocol as protocol
from probos.audio.expressive.phrase import Phrase, validate_phrase
from probos.audio.expressive.protocol import decode_reply, encode_request, run_contract

REPO = Path(__file__).resolve().parents[1]
WORKER_PATH = REPO / "scripts" / "musichost_worker.py"
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
WAIT_S = 20.0
NAME = "rec-20261130T101500Z-0a1b2c3d.wav"
S0_PLAY_KEYS = {"v", "id", "ok", "played_s", "peak_dbfs", "peak_scaled", "control_events", "started_ns", "ended_ns"}
RECORDING_KEYS = {"path", "frames", "sample_rate", "channels", "bytes"}


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = _load("musichost_worker_for_the_wire_tests", WORKER_PATH)
fake = _load("fake_musichost_worker_for_the_wire_tests", FAKE_PATH)


def _wire_phrase(**changes: Any) -> dict[str, Any]:
    """One note, no click: 0.5 s and a 0.5 s tail, so the stand-in sleeps 0.01 s."""
    phrase: dict[str, Any] = {
        "notes": [{"pitch": 62, "start_s": 0.0, "dur_s": 0.5, "vel": 80, "join": False}],
        "curves": [],
        "click": None,
        "tail_s": 0.5,
    }
    phrase.update(changes)
    return phrase


def _s0_line(request_id: str, wire: dict[str, Any]) -> bytes:
    """S0's play request exactly as ``encode_request`` wrote it before this change."""
    body = {"v": 1, "id": request_id, "op": "play", "phrase": wire}
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"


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


# --------------------------------------------------------------------------- #
# The stand-in worker as a subprocess
# --------------------------------------------------------------------------- #
class _Process:
    """The stand-in worker speaking the protocol over its pipes. Requests are raw JSON lines, so a test may send a value the encoder would drop."""

    def __init__(self, args: list[str], directory: Path) -> None:
        self.directory = directory
        self._stderr_path = directory / "stderr.log"
        self._stderr = self._stderr_path.open("wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-I", str(FAKE_PATH), *args],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._stderr, cwd=directory,
        )
        self._lines: queue.Queue[bytes | None] = queue.Queue()
        self._seen: dict[str, bytes] = {}
        self._pump = threading.Thread(target=self._read, daemon=True)
        self._pump.start()

    def _read(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self._lines.put(line)
        self._lines.put(None)

    def send(self, op: str, **fields: Any) -> str:
        assert self.proc.stdin is not None
        request_id = uuid.uuid4().hex
        self.proc.stdin.write(json.dumps({"v": 1, "id": request_id, "op": op, **fields}).encode("ascii") + b"\n")
        self.proc.stdin.flush()
        return request_id

    def reply(self, request_id: str) -> bytes:
        deadline = time.monotonic() + WAIT_S
        while request_id not in self._seen:
            try:
                line = self._lines.get(timeout=max(deadline - time.monotonic(), 0.01))
            except queue.Empty:
                raise AssertionError(f"no reply to {request_id} within {WAIT_S:g} s; stderr:\n{self.stderr()}") from None
            if line is None:
                raise AssertionError(f"stdout closed before the reply to {request_id}; stderr:\n{self.stderr()}")
            self._seen[json.loads(line)["id"]] = line
        return self._seen.pop(request_id)

    def ask(self, op: str, **fields: Any) -> dict[str, Any]:
        return json.loads(self.reply(self.send(op, **fields)))

    def wait_until_playing(self) -> None:
        deadline = time.monotonic() + WAIT_S
        while self.ask("health").get("state") != "playing":
            assert time.monotonic() < deadline, f"the play never started; stderr:\n{self.stderr()}"
            time.sleep(0.02)

    def stderr(self) -> str:
        return self._stderr_path.read_text(encoding="utf-8", errors="replace")

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=WAIT_S)
        self._pump.join(timeout=WAIT_S)
        for stream in (self.proc.stdin, self.proc.stdout):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        self._stderr.close()


@pytest.fixture
def start(tmp_path: Path) -> Any:
    """``start(*options, **host_config_overrides)``: a stand-in worker on a fresh host.json."""
    started: list[_Process] = []

    def _start(*options: str, **config: Any) -> _Process:
        directory = tmp_path / f"run{len(started)}"
        directory.mkdir()
        host = fake.write_host_config(directory, **config)
        process = _Process(["--host-config", str(host), *options], directory)
        started.append(process)
        return process

    yield _start
    for process in started:
        process.close()


# --------------------------------------------------------------------------- #
# The client over the stand-in worker
# --------------------------------------------------------------------------- #
@dataclasses.dataclass(frozen=True)
class _Perf:
    """What ``encode_play`` reads from a performance: its curves and one join per note."""

    curves: tuple[Any, ...] = ()
    joins: tuple[bool, ...] = (False,)


def _phrase() -> Phrase:
    raw = {"tempo_bpm": 240, "key": "C", "count_in_beats": 0, "click": False, "notes": [{"pitch": "A4", "beat": 0, "beats": 1}]}
    phrase = validate_phrase(raw, pitch_range=(30, 110), max_seconds=45.0)
    assert isinstance(phrase, Phrase), phrase
    return phrase


class _Hosts:
    """Clients over the stand-in worker; ``lines`` is every request line the clients wrote to a pipe."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp_path = tmp_path
        temp_root = tmp_path / "host-tmp"
        temp_root.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(temp_root))  # a client's private directory lands here
        self.config = fake.write_host_config(tmp_path)
        self.lines: list[bytes] = []
        self.clients: list[hc.MusicHostClient] = []
        real_write = hc._Worker.write

        def write(worker_: Any, line: bytes) -> None:
            real_write(worker_, line)
            self.lines.append(line)

        monkeypatch.setattr(hc._Worker, "write", write)

    def client(self, *options: str) -> hc.MusicHostClient:
        script = self.tmp_path / f"worker-{len(self.clients)}.py"
        script.write_text(
            f"import runpy, sys\nsys.argv[1:1] = {list(options)!r}\nrunpy.run_path({str(FAKE_PATH)!r}, run_name='__main__')\n",
            encoding="utf-8",
        )
        client = hc.MusicHostClient(python_path=sys.executable, host_config_path=str(self.config), worker_script=str(script))
        self.clients.append(client)
        return client

    def requests(self, op: str) -> list[bytes]:
        return [line for line in self.lines if json.loads(line)["op"] == op]


@pytest.fixture
def hosts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    harness = _Hosts(tmp_path, monkeypatch)
    yield harness
    for client in harness.clients:
        client.close()


# --------------------------------------------------------------------------- #
# The request
# --------------------------------------------------------------------------- #
def test_record_to_absent_is_byte_identical_request(hosts: _Hosts, monkeypatch: pytest.MonkeyPatch) -> None:
    fixed = uuid.UUID(int=0x1234)
    wire = _wire_phrase()
    expected = _s0_line(fixed.hex, wire)
    with monkeypatch.context() as patched:
        patched.setattr(protocol.uuid, "uuid4", lambda: fixed)
        assert encode_request("play", phrase=wire) == (fixed.hex, expected)
        assert encode_request("play", phrase=wire, record_to=None) == (fixed.hex, expected)  # None is left out, never sent as null
        named = json.loads(encode_request("play", phrase=wire, record_to="C:\\rec\\x.wav")[1])
        assert named == {"v": 1, "id": fixed.hex, "op": "play", "phrase": wire, "record_to": "C:\\rec\\x.wav"}
        assert json.loads(encode_request("probe", controls=None)[1])["controls"] is None  # only the optional field is dropped
    assert b"record_to" not in expected
    assert run_contract(hosts.client()) == []  # run_contract is unchanged, and none of its lines carries the field
    assert hosts.lines and all(b"record_to" not in line for line in hosts.lines)


async def test_the_client_sends_no_record_to_unless_given(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client("--write-wav")
    assert (await client.play(_phrase(), _Perf())).status == "played"
    (line,) = hosts.requests("play")
    body = json.loads(line)
    assert line == _s0_line(body["id"], body["phrase"])  # S0's bytes, key for key
    target = _recording_dir(tmp_path) / NAME
    assert (await client.play(_phrase(), _Perf(), record_to=target)).status == "played"
    sent = json.loads(hosts.requests("play")[1])
    assert set(sent) == {"v", "id", "op", "phrase", "record_to"} and sent["record_to"] == str(target)


# --------------------------------------------------------------------------- #
# What the worker refuses before a job starts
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
def test_worker_refuses_record_to_outside_pattern(start: Any, case: str) -> None:
    process = start("--write-wav")
    directory = process.directory
    recordings = _recording_dir(directory)
    (directory / "afile").write_bytes(b"not a directory")
    if case == "file_exists":
        (recordings / NAME).write_bytes(b"keep")
    if case == "part_exists":
        _part(recordings / NAME).write_bytes(b"keep")
    before = {name: (recordings / name).read_bytes() for name in _files(recordings)}
    value, fragment = REFUSALS[case]
    value = value(directory)

    reply = process.ask("play", phrase=_wire_phrase(), record_to=value)

    assert reply["ok"] is False and reply["error"] == "bad_request", reply
    assert fragment in reply["detail"], reply["detail"]
    assert {name: (recordings / name).read_bytes() for name in _files(recordings)} == before  # nothing written, nothing overwritten
    assert process.ask("health")["state"] == "idle"  # and no job was started
    good = recordings / "rec-20261130T101501Z-aaaaaaaa.wav"  # premise: the same directory takes a well-formed name
    answered = process.ask("play", phrase=_wire_phrase(), record_to=str(good))
    assert answered["ok"] is True and answered["recording"]["path"] == str(good) and good.exists(), answered


# --------------------------------------------------------------------------- #
# When the worker writes
# --------------------------------------------------------------------------- #
OUT_OF_RANGE = {"notes": [{"pitch": 120, "start_s": 0.0, "dur_s": 0.5, "vel": 80, "join": False}]}


@pytest.mark.parametrize(
    ("options", "changes", "outcome"),
    [
        ((), {}, "played"),
        (("--no-instrument",), {}, "no_instrument"),
        ((), OUT_OF_RANGE, "out_of_range"),
        (("--hang",), {}, "while_playing"),
    ],
    ids=["played", "no_instrument", "out_of_range", "while_playing"],
)
def test_worker_writes_after_success_only(start: Any, options: tuple[str, ...], changes: dict[str, Any], outcome: str) -> None:
    process = start("--write-wav", *options)
    target = _recording_dir(process.directory) / NAME
    request_id = process.send("play", phrase=_wire_phrase(**changes), record_to=str(target))
    if outcome == "while_playing":
        process.wait_until_playing()  # premise: the device play is running
        assert _files(target.parent) == []
        process.ask("stop", target=request_id)
        assert json.loads(process.reply(request_id))["error"] == "cancelled"
        assert _files(target.parent) == []
        return
    reply = json.loads(process.reply(request_id))
    if outcome == "played":
        assert reply["ok"] is True
        assert _files(target.parent) == [NAME]  # on disk when the reply is read, and no .part left
        shape, _frames = _read_wav(target)
        assert shape[:3] == (2, 3, process.ask("hello")["sample_rate"])
    else:
        assert reply["ok"] is False and reply["error"] == outcome
        assert _files(target.parent) == []


@pytest.mark.parametrize("how", ["stop", "crash", "device_stop", "stop_as_the_play_ends"])
def test_cancelled_play_keeps_no_recording(start: Any, tmp_path: Path, how: str) -> None:
    if how in ("stop", "crash"):
        process = start("--write-wav", *(("--hang",) if how == "stop" else ("--crash-at-note", "0")))
        target = _recording_dir(process.directory) / NAME
        request_id = process.send("play", phrase=_wire_phrase(), record_to=str(target))
        if how == "stop":
            process.wait_until_playing()
            process.ask("stop", target=request_id)
            reply = json.loads(process.reply(request_id))
            assert reply["ok"] is False and reply["error"] == "cancelled"
        else:
            assert process.proc.wait(timeout=WAIT_S) == 9  # killed mid-play
        assert _files(target.parent) == []
        return

    target = _recording_dir(tmp_path) / NAME
    cancel = threading.Event()

    def stop(event: threading.Event) -> None:
        if how == "device_stop":
            raise worker.EngineError("cancelled", "the phrase was stopped")
        event.set()  # the stop lands as the stream finishes

    engine = _engine(_stereo(), stop)
    if how == "device_stop":
        with pytest.raises(worker.EngineError):
            engine.play({}, cancel, record_to=str(target))
    else:
        assert "recording" not in engine.play({}, cancel, record_to=str(target))
    assert _files(target.parent) == []


def test_write_failure_keeps_the_job_result(start: Any) -> None:
    process = start("--write-wav", "--break-write")
    target = _recording_dir(process.directory) / NAME
    request_id = process.send("play", phrase=_wire_phrase(), record_to=str(target))
    raw = process.reply(request_id)
    reply = json.loads(raw)
    assert reply["ok"] is True and set(reply) == S0_PLAY_KEYS | {"recording"}
    assert set(reply["recording"]) == {"error", "detail"} and reply["recording"]["error"] == "write_failed"
    assert 0 < len(reply["recording"]["detail"]) <= 300
    assert decode_reply(raw, request_id)["recording"] == reply["recording"]
    assert not target.exists()
    assert process.ask("health")["state"] == "idle"


@pytest.mark.parametrize("breaker", ["fsync", "replace"])
def test_a_failed_write_is_reported_and_leaves_no_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, breaker: str) -> None:
    target = _recording_dir(tmp_path) / NAME

    def refuse(*_args: Any) -> None:
        raise OSError("the disk is full " * 40)

    monkeypatch.setattr(os, breaker, refuse)
    recording = worker.write_recording(str(target), b"\x00" * 12, 48000, 2)
    assert set(recording) == {"error", "detail"} and recording["error"] == "write_failed"
    assert 0 < len(recording["detail"]) <= 300
    assert _files(target.parent) == []


def test_write_recording_never_overwrites_or_removes_a_part_it_did_not_create(tmp_path: Path) -> None:
    target = _recording_dir(tmp_path) / NAME
    _part(target).write_bytes(b"someone else's")
    recording = worker.write_recording(str(target), b"\x00" * 6, 48000, 1)
    assert recording["error"] == "write_failed"
    assert _part(target).read_bytes() == b"someone else's" and not target.exists()


def test_record_to_is_accepted_on_play_only(start: Any) -> None:
    process = start("--write-wav")
    target = str(_recording_dir(process.directory) / NAME)
    for op, fields in (("hello", {}), ("health", {}), ("probe", {"controls": None}), ("stop", {"target": "0" * 32})):
        reply = process.ask(op, record_to=target, **fields)
        assert reply["ok"] is False and reply["error"] == "bad_request" and "record_to" in reply["detail"], (op, reply)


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
    recording = worker.write_recording(str(target), b"\x01\x02\x03" * 8, 44100, 2)
    assert events == [("fsync", True, False), ("replace", str(_part(target)), str(target), True, False)]
    assert recording == {"path": str(target), "frames": 4, "sample_rate": 44100, "channels": 2, "bytes": 44 + 24}
    assert _files(target.parent) == [NAME] and _read_wav(target) == ((2, 3, 44100, 4), b"\x01\x02\x03" * 8)


# --------------------------------------------------------------------------- #
# The real engine's write (its device and render stubbed)
# --------------------------------------------------------------------------- #
class _Device:
    def __init__(self, during_play: Any = None) -> None:
        self.during_play = during_play

    def play(self, audio: Any, cancel: threading.Event) -> tuple[int, int]:
        if self.during_play is not None:
            self.during_play(cancel)
        return 1, 2


def _stereo() -> Any:
    return np.array([[0.5, 0.25, -0.5], [1.0, -1.0, 0.0]], dtype=np.float32)


def _engine(audio: Any, during_play: Any = None, rate: int = 44100) -> Any:
    engine = object.__new__(worker.PedalboardEngine)
    engine._np, engine._rate, engine._log = np, rate, io.StringIO()
    engine._output = _Device(during_play)
    engine.render = lambda phrase, cancel: worker.RenderResult(audio, 2.0, -12.0, False, 0)
    return engine


def test_real_engine_writes_the_rendered_mix_after_the_device_play(tmp_path: Path) -> None:
    target = _recording_dir(tmp_path) / NAME
    seen: list[list[str]] = []
    engine = _engine(_stereo(), lambda cancel: seen.append(_files(target.parent)))
    result = engine.play({}, threading.Event(), record_to=str(target))
    assert seen == [[]]  # neither the file nor a .part while the device plays
    assert set(result) == S0_PLAY_KEYS - {"v", "id", "ok"} | {"recording"}
    assert result["recording"] == {"path": str(target), "frames": 3, "sample_rate": 44100, "channels": 2, "bytes": 44 + 18}
    shape, frames = _read_wav(target)
    assert shape == (2, 3, 44100, 3)
    assert frames == bytes.fromhex("ffff3f" "ffff7f" "ffff1f" "010080" "0100c0" "000000")  # left, right, frame by frame
    assert _files(target.parent) == [NAME]


def test_real_engine_play_without_record_to_adds_nothing(tmp_path: Path) -> None:
    result = _engine(_stereo()).play({}, threading.Event())
    assert set(result) == S0_PLAY_KEYS - {"v", "id", "ok"}
    assert _files(tmp_path) == []


def test_real_engine_reports_a_conversion_that_fails_without_failing_the_phrase(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(np_: Any, samples: Any) -> bytes:
        raise MemoryError("a render too large to convert")

    monkeypatch.setattr(worker, "_pcm24_bytes", explode)
    target = _recording_dir(tmp_path) / NAME
    result = _engine(_stereo()).play({}, threading.Event(), record_to=str(target))
    assert result["played_s"] == 2.0 and result["recording"]["error"] == "write_failed"
    assert _files(target.parent) == []


# --------------------------------------------------------------------------- #
# The WAV helper
# --------------------------------------------------------------------------- #
PCM24_VECTORS = [
    ([0.0], "000000"),
    ([1.0], "ffff7f"),
    ([-1.0], "010080"),
    ([0.5], "ffff3f"),  # 4,194,303.5 truncates toward zero
    ([-0.5], "0100c0"),
    ([0.25], "ffff1f"),
    ([0.123456789], "6ecd0f"),
    ([1e-9], "000000"),
    ([-1e-9], "000000"),
    ([2.0], "ffff7f"),  # clipped to full scale
    ([-2.0], "010080"),
    ([float("inf")], "ffff7f"),
    ([float("-inf")], "010080"),
    ([float("nan")], "000000"),
    ([0.0, 1.0, -1.0], "000000" "ffff7f" "010080"),
]


@pytest.mark.parametrize(("values", "expected"), PCM24_VECTORS, ids=[str(values[0]) + f"+{len(values)}" for values, _ in PCM24_VECTORS])
def test_pcm24_known_answers(values: list[float], expected: str) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # a NaN is turned into silence, not cast to an integer with a warning
        for dtype in (np.float32, np.float64):
            assert worker._pcm24_bytes(np, np.array(values, dtype=dtype)) == bytes.fromhex(expected)


def test_pcm24_flattens_frames_in_c_order_and_takes_the_numpy_it_is_given() -> None:
    frames = np.array([[0.5, 1.0], [0.25, -1.0]], dtype=np.float32)  # two frames of (left, right)
    assert worker._pcm24_bytes(np, frames) == bytes.fromhex("ffff3f" "ffff7f" "ffff1f" "010080")
    assert worker._pcm24_bytes(np, frames.T) == bytes.fromhex("ffff3f" "ffff1f" "ffff7f" "010080")
    assert worker._pcm24_bytes(np, np.zeros(0, dtype=np.float32)) == b""
    used: list[str] = []

    class _Counting:
        def __getattr__(self, name: str) -> Any:
            used.append(name)
            return getattr(np, name)

    worker._pcm24_bytes(_Counting(), np.zeros(2))
    assert "clip" in used  # the helper uses the numpy passed in


def test_the_workers_copies_of_the_recording_constants_equal_the_protocols() -> None:
    assert worker.RENDER_CHANNELS == protocol.RECORDING_CHANNELS == 2


# --------------------------------------------------------------------------- #
# The reply and the client
# --------------------------------------------------------------------------- #
def test_reply_still_carries_no_samples(start: Any) -> None:
    process = start("--write-wav")
    target = _recording_dir(process.directory) / NAME
    raw = process.reply(process.send("play", phrase=_wire_phrase(), record_to=str(target)))
    reply = json.loads(raw)
    assert set(reply) == S0_PLAY_KEYS | {"recording"} and set(reply["recording"]) == RECORDING_KEYS
    assert all(type(value) in (int, float, bool, str, type(None)) for value in reply["recording"].values())
    assert len(raw) < 1000 and reply["recording"]["bytes"] > 10 * len(raw)  # the audio is on disk, not on the pipe


def test_play_without_record_to_replies_exactly_as_s0_did(start: Any) -> None:
    process = start("--write-wav")
    reply = process.ask("play", phrase=_wire_phrase())
    assert set(reply) == S0_PLAY_KEYS and reply["ok"] is True
    assert _files(process.directory) == ["host.json", "stderr.log"]  # even the engine that can write wrote nothing


GOOD = {"path": "C:\\rec\\x.wav", "frames": 100, "sample_rate": 48000, "channels": 2, "bytes": 644}
ERROR_FORM = {"error": "write_failed", "detail": "the disk is full"}
REQUEST_ID = "0" * 32


def _decode(recording: Any) -> dict[str, Any]:
    body = {"v": 1, "id": REQUEST_ID, "ok": True, "played_s": 1.0, "peak_dbfs": -12.0, "recording": recording}
    return decode_reply(json.dumps(body), REQUEST_ID)


def test_decoder_validates_recording_field() -> None:
    assert _decode(GOOD)["recording"] == GOOD
    assert _decode(ERROR_FORM)["recording"] == ERROR_FORM
    assert _decode(None)["recording"] is None
    bad: list[Any] = [[], "x", 7, True, {}, {"samples": [0.1]}, {**GOOD, "samples": []}, {**GOOD, "path": 5}, {**GOOD, "path": ""}]
    for key in ("frames", "sample_rate", "channels", "bytes"):
        bad += [{**GOOD, key: value} for value in (0, -1, True, 1.5, "100", None)]
        bad.append({name: value for name, value in GOOD.items() if name != key})
    bad += [
        {"error": "write_failed"}, {"detail": "x"}, {"error": "other", "detail": "x"}, {"error": "write_failed", "detail": 5},
        {"error": "write_failed", "detail": "x" * 301}, {**GOOD, **ERROR_FORM},
    ]
    for recording in bad:
        with pytest.raises(ValueError):
            _decode(recording)
    assert _decode({"error": "write_failed", "detail": "x" * 300})["recording"]["detail"] == "x" * 300


class _StubWorker:
    """What ``_play_outcome`` reads of a worker: its cached hello, and the loss ``violate`` returns."""

    def __init__(self, sample_rate: int = 48000) -> None:
        self.hello = SimpleNamespace(sample_rate=sample_rate)
        self.violations: list[str] = []

    def violate(self, problem: str, raw: bytes | None = None) -> hc._WorkerLost:
        self.violations.append(problem)
        return hc._WorkerLost("protocol", problem)


PLAYED = {"ok": True, "played_s": 1.0, "peak_dbfs": -12.0, "peak_scaled": False, "control_events": 3}


def _outcome(recording: Any, record_to: str | None = GOOD["path"], rate: int = 48000) -> hc.PlayOutcome:
    return hc._play_outcome(_StubWorker(rate), {**PLAYED, "recording": recording}, record_to)


def test_play_outcome_checks_the_recording_against_the_request_and_the_hello() -> None:
    info = _outcome(GOOD).recording
    assert isinstance(info, hc.RecordingInfo) and info.error is None
    assert (info.path, info.frames, info.sample_rate, info.channels, info.bytes) == tuple(GOOD.values())
    with pytest.raises(dataclasses.FrozenInstanceError):
        info.frames = 1  # type: ignore[misc]
    failed = _outcome(ERROR_FORM).recording
    assert failed is not None and (failed.error, failed.detail) == ("write_failed", "the disk is full") and failed.path is None
    assert _outcome(None).recording is None and hc._play_outcome(_StubWorker(), PLAYED).recording is None
    for recording, rate, record_to in [
        ({**GOOD, "path": "C:\\rec\\other.wav"}, 48000, GOOD["path"]),  # not the path the request named
        ({**GOOD, "path": "C:\\rec\\X.wav"}, 48000, GOOD["path"]),
        (GOOD, 48000, None),  # a recording nobody asked for
        (GOOD, 44100, GOOD["path"]),  # not the hello's rate
        ({**GOOD, "channels": 1}, 48000, GOOD["path"]),  # the render is stereo
        ({**GOOD, "channels": 6}, 48000, GOOD["path"]),
    ]:
        stub = _StubWorker(rate)
        with pytest.raises(hc._WorkerLost) as lost:
            hc._play_outcome(stub, {**PLAYED, "recording": recording}, record_to)
        assert lost.value.reason == "protocol" and stub.violations


@pytest.mark.parametrize("recording", [ERROR_FORM, GOOD], ids=["error_form", "written_form"])
def test_play_outcome_refuses_a_recording_the_play_did_not_ask_for(recording: dict[str, Any]) -> None:
    stub = _StubWorker()
    with pytest.raises(hc._WorkerLost) as lost:
        hc._play_outcome(stub, {**PLAYED, "recording": recording}, None)
    assert lost.value.reason == "protocol"
    assert stub.violations == ["a recording the play did not ask for"]  # one sentence for both shapes


REFUSALS_WITH_A_RECORDING = [("busy", "a phrase is already playing"), ("cancelled", "the phrase was stopped"), ("render_failed", "x")]


@pytest.mark.parametrize("recording", [ERROR_FORM, GOOD], ids=["error_form", "written_form"])
@pytest.mark.parametrize(("code", "detail"), REFUSALS_WITH_A_RECORDING, ids=[code for code, _ in REFUSALS_WITH_A_RECORDING])
def test_play_outcome_refuses_an_unasked_recording_on_a_refusal_reply_too(code: str, detail: str, recording: dict[str, Any]) -> None:
    stub = _StubWorker()
    with pytest.raises(hc._WorkerLost) as lost:
        hc._play_outcome(stub, {"ok": False, "error": code, "detail": detail, "recording": recording}, None)
    assert lost.value.reason == "protocol"
    assert stub.violations == ["a recording the play did not ask for"]
    assert hc._play_outcome(_StubWorker(), {"ok": False, "error": code, "detail": detail, "recording": None}, None).status in {
        "busy", "cancelled", "host_failed",
    }  # premise: the same refusal without a recording is an ordinary outcome


@pytest.mark.parametrize("options", [(), ("--break-write",)], ids=["written_form", "error_form"])
async def test_a_host_that_attaches_a_recording_nobody_asked_for_to_a_refusal_is_stopped(
    hosts: _Hosts, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, options: tuple[str, ...],
) -> None:
    attached: list[str] = []
    real_decode, real_kill, real_encode = hc.decode_reply, hc._Worker.kill, hc.encode_request
    kills: list[str] = []
    play_ids: list[str] = []
    form = ERROR_FORM if options else {**GOOD, "path": str(_recording_dir(tmp_path) / NAME)}

    def encode_noting_plays(op: str, **fields: Any) -> tuple[str, bytes]:
        request_id, line = real_encode(op, **fields)
        if op == "play":
            play_ids.append(request_id)
        return request_id, line

    def decode_with_a_recording(raw: Any, request_id: str) -> dict[str, Any]:  # the play's reply, as a host that answers busy with a recording sends it
        reply = real_decode(raw, request_id)
        if request_id in play_ids:
            attached.append(request_id)
            return {"v": reply["v"], "id": request_id, "ok": False, "error": "busy", "detail": "a phrase is already playing", "recording": form}
        return reply

    def kill(worker_: Any, reason: str, detail: str) -> Any:
        kills.append(reason)
        return real_kill(worker_, reason, detail)

    monkeypatch.setattr(hc, "encode_request", encode_noting_plays)
    monkeypatch.setattr(hc, "decode_reply", decode_with_a_recording)
    monkeypatch.setattr(hc._Worker, "kill", kill)
    outcome = await hosts.client("--write-wav").play(_phrase(), _Perf())
    assert attached, "premise: the play's reply reached the client as a refusal carrying the recording"
    assert outcome.status == "host_failed" and outcome.recording is None  # not the refusal's own outcome, which would be busy
    assert kills[:1] == ["protocol"]
    assert "a recording the play did not ask for" in caplog.text


@pytest.mark.parametrize("options", [(), ("--break-write",)], ids=["written_form", "error_form"])
async def test_a_host_that_answers_a_recording_nobody_asked_for_is_stopped(
    hosts: _Hosts, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, options: tuple[str, ...],
) -> None:
    target = _recording_dir(tmp_path) / NAME
    real_encode, real_kill = hc.encode_request, hc._Worker.kill
    kills: list[str] = []

    def encode_with_a_path(op: str, **fields: Any) -> tuple[str, bytes]:  # the worker is asked, behind the client's back, for a recording
        return real_encode(op, **({**fields, "record_to": str(target)} if op == "play" else fields))

    def kill(worker_: Any, reason: str, detail: str) -> Any:
        kills.append(reason)
        return real_kill(worker_, reason, detail)

    monkeypatch.setattr(hc, "encode_request", encode_with_a_path)
    monkeypatch.setattr(hc._Worker, "kill", kill)
    outcome = await hosts.client("--write-wav", *options).play(_phrase(), _Perf())
    assert outcome.status == "host_failed" and outcome.recording is None  # the call answers as every protocol violation does
    assert kills[:1] == ["protocol"]  # and the worker was killed for it
    assert "a recording the play did not ask for" in caplog.text


def test_play_outcome_keeps_s0_positions_and_puts_recording_last() -> None:
    assert [field.name for field in dataclasses.fields(hc.PlayOutcome)] == [
        "status", "played_s", "peak_dbfs", "peak_scaled", "control_events", "detail", "recording",
    ]
    assert hc.PlayOutcome("played", 1.0, -3.0, False, 4, "d").detail == "d"
    assert hc.PlayOutcome("busy") == hc.PlayOutcome("busy", recording=None) and hc.PlayOutcome("busy").recording is None
    assert not _outcome(GOOD).detail


async def test_play_with_record_to_returns_the_recording(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client("--write-wav")
    description = await client.describe()
    assert isinstance(description, hc.HostDescription)
    target = _recording_dir(tmp_path) / NAME
    outcome = await client.play(_phrase(), _Perf(), record_to=target)
    assert outcome.status == "played" and isinstance(outcome.recording, hc.RecordingInfo)
    info = outcome.recording
    shape, _frames = _read_wav(target)
    assert shape == (2, 3, description.sample_rate, info.frames) and info.frames > 0
    assert (info.path, info.sample_rate, info.channels, info.bytes) == (str(target), description.sample_rate, 2, target.stat().st_size)
    assert _files(target.parent) == [NAME]
    plain = await client.play(_phrase(), _Perf())
    assert plain.status == "played" and plain.recording is None and _files(target.parent) == [NAME]


async def test_a_write_failure_reaches_the_outcome_and_the_phrase_still_played(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client("--write-wav", "--break-write")
    target = _recording_dir(tmp_path) / NAME
    outcome = await client.play(_phrase(), _Perf(), record_to=target)
    assert outcome.status == "played" and outcome.played_s > 0
    assert outcome.recording is not None and outcome.recording.error == "write_failed" and outcome.recording.detail
    assert not target.exists()


async def test_a_host_that_refuses_record_to_answers_host_failed_and_writes_nothing(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client("--write-wav")
    outcome = await client.play(_phrase(), _Perf(), record_to=Path("relative") / NAME)
    assert outcome.status == "host_failed" and "bad_request" in outcome.detail and outcome.recording is None
    assert (await client.play(_phrase(), _Perf())).status == "played"  # the worker was not killed


async def test_a_host_that_writes_nothing_leaves_the_recording_empty(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client()  # the stand-in without --write-wav accepts record_to and writes nothing
    target = _recording_dir(tmp_path) / NAME
    outcome = await client.play(_phrase(), _Perf(), record_to=target)
    assert outcome.status == "played" and outcome.recording is None and _files(target.parent) == []


async def test_a_path_with_non_ascii_characters_is_written_and_echoed_unchanged(hosts: _Hosts, tmp_path: Path) -> None:
    client = hosts.client("--write-wav")
    directory = tmp_path / "enregistr\u00e9s \u4e2d"  # the vessel's data directory may sit under a non-ASCII user name
    directory.mkdir()
    target = directory / NAME
    outcome = await client.play(_phrase(), _Perf(), record_to=target)
    assert outcome.status == "played" and outcome.recording is not None and outcome.recording.path == str(target)
    assert _files(directory) == [NAME]


def test_a_busy_play_creates_nothing(start: Any) -> None:
    process = start("--write-wav", "--hang")
    running = process.send("play", phrase=_wire_phrase())
    process.wait_until_playing()
    target = _recording_dir(process.directory) / NAME
    reply = process.ask("play", phrase=_wire_phrase(), record_to=str(target))
    assert reply["ok"] is False and reply["error"] == "busy" and _files(target.parent) == []
    process.ask("stop", target=running)
    assert json.loads(process.reply(running))["error"] == "cancelled"


@pytest.mark.parametrize("case", ["relative", "pattern", "id_then_wav"])
def test_an_invalid_record_to_is_refused_before_busy_is_decided(start: Any, case: str) -> None:
    process = start("--write-wav", "--hang")
    running = process.send("play", phrase=_wire_phrase())
    process.wait_until_playing()  # premise: a play is held running, so a valid request would be answered busy
    recordings = _recording_dir(process.directory)
    names = {"relative": f"rec/{NAME}", "pattern": str(recordings / "lesson.wav"), "id_then_wav": str(recordings / f"{NAME}.wav")}
    reply = process.ask("play", phrase=_wire_phrase(), record_to=names[case])
    assert reply["ok"] is False and reply["error"] == "bad_request", reply  # the code itself, not only an idle worker afterwards
    assert _files(recordings) == []
    assert process.ask("play", phrase=_wire_phrase(), record_to=str(recordings / NAME))["error"] == "busy"  # and the held play is still held
    process.ask("stop", target=running)
    assert json.loads(process.reply(running))["error"] == "cancelled"
