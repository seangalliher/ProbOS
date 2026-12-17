"""AD-1426 S2 (#2074): an AD-403 contradiction a dream finds links the older episode and is written to the ledger.

Armed, a dream whose AD-403 check finds contradicting episodes appends the newer episode's id to the older one's
``contradicted_by`` (metadata only) and writes one ledger row for each link it wrote. Off (the default) the dream runs
no new step. Where a step crosses a store, the real one is used: a ChromaDB-backed EpisodicMemory under tmp_path (the
setup of tests/test_ad871_provenance_envelope.py) and the SQLite ledger.
"""

from __future__ import annotations

import ast
import asyncio
import json
import logging
import time
from contextlib import suppress
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.belief_shadow as belief_shadow_module
import probos.cognitive.episodic as episodic_module
from probos.cognitive.belief_shadow import BeliefShadowRecorder
from probos.cognitive.belief_shadow_store import BELIEF_SHADOW_DB, BeliefShadowStore
from probos.cognitive.contradiction_detector import Contradiction
from probos.cognitive.dreaming import DreamingEngine, DreamScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.procedure_store import ProcedureStore
from probos.config import BeliefRevisionConfig, DreamingConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.routing import HebbianRouter
from probos.runtime import ProbOSRuntime
from probos.startup.dreaming import init_dreaming
from probos.types import Episode

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_AGENT = "agent-a"
_TEXT = "read the warp core alignment report from engineering"
_NOW = 1_000.0
_WRITERS = frozenset({"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"})


class _Memory:
    """A started ChromaDB-backed EpisodicMemory under ``root``, stopped on exit."""

    def __init__(self, root: Path) -> None:
        self.memory = EpisodicMemory(db_path=root / "episodes.db", max_episodes=200, relevance_threshold=0.3)

    async def __aenter__(self) -> EpisodicMemory:
        await self.memory.start()
        return self.memory

    async def __aexit__(self, *_exc: object) -> None:
        await self.memory.stop()


def _episode(episode_id: str, *, success: bool, timestamp: float, text: str = _TEXT, **extra: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=timestamp, user_input=text, outcomes=[{"intent": "read_file", "success": success}],
        agent_ids=[_AGENT], reflection="SECRET-REFLECTION", **extra,
    )


def _pair() -> list[Episode]:
    now = time.time()
    return [_episode("ep-old", success=True, timestamp=now - 200.0), _episode("ep-new", success=False, timestamp=now - 100.0)]


def _c(older: Any, newer: Any, *, intent: str = "read_file", agent: str = _AGENT, similarity: Any = 0.9) -> Contradiction:
    return Contradiction(older, newer, intent, agent, "success", "failure", similarity, description="SECRET-DESCRIPTION")


async def _recorder(root: Path, factory: Any = None) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory, wall_fn=lambda: _NOW)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: _NOW), store


async def _links_of(memory: EpisodicMemory, episode_id: str) -> list[str]:
    meta = await memory.get_episode_metadata(episode_id)
    assert meta is not None
    return json.loads(meta["contradicted_by_json"])


def _trust() -> TrustNetwork:
    trust = TrustNetwork(prior_alpha=2.0, prior_beta=2.0, decay_rate=0.999)
    trust.create_with_prior(_AGENT, 3.0, 2.0)
    return trust


def _engine(memory: EpisodicMemory, trust: TrustNetwork, recorder: BeliefShadowRecorder | None = None) -> DreamingEngine:
    return DreamingEngine(HebbianRouter(decay_rate=0.995, reward=0.05), trust, memory, DreamingConfig(), belief_shadow=recorder)


class _Links:
    """Stands in for ``EpisodicMemory.link_contradiction``: records each call (and logs it in ``log`` when given), then
    answers ``answer`` or raises ``error``."""

    def __init__(self, answer: bool = True, error: Exception | None = None, log: list[tuple[str, Any]] | None = None) -> None:
        self.calls: list[tuple[Any, Any]] = []
        self._answer = answer
        self._error = error
        self._log = log

    async def link_contradiction(self, older_id: Any, newer_id: Any) -> bool:
        self.calls.append((older_id, newer_id))
        if self._log is not None:
            self._log.append(("link", older_id))
        if self._error is not None:
            raise self._error
        return self._answer


