"""AD-1439 (#2344): every change of a trust score leaves a durable row, in the save that writes the score.

A real TrustNetwork over a temporary trust.db; the file is read through a connection of its own. ``_replay`` is an
independent reading of the rows: it follows each agent's chain and does the arithmetic of every outcome again. Nothing
sleeps and nothing polls. Outcomes of one test follow each other at once, so AD-558 dampens a run of them.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import httpx
import pytest
from fastapi import FastAPI, HTTPException

from probos.cognitive.dreaming import DreamingEngine
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.config import DreamingConfig, SystemConfig
from probos.consensus.crew_trust_effect import CrewTrustEffect
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import Rank
from probos.mesh.routing import HebbianRouter
from probos.routers import agents as agents_router
from probos.routers.auth import require_crew_scope
from probos.routers.deps import get_runtime
from probos.substrate.vessel_clock import VesselClock
from probos.types import Episode
from probos.warm_boot import WarmBootService

AGENT = "agent-a"
OTHER = "agent-b"
THIRD = "agent-c"
LATER = 4_000_000_000.0  # an episode from after any start in these tests (BF-1179)
SOURCES = (
    "avatar_divergence", "capability_request", "captain_correction", "captain_feedback", "conversation", "crew_synth",
    "device", "federation_outcome", "ground_truth_verification", "proactive_silence", "proactive_think",
    "red_team_verification", "skill_request", "system_qa", "ward_room_endorsement",
)
CREATED = (AGENT, "created", "")
Pairs = dict[str, tuple[float, float]]
Act = Callable[[TrustNetwork], Awaitable[None]]


async def _started(tmp_path: Path) -> TrustNetwork:
    network = TrustNetwork(db_path=str(tmp_path / "trust.db"))
    await network.start()
    return network


def _live(network: TrustNetwork) -> Pairs:
    return {agent: (raw["alpha"], raw["beta"]) for agent, raw in network.raw_scores().items()}


async def _stored(tmp_path: Path) -> Pairs:
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        rows = await reader.execute_fetchall("SELECT agent_id, alpha, beta FROM trust_scores")
    return {row[0]: (row[1], row[2]) for row in rows}


async def _rows(tmp_path: Path) -> list[SimpleNamespace]:
    """The history as the file holds it; none for a file without the table."""
    async with aiosqlite.connect(str(tmp_path / "trust.db")) as reader:
        reader.row_factory = aiosqlite.Row
        try:
            rows = await reader.execute_fetchall("SELECT * FROM trust_history ORDER BY seq")
        except aiosqlite.OperationalError:
            return []
    return [SimpleNamespace(**dict(row)) for row in rows]


def _replay(rows: list[SimpleNamespace], gaps: int = 0) -> Pairs:
    """``gaps``: the rows that may say they do not know where the one before them ended (a merge that raised)."""
    pairs: Pairs = {}
    not_known = 0
    for row in rows:
        before = None if row.alpha_before is None else (row.alpha_before, row.beta_before)
        if before is None and row.kind == "unexplained" and row.agent_id in pairs:
            not_known += 1
        else:
            assert before == pairs.get(row.agent_id), f"row {row.seq} does not start where the one before it ended"
        after = None if row.alpha_after is None else (row.alpha_after, row.beta_after)
        if row.kind == "outcome":
            step = 0.0 if row.floor_hit else row.weight * row.dampening
            assert after == ((before[0] + step, before[1]) if row.success else (before[0], before[1] + step))
        if after is None:
            pairs.pop(row.agent_id)
        else:
            pairs[row.agent_id] = after
    assert not_known == gaps
    return pairs


def _kinds(rows: list[SimpleNamespace]) -> list[str]:
    return [row.kind for row in rows]


def _dream(network: TrustNetwork, agent: str = AGENT, success: bool = True) -> None:
    """The step of a dream that credits: two new episodes of one agent."""
    engine = DreamingEngine(HebbianRouter(), network, MockEpisodicMemory(relevance_threshold=0.3), DreamingConfig())
    outcomes = [{"intent": "read_file", "success": success}]
    episodes = [
        Episode(id=f"ep-{n}", timestamp=LATER, user_input=f"task {n}", outcomes=outcomes, agent_ids=[agent])
        for n in (1, 2)
    ]
    assert engine._consolidate_trust(episodes) == 1  # premise


def _effect() -> CrewTrustEffect:
    return CrewTrustEffect.create(
        session_id="session-1", session_revision=1, evidence_sha256="a" * 64, agent_id=AGENT, role="child_producer",
        work_item_id="child-1", result_revision=1, success=True, weight=1.0, intent_type="crew_session_child",
        verifier_id="verifier-1",
    )


class _Copy:
    """What a warm boot uses of the Knowledge Store: the trust copy (the real one commits to git)."""

    def __init__(self, scores: Pairs) -> None:
        self._scores = {agent: {"alpha": alpha, "beta": beta} for agent, (alpha, beta) in scores.items()}

    async def load_trust_snapshot(self) -> dict[str, dict[str, float]]:
        return self._scores

    async def _nothing(self) -> None:
        return None

    load_routing_weights = load_agents = load_skills = load_workflows = load_qa_reports = _nothing


async def _warm_boot(network: TrustNetwork, scores: Pairs) -> None:
    await WarmBootService(
        knowledge_store=_Copy(scores), trust_network=network, hebbian_router=HebbianRouter(), episodic_memory=None,
        workflow_cache=None, config=SystemConfig(), register_designed_agent_fn=None, create_designed_pool_fn=None,
        add_skill_to_agents_fn=None, qa_reports={}, pools={},
    ).restore()


async def _dream_success(network: TrustNetwork) -> None:
    _dream(network)


async def _dream_penalty(network: TrustNetwork) -> None:
    _dream(network, success=False)


async def _crew_session(network: TrustNetwork) -> None:
    await network.record_outcome_once(_effect())


async def _crew_session_after_a_credit(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    await network.record_outcome_once(_effect())


async def _identity_merge(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 2.0)
    network.record_outcome(OTHER, True, weight=0.4, source="device")
    await network.merge_identity_records({OTHER: AGENT})


async def _two_records_into_one(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 2.0)
    network.record_outcome(OTHER, True, weight=0.4, source="device")
    network.record_outcome(THIRD, False, weight=0.3, source="device")
    await network.merge_identity_records({OTHER: AGENT, THIRD: AGENT})


async def _hard_floor(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 1.0, 30.0)
    network.record_outcome(AGENT, False, source="device")


async def _run(network: TrustNetwork) -> None:
    for _ in range(6):
        network.record_outcome(AGENT, True, weight=0.3, source="device")


async def _named_sources(network: TrustNetwork) -> None:
    for number, source in enumerate(SOURCES):
        network.record_outcome(AGENT, number % 3 != 0, weight=0.05 * (number + 1), source=source)


async def _removed(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    network.remove_agent(AGENT)


async def _reconciled(network: TrustNetwork) -> None:
    network.record_outcome(AGENT, True, source="device")
    assert network.reconcile(set()) == 1


async def _decayed(network: TrustNetwork) -> None:
    network.create_with_prior(AGENT, 5.0, 3.0)
    await network.save()
    network.decay_all()


@pytest.mark.parametrize(
    ("act", "expected"),
    [
        pytest.param(_dream_success, [CREATED, (AGENT, "outcome", "dream_consolidation")], id="dream"),
        pytest.param(_dream_penalty, [CREATED, (AGENT, "outcome", "dream_consolidation")], id="dream_penalty"),
        pytest.param(_crew_session, [CREATED, (AGENT, "outcome", "crew_session_outcome")], id="crew_session"),
        pytest.param(
            _crew_session_after_a_credit,
            [CREATED, (AGENT, "outcome", "device"), (AGENT, "outcome", "crew_session_outcome")],
            id="crew_session_after_a_credit",
        ),
        pytest.param(
            _identity_merge,
            [(OTHER, "created", ""), (OTHER, "outcome", "device"), CREATED, (AGENT, "merged", ""),
             (OTHER, "removed", "")],
            id="identity_merge",
        ),
        pytest.param(
            _two_records_into_one,
            [(OTHER, "created", ""), (OTHER, "outcome", "device"), (THIRD, "created", ""),
             (THIRD, "outcome", "device"), CREATED, (AGENT, "merged", ""), (OTHER, "removed", ""),
             (THIRD, "removed", "")],
            id="two_records_into_one",
        ),
        pytest.param(_hard_floor, [CREATED, (AGENT, "outcome", "device")], id="hard_floor"),
        pytest.param(_run, [CREATED, *[(AGENT, "outcome", "device")] * 6], id="run"),
        pytest.param(_named_sources, [CREATED, *[(AGENT, "outcome", source) for source in SOURCES]], id="named_sources"),
        pytest.param(_removed, [CREATED, (AGENT, "outcome", "device"), (AGENT, "removed", "")], id="removed"),
        pytest.param(_reconciled, [CREATED, (AGENT, "outcome", "device"), (AGENT, "removed", "")], id="reconciled"),
        pytest.param(_decayed, [CREATED, (AGENT, "unexplained", "")], id="decayed"),
    ],
)
async def test_replaying_the_rows_gives_the_saved_scores(
    tmp_path: Path, act: Act, expected: list[tuple[str, str, str]],
) -> None:
    network = await _started(tmp_path)
    try:
        await act(network)
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.agent_id, row.kind, row.source) for row in rows] == expected
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_restart_goes_on_with_the_history(tmp_path: Path) -> None:
    first = await _started(tmp_path)
    first.record_outcome(AGENT, True, source="system_qa")
    await first.stop()
    second = await _started(tmp_path)
    second.record_outcome(AGENT, False, source="device")
    await second.stop()

    rows = await _rows(tmp_path)
    assert [(row.seq, row.kind) for row in rows] == [(1, "created"), (2, "outcome"), (3, "outcome")]
    assert _replay(rows) == await _stored(tmp_path) == {AGENT: (3.0, 3.0)}


@pytest.mark.parametrize("ending", ["failure", "cancel"])
async def test_a_save_that_fails_leaves_scores_and_rows_in_agreement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ending: str,
) -> None:
    """What the file holds after the save broke off is what a crash at that moment would leave."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="system_qa")
        await network.save()
        earlier = await _stored(tmp_path)
        network.record_outcome(AGENT, True, source="device")
        original = network._db.executemany  # type: ignore[union-attr]
        entered = asyncio.Event()

        async def held(sql: str, rows: Any) -> Any:
            if "trust_history" in sql:
                entered.set()
                if ending == "failure":
                    raise sqlite3.OperationalError("disk I/O error (made by the test)")
                await asyncio.Event().wait()
            return await original(sql, rows)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "executemany", held)
            save = asyncio.create_task(network.save())
            reached = asyncio.create_task(entered.wait())
            try:
                await asyncio.wait({save, reached}, return_when=asyncio.FIRST_COMPLETED)
            finally:
                if ending == "cancel":
                    save.cancel()
                reached.cancel()
                ended = await asyncio.gather(save, reached, return_exceptions=True)
        assert entered.is_set() and isinstance(ended[0], (sqlite3.OperationalError, asyncio.CancelledError))

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == earlier

        await network.save()

        rows = await _rows(tmp_path)
        assert [row.seq for row in rows] == [1, 2, 3]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_an_outcome_recorded_during_a_save_waits_whole_for_the_next_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="system_qa")
        original = network._db.execute  # type: ignore[union-attr]

        async def credited_meanwhile(sql: str, parameters: Any = ()) -> Any:
            if sql.startswith("DELETE FROM trust_scores"):
                network.record_outcome(OTHER, True, source="device")
            return await original(sql, parameters)

        with monkeypatch.context() as patched:
            patched.setattr(network._db, "execute", credited_meanwhile)
            await network.save()

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == {AGENT: (3.0, 2.0)}

        await network.save()

        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == {AGENT: (3.0, 2.0), OTHER: (3.0, 2.0)}
    finally:
        await network.stop()


