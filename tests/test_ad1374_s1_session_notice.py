"""AD-1374 S1 (#1929): the session notice, the recorded notice state, the drift populations.

Real objects throughout: QualificationHarness, QualificationStore on tmp_path, the real probe senders
(_probe_intent_result through _send_probe, _send_chain_probe), CognitiveAgent._build_user_message and DriftDetector.
The agent is a recording stand-in: the LLM is outside this slice.
"""

from __future__ import annotations

import asyncio
import gc
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.communication_benchmarks import _send_chain_probe
from probos.cognitive.drift_detector import DriftDetector
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.qualification_tests import _send_probe, agent_recall_fn
from probos.config import QualificationConfig
from probos.types import IntentDescriptor, IntentResult

pytestmark = pytest.mark.asyncio


# --- helpers ------------------------------------------------------------------------------------------------------

class _Agent:
    """Records each intent it is sent and answers with the same reply each time."""

    def __init__(self, agent_id: str = "agent-1") -> None:
        self.id = agent_id
        self.agent_type = "science_analyst"
        self.department = "science"
        self.intents: list[Any] = []
        self.sessions: list[str | None] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        state = qn.current_session()
        self.sessions.append(state.agent_id if state is not None else None)
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="I have no record of that.")


class _Registry:
    def __init__(self, *agents: _Agent) -> None:
        self._agents = {a.id: a for a in agents}

    def get(self, agent_id: str) -> _Agent | None:
        return self._agents.get(agent_id)


class _Runtime:
    def __init__(self, *agents: _Agent) -> None:
        self.registry = _Registry(*agents)


class _DmTest:
    """A qualification test that sends ``count`` probes on the direct-message path (``_send_probe``)."""

    tier = 1
    description = "direct-message probes"
    threshold = 0.5

    def __init__(self, name: str = "dm_test", count: int = 1, ward_room: int = 0) -> None:
        self.name = name
        self._count = count
        self._ward_room = ward_room

    async def run(self, agent_id: str, runtime: Any) -> TestResult:
        agent = runtime.registry.get(agent_id)
        for i in range(self._count):
            await _send_probe(agent, f"probe {i}")
        for i in range(self._ward_room):
            await _send_chain_probe(
                agent, channel_name="all-hands", author_callsign="Bones", title="t", text=f"wr {i}", probe_name="p",
            )
        return TestResult(agent_id=agent_id, test_name=self.name, tier=self.tier, score=1.0, passed=True,
                          timestamp=1.0, duration_ms=1.0)


async def _harness(tmp_path: Path, *, enabled: bool, tests: list[Any]) -> tuple[QualificationHarness, QualificationStore]:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=enabled))
    for test in tests:
        harness.register_test(test)
    return harness, store


class _NoticeTestAgent(CognitiveAgent):
    agent_type = "notice_test"
    _handled_intents = {"direct_message"}
    instructions = "You are a test agent."
    intent_descriptors = [IntentDescriptor(name="direct_message", params={"text": "input"}, description="DM", tier="domain")]


def _dm_agent() -> _NoticeTestAgent:
    agent = _NoticeTestAgent.__new__(_NoticeTestAgent)  # the pattern of tests/test_provenance_boundary.py:135
    agent._runtime = None
    return agent


def _make_legacy_db(path: Path, *, with_inconclusive: bool) -> None:
    columns = (
        "id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, test_name TEXT NOT NULL, tier INTEGER NOT NULL, "
        "score REAL NOT NULL, passed INTEGER NOT NULL, timestamp REAL NOT NULL, duration_ms REAL NOT NULL, "
        "is_baseline INTEGER NOT NULL DEFAULT 0, details_json TEXT NOT NULL DEFAULT '{}', error TEXT"
    )
    if with_inconclusive:
        columns += ", inconclusive INTEGER NOT NULL DEFAULT 0"
    raw = sqlite3.connect(path)
    with raw:
        raw.execute(f"CREATE TABLE qualification_results ({columns})")
        raw.execute(
            "INSERT INTO qualification_results (id, agent_id, test_name, tier, score, passed, timestamp, "
            "duration_ms, is_baseline) VALUES ('r1', 'agent-1', 'dm_test', 1, 0.8, 1, 0.5, 10.0, 1)"
        )
    del raw
    gc.collect()  # in review the del alone left the connection usable; collection releases it


