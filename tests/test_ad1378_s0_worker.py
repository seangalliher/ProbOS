"""AD-1378 S0 (#1935) M2, M6a and M6b: the music-host worker loop, its pure helpers, its pedalboard engine and its test double.

The real ``scripts/musichost_worker.py`` runs as a ``python -I`` subprocess with the stand-in engine of
``tests/fixtures/fake_musichost_worker.py``. The tests speak to it through the real ``probos.audio.expressive.protocol`` codecs, so
every reply the worker writes has to pass ``decode_reply`` and every request is built by ``encode_request``. The pure
helpers (``expand_curves``, ``order_note_events``, the validators) are loaded from the worker by path and called
directly, and two AST tests hold the worker to the standard library at module level. M6a adds the pedalboard engine's
pure helpers (``plan_render``, ``resolve_instrument_path``, ``setup_sha256``) and the ``host.json`` keys it reads
(``parameters``, ``probe_hold``, ``output.sample_rate: null``). M6b adds the engine itself, ``PedalboardEngine`` and
``load_pedalboard_engine``, tested at the end of this file with a stub plug-in and a stub ``sounddevice``: no hardware, no
pedalboard, no audio device, and nothing is ever played. The engine's arithmetic runs on the real numpy, a ProbOS core
dependency (``pyproject.toml``), because a stand-in for it would be a second copy of numpy to test.
"""

from __future__ import annotations

import ast
import bisect
import copy
import gc
import hashlib
import importlib.util
import inspect
import io
import json
import math
import os
import queue
import random
import re
import subprocess
import sys
import threading
import time
import weakref
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, NamedTuple

import numpy as np
import pytest

import probos.audio.expressive.phrase as phrase_module
import probos.audio.expressive.protocol as protocol_module
from probos.audio.expressive.phrase import validate_phrase
from probos.audio.expressive.protocol import decode_reply, encode_play, encode_request, run_contract

REPO = Path(__file__).resolve().parents[1]
WORKER_PATH = REPO / "scripts" / "musichost_worker.py"
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
TIMEOUT_S = 20.0
PREMISE_S = 10.0  # how long a test waits for a premise that a correct worker meets at once (or within the 2 s join)


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


worker = _load("musichost_worker_under_test", WORKER_PATH)
fake = _load("fake_musichost_worker_under_test", FAKE_PATH)

CONTROLS: dict[str, dict[str, Any]] = {
    "a": {"cc": 11},
    "b": {"cc": 1, "lsb_cc": 33},
    "c": {"cc": 2},
    "p": {"param": "Bow Pressure"},
}


# --------------------------------------------------------------------------- #
# A worker subprocess
# --------------------------------------------------------------------------- #
class _Process:
    """A worker subprocess speaking the protocol over its pipes; replies are read by id."""

    def __init__(self, script: Path, args: list[str], directory: Path) -> None:
        self.stderr_path = directory / "stderr.log"
        self._stderr = self.stderr_path.open("wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-I", str(script), *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._stderr,
            cwd=directory,
        )
        self.arrival: list[str] = []
        self.lines: list[bytes] = []
        self._pending: dict[str, bytes] = {}
        self._queue: queue.Queue[bytes | None] = queue.Queue()
        self._eof = False
        self._pump = threading.Thread(target=self._read_stdout, daemon=True)
        self._pump.start()

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self._queue.put(line)
        self._queue.put(None)

    def write(self, data: bytes) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def send(self, op: str, **fields: Any) -> str:
        request_id, line = encode_request(op, **fields)
        self.write(line)
        return request_id

    def reply(self, request_id: str) -> dict[str, Any]:
        deadline = time.monotonic() + TIMEOUT_S
        while request_id not in self._pending:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssertionError(f"no reply to {request_id} within {TIMEOUT_S:g} s; stderr:\n{self.stderr()}")
            try:
                line = self._queue.get(timeout=remaining)
            except queue.Empty:
                continue
            if line is None:
                self._eof = True
                raise AssertionError(f"stdout closed before the reply to {request_id}; stderr:\n{self.stderr()}")
            self.lines.append(line)
            reply_id = json.loads(line)["id"]
            self.arrival.append(reply_id)
            self._pending[reply_id] = line
        return decode_reply(self._pending.pop(request_id), request_id)

    def close_stdin(self) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.close()

    def finish(self) -> int:
        """The exit code, once the worker has exited and every remaining stdout line is in ``lines``."""
        code = self.proc.wait(timeout=TIMEOUT_S)
        while not self._eof:
            line = self._queue.get(timeout=TIMEOUT_S)
            if line is None:
                self._eof = True
            else:
                self.lines.append(line)
        return code

    def stderr(self) -> str:
        return self.stderr_path.read_text(encoding="utf-8", errors="replace")

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait(timeout=TIMEOUT_S)
        self._pump.join(timeout=TIMEOUT_S)
        for stream in (self.proc.stdin, self.proc.stdout):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass
        self._stderr.close()


@pytest.fixture
def start(tmp_path: Path) -> Any:
    """``start(*options, script=..., **host_config_overrides)``: a worker (the double by default) on a fresh host.json."""
    started: list[_Process] = []

    def _start(*options: str, script: Path = FAKE_PATH, **config: Any) -> _Process:
        directory = tmp_path / f"run{len(started)}"
        directory.mkdir()
        host = fake.write_host_config(directory, **config)
        process = _Process(script, ["--host-config", str(host), *options], directory)
        started.append(process)
        return process

    yield _start
    for process in started:
        process.close()


def _reply_ids(process: _Process) -> list[str]:
    """The id of every line the worker wrote, once it has exited (``finish`` has gathered them all)."""
    return [json.loads(line)["id"] for line in process.lines]


def _run(args: list[str], data: bytes = b"", script: Path = FAKE_PATH) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", str(script), *args], input=data, capture_output=True, timeout=TIMEOUT_S, check=False,
    )


def _phrase(**changes: Any) -> dict[str, Any]:
    """Three notes (the first joined to the second) at 120 bpm with a 4-beat count-in: 2 s in, 2 s of music, 1 s tail."""
    phrase: dict[str, Any] = {
        "notes": [
            {"pitch": 62, "start_s": 0.0, "dur_s": 0.5, "vel": 80, "join": True},
            {"pitch": 64, "start_s": 0.5, "dur_s": 0.5, "vel": 80, "join": False},
            {"pitch": 66, "start_s": 1.0, "dur_s": 1.0, "vel": 90, "join": False},
        ],
        "curves": [_curve("expression", points=[[0.0, 0.2], [1.0, 0.8], [2.0, 0.8]])],
        "click": {"bpm": 120.0, "count_in": 4, "beats": 4, "beats_per_bar": 4},
        "tail_s": 1.0,
    }
    phrase.update(changes)
    return phrase


def _curve(name: str = "expression", interp: str = "linear", points: list[list[float]] | None = None) -> dict[str, Any]:
    return {"name": name, "interp": interp, "points": [[0.0, 0.5]] if points is None else points}


@dataclass(frozen=True)
class _Curve:
    """The shape ``encode_play`` reads from the performer's curves."""

    name: str
    interp: str
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class _Performance:
    curves: tuple[_Curve, ...]
    joins: tuple[bool, ...]


def _raw_request(op: object, request_id: str = "0" * 32, **fields: Any) -> bytes:
    return json.dumps({"v": 1, "id": request_id, "op": op, **fields}).encode("ascii") + b"\n"


# --------------------------------------------------------------------------- #
# The worker as a subprocess, with the double
# --------------------------------------------------------------------------- #
def test_hello_fields(start: Any) -> None:
    process = start(
        controls={
            "expression": {"cc": 11},
            "vibrato_depth": {"cc": 1, "lsb_cc": 33},
            "bow_pressure": {"param": "Bow Pressure"},
        },
    )
    hello = process.reply(process.send("hello"))
    assert hello["ok"] is True
    assert set(hello) - {"v", "id", "ok"} == {
        "engine", "engine_version", "instrument", "controls", "control_map", "control_rate_hz", "legato_overlap_s",
        "state_sha256", "pitch_range", "sample_rate", "output", "exclusive", "max_peak_dbfs",
    }
    assert hello["engine"] == "fake" and hello["instrument"] == "Fake violin"
    assert hello["controls"] == ["bow_pressure", "expression", "vibrato_depth"]
    assert hello["control_map"] == {
        "bow_pressure": "param:Bow Pressure", "expression": "cc11", "vibrato_depth": "cc1/33",
    }
    assert (hello["control_rate_hz"], hello["legato_overlap_s"], hello["max_peak_dbfs"]) == (100.0, 0.0, -6.0)
    assert hello["pitch_range"] == [55, 100] and hello["state_sha256"] is None
    assert (hello["sample_rate"], hello["output"], hello["exclusive"]) == (48000, "Fake output", True)


def test_play_then_reply_carries_played_seconds(start: Any, tmp_path: Path) -> None:
    record = tmp_path / "record.jsonl"
    process = start("--record", str(record))
    phrase = _phrase()
    first = process.reply(process.send("play", phrase=phrase))
    assert first["ok"] is True
    assert first["played_s"] == pytest.approx(5.0)  # the count-in, the notes and the tail
    assert (first["peak_dbfs"], first["peak_scaled"]) == (-12.0, False)
    assert first["control_events"] > 1 and 0 < first["started_ns"] <= first["ended_ns"]
    assert process.reply(process.send("health"))["state"] == "idle"
    second = process.reply(process.send("play", phrase=phrase))
    assert second["ok"] is True
    entries = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 2 and entries[0]["phrase"] == phrase and entries[0]["count_in_s"] == 2.0
    assert first["control_events"] == len(entries[0]["control_events"])


def test_record_holds_what_the_real_helpers_produced(start: Any, tmp_path: Path) -> None:
    record = tmp_path / "record.jsonl"
    process = start("--record", str(record))
    phrase = _phrase()
    assert process.reply(process.send("play", phrase=phrase))["ok"] is True
    entry = json.loads(record.read_text(encoding="utf-8"))
    expected_controls = worker.expand_curves(
        phrase["curves"], {"expression": {"cc": 11}}, rate_hz=100.0, count_in_s=2.0,
    )
    assert entry["control_events"] == [list(event) for event in expected_controls]
    assert entry["control_events"][0] == [0.0, "cc11", 25] and entry["control_events"][-1] == [3.0, "cc11", 102]
    assert entry["note_events"] == [
        [2.0, "903e50"], [2.5, "904050"], [2.5, "803e00"], [3.0, "804000"], [3.0, "90425a"], [4.0, "804200"],
    ]


def test_play_without_a_click_has_no_count_in(start: Any, tmp_path: Path) -> None:
    record = tmp_path / "record.jsonl"
    process = start("--record", str(record))
    reply = process.reply(process.send("play", phrase=_phrase(click=None)))
    assert reply["ok"] is True and reply["played_s"] == pytest.approx(3.0)
    entry = json.loads(record.read_text(encoding="utf-8"))
    assert entry["count_in_s"] == 0.0 and entry["note_events"][0] == [0.0, "903e50"]


def test_worker_accepts_what_encode_play_sends(start: Any) -> None:
    phrase = validate_phrase(
        {
            "tempo_bpm": 120,
            "key": "D major",
            "time_signature": "3/4",
            "count_in_beats": 2,
            "notes": [
                {"pitch": "D4", "beat": 0, "beats": 1, "velocity": 90},
                {"pitch": "E4", "beat": 1, "beats": 1.5},
                {"pitch": "F#4", "beat": 2.5, "beats": 1, "velocity": 70},
            ],
        },
        pitch_range=(55, 100),
        max_seconds=120.0,
    )
    performance = _Performance(
        curves=(
            _Curve("expression", "linear", ((0.0, 0.5), (1.0, 0.75), (phrase.total_s, 0.75))),
            _Curve("vibrato_rate", "step", ((0.0, 0.5),)),
        ),
        joins=(True, False, False),
    )
    process = start()
    reply = process.reply(process.send("play", phrase=encode_play(phrase, performance)))
    assert reply["ok"] is True and reply["played_s"] == pytest.approx(phrase.total_s)


def test_stop_mid_play_returns_cancelled(start: Any) -> None:
    process = start("--hang")
    play_id = process.send("play", phrase=_phrase())
    health_id = process.send("health")
    assert process.reply(health_id)["state"] == "playing"
    stop_id = process.send("stop", target=play_id)
    assert process.reply(stop_id)["ok"] is True
    cancelled = process.reply(play_id)
    assert (cancelled["ok"], cancelled["error"]) == (False, "cancelled")
    assert process.arrival == [health_id, stop_id, play_id]  # the acknowledgement comes before the cancelled reply
    assert process.reply(process.send("health"))["state"] == "idle"


def test_stop_of_another_play_leaves_the_playing_one(start: Any) -> None:
    process = start("--hang")
    play_id = process.send("play", phrase=_phrase())
    assert process.reply(process.send("stop", target="f" * 32))["ok"] is True
    assert process.reply(process.send("health"))["state"] == "playing"
    process.send("stop", target=play_id)
    assert process.reply(play_id)["error"] == "cancelled"


def test_second_play_while_playing_is_busy(start: Any) -> None:
    process = start("--hang")
    first = process.send("play", phrase=_phrase())
    second = process.send("play", phrase=_phrase())
    busy = process.reply(second)
    assert (busy["ok"], busy["error"]) == (False, "busy")
    assert process.reply(process.send("probe", controls=None))["error"] == "busy"
    process.send("stop", target=first)
    assert process.reply(first)["error"] == "cancelled"
    assert process.reply(process.send("health"))["state"] == "idle"


def test_probe_while_playing_is_busy_even_when_the_engine_cannot_probe(start: Any) -> None:
    process = start("--hang", "--no-probe")
    play_id = process.send("play", phrase=_phrase())
    assert process.reply(process.send("health"))["state"] == "playing"
    assert process.reply(process.send("probe", controls=None))["error"] == "busy"
    process.send("stop", target=play_id)
    assert process.reply(play_id)["error"] == "cancelled"
    assert process.reply(process.send("probe", controls=None))["error"] == "unsupported"


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"not json\n", id="not-json"),
        pytest.param(b"[1, 2]\n", id="not-an-object"),
        pytest.param(b"\n", id="blank"),
        pytest.param(b"\xff\xfe\n", id="not-ascii"),
        pytest.param(b'{"id": "' + b"0" * 32 + b'", "op": "hello"}\n', id="no-version"),
        pytest.param(b'{"v": 1, "op": "hello"}\n', id="no-id"),
        pytest.param(b'{"v": 1, "id": "abc", "op": "hello"}\n', id="short-id"),
        pytest.param(b'{"v": 1, "id": "' + b"A" * 32 + b'", "op": "hello"}\n', id="uppercase-id"),
        pytest.param(b'{"v": 1, "id": "' + b"0" * 32 + b'", "op": "hello", "op": "health"}\n', id="repeated-key"),
        pytest.param(b'{"v": 1, "id": "' + b"0" * 32 + b'", "op": "hello", "x": NaN}\n', id="nan"),
    ],
)
def test_unreadable_line_exits_3(tmp_path: Path, data: bytes) -> None:
    host = fake.write_host_config(tmp_path)
    result = _run(["--host-config", str(host)], data)
    assert result.returncode == 3
    assert result.stdout == b""
    assert b"unreadable request line" in result.stderr and b"Traceback" not in result.stderr


@pytest.mark.parametrize("version", ["2", "0", '"1"', "true", "1.5", "null"])
def test_wrong_version_exits_4(tmp_path: Path, version: str) -> None:
    host = fake.write_host_config(tmp_path)
    ok_id, hello = encode_request("hello")
    bad = ('{"v": %s, "id": "%s", "op": "hello"}\n' % (version, "1" * 32)).encode("ascii")
    result = _run(["--host-config", str(host)], hello + bad)
    assert result.returncode == 4
    assert decode_reply(result.stdout, ok_id)["ok"] is True  # the first request was served; nothing answers the second
    assert b"request version is not 1" in result.stderr


def test_unknown_engine_exits_2_and_says_which(tmp_path: Path) -> None:
    host = fake.write_host_config(tmp_path, engine="theremin")  # M6b registers "pedalboard", so the unknown one is another name
    result = _run(["--host-config", str(host)], encode_request("hello")[1], script=WORKER_PATH)
    assert result.returncode == 2
    assert result.stdout == b""
    assert b"engine theremin is not available in this build" in result.stderr


@pytest.mark.parametrize(
    ("overrides", "key"),
    [
        pytest.param({"v": 2}, "v", id="version"),
        pytest.param({"control_rate_hz": 5000}, "control_rate_hz", id="control-rate"),
        pytest.param({"legato_overlap_s": 0.5}, "legato_overlap_s", id="legato-overlap"),
        pytest.param({"controls": {"expression": {"cc": 1, "lsb_cc": 40}}}, "controls.expression.lsb_cc", id="pair"),
        pytest.param({"control_rate": 100}, "control_rate", id="unknown-key"),
    ],
)
def test_bad_host_config_exits_2_naming_the_key(tmp_path: Path, overrides: dict[str, Any], key: str) -> None:
    host = fake.write_host_config(tmp_path, **overrides)
    for script in (WORKER_PATH, FAKE_PATH):
        result = _run(["--host-config", str(host)], encode_request("hello")[1], script=script)
        assert result.returncode == 2
        assert result.stdout == b""
        assert f"host.json: {key}:".encode() in result.stderr


def test_unreadable_host_config_exits_2_naming_the_file(tmp_path: Path) -> None:
    missing = tmp_path / "absent.json"
    result = _run(["--host-config", str(missing)], script=WORKER_PATH)
    assert result.returncode == 2 and str(missing).encode() in result.stderr
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    result = _run(["--host-config", str(broken)], script=WORKER_PATH)
    assert result.returncode == 2 and b"is not valid JSON" in result.stderr


def test_shutdown_and_eof_exit_0(start: Any) -> None:
    process = start()
    assert process.reply(process.send("hello"))["ok"] is True
    shutdown = process.reply(process.send("shutdown"))
    assert shutdown["ok"] is True
    assert process.finish() == 0

    process = start()
    process.close_stdin()
    assert process.finish() == 0 and process.lines == []

    process = start("--hang")
    process.send("play", phrase=_phrase())
    health_id = process.send("health")
    assert process.reply(health_id)["state"] == "playing"
    process.close_stdin()
    assert process.finish() == 0
    assert _reply_ids(process) == [health_id]  # nobody is left to read the cancelled reply, so none is sent


def test_shutdown_mid_play_acknowledges_last(start: Any) -> None:
    process = start("--hang")
    process.send("play", phrase=_phrase())
    health_id = process.send("health")
    assert process.reply(health_id)["state"] == "playing"
    shutdown_id = process.send("shutdown")
    assert process.reply(shutdown_id)["ok"] is True
    assert process.finish() == 0
    assert _reply_ids(process) == [health_id, shutdown_id]  # the acknowledgement is the last line; the stopped play sends none


def test_stdout_carries_only_protocol_lines(start: Any) -> None:
    process = start()
    ids = [process.send("hello"), process.send("play", phrase=_phrase()), process.send("health")]
    for request_id in ids:
        process.reply(request_id)
    process.reply(process.send("shutdown"))
    assert process.finish() == 0
    assert len(process.lines) == 4
    for line in process.lines:
        body = json.loads(line)
        assert type(body) is dict and body["v"] == 1 and line.endswith(b"\n") and line.isascii()
    assert b"fake engine" not in b"".join(process.lines)
    assert "fake engine: 6 note events" in process.stderr()  # the engine's print went to stderr


def test_probe_reply_shape_and_unsupported_without_probe(start: Any) -> None:
    process = start(controls={"expression": {"cc": 11}, "bow_pressure": {"param": "Bow Pressure"}})
    everything = process.reply(process.send("probe", controls=None))
    assert everything["ok"] is True
    assert everything["effects"] == {
        "bow_pressure": {"rms_db_delta": 6.0, "centroid_hz_delta": 150.0, "param_moved": "Bow Pressure"},
        "expression": {"rms_db_delta": 6.0, "centroid_hz_delta": 150.0, "param_moved": None},
    }
    assert list(process.reply(process.send("probe", controls=["expression"]))["effects"]) == ["expression"]
    unknown = process.reply(process.send("probe", controls=["no_such_control"]))
    assert (unknown["ok"], unknown["error"]) == (False, "unknown_control")

    process = start("--no-probe")
    unsupported = process.reply(process.send("probe", controls=None))
    assert (unsupported["ok"], unsupported["error"]) == (False, "unsupported")
    assert process.reply(process.send("health"))["state"] == "idle"


def test_unknown_curve_name_is_unknown_control(start: Any) -> None:
    process = start()
    phrase = _phrase(curves=[_curve("no_such_control")])
    reply = process.reply(process.send("play", phrase=phrase))
    assert (reply["ok"], reply["error"]) == (False, "unknown_control")
    assert "no_such_control" in reply["detail"]
    assert process.reply(process.send("health"))["state"] == "idle"


# --------------------------------------------------------------------------- #
# The double's options and the loop's refusals
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("option", "reported", "scaled"),
    [("-90", -90.0, False), ("-3", -3.0, True), ("none", None, False), ("=-inf", worker.PEAK_FLOOR_DBFS, False)],
)
def test_peak_is_reported_finite_or_null(start: Any, option: str, reported: float | None, scaled: bool) -> None:
    options = ["--peak-dbfs" + option] if option.startswith("=") else ["--peak-dbfs", option]
    process = start(*options)
    reply = process.reply(process.send("play", phrase=_phrase()))
    assert reply["ok"] is True
    assert (reply["peak_dbfs"], reply["peak_scaled"]) == (reported, scaled)


def test_no_instrument_answers_no_instrument(start: Any) -> None:
    process = start("--no-instrument")
    for request_id in (process.send("hello"), process.send("play", phrase=_phrase())):
        reply = process.reply(request_id)
        assert (reply["ok"], reply["error"]) == (False, "no_instrument")
    assert process.reply(process.send("health"))["state"] == "idle"


def test_controls_option_selects_what_hello_reports(start: Any) -> None:
    process = start("--controls", "expression,extra")
    hello = process.reply(process.send("hello"))
    assert hello["control_map"] == {"expression": "cc11", "extra": "cc21"}


def test_pitch_outside_the_range_is_out_of_range(start: Any) -> None:
    process = start()
    low = _phrase()
    low["notes"][0]["pitch"] = 40
    reply = process.reply(process.send("play", phrase=low))
    assert (reply["ok"], reply["error"]) == (False, "out_of_range")


def test_crash_at_note_ends_the_worker_mid_play(start: Any) -> None:
    process = start("--crash-at-note", "1")
    play_id = process.send("play", phrase=_phrase())
    assert process.finish() == 9
    assert play_id not in process.arrival and process.lines == []


def test_engine_failure_is_render_failed_not_a_traceback_on_stdout(start: Any, tmp_path: Path) -> None:
    process = start("--record", str(tmp_path))  # a directory cannot be opened as the record file
    reply = process.reply(process.send("play", phrase=_phrase()))
    assert (reply["ok"], reply["error"]) == (False, "render_failed")
    assert len(reply["detail"]) <= 300 and "Traceback" not in reply["detail"]
    assert "Traceback" in process.stderr()
    assert process.reply(process.send("health"))["state"] == "idle"


def test_bad_play_is_bad_request_and_the_worker_serves_on(start: Any) -> None:
    process = start()
    bad = _phrase()
    bad["notes"][0]["pitch"] = True
    reply = process.reply(process.send("play", phrase=bad))
    assert (reply["ok"], reply["error"]) == (False, "bad_request")
    assert "notes[0].pitch" in reply["detail"]
    assert process.reply(process.send("play", phrase=_phrase()))["ok"] is True


def test_a_peak_json_cannot_carry_is_render_failed_not_a_bad_line(start: Any) -> None:
    process = start("--peak-dbfs=nan")
    reply = process.reply(process.send("play", phrase=_phrase()))
    assert (reply["ok"], reply["error"]) == (False, "render_failed") and "could not be encoded" in reply["detail"]
    assert process.reply(process.send("health"))["state"] == "idle"


def test_an_engine_that_does_not_load_exits_2_and_says_why(tmp_path: Path) -> None:
    driver = tmp_path / "driver.py"
    driver.write_text(
        "import importlib.util, sys\n"
        "spec = importlib.util.spec_from_file_location('w', sys.argv[1])\n"
        "w = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(w)\n"
        "def load(config):\n"
        "    raise RuntimeError('the plug-in would not load')\n"
        "sys.exit(w.main(sys.argv[2:], engine_factory=load))\n",
        encoding="utf-8",
    )
    result = _run([str(WORKER_PATH), "--host-config", str(fake.write_host_config(tmp_path))], script=driver)
    assert result.returncode == 2 and result.stdout == b""
    assert b"engine fake did not load: RuntimeError: the plug-in would not load" in result.stderr


