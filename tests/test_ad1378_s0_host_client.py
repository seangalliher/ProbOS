"""AD-1378 S0 (M3): ``probos.audio.expressive.host_client`` against the M2 double, as a real ``python -I`` subprocess. No hardware.

Every success path waits generously (the gate runs this on a loaded machine); the module's constants are shrunk only for
the failure path under test, and the harness itself widens the stop grace and the health wait to ``WAIT_S``. A bound the
success path has to beat is at least ten times the longest delay its test adds (a launch counts as 0.6 s, the latency the
proofs inject). A bound that has to expire is patched in only once every step that must come first is finished or asserted,
and what the test asserts tells that expiry apart from a correct early finish. A second worker, the ``rogue`` script below,
misbehaves on cue: it is how the client's answers to a worker that breaks the protocol, ignores ``stop`` or goes silent are
held. It logs every request it receives.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import dataclasses
import importlib.util
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive import host_client as hc
from probos.audio.expressive.host_client import (
    PLAY_STATUSES,
    REFUSAL_CODES,
    HostDescription,
    HostRefusal,
    MusicHostClient,
    PlayOutcome,
)
from probos.audio.expressive.phrase import Phrase, validate_phrase
from probos.audio.expressive.protocol import ERROR_CODES, decode_reply, encode_play, encode_request, run_contract
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path

REPO = Path(__file__).resolve().parents[1]
FAKE_PATH = REPO / "tests" / "fixtures" / "fake_musichost_worker.py"
WAIT_S = 30.0
PREMISE_S = 10.0
CLOCK_TOL_S = 0.1  # a timeout can only lengthen a call; a lower bound on it allows for the clock's tick, never for a delay
THREAD_PREFIX = "probos-music"
# BF-1106 (#2231): the base interpreter, so a test that runs on it does not depend on the launcher in front of it. On
# Windows the python.exe of a venv made by ``python -m venv`` or ``uv sync`` is CPython's venv launcher, which holds its
# own copy of the worker's output pipe until the worker's process ends. tests/test_ad1378_s1_listener.py names it the same way.
DIRECT_PYTHON = getattr(sys, "_base_executable", sys.executable)


def _load(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fake = _load("fake_musichost_worker_for_the_client", FAKE_PATH)

ROGUE_SOURCE = r'''
import json, os, sys, threading, time

PLAN = json.loads(os.environ["ROGUE_PLAN"])
LOG = os.environ["ROGUE_LOG"]
HELLO = {
    "engine": "rogue", "engine_version": "1", "instrument": "Rogue", "controls": ["expression"],
    "control_map": {"expression": "cc11"}, "control_rate_hz": 100, "legato_overlap_s": 0.0, "state_sha256": None,
    "pitch_range": [55, 100], "sample_rate": 48000, "output": "Rogue out", "exclusive": False, "max_peak_dbfs": -6.0,
}
OK = {
    "hello": HELLO,
    "play": {"played_s": 1.0, "peak_dbfs": -12.0, "peak_scaled": False, "control_events": 3, "started_ns": 1, "ended_ns": 2},
    "probe": {"effects": {"expression": {"rms_db_delta": 1.0, "centroid_hz_delta": 2.0, "param_moved": None}}},
    "stop": {}, "health": {"state": "idle"}, "shutdown": {},
}
out = sys.stdout.buffer
out_lock = threading.Lock()
state = {"playing": None, "calls": {}}


def log(entry):
    with open(LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def raw_line(data):
    with out_lock:
        out.write(data)
        out.flush()


def send(body):
    raw_line(json.dumps(body).encode("ascii") + b"\n")


def ok(request_id, fields):
    send({"v": 1, "id": request_id, "ok": True, **fields})


def refuse(request_id, code):
    send({"v": 1, "id": request_id, "ok": False, "error": code, "detail": "rogue says so"})


def late(request_id, op):
    ok(request_id, OK[op])
    log({"late_sent": request_id})


def plan_for(op):
    plan = PLAN.get(op, "ok")
    if isinstance(plan, list):
        position = state["calls"].get(op, 0)
        state["calls"][op] = position + 1
        plan = plan[min(position, len(plan) - 1)]
    return plan


def stop(request_id, plan):
    playing, state["playing"] = state["playing"], None
    if plan == "cancel_first" and playing:
        refuse(playing, "cancelled")
    if plan != "silent":
        ok(request_id, {})
    if plan == "ok" and playing:
        refuse(playing, "cancelled")
    if plan == "ack_only":
        state["playing"] = playing
    if plan == "late" and playing:
        threading.Timer(0.4, refuse, args=(playing, "cancelled")).start()


def respond(request):
    op, request_id = request["op"], request["id"]
    plan = plan_for(op)
    if op == "stop":
        stop(request_id, plan)
    elif plan == "ok":
        ok(request_id, OK[op])
        if op == "shutdown":
            os._exit(0)
    elif plan == "hang":
        state["playing"] = request_id
    elif plan == "exit":
        sys.stderr.write("rogue: stopping\n")
        sys.stderr.flush()
        os._exit(2)
    elif plan == "crash":
        sys.stderr.write("A" * 2000 + "TAIL-MARKER")
        sys.stderr.flush()
        os._exit(7)
    elif plan == "garbage":
        raw_line(b"this is not json\n")
    elif plan == "array":
        raw_line(b"[1, 2]\n")
    elif plan == "foreign":
        ok("f" * 32, OK[op])
    elif plan == "bad_type":
        send({"v": 1, "id": request_id, "ok": "yes"})
    elif plan == "empty_ok":
        ok(request_id, {})
    elif plan == "big":
        ok(request_id, {**OK[op], "pad": "x" * 5000})
    elif plan.startswith("padded:"):  # one complete reply object, then whitespace up to the given line length
        body = json.dumps({"v": 1, "id": request_id, "ok": True, **OK[op]}).encode("ascii")
        raw_line(body + b" " * (int(plan[7:]) - len(body) - 1) + b"\n")
    elif plan == "close_stdout":
        os.close(1)
        time.sleep(3600)
    elif plan.startswith("error:"):
        refuse(request_id, plan[6:])
    elif plan.startswith("held:"):  # the reply is sent once the file named after the colon exists
        def release_when(path=plan[5:]):
            while not os.path.exists(path):
                time.sleep(0.01)
            late(request_id, op)

        threading.Thread(target=release_when, daemon=True).start()


for raw in sys.stdin.buffer:
    request = json.loads(raw)
    log({"op": request["op"], "id": request["id"], "target": request.get("target")})
    respond(request)
'''


@dataclasses.dataclass(frozen=True)
class _Curve:
    name: str
    interp: str
    points: tuple[tuple[float, float], ...]


@dataclasses.dataclass(frozen=True)
class _Perf:
    """What ``encode_play`` reads from a performance: its curves and one join per note."""

    curves: tuple[_Curve, ...] = ()
    joins: tuple[bool, ...] = (False,)


def _phrase(total_s: float | None = None, pitch: str = "A4") -> Phrase:
    """One note at 240 bpm with no count-in: 0.25 s of music and the 1 s tail, validated against a wide range."""
    raw = {
        "tempo_bpm": 240, "key": "C", "count_in_beats": 0, "click": False,
        "notes": [{"pitch": pitch, "beat": 0, "beats": 1}],
    }
    phrase = validate_phrase(raw, pitch_range=(30, 110), max_seconds=45.0)
    assert isinstance(phrase, Phrase), phrase
    return phrase if total_s is None else dataclasses.replace(phrase, total_s=total_s)


class Wire:
    """What the client did to a worker, in order: each request line written and each kill. A position is a sequence number."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: list[tuple[str, dict[str, Any] | None]] = []

    def note(self, kind: str, request: dict[str, Any] | None = None) -> None:
        with self._lock:
            self._events.append((kind, request))

    def ops(self) -> list[str]:
        with self._lock:
            return [request["op"] for kind, request in self._events if kind == "write" and request is not None]

    def written(self, op: str, **fields: Any) -> int | None:
        """The position of the first line written with this ``op`` and these fields, or ``None``."""
        with self._lock:
            for position, (kind, request) in enumerate(self._events):
                if kind == "write" and request is not None and request["op"] == op and all(
                    request.get(name) == value for name, value in fields.items()
                ):
                    return position
        return None

    def killed(self) -> int | None:
        """The position of the first kill, or ``None``."""
        with self._lock:
            return next((position for position, (kind, _request) in enumerate(self._events) if kind == "kill"), None)

    def request(self, op: str) -> dict[str, Any]:
        with self._lock:
            return next(request for kind, request in self._events if kind == "write" and request is not None and request["op"] == op)


