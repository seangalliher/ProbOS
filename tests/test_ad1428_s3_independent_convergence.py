"""AD-1428 S3 (#2076): independent convergence. Each converged reading of the AD-915 gate is assessed by rule over
the evidence of the messages it compared; shadow stores it, enforce keeps a dependent convergence going up to the
existing round caps.

The real fan-out runs with S1's helpers (four crew agents, two speakers per round, up to two cascade rounds); each
reply's result carries a context manifest naming one episode of its author. The #2072 cases and the memory security
case run on a real EpisodicMemory on a temporary path. No LLM is called, and no verdict is a duration.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.independent_convergence import (
    MAX_EPISODES_READ,
    IndependenceReading,
    IndependentConvergence,
    build_independent_convergence,
    manifest_episode_ids,
    model_diversity,
    score_window,
)
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_rule import episode_citation
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.config_models.crew import MemorySecurityConfig
from probos.config_models.knowledge import BeliefRevisionConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.threads import ChatThreadStore
from probos.types import Episode, IntentMessage, IntentResult
from tests.test_ad1428_s1_deliberation_shadow import (
    _CASCADE,
    _CONV,
    _CREW_TYPES,
    _FakeAgent,
    _FakeCallsigns,
    _FakeRegistry,
    _cascade_gc,
    _run,
    _seq_clock,
)

_NOW = 1_000_000.0
_T0 = 1_700_000_000.0  # long ago, as tests/test_bf1043_s2_episode_source_default.py stores its episodes
_DEPARTMENTS = {"scout": "science", "diagnostician": "medical", "architect": "science", "operations_officer": "operations"}
_LOG = "probos.cognitive.independent_convergence"


def _manifest(*ids: str) -> dict[str, Any]:
    episodes = [{"id": episode_id, "source": "direct"} for episode_id in ids]
    return {"context_manifest": {"v": 1, "path": "single_pass", "recall": {"ran": True, "episodes": episodes}}}


def _message(author: str, *ids: str) -> SimpleNamespace:
    return SimpleNamespace(author_id=author, role="agent", body=_CONV, metadata=_manifest(*ids) if ids else {})


def _ep(
    episode_id: str, owner: str, *, source: Any = "direct", origin: str = "", channel: str = "", trigger_agent: str = "",
) -> SimpleNamespace:
    anchors = SimpleNamespace(channel=channel, trigger_type="", trigger_agent=trigger_agent, source_origin_id=origin)
    return SimpleNamespace(id=episode_id, agent_ids=[owner], source=source, anchors=anchors)


def _dept(agent_id: str) -> str:
    return {"a": "science", "b": "medical", "c": "science"}.get(agent_id, "")


def _own(agent_id: str) -> frozenset[str]:
    return frozenset({agent_id})


def _score(window: list[tuple[str, tuple[str, ...]]], found: dict[str, Any] | None) -> Any:
    return score_window(window, found, department_of=_dept, owner_ids=_own)


def _reading(mode: str, state: str, anchored_departments: int) -> IndependenceReading:
    return IndependenceReading(
        mode=mode, state=state, round0=False, window_replies=4, voices=4, departments=3, episodes_asked=4,
        episodes_capped=False, episodes_counted=4, anchored_voices=3, anchored_departments=anchored_departments,
        model_state="unknown", model_families=0,
    )


def _assessor(memory: Any, *, timeout_seconds: float = 2.0, department_of: Callable[[str], str] = _dept) -> IndependentConvergence:
    return IndependentConvergence(
        mode="shadow", store=MagicMock(spec=DeliberationShadowStore), episodic_memory=memory,
        department_of=department_of, owner_ids=_own, model_state="unknown", model_families=0,
        timeout_seconds=timeout_seconds,
    )


def _empty_memory() -> MagicMock:
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[])
    return memory


@contextlib.asynccontextmanager
async def _memory(root: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=str(root / "chroma" / "episodes.db"), max_episodes=100, relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _stored(episode_id: str, owner: str, source: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=_T0, user_input=f"{owner} read the coolant loop at 12 degrees ({episode_id})",
        agent_ids=[owner], outcomes=[{"intent": "ad1428_s3_report", "success": True}],
        correlation_id=f"corr-{episode_id}", source=source,
    )


_ROW_COLUMNS = (
    "thread_id, mode, state, round0, window_replies, voices, departments, episodes_asked, episodes_capped, "
    "episodes_counted, anchored_voices, anchored_departments, model_state, model_families, independent, continued"
)


async def _independence_rows(root: Path) -> list[tuple[Any, ...]]:
    db = await shadow_module._open(default_factory, str(root / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute(f"SELECT {_ROW_COLUMNS} FROM independence_shadow_event ORDER BY seq")
        return [tuple(row) for row in await cursor.fetchall()]
    finally:
        await shadow_module._release(db)


# --- the rule --------------------------------------------------------------------------------------------------------


def test_manifest_ids_come_from_the_recall_section_and_any_other_shape_gives_none() -> None:  # T1
    metadata = _manifest("e1", "e2", "e1")
    metadata["context_manifest"]["recall"]["episodes"] += [{"id": 7}, {"id": ""}, "e3", {"source": "direct"}]
    assert manifest_episode_ids(metadata) == ("e1", "e2")
    # The stub and not-run markers beside valid entries: the normal builder never writes these, so each case holds an
    # entry that would otherwise be read.
    stub, not_run, ran_unset = _manifest("e1"), _manifest("e1"), _manifest("e1")
    stub["context_manifest"]["unrecorded"] = "oversize"
    not_run["context_manifest"]["recall"]["ran"] = False
    del ran_unset["context_manifest"]["recall"]["ran"]
    others: list[Any] = [
        {}, None, "text", {"context_manifest": {"v": 1, "path": "agentic", "unrecorded": "oversize"}},
        {"context_manifest": {"recall": {"ran": False}}}, {"context_manifest": {"recall": {"ran": True, "episodes": "e1"}}},
        stub, not_run, ran_unset,
    ]
    for other in others:
        assert manifest_episode_ids(other) == ()


@pytest.mark.parametrize(
    ("models", "expected"),
    [
        (("claude-sonnet-4-6", "anthropic/claude-opus-4-1", "claude-haiku-4-5"), ("single_family", 1)),
        (("claude-sonnet-4-6", "gpt-5", "claude-haiku-4-5"), ("several_families", 2)),
        (("claude-sonnet-4-6", "", "claude-haiku-4-5"), ("unknown", 1)),
        (("claude-sonnet-4-6", "house-model-7", "gpt-5"), ("unknown", 2)),
        ((), ("unknown", 0)),
    ],
    ids=["one-family", "two-families", "a-tier-without-a-model", "a-family-not-known", "no-tier"],
)
def test_the_model_signal_is_one_family_several_or_unknown(models: tuple[str, ...], expected: tuple[str, int]) -> None:  # T2
    assert model_diversity(models) == expected


def test_two_departments_each_with_its_own_counted_episode_are_independent() -> None:  # T3
    counts = _score([("a", ("ea",)), ("b", ("eb",)), ("c", ())], {"ea": _ep("ea", "a"), "eb": _ep("eb", "b")})
    assert (counts.voices, counts.departments, counts.episodes_counted) == (3, 2, 2)
    assert (counts.anchored_voices, counts.anchored_departments) == (2, 2)


@pytest.mark.parametrize(
    "episode",
    [
        _ep("eb", "b", source="unknown"),
        _ep("eb", "b", source=""),
        _ep("eb", "b", source="secondhand"),
        _ep("eb", "b", source="group_chat_fanout"),
        _ep("eb", "b", channel="ward_room"),
        _ep("eb", "c"),
        None,
    ],
    ids=["unknown", "no-source", "secondhand", "unrecognised-label", "message", "another-agents", "not-found"],
)
def test_an_episode_without_a_counted_source_never_anchors_a_voice(episode: Any) -> None:  # T4
    found = {"ea": _ep("ea", "a")} | ({"eb": episode} if episode is not None else {})
    counts = _score([("a", ("ea",)), ("b", ("eb",))], found)
    assert (counts.episodes_counted, counts.anchored_voices, counts.anchored_departments) == (1, 1, 1)


@pytest.mark.parametrize("department_b", ["science", ""], ids=["same-department", "department-not-read"])
def test_anchored_voices_in_one_department_or_without_one_are_not_independent(department_b: str) -> None:  # T5
    departments = {"a": "science", "b": department_b, "m": "medical"}
    counts = score_window(
        [("a", ("ea",)), ("b", ("eb",)), ("m", ())], {"ea": _ep("ea", "a"), "eb": _ep("eb", "b")},
        department_of=departments.__getitem__, owner_ids=_own,
    )
    assert (counts.departments, counts.anchored_voices, counts.anchored_departments) == (2, 2, 1)


def test_a_shared_origin_or_a_shared_episode_anchors_one_voice_only() -> None:  # T6
    shared_origin = {"ea": _ep("ea", "a", origin="report-7"), "eb": _ep("eb", "b", origin="report-7")}
    assert _score([("a", ("ea",)), ("b", ("eb",))], shared_origin).anchored_voices == 1
    group = SimpleNamespace(id="eg", agent_ids=["a", "b"], source="direct", anchors=None)
    counts = _score([("a", ("eg",)), ("b", ("eg",))], {"eg": group})
    assert (counts.episodes_counted, counts.anchored_voices) == (1, 1)
    apart = {"ea": _ep("ea", "a", origin="report-7"), "eb": _ep("eb", "b", origin="report-8")}
    assert _score([("a", ("ea",)), ("b", ("eb",))], apart).anchored_departments == 2


@pytest.mark.parametrize(
    ("mode", "state", "anchored", "independent", "continues"),
    [
        ("shadow", "measured", 2, True, False),
        ("shadow", "measured", 1, False, False),
        ("enforce", "measured", 2, True, False),
        ("enforce", "measured", 1, False, True),
        ("enforce", "unread", 3, False, True),
    ],
)
def test_independent_needs_a_measured_reading_and_two_anchored_departments_and_only_enforce_continues(
    mode: str, state: str, anchored: int, independent: bool, continues: bool,
) -> None:  # T7
    reading = _reading(mode, state, anchored)
    assert (reading.independent, reading.continues_chat) == (independent, continues)
    assert reading.params()[-2:] == (int(independent), int(continues))


# --- the assessor ----------------------------------------------------------------------------------------------------


async def test_each_id_is_looked_up_once_up_to_the_cap_with_the_evidence_filter() -> None:  # T8
    memory = _empty_memory()
    ids = [f"e{i}" for i in range(MAX_EPISODES_READ + 2)]
    reading = await _assessor(memory).assess([_message("a", *ids[:70]), _message("b", *ids[60:])], round0=False)
    memory.get_by_ids.assert_awaited_once_with(ids[:MAX_EPISODES_READ], for_evidence=True)
    assert (reading.state, reading.episodes_asked, reading.episodes_capped) == ("measured", MAX_EPISODES_READ, True)
    assert (reading.window_replies, reading.voices, reading.episodes_counted) == (2, 2, 0)


class _Stalled:
    async def get_by_ids(self, ids: list[str], *, for_evidence: bool = False) -> list[Any]:
        await asyncio.Event().wait()
        return []


class _Raising:
    async def get_by_ids(self, ids: list[str], *, for_evidence: bool = False) -> list[Any]:
        raise RuntimeError("the collection is not readable")


@pytest.mark.parametrize("memory", [None, _Raising(), _Stalled()], ids=["not-wired", "raises", "stalls"])
async def test_a_lookup_not_wired_raising_or_stalled_is_unread_and_not_independent(memory: Any) -> None:  # T9
    reading = await _assessor(memory, timeout_seconds=0.05).assess([_message("a", "ea"), _message("b", "eb")], round0=False)
    assert (reading.state, reading.independent, reading.departments) == ("unread", False, 2)
    assert (reading.episodes_asked, reading.episodes_counted) == (2, 0)


async def test_an_assessment_that_raises_gives_an_unread_reading_and_a_warning(caplog: Any) -> None:  # T10
    def _broken(agent_id: str) -> str:
        raise RuntimeError("the ontology is not readable")

    with caplog.at_level(logging.WARNING, logger=_LOG):
        reading = await _assessor(_empty_memory(), department_of=_broken).assess(
            [_message("a", "ea"), _message("b", "eb")], round0=True,
        )
    assert (reading.state, reading.round0, reading.voices, reading.independent) == ("unread", True, 2, False)
    assert "AD-1428" in caplog.text


async def test_a_cancelled_lookup_propagates() -> None:  # T11
    task = asyncio.create_task(_assessor(_Stalled(), timeout_seconds=60.0).assess([_message("a", "ea")], round0=False))
    for _ in range(5):
        await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_a_real_memory_reads_an_episode_stored_without_a_source_as_unknown_and_it_never_counts(
    tmp_path: Path,
) -> None:  # T12
    async with _memory(tmp_path) as memory:
        for episode in (_stored("ep-a", "a", "direct"), _stored("ep-b", "b", ""), _stored("ep-b2", "b", "direct")):
            await memory.store(episode)
        assessor = _assessor(memory)
        without = await assessor.assess([_message("a", "ep-a"), _message("b", "ep-b")], round0=False)
        with_source = await assessor.assess([_message("a", "ep-a"), _message("b", "ep-b2")], round0=False)
        [unknown] = await memory.get_by_ids(["ep-b"], for_evidence=True)
    assert unknown.source == "unknown"  # premise: BF-1043 (#2072) stores and reads it so
    assert (without.state, without.episodes_counted, without.anchored_voices, without.independent) == (
        "measured", 1, 1, False,
    )
    assert (with_source.episodes_counted, with_source.anchored_departments, with_source.independent) == (2, 2, True)


# --- the builder and the boot ------------------------------------------------------------------------------------------


async def test_off_builds_nothing_and_a_mode_without_the_store_builds_nothing_with_a_warning(
    tmp_path: Path, caplog: Any,
) -> None:  # T13
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    wiring: dict[str, Any] = {"episodic_memory": None, "registry": None, "ontology": None, "identity_registry": None}
    assert build_independent_convergence(SystemConfig(), store=store, **wiring) is None
    with caplog.at_level(logging.WARNING, logger=_LOG):
        for mode in ("shadow", "enforce"):
            config = SystemConfig(group_chat=GroupChatConfig(independent_convergence=mode))
            assert build_independent_convergence(config, store=None, **wiring) is None
            built = build_independent_convergence(config, store=store, **wiring)
            assert isinstance(built, IndependentConvergence) and built.mode == mode
    assert caplog.text.count("deliberation shadow store is not running") == 2


@pytest.mark.parametrize(
    ("metrics", "mode", "built"),
    [(True, None, False), (True, "shadow", True), (False, "enforce", False)],
    ids=["default-off", "shadow-with-the-store", "enforce-without-the-store"],
)
async def test_a_boot_builds_the_assessor_only_for_a_mode_with_the_store(
    tmp_path: Path, metrics: bool, mode: str | None, built: bool,
) -> None:  # T14
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    chosen = {} if mode is None else {"independent_convergence": mode}
    config = SystemConfig(group_chat=GroupChatConfig(deliberation_metrics_enabled=metrics, **chosen))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.independent_convergence, IndependentConvergence) is built
    finally:
        await rt.stop()


async def test_the_builder_reads_departments_through_the_ontology_and_owners_through_the_identity_registry(
    tmp_path: Path,
) -> None:  # T15
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[_ep("ea", "uuid-a"), _ep("eb", "uuid-b")])  # under sovereign ids
    assessor = build_independent_convergence(
        SystemConfig(group_chat=GroupChatConfig(independent_convergence="shadow")), store=store,
        episodic_memory=memory, registry=_FakeRegistry({"a": _FakeAgent("scout"), "b": _FakeAgent("diagnostician")}),
        ontology=SimpleNamespace(get_agent_department=_DEPARTMENTS.get),
        identity_registry=SimpleNamespace(get_by_slot=lambda slot: SimpleNamespace(agent_uuid=f"uuid-{slot}")),
    )
    assert assessor is not None
    reading = await assessor.assess([_message("a", "ea"), _message("b", "eb"), _message("x")], round0=False)
    assert (reading.voices, reading.departments, reading.anchored_departments, reading.independent) == (3, 2, 2, True)


@pytest.mark.parametrize(
    "episode",
    [
        _ep("eb", "b", source="unknown", channel="dm", trigger_agent="captain"),
        _ep("eb", "b", channel="dm", trigger_agent="captain"),
        _ep("eb", "b", channel="feedback", trigger_agent="captain"),
        _ep("eb", "b", channel="dm"),
    ],
    ids=["captain-unknown-source", "captain-counted-label", "captain-correction", "message"],
)
async def test_with_the_captain_counted_as_a_source_a_captain_labelled_or_message_episode_still_never_counts(
    tmp_path: Path, episode: Any,
) -> None:  # T26
    captain = episode.anchors.trigger_agent == "captain"
    # premise: AD-1427 counts the Captain's words under the setting (and never a plain message)
    assert episode_citation(episode, {"b"}, captain_counts=True) == ("episode:eb" if captain else "")
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[_ep("ea", "a"), episode])
    config = SystemConfig(
        group_chat=GroupChatConfig(independent_convergence="shadow"),
        belief_revision=BeliefRevisionConfig(captain_counts_as_source=True),
    )
    assessor = build_independent_convergence(
        config, store=store, episodic_memory=memory,
        registry=_FakeRegistry({"a": _FakeAgent("scout"), "b": _FakeAgent("diagnostician")}),
        ontology=SimpleNamespace(get_agent_department=_DEPARTMENTS.get), identity_registry=None,
    )
    assert assessor is not None
    reading = await assessor.assess([_message("a", "ea"), _message("b", "eb")], round0=False)
    assert (reading.departments, reading.episodes_counted, reading.anchored_voices) == (2, 1, 1)
    assert (reading.anchored_departments, reading.independent) == (1, False)


async def test_the_evidence_read_reports_what_one_evidence_read_reports_and_honours_an_enforced_drop(
    tmp_path: Path,
) -> None:  # T27
    """Documents the unchanged telemetry of the evidence read, not a repair: it passes before and after round 1's
    repairs."""
    events: list[tuple[Any, Any]] = []
    window = [_message("a", "ep-a"), _message("b", "ep-b")]
    async with _memory(tmp_path) as memory:
        for episode in (_stored("ep-a", "a", "direct"), _stored("ep-b", "b", "direct")):
            await memory.store(episode)
        # AD-1360's rule judges a direct episode stored after the cutoff; with no cycle registry bound it records
        # "unchecked", which AD-607b reads as a provenance gap (observational while every enforce_* flag is false).
        memory.set_security_event_emitter(lambda event_type, payload: events.append((event_type, payload.get("episode_id"))))
        memory.set_security_config(MemorySecurityConfig(correlation_cutoff=1.0))
        before = asyncio.all_tasks()
        observed = await _assessor(memory).assess(window, round0=False)
        started = asyncio.all_tasks() - before
        assessed = list(events)
        events.clear()
        await memory.get_by_ids(["ep-a", "ep-b"], for_evidence=True)
        direct = list(events)
        memory.set_security_config(MemorySecurityConfig(correlation_cutoff=1.0, enforce_provenance=True))
        enforced = await _assessor(memory).assess(window, round0=False)
    assert direct, "premise: the two episodes read as provenance gaps"
    assert assessed == direct  # the reports of one evidence read, no more
    assert started == set()  # S3 starts no task; the runtime publishes the memory layer's events in its own
    assert (observed.episodes_counted, observed.independent) == (2, True)  # observational: reported and still counted
    assert (enforced.state, enforced.episodes_counted, enforced.independent) == ("measured", 0, False)


# --- the store -------------------------------------------------------------------------------------------------------


class _BlockedWrite:
    """A connection with the write surface ``record_independence`` uses (execute, executemany, commit and the release
    method) whose executemany never returns, as a SQLite call that waits. It records each call it entered and whether
    it was released."""

    def __init__(self) -> None:
        self.released = False
        self.calls: list[str] = []

    async def execute(self, sql: str, params: Any = ()) -> None:
        self.calls.append("execute")

    async def executemany(self, sql: str, params: Any) -> None:
        self.calls.append("executemany")
        await asyncio.Event().wait()

    async def commit(self) -> None:
        self.calls.append("commit")

    async def close(self) -> None:
        self.released = True


class _Switch:
    """A ConnectionFactory over the default one: ``mode`` "refuse" raises at connect, "block" hands out ``blocked``."""

    def __init__(self) -> None:
        self.mode = "ok"
        self.blocked = _BlockedWrite()

    async def connect(self, db_path: str) -> Any:
        if self.mode == "refuse":
            raise OSError("the data directory is not writable")
        if self.mode == "block":
            return self.blocked
        return await default_factory.connect(db_path)


async def test_the_readings_of_a_fanout_are_written_in_one_call_and_old_rows_pruned(tmp_path: Path) -> None:  # T16
    clock = {"now": _NOW}
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"],
    )
    assert await store.start()
    first, second = _reading("enforce", "measured", 1), _reading("shadow", "unread", 0)
    assert await store.record_independence(thread_id="t-1", readings=[first, second])
    assert await _independence_rows(tmp_path) == [("t-1", *first.params()), ("t-1", *second.params())]
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record_independence(thread_id="t-2", readings=[first])
    assert [row[0] for row in await _independence_rows(tmp_path)] == ["t-2"]  # t-1 is older than one day by then


async def test_a_file_written_before_s3_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:  # T17
    path = tmp_path / DELIBERATION_SHADOW_DB
    assert await DeliberationShadowStore(db_path=str(path), retention_days=90).start()
    db = await shadow_module._open(default_factory, str(path))
    try:  # the file as S1 and S3b write it: one deliberation row, the retraction table, no independence table
        await db.execute(shadow_module._INSERT, (_NOW, "s1", 1, 1, 1, None, None, None, 0, None, 0, 0.6, 12))
        await db.commit()
        await db.executescript("DROP TABLE independence_shadow_event;")
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start()
    assert await store.record_independence(thread_id="t", readings=[_reading("shadow", "measured", 2)])
    assert [row[:3] for row in await _independence_rows(tmp_path)] == [("t", "shadow", "measured")]
    assert [row.thread_id for row in await store.read()] == ["s1"]  # S1's reader still reads S1's row


async def test_no_reading_an_unstarted_store_or_a_refused_connection_writes_nothing_and_raises_nothing(
    tmp_path: Path, caplog: Any,
) -> None:  # T18
    reading = _reading("shadow", "measured", 2)
    unstarted = DeliberationShadowStore(db_path=str(tmp_path / "unstarted.db"), retention_days=90)
    assert await unstarted.record_independence(thread_id="t", readings=[reading]) is False
    factory = _Switch()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
    )
    assert await store.start()
    assert await store.record_independence(thread_id="t", readings=[]) is False
    factory.mode = "refuse"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record_independence(thread_id="t", readings=[reading]) is False
    assert "AD-1428" in caplog.text
    factory.mode = "ok"
    assert await _independence_rows(tmp_path) == []


async def test_a_write_that_outlasts_the_deadline_returns_false_and_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T19
    factory = _Switch()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
    )
    assert await store.start()
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", 0.05)
    assert await store.record_independence(thread_id="t", readings=[_reading("shadow", "measured", 2)]) is False
    assert factory.blocked.calls == ["execute", "executemany"]  # the busy-timeout pragma, then the blocked insert
    assert factory.blocked.released


# --- the real fan-out (the seam) -------------------------------------------------------------------------------------


class _Ontology:
    def get_agent_department(self, agent_type: str) -> str | None:
        return _DEPARTMENTS.get(agent_type)


def _fanout_env(
    root: Path, *, gc: GroupChatConfig,
) -> tuple[ChatThreadStore, SimpleNamespace, TrustNetwork, list[str], dict[str, int]]:
    """S1's four crew agents; the n-th direct_message is answered with _CASCADE[n] (the last repeats), and each
    result carries a context manifest naming one episode of its author, ep-<agent id>."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    agents = {f"{t}_{i}": _FakeAgent(t) for i, t in enumerate(_CREW_TYPES)}
    tn = TrustNetwork()
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus, registry=_FakeRegistry(agents), ontology=None,
        callsign_registry=_FakeCallsigns({t: t.title() for t in _CREW_TYPES}), project_store=None, trust_network=tn,
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=None, independent_convergence=None,
    )
    calls = {"n": 0}

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            n = calls["n"]
            calls["n"] += 1
            return IntentResult(
                intent_id=intent.id, agent_id=agent_id, success=True, result=_CASCADE[min(n, len(_CASCADE) - 1)],
                metadata=_manifest(f"ep-{agent_id}"),
            )

        return _h

    for aid in agents:
        bus.subscribe(aid, _handler(aid), intent_names=["direct_message"])
    return store, runtime, tn, list(agents), calls


