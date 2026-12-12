# AD-628i S3 (#1928): the Training Officer's read-only drill query tool

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07
**Amended:** 2026-12-07, Tucker's lapse-check lines move from his class instructions to a new personal standing-orders file that every direct-message, Ward Room, proactive, sub-task chain and typed-intent prompt composes, with tests through the real `_decide_via_llm` and the chain's step composer.
**Status:** ready to apply. **Owning issue:** #1928 (AD-628i). The PR refers to it with `Refs #1928`; the orchestrator ends #1928 after the live checks of section 12, which need the merge and a restart.
**Base:** S2's merge into main (contract read at S2's candidate head `25263243`, tree `46eecde9`). The orchestrator re-verifies every SEARCH at the real base before applying.
**Number:** AD-628i (#1928). No other number.
**Dependencies:** S1 and S2 (`prompts/ad-628i-s1-drill-calendar-persistence.md`, `prompts/ad-628i-s2-drill-due-checker.md`, both merged first); AD-423 tool registry; AD-1139 and BF-1015 S1 (the read-only tool pattern); AD-1356 S2 (effect table); AD-1156 (plan mode).
**Estimated tests:** 37 collected (17 functions) in one new file; `tests/test_ad1356_s2_tool_effect_table.py` keeps its count (one test edited); none removed.
**Line endings:** every touched file is `i/lf w/crlf`; match after normalising. All new text is ASCII. No SEARCH includes `training_officer.py:1` or `:18` (em dashes).
**Scope:** S3 only: the tool, its registration, its offer and classification, and the Training Officer's personal standing orders (a new file). One review round, one gate, no change to `config/system.yaml` or `config.py`.

## 1. Interface (named first)

| Item | Value |
|---|---|
| Owner | `probos.tools.drill_query_tool.DrillQueryTool` (new), id `drill_query`; reads only, owns no task and no store |
| Constructor | `DrillQueryTool(*, calendar, checker, clock, wall_fn=time.time)`; each of the first three may be None |
| Registered by | `register_drill_query_tool(tool_registry, *, calendar, checker, clock) -> bool` in `ProbOSRuntime.start`, right after the due-drill check starts (`runtime.py:3802-3803`); with or without a calendar |
| Scope | `allowed_departments` engineering, science, medical, security, operations, bridge; `default_permissions` read for ensign, lieutenant, commander, senior_officer; in `_GATED_TOOL_IDS` |
| Offered by | a block in `WorkItemAgenticExecutor._run_reserved` after the `read_record` block (`agentic_dispatch.py:3687-3698`), on `check_permission(..., READ)` |
| Classification | `ROUTINE_TOOL_IDS` (so `LOOKUP_TOOL_IDS`), `PLAN_MODE_TOOL_IDS` |
| Taught by | `config/standing_orders/training_officer.md` (new): Tucker's agent tier, read by `compose_instructions` into every prompt his direct messages, Ward Room notifications, proactive reviews, sub-task chain steps and typed intents compose. A work item composes no standing orders; the tool's description teaches it there |
| Stopped by | nothing: no task, no `shutdown()` step, no census row |

| Parameter | Contract |
|---|---|
| `agent_id` | optional str; stripped, 1 to 128 characters; exact match on `DrillEntry.agent_id` |
| `status` | optional; one of `all` (default), `missed`, `due`, `scheduled`, `executed` |
| `limit` | optional int 1 to 50 (default 20; `bool` refused); bounds each list |
| null | a null value is the parameter left out |

| Answer | When |
|---|---|
| `NO_CALENDAR` | the tool has no calendar |
| `NO_DRILLS` ("No drills have been scheduled.") | the calendar holds no drill and `persistence` is `intact` or `unpersisted` |
| `UNKNOWN_EMPTY` | the calendar holds no drill and `persistence` is any other value |
| `NO_MATCH` | drills exist and none matches the filter |
| `CALENDAR_UNKNOWN` (calendar line) | `persistence` is neither `intact` nor `unpersisted`; the in-memory drills follow |
| `CHECK_ABSENT` (check line) | the tool has no checker |
| `CUT_NOTE` (last line) | the joined answer is longer than 8000 characters |

Calendar methods read: `persistence`, `confirmed_intact_at`, `drills()`, `active_seconds_until_due`. Checker members read: `running`, `last_run_wall`, `last_pass`. From S2: `miss_counts`, `stasis_moved`. S3 adds no calendar method (`DrillCalendar` stays at 13 of 15): filtering is one pass over `drills()`, so `get_drill` and `list_drills_for_agent` are not needed.

## 2. Problem

| Item | Evidence (`25263243`) | Defect |
|---|---|---|
| No agent can read the calendar | absence A1: no file under `tools/` and no offer block in `agentic_dispatch.py` names the calendar or the checker | Tucker's post-stasis lapse check on 2026-11-28 was "not performable"; crew searched for a store and found none |
| Empty is not distinguished from unread | `drill_calendar.py:72-81` (three persistence states), `runtime.py:3654`, `:3699` (calendar None without the harness or the skill service), `runtime.py:3795` (checker None) | A reader that only lists drills would show an absent or unreadable calendar as a clean one |
| The Training Officer is not told how to check | `training_officer.py:17-42` (instructions name the calendar only through `schedule_drill`); no `config/standing_orders/training_officer.md`; the direct-message, Ward Room and proactive prompts and the sub-task chain compose with `hardcoded_instructions=""` (`cognitive_agent.py:4193-4200`; `sub_tasks/compose.py:81-84`, `:201-204`, `:244-247`; `sub_tasks/analyze.py:63-66`, `:241-244`, `:466-469`) | The check stays an inference |

## 3. Solution

- **Tool.** `DrillQueryTool` answers in text: the query time, the calendar line, the check line, a tally, a stasis line when a recorded stasis moved a matching drill, misses by agent and test (ages in vessel-active time), the drills (missed, then due, then scheduled, then executed), and counts by agent. Each list stops at `limit` with a line naming how many more there are; the whole answer stops at 8000 characters with `CUT_NOTE`.
- **Honest states.** See the answer table in section 1. A caller error starts `drill_query_invalid:`, so fault detection skips it (`protocol.py:94-115`; read by `fault_detection.py:296` and `fault_report.py:401`).
- **Registration and offer.** As `read_record`: six departments, read from ensign, gated, offered on `check_permission`. Routine in the effect table and a plan-mode read.
- **Teaching.** A new personal standing-orders file, `config/standing_orders/training_officer.md`, names the tool for a lapse check, quotes the empty answer and says what to say when the tool is not offered. `compose_instructions` reads it as Tucker's agent tier (`standing_orders.py:502-505`) into every prompt his turns compose: direct messages (one pass and the tool loop), Ward Room notifications and proactive reviews (one pass and the sub-task chain's steps) and typed intents. A work item passes `TrainingAgent.instructions` alone and composes no standing orders (`cognitive_agent.py:2552-2556`); it offers the tool, whose description carries the same reading. `TrainingAgent` is unchanged, so the text lives once.
  - Rejected: a paragraph in `TrainingAgent._INSTRUCTIONS` (the conversational and chain prompts are composed with `hardcoded_instructions=""`, so it reaches work items and typed intents only); an overridable conversational hook on `CognitiveAgent` (it runs in `_decide_via_llm` only, and the sub-task chain is the vessel's path for Ward Room and proactive turns, `cognitive_agent.py:400-403`, `config/system.yaml:2086-2087`); the Operations department file (it would teach every Operations crew member).

Heavier designs rejected:
- A new `DrillCalendar` query method: `drills()` plus `active_seconds_until_due` already answer it, and the class is at 13 of 15.
- A JSON result: the caveat lines would be fields the model may skip; text is what `oracle_query` returns (`oracle_query_tool.py:302-310`).
- A settings flag: the tool is read-only and scoped like `read_record`; S1 and S2 changed no config.
- A callsign column: needs the callsign registry in the tool; agent ids are what the drills store (section 18).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #1928.`. Commit subjects carry no `AD-` or `BF-` token.

1. **Contract.** Subject: `Build prompt for the drill query tool (#1928)`. Path: `prompts/ad-628i-s3-drill-query-tool.md`.
2. **Apply** sections 6 and 7 with the oracle (no Builder), then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `The Training Officer runs a drill lapse check from a read-only tool that says when the calendar is empty, absent or unreadable`. Paths (8):
     - `src/probos/tools/drill_query_tool.py`
     - `src/probos/runtime.py`
     - `src/probos/cognitive/agentic_dispatch.py`
     - `src/probos/tools/effect_tiers.py`
     - `src/probos/cognitive/agent_mode.py`
     - `config/standing_orders/training_officer.md`
     - `tests/test_ad1356_s2_tool_effect_table.py`
     - `tests/test_ad628i_drill_query_tool.py`
   - **Trackers.** Subject: `Trackers: the drill query tool (#1928)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`. The last two are regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then checked with `--check`; they are not blocks.
5. **Gate** (section 10), then the PR (section 12).

Tracker and commit text must not contain the substrings fix, clos or resolv, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN), in any case.

**Files and blocks (13):**

| File | Blocks |
|---|---|
| `tools/drill_query_tool.py` | P-DQ-1 (CREATE) |
| `runtime.py` | P-RT-1 |
| `cognitive/agentic_dispatch.py` | P-AD-1 to P-AD-3 |
| `tools/effect_tiers.py` | P-ET-1 |
| `cognitive/agent_mode.py` | P-AM-1 |
| `config/standing_orders/training_officer.md` | P-SO-1 (CREATE) |
| `tests/test_ad1356_s2_tool_effect_table.py` | P-T1356-1, P-T1356-2 |
| `tests/test_ad628i_drill_query_tool.py` | P-TEST-1 (CREATE) |
| `PROGRESS.md`, `DECISIONS.md` | P-T1, P-T2 |

