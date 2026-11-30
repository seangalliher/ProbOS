"""AD-1378 S1 (#1935), H2: the hearing worker (``scripts/hearing_worker.py``) and its test double
(``tests/fixtures/fake_hearing_worker.py``). No hardware and no librosa: the worker's pure helpers run as they are, its
loaders and its protocol loop run against the fake libraries below, and the double runs as a process. The librosa side is
H3's self-test (``importorskip``), the evidence of record for what the real library does."""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import logging
import math
import os
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np
import pytest

WORKER_PATH = Path(__file__).resolve().parents[1] / "scripts" / "hearing_worker.py"
FAKE_PATH = Path(__file__).resolve().parent / "fixtures" / "fake_hearing_worker.py"
REQUEST_ID = "0123456789abcdef" * 2
DEVICE_NAME = "Analog (3+4) (RME Babyface Pro)"
RATE = 44100
BLOCK = 1024


def load_module(path: Path, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = load_module(WORKER_PATH, "hearing_worker_under_test")


def request_line(drop: tuple[str, ...] = (), **overrides: Any) -> bytes:
    body: dict[str, Any] = {
        "v": 1, "id": REQUEST_ID, "op": "listen", "max_s": 5.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None,
    }
    body.update(overrides)
    for key in drop:
        del body[key]
    return (json.dumps(body, separators=(",", ":")) + "\n").encode("ascii")


def profile_dict(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "v": 1,
        "input": {"device": DEVICE_NAME, "host_api": "wasapi", "channel": 1, "exclusive": False, "sample_rate": None},
        "label": "the Captain's electric violin",
        "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
        "gate": {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5},
    }
    body.update(overrides)
    return body


def write_profile(directory: Path, body: Any = None, name: str = "hearing.json") -> Path:
    path = directory / name
    path.write_text(json.dumps(profile_dict() if body is None else body), encoding="utf-8")
    return path


def loaded_profile(directory: Path, **overrides: Any) -> dict[str, Any]:
    return worker.load_profile(write_profile(directory, profile_dict(**overrides)))


def a_gate(until: str = "phrase_end") -> Any:
    return worker.PhraseGate(sound_dbfs=-45.0, min_sound_s=0.2, phrase_gap_s=1.5, until=until)


# ---- fake sounddevice: the callback is fed scripted blocks when the stream starts ------------------------------


class FakePortAudioError(Exception):
    pass


class FakeWasapiSettings:
    def __init__(self, exclusive: bool = False, auto_convert: bool = False) -> None:
        self.exclusive = exclusive


HOST_APIS = [{"name": "MME"}, {"name": "Windows DirectSound"}, {"name": "Windows WASAPI"}]


def device(name: str, hostapi: int, inputs: int, outputs: int, rate: float) -> dict[str, Any]:
    return {
        "name": name, "hostapi": hostapi, "max_input_channels": inputs, "max_output_channels": outputs,
        "default_samplerate": rate,
    }


DEVICES = [
    device("Microphone (BRIO)", 0, 2, 0, 48000.0),
    device(DEVICE_NAME, 2, 0, 2, 44100.0),  # the output endpoint, listed before its input: same name, same host API
    device(DEVICE_NAME, 2, 2, 0, 44100.0),
    device("Microphone (BRIO)", 2, 2, 0, 48000.0),
]
INPUT_INDEX = 2


def stereo_block(left: float, right: float, frames: int = BLOCK) -> Any:
    return np.column_stack([np.full(frames, left, dtype=np.float32), np.full(frames, right, dtype=np.float32)])


class FakeStream:
    def __init__(self, owner: FakeSounddevice, kwargs: dict[str, Any]) -> None:
        self.owner = owner
        self.kwargs = kwargs
        self.active = False
        self.calls: list[str] = []

    def start(self) -> None:
        self.calls.append("start")
        if self.owner.refuse_open:
            raise self.owner.PortAudioError("Unanticipated host error [PaErrorCode -9999]: device in use")
        self.active = True
        for index, block in enumerate(self.owner.script):
            status = SimpleNamespace(input_overflow=index in self.owner.overflow_blocks)
            self.kwargs["callback"](block, block.shape[0], None, status)
        if self.owner.lose_after_script:
            self.active = False

    def stop(self) -> None:
        self.calls.append("stop")
        self.active = False
        if self.owner.stop_error is not None:
            raise self.owner.stop_error

    def close(self) -> None:
        self.calls.append("close")
        if self.owner.close_error is not None:
            raise self.owner.close_error


class FakeSounddevice:
    PortAudioError = FakePortAudioError
    WasapiSettings = FakeWasapiSettings

    def __init__(
        self,
        devices: list[dict[str, Any]] | None = None,
        *,
        script: list[Any] | None = None,
        refuse_open: bool = False,
        lose_after_script: bool = False,
        overflow_blocks: tuple[int, ...] = (),
        stop_error: Exception | None = None,
        close_error: Exception | None = None,
    ) -> None:
        self.devices = DEVICES if devices is None else devices
        self.script = script or []
        self.refuse_open = refuse_open
        self.lose_after_script = lose_after_script
        self.overflow_blocks = overflow_blocks
        self.stop_error = stop_error
        self.close_error = close_error
        self.streams: list[FakeStream] = []

    def query_devices(self) -> list[dict[str, Any]]:
        return list(self.devices)

    def query_hostapis(self, index: int) -> dict[str, Any]:
        return HOST_APIS[index]

    def InputStream(self, **kwargs: Any) -> FakeStream:  # noqa: N802 - sounddevice's own name
        stream = FakeStream(self, kwargs)
        self.streams.append(stream)
        return stream


class FakeSoundFile:
    """soundfile.SoundFile as a context manager over an array, and ``write`` recording its call."""

    def __init__(self, data: Any = None, rate: int = RATE, error: Exception | None = None) -> None:
        self.data = data
        self.rate = rate
        self.error = error
        self.writes: list[tuple[Any, ...]] = []
        self.read_calls: list[dict[str, Any]] = []

    def SoundFile(self, path: str) -> Any:  # noqa: N802 - soundfile's own name
        if self.error is not None:
            raise self.error
        outer = self

        class Handle:
            samplerate = outer.rate
            channels = outer.data.shape[1]

            def __enter__(self) -> Any:
                return self

            def __exit__(self, *exc: Any) -> None:
                return None

            def read(self, **kwargs: Any) -> Any:
                outer.read_calls.append(kwargs)
                return outer.data[: kwargs["frames"]]

        return Handle()

    def write(self, *args: Any, **kwargs: Any) -> None:
        self.writes.append((args, kwargs))


# ---- fake capture and analysis for the protocol loop ----------------------------------------------------------


def canned_result() -> dict[str, Any]:
    return {
        "engine_version": "1.0.1",
        "analysis": {
            "frame_length": 4096, "hop_length": 512, "sample_rate": RATE, "fmin_hz": 175.0, "fmax_hz": 1760.0,
            "refined_fraction": 0.5,
        },
        "levels": {"peak_dbfs": -12.3456, "noise_floor_dbfs": -80.04, "clipped": False},
        "f0_hz": [float("nan"), 440.004, 440.126],
        "voiced_p": [0.0, 0.9996, 0.5],
        "rms_dbfs": [-200.0, -20.04, -19.96],
        "onsets_s": [0.01161, 0.0464],
    }


class TraceStream(io.BytesIO):
    """The protocol pipe; each line written is noted in the shared trace as its event, ``reply`` or ``refusal``."""

    def __init__(self, trace: list[str]) -> None:
        super().__init__()
        self.trace = trace

    def write(self, data: Any) -> int:
        for line in bytes(data).splitlines():
            body = json.loads(line)
            self.trace.append(body.get("event") or ("reply" if body.get("ok") else "refusal"))
        return super().write(data)


class FakeCapture:
    def __init__(
        self,
        trace: list[str],
        *,
        ended_by: str = "phrase_end",
        start_error: Exception | None = None,
        finish_error: Exception | None = None,
        chatter: bool = False,
        problem: str | None = None,
    ) -> None:
        self.trace = trace
        self.ended_by = ended_by
        self.start_error = start_error
        self.finish_error = finish_error
        self.chatter = chatter
        self.problem = problem
        self.closed = False
        self.started_with: tuple[float, Any] | None = None

    def start(self, max_s: float, gate: Any) -> dict[str, Any]:
        self.trace.append("start")
        self.started_with = (max_s, gate)
        if self.chatter:
            print("library chatter during start")
        if self.start_error is not None:
            raise self.start_error
        return {
            "channel": 1, "channels_open": 2, "sample_rate": RATE, "exclusive": False, "source": "device", "started_ns": 1,
        }

    def finish(self, stop: threading.Event) -> Any:
        self.close()
        if self.finish_error is not None:
            raise self.finish_error
        return worker.Recording(np.zeros(RATE // 2, dtype=np.float32), RATE, 0.5, self.ended_by, 0.1, 0)

    def close(self) -> str | None:
        if not self.closed:
            self.closed = True
            self.trace.append("device closed")
        return self.problem


class FakeAnalysis:
    def __init__(
        self, trace: list[str], *, error: Exception | None = None, chatter: bool = False, result: dict[str, Any] | None = None,
    ) -> None:
        self.trace = trace
        self.error = error
        self.chatter = chatter
        self.result = result
        self.calls: list[tuple[int, int, float, float]] = []

    def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]:
        self.trace.append("analyse")
        self.calls.append((len(samples), sample_rate, fmin_hz, fmax_hz))
        if self.chatter:
            print("library chatter during analysis")
        if self.error is not None:
            raise self.error
        return canned_result() if self.result is None else self.result


def unexpected_loader(*args: Any, **kwargs: Any) -> Any:
    raise AssertionError("this loader must not be called")


def run_main(
    argv: list[str],
    stdin: bytes = b"",
    *,
    trace: list[str] | None = None,
    capture: Any = None,
    analysis: Any = None,
    **kwargs: Any,
) -> tuple[int, list[dict[str, Any]], str]:
    """``worker.main`` in this process: its exit code, the protocol lines it wrote, and its log. A loader not given is one
    that fails the test if the worker calls it; ``kwargs`` override any argument of ``main``."""
    stdout = TraceStream([] if trace is None else trace)
    log = io.StringIO()
    arguments: dict[str, Any] = {
        "stdin": io.BytesIO(stdin),
        "stdout": stdout,
        "log": log,
        "capture_loader": unexpected_loader if capture is None else (lambda profile: capture),
        "analysis_loader": unexpected_loader if analysis is None else (lambda: analysis),
        "find_spec": lambda name: object(),  # this venv has no librosa; the preflight has tests of its own
    }
    arguments.update(kwargs)
    code = worker.main(argv, **arguments)
    return code, [json.loads(line) for line in stdout.getvalue().splitlines()], log.getvalue()


# ---- the module boundary ----------------------------------------------------------------------------------------


def import_roots(source: str, *, in_functions: bool) -> set[str]:
    """The top-level package of every import that runs at module level (``in_functions`` False) or only inside a
    function body (True). A relative import is ``.``; imports under ``try``, ``if`` and the like count as module level."""
    roots: set[str] = set()

    def visit(node: ast.AST, inside: bool) -> None:
        for child in ast.iter_child_nodes(node):
            now_inside = inside or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if now_inside == in_functions:
                if isinstance(child, ast.Import):
                    roots.update(alias.name.split(".")[0] for alias in child.names)
                elif isinstance(child, ast.ImportFrom):
                    roots.add("." * child.level + (child.module or "").split(".")[0])
            visit(child, now_inside)

    visit(ast.parse(source), False)
    return roots


def test_worker_imports_no_probos_and_only_stdlib_at_module_level(tmp_path: Path) -> None:
    source = WORKER_PATH.read_text(encoding="utf-8")
    module_level = import_roots(source, in_functions=False)
    assert {"json", "sys", "threading"} <= module_level, "the checker must see the module's own imports"
    assert "probos" not in module_level
    assert module_level <= sys.stdlib_module_names, sorted(module_level - sys.stdlib_module_names)
    lazy = import_roots(source, in_functions=True)
    assert {"numpy", "sounddevice", "soundfile", "librosa"} <= lazy, "the loaders and helpers hold the third-party imports"
    assert "probos" not in lazy
    # H3b: the Windows pipe helper imports ctypes and msvcrt when it runs, after the request line is read, never at module level
    assert {"ctypes", "msvcrt"} <= lazy and not {"ctypes", "msvcrt"} & module_level
    # The premise: the same checker flags an import added on purpose to a scratch copy, however it is placed.
    offenders = {
        "import librosa": "librosa",
        "from probos.audio import hearing": "probos",
        "import numpy as np": "numpy",
        "try:\n    import soundfile\nexcept ImportError:\n    soundfile = None": "soundfile",
        "if False:\n    import sounddevice": "sounddevice",
        "from . import neighbour": ".",
    }
    for index, (added, root) in enumerate(offenders.items()):
        scratch = tmp_path / f"scratch_{index}.py"
        scratch.write_text(source + "\n" + added + "\n", encoding="utf-8")
        flagged = import_roots(scratch.read_text(encoding="utf-8"), in_functions=False) - sys.stdlib_module_names
        assert flagged == {root}, added


# ---- hearing.json -----------------------------------------------------------------------------------------------


def test_profile_refuses_unknown_keys_and_names_the_key(tmp_path: Path) -> None:
    device = profile_dict()["input"]
    cases = [
        ({"volume": 3}, "volume"),
        ({"input": {**device, "gain": 2}}, "input.gain"),
        ({"pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0, "fmid_hz": 440.0}}, "pitch.fmid_hz"),
        ({"gate": {"sound_dbfs": -45.0, "threshold": 1}}, "gate.threshold"),
        ({"input": {"clip": "a.wav", "device": "Some device"}}, "input.device"),
    ]
    for overrides, key in cases:
        with pytest.raises(worker.ProfileError) as refused:
            loaded_profile(tmp_path, **overrides)
        assert refused.value.key == key, overrides
    # The command line says so on stderr, in one line, before it touches anything, and exits 2.
    path = write_profile(tmp_path, profile_dict(volume=3))
    code, lines, log = run_main(["--profile", str(path)], request_line())
    assert (code, lines) == (2, [])
    assert log == "hearing.json: volume: is not a hearing.json v1 key\n"


def test_profile_clip_or_device_form(tmp_path: Path) -> None:
    device = worker.load_profile(write_profile(tmp_path))
    assert device["input"] == {
        "device": DEVICE_NAME, "host_api": "wasapi", "channel": 1, "exclusive": False, "sample_rate": None,
    }
    assert device["label"] == "the Captain's electric violin"
    assert device["pitch"] == {"fmin_hz": 175.0, "fmax_hz": 1760.0}
    assert device["gate"] == {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5}
    # What the contract gives a default is optional; the rest is required.
    minimal = {
        "v": 1, "input": {"device": "D", "host_api": "wasapi", "channel": 2}, "label": "x",
        "pitch": {"fmin_hz": 20, "fmax_hz": 4200},
    }
    spare = worker.load_profile(write_profile(tmp_path, minimal, "minimal.json"))
    assert spare["input"] == {"device": "D", "host_api": "wasapi", "channel": 2, "exclusive": False, "sample_rate": None}
    assert spare["gate"] == device["gate"]
    assert spare["pitch"] == {"fmin_hz": 20.0, "fmax_hz": 4200.0}
    named = profile_dict(input={**profile_dict()["input"], "exclusive": True, "sample_rate": 48000})
    assert worker.load_profile(write_profile(tmp_path, named, "named.json"))["input"]["sample_rate"] == 48000
    # The clip form: only the path, taken from the profile's own directory when relative.
    relative = worker.load_profile(write_profile(tmp_path, profile_dict(input={"clip": "clips/a.wav"}), "clip.json"))
    assert relative["input"] == {"clip": str(tmp_path.resolve() / "clips" / "a.wav")}
    absolute = str(tmp_path.resolve() / "b.wav")
    assert worker.load_profile(write_profile(tmp_path, profile_dict(input={"clip": absolute}), "abs.json"))["input"] == {
        "clip": absolute,
    }
    for body in (profile_dict(input={"clip": ""}), profile_dict(input={"clip": 5}), profile_dict(input={})):
        with pytest.raises(worker.ProfileError):
            worker.load_profile(write_profile(tmp_path, body, "bad.json"))


BAD_VALUES = [
    ({"v": 2}, "v"),
    ({"v": True}, "v"),
    ({"label": ""}, "label"),
    ({"label": "x" * 61}, "label"),
    ({"label": 5}, "label"),
    ({"pitch": {"fmin_hz": 19.9, "fmax_hz": 1760.0}}, "pitch.fmin_hz"),
    ({"pitch": {"fmin_hz": 2000.1, "fmax_hz": 4200.0}}, "pitch.fmin_hz"),
    ({"pitch": {"fmin_hz": 500.0, "fmax_hz": 500.0}}, "pitch.fmin_hz"),
    ({"pitch": {"fmin_hz": 175.0, "fmax_hz": 4200.1}}, "pitch.fmax_hz"),
    ({"pitch": {"fmin_hz": 175.0}}, "pitch.fmax_hz"),
    ({"pitch": {"fmin_hz": "175", "fmax_hz": 1760.0}}, "pitch.fmin_hz"),
    ({"gate": {"sound_dbfs": -90.1}}, "gate.sound_dbfs"),
    ({"gate": {"sound_dbfs": -9.9}}, "gate.sound_dbfs"),
    ({"gate": {"sound_dbfs": True}}, "gate.sound_dbfs"),
    ({"gate": {"min_sound_s": 0.0}}, "gate.min_sound_s"),
    ({"gate": {"phrase_gap_s": 61}}, "gate.phrase_gap_s"),
    ({"input": {**profile_dict()["input"], "channel": 0}}, "input.channel"),
    ({"input": {**profile_dict()["input"], "channel": 65}}, "input.channel"),
    ({"input": {**profile_dict()["input"], "channel": 1.0}}, "input.channel"),
    ({"input": {**profile_dict()["input"], "exclusive": "yes"}}, "input.exclusive"),
    ({"input": {**profile_dict()["input"], "sample_rate": 100}}, "input.sample_rate"),
    ({"input": {**profile_dict()["input"], "sample_rate": 44100.5}}, "input.sample_rate"),
    ({"input": {**profile_dict()["input"], "device": " "}}, "input.device"),
    ({"input": {**profile_dict()["input"], "host_api": ""}}, "input.host_api"),
    ({"input": "Analog"}, "input"),
    ({"pitch": [175, 1760]}, "pitch"),
    ({"gate": 3}, "gate"),
]


@pytest.mark.parametrize(("overrides", "key"), BAD_VALUES)
def test_profile_bounds_name_the_key(tmp_path: Path, overrides: dict[str, Any], key: str) -> None:
    with pytest.raises(worker.ProfileError) as refused:
        loaded_profile(tmp_path, **overrides)
    assert refused.value.key == key
    assert str(refused.value).startswith(f"{key}: ")


@pytest.mark.parametrize("key", ["v", "input", "label", "pitch"])
def test_profile_required_keys(tmp_path: Path, key: str) -> None:
    body = profile_dict()
    del body[key]
    with pytest.raises(worker.ProfileError) as refused:
        worker.load_profile(write_profile(tmp_path, body))
    assert (refused.value.key, refused.value.problem) == (key, "is required")
    for field in ("device", "host_api", "channel"):
        body = profile_dict()
        del body["input"][field]
        with pytest.raises(worker.ProfileError) as refused:
            worker.load_profile(write_profile(tmp_path, body))
        assert refused.value.key == f"input.{field}"


def test_profile_bounds_include_their_limits(tmp_path: Path) -> None:
    edge = profile_dict(
        input={**profile_dict()["input"], "channel": 64, "sample_rate": 192000},
        label="x" * 60,
        pitch={"fmin_hz": 2000.0, "fmax_hz": 4200.0},
        gate={"sound_dbfs": -10.0, "min_sound_s": 0.01, "phrase_gap_s": 60.0},
    )
    assert worker.load_profile(write_profile(tmp_path, edge))["gate"]["sound_dbfs"] == -10.0
    low = profile_dict(pitch={"fmin_hz": 20.0, "fmax_hz": 20.5}, gate={"sound_dbfs": -90.0})
    assert worker.load_profile(write_profile(tmp_path, low))["pitch"]["fmin_hz"] == 20.0


def test_profile_file_problems_name_no_key(tmp_path: Path) -> None:
    for name, content in (
        ("missing.json", None),
        ("binary.json", b"\xff\xfe\x00"),
        ("broken.json", b'{"v": 1,'),
        ("list.json", b"[1]"),
        ("twice.json", b'{"v": 1, "v": 1}'),
        ("nan.json", b'{"v": NaN}'),
        ("deep.json", b"[" * 100000),
    ):
        path = tmp_path / name
        if content is not None:
            path.write_bytes(content)
        with pytest.raises(worker.ProfileError) as refused:
            worker.load_profile(path)
        assert refused.value.key in (None, "v"), name
    twice = tmp_path / "twice.json"
    with pytest.raises(worker.ProfileError) as refused:
        worker.load_profile(twice)
    assert (refused.value.key, refused.value.problem) == ("v", "appears more than once")
    bom = tmp_path / "bom.json"
    bom.write_bytes(b"\xef\xbb\xbf" + json.dumps(profile_dict()).encode("utf-8"))
    assert worker.load_profile(bom)["v"] == 1


# ---- devices and channels ---------------------------------------------------------------------------------------


def test_device_lookup_exact_name_among_inputs_only() -> None:
    devices = worker.list_devices(FakeSounddevice())
    assert devices[INPUT_INDEX] == {
        "index": INPUT_INDEX, "name": DEVICE_NAME, "host_api": "Windows WASAPI", "max_input_channels": 2,
        "default_samplerate": 44100.0,
    }
    # The output endpoint (index 1) has the same name and host API and comes first: it must never be the answer.
    assert worker.find_input_device(devices, DEVICE_NAME, "wasapi") == INPUT_INDEX
    assert worker.find_input_device(devices, DEVICE_NAME, "Windows WASAPI") == INPUT_INDEX
    assert worker.find_input_device(devices, "Microphone (BRIO)", "mme") == 0
    assert worker.find_input_device(devices, "Microphone (BRIO)", "WASAPI") == 3
    outputs_only = [device_row for device_row in devices if device_row["max_input_channels"] == 0]
    refusals = [
        (outputs_only, DEVICE_NAME, "wasapi"),
        (devices, "Analog (3+4)", "wasapi"),
        (devices, DEVICE_NAME.lower(), "wasapi"),
        (devices, DEVICE_NAME, "directsound"),
        (devices, "Not here", "wasapi"),
    ]
    for rows, name, host in refusals:
        with pytest.raises(worker.WorkerError) as refused:
            worker.find_input_device(rows, name, host)
        assert refused.value.code == "device_unavailable", (name, host)
        assert name in refused.value.detail
    twins = [*devices, {**devices[INPUT_INDEX], "index": 4}]
    with pytest.raises(worker.WorkerError) as ambiguous:  # an endpoint the profile cannot single out is never opened
        worker.find_input_device(twins, DEVICE_NAME, "wasapi")
    assert ambiguous.value.code == "device_unavailable" and "2 input devices" in ambiguous.value.detail


def test_channel_one_only_never_a_mix() -> None:
    def record(channel: int, columns: tuple[float, ...]) -> Any:
        """The production callback fed two blocks of an endpoint that opened ``len(columns)`` channels."""
        recorder = worker._Recorder(np, worker.channel_index(channel, len(columns)), 3 * BLOCK, RATE, a_gate("window_end"))
        block = np.column_stack([np.full(BLOCK, value, dtype=np.float32) for value in columns])
        for _ in range(2):
            recorder.on_block(block, BLOCK, None, SimpleNamespace(input_overflow=False))
        assert recorder.filled == 2 * BLOCK
        return recorder.buffer[: recorder.filled]

    for channel, kept in ((1, 0.1), (2, 0.9)):
        assert np.all(record(channel, (0.1, 0.9)) == np.float32(kept))
    for channel, kept in ((1, 0.1), (2, 0.5), (3, 0.9)):
        assert np.all(record(channel, (0.1, 0.5, 0.9)) == np.float32(kept))
    assert (worker.channel_index(1, 2), worker.channel_index(2, 2)) == (0, 1)
    assert worker.channel_index(3, 3) == 2
    for channel, count in ((0, 2), (3, 2), (-1, 2), (True, 2), (1.0, 2)):
        with pytest.raises(ValueError):
            worker.channel_index(channel, count)  # type: ignore[arg-type]
    assert not hasattr(worker, "select_channel")


def test_stream_opens_every_endpoint_channel(tmp_path: Path) -> None:
    for channel, kept in ((1, 0.1), (2, 0.9)):
        sd = FakeSounddevice(script=[stereo_block(0.1, 0.9)] * 5)
        profile = loaded_profile(tmp_path, input={**profile_dict()["input"], "channel": channel})
        capture = worker.load_capture(profile, sounddevice=sd)
        listening = capture.start(1.0, a_gate("window_end"))
        stop = threading.Event()
        stop.set()
        recording = capture.finish(stop)
        stream = sd.streams[0]
        assert stream.kwargs["device"] == INPUT_INDEX
        assert stream.kwargs["channels"] == 2, "every channel the endpoint has, never fewer"
        assert (stream.kwargs["samplerate"], stream.kwargs["dtype"], stream.kwargs["blocksize"]) == (44100, "float32", 1024)
        settings = stream.kwargs["extra_settings"]
        assert isinstance(settings, FakeWasapiSettings) and settings.exclusive is False
        assert callable(stream.kwargs["callback"])
        assert stream.calls == ["start", "stop", "close"], "the device is closed when the capture finishes"
        assert {key: value for key, value in listening.items() if key != "started_ns"} == {
            "channel": channel, "channels_open": 2, "sample_rate": 44100, "exclusive": False, "source": "device",
        }
        assert isinstance(listening["started_ns"], int)
        assert recording.samples.shape == (5 * BLOCK,) and recording.samples.dtype == np.float32
        assert np.all(recording.samples == np.float32(kept)), "the callback keeps one column: no other channel, no mix"
        assert (recording.sample_rate, recording.ended_by, recording.overflows) == (44100, "stop", 0)


# ---- the gate and the frames ------------------------------------------------------------------------------------


def feed(gate: Any, level: float, seconds: float, block_s: float = 0.05) -> None:
    for _ in range(round(seconds / block_s)):
        gate.feed(level, block_s)


def test_phrase_gate_needs_sound_first() -> None:
    gate = a_gate()
    feed(gate, -90.0, 2.0)  # longer than the 1.5 s gap, but no sound has begun
    assert not gate.begun and not gate.ended
    assert gate.sound_started_s is None
    feed(gate, -30.0, 0.15)  # shorter than min_sound_s
    assert not gate.begun
    feed(gate, -30.0, 0.05)
    assert gate.begun and not gate.ended
    assert gate.sound_started_s == pytest.approx(2.0)
    feed(gate, -90.0, 1.4)
    assert not gate.ended


def test_phrase_gate_ends_after_the_gap() -> None:
    gate = a_gate()
    feed(gate, -30.0, 0.3)
    assert gate.begun
    feed(gate, -90.0, 1.45)
    assert not gate.ended
    feed(gate, -30.0, 0.05)  # a note inside the phrase restarts the count
    feed(gate, -90.0, 1.45)
    assert not gate.ended
    feed(gate, -90.0, 0.05)
    assert gate.ended
    feed(gate, -30.0, 1.0)  # nothing after the end changes the verdict
    assert gate.ended and gate.begun
    window = a_gate("window_end")
    feed(window, -30.0, 0.3)
    feed(window, -90.0, 5.0)
    assert window.begun and not window.ended, "a window runs to its end however long the silence"


def test_phrase_gate_thresholds_are_inclusive_and_runs_must_be_unbroken() -> None:
    edge = worker.PhraseGate(sound_dbfs=-45.0, min_sound_s=0.2, phrase_gap_s=1.5, until="phrase_end")
    edge.feed(-45.0001, 0.2)
    assert not edge.begun
    edge.feed(-45.0, 0.2)  # at the threshold counts as sound
    assert edge.begun and edge.sound_started_s == pytest.approx(0.2)
    blips = a_gate()
    for _ in range(5):  # 0.15 s of sound, then a quiet block, five times: never 0.2 s unbroken
        feed(blips, -30.0, 0.15)
        feed(blips, -90.0, 0.05)
    assert not blips.begun
    gap = a_gate()
    feed(gap, -30.0, 0.2)
    feed(gap, -45.0, 3.0)  # a level exactly at the threshold is still sound, so the gap never accumulates
    assert gap.begun and not gap.ended
    with pytest.raises(ValueError):
        worker.PhraseGate(sound_dbfs=-45.0, min_sound_s=0.2, phrase_gap_s=1.5, until="forever")


def test_frame_params_by_rate() -> None:
    for rate, expected in (
        (8000, (2048, 256)), (22050, (2048, 256)), (32000, (2048, 256)), (32001, (4096, 512)),
        (44100, (4096, 512)), (44100.0, (4096, 512)), (48000, (4096, 512)), (96000, (4096, 512)),
    ):
        assert worker.frame_params(rate) == expected, rate
    assert round(512 / 44100 * 1000, 1) == 11.6  # the contract's hop at 44.1 kHz
    for bad in (0, -44100, float("nan"), float("inf"), True, "44100"):
        with pytest.raises(ValueError):
            worker.frame_params(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "rate", [8000, 11025, 12000, 16000, 22050, 24000, 32000, 32001, 44100, 48000, 88200, 96000, 192000]
)
def test_every_supported_rate_gives_a_hop_under_min_note_s(rate: int) -> None:
    # These are the worker's accepted range (SAMPLE_RATE_RANGE, 8000 to 192000 Hz), enforced for every input by build_reply.
    from probos.audio.hearing.features import MIN_NOTE_S

    _frame_length, hop = worker.frame_params(rate)
    assert hop / rate < MIN_NOTE_S


@pytest.mark.parametrize("rate", [1, 4000, 4266, 7999, 192001, 384000])
def test_a_reply_outside_the_analysed_rate_range_is_refused_unsupported(rate: int) -> None:
    _frame_length, hop = worker.frame_params(rate)
    with pytest.raises(worker.WorkerError) as refused:
        a_reply(analysis={**ANALYSIS, "sample_rate": rate, "hop_length": hop})
    assert refused.value.code == "unsupported"
    assert str(rate) in refused.value.detail and "8000 to 192000" in refused.value.detail


@pytest.mark.parametrize(
    ("rate", "lengths", "ended_by", "code", "present", "absent"),
    [
        pytest.param(384000, (2, 1, 2), "phrase_end", "unsupported", "8000 to 192000", "differ in length", id="rate-over-length-384k"),
        pytest.param(4000, (2, 1, 2), "phrase_end", "unsupported", "8000 to 192000", "differ in length", id="rate-over-length-4k"),
        pytest.param(384000, (8001, 8001, 8001), "phrase_end", "unsupported", "8000 to 192000", "exceed", id="rate-over-cap-384k"),
        pytest.param(4000, (8001, 8001, 8001), "phrase_end", "unsupported", "8000 to 192000", "exceed", id="rate-over-cap-4k"),
        pytest.param(384000, (1, 1, 1), "session_closed", "unsupported", "8000 to 192000", "", id="rate-over-ended-by"),
        pytest.param(44100, (8001, 8000, 8000), "phrase_end", "analysis_failed", "differ in length", "exceed", id="length-over-cap"),
        pytest.param(44100, (2, 1, 2), "session_closed", "analysis_failed", "differ in length", "", id="length-over-ended-by"),
        pytest.param(44100, (8001, 8001, 8001), "session_closed", "unsupported", "exceed", "", id="cap-over-ended-by"),
    ],
)
def test_build_reply_refuses_in_the_order_rate_length_cap_ended_by(
    rate: int, lengths: tuple[int, int, int], ended_by: str, code: str, present: str, absent: str
) -> None:
    # The frame-cap refusal says "name a lower sample_rate": wrong advice for a rate the worker cannot analyse at all.
    frame_length, hop = worker.frame_params(rate)
    f0_count, voiced_count, rms_count = lengths
    with pytest.raises(worker.WorkerError) as refused:  # a ValueError from ended_by is not a WorkerError, so it fails here
        a_reply(
            analysis={**ANALYSIS, "sample_rate": rate, "frame_length": frame_length, "hop_length": hop},
            window={**WINDOW, "ended_by": ended_by},
            f0_hz=[440.0] * f0_count, voiced_p=[0.5] * voiced_count, rms_dbfs=[-20.0] * rms_count,
        )
    assert refused.value.code == code
    assert present in refused.value.detail
    assert not absent or absent not in refused.value.detail


@pytest.mark.parametrize("rate", [8000, 192000])
def test_a_reply_at_the_edge_of_the_range_decodes(rate: int) -> None:
    from probos.audio.hearing import features, protocol

    frame_length, hop = worker.frame_params(rate)
    reply = a_reply(analysis={**ANALYSIS, "sample_rate": rate, "frame_length": frame_length, "hop_length": hop})
    assert reply["frames"]["hop_s"] < features.MIN_NOTE_S - features._EPS
    decoded = protocol.decode_line(worker.encode_line(reply), REQUEST_ID)
    assert isinstance(decoded, protocol.ListenReply)


# ---- numpy helpers ----------------------------------------------------------------------------------------------


def test_refine_pitch_accepts_within_50_cents_only() -> None:
    base = 440.0
    offsets = (0.0, 3.0, 49.9, -49.9, 50.1, -50.1, 200.0, 500.0, 1200.0, -1200.0)  # the last two are octave errors
    yin = [base * 2 ** (offset / 1200) for offset in offsets]
    refined, fraction = worker.refine_pitch([base] * len(offsets), [True] * len(offsets), yin)
    for value, offset, estimate in zip(refined, offsets, yin):
        assert value == pytest.approx(estimate if abs(offset) < 50 else base), offset
    assert fraction == pytest.approx(4 / len(offsets))
    # max_cents is the knob; the default is 50
    wide, _ = worker.refine_pitch([base], [True], [base * 2 ** (50.1 / 1200)], max_cents=100.0)
    assert wide[0] == pytest.approx(base * 2 ** (50.1 / 1200))


def test_refine_pitch_keeps_pyin_where_yin_cannot_speak() -> None:
    refined, fraction = worker.refine_pitch([np.nan, 440.0], [False, True], [441.0, 441.0])
    assert math.isnan(refined[0]) and refined[1] == 441.0 and fraction == 1.0  # unvoiced stays NaN and is not counted
    refined, fraction = worker.refine_pitch([440.0, 440.0], [False, True], [441.0, 441.0])
    assert list(refined) == [440.0, 441.0] and fraction == 1.0, "a frame pYIN calls unvoiced is never refined"
    refined, fraction = worker.refine_pitch([np.nan] * 3, [False] * 3, [440.0] * 3)
    assert np.isnan(refined).all() and fraction == 0.0
    refined, fraction = worker.refine_pitch([440.0] * 4, [True] * 4, [np.nan, 0.0, -440.0, np.inf])
    assert list(refined) == [440.0] * 4 and fraction == 0.0
    refined, fraction = worker.refine_pitch([], [], [])
    assert len(refined) == 0 and fraction == 0.0
    for arrays in (([440.0], [True, True], [440.0]), ([[440.0]], [[True]], [[440.0]])):
        with pytest.raises(ValueError):
            worker.refine_pitch(*arrays)


def test_levels_are_floored_not_infinite() -> None:
    assert worker.to_dbfs(1.0) == 0.0
    assert worker.to_dbfs(0.5) == pytest.approx(-6.0206, abs=1e-3)
    for silent in (0.0, -1.0, 1e-12, float("nan"), float("inf"), float("-inf")):
        assert worker.to_dbfs(silent) == -200.0, silent
    levels = worker.rms_dbfs([1.0, 0.5, 0.0, 1e-12, float("nan"), float("inf")])
    assert list(levels) == pytest.approx([0.0, -6.0206, -200.0, -200.0, -200.0, -200.0], abs=1e-3)
    assert np.isfinite(levels).all()
    assert worker.block_dbfs(np.full(1024, 0.5, dtype=np.float32)) == pytest.approx(-6.0206, abs=1e-3)
    assert worker.block_dbfs(np.zeros(1024)) == -200.0 and worker.block_dbfs([]) == -200.0


def test_window_measurements() -> None:
    quiet_then_loud = [-80.0] * 9 + [-10.0]
    stats = worker.measure_window(np.array([0.0, -0.25, 0.5], dtype=np.float32), quiet_then_loud)
    assert stats == {"peak_dbfs": pytest.approx(-6.0206, abs=1e-3), "noise_floor_dbfs": -80.0, "clipped": False}
    assert worker.measure_window(np.array([0.999], dtype=np.float64), [])["clipped"] is True
    assert worker.measure_window(np.array([-0.998]), [])["clipped"] is False
    assert worker.measure_window(np.array([-1.0]), [])["clipped"] is True
    empty = worker.measure_window(np.zeros(0, dtype=np.float32), [])
    assert empty == {"peak_dbfs": -200.0, "noise_floor_dbfs": -200.0, "clipped": False}


# ---- the reply --------------------------------------------------------------------------------------------------

ANALYSIS = {
    "frame_length": 4096, "hop_length": 512, "sample_rate": 44100, "fmin_hz": 175.0, "fmax_hz": 1760.0,
    "refined_fraction": 0.12345,
}
WINDOW = {
    "captured_s": 1.23456, "ended_by": "phrase_end", "waited_s": 0.00004, "noise_floor_dbfs": -80.04,
    "peak_dbfs": -12.3456, "clipped": True, "overflows": 2, "gate_dbfs": -52.04,
}


def a_reply(**overrides: Any) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "engine_version": "1.0.1", "analysis": ANALYSIS, "window": WINDOW, "f0_hz": [440.0], "voiced_p": [0.5],
        "rms_dbfs": [-20.0], "onsets_s": [0.0],
    }
    fields.update(overrides)
    return worker.build_reply(REQUEST_ID, **fields)


def test_reply_rounding_floor_and_caps() -> None:
    reply = a_reply(
        f0_hz=[float("nan"), 440.004, 440.126, None, float("inf")],
        voiced_p=[0.0, 0.9996, 0.12349, float("nan"), 0.5],
        rms_dbfs=[-200.0, -19.94, -250.0, float("-inf"), float("nan")],
        onsets_s=[-0.00001, 0.01161, 0.04646],
    )
    assert reply == {
        "v": 1, "id": REQUEST_ID, "ok": True, "engine": "librosa", "engine_version": "1.0.1",
        "analysis": {
            "method": "pyin+yin", "frame_length": 4096, "hop_length": 512, "sample_rate": 44100, "fmin_hz": 175.0,
            "fmax_hz": 1760.0, "refined_fraction": 0.123,
        },
        "window": {
            "captured_s": 1.2346, "ended_by": "phrase_end", "waited_s": 0.0, "noise_floor_dbfs": -80.0,
            "peak_dbfs": -12.3, "clipped": True, "overflows": 2, "gate_dbfs": -52.0,
        },
        "frames": {
            "hop_s": 0.0116,
            "f0_hz": [None, 440.0, 440.13, None, None],
            "voiced_p": [0.0, 1.0, 0.123, 0.0, 0.5],
            "rms_dbfs": [-200.0, -19.9, -200.0, -200.0, -200.0],
        },
        "onsets_s": [0.0, 0.0116, 0.0465],
    }
    assert list(reply) == ["v", "id", "ok", "engine", "engine_version", "analysis", "window", "frames", "onsets_s"]
    assert math.copysign(1.0, reply["onsets_s"][0]) == 1.0, "a rounded -0.0 is sent as 0.0"
    line = worker.encode_line(reply)  # every number is a finite plain number: the line encodes and decodes to the same
    assert line.endswith(b"\n") and b" " not in line and line.isascii()
    assert json.loads(line) == reply
    numpy_in = a_reply(f0_hz=np.array([440.004, np.nan]), voiced_p=np.array([0.5, 0.25]), rms_dbfs=np.array([-20.0, -30.0]),
                       onsets_s=np.array([0.25]))
    assert json.loads(worker.encode_line(numpy_in))["frames"]["f0_hz"] == [440.0, None]
    # caps: at most 8000 frames, equal arrays; the end of a phrase is never silently dropped
    full = a_reply(f0_hz=[440.0] * 8000, voiced_p=[0.5] * 8000, rms_dbfs=[-20.0] * 8000)
    assert len(full["frames"]["f0_hz"]) == 8000 and len(worker.encode_line(full)) < 1 << 20
    with pytest.raises(worker.WorkerError) as over:
        a_reply(f0_hz=[440.0] * 8001, voiced_p=[0.5] * 8001, rms_dbfs=[-20.0] * 8001)
    assert over.value.code == "unsupported" and "8000" in over.value.detail
    with pytest.raises(worker.WorkerError) as uneven:
        a_reply(f0_hz=[440.0, 440.0], voiced_p=[0.5], rms_dbfs=[-20.0, -20.0])
    assert uneven.value.code == "analysis_failed"
    with pytest.raises(ValueError):
        a_reply(window={**WINDOW, "ended_by": "session_closed"})
    empty = a_reply(f0_hz=[], voiced_p=[], rms_dbfs=[], onsets_s=[])
    assert empty["frames"] == {"hop_s": 0.0116, "f0_hz": [], "voiced_p": [], "rms_dbfs": []}
    at_48k = a_reply(analysis={**ANALYSIS, "sample_rate": 48000})  # hop_s follows the rate: 512 / 48000
    assert at_48k["frames"]["hop_s"] == 0.0107 and at_48k["analysis"]["sample_rate"] == 48000


def test_refusals_and_lines_follow_the_wire() -> None:
    refusal = worker.build_refusal(REQUEST_ID, "device_busy", "x" * 500)
    assert refusal == {"v": 1, "id": REQUEST_ID, "ok": False, "error": "device_busy", "detail": "x" * 300}
    odd = worker.build_refusal(REQUEST_ID, "exploded", "boom")
    assert (odd["error"], odd["detail"]) == ("analysis_failed", "exploded: boom")
    for code in worker.ERROR_CODES:
        assert worker.build_refusal(REQUEST_ID, code, "d")["error"] == code
    assert worker.encode_line({"a": 1, "b": "\u00e9"}) == b'{"a":1,"b":"\\u00e9"}\n'
    for number in (float("nan"), float("inf")):
        with pytest.raises(ValueError):
            worker.encode_line({"x": number})
    with pytest.raises(worker.WorkerError) as huge:
        worker.encode_line({"x": "a" * (1 << 20)})
    assert huge.value.code == "unsupported"


# ---- the request ------------------------------------------------------------------------------------------------


def test_request_parses_exactly_one_listen() -> None:
    assert worker.parse_request(request_line()) == {
        "id": REQUEST_ID, "max_s": 5.0, "until": "phrase_end", "fmin_hz": None, "fmax_hz": None,
    }
    parsed = worker.parse_request(request_line(max_s=60, until="window_end", fmin_hz=196, fmax_hz=1000.5))
    assert parsed == {"id": REQUEST_ID, "max_s": 60.0, "until": "window_end", "fmin_hz": 196.0, "fmax_hz": 1000.5}
    assert type(parsed["max_s"]) is float and type(parsed["fmin_hz"]) is float
    assert worker.parse_request(request_line(max_s=1))["max_s"] == 1.0
    assert worker.parse_request(request_line().rstrip(b"\n") + b"\r\n")["id"] == REQUEST_ID
    assert worker.parse_request(request_line().rstrip(b"\n"))["id"] == REQUEST_ID


BAD_REQUESTS = [
    ({"extra": 1}, "unknown request field 'extra'"),
    ({"drop": ("max_s",)}, "needs max_s"),
    ({"drop": ("until",)}, "needs until"),
    ({"drop": ("fmin_hz",)}, "needs fmin_hz"),
    ({"drop": ("fmax_hz",)}, "needs fmax_hz"),
    ({"drop": ("op",)}, "needs op"),
    ({"op": "stop"}, "unknown op"),
    ({"op": 5}, "unknown op"),
    ({"max_s": 0.99}, "max_s must be a number from 1 to 60"),
    ({"max_s": 60.01}, "max_s must be a number from 1 to 60"),
    ({"max_s": True}, "max_s must be a finite number"),
    ({"max_s": 10**400}, "max_s must be a finite number"),
    ({"max_s": "5"}, "max_s must be a finite number"),
    ({"max_s": None}, "max_s must be a finite number"),
    ({"until": "later"}, "until must be one of"),
    ({"until": 1}, "until must be one of"),
    ({"fmin_hz": "175"}, "fmin_hz must be a finite number"),
    ({"fmin_hz": True}, "fmin_hz must be a finite number"),
    ({"fmax_hz": [1]}, "fmax_hz must be a finite number"),
]


@pytest.mark.parametrize(("arguments", "detail"), BAD_REQUESTS)
def test_request_breaches_are_bad_request_with_the_id(arguments: dict[str, Any], detail: str) -> None:
    with pytest.raises(worker.RequestError) as refused:
        worker.parse_request(request_line(**arguments))
    assert (refused.value.code, refused.value.request_id) == ("bad_request", REQUEST_ID)
    assert detail in refused.value.detail


def test_request_numbers_must_be_finite() -> None:
    for text in (b'"max_s":1e999', b'"fmin_hz":1e999'):
        key = text.split(b":")[0]
        line = request_line().replace(key + b":5.0", text).replace(key + b":null", text)
        with pytest.raises(worker.RequestError):
            worker.parse_request(line)


UNREADABLE = [
    b"not json\n",
    b"\n",
    b"[1]\n",
    b'"text"\n',
    b"{}\n",
    "caf\u00e9\n".encode("utf-8"),
    b'{"v":1,"id":"' + b"A" * 32 + b'"}\n',
    b'{"v":1,"id":"abc"}\n',
    b'{"v":1,"id":5}\n',
    b'{"v":1}\n',
    b'{"v":1,"v":1,"id":"' + REQUEST_ID.encode() + b'"}\n',
    b'{"v":1,"id":"' + REQUEST_ID.encode() + b'","max_s":NaN}\n',
    pytest.param(b"{" * 100000 + b"\n", id="nested-too-deeply"),
    pytest.param(b"[" * 100000 + b"\n", id="array-nested-too-deeply"),
    pytest.param(b"{" + b" " * (1 << 20) + b"}\n", id="longer-than-one-mib"),
]


@pytest.mark.parametrize("raw", UNREADABLE)
def test_unreadable_lines_are_not_requests(raw: bytes) -> None:
    with pytest.raises(worker.UnreadableLine):
        worker.parse_request(raw)


@pytest.mark.parametrize("version", [2, 0, "1", True, 1.0, None, [1]])
def test_a_version_other_than_one_is_refused_as_a_version(version: Any) -> None:
    with pytest.raises(worker.WrongVersion):
        worker.parse_request(request_line(v=version))


def test_request_pitch_range_must_lie_inside_the_profile(tmp_path: Path) -> None:
    profile = loaded_profile(tmp_path)

    def resolve(**given: Any) -> tuple[float, float]:
        return worker.resolve_pitch(worker.parse_request(request_line(**given)), profile)

    assert resolve() == (175.0, 1760.0)  # null is the profile's own value
    assert resolve(fmin_hz=196.0) == (196.0, 1760.0)
    assert resolve(fmax_hz=1000.0) == (175.0, 1000.0)
    assert resolve(fmin_hz=175.0, fmax_hz=1760.0) == (175.0, 1760.0)
    assert resolve(fmin_hz=300, fmax_hz=400) == (300.0, 400.0)
    for given in (
        {"fmin_hz": 174.9}, {"fmax_hz": 1760.1}, {"fmin_hz": 1800.0}, {"fmax_hz": 100.0},
        {"fmin_hz": 500.0, "fmax_hz": 500.0}, {"fmin_hz": 900.0, "fmax_hz": 800.0},
    ):
        with pytest.raises(worker.RequestError) as refused:
            resolve(**given)
        assert (refused.value.code, refused.value.request_id) == ("bad_request", REQUEST_ID), given


# ---- --capture-clip ---------------------------------------------------------------------------------------------


def test_capture_clip_refuses_a_path_outside_clips(tmp_path: Path) -> None:
    clips = tmp_path / "clips"
    (clips / "sub").mkdir(parents=True)
    outside = tmp_path / "outside.wav"
    for bad in (
        outside,
        clips / ".." / "dotdot.wav",
        clips,
        clips / "missing" / "x.wav",
        Path("relative.wav"),
        tmp_path / "clipsy" / "x.wav",
    ):
        with pytest.raises(ValueError):
            worker.check_clip_destination(bad, clips)
    assert worker.check_clip_destination(clips / "ok.wav", clips) == (clips / "ok.wav").resolve()
    assert worker.check_clip_destination(clips / "sub" / "ok.wav", clips) == (clips / "sub" / "ok.wav").resolve()
    # Through main: refused before the profile is used, the device is touched or a file is written.
    profile = write_profile(tmp_path)
    for target in (outside, clips / ".." / "dotdot.wav"):
        code, lines, log = run_main(
            ["--profile", str(profile), "--capture-clip", str(target), "--seconds", "3"],
            clips_dir=clips, clip_writer=unexpected_loader,
        )
        assert (code, lines) == (2, [])
        assert log.startswith("AD-1378: --capture-clip refused:") and log.count("\n") == 1
        assert not target.exists() and not (tmp_path / "dotdot.wav").exists()


def test_capture_clip_records_the_profile_channel_and_prints_nothing(tmp_path: Path) -> None:
    clips = tmp_path / "clips"
    clips.mkdir()
    profile = write_profile(tmp_path)
    written: list[tuple[Path, int, int]] = []
    trace: list[str] = []
    capture = FakeCapture(trace)
    code, lines, log = run_main(
        ["--profile", str(profile), "--capture-clip", str(clips / "take.wav"), "--seconds", "3"],
        trace=trace, capture=capture, clips_dir=clips,
        clip_writer=lambda path, samples, rate: written.append((path, len(samples), rate)),
    )
    assert (code, lines, log) == (0, [], "")
    assert written == [((clips / "take.wav").resolve(), RATE // 2, RATE)]
    max_s, gate = capture.started_with  # type: ignore[misc]
    assert max_s == 3.0
    feed(gate, -90.0, 5.0)
    feed(gate, -30.0, 0.3)
    feed(gate, -90.0, 3.0)
    assert gate.begun and not gate.ended, "a recording runs its seconds, whatever the gate hears"
    assert trace == ["start", "device closed"]
    clip_input = write_profile(tmp_path, profile_dict(input={"clip": "a.wav"}), "clip.json")
    code, lines, log = run_main(
        ["--profile", str(clip_input), "--capture-clip", str(clips / "x.wav"), "--seconds", "3"],
        clips_dir=clips,
    )
    assert (code, lines) == (2, []) and "input.clip" in log
    noisy = FakeCapture([], problem="the input did not close cleanly: OSError: gone")
    code, lines, log = run_main(
        ["--profile", str(profile), "--capture-clip", str(clips / "y.wav"), "--seconds", "3"],
        capture=noisy, clips_dir=clips, clip_writer=lambda path, samples, rate: None,
    )
    assert (code, lines) == (0, []) and log == "AD-1378: the input did not close cleanly: OSError: gone\n"


def test_capture_clip_failures_are_exit_2_with_one_stderr_line(tmp_path: Path) -> None:
    clips = tmp_path / "clips"
    clips.mkdir()
    argv = ["--profile", str(write_profile(tmp_path)), "--capture-clip", str(clips / "take.wav"), "--seconds", "3"]

    def no_packages(profile: Any) -> Any:
        raise ModuleNotFoundError("No module named 'sounddevice'")

    code, lines, log = run_main(argv, clips_dir=clips, capture_loader=no_packages)
    assert (code, lines) == (2, []) and log.count("\n") == 1 and "sounddevice" in log
    gone = FakeCapture([], start_error=worker.WorkerError("device_unavailable", "no input device named 'x'"))
    code, lines, log = run_main(argv, capture=gone, clips_dir=clips)
    assert (code, lines) == (2, []) and "--capture-clip failed" in log and "device_unavailable" in log

    def full_disk(path: Path, samples: Any, rate: int) -> None:
        raise OSError("disk full")

    code, lines, log = run_main(argv, capture=FakeCapture([]), clips_dir=clips, clip_writer=full_disk)
    assert (code, lines) == (2, []) and "could not write" in log and "OSError: disk full" in log
    assert not (clips / "take.wav").exists()


def test_write_clip_is_a_24_bit_wav(tmp_path: Path) -> None:
    soundfile = FakeSoundFile()
    samples = np.zeros(10, dtype=np.float32)
    worker.write_clip(tmp_path / "a.wav", samples, 44100, soundfile=soundfile)
    (args, kwargs), = soundfile.writes
    assert args == (str(tmp_path / "a.wav"), samples, 44100)
    assert kwargs == {"subtype": "PCM_24", "format": "WAV"}


# ---- the capture classes against fake libraries ----------------------------------------------------------------


def device_capture(tmp_path: Path, sd: FakeSounddevice, **input_overrides: Any) -> Any:
    profile = loaded_profile(tmp_path, input={**profile_dict()["input"], **input_overrides})
    return worker.load_capture(profile, sounddevice=sd)


def test_stream_stops_at_the_phrase_end_and_keeps_the_wait(tmp_path: Path) -> None:
    loud, quiet = stereo_block(0.5, 0.0), stereo_block(0.0, 0.0)
    sd = FakeSounddevice(script=[quiet] * 70 + [loud] * 13 + [quiet] * 80)  # 1.6 s of silence before the phrase
    capture = device_capture(tmp_path, sd)
    capture.start(30.0, a_gate())
    recording = capture.finish(threading.Event())
    assert recording.ended_by == "phrase_end"
    assert recording.waited_s == pytest.approx(70 * BLOCK / RATE), "silence before the first sound is the wait, not a gap"
    assert recording.samples.shape == ((70 + 13 + 65) * BLOCK,), "the capture ends at the first block past 1.5 s of quiet"
    assert recording.captured_s == pytest.approx((70 + 13 + 65) * BLOCK / RATE)
    assert sd.streams[0].calls == ["start", "stop", "close"]


def test_stream_fills_the_buffer_to_max_seconds(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.5, 0.0)] * 50)
    capture = device_capture(tmp_path, sd)
    capture.start(1.0, a_gate("window_end"))
    recording = capture.finish(threading.Event())
    assert recording.ended_by == "max_seconds"
    assert recording.samples.shape == (RATE,) and recording.captured_s == 1.0
    assert recording.waited_s == 0.0


def test_the_wall_clock_ends_a_capture_the_buffer_never_fills(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.5, 0.0)] * 5)
    capture = device_capture(tmp_path, sd)
    capture.start(0.2, a_gate("window_end"))  # the buffer holds 8820 samples; the stream delivered 5120
    began = time.monotonic()
    recording = capture.finish(threading.Event())
    assert 0.15 <= time.monotonic() - began < 5.0
    assert recording.ended_by == "max_seconds" and recording.samples.shape == (5 * BLOCK,)


def test_overflows_are_counted_per_callback(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 4, overflow_blocks=(1, 3))
    capture = device_capture(tmp_path, sd)
    capture.start(5.0, a_gate())
    stop = threading.Event()
    stop.set()
    assert capture.finish(stop).overflows == 2


def test_a_lost_stream_discards_the_capture(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.5, 0.0)] * 3, lose_after_script=True)
    capture = device_capture(tmp_path, sd)
    capture.start(5.0, a_gate())
    with pytest.raises(worker.WorkerError) as lost:
        capture.finish(threading.Event())
    assert lost.value.code == "device_lost" and "discarded" in lost.value.detail
    assert sd.streams[0].calls == ["start", "stop", "close"]


