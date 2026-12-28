"""AD-1333 (#1537): a script calls the ship's read-only tools as its agent, and can do no more than its agent."""

from __future__ import annotations

import asyncio
import dataclasses
import inspect
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive.agentic_dispatch import (
    CONFINEMENT_REFUSED,
    DispatchToolExecutor,
    ToolCallConfinement,
    WorkItemAgenticExecutor,
)
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.run_reducer import RunEvidence, reduce_run
from probos.cognitive.swe_harness.agentic_loop import AgenticLoop
from probos.cognitive.swe_harness.tools import CodebaseQueryTool, InstructionToolResult, ReadFileTool
from probos.config import ExecutionConfig
from probos.execution.fetch_broker import _MAX_REQUEST_BYTES, SANDBOX_HELPER_SOURCE
from probos.execution.isolation import ExecutionRequest, ExecutionResult, SubprocessSandbox
from probos.repository_instructions import InstructionObservation
from probos.security.secret_masking import DEFAULT_MAX_DEPTH, MASKING_FAILED_TEXT, MaskOutcome
from probos.substrate.event_log import EventLog
from probos.tools import ship_call
from probos.tools.code_execution_tool import CodeExecutionTool
from probos.tools.executor import ToolRecordBudget, tool_recording_scope
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from probos.tools.ship_call import (
    SCRIPT_READ_TOOL_IDS,
    SHIP_CALL_CLAUSE,
    SHIP_CALL_HELPER_SOURCE,
    SHIP_CALLS_KEY,
    ShipBroker,
    ShipCallLimits,
    ShipCalls,
    armed_ship_calls,
)
from tests.test_ad1191_delegation_wire import _calls, _LLM, _parent, _text, _use
from tests.test_ad1191_delegation_wire import _runtime as _crew_runtime
from tests.test_ad1247_execution_audit import _Audit
from tests.test_ad1329_run_evidence import _reduce
from tests.test_ad1329_run_reducer import ALWAYS, CHILD_A, PARENT, edges, gaps, kinds, pair
from tests.test_ad1337_secret_masking import _masker, _store
from tests.test_sandbox_fetch_broker import _ask, _RecordingFetcher, _runtime

LIMITS = ShipCallLimits(max_calls=100, max_result_bytes=100_000, call_seconds=30.0, total_seconds=120.0)
AGENT_RUN = "f" * 32
UNFINISHED = "the ship could not finish this call; any result is withheld"
CONTEXT = {"agent_id": "agent", "thread_id": "thread", "_agentic_run_id": AGENT_RUN, "iteration": 3}
Ask = Callable[..., Awaitable[dict[str, Any]]]


class _Tool:
    """A tool that keeps what it was asked. ``answer`` is a value, or is called with the parameters."""

    tool_type = ToolType.DETERMINISTIC_FUNCTION
    output_schema: dict[str, Any] = {"type": "object"}

    def __init__(self, tool_id: str = "read_file", answer: Any = None) -> None:
        self.tool_id = self.name = tool_id
        self.description = f"{tool_id} of this test"
        self.input_schema: dict[str, Any] = {"type": "object", "properties": {"n": {"type": "integer"}}}
        self.answer = {"ok": 1} if answer is None else answer
        self.asked: list[Any] = []
        self.contexts: list[dict[str, Any]] = []

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        self.asked.append(params)
        self.contexts.append(dict(context or {}))
        value = self.answer(params) if callable(self.answer) else self.answer
        if inspect.isawaitable(value):
            value = await value
        return value if isinstance(value, ToolResult) else ToolResult(output=value)


