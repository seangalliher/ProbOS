"""BF-1179 (#2341): an episode counts toward dream trust consolidation at most once, for each agent.

A real DreamingEngine, TrustNetwork and HebbianRouter over MockEpisodicMemory; the flush, the warm boot and the stop are
the real ones too. Nothing sleeps and nothing polls. The dreams of one test follow each other at once, so AD-558 dampens
a second outcome in the same direction to 0.75 of its weight.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest

import probos.consensus.trust as trust_module
from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, MemoryConfig, SystemConfig
from probos.consensus.crew_trust_effect import CrewTrustEffect
from probos.consensus.trust import TrustNetwork
from probos.dream_adapter import DreamAdapter
from probos.mesh.routing import HebbianRouter
from probos.startup import shutdown as shutdown_module
from probos.types import Episode
from probos.warm_boot import WarmBootService
from tests.fixtures.runtime_lifecycle import BareRuntime

AGENT = "agent-a"
OTHER = "agent-b"
BOTH_COUNTED = {(AGENT, "ep-1"), (AGENT, "ep-2")}
EARLIER = 1_000.0  # an episode from before any start in these tests
LATER = 4_000_000_000.0  # and one from after it


def _episode(number: int, *agents: str, success: bool = True, at: float = LATER, **changes: Any) -> Episode:
    fields: dict[str, Any] = {
        "id": f"ep-{number}",
        "timestamp": at,
        "user_input": f"task {number}",
        "outcomes": [{"intent": "read_file", "success": success}],
        "agent_ids": list(agents or (AGENT,)),
    }
    return Episode(**{**fields, **changes})


async def _memory(*episodes: Episode) -> MockEpisodicMemory:
    memory = MockEpisodicMemory(relevance_threshold=0.3)
    for episode in episodes:
        await memory.store(episode)
    return memory


def _engine(network: TrustNetwork, memory: MockEpisodicMemory) -> DreamingEngine:
    return DreamingEngine(HebbianRouter(), network, memory, DreamingConfig())


async def _dreams(engine: DreamingEngine, times: int = 1, path: str = "dream_cycle") -> list[int]:
    """The trust adjustments that each of ``times`` dreams reports."""
    return [(await getattr(engine, path)()).trust_adjustments for _ in range(times)]


def _credit(network: TrustNetwork) -> int:
    """The one step of a dream that credits: ``AGENT`` for the episodes 1 and 2. Nothing is saved by it."""
    engine = _engine(network, MockEpisodicMemory(relevance_threshold=0.3))
    return engine._consolidate_trust([_episode(1), _episode(2)])


def _pair(network: TrustNetwork, agent: str = AGENT) -> tuple[float, float]:
    record = network.get_record(agent)
    return (2.0, 2.0) if record is None else (record.alpha, record.beta)


def _near(alpha: float, beta: float) -> Any:
    return pytest.approx((alpha, beta))


async def _started(tmp_path: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(tmp_path / "trust.db"))
    await network.start()
    return network


async def _stored(tmp_path: Path) -> tuple[dict[str, tuple[float, float]], set[tuple[str, str]]]:
    """The scores and the counted episodes as trust.db holds them, read through a connection of its own."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        scores = await reader.execute_fetchall("SELECT agent_id, alpha, beta FROM trust_scores")
        counted = await reader.execute_fetchall("SELECT agent_id, episode_id FROM trust_counted_episodes")
    return {row[0]: (row[1], row[2]) for row in scores}, {(row[0], row[1]) for row in counted}