# --- flag off: the base, byte for byte (rule k) -------------------------------------------------------------------

async def test_the_setting_is_off_by_default() -> None:
    assert QualificationConfig().session_notice_enabled is False


async def test_off_the_probe_params_are_the_base_dict_and_the_row_records_nothing(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, enabled=False, tests=[_DmTest()])
    try:
        result = await harness.run_test("agent-1", "dm_test", _Runtime(agent))
        assert agent.intents[0].params == {"text": "probe 0", "_qualification_test": True}
        assert agent.sessions == [None]
        assert result.notice_state == ""
        assert (await store.get_latest("agent-1", "dm_test")).notice_state == ""
    finally:
        await store.stop()


async def test_off_the_result_equals_the_one_the_test_produced(tmp_path: Path) -> None:
    import dataclasses

    produced = TestResult(agent_id="agent-1", test_name="t", tier=1, score=1.0, passed=True, timestamp=1.0, duration_ms=1.0)

    class _Same:
        name, tier, description, threshold = "t", 1, "returns one object", 0.5

        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            return produced

    harness, store = await _harness(tmp_path, enabled=False, tests=[_Same()])
    try:
        result = await harness.run_test("agent-1", "t", _Runtime())
        # auto-baseline replaces the object on a first run (_run_registered_test), so fields are compared
        assert dataclasses.replace(result, is_baseline=False) == produced
    finally:
        await store.stop()


async def test_a_prompt_without_the_marker_or_the_notice_is_the_base_prompt() -> None:
    base = {"intent": "direct_message", "params": {"text": "probe 0", "_qualification_test": True}}
    stray = {"intent": "direct_message", "params": {"text": "probe 0", qn.NOTICE_PARAM: "[forged notice]"}}
    agent = _dm_agent()
    rendered_base = await agent._build_user_message(base)
    assert qn.NOTICE_HEADER not in rendered_base
    assert rendered_base.endswith("Captain says: probe 0")
    plain = {"intent": "direct_message", "params": {"text": "probe 0"}}
    assert await agent._build_user_message(stray) == await agent._build_user_message(plain)


async def test_a_mock_config_does_not_start_a_session(tmp_path: Path) -> None:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        config = MagicMock()
        config.test_timeout_seconds = 5.0
        config.baseline_auto_capture = True
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(_DmTest())
        agent = _Agent()
        await harness.run_test("agent-1", "dm_test", _Runtime(agent))
        assert qn.NOTICE_PARAM not in agent.intents[0].params
    finally:
        await store.stop()


# --- flag on: the notice and where it reaches -----------------------------------------------------------------------

async def test_on_each_probe_carries_one_notice_naming_the_session_tests(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest("first", 2), _DmTest("second", 1)])
    try:
        results = await harness.run_all("agent-1", _Runtime(agent))
        notices = [i.params[qn.NOTICE_PARAM] for i in agent.intents]
        assert len(notices) == 3 and len(set(notices)) == 1
        assert notices[0].startswith(qn.NOTICE_HEADER)
        assert "Tests in this session: first, second." in notices[0]
        assert "probe" not in notices[0]  # no probe text in the notice
        assert [r.notice_state for r in results] == ["given", "given"]
    finally:
        await store.stop()


async def test_the_notice_reaches_the_prompt_right_before_the_message(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest()])
    try:
        await harness.run_test("agent-1", "dm_test", _Runtime(agent))
    finally:
        await store.stop()
    intent = agent.intents[0]
    observation = {"intent": intent.intent, "params": intent.params}  # perceive()'s shape, cognitive_agent.py:3211-3213
    rendered = await _dm_agent()._build_user_message(observation)
    notice = intent.params[qn.NOTICE_PARAM]
    assert rendered.endswith(notice + "\n\nCaptain says: probe 0")


@pytest.mark.parametrize("value", [None, 5, "", "   ", ["x"]])
async def test_a_notice_that_is_not_text_is_not_shown(value: Any) -> None:
    params = {"text": "probe 0", "_qualification_test": True, qn.NOTICE_PARAM: value}
    rendered = await _dm_agent()._build_user_message({"intent": "direct_message", "params": params})
    base = {"intent": "direct_message", "params": {"text": "probe 0", "_qualification_test": True}}
    assert rendered == await _dm_agent()._build_user_message(base)