def _fail_after_the_commit(patched: pytest.MonkeyPatch, network: TrustNetwork) -> None:
    """The next commit takes effect and reports a failure."""
    original = network._db.commit  # type: ignore[union-attr]

    async def commit() -> None:
        await original()
        patched.setattr(network._db, "commit", original)
        raise OSError("commit outcome not known (made by the test)")

    patched.setattr(network._db, "commit", commit)


async def test_a_commit_that_reports_a_failure_writes_no_row_twice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            with pytest.raises(OSError, match="made by the test"):
                await network.save()

        await network.save()

        rows = await _rows(tmp_path)
        assert [row.seq for row in rows] == [1, 2]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_crew_session_outcome_with_an_unknown_commit_has_one_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    network = await _started(tmp_path)
    try:
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            assert (await network.record_outcome_once(_effect())).disposition == "applied"
        network.record_outcome(AGENT, True, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


async def test_a_crew_session_outcome_without_its_row_is_not_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def refuse(_sql: str, _rows: Any) -> None:
        raise sqlite3.OperationalError("disk I/O error (made by the test)")

    network = await _started(tmp_path)
    try:
        with monkeypatch.context() as patched:
            patched.setattr(network._db, "executemany", refuse)
            with pytest.raises(sqlite3.OperationalError, match="made by the test"):
                await network.record_outcome_once(_effect())
        assert (await _rows(tmp_path), await _stored(tmp_path), _live(network)) == ([], {}, {})

        assert (await network.record_outcome_once(_effect())).disposition == "applied"

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


@pytest.mark.parametrize(
    ("path", "alpha"),
    [
        pytest.param("new", 3.75, id="new"),
        pytest.param("duplicate", 3.75, id="duplicate"),
        pytest.param("merge", 4.0, id="merge"),
    ],
)
async def test_the_other_durable_writers_save_the_waiting_rows_first(tmp_path: Path, path: str, alpha: float) -> None:
    """The file is read at once, with no save after the writer: a crash would leave exactly this."""
    network = await _started(tmp_path)
    try:
        if path == "duplicate":
            await network.record_outcome_once(_effect())
        network.record_outcome(AGENT, True, source="device")
        if path == "merge":
            network.record_outcome(OTHER, True, source="device")
            await network.merge_identity_records({OTHER: AGENT})
        else:
            await network.record_outcome_once(_effect())

        assert _live(network) == {AGENT: (alpha, 2.0)}
        assert _replay(await _rows(tmp_path)) == await _stored(tmp_path) == _live(network)
    finally:
        await network.stop()


@pytest.mark.parametrize("place", ["file", "copy"])
async def test_the_first_run_writes_a_baseline_row_for_each_score(tmp_path: Path, place: str) -> None:
    """``copy``: after unclean stops a ship has its scores in the Knowledge Store only, and warm boot brings them."""
    scores = {AGENT: (176.0, 2.0), OTHER: (5.0, 3.0)}
    if place == "file":
        async with aiosqlite.connect(str(tmp_path / "trust.db")) as old:
            await old.execute(
                "CREATE TABLE trust_scores (agent_id TEXT PRIMARY KEY, alpha REAL NOT NULL, beta REAL NOT NULL, "
                "updated TEXT NOT NULL)"
            )
            await old.executemany(
                "INSERT INTO trust_scores VALUES (?, ?, ?, 'old')", [(agent, *pair) for agent, pair in scores.items()],
            )
            await old.commit()

    for _start in range(2):
        network = await _started(tmp_path)
        try:
            if place == "copy":
                await _warm_boot(network, scores)
            await network.save()

            rows = await _rows(tmp_path)
            assert [(row.agent_id, row.kind) for row in rows] == [(AGENT, "baseline"), (OTHER, "baseline")]
            assert all(row.alpha_before is None and row.beta_before is None for row in rows)
            assert _replay(rows) == await _stored(tmp_path) == scores
        finally:
            await network.stop()


async def test_a_later_copy_that_differs_leaves_a_restored_row(tmp_path: Path) -> None:
    first = await _started(tmp_path)
    first.record_outcome(AGENT, True, source="device")
    await first.stop()

    second = await _started(tmp_path)
    try:
        await _warm_boot(second, {AGENT: (2.5, 2.0)})
        await second.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "restored"]
        assert _replay(rows) == await _stored(tmp_path) == {AGENT: (2.5, 2.0)}
    finally:
        await second.stop()


