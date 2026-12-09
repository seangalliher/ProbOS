"""AD-1393 S1b (#1973): each Ward Room post and thread records the cycle that made it, and each notice the post that set
it off."""

from __future__ import annotations

import ast
import asyncio
import contextlib
import inspect
import logging
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.cycle_cause import MAX_ID_CHARS, classify_cause
from probos.cognitive.cycle_posts import (
    CYCLE_POST_EVENT_TYPES,
    KIND_POST,
    KIND_THREAD,
    CyclePost,
    cycle_post_listener,
    cycle_post_row,
)
from probos.cognitive.journal import CognitiveJournal
from probos.config import SystemConfig
from probos.cycle_trace import CycleIdRegistry, bind_cycle, unbind_cycle
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.finalize import _wire_cycle_post_recorder
from probos.types import IntentResult
from probos.ward_room.service import WardRoomService
from tests.test_ad1393_s1a_cycle_causes import _BlocksInTheInsert
from tests.test_ad628i_drill_due_checker import _crew, _route
from tests.test_bf239_ward_room_engagement_tracking import _make_agent

_SRC = Path(__file__).resolve().parents[1] / "src" / "probos"
_CYCLE = "aaaaaaaaaaaa"
_POST_EVENT = "ward_room_post_created"
_THREAD_EVENT = "ward_room_thread_created"
_READER = "reader-0000000000001"
_WRITER = "writer-0000000000001"


def _event(event_type: str, timestamp: Any = 1_000.0, **data: Any) -> dict[str, Any]:
    return {"type": event_type, "data": data, "timestamp": timestamp}


def _post(post_id: str = "post-1", *, cycle_id: str = _CYCLE, created_at: float = 1_000.0) -> CyclePost:
    return CyclePost(
        post_id=post_id, kind=KIND_POST, cycle_id=cycle_id, thread_id="thread-1", author_id="agent-a",
        created_at=created_at,
    )


def _rows(path: Path) -> dict[str, dict[str, Any]]:
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return {row["post_id"]: dict(row) for row in db.execute("SELECT * FROM cycle_posts")}


@pytest.fixture
async def journal(tmp_path: Path) -> Any:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    yield store
    await store.stop()


class _Host:
    """BF-708 shape: the runtime's unmodified emission methods on a minimal object, and what the wiring reads."""

    add_event_listener = ProbOSRuntime.add_event_listener
    _emit_event = ProbOSRuntime._emit_event
    _emit_event_local = ProbOSRuntime._emit_event_local
    _check_night_order_escalation = ProbOSRuntime._check_night_order_escalation

    def __init__(self, *, cognitive_journal: Any = None, ward_room: Any = None) -> None:
        self._event_listeners: list[Any] = []
        self._live_event_listeners: list[Any] = []
        self._event_listener_tasks: set[asyncio.Task[Any]] = set()
        self._nats_publish_tasks: set[asyncio.Task[Any]] = set()
        self._nats_events_wired = False
        self.nats_bus = None
        self.cognitive_journal = cognitive_journal
        self.ward_room = ward_room

    async def drain(self) -> None:
        """Await every listener task the host started (never a sleep), pruning the finished ones (BF-987)."""
        while self._event_listener_tasks:
            pending = tuple(self._event_listener_tasks)
            try:
                await asyncio.gather(*pending)
            finally:
                self._event_listener_tasks.difference_update(task for task in pending if task.done())


# -- R: the row an event makes ---------------------------------------------------------------------------------------


def test_a_post_event_makes_a_post_row_with_the_id_bound_where_it_was_made() -> None:
    long_id = "p" * (MAX_ID_CHARS + 5)
    row = cycle_post_row(_event(
        _POST_EVENT, post_id=long_id, thread_id="thread-1", parent_id="post-0", author_id="agent-a",
        author_callsign="A", mentions=["Tucker"], cycle_id=_CYCLE,
    ))
    assert row == CyclePost(
        post_id="p" * MAX_ID_CHARS, kind=KIND_POST, cycle_id=_CYCLE, thread_id="thread-1", parent_id="post-0",
        author_id="agent-a", created_at=1_000.0,
    )


