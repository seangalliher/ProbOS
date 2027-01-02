"""AD-1458 (#2316): an answer to a notice and a reply block are checked for newer posts before they are posted, unchanged.

Real objects: WardRoomService, WardRoomRouter, WardRoomPostPipeline, CognitiveJournal, ClaimCurrencyMonitor, the journal's
route, an agent's cycle with its model steps replaced, and for the proactive path the loop of ``bf934_world``. The clock is
set by the test.
"""

from __future__ import annotations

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

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig, WardRoomConfig
from probos.crew_profile import CallsignRegistry, Rank
from probos.cycle_trace import CycleIdRegistry, result_cycle_id
from probos.knowledge import claim_currency
from probos.knowledge.records_store import RecordsStore
from probos.routers import journal as journal_router
from probos.routers.deps import get_runtime
from probos.startup import finalize
from probos.types import DispatchAdmission, IntentMessage, IntentResult
from probos.ward_room.service import WardRoomService
from probos.ward_room_pipeline import WardRoomPostPipeline
from probos.ward_room_router import WardRoomRouter
from tests import bf934_world

START = 1_800_000_000.0
TUCKER = "tucker-0000000000000"
OBRIEN = "obrien-0000000000000"
OWN_ID = "3f0c6a1e-5b7d-4d2a-9c41-8e2f7a60b915"  # the agent's sovereign_id, which onboarding sets beside the slot's id
REPLY = "Coolant pressure on deck four held steady through the evening watch handover."
RECALLED = "I recall: the pipes on deck four ran warm. Source: direct, 2h ago."


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> float:
        return self.now


class _Tucker(CognitiveAgent):
    """A real cycle whose model steps are replaced; ``meanwhile`` is what happens aboard while it thinks."""

    agent_type = "training_officer"
    instructions = "AD-1458 test agent."
    meanwhile: Any = None

    async def _recall_relevant_memories(self, intent: Any, observation: dict) -> dict:
        return observation

    async def decide(self, observation: dict) -> dict:
        return {"llm_output": ""}

    async def act(self, decision: dict) -> dict:
        if self.meanwhile is not None:
            await self.meanwhile()
        return {"success": True, "result": REPLY}

    async def report(self, result: dict) -> dict:
        return {"success": True, "result": REPLY}


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await journal.start()
    try:
        yield journal
    finally:
        await journal.stop()


def _registry(agents: list[Any]) -> Any:
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
    return registry


@asynccontextmanager
async def _deck(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, mode: str = "count") -> AsyncIterator[SimpleNamespace]:
    """A Ward Room with a thread of the Captain's and one post of his in it, the router, and Tucker's real cycle."""
    wire = finalize._wire_reply_check
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    events: list[tuple[str, dict[str, Any]]] = []
    sent: list[IntentMessage] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    try:
        async with _journal(tmp_path) as journal:
            config = SystemConfig(ward_room=WardRoomConfig(reply_check=mode))
            vessel = SimpleNamespace(ward_room=ward_room, cognitive_journal=journal, config=config, claim_currency=None)
            monitor = wire(runtime=vessel, config=config)
            crew = [
                SimpleNamespace(id=TUCKER, agent_type="training_officer", is_alive=True, handle_intent=AsyncMock()),
                SimpleNamespace(id=OBRIEN, agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock()),
            ]
            registry = _registry(crew)
            callsigns = CallsignRegistry()
            callsigns.load_from_profiles()
            callsigns.bind_registry(registry)

            async def dispatch_async(intent: Any, **_kwargs: Any) -> DispatchAdmission:
                sent.append(intent)
                return DispatchAdmission(True, route="queue")

            bus = MagicMock()
            bus.dispatch_async = dispatch_async
            trust = MagicMock()
            trust.get_score.return_value = 0.95
            router = WardRoomRouter(
                ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
                callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
                config=config, notify_fn=None, claim_currency=monitor,
            )
            channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
            assert channel is not None  # made by WardRoomService.start
            for member in crew:
                await ward_room.subscribe(member.id, channel.id)
            await router.populate_membership_cache()
            # The agent's own runtime: what the cycle and the pipeline read, and no journal, so nothing else is written.
            runtime = SimpleNamespace(
                ward_room=ward_room, episodic_memory=None, ontology=None, cycle_registry=CycleIdRegistry(),
                claim_currency=vessel.claim_currency,
            )
            runtime.ward_room_post_pipeline = WardRoomPostPipeline(
                ward_room=ward_room, ward_room_router=None, proactive_loop=None, trust_network=None,
                callsign_registry=None, config=None, runtime=runtime,
            )
            agent = _Tucker(agent_id=TUCKER, runtime=runtime)
            agent._runtime = runtime
            agent.sovereign_id = OWN_ID
            thread = await ward_room.create_thread(
                channel.id, "captain", "Deck four", "What is on deck four today?", author_callsign="Captain",
            )
            await ward_room.create_post(thread.id, "captain", "And the coolant?", author_callsign="Captain")
            yield SimpleNamespace(
                clock=clock, events=events, sent=sent, ward_room=ward_room, journal=journal, vessel=vessel,
                monitor=monitor, router=router, agent=agent, thread=thread,
            )
    finally:
        await ward_room.stop()