class _KnowledgeCopy:
    """What a flush, a warm boot and a stop use of the Knowledge Store: the trust copy (the real one commits to git)."""

    def __init__(self, scores: dict[str, dict[str, float]] | None = None) -> None:
        self.scores = scores

    async def store_trust_snapshot(self, raw_scores: dict[str, dict[str, float]]) -> None:
        self.scores = {agent: dict(raw) for agent, raw in raw_scores.items()}

    async def load_trust_snapshot(self) -> dict[str, dict[str, float]] | None:
        return self.scores

    async def _nothing(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    store_manifest = store_routing_weights = store_workflows = flush = _nothing
    load_routing_weights = load_agents = load_skills = load_workflows = load_qa_reports = _nothing

    def pairs(self) -> dict[str, tuple[float, float]]:
        return {agent: (raw["alpha"], raw["beta"]) for agent, raw in (self.scores or {}).items()}


async def _flush(network: TrustNetwork, knowledge: _KnowledgeCopy) -> None:
    """One round of the ship's flush, which runs every 60 s."""
    absent: Any = None
    adapter = DreamAdapter(
        dream_scheduler=None, emergent_detector=None, episodic_memory=None, knowledge_store=knowledge,  # type: ignore[arg-type]
        hebbian_router=HebbianRouter(), trust_network=network, event_emitter=absent, self_mod_pipeline=None,
        bridge_alerts=None, ward_room=None, registry=absent, event_log=None, config=absent, pools={},
    )
    await adapter.periodic_flush()


async def _warm_boot(network: TrustNetwork, knowledge: _KnowledgeCopy) -> None:
    """A boot puts the copy, if there is one, over what trust.db held."""
    await WarmBootService(
        knowledge_store=knowledge, trust_network=network, hebbian_router=HebbianRouter(), episodic_memory=None,
        workflow_cache=None, config=SystemConfig(), register_designed_agent_fn=None, create_designed_pool_fn=None,
        add_skill_to_agents_fn=None, qa_reports={}, pools={},
    ).restore()


@pytest.mark.parametrize(
    ("path", "success", "alpha", "beta"),
    [
        pytest.param("dream_cycle", True, 2.1, 2.0, id="dream_success"),
        pytest.param("dream_cycle", False, 2.0, 2.1, id="dream_failure"),
        pytest.param("consolidate_for_shutdown", True, 2.1, 2.0, id="shutdown_success"),
        pytest.param("consolidate_for_shutdown", False, 2.0, 2.1, id="shutdown_failure"),
    ],
)
async def test_six_dreams_over_the_same_two_episodes_count_them_once(
    path: str, success: bool, alpha: float, beta: float,
) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success), _episode(2, success=success)))

    assert await _dreams(engine, 6, path) == [1, 0, 0, 0, 0, 0]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("ending", ["stopped", "crashed_after_the_copy"])
async def test_a_restart_between_dreams_counts_nothing_again(tmp_path: Path, ending: str) -> None:
    """The crash: the first network never gets to its stop before the second one reads, and warm boot takes the copy."""
    knowledge = _KnowledgeCopy()
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        assert _credit(first) == 1  # premise
        if ending == "stopped":
            await first.stop()
        else:
            await _flush(first, knowledge)

        second = await _started(tmp_path)
        await _warm_boot(second, knowledge)

        assert await _dreams(_engine(second, await _memory(_episode(1), _episode(2)))) == [0]
        assert _pair(second) == _near(2.1, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


@pytest.mark.parametrize("path", ["dream_cycle", "consolidate_for_shutdown"])
async def test_a_crash_before_any_save_loses_the_credit_with_its_episodes(tmp_path: Path, path: str) -> None:
    """Nothing of the first dream reached the disk, so the dream after the crash gives the credit: once in all."""
    memory = await _memory(_episode(1), _episode(2))
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        assert await _dreams(_engine(first, memory), path=path) == [1]  # premise

        second = await _started(tmp_path)

        assert await _dreams(_engine(second, memory)) == [1]
        assert _pair(second) == _near(2.1, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.175, 2.0, id="success"), pytest.param(False, 2.0, 2.175, id="failure")],
)
async def test_a_new_outcome_after_a_counted_one_is_counted_once(success: bool, alpha: float, beta: float) -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1, success=success), _episode(2, success=success))
    engine = _engine(network, memory)
    assert await _dreams(engine) == [1]  # premise

    await memory.store(_episode(3, success=success))

    assert await _dreams(engine, 3) == [1, 0, 0]
    assert _pair(network) == _near(alpha, beta)


async def test_a_success_that_came_alone_waits_for_the_next_one() -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1))
    engine = _engine(network, memory)
    alone = await _dreams(engine)

    await memory.store(_episode(2))

    assert alone + await _dreams(engine, 2) == [0, 1, 0]
    assert _pair(network) == _near(2.1, 2.0)