# --------------------------------------------------------------------------- #
# The loop in this process, for what needs no thread
# --------------------------------------------------------------------------- #
class _StubEngine:
    def __init__(self, description: Any = None, fail: Exception | None = None) -> None:
        self.description = description if description is not None else {}
        self.fail = fail
        self.closed = 0

    def describe(self) -> Any:
        if self.fail is not None:
            raise self.fail
        return self.description

    def close(self) -> None:
        self.closed += 1


def _serve_lines(engine: Any, *lines: bytes) -> tuple[int, list[dict[str, Any]], str]:
    out, log = io.BytesIO(), io.StringIO()
    code = worker.serve(engine, io.BytesIO(b"".join(lines)), out, log)
    replies = [json.loads(line) for line in out.getvalue().splitlines()]
    return code, replies, log.getvalue()


def test_hello_cuts_the_instrument_name_to_the_wire_limit() -> None:
    request_id, line = encode_request("hello")
    code, replies, _ = _serve_lines(_StubEngine({"instrument": "x" * 500}), line)
    assert code == 0 and len(replies[0]["instrument"]) == 120
    assert decode_reply(json.dumps(replies[0]), request_id)["ok"] is True


def test_an_engine_error_outside_the_closed_set_is_render_failed() -> None:
    request_id, line = encode_request("hello")
    engine = _StubEngine(fail=worker.EngineError("weird_code", "y" * 500))
    code, replies, _ = _serve_lines(engine, line)
    reply = decode_reply(json.dumps(replies[0]), request_id)
    assert (reply["ok"], reply["error"]) == (False, "render_failed")
    assert reply["detail"].startswith("weird_code: ") and len(reply["detail"]) == 300


def test_an_engine_exception_is_render_failed_and_the_loop_serves_on() -> None:
    first_id, first = encode_request("hello")
    second_id, second = encode_request("health")
    code, replies, log = _serve_lines(_StubEngine(fail=RuntimeError("boom")), first, second)
    assert code == 0 and "Traceback" in log and "RuntimeError: boom" in log
    assert (replies[0]["error"], replies[0]["detail"]) == ("render_failed", "RuntimeError: boom")
    assert decode_reply(json.dumps(replies[1]), second_id)["state"] == "idle"


def test_a_description_that_is_not_an_object_is_render_failed() -> None:
    _, replies, _ = _serve_lines(_StubEngine("nope"), encode_request("hello")[1])
    assert replies[0]["error"] == "render_failed"


def test_serve_closes_the_engine_once_when_input_ends() -> None:
    engine = _StubEngine()
    assert _serve_lines(engine)[0] == 0
    assert engine.closed == 1
    shut = _StubEngine()
    assert _serve_lines(shut, encode_request("shutdown")[1])[0] == 0 and shut.closed == 1


def test_a_line_over_the_limit_is_unreadable() -> None:
    code, replies, log = _serve_lines(_StubEngine(), b"x" * (worker.MAX_LINE_BYTES + 2))
    assert code == 3 and replies == [] and "longer than" in log


def test_unknown_ops_including_the_reserved_ones_are_unknown_op() -> None:
    lines = [_raw_request(op, request_id=f"{index:032x}") for index, op in enumerate(("render", "analyse", "nope"))]
    _, replies, _ = _serve_lines(_StubEngine(), *lines)
    assert [reply["error"] for reply in replies] == ["unknown_op"] * 3
    assert all(reply["ok"] is False and len(reply["detail"]) <= 300 for reply in replies)


def test_bad_requests_are_bad_request_and_serving_goes_on() -> None:
    lines = [
        _raw_request("hello", extra=1),
        _raw_request(7),
        _raw_request("play"),
        _raw_request("probe"),
        _raw_request("probe", controls="expression"),
        _raw_request("probe", controls=[1]),
        _raw_request("stop"),
        _raw_request("stop", target="not-an-id"),
        _raw_request("health"),
    ]
    _, replies, _ = _serve_lines(_StubEngine(), *lines)
    assert [reply.get("error") for reply in replies] == ["bad_request"] * 8 + [None]
    assert replies[-1]["ok"] is True and replies[-1]["state"] == "idle"
    assert "'extra'" in replies[0]["detail"] and "needs phrase" in replies[2]["detail"]


def test_probe_without_an_engine_probe_is_unsupported() -> None:
    _, replies, _ = _serve_lines(_StubEngine(), encode_request("probe", controls=None)[1])
    assert replies[0]["error"] == "unsupported"


def test_a_close_that_fails_is_logged_and_the_exit_code_stands() -> None:
    class Failing(_StubEngine):
        def close(self) -> None:
            raise RuntimeError("device gone")

    code, _, log = _serve_lines(Failing(), encode_request("shutdown")[1])
    assert code == 0 and "RuntimeError: device gone" in log


class _Feed:
    """A stand-in for stdin that hands the reader one line at a time, as the client would."""

    def __init__(self) -> None:
        self._lines: queue.Queue[bytes] = queue.Queue()
        self.waiting = threading.Event()  # set while the reader is inside readline, waiting for a line

    def put(self, line: bytes) -> None:
        self._lines.put(line)

    def readline(self, limit: int = -1) -> bytes:
        self.waiting.set()
        try:
            return self._lines.get(timeout=TIMEOUT_S)
        finally:
            self.waiting.clear()


class _Sink:
    """A stand-in for the protocol pipe: it keeps each reply line, and a test waits for one by its request id."""

    def __init__(self) -> None:
        self.lines: list[bytes] = []
        self._changed = threading.Condition()

    def write(self, data: bytes) -> int:
        with self._changed:
            self.lines.append(data)
            self._changed.notify_all()
        return len(data)

    def flush(self) -> None:
        pass

    def reply(self, request_id: str) -> dict[str, Any]:
        with self._changed:
            arrived = self._changed.wait_for(lambda: any(request_id.encode() in line for line in self.lines), TIMEOUT_S)
            assert arrived, f"no reply to {request_id}"
            line = next(line for line in self.lines if request_id.encode() in line)
        return decode_reply(line, request_id)


def test_stop_cannot_cancel_a_probe_and_health_says_playing_while_it_runs() -> None:
    release = threading.Event()

    class Probing(_StubEngine):
        def probe(self, controls: list[str] | None) -> dict[str, Any]:
            assert release.wait(TIMEOUT_S)
            return {"effects": {}}

    feed, sink = _Feed(), _Sink()
    server = threading.Thread(target=worker.serve, args=(Probing(), feed, sink, io.StringIO()))
    server.start()
    try:
        probe_id, line = encode_request("probe", controls=None)
        feed.put(line)
        health_id, line = encode_request("health")
        feed.put(line)
        assert sink.reply(health_id)["state"] == "playing"
        stop_id, line = encode_request("stop", target=probe_id)
        feed.put(line)
        assert sink.reply(stop_id)["ok"] is True  # acknowledged, but only a play can be stopped
        release.set()
        probed = sink.reply(probe_id)
        assert probed["ok"] is True and probed["effects"] == {}
    finally:
        release.set()
        feed.put(b"")
        server.join(TIMEOUT_S)
    assert not server.is_alive()


def test_a_stopped_play_answers_cancelled_even_if_the_engine_returns_normally() -> None:
    started = threading.Event()

    class Playing(_StubEngine):
        def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
            started.set()
            assert cancel.wait(TIMEOUT_S)
            return {"played_s": 0.0, "peak_dbfs": None, "peak_scaled": False, "control_events": 0, "started_ns": 1, "ended_ns": 2}

    feed, sink = _Feed(), _Sink()
    server = threading.Thread(target=worker.serve, args=(Playing(), feed, sink, io.StringIO()))
    server.start()
    try:
        play_id, line = encode_request("play", phrase=_phrase())
        feed.put(line)
        assert started.wait(TIMEOUT_S)
        stop_id, line = encode_request("stop", target=play_id)
        feed.put(line)
        assert sink.reply(stop_id)["ok"] is True
        cancelled = sink.reply(play_id)
        assert (cancelled["ok"], cancelled["error"]) == (False, "cancelled")
    finally:
        feed.put(b"")
        server.join(TIMEOUT_S)
    assert not server.is_alive()


def _play_result() -> dict[str, Any]:
    return {"played_s": 0.0, "peak_dbfs": None, "peak_scaled": False, "control_events": 0, "started_ns": 1, "ended_ns": 2}


class _BlockedSink(_Sink):
    """A protocol pipe nobody reads: a write waits for the test to open the gate."""

    def __init__(self) -> None:
        super().__init__()
        self.entered, self.gate = threading.Event(), threading.Event()

    def write(self, data: bytes) -> int:
        self.entered.set()
        self.gate.wait(TIMEOUT_S)
        return super().write(data)


class _Session:
    """One serving session in this process (``run`` then ``finish``, on a thread), fed through ``feed``."""

    def __init__(self, engine: Any, sink: Any, *, state: threading.Condition | None = None) -> None:
        self.feed, self.log = _Feed(), io.StringIO()
        self.server = worker._Server(engine, sink, self.log)
        if state is not None:
            self.server._state = state
        self.code: int | None = None
        self.thread = threading.Thread(target=self._serve)

    def _serve(self) -> None:
        try:
            self.code = self.server.run(self.feed)
        finally:
            self.server.finish()

    def __enter__(self) -> _Session:
        self.thread.start()
        return self

    def __exit__(self, kind: object, *rest: object) -> None:
        self.feed.put(b"")
        self.thread.join(TIMEOUT_S)
        assert kind is not None or not self.thread.is_alive()


def _wait_for(condition: Callable[[], bool]) -> bool:
    deadline = time.monotonic() + PREMISE_S
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.005)
    return condition()


class _ScheduledState(threading.Condition):
    """``_Server._state`` with a schedule for the job thread's completion section. ``watch`` names the ``_Server``
    method that serves the request under test, and ``schedule`` places the job's section against that request's:
    ``before`` lets the job finish first; ``inside`` holds the job at the door until the reader is inside the request's
    section, so it queues for the lock; ``after`` holds it until the reader has just left that section. After that
    section the reader waits until the job's section has run, so a decision left half outside its critical section is
    caught in the gap. ``trace`` lists the two sections as they happened."""

    def __init__(self, watch: str, schedule: str) -> None:
        super().__init__()
        self.watch, self.schedule = watch, schedule
        self.armed = False  # the test sets it just before it feeds the request under test
        self.trace: list[tuple[str, str]] = []
        self.door, self.go, self.job_done = threading.Event(), threading.Event(), threading.Event()

    def _which(self, site: str) -> str | None:
        if site == "_run_job" and threading.current_thread().name == "musichost-job":
            return "job"
        return "request" if self.armed and site == self.watch else None

    def __enter__(self) -> bool:
        which = self._which(sys._getframe(1).f_code.co_name)
        if which == "job":
            self.door.set()
            if self.schedule != "before":
                self.go.wait(PREMISE_S)
        entered = super().__enter__()
        if which is not None:
            self.trace.append((which, "enter"))
            if which == "request" and self.schedule == "inside":
                self.go.set()
        return entered

    def __exit__(self, *exc: object) -> None:
        which = self._which(sys._getframe(1).f_code.co_name)
        if which is not None:
            self.trace.append((which, "exit"))
        super().__exit__(*exc)
        if which == "job":
            self.job_done.set()
        elif which == "request" and self.schedule != "before":
            self.armed = False
            self.go.set()
            self.job_done.wait(PREMISE_S)


ORDERS = {  # the replies a client reads, as (request, answer), for a job that completes before, inside or after a request
    ("_stop", "before"): [("play", "ok"), ("stop", "ok")],
    ("_stop", "inside"): [("stop", "ok"), ("play", "cancelled")],
    ("_stop", "after"): [("stop", "ok"), ("play", "cancelled")],
    ("_shutdown", "before"): [("play", "ok"), ("shutdown", "ok")],
    ("_shutdown", "inside"): [("shutdown", "ok")],
    ("_shutdown", "after"): [("shutdown", "ok")],
    ("_serve_op", "before"): [("play", "ok"), ("health", "idle")],
    ("_serve_op", "inside"): [("health", "playing"), ("play", "ok")],
    ("_serve_op", "after"): [("health", "playing"), ("play", "ok")],
    # a request decided busy is answered before the play it found in flight; one that found the engine free starts its own job
    ("play", "before"): [("play", "ok"), ("play2", "ok")],
    ("play", "inside"): [("play2", "busy"), ("play", "ok")],
    ("play", "after"): [("play2", "busy"), ("play", "ok")],
    ("probe", "before"): [("play", "ok"), ("probe", "ok")],
    ("probe", "inside"): [("probe", "busy"), ("play", "ok")],
    ("probe", "after"): [("probe", "busy"), ("play", "ok")],
    ("probe_unsupported", "before"): [("play", "ok"), ("probe", "unsupported")],  # busy beats unsupported when both hold
    ("probe_unsupported", "inside"): [("probe", "busy"), ("play", "ok")],
    ("probe_unsupported", "after"): [("probe", "busy"), ("play", "ok")],
}
SITES = {  # case: (the _Server method whose section is watched, the op sent, the name its reply is listed under)
    "_stop": ("_stop", "stop", "stop"),
    "_shutdown": ("_shutdown", "shutdown", "shutdown"),
    "_serve_op": ("_serve_op", "health", "health"),
    "play": ("_start_job", "play", "play2"),
    "probe": ("_start_job", "probe", "probe"),
    "probe_unsupported": ("_start_job", "probe", "probe"),
}


@pytest.mark.parametrize("schedule", ["before", "inside", "after"])
@pytest.mark.parametrize("site", list(SITES))
def test_replies_follow_the_decisions_wherever_a_job_completes_in_a_request(site: str, schedule: str) -> None:
    started, release = threading.Event(), threading.Event()

    class Playing(_StubEngine):
        def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
            started.set()
            release.wait(TIMEOUT_S)
            return _play_result()  # returns normally even when stopped: only the reply order tells

    class Probing(Playing):
        def probe(self, controls: list[str] | None) -> dict[str, Any]:
            return {"effects": {}}

    watch, op, name = SITES[site]
    play_id, play_line = encode_request("play", phrase=_phrase())
    if op == "stop":
        request_id, request_line = encode_request(op, target=play_id)
    elif op == "play":
        request_id, request_line = encode_request(op, phrase=_phrase())
    elif op == "probe":
        request_id, request_line = encode_request(op, controls=None)
    else:
        request_id, request_line = encode_request(op)
    state, sink = _ScheduledState(watch, schedule), _Sink()
    try:
        with _Session(Probing() if site != "probe_unsupported" else Playing(), sink, state=state) as session:
            session.feed.put(play_line)
            assert started.wait(TIMEOUT_S)
            assert _wait_for(session.feed.waiting.is_set), "the first play's section has not ended"  # else its exit is taken for the request's
            release.set()
            assert (state.job_done if schedule == "before" else state.door).wait(PREMISE_S), "the job did not complete"
            state.armed = True
            session.feed.put(request_line)
            expected = len(ORDERS[site, schedule])  # a job the request starts must answer before the end of input cancels it
            assert _wait_for(lambda: len(sink.lines) >= expected), "the replies did not all arrive"
    finally:
        release.set()
        state.go.set()
    names = {play_id: "play", request_id: name}
    replies = [json.loads(line) for line in sink.lines]
    assert [(names[r["id"]], r.get("error") or r.get("state") or "ok") for r in replies] == ORDERS[site, schedule], state.trace
    assert session.code == 0
    if schedule == "before":
        placed = state.trace.index(("job", "exit")) < state.trace.index(("request", "enter"))
    else:
        placed = state.trace.index(("request", "exit")) < state.trace.index(("job", "enter"))
    assert placed, f"the job's section was not placed {schedule} the request's: {state.trace}"


def test_with_the_pipe_unread_a_finished_job_leaves_no_thread_and_finish_leaves_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "STOP_JOIN_S", 0.2)

    def job_threads() -> int:
        return sum(1 for thread in threading.enumerate() if thread.name == "musichost-job")

    started = threading.Event()

    class Playing(_StubEngine):
        def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
            started.set()
            if phrase["tail_s"] > 0:  # a phrase with a tail waits to be stopped
                cancel.wait(TIMEOUT_S)
            return _play_result()

    sink = _BlockedSink()
    try:
        with _Session(Playing(), sink) as session:
            for cycle in range(6):
                stopped = cycle % 2 == 1
                play_id, line = encode_request("play", phrase=_phrase(tail_s=1.0 if stopped else 0.0))
                started.clear()
                session.feed.put(line)
                assert started.wait(TIMEOUT_S)
                if stopped:
                    session.feed.put(encode_request("stop", target=play_id)[1])
                assert _wait_for(lambda: session.server._job is None and job_threads() == 0), (
                    f"cycle {cycle}: a job thread outlived its reply ({job_threads()} alive)"
                )
        assert session.code == 0 and sink.entered.is_set()  # the pipe was never read, and every cycle was served
        assert job_threads() == 0
        assert not session.thread.is_alive()
    finally:
        sink.gate.set()
    assert session.server._writer is not None
    session.server._writer.join(PREMISE_S)
    assert not session.server._writer.is_alive()
    assert len(sink.lines) == 9  # six replies to the plays and three acknowledgements, none lost or doubled

    release = threading.Event()

    class Deaf(_StubEngine):
        def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
            release.wait(TIMEOUT_S)  # an engine that ignores cancel
            return _play_result()

    try:
        with _Session(Deaf(), _Sink()) as session:
            session.feed.put(encode_request("play", phrase=_phrase())[1])
            assert _wait_for(lambda: job_threads() == 1)
        assert "did not stop within" in session.log.getvalue() and job_threads() == 1  # still alive, and logged
    finally:
        release.set()
    assert _wait_for(lambda: job_threads() == 0)


def test_a_client_that_leaves_the_bound_of_replies_unread_ends_the_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "STOP_JOIN_S", 0.2)
    engine, sink = _StubEngine(), _BlockedSink()
    flood = worker.MAX_PENDING_REPLIES + 40
    try:
        with _Session(engine, sink) as session:
            for _ in range(flood):
                session.feed.put(encode_request("health")[1])
            session.thread.join(TIMEOUT_S)
            assert not session.thread.is_alive(), "the session did not end by itself"
            unread = session.feed._lines.qsize()
        assert session.code == 0 and engine.closed == 1  # the engine was closed while the writer was still stuck
        assert "AD-1378: the client is not reading replies; exiting" in session.log.getvalue()
        assert worker.MAX_PENDING_REPLIES < flood - unread <= worker.MAX_PENDING_REPLIES + 2  # stopped at the bound, not at the end
        assert sink.entered.is_set() and not sink.lines  # nothing was ever read
    finally:
        sink.gate.set()
    assert session.server._writer is not None
    session.server._writer.join(PREMISE_S)
    assert not session.server._writer.is_alive()


def test_a_closed_pipe_ends_the_session_with_exit_0_and_the_engine_closed() -> None:
    class Closed:
        def write(self, data: bytes) -> int:
            raise BrokenPipeError(32, "Broken pipe")

        def flush(self) -> None:
            pass

    engine, feed, log, code = _StubEngine(), _Feed(), io.StringIO(), []
    server = threading.Thread(target=lambda: code.append(worker.serve(engine, feed, Closed(), log)))
    server.start()
    try:
        feed.put(encode_request("health")[1])
        assert _wait_for(lambda: "cannot write a reply" in log.getvalue()), "the write never failed"
        feed.put(encode_request("health")[1])  # the reader notices the closed pipe when the next request arrives
        server.join(TIMEOUT_S)
        assert not server.is_alive()
    finally:
        feed.put(b"")
        server.join(TIMEOUT_S)
    assert code == [0] and engine.closed == 1
    assert log.getvalue().count("cannot write a reply") == 1  # logged once


def test_the_writer_completes_a_partial_write_and_takes_a_whole_line_once() -> None:
    class Trickle:  # a raw stream that takes a few bytes per call
        def __init__(self) -> None:
            self.data = b""

        def write(self, data: bytes) -> int:
            taken = bytes(data[:7])
            self.data += taken
            return len(taken)

    class Whole:  # a stream that counts what it took and has no flush
        def __init__(self) -> None:
            self.data = b""

        def write(self, data: bytes) -> int:
            self.data += bytes(data)
            return len(data)

    class Stuck:  # a stream that takes nothing has failed: the writer must not spin on it
        def write(self, data: bytes) -> int:
            return 0

    request_id, line = encode_request("health")
    for stream in (Trickle(), Whole()):
        assert worker.serve(_StubEngine(), io.BytesIO(line), stream, io.StringIO()) == 0
        assert decode_reply(stream.data, request_id)["state"] == "idle"  # the whole line, once
    log = io.StringIO()
    assert worker.serve(_StubEngine(), io.BytesIO(line), Stuck(), log) == 0
    assert "cannot write a reply (OSError)" in log.getvalue()


@pytest.mark.parametrize(
    ("result", "error"),
    [
        (lambda data: None, "BlockingIOError"),  # a raw non-blocking pipe that cannot take a byte: nothing was sent
        (lambda data: len(data) + 1, "OSError"),  # more than it was given
        (lambda data: True, "OSError"),  # not a count
        (lambda data: float(len(data)), "OSError"),
    ],
    ids=["none", "too-many", "bool", "float"],
)
def test_a_write_result_that_is_not_a_count_of_the_bytes_taken_is_a_failed_write(result: Callable[[bytes], Any], error: str) -> None:
    class Odd:
        def write(self, data: bytes) -> Any:
            return result(bytes(data))

    with _Session(_StubEngine(), Odd()) as session:
        session.feed.put(encode_request("health")[1])
        assert _wait_for(lambda: "cannot write a reply" in session.log.getvalue()), "the write was taken for a success"
        with session.server._state:
            assert session.server._broken and not session.server._outbox
    assert session.log.getvalue().count("cannot write a reply") == 1
    assert f"cannot write a reply ({error})" in session.log.getvalue()
    assert session.code == 0


class _Counting(_StubEngine):
    """An engine that counts the requests it was asked about (a ``hello`` reaches ``describe``)."""

    def __init__(self) -> None:
        super().__init__()
        self.described = 0

    def describe(self) -> Any:
        self.described += 1
        return super().describe()


def test_a_client_that_cannot_be_written_to_but_stays_quiet_holds_the_engine_until_its_next_line() -> None:
    class Closed:
        def write(self, data: bytes) -> int:
            raise BrokenPipeError(32, "Broken pipe")

    engine = _Counting()
    with _Session(engine, Closed()) as session:
        session.feed.put(encode_request("health")[1])
        assert _wait_for(lambda: "the session ends at the next request or end of input" in session.log.getvalue())
        assert _wait_for(session.feed.waiting.is_set), "the reader is not waiting for a line"  # a positive state, not a sleep
        assert session.thread.is_alive() and engine.closed == 0 and session.code is None
        assert session.log.getvalue().count("cannot write a reply (BrokenPipeError)") == 1
        session.feed.put(encode_request("hello")[1])
        session.thread.join(TIMEOUT_S)
        assert not session.thread.is_alive(), "the next line did not end the session"
    assert session.code == 0 and engine.closed == 1
    assert engine.described == 0  # the line that ended the session was not handled


def test_a_client_that_leaves_exactly_the_bound_of_replies_unread_but_stays_quiet_holds_the_engine_until_its_next_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(worker, "STOP_JOIN_S", 0.2)  # the drain at the end waits for a pipe nobody reads: keep it short
    engine, sink = _Counting(), _BlockedSink()
    try:
        with _Session(engine, sink) as session:
            session.feed.put(encode_request("health")[1])
            assert sink.entered.wait(PREMISE_S), "the writer never took a reply"  # it now holds one line in hand
            for _ in range(worker.MAX_PENDING_REPLIES):
                session.feed.put(encode_request("health")[1])
            # the bound is 64 queued; the writer's one line in hand makes it 65 requests. The queue reaches 64 only once the
            # 65th is handled, so "waiting and 64 queued" means the reader is in the readline after it
            assert _wait_for(
                lambda: len(session.server._outbox) == worker.MAX_PENDING_REPLIES and session.feed.waiting.is_set()
            ), "the reader is not waiting with the bound queued"
            with session.server._state:
                assert len(session.server._outbox) == worker.MAX_PENDING_REPLIES
            assert session.thread.is_alive() and engine.closed == 0 and session.code is None
            assert "not reading replies" not in session.log.getvalue()
            session.feed.put(encode_request("hello")[1])
            session.thread.join(TIMEOUT_S)
            assert not session.thread.is_alive(), "the next line did not end the session"
        assert session.code == 0 and engine.closed == 1
        assert "AD-1378: the client is not reading replies; exiting" in session.log.getvalue()
        assert engine.described == 0  # the line that ended the session was not handled
    finally:
        sink.gate.set()
    assert session.server._writer is not None
    session.server._writer.join(PREMISE_S)
    assert not session.server._writer.is_alive()