def test_a_refused_open_is_device_busy_and_closes_what_it_made(tmp_path: Path) -> None:
    sd = FakeSounddevice(refuse_open=True)
    with pytest.raises(worker.WorkerError) as busy:
        device_capture(tmp_path, sd).start(5.0, a_gate())
    assert busy.value.code == "device_busy" and "FakePortAudioError" in busy.value.detail
    assert sd.streams[0].calls == ["start", "close"]

    sd = FakeSounddevice(refuse_open=True, close_error=OSError("already gone"))
    with pytest.raises(worker.WorkerError) as still_busy:  # a close that fails too does not replace the open's own report
        device_capture(tmp_path, sd).start(5.0, a_gate())
    assert still_busy.value.code == "device_busy" and "device in use" in still_busy.value.detail
    assert sd.streams[0].calls == ["start", "close"]


def test_invalid_rate_at_open_is_unsupported_other_failures_busy(tmp_path: Path) -> None:
    def refusing(error: Exception) -> Any:
        class Refusing(FakeSounddevice):
            def InputStream(self, **kwargs: Any) -> Any:  # noqa: N802
                raise error

        return Refusing()

    for code, label in ((-9997, "Invalid sample rate"), (-9994, "Sample format not supported")):
        error = FakePortAudioError(f"{label} [PaErrorCode {code}]", code)
        with pytest.raises(worker.WorkerError) as refused:
            device_capture(tmp_path, refusing(error), sample_rate=96000).start(5.0, a_gate())
        assert refused.value.code == "unsupported", code
        assert "96000 Hz" in refused.value.detail and str(code) in refused.value.detail
        assert "busy" not in refused.value.detail and len(refused.value.detail) <= worker.DETAIL_MAX_CHARS
    # the rate named is the one the stream was asked for: the endpoint's own when the profile names none
    error = FakePortAudioError("Invalid sample rate [PaErrorCode -9997]", -9997)
    with pytest.raises(worker.WorkerError) as at_default:
        device_capture(tmp_path, refusing(error)).start(5.0, a_gate())
    assert at_default.value.code == "unsupported" and "44100 Hz" in at_default.value.detail
    for other in (
        FakePortAudioError("Device unavailable [PaErrorCode -9985]", -9985),
        FakePortAudioError("Invalid sample rate [PaErrorCode -9997]"),  # no code in args[1]: never read from the text
        FakePortAudioError("Invalid sample rate", "-9997"),
        OSError("no code at all"),
    ):
        with pytest.raises(worker.WorkerError) as busy:
            device_capture(tmp_path, refusing(other), sample_rate=96000).start(5.0, a_gate())
        assert busy.value.code == "device_busy", other
    sd = FakeSounddevice(refuse_open=True)  # the stream object exists and is closed again, whatever the code
    with pytest.raises(worker.WorkerError):
        device_capture(tmp_path, sd).start(5.0, a_gate())
    assert sd.streams[0].calls == ["start", "close"]


