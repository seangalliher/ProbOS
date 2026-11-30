"""AD-1378 S1, H1 — comparing an attempt with a model phrase the faculty heard (pure, no audio).

Times are binary fractions (0.125, 0.25, 0.5 ...) so that every gap, cost and tie in these cases is exact.
"""

from __future__ import annotations

import dataclasses
import json
import math
import random
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from fractions import Fraction
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.hearing import compare as compare_module
from probos.audio.hearing.compare import ONSET_WINDOW_S, Comparison, Match, NoteRef, _tie_eps, compare_attempt
from probos.audio.hearing.features import HeardNote, HeardPhrase, note_name


def _heard(midi: int, start_s: float, dur_s: float = 0.5, cents: float = 0.0) -> HeardNote:
    # H3b: HeardNote gained timed_by; compare reads neither it nor onset, so any value stands for the note's timing
    return HeardNote(note_name(midi), midi, cents, 440.0, 0.0, start_s, dur_s, -20.0, "energy", "onset")


def _model(*notes: HeardNote) -> HeardPhrase:
    if not notes:
        return HeardPhrase(0.0, 0.0, ())
    return HeardPhrase(notes[0].start_s, notes[-1].start_s + notes[-1].dur_s, tuple(notes))


@dataclass(frozen=True)
class _S0Note:
    """S0's ``Note``, field for field and read-only, without importing it."""

    pitch: int
    beat: float
    beats: float
    velocity: int
    marks: tuple[str, ...]
    start_s: float
    dur_s: float


def _played(pitch: int, start_s: float, dur_s: float = 0.5) -> _S0Note:
    return _S0Note(pitch, start_s * 2, dur_s * 2, 64, (), start_s, dur_s)


def _pairs(result: Comparison) -> list[tuple[int, int]]:
    return [(match.model_index, match.attempt_index) for match in result.matched]


@pytest.fixture
def tie_eps_values(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """The value ``_tie_eps`` returned to each ``compare_attempt`` call since the list was last cleared."""
    values: list[float] = []
    real = compare_module._tie_eps

    def recording(k: int, t_max: float, window: float) -> float:
        values.append(real(k, t_max, window))
        return values[-1]

    monkeypatch.setattr(compare_module, "_tie_eps", recording)
    return values


def test_identical_phrase_matches_with_zero_errors() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5), _heard(72, 1.0))
    result = compare_attempt(model, [_played(69, 0.0), _played(71, 0.5), _played(72, 1.0)])
    assert result.offset_s == 0.0 and result.missed == () and result.extra == ()
    assert _pairs(result) == [(0, 0), (1, 1), (2, 2)]
    assert all((m.cents_error, m.onset_error_ms, m.dur_ratio) == (0.0, 0.0, 1.0) for m in result.matched)
    assert dict(result.summary) == {
        "n_model": 3, "n_attempt": 3, "n_matched": 3,
        "median_abs_cents": 0.0, "median_abs_onset_ms": 0.0, "max_abs_onset_ms": 0.0,
    }


def test_errors_are_attempt_minus_model() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5, cents=20.0))
    first, second = compare_attempt(model, [_played(69, 0.0), _played(71, 0.625, 0.25)]).matched
    assert second.cents_error == pytest.approx(-20.0, abs=1e-9)  # she played 71.00, the model was 71.20: flat of it
    assert second.onset_error_ms == pytest.approx(125.0)  # late is positive
    assert second.dur_ratio == pytest.approx(0.5)  # shorter is below 1
    assert (first.cents_error, first.onset_error_ms, first.dur_ratio) == (0.0, 0.0, 1.0)
    sharp = compare_attempt(model, [_played(69, 0.0), _played(72, 0.5)]).matched[1]
    assert sharp.cents_error == pytest.approx(80.0, abs=1e-9)  # C5 against a B4 that was 20 cents sharp: 80 above it
    early = compare_attempt(model, [_played(69, 0.0), _played(71, 0.375, 1.0)]).matched[1]
    assert early.onset_error_ms == pytest.approx(-125.0) and early.dur_ratio == pytest.approx(2.0)


def test_alignment_uses_first_onsets() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5))
    after_count_in = compare_attempt(model, [_played(69, 2.0), _played(71, 2.5)])
    assert after_count_in.offset_s == -2.0 and _pairs(after_count_in) == [(0, 0), (1, 1)]
    assert [m.onset_error_ms for m in after_count_in.matched] == [0.0, 0.0]
    late_second = compare_attempt(model, [_played(69, 2.0), _played(71, 2.625)]).matched[1]
    assert late_second.onset_error_ms == pytest.approx(125.0)  # the shift is by the first onsets only

    heard_late = _model(_heard(69, 1.0), _heard(71, 1.5))  # a model that starts 1 s into the capture
    result = compare_attempt(heard_late, [_played(69, 0.0), _played(71, 0.5)])
    assert result.offset_s == 1.0 and [m.onset_error_ms for m in result.matched] == [0.0, 0.0]