async def _notice(deck: SimpleNamespace) -> IntentMessage:
    """The notice that the router makes for Tucker of the last post."""
    data = [data for name, data in deck.events if name == "ward_room_post_created"][-1]
    deck.sent.clear()
    await deck.router.route_event("ward_room_post_created", data)
    return next(intent for intent in deck.sent if intent.target_agent_id == TUCKER)


async def _answer(deck: SimpleNamespace, intent: IntentMessage, *authors: str, seconds: float = 40.0) -> Any:
    """Tucker's real cycle on ``intent``: it takes ``seconds``, and each of ``authors`` posts meanwhile."""

    async def meanwhile() -> None:
        deck.clock.now += seconds
        for n, author in enumerate(authors):
            post = await deck.ward_room.create_post(
                deck.thread.id, author.replace("-deleted", ""), f"Reading {n} from deck four.", author_callsign="Somebody",
            )
            if author.endswith("-deleted"):
                await deck.ward_room._threads._db.execute("UPDATE posts SET deleted = 1 WHERE id = ?", (post.id,))

    deck.agent.meanwhile = meanwhile
    return await deck.agent._run_cycle_bound_lifecycle(intent)


async def _bodies(ward_room: Any, thread_id: str, author_id: str, body: str = REPLY) -> list[str]:
    """The posts of ``author_id`` in the thread that say ``body``."""
    found = await ward_room.get_thread(thread_id)
    return [post["body"] for post in found["posts"] if post["author_id"] == author_id and post["body"] == body]