def test_a_writer_that_cannot_start_ends_the_session_with_exit_2_and_the_engine_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    start = threading.Thread.start

    def refuse_the_writer(self: threading.Thread) -> None:
        if self.name == "musichost-writer":
            raise RuntimeError("can't start new thread")
        start(self)

    monkeypatch.setattr(threading.Thread, "start", refuse_the_writer)
    engine = _StubEngine()
    code, replies, log = _serve_lines(engine, encode_request("health")[1])
    assert code == worker.EXIT_CANNOT_START == 2 and replies == [] and engine.closed == 1
    assert "AD-1378: cannot start; the reply writer did not start: can't start new thread" in log
    assert "cannot join" not in log


def test_a_job_that_cannot_start_is_render_failed_and_leaves_the_session_idle_and_closable(monkeypatch: pytest.MonkeyPatch) -> None:
    start = threading.Thread.start

    def refuse_the_job(self: threading.Thread) -> None:
        if self.name == "musichost-job":
            raise RuntimeError("can't start new thread")
        start(self)

    monkeypatch.setattr(threading.Thread, "start", refuse_the_job)
    engine, sink = _StubEngine(), _Sink()
    with _Session(engine, sink) as session:
        play_id, line = encode_request("play", phrase=_phrase())
        session.feed.put(line)
        failed = sink.reply(play_id)
        assert (failed["ok"], failed["error"]) == (False, "render_failed") and "the job could not start" in failed["detail"]
        health_id, line = encode_request("health")
        session.feed.put(line)
        assert sink.reply(health_id)["state"] == "idle"
        session.feed.put(encode_request("shutdown")[1])
        session.thread.join(TIMEOUT_S)
        assert not session.thread.is_alive()
    assert session.code == 0 and engine.closed == 1
    assert "cannot join" not in session.log.getvalue()


def test_end_of_input_closes_the_engine_while_a_reply_write_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worker, "STOP_JOIN_S", 4.0)  # longer than the wait below: an engine closed after the drain would miss it
    started, release, closed = threading.Event(), threading.Event(), threading.Event()
    entered, gate, returned = threading.Event(), threading.Event(), threading.Event()
    returned_when_closed: list[bool] = []
    released: list[bool] = []

    class Playing(_StubEngine):
        def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]:
            started.set()
            release.wait(TIMEOUT_S)
            return _play_result()

        def close(self) -> None:
            returned_when_closed.append(returned.is_set())
            closed.set()

    class Blocked:
        def write(self, data: bytes) -> int:
            entered.set()
            released.append(gate.wait(TIMEOUT_S))  # False when the wait expired: nobody opened the gate
            returned.set()
            return len(data)

        def flush(self) -> None:
            pass

    feed = _Feed()
    server = threading.Thread(target=worker.serve, args=(Playing(), feed, Blocked(), io.StringIO()))
    try:
        server.start()
        feed.put(encode_request("play", phrase=_phrase())[1])
        assert started.wait(TIMEOUT_S)
        release.set()
        assert entered.wait(TIMEOUT_S)  # the writer is inside the reply's write, which does not return
        feed.put(b"")
        assert closed.wait(2.0), "the engine was not closed, within 2 s of the end of input, while the reply write was blocked"
        assert returned_when_closed == [False], "the reply write had already returned when the engine was closed"
    finally:
        release.set()
        gate.set()
        feed.put(b"")
        server.join(TIMEOUT_S)
    assert not server.is_alive()
    assert returned.wait(PREMISE_S), "the write did not return once the gate was opened"
    assert released == [True], "the write returned because its wait expired, not because the gate was opened"


DRIVER = """\
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("musichost_worker", sys.argv[1])
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class Engine:
    def describe(self):
        return {}

    def close(self):
        print("ENGINE_CLOSED", file=sys.stderr, flush=True)


sys.exit(worker.main(["--host-config", sys.argv[2]], engine_factory=lambda config: Engine()))
"""


def _start_driver(tmp_path: Path) -> tuple[subprocess.Popen[bytes], Path]:
    """The worker's own ``main`` in a fresh interpreter (as ``-I`` runs it) with a stub engine that logs ENGINE_CLOSED."""
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER, encoding="utf-8")
    host = fake.write_host_config(tmp_path)
    stderr_path = tmp_path / "driver-stderr.log"
    with stderr_path.open("wb") as errors:
        proc = subprocess.Popen(
            [sys.executable, "-I", str(driver), str(WORKER_PATH), str(host)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors,
        )
    return proc, stderr_path


@pytest.mark.skipif(sys.platform != "win32", reason="the pipe that fills is the 4,096-byte Windows one; a POSIX pipe holds 64 KiB")
def test_a_stdout_pipe_that_stays_full_still_lets_the_process_exit_0_after_the_engine_closes(tmp_path: Path) -> None:
    proc, stderr_path = _start_driver(tmp_path)
    assert proc.stdin is not None and proc.stdout is not None
    count = worker.MAX_PENDING_REPLIES - 4  # replies of about 4.4 KB: more than the pipe holds, fewer than the bound
    started = time.monotonic()
    try:
        proc.stdin.write(b"".join(encode_request("health")[1] for _ in range(count)))
        proc.stdin.close()  # end of input, with the pipe full and nobody reading it
        try:
            code = proc.wait(timeout=2 * worker.STOP_JOIN_S + 3.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            pytest.fail("the worker did not exit within 2 * STOP_JOIN_S plus a margin with its stdout pipe full")
        elapsed = time.monotonic() - started
        written = proc.stdout.read()
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()
    stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
    assert len(written) < count * (written.index(b"\n") + 1), "the pipe never filled: no write was stuck at the exit"
    assert "ENGINE_CLOSED" in stderr, stderr
    assert code == 0, f"exit code {code} after {elapsed:.1f} s; stderr:\n{stderr}"


def test_a_closed_stdout_pipe_ends_the_process_with_exit_0_after_the_engine_closes(tmp_path: Path) -> None:
    proc, stderr_path = _start_driver(tmp_path)
    assert proc.stdin is not None and proc.stdout is not None
    try:
        proc.stdout.close()  # the client has gone: no reply will ever be read
        proc.stdin.write(encode_request("health")[1])
        proc.stdin.flush()
        assert _wait_for(lambda: "cannot write a reply" in stderr_path.read_text(encoding="utf-8", errors="replace"))
        try:
            proc.stdin.write(encode_request("health")[1])  # the reader notices the closed pipe at the next request
            proc.stdin.flush()
        except OSError:
            pass  # a worker that has already ended its session is not a failure here: its exit code, below, decides
        try:
            code = proc.wait(timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            proc.kill()
            pytest.fail("the worker did not exit after its stdout pipe was closed")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
    stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
    assert "ENGINE_CLOSED" in stderr and stderr.count("cannot write a reply") == 1, stderr
    assert code == 0, f"exit code {code}; stderr:\n{stderr}"


# --------------------------------------------------------------------------- #
# The request validators
# --------------------------------------------------------------------------- #
BAD_PHRASES = [
    pytest.param(lambda p: p.update(notes=[]), id="no-notes"),
    pytest.param(lambda p: p.update(notes=[dict(p["notes"][0])] * (worker.MAX_NOTES + 1)), id="too-many-notes"),
    pytest.param(lambda p: p["notes"][0].update(pitch=True), id="bool-pitch"),
    pytest.param(lambda p: p["notes"][0].update(pitch=128), id="pitch-above-midi"),
    pytest.param(lambda p: p["notes"][0].update(pitch=60.0), id="float-pitch"),
    pytest.param(lambda p: p["notes"][0].update(start_s=False), id="bool-start"),
    pytest.param(lambda p: p["notes"][0].update(start_s=-0.1), id="negative-start"),
    pytest.param(lambda p: p["notes"][0].update(start_s=float("nan")), id="nan-start"),
    pytest.param(lambda p: p["notes"][0].update(dur_s=0.0), id="zero-duration"),
    pytest.param(lambda p: p["notes"][0].update(dur_s=float("inf")), id="infinite-duration"),
    pytest.param(lambda p: p["notes"][0].update(dur_s="1"), id="text-duration"),
    pytest.param(lambda p: p["notes"][0].update(dur_s=10**400), id="huge-int-duration"),
    pytest.param(lambda p: p["notes"][0].update(vel=0), id="silent-velocity"),
    pytest.param(lambda p: p["notes"][0].update(vel=128), id="velocity-above-midi"),
    pytest.param(lambda p: p["notes"][0].update(join=1), id="int-join"),
    pytest.param(lambda p: p["notes"][0].update(extra=1), id="extra-note-field"),
    pytest.param(lambda p: p["notes"][0].pop("vel"), id="missing-note-field"),
    pytest.param(lambda p: p.update(extra=1), id="extra-phrase-field"),
    pytest.param(lambda p: p.pop("tail_s"), id="missing-tail"),
    pytest.param(lambda p: p.update(tail_s=-1.0), id="negative-tail"),
    pytest.param(lambda p: p.update(curves={}), id="curves-not-a-list"),
    pytest.param(lambda p: p.update(curves=[_curve(f"c{i}") for i in range(worker.MAX_CURVES + 1)]), id="too-many-curves"),
    pytest.param(lambda p: p.update(curves=[_curve("c"), _curve("c")]), id="curve-name-repeated"),
    pytest.param(lambda p: p.update(curves=[_curve("")]), id="curve-name-empty"),
    pytest.param(lambda p: p.update(curves=[_curve(interp="cubic")]), id="curve-unknown-interp"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[])]), id="curve-no-points"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[0.0]])]), id="curve-point-not-a-pair"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[0.0, 0.5]] * (worker.MAX_CURVE_POINTS + 1))]), id="curve-too-long"),
    pytest.param(
        lambda p: p.update(curves=[_curve(f"c{i}", points=[[0.0, 0.5]] * 1100) for i in range(4)]), id="phrase-too-many-points",
    ),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[-0.1, 0.5]])]), id="curve-time-negative"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[1.0, 0.5], [0.5, 0.5]])]), id="curve-time-decreasing"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[True, 0.5]])]), id="curve-time-bool"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[0.0, 1.01]])]), id="curve-value-above-one"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[0.0, -0.01]])]), id="curve-value-below-zero"),
    pytest.param(lambda p: p.update(curves=[_curve(points=[[0.0, True]])]), id="curve-value-bool"),
    pytest.param(lambda p: p["curves"][0].update(extra=1), id="curve-extra-field"),
    pytest.param(lambda p: p["click"].update(bpm=29.9), id="click-bpm-below-range"),
    pytest.param(lambda p: p["click"].update(bpm=240.1), id="click-bpm-above-range"),
    pytest.param(lambda p: p["click"].update(bpm=True), id="click-bpm-bool"),
    pytest.param(lambda p: p["click"].update(count_in=9), id="click-count-in-above-range"),
    pytest.param(lambda p: p["click"].update(beats=0), id="click-no-beats"),
    pytest.param(lambda p: p["click"].update(beats_per_bar=0), id="click-no-beats-per-bar"),
    pytest.param(lambda p: p["click"].update(extra=1), id="click-extra-field"),
    pytest.param(lambda p: p.update(click="yes"), id="click-not-an-object"),
]


@pytest.mark.parametrize("break_it", BAD_PHRASES)
def test_parse_phrase_refuses_what_the_client_never_sends(break_it: Callable[[dict[str, Any]], object]) -> None:
    phrase = _phrase()
    break_it(phrase)
    with pytest.raises(worker.EngineError) as caught:
        worker.parse_phrase(phrase)
    assert caught.value.code == "bad_request" and 0 < len(caught.value.detail) <= 300


def test_parse_phrase_refuses_a_phrase_that_is_not_an_object() -> None:
    with pytest.raises(worker.EngineError) as caught:
        worker.parse_phrase([])
    assert caught.value.code == "bad_request"


def test_parse_phrase_accepts_the_limits_and_returns_numbers_as_the_wire_names_them() -> None:
    edge = _phrase(
        curves=[_curve(f"c{i}", points=[[0, 0], [1, 1]] + [[1, 1]] * 1198) for i in range(3)],
        click={"bpm": 30, "count_in": 0, "beats": 1, "beats_per_bar": 1},
        tail_s=0,
    )
    edge["notes"] = [{"pitch": 0, "start_s": 0, "dur_s": 1, "vel": 127, "join": False}] * worker.MAX_NOTES
    parsed = worker.parse_phrase(edge)
    assert len(parsed["notes"]) == worker.MAX_NOTES and len(parsed["curves"]) == 3
    assert type(parsed["notes"][0]["start_s"]) is float and type(parsed["tail_s"]) is float
    assert type(parsed["click"]["bpm"]) is float and type(parsed["click"]["count_in"]) is int
    assert parsed["curves"][0]["points"][0] == [0.0, 0.0]


def test_parse_phrase_does_not_bound_a_curve_time_above() -> None:
    far = _phrase(curves=[_curve(points=[[0.0, 0.5], [1e6, 0.5]])])
    assert worker.parse_phrase(far)["curves"][0]["points"][-1] == [1e6, 0.5]


def test_count_in_seconds_is_zero_without_a_click() -> None:
    assert worker.count_in_seconds({"bpm": 90.0, "count_in": 3, "beats": 4, "beats_per_bar": 4}) == pytest.approx(2.0)
    assert worker.count_in_seconds({"bpm": 120.0, "count_in": 0, "beats": 4, "beats_per_bar": 4}) == 0.0
    assert worker.count_in_seconds(None) == 0.0


# --------------------------------------------------------------------------- #
# host.json
# --------------------------------------------------------------------------- #
def _config_with(tmp_path: Path, change: Callable[[dict[str, Any]], object]) -> Path:
    config = copy.deepcopy(fake.HOST_CONFIG)
    change(config)
    path = tmp_path / "host.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def test_load_host_config_fills_the_defaults_and_keeps_each_control_form(tmp_path: Path) -> None:
    path = tmp_path / "host.json"
    controls = {"e": {"cc": 11}, "d": {"cc": 1, "lsb_cc": 33}, "p": {"param": "Bow Pressure"}}
    path.write_text(
        json.dumps({"v": 1, "engine": "x", "pitch_range": [55, 100], "controls": controls}), encoding="utf-8-sig",
    )
    assert worker.load_host_config(path) == {
        "v": 1,
        "engine": "x",
        "pitch_range": [55, 100],
        "max_peak_dbfs": -6.0,
        "click": {"level_dbfs": -18.0},
        "control_rate_hz": 100.0,
        "legato_overlap_s": 0.0,
        "parameters": {},
        "probe_hold": {"pitch": 69, "values": {}},
        "controls": controls,
    }


def test_load_host_config_accepts_the_ends_of_every_range(tmp_path: Path) -> None:
    for rate, overlap, peak in ((25, 0, 0), (200, 0.05, -90.5)):
        path = _config_with(
            tmp_path, lambda c: c.update(control_rate_hz=rate, legato_overlap_s=overlap, max_peak_dbfs=peak),
        )
        config = worker.load_host_config(path)
        assert (config["control_rate_hz"], config["legato_overlap_s"], config["max_peak_dbfs"]) == (rate, overlap, peak)
    path = _config_with(tmp_path, lambda c: c.update(instrument_state_path=None, pitch_range=[0, 127]))
    assert worker.load_host_config(path)["instrument_state_path"] is None


BAD_CONFIGS = [
    pytest.param(lambda c: c.update(v=2), "v", id="version"),
    pytest.param(lambda c: c.update(v=True), "v", id="bool-version"),
    pytest.param(lambda c: c.pop("v"), "v", id="no-version"),
    pytest.param(lambda c: c.pop("engine"), "engine", id="no-engine"),
    pytest.param(lambda c: c.update(engine=" "), "engine", id="blank-engine"),
    pytest.param(lambda c: c.pop("pitch_range"), "pitch_range", id="no-pitch-range"),
    pytest.param(lambda c: c.update(pitch_range=[100, 55]), "pitch_range", id="pitch-range-reversed"),
    pytest.param(lambda c: c.update(pitch_range=[0, 128]), "pitch_range", id="pitch-range-above-midi"),
    pytest.param(lambda c: c.update(pitch_range=[55.0, 100]), "pitch_range", id="pitch-range-float"),
    pytest.param(lambda c: c.update(control_rate_hz=24.9), "control_rate_hz", id="rate-below-range"),
    pytest.param(lambda c: c.update(control_rate_hz=200.1), "control_rate_hz", id="rate-above-range"),
    pytest.param(lambda c: c.update(control_rate_hz=True), "control_rate_hz", id="rate-bool"),
    pytest.param(lambda c: c.update(control_rate_hz="100"), "control_rate_hz", id="rate-text"),
    pytest.param(lambda c: c.update(legato_overlap_s=0.051), "legato_overlap_s", id="overlap-above-range"),
    pytest.param(lambda c: c.update(legato_overlap_s=-0.01), "legato_overlap_s", id="overlap-negative"),
    pytest.param(lambda c: c.update(max_peak_dbfs=0.1), "max_peak_dbfs", id="peak-above-full-scale"),
    pytest.param(lambda c: c.update(click={"level_dbfs": "loud"}), "click.level_dbfs", id="click-level-text"),
    pytest.param(lambda c: c.update(click={"level_dbfs": 1.0}), "click.level_dbfs", id="click-level-above-full-scale"),
    pytest.param(lambda c: c.update(click={"loudness": -18}), "click.loudness", id="click-unknown-key"),
    pytest.param(lambda c: c.update(click=-18), "click", id="click-not-an-object"),
    pytest.param(lambda c: c.update(control_rate=100), "control_rate", id="unknown-key"),
    pytest.param(lambda c: c.update(controls=[]), "controls", id="controls-not-an-object"),
    pytest.param(
        lambda c: c.update(controls={f"c{i}": {"cc": 1} for i in range(worker.MAX_NAMES + 1)}), "controls", id="too-many-controls",
    ),
    pytest.param(lambda c: c.update(controls={" ": {"cc": 1}}), "controls", id="blank-control-name"),
    pytest.param(lambda c: c["controls"].update(expression=11), "controls.expression", id="control-not-an-object"),
    pytest.param(lambda c: c["controls"].update(expression={}), "controls.expression", id="control-empty"),
    pytest.param(lambda c: c["controls"].update(expression={"cc": 128}), "controls.expression.cc", id="cc-above-midi"),
    pytest.param(lambda c: c["controls"].update(expression={"cc": -1}), "controls.expression.cc", id="cc-negative"),
    pytest.param(lambda c: c["controls"].update(expression={"cc": True}), "controls.expression.cc", id="cc-bool"),
    pytest.param(lambda c: c["controls"].update(expression={"cc": 32, "lsb_cc": 64}), "controls.expression.cc", id="msb-above-31"),
    pytest.param(
        lambda c: c["controls"].update(expression={"cc": 1, "lsb_cc": 40}), "controls.expression.lsb_cc", id="lsb-not-cc-plus-32",
    ),
    pytest.param(
        lambda c: c["controls"].update(expression={"cc": 1, "lsb_cc": 33.0}), "controls.expression.lsb_cc", id="lsb-float",
    ),
    pytest.param(
        lambda c: c["controls"].update(expression={"param": "x", "cc": 1}), "controls.expression.cc", id="param-with-cc",
    ),
    pytest.param(lambda c: c["controls"].update(expression={"param": " "}), "controls.expression.param", id="param-blank"),
    pytest.param(lambda c: c["controls"].update(expression={"cc": 1, "msb": 2}), "controls.expression.msb", id="control-unknown-field"),
    pytest.param(lambda c: c.update(output={"device": ""}), "output.device", id="output-device-empty"),
    pytest.param(lambda c: c.update(output={"channels": []}), "output.channels", id="output-no-channels"),
    pytest.param(lambda c: c.update(output={"channels": [0]}), "output.channels", id="output-channel-zero"),
    pytest.param(lambda c: c.update(output={"exclusive": "yes"}), "output.exclusive", id="output-exclusive-text"),
    pytest.param(lambda c: c.update(output={"sample_rate": 0}), "output.sample_rate", id="output-sample-rate-zero"),
    pytest.param(lambda c: c.update(output={"volume": 1}), "output.volume", id="output-unknown-key"),
    pytest.param(lambda c: c.update(instrument_path=3), "instrument_path", id="instrument-path-number"),
    pytest.param(lambda c: c.update(instrument_state_path=""), "instrument_state_path", id="instrument-state-empty"),
]


@pytest.mark.parametrize(("change", "key"), BAD_CONFIGS)
def test_load_host_config_refuses_each_bad_key(tmp_path: Path, change: Callable[[dict[str, Any]], object], key: str) -> None:
    path = _config_with(tmp_path, change)
    with pytest.raises(worker.HostConfigError) as caught:
        worker.load_host_config(path)
    assert caught.value.key == key and str(caught.value).startswith(f"{key}: ")


@pytest.mark.parametrize(
    ("text", "fragment"),
    [
        ("[]", "must hold one JSON object"),
        ('{"v": 1, "v": 1}', "appears more than once"),
        ('{"v": NaN}', "is not JSON"),
        ("{", "is not valid JSON"),
    ],
)
def test_load_host_config_refuses_a_file_that_is_not_one_object(tmp_path: Path, text: str, fragment: str) -> None:
    path = tmp_path / "host.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(worker.HostConfigError) as caught:
        worker.load_host_config(path)
    assert fragment in str(caught.value)


# --------------------------------------------------------------------------- #
# host.json: parameters, probe_hold, output.sample_rate and the instrument path (M6a; D22, D23, section 6)
# --------------------------------------------------------------------------- #
EXAMPLE_HOST_JSON = """\
{"v": 1, "engine": "pedalboard",
 "instrument_path": "C:/Program Files/Common Files/VST3/SWAM Violin 3.vst3/Contents/x86_64-win/SWAM Violin 3.vst3",
 "instrument_state_path": null,
 "parameters": {},
 "output": {"device": "Analog (3+4) (RME Babyface Pro)", "channels": [1, 2], "exclusive": false, "sample_rate": null},
 "pitch_range": [55, 100], "max_peak_dbfs": -6.0,
 "click": {"level_dbfs": -18.0},
 "control_rate_hz": 100, "legato_overlap_s": 0.0,
 "probe_hold": {"pitch": 69, "values": {"expression": 0.6}},
 "controls": {"expression": {"cc": 11}, "vibrato_depth": {"cc": 1},
              "vibrato_rate": {"cc": 19}, "bow_pressure": {"param": "bow_pressure"}}}
"""  # the block of the contract's section 6, which the installer writes as host.example.json
NOT_A_VST3 = "instrument_path: not a VST3 file; name <bundle>\\Contents\\x86_64-win\\<name>.vst3"  # the contract's exit-2 line


def _loaded(tmp_path: Path, **changes: Any) -> dict[str, Any]:
    return worker.load_host_config(_config_with(tmp_path, lambda config: config.update(changes)))


def test_the_example_host_json_validates(tmp_path: Path) -> None:
    example = json.loads(EXAMPLE_HOST_JSON)
    swam = example["instrument_path"]  # the example's own path passes the inner-DLL rule on a tree that holds it
    assert worker.resolve_instrument_path(swam, isfile=lambda path: path == swam, isdir=lambda path: False) == swam
    stand_in = tmp_path / "SWAM Violin 3.vst3"  # so that this does not depend on SWAM being installed
    stand_in.write_bytes(b"")
    path = tmp_path / "host.json"
    path.write_text(json.dumps({**example, "instrument_path": str(stand_in)}), encoding="utf-8")
    config = worker.load_host_config(path)
    assert (config["engine"], config["instrument_path"], config["instrument_state_path"]) == ("pedalboard", str(stand_in), None)
    assert config["output"] == {"device": "Analog (3+4) (RME Babyface Pro)", "channels": [1, 2], "exclusive": False, "sample_rate": None}
    assert config["parameters"] == {} and config["probe_hold"] == {"pitch": 69, "values": {"expression": 0.6}}
    assert config["controls"]["bow_pressure"] == {"param": "bow_pressure"} and config["control_rate_hz"] == 100.0