## 5. Application: may and may not

- **May:** apply the 13 blocks of sections 6 and 7 with the oracle; run the focused command, the preflight checks, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `drill_calendar.py`, `drill_calendar_store.py`, `drill_due_checker.py`, `limdu.py`, `qualification.py`, `vessel_clock.py`, `registry.py`, `startup/communication.py`, `startup/shutdown.py`, any `ward_room/` file, `training_officer.py`, `cognitive_agent.py`, `standing_orders.py`, any other file under `config/standing_orders/`, `config/system.yaml`, `config.py` or any file not in section 4; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file and the edited ET1;
  - a red preflight check (any new `srp-size`, `db-connect`, `unowned-task` or `layer-import` row, or a store-registry count change);
  - more direct methods than: `DrillQueryTool` 10, `DrillCalendar` 13, `DrillDueChecker` 11;
  - a mutant marked killed below that survives;
  - a focused file over 5 minutes (a leaked aiosqlite worker or heartbeat task).

## 6. Implementation

### Section 1: the tool

**P-DQ-1** (`src/probos/tools/drill_query_tool.py`, new)

CREATE:
```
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
```

### Section 2: registration

**P-RT-1** (`src/probos/runtime.py`; lines 3802-3805)

SEARCH:
```
        if self.drill_due_checker is not None and self.readiness_reporter is not None:
            self.readiness_reporter.attach_drill_check(self.drill_due_checker)

        # BF-906: every crew member must now hold an ACM lifecycle record and a
```
REPLACE:
```
        if self.drill_due_checker is not None and self.readiness_reporter is not None:
            self.readiness_reporter.attach_drill_check(self.drill_due_checker)

        # AD-628i S3 (#1928): the read-only drill query, registered after the due-drill check so that it reports that
        # check's last pass. Registered with or without a calendar, so an agent asking hears that there is none.
        from probos.tools.drill_query_tool import register_drill_query_tool

        register_drill_query_tool(
            self.tool_registry,
            calendar=self.drill_calendar,
            checker=self.drill_due_checker,
            clock=self.vessel_clock,
        )

        # BF-906: every crew member must now hold an ACM lifecycle record and a
```

### Section 3: the offer and its gate

**P-AD-1** (`src/probos/cognitive/agentic_dispatch.py`; lines 155-158)

SEARCH:
```
        "discover_work_items", "claim_work_item",
        "read_record",  # BF-1015 S1
    }
)
```
REPLACE:
```
        "discover_work_items", "claim_work_item",
        "read_record",  # BF-1015 S1
        "drill_query",  # AD-628i S3
    }
)
```

**P-AD-2** (`src/probos/cognitive/agentic_dispatch.py`; lines 3689-3698)

SEARCH:
```
        read_record_ids: list[str] = []
        if registry is not None and registry.get("read_record") is not None:
            if registry.check_permission(
                agent_id,
                "read_record",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                read_record_ids = ["read_record"]
```
REPLACE:
```
        read_record_ids: list[str] = []
        if registry is not None and registry.get("read_record") is not None:
            if registry.check_permission(
                agent_id,
                "read_record",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                read_record_ids = ["read_record"]

        # AD-628i S3 (#1928): offer the read-only drill query when the runtime registered it (after the due-drill
        # check starts). Permission-checked like read_record, so an agent outside its departments does not see it.
        drill_query_ids: list[str] = []
        if registry is not None and registry.get("drill_query") is not None:
            if registry.check_permission(
                agent_id,
                "drill_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                drill_query_ids = ["drill_query"]
```

**P-AD-3** (`src/probos/cognitive/agentic_dispatch.py`; line 3818)

SEARCH:
```
                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,
```
REPLACE:
```
                *search_ids, *delegate_ids, *event_log_ids, *oracle_ids, *read_record_ids,
                *drill_query_ids,
```

### Section 4: effect table and plan-mode set

**P-ET-1** (`src/probos/tools/effect_tiers.py`; lines 29-37)

SEARCH:
```
#: Routine: each reads and stays on the ship. The ten tools agent work called directly before
#: AD-1356 S2, three code readers, and read_record (BF-1015 S1: one Ship's Records entry, through
#: ``RecordsStore.read_entry``, confined by the store and not by the read policy).
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
    "read_record",
})
```
REPLACE:
```
#: Routine: each reads and stays on the ship. The ten tools agent work called directly before
#: AD-1356 S2, three code readers, read_record (BF-1015 S1: one Ship's Records entry, through
#: ``RecordsStore.read_entry``, confined by the store and not by the read policy) and drill_query
#: (AD-628i S3: the drill calendar as this run holds it in memory).
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
    "read_record", "drill_query",
})
```

**P-AM-1** (`src/probos/cognitive/agent_mode.py`; lines 78-80)

SEARCH:
```
    "oracle_query",
    "read_record",  # BF-1015 S1: reads one Ship's Records entry; no write path
    "self_query",
```
REPLACE:
```
    "oracle_query",
    "read_record",  # BF-1015 S1: reads one Ship's Records entry; no write path
    "drill_query",  # AD-628i S3: reads the drill calendar; no write path
    "self_query",
```

### Section 5: the Training Officer's standing orders

**P-SO-1** (`config/standing_orders/training_officer.md`, new). Each bullet is one line. The file holds no `{`, no `---` line and no category marker, so billet templating leaves it as written (`standing_orders.py:554-556`) and the step router keeps it whole as an untagged tier (`step_instruction_router.py:98-111`).

CREATE:
```
# Training Officer - Personal Standing Orders

## Drill Lapse Checks
- For a drill lapse check, call the drill_query tool: it lists each drill as missed, due, scheduled or executed, by agent, and says first whether the drill calendar was read intact.
- Only its answer "No drills have been scheduled." means an empty calendar.
- When drill_query is not in your tool list (Ward Room posts and quiet-moment reviews offer no tools; a direct message from the Captain offers it), say that the lapse check needs it rather than inferring a lapse or a clean record.
```

### Section 6: the effect-table test

**P-T1356-1** (`tests/test_ad1356_s2_tool_effect_table.py`; line 44)

SEARCH:
```
RECORD_READER = frozenset({"read_record"})  # BF-1015 S1
```
REPLACE:
```
RECORD_READER = frozenset({"read_record"})  # BF-1015 S1
DRILL_READER = frozenset({"drill_query"})  # AD-628i S3
```

**P-T1356-2** (`tests/test_ad1356_s2_tool_effect_table.py`; lines 92-103)

SEARCH:
```
    """Routine: the ten tools agent work called directly before S2, three code readers and read_record (BF-1015 S1); the two path readers are
    routine only while reads are confined. Elevated: find_mcp_tool, the three web reads and list_files. Anything else
    is critical: a tool the table does not list, an MCP tool, a str subclass and an id that is not a str."""

    class _Named(str):
        pass

    assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER
    assert READ_POLICY_TOOL_IDS == {"codebase_read_source", "read_file"}
    assert ELEVATED_TOOL_IDS == {"find_mcp_tool", "web_search", "read_page", "http_fetch", "list_files"}
    assert routine_tool_ids(reads_confined=True) == ROUTINE_TOOL_IDS
    assert routine_tool_ids(reads_confined=False) == BEFORE_S2 | {"codebase_query"} | RECORD_READER
```
REPLACE:
```
    """Routine: the ten tools agent work called directly before S2, three code readers, read_record (BF-1015 S1) and drill_query (AD-628i S3); the two path readers are
    routine only while reads are confined. Elevated: find_mcp_tool, the three web reads and list_files. Anything else
    is critical: a tool the table does not list, an MCP tool, a str subclass and an id that is not a str."""

    class _Named(str):
        pass

    assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER | DRILL_READER
    assert READ_POLICY_TOOL_IDS == {"codebase_read_source", "read_file"}
    assert ELEVATED_TOOL_IDS == {"find_mcp_tool", "web_search", "read_page", "http_fetch", "list_files"}
    assert routine_tool_ids(reads_confined=True) == ROUTINE_TOOL_IDS
    assert routine_tool_ids(reads_confined=False) == BEFORE_S2 | {"codebase_query"} | RECORD_READER | DRILL_READER
```

### Section 7: trackers

**P-T1** (`PROGRESS.md`; the title, line 1). Replace `YYYY-MM-DD` with the UTC date of the tracker commit (P-T1 and P-T2); change no other text.

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-628i S3 (YYYY-MM-DD), #1928 -- the Training Officer reads the drill calendar through a read-only tool, and an empty answer says why it is empty; the last slice of AD-628i.**
- **Tool.** New `tools/drill_query_tool.py` (`DrillQueryTool`, id `drill_query`), registered by the runtime right after the due-drill check starts, with or without a calendar. It lists drills by agent and status (missed, due, scheduled, executed), with miss counts and first and last due times as vessel-active ages, the drills a recorded stasis moved later, and the due-drill check's last pass. Filters: `agent_id`, `status`, `limit` (each list at most 50 lines, the answer at most 8000 characters, and a line says what was left out). It reads only: it schedules, executes and marks nothing.
- **Honest answers.** "No drills have been scheduled." only for a calendar that was read (or is not stored) and holds no drill. No calendar this run, a calendar that could not be read or written, and a filter that matches nothing each get their own sentence, never the empty one.
- **Who may call it.** The six crew departments, read from ensign upward, as `oracle_query` and `read_record`; gated, so a Captain's grant reaches no other department and a Captain's restriction removes it from one agent. Offered on tool-using turns (a direct message to Tucker), routine in the effect table and a plan-mode read.
- **Teaching.** Tucker's new personal standing orders (`config/standing_orders/training_officer.md`) name the tool for a lapse check, in every prompt that composes standing orders: his direct messages, his Ward Room notifications and proactive reviews (one pass and the sub-task chain) and his typed intents. A work item composes none; the tool's description teaches it there.
- Guard: `tests/test_ad628i_drill_query_tool.py`. #1928 ends after the Captain's live checks (Tucker's check on the live vessel, and his Improvement Proposal answered with the issue's link). Contract `prompts/ad-628i-s3-drill-query-tool.md`.
```

**P-T2** (`DECISIONS.md`; line 13)

SEARCH:
```
### AD-628i S2 -- the due-drill check owns the missed transition and its notice; the Training Officer hears of each miss once (2026-12-07, #1928)
```
REPLACE:
```
### AD-628i S3 -- the drill calendar is read through one read-only tool that names what it could not read (YYYY-MM-DD, #1928)

