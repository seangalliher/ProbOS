"""AD-1378 S0 — the music host client: one supervised worker process, spoken to in protocol lines (contract section 6).

``MusicHostClient`` starts the worker (``scripts/musichost_worker.py``, under the operator's own interpreter, so no GPL or
audio package enters this process) when a call first needs it, asks it ``hello`` once and caches the answer for the worker's
life, and speaks ``probos.audio.expressive.protocol``'s v1 lines to it. A worker's failure is logged and degraded to a status or a
refusal; nothing a worker does raises out of the async API, and the vessel keeps running.

Threads. The spawn and every pipe read and write run on the client's own ``ThreadPoolExecutor`` (``probos-music`` threads:
BF-280, ``subprocess.Popen`` in a thread and never an asyncio subprocess; not the voice executor). One long-lived reader per
worker routes each reply line to the request whose id it names. A call waits on a future, so a wait never holds an executor
thread, ``health`` is answered while a phrase plays, and the event loop never touches a pipe.

Nothing the worker sends is trusted. A line that is not one JSON object naming a request in flight, or a reply that fails
``decode_reply``, is a protocol violation: it is logged (a short ``repr`` of the line at most), the worker is killed, and the
call answers ``host_failed`` (``host_unavailable`` during the hello).

A worker that stops its output (BF-1106, #2231). The reader learns it from the end of file on the worker's stdout, reaps the
worker within ``_REAP_S`` and kills it if it still runs. On Windows, when the interpreter is CPython's venv launcher (the
``python.exe`` of a venv made by ``python -m venv`` or ``uv sync``), the launcher holds its own copy of that pipe until the
worker's process ends, so a worker that shuts its output and keeps running gives no end of file. It is then a silent
worker, stopped by the deadline of the call waiting for its reply: ``HELLO_TIMEOUT_S`` for a hello or an ``exchange``, and
for a probe once its request line is written; for a play, once its line is written, ``phrase.total_s + RENDER_MARGIN_S``,
then the ``stop`` and ``STOP_GRACE_S``. Each deadline kills the process the client started, here the launcher; CPython's
launcher runs the interpreter in a job object that ends it when the launcher ends (``PC/launcher.c``, ``run_child``).
Until then ``health`` answers ``False`` after ``HEALTH_TIMEOUT_S`` once its line is written, and ``describe`` answers the
cached hello, as for a worker that hangs. These deadlines limit the wait for a reply, not the write of the request line,
which has no deadline of its own (``exchange`` alone times it): a worker that also stops reading its input can hold a
probe, a play or ``health`` before its deadline starts, and a play's ``stop`` before its grace starts.
``scripts/musichost-fetch.ps1`` makes its venv with ``uv venv``, whose launcher does not hold the pipe.
"""

from __future__ import annotations

import asyncio
import collections
import concurrent.futures
import functools
import json
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path
from types import MappingProxyType
from typing import IO, Any

from probos.audio.expressive.phrase import Phrase
from probos.audio.expressive.protocol import RECORDING_CHANNELS, PerformanceLike, decode_reply, encode_play, encode_request
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path
from probos.execution.command_env import trusted_command_env

logger = logging.getLogger(__name__)

HELLO_TIMEOUT_S = 90.0  # spawn plus plug-in load; also the bound on a probe and on an ``exchange``
RENDER_MARGIN_S = 20.0  # added to a phrase's total seconds to make its play deadline
STOP_GRACE_S = 3.0  # after a ``stop``, how long the play's reply is awaited before the worker is killed
HEALTH_TIMEOUT_S = 5.0
MAX_RESTARTS = 3  # spawns allowed in any rolling RESTART_WINDOW_S
RESTART_WINDOW_S = 600.0
SHUTDOWN_WAIT_S = 1.0  # how long ``close`` waits for the worker to exit after ``shutdown`` before it kills it
STDERR_TAIL_BYTES = 500  # BF-918's ``_STDERR_TAIL_BYTES``: what a dead worker's log line quotes, and no more
MAX_REPLY_BYTES = 1 << 20  # a longer reply line is a protocol violation

PLAY_STATUSES = ("played", "busy", "cancelled", "host_failed", "host_unavailable", "no_instrument", "timeout")
REFUSAL_CODES = ("host_unavailable", "no_instrument", "busy", "host_failed", "timeout", "unsupported")

_REAP_S = 2.0
# BF-1035 (#2006): how long ``_Worker.release`` waits for a killed worker to end before it removes the worker's directory.
# Windows holds the worker's stderr file until the process has finished ending, and under many concurrent process starts
# and ends that took up to about 9.6 s from the kill (a 2.0 s wait, then 7.6 s of removal retries; churn.py, 2026-12-01).
_END_WAIT_S = 15.0
# BF-1035: the removal retries, at least 100 x 0.05 s = 5 s. A real worker's stderr file can stay held after
# ``Popen.wait`` has returned: up to about 1.8 s under 8 concurrent spawners (2 s of retries failed 2 of 30 runs,
# 5 s passed 30 of 30; 2026-12-01).
_REMOVE_TRIES = 100
_REMOVE_PAUSE_S = 0.05
_REPR_LIMIT = 80
_FIRST_LINE_BYTES = 200
_CLOSED = "the music host client is closed"
_PLAY_KEEPS = ("busy", "cancelled", "no_instrument")  # worker error codes a play keeps as its status
_PROBE_KEEPS = ("busy", "no_instrument", "unsupported")  # and a probe keeps as its refusal
_PLAY_FIELDS = ("played_s", "peak_dbfs", "peak_scaled", "control_events")


