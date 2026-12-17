"""AD-1393 S3a (#1973): the shadow attention policy, its table and its two hooks; dispatch is the same on or off.

P tests use the pure policy and ledger with explicit times. A real ``CognitiveJournal`` on ``tmp_path`` is read back
through a second connection. The router is built as ``tests/test_bf236_dispatch_dedup_gate.py`` builds it and the
proactive loop as ``tests/test_duty_schedule.py`` does. No LLM runs, nothing sleeps, no live data is read.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiosqlite
import pytest

from probos.cognitive import crew_attention_policy as policy_module
from probos.cognitive import crew_attention_shadow as shadow_module
from probos.cognitive.crew_attention_policy import (
    PARAMS_VERSION,
    AttentionLedger,
    AttentionPolicy,
    Decision,
    ShadowParams,
    WouldBe,
    shadow_row,
    would_be_from_cause,
    would_be_from_row,
)
from probos.cognitive.crew_attention_shadow import CrewAttentionShadow
from probos.cognitive.cycle_cause import classify_cause
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.duty_schedule import DutyScheduleTracker
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_crew_attention_shadow, finalize_startup
from probos.substrate.agent import BaseAgent
from probos.types import IntentMessage
from probos.ward_room_router import WardRoomRouter

P = ShadowParams()


def _wb(at: float, cause: str, *, agent: str = "a1", sub_kind: str = "", thread: str = "", author: str = "") -> WouldBe:
    return WouldBe(at=at, agent_id=agent, cause=cause, sub_kind=sub_kind, thread_id=thread, trigger_author_id=author)


def _run(policy: AttentionPolicy, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
    decision = policy.evaluate(ledger, would_be)
    ledger.record(would_be, decision)
    return decision


def _fresh(params: ShadowParams = P) -> tuple[AttentionPolicy, AttentionLedger]:
    return AttentionPolicy(params), AttentionLedger(params)


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


async def _shadow_rows(tmp_path: Path) -> list[dict[str, Any]]:
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM crew_attention_shadow ORDER BY at, rowid")
        return [dict(row) for row in await cursor.fetchall()]


def _notice(agent: str, *, author: str = "a0", captain: bool = False, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": author, "is_captain": captain, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p1",
    })


class _DropAll(AttentionPolicy):
    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        return Decision("drop", "test_drop_all")


class _Raising(AttentionPolicy):
    def evaluate(self, ledger: AttentionLedger, would_be: WouldBe) -> Decision:
        raise RuntimeError("policy raised")


class _StuckJournal(CognitiveJournal):
    """A journal whose write waits on an event nobody sets."""

    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        await asyncio.Event().wait()
        return 0


def _variants() -> dict[str, Any]:
    stuck = _StuckJournal(db_path=None)
    return {
        "absent": None,
        "on": CrewAttentionShadow(journal=stuck),
        "drop_all": CrewAttentionShadow(journal=stuck, policy=_DropAll(P)),
        "raising": CrewAttentionShadow(journal=stuck, policy=_Raising(P)),
    }


# -- P: the pure policy and ledger -------------------------------------------------------------------------------


@pytest.mark.parametrize(("cause", "sub_kind"), [("priority", "captain"), ("priority", "dm"), ("call", "")])
def test_the_captain_a_dm_and_a_call_bypass_and_are_charged_to_priority(cause: str, sub_kind: str) -> None:
    policy, ledger = _fresh()
    for n in range(10):
        decision = _run(policy, ledger, _wb(float(n), cause, sub_kind=sub_kind))
        assert (decision.decision, decision.reason, decision.cls, decision.bucket) == ("admit", "bypass", "priority", "")
    assert ledger.spent("a1", "priority", 10.0) == 10 * P.priority_cost_tokens


def test_mentions_and_crew_dms_draw_on_a_small_bucket_that_refills() -> None:
    policy, ledger = _fresh()
    # One instant: the third finds exactly its cost in the bucket (admitted), the fourth none; an hour refills one cost.
    words = [_run(policy, ledger, _wb(0.0, "priority", sub_kind=("mention", "crew_dm")[n % 2])).reason
             for n in range(4)]
    assert words == ["priority_lane"] * 3 + ["priority_bucket"]
    assert ledger.spent("a1", "priority", 0.0) == 3 * P.priority_cost_tokens  # the deferred fourth is not charged
    assert _run(policy, ledger, _wb(3600.0, "priority", sub_kind="mention")).decision == "admit"


def test_reactions_draw_on_a_bucket_with_a_burst_of_five_that_refills() -> None:
    policy, ledger = _fresh()
    words = [_run(policy, ledger, _wb(float(n), "reaction", thread=f"t{n}")).reason for n in range(6)]
    assert words == ["reaction"] * 5 + ["reaction_bucket"]
    assert _run(policy, ledger, _wb(5.0 + 1200.0, "reaction", thread="t9")).decision == "admit"


def test_a_second_admitted_reaction_in_a_thread_within_the_window_is_deferred() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "reaction", thread="t")).decision == "admit"
    assert _run(policy, ledger, _wb(600.0, "reaction", thread="t")).reason == "once_per_thread"
    assert _run(policy, ledger, _wb(601.0, "reaction", thread="t")).decision == "admit"


def test_a_reaction_to_an_agents_reaction_goes_to_digest_and_to_the_captain_does_not() -> None:
    policy, ledger = _fresh()
    _run(policy, ledger, _wb(0.0, "reaction", agent="a2", thread="t"))
    assert _run(policy, ledger, _wb(10.0, "reaction", agent="a1", thread="t", author="a2")).reason == "reaction_to_reaction"
    _run(policy, ledger, _wb(15.0, "reaction", agent="captain", thread="t"))  # a would-be keyed by the Captain's id
    assert _run(policy, ledger, _wb(20.0, "reaction", agent="a3", thread="t", author="captain")).decision == "admit"
    assert _run(policy, ledger, _wb(700.0, "reaction", agent="a4", thread="t", author="a2")).decision == "admit"


def test_a_thread_past_the_loop_signature_drops_reactions() -> None:
    policy, ledger = _fresh()
    for n in range(P.loop_max_notices):
        _run(policy, ledger, _wb(float(n), "reaction", agent=f"x{n}", thread="loop"))
    assert _run(policy, ledger, _wb(30.0, "reaction", agent="late", thread="loop")).reason == "loop_signature"
    assert _run(policy, ledger, _wb(30.0 + P.loop_window_seconds, "reaction", agent="later", thread="loop")).decision != "drop"


def test_free_time_is_admitted_at_the_floor_or_borrowing_and_a_game_bypasses() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "free")).reason == "free_floor"
    assert _run(policy, ledger, _wb(1.0, "free")).reason == "free_borrow"
    for n in range(9):
        _run(policy, ledger, _wb(2.0 + n, "duty"))
    assert _run(policy, ledger, _wb(20.0, "free")).reason == "free_floor"
    game = _run(policy, ledger, _wb(21.0, "free", sub_kind="game"))
    assert (game.decision, game.reason, game.cls) == ("admit", "bypass", "free")


def test_duty_is_admitted_and_an_other_cause_is_unclassed_and_uncharged() -> None:
    policy, ledger = _fresh()
    assert _run(policy, ledger, _wb(0.0, "duty")).reason == "duty"
    other = _run(policy, ledger, _wb(1.0, "other"))
    assert (other.decision, other.reason, other.cost_tokens) == ("admit", "unclassed", 0)
    assert ledger.total_spent("a1", 2.0) == P.proactive_cost_tokens


def test_spend_older_than_the_window_leaves_the_ledger() -> None:
    policy, ledger = _fresh()
    _run(policy, ledger, _wb(0.0, "duty"))
    assert ledger.spent("a1", "duty", P.spend_window_seconds) == P.proactive_cost_tokens
    assert ledger.spent("a1", "duty", P.spend_window_seconds + 1.0) == 0


@pytest.mark.parametrize("bad", [
    {"free_floor": 1.5}, {"reaction_cost_tokens": -1}, {"loop_max_notices": 0}, {"nope": 1},
    {"reaction_burst_tokens": 2.5},
    # Revision 3: a NaN, an infinite float and an int above the bound (each passes a plain `value < 0` test).
    {"free_floor": float("nan")}, {"spend_window_seconds": float("inf")},
    {"reaction_burst_tokens": policy_module.MAX_PARAMETER + 1},
])
def test_parameters_refuse_a_bad_value_or_override(bad: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        P.with_overrides(bad)
    assert P.with_overrides({"free_floor": 0.3}).free_floor == 0.3


def test_a_would_be_from_a_router_notice_round_trips_through_its_row() -> None:
    agent_post = would_be_from_cause(classify_cause(_notice("a1", author="a2")), agent_id="a1", at=5.0)
    captain_post = would_be_from_cause(classify_cause(_notice("a1", author="captain", captain=True)), agent_id="a1", at=6.0)
    assert (agent_post.cause, agent_post.thread_id, agent_post.trigger_post_id, agent_post.by_agent) == ("reaction", "t1", "p1", True)
    assert (captain_post.cause, captain_post.sub_kind, captain_post.by_agent) == ("priority", "captain", False)
    row = shadow_row(agent_post, Decision("admit", "reaction", "reaction", 7), seam="ward_room", params_version=PARAMS_VERSION)
    assert tuple(row) == policy_module.SHADOW_COLUMNS and row["params"] == "provisional-1"
    assert would_be_from_row(row) == agent_post


def test_a_thread_map_drops_its_oldest_key_past_the_bound(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(policy_module, "MAX_KEYS", 2)
    policy, ledger = _fresh()
    for n, thread in enumerate(("t1", "t2", "t3")):
        _run(policy, ledger, _wb(float(n), "reaction", agent=f"a{n}", thread=thread))
    assert ledger.thread_notices("t1", 3.0) == 0 and ledger.thread_notices("t3", 3.0) == 1


# -- S: the online shadow ----------------------------------------------------------------------------------------


def test_observe_buffers_one_row_with_the_decision_and_the_seam() -> None:
    shadow = CrewAttentionShadow(journal=CognitiveJournal(db_path=None), clock=lambda: 42.0)
    shadow.observe(_notice("a1"), seam="ward_room")
    shadow.observe(IntentMessage(intent="proactive_think", params={}), seam="proactive")  # no target agent
    assert shadow.stats() == {"observed": 1, "dropped": 0, "failures": 0, "written": 0, "lost": 0, "buffered": 1}


def test_observe_contains_a_raising_policy_and_logs_the_first_failure_at_warning(caplog: Any) -> None:
    shadow = CrewAttentionShadow(journal=CognitiveJournal(db_path=None), policy=_Raising(P))
    with caplog.at_level(logging.DEBUG, logger=shadow_module.__name__):
        shadow.observe(_notice("a1"), seam="ward_room")
        shadow.observe(_notice("a2"), seam="ward_room")
    assert shadow.stats()["failures"] == 2 and shadow.stats()["buffered"] == 0
    assert [r.levelno for r in caplog.records if r.name == shadow_module.__name__] == [logging.WARNING, logging.DEBUG]


async def test_flush_writes_the_rows_and_a_full_buffer_drops_its_oldest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(shadow_module, "MAX_BUFFERED_ROWS", 2)
    times = iter([1.0, 2.0, 3.0])
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        for agent in ("a1", "a2", "a3"):
            shadow.observe(_notice(agent), seam="ward_room")
        assert await shadow.flush() == 2
        unstarted = CrewAttentionShadow(journal=CognitiveJournal(db_path=None))
        unstarted.observe(_notice("a1"), seam="ward_room")
        await unstarted.flush()
    rows = await _shadow_rows(tmp_path)
    assert [(r["agent_id"], r["at"], r["seam"], r["decision"]) for r in rows] == [
        ("a2", 2.0, "ward_room", "admit"), ("a3", 3.0, "ward_room", "admit"),
    ]
    assert shadow.stats()["dropped"] == 1 and shadow.stats()["written"] == 2
    assert unstarted.stats()["lost"] == 1


# -- J: the journal's table ----------------------------------------------------------------------------------------


async def test_a_journal_from_before_s3a_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await journal.record(entry_id="e1", timestamp=1.0, agent_id="a1", total_tokens=5, correlation_id="c1")
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        await db.execute("DROP TABLE crew_attention_shadow")
        await db.commit()
    for _ in range(2):
        async with _journal(tmp_path) as journal:
            row = shadow_row(_wb(9.0, "duty"), Decision("admit", "duty", "duty", 1), seam="proactive", params_version="p")
            assert await journal.record_crew_attention_shadow([row]) == 1
            assert await journal.record_crew_attention_shadow([]) == 0
    async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
        journal_rows = await (await db.execute("SELECT COUNT(*) FROM journal")).fetchone()
        shadow_rows = await (await db.execute("SELECT COUNT(*) FROM crew_attention_shadow")).fetchone()
    assert (journal_rows[0], shadow_rows[0]) == (1, 2)
    assert await CognitiveJournal(db_path=None).record_crew_attention_shadow([row]) == 0


async def test_prune_applies_retention_and_the_row_cap_to_the_shadow_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = 1_800_000_000.0
    monkeypatch.setattr(time, "time", lambda: now)  # prune's cutoff; the test reads no clock
    async with _journal(tmp_path) as journal:
        rows = [shadow_row(_wb(at, "duty"), Decision("admit", "duty"), seam="proactive", params_version="p")
                for at in (now - 20 * 86400.0, now - 3.0, now - 2.0, now - 1.0)]
        await journal.record_crew_attention_shadow(rows)
        await journal.prune(retention_days=14, max_rows=0)
        after_retention = [r["at"] for r in await _shadow_rows(tmp_path)]
        await journal.prune(retention_days=0, max_rows=2)
    assert after_retention == [now - 3.0, now - 2.0, now - 1.0]
    assert [r["at"] for r in await _shadow_rows(tmp_path)] == [now - 2.0, now - 1.0]


# -- D: dispatch is the same with the shadow absent, on, dropping or raising --------------------------------------


def _router(shadow: Any) -> WardRoomRouter:
    config = MagicMock()
    config.ward_room.event_coalesce_ms = 200
    config.ward_room.max_thread_posts = 50
    ontology = MagicMock()
    ontology.get_agent_department.return_value = None
    router = WardRoomRouter(
        ward_room=MagicMock(), registry=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(),
        ontology=ontology, callsign_registry=MagicMock(), episodic_memory=None, event_emitter=MagicMock(),
        event_log=MagicMock(), config=config, proactive_loop=None, attention_shadow=shadow,
    )
    router._intent_bus.dispatch_async = AsyncMock(return_value=None)
    return router


async def _route(router: WardRoomRouter, *, captain: bool) -> list[tuple[Any, ...]]:
    """The notices this call dispatched: the mock's call list keeps the calls of earlier routings, so it is sliced."""
    already = len(router._intent_bus.dispatch_async.call_args_list)
    channel = SimpleNamespace(channel_type="ship", name="general")
    await asyncio.wait_for(router._route_to_agents(
        target_agent_ids=["a1", "a2", "a3"], is_captain=captain, is_agent_post=not captain, mentioned_agent_ids={"a3"},
        channel=channel, thread_id="t1", channel_id="c1", event_type="ward_room_post_created", title="T",
        author_id="captain" if captain else "a0", data={"post_id": "p1"}, thread_context="ctx", cooldown=0,
        current_round=0, round_participants=set(),
    ), timeout=5.0)
    return [(c.args[0].target_agent_id, c.args[0].intent, c.args[0].params, c.args[0].ttl_seconds, c.args[0].context)
            for c in router._intent_bus.dispatch_async.call_args_list[already:]]


