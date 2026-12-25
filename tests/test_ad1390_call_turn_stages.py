"""AD-1390 S0 (#1966): one log line per Captain DM says which stage of the turn took the time.

The turn runs through ``handle_intent`` of a real ``CognitiveAgent`` with the runtime and the scripted model of
``test_ad1357_context_manifest.py``; the Oracle is the real service over a real records store. Clock and lateness are
scripted where a number is compared, so nothing here depends on how fast the host is. Names the change adds are
imported inside the tests, so the file collects on the base.
"""

from __future__ import annotations

import asyncio
import contextvars
import hashlib
import logging
import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import cognitive_agent as agent_module
from probos.cognitive import oracle_service as oracle_module
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.security.pii_redaction import PIIRedactor
from probos.types import Episode, IntentMessage
from probos.utils import loop_stall
from probos.utils.loop_stall import LoopStallSampler
from tests import test_ad1165_turn_promotion as promotion
from tests.test_ad1357_context_manifest import (
    AGENT_ID, GAME_QUERY, _agent, _Episodic, _OneReply, _records_oracle, _runtime,
)

_HEAD = "AD-1390: dm stages"
_LINE = re.compile(_HEAD + r" intent=(\S+) agent=(\S+) total_ms=(\d+) late_ms=(\S+) stages=(.+)")
_INTENT_ID = "ad1390feedbeef"
_GUARD_S = 30.0
_BEFORE_THE_ORACLE = ["anchor", "strategy", "count", "weighted"]
_AFTER_THE_ORACLE = [
    "framing", "event_log", "probe", "transcript", "pre_assembly", "assembly", "system_prompt", "model", "after",
]


@pytest.fixture
def bf932_live_loop_stall_sampler() -> None:
    """Asks tests/conftest.py to leave the real sampler in place for the test that requests this."""
    return None


class _Log:
    """A logger that keeps the INFO lines."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def info(self, message: str, *args: object) -> None:
        self.lines.append(message % args)


def _crew(*, oracle: Any = None, trust: float | None = 0.95) -> CognitiveAgent:
    """A crew agent with two episodes; ``kept`` gets the observation's keys at the end of each turn."""
    attributes: dict[str, Any] = {"episodic_memory": _Episodic([
        Episode(id="ep-own-direct-0001", timestamp=1.0, user_input="The Captain and I ran the warp drill."),
        Episode(id="ep-own-reflection-02", timestamp=2.0, user_input="I keep thinking about our games."),
    ])}
    if trust is not None:
        attributes["trust_network"] = SimpleNamespace(get_score=lambda _agent_id: trust)
    if oracle is not None:
        attributes["_oracle_service"] = oracle
    agent = _agent(_runtime(**attributes), _OneReply("Good game, Captain."))
    kept: list[list[str]] = []

    async def _keep(_intent: Any, observation: dict[str, Any], _report: Any) -> None:
        kept.append(sorted(observation))

    agent._store_action_episode = _keep  # type: ignore[method-assign]
    agent.kept = kept  # type: ignore[attr-defined]
    return agent


async def _dm(agent: CognitiveAgent, sender: str = "hxi_profile", intent_id: str = _INTENT_ID) -> Any:
    return await agent.handle_intent(IntentMessage(
        intent="direct_message", id=intent_id, target_agent_id=AGENT_ID,
        params={"text": GAME_QUERY, "captain_message": GAME_QUERY, "from": sender},
    ))


def _stage_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith(_HEAD)]


def _parsed(line: str) -> tuple[re.Match[str], dict[str, tuple[int, str]]]:
    match = _LINE.fullmatch(line)
    assert match is not None, line
    stages: dict[str, tuple[int, str]] = {}
    for part in match[5].split(" "):
        name, values = part.split("=")
        spent, late = values.split("/")
        stages[name] = (int(spent), late)
    return match, stages


async def _until(predicate: Callable[[], bool]) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + _GUARD_S
    while not predicate():
        assert loop.time() < deadline, "guard: the awaited condition never held"
        await asyncio.sleep(0.01)


