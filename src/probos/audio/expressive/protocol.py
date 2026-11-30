"""AD-1378 S0 — the worker protocol (v1): constants, the request and reply codecs, and the shared contract checks.

Pure and standard library only. A line is one ASCII JSON object, each way. ``decode_reply`` is a hostile-wire
boundary: it checks the exact type of every field it knows and ignores the rest.
"""

from __future__ import annotations

import functools
import json
import math
import re
import uuid
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from probos.audio.expressive.phrase import TAIL_S, Phrase

PROTOCOL_VERSION = 1
OPS = ("hello", "play", "probe", "stop", "health", "shutdown")
RESERVED_OPS = ("render", "analyse")
ERROR_CODES = (
    "bad_request",
    "unknown_op",
    "unknown_control",
    "out_of_range",
    "busy",
    "cancelled",
    "device_unavailable",
    "device_busy",
    "render_failed",
    "no_instrument",
    "unsupported",
)
CURVE_INTERPS = ("linear", "step")
MAX_CURVE_POINTS = 1200
MAX_PHRASE_CURVE_POINTS = 4096
MAX_CURVES = 8
MAX_CONTROL_EVENTS = 50000
SILENT_DBFS = -70.0
RECORDING_CHANNELS = 2  # a recording is the render's stereo mix (AD-1378 S2, D6)
EXIT_CANNOT_START = 2
EXIT_UNREADABLE_LINE = 3
EXIT_BAD_VERSION = 4

_INSTRUMENT_MAX_CHARS = 120
_DETAIL_MAX_CHARS = 300
_MAX_NAMES = 32
_STATES = ("idle", "playing")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_EFFECT_FIELDS = ("rms_db_delta", "centroid_hz_delta", "param_moved")
_OPTIONAL_REQUEST_FIELDS = {"play": ("record_to",)}  # sent only when set: a play without a recording is S0's request, byte for byte
_RECORDING_WHOLE = ("frames", "sample_rate", "channels", "bytes")


def _encode_line(body: dict[str, Any]) -> bytes:
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"


def encode_request(op: str, **fields: Any) -> tuple[str, bytes]:
    """One request line for ``op``: its fresh 32-hex id, and the ASCII JSON line with its newline.

    Raises ``ValueError`` for an op outside ``OPS`` (the reserved ones included), a field that would shadow
    ``v`` or ``id``, or a NaN or an infinity; a value of a type JSON has no form for raises ``TypeError``. A ``play``'s ``record_to``
    that is None is left out, not sent as null: the request is then S0's, byte for byte.
    """
    if op not in OPS:
        raise ValueError(f"unknown op {op!r}")
    shadowed = [name for name in ("v", "id") if name in fields]
    if shadowed:
        raise ValueError(f"request fields cannot set {', '.join(shadowed)}")
    for name in _OPTIONAL_REQUEST_FIELDS.get(op, ()):
        if name in fields and fields[name] is None:
            del fields[name]
    request_id = uuid.uuid4().hex
    return request_id, _encode_line({"v": PROTOCOL_VERSION, "id": request_id, "op": op, **fields})


class CurveLike(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def interp(self) -> str: ...

    @property
    def points(self) -> Sequence[Sequence[float]]: ...


class PerformanceLike(Protocol):
    """The shape ``encode_play`` reads from the performer's ``Performance``."""

    @property
    def curves(self) -> Sequence[CurveLike]: ...

    @property
    def joins(self) -> Sequence[bool]: ...


def _finite(value: object, what: str) -> float:
    if type(value) is not int and type(value) is not float:
        raise ValueError(f"{what} must be a number")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{what} must be a finite number") from None
    if not math.isfinite(number):
        raise ValueError(f"{what} must be a finite number")
    return number


def _wire_points(name: str, points: Sequence[Sequence[float]], total_s: float) -> list[list[float]]:
    wire: list[list[float]] = []
    previous = 0.0
    for point in points:
        try:
            raw_time, raw_value = point
        except (TypeError, ValueError):
            raise ValueError(f"curve {name!r}: a point is [time_s, value]") from None
        time_s = _finite(raw_time, f"curve {name!r}: a time")
        value = _finite(raw_value, f"curve {name!r}: a value")
        if not previous <= time_s <= total_s:
            raise ValueError(f"curve {name!r}: times must not decrease and must lie from 0 to {total_s:g} seconds")
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"curve {name!r}: values must lie from 0.0 to 1.0")
        previous = time_s
        wire.append([time_s, value])
    return wire


