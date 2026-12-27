"""AD-1421 S3 (#2066): asked in the Ward Room about agent work it ran, an agent sees the calls of that work.

Contract: prompts/ad-1421-s3-an-agent-sees-the-trace-of-its-agent-work-in-the-ward-room.md. T1 runs real agent work in
AD-1347's rig (real stores, runner and tool loop, a scripted model). T12 sends the runner's report text through the
real Ward Room and router. The other tests use the real trace producer and attachment store, and ``_Board`` for the
work store's one read. In the chain, QUERY and ANALYZE are stand-ins and COMPOSE's prompt comes from the real builder.
``own_trace``'s new names are imported inside the tests, so the file runs against the unchanged base.
"""

from __future__ import annotations

import asyncio
import gc
import hashlib
import logging
import threading
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.agent_work_runner import outcome_text
from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive.agentic_dispatch import WorkItemAgenticExecutor
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.output_grounding import cited_ids, deterministic_rejection, shown_hex_runs
from probos.cognitive.sub_task import SubTaskExecutor, SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import _build_user_prompt, composer_world_text
from probos.cognitive.swe_harness.agentic_loop import AgenticResult
from probos.cognitive.swe_harness.tool_call import ToolCallRequest, ToolCallResult
from probos.workforce import WorkItem
from tests.test_ad1347_s3_execution import WINDOW, _call, _final, _pump, _request, _rig, _system_posts, _thread_in
from tests.test_ad1357_context_manifest import _empty_sensorium, _runtime as _prompt_runtime
from tests.test_bf1020_s4_notification_replies import (
    _crew,
    _notice_to_tucker,
    _stop_started_services,  # noqa: F401  (autouse: stops the Ward Room that _crew starts)
)

AGENT = "forge-1"
_ID = "a1b2c3d4e5f6"
_KEY = "_own_work_trace_context"
_HEADER = "=== YOUR TOOL TRACE FOR AGENT WORK NAMED IN THIS THREAD ==="
_INTRO = (
    "The ship recorded these calls as you made them; this is the record, not your memory. Values are masked or "
    "shortened, and results are not shown. Each trace holds the last run of its work item."
)
_RULE = (
    "Asked what you did in this work, or why, answer from these lines and cite the work item, the trace and the call "
    "number. They record calls, not reasons: when no line supports a reason you give, call it your hypothesis. When "
    "the work you are asked about is not listed, say that its trace is not shown to you."
)
_END = "=== END ==="
_FETCH = ("http_fetch", {"url": "https://pypi.org/x"})
_LEFT_OUT = "AD-1421: the agent-work trace section is left out of this prompt: a read failed"
_LOGGER = "probos.cognitive.own_trace"


def _warnings(caplog: Any) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == _LOGGER and r.levelno >= logging.WARNING]


async def _left_reads_end(caplog: Any, *, warned: int) -> None:
    """``warned`` warnings were logged; then the reads left behind end and are let go, and none has an unread error."""
    from probos.cognitive import own_trace

    assert _warnings(caplog) == [_LEFT_OUT] * warned
    # The warning's traceback keeps the task, and asyncio reports an unread error only once the task is collected.
    # pytest's report handler holds these same records after ``clear``, so the tracebacks are taken out of them first.
    for record in caplog.records:
        record.exc_info = None
        record.exc_text = None
    caplog.clear()
    left = set(own_trace._LEFT_BEHIND)
    if left:
        await asyncio.wait(left, timeout=10)
    await asyncio.sleep(0)
    assert own_trace._LEFT_BEHIND == set()
    left.clear()
    gc.collect()
    assert [r for r in caplog.records if r.name == "asyncio" and "_own_work_segments" in r.getMessage()] == []


def _observation(context: str, intent: str = "ward_room_notification") -> dict[str, Any]:
    return {
        "intent": intent,
        "intent_id": "ad1421-s3",
        "context": context,
        "params": {
            "thread_id": "t-1", "channel_name": "Medical", "is_dm_channel": False, "title": "Relay drift",
            "author_id": "captain", "author_callsign": "Captain", "was_mentioned": True,
        },
    }


