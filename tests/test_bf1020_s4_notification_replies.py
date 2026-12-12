"""BF-1020 S4 (#1931): the Ward Room notification's thread context counts the replies it leaves out.

The router tests run a real WardRoomService on tmp_path and the real WardRoomRouter, built as
tests/test_ad628i_drill_due_checker.py builds them: the intent bus records each intent it is given, and the two crew
members are stand-ins the router only addresses. messages.py's clock steps one second per call, so replies have
distinct times. The mention test runs the real Ward Room, the real Dispatcher and a real TrainingAgent. No LLM runs
and no test waits on the clock.
"""

from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.ward_room.messages as messages_module
from probos.activation.dispatcher import Dispatcher
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.output_grounding import cited_ids, shown_hex_runs
from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
from probos.cognitive.sub_tasks.compose import composer_world_text
from probos.cognitive.training_officer import TrainingAgent
from probos.config import SystemConfig
from probos.config_models.crew import WardRoomConfig
from probos.crew_profile import CallsignRegistry
from probos.types import DispatchAdmission
from probos.ward_room.cut_notice import earlier_replies_notice
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter, _replies_in_order

TITLE = "Coolant readings"
OPENING = "Post each loop's reading below."
_STARTED: list[Any] = []


@pytest.fixture(autouse=True)
async def _stop_started_services() -> AsyncIterator[None]:
    """A failed assertion skips the rest of a test, and an open connection keeps the interpreter from exiting."""
    yield
    while _STARTED:
        await _STARTED.pop().stop()


class _Ticks:
    """The ``time`` module as messages.py sees it, except that ``time()`` steps one second per call."""

    def __init__(self) -> None:
        self._now = 1_765_000_000.0

    def time(self) -> float:
        self._now += 1.0
        return self._now

    def __getattr__(self, name: str) -> Any:
        return getattr(time, name)


class _Queue:
    """The one cognitive-queue call the Dispatcher makes for an agent: it keeps each intent."""

    def __init__(self) -> None:
        self.intents: list[Any] = []

    def enqueue(self, intent: Any, priority: Any) -> bool:
        self.intents.append(intent)
        return True


def _registry(agents: list[Any]) -> Any:
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
    return registry