def test_a_thread_event_makes_a_thread_row_keyed_by_the_thread_id() -> None:
    row = cycle_post_row(_event(
        _THREAD_EVENT, timestamp=2_000, thread_id="thread-9", channel_id="ch", author_id="captain", title="T",
        thread_mode="discuss", mentions=[], cycle_id="bbbbbbbbbbbb",
    ))
    assert row == CyclePost(
        post_id="thread-9", kind=KIND_THREAD, cycle_id="bbbbbbbbbbbb", thread_id="thread-9", parent_id="",
        author_id="captain", created_at=2_000.0,
    )


@pytest.mark.parametrize("event", [
    pytest.param(_POST_EVENT, id="not-a-dict"),
    pytest.param({"type": _POST_EVENT, "data": None, "timestamp": 1.0}, id="data-not-a-dict"),
    pytest.param(_event(_POST_EVENT, post_id="", thread_id="thread-1"), id="blank-post-id"),
    pytest.param(_event(_POST_EVENT, post_id=7, thread_id="thread-1"), id="post-id-not-a-str"),
    pytest.param(_event(_THREAD_EVENT, channel_id="ch"), id="thread-without-id"),
    pytest.param(_event("ward_room_thread_updated", post_id="post-1", thread_id="thread-1"), id="other-event"),
])
def test_events_that_are_not_a_post_or_thread_make_no_row(event: Any) -> None:
    assert cycle_post_row(event) is None


@pytest.mark.parametrize(("timestamp", "expected"), [
    pytest.param(1_500, 1_500.0, id="int"),
    pytest.param(True, 42.0, id="bool-is-not-a-time"),
    pytest.param(float("nan"), 42.0, id="not-finite"),
    pytest.param("1500", 42.0, id="str"),
])
def test_the_row_time_is_the_events_time_or_now(timestamp: Any, expected: float) -> None:
    row = cycle_post_row(_event(_POST_EVENT, timestamp=timestamp, post_id="post-1", thread_id="thread-1"), now=lambda: 42.0)
    assert row is not None and row.created_at == expected


@pytest.mark.parametrize("cycle_id", [
    pytest.param(None, id="absent"),
    pytest.param(MagicMock(), id="mock"),
    pytest.param(12, id="int"),
])
def test_an_id_that_is_not_a_str_is_recorded_untagged(cycle_id: Any) -> None:
    data: dict[str, Any] = {"post_id": "post-1", "thread_id": "thread-1"}
    if cycle_id is not None:
        data["cycle_id"] = cycle_id
    row = cycle_post_row({"type": _POST_EVENT, "data": data, "timestamp": 1.0})
    assert row is not None and row.cycle_id == ""


class _OddStr(str):
    """A str subclass whose comparison raises: as the type or an id it is not read (R6); as a dict key, ``dict.get``
    runs its ``__eq__`` and the listener's ``try`` contains the raise (L3)."""

    def __eq__(self, other: object) -> bool:
        raise RuntimeError("compared")

    __hash__ = str.__hash__