def test_host_config_parameters_and_probe_hold_validated(tmp_path: Path) -> None:
    config = _loaded(tmp_path)
    assert config["parameters"] == {} and config["probe_hold"] == {"pitch": 69, "values": {}}  # the defaults
    overrides = {"instrument_body": 1.0, "rosin": 0, "Bow Noise": 0.5}  # a name, and a number from 0 to 1
    hold = {"pitch": 55, "values": {"expression": 0.0, "bow_pressure": 1}}
    config = _loaded(tmp_path, parameters=overrides, probe_hold=hold)
    assert config["parameters"] == {"instrument_body": 1.0, "rosin": 0.0, "Bow Noise": 0.5}
    assert all(type(value) is float for value in config["parameters"].values())
    assert config["probe_hold"] == {"pitch": 55, "values": {"expression": 0.0, "bow_pressure": 1.0}}
    full = {f"parameter {index}": 0.5 for index in range(worker.MAX_PARAMETERS)}
    assert worker.MAX_PARAMETERS == 64 and _loaded(tmp_path, parameters=full)["parameters"] == full
    assert _loaded(tmp_path, probe_hold={"values": {"expression": 0.6}})["probe_hold"] == {"pitch": 69, "values": {"expression": 0.6}}
    assert _loaded(tmp_path, probe_hold={"pitch": 100})["probe_hold"] == {"pitch": 100, "values": {}}
    assert _loaded(tmp_path, probe_hold={})["probe_hold"] == {"pitch": 69, "values": {}}
    for low, high, pitch in ((69, 69, 69), (40, 60, 50), (70, 90, 80), (40, 51, 45), (0, 0, 0), (127, 127, 127)):
        assert _loaded(tmp_path, pitch_range=[low, high])["probe_hold"]["pitch"] == pitch, (low, high)  # A4, else the middle
    for low in range(0, 128, 9):
        for high in range(low, 128, 11):
            default = worker._check_config({"v": 1, "engine": "x", "pitch_range": [low, high]})["probe_hold"]["pitch"]
            assert low <= default <= high, (low, high)  # the default pitch is always inside the range
    for change, key in (
        (lambda c: c.update(parameters={f"p{i}": 0.5 for i in range(worker.MAX_PARAMETERS + 1)}), "parameters"),
        (lambda c: c.update(parameters={"rosin": 1.01}), "parameters.rosin"),
        (lambda c: c.update(probe_hold={"pitch": 54}), "probe_hold.pitch"),
        (lambda c: c.update(probe_hold={"values": {"no_such_control": 0.5}}), "probe_hold.values.no_such_control"),
    ):
        with pytest.raises(worker.HostConfigError) as caught:
            worker.load_host_config(_config_with(tmp_path, change))
        assert caught.value.key == key and str(caught.value).startswith(f"{key}: ")
    for bad in (float("nan"), float("inf")):  # JSON cannot carry these, so the check is called as the loader calls it
        with pytest.raises(worker.HostConfigError) as caught:
            worker._check_config({"v": 1, "engine": "x", "pitch_range": [55, 100], "parameters": {"rosin": bad}})
        assert caught.value.key == "parameters.rosin"


BAD_SETUP_CONFIGS = [
    pytest.param(lambda c: c.update(parameters=[]), "parameters", id="parameters-not-an-object"),
    pytest.param(lambda c: c.update(parameters=None), "parameters", id="parameters-null"),
    pytest.param(lambda c: c.update(parameters={f"p{i}": 0.5 for i in range(65)}), "parameters", id="too-many-parameters"),
    pytest.param(lambda c: c.update(parameters={" ": 0.5}), "parameters", id="blank-parameter-name"),
    pytest.param(lambda c: c.update(parameters={"rosin": 1.01}), "parameters.rosin", id="parameter-above-one"),
    pytest.param(lambda c: c.update(parameters={"rosin": -0.01}), "parameters.rosin", id="parameter-below-zero"),
    pytest.param(lambda c: c.update(parameters={"rosin": True}), "parameters.rosin", id="parameter-bool"),
    pytest.param(lambda c: c.update(parameters={"rosin": "0.5"}), "parameters.rosin", id="parameter-text"),
    pytest.param(lambda c: c.update(parameters={"rosin": None}), "parameters.rosin", id="parameter-null"),
    pytest.param(lambda c: c.update(probe_hold=5), "probe_hold", id="probe-hold-not-an-object"),
    pytest.param(lambda c: c.update(probe_hold=None), "probe_hold", id="probe-hold-null"),
    pytest.param(lambda c: c.update(probe_hold={"pitch": 69, "depth": 1}), "probe_hold.depth", id="probe-hold-unknown-key"),
    pytest.param(lambda c: c.update(probe_hold={"pitch": 54}), "probe_hold.pitch", id="probe-pitch-below-range"),
    pytest.param(lambda c: c.update(probe_hold={"pitch": 101}), "probe_hold.pitch", id="probe-pitch-above-range"),
    pytest.param(lambda c: c.update(probe_hold={"pitch": True}), "probe_hold.pitch", id="probe-pitch-bool"),
    pytest.param(
        lambda c: c.update(pitch_range=[0, 100], probe_hold={"pitch": True}), "probe_hold.pitch", id="probe-pitch-bool-within-the-range",
    ),
    pytest.param(lambda c: c.update(probe_hold={"pitch": 69.0}), "probe_hold.pitch", id="probe-pitch-float"),
    pytest.param(lambda c: c.update(probe_hold={"pitch": "A4"}), "probe_hold.pitch", id="probe-pitch-text"),
    pytest.param(lambda c: c.update(probe_hold={"values": []}), "probe_hold.values", id="probe-values-not-an-object"),
    pytest.param(
        lambda c: c.update(probe_hold={"values": {"no_such": 0.5}}), "probe_hold.values.no_such", id="probe-value-unmapped-control",
    ),
    pytest.param(
        lambda c: c.update(probe_hold={"values": {"expression": 1.5}}), "probe_hold.values.expression", id="probe-value-above-one",
    ),
    pytest.param(
        lambda c: c.update(probe_hold={"values": {"expression": True}}), "probe_hold.values.expression", id="probe-value-bool",
    ),
    pytest.param(lambda c: c.update(output={"sample_rate": -1}), "output.sample_rate", id="sample-rate-negative"),
    pytest.param(lambda c: c.update(output={"sample_rate": 44100.5}), "output.sample_rate", id="sample-rate-float"),
    pytest.param(lambda c: c.update(output={"sample_rate": True}), "output.sample_rate", id="sample-rate-bool"),
    pytest.param(lambda c: c.update(output={"sample_rate": "44100"}), "output.sample_rate", id="sample-rate-text"),
    pytest.param(
        lambda c: c.update(controls={"bow": {"param": "Bow Pressure"}}, parameters={"Bow Pressure": 0.5}), "parameters",
        id="override-of-a-param-control",
    ),
]


@pytest.mark.parametrize(("change", "key"), BAD_SETUP_CONFIGS)
def test_the_new_host_config_keys_refuse_each_bad_value_naming_the_key(
    tmp_path: Path, change: Callable[[dict[str, Any]], object], key: str,
) -> None:
    with pytest.raises(worker.HostConfigError) as caught:
        worker.load_host_config(_config_with(tmp_path, change))
    assert caught.value.key == key and str(caught.value).startswith(f"{key}: ")


def test_parameter_override_may_not_be_a_param_control(tmp_path: Path) -> None:
    controls = {"bow": {"param": "Bow Pressure"}, "expression": {"cc": 11}}
    path = _config_with(tmp_path, lambda c: c.update(controls=controls, parameters={"Rosin": 0.8, "Bow Pressure": 0.5}))
    with pytest.raises(worker.HostConfigError) as caught:
        worker.load_host_config(path)
    assert caught.value.key == "parameters" and str(caught.value).startswith("parameters: ")
    assert "'Bow Pressure'" in str(caught.value) and "'bow'" in str(caught.value)  # the parameter and the control that writes it
    assert _loaded(tmp_path, controls=controls, parameters={"Rosin": 0.8})["parameters"] == {"Rosin": 0.8}
    named_alike = {"Bow Pressure": {"cc": 2}}  # a control that is only named like the parameter writes a controller instead
    assert _loaded(tmp_path, controls=named_alike, parameters={"Bow Pressure": 0.5})["parameters"] == {"Bow Pressure": 0.5}
    host = fake.write_host_config(tmp_path, controls=controls, parameters={"Bow Pressure": 0.5})
    result = _run(["--host-config", str(host)], encode_request("hello")[1], script=WORKER_PATH)
    assert result.returncode == 2 and result.stdout == b"" and b"host.json: parameters:" in result.stderr


def test_output_sample_rate_is_null_or_a_whole_number(tmp_path: Path) -> None:
    assert _loaded(tmp_path, output={"sample_rate": None})["output"] == {"sample_rate": None}  # the device's own rate (D23)
    assert _loaded(tmp_path, output={"device": "d", "sample_rate": 44100})["output"] == {"device": "d", "sample_rate": 44100}
    assert _loaded(tmp_path, output={"sample_rate": 1})["output"] == {"sample_rate": 1}  # the existing bound: at least 1
    assert _loaded(tmp_path, output={"device": "d"})["output"] == {"device": "d"}  # none given is the device's rate too: nothing is filled in
    assert "output" not in worker._check_config({"v": 1, "engine": "x", "pitch_range": [55, 100]})  # absent stays absent


def test_instrument_path_is_resolved_only_for_the_pedalboard_engine(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inner = tmp_path / "Violin.vst3" / "Contents" / "x86_64-win" / "Violin.vst3"
    inner.parent.mkdir(parents=True)
    inner.write_bytes(b"")
    bundle = str(tmp_path / "Violin.vst3")
    assert _loaded(tmp_path, engine="pedalboard", instrument_path=bundle)["instrument_path"] == str(inner)
    said = capsys.readouterr().err.splitlines()
    assert len(said) == 1 and bundle in said[0] and str(inner) in said[0]  # one line says the bundle was resolved
    nowhere = str(tmp_path / "nowhere.vst3")
    assert _loaded(tmp_path, instrument_path=nowhere)["instrument_path"] == nowhere  # the double never looks at it
    assert capsys.readouterr().err == ""
    with pytest.raises(worker.HostConfigError) as caught:
        _loaded(tmp_path, engine="pedalboard", instrument_path=nowhere)
    assert caught.value.key == "instrument_path" and str(caught.value) == NOT_A_VST3
    host = fake.write_host_config(tmp_path, engine="pedalboard", instrument_path=nowhere)
    result = _run(["--host-config", str(host)], encode_request("hello")[1], script=WORKER_PATH)
    assert result.returncode == 2 and result.stdout == b"" and f"host.json: {NOT_A_VST3}".encode() in result.stderr


# --------------------------------------------------------------------------- #
# expand_curves (D14)
# --------------------------------------------------------------------------- #
def test_expand_curves_linear_and_step_quantise_7_and_14_bit() -> None:
    ramp = [[0.0, 0.0], [1.0, 1.0]]
    curves = [
        _curve("a", points=ramp),
        _curve("b", points=ramp),
        _curve("c", "step", points=[[0.0, 0.0], [0.5, 1.0], [1.0, 0.25]]),
    ]
    events = worker.expand_curves(curves, CONTROLS, rate_hz=4.0, count_in_s=2.0)
    assert events == [
        (0.0, "cc11", 0), (0.0, "cc1/33", 0), (0.0, "cc2", 0),
        (2.25, "cc11", 32), (2.25, "cc1/33", 4096),
        (2.5, "cc11", 64), (2.5, "cc1/33", 8192), (2.5, "cc2", 127),
        (2.75, "cc11", 95), (2.75, "cc1/33", 12287),
        (3.0, "cc11", 127), (3.0, "cc1/33", 16383), (3.0, "cc2", 32),
    ]  # 7-bit round(v * 127), 14-bit round(v * 16383), the pair's value being the whole 14 bits


def test_expand_curves_samples_a_linear_segment_at_the_rate_and_at_every_breakpoint() -> None:
    curve = _curve("p", points=[[0.0, 0.0], [0.3, 0.3], [1.0, 1.0]])
    times = [at for at, _, _ in worker.expand_curves([curve], CONTROLS, rate_hz=10.0, count_in_s=0.0)]
    assert times == [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    off_grid = _curve("p", points=[[0.05, 0.0], [0.25, 1.0]])
    times = [at for at, _, _ in worker.expand_curves([off_grid], CONTROLS, rate_hz=10.0, count_in_s=1.0)]
    assert times == [0.0, 1.1, 1.2, 1.25]  # the first value at 0.0; then the grid and the last breakpoint, 1 s on


def test_expand_curves_drops_repeated_values() -> None:
    flat = [_curve("a", points=[[0.0, 0.5], [1.0, 0.5], [2.0, 0.5]])]
    assert worker.expand_curves(flat, CONTROLS, rate_hz=4.0, count_in_s=2.0) == [(0.0, "cc11", 64)]
    slow = [_curve("a", points=[[0.0, 0.0], [1.0, 0.004]])]  # 0.001 * 127 rounds to 0 for three samples, 0.508 to 1
    assert worker.expand_curves(slow, CONTROLS, rate_hz=4.0, count_in_s=2.0) == [(0.0, "cc11", 0), (3.0, "cc11", 1)]
    held = [_curve("a", "step", points=[[0.0, 0.3], [1.0, 0.3], [2.0, 0.7]])]
    assert worker.expand_curves(held, CONTROLS, rate_hz=4.0, count_in_s=2.0) == [(0.0, "cc11", 38), (4.0, "cc11", 89)]


def test_expand_curves_param_targets_are_unit_floats() -> None:
    curves = [_curve("p", points=[[0.0, 0.0], [1.0, 1.0]])]
    events = worker.expand_curves(curves, CONTROLS, rate_hz=4.0, count_in_s=0.0)
    assert events == [
        (0.0, "param:Bow Pressure", 0.0), (0.25, "param:Bow Pressure", 0.25), (0.5, "param:Bow Pressure", 0.5),
        (0.75, "param:Bow Pressure", 0.75), (1.0, "param:Bow Pressure", 1.0),
    ]
    assert all(type(value) is float and 0.0 <= value <= 1.0 for _, _, value in events)
    stepped = worker.expand_curves([_curve("p", "step", [[0.0, 0.123456], [1.0, 0.123456]])], CONTROLS, rate_hz=4.0, count_in_s=0.0)
    assert stepped == [(0.0, "param:Bow Pressure", 0.123456)]  # a parameter is not quantised


def test_initial_control_values_sent_at_render_start() -> None:
    curves = [_curve("a", "step", [[1.5, 0.6]]), _curve("c", points=[[0.0, 1.0], [1.0, 0.0]])]
    events = worker.expand_curves(curves, CONTROLS, rate_hz=4.0, count_in_s=2.0)
    assert events[:2] == [(0.0, "cc11", 76), (0.0, "cc2", 127)]  # each curve's first value, at render time 0
    assert [event for event in events if event[1] == "cc11"] == [(0.0, "cc11", 76)]  # its own breakpoint at 3.5 repeats it
    assert [event[0] for event in events if event[1] == "cc2"] == [0.0, 2.25, 2.5, 2.75, 3.0]
    late = worker.expand_curves([_curve("a", points=[[0.5, 0.2], [1.0, 0.4]])], CONTROLS, rate_hz=4.0, count_in_s=0.0)
    assert late[:2] == [(0.0, "cc11", 25), (0.75, "cc11", 38)]  # then the grid: 0.2 + 0.2 * 0.5 = 0.3, which is 38.1


def test_repeat_suppression_is_per_target_when_two_controls_share_a_controller() -> None:
    controls = {"expression": {"cc": 11}, "bow_pressure": {"cc": 11}}
    curves = [
        _curve("expression", "step", [[0.0, 0.0], [1.0, 0.0]]),
        _curve("bow_pressure", "step", [[0.0, 1.0], [0.5, 1.0]]),
    ]
    events = worker.expand_curves(curves, controls, rate_hz=4.0, count_in_s=0.0)
    assert events == [(0.0, "cc11", 0), (0.0, "cc11", 127), (1.0, "cc11", 0)]  # cc11 held 127 when expression repeats 0


def test_expand_curves_equal_times_jump_to_the_later_point() -> None:
    curve = _curve("a", points=[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [2.0, 1.0]])
    assert worker.expand_curves([curve], CONTROLS, rate_hz=4.0, count_in_s=0.0) == [(0.0, "cc11", 0), (1.0, "cc11", 127)]
    later_wins_at_the_start = _curve("a", points=[[0.0, 0.2], [0.0, 0.8], [1.0, 0.8]])
    assert worker.expand_curves([later_wins_at_the_start], CONTROLS, rate_hz=4.0, count_in_s=0.0) == [(0.0, "cc11", 102)]


def test_expand_curves_refuses_a_name_the_map_lacks() -> None:
    with pytest.raises(worker.EngineError) as caught:
        worker.expand_curves([_curve("a"), _curve("no_such")], CONTROLS, rate_hz=4.0, count_in_s=0.0)
    assert caught.value.code == "unknown_control" and "no_such" in caught.value.detail


def _alternating(count: int) -> list[dict[str, Any]]:
    return [_curve("a", "step", [[index * 0.001, float(index % 2)] for index in range(count)])]


def test_control_event_cap_is_bad_request() -> None:
    cap = worker.MAX_CONTROL_EVENTS
    assert len(worker.expand_curves(_alternating(cap), CONTROLS, rate_hz=100.0, count_in_s=0.0)) == cap
    with pytest.raises(worker.EngineError) as caught:
        worker.expand_curves(_alternating(cap + 1), CONTROLS, rate_hz=100.0, count_in_s=0.0)
    assert caught.value.code == "bad_request"

    # Each of these curves expands to 7001 events: seven fit under the cap and eight do not, so it is the total that is capped.
    curves = [_curve(f"p{i}", points=[[0.0, 0.0], [35.0, 1.0]]) for i in range(8)]
    controls = {f"p{i}": {"param": f"P{i}"} for i in range(8)}
    assert len(worker.expand_curves(curves[:7], controls, rate_hz=200.0, count_in_s=0.0)) == 7 * 7001
    with pytest.raises(worker.EngineError) as caught:
        worker.expand_curves(curves, controls, rate_hz=200.0, count_in_s=0.0)
    assert caught.value.code == "bad_request" and "control events" in caught.value.detail


def test_a_curve_too_long_to_sample_is_bad_request_even_when_every_value_repeats() -> None:
    flat = _curve("a", points=[[0.0, 0.5], [600.0, 0.5]])  # 60000 samples at 100 Hz, one event
    with pytest.raises(worker.EngineError) as caught:
        worker.expand_curves([flat], CONTROLS, rate_hz=100.0, count_in_s=0.0)
    assert caught.value.code == "bad_request" and "samples" in caught.value.detail
    short = _curve("a", points=[[0.0, 0.5], [400.0, 0.5]])
    assert worker.expand_curves([short], CONTROLS, rate_hz=100.0, count_in_s=0.0) == [(0.0, "cc11", 64)]


# --------------------------------------------------------------------------- #
# order_note_events
# --------------------------------------------------------------------------- #
def _note(pitch: int, start_s: float, dur_s: float, *, join: bool = False, vel: int = 80) -> dict[str, Any]:
    return {"pitch": pitch, "start_s": start_s, "dur_s": dur_s, "vel": vel, "join": join}


def _on(pitch: int, vel: int = 80) -> bytes:
    return bytes((0x90, pitch, vel))


def _off(pitch: int) -> bytes:
    return bytes((0x80, pitch, 0))


def test_legato_join_orders_note_on_before_note_off() -> None:
    notes = [_note(60, 0.0, 1.0, join=True), _note(62, 1.0, 1.0)]
    events = worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.0)
    assert events == [(0.0, _on(60)), (1.0, _on(62)), (1.0, _off(60)), (2.0, _off(62))]
    shifted = worker.order_note_events(notes, count_in_s=2.5, legato_overlap_s=0.0)
    assert shifted == [(2.5, _on(60)), (3.5, _on(62)), (3.5, _off(60)), (4.5, _off(62))]
    again = worker.order_note_events([_note(60, 0.0, 1.0, join=True), _note(60, 1.0, 1.0)], count_in_s=0.0, legato_overlap_s=0.0)
    assert again == [(0.0, _on(60)), (1.0, _off(60)), (1.0, _on(60)), (2.0, _off(60))]  # D20: the same pitch is released first


def test_unjoined_touching_notes_order_note_off_first() -> None:
    notes = [_note(60, 0.0, 1.0), _note(62, 1.0, 1.0)]
    assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.0) == [
        (0.0, _on(60)), (1.0, _off(60)), (1.0, _on(62)), (2.0, _off(62)),
    ]
    repeated = [_note(60, 0.0, 0.5), _note(60, 0.5, 0.5)]
    assert worker.order_note_events(repeated, count_in_s=0.0, legato_overlap_s=0.03) == [
        (0.0, _on(60)), (0.5, _off(60)), (0.5, _on(60)), (1.0, _off(60)),
    ]  # a struck-again note is released first, and the overlap does not touch an unjoined note
    # 0.1 + 0.2 is not 0.3 in floating point; the notes still share an instant
    sums = [_note(60, 0.0, 0.1), _note(62, 0.1, 0.2), _note(64, 0.3, 0.1)]
    ordered = worker.order_note_events(sums, count_in_s=0.0, legato_overlap_s=0.0)
    assert ordered[3:5] == [(0.3, _off(62)), (0.3, _on(64))]


def test_legato_overlap_delays_only_joined_note_offs() -> None:
    notes = [_note(60, 0.0, 1.0, join=True), _note(62, 1.0, 1.0), _note(64, 2.0, 1.0)]
    events = worker.order_note_events(notes, count_in_s=1.0, legato_overlap_s=0.03)
    assert events == [
        (1.0, _on(60)), (2.0, _on(62)), (2.03, _off(60)), (3.0, _off(62)), (3.0, _on(64)), (4.0, _off(64)),
    ]
    assert worker.order_note_events(notes, count_in_s=1.0, legato_overlap_s=0.0)[2] == (2.0, _off(60))


def test_same_pitch_join_orders_note_off_first_without_overlap() -> None:
    notes = [_note(62, 0.0, 1.0, join=True), _note(62, 1.0, 1.0)]
    for overlap in (0.0, 0.03):
        assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=overlap) == [
            (0.0, _on(62)), (1.0, _off(62)), (1.0, _on(62)), (2.0, _off(62)),
        ]  # the instrument would end the second note at the first note-off, so the join is ignored for the same pitch
    early = [_note(62, 0.0, 0.99, join=True), _note(62, 1.0, 1.0)]  # the overlap would carry the note-off past the onset
    assert worker.order_note_events(early, count_in_s=0.0, legato_overlap_s=0.03)[1:3] == [(1.0, _off(62)), (1.0, _on(62))]


def test_same_pitch_overlap_clamps_note_off_to_next_onset() -> None:
    notes = [_note(62, 0.0, 2.0), _note(62, 1.0, 1.0)]
    assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.0) == [
        (0.0, _on(62)), (1.0, _off(62)), (1.0, _on(62)), (2.0, _off(62)),
    ]
    assert worker.order_note_events(list(reversed(notes)), count_in_s=0.0, legato_overlap_s=0.0) == [
        (0.0, _on(62)), (1.0, _off(62)), (1.0, _on(62)), (2.0, _off(62)),
    ]  # the successor is the next onset of the pitch, not the next note in the list


def test_different_pitch_join_unchanged_by_same_pitch_rule() -> None:
    notes = [_note(60, 0.0, 1.0, join=True), _note(62, 1.0, 1.0), _note(60, 3.0, 1.0)]
    assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.03) == [
        (0.0, _on(60)), (1.0, _on(62)), (1.03, _off(60)), (2.0, _off(62)), (3.0, _on(60)), (4.0, _off(60)),
    ]


def test_onsets_that_differ_by_less_than_the_rounding_step_keep_the_earlier_note_first() -> None:
    first, second = _note(62, 0.0, 1.0), _note(62, 4e-7, 1.0)  # distinct inputs whose rounded onsets are equal
    expected = [(0.0, _on(62)), (0.0, _off(62)), (0.0, _on(62)), (1.0, _off(62))]
    for notes in ([first, second], [second, first]):
        assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.0) == expected
    unsorted = [_note(62, 1.0, 1.0), first, _note(62, 4e-7, 2.0)]
    assert worker.order_note_events(unsorted, count_in_s=0.0, legato_overlap_s=0.0) == [
        (0.0, _on(62)), (0.0, _off(62)), (0.0, _on(62)), (1.0, _off(62)), (1.0, _on(62)), (2.0, _off(62)),
    ]  # the first off ends the note it follows; the clamped second note ends where the third begins