async def test_router_dispatch_is_identical_with_the_shadow_absent_on_dropping_or_raising() -> None:
    seen: dict[str, list[tuple[Any, ...]]] = {}
    variants = _variants()
    for name, shadow in variants.items():
        router = _router(shadow)
        seen[name] = await _route(router, captain=True) + await _route(router, captain=False)
    assert len(seen["absent"]) == 6
    assert seen["on"] == seen["absent"] and seen["drop_all"] == seen["absent"] and seen["raising"] == seen["absent"]
    assert variants["on"].stats()["observed"] == 6 and variants["drop_all"].stats()["observed"] == 6
    assert variants["raising"].stats()["failures"] == 6


def _loop(shadow: Any) -> tuple[ProactiveCognitiveLoop, MagicMock]:
    loop = ProactiveCognitiveLoop(interval=120, cooldown=300)
    loop._duty_tracker = DutyScheduleTracker({})
    rt = MagicMock(spec=ProbOSRuntime)
    rt.episodic_memory = None
    rt.bridge_alerts = None
    rt.event_log = None
    rt.ward_room = AsyncMock()
    rt.ward_room.list_channels = AsyncMock(return_value=[])
    rt.ward_room.get_recent_activity = AsyncMock(return_value=[])
    if shadow is not None:
        rt.crew_attention_shadow = shadow
    loop._runtime = rt
    agent = MagicMock(spec=BaseAgent)
    agent.id = "scout-1"
    agent.agent_type = "scout"
    agent.confidence = 0.8
    agent.handle_intent = AsyncMock(return_value=MagicMock(success=True, result="[NO_RESPONSE]"))
    return loop, agent