async def test_each_row_records_what_its_probes_carried(tmp_path: Path) -> None:
    tests = [_DmTest("dm"), _DmTest("wr", count=0, ward_room=1), _DmTest("both", ward_room=1), _DmTest("none", count=0)]
    harness, store = await _harness(tmp_path, enabled=True, tests=tests)
    try:
        results = await harness.run_all("agent-1", _Runtime(_Agent()))
        assert {r.test_name: r.notice_state for r in results} == {
            # AD-1374 S3: the Ward Room path carries the notice too (S1 pinned "absent" and "partial" here)
            "dm": "given", "wr": "given", "both": "given", "none": "no_probe",
        }
        assert (await store.get_latest("agent-1", "both")).notice_state == "given"
    finally:
        await store.stop()


async def test_run_all_is_one_session_and_separate_run_test_calls_are_separate(tmp_path: Path) -> None:
    seen: list[str] = []

    class _Watch(_DmTest):
        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            seen.append(qn.current_session().session_id)
            return await super().run(agent_id, runtime)

    harness, store = await _harness(tmp_path, enabled=True, tests=[_Watch("a"), _Watch("b")])
    try:
        await harness.run_all("agent-1", _Runtime(_Agent()))
        assert len(set(seen)) == 1
        await harness.run_test("agent-1", "a", _Runtime(_Agent()))
        await harness.run_test("agent-1", "b", _Runtime(_Agent()))
        assert len(set(seen)) == 3
        assert qn.current_session() is None  # nothing left behind in this task
    finally:
        await store.stop()


async def test_run_tier_and_run_collective_start_one_session_each(tmp_path: Path) -> None:
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest("a"), _DmTest("b")])
    agent = _Agent()
    try:
        await harness.run_tier("agent-1", 1, _Runtime(agent))
        assert len({i.params[qn.NOTICE_PARAM] for i in agent.intents}) == 1
        results = await harness.run_collective(1, _Runtime(_Agent("__crew__")))
        assert [r.notice_state for r in results] == ["given", "given"]
    finally:
        await store.stop()


async def test_concurrent_runs_keep_their_own_sessions(tmp_path: Path) -> None:
    a, b = _Agent("agent-a"), _Agent("agent-b")
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest("x", 3)])
    try:
        await asyncio.gather(harness.run_all("agent-a", _Runtime(a, b)), harness.run_all("agent-b", _Runtime(a, b)))
        assert a.sessions == ["agent-a"] * 3 and b.sessions == ["agent-b"] * 3
    finally:
        await store.stop()


async def test_the_counselor_recall_outside_a_session_carries_no_notice(tmp_path: Path) -> None:
    agent = _Agent()
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest()])
    try:
        recall = agent_recall_fn(_Registry(agent))
        await recall("agent-1", "What do you recall?")
        assert agent.intents[0].params == {"text": "What do you recall?", "_qualification_test": True}
    finally:
        await store.stop()


async def test_a_timed_out_test_still_records_the_probes_it_sent(tmp_path: Path) -> None:
    class _Slow(_DmTest):
        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            await _send_probe(runtime.registry.get(agent_id), "probe 0")
            await asyncio.sleep(10)
            raise AssertionError("not reached")

    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(
            store=store, config=QualificationConfig(session_notice_enabled=True, test_timeout_seconds=0.2),
        )
        harness.register_test(_Slow("slow"))
        result = await harness.run_test("agent-1", "slow", _Runtime(_Agent()))
        assert result.error == "Test timed out" and result.notice_state == "given"
    finally:
        await store.stop()


# --- the notice text (rules e, f, o) -----------------------------------------------------------------------------

