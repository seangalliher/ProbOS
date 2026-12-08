"""AD-628i (#1928) S3: ``drill_query``, the read-only drill calendar query.

An agent asks for the drills on the calendar, by agent and status, and gets a text answer that first says what the
tool read: whether this run has a calendar, whether it was read intact (``DrillCalendar.persistence``) and what the
due-drill check (``DrillDueChecker``) last did. A drill's status in the answer is ``missed``, ``executed``, ``due``
(status ``scheduled`` and ``active_seconds_until_due`` zero or less) or ``scheduled`` (status ``scheduled`` and
``active_seconds_until_due`` above zero). Times are vessel-active (BF-1018): time in stasis does not count.

``NO_DRILLS`` is the answer only when the calendar holds no drill and ``persistence`` is ``"intact"`` or
``"unpersisted"``. Otherwise an empty answer names its cause: ``NO_CALENDAR`` (the tool has no calendar),
``UNKNOWN_EMPTY`` (no drill and any other ``persistence``) or ``NO_MATCH`` (drills, none matching the filter). The
calendar line of every answer whose ``persistence`` is neither of those two values is ``CALENDAR_UNKNOWN``.

The tool reads ``persistence``, ``confirmed_intact_at``, ``drills()`` and ``active_seconds_until_due`` of the
calendar, ``running``, ``last_run_wall`` and ``last_pass`` of the checker, and S2's ``miss_counts`` and
``stasis_moved``. It schedules, executes and marks nothing and writes nothing. ``clock`` is the calendar's clock (the
runtime passes ``runtime.vessel_clock`` to both), so miss ages and due times agree.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Callable, Sequence

from probos.cognitive.drill_due_checker import miss_counts, stasis_moved
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.cognitive.drill_calendar import DrillCalendar, DrillEntry
    from probos.cognitive.drill_due_checker import DrillDueChecker
    from probos.substrate.vessel_clock import VesselClock
    from probos.tools.registry import ToolRegistry

TOOL_ID = "drill_query"
STATUSES = ("all", "missed", "due", "scheduled", "executed")
DEFAULT_LIMIT = 20
MAX_LIMIT = 50
MAX_AGENT_ID_CHARS = 128
MAX_OUTPUT_CHARS = 8000
# The scope of oracle_query and read_record (startup/communication.py): the six crew departments, read from ensign up.
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "read", "lieutenant": "read", "commander": "read", "senior_officer": "read"}

NO_CALENDAR = (
    "This run has no drill calendar: the vessel builds one only when the skill service and the qualification "
    "harness are both present. No drill can be scheduled, executed or checked, so this answer is no record at all, "
    "not a clean one."
)
NO_DRILLS = "No drills have been scheduled."
UNKNOWN_EMPTY = (
    "No drill is held in memory, and the stored calendar could not be read, so whether drills have been scheduled "
    "is unknown."
)
NO_MATCH = "No drill matches {query}; the calendar holds {total} drill(s)."
CALENDAR_UNPERSISTED = "Drill calendar: not stored; it holds this run's drills only."
CALENDAR_UNKNOWN = (
    "Drill calendar: it could not be read or written this run (persistence unknown; the error is in the vessel "
    "log). The drills below are the ones this run holds in memory; drills stored before the failure may be "
    "missing, so a short or empty list is not a clean record."
)
CHECK_ABSENT = (
    "Due-drill check: not running this run, so no drill is executed or marked missed on its own; a drill shown "
    "as due stays scheduled."
)
CUT_NOTE = (
    f"(The answer is cut at {MAX_OUTPUT_CHARS} characters; narrow it with agent_id or status, or a smaller limit.)"
)
# tools/protocol.py: an error that starts with "drill_query_invalid:" is the caller's, not a tool defect.
UNKNOWN_PARAMETER = "drill_query_invalid: this tool takes only agent_id, status and limit; remove any other parameter."
INVALID_AGENT = (
    f"drill_query_invalid: agent_id must be a non-empty string of at most {MAX_AGENT_ID_CHARS} characters; leave it "
    "out for every agent."
)
INVALID_STATUS = "drill_query_invalid: status must be one of " + ", ".join(STATUSES) + "."
INVALID_LIMIT = f"drill_query_invalid: limit must be a whole number from 1 to {MAX_LIMIT}."

_ORDER = {"missed": 0, "due": 1, "scheduled": 2, "executed": 3}

Row = tuple["DrillEntry", str, float]
"""A drill, its status in the answer and its vessel-active seconds until due."""


def _stamp(wall: float) -> str:
    """A wall time in UTC, to the second."""
    return datetime.fromtimestamp(wall, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _span(seconds: float) -> str:
    """A length of time (below zero reads as zero): seconds below 120, minutes below 2 h, hours below 2 d, else days."""
    s = max(0.0, seconds)
    if s < 120:
        return f"{s:.0f} s"
    if s < 7200:
        return f"{s / 60:.0f} min"
    if s < 172800:
        return f"{s / 3600:.1f} h"
    return f"{s / 86400:.1f} d"


def _clip(text: str, limit: int) -> str:
    """``text`` when it has at most ``limit`` characters; else its first ``limit - 3`` characters and "..."."""
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _state(entry: DrillEntry, until: float) -> str:
    """For status ``scheduled``: ``due`` when ``until`` is zero or less, else ``scheduled``. Else the status."""
    if entry.status == "scheduled":
        return "due" if until <= 0 else "scheduled"
    return entry.status


def _tally(states: Counter[str]) -> str:
    """The count of each status in the answer's order, then any other status by name."""
    known = [f"{name} {states[name]}" for name in _ORDER]
    other = [f"{name} {states[name]}" for name in sorted(set(states) - set(_ORDER))]
    return ", ".join(known + other)


