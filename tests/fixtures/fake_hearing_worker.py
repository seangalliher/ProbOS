"""AD-1378 S1 (#1935): a stand-in hearing worker, for tests that run a process. Nothing here needs a third-party package.

Run as the listener runs the real worker: ``python -I <this file> --profile <hearing.json>``, plus the options below
(``--profile`` and anything else it does not know is accepted and ignored). It speaks hearing wire v1
(``scripts/hearing_worker.py``'s boundary) with no device, no librosa and no audio: it reads one request line, prints the
``listening`` event, waits ``--hold`` seconds or until its stdin closes, prints the ``captured`` event, then prints the
reply. Lines are ASCII JSON, flushed one by one. An unreadable request line is exit 3, a ``v`` other than 1 is exit 4,
end of stdin before a request is exit 0, and a ``--frames`` file it cannot read is exit 2, as for the real worker.

Options:

``--frames FILE``       the reply to send: a JSON object whose ``v`` and ``id`` are replaced by the request's, and which
                        is a success reply unless it says ``"ok": false``. Without it the reply is ``DEFAULT_REPLY``: 43
                        frames of a steady 440 Hz.
``--fail CODE``         refuse with CODE (one of ``ERROR_CODES``) instead of sending the reply. ``bad_request``,
                        ``device_unavailable``, ``device_busy`` and ``unsupported`` are sent before any event, as the real
                        worker sends them when the stream never opened; ``device_lost`` after ``listening`` with no
                        ``captured``; ``analysis_failed`` after ``captured``.
``--crash-after E``     ``os._exit(9)`` right after printing event E (``listening`` or ``captured``): no reply.
``--hang``              after ``captured``, never reply: only a kill ends it.
``--slow-listening S``  sleep S seconds before printing ``listening``.
``--hold S``            wait S seconds (default 0) between ``listening`` and ``captured``. A closed stdin ends the wait
                        early and the capture with ``ended_by: "stop"``, in the event and in the reply's own ``window``
                        (with ``captured_s`` the time held). The reply's frame arrays and onsets are then cut to that
                        window (no frames at all below one analysis frame) and ``waited_s`` is kept inside it; the rest
                        of the reply is sent as it is.
``--record FILE``       write the request line it received to FILE.
``--timeline FILE``     append to FILE, one JSON object per line (``{"name": ..., "t": ...}``), the double's own
                        ``time.monotonic()`` at ``request_at``, ``listening_at``, ``hold_began_at``, ``captured_at``,
                        ``reply_delay_began_at`` and ``reply_at``, each written just before the line or wait it marks.
                        A test measures a delay between two of them, not from the moment its own reader dequeued a
                        line. A mark that cannot be written is reported on stderr and never stops the protocol.
``--reply-delay S``     wait S seconds (default 0) after ``captured`` and before the reply (or the refusal); a kill during
                        the wait ends the process with no reply.
``--write-wav``         a request that names ``record_to`` gets a short mono 24-bit WAV there (a ``.part``, then
                        ``os.replace``, as the worker writes it), written after the wait and the refusal checks and just
                        before the reply, so a refused, killed or hung listen keeps nothing. The reply's ``recording`` is
                        the file's ``path``, ``frames``, ``sample_rate`` (the reply's own ``analysis.sample_rate``),
                        ``channels`` (1) and ``bytes``. Without it a ``record_to`` is accepted and nothing is written or
                        said, which is a reply that does not match the request.
``--write-fail``        a request that names ``record_to`` is answered ``{"error": "write_failed", "detail": ...}`` and no
                        file is written. It takes the place of ``--write-wav`` when both are given.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import struct
import sys
import threading
import time
import wave
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = 1
ERROR_CODES = ("bad_request", "device_unavailable", "device_busy", "device_lost", "analysis_failed", "unsupported")
EARLY_FAILURES = ("bad_request", "device_unavailable", "device_busy", "unsupported")
MAX_LINE_BYTES = 1 << 20
CRASH_EXIT_CODE = 9
HANG_S = 3600.0
FRAMES = 43
_ID = re.compile(r"[0-9a-f]{32}")

DEFAULT_REPLY: dict[str, Any] = {
    "ok": True,
    "engine": "librosa",
    "engine_version": "fake",
    "analysis": {
        "method": "pyin+yin",
        "frame_length": 4096,
        "hop_length": 512,
        "sample_rate": 44100,
        "fmin_hz": 175.0,
        "fmax_hz": 1760.0,
        "refined_fraction": 1.0,
    },
    "window": {
        "captured_s": 0.5,
        "ended_by": "phrase_end",
        "waited_s": 0.0,
        "noise_floor_dbfs": -80.0,
        "peak_dbfs": -12.0,
        "clipped": False,
        "overflows": 0,
        "gate_dbfs": -45.0,
    },
    "frames": {
        "hop_s": 0.0116,
        "f0_hz": [440.0] * FRAMES,
        "voiced_p": [0.99] * FRAMES,
        "rms_dbfs": [-20.0] * FRAMES,
    },
    "onsets_s": [0.0],
}


def parse_options(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--frames", type=Path, default=None)
    parser.add_argument("--fail", choices=ERROR_CODES, default=None)
    parser.add_argument("--crash-after", choices=("listening", "captured"), default=None)
    parser.add_argument("--hang", action="store_true")
    parser.add_argument("--slow-listening", type=float, default=0.0)
    parser.add_argument("--hold", type=float, default=0.0)
    parser.add_argument("--reply-delay", type=float, default=0.0)
    parser.add_argument("--record", type=Path, default=None)
    parser.add_argument("--timeline", type=Path, default=None)
    parser.add_argument("--write-wav", action="store_true")
    parser.add_argument("--write-fail", action="store_true")
    return parser.parse_known_args(argv)


def _stop(code: int, message: str) -> SystemExit:
    print(f"fake hearing worker: {message}", file=sys.stderr, flush=True)
    return SystemExit(code)


def load_reply(path: Path | None) -> dict[str, Any]:
    if path is None:
        return copy.deepcopy(DEFAULT_REPLY)
    try:
        loaded = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise _stop(2, f"cannot read --frames {path}: {exc}") from None
    if not isinstance(loaded, dict):
        raise _stop(2, f"--frames {path} must hold one JSON object")
    return loaded


def read_request(raw: bytes) -> dict[str, Any]:
    try:
        request = json.loads(raw.decode("ascii"))
    except ValueError:  # JSONDecodeError and UnicodeDecodeError
        raise _stop(3, "unreadable request line") from None
    if not isinstance(request, dict) or "v" not in request:
        raise _stop(3, "a request line is not an object with a v")
    if type(request["v"]) is not int or request["v"] != PROTOCOL_VERSION:
        raise _stop(4, "request version is not 1")
    if not isinstance(request.get("id"), str) or _ID.fullmatch(request["id"]) is None:
        raise _stop(3, "a request line has no 32-hex id")
    return request


def send(body: dict[str, Any]) -> None:
    line = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
    sys.stdout.buffer.write(line)
    sys.stdout.buffer.flush()


def refusal(request_id: str, code: str) -> dict[str, Any]:
    return {
        "v": PROTOCOL_VERSION,
        "id": request_id,
        "ok": False,
        "error": code,
        "detail": f"fake hearing worker: refusing with {code}",
    }


def watch_stdin(stopped: threading.Event) -> None:
    """Sets ``stopped`` when the pipe from the listener ends."""

    def watch() -> None:
        try:
            while os.read(0, 4096):
                pass
        except OSError:
            pass
        stopped.set()

    threading.Thread(target=watch, name="fake-hearing-stdin", daemon=True).start()


def stopped_window(reply: dict[str, Any], held_s: float) -> None:
    """Make a reply's measurements describe a capture that ended after ``held_s`` seconds: the window, the frame
    arrays (empty below one analysis frame, as the worker's are) and the onsets all lie inside it."""
    window, frames, analysis = (reply.get(key) for key in ("window", "frames", "analysis"))
    if not isinstance(window, dict):
        return
    window.update(captured_s=held_s, ended_by="stop")
    if isinstance(window.get("waited_s"), (int, float)):
        window["waited_s"] = min(window["waited_s"], held_s)
    if isinstance(frames, dict):
        analysis = analysis if isinstance(analysis, dict) else {}
        rate, length, hop = (analysis.get(key) for key in ("sample_rate", "frame_length", "hop_length"))
        if all(type(value) in (int, float) and value > 0 for value in (rate, length, hop)):
            samples = int(held_s * rate)
            keep = 0 if samples < length else 1 + samples // int(hop)
        elif type(frames.get("hop_s")) in (int, float) and frames["hop_s"] > 0:
            keep = int(held_s / frames["hop_s"])
        else:
            keep = None
        if keep is not None:
            for key in ("f0_hz", "voiced_p", "rms_dbfs"):
                if isinstance(frames.get(key), list):
                    frames[key] = frames[key][:keep]
    if isinstance(reply.get("onsets_s"), list):
        reply["onsets_s"] = [value for value in reply["onsets_s"] if type(value) in (int, float) and value <= held_s]


def recording_for(options: argparse.Namespace, request: dict[str, Any], reply: dict[str, Any]) -> dict[str, Any] | None:
    """The ``recording`` a success reply carries for a request that names ``record_to``, or None when the reply says nothing of one: the
    request names none, neither ``--write-*`` option is given, or the reply is a refusal from ``--frames``. ``--write-fail`` is the failure
    form with no file; ``--write-wav`` is a short mono 24-bit WAV at the path (a ``.part``, then ``os.replace``) at the reply's own sample
    rate. A path it cannot write is an error of the test, not a ``write_failed``: the double stops."""
    path = request.get("record_to")
    if not isinstance(path, str) or not (options.write_wav or options.write_fail) or reply.get("ok") is False:
        return None
    if options.write_fail:
        return {"error": "write_failed", "detail": "fake hearing worker: the write failed"}
    analysis = reply.get("analysis") if isinstance(reply.get("analysis"), dict) else {}
    rate = analysis.get("sample_rate")
    if type(rate) is not int or rate <= 0:
        rate = DEFAULT_REPLY["analysis"]["sample_rate"]
    frames = rate // 20
    pcm = b"".join(struct.pack("<i", index * 997 % 4000000 - 2000000)[:3] for index in range(frames))
    part = path + ".part"
    with open(part, "xb") as handle:
        with wave.open(handle, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(3)
            writer.setframerate(rate)
            writer.writeframes(pcm)
    os.replace(part, path)
    return {"path": path, "frames": frames, "sample_rate": rate, "channels": 1, "bytes": os.path.getsize(path)}


class Timeline:
    """The double's own clock (``time.monotonic``) at each step, appended to ``--timeline FILE`` before the line or the
    wait it marks, so a test can compare what the producer did without reading a clock of its own. One append per
    mark, never a rename (Windows refuses a rename onto a file a reader holds open); a mark that cannot be written is
    reported on stderr and the protocol carries on."""

    def __init__(self, path: Path | None) -> None:
        self.path = path

    def mark(self, name: str) -> None:
        moment = time.monotonic()
        if self.path is None:
            return
        try:
            with self.path.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(json.dumps({"name": name, "t": moment}) + "\n")
        except OSError as error:
            print(f"fake_hearing_worker: timeline mark {name} not written: {error}", file=sys.stderr, flush=True)


def main(argv: list[str] | None = None) -> int:
    options, _ = parse_options(sys.argv[1:] if argv is None else argv)
    reply = load_reply(options.frames)
    raw = sys.stdin.buffer.readline(MAX_LINE_BYTES + 1)
    if not raw:
        return 0
    request = read_request(raw)
    request_id = request["id"]
    timeline = Timeline(options.timeline)
    timeline.mark("request_at")
    if options.record is not None:
        options.record.write_bytes(raw.rstrip(b"\r\n") + b"\n")
    if options.fail in EARLY_FAILURES:
        send(refusal(request_id, options.fail))
        return 0
    if options.slow_listening > 0:
        time.sleep(options.slow_listening)
    stopped = threading.Event()
    watch_stdin(stopped)
    analysis = reply.get("analysis") if isinstance(reply.get("analysis"), dict) else {}
    rate = analysis.get("sample_rate")
    timeline.mark("listening_at")
    send({
        "v": PROTOCOL_VERSION,
        "id": request_id,
        "event": "listening",
        "input_label": "fake input",
        "channel": 1,
        "channels_open": 2,
        "sample_rate": rate if type(rate) is int and rate > 0 else DEFAULT_REPLY["analysis"]["sample_rate"],
        "exclusive": False,
        "source": "device",
        "started_ns": time.time_ns(),
    })
    if options.crash_after == "listening":
        os._exit(CRASH_EXIT_CODE)
    if options.fail == "device_lost":
        send(refusal(request_id, "device_lost"))
        return 0
    began = time.monotonic()
    timeline.mark("hold_began_at")
    stopped_early = stopped.wait(options.hold)
    held_s = round(time.monotonic() - began, 4)
    window = reply.get("window") if isinstance(reply.get("window"), dict) else {}
    if stopped_early:
        stopped_window(reply, held_s)
    timeline.mark("captured_at")
    send({
        "v": PROTOCOL_VERSION,
        "id": request_id,
        "event": "captured",
        "captured_s": window.get("captured_s", held_s),
        "ended_by": window.get("ended_by", "phrase_end"),
    })
    if options.crash_after == "captured":
        os._exit(CRASH_EXIT_CODE)
    timeline.mark("reply_delay_began_at")
    if options.reply_delay > 0:
        time.sleep(options.reply_delay)
    while options.hang:
        time.sleep(HANG_S)
    recording = None if options.fail is not None else recording_for(options, request, reply)
    timeline.mark("reply_at")
    if options.fail is not None:
        send(refusal(request_id, options.fail))
        return 0
    body = {key: value for key, value in reply.items() if key not in ("v", "id")}
    if recording is not None:
        body["recording"] = recording
    send({"v": PROTOCOL_VERSION, "id": request_id, "ok": True, **body})
    return 0


if __name__ == "__main__":
    sys.exit(main())
