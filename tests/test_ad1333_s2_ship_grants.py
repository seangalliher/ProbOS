"""AD-1333 slice 2 (#1537): a script calls the tools its ``run_python`` call names, on the route of a direct call."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive.agentic_dispatch import CONFINEMENT_REFUSED, ToolCallConfinement, _McpTool
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.run_reducer import RunEvidence, reduce_run
from probos.cognitive.swe_harness import tools as swe_tools
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.tool_call import llm_function_name, tool_registration_to_llm_definition
from probos.cognitive.swe_harness.tools import WriteFileTool
from probos.config import ExecutionConfig
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.integrations.mcp_bridge.risk import McpToolRisk
from probos.security.secret_masking import MASKING_FAILED_TEXT, MaskOutcome
from probos.substrate.event_log import EventLog
from probos.tools import ship_call
from probos.tools.code_execution_tool import CodeExecutionTool
from probos.tools.delegation_evidence import DelegatedToolResult, unobserved_delegation_evidence
from probos.tools.protocol import ToolPermission, ToolResult
from probos.tools.registry import ToolPermissionDenied
from tests.test_ad1191_delegation_wire import _calls, _LLM, _parent, _text, _use
from tests.test_ad1191_delegation_wire import _runtime as _crew_runtime
from tests.test_ad1240_tool_result_delivery import _done, _environment, _FakeLLM, _last_result, _started, _turn
from tests.test_ad1328_s2b_tool_router_shell import _CHILD_PATH, _COMMAND, _gate, _spawn_of, _Spawns, _stack, _wired
from tests.test_ad1328_s2b_tool_router_shell import _tool as _command_tool
from tests.test_ad1329_run_evidence import _reduce
from tests.test_ad1329_run_reducer import CHILD_A, CHILD_B, PARENT, edges, gaps, kinds, pair
from tests.test_ad1333_ship_call import AGENT_RUN, ENDLESS, LIMITS, SECRET, UNFINISHED, _call, _Ship, _Stuck, _Tool
from tests.test_ad1337_secret_masking import _masker, _store
from tests.test_sandbox_fetch_broker import _runtime

STANDS = ". The call had begun, and what it did stands: check before you repeat it"
STOPPED = "the ship has stopped answering this script's calls"


def _granted(ship: _Ship, *tool_ids: str) -> _Ship:
    """What ``run_python`` does with the names in ``ship_tools``."""
    ship.calls.granted = frozenset(tool_ids)
    return ship


def _denied() -> ToolPermissionDenied:
    return ToolPermissionDenied("agent", "write_file", ToolPermission.READ, ToolPermission.NONE, reason="no")


def _python(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, ship: bool = True, grants: bool = True,
) -> tuple[CodeExecutionTool, list[ExecutionRequest]]:
    """``run_python`` with these switches, and what it hands to the sandbox. No process starts."""
    requests: list[ExecutionRequest] = []

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        return ExecutionResult(success=True, exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False, ship_call_enabled=ship,
        ship_call_grants_enabled=grants,
    )
    return CodeExecutionTool(runtime=_runtime(cfg, None)), requests


# -- the switch and the parameter -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("ship", "grants"), [(True, False), (False, True), (False, False)])
async def test_without_both_switches_the_parameter_is_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ship: bool, grants: bool,
) -> None:
    tool, requests = _python(tmp_path, monkeypatch, ship=ship, grants=grants)

    result = await tool.invoke({"code": "pass", "ship_tools": ["write_file"]}, {})

    assert "unknown parameter(s)" in (result.error or "") and requests == []
    assert set(tool.input_schema["properties"]) == {"code", "timeout"} and "ship_tools" not in tool.description


def test_the_grant_is_offered_only_when_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    on, _ = _python(tmp_path, monkeypatch)
    reads, _ = _python(tmp_path, monkeypatch, grants=False)

    assert set(on.input_schema["properties"]) == {"code", "timeout", "ship_tools"}
    assert on.description == reads.description + ship_call.SHIP_GRANT_CLAUSE
    assert not is_capability_gap(ship_call.SHIP_GRANT_CLAUSE)


@pytest.mark.parametrize("given", ["write_file", [1], None])
async def test_a_malformed_grant_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given: Any,
) -> None:
    tool, requests = _python(tmp_path, monkeypatch)

    result = await tool.invoke({"code": "pass", "ship_tools": given}, {})

    assert result.error == "ship_tools is a list of tool names." and requests == []


# -- the same route as a direct call ----------------------------------------------------------------------------------


async def test_a_granted_call_runs_as_the_direct_call_does() -> None:
    tool = _Tool("write_file")
    ship = _granted(_Ship(tool), "write_file")
    direct = await ship.direct("write_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call("write_file", {"n": 1}))

    assert nested == direct == {"result": '{"ok": 1}'} and tool.asked == [{"n": 1}] * 2
    by_loop, by_script = tool.contexts
    changed = {key for key in {*by_loop, *by_script} if by_loop.get(key) != by_script.get(key)}
    assert changed == {"_agentic_run_id", "iteration"}
    assert by_script["_agentic_run_id"] == ship.calls.run_id != AGENT_RUN


async def _restricted(ship: _Ship) -> None:
    await ship.permissions.issue_grant("agent", "write_file", ToolPermission.NONE, is_restriction=True)


async def _locked(ship: _Ship) -> None:
    assert ship.registry.acquire_lock("write_file", "another-agent", "maintenance")


async def _plan_mode(ship: _Ship) -> None:
    ship.executor.restrict_to_plan_mode(frozenset({"self_query"}))


async def _confined(ship: _Ship) -> None:
    async def gate(agent_id: str, tool_id: Any, params: Any) -> str:
        return CONFINEMENT_REFUSED

    ship.executor.confine_calls(ToolCallConfinement(frozenset(), gate))


@pytest.mark.parametrize("deny", [_restricted, _locked, _plan_mode, _confined])
async def test_a_granted_call_is_refused_where_the_direct_call_is(deny: Callable[[_Ship], Awaitable[None]]) -> None:
    tool = _Tool("write_file")
    ship = _granted(_Ship(tool), "write_file")
    await deny(ship)
    direct = await ship.direct("write_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call("write_file", {"n": 1}))

    assert "error" in direct and nested == direct and tool.asked == []


@pytest.mark.parametrize(("named", "offered", "tool_id", "reason"), [
    pytest.param((), {"write_file"}, "write_file", "not one of the read-only tools", id="not-named"),
    pytest.param(
        ("write_file",), {"write_file", "edit_file"}, "edit_file", "not one of the read-only tools", id="another-named",
    ),
    pytest.param(("write_file",), {"read_file"}, "write_file", "not one of your tools", id="named-not-offered"),
    pytest.param(("run_python",), {"run_python"}, "run_python", "may not start another script", id="a-script"),
])
async def test_a_tool_runs_only_when_it_is_named_and_offered(
    named: tuple[str, ...], offered: set[str], tool_id: str, reason: str,
) -> None:
    tool = _Tool(tool_id)
    ship = _granted(_Ship(tool, offered=frozenset(offered)), *named)
    async with ship.relay() as ask:
        reply = await ask(_call(tool_id))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert reason in reply["error"] and tool.asked == [] and listed == []


@pytest.mark.parametrize("committed", [True, False])
async def test_an_mcp_call_goes_to_the_vote_as_a_direct_call_does(committed: bool) -> None:
    """A consensus-tier tool, called by the name the model has for it. Its id is not that name."""
    votes: list[Any] = []

    async def vote(url: str, name: str, args: dict[str, Any]) -> dict[str, Any]:
        votes.append((url, name, args))
        return {"committed": committed, "invoke_result": {"moved": 1}}

    class _Bridge:
        async def invoke(self, *args: Any, **kwargs: Any) -> Any:
            raise AssertionError("a consensus-tier tool goes to the vote")

    tool = _McpTool(
        bridge=_Bridge(), server_url="http://srv", server_name="srv", server_id="srv-1", tool_name="danger",
        name="Danger", description="a consensus-tier tool", input_schema={"type": "object"},
        server_default_risk=McpToolRisk.CONSENSUS.value, risk_store=None, consensus_invoke=vote,
        authorize=lambda agent_id: agent_id == "agent",
    )
    alias = llm_function_name(tool.tool_id)
    assert alias != tool.tool_id
    ship = _granted(_Ship(tool, offered=frozenset({alias})), alias, tool.tool_id)  # type: ignore[arg-type]
    direct = await ship.direct(alias, {"x": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(alias, {"x": 1}))
        by_id = await ask(_call(tool.tool_id, {"x": 1}))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert nested == direct == ({"result": '{"moved": 1}'} if committed else {"error": "consensus_blocked"})
    assert votes == [("http://srv", "danger", {"x": 1})] * 2
    assert "not one of your tools" in by_id["error"] and [entry["tool_id"] for entry in listed] == [alias]


@pytest.mark.parametrize(("tool_id", "claimed_twice"), [
    pytest.param("mcp:srv:danger", False, id="short-id"),
    pytest.param("mcp:srv:" + "d" * 140, False, id="id-past-128-bytes"),
    pytest.param("mcp:srv:danger", True, id="two-claimants"),
])
async def test_a_granted_tool_is_listed_when_one_tool_claims_its_name(tool_id: str, claimed_twice: bool) -> None:
    """The name the model has for it is an alias of its id. A second tool may have that alias as its id."""
    alias = llm_function_name(tool_id)
    assert alias != tool_id
    tool = _Tool(tool_id)
    ship = _granted(_Ship(tool, *([_Tool(alias)] if claimed_twice else []), offered=frozenset({alias})), alias)
    direct = await ship.direct(alias, {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(alias, {"n": 1}))
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert nested == direct and ("error" in direct) is claimed_twice
    entry = {"tool_id": alias, "description": tool.description, "input_schema": tool.input_schema}
    assert listed == ([] if claimed_twice else [entry])


async def test_an_escalated_command_gives_its_reference_and_runs_once_approved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The real policy, approval stores and command tool. Only the start of a process is a stand-in."""
    spawns = _Spawns()
    monkeypatch.setattr(asyncio, "create_subprocess_shell", spawns.create_subprocess_shell)
    monkeypatch.setattr(swe_tools, "ProcessTree", SimpleNamespace(attach=spawns.attach))
    monkeypatch.setenv("PATH", _CHILD_PATH)
    gate = _gate(_stack())
    async with _wired(tmp_path, gate) as wired:
        ship = _granted(_Ship(_command_tool(gate, wired.service)), "run_command")  # type: ignore[arg-type]
        async with ship.relay() as ask:
            escalated = await ask(_call("run_command", {"command": _COMMAND}))
            assert "filed for review" in escalated["error"] and STANDS not in escalated["error"]
            [request] = await wired.requests.list_pending()
            assert f"request {request.id} and was not run" in escalated["error"] and spawns.calls == []

            decided = await wired.requests.decide(request.id, True, decided_by="captain")
            assert await wired.service.fulfil_approval(wired.requests, decided) is not None and spawns.calls == []
            ran = await ask(_call("run_command", {"command": _COMMAND}))

        assert json.loads(ran["result"]) == {"stdout": "out", "stderr": "", "exit_code": 0}
        assert spawns.calls == [_spawn_of(_COMMAND)]


