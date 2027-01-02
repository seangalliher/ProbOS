"""AD-1459 (#2325): equal views have equal labels, a receipt names what the agent added, and one cycle can be followed.

Real objects: the Ward Room, its router, the group chat, the proactive loop, the cognitive journal and its route, and the
whole lifecycle of a CognitiveAgent with a model double. ``_Member`` replaces what it perceives, recalls and answers, so
that a case can say what an agent added. The ship is that of tests/test_ad1454_perception_receipts.py.
"""

from __future__ import annotations

import functools
import hashlib
import logging
import re
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import aiosqlite
import pytest

from probos.cognitive import journal as journal_module
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.context_ages import READINGS_KEY, SourceReadings
from probos.cognitive.cycle_posts import cycle_post_listener
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.config import CognitiveConfig, SystemConfig
from probos.cycle_trace import CycleIdRegistry
from probos.routers import thread_fanout
from probos.storage.sqlite_factory import default_factory
from probos.types import IntentMessage, IntentResult
from probos.ward_room_pipeline import WardRoomPostPipeline
from probos.ward_room_router import WardRoomRouter
from tests import test_bf1020_s4_notification_replies as notice_rig
from tests import test_ad1457_turn_receipts as turn_rig
from tests.test_ad914_group_chat_fanout import _build_env
from tests.test_ad1393_s1a_cycle_causes import _agent, _intent
from tests.test_ad1438_ward_room_read_shadow import AGENT, DEPARTMENT, START, _journal_row, answer
from tests.test_ad1444_context_ages import POST_AGE, _break, _gather
from tests.test_ad1454_perception_receipts import _committed, _receipts, _rows, _ship, _sources, _turn_on
from tests.test_bf1020_s4_notification_replies import _crew, _notice_to_tucker, _stop_started_services  # noqa: F401

WRITER = "probos.cognitive.perception_receipts"
LABEL = "0123456789abcdef"
REPLY = "Loop 1 reads 41 C."
MEMORIES = [{"input": "Heliotrope was dark", "reflection": "x"}, {"input": "Heliotrope again", "reflection": "y"}]
ORDERS = [SimpleNamespace(id=f"order-{n}", from_post_id="captain", directive="Heliotrope first") for n in (1, 2)]


def _label(*ids: str) -> str:
    """The label of these ids, made here without the code under test."""
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]


class _Member(CognitiveAgent):
    """A crew member with the real lifecycle. ``brings`` is what its own perceive adds, ``recalls`` what its recall adds;
    ``inner`` is another member whose cycle runs inside this one's recall."""

    agent_type = "engineering_officer"
    _handled_intents = {"ad1459_probe", "design_feature"}
    instructions = "You are a deterministic test double."
    intent_descriptors = []

    def prepare(self, **more: Any) -> None:
        self.brings: dict[str, Any] = more.get("brings", {})
        self.recalls: dict[str, Any] = more.get("recalls", {})
        self.reply: dict[str, Any] = more.get("reply", {"success": True, "result": REPLY})
        self.inner: _Member | None = more.get("inner")

    async def perceive(self, intent: Any) -> dict[str, Any]:
        return {**await super().perceive(intent), **self.brings}

    async def _recall_relevant_memories(self, intent: Any, observation: dict[str, Any]) -> dict[str, Any]:
        if self.inner is not None:
            await self.inner._run_cycle_bound_lifecycle(_intent("design_feature", feature="an inner gauge"))
        return {**observation, **self.recalls}

    async def decide(self, observation: dict[str, Any]) -> dict[str, Any]:
        return await super().decide({**observation, "intent": "ad1459_probe"})  # the plain way to the model

    async def act(self, decision: dict[str, Any]) -> dict[str, Any]:
        return self.reply

    async def report(self, result: dict[str, Any]) -> dict[str, Any]:
        return result


