"""AD-1378 S0 — the note-event model: an agent's phrase, validated and put on the clock.

Pure and standard library only. The agent writes in beats. ``validate_phrase`` refuses a bad phrase with one
plain sentence, or returns a frozen ``Phrase`` holding the beats form (what the record keeps) and the same
notes in seconds (what the performer and the worker use).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from types import MappingProxyType

TEMPO_MIN = 30
TEMPO_MAX = 240
MAX_NOTES = 256
MAX_NOTE_BEATS = 32
MAX_MARKS = 3
TAIL_S = 1.0
COUNT_IN_MAX = 8

# The declared parameters: anything else is refused, whatever its name.
PHRASE_KEYS = ("tempo_bpm", "key", "time_signature", "count_in_beats", "click", "title", "notes", "intent")
NOTE_KEYS = ("pitch", "beat", "beats", "velocity", "marks")
NOTE_MARKS = ("accent", "tenuto", "vibrato", "no_vibrato")

# The worker's own words for the same two failures: a value of the right kind beyond its limit is
# ``out_of_range``; anything else (a wrong kind, an unknown key or choice, a repeat) is ``bad_request``.
PROBLEM_CODES = ("bad_request", "out_of_range")

INTENT_CHOICES: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "dynamics": ("pp", "p", "mp", "mf", "f", "ff"),
        "shape": ("steady", "crescendo", "diminuendo", "swell"),
        "shape_amount": ("slight", "moderate", "strong"),
        "articulation": ("legato", "detache", "staccato", "marcato"),
        "vibrato": ("none", "long_notes", "all"),
        "vibrato_width": ("narrow", "medium", "wide"),
        "vibrato_speed": ("slow", "medium", "fast"),
        "bow": ("light", "normal", "firm"),
    }
)

_DEFAULT_VELOCITY = 80
_DEFAULT_COUNT_IN = 4
_DEFAULT_TIME_SIGNATURE = "4/4"
_KEY_MAX_CHARS = 24
_TITLE_MAX_CHARS = 80
_BAR_MAX_BEATS = 12
_ECHO_MAX_CHARS = 40

_PITCH_NAME = re.compile(r"[A-G](#|b)?(-1|[0-9])")
_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACCIDENTAL = {"#": 1, "b": -1}
_TIME_SIGNATURE = re.compile(r"([1-9][0-9]?)/(2|4|8)")


@dataclass(frozen=True)
class Intent:
    """What the agent asks of the performer, in a closed vocabulary (D18), with every default filled."""

    dynamics: str = "mf"
    shape: str = "steady"
    shape_amount: str = "moderate"
    articulation: str = "detache"
    vibrato: str = "long_notes"
    vibrato_width: str = "medium"
    vibrato_speed: str = "medium"
    bow: str = "normal"


INTENT_DEFAULTS: Mapping[str, str] = MappingProxyType(asdict(Intent()))


@dataclass(frozen=True)
class Note:
    """One validated note: the beats form the record keeps, and the same note in seconds.

    ``start_s`` and ``dur_s`` are measured from the phrase start, after the count-in.
    """

    pitch: int
    beat: float
    beats: float
    velocity: int
    marks: tuple[str, ...]
    start_s: float
    dur_s: float


@dataclass(frozen=True)
class Phrase:
    """A validated phrase: the beats form, the normalised intent and the clock.

    ``notes`` keep the order the agent wrote them in. ``total_s`` is the count-in, the phrase and ``TAIL_S``.
    """

    tempo_bpm: float
    key: str
    time_signature: str
    count_in_beats: int
    click: bool
    title: str | None
    notes: tuple[Note, ...]
    intent: Intent
    count_in_s: float
    phrase_s: float
    total_s: float


@dataclass(frozen=True)
class PhraseProblem:
    """The first problem found in a phrase: a closed ``code`` and one plain sentence."""

    code: str
    message: str

    def __post_init__(self) -> None:
        if self.code not in PROBLEM_CODES:
            raise ValueError(f"unknown phrase problem code {self.code!r}")


class _Refusal(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _bad(message: str) -> _Refusal:
    return _Refusal("bad_request", message)


def _beyond(message: str) -> _Refusal:
    return _Refusal("out_of_range", message)


def _quoted(value: object) -> str:
    """Echo a refused string briefly and on one line; anything else is named by its type."""
    text = repr(value) if type(value) is str else type(value).__name__
    return text if len(text) <= _ECHO_MAX_CHARS else text[: _ECHO_MAX_CHARS - 3] + "..."


def _list(names: Sequence[str]) -> str:
    return ", ".join(names)


def _bounds(low: float, high: float | None, low_open: bool) -> str:
    if high is None:
        return f"of {low:g} or more"
    if low_open:
        return f"more than {low:g} and at most {high:g}"
    return f"from {low:g} to {high:g}"


def _name_number(name: str) -> int | None:
    match = _PITCH_NAME.fullmatch(name)
    if match is None:
        return None
    accidental = _ACCIDENTAL.get(match.group(1), 0)
    return (int(match.group(2)) + 1) * 12 + _SEMITONE[name[0]] + accidental


def pitch_number(value: object) -> int | None:
    """A MIDI pitch from an int 0 to 127 or a name (``C4`` is 60, ``A4`` 69, ``Bb3`` 58); ``None`` for anything else."""
    if type(value) is int:
        number: int | None = value
    elif type(value) is str:
        number = _name_number(value)
    else:
        return None
    if number is None or not 0 <= number <= 127:
        return None
    return number


def _required(mapping: dict[object, object], name: str, where: str = "") -> object:
    if name not in mapping:
        raise _bad(f"{where + ': ' if where else ''}{name} is required")
    return mapping[name]


def _refuse_unknown(mapping: dict[object, object], allowed: Sequence[str], what: str, where: str = "") -> None:
    for key in mapping:
        if key not in allowed:
            raise _bad(f"{where + ': ' if where else ''}unknown {what} {_quoted(key)}; the {what}s are {_list(allowed)}")


def _number(value: object, label: str, low: float, high: float | None = None, *, low_open: bool = False) -> float:
    """A finite int or float within its bounds, as a float. A bool is not a number."""
    said = f"{label} must be a number {_bounds(low, high, low_open)}"
    if type(value) is not int and type(value) is not float:
        raise _bad(said)
    if type(value) is float and not math.isfinite(value):
        raise _bad(said)
    if value < low or (low_open and value == low) or (high is not None and value > high):
        raise _beyond(said)
    try:
        return float(value) + 0.0
    except OverflowError:
        raise _beyond(said) from None


def _whole(value: object, label: str, low: int, high: int) -> int:
    said = f"{label} must be a whole number from {low} to {high}"
    if type(value) is not int:
        raise _bad(said)
    if not low <= value <= high:
        raise _beyond(said)
    return value


def _text(value: object, label: str, limit: int) -> str:
    said = f"{label} must be text of at most {limit} characters"
    if type(value) is not str:
        raise _bad(said)
    if len(value) > limit:
        raise _beyond(said)
    return value


def _time_signature(value: object) -> str:
    said = f"time_signature must look like 4/4: 1 to {_BAR_MAX_BEATS} beats over 2, 4 or 8"
    if type(value) is not str:
        raise _bad(said)
    match = _TIME_SIGNATURE.fullmatch(value)
    if match is None:
        raise _bad(said)
    if int(match.group(1)) > _BAR_MAX_BEATS:
        raise _beyond(said)
    return value


def _pitch(value: object, where: str, low: int, high: int) -> int:
    number = pitch_number(value)
    if number is None:
        if type(value) is int or (type(value) is str and _PITCH_NAME.fullmatch(value)):
            raise _beyond(f"{where}: pitch must be from 0 to 127 (C-1 to G9)")
        raise _bad(f"{where}: pitch must be a whole number 0 to 127 or a name such as C4, F#3 or Bb3")
    shown = f"{value} ({number})" if type(value) is str else str(number)
    if number < low:
        raise _beyond(f"{where}: pitch {shown} is below this instrument's range ({low} to {high})")
    if number > high:
        raise _beyond(f"{where}: pitch {shown} is above this instrument's range ({low} to {high})")
    return number


def _marks(value: object, where: str) -> tuple[str, ...]:
    said = f"{where}: marks must be a list of at most {MAX_MARKS} from {_list(NOTE_MARKS)}"
    if type(value) is not list:
        raise _bad(said)
    if len(value) > MAX_MARKS:
        raise _beyond(said)
    for mark in value:
        if type(mark) is not str or mark not in NOTE_MARKS:
            raise _bad(f"{where}: unknown mark {_quoted(mark)}; the marks are {_list(NOTE_MARKS)}")
    if len(set(value)) != len(value):
        raise _bad(f"{where}: marks must not repeat")
    if "vibrato" in value and "no_vibrato" in value:
        raise _bad(f"{where}: vibrato and no_vibrato cannot both be marked")
    return tuple(value)


def _note(item: object, number: int, low: int, high: int, tempo: float) -> Note:
    where = f"note {number}"
    if type(item) is not dict:
        raise _bad(f"{where} must be an object with the keys {_list(NOTE_KEYS)}")
    _refuse_unknown(item, NOTE_KEYS, "key", where)
    pitch = _pitch(_required(item, "pitch", where), where, low, high)
    beat = _number(_required(item, "beat", where), f"{where}: beat", 0.0)
    beats = _number(_required(item, "beats", where), f"{where}: beats", 0.0, MAX_NOTE_BEATS, low_open=True)
    velocity = _whole(item.get("velocity", _DEFAULT_VELOCITY), f"{where}: velocity", 1, 127)
    marks = _marks(item.get("marks", []), where)
    start_s = beat * 60.0 / tempo
    dur_s = beats * 60.0 / tempo
    if not dur_s > 0.0:
        raise _beyond(f"{where}: beats is too small to play at {tempo:g} bpm")
    return Note(pitch, beat, beats, velocity, marks, start_s, dur_s)


def _notes(value: object, low: int, high: int, tempo: float) -> tuple[Note, ...]:
    said = f"notes must be a list of 1 to {MAX_NOTES} notes"
    if type(value) is not list:
        raise _bad(said)
    if not 1 <= len(value) <= MAX_NOTES:
        raise _beyond(said)
    return tuple(_note(item, number, low, high, tempo) for number, item in enumerate(value, start=1))


def _intent(value: object) -> Intent:
    if type(value) is not dict:
        raise _bad(f"intent must be an object with the keys {_list(INTENT_CHOICES)}")
    chosen = dict(INTENT_DEFAULTS)
    for key, choice in value.items():
        if type(key) is not str or key not in INTENT_CHOICES:
            raise _bad(f"intent: unknown key {_quoted(key)}; the keys are {_list(INTENT_CHOICES)}")
        allowed = INTENT_CHOICES[key]
        if type(choice) is not str or choice not in allowed:
            raise _bad(f"intent {key} must be one of {_list(allowed)}, not {_quoted(choice)}")
        chosen[key] = choice
    return Intent(**chosen)


def _build(raw: object, low: int, high: int, max_seconds: float) -> Phrase:
    if type(raw) is not dict:
        raise _bad(f"the phrase must be an object with the parameters {_list(PHRASE_KEYS)}")
    _refuse_unknown(raw, PHRASE_KEYS, "parameter")
    tempo = _number(_required(raw, "tempo_bpm"), "tempo_bpm", TEMPO_MIN, TEMPO_MAX)
    key = _text(_required(raw, "key"), "key", _KEY_MAX_CHARS)
    time_signature = _time_signature(raw.get("time_signature", _DEFAULT_TIME_SIGNATURE))
    count_in = _whole(raw.get("count_in_beats", _DEFAULT_COUNT_IN), "count_in_beats", 0, COUNT_IN_MAX)
    click = raw.get("click", True)
    if type(click) is not bool:
        raise _bad("click must be true or false")
    title = _text(raw["title"], "title", _TITLE_MAX_CHARS) if "title" in raw else None
    notes = _notes(_required(raw, "notes"), low, high, tempo)
    intent = _intent(raw["intent"]) if "intent" in raw else Intent()
    count_in_s = count_in * 60.0 / tempo
    phrase_s = max(note.beat + note.beats for note in notes) * 60.0 / tempo
    total_s = count_in_s + phrase_s + TAIL_S
    if not (math.isfinite(total_s) and total_s <= max_seconds):
        raise _beyond(f"the phrase would run {total_s:.1f} seconds with its count-in and tail, over the {max_seconds:g} second limit")
    return Phrase(tempo, key, time_signature, count_in, click, title, notes, intent, count_in_s, phrase_s, total_s)


def validate_phrase(raw: object, *, pitch_range: Sequence[int], max_seconds: float) -> Phrase | PhraseProblem:
    """Validate an agent's phrase against the instrument's ``pitch_range`` and the ``max_seconds`` cap.

    Returns the ``Phrase``, or a ``PhraseProblem`` naming the first problem; never raises for any ``raw``.
    Types are exact (a bool is not a number, a subclass is not a string) and every number must be finite.
    """
    low, high = pitch_range
    try:
        return _build(raw, low, high, max_seconds)
    except _Refusal as refusal:
        return PhraseProblem(refusal.code, refusal.message)
