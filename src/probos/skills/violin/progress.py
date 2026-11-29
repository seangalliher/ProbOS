"""AD-1378 S2 — progress across lessons (pure, standard library only).

``lesson_stats`` turns one answer into figures: her notes are exact pitches, so a right note's cents figure is the
Captain's intonation and the headline pitch measure is the count of wrong, missed and extra notes. ``progress``
reads the figures the lesson records already hold (it recomputes nothing and stores nothing) and compares each
lesson's round-1 attempt, per crew timeline. S1's ``Comparison`` is read structurally, as an object or as its
``as_record()`` dict: ``matched``, ``missed``, ``extra`` and ``summary``; nothing is imported from
``probos.audio.hearing``. Contract: section 6 of ``prompts/ad-1378-s2-the-lesson-loop.md``.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone, tzinfo
from typing import Any, Protocol

# S1's onset error on a re-bowed attack: a change this small is not a change.
ONSET_SAME_MS = 25
CAVEAT = (
    "Each row is one lesson. With three lessons this is a direction, not a trend; "
    "the figures are as measured, not adjusted."
)
STATS_KEYS = (
    "n_model",
    "wrong_notes",
    "missed",
    "extra",
    "note_errors",
    "note_accuracy",
    "median_abs_onset_ms",
    "max_abs_onset_ms",
    "tempo_ratio",
    "median_abs_ioi_error_pct",
    "median_abs_cents_incl_captain_intonation",
)


class ComparisonLike(Protocol):
    """What S1's ``Comparison`` offers. Each ``matched`` item carries ``model_index`` and ``attempt_index``."""

    @property
    def matched(self) -> Sequence[Any]: ...

    @property
    def missed(self) -> Sequence[int]: ...

    @property
    def extra(self) -> Sequence[int]: ...

    @property
    def summary(self) -> Mapping[str, Any]: ...


def lesson_stats(
    model_notes: Sequence[Any], attempt_notes: Sequence[Any], comparison: ComparisonLike | Mapping[str, Any]
) -> dict[str, Any]:
    """The figures of one answer. ``model_notes`` are the heard notes (``midi``, ``start_s``) and ``attempt_notes``
    hers (``pitch``, ``start_s``), each an object or a dict. An empty model gives every figure as ``None``.

    ``wrong_notes`` are matched pairs whose pitch differs from the heard note's MIDI number; a cents figure never
    makes a note wrong. ``median_abs_cents_incl_captain_intonation`` is S1's median, which includes his intonation.
    ``tempo_ratio`` is her first-to-last matched onset span over his. ``median_abs_ioi_error_pct`` normalises each
    phrase's inter-onset intervals by their own mean, so a steady change of tempo leaves it unchanged.
    """
    n_model = len(model_notes)
    if n_model == 0:
        return dict.fromkeys(STATS_KEYS)
    matched = sorted(_read(comparison, "matched"), key=lambda pair: _read(pair, "model_index"))
    heard = [model_notes[_read(pair, "model_index")] for pair in matched]
    played = [attempt_notes[_read(pair, "attempt_index")] for pair in matched]
    wrong = sum(1 for his, hers in zip(heard, played) if _read(hers, "pitch") != _read(his, "midi"))
    missed = len(_read(comparison, "missed"))
    extra = len(_read(comparison, "extra"))
    summary = _read(comparison, "summary")
    his_onsets = [_read(note, "start_s") for note in heard]
    her_onsets = [_read(note, "start_s") for note in played]
    return {
        "n_model": n_model,
        "wrong_notes": wrong,
        "missed": missed,
        "extra": extra,
        "note_errors": wrong + missed + extra,
        "note_accuracy": (n_model - wrong - missed) / n_model,
        "median_abs_onset_ms": summary.get("median_abs_onset_ms"),
        "max_abs_onset_ms": summary.get("max_abs_onset_ms"),
        "tempo_ratio": _tempo_ratio(his_onsets, her_onsets),
        "median_abs_ioi_error_pct": _ioi_error_pct(his_onsets, her_onsets),
        "median_abs_cents_incl_captain_intonation": summary.get("median_abs_cents"),
    }


