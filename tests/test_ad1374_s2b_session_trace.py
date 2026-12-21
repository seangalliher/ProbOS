"""AD-1374 S2b (#1929): the trace of a qualification session, kept in the qualification store, and its one line.

Real objects throughout: QualificationHarness and QualificationStore on tmp_path, the real probe sender (_send_probe),
qualification_notice's session_scope, CognitiveAgent._build_user_message and a ChromaDB-backed EpisodicMemory
(tests/test_bf938_ad607_recall_gate.py's _memory), whose counts show that S2b's own path adds no episode. The agent
that answers probes is a recording stand-in whose handle_intent only records: the agent's production turn is outside
these tests (BF-1101's tests read the agentic gate that keeps a probe off the promoted path).
"""

from __future__ import annotations

import ast
import asyncio
import functools
import gc
import json
import logging
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive import qualification as q
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.qualification_tests import _send_probe
from probos.config import QualificationConfig
from probos.types import IntentDescriptor, IntentResult
from tests import test_bf938_ad607_recall_gate as gate

_SRC = Path(__file__).absolute().parents[1] / "src" / "probos"
_QUAL_LOGGER = "probos.cognitive.qualification"
_ASK = "Were you tested recently?"

# The line's wording (a copy: the wording is what this slice decides the agent is shown).
_LINE = (
    "[Harness record, not a memory of duty] On 2026-12-19 UTC the ship's qualification harness sent you test "
    "prompts; its tests that day: dm_a, dm_b (2 in all). The prompts were test material; nothing they described "
    "happened to you, and their content is not delivered here."
)


# --- helpers ------------------------------------------------------------------------------------------------------

class _Agent:
    """Answers each probe it is sent; ``sovereign_id`` is what the registry gives the harness."""

    def __init__(self, agent_id: str = "agent-1", sovereign_id: Any = "sov-1") -> None:
        self.id = agent_id
        self.sovereign_id = sovereign_id
        self.agent_type = "science_analyst"
        self.sessions: list[str | None] = []
        self.probed = asyncio.Event()

    async def handle_intent(self, intent: Any) -> IntentResult:
        state = qn.current_session()
        self.sessions.append(state.session_id if state is not None else None)
        self.probed.set()
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="I have no record of that.")


class _Registry:
    def __init__(self, *agents: _Agent) -> None:
        self._agents = {a.id: a for a in agents}

    def get(self, agent_id: str) -> _Agent | None:
        return self._agents.get(agent_id)


class _RegistryThatFailsLater(_Registry):
    """Gives its agent on the first two lookups (the harness's as the session starts, BF-1101, then the test's) and
    raises on the next (the harness's, as the session ends)."""

    def __init__(self, *agents: _Agent) -> None:
        super().__init__(*agents)
        self.calls = 0

    def get(self, agent_id: str) -> _Agent | None:
        self.calls += 1
        if self.calls > 2:
            raise RuntimeError("registry marker")
        return super().get(agent_id)


class _DmTest:
    """Sends ``count`` probes through ``_send_probe``, then waits on ``hold`` when one is given."""

    tier = 1
    description = "direct-message probes"
    threshold = 0.5

    def __init__(self, name: str = "dm_a", count: int = 1, hold: asyncio.Event | None = None) -> None:
        self.name = name
        self._count = count
        self._hold = hold
        self.seen: list[Any] = []

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        self.seen.append(qn.current_session())
        agent = runtime.registry.get(agent_id)
        for i in range(self._count):
            await _send_probe(agent, f"probe {i} of {self.name}")
        if self._hold is not None:
            await self._hold.wait()
        return TestResult(agent_id=agent_id, test_name=self.name, tier=self.tier, score=1.0, passed=True,
                          timestamp=1.0, duration_ms=1.0)


def _runtime(*agents: _Agent, **extra: Any) -> SimpleNamespace:
    return SimpleNamespace(registry=_Registry(*agents), **extra)


async def _harness(
    tmp_path: Path, tests: list[Any], *, enabled: bool = True, emit: Any = None,
) -> tuple[QualificationHarness, QualificationStore]:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    config = QualificationConfig(session_notice_enabled=enabled)
    harness = QualificationHarness(store=store, emit_event_fn=emit, config=config)
    for test in tests:
        harness.register_test(test)
    return harness, store


