"""AD-1379 S2 (#1945): what idleness would do to skill levels, in shadow. No level is written.

With ``dreaming.skill_decay_shadow_enabled`` on (off by default), every full dream reads the skill records that
idleness could lower, works out the level each would have, and has ``AgentSkillService.save_decay_shadow`` store the
answer. Idle time is vessel-active: a stasis adds none. The wall-clock figure stands beside it, so that a reader sees
what leaving the stasis out changed. The Captain rules on that evidence before a level is ever lowered.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING, Any

from probos.substrate.vessel_clock import active_age

if TYPE_CHECKING:
    from probos.skill_framework import AgentSkillRecord, AgentSkillService
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)

_DAY_SECONDS = 86400.0


def _level_after(level: int, idle_days: float, decay_days: int) -> int:
    """One level lower for each whole decay period, never below FOLLOW."""
    return max(1, level - int(idle_days / decay_days))


def idle_report(
    candidates: Iterable[tuple[AgentSkillRecord, int]], clock: VesselClock, now: float,
) -> list[dict[str, Any]]:
    """The records whose level idleness would lower, each given with its skill's decay period in days.

    A line whose ``would_be`` equals its ``level`` is a record spared because the stasis was left out: only the wall
    clock would lower it. Active time is never more than wall time, so the wall figure alone decides who is listed.
    """
    lines: list[dict[str, Any]] = []
    for record, decay_days in candidates:
        if decay_days <= 0:
            continue  # a skill with no decay period does not fade
        level = record.proficiency.value
        active_days = active_age(clock, record.last_exercised, now) / _DAY_SECONDS
        wall_days = active_age(None, record.last_exercised, now) / _DAY_SECONDS
        would_be = _level_after(level, active_days, decay_days)
        would_be_wall = _level_after(level, wall_days, decay_days)
        if would_be_wall < level:
            lines.append({
                "agent_id": record.agent_id,
                "skill_id": record.skill_id,
                "level": level,
                "would_be": would_be,
                "would_be_wall": would_be_wall,
                "active_idle_days": round(active_days, 2),
                "wall_idle_days": round(wall_days, 2),
                # None when no stated source has this time: a level change moves last_exercised too
                "last_source": next(
                    (
                        name for name, tally in record.exercise_sources.items()
                        if tally["last"] == record.last_exercised
                    ),
                    None,
                ),
            })
    return lines


def decay_shadow_step(
    *,
    skills: Callable[[], AgentSkillService | None],
    clock: Callable[[], VesselClock | None],
    wall: Callable[[], float] = time.time,
) -> Callable[[], Awaitable[None]]:
    """The dream step. Service and clock are read at each call, so one that stopped at shutdown is simply absent."""

    async def step() -> None:
        service, vessel_clock = skills(), clock()
        if service is None or vessel_clock is None:
            return  # without the clock a stasis would count as idleness
        now = wall()
        candidates = await service.decay_candidates()
        lines = idle_report(candidates, vessel_clock, now)
        would_drop = sum(line["would_be"] < line["level"] for line in lines)
        new = await service.save_decay_shadow(
            now=now, examined=len(candidates), stases=len(vessel_clock.intervals()), would_drop=would_drop, lines=lines,
        )
        if new:
            logger.info(
                "AD-1379: skill decay in shadow: of %d levels above FOLLOW, idleness would lower %d, and %d more if a "
                "stasis counted. No level was changed",
                len(candidates), would_drop, len(lines) - would_drop,
            )

    return step


def wire_decay_shadow(runtime: Any, engine: Any) -> bool:
    """Give ``engine`` the step when the Captain turned the shadow on; True when wired."""
    if runtime.config.dreaming.skill_decay_shadow_enabled is not True:
        return False
    engine.set_skill_decay_shadow(decay_shadow_step(
        skills=lambda: runtime.skill_service, clock=lambda: runtime.vessel_clock,
    ))
    logger.info("AD-1379: skill decay shadow wired: each full dream reports what idleness would lower, and lowers nothing")
    return True