async def _rows(journal: CognitiveJournal) -> list[dict[str, Any]]:
    cursor = await journal._db.execute("SELECT * FROM ward_room_reads WHERE source = 'reply' ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


async def _get(vessel: SimpleNamespace, path: str) -> dict[str, Any]:
    app = FastAPI()
    app.include_router(journal_router.router)
    app.dependency_overrides[get_runtime] = lambda: vessel
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/journal" + path)
    assert response.status_code == 200, response.text
    return response.json()


# -- the answer to a notice ------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("authors", "outcome", "newer"), [
    pytest.param((), "fresh", 0, id="quiet"),
    pytest.param((OBRIEN, OBRIEN, OBRIEN), "stale", 3, id="three-arrived"),
    pytest.param((TUCKER, "system"), "fresh", 0, id="own-and-system"),
    pytest.param((OWN_ID,), "fresh", 0, id="own-by-the-other-id"),
    pytest.param((OBRIEN + "-deleted",), "fresh", 0, id="taken-back"),
])
async def test_a_reply_to_a_notice_is_checked_against_its_thread(
    authors: tuple[str, ...], outcome: str, newer: int,
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=claim_currency.__name__)
    async with _deck(tmp_path, monkeypatch) as deck:
        result = await _answer(deck, await _notice(deck), *authors)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        for n, author in enumerate(authors):  # premise: each post of the case is in the thread, under its author's id
            reading = f"Reading {n} from deck four."
            assert await _bodies(deck.ward_room, deck.thread.id, author.replace("-deleted", ""), reading) == [reading]
        (row,) = await _rows(deck.journal)
        assert (row["outcome"], row["items"], row["read_at"], row["at"]) == (outcome, newer, START, START + 40.0)
        assert (row["agent_id"], row["channel_id"], row["cycle_id"]) == (TUCKER, "", result_cycle_id(result))
        assert deck.monitor.tally() == {(claim_currency.EFFECT_REPLY, outcome): 1}
        deck.clock.now += 1
        body = await _get(deck.vessel, "/reply-checks")
    assert (body["mode"], body["replies"], body["stale"]) == ("count", 1, int(newer > 0))
    assert [(r["outcome"], r["newer_posts"], r["mean_seconds"]) for r in body["outcomes"]] == [(outcome, newer, 40.0)]
    said = [r.getMessage() for r in caplog.records if r.name == claim_currency.__name__]
    assert len(said) == int(newer > 0) and all("took=40.0s newer_posts=3" in line for line in said)


async def test_a_post_that_lands_while_the_router_reads_is_newer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        get_thread, landed = deck.ward_room.get_thread, []

        async def slow(*args: Any, **kwargs: Any) -> Any:
            found = await get_thread(*args, **kwargs)
            if not landed:
                landed.append(True)
                deck.clock.now += 5
                await deck.ward_room.create_post(deck.thread.id, OBRIEN, "It is warm.", author_callsign="O'Brien")
            return found

        deck.ward_room.get_thread = slow
        await _answer(deck, await _notice(deck), seconds=35.0)
        (row,) = await _rows(deck.journal)
    assert landed and (row["outcome"], row["items"], row["at"] - row["read_at"]) == ("stale", 1, 40.0)


async def test_a_reply_whose_context_nobody_noted_is_unknown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A notice from before a restart. What an outer context holds is not this reply's."""
    async with _deck(tmp_path, monkeypatch) as deck:
        intent = IntentMessage(
            intent="ward_room_notification", target_agent_id=TUCKER,
            params={"thread_id": deck.thread.id, "event_type": "ward_room_post_created", "was_mentioned": True},
        )
        with claim_currency.context_read_scope(START - 500):
            assert claim_currency.CURRENT_CONTEXT_READ.get() == START - 500  # premise: an outer context holds a time
            await _answer(deck, intent, OBRIEN)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        assert await _bodies(deck.ward_room, deck.thread.id, OBRIEN, "Reading 0 from deck four.")  # premise
        (row,) = await _rows(deck.journal)
    assert (row["outcome"], row["items"], row["read_at"]) == ("unknown", 0, None)


# -- a reply block of a proactive think --------------------------------------------------------------------------------