def _member(journal: CognitiveJournal, agent_id: str = AGENT, *, on: bool = True, **more: Any) -> _Member:
    runtime = SimpleNamespace(
        config=SimpleNamespace(cognitive=CognitiveConfig()), cognitive_journal=journal, cycle_registry=CycleIdRegistry(),
        ward_room=None, episodic_memory=None, ontology=None,
    )
    if on:
        turn_rig._turn_on(runtime, journal, clock=lambda: time.time() - 1)
    member = _Member(llm_client=MockLLMClient(), agent_id=agent_id, runtime=runtime)
    member.prepare(**more)
    return member


async def _added(journal: CognitiveJournal, agent_id: str = AGENT) -> dict[str, int]:
    """``items`` of each source but ``request``, in the receipts of one agent."""
    rows = await turn_rig._rows(journal)
    return {row["source"]: row["items"] for row in rows if row["agent_id"] == agent_id and row["source"] != "request"}


async def _labels(ship: Any) -> dict[str, str | None]:
    """One think of the ship's agent: the label of each of its three sources."""
    before = len(await _rows(ship))
    await ship.think()
    return {source: row["label"] for source, row in _sources((await _rows(ship))[before:]).items()}


async def test_equal_views_have_equal_labels_and_one_new_post_changes_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 4, for a proactive think: two thinks of one state, then one after a new post."""
    async with _ship(tmp_path, monkeypatch) as ship:
        first, second = await _labels(ship), await _labels(ship)
        await ship.thread(DEPARTMENT, "Second")
        third = await _labels(ship)
        assert set(first) == {"alerts", "events", "ward_room"}
        assert all(re.fullmatch(r"[0-9a-f]{16}", str(label)) for label in first.values())
        assert _label("") not in first.values(), "a source with an item has the label of an empty list"
        assert first == second
        assert {source for source in first if first[source] != third[source]} == {"ward_room"}


async def test_a_view_that_lost_its_older_post_has_another_label(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The newest post is the same in both views, so a mark of the newest item alone would call them equal."""
    async with _ship(tmp_path, monkeypatch) as ship:
        newest = await ship.thread(DEPARTMENT, "Newer")
        first = await _labels(ship)
        assert len(ship.shown()) == 2, "premise: both posts are in the window"
        ship.clock.now += 300 - POST_AGE
        second = await _labels(ship)
        assert ship.shown() == {newest.id}, "premise: the older one left the window"
        assert first["ward_room"] != second["ward_room"] == _label(newest.id)


@pytest.mark.parametrize(("case", "without"), [
    pytest.param("no-answer", {"alerts", "events", "ward_room"}, id="no-answer"),
    pytest.param("failed-read", {"alerts"}, id="failed-read"),
])
async def test_a_label_stands_only_for_what_was_shown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, without: set[str],
) -> None:
    async with _ship(tmp_path, monkeypatch) as ship:
        if case == "no-answer":
            ship.agent.answers = [answer("", success=False)]
        else:
            _break(ship, monkeypatch, "alerts")
        labels = await _labels(ship)
        assert {source for source, label in labels.items() if label is None} == without
    if case == "failed-read":  # the gather gives no ids with a failed read; another caller may
        noted: list[str | None] = []
        for failed, ids in ((False, ["alert-1"]), (False, []), (True, ["alert-1"])):
            context: dict[str, Any] = {}
            SourceReadings().note(context, AGENT, "alerts", 1.0, failed=failed, ids=ids)
            noted.append(context[READINGS_KEY]["alerts"].label)
        assert noted[0] == _label("alert-1"), "premise: these ids make a label when the read did not fail"
        assert noted[1:] == [_label(""), None]