def _written_before_the_kill(wire: Wire, op: str, **fields: Any) -> bool:
    written, killed = wire.written(op, **fields), wire.killed()
    return written is not None and killed is not None and written < killed


class Host:
    """Clients over the double or the rogue; every spawn is recorded and every client is closed at teardown."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp_path = tmp_path
        self.monkeypatch = monkeypatch
        self.temp_root = tmp_path / "host-tmp"
        self.temp_root.mkdir()
        monkeypatch.setattr(tempfile, "tempdir", str(self.temp_root))  # the clients' private directories land here
        monkeypatch.setattr(hc, "STOP_GRACE_S", WAIT_S)  # no success path races these two; a test shrinks one only to
        monkeypatch.setattr(hc, "HEALTH_TIMEOUT_S", WAIT_S)  # hold the failure it names, after what must come first
        self.rogue_log = tmp_path / "rogue.log"
        self.record = tmp_path / "plays.jsonl"
        self.config = fake.write_host_config(tmp_path)
        self.spawns: list[tuple[list[str], dict[str, Any], subprocess.Popen[bytes]]] = []
        self.clients: list[MusicHostClient] = []
        real_popen = subprocess.Popen

        def spy(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
            proc = real_popen(argv, **kwargs)
            self.spawns.append((argv, kwargs, proc))
            return proc

        monkeypatch.setattr(subprocess, "Popen", spy)

    @property
    def procs(self) -> list[subprocess.Popen[bytes]]:
        return [proc for _argv, _kwargs, proc in self.spawns]

    def client(self, *options: str, plan: dict[str, Any] | None = None, **overrides: Any) -> MusicHostClient:
        """A client over the double run with ``options``, or (with ``plan``) over the rogue running that plan."""
        if plan is None:
            source = (
                "import runpy, sys\n"
                f"sys.argv[1:1] = {list(options)!r}\n"
                f"runpy.run_path({str(FAKE_PATH)!r}, run_name='__main__')\n"
            )
        else:
            self.monkeypatch.setenv("ROGUE_PLAN", json.dumps(plan))
            self.monkeypatch.setenv("ROGUE_LOG", str(self.rogue_log))
            source = ROGUE_SOURCE
        script = self.tmp_path / f"worker-{len(self.clients)}.py"
        script.write_text(source, encoding="utf-8")
        settings = {
            "python_path": sys.executable, "host_config_path": str(self.config), "worker_script": str(script), **overrides,
        }
        client = MusicHostClient(**settings)
        self.clients.append(client)
        return client

    def ops(self) -> list[dict[str, Any]]:
        if not self.rogue_log.exists():
            return []
        return [json.loads(line) for line in self.rogue_log.read_text(encoding="utf-8").splitlines() if line]

    def op_names(self) -> list[str]:
        return [entry["op"] for entry in self.ops() if "op" in entry]

    def record_writes(self) -> Wire:
        """Spy on ``_Worker.write``, the one call that puts a line on the pipe, and on ``_Worker.kill``.

        The worker's own log may lag the pipe, so it is never the evidence of a request sent once the client has killed
        or closed the worker on a bounded wait: this record is.
        """
        wire = Wire()
        real_write, real_kill = hc._Worker.write, hc._Worker.kill

        def write(worker: Any, line: bytes) -> None:
            real_write(worker, line)
            wire.note("write", json.loads(line))  # only a write that returned is a line sent

        def kill(worker: Any, reason: str, detail: str) -> Any:
            wire.note("kill")
            return real_kill(worker, reason, detail)

        self.monkeypatch.setattr(hc._Worker, "write", write)
        self.monkeypatch.setattr(hc._Worker, "kill", kill)
        return wire

    def temp_dirs(self) -> list[Path]:
        return sorted(self.temp_root.iterdir())

    def recorded_plays(self) -> list[dict[str, Any]]:
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text(encoding="utf-8").splitlines() if line]


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    harness = Host(tmp_path, monkeypatch)
    yield harness
    for client in harness.clients:
        client.close()


async def _until(predicate: Callable[[], bool], what: str) -> None:
    deadline = time.monotonic() + WAIT_S
    while not predicate():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        await asyncio.sleep(0.01)


async def _worker_state(client: MusicHostClient) -> str:
    """The worker's own answer to ``health`` (``idle`` or ``playing``), asked through the raw line API."""
    request_id, line = encode_request("health")
    return decode_reply(await asyncio.to_thread(client.exchange, line), request_id)["state"]


def _music_threads() -> list[str]:
    return [thread.name for thread in threading.enumerate() if thread.name.startswith(THREAD_PREFIX)]


async def _wind_down(task: asyncio.Task[Any], closer: threading.Thread, gate: threading.Event) -> None:
    """The failure path of a gated test: release the gate, let the closer finish, and settle the task."""
    gate.set()
    if closer.ident is not None:
        await asyncio.to_thread(closer.join, WAIT_S)
    await asyncio.wait({task}, timeout=WAIT_S)
    if not task.done():
        task.cancel()
        await asyncio.wait({task})
    if not task.cancelled():
        task.exception()  # retrieved, so a failed run is not also reported as a never-retrieved exception


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.levelno >= logging.WARNING]


# --------------------------------------------------------------------------- #
# Starting, the hello, health
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_lazy_start_then_hello_cached(host: Host) -> None:
    client = host.client()
    assert host.spawns == []  # constructing it starts nothing
    assert await client.health() is False
    assert host.spawns == []  # and health never spawns
    first = await client.describe()
    assert isinstance(first, HostDescription)
    assert len(host.spawns) == 1
    assert (first.engine, first.engine_version, first.instrument, first.state_sha256) == ("fake", "1", "Fake violin", None)
    assert first.controls == ("bow_pressure", "expression", "vibrato_depth", "vibrato_rate")
    assert dict(first.control_map) == {
        "bow_pressure": "cc2", "expression": "cc11", "vibrato_depth": "cc1", "vibrato_rate": "cc19",
    }
    assert first.pitch_range == (55, 100)
    assert (first.control_rate_hz, first.legato_overlap_s, first.sample_rate) == (100, 0.0, 48000)
    assert (first.output, first.exclusive, first.max_peak_dbfs) == ("Fake output", True, -6.0)
    assert await client.describe() is first  # asked once, cached for the worker's life
    assert len(host.spawns) == 1
    with pytest.raises(TypeError):
        first.control_map["x"] = "y"  # type: ignore[index]
    with pytest.raises(dataclasses.FrozenInstanceError):
        first.engine = "other"  # type: ignore[misc]
    assert hash(first) == hash(await client.describe())