@pytest.mark.parametrize("place", ["in_memory", "in_the_file"])
async def test_a_score_that_moved_without_a_row_is_found(tmp_path: Path, place: str) -> None:
    """``in_the_file``: what a version without the history, or a hand, did between two starts."""
    network = await _started(tmp_path)
    try:
        network.record_outcome(AGENT, True, source="device")
        await network.save()
        if place == "in_memory":
            network.get_or_create(AGENT).alpha = 50.0
        else:
            await network.stop()
            async with aiosqlite.connect(str(tmp_path / "trust.db")) as hand:
                await hand.execute("UPDATE trust_scores SET alpha = 50.0")
                await hand.commit()
            network = await _started(tmp_path)

        network.record_outcome(AGENT, False, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert _kinds(rows) == ["created", "outcome", "unexplained", "outcome"]
        assert _replay(rows) == await _stored(tmp_path) == {AGENT: (50.0, 3.0)}
    finally:
        await network.stop()


async def test_a_new_ship_knows_its_whole_history(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        network.get_or_create(AGENT)
        network.create_with_prior(OTHER, 1.0, 3.0)
        network.record_outcome(THIRD, True, source="device")
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.agent_id, row.kind) for row in rows] == [
            (THIRD, "created"), (THIRD, "outcome"), (AGENT, "created"), (OTHER, "created"),
        ]
        assert _replay(rows) == {AGENT: (2.0, 2.0), OTHER: (1.0, 3.0), THIRD: (3.0, 2.0)}
    finally:
        await network.stop()