class _OddDict(dict):  # type: ignore[type-arg]
    """A dict subclass whose reads raise: only an exact dict is read."""

    def get(self, *args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("read")


@pytest.mark.parametrize(("event", "expected"), [
    pytest.param(
        _event(_POST_EVENT, timestamp=10**400, post_id="post-1", thread_id="thread-1"), 42.0,
        id="int-time-too-large-is-now",
    ),
    pytest.param(
        {"type": _OddStr(_POST_EVENT), "data": {"post_id": "post-1"}, "timestamp": 1.0}, None, id="type-a-str-subclass",
    ),
    pytest.param(
        {"type": _POST_EVENT, "data": _OddDict(post_id="post-1"), "timestamp": 1.0}, None, id="data-a-dict-subclass",
    ),
    pytest.param(_event(_POST_EVENT, post_id=_OddStr("post-1"), thread_id="thread-1"), None, id="id-a-str-subclass"),
])
def test_the_row_builder_reads_only_values_of_exact_types_and_converts_any_time_without_a_raise(
    event: Any, expected: float | None,
) -> None:
    row = cycle_post_row(event, now=lambda: 42.0)
    assert (None if row is None else row.created_at) == expected


# -- J: the journal table --------------------------------------------------------------------------------------------


async def test_the_journal_keeps_the_first_row_for_a_post(journal: CognitiveJournal, tmp_path: Path) -> None:
    await journal.record_cycle_post(_post())
    await journal.record_cycle_post(_post(cycle_id="bbbbbbbbbbbb"))  # a redelivered event
    assert _rows(tmp_path / "cognitive_journal.db") == {"post-1": {
        "post_id": "post-1", "kind": "post", "cycle_id": _CYCLE, "thread_id": "thread-1", "parent_id": "",
        "author_id": "agent-a", "created_at": 1_000.0,
    }}


async def test_a_journal_from_before_this_change_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:
    path = tmp_path / "cognitive_journal.db"
    old = CognitiveJournal(db_path=str(path))
    await old.start()
    await old.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.execute("DROP TABLE cycle_posts")
        db.execute(
            "INSERT INTO cycle_causes (cycle_id, agent_id, cause, started_at, ended_at) VALUES ('c1', 'a1', 'free', 1.0, 2.0)"
        )
        db.commit()
    for _ in range(2):  # the second start changes nothing
        store = CognitiveJournal(db_path=str(path))
        await store.start()
        await store.stop()
    with contextlib.closing(sqlite3.connect(path)) as db:
        indexes = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'cycle_posts' AND name LIKE 'idx_%'"
        )}
        kept = db.execute("SELECT cycle_id FROM cycle_causes").fetchall()
    assert indexes == {"idx_cycle_posts_cycle", "idx_cycle_posts_created_at", "idx_cycle_posts_thread"}
    assert kept == [("c1",)]
    assert _rows(path) == {}


async def test_prune_drops_post_rows_past_the_retention(journal: CognitiveJournal, tmp_path: Path) -> None:
    now = time.time()
    await journal.record_cycle_post(_post("old", created_at=now - 20 * 86_400))
    await journal.record_cycle_post(_post("new", created_at=now - 86_400))
    deleted = await journal.prune(retention_days=14, max_rows=0)
    assert deleted == 1 and set(_rows(tmp_path / "cognitive_journal.db")) == {"new"}


async def test_prune_caps_post_rows_oldest_first(journal: CognitiveJournal, tmp_path: Path) -> None:
    for offset, post_id in enumerate(("first", "second", "third")):
        await journal.record_cycle_post(_post(post_id, created_at=1_000.0 + offset))
    deleted = await journal.prune(retention_days=0, max_rows=2)
    assert deleted == 1 and set(_rows(tmp_path / "cognitive_journal.db")) == {"second", "third"}


async def test_an_unstarted_journal_or_a_row_without_fields_records_nothing_and_raises_nothing(
    journal: CognitiveJournal, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    await CognitiveJournal(db_path=None).record_cycle_post(_post())  # never started: no connection
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.journal"):
        await journal.record_cycle_post(SimpleNamespace(post_id="post-1"))
    assert _rows(tmp_path / "cognitive_journal.db") == {}
    assert "AD-1393 S1b: cycle post record failed" in caplog.text


# -- L: the listener -------------------------------------------------------------------------------------------------


async def test_the_listener_writes_one_row_per_post_or_thread_event_and_passes_over_others(
    journal: CognitiveJournal, tmp_path: Path,
) -> None:
    listener = cycle_post_listener(journal)
    assert inspect.iscoroutinefunction(listener)  # the runtime runs it as a task it holds (BF-639)
    await listener(_event(_THREAD_EVENT, thread_id="thread-1", author_id="captain"))
    await listener(_event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE))
    await listener(_event("ward_room_endorsement", post_id="post-2", thread_id="thread-1"))
    await listener("not an event")
    rows = _rows(tmp_path / "cognitive_journal.db")
    assert {key: (row["kind"], row["cycle_id"]) for key, row in rows.items()} == {
        "thread-1": ("thread", ""), "post-1": ("post", _CYCLE),
    }


async def test_a_write_that_raises_is_logged_and_passed_over(
    journal: CognitiveJournal, caplog: pytest.LogCaptureFixture,
) -> None:
    listener = cycle_post_listener(journal)
    with (
        patch.object(journal, "record_cycle_post", AsyncMock(side_effect=RuntimeError("disk"))) as record,
        caplog.at_level(logging.DEBUG, logger="probos.cognitive.cycle_posts"),
    ):
        await listener(_event(_POST_EVENT, post_id="post-1", thread_id="thread-1"))
    assert record.await_count == 1
    assert "AD-1393 S1b: post post-1 was not recorded" in caplog.text


