"""AD-1378 S0 (#1935) M2 and M6a: the music-host worker loop, its pure helpers and its test double.

The real ``scripts/musichost_worker.py`` runs as a ``python -I`` subprocess with the stand-in engine of
``tests/fixtures/fake_musichost_worker.py``. The tests speak to it through the real ``probos.audio.expressive.protocol`` codecs, so
every reply the worker writes has to pass ``decode_reply`` and every request is built by ``encode_request``. The pure
helpers (``expand_curves``, ``order_note_events``, the validators) are loaded from the worker by path and called
directly, and two AST tests hold the worker to the standard library at module level. M6a adds the pedalboard engine's
pure helpers (``plan_render``, ``resolve_instrument_path``, ``setup_sha256``) and the ``host.json`` keys it reads
(``parameters``, ``probe_hold``, ``output.sample_rate: null``). No hardware, no pedalboard, no numpy.
"""

from __future__ import annotations

import ast
import bisect
import copy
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
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

import probos.audio.expressive.phrase as phrase_module
import probos.audio.expressive.protocol as protocol_module
from probos.audio.expressive.phrase import validate_phrase
from probos.audio.expressive.protocol import decode_reply, encode_play, encode_request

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
    host = fake.write_host_config(tmp_path, engine="pedalboard")
    result = _run(["--host-config", str(host)], encode_request("hello")[1], script=WORKER_PATH)
    assert result.returncode == 2
    assert result.stdout == b""
    assert b"engine pedalboard is not available in this build" in result.stderr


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
    assert [site for site in sites if site[0] == "write"] == [("write", "_write_all", False)]  # one write call site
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