# -- what the script is told -------------------------------------------------------------------------------------------


def _raises(params: Any) -> None:
    raise RuntimeError("hidden")


def _cancels(params: Any) -> None:
    raise asyncio.CancelledError


@pytest.mark.parametrize("tool_id", ["write_file", "read_file"])
@pytest.mark.parametrize(("answer", "limits", "error"), [
    pytest.param(_Stuck, {"call_seconds": 0.05}, "{} did not answer within 0.05 s", id="cut"),
    pytest.param(_Stuck, {"total_seconds": 0.05}, "this script has used its 0.05 s of tool time", id="cut-by-all"),
    pytest.param(_raises, {}, "{} raised RuntimeError", id="raised"),
    pytest.param(_cancels, {}, UNFINISHED, id="cancelled-itself"),
    pytest.param(lambda params: ENDLESS, {}, "the result of {} has no JSON form", id="no-json-form"),
    pytest.param(
        lambda params: "x" * 200, {"max_result_bytes": 100}, "this script has used its 100 bytes of tool results",
        id="over-the-bytes",
    ),
])
async def test_an_ending_that_hides_the_outcome_says_the_call_had_begun(
    tool_id: str, answer: Any, limits: dict[str, Any], error: str,
) -> None:
    """For a granted tool only, and only in the answer to that call."""
    ship = _granted(_Ship(_Tool(tool_id, _Stuck() if answer is _Stuck else answer)), "write_file")
    async with ship.relay(**limits) as ask, asyncio.timeout(10):
        reply, after = await ask(_call(tool_id)), await ask(_call("web_search"))

    assert reply == {"error": error.format(tool_id) + (STANDS if tool_id == "write_file" else "")}
    assert "error" in after and STANDS not in after["error"]


