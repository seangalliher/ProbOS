"""AD-1378 S0 (#1935): the music-host worker. ProbOS starts it; it is not part of the ProbOS process.

Run by ``MusicHostClient`` (``src/probos/audio/expressive/host_client.py``) as
``<tools/musichost/venv python> -I scripts/musichost_worker.py --host-config <tools/musichost/host.json>``. ``-I`` keeps
``PYTHON*`` variables, the user site, this directory and the working directory off ``sys.path``. It cannot import
``probos`` because ``tools/musichost/venv`` does not contain it (the installer checks), not because of ``-I``, so the
protocol constants below are its own copies; ``tests/test_ad1378_s0_worker.py`` pins them equal to ``probos.audio.expressive``'s.

Protocol (v1, the contract's section 6): one ASCII JSON object per line each way. A request is
``{"v": 1, "id": <32 hex>, "op": <op>, ...the op's fields}``. A reply is ``{"v": 1, "id", "ok": true, ...}`` or
``{"v": 1, "id", "ok": false, "error": <code>, "detail": <up to 300 characters>}``. The main thread reads. A ``play`` or
a ``probe`` runs on a second thread, so ``stop``, ``health`` and ``shutdown`` are served while it runs, and another
``play`` or ``probe`` is answered ``busy``. A ``stop`` of the playing phrase is acknowledged first, then the phrase is
answered ``cancelled``. A third thread, the writer, is the only one that writes ``stdout``. Every reply is queued in
the critical section that decides it, so the lines come out in the order of the decisions (a ``shutdown``'s
acknowledgement is the last), and a client that has stopped reading can stall the writer but never the reader. A request
with an unknown op is answered ``unknown_op``; one with an unknown or missing field or a
value of the wrong type is answered ``bad_request``; the worker keeps serving either way. Exit codes: 0 for ``shutdown``, end of stdin or a client that has gone or stopped reading; 2 when it cannot start
(``host.json`` unreadable or invalid, an engine this build lacks, an engine or instrument that does not load); 3 for a
line it cannot read; 4 for a request whose ``v`` is not 1. stderr says which. ``stdout`` carries protocol lines only:
``main`` takes the binary stdout and points ``sys.stdout`` at stderr, so a library's ``print`` can never reach the pipe.

An ``Engine`` hosts the instrument and plays. ``ENGINES`` is empty in this build, so every engine name is "not
available"; the real engine arrives with M6. Every engine realises curves and legato joins through ``expand_curves`` and
``order_note_events``, which are pure and tested without hardware, as are the helpers an engine that renders in blocks
uses: ``plan_render`` (the blocks and their MIDI), ``setup_sha256`` (the hello's setup hash) and ``resolve_instrument_path``.

License posture: this file imports only the standard library at module level. GPL and other third-party packages
(``pedalboard``, ``sounddevice``, ``numpy``, ``mido``) are imported only inside an engine loader, as
``kokoro_worker.load_engine`` does. A loader runs only in ``tools/musichost/venv``, which the operator installs, and
exchanges only note events, control names and status with ProbOS (THIRD_PARTY_LICENSES.md, "License policy").
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
import threading
import traceback
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import IO, Any, NamedTuple, Protocol

# The protocol's constants. ``probos.audio.expressive.protocol`` and ``probos.audio.expressive.phrase`` hold the originals; this process
# cannot import them, so the test pins each copy equal.
PROTOCOL_VERSION = 1
OPS = ("hello", "play", "probe", "stop", "health", "shutdown")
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
EXIT_CANNOT_START = 2
EXIT_UNREADABLE_LINE = 3
EXIT_BAD_VERSION = 4
DETAIL_MAX_CHARS = 300
INSTRUMENT_MAX_CHARS = 120
MAX_NAMES = 32
MAX_NOTES = 256
TEMPO_MIN = 30
TEMPO_MAX = 240
COUNT_IN_MAX = 8

# The worker's own limits.
MAX_LINE_BYTES = 1 << 20
PEAK_FLOOR_DBFS = -200.0  # digital silence is sent as this, because the client refuses -Infinity
STOP_JOIN_S = 2.0
MAX_PENDING_REPLIES = 64  # replies queued for the writer; a client that leaves this many unread has stopped reading
TIME_DIGITS = 6  # event times are rounded to a microsecond, so notes that touch share an instant
CONTROL_RATE_HZ_RANGE = (25.0, 200.0)
LEGATO_OVERLAP_MAX_S = 0.05
DEFAULT_CONTROL_RATE_HZ = 100.0
DEFAULT_MAX_PEAK_DBFS = -6.0
DEFAULT_CLICK_LEVEL_DBFS = -18.0
NOTE_ON = 0x90
NOTE_OFF = 0x80
CC_STATUS = 0xB0  # a control change on channel 1, the channel the notes use
CC_7BIT_MAX = 127
CC_14BIT_MAX = 16383
ALL_NOTES_OFF = bytes((CC_STATUS, 123, 0))  # b"\xb0\x7b\x00": every render starts with it, at 0.0 (D14, D21)
PARAM_BLOCK_S = 0.01  # block length of a render that writes parameters; a parameter's writes apply in order before the block that holds them, several per block at a high rate (D14: 3,000 writes took 0.58 s)
RENDER_CHUNK_S = 1.0  # any other render is cut into blocks this long, so ``cancel`` is seen within a second of audio
MAX_PARAMETERS = 64  # host.json ``parameters``: at most this many overrides (D22)
DEFAULT_PROBE_PITCH = 69  # A4: ``probe_hold.pitch`` when ``pitch_range`` holds it, else the range's midpoint
PEDALBOARD_ENGINE = "pedalboard"  # the engine whose ``instrument_path`` is a VST3 file; the double ignores the key
VST3_SUFFIX = ".vst3"
VST3_INNER_DIRS = ("Contents", "x86_64-win")  # inside a bundle: <name>.vst3/Contents/x86_64-win/<name>.vst3

_REQUEST_ENVELOPE = ("v", "id", "op")
_OP_FIELDS: dict[str, tuple[str, ...]] = {
    "hello": (),
    "play": ("phrase",),
    "probe": ("controls",),
    "stop": ("target",),
    "health": (),
    "shutdown": (),
}
_ID = re.compile(r"[0-9a-f]{32}")
_CC_TARGET = re.compile(r"cc([0-9]+)(?:/([0-9]+))?")  # the form ``control_target`` gives a controller
_PARAM_TARGET = "param:"  # the form ``control_target`` gives a plug-in parameter: ``param:<name>``
_CONFIG_KEYS = (
    "v", "engine", "instrument_path", "instrument_state_path", "parameters", "output", "pitch_range", "max_peak_dbfs",
    "click", "control_rate_hz", "legato_overlap_s", "probe_hold", "controls",
)
_OUTPUT_KEYS = ("device", "channels", "exclusive", "sample_rate")
_PROBE_HOLD_KEYS = ("pitch", "values")


class EngineError(Exception):
    """A refusal or failure with the protocol error code its reply carries (one of ``ERROR_CODES``)."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