class _LoggedStore:
    """Stands in for ``BeliefShadowStore``: logs each ``append`` with its number of rows."""

    def __init__(self, log: list[tuple[str, Any]]) -> None:
        self._log = log

    async def append(self, rows: Any) -> int:
        self._log.append(("append", len(rows)))
        return len(rows)


class _Turns:
    """Stands in for ``belief_shadow``'s ``asyncio`` (as tests/test_bf932_d1_dream_yields.py does for dreaming's): logs
    each ``sleep`` as a turn, and raises ``CancelledError`` at turn ``cancel_at`` when it is set."""

    def __init__(self, log: list[tuple[str, Any]], cancel_at: int | None = None) -> None:
        self._log = log
        self._cancel_at = cancel_at
        self.turns = 0

    def __getattr__(self, name: str) -> Any:
        return getattr(asyncio, name)

    async def sleep(self, delay: float, result: Any = None) -> Any:
        self.turns += 1
        self._log.append(("turn", delay))
        if self.turns == self._cancel_at:
            raise asyncio.CancelledError
        return await asyncio.sleep(delay, result)


class _Counting:
    """Wraps the ChromaDB collection and counts its reads (``get``) and metadata writes (``update``)."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.reads = 0
        self.writes = 0

    def get(self, *args: Any, **kwargs: Any) -> Any:
        self.reads += 1
        return self.inner.get(*args, **kwargs)

    def update(self, *args: Any, **kwargs: Any) -> Any:
        self.writes += 1
        return self.inner.update(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


class _SwitchFactory:
    """A ConnectionFactory that refuses to connect once ``refuse`` is set (tests/test_ad1426_s1_belief_shadow.py)."""

    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("AD-1426 S2 test: the disk is gone")
        from probos.storage.sqlite_factory import default_factory

        return await default_factory.connect(db_path)


class _FrozenTime:
    """The ``time`` module with ``time()`` held still, so recall's recency weight is the same in two snapshots."""

    def __init__(self, now: float) -> None:
        self._now = now

    def time(self) -> float:
        return self._now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


# --- the episode link ---------------------------------------------------------------------------------------------


async def test_a_link_appends_the_newer_id_once_and_changes_only_that_key(tmp_path: Path) -> None:  # C1
    async with _Memory(tmp_path) as memory:
        older = _episode("ep-old", success=True, timestamp=1_000.0, contradicted_by=["ep-prior"])
        await memory.seed([older, _episode("ep-new", success=False, timestamp=2_000.0)])
        include = ["metadatas", "documents", "embeddings"]
        before = memory._collection.get(ids=["ep-old"], include=include)
        assert await memory.link_contradiction("ep-old", "ep-new") is True
        assert await memory.link_contradiction("ep-old", "ep-new") is False  # present: nothing written
        after = memory._collection.get(ids=["ep-old"], include=include)
        old_meta, new_meta = before["metadatas"][0], after["metadatas"][0]
        assert set(new_meta) == set(old_meta)
        assert {key for key in new_meta if new_meta[key] != old_meta[key]} == {"contradicted_by_json"}
        assert json.loads(new_meta["contradicted_by_json"]) == ["ep-prior", "ep-new"]
        assert after["documents"] == before["documents"]
        assert [[float(x) for x in v] for v in after["embeddings"]] == [[float(x) for x in v] for v in before["embeddings"]]
        assert await _links_of(memory, "ep-new") == []