async def test_a_granted_tools_own_error_is_passed_on_as_it_is() -> None:
    ship = _granted(_Ship(_Tool("write_file", lambda params: ToolResult(error="no such folder"))), "write_file")
    async with ship.relay() as ask:
        assert await ask(_call("write_file")) == {"error": "no such folder"}


@pytest.mark.parametrize(("late", "suffix"), [
    pytest.param("written", STANDS, id="returned"),
    pytest.param(ToolResult(error="half written"), STANDS, id="failed"),
    pytest.param(_denied(), "", id="denied"),
])
async def test_a_late_answer_says_the_call_had_begun_unless_it_was_refused(
    monkeypatch: pytest.MonkeyPatch, late: Any, suffix: str,
) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: Any) -> Any:
        now[0] += 31
        if isinstance(late, Exception):
            raise late
        return late

    async with _granted(_Ship(_Tool("write_file", answer)), "write_file").relay() as ask:
        assert await ask(_call("write_file")) == {"error": "write_file did not answer within 30 s" + suffix}


@pytest.mark.parametrize(("case", "error"), [
    ("unmaskable", MASKING_FAILED_TEXT + STANDS), ("masker-raises", UNFINISHED + STANDS), ("denied", UNFINISHED),
])
async def test_what_is_withheld_says_the_call_had_begun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, error: str,
) -> None:
    def answer(params: Any) -> Any:
        if case == "denied":
            raise _denied()
        return 1234567890  # a value that stood as a bare number leaves no JSON behind

    def fails(text: str) -> MaskOutcome:
        raise RuntimeError(SECRET)

    masker = _masker(_store(tmp_path, {"db": "1234567890"}))
    ship = _granted(_Ship(_Tool("write_file", answer), masker=masker), "write_file")
    async with ship.relay() as ask, asyncio.timeout(10):
        if case != "unmaskable":
            monkeypatch.setattr(masker, "mask_text", fails)
        assert await ask(_call("write_file")) == {"error": error}