async def test_a_captain_dm_writes_one_line_with_its_stages_in_order(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    result = await _dm(_crew(oracle=await _records_oracle(tmp_path)))
    assert result.success is True  # premise: the turn ran to its end
    [line] = _stage_lines(caplog)
    match, stages = _parsed(line)
    assert (match[1], match[2]) == (_INTENT_ID[:8], AGENT_ID[:12])
    assert list(stages) == [
        *_BEFORE_THE_ORACLE,
        "oracle_records", "oracle_semantic", "oracle_graph", "oracle_health", "oracle_expand",
        *_AFTER_THE_ORACLE,
    ]
    # Consecutive laps: the parts add up to the total, but for the rounding of each printed number.
    assert abs(int(match[3]) - sum(spent for spent, _late in stages.values())) <= len(stages) / 2 + 1
    assert match[4] == "-" and {late for _spent, late in stages.values()} == {"-"}  # no sampler runs in this test
    assert PIIRedactor.redact_all(line) == line


def test_the_stages_leave_no_gap_and_a_repeated_name_adds_up() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    now, late, log = [10.0], [0.0], _Log()
    begin_stages("intent-abcdef", lambda: late[0], lambda: now[0])
    for at, loop_late, name in ((10.1, 0.0, "anchor"), (10.3, 150.0, "count"), (10.35, 150.0, "anchor")):
        now[0], late[0] = at, loop_late
        mark_stage(name, "intent-abcdef")
    now[0] = 10.4
    assert write_stages(log, "intent-abcdef", "agent-0123456789") is True  # type: ignore[arg-type]
    assert log.lines == [
        "AD-1390: dm stages intent=intent-a agent=agent-012345 total_ms=400 late_ms=150 "
        "stages=anchor=150/0 count=200/150 after=50/0"
    ]


def test_only_the_turns_own_marks_count() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    now, log = [10.0], _Log()
    begin_stages("turn-1", lambda: 0.0, lambda: now[0])
    now[0] = 11.0
    mark_stage("other", "turn-2")  # another agent's turn that runs inside this one
    now[0] = 12.0
    mark_stage("oracle_graph")  # a shared service, during recall
    now[0] = 13.0
    mark_stage("transcript", "turn-1", ends_recall=True)
    now[0] = 14.0
    mark_stage("oracle_graph")  # the same service after recall: a tool the model called
    now[0] = 15.0
    mark_stage("assembly", "turn-1")
    background = contextvars.copy_context()  # what a task started by the turn holds
    assert write_stages(log, "turn-2", "agent-0") is False  # type: ignore[arg-type]
    assert write_stages(log, "turn-1", "agent-0") is True  # type: ignore[arg-type]
    background.run(mark_stage, "late", "turn-1")
    assert background.run(write_stages, log, "turn-1", "agent-0") is False
    assert log.lines == [
        "AD-1390: dm stages intent=turn-1 agent=agent-0 total_ms=5000 late_ms=0 "
        "stages=oracle_graph=2000/0 transcript=1000/0 assembly=2000/0 after=0/0"
    ]


async def test_the_loops_lateness_counts_a_late_beat_once(bf932_live_loop_stall_sampler: None) -> None:
    assert loop_stall.loop_late_ms() is None  # no heartbeat runs
    now = [100.0]
    sampler = LoopStallSampler(threshold_s=0.2, clock=lambda: now[0])  # one tick is 0.05
    task = asyncio.create_task(sampler.run())
    try:
        await _until(lambda: loop_stall.loop_late_ms() is not None)
        now[0] = 100.03
        assert loop_stall.loop_late_ms() == pytest.approx(0.0, abs=1e-6)  # not due yet
        now[0] = 100.45
        assert loop_stall.loop_late_ms() == pytest.approx(400.0)  # overdue, before the beat
        await _until(lambda: sampler._last_beat == 100.45)
        assert loop_stall.loop_late_ms() == pytest.approx(400.0)  # the same stall after its beat, not twice
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    assert loop_stall.loop_late_ms() is None


async def test_the_line_carries_the_lateness_of_each_stage(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    readings: list[float] = []

    def _late() -> float:
        readings.append(10.0 * len(readings))
        return readings[-1]

    monkeypatch.setattr(agent_module, "loop_late_ms", _late, raising=False)
    await _dm(_crew())
    [line] = _stage_lines(caplog)
    match, stages = _parsed(line)
    assert int(match[4]) == readings[-1] - readings[0]
    assert all(int(late) > 0 for _spent, late in stages.values())


@pytest.mark.parametrize("sender", ["captain", "crew_member"])
async def test_a_dm_from_another_sender_writes_no_stage_line(sender: str, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    result = await _dm(_crew(), sender)
    assert result.success is True
    assert _stage_lines(caplog) == []


async def test_a_failing_log_handler_does_not_fail_the_turn(monkeypatch: pytest.MonkeyPatch) -> None:
    real = agent_module.logger

    class _Failing:
        """The agent's logger, except that INFO raises for the stage line and DEBUG for the helper's note of it."""

        def __init__(self) -> None:
            self.failed = {"info": 0, "debug": 0}

        def __getattr__(self, name: str) -> Any:
            return getattr(real, name)

        def info(self, message: Any, *args: Any, **kwargs: Any) -> None:
            if str(message).startswith(_HEAD):
                self.failed["info"] += 1
                raise RuntimeError("handler failed")
            real.info(message, *args, **kwargs)

        def debug(self, message: Any, *args: Any, **kwargs: Any) -> None:
            if str(message).startswith("BF-930:"):
                self.failed["debug"] += 1
                raise RuntimeError("handler failed")
            real.debug(message, *args, **kwargs)

    failing = _Failing()
    monkeypatch.setattr(agent_module, "logger", failing)
    result = await _dm(_crew())
    assert (result.success, result.result) == (True, "Good game, Captain.")
    assert failing.failed == {"info": 1, "debug": 1}


async def test_tool_setup_ends_at_the_first_run_start(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.utils.step_timing import begin_stages, write_stages

    now, log = [10.0], _Log()

    class _TwoPasses(promotion._FastExecutor):
        async def run(self, **kwargs: Any) -> Any:
            now[0] = 11.0
            kwargs["on_run_started"]("a" * 32)
            now[0] = 13.0
            kwargs["on_run_started"]("b" * 32)
            return await super().run(**kwargs)

    monkeypatch.setattr("probos.cognitive.agentic_dispatch.WorkItemAgenticExecutor", _TwoPasses)
    runtime = promotion._dm_runtime(
        budget=0.0, work_items=promotion._FakeWorkItemStore(), threads=promotion._FakeThreadStore(),
    )
    runtime.event_log = object()  # the run-start hook is passed only when the vessel has an event log
    begin_stages("turn-1", lambda: 0.0, lambda: now[0])
    text = await CognitiveAgent._maybe_run_conversational_agentic(
        promotion._agent(runtime),
        {
            "intent": "direct_message", "intent_id": "turn-1", "thread_id": "threadone",
            "params": {"captain_message": "type Hello World into my document"},
        },
        system_prompt="You are Ezri.", user_message="a very long assembled prompt",
    )
    assert text  # premise: the tool loop answered
    now[0] = 14.0
    assert write_stages(log, "turn-1", "agentezri") is True  # type: ignore[arg-type]
    assert log.lines == [
        "AD-1390: dm stages intent=turn-1 agent=agentezri total_ms=4000 late_ms=0 "
        "stages=tool_setup=1000/0 after=3000/0"
    ]


async def _what_the_turn_used(sender: str) -> tuple[list[str], str]:
    """The observation's keys and the sha256 of the prompts of one turn of a fresh agent."""
    agent = _crew()
    result = await _dm(agent, sender)
    assert result.success is True
    [request] = agent._llm_client.requests
    [keys] = agent.kept  # type: ignore[attr-defined]
    assert GAME_QUERY in request.prompt and "warp drill" in request.prompt  # premise: the turn's own text is in it
    return keys, hashlib.sha256(f"{request.system_prompt}\0{request.prompt}".encode()).hexdigest()


async def test_the_measured_turn_shows_the_model_the_same_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(agent_module, "new_cycle_id", lambda: "0123456789ab")
    monkeypatch.setattr(agent_module, "format_duration", lambda _seconds: "long")  # a memory's age turns over each hour
    measured = await _what_the_turn_used("hxi_profile")
    for module in (agent_module, oracle_module):
        for name in ("begin_stages", "mark_stage", "write_stages"):
            monkeypatch.setattr(module, name, lambda *_args, **_kwargs: None, raising=False)
    assert await _what_the_turn_used("hxi_profile") == measured


async def test_the_measured_turn_adds_no_observation_key() -> None:
    measured, _digest = await _what_the_turn_used("hxi_profile")
    unmeasured, _digest = await _what_the_turn_used("captain")
    assert measured == unmeasured


async def test_a_turn_whose_lookup_is_the_graph_only_names_that_tier(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    await _dm(_crew(oracle=await _records_oracle(tmp_path), trust=None))  # no trust: BF-265's graph-only lookup
    [line] = _stage_lines(caplog)
    _match, stages = _parsed(line)
    assert list(stages) == [*_BEFORE_THE_ORACLE, "oracle_graph", "oracle_expand", *_AFTER_THE_ORACLE]


@pytest.mark.parametrize("where", ["begin", "lap", "write"])
async def test_a_failing_lateness_reading_does_not_fail_the_turn(
    where: str, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    caplog.set_level(logging.DEBUG, logger="probos.utils.step_timing")
    readings = 0
    fails_from: int | None = None

    def _late() -> float:
        nonlocal readings
        readings += 1
        if fails_from is not None and readings >= fails_from:
            raise RuntimeError("no lateness")
        return 0.0

    monkeypatch.setattr(agent_module, "loop_late_ms", _late, raising=False)
    await _dm(_crew())
    assert len(_stage_lines(caplog)) == 1  # premise: undisturbed, the turn writes its line
    # The turn's first reading, the one at its last mark (the model has answered by then), or the one of its line.
    first_failure = fails_from = {"begin": 1, "lap": readings - 1, "write": readings}[where]
    readings = 0
    caplog.clear()
    agent = _crew()
    result = await _dm(agent)
    assert (result.success, result.result) == (True, "Good game, Captain.")
    assert len(agent._llm_client.requests) == 1
    assert readings == first_failure  # nothing is read after the failure
    notes = [record.levelno for record in caplog.records if record.getMessage().startswith("AD-1390:")]
    assert notes == [logging.DEBUG]  # one note, and no stage line


@pytest.mark.parametrize("sender", ["hxi_profile", "crew_member"], ids=["captain", "crew"])
async def test_a_turn_inside_a_turns_recall_leaves_its_stages_alone(
    sender: str, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.cognitive.cognitive_agent")
    await _dm(_crew())
    [alone] = _stage_lines(caplog)
    caplog.clear()
    inner, outer = _crew(oracle=await _records_oracle(tmp_path)), _crew()  # only the inner agent has an Oracle
    memory = outer._runtime.episodic_memory
    real_count = memory.count_for_agent
    nested: list[Any] = []

    async def _count(agent_id: str) -> int:
        if not nested:
            nested.append(await _dm(inner, sender, "inner0feedbeef"))
        return await real_count(agent_id)

    memory.count_for_agent = _count
    result = await _dm(outer)
    assert result.success is True and [turn.success for turn in nested] == [True]  # premise: both turns ran
    parsed = [_parsed(line) for line in _stage_lines(caplog)]
    measured = ["inner0fe", _INTENT_ID[:8]] if sender == "hxi_profile" else [_INTENT_ID[:8]]
    assert [match[1] for match, _stages in parsed] == measured
    assert list(parsed[-1][1]) == list(_parsed(alone)[1])


def test_a_cancellation_passes_through_the_stage_functions() -> None:
    from probos.utils.step_timing import begin_stages, mark_stage, write_stages

    cancelled, log = [True], _Log()

    def _late() -> float:
        if cancelled[0]:
            raise asyncio.CancelledError
        return 0.0

    with pytest.raises(asyncio.CancelledError):
        begin_stages("turn-1", _late)
    cancelled[0] = False
    begin_stages("turn-1", _late)
    cancelled[0] = True
    with pytest.raises(asyncio.CancelledError):
        mark_stage("anchor", "turn-1")
    with pytest.raises(asyncio.CancelledError):
        write_stages(log, "turn-1", "agent-0")  # type: ignore[arg-type]
    assert log.lines == []