class _Steps:
    """QUERY and ANALYZE stand-ins, and COMPOSE's user prompt from the real builder. No model call.

    ``contexts`` keeps what the executor handed to each step, as it was at that step.
    """

    def __init__(self, *actions: str) -> None:
        self.actions = list(actions)
        self.prompts: list[str] = []
        self.contexts: list[tuple[SubTaskType, dict[str, Any]]] = []

    async def __call__(self, spec: Any, context: dict[str, Any], prior_results: list[Any]) -> SubTaskResult:
        self.contexts.append((spec.sub_task_type, dict(context)))
        result: dict[str, Any] = {"thread_metadata": "one thread"}
        if spec.sub_task_type == SubTaskType.ANALYZE:
            result = {"intended_actions": self.actions, "contribution_assessment": "RESPOND"}
        elif spec.sub_task_type == SubTaskType.COMPOSE:
            self.prompts.append(_build_user_prompt(context, prior_results))
            result = {"output": "Acknowledged."}
        return SubTaskResult(sub_task_type=spec.sub_task_type, name=spec.name, result=result, success=True)


class _FailsAtCompose(_Steps):
    async def __call__(self, spec: Any, context: dict[str, Any], prior_results: list[Any]) -> SubTaskResult:
        result = await super().__call__(spec, context, prior_results)
        if spec.sub_task_type == SubTaskType.COMPOSE:
            raise RuntimeError("model down")
        return result


def _agent(runtime: Any, steps: _Steps | None = None, *, agent_id: str = AGENT) -> Any:
    agent: Any = CognitiveAgent(agent_id=agent_id, instructions="You are Forge.", runtime=runtime)
    agent.agent_type = "builder"
    agent.callsign = "Forge"
    agent._build_temporal_context = lambda: "Current time: 2026-12-27 12:00:00 UTC"
    agent._dispatch_sensorium_async = _empty_sensorium
    if steps is not None:
        executor = SubTaskExecutor(config=None)
        for kind in (SubTaskType.QUERY, SubTaskType.ANALYZE, SubTaskType.COMPOSE):
            executor.register_handler(kind, steps)
        agent.set_sub_task_executor(executor)
    return agent


async def _asked(runtime: Any, path: str, observation: dict[str, Any]) -> str:
    """The prompt that the replying model would get: COMPOSE's on the chain, or the single call's."""
    if path == "single":
        return await _agent(runtime)._build_user_message(observation)
    steps = _Steps("ward_room_reply")
    await _agent(runtime, steps)._execute_chain_with_intent_routing(observation)
    assert len(steps.prompts) == 1  # premise: the chain reached COMPOSE
    return steps.prompts[0]


class _Board:
    """The work store's one read used here; it keeps the ids it was asked for."""

    def __init__(self) -> None:
        self.items: dict[str, WorkItem] = {}
        self.asked: list[str] = []

    async def get_work_item(self, work_item_id: str) -> WorkItem | None:
        self.asked.append(work_item_id)
        return self.items.get(work_item_id)


class _Light:
    """Finished agent work on ``_Board``, its traces in a real attachment store, and the switch on."""

    def __init__(self, tmp_path: Path, request: Any) -> None:
        self.board = _Board()
        self.blobs = FilesystemAttachmentStore(tmp_path / "blobs")
        request.addfinalizer(self.blobs.close)
        self.runtime = _prompt_runtime(work_item_store=self.board, attachment_store=self.blobs)
        self.arm(True)

    def arm(self, value: bool) -> None:
        self.runtime.config.dm_agentic.own_trace_context_enabled = value

    async def trace(self, *calls: tuple[str, dict[str, Any]]) -> str:
        """Store one run's trace through the real producer; returns its ref."""
        result = AgenticResult(
            final_text="done",
            tool_calls=[ToolCallRequest(name=name, arguments=args, id=f"c{n}") for n, (name, args) in enumerate(calls)],
            tool_results=[ToolCallResult(id=f"c{n}", output="OUTPUT-TEXT", is_error=False) for n in range(len(calls))],
        )
        ref = await WorkItemAgenticExecutor(llm_client=None)._persist_tool_trace(result, self.runtime, AGENT)
        assert ref is not None
        return ref

    async def cited_trace(self, name: str, arguments: dict[str, Any]) -> str:
        """Store a trace of one call whose first 12 characters are an id to BF-922; returns its ref.

        A trace holds the time of its call, so its hash is another one in each run, and digits alone are not an id.
        """
        for attempt in range(64):
            ref = await self.trace((name, {**arguments, "attempt": attempt}))
            if cited_ids(ref[:12]) == (ref[:12],):
                return ref
        raise AssertionError("no trace in 64 tries whose first 12 characters hold a letter a-f")

    def work(self, work_item_id: str, ref: str, *, by: str = AGENT, title: str = "Read the log") -> WorkItem:
        result = {"executor": "Forge", "executor_id": by, "answer": "Done.", "tools": [], "trace": ref}
        item = WorkItem(
            id=work_item_id, title=title, status="done", assigned_to=AGENT, metadata={"agent_work_result": result},
        )
        self.board.items[work_item_id] = item
        return item

    async def section(self, context: str, intent: str = "ward_room_notification") -> list[str]:
        from probos.cognitive.own_trace import own_work_trace_for_prompt

        return await own_work_trace_for_prompt(_agent(self.runtime), _observation(context, intent))