async def test_a_delegations_evidence_reaches_the_script() -> None:
    evidence = unobserved_delegation_evidence(status="completed", agent_id="child")
    result = DelegatedToolResult(output={"result": "done"}, evidence=evidence)
    async with _granted(_Ship(_Tool("delegate_task", lambda params: result)), "delegate_task").relay() as ask:
        reply = await ask(_call("delegate_task"))

    assert "result" in reply
    assert json.loads(reply["result"]) == {"result": "done", "evidence": evidence.model_dump(mode="json")}


# -- what the model is told --------------------------------------------------------------------------------------------


async def test_the_ships_line_counts_the_granted_calls_that_began(tmp_path: Path) -> None:
    """By the tool's name, masked. A read is not counted, and without a granted call there is no line."""
    named = f"write_{SECRET}"
    tools = [_Tool("write_file"), _Tool("read_file"), _Tool(named)]
    ship = _granted(_Ship(*tools, masker=_masker(_store(tmp_path, {"db": SECRET}))), "write_file", named)
    async with ship.relay() as ask:
        replies = [await ask(_call(tool_id)) for tool_id in ("write_file", "read_file", "write_file", named)]
    assert all("result" in reply for reply in replies), replies

    line = ship.calls.told()
    assert line == (
        "\n[calls made with ship_tools: write_file 2, write_<secret:db> 1. "
        "What they did stands, however the script ended]"
    )
    assert not is_capability_gap(line) and _Ship(_Tool()).calls.told() == ""