async def test_scores_and_ranks_are_the_same_with_and_without_the_history(tmp_path: Path) -> None:
    """Without: a network with no store keeps no history. The first figure is worked out by hand."""
    with_history, without = await _started(tmp_path), TrustNetwork()
    try:
        for network in (with_history, without):
            for _ in range(5):
                network.record_outcome(AGENT, True, source="device")
            network.create_with_prior(OTHER, 1.0, 30.0)
            network.record_outcome(OTHER, False)
            network.record_outcome(OTHER, True, weight=0.5)
            await network.save()
            network.record_outcome(THIRD, False, weight=0.3)
            network.remove_agent(THIRD)
            network.record_outcome(AGENT, False, weight=0.2)

        assert with_history.raw_scores() == without.raw_scores()
        assert _live(with_history)[AGENT] == (5.25, 2.2)  # 2 + 1 + 0.75 + 0.5 + 0.5 + 0.5, and 2 + 0.2
        seen = [
            [(e.agent_id, e.success, e.old_score, e.new_score, e.weight, e.dampening_factor, e.floor_hit)
             for e in network.get_recent_events()]
            for network in (with_history, without)
        ]
        assert seen[0] == seen[1] and len(seen[0]) == 9
        for agent in (AGENT, OTHER, THIRD):
            assert Rank.from_trust(with_history.get_score(agent)) is Rank.from_trust(without.get_score(agent))
    finally:
        await with_history.stop()