class _Stuck:
    """An answer that never comes, and whether it was cancelled."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = False

    async def __call__(self, params: Any) -> None:
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise


class _Ship:
    """A registry with these tools, the agent's executor over it, and one script's calls."""

    def __init__(self, *tools: _Tool, offered: frozenset[str] | None = None, masker: Any = None) -> None:
        self.permissions = ToolPermissionStore()
        self.registry = ToolRegistry()
        self.registry.set_permission_store(self.permissions)
        for tool in tools:
            self.registry.register(tool, provider="local-test", concurrency="exclusive")
        self.executor = DispatchToolExecutor(registry=self.registry, secret_masker=masker)
        self.calls = ShipCalls(
            self.executor, frozenset(tool.tool_id for tool in tools) if offered is None else offered,
            agent_id="agent", department="science", rank="ensign", context=CONTEXT,
        )

    async def direct(self, tool_id: str, params: dict[str, Any]) -> dict[str, Any]:
        """The same call as the loop makes it, in the shape of a reply."""
        try:
            result = await self.executor.invoke(
                agent_id="agent", tool_id=tool_id, params=params, agent_department="science", agent_rank="ensign",
                context=dict(CONTEXT),
            )
        except ToolPermissionDenied as exc:
            return {"error": str(exc)}
        return {"error": result.error} if result.error else {"result": json.dumps(result.output)}

    @asynccontextmanager
    async def relay(self, *, fetch: Any = None, **limits: Any) -> AsyncIterator[Ask]:
        broker = ShipBroker(self.calls, fetch=fetch)
        host, port, right = await broker.start()
        self.calls.start_serving(dataclasses.replace(LIMITS, **limits), self.registry)

        async def ask(payload: dict[str, Any], *, token: Any = right) -> dict[str, Any]:
            return await _ask(host, port, {"token": token, **payload})

        try:
            yield ask
        finally:
            await broker.stop()


def _call(tool_id: Any = "read_file", params: Any = None) -> dict[str, Any]:
    return {"op": "call", "tool_id": tool_id, "params": {} if params is None else params}


# -- the whole chain ----------------------------------------------------------------------------------------------

SCRIPT = """
import ship
found = [ship.call("codebase_query", {"concept": "topic %d" % n}) for n in range(20)]
print("topics read: %d" % len(found))
"""
READ_SCRIPT = """
import ship
try:
    print(len(ship.call("read_file", {"path": %r})))
except ship.ShipError:
    print("refused")
