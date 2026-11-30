"""AD-1378 S0 — the violin skill's intent: what Ezri asks of the performer, in a closed vocabulary (D18), and note marks.

Pure and standard library only, apart from the faculty's phrase model. ``read_take_request`` splits the tool's input into
the faculty's ``Phrase`` and this skill's ``Interpretation``. The faculty judges the phrase first, so a problem in the
tempo, the notes or the length is reported before a problem in the marks or the intent. Each problem is the same one
sentence, with the same closed code, that the request read as one piece carried before the two were split.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from types import MappingProxyType
from typing import Any, cast

from probos.audio.expressive.phrase import Phrase, PhraseProblem, validate_phrase

MAX_MARKS = 3
NOTE_MARKS = ("accent", "tenuto", "vibrato", "no_vibrato")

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

_INTENT_KEY = "intent"
_MARKS_KEY = "marks"
_ECHO_MAX_CHARS = 40  # the faculty's own limit, so a refused value is echoed alike in both layers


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
class Interpretation:
    """What this skill adds to a phrase: the intent, and one tuple of marks per note in the phrase's own note order."""

    intent: Intent
    marks: tuple[tuple[str, ...], ...]


def _bad(message: str) -> PhraseProblem:
    return PhraseProblem("bad_request", message)


def _quoted(value: object) -> str:
    """Echo a refused string briefly and on one line; anything else is named by its type."""
    text = repr(value) if type(value) is str else type(value).__name__
    return text if len(text) <= _ECHO_MAX_CHARS else text[: _ECHO_MAX_CHARS - 3] + "..."


def _list(names: Iterable[str]) -> str:
    return ", ".join(names)


def _marks(value: object, where: str) -> tuple[str, ...] | PhraseProblem:
    said = f"{where}: marks must be a list of at most {MAX_MARKS} from {_list(NOTE_MARKS)}"
    if type(value) is not list:
        return _bad(said)
    if len(value) > MAX_MARKS:
        return PhraseProblem("out_of_range", said)
    for mark in value:
        if type(mark) is not str or mark not in NOTE_MARKS:
            return _bad(f"{where}: unknown mark {_quoted(mark)}; the marks are {_list(NOTE_MARKS)}")
    if len(set(value)) != len(value):
        return _bad(f"{where}: marks must not repeat")
    if "vibrato" in value and "no_vibrato" in value:
        return _bad(f"{where}: vibrato and no_vibrato cannot both be marked")
    return tuple(value)


def _intent(value: object) -> Intent | PhraseProblem:
    if type(value) is not dict:
        return _bad(f"intent must be an object with the keys {_list(INTENT_CHOICES)}")
    chosen = dict(INTENT_DEFAULTS)
    for key, choice in value.items():
        if type(key) is not str or key not in INTENT_CHOICES:
            return _bad(f"intent: unknown key {_quoted(key)}; the keys are {_list(INTENT_CHOICES)}")
        allowed = INTENT_CHOICES[key]
        if type(choice) is not str or choice not in allowed:
            return _bad(f"intent {key} must be one of {_list(allowed)}, not {_quoted(choice)}")
        chosen[key] = choice
    return Intent(**chosen)


def read_take_request(
    raw: object, *, pitch_range: Sequence[int], max_seconds: float
) -> tuple[Phrase, Interpretation] | PhraseProblem:
    """Split a take request into the faculty's ``Phrase`` and this skill's ``Interpretation``, or name its first problem.

    The faculty reads the phrase first, and is told that ``intent`` and each note's ``marks`` are this skill's own keys,
    so its sentences list them among the keys a request may carry. Only when the faculty accepts does this module read
    the marks (one entry per note, in note order, then the intent), with every default filled. Never raises for any
    ``raw``. A faculty problem is always reported before a skill problem.
    """
    phrase = validate_phrase(
        raw,
        pitch_range=pitch_range,
        max_seconds=max_seconds,
        caller_parameters=(_INTENT_KEY,),
        caller_note_keys=(_MARKS_KEY,),
    )
    if isinstance(phrase, PhraseProblem):
        return phrase
    request = cast(dict[str, Any], raw)  # the faculty accepted it: an object holding a list of objects
    marks: list[tuple[str, ...]] = []
    for number, note in enumerate(request["notes"], start=1):
        chosen = _marks(note.get(_MARKS_KEY, []), f"note {number}")
        if isinstance(chosen, PhraseProblem):
            return chosen
        marks.append(chosen)
    intent = _intent(request[_INTENT_KEY]) if _INTENT_KEY in request else Intent()
    if isinstance(intent, PhraseProblem):
        return intent
    return phrase, Interpretation(intent, tuple(marks))