def _wire_curves(curves: Sequence[CurveLike], total_s: float) -> list[dict[str, Any]]:
    if len(curves) > MAX_CURVES:
        raise ValueError(f"a performance carries at most {MAX_CURVES} curves")
    wire: list[dict[str, Any]] = []
    names: set[str] = set()
    point_count = 0
    for curve in curves:
        name = curve.name
        if type(name) is not str or not name or name in names:
            raise ValueError("curve names must be non-empty text and unique")
        names.add(name)
        if curve.interp not in CURVE_INTERPS:
            raise ValueError(f"curve {name!r}: interp must be one of {', '.join(CURVE_INTERPS)}")
        points = tuple(curve.points)
        if not 1 <= len(points) <= MAX_CURVE_POINTS:
            raise ValueError(f"curve {name!r}: needs 1 to {MAX_CURVE_POINTS} points")
        point_count += len(points)
        wire.append({"name": name, "interp": curve.interp, "points": _wire_points(name, points, total_s)})
    if point_count > MAX_PHRASE_CURVE_POINTS:
        raise ValueError(f"a performance carries at most {MAX_PHRASE_CURVE_POINTS} curve points")
    return wire


def encode_play(phrase: Phrase, performance: PerformanceLike) -> dict[str, Any]:
    """The ``phrase`` field of a ``play`` request: the seconds form, one ``join`` per note, and the curves (D14).

    Raises ``ValueError`` for a performance the wire cannot carry: a join count other than the note count, or a
    curve outside D14's limits.
    """
    joins = tuple(performance.joins)
    if len(joins) != len(phrase.notes) or any(type(join) is not bool for join in joins):
        raise ValueError("a performance needs one boolean join per note")
    notes = [
        {"pitch": note.pitch, "start_s": note.start_s, "dur_s": note.dur_s, "vel": note.velocity, "join": join}
        for note, join in zip(phrase.notes, joins, strict=True)
    ]
    curves = _wire_curves(tuple(performance.curves), phrase.total_s)
    click: dict[str, int | float] | None = None
    if phrase.click:
        click = {
            "bpm": phrase.tempo_bpm,
            "count_in": phrase.count_in_beats,
            "beats": math.ceil(max(note.beat + note.beats for note in phrase.notes)),
            "beats_per_bar": int(phrase.time_signature.partition("/")[0]),
        }
    return {"notes": notes, "curves": curves, "click": click, "tail_s": TAIL_S}


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    decoded = dict(pairs)
    if len(decoded) != len(pairs):
        raise ValueError("reply repeats a field")
    return decoded


def _refuse_constant(name: str) -> Any:
    raise ValueError(f"reply holds {name}, which is not JSON")


def _load_object(raw: object) -> dict[str, Any]:
    if type(raw) is bytes:
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError:
            raise ValueError("reply is not ASCII") from None
    elif type(raw) is str:
        text = raw
        if not text.isascii():
            raise ValueError("reply is not ASCII")
    else:
        raise ValueError("reply must be bytes or text")
    body = text[:-2] if text.endswith("\r\n") else text[:-1] if text.endswith("\n") else text
    if "\n" in body or "\r" in body:
        raise ValueError("reply is more than one line")
    try:
        loaded = json.loads(body, object_pairs_hook=_unique_pairs, parse_constant=_refuse_constant)
    except RecursionError:
        raise ValueError("reply is nested too deeply") from None
    if type(loaded) is not dict:
        raise ValueError("reply is not a JSON object")
    return loaded


def _text_field(name: str, value: object, limit: int | None = None) -> str:
    if type(value) is not str:
        raise ValueError(f"reply field {name!r} must be text")
    if limit is not None and len(value) > limit:
        raise ValueError(f"reply field {name!r} is longer than {limit} characters")
    return value


def _whole_field(name: str, value: object) -> int:
    if type(value) is not int:
        raise ValueError(f"reply field {name!r} must be a whole number")
    return value


def _real_field(name: str, value: object) -> float:
    return _finite(value, f"reply field {name!r}")


