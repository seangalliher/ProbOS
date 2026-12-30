"""AD-1379 S3a (#1945): the ship's record of an agent's own skills, as one short section of its system prompt.

An agent holds each core and role skill from its first day, whether it has used the skill or not. The section says
which skills have a use on record, and what kind of use, and which have none. It never says that the agent has not
done something: the record can miss a use.

``own_skills_section`` reads the records for each prompt. It does not touch ``agent._skill_profile``, the copy from
onboarding that the proficiency gate reads: a fresh copy there would change which skills load. Nothing here writes.

Layer: COGNITIVE. Imports the stdlib, and ``probos.skill_framework`` for annotations.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.skill_framework import AgentSkillRecord

__all__ = ["SECTION_MAX", "own_skills_section"]

logger = logging.getLogger(__name__)

#: Characters of the whole section, its heading included.
SECTION_MAX = 600
#: Characters of one skill's name.
_NAME_MAX = 60
#: ``ExerciseSource`` value -> the words the agent reads, in the order shown.
_SOURCE_WORDS = {"duty": "real work", "practice": "practice", "dream": "dreams"}
_NO_SOURCE = "source not on record"

_HEADING = "## Your Skill Record"
_INTRO = "The ship keeps this record; it is not your memory, and it can miss a use."
_USED = "Used, on record"
_UNUSED = "No use on record"
_RULE = "You may know about these; if asked, say that your record shows no use yet."


def _name(registry: Any, skill_id: str) -> str:
    """The skill's display name on one line, or its id when no definition is registered."""
    definition = registry.get_skill(skill_id) if registry is not None else None
    name = skill_id if definition is None else definition.name
    return " ".join(name.split())[:_NAME_MAX]


def _sources(record: AgentSkillRecord) -> str:
    """What the uses on record were."""
    tallies = record.exercise_sources
    words = [word for source, word in _SOURCE_WORDS.items() if source in tallies]
    if sum(tally["count"] for tally in tallies.values()) < record.exercise_count:
        words.append(_NO_SOURCE)
    return ", ".join(words)


def _line(label: str, shown: list[str], total: int) -> str:
    hidden = total - len(shown)
    return f"{label}: {', '.join([*shown, f"and {hidden} more"] if hidden else shown)}."


def _text(shown_used: list[str], used: int, shown_unused: list[str], unused: int) -> str:
    lines = [_HEADING, "", _INTRO]
    if used:
        lines.append(_line(_USED, shown_used, used))
    if unused:
        lines.append(f"{_line(_UNUSED, shown_unused, unused)} {_RULE}")
    return "\n".join(lines)


def _render(used: list[str], unused: list[str]) -> str:
    """The section within ``SECTION_MAX``, or "" with nothing to show. The longer list gives up its last entry first."""
    if not used and not unused:
        return ""
    shown_used, shown_unused = list(used), list(unused)
    while len(text := _text(shown_used, len(used), shown_unused, len(unused))) > SECTION_MAX:
        longer = shown_used if len(shown_used) > len(shown_unused) else shown_unused
        longer.pop()
    return text


async def own_skills_section(runtime: Any, agent_id: str) -> str:
    """The section for ``agent_id``'s next prompt, or "".

    "" while ``communications.own_skills_context_enabled`` is not ``True`` (then nothing is read), without a skill
    service, and without a record that is not suspended. An ``Exception`` gives "" and one warning, so that a prompt
    never fails for this text.
    """
    try:
        communications = getattr(getattr(runtime, "config", None), "communications", None)
        if getattr(communications, "own_skills_context_enabled", False) is not True:
            return ""
        service = getattr(runtime, "skill_service", None)
        if service is None:
            return ""
        profile = await service.get_profile(agent_id)
        registry = getattr(runtime, "skill_registry", None)
        used: list[str] = []
        unused: list[str] = []
        for held in (profile.role_skills, profile.acquired_skills, profile.pccs):
            for record in sorted(held, key=lambda item: item.skill_id):
                if record.suspended:
                    continue
                name = _name(registry, record.skill_id)
                if record.state == "exercised":
                    used.append(f"{name} ({_sources(record)})")
                else:
                    unused.append(name)
        return _render(used, unused)
    except Exception:
        logger.warning(
            "AD-1379: agent %s gets this prompt without its skill record: the record could not be read or shown",
            agent_id, exc_info=True,
        )
        return ""