- **Owner.** `DrillQueryTool` (`tools/drill_query_tool.py`), given the runtime's calendar, due-drill checker and vessel clock, and registered by `register_drill_query_tool` in `ProbOSRuntime.start` right after the checker starts. It owns no task and no store, so `shutdown()` has no step for it. It adds no calendar method (`DrillCalendar` stays at 13 of 15): it reads `drills()`, `active_seconds_until_due`, `persistence` and `confirmed_intact_at`, and S2's `miss_counts` and `stasis_moved`.
- **Registration.** With or without a calendar, so an agent asking hears that there is none. Rejected: registration in the communication phase (`startup/communication.py`), which runs before the calendar and the checker exist; and a tool holding the runtime, which would reach through it instead of being given its inputs.
- **Permission.** The six crew departments, read from ensign upward (the scope of `oracle_query` and `read_record`), and listed in `_GATED_TOOL_IDS`. Rejected: Operations only (a Captain's grant does not reach outside the registration's departments, so the crew who asked for the check would have no route); a `restricted_to` of the Training Officer's type (the offer passes no agent types to `check_permission`, so the allowlist would offer the tool to nobody).
- **Answer.** Text, one fact per line: the calendar's state, the check's state, a tally, misses by agent and test, the drills (missed, due, scheduled, executed) and counts by agent. "No drills have been scheduled." only when the calendar holds no drill and is intact or not stored; no calendar, an unreadable calendar and a filter that matches nothing each have their own sentence. Rejected: a JSON result (the caveat lines would become fields the model may skip) and an error for an absent or unreadable calendar (fault detection would count it as a tool defect).
- **Teaching.** A personal standing-orders file for the Training Officer (`config/standing_orders/training_officer.md`) names the tool for a lapse check and says what to say when it is not offered. `compose_instructions` reads it as his agent tier into every prompt his direct messages, Ward Room notifications and proactive reviews (one pass and the sub-task chain) and typed intents compose; a work item passes his class instructions alone and is taught by the tool's description. Rejected: a paragraph in `TrainingAgent`'s class instructions (the conversational and chain prompts are composed without them, so it reached work items and typed intents only); a conversational hook on `CognitiveAgent` (the sub-task chain, the vessel's path for Ward Room and proactive turns, composes without it); a new intent or handler (the tool is the check).

### AD-628i S2 -- the due-drill check owns the missed transition and its notice; the Training Officer hears of each miss once (2026-12-07, #1928)
```

## 7. Tests

**P-TEST-1** (`tests/test_ad628i_drill_query_tool.py`, new)

CREATE:
```
"""AD-628i (#1928) S3: the Training Officer reads the drill calendar through ``drill_query``, and an empty answer
says why it is empty.

Every store lives in the test's own temporary directory: no test reads or writes the vessel's data directory. Wall
time is a settable function; no test starts the due-drill check's loop. The standing-orders tests read this
repository's ``config/standing_orders`` through the real loader.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import standing_orders
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS
from probos.cognitive.drill_calendar import DrillCalendar
from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB
from probos.cognitive.drill_due_checker import GRACE_SECONDS, DrillPass
from probos.cognitive.standing_orders import get_step_instructions
from probos.cognitive.step_instruction_router import StepInstructionRouter
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.cognitive.training_officer import TrainingAgent
from probos.config import StepInstructionConfig, SystemConfig
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock
from probos.tools import drill_query_tool as module
from probos.tools.drill_query_tool import (
    CALENDAR_UNKNOWN,
    CALENDAR_UNPERSISTED,
    CHECK_ABSENT,
    CUT_NOTE,
    DEFAULT_LIMIT,
    DEPARTMENTS,
    INVALID_AGENT,
    INVALID_LIMIT,
    INVALID_STATUS,
    MAX_AGENT_ID_CHARS,
    MAX_LIMIT,
    MAX_OUTPUT_CHARS,
    NO_CALENDAR,
    NO_DRILLS,
    NO_MATCH,
    RANK_PERMISSIONS,
    TOOL_ID,
    UNKNOWN_EMPTY,
    UNKNOWN_PARAMETER,
    DrillQueryTool,
    register_drill_query_tool,
)
from probos.tools.effect_tiers import TIER_ROUTINE, tool_tier
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, is_caller_input_error
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from probos.types import LLMResponse
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _agentic_runtime
from tests.test_ad628i_drill_due_checker import B0, DAY, HOUR, _calendar, _checker, _harness, _rows, _Wall

ORDERS = Path(__file__).resolve().parents[1] / "config" / "standing_orders"
# The lines of Tucker's standing orders a lapse check depends on; they quote the tool's own id and empty answer.
ORDER_LINES = (
    f"For a drill lapse check, call the {TOOL_ID} tool:",
    f'Only its answer "{NO_DRILLS}" means an empty calendar.',
    f"When {TOOL_ID} is not in your tool list",
    "say that the lapse check needs it rather than inferring a lapse or a clean record.",
)


def _stamp(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _head(t: float) -> str:
    return f"Drill query at {_stamp(t)}. Due times are vessel-active: time in stasis does not count."


def _tool(calendar: Any, wall: _Wall, *, checker: Any = None, clock: Any = None) -> DrillQueryTool:
    return DrillQueryTool(calendar=calendar, checker=checker, clock=clock, wall_fn=wall)


async def _ask(tool: DrillQueryTool, **params: Any) -> str:
    result = await tool.invoke(params, {"agent_id": "tucker-1"})
    assert result.error is None, result.error
    return result.output


class _QueryLLM:
    """One ``drill_query`` call, then a final answer; ``requests`` holds every request the loop sent."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments={}, id="drill-query-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="checked", tokens_used=1, content_blocks=[TextBlock(text="checked")])


def _repository_orders(monkeypatch: pytest.MonkeyPatch) -> None:
    """The loader reads this repository's orders, with no directive, skill, billet, task or step state that another
    test left in the module."""
    monkeypatch.setattr(standing_orders, "_DEFAULT_ORDERS_DIR", ORDERS)
    for name in ("_directive_store", "_skill_catalog", "_billet_registry", "_task_context", "_step_router"):
        monkeypatch.setattr(standing_orders, name, None)
    standing_orders.clear_cache()


class _Captured(Exception):
    """Raised by ``_CaptureLLM`` once it holds the request, so the turn ends before any reply handling."""


class _CaptureLLM:
    """Keeps each request it is sent, then raises ``_Captured``."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        raise _Captured


async def _user_message(observation: dict[str, Any]) -> str:
    """The user message is not under test, so the builder's per-intent context is left out."""
    del observation
    return "Run a drill lapse check."


def _tucker(llm: _CaptureLLM) -> TrainingAgent:
    """A real Training Officer on a runtime with the default settings (``dm_agentic`` off, so a direct message is one
    pass), with the user-message builder replaced."""
    agent = TrainingAgent(agent_id="tucker-1")
    agent.callsign = "Tucker"
    agent._runtime = SimpleNamespace(
        config=SystemConfig(), cognitive_journal=None, episodic_memory=None, ontology=None, trust_network=None,
        recreation_service=None,
    )
    agent._llm_client = llm
    agent._build_user_message = _user_message  # type: ignore[method-assign]
    return agent


# --- honest when empty --------------------------------------------------------------------------------


async def test_an_empty_calendar_says_no_drills_have_been_scheduled(tmp_path: Path) -> None:
    wall = _Wall(B0)
    calendar, store = await _calendar(tmp_path / DRILL_CALENDAR_DB, wall)
    try:
        result = await _tool(calendar, wall).invoke({}, {"agent_id": "tucker-1"})
        assert result.error is None
        assert result.metadata == {"calendar": "intact", "drills": 0, "matched": 0}
        assert result.output.splitlines() == [
            _head(B0), f"Drill calendar: stored and read intact at {_stamp(B0)}.", CHECK_ABSENT, NO_DRILLS,
        ]
    finally:
        await store.stop()


async def test_no_calendar_is_reported_as_absent_and_never_as_empty() -> None:
    result = await _tool(None, _Wall(B0)).invoke({}, None)
    assert result.error is None
    assert result.metadata == {"calendar": "absent", "drills": 0, "matched": 0}
    assert result.output.splitlines() == [_head(B0), NO_CALENDAR]
    assert NO_DRILLS not in result.output