def _real_or_none_field(name: str, value: object) -> float | None:
    return None if value is None else _real_field(name, value)


def _flag_field(name: str, value: object) -> bool:
    if type(value) is not bool:
        raise ValueError(f"reply field {name!r} must be true or false")
    return value


def _digest_field(name: str, value: object) -> str | None:
    if value is None:
        return None
    if type(value) is not str or _SHA256.fullmatch(value) is None:
        raise ValueError(f"reply field {name!r} must be 64 lowercase hex digits or null")
    return value


def _names_field(name: str, value: object) -> list[str]:
    if type(value) is not list or len(value) > _MAX_NAMES:
        raise ValueError(f"reply field {name!r} must be a list of at most {_MAX_NAMES} names")
    return [_text_field(name, item) for item in value]


def _map_field(name: str, value: object) -> dict[str, str]:
    if type(value) is not dict or len(value) > _MAX_NAMES:
        raise ValueError(f"reply field {name!r} must map at most {_MAX_NAMES} names to text")
    return {key: _text_field(name, item) for key, item in value.items()}


def _pitch_range_field(name: str, value: object) -> list[int]:
    if type(value) is not list or len(value) != 2 or any(type(item) is not int for item in value):
        raise ValueError(f"reply field {name!r} must be [low, high], two whole numbers")
    low, high = value
    if not 0 <= low <= high <= 127:
        raise ValueError(f"reply field {name!r} must satisfy 0 <= low <= high <= 127")
    return [low, high]


def _effects_field(name: str, value: object) -> dict[str, dict[str, Any]]:
    if type(value) is not dict or len(value) > _MAX_NAMES:
        raise ValueError(f"reply field {name!r} must map at most {_MAX_NAMES} controls to their effects")
    effects: dict[str, dict[str, Any]] = {}
    for control, effect in value.items():
        if type(effect) is not dict or any(field not in effect for field in _EFFECT_FIELDS):
            raise ValueError(f"reply field {name!r} must hold {', '.join(_EFFECT_FIELDS)} for every control")
        moved = effect["param_moved"]
        effects[control] = {
            "rms_db_delta": _real_field(f"{name}.rms_db_delta", effect["rms_db_delta"]),
            "centroid_hz_delta": _real_field(f"{name}.centroid_hz_delta", effect["centroid_hz_delta"]),
            "param_moved": None if moved is None else _text_field(f"{name}.param_moved", moved),
        }
    return effects


def _choice_field(choices: Sequence[str], name: str, value: object) -> str:
    if type(value) is not str or value not in choices:
        raise ValueError(f"reply field {name!r} must be one of {', '.join(choices)}")
    return value


def _recording_field(name: str, value: object) -> dict[str, Any] | None:
    """A play reply's ``recording`` (AD-1378 S2, D6): null, the written file's ``path`` with its positive ``frames``, ``sample_rate``,
    ``channels`` and ``bytes``, or ``{"error": "write_failed", "detail": ...}``. Types and shape only: what the numbers must equal is the
    client's to check, because only it knows the request and the hello."""
    if value is None:
        return None
    if type(value) is not dict:
        raise ValueError(f"reply field {name!r} must be null or an object")
    if value.keys() == {"error", "detail"}:
        return {
            "error": _choice_field(("write_failed",), f"{name}.error", value["error"]),
            "detail": _text_field(f"{name}.detail", value["detail"], _DETAIL_MAX_CHARS),
        }
    if value.keys() != {"path", *_RECORDING_WHOLE}:
        raise ValueError(f"reply field {name!r} must hold path, frames, sample_rate, channels and bytes, or error and detail")
    path = _text_field(f"{name}.path", value["path"])
    if not path:
        raise ValueError(f"reply field {name!r} must name a path")
    recording: dict[str, Any] = {"path": path}
    for key in _RECORDING_WHOLE:
        if _whole_field(f"{name}.{key}", value[key]) < 1:
            raise ValueError(f"reply field {name!r} must hold a positive {key}")
        recording[key] = value[key]
    return recording


