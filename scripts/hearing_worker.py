"""AD-1378 S1 (#1935): the ProbOS hearing worker. ProbOS starts it for one listen; it is not part of the ProbOS process.

Run by ``HearingListener`` (``src/probos/audio/hearing/listener.py``) as
``<tools/hearing/venv python> -I scripts/hearing_worker.py --profile <tools/hearing/hearing.json>``, once per listen.
``-I`` keeps ``PYTHON*`` variables, the user site, this directory and the working directory off ``sys.path``. It
cannot import ``probos`` because ``tools/hearing/venv`` does not contain it (``scripts/hearing-fetch.ps1`` checks
this), not because of ``-I``.

Protocol (hearing wire v1, ``prompts/ad-1378-s1-hearing-the-violin.md`` section 6): one ASCII JSON request line in,
``{"v", "id", "op": "listen", "max_s", "until", "fmin_hz", "fmax_hz"}``. The worker opens the profile's input, prints the
``listening`` event once the stream is open (for a clip, once the file is read), captures until the phrase ends, ``max_s``
passes or stdin ends, closes the device, prints the ``captured`` event, analyses with librosa pYIN refined by YIN, and
prints one reply line: numbers measured from the sound, never samples. A request it can read but must refuse
(``bad_request``) or a device that fails is answered with a refusal and exit 0. A line it cannot read ends it (exit 3), a
``v`` other than 1 ends it (exit 4), and a profile or an import it cannot load ends it before any audio (exit 2). End of
stdin before a request is exit 0. Logs go to stderr; library prints go there too.

A ``listen`` may carry ``record_to`` (AD-1378 S2, D6), a key the request leaves out when there is none: an absolute path to a new ``.wav``
named as a recording id (``RECORDING_NAME``), in a directory that exists. The worker refuses anything else ``bad_request``, before it opens
the input. Once the analysis has succeeded, with the device closed, the captured channel is written there as the capture heard it (mono, at
the capture rate, 24-bit): to ``<path>.part``, synced, then renamed, and only then is the reply printed. The reply gains ``recording``: the
file's ``path``, ``frames``, ``sample_rate``, ``channels`` and ``bytes``, or ``{"error": "write_failed", "detail": ...}``, which never fails
the listen. A listen that is refused or fails leaves neither the file nor a ``.part``. A kill before the write keeps nothing, and a kill during
or after it leaves a ``.part`` or the file, which the vessel discards (S1 D10). A ``listen`` without ``record_to`` is S1's, and so is its reply.

The Windows pipe rule: no thread blocks in a read of the inherited stdin pipe while anything else in the process can
run (a blocked read stalls the next native import, numpy or librosa, for good). The request line is the only blocking
read, on the main thread before any other thread starts; after it, ``stdin_reader`` watches the pipe by polling
``PeekNamedPipe`` (``STDIN_POLL_S``), so ``watch_stdin`` never blocks in a read.

Operator flags (the vessel never passes them): ``--clip WAV`` analyses a file and prints the reply, with no events;
``--capture-clip OUT --seconds N`` records the profile's channel to a 24-bit WAV, only under ``tools/hearing/clips/``;
``--devices`` lists the capture endpoints and opens nothing; ``--selftest`` synthesises its cases in memory, analyses
them and prints each case's frames and ground truth (no device, no file, and ``--profile`` only for its gate);
``--level --seconds N`` reads the profile's input for N seconds and prints each channel's level twice a second, then
the profile channel's noise floor and a suggested ``gate.sound_dbfs`` (it opens the device, keeps no audio).

License posture: this file imports only the standard library at module level. numpy (BSD-3-Clause), sounddevice (MIT,
with PortAudio, MIT-style) and soundfile (BSD-3-Clause, bundling libsndfile, LGPL-2.1-or-later) are imported inside
``load_capture``, ``load_devices``, ``write_clip`` and the numpy helpers (``write_recording`` among them, which writes with the standard
library's ``wave`` and takes no soundfile). librosa (ISC) and what it requires (numba,
llvmlite, scipy, scikit-learn, joblib, pooch, lazy_loader, decorator, msgpack; soxr, LGPL-2.1-or-later) are imported
inside ``load_analysis``. The operator installs them, unmodified, into ``tools/hearing/venv`` (``scripts/hearing-fetch.ps1``).
ProbOS exchanges one request line in and numbers out with this process (THIRD_PARTY_LICENSES.md, "License policy").
"""

from __future__ import annotations

import argparse
import functools
import importlib.util
import json
import logging
import math
import os
import queue
import re
import sys
import threading
import time
import traceback
import uuid
import wave
from pathlib import Path
from typing import IO, Any, Callable, Mapping, NamedTuple, Protocol, Sequence, cast

# The wire's constants. ``probos.audio.hearing.protocol`` holds the originals; this process cannot import them, and
# the faculty's tests pin the two sides to one wire.
PROTOCOL_VERSION = 1
ERROR_CODES = (
    "bad_request",
    "device_unavailable",
    "device_busy",
    "device_lost",
    "analysis_failed",
    "unsupported",
)
UNTIL_VALUES = ("phrase_end", "window_end")
ENDED_BY = ("phrase_end", "max_seconds", "stop")
MAX_LINE_BYTES = 1 << 20
MAX_FRAMES = 8000
DETAIL_MAX_CHARS = 300
MAX_S_RANGE = (1.0, 60.0)
RECORDING_CHANNELS = 1  # a recording is the capture's one channel (AD-1378 S2, D6)

# The worker's own limits.
EXIT_CANNOT_START = 2
EXIT_UNREADABLE_LINE = 3
EXIT_BAD_VERSION = 4
RMS_FLOOR_DBFS = -200.0  # digital silence is sent as this, because the wire carries no infinity
F0_DIGITS = 2  # 0.01 Hz
VOICED_DIGITS = 3
DB_DIGITS = 1  # 0.1 dB
TIME_DIGITS = 4  # 0.0001 s
FRACTION_DIGITS = 3
CAPTURE_BLOCKSIZE = 1024
ANALYSIS_PACKAGES = ("librosa", "numba")  # what the analysis imports; checked before the input opens
PORTAUDIO_UNSUPPORTED_CODES = (-9997, -9994)  # paInvalidSampleRate, paSampleFormatNotSupported
POLL_S = 0.05
STDIN_POLL_S = 0.05  # how long the stdin watcher waits between looks at an empty Windows pipe
STDIN_CHUNK_BYTES = 4096
FILE_TYPE_PIPE = 0x0003  # kernel32 GetFileType's answer for a pipe
ERROR_BROKEN_PIPE = 109  # PeekNamedPipe's answer when the other end has closed: end of input
YIN_MAX_CENTS = 50.0
CLIP_LEVEL = 0.999  # a sample this close to full scale counts as clipped
NOISE_FLOOR_PERCENTILE = 10.0
CLIPS_DIR = Path(__file__).resolve().parents[1] / "tools" / "hearing" / "clips"
_EPS = 1e-9  # float slack on the gate's accumulated seconds
_logger = logging.getLogger("hearing_worker")  # unconfigured, logging's last-resort handler writes its WARNINGs to stderr

# --level and --selftest.
LEVEL_INTERVAL_S = 0.5  # one --level line per this many seconds of audio
LEVEL_GRACE_S = 5.0  # how long past --seconds a stream that delivers too little is waited for
GATE_MARGIN_DB = 15.0  # the suggested gate.sound_dbfs: the profile channel's noise floor plus this
SELFTEST_RATE = 44100
SELFTEST_PITCH_HZ = (175.0, 1760.0)  # the example profile's range, whatever range the operator's profile names
SELFTEST_TONE_DBFS = -25.0  # a tone's RMS at its loudest: 20 dB above the default gate
SELFTEST_NOISE_BELOW_DB = 30.0  # the white noise under the first eight cases' tones and sequence: -55 dBFS, 10 dB below the default gate
SELFTEST_QUIET_NOISE_BELOW_DB = 45.0  # the last two cases' (tone-a4-noise70, reattack-four-notes-noise70): -70 dBFS
SELFTEST_HARMONICS = 8  # on top of the fundamental, at 1/k
SELFTEST_ATTACK_S = 0.05
SELFTEST_TONE_S = 3.0
SELFTEST_SILENCE_S = 2.0
SELFTEST_SEED = 1378
SELFTEST_TONES = (  # (name, MIDI number, cents from it)
    ("tone-g3", 55, 0.0),
    ("tone-d4", 62, 0.0),
    ("tone-a4", 69, 0.0),
    ("tone-e5", 76, 0.0),
    ("tone-a4-plus-7-cents", 69, 7.0),
    ("tone-a4-minus-13-cents", 69, -13.0),
)
SELFTEST_SEQUENCE = (69, 69, 76, 76)  # A4 A4 E5 E5: a repeated note is the hard re-attack
SELFTEST_NOTE_S = 0.7  # each note is struck, fades by SELFTEST_NOTE_DECAY_DB and is struck again: no silence between
SELFTEST_NOTE_ATTACK_S = 0.015
SELFTEST_NOTE_DECAY_DB = 12.0
SELFTEST_LEAD_S = 0.3  # noise alone before the first note and after the last

# hearing.json v1.
LABEL_MAX_CHARS = 60
PITCH_FMIN_RANGE = (20.0, 2000.0)
PITCH_FMAX_MAX = 4200.0
CHANNEL_RANGE = (1, 64)
SAMPLE_RATE_RANGE = (8000, 192000)
GATE_SOUND_DBFS_RANGE = (-90.0, -10.0)
GATE_SECONDS_RANGE = (0.01, 60.0)
DEFAULT_SOUND_DBFS = -45.0
DEFAULT_MIN_SOUND_S = 0.2
DEFAULT_PHRASE_GAP_S = 1.5
_PROFILE_KEYS = ("v", "input", "label", "pitch", "gate")
_DEVICE_KEYS = ("device", "host_api", "channel", "exclusive", "sample_rate")
_CLIP_KEYS = ("clip",)
_PITCH_KEYS = ("fmin_hz", "fmax_hz")
_GATE_KEYS = ("sound_dbfs", "min_sound_s", "phrase_gap_s")
_REQUEST_KEYS = ("v", "id", "op", "max_s", "until", "fmin_hz", "fmax_hz")
_OPTIONAL_REQUEST_KEYS = ("record_to",)  # accepted and never required: a listen without a recording is S1's request exactly
RECORDING_NAME = re.compile(r"rec-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\.wav")  # D6: a recording id's file name (the contract's \d, ASCII digits only)
PCM24_BYTES = 3
PCM24_FULL_SCALE = 8388607.0  # 2**23 - 1: +1.0 is the largest 24-bit sample, -1.0 its negative
_ID = re.compile(r"[0-9a-f]{32}")