def progress(
    lessons: Sequence[Mapping[str, Any]],
    *,
    phrase_key: str,
    timeline_id: str | None,
    tz: tzinfo | None = None,
) -> dict[str, Any]:
    """The series of one agent's lessons on one phrase, for one crew timeline.

    ``lessons`` are that agent's parsed lesson records (the caller filters by agent), closed and open alike. Only
    those with this ``phrase_key`` and exactly this ``timeline_id`` count: a lesson with no timeline is its own
    series, never joined to another crew's. Rows run oldest first. Each ``direction`` compares the first value of
    the series with the last: ``fell`` or ``rose``, ``unchanged`` (equal, or within ``ONSET_SAME_MS`` for onsets),
    or ``insufficient`` (fewer than two values). ``tz`` is the zone the row dates are local to (the machine's own
    when ``None``).
    """
    chosen = [
        lesson
        for lesson in lessons
        if lesson.get("phrase_key") == phrase_key and lesson.get("timeline_id") == timeline_id
    ]
    chosen.sort(key=lambda lesson: (_when(lesson["started_at"]), lesson["lesson_id"]))
    rows = [_row(lesson, tz) for lesson in chosen]
    return {
        "phrase_key": phrase_key,
        "timeline_id": timeline_id,
        "rows": rows,
        "direction": {
            "note_errors": _direction(_series(rows, "first_attempt", "note_errors"), tolerance=0),
            "median_abs_onset_ms": _direction(
                _series(rows, "first_attempt", "median_abs_onset_ms"), tolerance=ONSET_SAME_MS
            ),
            "retention_note_errors": _direction(_series(rows, "retention", "note_errors"), tolerance=0),
        },
        "caveat": CAVEAT,
    }


def _row(lesson: Mapping[str, Any], tz: tzinfo | None) -> dict[str, Any]:
    rounds = lesson.get("rounds") or []
    first_round = next((item for item in rounds if _dig(item, "round") == 1), None)
    return {
        "lesson_id": lesson["lesson_id"],
        "date": _when(lesson["started_at"]).astimezone(tz).date().isoformat(),
        "first_attempt": _stats(_dig(first_round, "attempt", "measured", "stats")),
        "retention": _stats(_dig(lesson, "retention", "measured", "stats")),
        "rounds_completed": sum(1 for item in rounds if _dig(item, "completed") is True),
        "clean_retries": sum(1 for item in rounds if _dig(item, "retry", "measured", "stats", "note_errors") == 0),
        "stasis_before": bool(_dig(lesson, "start_check", "stasis_before")),
    }


def _series(rows: Sequence[Mapping[str, Any]], key: str, stat: str) -> list[float]:
    values = (_dig(row, key, stat) for row in rows)
    return [value for value in values if value is not None]


def _direction(values: Sequence[float], *, tolerance: float) -> str:
    if len(values) < 2:
        return "insufficient"
    change = values[-1] - values[0]
    if abs(change) <= tolerance:
        return "unchanged"
    return "fell" if change < 0 else "rose"


def _tempo_ratio(his: Sequence[float], hers: Sequence[float]) -> float | None:
    if len(his) < 2 or his[-1] - his[0] <= 0:
        return None
    return (hers[-1] - hers[0]) / (his[-1] - his[0])


def _ioi_error_pct(his: Sequence[float], hers: Sequence[float]) -> float | None:
    if len(his) < 2:
        return None
    his_gaps = [after - before for before, after in zip(his, his[1:])]
    her_gaps = [after - before for before, after in zip(hers, hers[1:])]
    his_mean = sum(his_gaps) / len(his_gaps)
    her_mean = sum(her_gaps) / len(her_gaps)
    if his_mean <= 0 or her_mean <= 0:
        return None
    return statistics.median(
        abs(her_gap / her_mean - his_gap / his_mean) * 100.0 for his_gap, her_gap in zip(his_gaps, her_gaps)
    )


def _when(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _read(item: Any, name: str) -> Any:
    return item[name] if isinstance(item, Mapping) else getattr(item, name)


def _dig(item: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(item, Mapping):
            return None
        item = item.get(key)
    return item


def _stats(stats: Any) -> dict[str, Any] | None:
    return dict(stats) if isinstance(stats, Mapping) else None
