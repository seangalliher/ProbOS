"""AD-1378 S2 L6a (#1935): the by-ear qualification of the violin skill (contract section 13).

``grade`` reads one lesson record, as the lesson's close hands it over, and counts her by-ear attempts on Twinkle phrase 1:
each round's attempt, made after hearing his phrase and before any correction. Three in a row with every note right and the
onsets inside the bounds pass. The grader reads the record only and changes nothing in it, and it is total: it answers ``None``
for a record it does not grade, whatever that record holds, one whose reads raise included (one WARNING, whose message holds nothing of
the record). ``ViolinByEarQualification`` is the harness's test over it; it grades a ``LessonAtClose`` and measures nothing on any
other run (the drift scheduler's weekly tier run, ``/qualify``).
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from probos.cognitive.qualification import TestResult
from probos.skills.violin.lesson import normalise_timeline, phrase_key_of

logger = logging.getLogger(__name__)

NAME = "violin_by_ear_twinkle_1"
QUALIFYING_LABEL = "Twinkle, phrase 1"
QUALIFYING_PHRASE_KEY = phrase_key_of(QUALIFYING_LABEL)
RUN_NEEDED = 3
MAX_MEDIAN_ONSET_MS = 60
MAX_ONSET_MS = 120
OFF_CLOSE_ERROR = "Not graded: this test grades a lesson at its close, and this run came with none."
REFUSED_ERROR = "Not graded: the lesson is not one this test grades."


@dataclass(frozen=True)
class LessonAtClose:
    """What the lesson's close hands the harness as its ``runtime``: the closed lesson's record, and the current crew's timeline."""

    record: Mapping[str, Any]
    timeline_id: str | None


@dataclass(frozen=True)
class Attempt:
    """One round's by-ear attempt. A figure that is not a plain number (a bool, text, a missing value, a NaN or an infinity)
    is ``None``; ``ok`` says whether the attempt met every condition of the qualification."""

    round: int
    take_id: str | None
    note_errors: int | float | None
    median_abs_onset_ms: int | float | None
    max_abs_onset_ms: int | float | None
    n_model: int | float | None
    ok: bool

    def as_detail(self) -> dict[str, Any]:
        return {
            "round": self.round,
            "take_id": self.take_id,
            "note_errors": self.note_errors,
            "median_abs_onset_ms": self.median_abs_onset_ms,
            "max_abs_onset_ms": self.max_abs_onset_ms,
            "n_model": self.n_model,
            "ok": self.ok,
        }


@dataclass(frozen=True)
class Grade:
    """A graded lesson: the score (the longest run of ok attempts, to a most of three, over three), whether it passed, the
    longest run, and the ``details`` the harness stores: ids and figures only."""

    score: float
    passed: bool
    longest_run: int
    details: dict[str, Any]


def by_ear_attempts(record: Mapping[str, Any]) -> tuple[Attempt, ...]:
    """The by-ear attempts of ``record``, by round: from ``record["rounds"]`` only (never the retention check, a retry or the
    model's block), the items whose ``round`` is a whole number from 1 and that hold an ``attempt`` mapping. A round number
    that comes twice counts once, by its first item that holds an attempt. Total: a record that holds anything else gives fewer
    attempts or none, and one whose reads raise gives none, with one WARNING whose message holds nothing of the record."""
    try:
        rounds = record.get("rounds") if isinstance(record, Mapping) else None
        if not isinstance(rounds, (list, tuple)):
            return ()
        lesson_id = record.get("lesson_id")
        found: dict[int, Attempt] = {}
        for item in rounds:
            number = item.get("round") if isinstance(item, Mapping) else None
            block = item.get("attempt") if isinstance(item, Mapping) else None
            if _is_int(number) and number >= 1 and isinstance(block, Mapping) and number not in found:
                found[number] = _attempt(number, block, lesson_id)
        return tuple(found[number] for number in sorted(found))
    except Exception:  # tier 2: a record that cannot be read has no attempts and is not graded; the exception info is the evidence
        logger.warning("AD-1378 S2: a lesson record could not be read for its by-ear attempts, so it has none", exc_info=True)
        return ()


def grade(record: Mapping[str, Any], *, agent_id: str, timeline_id: str | None) -> Grade | None:
    """The grade of ``record`` for ``agent_id`` on the crew of ``timeline_id``, or ``None`` when this test does not grade it.

    It grades a closed lesson that no restart ended, that names its lesson and is of this agent, on Twinkle phrase 1, of exactly
    this timeline (a lesson with no timeline is no crew's, so it is never graded), and that holds at least one by-ear attempt.
    ``score`` is the longest run of consecutive ok attempts, to a most of three, over three; three pass. ``take_ids`` are the
    first window of three ok attempts when it passed, else the first longest run. ``details`` carries ids and figures, never a
    note, a recording, a path or a state. A record whose reads raise is not graded either: ``None``, with one WARNING whose message
    holds nothing of the record.
    """
    try:
        return _grade(record, agent_id, timeline_id)
    except Exception:  # tier 2: a record that cannot be read is not graded; the exception info is the evidence
        logger.warning("AD-1378 S2: a lesson record could not be read for its grade, so it is not graded", exc_info=True)
        return None