async def test_a_link_refuses_unusable_ids_and_a_missing_episode_and_writes_nothing(tmp_path: Path) -> None:  # C2
    async with _Memory(tmp_path) as memory:
        await memory.seed([_episode("ep-old", success=True, timestamp=1_000.0)])
        counting = _Counting(memory._collection)
        memory._collection = counting
        try:
            unusable = [("ep-old", "ep-old"), ("", "ep-new"), ("ep-old", ""), (5, "ep-new"), ("ep-old", None)]
            for older, newer in [*unusable, ("x" * 100_000, "ep-new"), ("ep-missing", "ep-new")]:
                assert await memory.link_contradiction(older, newer) is False, (str(older)[:20], newer)
        finally:
            memory._collection = counting.inner
        assert counting.writes == 0
        assert counting.reads == 2  # only the long id and the missing id reach the read; neither is found
        assert await _links_of(memory, "ep-old") == []


@pytest.mark.parametrize("pairs", [6, 24])
async def test_a_new_link_costs_two_reads_and_one_write_and_a_repeat_one_read(tmp_path: Path, pairs: int) -> None:  # C3
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed([_episode(f"ep-{i}", success=i % 2 == 0, timestamp=1_000.0 + i, text=f"pair{i // 2} probe") for i in range(2 * pairs)])
        recorder, store = await _recorder(tmp_path)
        found = [_c(f"ep-{2 * k}", f"ep-{2 * k + 1}") for k in range(pairs)]
        counting = _Counting(memory._collection)
        memory._collection = counting
        try:
            assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == pairs
            assert (counting.reads, counting.writes) == (2 * pairs, pairs)
            assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == 0
            assert (counting.reads, counting.writes) == (3 * pairs, pairs)
        finally:
            memory._collection = counting.inner
        assert len(await store.read()) == pairs