def _query(agent: str | None, status: str) -> str:
    """The filter in words."""
    parts = ([] if agent is None else [f"agent_id {agent!r}"]) + ([] if status == "all" else [f"status {status}"])
    return " and ".join(parts) or "every drill"


def _calendar_line(persistence: str, confirmed_at: float | None) -> str:
    """``intact``: stored and read, with that read's time when known; ``unpersisted``: not stored; any other
    value: ``CALENDAR_UNKNOWN``."""
    if persistence == "intact":
        return "Drill calendar: stored and read intact" + ("." if confirmed_at is None else f" at {_stamp(confirmed_at)}.")
    if persistence == "unpersisted":
        return CALENDAR_UNPERSISTED
    return CALENDAR_UNKNOWN


def _section(title: str, items: list[str], limit: int, noun: str) -> list[str]:
    """``title`` and the first ``limit`` items; when there are more, one line says how many and how to see them."""
    lines = [title, *items[:limit]]
    if len(items) > limit:
        lines.append(
            f"{len(items) - limit} more {noun} not shown (limit {limit}); narrow with agent_id or status, or raise "
            f"limit up to {MAX_LIMIT}."
        )
    return lines


def _miss_lines(drills: Sequence[DrillEntry], clock: VesselClock | None, now: float) -> list[str]:
    """One line per agent and test with a missed drill, most misses first: the count and the first and last due
    times as vessel-active ages (``miss_counts``)."""
    now_active = now if clock is None else clock.to_active(now)
    ranked = sorted(miss_counts(drills, clock).items(), key=lambda item: (-item[1][0], item[0]))
    return [
        f"- {_clip(agent, 64)} / {_clip(test, 64)}: missed {count} time(s); first came due "
        f"{_span(now_active - first)} ago, last {_span(now_active - last)} ago"
        for (agent, test), (count, first, last) in ranked
    ]


def _drill_line(row: Row) -> str:
    """One drill: id, agent, test, status, when it is or was due, and its reason and result reference when set."""
    entry, state, until = row
    when = f"due in {_span(until)}" if until > 0 else f"came due {_span(-until)} ago"
    line = (
        f"- {_clip(entry.drill_id, 64)}: agent {_clip(entry.agent_id, 64)}, test "
        f"{_clip(entry.qualification_test, 64)}, {state}, {when}"
    )
    if entry.reason:
        line += f"; reason: {_clip(entry.reason, 160)}"
    if entry.result_ref:
        line += f"; result: {_clip(entry.result_ref, 80)}"
    return line