async def test_proactive_think_is_identical_with_the_shadow_absent_on_dropping_or_raising() -> None:
    seen: dict[str, list[tuple[Any, ...]]] = {}
    variants = _variants()
    for name, shadow in variants.items():
        loop, agent = _loop(shadow)
        await asyncio.wait_for(loop._think_for_agent(agent, Rank.LIEUTENANT, 0.7), timeout=5.0)
        seen[name] = [(c.args[0].intent, c.args[0].target_agent_id, c.args[0].params["duty"], sorted(c.args[0].params))
                      for c in agent.handle_intent.call_args_list]
    assert len(seen["absent"]) == 1
    assert seen["on"] == seen["absent"] and seen["drop_all"] == seen["absent"] and seen["raising"] == seen["absent"]
    assert variants["on"].stats()["observed"] == 1 and variants["raising"].stats()["failures"] == 1


# -- W and E: the wiring, and across it --------------------------------------------------------------------------


@pytest.mark.parametrize("case", ["off", "on_without_journal", "on"])
async def test_the_wiring_builds_the_shadow_only_when_the_setting_is_true_and_a_journal_exists(
    case: str, tmp_path: Path,
) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = case != "off"
    spawned: list[tuple[asyncio.Task[Any], str]] = []
    async with _journal(tmp_path) as journal:
        runtime = SimpleNamespace(
            cognitive_journal=None if case == "on_without_journal" else journal,
            _spawn_background=lambda coro, name: spawned.append((asyncio.create_task(coro, name=name), name)),
        )
        shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
        for task, _ in spawned:
            task.cancel()
        await asyncio.gather(*(task for task, _ in spawned), return_exceptions=True)
    assert runtime.crew_attention_shadow is shadow
    assert (type(shadow) is CrewAttentionShadow) is (case == "on")
    assert [name for _, name in spawned] == (["crew-attention-shadow-flush"] if case == "on" else [])
    assert SystemConfig().cognitive_journal.crew_attention_shadow is False


