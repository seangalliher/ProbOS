"""AD-1400 slice A (#1982): a crew member's EventLog query is a structured read of the Oracle, and says how it ended.

Real services throughout: ``EventLog`` on a temporary database, ``OracleService``, ``ToolRegistry``, the registration
step of startup, the agentic executor (T1, T13) and ``init_communication`` (T11). Every window holds one seeded
``system`` / ``stopping`` row, so a count of zero is never read without a control that shows a row. The new names are
imported inside the helpers, so that on the base each node fails by itself.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.engineering_officer import EngineeringAgent
from probos.cognitive.oracle_service import OracleService
from probos.config import SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.protocols import EventLogQueryAudit, EventLogQueryBatch, EventLogQuerySpec
from probos.startup.communication import _register_event_log_query_tool, init_communication
from probos.substrate.event_log import EventLog
from probos.substrate.registry import AgentRegistry
from probos.tools.event_log_query_tool import EventLogQueryTool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from tests.test_ad1129_eventlog_query_tool import (
    _START,
    _agentic_runtime,
    _AggregateScriptedLLM,
    _EngineeringOntology,
    _params,
    _seed_records,
)

_STOPPING: dict[str, object] = {
    "timestamp": _START + timedelta(hours=1), "category": "system", "event": "stopping", "detail": "a stop was asked for",
}
#: Well formed, but in UTC the start lies before year 1; the end of the second window lies after year 9999.
_EARLY: dict[str, object] = {"start_time": "0001-01-01T00:00:00+00:01", "end_time": "0001-01-01T00:02:00+00:01"}
_LATE: dict[str, object] = {"start_time": "9999-12-31T23:00:00Z", "end_time": "9999-12-31T23:59:59-00:01"}


def _decoded(escapes: str) -> str:
    """The text that a JSON argument written with these escapes decodes to."""
    return json.loads(f'"{escapes}"')


#: Text that JSON can carry and UTF-8 cannot: a high half, a low half, a pair in the wrong order, a cut pair.
_LONE: dict[str, str] = {
    "category": _decoded(r"\ud800"), "event": _decoded(r"stopping\udfff"),
    "correlation_id": _decoded(r"\udd00\ud83d"), "agent_id": _decoded(r"forge-1\ud83d"),
}
#: What an argument can decode to beyond what the schema asks for.
_ODD_VALUES: list[Any] = json.loads(
    r"""[null, true, 0, -1, 201, 1180591620717411303424, 0.5, NaN, "", " ", "\u0000", "\ud800", "stopping\udfff",
    "\udd00\ud83d", "\ud83d\udd00", "0001-01-01T00:00:00+00:01", "9999-12-31T23:59:59-00:01",
    "2026-07-13T00:00:00+24:00", "\u0662\u0660\u0662\u0666-07-13T00:00:00Z", [], ["\ud800"], {"\ud800": 1}]"""
)


class _Log(EventLog):
    """The real EventLog; it keeps the governed queries that reached it."""

    def __init__(self, db_path: Path) -> None:
        super().__init__(db_path)
        self.queries: list[EventLogQuerySpec] = []

    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch:
        self.queries.append(spec)
        return await super().query_governed(spec)


class _RaisingLog(_Log):
    async def query_governed(self, spec: EventLogQuerySpec) -> EventLogQueryBatch:
        raise RuntimeError("store-password=must-not-leak")


class _RefusingSink:
    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        return False


class _RaisingSink:
    async def audit_governed_query(self, audit: EventLogQueryAudit) -> bool:
        raise KeyError("audit-password=must-not-leak")


class _AskingTwice(_AggregateScriptedLLM):
    """The scripted model, making its call twice in one turn: two like failures are what counts as a tool fault."""

    async def complete(self, request: Any, **kwargs: object) -> Any:
        response = await super().complete(request, **kwargs)
        if len(self.requests) == 1:
            [first] = response.content_blocks
            again = dataclasses.replace(first.tool_call, id="event-log-call-again")
            response.content_blocks = [first, dataclasses.replace(first, tool_call=again)]
        return response


class _Oracle(OracleService):
    """The real Oracle; it keeps the requests made to the new read."""

    def __init__(self, **stores: Any) -> None:
        super().__init__(**stores)
        self.requests: list[tuple[Any, Any]] = []

    async def read_event_log(self, request: Any, *, caller: Any) -> Any:
        self.requests.append((request, caller))
        return await super().read_event_log(request, caller=caller)


class _Tripwire:
    """A store that keeps the name of whatever is asked of it, and raises."""

    def __init__(self) -> None:
        self.touched: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.touched.append(name)
        raise RuntimeError(f"tier store touched: {name}")


@asynccontextmanager
async def _log(tmp_path: Path, kind: type[_Log] = _Log) -> AsyncIterator[_Log]:
    log = kind(tmp_path / "events.db")
    await log.start()
    try:
        await _seed_records(log, [_STOPPING])
        yield log
    finally:
        await log.stop()


def _request(**changes: object) -> dict[str, object]:
    return {**_params(category="system", event="stopping"), **changes}


def _caller(
    department: str = "engineering", rank: str = "lieutenant", held: ToolPermission | None = ToolPermission.READ,
) -> Any:
    from probos.tools.event_log_access import EventLogCaller

    return EventLogCaller(actor_id="forge-1", department=department, rank=rank, held=held)


def _attached(log: EventLog, sink: Any = None, **stores: Any) -> _Oracle:
    from probos.tools.event_log_query_tool import GovernedEventLogRead

    oracle = _Oracle(**stores)
    oracle.attach_event_log_read(GovernedEventLogRead(reader=log, audit_sink=log if sink is None else sink).read)
    return oracle


def _registered(log: EventLog, oracle: _Oracle | None = None, store: ToolPermissionStore | None = None) -> ToolRegistry:
    registry = ToolRegistry()
    if store is not None:
        registry.set_permission_store(store)
    _register_event_log_query_tool(
        tool_registry=registry, enabled=True, event_log_reader=log, event_log_audit_sink=log,
        **({} if oracle is None else {"oracle": oracle}),
    )
    return registry


async def _audits(log: EventLog, limit: int = 20) -> list[dict[str, Any]]:
    rows = await log.query_structured(category="audit", event="event_log_query", limit=limit)
    return [row["data"] for row in rows]


async def _agent_run(log: _Log, oracle: _Oracle, llm: _AggregateScriptedLLM) -> Any:
    """One agentic run of the Engineering agent ``forge-1`` (a lieutenant by its trust), and its outcome."""
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        agents = AgentRegistry()
        runtime = _agentic_runtime(
            tool_registry=_registered(log, oracle, permissions), permission_store=permissions,
            identity_services={
                "registry": agents, "ontology": _EngineeringOntology(), "trust_network": TrustNetwork(),
            },
        )
        forge = EngineeringAgent(agent_id="forge-1", llm_client=llm, runtime=runtime)
        await agents.register(forge)
        return await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=forge.id, instructions="Use the log.", task_text="When did the vessel stop?", runtime=runtime,
            max_iterations=3, tier="standard",
        )
    finally:
        await permissions.stop()


# T1
async def test_a_crew_request_reaches_the_log_through_the_oracle(tmp_path: Path) -> None:
    """The path of a 1:1 chat and a work item: offer, registry, tool, Oracle, EventLog, and back to the model."""
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        llm = _AggregateScriptedLLM(_request())
        await _agent_run(log, oracle, llm)

        assert len(oracle.requests) == len(log.queries) == 1
        _, caller = oracle.requests[0]
        assert (caller.actor_id, caller.department, caller.rank, caller.held) == (
            "forge-1", "engineering", "lieutenant", ToolPermission.READ,
        )
        shown = llm.requests[1].prompt
        assert "'matched_count': 1" in shown and "'event': 'stopping'" in shown
        [audit] = await _audits(log)
        assert (audit["outcome"], audit["actor_id"], audit["returned_count"]) == ("success", "forge-1", 1)


# T2
async def test_a_window_without_such_a_row_is_an_answer(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        control = await oracle.read_event_log(_request(), caller=_caller())
        empty = await oracle.read_event_log(_request(event="never_written"), caller=_caller())
        # One minute later than _EARLY the start does have a UTC form: the first moment of year 1.
        first = await oracle.read_event_log(
            _request(**{**_EARLY, "start_time": "0001-01-01T00:01:00+00:01"}), caller=_caller(),
        )
    assert control.status == "answered" and control.output["matched_count"] == 1
    assert [row["event"] for row in control.output["rows"]] == ["stopping"]
    assert empty.status == "answered" and empty.output["matched_count"] == 0
    assert empty.output["rows"] == [] and empty.output["truncated"] is False
    assert first.status == "answered" and first.output["matched_count"] == 0


# T3
@pytest.mark.parametrize(
    ("department", "rank", "held", "word"),
    [
        ("medical", "commander", ToolPermission.READ, "department"),
        ("operations", "lieutenant", ToolPermission.READ, "department"),
        ("bridge", "senior_officer", ToolPermission.FULL, "department"),
        ("", "", None, "department"),
        ("engineering", "captain", ToolPermission.READ, "rank"),
        ("engineering", "ensign", ToolPermission.NONE, "permission"),
        ("science", "lieutenant", None, "permission"),
    ],
    ids=["medical", "operations", "bridge", "nobody", "unknown_rank", "ensign", "no_permission"],
)
async def test_who_may_not_read_is_refused_with_a_reason_and_no_rows(
    tmp_path: Path, department: str, rank: str, held: ToolPermission | None, word: str,
) -> None:
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        refused = await oracle.read_event_log(_request(), caller=_caller(department, rank, held))
        assert (refused.status, refused.code, refused.output) == ("refused", "denied", None)
        assert refused.reason.startswith(f"{word}: ") and not is_capability_gap(refused.reason)
        assert log.queries == []
        [audit] = await _audits(log)
        assert (audit["outcome"], audit["department"], audit["rank"]) == ("denied", department, rank)
        assert "stopping" not in repr(audit)
        control = await oracle.read_event_log(_request(), caller=_caller())
        assert control.status == "answered" and control.output["returned_count"] == 1


# T4
@pytest.mark.parametrize(
    ("how", "code", "named"),
    [
        ("query_raises", "failed", "RuntimeError"), ("audit_refused", "failed", "RuntimeError"),
        ("audit_raises", "failed", "KeyError"),
        ("not_started", "unavailable", ""), ("unattached", "unavailable", ""),
    ],
    ids=["query_raises", "audit_refused", "audit_raises", "not_started", "unattached"],
)
async def test_a_failed_read_is_never_shown_as_zero_rows(tmp_path: Path, how: str, code: str, named: str) -> None:
    async with _log(tmp_path, _RaisingLog if how == "query_raises" else _Log) as log:
        if how == "unattached":
            oracle = _Oracle()
        elif how == "not_started":
            oracle = _attached(_Log(tmp_path / "idle.db"))
        elif how == "audit_refused":
            oracle = _attached(log, _RefusingSink())
        elif how == "audit_raises":
            oracle = _attached(log, _RaisingSink())
        else:
            oracle = _attached(log)
        result = await oracle.read_event_log(_request(), caller=_caller())
    assert (result.status, result.code, result.output) == ("failed", code, None)
    assert result.reason and named in result.reason and "password" not in result.reason


# T5
@pytest.mark.parametrize(
    ("request_body", "code"),
    [
        ({"query": "what stopped the ship?"}, "unknown_parameter"),
        ({key: _params()[key] for key in ("start_time", "end_time")}, "filter_required"),
        (_params(category="system", end_time=_START + timedelta(days=8)), "window"),
        (_params(category="system", limit=201), "limit"),
        ({**_params(category="system"), **_EARLY}, "start_time"),
        ({**_params(category="system"), **_LATE}, "end_time"),
        ({**_params(category="system"), **_EARLY, "query": "what stopped the ship?"}, "unknown_parameter"),
        *(({**_params(category="system"), name: text}, name) for name, text in _LONE.items()),
    ],
    ids=[
        "free_text", "no_filter", "eight_days", "too_many",
        "before_the_calendar", "after_the_calendar", "unknown_key_and_early_date",
        "category_not_text", "event_not_text", "correlation_id_not_text", "agent_id_not_text",
    ],
)
async def test_a_request_that_is_not_structured_is_refused(
    tmp_path: Path, request_body: dict[str, object], code: str,
) -> None:
    async with _log(tmp_path) as log:
        result = await _attached(log).read_event_log(request_body, caller=_caller())
        assert (result.status, result.code, result.output) == ("refused", f"invalid:{code}", None)
        assert code in result.reason
        assert log.queries == []
        [audit] = await _audits(log)
        assert audit["outcome"] == "invalid" and r"\ud" not in repr(audit)


# T6
async def test_a_read_returns_no_more_than_its_limit(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, "timestamp": _START + timedelta(hours=hour)} for hour in range(2, 6)])
        oracle = _attached(log)
        cut = await oracle.read_event_log(_request(limit=3), caller=_caller())
        whole = await oracle.read_event_log(_request(limit=5), caller=_caller())
    assert (len(cut.output["rows"]), cut.output["returned_count"], cut.output["truncated"]) == (3, 3, True)
    assert (len(whole.output["rows"]), whole.output["returned_count"], whole.output["truncated"]) == (5, 5, False)


# T7
async def test_the_access_rule_has_one_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The rule is changed in its module only; the registration and the Oracle's own check both follow it."""
    from probos.tools import event_log_access

    monkeypatch.setattr(event_log_access, "EVENT_LOG_DEPARTMENTS", ("medical",))
    monkeypatch.setattr(event_log_access, "EVENT_LOG_RANK_PERMISSIONS", {"ensign": "read"})
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        registry = _registered(log, oracle)
        read = await registry.check_and_invoke(
            "chapel-1", "event_log_query", _request(), agent_department="medical", agent_rank="ensign",
        )
        assert read.error is None and read.output["returned_count"] == 1
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
            )
        refused = await oracle.read_event_log(_request(), caller=_caller())
        assert refused.status == "refused" and refused.reason.startswith("department: ")


