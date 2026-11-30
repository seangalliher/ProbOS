"""AD-1378 S1 — comparing an attempt with a model phrase the faculty heard (pure, standard library only).

S2's lesson loop writes ``Comparison.as_record()`` into the take record's ``measured`` key. Every error is **attempt
minus model**. There is no tempo warping: a different tempo shows as growing onset errors, which is the honest reading.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

from probos.audio.hearing.features import HeardNote, HeardPhrase

ONSET_WINDOW_S = 0.25
GAP_COST = 1.0  # a model note missed, or an attempt note extra
WRONG_PITCH_COST = 0.5  # added to a match whose attempt pitch is not the model note's MIDI number
_UNIT_ROUNDOFF = 2.0**-53


def _tie_eps(k: int, t_max: float, window: float) -> float:
    """The float-error bound of one comparison of two path costs: two costs closer than this are a tie.

    Each gap ``|a + offset - h|`` carries about ``8 * t_max * u`` seconds of rounding error (four inputs, each rounded
    within half an ulp, plus three float operations; ``u = 2 ** -53``), which divided by the window is cost error. A
    path adds up at most ``k`` costs, and the summation contributes about ``1.5 * k * k * u``. The leading 4 is the
    difference of two paths (2) times a safety factor (2). Below this bound floats cannot tell a tie from a real
    difference.

    The bound is applied at each decision of the alignment, against the least cost of what follows, so the allowances
    can add up along the path taken: the alignment returned costs at most ``k * tie_eps`` more than the least (see
    ``compare_attempt``).

    ``t_max / window`` is evaluated first, so the result is ``inf`` only when that quotient exceeds the float range (a
    window too small for the times); then every cost is a tie, broken by the earlier index. A computed ``t_max`` that
    is not finite (start times or an offset near the float range) is outside the domain of the bound.
    """
    if k <= 0:
        return 0.0
    scale = t_max / window
    return 32 * _UNIT_ROUNDOFF * k * scale + 4 * _UNIT_ROUNDOFF * k * (1 + 1.5 * k)


@runtime_checkable
class NoteRef(Protocol):
    """What the attempt's notes must offer; read-only, so a frozen dataclass such as S0's ``Note`` satisfies it."""

    @property
    def pitch(self) -> int: ...

    @property
    def start_s(self) -> float: ...

    @property
    def dur_s(self) -> float: ...


@dataclass(frozen=True)
class Match:
    model_index: int
    attempt_index: int
    cents_error: float
    onset_error_ms: float
    dur_ratio: float


@dataclass(frozen=True)
class Comparison:
    """The attempt shifted by ``offset_s`` and aligned in order with the model.

    ``summary`` holds ``n_model``, ``n_attempt``, ``n_matched`` and, from the matches (``None`` when there are none),
    ``median_abs_cents``, ``median_abs_onset_ms`` and ``max_abs_onset_ms``.
    """

    offset_s: float
    matched: tuple[Match, ...]
    missed: tuple[int, ...]
    extra: tuple[int, ...]
    summary: Mapping[str, int | float | None]

    def as_record(self) -> dict[str, Any]:
        """Plain JSON types only: dicts, lists, numbers and ``None``."""
        return {
            "offset_s": self.offset_s,
            "matched": [asdict(match) for match in self.matched],
            "missed": list(self.missed),
            "extra": list(self.extra),
            "summary": dict(self.summary),
        }


def _match(model_index: int, attempt_index: int, model: HeardNote, played: NoteRef, offset_s: float) -> Match:
    return Match(
        model_index=model_index,
        attempt_index=attempt_index,
        cents_error=100.0 * (played.pitch - (model.midi + model.cents / 100.0)),
        onset_error_ms=1000.0 * (played.start_s + offset_s - model.start_s),
        dur_ratio=played.dur_s / model.dur_s,
    )


def compare_attempt(
    model: HeardPhrase,
    attempt: Sequence[NoteRef],
    *,
    onset_window_s: float = ONSET_WINDOW_S,
) -> Comparison:
    """Align an attempt with the model and measure each matched note.

    The attempt is shifted so its first note's onset sits on the model's first note's onset (``offset_s``), then
    aligned in order (Needleman-Wunsch): a missed or extra note costs ``GAP_COST``; a match costs
    ``min(1, |onset gap| / onset_window_s)`` plus ``WRONG_PITCH_COST`` for a different pitch, and is allowed only
    within ``onset_window_s``. At each step it takes, among the options whose cost is within the float-error bound
    ``_tie_eps`` of the least, the one whose matched ``(model_index, attempt_index)`` pairs come first in lexicographic
    order, so ties go to the earlier index. Because that allowance applies at each step, the alignment returned costs at
    most ``(n + m) * _tie_eps(n + m, t_max, onset_window_s)`` more than the least cost (for 200 notes over 60 s, about
    4e-8, or 10 ns of onset at the default window). No alignment cheaper than the returned one by more than that exists.
    The window test compares the computed gap with ``onset_window_s`` in floats, so a pair whose gap lies within the
    gap's own rounding error of the window (about ``8 * t_max * 2 ** -53`` seconds, about 5e-14 s when ``t_max`` is 60
    s; see ``_tie_eps``) may be admitted or refused. The bound above holds over the pairs as admitted.
    Raises ``ValueError`` for a window that is not a positive finite number.
    """
    if type(onset_window_s) not in (int, float) or not math.isfinite(onset_window_s) or onset_window_s <= 0:
        raise ValueError("onset_window_s must be a positive finite number of seconds")
    heard = model.notes
    n, m = len(heard), len(attempt)
    offset_s = heard[0].start_s - attempt[0].start_s if heard and attempt else 0.0
    t_max = max((abs(note.start_s) for side in (heard, attempt) for note in side), default=0.0) + abs(offset_s)
    eps = _tie_eps(n + m, t_max, onset_window_s)

    def tied(a: float, b: float) -> bool:
        return abs(a - b) <= eps

    def pair_cost(i: int, j: int) -> float | None:
        gap = abs(attempt[j].start_s + offset_s - heard[i].start_s)
        if gap > onset_window_s:
            return None
        return min(1.0, gap / onset_window_s) + (0.0 if attempt[j].pitch == heard[i].midi else WRONG_PITCH_COST)

    # rest[i][j]: the cheapest way to align heard[i:] with attempt[j:]; first[i][j]: the first matched pair of the
    # smallest such alignment (the pairs after it are the smallest alignment of what follows it, so the first pair
    # decides a tie), empty when that alignment matches nothing
    rest = [[(n - i + m - j) * GAP_COST for j in range(m + 1)] for i in range(n + 1)]
    first: list[list[tuple[int, int] | tuple[()]]] = [[()] * (m + 1) for _ in range(n + 1)]
    step = [[""] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            skip_model, skip_attempt = GAP_COST + rest[i + 1][j], GAP_COST + rest[i][j + 1]
            cost = pair_cost(i, j)
            take = None if cost is None else cost + rest[i + 1][j + 1]
            best = min(skip_model, skip_attempt) if take is None else min(skip_model, skip_attempt, take)
            rest[i][j] = best
            if take is not None and tied(take, best):  # (i, j) is the smallest pair that can come first
                step[i][j], first[i][j] = "match", (i, j)
            elif tied(skip_model, best) and (not tied(skip_attempt, best) or first[i + 1][j] <= first[i][j + 1]):
                step[i][j], first[i][j] = "miss", first[i + 1][j]
            else:
                step[i][j], first[i][j] = "extra", first[i][j + 1]

    matched: list[Match] = []
    missed: list[int] = []
    extra: list[int] = []
    i = j = 0
    while i < n and j < m:
        if step[i][j] == "match":
            matched.append(_match(i, j, heard[i], attempt[j], offset_s))
            i, j = i + 1, j + 1
        elif step[i][j] == "miss":
            missed.append(i)
            i += 1
        else:
            extra.append(j)
            j += 1
    missed.extend(range(i, n))
    extra.extend(range(j, m))

    cents = [abs(match.cents_error) for match in matched]
    onsets = [abs(match.onset_error_ms) for match in matched]
    summary = {
        "n_model": n,
        "n_attempt": m,
        "n_matched": len(matched),
        "median_abs_cents": statistics.median(cents) if matched else None,
        "median_abs_onset_ms": statistics.median(onsets) if matched else None,
        "max_abs_onset_ms": max(onsets) if matched else None,
    }
    return Comparison(
        offset_s=offset_s,
        matched=tuple(matched),
        missed=tuple(missed),
        extra=tuple(extra),
        summary=MappingProxyType(summary),
    )