def _trace_rows(tmp_path: Path) -> list[tuple[Any, ...]]:
    """The trace table as written, through a second connection, dropped with del and gc as S1's tests do."""
    raw = sqlite3.connect(tmp_path / "qualification_results.db")
    rows = raw.execute(
        "SELECT session_id, agent_id, slot_id, test_names_json, probes_sent, outcome, started_at "
        "FROM qualification_session_trace ORDER BY started_at"
    ).fetchall()
    del raw
    gc.collect()
    return rows


def _at(day: int, hour: int, minute: int = 0) -> float:
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc).timestamp()


def _kept(
    session_id: str, started_at: float, names: list[str], *, agent_id: str = "sov-1", probes: int = 1,
) -> q.SessionTrace:
    """A trace row as the writer would keep it, for a test that writes rows through the store directly."""
    return q.SessionTrace(
        session_id=session_id, agent_id=agent_id, slot_id="agent-1", started_at=started_at,
        ended_at=started_at + 60.0, test_names=tuple(names), probes_sent=probes, outcome=q.SESSION_COMPLETED,
    )


class _TraceTestAgent(CognitiveAgent):
    agent_type = "trace_test"
    _handled_intents = {"direct_message"}
    instructions = "You are a test agent."
    intent_descriptors = [IntentDescriptor(name="direct_message", params={"text": "input"}, description="DM", tier="domain")]


def _dm_agent(runtime: Any, sovereign_id: Any) -> _TraceTestAgent:
    agent = _TraceTestAgent.__new__(_TraceTestAgent)  # S1's _dm_agent (tests/test_ad1374_s1_session_notice.py)
    agent._runtime = runtime
    agent.sovereign_id = sovereign_id
    return agent


async def _prompt(agent: CognitiveAgent, *, probe: bool = False, memories: list[dict[str, Any]] | None = None) -> str:
    params: dict[str, Any] = {"text": _ASK}
    if probe:
        params["_qualification_test"] = True
    observation: dict[str, Any] = {"intent": "direct_message", "params": params}
    if memories is not None:
        observation["recent_memories"] = memories
    return await agent._build_user_message(observation)


def _qual_records(caplog: Any) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == _QUAL_LOGGER]


# --- the seam: a real session to the agent's own prompt -------------------------------------------------------------

async def test_seam_a_session_reaches_the_agents_prompt_as_one_line_and_s2b_adds_no_episode(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest("dm_a"), _DmTest("dm_b")])
    try:
        async with gate._memory(tmp_path, gate._standard()) as em:
            runtime = _runtime(agent, episodic_memory=em, qualification_harness=harness)
            before = (await em.count_for_agent("sov-1"), await em.count_for_agent(gate._AGENT), await em.get_stats())
            await harness.run_all("agent-1", runtime)
            after = (await em.count_for_agent("sov-1"), await em.count_for_agent(gate._AGENT), await em.get_stats())
            memories = [{"input": "the coolant loop held through the watch", "source": "direct", "verified": False}]
            prompt = await _prompt(_dm_agent(runtime, "sov-1"), memories=memories)
    finally:
        await store.stop()
    assert after == before  # S2b's write and read add no episode (the stand-in agent's turn is not the production one)
    [row] = _trace_rows(tmp_path)
    assert row[:6] == (agent.sessions[0], "sov-1", "agent-1", json.dumps(["dm_a", "dm_b"]), 2, q.SESSION_COMPLETED)
    assert set(agent.sessions) == {row[0]}  # both probes in the one session the row names
    line = qn.render_session_trace([(row[6], ("dm_a", "dm_b"))])
    assert prompt.count(qn.TRACE_HEADER) == 1 and line in prompt
    assert prompt.index("=== END SHIP MEMORY ===") < prompt.index(line)  # after the episode list, not in it
    assert "probe 0 of dm_a" not in prompt  # the line names tests, not their prompts


# --- the row: when it is written, and when not ----------------------------------------------------------------------

@pytest.mark.parametrize("entry", ["run_all", "run_tier", "run_test"])
async def test_each_entry_point_keeps_one_row_for_its_session(tmp_path: Path, entry: str) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    runtime = _runtime(agent)
    calls = {
        "run_all": lambda: harness.run_all("agent-1", runtime),
        "run_tier": lambda: harness.run_tier("agent-1", 1, runtime),
        "run_test": lambda: harness.run_test("agent-1", "dm_a", runtime),
    }
    try:
        await calls[entry]()
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert row[:6] == (agent.sessions[0], "sov-1", "agent-1", json.dumps(["dm_a"]), 1, q.SESSION_COMPLETED)