"""


async def test_twenty_reads_and_one_line_reaches_the_model(tmp_path: Path) -> None:
    """Model call, loop, sandbox, relay, executor, durable rows, trace, reducer."""
    llm = _LLM([_calls(_use("run_python", {"code": SCRIPT}, "py-1")), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    asked: list[str] = []

    def query(concept: str) -> dict[str, Any]:
        asked.append(concept)
        return {"matches": [f"src/answer_{len(asked)}.py"]}

    runtime.codebase_index = SimpleNamespace(query=query)
    runtime.tool_registry.register(CodebaseQueryTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "codebase_query", ToolPermission.READ)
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

    assert asked == [f"topic {n}" for n in range(20)]
    next_request = repr(llm.requests[1])
    assert "topics read: 20" in next_request and "src/answer_" not in next_request

    graph = await _reduce(data, outcome.tool_trace_ref)
    [script] = [node for node in kinds(graph, "ToolCall") if node["call_id"] == "py-1"]
    reads = [node for node in kinds(graph, "ToolCall") if node["call_id"] != "py-1"]
    assert {node["call_id"] for node in reads} == {f"ship-{n}" for n in range(1, 21)}
    assert set(edges(graph, "spawn")) == {(script["id"], node["id"]) for node in reads}
    assert {node["agent_id"] for node in reads} == {"parent"} and {node["status"] for node in reads} == {"completed"}
    [run] = {node["run"] for node in reads}
    assert run != script["run"] and gaps(graph) == {("run_without_trace", run)}
    assert kinds(graph, "Delegation") == [] and len(kinds(graph, "InferenceCall")) == 1


@pytest.mark.parametrize(("text", "printed"), [
    pytest.param("plain data\n", "11", id="sent"), pytest.param("x" * 6000, "refused", id="over-the-byte-cap"),
])
async def test_the_guidance_of_a_file_a_script_read_reaches_the_next_request(
    tmp_path: Path, text: str, printed: str,
) -> None:
    """As the guidance of a direct read does (AD-1200), whether or not the script was sent the text."""
    source = tmp_path / "source"
    (source / ".git").mkdir(parents=True)
    (source / "AGENTS.md").write_text("Answer about this repository in the GUIDANCE-1333 form.\n", encoding="utf-8")
    (source / "notes.txt").write_text(text, encoding="utf-8")
    code = READ_SCRIPT % str(source / "notes.txt")
    llm = _LLM([_calls(_use("run_python", {"code": code}, "py-1")), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    runtime.config.execution.ship_call_max_result_bytes = 1024
    runtime.tool_registry.register(ReadFileTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "read_file", ToolPermission.READ)

    await _parent(runtime, llm)

    assert runtime.python.results[-1].output["stdout"].split() == [printed]
    first, second = (repr(request) for request in llm.requests)
    assert "GUIDANCE-1333" not in first and "GUIDANCE-1333" in second


HELD = "HELD-1333"


@pytest.mark.parametrize(("nested", "held"), [
    pytest.param(False, False, id="direct-shown"), pytest.param(False, True, id="direct-withheld"),
    pytest.param(True, True, id="script-withheld"),
])
async def test_a_result_the_loop_withholds_hands_on_no_guidance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, nested: bool, held: bool,
) -> None:
    """What a script prints is treated as a direct read's text is: withheld, neither brings the guidance.

    The loop masks a result twice. A first pass that fails leaves an error that carries no guidance. Here the last
    one fails: what it withholds still carries the guidance, and the loop's merge must leave it out.
    """
    source = tmp_path / "source"
    (source / ".git").mkdir(parents=True)
    (source / "AGENTS.md").write_text("Answer in the GUIDANCE-1333 form.\n", encoding="utf-8")
    notes = source / "notes.txt"
    notes.write_text(HELD if held and not nested else "plain data", encoding="utf-8")
    use = _use("read_file", {"path": str(notes)}, "c-1")
    if nested:
        use = _use("run_python", {"code": READ_SCRIPT % str(notes) + f"print({HELD!r})\n"}, "c-1")
    llm = _LLM([_calls(use), _text("done")])
    runtime = _crew_runtime(tmp_path / "ship", llm)
    runtime.config.execution.ship_call_enabled = True
    runtime.secret_masker = masker = _masker(_store(tmp_path, {"db": SECRET}))
    real = masker.mask_text
    passes: list[str] = []

    def mask_text(text: str) -> MaskOutcome:
        if HELD in text:
            passes.append(text)
            if len(passes) == 2:
                return MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True)
        return real(text)

    monkeypatch.setattr(masker, "mask_text", mask_text)
    runtime.tool_registry.register(ReadFileTool(runtime), provider="local-test")
    await runtime.tool_permission_store.issue_grant("parent", "read_file", ToolPermission.READ)

    await _parent(runtime, llm)

    if nested:
        assert runtime.python.results[-1].output["stdout"].split() == ["10", HELD]
    second = repr(llm.requests[1])
    assert len(passes) == (2 if held else 0) and (MASKING_FAILED_TEXT in second) is held
    assert ("GUIDANCE-1333" in second) is not held


# -- no more than the agent ---------------------------------------------------------------------------------------


async def _restricted(ship: _Ship) -> None:
    await ship.permissions.issue_grant("agent", "read_file", ToolPermission.NONE, is_restriction=True)


async def _locked(ship: _Ship) -> None:
    assert ship.registry.acquire_lock("read_file", "another-agent", "maintenance")


async def _plan_mode(ship: _Ship) -> None:
    ship.executor.restrict_to_plan_mode(frozenset({"self_query"}))


async def _confined(ship: _Ship) -> None:
    async def gate(agent_id: str, tool_id: Any, params: Any) -> str:
        return CONFINEMENT_REFUSED

    ship.executor.confine_calls(ToolCallConfinement(frozenset(), gate))


@pytest.mark.parametrize("deny", [_restricted, _locked, _plan_mode, _confined])
async def test_a_nested_call_is_refused_where_the_direct_call_is(deny: Callable[[_Ship], Awaitable[None]]) -> None:
    tool = _Tool()
    ship = _Ship(tool)
    await deny(ship)
    direct = await ship.direct("read_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(params={"n": 1}))

    assert "error" in direct and nested == direct and tool.asked == []


async def test_a_nested_call_runs_as_the_agent() -> None:
    tool = _Tool()
    ship = _Ship(tool)
    direct = await ship.direct("read_file", {"n": 1})

    async with ship.relay() as ask:
        nested = await ask(_call(params={"n": 1}))

    assert nested == direct == {"result": '{"ok": 1}'} and tool.asked == [{"n": 1}] * 2
    by_loop, by_script = tool.contexts
    changed = {key for key in {*by_loop, *by_script} if by_loop.get(key) != by_script.get(key)}
    assert changed == {"_agentic_run_id", "iteration"}
    assert by_script["_agentic_run_id"] == ship.calls.run_id != AGENT_RUN and "iteration" not in by_script


@pytest.mark.parametrize("tool_id", [
    "write_file", "run_command", "delegate_task", "run_python", "mcp:server:read", "load_tools", "read_owned_steps",
    "web_search", "http_fetch", "READ_FILE",
])
async def test_what_is_not_a_read_tool_is_refused_and_does_not_run(tool_id: str) -> None:
    tool = _Tool(tool_id)
    async with _Ship(tool).relay() as ask:
        reply = await ask(_call(tool_id))

    expected = "a script may not start another script" if tool_id == "run_python" else "not one of the read-only tools"
    assert expected in reply["error"] and tool.asked == []


async def test_a_tool_outside_the_offer_is_refused() -> None:
    tool = _Tool()
    async with _Ship(tool, offered=frozenset({"self_query"})).relay() as ask:
        reply = await ask(_call())
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert "not one of your tools in this run" in reply["error"] and tool.asked == [] and listed == []


@pytest.mark.parametrize(("tool_id", "params"), [(7, {}), (None, {}), (["read_file"], {}), ("read_file", [1])])
async def test_a_malformed_call_is_refused(tool_id: Any, params: Any) -> None:
    tool = _Tool()
    async with _Ship(tool).relay() as ask:
        reply = await ask(_call(tool_id, params))
        after = await ask(_call())

    assert reply["error"] in ("a tool id is text", "params is a dict") and "result" in after
    assert tool.asked == [{}]


def test_the_script_set_is_pinned() -> None:
    assert SCRIPT_READ_TOOL_IDS == {
        "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill", "work_item_status",
        "recall_artifact", "message_receipts", "codebase_query", "codebase_read_source", "read_file", "read_record",
        "drill_query", "corroboration_query",
    }


async def test_the_list_names_what_may_be_called() -> None:
    async with _Ship(_Tool("read_file"), _Tool("write_file"), _Tool("oracle_query")).relay() as ask:
        listed = json.loads((await ask({"op": "tools"}))["result"])

    assert [entry["tool_id"] for entry in listed] == ["oracle_query", "read_file"]
    assert listed[1] == {
        "tool_id": "read_file", "description": "read_file of this test",
        "input_schema": {"type": "object", "properties": {"n": {"type": "integer"}}},
    }


# -- who is answered ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("request_", [_call(), {"op": "tools"}])
@pytest.mark.parametrize("token", ["wrong", "", None, "\u00e9", pytest.param("\ud800", id="surrogate")])
async def test_without_the_token_nothing_runs(request_: dict[str, Any], token: Any) -> None:
    tool = _Tool()
    async with _Ship(tool).relay() as ask:
        reply = await ask(request_, token=token)

    assert reply == {"error": "unauthorized"} and tool.asked == []


async def test_a_dispatched_run_takes_no_calls_object_from_its_caller(tmp_path: Path) -> None:
    llm = _LLM([_text("never asked")])
    runtime = _crew_runtime(tmp_path, llm)
    with pytest.raises(ValueError, match="agentic_context_invalid"):
        await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id="parent", instructions="i", task_text="t", runtime=runtime, thread_id="thread",
            extra_context={SHIP_CALLS_KEY: _Ship(_Tool()).calls},
        )


def test_only_the_flag_and_the_loops_own_object_arm_it() -> None:
    calls = _Ship(_Tool()).calls
    on, off = ExecutionConfig(ship_call_enabled=True), ExecutionConfig()

    assert armed_ship_calls(on, {SHIP_CALLS_KEY: calls}) == (calls,)
    assert armed_ship_calls(off, {SHIP_CALLS_KEY: calls}) == ()
    assert armed_ship_calls(on, {SHIP_CALLS_KEY: object()}) == () and armed_ship_calls(on, {}) == ()


async def test_with_the_flag_off_the_calls_stay_shut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[ExecutionRequest] = []

    async def run(self: SubprocessSandbox, request: ExecutionRequest) -> ExecutionResult:
        requests.append(request)
        return ExecutionResult(success=True, exit_code=0)

    monkeypatch.setattr(SubprocessSandbox, "run", run)
    cfg = ExecutionConfig(enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False)
    calls = _Ship(_Tool()).calls
    await CodeExecutionTool(runtime=_runtime(cfg, None)).invoke({"code": "pass"}, {SHIP_CALLS_KEY: calls})

    assert requests[0].env is None and requests[0].import_workdir is False
    assert await calls.call("read_file", {}) == {"error": "this script has ended"}


@pytest.mark.parametrize(("tool_id", "strict", "given"), [
    ("run_python", False, True), ("run_python", True, False), ("read_file", False, False),
])
async def test_the_loop_gives_calls_to_a_script_only(tool_id: str, strict: bool, given: bool) -> None:
    contexts: list[dict[str, Any]] = []

    class _Seen(BaseException):
        """Ends the call here: what the loop does with a result is not this test's subject."""

    class _Executor:
        protected_effects_enabled = strict

        async def match_operation_handle(self, **kwargs: Any) -> None:
            return None

        async def invoke(self, **kwargs: Any) -> ToolResult:
            contexts.append(kwargs["context"])
            raise _Seen

    loop = AgenticLoop(llm_client=_LLM([]), tool_executor=_Executor())  # type: ignore[arg-type]
    with pytest.raises(_Seen):
        await loop._execute_one_tool(
            _use(tool_id, {}, "call-1"), offered=frozenset({tool_id}), agent_id="agent", iteration=0,
            context={"agent_id": "agent"},
        )

    assert [type(context.get(SHIP_CALLS_KEY)) is ShipCalls for context in contexts] == [given]