@pytest.mark.asyncio
async def test_a_null_output_rate_is_described_as_the_absent_rate_is(host: Host) -> None:
    """``output.sample_rate: null`` (the device's own rate) must give a hello the client's codec accepts, as an absent key does."""
    output = {key: value for key, value in fake.HOST_CONFIG["output"].items() if key != "sample_rate"}
    described = {}
    for label, configured in (("absent", output), ("null", {**output, "sample_rate": None})):
        directory = host.tmp_path / f"rate-{label}"
        directory.mkdir()
        path = fake.write_host_config(directory, output=configured)
        assert ("sample_rate" in json.loads(path.read_text(encoding="utf-8"))["output"]) is (label == "null")
        described[label] = await host.client(host_config_path=str(path)).describe()
    for label, description in described.items():
        assert isinstance(description, HostDescription), f"{label}: {description!r}"
        assert type(description.sample_rate) is int and description.sample_rate > 0
    assert described["null"].sample_rate == described["absent"].sample_rate


@pytest.mark.asyncio
async def test_concurrent_first_use_spawns_once(host: Host) -> None:
    client = host.client()
    descriptions = await asyncio.gather(client.describe(), client.describe(), client.describe())
    assert descriptions[0] is descriptions[1] is descriptions[2]
    assert isinstance(descriptions[0], HostDescription)
    assert len(host.spawns) == 1
    again = host.client()
    described, played = await asyncio.gather(again.describe(), again.play(_phrase(), _Perf()))
    assert isinstance(described, HostDescription) and played.status == "played"
    assert len(host.spawns) == 2


@pytest.mark.asyncio
async def test_hello_is_dropped_when_the_worker_dies_and_asked_again(host: Host) -> None:
    client = host.client("--crash-at-note", "0")
    before = await client.describe()
    assert isinstance(before, HostDescription)
    assert (await client.play(_phrase(), _Perf())).status == "host_failed"
    after = await client.describe()
    assert isinstance(after, HostDescription) and after == before and after is not before
    assert len(host.spawns) == 2


@pytest.mark.asyncio
async def test_no_instrument_is_reported(host: Host) -> None:
    client = host.client("--no-instrument")
    refusal = await client.describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "no_instrument" and refusal.code in REFUSAL_CODES
    assert refusal.detail
    played = await client.play(_phrase(), _Perf())
    assert played.status == "no_instrument" and played.status in PLAY_STATUSES
    probed = await client.probe()
    assert isinstance(probed, HostRefusal) and probed.code == "no_instrument"
    assert len(host.spawns) == 1 and host.procs[0].poll() is None  # the refusal neither killed nor respawned the worker
    assert await client.health() is True


@pytest.mark.asyncio
async def test_no_instrument_hello_is_not_cached(host: Host) -> None:
    client = host.client(plan={"hello": ["error:no_instrument", "ok"]})
    refusal = await client.describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "no_instrument"
    description = await client.describe()  # the same worker is asked again, and now answers
    assert isinstance(description, HostDescription) and description.engine == "rogue"
    assert len(host.spawns) == 1 and host.op_names() == ["hello", "hello"]


@pytest.mark.asyncio
async def test_health_never_spawns_and_is_answered_mid_play(host: Host) -> None:
    client = host.client("--hang", "--record", str(host.record))
    assert await client.health() is False and host.spawns == []
    hello = await client.describe()
    task = asyncio.create_task(client.play(_phrase(), _Perf()))
    await _until(lambda: bool(host.recorded_plays()), "the play to reach the engine")
    assert await _worker_state(client) == "playing"
    assert await client.health() is True  # answered by the worker while it plays
    assert await asyncio.wait_for(client.describe(), WAIT_S) is hello  # and the cached hello is returned
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


@pytest.mark.asyncio
async def test_health_is_false_when_the_worker_stays_silent_and_a_late_reply_is_no_violation(
    host: Host, monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = host.tmp_path / "release-the-late-reply"
    client = host.client(plan={"health": ["silent", f"held:{release}", "ok"]})
    assert isinstance(await client.describe(), HostDescription)  # premise: up, so only the health waits are timed
    monkeypatch.setattr(hc, "HEALTH_TIMEOUT_S", 0.2)
    assert await client.health() is False  # silent
    assert await client.health() is False  # the reply is held back, so it can only come after the wait has ended
    release.touch()  # the held reply is sent now
    await _until(lambda: any("late_sent" in entry for entry in host.ops()), "the late reply to be sent")
    monkeypatch.setattr(hc, "HEALTH_TIMEOUT_S", WAIT_S)
    assert await client.health() is True  # the worker was neither killed nor confused by the late line
    assert len(host.spawns) == 1


# --------------------------------------------------------------------------- #
# Play
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("option", "peak", "scaled"), [("-12.0", -12.0, False), ("-3.0", -3.0, True), ("none", None, False)],
)
async def test_play_reports_the_peak_and_the_control_events(
    host: Host, option: str, peak: float | None, scaled: bool,
) -> None:
    client = host.client("--peak-dbfs", option, "--record", str(host.record))
    phrase = _phrase()
    performance = _Perf(curves=(_Curve("expression", "linear", ((0.0, 0.2), (0.5, 0.8))),))
    outcome = await client.play(phrase, performance)
    assert outcome.status == "played" and outcome.detail == ""
    assert (outcome.peak_dbfs, outcome.peak_scaled) == (peak, scaled)
    assert outcome.played_s == pytest.approx(phrase.total_s)
    [recorded] = host.recorded_plays()
    assert outcome.control_events == len(recorded["control_events"]) > 0
    assert recorded["phrase"] == encode_play(phrase, performance)  # the worker was sent exactly what the protocol encodes


@pytest.mark.asyncio
async def test_worker_reported_errors_degrade_without_killing_the_worker(host: Host, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    client = host.client()
    unmapped = _Perf(curves=(_Curve("no_such_control", "linear", ((0.0, 0.5),)),))
    refused = await client.play(_phrase(), unmapped)
    assert refused.status == "host_failed" and refused.detail.startswith("unknown_control: ")
    outside = await client.play(_phrase(pitch="E2"), _Perf())  # validated against a wider range than host.json's
    assert outside.status == "host_failed" and outside.detail.startswith("out_of_range: ")
    assert (await client.play(_phrase(), _Perf())).status == "played"
    assert len(host.spawns) == 1
    assert len([message for message in _warnings(caplog) if "could not play" in message]) == 2


@pytest.mark.asyncio
async def test_worker_error_codes_map_to_play_statuses(host: Host) -> None:
    codes = list(ERROR_CODES)
    client = host.client(plan={"play": [f"error:{code}" for code in codes]})
    for code in codes:
        outcome = await client.play(_phrase(), _Perf())
        expected = (
            PlayOutcome(code, detail="rogue says so")
            if code in ("busy", "cancelled", "no_instrument")
            else PlayOutcome("host_failed", detail=f"{code}: rogue says so")
        )
        assert outcome == expected and outcome.status in PLAY_STATUSES
    assert len(host.spawns) == 1 and host.procs[0].poll() is None  # a worker-reported error never ends the worker


@pytest.mark.asyncio
async def test_play_value_error_from_the_wire_propagates_without_a_spawn(host: Host) -> None:
    client = host.client()
    with pytest.raises(ValueError):
        await client.play(_phrase(), _Perf(joins=()))  # one join per note is the caller's duty
    assert host.spawns == []


@pytest.mark.asyncio
async def test_a_second_play_or_probe_while_one_runs_is_busy_at_once(host: Host) -> None:
    client = host.client(plan={"play": "hang"})
    first = asyncio.create_task(client.play(_phrase(), _Perf()))
    await _until(lambda: "play" in host.op_names(), "the first play to reach the worker")
    second = await client.play(_phrase(), _Perf())
    assert second.status == "busy" and second.detail
    refusal = await client.probe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "busy"
    assert not first.done()
    assert host.op_names() == ["hello", "play"]  # the busy answers came from the client: nothing reached the worker
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    assert len(host.spawns) == 1


@pytest.mark.asyncio
async def test_play_deadline_sends_stop_then_kills(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 0.2)
    monkeypatch.setattr(hc, "STOP_GRACE_S", 3.0)  # the worker reads the stop well inside it, and then ignores it
    sent = host.record_writes()
    client = host.client(plan={"play": "hang", "stop": "ack_only"})
    outcome = await client.play(_phrase(total_s=0.3), _Perf())  # the deadline is 0.3 + 0.2 s
    assert outcome.status == "timeout" and outcome.status in PLAY_STATUSES
    assert sent.ops() == ["hello", "play", "stop"]  # what the client sent, not what the worker logged
    assert _written_before_the_kill(sent, "stop", target=sent.request("play")["id"]), "the stop was not written before the kill"
    host.procs[0].wait(timeout=WAIT_S)  # killed: it never answered the play


@pytest.mark.asyncio
async def test_play_deadline_with_a_worker_that_honours_stop_keeps_it(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 0.2)
    client = host.client("--hang")
    outcome = await client.play(_phrase(total_s=0.3), _Perf())
    assert outcome.status == "timeout"
    assert await _worker_state(client) == "idle"  # stopped, not killed: a killed worker would have been respawned by now
    assert len(host.spawns) == 1 and host.procs[0].poll() is None


@pytest.mark.asyncio
async def test_play_deadline_waits_for_a_slow_stop_before_it_kills(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 0.2)
    client = host.client(plan={"play": "hang", "stop": "late"})  # acknowledges at once, ends the phrase 0.4 s later
    assert (await client.play(_phrase(total_s=0.3), _Perf())).status == "timeout"
    assert await client.health() is True  # still the same worker: STOP_GRACE_S allowed for the slow stop
    assert len(host.spawns) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("order", ["ok", "cancel_first"])
async def test_stop_acknowledgement_and_cancelled_reply_come_in_either_order(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, order: str,
) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 0.2)
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    client = host.client(plan={"play": "hang", "stop": order})
    assert (await client.play(_phrase(total_s=0.3), _Perf())).status == "timeout"
    assert await client.health() is True
    assert len(host.spawns) == 1 and host.procs[0].poll() is None
    assert not [message for message in _warnings(caplog) if "protocol" in message]