async def _armed(root: Path, runtime: SimpleNamespace, memory: Any) -> DeliberationShadowStore:
    """S1's store and the assessor the group chat config asks for, built as the runtime builds them."""
    gc = runtime.config.group_chat
    shadow = await build_deliberation_shadow(gc, data_dir=root)
    assert shadow is not None  # premise: every case here arms S1's store
    runtime.deliberation_shadow = shadow
    runtime.independent_convergence = build_independent_convergence(
        SystemConfig(group_chat=gc), store=shadow, episodic_memory=memory, registry=runtime.registry,
        ontology=_Ontology(), identity_registry=None,
    )
    return shadow


async def test_shadow_stores_a_dependent_convergence_and_the_chat_ends_as_it_does_off(tmp_path: Path) -> None:  # T20
    seen: dict[str, Any] = {}
    for mode in ("off", "shadow"):
        root = tmp_path / mode
        root.mkdir()
        gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence=mode)
        store, runtime, tn, ids, calls = _fanout_env(root, gc=gc)
        await _armed(root, runtime, _empty_memory())
        thread, replies = await _run(store, runtime, ids)
        seen[mode] = ([(r["agent_id"], r["text"]) for r in replies], calls["n"], tn.get_recent_events())
        rows = await _independence_rows(root)
        if mode == "off":
            assert rows == []
        else:
            (row,) = rows
            assert row[:12] == (thread.id, "shadow", "measured", 0, 4, 4, 3, 4, 0, 0, 0, 0)
            assert row[-2:] == (0, 0)
    assert seen["off"] == seen["shadow"]
    assert seen["off"][1] == 4  # premise: the gate ends the S1 cascade after four replies