class HostConfigError(ValueError):
    """``host.json`` is unusable. ``key`` names the first bad key (dotted for a nested one), or is None for the file."""

    def __init__(self, key: str | None, problem: str) -> None:
        super().__init__(f"{key}: {problem}" if key else problem)
        self.key = key


class _WrongVersion(Exception):
    """A request line whose ``v`` is not 1."""


class Engine(Protocol):
    """What the loop needs from an engine. ``ENGINES`` maps a ``host.json`` engine name to a loader that takes the
    validated host config and returns one.

    ``describe`` returns the ``hello`` fields: engine, engine_version, instrument, controls, control_map,
    control_rate_hz, legato_overlap_s, state_sha256, pitch_range, sample_rate, output, exclusive, max_peak_dbfs.
    ``play`` blocks until the phrase has played and returns played_s, peak_dbfs (before scaling, or None for an engine
    that does not render), peak_scaled, control_events, started_ns and ended_ns; it returns or raises soon after
    ``cancel`` is set. ``probe`` returns ``{"effects": ...}``; an engine without it answers ``unsupported``. Each
    raises ``EngineError`` for a refusal. ``close`` releases the instrument and the device. ``play`` and ``probe`` run on
    the job thread; ``describe`` runs on the reader thread, so it must be safe to call while a phrase plays.
    """

    def describe(self) -> dict[str, Any]: ...

    def play(self, phrase: dict[str, Any], cancel: threading.Event) -> dict[str, Any]: ...

    def probe(self, controls: list[str] | None) -> dict[str, Any]: ...

    def close(self) -> None: ...


ENGINES: dict[str, Callable[[dict[str, Any]], Engine]] = {}


def _number(value: object) -> float | None:
    """``value`` as a finite float, or None when it is not a finite number (a bool is not a number)."""
    if type(value) is not int and type(value) is not float:
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def control_target(form: dict[str, Any]) -> str:
    """``cc11``, ``cc1/33`` (a 14-bit pair: the MSB controller, then the LSB one) or ``param:<name>`` for a control form."""
    if "param" in form:
        return f"param:{form['param']}"
    if "lsb_cc" in form:
        return f"cc{form['cc']}/{form['lsb_cc']}"
    return f"cc{form['cc']}"


def _quantise(form: dict[str, Any], value: float) -> int | float:
    if "param" in form:
        return value
    if "lsb_cc" in form:
        return round(value * CC_14BIT_MAX)
    return round(value * CC_7BIT_MAX)


def count_in_seconds(click: dict[str, Any] | None) -> float:
    """``click.count_in * 60 / click.bpm``; a ``null`` click has no count-in."""
    return 0.0 if click is None else click["count_in"] * 60.0 / click["bpm"]


def _curve_samples(points: Sequence[Sequence[float]], interp: str, rate_hz: float) -> Iterator[tuple[float, float]]:
    """One curve's values in time order: every breakpoint and, for ``linear``, the samples between breakpoints on the
    ``rate_hz`` grid. Of several points at one instant the last wins, which gives a jump; the segment before it still
    runs to the first of them."""
    last = len(points) - 1
    for index, (start, value) in enumerate(points):
        following = points[index + 1] if index < last else None
        if following is not None and following[0] == start:
            continue
        yield start, value
        if following is None or interp != "linear":
            continue
        end, end_value = following
        step = math.floor(start * rate_hz) + 1
        while step / rate_hz < end:
            at = step / rate_hz
            if at > start:
                yield at, value + (end_value - value) * (at - start) / (end - start)
            step += 1


def expand_curves(
    curves: Sequence[dict[str, Any]],
    control_map: dict[str, dict[str, Any]],
    *,
    rate_hz: float,
    count_in_s: float,
) -> list[tuple[float, str, int | float]]:
    """D14: the controller events for a phrase's curves, as ``(seconds from render start, target, value)`` in time order.

    A curve's times count from the phrase start, so each is ``count_in_s`` later here. Linear segments are sampled at
    ``rate_hz`` as well as at every breakpoint. A 7-bit control's value is ``round(v * 127)``, a 14-bit pair's
    ``round(v * 16383)`` (the MSB goes to ``cc``, then the LSB to ``lsb_cc``) and a parameter's is ``v``. The curves are
    merged in time order, then an event equal to the one before it for its target (the controller or parameter actually
    written, which two controls may share) is dropped. Each curve's first value is sent at 0.0, the start of the count-in,
    so no note starts from a stale controller. Raises ``EngineError``: ``unknown_control`` for a curve the map lacks, and
    ``bad_request`` for more than ``MAX_CONTROL_EVENTS`` events, or for a curve that would need more than that many
    samples (a repeated value is dropped, but sampling it still costs).
    """
    for curve in curves:
        if curve["name"] not in control_map:
            raise EngineError("unknown_control", f"the instrument has no control named {curve['name']!r}")
    sampled: list[tuple[float, str, int | float]] = []
    for curve in curves:
        form = control_map[curve["name"]]
        target = control_target(form)
        visited = 0
        for at, value in _curve_samples(curve["points"], curve["interp"], rate_hz):
            visited += 1
            if visited > MAX_CONTROL_EVENTS:
                raise EngineError(
                    "bad_request", f"curve {curve['name']!r} needs more than {MAX_CONTROL_EVENTS} samples at {rate_hz:g} Hz",
                )
            moment = 0.0 if visited == 1 else round(count_in_s + at, TIME_DIGITS)
            sampled.append((moment, target, _quantise(form, value)))
    sampled.sort(key=lambda event: event[0])  # stable: events at one instant keep the curves' order
    events: list[tuple[float, str, int | float]] = []
    written: dict[str, int | float] = {}
    for moment, target, quantised in sampled:
        if written.get(target) == quantised:
            continue
        written[target] = quantised
        events.append((moment, target, quantised))
        if len(events) > MAX_CONTROL_EVENTS:
            raise EngineError("bad_request", f"the curves expand to more than {MAX_CONTROL_EVENTS} control events")
    return events


