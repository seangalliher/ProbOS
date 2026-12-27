"""AD-1378 S2 L6a (#1935): the violin skill and the chain that moves it along the lesson (contract section 13).

``VIOLIN_BY_EAR`` is the skill's definition. ``ViolinSkillChain`` is what a lesson calls at its three moments: when it opens she is
given the skill if she holds none (``opened``), each completed round is an exercise of it (``round_completed``), and at the close the
lesson is graded through the harness and the bridge moves her level (``closed``). Each call is total: a part that fails is logged
and the call goes on or ends without raising; only a cancellation passes through.

L6b2 (D23, P19): given the skill nature ledger (``probos.skills.nature``), ``closed`` also writes a complete by-ear pass to it, and when
the slot's latest row is of another timeline it restores the level that row proved. ``commission_from_nature`` is the one reader: at boot
it gives each successor the skill at FOLLOW, and her first complete pass restores the level. Nature comes only from that ledger.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any

from probos.skill_framework import AgentSkillService, ExerciseSource, ProficiencyLevel, SkillCategory, SkillDefinition
from probos.skills.nature import NatureRow, new_row_id
from probos.skills.violin.lesson import normalise_timeline
from probos.skills.violin.qualification import NAME, LessonAtClose, grade

if TYPE_CHECKING:
    from probos.cognitive.qual_skill_bridge import QualificationSkillBridge
    from probos.cognitive.qualification import QualificationHarness
    from probos.skills.nature import SkillNatureLedger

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
    takes a lesson record, which it does not change. ``nature`` is the skill nature ledger: ``None`` leaves ``closed`` as it was without
    one, and a ledger makes ``closed`` write what a complete pass proved and restore an inherited level (``closed`` says when).
    """

    def __init__(
        self,
        *,
        skills: AgentSkillService,
        harness: QualificationHarness | None,
        bridge: QualificationSkillBridge | None,
        timeline: Callable[[], str | None],
        nature: SkillNatureLedger | None = None,
    ) -> None:
        self._skills = skills
        self._harness = harness
        self._bridge = bridge
        self._timeline = timeline
        self._nature = nature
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
            exercised = await self._skills.record_exercise(agent_id, VIOLIN_BY_EAR.skill_id, source=ExerciseSource.PRACTICE)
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

        With a nature ledger, a complete pass (the harness passed, ``error`` is ``None`` and ``level_after`` is a level) is then written
        to it (``_record_proven``). The answer's ``level_after`` is then the level she holds once an inherited level has been restored
        (when it was, more than the one level the bridge moves), ``error`` is ``skill_not_updated`` when that restore failed, and the
        answer gains no key. Anything else reads and writes no ledger. The ledger's failures are logged there and never undo a move
        or an advancement.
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
        summary = {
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
        if self._nature is not None:
            await _record_proven(self._nature, self._skills, snapshot=snapshot, agent_id=agent_id, summary=summary, log_name=log_name)
        return summary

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


async def _record_proven(
    nature: SkillNatureLedger,
    skills: AgentSkillService,
    *,
    snapshot: Mapping[str, Any],
    agent_id: str,
    summary: dict[str, Any],
    log_name: str,
) -> None:
    """The nature ledger's one writer (D23): what a complete by-ear pass proved, after the bridge was asked.

    ``summary`` is the answer ``_closed`` built from ``snapshot``, the plain copy ``closed`` made of the record, and it is changed in place:
    ``level_after`` when an inherited level is restored, ``error`` when that restore fails. ``_closed`` calls this for every answer it
    builds when the chain holds a ledger; only a complete pass goes on (``passed`` is ``True``, ``error`` is ``None``, ``level_after`` is a
    level), and for anything else nothing is read or written. ``prev`` is the slot's latest row; one of another timeline is inherited, and
    when it proved a level above ``level_after`` one ``update_proficiency`` restores it (the bridge moves one level and cannot). The row is
    ``requalified`` when inherited, else ``proven``, and supersedes ``prev``. Each step fails alone: a ledger that cannot be read means no
    restore and no row (one WARNING); a restore that raises or finds no record means ``skill_not_updated`` and no row (one ERROR); a row
    that cannot be written is one ERROR and the level she holds stands. A cancellation passes through every step.
    """
    level_after = summary["level_after"]
    if summary["passed"] is not True or summary["error"] is not None or not isinstance(level_after, int):
        return
    skill_id = VIOLIN_BY_EAR.skill_id
    try:
        prev = await nature.latest(slot_id=agent_id, skill_id=skill_id)
    except Exception:
        logger.warning(
            "AD-1378 S2b: lesson %s: the skill nature ledger could not be read, so nothing was restored or written", log_name, exc_info=True
        )
        return
    inherited = None if prev is None or prev.proven["timeline_id"] == summary["timeline_id"] else prev
    if inherited is not None and inherited.proficiency > level_after:
        try:
            restored = await skills.update_proficiency(
                agent_id, skill_id, ProficiencyLevel(inherited.proficiency), source="qualification", notes=f"Qualification test '{NAME}' passed"
            )
            if restored is None:
                raise LookupError(f"the agent holds no {skill_id} record")
        except Exception:
            summary["error"] = SKILL_NOT_UPDATED
            logger.error("AD-1378 S2b: lesson %s: her level could not be restored (%s)", log_name, SKILL_NOT_UPDATED, exc_info=True)
            return
        level_after = summary["level_after"] = inherited.proficiency
    try:  # the row is built inside it: a record that lacks what the row is read from is this one ERROR, not a lost summary
        await nature.append(
            NatureRow(
                row_id=new_row_id(time.time()),
                kind="proven" if inherited is None else "requalified",
                skill_id=skill_id,
                agent_type=snapshot["agent_type"],
                slot_id=agent_id,
                proficiency=level_after,
                proven={
                    "agent_id": agent_id,
                    "callsign": snapshot["callsign"],
                    "timeline_id": summary["timeline_id"],
                    "qualification": NAME,
                    "score": summary["score"],
                    "lesson_id": summary["lesson_id"],
                    "take_ids": list(summary["take_ids"]),
                    "at": summary["at"],
                },
                model=None,
                supersedes=None if prev is None else prev.row_id,
            )
        )
    except Exception:
        logger.error(
            "AD-1378 S2b: lesson %s: the proven %s skill of slot %s could not be written to the nature ledger; the level she holds stands",
            log_name,
            skill_id,
            agent_id,
            exc_info=True,
        )


async def commission_from_nature(
    *,
    nature: SkillNatureLedger,
    skills: AgentSkillService,
    timeline_id: str | None,
    agent_type_of: Callable[[str], str | None],
) -> tuple[str, ...]:
    """The nature ledger's one reader (D23): at boot, give each successor the skill at FOLLOW. The slot ids it commissioned, in order.

    For each slot's latest ``violin_by_ear`` row, in slot order, the slot is skipped when the row is of ``timeline_id`` (the same timeline
    never inherits), when the live agent of the slot is not of the row's ``agent_type`` (``agent_type_of`` answers ``None`` for none),
    when her profile cannot be read (nothing is acquired blind) and when she already holds a ``violin_by_ear`` record, which
    ``acquire_skill`` would reset. Otherwise ``acquire_skill`` gives her the skill at FOLLOW with the source ``"commissioning"``, which
    names no row, and one INFO line says what the ledger holds for the Captain: her first passed by-ear qualification restores it
    (``_record_proven``). With no timeline, or a ledger that cannot be read (one WARNING), nothing is commissioned. Total: a failing step is
    logged and skipped, one slot's failure never keeps the next from being commissioned, and a cancellation passes through.
    """
    skill_id = VIOLIN_BY_EAR.skill_id
    if timeline_id is None:
        logger.debug("AD-1378 S2b: the vessel has no timeline, so no successor is commissioned from the skill nature ledger")
        return ()
    try:
        rows = await nature.rows(skill_id=skill_id)
    except Exception:
        logger.warning("AD-1378 S2b: the skill nature ledger could not be read, so no successor is commissioned from it", exc_info=True)
        return ()
    latest = {row.slot_id: row for row in rows}  # in file order, so the last row of a slot is the one kept
    commissioned: list[str] = []
    for slot in sorted(latest):
        row = latest[slot]
        try:
            if row.proven["timeline_id"] == timeline_id or agent_type_of(slot) != row.agent_type:
                continue
            profile = await skills.get_profile(slot)
            if any(item.skill_id == skill_id for item in profile.all_skills):
                continue
            await skills.acquire_skill(slot, skill_id, source="commissioning", proficiency=ProficiencyLevel.FOLLOW)
        except Exception:
            logger.warning("AD-1378 S2b: slot %s could not be commissioned from the skill nature ledger", slot, exc_info=True)
            continue
        commissioned.append(slot)
        logger.info(
            "AD-1378 S2b: %s (%s): the %s skill is commissioned at FOLLOW; nature row %s holds level %d (%s), restored by her first "
            "passed by-ear qualification",
            row.proven["callsign"],
            slot,
            skill_id,
            row.row_id,
            row.proficiency,
            ProficiencyLevel(row.proficiency).name,
        )
    return tuple(commissioned)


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