def _agent_lines(rows: list[Row]) -> list[str]:
    """One line per agent with the count of each status, most missed and then most due first."""
    per_agent: dict[str, Counter[str]] = {}
    for entry, state, _until in rows:
        per_agent.setdefault(entry.agent_id, Counter())[state] += 1
    ranked = sorted(per_agent.items(), key=lambda item: (-item[1]["missed"], -item[1]["due"], item[0]))
    return [f"- {_clip(agent, 64)}: {_tally(states)}" for agent, states in ranked]


def bounded(lines: list[str]) -> str:
    """The lines joined by newlines. When that is longer than ``MAX_OUTPUT_CHARS``: the leading whole lines that fit
    with ``CUT_NOTE`` after them, and ``CUT_NOTE``."""
    text = "\n".join(lines)
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    kept: list[str] = []
    used = len(CUT_NOTE)
    for line in lines:
        if used + len(line) + 1 > MAX_OUTPUT_CHARS:
            break
        kept.append(line)
        used += len(line) + 1
    return "\n".join([*kept, CUT_NOTE])


def _refused(error: str, started: float) -> ToolResult:
    return ToolResult(error=error, duration_ms=(time.monotonic() - started) * 1000.0)


class DrillQueryTool:
    """AD-628i S3: the read-only drill calendar query (module docstring).

    Satisfies the AD-423a ``Tool`` protocol structurally. ``calendar``, ``checker`` and ``clock`` are the runtime's
    ``drill_calendar``, ``drill_due_checker`` and ``vessel_clock``; each may be None.
    """

    def __init__(
        self,
        *,
        calendar: DrillCalendar | None,
        checker: DrillDueChecker | None,
        clock: VesselClock | None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        self._calendar = calendar
        self._checker = checker
        self._clock = clock
        self._wall_fn = wall_fn

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Drill Query"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return (
            "Read the drill calendar for a lapse check: each drill as missed, due, scheduled (not yet due) or "
            "executed, by agent, with miss counts and what the due-drill check last did. Read-only. The answer "
            "first says whether this run has a calendar and whether it was read intact; it says "
            f"'{NO_DRILLS}' only of a calendar that was read and holds none. Due times are vessel-active: a "
            "stasis moves a due time later and is not a lapse. Narrow with agent_id and status; limit bounds each "
            f"list (default {DEFAULT_LIMIT}, at most {MAX_LIMIT})."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "agent_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_AGENT_ID_CHARS,
                    "description": "Only this agent's drills, by the agent id the answer shows. Leave it out for all.",
                },
                "status": {
                    "type": "string",
                    "enum": list(STATUSES),
                    "default": "all",
                    "description": (
                        "Only drills in this status: missed, due (scheduled and due now), scheduled (not yet due) "
                        "or executed. Default all."
                    ),
                },
                "limit": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_LIMIT,
                    "default": DEFAULT_LIMIT,
                    "description": "The most lines each list shows; the answer says how many more there are.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "string",
            "description": "Lines: the calendar's and the check's state, then the drills, misses and counts by agent.",
        }

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One query (module docstring). An input the tool refuses gives an error starting ``drill_query_invalid:``."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return _refused(UNKNOWN_PARAMETER, started)
        raw = params if type(params) is dict else {}
        agent = raw.get("agent_id")
        if agent is not None:
            if type(agent) is not str or not agent.strip() or len(agent.strip()) > MAX_AGENT_ID_CHARS:
                return _refused(INVALID_AGENT, started)
            agent = agent.strip()
        status = "all" if raw.get("status") is None else raw["status"]
        if type(status) is not str or status not in STATUSES:
            return _refused(INVALID_STATUS, started)
        limit = DEFAULT_LIMIT if raw.get("limit") is None else raw["limit"]
        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
            return _refused(INVALID_LIMIT, started)
        lines, metadata = self._answer(agent, status, limit)
        return ToolResult(
            output=bounded(lines), duration_ms=(time.monotonic() - started) * 1000.0, metadata=metadata,
        )

    def _answer(self, agent: str | None, status: str, limit: int) -> tuple[list[str], dict[str, Any]]:
        """The answer's lines and its metadata (``calendar``, ``drills``, ``matched``)."""
        now = self._wall_fn()
        lines = [f"Drill query at {_stamp(now)}. Due times are vessel-active: time in stasis does not count."]
        calendar = self._calendar
        if calendar is None:
            lines.append(NO_CALENDAR)
            return lines, {"calendar": "absent", "drills": 0, "matched": 0}
        persistence = calendar.persistence
        lines += [_calendar_line(persistence, calendar.confirmed_intact_at), self._check_line()]
        drills = calendar.drills()
        if not drills:
            lines.append(NO_DRILLS if persistence in ("intact", "unpersisted") else UNKNOWN_EMPTY)
            return lines, {"calendar": persistence, "drills": 0, "matched": 0}
        rows: list[Row] = []
        for entry in drills:
            until = calendar.active_seconds_until_due(entry, now_wall=now)
            state = _state(entry, until)
            if (agent is None or entry.agent_id == agent) and status in ("all", state):
                rows.append((entry, state, until))
        metadata = {"calendar": persistence, "drills": len(drills), "matched": len(rows)}
        if not rows:
            lines.append(NO_MATCH.format(query=_query(agent, status), total=len(drills)))
            return lines, metadata
        rows.sort(key=lambda row: (_ORDER.get(row[1], len(_ORDER)), -row[2] if row[1] == "executed" else row[2]))
        matched = [entry for entry, _state_name, _until in rows]
        lines.append(
            f"Drills in this answer: {len(rows)} of {len(drills)} on the calendar "
            f"({_tally(Counter(state_name for _entry, state_name, _until in rows))})."
        )
        moved = stasis_moved(matched, self._clock)
        if moved:
            lines.append(f"A recorded stasis moved {moved} of them later: time in stasis is not a lapse.")
        misses = _miss_lines(matched, self._clock, now)
        if misses:
            lines += _section("Missed drills by agent and test:", misses, limit, "agent and test pair(s)")
        lines += _section("Drills, missed first:", [_drill_line(row) for row in rows], limit, "drill(s)")
        lines += _section("By agent:", _agent_lines(rows), limit, "agent(s)")
        return lines, metadata

    def _check_line(self) -> str:
        """``CHECK_ABSENT`` without a checker; else running or stopped, and its last pass or that it finished none."""
        checker = self._checker
        if checker is None:
            return CHECK_ABSENT
        last = checker.last_pass
        if checker.last_run_wall is None or last is None:
            done = "it has finished no pass yet this run"
        else:
            done = (
                f"its last pass at {_stamp(checker.last_run_wall)} executed {len(last.executed)}, marked "
                f"{len(last.missed)} missed and could not execute {len(last.failed)}"
            )
        if not checker.running:
            return f"Due-drill check: stopped, so no drill is executed or marked missed on its own; {done}."
        return f"Due-drill check: running; {done}."


def register_drill_query_tool(
    tool_registry: ToolRegistry | None,
    *,
    calendar: DrillCalendar | None,
    checker: DrillDueChecker | None,
    clock: VesselClock | None,
) -> bool:
    """AD-628i S3: register ``drill_query``. False, registering nothing, when ``tool_registry is None`` or it already
    holds ``TOOL_ID``; True otherwise.

    Registered with or without a calendar, so an agent asking hears that there is none (``NO_CALENDAR``). The scope is
    ``DEPARTMENTS`` with read for every rank in ``RANK_PERMISSIONS``. ``ToolRegistry.resolve_permission`` returns NONE
    outside that scope before it reads the Captain's grants, so a grant reaches no other department; a Captain's
    restriction lowers the permission for one agent.
    """
    if tool_registry is None or tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        DrillQueryTool(calendar=calendar, checker=checker, clock=clock),
        provider="drill_calendar",
        tags=[TOOL_ID, "drills", "readiness", "read_only"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    return True