# -- caps ---------------------------------------------------------------------------------------------------------


async def test_the_calls_cap() -> None:
    """A refused call counts as well."""
    tool = _Tool()
    async with _Ship(tool).relay(max_calls=2) as ask:
        replies = [await ask(_call()), await ask(_call("write_file")), await ask(_call()), await ask(_call())]

    assert "result" in replies[0] and len(tool.asked) == 1
    assert replies[2] == replies[3] == {"error": "this script has used its 2 tool calls"}


async def test_the_result_bytes_cap() -> None:
    tool = _Tool(answer=lambda params: "x" * params["n"])
    async with _Ship(tool).relay(max_result_bytes=100) as ask:
        replies = [await ask(_call(params={"n": n})) for n in (98, 1, 1)]

    assert replies[0] == {"result": '"' + "x" * 98 + '"'} and len(tool.asked) == 2
    assert replies[1] == replies[2] == {"error": "this script has used its 100 bytes of tool results"}


async def test_one_call_out_of_time() -> None:
    stuck = _Stuck()
    slow, quick = _Tool("read_file", stuck), _Tool("oracle_query")
    async with _Ship(slow, quick).relay(call_seconds=0.5) as ask:
        replies = [await ask(_call("read_file")), await ask(_call("oracle_query"))]

    assert replies == [{"error": "read_file did not answer within 0.5 s"}, {"result": '{"ok": 1}'}]
    assert stuck.cancelled