def test_a_profile_the_endpoint_cannot_serve_is_refused_before_a_stream_opens(tmp_path: Path) -> None:
    cases = (
        ({"device": "Not here"}, "device_unavailable"),
        ({"channel": 3}, "device_unavailable"),  # the endpoint has two input channels
        ({"device": "Microphone (BRIO)", "host_api": "mme", "exclusive": True}, "unsupported"),  # no silent fallback
    )
    for overrides, code in cases:
        sd = FakeSounddevice()
        with pytest.raises(worker.WorkerError) as refused:
            device_capture(tmp_path, sd, **overrides).start(5.0, a_gate())
        assert refused.value.code == code, overrides
        assert sd.streams == []


def test_exclusive_mode_the_named_rate_and_other_host_apis_reach_the_stream(tmp_path: Path) -> None:
    sd = FakeSounddevice()
    device_capture(tmp_path, sd, exclusive=True, sample_rate=48000).start(5.0, a_gate())
    kwargs = sd.streams[0].kwargs
    assert (kwargs["samplerate"], kwargs["extra_settings"].exclusive) == (48000, True)
    sd = FakeSounddevice()
    listening = device_capture(tmp_path, sd, device="Microphone (BRIO)", host_api="mme").start(5.0, a_gate())
    assert sd.streams[0].kwargs["extra_settings"] is None and sd.streams[0].kwargs["samplerate"] == 48000
    assert (listening["sample_rate"], listening["exclusive"]) == (48000, False)


