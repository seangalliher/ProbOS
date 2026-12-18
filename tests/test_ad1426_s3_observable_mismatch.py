"""AD-1426 S3 (#2074): an AD-583f observable-state mismatch is written to the belief shadow ledger, a row per post.

Where a step crosses a store or a service, the real one is used: the Ward Room schema in an in-memory aiosqlite
database read by a real ``ThreadManager``, a real ``ThreadEchoAnalyzer``, ``ObservableStateVerifier`` and
``TrustStateProvider`` over a real ``TrustNetwork``, and a real ``BeliefShadowStore`` under tmp_path.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

import probos.cognitive.belief_shadow as belief_shadow_module
from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.belief_shadow import BeliefShadowRecorder, build_belief_shadow
from probos.cognitive.belief_shadow_store import BELIEF_SHADOW_DB, BeliefShadowStore
from probos.cognitive.contradiction_detector import Contradiction
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.observable_state import ObservableStateVerifier, TrustStateProvider, VerificationResult
from probos.config import BeliefRevisionConfig, SystemConfig, WardRoomConfig
from probos.consensus.trust import TrustNetwork
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.ward_room._helpers import check_and_trace_echo
from probos.ward_room.messages import MessageStore
from probos.ward_room.models import _SCHEMA
from probos.ward_room.thread_echo import ThreadEchoAnalyzer
from probos.ward_room.threads import ThreadManager

_COGNITIVE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive"
_A, _B, _C = "agent-a", "agent-b", "agent-c"
_SOURCE = "crew trust is declining across the whole ship"
_NOW = 1_000.0
_PEERS = [{"author_id": _B}]
_WRITERS = frozenset({"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"})


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()[:16]


def _reply(i: int) -> str:
    return f"agreed {_SOURCE} {i}"


class _Events:
    """The Ward Room's emitter: keeps each (event type, payload)."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, event_type: Any, data: dict) -> None:
        self.calls.append((getattr(event_type, "value", event_type), data))


class _Counting:
    """A ConnectionFactory over the real one that counts its connections and can refuse them."""

    def __init__(self) -> None:
        self.connects = 0
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        self.connects += 1
        if self.refuse:
            raise OSError("AD-1426 S3 test: the disk is gone")
        return await default_factory.connect(db_path)


class _Held(_Counting):
    """A counting factory whose next connection, once ``hold`` is set, waits until ``release`` is set."""

    def __init__(self) -> None:
        super().__init__()
        self.hold = False
        self.entered = asyncio.Event()
        self.release = asyncio.Event()

    async def connect(self, db_path: str) -> Any:
        if self.hold:
            self.hold = False
            self.entered.set()
            await self.release.wait()
        return await super().connect(db_path)


class _Linked:
    """Stands in for ``EpisodicMemory.link_contradiction``: every link is new."""

    async def link_contradiction(self, older_id: str, newer_id: str) -> bool:
        return True


async def _recorder(root: Path, factory: Any = None) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory, wall_fn=lambda: _NOW)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: _NOW), store


def _trust() -> TrustNetwork:
    trust = TrustNetwork(prior_alpha=2.0, prior_beta=2.0, decay_rate=0.999)
    for agent in (_A, _B, _C):
        trust.create_with_prior(agent, 3.0, 2.0)  # 0.6 each: no score below 0.3, so "declining" is false
    return trust


def _result(claim: Any, verified: Any, *, provider: Any = "trust", confidence: Any = 0.7) -> VerificationResult:
    return VerificationResult(provider_name=provider, claim_text=claim, verified=verified, ground_truth_summary="SECRET-SUMMARY", confidence=confidence)


async def _thread(db: aiosqlite.Connection, authors: int = 3, same: bool = False) -> None:
    """Thread t-1 by agent-a, then one reply p-i by agent-i for each further author, each repeating its claim
    (with ``same``, each reply's text equals the thread's)."""
    await db.executescript(_SCHEMA)
    await db.execute(
        "INSERT INTO channels (id, name, channel_type, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
        ("ch-1", "operations", "department", "system", 1.0),
    )
    await db.execute(
        "INSERT INTO threads (id, channel_id, author_id, title, body, created_at, last_activity, author_callsign) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        ("t-1", "ch-1", _A, "Trust", _SOURCE, 10.0, 10.0, "Alpha"),
    )
    for i in range(1, authors):
        await db.execute(
            "INSERT INTO posts (id, thread_id, author_id, body, created_at, author_callsign) VALUES (?, ?, ?, ?, ?, ?)",
            (f"p-{i}", "t-1", f"agent-{i}", _SOURCE if same else _reply(i), 10.0 + i, f"Crew{i}"),
        )
    await db.commit()