@pytest.mark.parametrize("event", [
    pytest.param(
        {"type": _POST_EVENT, _OddStr("data"): {"post_id": "post-1", "thread_id": "thread-1"}, "timestamp": 1.0},
        id="event-key-a-str-subclass",
    ),
    pytest.param(
        {"type": _POST_EVENT, "data": {_OddStr("post_id"): "post-1", "thread_id": "thread-1"}, "timestamp": 1.0},
        id="data-key-a-str-subclass",
    ),
])
async def test_an_event_the_row_builder_cannot_read_is_logged_and_passed_over(
    event: dict[Any, Any], journal: CognitiveJournal, tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    # An exact dict holding a str-subclass key: ``dict.get`` compares the name it looks up with that key, which runs the
    # key's ``__eq__`` inside ``cycle_post_row`` (no patch). The listener's ``try`` contains what it raises.
    listener = cycle_post_listener(journal)
    with caplog.at_level(logging.DEBUG, logger="probos.cognitive.cycle_posts"):
        await listener(event)
    assert "RuntimeError: compared" in caplog.text  # the builder raised from the key's __eq__, not elsewhere
    assert "AD-1393 S1b: post (unread event) was not recorded" in caplog.text
    assert _rows(tmp_path / "cognitive_journal.db") == {}


class _HoldsAfterThePostWrite(CognitiveJournal):
    """A real journal whose post write commits its row and then holds, so the cancellation lands in the listener's await
    of the write after ``CognitiveJournal.record_cycle_post`` has returned (L5 lands one inside that method)."""

    def __init__(self, db_path: str) -> None:
        super().__init__(db_path=db_path)
        self.written = asyncio.Event()

    async def record_cycle_post(self, post: Any) -> None:
        await super().record_cycle_post(post)
        self.written.set()
        await asyncio.Event().wait()


async def test_a_cancel_that_lands_in_the_write_goes_on_and_leaves_the_posts_row(tmp_path: Path) -> None:
    store = _HoldsAfterThePostWrite(str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        task = asyncio.create_task(cycle_post_listener(store)(
            _event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE),
        ))
        await asyncio.wait_for(store.written.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        await store.stop()
    assert {key: row["cycle_id"] for key, row in _rows(tmp_path / "cognitive_journal.db").items()} == {"post-1": _CYCLE}


async def test_a_cancel_inside_the_journals_post_insert_goes_on_through_its_handler(tmp_path: Path) -> None:
    """The cancellation lands while the INSERT runs on aiosqlite's thread, inside ``CognitiveJournal.record_cycle_post``'s
    own ``try`` (L4's lands after that method returned). It goes on; released, the INSERT finishes, and the next commit
    (another post's row) keeps the first post's row."""
    store = _BlocksInTheInsert(str(tmp_path / "cognitive_journal.db"), "cycle_posts")
    await store.start()
    try:
        task = asyncio.create_task(cycle_post_listener(store)(
            _event(_POST_EVENT, post_id="post-1", thread_id="thread-1", author_id="agent-a", cycle_id=_CYCLE),
        ))
        await asyncio.wait_for(store.inside.wait(), timeout=10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        store.release.set()
        await store.record_cycle_post(_post("post-2"))
    finally:
        store.release.set()
        await store.stop()
    assert {key: row["cycle_id"] for key, row in _rows(tmp_path / "cognitive_journal.db").items()} == {
        "post-1": _CYCLE, "post-2": _CYCLE,
    }


# -- W: the wiring ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("journal_kind", "with_ward_room", "wired"), [
    pytest.param("real", True, True, id="real-journal-and-ward-room"),
    pytest.param("none", True, False, id="no-journal"),
    pytest.param("spec-mock", True, False, id="spec-mock-journal"),
    pytest.param("real", False, False, id="no-ward-room"),
])
def test_the_recorder_is_wired_only_with_a_real_journal_and_a_ward_room(
    journal_kind: str, with_ward_room: bool, wired: bool,
) -> None:
    journal_like = {
        "real": CognitiveJournal(db_path=None), "none": None, "spec-mock": MagicMock(spec=CognitiveJournal),
    }[journal_kind]
    host = _Host(cognitive_journal=journal_like, ward_room=MagicMock() if with_ward_room else None)
    assert _wire_cycle_post_recorder(runtime=host) is wired
    assert [types for _fn, types in host._event_listeners] == (
        [frozenset(CYCLE_POST_EVENT_TYPES)] if wired else []
    )


def test_finalize_wires_the_recorder_before_the_nats_event_wiring() -> None:
    """Source scan of production source (a parsed AST; the order is a shared contract no unit run can observe): the
    recorder is wired once, before ``_setup_nats_event_subscriptions``, the order D6 chose. The scan pins that order
    only; a listener added after that wiring also gets a NATS subscription when NATS is connected
    (``add_event_listener``)."""
    tree = ast.parse((_SRC / "startup" / "finalize.py").read_bytes())
    body = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "finalize_startup")

    def lines(name: str) -> list[int]:
        return sorted(
            node.lineno for node in ast.walk(body)
            if isinstance(node, ast.Call) and (
                (isinstance(node.func, ast.Name) and node.func.id == name)
                or (isinstance(node.func, ast.Attribute) and node.func.attr == name)
            )
        )

    wires, nats = lines("_wire_cycle_post_recorder"), lines("_setup_nats_event_subscriptions")
    assert len(wires) == 1 and len(nats) == 1 and wires[0] < nats[0]