async def test_ages_alone_make_no_label(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The gather notes its readings for AD-1444's ages too. A label is for a receipt, so it is made with receipts on."""
    async with _ship(tmp_path, monkeypatch, on=False, ages=True) as ship:
        ages_alone = (await _gather(ship))[READINGS_KEY]
        _turn_on(ship)
        with_receipts = (await _gather(ship))[READINGS_KEY]
        sources = ("alerts", "events", "ward_room")
        assert {source: reading.label for source, reading in ages_alone.items()} == dict.fromkeys(sources)
        assert {source for source, reading in with_receipts.items() if reading.label is not None} == set(sources)


@pytest.mark.parametrize(("success", "expected"), [
    pytest.param(True, LABEL, id="answered"), pytest.param(False, None, id="not-answered"),
])
async def test_a_turn_keeps_its_senders_label_when_it_was_answered(
    tmp_path: Path, success: bool, expected: str | None,
) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        agent = _agent(journal)
        turn_rig._turn_on(agent._runtime, journal)
        await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY, shown=4, label=LABEL), (success, "Reported."))
        (row,) = await turn_rig._rows(journal)
        assert (row["source"], row["label"]) == ("history", expected)


async def test_two_notices_of_one_thread_have_one_label_until_a_new_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Issue line 4, for a Ward Room notice. The label is that of the opening and the shown replies, read here from the
    Ward Room's own table."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    thread_id = (await turn_rig._noticed(crew, 1)).params["thread_id"]

    async def _stored() -> str:
        cursor = await crew.ward_room._db.execute("SELECT id FROM posts WHERE thread_id = ?", (thread_id,))
        return _label(thread_id, *[row[0] for row in await cursor.fetchall()])

    first = {notice.target_agent_id: notice.params["_view_note"]["label"] for notice in crew.sent}
    assert first == dict.fromkeys((crew.tucker.id, crew.obrien.id), await _stored())
    await crew.ward_room.create_post(thread_id, "captain", "And loop 2?", author_callsign="Captain")
    second = (await _notice_to_tucker(crew)).params["_view_note"]["label"]
    assert second == await _stored() and second != first[crew.tucker.id]


async def test_two_rounds_of_one_room_have_one_label_until_a_new_message(tmp_path: Path) -> None:
    """Issue line 4, for a group chat: the last 20 of 25 messages, asked twice, and again after one more message."""
    members = {"scout1": "scout", "counselor1": "counselor"}
    store, runtime, _received = _build_env(tmp_path, agents=members, subscribe=[])
    turn_rig._turn_on(runtime, CognitiveJournal(db_path=None))
    seen: list[dict[str, Any]] = []

    async def _declines(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        return IntentResult(
            intent_id=intent.id, agent_id=intent.target_agent_id or "", success=True, result="[NO_RESPONSE]",
        )

    for agent_id in members:
        runtime.intent_bus.subscribe(agent_id, _declines, intent_names=["direct_message"])
    room = store.create_thread(title="room", participants=list(members))

    def _says(body: str) -> Any:
        return store.append_message(room.id, author_id="captain", role="captain", body=body)

    async def _round(asked: Any) -> set[str]:
        seen.clear()
        await thread_fanout.group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=asked)
        assert seen, "premise: the members were asked"
        return {params["_view_note"]["label"] for params in seen}

    made = [_says(f"turn {number}") for number in range(25)]
    asked = _says("status?")
    expected = {_label(*[message.id for message in made[-20:]])}
    assert await _round(asked) == expected
    assert await _round(asked) == expected
    assert await _round(_says("status, please?")) not in (expected, set())


def test_a_label_is_made_of_ids_alone() -> None:
    from probos.cognitive.view_note import items_label

    assert items_label(["b", "a"]) == items_label(iter(("a", "b"))) == _label("a", "b")
    assert items_label([12]) == _label("12")
    assert items_label([]) == _label("")
    assert items_label(["a"]) != items_label(["a", "a"])
    assert items_label(["a", None]) is None and items_label(["a", ""]) is None