def clip_capture(tmp_path: Path, soundfile: FakeSoundFile) -> Any:
    clip = tmp_path / "a.wav"
    clip.write_bytes(b"RIFF")
    return worker.load_capture(loaded_profile(tmp_path, input={"clip": str(clip)}), soundfile=soundfile)


def test_a_clip_is_played_through_the_gate_and_its_first_channel_is_the_input(tmp_path: Path) -> None:
    first = np.concatenate([np.full(13230, 0.5), np.zeros(RATE * 2)]).astype(np.float32)  # 0.3 s of tone, 2 s of quiet
    data = np.column_stack([first, np.full(first.shape, 0.9, dtype=np.float32)])
    soundfile = FakeSoundFile(data)
    capture = clip_capture(tmp_path, soundfile)
    listening = capture.start(10.0, a_gate())
    assert {key: value for key, value in listening.items() if key != "started_ns"} == {
        "channel": 1, "channels_open": 2, "sample_rate": RATE, "exclusive": False, "source": "clip",
    }
    assert soundfile.read_calls == [{"frames": 10 * RATE, "dtype": "float32", "always_2d": True}]
    recording = capture.finish(threading.Event())
    assert recording.ended_by == "phrase_end" and recording.waited_s == 0.0 and recording.overflows == 0
    assert recording.samples.shape == (78 * BLOCK,)  # 13 blocks reach the tone's end, then 65 quiet ones make 1.5 s
    assert recording.samples.max() == np.float32(0.5), "never the second channel"
    assert capture.close() is None


def test_a_clip_that_ends_first_ends_the_window(tmp_path: Path) -> None:
    data = np.concatenate([np.full(13230, 0.5), np.zeros(RATE)]).astype(np.float32).reshape(-1, 1)
    capture = clip_capture(tmp_path, FakeSoundFile(data))
    capture.start(10.0, a_gate())
    recording = capture.finish(threading.Event())
    assert recording.ended_by == "max_seconds" and recording.samples.shape == (len(data),)
    assert recording.captured_s == pytest.approx(len(data) / RATE)
    empty = clip_capture(tmp_path, FakeSoundFile(np.zeros((0, 1), dtype=np.float32)))
    empty.start(10.0, a_gate())
    nothing = empty.finish(threading.Event())
    assert nothing.samples.shape == (0,) and nothing.captured_s == 0.0 and nothing.waited_s == 0.0


def test_a_clip_ends_with_the_stop_signal_and_keeps_what_was_consumed(tmp_path: Path) -> None:
    # K1 r1 finding 2; the contract: "End of stdin during capture ends the capture (ended_by: "stop")"
    class StopsAfter(threading.Event):
        def __init__(self, blocks: int) -> None:
            super().__init__()
            self.checks, self.blocks = 0, blocks

        def is_set(self) -> bool:
            self.checks += 1
            return self.checks > self.blocks

    data = np.full((RATE, 1), 0.5, dtype=np.float32)  # one second of tone: 44 blocks
    capture = clip_capture(tmp_path, FakeSoundFile(data))
    capture.start(10.0, a_gate("window_end"))
    stopped = StopsAfter(2)
    recording = capture.finish(stopped)
    assert recording.ended_by == "stop" and recording.samples.shape == (2 * BLOCK,)
    assert recording.captured_s == pytest.approx(2 * BLOCK / RATE) and recording.waited_s == recording.captured_s
    assert stopped.checks == 3, "the signal is read before each block, so at most one block is read after it is set"
    before_any = clip_capture(tmp_path, FakeSoundFile(data))
    before_any.start(10.0, a_gate("window_end"))
    already = threading.Event()
    already.set()
    nothing = before_any.finish(already)
    assert nothing.ended_by == "stop" and nothing.samples.shape == (0,) and nothing.captured_s == 0.0


def test_a_clip_that_is_missing_or_unreadable_is_refused(tmp_path: Path) -> None:
    missing = worker.load_capture(loaded_profile(tmp_path, input={"clip": "nowhere.wav"}), soundfile=FakeSoundFile())
    with pytest.raises(worker.WorkerError) as gone:
        missing.start(10.0, a_gate())
    assert gone.value.code == "device_unavailable" and "nowhere.wav" in gone.value.detail
    broken = clip_capture(tmp_path, FakeSoundFile(error=RuntimeError("Format not recognised.")))
    with pytest.raises(worker.WorkerError) as unreadable:
        broken.start(10.0, a_gate())
    assert unreadable.value.code == "unsupported" and "RuntimeError: Format not recognised." in unreadable.value.detail


def test_a_device_that_will_not_close_cleanly_is_reported_not_fatal(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 3, stop_error=OSError("the device went away"))
    capture = device_capture(tmp_path, sd)
    capture.start(5.0, a_gate())
    stop = threading.Event()
    stop.set()
    assert capture.finish(stop).samples.shape == (3 * BLOCK,)
    problem = capture.close()
    assert problem == "the input did not close cleanly: OSError: the device went away"
    assert capture.close() == problem
    assert sd.streams[0].calls == ["start", "stop", "close"], "close was still attempted after stop failed"


def test_a_capture_that_never_started_cannot_finish(tmp_path: Path) -> None:
    clip = worker.load_capture(loaded_profile(tmp_path, input={"clip": "a.wav"}), soundfile=FakeSoundFile())
    for capture in (device_capture(tmp_path, FakeSounddevice()), clip):
        with pytest.raises(worker.WorkerError) as early:
            capture.finish(threading.Event())
        assert early.value.code == "device_lost" and "never started" in early.value.detail
        assert capture.close() is None


def test_a_failing_pipe_read_also_ends_the_wait() -> None:
    stop = threading.Event()

    def broken() -> bytes:
        raise OSError("the pipe broke")

    worker.watch_stdin(broken, stop).join(5)
    assert stop.is_set()
    chunks = iter([b"left over", b"more", b""])
    stopped = threading.Event()
    worker.watch_stdin(lambda: next(chunks), stopped).join(5)
    assert stopped.is_set(), "whatever follows the request is read and dropped until the pipe ends"


# ---- the stdin watcher's reader: the Windows pipe rule (H3b, D-H3-1) --------------------------------------------


def win_error(code: int) -> OSError:
    """An ``OSError`` carrying a Win32 error code in ``winerror``, as ``ctypes.WinError`` makes one (set by hand, so that
    these tests do not depend on the platform)."""
    error = OSError(f"Windows error {code}")
    error.winerror = code  # type: ignore[attr-defined]
    return error


class FakePipe:
    """What ``stdin_reader`` is given in place of a pipe: ``peek`` answers from a script (the bytes waiting, or the error
    to raise), ``read`` and ``sleep`` note their calls. ``read`` fails the test when nothing is waiting, as a real read of
    an empty pipe would block."""

    def __init__(self, script: list[int | OSError], data: bytes = b"") -> None:
        self.script = iter(script)
        self.waiting = 0
        self.data = data
        self.reads: list[tuple[int, int]] = []
        self.sleeps: list[float] = []

    def peek(self) -> int:
        step = next(self.script)
        if isinstance(step, OSError):
            raise step
        self.waiting = step
        return step

    def read(self, fd: int, count: int) -> bytes:
        assert self.waiting > 0, "a read of an empty pipe blocks"
        self.reads.append((fd, count))
        return self.data[:count]

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    def reader(self, fd: int = 7) -> Callable[[], bytes]:
        return worker.stdin_reader(fd, peek=self.peek, read=self.read, sleep=self.sleep)


def test_stdin_reader_never_reads_an_empty_pipe() -> None:
    pipe = FakePipe([0, 0, 0, 5], data=b"hello")
    assert pipe.reader()() == b"hello"
    assert pipe.reads == [(7, 5)], "read is called once, when bytes are waiting"
    assert pipe.sleeps == [worker.STDIN_POLL_S] * 3 and worker.STDIN_POLL_S == 0.05, "it looks again every 50 ms"


def test_stdin_reader_reads_what_is_available_up_to_4096() -> None:
    pipe = FakePipe([10_000, 100, 4096, 4097, 1], data=bytes(5000))
    reader = pipe.reader(3)
    chunks = [reader() for _ in range(5)]
    assert pipe.reads == [(3, 4096), (3, 100), (3, 4096), (3, 4096), (3, 1)]
    assert [len(chunk) for chunk in chunks] == [4096, 100, 4096, 4096, 1] and pipe.sleeps == []


def test_stdin_reader_broken_pipe_is_end_of_input_and_stops_the_watch(caplog: pytest.LogCaptureFixture) -> None:
    stop = threading.Event()
    pipe = FakePipe([3, win_error(109)], data=b"abc")  # ERROR_BROKEN_PIPE: what is waiting is read first
    with caplog.at_level(logging.WARNING, logger="hearing_worker"):
        watcher = worker.watch_stdin(pipe.reader(), stop)
        watcher.join(10)
    assert not watcher.is_alive() and stop.is_set(), "a closed pipe is the end of input: the watch sets stop"
    assert pipe.reads == [(7, 3)] and pipe.sleeps == []
    assert caplog.records == [], "a closed pipe is how a capture is stopped, not a problem to report"
    assert FakePipe([win_error(109)]).reader()() == b""


def test_stdin_reader_other_error_ends_with_one_warning(caplog: pytest.LogCaptureFixture) -> None:
    pipe = FakePipe([win_error(5)])  # ERROR_ACCESS_DENIED, say
    with caplog.at_level(logging.WARNING, logger="hearing_worker"):
        assert pipe.reader()() == b""
    (record,) = caplog.records
    assert record.levelno == logging.WARNING and "Windows error 5" in record.getMessage()
    assert pipe.reads == [] and pipe.sleeps == []
    stop = threading.Event()
    with caplog.at_level(logging.WARNING, logger="hearing_worker"):
        worker.watch_stdin(FakePipe([win_error(232)]).reader(), stop).join(10)  # ERROR_NO_DATA is not a closed pipe here
    assert stop.is_set() and "Windows error 232" in caplog.records[-1].getMessage()


def test_stdin_reader_blocks_on_a_file_console_or_posix(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    reads: list[tuple[int, int]] = []

    def read(fd: int, count: int) -> bytes:
        reads.append((fd, count))
        return b"typed"

    def never(*args: Any) -> Any:
        raise AssertionError("the blocking path has nothing to look at and nothing to wait for")

    with monkeypatch.context() as patched:
        patched.setattr(sys, "platform", "linux")
        assert worker.stdin_reader(7, read=read, sleep=never)() == b"typed"
    assert reads == [(7, 4096)], "the raw descriptor, 4096 bytes: the read the watcher always made"
    if sys.platform == "win32":
        request = tmp_path / "request.txt"
        request.write_bytes(b"one line\n")
        for kind, target in (("a file", request), ("the console's kind: a character device", os.devnull)):
            fd = os.open(target, os.O_RDONLY)
            try:
                reads.clear()
                assert worker.stdin_reader(fd, read=read, sleep=never)() == b"typed", kind
                assert reads == [(fd, 4096)], kind
            finally:
                os.close(fd)


@pytest.mark.skipif(sys.platform != "win32", reason="PeekNamedPipe is Windows's")
def test_stdin_reader_polls_a_real_pipe_and_sees_it_close(caplog: pytest.LogCaptureFixture) -> None:
    read_fd, write_fd = os.pipe()
    sent: list[bool] = []
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        assert len(sleeps) <= 3, "the reader never saw what the listener sent"
        os.write(write_fd, b"abc")  # the listener sends something while the reader waits
        sent.append(True)

    def read(fd: int, count: int) -> bytes:
        assert sent, "a read of an empty pipe blocks: the reader must look first"
        return os.read(fd, count)

    try:
        reader = worker.stdin_reader(read_fd, read=read, sleep=sleep)
        found: list[bytes] = []
        looking = threading.Thread(target=lambda: found.append(reader()), daemon=True)  # a reader that spins must fail this test, not hang it
        looking.start()
        looking.join(10)
        assert not looking.is_alive(), "the pipe was empty: the reader must wait and look again, not spin"
        assert found == [b"abc"] and sleeps == [worker.STDIN_POLL_S], "it found the pipe empty, waited, looked again"
        os.write(write_fd, b"xyz")
        assert reader() == b"xyz" and len(sleeps) == 1, "bytes already waiting are read without a wait"
        os.close(write_fd)
        write_fd = -1
        with caplog.at_level(logging.WARNING, logger="hearing_worker"):
            assert reader() == b"" and reader() == b"", "the closed pipe is the end of input, however often it is asked"
        assert caplog.records == []
    finally:
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)


def test_serve_reads_its_own_stdin_through_stdin_reader(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trace: list[str] = []
    asked = threading.Event()

    class Stdin(io.BytesIO):
        def readline(self, size: int | None = -1) -> bytes:
            trace.append("request line read")
            return super().readline(size)

    def reader_for(fd: int, **injected: Any) -> Callable[[], bytes]:
        trace.append(f"stdin_reader({fd})")

        def end_of_input() -> bytes:
            asked.set()
            return b""

        return end_of_input

    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=Stdin(request_line()), fileno=lambda: 7))
    monkeypatch.setattr(worker, "stdin_reader", reader_for)
    capture, analysis = FakeCapture(trace), FakeAnalysis(trace)
    code = worker.serve(
        loaded_profile(tmp_path), None, worker._Writer(TraceStream(trace)), io.StringIO(),
        capture_loader=lambda profile: capture, analysis_loader=lambda: analysis, analysis_check=lambda: None,
    )
    assert code == 0 and asked.wait(10), "the watcher reads through stdin_reader, not os.read"
    assert trace[:3] == ["request line read", "stdin_reader(7)", "start"], "made after the request line, before the capture"


NATIVE_IMPORT_CHILD = """
import importlib.util, sys, threading

spec = importlib.util.spec_from_file_location("hearing_worker_in_child", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
stop, entered = threading.Event(), threading.Event()
read_chunk = module.stdin_reader(0)


def watched():
    entered.set()
    return read_chunk()


module.watch_stdin(watched, stop)
entered.wait(10)
import numpy  # a native import, with the watcher reading the open pipe
print("imported", flush=True)
stop.wait(60)
print("stopped" if stop.is_set() else "still watching", flush=True)
"""


@pytest.mark.skipif(sys.platform != "win32", reason="the stall is an inherited Windows pipe's")
def test_open_pipe_watch_lets_a_native_import_finish(tmp_path: Path) -> None:
    """A real child, a real pipe the parent keeps open. A watcher blocked in ``os.read(0)`` stalls the child's next
    native import for good (measured at H3); the polling reader lets it finish, and ends when the pipe closes."""
    lines: queue.Queue[str] = queue.Queue()
    errors = tmp_path / "child-stderr.txt"
    with errors.open("wb") as stderr:
        child = subprocess.Popen(
            [sys.executable, "-I", "-c", NATIVE_IMPORT_CHILD, str(WORKER_PATH)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=stderr,
        )
    assert child.stdin is not None and child.stdout is not None

    def pump() -> None:
        for raw in child.stdout:  # type: ignore[union-attr]
            lines.put(raw.decode("ascii").strip())

    threading.Thread(target=pump, daemon=True).start()

    def next_line(seconds: float, expected: str) -> None:
        try:
            line = lines.get(timeout=seconds)
        except queue.Empty:
            pytest.fail(
                f"no {expected!r} from the child within {seconds:g} s while its stdin pipe stayed open "
                f"(a watcher blocked in a read stalls a native import); child stderr: {errors.read_text(errors='replace')!r}"
            )
        assert line == expected, errors.read_text(errors="replace")

    try:
        next_line(30.0, "imported")
        child.stdin.close()  # the listener's way of stopping a capture
        next_line(10.0, "stopped")
        assert child.wait(timeout=10) == 0, errors.read_text(errors="replace")
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)