async def test_an_unreadable_calendar_reads_unknown_and_never_as_empty(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    db.write_bytes(b"not a sqlite database, " * 64)
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown"  # premise: the load failed
        tool = _tool(calendar, wall)
        empty = await _ask(tool)
        assert empty.splitlines()[1:] == [CALENDAR_UNKNOWN, CHECK_ABSENT, UNKNOWN_EMPTY]
        assert NO_DRILLS not in empty
        did = calendar.schedule_drill("agent-1", "test_a", B0 + HOUR)  # held in memory only
        held = (await _ask(tool)).splitlines()
        assert held[1] == CALENDAR_UNKNOWN
        assert f"- {did}: agent agent-1, test test_a, scheduled, due in 60 min" in held
        assert NO_DRILLS not in held and UNKNOWN_EMPTY not in held
    finally:
        await store.stop()


async def test_a_calendar_without_a_store_says_it_holds_this_runs_drills_only() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)
    assert (await _ask(_tool(calendar, wall))).splitlines()[1:] == [CALENDAR_UNPERSISTED, CHECK_ABSENT, NO_DRILLS]


# --- the lapse check ----------------------------------------------------------------------------------


async def test_a_lapse_check_reads_each_drill_as_missed_due_scheduled_or_executed_by_agent(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        lapsed = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        checker, _notify = _checker(calendar, store, wall)
        await checker.run_once()  # marks the lapsed drill missed
        executed = calendar.schedule_drill("agent-2", "test_a", wall.t)
        await checker.run_once()  # executes it
        later = calendar.schedule_drill("agent-2", "test_a", wall.t + 2 * HOUR)
        overdue = calendar.schedule_drill("agent-1", "test_a", wall.t - 600.0)
        on_time = calendar.schedule_drill("agent-2", "test_a", wall.t)
        tool = _tool(calendar, wall, checker=checker)

        assert (await _ask(tool)).splitlines() == [
            _head(wall.t),
            f"Drill calendar: stored and read intact at {_stamp(B0)}.",
            f"Due-drill check: stopped, so no drill is executed or marked missed on its own; its last pass at "
            f"{_stamp(wall.t)} executed 1, marked 0 missed and could not execute 0.",
            "Drills in this answer: 5 of 5 on the calendar (missed 1, due 2, scheduled 1, executed 1).",
            "Missed drills by agent and test:",
            "- agent-1 / test_a: missed 1 time(s); first came due 60 min ago, last 60 min ago",
            "Drills, missed first:",
            f"- {lapsed}: agent agent-1, test test_a, missed, came due 60 min ago; reason: not executed within "
            "3600 s of vessel-active time after it came due (overdue by 3601 s)",
            f"- {overdue}: agent agent-1, test test_a, due, came due 10 min ago",
            f"- {on_time}: agent agent-2, test test_a, due, came due 0 s ago",
            f"- {later}: agent agent-2, test test_a, scheduled, due in 2.0 h",
            f"- {executed}: agent agent-2, test test_a, executed, came due 0 s ago; result: test_a@{wall.t!r}",
            "By agent:",
            "- agent-1: missed 1, due 1, scheduled 0, executed 0",
            "- agent-2: missed 0, due 1, scheduled 1, executed 1",
        ]

        missed_only = (await _ask(tool, status="missed")).splitlines()
        assert missed_only[3] == "Drills in this answer: 1 of 5 on the calendar (missed 1, due 0, scheduled 0, executed 0)."
        assert [line.split(":")[0][2:] for line in missed_only if line.startswith("- drill-")] == [lapsed]
        agent_two = await _ask(tool, agent_id="agent-2")
        assert [line.split(":")[0][2:] for line in agent_two.splitlines() if line.startswith("- drill-")] == [
            on_time, later, executed,
        ]
        assert "Missed drills by agent and test:" not in agent_two
        nothing = await _ask(tool, agent_id="agent-9", status="missed")
        assert nothing.splitlines()[3:] == [NO_MATCH.format(query="agent_id 'agent-9' and status missed", total=5)]
        assert NO_DRILLS not in nothing
    finally:
        await store.stop()


async def test_a_stasis_moves_a_due_time_later_and_only_a_real_lapse_after_it_is_missed(tmp_path: Path) -> None:
    db, ledger, wall = tmp_path / DRILL_CALENDAR_DB, tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start()
    calendar, store = await _calendar(db, wall, clock=clock)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    wall.t = B0 + 2 * HOUR
    await store.stop()
    await clock.stop()

    resume = B0 + 2 * HOUR + 4 * DAY  # the drill's wall due time, B0 + 1 d, fell inside the stasis
    wall.t = resume
    clock2 = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock2.start()
    calendar2, store2 = await _calendar(db, wall, clock=clock2)
    try:
        tool = _tool(calendar2, wall, clock=clock2)
        assert (await _ask(tool)).splitlines()[3:] == [
            "Drills in this answer: 1 of 1 on the calendar (missed 0, due 0, scheduled 1, executed 0).",
            "A recorded stasis moved 1 of them later: time in stasis is not a lapse.",
            "Drills, missed first:",
            f"- {did}: agent agent-1, test test_a, scheduled, due in 22.0 h",
            "By agent:",
            "- agent-1: missed 0, due 0, scheduled 1, executed 0",
        ]

        wall.t = resume + 22 * HOUR + GRACE_SECONDS + 1.0  # due 22 h of active time after the resume, then the grace
        checker, _notify = _checker(calendar2, store2, wall, clock=clock2)
        await checker.run_once()
        lapsed = (await _ask(tool)).splitlines()
        assert lapsed[5:8] == [
            "Missed drills by agent and test:",
            "- agent-1 / test_a: missed 1 time(s); first came due 60 min ago, last 60 min ago",
            "Drills, missed first:",
        ]
        assert lapsed[8].startswith(f"- {did}: agent agent-1, test test_a, missed, came due 60 min ago; reason: ")
    finally:
        await store2.stop()
        await clock2.stop()


async def test_each_list_is_bounded_and_the_answer_says_what_it_left_out() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)
    for _ in range(25):
        calendar.schedule_drill("agent-1", "test_a", B0 + HOUR)
    lines = (await _ask(_tool(calendar, wall))).splitlines()
    assert sum(line.startswith("- drill-") for line in lines) == DEFAULT_LIMIT
    assert lines[-3] == (
        f"5 more drill(s) not shown (limit {DEFAULT_LIMIT}); narrow with agent_id or status, or raise limit up to "
        f"{MAX_LIMIT}."
    )

    wide = DrillCalendar(_harness(wall), wall_fn=wall)
    for i in range(60):
        wide.schedule_drill(f"{'a' * 60}-{i:03d}", "test_a", B0 + HOUR)
    answer = await _ask(_tool(wide, wall), limit=MAX_LIMIT)
    assert len(answer) <= MAX_OUTPUT_CHARS
    assert answer.endswith("\n" + CUT_NOTE)


@pytest.mark.parametrize(
    ("params", "error"),
    [
        ({"agent": "agent-1"}, UNKNOWN_PARAMETER),
        ({"agent_id": ""}, INVALID_AGENT),
        ({"agent_id": "   "}, INVALID_AGENT),
        ({"agent_id": 7}, INVALID_AGENT),
        ({"agent_id": "a" * (MAX_AGENT_ID_CHARS + 1)}, INVALID_AGENT),
        ({"status": "lapsed"}, INVALID_STATUS),
        ({"limit": 0}, INVALID_LIMIT),
        ({"limit": MAX_LIMIT + 1}, INVALID_LIMIT),
        ({"limit": True}, INVALID_LIMIT),
        ({"limit": "5"}, INVALID_LIMIT),
    ],
    ids=[
        "unknown-parameter", "empty-agent", "blank-agent", "agent-not-str", "agent-too-long", "unknown-status",
        "limit-zero", "limit-over", "limit-bool", "limit-str",
    ],
)
async def test_a_call_the_tool_refuses_is_marked_as_the_callers_error(params: dict[str, Any], error: str) -> None:
    wall = _Wall(B0)
    result = await _tool(DrillCalendar(_harness(wall), wall_fn=wall), wall).invoke(params, None)
    assert result.error == error and result.output is None
    assert is_caller_input_error(TOOL_ID, result.error)


@pytest.mark.parametrize(
    "params",
    [
        {"agent_id": "a" * MAX_AGENT_ID_CHARS},
        {"limit": 1},
        {"limit": MAX_LIMIT},
        {"agent_id": None, "status": None, "limit": None},
        {"status": "due"},
    ],
    ids=["agent-at-bound", "limit-one", "limit-max", "nulls", "status-due"],
)
async def test_each_parameter_accepts_its_bounds_and_null_as_left_out(params: dict[str, Any]) -> None:
    wall = _Wall(B0)
    result = await _tool(DrillCalendar(_harness(wall), wall_fn=wall), wall).invoke(params, None)
    assert result.error is None and result.output.endswith(NO_DRILLS)


async def test_the_tool_reads_and_changes_no_drill_and_no_stored_row(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0  # overdue: a writer would mark it missed
        await store.flush()
        before = calendar.drills()
        assert "due, came due 60 min ago" in await _ask(_tool(calendar, wall), status="due")
        await store.flush()
        assert calendar.drills() == before
        assert _rows(db, "SELECT count(*) FROM drill_event") == [(1,)]
    finally:
        await store.stop()


async def test_the_answer_names_each_state_of_the_due_drill_check() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)
    done = DrillPass(wall=B0 - 60.0, persistence="intact", executed=["drill-1", "drill-2"], missed=["drill-3"])
    cases = [
        (None, CHECK_ABSENT),
        (
            SimpleNamespace(running=True, last_run_wall=None, last_pass=None),
            "Due-drill check: running; it has finished no pass yet this run.",
        ),
        (
            SimpleNamespace(running=True, last_run_wall=B0 - 60.0, last_pass=done),
            f"Due-drill check: running; its last pass at {_stamp(B0 - 60.0)} executed 2, marked 1 missed and could "
            "not execute 0.",
        ),
        (
            SimpleNamespace(running=False, last_run_wall=None, last_pass=None),
            "Due-drill check: stopped, so no drill is executed or marked missed on its own; it has finished no pass "
            "yet this run.",
        ),
    ]
    for checker, line in cases:
        assert (await _ask(_tool(calendar, wall, checker=checker))).splitlines()[2] == line