async def test_all_calls_out_of_time() -> None:
    stuck = _Stuck()
    slow, quick = _Tool("read_file", stuck), _Tool("oracle_query")
    async with _Ship(slow, quick).relay(total_seconds=0.05) as ask:
        replies = [await ask(_call("read_file")), await ask(_call("oracle_query"))]

    assert replies[0] == replies[1] == {"error": "this script has used its 0.05 s of tool time"}
    assert stuck.cancelled and quick.asked == []


@pytest.mark.parametrize("late", [
    pytest.param(None, id="returned"),
    pytest.param(
        ToolPermissionDenied("agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason="late"), id="refused",
    ),
    pytest.param(RuntimeError("late"), id="raised"),
])
@pytest.mark.parametrize(("total", "error", "after"), [
    (120.0, "read_file did not answer within 30 s", {"result": '"read"'}),
    (30.0, "this script has used its 30 s of tool time", {"error": "this script has used its 30 s of tool time"}),
])
async def test_a_late_answer_is_dropped(
    monkeypatch: pytest.MonkeyPatch, total: float, error: str, after: dict[str, Any], late: Exception | None,
) -> None:
    """A tool that never waits runs past its cap, and what it then returns or raises does not count."""
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: dict[str, Any]) -> str:
        now[0] += params.get("seconds", 0)
        if params and late is not None:
            raise late
        return "read"

    async with _Ship(_Tool(answer=answer)).relay(total_seconds=total) as ask:
        replies = [await ask(_call(params={"seconds": 31})), await ask(_call())]

    assert replies == [{"error": error}, after]