class FakeLibrosa:
    """The four librosa calls of the wire's analysis paragraph, recording their arguments."""

    __version__ = "1.0.1"

    def __init__(self) -> None:
        self.calls: dict[str, Any] = {}
        self.feature = SimpleNamespace(rms=self._rms)
        self.onset = SimpleNamespace(onset_detect=self._onset_detect)

    def pyin(self, y: Any, **kwargs: Any) -> Any:
        self.calls["pyin"] = (y, kwargs)
        frames = 1 + len(y) // kwargs["hop_length"]
        f0 = np.full(frames, 440.0)
        f0[0] = np.nan
        voiced = np.ones(frames, dtype=bool)
        voiced[0] = False
        return f0, voiced, np.full(frames, 0.9)

    def yin(self, y: Any, **kwargs: Any) -> Any:
        self.calls["yin"] = (y, kwargs)
        return np.full(1 + len(y) // kwargs["hop_length"], 441.0)

    def _rms(self, **kwargs: Any) -> Any:
        self.calls["rms"] = kwargs
        return np.full((1, 1 + len(kwargs["y"]) // kwargs["hop_length"]), 0.1)

    def _onset_detect(self, **kwargs: Any) -> Any:
        self.calls["onset_detect"] = kwargs
        return np.array([0.0116, 0.0464])


def test_analysis_asks_librosa_what_the_wire_says() -> None:
    lib = FakeLibrosa()
    samples = np.zeros(5120, dtype=np.float32)
    result = worker.load_analysis(librosa=lib).analyse(samples, RATE, 175.0, 1760.0)
    common = {"fmin": 175.0, "fmax": 1760.0, "sr": RATE, "frame_length": 4096, "hop_length": 512, "center": True}
    pyin_y, pyin_kwargs = lib.calls["pyin"]
    assert pyin_y is samples and set(pyin_kwargs) == {*common, "fill_na"} and np.isnan(pyin_kwargs.pop("fill_na"))
    assert pyin_kwargs == common
    assert lib.calls["yin"][0] is samples and lib.calls["yin"][1] == common
    rms = lib.calls["rms"]
    assert rms["y"] is samples and {key: rms[key] for key in rms if key != "y"} == {
        "frame_length": 4096, "hop_length": 512, "center": True,
    }
    onsets = lib.calls["onset_detect"]
    assert onsets.pop("y") is samples
    assert onsets == {"sr": RATE, "hop_length": 512, "backtrack": True, "units": "time"}
    assert result["engine_version"] == "1.0.1"
    assert result["analysis"] == {
        "frame_length": 4096, "hop_length": 512, "sample_rate": RATE, "fmin_hz": 175.0, "fmax_hz": 1760.0,
        "refined_fraction": 1.0,
    }
    assert math.isnan(result["f0_hz"][0]) and result["f0_hz"][1:] == [441.0] * 10, "YIN's value where it agrees with pYIN"
    assert result["voiced_p"] == [0.9] * 11 and result["rms_dbfs"] == pytest.approx([-20.0] * 11)
    assert result["onsets_s"] == [0.0116, 0.0464]
    assert result["levels"] == {"peak_dbfs": -200.0, "noise_floor_dbfs": pytest.approx(-20.0), "clipped": False}


def test_fewer_samples_than_one_frame_give_empty_arrays() -> None:
    for rate, frame_length in ((RATE, 4096), (22050, 2048)):
        lib = FakeLibrosa()
        analysis = worker.load_analysis(librosa=lib)
        short = analysis.analyse(np.zeros(frame_length - 1, dtype=np.float32), rate, 175.0, 1760.0)
        assert lib.calls == {}, "librosa is not asked about a signal shorter than its frame"
        assert (short["f0_hz"], short["voiced_p"], short["rms_dbfs"], short["onsets_s"]) == ([], [], [], [])
        assert short["analysis"]["refined_fraction"] == 0.0 and short["analysis"]["frame_length"] == frame_length
        analysis.analyse(np.zeros(frame_length, dtype=np.float32), rate, 175.0, 1760.0)
        assert "pyin" in lib.calls


# ---- the protocol loop ------------------------------------------------------------------------------------------


def test_listen_prints_listening_then_captured_then_the_reply(tmp_path: Path) -> None:
    trace: list[str] = []
    capture, analysis = FakeCapture(trace), FakeAnalysis(trace)
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))],
        request_line(max_s=7.0, until="window_end", fmin_hz=196.0),
        trace=trace, capture=capture, analysis=analysis,
    )
    assert (code, log) == (0, "")
    assert trace == ["start", "listening", "device closed", "captured", "analyse", "reply"]
    listening, captured, reply = lines
    assert listening == {
        "v": 1, "id": REQUEST_ID, "event": "listening", "input_label": "the Captain's electric violin", "channel": 1,
        "channels_open": 2, "sample_rate": RATE, "exclusive": False, "source": "device", "started_ns": 1,
    }
    assert captured == {"v": 1, "id": REQUEST_ID, "event": "captured", "captured_s": 0.5, "ended_by": "phrase_end"}
    assert reply["ok"] is True and reply["id"] == REQUEST_ID and reply["engine_version"] == "1.0.1"
    assert reply["window"] == {
        "captured_s": 0.5, "ended_by": "phrase_end", "waited_s": 0.1, "noise_floor_dbfs": -80.0, "peak_dbfs": -12.3,
        "clipped": False, "overflows": 0, "gate_dbfs": -45.0,
        }
    assert reply["frames"] == {
        "hop_s": 0.0116, "f0_hz": [None, 440.0, 440.13], "voiced_p": [0.0, 1.0, 0.5], "rms_dbfs": [-200.0, -20.0, -20.0],
    }
    assert reply["onsets_s"] == [0.0116, 0.0464]
    assert analysis.calls == [(RATE // 2, RATE, 196.0, 1760.0)], "the request's fmin and the profile's fmax"
    max_s, gate = capture.started_with  # type: ignore[misc]
    assert max_s == 7.0
    feed(gate, -30.0, 0.3)
    feed(gate, -90.0, 5.0)
    assert gate.begun and not gate.ended, "until: window_end reached the gate"


def test_reply_echoes_the_profile_gate(tmp_path: Path) -> None:
    trace: list[str] = []
    profile = write_profile(tmp_path, profile_dict(gate={"sound_dbfs": -52.0}))
    code, lines, _ = run_main(
        ["--profile", str(profile)], request_line(), trace=trace, capture=FakeCapture(trace), analysis=FakeAnalysis(trace),
    )
    assert code == 0 and lines[-1]["window"]["gate_dbfs"] == -52.0
    assert worker.load_profile(profile)["gate"]["sound_dbfs"] == -52.0, "the number the capture was gated with"
    trace = []
    code, lines, _ = run_main(  # the default gate is echoed too, and only to 0.1 dB
        ["--profile", str(write_profile(tmp_path, profile_dict(gate={"sound_dbfs": -52.04}), "other.json"))],
        request_line(), trace=trace, capture=FakeCapture(trace), analysis=FakeAnalysis(trace),
    )
    assert code == 0 and lines[-1]["window"]["gate_dbfs"] == -52.0


class RatedCapture(FakeCapture):
    def __init__(self, trace: list[str], rate: int) -> None:
        super().__init__(trace)
        self.rate = rate

    def finish(self, stop: threading.Event) -> Any:
        self.close()
        return worker.Recording(np.zeros(self.rate // 2, dtype=np.float32), self.rate, 0.5, self.ended_by, 0.1, 0)


@pytest.mark.parametrize(("rate", "answer"), [(4000, "refusal"), (8000, "reply")])
def test_worker_to_decoder_at_a_low_capture_rate(tmp_path: Path, rate: int, answer: str) -> None:
    # Drives worker.main (the listen path) with a capture and an analysis that report ``rate``, then the faculty's decoder.
    from probos.audio.hearing import protocol

    frame_length, hop = worker.frame_params(rate)
    result = canned_result()
    result["analysis"] = {**result["analysis"], "sample_rate": rate, "frame_length": frame_length, "hop_length": hop}
    trace: list[str] = []
    code, lines, _ = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(),
        trace=trace, capture=RatedCapture(trace, rate), analysis=FakeAnalysis(trace, result=result),
    )
    assert code == 0 and trace[-1] == answer
    decoded = protocol.decode_line(worker.encode_line(lines[-1]), REQUEST_ID)
    if answer == "refusal":
        assert lines[-1]["ok"] is False and lines[-1]["error"] == "unsupported"
        assert isinstance(decoded, protocol.ListenRefusal)
    else:
        assert lines[-1]["ok"] is True
        assert isinstance(decoded, protocol.ListenReply)


def test_missing_analysis_package_exits_2_before_the_input_opens(tmp_path: Path) -> None:
    seen: list[str] = []

    def find_spec(name: str) -> Any:
        seen.append(name)
        return None if name == "numba" else object()

    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(),
        capture_loader=unexpected_loader, analysis_loader=unexpected_loader, find_spec=find_spec,
    )
    assert (code, lines) == (2, []), "exit 2 and nothing on stdout: no listening line, so no phrase is spent"
    assert log == "AD-1378: cannot start; numba is not installed\n" and seen == ["librosa", "numba"]
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(),
        capture_loader=unexpected_loader, analysis_loader=unexpected_loader, find_spec=lambda name: None,
    )
    assert (code, lines, log) == (2, [], "AD-1378: cannot start; librosa is not installed\n")
    assert worker.ANALYSIS_PACKAGES == ("librosa", "numba")
    assert worker.check_analysis_installed(lambda name: object()) is None
    assert worker.check_analysis_installed(lambda name: None if name == "numba" else object()) == "numba"
    # --clip runs the same preflight
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path)), "--clip", str(tmp_path / "a.wav")],
        capture_loader=unexpected_loader, analysis_loader=unexpected_loader, find_spec=lambda name: None,
    )
    assert (code, lines) == (2, []) and "is not installed" in log


@pytest.mark.parametrize("code", ["device_unavailable", "device_busy", "unsupported"])
def test_a_capture_that_cannot_start_is_a_refusal_with_no_events(tmp_path: Path, code: str) -> None:
    trace: list[str] = []
    capture = FakeCapture(trace, start_error=worker.WorkerError(code, "no such input"))
    exit_code, lines, log = run_main(["--profile", str(write_profile(tmp_path))], request_line(), trace=trace, capture=capture)
    assert (exit_code, log) == (0, "")
    assert lines == [{"v": 1, "id": REQUEST_ID, "ok": False, "error": code, "detail": "no such input"}]
    assert trace == ["start", "device closed", "refusal"], "the device is closed before anything more is said"


def test_a_lost_device_is_a_refusal_after_listening_and_there_is_no_captured_event(tmp_path: Path) -> None:
    trace: list[str] = []
    capture = FakeCapture(trace, finish_error=worker.WorkerError("device_lost", "the input stopped delivering audio"))
    exit_code, lines, _ = run_main(["--profile", str(write_profile(tmp_path))], request_line(), trace=trace, capture=capture)
    assert exit_code == 0
    assert [line.get("event", line.get("error")) for line in lines] == ["listening", "device_lost"]
    assert trace == ["start", "listening", "device closed", "refusal"]


@pytest.mark.parametrize(
    "arguments",
    [{"extra": 1}, {"op": "stop"}, {"max_s": 0.5}, {"until": "later"}, {"fmin_hz": 100.0}, {"fmax_hz": 4000.0}, {"drop": ("op",)}],
)
def test_bad_requests_get_a_reply_and_exit_0_before_anything_is_opened(tmp_path: Path, arguments: dict[str, Any]) -> None:
    code, lines, log = run_main(["--profile", str(write_profile(tmp_path))], request_line(**arguments))
    assert (code, log) == (0, "")
    assert len(lines) == 1 and lines[0]["ok"] is False and lines[0]["error"] == "bad_request"
    assert lines[0]["id"] == REQUEST_ID and 0 < len(lines[0]["detail"]) <= 300


def test_exit_codes_for_no_request_an_unreadable_line_and_another_version(tmp_path: Path) -> None:
    argv = ["--profile", str(write_profile(tmp_path))]
    assert run_main(argv, b"") == (0, [], "")  # end of stdin before a request: nothing was opened
    for stdin, code, message in (
        (b"garbage\n", 3, "unreadable request line"),
        (b"\n", 3, "unreadable request line"),
        (request_line(v=2), 4, "request version is not 1"),
    ):
        exit_code, lines, log = run_main(argv, stdin)
        assert (exit_code, lines) == (code, [])
        assert message in log and log.count("\n") == 1, "one stderr line naming the cause"


def test_a_failed_import_is_exit_2_with_one_stderr_line(tmp_path: Path) -> None:
    argv = ["--profile", str(write_profile(tmp_path))]

    def no_sounddevice(profile: Any) -> Any:
        raise ModuleNotFoundError("No module named 'sounddevice'")

    code, lines, log = run_main(argv, request_line(), capture_loader=no_sounddevice)
    assert (code, lines) == (2, [])
    assert log.count("\n") == 1 and "sounddevice" in log and "ModuleNotFoundError" in log
    trace: list[str] = []
    capture = FakeCapture(trace)

    def no_librosa() -> Any:
        raise ImportError("No module named 'librosa'\nsecond line")

    code, lines, log = run_main(argv, request_line(), trace=trace, capture=capture, analysis_loader=no_librosa)
    assert code == 2 and trace == ["start", "listening", "device closed", "captured"], "the device was closed first"
    assert log.count("\n") == 1 and "librosa" in log and "second line" in log


def test_an_analysis_that_fails_is_a_reply_not_a_crash(tmp_path: Path) -> None:
    argv = ["--profile", str(write_profile(tmp_path))]
    trace: list[str] = []
    analysis = FakeAnalysis(trace, error=RuntimeError("pYIN needs\na longer signal"))
    code, lines, log = run_main(argv, request_line(), trace=trace, capture=FakeCapture(trace), analysis=analysis)
    assert code == 0 and "Traceback" in log
    assert lines[-1] == {
        "v": 1, "id": REQUEST_ID, "ok": False, "error": "analysis_failed", "detail": "RuntimeError: pYIN needs a longer signal",
    }
    assert [line.get("event") for line in lines[:-1]] == ["listening", "captured"]
    # a number the wire cannot carry is the same: the agent is told, nothing invalid is printed
    nan_result = canned_result()
    nan_result["analysis"] = {**nan_result["analysis"], "refined_fraction": float("nan")}
    code, lines, log = run_main(
        argv, request_line(), trace=[], capture=FakeCapture([]), analysis=FakeAnalysis([], result=nan_result),
    )
    assert code == 0 and lines[-1]["error"] == "analysis_failed" and "ValueError" in lines[-1]["detail"]
    # librosa's arrays disagreeing in length is named, not trimmed to fit

    class ShortYin(FakeLibrosa):
        def yin(self, y: Any, **kwargs: Any) -> Any:
            return super().yin(y, **kwargs)[:-1]

    capture = FakeCapture([])
    capture.finish = lambda stop: worker.Recording(  # type: ignore[method-assign]
        np.zeros(5120, dtype=np.float32), RATE, 5120 / RATE, "stop", 0.0, 0,
    )
    code, lines, _ = run_main(argv, request_line(), capture=capture, analysis_loader=lambda: worker.load_analysis(librosa=ShortYin()))
    assert code == 0 and lines[-1]["error"] == "analysis_failed" and "differ in shape" in lines[-1]["detail"]


def test_a_reply_the_wire_cannot_carry_is_a_refusal_not_a_truncation(tmp_path: Path) -> None:
    frames = 8001
    long_result = {
        **canned_result(), "f0_hz": [440.0] * frames, "voiced_p": [0.5] * frames, "rms_dbfs": [-20.0] * frames,
    }
    trace: list[str] = []
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(), trace=trace, capture=FakeCapture(trace),
        analysis=FakeAnalysis(trace, result=long_result),
    )
    assert (code, log) == (0, "")
    assert [line.get("event", line.get("error")) for line in lines] == ["listening", "captured", "unsupported"]
    assert "8001 frames" in lines[-1]["detail"] and "8000" in lines[-1]["detail"]


def test_end_of_stdin_stops_the_capture_and_the_worker_still_replies(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.3, 0.0)] * 5)  # 5120 samples: the phrase has not begun
    lib = FakeLibrosa()
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))],
        request_line(max_s=30.0),  # the pipe ends right after the request line
        capture_loader=lambda profile: worker.load_capture(profile, sounddevice=sd),
        analysis_loader=lambda: worker.load_analysis(librosa=lib),
    )
    assert (code, log) == (0, "")
    listening, captured, reply = lines
    assert listening["channels_open"] == 2 and listening["sample_rate"] == RATE
    assert captured["ended_by"] == "stop" and captured["captured_s"] == round(5120 / RATE, 4)
    assert reply["ok"] is True and reply["window"]["ended_by"] == "stop" and reply["window"]["captured_s"] == 0.1161
    assert len(reply["frames"]["f0_hz"]) == 11 and reply["frames"]["hop_s"] == 0.0116
    assert reply["analysis"]["refined_fraction"] == 1.0 and reply["frames"]["f0_hz"][:2] == [None, 441.0]
    assert sd.streams[0].calls == ["start", "stop", "close"]


def test_stdout_carries_protocol_lines_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pipe = io.BytesIO()
    standard_error = io.StringIO()
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(buffer=pipe))
    monkeypatch.setattr(sys, "stderr", standard_error)
    trace: list[str] = []
    capture, analysis = FakeCapture(trace, chatter=True), FakeAnalysis(trace, chatter=True)
    code = worker.main(
        ["--profile", str(write_profile(tmp_path))],
        stdin=io.BytesIO(request_line()),
        capture_loader=lambda profile: capture,
        analysis_loader=lambda: analysis,
        find_spec=lambda name: object(),
    )
    assert code == 0
    lines = pipe.getvalue().splitlines()
    assert [json.loads(line).get("event", "reply") for line in lines] == ["listening", "captured", "reply"]
    assert b"chatter" not in pipe.getvalue()
    assert "library chatter during start" in standard_error.getvalue()
    assert "library chatter during analysis" in standard_error.getvalue()


def test_a_closed_pipe_ends_the_worker_quietly_with_the_device_closed(tmp_path: Path) -> None:
    class ClosedPipe(io.BytesIO):
        def write(self, data: Any) -> int:
            raise BrokenPipeError("the listener is gone")

    trace: list[str] = []
    capture = FakeCapture(trace)
    log = io.StringIO()
    code = worker.main(
        ["--profile", str(write_profile(tmp_path))],
        stdin=io.BytesIO(request_line()), stdout=ClosedPipe(), log=log,
        capture_loader=lambda profile: capture, analysis_loader=unexpected_loader, find_spec=lambda name: object(),
    )
    assert code == 0 and capture.closed and "closed the pipe" in log.getvalue()


def test_close_problems_are_logged_not_fatal(tmp_path: Path) -> None:
    trace: list[str] = []
    capture = FakeCapture(trace, problem="the input did not close cleanly: OSError: gone")
    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(), trace=trace, capture=capture, analysis=FakeAnalysis(trace),
    )
    assert code == 0 and lines[-1]["ok"] is True
    assert log == "AD-1378: the input did not close cleanly: OSError: gone\n"


