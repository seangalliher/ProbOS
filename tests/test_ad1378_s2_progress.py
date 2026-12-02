"""AD-1378 S2 L1: progress across lessons (pure). Contract section 6 of prompts/ad-1378-s2-the-lesson-loop.md."""

from __future__ import annotations

import ast
import copy
import json
import statistics
import sys
from dataclasses import dataclass
from datetime import timedelta, timezone
from pathlib import Path
from types import MappingProxyType, SimpleNamespace
from typing import Any

import pytest

from probos.skills.violin import progress as progress_module
from probos.skills.violin.progress import CAVEAT, ONSET_SAME_MS, STATS_KEYS, lesson_stats, progress

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "ad1378_s2_comparisons.json").read_text(encoding="utf-8"))
HEARD = FIXTURE["phrase"]["heard"]
CASES = FIXTURE["cases"]
UTC_MINUS_7 = timezone(timedelta(hours=-7))
TIMELINE_A = "1a2b3c4d-0000-4000-8000-00000000000a"
TIMELINE_B = "5e6f7a8b-0000-4000-8000-00000000000b"


def _stats(case: str) -> dict[str, Any]:
    return lesson_stats(HEARD, CASES[case]["attempt"], CASES[case]["comparison"])


def _assert_stats(got: dict[str, Any], want: dict[str, Any]) -> None:
    assert list(got) == list(want)
    for key, value in want.items():
        if isinstance(value, float):
            assert got[key] == pytest.approx(value, abs=1e-5), key
        else:
            assert got[key] == value, key


def _comparison(matched: list[tuple[int, int]], *, missed=(), extra=(), onset_median=None, onset_max=None) -> dict:
    """An as_record()-shaped comparison for hand-built phrases; the figures progress reads come from `summary`."""
    return {
        "offset_s": 0.0,
        "matched": [
            {"model_index": m, "attempt_index": a, "cents_error": 0.0, "onset_error_ms": 0.0, "dur_ratio": 1.0}
            for m, a in matched
        ],
        "missed": list(missed),
        "extra": list(extra),
        "summary": {
            "n_model": len(matched) + len(missed),
            "n_attempt": len(matched) + len(extra),
            "n_matched": len(matched),
            "median_abs_cents": 0.0,
            "median_abs_onset_ms": onset_median,
            "max_abs_onset_ms": onset_max,
        },
    }


def _notes(pitches: list[int], starts: list[float]) -> tuple[list[dict], list[dict]]:
    heard = [{"midi": p, "start_s": s} for p, s in zip(pitches, starts)]
    played = [{"pitch": p, "start_s": s} for p, s in zip(pitches, starts)]
    return heard, played


def _round(number: int, *, attempt: dict | None = None, retry: dict | None = None, completed: bool = True) -> dict:
    return {
        "round": number,
        "completed": completed,
        "attempt": None if attempt is None else {"measured": {"stats": attempt}},
        "retry": None if retry is None else {"measured": {"stats": retry}},
    }


def _lesson(
    day: int,
    *,
    errors: int | None = 0,
    onset: float | None = 10.0,
    timeline: str | None = TIMELINE_A,
    phrase_key: str = "twinkle-1",
    retention_errors: int | None = None,
    rounds: list[dict] | None = None,
    status: str = "closed",
    stasis: bool = False,
    started_at: str | None = None,
) -> dict[str, Any]:
    if rounds is None:
        rounds = [_round(1, attempt={"note_errors": errors, "median_abs_onset_ms": onset})]
    lesson: dict[str, Any] = {
        "lesson_id": f"lesson-202611{day:02d}T200000Z-{day:08x}",
        "phrase_key": phrase_key,
        "timeline_id": timeline,
        "started_at": started_at or f"2026-11-{day:02d}T20:00:00Z",
        "status": status,
        "rounds": rounds,
        "retention": None,
        "start_check": {"stasis_before": stasis},
    }
    if retention_errors is not None:
        lesson["retention"] = {"status": "measured", "measured": {"stats": {"note_errors": retention_errors}}}
    return lesson


def _direction(lessons: list[dict], key: str, **kwargs: Any) -> str:
    return progress(lessons, phrase_key="twinkle-1", timeline_id=TIMELINE_A, **kwargs)["direction"][key]