def test_no_tempo_warping_shows_as_growing_onset_errors() -> None:
    model = _model(*[_heard(69 + step, 0.5 * step) for step in range(4)])
    slower = [_played(69 + step, 0.625 * step) for step in range(4)]  # a quarter slower
    result = compare_attempt(model, slower)
    assert [m.onset_error_ms for m in result.matched] == [0.0, 125.0, 250.0]
    assert result.missed == (3,) and result.extra == (3,)  # the last is 0.375 s late: beyond the window


def test_onset_window_bounds_matches() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 1.0))
    assert ONSET_WINDOW_S == 0.25
    on_the_edge = compare_attempt(model, [_played(69, 0.0), _played(71, 1.25)])
    assert _pairs(on_the_edge) == [(0, 0), (1, 1)] and on_the_edge.matched[1].onset_error_ms == 250.0
    early_edge = compare_attempt(model, [_played(69, 0.0), _played(71, 0.75)])
    assert _pairs(early_edge) == [(0, 0), (1, 1)] and early_edge.matched[1].onset_error_ms == -250.0
    for start in (1.28125, 0.71875):  # a hair outside the window either way
        outside = compare_attempt(model, [_played(69, 0.0), _played(71, start)])
        assert _pairs(outside) == [(0, 0)] and outside.missed == (1,) and outside.extra == (1,)
    assert _pairs(compare_attempt(model, [_played(69, 0.0), _played(71, 1.28125)], onset_window_s=0.5)) == [(0, 0), (1, 1)]
    assert _pairs(compare_attempt(model, [_played(69, 0.0), _played(71, 1.25)], onset_window_s=0.125)) == [(0, 0)]


def test_missed_and_extra_notes_listed() -> None:
    abc = _model(_heard(69, 0.0), _heard(71, 0.5), _heard(72, 1.0))
    skipped = compare_attempt(abc, [_played(69, 0.0), _played(72, 1.0)])
    assert _pairs(skipped) == [(0, 0), (2, 1)] and skipped.missed == (1,) and skipped.extra == ()
    ac = _model(_heard(69, 0.0), _heard(72, 1.0))
    added = compare_attempt(ac, [_played(69, 0.0), _played(71, 0.5), _played(72, 1.0)])
    assert _pairs(added) == [(0, 0), (1, 2)] and added.missed == () and added.extra == (1,)
    ab = _model(_heard(69, 0.0), _heard(71, 0.5))
    stopped_early = compare_attempt(ab, [_played(69, 0.0)])
    assert _pairs(stopped_early) == [(0, 0)] and stopped_early.missed == (1,) and stopped_early.extra == ()
    went_on = compare_attempt(_model(_heard(69, 0.0)), [_played(69, 0.0), _played(71, 0.5)])
    assert _pairs(went_on) == [(0, 0)] and went_on.missed == () and went_on.extra == (1,)
    both = compare_attempt(abc, [_played(69, 0.0), _played(72, 1.0), _played(76, 2.0)])
    assert both.missed == (1,) and both.extra == (2,) and _pairs(both) == [(0, 0), (2, 1)]


def test_wrong_pitch_still_matches_in_time() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5))
    result = compare_attempt(model, [_played(69, 0.0), _played(72, 0.5)])  # C5 for B4
    assert _pairs(result) == [(0, 0), (1, 1)] and result.missed == () and result.extra == ()
    assert result.matched[1].cents_error == pytest.approx(100.0) and result.matched[1].onset_error_ms == 0.0
    octave_off = compare_attempt(model, [_played(69, 0.0), _played(83, 0.5)])
    assert _pairs(octave_off) == [(0, 0), (1, 1)] and octave_off.matched[1].cents_error == pytest.approx(1200.0)


def test_right_pitch_beats_the_nearer_wrong_pitch() -> None:
    model = _model(_heard(69, 0.0))
    # C5 on the model's onset costs 0.5; the A4 0.0625 s later costs 0.25 and is the one that is matched
    result = compare_attempt(model, [_played(72, 0.0), _played(69, 0.0625)])
    assert _pairs(result) == [(0, 1)] and result.extra == (0,) and result.matched[0].cents_error == 0.0


def test_alignment_prefers_the_closer_onset() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5))
    result = compare_attempt(model, [_played(69, 0.0), _played(71, 0.375), _played(71, 0.5)])
    assert _pairs(result) == [(0, 0), (1, 2)] and result.extra == (1,) and result.matched[1].onset_error_ms == 0.0