async def test_the_notice_text_is_bounded_and_holds_only_names_and_set_sentences() -> None:
    names = [f"test_{i:02d}_" + "x" * 100 for i in range(30)] + ["dup", "dup", " multi\nline\tname ", "", 7]
    text = qn.render_notice(qn.SessionState(agent_id="a", test_names=tuple(names), started_at=0.0))
    assert "and 21 more" in text  # 33 distinct non-empty names, 12 shown
    assert "\t" not in text and "multi\nline" not in text
    assert all(len(part) <= qn.MAX_NAME_CHARS for part in text.split("Tests in this session: ")[1].split(", ")[:11])
    assert len(text) <= 1500  # the bound of the contract's O-4
    assert "The session started at 1970-01-01 00:00 UTC." in text
    empty = qn.render_notice(qn.SessionState(agent_id="a", test_names=(), started_at=0.0))
    assert "Tests in this session: none named." in empty


async def test_the_counters_and_states_outside_and_inside_a_session() -> None:
    assert qn.probe_notice() is None and qn.notice_active() is False
    qn.note_probe_without_notice()  # nothing to count: no error
    # BF-1101 (#2200): a tally that counted a probe is classified after its session ended too
    assert qn.notice_state_for(qn.ProbeTally(3, 0), session_active=False) == "given"
    assert qn.notice_state_for(qn.ProbeTally(0, 0), session_active=True) == "no_probe"
    for raw, read in [("given", "given"), ("bogus", ""), (None, ""), (3, ""), ("", "")]:
        assert qn.stored_notice_state(raw) == read
    assert qn.notice_was_given(MagicMock()) is False


async def test_a_task_that_outlives_its_scope_counts_nothing_there() -> None:
    async def probe_after(release: asyncio.Event) -> str | None:
        await release.wait()
        return qn.probe_notice()

    state = qn.SessionState(agent_id="a", test_names=("t",), started_at=0.0)
    with qn.session_scope(state):
        with qn.tally_scope() as first_test:
            release_one = asyncio.Event()
            outlives_test = asyncio.create_task(probe_after(release_one))
        release_one.set()
        assert await outlives_test is not None  # the session still runs: the notice is given
        assert (first_test.noticed, first_test.unnoticed) == (0, 0)  # the ended test's tally counts nothing
        release_two = asyncio.Event()
        outlives_session = asyncio.create_task(probe_after(release_two))
    release_two.set()
    assert await outlives_session is None
    assert state.probes_sent == 1
    assert qn.current_session() is None and qn.notice_active() is False


# --- the store: warm boot and a column it cannot add (rule j) -------------------------------------------------------

@pytest.mark.parametrize("with_inconclusive", [True, False])
async def test_a_warm_boot_adds_the_column_old_rows_read_empty_and_new_rows_keep_theirs(
    tmp_path: Path, with_inconclusive: bool,
) -> None:
    _make_legacy_db(tmp_path / "qualification_results.db", with_inconclusive=with_inconclusive)
    harness, store = await _harness(tmp_path, enabled=True, tests=[_DmTest()])
    try:
        assert (await store.get_baseline("agent-1", "dm_test")).notice_state == ""
        await harness.run_test("agent-1", "dm_test", _Runtime(_Agent()))
        assert (await store.get_latest("agent-1", "dm_test")).notice_state == "given"
    finally:
        await store.stop()


async def test_a_stored_unknown_state_reads_empty(tmp_path: Path) -> None:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    await store.stop()
    raw = sqlite3.connect(tmp_path / "qualification_results.db")
    with raw:
        raw.execute(
            "INSERT INTO qualification_results (id, agent_id, test_name, tier, score, passed, timestamp, "
            "duration_ms, notice_state) VALUES ('r9', 'agent-1', 'dm_test', 1, 0.5, 1, 5.0, 1.0, 'bogus')"
        )
    del raw
    gc.collect()  # as in _make_legacy_db
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        assert (await store.get_latest("agent-1", "dm_test")).notice_state == ""
    finally:
        await store.stop()