def test_wrong_note_is_semitone_mismatch() -> None:
    wrong = _stats("one_wrong_note")
    assert (wrong["wrong_notes"], wrong["missed"], wrong["extra"], wrong["note_errors"]) == (1, 0, 0, 1)
    assert wrong["note_accuracy"] == pytest.approx(6 / 7)

    # The premise: two heard notes sit more than 25 cents from their names, and the answer matches them all.
    assert sum(1 for m in CASES["all_right"]["comparison"]["matched"] if abs(m["cents_error"]) > 25) == 2
    right = _stats("all_right")
    assert (right["wrong_notes"], right["note_errors"], right["note_accuracy"]) == (0, 0, 1.0)


def test_right_note_cents_is_captains_intonation() -> None:
    right = _stats("all_right")
    summary = CASES["all_right"]["comparison"]["summary"]
    assert right["median_abs_cents_incl_captain_intonation"] == summary["median_abs_cents"] == 9.0
    assert right["note_errors"] == 0

    moved = copy.deepcopy(CASES["all_right"]["comparison"])
    moved["summary"]["median_abs_cents"] = 40.0
    for pair in moved["matched"]:
        pair["cents_error"] += 30.0
    after = lesson_stats(HEARD, CASES["all_right"]["attempt"], moved)
    assert after["median_abs_cents_incl_captain_intonation"] == 40.0
    drop = "median_abs_cents_incl_captain_intonation"
    assert {k: v for k, v in after.items() if k != drop} == {k: v for k, v in right.items() if k != drop}


def test_note_errors_count_missed_and_extra() -> None:
    missed, extra, every = _stats("one_missed"), _stats("one_extra"), _stats("wrong_missed_extra")
    assert (missed["wrong_notes"], missed["missed"], missed["extra"], missed["note_errors"]) == (0, 1, 0, 1)
    assert (extra["wrong_notes"], extra["missed"], extra["extra"], extra["note_errors"]) == (0, 0, 1, 1)
    assert (every["wrong_notes"], every["missed"], every["extra"], every["note_errors"]) == (1, 1, 1, 3)
    # accuracy is of the model's notes: a missed or wrong note costs, an extra one does not
    assert missed["note_accuracy"] == pytest.approx(6 / 7)
    assert extra["note_accuracy"] == 1.0
    assert every["note_accuracy"] == pytest.approx(5 / 7)
    silent = _stats("silent")
    assert (silent["missed"], silent["note_errors"], silent["note_accuracy"]) == (7, 7, 0.0)
    assert silent["median_abs_onset_ms"] is None and silent["tempo_ratio"] is None


def test_progress_uses_first_attempt() -> None:
    rounds = [
        _round(2, attempt={"note_errors": 2, "median_abs_onset_ms": 60.0}, retry={"note_errors": 0}),
        _round(1, attempt={"note_errors": 3, "median_abs_onset_ms": 90.0}, retry={"note_errors": 1}),
        _round(3, attempt={"note_errors": 1, "median_abs_onset_ms": 30.0}, retry={"note_errors": 0}),
    ]
    row = progress([_lesson(10, rounds=rounds)], phrase_key="twinkle-1", timeline_id=TIMELINE_A)["rows"][0]
    assert row["first_attempt"] == {"note_errors": 3, "median_abs_onset_ms": 90.0}
    assert row["clean_retries"] == 2

    # round 1 without an attempt is null, even though a later round has one
    no_first = [_round(1, attempt=None), _round(2, attempt={"note_errors": 1, "median_abs_onset_ms": 5.0})]
    row = progress([_lesson(11, rounds=no_first)], phrase_key="twinkle-1", timeline_id=TIMELINE_A)["rows"][0]
    assert row["first_attempt"] is None


def test_progress_median_resists_one_outlier() -> None:
    starts = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    heard, played = _notes([60] * 6, starts)
    played[2]["start_s"] = 1.125  # one note late by an eighth of a second
    stats = lesson_stats(heard, played, _comparison([(i, i) for i in range(6)], onset_median=0.0, onset_max=125.0))
    # the two intervals around the late note are off by 25 percent each; the other three are exact
    assert stats["median_abs_ioi_error_pct"] == 0.0
    assert stats["tempo_ratio"] == 1.0