async def test_an_episode_counted_for_one_agent_still_waits_for_another() -> None:
    network = TrustNetwork()
    memory = await _memory(_episode(1, AGENT, OTHER), _episode(2, AGENT))
    engine = _engine(network, memory)
    assert await _dreams(engine) == [1]
    assert _pair(network, OTHER) == (2.0, 2.0)

    await memory.store(_episode(3, OTHER))

    assert await _dreams(engine) == [1]
    assert (_pair(network), _pair(network, OTHER)) == (_near(2.1, 2.0), _near(2.1, 2.0))


async def test_successes_and_failures_are_counted_side_by_side() -> None:
    """The fifth episode holds a success and a failure: neither side takes it, as before."""
    network = TrustNetwork()
    both = [{"intent": "read_file", "success": True}, {"intent": "write_file", "success": False}]
    engine = _engine(network, await _memory(
        _episode(1), _episode(2), _episode(3, success=False), _episode(4, success=False), _episode(5, outcomes=both),
    ))

    assert await _dreams(engine, 2) == [2, 0]
    assert _pair(network) == _near(2.1, 2.1)


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.1, 2.0, id="success"), pytest.param(False, 2.0, 2.1, id="failure")],
)
async def test_a_refused_write_leaves_the_episodes_uncounted(success: bool, alpha: float, beta: float) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success), _episode(2, success=success)))
    network._outcome_transaction_inflight = True  # as record_outcome_once holds it while its transaction is open
    refused = await _dreams(engine)
    network._outcome_transaction_inflight = False

    assert refused + await _dreams(engine, 2) == [0, 1, 0]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("scores_in", ["file", "copy"])
async def test_the_first_dream_after_the_repair_is_installed_moves_no_score(tmp_path: Path, scores_in: str) -> None:
    """A ship from before BF-1179; a restart comes before the first dream.

    ``file``: its last stop was clean, and trust.db holds the scores. ``copy``: its stops were unclean, trust.db holds
    none, and warm boot brings them back from the Knowledge Store.
    """
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
        await old.execute(
            "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL DEFAULT 2.0, "
            "beta REAL NOT NULL DEFAULT 2.0, updated TEXT NOT NULL)"
        )
        if scores_in == "file":
            await old.execute("INSERT INTO trust_scores VALUES (?, ?, ?, ?)", (AGENT, 176.0, 2.0, "old"))
        await old.commit()
    held = {AGENT: {"alpha": 176.0, "beta": 2.0, "observations": 174.0}}
    knowledge = _KnowledgeCopy(held if scores_in == "copy" else None)
    installed = await _started(tmp_path)
    await _warm_boot(installed, knowledge)
    await installed.stop()
    memory = await _memory(_episode(1, at=EARLIER), _episode(2, at=EARLIER))
    network = await _started(tmp_path)
    try:
        await _warm_boot(network, knowledge)
        engine = _engine(network, memory)

        assert await _dreams(engine) == [0]
        assert _pair(network) == (176.0, 2.0)

        await memory.store(_episode(3))
        assert await _dreams(engine, 2) == [1, 0]
        assert _pair(network) == _near(176.1, 2.0)
    finally:
        await network.stop()


def _set_clock(monkeypatch: pytest.MonkeyPatch, now: float) -> None:
    """The wall time that ``trust.py`` reads. Its monotonic clock stays real, and no other module sees this."""
    monkeypatch.setattr(trust_module, "time", SimpleNamespace(time=lambda: now, monotonic=time.monotonic))


