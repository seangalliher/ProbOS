"""AD-1378 S0 (M1): the note-event model and the worker protocol's codecs. Pure; no hardware, no worker process."""

from __future__ import annotations

import ast
import dataclasses
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

import probos.audio.expressive as music_package
import probos.audio.expressive.phrase as phrase_module
import probos.audio.expressive.protocol as protocol_module
from probos.audio.expressive.phrase import (
    COUNT_IN_MAX,
    INTENT_CHOICES,
    INTENT_DEFAULTS,
    MAX_MARKS,
    MAX_NOTE_BEATS,
    MAX_NOTES,
    NOTE_MARKS,
    PHRASE_KEYS,
    PROBLEM_CODES,
    TAIL_S,
    TEMPO_MAX,
    TEMPO_MIN,
    Intent,
    Phrase,
    PhraseProblem,
    pitch_number,
    validate_phrase,
)
from probos.audio.expressive.protocol import (
    ERROR_CODES,
    MAX_CURVE_POINTS,
    MAX_CURVES,
    MAX_PHRASE_CURVE_POINTS,
    decode_reply,
    encode_play,
    encode_request,
    run_contract,
)

PITCH_RANGE = (55, 100)
MAX_SECONDS = 120.0
NOTE = MappingProxyType({"pitch": "D4", "beat": 0, "beats": 1})