@pytest.mark.parametrize("value", [
    pytest.param("Heliotrope was dark", id="text"),
    pytest.param(LABEL.upper(), id="upper-case"),
    pytest.param(LABEL[:15], id="short"),
    pytest.param(LABEL + "\n", id="newline"),
    pytest.param(1234567890123456, id="number"),
])
def test_a_note_with_a_label_that_is_not_one_is_not_taken(value: Any) -> None:
    """The label comes from a sender and goes into a receipt, so no text may come in with it."""
    from probos.cognitive.view_note import ViewNote

    whole = ViewNote.from_params({"_view_note": {**turn_rig.NOTE, "label": LABEL}})
    assert whole is not None and whole.label == LABEL, "premise: a whole one is taken"
    assert ViewNote.from_params({"_view_note": {**turn_rig.NOTE, "label": value}}) is None


@pytest.mark.parametrize("success", [pytest.param(True, id="answered"), pytest.param(False, id="failed")])
async def test_a_turn_names_what_its_agent_added(tmp_path: Path, success: bool) -> None:
    """Issue lines 2 and 5: each added source with its count and time, and nothing of its content."""
    async with turn_rig._journal(tmp_path) as journal:
        member = _member(
            journal, brings={"fetched_content": "Heliotrope notes"}, reply={"success": success, "result": REPLY},
            recalls={
                "recent_memories": MEMORIES, "_oracle_context": "Heliotrope log", "_transcript_grounding": "Heliotrope chat",
            },
        )
        await member._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        rows = await turn_rig._rows(journal)
        assert {row["source"]: (row["items"], row["shown"]) for row in rows} == {
            source: (count, count if success else 0)
            for source, count in {"request": 1, "own": 1, "memories": 2, "lookups": 2}.items()
        }
        for row in rows[1:]:
            assert row["read_up_to"] == row["read_at"] == rows[0]["read_at"]
            assert (row["left_out"], row["at_limit"], row["label"], row["channel_id"]) == (0, None, None, "")
        assert len({row["cycle_id"] for row in rows}) == 1
        assert "Heliotrope" not in repr(rows)


@pytest.mark.parametrize(("brings", "expected"), [
    pytest.param({"fetched_content": "a note"}, {"own": 1}, id="text"),
    pytest.param({"context": "a report"}, {"own": 1}, id="context"),
    pytest.param({"hits": ["a", "b"]}, {"own": 1}, id="list"),
    pytest.param({"handled": True}, {}, id="flag"),
    pytest.param({"fetched_content": ""}, {}, id="empty"),
    pytest.param({}, {}, id="nothing"),
])
async def test_what_an_agents_own_perceive_put_in_is_one_entry(
    tmp_path: Path, brings: dict[str, Any], expected: dict[str, int],
) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        await _member(journal, brings=brings)._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        assert await _added(journal) == expected


