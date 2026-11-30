"""AD-1378 S0 — the performer layer: a take's intent and note marks become controller curves under versioned rules (D15).

Pure and standard library only, and deterministic: no clock, no randomness, times rounded to 1e-6 s and values
to 1e-4. ``perform`` shapes four controller curves and the legato joins and nothing else: it never changes a
pitch, an onset, a written duration, a velocity, the tempo, the note count or the click. Every curve value is a
normalised controller position from 0.0 to 1.0 and every time is in seconds from the phrase start, after the
count-in; the host's own control map decides what a position means.

The rules are the one constant ``RULES_V1``. Changing it means a new ``RULES_VERSION`` and ``RULES_ID``, a new
pinned ``RULES_SHA256`` and regenerated golden fixtures, in one commit that says why. ``Phrase.notes`` keep the
order the agent wrote them in; every time-ordered quantity here (the note a join looks at next, the phrase's first
onset and last note end) is taken over the notes sorted by ``(start_s, pitch, dur_s, velocity, marks)``, the marks being
the interpretation's, a total order that gives the same curves for any input order, and ``Performance.joins`` stays
indexed in the phrase's own order.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from itertools import pairwise
from types import MappingProxyType
from typing import Any

from probos.audio.expressive.phrase import Note, Phrase
from probos.skills.violin.intent import Intent, Interpretation

RULES_ID = "violin/builtin/1"
RULES_VERSION = 1
K_BOUNDS = (0.0, 2.0)
CONTROL_NAMES = ("bow_pressure", "expression", "vibrato_depth", "vibrato_rate")

# The mf level and the medium speed of RULES_V1: the positions the rule quantities scale away from.
_NEUTRAL_LEVEL = 0.56
_NEUTRAL_RATE = 0.50
_JOIN_TOLERANCE_S = 1e-6
_TIME_DIGITS = 6
_VALUE_DIGITS = 4
_INTERP = {"bow_pressure": "linear", "expression": "linear", "vibrato_depth": "linear", "vibrato_rate": "step"}

_Points = tuple[tuple[float, float], ...]


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    return value


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: _thaw(item) for key, item in value.items()}
    return value


# Normalised controller positions, 0.0 to 1.0: untuned starting points that the Captain's verdicts and solo
# practice will move through versioned changes. Each rule's ``k`` is its quantity (0.0 disables it).
RULES_V1: Mapping[str, Mapping[str, Any]] = _freeze(
    {
        "dynamic_level": {
            "k": 1.0,
            "levels": {"pp": 0.20, "p": 0.32, "mp": 0.44, "mf": 0.56, "f": 0.70, "ff": 0.84},
        },
        "phrase_shape": {
            "k": 1.0,
            "amounts": {"slight": 0.08, "moderate": 0.15, "strong": 0.25},
        },
        "note_envelope": {
            "k": 1.0,
            "articulations": {
                "detache": {"attack_s": 0.06, "attack_from": 0.70, "release_at": 0.85, "release_to": 0.85},
                "legato": {"attack_s": 0.0, "attack_from": 1.0, "release_at": 1.0, "release_to": 1.0},
                "staccato": {"attack_s": 0.02, "attack_from": 0.60, "release_at": 0.30, "release_to": 0.35},
                "marcato": {"attack_s": 0.03, "attack_from": 1.0, "release_at": 0.40, "release_to": 0.70},
            },
        },
        "accent": {"k": 1.0, "boost": 0.12},
        "bow_coupling": {
            "k": 1.0,
            "bows": {"light": 0.35, "normal": 0.50, "firm": 0.65},
            "coupling": 0.30,
        },
        "vibrato_onset": {
            "k": 1.0,
            "widths": {"narrow": 0.25, "medium": 0.45, "wide": 0.65},
            "long_note_s": 0.50,
            "delay_s": 0.20,
            "ramp_s": 0.35,
        },
        "vibrato_rate": {
            "k": 1.0,
            "speeds": {"slow": 0.30, "medium": 0.50, "fast": 0.70},
        },
    }
)


def _plain(value: object) -> object:
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


def canonical_json(obj: Any) -> bytes:
    """``obj`` as canonical JSON: sorted keys, no spaces, ASCII only. NaN and infinity are a ``ValueError``."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False, default=_plain)
    return text.encode("ascii")