def _bind(service: Any, db: aiosqlite.Connection, trust: TrustNetwork, recorder: Any) -> None:
    service.set_echo_services(
        thread_echo_analyzer=ThreadEchoAnalyzer(ThreadManager(db=db, emit_fn=_Events())),
        observable_state_verifier=ObservableStateVerifier([TrustStateProvider(trust)]),
        belief_shadow=recorder,
    )


# --- the seam: service -> helper -> analyzer -> verifier -> provider -> recorder -> ledger ---------------------------


@pytest.mark.parametrize("service_cls", [ThreadManager, MessageStore])
async def test_an_echo_mismatch_writes_one_row_per_post_and_moves_no_trust(tmp_path: Path, service_cls: type) -> None:  # C1
    recorder, store = await _recorder(tmp_path)
    trust = _trust()
    raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        service = service_cls(db=db, emit_fn=events)
        _bind(service, db, trust, recorder)
        await service._check_echo_trace(_PEERS, "t-1", "ch-1")
    rows = await store.read()
    assert [(r.trigger_kind, r.hook, r.target_kind, r.target_id, r.holder, r.evidence_ids) for r in rows] == [
        ("ad583f_observable_mismatch", "none", "ward_room_post", "t-1", _A, ("trust",)),
        ("ad583f_observable_mismatch", "none", "ward_room_post", "p-1", "agent-1", ("trust",)),
        ("ad583f_observable_mismatch", "none", "ward_room_post", "p-2", "agent-2", ("trust",)),
    ]
    assert [r.detail for r in rows] == [
        {"thread_id": "t-1", "claim_digest": _digest(claim), "provider_confidence": 0.7} for claim in (_SOURCE, _reply(1), _reply(2))
    ]
    assert all((r.confidence_before, r.confidence_would_be, r.would_auto_supersede, r.recorded_wall) == (None, None, None, _NOW) for r in rows)
    assert [name for name, _ in events.calls] == ["ward_room_echo_detected", "observable_state_mismatch"]
    assert trust.raw_scores() == raw_before  # Watchman rule 5: nobody gains or loses trust for the mismatch
    assert len(trust.get_recent_events()) == events_before


@pytest.mark.parametrize(
    ("authors", "same", "failed", "expected"),
    [(3, False, 3, 3), (12, False, 10, 10), (12, True, 10, 12), (48, True, 10, 48)],
)
async def test_the_same_mismatch_seen_again_adds_no_row_and_no_ledger_connection(tmp_path: Path, authors: int, same: bool, failed: int, expected: int) -> None:  # C2
    counting = _Counting()
    recorder, store = await _recorder(tmp_path, counting)
    counting.connects = 0
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db, authors, same)
        threads = ThreadManager(db=db, emit_fn=events)
        _bind(threads, db, _trust(), recorder)
        await threads._check_echo_trace(_PEERS, "t-1", "ch-1")
        assert counting.connects == 1  # the first sighting: one append
        for _ in range(4):
            await threads._check_echo_trace(_PEERS, "t-1", "ch-1")
        assert counting.connects == 1  # four repeats: every key is written, so no row and no connection
    mismatches = [data for name, data in events.calls if name == "observable_state_mismatch"]
    assert len(mismatches) == 5  # the event path runs each time
    assert {data["claims_failed"] for data in mismatches} == {failed}  # the verifier checks at most 10 claims (max_claims)
    assert len(await store.read()) == expected  # one row per kept claim post: the cap bounds the results, not the rows


async def test_off_the_same_trace_emits_the_same_events_and_alerts_and_creates_no_file(tmp_path: Path) -> None:  # C3
    off = await build_belief_shadow(BeliefRevisionConfig(), data_dir=tmp_path / "off", records_store=None)
    assert off is None
    armed, store = await _recorder(tmp_path)
    seen = []
    for recorder in (off, armed):
        events, router = _Events(), SimpleNamespace(deliver_bridge_alert=AsyncMock())
        async with aiosqlite.connect(":memory:") as db:
            await _thread(db)
            await check_and_trace_echo(
                ThreadEchoAnalyzer(ThreadManager(db=db, emit_fn=_Events())),
                ObservableStateVerifier([TrustStateProvider(_trust())]),
                events,
                BridgeAlertService(clock=lambda: 1000.0),
                router,
                thread_id="t-1",
                channel_id="ch-1",
                peer_matches=_PEERS,
                belief_shadow=recorder,
            )
        seen.append((events.calls, [call.args[0].alert_type for call in router.deliver_bridge_alert.await_args_list]))
    assert seen[0] == seen[1]  # the same events, payloads and alerts, in the same order
    assert seen[0][1] == ["ward_room_echo_detected", "observable_state_mismatch"]
    assert not (tmp_path / "off").exists()
    assert len(await store.read()) == 3