def order_note_events(
    notes: Sequence[dict[str, Any]], *, count_in_s: float, legato_overlap_s: float,
) -> list[tuple[float, bytes]]:
    """The MIDI messages for a phrase's notes, as ``(seconds from render start, message)`` in the order to send them.

    At one instant every note-off comes before every note-on, so a note struck again is released first. A note with
    ``join`` set is the exception: its note-off comes after the note-ons at its instant, and ``legato_overlap_s``
    later, so the next note's note-on arrives first and the instrument can slur into it. D20: that exception does not
    apply to the same pitch, because the instrument ends the second note at the first note-off. For each pitch, when
    the next note of that pitch (by onset) starts after this note's onset and at or before this note's note-off time
    (its end, plus ``legato_overlap_s`` when joined), the note-off moves to that onset and is sent before that
    note-on, the join being ignored for this note. A note's own note-on always comes before its own note-off: a
    note so short that both round to one instant has its note-off after its note-on. Which note is earlier, and which
    note is the next of its pitch, follow the notes' own ``start_s`` (the count-in is added only to the times sent), so
    two onsets that rounding makes equal still keep the earlier note's events first: the note-ons, and a note-off sent
    at its own note's onset, are ordered at one instant by ``start_s`` (ties by input index). Every other note-off at
    one instant keeps the input order.
    """
    starts = [note["start_s"] for note in notes]
    onsets = [round(count_in_s + start, TIME_DIGITS) for start in starts]
    by_pitch: dict[int, list[int]] = {}
    for index in sorted(range(len(notes)), key=lambda i: (starts[i], i)):
        by_pitch.setdefault(notes[index]["pitch"], []).append(index)
    successor: dict[int, float] = {}
    for indexes in by_pitch.values():
        for place, index in enumerate(indexes):
            later = next((other for other in indexes[place + 1:] if starts[other] > starts[index]), None)
            if later is not None:
                successor[index] = onsets[later]
    keyed: list[tuple[float, int, float, int, bytes]] = []
    for index, note in enumerate(notes):
        joined = bool(note["join"])
        end = count_in_s + note["start_s"] + note["dur_s"] + (legato_overlap_s if joined else 0.0)
        off_at = round(end, TIME_DIGITS)
        rank = 2 if joined else 0
        if index in successor and off_at >= successor[index]:
            off_at, rank = successor[index], 0
        if off_at <= onsets[index]:
            off_at, rank = onsets[index], 1
        keyed.append((onsets[index], 1, starts[index], index, bytes((NOTE_ON, note["pitch"], note["vel"]))))
        keyed.append((off_at, rank, starts[index] if rank == 1 else 0.0, index, bytes((NOTE_OFF, note["pitch"], 0))))
    keyed.sort(key=lambda item: item[:4])
    return [(at, message) for at, _, _, _, message in keyed]


class RenderChunk(NamedTuple):
    """One block of a render: ``n_samples`` samples from ``start_sample``. ``midi`` holds ``(message, seconds from this chunk's
    start)`` in the order to send. ``params`` holds ``(parameter name, raw value)`` in the order to write, all applied before
    this chunk renders. A named tuple, not a dataclass: the tests and the double load this file by path without putting it in
    ``sys.modules``, and ``dataclasses`` looks the module up there for the string annotations."""

    start_sample: int
    n_samples: int
    midi: tuple[tuple[bytes, float], ...]
    params: tuple[tuple[str, float], ...]


def _plan_number(value: object, what: str, *, zero_ok: bool = False) -> float:
    number = _number(value)
    if number is None or number < 0.0 or (number == 0.0 and not zero_ok):
        raise ValueError(f"{what} must be a finite number {'0 or more' if zero_ok else 'above 0'}, not {value!r}")
    return number


def _event_time(at: object, previous: float) -> float:
    moment = _number(at)
    if moment is None or moment < previous:
        raise ValueError(f"an event time must be a finite number from 0, no earlier than the event before it, not {at!r}")
    return moment


def _control_messages(target: object, value: object) -> tuple[bytes, ...]:
    """The messages that write ``value`` to a ``cc<n>`` target (one), or to a ``cc<msb>/<lsb>`` pair (the MSB's, then the LSB's)."""
    found = _CC_TARGET.fullmatch(target) if type(target) is str else None
    if found is None:
        raise ValueError(f"the control target {target!r} is not cc<n>, cc<msb>/<lsb> or param:<name>")
    controllers = [int(number) for number in found.groups() if number is not None]
    top = CC_7BIT_MAX if len(controllers) == 1 else CC_14BIT_MAX
    if max(controllers) > CC_7BIT_MAX or type(value) is not int or not 0 <= value <= top:
        raise ValueError(f"{target} cannot carry {value!r}: its controllers run to {CC_7BIT_MAX}, its value from 0 to {top}")
    if len(controllers) == 1:
        return (bytes((CC_STATUS, controllers[0], value)),)
    msb, lsb = controllers
    return bytes((CC_STATUS, msb, value >> 7)), bytes((CC_STATUS, lsb, value & CC_7BIT_MAX))  # two 7-bit data bytes


def _note_timeline(note_events: Sequence[tuple[float, bytes]]) -> list[tuple[float, bytes | tuple[str, float]]]:
    timeline: list[tuple[float, bytes | tuple[str, float]]] = []
    previous = 0.0
    for at, message in note_events:
        previous = _event_time(at, previous)
        if type(message) is not bytes or not message:
            raise ValueError(f"a note event's message must be bytes, not {message!r}")
        timeline.append((previous, message))
    return timeline


def _control_timeline(control_events: Sequence[tuple[float, str, int | float]]) -> list[tuple[float, bytes | tuple[str, float]]]:
    timeline: list[tuple[float, bytes | tuple[str, float]]] = []
    previous = 0.0
    for at, target, value in control_events:
        previous = _event_time(at, previous)
        if type(target) is str and target.startswith(_PARAM_TARGET):
            level = _number(value)
            if level is None:
                raise ValueError(f"{target} cannot carry {value!r}: a parameter's value is a finite number")
            timeline.append((previous, (target[len(_PARAM_TARGET):], level)))
        else:
            timeline.extend((previous, message) for message in _control_messages(target, value))
    return timeline


def _chunks(timeline: list[tuple[float, bytes | tuple[str, float]]], total: int, block: int, rate: float) -> list[RenderChunk]:
    chunks: list[RenderChunk] = []
    placed = 0
    for start in range(0, total, block):
        size = min(block, total - start)
        begin_s, end_s = start / rate, (start + size) / rate  # the same expression for one boundary, as chunk end and as next start
        midi: list[tuple[bytes, float]] = [(ALL_NOTES_OFF, 0.0)] if start == 0 else []
        params: list[tuple[str, float]] = []
        while placed < len(timeline) and timeline[placed][0] < end_s:
            at, payload = timeline[placed]
            if isinstance(payload, bytes):
                midi.append((payload, at - begin_s))
            else:
                params.append(payload)
            placed += 1
        chunks.append(RenderChunk(start, size, tuple(midi), tuple(params)))
    if placed < len(timeline):
        raise ValueError(f"an event at {timeline[placed][0]:g} s lies at or after the end of the render, at {total / rate:g} s")
    return chunks