class WorkerError(Exception):
    """A refusal or failure with the protocol error code its reply carries (one of ``ERROR_CODES``)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class RequestError(WorkerError):
    """A request line the worker could read (``v`` 1, a 32-hex id) but must refuse: the reply is ``bad_request``."""

    def __init__(self, request_id: str, detail: str) -> None:
        super().__init__("bad_request", detail)
        self.request_id = request_id


class UnreadableLine(ValueError):
    """A request line the worker cannot read at all (exit 3)."""


class WrongVersion(ValueError):
    """A request line whose ``v`` is not 1 (exit 4)."""


class ProfileError(ValueError):
    """``hearing.json`` is unusable. ``key`` names the first bad key (dotted when nested), or is None for the file."""

    def __init__(self, key: str | None, problem: str) -> None:
        super().__init__(f"{key}: {problem}" if key else problem)
        self.key = key
        self.problem = problem


class _ClientGone(Exception):
    """The pipe to the listener is closed: nothing is left to reply to."""


class Recording(NamedTuple):
    """What a capture hands to the analysis: one channel of float32 samples at ``sample_rate``, and how it ended."""

    samples: Any
    sample_rate: int
    captured_s: float
    ended_by: str
    waited_s: float
    overflows: int


class Capture(Protocol):
    """One input, opened for one listen. ``start`` opens it and returns the ``listening`` fields after ``input_label``;
    ``finish`` waits for the phrase, ``max_s`` or ``stop``, closes the device and returns the recording; ``close``
    releases anything still open and returns a sentence when it did not close cleanly."""

    def start(self, max_s: float, gate: PhraseGate) -> dict[str, Any]: ...

    def finish(self, stop: threading.Event) -> Recording: ...

    def close(self) -> str | None: ...


class Analysis(Protocol):
    """What ``load_analysis`` returns: pitch, level and onsets of one channel, as plain lists for ``build_reply``."""

    def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]: ...


# ---- hearing.json ----------------------------------------------------------------------------------------------


def _profile_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: set[str] = set()
    for key, _ in pairs:
        if key in seen:
            raise ProfileError(key, "appears more than once")
        seen.add(key)
    return dict(pairs)


def _profile_constant(name: str) -> Any:
    raise ProfileError(None, f"holds {name}, which is not JSON")


def _number(value: object) -> float | None:
    """``value`` as a finite float, or None when it is not a finite number (a bool is not a number)."""
    if type(value) is not int and type(value) is not float:
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _text(value: object, key: str) -> str:
    if type(value) is not str or not value.strip():
        raise ProfileError(key, "must be non-empty text")
    return value


def _whole(value: object, key: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ProfileError(key, f"must be a whole number from {low} to {high}")
    return value


def _real(value: object, key: str, low: float, high: float) -> float:
    number = _number(value)
    if number is None or not low <= number <= high:
        raise ProfileError(key, f"must be a number from {low:g} to {high:g}")
    return number


def _object(value: object, key: str, allowed: Sequence[str]) -> dict[str, Any]:
    if type(value) is not dict:
        raise ProfileError(key, "must be an object")
    for field in value:
        if field not in allowed:
            raise ProfileError(f"{key}.{field}", f"is not a {key} key")
    return value


def _check_input(value: object, base: Path) -> dict[str, Any]:
    if type(value) is not dict:
        raise ProfileError("input", "must be an object")
    if "clip" in value:
        for field in value:
            if field not in _CLIP_KEYS:
                raise ProfileError(f"input.{field}", "is not allowed with input.clip")
        clip = Path(_text(value["clip"], "input.clip"))
        return {"clip": str(clip if clip.is_absolute() else base / clip)}
    for field in value:
        if field not in _DEVICE_KEYS:
            raise ProfileError(f"input.{field}", "is not an input key")
    for field in ("device", "host_api", "channel"):
        if field not in value:
            raise ProfileError(f"input.{field}", "is required")
    exclusive = value.get("exclusive", False)
    if type(exclusive) is not bool:
        raise ProfileError("input.exclusive", "must be true or false")
    rate = value.get("sample_rate")
    return {
        "device": _text(value["device"], "input.device"),
        "host_api": _text(value["host_api"], "input.host_api"),
        "channel": _whole(value["channel"], "input.channel", *CHANNEL_RANGE),
        "exclusive": exclusive,
        "sample_rate": None if rate is None else _whole(rate, "input.sample_rate", *SAMPLE_RATE_RANGE),
    }


def _check_label(value: object) -> str:
    if type(value) is not str or not value.strip() or len(value) > LABEL_MAX_CHARS:
        raise ProfileError("label", f"must be 1 to {LABEL_MAX_CHARS} characters of text")
    return value


def _check_pitch(value: object) -> dict[str, float]:
    pitch = _object(value, "pitch", _PITCH_KEYS)
    for field in _PITCH_KEYS:
        if field not in pitch:
            raise ProfileError(f"pitch.{field}", "is required")
    fmin = _real(pitch["fmin_hz"], "pitch.fmin_hz", *PITCH_FMIN_RANGE)
    fmax = _real(pitch["fmax_hz"], "pitch.fmax_hz", PITCH_FMIN_RANGE[0], PITCH_FMAX_MAX)
    if not fmin < fmax:
        raise ProfileError("pitch.fmin_hz", "must be below pitch.fmax_hz")
    return {"fmin_hz": fmin, "fmax_hz": fmax}


def _check_gate(value: object) -> dict[str, float]:
    gate = _object(value, "gate", _GATE_KEYS)
    return {
        "sound_dbfs": _real(gate.get("sound_dbfs", DEFAULT_SOUND_DBFS), "gate.sound_dbfs", *GATE_SOUND_DBFS_RANGE),
        "min_sound_s": _real(gate.get("min_sound_s", DEFAULT_MIN_SOUND_S), "gate.min_sound_s", *GATE_SECONDS_RANGE),
        "phrase_gap_s": _real(gate.get("phrase_gap_s", DEFAULT_PHRASE_GAP_S), "gate.phrase_gap_s", *GATE_SECONDS_RANGE),
    }


def _check_profile(raw: dict[str, Any], base: Path) -> dict[str, Any]:
    for key in raw:
        if key not in _PROFILE_KEYS:
            raise ProfileError(key, "is not a hearing.json v1 key")
    for key in ("v", "input", "label", "pitch"):
        if key not in raw:
            raise ProfileError(key, "is required")
    if type(raw["v"]) is not int or raw["v"] != PROTOCOL_VERSION:
        raise ProfileError("v", "must be 1")
    return {
        "v": PROTOCOL_VERSION,
        "input": _check_input(raw["input"], base),
        "label": _check_label(raw["label"]),
        "pitch": _check_pitch(raw["pitch"]),
        "gate": _check_gate(raw.get("gate", {})),
    }


def load_profile(path: str | Path) -> dict[str, Any]:
    """``hearing.json`` v1, validated, with the defaults filled in (``exclusive`` false, ``sample_rate`` None, the gate's
    -45 dBFS, 0.2 s and 1.5 s). ``input`` is the device form (``device``, ``host_api`` and ``channel`` required) or
    ``{"clip": path}``, a relative clip path being taken from the profile's own directory. ``v``, ``input``, ``label`` and
    ``pitch`` are required; a key the worker does not know is refused at every level, so a typo cannot fall back to a
    default. Raises ``ProfileError`` naming the first bad key."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except OSError as exc:
        raise ProfileError(None, f"cannot read {path}: {exc.strerror or type(exc).__name__}") from None
    except UnicodeDecodeError:
        raise ProfileError(None, f"{path} is not UTF-8 text") from None
    try:
        loaded = json.loads(text, object_pairs_hook=_profile_pairs, parse_constant=_profile_constant)
    except json.JSONDecodeError as exc:
        raise ProfileError(None, f"{path} is not valid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}") from None
    except RecursionError:
        raise ProfileError(None, f"{path} is nested too deeply") from None
    if type(loaded) is not dict:
        raise ProfileError(None, f"{path} must hold one JSON object")
    return _check_profile(loaded, Path(path).resolve().parent)


# ---- devices, channels, the gate, frames -----------------------------------------------------------------------


def find_input_device(devices: Sequence[Mapping[str, Any]], name: str, host_api: str) -> int:
    """The ``index`` of the one capture endpoint called ``name`` (exact) on ``host_api`` (case-insensitive, contained in
    the host API's name: ``wasapi`` matches ``Windows WASAPI``). Only devices with input channels are candidates: a
    WASAPI output endpoint has the same name as its input and must never match. No match, or more than one, is
    ``device_unavailable``: an endpoint the profile does not single out is never opened."""
    wanted = host_api.casefold()
    matches = [
        device
        for device in devices
        if device["max_input_channels"] > 0 and device["name"] == name and wanted in str(device["host_api"]).casefold()
    ]
    if not matches:
        raise WorkerError("device_unavailable", f"no input device named {name!r} on host API {host_api!r}")
    if len(matches) > 1:
        raise WorkerError("device_unavailable", f"{len(matches)} input devices are named {name!r} on host API {host_api!r}")
    return int(matches[0]["index"])


def channel_index(channel: int, n_channels: int) -> int:
    """The column of a block that holds ``channel`` (counted from 1) of an endpoint that opened ``n_channels``."""
    if type(channel) is not int or type(n_channels) is not int or not 1 <= channel <= n_channels:
        raise ValueError(f"channel {channel!r} is not one of the {n_channels!r} the endpoint opens")
    return channel - 1


class PhraseGate:
    """Decides, block by block, when sound has begun and, for ``until: "phrase_end"``, when the phrase has ended.

    A block's level is in dBFS and counts as sound at or above ``sound_dbfs``. Sound begins when the level has held for
    ``min_sound_s``; ``sound_started_s`` is where that run began. The phrase ends once the level has stayed below
    ``sound_dbfs`` for ``phrase_gap_s`` after sound began: silence before the first sound never ends it. With
    ``until: "window_end"`` the gate tracks the beginning but never ends the phrase."""

    def __init__(self, *, sound_dbfs: float, min_sound_s: float, phrase_gap_s: float, until: str) -> None:
        if until not in UNTIL_VALUES:
            raise ValueError(f"until must be one of {UNTIL_VALUES}, not {until!r}")
        self._sound_dbfs = sound_dbfs
        self._min_sound_s = min_sound_s
        self._phrase_gap_s = phrase_gap_s
        self._until = until
        self._elapsed_s = 0.0
        self._sound_run_s = 0.0
        self._sound_run_start_s = 0.0
        self._quiet_run_s = 0.0
        self.begun = False
        self.ended = False
        self.sound_started_s: float | None = None

    def feed(self, block_dbfs: float, block_s: float) -> None:
        """One block: its RMS level in dBFS and its length in seconds."""
        if not self.ended:
            loud = block_dbfs >= self._sound_dbfs
            if not self.begun:
                self._look_for_sound(loud, block_s)
            elif self._until == "phrase_end":
                self._look_for_the_gap(loud, block_s)
        self._elapsed_s += block_s

    def _look_for_sound(self, loud: bool, block_s: float) -> None:
        if not loud:
            self._sound_run_s = 0.0
            return
        if self._sound_run_s == 0.0:
            self._sound_run_start_s = self._elapsed_s
        self._sound_run_s += block_s
        if self._sound_run_s + _EPS >= self._min_sound_s:
            self.begun = True
            self.sound_started_s = self._sound_run_start_s

    def _look_for_the_gap(self, loud: bool, block_s: float) -> None:
        if loud:
            self._quiet_run_s = 0.0
            return
        self._quiet_run_s += block_s
        if self._quiet_run_s + _EPS >= self._phrase_gap_s:
            self.ended = True


