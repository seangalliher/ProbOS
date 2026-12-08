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