# --- the recorder -------------------------------------------------------------------------------------------------


async def test_only_a_false_verdict_on_a_kept_post_gives_a_row(tmp_path: Path) -> None:  # C4
    recorder, store = await _recorder(tmp_path)
    posts = [("p-1", _A, "claim one"), ("p-2", _B, "claim one"), ("", _A, "claim one"), (7, _A, "claim one"), ("p-3", _C, "claim three"), ("p-4", 42, "claim four")]
    results = [
        _result("claim one", False),  # two kept posts hold it: two rows
        _result("claim one", False),  # the same result again in one trace: no further row
        _result("claim three", None),  # undecided
        _result("claim three", True),  # confirmed
        _result("claim three", False, provider=""),  # no provider name
        _result("claim three", False, provider=None),
        _result(["claim three"], False),  # a claim that is not a str
        _result("claim four", False),  # an author id that is not a str: holder ""
        _result("claim nowhere", False),  # no post holds it
    ]
    assert await recorder.record_observable_mismatch(results, thread_id="t-1", claim_posts=posts) == 3
    assert [(r.target_id, r.holder) for r in await store.read()] == [("p-1", _A), ("p-2", _B), ("p-4", "")]
    assert await recorder.record_observable_mismatch([], thread_id="t-1", claim_posts=posts) == 0
    assert await recorder.record_observable_mismatch([_result("claim three", False)], thread_id="t-1", claim_posts=[]) == 0


@pytest.mark.parametrize(
    ("confidence", "stored"),
    [(float("nan"), None), (float("inf"), None), (-float("inf"), None), (10**400, None), ("0.875", None), (b"0.875", None), (True, None), (None, None), (0.875, 0.875), (1, 1.0)],
)
async def test_a_confidence_that_is_not_a_finite_int_or_float_is_stored_as_null(tmp_path: Path, confidence: Any, stored: float | None) -> None:  # C5
    recorder, store = await _recorder(tmp_path)
    long_claim = "trust declining " * 62_500  # 1,000,000 characters
    long_post = "p-" + "x" * 100_000
    found = [_result(long_claim, False, confidence=confidence)]
    assert await recorder.record_observable_mismatch(found, thread_id=None, claim_posts=[(long_post, _A, long_claim)]) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    assert row.detail == {"thread_id": "", "claim_digest": _digest(long_claim), "provider_confidence": stored}
    assert row.target_id == long_post  # a long post id is stored whole
    stored_bytes = b"".join(path.read_bytes() for path in tmp_path.iterdir() if path.is_file())
    assert b"trust declining" not in stored_bytes  # the claim is hashed, never stored
    assert b"SECRET-SUMMARY" not in stored_bytes


@pytest.mark.parametrize("similarity", ["0.875", b"0.875", True])
async def test_a_numeric_string_or_bool_similarity_of_an_episode_pair_is_stored_as_null(tmp_path: Path, similarity: Any) -> None:  # C6
    recorder, store = await _recorder(tmp_path)
    found = [Contradiction("ep-1", "ep-2", "read_file", _A, "success", "failure", similarity, description="d")]
    assert await recorder.record_episode_contradictions(found, episodic_memory=_Linked()) == 1  # type: ignore[arg-type]
    [row] = await store.read()
    assert row.detail["similarity"] is None


async def test_a_failed_write_keeps_no_key_and_an_exception_gives_zero(tmp_path: Path, caplog: Any) -> None:  # C7
    counting = _Counting()
    recorder, store = await _recorder(tmp_path, counting)
    posts = [("p-1", _A, "claim one")]
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        counting.refuse = True
        assert await recorder.record_observable_mismatch([_result("claim one", False)], thread_id="t-1", claim_posts=posts) == 0
        counting.refuse = False
        assert await recorder.record_observable_mismatch([_result("claim one", False)], thread_id="t-1", claim_posts=posts) == 1
        assert await recorder.record_observable_mismatch([object()], thread_id="t-1", claim_posts=posts) == 0  # type: ignore[list-item]
        assert await recorder.record_observable_mismatch([_result("claim two", False)], thread_id="t-1", claim_posts=[("p-2", _A)]) == 0  # type: ignore[list-item]
    assert [r.target_id for r in await store.read()] == ["p-1"]  # the refused sighting was written at the next one
    assert caplog.text.count("the AD-583f mismatches of one echo trace were not recorded") == 2