@pytest.mark.parametrize("success", [pytest.param(True, id="answered"), pytest.param(False, id="failed")])
async def test_a_proactive_think_names_what_was_added_and_an_erase_has_nothing_to_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, success: bool,
) -> None:
    """The real loop and a real agent: orders, notices, memories and its own read, beside the three sources. Then the
    Captain's own erase of the thread that was shown."""
    async with _ship(tmp_path, monkeypatch) as ship:
        made = await ship.thread(DEPARTMENT, "Heliotrope", author="zenobia")
        ship.runtime.order_manager = SimpleNamespace(list_active_for_agent=lambda _agent_id: ORDERS)
        monkeypatch.setattr(ship.loop, "_inject_standing_interest_notices", AsyncMock(return_value=("a", "b", "c")))
        monkeypatch.setattr(ship.loop, "_settle_standing_interest_notices", AsyncMock(return_value=True))
        ship.agent = _member(
            ship.journal, brings={"fetched_content": "Heliotrope notes"}, recalls={"recent_memories": MEMORIES},
            reply={"success": success, "result": "[NO_RESPONSE]"},
        )
        began = ship.clock.now
        await ship.think()
        found = _sources(await _rows(ship))
        assert {source: (row["items"], row["shown"]) for source, row in found.items()} == {
            source: (count, count if success else 0)
            for source, count in {
                "alerts": 1, "events": 1, "ward_room": 2, "orders": 2, "notices": 3, "own": 1, "memories": 2,
            }.items()
        }
        assert {found[source]["read_up_to"] for source in ("orders", "notices", "own", "memories")} == {began}
        ship.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await ship.ward_room.erase_record("thread", made.id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        kept = repr(await _rows(ship))
        for word in (made.id, "Heliotrope", "zenobia", "order-1"):
            assert word not in kept


@pytest.mark.parametrize("inner_on", [pytest.param(True, id="receipts-on"), pytest.param(False, id="receipts-off")])
async def test_an_inner_cycle_keeps_its_count_to_itself(tmp_path: Path, inner_on: bool) -> None:
    """Another member's cycle runs inside this one's recall. Its own read is in its receipt, if it has one, and not here."""
    async with turn_rig._journal(tmp_path) as journal:
        inner = _member(journal, "inner", on=inner_on, brings={"fetched_content": "a note"})
        outer = _member(journal, "outer", inner=inner, recalls={"recent_memories": MEMORIES})
        await outer._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
        assert await _added(journal, "outer") == {"memories": 2}
        assert await _added(journal, "inner") == ({"own": 1} if inner_on else {})


async def test_added_sources_cost_no_second_write_and_nothing_when_off(tmp_path: Path) -> None:
    async with turn_rig._journal(tmp_path) as journal:
        sent: list[str] = []
        await journal._db.set_trace_callback(sent.append)
        written: list[int] = []
        for on in (False, True):
            sent.clear()
            member = _member(journal, on=on, brings={"fetched_content": "a note"}, recalls={"recent_memories": MEMORIES})
            await member._run_cycle_bound_lifecycle(_intent("design_feature", feature="a gauge"))
            written.append(sum("ward_room_reads" in text for text in sent))
        assert written == [0, 1]
        assert await _added(journal) == {"own": 1, "memories": 2}


async def test_off_nothing_is_counted_and_on_the_agent_is_given_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.added_sources import current_added

    async with _ship(tmp_path, monkeypatch, on=False) as ship:
        ship.runtime.order_manager = SimpleNamespace(list_active_for_agent=lambda _agent_id: ORDERS)
        seen: list[Any] = []

        async def _look() -> None:
            seen.append(current_added())

        ship.agent.during = _look
        await ship.think()
        _turn_on(ship)
        await ship.think()
        off, on = ship.agent.contexts
        assert set(off) == set(on) and off["active_orders"] == on["active_orders"]
        assert seen[0] is None and seen[1].counts == {"orders": 2, "notices": 0}
        assert current_added() is None, "the record outlived its think"


async def test_the_base_perceive_gives_exactly_the_keys_that_are_taken_as_given() -> None:
    """A key that the base one gains later would count as the agent's own read."""
    from probos.cognitive.added_sources import BASE_KEYS

    assert set(await _agent(None).perceive(_intent("design_feature", feature="a gauge"))) == BASE_KEYS


async def test_a_write_that_was_not_confirmed_may_be_there_all_the_same(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """Section 2.4. The commit of the first receipt fails (the second commit of the first turn; the first is its cause's),
    and the next writer's commit keeps its row."""
    async with turn_rig._journal(tmp_path) as journal:
        agent = _agent(journal)
        turn_rig._turn_on(agent._runtime, journal)
        commit = journal._db.commit
        commits: list[int] = []

        async def _second_fails() -> None:
            commits.append(1)
            if len(commits) == 2:
                raise OSError("disk")
            await commit()

        monkeypatch.setattr(journal._db, "commit", _second_fails)
        with caplog.at_level(logging.WARNING, logger=WRITER):
            await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY))
            assert await _committed(tmp_path) == [], "premise: the write failed"
            await turn_rig._turn(agent, turn_rig._dm(turn_rig.HISTORY))
        assert len(await _committed(tmp_path)) == 2
        (record,) = [found for found in caplog.records if found.name == WRITER]
        assert "was not confirmed" in record.getMessage()


