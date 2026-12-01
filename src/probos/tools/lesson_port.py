"""AD-1378 S2 -- the lesson port: what the tools and the lesson service say to each other (standard library only).

The hearing and synth tools may not import ``probos.skills.violin`` (S1's boundary test), so the types that cross between them
and the lesson service live here, and this module imports nothing from the skill, the routers or any package of this
repository. L4b2a holds the one type the service's controls answer with; the beat ticket, the feedback and the ``LessonPort``
protocol join it with L4b2b, which uses them (contract A38, D-L4-1).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LessonRefusal:
    """A lesson call the service refused, with the plain sentence the Captain or the agent is shown.

    ``code`` is stable and read by machines: the routes map it to an HTTP status (L5) and the tools to a reason. ``message`` is
    for people.
    """

    code: str
    message: str