def test_deterministic_tie_break() -> None:
    one = _model(_heard(69, 0.0))
    twice = compare_attempt(one, [_played(69, 0.0), _played(69, 0.0)])  # the same note played twice
    assert _pairs(twice) == [(0, 0)] and twice.extra == (1,)
    two = _model(_heard(69, 0.0), _heard(69, 0.0))
    assert _pairs(compare_attempt(two, [_played(69, 0.0)])) == [(0, 0)]
    assert compare_attempt(two, [_played(69, 0.0)]).missed == (1,)

    # two attempt notes equally far from the model's second note: the earlier one is matched
    ab = _model(_heard(69, 0.0), _heard(71, 0.5))
    equal_candidates = compare_attempt(ab, [_played(69, 0.0), _played(71, 0.375), _played(71, 0.625)])
    assert _pairs(equal_candidates) == [(0, 0), (1, 1)] and equal_candidates.extra == (2,)
    # two model notes equally far from the attempt's second note: the earlier one is matched
    abb = _model(_heard(69, 0.0), _heard(71, 0.375), _heard(71, 0.625))
    equal_models = compare_attempt(abb, [_played(69, 0.0), _played(71, 0.5)])
    assert _pairs(equal_models) == [(0, 0), (1, 1)] and equal_models.missed == (2,)

    attempt = [_played(69, 0.0), _played(71, 0.375), _played(71, 0.625)]
    assert compare_attempt(ab, attempt) == compare_attempt(ab, list(attempt)) == equal_candidates

    # M0 and M1 both sit at 0.0 and only one attempt note can match them; M2 (0.125) is 0.25 s from both late attempt
    # notes, and the earlier of those is the one matched. Missing M1 beats an extra one: the notes tie at cost 3.
    twins = _model(_heard(60, 0.0), _heard(60, 0.0), _heard(60, 0.125))
    late_pair = compare_attempt(twins, [_played(60, 0.0), _played(60, 0.375), _played(60, 0.375)])
    assert _pairs(late_pair) == [(0, 0), (2, 1)] and late_pair.missed == (1,) and late_pair.extra == (2,)


def test_ties_go_to_the_earlier_model_note_on_the_44100_grid() -> None:
    # K1 r1 finding 4; the contract: "Ties go to the earlier index". Model onsets at frames 0, 41, 55 and attempt
    # onsets at 0, 16, 48 have two alignments of the same cost; the earlier model note is the one matched.
    hop = 512 / 44100
    model = _model(*(_heard(69, frame * hop, 0.1) for frame in (0, 41, 55)))
    attempt = [_played(69, frame * hop, 0.1) for frame in (0, 16, 48)]
    result = compare_attempt(model, attempt)
    assert _pairs(result) == [(0, 0), (1, 2)] and result.missed == (2,) and result.extra == (1,)
    assert result.matched[1].onset_error_ms == pytest.approx(81.27, abs=0.01)


def _on_the_grid(
    sample_rate: int,
    model: Sequence[tuple[int, int]],
    attempt: Sequence[tuple[int, int]],
    window_s: float = ONSET_WINDOW_S,
) -> Comparison:
    """A real segmented model and an attempt, each note given as (onset frame, pitch), at hop 512 / sample_rate."""
    hop = 512 / sample_rate
    heard = _model(*(_heard(pitch, frame * hop, 0.1) for frame, pitch in model))
    return compare_attempt(heard, [_played(pitch, frame * hop, 0.1) for frame, pitch in attempt], onset_window_s=window_s)


_Notes = Sequence[tuple[Fraction, int]]  # (exact onset in seconds, pitch)


def _exact_pair_cost(model: _Notes, attempt: _Notes, i: int, j: int, window: Fraction) -> Fraction | None:
    """The cost of matching model note i with attempt note j: ``None`` outside the window (section 9)."""
    gap = abs((attempt[j][0] - attempt[0][0]) - (model[i][0] - model[0][0]))
    if gap > window:
        return None
    return min(Fraction(1), gap / window) + (0 if attempt[j][1] == model[i][1] else Fraction(1, 2))


def _exact_cost(model: _Notes, attempt: _Notes, pairs: Sequence[tuple[int, int]], window: Fraction) -> Fraction:
    """The exact cost of the alignment that matches ``pairs`` and misses or adds every other note."""
    total = Fraction(len(model) + len(attempt) - 2 * len(pairs))
    for i, j in pairs:
        pair = _exact_pair_cost(model, attempt, i, j, window)
        assert pair is not None, f"pair {(i, j)} is outside the window"
        total += pair
    return total