@pytest.mark.parametrize(("arrived", "own_answer", "outcome"), [
    pytest.param(0, False, "fresh", id="quiet"),
    pytest.param(3, False, "stale", id="three-arrived"),
    pytest.param(0, True, "fresh", id="own-memory-answer"),
])
async def test_a_reply_block_of_a_proactive_think_is_checked(
    arrived: int, own_answer: bool, outcome: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wire = finalize._wire_reply_check
    clock = Clock()
    monkeypatch.setattr(time, "time", clock)
    async with _journal(tmp_path) as journal, bf934_world.world(tmp_path) as w:
        w.rt.config.ward_room.reply_check = "count"
        vessel = SimpleNamespace(ward_room=w.ws, cognitive_journal=journal, claim_currency=None)
        w.rt.claim_currency = wire(runtime=vessel, config=w.rt.config)
        channel = next(c for c in await w.ws.list_channels() if c.channel_type == "ship")
        thread = await w.ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four today?", author_callsign="Captain",
        )
        agent = bf934_world.thinker(w, "")
        agent.sovereign_id = OWN_ID
        gather = w.loop._gather_context

        async def answers(*, agent_id: str, agent_callsign: str, **_limits: Any) -> list[dict[str, Any]]:
            """A memory query is answered in the gather, under the id that the loop itself gives."""
            await w.ws.create_post(thread.id, agent_id, RECALLED, author_callsign=agent_callsign)
            return []

        if own_answer:
            w.rt._social_memory_service = SimpleNamespace(check_and_respond_to_queries=answers)

        async def slow_gather(*args: Any, **kwargs: Any) -> Any:
            clock.now += 5
            return await gather(*args, **kwargs)

        async def handle_intent(intent: IntentMessage) -> IntentResult:
            clock.now += 40
            for n in range(arrived):
                await w.ws.create_post(
                    thread.id, w.ids["security_officer"], f"Reading {n} from deck four.", author_callsign="Worf",
                )
            return IntentResult(
                intent_id=intent.id, agent_id=agent.id, success=True,
                result=f"[REPLY {thread.id}]\n{REPLY}\n[/REPLY]", metadata={},
            )

        monkeypatch.setattr(w.loop, "_gather_context", slow_gather)
        agent.handle_intent = handle_intent
        for _ in range(5):
            w.rt.trust_network.record_outcome(agent.id, success=True)
        assert Rank.from_trust(w.rt.trust_network.get_score(agent.id)) is not Rank.ENSIGN  # premise: replies allowed
        await bf934_world.think(w, agent)
        assert await _bodies(w.ws, thread.id, agent.id) == [REPLY]
        assert await _bodies(w.ws, thread.id, OWN_ID, RECALLED) == [RECALLED] * own_answer  # premise: the other id posted
        (row,) = await _rows(journal)
    assert (row["agent_id"], row["outcome"], row["items"]) == (agent.id, outcome, arrived)
    assert row["at"] - row["read_at"] == 45.0  # the gather's five seconds are part of it


# -- what the check may not do -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("broken", ["reader-raises", "journal-keeps-nothing"])
async def test_a_failure_of_the_check_leaves_the_reply_alone(
    broken: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.DEBUG, logger=claim_currency.__name__)
    async with _deck(tmp_path, monkeypatch) as deck:
        if broken == "reader-raises":
            deck.ward_room.count_newer_posts = AsyncMock(side_effect=RuntimeError("a private word"))
        else:
            deck.journal.record_reply_check = AsyncMock(return_value=False)
        await _answer(deck, await _notice(deck))
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        with claim_currency.context_read_scope(START):
            await deck.monitor.check_reply(thread_id=deck.thread.id, agent_id=TUCKER, sovereign_id=OWN_ID)
        assert await _rows(deck.journal) == [] and deck.monitor.failures == 2
    said = [r for r in caplog.records if r.name == claim_currency.__name__]
    assert [r.levelno for r in said] == [logging.WARNING, logging.DEBUG]
    assert "a reply check raised RuntimeError" in said[0].getMessage() and "a private word" not in caplog.text


async def test_a_cancelled_reply_is_not_posted_and_not_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        reached = asyncio.Event()

        async def hangs(*_args: Any, **_kwargs: Any) -> int:
            reached.set()
            await asyncio.Event().wait()
            return 0

        deck.ward_room.count_newer_posts = hangs
        intent = await _notice(deck)
        turn = asyncio.create_task(_answer(deck, intent))
        try:
            await asyncio.wait_for(reached.wait(), 10)
        finally:
            turn.cancel()
        with pytest.raises(asyncio.CancelledError):
            await turn
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == []
        assert await _rows(deck.journal) == [] and deck.monitor.tally() == {} and deck.monitor.failures == 0