def _refusing_factory(refused: str, *, at: str) -> Any:
    """A connection factory whose statements holding ``refused`` raise at ``execute`` or at ``fetchall``."""
    from probos.storage.sqlite_factory import default_factory

    class _Cursor:
        def __init__(self, cursor: Any) -> None:
            self._cursor = cursor

        async def fetchall(self) -> Any:
            raise RuntimeError("refused")

        def __getattr__(self, name: str) -> Any:
            return getattr(self._cursor, name)

    class _Refuse:
        def __init__(self, db: Any) -> None:
            self._db = db

        async def execute(self, sql: str, *args: Any) -> Any:
            if refused in sql and at == "execute":
                raise RuntimeError("refused")
            cursor = await self._db.execute(sql, *args)
            return _Cursor(cursor) if refused in sql else cursor

        def __getattr__(self, name: str) -> Any:
            return getattr(self._db, name)

    class _Factory:
        async def connect(self, path: str) -> Any:
            return _Refuse(await default_factory.connect(path))

    return _Factory()


@pytest.mark.parametrize(
    ("refused", "at", "raised"),
    [
        # a results file from before the column, which the store cannot alter: the lookup then finds no column
        pytest.param("ADD COLUMN notice_state", "execute", "OperationalError", id="alter"),
        # a file that has the column, whose lookup fails
        pytest.param("SELECT notice_state FROM", "execute", "RuntimeError", id="lookup-execute"),
        pytest.param("SELECT notice_state FROM", "fetchall", "RuntimeError", id="lookup-fetchall"),
    ],
)
async def test_a_store_without_the_column_saves_and_starts_no_session(
    tmp_path: Path, caplog: Any, refused: str, at: str, raised: str,
) -> None:
    if refused.startswith("ADD"):
        _make_legacy_db(tmp_path / "qualification_results.db", with_inconclusive=True)
    store = QualificationStore(data_dir=tmp_path, connection_factory=_refusing_factory(refused, at=at))
    try:  # start() inside: if it raises, stop() still runs and the process can exit
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.qualification"):
            await store.start()  # a lookup that raises does not leave start()
        warnings = [r.getMessage() for r in caplog.records if "notice_state column" in r.getMessage()]
        assert len(warnings) == 1
        assert "could not confirm the notice_state column" in warnings[0] and f"({raised})" in warnings[0]
        assert store.records_notice_state is False
        agent = _Agent()
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        harness.register_test(_DmTest())
        result = await harness.run_test("agent-1", "dm_test", _Runtime(agent))
        assert agent.intents[0].params == {"text": "probe 0", "_qualification_test": True}  # no session, no notice
        assert result.notice_state == "" and result.error is None
        assert (await store.get_latest("agent-1", "dm_test")).notice_state == ""
    finally:
        await store.stop()


def _crew() -> list[_Agent]:
    crew = [_Agent("crew-a"), _Agent("crew-b")]
    for member in crew:
        member.agent_type = "counselor"  # a crew type, so the probe counts the member
    return crew


async def _save_crew_rows(store: QualificationStore, crew: list[_Agent], states: list[str]) -> None:
    """One Tier-1 row per crew member; timestamp 2.0 stays the latest over the 1.0 that _DmTest returns."""
    for member, state in zip(crew, states):
        await store.save_result(TestResult(
            agent_id=member.id, test_name="dm_test", tier=1, score=0.8, passed=True,
            timestamp=2.0, duration_ms=1.0, notice_state=state,
        ))


def _crew_runtime(harness: Any, store: Any, crew: list[_Agent]) -> SimpleNamespace:
    return SimpleNamespace(
        _qualification_harness=harness, _qualification_store=store, registry=_Registry(*crew),
        pools={"crew": SimpleNamespace(healthy_agents=[m.id for m in crew])},
    )


@pytest.mark.parametrize(
    ("enabled", "states", "expected"),
    [
        (True, ["given", "given"], "given"),
        (True, ["given", ""], "partial"),
        (True, ["", ""], "no_probe"),
        (False, ["", ""], ""),
        (False, ["given", "given"], "given"),
    ],
)
async def test_the_scaffold_aggregate_records_the_population_of_its_inputs(
    tmp_path: Path, enabled: bool, states: list[str], expected: str,
) -> None:
    from probos.cognitive.collective_tests import ScaffoldDecompositionProbe

    crew = _crew()
    harness, store = await _harness(tmp_path, enabled=enabled, tests=[_DmTest(), ScaffoldDecompositionProbe()])
    try:
        await _save_crew_rows(store, crew, states)
        [result] = await harness.run_collective(3, _crew_runtime(harness, store, crew))
        assert result.details["skipped"] is False
        assert result.notice_state == expected
        assert (await store.get_latest("__crew__", "scaffold_decomposition")).notice_state == expected
    finally:
        await store.stop()