_REPLY_FIELDS: dict[str, Callable[[str, object], Any]] = {
    "engine": _text_field,
    "engine_version": _text_field,
    "instrument": functools.partial(_text_field, limit=_INSTRUMENT_MAX_CHARS),
    "controls": _names_field,
    "control_map": _map_field,
    "control_rate_hz": _real_field,
    "legato_overlap_s": _real_field,
    "state_sha256": _digest_field,
    "pitch_range": _pitch_range_field,
    "sample_rate": _whole_field,
    "output": _text_field,
    "exclusive": _flag_field,
    "max_peak_dbfs": _real_field,
    "played_s": _real_field,
    "peak_dbfs": _real_or_none_field,
    "peak_scaled": _flag_field,
    "control_events": _whole_field,
    "started_ns": _whole_field,
    "ended_ns": _whole_field,
    "recording": _recording_field,
    "effects": _effects_field,
    "state": functools.partial(_choice_field, _STATES),
    "error": functools.partial(_choice_field, ERROR_CODES),
    "detail": functools.partial(_text_field, limit=_DETAIL_MAX_CHARS),
}


def decode_reply(raw: bytes | str, expected_id: str) -> dict[str, Any]:
    """Decode one reply line, keeping only the fields this module knows, each checked for its exact type.

    Raises ``ValueError`` for a line that is not one ASCII JSON object, a version other than 1, an id other than
    ``expected_id``, an ``ok`` that is not a bool, an ``ok`` reply carrying an error, a failed reply without its
    error and detail, or a known field of the wrong type (a bool is not a number; a number must be finite).
    Unknown fields are ignored, so a later worker can add optional ones without a version bump.
    """
    reply = _load_object(raw)
    if type(reply.get("v")) is not int or reply["v"] != PROTOCOL_VERSION:
        raise ValueError(f"reply version is not {PROTOCOL_VERSION}")
    if type(reply.get("id")) is not str or reply["id"] != expected_id:
        raise ValueError("reply id does not match the request")
    ok = reply.get("ok")
    if type(ok) is not bool:
        raise ValueError("reply ok must be true or false")
    decoded: dict[str, Any] = {"v": PROTOCOL_VERSION, "id": expected_id, "ok": ok}
    for name, check in _REPLY_FIELDS.items():
        if name in reply:
            decoded[name] = check(name, reply[name])
    if ok and "error" in decoded:
        raise ValueError("an ok reply carries an error")
    if not ok and not {"error", "detail"} <= decoded.keys():
        raise ValueError("a failed reply needs an error and a detail")
    return decoded


class ContractClient(Protocol):
    """One worker, seen as lines: ``exchange`` writes one request line and returns the one reply line."""

    def exchange(self, line: bytes) -> bytes: ...


_HELLO_FIELDS = (
    "engine",
    "engine_version",
    "instrument",
    "controls",
    "control_map",
    "control_rate_hz",
    "legato_overlap_s",
    "state_sha256",
    "pitch_range",
    "sample_rate",
    "output",
    "exclusive",
    "max_peak_dbfs",
)
_PLAY_FIELDS = ("played_s", "peak_dbfs", "peak_scaled", "control_events", "started_ns", "ended_ns")
_UNMAPPED_CONTROL = "no_such_control"


def _ask(client: ContractClient, op: str, **fields: Any) -> dict[str, Any]:
    request_id, line = encode_request(op, **fields)
    return decode_reply(client.exchange(line), request_id)


def _expect_refusal(reply: dict[str, Any], code: str, check: str) -> list[str]:
    if reply["ok"]:
        return [f"{check}: answered ok, expected {code}"]
    if reply["error"] != code:
        return [f"{check}: answered {reply['error']}, expected {code}"]
    return []


def _check_hello(reply: dict[str, Any]) -> list[str]:
    if not reply["ok"]:
        return [f"hello: refused with {reply['error']}"]
    missing = [f"hello: missing field {name}" for name in _HELLO_FIELDS if name not in reply]
    if missing:
        return missing
    problems = []
    if reply["controls"] != sorted(reply["control_map"]):
        problems.append("hello: controls must be the sorted names in control_map")
    if not 25 <= reply["control_rate_hz"] <= 200:
        problems.append("hello: control_rate_hz must be 25 to 200")
    if not 0.0 <= reply["legato_overlap_s"] <= 0.05:
        problems.append("hello: legato_overlap_s must be 0.0 to 0.05")
    return problems


def _check_health(client: ContractClient, hello: dict[str, Any]) -> list[str]:
    reply = _ask(client, "health")
    if not reply["ok"] or reply.get("state") != "idle":
        return [f"health: expected ok with state idle, got {reply}"]
    return []