async def test_enforce_keeps_a_dependent_convergence_going_to_the_round_cap_and_no_further(tmp_path: Path) -> None:  # T21
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    await _armed(tmp_path, runtime, _empty_memory())
    thread, replies = await _run(store, runtime, ids)
    assert (len(replies), calls["n"]) == (6, 6)  # the round the gate ended now runs; max_agent_rounds stops the next
    (row,) = await _independence_rows(tmp_path)
    assert (row[0], row[1], row[3]) == (thread.id, "enforce", 0)
    assert row[-2:] == (0, 1)
    assert tn.get_recent_events() == []  # AD-958 is off here, and S3 credits no one


async def test_enforce_an_independent_convergence_ends_the_chat_as_today(tmp_path: Path) -> None:  # T22
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, _tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    async with _memory(tmp_path / "memory") as memory:
        for aid in ids:
            await memory.store(_stored(f"ep-{aid}", aid, "direct"))
        await _armed(tmp_path, runtime, memory)
        _thread, replies = await _run(store, runtime, ids)
    assert (len(replies), calls["n"]) == (4, 4)
    (row,) = await _independence_rows(tmp_path)
    assert (row[9], row[10], row[11]) == (4, 4, 3)  # counted episodes, anchored voices, anchored departments
    assert row[-2:] == (1, 0)