# --- who may call it, and the Training Officer runs it ----------------------------------------------------


async def test_registration_scopes_the_tool_to_the_crew_departments_and_a_captain_restriction_removes_it() -> None:
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        assert register_drill_query_tool(None, calendar=None, checker=None, clock=None) is False
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        assert register_drill_query_tool(registry, calendar=None, checker=None, clock=None) is True
        registered = registry.get(TOOL_ID)
        assert register_drill_query_tool(registry, calendar=None, checker=None, clock=None) is False
        assert registry.count() == 1 and registry.get(TOOL_ID) is registered
        for department in DEPARTMENTS:
            for rank in RANK_PERMISSIONS:
                assert registry.check_permission(
                    f"{department}-1", TOOL_ID, ToolPermission.READ, agent_department=department, agent_rank=rank,
                ), (department, rank)
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "civilian-1", TOOL_ID, {}, agent_department="hospitality", agent_rank="ensign",
            )
        answered = await registry.check_and_invoke(
            "tucker-1", TOOL_ID, {}, agent_department="operations", agent_rank="ensign",
        )
        assert answered.error is None and NO_CALENDAR in answered.output
        await permissions.issue_grant(
            "tucker-1", TOOL_ID, ToolPermission.NONE, is_restriction=True, reason="AD-628i S3 restriction probe",
        )
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "tucker-1", TOOL_ID, {}, agent_department="operations", agent_rank="ensign",
            )
    finally:
        await permissions.stop()


async def test_the_executor_offers_the_tool_in_scope_and_hands_its_answer_to_the_next_request(tmp_path: Path) -> None:
    """The executor a work item runs, given what a work item passes: Tucker's class instructions."""
    wall = _Wall(B0)
    calendar, store = await _calendar(tmp_path / DRILL_CALENDAR_DB, wall)
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        register_drill_query_tool(registry, calendar=calendar, checker=None, clock=None)
        runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)

        llm = _QueryLLM()
        outcome = await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id="tucker-1",
            instructions=TrainingAgent.instructions,
            task_text="Are any drills lapsed?",
            runtime=runtime,
            department="operations",
            rank="ensign",
            max_iterations=3,
            tier="standard",
        )
        offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
        assert f"'{NO_DRILLS}' only of a calendar that was read and holds none" in offered[TOOL_ID]
        assert len(llm.requests) == 2 and NO_DRILLS in llm.requests[1].prompt
        assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"

        outsider = _NoToolLLM()
        await WorkItemAgenticExecutor(llm_client=outsider).run(
            agent_id="civilian-1",
            instructions="Work the task.",
            task_text="Are any drills lapsed?",
            runtime=runtime,
            department="hospitality",
            rank="ensign",
            max_iterations=2,
            tier="standard",
        )
        assert outsider.requests[0].tools == []
    finally:
        await permissions.stop()
        await store.stop()


@pytest.mark.parametrize(
    ("intent", "params"),
    [
        ("direct_message", {"text": "Run a drill lapse check."}),
        ("ward_room_notification", {"channel_name": "operations", "author_callsign": "Captain"}),
        ("ward_room_notification", {"is_dm_channel": True, "author_callsign": "Captain"}),
        ("proactive_think", {}),
        ("readiness_status", {}),
    ],
    ids=["direct-message", "ward-room", "ward-room-dm", "proactive", "typed-intent"],
)
async def test_tuckers_standing_orders_reach_every_prompt_his_turns_compose(
    monkeypatch: pytest.MonkeyPatch, intent: str, params: dict[str, Any],
) -> None:
    """Through the real ``TrainingAgent._decide_via_llm``: each order line is in the system prompt it sends, once, so
    the class instructions carry no second copy."""
    _repository_orders(monkeypatch)
    llm = _CaptureLLM()
    with pytest.raises(_Captured):
        await _tucker(llm)._decide_via_llm({"intent": intent, "intent_id": f"{intent}-1", "params": params})
    assert len(llm.requests) == 1
    system = llm.requests[0].system_prompt
    assert "## Personal Standing Orders" in system
    assert [system.count(line) for line in ORDER_LINES] == [1, 1, 1, 1]


@pytest.mark.parametrize("routed", [False, True], ids=["router-off", "router-on"])
@pytest.mark.parametrize("step", ["analyze", "compose"])
def test_tuckers_chain_steps_carry_his_standing_orders(
    monkeypatch: pytest.MonkeyPatch, step: str, routed: bool,
) -> None:
    """The sub-task chain composes each step's system prompt with ``get_step_instructions`` and the agent's type; with
    the step router on, an untagged tier is kept."""
    _repository_orders(monkeypatch)
    if routed:
        monkeypatch.setattr(standing_orders, "_step_router", StepInstructionRouter(StepInstructionConfig(enabled=True)))
    text = get_step_instructions(agent_type=TrainingAgent.agent_type, hardcoded_instructions="", step_name=step)
    assert [text.count(line) for line in ORDER_LINES] == [1, 1, 1, 1]


def test_the_tool_is_a_gated_routine_lookup_that_plan_mode_may_call() -> None:
    assert TOOL_ID == "drill_query"
    assert tool_tier(TOOL_ID, reads_confined=False) == TIER_ROUTINE
    assert TOOL_ID in PLAN_MODE_TOOL_IDS
    assert TOOL_ID in _GATED_TOOL_IDS
    assert TOOL_ID in LOOKUP_TOOL_IDS


def test_no_text_the_tool_gives_reads_as_a_capability_gap() -> None:
    texts = {name: value for name, value in vars(module).items() if name.isupper() and type(value) is str}
    texts["description"] = DrillQueryTool(calendar=None, checker=None, clock=None).description
    assert {"NO_CALENDAR", "NO_DRILLS", "UNKNOWN_EMPTY", "CALENDAR_UNKNOWN", "CHECK_ABSENT", "CUT_NOTE"} <= set(texts)
    assert [name for name, text in texts.items() if _CAPABILITY_GAP_RE.search(text)] == []
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad628i_drill_query_tool.py tests/test_ad628i_drill_due_checker.py tests/test_ad628i_drill_calendar_persistence.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1356_s4_who_decides.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1347_s3_execution.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_bf1015_s1_read_record.py tests/test_bf1015_s2_cut_notices.py tests/test_ad1139_oracle_query_tool.py tests/test_ad1140_publish_finding.py tests/test_ad1153_browser_agentic_loop.py tests/test_ad1177_crew_agency.py tests/test_ad1179_tool_schema_golden.py tests/test_ad1179_parameter_vocabulary_guards.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s1_hearing_tool.py tests/test_ad1344_constitution_write_refusal.py tests/test_bf915_yeoman_and_training_templates.py tests/test_ad628_crew_skill_readiness.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1323_continue_extension_e2e.py tests/test_bf936_crew_code_change_orders.py tests/test_bf910_standing_orders_lookup.py tests/test_ad893_standing_orders_api.py tests/test_standing_orders.py tests/test_ad651_step_instruction_router.py -q -n 0 -p no:randomly
```

**How the set is built.** Text search of `tests/` for every changed name: `_GATED_TOOL_IDS`, `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `routine_tool_ids`, `LOOKUP_TOOL_IDS`, `read_record` (the offer neighbour), `training_officer`, the S2 helpers this file imports, the write census over `src/probos/tools` (`test_ad1344_constitution_write_refusal.py:743-747`), and every test that reads the real `config/standing_orders` or the loader's directory listing (section 17). **Limit:** `ProbOSRuntime.start` now registers the tool in every real runtime with a tool registry; no text search lists the tests that boot one. The broad gate is the complete check.

**Preflight checks:**

```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check
```