async def test_the_ships_line_has_its_own_limit() -> None:
    names = [f"tool_{n:02d}_{'x' * 50}" for n in range(12)]
    ship = _granted(_Ship(*map(_Tool, names)), *names)
    async with ship.relay():
        replies = [await ship.calls.call(name, {}) for name in names]
    assert all("result" in reply for reply in replies), replies

    line = ship.calls.told()
    assert sum(map(len, names)) > 600 >= len(line) and names[0] in line
    assert line.endswith(" .... What they did stands, however the script ended]")


class _Script(_Tool):
    """``run_python`` with a script that calls ``act`` once and then ends so. No process starts."""

    def __init__(self, registry: Any, ending: ToolResult | Exception) -> None:
        super().__init__("run_python")
        self.registry = registry
        self.ending = ending

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        calls = (context or {})[ship_call.SHIP_CALLS_KEY]
        calls.granted = frozenset({"act"})
        calls.start_serving(LIMITS, self.registry)
        await calls.call("act", {})
        await calls.close()
        if isinstance(self.ending, Exception):
            raise self.ending
        return self.ending


@pytest.mark.parametrize(("ending", "shown", "cap", "structured"), [
    pytest.param(ToolResult(output={"stdout": "x"}), "'stdout': 'x'", 6000, True, id="small"),
    pytest.param(ToolResult(output={"stdout": "x"}), "'stdout': 'x'", 6000, False, id="flattened"),
    pytest.param(ToolResult(output={"stdout": "x" * 20_000}), "Outline:", 6000, True, id="offloaded"),
    pytest.param(ToolResult(output={"stdout": "x" * 5_000}), "<elided", 1000, True, id="shape-first"),
    pytest.param(ToolResult(error="timed out"), "timed out", 6000, True, id="error"),
    pytest.param(RuntimeError("went away"), "run_python failed: went away", 6000, True, id="raised"),
])
async def test_the_ships_line_reaches_the_model_whatever_becomes_of_the_result(
    tmp_path: Path, ending: ToolResult | Exception, shown: str, cap: int, structured: bool,
) -> None:
    """The real loop, delivery store and bound; what is read is the model's next request."""
    runtime, executor, context = _environment(tmp_path)
    act = _Tool("act")
    offer = [
        tool_registration_to_llm_definition(runtime.tool_registry.register(tool))
        for tool in (_Script(runtime.tool_registry, ending), act)
    ]
    llm = _FakeLLM([_turn("run_python"), _done()])
    loop = AgenticLoop(
        llm_client=llm, tool_executor=executor, max_iterations=3, tool_result_max_chars=cap,  # type: ignore[arg-type]
        structured_tool_messages=structured, workspace_results=runtime.workspace_results,
    )
    async with _started(runtime):
        result = await loop.run(system_prompt="fixture", user_message="go", tools=offer, context=context)

    body, line, _ = _last_result(llm.requests[1]).partition(
        "\n[calls made with ship_tools: act 1. What they did stands, however the script ended]",
    )
    assert line and act.asked == [{}]
    assert shown in body and len(body) <= cap
    assert "ship_tools" not in result.tool_results[0].output


# -- the worker --------------------------------------------------------------------------------------------------------


class _Ends(BaseException):
    """What no guard names."""


async def _cancels_the_worker(params: Any) -> None:
    task = asyncio.current_task()
    assert task is not None
    task.cancel()
    await asyncio.Event().wait()


def _raises_past_the_guard(params: Any) -> None:
    raise _Ends


class _RaisingHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if "ended the answer" in record.getMessage():
            raise RuntimeError("the log is full")


@pytest.mark.parametrize("tool_id", ["read_file", "write_file"])
@pytest.mark.parametrize(("answer", "handlers"), [
    pytest.param(_cancels_the_worker, [], id="its-task-cancelled"),
    pytest.param(_raises_past_the_guard, [], id="past-the-guard"),
    pytest.param(_cancels, [_RaisingHandler()], id="log-handler"),
])
async def test_a_worker_that_ends_leaves_no_caller_waiting(
    monkeypatch: pytest.MonkeyPatch, answer: Any, handlers: list[logging.Handler], tool_id: str,
) -> None:
    """The call in progress, the one behind it, and one that comes later. Only the first had begun."""
    monkeypatch.setattr(ship_call.logger, "handlers", handlers)
    tool = _Tool(tool_id, answer)
    ship = _granted(_Ship(tool), "write_file")
    async with ship.relay(), asyncio.timeout(5):
        both = await asyncio.gather(ship.calls.call(tool_id, {}), ship.calls.call(tool_id, {}))
        later = await ship.calls.call(tool_id, {})

    begun = {"error": UNFINISHED + (STANDS if tool_id == "write_file" else "")}
    assert both == [begun, {"error": STOPPED}] and later == {"error": STOPPED}
    assert len(tool.asked) == 1


