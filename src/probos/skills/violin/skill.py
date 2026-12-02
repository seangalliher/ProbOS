"""AD-1378 S2 L6a (#1935): the violin skill and the chain that moves it along the lesson (contract section 13).

``VIOLIN_BY_EAR`` is the skill's definition. ``ViolinSkillChain`` is what a lesson calls at its three moments: when it opens she is
given the skill if she holds none (``opened``), each completed round is an exercise of it (``round_completed``), and at the close the
lesson is graded through the harness and the bridge moves her level (``closed``). Each call is total: a part that fails is logged
and the call goes on or ends without raising; only a cancellation passes through.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from probos.skill_framework import AgentSkillService, ProficiencyLevel, SkillCategory, SkillDefinition
from probos.skills.violin.lesson import normalise_timeline
from probos.skills.violin.qualification import NAME, LessonAtClose, grade

if TYPE_CHECKING:
    from probos.cognitive.qual_skill_bridge import QualificationSkillBridge
    from probos.cognitive.qualification import QualificationHarness

logger = logging.getLogger(__name__)

VIOLIN_BY_EAR = SkillDefinition(
    skill_id="violin_by_ear",
    name="Violin, by ear",
    category=SkillCategory.ACQUIRED,
    origin="acquired",
    domain="*",
    decay_rate_days=90,
    description=(
        "Playing a synthesizer violin voice by ear: reproducing a phrase the Captain plays, "
        "measured by the hearing faculty against what he played."
    ),
)
NOT_RUN = "not_run"
SKILL_NOT_UPDATED = "skill_not_updated"
NOT_GRADED = "not_graded"


class ViolinSkillChain:
    """The violin skill's three moments in a lesson, over the agent skill service, the qualification harness and the bridge.

    ``harness`` and ``bridge`` may be ``None``: ``opened`` and ``round_completed`` still keep her record, and ``closed`` grades
    nothing. ``timeline`` returns the vessel's instance id (``"unknown"``, empty and a failing read are no timeline). Each method
    takes a lesson record, which it does not change.
    """

    def __init__(
        self,
        *,
        skills: AgentSkillService,
        harness: QualificationHarness | None,
        bridge: QualificationSkillBridge | None,
        timeline: Callable[[], str | None],
    ) -> None:
        self._skills = skills
        self._harness = harness
        self._bridge = bridge
        self._timeline = timeline
        self._acquiring = asyncio.Lock()

    async def opened(self, record: Mapping[str, Any]) -> None:
        """Give her the skill at FOLLOW, by mentoring, when she holds no record of it. ``acquire_skill`` is an upsert that
        resets a record's level and its exercises, so it is never called when she holds one (a suspended record included). A
        failure is one WARNING, and the next lesson start tries again."""
        lesson_id, agent_id = _lesson_of(record), _agent_of(record)
        if agent_id is None:
            logger.warning(
                "AD-1378 S2: lesson %s: no agent could be read from the record, so no %s skill was given",
                lesson_id,
                VIOLIN_BY_EAR.skill_id,
            )
            return
        try:
            async with self._acquiring:
                profile = await self._skills.get_profile(agent_id)
                if any(item.skill_id == VIOLIN_BY_EAR.skill_id for item in profile.all_skills):
                    return
                await self._skills.acquire_skill(
                    agent_id, VIOLIN_BY_EAR.skill_id, source="mentoring", proficiency=ProficiencyLevel.FOLLOW
                )
        except Exception:
            logger.warning(
                "AD-1378 S2: lesson %s: the %s skill could not be given, so the next lesson start tries again",
                lesson_id,
                VIOLIN_BY_EAR.skill_id,
                exc_info=True,
            )
            return
        logger.info("AD-1378 S2: lesson %s: the agent holds no %s skill yet; given at FOLLOW", lesson_id, VIOLIN_BY_EAR.skill_id)

    async def round_completed(self, record: Mapping[str, Any]) -> None:
        """Record one exercise of the skill. A failure is one WARNING and is not retried; a missing record is no error."""
        lesson_id, agent_id = _lesson_of(record), _agent_of(record)
        if agent_id is None:
            logger.warning("AD-1378 S2: lesson %s: no agent could be read from the record, so no exercise was recorded", lesson_id)
            return
        try:
            exercised = await self._skills.record_exercise(agent_id, VIOLIN_BY_EAR.skill_id)
        except Exception:
            logger.warning(
                "AD-1378 S2: lesson %s: an exercise of the %s skill could not be recorded", lesson_id, VIOLIN_BY_EAR.skill_id, exc_info=True
            )
            return
        if exercised is None:
            logger.debug(
                "AD-1378 S2: lesson %s: the agent holds no %s record, so no exercise was recorded", lesson_id, VIOLIN_BY_EAR.skill_id
            )

    async def closed(self, record: Mapping[str, Any]) -> dict[str, Any] | None:
        """Grade the closed lesson and let the bridge move her level; the answer for the lesson record's ``summary.qualification``.

        ``record`` is a plain JSON record (the lesson service gives each hook a deep copy of one), read exactly once, into a snapshot that
        everything after reads: the answer's ``lesson_id`` is the one the harness graded and, when it answered, its ``take_ids`` are those
        it stored. A record that cannot be snapshotted (a read raises, a value is not strict JSON (NaN and infinity included), a reference
        is circular, or it or a mapping in it is not a ``dict``) is one WARNING and ``None``, with nothing run, stored or advanced.

        ``None`` as well when the harness or the bridge is absent, no agent can be read from the record (one WARNING) or the grader
        does not grade this lesson (nothing is graded and nothing written), and when something unexpected fails, which is one ERROR.
        Otherwise the answer holds ``name``, ``passed``, ``score``, ``level_before``, ``level_after``, ``lesson_id``, ``take_ids``,
        ``timeline_id``, ``at`` and ``error``: ``None``, or one fixed code: ``not_run`` (the harness raised: no score),
        ``skill_not_updated`` (the bridge raised) or ``not_graded`` (the test measured nothing). The bridge is asked once whenever
        the harness answered, and moves her at most one level.
        """
        try:
            snapshot = _snapshot(record)
        except Exception:  # tier 2: a record that cannot be read is dropped whole; a cancellation still passes through
            logger.warning("AD-1378 S2: a lesson record could not be read for its close, so nothing was graded", exc_info=True)
            return None
        del record  # from here on the snapshot is all that is read
        log_name = _lesson_of(snapshot)
        try:
            return await self._closed(snapshot, log_name)
        except Exception:
            logger.error("AD-1378 S2: lesson %s: the qualification at its close failed unexpectedly", log_name, exc_info=True)
            return None

    async def _closed(self, snapshot: dict[str, Any], log_name: str) -> dict[str, Any] | None:
        """``snapshot`` is the plain copy ``closed`` made of the record, and ``log_name`` is what the log lines call the lesson."""
        if self._harness is None or self._bridge is None:
            return None
        agent_id = _agent_of(snapshot)
        if agent_id is None:
            logger.warning("AD-1378 S2: lesson %s: no agent could be read from the record, so nothing was graded", log_name)
            return None
        timeline_id = self._current_timeline()
        graded = grade(snapshot, agent_id=agent_id, timeline_id=timeline_id)
        if graded is None:
            return None
        level_before = await self._level_of(agent_id, log_name)
        result = None
        error: str | None = None
        try:
            result = await self._harness.run_test(agent_id, NAME, LessonAtClose(snapshot, timeline_id))
        except Exception:
            error = NOT_RUN
            logger.error("AD-1378 S2: lesson %s: the qualification could not be run (%s)", log_name, error, exc_info=True)
        advancement = None
        if result is not None:
            try:
                advancement = await self._bridge.process_qualification(agent_id, NAME, result.score, result.passed)
            except Exception:
                error = SKILL_NOT_UPDATED
                logger.error("AD-1378 S2: lesson %s: her level could not be updated (%s)", log_name, error, exc_info=True)
            if error is None and (result.inconclusive or result.error):
                error = NOT_GRADED
                logger.error("AD-1378 S2: lesson %s: the qualification measured nothing (%s)", log_name, error)
        details = result.details if result is not None else None
        take_ids = details.get("take_ids") if isinstance(details, Mapping) else None
        return {
            "name": NAME,
            "passed": False if result is None else result.passed,
            "score": None if result is None else result.score,
            "level_before": level_before,
            "level_after": level_before if advancement is None else advancement.to_level,
            "lesson_id": graded.details["lesson_id"],
            "take_ids": list(take_ids) if isinstance(take_ids, list) and all(isinstance(item, str) for item in take_ids) else [],
            "timeline_id": timeline_id,
            "at": snapshot.get("ended_at"),
            "error": error,
        }

    def _current_timeline(self) -> str | None:
        try:
            return normalise_timeline(self._timeline())
        except Exception:  # tier 2: no timeline grades nothing, and the lesson is still closed
            logger.warning("AD-1378 S2: the vessel's instance id could not be read, so no lesson is graded this close", exc_info=True)
            return None

    async def _level_of(self, agent_id: str, log_name: str) -> int | None:
        """Her level of the skill, or ``None`` when she holds no record or the read failed."""
        try:
            profile = await self._skills.get_profile(agent_id)
        except Exception:
            logger.warning("AD-1378 S2: lesson %s: her %s level could not be read", log_name, VIOLIN_BY_EAR.skill_id, exc_info=True)
            return None
        return next((item.proficiency.value for item in profile.all_skills if item.skill_id == VIOLIN_BY_EAR.skill_id), None)


def _snapshot(record: object) -> dict[str, Any]:
    """The one read of a lesson record: a strict JSON copy (no NaN or infinity), as its Ship's Records entry holds it. It raises for
    anything strict JSON does not write (a mapping that is not a ``dict`` included) and for a record that is not a JSON object."""
    snapshot = json.loads(json.dumps(record, allow_nan=False))
    if not isinstance(snapshot, dict):
        raise TypeError("a lesson record is a JSON object")
    return snapshot


def _lesson_of(record: object) -> str:
    """The record's lesson id for a log line: ``"(no lesson id)"`` when it holds none or cannot be read."""
    try:
        lesson_id = record.get("lesson_id") if isinstance(record, Mapping) else None
    except Exception:  # a record that cannot be read is named by what it lacks; the caller logs the fault it causes
        lesson_id = None
    return lesson_id if isinstance(lesson_id, str) and lesson_id else "(no lesson id)"


def _agent_of(record: object) -> str | None:
    """The record's agent id, or ``None`` when it is not a non-empty string or the record cannot be read."""
    try:
        agent_id = record.get("agent_id") if isinstance(record, Mapping) else None
    except Exception:  # a record that cannot be read names no agent; the caller logs the fault it causes
        agent_id = None
    return agent_id if isinstance(agent_id, str) and agent_id else None
