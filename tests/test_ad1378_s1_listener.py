"""AD-1378 S1 (#1935), H4: the hearing listener: one one-shot worker process per listen, and `hearing_smoke.py --listen`.

Every process here is ``tests/fixtures/fake_hearing_worker.py`` (the double H2 built, started through a one-line launcher
that hands it its options, since the listener builds the command line itself) or a few lines of stand-in. Nothing opens a
device, plays a sound or starts the real worker. The base interpreter runs them (``sys._base_executable``): a venv's
``python.exe`` is a launcher in front of the real process on Windows, and a kill must reach the real one.

Times are the double's own ``time.monotonic()`` marks (``--timeline``), which a test compares with the moment a callback
ran: ``monotonic`` is one clock across processes on Windows.
"""

from __future__ import annotations

import ast
import asyncio
import importlib.util
import io
import json
import logging
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

from probos.audio.hearing import listener as listener_module
from probos.audio.hearing.control import HearingControl, ListenTicket
from probos.audio.hearing.listener import LISTEN_STATUSES, HearingListener, ListenOutcome
from probos.crew_profile import ProfileStore
from probos.execution.command_env import trusted_command_env

REPO = Path(__file__).resolve().parent.parent
FAKE = REPO / "tests" / "fixtures" / "fake_hearing_worker.py"
PYTHON = getattr(sys, "_base_executable", sys.executable)
AGENT = "counselor-0"

_LISTENING_LINE = (
    '{"v": 1, "id": request["id"], "event": "listening", "input_label": "x", "channel": 1, "channels_open": 2, '
    '"sample_rate": 44100, "exclusive": False, "source": "device", "started_ns": 1}'
)
_HEAD = "import json, sys, time\nrequest = json.loads(sys.stdin.buffer.readline())\n"
_PRINT = "sys.stdout.write(json.dumps({}) + '\\n')\nsys.stdout.flush()\n"
_NOISY_EXIT_2 = "import sys\nsys.stderr.write('x' * 2000 + ' STDERR-TAIL-MARK')\nsys.stderr.flush()\nsys.exit(2)\n"
_LISTEN_THEN_EXIT_2 = _HEAD + _PRINT.format(_LISTENING_LINE) + "sys.exit(2)\n"
_COMPLETE_REPLY = (
    "import runpy\n"
    f"body = runpy.run_path({str(FAKE)!r})['DEFAULT_REPLY']\n"  # the fake's own reply body, not a retyped schema
    "sys.stdout.write(json.dumps({'v': 1, 'id': request['id'], **body}) + '\\n')\nsys.stdout.flush()\n"
)
_VIOLATIONS = {
    "garbage": _HEAD + "sys.stdout.write('this is not json\\n')\nsys.stdout.flush()\ntime.sleep(60)\n",
    "wrong_id": _HEAD + _PRINT.format(_LISTENING_LINE.replace('request["id"]', '"0" * 32')) + "time.sleep(60)\n",
    "out_of_order": _HEAD + _PRINT.format('{"v": 1, "id": request["id"], "event": "captured", "captured_s": 1.0, "ended_by": "stop"}') + "time.sleep(60)\n",
    # AD-1378 S1 (#1935): a complete, valid success reply, so only the ordering guard can refuse it
    "reply_first": _HEAD + _PRINT.format(_LISTENING_LINE) + _COMPLETE_REPLY + "time.sleep(60)\n",
}
_VIOLATION_PROBLEM = {
    "garbage": "a line that fails the wire",
    "wrong_id": "a line that fails the wire",
    "out_of_order": "a captured event out of order",
    "reply_first": "a reply before captured",
}


class _Calls:
    """What the two callbacks saw, on which thread and when."""

    def __init__(self) -> None:
        self.listening: list[Any] = []
        self.captured: list[Any] = []
        self.marks: list[tuple[str, int, float]] = []
        self.seen = asyncio.Event()

    def on_listening(self, event: Any) -> None:
        self.listening.append(event)
        self.marks.append(("listening", threading.get_ident(), time.monotonic()))
        self.seen.set()

    def on_captured(self, event: Any) -> None:
        self.captured.append(event)
        self.marks.append(("captured", threading.get_ident(), time.monotonic()))