async def test_a_ship_that_starts_with_the_repair_counts_from_its_first_episode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The start time is written once: what was done between the first start and the second one still counts."""
    _set_clock(monkeypatch, 2_000.0)
    first = await _started(tmp_path)
    first.record_outcome(OTHER, True)
    await first.stop()
    _set_clock(monkeypatch, 4_000.0)
    network = await _started(tmp_path)
    try:
        engine = _engine(network, await _memory(_episode(1, at=3_000.0), _episode(2, at=3_000.0)))

        assert await _dreams(engine) == [1]
        assert _pair(network) == _near(2.1, 2.0)
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("success", "alpha", "beta"),
    [pytest.param(True, 2.1, 2.0, id="success"), pytest.param(False, 2.0, 2.1, id="failure")],
)
async def test_the_first_outcome_is_what_it_was(success: bool, alpha: float, beta: float) -> None:
    """Three new episodes in one dream give one outcome of the configured weight."""
    network = TrustNetwork()
    engine = _engine(network, await _memory(*(_episode(n, success=success) for n in (1, 2, 3))))

    assert await _dreams(engine) == [1]
    assert _pair(network) == _near(alpha, beta)


@pytest.mark.parametrize("success", [pytest.param(True, id="success"), pytest.param(False, id="failure")])
async def test_one_episode_alone_moves_nothing(success: bool) -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, success=success)))

    assert await _dreams(engine, 3) == [0, 0, 0]
    assert _pair(network) == (2.0, 2.0)


async def test_an_episode_that_names_an_agent_twice_is_one_episode() -> None:
    network = TrustNetwork()
    engine = _engine(network, await _memory(_episode(1, AGENT, AGENT)))

    assert await _dreams(engine) == [0]
    assert _pair(network) == (2.0, 2.0)


async def test_two_names_of_one_agent_count_an_episode_once() -> None:
    """``cert-a`` is the certificate id of ``AGENT`` (BF-907)."""
    network = TrustNetwork()
    network.set_identity_resolver({"cert-a": AGENT}.get)
    engine = _engine(network, await _memory(_episode(1, "cert-a", AGENT), _episode(2, "cert-a", AGENT)))

    assert await _dreams(engine, 2) == [1, 0]
    assert _pair(network) == _near(2.1, 2.0)


async def test_a_penalty_that_the_floor_absorbs_is_counted() -> None:
    network = TrustNetwork()
    network.create_with_prior(AGENT, 1.0, 30.0)
    engine = _engine(network, await _memory(_episode(1, success=False), _episode(2, success=False)))

    assert await _dreams(engine, 2) == [1, 0]
    assert _pair(network) == (1.0, 30.0)


async def test_a_listener_that_raises_leaves_the_credited_episodes_counted() -> None:
    def refuse(_event_type: str, _payload: Any) -> None:
        raise ValueError("listener")

    network = TrustNetwork()
    network.set_event_callback(refuse)
    with pytest.raises(ValueError, match="listener"):
        _credit(network)
    assert _pair(network) == _near(2.1, 2.0)  # premise: the score moved before the listener raised
    network.set_event_callback(lambda *_: None)

    assert _credit(network) == 0
    assert _pair(network) == _near(2.1, 2.0)


async def test_a_failed_save_makes_no_copy_and_the_next_flush_saves_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    async def refuse(_sql: str, _rows: Any) -> None:
        raise sqlite3.OperationalError("disk I/O error (made by the test)")

    knowledge = _KnowledgeCopy()
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        with monkeypatch.context() as patched, caplog.at_level(logging.WARNING, logger="probos.consensus.trust"):
            patched.setattr(network._db, "executemany", refuse)
            await _flush(network, knowledge)

        assert knowledge.scores is None
        assert any("BF-1179" in record.getMessage() for record in caplog.records)
        assert await _stored(tmp_path) == ({}, set())

        await _flush(network, knowledge)

        assert await _stored(tmp_path) == ({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)
        assert knowledge.pairs() == {AGENT: _near(2.1, 2.0)}
    finally:
        await network.stop()


async def test_a_cancelled_save_leaves_the_store_usable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        original = network._db.execute  # type: ignore[union-attr]
        entered = asyncio.Event()

        async def held(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("INSERT INTO trust_scores"):
                entered.set()
                await asyncio.Event().wait()
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", held)
            save = asyncio.create_task(network.save())
            reached = asyncio.create_task(entered.wait())
            try:
                await asyncio.wait({save, reached}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                save.cancel()
                reached.cancel()
                ended = await asyncio.gather(save, reached, return_exceptions=True)
        assert entered.is_set() and isinstance(ended[0], asyncio.CancelledError)  # premise: cancelled in mid-transaction

        await network.save()

        assert await _stored(tmp_path) == ({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)
    finally:
        await network.stop()


async def test_an_outcome_recorded_during_a_save_goes_whole_into_the_next_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Whole: neither its score, nor its episodes, nor its place in the copy comes before the rest of it."""
    knowledge = _KnowledgeCopy()
    network = await _started(tmp_path)
    try:
        network.record_outcome(OTHER, True, weight=0.1)
        given: list[int] = []
        original = network._db.execute  # type: ignore[union-attr]

        async def credited_meanwhile(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("DELETE FROM trust_scores"):
                given.append(_credit(network))
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", credited_meanwhile)
            await _flush(network, knowledge)

        assert given == [1]  # the flush saves, and the credit came while it did
        assert await _stored(tmp_path) == ({OTHER: _near(2.1, 2.0)}, set())
        assert knowledge.pairs() == {OTHER: _near(2.1, 2.0)}

        await _flush(network, knowledge)

        both = {OTHER: _near(2.1, 2.0), AGENT: _near(2.1, 2.0)}
        assert await _stored(tmp_path) == (both, BOTH_COUNTED)
        assert knowledge.pairs() == both
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("earlier_deliveries", "alpha"), [pytest.param(0, 2.85, id="new"), pytest.param(1, 3.075, id="duplicate")],
)
async def test_a_crew_session_outcome_keeps_a_pending_credit_and_its_episodes_together(
    tmp_path: Path, earlier_deliveries: int, alpha: float,
) -> None:
    """A new outcome writes the live score to the file; a duplicate takes the file's score into memory."""
    effect = CrewTrustEffect.create(
        session_id="session-1", session_revision=1, evidence_sha256="a" * 64, agent_id=AGENT, role="child_producer",
        work_item_id="child-1", result_revision=1, success=True, weight=1.0, intent_type="crew_session_child",
        verifier_id="verifier-1",
    )
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        for _ in range(earlier_deliveries):
            await first.record_outcome_once(effect)
        assert _credit(first) == 1  # premise

        await first.record_outcome_once(effect)

        assert _pair(first) == _near(alpha, 2.0)
        second = await _started(tmp_path)  # after a crash
        assert await _dreams(_engine(second, await _memory(_episode(1), _episode(2)))) == [0]
        assert _pair(second) == _near(alpha, 2.0)
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


