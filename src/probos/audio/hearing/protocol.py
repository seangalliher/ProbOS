"""AD-1378 S1 — the hearing wire (v1): the one request the vessel writes and the lines the worker answers with.

Pure and standard library only. A line is one ASCII JSON object of at most ``MAX_LINE_BYTES``. ``decode_line`` is a
hostile-wire boundary: it checks the exact type of every field it knows, keeps only those fields (the reply carries
analysis frames and onsets, never samples), and refuses anything else that breaks the wire contract with a
``ValueError`` of one plain sentence. A well-formed refusal from the worker is returned, not raised.
"""

from __future__ import annotations

import json
import math
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from probos.audio.hearing.features import FrameTrack

PROTOCOL_VERSION = 1
ERROR_CODES = (
    "bad_request",
    "device_unavailable",
    "device_busy",
    "device_lost",
    "analysis_failed",
    "unsupported",
)
UNTIL_CHOICES = ("phrase_end", "window_end")
LISTEN_MIN_S = 1.0
LISTEN_MAX_S = 60.0
MAX_LINE_BYTES = 1 << 20
MAX_FRAMES = 8000
GATE_DBFS_RANGE = (-90.0, -10.0)  # the profile's gate.sound_dbfs, which the worker echoes in window.gate_dbfs

_SOURCES = ("device", "clip")
_DETAIL_MAX_CHARS = 300
_TEXT_MAX_CHARS = 60
_MAX_WHOLE = (1 << 63) - 1
_TIME_ROUNDING_S = 0.0001  # the worker rounds every time it sends to this


@dataclass(frozen=True)
class ListeningEvent:
    """The stream is open (for a clip, the file is read)."""

    input_label: str
    channel: int
    channels_open: int
    sample_rate: int
    exclusive: bool
    source: str
    started_ns: int


@dataclass(frozen=True)
class CapturedEvent:
    """The device is closed; analysis follows."""

    captured_s: float
    ended_by: str


@dataclass(frozen=True)
class ReplyAnalysis:
    method: str
    frame_length: int
    hop_length: int
    sample_rate: int
    fmin_hz: float
    fmax_hz: float
    refined_fraction: float


@dataclass(frozen=True)
class ReplyWindow:
    captured_s: float
    ended_by: str
    waited_s: float
    noise_floor_dbfs: float
    peak_dbfs: float
    clipped: bool
    overflows: int
    gate_dbfs: float


@dataclass(frozen=True)
class ListenReply:
    """A successful listen: the measurements, never the audio.

    ``frames.hop_s`` is ``analysis.hop_length / analysis.sample_rate`` (frame ``k`` is at ``k * hop_length / sample_rate``,
    exactly), not the wire's rounded ``hop_s``, which would drift by up to 0.19 s over a 60 s capture.
    """

    engine: str
    engine_version: str
    analysis: ReplyAnalysis
    window: ReplyWindow
    frames: FrameTrack
    onsets_s: tuple[float, ...]


@dataclass(frozen=True)
class ListenRefusal:
    """The worker answered ``ok: false`` with a known error code and a short detail."""

    error: str
    detail: str


def _as_finite(value: object) -> float | None:
    if type(value) is not int and type(value) is not float:
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def encode_listen(
    *, max_s: float, until: str, fmin_hz: float | None = None, fmax_hz: float | None = None
) -> tuple[str, bytes]:
    """The listen request: its fresh 32-hex id, and the ASCII JSON line with its newline.

    ``None`` for ``fmin_hz`` or ``fmax_hz`` means the profile's value, and is sent as ``null``. Raises ``ValueError``
    for a ``max_s`` outside ``LISTEN_MIN_S`` to ``LISTEN_MAX_S``, an ``until`` outside ``UNTIL_CHOICES``, or a
    frequency that is not a positive finite number (a bool is not a number).
    """
    seconds = _as_finite(max_s)
    if seconds is None or not LISTEN_MIN_S <= seconds <= LISTEN_MAX_S:
        raise ValueError(f"max_s must be a number from {LISTEN_MIN_S:g} to {LISTEN_MAX_S:g}")
    if type(until) is not str or until not in UNTIL_CHOICES:
        raise ValueError(f"until must be one of {', '.join(UNTIL_CHOICES)}")
    limits: dict[str, float | None] = {}
    for name, value in (("fmin_hz", fmin_hz), ("fmax_hz", fmax_hz)):
        number = None if value is None else _as_finite(value)
        if value is not None and (number is None or number <= 0):
            raise ValueError(f"{name} must be a positive number or None")
        limits[name] = number
    request_id = uuid.uuid4().hex
    body = {"v": PROTOCOL_VERSION, "id": request_id, "op": "listen", "max_s": seconds, "until": until, **limits}
    line = json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    return request_id, line.encode("ascii") + b"\n"