async def test_off_nothing_is_read_noted_or_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch, mode="off") as deck:
        assert deck.monitor is None and deck.vessel.claim_currency is None
        count = AsyncMock(return_value=0)
        deck.ward_room.count_newer_posts = count
        await _answer(deck, await _notice(deck), OBRIEN)
        assert await _bodies(deck.ward_room, deck.thread.id, TUCKER) == [REPLY]
        assert await _bodies(deck.ward_room, deck.thread.id, OBRIEN, "Reading 0 from deck four.")  # premise
        count.assert_not_awaited()
        assert await _rows(deck.journal) == [] and claim_currency.context_read_now(deck.monitor) is None


async def test_the_notice_is_the_same_with_the_check_on_and_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        on = await _notice(deck)
        assert deck.monitor.context_read_at(on.id) == START
        deck.router._claim_currency = None
        off = await _notice(deck)
        assert deck.monitor.context_read_at(off.id) is None
    assert (on.params, on.context, on.ttl_seconds) == (off.params, off.context, off.ttl_seconds)


# -- one monitor, two kinds of claim -----------------------------------------------------------------------------------


async def test_a_monitor_of_replies_alone_holds_no_record_claims(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        assert deck.monitor is deck.vessel.claim_currency and deck.monitor.watches_records is False
        with claim_currency.claim_ledger_scope(deck.monitor) as ledger:
            assert ledger is None


def test_the_monitor_of_the_records_is_the_one_that_checks_replies(tmp_path: Path) -> None:
    wire = finalize._wire_reply_check
    records = claim_currency.ClaimCurrencyMonitor(MagicMock(spec=RecordsStore))
    assert claim_currency.context_read_now(records) is None  # AD-1302's setting alone checks no reply
    vessel = SimpleNamespace(
        ward_room=MagicMock(), cognitive_journal=CognitiveJournal(db_path=str(tmp_path / "j.db")), claim_currency=records,
    )
    assert wire(runtime=vessel, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count"))) is records
    assert vessel.claim_currency is records and records.watches_replies and records.watches_records
    with claim_currency.claim_ledger_scope(records) as ledger:
        assert ledger is not None


@pytest.mark.parametrize("without", ["journal", "ward-room"])
def test_without_a_journal_or_a_ward_room_it_stays_off(
    without: str, tmp_path: Path, caplog: Any,
) -> None:
    wire = finalize._wire_reply_check
    journal = CognitiveJournal(db_path=str(tmp_path / "j.db"))
    vessel = SimpleNamespace(
        ward_room=None if without == "ward-room" else MagicMock(),
        cognitive_journal=MagicMock(spec=CognitiveJournal) if without == "journal" else journal, claim_currency=None,
    )
    assert wire(runtime=vessel, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count"))) is None
    assert vessel.claim_currency is None
    assert [r.levelno for r in caplog.records if "AD-1458" in r.getMessage()] == [logging.WARNING]


async def test_a_thread_that_is_gone_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _deck(tmp_path, monkeypatch) as deck:
        with claim_currency.context_read_scope(START):
            await claim_currency.reply_currency_at(
                deck.monitor, thread_id="no-such-thread", agent_id=TUCKER, sovereign_id=OWN_ID,
            )
        (row,) = await _rows(deck.journal)
    assert (row["outcome"], row["items"], row["read_at"]) == ("missing", 0, START)


def test_the_oldest_reading_time_goes_first() -> None:
    monitor = claim_currency.ClaimCurrencyMonitor()
    for n in range(claim_currency.MAX_CONTEXT_READS + 1):
        monitor.note_context_read(f"notice-{n}", START + n)
        assert monitor.context_read_at(f"notice-{n}") == START + n  # premise: each was held, the first too
    assert monitor.context_read_at("notice-0") is None
    assert monitor.context_read_at("notice-1") == START + 1
    last = claim_currency.MAX_CONTEXT_READS
    assert monitor.context_read_at(f"notice-{last}") == START + last


def test_the_scope_puts_back_what_was_there() -> None:
    scope = claim_currency.context_read_scope
    current = claim_currency.CURRENT_CONTEXT_READ
    with scope(1.0):
        with scope(None):
            assert current.get() is None
        assert current.get() == 1.0
        with pytest.raises(RuntimeError), scope(2.0):
            raise RuntimeError("the reply failed")
        assert current.get() == 1.0
    assert current.get() is None


# -- the numbers -------------------------------------------------------------------------------------------------------


def _vessel(journal: Any) -> SimpleNamespace:
    return SimpleNamespace(
        cognitive_journal=journal, ward_room=None, config=SystemConfig(ward_room=WardRoomConfig(reply_check="count")),
    )


async def _keep(journal: CognitiveJournal, outcome: str, newer: int, seconds: float | None, *, ago: float = 60.0) -> None:
    at = time.time() - ago
    assert await journal.record_reply_check(
        at=at, agent_id=TUCKER, cycle_id="", outcome=outcome, newer=newer,
        read_at=None if seconds is None else at - seconds,
    )


async def test_the_route_says_the_share_and_the_seconds(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _keep(journal, "fresh", 0, 10.0)
        await _keep(journal, "stale", 3, 40.0)
        await _keep(journal, "stale", 1, 60.0)
        await _keep(journal, "unknown", 0, None)
        await _keep(journal, "stale", 9, 90.0, ago=3 * 3600.0)  # before the window
        body = await _get(_vessel(journal), "/reply-checks?hours=2")
    assert (body["available"], body["mode"], body["hours"]) == (True, "count", 2)
    assert (body["replies"], body["stale"], body["stale_share"]) == (4, 2, 0.6667)
    by_outcome = {row["outcome"]: row for row in body["outcomes"]}
    assert set(by_outcome) == {"fresh", "stale", "unknown"}
    assert (by_outcome["stale"]["replies"], by_outcome["stale"]["newer_posts"]) == (2, 4)
    assert by_outcome["stale"]["mean_seconds"] == pytest.approx(50.0, abs=0.01)
    assert by_outcome["stale"]["longest_seconds"] == pytest.approx(60.0, abs=0.01)
    assert by_outcome["unknown"]["mean_seconds"] is None


async def test_the_check_is_in_no_other_report(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        await _keep(journal, "stale", 3, 40.0)
        await _keep(journal, "unknown", 0, None)
        receipts = await _get(_vessel(journal), "/perception-receipts")
        reads = await _get(_vessel(journal), "/ward-room-reads")
        assert len(await _rows(journal)) == 2
    assert receipts["available"] and (receipts["receipts"], receipts["without_receipt"]) == ([], [])
    assert reads["available"] and (reads["items"], reads["channels"]) == (0, [])


async def test_the_route_says_when_it_has_nothing_to_read() -> None:
    body = await _get(_vessel(None), "/reply-checks")
    assert (body["available"], body["replies"], body["stale_share"], body["outcomes"]) == (False, 0, None, [])


# -- the start and the setting -----------------------------------------------------------------------------------------


def test_the_start_wires_the_check_before_the_loop_and_hands_it_to_the_router() -> None:
    source = inspect.getsource(finalize.finalize_startup)
    wired = source.index("_reply_currency = _wire_reply_check(runtime=runtime, config=config)")
    assert wired < source.index("await proactive_loop.start()") < source.index("claim_currency=_reply_currency,")


def test_the_setting_is_off_by_default_and_takes_two_words() -> None:
    assert WardRoomConfig().reply_check == "off"
    assert WardRoomConfig(reply_check="count").reply_check == "count"
    with pytest.raises(ValidationError):
        WardRoomConfig(reply_check="on")