def test_a_note_too_short_to_round_apart_is_still_released_after_its_own_note_on() -> None:
    assert worker.order_note_events([_note(60, 0.0, 1e-8)], count_in_s=0.0, legato_overlap_s=0.0) == [
        (0.0, _on(60)), (0.0, _off(60)),
    ]


def test_a_count_in_does_not_merge_two_onsets_that_differ_by_one_float_step() -> None:
    first, second = _note(62, 0.3, 2.0), _note(62, 0.30000000000000004, 2.0)  # 2.0 plus either is 2.3 once added
    expected = [(2.3, _on(62)), (2.3, _off(62)), (2.3, _on(62)), (4.3, _off(62))]
    for notes in ([first, second], [second, first]):
        assert worker.order_note_events(notes, count_in_s=2.0, legato_overlap_s=0.0) == expected


def test_note_offs_that_share_an_instant_keep_the_input_order_even_when_the_notes_started_apart() -> None:
    for join, overlap, end in ((False, 0.0, 2.0), (True, 0.03, 2.03)):
        notes = [_note(64, 1.0, 1.0, join=join), _note(62, 0.0, 2.0, join=join)]  # released together, started a second apart
        assert worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=overlap) == [
            (0.0, _on(62)), (1.0, _on(64)), (end, _off(64)), (end, _off(62)),
        ]


def test_note_events_carry_the_velocity_and_come_out_in_time_order() -> None:
    notes = [_note(64, 1.0, 0.5, vel=33), _note(62, 0.0, 0.5, vel=99)]
    events = worker.order_note_events(notes, count_in_s=0.0, legato_overlap_s=0.0)
    assert events == [(0.0, _on(62, 99)), (0.5, _off(62)), (1.0, _on(64, 33)), (1.5, _off(64))]
    assert [at for at, _ in events] == sorted(at for at, _ in events)


# --------------------------------------------------------------------------- #
# resolve_instrument_path and setup_sha256 (M6a; section 6, D22)
# --------------------------------------------------------------------------- #
def test_resolve_instrument_path_inner_dll_rule(tmp_path: Path) -> None:
    bundle = os.path.join("VST3", "SWAM Violin 3.vst3")
    inner = os.path.join(bundle, "Contents", "x86_64-win", "SWAM Violin 3.vst3")
    plain = os.path.join("VST3", "Plain.vst3")
    loud = os.path.join("VST3", "LOUD.VST3")
    dll = os.path.join("VST3", "SWAM.dll")
    folder = os.path.join("VST3", "SWAM Violin 3")  # a directory that is not a .vst3 bundle
    folder_inner = os.path.join(folder, "Contents", "x86_64-win", "SWAM Violin 3.vst3")

    def tree(*files: str, dirs: tuple[str, ...] = ()) -> dict[str, Any]:
        return {"isfile": files.__contains__, "isdir": dirs.__contains__}

    def refused(path: str, **fs: Any) -> None:
        with pytest.raises(worker.HostConfigError) as caught:
            worker.resolve_instrument_path(path, **fs)
        assert caught.value.key == "instrument_path" and str(caught.value) == NOT_A_VST3

    said = io.StringIO()
    assert worker.resolve_instrument_path(plain, log=said, **tree(plain)) == plain  # a .vst3 file is kept as it is
    assert worker.resolve_instrument_path(loud, log=said, **tree(loud)) == loud  # whatever its case
    assert worker.resolve_instrument_path(inner, log=said, **tree(inner, dirs=(bundle,))) == inner
    assert said.getvalue() == ""  # and nothing is said about it
    assert worker.resolve_instrument_path(bundle, log=said, **tree(inner, dirs=(bundle,))) == inner  # a bundle with its inner file
    lines = said.getvalue().splitlines()
    assert len(lines) == 1 and bundle in lines[0] and inner in lines[0]  # one line says so
    closed = bundle + os.sep  # a pasted trailing separator
    assert worker.resolve_instrument_path(closed, log=said, **tree(inner, dirs=(closed,))) == inner
    refused(bundle, **tree(dirs=(bundle,)))  # a bundle without its inner file
    refused(bundle, **tree())  # nothing there at all
    refused(bundle, **tree(inner))  # the inner file, but the path is not a directory (the rule names a bundle directory)
    refused(dll, **tree(dll))  # a file that is not a .vst3
    refused(folder, **tree(folder_inner, dirs=(folder,)))  # a directory that is not a bundle
    real = tmp_path / "Real.vst3"  # and the defaults are os.path's own
    real_inner = real / "Contents" / "x86_64-win" / "Real.vst3"
    real_inner.parent.mkdir(parents=True)
    real_inner.write_bytes(b"")
    assert worker.resolve_instrument_path(str(real), log=said) == str(real_inner)
    assert worker.resolve_instrument_path(str(real_inner), log=said) == str(real_inner)
    refused(str(tmp_path))
    refused(str(real_inner.parent))


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def test_setup_sha256_covers_state_and_parameters() -> None:
    state = hashlib.sha256(b"a saved state").hexdigest()
    other = hashlib.sha256(b"another state").hexdigest()
    assert worker.setup_sha256(None, {}) is None  # neither a state file nor an override: nothing to name
    assert worker.setup_sha256(state, {}) == _digest('{"parameters":{},"state":"' + state + '"}')
    assert worker.setup_sha256(None, {"rosin": 0.8, "Bow Noise": 0.25}) == _digest(
        '{"parameters":{"Bow Noise":0.25,"rosin":0.8},"state":null}',
    )  # sorted keys at both levels, no spaces
    both = worker.setup_sha256(state, {"rosin": 0.8})
    assert both == _digest('{"parameters":{"rosin":0.8},"state":"' + state + '"}')
    assert re.fullmatch(r"[0-9a-f]{64}", both or "")  # what the client accepts as a digest
    moved = {
        both, worker.setup_sha256(state, {"rosin": 0.81}), worker.setup_sha256(state, {"Rosin": 0.8}),
        worker.setup_sha256(None, {"rosin": 0.8}), worker.setup_sha256(other, {"rosin": 0.8}), worker.setup_sha256(state, {}),
    }
    assert len(moved) == 6  # the state, a name and a value each change the hash, and so does dropping either part
    assert worker.setup_sha256(None, {"b": 1, "a": 0.5}) == worker.setup_sha256(None, {"a": 0.5, "b": 1.0})  # order and int do not
    assert worker.setup_sha256(None, {"caf\u00e9": 0.5}) == _digest('{"parameters":{"caf\\u00e9":0.5},"state":null}')  # ASCII only
    with pytest.raises(ValueError):
        worker.setup_sha256(None, {"rosin": float("nan")})


# --------------------------------------------------------------------------- #
# plan_render (M6a; D14, D21)
# --------------------------------------------------------------------------- #
CC123 = b"\xb0\x7b\x00"  # all notes off: controller 123, value 0, channel 1
RATE = 44100
PLAN_OPTIONS: dict[str, Any] = {"total_s": 1.0, "sample_rate": RATE, "chunk_s": 1.0, "param_block_s": 0.01}


def _cc(controller: int, value: int) -> bytes:
    return bytes((0xB0, controller, value))


def _plan(notes: list[Any], controls: list[Any], total_s: float, **changes: Any) -> list[Any]:
    return worker.plan_render(notes, controls, **{**PLAN_OPTIONS, "total_s": total_s, **changes})


def _messages(plan: list[Any]) -> list[bytes]:
    return [message for chunk in plan for message, _ in chunk.midi]


def test_render_plan_starts_with_all_notes_off() -> None:
    assert worker.ALL_NOTES_OFF == CC123
    notes = [(0.0, _on(69)), (1.5, _off(69))]
    controls = [(0.0, "cc11", 64), (0.0, "cc1/33", 8192), (0.0, "param:Bow Pressure", 0.5), (0.5, "cc11", 90)]
    plan = _plan(notes, controls, 2.0)
    assert plan[0].midi == (
        (CC123, 0.0), (_cc(11, 64), 0.0), (_cc(1, 64), 0.0), (_cc(33, 0), 0.0), (_on(69), 0.0),
    )  # all notes off, then the first control values, then the note-on, all at 0.0
    assert plan[0].params == (("Bow Pressure", 0.5),)
    assert _messages(plan).count(CC123) == 1  # once, not at every block
    assert all(chunk.midi[:1] != ((CC123, 0.0),) for chunk in plan[1:])
    assert _plan(notes, controls[:2] + controls[3:], 2.0)[0].midi[0] == (CC123, 0.0)  # in blocks of a second as well
    assert _plan([], [], 0.5)[0].midi == ((CC123, 0.0),)  # and for a phrase with nothing in it