async def test_a_worker_that_outlasts_its_script_is_kept_until_it_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ship_call, "_END_SECONDS", 0.01)
    started, release = asyncio.Event(), asyncio.Event()

    async def answer(params: Any) -> str:
        started.set()
        while not release.is_set():
            try:
                await release.wait()
            except asyncio.CancelledError:
                continue  # a tool that does not let itself be stopped
        return "late"

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        asked = asyncio.create_task(ask(_call()))
        await started.wait()
    [worker] = [task for task in asyncio.all_tasks() if task.get_name() == "ship-calls"]
    kept = worker in getattr(ship_call, "_ENDING", ())
    release.set()
    await asyncio.wait({worker}, timeout=5)

    assert kept and worker.done() and worker not in ship_call._ENDING
    assert await asked == {"error": "this script has ended"}


# -- the whole chain, and the graph --------------------------------------------------------------------------------------

SCRIPT = """
import ship
ship.call("write_file", {"path": %r, "content": "made by a script"})
try:
    ship.call("edit_file", {})
except ship.ShipError:
    print("refused")
"""


@pytest.mark.process_timing(reason="a real sandbox child must start and end inside the 30 s execution timeout")
async def test_the_whole_chain_of_a_granted_write(tmp_path: Path) -> None:
    """Model call, loop, sandbox, relay, executor, the real tool, durable rows, trace, reducer, next request."""
    target = tmp_path / "made" / "note.txt"
    use = _use("run_python", {"code": SCRIPT % str(target), "ship_tools": ["write_file"]}, "py-1")
    llm = _LLM([_calls(use), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution = runtime.config.execution.model_copy(
        update={"ship_call_enabled": True, "ship_call_grants_enabled": True},
    )
    runtime.tool_registry.register(WriteFileTool(SimpleNamespace()), provider="local-test")  # type: ignore[arg-type]
    await runtime.tool_permission_store.issue_grant("parent", "write_file", ToolPermission.WRITE)
    data = tmp_path / "data"
    data.mkdir()
    runtime.attachment_store = FilesystemAttachmentStore(data / "attachments")
    runtime.event_log = EventLog(db_path=data / "events.db")
    await runtime.event_log.start()
    try:
        outcome = await _parent(runtime, llm)
    finally:
        await runtime.event_log.stop()
        runtime.attachment_store.close()

    assert target.is_file(), runtime.python.results
    assert target.read_text(encoding="utf-8") == "made by a script"
    assert runtime.python.results[-1].output["stdout"].split() == ["refused"]
    assert "calls made with ship_tools: write_file 1. What they did stands" in repr(llm.requests[1])

    graph = await _reduce(data, outcome.tool_trace_ref)
    calls = {node["call_id"]: node for node in kinds(graph, "ToolCall")}
    assert set(calls) == {"py-1", "ship-1"} and calls["ship-1"]["status"] == "completed"
    assert calls["ship-1"]["agent_id"] == "parent"
    assert edges(graph, "spawn") == [(calls["py-1"]["id"], calls["ship-1"]["id"])]


def test_a_delegation_from_a_script_hangs_from_its_call() -> None:
    graph = reduce_run(RunEvidence(identity=PARENT, rows=(
        *pair(1, PARENT, "py", "run_python", 0),
        *pair(3, CHILD_A, "ship-1", "delegate_task", None, parent=(PARENT, "py")),  # type: ignore[arg-type]
        *pair(5, CHILD_B, "c1", "read_file", 0, parent=(CHILD_A, "ship-1")),
    )))

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    [delegation] = kinds(graph, "Delegation")
    spawned = edges(graph, "spawn")
    assert (calls["py"], calls["ship-1"]) in spawned and (calls["ship-1"], delegation["id"]) in spawned
    assert ("parent_outside_graph", CHILD_B) not in gaps(graph)