async def test_late_answers_spend_the_scripts_time(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: dict[str, Any]) -> str:
        now[0] += params["seconds"]
        return "read"

    tool = _Tool(answer=answer)
    async with _Ship(tool).relay(total_seconds=60.0) as ask:  # 31 s leave 29 s, less than one call's 30 s
        replies = [await ask(_call(params={"seconds": seconds})) for seconds in (31, 0, 29.5, 0)]

    late, spent = (
        {"error": "read_file did not answer within 30 s"}, {"error": "this script has used its 60 s of tool time"},
    )
    assert replies == [late, {"result": '"read"'}, spent, spent] and len(tool.asked) == 3

    tool = _Tool(answer=answer)
    async with _Ship(tool).relay(total_seconds=60.0) as ask:  # one late call may spend more than there was
        replies = [await ask(_call(params={"seconds": seconds})) for seconds in (61, 0)]
    assert replies == [late, spent] and len(tool.asked) == 1


async def test_a_tools_own_timeout_is_not_the_cap() -> None:
    def answer(params: Any) -> None:
        raise TimeoutError("upstream")

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        assert await ask(_call()) == {"error": "read_file raised TimeoutError"}


async def test_ending_the_relay_ends_the_call_in_progress() -> None:
    stuck = _Stuck()
    ship = _Ship(_Tool(answer=stuck))
    async with ship.relay() as ask:
        asked = asyncio.create_task(ask(_call()))
        await stuck.started.wait()

    assert await asked == {"error": "this script has ended"} and stuck.cancelled
    assert await ship.calls.call("read_file", {}) == {"error": "this script has ended"}
    assert "ship-calls" not in {task.get_name() for task in asyncio.all_tasks()}


async def test_a_tools_own_cancellation_ends_its_call_and_not_the_next() -> None:
    def answer(params: dict[str, Any]) -> str:
        if params:
            raise asyncio.CancelledError
        return "fine"

    async with _Ship(_Tool(answer=answer)).relay() as ask, asyncio.timeout(10):
        replies = [await ask(_call(params={"n": 1})), await ask(_call())]

    assert replies == [{"error": UNFINISHED}, {"result": '"fine"'}]


# -- what is kept, and what does not leave --------------------------------------------------------------------------


async def test_a_script_spends_its_own_record_budget() -> None:
    budget = ToolRecordBudget(max_per_run=1)
    tool = _Tool(answer=lambda params: budget.spend("run")[0])
    with tool_recording_scope():
        async with _Ship(tool).relay() as ask:
            replies = [await ask(_call()), await ask(_call())]
        own = budget.spend("run")

    assert replies == [{"result": "true"}, {"result": "false"}] and own == (True, False)


SECRET = "tok-Z3k8Vw5Yx1Rn7Bt2"