def frame_params(sample_rate: float) -> tuple[int, int]:
    """``(frame_length, hop)`` for analysis at the capture rate, with no resampling: 4096 above 32 kHz, otherwise 2048,
    and ``hop = frame_length // 8`` (11.6 ms at 44.1 kHz)."""
    if _number(sample_rate) is None or sample_rate <= 0:
        raise ValueError(f"sample rate {sample_rate!r} is not a positive number")
    frame_length = 4096 if sample_rate > 32000 else 2048
    return frame_length, frame_length // 8


# ---- the request and the reply ---------------------------------------------------------------------------------


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    decoded = dict(pairs)
    if len(decoded) != len(pairs):
        raise ValueError("a request repeats a key")
    return decoded


def _refuse_constant(name: str) -> Any:
    raise ValueError(f"a request holds {name}, which is not JSON")


def _request_number(value: object, request_id: str, name: str) -> float:
    number = _number(value)
    if number is None:
        raise RequestError(request_id, f"{name} must be a finite number")
    return number


def check_record_to(value: object, request_id: str) -> str:
    """The ``record_to`` of a ``listen`` request (D6): an absolute path to a new ``.wav`` whose name is a recording id, in a directory that
    exists, with neither the file nor its ``.part`` already there. Raises ``RequestError`` (``bad_request``); nothing is created."""
    if type(value) is not str:
        raise RequestError(request_id, "record_to must be text: an absolute path")
    if not Path(value).is_absolute():
        raise RequestError(request_id, "record_to must be an absolute path")
    if not value.endswith(".wav"):
        raise RequestError(request_id, "record_to must end in .wav")
    if RECORDING_NAME.fullmatch(os.path.basename(value)) is None:
        raise RequestError(request_id, "record_to's file name must be rec-<YYYYMMDD>T<HHMMSS>Z-<8 hex digits>.wav")
    if not os.path.isdir(os.path.dirname(value)):
        raise RequestError(request_id, "record_to's directory does not exist")
    if os.path.lexists(value) or os.path.lexists(value + ".part"):
        raise RequestError(request_id, "record_to or its .part file already exists")
    return value


def parse_request(raw: bytes) -> dict[str, Any]:
    """One request line as ``{"id", "max_s", "until", "fmin_hz", "fmax_hz"}``, the numbers as floats (``fmin_hz`` and
    ``fmax_hz`` None when the request says ``null``: the profile's value), and ``"record_to"`` only when the request has it.

    Raises ``UnreadableLine`` for a line the worker cannot read (not ASCII, not one JSON object, no ``v``, no 32-hex
    ``id``, longer than ``MAX_LINE_BYTES``), ``WrongVersion`` for a ``v`` that is not the number 1, and ``RequestError``
    (``bad_request``, carrying the id) for a readable line that is not exactly a ``listen``: an unknown or missing field,
    a wrong type, ``max_s`` outside 1 to 60, an ``until`` that is not ``phrase_end`` or ``window_end``, a ``record_to``
    that ``check_record_to`` refuses."""
    if len(raw) > MAX_LINE_BYTES:
        raise UnreadableLine(f"a request line is longer than {MAX_LINE_BYTES} bytes")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise UnreadableLine("a request line is not ASCII") from None
    try:
        loaded = json.loads(text.rstrip("\r\n"), object_pairs_hook=_unique_pairs, parse_constant=_refuse_constant)
    except RecursionError:
        raise UnreadableLine("a request line is nested too deeply") from None
    except ValueError as exc:  # JSONDecodeError, or a repeated key or a constant the hooks refused
        raise UnreadableLine(f"a request line is not valid JSON: {exc}") from None
    if type(loaded) is not dict:
        raise UnreadableLine("a request line is not a JSON object")
    if "v" not in loaded:
        raise UnreadableLine("a request line has no v")
    if type(loaded["v"]) is not int or loaded["v"] != PROTOCOL_VERSION:
        raise WrongVersion(f"request version is not {PROTOCOL_VERSION}")
    request_id = loaded.get("id")
    if type(request_id) is not str or _ID.fullmatch(request_id) is None:
        raise UnreadableLine("a request line has no 32-hex id")
    for key in loaded:
        if key not in _REQUEST_KEYS and key not in _OPTIONAL_REQUEST_KEYS:
            raise RequestError(request_id, f"unknown request field {key!r}")
    for key in _REQUEST_KEYS:
        if key not in loaded:
            raise RequestError(request_id, f"a listen request needs {key}")
    if loaded["op"] != "listen":
        raise RequestError(request_id, f"unknown op {loaded['op']!r}")
    max_s = _request_number(loaded["max_s"], request_id, "max_s")
    if not MAX_S_RANGE[0] <= max_s <= MAX_S_RANGE[1]:
        raise RequestError(request_id, f"max_s must be a number from {MAX_S_RANGE[0]:g} to {MAX_S_RANGE[1]:g}")
    if type(loaded["until"]) is not str or loaded["until"] not in UNTIL_VALUES:
        raise RequestError(request_id, f"until must be one of {', '.join(UNTIL_VALUES)}")
    parsed = {
        "id": request_id,
        "max_s": max_s,
        "until": loaded["until"],
        "fmin_hz": None if loaded["fmin_hz"] is None else _request_number(loaded["fmin_hz"], request_id, "fmin_hz"),
        "fmax_hz": None if loaded["fmax_hz"] is None else _request_number(loaded["fmax_hz"], request_id, "fmax_hz"),
    }
    if "record_to" in loaded:
        parsed["record_to"] = check_record_to(loaded["record_to"], request_id)
    return parsed


def resolve_pitch(request: Mapping[str, Any], profile: Mapping[str, Any]) -> tuple[float, float]:
    """The pitch range of this listen: the request's value where it gave one, else the profile's. A given value must lie
    inside the profile's range, and ``fmin_hz`` must be below ``fmax_hz``; a breach is ``bad_request``."""
    low, high = profile["pitch"]["fmin_hz"], profile["pitch"]["fmax_hz"]
    fmin = low if request["fmin_hz"] is None else request["fmin_hz"]
    fmax = high if request["fmax_hz"] is None else request["fmax_hz"]
    for name, value in (("fmin_hz", fmin), ("fmax_hz", fmax)):
        if not low <= value <= high:
            raise RequestError(request["id"], f"{name} {value:g} lies outside the profile's range {low:g} to {high:g}")
    if not fmin < fmax:
        raise RequestError(request["id"], f"fmin_hz {fmin:g} must be below fmax_hz {fmax:g}")
    return fmin, fmax


def to_dbfs(level: float) -> float:
    """A linear level (full scale 1.0) in dBFS, floored at -200. A level that is not a finite positive number (digital
    silence, NaN) is the floor, so that no infinity goes on the wire."""
    if not math.isfinite(level) or level <= 0.0:
        return RMS_FLOOR_DBFS
    return max(20.0 * math.log10(level), RMS_FLOOR_DBFS)


def _clean(value: float) -> float:
    return value + 0.0  # a rounded -0.0 is 0.0


def _time(value: Any) -> float:
    return _clean(round(float(value), TIME_DIGITS))


def _db(value: Any) -> float:
    level = float(value)
    return RMS_FLOOR_DBFS if not math.isfinite(level) else _clean(round(max(level, RMS_FLOOR_DBFS), DB_DIGITS))


def _pitch(value: Any) -> float | None:
    if value is None:
        return None
    hertz = float(value)
    return _clean(round(hertz, F0_DIGITS)) if math.isfinite(hertz) else None


def _probability(value: Any) -> float:
    probability = float(value)
    return _clean(round(probability, VOICED_DIGITS)) if math.isfinite(probability) else 0.0


def build_reply(
    request_id: str,
    *,
    engine_version: str,
    analysis: Mapping[str, Any],
    window: Mapping[str, Any],
    f0_hz: Sequence[Any],
    voiced_p: Sequence[Any],
    rms_dbfs: Sequence[Any],
    onsets_s: Sequence[Any],
) -> dict[str, Any]:
    """The success reply, in the wire's field set and rounding: ``f0_hz`` 0.01 Hz (NaN and None are ``null``),
    ``voiced_p`` 0.001, ``rms_dbfs`` 0.1 dB floored at -200, times 0.0001 s. ``analysis`` holds ``frame_length``,
    ``hop_length``, ``sample_rate``, ``fmin_hz``, ``fmax_hz`` and ``refined_fraction``; ``window`` holds ``captured_s``,
    ``ended_by``, ``waited_s``, ``noise_floor_dbfs``, ``peak_dbfs``, ``clipped``, ``overflows`` and ``gate_dbfs`` (the
    ``gate.sound_dbfs`` the capture was gated with, 0.1 dB; the faculty segments with it). ``frames.hop_s`` is
    ``hop_length / sample_rate``. Every number is a finite plain number. The arrays must be equal in length: a mismatch is
    ``analysis_failed``, a ``sample_rate`` outside ``SAMPLE_RATE_RANGE`` is ``unsupported`` (a clip carries its own rate,
    and below 4267 Hz the hop passes ``MIN_NOTE_S``), and more than ``MAX_FRAMES`` frames is ``unsupported`` (a reply
    never carries what the decoder would refuse, and never silently drops the end of a phrase)."""
    low, high = SAMPLE_RATE_RANGE
    if not low <= analysis["sample_rate"] <= high:
        raise WorkerError(
            "unsupported",
            f"a {analysis['sample_rate']} Hz input is outside the {low} to {high} Hz range the hearing worker analyses",
        )
    count = len(f0_hz)
    if len(voiced_p) != count or len(rms_dbfs) != count:
        raise WorkerError("analysis_failed", f"the frame arrays differ in length: {count}, {len(voiced_p)}, {len(rms_dbfs)}")
    if count > MAX_FRAMES:
        raise WorkerError(
            "unsupported",
            f"{count} frames at {analysis['sample_rate']} Hz exceed the {MAX_FRAMES} a reply carries; "
            "listen for less time or name a lower sample_rate",
        )
    if window["ended_by"] not in ENDED_BY:
        raise ValueError(f"ended_by must be one of {ENDED_BY}, not {window['ended_by']!r}")
    return {
        "v": PROTOCOL_VERSION,
        "id": request_id,
        "ok": True,
        "engine": "librosa",
        "engine_version": str(engine_version),
        "analysis": {
            "method": "pyin+yin",
            "frame_length": int(analysis["frame_length"]),
            "hop_length": int(analysis["hop_length"]),
            "sample_rate": int(analysis["sample_rate"]),
            "fmin_hz": float(analysis["fmin_hz"]),
            "fmax_hz": float(analysis["fmax_hz"]),
            "refined_fraction": _clean(round(float(analysis["refined_fraction"]), FRACTION_DIGITS)),
        },
        "window": {
            "captured_s": _time(window["captured_s"]),
            "ended_by": window["ended_by"],
            "waited_s": _time(window["waited_s"]),
            "noise_floor_dbfs": _db(window["noise_floor_dbfs"]),
            "peak_dbfs": _db(window["peak_dbfs"]),
            "clipped": bool(window["clipped"]),
            "overflows": int(window["overflows"]),
            "gate_dbfs": _db(window["gate_dbfs"]),
        },
        "frames": {
            "hop_s": _time(int(analysis["hop_length"]) / int(analysis["sample_rate"])),
            "f0_hz": [_pitch(value) for value in f0_hz],
            "voiced_p": [_probability(value) for value in voiced_p],
            "rms_dbfs": [_db(value) for value in rms_dbfs],
        },
        "onsets_s": [_time(value) for value in onsets_s],
    }