def test_clip_mode_prints_the_reply_alone(tmp_path: Path) -> None:
    clip = tmp_path / "a.wav"
    clip.write_bytes(b"RIFF")
    trace: list[str] = []
    capture, analysis = FakeCapture(trace), FakeAnalysis(trace)
    inputs: list[Any] = []

    def loader(profile: Any) -> Any:
        inputs.append(profile["input"])
        return capture

    code, lines, log = run_main(
        ["--profile", str(write_profile(tmp_path)), "--clip", str(clip)],
        trace=trace, capture_loader=loader, analysis=analysis,
    )
    assert (code, log) == (0, "")
    assert inputs == [{"clip": str(clip.resolve())}]
    assert len(lines) == 1 and lines[0]["ok"] is True and re_id(lines[0]["id"])
    assert trace == ["start", "device closed", "analyse", "reply"], "no events"
    assert capture.started_with[0] == 60.0  # type: ignore[index]
    assert analysis.calls == [(RATE // 2, RATE, 175.0, 1760.0)]


def re_id(value: str) -> bool:
    return len(value) == 32 and all(character in "0123456789abcdef" for character in value)


def test_devices_lists_the_capture_endpoints_and_marks_the_profile_one(tmp_path: Path) -> None:
    sd = FakeSounddevice()

    def loader() -> Any:
        return worker.load_devices(sounddevice=sd)

    code, lines, log = run_main(["--devices", "--profile", str(write_profile(tmp_path))], devices_loader=loader)
    assert (code, log) == (0, "")
    assert [(line["index"], line["host_api"], line["input_channels"], line["selected"]) for line in lines] == [
        (0, "MME", 2, False), (2, "Windows WASAPI", 2, True), (3, "Windows WASAPI", 2, False),
    ], "the output endpoint (index 1) is not a capture endpoint"
    assert lines[1] == {
        "index": 2, "host_api": "Windows WASAPI", "name": DEVICE_NAME, "input_channels": 2, "default_rate": 44100.0,
        "selected": True,
    }
    assert sd.streams == [], "listing opens nothing"
    code, lines, _ = run_main(["--devices"], devices_loader=loader)
    assert code == 0 and [line["selected"] for line in lines] == [False, False, False]
    elsewhere = write_profile(tmp_path, profile_dict(input={**profile_dict()["input"], "device": "Not here"}), "other.json")
    code, lines, _ = run_main(["--devices", "--profile", str(elsewhere)], devices_loader=loader)
    assert code == 0 and len(lines) == 3 and not any(line["selected"] for line in lines)

    def no_sounddevice() -> Any:
        raise ModuleNotFoundError("No module named 'sounddevice'")

    code, lines, log = run_main(["--devices"], devices_loader=no_sounddevice)
    assert (code, lines) == (2, []) and log.count("\n") == 1 and "sounddevice" in log


@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["--clip", "a.wav"],
        ["--profile", "p.json", "--capture-clip", "x.wav"],
        ["--profile", "p.json", "--capture-clip", "x.wav", "--seconds", "0.5"],
        ["--profile", "p.json", "--capture-clip", "x.wav", "--seconds", "61"],
        ["--profile", "p.json", "--capture-clip", "x.wav", "--seconds", "nan"],
        ["--profile", "p.json", "--seconds", "3"],
        ["--profile", "p.json", "--clip", "a.wav", "--devices"],
    ],
)
def test_usage_errors_exit_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as usage:
        worker.main(argv)
    assert usage.value.code == 2


# ---- the real script as a process -------------------------------------------------------------------------------


def run_script(args: list[str], stdin: bytes) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run([sys.executable, "-I", str(WORKER_PATH), *args], input=stdin, capture_output=True, timeout=60)


def stderr_lines(result: subprocess.CompletedProcess[bytes]) -> list[str]:
    return result.stderr.decode("utf-8").splitlines()


def test_script_exit_codes_and_streams(tmp_path: Path) -> None:
    argv = ["--profile", str(write_profile(tmp_path))]
    eof = run_script(argv, b"")
    assert (eof.returncode, eof.stdout, eof.stderr) == (0, b"", b"")
    for stdin, code in ((b"garbage\n", 3), (request_line(v=2), 4)):
        result = run_script(argv, stdin)
        assert (result.returncode, result.stdout) == (code, b"")
        assert len(stderr_lines(result)) == 1
    refused = run_script(argv, request_line(max_s=0.5))
    assert refused.returncode == 0 and refused.stderr == b""
    detail = "max_s must be a number from 1 to 60"
    assert refused.stdout == worker.encode_line(worker.build_refusal(REQUEST_ID, "bad_request", detail))
    assert refused.stdout.isascii() and refused.stdout.count(b"\n") == 1
    bad = write_profile(tmp_path, profile_dict(volume=1), "bad.json")
    result = run_script(["--profile", str(bad)], request_line())
    assert (result.returncode, result.stdout) == (2, b"")
    assert stderr_lines(result) == ["hearing.json: volume: is not a hearing.json v1 key"]
    missing = run_script(["--profile", str(tmp_path / "none.json")], request_line())
    assert missing.returncode == 2 and stderr_lines(missing)[0].startswith("hearing.json: cannot read ")
    usage = run_script([], b"")
    assert usage.returncode == 2 and usage.stdout == b""


# ---- the test double --------------------------------------------------------------------------------------------


class Session:
    """The double as a process, its lines read on a thread so that a wait that never ends fails the test, not hangs it."""

    def __init__(self, *args: str) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-I", str(FAKE_PATH), *args],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.lines: queue.Queue[bytes] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        assert self.process.stdout is not None
        for line in self.process.stdout:
            self.lines.put(line)
        self.lines.put(b"")

    def send(self, request: bytes) -> None:
        assert self.process.stdin is not None
        self.process.stdin.write(request)
        self.process.stdin.flush()

    def next(self, timeout: float = 15.0) -> dict[str, Any] | None:
        line = self.lines.get(timeout=timeout)
        return json.loads(line) if line else None

    def everything(self) -> list[dict[str, Any]]:
        seen = []
        while (line := self.next()) is not None:
            seen.append(line)
        return seen

    def close_stdin(self) -> None:
        assert self.process.stdin is not None
        self.process.stdin.close()

    def finish(self, timeout: float = 15.0) -> int:
        return self.process.wait(timeout)

    def kill(self) -> None:
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        for pipe in (self.process.stdin, self.process.stdout, self.process.stderr):
            if pipe is not None:
                pipe.close()


@pytest.fixture
def fake() -> Iterator[Callable[..., Session]]:
    sessions: list[Session] = []

    def start(*args: str) -> Session:
        sessions.append(Session(*args))
        return sessions[-1]

    yield start
    for session in sessions:
        session.kill()


def test_the_double_speaks_listening_captured_then_the_reply(fake: Callable[..., Session]) -> None:
    session = fake("--profile", "unused.json")
    session.send(request_line())
    listening, captured, reply = session.next(), session.next(), session.next()
    assert listening is not None and captured is not None and reply is not None
    assert [line["id"] for line in (listening, captured, reply)] == [REQUEST_ID] * 3
    assert (listening["event"], captured["event"], reply["ok"]) == ("listening", "captured", True)
    assert (captured["captured_s"], captured["ended_by"]) == (0.5, "phrase_end"), "the default reply's own window"
    assert len(reply["frames"]["f0_hz"]) == len(reply["frames"]["voiced_p"]) == len(reply["frames"]["rms_dbfs"]) == 43
    session.close_stdin()
    assert session.next() is None and session.finish() == 0


def test_the_double_and_the_worker_agree_on_the_wire(fake: Callable[..., Session], tmp_path: Path) -> None:
    session = fake()
    session.send(request_line())
    double_lines = [session.next(), session.next(), session.next()]
    trace: list[str] = []
    _, real_lines, _ = run_main(
        ["--profile", str(write_profile(tmp_path))], request_line(), trace=trace,
        capture=FakeCapture(trace), analysis=FakeAnalysis(trace),
    )
    for double, real in zip(double_lines, real_lines):
        assert double is not None and list(double) == list(real)
    assert double_lines[2] is not None
    for part in ("analysis", "window", "frames"):
        assert list(double_lines[2][part]) == list(real_lines[2][part]), part
    double_module = load_module(FAKE_PATH, "fake_hearing_worker_under_test")
    assert (double_module.ERROR_CODES, double_module.PROTOCOL_VERSION) == (worker.ERROR_CODES, worker.PROTOCOL_VERSION)
    assert double_module.MAX_LINE_BYTES == worker.MAX_LINE_BYTES


def test_the_double_imports_only_the_standard_library() -> None:
    source = FAKE_PATH.read_text(encoding="utf-8")
    for in_functions in (False, True):
        assert import_roots(source, in_functions=in_functions) <= sys.stdlib_module_names


def read_timeline(path: Path, *names: str) -> dict[str, float]:
    """The double's own clock at each step (``--timeline``, one JSON object per line): nothing here depends on when the
    test's reader runs. The last value of a repeated name wins; a mark in ``names`` that is absent fails by name. A last
    line with no terminating newline is a write still in progress and is skipped; a terminated line that is not JSON
    raises."""
    marks: dict[str, float] = {}
    lines = path.read_text(encoding="utf-8").split("\n")
    lines.pop()  # what follows the last newline: empty when the last record is complete, else the unfinished one
    for line in lines:
        mark = json.loads(line)
        marks[mark["name"]] = mark["t"]
    for name in names:
        assert name in marks, f"the timeline has no {name} mark (it has {sorted(marks)})"
    return marks


def test_the_double_waits_its_hold_then_captures(fake: Callable[..., Session], tmp_path: Path) -> None:
    timeline = tmp_path / "timeline.json"
    session = fake("--hold", "0.6", "--timeline", str(timeline))
    session.send(request_line())
    listening = session.next()
    assert listening is not None and listening["event"] == "listening"
    captured = session.next()
    assert captured is not None
    marks = read_timeline(timeline, "listening_at", "hold_began_at", "captured_at")
    assert marks["listening_at"] <= marks["hold_began_at"]
    assert marks["captured_at"] - marks["hold_began_at"] >= 0.5, "the double itself waited out its hold"
    assert captured["ended_by"] == "phrase_end", "stdin was still open: nothing stopped the hold"


def test_the_double_holds_the_window_open_until_stdin_closes(fake: Callable[..., Session]) -> None:
    session = fake("--hold", "60")
    session.send(request_line())
    assert session.next() is not None
    with pytest.raises(queue.Empty):
        session.next(timeout=0.5)  # held: no captured yet
    session.close_stdin()
    captured, reply = session.next(), session.next()
    assert captured is not None and reply is not None
    assert captured["ended_by"] == "stop" and 0.4 <= captured["captured_s"] < 30
    assert reply["window"]["ended_by"] == "stop" and reply["window"]["captured_s"] == captured["captured_s"]
    assert reply["ok"] is True and session.finish() == 0


def test_the_double_sends_the_reply_in_its_frames_file(fake: Callable[..., Session], tmp_path: Path) -> None:
    body = {
        "v": 9, "id": "not the request's", "engine": "librosa", "engine_version": "9.9",
        "window": {"captured_s": 3.2, "ended_by": "max_seconds"},
        "frames": {"hop_s": 0.0116, "f0_hz": [440.0], "voiced_p": [1.0], "rms_dbfs": [-20.0]},
        "onsets_s": [],
    }
    track = tmp_path / "track.json"
    track.write_text(json.dumps(body), encoding="utf-8")
    session = fake("--frames", str(track))
    session.send(request_line())
    _, captured, reply = session.everything()
    assert (captured["captured_s"], captured["ended_by"]) == (3.2, "max_seconds")
    assert reply == {"v": 1, "id": REQUEST_ID, "ok": True, **{k: v for k, v in body.items() if k not in ("v", "id")}}
    refusal = tmp_path / "refusal.json"
    refusal.write_text(json.dumps({"ok": False, "error": "analysis_failed", "detail": "from the file"}), encoding="utf-8")
    session = fake("--frames", str(refusal))
    session.send(request_line())
    assert session.everything()[-1] == {
        "v": 1, "id": REQUEST_ID, "ok": False, "error": "analysis_failed", "detail": "from the file",
    }


@pytest.mark.parametrize("code", ["bad_request", "device_unavailable", "device_busy", "unsupported"])
def test_the_double_refuses_before_any_event(fake: Callable[..., Session], code: str) -> None:
    session = fake("--fail", code)
    session.send(request_line())
    assert session.everything() == [{
        "v": 1, "id": REQUEST_ID, "ok": False, "error": code, "detail": f"fake hearing worker: refusing with {code}",
    }]
    assert session.finish() == 0


@pytest.mark.parametrize(
    ("code", "sequence"),
    [("device_lost", ["listening", "device_lost"]), ("analysis_failed", ["listening", "captured", "analysis_failed"])],
)
def test_the_double_fails_where_the_real_worker_fails(fake: Callable[..., Session], code: str, sequence: list[str]) -> None:
    session = fake("--fail", code)
    session.send(request_line())
    assert [line.get("event", line.get("error")) for line in session.everything()] == sequence
    assert session.finish() == 0


@pytest.mark.parametrize(("moment", "events"), [("listening", ["listening"]), ("captured", ["listening", "captured"])])
def test_the_double_crashes_after_an_event_with_no_reply(fake: Callable[..., Session], moment: str, events: list[str]) -> None:
    session = fake("--crash-after", moment)
    session.send(request_line())
    assert [line["event"] for line in session.everything()] == events
    assert session.finish() == 9


def test_the_double_hangs_after_captured_until_it_is_killed(fake: Callable[..., Session]) -> None:
    session = fake("--hang")
    session.send(request_line())
    assert [session.next()["event"], session.next()["event"]] == ["listening", "captured"]  # type: ignore[index]
    session.close_stdin()  # a closed pipe does not end a hang
    with pytest.raises(queue.Empty):
        session.next(timeout=0.5)
    assert session.process.poll() is None
    session.kill()
    assert session.process.returncode != 0


def test_fake_worker_reply_delay_is_killable(fake: Callable[..., Session], tmp_path: Path) -> None:
    timeline = tmp_path / "timeline.json"
    quick = fake("--reply-delay", "0.6", "--timeline", str(timeline))
    quick.send(request_line())
    assert quick.next()["event"] == "listening"  # type: ignore[index]
    assert quick.next()["event"] == "captured"  # type: ignore[index]
    reply = quick.next()
    assert reply is not None and reply["ok"] is True
    marks = read_timeline(timeline, "captured_at", "reply_delay_began_at", "reply_at")
    assert marks["captured_at"] <= marks["reply_delay_began_at"]
    assert marks["reply_at"] - marks["reply_delay_began_at"] >= 0.5, "the reply comes after the delay"
    session = fake("--reply-delay", "60")
    session.send(request_line())
    assert [session.next()["event"], session.next()["event"]] == ["listening", "captured"]  # type: ignore[index]
    with pytest.raises(queue.Empty):
        session.next(timeout=0.5)  # the captured line is out and the reply is not
    assert session.process.poll() is None
    session.kill()
    assert session.process.returncode != 0
    assert session.lines.get(timeout=5) == b"", "a kill during the wait wrote no reply"


def test_the_double_is_slow_to_listen_on_request(fake: Callable[..., Session], tmp_path: Path) -> None:
    timeline = tmp_path / "timeline.json"
    session = fake("--slow-listening", "0.6", "--timeline", str(timeline))
    session.send(request_line())
    listening = session.next()
    assert listening is not None and listening["event"] == "listening"
    marks = read_timeline(timeline, "request_at", "listening_at")
    assert marks["listening_at"] - marks["request_at"] >= 0.5


def test_a_reader_holding_the_timeline_open_does_not_stop_the_double(fake: Callable[..., Session], tmp_path: Path) -> None:
    # H12-b published each mark by renaming a file onto the timeline, which Windows refuses while a reader holds the
    # file open: the double died after "listening" with no "captured" and no reply
    timeline = tmp_path / "timeline.json"
    session = fake("--hold", "0.6", "--timeline", str(timeline))
    session.send(request_line())
    listening = session.next()
    assert listening is not None and listening["event"] == "listening"
    with timeline.open("r", encoding="utf-8") as reader:  # open across the marks the double has still to write
        reader.read()
        rest = session.everything()
        stderr = session.process.stderr.read() if session.process.stderr else b""
        assert session.finish() == 0, stderr
        assert [line.get("event", "reply") for line in rest] == ["captured", "reply"], stderr
        assert rest[1]["ok"] is True
    marks = read_timeline(timeline, "request_at", "listening_at", "hold_began_at", "captured_at", "reply_at")
    assert marks["hold_began_at"] <= marks["captured_at"] <= marks["reply_at"]


def test_a_timeline_that_cannot_be_written_never_stops_the_double(fake: Callable[..., Session], tmp_path: Path) -> None:
    session = fake("--timeline", str(tmp_path))  # a directory: every append fails
    session.send(request_line())
    assert [line["event"] if "event" in line else "reply" for line in session.everything()] == [
        "listening", "captured", "reply",
    ]
    assert session.finish() == 0
    assert session.process.stderr is not None
    assert b"timeline mark request_at not written" in session.process.stderr.read()


def test_read_timeline_keeps_the_last_value_and_names_a_missing_mark(tmp_path: Path) -> None:
    timeline = tmp_path / "timeline.json"
    timeline.write_text('{"name": "request_at", "t": 1.0}\n{"name": "request_at", "t": 2.5}\n', encoding="utf-8")
    assert read_timeline(timeline, "request_at") == {"request_at": 2.5}
    with pytest.raises(AssertionError, match="no reply_at mark"):
        read_timeline(timeline, "request_at", "reply_at")


def test_read_timeline_skips_only_an_unterminated_last_line(tmp_path: Path) -> None:
    # K1 r3 R3-2: a write still in progress leaves a partial last line; the marks before it are complete
    timeline = tmp_path / "timeline.json"
    timeline.write_text('{"name": "request_at", "t": 1.0}\n{"name": "listening_at", "t"', encoding="utf-8")
    assert read_timeline(timeline, "request_at") == {"request_at": 1.0}
    with pytest.raises(AssertionError, match="no listening_at mark"):
        read_timeline(timeline, "request_at", "listening_at")
    timeline.write_text('{"name": "request_at", "t": 1.0}\n{"name": "listening_at", "t"\n', encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):  # the same text, terminated: a malformed record, not one in progress
        read_timeline(timeline, "request_at")
    timeline.write_text("", encoding="utf-8")
    assert read_timeline(timeline) == {}


def double_reply(**analysis: Any) -> dict[str, Any]:
    """The double's default reply with the given ``analysis`` fields replaced, its hop following the rate."""
    reply = load_module(FAKE_PATH, "fake_hearing_worker_for_replies").DEFAULT_REPLY
    reply = json.loads(json.dumps(reply))
    reply["analysis"].update(analysis)
    reply["frames"]["hop_s"] = reply["analysis"]["hop_length"] / reply["analysis"]["sample_rate"]
    return reply


def frames_a_capture_holds(captured_s: float, analysis: dict[str, Any]) -> int:
    samples = int(captured_s * analysis["sample_rate"])
    return 0 if samples < analysis["frame_length"] else 1 + samples // analysis["hop_length"]