def plan_render(
    note_events: Sequence[tuple[float, bytes]],
    control_events: Sequence[tuple[float, str, int | float]],
    *,
    total_s: float,
    sample_rate: float,
    chunk_s: float,
    param_block_s: float,
) -> list[RenderChunk]:
    """D14, D21: a phrase laid out as the blocks an engine renders one after the other. They cover exactly
    ``round(total_s * sample_rate)`` samples with no gap and no overlap, the last one shorter. A block is ``chunk_s`` long, or
    ``param_block_s`` when any control event writes a plug-in parameter (``param:<name>``), so that the write, which waits for the
    block that holds its time, lands on a block boundary.

    ``note_events`` is ``order_note_events``' output and ``control_events`` is ``expand_curves``'. Their order and their times
    (already rounded to a microsecond) are kept. An event belongs to the block it starts in, so one on a boundary belongs to the block
    that begins there, and its message time is the seconds from that block's start. A controller event becomes a MIDI control change,
    a 14-bit one the MSB's message and then the LSB's at the same instant; a note event's message is already built. At one instant
    the control messages precede the notes', as each curve's first value, at 0.0, must precede the first note-on. The first
    message of the render, before all of those, is ``ALL_NOTES_OFF`` at 0.0. A parameter event goes in the ``params`` of its block
    and is written before the block renders. Pure and deterministic.

    Allocates one ``RenderChunk`` per block, so the caller bounds ``total_s``. A render of no samples is an empty plan. Raises
    ``ValueError`` for an argument that is not a finite number in its range, an event that is malformed or out of time order, and
    an event at or after the end of the render, which no block holds.

    Padding: an event at or after the render's end, ``round(total_s * sample_rate) / sample_rate``, is refused (the comparison is
    of times, not of sample indices). A caller that passes ``total_s`` must make that end strictly later than the latest event's
    time: pad by at least one sample (half a sample is not enough, because ``round`` takes a half to the even sample count), and
    never drop a note-off to fit. Measured (an event at 1.0 s, 48 kHz): ``total_s`` of 1.0 plus 0.0, 0.1 or 0.5 of a sample is
    refused; plus 1.0 sample (48001 samples) is planned.
    """
    seconds = _plan_number(total_s, "total_s", zero_ok=True)
    rate = _plan_number(sample_rate, "sample_rate")
    chunk, param_block = _plan_number(chunk_s, "chunk_s"), _plan_number(param_block_s, "param_block_s")
    controls = _control_timeline(control_events)
    notes = _note_timeline(note_events)
    block_s = param_block if any(isinstance(payload, tuple) for _, payload in controls) else chunk
    timeline = sorted(controls + notes, key=lambda item: item[0])  # stable: each list keeps its order, and a control goes first
    return _chunks(timeline, round(seconds * rate), max(1, round(block_s * rate)), rate)


def _bounds(low: float | None, high: float | None) -> str:
    if low is not None and high is not None:
        return f"from {low:g} to {high:g}"
    if low is not None:
        return f"at least {low:g}"
    return f"at most {high:g}"


def _config_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: set[str] = set()
    for key, _ in pairs:
        if key in seen:
            raise HostConfigError(key, "appears more than once")
        seen.add(key)
    return dict(pairs)


def _config_constant(name: str) -> Any:
    raise HostConfigError(None, f"holds {name}, which is not JSON")


def _config_text(value: object, key: str) -> str:
    if type(value) is not str or not value.strip():
        raise HostConfigError(key, "must be non-empty text")
    return value


def _config_whole(value: object, key: str, low: int, high: int | None = None) -> int:
    if type(value) is not int or value < low or (high is not None and value > high):
        raise HostConfigError(key, f"must be a whole number {_bounds(low, high)}")
    return value


def _config_real(value: object, key: str, low: float | None, high: float | None) -> float:
    number = _number(value)
    if number is None or (low is not None and number < low) or (high is not None and number > high):
        raise HostConfigError(key, f"must be a number {_bounds(low, high)}")
    return number


def _config_object(value: object, key: str, allowed: Sequence[str]) -> dict[str, Any]:
    if type(value) is not dict:
        raise HostConfigError(key, "must be an object")
    for field in value:
        if field not in allowed:
            raise HostConfigError(f"{key}.{field}", f"is not a {key} key")
    return value


def _config_pitch_range(value: object) -> list[int]:
    if type(value) is not list or len(value) != 2 or any(type(item) is not int for item in value):
        raise HostConfigError("pitch_range", "must be [low, high], two whole numbers")
    low, high = value
    if not 0 <= low <= high <= 127:
        raise HostConfigError("pitch_range", "must satisfy 0 <= low <= high <= 127")
    return [low, high]


def _config_output(value: object) -> dict[str, Any]:
    output = _config_object(value, "output", _OUTPUT_KEYS)
    checked: dict[str, Any] = {}
    if "device" in output:
        checked["device"] = _config_text(output["device"], "output.device")
    if "channels" in output:
        channels = output["channels"]
        if type(channels) is not list or not channels:
            raise HostConfigError("output.channels", "must be a non-empty list of channel numbers")
        checked["channels"] = [_config_whole(item, "output.channels", 1) for item in channels]
    if "exclusive" in output:
        if type(output["exclusive"]) is not bool:
            raise HostConfigError("output.exclusive", "must be true or false")
        checked["exclusive"] = output["exclusive"]
    if "sample_rate" in output:
        rate = output["sample_rate"]  # null is the device's own rate (D23)
        checked["sample_rate"] = None if rate is None else _config_whole(rate, "output.sample_rate", 1)
    return checked


def _config_control(value: object, key: str) -> dict[str, Any]:
    form = _config_object(value, key, ("cc", "lsb_cc", "param"))
    if "param" in form:
        for field in form:
            if field != "param":
                raise HostConfigError(f"{key}.{field}", "cannot be combined with param")
        return {"param": _config_text(form["param"], f"{key}.param")}
    if "cc" not in form:
        raise HostConfigError(key, 'must be {"cc": n}, {"cc": n, "lsb_cc": n + 32} or {"param": name}')
    if "lsb_cc" not in form:
        return {"cc": _config_whole(form["cc"], f"{key}.cc", 0, 127)}
    cc = _config_whole(form["cc"], f"{key}.cc", 0, 31)
    lsb_cc = _config_whole(form["lsb_cc"], f"{key}.lsb_cc", 0, 127)
    if lsb_cc != cc + 32:
        raise HostConfigError(f"{key}.lsb_cc", f"must be cc + 32, which is {cc + 32}, for a 14-bit pair")
    return {"cc": cc, "lsb_cc": lsb_cc}


def _config_controls(value: object) -> dict[str, dict[str, Any]]:
    if type(value) is not dict or len(value) > MAX_NAMES:
        raise HostConfigError("controls", f"must map at most {MAX_NAMES} control names to their forms")
    checked: dict[str, dict[str, Any]] = {}
    for name, form in value.items():
        if not name.strip():
            raise HostConfigError("controls", "a control name cannot be empty")
        checked[name] = _config_control(form, f"controls.{name}")
    return checked