- Store registry: counts unchanged from the base (`declarations=28, store modules=75, undeclared=47, baselined=47` at S2's head; `drill_query_tool.py` holds no SQL and opens no connection).
- Architecture: no new row. `DrillQueryTool` 10 direct methods; `DrillCalendar` 13 and `DrillDueChecker` 11 unchanged (limit 15, `check_architecture_principles.py:188`). No task is created. `tools` is not one of the baseline's layers (`check_architecture_principles.py:1132-1141`), and `standing_interest_tool.py:16-17` already imports `probos.cognitive` at module level.

**Collected cases:** new file 37 (17 functions); `test_ad1356_s2_tool_effect_table.py` unchanged; every other file unchanged.

**B1 (the new and changed tests on the base source, with the test edits applied):**

| Test | First failing line at the base |
|---|---|
| all 37 cases of `test_ad628i_drill_query_tool.py` | collection: `ModuleNotFoundError: probos.tools.drill_query_tool` |
| `test_ad1356_s2_tool_effect_table.py::test_the_table_pins_each_tier_and_anything_it_does_not_list_is_critical` | `assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER | DRILL_READER` |

**Mutation table:** this is the campaign of record. Each mutant is a single-line anchor, replaced in place with a `.mutbak` sibling and restored in `finally`. Anchor files: `src/probos/tools/drill_query_tool.py`, `src/probos/cognitive/agentic_dispatch.py`, `src/probos/tools/effect_tiers.py`, `src/probos/cognitive/agent_mode.py`, `src/probos/runtime.py`, and `config/standing_orders/training_officer.md` (named in full below). K1: `pytest tests/test_ad628i_drill_query_tool.py -q -n 0 -p no:randomly`. K2: `pytest tests/test_ad1156_plan_execute_mode.py -q -n 0 -p no:randomly -k classified`. K3: `pytest tests/test_ad1356_s2_tool_effect_table.py -q -n 0 -p no:randomly -k "pins_each_tier or every_routine"`. Run the unmutated baseline first. An anchor that is not found is INERT.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| M1 | drill_query_tool.py | `            lines.append(NO_DRILLS if persistence in ("intact", "unpersisted") else UNKNOWN_EMPTY)` | `            lines.append(NO_DRILLS)` | unread is not empty | K1 unreadable_calendar |
| M2 | drill_query_tool.py | `        if calendar is None:` | `        if False:` | absent is not empty | K1 no_calendar |
| M3 | drill_query_tool.py | `            if (agent is None or entry.agent_id == agent) and status in ("all", state):` | `            if True:` | filters | K1 lapse_check |
| M4 | drill_query_tool.py | `        return "due" if until <= 0 else "scheduled"` | `        return "due" if until < 0 else "scheduled"` | due at zero | K1 lapse_check |
| M5 | drill_query_tool.py | `        rows.sort(key=lambda row: (_ORDER.get(row[1], len(_ORDER)), -row[2] if row[1] == "executed" else row[2]))` | `        pass` | missed first | K1 lapse_check |
| M6 | drill_query_tool.py | `        if moved:` | `        if False:` | stasis line | K1 stasis_moves |
| M7 | drill_query_tool.py | `        if misses:` | `        if False:` | miss counts shown | K1 lapse_check |
| M8 | drill_query_tool.py | `    now_active = now if clock is None else clock.to_active(now)` | `    now_active = now` | ages in active time | K1 stasis_moves |
| M9 | drill_query_tool.py | `    if len(items) > limit:` | `    if False:` | says what was left out | K1 each_list_is_bounded |
| M10 | drill_query_tool.py | `    lines = [title, *items[:limit]]` | `    lines = [title, *items]` | list bound | K1 each_list_is_bounded |
| M11 | drill_query_tool.py | `    if len(text) <= MAX_OUTPUT_CHARS:` | `    if True:` | answer bound | K1 each_list_is_bounded |
| M12 | drill_query_tool.py | `        if not checker.running:` | `        if False:` | stopped is shown | K1 lapse_check, each_state |
| M13 | drill_query_tool.py | `        if checker is None:` | `        if False:` | no checker | K1 empty_calendar |
| M14 | drill_query_tool.py | `        if refuse_undeclared_params(self, params) is not None:` | `        if False:` | unknown key refused | K1 refuses[unknown-parameter] |
| M15 | drill_query_tool.py | `        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:` | `        if not 1 <= limit <= MAX_LIMIT:` | bool limit refused | K1 refuses[limit-bool] |
| M16 | drill_query_tool.py | `    if entry.status == "scheduled":` | `    if False:` | due derived | K1 lapse_check |
| M17 | drill_query_tool.py | `    if persistence == "intact":` | `    if False:` | intact shown | K1 empty_calendar |
| M18 | drill_query_tool.py | `        allowed_departments=DEPARTMENTS,` | `        allowed_departments=None,` | department scope | K1 registration_scopes, executor_offers |
| M19 | drill_query_tool.py | `    if tool_registry is None or tool_registry.get(TOOL_ID) is not None:` | `    if tool_registry is None:` | registered once | K1 registration_scopes |
| M20 | agentic_dispatch.py | `                drill_query_ids = ["drill_query"]` | `                drill_query_ids = []` | offered | K1 executor_offers; K2 |
| M21 | agentic_dispatch.py | `        if registry is not None and registry.get("drill_query") is not None:` | `        if False:` | offer block runs | K1 executor_offers |
| M22 | effect_tiers.py | `    "read_record", "drill_query",` | `    "read_record",` | routine read | K1 gated_routine_lookup; K3 |
| M23 | agent_mode.py | `    "drill_query",  # AD-628i S3: reads the drill calendar; no write path` | (empty line) | plan-mode read | K1 gated_routine_lookup; K2 |
| M24 | agentic_dispatch.py | `        "drill_query",  # AD-628i S3` | (empty line) | gated | K1 gated_routine_lookup |
| M25 | config/standing_orders/training_officer.md | `- For a drill lapse check, call the drill_query tool: it lists each drill as missed, due, scheduled or executed, by agent, and says first whether the drill calendar was read intact.` | (empty line) | Tucker is told in every composed prompt | K1 standing_orders_reach, chain_steps |
| M26 | runtime.py | `            checker=self.drill_due_checker,` | `            checker=None,` | the runtime hands it the checker | **not unit-killed**; review + live check L2 |
| M27 | config/standing_orders/training_officer.md | `- Only its answer "No drills have been scheduled." means an empty calendar.` | (empty line) | the empty answer is quoted | K1 standing_orders_reach, chain_steps |
| M28 | config/standing_orders/training_officer.md | `- When drill_query is not in your tool list (Ward Room posts and quiet-moment reviews offer no tools; a direct message from the Captain offers it), say that the lapse check needs it rather than inferring a lapse or a clean record.` | (empty line) | a turn without the tool says the check needs it | K1 standing_orders_reach, chain_steps |

Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing test.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of sections 6 and 7 matches exactly once. A Glob for `src/probos/tools/drill_query_tool.py`, `config/standing_orders/training_officer.md` and `tests/test_ad628i_drill_query_tool.py` returns nothing.
2. **Apply** with the oracle; the output is byte for byte the blocks. Checkpoints: the method counts of section 5; `pytest --collect-only -q tests/test_ad628i_drill_query_tool.py` lists 37.
3. **Run the focused command and the preflight checks** (section 8).
4. **Mutation campaign** M1 to M28. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** P-T1 and P-T2 are already applied by the oracle; substitute `YYYY-MM-DD`. Then `gen_ad_ledger.py`, `gen_ad_ledger.py --check`, `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 12 files (8 code, 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-628i-s3` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-628i-s3 --receipt logs/gates/ad-628i-s3.receipt.json` without `--workers` (**Gate workers**).
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it. A move of main into `PROGRESS.md`, `DECISIONS.md`, the ledger pair, `src/`, `tests/` or `scripts/` after the gate means gating the merged head again.

## 11. Review (one round, `git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- The tool calls only reading members: `persistence`, `confirmed_intact_at`, `drills()`, `active_seconds_until_due`, the checker's `running`, `last_run_wall`, `last_pass`, and `miss_counts`, `stasis_moved`, `clock.to_active`. It calls no `schedule_drill`, `execute_drill`, `mark_missed`, store method or write.
- `NO_DRILLS` appears only when `drills()` is empty and `persistence` is `intact` or `unpersisted`. An absent calendar, an `unknown` calendar and a filter that matches nothing each give their own sentence. The calendar line for any `persistence` other than `intact` and `unpersisted` is `CALENDAR_UNKNOWN`.
- A drill's answer status is `due` exactly when its status is `scheduled` and `active_seconds_until_due <= 0`. The filter applies to that status.
- Each list is cut at `limit` with a line saying how many were left out. The joined answer is at most `MAX_OUTPUT_CHARS` and ends with `CUT_NOTE` when cut.
- Every refused input gives an error that starts with `drill_query_invalid:` (`is_caller_input_error` is True), and a null parameter reads as left out.
- The registration scope equals `read_record`'s (`startup/communication.py:166-172`). The id is in `_GATED_TOOL_IDS`, so a Captain's grant does not add it outside that scope (`agentic_dispatch.py:146-158`, `registry.py:299-309`). The offer block calls `check_permission` at READ with the run's department and rank.
- The id is in `ROUTINE_TOOL_IDS` and `PLAN_MODE_TOOL_IDS`, and `test_every_tool_the_executor_can_offer_is_classified` reads the new literal `drill_query_ids = ["drill_query"]`.
- The runtime registers after `self.drill_due_checker` is set and passes `self.vessel_clock`, the clock the calendar was built with (`runtime.py:3709-3712`).
- `config/standing_orders/training_officer.md` names `drill_query` and quotes `NO_DRILLS` exactly, holds no `{`, no `---` line and no category marker, and `TrainingAgent` is unchanged. Each turn family's prompt, read in its composer: direct messages, Ward Room notifications and proactive reviews compose with `hardcoded_instructions=""` (`cognitive_agent.py:4189-4200`) and the agent tier (`standing_orders.py:502-505`); the direct-message tool loop receives that composed prompt (`cognitive_agent.py:4528-4533`, `:5219`); the sub-task chain composes each step through `get_step_instructions` with the agent's type (`cognitive_agent.py:6244`; `sub_tasks/analyze.py:63-66`, `:241-244`, `:466-469`; `sub_tasks/compose.py:81-84`, `:201-204`, `:244-247`); typed intents compose the class instructions and the tiers (`cognitive_agent.py:4464-4472`); a work item passes the class instructions to the executor and composes no standing orders (`cognitive_agent.py:2552-2556`).
- Every condition stated in a docstring or comment is the check the code makes.
- Consumers that must accept the change: `ProbOSRuntime.start`, `WorkItemAgenticExecutor._run_reserved`'s offer and plan-mode filter, the AD-1356 effect table and its tests, BF-1013's lookup set, AD-1344's write census over `src/probos/tools`, Tucker's composed prompts (the bullet above), and the readers of `config/standing_orders` (section 17).

## 12. PR body

> AD-628i S3 (`Refs #1928`; the last slice): `drill_query` (`tools/drill_query_tool.py`), a read-only tool the Training Officer runs for a drill lapse check. It lists each drill as missed, due, scheduled or executed, by agent, with miss counts and first and last due times as vessel-active ages, the drills a recorded stasis moved later, and the due-drill check's last pass. Its answer first says whether this run has a calendar, whether it was read intact, and whether the check runs. It says "No drills have been scheduled." only of a calendar that was read and holds none; an absent calendar, an unreadable one and a filter that matches nothing each get their own sentence. Registered by the runtime after the due-drill check starts, in the six crew departments from ensign upward (the `read_record` scope), gated, routine in the effect table and a plan-mode read. Offered on direct-message turns. Tucker's new personal standing orders (`config/standing_orders/training_officer.md`) name it in every prompt his direct messages, Ward Room notifications, proactive reviews (one pass and the sub-task chain) and typed intents compose; a work item composes no standing orders and is taught by the tool's description. Tests: `tests/test_ad628i_drill_query_tool.py` (37). Review: <rounds and outcome>. Size findings: <n>. Gate: `ad-628i-s3`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-628i-s3.receipt.json`. **The Captain restarts the vessel after the merge.** Live checks after that restart (section 12 of the contract): L1 to L5. #1928 ends when they pass; the orchestrator posts their evidence on #1928 and ends it by hand, because the PR keeps `Refs #1928`.

**Live checks (the Captain, after the restart):**
- **L1.** `GET /api/tools` (`routers/tools.py:25-28`) lists `drill_query` with `allowed_departments` engineering, science, medical, security, operations, bridge and `default_permissions` read for all four ranks.
- **L2.** In a direct message, the Captain asks Tucker: "Run a drill lapse check with your tools." The turn's tool trace (the DM thread's `tool_trace_ref`) shows a `drill_query` call. Tucker's reply gives results, or says "No drills have been scheduled.", or says the calendar could not be read; never an inferred clean record. The answer's check line names a last pass within 5 minutes of the query (the checker's interval is 300 s).
- **L3.** `/readiness` prints the drill line of S2 with the same last-run time Tucker's answer quotes, give or take one pass.
- **L4.** A crew member outside Operations (for example an Engineering officer) asked the same in a direct message has `drill_query` in the turn's tool list.
- **L5.** The Captain answers Tucker's Improvement Proposal (the "Improvement Proposals" channel, `ward_room/channels.py:118-124`; Tucker's proposal after the 2026-11-28 restart to persist the DrillCalendar and make it readable). The Captain endorses it and replies: "Built in AD-628i: https://github.com/seangalliher/ProbOS/issues/1928. The calendar persists (S1), a periodic check executes or marks missed each due drill (S2), and drill_query lets you run the lapse check from your tools (S3)." Who: the Captain, because the Ward Room is on the live vessel and the orchestrator has no access to it. Needs: the merge, the restart and L2.