def _exact_least(model: _Notes, attempt: _Notes, window: Fraction = Fraction(1, 4)) -> Fraction:
    """The least exact cost, by dynamic programming (the enumeration of ``_exact_oracle`` is too slow for long phrases)."""
    n, m = len(model), len(attempt)
    rest = [[Fraction(n - i + m - j) for j in range(m + 1)] for i in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best = 1 + min(rest[i + 1][j], rest[i][j + 1])
            pair = _exact_pair_cost(model, attempt, i, j, window)
            rest[i][j] = best if pair is None else min(best, pair + rest[i + 1][j + 1])
    return rest[0][0]


def _exact_oracle(
    model: _Notes,
    attempt: _Notes,
    window: Fraction = Fraction(1, 4),
) -> tuple[Fraction, list[tuple[int, int]], int]:
    """The contract's cost model in exact arithmetic over every monotone matching (section 9; the module docstring).

    Notes are (exact onset in seconds, pitch). The gap between model note i and attempt note j after the offset is
    ``|(a_j - a_0) - (m_i - m_0)|``; a match is allowed within the window and costs min(1, gap / window) plus 1/2 for
    another pitch; a missed or extra note costs 1. Returns the least cost, the lexicographically smallest matching of
    that cost, and how many distinct matchings have that cost (more than one is a tie).
    """
    least, best, _runner_up = _exact_ranking(model, attempt, window)
    return least, list(min(best)), len(best)


def _exact_ranking(
    model: _Notes, attempt: _Notes, window: Fraction = Fraction(1, 4)
) -> tuple[Fraction, list[tuple[tuple[int, int], ...]], Fraction | None]:
    """The least cost, the distinct matchings of that cost, and the next dearer distinct cost (``None`` when none)."""

    def matchings(i: int, j: int) -> list[list[tuple[int, int]]]:
        if i == len(model) or j == len(attempt):
            return [[]]
        found = matchings(i + 1, j) + matchings(i, j + 1)  # missing then adding reaches what adding then missing does
        if _exact_pair_cost(model, attempt, i, j, window) is not None:
            found += [[(i, j)] + rest for rest in matchings(i + 1, j + 1)]
        return found

    distinct = {tuple(pairs) for pairs in matchings(0, 0)}
    priced = [(_exact_cost(model, attempt, pairs, window), pairs) for pairs in distinct]
    least = min(price for price, _ in priced)
    best = [pairs for price, pairs in priced if price == least]
    return least, best, min((price for price, _ in priced if price > least), default=None)


def _exact_best(
    sample_rate: int,
    model: Sequence[tuple[int, int]],
    attempt: Sequence[tuple[int, int]],
    window: Fraction = Fraction(1, 4),
) -> tuple[Fraction, list[tuple[int, int]]]:
    """``_exact_oracle`` for notes given as (onset frame, pitch) at the exact hop 512 / sample_rate."""
    hop = Fraction(512, sample_rate)
    least, pairs, _ties = _exact_oracle(
        [(frame * hop, pitch) for frame, pitch in model], [(frame * hop, pitch) for frame, pitch in attempt], window
    )
    return least, pairs


def _realized_excess(result: Comparison, model: _Notes, attempt: _Notes, window: Fraction, least: Fraction) -> Fraction:
    """The exact cost of the alignment ``result`` returned, minus ``least``; the alignment is checked to be a valid one."""
    pairs = _pairs(result)
    assert [i for i, _ in pairs] == sorted({i for i, _ in pairs}) and [j for _, j in pairs] == sorted({j for _, j in pairs})
    assert set(result.missed) == set(range(len(model))) - {i for i, _ in pairs}
    assert set(result.extra) == set(range(len(attempt))) - {j for _, j in pairs}
    return _exact_cost(model, attempt, pairs, window) - least


def test_the_oracle_counts_a_matching_once() -> None:
    # K1 r4 R4-3: model note 1 and attempt note 1 are 1 s apart, outside the window, so the least cost matches only the
    # first notes; missing note 1 then adding note 1 and adding then missing are two routes to that one matching
    model, attempt = [(Fraction(0), 69), (Fraction(1), 71)], [(Fraction(0), 69), (Fraction(2), 72)]
    assert _exact_oracle(model, attempt) == (Fraction(2), [(0, 0)], 1)
    assert _exact_ranking(model, attempt) == (Fraction(2), [((0, 0),)], Fraction(4))
    assert _exact_least(model, attempt) == Fraction(2)

def test_a_tie_that_float_addition_order_splits_still_goes_to_the_earlier_note() -> None:
    # K1 r2: these two alignments cost 2.3250793650793655 and 2.325079365079365 in floats, one ulp apart, but are
    # equal; the earlier-index alignment (model note 1 against attempt note 1) is the one the contract takes.
    model = [(0, 69), (17, 71), (23, 71), (29, 69), (36, 71)]
    attempt = [(0, 69), (20, 71), (25, 69)]
    pairs = _exact_best(44100, model, attempt)[1]
    result = _on_the_grid(44100, model, attempt)
    assert _pairs(result) == pairs
    assert pairs[1][0] == 1 and result.matched[1].onset_error_ms == pytest.approx(34.83, abs=0.01)


def _oracle_cases(seed: int, count: int) -> Iterator[tuple[list[tuple[int, int]], list[tuple[int, int]]]]:
    rng = random.Random(seed)
    for _ in range(count):
        sides = []
        for _side in range(2):
            frames = sorted(rng.randrange(48) for _ in range(rng.randint(0, 5)))
            sides.append([(frame, rng.choice((69, 70, 71))) for frame in frames])
        yield sides[0], sides[1]


@pytest.mark.parametrize(("sample_rate", "seed", "count"), [(44100, 1378, 2400), (48000, 4800, 600)])
def test_alignment_equals_the_exact_oracle_over_generated_cases(
    sample_rate: int, seed: int, count: int, tie_eps_values: list[float]
) -> None:
    hop = Fraction(512, sample_rate)
    compared = separated = 0
    for model, attempt in _oracle_cases(seed, count):
        tie_eps_values.clear()
        result = _on_the_grid(sample_rate, model, attempt)
        if not model or not attempt:
            assert _pairs(result) == []
            continue
        assert len(tie_eps_values) == 1
        exact_model = [(frame * hop, pitch) for frame, pitch in model]
        exact_attempt = [(frame * hop, pitch) for frame, pitch in attempt]
        least, best, runner_up = _exact_ranking(exact_model, exact_attempt)
        assert least == _exact_least(exact_model, exact_attempt)
        bound = (len(model) + len(attempt)) * Fraction(tie_eps_values[0])
        window = Fraction(ONSET_WINDOW_S)
        assert _realized_excess(result, exact_model, exact_attempt, window, least) <= bound, (sample_rate, model, attempt)
        if runner_up is None or runner_up - least > bound:  # the least cost is unique beyond the bound: it is the answer
            assert _pairs(result) == list(min(best)), (sample_rate, model, attempt)
            separated += 1
        compared += 1
    assert compared > count // 2  # the draws are mostly non-empty on both sides
    # the lattice's distinct costs are separated by far more than the tolerance; the assertion below checks it
    assert separated == compared


def test_a_noise_split_between_a_missed_and_an_extra_note_still_takes_the_smaller_first_pair() -> None:
    # Found by searching for inputs on which an exact comparison in the two skip tests (not the match test) changes the
    # result: the two skips cost the same as numbers and differ by an ulp as floats
    cases = [
        (44100, [(6, 69), (16, 69), (18, 70), (19, 69), (36, 70), (38, 69)],
         [(8, 70), (20, 70), (22, 69), (24, 70), (30, 69), (30, 70)]),
        (44100, [(0, 70), (11, 69), (25, 70), (27, 69), (30, 70), (36, 70)],
         [(0, 69), (20, 70), (23, 69), (26, 70), (27, 69), (39, 69)]),
        (48000, [(2, 69), (9, 70), (11, 69), (13, 70), (17, 69), (21, 69)],
         [(7, 70), (8, 69), (18, 70), (21, 69), (24, 70), (30, 69)]),
    ]
    for sample_rate, model, attempt in cases:
        assert _pairs(_on_the_grid(sample_rate, model, attempt)) == _exact_best(sample_rate, model, attempt)[1]


def test_one_hop_of_onset_error_is_not_a_tie() -> None:
    # Model notes 1 and 2 sit at frames 10 and 11 and the attempt's second note at 11: matching note 2 is exactly one
    # hop cheaper than matching note 1, so the later model note wins despite the rule. One hop costs 0.046 of a cost
    # unit in the default 0.25 s window and 0.00058 in a 20 s one: neither is float noise.
    model, attempt = [(0, 69), (10, 69), (11, 69)], [(0, 69), (11, 69)]
    for window in (0.25, 20.0):
        assert _pairs(_on_the_grid(44100, model, attempt, window)) == [(0, 0), (2, 1)], window
        assert _exact_best(44100, model, attempt, Fraction(window))[1] == [(0, 0), (2, 1)], window


def test_a_very_large_window_does_not_merge_grid_choices() -> None:
    # K1 r3: at a window of 1e9 one hop (0.0116 s) is a cost difference of 1.2e-11, below the fixed 1e-9 of H12-c, which
    # merged the two choices and took the earlier model note; the tolerance of this call is 2e-14
    model, attempt = [(0, 69), (10, 69), (11, 69)], [(0, 69), (11, 69)]
    assert _pairs(_on_the_grid(44100, model, attempt, 1e9)) == [(0, 0), (2, 1)]
    assert _exact_best(44100, model, attempt, Fraction(10**9))[1] == [(0, 0), (2, 1)]


def test_a_real_difference_of_4e_10_is_not_a_tie() -> None:
    # K1 r3 R3-1. The attempt's second note (C5, 0.4 s) can match model note 1 (B4, 0.5 s: gap d1 = 0.1, wrong pitch)
    # or model note 2 (C5, 0.625 - 1e-10 s: gap d2 = d1 + 0.125 - 1e-10, right pitch); either leaves one model note
    # missed. 0.5 * window = 0.125 and 4e-10 * window = 1e-10, so the right-pitch match is exactly 4e-10 cheaper.
    model = _model(_heard(69, 0.0), _heard(71, 0.5), _heard(72, 0.625 - 1e-10))
    attempt = [_played(69, 0.0), _played(72, 0.4)]
    result = compare_attempt(model, attempt)
    assert _pairs(result) == [(0, 0), (2, 1)] and result.missed == (1,) and result.extra == ()
    assert result.matched[1].cents_error == 0.0

    exact = [(Fraction(note.start_s), note.midi) for note in model.notes]
    played = [(Fraction(note.start_s), note.pitch) for note in attempt]
    _least, pairs, ties = _exact_oracle(exact, played)
    assert pairs == _pairs(result) and ties == 1
    window, shift = Fraction(1, 4), played[1][0] - played[0][0] + exact[0][0]
    wrong_pitch_cost = abs(shift - exact[1][0]) / window + Fraction(1, 2)
    right_pitch_cost = abs(shift - exact[2][0]) / window
    assert abs((wrong_pitch_cost - right_pitch_cost) - Fraction(4, 10**10)) < Fraction(1, 10**15)


def test_tie_eps_has_no_overflowing_intermediate() -> None:
    # K1 r4 R4-2: 8 * t_max overflowed before the division by the window, so the first inputs gave inf; the value is
    # 2.5e-14. In the last case the quotient is 3e307 and its eightfold overflows too: the quotient must not be scaled.
    k, unit = 5, Fraction(1, 2**53)
    for t_max, window in ((6e307, sys.float_info.max), (sys.float_info.max / 2, sys.float_info.max), (3e307, 1.0)):
        exact = 4 * unit * (k * (8 * Fraction(t_max) / Fraction(window) + 1) + Fraction(3, 2) * k * k)
        value = _tie_eps(k, t_max, window)
        assert math.isfinite(value), (t_max, window)
        assert abs(Fraction(value) - exact) <= exact / 10**12, (t_max, window)
    assert _tie_eps(k, 6e307, sys.float_info.max) == pytest.approx(2.4803e-14, rel=1e-4, abs=0)


def test_tie_eps_value_and_growth() -> None:
    # abs=0: pytest.approx's default absolute tolerance of 1e-12 is as large as the value under test
    assert _tie_eps(10, 10.0, 0.25) == pytest.approx(1.4921e-12, rel=0.001, abs=0)  # a lesson: 10 notes, 10 s, default window
    assert _tie_eps(128, 60.0, 0.25) == pytest.approx(1.2011e-10, rel=0.001, abs=0)  # a long phrase
    assert _tie_eps(1, 0.0, 1.0) == pytest.approx(1.1102e-15, rel=0.001, abs=0)  # the summation terms alone
    assert _tie_eps(10, 10.0, 0.125) == pytest.approx(2.9132e-12, rel=0.001, abs=0)  # a narrower window: the time term doubles
    assert _tie_eps(10, 20.0, 0.25) == pytest.approx(2.9132e-12, rel=0.001, abs=0)  # larger times: the same ratio
    assert _tie_eps(0, 10.0, 0.25) == 0.0 and _tie_eps(0, 1.0, 1e-320) == 0.0  # no notes: zero, not nan from 0 * inf
    base = _tie_eps(10, 10.0, 0.25)
    assert _tie_eps(11, 10.0, 0.25) > base  # path length
    assert _tie_eps(10, 20.0, 0.25) > base  # magnitude of the times
    assert _tie_eps(10, 10.0, 0.125) > base  # a narrower window divides the time error by less
    assert _tie_eps(10, 10.0, 1e9) < base and _tie_eps(10, 0.0, 0.25) < base
    assert _tie_eps(5, 1.0, 5e-324) == float("inf")  # a window this small makes every cost a tie, by the earlier index


def test_a_tie_among_large_times_still_goes_to_the_earlier_note() -> None:
    # The round-2 tie again with the attempt 1e8 and 1e9 s into the capture: an ulp of 1e9 is 1.2e-7, so every gap
    # carries rounding error far above a fixed 1e-9 (which splits the tie there) and the call's own tolerance covers it
    model = [(0, 69), (17, 71), (23, 71), (29, 69), (36, 71)]
    attempt = [(0, 69), (20, 71), (25, 69)]
    hop = 512 / 44100
    heard = _model(*(_heard(pitch, frame * hop, 0.1) for frame, pitch in model))
    for shift in (1e8, 1e9):
        late = [_played(pitch, shift + frame * hop, 0.1) for frame, pitch in attempt]
        result = compare_attempt(heard, late)
        assert _pairs(result) == _exact_best(44100, model, attempt)[1], shift
        assert result.matched[1].model_index == 1


def test_the_tolerance_is_worked_out_once_from_the_notes_the_times_and_the_window(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[int, float, float]] = []
    real = compare_module._tie_eps

    def recording(k: int, t_max: float, window: float) -> float:
        calls.append((k, t_max, window))
        return real(k, t_max, window)

    monkeypatch.setattr(compare_module, "_tie_eps", recording)
    model = _model(_heard(69, 1.0), _heard(71, 1.5), _heard(72, 7.0))
    compare_attempt(model, [_played(69, 3.0), _played(71, 3.5)], onset_window_s=0.5)
    assert calls == [(5, 7.0 + 2.0, 0.5)]  # 3 + 2 notes; the largest start 7.0 plus the shift |1.0 - 3.0|; the window
    calls.clear()
    compare_attempt(_model(_heard(69, 0.5)), [_played(69, 40.0), _played(70, 41.0)])
    assert calls == [(3, 41.0 + 39.5, 0.25)]  # the attempt's own start counts
    calls.clear()
    compare_attempt(_model(), [])
    assert calls == [(0, 0.0, 0.25)]


def _lattice_cases(
    sample_rate: int, seed: int, count: int
) -> Iterator[tuple[list[tuple[Fraction, int]], list[tuple[Fraction, int]]]]:
    """Model onsets on the frame grid; attempt onsets on a 0.1 ms lattice, off the grid but far above the float noise."""
    hop, tick = Fraction(512, sample_rate), Fraction(1, 10000)
    rng = random.Random(seed)
    for _ in range(count):
        model = [(rng.randrange(40) * hop, rng.choice((69, 70, 71))) for _ in range(rng.randint(1, 5))]
        model.sort(key=lambda note: note[0])
        shift = rng.randrange(20000) * tick
        ticks: list[int] = []
        for _note in range(rng.randint(1, 5)):
            if ticks and rng.random() < 0.3:  # the same onset twice: an exact tie of its own
                ticks.append(ticks[-1])
            else:
                ticks.append(round((rng.choice(model)[0] + shift) / tick) + rng.randint(-300, 300))
        yield model, [(step * tick, rng.choice((69, 70, 71))) for step in sorted(ticks)]


@pytest.mark.parametrize(("sample_rate", "seed", "count"), [(44100, 1, 700), (48000, 2, 700), (66001, 3, 700)])
def test_alignment_equals_the_exact_oracle_on_a_lattice_off_the_frame_grid(
    sample_rate: int, seed: int, count: int, tie_eps_values: list[float]
) -> None:
    # 2,100 cases in all; about 3 s per rate (the oracle enumerates every monotone matching in exact arithmetic)
    ties = separated = 0
    window = Fraction(ONSET_WINDOW_S)
    for model, attempt in _lattice_cases(sample_rate, seed, count):
        heard = _model(*(_heard(pitch, float(start), 0.1) for start, pitch in model))
        tie_eps_values.clear()
        result = compare_attempt(heard, [_played(pitch, float(start), 0.1) for start, pitch in attempt])
        assert len(tie_eps_values) == 1
        least, best, runner_up = _exact_ranking(model, attempt)
        assert least == _exact_least(model, attempt)
        bound = (len(model) + len(attempt)) * Fraction(tie_eps_values[0])
        assert _realized_excess(result, model, attempt, window, least) <= bound, (sample_rate, model, attempt)
        if runner_up is None or runner_up - least > bound:
            assert _pairs(result) == list(min(best)), (sample_rate, model, attempt)
            separated += 1
        ties += len(best) > 1
    assert ties > count // 20  # the draws must include exact ties, or agreement says nothing about them
    assert separated == count  # a 0.1 ms tick is 4e-4 of a cost unit, far above the bound


def _ten_choices(on_the_grid: bool, factor: float) -> tuple[list[float], list[float], float]:
    """A model of 11 notes, and an attempt of 21 with two candidates for each note after the first, in sequence.

    Block k's model note sits at ``m_k``; the attempt has a note ``delta`` before it (the earlier index) and one on it,
    so matching the earlier one costs ``delta / window`` more, ``factor`` times the tolerance: a near-tie in every
    block when the factor is below 1. The next block is further off than the window. Returns the model onsets, the
    attempt onsets and the window.
    """
    hop = 512 / 44100
    if on_the_grid:  # one frame between the candidates; a window so wide that one frame is ``factor`` tolerances
        window = 7.0429269331e9 * 0.8 / factor
        spacing = round(1.2 * window / hop)
        model_frames = [block * spacing for block in range(11)]
        attempt_frames = [0] + [frame for start in model_frames[1:] for frame in (start - 1, start)]
        return [frame * hop for frame in model_frames], [frame * hop for frame in attempt_frames], window
    window = ONSET_WINDOW_S
    delta = factor * _tie_eps(32, 10.0, window) * window
    model_onsets = [float(block) for block in range(11)]
    return model_onsets, [0.0] + [t for start in model_onsets[1:] for t in (start - delta, start)], window


@pytest.mark.parametrize("factor", [0.8, 5.0], ids=["a near-tie per block", "5 tolerances per block"])
@pytest.mark.parametrize("on_the_grid", [False, True], ids=["off the frame grid", "on the 44.1 kHz grid"])
def test_ten_choices_in_a_row_stay_within_the_stated_bound(
    on_the_grid: bool, factor: float, tie_eps_values: list[float]
) -> None:
    # K1 r4 R4-1: the tolerance applies at each step, so the near-ties of a phrase can add up; the alignment returned
    # costs at most (n + m) * eps more than the least. This asserts the bound only, not which of the candidates is taken.
    # Ten blocks of 0.8 tolerance can cost 8 more than the least; ten of 5 tolerances (50, over the bound of 32) must
    # not be merged at all.
    model_onsets, attempt_onsets, window_s = _ten_choices(on_the_grid, factor)
    heard = _model(*(_heard(69, start, 0.1) for start in model_onsets))
    result = compare_attempt(heard, [_played(69, start, 0.1) for start in attempt_onsets], onset_window_s=window_s)
    assert len(tie_eps_values) == 1
    eps, window = Fraction(tie_eps_values[0]), Fraction(window_s)
    model, attempt = [(Fraction(t), 69) for t in model_onsets], [(Fraction(t), 69) for t in attempt_onsets]
    for block in range(1, 11):  # the premise: in every block the two candidates differ by the factor times the tolerance
        dearer, cheaper = (_exact_pair_cost(model, attempt, block, 2 * block - 1 + step, window) for step in (0, 1))
        assert dearer is not None and cheaper is not None and abs((dearer - cheaper) / eps - Fraction(factor)) < factor / 20, block
    least = _exact_least(model, attempt, window)
    assert least == 10 + sum(_exact_pair_cost(model, attempt, block, 2 * block, window) for block in range(11))
    assert 0 <= _realized_excess(result, model, attempt, window, least) <= (11 + 21) * eps


def test_empty_sides() -> None:
    none = {"median_abs_cents": None, "median_abs_onset_ms": None, "max_abs_onset_ms": None}
    nothing = compare_attempt(_model(), [])
    assert (nothing.offset_s, nothing.matched, nothing.missed, nothing.extra) == (0.0, (), (), ())
    assert dict(nothing.summary) == {"n_model": 0, "n_attempt": 0, "n_matched": 0, **none}
    unplayed = compare_attempt(_model(_heard(69, 1.0), _heard(71, 1.5)), [])
    assert unplayed.missed == (0, 1) and unplayed.extra == () and unplayed.offset_s == 0.0
    assert dict(unplayed.summary) == {"n_model": 2, "n_attempt": 0, "n_matched": 0, **none}
    unheard = compare_attempt(_model(), [_played(69, 1.0), _played(71, 1.5)])
    assert unheard.extra == (0, 1) and unheard.missed == () and unheard.summary["n_attempt"] == 2


def test_summary_statistics() -> None:
    model = _model(_heard(69, 0.0), _heard(71, 0.5, cents=20.0), _heard(72, 1.0, cents=-10.0))
    result = compare_attempt(model, [_played(69, 0.0), _played(71, 0.625), _played(72, 1.0625)])
    assert [round(m.cents_error, 6) for m in result.matched] == [0.0, -20.0, 10.0]
    assert [m.onset_error_ms for m in result.matched] == [0.0, 125.0, 62.5]
    assert dict(result.summary) == {
        "n_model": 3, "n_attempt": 3, "n_matched": 3,
        "median_abs_cents": pytest.approx(10.0), "median_abs_onset_ms": 62.5, "max_abs_onset_ms": 125.0,
    }
    early = compare_attempt(model, [_played(69, 0.0), _played(71, 0.375), _played(72, 1.0)])
    assert early.summary["max_abs_onset_ms"] == 125.0  # absolute: an early note counts as much as a late one


def test_s0_note_satisfies_noteref() -> None:
    note = _played(69, 0.0)
    assert isinstance(note, NoteRef)
    assert not isinstance(SimpleNamespace(pitch=69, start_s=0.0), NoteRef)  # no dur_s
    assert not isinstance(object(), NoteRef)
    assert _pairs(compare_attempt(_model(_heard(69, 0.0)), [note])) == [(0, 0)]

    @dataclass
    class _Plain:  # mutable, three fields only: anything with the three attributes will do
        pitch: int
        start_s: float
        dur_s: float

    assert _pairs(compare_attempt(_model(_heard(69, 0.0)), [_Plain(69, 0.0, 0.5)])) == [(0, 0)]


def _plain(value: Any) -> bool:
    if type(value) in (str, int, float, bool) or value is None:
        return True
    if type(value) is list:
        return all(_plain(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _plain(item) for key, item in value.items())
    return False


def test_as_record_is_plain_json() -> None:
    model = _model(_heard(69, 0.0, cents=3.0), _heard(71, 0.5), _heard(72, 1.0))
    result = compare_attempt(model, [_played(69, 0.0), _played(71, 0.625), _played(74, 1.75)])
    record = result.as_record()
    assert _plain(record) and set(record) == {"offset_s", "matched", "missed", "extra", "summary"}
    assert json.loads(json.dumps(record, allow_nan=False)) == record
    assert record["missed"] == [2] and record["extra"] == [2] and record["offset_s"] == 0.0
    assert record["matched"][0] == {
        "model_index": 0, "attempt_index": 0, "cents_error": pytest.approx(-3.0), "onset_error_ms": 0.0, "dur_ratio": 1.0,
    }
    assert record["summary"]["n_matched"] == 2 and type(record["summary"]["n_matched"]) is int

    nothing = compare_attempt(_model(), []).as_record()
    assert _plain(nothing) and json.loads(json.dumps(nothing, allow_nan=False)) == nothing
    assert nothing["summary"]["median_abs_cents"] is None

    record["matched"].clear()
    record["summary"]["n_model"] = 99
    assert len(result.matched) == 2 and result.summary["n_model"] == 3  # the record is a copy
    with pytest.raises(TypeError):
        result.summary["n_model"] = 0  # type: ignore[index]


def test_compare_refuses_a_bad_window() -> None:
    model = _model(_heard(69, 0.0))
    for bad in (0, -0.25, float("nan"), float("inf"), True, None, "0.25"):
        with pytest.raises(ValueError, match="onset_window_s"):
            compare_attempt(model, [_played(69, 0.0)], onset_window_s=bad)  # type: ignore[arg-type]


def test_comparison_types_are_frozen() -> None:
    match = Match(0, 0, 0.0, 0.0, 1.0)
    comparison = compare_attempt(_model(_heard(69, 0.0)), [_played(69, 0.0)])
    for sample in (match, comparison):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(sample, dataclasses.fields(sample)[0].name, None)
