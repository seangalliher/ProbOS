"""AD-1400 slice A (#1982): who may read the EventLog, and what a governed read of it answers.

The access rule has this one source. ``startup/communication.py`` registers ``event_log_query`` from it, and
``GovernedEventLogRead`` checks it again for every caller of ``OracleService.read_event_log``, and each time it is asked
for an event that a Ward Room reply names as its source (AD-1447).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from probos.tools.protocol import ToolPermission, permission_includes

#: The departments that read the EventLog. Widening this is the Captain's decision (#1982).
EVENT_LOG_DEPARTMENTS: tuple[str, ...] = ("engineering", "science", "security")

#: The permission each rank holds by default; a Captain's grant or restriction changes it for one agent.
EVENT_LOG_RANK_PERMISSIONS: Mapping[str, str] = {
    "ensign": "none",
    "lieutenant": "read",
    "commander": "read",
    "senior_officer": "read",
}

EventLogReadStatus = Literal["answered", "refused", "failed"]


@dataclass(frozen=True)
class EventLogCaller:
    """Who asks, as the tool registry established it; ``held`` is the permission it found on ``event_log_query``."""

    actor_id: str
    department: str
    rank: str
    held: ToolPermission | None


@dataclass(frozen=True)
class EventLogReadResult:
    """How one read ended: ``answered`` with an output, or ``refused`` or ``failed`` with a code and a reason.

    A refusal or a failure never carries an output, so neither can be taken for a window with no rows.
    """

    status: EventLogReadStatus
    code: str = ""
    reason: str = ""
    output: dict[str, object] | None = None

    def __post_init__(self) -> None:
        if self.status == "answered":
            consistent = self.output is not None and not self.code and not self.reason
        elif self.status in ("refused", "failed"):
            consistent = self.output is None and bool(self.code) and bool(self.reason)
        else:
            consistent = False
        if not consistent:
            raise ValueError("event_log_read_result_invalid")

    @classmethod
    def answered(cls, output: dict[str, object]) -> "EventLogReadResult":
        return cls(status="answered", output=output)

    @classmethod
    def refused(cls, code: str, reason: str) -> "EventLogReadResult":
        return cls(status="refused", code=code, reason=reason)

    @classmethod
    def failed(cls, code: str, reason: str) -> "EventLogReadResult":
        return cls(status="failed", code=code, reason=reason)


class EventLogRead(Protocol):
    """One governed read: ``GovernedEventLogRead.read``, or ``OracleService.read_event_log`` in front of it."""

    async def __call__(self, request: object, *, caller: EventLogCaller) -> EventLogReadResult: ...


def event_log_refusal(department: str, rank: str, held: ToolPermission | None) -> str | None:
    """Why this caller may not read the EventLog, or ``None`` when it may. The word before the colon says which rule."""
    if department not in EVENT_LOG_DEPARTMENTS:
        return f"department: the EventLog is read by {', '.join(EVENT_LOG_DEPARTMENTS)} only"
    if rank not in EVENT_LOG_RANK_PERMISSIONS:
        return f"rank: the EventLog read knows these ranks only: {', '.join(EVENT_LOG_RANK_PERMISSIONS)}"
    if held is None or not permission_includes(held, ToolPermission.READ):
        readers = ", ".join(
            name for name, level in EVENT_LOG_RANK_PERMISSIONS.items() if level == ToolPermission.READ.value
        )
        return f"permission: read is held by default by {readers}; the Captain can grant it or switch it off"
    return None