@pytest.mark.asyncio
async def test_play_deadline_is_the_phrase_seconds_plus_the_margin(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 10.0)
    client = host.client("--time-scale", "0.5")  # the music takes about 0.6 s of wall time: under a tenth of the deadline
    outcome = await client.play(_phrase(total_s=0.1), _Perf())  # its stated length is 0.1 s: only the margin lets it finish
    assert outcome.status == "played"


@pytest.mark.asyncio
async def test_play_deadline_is_exactly_the_phrase_seconds_plus_the_margin(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", WAIT_S)  # far beyond the play's wall time: only the exact value is asserted
    client = host.client()
    assert isinstance(await client.describe(), HostDescription)  # premise: started, so the spy sees the play's waits only
    timeouts: list[float | None] = []

    class SpyAsyncio:
        """``hc.asyncio`` with ``wait``, the call that consumes every timeout the client sets, recorded on its way through."""

        def __getattr__(self, name: str) -> Any:
            return getattr(asyncio, name)

        async def wait(self, fs: Any, *, timeout: float | None = None) -> Any:
            timeouts.append(timeout)
            return await asyncio.wait(fs, timeout=timeout)

    monkeypatch.setattr(hc, "asyncio", SpyAsyncio())
    phrase = _phrase(total_s=0.4)
    assert (await client.play(phrase, _Perf())).status == "played"
    # _ready waits on the cached hello for HELLO_TIMEOUT_S; the play's reply is the only other wait the client makes
    assert [timeout for timeout in timeouts if timeout != hc.HELLO_TIMEOUT_S] == [phrase.total_s + hc.RENDER_MARGIN_S]


@pytest.mark.asyncio
async def test_play_deadline_counts_the_phrase_seconds(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 0.2)
    client = host.client("--time-scale", "0.5")  # the music takes about 0.6 s of wall time, past the margin alone
    outcome = await client.play(_phrase(total_s=10.0), _Perf())  # the deadline is 10.0 + 0.2 s: over ten times the music
    assert outcome.status == "played"


@pytest.mark.asyncio
async def test_stop_never_overtakes_the_write_of_the_play_it_names(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    real_pool = concurrent.futures.ThreadPoolExecutor
    monkeypatch.setattr(concurrent.futures, "ThreadPoolExecutor", lambda **kwargs: real_pool(**{**kwargs, "max_workers": 4}))
    real_write = hc._Worker.write
    writing, release, play_written = threading.Event(), threading.Event(), threading.Event()

    def slow_write(self: Any, line: bytes) -> None:
        if b'"op":"play"' in line:
            writing.set()
            release.wait(WAIT_S)  # held until the test has seen the client enter its interrupt
            real_write(self, line)
            play_written.set()
            return
        real_write(self, line)

    monkeypatch.setattr(hc._Worker, "write", slow_write)
    monkeypatch.setattr(hc, "STOP_GRACE_S", WAIT_S)  # the interrupt waits for the write held above; the hold must not outlast it
    client = host.client(plan={"play": "hang"})
    await client.describe()
    submitted: list[tuple[str, bool]] = []  # (op, whether the play's write had finished) at each submission
    interrupted = asyncio.Event()
    real_submit, real_interrupt = client._submit_write, client._interrupt

    def spy_submit(worker: Any, line: bytes) -> Any:
        submitted.append((json.loads(line)["op"], play_written.is_set()))
        return real_submit(worker, line)

    async def spy_interrupt(*args: Any) -> None:
        interrupted.set()
        await real_interrupt(*args)

    monkeypatch.setattr(client, "_submit_write", spy_submit)
    monkeypatch.setattr(client, "_interrupt", spy_interrupt)
    task = asyncio.create_task(client.play(_phrase(), _Perf()))
    try:
        await _until(writing.is_set, "the play's write to begin")
        assert not play_written.is_set(), "premise: the play's write is still blocked when the cancel arrives"
        task.cancel()
        await asyncio.wait_for(interrupted.wait(), PREMISE_S)  # a positive signal, never the outcome under test
    finally:
        release.set()
    with pytest.raises(asyncio.CancelledError):
        await task
    ops = host.ops()
    assert [entry["op"] for entry in ops] == ["hello", "play", "stop"]
    assert ops[2]["target"] == ops[1]["id"]
    assert [op for op, _finished in submitted] == ["play", "stop"]
    assert ("stop", True) in submitted, f"the stop was submitted before the play's write had finished: {submitted}"


@pytest.mark.asyncio
async def test_cancelled_caller_sends_stop_and_reraises(host: Host) -> None:
    client = host.client("--hang", "--record", str(host.record))
    task = asyncio.create_task(client.play(_phrase(), _Perf()))
    await _until(lambda: bool(host.recorded_plays()), "the play to reach the engine")
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await _worker_state(client) == "idle"  # the stop reached the worker and ended the phrase; it was not killed
    assert len(host.spawns) == 1 and host.procs[0].poll() is None


@pytest.mark.asyncio
async def test_cancelled_caller_kills_a_worker_that_does_not_stop(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "STOP_GRACE_S", 3.0)  # the worker reads the stop well inside it, and then ignores it
    sent = host.record_writes()
    client = host.client(plan={"play": "hang", "stop": "ack_only"})
    task = asyncio.create_task(client.play(_phrase(), _Perf()))
    await _until(lambda: "play" in host.op_names(), "the play to reach the worker")
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert sent.ops() == ["hello", "play", "stop"]  # what the client sent, not what the worker logged
    assert _written_before_the_kill(sent, "stop", target=sent.request("play")["id"]), "the stop was not written before the kill"
    host.procs[0].wait(timeout=WAIT_S)


@pytest.mark.asyncio
async def test_crash_mid_play_is_host_failed_and_next_call_restarts(host: Host, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=hc.logger.name)
    client = host.client("--crash-at-note", "0")
    assert isinstance(await client.describe(), HostDescription)
    outcome = await client.play(_phrase(), _Perf())
    assert outcome == PlayOutcome("host_failed", detail=outcome.detail) and outcome.detail
    assert "fake engine" not in outcome.detail and not any(ch.isdigit() for ch in outcome.detail)
    exits = [message for message in _warnings(caplog) if "exited" in message]
    assert len(exits) == 1 and "(code 9)" in exits[0] and "fake engine" in exits[0]  # the exit code and stderr: the log only
    assert isinstance(await client.describe(), HostDescription)  # the next call respawns
    assert len(host.spawns) == 2
    await _until(lambda: len(host.temp_dirs()) == 1, "the dead worker's directory to be removed")


@pytest.mark.asyncio
async def test_stderr_tail_in_the_log_is_cut_to_500_bytes_and_stays_out_of_the_outcome(
    host: Host, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    client = host.client(plan={"play": "crash"})
    outcome = await client.play(_phrase(), _Perf())
    assert outcome.status == "host_failed" and "TAIL-MARKER" not in outcome.detail and "A" * 10 not in outcome.detail
    [exit_line] = [message for message in _warnings(caplog) if "exited" in message]
    assert "(code 7)" in exit_line and "TAIL-MARKER" in exit_line  # the end of stderr, not its start
    assert 0 < exit_line.count("A") <= hc.STDERR_TAIL_BYTES


# --------------------------------------------------------------------------- #
# Probe
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_probe_returns_the_effects_mapping(host: Host) -> None:
    client = host.client()
    everything = await client.probe()
    assert isinstance(everything, dict) and set(everything) == {"bow_pressure", "expression", "vibrato_depth", "vibrato_rate"}
    assert everything["expression"] == {"rms_db_delta": 6.0, "centroid_hz_delta": 150.0, "param_moved": None}
    only = await client.probe(["expression"])
    assert isinstance(only, dict) and set(only) == {"expression"}
    refusal = await client.probe(["no_such_control"])
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_failed" and refusal.detail.startswith("unknown_control: ")
    assert len(host.spawns) == 1


@pytest.mark.asyncio
async def test_probe_without_engine_support_is_unsupported(host: Host) -> None:
    refusal = await host.client("--no-probe").probe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "unsupported" and refusal.code in REFUSAL_CODES


@pytest.mark.asyncio
async def test_worker_error_codes_map_to_probe_refusals(host: Host) -> None:
    codes = list(ERROR_CODES)
    client = host.client(plan={"probe": [f"error:{code}" for code in codes]})
    for code in codes:
        result = await client.probe(["expression"])
        keeps = code in ("busy", "no_instrument", "unsupported")
        assert result == HostRefusal(code if keeps else "host_failed", "rogue says so" if keeps else f"{code}: rogue says so")
        assert isinstance(result, HostRefusal) and result.code in REFUSAL_CODES
    assert len(host.spawns) == 1 and host.procs[0].poll() is None


@pytest.mark.asyncio
async def test_probe_that_never_answers_times_out_and_kills_the_worker(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    client = host.client(plan={"probe": "silent"})
    assert isinstance(await client.describe(), HostDescription)  # premise: up, so only the probe's wait is timed
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 0.3)
    refusal = await client.probe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "timeout" and refusal.code in REFUSAL_CODES
    host.procs[0].wait(timeout=WAIT_S)


# --------------------------------------------------------------------------- #
# Nothing the worker sends is trusted
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["garbage", "array", "foreign", "bad_type", "empty_ok", "big"])
async def test_protocol_violation_in_a_play_kills_the_worker_and_answers_host_failed(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, kind: str,
) -> None:
    monkeypatch.setattr(hc, "MAX_REPLY_BYTES", 1000)
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 10.0)  # the violation is answered at once; a client that misses it fails in seconds
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    client = host.client(plan={"play": kind})
    outcome = await client.play(_phrase(), _Perf())
    assert outcome.status == "host_failed"
    host.procs[0].wait(timeout=WAIT_S)  # killed
    messages = _warnings(caplog)
    assert any("broke the protocol" in message for message in messages)
    assert all(len(message) < 400 for message in messages)  # never the raw line beyond a short repr
    assert isinstance(await client.describe(), HostDescription)  # the next call respawns
    assert len(host.spawns) == 2


@pytest.mark.asyncio
async def test_a_valid_reply_object_padded_past_the_reply_bound_is_a_violation(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "RENDER_MARGIN_S", 10.0)  # likewise: answered at once, and a miss fails in seconds
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    # The bounded read returns the whole object plus its padding, which is valid JSON: only the length check refuses it.
    client = host.client(plan={"play": f"padded:{hc.MAX_REPLY_BYTES + 100}"})
    outcome = await client.play(_phrase(), _Perf())
    assert outcome.status == "host_failed"
    host.procs[0].wait(timeout=WAIT_S)  # killed
    assert any("broke the protocol" in message for message in _warnings(caplog))


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["garbage", "foreign", "bad_type", "empty_ok"])
async def test_protocol_violation_in_the_hello_is_host_unavailable(
    host: Host, monkeypatch: pytest.MonkeyPatch, kind: str,
) -> None:
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 10.0)  # a client that misses the violation fails in seconds, not minutes
    client = host.client(plan={"hello": kind})
    refusal = await asyncio.wait_for(client.describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)


