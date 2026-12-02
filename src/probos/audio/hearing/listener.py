"""AD-1378 S1 -- the hearing listener: one one-shot worker process per listen (contract section 6, 4b).

``HearingListener`` starts ``<python> -I scripts/hearing_worker.py --profile <hearing.json>`` for each listen, with the
environment ``trusted_command_env()`` builds, writes the one ``listen`` request line, holds stdin open, and turns the worker's
lines into callbacks and one ``ListenOutcome``. It never stops a worker, it kills it: for a mute, a shutdown, a cancelled
caller, a deadline or a protocol violation; a killed capture is discarded, whatever the worker had already sent.

Threads. ``Popen`` and the pipe reader run on the listener's own two-thread executor (BF-280: never the event loop, never the
voice executor). The reader hands every line to the loop with ``call_soon_threadsafe`` (P17), so a line is decoded, its
callback run and the outcome decided on the loop thread, which is where ``HearingControl`` emits.

Nothing the worker sends is trusted: a line that fails ``decode_line``, names another request, or comes out of order is a
protocol violation (logged with a bounded ``repr``, the worker killed, the listen ``failed``). So is a reply whose
``recording`` does not match the request: one when none was asked for, none when one was, or a file at another path (AD-1378 S2,
D6). The worker's stderr goes to a file in a private temporary directory (BF-918), and its last bytes to the log only, never to the caller.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any, Literal

from probos.audio.hearing.protocol import (
    MAX_LINE_BYTES,
    CapturedEvent,
    ListenRefusal,
    ListenReply,
    ListeningEvent,
    RecordingFailed,
    RecordingWritten,
    decode_line,
    encode_listen,
)
from probos.audio.tts.piper_backend import anchor_install_path, resolve_executable_path
from probos.execution.command_env import trusted_command_env

logger = logging.getLogger(__name__)

ANALYSIS_MARGIN_S = 30.0  # D8: the deadline is max_s plus this; the G-H3 retake on the real endpoint (4i) sets the final value
STDERR_TAIL_BYTES = 500  # what a worker's log line quotes of its stderr, and no more
LISTEN_STATUSES = (
    "ok", "busy", "cancelled", "muted", "shutdown", "timeout", "host_unavailable",
    "device_unavailable", "device_busy", "device_lost", "analysis_failed", "failed",
)

_REAP_S = 2.0
_REMOVE_TRIES = 10
_REMOVE_PAUSE_S = 0.05
_REPR_LIMIT = 80
_REFUSAL_STATUS = {
    "device_unavailable": "device_unavailable",
    "device_busy": "device_busy",
    "device_lost": "device_lost",
    "analysis_failed": "analysis_failed",
}  # bad_request and unsupported have no status of their own: they are `failed`


@dataclass(frozen=True)
class ListenOutcome:
    """How a listen ended. ``status`` is one of ``LISTEN_STATUSES``; ``reply`` is set only for ``ok``; ``ended_by`` is
    what ``HearingControl.end_listen`` takes (``phrase_end``, ``max_seconds``, ``stop``, ``muted``, ``shutdown`` or
    ``failed``), None when the input was never reported open; ``detail`` is for the log, never for the agent."""

    status: str
    reply: ListenReply | None = None
    ended_by: str | None = None
    detail: str = ""


class _SpawnRefused(Exception):
    """The worker cannot be started; the message is one plain sentence."""


@dataclass
class _Run:
    """One listen: its request, its callbacks, its process and how far the worker has got."""

    request_id: str
    line: bytes
    on_listening: Callable[[ListeningEvent], None]
    on_captured: Callable[[CapturedEvent], None]
    done: asyncio.Future[ListenOutcome]
    stage: str = "start"  # start, listening, captured, replied
    stopped: bool = False  # a kill, deadline, violation or cancel has been decided
    kill_reason: str | None = None  # muted or shutdown: the outcome whatever the worker sent
    proc: subprocess.Popen[bytes] | None = None
    directory: Path | None = None
    stderr: IO[bytes] | None = None
    released: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)
    record_to: str | None = None  # the path the worker was asked to write the capture to (AD-1378 S2, D6)


def _killed(reason: str) -> ListenOutcome:
    return ListenOutcome(reason, ended_by=reason, detail=f"the listen was stopped: {reason}")


def _recording_matches(recording: RecordingWritten | RecordingFailed | None, record_to: str | None) -> bool:
    """A reply carries a ``recording`` exactly when the request named a ``record_to``, and a file report names that path. A failure to write
    is accepted: the listen succeeded and nothing was kept."""
    if record_to is None:
        return recording is None
    if recording is None:
        return False
    return isinstance(recording, RecordingFailed) or recording.path == record_to


def _call(callback: Callable[[Any], None], event: Any) -> None:
    try:
        callback(event)
    except Exception:  # tier 2: a callback must never break the listen
        logger.exception("AD-1378 S1: a listen callback raised")


def _remove_directory(directory: Path | None) -> None:
    """Remove the private directory; Windows can hold a killed process's stderr file for a moment, so retry briefly."""
    if directory is None:
        return
    for _ in range(_REMOVE_TRIES):
        shutil.rmtree(directory, ignore_errors=True)
        if not directory.exists():
            return
        time.sleep(_REMOVE_PAUSE_S)
    logger.warning("AD-1378 S1: the hearing listener's directory %s could not be removed", directory)