async def _crew(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, max_thread_posts: int = 50) -> SimpleNamespace:
    """The real Ward Room and router; Tucker and O'Brien are subscribed to Tucker's department channel.

    The router sends a Captain's post in that channel to both. ``max_thread_posts`` is BF-201's cap on the posts a
    thread may hold before the router stops sending (50 by default).
    """
    monkeypatch.setattr(messages_module, "time", _Ticks())
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    _STARTED.append(ward_room)
    tucker = SimpleNamespace(
        id="tucker-0000000000000", agent_type="training_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    registry = _registry([tucker, obrien])
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        return DispatchAdmission(True, route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(ward_room=WardRoomConfig(max_thread_posts=max_thread_posts)), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in (tucker, obrien):
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, sent=sent, events=events, tucker=tucker, obrien=obrien, channel=channel,
    )


async def _replies(crew: SimpleNamespace, thread_id: str, count: int) -> list[Any]:
    """``count`` top-level replies, by O'Brien and Tucker in turn, each naming its own loop."""
    posts = []
    for n in range(1, count + 1):
        author, callsign = (crew.obrien, "O'Brien") if n % 2 else (crew.tucker, "Tucker")
        posts.append(await crew.ward_room.create_post(
            thread_id, author.id, f"Loop {n} reads {40 + n} C.", author_callsign=callsign,
        ))
    return posts


async def _notice_to_tucker(crew: SimpleNamespace) -> Any:
    """Route the last post event through the real router, as the runtime's event path does; return Tucker's intent."""
    data = [d for event_type, d in crew.events if event_type == "ward_room_post_created"][-1]
    await crew.router.route_event("ward_room_post_created", data)
    return {intent.target_agent_id: intent for intent in crew.sent}[crew.tucker.id]


def _line(post: Any) -> str:
    return f"[{post.id[:8]}] {post.author_callsign}: {post.body}"


@pytest.mark.parametrize(("shown", "total", "line"), [
    (5, 17, "[replies: the last 5 of 17 are shown; 12 earlier replies are not shown here.]"),
    (5, 6, "[replies: the last 5 of 6 are shown; 1 earlier reply is not shown here.]"),
    (5, 1_234_567, "[replies: the last 5 of 1,234,567 are shown; 1,234,562 earlier replies are not shown here.]"),
])
def test_the_line_counts_the_replies_before_the_last_shown(shown: int, total: int, line: str) -> None:
    assert earlier_replies_notice(shown, total) == line


@pytest.mark.parametrize(("shown", "total"), [(5, 5), (5, 3), (0, 4), (5, "17"), (5, None), (True, 9)])
def test_no_line_when_no_reply_comes_before_or_a_count_is_not_an_int(shown: Any, total: Any) -> None:
    assert earlier_replies_notice(shown, total) == ""


def test_the_line_cites_no_id_and_names_no_thread() -> None:
    line = earlier_replies_notice(5, 999_999_999)
    assert (cited_ids(line), shown_hex_runs(line)) == ((), ())
    assert "thread" not in line and "ward_room_lookup" not in line


def test_the_line_leaves_the_thread_cue_of_the_one_shot_path_unchanged() -> None:
    plain = "Thread: Coolant readings\nReply from Forge: loop 4 is high\n[aa000001] Forge: loop 4 is high"
    with_line = plain.replace("\nReply", "\n" + earlier_replies_notice(5, 17) + "\nReply")
    assert CognitiveAgent._extract_thread_metadata(with_line) == CognitiveAgent._extract_thread_metadata(plain) != ""


def test_replies_are_read_from_the_whole_tree_oldest_first() -> None:
    tree = [
        {"id": "a", "created_at": 1.0, "children": [{"id": "c", "created_at": 3.0, "children": []}]},
        {"id": "b", "created_at": 2.0, "children": []},
    ]
    assert [post["id"] for post in _replies_in_order(tree)] == ["a", "b", "c"]
    untimed = [{"id": "x", "children": [{"id": "y"}]}, {"id": "z"}]
    assert [post["id"] for post in _replies_in_order(untimed)] == ["x", "y", "z"]
    objects = [SimpleNamespace(id="o", created_at=5.0, children=[SimpleNamespace(id="p", created_at=4.0)])]
    assert [post.id for post in _replies_in_order(objects)] == ["p", "o"]
    assert _replies_in_order(MagicMock()) == [] and _replies_in_order(None) == []


async def test_a_long_thread_is_notified_with_its_last_replies_after_a_line_that_counts_the_rest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO, logger="probos.ward_room_router")
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 7)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Loop 2 again, please.", parent_id=replies[1].id, author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    notice = "[replies: the last 5 of 8 are shown; 3 earlier replies are not shown here.]"
    assert intent.context.split("\n") == [
        f"Thread: {TITLE}", OPENING, notice, *(_line(post) for post in [*replies[3:], captain]),
    ]
    assert f"BF-1020 S4: notification context for thread {thread.id[:8]} prepared with the last 5 of 8 replies" in caplog.text
    context = {"context": intent.context, "params": intent.params}
    _, analysis = _build_thread_analysis_prompt(context, [], "Tucker", "Operations")
    assert f"## Thread Content\n\n{intent.context}\n\n" in analysis
    assert f"## Content\n\n{intent.context}" in composer_world_text(context, [])


async def test_a_thread_of_five_replies_or_fewer_is_notified_whole_with_no_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 4)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Loop 1 again, please.", parent_id=replies[0].id, author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    assert intent.context.split("\n") == [f"Thread: {TITLE}", OPENING, *(_line(post) for post in [*replies, captain])]


async def test_a_thread_longer_than_the_store_lists_counts_every_reply(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """get_thread lists a thread's latest 100 posts; the line counts every reply from total_post_count."""
    crew = await _crew(tmp_path, monkeypatch, max_thread_posts=500)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 103)
    captain = await crew.ward_room.create_post(
        thread.id, "captain", "Which loop is still above 140 C?", author_callsign="Captain",
    )

    intent = await _notice_to_tucker(crew)

    lines = intent.context.split("\n")
    assert lines[2] == "[replies: the last 5 of 104 are shown; 99 earlier replies are not shown here.]"
    assert lines[3:] == [_line(post) for post in [*replies[-4:], captain]]