@pytest.mark.parametrize("wait_s", [0.0, 0.3, 0.7])
def test_a_stopped_capture_keeps_its_measurements_consistent(
    fake: Callable[..., Session], wait_s: float
) -> None:
    # K1 r1 finding 5: captured_s, the frame arrays, the onsets and waited_s describe one and the same window. However
    # long the test is delayed (0.7 s is already more than the default reply's 43 frames), the reply never holds more
    # frames than it supplies, and never more than the window it reports.
    session = fake("--hold", "60")
    session.send(request_line())
    assert session.next() is not None
    if wait_s:
        time.sleep(wait_s)
    session.close_stdin()
    captured, reply = session.next(), session.next()
    assert captured is not None and reply is not None
    window, frames = reply["window"], reply["frames"]
    assert (window["ended_by"], window["captured_s"]) == ("stop", captured["captured_s"])
    assert captured["ended_by"] == "stop"
    supplied = len(double_reply()["frames"]["f0_hz"])
    held = min(supplied, frames_a_capture_holds(window["captured_s"], reply["analysis"]))
    assert {len(frames[key]) for key in ("f0_hz", "voiced_p", "rms_dbfs")} == {held}
    assert all(onset <= window["captured_s"] for onset in reply["onsets_s"])
    assert window["waited_s"] <= window["captured_s"]
    if wait_s:
        assert held > 0, "a capture of at least 0.3 s holds frames"


def test_a_stopped_capture_cuts_the_onsets_and_the_wait_to_its_window(fake: Callable[..., Session], tmp_path: Path) -> None:
    body = double_reply()
    body["window"].update(captured_s=30.0, waited_s=20.0)
    body["onsets_s"] = [0.0, 1.0, 25.0]
    track = tmp_path / "long.json"
    track.write_text(json.dumps(body), encoding="utf-8")
    session = fake("--frames", str(track), "--hold", "60")
    started = time.monotonic()
    session.send(request_line())
    assert session.next() is not None
    session.close_stdin()
    captured, reply = session.next(), session.next()
    elapsed = time.monotonic() - started
    assert captured is not None and reply is not None
    held = reply["window"]["captured_s"]
    assert captured["ended_by"] == "stop" and reply["window"]["ended_by"] == "stop", "the capture was stopped, not finished"
    assert held == captured["captured_s"] and reply["window"]["waited_s"] == min(20.0, held)
    assert held <= elapsed + 0.001, "the window is the time the double held, not the 30 s of the reply file"
    assert reply["onsets_s"] == [value for value in (0.0, 1.0, 25.0) if value <= held]
    assert all(len(array) <= 1 + int(held * 44100) // 512 for array in reply["frames"].values() if isinstance(array, list))


def test_the_listening_event_names_the_rate_the_analysis_names(fake: Callable[..., Session], tmp_path: Path) -> None:
    # K1 r1 finding 5: a reply analysed at 48 kHz was announced as 44.1 kHz
    body = double_reply(sample_rate=48000)
    track = tmp_path / "track48.json"
    track.write_text(json.dumps(body), encoding="utf-8")
    session = fake("--frames", str(track))
    session.send(request_line())
    listening, _, reply = session.everything()
    assert listening["sample_rate"] == reply["analysis"]["sample_rate"] == 48000
    plain = fake()
    plain.send(request_line())
    assert plain.next()["sample_rate"] == 44100  # type: ignore[index]


def test_the_double_records_the_request_it_received(fake: Callable[..., Session], tmp_path: Path) -> None:
    record = tmp_path / "request.json"
    session = fake("--record", str(record))
    line = request_line(max_s=12.0, until="window_end", fmin_hz=196.0)
    session.send(line)
    session.everything()
    assert record.read_bytes() == line


def test_the_double_exits_like_the_worker(tmp_path: Path) -> None:
    def run(stdin: bytes, *args: str) -> int:
        result = subprocess.run([sys.executable, "-I", str(FAKE_PATH), *args], input=stdin, capture_output=True, timeout=60)
        return result.returncode

    assert run(b"") == 0
    assert run(b"garbage\n") == 3
    assert run(request_line(v=2)) == 4
    assert run(request_line().replace(REQUEST_ID.encode(), b"short")) == 3
    assert run(request_line(), "--frames", str(tmp_path / "none.json")) == 2
    assert run(request_line(), "--fail", "not_a_code") == 2


# ---- --selftest and --level (H3) --------------------------------------------------------------------------------

NO_DEVICE: dict[str, Any] = {"meter_loader": unexpected_loader, "devices_loader": unexpected_loader, "clip_writer": unexpected_loader}
SELFTEST_NAMES = [
    "tone-g3", "tone-d4", "tone-a4", "tone-e5", "tone-a4-plus-7-cents", "tone-a4-minus-13-cents", "reattack-four-notes",
    "silence",
    # H3b (D-H3-3): two cases with the noise 45 dB below the tone (-70 dBFS), appended after the eight so that
    # SELFTEST_NAMES[:6] and selftest_cases()[:6] stay the six tones at -55 dBFS
    "tone-a4-noise70", "reattack-four-notes-noise70",
]


def selftest_run(argv: list[str] | None = None, analysis: Any = None, **kwargs: Any) -> tuple[int, list[dict[str, Any]], str, Any]:
    trace: list[str] = []
    fake = FakeAnalysis(trace) if analysis is None else analysis
    code, lines, log = run_main(["--selftest"] if argv is None else argv, trace=trace, analysis=fake, **NO_DEVICE, **kwargs)
    return code, lines, log, fake


@pytest.fixture(scope="module")
def selftest_cases() -> dict[str, Any]:
    return {case.name: case for case in worker.selftest_cases()}


def tree(root: Path) -> dict[str, bytes | None]:
    return {str(path.relative_to(root)): (path.read_bytes() if path.is_file() else None) for path in sorted(root.rglob("*"))}


def test_selftest_prints_every_case_with_its_frames_and_ground_truth() -> None:
    code, lines, log, analysis = selftest_run()
    assert (code, log) == (0, "")
    assert [line["case"] for line in lines] == SELFTEST_NAMES
    assert all(set(line) == {"case", "truth", "reply"} for line in lines)
    truths = {line["case"]: line["truth"] for line in lines}
    held = [truths[name] for name in SELFTEST_NAMES[:6]]
    assert [(t["notes"][0]["midi"], t["notes"][0]["cents"]) for t in held] == [
        (55, 0.0), (62, 0.0), (69, 0.0), (76, 0.0), (69, 7.0), (69, -13.0),
    ]
    assert all(t["kind"] == "tone" and (t["notes"][0]["start_s"], t["notes"][0]["dur_s"]) == (0.0, 3.0) for t in held)
    assert [(n["midi"], n["start_s"], n["dur_s"]) for n in truths["reattack-four-notes"]["notes"]] == [
        (69, 0.3, 0.7), (69, 1.0, 0.7), (76, 1.7, 0.7), (76, 2.4, 0.7),
    ]
    assert (truths["silence"]["kind"], truths["silence"]["notes"]) == ("silence", [])
    quiet_tone, quiet_sequence = truths["tone-a4-noise70"], truths["reattack-four-notes-noise70"]
    assert (quiet_tone["kind"], quiet_tone["notes"]) == ("tone", truths["tone-a4"]["notes"])
    assert (quiet_sequence["kind"], quiet_sequence["notes"]) == ("sequence", truths["reattack-four-notes"]["notes"])
    ids = [line["reply"]["id"] for line in lines]
    assert len(set(ids)) == 10 and all(re_id(value) for value in ids)
    for line, seconds in zip(lines, (3.0,) * 6 + (3.4, 2.0, 3.0, 3.4), strict=True):
        reply = line["reply"]
        assert reply["ok"] is True and reply["engine"] == "librosa"
        assert (reply["window"]["captured_s"], reply["window"]["ended_by"], reply["window"]["overflows"]) == (seconds, "max_seconds", 0)
        assert reply["window"]["gate_dbfs"] == -45.0
        assert reply["frames"]["hop_s"] == round(512 / 44100, 4) and reply["frames"]["f0_hz"][0] is None
    assert analysis.calls == [(len(case.samples), 44100, 175.0, 1760.0) for case in worker.selftest_cases()]
    waits = [line["reply"]["window"]["waited_s"] for line in lines]
    assert waits[:6] == [0.0] * 6, "a tone is sound from its first block"
    assert 0.3 - 1024 / RATE <= waits[6] <= 0.3 + 1024 / RATE, "the sequence's wait is the gate's: the first block loud enough"
    assert waits[7] == 2.0, "silence has no first sound: the wait is the whole capture"
    assert waits[8] == 0.0, "the quieter noise changes nothing: a tone is sound from its first block"
    assert 0.3 - 1024 / RATE <= waits[9] <= 0.3 + 1024 / RATE, "and the sequence's first sound is still its first note"


def test_selftest_gate_is_the_profiles_when_given_and_the_default_otherwise(tmp_path: Path) -> None:
    _, lines, _, _ = selftest_run()
    assert {line["reply"]["window"]["gate_dbfs"] for line in lines} == {-45.0}
    quiet_room = profile_dict(gate={"sound_dbfs": -52.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5}, pitch={"fmin_hz": 300.0, "fmax_hz": 400.0})
    code, lines, _, analysis = selftest_run(["--selftest", "--profile", str(write_profile(tmp_path, quiet_room))])
    assert code == 0 and {line["reply"]["window"]["gate_dbfs"] for line in lines} == {-52.0}
    assert {call[2:] for call in analysis.calls} == {(175.0, 1760.0)}, "the profile's pitch range is not the self-test's"
    bad = write_profile(tmp_path, profile_dict(volume=1), "bad.json")
    code, lines, log, _ = selftest_run(["--selftest", "--profile", str(bad)])
    assert (code, lines) == (2, []) and log == "hearing.json: volume: is not a hearing.json v1 key\n"


def test_selftest_opens_no_device_and_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "keep.txt").write_text("kept", encoding="utf-8")
    before = tree(tmp_path)
    monkeypatch.chdir(tmp_path)
    code, lines, _, _ = selftest_run()  # the capture, meter, devices and clip-writer loaders all fail the test if called
    assert code == 0 and len(lines) == 10  # H3b: ten cases (the two -70 dBFS cases are new)
    assert tree(tmp_path) == before


def test_selftest_levels_sit_on_the_right_side_of_the_default_gate(selftest_cases: dict[str, Any]) -> None:
    gate = worker.DEFAULT_SOUND_DBFS

    def level(case: str, first: float, last: float) -> float:
        samples = selftest_cases[case].samples
        return worker.block_dbfs(samples[int(first * RATE):int(last * RATE)])

    for name in SELFTEST_NAMES[:6]:
        truth = selftest_cases[name].truth
        assert truth["tone_dbfs"] == truth["tone_min_dbfs"] == -25.0 and truth["noise_dbfs"] == -55.0
        assert level(name, 0.5, 2.5) == pytest.approx(-25.0, abs=0.1), "the tone, 20 dB above the gate"
        assert level(name, 0.5, 2.5) - gate >= 19.0
    sequence = selftest_cases["reattack-four-notes"]
    assert sequence.truth["tone_dbfs"] == -25.0 and sequence.truth["tone_min_dbfs"] == -37.0 and sequence.truth["noise_dbfs"] == -55.0
    assert sequence.truth["tone_min_dbfs"] - gate >= 7.0 and gate - sequence.truth["noise_dbfs"] >= 9.0
    lead_in, tail = level("reattack-four-notes", 0.0, 0.28), level("reattack-four-notes", 3.12, 3.4)
    assert lead_in == pytest.approx(-55.0, abs=0.3) and tail == pytest.approx(-55.0, abs=0.3), "noise alone, 10 dB below the gate"
    samples = sequence.samples
    for note in sequence.truth["notes"]:
        start = int((note["start_s"] + 0.03) * RATE)
        blocks = [worker.block_dbfs(samples[at:at + 1024]) for at in range(start, start + int(0.65 * RATE) - 1024, 1024)]
        assert min(blocks) > gate + 5.0, "every block of every note, down to the end of its fade, is above the gate"
    assert not selftest_cases["silence"].samples.any() and selftest_cases["silence"].truth["noise_dbfs"] == -200.0
    assert len(selftest_cases["silence"].samples) == 2 * RATE


def test_selftest_quiet_cases_have_the_noise_45_db_below_the_tone(selftest_cases: dict[str, Any]) -> None:
    # H3b (D-H3-3): the same tone and sequence with white noise at -70 dBFS, 25 dB below the default gate
    tone, sequence = selftest_cases["tone-a4-noise70"], selftest_cases["reattack-four-notes-noise70"]
    for case, loud in ((tone, selftest_cases["tone-a4"]), (sequence, selftest_cases["reattack-four-notes"])):
        assert case.truth["noise_dbfs"] == -70.0 and case.truth["tone_dbfs"] == -25.0
        assert case.truth["tone_min_dbfs"] == loud.truth["tone_min_dbfs"] and case.truth["notes"] == loud.truth["notes"]
        assert len(case.samples) == len(loud.samples) and not np.array_equal(case.samples, loud.samples)
    assert worker.DEFAULT_SOUND_DBFS - tone.truth["noise_dbfs"] == 25.0
    lead_in = worker.block_dbfs(sequence.samples[:int(0.28 * RATE)])
    assert lead_in == pytest.approx(-70.0, abs=0.3), "noise alone before the first note: 25 dB below the gate"
    assert worker.block_dbfs(tone.samples[int(0.5 * RATE):int(2.5 * RATE)]) == pytest.approx(-25.0, abs=0.1)
    assert selftest_cases["tone-a4"].truth["noise_dbfs"] == -55.0, "the first eight cases keep their noise"


def test_selftest_tones_are_a_fundamental_and_eight_harmonics_at_one_over_k(selftest_cases: dict[str, Any]) -> None:
    def amplitude(case: str, hz: float) -> float:
        samples = selftest_cases[case].samples[int(0.5 * RATE):int(2.5 * RATE)].astype(np.float64)
        seconds = (np.arange(len(samples)) + int(0.5 * RATE)) / RATE
        return float(2.0 * abs(np.sum(samples * np.exp(-2j * np.pi * hz * seconds))) / len(samples))

    for name, hz in (("tone-g3", 195.9977), ("tone-a4", 440.0), ("tone-e5", 659.2551), ("tone-a4-plus-7-cents", 441.7827)):
        fundamental = amplitude(name, hz)
        for order in range(2, 10):
            assert amplitude(name, order * hz) / fundamental == pytest.approx(1.0 / order, rel=0.01), (name, order)
        assert amplitude(name, 10 * hz) / fundamental < 0.001, "nothing above the eighth harmonic"
    assert amplitude("tone-a4-plus-7-cents", 441.7827) > 5 * amplitude("tone-a4-plus-7-cents", 440.0)
    assert amplitude("tone-a4-minus-13-cents", 436.7084) > 5 * amplitude("tone-a4-minus-13-cents", 440.0)
    attack = selftest_cases["tone-a4"].samples

    def rms(first: float, last: float) -> float:
        return float(np.sqrt(np.mean(attack[int(first * RATE):int(last * RATE)].astype(np.float64) ** 2)))

    steady = rms(0.5, 1.0)
    assert rms(0.0205, 0.0205 + 4 / 440) / steady == pytest.approx(0.5, abs=0.1), "a 50 ms ramp is half way at 25 ms"
    assert rms(0.0, 0.005) / steady < 0.15 and rms(0.06, 0.06 + 16 / 440) / steady == pytest.approx(1.0, abs=0.03)


def test_selftest_sequence_is_struck_again_at_each_known_onset(selftest_cases: dict[str, Any]) -> None:
    samples = selftest_cases["reattack-four-notes"].samples

    def level(first: float, last: float) -> float:
        return worker.block_dbfs(samples[int(first * RATE):int(last * RATE)])

    notes = selftest_cases["reattack-four-notes"].truth["notes"]
    for note in notes:
        onset = note["start_s"]
        assert level(onset + 0.015, onset + 0.03) - level(onset - 0.03, onset - 0.015) >= 8.0, onset
        assert 8.0 <= level(onset + 0.05, onset + 0.1) - level(onset + 0.6, onset + 0.68) <= 12.0, "each note fades, then is struck"
    assert [round(second["start_s"] - first["start_s"], 4) for first, second in zip(notes, notes[1:])] == [0.7, 0.7, 0.7]


def test_selftest_is_the_same_every_run() -> None:
    first, second = worker.selftest_cases(), worker.selftest_cases()
    assert [case.name for case in first] == SELFTEST_NAMES
    assert all(a.samples.dtype == np.float32 and np.array_equal(a.samples, b.samples) and a.truth == b.truth for a, b in zip(first, second))


def test_selftest_a_case_the_analysis_cannot_do_is_a_refusal_and_the_rest_still_print() -> None:
    class Flaky(FakeAnalysis):
        def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]:
            super().analyse(samples, sample_rate, fmin_hz, fmax_hz)
            if len(self.calls) == 3:
                raise RuntimeError("pyin blew up")
            if len(self.calls) == 5:
                raise worker.WorkerError("unsupported", "too many frames")
            return canned_result()

    code, lines, log, _ = selftest_run(analysis=Flaky([]))
    assert code == 0 and len(lines) == 10  # H3b: ten cases
    assert [line["reply"]["ok"] for line in lines] == [True, True, False, True, False, True, True, True, True, True]
    assert lines[2]["reply"] == {
        "v": 1, "id": f"{3:032x}", "ok": False, "error": "analysis_failed", "detail": "RuntimeError: pyin blew up",
    }
    assert (lines[4]["reply"]["error"], lines[4]["reply"]["detail"]) == ("unsupported", "too many frames")
    assert "pyin blew up" in log


def test_selftest_without_its_packages_is_exit_2_with_one_line_and_no_output() -> None:
    def no_librosa() -> Any:
        raise ModuleNotFoundError("No module named 'librosa'")

    code, lines, log = run_main(["--selftest"], analysis_loader=no_librosa, **NO_DEVICE)
    assert (code, lines) == (2, []) and log.count("\n") == 1 and "librosa" in log


@pytest.mark.parametrize(
    "argv",
    [
        ["--profile", "p.json", "--level"],
        ["--profile", "p.json", "--level", "--seconds", "0.5"],
        ["--profile", "p.json", "--level", "--seconds", "61"],
        ["--profile", "p.json", "--level", "--seconds", "nan"],
        ["--level", "--seconds", "5"],
        ["--profile", "p.json", "--level", "--clip", "a.wav"],
        ["--profile", "p.json", "--level", "--capture-clip", "x.wav", "--seconds", "5"],
        ["--selftest", "--seconds", "3"],
        ["--selftest", "--clip", "a.wav"],
        ["--profile", "p.json", "--selftest", "--devices"],
        ["--profile", "p.json", "--selftest", "--level", "--seconds", "5"],
    ],
)
def test_level_and_selftest_usage_errors_exit_2(argv: list[str]) -> None:
    with pytest.raises(SystemExit) as usage:
        worker.main(argv)
    assert usage.value.code == 2