def resolve_instrument_path(
    path: str,
    *,
    isfile: Callable[[str], bool] = os.path.isfile,
    isdir: Callable[[str], bool] = os.path.isdir,
    log: IO[str] | None = None,
) -> str:
    """The VST3 file to load for ``host.json``'s ``instrument_path`` (section 6, the inner-DLL rule).

    A ``.vst3`` file is returned as it is. A bundle, a directory named ``<name>.vst3``, resolves to its inner file
    ``Contents\\x86_64-win\\<name>.vst3`` when that exists, and one line to ``log`` (``sys.stderr``) says so. Anything else raises
    ``HostConfigError`` for ``instrument_path``. ``isfile`` and ``isdir`` are ``os.path``'s, so a test can pass a fake tree.
    """
    name = os.path.basename(path.rstrip("/\\"))
    if name.lower().endswith(VST3_SUFFIX):
        if isfile(path):
            return path
        inner = os.path.join(path, *VST3_INNER_DIRS, name)
        if isdir(path) and isfile(inner):
            _log(sys.stderr if log is None else log, f"AD-1378: instrument_path names the bundle {path}; loading {inner}")
            return inner
    raise HostConfigError("instrument_path", "not a VST3 file; name <bundle>\\Contents\\x86_64-win\\<name>.vst3")


def _config_parameters(value: object) -> dict[str, float]:
    if type(value) is not dict or len(value) > MAX_PARAMETERS:
        raise HostConfigError("parameters", f"must map at most {MAX_PARAMETERS} parameter names to their raw values")
    checked: dict[str, float] = {}
    for name, raw_value in value.items():
        if not name.strip():
            raise HostConfigError("parameters", "a parameter name cannot be empty")
        checked[name] = _config_real(raw_value, f"parameters.{name}", 0.0, 1.0)
    return checked