class _Refused(ValueError):
    """A breach of the wire already worded as one plain sentence."""


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    decoded = dict(pairs)
    if len(decoded) != len(pairs):
        raise _Refused("line repeats a field")
    return decoded


def _refuse_constant(name: str) -> Any:
    raise _Refused(f"line holds {name}, which is not JSON")


def _load_object(raw: object) -> dict[str, Any]:
    if type(raw) is bytes:
        terminator = 2 if raw.endswith(b"\r\n") else 1 if raw.endswith(b"\n") else 0
    elif type(raw) is str:
        terminator = 2 if raw.endswith("\r\n") else 1 if raw.endswith("\n") else 0
    else:
        raise ValueError("line must be bytes or text")
    if len(raw) - terminator > MAX_LINE_BYTES:
        raise ValueError("line is longer than 1 MiB")
    try:
        text = raw.decode("ascii") if type(raw) is bytes else raw
    except UnicodeDecodeError:
        raise ValueError("line is not ASCII") from None
    if not text.isascii():
        raise ValueError("line is not ASCII")
    body = text[: len(text) - terminator]
    if "\n" in body or "\r" in body:
        raise ValueError("line is more than one line")
    try:
        loaded = json.loads(body, object_pairs_hook=_unique_pairs, parse_constant=_refuse_constant)
    except _Refused:
        raise
    except RecursionError:
        raise ValueError("line is nested too deeply") from None
    except ValueError:
        raise ValueError("line is not valid JSON") from None
    if type(loaded) is not dict:
        raise ValueError("line is not a JSON object")
    return loaded


def _text(name: str, value: object, limit: int = _TEXT_MAX_CHARS) -> str:
    if type(value) is not str or len(value) > limit:
        raise ValueError(f"{name} must be text of at most {limit} characters")
    return value


def _whole(name: str, value: object, low: int = 0) -> int:
    if type(value) is not int or not low <= value <= _MAX_WHOLE:
        raise ValueError(f"{name} must be a whole number of at least {low}")
    return value


def _real(name: str, value: object, low: float | None = None, high: float | None = None) -> float:
    number = _as_finite(value)
    if number is None:
        raise ValueError(f"{name} must be a finite number")
    if (low is not None and number < low) or (high is not None and number > high):
        raise ValueError(f"{name} is outside its range")
    return number


def _positive(name: str, value: object) -> float:
    number = _real(name, value)
    if number <= 0:
        raise ValueError(f"{name} must be more than zero")
    return number


def _hz_or_none(name: str, value: object) -> float | None:
    return None if value is None else _positive(name, value)


def _flag(name: str, value: object) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{name} must be true or false")
    return value


def _choice(name: str, value: object, choices: tuple[str, ...]) -> str:
    if type(value) is not str or value not in choices:
        raise ValueError(f"{name} must be one of {', '.join(choices)}")
    return value


def _object(name: str, value: object) -> dict[str, Any]:
    if type(value) is not dict:
        raise ValueError(f"{name} must be an object")
    return value


def _array(name: str, value: object, item: Callable[[str, object], Any]) -> tuple[Any, ...]:
    if type(value) is not list:
        raise ValueError(f"{name} must be a list")
    if len(value) > MAX_FRAMES:
        raise ValueError(f"{name} holds more than {MAX_FRAMES} entries")
    return tuple(item(name, entry) for entry in value)


def _pick(obj: dict[str, Any], where: str, key: str, check: Callable[..., Any], **limits: Any) -> Any:
    name = f"{where}.{key}" if where else key
    if key not in obj:
        raise ValueError(f"{name} is missing")
    return check(name, obj[key], **limits)


def _listening(line: dict[str, Any]) -> ListeningEvent:
    return ListeningEvent(
        input_label=_pick(line, "", "input_label", _text),
        channel=_pick(line, "", "channel", _whole, low=1),
        channels_open=_pick(line, "", "channels_open", _whole, low=1),
        sample_rate=_pick(line, "", "sample_rate", _whole, low=1),
        exclusive=_pick(line, "", "exclusive", _flag),
        source=_pick(line, "", "source", _choice, choices=_SOURCES),
        started_ns=_pick(line, "", "started_ns", _whole),
    )


def _captured(line: dict[str, Any]) -> CapturedEvent:
    return CapturedEvent(
        captured_s=_pick(line, "", "captured_s", _real, low=0.0),
        ended_by=_pick(line, "", "ended_by", _text),
    )