def test_render_plan_param_writes_land_on_block_boundaries() -> None:
    assert (worker.PARAM_BLOCK_S, worker.RENDER_CHUNK_S) == (0.01, 1.0)
    block = round(worker.PARAM_BLOCK_S * RATE)
    ramps = [_curve("p", points=[[0.0, 0.0], [0.5, 1.0]]), _curve("a", points=[[0.0, 0.0], [0.5, 1.0]])]
    grid = worker.expand_curves(ramps, CONTROLS, rate_hz=100.0, count_in_s=0.0)
    controls = sorted(  # two between boundaries, either side of the middle of the block at 0.23 s
        [*grid, (0.2345, "param:Bow Pressure", 0.31), (0.2365, "param:Bow Pressure", 0.77)], key=lambda event: event[0],
    )
    plan = _plan([(0.0, _on(69)), (0.5, _off(69))], controls, 0.75, chunk_s=worker.RENDER_CHUNK_S)
    assert [chunk.start_sample for chunk in plan] == [index * block for index in range(len(plan))]
    assert all(chunk.n_samples == block for chunk in plan[:-1]) and 0 < plan[-1].n_samples <= block
    written = {at: value for at, target, value in grid if target.startswith("param:")}
    for at, value in written.items():  # each write is made before the block that holds its time, and only there
        holders = [index for index, chunk in enumerate(plan) if ("Bow Pressure", value) in chunk.params]
        assert len(holders) == 1, at
        start = plan[holders[0]].start_sample / RATE
        assert start <= at < start + block / RATE
    assert plan[31].params == (("Bow Pressure", written[0.31]),)  # 0.31 s is a boundary: the write lands exactly on it
    assert plan[23].params == (("Bow Pressure", written[0.23]), ("Bow Pressure", 0.31), ("Bow Pressure", 0.77))  # both wait for 0.23 s
    assert all(isinstance(message, bytes) for chunk in plan for message, _ in chunk.midi)  # a controller is MIDI, not a write
    assert [chunk.n_samples for chunk in _plan([(0.0, _on(69))], [(0.0, "cc11", 5)], 2.5)] == [RATE, RATE, RATE // 2]


@pytest.mark.parametrize(
    ("total_s", "rate", "chunk_s"),
    [(2.5, 44100, 1.0), (1.0, 44100, 1.0), (3.0000123, 44100, 1.0), (0.3, 48000, 0.1), (0.7, 22050, 0.25), (1.0, 8000, 0.0001),
     (0.004, 44100, 1.0), (7.77, 48000, 0.01), (0.001, 8000, 0.00001)],  # the last: a block that rounds to no sample is one sample
)
def test_render_plan_chunks_cover_total_samples_exactly(total_s: float, rate: int, chunk_s: float) -> None:
    total = round(total_s * rate)
    for controls, block_s in (([], chunk_s), ([(0.0, "param:x", 0.5)], worker.PARAM_BLOCK_S)):  # a parameter forces its block
        size = max(1, round(block_s * rate))
        plan = worker.plan_render([], controls, total_s=total_s, sample_rate=rate, chunk_s=chunk_s, param_block_s=worker.PARAM_BLOCK_S)
        assert sum(chunk.n_samples for chunk in plan) == total
        position = 0
        for chunk in plan:
            assert chunk.start_sample == position and chunk.n_samples >= 1  # no gap, no overlap, no empty chunk
            position += chunk.n_samples
        assert all(chunk.n_samples == size for chunk in plan[:-1]) and plan[-1].n_samples <= size  # only the last is shorter
        assert len(plan) == -(-total // size)


def test_render_plan_of_an_empty_phrase_is_silence_after_all_notes_off() -> None:
    plan = _plan([], [], 2.5)  # 2.5 s is not a multiple of the 1-s chunk: the last one is shorter
    assert [(chunk.start_sample, chunk.n_samples) for chunk in plan] == [(0, RATE), (RATE, RATE), (2 * RATE, RATE // 2)]
    assert plan[0].midi == ((CC123, 0.0),) and all(chunk.params == () for chunk in plan)
    assert all(chunk.midi == () for chunk in plan[1:])
    assert _plan([], [], 0.0) == [] and _plan([], [], 0.00001) == []  # a render of no samples has no chunk


def test_render_plan_midi_times_relative_to_chunk_start() -> None:
    notes = [(0.0, _on(60)), (0.2, _off(60)), (1.25, _on(62)), (2.5, _off(62))]
    controls = [(0.75, "cc11", 10), (1.0, "cc11", 20), (2.0, "cc1/33", 129), (2.0, "cc11", 30)]
    plan = _plan(notes, controls, 3.0)
    assert [chunk.start_sample for chunk in plan] == [0, RATE, 2 * RATE]
    assert plan[0].midi == ((CC123, 0.0), (_on(60), 0.0), (_off(60), 0.2), (_cc(11, 10), 0.75))
    assert plan[1].midi == ((_cc(11, 20), 0.0), (_on(62), 0.25))
    assert plan[2].midi == ((_cc(1, 1), 0.0), (_cc(33, 1), 0.0), (_cc(11, 30), 0.0), (_off(62), 0.5))


def test_render_plan_splits_14_bit_into_msb_then_lsb() -> None:
    controls = [(0.5, "cc1/33", 12345), (0.5, "cc2/34", 16383), (0.75, "cc1/33", 128), (0.75, "cc11", 100), (0.9, "cc1/33", 127)]
    assert _plan([], controls, 1.0)[0].midi[1:] == (
        (_cc(1, 96), 0.5), (_cc(33, 57), 0.5),  # 12345 = 96 * 128 + 57: the MSB's message, then the LSB's, at one instant
        (_cc(2, 127), 0.5), (_cc(34, 127), 0.5),
        (_cc(1, 1), 0.75), (_cc(33, 0), 0.75), (_cc(11, 100), 0.75),  # a 7-bit event stays one message
        (_cc(1, 0), 0.9), (_cc(33, 127), 0.9),
    )


def test_render_plan_events_on_a_chunk_boundary_belong_to_the_chunk_they_start_in() -> None:
    notes = [(0.999999, _on(60)), (1.0, _off(60)), (1.0, _on(62)), (1.000001, _off(62))]
    plan = _plan(notes, [(1.0, "cc11", 7)], 2.0)
    assert plan[0].midi == ((CC123, 0.0), (_on(60), 0.999999))  # 0.999999 s is the last microsecond of the first chunk
    assert plan[1].midi[:3] == ((_cc(11, 7), 0.0), (_off(60), 0.0), (_on(62), 0.0))  # a control precedes the notes at an instant
    assert plan[1].midi[3] == (_off(62), pytest.approx(0.000001, abs=1e-9)) and len(plan[1].midi) == 4
    writes = [(0.0, "param:x", 0.1), (0.029999, "param:x", 0.2), (0.03, "param:x", 0.3), (0.030001, "param:x", 0.4)]
    plan = _plan([], writes, 0.05)  # the block at 0.03 s begins with the write at 0.03 s
    assert [chunk.params for chunk in plan[:4]] == [(("x", 0.1),), (), (("x", 0.2),), (("x", 0.3), ("x", 0.4))]


def _generated(seed: int) -> tuple[list[tuple[float, bytes]], list[tuple[float, str, int | float]], dict[str, Any]]:
    """A seeded phrase run through the worker's own ``order_note_events`` and ``expand_curves``, and the plan's options."""
    rng = random.Random(seed)
    notes = [
        _note(rng.randint(55, 100), round(rng.uniform(0.0, 4.0), 3), round(rng.uniform(0.05, 1.5), 3),
              join=rng.random() < 0.3, vel=rng.randint(1, 127))
        for _ in range(rng.randint(1, 8))
    ]
    count_in = rng.choice([0.0, 0.5, 2.0])
    note_events = worker.order_note_events(notes, count_in_s=count_in, legato_overlap_s=rng.choice([0.0, 0.02]))
    curves = []
    for name in rng.sample(sorted(CONTROLS), rng.randint(0, len(CONTROLS))):
        times = sorted(round(rng.uniform(0.0, 4.0), 3) for _ in range(rng.randint(1, 5)))
        curves.append(_curve(name, rng.choice(["linear", "step"]), [[at, round(rng.random(), 3)] for at in times]))
    control_events = worker.expand_curves(curves, CONTROLS, rate_hz=rng.choice([25.0, 50.0, 100.0]), count_in_s=count_in)
    last = max([at for at, _ in note_events] + [at for at, _, _ in control_events])
    options = {
        "total_s": round(last + rng.uniform(0.001, 1.0), 4), "sample_rate": rng.choice([22050, 44100, 48000]),
        "chunk_s": rng.choice([0.25, 0.5, 1.0]), "param_block_s": rng.choice([0.01, 0.02]),
    }
    return note_events, control_events, options


def _cc_messages(target: str, value: int) -> list[bytes]:  # written apart from the worker's: // and % where it shifts and masks
    numbers = [int(part) for part in target[2:].split("/")]
    if len(numbers) == 1:
        return [_cc(numbers[0], value)]
    return [_cc(numbers[0], value // 128), _cc(numbers[1], value % 128)]


def test_render_plan_differential_against_a_window_oracle() -> None:
    seen = {"parameters": 0, "plain": 0, "pairs": 0, "on_a_boundary": 0}
    for seed in range(24):
        notes, controls, options = _generated(seed)
        rate = options["sample_rate"]
        inputs = (list(notes), list(controls))
        plan = worker.plan_render(notes, controls, **options)
        assert (notes, controls) == inputs and plan == worker.plan_render(notes, controls, **options), seed  # pure, deterministic
        assert sum(chunk.n_samples for chunk in plan) == round(options["total_s"] * rate), seed
        flat = sorted(  # every message in the order it must go: by time, a control before a note, then as given
            [(at, 0, (place, part), message)
             for place, (at, target, value) in enumerate(controls) if not target.startswith("param:")
             for part, message in enumerate(_cc_messages(target, value))]
            + [(at, 1, (place, 0), message) for place, (at, message) in enumerate(notes)],
        )
        writes = [(at, target[len("param:"):], float(value)) for at, target, value in controls if target.startswith("param:")]
        flat_times, write_times = [item[0] for item in flat], [item[0] for item in writes]
        for index, chunk in enumerate(plan):
            low, high = chunk.start_sample / rate, (chunk.start_sample + chunk.n_samples) / rate
            window = flat[bisect.bisect_left(flat_times, low):bisect.bisect_left(flat_times, high)]
            expected = ([(CC123, 0.0)] if index == 0 else []) + [(message, at - low) for at, _, _, message in window]
            held = writes[bisect.bisect_left(write_times, low):bisect.bisect_left(write_times, high)]
            assert (chunk.midi, chunk.params) == (tuple(expected), tuple((name, value) for _, name, value in held)), (seed, index)
        shifted = [(message, round(at + chunk.start_sample / rate, 6)) for chunk in plan for message, at in chunk.midi][1:]
        assert shifted == [(message, at) for at, _, _, message in flat], seed  # the plan loses and invents nothing but the first CC123
        seen["parameters" if writes else "plain"] += 1
        seen["pairs"] += any("/" in target for _, target, _ in controls)
        boundaries = {chunk.start_sample / rate for chunk in plan}
        seen["on_a_boundary"] += sum(at in boundaries for at in flat_times + write_times)
    assert seen["parameters"] >= 5 and seen["plain"] >= 5 and seen["pairs"] >= 5 and seen["on_a_boundary"] > 0, seen  # the premise


def test_render_plan_has_no_nan_or_negative_time_anywhere() -> None:
    awkward = sorted([0.1 + 0.2, 0.3, 0.7, 1 / 3, 2 / 3, 0.1 * 3, 1.1 - 0.1, 0.03, 0.07])  # off the microsecond grid, or on a boundary
    plans = [(_plan([(at, _on(60 + place)) for place, at in enumerate(awkward)], [], 2.0, chunk_s=chunk_s), RATE) for chunk_s in (0.1, 0.25, 1.0)]
    plans.append((_plan([(at, _on(60)) for at in awkward], [(at, "param:x", 0.5) for at in awkward], 2.0), RATE))
    for seed in range(24):
        notes, controls, options = _generated(seed)
        plans.append((worker.plan_render(notes, controls, **options), options["sample_rate"]))
    for plan, rate in plans:
        for chunk in plan:
            assert all(math.isfinite(at) and 0.0 <= at <= chunk.n_samples / rate + 1e-9 for _, at in chunk.midi), chunk.start_sample


REFUSED_PLANS = [
    pytest.param([(1.0, _on(69))], [], {"total_s": 1.0}, "after the end", id="note-at-the-end"),
    pytest.param([(1.5, _on(69))], [], {"total_s": 1.0}, "after the end", id="note-after-the-end"),
    pytest.param([(0.75, _on(69))], [], {"total_s": 0.5}, "after the end", id="note-after-the-end-of-a-short-last-chunk"),
    pytest.param([], [(0.75, "cc11", 1)], {"total_s": 0.5}, "after the end", id="control-after-the-end-of-a-short-last-chunk"),
    pytest.param([], [(2.0, "cc11", 1)], {"total_s": 1.0}, "after the end", id="control-after-the-end"),
    pytest.param([], [(2.0, "param:x", 0.5)], {"total_s": 1.0}, "after the end", id="parameter-after-the-end"),
    pytest.param([(0.0, _on(69))], [], {"total_s": 0.0}, "after the end", id="event-in-a-render-of-no-samples"),
    pytest.param([(-0.1, _on(69))], [], {}, "event time", id="negative-time"),
    pytest.param([], [(float("nan"), "cc11", 1)], {}, "event time", id="nan-time"),
    pytest.param([(float("inf"), _on(69))], [], {}, "event time", id="infinite-time"),
    pytest.param([(0.5, _on(69)), (0.25, _off(69))], [], {}, "event time", id="notes-out-of-order"),
    pytest.param([], [(0.5, "cc11", 1), (0.25, "cc11", 2)], {}, "event time", id="controls-out-of-order"),
    pytest.param([], [(0.0, "volume", 5)], {}, "control target", id="unknown-target"),
    pytest.param([], [(0.0, "cc200", 5)], {}, "cannot carry", id="controller-above-127"),
    pytest.param([], [(0.0, "cc1/160", 5)], {}, "cannot carry", id="lsb-controller-above-127"),
    pytest.param([], [(0.0, "cc11", 128)], {}, "cannot carry", id="7-bit-value-above-127"),
    pytest.param([], [(0.0, "cc1/33", 16384)], {}, "cannot carry", id="14-bit-value-above-16383"),
    pytest.param([], [(0.0, "cc11", -1)], {}, "cannot carry", id="negative-value"),
    pytest.param([], [(0.0, "cc11", True)], {}, "cannot carry", id="bool-value"),
    pytest.param([], [(0.0, "cc11", 5.0)], {}, "cannot carry", id="float-value-for-a-controller"),
    pytest.param([], [(0.0, "param:x", float("nan"))], {}, "cannot carry", id="parameter-nan"),
    pytest.param([], [(0.0, "param:x", True)], {}, "cannot carry", id="parameter-bool"),
    pytest.param([(0.0, "90 45 50")], [], {}, "must be bytes", id="note-message-text"),
    pytest.param([(0.0, b"")], [], {}, "must be bytes", id="note-message-empty"),
    pytest.param([], [], {"total_s": -1.0}, "total_s", id="negative-total"),
    pytest.param([], [], {"total_s": float("nan")}, "total_s", id="nan-total"),
    pytest.param([], [], {"sample_rate": 0}, "sample_rate", id="zero-rate"),
    pytest.param([], [], {"sample_rate": True}, "sample_rate", id="bool-rate"),
    pytest.param([], [], {"chunk_s": 0}, "chunk_s", id="zero-chunk"),
    pytest.param([], [], {"chunk_s": float("inf")}, "chunk_s", id="infinite-chunk"),
    pytest.param([], [], {"param_block_s": -0.01}, "param_block_s", id="negative-param-block"),
]


@pytest.mark.parametrize(("notes", "controls", "changes", "fragment"), REFUSED_PLANS)
def test_render_plan_refuses_what_it_cannot_place(notes: list[Any], controls: list[Any], changes: dict[str, Any], fragment: str) -> None:
    with pytest.raises(ValueError) as caught:
        worker.plan_render(notes, controls, **{**PLAN_OPTIONS, **changes})
    assert fragment in str(caught.value)


# --------------------------------------------------------------------------- #
# What the worker may import, and what it copies
# --------------------------------------------------------------------------- #
def _import_roots(tree: ast.AST) -> tuple[list[str], list[str]]:
    """The root module of every import, and of those that run at module level (outside any function)."""
    everywhere: list[str] = []
    at_module_level: list[str] = []

    def visit(node: ast.AST, in_function: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Import):
                roots = [alias.name.split(".")[0] for alias in child.names]
            elif isinstance(child, ast.ImportFrom):
                roots = ["." * child.level + (child.module or "")] if child.level else [(child.module or "").split(".")[0]]
            else:
                visit(child, in_function or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))
                continue
            everywhere.extend(roots)
            if not in_function:
                at_module_level.extend(roots)

    visit(tree, False)
    return everywhere, at_module_level


def test_worker_imports_no_probos_and_only_stdlib_at_module_level() -> None:
    assert _import_roots(ast.parse("import a\nif x:\n    import b\ndef f():\n    from c import d\n")) == (
        ["a", "b", "c"], ["a", "b"],
    )  # the walk sees nested imports and tells a function's apart
    everywhere, module_level = _import_roots(ast.parse(WORKER_PATH.read_text(encoding="utf-8")))
    assert "argparse" in module_level, "the walk found no imports in the worker"
    assert "probos" not in everywhere
    assert [root for root in module_level if root not in sys.stdlib_module_names] == []


def _is_self_state(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == "_state" and isinstance(node.value, ast.Name) and node.value.id == "self"


def _call_sites(tree: ast.AST) -> list[tuple[str, str, bool]]:
    """``(attribute called, enclosing function, lexically inside a "with self._state" block)`` for every method call."""
    sites: list[tuple[str, str, bool]] = []

    def visit(node: ast.AST, function: str, locked: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(child, child.name, False)  # a nested function runs later, outside the block that defines it
                continue
            if isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                sites.append((child.func.attr, function, locked))
            held = isinstance(child, ast.With) and any(_is_self_state(item.context_expr) for item in child.items)
            visit(child, function, locked or held)

    visit(tree, "", False)
    return sites


def test_one_writer_thread_writes_the_pipe_and_every_reply_is_queued_inside_its_critical_section() -> None:
    probe = "class C:\n    def f(self):\n        with self._state:\n            self.g()\n        self.g()\n"
    assert _call_sites(ast.parse(probe)) == [("g", "f", True), ("g", "f", False)]  # the walk tells inside from outside
    source = WORKER_PATH.read_text(encoding="utf-8")
    sites = _call_sites(ast.parse(source))
    # M6b: the engine's output step has one more write call, the audio stream's blocks in _write_blocks; it never touches the protocol pipe
    assert [site for site in sites if site[0] == "write" and site[1] == "_write_blocks"] == [("write", "_write_blocks", False)]
    assert [site for site in sites if site[0] == "write" and site[1] != "_write_blocks"] == [("write", "_write_all", False)]  # one pipe write
    assert {function for name, function, _ in sites if name == "_write_all"} == {"_write_loop"}
    assert not [site for site in sites if site[0] == "_write_all" and site[2]]  # nothing writes while the lock is held
    emits = [site for site in sites if site[0] == "_emit"]
    assert {function for _, function, _ in emits} >= {"_reply", "_serve_op", "_run_job", "_stop", "_shutdown"}
    assert all(locked for _, _, locked in emits), emits  # every reply is queued in the critical section that decides it
    assert "_write_lock" not in source


def test_protocol_constants_equal_expressive_protocol() -> None:
    pinned = {
        protocol_module: {
            "PROTOCOL_VERSION": "PROTOCOL_VERSION",
            "OPS": "OPS",
            "ERROR_CODES": "ERROR_CODES",
            "CURVE_INTERPS": "CURVE_INTERPS",
            "MAX_CURVE_POINTS": "MAX_CURVE_POINTS",
            "MAX_PHRASE_CURVE_POINTS": "MAX_PHRASE_CURVE_POINTS",
            "MAX_CURVES": "MAX_CURVES",
            "MAX_CONTROL_EVENTS": "MAX_CONTROL_EVENTS",
            "EXIT_CANNOT_START": "EXIT_CANNOT_START",
            "EXIT_UNREADABLE_LINE": "EXIT_UNREADABLE_LINE",
            "EXIT_BAD_VERSION": "EXIT_BAD_VERSION",
            "DETAIL_MAX_CHARS": "_DETAIL_MAX_CHARS",
            "INSTRUMENT_MAX_CHARS": "_INSTRUMENT_MAX_CHARS",
            "MAX_NAMES": "_MAX_NAMES",
        },
        phrase_module: {
            "MAX_NOTES": "MAX_NOTES",
            "TEMPO_MIN": "TEMPO_MIN",
            "TEMPO_MAX": "TEMPO_MAX",
            "COUNT_IN_MAX": "COUNT_IN_MAX",
        },
    }
    mismatches = [
        f"{ours} = {getattr(worker, ours)!r}, {module.__name__}.{theirs} = {getattr(module, theirs)!r}"
        for module, names in pinned.items()
        for ours, theirs in names.items()
        if getattr(worker, ours) != getattr(module, theirs)
    ]
    assert mismatches == []
    assert tuple(worker._OP_FIELDS) == worker.OPS  # every op has its field list
    assert worker.PEAK_FLOOR_DBFS < protocol_module.SILENT_DBFS  # digital silence still reads as silent


def test_the_loops_public_surface_is_unchanged() -> None:
    assert list(inspect.signature(worker.serve).parameters) == ["engine", "stdin", "stdout", "log"]
    main = inspect.signature(worker.main).parameters
    assert list(main) == ["argv", "engine_factory"] and main["engine_factory"].kind is inspect.Parameter.KEYWORD_ONLY
    assert (worker.STOP_JOIN_S, worker.MAX_PENDING_REPLIES) == (2.0, 64)


# --------------------------------------------------------------------------- #
# The pedalboard engine (M6b; D5, D6, D16, D17, D21, D22, D23): the collaborators it is handed
# --------------------------------------------------------------------------- #
class _Sealed:
    """A stub that refuses every attribute read once sealed: ``describe`` must not touch the plug-in after start-up."""

    _sealed = False

    def __getattribute__(self, name: str) -> Any:
        if object.__getattribute__(self, "_sealed"):
            raise AssertionError(f"{type(self).__name__}.{name} was read after start-up")
        return object.__getattribute__(self, name)


class _Param(_Sealed):
    """A plug-in parameter. ``snap`` is what the plug-in keeps of a value written to it (a stepped parameter rounds it)."""

    def __init__(self, name: str, log: list[tuple[Any, ...]], value: float = 0.5, snap: Callable[[float], float] | None = None) -> None:
        self.name, self.log, self.value = name, log, value
        self.snap = snap or (lambda raw: raw)

    @property
    def raw_value(self) -> float:
        self.log.append(("get", self.name))
        return self.value

    @raw_value.setter
    def raw_value(self, raw: float) -> None:
        self.log.append(("set", self.name, raw))
        self.value = self.snap(raw)

    @property
    def string_value(self) -> str:
        return f"{self.value:.2f}"


class _Call(NamedTuple):
    index: int  # the plug-in's own count of render calls: the warm-up is 0
    reset: bool
    midi: list[tuple[bytes, float]]
    duration: float
    rate: float
    channels: int
    samples: int  # what pedalboard returns for ``duration``: it truncates ``duration * rate``


def _silence(call: _Call) -> Any:
    return np.zeros((2, call.samples), dtype=np.float32)


def _steady(amplitude: float) -> Callable[[_Call], Any]:
    return lambda call: np.full((2, call.samples), amplitude, dtype=np.float32)


class _Plugin(_Sealed):
    """Stands in for a pedalboard instrument plug-in. ``log`` holds, in order, every state assignment, parameter read and write and
    render the engine makes; ``calls`` holds the renders."""

    def __init__(
        self, log: list[tuple[Any, ...]], *, signal: Callable[[_Call], Any] = _silence, instrument: bool = True,
        snaps: dict[str, Callable[[float], float]] | None = None, name: str = "Stub Violin",
    ) -> None:
        self.log, self.signal, self.is_instrument, self.name, self.version = log, signal, instrument, name, "1.2.3"
        self.calls: list[_Call] = []
        snaps = snaps or {}
        self.parameters = {
            label: _Param(label, log, 0.1 * index, snaps.get(label)) for index, label in enumerate(("rosin", "bow_pressure", "reverb_mix"))
        }

    def seal(self) -> None:
        for parameter in self.parameters.values():
            object.__setattr__(parameter, "_sealed", True)
        object.__setattr__(self, "_sealed", True)

    @property
    def raw_state(self) -> bytes:
        raise AssertionError("the engine only assigns the state")

    @raw_state.setter
    def raw_state(self, data: bytes) -> None:
        self.log.append(("state", data))

    def __call__(
        self, midi: list[tuple[bytes, float]], duration: float, sample_rate: float, num_channels: int = 2, buffer_size: int = 8192,
        reset: bool = True,
    ) -> Any:
        call = _Call(len(self.calls), reset, list(midi), duration, sample_rate, num_channels, int(duration * sample_rate))
        self.calls.append(call)
        self.log.append(("render", reset))
        return self.signal(call)


class _PortAudioError(Exception):
    """``sounddevice.PortAudioError``: ``args`` are the message, the PortAudio error code and, for a host error, (host, code, text)."""

    def __str__(self) -> str:
        return f"{self.args[0]} [PaErrorCode {self.args[1]}]" if len(self.args) > 1 else str(self.args[0])


DEVICES = [
    {"name": "Analog (3+4) (RME Babyface Pro)", "hostapi": 0, "max_input_channels": 0, "max_output_channels": 2, "default_samplerate": 44100.0},
    {"name": "Analog (3+4) (RME Babyface Pro)", "hostapi": 1, "max_input_channels": 2, "max_output_channels": 0, "default_samplerate": 44100.0},
    {"name": "Analog (3+4) (RME Babyface Pro)", "hostapi": 1, "max_input_channels": 0, "max_output_channels": 4, "default_samplerate": 44100.0},
    {"name": "Speakers (Realtek)", "hostapi": 1, "max_input_channels": 0, "max_output_channels": 2, "default_samplerate": 48000.0},
]  # the MME listing, the WASAPI input endpoint of the same name, the WASAPI output the engine must choose (index 2), another output
OUTPUT_INDEX = 2
BABYFACE = "Analog (3+4) (RME Babyface Pro)"


class _Stream:
    def __init__(self, sd: _Sd, kwargs: dict[str, Any]) -> None:
        self.sd, self.kwargs = sd, kwargs
        self.events: list[str] = []
        self.frames: list[Any] = []

    def start(self) -> None:
        self.events.append("start")
        if self.sd.start_error is not None:
            raise self.sd.start_error

    def write(self, frames: Any) -> bool:
        self.events.append("write")
        self.frames.append(np.array(frames, copy=True))
        if self.sd.on_write is not None:
            self.sd.on_write(self)
        if self.sd.write_error is not None and len(self.frames) >= self.sd.write_error_after:
            raise self.sd.write_error
        return False

    def stop(self) -> None:
        self.events.append("stop")

    def abort(self) -> None:
        self.events.append("abort")

    def close(self) -> None:
        self.events.append("close")


class _Sd:
    """Stands in for ``sounddevice``. It lists devices, and records every stream the engine constructs. It refuses every other name, so a
    ``play``, ``rec``, ``InputStream`` or ``check_output_settings`` in the engine is a failure here, not a sound."""

    PortAudioError = _PortAudioError

    def __init__(self, devices: list[dict[str, Any]] | None = None) -> None:
        self.devices = DEVICES if devices is None else devices
        self.queries: list[str] = []
        self.settings: list[bool] = []  # the ``exclusive`` of every ``WasapiSettings``
        self.attempts: list[dict[str, Any]] = []  # the arguments of every ``OutputStream``
        self.streams: list[_Stream] = []
        self.open_error: Exception | None = None
        self.start_error: Exception | None = None
        self.write_error: Exception | None = None
        self.write_error_after = 1
        self.on_write: Callable[[_Stream], None] | None = None
        self.stream_class: type[_Stream] = _Stream

    def query_hostapis(self) -> tuple[dict[str, Any], ...]:
        self.queries.append("hostapis")
        return ({"name": "MME"}, {"name": "Windows WASAPI"})

    def query_devices(self) -> list[dict[str, Any]]:
        self.queries.append("devices")
        return [dict(device) for device in self.devices]

    def WasapiSettings(self, exclusive: bool = False, **rest: Any) -> Any:
        self.settings.append(exclusive)
        return type("Settings", (), {"exclusive": exclusive})()

    def OutputStream(self, **kwargs: Any) -> _Stream:
        self.attempts.append(kwargs)
        if self.open_error is not None:
            raise self.open_error
        stream = self.stream_class(self, kwargs)
        self.streams.append(stream)
        return stream

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)  # the import system and copy look for these
        raise AssertionError(f"the engine called sounddevice.{name}")


def _raw_config(**changes: Any) -> dict[str, Any]:
    """A ``host.json`` as ``load_host_config`` returns it. The engine name is not the pedalboard's unless a test says so, so the instrument
    path is not looked for."""
    raw: dict[str, Any] = {
        "v": 1, "engine": "stub", "instrument_path": "Stub.vst3",
        "parameters": {"rosin": 0.8},
        "output": {"device": BABYFACE, "channels": [1, 2], "exclusive": False, "sample_rate": None},
        "pitch_range": [55, 100], "max_peak_dbfs": -6.0, "click": {"level_dbfs": -18.0},
        "control_rate_hz": 100, "legato_overlap_s": 0.0,
        "probe_hold": {"pitch": 69, "values": {"expression": 0.6, "bow_pressure": 0.5}},
        "controls": {"expression": {"cc": 11}, "vibrato_depth": {"cc": 1}, "bow_pressure": {"param": "bow_pressure"}},
    }
    raw.update(changes)
    return worker._check_config(raw)


class _Rig:
    """A started engine over stub collaborators. ``log`` is the plug-in's call log, ``said`` what the engine wrote to its log, and
    ``prepare`` may change the plug-in before the engine starts."""

    def __init__(
        self, *, config: dict[str, Any] | None = None, signal: Callable[[_Call], Any] = _silence, sd: _Sd | None = None,
        snaps: dict[str, Callable[[float], float]] | None = None, prepare: Callable[[_Plugin], None] | None = None,
        plugin_class: type[_Plugin] = _Plugin,
    ) -> None:
        self.log: list[tuple[Any, ...]] = []
        self.said = io.StringIO()
        self.sd = _Sd() if sd is None else sd
        self.plugin = plugin_class(self.log, signal=signal, snaps=snaps)
        if prepare is not None:
            prepare(self.plugin)
        self.config = _raw_config(**(config or {}))
        self.engine = worker.PedalboardEngine(self.config, self.plugin, self.sd, np, engine_version="0.0-test", log=self.said)
        self.cancel = threading.Event()


def _plain(**changes: Any) -> dict[str, Any]:
    """A phrase without a click, so the buffer holds only what the plug-in rendered: 2 s of music and a 1 s tail, whose last note-off
    and curve end are at 2 s."""
    return _phrase(click=None, **changes)


def _midi_of(call: _Call) -> list[bytes]:
    return [message for message, _ in call.midi]


# --------------------------------------------------------------------------- #
# What the engine may import, and what describe may touch
# --------------------------------------------------------------------------- #
GPL_BOUNDARY = ("pedalboard", "sounddevice")  # numpy is a ProbOS core dependency (pyproject.toml), so it is not on this list


def _boundary_imports(tree: ast.AST) -> list[tuple[str, str]]:
    """``(function that holds it, package)`` for every import of a GPL-boundary package, by statement or by ``__import__`` or
    ``importlib.import_module`` with a literal name. A nested function counts as the outermost one around it."""
    found: list[tuple[str, str]] = []

    def visit(node: ast.AST, function: str) -> None:
        for child in ast.iter_child_nodes(node):
            inner = function or (child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else "")
            roots: list[str] = []
            if isinstance(child, ast.Import):
                roots = [alias.name.split(".")[0] for alias in child.names]
            elif isinstance(child, ast.ImportFrom):
                roots = [(child.module or "").split(".")[0]]
            elif isinstance(child, ast.Call) and child.args and isinstance(child.args[0], ast.Constant) and isinstance(child.args[0].value, str):
                callee = child.func.id if isinstance(child.func, ast.Name) else child.func.attr if isinstance(child.func, ast.Attribute) else ""
                if callee in ("__import__", "import_module"):
                    roots = [child.args[0].value.split(".")[0]]
            found.extend((inner or "<module>", root) for root in roots if root in GPL_BOUNDARY)
            visit(child, inner)

    visit(tree, "")
    return found


def test_engine_imports_stay_inside_the_loader() -> None:
    probe = (
        "import pedalboard\n"
        "def load_pedalboard_engine():\n    import sounddevice\n    from pedalboard import x\n    import numpy\n"
        "def other():\n    __import__('sounddevice')\n    importlib.import_module('pedalboard.io')\n    nested = lambda: __import__('numpy')\n"
        "class C:\n    def m(self):\n        import sounddevice as sd\n"
    )
    assert _boundary_imports(ast.parse(probe)) == [
        ("<module>", "pedalboard"), ("load_pedalboard_engine", "sounddevice"), ("load_pedalboard_engine", "pedalboard"),
        ("other", "sounddevice"), ("other", "pedalboard"), ("m", "sounddevice"),
    ]  # the walk sees statements and dynamic forms, nested or not, and does not flag numpy
    found = _boundary_imports(ast.parse(WORKER_PATH.read_text(encoding="utf-8")))
    assert sorted(found) == [("load_pedalboard_engine", "pedalboard"), ("load_pedalboard_engine", "sounddevice")], found
    assert worker.ENGINES["pedalboard"] is worker.load_pedalboard_engine and worker.PEDALBOARD_ENGINE == "pedalboard"


def test_every_non_stdlib_import_is_inside_load_pedalboard_engine_and_main_loads_it_before_serving() -> None:
    tree = ast.parse(WORKER_PATH.read_text(encoding="utf-8"))
    functions = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    loader = {id(node) for node in ast.walk(functions["load_pedalboard_engine"])}
    outside: list[str] = []
    inside: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            roots = [(node.module or "").split(".")[0]] if node.level == 0 else ["<relative>"]
        else:
            continue
        for root in roots:
            if root in sys.stdlib_module_names or root == "__future__":
                continue
            if id(node) in loader:
                inside.add(root)
            else:
                outside.append(root)
    assert not outside, f"non-stdlib imports outside load_pedalboard_engine: {outside}"  # (a)
    assert inside == {"numpy", "pedalboard", "sounddevice"}, inside
    dynamic = [
        node.lineno for node in ast.walk(tree) if isinstance(node, ast.Call) and (
            (isinstance(node.func, ast.Name) and node.func.id in ("__import__", "import_module"))
            or (isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "importlib")
        )
    ]
    assert not dynamic, f"a dynamic import at line(s) {dynamic}"  # (b)

    def first_call(name: str) -> int:
        lines = [n.lineno for n in ast.walk(functions["main"]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name]
        assert lines, f"main does not call {name}"
        return min(lines)

    assert first_call("factory") < first_call("serve")  # (c) the loader finishes before the main thread blocks on stdin


FIRST_LOAD_CHILD = '''\
import importlib.util
import json
import sys
import threading
import types

import numpy as np

if "numpy.fft" in sys.modules:
    sys.exit("PREMISE: import numpy loads numpy.fft eagerly, so touching it in the loader proves nothing")


class Parameter:
    raw_value = 0.5
    string_value = "0.50"


class Plugin:
    is_instrument, name, version = True, "Stub", "1"
    parameters = {"bow_pressure": Parameter()}

    def __call__(self, midi, duration, sample_rate, num_channels=2, buffer_size=8192, reset=True):
        wave = 0.1 * np.sin(2 * np.pi * 440.0 * np.arange(int(duration * sample_rate)) / sample_rate)
        return np.stack([wave, wave]).astype(np.float32)


def refuse_stream(**kwargs):
    raise AssertionError("a stream was opened")


pedalboard = types.ModuleType("pedalboard")
pedalboard.__version__ = "0"
pedalboard.load_plugin = lambda path: Plugin()
sounddevice = types.ModuleType("sounddevice")
sounddevice.PortAudioError = Exception
sounddevice.query_hostapis = lambda: ({"name": "MME"}, {"name": "Windows WASAPI"})
sounddevice.query_devices = lambda: [{
    "name": "Analog (3+4) (RME Babyface Pro)", "hostapi": 1, "max_input_channels": 0, "max_output_channels": 2, "default_samplerate": 44100.0,
}]
sounddevice.WasapiSettings = lambda **kwargs: None
sounddevice.OutputStream = refuse_stream
sys.modules.update(pedalboard=pedalboard, sounddevice=sounddevice)


def natives():
    return {name for name, module in list(sys.modules.items()) if str(getattr(module, "__file__", None) or "").endswith((".pyd", ".so"))}


spec = importlib.util.spec_from_file_location("musichost_worker_child", sys.argv[1])
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
engine = worker.ENGINES["pedalboard"](worker.load_host_config(sys.argv[2]))
after_loader = natives()
engine.describe()
engine.probe(None)
engine.render({
    "notes": [{"pitch": 69, "start_s": 0.0, "dur_s": 0.5, "vel": 80, "join": False}],
    "curves": [{"name": "expression", "interp": "linear", "points": [[0.0, 0.3], [0.5, 0.8]]}],
    "click": {"bpm": 120.0, "count_in": 1, "beats": 1, "beats_per_bar": 4},
    "tail_s": 0.2,
}, threading.Event())
engine.close()
print(json.dumps({"after_loader": sorted(after_loader), "first_loaded_later": sorted(natives() - after_loader)}))
'''


def test_no_native_module_is_first_imported_after_the_loader_returns(tmp_path: Path) -> None:
    stand_in = tmp_path / "SWAM Violin 3.vst3"
    stand_in.write_bytes(b"")
    host = tmp_path / "host.json"
    host.write_text(json.dumps({**json.loads(EXAMPLE_HOST_JSON), "instrument_path": str(stand_in)}), encoding="utf-8")
    child = tmp_path / "first_load_child.py"
    child.write_text(FIRST_LOAD_CHILD, encoding="utf-8")
    try:
        done = subprocess.run(
            [sys.executable, "-I", str(child), str(WORKER_PATH), str(host)], stdin=subprocess.DEVNULL, capture_output=True, timeout=3 * TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("the child that runs the loader and then the job surface did not finish")
    stderr = done.stderr.decode("utf-8", errors="replace")
    assert done.returncode == 0, f"exit code {done.returncode}; stderr:\n{stderr}"
    seen = json.loads(done.stdout.decode("utf-8").splitlines()[-1])
    assert any(name.startswith("numpy.") for name in seen["after_loader"]), seen  # the snapshot sees native modules, so an empty difference means something
    assert seen["first_loaded_later"] == [], f"native modules first loaded after the loader returned, on a job thread's path: {seen['first_loaded_later']}"


def test_engine_describe_touches_no_plugin() -> None:
    rig = _Rig()
    rig.plugin.seal()
    with pytest.raises(AssertionError, match="read after start-up"):
        _ = rig.plugin.name  # the premise: the sealed stub does refuse
    first = rig.engine.describe()
    second = rig.engine.describe()
    snapshot = copy.deepcopy(first)
    assert first == second == snapshot and first is not second
    first["controls"].append("zzz")  # a caller's changes reach neither the engine's dict nor the next copy
    first["pitch_range"][0] = 0
    first["control_map"]["expression"] = "cc99"
    first["parameters_available"][0]["text"] = "changed"
    assert rig.engine.describe() == snapshot
    rig.engine.close()
    assert rig.engine.describe() == snapshot  # still, after the plug-in is gone


@pytest.mark.parametrize("exclusive", [True, False])
def test_engine_describe_reports_the_configured_exclusive_mode(exclusive: bool) -> None:
    output = {"device": BABYFACE, "channels": [1, 2], "exclusive": exclusive, "sample_rate": None}
    assert _Rig(config={"output": output}).engine.describe()["exclusive"] is exclusive


def test_hello_fields_are_what_the_client_decodes() -> None:
    rig = _Rig(prepare=lambda plugin: setattr(plugin, "name", "N" * 300))
    described = rig.engine.describe()
    assert set(described) == {
        "engine", "engine_version", "instrument", "controls", "control_map", "control_rate_hz", "legato_overlap_s", "state_sha256",
        "pitch_range", "sample_rate", "output", "exclusive", "max_peak_dbfs", "parameters_available",
    }
    assert (described["engine"], described["engine_version"]) == ("pedalboard", "0.0-test")
    assert described["instrument"] == ("N" * 300 + " 1.2.3")[: worker.INSTRUMENT_MAX_CHARS] and len(described["instrument"]) == 120
    assert described["controls"] == ["bow_pressure", "expression", "vibrato_depth"] == sorted(described["control_map"])
    assert described["control_map"] == {"expression": "cc11", "vibrato_depth": "cc1", "bow_pressure": "param:bow_pressure"}
    assert (described["control_rate_hz"], described["legato_overlap_s"], described["max_peak_dbfs"]) == (100.0, 0.0, -6.0)
    assert described["state_sha256"] == worker.setup_sha256(None, {"rosin": 0.8})
    assert (described["pitch_range"], described["sample_rate"], described["output"], described["exclusive"]) == (
        [55, 100], 44100, BABYFACE, False,
    )
    assert [entry["name"] for entry in described["parameters_available"]] == ["rosin", "bow_pressure", "reverb_mix"]
    assert all(set(entry) == {"name", "raw_value", "text"} for entry in described["parameters_available"])
    request_id = "1" * 32
    line = worker._encode(worker._success(request_id, described))
    decoded = decode_reply(line, request_id)  # every known field has the exact type the client checks; the optional one is ignored
    assert decoded["sample_rate"] == 44100 and "parameters_available" not in decoded
    bare = _Rig(config={"parameters": {}})
    assert bare.engine.describe()["state_sha256"] is None  # neither a state file nor an override


def test_parameters_available_is_capped_and_leaves_out_what_json_cannot_carry() -> None:
    def many(plugin: _Plugin) -> None:
        plugin.parameters["broken"] = _Param("broken", plugin.log, float("nan"))
        for index in range(200):
            plugin.parameters[f"extra_{index}"] = _Param(f"extra_{index}", plugin.log, 0.25)

    listed = _Rig(prepare=many).engine.describe()["parameters_available"]
    assert worker.PARAMETERS_AVAILABLE_MAX == 160 and len(listed) == 160
    assert "broken" not in [entry["name"] for entry in listed]
    assert listed[-1] == {"name": "extra_156", "raw_value": 0.25, "text": "0.25"}  # three parameters before them, one skipped
    json.dumps(listed, allow_nan=False)


def test_silent_threshold_equals_expressive_protocol() -> None:
    assert worker.SILENT_DBFS == protocol_module.SILENT_DBFS == -70.0
    assert worker.PEAK_FLOOR_DBFS < worker.SILENT_DBFS


# --------------------------------------------------------------------------- #
# Start-up: D21's procedure in D21's order, D16's checks, D23's device lookup
# --------------------------------------------------------------------------- #
def _install(monkeypatch: pytest.MonkeyPatch, plugin: _Plugin, sd: _Sd) -> None:
    """``pedalboard`` and ``sounddevice`` as the loader will import them: a module that loads the stub plug-in, and the stub."""
    module = ModuleType("pedalboard")
    module.__version__ = "9.9.9-stub"  # type: ignore[attr-defined]

    def load_plugin(path: str) -> Any:
        plugin.log.append(("load", path))
        return plugin

    module.load_plugin = load_plugin  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pedalboard", module)
    monkeypatch.setitem(sys.modules, "sounddevice", sd)


def _loader_config(tmp_path: Path, **changes: Any) -> dict[str, Any]:
    stand_in = tmp_path / "Stub.vst3"
    stand_in.write_bytes(b"")
    return _raw_config(engine="pedalboard", instrument_path=str(stand_in), **changes)


def test_start_up_follows_d21_in_order_with_one_reset_true_render_and_opens_no_stream(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = tmp_path / "setup.state"
    state.write_bytes(b"a saved state")
    config = _loader_config(tmp_path, instrument_state_path=str(state))
    log: list[tuple[Any, ...]] = []
    plugin, sd = _Plugin(log), _Sd()
    _install(monkeypatch, plugin, sd)
    engine = worker.ENGINES["pedalboard"](config)
    steps: list[str] = []
    for entry in log:
        step = f"render(reset={entry[1]})" if entry[0] == "render" else entry[0]
        if not steps or steps[-1] != step:
            steps.append(step)
    assert steps == ["load", "state", "set", "render(reset=True)", "get"]  # the overrides, then the warm-up, then the read-back
    assert log[:3] == [("load", config["instrument_path"]), ("state", b"a saved state"), ("set", "rosin", 0.8)]
    warm_up = log.index(("render", True))
    assert ("set", "bow_pressure", 0.5) in log[:warm_up]  # probe_hold's parameter value is written before the warm-up renders
    assert log[warm_up + 1] == ("get", "rosin")  # and the first thing after it is the read-back of the override
    assert sd.attempts == [] and sd.streams == [] and set(sd.queries) <= {"hostapis", "devices"}  # nothing opened at start
    assert engine.describe()["engine_version"] == "9.9.9-stub"
    engine.play(_phrase(), threading.Event())
    engine.probe(None)
    assert len(plugin.calls) > 2 and [call.reset for call in plugin.calls] == [True] + [False] * (len(plugin.calls) - 1)  # no reset=True after it
    assert len(sd.streams) == 1  # the play's own stream
    engine.close()


def test_an_override_that_does_not_read_back_is_exit_2_naming_it() -> None:
    _Rig(snaps={"rosin": lambda raw: raw + 0.0009})  # within 1e-3 of what was written: accepted
    for snap, read in ((lambda raw: raw + 0.0011, "0.8011"), (lambda raw: round(raw * 4) / 4, "0.75")):
        with pytest.raises(worker.HostConfigError) as caught:
            _Rig(snaps={"rosin": snap})
        assert caught.value.key == "parameters.rosin"
        assert "was set to 0.8" in str(caught.value) and f"reads back {read}" in str(caught.value)
    holder: dict[str, _Param] = {}

    def forgets(call: _Call) -> Any:
        if call.reset:
            holder["rosin"].value = 0.1  # a plug-in that loses the override while it warms up
        return _silence(call)

    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(signal=forgets, prepare=lambda plugin: holder.update(rosin=plugin.parameters["rosin"]))
    assert caught.value.key == "parameters.rosin" and "reads back 0.1" in str(caught.value)  # the read-back is after the warm-up


def test_an_override_that_reads_back_nan_is_exit_2_naming_it() -> None:
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(snaps={"rosin": lambda raw: float("nan")})  # NaN compares false with everything, so only a negated test refuses it
    assert caught.value.key == "parameters.rosin" and "was set to 0.8" in str(caught.value) and "reads back nan" in str(caught.value)


def test_a_missing_parameter_name_is_exit_2_naming_the_first() -> None:
    seen: list[_Plugin] = []
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(config={"parameters": {"rosin": 0.8, "no_such_a": 0.5, "no_such_b": 0.5}}, prepare=seen.append)
    assert caught.value.key == "parameters.no_such_a" and "no_such_a" in str(caught.value)
    assert seen[0].calls == []  # an override that cannot be applied stops start-up before the warm-up
    controls = {"expression": {"cc": 11}, "bow": {"param": "no_such_param"}, "bow2": {"param": "also_missing"}}
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(config={"controls": controls, "probe_hold": {"pitch": 69, "values": {"expression": 0.6}}}, prepare=seen.append)
    assert caught.value.key == "controls.bow.param" and "no_such_param" in str(caught.value)
    assert len(seen[1].calls) == 1  # the control map is checked after the warm-up, as D21 lists it


def test_a_plugin_that_is_not_an_instrument_is_refused_after_loading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log: list[tuple[Any, ...]] = []
    _install(monkeypatch, _Plugin(log, instrument=False), _Sd())
    config = _loader_config(tmp_path)
    with pytest.raises(RuntimeError, match="is not an instrument plug-in"):
        worker.load_pedalboard_engine(config)
    assert log == [("load", config["instrument_path"])]  # no state, parameter or render came after it


@pytest.mark.parametrize("missing", ["numpy", "pedalboard", "sounddevice"])
def test_a_missing_package_is_an_import_error_that_names_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    log: list[tuple[Any, ...]] = []
    _install(monkeypatch, _Plugin(log), _Sd())
    monkeypatch.setitem(sys.modules, missing, None)  # an import of it fails now
    with pytest.raises(ImportError, match=missing):
        worker.load_pedalboard_engine(_loader_config(tmp_path))
    assert log == []


def test_the_loader_needs_an_instrument_path_and_a_named_device_and_looks_the_device_up_before_loading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    log: list[tuple[Any, ...]] = []
    _install(monkeypatch, _Plugin(log), _Sd())
    no_path = _loader_config(tmp_path)
    del no_path["instrument_path"]
    unnamed = _loader_config(tmp_path, output={"channels": [1, 2]})
    wrong = _loader_config(tmp_path, output={"device": "No such device", "channels": [1, 2]})
    for config, key in ((no_path, "instrument_path"), (unnamed, "output.device"), (wrong, "output.device")):
        with pytest.raises(worker.HostConfigError) as caught:
            worker.load_pedalboard_engine(config)
        assert caught.value.key == key
    assert BABYFACE in str(caught.value) and "Speakers (Realtek)" in str(caught.value)  # the wrong name's message lists the outputs
    assert log == []  # none of the three got as far as loading the plug-in


def test_the_optional_state_is_assigned_before_the_overrides_and_hashed_into_the_setup(tmp_path: Path) -> None:
    state = tmp_path / "setup.state"
    state.write_bytes(b"\x00saved")
    rig = _Rig(config={"instrument_state_path": str(state)})
    assert rig.log[:2] == [("state", b"\x00saved"), ("set", "rosin", 0.8)]
    expected = worker.setup_sha256(hashlib.sha256(b"\x00saved").hexdigest(), {"rosin": 0.8})
    assert rig.engine.describe()["state_sha256"] == expected
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(config={"instrument_state_path": str(tmp_path / "absent.state")})
    assert caught.value.key == "instrument_state_path" and "absent.state" in str(caught.value)
    assert not any(entry[0] == "state" for entry in _Rig().log)  # no path, no assignment


def test_the_warm_up_holds_a_note_at_the_probe_pitch_with_the_probe_hold_values_then_releases_everything() -> None:
    rig = _Rig(signal=_steady(0.5))
    warm = rig.plugin.calls[0]
    assert (warm.reset, warm.rate, warm.channels) == (True, 44100, 2) and warm.duration == pytest.approx(1.0)
    assert warm.midi == [
        (worker.ALL_NOTES_OFF, 0.0), (bytes((0xB0, 11, 76)), 0.0), (bytes((0x90, 69, 80)), 0.0),
        (bytes((0x80, 69, 0)), 0.5), (worker.ALL_NOTES_OFF, 0.5),
    ]  # the expression value as a controller, the note held for half a second, everything released
    assert rig.log.index(("set", "bow_pressure", 0.5)) < rig.log.index(("render", True))
    said = rig.said.getvalue()
    assert "the warm-up render's peak is -6.0 dBFS" in said and "WARNING" not in said
    other = _Rig(config={"probe_hold": {"pitch": 80, "values": {}}})
    assert other.plugin.calls[0].midi[:2] == [(worker.ALL_NOTES_OFF, 0.0), (bytes((0x90, 80, 80)), 0.0)]


@pytest.mark.parametrize(("dbfs", "warned"), [(-69.9, False), (-70.1, True), (-200.0, True)])
def test_the_warm_up_warns_below_the_silent_threshold(dbfs: float, warned: bool) -> None:
    said = _Rig(signal=_steady(0.0 if dbfs <= -200.0 else 10 ** (dbfs / 20))).said.getvalue()
    assert f"peak is {dbfs:.1f} dBFS" in said and ("WARNING" in said) is warned


def test_a_warm_up_with_a_sample_that_is_not_a_number_is_logged_and_start_up_goes_on() -> None:
    said = _Rig(signal=lambda call: np.full((2, call.samples), np.nan, dtype=np.float32)).said.getvalue()
    assert "WARNING" in said and "not a finite number" in said


# --------------------------------------------------------------------------- #
# The output device (D23): found by name at start, never opened until a play
# --------------------------------------------------------------------------- #
def test_the_output_device_is_found_by_name_among_wasapi_outputs_without_opening_a_stream() -> None:
    sd = _Sd()
    chosen = worker.find_output_device(sd, BABYFACE)
    assert chosen["index"] == OUTPUT_INDEX and chosen["max_output_channels"] == 4 and chosen["hostapi"] == 1
    assert worker.find_output_device(sd, "  analog (3+4) (rme babyface pro) ")["index"] == OUTPUT_INDEX  # the whole name, in any case
    assert worker.find_output_device(sd, "Speakers (Realtek)")["index"] == 3
    for name in ("Analog (3+4)", "Babyface", ""):  # a part of a name is not the name
        with pytest.raises(worker.HostConfigError) as caught:
            worker.find_output_device(sd, name)
        assert caught.value.key == "output.device"
    assert "Speakers (Realtek)" in str(caught.value) and BABYFACE in str(caught.value)  # it lists the outputs there are
    for devices in ([DEVICES[1]], [DEVICES[0]]):  # the input endpoint of the name, or only the MME device of it
        with pytest.raises(worker.HostConfigError, match="no Windows WASAPI output device"):
            worker.find_output_device(_Sd(devices), BABYFACE)

    class NoWasapi(_Sd):
        def query_hostapis(self) -> tuple[dict[str, Any], ...]:
            return ({"name": "MME"},)

    with pytest.raises(worker.HostConfigError, match="no Windows WASAPI audio host"):
        worker.find_output_device(NoWasapi(), BABYFACE)
    assert set(sd.queries) == {"hostapis", "devices"} and sd.attempts == [] and sd.settings == []


def test_start_up_looks_the_device_up_and_opens_no_stream_and_a_play_opens_exactly_one() -> None:
    rig = _Rig()
    assert rig.sd.attempts == [] and rig.sd.streams == [] and rig.sd.settings == [] and set(rig.sd.queries) == {"hostapis", "devices"}
    rig.engine.probe(None)
    rig.engine.render(_plain(), rig.cancel)
    assert rig.sd.streams == []  # neither a probe nor a render touches the device
    rig.engine.play(_plain(), rig.cancel)
    assert len(rig.sd.attempts) == 1 and rig.sd.attempts[0]["device"] == OUTPUT_INDEX


def test_a_channel_the_device_lacks_and_an_unnamed_device_are_exit_2_naming_the_key() -> None:
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(config={"output": {"device": BABYFACE, "channels": [1, 5]}})
    assert caught.value.key == "output.channels" and "channel 5" in str(caught.value) and "4 output channels" in str(caught.value)
    with pytest.raises(worker.HostConfigError) as caught:
        _Rig(config={"output": {"channels": [1, 2]}})
    assert caught.value.key == "output.device"


def test_the_render_rate_is_the_devices_unless_the_config_names_one() -> None:
    own = _Rig()
    own.engine.render(_plain(), own.cancel)
    assert own.engine.describe()["sample_rate"] == 44100 and {call.rate for call in own.plugin.calls} == {44100}
    named = _Rig(config={"output": {"device": BABYFACE, "channels": [1, 2], "exclusive": False, "sample_rate": 48000}})
    named.engine.render(_plain(), named.cancel)
    assert named.engine.describe()["sample_rate"] == 48000 and {call.rate for call in named.plugin.calls} == {48000}
    speakers = _Rig(config={"output": {"device": "Speakers (Realtek)"}})  # no rate, no channels, no mode: the device's 48000, 1 and 2, shared
    described = speakers.engine.describe()
    assert (described["sample_rate"], described["exclusive"], described["output"]) == (48000, False, "Speakers (Realtek)")


# --------------------------------------------------------------------------- #
# render: the plan, the padding, the cap, the click, the stop
# --------------------------------------------------------------------------- #
def test_a_render_is_reset_false_in_chunks_that_cover_the_buffer_and_starts_with_all_notes_off() -> None:
    rig = _Rig(signal=lambda call: np.full((2, call.samples), call.index / 100, dtype=np.float32))
    phrase = _plain()
    result = rig.engine.render(phrase, rig.cancel)
    chunks = rig.plugin.calls[1:]  # call 0 is the warm-up
    assert [call.samples for call in chunks] == [44100, 44100, 44100, 1]  # 3 s, and the one sample the plan is padded by
    assert result.audio.shape == (2, 132301) and result.audio.dtype == np.float32
    assert result.played_s == pytest.approx(132301 / 44100) and result.peak_scaled is False
    assert result.control_events == len(worker.expand_curves(phrase["curves"], rig.config["controls"], rate_hz=100.0, count_in_s=0.0))
    assert all(call.reset is False and call.channels == 2 for call in chunks)
    assert chunks[0].midi[0] == (worker.ALL_NOTES_OFF, 0.0)
    assert not any(worker.ALL_NOTES_OFF in _midi_of(call) for call in chunks[1:])  # once, at the start
    assert all(abs(call.duration * call.rate - (call.samples + 0.5)) < 1e-6 for call in chunks)  # half a sample over: truncating gives the block
    start = 0
    for call in chunks:  # each block is in its place
        assert np.all(result.audio[:, start : start + call.samples] == np.float32(call.index / 100))
        start += call.samples


def test_parameter_writes_are_applied_in_order_before_the_ten_millisecond_chunk_that_holds_them() -> None:
    rig = _Rig()
    result = rig.engine.render(_plain(curves=[_curve("bow_pressure", points=[[0.0, 0.2], [1.0, 0.9]])]), rig.cancel)
    assert [call.samples for call in rig.plugin.calls[1:]] == [441] * 300 + [1]  # ten-millisecond blocks over 3 s, and the padding
    assert result.control_events == 101
    warm_up = rig.log.index(("render", True))
    writes = [(position, entry) for position, entry in enumerate(rig.log) if position > warm_up and entry[:2] == ("set", "bow_pressure")]
    assert len(writes) == 101 and writes[0][1] == ("set", "bow_pressure", 0.2) and writes[-1][1] == ("set", "bow_pressure", 0.9)
    for index, (position, _) in enumerate(writes):  # the write for 10 ms * index comes after exactly that many blocks
        assert sum(1 for entry in rig.log[warm_up + 1 : position] if entry == ("render", False)) == index


def test_a_valid_phrase_renders_with_no_tail_and_a_curve_that_ends_at_the_phrase_end() -> None:
    for curve, last in (
        (_curve("expression", points=[[0.0, 0.2], [1.0, 0.9]]), 1.0),
        (_curve("expression", "step", [[0.0, 0.2], [3.0, 0.9]]), 3.0),
    ):
        rig = _Rig()
        phrase = {"notes": [_note(69, 0.0, 1.0)], "curves": [curve], "click": None, "tail_s": 0.0}
        result = rig.engine.render(phrase, rig.cancel)
        assert result.audio.shape[1] == int(last * 44100) + 1  # the last event, and one sample
        sent = [message for call in rig.plugin.calls[1:] for message in _midi_of(call)]
        assert sent.count(_off(69)) == 1 and sent.index(_on(69)) < sent.index(_off(69))  # the note-off was not dropped to fit
        assert bytes((0xB0, 11, 114)) in sent  # nor the curve's last point, round(0.9 * 127)


@pytest.mark.parametrize("rate", [8000, 44100, 48000, 96000])
def test_render_seconds_always_ends_the_render_after_the_latest_event(rate: int) -> None:
    lasts = [k / rate for k in (1, 2, rate - 1, rate, rate + 1, 3 * rate + 7)] + [1.0 - 1e-6, 0.999999, 1.0, 2.5 - 1e-9, 7.123456]
    for last in lasts:
        for tail in (0.0, 1e-9, 0.25 / rate, 0.5 / rate, 1.0 / rate, 0.5):
            note_events = [(0.0, _on(60)), (last, _off(60))]
            total = worker.render_seconds(note_events, [], tail, rate)
            assert round(total * rate) / rate > last, (last, tail)  # strictly after the event: in times, not in sample numbers
            assert _off(60) in _messages(_plan(note_events, [], total, sample_rate=rate))  # and plan_render keeps the note-off
            curve_total = worker.render_seconds([(0.0, _on(60))], [(last, "cc11", 5)], tail, rate)
            assert _cc(11, 5) in _messages(_plan([(0.0, _on(60))], [(last, "cc11", 5)], curve_total, sample_rate=rate))  # and the curve's point


def test_render_seconds_refuses_a_render_longer_than_the_limit() -> None:
    assert worker.MAX_RENDER_S == 300.0
    note_events = [(0.0, _on(60)), (worker.MAX_RENDER_S - 1.0 - 1e-3, _off(60))]
    assert worker.render_seconds(note_events, [], 1.0, 44100) == pytest.approx(worker.MAX_RENDER_S - 1e-3 + 1 / 44100)
    with pytest.raises(worker.EngineError) as caught:
        worker.render_seconds(note_events, [], 1.01, 44100)
    assert caught.value.code == "bad_request" and "300 s" in caught.value.detail
    rig = _Rig()
    far = _plain(curves=[_curve("expression", "step", [[0.0, 0.5], [1.0e6, 0.6]])])  # two events, a million seconds apart
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(far, rig.cancel)
    assert caught.value.code == "bad_request" and len(rig.plugin.calls) == 1  # nothing was planned or rendered


def test_a_phrase_out_of_range_or_naming_no_control_is_refused_before_anything_renders() -> None:
    rig = _Rig()
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_phrase(notes=[_note(54, 0.0, 0.5)]), rig.cancel)
    assert (caught.value.code, caught.value.detail) == ("out_of_range", "pitch 54 is outside 55 to 100")
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_phrase(notes=[_note(101, 0.0, 0.5)]), rig.cancel)
    assert caught.value.code == "out_of_range"
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_phrase(curves=[_curve("no_such_control")]), rig.cancel)
    assert caught.value.code == "unknown_control"
    assert len(rig.plugin.calls) == 1  # only the warm-up
    assert rig.engine.render(_phrase(notes=[_note(55, 0.0, 0.5), _note(100, 0.5, 0.5)]), rig.cancel)  # the ends of the range are in


def test_a_plan_that_plan_render_refuses_is_render_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    rig = _Rig()

    def refuse(*args: Any, **kwargs: Any) -> Any:
        raise ValueError("an event lies at or after the end of the render")

    monkeypatch.setattr(worker, "plan_render", refuse)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_plain(), rig.cancel)
    assert caught.value.code == "render_failed" and "an event lies at or after the end of the render" in caught.value.detail


def test_a_block_the_plugin_returns_in_the_wrong_shape_is_render_failed() -> None:
    for shape in ((2, -1), (1, 0)):  # one sample short, and one channel instead of two
        rig = _Rig(signal=lambda call, shape=shape: np.zeros((shape[0], max(call.samples + shape[1], 0)), dtype=np.float32))
        with pytest.raises(worker.EngineError) as caught:
            rig.engine.render(_plain(), rig.cancel)
        assert caught.value.code == "render_failed" and "block of shape" in caught.value.detail
        assert len(rig.plugin.calls) == 2  # the warm-up and the first chunk: no further block was asked for


def test_the_peak_cap_scales_a_loud_render_down_to_the_cap_and_logs_it() -> None:
    limit = 10 ** (-6.0 / 20)
    loud = _Rig(signal=_steady(0.9))  # -0.9 dBFS
    result = loud.engine.render(_plain(), loud.cancel)
    peak = float(np.max(np.abs(result.audio)))
    assert result.peak_scaled is True and result.peak_dbfs == pytest.approx(20 * math.log10(0.9), abs=1e-4)  # the peak is the one before scaling
    assert peak == pytest.approx(limit, rel=1e-6) and peak <= limit * (1 + 1e-6) and result.audio.dtype == np.float32
    said = loud.said.getvalue()
    assert "-0.9 dBFS is above max_peak_dbfs -6" in said and "scaled down by 5.1 dB" in said
    zero = _Rig(config={"max_peak_dbfs": 0.0}, signal=_steady(1.5))
    assert float(np.max(np.abs(zero.engine.render(_plain(), zero.cancel).audio))) == pytest.approx(1.0, rel=1e-6)  # a cap of 0 dBFS caps at 1.0
    for amplitude in (0.1, 1.0):  # a quieter render is left as it is, never scaled up; so is one exactly at the cap
        rig = _Rig(config={"max_peak_dbfs": 0.0}, signal=_steady(amplitude))
        quiet = rig.engine.render(_plain(), rig.cancel)
        assert quiet.peak_scaled is False and np.all(quiet.audio == np.float32(amplitude)) and "scaled" not in rig.said.getvalue()
    quiet_under_a_cap = _Rig(signal=_steady(0.1))
    result = quiet_under_a_cap.engine.render(_plain(), quiet_under_a_cap.cancel)
    assert result.peak_scaled is False and np.all(result.audio == np.float32(0.1)) and result.peak_dbfs == pytest.approx(-20.0, abs=1e-4)


def test_a_peak_that_is_not_a_number_is_render_failed_and_silence_floors_at_minus_200() -> None:
    for bad in (np.nan, np.inf, -np.inf):
        rig = _Rig(signal=lambda call, bad=bad: np.full((2, call.samples), 0.0 if call.reset else bad, dtype=np.float32))
        with pytest.raises(worker.EngineError) as caught:
            rig.engine.play(_plain(), rig.cancel)
        assert caught.value.code == "render_failed" and "not a finite number" in caught.value.detail
        assert rig.sd.attempts == []  # nothing that cannot be heard safely reaches the device

    def one_bad_sample(call: _Call) -> Any:
        audio = np.full((2, call.samples), 0.1, dtype=np.float32)
        if call.index == 2:
            audio[1, 5] = np.nan  # in the middle of otherwise ordinary audio
        return audio

    rig = _Rig(signal=one_bad_sample)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_plain(), rig.cancel)
    assert caught.value.code == "render_failed"
    silent = _Rig()
    result = silent.engine.render(_plain(), silent.cancel)
    assert result.peak_dbfs == -200.0 and result.peak_scaled is False and not np.any(result.audio)


def test_cancel_between_chunks_stops_the_render_with_cancelled_and_renders_nothing_more() -> None:
    cancel = threading.Event()

    def signal(call: _Call) -> Any:
        if call.index == 2:
            cancel.set()  # the stop arrives while the second chunk renders
        return _silence(call)

    rig = _Rig(signal=signal)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_plain(), cancel)
    assert caught.value.code == "cancelled" and len(rig.plugin.calls) == 3  # the warm-up and two chunks: none after the stop
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.render(_plain(), cancel)  # a stop that is already set renders nothing
    assert caught.value.code == "cancelled" and len(rig.plugin.calls) == 3


def test_a_stop_that_arrives_when_the_render_is_done_opens_no_stream() -> None:
    cancel = threading.Event()

    def signal(call: _Call) -> Any:
        if call.samples == 1:
            cancel.set()  # the last chunk of the render
        return _silence(call)

    rig = _Rig(signal=signal)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.play(_plain(), cancel)
    assert caught.value.code == "cancelled" and rig.sd.attempts == []


def test_click_beats_count_the_count_in_and_the_phrase_and_accent_the_first_beat_of_each_bar() -> None:
    assert worker.click_beats({"bpm": 120.0, "count_in": 4, "beats": 4, "beats_per_bar": 4}) == [(beat * 0.5, beat % 4 == 0) for beat in range(8)]
    assert worker.click_beats({"bpm": 120.0, "count_in": 1, "beats": 6, "beats_per_bar": 3}) == [
        (0.0, False), (0.5, True), (1.0, False), (1.5, False), (2.0, True), (2.5, False), (3.0, False),
    ]  # the phrase's first beat is beat 1 of its bar: the count-in's one beat is the bar's last
    assert worker.click_beats({"bpm": 60.0, "count_in": 0, "beats": 2, "beats_per_bar": 7}) == [(0.0, True), (1.0, False)]


def test_the_click_is_sample_aligned_and_at_its_level() -> None:
    rig = _Rig(config={"click": {"level_dbfs": -12.0}})
    click = {"bpm": 137.0, "count_in": 2, "beats": 3, "beats_per_bar": 4}
    result = rig.engine.render(_phrase(click=click), rig.cancel)
    audio, rate, amplitude = result.audio, 44100, 10 ** (-12.0 / 20)
    exact = [beat * 60.0 / 137.0 * rate for beat in range(5)]
    starts = [round(value) for value in exact]
    assert any(abs(value - start) > 0.2 for value, start in zip(exact, starts)) and len(set(starts)) == 5  # the premise: not all on whole samples
    expected = np.zeros(audio.shape[1])
    seconds = np.arange(882) / rate  # a 20 ms burst: a cosine that starts at full level and decays with a 4 ms time constant
    for beat, start in enumerate(starts):
        frequency = 1500.0 if beat == 2 else 1000.0  # the phrase's first beat, the third tick, is beat 1 of its bar
        expected[start : start + 882] += amplitude * np.cos(2 * np.pi * frequency * seconds) * np.exp(-seconds / 0.004)
    assert np.allclose(audio[0], expected, atol=1e-6) and np.array_equal(audio[0], audio[1])
    for start in starts:  # each tick begins on its sample, at the level, with nothing before it
        assert audio[0, start] == pytest.approx(amplitude, abs=1e-6) and audio[0, start - 1] == 0.0
    assert float(np.max(np.abs(audio))) == pytest.approx(amplitude, abs=1e-6)
    assert result.peak_dbfs == -200.0 and result.peak_scaled is False  # a silent instrument is silent even under a click (D17)
    none = _Rig()
    assert not np.any(none.engine.render(_plain(), none.cancel).audio)  # no click, nothing added


def test_the_click_adds_to_the_instrument_and_the_cap_applies_to_the_mix() -> None:
    click = {"bpm": 120.0, "count_in": 1, "beats": 2, "beats_per_bar": 4}
    rig = _Rig(signal=_steady(0.05))
    result = rig.engine.render(_phrase(click=click), rig.cancel)
    amplitude = 10 ** (-18.0 / 20)  # the default level
    assert result.peak_dbfs == pytest.approx(20 * math.log10(0.05), abs=1e-4)  # the instrument's own peak, without the click
    assert result.audio[0, 0] == pytest.approx(0.05 + amplitude, abs=1e-6) and result.audio[0, 22049] == pytest.approx(0.05, abs=1e-7)
    loud = _Rig(signal=_steady(0.45))  # -6.9 dBFS: under the cap by itself, over it with the click on top
    mixed = loud.engine.render(_phrase(click=click), loud.cancel)
    assert mixed.peak_scaled is True and mixed.peak_dbfs == pytest.approx(20 * math.log10(0.45), abs=1e-4)
    assert float(np.max(np.abs(mixed.audio))) == pytest.approx(10 ** (-6.0 / 20), rel=1e-6)


def test_a_tick_that_runs_past_the_end_of_the_buffer_is_cut() -> None:
    rate = 8000
    audio = np.zeros((2, rate), dtype=np.float32)
    # ticks at 0 and 7940 (0.9925 s), then past the end of the buffer
    worker.mix_click(np, audio, {"bpm": 60.0 / 0.9925, "count_in": 0, "beats": 6, "beats_per_bar": 4}, -6.0, rate)
    seconds = np.arange(60) / rate  # 60 of the burst's 160 samples fit
    head = 10 ** (-6.0 / 20) * np.cos(2 * np.pi * 1000.0 * seconds) * np.exp(-seconds / 0.004)
    assert np.allclose(audio[0, 7940:], head, atol=1e-6) and audio[0, 7939] == 0.0


# --------------------------------------------------------------------------- #
# probe
# --------------------------------------------------------------------------- #
def _tone_rig(**options: Any) -> _Rig:
    """A plug-in whose tone follows its controls: the level follows CC11 and the frequency follows ``bow_pressure`` (500 Hz at 0.2,
    800 Hz at 0.8)."""
    holder: dict[str, _Param] = {}

    def tone(call: _Call) -> Any:
        level = 0.05
        for message, _ in call.midi:
            if message[:2] == bytes((0xB0, 11)):
                level = message[2] / 127 * 0.5
        wave = level * np.sin(2 * np.pi * (400.0 + 500.0 * holder["bow_pressure"].value) * np.arange(call.samples) / call.rate)
        return np.stack([wave, wave]).astype(np.float32)

    return _Rig(signal=tone, prepare=lambda plugin: holder.update(bow_pressure=plugin.parameters["bow_pressure"]), **options)


def test_probe_renders_a_held_note_at_two_levels_and_reports_the_difference() -> None:
    rig = _tone_rig()
    effects = rig.engine.probe(["expression", "bow_pressure"])["effects"]
    assert effects["expression"]["rms_db_delta"] == pytest.approx(20 * math.log10(102 / 25), abs=0.05)  # round(0.8 * 127) over round(0.2 * 127)
    assert abs(effects["expression"]["centroid_hz_delta"]) < 5.0 and effects["expression"]["param_moved"] is None
    assert effects["bow_pressure"]["centroid_hz_delta"] == pytest.approx(300.0, abs=5.0)  # 800 Hz at 0.8 against 500 Hz at 0.2
    assert abs(effects["bow_pressure"]["rms_db_delta"]) < 0.1 and effects["bow_pressure"]["param_moved"] == "bow_pressure"
    renders = rig.plugin.calls[1:]
    assert [call.reset for call in renders] == [False] * 4  # reset=False, as every render after start-up
    assert all(call.samples == 44100 and call.duration * call.rate == pytest.approx(44100.5) for call in renders)
    held = [(bytes((0x90, 69, 80)), 0.05), (bytes((0x80, 69, 0)), 0.85)]  # the probe_hold pitch, held for 0.8 s
    assert renders[0].midi == [(worker.ALL_NOTES_OFF, 0.0), (bytes((0xB0, 11, 25)), 0.0), *held]  # CC123 first, the probed control at 0.2
    assert renders[1].midi[1] == (bytes((0xB0, 11, 102)), 0.0)  # then at 0.8
    assert renders[2].midi[1] == (bytes((0xB0, 11, 76)), 0.0)  # a parameter control is probed with expression at its probe_hold value
    warm_up = rig.log.index(("render", True))
    written = [entry[2] for entry in rig.log[warm_up:] if entry[:2] == ("set", "bow_pressure")]
    assert written == [0.5, 0.5, 0.5, 0.5, 0.2, 0.5, 0.8, 0.5]  # the held value each time, the probed one at 0.2 and 0.8, then put back
    assert rig.plugin.parameters["bow_pressure"].value == 0.5  # the probe left the parameter as it found it
    assert rig.sd.streams == [] and rig.sd.attempts == []  # nothing was played


def test_probe_of_an_unknown_control_is_unknown_control_before_anything_renders_and_none_means_every_control() -> None:
    rig = _tone_rig()
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.probe(["expression", "no_such_control"])
    assert caught.value.code == "unknown_control" and "'no_such_control'" in caught.value.detail and len(rig.plugin.calls) == 1
    assert list(rig.engine.probe(None)["effects"]) == ["bow_pressure", "expression", "vibrato_depth"]
    vibrato = rig.plugin.calls[-2:]
    assert vibrato[0].midi[1:3] == [(bytes((0xB0, 11, 76)), 0.0), (bytes((0xB0, 1, 25)), 0.0)]  # every other control at its hold, then the probed
    assert rig.engine.probe([]) == {"effects": {}}


def test_probe_of_a_14_bit_control_sends_the_msb_then_the_lsb() -> None:
    controls = {"expression": {"cc": 11}, "pair": {"cc": 1, "lsb_cc": 33}, "bow_pressure": {"param": "bow_pressure"}}
    rig = _Rig(config={"controls": controls})
    rig.engine.probe(["pair"])
    first = rig.plugin.calls[1]
    assert first.midi[1:4] == [(bytes((0xB0, 11, 76)), 0.0), (bytes((0xB0, 1, 25)), 0.0), (bytes((0xB0, 33, 77)), 0.0)]  # 3277 = 25 * 128 + 77


# --------------------------------------------------------------------------- #
# The output step (D5, D23): the only code that opens a stream, run here only against the stub
# --------------------------------------------------------------------------- #
def _output_config(channels: list[int], *, exclusive: bool = False, rate: int | None = None) -> dict[str, Any]:
    return {"output": {"device": BABYFACE, "channels": channels, "exclusive": exclusive, "sample_rate": rate}}


def _left_right(call: _Call) -> Any:
    return np.stack([np.full(call.samples, 0.1, dtype=np.float32), np.full(call.samples, 0.2, dtype=np.float32)])


@pytest.mark.parametrize("exclusive", [False, True])
def test_play_opens_one_stream_in_the_asked_mode_writes_the_buffer_and_closes_it(exclusive: bool) -> None:
    rig = _Rig(config=_output_config([3, 4], exclusive=exclusive), signal=_left_right)
    reply = rig.engine.play(_plain(), rig.cancel)
    [attempt] = rig.sd.attempts
    assert (attempt["samplerate"], attempt["device"], attempt["channels"], attempt["dtype"]) == (44100, OUTPUT_INDEX, 4, "float32")
    assert attempt["extra_settings"].exclusive is exclusive and rig.sd.settings == [exclusive]  # the mode that was asked for, and no other
    [stream] = rig.sd.streams
    assert stream.events == ["start"] + ["write"] * ((132301 + 881) // 882) + ["stop", "close"]  # 20 ms blocks; drained, not aborted; closed
    frames = np.concatenate(stream.frames)
    assert frames.shape == (132301, 4) and frames.dtype == np.float32
    assert np.all(frames[:, :2] == 0) and np.all(frames[:, 2] == np.float32(0.1)) and np.all(frames[:, 3] == np.float32(0.2))  # channels 3 and 4
    assert set(reply) == {"played_s", "peak_dbfs", "peak_scaled", "control_events", "started_ns", "ended_ns"}
    assert reply["played_s"] == pytest.approx(132301 / 44100) and reply["control_events"] > 0 and reply["started_ns"] <= reply["ended_ns"]


@pytest.mark.parametrize(
    ("channels", "width", "columns"),
    [
        pytest.param([1, 2], 2, {0: 0.1, 1: 0.2}, id="stereo"),
        pytest.param([4, 3], 4, {0: 0.0, 1: 0.0, 2: 0.2, 3: 0.1}, id="swapped"),
        pytest.param([1, 2, 4], 4, {0: 0.1, 1: 0.2, 2: 0.0, 3: 0.0}, id="third-channel-silent"),
        pytest.param([2], 2, {0: 0.0, 1: 0.15}, id="mono-is-the-mean"),
    ],
)
def test_the_render_goes_to_the_configured_channels(channels: list[int], width: int, columns: dict[int, float]) -> None:
    rig = _Rig(config=_output_config(channels), signal=_left_right)
    rig.engine.play(_plain(), rig.cancel)
    frames = np.concatenate(rig.sd.streams[0].frames)
    assert rig.sd.attempts[0]["channels"] == width and frames.shape[1] == width
    for column, value in columns.items():
        assert np.allclose(frames[:, column], value, atol=1e-7), column


def test_everything_written_to_the_stream_is_at_or_under_the_cap() -> None:
    rig = _Rig(signal=_steady(0.9))
    reply = rig.engine.play(_phrase(), rig.cancel)  # with its click on top
    written = np.concatenate(rig.sd.streams[0].frames)
    assert float(np.max(np.abs(written))) <= 10 ** (-6.0 / 20) * (1 + 1e-6)
    assert reply["peak_scaled"] is True and reply["peak_dbfs"] == pytest.approx(20 * math.log10(0.9), abs=1e-4)  # the true peak, before scaling


def test_a_silent_render_is_played_and_answered_with_its_true_peak_and_length() -> None:
    rig = _Rig()
    reply = rig.engine.play(_plain(), rig.cancel)
    assert reply["peak_dbfs"] == -200.0 and reply["peak_scaled"] is False and reply["played_s"] == pytest.approx(132301 / 44100)
    assert not np.any(np.concatenate(rig.sd.streams[0].frames))  # D17: the client turns it into "silent"; the engine only reports


FAILED_OPENS = [
    pytest.param(False, ("Device unavailable", -9985), None, "device_busy", ("shared mode", "held exclusively by another program"), id="shared-busy"),
    pytest.param(
        True, ("Unanticipated host error", -9999, ("Windows WASAPI", 0x8889000A - (1 << 32), "in use")), None, "device_busy",
        ("exclusive mode", "browser's voice included", 'set "exclusive": false'), id="exclusive-busy",
    ),
    pytest.param(
        False, ("Unanticipated host error", -9999, ("Windows WASAPI", 0x8889000A, "in use")), None, "device_busy", ("shared mode",),
        id="busy-by-the-unsigned-host-code",
    ),
    pytest.param(
        False, ("Invalid sample rate", -9997), 48000, "device_unavailable",
        ("shared mode", "48000 Hz", "44100 Hz", "set output.sample_rate to null"), id="shared-rate",
    ),
    pytest.param(
        True, ("Invalid sample rate", -9997), 48000, "device_unavailable",
        ("exclusive mode", "48000 Hz", "44100 Hz", "set output.sample_rate to null", "Windows must allow exclusive control"),
        id="exclusive-rate",
    ),
    pytest.param(False, ("Invalid device", -9996), None, "device_unavailable", ("shared mode", "would not open"), id="shared-unavailable"),
    pytest.param(
        True, ("Invalid device", -9996), None, "device_unavailable", ("exclusive mode", 'set "exclusive": false'), id="exclusive-unavailable",
    ),
]


@pytest.mark.parametrize(("exclusive", "args", "rate", "code", "fragments"), FAILED_OPENS)
def test_a_stream_that_will_not_open_is_device_busy_or_device_unavailable_naming_the_mode_and_the_rates(
    exclusive: bool, args: tuple[Any, ...], rate: int | None, code: str, fragments: tuple[str, ...],
) -> None:
    sd = _Sd()
    sd.open_error = _PortAudioError(*args)
    rig = _Rig(sd=sd, config=_output_config([1, 2], exclusive=exclusive, rate=rate))
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.play(_plain(), rig.cancel)
    detail = caught.value.detail
    assert caught.value.code == code and BABYFACE in detail and "PortAudio:" in detail
    for fragment in fragments:
        assert fragment in detail, fragment
    assert ("Hz" in detail) is (rate is not None and code == "device_unavailable")  # the rates are named when a configured one is in doubt
    assert len(sd.attempts) == 1 and sd.settings == [exclusive] and sd.streams == []  # one attempt, in the mode asked for: no fallback either way
    assert len(detail) <= worker.DETAIL_MAX_CHARS


def test_a_stream_that_will_not_start_or_that_fails_while_playing_is_closed_and_mapped() -> None:
    sd = _Sd()
    sd.start_error = _PortAudioError("Device unavailable", -9985)
    rig = _Rig(sd=sd)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.play(_plain(), rig.cancel)
    assert caught.value.code == "device_busy" and sd.streams[0].events == ["start", "close"] and len(sd.attempts) == 1
    sd = _Sd()
    sd.write_error, sd.write_error_after = _PortAudioError("Stream is stopped", -9983), 3
    rig = _Rig(sd=sd)
    with pytest.raises(worker.EngineError) as caught:
        rig.engine.play(_plain(), rig.cancel)
    assert caught.value.code == "device_unavailable" and "failed while playing" in caught.value.detail
    assert sd.streams[0].events == ["start", "write", "write", "write", "abort", "close"] and len(sd.attempts) == 1


def test_the_output_closes_its_stream_on_every_path() -> None:
    natural = _Rig()
    natural.engine.play(_plain(), natural.cancel)
    assert natural.sd.streams[0].events[-2:] == ["stop", "close"] and "abort" not in natural.sd.streams[0].events  # drained, then closed
    cancel, sd = threading.Event(), _Sd()
    sd.on_write = lambda stream: cancel.set() if len(stream.frames) == 3 else None  # a stop arrives during the third block
    stopped = _Rig(sd=sd)
    with pytest.raises(worker.EngineError) as caught:
        stopped.engine.play(_plain(), cancel)
    assert caught.value.code == "cancelled" and sd.streams[0].events == ["start", "write", "write", "write", "abort", "close"]
    sd = _Sd()
    sd.write_error, sd.write_error_after = RuntimeError("boom"), 2
    broken = _Rig(sd=sd)
    with pytest.raises(RuntimeError, match="boom"):
        broken.engine.play(_plain(), broken.cancel)
    assert sd.streams[0].events == ["start", "write", "write", "abort", "close"]

    class Stubborn(_Stream):
        def close(self) -> None:
            super().close()
            raise _PortAudioError("close failed", -9988)

    sd = _Sd()
    sd.stream_class = Stubborn
    stubborn = _Rig(sd=sd)
    assert stubborn.engine.play(_plain(), stubborn.cancel)["played_s"] > 0  # a close that fails is logged, and the play stands
    assert "closing the stream failed" in stubborn.said.getvalue()


# --------------------------------------------------------------------------- #
# close, and the consumer
# --------------------------------------------------------------------------- #
def test_close_releases_the_plugin_and_is_idempotent_and_leaves_describe_working() -> None:
    rig = _Rig()
    alive = weakref.ref(rig.plugin)
    del rig.plugin
    gc.collect()
    assert alive() is not None  # the premise: the engine holds it
    described = rig.engine.describe()
    rig.engine.close()
    assert _wait_for(lambda: alive() is None)  # and lets go of it
    rig.engine.close()  # again: nothing to do, and nothing raised
    assert rig.engine.describe() == described
    for call in (lambda: rig.engine.render(_plain(), rig.cancel), lambda: rig.engine.play(_plain(), rig.cancel), lambda: rig.engine.probe(None)):
        with pytest.raises(worker.EngineError) as caught:
            call()
        assert caught.value.code == "no_instrument"
    for controls in ([], ["no_such_control"]):  # refused as closed, not answered as an empty probe or as an unknown control
        with pytest.raises(worker.EngineError) as caught:
            rig.engine.probe(controls)
        assert caught.value.code == "no_instrument"
    assert rig.sd.attempts == []


def test_a_render_after_close_is_refused_as_no_instrument_before_anything_is_planned() -> None:
    rig = _Rig()
    rig.engine.close()
    renders = len(rig.plugin.calls)
    for phrase in (_plain(), _plain(notes=[_note(54, 0.0, 0.5)])):  # the second would be out_of_range if the phrase were looked at
        with pytest.raises(worker.EngineError) as caught:
            rig.engine.render(phrase, rig.cancel)
        assert caught.value.code == "no_instrument"
    assert len(rig.plugin.calls) == renders  # the plug-in's process was not called


def test_close_returns_even_when_the_plugin_is_slow_to_unload(monkeypatch: pytest.MonkeyPatch) -> None:
    gate = threading.Event()

    class Slow(_Plugin):
        def __del__(self) -> None:
            gate.wait(TIMEOUT_S)  # a plug-in whose destructor hangs

    monkeypatch.setattr(worker, "CLOSE_WAIT_S", 0.2)
    rig = _Rig(plugin_class=Slow)
    del rig.plugin
    returned = threading.Event()

    def close() -> None:
        rig.engine.close()
        returned.set()

    closer = threading.Thread(target=close)
    closer.start()
    try:
        assert returned.wait(PREMISE_S), "close() did not return while the plug-in was still unloading"
        assert any(thread.name == "musichost-unload" and thread.is_alive() for thread in threading.enumerate())  # the premise: it was stuck
        assert "still unloading" in rig.said.getvalue()
    finally:
        gate.set()
        closer.join(TIMEOUT_S)
        for thread in threading.enumerate():
            if thread.name == "musichost-unload":
                thread.join(TIMEOUT_S)
    assert not [thread for thread in threading.enumerate() if thread.name == "musichost-unload"]


def test_close_never_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    rig = _Rig()

    class CannotStart:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def start(self) -> None:
            raise RuntimeError("cannot start a new thread")

    monkeypatch.setattr(worker.threading, "Thread", CannotStart)
    rig.engine.close()  # the unload thread cannot start: logged, not raised
    assert "did not close cleanly" in rig.said.getvalue() and "cannot start a new thread" in rig.said.getvalue()
    rig.engine.close()


class _LiveClient:
    """The clients' ``ContractClient`` over a running session: one request line in, the reply line with its id out."""

    def __init__(self, session: _Session, sink: _Sink) -> None:
        self.session, self.sink = session, sink

    def exchange(self, line: bytes) -> bytes:
        request_id = json.loads(line)["id"].encode()
        self.session.feed.put(line)
        assert _wait_for(lambda: any(request_id in sent for sent in self.sink.lines)), f"no reply to {request_id!r}"
        return next(sent for sent in self.sink.lines if request_id in sent)


def test_the_engine_passes_the_clients_contract_checks() -> None:
    rig = _Rig(signal=_steady(0.1))
    sink = _Sink()
    with _Session(rig.engine, sink) as session:
        assert run_contract(_LiveClient(session, sink)) == []  # hello, health, unknown ops, unknown field, play, probe: as the client checks them
    assert len(rig.sd.attempts) == 1  # the contract's one-note play, and nothing else, reached the (stub) device
    assert rig.engine.describe()["engine"] == "pedalboard"