def build_refusal(request_id: str, code: str, detail: str) -> dict[str, Any]:
    """The failure reply: ``{"v", "id", "ok": false, "error", "detail"}`` with the detail cut to 300 characters. A code
    that is not one of ``ERROR_CODES`` is ``analysis_failed`` with the code in front of the detail."""
    if code not in ERROR_CODES:
        code, detail = "analysis_failed", f"{code}: {detail}"
    return {"v": PROTOCOL_VERSION, "id": request_id, "ok": False, "error": code, "detail": detail[:DETAIL_MAX_CHARS]}


def encode_line(body: Mapping[str, Any]) -> bytes:
    """One ASCII JSON line with no spaces. A NaN or an infinity is refused (``ValueError``), and so is a line longer than
    ``MAX_LINE_BYTES`` (``WorkerError`` ``unsupported``)."""
    line = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"
    if len(line) > MAX_LINE_BYTES:
        raise WorkerError("unsupported", f"a reply line would be {len(line)} bytes; the cap is {MAX_LINE_BYTES}")
    return line


# ---- numpy helpers (numpy is a ProbOS dependency; it is imported inside each body, never at module level) -------


def refine_pitch(f0_pyin: Any, voiced: Any, f0_yin: Any, max_cents: float = YIN_MAX_CENTS) -> tuple[Any, float]:
    """D2: where pYIN says voiced and YIN's estimate lies within ``max_cents`` of pYIN's, the frame's pitch is YIN's;
    otherwise it is pYIN's value (NaN where unvoiced). Returns the pitch array and the refined fraction, the share of the
    voiced frames that took YIN's value (0.0 when none is voiced). The three arrays must be equal in length."""
    import numpy as np

    pyin = np.asarray(f0_pyin, dtype=np.float64)
    yin = np.asarray(f0_yin, dtype=np.float64)
    flags = np.asarray(voiced, dtype=bool)
    if pyin.ndim != 1 or pyin.shape != yin.shape or pyin.shape != flags.shape:
        raise ValueError(f"pitch arrays differ in shape: {pyin.shape}, {flags.shape}, {yin.shape}")
    with np.errstate(all="ignore"):
        cents = 1200.0 * np.abs(np.log2(yin / pyin))
        accepted = flags & np.isfinite(pyin) & np.isfinite(yin) & (pyin > 0) & (yin > 0) & (cents <= max_cents)
    refined = np.where(accepted, yin, pyin)
    voiced_count = int(flags.sum())
    return refined, (float(accepted.sum()) / voiced_count if voiced_count else 0.0)


def rms_dbfs(rms: Any) -> Any:
    """Linear RMS values (full scale 1.0) as a dBFS array, floored at -200 (zero, NaN and infinity are the floor)."""
    import numpy as np

    levels = np.asarray(rms, dtype=np.float64)
    with np.errstate(all="ignore"):
        decibels = 20.0 * np.log10(levels)
    return np.where(np.isfinite(decibels), np.maximum(decibels, RMS_FLOOR_DBFS), RMS_FLOOR_DBFS)


def block_dbfs(block: Any) -> float:
    """The RMS level of a block of samples in dBFS, floored at -200 (an empty block is the floor)."""
    import numpy as np

    samples = np.asarray(block, dtype=np.float64)
    if samples.size == 0:
        return RMS_FLOOR_DBFS
    return to_dbfs(float(np.sqrt(np.mean(samples * samples))))


def measure_window(samples: Any, frame_dbfs: Any) -> dict[str, Any]:
    """``peak_dbfs`` (the loudest sample), ``noise_floor_dbfs`` (the 10th percentile of the frames' levels: the quiet
    part of the window) and ``clipped`` (a sample within 0.1 % of full scale)."""
    import numpy as np

    y = np.asarray(samples, dtype=np.float64)
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    levels = np.asarray(frame_dbfs, dtype=np.float64)
    floor = float(np.percentile(levels, NOISE_FLOOR_PERCENTILE)) if levels.size else RMS_FLOOR_DBFS
    return {"peak_dbfs": to_dbfs(peak), "noise_floor_dbfs": floor, "clipped": peak >= CLIP_LEVEL}


# ---- the self-test's cases (numpy, imported inside each body) ----------------------------------------------------


class SelftestCase(NamedTuple):
    """One synthetic input and what it is. ``truth`` is plain JSON: ``kind`` (tone, sequence or silence), ``notes`` (each
    ``midi``, ``cents``, ``hz``, ``start_s`` and ``dur_s``), ``tone_dbfs`` (the tone's RMS at its loudest), ``tone_min_dbfs``
    (at its quietest while a note sounds) and ``noise_dbfs`` (the RMS of the noise under it)."""

    name: str
    samples: Any
    truth: dict[str, Any]


def midi_hz(midi: int, cents: float = 0.0) -> float:
    """The frequency of a MIDI number plus ``cents``: equal temperament, A4 = 440 Hz."""
    return 440.0 * 2.0 ** ((midi - 69) / 12.0 + cents / 1200.0)


def _harmonics(np: Any, hz: float, count: int) -> Any:
    """``count`` samples of the fundamental plus ``SELFTEST_HARMONICS`` harmonics at 1/k, at ``SELFTEST_TONE_DBFS`` RMS."""
    orders = np.arange(1, SELFTEST_HARMONICS + 2)
    phase = 2.0 * math.pi * hz * np.arange(count)[:, None] * orders[None, :] / SELFTEST_RATE
    wave = (np.sin(phase) / orders).sum(axis=1)
    return wave * (10.0 ** (SELFTEST_TONE_DBFS / 20.0) / math.sqrt(float((1.0 / orders**2).sum()) / 2.0))


def _noise(np: Any, rng: Any, count: int, below_db: float = SELFTEST_NOISE_BELOW_DB) -> Any:
    """White noise of exactly ``below_db`` below ``SELFTEST_TONE_DBFS``, in RMS."""
    noise = rng.standard_normal(count)
    return noise * (10.0 ** ((SELFTEST_TONE_DBFS - below_db) / 20.0) / math.sqrt(float(np.mean(noise * noise))))


def _truth_note(midi: int, cents: float, start_s: float, dur_s: float) -> dict[str, Any]:
    return {"midi": midi, "cents": cents, "hz": round(midi_hz(midi, cents), 4), "start_s": start_s, "dur_s": dur_s}


def _tone_case(
    np: Any, name: str, midi: int, cents: float, seed: int, noise_below_db: float = SELFTEST_NOISE_BELOW_DB,
) -> SelftestCase:
    count = int(round(SELFTEST_TONE_S * SELFTEST_RATE))
    attack = np.minimum(np.arange(count) / (SELFTEST_ATTACK_S * SELFTEST_RATE), 1.0)
    noise = _noise(np, np.random.default_rng(seed), count, noise_below_db)
    truth = {
        "kind": "tone",
        "notes": [_truth_note(midi, cents, 0.0, SELFTEST_TONE_S)],
        "tone_dbfs": SELFTEST_TONE_DBFS,
        "tone_min_dbfs": SELFTEST_TONE_DBFS,
        "noise_dbfs": _db(block_dbfs(noise)),
    }
    return SelftestCase(name, (_harmonics(np, midi_hz(midi, cents), count) * attack + noise).astype(np.float32), truth)


def _sequence_case(
    np: Any, seed: int, name: str = "reattack-four-notes", noise_below_db: float = SELFTEST_NOISE_BELOW_DB,
) -> SelftestCase:
    rate = SELFTEST_RATE
    per_note = int(round(SELFTEST_NOTE_S * rate))
    lead = int(round(SELFTEST_LEAD_S * rate))
    signal = np.zeros(2 * lead + len(SELFTEST_SEQUENCE) * per_note)
    seconds = np.arange(per_note) / rate
    fade = 10.0 ** (-SELFTEST_NOTE_DECAY_DB * seconds / SELFTEST_NOTE_S / 20.0)
    envelope = np.minimum(seconds / SELFTEST_NOTE_ATTACK_S, 1.0) * fade
    notes = []
    for index, midi in enumerate(SELFTEST_SEQUENCE):
        first = lead + index * per_note
        signal[first:first + per_note] = _harmonics(np, midi_hz(midi), per_note) * envelope
        notes.append(_truth_note(midi, 0.0, _time(first / rate), SELFTEST_NOTE_S))
    noise = _noise(np, np.random.default_rng(seed), len(signal), noise_below_db)
    truth = {
        "kind": "sequence",
        "notes": notes,
        "tone_dbfs": SELFTEST_TONE_DBFS,
        "tone_min_dbfs": SELFTEST_TONE_DBFS - SELFTEST_NOTE_DECAY_DB,
        "noise_dbfs": _db(block_dbfs(noise)),
    }
    return SelftestCase(name, (signal + noise).astype(np.float32), truth)


def _silence_case(np: Any) -> SelftestCase:
    truth = {"kind": "silence", "notes": [], "tone_dbfs": None, "tone_min_dbfs": None, "noise_dbfs": RMS_FLOOR_DBFS}
    return SelftestCase("silence", np.zeros(int(round(SELFTEST_SILENCE_S * SELFTEST_RATE)), dtype=np.float32), truth)


def selftest_cases() -> list[SelftestCase]:
    """The self-test's ten cases, in memory and deterministic: harmonic tones at MIDI 55, 62, 69 and 76 and A4 detuned by
    +7 and -13 cents (3 s each, 50 ms attack), a four-note re-attacked sequence with known onsets, and 2 s of silence. The
    tones and the sequence carry white noise 30 dB below the tone (-55 dBFS); the silence is digital zeros. Then, appended
    after those eight, the A4 tone and the sequence again with the noise 45 dB below the tone (-70 dBFS):
    ``tone-a4-noise70`` and ``reattack-four-notes-noise70`` (G-H2 holds at both noise levels)."""
    import numpy as np

    cases = [
        _tone_case(np, name, midi, cents, SELFTEST_SEED + index) for index, (name, midi, cents) in enumerate(SELFTEST_TONES)
    ]
    cases.append(_sequence_case(np, SELFTEST_SEED + len(SELFTEST_TONES)))
    cases.append(_silence_case(np))
    quiet_seed = SELFTEST_SEED + len(SELFTEST_TONES) + 1
    cases.append(_tone_case(np, "tone-a4-noise70", 69, 0.0, quiet_seed, SELFTEST_QUIET_NOISE_BELOW_DB))
    cases.append(_sequence_case(np, quiet_seed + 1, "reattack-four-notes-noise70", SELFTEST_QUIET_NOISE_BELOW_DB))
    return cases