async def test_off_passes_no_assessor_to_any_round_and_writes_no_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T23
    real = thread_fanout._fan_one_round
    passed: list[tuple[Any, Any]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        passed.append((kwargs["independent_convergence"], kwargs["_independence_readings"]))
        return await real(*args, **kwargs)

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    store, runtime, _tn, ids, _calls = _fanout_env(tmp_path, gc=_cascade_gc(deliberation_metrics_enabled=True))
    await _armed(tmp_path, runtime, _empty_memory())
    assert runtime.independent_convergence is None  # premise: off builds nothing
    await _run(store, runtime, ids)
    assert passed == [(None, None)] * 3
    assert await _independence_rows(tmp_path) == []


async def test_a_task_room_is_never_assessed(tmp_path: Path) -> None:  # T24
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, _tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    memory = _empty_memory()
    await _armed(tmp_path, runtime, memory)
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert (len(replies), calls["n"]) == (4, 4)
    memory.get_by_ids.assert_not_awaited()
    assert await _independence_rows(tmp_path) == []


async def test_round_zero_on_a_converged_thread_answers_and_only_a_directed_turn_is_assessed(tmp_path: Path) -> None:  # T25
    seen: dict[tuple[str, str], Any] = {}
    for mode in ("shadow", "enforce"):
        for label, body in (("unaddressed", "status team?"), ("directed", "@Scout status team?")):
            root = tmp_path / f"{mode}-{label}"
            root.mkdir()
            gc = GroupChatConfig(
                max_speakers_per_turn=2, deliberation_metrics_enabled=True, independent_convergence=mode,
            )
            store, runtime, _tn, ids, calls = _fanout_env(root, gc=gc)
            await _armed(root, runtime, _empty_memory())
            thread = store.create_thread(title="release planning", participants=ids)
            for aid in ids:
                store.append_message(thread.id, author_id=aid, role="agent", body=_CONV)
            cap = store.append_message(thread.id, author_id="captain", role="captain", body=body)
            replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body=body, captain_msg=cap)
            rows = await _independence_rows(root)
            seen[(mode, label)] = (len(replies), calls["n"], [(row[3], row[4], row[-2:]) for row in rows])
    # BF-1093 (#2209): a Captain turn that mentions no member is facilitated as a room that has not converged, so the
    # converged history no longer silences it. Two members answer under the per-turn cap, and with no converged
    # reading there is nothing to assess, in either mode.
    assert seen[("shadow", "unaddressed")] == (2, 2, [])
    assert seen[("enforce", "unaddressed")] == (2, 2, [])
    # A directed turn stays gated, as before BF-1093: shadow keeps the gate's order (the addressee alone) and stores
    # the round-0 reading; enforce lets the crew answer a dependent convergence.
    assert seen[("shadow", "directed")] == (1, 1, [(1, 4, (0, 0))])
    assert seen[("enforce", "directed")] == (2, 2, [(1, 4, (0, 1))])