@pytest.mark.asyncio
async def test_a_bug_handling_the_hello_degrades_instead_of_hanging(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(reply: dict[str, Any]) -> HostDescription:
        raise RuntimeError("a bug")

    monkeypatch.setattr(hc, "_describe", broken)
    refusal = await asyncio.wait_for(host.client().describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)


@pytest.mark.asyncio
async def test_a_bug_in_the_reader_wakes_the_waiters_and_stops_the_host(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(self: Any, raw: bytes) -> str | None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(hc._Worker, "_deliver", broken)
    refusal = await asyncio.wait_for(host.client().describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)


# --------------------------------------------------------------------------- #
# Starting can fail
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_exit_before_the_hello_is_host_unavailable_with_the_first_stderr_line_logged(
    host: Host, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    refusal = await host.client(plan={"hello": "exit"}).describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    assert any("before it was ready" in message and "rogue: stopping" in message for message in _warnings(caplog))


@pytest.mark.asyncio
async def test_the_real_worker_without_an_engine_exits_2_and_the_host_is_unavailable(
    host: Host, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    monkeypatch.chdir(host.tmp_path)  # paths are anchored to the install, never to the working directory
    client = MusicHostClient(python_path=sys.executable, host_config_path=str(host.config))  # the default worker_script
    host.clients.append(client)
    refusal = await client.describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    [(argv, kwargs, proc)] = host.spawns
    assert argv == [
        str(resolve_executable_path(sys.executable)), "-I", str(anchor_install_path("scripts/musichost_worker.py")),
        "--host-config", str(anchor_install_path(str(host.config))),
    ]
    assert not Path(argv[2]).is_relative_to(host.tmp_path)
    assert kwargs["stdin"] == subprocess.PIPE and kwargs["stdout"] == subprocess.PIPE
    assert kwargs["env"] == dict(os.environ) and kwargs["env"] is not os.environ  # trusted_command_env(): a copy
    assert Path(kwargs["stderr"].name).parent.parent == host.temp_root  # a file in the client's private directory
    assert any("engine fake is not available in this build" in message for message in _warnings(caplog))
    assert proc.wait(timeout=WAIT_S) == 2


@pytest.mark.asyncio
async def test_a_missing_interpreter_is_host_unavailable_without_a_launch(host: Host) -> None:
    client = host.client(python_path=str(host.tmp_path / "no" / "such" / "python"))
    refusal = await client.describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    assert host.spawns == []


@pytest.mark.asyncio
async def test_hello_timeout_kills_the_worker_and_the_next_call_respawns(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 6.0)  # 10 times a 0.6 s launch, then the silence; what ends the call is asserted below
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    sent = host.record_writes()
    client = host.client(plan={"hello": "silent"})
    started = time.monotonic()
    task = asyncio.create_task(client.describe())
    await _until(lambda: task.done() or "hello" in host.op_names(), "the silent worker to read the hello")
    refusal = await asyncio.wait_for(task, WAIT_S)
    elapsed = time.monotonic() - started
    assert len(host.spawns) == 1 and sent.ops() == ["hello"], "the hello was not sent to a single worker"
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    # only the timeout ends the call this way: a worker that exited early would have ended it sooner, and for another reason
    assert elapsed >= hc.HELLO_TIMEOUT_S - CLOCK_TOL_S, f"the call ended after {elapsed:.2f} s, before the hello timeout"
    assert refusal.detail == "the music host did not answer hello within 6 s"
    assert any("did not answer hello within 6 s; stopping it" in message for message in _warnings(caplog))
    host.procs[0].wait(timeout=WAIT_S)
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", WAIT_S)
    monkeypatch.setenv("ROGUE_PLAN", "{}")  # the respawned worker answers
    assert isinstance(await client.describe(), HostDescription)
    assert len(host.spawns) == 2


@pytest.mark.asyncio
async def test_a_worker_that_closes_its_output_but_keeps_running_is_killed(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hc, "_REAP_S", 0.2)
    client = host.client(plan={"hello": "close_stdout"}, python_path=DIRECT_PYTHON)  # BF-1106: no launcher holds the pipe
    refusal = await asyncio.wait_for(client.describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)


@pytest.mark.process_timing(
    reason="BF-1106 (#2231): a real worker must start and be stopped inside the 6 s hello deadline, and its process must end and the shutdown call return inside the test's 30 s waits"
)
@pytest.mark.asyncio
async def test_a_worker_that_closes_its_output_is_stopped_by_the_hello_deadline_at_the_latest(
    host: Host, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BF-1106 (#2231): the bound the client states for such a worker, on the interpreter the suite runs under.

    Behind CPython's venv launcher the end of output does not come while the worker runs, and the hello deadline stops it;
    on a direct interpreter, or behind uv's launcher, the end comes first and the reader stops it. Either way the call
    answers ``host_unavailable``, the process the client started ends, and the client's shutdown call returns within the
    test's wait, which it does only once nothing holds the worker's output pipe. Behind a launcher that process is the
    launcher; whether the interpreter behind it ends too is the launcher's own affair (its job object), not shown here."""
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 6.0)  # 10 times a 0.6 s launch, as in the hello-timeout test above
    client = host.client(plan={"hello": "close_stdout"})  # sys.executable, whichever kind of interpreter it is
    refusal = await asyncio.wait_for(client.describe(), WAIT_S)
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    host.procs[0].wait(timeout=WAIT_S)
    # on this thread: a reader that never returns meets the per-test timeout, not the interpreter's exit
    started = time.monotonic()
    client.close()
    took = time.monotonic() - started
    assert took < WAIT_S, f"the shutdown call took {took:.1f} s: something held the worker's output pipe"


@pytest.mark.asyncio
async def test_restart_budget_refuses_without_spawning(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "MAX_RESTARTS", 2)
    monkeypatch.setattr(hc, "RESTART_WINDOW_S", 100.0)
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    now = [1000.0]
    client = host.client(plan={"hello": "exit"}, clock=lambda: now[0])  # every spawn exits at once
    assert (await client.describe()).code == "host_unavailable"  # spawn 1, at 1000
    now[0] = 1050.0
    assert (await client.describe()).code == "host_unavailable"  # spawn 2, at 1050
    assert len(host.spawns) == 2
    now[0] = 1099.0  # spawn 1 is still inside the window
    refused = await client.describe()
    assert isinstance(refused, HostRefusal) and refused.code == "host_unavailable" and "already started" in refused.detail
    assert (await client.play(_phrase(), _Perf())).status == "host_unavailable"
    assert (await client.probe()).code == "host_unavailable"
    assert len(host.spawns) == 2  # refused without spawning
    assert any("will not start again" in message for message in _warnings(caplog))
    now[0] = 1100.0  # exactly the window after spawn 1: it no longer counts, spawn 2 still does
    assert (await client.describe()).code == "host_unavailable"
    assert len(host.spawns) == 3
    assert "already started" in (await client.describe()).detail  # spawns at 1050 and 1100 fill the window again
    assert len(host.spawns) == 3


# --------------------------------------------------------------------------- #
# Closing
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_close_is_idempotent_and_kills(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "SHUTDOWN_WAIT_S", WAIT_S)  # the worker exits when asked; its exit is never raced
    caplog.set_level(logging.INFO, logger=hc.logger.name)
    client = host.client()
    assert isinstance(await client.describe(), HostDescription)
    assert _music_threads() and len(host.temp_dirs()) == 1
    client.close()
    client.close()
    assert len([message for message in caplog.messages if "client closed" in message]) == 1  # the second close did nothing
    assert client.closed is True
    assert host.procs[0].returncode == 0  # asked to shut down, and it did, before close returned
    assert host.temp_dirs() == [] and _music_threads() == []  # the directory is removed and no thread outlives close
    assert await client.describe() == HostRefusal("host_unavailable", hc._CLOSED)
    assert (await client.play(_phrase(), _Perf())).status == "host_unavailable"
    refusal = await client.probe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    assert await client.health() is False
    with pytest.raises(OSError):
        client.exchange(encode_request("health")[1])
    assert len(host.spawns) == 1  # nothing spawns after close


@pytest.mark.asyncio
async def test_close_kills_a_worker_that_ignores_shutdown(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "SHUTDOWN_WAIT_S", 1.0)  # the shutdown reaches the worker well inside it, and the worker ignores it
    monkeypatch.setattr(hc, "_REAP_S", 20.0)  # the reader's patience is 60 s: sitting it out cannot pass for the kill
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    sent = host.record_writes()
    client = host.client(plan={"shutdown": "silent"})
    assert isinstance(await client.describe(), HostDescription)  # premise: up, so only the shutdown wait is timed
    started = time.monotonic()
    client.close()
    elapsed = time.monotonic() - started
    assert elapsed < 30.0  # it kills after its 1 s wait, not after the 60 s patience: a caller stalled up to about 29 s (29 times the wait) still passes
    assert elapsed >= hc.SHUTDOWN_WAIT_S - CLOCK_TOL_S  # it waited out the shutdown: a worker that exited when asked ends sooner
    assert sent.ops() == ["hello", "shutdown"]  # what the client sent, not what the worker logged
    assert _written_before_the_kill(sent, "shutdown"), "the shutdown was not written before the kill"
    code = host.procs[0].poll()
    # Popen.kill() is TerminateProcess(handle, 1) on this host, so a kill leaves code 1 (a signal, negative, elsewhere); an
    # exit when asked is 0. _retire kills on every path, so the kill having happened proves nothing: the code does.
    assert code is not None and code != 0
    assert any("did not exit when asked" in message for message in _warnings(caplog))
    assert host.temp_dirs() == [] and _music_threads() == []


@pytest.mark.asyncio
async def test_close_during_a_play_answers_cancelled(host: Host) -> None:
    client = host.client("--hang", "--record", str(host.record))
    task = asyncio.create_task(client.play(_phrase(), _Perf()))
    await _until(lambda: bool(host.recorded_plays()), "the play to reach the engine")
    client.close()
    outcome = await asyncio.wait_for(task, WAIT_S)
    assert outcome.status == "cancelled" and outcome.status in PLAY_STATUSES
    assert host.procs[0].poll() is not None and _music_threads() == []


@pytest.mark.asyncio
async def test_close_never_raises(host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    client = host.client()
    await client.describe()

    def broken(self: Any, worker: Any) -> None:
        raise RuntimeError("a bug")

    monkeypatch.setattr(MusicHostClient, "_retire", broken)
    try:
        client.close()
        assert client.closed and _music_threads() == []
        assert any("did not stop cleanly" in record.getMessage() for record in caplog.records)
    finally:
        host.procs[0].kill()
        host.procs[0].wait(timeout=WAIT_S)


# --------------------------------------------------------------------------- #
# Threads
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_runs_off_the_voice_executor(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, set[str]] = {"spawn": set(), "write": set(), "read": set()}
    real_write, real_read = hc._Worker.write, hc._Worker.read_replies
    real_popen = subprocess.Popen

    def popen(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        seen["spawn"].add(threading.current_thread().name)
        return real_popen(argv, **kwargs)

    def write(self: Any, line: bytes) -> None:
        seen["write"].add(threading.current_thread().name)
        real_write(self, line)

    def read(self: Any) -> None:
        seen["read"].add(threading.current_thread().name)
        real_read(self)

    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(hc._Worker, "write", write)
    monkeypatch.setattr(hc._Worker, "read_replies", read)
    loop_thread = threading.current_thread().name
    loop = asyncio.get_running_loop()
    jam, gate = concurrent.futures.ThreadPoolExecutor(max_workers=1), threading.Event()
    loop.set_default_executor(jam)  # the loop's own pool is stuck: the client must not need it
    blocker = loop.run_in_executor(None, gate.wait)
    client = host.client()
    try:
        assert (await asyncio.wait_for(client.play(_phrase(), _Perf()), WAIT_S)).status == "played"
        assert await asyncio.wait_for(client.health(), WAIT_S) is True
        client.close()
    finally:
        gate.set()
        await blocker
        jam.shutdown()
    assert all(seen.values())
    for kind, names in seen.items():
        assert all(name.startswith(THREAD_PREFIX) for name in names), (kind, names)
        assert loop_thread not in names and not any(name.startswith("probos-voice") for name in names)
    assert len(seen["write"] | seen["read"] | seen["spawn"]) <= 2  # its own executor of two threads


# --------------------------------------------------------------------------- #
# The raw line API
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("options", [(), ("--no-probe",)], ids=["probe", "no-probe"])
def test_contract_checks_pass_against_the_double(host: Host, options: tuple[str, ...]) -> None:
    client = host.client(*options)
    assert run_contract(client) == []


def test_exchange_returns_the_raw_reply_line_for_its_id(host: Host) -> None:
    client = host.client()
    request_id, line = encode_request("health")
    raw = client.exchange(line)
    assert isinstance(raw, bytes) and raw.endswith(b"\n")
    assert decode_reply(raw, request_id)["state"] == "idle"
    with pytest.raises(ValueError):
        client.exchange(b'{"v": 1, "op": "health"}\n')  # no id to route the reply by
    client.close()
    with pytest.raises(OSError):
        client.exchange(line)
    assert len(host.spawns) == 1


def test_exchange_on_a_host_without_an_instrument_raises_os_error(host: Host) -> None:
    with pytest.raises(OSError, match="no_instrument"):
        host.client("--no-instrument").exchange(encode_request("health")[1])


def test_exchange_that_is_never_answered_times_out_and_kills_the_worker(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    client = host.client(plan={"health": "silent"})
    client.exchange(encode_request("probe", controls=None)[1])  # starts the worker, generously
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 0.3)
    with pytest.raises(TimeoutError):
        client.exchange(encode_request("health")[1])
    host.procs[0].wait(timeout=WAIT_S)


def test_exchange_hello_timeout_kills_the_worker(
    host: Host, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(hc, "HELLO_TIMEOUT_S", 6.0)  # 10 times a 0.6 s launch, then the silence; what ends the call is asserted below
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    sent = host.record_writes()
    started = time.monotonic()
    with pytest.raises(TimeoutError, match="did not answer hello within 6 s"):
        host.client(plan={"hello": "silent"}).exchange(encode_request("health")[1])
    elapsed = time.monotonic() - started
    assert len(host.spawns) == 1 and sent.ops() == ["hello"], "the hello was not sent to a single worker"
    # only the timeout ends the call this way: a worker that exited early would have ended it sooner, and for another reason
    assert elapsed >= hc.HELLO_TIMEOUT_S - CLOCK_TOL_S, f"the call ended after {elapsed:.2f} s, before the hello timeout"
    assert any("did not answer hello within 6 s; stopping it" in message for message in _warnings(caplog))
    host.procs[0].wait(timeout=WAIT_S)


def test_exchange_to_a_worker_that_dies_raises_os_error(host: Host) -> None:
    with pytest.raises(OSError, match="stopped"):
        host.client(plan={"health": "crash"}).exchange(encode_request("health")[1])


# --------------------------------------------------------------------------- #
# Failures the host can meet on its way up or down
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_a_worker_that_dies_mid_probe_is_host_failed(host: Host) -> None:
    refusal = await host.client(plan={"probe": "crash"}).probe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_failed" and refusal.code in REFUSAL_CODES


@pytest.mark.asyncio
async def test_close_during_a_probe_is_host_unavailable(host: Host) -> None:
    client = host.client(plan={"probe": "silent"})
    task = asyncio.create_task(client.probe())
    await _until(lambda: "probe" in host.op_names(), "the probe to reach the worker")
    client.close()
    assert await asyncio.wait_for(task, WAIT_S) == HostRefusal("host_unavailable", hc._CLOSED)


@pytest.mark.asyncio
async def test_health_is_false_when_the_worker_is_lost_as_it_is_asked(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    client = host.client("--crash-at-note", "0")
    await client.describe()
    assert (await client.play(_phrase(), _Perf())).status == "host_failed"
    monkeypatch.setattr(hc._Worker, "alive", property(lambda self: True))  # it died after health looked
    assert await client.health() is False


@pytest.mark.asyncio
@pytest.mark.parametrize("phase", ["hello", "play", "exchange", "exchange-closed"])
async def test_a_closed_input_pipe_ends_the_host_and_is_reported(
    host: Host, monkeypatch: pytest.MonkeyPatch, phase: str,
) -> None:
    op = {"hello": "hello", "play": "play", "exchange": "health", "exchange-closed": "health"}[phase]
    real_write = hc._Worker.write

    def write(self: Any, line: bytes) -> None:
        if f'"op":"{op}"'.encode() in line:
            raise ValueError("write to closed file") if phase == "exchange-closed" else BrokenPipeError("the pipe is closed")
        real_write(self, line)

    monkeypatch.setattr(hc._Worker, "write", write)
    client = host.client()
    if phase == "hello":
        assert (await client.describe()).code == "host_unavailable"
    elif phase == "play":
        assert (await client.play(_phrase(), _Perf())).status == "host_failed"
    else:
        with pytest.raises(OSError):
            await asyncio.to_thread(client.exchange, encode_request("health")[1])
    host.procs[0].wait(timeout=WAIT_S)  # the host whose input is gone is stopped


@pytest.mark.asyncio
async def test_a_hello_refused_with_another_code_is_host_unavailable(host: Host) -> None:
    client = host.client(plan={"hello": "error:device_unavailable"})
    assert await client.describe() == HostRefusal("host_unavailable", "device_unavailable: rogue says so")
    assert len(host.spawns) == 1 and host.procs[0].poll() is None  # a worker-reported error never ends the worker


@pytest.mark.asyncio
async def test_an_unrepresentable_path_is_host_unavailable_without_a_launch(host: Host) -> None:
    refusal = await host.client(python_path="py\x00thon").describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    assert host.spawns == []


@pytest.mark.asyncio
async def test_a_refused_launch_is_host_unavailable_and_leaves_no_directory(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(argv: list[str], **kwargs: Any) -> None:
        raise PermissionError("blocked")

    monkeypatch.setattr(subprocess, "Popen", refuse)
    refusal = await host.client().describe()
    assert isinstance(refusal, HostRefusal) and refusal.code == "host_unavailable"
    assert host.temp_dirs() == []


@pytest.mark.asyncio
async def test_close_while_the_worker_is_being_spawned_leaves_nothing_running(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    spawned, proceed = threading.Event(), threading.Event()
    recording_popen = subprocess.Popen

    def slow_popen(argv: list[str], **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = recording_popen(argv, **kwargs)
        spawned.set()
        proceed.wait(WAIT_S)
        return proc

    monkeypatch.setattr(subprocess, "Popen", slow_popen)
    client = host.client()
    task = asyncio.create_task(client.describe())
    closer = threading.Thread(target=client.close)
    try:
        await _until(spawned.is_set, "the process to be created")
        closer.start()
        await _until(lambda: client.closed, "close to begin")
        proceed.set()
        closer.join(WAIT_S)
        assert not closer.is_alive()
        assert await asyncio.wait_for(task, WAIT_S) == HostRefusal("host_unavailable", hc._CLOSED)
        assert host.procs[0].poll() is not None and host.temp_dirs() == [] and _music_threads() == []
    finally:
        await _wind_down(task, closer, proceed)


@pytest.mark.asyncio
async def test_close_while_the_reader_is_still_queued_leaves_nothing_running(host: Host, monkeypatch: pytest.MonkeyPatch) -> None:
    real_pool = concurrent.futures.ThreadPoolExecutor
    monkeypatch.setattr(concurrent.futures, "ThreadPoolExecutor", lambda **kwargs: real_pool(**{**kwargs, "max_workers": 1}))
    monkeypatch.setattr(hc, "SHUTDOWN_WAIT_S", 0.2)
    real_write, writing, gate = hc._Worker.write, threading.Event(), threading.Event()

    def blocked_write(self: Any, line: bytes) -> None:
        writing.set()
        gate.wait(WAIT_S)  # the only executor thread is held here, so the reader is queued behind it
        real_write(self, line)

    monkeypatch.setattr(hc._Worker, "write", blocked_write)
    client = host.client()
    task = asyncio.create_task(client.describe())
    closer = threading.Thread(target=client.close)
    try:
        await _until(writing.is_set, "the hello's write to begin")
        closer.start()
        await _until(lambda: host.procs[0].poll() is not None, "close to kill the worker")
        gate.set()
        closer.join(WAIT_S)
        assert not closer.is_alive()
        assert await asyncio.wait_for(task, WAIT_S) == HostRefusal("host_unavailable", hc._CLOSED)
        assert host.temp_dirs() == [] and _music_threads() == []
    finally:
        await _wind_down(task, closer, gate)


# --------------------------------------------------------------------------- #
# BF-1035 (#2006): a killed worker that is slow to end
# --------------------------------------------------------------------------- #
class _SlowToEnd:
    """A ``Popen`` stand-in whose process ends ``end_after_s`` seconds of waiting after it is killed.

    The time is modelled, so no test sleeps: ``wait`` returns at once, ending the process when its timeout reaches the
    end and raising ``TimeoutExpired`` when it does not. ``timeouts`` records every wait's timeout.
    """

    pid = 4242

    def __init__(self, end_after_s: float) -> None:
        self.stdin = io.BytesIO()
        self.stdout = io.BytesIO()
        self.end_after_s = end_after_s
        self.waited_s = 0.0
        self.timeouts: list[float | None] = []
        self.returncode: int | None = None

    def poll(self) -> int | None:
        return self.returncode

    def kill(self) -> None:
        pass  # the end is modelled by ``wait``

    def wait(self, timeout: float | None = None) -> int:
        self.timeouts.append(timeout)
        if self.returncode is None:
            remaining = self.end_after_s - self.waited_s
            if timeout is not None and timeout < remaining:
                self.waited_s += timeout
                raise subprocess.TimeoutExpired("slow-to-end", timeout)
            self.waited_s = self.end_after_s
            self.returncode = 1  # what Popen.kill() leaves on Windows
        return self.returncode


class _HeldDirectory:
    """``hc.shutil`` and ``hc.time`` for one worker's directory, held the way Windows holds it.

    The directory cannot be removed while ``proc`` has not ended (its stderr file is held), nor by the first
    ``held_after_end`` removals after the end. Pauses are recorded, not slept. Any other path or thread gets the real
    functions.
    """

    def __init__(self, proc: _SlowToEnd, directory: Path, held_after_end: int) -> None:
        self.proc = proc
        self.directory = directory
        self.held_after_end = held_after_end
        self.thread = threading.current_thread()
        self.before_end = 0  # removals tried while the process had not ended
        self.after_end = 0
        self.pauses: list[float] = []

    def rmtree(self, path: Path, ignore_errors: bool = False) -> None:
        if Path(path) != self.directory or threading.current_thread() is not self.thread:
            shutil.rmtree(path, ignore_errors=ignore_errors)
            return
        if self.proc.returncode is None:
            self.before_end += 1
            return
        self.after_end += 1
        if self.after_end > self.held_after_end:
            shutil.rmtree(path)

    def sleep(self, seconds: float) -> None:
        if threading.current_thread() is self.thread:
            self.pauses.append(seconds)
        else:
            time.sleep(seconds)


def _slow_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, end_after_s: float, held_after_end: int = 0,
) -> tuple[Any, _SlowToEnd, _HeldDirectory]:
    """A real ``_Worker`` over a ``_SlowToEnd`` process, with a real directory and an open stderr file inside it."""
    directory = tmp_path / "probos-musichost-slow"
    directory.mkdir()
    stderr = (directory / "stderr.log").open("wb")
    proc = _SlowToEnd(end_after_s)
    held = _HeldDirectory(proc, directory, held_after_end)
    monkeypatch.setattr(hc, "shutil", SimpleNamespace(rmtree=held.rmtree))
    monkeypatch.setattr(hc, "time", SimpleNamespace(sleep=held.sleep))
    return hc._Worker(proc, directory, stderr), proc, held  # type: ignore[arg-type]


@pytest.mark.parametrize("end_after_s", [3.0, 9.6])
def test_a_killed_worker_slow_to_end_leaves_no_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, end_after_s: float,
) -> None:
    """``discard``, which both stop paths of #2006 reach, waits for the end and only then removes the directory.

    3.0 s is #2006's double; 9.6 s is the worst end measured from the kill (a 2.0 s wait, then 7.6 s of removal
    retries; churn.py, 2026-12-01). After the end the directory stays held for 37 removals (1.85 s of pauses), just
    over the longest hold measured with the real worker (about 1.8 s, 2026-12-01), so the retries must outlast it.
    """
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    worker, proc, held = _slow_worker(tmp_path, monkeypatch, end_after_s, held_after_end=37)
    worker.discard()
    assert proc.returncode == 1 and held.before_end == 0, "a removal was tried before the process had ended"
    assert held.after_end == 38 and held.pauses == [0.05] * 37
    assert not worker.directory.exists()
    assert _warnings(caplog) == []


def test_a_killed_worker_that_does_not_end_within_the_bound_is_left_with_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """Past the 15 s bound the client stops waiting: the 100 retries run, the directory stays, two warnings say why."""
    caplog.set_level(logging.WARNING, logger=hc.logger.name)
    worker, proc, held = _slow_worker(tmp_path, monkeypatch, 60.0)
    worker.discard()
    assert proc.timeouts == [15.0]  # one bounded wait: not the 2 s reap, not an unbounded wait
    assert proc.returncode is None and worker.directory.exists()
    assert held.before_end == 100 and held.pauses == [0.05] * 100
    warnings = _warnings(caplog)
    assert len(warnings) == 2, warnings
    assert "(pid 4242) did not end within 15 s" in warnings[0]
    assert "could not be removed" in warnings[1] and str(worker.directory) in warnings[1]