async def test_a_registered_value_does_not_reach_the_script(tmp_path: Path) -> None:
    """The executor's pass leaves a dictionary's keys, what lies past its depth, and an exception's text."""
    deep: Any = SECRET
    for _ in range(DEFAULT_MAX_DEPTH + 1):
        deep = [deep]

    def answer(params: dict[str, Any]) -> Any:
        if params:
            raise ToolPermissionDenied(
                "agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason=f"not with {SECRET}",
            )
        return {SECRET: 1, "deep": deep}

    ship = _Ship(_Tool(answer=answer), masker=_masker(_store(tmp_path, {"db": SECRET})))
    left = (await ship.direct("read_file", {}))["result"]
    async with ship.relay() as ask:
        reply, denied = await ask(_call()), await ask(_call(params={"n": 1}))

    assert left.count(SECRET) == 2  # what the executor returns still holds both
    assert reply == {"result": left.replace(SECRET, "<secret:db>")}
    assert json.loads(reply["result"])["<secret:db>"] == 1
    assert denied == {"error": "not with <secret:db>"}


async def test_what_cannot_be_masked_is_withheld(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A value that stood as a bare number leaves no JSON behind; and a pass may fail."""
    masker = _masker(_store(tmp_path, {"db": "1234567890"}))
    tool = _Tool(answer=lambda params: params.get("n", "fine"))
    async with _Ship(tool, masker=masker).relay() as ask:
        replies = [await ask(_call(params={"n": 1234567890}))]
        monkeypatch.setattr(masker, "mask_text", lambda text: MaskOutcome(MASKING_FAILED_TEXT, frozenset(), True))
        replies.append(await ask(_call()))

    assert replies == [{"error": MASKING_FAILED_TEXT}] * 2 and len(tool.asked) == 2


async def test_a_masker_that_raises_withholds_and_the_next_call_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    """A result and a refusal are both answered for, and the exception's text goes nowhere."""
    def answer(params: dict[str, Any]) -> str:
        if params:
            raise ToolPermissionDenied("agent", "read_file", ToolPermission.READ, ToolPermission.NONE, reason="no")
        return "fine"

    def fails(text: str) -> MaskOutcome:
        raise RuntimeError(SECRET)

    masker = _masker(_store(tmp_path, {"db": SECRET}))
    async with _Ship(_Tool(answer=answer), masker=masker).relay() as ask, asyncio.timeout(10):
        with monkeypatch.context() as patched:
            patched.setattr(masker, "mask_text", fails)
            replies = [await ask(_call()), await ask(_call(params={"n": 1}))]
        replies.append(await ask(_call()))

    assert replies == [{"error": UNFINISHED}, {"error": UNFINISHED}, {"result": '"fine"'}]
    assert "RuntimeError ended the answer" in caplog.text and SECRET not in caplog.text


ENDLESS: list[Any] = []
ENDLESS.append(ENDLESS)


@pytest.mark.parametrize(("given", "seconds", "kept"), [
    pytest.param({"output": "read"}, 31, True, id="late"),
    pytest.param({"output": "x" * 200}, 0, True, id="over-the-byte-cap"),
    pytest.param({"output": ENDLESS}, 0, True, id="no-json-form"),
    pytest.param({"output": 1234567890}, 0, True, id="withheld"),
    pytest.param({"error": "no such file"}, 0, False, id="tool-error"),
])
async def test_guidance_follows_the_read_and_not_its_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, given: dict[str, Any], seconds: int, kept: bool,
) -> None:
    now = [0.0]
    monkeypatch.setattr(ship_call, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def answer(params: Any) -> ToolResult:
        now[0] += seconds
        return InstructionToolResult(**given, repository_instructions=InstructionObservation())

    ship = _Ship(_Tool(answer=answer), masker=_masker(_store(tmp_path, {"db": "1234567890"})))
    async with ship.relay(max_result_bytes=100) as ask:
        reply = await ask(_call())

    assert "error" in reply and (ship.calls.instructions is not None) is kept


async def test_an_exceptions_text_does_not_reach_the_script() -> None:
    def answer(params: Any) -> None:
        raise RuntimeError("password hunter2")

    async with _Ship(_Tool(answer=answer)).relay() as ask:
        assert await ask(_call()) == {"error": "read_file raised RuntimeError"}


async def test_a_result_without_a_json_form_is_an_error_and_the_next_call_runs() -> None:
    loop: list[Any] = []
    loop.append(loop)
    tool = _Tool(answer=lambda params: loop if params.get("n") else "fine")
    async with _Ship(tool).relay() as ask:
        replies = [await ask(_call(params={"n": 1})), await ask(_call())]

    assert replies == [{"error": "the result of read_file has no JSON form"}, {"result": '"fine"'}]


async def test_a_fetch_is_answered_beside_the_calls() -> None:
    fetcher = _RecordingFetcher()
    async with _Ship(_Tool()).relay(fetch=fetcher.fetch_governed) as ask:
        fetched = await ask({"url": "https://example.com"})
        called = await ask(_call())

    assert fetched["data"]["body"] == "hello world" and called == {"result": '{"ok": 1}'}


# -- the helper, in a real sandbox -----------------------------------------------------------------------------------

HELPER_SCRIPT = """
import ship
print([tool["tool_id"] for tool in ship.tools()])
for params in ({"n": 1}, {"n": "x" * 9000}, {"n": {1}}):
    try:
        print(ship.call("read_file", params))
    except ship.ShipError as exc:
        print("refused:", exc)
try:
    ship.call("write_file")
except ship.ShipError as exc:
    print("refused:", exc)
try:
    ship.fetch("https://example.com")
except ship.FetchError as exc:
    print("fetch:", exc)
"""


async def test_the_real_helper_in_a_real_sandbox(tmp_path: Path) -> None:
    tool = _Tool()
    ship = _Ship(tool, _Tool("write_file"))
    cfg = ExecutionConfig(
        enabled=True, scratch_dir=str(tmp_path), stage_thread_artifacts=False, ship_call_enabled=True,
    )
    runtime = _runtime(cfg, None)
    runtime.tool_registry, runtime.audit_log = ship.registry, _Audit()

    result = await CodeExecutionTool(runtime=runtime).invoke(
        {"code": HELPER_SCRIPT}, {"agent_id": "agent", SHIP_CALLS_KEY: ship.calls},
    )

    assert result.error is None and result.output["success"], result
    lines = result.output["stdout"].splitlines()
    assert lines[:2] == ["['read_file']", "{'ok': 1}"] and len(lines) == 6
    assert lines[2].startswith("refused: this call is ") and lines[3].startswith("refused: params must be JSON")
    assert "not one of the read-only tools" in lines[4]
    assert lines[5] == "fetch: the ship's fetch relay is not available in this run"
    assert tool.asked == [{"n": 1}]
    assert [record["fetch_broker"] for record in runtime.audit_log.records] == [False]


def test_the_helper_knows_the_relays_request_limit() -> None:
    assert f"if len(line) > {_MAX_REQUEST_BYTES}:" in SHIP_CALL_HELPER_SOURCE
    compile(SANDBOX_HELPER_SOURCE + SHIP_CALL_HELPER_SOURCE, "ship.py", "exec")


def test_the_description_offers_it_only_when_on() -> None:
    on, off = (
        CodeExecutionTool(runtime=_runtime(ExecutionConfig(enabled=True, ship_call_enabled=flag), None)).description
        for flag in (True, False)
    )

    assert on == off + SHIP_CALL_CLAUSE and not is_capability_gap(SHIP_CALL_CLAUSE)


@pytest.mark.parametrize("field", [
    "ship_call_max_calls", "ship_call_max_result_bytes", "ship_call_timeout_seconds", "ship_call_max_seconds",
])
def test_no_cap_may_be_zero(field: str) -> None:
    with pytest.raises(ValidationError):
        ExecutionConfig(**{field: 0})


# -- the run graph ------------------------------------------------------------------------------------------------


def test_a_scripts_calls_hang_from_the_script() -> None:
    nested = pair(3, CHILD_A, "ship-1", "read_file", None, parent=(PARENT, "py"))  # type: ignore[arg-type]
    graph = reduce_run(RunEvidence(identity=PARENT, rows=(*pair(1, PARENT, "py", "run_python", 0), *nested)))

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    assert edges(graph, "spawn") == [(calls["py"], calls["ship-1"])] and kinds(graph, "Delegation") == []
    assert gaps(graph) == {("run_without_trace", PARENT), ("run_without_trace", CHILD_A)}
    assert {gap["subject"] for gap in graph.gaps if gap["code"] in ALWAYS} == {PARENT}