def level_run(
    tmp_path: Path, script: list[Any], *, seconds: str = "1", channel: int = 1, sd: Any = None, **input_overrides: Any,
) -> tuple[int, list[dict[str, Any]], str, Any, list[Any]]:
    sd = FakeSounddevice(script=script) if sd is None else sd
    meters: list[Any] = []

    def meter_loader(profile: Any) -> Any:
        meters.append(worker.load_meter(profile, sounddevice=sd))
        return meters[-1]

    profile = write_profile(tmp_path, profile_dict(input={**profile_dict()["input"], "channel": channel, **input_overrides}))
    code, lines, log = run_main(["--level", "--seconds", seconds, "--profile", str(profile)], meter_loader=meter_loader)
    return code, lines, log, sd, meters


def test_level_prints_each_channels_loudest_block_twice_a_second_then_a_summary(tmp_path: Path) -> None:
    loud, quiet = stereo_block(0.1, 0.001), stereo_block(0.001, 0.001)
    script = [quiet] * 10 + [loud] + [quiet] * 33  # 44 blocks: a second of audio; one loud block in the first half second
    code, lines, log, sd, _ = level_run(tmp_path, script)
    assert (code, log) == (0, "")
    assert lines[:2] == [
        {"line": "level", "t_s": 0.5, "block_rms_dbfs": [-20.0, -60.0]},
        {"line": "level", "t_s": 1.0, "block_rms_dbfs": [-60.0, -60.0]},
    ], "a row is each channel's loudest block of its half second; device channel 1 first"
    assert len(lines) == 3 and lines[2]["line"] == "summary"
    assert {key: value for key, value in lines[2].items() if key != "line"} == {
        "channel": 1, "channels_open": 2, "sample_rate": 44100, "exclusive": False, "seconds": 1.0,
        "noise_floor_dbfs": -60.0, "loudest_dbfs": -20.0, "suggested_gate_dbfs": -45.0, "overflows": 0,
    }
    assert sd.streams[0].calls == ["start", "stop", "close"]


def test_level_shows_every_half_second_and_a_last_partial_one() -> None:
    meter_rows: list[dict[str, Any]] = []
    levels = worker._Levels(2, 0, int(1.3 * RATE), RATE)
    block = stereo_block(0.01, 0.0)
    for _ in range(56):
        levels.on_block(block, BLOCK, None, SimpleNamespace(input_overflow=False))
    while not levels.rows.empty():
        meter_rows.append(levels.rows.get_nowait())
    assert [row["t_s"] for row in meter_rows] == [0.5, 1.0, 1.3]
    assert levels.done.is_set() and levels.samples == int(1.3 * RATE)
    levels.on_block(block, BLOCK, None, SimpleNamespace(input_overflow=False))
    assert levels.rows.empty() and levels.samples == int(1.3 * RATE), "a block after the end is ignored"


@pytest.mark.parametrize(
    ("amplitude", "floor", "suggested"),
    [(0.001, -60.0, -45.0), (0.01, -40.0, -25.0), (0.1, -20.0, -10.0), (0.5, -6.0, -10.0), (0.0, -200.0, -90.0)],
)
def test_level_suggests_the_noise_floor_plus_fifteen_db_within_the_gate_range(
    tmp_path: Path, amplitude: float, floor: float, suggested: float,
) -> None:
    code, lines, _, _, _ = level_run(tmp_path, [stereo_block(amplitude, 0.3)] * 44)
    assert code == 0
    summary = lines[-1]
    assert (summary["noise_floor_dbfs"], summary["suggested_gate_dbfs"]) == (floor, suggested)
    assert worker.GATE_MARGIN_DB == 15.0 and worker.GATE_SOUND_DBFS_RANGE == (-90.0, -10.0)


def test_level_noise_floor_is_the_tenth_percentile_of_the_profile_channels_blocks(tmp_path: Path) -> None:
    quiet, loud = stereo_block(0.001, 0.0), stereo_block(0.1, 0.0)
    code, lines, _, _, _ = level_run(tmp_path, [quiet] * 6 + [loud] * 38)  # 6 of 44 blocks are quiet: 13.6 %
    assert code == 0 and lines[-1]["noise_floor_dbfs"] == -60.0 and lines[-1]["loudest_dbfs"] == -20.0
    code, lines, _, _, _ = level_run(tmp_path, [quiet] * 5 + [loud] * 39)  # rank 4.3 of 44: a third of the way up from -60 to -20 dB, as numpy
    assert code == 0 and lines[-1]["noise_floor_dbfs"] == -48.0
    code, lines, _, _, _ = level_run(tmp_path, [quiet] * 4 + [loud] * 40)  # 4 quiet blocks are 9.1 %: below the 10th percentile
    assert code == 0 and lines[-1]["noise_floor_dbfs"] == -20.0


def test_level_reads_the_profiles_channel_for_the_floor_and_shows_both(tmp_path: Path) -> None:
    script = [stereo_block(0.1, 0.001)] * 44
    _, first, _, _, _ = level_run(tmp_path, script, channel=1)
    _, second, _, _, _ = level_run(tmp_path, script, channel=2)
    assert first[0]["block_rms_dbfs"] == second[0]["block_rms_dbfs"] == [-20.0, -60.0], "every channel, whichever the profile names"
    assert (first[-1]["channel"], first[-1]["noise_floor_dbfs"], first[-1]["suggested_gate_dbfs"]) == (1, -20.0, -10.0)
    assert (second[-1]["channel"], second[-1]["noise_floor_dbfs"], second[-1]["suggested_gate_dbfs"]) == (2, -60.0, -45.0)


def test_level_counts_overflows_and_keeps_no_audio(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 44, overflow_blocks=(3, 9))
    work = tmp_path / "work"
    work.mkdir()
    before = tree(work)
    code, lines, _, _, meters = level_run(tmp_path, [], sd=sd)
    assert code == 0 and lines[-1]["overflows"] == 2
    levels = meters[0]._levels
    assert not any(isinstance(value, np.ndarray) for value in vars(levels).values()), "levels only: no sample is kept"
    assert levels.rows.empty() and all(type(block) is float for block in levels.blocks) and len(levels.blocks) == 44
    assert tree(work) == before


class FaithfulSounddevice(FakeSounddevice):
    """``WasapiSettings`` takes only the keywords the real ``sounddevice.WasapiSettings`` takes, and each call is recorded."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.settings_calls: list[dict[str, Any]] = []

    def WasapiSettings(self, **kwargs: Any) -> Any:  # noqa: N802 - sounddevice's own name
        unexpected = set(kwargs) - {"exclusive", "auto_convert", "explicit_sample_format"}
        if unexpected:
            raise TypeError(f"WasapiSettings() got an unexpected keyword argument {sorted(unexpected)[0]!r}")
        self.settings_calls.append(kwargs)
        return SimpleNamespace(**kwargs)


class RecordingSink:
    def __init__(self) -> None:
        self.made: list[tuple[int, int, int]] = []

    def make(self, channels: int, column: int, rate: int) -> Any:
        self.made.append((channels, column, rate))
        return self

    def on_block(self, indata: Any, frames: int, time_info: Any, status: Any) -> None:
        pass


OPEN_VARIANTS = [
    ({}, INPUT_INDEX, 1, 44100, {"exclusive": False}),
    ({"channel": 2}, INPUT_INDEX, 2, 44100, {"exclusive": False}),
    ({"exclusive": True, "sample_rate": 48000}, INPUT_INDEX, 1, 48000, {"exclusive": True}),
    ({"device": "Microphone (BRIO)", "host_api": "wasapi"}, 3, 1, 48000, {"exclusive": False}),
    ({"device": "Microphone (BRIO)", "host_api": "mme"}, 0, 1, 48000, None),
]


def test_the_faithful_sounddevice_refuses_a_keyword_the_pinned_wasapi_settings_does_not_have() -> None:
    with pytest.raises(TypeError, match="grow_on_underrun"):
        FaithfulSounddevice().WasapiSettings(exclusive=False, grow_on_underrun=True)
    assert FaithfulSounddevice().WasapiSettings(exclusive=True, auto_convert=False, explicit_sample_format=False).exclusive is True


@pytest.mark.parametrize(("overrides", "index", "channel", "rate", "settings"), OPEN_VARIANTS)
def test_the_one_endpoint_opening_path_gives_the_stream_exactly_the_profiles_endpoint(
    tmp_path: Path, overrides: dict[str, Any], index: int, channel: int, rate: int, settings: dict[str, Any] | None,
) -> None:
    spec = loaded_profile(tmp_path, input={**profile_dict()["input"], **overrides})["input"]
    sd, sink = FaithfulSounddevice(), RecordingSink()
    opened = worker.open_endpoint(sd, spec, sink.make)
    assert sd.settings_calls == ([] if settings is None else [settings])
    (stream,) = sd.streams
    assert stream.kwargs == {
        "device": index, "channels": 2, "samplerate": rate, "dtype": "float32", "blocksize": worker.CAPTURE_BLOCKSIZE,
        "extra_settings": None if settings is None else SimpleNamespace(**settings), "callback": sink.on_block,
    }
    assert stream.calls == ["start"] and sink.made == [(2, channel - 1, rate)]
    assert (opened.stream, opened.sink, opened.channels, opened.rate) == (stream, sink, 2, rate)


def test_the_one_endpoint_opening_path_refuses_and_cleans_up_as_the_capture_always_did(tmp_path: Path) -> None:
    def refusal(overrides: dict[str, Any], sd: Any) -> tuple[Any, RecordingSink]:
        spec = loaded_profile(tmp_path, input={**profile_dict()["input"], **overrides})["input"]
        sink = RecordingSink()
        with pytest.raises(worker.WorkerError) as caught:
            worker.open_endpoint(sd, spec, sink.make)
        return caught.value, sink

    for overrides in ({"device": "Not here"}, {"channel": 3}, {"device": "Microphone (BRIO)", "host_api": "mme", "exclusive": True}):
        sd = FaithfulSounddevice()
        error, sink = refusal(overrides, sd)
        assert (sd.streams, sink.made, sd.settings_calls) == ([], [], []), overrides
        assert error.code == ("unsupported" if "exclusive" in overrides else "device_unavailable"), overrides
        assert ("needs the WASAPI host API" in error.detail) == ("exclusive" in overrides)
    busy = FaithfulSounddevice(refuse_open=True)
    error, _ = refusal({}, busy)
    assert error.code == "device_busy" and busy.streams[0].calls == ["start", "close"], "a stream that failed to start is closed"


@pytest.mark.parametrize("consumer", ["capture", "meter"])
def test_the_capture_and_the_level_meter_both_open_through_the_one_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, consumer: str,
) -> None:
    profile = loaded_profile(tmp_path)
    sd = FaithfulSounddevice(script=[stereo_block(0.1, 0.1)] * 3)
    calls: list[tuple[Any, Any]] = []
    real = worker.open_endpoint

    def spy(given_sd: Any, spec: Any, make_sink: Any) -> Any:
        calls.append((given_sd, spec))
        return real(given_sd, spec, make_sink)

    monkeypatch.setattr(worker, "open_endpoint", spy)
    if consumer == "capture":
        facts = worker.load_capture(profile, sounddevice=sd).start(1.0, a_gate("window_end"))
    else:
        facts = worker.load_meter(profile, sounddevice=sd).start(1.0)
    assert calls == [(sd, profile["input"])] and len(sd.streams) == 1
    assert (facts["channel"], facts["channels_open"], facts["sample_rate"], facts["exclusive"]) == (1, 2, RATE, False)


def test_level_refusals_are_exit_2_with_one_stderr_line_and_no_summary(tmp_path: Path) -> None:
    class Refusing(FakeSounddevice):
        def InputStream(self, **kwargs: Any) -> Any:  # noqa: N802
            raise FakePortAudioError("Invalid sample rate [PaErrorCode -9997]", -9997)

    cases: list[tuple[dict[str, Any], Any, str]] = [
        ({"device": "Not here"}, FakeSounddevice(), "device_unavailable"),
        ({"channel": 3}, FakeSounddevice(), "device_unavailable"),
        ({}, FakeSounddevice(refuse_open=True), "device_busy"),
        ({"sample_rate": 96000}, Refusing(), "unsupported"),
        ({}, FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 5, lose_after_script=True), "device_lost"),
    ]
    for overrides, sd, code_word in cases:
        code, lines, log, _, _ = level_run(tmp_path, [], seconds="5", sd=sd, **overrides)
        assert code == 2 and log.count("\n") == 1 and f"--level failed: {code_word}:" in log, (overrides, log)
        assert not any(line.get("line") == "summary" for line in lines)
    clip_profile = write_profile(tmp_path, profile_dict(input={"clip": str(tmp_path / "a.wav")}), "clip.json")
    code, lines, log = run_main(["--level", "--seconds", "5", "--profile", str(clip_profile)], meter_loader=unexpected_loader)
    assert (code, lines) == (2, []) and "input.clip" in log and log.count("\n") == 1

    def no_sounddevice(profile: Any) -> Any:
        raise ModuleNotFoundError("No module named 'sounddevice'")

    code, lines, log = run_main(["--level", "--seconds", "5", "--profile", str(write_profile(tmp_path))], meter_loader=no_sounddevice)
    assert (code, lines) == (2, []) and "sounddevice" in log and log.count("\n") == 1


def test_level_a_stream_that_delivers_too_little_ends_at_the_deadline_with_what_it_has(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 10)  # 0.23 s of the 1 s asked for, and the stream stays up
    meter = worker.load_meter(loaded_profile(tmp_path), sounddevice=sd)
    meter.start(1.0)
    ticks = iter([0.0, 100.0])
    rows: list[dict[str, Any]] = []
    summary = meter.finish(rows.append, clock=lambda: next(ticks))
    assert rows == [] and summary["seconds"] == round(10 * BLOCK / RATE, 4) and summary["noise_floor_dbfs"] == -20.0
    assert sd.streams[0].calls == ["start", "stop", "close"]
    empty = worker.load_meter(loaded_profile(tmp_path), sounddevice=FakeSounddevice(script=[]))
    empty.start(1.0)
    ticks = iter([0.0, 100.0])
    with pytest.raises(worker.WorkerError) as nothing:
        empty.finish(rows.append, clock=lambda: next(ticks))
    assert nothing.value.code == "device_lost" and "no audio" in nothing.value.detail
    with pytest.raises(worker.WorkerError) as unstarted:
        worker.load_meter(loaded_profile(tmp_path), sounddevice=FakeSounddevice()).finish(rows.append)
    assert unstarted.value.code == "device_lost"


def test_level_close_problems_are_logged_not_fatal(tmp_path: Path) -> None:
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.1)] * 44, close_error=OSError("gone"))
    code, lines, log, _, _ = level_run(tmp_path, [], sd=sd)
    assert code == 0 and lines[-1]["line"] == "summary"
    assert log == "AD-1378: the input did not close cleanly: OSError: gone\n"


def test_level_lines_are_plain_ascii_json_and_nothing_else_reaches_stdout(tmp_path: Path) -> None:
    trace: list[str] = []
    stdout = TraceStream(trace)
    sd = FakeSounddevice(script=[stereo_block(0.1, 0.001)] * 44)
    profile = write_profile(tmp_path)
    worker.main(
        ["--level", "--seconds", "1", "--profile", str(profile)], stdin=io.BytesIO(b""), stdout=stdout, log=io.StringIO(),
        meter_loader=lambda p: worker.load_meter(p, sounddevice=sd),
    )
    raw = stdout.getvalue()
    assert raw.isascii() and raw.endswith(b"\n") and b" " not in raw
    assert [json.loads(line)["line"] for line in raw.splitlines()] == ["level", "level", "summary"]


def frame_pitches(result: dict[str, Any]) -> tuple[Any, Any]:
    f0 = np.asarray(result["f0_hz"], dtype=np.float64)
    return f0, np.arange(len(f0)) * result["analysis"]["hop_length"] / worker.SELFTEST_RATE


def test_pyin_selftest_tones_within_two_cents() -> None:
    pytest.importorskip("librosa")
    analysis = worker.load_analysis()
    for case in worker.selftest_cases()[:6]:
        note = case.truth["notes"][0]
        result = analysis.analyse(case.samples, worker.SELFTEST_RATE, *worker.SELFTEST_PITCH_HZ)
        f0, times = frame_pitches(result)
        held = (times >= 0.5) & (times <= 2.5)
        voiced = held & np.isfinite(f0)
        assert voiced.sum() >= 0.9 * held.sum(), f"{case.name}: the tone is voiced throughout"
        cents = 1200.0 * np.log2(f0[voiced] / note["hz"])
        assert np.all(np.abs(cents) < 50.0), f"{case.name}: no octave or semitone error in any frame"
        assert abs(float(np.median(cents))) <= 2.0, f"{case.name}: {float(np.median(cents)):+.2f} cents"
        assert result["analysis"]["refined_fraction"] > 0.9, "YIN refines a clean harmonic tone"


def test_onsets_selftest_within_25_ms() -> None:
    pytest.importorskip("librosa")
    from probos.audio.hearing.features import FrameTrack, segment

    analysis = worker.load_analysis()
    cases = {case.name: case for case in worker.selftest_cases()}

    def heard(name: str) -> list[Any]:
        result = analysis.analyse(cases[name].samples, worker.SELFTEST_RATE, *worker.SELFTEST_PITCH_HZ)
        track = FrameTrack(
            hop_s=result["analysis"]["hop_length"] / worker.SELFTEST_RATE,
            f0_hz=tuple(None if math.isnan(value) else value for value in result["f0_hz"]),
            voiced_p=tuple(result["voiced_p"]),
            rms_dbfs=tuple(result["rms_dbfs"]),
        )
        return [note for phrase in segment(track, result["onsets_s"], gate_dbfs=worker.DEFAULT_SOUND_DBFS) for note in phrase.notes]

    # G-H2, revision 2f: every re-attack within 25 ms of the truth, with the noise at -55 dBFS and at -70 dBFS
    for name in ("reattack-four-notes", "reattack-four-notes-noise70"):
        notes = heard(name)
        truth = cases[name].truth["notes"]
        assert len(notes) == len(truth) == 4, f"{name}: four notes heard: none missed and none extra"
        for note, expected in zip(notes, truth, strict=True):
            assert note.midi == expected["midi"]
            assert abs(note.start_s - expected["start_s"]) <= 0.025, (name, note.start_s, expected["start_s"])
    # and one note per tone and no extra note, at both noise levels: the onsets the noise makes inside a steady tone split nothing
    tones = [name for name, case in cases.items() if case.truth["kind"] == "tone"]
    assert len(tones) == 7 and "tone-a4-noise70" in tones
    for name in tones:
        notes = heard(name)
        assert [note.midi for note in notes] == [cases[name].truth["notes"][0]["midi"]], f"{name}: one note, named right"
    silence = cases["silence"]
    quiet = analysis.analyse(silence.samples, worker.SELFTEST_RATE, *worker.SELFTEST_PITCH_HZ)
    assert not any(value > -150.0 for value in quiet["rms_dbfs"]) and quiet["onsets_s"] == []