def _stderr_tail(directory: Path | None) -> str:
    if directory is None:
        return ""
    try:
        with (directory / "stderr.log").open("rb") as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(0, size - STDERR_TAIL_BYTES))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _reap(proc: subprocess.Popen[bytes]) -> int | None:
    """The exit code, killing a process that closed its output but kept running."""
    try:
        return proc.wait(timeout=_REAP_S)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        return proc.wait(timeout=_REAP_S)
    except subprocess.TimeoutExpired:
        return None


def _release(run: _Run) -> None:
    """Kill the process if it runs, close its pipes and stderr file, remove its directory. Idempotent, never raises."""
    with run.lock:
        if run.released:
            return
        run.released = True
    proc = run.proc
    if proc is not None:
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        _reap(proc)
        for stream in (proc.stdin, proc.stdout):
            try:
                if stream is not None:
                    stream.close()
            except (OSError, ValueError):
                pass
    _close_stderr(run)
    _remove_directory(run.directory)


def _close_stderr(run: _Run) -> None:
    try:
        if run.stderr is not None:
            run.stderr.close()
    except OSError:
        pass


class HearingListener:
    """Runs one hearing worker per listen. See the module docstring."""

    def __init__(self, *, python_path: str, profile_path: str, worker_script: str = "scripts/hearing_worker.py") -> None:
        self._python_path = python_path
        self._profile_path = profile_path
        self._worker_script = worker_script
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="probos-hearing")
        self._run: _Run | None = None
        self._closed = False

    @property
    def listening(self) -> bool:
        """True from the moment a listen is accepted until its outcome is returned."""
        return self._run is not None

    async def listen(
        self,
        *,
        max_s: float,
        until: str,
        on_listening: Callable[[ListeningEvent], None],
        on_captured: Callable[[CapturedEvent], None],
        record_to: str | None = None,
    ) -> ListenOutcome:
        """One listen. The callbacks run on the event loop, each when the worker prints its line. Never raises except
        ``CancelledError`` (the worker is killed first). With ``record_to`` (D6) the worker also writes the capture there
        once its analysis has succeeded, and an ``ok`` outcome's reply reports the file. The listener never removes it: the
        caller keeps it for an ``ok`` reply that says it was written, and discards what a listen with any other outcome
        left at that path."""
        if self._closed:
            return _killed("shutdown")
        if self._run is not None:
            return ListenOutcome("busy", detail="a listen is already running")
        try:
            request_id, line = encode_listen(max_s=max_s, until=until, record_to=record_to)
        except ValueError as exc:
            logger.warning("AD-1378 S1: the listen request is not valid: %s", exc)
            return ListenOutcome("failed", detail=str(exc))
        loop = asyncio.get_running_loop()
        run = _Run(request_id, line, on_listening, on_captured, loop.create_future(), record_to=record_to)
        self._run = run
        try:
            return await self._listen(run, loop, max_s)
        except asyncio.CancelledError:
            self._stop(run, None)
            raise
        except Exception:  # tier 2: log and degrade; the caller is told the listen failed
            logger.exception("AD-1378 S1: the listen failed unexpectedly")
            self._stop(run, None)
            return ListenOutcome("failed", ended_by="failed", detail="the hearing listener failed")
        finally:
            self._run = None

    def kill(self, reason: Literal["muted", "shutdown"]) -> None:
        """Stop the listen in flight now: its outcome is ``reason`` and nothing it measured is kept. Synchronous, never
        blocks, and a no-op when no listen is in flight."""
        run = self._run
        if run is None:
            return
        if run.kill_reason is None:
            run.kill_reason = reason
        self._stop(run, _killed(reason))

    def close(self) -> None:
        """Shutdown: kill a listen in flight and remove its directory. Idempotent, never raises."""
        self._closed = True
        run = self._run
        try:
            if run is not None:
                self.kill("shutdown")
                _close_stderr(run)
                _remove_directory(run.directory)
            self._executor.shutdown(wait=False, cancel_futures=True)
        except Exception:  # tier 2: a shutdown must not raise
            logger.exception("AD-1378 S1: the hearing listener could not be closed cleanly")

    async def _listen(self, run: _Run, loop: asyncio.AbstractEventLoop, max_s: float) -> ListenOutcome:
        try:
            await loop.run_in_executor(self._executor, self._spawn_sync, run)
        except _SpawnRefused as refused:
            return ListenOutcome("host_unavailable", detail=str(refused))
        if run.stopped or self._closed:  # a kill or a close landed while the process was being created
            self._stop(run, _killed(run.kill_reason or "shutdown"))
            _release(run)
            return run.done.result()
        self._executor.submit(self._read_lines, run, loop)
        done, _ = await asyncio.wait({run.done}, timeout=max_s + ANALYSIS_MARGIN_S)
        if not done:
            logger.warning("AD-1378 S1: the hearing listen passed its %g s deadline; stopping the worker", max_s + ANALYSIS_MARGIN_S)
            self._stop(run, ListenOutcome("timeout", ended_by="failed", detail="the listen passed its deadline"))
        outcome = run.done.result()
        if run.kill_reason is not None and outcome.status != run.kill_reason:
            return _killed(run.kill_reason)  # a kill after the reply arrived still discards it
        return outcome

    def _spawn_sync(self, run: _Run) -> None:
        """Executor job: start the worker process and keep it on ``run``. Raises ``_SpawnRefused`` when it cannot start."""
        try:
            python = resolve_executable_path(self._python_path)
            script = anchor_install_path(self._worker_script)
            profile = anchor_install_path(self._profile_path)
        except (OSError, ValueError) as exc:  # a path the OS cannot represent
            logger.warning("AD-1378 S1: a hearing path cannot be resolved (%s: %s); hearing is unavailable", type(exc).__name__, exc)
            raise _SpawnRefused("a hearing path cannot be resolved") from None
        if python is None:
            logger.warning("AD-1378 S1: the hearing interpreter %s does not exist; hearing is unavailable", self._python_path)
            raise _SpawnRefused("the hearing interpreter does not exist")
        directory: Path | None = None
        stderr: IO[bytes] | None = None
        try:
            directory = Path(tempfile.mkdtemp(prefix="probos-hearing-"))
            # BF-918: stderr goes to a file, so the worker's log can never fill a pipe and block it.
            stderr = (directory / "stderr.log").open("wb")
            proc = subprocess.Popen(
                [str(python), "-I", str(script), "--profile", str(profile)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=stderr,
                env=trusted_command_env(),
            )
        except OSError as exc:
            if stderr is not None:
                stderr.close()
            _remove_directory(directory)
            logger.warning("AD-1378 S1: the hearing worker could not be started (%s: %s); hearing is unavailable", type(exc).__name__, exc)
            raise _SpawnRefused("the hearing worker could not be started") from None
        run.proc, run.directory, run.stderr = proc, directory, stderr
        if run.stopped:  # stopped while Popen ran: nothing else will find this process
            _release(run)
        else:
            logger.info("AD-1378 S1: the hearing worker started (pid %d)", proc.pid)

    def _read_lines(self, run: _Run, loop: asyncio.AbstractEventLoop) -> None:
        """Executor job, the only reader: write the request, hand each line to the loop, report the end, release."""
        proc = run.proc
        assert proc is not None and proc.stdin is not None and proc.stdout is not None
        try:
            # best effort: a stop can land between this check and the write (`_stop` never blocks), so the line may reach a
            # worker already being killed; the guarantee is that the worker is killed at the stop.
            if not run.stopped:
                proc.stdin.write(run.line)
                proc.stdin.flush()
            while True:
                raw = proc.stdout.readline(MAX_LINE_BYTES + 1)
                if not raw:
                    break
                loop.call_soon_threadsafe(self._on_line, run, raw)
        except (OSError, ValueError, RuntimeError):  # a pipe that ended (or a loop that closed) under the thread
            pass
        code = _reap(proc)
        tail = _stderr_tail(run.directory)
        try:
            loop.call_soon_threadsafe(self._on_exit, run, code, tail)
        except RuntimeError:  # the loop is closed: nobody is waiting
            pass
        _release(run)

    def _on_line(self, run: _Run, raw: bytes) -> None:
        """Loop thread: decode one line, advance the listen, run its callback."""
        if run.done.done() or run.stopped:
            return  # decided already: nothing the worker still sends reaches anyone
        try:
            message = decode_line(raw, run.request_id)
        except ValueError as exc:
            self._violate(run, f"a line that fails the wire ({exc})", raw)
            return
        if isinstance(message, ListeningEvent):
            if run.stage != "start":
                self._violate(run, "a listening event out of order", raw)
                return
            run.stage = "listening"
            _call(run.on_listening, message)
        elif isinstance(message, CapturedEvent):
            if run.stage != "listening":
                self._violate(run, "a captured event out of order", raw)
                return
            run.stage = "captured"
            _call(run.on_captured, message)
        elif isinstance(message, ListenRefusal):
            logger.warning("AD-1378 S1: the hearing worker refused the listen (%s: %s)", message.error, message.detail)
            status = _REFUSAL_STATUS.get(message.error, "failed")
            self._stop(run, ListenOutcome(status, ended_by=None if run.stage == "start" else "failed", detail=message.detail))
        elif run.stage != "captured":
            self._violate(run, "a reply before captured", raw)
        elif not _recording_matches(message.recording, run.record_to):
            self._violate(run, "a recording that does not match the request", raw)
        else:
            self._stop(run, ListenOutcome("ok", reply=message, ended_by=message.window.ended_by))

    def _on_exit(self, run: _Run, code: int | None, tail: str) -> None:
        """Loop thread: the worker has ended. With no final answer yet, R15: exit 2 before ``listening`` is
        ``host_unavailable`` (nothing was opened); anything else without a reply is ``failed``."""
        if run.done.done():
            return
        logger.warning(
            "AD-1378 S1: the hearing worker exited (code %s) without a reply; the tail of its stderr: %r", code, tail,
        )
        if run.stage == "start" and code == 2:
            outcome = ListenOutcome("host_unavailable", detail="the hearing worker could not start")
        else:
            outcome = ListenOutcome("failed", ended_by=None if run.stage == "start" else "failed", detail="the hearing worker ended without a reply")
        self._stop(run, outcome)

    def _violate(self, run: _Run, problem: str, raw: bytes) -> None:
        logger.warning(
            "AD-1378 S1: the hearing worker broke the protocol (%s); the line begins %r; stopping it", problem, raw[:_REPR_LIMIT],
        )
        outcome = ListenOutcome("failed", ended_by=None if run.stage == "start" else "failed", detail="the hearing worker broke the protocol")
        self._stop(run, outcome)

    def _stop(self, run: _Run, outcome: ListenOutcome | None) -> None:
        """Decide the outcome (the first one wins) and kill the process if it runs. Never blocks."""
        if outcome is not None and not run.done.done():
            run.done.set_result(outcome)
        run.stopped = True
        proc = run.proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