def _launcher(tmp_path: Path, *options: str) -> Path:
    path = tmp_path / "worker.py"
    path.write_text(
        f"import runpy, sys\nsys.argv[1:1] = {list(options)!r}\nrunpy.run_path({str(FAKE)!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    return path


def _stand_in(tmp_path: Path, source: str) -> Path:
    path = tmp_path / "stand_in.py"
    path.write_text(source, encoding="utf-8")
    return path


def _listener(tmp_path: Path, *options: str, script: Path | None = None) -> HearingListener:
    return HearingListener(
        python_path=PYTHON, profile_path=str(tmp_path / "hearing.json"), worker_script=str(script or _launcher(tmp_path, *options)),
    )


def _marks(path: Path) -> dict[str, float]:
    return {row["name"]: row["t"] for row in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


async def _listen(listener: HearingListener, calls: _Calls, max_s: float = 1.0, until: str = "phrase_end") -> ListenOutcome:
    return await asyncio.wait_for(
        listener.listen(max_s=max_s, until=until, on_listening=calls.on_listening, on_captured=calls.on_captured), 60,
    )


@pytest.fixture
def spawned(monkeypatch: pytest.MonkeyPatch) -> list[SimpleNamespace]:
    """Every process the listener starts, with the command it was given and the thread that started it."""
    real = subprocess.Popen
    made: list[SimpleNamespace] = []

    def recording(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        proc = real(*args, **kwargs)
        made.append(SimpleNamespace(proc=proc, command=args[0], env=kwargs.get("env"), thread=threading.current_thread().name))
        return proc

    monkeypatch.setattr(listener_module.subprocess, "Popen", recording)
    return made


def _killed(made: SimpleNamespace) -> None:
    assert made.proc.wait(timeout=10) != 0  # a kill, not an orderly exit


# ---- the callbacks and the reply --------------------------------------------------------------------------------


async def test_listening_callback_comes_from_the_worker_line(tmp_path: Path) -> None:
    timeline, calls = tmp_path / "timeline.jsonl", _Calls()
    outcome = await _listen(_listener(tmp_path, "--slow-listening", "0.6", "--timeline", str(timeline)), calls)
    marks = _marks(timeline)
    assert outcome.status == "ok"
    (event,) = calls.listening
    assert (event.input_label, event.channel, event.source) == ("fake input", 1, "device")
    assert marks["listening_at"] - marks["request_at"] >= 0.5  # premise: the worker took its time before the line
    assert calls.marks[0][0] == "listening" and calls.marks[0][2] >= marks["listening_at"]  # not at spawn, not at the request


async def test_captured_callback_before_the_reply(tmp_path: Path) -> None:
    # AD-1378 S1 (#1935): no wall-clock window: the worker sends its reply only once the callback has run (the marker),
    # so a callback delivered with the reply, not with its line, leaves the worker waiting and the listen failed.
    marker, calls = tmp_path / "callback-ran", _Calls()
    captured_line = '{"v": 1, "id": request["id"], "event": "captured", "captured_s": 0.5, "ended_by": "phrase_end"}'
    stand_in = (
        _HEAD + _PRINT.format(_LISTENING_LINE) + _PRINT.format(captured_line)
        + f"import pathlib\nmarker = pathlib.Path({str(marker)!r})\ndeadline = time.monotonic() + 20\n"
        + "while not marker.exists():\n    if time.monotonic() > deadline:\n        sys.exit(5)\n    time.sleep(0.01)\n"
        + _COMPLETE_REPLY
    )

    def on_captured(event: Any) -> None:
        calls.on_captured(event)
        marker.write_text("ran", encoding="utf-8")

    outcome = await asyncio.wait_for(
        _listener(tmp_path, script=_stand_in(tmp_path, stand_in)).listen(
            max_s=1.0, until="phrase_end", on_listening=calls.on_listening, on_captured=on_captured,
        ),
        60,
    )
    assert [kind for kind, _, _ in calls.marks] == ["listening", "captured"]
    assert calls.captured[0].ended_by == "phrase_end"
    assert (outcome.status, outcome.ended_by) == ("ok", "phrase_end")  # the reply came, so the callback ran before it


async def test_callbacks_delivered_on_the_event_loop(tmp_path: Path) -> None:
    calls = _Calls()
    await _listen(_listener(tmp_path), calls)
    assert [kind for kind, _, _ in calls.marks] == ["listening", "captured"]
    assert {ident for _, ident, _ in calls.marks} == {threading.get_ident()}  # this test runs on the loop's thread


async def test_ok_reply_is_decoded_and_the_request_is_one_json_line(tmp_path: Path, spawned: list[SimpleNamespace]) -> None:
    record, calls = tmp_path / "request.json", _Calls()
    outcome = await _listen(_listener(tmp_path, "--record", str(record)), calls, max_s=7.5, until="window_end")
    request = json.loads(record.read_text(encoding="utf-8"))
    assert re.fullmatch(r"[0-9a-f]{32}", request.pop("id"))
    assert request == {"v": 1, "op": "listen", "max_s": 7.5, "until": "window_end", "fmin_hz": None, "fmax_hz": None}
    assert outcome.status == "ok" and outcome.reply is not None and len(outcome.reply.frames.f0_hz) == 43
    assert outcome.reply.window.gate_dbfs == -45.0
    command = spawned[0].command
    assert command[0] == str(Path(PYTHON)) and command[1] == "-I" and command[-2] == "--profile"
    assert command[-1] == str(tmp_path / "hearing.json") and set(spawned[0].env) == set(trusted_command_env())


@pytest.mark.parametrize(
    ("code", "status"),
    [
        ("device_unavailable", "device_unavailable"),
        ("device_busy", "device_busy"),
        ("device_lost", "device_lost"),
        ("analysis_failed", "analysis_failed"),
        ("bad_request", "failed"),
        ("unsupported", "failed"),
    ],
)
async def test_refusals_map_to_statuses(tmp_path: Path, code: str, status: str) -> None:
    calls = _Calls()
    outcome = await _listen(_listener(tmp_path, "--fail", code), calls)
    assert (outcome.status, outcome.reply) == (status, None) and outcome.status in LISTEN_STATUSES
    opened = code in ("device_lost", "analysis_failed")  # the stream opened before these two
    assert (len(calls.listening) == 1) is opened and outcome.ended_by == ("failed" if opened else None)
    assert (len(calls.captured) == 1) is (code == "analysis_failed")  # and only the analysis ran after `captured`


# ---- the deadline, crashes, kills and cancellation ---------------------------------------------------------------


async def test_deadline_kills_and_answers_timeout(tmp_path: Path, spawned: list[SimpleNamespace], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listener_module, "ANALYSIS_MARGIN_S", 0.5)
    began = time.monotonic()
    outcome = await asyncio.wait_for(
        _listener(tmp_path, "--hang").listen(max_s=1.0, until="phrase_end", on_listening=lambda e: None, on_captured=lambda e: None), 20,
    )
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("timeout", None, "failed")
    assert 1.4 <= time.monotonic() - began < 15  # max_s plus the margin
    _killed(spawned[0])


async def test_crash_before_captured_is_failed_and_end_listen_runs(tmp_path: Path) -> None:
    store = ProfileStore(str(tmp_path / "crew_profiles.db"))
    store.get_or_create(AGENT, agent_type="counselor")
    rows: list[tuple[Any, dict[str, Any]]] = []
    control = HearingControl(lambda event, data: rows.append((event, data)), profiles=store)
    listener = _listener(tmp_path, "--crash-after", "listening")
    ticket = control.begin_listen(AGENT, killer=listener.kill)
    assert isinstance(ticket, ListenTicket)
    outcome = await asyncio.wait_for(
        listener.listen(
            max_s=1.0,
            until="phrase_end",
            on_listening=lambda e: control.mark_listening(ticket.listen_id, input_label=e.input_label, channel=e.channel, started_at=e.started_ns / 1e9),
            on_captured=lambda e: control.end_listen(ticket.listen_id, e.ended_by),
        ),
        60,
    )
    control.end_listen(ticket.listen_id, outcome.ended_by or "failed")  # what the tool's `finally` does
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("failed", None, "failed")
    assert control.finish_listen(ticket.listen_id) is False
    assert [(data["listening"], data["ended_by"]) for _, data in rows] == [(True, None), (False, "failed")]
    assert isinstance(control.begin_listen(AGENT, killer=listener.kill), ListenTicket)  # free again
    store.close()


async def test_kill_discards_the_capture(tmp_path: Path, spawned: list[SimpleNamespace]) -> None:
    timeline, calls = tmp_path / "timeline.jsonl", _Calls()
    listener = _listener(tmp_path, "--hold", "0.1", "--reply-delay", "30", "--timeline", str(timeline))
    captured = asyncio.Event()
    task = asyncio.create_task(
        listener.listen(max_s=1.0, until="phrase_end", on_listening=calls.on_listening, on_captured=lambda e: captured.set()),
    )
    await asyncio.wait_for(captured.wait(), 30)  # the device is closed; the analysis is running
    began = time.monotonic()
    listener.kill("muted")
    outcome = await asyncio.wait_for(task, 30)
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("muted", None, "muted")
    assert time.monotonic() - began < 10 and "reply_at" not in _marks(timeline)  # nothing waited for the 30 s reply
    _killed(spawned[0])


@pytest.mark.process_timing(
    reason="AD-1378 S1: the worker's reply line must reach the loop's queue within the 1.0 s the callback holds the loop"
)
async def test_a_kill_after_the_reply_still_discards_it(tmp_path: Path) -> None:
    loop = asyncio.get_running_loop()

    def on_captured(event: Any) -> None:
        time.sleep(1.0)  # the loop is held here while the worker's reply line reaches its queue ...
        loop.call_soon(listener.kill, "muted")  # ... so this kill lands after the reply and before `listen` resumes

    listener = _listener(tmp_path)
    outcome = await asyncio.wait_for(
        listener.listen(max_s=1.0, until="phrase_end", on_listening=lambda e: None, on_captured=on_captured), 60,
    )
    assert (outcome.status, outcome.reply, outcome.ended_by) == ("muted", None, "muted")


@pytest.mark.parametrize("reason", ["muted", "shutdown"])
async def test_kill_reason_is_the_outcome_status(tmp_path: Path, reason: str, spawned: list[SimpleNamespace]) -> None:
    calls = _Calls()
    listener = _listener(tmp_path, "--hold", "30")
    task = asyncio.create_task(_listen(listener, calls))
    await asyncio.wait_for(calls.seen.wait(), 30)
    began = time.monotonic()
    listener.kill(reason)  # type: ignore[arg-type]
    outcome = await asyncio.wait_for(task, 30)
    assert (outcome.status, outcome.reply, outcome.ended_by) == (reason, None, reason)
    assert time.monotonic() - began < 10 and listener.listening is False
    _killed(spawned[0])


@pytest.mark.parametrize("how", ["kill", "close", "cancel"])
async def test_a_stop_landing_while_popen_runs_leaves_no_process_and_asks_nothing(
    tmp_path: Path, how: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # AD-1378 S1 (#1935): the stop lands in the middle of the spawn, deterministically: the executor thread schedules it on the
    # loop and waits for it to have run before it calls the real Popen. Nothing here depends on a timing window.
    loop, real, made_dirs, procs = asyncio.get_running_loop(), subprocess.Popen, [], []
    real_mkdtemp = tempfile.mkdtemp
    monkeypatch.setattr(listener_module.tempfile, "mkdtemp", lambda *a, **k: made_dirs.append(real_mkdtemp(*a, **k)) or made_dirs[-1])
    record, holder = tmp_path / "request.json", []
    listener = _listener(tmp_path, "--record", str(record), "--hold", "30")
    stops = {"kill": lambda: listener.kill("muted"), "close": listener.close, "cancel": lambda: holder[0].cancel()}

    def stalling(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        landed = threading.Event()

        def stop_on_the_loop() -> None:
            stops[how]()
            landed.set()

        loop.call_soon_threadsafe(stop_on_the_loop)
        assert landed.wait(10), "the loop never ran the stop"
        procs.append(real(*args, **kwargs))
        return procs[-1]

    monkeypatch.setattr(listener_module.subprocess, "Popen", stalling)
    task = asyncio.create_task(_listen(listener, _Calls()))
    holder.append(task)
    try:
        if how == "cancel":
            with pytest.raises(asyncio.CancelledError):
                await task
        else:
            outcome = await task
            expected = "muted" if how == "kill" else "shutdown"
            assert (outcome.status, outcome.reply, outcome.ended_by) == (expected, None, expected)
        assert listener.listening is False
        deadline = time.monotonic() + 10
        while not procs and time.monotonic() < deadline:  # a cancelled caller returns before the executor job has started the process
            await asyncio.sleep(0.01)
        assert len(procs) == 1  # premise: Popen ran, after the stop
        assert procs[0].wait(timeout=10) != 0  # killed by the listener, not left waiting for its request
        deadline = time.monotonic() + 10
        while Path(made_dirs[0]).exists() and time.monotonic() < deadline:
            await asyncio.sleep(0.01)
        assert not Path(made_dirs[0]).exists()
        assert not record.exists()  # the worker was never asked for anything
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
        for directory in made_dirs:
            shutil.rmtree(directory, ignore_errors=True)


async def test_second_listen_is_busy(tmp_path: Path, spawned: list[SimpleNamespace]) -> None:
    calls, other = _Calls(), _Calls()
    listener = _listener(tmp_path, "--hold", "30")
    first = asyncio.create_task(_listen(listener, calls))
    await asyncio.wait_for(calls.seen.wait(), 30)
    assert listener.listening is True
    second = await _listen(listener, other)
    assert (second.status, second.reply) == ("busy", None) and len(spawned) == 1 and other.listening == []
    listener.kill("shutdown")
    assert (await asyncio.wait_for(first, 30)).status == "shutdown"
    assert listener.listening is False
    _killed(spawned[0])


async def test_cancelled_caller_kills_and_reraises(tmp_path: Path, spawned: list[SimpleNamespace]) -> None:
    calls, again = _Calls(), _Calls()
    listener = _listener(tmp_path, "--hold", "30")
    task = asyncio.create_task(_listen(listener, calls))
    await asyncio.wait_for(calls.seen.wait(), 30)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    _killed(spawned[0])
    assert listener.listening is False
    second = asyncio.create_task(_listen(listener, again))  # not stuck busy: a new listen starts
    await asyncio.wait_for(again.seen.wait(), 30)
    listener.kill("shutdown")
    assert (await asyncio.wait_for(second, 30)).status == "shutdown"
    assert len(spawned) == 2


# ---- the process: stderr, threads, close, a missing interpreter, exit codes -------------------------------------------


async def test_stderr_tail_only_in_the_log(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    calls = _Calls()
    with caplog.at_level(logging.WARNING, logger="probos.audio.hearing.listener"):
        outcome = await _listen(_listener(tmp_path, script=_stand_in(tmp_path, _NOISY_EXIT_2)), calls)
    assert outcome.status == "host_unavailable"
    logged = " ".join(r.getMessage() for r in caplog.records if r.name == "probos.audio.hearing.listener")
    assert "STDERR-TAIL-MARK" in logged and logged.count("x") <= 500  # the tail, bounded
    assert "STDERR-TAIL-MARK" not in outcome.detail and "xxxxx" not in outcome.detail  # and nothing of it reaches the caller


@pytest.mark.process_timing(
    reason="AD-1378 S1: the event loop must tick at least five times (20 ms apart) during a real worker's 0.4 s hold"
)
async def test_runs_off_the_event_loop_and_voice_executor(tmp_path: Path, spawned: list[SimpleNamespace]) -> None:
    ticks, names = [0], set()

    async def watch() -> None:
        while True:
            ticks[0] += 1
            names.update(thread.name for thread in threading.enumerate())
            await asyncio.sleep(0.02)

    watcher = asyncio.create_task(watch())
    try:
        outcome = await _listen(_listener(tmp_path, "--hold", "0.4"), _Calls())
    finally:
        watcher.cancel()
    assert outcome.status == "ok" and ticks[0] >= 5  # the loop kept running while a process ran
    assert spawned[0].thread.startswith("probos-hearing") and spawned[0].thread != threading.current_thread().name
    assert not spawned[0].thread.startswith("probos-voice") and any(name.startswith("probos-hearing") for name in names)


async def test_close_is_idempotent(tmp_path: Path, spawned: list[SimpleNamespace], monkeypatch: pytest.MonkeyPatch) -> None:
    idle = _listener(tmp_path)
    idle.close()
    idle.close()
    made: list[str] = []
    real = tempfile.mkdtemp
    monkeypatch.setattr(listener_module.tempfile, "mkdtemp", lambda *a, **k: made.append(real(*a, **k)) or made[-1])
    calls = _Calls()
    listener = _listener(tmp_path, "--hold", "30")
    task = asyncio.create_task(_listen(listener, calls))
    await asyncio.wait_for(calls.seen.wait(), 30)
    listener.close()
    assert not Path(made[0]).exists()  # a run in flight is killed and its directory removed before `close` returns
    listener.close()
    outcome = await asyncio.wait_for(task, 30)
    assert (outcome.status, outcome.reply) == ("shutdown", None)
    assert (await _listen(listener, _Calls())).status == "shutdown"  # closed: nothing more starts
    assert len(spawned) == 1
    _killed(spawned[0])


async def test_missing_python_is_host_unavailable(tmp_path: Path) -> None:
    for python in (str(tmp_path / "no-such-python"), "py\x00thon"):
        calls = _Calls()
        listener = HearingListener(python_path=python, profile_path=str(tmp_path / "hearing.json"), worker_script=str(_launcher(tmp_path)))
        outcome = await _listen(listener, calls)
        assert (outcome.status, outcome.reply, outcome.ended_by) == ("host_unavailable", None, None) and calls.listening == []
        assert listener.listening is False


async def test_exit_2_before_listening_is_host_unavailable_after_is_failed(tmp_path: Path) -> None:
    before, after = _Calls(), _Calls()
    early = await _listen(_listener(tmp_path, "--frames", str(tmp_path / "missing.json")), before)  # exit 2, no event
    assert (early.status, early.ended_by, before.listening) == ("host_unavailable", None, [])
    late = await _listen(_listener(tmp_path, script=_stand_in(tmp_path, _LISTEN_THEN_EXIT_2)), after)  # `listening`, then exit 2
    assert (late.status, late.reply, late.ended_by) == ("failed", None, "failed") and len(after.listening) == 1


@pytest.mark.parametrize("which", sorted(_VIOLATIONS))
async def test_protocol_violation_kills_and_answers_failed(
    tmp_path: Path, which: str, spawned: list[SimpleNamespace], caplog: pytest.LogCaptureFixture,
) -> None:
    began = time.monotonic()
    with caplog.at_level(logging.WARNING, logger="probos.audio.hearing.listener"):
        outcome = await _listen(_listener(tmp_path, script=_stand_in(tmp_path, _VIOLATIONS[which])), _Calls())
    assert (outcome.status, outcome.reply) == ("failed", None)
    assert time.monotonic() - began < 30  # not the 60 s the stand-in sleeps, and not the deadline
    assert any("broke the protocol" in r.getMessage() and _VIOLATION_PROBLEM[which] in r.getMessage() for r in caplog.records)
    _killed(spawned[0])


# ---- hearing_smoke.py --listen (4h) -----------------------------------------------------------------------------


def _smoke(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("hearing_smoke_for_h4", REPO / "scripts" / "hearing_smoke.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)  # its dataclasses look their own module up by name
    spec.loader.exec_module(module)
    return module


def _clip_profile(tmp_path: Path) -> Path:
    path = tmp_path / "hearing.json"
    path.write_text(json.dumps({"v": 1, "input": {"clip": "clips/open-a.wav"}, "label": "a clip", "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0}}), encoding="utf-8")
    return path


def _imported(node: ast.AST) -> set[str]:
    """Every module imported anywhere under ``node``, function-local imports included."""
    found: set[str] = set()
    for inner in ast.walk(node):
        if isinstance(inner, ast.Import):
            found.update(alias.name for alias in inner.names)
        elif isinstance(inner, ast.ImportFrom) and inner.module:
            found.add(inner.module)
    return found


def _module_level_imports(statements: list[ast.stmt]) -> set[str]:
    """The modules the module imports when it loads: its own statements and the blocks inside them, not its functions or classes."""
    found: set[str] = set()
    for node in statements:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found |= _imported(node)
            continue
        for block in ("body", "orelse", "finalbody"):
            found |= _module_level_imports(getattr(node, block, []))
        for handler in getattr(node, "handlers", []):
            found |= _module_level_imports(handler.body)
    return found


def test_smoke_module_level_imports_stay_pure_and_only_the_listen_runner_imports_the_listener() -> None:
    """Every mode but --listen runs on the pure faculty (``features``, ``protocol``) alone: no asyncio, no listener, no
    vessel module. The one exception is the ``--listen`` runner, ``show_listen``, which imports ``asyncio`` and the listener
    inside its own body once the mode is chosen."""
    tree = ast.parse((REPO / "scripts" / "hearing_smoke.py").read_text(encoding="utf-8"))
    loaded = _module_level_imports(tree.body)
    assert {name for name in loaded if name == "probos" or name.startswith("probos.")} == {
        "probos.audio.hearing.features", "probos.audio.hearing.protocol",
    }
    assert "asyncio" not in loaded
    listen_only = {"asyncio", "probos.audio.hearing.listener"}
    importers = {
        node.name: _imported(node) & listen_only
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _imported(node) & listen_only
    }
    assert importers == {"show_listen": listen_only}


def test_smoke_listen_prints_the_result_and_says_it_bypasses_the_mute(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    smoke = _smoke(monkeypatch)
    monkeypatch.setattr(smoke, "DEFAULT_WORKER", _launcher(tmp_path))
    out, err = io.StringIO(), io.StringIO()
    code = smoke.main(["--python", PYTHON, "--profile", str(_clip_profile(tmp_path)), "--listen", "--max", "5"], out=out, err=err)
    text = out.getvalue()
    assert code == 0, err.getvalue()
    assert "mute" in text.lower() and "bypass" in text.lower()  # the Captain's own operator command says so
    assert "A4" in text and "phrase 1" in text  # the faculty's own reading of the double's steady 440 Hz
    assert "probos.audio.hearing.control" not in _imported(ast.parse((REPO / "scripts" / "hearing_smoke.py").read_text(encoding="utf-8")))


def test_smoke_listen_failures_and_arguments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    smoke = _smoke(monkeypatch)
    profile = _clip_profile(tmp_path)
    monkeypatch.setattr(smoke, "DEFAULT_WORKER", _launcher(tmp_path, "--fail", "device_busy"))
    out, err = io.StringIO(), io.StringIO()
    assert smoke.main(["--python", PYTHON, "--profile", str(profile), "--listen", "--max", "5"], out=out, err=err) == 1
    assert "device_busy" in out.getvalue()
    assert smoke.main(["--python", str(tmp_path / "no-python"), "--profile", str(profile), "--listen"], out=io.StringIO(), err=err) == 2
    for bad in (["--max", "5"], ["--listen", "--max", "0.5"], ["--listen", "--max", "61"], ["--listen", "--seconds", "5"]):
        with pytest.raises(SystemExit):
            smoke.parse_args(bad)