async def test_a_captain_post_routed_by_the_router_lands_in_the_shadow_table(tmp_path: Path) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = True
    spawned: list[asyncio.Task[Any]] = []
    async with _journal(tmp_path) as journal:
        runtime = SimpleNamespace(
            cognitive_journal=journal,
            _spawn_background=lambda coro, name: spawned.append(asyncio.create_task(coro, name=name)),
        )
        shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
        for task in spawned:
            task.cancel()
        await asyncio.gather(*spawned, return_exceptions=True)
        await _route(_router(shadow), captain=True)
        assert await shadow.flush() == 3
    rows = await _shadow_rows(tmp_path)
    assert [(r["agent_id"], r["cause"], r["sub_kind"], r["decision"], r["reason"]) for r in rows] == [
        ("a1", "priority", "captain", "admit", "bypass"),
        ("a2", "priority", "captain", "admit", "bypass"),
        ("a3", "priority", "captain", "admit", "bypass"),
    ]
    assert {r["seam"] for r in rows} == {"ward_room"} and {r["thread_id"] for r in rows} == {"t1"}


def _calls(tree: ast.AST, name: str) -> list[ast.Call]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == name]


def test_startup_wires_the_shadow_before_the_proactive_loop_starts_and_hands_it_to_the_router() -> None:
    # The proactive loop's first cycle runs before its first sleep, as soon as finalize_startup next awaits after
    # start(); a shadow wired later would miss those thinks. Read from the function's own syntax tree, not its text.
    tree = ast.parse(inspect.getsource(finalize_startup))
    wiring = _calls(tree, "_wire_crew_attention_shadow")
    starts = [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Await) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
        and n.value.func.attr == "start" and getattr(n.value.func.value, "id", None) == "proactive_loop"
    ]
    top_level = [
        statement for statement in tree.body[0].body
        if isinstance(statement, ast.Assign) and statement.value in wiring
    ]
    handed = [kw.value for call in _calls(tree, "WardRoomRouter") for kw in call.keywords if kw.arg == "attention_shadow"]
    assert len(wiring) == 1 and len(starts) == 1
    assert [[target.id for target in statement.targets] for statement in top_level] == [["_attention_shadow"]]
    assert wiring[0].lineno < starts[0].lineno
    assert [getattr(value, "id", None) for value in handed] == ["_attention_shadow"]