@pytest.mark.parametrize(("locked", "kept"), [
    pytest.param(False, 1, id="added-by-another-start"), pytest.param(True, 0, id="another-error"),
])
async def test_a_column_that_another_start_added_first_is_there(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, locked: bool, kept: int,
) -> None:
    """Two starts share one file with the table of AD-1438. A second connection adds each column after this start has
    looked and just before it adds the column itself. An error of another kind still means that no receipt is written."""
    with monkeypatch.context() as patched:
        patched.setattr(journal_module, "_RECEIPT_COLUMNS", ())
        async with turn_rig._journal(tmp_path):
            pass
    added_first: list[str] = []

    class _Raced:
        async def connect(self, db_path: str) -> Any:
            connection = await default_factory.connect(db_path)
            execute = connection.execute

            async def _second(sql: str) -> Any:
                if locked:
                    raise sqlite3.OperationalError("database is locked")
                async with aiosqlite.connect(db_path) as other:
                    await other.execute(sql)
                    await other.commit()
                added_first.append(sql)
                return await execute(sql)

            def _execute(sql: str, *values: Any) -> Any:
                return _second(sql) if sql.startswith("ALTER TABLE ward_room_reads") else execute(sql, *values)

            connection.execute = _execute
            return connection

    journal = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"), connection_factory=_Raced())
    try:
        with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
            await journal.start()
        row = {**_journal_row(START), "source": "thread", "label": LABEL}
        assert await journal.record_perception_receipts([row]) == kept
        assert [found["label"] for found in await turn_rig._rows(journal)] == [LABEL] * kept
        told = [found.getMessage()[:7] for found in caplog.records if found.name == journal_module.__name__]
        assert told == (["AD-1454"] if locked else [])
        assert len(added_first) == (0 if locked else len(journal_module._RECEIPT_COLUMNS))
    finally:
        await journal.stop()


async def test_one_cycle_is_followed_from_its_receipt_to_its_post(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shown this, thought this, did this: the router's notice, the agent's whole turn and its own post, and then only the
    cycle id of the receipt is used to find the cause, the model call and the post."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    notice = await turn_rig._noticed(crew, 1)
    async with turn_rig._journal(tmp_path) as journal:
        member = _member(journal, crew.tucker.id, recalls={"recent_memories": MEMORIES})
        runtime = member._runtime
        runtime.ward_room = crew.ward_room
        runtime.ward_room_post_pipeline = WardRoomPostPipeline(
            ward_room=crew.ward_room, ward_room_router=None, proactive_loop=None, trust_network=None,
            callsign_registry=None, config=None, runtime=runtime,
        )
        before = len(crew.events)
        await member._run_cycle_bound_lifecycle(notice)
        record = cycle_post_listener(journal)
        for event_type, data in crew.events[before:]:
            await record({"type": event_type, "data": data, "timestamp": time.time()})

        vessel = SimpleNamespace(cognitive_journal=journal, config=SystemConfig())
        receipt = (await _receipts(vessel)).json()["receipts"]
        assert {row["source"]: (row["shown"], row["label"] is not None) for row in receipt} == {
            "thread": (3, True), "memories": (2, False),
        }
        (cycle,) = {row["cycle_id"] for row in receipt}

        async def _under(store: Any, statement: str, key: str) -> list[tuple[Any, ...]]:
            return [tuple(row) for row in await (await store._db.execute(statement, (key,))).fetchall()]

        cause = await _under(journal, "SELECT intent, trigger_thread_id FROM cycle_causes WHERE cycle_id = ?", cycle)
        assert cause == [("ward_room_notification", notice.params["thread_id"])]
        calls = await _under(journal, "SELECT agent_id FROM journal WHERE correlation_id = ?", cycle)
        assert calls and set(calls) == {(crew.tucker.id,)}
        ((post_id,),) = await _under(journal, "SELECT post_id FROM cycle_posts WHERE cycle_id = ?", cycle)
        posted = await _under(crew.ward_room, "SELECT author_id, body FROM posts WHERE id = ?", post_id)
        assert posted == [(crew.tucker.id, REPLY)]