async def test_recall_order_and_scores_are_the_same_before_and_after_a_link(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C4
    monkeypatch.setattr(episodic_module, "time", _FrozenTime(10_000.0))
    async with _Memory(tmp_path) as memory:
        await memory.seed([
            _episode("ep-old", success=True, timestamp=1_000.0),
            _episode("ep-new", success=False, timestamp=2_000.0),
            _episode("ep-other", success=True, timestamp=3_000.0, text="hull plating survey of deck four"),
        ])

        async def snapshot() -> tuple[list[tuple[str, float]], list[tuple[str, float]], dict[str, list[str]]]:
            scored = await memory.recall_for_agent_scored(_AGENT, _TEXT, k=5)
            weighted = await memory.recall_weighted(_AGENT, _TEXT, k=5)
            links = {ep.id: list(ep.contradicted_by) for ep, _sim in scored}
            return [(ep.id, sim) for ep, sim in scored], [(r.episode.id, r.composite_score) for r in weighted], links

        before_scored, before_weighted, _ = await snapshot()
        assert {"ep-old", "ep-new"} <= {episode_id for episode_id, _sim in before_scored}  # the premise
        assert (before_scored, before_weighted) == (await snapshot())[:2]  # the clock is held: a repeat is identical
        assert await memory.link_contradiction("ep-old", "ep-new") is True
        after_scored, after_weighted, links = await snapshot()
        assert after_scored == before_scored
        assert after_weighted == before_weighted
        assert links["ep-old"] == ["ep-new"]  # recall reads the link back; no score reads it


# --- the recorder -------------------------------------------------------------------------------------------------


async def test_one_link_and_one_row_per_pair_with_trigger_hook_target_holder_and_evidence(tmp_path: Path) -> None:  # C5
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    found = [
        _c("ep-1", "ep-2", intent="read_file", agent="agent-z"),
        _c("ep-1", "ep-2", intent="write_file", agent="agent-b"),
        _c("ep-3", "ep-4", similarity=0.875),
    ]
    assert await recorder.record_episode_contradictions(found, episodic_memory=links) == 2  # type: ignore[arg-type]
    assert links.calls == [("ep-1", "ep-2"), ("ep-3", "ep-4")]
    rows = await store.read()
    assert [(r.trigger_kind, r.hook, r.target_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
        ("ad403_episode_contradiction", "episode.mark_contradicted", "episode", "ep-1", "agent-b", ("ep-2",)),
        ("ad403_episode_contradiction", "episode.mark_contradicted", "episode", "ep-3", _AGENT, ("ep-4",)),
    ]
    assert rows[0].detail == {
        "keys": [["read_file", "agent-z", "success", "failure"], ["write_file", "agent-b", "success", "failure"]],
        "similarity": 0.9,
    }
    assert rows[1].detail["similarity"] == 0.875
    assert {(r.recorded_wall, r.confidence_before, r.confidence_would_be, r.would_auto_supersede) for r in rows} == {(_NOW, None, None, None)}
    assert "SECRET" not in repr(rows)  # what was stored holds no description or episode text


async def test_a_pair_already_linked_or_not_found_gives_no_row(tmp_path: Path) -> None:  # C6
    recorder, store = await _recorder(tmp_path)
    links = _Links(answer=False)
    assert await recorder.record_episode_contradictions([_c("ep-1", "ep-2")], episodic_memory=links) == 0  # type: ignore[arg-type]
    assert links.calls == [("ep-1", "ep-2")]
    assert await store.read() == []


async def test_unusable_pairs_and_an_empty_list_reach_no_link_and_no_row(tmp_path: Path) -> None:  # C7
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    unusable = [_c("ep-1", "ep-1"), _c("", "ep-2"), _c("ep-1", ""), _c(5, "ep-2"), _c("ep-1", None)]
    assert await recorder.record_episode_contradictions(unusable, episodic_memory=links) == 0  # type: ignore[arg-type]
    assert await recorder.record_episode_contradictions([], episodic_memory=links) == 0  # type: ignore[arg-type]
    assert links.calls == []
    assert await store.read() == []


@pytest.mark.parametrize(
    ("similarity", "stored"),
    [(float("nan"), None), (float("inf"), None), (-float("inf"), None), (10**400, None), ("high", None), (None, None), (0.875, 0.875), (1, 1.0)],
)
async def test_a_similarity_that_is_not_a_finite_number_is_stored_as_null(tmp_path: Path, similarity: Any, stored: float | None) -> None:  # C8
    recorder, store = await _recorder(tmp_path)
    long_intent = "i" * 10_000
    found = [_c("ep-1", "ep-2", intent=long_intent, similarity=similarity)]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Links()) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    if stored is None:
        assert row.detail["similarity"] is None
    else:
        assert row.detail["similarity"] == stored
    assert row.detail["keys"][0][0] == long_intent  # a long intent name is stored whole


async def test_a_failure_is_logged_and_gives_zero_and_is_not_raised(tmp_path: Path, caplog: Any) -> None:  # C9
    recorder, store = await _recorder(tmp_path)
    links = _Links()
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        failing = _Links(error=RuntimeError("AD-1426 S2 test: the vector store is down"))
        assert await recorder.record_episode_contradictions([_c("ep-1", "ep-2")], episodic_memory=failing) == 0  # type: ignore[arg-type]
        malformed = [_c("ep-1", "ep-2"), object()]
        assert await recorder.record_episode_contradictions(malformed, episodic_memory=links) == 0  # type: ignore[arg-type, list-item]
    assert links.calls == []  # the malformed item fails the grouping, before any link
    assert await store.read() == []
    assert caplog.text.count("the AD-403 contradictions of this dream were not recorded") == 2


async def test_the_recorder_gives_the_loop_a_turn_after_every_fourth_link_and_appends_once(monkeypatch: pytest.MonkeyPatch) -> None:  # C17
    log: list[tuple[str, Any]] = []
    monkeypatch.setattr(belief_shadow_module, "asyncio", _Turns(log))
    recorder = BeliefShadowRecorder(store=_LoggedStore(log), records_store=None, wall_fn=lambda: _NOW)  # type: ignore[arg-type]
    found = [_c(f"ep-{k}a", f"ep-{k}b") for k in range(1, 11)]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Links(log=log)) == 10  # type: ignore[arg-type]
    links = [("link", f"ep-{k}a") for k in range(1, 11)]
    # a turn only between two links (each link's read and write stay together); one append after the last link
    assert log == [*links[:4], ("turn", 0), *links[4:8], ("turn", 0), *links[8:], ("append", 10)]