@dataclass(frozen=True)
class HostDescription:
    """The worker's hello, as ``decode_reply`` types it. ``control_map`` is read-only: ``dict(...)`` it for JSON."""

    engine: str
    engine_version: str
    instrument: str
    controls: tuple[str, ...]
    control_map: Mapping[str, str] = field(hash=False)
    control_rate_hz: float
    legato_overlap_s: float
    state_sha256: str | None
    pitch_range: tuple[int, int]
    sample_rate: int
    output: str
    exclusive: bool
    max_peak_dbfs: float


@dataclass(frozen=True)
class HostRefusal:
    """Why the host did not answer: ``code`` is one of ``REFUSAL_CODES``; ``detail`` is one plain sentence for logs."""

    code: str
    detail: str


@dataclass(frozen=True)
class RecordingInfo:
    """What the host reports of the WAV a ``play`` was asked to write (AD-1378 S2, D6). Written: ``path`` is the one the request named, and the
    numbers describe the file (``bytes`` is its size); ``error`` is None. Not written: ``error`` is ``"write_failed"``, ``detail`` says why, and the
    rest is empty. Either way the phrase played."""

    path: str | None = None
    frames: int = 0
    sample_rate: int = 0
    channels: int = 0
    bytes: int = 0
    error: str | None = None
    detail: str = ""


@dataclass(frozen=True)
class PlayOutcome:
    """The result of ``play``: ``status`` is one of ``PLAY_STATUSES``; the other fields are zero or ``None`` unless played.
    ``recording`` is set only by a played phrase that was given ``record_to``, and only when the host answers it."""

    status: str
    played_s: float = 0.0
    peak_dbfs: float | None = None
    peak_scaled: bool = False
    control_events: int = 0
    detail: str = ""
    recording: RecordingInfo | None = None