def _analysis(obj: dict[str, Any]) -> ReplyAnalysis:
    return ReplyAnalysis(
        method=_pick(obj, "analysis", "method", _text),
        frame_length=_pick(obj, "analysis", "frame_length", _whole, low=1),
        hop_length=_pick(obj, "analysis", "hop_length", _whole, low=1),
        sample_rate=_pick(obj, "analysis", "sample_rate", _whole, low=1),
        fmin_hz=_pick(obj, "analysis", "fmin_hz", _positive),
        fmax_hz=_pick(obj, "analysis", "fmax_hz", _positive),
        refined_fraction=_pick(obj, "analysis", "refined_fraction", _real, low=0.0, high=1.0),
    )


def _window(obj: dict[str, Any]) -> ReplyWindow:
    return ReplyWindow(
        captured_s=_pick(obj, "window", "captured_s", _real, low=0.0),
        ended_by=_pick(obj, "window", "ended_by", _text),
        waited_s=_pick(obj, "window", "waited_s", _real, low=0.0),
        noise_floor_dbfs=_pick(obj, "window", "noise_floor_dbfs", _real),
        peak_dbfs=_pick(obj, "window", "peak_dbfs", _real),
        clipped=_pick(obj, "window", "clipped", _flag),
        overflows=_pick(obj, "window", "overflows", _whole),
        gate_dbfs=_pick(obj, "window", "gate_dbfs", _real, low=GATE_DBFS_RANGE[0], high=GATE_DBFS_RANGE[1]),
    )


def _frames(obj: dict[str, Any], analysis: ReplyAnalysis) -> FrameTrack:
    wire_hop = _pick(obj, "frames", "hop_s", _positive)
    hop = analysis.hop_length / analysis.sample_rate
    if abs(wire_hop - hop) > _TIME_ROUNDING_S / 2 + 1e-9:
        raise ValueError("frames.hop_s does not match analysis.hop_length over analysis.sample_rate")
    f0_hz = _pick(obj, "frames", "f0_hz", _array, item=_hz_or_none)
    voiced_p = _pick(obj, "frames", "voiced_p", _array, item=_real)
    rms_dbfs = _pick(obj, "frames", "rms_dbfs", _array, item=_real)
    if not len(f0_hz) == len(voiced_p) == len(rms_dbfs):
        raise ValueError("the frame arrays must have the same length")
    return FrameTrack(hop_s=hop, f0_hz=f0_hz, voiced_p=voiced_p, rms_dbfs=rms_dbfs)


def _reply(line: dict[str, Any]) -> ListenReply:
    analysis = _analysis(_pick(line, "", "analysis", _object))
    window = _window(_pick(line, "", "window", _object))
    frames = _frames(_pick(line, "", "frames", _object), analysis)
    onsets = _pick(line, "", "onsets_s", _array, item=_real)
    earlier = 0.0
    for onset in onsets:
        if not earlier <= onset <= window.captured_s:
            raise ValueError("onsets_s must be sorted and inside the window")
        earlier = onset
    return ListenReply(
        engine=_pick(line, "", "engine", _text),
        engine_version=_pick(line, "", "engine_version", _text),
        analysis=analysis,
        window=window,
        frames=frames,
        onsets_s=onsets,
    )


def _answer(line: dict[str, Any]) -> ListenReply | ListenRefusal:
    ok = line["ok"]
    if type(ok) is not bool:
        raise ValueError("line ok must be true or false")
    if ok:
        return _reply(line)
    return ListenRefusal(
        error=_pick(line, "", "error", _choice, choices=ERROR_CODES),
        detail=_pick(line, "", "detail", _text, limit=_DETAIL_MAX_CHARS),
    )


def decode_line(raw: bytes | str, expected_id: str) -> ListeningEvent | CapturedEvent | ListenReply | ListenRefusal:
    """Decode one line from the worker, keeping only the fields this module knows, each checked for its exact type.

    Raises ``ValueError`` for a line over ``MAX_LINE_BYTES`` or not one ASCII JSON object, a repeated field or a
    ``NaN``/``Infinity`` constant, a version other than 1, an id other than ``expected_id``, an unknown event, a known
    field that is missing or of the wrong type (a bool is not a number, a number must be finite, ``null`` only where
    the wire allows it), unequal or over-long frame arrays, or ``onsets_s`` unsorted or outside the window. Unknown
    fields are ignored and never reach the result, so a later worker can add fields without a version bump.
    """
    line = _load_object(raw)
    if type(line.get("v")) is not int or line["v"] != PROTOCOL_VERSION:
        raise ValueError(f"line version is not {PROTOCOL_VERSION}")
    if type(line.get("id")) is not str or line["id"] != expected_id:
        raise ValueError("line id does not match the request")
    if "event" in line:
        if "ok" in line:
            raise ValueError("line is both an event and a reply")
        if line["event"] == "listening":
            return _listening(line)
        if line["event"] == "captured":
            return _captured(line)
        raise ValueError("line holds an unknown event")
    if "ok" in line:
        return _answer(line)
    raise ValueError("line is neither an event nor a reply")