async def test_a_row_says_what_the_outcome_was(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        network.record_outcome(
            AGENT, True, weight=0.5, intent_type="run_check", episode_id="ep-9", verifier_id="verifier-1",
            source="system_qa",
        )
        network.record_outcome(AGENT, False)
        _dream(network, OTHER)
        await network.save()

        rows = await _rows(tmp_path)
        assert [(row.kind, row.source, row.intent_type, row.success, row.weight, row.verifier_id) for row in rows] == [
            ("created", "", "", None, None, ""),
            ("outcome", "system_qa", "run_check", 1, 0.5, "verifier-1"),
            ("outcome", "unnamed", "", 0, 1.0, ""),
            ("created", "", "", None, None, ""),
            ("outcome", "dream_consolidation", "", 1, 0.1, ""),
        ]
        assert [json.loads(row.reference_ids or "[]") for row in rows] == [[], ["ep-9"], [], [], ["ep-1", "ep-2"]]
        assert {row.rules_version for row in rows} == {1}
        assert all(row.at > 1_700_000_000.0 for row in rows)
        assert [event.source for event in network.get_recent_events()] == ["system_qa", "unnamed", "dream_consolidation"]
    finally:
        await network.stop()


async def test_a_merge_with_an_unknown_commit_leaves_rows_that_still_explain_the_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file holds the merged scores, memory the earlier ones, and the next save puts memory over the file.

    The one gap in a chain: the target's next row does not know where the merge left it, and says so.
    """
    network = await _started(tmp_path)
    try:
        network.create_with_prior(AGENT, 5.0, 2.0)
        network.record_outcome(OTHER, True, weight=0.4, source="device")
        await network.save()
        earlier = _live(network)
        with monkeypatch.context() as patched:
            _fail_after_the_commit(patched, network)
            with pytest.raises((OSError, sqlite3.OperationalError)):
                await network.merge_identity_records({OTHER: AGENT})
        assert set(await _stored(tmp_path)) == {AGENT} and _live(network) == earlier  # premise

        await network.save()

        assert _replay(await _rows(tmp_path), gaps=1) == await _stored(tmp_path) == earlier
    finally:
        await network.stop()


async def test_a_page_that_sqlite_cannot_be_asked_for_is_refused(tmp_path: Path) -> None:
    network = await _started(tmp_path)
    try:
        for page in ({"limit": 0}, {"limit": 2**63}, {"before": 0}, {"before": 2**63}):
            with pytest.raises(ValueError, match="trust_history_page_invalid"):
                await network.read_history(AGENT, **page)
        assert await network.read_history(AGENT, before=2**63 - 1) == []
    finally:
        await network.stop()


def _app(runtime: SimpleNamespace) -> FastAPI:
    app = FastAPI()
    app.include_router(agents_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    app.dependency_overrides[require_crew_scope] = lambda: None
    return app


def _client(app: FastAPI) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_the_route_answers_503_without_a_trust_network() -> None:
    async with _client(_app(SimpleNamespace(vessel_clock=None))) as client:
        page = await client.get(f"/api/agent/{AGENT}/trust-history")

    assert (page.status_code, page.json()) == (503, {"detail": "trust_network_unavailable"})


async def test_the_route_gives_no_operating_time_before_the_ledger_is_loaded(tmp_path: Path) -> None:
    """A clock that has not started has an empty ledger, and would give the wall time back as operating time."""
    network = await _started(tmp_path)
    try:
        network.restore_record(AGENT, 5.0, 3.0)
        await network.save()
        async with _client(_app(SimpleNamespace(trust_network=network, vessel_clock=VesselClock()))) as client:
            page = await client.get(f"/api/agent/{AGENT}/trust-history")

        assert page.status_code == 200
        assert [(row["seq"], row["active_at"]) for row in page.json()["changes"]] == [(1, None)]
    finally:
        await network.stop()


async def test_the_route_gives_the_changes_newest_first_and_no_reference(tmp_path: Path) -> None:
    """Three rows are saved and one waits for the next save. A page is ``limit`` rows, and ``before`` starts the next."""

    def refuse() -> None:
        raise HTTPException(status_code=401)

    network = await _started(tmp_path)
    clock = SimpleNamespace(to_active=lambda at: at - 100.0, ready=True)
    app = _app(SimpleNamespace(trust_network=network, vessel_clock=clock))
    path = f"/api/agent/{AGENT}/trust-history"
    try:
        for source in ("system_qa", "system_qa", "device"):
            network.record_outcome(
                AGENT, True, intent_type="run_check", episode_id="private-1", verifier_id="private-2", source=source,
            )
            if source == "system_qa":
                await network.save()
        async with _client(app) as client:
            page = await client.get(path, params={"limit": 2})
            assert page.status_code == 200
            body = page.json()
            assert [(row["seq"], row["source"]) for row in body["changes"]] == [(4, "device"), (3, "system_qa")]
            assert all(row["active_at"] == row["at"] - 100.0 for row in body["changes"])
            assert set(body["rules"]) == {"1"} and body["agent_id"] == AGENT
            assert "private" not in page.text
            rest = (await client.get(path, params={"before": 3})).json()["changes"]
            assert [(row["seq"], row["kind"]) for row in rest] == [(2, "outcome"), (1, "created")]
            assert [(await client.get(path, params={"limit": n})).status_code for n in (0, 500, 501)] == [422, 200, 422]
            keys = (0, 2**63 - 1, 2**63)
            assert [(await client.get(path, params={"before": n})).status_code for n in keys] == [422, 200, 422]
            unknown = await client.get("/api/agent/nobody/trust-history")
            assert (unknown.status_code, unknown.json()["changes"]) == (200, [])
            app.dependency_overrides[require_crew_scope] = refuse
            assert (await client.get(path)).status_code == 401
    finally:
        await network.stop()