def test_direction_words_and_onset_tolerance() -> None:
    def errors(*values: int) -> list[dict]:
        return [_lesson(day, errors=value) for day, value in enumerate(values, start=1)]

    def onsets(*values: float) -> list[dict]:
        return [_lesson(day, onset=value) for day, value in enumerate(values, start=1)]

    assert ONSET_SAME_MS == 25
    assert _direction(errors(3, 2, 1), "note_errors") == "fell"
    assert _direction(errors(1, 2, 3), "note_errors") == "rose"
    assert _direction(errors(1, 1, 1), "note_errors") == "unchanged"
    assert _direction(errors(2, 5, 2), "note_errors") == "unchanged"  # the first and the last, not the path
    assert _direction(errors(3, 0), "note_errors") == "fell"
    assert _direction(errors(0, 1), "note_errors") == "rose"

    assert _direction(onsets(100.0, 80.0, 60.0), "median_abs_onset_ms") == "fell"
    assert _direction(onsets(60.0, 80.0, 100.0), "median_abs_onset_ms") == "rose"
    assert _direction(onsets(100.0, 90.0, 75.0), "median_abs_onset_ms") == "unchanged"  # exactly 25 ms
    assert _direction(onsets(75.0, 90.0, 100.0), "median_abs_onset_ms") == "unchanged"
    assert _direction(onsets(100.0, 90.0, 74.9), "median_abs_onset_ms") == "fell"  # 25.1 ms
    assert _direction(onsets(75.0, 100.1), "median_abs_onset_ms") == "rose"

    retention = [_lesson(1), _lesson(2, retention_errors=2), _lesson(3, retention_errors=0)]
    assert _direction(retention, "retention_note_errors") == "fell"
    assert _direction([_lesson(1), _lesson(2, retention_errors=1)], "retention_note_errors") == "insufficient"