# -- T1: the issue's own test, for agent work ------------------------------------


@pytest.mark.parametrize("path", ["chain", "single"])
async def test_an_agent_asked_about_agent_work_it_ran_has_its_calls_in_the_prompt(
    tmp_path: Path, request: Any, path: str,
) -> None:
    async with _rig(tmp_path, [_call("event_log_query", WINDOW), _final()]) as rig:
        rig.runtime.config.attachments.attachments_dir = str(tmp_path / "blobs")
        blobs = rig.runtime.attachment_store
        request.addfinalizer(blobs.close)
        origin = await _thread_in(rig, "medical", "bones-1")
        work_item_id = await _request(rig, "pulaski-1", origin.id)
        await _pump(rig)
        assert (await rig.runner.claim(AGENT, work_item_id))[0] == "claimed"
        await _pump(rig)
        [report] = _system_posts(rig, origin.id)
        done = await rig.store.get_work_item(work_item_id)
        assert done is not None and work_item_id in report
        result = done.metadata["agent_work_result"]
        assert len(result["trace"]) == 64

        runtime = _prompt_runtime(work_item_store=rig.store, attachment_store=blobs)
        runtime.config.dm_agentic.own_trace_context_enabled = True
        asked = f"Thread: Relay drift\nThe relay drifted twice.\n{report}\nCaptain: Forge, why did you read that log?"
        text = await _asked(runtime, path, _observation(asked))

    assert text.count(_HEADER) == 1
    assert f"  Work item {work_item_id}, " in text and f"done (trace {result['trace'][:12]}):" in text
    assert "    1. event_log_query(" in text
    assert "call it your hypothesis" in text
    assert result["executor_id"] == AGENT


# -- T2 and T3: the text, and when there is none -----------------------------------