## 13. What this does not change

- `drill_calendar.py`, `drill_calendar_store.py`, `drill_due_checker.py`, `limdu.py`, `qualification.py`, `vessel_clock.py`, `registry.py`, `startup/communication.py`, `startup/shutdown.py`, any `ward_room/` file, `config/system.yaml`, `config.py`.
- `TrainingAgent` and its class instructions, `CognitiveAgent`, the standing-orders loader and step router, and every other file under `config/standing_orders/`.
- The calendar's AD-628d API and S1's due rule; S2's pass, notices and readiness line.
- The proactive and Ward Room paths, which offer no tools (`cognitive_agent.py:4895-4924`).
- No new drill type, no LIMDU remediation rule, no restore of drills lost before S1, no callsign mapping.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row.

## 15. Acceptance criteria

- The 37 new tests pass and every focused file stays green.
- The executor a work item runs offers the tool in scope, its description carries the reading of an empty answer, and the answer reaches the next request (`test_the_executor_offers_the_tool_in_scope_and_hands_its_answer_to_the_next_request`, through the real registry, offer and executor).
- Tucker's standing orders are in the system prompt of a direct message, a Ward Room notification (channel and DM channel), a proactive review and a typed intent, once each (`test_tuckers_standing_orders_reach_every_prompt_his_turns_compose`, through the real `TrainingAgent._decide_via_llm`), and in the sub-task chain's analyze and compose steps with the step router off and on (`test_tuckers_chain_steps_carry_his_standing_orders`).
- An empty, absent and unreadable calendar each give their own sentence, and only the first says "No drills have been scheduled." (`test_an_empty_calendar_...`, `test_no_calendar_...`, `test_an_unreadable_calendar_...`).
- The preflight checks are green with the counts of section 8.
- M1 to M25, M27 and M28 KILLED; M26 covered by review and L2.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-07, `25263243`; the composition rows read at `ae0cdcba`, those files unchanged since `25263243`)

| Claim | Location |
|---|---|
| Calendar: statuses, persistence, intact time, due rule, `drills()`, writes only when intact | `cognitive/drill_calendar.py:25-26`, `:70`, `:72-81`, `:169-180`, `:215-217`, `:219-222` |
| Checker members and S2 helpers | `cognitive/drill_due_checker.py:45`, `:48`, `:71` (`DrillPass`), `:88`, `:98`, `:114`, `:162-163`, `:166` |
| S2's miss notice reaches Tucker as a `ward_room_notification` | `cognitive/drill_due_checker.py:330-340` |
| Runtime: tool registry, calendar built with the vessel clock, checker started, the anchor | `runtime.py:3485`, `:3654`, `:3699-3713`, `:3793-3803`, `:3805` |
| Registry: ranks, scope before grants, denial raises | `tools/registry.py:41-43`, `:276-341` (`:299-309`, `:328-339`), `:362-466` |
| Caller-error marks and their readers; undeclared parameters; registration fields | `tools/protocol.py:94-115`, `:196-223`, `:242-269`; `fault_detection.py:296`; `fault_report.py:401` |
| `read_record`/`oracle_query` scope and registration | `startup/communication.py:84-129`, `:132-173` |
| Gated ids; the `read_record` offer; the offer union | `cognitive/agentic_dispatch.py:146-158`, `:3687-3698`, `:3814-3824` |
| Offer census | `tests/test_ad1156_plan_execute_mode.py:936-950` |
| Plan-mode set; effect table; lookup set derived | `cognitive/agent_mode.py:68-84`; `tools/effect_tiers.py:29-37`; `cognitive/dm/earlier_lookup.py:42` |
| Effect-table test lines edited | `tests/test_ad1356_s2_tool_effect_table.py:44`, `:91-103` |
| Text tool output and its bound in the loop | `tools/oracle_query_tool.py:302-310`, `:339-347`; `cognitive/swe_harness/agentic_loop.py:211-236`, `:888-891` |
| Capability-gap pattern | `cognitive/decomposer.py:52-59` |
| Tucker: type, class instructions, profile, department | `cognitive/training_officer.py:17-48`; `config/standing_orders/crew_profiles/training_officer.yaml:1-4`; `cognitive/standing_orders.py:71` |
| Conversational prompts compose without the class instructions; typed intents with them | `cognitive/cognitive_agent.py:4157-4161`, `:4189-4200`, `:4370-4375` (comment), `:4464-4472`, `:4693-4697`, `:4729` |
| The DM tool loop receives the composed prompt | `cognitive/cognitive_agent.py:4521-4533`, `:5219` |
| The sub-task chain composes its steps without the class instructions; it runs first for Ward Room and proactive turns on the vessel | `cognitive/cognitive_agent.py:400-403`, `:3948-3963`, `:5877-5908`, `:6244`; `cognitive/sub_tasks/analyze.py:63-66`, `:241-244`, `:466-469`; `cognitive/sub_tasks/compose.py:81-84`, `:201-204`, `:244-247`; `config/system.yaml:2086-2087` |
| A work item passes the class instructions and composes no standing orders | `cognitive/cognitive_agent.py:2552-2556`; `cognitive/agentic_dispatch.py:2918-2930` |
| The agent tier, its cache, the joins and billet templating; the step router keeps an untagged tier; the router is off on the vessel | `cognitive/standing_orders.py:35`, `:151-161`, `:312-321`, `:356-388`, `:472-505`, `:552-556`; `cognitive/step_instruction_router.py:98-111`, `:144-156`; `config/system.yaml:2231-2232` |
| Tool loop runs on 1:1 direct messages; enabled on the vessel config | `cognitive/cognitive_agent.py:4895-4924`; `config/system.yaml:469-470` |
| Test seams reused | `tests/test_ad628i_drill_due_checker.py:39-41`, `:44`, `:54`, `:68`, `:77`, `:86`, `:288-318`, `:325`; `tests/test_ad1139_oracle_query_tool.py:119-129`, `:231-256`; `tests/test_bf1015_s1_read_record.py:737-789`; `tests/test_ad1357_context_manifest.py:60-72`, `:122-144`; `tests/test_bf936_crew_code_change_orders.py:76-82`; `types.py:310-314` |
| Grant API | `tools/permissions.py:53-57`, `:110-120`, `:178-182` |
| Function names offered unchanged for plain ids; the description is offered as written | `cognitive/swe_harness/tool_call.py:64-71`, `:942-966` |
| Tools API; Improvement Proposals channel | `routers/tools.py:25-28`; `ward_room/channels.py:118-124` |
| Write census scope covers `src/probos/tools` | `tests/test_ad1344_constitution_write_refusal.py:743-755` |