_NOT_RECORDED_ERROR = "notice state not recorded by the store"


@pytest.mark.parametrize(
    ("at", "states", "runner", "skipped", "seeded"),
    [
        pytest.param("execute", ["given", "given"], "collective", True, None, id="execute-given"),
        pytest.param("fetchall", ["given", "given"], "collective", True, None, id="fetchall-given"),
        pytest.param("fetchall", ["given", ""], "collective", True, None, id="fetchall-partial"),
        pytest.param("execute", ["", ""], "collective", False, None, id="execute-none-noticed"),
        pytest.param("fetchall", ["given", "given"], "baseline", True, None, id="run-baseline-given"),
        pytest.param("fetchall", ["given", "given"], "baseline", True, 0.9, id="run-baseline-keeps-the-baseline"),
    ],
)
async def test_a_store_that_cannot_keep_the_state_skips_an_aggregate_of_noticed_rows(
    tmp_path: Path, at: str, states: list[str], runner: str, skipped: bool, seeded: float | None,
) -> None:
    from probos.cognitive.collective_tests import ScaffoldDecompositionProbe

    crew = _crew()
    healthy = QualificationStore(data_dir=tmp_path)  # writes the file with the column and the noticed rows
    await healthy.start()
    try:
        await _save_crew_rows(healthy, crew, states)
        if seeded is not None:  # an earlier crew baseline, which the skip must not replace
            await healthy.save_result(TestResult(
                agent_id="__crew__", test_name="scaffold_decomposition", tier=3, score=seeded, passed=True,
                timestamp=1.0, duration_ms=1.0, is_baseline=True,
            ))
    finally:
        await healthy.stop()
    factory = _refusing_factory("SELECT notice_state FROM", at=at)
    store = QualificationStore(data_dir=tmp_path, connection_factory=factory)
    try:
        await store.start()
        assert store.records_notice_state is False
        assert [(await store.get_latest(m.id, "dm_test")).notice_state for m in crew] == states  # still read back
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        harness.register_test(_DmTest())
        harness.register_test(ScaffoldDecompositionProbe())
        runtime = _crew_runtime(harness, store, crew)
        if runner == "collective":
            [result] = await harness.run_collective(3, runtime)
        else:  # run_baseline bypasses notice stamping but still marks a result without an error as a baseline
            [result] = [r for r in await harness.run_baseline("crew-a", runtime) if r.test_name == "scaffold_decomposition"]
        stored = await store.get_latest("__crew__", "scaffold_decomposition")
        assert result.details["skipped"] is skipped and stored.details["skipped"] is skipped
        assert result.notice_state == "" and stored.notice_state == ""
        if skipped:
            assert result.details["reason"] == stored.details["reason"] == "notice_state_not_recorded"
            assert result.error == stored.error == _NOT_RECORDED_ERROR
            assert stored.is_baseline is False
    finally:
        await store.stop()
    if skipped:  # read back through a store that keeps the notice state
        reopened = QualificationStore(data_dir=tmp_path)
        await reopened.start()
        try:
            kept = await reopened.get_baseline("__crew__", "scaffold_decomposition")
        finally:
            await reopened.stop()
        if seeded is None:
            assert kept is None
        else:
            assert kept is not None and kept.score == seeded


async def test_a_degraded_store_keeps_bf988s_failure_for_an_inconclusive_input(tmp_path: Path) -> None:
    from probos.cognitive.collective_tests import ScaffoldDecompositionProbe

    crew = _crew()
    healthy = QualificationStore(data_dir=tmp_path)
    await healthy.start()
    try:
        await _save_crew_rows(healthy, crew[:1], ["given"])
        await healthy.save_result(TestResult(  # crew-b's judge failed (BF-711), so BF-988 applies
            agent_id="crew-b", test_name="dm_test", tier=1, score=0.0, passed=False,
            timestamp=2.0, duration_ms=1.0, error="judge unavailable", inconclusive=True,
        ))
    finally:
        await healthy.stop()
    store = QualificationStore(
        data_dir=tmp_path, connection_factory=_refusing_factory("SELECT notice_state FROM", at="fetchall"),
    )
    try:
        await store.start()
        assert store.records_notice_state is False
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        harness.register_test(_DmTest())
        harness.register_test(ScaffoldDecompositionProbe())
        [result] = await harness.run_collective(3, _crew_runtime(harness, store, crew))
        stored = await store.get_latest("__crew__", "scaffold_decomposition")
        for row in (result, stored):  # the base's BF-988 fields, returned and stored
            assert row.inconclusive is True and row.passed is False
            assert row.error == "1 Tier-1 result(s) inconclusive: dm_test"
            assert row.details["skipped"] is False
            assert row.details["inconclusive_inputs"] == ["crew-b:dm_test"]
    finally:
        await store.stop()