# T8
async def test_the_read_runs_no_tier_and_no_tier_runs_it(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        store = _Tripwire()
        oracle = _attached(log, episodic_memory=store, records_store=store, knowledge_store=store, archive_store=store)
        result = await oracle.read_event_log(_request(), caller=_caller())
        assert result.status == "answered" and store.touched == []

        await oracle.query("when did the vessel stop?")
        assert store.touched  # control: the tiers do ask these stores
        assert len(oracle.requests) == len(log.queries) == 1


# T9
async def test_without_an_oracle_the_tool_still_reads(tmp_path: Path) -> None:
    async with _log(tmp_path) as log:
        result = await _registered(log).check_and_invoke(
            "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
        )
    assert result.error is None and [row["event"] for row in result.output["rows"]] == ["stopping"]


# T10
@pytest.mark.parametrize(
    ("how", "error"),
    [
        ("medical", "event_log_query_denied"),
        ("limit", "event_log_query_invalid:limit"),
        ("date", "event_log_query_invalid:start_time"),
        ("not_started", "event_log_query_unavailable"),
        ("query_raises", "event_log_query_failed"),
    ],
    ids=["medical", "limit", "date", "not_started", "query_raises"],
)
async def test_the_tool_answers_in_the_words_it_had(tmp_path: Path, how: str, error: str) -> None:
    async with _log(tmp_path, _RaisingLog if how == "query_raises" else _Log) as log:
        source = _Log(tmp_path / "idle.db") if how == "not_started" else log
        tool = EventLogQueryTool(reader=source, audit_sink=source, oracle=_attached(source))
        result = await tool.invoke(
            _request(**({"limit": 201} if how == "limit" else _EARLY if how == "date" else {})),
            {
                "agent_id": "forge-1", "agent_department": "medical" if how == "medical" else "engineering",
                "agent_rank": "lieutenant", "permission": "read",
            },
        )
    assert (result.error, result.output) == (error, None)


# T11
async def test_startup_gives_the_tool_the_oracle(tmp_path: Path) -> None:
    config = SystemConfig()
    config.agentic_dispatch.orchestrator_enabled = True
    for section in (
        "workforce", "persistent_tasks", "ward_room", "assignments", "cognitive_journal", "knowledge_edges",
        "skill_requests",
    ):
        getattr(config, section).enabled = False

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    async with _log(tmp_path) as log:
        oracle = _Oracle()
        comm = await init_communication(
            config=config, data_dir=tmp_path, checkpoint_dir=tmp_path / "checkpoints",
            registry=AgentRegistry(), identity_registry=None, episodic_memory=None, hebbian_router=None,
            emit_event_fn=lambda *args, **kwargs: None, process_natural_language_fn=unused,
            register_workforce_resources_fn=unused, journal_prune_loop_fn=unused,
            event_log_reader=log, event_log_audit_sink=log, oracle=oracle,
        )
        try:
            result = await comm.tool_registry.check_and_invoke(
                "forge-1", "event_log_query", _request(), agent_department="engineering", agent_rank="lieutenant",
            )
            assert result.error is None and result.output["returned_count"] == 1
            assert len(oracle.requests) == 1
        finally:
            for item in reversed(dataclasses.fields(comm)):
                stop = getattr(getattr(comm, item.name), "stop", None)
                if callable(stop):
                    await stop()


# T12
@pytest.mark.parametrize(
    "parts",
    [
        {"status": "failed", "code": "failed", "reason": "it broke", "output": {"rows": []}},
        {"status": "refused", "code": "denied"},
        {"status": "answered"},
        {"status": "other", "code": "denied", "reason": "why"},
        {"status": "answered", "code": "failed", "output": {"rows": []}},
        {"status": "answered", "reason": "why", "output": {"rows": []}},
    ],
    ids=[
        "failure_with_rows", "refusal_without_a_reason", "answer_without_output",
        "unknown_status", "answer_with_a_code", "answer_with_a_reason",
    ],
)
def test_a_result_says_one_thing(parts: dict[str, Any]) -> None:
    from probos.tools.event_log_access import EventLogReadResult

    with pytest.raises(ValueError, match="event_log_read_result_invalid"):
        EventLogReadResult(**parts)


# T13
@pytest.mark.parametrize(
    ("kind", "changes", "error", "recorded", "fault"),
    [
        (_Log, _EARLY, "event_log_query_invalid:start_time", "invalid", None),
        (_Log, {"category": _LONE["category"]}, "event_log_query_invalid:category", "invalid", None),
        (
            _RaisingLog, {}, "event_log_query_failed", "failed",
            ("event_log_query", "event_log_query_failed", 2),
        ),
    ],
    ids=["early_date", "lone_surrogate", "query_raises"],
)
async def test_only_a_real_failure_counts_as_a_tool_fault(
    tmp_path: Path, kind: type[_Log], changes: dict[str, object], error: str, recorded: str,
    fault: tuple[str, str, int] | None,
) -> None:
    """The agent makes the same call twice in a run, which is what fault filing counts; the raise is the control."""
    async with _log(tmp_path, kind) as log:
        oracle = _Oracle()
        llm = _AskingTwice(_request(**changes))
        outcome = await _agent_run(log, oracle, llm)
        assert len(oracle.requests) == 2 and log.queries == []
        assert error in llm.requests[1].prompt
        assert [audit["outcome"] for audit in await _audits(log)] == [recorded, recorded]
    assert outcome.tool_defect_evaluated is True
    found = outcome.tool_defect
    assert (None if found is None else (found.tool_id, found.error_text, found.count)) == fault


# T14
@pytest.mark.parametrize("by", ["invalid", "denied", "registry"])
async def test_a_refused_request_leaves_an_audit_that_can_be_read(tmp_path: Path, by: str) -> None:
    """A refused request's key names are stored with its audit; one that is no text must not make later reads fail."""
    request_body = {**_request(), _LONE["category"]: "x"}
    async with _log(tmp_path) as log:
        oracle = _Oracle()
        registry = _registered(log, oracle)
        if by == "registry":
            with pytest.raises(ToolPermissionDenied):
                await registry.check_and_invoke(
                    "chapel-1", "event_log_query", request_body, agent_department="medical", agent_rank="lieutenant",
                )
        else:
            caller = _caller("medical" if by == "denied" else "engineering")
            refused = await oracle.read_event_log(request_body, caller=caller)
            assert refused.status == "refused"
        now = datetime.now(timezone.utc)  # the audit rows carry the real time, not that of the seeded row
        audit = await oracle.read_event_log(
            _params(category="audit", start_time=now - timedelta(hours=1), end_time=now + timedelta(hours=1)),
            caller=_caller(),
        )
    assert audit.status == "answered", audit.reason
    [row] = audit.output["rows"]
    assert row["data"]["outcome"] == ("invalid" if by == "invalid" else "denied")
    assert "?" in row["data"]["parameter_names"] and "start_time" in row["data"]["parameter_names"]


# T15
async def test_no_request_ends_as_a_failure(tmp_path: Path) -> None:
    """The parser is the one step between a request and the store: whatever JSON holds, it is answered or refused."""
    names = (
        "start_time", "end_time", "category", "event", "correlation_id", "agent_id", "limit", "order", "aggregate",
    )
    bodies: list[Any] = [
        None, [], "what stopped the ship?", {}, {7: "x"}, {str(number): "x" for number in range(12)},
        {**_request(), _LONE["category"]: "x"}, {**_request(), "\x00": "x"},
        *({**_request(), name: value} for name in names for value in _ODD_VALUES),
    ]
    async with _log(tmp_path) as log:
        oracle = _attached(log)
        results = [(body, await oracle.read_event_log(body, caller=_caller())) for body in bodies]
        audits = await _audits(log, limit=len(bodies) + 1)
    assert [(body, result.reason) for body, result in results if result.status == "failed"] == []
    assert {result.status for _, result in results} == {"answered", "refused"}
    assert len(audits) == len(bodies)


# T16
async def test_text_in_any_script_is_a_filter(tmp_path: Path) -> None:
    """The control of the lone surrogates: written as a whole pair they are one character, stored and found."""
    names = {
        "category": _decoded(r"syst\u00e8me"), "event": _decoded(r"\u505c\u6b62"),
        "correlation_id": _decoded(r"\ud83d\udd00"), "agent_id": _decoded(r"forge-\u00e9"),
    }
    async with _log(tmp_path) as log:
        await _seed_records(log, [{**_STOPPING, **names}])
        found = await _attached(log).read_event_log(_request(**names), caller=_caller())
    assert found.status == "answered", found.reason
    assert [{name: row[name] for name in names} for row in found.output["rows"]] == [names]


# T17
@pytest.mark.parametrize("sink", [_RefusingSink, _RaisingSink], ids=["audit_refused", "audit_raises"])
async def test_a_refusal_stands_when_its_audit_is_not_recorded(tmp_path: Path, sink: type[Any]) -> None:
    """Only a successful read depends on its audit (T4); a refusal has no rows to withhold and stays a refusal."""
    async with _log(tmp_path) as log:
        oracle = _attached(log, sink())
        denied = await oracle.read_event_log(_request(), caller=_caller("medical"))
        invalid = await oracle.read_event_log(_request(limit=201), caller=_caller())
        assert log.queries == []
    assert [(result.status, result.code, result.output) for result in (denied, invalid)] == [
        ("refused", "denied", None), ("refused", "invalid:limit", None),
    ]