def _check_unknown_ops(client: ContractClient, hello: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    for op in ("no_such_op", *RESERVED_OPS):
        request_id = uuid.uuid4().hex
        line = _encode_line({"v": PROTOCOL_VERSION, "id": request_id, "op": op})
        reply = decode_reply(client.exchange(line), request_id)
        problems += _expect_refusal(reply, "unknown_op", f"op {op}")
    return problems


def _check_unknown_field(client: ContractClient, hello: dict[str, Any]) -> list[str]:
    reply = _ask(client, "health", unexpected_field=1)
    return _expect_refusal(reply, "bad_request", "a request with an unknown field")


def _one_note_phrase(pitch: int, curves: list[dict[str, Any]]) -> dict[str, Any]:
    note = {"pitch": pitch, "start_s": 0.0, "dur_s": 0.2, "vel": 64, "join": False}
    return {"notes": [note], "curves": curves, "click": None, "tail_s": 0.1}


def _check_play(client: ContractClient, hello: dict[str, Any]) -> list[str]:
    low, high = hello["pitch_range"]
    pitch = (low + high) // 2
    unmapped_name = _UNMAPPED_CONTROL
    while unmapped_name in hello["control_map"]:
        unmapped_name += "_"
    unmapped = {"name": unmapped_name, "interp": "linear", "points": [[0.0, 0.5]]}
    problems = _expect_refusal(
        _ask(client, "play", phrase=_one_note_phrase(pitch, [unmapped])), "unknown_control", "play with an unmapped curve"
    )
    outside = low - 1 if low > 0 else high + 1 if high < 127 else None
    if outside is not None:
        problems += _expect_refusal(
            _ask(client, "play", phrase=_one_note_phrase(outside, [])), "out_of_range", "play outside the pitch range"
        )
    reply = _ask(client, "play", phrase=_one_note_phrase(pitch, []))
    if not reply["ok"]:
        return problems + [f"play: a one-note phrase was refused with {reply['error']}"]
    missing = [f"play: missing field {name}" for name in _PLAY_FIELDS if name not in reply]
    if missing:
        return problems + missing
    if reply["played_s"] < 0 or reply["control_events"] < 0 or reply["started_ns"] > reply["ended_ns"]:
        problems.append("play: played_s and control_events must not be negative and started_ns must not follow ended_ns")
    return problems


def _check_probe(client: ContractClient, hello: dict[str, Any]) -> list[str]:
    reply = _ask(client, "probe", controls=None)
    if not reply["ok"]:
        return _expect_refusal(reply, "unsupported", "probe")
    if "effects" not in reply:
        return ["probe: an ok reply needs effects"]
    stray = sorted(set(reply["effects"]) - set(hello["controls"]))
    return [f"probe: effects name unmapped controls {', '.join(stray)}"] if stray else []


_CHECKS: tuple[tuple[str, Callable[[ContractClient, dict[str, Any]], list[str]]], ...] = (
    ("health", _check_health),
    ("unknown op", _check_unknown_ops),
    ("unknown field", _check_unknown_field),
    ("play", _check_play),
    ("probe", _check_probe),
)


def run_contract(client: ContractClient) -> list[str]:
    """Hold a worker to the protocol over its lines; return the failures, empty when it conforms.

    Checks only what the protocol alone settles: the hello fields and their bounds, ``health``, an unknown or
    reserved op (``unknown_op``), an unknown request field (``bad_request``), a ``play`` that names an unmapped
    curve (``unknown_control``) or a pitch outside the range (``out_of_range``), a one-note ``play`` and its
    reply fields, and ``probe`` (its effects, or ``unsupported``). It does not cover ``busy``, ``stop`` mid-play,
    ``shutdown``, the exit codes, deadlines or restarts, which need a live process or the client.
    """
    try:
        hello = _ask(client, "hello")
    except Exception as exc:  # a transport or a reply that breaks the contract is a failure to report, not a crash
        return [f"hello: {type(exc).__name__}: {exc}"]
    failures = _check_hello(hello)
    if failures:
        return failures
    for name, check in _CHECKS:
        try:
            failures.extend(check(client, hello))
        except Exception as exc:  # as above
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
    return failures