**Conditions (each docstring states the check the code makes):** `_answer` (`calendar is None`; `not drills`; `persistence in ("intact", "unpersisted")`; the filter), `_state` (`status == "scheduled"`, `until <= 0`), `_calendar_line` (`== "intact"`, `== "unpersisted"`), `_check_line` (`checker is None`; `last_run_wall is None or last_pass is None`; `not running`), `bounded` (`len(text) <= MAX_OUTPUT_CHARS`), `invoke` (each parameter rule of section 1), `register_drill_query_tool` (`tool_registry is None or get(TOOL_ID) is not None`).

## 17. Absence Verified and focused-set census (2026-12-07 at `25263243`; the last four at `ae0cdcba`)

```
CLAIM: no tool and no offer block reads the drill calendar or the checker
RUN:   Grep 'drill_calendar|drill_due_checker|drill_query|DrillCalendar' src/probos (files)
FOUND: startup/shutdown.py, runtime.py, holodeck/scenarios.py (docstring :26), cognitive/training_officer.py (docstring),
       cognitive/storage_declarations.py, cognitive/readiness_reporter.py, cognitive/limdu.py,
       cognitive/drill_calendar_store.py, cognitive/drill_calendar.py, cognitive/drill_due_checker.py,
       __main__.py (:2812, :2913 file names)
HOLDS: yes; nothing under tools/ and not agentic_dispatch.py

CLAIM: the names S3 adds do not exist yet
RUN:   Grep 'drill_query|DrillQueryTool|register_drill_query_tool' src, tests, config
FOUND: no match
HOLDS: yes

CLAIM: no standing-orders text for the Training Officer beyond his crew profile
RUN:   Glob config/standing_orders/*train*
FOUND: no match (crew_profiles/training_officer.yaml holds identity and personality only)
HOLDS: yes

CLAIM: the read-tool offer blocks pass no agent types to check_permission
RUN:   Read agentic_dispatch.py:3644-3650, :3660-3666, :3678-3684, :3691-3697
FOUND: agent_id, tool id, READ, agent_department, agent_rank only
HOLDS: yes, for these four blocks

CLAIM: no parameter census requires a new tool to be listed
RUN:   Read tests/test_ad1179_parameter_vocabulary_guards.py:56-87; Grep 'read_record|oracle_query' tests/test_ad1179_tool_schema_golden.py
FOUND: EXPECTED_TOOL_IDS is a literal set from test_ad1179_tool_schema_golden; it lists oracle_query (:67) and not read_record
HOLDS: yes; the golden pins the tools of AD-1179's change, and drill_query's offered definition is asserted in this file

CLAIM: TrainingAgent's class instructions reach only the typed-intent prompt and the work-item executor
RUN:   Grep 'hardcoded_instructions=' src/probos
FOUND: cognitive_agent.py:4173, :4195 ("", recreation and conversational), :4467 (self.instructions, typed intents);
       sub_tasks/analyze.py:65, :243, :468 and sub_tasks/compose.py:83, :203, :246 (""); code_reviewer.py:87,
       copilot_adapter.py:492 (other agents); standing_orders.py:379 (passed through)
HOLDS: yes; a work item passes self.instructions to the executor (cognitive_agent.py:2555)

CLAIM: every reader of config/standing_orders accepts a new training_officer.md
RUN:   Grep 'compose_instructions|get_order_tiers|standing_orders_dir\(\)|standing_order_names\(|_DEFAULT_ORDERS_DIR|config/standing_orders|"standing_orders"' src/probos
FOUND: standing_orders.py (compose_instructions, get_order_tiers, get_step_instructions, standing_order_names);
       cognitive_agent.py:4171, :4193, :4465 and sub_tasks/analyze.py, sub_tasks/compose.py (compose Tucker's prompts: the agent tier is added);
       routers/agents.py:1756-1758 (record view: the agent tier is present, with its character count);
       routers/crew.py:356 (four-tier API: the agent tier is present, with its text);
       copilot_adapter.py:98-99, swe_harness/tools.py:1050-1051 (a visiting or SWE session may select "training_officer" by name);
       experience/commands/commands_directives.py:20-30 (/orders lists the file);
       builder_paths.py:217 (agent writes under the directory are refused, so the file stays the Captain's text);
       code_reviewer.py:85, copilot_adapter.py:490, swe_harness/native_builder.py:244 (other agent types);
       crew_profile.py:712, :868, cognitive_agent.py:7328 (crew_profiles/*.yaml and <type>.yaml, not .md)
HOLDS: yes

CLAIM: the tests that read the real directory accept the new file
RUN:   Grep 'standing_orders_dir\(\)|_DEFAULT_ORDERS_DIR|standing_order_names\(\)|"config" / "standing_orders"|config/standing_orders' tests;
       Grep 'Tucker|training_officer' tests (files)
FOUND: test_bf936_crew_code_change_orders.py:127-131 (composes training_officer; reads the ship tier only), :167-175 (scans every
       order for a build claim; the new text makes none); test_bf910_standing_orders_lookup.py:796 (a subset), :1030, :1052
       (temporary directories); test_ad893_standing_orders_api.py:62-111 (temporary directories); the rest name federation.md,
       ship.md, yeoman.md, peer_observation.md, counselor.md or crew_profiles; under tests/fixtures only
       bf922_live_grounding_cases.json names Tucker, and test_bf922_output_grounding.py composes no standing orders
HOLDS: yes
```

Focused-set hits: `_GATED_TOOL_IDS` (`test_ad1140_publish_finding.py`, `test_ad1153_browser_agentic_loop.py`, `test_bf1015_s1_read_record.py`); `PLAN_MODE_TOOL_IDS` (`test_ad1156`, `test_ad1240_tool_result_delivery.py`, `test_ad1323_continue_extension_e2e.py`, `test_ad1347_s3_execution.py`, `test_ad1356_s2`, `test_ad1378_s0`, `test_ad1378_s1`, `test_bf1015_s1`); `ROUTINE_TOOL_IDS`/`routine_tool_ids` (`test_ad1356_s2`, `test_ad1356_s4_who_decides.py`, `test_ad1347_s3_execution.py`); `LOOKUP_TOOL_IDS` (`test_bf1013_s2`, `test_bf1015_s1`); `training_officer` (`test_bf915_yeoman_and_training_templates.py`, `test_ad628_crew_skill_readiness.py`, S2's file); the standing-orders readers (`test_bf936_crew_code_change_orders.py`, `test_bf910_standing_orders_lookup.py`, `test_ad893_standing_orders_api.py`, `test_standing_orders.py`, `test_ad651_step_instruction_router.py`). All are in the focused command.

## 18. Prior Art and Blind Spots (date used: 2026-12-07)

| Source | Decision |
|---|---|
| Nagios plugin states: OK, WARNING, CRITICAL and a separate UNKNOWN for a check that could not run ([Monitoring::Plugin](https://manpages.ubuntu.com/manpages/noble/man3/Monitoring::Plugin.3pm.html)) | **Adopted in kind:** an unreadable calendar is its own answer, never folded into "no drills" |
| Prometheus `absent()` and Grafana's missing-data guide: a missing series is not a zero ([Grafana](https://grafana.com/docs/grafana/latest/alerting/guides/missing-data/), [absent-metrics-operator](https://github.com/sapcc/absent-metrics-operator/blob/master/README.md)) | **Adopted:** `NO_CALENDAR`, `UNKNOWN_EMPTY` and `NO_MATCH` are separate from `NO_DRILLS` |
| AD-1139 `oracle_query`, BF-1015 S1 `read_record` (registration, gate, offer, text result) | **Adopted:** the same scope, gate, offer block, effect tier and caller-error marks |
| AD-1177 (the disposition defers to the tool array) | **Adapted:** the tool's description teaches it wherever it is offered; Tucker's personal standing orders add the task-specific lines to every prompt that composes standing orders, including the Ward Room and proactive turns that offer no tool |
| BF-936 (crew-wide rules in the standing orders, checked through the real loader) | **Adopted:** the order is a standing-orders file, tested through `compose_instructions` and `get_step_instructions` over this repository's directory |
| `docs/research/reference-projects.md` | No row covers monitoring or readiness queries; none examined. Overdue rows considered and not relevant: AG-UI (never reviewed; front-end streaming) |

Blind spots:
- **Proactive and Ward Room turns offer no tools.** Tucker's next post-stasis baseline on the proactive path still has no tool. His standing orders, composed into those prompts on the one-pass path and in the sub-task chain's steps, tell him to say the check needs it. A tool on that path is considered and left for a later issue.
- **Work items compose no standing orders.** A work item passes `TrainingAgent.instructions` alone (`cognitive_agent.py:2552-2556`); it offers the tool, and the tool's description carries the reading of an empty answer.
- **The order is read once per path.** `_load_file` caches each file (`standing_orders.py:151-161`), so an edit to the order reaches the vessel after a restart or `clear_cache()`.
- **Agent ids, not callsigns.** Drills store agent ids, so the answer shows ids and `agent_id` filters by id. A callsign column is considered and left out (it needs the callsign registry in the tool).
- **Crew-to-crew direct messages.** Verified only for a 1:1 `direct_message`; whether a crew member's DM to Tucker runs the tool loop is not verified (L4 checks a crew member's own turn).
- **Staleness.** The answer prints the query time and the last pass time; the checker's interval is private, so the cadence is not shown.
- **Agent work (AD-1347).** As a routine read, an agent-work run may call the tool directly; agent work is paused on the vessel, so this is not a live path today.