# ---- capture, analysis and their loaders -----------------------------------------------------------------------


def _one_line(value: object) -> str:
    return " ".join(str(value).split())


def list_devices(sd: Any) -> list[dict[str, Any]]:
    """Every endpoint PortAudio reports, as plain dicts in index order: ``index``, ``name``, ``host_api`` (its name),
    ``max_input_channels`` and ``default_samplerate``."""
    devices: list[dict[str, Any]] = []
    for index, device in enumerate(sd.query_devices()):
        devices.append({
            "index": index,
            "name": str(device["name"]),
            "host_api": str(sd.query_hostapis(device["hostapi"])["name"]),
            "max_input_channels": int(device["max_input_channels"]),
            "default_samplerate": float(device["default_samplerate"]),
        })
    return devices


def load_devices(*, sounddevice: Any = None) -> list[dict[str, Any]]:
    """The endpoints, from sounddevice (imported here unless a module is passed in). Opens nothing."""
    if sounddevice is None:
        import sounddevice
    return list_devices(sounddevice)


def _open_failure(exc: Exception, rate: int) -> WorkerError:
    """An input that would not open. PortAudio's invalid sample rate or unsupported sample format (the error code is
    ``args[1]`` of sounddevice's ``PortAudioError``, read here without importing it) is ``unsupported``: a shared-mode
    WASAPI input runs only at the mix rate, and "busy" would be false. Every other failure is ``device_busy``."""
    code = exc.args[1] if len(exc.args) > 1 else None
    if type(code) is int and code in PORTAUDIO_UNSUPPORTED_CODES:
        return WorkerError(
            "unsupported",
            f"the input cannot be opened at {rate} Hz (PortAudio code {code}); a shared-mode input runs only at its "
            "mix rate, so leave sample_rate out of hearing.json or set it to that rate",
        )
    return WorkerError("device_busy", f"the input could not be opened: {type(exc).__name__}: {_one_line(exc)}")


class OpenedEndpoint(NamedTuple):
    stream: Any
    sink: Any
    channels: int
    rate: int


def open_endpoint(sd: Any, spec: Mapping[str, Any], make_sink: Callable[[int, int, int], Any]) -> OpenedEndpoint:
    """The one path that opens the profile's endpoint: every input channel it has, the profile's channel as ``column``,
    shared mode unless ``exclusive`` (and exclusive needs WASAPI), the profile's rate or the endpoint's own. ``make_sink``
    is called with ``(channels, column, rate)`` and returns the object whose ``on_block`` is the stream's callback. A
    stream that fails to start is closed and reported by ``_open_failure``."""
    devices = list_devices(sd)
    index = find_input_device(devices, spec["device"], spec["host_api"])
    endpoint = next(device for device in devices if device["index"] == index)
    channels = endpoint["max_input_channels"]
    try:
        column = channel_index(spec["channel"], channels)
    except ValueError:
        raise WorkerError(
            "device_unavailable",
            f"{spec['device']!r} has {channels} input channels; the profile asks for channel {spec['channel']}",
        ) from None
    wasapi = "wasapi" in endpoint["host_api"].casefold()
    if spec["exclusive"] and not wasapi:
        raise WorkerError("unsupported", f"exclusive mode needs the WASAPI host API, not {endpoint['host_api']!r}")
    rate = spec["sample_rate"] or int(round(endpoint["default_samplerate"]))
    settings = sd.WasapiSettings(exclusive=spec["exclusive"]) if wasapi else None
    sink = make_sink(channels, column, rate)
    stream = None
    try:
        stream = sd.InputStream(
            device=index,
            channels=channels,
            samplerate=rate,
            dtype="float32",
            blocksize=CAPTURE_BLOCKSIZE,
            extra_settings=settings,
            callback=sink.on_block,
        )
        stream.start()
    except Exception as exc:  # PortAudio or the host API refusing the endpoint, the rate or the mode
        if stream is not None:
            try:
                stream.close()
            except Exception:  # the open already failed; its own report stands
                pass
        raise _open_failure(exc, rate) from None
    return OpenedEndpoint(stream, sink, channels, rate)


class _Recorder:
    """What the stream's callback fills: one channel of float32 samples, bounded at ``capacity``, and the gate's view."""

    def __init__(self, numpy: Any, column: int, capacity: int, rate: int, gate: PhraseGate) -> None:
        self.buffer = numpy.zeros(capacity, dtype=numpy.float32)
        self.filled = 0
        self.overflows = 0
        self.ended_by: str | None = None
        self.done = threading.Event()
        self.gate = gate
        self._column = column
        self._capacity = capacity
        self._rate = rate

    def on_block(self, indata: Any, frames: int, time_info: Any, status: Any) -> None:
        """The PortAudio callback: keeps column ``channel - 1`` only, feeds the gate and ends the capture when the buffer
        is full or the gate ends the phrase."""
        if self.done.is_set():
            return
        if status.input_overflow:
            self.overflows += 1
        take = min(frames, self._capacity - self.filled)
        block = indata[:take, self._column]
        self.buffer[self.filled:self.filled + take] = block
        self.filled += take
        self.gate.feed(block_dbfs(block), take / self._rate)
        if self.filled >= self._capacity:
            self.ended_by = "max_seconds"
            self.done.set()
        elif self.gate.ended:
            self.ended_by = "phrase_end"
            self.done.set()


class DeviceCapture:
    """The profile's endpoint as one PortAudio input stream. It opens every input channel the endpoint has, never fewer
    (shared-mode WASAPI may downmix), and the callback keeps column ``channel - 1``: one channel, never a mix. Shared mode
    unless the profile says ``exclusive``, and exclusive never falls back."""

    def __init__(self, numpy: Any, sounddevice: Any, spec: Mapping[str, Any]) -> None:
        self._np = numpy
        self._sd = sounddevice
        self._spec = spec
        self._stream: Any = None
        self._recorder: _Recorder | None = None
        self._rate = 0
        self._max_s = 0.0
        self._closed = False
        self._problem: str | None = None

    def start(self, max_s: float, gate: PhraseGate) -> dict[str, Any]:
        spec = self._spec
        stream, recorder, channels, rate = open_endpoint(
            self._sd, spec, lambda channels, column, rate: _Recorder(self._np, column, int(max_s * rate), rate, gate),
        )
        self._stream, self._recorder, self._rate, self._max_s = stream, recorder, rate, max_s
        return {
            "channel": spec["channel"],
            "channels_open": channels,
            "sample_rate": rate,
            "exclusive": spec["exclusive"],
            "source": "device",
            "started_ns": time.time_ns(),
        }

    def finish(self, stop: threading.Event) -> Recording:
        recorder, stream = self._recorder, self._stream
        if recorder is None or stream is None:
            raise WorkerError("device_lost", "the capture was never started")
        reason = ""
        lost = False
        deadline = time.monotonic() + self._max_s
        try:
            while not recorder.done.wait(POLL_S):
                if stop.is_set():
                    reason = "stop"
                    break
                if time.monotonic() >= deadline:
                    reason = "max_seconds"
                    break
                if not stream.active:
                    lost = True
                    break
        finally:
            self.close()
        if lost:
            raise WorkerError("device_lost", "the input stopped delivering audio; the partial capture was discarded")
        captured_s = recorder.filled / self._rate
        started = recorder.gate.sound_started_s
        return Recording(
            samples=recorder.buffer[:recorder.filled],
            sample_rate=self._rate,
            captured_s=captured_s,
            ended_by=recorder.ended_by or reason,
            waited_s=captured_s if started is None else started,
            overflows=recorder.overflows,
        )

    def close(self) -> str | None:
        if not self._closed:
            self._closed = True
            stream, self._stream = self._stream, None
            problems: list[str] = []
            for step in (stream.stop, stream.close) if stream is not None else ():
                try:
                    step()
                except Exception as exc:  # the device may be gone; the capture's own outcome stands
                    problems.append(f"{type(exc).__name__}: {_one_line(exc)}")
            if problems:
                self._problem = "the input did not close cleanly: " + "; ".join(problems)
        return self._problem


class _Levels:
    """What the level stream's callback fills: for every half second the loudest block level of each channel, and every
    block level of the profile's channel (for the noise floor). It never keeps a sample."""

    def __init__(self, channels: int, column: int, capacity: int, rate: int) -> None:
        self.rows: queue.SimpleQueue[dict[str, Any]] = queue.SimpleQueue()
        self.blocks: list[float] = []
        self.samples = 0
        self.overflows = 0
        self.done = threading.Event()
        self._channels = channels
        self._column = column
        self._capacity = capacity
        self._rate = rate
        self._interval = max(1, int(LEVEL_INTERVAL_S * rate))
        self._loudest = [RMS_FLOOR_DBFS] * channels
        self._rows = 0

    def on_block(self, indata: Any, frames: int, time_info: Any, status: Any) -> None:
        """The PortAudio callback: the level of this block in every channel, and a row when a half second is complete or
        the requested length is reached."""
        if self.done.is_set():
            return
        if status.input_overflow:
            self.overflows += 1
        take = min(frames, self._capacity - self.samples)
        block = indata[:take]
        for channel in range(self._channels):
            level = block_dbfs(block[:, channel])
            self._loudest[channel] = max(self._loudest[channel], level)
            if channel == self._column:
                self.blocks.append(level)
        self.samples += take
        finished = self.samples >= self._capacity
        complete = self.samples >= (self._rows + 1) * self._interval
        if complete or finished:
            t_s = (self._rows + 1) * LEVEL_INTERVAL_S if complete else round(self.samples / self._rate, 2)
            self.rows.put({"t_s": t_s, "block_rms_dbfs": [_db(level) for level in self._loudest]})
            self._loudest = [RMS_FLOOR_DBFS] * self._channels
            self._rows += 1
        if finished:
            self.done.set()