class _Refused(Exception):
    """A refusal on its way to the caller: the ``HostRefusal`` code and detail."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class _WorkerLost(Exception):
    """The worker will answer no more. ``reason``: ``exited``, ``protocol``, ``killed`` or ``closed``."""

    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def _peek_id(line: bytes | str) -> str | None:
    """The ``id`` of a request or reply line, or ``None`` when the line is not a JSON object with a text id."""
    try:
        body = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if type(body) is not dict:
        return None
    request_id = body.get("id")
    return request_id if type(request_id) is str else None


def _retrieve(done: asyncio.Future[Any]) -> None:
    if not done.cancelled():
        done.exception()  # counts the exception as retrieved: the caller may have gone before it came


def _watch(future: concurrent.futures.Future[Any]) -> asyncio.Future[Any]:
    wrapped = asyncio.wrap_future(future, loop=asyncio.get_running_loop())
    wrapped.add_done_callback(_retrieve)
    return wrapped


def _done(result: _Worker | _Refused) -> concurrent.futures.Future[_Worker]:
    future: concurrent.futures.Future[_Worker] = concurrent.futures.Future()
    if isinstance(result, _Refused):
        future.set_exception(result)
    else:
        future.set_result(result)
    return future


def _describe(reply: dict[str, Any]) -> HostDescription:
    names = [item.name for item in fields(HostDescription)]
    missing = [name for name in names if name not in reply]
    if missing:
        raise ValueError(f"the hello lacks {', '.join(missing)}")
    values = {name: reply[name] for name in names}
    low, high = values["pitch_range"]
    values.update(
        controls=tuple(values["controls"]),
        control_map=MappingProxyType(dict(values["control_map"])),
        pitch_range=(low, high),
    )
    return HostDescription(**values)


class _Worker:
    """One spawned process and what belongs to it: its pipes, stderr file and directory, the replies it owes, its hello.

    ``read_replies`` runs on the executor for as long as the process lives and releases it when it ends. ``release`` is
    idempotent, and runs once the process is dead, so no pipe is closed under a read or a write.
    """

    def __init__(self, proc: subprocess.Popen[bytes], directory: Path, stderr: IO[bytes]) -> None:
        assert proc.stdin is not None and proc.stdout is not None  # started with both pipes
        self.proc = proc
        self.directory = directory
        self.stderr = stderr
        self.hello: HostDescription | None = None
        self.reader: concurrent.futures.Future[None] | None = None
        self.closing = False
        self.lost: _WorkerLost | None = None
        self._stdin: IO[bytes] = proc.stdin
        self._stdout: IO[bytes] = proc.stdout
        self._lock = threading.Lock()  # guards _pending, lost and _released; never held across a call out
        self._write_lock = threading.Lock()  # one request line at a time on stdin
        self._pending: dict[str, concurrent.futures.Future[bytes]] = {}
        self._released = False

    @property
    def alive(self) -> bool:
        return self.lost is None and self.proc.poll() is None

    def register(self, request_id: str) -> concurrent.futures.Future[bytes]:
        """Expect the reply to ``request_id`` (call before writing the request). Raises ``_WorkerLost`` once the worker is gone."""
        future: concurrent.futures.Future[bytes] = concurrent.futures.Future()
        with self._lock:
            if self.lost is not None:
                raise _WorkerLost(self.lost.reason, self.lost.detail)
            if request_id in self._pending:
                raise ValueError("a request with this id is already waiting for its reply")
            self._pending[request_id] = future
        return future

    def write(self, line: bytes) -> None:
        """Write one request line. Blocks on the pipe: executor threads only."""
        with self._write_lock:
            self._stdin.write(line)
            self._stdin.flush()

    def kill(self, reason: str, detail: str) -> _WorkerLost:
        """End the process now and fail every reply it still owes. Never blocks. Returns the first cause on record."""
        cause = self._fail(_WorkerLost(reason, detail))
        if self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass
        return cause

    def violate(self, problem: str, raw: bytes | None = None) -> _WorkerLost:
        """The worker broke the protocol: log it, stop the worker, and return the loss to raise."""
        if raw is None:
            logger.warning("AD-1378: the music host broke the protocol (%s); stopping it", problem)
        else:
            logger.warning(
                "AD-1378: the music host broke the protocol (%s); the line begins %r; stopping it",
                problem, raw[:_REPR_LIMIT],
            )
        return self.kill("protocol", problem)

    def read_replies(self) -> None:
        """The reader: deliver each reply line to the request it names until the pipe ends, then release the worker."""
        try:
            self._read()
        except Exception:  # a thread boundary: the reader must still wake its waiters and release the process
            logger.exception("AD-1378: the music host reader failed; stopping the host")
            self.kill("protocol", "the client could not read the music host's replies")
        finally:
            self._finish()

    def discard(self) -> None:
        """End a worker nobody reads: kill it, close its output (no reader holds it) and release it."""
        self.kill("closed", _CLOSED)
        try:
            self._stdout.close()
        except OSError:
            pass
        self.release()

    def release(self) -> None:
        """Kill the process if it runs, close its input and stderr file, remove its directory. Idempotent.

        BF-1035: the directory is removed once the process has ended, waited for up to ``_END_WAIT_S`` (``Popen.wait``
        returns the moment it ends), then retried for at least 5 s (``_REMOVE_TRIES``), because Windows can hold the
        stderr file for a while after the end. Past the bound a warning names the process, the retries still run, and
        the directory may be left; the retries' warning then names it.
        """
        with self._lock:
            if self._released:
                return
            self._released = True
        if self.proc.poll() is None:
            try:
                self.proc.kill()
            except OSError:
                pass
        try:
            self.proc.wait(timeout=_END_WAIT_S)
        except subprocess.TimeoutExpired:
            logger.warning(
                "AD-1378: the music host (pid %d) did not end within %g s of its kill; its directory may be left",
                self.proc.pid, _END_WAIT_S,
            )
        for stream in (self._stdin, self.stderr):
            try:
                stream.close()
            except OSError:
                pass
        self._remove_directory()

    def _remove_directory(self) -> None:
        """Remove the private directory; retry for at least 5 s, as Windows can hold an ended process's files."""
        for _ in range(_REMOVE_TRIES):
            shutil.rmtree(self.directory, ignore_errors=True)
            if not self.directory.exists():
                return
            time.sleep(_REMOVE_PAUSE_S)
        logger.warning("AD-1378: the music host's directory %s could not be removed", self.directory)

    def _read(self) -> None:
        while True:
            try:
                raw = self._stdout.readline(MAX_REPLY_BYTES + 1)
            except (OSError, ValueError):  # the pipe ended under the read, which is how a killed host ends
                return
            if not raw:
                return
            problem = self._deliver(raw)
            if problem is not None:
                self.violate(problem, raw)
                return

    def _deliver(self, raw: bytes) -> str | None:
        """Hand a reply line to the request it names; the problem with the line when it cannot be."""
        if len(raw) > MAX_REPLY_BYTES:
            return f"a reply line over {MAX_REPLY_BYTES} bytes"
        request_id = _peek_id(raw)
        if request_id is None:
            return "a reply line that is not a JSON object with a text id"
        with self._lock:
            future = self._pending.pop(request_id, None)
        if future is None:
            return "a reply that names no request in flight"
        try:
            future.set_result(raw)
        except concurrent.futures.InvalidStateError:
            pass  # its waiter gave up and cancelled it
        return None

    def _fail(self, lost: _WorkerLost) -> _WorkerLost:
        with self._lock:
            if self.lost is None:
                self.lost = lost
            cause = self.lost
            owed, self._pending = self._pending, {}
        for future in owed.values():
            try:
                future.set_exception(cause)
            except concurrent.futures.InvalidStateError:
                pass  # its waiter gave up and cancelled it
        return cause

    def _finish(self) -> None:
        code = self._reap()
        with self._lock:
            unexpected = self.lost is None and not self.closing
        if unexpected:
            self._log_exit(code)
        self._fail(_WorkerLost("closed" if self.closing else "exited", f"the music host exited (code {code})"))
        try:
            self._stdout.close()
        except OSError:
            pass
        self.release()

    def _reap(self) -> int | None:
        try:
            return self.proc.wait(timeout=_REAP_S)
        except subprocess.TimeoutExpired:
            self.kill("killed", "the music host closed its output but kept running")
        try:
            return self.proc.wait(timeout=_REAP_S)
        except subprocess.TimeoutExpired:
            return None

    def _log_exit(self, code: int | None) -> None:
        if self.hello is None:
            logger.warning(
                "AD-1378: the music host exited (code %s) before it was ready; its first stderr line: %r",
                code, self._stderr_text(first_line=True),
            )
        else:
            logger.warning("AD-1378: the music host exited (code %s); the tail of its stderr: %r", code, self._stderr_text())

    def _stderr_text(self, *, first_line: bool = False) -> str:
        try:
            with (self.directory / "stderr.log").open("rb") as handle:
                if first_line:
                    data = handle.readline(_FIRST_LINE_BYTES)
                else:
                    size = handle.seek(0, os.SEEK_END)
                    handle.seek(max(0, size - STDERR_TAIL_BYTES))
                    data = handle.read()
        except OSError:
            return ""
        return data.decode("utf-8", errors="replace").strip()