async def test_a_mention_preview_is_carried_to_no_prompt(tmp_path: Path) -> None:
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock()
    officer._run_cognitive_lifecycle = lifecycle  # records whether cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    registry = _registry([tucker])
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    queue = _Queue()
    dispatcher = Dispatcher(
        registry=registry, ontology=None, get_queue=lambda agent_id: queue if agent_id == officer.id else None,
    )
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    _STARTED.append(ward_room)
    ward_room.attach_dispatcher(dispatcher, callsigns)
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    body = "@Tucker read the whole report. " + "Loop data follows. " * 40

    await ward_room.create_thread(channel.id, "captain", "Long report", body, author_callsign="Captain")

    [intent] = queue.intents
    assert (intent.intent, intent.params["body_preview"]) == ("mention", body[:200])  # premise: the cut text rides in params
    assert await officer.handle_intent(intent) is None
    lifecycle.assert_not_awaited()


class _AfterReply:
    """The posts SELECT's cursor, opened only after one real reply is stored."""

    def __init__(self, store_reply: Any, open_cursor: Any) -> None:
        self._store_reply = store_reply
        self._open_cursor = open_cursor
        self._cursor: Any = None

    async def __aenter__(self) -> Any:
        await self._store_reply()
        self._cursor = self._open_cursor()
        return await self._cursor.__aenter__()

    async def __aexit__(self, *exc: Any) -> Any:
        return await self._cursor.__aexit__(*exc)


class _ReplyBeforeTheList:
    """ThreadManager's connection, except that one real reply is stored before its first posts SELECT runs.

    get_thread counts a thread's posts and then lists them on separate awaits of one connection; the reply goes in
    between, as one committed by another task would. It is stored through WardRoomService.create_post, whose
    MessageStore holds the real connection, and the stand-in is disarmed before it, so it fires once.
    """

    def __init__(self, real: Any, store_reply: Any) -> None:
        self._real = real
        self._store_reply = store_reply
        self.armed = True

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def execute(self, sql: str, *args: Any) -> Any:
        if self.armed and sql.startswith("SELECT id, thread_id, parent_id"):
            self.armed = False
            return _AfterReply(self._store_reply, lambda: self._real.execute(sql, *args))
        return self._real.execute(sql, *args)


async def test_a_reply_stored_between_the_count_and_the_list_is_counted_from_the_list(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = await _crew(tmp_path, monkeypatch)
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    replies = await _replies(crew, thread.id, 5)
    captain = await crew.ward_room.create_post(thread.id, "captain", "Loop 3 again, please.", author_callsign="Captain")
    data = [d for event_type, d in crew.events if event_type == "ward_room_post_created"][-1]
    late: list[Any] = []

    async def store_reply() -> None:
        late.append(await crew.ward_room.create_post(
            thread.id, crew.obrien.id, "Loop 3 reads 44 C.", author_callsign="O'Brien",
        ))

    threads = crew.ward_room._threads
    monkeypatch.setattr(threads, "_db", _ReplyBeforeTheList(threads._db, store_reply))
    details: list[dict[str, Any]] = []
    get_thread = crew.ward_room.get_thread

    async def recording_get_thread(*args: Any, **kwargs: Any) -> Any:
        details.append(await get_thread(*args, **kwargs))
        return details[-1]

    monkeypatch.setattr(crew.ward_room, "get_thread", recording_get_thread)

    await crew.router.route_event("ward_room_post_created", data)

    stored, listed = details[0]["total_post_count"], len(_replies_in_order(details[0]["posts"]))
    assert (stored, listed, len(late)) == (6, 7, 1), "premise: one get_thread counted 6 posts and listed 7"
    intent = {i.target_agent_id: i for i in crew.sent}[crew.tucker.id]
    notice = "[replies: the last 5 of 7 are shown; 2 earlier replies are not shown here.]"
    assert intent.context.split("\n") == [
        f"Thread: {TITLE}", OPENING, notice, *(_line(post) for post in [*replies[2:], captain, *late]),
    ]