# -- P, E, N: crossing the Ward Room, the runtime's event path, the router and the cycle -----------------------------


async def test_a_post_and_a_thread_carry_the_id_bound_where_they_were_made(tmp_path: Path) -> None:
    events: list[tuple[str, dict[str, Any]]] = []
    ws = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ws.start()
    try:
        channel = (await ws.list_channels())[0]
        outside = await ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four?", author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)
        try:
            inside = await ws.create_thread(channel.id, "agent-a", "Coolant", "Coolant is nominal.", author_callsign="A")
            post = await ws.create_post(outside.id, "agent-a", "All quiet on deck four.", author_callsign="A")
        finally:
            unbind_cycle(token)
        late = await ws.create_post(outside.id, "captain", "Thank you.", author_callsign="Captain")
    finally:
        await ws.stop()
    created = {
        (event_type, data.get("post_id") or data["thread_id"]): data["cycle_id"]
        for event_type, data in events if event_type in (_POST_EVENT, _THREAD_EVENT)
    }
    assert created == {
        (_THREAD_EVENT, outside.id): "", (_THREAD_EVENT, inside.id): _CYCLE,
        (_POST_EVENT, post.id): _CYCLE, (_POST_EVENT, late.id): "",
    }


async def test_a_post_made_in_a_cycle_reaches_the_journal_through_the_runtimes_event_path(
    journal: CognitiveJournal, tmp_path: Path,
) -> None:
    host = _Host(cognitive_journal=journal)
    ws = WardRoomService(db_path=str(tmp_path / "ward_room.db"), emit_event=host._emit_event)
    await ws.start()
    host.ward_room = ws
    try:
        assert _wire_cycle_post_recorder(runtime=host) is True
        channel = (await ws.list_channels())[0]
        thread = await ws.create_thread(
            channel.id, "captain", "Deck four", "What is on deck four?", author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)
        try:
            post = await ws.create_post(thread.id, "agent-a", "All quiet on deck four.", author_callsign="A")
        finally:
            unbind_cycle(token)
        await host.drain()
    finally:
        await ws.stop()
    rows = _rows(tmp_path / "cognitive_journal.db")
    assert {key: (row["kind"], row["cycle_id"], row["thread_id"], row["author_id"]) for key, row in rows.items()} == {
        thread.id: ("thread", "", thread.id, "captain"), post.id: ("post", _CYCLE, thread.id, "agent-a"),
    }