async def test_a_merge_of_two_names_takes_the_counted_episodes_along(tmp_path: Path) -> None:
    """The credit went to ``cert-a`` before anything knew that it is ``AGENT`` (BF-907)."""
    names = {"cert-a": AGENT}
    memory = await _memory(_episode(1, "cert-a"), _episode(2, "cert-a"))
    first = await _started(tmp_path)
    second: TrustNetwork | None = None
    try:
        engine = _engine(first, memory)
        assert await _dreams(engine) == [1]  # premise

        await first.merge_identity_records(names)
        first.set_identity_resolver(names.get)

        assert await _dreams(engine) == [0]
        second = await _started(tmp_path)  # after a crash
        second.set_identity_resolver(names.get)
        assert await _dreams(_engine(second, memory)) == [0]
        assert (_pair(first), _pair(second)) == (_near(2.1, 2.0), _near(2.1, 2.0))
    finally:
        if second is not None:
            await second.stop()
        await first.stop()


async def test_the_stop_copies_scores_whose_episodes_are_already_saved(tmp_path: Path) -> None:
    """A stop can be killed between the copy and the end of the trust network, so trust.db holds both by then."""
    at_the_copy: list[Any] = []

    class _Witness(_KnowledgeCopy):
        async def store_trust_snapshot(self, raw_scores: dict[str, dict[str, float]]) -> None:
            at_the_copy.append(await _stored(tmp_path))
            await super().store_trust_snapshot(raw_scores)

    knowledge = _Witness()
    network = await _started(tmp_path)
    try:
        assert _credit(network) == 1  # premise
        no_waits = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
        runtime: Any = BareRuntime(tmp_path / "data", config=no_waits)
        runtime.trust_network = network
        runtime._knowledge_store = knowledge
        runtime._build_manifest = dict
        runtime.hebbian_router.all_weights_typed = dict
        runtime.workflow_cache = SimpleNamespace(export_all=list)

        await shutdown_module.shutdown(runtime, reason="test")

        assert at_the_copy == [({AGENT: _near(2.1, 2.0)}, BOTH_COUNTED)]
        assert knowledge.pairs() == {AGENT: _near(2.1, 2.0)}
    finally:
        await network.stop()