async def test_a_session_ending_in_an_error_keeps_its_row_and_the_error_propagates(tmp_path: Path) -> None:
    def emit(event: str, payload: dict[str, Any]) -> None:
        if event == "qualification_test_complete":
            raise RuntimeError("emitter down")

    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()], emit=emit)
    try:
        with pytest.raises(RuntimeError, match="emitter down"):
            await harness.run_all("agent-1", _runtime(agent))
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_ERROR)


async def test_a_cancelled_session_keeps_its_row_and_the_cancellation_propagates(tmp_path: Path) -> None:
    agent = _Agent()
    hold = asyncio.Event()  # never set: the test waits until it is cancelled
    harness, store = await _harness(tmp_path, [_DmTest(hold=hold)])
    try:
        task = asyncio.create_task(harness.run_all("agent-1", _runtime(agent)))
        await asyncio.wait_for(agent.probed.wait(), timeout=5)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        await store.stop()
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 1, q.SESSION_CANCELLED)


async def test_run_baseline_keeps_no_row(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        results = await harness.run_baseline("agent-1", _runtime(agent))
        history = await store.get_history("agent-1", "dm_a")
    finally:
        await store.stop()
    assert [r.is_baseline for r in results] == [True] and len(history) == 1  # premise: the baseline ran and was saved
    assert agent.sessions == [None]  # premise: no session ran
    assert _trace_rows(tmp_path) == []


async def test_with_the_setting_off_no_row_is_written_and_no_line_is_shown(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()], enabled=False)
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        prompt = await _prompt(_dm_agent(runtime, "sov-1"))
    finally:
        await store.stop()
    assert agent.sessions == [None]  # premise: no session ran
    assert _trace_rows(tmp_path) == [] and qn.TRACE_HEADER not in prompt


async def test_a_session_that_sent_no_probe_keeps_its_row_and_gives_no_line(tmp_path: Path) -> None:
    agent = _Agent()
    test = _DmTest(count=0)
    harness, store = await _harness(tmp_path, [test])
    try:
        await harness.run_all("agent-1", _runtime(agent))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert test.seen[0] is not None  # premise: a session ran
    [row] = _trace_rows(tmp_path)
    assert (row[1], row[4], row[5]) == ("sov-1", 0, q.SESSION_COMPLETED)
    assert line is None


@pytest.mark.parametrize("sovereign_id", ["", None, 7])
async def test_an_agent_without_a_sovereign_id_keeps_no_row(tmp_path: Path, sovereign_id: Any) -> None:
    agent = _Agent(sovereign_id=sovereign_id)
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        await harness.run_all("agent-1", _runtime(agent))
    finally:
        await store.stop()
    assert len(agent.sessions) == 1 and agent.sessions[0] is not None  # premise: a session sent the probe
    assert _trace_rows(tmp_path) == []


async def test_the_crew_collective_keeps_no_row(tmp_path: Path) -> None:
    test = _DmTest(count=0)
    harness, store = await _harness(tmp_path, [test])
    try:
        await harness.run_collective(1, _runtime(_Agent()))
    finally:
        await store.stop()
    assert test.seen[0] is not None and test.seen[0].agent_id == q.CREW_AGENT_ID  # premise: the crew's session ran
    assert _trace_rows(tmp_path) == []


@pytest.mark.parametrize("where", ["save", "registry"])
async def test_a_trace_write_that_raises_is_logged_once_and_the_results_stand(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch, where: str,
) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    runtime = _runtime(agent)
    if where == "save":
        async def save_session(trace: Any) -> None:
            raise RuntimeError("save marker")

        monkeypatch.setattr(store, "save_session", save_session)
    else:
        runtime.registry = _RegistryThatFailsLater(agent)
    try:
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            results = await harness.run_all("agent-1", runtime)
        history = await store.get_history("agent-1", "dm_a")
    finally:
        await store.stop()
    records = _qual_records(caplog)
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "was not saved" in message and "RuntimeError" in message and "marker" not in message
    assert len(results) == 1 and len(history) == 1  # the session's result rows stand
    assert _trace_rows(tmp_path) == []