def _require(worker: _Worker, reply: dict[str, Any], names: tuple[str, ...]) -> None:
    missing = [name for name in names if name not in reply]
    if missing:
        raise worker.violate(f"an ok reply that lacks {', '.join(missing)}")


def _recording(worker: _Worker, reply: dict[str, Any], record_to: str | None) -> RecordingInfo | None:
    """What an ok reply says of the file a play was asked to write. ``decode_reply`` has checked its shape; it is held here to the request and
    the hello: the path is the one named, the rate is the hello's, and the channels are the render's (D6, A24, A25). A worker that says
    otherwise broke the protocol."""
    recording = reply.get("recording")
    if recording is None:
        return None
    if "error" in recording:
        return RecordingInfo(error=recording["error"], detail=recording["detail"])
    hello = worker.hello
    assert hello is not None  # a worker answers a play only once its hello is cached
    if recording["path"] != record_to:
        raise worker.violate("a recording at a path the play did not name")
    if recording["sample_rate"] != hello.sample_rate:
        raise worker.violate("a recording at a rate other than the hello's")
    if recording["channels"] != RECORDING_CHANNELS:
        raise worker.violate(f"a recording of {recording['channels']} channels, not the render's {RECORDING_CHANNELS}")
    return RecordingInfo(**recording)


def _play_outcome(worker: _Worker, reply: dict[str, Any], record_to: str | None = None) -> PlayOutcome:
    if record_to is None and reply.get("recording") is not None:  # on every reply, a refusal as much as an ok one
        raise worker.violate("a recording the play did not ask for")
    if reply["ok"]:
        _require(worker, reply, _PLAY_FIELDS)
        return PlayOutcome(
            "played", reply["played_s"], reply["peak_dbfs"], reply["peak_scaled"], reply["control_events"],
            recording=_recording(worker, reply, record_to),
        )
    code, detail = reply["error"], reply["detail"]
    if code in _PLAY_KEEPS:
        return PlayOutcome(code, detail=detail)
    logger.warning("AD-1378: the music host could not play the phrase (%s: %s); nothing was played", code, detail)
    return PlayOutcome("host_failed", detail=f"{code}: {detail}")


def _lost_play(lost: _WorkerLost) -> PlayOutcome:
    if lost.reason == "closed":
        return PlayOutcome("cancelled", detail="the music host client was closed during the phrase")
    return PlayOutcome("host_failed", detail="the music host stopped during the phrase")


def _lost_probe(lost: _WorkerLost) -> HostRefusal:
    if lost.reason == "closed":
        return HostRefusal("host_unavailable", _CLOSED)
    return HostRefusal("host_failed", "the music host stopped during the probe")