async def test_a_routed_notice_names_the_post_that_set_it_off_and_keeps_its_cause(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="captain", title="Pumps", body="@Tucker status of the pumps?",
            author_callsign="Captain",
        )
        await _route(crew)  # the thread-created event, through the real router
        on_thread = {intent.target_agent_id: intent for intent in crew.sent}
        crew.sent.clear()
        post = await crew.ward_room.create_post(thread.id, "captain", "@Tucker and the coolant?", author_callsign="Captain")
        [data] = [data for event_type, data in crew.events if event_type == _POST_EVENT]
        await crew.router.route_event(_POST_EVENT, data)
        on_post = {intent.target_agent_id: intent for intent in crew.sent}
    finally:
        await crew.ward_room.stop()
    assert crew.tucker.id in on_thread and crew.tucker.id in on_post
    assert {intent.params["trigger_post_id"] for intent in on_thread.values()} == {""}
    assert {intent.params["trigger_post_id"] for intent in on_post.values()} == {post.id}
    # the reply nests under nothing, as before: the pipeline reads ``post_id`` as the parent (ward_room_pipeline.py)
    assert not any("post_id" in intent.params for intent in (*on_thread.values(), *on_post.values()))
    causes = [classify_cause(intent) for intent in (on_thread[crew.tucker.id], on_post[crew.tucker.id])]
    assert [(c.cause, c.sub_kind, c.trigger_thread_id, c.trigger_post_id) for c in causes] == [
        ("priority", "captain", thread.id, ""), ("priority", "captain", thread.id, post.id),
    ]


async def test_an_unread_dm_notice_names_its_latest_post_and_a_bare_thread_none(tmp_path: Path) -> None:
    ws = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ws.start()
    router = SimpleNamespace(route_event=AsyncMock())
    try:
        channel = await ws.get_or_create_dm_channel(_WRITER, _READER, "Bones", "Troi")
        bare = await ws.create_thread(channel.id, _WRITER, "Hello", "First words.", author_callsign="Bones")
        replied = await ws.create_thread(channel.id, _WRITER, "Rounds", "Rounds at 0800.", author_callsign="Bones")
        latest = await ws.create_post(replied.id, _WRITER, "And at 1600.", author_callsign="Bones")
        rt = SimpleNamespace(config=SystemConfig(), ward_room=ws, ward_room_router=router)
        agent = SimpleNamespace(id=_READER, agent_type="counselor", callsign="Troi")
        await ProactiveCognitiveLoop()._check_unread_dms(agent, rt)
    finally:
        await ws.stop()
    routed = {call.args[1]["thread_id"]: call.args for call in router.route_event.await_args_list}
    assert set(routed) == {bare.id, replied.id}
    assert {args[0] for args in routed.values()} == {_THREAD_EVENT}
    assert routed[replied.id][1]["post_id"] == latest.id
    assert "post_id" not in routed[bare.id][1]


async def test_a_notice_joins_the_cycle_that_made_its_post(journal: CognitiveJournal, tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    listener = cycle_post_listener(journal)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="captain", title="Pumps", body="Status of the pumps?",
            author_callsign="Captain",
        )
        token = bind_cycle(_CYCLE)  # O'Brien's cycle
        try:
            await crew.ward_room.create_post(
                thread.id, crew.obrien.id, "@Tucker the pumps need a drill.", author_callsign="O'Brien",
            )
        finally:
            unbind_cycle(token)
        for event_type, data in list(crew.events):
            await listener({"type": event_type, "data": data, "timestamp": time.time()})
        [data] = [data for event_type, data in crew.events if event_type == _POST_EVENT]
        crew.sent.clear()
        await crew.router.route_event(_POST_EVENT, data)
    finally:
        await crew.ward_room.stop()
    [notice] = [intent for intent in crew.sent if intent.target_agent_id == crew.tucker.id]
    agent = _make_agent()
    agent.id = crew.tucker.id
    agent._runtime = SimpleNamespace(cognitive_journal=journal, cycle_registry=CycleIdRegistry())
    answered = IntentResult(intent_id=notice.id, agent_id=agent.id, success=True, result="Drill set for 0900.")
    with patch.object(agent, "_run_cognitive_lifecycle", AsyncMock(return_value=answered)):
        await agent._run_cycle_bound_lifecycle(notice)
    with contextlib.closing(sqlite3.connect(tmp_path / "cognitive_journal.db")) as db:
        joined = db.execute(
            "SELECT c.agent_id, c.cause, c.sub_kind, p.cycle_id, p.author_id, p.kind "
            "FROM cycle_causes c JOIN cycle_posts p ON p.post_id = c.trigger_post_id"
        ).fetchall()
    assert joined == [(crew.tucker.id, "priority", "mention", _CYCLE, crew.obrien.id, "post")]