def _raw(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {"tempo_bpm": 120, "key": "D major", "notes": [dict(NOTE)]}
    raw.update(overrides)
    return raw


def _validate(raw: object, *, pitch_range: tuple[int, int] = PITCH_RANGE, max_seconds: float = MAX_SECONDS) -> Any:
    return validate_phrase(raw, pitch_range=pitch_range, max_seconds=max_seconds)


def _accepted(raw: object, **kwargs: Any) -> Phrase:
    result = _validate(raw, **kwargs)
    assert isinstance(result, Phrase), result
    return result


def _refused(raw: object, **kwargs: Any) -> PhraseProblem:
    result = _validate(raw, **kwargs)
    assert isinstance(result, PhraseProblem), f"accepted: {result}"
    return result


def _marked(*marks: str) -> dict[str, Any]:
    return _raw(notes=[{**NOTE, "marks": list(marks)}])


@dataclass(frozen=True)
class _Curve:
    name: str
    interp: str
    points: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class _Performance:
    """The shape ``encode_play`` reads from the performer's ``Performance`` (milestone M1b)."""

    curves: tuple[_Curve, ...]
    joins: tuple[bool, ...]


# --------------------------------------------------------------------------- #
# The note-event model
# --------------------------------------------------------------------------- #


def test_beats_convert_to_seconds_at_tempo() -> None:
    raw = _raw(
        tempo_bpm=80,
        notes=[dict(NOTE), {"pitch": "F#4", "beat": 1, "beats": 1.5, "velocity": 100, "marks": ["tenuto"]}],
    )
    phrase = _accepted(raw)
    first, second = phrase.notes
    assert (first.start_s, first.dur_s) == (0.0, 0.75)
    assert (second.start_s, second.dur_s) == (0.75, 1.125)
    assert (first.pitch, second.pitch) == (62, 66)
    assert (second.beat, second.beats, second.velocity, second.marks) == (1.0, 1.5, 100, ("tenuto",))
    assert (first.velocity, first.marks) == (80, ())
    assert phrase.tempo_bpm == 80.0
    assert (phrase.count_in_s, phrase.phrase_s, phrase.total_s) == (3.0, 1.875, 5.875)

    quicker = _accepted(_raw(tempo_bpm=120, notes=[{"pitch": 60, "beat": 3, "beats": 2}]))
    assert (quicker.notes[0].start_s, quicker.notes[0].dur_s) == (1.5, 1.0)
    odd = _accepted(_raw(tempo_bpm=100, notes=[{"pitch": 60, "beat": 1, "beats": 1}]))
    assert odd.notes[0].start_s == pytest.approx(0.6)


def test_pitch_names_and_numbers_agree() -> None:
    known = {"C4": 60, "A4": 69, "Bb3": 58, "C-1": 0, "G9": 127, "A0": 21, "C8": 108, "C#4": 61, "Db4": 61}
    for name, number in known.items():
        assert pitch_number(name) == number, name
    assert pitch_number("B#3") == pitch_number("C4") == 60
    assert pitch_number("Cb4") == pitch_number("B3") == 59
    assert pitch_number("E#4") == pitch_number("F4") == 65
    assert pitch_number("Fb4") == pitch_number("E4") == 64
    assert all(pitch_number(number) == number for number in range(128))

    for bad in ("H4", "C", "4", "c4", "C##4", "C4 ", " C4", "C4\n", "C10", "C-2", "G#9", "Cb-1", "C\u0664", "60", ""):
        assert pitch_number(bad) is None, repr(bad)
    for bad in (-1, 128, 60.0, True, False, None, [60], b"C4"):
        assert pitch_number(bad) is None, repr(bad)

    by_name = _accepted(_raw(notes=[{"pitch": "A4", "beat": 0, "beats": 1}]))
    by_number = _accepted(_raw(notes=[{"pitch": 69, "beat": 0, "beats": 1}]))
    assert by_name.notes == by_number.notes


def test_tempo_bounds_and_non_finite_refused() -> None:
    for tempo in (TEMPO_MIN, TEMPO_MAX, 30.0, 239.9):
        assert _accepted(_raw(tempo_bpm=tempo)).tempo_bpm == float(tempo)
    for tempo in (29.99, 240.01, 0, -120):
        problem = _refused(_raw(tempo_bpm=tempo))
        assert problem.code == "out_of_range"
        assert problem.message == "tempo_bpm must be a number from 30 to 240"
    for tempo in (math.nan, math.inf, -math.inf, "120", None, [120], {"bpm": 120}):
        problem = _refused(_raw(tempo_bpm=tempo))
        assert problem.code == "bad_request" and problem.message.startswith("tempo_bpm must be a number"), repr(tempo)
    missing = {"key": "D major", "notes": [dict(NOTE)]}
    assert _refused(missing).message == "tempo_bpm is required"

    for field in ("beat", "beats"):
        for value in (math.nan, math.inf, -math.inf):
            assert _refused(_raw(notes=[{**NOTE, field: value}])).code == "bad_request", (field, value)
    assert _refused(_raw(notes=[{**NOTE, "beat": 10**400}])).code == "out_of_range"
    assert _refused(_raw(notes=[{**NOTE, "beat": 1e308, "beats": 32}])).code == "out_of_range"


def test_bool_is_not_a_number() -> None:
    cases = (
        _raw(tempo_bpm=True),
        _raw(count_in_beats=True),
        _raw(notes=[{**NOTE, "beat": False}]),
        _raw(notes=[{**NOTE, "beats": True}]),
        _raw(notes=[{**NOTE, "velocity": True}]),
        _raw(notes=[{**NOTE, "pitch": True}]),
    )
    for raw in cases:
        assert _refused(raw).code == "bad_request", raw
    # the same fields, written as numbers, are fine
    _accepted(_raw(count_in_beats=1, notes=[{**NOTE, "beat": 0, "beats": 1, "velocity": 1, "pitch": 60}]))
    # and a number is not a bool either
    for flag in (1, 0, "true", None):
        assert _refused(_raw(click=flag)).message == "click must be true or false", repr(flag)


def test_pitch_outside_instrument_range_names_the_note() -> None:
    def seven(seventh: object) -> dict[str, Any]:
        notes = [{"pitch": "D4", "beat": index, "beats": 1} for index in range(6)]
        return _raw(notes=[*notes, {"pitch": seventh, "beat": 6, "beats": 1}])

    low = _refused(seven("G2"))
    assert low == PhraseProblem("out_of_range", "note 7: pitch G2 (43) is below this instrument's range (55 to 100)")
    assert _refused(seven(43)).message == "note 7: pitch 43 is below this instrument's range (55 to 100)"
    assert _refused(seven("C9")).message == "note 7: pitch C9 (120) is above this instrument's range (55 to 100)"
    for inside in ("G3", 55, "E7", 100):
        _accepted(seven(inside))
    for outside in ("F#3", 54, "F7", 101):
        assert _refused(seven(outside)).code == "out_of_range", outside
    narrow = _refused(_raw(), pitch_range=(40, 60))
    assert narrow.message == "note 1: pitch D4 (62) is above this instrument's range (40 to 60)"

    assert _refused(seven(128)).message == "note 7: pitch must be from 0 to 127 (C-1 to G9)"
    assert _refused(seven("G#9")).code == "out_of_range"
    for bad in ("H4", "c4", 60.0, None, True, [60]):
        assert _refused(seven(bad)).code == "bad_request", repr(bad)
    assert _refused(_raw(notes=[{"beat": 0, "beats": 1}])).message == "note 1: pitch is required"


def test_total_seconds_counts_count_in_and_tail() -> None:
    notes = [{"pitch": "A4", "beat": 0, "beats": 8}]
    raw = _raw(tempo_bpm=60, count_in_beats=4, notes=notes)
    phrase = _accepted(raw, max_seconds=13.0)
    assert (phrase.count_in_s, phrase.phrase_s, phrase.total_s) == (4.0, 8.0, 13.0)
    over = _refused(raw, max_seconds=12.9)
    assert over.code == "out_of_range"
    assert over.message == "the phrase would run 13.0 seconds with its count-in and tail, over the 12.9 second limit"

    no_count_in = _raw(tempo_bpm=60, count_in_beats=0, notes=notes)
    assert _accepted(no_count_in, max_seconds=9.0).total_s == 9.0
    _refused(no_count_in, max_seconds=8.9)

    # the cap follows the latest end, not the last note written
    late_first = _raw(tempo_bpm=60, notes=[{"pitch": 60, "beat": 4, "beats": 4}, {"pitch": 60, "beat": 0, "beats": 1}])
    assert _accepted(late_first).phrase_s == 8.0
    _refused(late_first, max_seconds=12.9)


def test_note_count_cap() -> None:
    def many(count: int) -> dict[str, Any]:
        notes = [{"pitch": 60 + index % 12, "beat": index * 0.25, "beats": 0.25} for index in range(count)]
        return _raw(tempo_bpm=240, notes=notes)

    assert len(_accepted(many(MAX_NOTES)).notes) == MAX_NOTES == 256
    problem = _refused(many(MAX_NOTES + 1))
    assert problem.code == "out_of_range"
    assert problem.message == "notes must be a list of 1 to 256 notes"


def test_empty_notes_refused() -> None:
    assert _refused(_raw(notes=[])).message == "notes must be a list of 1 to 256 notes"
    missing = {"tempo_bpm": 120, "key": "D major"}
    assert _refused(missing).message == "notes is required"
    for bad in ({"pitch": "D4"}, "D4", None, 5, ()):
        assert _refused(_raw(notes=bad)).code == "bad_request", repr(bad)
    for bad in (None, 5, "D4", [dict(NOTE)]):
        assert _refused(_raw(notes=[bad])).message.startswith("note 1 must be an object"), repr(bad)


def test_unknown_nested_key_refused() -> None:
    problem = _refused(_raw(notes=[dict(NOTE), {**NOTE, "volume": 3}]))
    assert problem.code == "bad_request"
    assert problem.message == "note 2: unknown key 'volume'; the keys are pitch, beat, beats, velocity, marks"
    problem = _refused(_raw(intent={"tempo": "fast"}))
    assert problem.code == "bad_request"
    assert problem.message.startswith("intent: unknown key 'tempo'; the keys are dynamics, shape,")


def test_problem_is_one_plain_sentence() -> None:
    deep: Any = []
    for _ in range(200):
        deep = [deep]
    hostile = (
        None, [], "phrase", 5, {}, deep, {"tempo_bpm": "x" * 10_000}, {"\n": 1}, {1: 2}, {"tempo_bpm\n": 1},
        _raw(key="k" * 5000),
        _raw(title="t\n" * 100),
        _raw(time_signature="4/4\n"),
        _raw(tempo_bpm=math.nan),
        _raw(notes=[{"pitch": "D4\nE4", "beat": 0, "beats": 1}]),
        _raw(notes=[{**NOTE, "beat": 10**400}]),
        _raw(notes=[{**NOTE, "beat": 1e308, "beats": 32}]),
        _raw(notes=[{**NOTE, "marks": ["\n" * 50]}]),
        _raw(notes=[{**NOTE, "x" * 500: 1}]),
        _raw(intent={"dynamics": "loud\nquiet" * 100}),
        _raw(intent={"x" * 500: 1}),
        _raw(**{"y" * 500: 1}),
        _raw(notes=[deep]),
    )
    for raw in hostile:
        problem = _refused(raw)
        assert problem.code in PROBLEM_CODES
        assert problem.message.isprintable() and problem.message == problem.message.strip() and problem.message
        assert len(problem.message) <= 300, problem.message


def test_intent_defaults_filled() -> None:
    assert _accepted(_raw()).intent == Intent()
    assert _accepted(_raw(intent={})).intent == Intent()
    captains = _accepted(
        _raw(intent={"articulation": "legato", "shape": "crescendo", "shape_amount": "slight", "vibrato": "long_notes"})
    )
    assert dataclasses.asdict(captains.intent) == {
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
    assert all(INTENT_DEFAULTS[key] in choices for key, choices in INTENT_CHOICES.items())
    for key, choices in INTENT_CHOICES.items():
        for choice in choices:
            assert getattr(_accepted(_raw(intent={key: choice})).intent, key) == choice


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
        assert _refused(_raw(intent=bad)).message.startswith("intent must be an object"), repr(bad)
    # a later key is still reached: the first problem wins, in the order written
    assert "'x'" in _refused(_raw(intent={"dynamics": "mf", "x": 1, "bow": "wobbly"})).message


def test_note_marks_closed_set_and_exclusive_vibrato_marks() -> None:
    for mark in NOTE_MARKS:
        assert _accepted(_marked(mark)).notes[0].marks == (mark,)
    assert _accepted(_raw()).notes[0].marks == ()
    assert _accepted(_marked()).notes[0].marks == ()
    at_most = ("accent", "tenuto", "no_vibrato")
    assert len(at_most) == MAX_MARKS
    assert _accepted(_marked(*at_most)).notes[0].marks == at_most

    unknown = _refused(_marked("staccato"))
    assert unknown.message == "note 1: unknown mark 'staccato'; the marks are accent, tenuto, vibrato, no_vibrato"
    assert _refused(_marked("accent", "accent")).message == "note 1: marks must not repeat"
    both = _refused(_marked("vibrato", "no_vibrato"))
    assert both == PhraseProblem("bad_request", "note 1: vibrato and no_vibrato cannot both be marked")
    too_many = _refused(_marked("accent", "tenuto", "vibrato", "no_vibrato"))
    assert too_many.code == "out_of_range" and "at most 3" in too_many.message
    for bad in ("accent", {"accent": 1}, None, [1], [None], [["accent"]], [{"accent"}]):
        assert _refused(_raw(notes=[{**NOTE, "marks": bad}])).code == "bad_request", repr(bad)


def test_raw_controls_are_an_undeclared_parameter() -> None:
    controls = {"expression": [[0.0, 0.5], [1.0, 0.9]]}
    # the refusal is general: it names whatever key is not declared, and knows no retired name
    for name in ("controls", "curves", "colour"):
        problem = _refused(_raw(**{name: controls}))
        assert problem.code == "bad_request"
        assert problem.message == f"unknown parameter '{name}'; the parameters are {', '.join(PHRASE_KEYS)}"
    assert "controls" not in PHRASE_KEYS and "curves" not in PHRASE_KEYS
    assert "unknown key 'controls'" in _refused(_raw(notes=[{**NOTE, "controls": controls}])).message
    assert "unknown key 'curves'" in _refused(_raw(intent={"curves": []})).message
    _accepted(_raw())


def test_header_fields_default_and_are_bounded() -> None:
    plain = _accepted(_raw())
    assert (plain.key, plain.time_signature, plain.count_in_beats, plain.click, plain.title) == ("D major", "4/4", 4, True, None)
    custom = _accepted(_raw(time_signature="12/8", count_in_beats=0, click=False, title="t" * 80, key="k" * 24))
    assert (custom.time_signature, custom.count_in_beats, custom.click, custom.count_in_s) == ("12/8", 0, False, 0.0)
    assert (custom.title, custom.key) == ("t" * 80, "k" * 24)
    assert _accepted(_raw(count_in_beats=COUNT_IN_MAX)).count_in_beats == COUNT_IN_MAX == 8
    assert _accepted(_raw(title="")).title == ""

    for bad in ("13/4", "4/3", "4", "04/4", "4/4\n", "4 /4", "0/4", 44, None):
        assert _refused(_raw(time_signature=bad)).message.startswith("time_signature must look like 4/4"), repr(bad)
    for bad in (9, -1, 1.0, "4", None, 4.5):
        assert _refused(_raw(count_in_beats=bad)).message == "count_in_beats must be a whole number from 0 to 8", repr(bad)
    for bad in ("t" * 81, 5, None, ["t"]):
        assert _refused(_raw(title=bad)).message == "title must be text of at most 80 characters", repr(bad)
    for bad in ("k" * 25, 5, None):
        assert _refused(_raw(key=bad)).message == "key must be text of at most 24 characters", repr(bad)
    assert _refused({"tempo_bpm": 120, "notes": [dict(NOTE)]}).message == "key is required"


def test_note_fields_are_bounded() -> None:
    for velocity in (1, 127):
        assert _accepted(_raw(notes=[{**NOTE, "velocity": velocity}])).notes[0].velocity == velocity
    for velocity in (0, 128, -5, 80.0, "80", None):
        problem = _refused(_raw(notes=[{**NOTE, "velocity": velocity}]))
        assert problem.message == "note 1: velocity must be a whole number from 1 to 127", repr(velocity)
    assert _accepted(_raw(notes=[{**NOTE, "beats": MAX_NOTE_BEATS}])).notes[0].beats == 32.0
    for beats in (0, 0.0, -1, 32.01, "1", None):
        problem = _refused(_raw(notes=[{**NOTE, "beats": beats}]))
        assert problem.message == "note 1: beats must be a number more than 0 and at most 32", repr(beats)
    for beat in (-0.1, -1, "0", None):
        assert _refused(_raw(notes=[{**NOTE, "beat": beat}])).message == "note 1: beat must be a number of 0 or more"
    negative_zero = _accepted(_raw(notes=[{**NOTE, "beat": -0.0}])).notes[0]
    assert math.copysign(1.0, negative_zero.beat) == math.copysign(1.0, negative_zero.start_s) == 1.0
    too_short = _refused(_raw(tempo_bpm=240, notes=[{**NOTE, "beats": 5e-324}]))
    assert too_short.message == "note 1: beats is too small to play at 240 bpm"


def test_phrase_types_are_frozen_and_closed() -> None:
    phrase = _accepted(_raw())
    problem = _refused({})
    for frozen, field in ((phrase, "key"), (phrase.notes[0], "pitch"), (phrase.intent, "bow"), (problem, "message")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(frozen, field, "other")
    assert isinstance(phrase.notes, tuple) and isinstance(phrase.notes[0].marks, tuple)
    with pytest.raises(TypeError):
        INTENT_CHOICES["bow"] = ()  # type: ignore[index]
    with pytest.raises(TypeError):
        INTENT_DEFAULTS["bow"] = "firm"  # type: ignore[index]
    with pytest.raises(ValueError):
        PhraseProblem("invalid_phrase", "not one of the closed codes")
    assert set(PROBLEM_CODES) <= set(ERROR_CODES)


# --------------------------------------------------------------------------- #
# The protocol: encode_request, encode_play, decode_reply
# --------------------------------------------------------------------------- #


def test_encode_request_writes_one_ascii_json_line_with_a_fresh_id() -> None:
    first_id, line = encode_request("stop", target="caf\u00e9")
    second_id, _ = encode_request("health")
    assert re.fullmatch(r"[0-9a-f]{32}", first_id) and first_id != second_id
    assert line.isascii() and line.endswith(b"\n") and line.count(b"\n") == 1
    assert json.loads(line) == {"v": 1, "id": first_id, "op": "stop", "target": "caf\u00e9"}


def test_encode_request_refuses_unknown_ops_shadowed_fields_and_non_json_numbers() -> None:
    for op in ("nonsense", "render", "analyse", "", "HELLO", None):
        with pytest.raises(ValueError):
            encode_request(op)  # type: ignore[arg-type]
    for shadowed in ({"id": "x" * 32}, {"v": 2}):
        with pytest.raises(ValueError):
            encode_request("health", **shadowed)
    for bad in (math.nan, math.inf):
        with pytest.raises(ValueError):
            encode_request("play", phrase={"tail_s": bad})


def _phrase_for_play() -> Phrase:
    return _accepted(
        _raw(
            tempo_bpm=120,
            time_signature="3/4",
            count_in_beats=2,
            notes=[
                {"pitch": "D4", "beat": 0, "beats": 1, "velocity": 90},
                {"pitch": "E4", "beat": 1, "beats": 1.5},
                {"pitch": "F#4", "beat": 2.5, "beats": 1, "velocity": 70},
            ],
        )
    )


def test_encode_play_carries_curves_and_joins() -> None:
    phrase = _phrase_for_play()
    performance = _Performance(
        curves=(
            _Curve("expression", "linear", ((0.0, 0.5), (1.0, 0.75))),
            _Curve("vibrato_rate", "step", ((0.0, 0.5),)),
        ),
        joins=(True, False, False),
    )
    wire = encode_play(phrase, performance)
    assert wire["notes"] == [
        {"pitch": 62, "start_s": 0.0, "dur_s": 0.5, "vel": 90, "join": True},
        {"pitch": 64, "start_s": 0.5, "dur_s": 0.75, "vel": 80, "join": False},
        {"pitch": 66, "start_s": 1.25, "dur_s": 0.5, "vel": 70, "join": False},
    ]
    assert wire["curves"] == [
        {"name": "expression", "interp": "linear", "points": [[0.0, 0.5], [1.0, 0.75]]},
        {"name": "vibrato_rate", "interp": "step", "points": [[0.0, 0.5]]},
    ]
    assert wire["click"] == {"bpm": 120.0, "count_in": 2, "beats": 4, "beats_per_bar": 3}
    assert wire["tail_s"] == TAIL_S
    assert set(wire) == {"notes", "curves", "click", "tail_s"}
    request_id, line = encode_request("play", phrase=wire)
    assert json.loads(line) == {"v": 1, "id": request_id, "op": "play", "phrase": wire}


def test_encode_play_without_a_click_sends_null_and_without_curves_sends_none() -> None:
    phrase = _accepted(_raw(click=False))
    wire = encode_play(phrase, _Performance(curves=(), joins=(False,)))
    assert wire["click"] is None and wire["curves"] == []
    assert wire["notes"] == [{"pitch": 62, "start_s": 0.0, "dur_s": 0.5, "vel": 80, "join": False}]


def _flat(name: str, count: int, *, step: float = 0.001, value: float = 0.5) -> _Curve:
    return _Curve(name, "linear", tuple((index * step, value) for index in range(count)))


def test_encode_play_holds_the_wire_caps_at_their_edges_and_refuses_past_them() -> None:
    phrase = _accepted(_raw(tempo_bpm=120))
    one = (False,)
    at_the_edge = (
        _Performance((_flat("a", MAX_CURVE_POINTS),), one),
        _Performance(tuple(_flat(f"c{index}", MAX_PHRASE_CURVE_POINTS // MAX_CURVES) for index in range(MAX_CURVES)), one),
        _Performance((_Curve("a", "step", ((0.0, 0.0), (phrase.total_s, 1.0))),), one),
    )
    for performance in at_the_edge:
        encode_play(phrase, performance)

    past_the_edge: dict[str, tuple[_Performance, str]] = {
        "join count": (_Performance((), (False, False)), "one boolean join per note"),
        "join type": (_Performance((), (1,)), "one boolean join per note"),  # type: ignore[arg-type]
        "curve count": (_Performance(tuple(_flat(f"c{i}", 1) for i in range(MAX_CURVES + 1)), one), "at most 8 curves"),
        "duplicate names": (_Performance((_flat("a", 1), _flat("a", 2)), one), "unique"),
        "empty name": (_Performance((_flat("", 1),), one), "non-empty"),
        "interp": (_Performance((_Curve("a", "cubic", ((0.0, 0.5),)),), one), "interp must be one of linear, step"),
        "no points": (_Performance((_Curve("a", "linear", ()),), one), "needs 1 to 1200 points"),
        "points in one curve": (_Performance((_flat("a", MAX_CURVE_POINTS + 1),), one), "needs 1 to 1200 points"),
        "points in all curves": (_Performance(tuple(_flat(f"c{i}", 1000) for i in range(5)), one), "at most 4096 curve points"),
        "time decreases": (_Performance((_Curve("a", "linear", ((1.0, 0.5), (0.5, 0.5))),), one), "must not decrease"),
        "negative time": (_Performance((_Curve("a", "linear", ((-0.1, 0.5),)),), one), "must not decrease"),
        "time past the phrase": (_Performance((_Curve("a", "linear", ((phrase.total_s + 0.01, 0.5),)),), one), "must lie from 0"),
        "value above one": (_Performance((_Curve("a", "linear", ((0.0, 1.01),)),), one), "from 0.0 to 1.0"),
        "value below zero": (_Performance((_Curve("a", "linear", ((0.0, -0.01),)),), one), "from 0.0 to 1.0"),
        "nan value": (_Performance((_Curve("a", "linear", ((0.0, math.nan),)),), one), "finite"),
        "bool value": (_Performance((_Curve("a", "linear", ((0.0, True),)),), one), "must be a number"),  # type: ignore[arg-type]
        "bad point": (_Performance((_Curve("a", "linear", ((0.0,),)),), one), "[time_s, value]"),  # type: ignore[arg-type]
    }
    for performance, expected in past_the_edge.values():
        with pytest.raises(ValueError, match=re.escape(expected)):
            encode_play(phrase, performance)


def _reply_line(request_id: str, *, ok: bool = True, **fields: Any) -> bytes:
    return (json.dumps({"v": 1, "id": request_id, "ok": ok, **fields}) + "\n").encode("ascii")


_HELLO_REPLY = {
    "engine": "fake",
    "engine_version": "1.0",
    "instrument": "Fake Violin",
    "controls": ["bow_pressure", "expression"],
    "control_map": {"bow_pressure": "cc2", "expression": "cc11"},
    "control_rate_hz": 100,
    "legato_overlap_s": 0,
    "state_sha256": "a" * 64,
    "pitch_range": [55, 100],
    "sample_rate": 48000,
    "output": "Speakers",
    "exclusive": False,
    "max_peak_dbfs": -6.0,
}
_PLAY_REPLY = {"played_s": 7, "peak_dbfs": None, "peak_scaled": True, "control_events": 0, "started_ns": 5, "ended_ns": 9}

_BAD_KNOWN_FIELDS = (
    ("played_s", True), ("played_s", "1.5"), ("played_s", None), ("played_s", [1.0]),
    ("peak_dbfs", True), ("peak_dbfs", "loud"),
    ("control_events", 3.0), ("control_events", True), ("control_events", "3"),
    ("started_ns", 1.5), ("ended_ns", False), ("sample_rate", 48000.0),
    ("peak_scaled", 1), ("peak_scaled", "false"), ("exclusive", 0), ("exclusive", None),
    ("engine", None), ("engine_version", 1), ("output", ["x"]),
    ("instrument", 5), ("instrument", "x" * 121),
    ("controls", "expression"), ("controls", [1]), ("controls", ["x"] * 33),
    ("control_map", []), ("control_map", {"expression": 11}), ("control_map", {str(i): "cc1" for i in range(33)}),
    ("control_rate_hz", True), ("legato_overlap_s", "0.0"), ("max_peak_dbfs", None),
    ("state_sha256", "ABC"), ("state_sha256", "A" * 64), ("state_sha256", "a" * 63), ("state_sha256", 5),
    ("pitch_range", [55]), ("pitch_range", [55, True]), ("pitch_range", [55.0, 100]), ("pitch_range", [100, 55]),
    ("pitch_range", [-1, 5]), ("pitch_range", [0, 128]), ("pitch_range", "55-100"),
    ("state", "paused"), ("state", True), ("state", ["idle"]),
    ("effects", []),
    ("effects", {"expression": {"rms_db_delta": 1.0}}),
    ("effects", {"expression": {"rms_db_delta": True, "centroid_hz_delta": 1.0, "param_moved": None}}),
    ("effects", {"expression": {"rms_db_delta": 1.0, "centroid_hz_delta": 1.0, "param_moved": 5}}),
)


def test_decode_reply_ignores_unknown_fields_but_checks_known_types() -> None:
    request_id = "b" * 32
    head = f'{{"v":1,"id":"{request_id}","ok":true,'
    # 1e999 is valid JSON that overflows to infinity: ignored in a field the decoder does not know
    unknown = '"heard_pitch":1e999,"future_feature":{"nested":[1,2,{"deeper":null}]},"state":"idle"}'
    assert decode_reply(head + unknown, request_id) == {"v": 1, "id": request_id, "ok": True, "state": "idle"}
    assert decode_reply(_reply_line(request_id, state="idle", extra=[1]), request_id)["state"] == "idle"

    for name, value in _BAD_KNOWN_FIELDS:
        with pytest.raises(ValueError):
            decode_reply(_reply_line(request_id, **{name: value}), request_id)

    hello = decode_reply(_reply_line(request_id, **_HELLO_REPLY), request_id)
    assert hello["legato_overlap_s"] == 0.0 and type(hello["legato_overlap_s"]) is float
    assert hello["controls"] == ["bow_pressure", "expression"] and hello["pitch_range"] == [55, 100]
    assert hello["sample_rate"] == 48000 and hello["exclusive"] is False and hello["state_sha256"] == "a" * 64
    play = decode_reply(_reply_line(request_id, **_PLAY_REPLY), request_id)
    assert play["played_s"] == 7.0 and type(play["played_s"]) is float and play["peak_dbfs"] is None
    effects = {"expression": {"rms_db_delta": 1, "centroid_hz_delta": -3.5, "param_moved": None, "extra": 1}}
    probe = decode_reply(_reply_line(request_id, effects=effects), request_id)
    assert probe["effects"] == {"expression": {"rms_db_delta": 1.0, "centroid_hz_delta": -3.5, "param_moved": None}}


def test_decode_reply_refuses_a_wrong_version_id_or_ok() -> None:
    request_id = "c" * 32
    good = {"v": 1, "id": request_id, "ok": True}
    assert decode_reply(json.dumps(good).encode(), request_id)["ok"] is True
    for field, value in (("v", 2), ("v", True), ("v", 1.0), ("v", "1"), ("v", None)):
        with pytest.raises(ValueError, match="version"):
            decode_reply(json.dumps({**good, field: value}).encode(), request_id)
    with pytest.raises(ValueError, match="version"):
        decode_reply(json.dumps({"id": request_id, "ok": True}).encode(), request_id)
    for value in ("d" * 32, "", None, 5, request_id.upper()):
        with pytest.raises(ValueError, match="id"):
            decode_reply(json.dumps({**good, "id": value}).encode(), request_id)
    for value in (1, 0, "true", None, [True]):
        with pytest.raises(ValueError, match="ok"):
            decode_reply(json.dumps({**good, "ok": value}).encode(), request_id)


def test_decode_reply_refuses_lines_that_are_not_one_ascii_json_object() -> None:
    request_id = "e" * 32
    line = _reply_line(request_id)
    assert decode_reply(line.rstrip(b"\n"), request_id)["ok"] is True
    assert decode_reply(line.decode("ascii").rstrip("\n") + "\r\n", request_id)["ok"] is True

    class _Line(bytes):
        pass

    nested = b"[" * 100_000 + b"]" * 100_000
    for bad in (
        b"", b"\n", b"not json", b"[]", b'"ok"', b"null", b'{"v": 1,', line + line, line.rstrip(b"\n") + b"\n\n",
        line.replace(b"{", b'{"id": "x", ', 1), line.replace(b"{", b"{\n", 1),
        b'{"v":1,"id":"' + request_id.encode() + b'","ok":true,"x":' + nested + b"}",
        '{"v":1,"id":"'.encode() + request_id.encode() + b'","ok":true,"name":"caf\xc3\xa9"}',
        _Line(line), bytearray(line), 5, None, [line],
    ):
        with pytest.raises(ValueError):
            decode_reply(bad, request_id)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        decode_reply(f'{{"v":1,"id":"{request_id}","ok":true,"name":"caf\u00e9"}}', request_id)

    # a non-ASCII byte is a protocol breach even in a field this decoder ignores; an escaped one is fine
    escaped = '{"v":1,"id":"%s","ok":true,"name":"caf\\u00e9"}\n' % request_id
    assert decode_reply(escaped.encode("ascii"), request_id) == {"v": 1, "id": request_id, "ok": True}


def test_decode_reply_refuses_non_finite_numbers_and_repeated_fields() -> None:
    request_id = "f" * 32
    head = f'{{"v":1,"id":"{request_id}","ok":true,'
    for tail in ('"played_s":NaN}', '"played_s":Infinity}', '"played_s":-Infinity}', '"played_s":1e999}',
                 '"unknown":NaN}', '"unknown":Infinity}'):
        with pytest.raises(ValueError):
            decode_reply(head + tail, request_id)
    for repeated in (f'{{"v":1,"v":1,"id":"{request_id}","ok":true}}', head + '"state":"idle","state":"idle"}',
                     head + '"future":1,"future":2}'):
        with pytest.raises(ValueError, match="repeats"):
            decode_reply(repeated, request_id)
    assert decode_reply(head + '"played_s":1e308}', request_id)["played_s"] == 1e308


def test_decode_reply_failed_replies_need_a_known_code_and_a_detail() -> None:
    request_id = "1" * 32
    failed = decode_reply(_reply_line(request_id, ok=False, error="busy", detail="a play is running"), request_id)
    assert failed == {"v": 1, "id": request_id, "ok": False, "error": "busy", "detail": "a play is running"}
    for code in ERROR_CODES:
        assert decode_reply(_reply_line(request_id, ok=False, error=code, detail=""), request_id)["error"] == code
    for bad in (
        {"error": "busy"},
        {"detail": "no code"},
        {"error": "melted", "detail": "x"},
        {"error": None, "detail": "x"},
        {"error": "busy", "detail": 5},
        {"error": "busy", "detail": "x" * 301},
    ):
        with pytest.raises(ValueError):
            decode_reply(_reply_line(request_id, ok=False, **bad), request_id)
    with pytest.raises(ValueError, match="ok reply carries an error"):
        decode_reply(_reply_line(request_id, ok=True, error="busy", detail="x"), request_id)
    assert decode_reply(_reply_line(request_id, ok=False, error="busy", detail="x" * 300), request_id)["ok"] is False


# --------------------------------------------------------------------------- #
# run_contract: the checks the protocol alone settles, against a worker written here
# --------------------------------------------------------------------------- #


class _FakeWorker:
    """Answers section 6 the way a worker should; each flaw named makes it break one rule."""

    def __init__(self, *flaws: str) -> None:
        self.flaws = set(flaws)
        self.low, self.high = (0, 127) if "full_range" in self.flaws else (55, 100)
        self.controls = sorted([*_HELLO_REPLY["controls"], "no_such_control"]) if "control_named_like_the_probe" in self.flaws else _HELLO_REPLY["controls"]
        self.requests: list[dict[str, Any]] = []

    def exchange(self, line: bytes) -> bytes:
        request = json.loads(line)
        self.requests.append(request)
        if request["op"] == "play" and "dies_on_play" in self.flaws:
            raise ConnectionError("worker exited")
        reply = {"v": 1, "id": "0" * 32 if "wrong_id" in self.flaws else request["id"], **self._answer(request)}
        return json.dumps(reply).encode("ascii") + b"\n"

    @staticmethod
    def _refuse(code: str) -> dict[str, Any]:
        return {"ok": False, "error": code, "detail": f"refused: {code}"}

    def _answer(self, request: dict[str, Any]) -> dict[str, Any]:
        op = request["op"]
        accepts = {"hello": set(), "health": set(), "probe": {"controls"}, "play": {"phrase"}, "stop": {"target"}, "shutdown": set()}
        if op not in accepts:
            return {"ok": True} if "accepts_unknown_op" in self.flaws else self._refuse("unknown_op")
        if set(request) - {"v", "id", "op"} - accepts[op] and "accepts_unknown_field" not in self.flaws:
            return self._refuse("bad_request")
        if op == "hello":
            if "hello_refused" in self.flaws:
                return self._refuse("no_instrument")
            hello = {"ok": True, **_HELLO_REPLY, "legato_overlap_s": 0.0, "pitch_range": [self.low, self.high]}
            hello["controls"] = list(self.controls)
            hello["control_map"] = {name: _HELLO_REPLY["control_map"].get(name, "cc1") for name in self.controls}
            if "no_engine_field" in self.flaws:
                del hello["engine"]
            if "unsorted_controls" in self.flaws:
                hello["controls"] = ["expression", "bow_pressure"]
            if "slow_control_rate" in self.flaws:
                hello["control_rate_hz"] = 10
            return hello
        if op == "health":
            return {"ok": True, "state": "playing" if "health_not_idle" in self.flaws else "idle"}
        if op == "probe":
            if "probe_unsupported" in self.flaws:
                return self._refuse("unsupported")
            if "probe_render_failed" in self.flaws:
                return self._refuse("render_failed")
            if "probe_without_effects" in self.flaws:
                return {"ok": True}
            names = ["mystery"] if "probe_names_unmapped" in self.flaws else self.controls
            return {"ok": True, "effects": {name: {"rms_db_delta": 1.5, "centroid_hz_delta": 20.0, "param_moved": None} for name in names}}
        if op == "play":
            phrase = request["phrase"]
            if any(curve["name"] not in self.controls for curve in phrase["curves"]) and "accepts_unknown_control" not in self.flaws:
                return self._refuse("unknown_control")
            if any(not self.low <= note["pitch"] <= self.high for note in phrase["notes"]) and "accepts_out_of_range" not in self.flaws:
                return self._refuse("out_of_range")
            if "play_refused" in self.flaws:
                return self._refuse("render_failed")
            reply = {"ok": True, **_PLAY_REPLY, "started_ns": 5, "ended_ns": 9}
            if "play_reply_incomplete" in self.flaws:
                del reply["peak_dbfs"]
            if "play_time_runs_backwards" in self.flaws:
                reply["started_ns"] = 10
            return reply
        return {"ok": True}


def test_run_contract_passes_a_conforming_worker_and_asks_what_it_checks() -> None:
    worker = _FakeWorker()
    assert run_contract(worker) == []
    asked = [request["op"] for request in worker.requests]
    assert asked[0] == "hello"
    assert {"health", "probe", "no_such_op", "render", "analyse"} <= set(asked) and asked.count("play") == 3
    plays = [request["phrase"] for request in worker.requests if request["op"] == "play"]
    assert [bool(phrase["curves"]) for phrase in plays] == [True, False, False]
    assert all(phrase["click"] is None and len(phrase["notes"]) == 1 for phrase in plays)
    assert any(not 55 <= phrase["notes"][0]["pitch"] <= 100 for phrase in plays)
    assert any(request.get("unexpected_field") == 1 for request in worker.requests)


@pytest.mark.parametrize(
    ("flaw", "expected"),
    [
        ("wrong_id", "hello: ValueError: reply id does not match"),
        ("hello_refused", "hello: refused with no_instrument"),
        ("no_engine_field", "hello: missing field engine"),
        ("unsorted_controls", "hello: controls must be the sorted names"),
        ("slow_control_rate", "hello: control_rate_hz must be 25 to 200"),
        ("health_not_idle", "health: expected ok with state idle"),
        ("accepts_unknown_op", "answered ok, expected unknown_op"),
        ("accepts_unknown_field", "a request with an unknown field: answered ok, expected bad_request"),
        ("accepts_unknown_control", "play with an unmapped curve: answered ok, expected unknown_control"),
        ("accepts_out_of_range", "play outside the pitch range: answered ok, expected out_of_range"),
        ("play_reply_incomplete", "play: missing field peak_dbfs"),
        ("play_time_runs_backwards", "started_ns must not follow ended_ns"),
        ("probe_names_unmapped", "probe: effects name unmapped controls mystery"),
        ("probe_render_failed", "probe: answered render_failed, expected unsupported"),
        ("probe_without_effects", "probe: an ok reply needs effects"),
        ("play_refused", "play: a one-note phrase was refused with render_failed"),
        ("dies_on_play", "play: ConnectionError: worker exited"),
    ],
)
def test_run_contract_reports_each_deviation(flaw: str, expected: str) -> None:
    failures = run_contract(_FakeWorker(flaw))
    assert failures and all(expected in failure for failure in failures), failures


@pytest.mark.parametrize("variant", ["probe_unsupported", "full_range"])
def test_run_contract_accepts_the_other_conforming_answers(variant: str) -> None:
    worker = _FakeWorker(variant)
    assert run_contract(worker) == []
    plays = [request["phrase"] for request in worker.requests if request["op"] == "play"]
    # a worker whose range is all of 0 to 127 has no pitch outside it to ask about
    assert len(plays) == (2 if variant == "full_range" else 3)


def test_run_contract_probes_a_name_the_worker_does_not_map() -> None:
    worker = _FakeWorker("control_named_like_the_probe")
    assert run_contract(worker) == []
    curve_names = [curve["name"] for request in worker.requests if request["op"] == "play" for curve in request["phrase"]["curves"]]
    assert len(curve_names) == 1 and curve_names[0] not in worker.controls


def test_music_modules_import_stdlib_only() -> None:
    for module in (music_package, phrase_module, protocol_module):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, "relative imports are not used here"
                imported = [node.module or ""]
            else:
                continue
            for name in imported:
                assert name.split(".")[0] in sys.stdlib_module_names or name.startswith("probos.audio.expressive"), (module.__name__, name)