async def test_a_stand_in_store_gets_a_skip_for_an_aggregate_of_noticed_rows() -> None:
    from unittest.mock import AsyncMock

    from probos.cognitive.collective_tests import ScaffoldDecompositionProbe

    stand_in = MagicMock()  # its records_notice_state is a MagicMock, not True
    stand_in.get_latest = AsyncMock(return_value=TestResult(
        agent_id="crew-a", test_name="dm_test", tier=1, score=0.8, passed=True, timestamp=2.0, duration_ms=1.0,
        notice_state="given",
    ))
    harness = SimpleNamespace(registered_tests={"dm_test": _DmTest()})
    result = await ScaffoldDecompositionProbe().run("__crew__", _crew_runtime(harness, stand_in, _crew()))
    assert result.details == {"skipped": True, "reason": "notice_state_not_recorded"}
    assert result.error == _NOT_RECORDED_ERROR


@pytest.mark.parametrize(
    ("enabled", "count", "expected"),
    [(False, 1, ""), (False, 0, ""), (True, 0, "no_probe"), (True, 1, "given")],
)
async def test_a_test_that_stamps_its_own_result_records_only_what_the_harness_counted(
    tmp_path: Path, enabled: bool, count: int, expected: str,
) -> None:
    import dataclasses

    class _Stamped(_DmTest):  # declares no notice_state_from_inputs
        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            return dataclasses.replace(await super().run(agent_id, runtime), notice_state="partial")

    harness, store = await _harness(tmp_path, enabled=enabled, tests=[_Stamped(count=count)])
    try:
        result = await harness.run_test("agent-1", "dm_test", _Runtime(_Agent()))
        assert result.notice_state == expected
        assert (await store.get_latest("agent-1", "dm_test")).notice_state == expected
    finally:
        await store.stop()


# --- drift populations, through the real detector (rule h) ----------------------------------------------------------

async def _drift_signal(tmp_path: Path, states: list[str]) -> Any:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        scores = [0.9] * (len(states) - 1) + [0.2]
        for i, (score, state) in enumerate(zip(scores, states)):
            await store.save_result(TestResult(
                agent_id="agent-1", test_name="dm_test", tier=1, score=score, passed=True,
                timestamp=1000.0 + i, duration_ms=1.0, is_baseline=(i == 0), notice_state=state,
            ))
        report = await DriftDetector(store, QualificationConfig()).analyze_agent("agent-1", ["dm_test"])
        return report.signals[0]
    finally:
        await store.stop()


async def test_a_noticed_result_is_compared_only_with_its_own_population(tmp_path: Path) -> None:
    signal = await _drift_signal(tmp_path, ["", "", "", "", "given"])
    assert signal.sample_count == 1 and signal.severity == "normal"
    assert signal.direction == "declined"  # against the pre-notice baseline: the before-and-after figure


async def test_with_no_notice_ever_given_the_window_is_the_base_window(tmp_path: Path) -> None:
    signal = await _drift_signal(tmp_path, ["", "", "", "", ""])
    assert signal.sample_count == 5 and signal.severity == "warning"  # z = -2.0 at the default 2.0 sigma


async def test_with_the_setting_off_noticed_rows_stay_a_population_of_their_own(tmp_path: Path) -> None:
    # two runs were measured with the notice; _drift_signal analyses with the default config (setting off)
    signal = await _drift_signal(tmp_path, ["", "given", "given", "", ""])
    assert signal.sample_count == 3
