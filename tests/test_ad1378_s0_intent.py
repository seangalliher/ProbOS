"""AD-1378 S0 (M3b): the violin skill's intent and note marks, and ``read_take_request``, which splits a take request into the
faculty's ``Phrase`` and the skill's ``Interpretation``. Pure; no hardware.

The intent and marks tests were the phrase tests of M1; each says what it said there, now through ``read_take_request``.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import sys
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

import probos.skills.violin.intent as intent_module
from probos.audio.expressive.phrase import PHRASE_KEYS, PROBLEM_CODES, Phrase, PhraseProblem, validate_phrase
from probos.skills.violin.intent import (
    INTENT_CHOICES,
    INTENT_DEFAULTS,
    MAX_MARKS,
    NOTE_MARKS,
    Intent,
    Interpretation,
    read_take_request,
)

PITCH_RANGE = (55, 100)
MAX_SECONDS = 120.0
NOTE = MappingProxyType({"pitch": "D4", "beat": 0, "beats": 1})
INTENT_KEYS = "dynamics, shape, shape_amount, articulation, vibrato, vibrato_width, vibrato_speed, bow"  # as before the split
INTENT_SHAPE_SENTENCE = f"intent must be an object with the keys {INTENT_KEYS}"


def _raw(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {"tempo_bpm": 120, "key": "D major", "notes": [dict(NOTE)]}
    raw.update(overrides)
    return raw


def _marked(*marks: str) -> dict[str, Any]:
    return _raw(notes=[{**NOTE, "marks": list(marks)}])


def _read(raw: object, *, max_seconds: float = MAX_SECONDS) -> Any:
    return read_take_request(raw, pitch_range=PITCH_RANGE, max_seconds=max_seconds)


def _accepted(raw: object, **kwargs: Any) -> tuple[Phrase, Interpretation]:
    result = _read(raw, **kwargs)
    assert isinstance(result, tuple) and isinstance(result[0], Phrase) and isinstance(result[1], Interpretation), result
    return result


def _refused(raw: object, **kwargs: Any) -> PhraseProblem:
    result = _read(raw, **kwargs)
    assert isinstance(result, PhraseProblem), f"accepted: {result}"
    return result


def _marks_of(raw: object) -> tuple[tuple[str, ...], ...]:
    return _accepted(raw)[1].marks


def test_intent_defaults_filled() -> None:
    assert _accepted(_raw())[1].intent == Intent()
    assert _accepted(_raw(intent={}))[1].intent == Intent()
    captains = _accepted(
        _raw(intent={"articulation": "legato", "shape": "crescendo", "shape_amount": "slight", "vibrato": "long_notes"})
    )[1].intent
    assert dataclasses.asdict(captains) == {
        "dynamics": "mf",
        "shape": "crescendo",
        "shape_amount": "slight",
        "articulation": "legato",
        "vibrato": "long_notes",
        "vibrato_width": "medium",
        "vibrato_speed": "medium",
        "bow": "normal",
    }
    assert dict(INTENT_DEFAULTS) == dataclasses.asdict(Intent())
    # the vocabulary, the defaults and the dataclass describe the same eight keys, and every default is a choice
    assert list(INTENT_CHOICES) == list(INTENT_DEFAULTS) == [field.name for field in dataclasses.fields(Intent)]
    assert ", ".join(INTENT_CHOICES) == INTENT_KEYS
    assert all(INTENT_DEFAULTS[key] in choices for key, choices in INTENT_CHOICES.items())
    for key, choices in INTENT_CHOICES.items():
        for choice in choices:
            assert getattr(_accepted(_raw(intent={key: choice}))[1].intent, key) == choice


def test_unknown_intent_value_refused_listing_the_choices() -> None:
    for key, choices in INTENT_CHOICES.items():
        problem = _refused(_raw(intent={key: "wobbly"}))
        assert problem.code == "bad_request"
        assert problem.message == f"intent {key} must be one of {', '.join(choices)}, not 'wobbly'"
    problem = _refused(_raw(intent={"dynamics": "loud"}))
    assert "pp, p, mp, mf, f, ff" in problem.message
    for bad in (5, None, True, ["mf"], {"mf": 1}):
        assert _refused(_raw(intent={"dynamics": bad})).message.startswith("intent dynamics must be one of"), repr(bad)
    for bad in ("mf", [], None, 5, ["dynamics"]):
        assert _refused(_raw(intent=bad)) == PhraseProblem("bad_request", INTENT_SHAPE_SENTENCE), repr(bad)
    # a later key is still reached: the first problem wins, in the order written
    assert "'x'" in _refused(_raw(intent={"dynamics": "mf", "x": 1, "bow": "wobbly"})).message


def test_note_marks_closed_set_and_exclusive_vibrato_marks() -> None:
    for mark in NOTE_MARKS:
        assert _marks_of(_marked(mark)) == ((mark,),)
    assert _marks_of(_raw()) == ((),)
    assert _marks_of(_marked()) == ((),)
    at_most = ("accent", "tenuto", "no_vibrato")
    assert len(at_most) == MAX_MARKS
    assert _marks_of(_marked(*at_most)) == (at_most,)

    unknown = _refused(_marked("staccato"))
    assert unknown.message == "note 1: unknown mark 'staccato'; the marks are accent, tenuto, vibrato, no_vibrato"
    assert _refused(_marked("accent", "accent")).message == "note 1: marks must not repeat"
    both = _refused(_marked("vibrato", "no_vibrato"))
    assert both == PhraseProblem("bad_request", "note 1: vibrato and no_vibrato cannot both be marked")
    list_sentence = "note 1: marks must be a list of at most 3 from accent, tenuto, vibrato, no_vibrato"
    too_many = _refused(_marked("accent", "tenuto", "vibrato", "no_vibrato"))
    assert too_many == PhraseProblem("out_of_range", list_sentence)
    for bad in ("accent", {"accent": 1}, None):
        assert _refused(_raw(notes=[{**NOTE, "marks": bad}])) == PhraseProblem("bad_request", list_sentence), repr(bad)
    for bad, named in (([1], "int"), ([None], "NoneType"), ([["accent"]], "list"), ([{"accent"}], "set")):
        problem = _refused(_raw(notes=[{**NOTE, "marks": bad}]))
        assert problem == PhraseProblem("bad_request", f"note 1: unknown mark {named}; the marks are accent, tenuto, vibrato, no_vibrato")


def test_read_take_request_splits_phrase_and_interpretation() -> None:
    notes = [
        {"pitch": "D4", "beat": 0, "beats": 1},
        {"pitch": "F#4", "beat": 1, "beats": 1.5, "velocity": 100, "marks": ["tenuto"]},
    ]
    raw = _raw(tempo_bpm=80, notes=notes, intent={"articulation": "legato", "bow": "firm"})
    before = copy.deepcopy(raw)
    phrase, interpretation = _accepted(raw)
    assert raw == before  # the request is read, never edited
    # the phrase is the faculty's, read from the same request without the skill's two keys
    faculty_only = _raw(tempo_bpm=80, notes=[{key: value for key, value in note.items() if key != "marks"} for note in notes])
    assert phrase == validate_phrase(faculty_only, pitch_range=PITCH_RANGE, max_seconds=MAX_SECONDS)
    assert (phrase.notes[1].beat, phrase.notes[1].beats, phrase.notes[1].velocity) == (1.0, 1.5, 100)
    assert not hasattr(phrase, "intent") and not hasattr(phrase.notes[0], "marks")
    assert interpretation == Interpretation(Intent(articulation="legato", bow="firm"), ((), ("tenuto",)))
    assert isinstance(interpretation.marks, tuple) and all(isinstance(entry, tuple) for entry in interpretation.marks)


def test_faculty_problems_reported_before_skill_problems() -> None:
    bad_intent = {"dynamics": "loud"}
    bad_intent_sentence = "intent dynamics must be one of pp, p, mp, mf, f, ff, not 'loud'"
    bad_mark_sentence = "note 1: unknown mark 'staccato'; the marks are accent, tenuto, vibrato, no_vibrato"
    # The premise: each skill problem is reported when it stands alone, and in its own order (marks, then the intent).
    assert _refused(_raw(intent=bad_intent)).message == bad_intent_sentence
    assert _refused(_marked("staccato")).message == bad_mark_sentence
    assert _refused({**_marked("staccato"), "intent": bad_intent}).message == bad_mark_sentence

    two_notes = [{**NOTE, "marks": ["staccato"]}, {**NOTE, "pitch": "C9"}]
    cases = [
        (_raw(tempo_bpm=0, intent=bad_intent), MAX_SECONDS, "tempo_bpm must be a number from 30 to 240"),
        (_raw(notes=two_notes, intent=bad_intent), MAX_SECONDS, "note 2: pitch C9 (120) is above this instrument's range (55 to 100)"),
        (_raw(colour=1, intent=bad_intent), MAX_SECONDS, "unknown parameter 'colour'; the parameters are " + ", ".join((*PHRASE_KEYS, "intent"))),
        (_marked("staccato"), 3.0, "the phrase would run 3.5 seconds with its count-in and tail, over the 3 second limit"),
        ({**_raw(intent=bad_intent), "notes": [{**NOTE, "beats": 0}]}, MAX_SECONDS, "note 1: beats must be a number more than 0 and at most 32"),
    ]
    for raw, max_seconds, faculty_sentence in cases:
        assert _refused(raw, max_seconds=max_seconds).message == faculty_sentence, raw
    # and once the faculty is satisfied, the skill's problem is the one that is reported
    assert _refused(_raw(tempo_bpm=120, intent=bad_intent)).message == bad_intent_sentence
    assert _refused(_raw(notes=[two_notes[0], {**NOTE, "pitch": "E4"}])).message == bad_mark_sentence
    assert _refused(_marked("staccato"), max_seconds=MAX_SECONDS).message == bad_mark_sentence


def test_interpretation_has_one_marks_entry_per_note() -> None:
    notes = [
        {"pitch": "E4", "beat": 2, "beats": 1, "marks": ["accent"]},
        {"pitch": "D4", "beat": 0, "beats": 1},
        {"pitch": "F4", "beat": 1, "beats": 1, "marks": ["tenuto", "vibrato"]},
    ]
    phrase, interpretation = _accepted(_raw(notes=notes))
    assert [note.pitch for note in phrase.notes] == [64, 62, 65]  # the order written, not the order in time
    assert interpretation.marks == (("accent",), (), ("tenuto", "vibrato"))
    for count in (1, 2, 17, 256):
        many = [{"pitch": 60, "beat": index, "beats": 1, "marks": ["accent"] if index % 2 else []} for index in range(count)]
        phrase, interpretation = _accepted(_raw(notes=many), max_seconds=10_000.0)
        assert len(interpretation.marks) == len(phrase.notes) == count
        assert [bool(entry) for entry in interpretation.marks] == [index % 2 == 1 for index in range(count)]


def test_unknown_keys_are_refused_naming_every_key_a_request_may_carry() -> None:
    carried = "tempo_bpm, key, time_signature, count_in_beats, click, title, notes, intent"  # as before the split
    assert carried == ", ".join((*PHRASE_KEYS, "intent"))
    assert _refused("phrase").message == f"the phrase must be an object with the parameters {carried}"
    assert _refused(_raw(colour=1)).message == f"unknown parameter 'colour'; the parameters are {carried}"
    assert _refused(_raw(notes=[5])).message == "note 1 must be an object with the keys pitch, beat, beats, velocity, marks"
    problem = _refused(_raw(notes=[dict(NOTE), {**NOTE, "volume": 3}]))
    assert problem.code == "bad_request"
    assert problem.message == "note 2: unknown key 'volume'; the keys are pitch, beat, beats, velocity, marks"
    problem = _refused(_raw(intent={"tempo": "fast"}))
    assert problem == PhraseProblem("bad_request", f"intent: unknown key 'tempo'; the keys are {INTENT_KEYS}")
    # the agent still cannot hand the performer controls or curves of its own
    for name in ("controls", "curves"):
        assert name not in carried
        assert _refused(_raw(**{name: [1]})).message == f"unknown parameter '{name}'; the parameters are {carried}"
        assert f"unknown key '{name}'" in _refused(_raw(notes=[{**NOTE, name: [1]}])).message
    assert "unknown key 'curves'" in _refused(_raw(intent={"curves": []})).message
    _accepted(_raw())


def test_skill_problems_are_one_plain_sentence() -> None:
    deep: Any = []
    for _ in range(200):
        deep = [deep]
    hostile = (
        _raw(notes=[{**NOTE, "marks": ["\n" * 50]}]),
        _raw(notes=[{**NOTE, "marks": [deep]}]),
        _raw(notes=[{**NOTE, "marks": deep}]),
        _raw(intent={"dynamics": "loud\nquiet" * 100}),
        _raw(intent={"x" * 500: 1}),
        _raw(intent={"dynamics": deep}),
        _raw(intent={1: 2}),
        _raw(intent=deep),
    )
    for raw in hostile:
        problem = _refused(raw)
        assert problem.code in PROBLEM_CODES
        assert problem.message.isprintable() and problem.message == problem.message.strip() and problem.message
        assert len(problem.message) <= 300, problem.message


def test_intent_types_are_frozen_and_closed() -> None:
    interpretation = _accepted(_marked("accent"))[1]
    for frozen, field in ((interpretation, "marks"), (interpretation.intent, "bow")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(frozen, field, "other")
    with pytest.raises(TypeError):
        INTENT_CHOICES["bow"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        INTENT_DEFAULTS["bow"] = "firm"  # type: ignore[index]
    assert {field.name for field in dataclasses.fields(Interpretation)} == {"intent", "marks"}


def test_intent_module_imports_stdlib_and_faculty_only() -> None:
    tree = ast.parse(Path(intent_module.__file__).read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative imports are not used here"
            imported.append(node.module or "")
    assert "probos.audio.expressive.phrase" in imported  # the scan sees the faculty import it allows
    for name in imported:
        assert name.split(".")[0] in sys.stdlib_module_names or name == "probos.audio.expressive.phrase", name