class LevelMeter:
    """``--level``: the profile's endpoint opened as ``DeviceCapture`` opens it (every input channel it has, shared mode
    unless the profile says ``exclusive``, no fallback), read for ``seconds`` and measured, never recorded: each channel's
    loudest block (1024 samples) twice a second, then the profile channel's noise floor (the 10th percentile of its block
    levels, as ``measure_window`` defines it) and a suggested ``gate.sound_dbfs`` of that floor plus ``GATE_MARGIN_DB``."""

    def __init__(self, sounddevice: Any, spec: Mapping[str, Any]) -> None:
        self._sd = sounddevice
        self._spec = spec
        self._stream: Any = None
        self._levels: _Levels | None = None
        self._facts: dict[str, Any] = {}
        self._rate = 0
        self._seconds = 0.0
        self._closed = False
        self._problem: str | None = None

    def start(self, seconds: float) -> dict[str, Any]:
        spec = self._spec
        stream, levels, channels, rate = open_endpoint(
            self._sd, spec, lambda channels, column, rate: _Levels(channels, column, int(seconds * rate), rate),
        )
        self._stream, self._levels, self._rate, self._seconds = stream, levels, rate, seconds
        self._facts = {"channel": spec["channel"], "channels_open": channels, "sample_rate": rate, "exclusive": spec["exclusive"]}
        return dict(self._facts)

    def finish(
        self, emit: Callable[[dict[str, Any]], None], *, clock: Callable[[], float] = time.monotonic,
    ) -> dict[str, Any]:
        """Passes each half-second row to ``emit`` as it arrives, until ``seconds`` of audio have been read or the wall
        clock has passed them by ``LEVEL_GRACE_S``; closes the stream; returns the summary. A stream that stops delivering
        is ``device_lost``."""
        levels, stream = self._levels, self._stream
        if levels is None or stream is None:
            raise WorkerError("device_lost", "the level read was never started")
        lost = False
        deadline = clock() + self._seconds + LEVEL_GRACE_S
        try:
            while True:
                try:
                    row = levels.rows.get(timeout=POLL_S)
                except queue.Empty:
                    row = None
                if row is not None:
                    emit(row)
                    continue
                if levels.done.is_set() or clock() >= deadline:
                    break
                if not stream.active:
                    lost = True
                    break
        finally:
            self.close()
        while not levels.rows.empty():  # a row queued after the last wait, before the stream stopped
            emit(levels.rows.get_nowait())
        if lost:
            raise WorkerError("device_lost", "the input stopped delivering audio during the level read")
        if not levels.blocks:
            raise WorkerError("device_lost", "the input delivered no audio during the level read")
        return self._summary(levels)

    def _summary(self, levels: _Levels) -> dict[str, Any]:
        import numpy as np

        floor = _db(float(np.percentile(levels.blocks, NOISE_FLOOR_PERCENTILE)))
        low, high = GATE_SOUND_DBFS_RANGE
        return {
            **self._facts,
            "seconds": _time(levels.samples / self._rate),
            "noise_floor_dbfs": floor,
            "loudest_dbfs": _db(max(levels.blocks)),
            "suggested_gate_dbfs": _db(min(max(floor + GATE_MARGIN_DB, low), high)),
            "overflows": levels.overflows,
        }

    def close(self) -> str | None:
        if not self._closed:
            self._closed = True
            stream, self._stream = self._stream, None
            problems: list[str] = []
            for step in (stream.stop, stream.close) if stream is not None else ():
                try:
                    step()
                except Exception as exc:  # the device may be gone; the measurement's own outcome stands
                    problems.append(f"{type(exc).__name__}: {_one_line(exc)}")
            if problems:
                self._problem = "the input did not close cleanly: " + "; ".join(problems)
        return self._problem


class ClipCapture:
    """A WAV file as the input: read once, then played through the gate block by block as a stream would be, with no
    waiting and no resampling. The file's first channel is the input and its own rate is the analysis rate."""

    def __init__(self, numpy: Any, soundfile: Any, path: str) -> None:
        self._np = numpy
        self._sf = soundfile
        self._path = Path(path)
        self._samples: Any = None
        self._rate = 0
        self._gate: PhraseGate | None = None

    def start(self, max_s: float, gate: PhraseGate) -> dict[str, Any]:
        if not self._path.is_file():
            raise WorkerError("device_unavailable", f"the clip {self._path.name!r} was not found")
        try:
            with self._sf.SoundFile(str(self._path)) as handle:
                rate = int(handle.samplerate)
                channels = int(handle.channels)
                data = handle.read(frames=int(max_s * rate), dtype="float32", always_2d=True)
        except Exception as exc:  # not a WAV, a format libsndfile cannot decode, a read error
            raise WorkerError(
                "unsupported", f"the clip {self._path.name!r} cannot be read as audio: {type(exc).__name__}: {_one_line(exc)}",
            ) from None
        self._samples = self._np.ascontiguousarray(data[:, 0], dtype=self._np.float32)
        self._rate, self._gate = rate, gate
        return {
            "channel": 1,
            "channels_open": channels,
            "sample_rate": rate,
            "exclusive": False,
            "source": "clip",
            "started_ns": time.time_ns(),
        }

    def finish(self, stop: threading.Event) -> Recording:
        samples, rate, gate = self._samples, self._rate, self._gate
        if gate is None:
            raise WorkerError("device_lost", "the capture was never started")
        position, ended_by = 0, "max_seconds"
        while position < len(samples):
            if stop.is_set():  # end of stdin: keep what was consumed, as the device capture keeps what it recorded
                ended_by = "stop"
                break
            block = samples[position:position + CAPTURE_BLOCKSIZE]
            position += len(block)
            gate.feed(block_dbfs(block), len(block) / rate)
            if gate.ended:
                ended_by = "phrase_end"
                break
        captured_s = position / rate
        started = gate.sound_started_s
        return Recording(samples[:position], rate, captured_s, ended_by, captured_s if started is None else started, 0)

    def close(self) -> str | None:
        return None


class LibrosaAnalysis:
    """Pitch, level and onsets by librosa, per the wire's analysis paragraph: a thin translation. Every frame array is at
    ``k * hop / sr`` (``center=True``); fewer samples than one frame give empty arrays."""

    def __init__(self, librosa: Any, numpy: Any) -> None:
        self._librosa = librosa
        self._np = numpy

    def analyse(self, samples: Any, sample_rate: int, fmin_hz: float, fmax_hz: float) -> dict[str, Any]:
        frame_length, hop = frame_params(sample_rate)
        details = {
            "frame_length": frame_length,
            "hop_length": hop,
            "sample_rate": sample_rate,
            "fmin_hz": fmin_hz,
            "fmax_hz": fmax_hz,
        }
        version = str(getattr(self._librosa, "__version__", "unknown"))
        if len(samples) < frame_length:
            return {
                "engine_version": version,
                "analysis": {**details, "refined_fraction": 0.0},
                "levels": measure_window(samples, []),
                "f0_hz": [],
                "voiced_p": [],
                "rms_dbfs": [],
                "onsets_s": [],
            }
        lib, np = self._librosa, self._np
        f0, voiced, probabilities = lib.pyin(
            samples, fmin=fmin_hz, fmax=fmax_hz, sr=sample_rate, frame_length=frame_length, hop_length=hop,
            center=True, fill_na=np.nan,
        )
        f0_yin = lib.yin(
            samples, fmin=fmin_hz, fmax=fmax_hz, sr=sample_rate, frame_length=frame_length, hop_length=hop, center=True,
        )
        refined, fraction = refine_pitch(f0, voiced, f0_yin)
        levels = rms_dbfs(lib.feature.rms(y=samples, frame_length=frame_length, hop_length=hop, center=True)[0])
        onsets = lib.onset.onset_detect(y=samples, sr=sample_rate, hop_length=hop, backtrack=True, units="time")
        return {
            "engine_version": version,
            "analysis": {**details, "refined_fraction": fraction},
            "levels": measure_window(samples, levels),
            "f0_hz": refined.tolist(),
            "voiced_p": np.asarray(probabilities).tolist(),
            "rms_dbfs": levels.tolist(),
            "onsets_s": np.asarray(onsets).tolist(),
        }


def load_capture(profile: Mapping[str, Any], *, sounddevice: Any = None, soundfile: Any = None) -> Capture:
    """The profile's input as a capture: a PortAudio stream, or a clip file. numpy and the audio package are imported here,
    so that a missing package fails before any audio is touched. A module may be passed in place of each import."""
    import numpy as np

    spec = profile["input"]
    if "clip" in spec:
        if soundfile is None:
            import soundfile
        return ClipCapture(np, soundfile, spec["clip"])
    if sounddevice is None:
        import sounddevice
    return DeviceCapture(np, sounddevice, spec)


def load_meter(profile: Mapping[str, Any], *, sounddevice: Any = None) -> LevelMeter:
    """The profile's device as a level meter. numpy and sounddevice are imported here, before any audio is touched: the
    stream's callback must never pay for the first import. A module may be passed in place of sounddevice."""
    import numpy  # noqa: F401

    if sounddevice is None:
        import sounddevice
    return LevelMeter(sounddevice, profile["input"])


def load_analysis(*, librosa: Any = None) -> Analysis:
    """The librosa analysis. librosa (and numba behind it) is slow to import, so this runs after the device is closed,
    never before the stream opens. A module may be passed in place of the import."""
    if librosa is None:
        import librosa
    import numpy as np

    return LibrosaAnalysis(librosa, np)


def write_clip(path: Path, samples: Any, sample_rate: int, *, soundfile: Any = None) -> None:
    """``samples`` (one channel, float32) as a 24-bit WAV at ``path``."""
    if soundfile is None:
        import soundfile
    soundfile.write(str(path), samples, sample_rate, subtype="PCM_24", format="WAV")


def _pcm24_bytes(np: Any, samples: Any) -> bytes:
    """``samples`` as 24-bit little-endian PCM: each value is clipped to +-1.0 (a NaN is silence), scaled by 8,388,607 and truncated toward zero.
    The array is read in C order. ``np`` is the caller's numpy: this file imports none at module level. The music host's worker holds a copy of
    this helper, because ``-I`` keeps a worker from importing a sibling file, and a test feeds both the same array."""
    values = np.clip(np.nan_to_num(np.asarray(samples, dtype=np.float64).reshape(-1), nan=0.0), -1.0, 1.0)
    return (values * PCM24_FULL_SCALE).astype("<i4").view(np.uint8).reshape(-1, 4)[:, :PCM24_BYTES].tobytes()


def write_recording(path: str, samples: Any, sample_rate: int) -> dict[str, Any]:
    """D6: ``samples`` (the captured channel) as a mono 24-bit WAV at ``path``, so the file named is whole or absent: written to
    ``<path>.part``, synced, then renamed. Returns the reply's ``recording`` object, or ``{"error": "write_failed", ...}``. Never raises: a
    failed write is reported and the ``.part`` it made is removed. It does not use ``write_clip``: it writes with the standard library's
    ``wave`` and ``_pcm24_bytes``, so that both workers write the same bytes."""
    part = path + ".part"
    created = False
    try:
        import numpy as np

        pcm = _pcm24_bytes(np, samples)
        with open(part, "xb") as handle:  # "x": a .part that exists is never overwritten
            created = True
            with wave.open(handle, "wb") as writer:
                writer.setnchannels(RECORDING_CHANNELS)
                writer.setsampwidth(PCM24_BYTES)
                writer.setframerate(sample_rate)
                writer.writeframes(pcm)
            handle.flush()
            os.fsync(handle.fileno())
            size = os.fstat(handle.fileno()).st_size
        os.replace(part, path)
    except Exception as exc:
        if created:
            try:
                os.remove(part)
            except OSError:
                pass
        return {"error": "write_failed", "detail": f"{type(exc).__name__}: {_one_line(exc)}"[:DETAIL_MAX_CHARS]}
    return {
        "path": path,
        "frames": len(pcm) // (RECORDING_CHANNELS * PCM24_BYTES),
        "sample_rate": sample_rate,
        "channels": RECORDING_CHANNELS,
        "bytes": size,
    }


def _discard_recording(path: str | None, log: IO[str]) -> None:
    """Removes the recording this listen wrote when its reply cannot be sent (``path`` None: none was written). Never raises."""
    if path is None:
        return
    try:
        os.remove(path)
    except OSError as exc:
        _log(log, f"AD-1378: could not remove the recording {path}: {type(exc).__name__}: {_one_line(exc)}")


