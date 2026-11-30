"""AD-1378 S0, milestone M1b: the performer layer (``probos.skills.violin.performer``). Pure: no hardware, no clock.

The golden fixtures in ``tests/fixtures/ad1378_performer_golden`` pin what ``perform`` gives under ``RULES_V1`` for
eight intents: each holds the raw phrase, the controls the host names and the expected result. To change a rule,
bump ``RULES_VERSION`` and ``RULES_ID``, rewrite each fixture's ``expected`` block from ``read_take_request`` and
``perform``, and update ``PINNED_RULES_SHA256``, in one commit that says why.
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import importlib
import itertools
import json
import math
import random
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

import pytest

from probos.audio.expressive.phrase import MAX_NOTES, Phrase
from probos.audio.expressive.protocol import MAX_CURVE_POINTS, MAX_PHRASE_CURVE_POINTS, encode_play
from probos.skills.violin import performer
from probos.skills.violin.intent import INTENT_CHOICES, Interpretation, read_take_request
from probos.skills.violin.performer import (
    CONTROL_NAMES,
    K_BOUNDS,
    RULES_ID,
    RULES_SHA256,
    RULES_V1,
    RULES_VERSION,
    Curve,
    Performance,
    canonical_json,
    curve_sha256,
    perform,
    summarise,
)

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "ad1378_performer_golden"
GOLDEN_NAMES = (
    "plain_default",
    "captains_example",
    "staccato",
    "marcato_accents",
    "diminuendo_strong",
    "swell",
    "no_vibrato",
    "wide_fast_vibrato_firm_bow",
)
RULE_NAMES = (
    "accent",
    "bow_coupling",
    "dynamic_level",
    "note_envelope",
    "phrase_shape",
    "vibrato_onset",
    "vibrato_rate",
)
PITCH_RANGE = (55, 100)
GOLDEN_MAX_SECONDS = 45
LARGE_MAX_SECONDS = 1_000_000.0
# bump RULES_VERSION and RULES_ID when this changes
PINNED_RULES_SHA256 = "0f548ec952366899d6eb07b21cbd0e2271576464db979e83e395db11b70b7ca4"
# Legato's attack is instantaneous (attack_s is 0), so its attack point collapses into its onset point and the later
# one wins: attack_from cannot show in any curve while attack_s stays 0. Only the pinned hash holds it.
INERT_UNDER_V1 = {("note_envelope", "articulations", "legato", "attack_from")}


_Take = tuple[Phrase, Interpretation]


def _take(raw: dict[str, Any], *, max_seconds: float = LARGE_MAX_SECONDS) -> _Take:
    result = read_take_request(raw, pitch_range=PITCH_RANGE, max_seconds=max_seconds)
    assert isinstance(result, tuple), result
    return result


def _phrase(raw: dict[str, Any], *, max_seconds: float = LARGE_MAX_SECONDS) -> Phrase:
    return _take(raw, max_seconds=max_seconds)[0]


def _note(pitch: int, beat: float, beats: float, *marks: str, velocity: int = 80) -> dict[str, Any]:
    return {"pitch": pitch, "beat": beat, "beats": beats, "velocity": velocity, "marks": list(marks)}


def _raw(notes: list[dict[str, Any]], *, tempo: float = 120, **intent: str) -> dict[str, Any]:
    raw: dict[str, Any] = {"tempo_bpm": tempo, "key": "D major", "notes": notes}
    if intent:
        raw["intent"] = intent
    return raw


def _perform(
    notes: list[dict[str, Any]],
    *,
    tempo: float = 120,
    controls: Any = CONTROL_NAMES,
    rules: Mapping[str, Any] = RULES_V1,
    overrides: Mapping[str, float] | None = None,
    **intent: str,
) -> Performance:
    phrase, interpretation = _take(_raw(notes, tempo=tempo, **intent))
    return perform(phrase, interpretation, controls=controls, rules=rules, overrides=overrides)


def _curve(performance: Performance, name: str) -> Curve:
    return next(curve for curve in performance.curves if curve.name == name)


def _golden(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / f"{name}.json").read_text(encoding="utf-8"))


def _golden_take(name: str) -> _Take:
    golden = _golden(name)
    result = read_take_request(golden["phrase"], pitch_range=golden["pitch_range"], max_seconds=GOLDEN_MAX_SECONDS)
    assert isinstance(result, tuple), result
    return result


def _plain(value: Any) -> Any:
    return {key: _plain(item) for key, item in value.items()} if isinstance(value, Mapping) else value


def _edited_rules(path: tuple[str, ...], value: Any) -> dict[str, Any]:
    rules = _plain(RULES_V1)
    table = rules
    for key in path[:-1]:
        table = table[key]
    table[path[-1]] = value
    return rules


def _dump(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _expected_form(performance: Performance) -> dict[str, Any]:
    return {
        "rules_id": performance.rules_id,
        "rules_sha256": performance.rules_sha256,
        "joins": list(performance.joins),
        "dropped_controls": list(performance.dropped_controls),
        "curves": {
            curve.name: {"interp": curve.interp, "points": [list(point) for point in curve.points]}
            for curve in performance.curves
        },
    }


def _random_raw(rng: random.Random) -> dict[str, Any]:
    tempo = rng.choice((30, 45, 60, 77, 90, 120, 160, 200, 240))
    beat = rng.choice((0, 0, 0.5, 1.0))
    notes = []
    for _ in range(rng.randint(1, 12)):
        beats = rng.choice((0.0625, 0.125, 0.25, 0.5, 0.75, 1, 1.5, 2, 4))
        marks = rng.sample(("accent", "tenuto"), rng.randint(0, 2)) + rng.choice(([], [], ["vibrato"], ["no_vibrato"]))
        notes.append(_note(rng.randint(55, 100), beat, beats, *marks, velocity=rng.randint(1, 127)))
        beat += beats * rng.choice((1, 1, 1, 1, 1.5, 0.5))
    if rng.random() < 0.3:
        rng.shuffle(notes)
    intent = {key: rng.choice(choices) for key, choices in INTENT_CHOICES.items() if rng.random() < 0.7}
    return _raw(notes, tempo=tempo, **intent)


def _random_overrides(rng: random.Random) -> dict[str, float] | None:
    if rng.random() < 0.5:
        return None
    names = rng.sample(RULE_NAMES, rng.randint(1, 3))
    return {name: rng.choice((0.0, 2.0, 0.5, 1.5, round(rng.uniform(0.0, 2.0), 2))) for name in names}


def _random_cases(count: int) -> list[tuple[_Take, dict[str, float] | None]]:
    rng = random.Random(1378)
    return [(_take(_random_raw(rng)), _random_overrides(rng)) for _ in range(count)]


def _all_cases() -> list[tuple[_Take, dict[str, float] | None]]:
    return [(_golden_take(name), None) for name in GOLDEN_NAMES] + _random_cases(200)


def _mappings(table: Mapping[str, Any]) -> Iterator[Mapping[str, Any]]:
    yield table
    for value in table.values():
        if isinstance(value, Mapping):
            yield from _mappings(value)


def _leaf_paths(table: Mapping[str, Any], prefix: tuple[str, ...] = ()) -> Iterator[tuple[str, ...]]:
    for key, value in table.items():
        if isinstance(value, Mapping):
            yield from _leaf_paths(value, (*prefix, key))
        else:
            yield (*prefix, key)


def test_golden_fixtures_are_the_eight_of_section_1b() -> None:
    assert sorted(path.stem for path in FIXTURE_DIR.glob("*.json")) == sorted(GOLDEN_NAMES)


@pytest.mark.parametrize("name", GOLDEN_NAMES)
def test_golden_curves_per_intent(name: str) -> None:
    golden = _golden(name)
    assert golden["name"] == name
    performance = perform(*_golden_take(name), controls=golden["controls"])
    assert _expected_form(performance) == golden["expected"]


def test_same_intent_and_rules_give_identical_curves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    take = _golden_take("captains_example")
    first = perform(*take, controls=CONTROL_NAMES)
    second = perform(*take, controls=CONTROL_NAMES)
    assert canonical_json(dataclasses.asdict(first)) == canonical_json(dataclasses.asdict(second))

    # A fresh import: a private copy of the module's source, imported and then reloaded, so no other test sees it.
    (tmp_path / "ad1378_performer_fresh.py").write_bytes(Path(performer.__file__).read_bytes())
    monkeypatch.syspath_prepend(str(tmp_path))
    fresh = importlib.import_module("ad1378_performer_fresh")
    try:
        fresh = importlib.reload(fresh)
        third = fresh.perform(*take, controls=CONTROL_NAMES)
        fresh_hash = fresh.RULES_SHA256
    finally:
        sys.modules.pop("ad1378_performer_fresh", None)
    assert canonical_json(dataclasses.asdict(third)) == canonical_json(dataclasses.asdict(first))
    assert fresh_hash == RULES_SHA256


def test_performer_never_changes_pitch_onset_duration_or_velocity() -> None:
    cases = _all_cases()
    assert len(cases) == 208
    assert any("accent" in marks for (_, interpretation), _ in cases for marks in interpretation.marks)  # the accent case is reached
    assert any(any(joined) for joined in (perform(*take, controls=CONTROL_NAMES).joins for take, _ in cases))
    for (phrase, interpretation), overrides in cases:
        before = (dataclasses.asdict(phrase), dataclasses.asdict(interpretation))
        performance = perform(phrase, interpretation, controls=CONTROL_NAMES, overrides=overrides)
        assert (dataclasses.asdict(phrase), dataclasses.asdict(interpretation)) == before
        wire = encode_play(phrase, performance)["notes"]
        assert [(note["pitch"], note["start_s"], note["dur_s"], note["vel"]) for note in wire] == [
            (note.pitch, note.start_s, note.dur_s, note.velocity) for note in phrase.notes
        ]
        assert [note["join"] for note in wire] == list(performance.joins)
    # The performance has no field that could carry a changed note, the tempo or the click.
    assert {field.name for field in dataclasses.fields(Performance)} == {
        "curves",
        "joins",
        "dropped_controls",
        "rules_id",
        "rules_sha256",
        "overrides",
    }


def test_rules_sha_pinned_to_rules_version() -> None:
    # bump RULES_VERSION and RULES_ID when this changes
    assert RULES_SHA256 == PINNED_RULES_SHA256
    assert (RULES_ID, RULES_VERSION) == ("violin/builtin/1", 1)
    assert hashlib.sha256(_dump(_plain(RULES_V1))).hexdigest() == RULES_SHA256


def test_rules_id_names_the_skill() -> None:
    assert RULES_ID == "violin/builtin/1"
    performance = perform(*_golden_take("plain_default"), controls=CONTROL_NAMES)
    assert performance.rules_id == summarise(performance)["rules"] == RULES_ID
    assert {_golden(name)["expected"]["rules_id"] for name in GOLDEN_NAMES} == {RULES_ID}


def test_rules_table_is_read_only() -> None:
    tables = list(_mappings(RULES_V1))
    assert len(tables) > 10  # the walk reached the nested levels
    for table in tables:
        assert type(table) is MappingProxyType
        with pytest.raises(TypeError):
            table["injected"] = 1.0  # type: ignore[index]
        with pytest.raises(TypeError):
            del table[next(iter(table))]  # type: ignore[attr-defined]
    leaves = [value for table in tables for value in table.values() if not isinstance(value, Mapping)]
    assert all(type(value) is float for value in leaves)
    assert not any(isinstance(value, (dict, list, set)) for table in tables for value in table.values())


def test_every_rule_has_k_within_bounds() -> None:
    assert K_BOUNDS == (0.0, 2.0)
    assert sorted(RULES_V1) == sorted(RULE_NAMES)
    for name, rule in RULES_V1.items():
        assert type(rule["k"]) is float, name
        assert K_BOUNDS[0] <= rule["k"] <= K_BOUNDS[1], name
        assert rule["k"] == 1.0, name


def test_override_changes_hash_and_is_recorded() -> None:
    take = _golden_take("marcato_accents")
    base = perform(*take, controls=CONTROL_NAMES)
    tuned = perform(*take, controls=CONTROL_NAMES, overrides={"vibrato_onset": 0.5, "accent": 1.5})
    assert base.rules_sha256 == RULES_SHA256
    assert base.overrides == ()
    assert tuned.overrides == (("accent", 1.5), ("vibrato_onset", 0.5))
    assert tuned.rules_id == RULES_ID
    resolved = _plain(RULES_V1)
    resolved["accent"]["k"] = 1.5
    resolved["vibrato_onset"]["k"] = 0.5
    assert tuned.rules_sha256 == hashlib.sha256(_dump(resolved)).hexdigest() != RULES_SHA256
    assert summarise(tuned)["overrides"] == {"accent": 1.5, "vibrato_onset": 0.5}
    # The override reached the curves, not only the record, and a different k is a different table.
    assert _curve(tuned, "vibrato_depth") != _curve(base, "vibrato_depth")
    assert _curve(tuned, "expression") != _curve(base, "expression")
    other = perform(*take, controls=CONTROL_NAMES, overrides={"vibrato_onset": 0.5, "accent": 1.4})
    assert other.rules_sha256 not in (tuned.rules_sha256, RULES_SHA256)
    # A whole number is recorded and hashed as the float it stands for; the shared table is never touched.
    whole = perform(*take, controls=CONTROL_NAMES, overrides={"accent": 1})
    assert whole.overrides == (("accent", 1.0),)
    assert hashlib.sha256(canonical_json(RULES_V1)).hexdigest() == RULES_SHA256


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"no_such_rule": 1.0}, "not a rule"),
        ({"": 1.0}, "not a rule"),
        ({3: 1.0}, "not a rule"),
        ({"accent": -0.01}, "from 0 to 2"),
        ({"accent": 2.01}, "from 0 to 2"),
        ({"accent": math.nan}, "from 0 to 2"),
        ({"accent": math.inf}, "from 0 to 2"),
        ({"accent": "1.0"}, "from 0 to 2"),
        ({"accent": True}, "from 0 to 2"),
        ({"accent": None}, "from 0 to 2"),
    ],
)
def test_override_out_of_bounds_or_unknown_rule_refused(overrides: dict[Any, Any], message: str) -> None:
    take = _golden_take("plain_default")
    with pytest.raises(ValueError, match=message):
        perform(*take, controls=CONTROL_NAMES, overrides=overrides)
    assert perform(*take, controls=CONTROL_NAMES, overrides={"accent": 0.0}).overrides == (("accent", 0.0),)
    assert perform(*take, controls=CONTROL_NAMES, overrides={"accent": 2.0}).overrides == (("accent", 2.0),)


def test_controls_absent_from_hello_are_dropped_and_listed() -> None:
    assert CONTROL_NAMES == ("bow_pressure", "expression", "vibrato_depth", "vibrato_rate")
    take = _golden_take("captains_example")
    full = perform(*take, controls=CONTROL_NAMES)
    assert [curve.name for curve in full.curves] == list(CONTROL_NAMES)
    assert full.dropped_controls == ()
    two = ("expression", "vibrato_depth")
    for controls in (list(two), tuple(reversed(two)), frozenset(two)):
        partial = perform(*take, controls=controls)
        assert [curve.name for curve in partial.curves] == ["expression", "vibrato_depth"]
        assert partial.dropped_controls == ("bow_pressure", "vibrato_rate")
        assert partial.curves == (_curve(full, "expression"), _curve(full, "vibrato_depth"))
        assert partial.joins == full.joins
    none = perform(*take, controls=[])
    assert none.curves == ()
    assert none.dropped_controls == CONTROL_NAMES
    assert none.joins == full.joins
    # A control the host names that the performer has no curve for is not an error and not a curve.
    extra = perform(*take, controls=[*CONTROL_NAMES, "reverb_send"])
    assert extra.curves == full.curves
    assert extra.dropped_controls == ()


def test_overrides_leave_the_callers_table_alone() -> None:
    rules = _plain(RULES_V1)
    perform(*_golden_take("plain_default"), controls=CONTROL_NAMES, rules=rules, overrides={"accent": 0.5})
    assert rules == _plain(RULES_V1)


def test_performance_and_curve_are_frozen() -> None:
    performance = perform(*_golden_take("plain_default"), controls=CONTROL_NAMES)
    with pytest.raises(dataclasses.FrozenInstanceError):
        performance.joins = ()  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        performance.curves[0].points = ()  # type: ignore[misc]


def test_point_caps_hold_at_max_notes() -> None:
    notes = [_note(60 + index % 12, 1 + index, 1) for index in range(MAX_NOTES)]
    phrase, interpretation = _take(_raw(notes, tempo=100))
    assert len(phrase.notes) == MAX_NOTES
    performance = perform(phrase, interpretation, controls=CONTROL_NAMES)
    sizes = {curve.name: len(curve.points) for curve in performance.curves}
    assert sizes == {"bow_pressure": 513, "expression": 1025, "vibrato_depth": 1025, "vibrato_rate": 1}
    assert max(sizes.values()) <= MAX_CURVE_POINTS
    assert sum(sizes.values()) <= MAX_PHRASE_CURVE_POINTS
    assert len(encode_play(phrase, performance)["curves"]) == 4  # the wire accepts it


def test_every_curve_has_a_point_at_zero_and_expression_is_positive_there() -> None:
    cases = _all_cases()
    assert any(min(note.start_s for note in take[0].notes) > 0.0 for take, _ in cases)  # some start after a rest
    for take, overrides in cases:
        performance = perform(*take, controls=CONTROL_NAMES, overrides=overrides)
        assert [curve.points[0][0] for curve in performance.curves] == [0.0, 0.0, 0.0, 0.0]
        if overrides is None:
            assert _curve(performance, "expression").points[0][1] > 0.0
    swell = perform(*_golden_take("swell"), controls=CONTROL_NAMES)
    for curve in swell.curves[:3]:
        assert curve.points[1][0] == 1.0  # the first note's onset
        assert curve.points[0][1] == curve.points[1][1]  # the time-0 point carries its value


def test_values_in_unit_range_and_times_non_decreasing() -> None:
    cases = _all_cases()
    assert any(note.dur_s < 0.06 for take, _ in cases for note in take[0].notes)  # notes shorter than an attack
    for (phrase, interpretation), overrides in cases:
        performance = perform(phrase, interpretation, controls=CONTROL_NAMES, overrides=overrides)
        for curve in performance.curves:
            times = [time_s for time_s, _ in curve.points]
            values = [value for _, value in curve.points]
            assert times == sorted(times), curve.name
            assert 0.0 <= times[0] and times[-1] <= phrase.total_s, curve.name
            assert all(0.0 <= value <= 1.0 for value in values), curve.name
            assert all(round(time_s, 6) == time_s for time_s in times), curve.name
            assert all(round(value, 4) == value for value in values), curve.name
            assert all(math.copysign(1.0, number) > 0.0 for number in (*times, *values)), curve.name


def test_joins_only_for_touching_legato_notes_without_accent() -> None:
    touching = [_note(60, 0, 1), _note(62, 1, 1), _note(64, 2, 1)]

    def joins(notes: list[dict[str, Any]], **intent: str) -> tuple[bool, ...]:
        return _perform(notes, tempo=60, **intent).joins

    assert joins(touching, articulation="legato") == (True, True, False)
    for articulation in ("detache", "staccato", "marcato"):
        assert joins(touching, articulation=articulation) == (False, False, False)
    assert joins(touching) == (False, False, False)
    # An accent on the next note asks for a new bow; an accent on a note itself does not stop it joining on.
    accented = [_note(60, 0, 1, "accent"), _note(62, 1, 1, "accent"), _note(64, 2, 1)]
    assert joins(accented, articulation="legato") == (False, True, False)
    # Touching means a gap of less than 1e-6 s, whichever way it lies.
    for beat, expected in ((1.0000005, True), (0.9999995, True), (1.000002, False), (0.999998, False), (2.0, False)):
        assert joins([_note(60, 0, 1), _note(62, beat, 1)], articulation="legato") == (expected, False), beat
    # The next note is the next in time, and the flags stay in the phrase's own order.
    unsorted = [_note(64, 2, 1), _note(60, 0, 1), _note(62, 1, 1)]
    assert joins(unsorted, articulation="legato") == (False, True, True)
    # Notes that start together are taken in pitch order: the low one comes first, and only the high one touches on.
    chord = [_note(67, 0, 1), _note(60, 0, 1), _note(64, 1, 1)]
    assert joins(chord, articulation="legato") == (True, False, False)
    # A touching legato pair of the same pitch is not joined, and the pair after it still is.
    assert joins([_note(60, 0, 1), _note(60, 1, 1), _note(62, 2, 1)], articulation="legato") == (False, True, False)


def test_same_pitch_touching_legato_pair_is_not_joined() -> None:
    same = [_note(62, 0, 1), _note(62, 1, 1)]
    assert _perform(same, tempo=60, articulation="legato").joins == (False, False)
    # The same pair at a different pitch is joined, up or down and across an octave, so the pitch is what stops it.
    for low, high in ((62, 64), (64, 62), (60, 72)):
        assert _perform([_note(low, 0, 1), _note(high, 1, 1)], tempo=60, articulation="legato").joins == (True, False)
    # The Captain's example repeats a pitch in six pairs; the other seven touching pairs are joined.
    performance = perform(*_golden_take("captains_example"), controls=CONTROL_NAMES)
    expected = (False, True, False, True, False, True, True, False, True, False, True, False, True, False)
    assert performance.joins == expected
    same_pitch = _perform(same, tempo=60, articulation="legato")
    wire = encode_play(_phrase(_raw(same, tempo=60, articulation="legato")), same_pitch)
    assert [note["join"] for note in wire["notes"]] == [False, False]


def test_vibrato_only_on_long_notes_by_default_and_marks_override() -> None:
    def vibrating(notes: list[dict[str, Any]], **kwargs: Any) -> list[bool]:
        phrase, interpretation = _take(_raw(notes, tempo=120, **kwargs.pop("intent", {})))
        depth = _curve(perform(phrase, interpretation, controls=CONTROL_NAMES, **kwargs), "vibrato_depth")
        return [
            any(value > 0.0 for time_s, value in depth.points if note.start_s <= time_s <= note.start_s + note.dur_s)
            for note in phrase.notes
        ]

    # 0.25 s, exactly the 0.5 s long-note limit, and 1.0 s, far enough apart for their depth points not to mix.
    def notes(first: tuple[str, ...] = (), last: tuple[str, ...] = ()) -> list[dict[str, Any]]:
        return [_note(60, 0, 0.5, *first), _note(62, 3, 1), _note(64, 6, 2, *last)]

    assert vibrating(notes()) == [False, True, True]
    assert vibrating(notes(), intent={"vibrato": "all"}) == [True, True, True]
    assert vibrating(notes(), intent={"vibrato": "none"}) == [False, False, False]
    assert vibrating(notes(first=("vibrato",), last=("no_vibrato",))) == [True, True, False]
    assert vibrating(notes(first=("vibrato",)), intent={"vibrato": "none"}) == [False, False, False]
    assert vibrating(notes(last=("no_vibrato",)), intent={"vibrato": "all"}) == [True, True, False]
    assert vibrating(notes(), rules=_edited_rules(("vibrato_onset", "long_note_s"), 0.8)) == [False, False, True]


def test_summary_hashes_match_curves() -> None:
    controls = ["expression", "vibrato_depth", "vibrato_rate"]
    performance = perform(*_golden_take("marcato_accents"), controls=controls, overrides={"accent": 1.5})
    summary = summarise(performance)
    keys = ["rules", "rules_version", "rules_sha256", "overrides", "joins", "dropped_controls", "curves"]
    assert list(summary) == keys
    assert summary["rules"] == performance.rules_id == RULES_ID
    assert summary["rules_version"] == RULES_VERSION
    assert summary["rules_sha256"] == performance.rules_sha256 != RULES_SHA256
    assert summary["overrides"] == {"accent": 1.5}
    assert summary["dropped_controls"] == ["bow_pressure"]
    assert list(summary["curves"]) == ["expression", "vibrato_depth", "vibrato_rate"]
    for curve in performance.curves:
        values = [value for _, value in curve.points]
        independent = hashlib.sha256(_dump([list(point) for point in curve.points])).hexdigest()
        assert summary["curves"][curve.name] == {
            "interp": curve.interp,
            "points": len(curve.points),
            "min": min(values),
            "max": max(values),
            "sha256": independent,
        }
        assert curve_sha256(curve) == independent
    assert len({entry["sha256"] for entry in summary["curves"].values()}) == 3
    first = performance.curves[0]
    last_time, last_value = first.points[-1]
    moved = Curve(first.name, first.interp, (*first.points[:-1], (last_time, last_value + 0.0001)))
    assert curve_sha256(moved) != curve_sha256(first)
    # The joins the record counts are the joined notes, not the notes.
    legato = summarise(perform(*_golden_take("captains_example"), controls=CONTROL_NAMES))
    assert legato["joins"] == 7
    json.dumps(legato, allow_nan=False)


def test_module_imports_stdlib_only() -> None:
    tree = ast.parse(Path(performer.__file__).read_text(encoding="utf-8"))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None, "no relative imports"
            assert all(alias.name != "*" for alias in node.names), "no wildcard imports"
            modules.append(node.module)
    assert "hashlib" in modules  # the walk found the imports
    for module in modules:
        assert module in ("probos.audio.expressive.phrase", "probos.skills.violin.intent") or module.split(".")[0] in sys.stdlib_module_names, module


def test_performance_feeds_encode_play() -> None:
    phrase, interpretation = _golden_take("captains_example")
    performance = perform(phrase, interpretation, controls=["expression", "vibrato_depth"])
    wire = encode_play(phrase, performance)
    assert [curve["name"] for curve in wire["curves"]] == ["expression", "vibrato_depth"]
    assert [note["join"] for note in wire["notes"]] == list(performance.joins)
    assert sum(note["join"] for note in wire["notes"]) == 7
    for on_wire, curve in zip(wire["curves"], performance.curves, strict=True):
        assert on_wire == {"name": curve.name, "interp": curve.interp, "points": [list(p) for p in curve.points]}
    json.dumps(wire, allow_nan=False)


def test_canonical_json_is_sorted_compact_ascii_and_refuses_nan() -> None:
    text = canonical_json({"b": [1, 2.5], "a": {"d": None, "c": "\u00e9"}})
    assert text == b'{"a":{"c":"\\u00e9","d":null},"b":[1,2.5]}'
    assert canonical_json(MappingProxyType({"z": MappingProxyType({"y": 1.0})})) == b'{"z":{"y":1.0}}'
    for bad in (math.nan, math.inf, {"x": -math.inf}):
        with pytest.raises(ValueError):
            canonical_json(bad)
    with pytest.raises(TypeError):
        canonical_json({1, 2})


def test_empty_phrase_is_refused() -> None:
    phrase, interpretation = _take(_raw([_note(60, 0, 1)]))
    with pytest.raises(ValueError, match="at least one note"):
        perform(dataclasses.replace(phrase, notes=()), interpretation, controls=CONTROL_NAMES)


def test_marks_that_do_not_match_the_notes_are_refused() -> None:
    phrase, interpretation = _take(_raw([_note(60, 0, 1), _note(62, 1, 1, "accent")]))
    assert interpretation.marks == ((), ("accent",))
    for marks in ((), ((),), ((), ("accent",), ())):
        with pytest.raises(ValueError, match="holds marks for"):
            perform(phrase, dataclasses.replace(interpretation, marks=marks), controls=CONTROL_NAMES)
    assert perform(phrase, interpretation, controls=CONTROL_NAMES).joins == (False, False)


def test_note_order_in_the_phrase_does_not_change_the_curves() -> None:
    notes = [
        _note(60, 0, 1),
        _note(64, 1, 2),
        _note(67, 1, 1),
        _note(65, 3, 0.5),
        _note(62, 3.5, 1, "accent"),
        _note(70, 4.5, 1),
    ]
    intent = {"articulation": "legato", "shape": "crescendo", "shape_amount": "strong"}
    reference = _perform(notes, tempo=90, **intent)
    assert reference.joins == (True, False, False, False, True, False)  # touching pairs, one stopped by an accent
    rng = random.Random(1378)
    for _ in range(12):
        order = list(range(len(notes)))
        rng.shuffle(order)
        shuffled = _perform([notes[index] for index in order], tempo=90, **intent)
        assert shuffled.curves == reference.curves
        assert shuffled.joins == tuple(reference.joins[index] for index in order)


def test_tied_notes_give_the_same_curves_in_any_input_order() -> None:
    # Pairs tied on onset and pitch: by velocity only, by marks only, and (last in time) by length alone, which
    # moves the shaping span's end.
    notes = [
        _note(65, 0, 1, velocity=40),
        _note(65, 0, 1, velocity=110),
        _note(69, 1, 1),
        _note(69, 1, 1, "accent"),
        _note(60, 2, 0.5),
        _note(62, 3, 1),
        _note(62, 3, 2),
    ]
    intent = {"articulation": "legato", "shape": "crescendo", "shape_amount": "strong"}

    def outcome(order: tuple[int, ...]) -> tuple[bytes, dict[Any, bool]]:
        phrase, interpretation = _take(_raw([notes[index] for index in order], tempo=60, **intent))
        performance = perform(phrase, interpretation, controls=CONTROL_NAMES)
        curves = canonical_json([dataclasses.asdict(curve) for curve in performance.curves])
        return curves, dict(zip(zip(phrase.notes, interpretation.marks), performance.joins))

    reference_curves, reference_joins = outcome(tuple(range(len(notes))))
    assert len(reference_joins) == len(notes) and {True, False} <= set(reference_joins.values())
    for order in itertools.permutations(range(len(notes))):
        curves, joins = outcome(order)
        assert curves == reference_curves, order
        assert joins == reference_joins, order


def _assert_reset_holds(points: tuple[tuple[float, float], ...], cut: float) -> None:
    # The cut note's own last point may sit at the cut itself; the next note's reset follows it there, and nothing
    # positive comes after.
    assert [value for time_s, value in points if time_s == cut][-1] == 0.0
    assert all(value == 0.0 for time_s, value in points if time_s > cut)
    assert points[-1][1] == 0.0


@pytest.mark.parametrize("articulation", sorted(RULES_V1["note_envelope"]["articulations"]))
def test_a_note_ending_a_rounding_step_after_the_next_onset_keeps_the_next_notes_vibrato_reset(
    articulation: str,
) -> None:
    # In decimal 0.03 + 3.12 is 3.15, but the first note ends one float unit after the second one starts, and the
    # two round to different microseconds.
    notes = [_note(62, 0.03, 3.12), _note(64, 3.15, 2, "no_vibrato")]
    performance = _perform(notes, tempo=128, articulation=articulation, vibrato="all")
    first, second = _phrase(_raw(notes, tempo=128)).notes
    assert first.start_s + first.dur_s > second.start_s
    assert round(first.start_s + first.dur_s, 6) != round(second.start_s, 6)
    points = _curve(performance, "vibrato_depth").points
    _assert_reset_holds(points, round(second.start_s, 6))
    if articulation == "legato":
        assert performance.joins[0] is True


def test_a_note_overlapping_the_next_does_not_leak_its_vibrato_end_point() -> None:
    long_first = _curve(
        _perform([_note(60, 0, 2), _note(62, 1, 1, "no_vibrato")], articulation="marcato", vibrato="all"),
        "vibrato_depth",
    ).points
    _assert_reset_holds(long_first, 0.5)
    # The limit follows time order, not the order the notes were written in.
    swapped = _curve(
        _perform([_note(62, 1, 1, "no_vibrato"), _note(60, 0, 2)], articulation="marcato", vibrato="all"),
        "vibrato_depth",
    ).points
    assert swapped == long_first
    # The second onset falls inside the first note's ramp (0.2 s to 0.55 s) and inside its delay: the first note
    # is clipped there, to the ramp's value at the cut (0.45 * 0.1 / 0.35 = 0.1286) and to 0.0, and the second
    # note's reset follows at the same time.
    in_ramp = _curve(
        _perform([_note(60, 0, 1), _note(62, 0.6, 1, "no_vibrato")], vibrato="all"), "vibrato_depth"
    ).points
    assert in_ramp == ((0.0, 0.0), (0.2, 0.0), (0.3, 0.1286), (0.3, 0.0))
    in_delay = _curve(
        _perform([_note(60, 0, 1), _note(62, 0.2, 1, "no_vibrato")], vibrato="all"), "vibrato_depth"
    ).points
    assert in_delay == ((0.0, 0.0), (0.1, 0.0), (0.1, 0.0))


@pytest.mark.parametrize("articulation", sorted(RULES_V1["note_envelope"]["articulations"]))
def test_a_note_ending_a_rounding_step_after_the_next_onset_keeps_the_next_notes_attack_on_every_curve(
    articulation: str,
) -> None:
    notes = [_note(62, 0.03, 3.12), _note(64, 3.15, 2, "no_vibrato")]
    first, second = _phrase(_raw(notes, tempo=128)).notes
    assert first.start_s + first.dur_s > second.start_s
    assert round(first.start_s + first.dur_s, 6) != round(second.start_s, 6)
    cut = round(second.start_s, 6)
    envelope = RULES_V1["note_envelope"]["articulations"][articulation]
    attack_end = round(second.start_s + envelope["attack_s"], 6)
    intent = {"articulation": articulation, "dynamics": "mf", "shape": "steady", "vibrato": "all"}
    ulp = _perform(notes, tempo=128, **intent)
    # The same two notes touching exactly in floating point: the cut note's end and the next onset are one instant.
    exact = _perform([_note(62, 0, 3.0), _note(64, 3.0, 2, "no_vibrato")], tempo=120, **intent)

    def at_cut(performance: Performance, name: str, time_s: float) -> float:
        return [value for t, value in _curve(performance, name).points if t == time_s][-1]

    for name in ("expression", "bow_pressure"):
        assert at_cut(ulp, name, cut) == at_cut(exact, name, 1.5), name
    # The first note's release value (steady target 0.56 times release_to) must not reappear inside the next attack;
    # legato joins the pair, so its release value is the onset value and there is nothing to tell apart.
    onset_value = at_cut(ulp, "expression", cut)
    first_release = round(0.56 * envelope["release_to"], 4)
    if articulation != "legato":
        assert first_release != onset_value
        stale = [point for point in _curve(ulp, "expression").points if cut < point[0] < attack_end]
        assert first_release not in [value for _, value in stale]
    # The bow curve's next point after the cut is the second note's own end: nothing of the first note follows it.
    after_cut = [point for point in _curve(ulp, "bow_pressure").points if point[0] > cut]
    assert after_cut[0][0] == round(second.start_s + second.dur_s, 6)


@pytest.mark.parametrize("articulation", sorted(RULES_V1["note_envelope"]["articulations"]))
def test_a_tenuto_note_ending_a_rounding_step_after_the_next_onset_keeps_the_next_notes_attack(
    articulation: str,
) -> None:
    # Tenuto puts the release start at the note's raw end, one float unit after the next onset here.
    notes = [_note(62, 0.03, 3.12, "tenuto"), _note(64, 3.15, 2)]
    phrase, interpretation = _take(_raw(notes, tempo=128))
    first, second = phrase.notes
    assert "tenuto" in interpretation.marks[0]
    assert first.start_s + first.dur_s > second.start_s
    assert round(first.start_s + first.dur_s, 6) != round(second.start_s, 6)
    cut = round(second.start_s, 6)
    attack_s = RULES_V1["note_envelope"]["articulations"][articulation]["attack_s"]
    intent = {"articulation": articulation, "dynamics": "mf", "shape": "steady", "vibrato": "none"}
    ulp = _curve(_perform(notes, tempo=128, **intent), "expression").points
    # The same two notes touching exactly in floating point: the cut note's end and the next onset are one instant.
    exact = _curve(
        _perform([_note(62, 0, 3.0, "tenuto"), _note(64, 3.0, 2)], tempo=120, **intent), "expression"
    ).points
    at_cut = [value for time_s, value in ulp if time_s == cut]
    assert at_cut[-1] == [value for time_s, value in exact if time_s == 1.5][-1]
    # The next point is the second note's attack end (its release start when the attack is instantaneous).
    after_cut = [point for point in ulp if point[0] > cut]
    next_time = round(second.start_s + (attack_s or second.dur_s), 6)
    assert after_cut[0][0] == next_time
    assert after_cut[0][1] == [value for time_s, value in exact if time_s > 1.5][0]


def test_a_note_shorter_than_its_attack_leaves_no_point_inside_the_next_note() -> None:
    # 120 bpm, detache: the first note runs 0 to 0.05 s, its attack would end at 0.06 s, after the second onset at
    # 0.05 s. Steady mf: T = 0.56; the onset value is 0.56 * (1 - 0.30) = 0.392 and the release value 0.56 * 0.85 =
    # 0.476; the release starts at 0.85 of the note (0.0425 s). The second note runs 0.05 to 1.05 s: attack end 0.11,
    # release start 0.05 + 0.85 * 1.0 = 0.9.
    notes = [_note(60, 0, 0.1), _note(62, 0.1, 2)]
    first, second = _phrase(_raw(notes)).notes
    assert first.start_s + RULES_V1["note_envelope"]["articulations"]["detache"]["attack_s"] > second.start_s
    performance = _perform(notes, articulation="detache", dynamics="mf", shape="steady", vibrato="none")
    assert _curve(performance, "expression").points == (
        (0.0, 0.392), (0.0425, 0.56), (0.05, 0.476), (0.05, 0.392), (0.11, 0.56), (0.9, 0.56), (1.05, 0.476)
    )


def test_a_note_shorter_than_its_attack_keeps_its_points_when_the_next_note_is_far() -> None:
    # The same first note with the second one a whole beat later (0.5 s): nothing limits the first note, so its
    # attack end stays at 0.06 s, after its own end at 0.05 s. The second note runs 0.5 to 1.5 s.
    notes = [_note(60, 0, 0.1), _note(62, 1, 2)]
    performance = _perform(notes, articulation="detache", dynamics="mf", shape="steady", vibrato="none")
    assert _curve(performance, "expression").points == (
        (0.0, 0.392), (0.0425, 0.56), (0.05, 0.476), (0.06, 0.56), (0.5, 0.392), (0.56, 0.56), (1.35, 0.56), (1.5, 0.476)
    )


def test_a_short_note_cut_inside_its_attack_takes_its_attack_value_at_the_cut_not_at_the_attack_end() -> None:
    # 120 bpm, detache, crescendo over 0 to 1.055 s: T(t) = 0.56 + 0.15 * (t / 1.055 - 0.5). The first note ends at
    # 0.05 s and the second starts at 0.055 s, inside the first note's attack (0.06 s): the first note's attack-end
    # point is cut to 0.055 s and takes T(0.055) = 0.4928, not T(0.06) = 0.4935. Its other points are T(0.05) * 0.85
    # = 0.4183 at its end and T(0.0425) = 0.4910 at its release start. The last point is 0.635 * 0.85 = 0.53975, a
    # rounding tie that floating point puts at 0.5397.
    notes = [_note(60, 0, 0.1), _note(62, 0.11, 2)]
    performance = _perform(
        notes, articulation="detache", dynamics="mf", shape="crescendo", shape_amount="moderate", vibrato="none"
    )
    assert _curve(performance, "expression").points == (
        (0.0, 0.3395), (0.0425, 0.491), (0.05, 0.4183), (0.055, 0.4928),
        (0.055, 0.345), (0.115, 0.5014), (0.905, 0.6137), (1.055, 0.5397),
    )


def test_a_note_overlapping_the_next_gives_up_its_end_point_to_the_cut_on_expression_and_bow() -> None:
    # 120 bpm: the first note runs 0 to 1.0 s, the second 0.5 to 1.0 s, crescendo over the whole 1.0 s: T(t) is
    # 0.56 + 0.15 * (t - 0.5) with mf as the base. Marcato: attack 0.03 s from 1.0, release at 0.4 to 0.7.
    notes = [_note(60, 0, 2), _note(62, 1, 1)]
    performance = _perform(
        notes, articulation="marcato", dynamics="mf", shape="crescendo", shape_amount="moderate", vibrato="none"
    )
    assert _curve(performance, "expression").points == (
        (0.0, 0.485), (0.03, 0.4895), (0.4, 0.545), (0.5, 0.392), (0.5, 0.56), (0.53, 0.5645), (0.7, 0.59), (1.0, 0.4445)
    )
    # Bow: 0.5 + 0.3 * (T - 0.56); the first note's end is the cut at 0.5 s, not 1.0 s.
    assert _curve(performance, "bow_pressure").points == (
        (0.0, 0.4775), (0.5, 0.5), (0.5, 0.5), (1.0, 0.5225)
    )
    swapped = _perform(
        notes[::-1], articulation="marcato", dynamics="mf", shape="crescendo", shape_amount="moderate", vibrato="none"
    )
    assert swapped.curves == performance.curves


def test_simultaneous_notes_are_not_limited_by_each_other_in_the_depth_curve() -> None:
    # Expected points computed by hand from the rule table: onset 0, delay 0.2 s, ramp to 0.55 s, medium width 0.45,
    # end 1.0 s (2 beats at 120); each note brings its own four points and the sort keeps both sets.
    points = _curve(_perform([_note(60, 0, 2), _note(62, 0, 2)], vibrato="all"), "vibrato_depth").points
    assert points == (
        (0.0, 0.0), (0.0, 0.0), (0.2, 0.0), (0.2, 0.0), (0.55, 0.45), (0.55, 0.45), (1.0, 0.45), (1.0, 0.45)
    )


def test_click_and_count_in_do_not_change_the_curves() -> None:
    raw = _golden("captains_example")["phrase"]
    reference = perform(*_take(raw), controls=CONTROL_NAMES)
    for change in ({"click": False}, {"count_in_beats": 0}, {"count_in_beats": 8, "click": False}):
        assert perform(*_take({**raw, **change}), controls=CONTROL_NAMES) == reference, change


def test_shape_runs_from_the_first_onset_to_the_end_of_the_last_note_in_time_order() -> None:
    # A long first note outlasts the last note to start; the shape still ends where that last note ends (3.0 s).
    notes = [_note(60, 0, 8), _note(62, 2, 1)]
    bow = _curve(_perform(notes, tempo=60, shape="crescendo", shape_amount="strong"), "bow_pressure")
    # T = 0.56 -/+ 0.125 at the ends of the span, and bow = 0.50 + 0.30 * (T - 0.56).
    assert bow.points[0] == (0.0, 0.4625)
    assert (3.0, 0.5375) in bow.points


def test_a_note_with_no_length_in_floating_point_gives_a_shapeless_span_not_an_error() -> None:
    notes = [_note(60, 1000, 1e-18)]
    shaped = _perform(notes, tempo=240, shape="crescendo", shape_amount="strong")
    assert shaped.curves == _perform(notes, tempo=240).curves


def _loud_and_plain_pairs() -> list[Any]:
    plain = [_note(62, 0, 1), _note(64, 1, 1), _note(66, 2, 2)]
    accented = [_note(62, 0, 1), _note(64, 1, 1, "accent"), _note(66, 2, 2)]
    return [
        ("dynamic_level", "expression", plain, {"dynamics": "ff"}, plain, {"dynamics": "mf"}),
        ("phrase_shape", "expression", plain, {"shape": "crescendo", "shape_amount": "strong"}, plain, {}),
        ("accent", "expression", accented, {}, plain, {}),
        ("bow_coupling", "bow_pressure", plain, {"dynamics": "ff", "bow": "firm"}, plain, {"bow": "firm"}),
        ("vibrato_rate", "vibrato_rate", plain, {"vibrato_speed": "fast"}, plain, {}),
    ]


@pytest.mark.parametrize(
    ("rule", "curve", "notes", "intent", "plain_notes", "plain_intent"),
    _loud_and_plain_pairs(),
    ids=[pair[0] for pair in _loud_and_plain_pairs()],
)
def test_override_of_zero_disables_the_rule(
    rule: str,
    curve: str,
    notes: list[Any],
    intent: dict[str, str],
    plain_notes: list[Any],
    plain_intent: dict[str, str],
) -> None:
    enabled = _curve(_perform(notes, **intent), curve)
    disabled = _curve(_perform(notes, overrides={rule: 0.0}, **intent), curve)
    plain = _curve(_perform(plain_notes, **plain_intent), curve)
    assert enabled != plain  # the intent asks for something, so equality below is not empty
    assert disabled == plain


def test_override_of_zero_removes_envelope_dips_and_vibrato_depth() -> None:
    notes = [_note(62, 0, 1), _note(64, 1, 2)]
    assert {value for _, value in _curve(_perform(notes), "expression").points} != {0.56}
    flat = _perform(notes, overrides={"note_envelope": 0.0})
    assert {value for _, value in _curve(flat, "expression").points} == {0.56}
    silent = _perform(notes, overrides={"vibrato_onset": 0.0})
    assert {value for _, value in _curve(silent, "vibrato_depth").points} == {0.0}


def test_a_joined_pair_has_no_dip_even_when_the_legato_envelope_has_one() -> None:
    dipping = {"attack_s": 0.05, "attack_from": 0.5, "release_at": 0.9, "release_to": 0.5}
    rules = _edited_rules(("note_envelope", "articulations", "legato"), dipping)
    notes = [_note(60, 0, 1), _note(62, 1, 1), _note(64, 2, 1, "accent")]
    performance = _perform(notes, tempo=60, rules=rules, articulation="legato")
    assert performance.joins == (True, False, False)
    assert performance.rules_sha256 != RULES_SHA256

    def at(time_s: float) -> list[float]:
        return [value for point_time, value in _curve(performance, "expression").points if point_time == time_s]

    assert at(1.0) == [0.56, 0.56]  # joined: no dip between the notes
    assert at(2.0) == [0.28, 0.4]  # an accent asks for a new bow: the first note releases, the next attacks


@pytest.mark.parametrize("path", sorted(_leaf_paths(RULES_V1)), ids=lambda path: ".".join(path))
def test_every_rules_value_moves_a_golden_fixture(path: tuple[str, ...]) -> None:
    leaf: Any = RULES_V1
    for key in path:
        leaf = leaf[key]
    edited = _edited_rules(path, leaf + 0.01)
    moved = False
    for name in GOLDEN_NAMES:
        golden = _golden(name)
        performance = perform(*_golden_take(name), controls=golden["controls"], rules=edited)
        moved = moved or _expected_form(performance)["curves"] != golden["expected"]["curves"]
    if path in INERT_UNDER_V1:
        assert not moved, f"{'.'.join(path)} now shows in a curve: drop it from INERT_UNDER_V1"
    else:
        assert moved, f"no golden fixture exercises {'.'.join(path)}"