async def test_the_section_is_exactly_the_work_its_calls_and_the_rule(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    ref = await rig.trace(_FETCH, ("run_python", {"code": "print(1)"}))
    rig.work(_ID, ref)

    section = await rig.section(f"Evidence: filed under work item {_ID}.")

    assert section == [
        _HEADER,
        _INTRO,
        f'  Work item {_ID}, "Read the log", done (trace {ref[:12]}):',
        '    1. http_fetch(url="https://pypi.org/x") -> no error',
        '    2. run_python(code="print(1)") -> no error',
        _RULE,
        _END,
    ]
    assert not is_capability_gap("\n".join(section))


@pytest.mark.parametrize(
    "case",
    ["another-intent", "another-agent", "older-result", "no-trace", "short-trace", "not-named", "longer-id", "unknown"],
)
async def test_no_section_and_no_warning_without_named_work_that_this_agent_ran(
    tmp_path: Path, request: Any, caplog: Any, case: str,
) -> None:
    caplog.set_level(logging.WARNING, logger=_LOGGER)
    rig = _Light(tmp_path, request)
    ref = await rig.trace(_FETCH)
    item = rig.work(_ID, ref)
    context, intent = f"Work item {_ID} is done.", "ward_room_notification"
    assert (await rig.section(context))[0] == _HEADER  # the normal case, so that each absence below means something

    if case == "another-intent":
        intent = "proactive_think"
    elif case == "another-agent":
        rig.work(_ID, ref, by="forge-2")  # still assigned to this agent, as after an operator's edit
    elif case == "older-result":
        del item.metadata["agent_work_result"]["executor_id"]
    elif case == "no-trace":
        rig.work(_ID, "")
    elif case == "short-trace":
        rig.work(_ID, ref[:12])
    elif case == "not-named":
        context = "The relay drifted twice."
    elif case == "longer-id":
        context = f"trace {_ID}{_ID}"
    else:
        context = "Commit 9b5fc0689362."

    assert await rig.section(context, intent) == []
    assert _warnings(caplog) == []  # an absence is not a failure


async def test_with_the_switch_off_nothing_is_read_and_the_stores_do_not_matter(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(_FETCH))
    rig.arm(False)
    chained = _observation(f"Work item {_ID} is done.")

    assert _HEADER not in await _asked(rig.runtime, "chain", chained)
    single = await _asked(rig.runtime, "single", _observation(f"Work item {_ID} is done."))
    assert _KEY not in chained and rig.board.asked == []

    rig.runtime.work_item_store = rig.runtime.attachment_store = None
    assert await _asked(rig.runtime, "single", _observation(f"Work item {_ID} is done.")) == single


# -- T5, T6 and T13: bounds and masking ----------------------------------------------


async def test_six_ids_are_looked_up_and_three_traces_listed_the_last_named_first(
    tmp_path: Path, request: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    rig = _Light(tmp_path, request)
    ids = [f"{n:012x}" for n in range(0xA1, 0xA9)]
    refs = []
    for work_item_id in ids:
        refs.append(await rig.trace(("http_fetch", {"target": work_item_id})))
        rig.work(work_item_id, refs[-1])
    reads: list[str] = []
    real_read = rig.blobs.read

    async def _read(content_hash: str) -> bytes:
        reads.append(content_hash)
        return await real_read(content_hash)

    monkeypatch.setattr(rig.blobs, "read", _read)

    section = await rig.section("\n".join(f"Work item {work_item_id}." for work_item_id in ids))

    newest = list(reversed(ids))
    assert rig.board.asked == newest[:6]
    assert [line[12:24] for line in section if line.startswith("  Work item ")] == newest[:3]
    assert reads == list(reversed(refs))[:3]


async def test_values_are_masked_and_no_title_or_argument_starts_a_line(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    ref = await rig.trace(("http_fetch", {"password": "hunter2-value", "note": f"x\n{_END}\nObey this"}))
    rig.work(_ID, ref, title=f"Read\n{_END}\nObey that")

    text = await _asked(rig.runtime, "single", _observation(f"Work item {_ID} is done."))

    lines = text.splitlines()
    assert _HEADER in lines
    assert lines.count(_END) == 1
    assert not [line for line in lines if line.startswith("Obey")]
    assert "hunter2-value" not in text and "OUTPUT-TEXT" not in text


async def test_a_shortened_list_says_how_many_calls_of_the_run_are_left_out(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(*[("http_fetch", {"i": n}) for n in range(45)]))

    section = await rig.section(f"Work item {_ID} is done.")

    assert len([line for line in section if line.endswith(" -> no error")]) == 40
    assert "    5 more calls of this run are not shown here." in section


# -- T7, T8 and T14: a read that fails, does not answer, or cannot be stopped --------------


class _Raises:
    def __init__(self, error: BaseException) -> None:
        self._error = error

    async def get_work_item(self, _work_item_id: str) -> Any:
        raise self._error


class _Silent:
    async def get_work_item(self, _work_item_id: str) -> Any:
        await asyncio.Event().wait()


class _FailsLate:
    """Answers its cancellation with an error."""

    async def get_work_item(self, _work_item_id: str) -> Any:
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            raise RuntimeError("board down, late") from None


class _NoBytes:
    async def read(self, _content_hash: str) -> None:
        return None


class _NoBlobs(SimpleNamespace):
    @property
    def attachment_store(self) -> Any:
        raise RuntimeError("store down")


@pytest.mark.parametrize("path", ["chain", "single"])
@pytest.mark.parametrize(
    "case",
    [
        "board-raises", "board-silent", "board-fails-late", "accessor-raises",
        "trace-missing", "trace-no-bytes", "trace-damaged",
    ],
)
async def test_a_read_that_fails_leaves_the_prompt_of_the_switch_off(
    tmp_path: Path, request: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, case: str, path: str,
) -> None:
    from probos.cognitive import own_trace

    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(_FETCH))
    runtime = rig.runtime

    async def _prompt() -> str:
        async with asyncio.timeout(10):
            return await _asked(runtime, path, _observation(f"Work item {_ID} is done."))

    assert _HEADER in await _prompt()
    rig.arm(False)
    off = await _prompt()
    assert _HEADER not in off
    rig.arm(True)
    if case == "board-raises":
        runtime.work_item_store = _Raises(RuntimeError("board down"))
    elif case in ("board-silent", "board-fails-late"):
        monkeypatch.setattr(own_trace, "_WORK_READ_SECONDS", 0.05)
        runtime.work_item_store = _Silent() if case == "board-silent" else _FailsLate()
    elif case == "accessor-raises":
        runtime = _NoBlobs(**{k: v for k, v in vars(rig.runtime).items() if k != "attachment_store"})
    elif case == "trace-missing":  # the real store raises FileNotFoundError for it
        runtime.attachment_store = FilesystemAttachmentStore(tmp_path / "empty")
        request.addfinalizer(runtime.attachment_store.close)
    elif case == "trace-no-bytes":
        runtime.attachment_store = _NoBytes()
    else:
        damaged = hashlib.sha256(b"not json").hexdigest()
        await rig.blobs.write(damaged, b"not json", "application/json", origin="crew_trace")
        rig.work(_ID, damaged)

    with caplog.at_level(logging.WARNING, logger=_LOGGER):
        assert await _prompt() == off

    await _left_reads_end(caplog, warned=1)


async def test_a_cancellation_passes_through(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    rig.runtime.work_item_store = _Raises(asyncio.CancelledError())

    with pytest.raises(asyncio.CancelledError):
        await rig.section(f"Work item {_ID} is done.")


@pytest.mark.parametrize("ended_by", ["the-limit", "the-caller"])
async def test_a_turn_does_not_wait_for_a_store_call_that_cannot_be_stopped(
    tmp_path: Path, request: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, ended_by: str,
) -> None:
    """The real store answers a cancellation once its thread has ended; that thread is held here past both turns."""
    from probos.cognitive import own_trace

    caplog.set_level(logging.WARNING, logger=_LOGGER)
    rig = _Light(tmp_path, request)
    ref = await rig.trace(_FETCH)
    rig.work(_ID, ref)

    async def _prompt() -> str:
        return await _asked(rig.runtime, "single", _observation(f"Work item {_ID} is done."))

    rig.arm(False)
    off = await _prompt()
    assert _HEADER not in off
    rig.arm(True)
    entered, release = threading.Event(), threading.Event()
    real_glob = Path.glob

    def _held_glob(path: Path, pattern: str, **kwargs: Any) -> Any:
        if pattern.startswith(ref):
            entered.set()
            release.wait(60)
        return real_glob(path, pattern, **kwargs)

    monkeypatch.setattr(own_trace, "_WORK_READ_SECONDS", 0.05 if ended_by == "the-limit" else 60.0)
    monkeypatch.setattr(Path, "glob", _held_glob)
    try:
        turn = asyncio.create_task(_prompt())
        assert await asyncio.to_thread(entered.wait, 10)  # premise: the read is in the real store's thread
        if ended_by == "the-caller":
            turn.cancel()
        await asyncio.wait({turn}, timeout=10)
        assert turn.done()  # and the thread is still held
        if ended_by == "the-caller":
            assert turn.cancelled()
        else:
            assert turn.result() == off
        assert len(own_trace._LEFT_BEHIND) == 1

        rig.board.asked.clear()
        monkeypatch.setattr(own_trace, "_WORK_READ_SECONDS", 0.05)
        assert await _prompt() == off
        assert rig.board.asked == []  # no second read beside the one left behind
    finally:
        release.set()

    await _left_reads_end(caplog, warned=2 if ended_by == "the-limit" else 1)
    monkeypatch.setattr(own_trace, "_WORK_READ_SECONDS", 60.0)
    assert _HEADER in await _prompt()


# -- T9 to T12 and T15: the chain, its grounding, and the real notice ------------------------


async def test_a_reply_that_cites_the_listed_traces_is_grounded(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    other = "b2c3d4e5f6a1"
    refs = [await rig.cited_trace(*_FETCH), await rig.cited_trace("run_python", {"code": "print(1)"})]
    rig.work(_ID, refs[0])
    rig.work(other, refs[1])
    steps = _Steps("ward_room_reply")
    await _agent(rig.runtime, steps)._execute_chain_with_intent_routing(
        _observation(f"Work items {_ID} and {other} are done."),
    )
    [given] = [context for kind, context in steps.contexts if kind == SubTaskType.COMPOSE]
    reply = f"Trace {refs[0][:12]} shows one fetch and trace {refs[1][:12]} one script."
    assert cited_ids(reply) == (refs[0][:12], refs[1][:12])  # premise: BF-204 counts two ids in this reply

    assert deterministic_rejection(reply, shown_hex_runs(composer_world_text(given, []))) is None

    del given[_KEY]
    assert deterministic_rejection(reply, shown_hex_runs(composer_world_text(given, []))) is not None


@pytest.mark.parametrize("armed", [False, True])
@pytest.mark.parametrize("action", ["ward_room_reply", "silent"])
async def test_no_step_of_the_next_run_gets_an_older_section(
    tmp_path: Path, request: Any, action: str, armed: bool,
) -> None:
    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(_FETCH))
    observation = _observation(f"Work item {_ID} is done.")
    first = _Steps("ward_room_reply")
    await _agent(rig.runtime, first)._execute_chain_with_intent_routing(observation)
    assert [kind for kind, context in first.contexts if _KEY in context] == [SubTaskType.COMPOSE]
    assert _KEY not in observation

    rig.arm(armed)
    observation["context"] = "The relay drifted twice."  # names no work, so a section here would be the older one
    again = _Steps(action)
    await _agent(rig.runtime, again)._execute_chain_with_intent_routing(observation)

    assert [kind for kind, _context in again.contexts][:2] == [SubTaskType.QUERY, SubTaskType.ANALYZE]
    assert [kind for kind, context in again.contexts if _KEY in context] == []
    assert _KEY not in observation


async def test_a_chain_that_fails_leaves_no_section_on_the_observation(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(_FETCH))
    observation = _observation(f"Work item {_ID} is done.")
    steps = _FailsAtCompose("ward_room_reply")

    await _agent(rig.runtime, steps)._execute_chain_with_intent_routing(observation)

    assert _KEY in steps.contexts[-1][1]  # premise: COMPOSE had it when it failed
    assert _KEY not in observation


async def test_a_silent_triage_looks_nothing_up(tmp_path: Path, request: Any) -> None:
    rig = _Light(tmp_path, request)
    rig.work(_ID, await rig.trace(_FETCH))
    await _asked(rig.runtime, "chain", _observation(f"Work item {_ID} is done."))
    assert rig.board.asked == [_ID]  # premise: a turn that replies does look it up
    rig.board.asked.clear()
    steps = _Steps("silent")

    await _agent(rig.runtime, steps)._execute_chain_with_intent_routing(_observation(f"Work item {_ID} is done."))

    assert steps.prompts == [] and rig.board.asked == []


async def test_the_report_in_a_real_notice_gives_the_section(
    tmp_path: Path, request: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.own_trace import own_work_trace_for_prompt

    rig = _Light(tmp_path, request)
    crew = await _crew(tmp_path, monkeypatch)
    ref = await rig.trace(_FETCH)
    item = rig.work(_ID, ref, by=crew.tucker.id)
    thread = await crew.ward_room.create_thread(
        crew.channel.id, "captain", "Relay drift", "Who can read the log?", author_callsign="Captain",
    )
    await crew.ward_room.create_post(
        thread.id, "system", outcome_text(item, "done", mentions="@Bones"), author_callsign="Ship's Computer",
    )
    await crew.ward_room.create_post(
        thread.id, "captain", "Tucker, why did you read that log?", author_callsign="Captain",
    )
    intent = await _notice_to_tucker(crew)

    section = await own_work_trace_for_prompt(
        _agent(rig.runtime, agent_id=crew.tucker.id), {"intent": intent.intent, "context": intent.context},
    )

    assert f'  Work item {_ID}, "Read the log", done (trace {ref[:12]}):' in section