# ---- the protocol loop and the command line --------------------------------------------------------------------


def _log(log: IO[str], message: str) -> None:
    print(message, file=log, flush=True)


class _Writer:
    """Protocol lines to the pipe, one flushed write each. A closed pipe is ``_ClientGone``, not a crash."""

    def __init__(self, stream: IO[bytes]) -> None:
        self._stream = stream

    def send(self, body: Mapping[str, Any]) -> None:
        self.send_line(encode_line(body))

    def send_line(self, line: bytes) -> None:
        try:
            self._stream.write(line)
            self._stream.flush()
        except (OSError, ValueError) as exc:  # the listener has gone, or killed this process's other end
            raise _ClientGone() from exc


def _pipe_poll(fd: int) -> Callable[[], int] | None:
    """A function that counts the bytes waiting in the Windows pipe behind ``fd``, or None when ``fd`` is not one (a
    file, the console, any other platform). ``ctypes`` and ``msvcrt`` are standard library, imported here and not at
    module level; ``GetFileType`` is called here, once. The caller runs after the request line is read and before the
    watcher starts, when no read is pending on the handle."""
    if sys.platform != "win32":
        return None
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetFileType.argtypes = [wintypes.HANDLE]
    kernel32.GetFileType.restype = wintypes.DWORD
    kernel32.PeekNamedPipe.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD, wintypes.LPDWORD, wintypes.LPDWORD, wintypes.LPDWORD,
    ]
    kernel32.PeekNamedPipe.restype = wintypes.BOOL
    handle = msvcrt.get_osfhandle(fd)
    if kernel32.GetFileType(handle) != FILE_TYPE_PIPE:
        return None

    def waiting() -> int:
        available = wintypes.DWORD()
        if not kernel32.PeekNamedPipe(handle, None, 0, None, ctypes.byref(available), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return available.value

    return waiting


def stdin_reader(
    fd: int,
    *,
    peek: Callable[[], int] | None = None,
    read: Callable[[int, int], bytes] = os.read,
    sleep: Callable[[float], None] = time.sleep,
) -> Callable[[], bytes]:
    """The stdin watcher's read: what the listener sent next, or ``b""`` at the end of its pipe.

    On Windows no thread may block in a read of an inherited pipe while anything else in the process can run: a thread
    blocked in ``os.read`` stalls the next native import (numpy, librosa) for good. So on a Windows pipe each call
    looks first: ``peek()`` is the number of bytes waiting; none, and it sleeps ``STDIN_POLL_S`` and looks again; some,
    and it returns ``read(fd, min(waiting, STDIN_CHUNK_BYTES))``, which cannot block. A closed pipe
    (``ERROR_BROKEN_PIPE``) is the end of input; any other error is logged once and also ends the input, so the
    capture ends early. Anything else (a file, the console, POSIX) takes the blocking raw ``os.read``, unchanged (the
    raw descriptor: no buffered-reader lock is held at interpreter exit).

    ``peek`` None looks at ``fd``: it is the pipe's ``PeekNamedPipe`` on a Windows pipe, and otherwise the reader
    blocks. A ``peek`` given always takes the pipe path, and raises ``OSError`` (``winerror`` the Win32 code) when it
    cannot tell. The decision is made here, when called: call it after the request line is read and before the
    watcher starts."""
    poll = _pipe_poll(fd) if peek is None else peek
    if poll is None:
        return lambda: read(fd, STDIN_CHUNK_BYTES)

    def read_chunk() -> bytes:
        while True:
            try:
                waiting = poll()
            except OSError as exc:
                code = getattr(exc, "winerror", None)
                if code != ERROR_BROKEN_PIPE:
                    _logger.warning(
                        "AD-1378: looking at stdin failed with Windows error %s; taking it as the end of input, so "
                        "the capture ends now", code,
                    )
                return b""
            if waiting > 0:
                return read(fd, min(waiting, STDIN_CHUNK_BYTES))
            sleep(STDIN_POLL_S)

    return read_chunk


def watch_stdin(read_chunk: Callable[[], bytes], stop: threading.Event) -> threading.Thread:
    """Sets ``stop`` when the pipe from the listener ends: closing it is how a capture is stopped early. Anything else
    arriving on it is read and dropped (a listen is exactly one request). ``read_chunk`` is ``stdin_reader``'s: on a
    Windows pipe it never blocks in a read."""

    def watch() -> None:
        try:
            while read_chunk():
                pass
        except (OSError, ValueError):
            pass
        stop.set()

    thread = threading.Thread(target=watch, name="hearing-stdin", daemon=True)
    thread.start()
    return thread


def check_analysis_installed(find_spec: Callable[[str], Any] = importlib.util.find_spec) -> str | None:
    """The first of ``ANALYSIS_PACKAGES`` that is not installed, or None. Finds the package without importing it (the
    import is slow and happens after the capture); a package that is present but broken still fails there."""
    for name in ANALYSIS_PACKAGES:
        if find_spec(name) is None:
            return name
    return None


def listen(
    request: Mapping[str, Any],
    profile: Mapping[str, Any],
    *,
    stop: threading.Event,
    writer: _Writer,
    log: IO[str],
    capture_loader: Callable[[Mapping[str, Any]], Capture],
    analysis_loader: Callable[[], Analysis],
    analysis_check: Callable[[], str | None],
    announce: bool,
) -> int:
    """One listen: capture, then analysis, then the reply; returns the exit code. ``announce`` false (``--clip``) prints
    the reply alone, with no events. ``analysis_check`` names the first missing analysis package, if any; it runs
    before the input is opened, so a missing package never costs a phrase. A request's ``record_to`` is written once the
    analysis has succeeded and before the reply is sent: a refusal, a reply that cannot be sent or a failure keeps no file."""
    request_id = request["id"]
    try:
        fmin_hz, fmax_hz = resolve_pitch(request, profile)
    except WorkerError as exc:
        writer.send(build_refusal(request_id, exc.code, exc.detail))
        return 0
    missing = analysis_check()
    if missing:
        _log(log, f"AD-1378: cannot start; {missing} is not installed")
        return EXIT_CANNOT_START
    gate = PhraseGate(until=request["until"], **profile["gate"])
    try:
        capture = capture_loader(profile)
    except Exception as exc:  # numpy, sounddevice or soundfile would not import
        _log(log, f"AD-1378: cannot start; the capture packages did not load: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    failure: WorkerError | None = None
    try:
        fields = capture.start(request["max_s"], gate)
        if announce:
            head = {"v": PROTOCOL_VERSION, "id": request_id, "event": "listening", "input_label": profile["label"]}
            writer.send({**head, **fields})
        recording = capture.finish(stop)
    except WorkerError as exc:  # the capture is discarded with the device
        failure = exc
    finally:
        problem = capture.close()
        if problem:
            _log(log, f"AD-1378: {problem}")
    if failure is not None:
        writer.send(build_refusal(request_id, failure.code, failure.detail))
        return 0
    if announce:
        writer.send({
            "v": PROTOCOL_VERSION,
            "id": request_id,
            "event": "captured",
            "captured_s": _time(recording.captured_s),
            "ended_by": recording.ended_by,
        })
    try:
        analysis = analysis_loader()
    except Exception as exc:  # librosa would not import
        _log(log, f"AD-1378: cannot start; librosa did not load: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    written: str | None = None  # the recording this listen made, until its reply has been sent
    try:
        result = analysis.analyse(recording.samples, recording.sample_rate, fmin_hz, fmax_hz)
        window = {
            "captured_s": recording.captured_s,
            "ended_by": recording.ended_by,
            "waited_s": recording.waited_s,
            "overflows": recording.overflows,
            "gate_dbfs": profile["gate"]["sound_dbfs"],
            **result["levels"],
        }
        body = build_reply(
            request_id,
            engine_version=result["engine_version"],
            analysis=result["analysis"],
            window=window,
            f0_hz=result["f0_hz"],
            voiced_p=result["voiced_p"],
            rms_dbfs=result["rms_dbfs"],
            onsets_s=result["onsets_s"],
        )
        line = encode_line(body)  # a reply the wire cannot carry is refused before any file is written
        if "record_to" in request:  # D6: the device is closed, the analysis has succeeded, and the reply is not yet sent
            body["recording"] = write_recording(request["record_to"], recording.samples, recording.sample_rate)
            written = body["recording"].get("path")
            line = encode_line(body)
    except WorkerError as exc:
        failure = (exc.code, exc.detail)
    except Exception as exc:  # a librosa error, or a number the wire cannot carry: the agent is told, the vessel runs on
        traceback.print_exc(file=log)
        failure = ("analysis_failed", f"{type(exc).__name__}: {_one_line(exc)}")
    else:
        try:
            writer.send_line(line)
        except _ClientGone:  # nobody is left to be told of the file
            _discard_recording(written, log)
            raise
        return 0
    _discard_recording(written, log)
    writer.send(build_refusal(request_id, *failure))
    return 0


def serve(
    profile: Mapping[str, Any],
    stdin: IO[bytes] | None,
    writer: _Writer,
    log: IO[str],
    *,
    capture_loader: Callable[[Mapping[str, Any]], Capture],
    analysis_loader: Callable[[], Analysis],
    analysis_check: Callable[[], str | None],
) -> int:
    """Reads the one request line (``stdin`` None is the process's own), answers it, returns the exit code: 0 after a
    reply or at end of input before a request, 3 for a line it cannot read, 4 for a ``v`` that is not 1. The request
    line is the only blocking read: once it is read, the process's own stdin is watched through ``stdin_reader``."""
    descriptor: int | None = None
    if stdin is None:
        reader: IO[bytes] = sys.stdin.buffer
        descriptor = sys.stdin.fileno()
    else:
        reader = stdin

    raw = reader.readline(MAX_LINE_BYTES + 1)
    if not raw:
        return 0
    try:
        request = parse_request(raw)
    except WrongVersion as exc:
        _log(log, f"AD-1378: {exc}; exiting")
        return EXIT_BAD_VERSION
    except UnreadableLine as exc:
        _log(log, f"AD-1378: unreadable request line; exiting: {exc}")
        return EXIT_UNREADABLE_LINE
    except RequestError as exc:
        writer.send(build_refusal(exc.request_id, exc.code, exc.detail))
        return 0
    stop = threading.Event()
    read_chunk = stdin_reader(descriptor) if descriptor is not None else functools.partial(reader.read, STDIN_CHUNK_BYTES)
    watch_stdin(read_chunk, stop)
    return listen(
        request, profile, stop=stop, writer=writer, log=log,
        capture_loader=capture_loader, analysis_loader=analysis_loader, analysis_check=analysis_check, announce=True,
    )


def check_clip_destination(path: str | Path, clips_dir: Path) -> Path:
    """``path`` resolved (``..`` and links followed), if it lies under ``clips_dir`` and its directory exists. The only
    audio file the operator's ``--capture-clip`` can write is under ``tools/hearing/clips/``. Raises ``ValueError`` otherwise."""
    destination = Path(path).resolve()
    root = Path(clips_dir).resolve()
    if destination == root or not destination.is_relative_to(root):
        raise ValueError(f"{path} is not a file under {root}")
    if not destination.parent.is_dir():
        raise ValueError(f"the directory {destination.parent} does not exist")
    return destination


def device_report(devices: Sequence[Mapping[str, Any]], profile: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """One entry per capture endpoint: ``index``, ``host_api``, ``name``, ``input_channels``, ``default_rate`` and
    ``selected``, true for the endpoint the profile resolves to."""
    selected = None
    if profile is not None and "device" in profile["input"]:
        try:
            selected = find_input_device(devices, profile["input"]["device"], profile["input"]["host_api"])
        except WorkerError:
            pass
    return [
        {
            "index": device["index"],
            "host_api": device["host_api"],
            "name": device["name"],
            "input_channels": device["max_input_channels"],
            "default_rate": device["default_samplerate"],
            "selected": device["index"] == selected,
        }
        for device in devices
        if device["max_input_channels"] > 0
    ]


def _record_clip(
    profile: Mapping[str, Any],
    seconds: float,
    destination: Path,
    capture_loader: Callable[[Mapping[str, Any]], Capture],
    clip_writer: Callable[[Path, Any, int], None],
    log: IO[str],
) -> int:
    if "clip" in profile["input"]:
        _log(log, "AD-1378: --capture-clip records a device, and hearing.json has input.clip")
        return EXIT_CANNOT_START
    gate = PhraseGate(until="window_end", **profile["gate"])
    try:
        capture = capture_loader(profile)
    except Exception as exc:
        _log(log, f"AD-1378: cannot start; the capture packages did not load: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    try:
        capture.start(seconds, gate)
        recording = capture.finish(threading.Event())
    except WorkerError as exc:
        _log(log, f"AD-1378: --capture-clip failed: {exc}")
        return EXIT_CANNOT_START
    finally:
        problem = capture.close()
        if problem:
            _log(log, f"AD-1378: {problem}")
    try:
        clip_writer(destination, recording.samples, recording.sample_rate)
    except Exception as exc:
        _log(log, f"AD-1378: --capture-clip could not write the file: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    return 0


def _first_sound_s(samples: Any, rate: int, gate_values: Mapping[str, float]) -> float:
    """Where the first sound run the gate accepts begins: the capture's ``waited_s``. The whole length when none does."""
    gate = PhraseGate(until="window_end", **gate_values)
    for position in range(0, len(samples), CAPTURE_BLOCKSIZE):
        block = samples[position:position + CAPTURE_BLOCKSIZE]
        gate.feed(block_dbfs(block), len(block) / rate)
    return len(samples) / rate if gate.sound_started_s is None else gate.sound_started_s


def run_selftest(
    profile: Mapping[str, Any] | None,
    writer: _Writer,
    log: IO[str],
    analysis_loader: Callable[[], Analysis],
) -> int:
    """``--selftest``: the synthetic cases analysed as a clip would be, one ``{"case", "truth", "reply"}`` line each. The
    reply is built by ``build_reply`` as a listen's is, so it carries ``window.gate_dbfs``: the profile's
    ``gate.sound_dbfs``, or ``DEFAULT_SOUND_DBFS`` when no profile is given. The pitch range is ``SELFTEST_PITCH_HZ``
    whatever the profile says. A case the analysis cannot do is a refusal in its ``reply``, and the rest still print.
    Verdicts are the caller's: ``scripts/hearing_smoke.py`` reads them with the faculty's own ``segment``. Opens no
    device and writes no file; returns 0, or 2 when the analysis packages will not load."""
    gate = dict(profile["gate"]) if profile is not None else {
        "sound_dbfs": DEFAULT_SOUND_DBFS, "min_sound_s": DEFAULT_MIN_SOUND_S, "phrase_gap_s": DEFAULT_PHRASE_GAP_S,
    }
    try:
        cases = selftest_cases()
        analysis = analysis_loader()
    except Exception as exc:  # numpy or librosa would not import
        _log(log, f"AD-1378: cannot start; the self-test packages did not load: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    for number, case in enumerate(cases, start=1):
        request_id = f"{number:032x}"
        try:
            result = analysis.analyse(case.samples, SELFTEST_RATE, *SELFTEST_PITCH_HZ)
            window = {
                "captured_s": len(case.samples) / SELFTEST_RATE,
                "ended_by": "max_seconds",
                "waited_s": _first_sound_s(case.samples, SELFTEST_RATE, gate),
                "overflows": 0,
                "gate_dbfs": gate["sound_dbfs"],
                **result["levels"],
            }
            reply = build_reply(
                request_id,
                engine_version=result["engine_version"],
                analysis=result["analysis"],
                window=window,
                f0_hz=result["f0_hz"],
                voiced_p=result["voiced_p"],
                rms_dbfs=result["rms_dbfs"],
                onsets_s=result["onsets_s"],
            )
        except WorkerError as exc:
            reply = build_refusal(request_id, exc.code, exc.detail)
        except Exception as exc:  # a librosa error: this case fails, the others still run
            traceback.print_exc(file=log)
            reply = build_refusal(request_id, "analysis_failed", f"{type(exc).__name__}: {_one_line(exc)}")
        writer.send({"case": case.name, "truth": case.truth, "reply": reply})
    return 0


def _run_level(
    profile: Mapping[str, Any],
    seconds: float,
    meter_loader: Callable[[Mapping[str, Any]], LevelMeter],
    writer: _Writer,
    log: IO[str],
) -> int:
    """``--level``: ``{"line": "level", "t_s", "block_rms_dbfs": [one per channel]}`` twice a second, then one
    ``{"line": "summary", ...}`` with the profile channel's noise floor and the suggested gate. Nothing but numbers is
    printed, no audio is kept, and any failure is one stderr line and exit 2, as ``--capture-clip``'s."""
    if "clip" in profile["input"]:
        _log(log, "AD-1378: --level reads a device, and hearing.json has input.clip")
        return EXIT_CANNOT_START
    try:
        meter = meter_loader(profile)
    except Exception as exc:
        _log(log, f"AD-1378: cannot start; the capture packages did not load: {type(exc).__name__}: {_one_line(exc)}")
        return EXIT_CANNOT_START
    try:
        meter.start(seconds)
        summary = meter.finish(lambda row: writer.send({"line": "level", **row}))
    except WorkerError as exc:
        _log(log, f"AD-1378: --level failed: {exc}")
        return EXIT_CANNOT_START
    finally:
        problem = meter.close()
        if problem:
            _log(log, f"AD-1378: {problem}")
    writer.send({"line": "summary", **summary})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hearing_worker.py", description="The AD-1378 hearing worker: one listen per process.", allow_abbrev=False,
    )
    parser.add_argument("--profile", help="the operator's hearing.json (v1); required except with --devices and --selftest")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--clip", metavar="WAV", help="analyse a WAV file and print the reply, with no events")
    modes.add_argument(
        "--capture-clip", metavar="OUT", help="record the profile's channel to a 24-bit WAV under tools/hearing/clips/",
    )
    modes.add_argument("--devices", action="store_true", help="list the capture endpoints; opens nothing")
    modes.add_argument(
        "--selftest",
        action="store_true",
        help="analyse synthetic cases and print each one's frames and ground truth; opens no device, writes no file "
        "(--profile only for its gate)",
    )
    modes.add_argument(
        "--level",
        action="store_true",
        help="read the profile's input for --seconds and print each channel's level, the noise floor and a suggested "
        "gate; keeps no audio",
    )
    parser.add_argument("--seconds", type=float, help="the length of a --capture-clip recording or a --level read, 1 to 60")
    return parser


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """The command line; a usage error is exit 2, argparse's own."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.profile is None and not (args.devices or args.selftest):
        parser.error("--profile is required")
    if args.capture_clip is not None or args.level:
        low, high = MAX_S_RANGE
        flag = "--level" if args.level else "--capture-clip"
        if args.seconds is None or not low <= args.seconds <= high:
            parser.error(f"{flag} needs --seconds from {low:g} to {high:g}")
    elif args.seconds is not None:
        parser.error("--seconds goes with --capture-clip or --level")
    return args


def main(
    argv: list[str] | None = None,
    *,
    stdin: IO[bytes] | None = None,
    stdout: IO[bytes] | None = None,
    log: IO[str] | None = None,
    capture_loader: Callable[[Mapping[str, Any]], Capture] = load_capture,
    analysis_loader: Callable[[], Analysis] = load_analysis,
    find_spec: Callable[[str], Any] = importlib.util.find_spec,
    devices_loader: Callable[[], list[dict[str, Any]]] = load_devices,
    meter_loader: Callable[[Mapping[str, Any]], LevelMeter] = load_meter,
    clip_writer: Callable[[Path, Any, int], None] = write_clip,
    clips_dir: Path = CLIPS_DIR,
) -> int:
    """The worker. The streams and loaders are the process's own and the real libraries unless a test passes others."""
    args = parse_args(argv)
    analysis_check = functools.partial(check_analysis_installed, find_spec)
    if stdout is None:
        protocol: IO[bytes] = sys.stdout.buffer
        sys.stdout = sys.stderr  # a library print can never reach the protocol pipe
    else:
        protocol = stdout
    log = sys.stderr if log is None else log
    writer = _Writer(protocol)
    destination = None
    if args.capture_clip is not None:
        try:
            destination = check_clip_destination(args.capture_clip, clips_dir)
        except ValueError as exc:
            _log(log, f"AD-1378: --capture-clip refused: {exc}")
            return EXIT_CANNOT_START
    profile = None
    if args.profile is not None:
        try:
            profile = load_profile(args.profile)
        except ProfileError as exc:
            _log(log, f"hearing.json: {exc}")
            return EXIT_CANNOT_START
    try:
        if args.devices:
            try:
                devices = devices_loader()
            except Exception as exc:
                _log(log, f"AD-1378: cannot start; sounddevice did not load: {type(exc).__name__}: {_one_line(exc)}")
                return EXIT_CANNOT_START
            for entry in device_report(devices, profile):
                writer.send(entry)
            return 0
        if args.selftest:
            return run_selftest(profile, writer, log, analysis_loader)
        operating = cast(dict[str, Any], profile)
        if args.level:
            return _run_level(operating, args.seconds, meter_loader, writer, log)
        if destination is not None:
            return _record_clip(operating, args.seconds, destination, capture_loader, clip_writer, log)
        if args.clip is not None:
            request = {"id": uuid.uuid4().hex, "max_s": MAX_S_RANGE[1], "until": "window_end", "fmin_hz": None, "fmax_hz": None}
            clip_profile = {**operating, "input": {"clip": str(Path(args.clip).resolve())}}
            return listen(
                request, clip_profile, stop=threading.Event(), writer=writer, log=log,
                capture_loader=capture_loader, analysis_loader=analysis_loader, analysis_check=analysis_check,
                announce=False,
            )
        return serve(
            operating, stdin, writer, log,
            capture_loader=capture_loader, analysis_loader=analysis_loader, analysis_check=analysis_check,
        )
    except _ClientGone:
        _log(log, "AD-1378: the listener closed the pipe; exiting")
        return 0


if __name__ == "__main__":
    sys.exit(main())