async def test_the_recorder_keeps_at_most_the_cap_of_keys_and_forgets_the_oldest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # C8
    monkeypatch.setattr(belief_shadow_module, "_SEEN_MISMATCH_CAP", 2)
    recorder, store = await _recorder(tmp_path)
    for post in ("p-1", "p-2", "p-3", "p-1"):
        assert await recorder.record_observable_mismatch([_result("c", False)], thread_id="t-1", claim_posts=[(post, _A, "c")]) == 1
    assert await recorder.record_observable_mismatch([_result("c", False)], thread_id="t-1", claim_posts=[("p-3", _A, "c")]) == 0
    assert [r.target_id for r in await store.read()] == ["p-1", "p-2", "p-3", "p-1"]


async def test_an_overlapping_trace_waits_for_the_write_in_flight_and_adds_no_row(tmp_path: Path) -> None:  # C12
    held = _Held()
    recorder, store = await _recorder(tmp_path, held)
    held.connects = 0
    found = [_result(claim, False) for claim in (_SOURCE, _reply(1), _reply(2))]
    posts = [("t-1", _A, _SOURCE), ("p-1", "agent-1", _reply(1)), ("p-2", "agent-2", _reply(2))]
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        messages = MessageStore(db=db, emit_fn=_Events())
        _bind(messages, db, _trust(), recorder)
        held.hold = True
        first = asyncio.create_task(messages._check_echo_trace(_PEERS, "t-1", "ch-1"))
        await asyncio.wait_for(held.entered.wait(), 5)  # a guard against a hang only: the first trace's append is held
        second = asyncio.create_task(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts))
        await asyncio.sleep(0)  # the second call runs to its first suspension while the first write is held
        held.release.set()
        await first
        assert await second == 0  # it waited for the write in flight, then found every key written
        assert held.connects == 1  # one append in all: the second call opened no ledger connection
    assert [r.target_id for r in await store.read()] == ["t-1", "p-1", "p-2"]


async def test_a_call_cancelled_at_its_write_keeps_no_key_and_the_next_call_writes(tmp_path: Path) -> None:  # C13
    held = _Held()
    recorder, store = await _recorder(tmp_path, held)
    found, posts = [_result("claim one", False)], [("p-1", _A, "claim one")]
    held.hold = True
    first = asyncio.create_task(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts))
    await asyncio.wait_for(held.entered.wait(), 5)  # a guard against a hang only
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first  # a cancellation propagates
    assert await asyncio.wait_for(recorder.record_observable_mismatch(found, thread_id="t-1", claim_posts=posts), 5) == 1
    assert [r.target_id for r in await store.read()] == ["p-1"]


# --- wiring: the real boot binds the runtime's recorder with the echo services --------------------------------------


@pytest.mark.parametrize("armed", [True, False])
async def test_a_boot_with_the_ward_room_binds_the_runtime_recorder_into_both_services(tmp_path: Path, armed: bool) -> None:  # C9
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=armed), ward_room=WardRoomConfig(enabled=True))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.belief_shadow, BeliefShadowRecorder) is armed
        assert rt.ward_room._threads._thread_echo_analyzer is not None  # premise: finalize_startup bound the echo services
        assert rt.ward_room._threads._belief_shadow is rt.belief_shadow
        assert rt.ward_room._messages._belief_shadow is rt.belief_shadow
        assert (tmp_path / "data" / BELIEF_SHADOW_DB).exists() is armed
    finally:
        await rt.stop()


async def test_a_post_before_the_bind_runs_no_trace_and_records_nothing(tmp_path: Path) -> None:  # C10
    recorder, store = await _recorder(tmp_path)  # built, as ProbOSRuntime.start builds it, and not yet bound
    events = _Events()
    async with aiosqlite.connect(":memory:") as db:
        await _thread(db)
        await ThreadManager(db=db, emit_fn=events)._check_echo_trace(_PEERS, "t-1", "ch-1")
    assert events.calls == []
    assert await store.read() == []


# --- static: the recorder writes no trust or confidence, and the trust provider only reads ------------------------


def test_the_recorder_and_the_trust_provider_call_no_trust_or_confidence_writer() -> None:  # C11
    tree = ast.parse((_COGNITIVE / "belief_shadow.py").read_text(encoding="utf-8"))
    [method] = [n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "record_observable_mismatch"]
    called = {n.func.attr for n in ast.walk(method) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "append" in called
    assert not called & _WRITERS, called & _WRITERS
    tree = ast.parse((_COGNITIVE / "observable_state.py").read_text(encoding="utf-8"))
    [provider] = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == "TrustStateProvider"]
    on_trust = {
        n.func.attr for n in ast.walk(provider)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "_trust"
    }
    assert on_trust == {"all_scores"}  # the provider reads trust and writes none