def _config_probe_hold(value: object, pitch_range: list[int], controls: dict[str, dict[str, Any]]) -> dict[str, Any]:
    hold = _config_object(value, "probe_hold", _PROBE_HOLD_KEYS)
    low, high = pitch_range
    pitch = hold.get("pitch", DEFAULT_PROBE_PITCH if low <= DEFAULT_PROBE_PITCH <= high else (low + high) // 2)
    if type(pitch) is not int or not low <= pitch <= high:
        raise HostConfigError("probe_hold.pitch", f"must be a whole number within pitch_range, from {low} to {high}")
    values = hold.get("values", {})
    if type(values) is not dict:
        raise HostConfigError("probe_hold.values", "must map control names to values")
    held: dict[str, float] = {}
    for name, level in values.items():
        if name not in controls:
            raise HostConfigError(f"probe_hold.values.{name}", "is not a control named in controls")
        held[name] = _config_real(level, f"probe_hold.values.{name}", 0.0, 1.0)
    return {"pitch": pitch, "values": held}


def _config_parameter_clash(parameters: dict[str, float], controls: dict[str, dict[str, Any]]) -> None:
    """D22: a parameter a curve writes cannot also be an override, because the curve's first value would replace it."""
    for control, form in controls.items():
        if "param" in form and form["param"] in parameters:
            raise HostConfigError(
                "parameters", f"{form['param']!r} is also the target of the control {control!r}, so its curve would overwrite the override",
            )


def _check_config(raw: dict[str, Any]) -> dict[str, Any]:
    for key in raw:
        if key not in _CONFIG_KEYS:
            raise HostConfigError(key, "is not a host.json v1 key")
    for key in ("v", "engine", "pitch_range"):
        if key not in raw:
            raise HostConfigError(key, "is required")
    if type(raw["v"]) is not int or raw["v"] != 1:
        raise HostConfigError("v", "must be 1")
    config: dict[str, Any] = {"v": 1, "engine": _config_text(raw["engine"], "engine")}
    if "instrument_path" in raw:
        path = _config_text(raw["instrument_path"], "instrument_path")
        config["instrument_path"] = resolve_instrument_path(path) if config["engine"] == PEDALBOARD_ENGINE else path
    if "instrument_state_path" in raw:
        state = raw["instrument_state_path"]
        config["instrument_state_path"] = None if state is None else _config_text(state, "instrument_state_path")
    config["parameters"] = _config_parameters(raw.get("parameters", {}))
    if "output" in raw:
        config["output"] = _config_output(raw["output"])
    config["pitch_range"] = _config_pitch_range(raw["pitch_range"])
    config["max_peak_dbfs"] = _config_real(raw.get("max_peak_dbfs", DEFAULT_MAX_PEAK_DBFS), "max_peak_dbfs", None, 0.0)
    click = _config_object(raw.get("click", {}), "click", ("level_dbfs",))
    config["click"] = {
        "level_dbfs": _config_real(click.get("level_dbfs", DEFAULT_CLICK_LEVEL_DBFS), "click.level_dbfs", None, 0.0),
    }
    config["control_rate_hz"] = _config_real(
        raw.get("control_rate_hz", DEFAULT_CONTROL_RATE_HZ), "control_rate_hz", *CONTROL_RATE_HZ_RANGE,
    )
    config["legato_overlap_s"] = _config_real(raw.get("legato_overlap_s", 0.0), "legato_overlap_s", 0.0, LEGATO_OVERLAP_MAX_S)
    config["controls"] = _config_controls(raw.get("controls", {}))
    config["probe_hold"] = _config_probe_hold(raw.get("probe_hold", {}), config["pitch_range"], config["controls"])
    _config_parameter_clash(config["parameters"], config["controls"])
    return config


def load_host_config(path: str | Path) -> dict[str, Any]:
    """``host.json`` v1, validated, with the defaults filled in (``max_peak_dbfs`` -6, ``click.level_dbfs`` -18,
    ``control_rate_hz`` 100, ``legato_overlap_s`` 0, no controls, no ``parameters``, and a ``probe_hold`` at A4, or at the
    middle of ``pitch_range`` when A4 is outside it).

    ``v``, ``engine`` and ``pitch_range`` are required. Each control is ``{"cc": 0-127}``, ``{"cc": 0-31, "lsb_cc": cc +
    32}`` (a 14-bit pair) or ``{"param": name}``. ``control_rate_hz`` runs 25 to 200 and ``legato_overlap_s`` 0 to 0.05.
    ``parameters`` maps at most 64 plug-in parameter names to a raw value from 0 to 1, and none may be a control's ``param``
    (D22). ``probe_hold`` is a ``pitch`` within ``pitch_range`` and ``values`` from 0 to 1 for controls named in ``controls``.
    ``output.sample_rate`` is ``null`` (the device's rate) or a whole number of at least 1. For the ``pedalboard`` engine the
    config's ``instrument_path`` is the VST3 file ``resolve_instrument_path`` found; the double's is not looked at. A key the
    worker does not know is refused, so a typo cannot fall back to a default. Raises ``HostConfigError`` naming the first bad
    key.
    """
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except OSError as exc:
        raise HostConfigError(None, f"cannot read {path}: {exc.strerror or type(exc).__name__}") from None
    except UnicodeDecodeError:
        raise HostConfigError(None, f"{path} is not UTF-8 text") from None
    try:
        loaded = json.loads(text, object_pairs_hook=_config_pairs, parse_constant=_config_constant)
    except json.JSONDecodeError as exc:
        raise HostConfigError(None, f"{path} is not valid JSON: {exc.msg} at line {exc.lineno} column {exc.colno}") from None
    except RecursionError:
        raise HostConfigError(None, f"{path} is nested too deeply") from None
    if type(loaded) is not dict:
        raise HostConfigError(None, f"{path} must hold one JSON object")
    return _check_config(loaded)


def setup_sha256(state_file_sha256: str | None, parameters: dict[str, float]) -> str | None:
    """D22: the hello's ``state_sha256``, which names the whole instrument setup. ``None`` when there is neither a state file nor
    an override. Otherwise the sha256 hex of the canonical JSON of ``{"state": <the state file's sha256 hex or null>,
    "parameters": {<the overrides>}}``: sorted keys at both levels, no spaces, ASCII only, each value a float."""
    if state_file_sha256 is None and not parameters:
        return None
    setup = {"state": state_file_sha256, "parameters": {name: float(value) for name, value in parameters.items()}}
    text = json.dumps(setup, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _bad(detail: str) -> EngineError:
    return EngineError("bad_request", detail)


def _real(value: object, what: str, low: float | None = None, high: float | None = None) -> float:
    number = _number(value)
    if number is None:
        raise _bad(f"{what} must be a finite number")
    if low is not None and number < low:
        raise _bad(f"{what} must be at least {low:g}")
    if high is not None and number > high:
        raise _bad(f"{what} must be at most {high:g}")
    return number


def _whole(value: object, what: str, low: int, high: int | None = None) -> int:
    if type(value) is not int:
        raise _bad(f"{what} must be a whole number")
    if value < low or (high is not None and value > high):
        raise _bad(f"{what} must be a whole number {_bounds(low, high)}")
    return value


def _shape(value: object, what: str, keys: Sequence[str]) -> dict[str, Any]:
    if type(value) is not dict:
        raise _bad(f"{what} must be an object")
    for key in keys:
        if key not in value:
            raise _bad(f"{what} needs {key}")
    for key in value:
        if key not in keys:
            raise _bad(f"{what} has an unknown field {key!r}")
    return value


def _note(value: object, index: int) -> dict[str, Any]:
    what = f"notes[{index}]"
    note = _shape(value, what, ("pitch", "start_s", "dur_s", "vel", "join"))
    duration = _real(note["dur_s"], f"{what}.dur_s", 0.0)
    if duration == 0.0:
        raise _bad(f"{what}.dur_s must be above 0")
    if type(note["join"]) is not bool:
        raise _bad(f"{what}.join must be true or false")
    return {
        "pitch": _whole(note["pitch"], f"{what}.pitch", 0, 127),
        "start_s": _real(note["start_s"], f"{what}.start_s", 0.0),
        "dur_s": duration,
        "vel": _whole(note["vel"], f"{what}.vel", 1, 127),
        "join": note["join"],
    }


def _curve(value: object, index: int) -> dict[str, Any]:
    what = f"curves[{index}]"
    curve = _shape(value, what, ("name", "interp", "points"))
    name, interp, points = curve["name"], curve["interp"], curve["points"]
    if type(name) is not str or not name:
        raise _bad(f"{what}.name must be non-empty text")
    if type(interp) is not str or interp not in CURVE_INTERPS:
        raise _bad(f"{what}.interp must be one of {', '.join(CURVE_INTERPS)}")
    if type(points) is not list or not 1 <= len(points) <= MAX_CURVE_POINTS:
        raise _bad(f"{what}.points must hold 1 to {MAX_CURVE_POINTS} points")
    checked: list[list[float]] = []
    previous = 0.0
    for position, point in enumerate(points):
        if type(point) is not list or len(point) != 2:
            raise _bad(f"{what}.points[{position}] must be [time_s, value]")
        at = _number(point[0])
        if at is None or at < previous:
            raise _bad(f"{what}.points[{position}] time must be a finite number, not before the point before it or 0")
        checked.append([at, _real(point[1], f"{what}.points[{position}] value", 0.0, 1.0)])
        previous = at
    return {"name": name, "interp": interp, "points": checked}


def _click(value: object) -> dict[str, Any] | None:
    if value is None:
        return None
    click = _shape(value, "click", ("bpm", "count_in", "beats", "beats_per_bar"))
    return {
        "bpm": _real(click["bpm"], "click.bpm", TEMPO_MIN, TEMPO_MAX),
        "count_in": _whole(click["count_in"], "click.count_in", 0, COUNT_IN_MAX),
        "beats": _whole(click["beats"], "click.beats", 1),
        "beats_per_bar": _whole(click["beats_per_bar"], "click.beats_per_bar", 1),
    }


def parse_phrase(value: object) -> dict[str, Any]:
    """The ``phrase`` of a ``play`` request, checked field by field with exact types (a bool is not a number) and
    returned in the same shape with every number a float or an int as the contract says. Raises ``EngineError``
    ``bad_request`` with a short detail. A curve's times are not bounded above: the phrase's total is the client's
    rule (the worker does not see a silent count-in), and ``expand_curves`` bounds the work."""
    phrase = _shape(value, "phrase", ("notes", "curves", "click", "tail_s"))
    notes, curves = phrase["notes"], phrase["curves"]
    if type(notes) is not list or not 1 <= len(notes) <= MAX_NOTES:
        raise _bad(f"phrase.notes must hold 1 to {MAX_NOTES} notes")
    if type(curves) is not list or len(curves) > MAX_CURVES:
        raise _bad(f"phrase.curves must be a list of at most {MAX_CURVES} curves")
    checked_curves = [_curve(item, index) for index, item in enumerate(curves)]
    names = [curve["name"] for curve in checked_curves]
    if len(set(names)) != len(names):
        raise _bad("phrase.curves names must be unique")
    if sum(len(curve["points"]) for curve in checked_curves) > MAX_PHRASE_CURVE_POINTS:
        raise _bad(f"phrase.curves hold at most {MAX_PHRASE_CURVE_POINTS} points in all")
    return {
        "notes": [_note(item, index) for index, item in enumerate(notes)],
        "curves": checked_curves,
        "click": _click(phrase["click"]),
        "tail_s": _real(phrase["tail_s"], "phrase.tail_s", 0.0),
    }


def _unique_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    decoded = dict(pairs)
    if len(decoded) != len(pairs):
        raise ValueError("a request repeats a key")
    return decoded


def _refuse_constant(name: str) -> Any:
    raise ValueError(f"a request holds {name}, which is not JSON")


def parse_request(raw: bytes) -> dict[str, Any]:
    """One request line as its JSON object. Raises ``ValueError`` for a line the worker cannot read (not ASCII, not
    one JSON object, no usable ``v`` or 32-hex ``id``, longer than ``MAX_LINE_BYTES``) and ``_WrongVersion`` for a
    ``v`` that is not 1."""
    if len(raw) > MAX_LINE_BYTES:
        raise ValueError(f"a request line is longer than {MAX_LINE_BYTES} bytes")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("a request line is not ASCII") from None
    try:
        loaded = json.loads(text.rstrip("\r\n"), object_pairs_hook=_unique_pairs, parse_constant=_refuse_constant)
    except RecursionError:
        raise ValueError("a request line is nested too deeply") from None
    if type(loaded) is not dict:
        raise ValueError("a request line is not a JSON object")
    if "v" not in loaded:
        raise ValueError("a request line has no v")
    if type(loaded["v"]) is not int or loaded["v"] != PROTOCOL_VERSION:
        raise _WrongVersion(f"request version is not {PROTOCOL_VERSION}")
    if type(loaded.get("id")) is not str or _ID.fullmatch(loaded["id"]) is None:
        raise ValueError("a request line has no 32-hex id")
    return loaded


def _encode(body: dict[str, Any]) -> bytes:
    return json.dumps(body, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode("ascii") + b"\n"


def _success(request_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {"v": PROTOCOL_VERSION, "id": request_id, "ok": True}
    body.update((key, value) for key, value in fields.items() if key not in body)
    return body


def _failure(request_id: str, code: str, detail: str) -> dict[str, Any]:
    if code not in ERROR_CODES:
        code, detail = "render_failed", f"{code}: {detail}"
    return {"v": PROTOCOL_VERSION, "id": request_id, "ok": False, "error": code, "detail": detail[:DETAIL_MAX_CHARS]}


def _fields(result: object, what: str) -> dict[str, Any]:
    if type(result) is not dict:
        raise EngineError("render_failed", f"the engine's {what} is not an object")
    return dict(result)


def _play_fields(result: object) -> dict[str, Any]:
    fields = _fields(result, "play result")
    peak = fields.get("peak_dbfs")
    if type(peak) in (int, float) and peak < PEAK_FLOOR_DBFS:
        fields["peak_dbfs"] = PEAK_FLOOR_DBFS
    return fields


def _log(log: IO[str], message: str) -> None:
    print(message, file=log, flush=True)


class _Job:
    """The one ``play`` or ``probe`` in flight: its request id and the event that stops it."""

    __slots__ = ("cancel", "request_id", "stoppable")

    def __init__(self, request_id: str, *, stoppable: bool) -> None:
        self.request_id = request_id
        self.stoppable = stoppable
        self.cancel = threading.Event()


class _Server:
    """One serving session: the reader (the caller's thread), at most one job thread and one writer thread.

    ``_state`` guards ``_job``, ``_closing``, ``_broken`` and the outbox. A reply is queued by ``_emit`` with ``_state``
    held, in the same critical section as the decision that produces it, so the order of the lines is the order of the
    decisions. Only the writer writes the protocol stream, and it never holds ``_state`` while it does, so a client that
    stops reading stalls the writer and nothing else.
    """

    def __init__(self, engine: Engine, stdout: IO[bytes], log: IO[str]) -> None:
        self._engine = engine
        self._stdout = stdout
        self._log = log
        self._state = threading.Condition()
        self._outbox: deque[bytes] = deque()
        self._writing = False  # the writer has taken a line off the outbox and has not finished writing it
        self._job: _Job | None = None
        self._thread: threading.Thread | None = None
        self._writer: threading.Thread | None = None
        self._closing = False
        self._broken = False  # the writer could not write: the client has gone
        self._over = False  # finish() has run: the writer ends once its queue is empty

    def run(self, stdin: IO[bytes]) -> int:
        writer = threading.Thread(target=self._write_loop, name="musichost-writer", daemon=True)
        try:
            writer.start()
        except RuntimeError as exc:
            _log(self._log, f"AD-1378: cannot start; the reply writer did not start: {exc}")
            return EXIT_CANNOT_START
        self._writer = writer
        while True:
            raw = stdin.readline(MAX_LINE_BYTES + 1)
            if not raw:
                return 0
            if self._client_gone():
                return 0
            try:
                request = parse_request(raw)
            except _WrongVersion as exc:
                _log(self._log, f"AD-1378: {exc}; exiting")
                return EXIT_BAD_VERSION
            except ValueError as exc:
                _log(self._log, f"AD-1378: unreadable request line; exiting: {exc}")
                return EXIT_UNREADABLE_LINE
            code = self._handle(request)
            if code is not None:
                return code

    def _client_gone(self) -> bool:
        """True when the writer could not write, or the client has left ``MAX_PENDING_REPLIES`` replies unread. The
        reader never waits for the client, so it ends the session here instead."""
        with self._state:
            if self._broken:
                self._closing = True
                return True
            if len(self._outbox) < MAX_PENDING_REPLIES:
                return False
            self._closing = True
        _log(self._log, "AD-1378: the client is not reading replies; exiting")
        return True

    def finish(self) -> None:
        """Ends the session: stops the job in flight and waits briefly for its thread, closes the engine, then gives
        the writer a short time to send what is queued. No job reply is queued once this has begun."""
        with self._state:
            self._closing = True
            job, thread = self._job, self._thread
            if job is not None:
                job.cancel.set()
            self._state.notify_all()
        if thread is not None:
            thread.join(STOP_JOIN_S)
            if thread.is_alive():
                _log(self._log, f"AD-1378: the engine did not stop within {STOP_JOIN_S:g} s; exiting anyway")
        try:
            self._engine.close()
        except Exception as exc:
            _log(self._log, f"AD-1378: the engine did not close cleanly: {type(exc).__name__}: {exc}")
        with self._state:  # after the engine, so a pipe nobody reads never delays releasing the device
            drained = self._state.wait_for(lambda: not self._outbox and not self._writing, STOP_JOIN_S)
            self._over = True
            self._state.notify_all()
        if not drained:
            _log(self._log, f"AD-1378: the client did not take every reply within {STOP_JOIN_S:g} s; exiting anyway")
        elif self._writer is not None:
            self._writer.join(STOP_JOIN_S)

    def _write_loop(self) -> None:
        while True:
            with self._state:
                self._writing = False
                self._state.notify_all()
                while not self._outbox:
                    if self._over:
                        return
                    self._state.wait()
                line = self._outbox.popleft()
                self._writing = True
            try:
                self._write_all(line)
            except (OSError, ValueError) as exc:  # the client has gone; a closed pipe ends the session, not the process
                with self._state:
                    self._broken = True
                    self._outbox.clear()
                    self._writing = False
                    self._state.notify_all()
                _log(self._log, f"AD-1378: cannot write a reply ({type(exc).__name__}); the session ends at the next request or end of input")
                return

    def _write_all(self, line: bytes) -> None:
        sent = 0
        while sent < len(line):
            written = self._stdout.write(line if sent == 0 else memoryview(line)[sent:])
            if written is None:  # a raw non-blocking pipe that cannot take a byte
                raise BlockingIOError("the protocol stream cannot take a byte now")
            if type(written) is not int or not 0 < written <= len(line) - sent:
                raise OSError(f"the protocol stream reported an impossible count: {written!r}")
            sent += written
        flush = getattr(self._stdout, "flush", None)
        if flush is not None:
            flush()

    def _emit(self, body: dict[str, Any]) -> None:
        """Queues a reply. The caller holds ``_state``: the decision behind the reply and its place in the outbox are
        one step. It encodes and appends, and never waits for anything."""
        if self._broken:
            return
        try:
            line = _encode(body)
        except (TypeError, ValueError) as exc:  # a value JSON cannot carry, a NaN for instance
            line = _encode(_failure(body["id"], "render_failed", f"the engine's reply could not be encoded: {exc}"))
        self._outbox.append(line)
        self._state.notify_all()

    def _reply(self, body: dict[str, Any]) -> None:
        with self._state:
            self._emit(body)

    def _handle(self, request: dict[str, Any]) -> int | None:
        request_id = request["id"]
        try:
            op = request.get("op")
            if type(op) is not str:
                raise _bad("op must be text")
            if op not in OPS:
                raise EngineError("unknown_op", f"unknown op {op!r}")
            for key in request:
                if key not in _REQUEST_ENVELOPE and key not in _OP_FIELDS[op]:
                    raise _bad(f"unknown request field {key!r}")
            for key in _OP_FIELDS[op]:
                if key not in request:
                    raise _bad(f"{op} needs {key}")
            return self._serve_op(request_id, op, request)
        except EngineError as exc:
            self._reply(_failure(request_id, exc.code, exc.detail))
        except Exception as exc:  # an engine bug must not end the session or reach stdout
            traceback.print_exc(file=self._log)
            self._reply(_failure(request_id, "render_failed", f"{type(exc).__name__}: {exc}"))
        return None

    def _serve_op(self, request_id: str, op: str, request: dict[str, Any]) -> int | None:
        if op == "hello":
            self._reply(_success(request_id, self._hello()))
        elif op == "health":
            with self._state:  # the state is read and the reply queued in one step: "idle" never goes out before the play's reply
                self._emit(_success(request_id, {"state": "idle" if self._job is None else "playing"}))
        elif op == "stop":
            target = request["target"]
            if type(target) is not str or _ID.fullmatch(target) is None:
                raise _bad("target must be the 32-hex id of a play")
            self._stop(request_id, target)
        elif op == "play":
            phrase = parse_phrase(request["phrase"])
            self._start_job(request_id, lambda cancel: _play_fields(self._engine.play(phrase, cancel)), stoppable=True)
        elif op == "probe":
            controls = request["controls"]
            if controls is not None and (
                type(controls) is not list or len(controls) > MAX_NAMES or any(type(name) is not str for name in controls)
            ):
                raise _bad(f"controls must be null or a list of at most {MAX_NAMES} names")
            probe = getattr(self._engine, "probe", None)
            work = None if probe is None else lambda cancel: _fields(probe(controls), "probe result")
            self._start_job(request_id, work, stoppable=False)
        else:
            return self._shutdown(request_id)
        return None

    def _hello(self) -> dict[str, Any]:
        fields = _fields(self._engine.describe(), "description")
        if type(fields.get("instrument")) is str:
            fields["instrument"] = fields["instrument"][:INSTRUMENT_MAX_CHARS]
        return fields

    def _start_job(
        self, request_id: str, work: Callable[[threading.Event], dict[str, Any]] | None, *, stoppable: bool
    ) -> None:
        """Decides and answers in one critical section: busy, then unsupported (``work`` is None), else starts the job.
        The job and its thread are kept only once the thread has started."""
        with self._state:
            if self._job is not None:
                self._emit(_failure(request_id, "busy", "a phrase is already playing"))
            elif work is None:
                self._emit(_failure(request_id, "unsupported", "this engine cannot probe its controls"))
            else:
                job = _Job(request_id, stoppable=stoppable)
                thread = threading.Thread(target=self._run_job, args=(job, work), name="musichost-job", daemon=True)
                try:
                    thread.start()
                except RuntimeError as exc:
                    self._emit(_failure(request_id, "render_failed", f"the job could not start: {exc}"))
                    return
                self._job, self._thread = job, thread

    def _run_job(self, job: _Job, work: Callable[[threading.Event], dict[str, Any]]) -> None:
        fields: dict[str, Any] = {}
        failure: tuple[str, str] | None = None
        try:
            fields = work(job.cancel)
        except EngineError as exc:
            failure = (exc.code, exc.detail)
        except Exception as exc:
            traceback.print_exc(file=self._log)
            failure = ("render_failed", f"{type(exc).__name__}: {exc}")
        with self._state:  # the release of the job and its reply are one step: a stop or shutdown is decided before or after both
            cancelled = job.cancel.is_set()
            self._job = None
            if not self._closing:
                if cancelled:
                    self._emit(_failure(job.request_id, "cancelled", "the phrase was stopped"))
                elif failure is not None:
                    self._emit(_failure(job.request_id, *failure))
                else:
                    self._emit(_success(job.request_id, fields))

    def _stop(self, request_id: str, target: str) -> None:
        with self._state:  # cancelling and acknowledging are one step: a phrase that completes after it answers cancelled
            job = self._job
            if job is not None and job.stoppable and job.request_id == target:
                job.cancel.set()
            self._emit(_success(request_id, {}))

    def _shutdown(self, request_id: str) -> int:
        with self._state:  # closing is set in the step that acknowledges: no job reply is queued after the acknowledgement
            self._closing = True
            if self._job is not None:
                self._job.cancel.set()
            self._emit(_success(request_id, {}))
        return 0


def serve(engine: Engine, stdin: IO[bytes], stdout: IO[bytes], log: IO[str]) -> int:
    """Reads requests from ``stdin`` until it ends, serving them with ``engine``; returns the exit code. The engine is
    closed on the way out. ``stdout`` receives protocol lines only; ``log`` is for the operator."""
    server = _Server(engine, stdout, log)
    try:
        return server.run(stdin)
    finally:
        server.finish()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="musichost_worker.py", description="The AD-1378 music-host worker.")
    parser.add_argument("--host-config", required=True, help="the operator's host.json (v1)")
    return parser


def main(
    argv: list[str] | None = None,
    *,
    engine_factory: Callable[[dict[str, Any]], Engine] | None = None,
) -> int:
    args = build_parser().parse_args(argv)
    protocol = getattr(sys.stdout.buffer, "raw", sys.stdout.buffer)  # unbuffered: a write stuck on a full pipe holds no buffer lock at exit
    log = sys.stderr
    sys.stdout = sys.stderr  # a library print can never reach the protocol pipe
    try:
        config = load_host_config(args.host_config)
    except HostConfigError as exc:
        _log(log, f"AD-1378: cannot start; host.json: {exc}")
        return EXIT_CANNOT_START
    name = config["engine"]
    factory = engine_factory or ENGINES.get(name)
    if factory is None:
        _log(log, f"AD-1378: cannot start; engine {name} is not available in this build")
        return EXIT_CANNOT_START
    try:
        engine = factory(config)
    except Exception as exc:  # a missing package, a plug-in that will not load: whatever the loader raised
        _log(log, f"AD-1378: cannot start; engine {name} did not load: {type(exc).__name__}: {exc}")
        return EXIT_CANNOT_START
    return serve(engine, sys.stdin.buffer, protocol, log)


if __name__ == "__main__":
    sys.exit(main())