# --- the line: what it says, whose it is, where it is shown ---------------------------------------------------------

def test_the_line_names_the_newest_utc_day_and_each_test_of_it_once() -> None:
    sessions = [(_at(19, 0, 30), ["dm_a"]), (_at(19, 0, 10), ["dm_b", "dm_a"]), (_at(18, 23, 30), ["older"])]
    assert qn.render_session_trace(sessions) == _LINE
    assert qn.render_session_trace([]) is None
    many = qn.render_session_trace([(_at(19, 1), [f"t{i}" for i in range(14)])])
    assert many is not None and "t10, t11 and 2 more (14 in all)." in many


async def test_the_line_reads_the_newest_rows_of_its_own_agent(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-old", _at(17, 9), ["older"]))
        await store.save_session(_kept("s-new", _at(18, 9), ["newer"]))
        await store.save_session(_kept("s-other", _at(19, 9), ["another agent's"], agent_id="sov-2"))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line == qn.render_session_trace([(_at(18, 9), ("newer",))])


async def test_a_probed_session_behind_more_unprobed_ones_than_any_cap_still_gives_the_line(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-probed", _at(17, 9), ["dm_a"]))
        for i in range(21):  # newer sessions that sent no probe
            await store.save_session(_kept(f"s-quiet-{i}", _at(18, i), ["quiet"], probes=0))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line == qn.render_session_trace([(_at(17, 9), ("dm_a",))])


async def test_every_probed_session_of_the_newest_utc_day_is_counted(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, [])
    try:
        await store.save_session(_kept("s-day-before", _at(18, 23, 30), ["older"]))  # within a day of the newest
        for i in range(21):  # 00:10 to 20:10 UTC on the 19th, one an hour
            await store.save_session(_kept(f"s-{i}", _at(19, i, 10), [f"t{i}"]))
        line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line is not None and "On 2026-12-19 UTC" in line and "(21 in all)." in line
    assert "older" not in line  # read in the window, left out by the day rule


async def test_a_successor_in_the_same_slot_with_a_new_sovereign_id_sees_no_line(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        own = await _prompt(_dm_agent(runtime, "sov-1"))
        successor = await _prompt(_dm_agent(runtime, "sov-2"))
        unnamed = await _prompt(_dm_agent(runtime, ""))
    finally:
        await store.stop()
    assert own.count(qn.TRACE_HEADER) == 1  # premise: the agent that was sent the probes sees it
    assert qn.TRACE_HEADER not in successor and qn.TRACE_HEADER not in unnamed


async def test_a_probe_prompt_never_carries_the_line(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        runtime = _runtime(agent, qualification_harness=harness)
        await harness.run_all("agent-1", runtime)
        dm = _dm_agent(runtime, "sov-1")
        plain = await _prompt(dm)
        probe = await _prompt(dm, probe=True)
    finally:
        await store.stop()
    assert qn.TRACE_HEADER in plain  # premise: a row is kept and shown to a direct message
    assert qn.TRACE_HEADER not in probe


@pytest.mark.parametrize("where", ["read", "render"])
async def test_a_trace_read_or_rendering_that_raises_gives_no_line_and_one_warning(
    tmp_path: Path, caplog: Any, monkeypatch: pytest.MonkeyPatch, where: str,
) -> None:
    async def recent_probed_sessions(agent_id: str) -> list[Any]:
        raise RuntimeError("read marker")

    harness, store = await _harness(tmp_path, [])
    try:
        if where == "read":
            monkeypatch.setattr(store, "recent_probed_sessions", recent_probed_sessions)
        else:  # a start time no calendar day holds, written past the writer (which stamps time.time())
            await store.save_session(_kept("s-far", 1e20, ["dm_a"]))
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            line = await q.session_trace_line(harness, "sov-1")
    finally:
        await store.stop()
    assert line is None
    records = _qual_records(caplog)
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "sov-1" in message and "read marker" not in message
    assert where == "render" or "RuntimeError" in message


@pytest.mark.parametrize("sovereign_id", ["", None, 7])
async def test_the_line_needs_a_harness_and_a_sovereign_id(
    tmp_path: Path, caplog: Any, sovereign_id: Any,
) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, [_DmTest()])
    try:
        await harness.run_all("agent-1", _runtime(agent))
        with caplog.at_level(logging.WARNING, logger=_QUAL_LOGGER):
            kept = await q.session_trace_line(harness, "sov-1")
            by_double = await q.session_trace_line(MagicMock(), "sov-1")
            by_id = await q.session_trace_line(harness, sovereign_id)
    finally:
        await store.stop()
    assert kept is not None  # premise: a row is kept for sov-1
    assert by_double is None and by_id is None
    assert _qual_records(caplog) == []


# --- the guard: the table's readers and writers ---------------------------------------------------------------------

# Each production caller of the read, with its reason (the BF-984 _EXEMPT pattern). A new caller fails here until it is
# listed with a reason a review accepts.
_READERS: dict[tuple[str, str], str] = {
    ("cognitive/qualification.py", "session_trace_line"): "the agent's own harness line, outside the episode list",
}
_LINE_CALLERS: dict[tuple[str, str], str] = {
    ("cognitive/cognitive_agent.py", "CognitiveAgent._build_user_message"): "the direct-message prompt, never a probe's",
}


class _Uses(ast.NodeVisitor):
    """Per qualified scope ("" for the module): ``refs`` counts each name, attribute or import equal to ``text`` and
    each string equal to it (a getattr target), so an alias is counted where it is taken; ``sql`` counts each other
    string holding ``text`` by (scope, its first word), so a second statement in a listed scope is counted too."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.scope: list[str] = []
        self.refs: Counter[str] = Counter()
        self.sql: Counter[tuple[str, str]] = Counter()

    def _scoped(self, node: ast.AST, name: str) -> None:
        self.scope.append(name)
        self.generic_visit(node)
        self.scope.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scoped(node, node.name)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._scoped(node, node.name)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._scoped(node, node.name)

    def visit_Name(self, node: ast.Name) -> None:
        if node.id == self.text:
            self.refs[".".join(self.scope)] += 1

    def visit_Attribute(self, node: ast.Attribute) -> None:
        if node.attr == self.text:
            self.refs[".".join(self.scope)] += 1
        self.generic_visit(node)

    def visit_alias(self, node: ast.alias) -> None:
        if node.name == self.text:
            self.refs[".".join(self.scope)] += 1

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and node.value == self.text:
            self.refs[".".join(self.scope)] += 1
        elif isinstance(node.value, str) and self.text in node.value:
            self.sql[(".".join(self.scope), node.value.split()[0].upper())] += 1


@functools.lru_cache(maxsize=1)
def _sources() -> tuple[tuple[str, str], ...]:
    return tuple(
        (path.relative_to(_SRC).as_posix(), path.read_text(encoding="utf-8")) for path in sorted(_SRC.rglob("*.py"))
    )


def _uses(text: str) -> dict[str, _Uses]:
    """Each production file (path under src/probos) whose text holds ``text``, with its ``_Uses``."""
    found: dict[str, _Uses] = {}
    for path, source in _sources():
        if text in source:
            visitor = _Uses(text)
            visitor.visit(ast.parse(source))
            found[path] = visitor
    return found


def _references(text: str) -> dict[tuple[str, str], int]:
    return {(path, scope): n for path, visitor in _uses(text).items() for scope, n in visitor.refs.items()}


def test_the_trace_has_one_production_reader_and_one_writer() -> None:
    assert _references("recent_probed_sessions") == dict.fromkeys(_READERS, 1)
    assert _references("session_trace_line") == dict.fromkeys(_LINE_CALLERS, 2)  # the import at use, then the call
    assert _references("save_session") == {("cognitive/qualification.py", "_save_session_trace"): 1}
    assert _references("_save_session_trace") == {("cognitive/qualification.py", "QualificationHarness._session"): 1}
    assert all(reason.strip() for reason in (*_READERS.values(), *_LINE_CALLERS.values()))


def test_only_the_store_names_the_trace_table() -> None:
    uses = _uses("qualification_session_trace")
    assert set(uses) == {"cognitive/qualification.py", "cognitive/storage_declarations.py"}
    assert uses["cognitive/qualification.py"].sql == Counter({
        ("", "CREATE"): 1,  # _SCHEMA, one string
        ("QualificationStore.save_session", "INSERT"): 1,
        ("QualificationStore.recent_probed_sessions", "SELECT"): 1,
    })