class MusicHostClient:
    """The music host as the vessel sees it: describe it, play a phrase on it, probe its controls, ask whether it is well.

    Constructing it starts nothing. The worker starts on the first ``describe``, ``play``, ``probe`` or ``exchange`` that
    needs it (concurrent first uses spawn once), and again after it dies, counted against ``MAX_RESTARTS`` spawns in any
    rolling ``RESTART_WINDOW_S`` read from ``clock``; past that the client answers ``host_unavailable`` without spawning
    until the window clears. ``health`` never spawns. After ``close`` every call answers ``host_unavailable``.
    """

    def __init__(
        self,
        *,
        python_path: str,
        host_config_path: str,
        worker_script: str = "scripts/musichost_worker.py",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._python_path = python_path
        self._host_config_path = host_config_path
        self._worker_script = worker_script
        self._clock = clock
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="probos-music")
        self._state = threading.Lock()  # guards the five fields below; held only for non-blocking work
        self._closed = False
        self._worker: _Worker | None = None
        self._starting: concurrent.futures.Future[_Worker] | None = None
        self._spawns: collections.deque[float] = collections.deque()
        self._job_lock = asyncio.Lock()  # one play or probe at a time

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def playing(self) -> bool:
        """True while a play or probe holds the host; never blocks, never spawns."""
        return self._job_lock.locked()

    async def describe(self) -> HostDescription | HostRefusal:
        """The worker's hello, cached for the worker's life; starts the worker on first use. Never raises."""
        ready = await self._ready()
        if isinstance(ready, HostRefusal):
            return ready
        hello = ready.hello
        assert hello is not None  # a worker is ready only once its hello is cached
        return hello

    async def play(self, phrase: Phrase, performance: PerformanceLike, *, record_to: Path | None = None) -> PlayOutcome:
        """Play ``phrase`` with the curves and joins of ``performance``; the host answers within the phrase's seconds
        plus ``RENDER_MARGIN_S``.

        Answers ``busy`` at once while another play or probe runs. On the deadline the worker is stopped, and killed if it
        does not answer within ``STOP_GRACE_S``, and the call answers ``timeout``. A caller's cancellation stops the
        phrase the same way and then re-raises. A worker's failure never raises. ``ValueError`` from ``encode_play`` (a
        performance the wire cannot carry) is a caller bug and propagates, whatever the host's state.

        With ``record_to`` (AD-1378 S2) the host also writes what it played there, as a 24-bit stereo WAV, once the phrase has played in full;
        ``outcome.recording`` says what it wrote. The host refuses a path that is not a new ``rec-<UTC time>-<8 hex>.wav`` in an existing directory.
        """
        wire = encode_play(phrase, performance)
        if self._closed:
            return PlayOutcome("host_unavailable", detail=_CLOSED)
        if self._job_lock.locked():
            return PlayOutcome("busy", detail="another phrase or probe is already running")
        async with self._job_lock:
            return await self._play(phrase, wire, None if record_to is None else str(record_to))

    async def probe(self, controls: list[str] | None = None) -> dict[str, Any] | HostRefusal:
        """What each of ``controls`` (``None``: every mapped control) does to the sound: the worker's ``effects`` mapping,
        control name to ``rms_db_delta``, ``centroid_hz_delta`` and ``param_moved``. Offline; nothing is played.

        Answers ``busy`` at once while a play or another probe runs. The probe is bounded by ``HELLO_TIMEOUT_S``, after
        which the worker is killed. Never raises for a worker's failure.
        """
        if self._closed:
            return HostRefusal("host_unavailable", _CLOSED)
        if self._job_lock.locked():
            return HostRefusal("busy", "another phrase or probe is already running")
        async with self._job_lock:
            return await self._probe(controls)

    async def health(self) -> bool:
        """True when a running worker answers ``idle`` or ``playing`` within ``HEALTH_TIMEOUT_S``, also mid-play.

        Never starts the worker: with none running it is ``False``. Never raises.
        """
        with self._state:
            worker = None if self._closed else self._worker
        if worker is None or not worker.alive:
            return False
        try:
            request_id, line = encode_request("health")
            waiter = _watch(worker.register(request_id))
            await self._written(worker, self._submit_write(worker, line))
            reply = await self._reply(worker, request_id, waiter, HEALTH_TIMEOUT_S)
        except _WorkerLost:
            return False
        if reply is None:
            logger.warning("AD-1378: the music host did not answer health within %g s", HEALTH_TIMEOUT_S)
            return False
        return reply["ok"] and reply.get("state") in ("idle", "playing")

    def exchange(self, line: bytes) -> bytes:
        """Write one request line and return the raw reply line for that line's id, undecoded, within ``HELLO_TIMEOUT_S``.

        For ``probos.audio.expressive.protocol.run_contract`` and the smoke script. Starts the worker if need be. Blocks, so it must
        not be called on the event-loop thread, and it is not for use beside typed calls in flight. A request line with no
        text id raises ``ValueError``; a host that is refused, stopped or silent raises ``OSError`` (``TimeoutError`` when
        silent; the worker is then killed).
        """
        request_id = _peek_id(line)
        if request_id is None:
            raise ValueError("a request line is one JSON object with a text id")
        start = self._begin()
        try:
            worker = start.result(timeout=HELLO_TIMEOUT_S)
        except _Refused as refusal:
            raise OSError(f"the music host is unavailable ({refusal.code}: {refusal.detail})") from None
        except TimeoutError:
            self._abandon(start)
            raise TimeoutError(f"the music host did not answer hello within {HELLO_TIMEOUT_S:g} s") from None
        try:
            reply = worker.register(request_id)
            self._executor.submit(worker.write, line).result(timeout=HELLO_TIMEOUT_S)
            return reply.result(timeout=HELLO_TIMEOUT_S)
        except _WorkerLost as lost:
            raise OSError(f"the music host stopped ({lost.detail})") from None
        except TimeoutError:
            worker.kill("killed", "no reply within the limit")
            raise TimeoutError(f"the music host did not answer within {HELLO_TIMEOUT_S:g} s") from None
        except RuntimeError:  # the executor is shut down: the client was closed
            raise OSError(_CLOSED) from None
        except (OSError, ValueError) as exc:  # the pipe is gone (a closed file raises ValueError)
            worker.kill("exited", f"the music host's input closed ({type(exc).__name__})")
            raise OSError(f"the music host's input closed ({type(exc).__name__})") from None

    def close(self) -> None:
        """Stop the worker and release everything: ``shutdown``, up to ``SHUTDOWN_WAIT_S`` for the exit, then a kill, the
        pipes, the stderr file, the temporary directory and the threads. A play in flight answers ``cancelled``.

        Synchronous (it blocks for about that long; a killed worker that is slow to end adds up to ``_REAP_S * 3``
        for its reader, ``_END_WAIT_S`` for its end and at least 5 s of removal retries: BF-1035), idempotent, and
        never raises. Its last step joins the reader thread, which leaves only once the worker's output pipe has
        closed; if the pipe stays open, that join has no bound, as before BF-1035.
        """
        with self._state:
            if self._closed:
                return
            self._closed = True
            worker, self._worker = self._worker, None
            starting = self._starting
        if starting is not None:
            self._end_start(starting, _Refused("host_unavailable", _CLOSED))
        try:
            if worker is not None:
                self._retire(worker)
        except Exception:  # the vessel is shutting down: log, kill, and go on to the threads
            logger.exception("AD-1378: the music host did not stop cleanly; killing it")
            if worker is not None:
                worker.kill("closed", _CLOSED)  # its reader sees the pipe end, so the executor can be joined
        finally:
            self._executor.shutdown(wait=True, cancel_futures=True)
        logger.info("AD-1378: the music host client closed")

    # -- the typed calls -------------------------------------------------------------------------------------------

    async def _play(self, phrase: Phrase, wire: dict[str, Any], record_to: str | None = None) -> PlayOutcome:
        ready = await self._ready()
        if isinstance(ready, HostRefusal):
            return PlayOutcome(ready.code, detail=ready.detail)
        worker = ready
        deadline = phrase.total_s + RENDER_MARGIN_S
        try:
            request_id, line = encode_request("play", phrase=wire, record_to=record_to)
            waiter = _watch(worker.register(request_id))
            write = self._submit_write(worker, line)
            try:
                await self._written(worker, write)
                reply = await self._reply(worker, request_id, waiter, deadline)
            except asyncio.CancelledError:
                await self._interrupt(worker, request_id, waiter, write)
                raise
            if reply is None:
                await self._interrupt(worker, request_id, waiter, write)
                logger.warning("AD-1378: the phrase ran past its %g s deadline; the music host was stopped", deadline)
                return PlayOutcome("timeout", detail=f"the music host did not finish the phrase within {deadline:g} s")
            return _play_outcome(worker, reply, record_to)
        except _WorkerLost as lost:
            return _lost_play(lost)

    async def _probe(self, controls: list[str] | None) -> dict[str, Any] | HostRefusal:
        ready = await self._ready()
        if isinstance(ready, HostRefusal):
            return ready
        worker = ready
        try:
            request_id, line = encode_request("probe", controls=None if controls is None else list(controls))
            waiter = _watch(worker.register(request_id))
            await self._written(worker, self._submit_write(worker, line))
            reply = await self._reply(worker, request_id, waiter, HELLO_TIMEOUT_S)
            if reply is None:
                logger.warning("AD-1378: the probe ran past %g s; the music host was killed", HELLO_TIMEOUT_S)
                worker.kill("killed", "the probe did not finish in time")
                return HostRefusal("timeout", f"the music host did not finish the probe within {HELLO_TIMEOUT_S:g} s")
            if reply["ok"]:
                _require(worker, reply, ("effects",))
                return reply["effects"]
        except _WorkerLost as lost:
            return _lost_probe(lost)
        code, detail = reply["error"], reply["detail"]
        if code in _PROBE_KEEPS:
            return HostRefusal(code, detail)
        logger.warning("AD-1378: the music host could not probe (%s: %s)", code, detail)
        return HostRefusal("host_failed", f"{code}: {detail}")

    # -- starting the worker ---------------------------------------------------------------------------------------

    async def _ready(self) -> _Worker | HostRefusal:
        """A worker whose hello is cached, started if need be; or the refusal that says why there is none."""
        start = self._begin()
        waiter = _watch(start)
        done, _ = await asyncio.wait({waiter}, timeout=HELLO_TIMEOUT_S)
        if not done:
            self._abandon(start)
            return HostRefusal("host_unavailable", f"the music host did not answer hello within {HELLO_TIMEOUT_S:g} s")
        try:
            return waiter.result()
        except _Refused as refusal:
            return HostRefusal(refusal.code, refusal.detail)

    def _begin(self) -> concurrent.futures.Future[_Worker]:
        """A future for a worker whose hello is cached, spawning one if none runs. Never blocks, on any thread.

        It fails with ``_Refused``. A worker that answered ``no_instrument`` stays up without a hello, and is asked again.
        """
        with self._state:
            if self._closed:
                return _done(_Refused("host_unavailable", _CLOSED))
            worker = self._worker
            if worker is not None and not worker.alive:
                worker = None
            if worker is not None and worker.hello is not None:
                return _done(worker)
            if self._starting is not None:
                return self._starting
            if worker is None:
                refusal = self._spend_restart()
                if refusal is not None:
                    return _done(refusal)
            outcome: concurrent.futures.Future[_Worker] = concurrent.futures.Future()
            self._starting = outcome
            self._executor.submit(self._start, outcome, worker)
            return outcome

    def _spend_restart(self) -> _Refused | None:
        """Count one spawn in the rolling window (the caller holds ``_state``); the refusal when the window is full."""
        now = self._clock()
        while self._spawns and now - self._spawns[0] >= RESTART_WINDOW_S:
            self._spawns.popleft()
        if len(self._spawns) >= MAX_RESTARTS:
            wait_s = RESTART_WINDOW_S - (now - self._spawns[0])
            logger.warning(
                "AD-1378: the music host started %d times in %g s; it will not start again for %.0f s",
                MAX_RESTARTS, RESTART_WINDOW_S, wait_s,
            )
            return _Refused(
                "host_unavailable", f"the music host has already started {MAX_RESTARTS} times in {RESTART_WINDOW_S:g} s",
            )
        self._spawns.append(now)
        return None

    def _start(self, outcome: concurrent.futures.Future[_Worker], worker: _Worker | None) -> None:
        """Executor job: spawn the worker when ``worker`` is ``None``, then ask it ``hello``. ``_answered`` ends the start."""
        if outcome.done():  # its waiters gave up, or the client closed, before this job ran
            return
        try:
            if worker is None:
                worker = self._launch()
            request_id, line = encode_request("hello")
            reply = worker.register(request_id)
        except _Refused as refusal:
            self._end_start(outcome, refusal)
            return
        except _WorkerLost:
            self._end_start(outcome, _Refused("host_unavailable", "the music host stopped before it answered hello"))
            return
        reply.add_done_callback(functools.partial(self._answered, worker, request_id, outcome))
        try:
            worker.write(line)
        except (OSError, ValueError) as exc:  # the pipe is gone, so the host is: its loss ends the start
            worker.kill("exited", f"the music host's input closed ({type(exc).__name__})")

    def _launch(self) -> _Worker:
        """Executor job: start the worker process. Raises ``_Refused`` when it cannot be started."""
        try:
            python = resolve_executable_path(self._python_path)
            script = anchor_install_path(self._worker_script)
            host_config = anchor_install_path(self._host_config_path)
        except (OSError, ValueError) as exc:  # a path the OS cannot represent
            logger.warning(
                "AD-1378: a music host path cannot be resolved (%s: %s); the host is unavailable", type(exc).__name__, exc,
            )
            raise _Refused("host_unavailable", "a music host path cannot be resolved") from None
        if python is None:
            logger.warning("AD-1378: the music host interpreter %s does not exist; the host is unavailable", self._python_path)
            raise _Refused("host_unavailable", "the music host interpreter does not exist")
        directory: Path | None = None
        stderr: IO[bytes] | None = None
        try:
            directory = Path(tempfile.mkdtemp(prefix="probos-musichost-"))
            # BF-918: stderr goes to a file, so the worker's log can never fill a pipe and block it.
            stderr = (directory / "stderr.log").open("wb")
            proc = subprocess.Popen(
                [str(python), "-I", str(script), "--host-config", str(host_config)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr,
                env=trusted_command_env(),
            )
        except OSError as exc:
            if stderr is not None:
                stderr.close()
            if directory is not None:
                shutil.rmtree(directory, ignore_errors=True)
            logger.warning("AD-1378: the music host could not be started (%s: %s); the host is unavailable", type(exc).__name__, exc)
            raise _Refused("host_unavailable", "the music host could not be started") from None
        worker = _Worker(proc, directory, stderr)
        with self._state:
            closed = self._closed
            if not closed:
                self._worker = worker
                worker.reader = self._executor.submit(worker.read_replies)
        if closed:  # closed while Popen ran: close found no worker to stop
            worker.discard()
            raise _Refused("host_unavailable", _CLOSED)
        logger.info("AD-1378: the music host started (pid %d)", proc.pid)
        return worker

    def _answered(
        self,
        worker: _Worker,
        request_id: str,
        outcome: concurrent.futures.Future[_Worker],
        done: concurrent.futures.Future[bytes],
    ) -> None:
        """The hello's answer, or the loss of the worker, on whichever thread delivered it: end the start."""
        try:
            result = self._hello_result(worker, request_id, done)
        except Exception:  # a future's callback cannot raise: end the start here, never leave its waiters to time out
            logger.exception("AD-1378: the hello reply could not be handled; the music host is unavailable")
            worker.kill("protocol", "the hello reply could not be handled")
            result = _Refused("host_unavailable", "the hello reply could not be handled")
        self._end_start(outcome, result)

    def _hello_result(self, worker: _Worker, request_id: str, done: concurrent.futures.Future[bytes]) -> _Worker | _Refused:
        try:
            raw = done.result()
        except _WorkerLost as lost:
            detail = _CLOSED if lost.reason == "closed" else "the music host stopped before it answered hello"
            return _Refused("host_unavailable", detail)
        try:
            reply = decode_reply(raw, request_id)
            description = _describe(reply) if reply["ok"] else None
        except ValueError as exc:
            worker.violate(f"a hello that fails the protocol ({exc})", raw)
            return _Refused("host_unavailable", "the music host sent a hello that breaks the protocol")
        if description is None:
            code, detail = reply["error"], reply["detail"]
            if code == "no_instrument":
                logger.warning("AD-1378: the music host has no instrument loaded (%s)", detail)
                return _Refused("no_instrument", detail)
            logger.warning("AD-1378: the music host refused hello (%s: %s); it is unavailable", code, detail)
            return _Refused("host_unavailable", f"{code}: {detail}")
        worker.hello = description
        logger.info("AD-1378: the music host is ready (%s, instrument %r)", description.engine, description.instrument)
        return worker

    def _end_start(self, outcome: concurrent.futures.Future[_Worker], result: _Worker | _Refused) -> None:
        with self._state:
            if self._starting is outcome:
                self._starting = None
        try:
            if isinstance(result, _Refused):
                outcome.set_exception(result)
            else:
                outcome.set_result(result)
        except concurrent.futures.InvalidStateError:
            pass  # ended already: by the loss of the worker, a close, or a waiter that gave up

    def _abandon(self, start: concurrent.futures.Future[_Worker]) -> None:
        """The hello did not come in time: stop the host being started, or end a start that never began."""
        with self._state:
            worker = self._worker if self._starting is start else None
        logger.warning("AD-1378: the music host did not answer hello within %g s; stopping it", HELLO_TIMEOUT_S)
        if worker is None:
            self._end_start(start, _Refused("host_unavailable", "the music host did not start in time"))
        else:
            worker.kill("killed", "no hello within the limit")

    # -- talking to the worker -------------------------------------------------------------------------------------

    def _submit_write(self, worker: _Worker, line: bytes) -> asyncio.Future[None]:
        """Queue one request line on the executor. The future ends with the write; ``_WorkerLost`` when it cannot queue."""
        try:
            write = asyncio.get_running_loop().run_in_executor(self._executor, worker.write, line)
        except RuntimeError:  # the executor is shut down: the client was closed
            raise _WorkerLost("closed", _CLOSED) from None
        write.add_done_callback(_retrieve)
        return write

    async def _written(self, worker: _Worker, write: asyncio.Future[None]) -> None:
        """Wait for a queued write, shielded so a cancelled caller leaves the write to finish. A closed pipe means a gone host."""
        try:
            await asyncio.shield(write)
        except (OSError, ValueError) as exc:
            raise worker.kill("exited", f"the music host's input closed ({type(exc).__name__})") from None

    async def _reply(
        self, worker: _Worker, request_id: str, waiter: asyncio.Future[bytes], timeout: float,
    ) -> dict[str, Any] | None:
        """The decoded reply to ``request_id``; ``None`` when ``timeout`` passes first.

        Raises ``_WorkerLost`` when the host is gone, or breaks the protocol (it is then killed).
        """
        done, _ = await asyncio.wait({waiter}, timeout=timeout)
        if not done:
            return None
        raw = waiter.result()
        try:
            return decode_reply(raw, request_id)
        except ValueError as exc:
            raise worker.violate(f"a reply that fails the protocol ({exc})", raw) from None

    async def _interrupt(
        self, worker: _Worker, request_id: str, waiter: asyncio.Future[bytes], write: asyncio.Future[None],
    ) -> None:
        """Ask the worker to stop the play ``request_id`` and wait up to ``STOP_GRACE_S`` for the play to end; kill it if not.

        The ``stop`` follows the play's own write, so it can never overtake the request it names. The acknowledgement and
        the play's ``cancelled`` reply may come in either order: each is routed by its id.
        """
        ended = False
        try:
            await asyncio.wait({write}, timeout=STOP_GRACE_S)
            stop_id, line = encode_request("stop", target=request_id)
            worker.register(stop_id)  # the acknowledgement is routed here and dropped
            await self._written(worker, self._submit_write(worker, line))
            done, _ = await asyncio.wait({waiter}, timeout=STOP_GRACE_S)
            ended = bool(done)
        except _WorkerLost:
            ended = True  # the host is gone, or closing: there is nothing left to stop
        finally:
            if not ended:
                worker.kill("killed", "the phrase did not stop when asked")

    # -- closing ---------------------------------------------------------------------------------------------------

    def _retire(self, worker: _Worker) -> None:
        """Ask the worker to exit, give it ``SHUTDOWN_WAIT_S``, kill it, and wait for its reader to release it."""
        worker.closing = True
        try:
            shutdown_id, line = encode_request("shutdown")
            worker.register(shutdown_id)  # its acknowledgement is routed here and dropped
            self._executor.submit(worker.write, line).result(timeout=SHUTDOWN_WAIT_S)
            worker.proc.wait(timeout=SHUTDOWN_WAIT_S)
        except (_WorkerLost, OSError, ValueError, subprocess.TimeoutExpired) as exc:
            logger.warning("AD-1378: the music host did not exit when asked (%s); killing it", type(exc).__name__)
        worker.kill("closed", _CLOSED)
        reader = worker.reader
        if reader is None or reader.cancel():  # no reader will ever run: nothing holds the pipe
            worker.discard()
            return
        try:
            reader.result(timeout=_REAP_S * 3)
        except (TimeoutError, concurrent.futures.CancelledError):
            logger.warning("AD-1378: the music host reader did not stop in time")
        worker.release()