def test_insufficient_with_one_lesson() -> None:
    insufficient = "insufficient"
    expected = {"note_errors": insufficient, "median_abs_onset_ms": insufficient, "retention_note_errors": insufficient}
    one = progress([_lesson(1, errors=3)], phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    assert one["direction"] == expected
    assert len(one["rows"]) == 1

    none = progress([], phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    assert (none["rows"], none["direction"]) == ([], expected)

    # a lesson with no round-1 attempt, or an empty model, adds no value to a series
    gaps = [_lesson(1, errors=3), _lesson(2, errors=None, onset=None), _lesson(3, rounds=[])]
    assert progress(gaps, phrase_key="twinkle-1", timeline_id=TIMELINE_A)["direction"] == expected


def test_ioi_error_ignores_tempo() -> None:
    steady = [0.0, 0.5, 1.0, 1.5]
    slow = [0.0, 0.5625, 1.125, 1.6875]  # 12.5 percent slower, every interval alike
    heard, played = _notes([60, 62, 64, 65], steady)
    for note, start in zip(played, slow):
        note["start_s"] = start
    pairs = [(i, i) for i in range(4)]
    stats = lesson_stats(heard, played, _comparison(pairs, onset_median=93.75, onset_max=187.5))
    assert stats["tempo_ratio"] == 1.125
    assert stats["median_abs_ioi_error_pct"] == 0.0
    assert stats["median_abs_onset_ms"] == 93.75

    # an uneven interval does show: the third note is an eighth of a second late
    played[2]["start_s"] = 1.25
    uneven = lesson_stats(heard, played, _comparison(pairs, onset_median=93.75, onset_max=187.5))
    assert uneven["median_abs_ioi_error_pct"] == pytest.approx(22.2222, abs=1e-3)

    # on the recorded phrase: a 6 percent slower tempo moves the onsets and leaves the rhythm figure where it was
    right, slower = _stats("all_right"), _stats("slow")
    assert slower["median_abs_ioi_error_pct"] == pytest.approx(right["median_abs_ioi_error_pct"])
    assert slower["median_abs_onset_ms"] == 100.0 and right["median_abs_onset_ms"] == 10.0
    assert slower["tempo_ratio"] == pytest.approx(1.063545, abs=1e-5)


def test_matched_pairs_may_arrive_in_any_order() -> None:
    record = copy.deepcopy(CASES["wrong_missed_extra"]["comparison"])
    record["matched"].reverse()
    assert lesson_stats(HEARD, CASES["wrong_missed_extra"]["attempt"], record) == _stats("wrong_missed_extra")


def test_tempo_ratio_needs_two_matched_notes_and_a_span() -> None:
    heard, played = _notes([60, 62], [0.0, 0.5])
    one = lesson_stats(heard, played, _comparison([(0, 0)], missed=[1], extra=[1]))
    assert one["tempo_ratio"] is None and one["median_abs_ioi_error_pct"] is None

    heard, played = _notes([60, 62], [1.0, 1.0])  # two heard notes at the same instant: no span to compare
    flat = lesson_stats(heard, played, _comparison([(0, 0), (1, 1)]))
    assert flat["tempo_ratio"] is None and flat["median_abs_ioi_error_pct"] is None


def test_caveat_pinned() -> None:
    assert CAVEAT == (
        "Each row is one lesson. With three lessons this is a direction, not a trend; "
        "the figures are as measured, not adjusted."
    )
    result = progress([_lesson(1)], phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    assert result["caveat"] == CAVEAT
    assert list(result) == ["phrase_key", "timeline_id", "rows", "direction", "caveat"]


def test_stats_recompute_equals_stored() -> None:
    for name, case in CASES.items():
        _assert_stats(_stats(name), case["stats"])
        assert list(case["stats"]) == list(STATS_KEYS)

    # A lesson record holds the notes and the comparison beside the stats; recomputing from them gives the stats,
    # and progress reads the stored figures rather than adjusting them.
    case = CASES["wrong_missed_extra"]
    stored = copy.deepcopy(case["stats"])
    attempt_block = {"notes": case["attempt"], "measured": {"comparison": case["comparison"], "stats": stored}}
    record = _lesson(5, rounds=[{"round": 1, "completed": True, "phrase": {"heard": HEARD}, "attempt": attempt_block}])
    block = record["rounds"][0]
    heard, attempt = block["phrase"]["heard"], block["attempt"]
    again = lesson_stats(heard, attempt["notes"], attempt["measured"]["comparison"])
    _assert_stats(again, block["attempt"]["measured"]["stats"])
    row = progress([record], phrase_key="twinkle-1", timeline_id=TIMELINE_A)["rows"][0]
    assert row["first_attempt"] == stored


def test_empty_model_stats_all_null() -> None:
    empty = lesson_stats([], [], _comparison([]))
    assert list(empty) == list(STATS_KEYS)
    assert set(empty.values()) == {None}
    assert STATS_KEYS == (
        "n_model", "wrong_notes", "missed", "extra", "note_errors", "note_accuracy", "median_abs_onset_ms",
        "max_abs_onset_ms", "tempo_ratio", "median_abs_ioi_error_pct", "median_abs_cents_incl_captain_intonation",
    )


@dataclass(frozen=True)
class _Match:
    model_index: int
    attempt_index: int
    cents_error: float
    onset_error_ms: float
    dur_ratio: float


@dataclass(frozen=True)
class _Comparison:
    """The shape of S1's Comparison, built here from its as_record() dict."""

    offset_s: float
    matched: tuple[_Match, ...]
    missed: tuple[int, ...]
    extra: tuple[int, ...]
    summary: Any


def test_stats_read_objects_and_records_alike() -> None:
    for name, case in CASES.items():
        record = case["comparison"]
        comparison = _Comparison(
            offset_s=record["offset_s"],
            matched=tuple(_Match(**pair) for pair in record["matched"]),
            missed=tuple(record["missed"]),
            extra=tuple(record["extra"]),
            summary=MappingProxyType(record["summary"]),
        )
        heard = [SimpleNamespace(**note) for note in HEARD]
        played = [SimpleNamespace(**note) for note in case["attempt"]]
        assert lesson_stats(heard, played, comparison) == _stats(name)


def test_progress_never_mixes_timelines() -> None:
    lessons = [
        _lesson(1, errors=3, timeline=TIMELINE_A),
        _lesson(2, errors=1, timeline=TIMELINE_B),
        _lesson(3, errors=2, timeline=TIMELINE_A),
        _lesson(4, errors=1, timeline=TIMELINE_B),
        _lesson(5, errors=9, timeline=None),
    ]
    mine = progress(lessons, phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    theirs = progress(lessons, phrase_key="twinkle-1", timeline_id=TIMELINE_B)

    assert [row["lesson_id"] for row in mine["rows"]] == [lessons[0]["lesson_id"], lessons[2]["lesson_id"]]
    assert [row["lesson_id"] for row in theirs["rows"]] == [lessons[1]["lesson_id"], lessons[3]["lesson_id"]]
    assert mine["direction"]["note_errors"] == "fell"
    assert theirs["direction"]["note_errors"] == "unchanged"
    assert (mine["timeline_id"], theirs["timeline_id"]) == (TIMELINE_A, TIMELINE_B)


def test_null_timeline_is_its_own_series() -> None:
    unattributed = _lesson(3, errors=4, timeline=None)
    no_key = _lesson(4, errors=2, timeline=None)
    del no_key["timeline_id"]
    lessons = [
        _lesson(1, errors=9, timeline=TIMELINE_A),
        unattributed,
        no_key,
        _lesson(5, errors=1, timeline=TIMELINE_B),
    ]

    nobody = progress(lessons, phrase_key="twinkle-1", timeline_id=None)
    assert [row["lesson_id"] for row in nobody["rows"]] == [unattributed["lesson_id"], no_key["lesson_id"]]
    assert nobody["direction"]["note_errors"] == "fell"
    assert nobody["timeline_id"] is None

    crew = progress(lessons, phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    assert [row["lesson_id"] for row in crew["rows"]] == [lessons[0]["lesson_id"]]


def test_rows_are_oldest_first_for_one_phrase_and_open_lessons_count() -> None:
    # as strings "…00.500000Z" sorts before "…00Z"; as moments it is half a second later
    first = _lesson(9, errors=1, started_at="2026-11-10T12:00:00Z")
    second = _lesson(8, errors=3, started_at="2026-11-10T12:00:00.500000Z")
    open_one = _lesson(7, errors=2, status="open", started_at="2026-11-12T01:00:00Z")
    other_phrase = _lesson(6, errors=0, phrase_key="mary-1", started_at="2026-11-01T01:00:00Z")
    result = progress([open_one, second, other_phrase, first], phrase_key="twinkle-1", timeline_id=TIMELINE_A)

    assert [row["lesson_id"] for row in result["rows"]] == [
        first["lesson_id"], second["lesson_id"], open_one["lesson_id"],
    ]
    assert result["phrase_key"] == "twinkle-1"
    assert result["direction"]["note_errors"] == "rose"  # 1 first, 2 last, the open lesson included


def test_equal_start_times_order_by_lesson_id_and_a_zoneless_start_is_utc() -> None:
    twin_b = _lesson(5, errors=2, started_at="2026-11-30T03:00:00Z")
    twin_a = _lesson(4, errors=1, started_at="2026-11-30T03:00:00Z")
    twin_b["lesson_id"], twin_a["lesson_id"] = "lesson-b", "lesson-a"
    rows = progress([twin_b, twin_a], phrase_key="twinkle-1", timeline_id=TIMELINE_A, tz=UTC_MINUS_7)["rows"]
    assert [row["lesson_id"] for row in rows] == ["lesson-a", "lesson-b"]

    zoneless = _lesson(6, started_at="2026-11-30T03:00:00")
    row = progress([zoneless], phrase_key="twinkle-1", timeline_id=TIMELINE_A, tz=UTC_MINUS_7)["rows"][0]
    assert row["date"] == "2026-11-29"


def test_row_fields() -> None:
    rounds = [
        _round(1, attempt={"note_errors": 2, "median_abs_onset_ms": 40.0}, retry={"note_errors": 0}, completed=True),
        _round(2, attempt={"note_errors": 1, "median_abs_onset_ms": 30.0}, retry={"note_errors": 1}, completed=True),
        _round(3, attempt={"note_errors": 1, "median_abs_onset_ms": 20.0}, retry={"note_errors": 0}, completed=False),
        _round(4, attempt=None, retry=None, completed=False),
    ]
    lesson = _lesson(1, rounds=rounds, retention_errors=2, stasis=True, started_at="2026-11-30T03:00:00Z")
    row = progress([lesson], phrase_key="twinkle-1", timeline_id=TIMELINE_A, tz=UTC_MINUS_7)["rows"][0]

    assert list(row) == [
        "lesson_id", "date", "first_attempt", "retention", "rounds_completed", "clean_retries", "stasis_before",
    ]
    assert row["lesson_id"] == lesson["lesson_id"]
    assert row["date"] == "2026-11-29"  # 03:00 UTC is still the evening before in UTC-7
    assert row["rounds_completed"] == 2
    assert row["clean_retries"] == 2  # retries with no note errors; a round with no retry is not one
    assert row["stasis_before"] is True
    assert row["retention"] == {"note_errors": 2}
    assert row["first_attempt"] == {"note_errors": 2, "median_abs_onset_ms": 40.0}

    utc_row = progress([lesson], phrase_key="twinkle-1", timeline_id=TIMELINE_A, tz=timezone.utc)["rows"][0]
    assert utc_row["date"] == "2026-11-30"
    plain = progress([_lesson(2)], phrase_key="twinkle-1", timeline_id=TIMELINE_A)["rows"][0]
    assert (plain["stasis_before"], plain["retention"], plain["clean_retries"]) == (False, None, 0)


def test_progress_does_not_change_its_input_or_alias_it() -> None:
    lessons = [_lesson(1, errors=3), _lesson(2, errors=1, retention_errors=2)]
    before = copy.deepcopy(lessons)
    result = progress(lessons, phrase_key="twinkle-1", timeline_id=TIMELINE_A)
    assert lessons == before
    result["rows"][0]["first_attempt"]["note_errors"] = 99
    result["rows"][1]["retention"]["note_errors"] = 99
    assert lessons == before


def _imports(module) -> set[str]:
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            found.add(node.module or "")
        elif isinstance(node, ast.Call):
            assert getattr(node.func, "id", getattr(node.func, "attr", "")) not in {"__import__", "import_module"}
    return found


def test_module_imports_stdlib_only() -> None:
    names = _imports(progress_module)
    assert {name.split(".")[0] for name in names} <= set(sys.stdlib_module_names)
    assert not [name for name in names if name.startswith("probos")]


def test_progress_imports_nothing_from_audio_hearing() -> None:
    assert not [name for name in _imports(progress_module) if "audio" in name or "hearing" in name]


def test_fixture_is_as_record_shaped_to_s1_section_9() -> None:
    assert [note["midi"] for note in HEARD] == [60, 60, 67, 67, 69, 69, 67]
    for name, case in CASES.items():
        record, attempt = case["comparison"], case["attempt"]
        assert set(record) == {"offset_s", "matched", "missed", "extra", "summary"}, name
        assert set(record["summary"]) == {
            "n_model", "n_attempt", "n_matched", "median_abs_cents", "median_abs_onset_ms", "max_abs_onset_ms",
        }, name
        for pair in record["matched"]:
            assert set(pair) == {"model_index", "attempt_index", "cents_error", "onset_error_ms", "dur_ratio"}, name
        matched_model = [pair["model_index"] for pair in record["matched"]]
        matched_attempt = [pair["attempt_index"] for pair in record["matched"]]
        assert sorted(matched_model + record["missed"]) == list(range(len(HEARD))), name
        assert sorted(matched_attempt + record["extra"]) == list(range(len(attempt))), name
        summary = record["summary"]
        assert (summary["n_model"], summary["n_attempt"], summary["n_matched"]) == (
            len(HEARD), len(attempt), len(record["matched"]),
        )
        offset = HEARD[0]["start_s"] - attempt[0]["start_s"] if attempt else 0.0
        assert record["offset_s"] == pytest.approx(offset, abs=1e-6)
        for pair in record["matched"]:
            heard, played = HEARD[pair["model_index"]], attempt[pair["attempt_index"]]
            cents = 100 * (played["pitch"] - (heard["midi"] + heard["cents"] / 100))
            onset = 1000 * (played["start_s"] + offset - heard["start_s"])
            assert pair["cents_error"] == pytest.approx(cents, abs=1e-5)
            assert pair["onset_error_ms"] == pytest.approx(onset, abs=1e-4)
            assert pair["dur_ratio"] == pytest.approx(played["dur_s"] / heard["dur_s"], abs=1e-5)
        if record["matched"]:
            onsets = [abs(pair["onset_error_ms"]) for pair in record["matched"]]
            cents_errors = [abs(pair["cents_error"]) for pair in record["matched"]]
            assert summary["median_abs_onset_ms"] == pytest.approx(statistics.median(onsets), abs=1e-4)
            assert summary["max_abs_onset_ms"] == pytest.approx(max(onsets), abs=1e-4)
            assert summary["median_abs_cents"] == pytest.approx(statistics.median(cents_errors), abs=1e-4)
        else:
            figures = (summary["median_abs_cents"], summary["median_abs_onset_ms"], summary["max_abs_onset_ms"])
            assert figures == (None, None, None)