async def test_a_cancellation_at_a_turn_propagates_and_leaves_the_links_written_before_it_without_rows(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:  # C18
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed([_episode(f"ep-{i}", success=i % 2 == 0, timestamp=1_000.0 + i, text=f"pair{i // 2} probe") for i in range(10)])
        recorder, store = await _recorder(tmp_path)
        found = [_c(f"ep-{2 * k}", f"ep-{2 * k + 1}") for k in range(5)]
        log: list[tuple[str, Any]] = []
        monkeypatch.setattr(belief_shadow_module, "asyncio", _Turns(log, cancel_at=1))
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"), pytest.raises(asyncio.CancelledError):
            await recorder.record_episode_contradictions(found, episodic_memory=memory)
        assert log == [("turn", 0)]  # the first turn, after the fourth link
        assert [await _links_of(memory, f"ep-{2 * k}") for k in range(5)] == [*[[f"ep-{2 * k + 1}"] for k in range(4)], []]
        assert await store.read() == []  # the four links stay without their rows (contract section 3)
        assert "the AD-403 contradictions of this dream were not recorded" not in caplog.text  # not an Exception
        monkeypatch.undo()
        assert await recorder.record_episode_contradictions(found, episodic_memory=memory) == 1  # only the fifth is new
        assert [row.target_id for row in await store.read()] == ["ep-8"]


# --- the dream (the seam: detector -> engine -> recorder -> link and ledger) --------------------------------------


async def test_an_armed_dream_links_the_older_episode_writes_one_row_and_moves_no_trust(tmp_path: Path) -> None:  # C10
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        trust = _trust()
        raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
        recorder, store = await _recorder(tmp_path)
        engine = _engine(memory, trust, recorder)
        first = await engine.dream_cycle()
        second = await engine.dream_cycle()  # the same window again: the link is present, so no second row
        assert (first.contradictions_found, second.contradictions_found) == (1, 1)
        rows = await store.read()
        assert [(r.trigger_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
            ("ad403_episode_contradiction", "ep-old", _AGENT, ("ep-new",)),
        ]
        assert await _links_of(memory, "ep-old") == ["ep-new"]
        assert await _links_of(memory, "ep-new") == []
        assert trust.raw_scores() == raw_before  # Watchman rule 5: nobody gains or loses trust for the contradiction
        assert len(trust.get_recent_events()) == events_before


async def test_off_a_dream_finds_the_same_contradiction_and_writes_no_link_and_no_file(tmp_path: Path) -> None:  # C11
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        trust = _trust()
        raw_before = trust.raw_scores()
        engine = DreamingEngine(HebbianRouter(decay_rate=0.995, reward=0.05), trust, memory, DreamingConfig())
        assert engine._belief_shadow is None  # the default
        report = await engine.dream_cycle()
        assert report.contradictions_found == 1
        assert (await _links_of(memory, "ep-old"), await _links_of(memory, "ep-new")) == ([], [])
        assert trust.raw_scores() == raw_before  # the control for C10: this dream moves no trust by itself
    assert not (tmp_path / BELIEF_SHADOW_DB).exists()


async def test_an_unavailable_ledger_leaves_the_dream_running_and_the_link_written(tmp_path: Path, caplog: Any) -> None:  # C12
    factory = _SwitchFactory()
    recorder, store = await _recorder(tmp_path, factory)
    factory.refuse = True
    async with _Memory(tmp_path / "memory") as memory:
        await memory.seed(_pair())
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
            report = await _engine(memory, _trust(), recorder).dream_cycle()
        assert report.contradictions_found == 1
        assert await _links_of(memory, "ep-old") == ["ep-new"]  # the link stays without its row (contract section 3)
    assert "rows were not recorded: the store could not be opened" in caplog.text
    factory.refuse = False
    assert await store.read() == []


# --- wiring: the engine holds the recorder before its scheduler starts --------------------------------------------


async def _idle() -> None:
    await asyncio.sleep(3600)


async def _process(_text: str, **_kwargs: Any) -> None:
    return None


async def test_init_dreaming_gives_the_engine_the_recorder_before_its_scheduler_starts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C13
    seen: list[Any] = []
    original = DreamScheduler.start

    def start(self: DreamScheduler) -> None:
        seen.append(self.engine._belief_shadow)
        original(self)

    monkeypatch.setattr(DreamScheduler, "start", start)
    recorder, _store = await _recorder(tmp_path)
    procedures = ProcedureStore(data_dir=tmp_path / "procedures")
    await procedures.start()
    try:
        for extra in ({"belief_shadow": recorder}, {}):
            result, _cold_start = await init_dreaming(
                config=SystemConfig(),
                trust_network=_trust(),
                hebbian_router=MagicMock(),
                episodic_memory=MagicMock(get_stats=AsyncMock(return_value={"total": 0})),
                pool_scaler=None,
                knowledge_store=None,
                registry=None,
                on_gap_predictions_fn=lambda _predictions: None,
                on_contradictions_fn=lambda _contradictions: None,
                on_post_dream_fn=lambda _report: None,
                on_pre_dream_fn=lambda: None,
                on_post_micro_dream_fn=lambda _report: None,
                process_natural_language_fn=_process,
                periodic_flush_loop_fn=_idle,
                refresh_emergent_detector_roster_fn=lambda: None,
                emit_event_fn=lambda _event_type, _payload: None,
                llm_client=MagicMock(),
                procedure_store=procedures,
                **extra,
            )
            try:
                assert result.dreaming_engine._belief_shadow is extra.get("belief_shadow")
            finally:
                await result.dream_scheduler.stop()
                await result.task_scheduler.stop()
                result.flush_task.cancel()
                with suppress(asyncio.CancelledError):
                    await result.flush_task
    finally:
        await procedures.stop()
    assert seen == [recorder, None]


async def test_an_armed_boot_hands_the_dream_engine_the_runtime_recorder(tmp_path: Path, caplog: Any) -> None:  # C14
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=True))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    with caplog.at_level(logging.INFO, logger="probos.cognitive.belief_shadow"):
        await rt.start()
    try:
        assert isinstance(rt.belief_shadow, BeliefShadowRecorder)
        assert rt.dream_scheduler is not None
        assert rt.dream_scheduler.engine._belief_shadow is rt.belief_shadow
        # the startup line says what holds once a dream writes links: no confidence, recall weight or trust value moves
        assert "no confidence, recall weight or trust value is changed" in caplog.text
    finally:
        await rt.stop()


# --- static: trust neutrality, and engines built without the constructor ------------------------------------------


def test_the_link_and_the_recorder_reach_no_trust_or_confidence_writer() -> None:  # C15
    tree = ast.parse((_COGNITIVE / "episodic.py").read_text(encoding="utf-8"))
    [link] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "link_contradiction"]
    calls = {n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "") for n in ast.walk(link) if isinstance(n, ast.Call)}
    assert calls == {"isinstance", "get_by_ids", "mark_contradicted", "update_episode_metadata", "dumps"}
    tree = ast.parse((_COGNITIVE / "belief_shadow.py").read_text(encoding="utf-8"))
    [method] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "record_episode_contradictions"]
    called = {n.func.attr for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "link_contradiction" in called
    assert not called & _WRITERS, called & _WRITERS


def test_an_engine_built_without_its_constructor_runs_no_recorder() -> None:  # C16
    assert DreamingEngine.__new__(DreamingEngine)._belief_shadow is None  # four test files build engines this way