def _grade(record: Mapping[str, Any], agent_id: str, timeline_id: str | None) -> Grade | None:
    if not isinstance(record, Mapping):
        return None
    current, lesson_id = normalise_timeline(timeline_id), record.get("lesson_id")
    graded = (
        record.get("status") == "closed"
        and record.get("ended_by") != "restart"
        and isinstance(agent_id, str)
        and agent_id != ""
        and record.get("agent_id") == agent_id
        and record.get("phrase_key") == QUALIFYING_PHRASE_KEY
        and current is not None
        and record.get("timeline_id") == current
        and isinstance(lesson_id, str)
        and lesson_id != ""
    )
    attempts = by_ear_attempts(record) if graded else ()
    if not attempts:
        return None
    runs = _runs(attempts)
    longest = max(runs, key=len, default=[])
    passed = len(longest) >= RUN_NEEDED
    window = next(run for run in runs if len(run) >= RUN_NEEDED)[:RUN_NEEDED] if passed else longest
    return Grade(
        score=min(len(longest), RUN_NEEDED) / RUN_NEEDED,
        passed=passed,
        longest_run=len(longest),
        details={
            "lesson_id": lesson_id,
            "phrase_key": QUALIFYING_PHRASE_KEY,
            "timeline_id": current,
            "take_ids": [attempt.take_id for attempt in window],
            "longest_run": len(longest),
            "bounds": {"note_errors": 0, "median_abs_onset_ms": MAX_MEDIAN_ONSET_MS, "max_abs_onset_ms": MAX_ONSET_MS},
            "attempts": [attempt.as_detail() for attempt in attempts],
        },
    )


class ViolinByEarQualification:
    """The harness's test of the violin skill (``QualificationTest``): ``run`` grades the lesson a ``LessonAtClose`` carries.

    Any other run (the drift scheduler's weekly tier run, ``/qualify``) and a lesson that ``grade`` does not grade measure nothing:
    the result is inconclusive with a fixed ``error``, so the harness captures no baseline from it and drift statistics leave it out.
    """

    name = NAME
    tier = 2
    threshold = 1.0
    description = "Three consecutive by-ear attempts on Twinkle phrase 1, each with every note right and the onsets within bounds."

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        started = time.perf_counter()
        at_close = isinstance(runtime, LessonAtClose)
        graded = grade(runtime.record, agent_id=agent_id, timeline_id=runtime.timeline_id) if at_close else None
        if graded is None:
            return TestResult(
                agent_id=agent_id,
                test_name=NAME,
                tier=self.tier,
                score=0.0,
                passed=False,
                timestamp=time.time(),
                duration_ms=0.0,
                error=REFUSED_ERROR if at_close else OFF_CLOSE_ERROR,
                inconclusive=True,
            )
        return TestResult(
            agent_id=agent_id,
            test_name=NAME,
            tier=self.tier,
            score=graded.score,
            passed=graded.passed,
            timestamp=time.time(),
            duration_ms=(time.perf_counter() - started) * 1000.0,
            details=graded.details,
        )


def _is_int(value: object) -> bool:
    return type(value) is int


def _plain(value: object) -> int | float | None:
    """``value`` when it is a plain number (an int or a float, never a bool, and finite); else ``None``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if isinstance(value, int) or math.isfinite(value) else None


def _within(value: object, most: int) -> bool:
    figure = _plain(value)
    return figure is not None and 0 <= figure <= most


def _attempt(number: int, block: Mapping[str, Any], lesson_id: object) -> Attempt:
    """The attempt of round ``number``. It is ok only if it was measured against his phrase of this round of this lesson, names a
    take, has a whole-number zero for ``note_errors`` and has its two onset figures plain numbers inside their bounds."""
    measured = block.get("measured")
    measured = measured if isinstance(measured, Mapping) else {}
    stats = measured.get("stats")
    stats = stats if isinstance(stats, Mapping) else {}
    against = measured.get("against")
    against = against if isinstance(against, Mapping) else {}
    take_id = block.get("take_id")
    errors = stats.get("note_errors")
    median, most = stats.get("median_abs_onset_ms"), stats.get("max_abs_onset_ms")
    ok = (
        against.get("beat") == "phrase"
        and _is_int(against.get("round"))
        and against.get("round") == number
        and isinstance(lesson_id, str)
        and lesson_id != ""
        and against.get("lesson_id") == lesson_id
        and isinstance(take_id, str)
        and take_id != ""
        and _is_int(errors)
        and errors == 0
        and _within(median, MAX_MEDIAN_ONSET_MS)
        and _within(most, MAX_ONSET_MS)
    )
    return Attempt(
        round=number,
        take_id=take_id if isinstance(take_id, str) else None,
        note_errors=_plain(errors),
        median_abs_onset_ms=_plain(median),
        max_abs_onset_ms=_plain(most),
        n_model=_plain(stats.get("n_model")),
        ok=ok,
    )


def _runs(attempts: tuple[Attempt, ...]) -> list[list[Attempt]]:
    """The runs of consecutive ok attempts, in order. A round with no attempt is not in ``attempts`` and so breaks nothing; an
    attempt that is not ok ends the run before it."""
    runs: list[list[Attempt]] = []
    previous_ok = False
    for attempt in attempts:
        if attempt.ok:
            if previous_ok:
                runs[-1].append(attempt)
            else:
                runs.append([attempt])
        previous_ok = attempt.ok
    return runs