RULES_SHA256 = hashlib.sha256(canonical_json(RULES_V1)).hexdigest()


@dataclass(frozen=True)
class Curve:
    """One controller curve: ``(time_s, value)`` breakpoints in time order; ``interp`` is ``linear`` or ``step``."""

    name: str
    interp: str
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Performance:
    """What ``perform`` decided: the curves (sorted by name), one join flag per note in the phrase's own order, the
    controls it dropped, and the rules it used (``rules_sha256`` is of the table as resolved, overrides included)."""

    curves: tuple[Curve, ...]
    joins: tuple[bool, ...]
    dropped_controls: tuple[str, ...]
    rules_id: str
    rules_sha256: str
    overrides: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class _Frame:
    phrase: Phrase
    intent: Intent
    marks: tuple[tuple[str, ...], ...]
    order: tuple[int, ...]
    joins: tuple[bool, ...]
    rules: Mapping[str, Any]
    base: float
    amount: float
    first_onset: float
    last_end: float


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


def _point(time_s: float, value: float) -> tuple[float, float]:
    return (float(round(time_s, _TIME_DIGITS)), float(round(_clamp(value), _VALUE_DIGITS)))


def _own(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    # One note's own points: points at one time collapse, and the later one wins.
    return list(dict(points).items())


def _assemble(per_note: list[list[tuple[float, float]]]) -> _Points:
    points = sorted((point for note in per_note for point in note), key=lambda point: point[0])
    if points[0][0] > 0.0:
        points.insert(0, (0.0, points[0][1]))
    return tuple(points)


def _scaled(k: float, x: float) -> float:
    return 1.0 - k * (1.0 - x)


def _checked_overrides(
    rules: Mapping[str, Any], overrides: Mapping[str, float] | None
) -> tuple[tuple[str, float], ...]:
    low, high = K_BOUNDS
    chosen: dict[str, float] = {}
    for name, k in (overrides or {}).items():
        if name not in rules:
            raise ValueError(f"override names {name!r}, which is not a rule; the rules are {', '.join(sorted(rules))}")
        if not ((type(k) is int or type(k) is float) and low <= k <= high):
            raise ValueError(f"override {name!r}: k must be a number from {low:g} to {high:g}, not {k!r}")
        chosen[name] = float(k)
    return tuple(sorted(chosen.items()))


def _joins(
    notes: tuple[Note, ...], marks: tuple[tuple[str, ...], ...], order: tuple[int, ...], articulation: str
) -> tuple[bool, ...]:
    """Which notes are joined to the next one in time.

    A pair is joined only if the notes touch, the articulation is ``legato``, the next note has no ``accent`` and the
    pitches differ: a same-pitch legato pair is re-bowed, not slurred, because MIDI matches a note-off by pitch and
    channel only, so a second same-pitch note-on before the first note-off cannot be told apart from it.
    """
    joins = [False] * len(notes)
    if articulation == "legato":
        for here, there in pairwise(order):
            gap = notes[here].start_s + notes[here].dur_s - notes[there].start_s
            joins[here] = (
                abs(gap) < _JOIN_TOLERANCE_S
                and "accent" not in marks[there]
                and notes[here].pitch != notes[there].pitch
            )
    return tuple(joins)


def _target(frame: _Frame, time_s: float) -> float:
    """The expression target ``T(t)``: the dynamic level plus the phrase shape's offset at ``time_s``."""
    shape = frame.intent.shape
    span = frame.last_end - frame.first_onset
    offset = 0.0
    if span > 0.0 and shape != "steady":
        fraction = _clamp((time_s - frame.first_onset) / span)
        if shape == "crescendo":
            offset = frame.amount * (fraction - 0.5)
        elif shape == "diminuendo":
            offset = frame.amount * (0.5 - fraction)
        elif shape == "swell":
            offset = frame.amount / 2.0 * (1.0 - abs(2.0 * fraction - 1.0))
    return _clamp(frame.base + offset)


def _next_onset(frame: _Frame, position: int) -> float | None:
    """The earliest onset strictly after the note at ``position``'s own, among the notes that follow it in time."""
    onset = frame.phrase.notes[frame.order[position]].start_s
    later = (frame.phrase.notes[index].start_s for index in frame.order[position + 1 :])
    return min((start for start in later if start > onset), default=None)


def _cut(time_s: float, limit: float | None) -> float:
    """A point's time in raw seconds, cut at the next distinct onset (``limit``; ``None`` means no limit).

    The latest-starting note owns every curve from its onset: cutting before rounding makes the cut note's last point
    and the next note's first point round alike, so the next note's own point stays the last one at that time.
    """
    return time_s if limit is None else min(time_s, limit)


def _cut_end(frame: _Frame, position: int, note: Note) -> float:
    return _cut(note.start_s + note.dur_s, _next_onset(frame, position))


def _expression(frame: _Frame) -> _Points:
    rule = frame.rules["note_envelope"]
    envelope = rule["articulations"][frame.intent.articulation]
    accent = frame.rules["accent"]
    per_note = []
    for position, index in enumerate(frame.order):
        note = frame.phrase.notes[index]
        onset = note.start_s
        limit = _next_onset(frame, position)
        end = _cut(onset + note.dur_s, limit)
        attack_from = envelope["attack_from"]
        release_at = envelope["release_at"]
        release_to = envelope["release_to"]
        if "tenuto" in frame.marks[index]:
            release_at = release_to = 1.0
        # A joined pair is one bow: nothing dips at the instant it is joined.
        if position > 0 and frame.joins[frame.order[position - 1]]:
            attack_from = 1.0
        if frame.joins[index]:
            release_to = 1.0
        boost = accent["k"] * accent["boost"] if "accent" in frame.marks[index] else 0.0
        attack_end = _cut(onset + envelope["attack_s"], limit)
        release_start = _cut(onset + release_at * note.dur_s, limit)
        per_note.append(
            _own(
                [
                    _point(onset, _target(frame, onset) * _scaled(rule["k"], attack_from) + boost),
                    _point(attack_end, _target(frame, attack_end) + boost),
                    _point(release_start, _target(frame, release_start)),
                    _point(end, _target(frame, end) * _scaled(rule["k"], release_to)),
                ]
            )
        )
    return _assemble(per_note)


def _bow_pressure(frame: _Frame) -> _Points:
    rule = frame.rules["bow_coupling"]
    bow = rule["bows"][frame.intent.bow]
    swing = rule["k"] * rule["coupling"]
    per_note = []
    for position, index in enumerate(frame.order):
        note = frame.phrase.notes[index]
        onset = note.start_s
        end = _cut_end(frame, position, note)
        per_note.append(
            _own(
                [
                    _point(onset, bow + swing * (_target(frame, onset) - _NEUTRAL_LEVEL)),
                    _point(end, bow + swing * (_target(frame, end) - _NEUTRAL_LEVEL)),
                ]
            )
        )
    return _assemble(per_note)


def _vibrates(marks: tuple[str, ...], dur_s: float, mode: str, long_note_s: float) -> bool:
    if mode == "none" or "no_vibrato" in marks:
        return False
    return mode == "all" or "vibrato" in marks or (mode == "long_notes" and dur_s >= long_note_s)


def _vibrato_depth(frame: _Frame) -> _Points:
    rule = frame.rules["vibrato_onset"]
    intent = frame.intent
    width = _clamp(rule["k"] * rule["widths"][intent.vibrato_width])
    per_note = []
    for position, index in enumerate(frame.order):
        note = frame.phrase.notes[index]
        onset = note.start_s
        if not _vibrates(frame.marks[index], note.dur_s, intent.vibrato, rule["long_note_s"]):
            per_note.append([_point(onset, 0.0)])
            continue
        end = _cut_end(frame, position, note)
        ramp_start = onset + rule["delay_s"]
        ramp_end = ramp_start + rule["ramp_s"]
        # A note that ends inside the delay or the ramp is clipped there: the ramp's value at its end.
        if end <= ramp_start:
            raw = [(onset, 0.0), (end, 0.0)]
        elif end < ramp_end:
            raw = [(onset, 0.0), (ramp_start, 0.0), (end, width * (end - ramp_start) / rule["ramp_s"])]
        else:
            raw = [(onset, 0.0), (ramp_start, 0.0), (ramp_end, width), (end, width)]
        per_note.append(_own([_point(time_s, value) for time_s, value in raw]))
    return _assemble(per_note)


def _vibrato_rate(frame: _Frame) -> _Points:
    rule = frame.rules["vibrato_rate"]
    speed = rule["speeds"][frame.intent.vibrato_speed]
    return (_point(0.0, _NEUTRAL_RATE + rule["k"] * (speed - _NEUTRAL_RATE)),)


_BUILDERS = {
    "bow_pressure": _bow_pressure,
    "expression": _expression,
    "vibrato_depth": _vibrato_depth,
    "vibrato_rate": _vibrato_rate,
}


def perform(
    phrase: Phrase,
    interpretation: Interpretation,
    *,
    controls: Collection[str],
    rules: Mapping[str, Any] = RULES_V1,
    overrides: Mapping[str, float] | None = None,
) -> Performance:
    """The curves and joins that perform ``phrase`` as ``interpretation`` asks, on a host that names ``controls``.

    ``interpretation.marks`` holds one entry per note, in the phrase's own note order; any other count is a
    ``ValueError``. A curve for a control the host does not name is dropped and listed in ``dropped_controls``.
    ``overrides`` maps a rule name to its quantity ``k`` (1.0 is the table's own value, 0.0 disables the rule); a name
    the table does not hold, or a ``k`` outside ``K_BOUNDS``, is a ``ValueError``. ``rules_sha256`` hashes the table
    as resolved, base plus overrides; ``rules_id`` names the built-in table the call started from.
    """
    notes = phrase.notes
    if not notes:
        raise ValueError("a phrase needs at least one note")
    marks = interpretation.marks
    if len(marks) != len(notes):
        raise ValueError(f"the interpretation holds marks for {len(marks)} notes, and the phrase has {len(notes)}")
    chosen = _checked_overrides(rules, overrides)
    resolved = _thaw(rules)
    for name, k in chosen:
        resolved[name]["k"] = k
    # A total order: notes tied on onset and pitch fall back to length, velocity and marks, never to input order.
    order = tuple(
        sorted(
            range(len(notes)),
            key=lambda index: (
                notes[index].start_s,
                notes[index].pitch,
                notes[index].dur_s,
                notes[index].velocity,
                marks[index],
            ),
        )
    )
    intent = interpretation.intent
    level = resolved["dynamic_level"]
    shape = resolved["phrase_shape"]
    last = notes[order[-1]]
    frame = _Frame(
        phrase=phrase,
        intent=intent,
        marks=marks,
        order=order,
        joins=_joins(notes, marks, order, intent.articulation),
        rules=resolved,
        base=_clamp(_NEUTRAL_LEVEL + level["k"] * (level["levels"][intent.dynamics] - _NEUTRAL_LEVEL)),
        amount=shape["k"] * shape["amounts"][intent.shape_amount],
        first_onset=notes[order[0]].start_s,
        last_end=last.start_s + last.dur_s,
    )
    return Performance(
        curves=tuple(Curve(name, _INTERP[name], _BUILDERS[name](frame)) for name in CONTROL_NAMES if name in controls),
        joins=frame.joins,
        dropped_controls=tuple(name for name in CONTROL_NAMES if name not in controls),
        rules_id=RULES_ID,
        rules_sha256=hashlib.sha256(canonical_json(resolved)).hexdigest(),
        overrides=chosen,
    )


def curve_sha256(curve: Curve) -> str:
    """The sha256 hex of a curve's points in canonical JSON: all the take record keeps of the points (section 9)."""
    return hashlib.sha256(canonical_json(curve.points)).hexdigest()


def summarise(performance: Performance) -> dict[str, Any]:
    """The take record's ``performer`` block (section 9): the rules, the overrides and one summary per curve."""
    curves: dict[str, Any] = {}
    for curve in performance.curves:
        values = [value for _, value in curve.points]
        curves[curve.name] = {
            "interp": curve.interp,
            "points": len(curve.points),
            "min": min(values),
            "max": max(values),
            "sha256": curve_sha256(curve),
        }
    return {
        "rules": performance.rules_id,
        "rules_version": RULES_VERSION,
        "rules_sha256": performance.rules_sha256,
        "overrides": dict(performance.overrides),
        "joins": sum(performance.joins),
        "dropped_controls": list(performance.dropped_controls),
        "curves": curves,
    }
