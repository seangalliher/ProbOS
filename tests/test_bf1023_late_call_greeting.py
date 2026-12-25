"""BF-1023 slice 2 (#1956): a call greeting the Captain spoke over is not saved, remembered or held.

The route handler, the request, the thread store, the reply steps, the sanity gate and the hold queue are real. The
bus answers by what was said, and lets something else happen while one turn is being answered.
"""
from __future__ import annotations

import itertools
import logging
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.api_models import AgentChatRequest
from probos.cognitive.deferred_turns import DeferredTurnQueue
from probos.routers.agents import agent_chat
from probos.threads import ChatThreadStore
from probos.threads.transcript_reaper import TranscriptReaper
from probos.types import IntentMessage, IntentResult
from tests.test_ad1156_plan_execute_mode import _route_runtime

GREETING = "The Captain has just started a call with you. Greet them in one short line."
HELLO = "Good morning, Captain. It is good to hear your voice."
WORDS = "Please tell me about your favourite kind of music."
ANSWER = "Quiet violin pieces are the ones that stay with me longest."
SECOND = "And which book would you take on a long voyage?"
SECOND_ANSWER = "A heavy atlas, because every page can start a new story."
EARLIER = [("captain", "How is the garden doing this week?"), ("agent", "The tomatoes are taller than I am.")]
NOTE = "A quiet system note."
CHATTER = [("agent", f"Crew note {number}.") for number in range(60)]


@contextmanager
def _ship(tmp_path: Path, *, hello: str = HELLO) -> Iterator[SimpleNamespace]:
    """One member with one conversation. ``during`` runs once, while the ``slow`` turn is being answered."""
    runtime = _route_runtime(tmp_path, modes=False)
    runtime.registry.get.return_value.sovereign_id = "bf1023-agent"
    runtime.deferred_turn_queue = None
    runtime.cycle_registry = None
    replies = {GREETING: hello, WORDS: ANSWER, SECOND: SECOND_ANSWER}
    store = runtime.chat_thread_store
    ship = SimpleNamespace(
        runtime=runtime, store=store, slow=GREETING, during=None,
        thread_id=store.get_or_create_default_for_agent("test-agent", "Ezri").id,
    )

    async def _send(intent: IntentMessage, **_kwargs: Any) -> IntentResult:
        said = intent.params["captain_message"]
        during = ship.during
        if said == ship.slow and during is not None:
            ship.during = None
            await during()
        return IntentResult(intent_id=intent.id, agent_id="test-agent", success=True, result=replies[said])

    runtime.intent_bus.send = AsyncMock(side_effect=_send)
    with patch("probos.routers.agents.is_crew_agent", return_value=True):
        yield ship


async def _say(ship: SimpleNamespace, message: str) -> dict[str, Any]:
    """One turn through the route: the HXI's trigger for a call greeting, or the Captain's own words."""
    request = AgentChatRequest(message=message, system_trigger=message == GREETING)
    return await agent_chat("test-agent", request, ship.runtime)


def _row(ship: SimpleNamespace, role: str, body: str) -> None:
    author = "test-agent" if role == "agent" else role
    ship.store.append_message(ship.thread_id, author_id=author, role=role, body=body)


async def _rows_arrive(ship: SimpleNamespace, rows: list[tuple[str, str]]) -> None:
    for role, body in rows:
        _row(ship, role, body)


def _earlier_talk(ship: SimpleNamespace) -> list[tuple[str, str]]:
    for role, body in EARLIER:
        _row(ship, role, body)
    return list(EARLIER)


def _rows(ship: SimpleNamespace) -> list[tuple[str, str]]:
    """The transcript as sorted (role, body) pairs: two rows may carry the same clock value."""
    return sorted((row.role, row.body) for row in ship.store.list_messages(ship.thread_id))


def _episodes(ship: SimpleNamespace) -> list[str]:
    """What was said in each turn the member remembers."""
    stored = ship.runtime.episodic_memory.store.await_args_list
    return [call.args[0].user_input.partition("Captain: ")[2] for call in stored]


def _model_down(ship: SimpleNamespace) -> DeferredTurnQueue:
    """The model is reported down, and turns without a reply may be held for it."""
    queue = DeferredTurnQueue(dispatch=AsyncMock(return_value=""), post=MagicMock(), is_healthy=lambda: False)
    ship.runtime.deferred_turn_queue = queue
    ship.runtime.llm_client.get_health_status.return_value = {
        "overall": "degraded",
        "tiers": {"standard": {"status": "unreachable", "endpoint_cooldown_remaining_seconds": 5.0}},
    }
    return queue


@contextmanager
def _each_connection(store: ChatThreadStore, prepare: Callable[[sqlite3.Connection], object]) -> Iterator[None]:
    """Prepare every connection the store makes for its own use, in whichever thread it makes it."""
    connect = store._connect

    def _prepared() -> sqlite3.Connection:
        conn = connect()
        prepare(conn)
        return conn

    with patch.object(store, "_connect", _prepared):
        yield


async def _retention_sweep(store: ChatThreadStore) -> int:
    """The vessel's own retention sweep, three days from now with a limit of one day: every thread is old enough."""
    return await TranscriptReaper(store, retention_days=1, clock=lambda: time.time() + 3 * 86400).sweep_once()


@pytest.mark.parametrize("talked", [False, True], ids=["empty_thread", "earlier_talk"])
async def test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_generated(
    tmp_path: Path, talked: bool,
) -> None:
    with _ship(tmp_path) as ship:
        before = _earlier_talk(ship) if talked else []
        ship.during = lambda: _say(ship, WORDS)

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*before, ("captain", WORDS), ("agent", ANSWER)])
        assert (result["system"], result["response"], result["thread_id"]) == (True, "", ship.thread_id)
        assert _episodes(ship) == [WORDS]


async def test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_finished(tmp_path: Path) -> None:
    with _ship(tmp_path) as ship:
        # The last reply steps are running when the Captain's row arrives.
        agent = ship.runtime.registry.get.return_value
        agent.mark_reply_emitted.side_effect = lambda: _row(ship, "captain", WORDS)

        result = await _say(ship, GREETING)

        assert _rows(ship) == [("captain", WORDS)]
        assert (result["system"], result["response"]) == (True, "")


@pytest.mark.parametrize("situation", ["empty_thread", "earlier_talk", "system_row"])
async def test_a_greeting_nobody_spoke_over_is_saved(tmp_path: Path, situation: str) -> None:
    with _ship(tmp_path) as ship:
        others = _earlier_talk(ship) if situation == "earlier_talk" else []
        if situation == "system_row":
            others = [("system", NOTE)]
            ship.during = lambda: _rows_arrive(ship, [("system", NOTE)])

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*others, ("agent", HELLO)])
        assert result["response"] == HELLO
        assert "system" not in result
        assert _episodes(ship) == [GREETING]


async def test_two_questions_at_once_both_keep_their_answers(tmp_path: Path) -> None:
    with _ship(tmp_path) as ship:
        ship.slow = WORDS
        ship.during = lambda: _say(ship, SECOND)

        result = await _say(ship, WORDS)

        assert result["response"] == ANSWER
        assert _rows(ship) == sorted([
            ("captain", WORDS), ("agent", ANSWER), ("captain", SECOND), ("agent", SECOND_ANSWER),
        ])


@pytest.mark.parametrize(
    ("failing", "saved"),
    [({1}, True), ({2, 3}, True), ({2}, False)],
    ids=["at_the_start", "both_checks", "first_check_only"],
)
async def test_a_count_that_fails_decides_nothing_and_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, failing: set[int], saved: bool,
) -> None:
    """A greeting turn counts at its start (1), after the model answered (2) and before the save (3)."""
    with _ship(tmp_path) as ship:
        before = _earlier_talk(ship)
        count = ship.store.count_messages
        calls: list[str] = []

        def _counts(thread_id: str, **kwargs: Any) -> int:
            calls.append(thread_id)
            if len(calls) in failing:
                raise OSError("the store did not answer")
            return count(thread_id, **kwargs)

        ship.during = lambda: _rows_arrive(ship, [("captain", WORDS)])
        caplog.set_level(logging.WARNING, logger="probos.routers.agents")
        with patch.object(ship.store, "count_messages", side_effect=_counts):
            result = await _say(ship, GREETING)

        greeting = [("agent", HELLO)] if saved else []
        assert _rows(ship) == sorted([*before, ("captain", WORDS), *greeting])
        assert result.get("system", False) is not saved
        lines = [record.getMessage() for record in caplog.records if "BF-1023: could not" in record.getMessage()]
        assert len(lines) == len(failing)
        assert all(ship.thread_id in line and line.endswith("has no result") for line in lines)


async def test_a_greeting_the_model_could_not_answer_is_not_held_once_the_captain_spoke(tmp_path: Path) -> None:
    with _ship(tmp_path, hello="") as ship:
        queue = _model_down(ship)
        ship.during = lambda: _say(ship, WORDS)

        await _say(ship, GREETING)

        assert queue.held_count() == 0
        assert _rows(ship) == sorted([("captain", WORDS), ("agent", ANSWER)])


@pytest.mark.parametrize("hello", [HELLO, ""], ids=["with_a_reply", "with_no_text"])
async def test_a_busy_thread_does_not_hide_the_captains_words(tmp_path: Path, hello: str) -> None:
    with _ship(tmp_path, hello=hello) as ship:
        queue = _model_down(ship)
        ship.during = lambda: _rows_arrive(ship, [("captain", WORDS), *CHATTER])

        result = await _say(ship, GREETING)

        assert queue.held_count() == 0
        assert _rows(ship) == sorted([("captain", WORDS), *CHATTER])
        assert (result["system"], result["response"]) == (True, "")
        assert _episodes(ship) == []


def test_the_store_counts_one_role_of_one_thread_whatever_the_clock_says(tmp_path: Path) -> None:
    ticks = itertools.count(1000.0, -1.0)  # a clock that runs backwards: the newest row carries the oldest time
    store = ChatThreadStore(tmp_path / "threads.db", clock=lambda: next(ticks))
    here = store.create_thread(title="Here", participants=["test-agent"]).id
    elsewhere = store.create_thread(title="Elsewhere", participants=["test-agent"]).id
    for role, body in CHATTER:
        store.append_message(here, author_id="test-agent", role=role, body=body)
    store.append_message(elsewhere, author_id="captain", role="captain", body=WORDS)
    assert store.count_messages(here, role="captain") == 0

    store.append_message(here, author_id="captain", role="captain", body=WORDS)

    assert store.count_messages(here, role="captain") == 1
    assert store.count_messages(here, role="agent") == len(CHATTER)
    assert store.count_messages("no-such-thread", role="captain") == 0


@pytest.mark.parametrize("by", ["the_reaper", "delete_thread"])
async def test_no_message_slips_into_the_removal_of_a_thread(tmp_path: Path, by: str) -> None:
    store = ChatThreadStore(tmp_path / "threads.db")
    other = ChatThreadStore(tmp_path / "threads.db")  # a second writer of the same file
    thread_id = store.create_thread(title="Quiet", participants=["test-agent"]).id
    store.append_message(thread_id, author_id="captain", role="captain", body=SECOND)
    answers: list[str] = []

    def _speak_before_the_thread_goes(statement: str) -> None:
        # SQLite reports a statement as it starts: the messages are deleted by now, the thread row is not.
        if not statement.startswith("DELETE FROM chat_threads WHERE"):
            return
        try:
            other.append_message(thread_id, author_id="captain", role="captain", body=WORDS)
        except sqlite3.OperationalError as error:
            answers.append(str(error))
        else:
            answers.append("saved")

    with (
        # The vessel's writer would wait for the lock; this one gives up at once, so the test needs no timing.
        _each_connection(other, lambda conn: conn.execute("PRAGMA busy_timeout = 0")),
        _each_connection(store, lambda conn: conn.set_trace_callback(_speak_before_the_thread_goes)),
    ):
        removed = await _retention_sweep(store) if by == "the_reaper" else store.delete_thread(thread_id)

    assert answers == ["database is locked"]
    assert removed == 1
    assert store.get_thread(thread_id) is None
    assert store.count_messages(thread_id, role="captain") == 0
    assert other.append_message(thread_id, author_id="captain", role="captain", body=WORDS) is None


@pytest.mark.parametrize("hello", [HELLO, ""], ids=["with_a_reply", "with_no_text"])
async def test_a_removal_that_fails_half_way_does_not_hide_the_captains_words(tmp_path: Path, hello: str) -> None:
    with _ship(tmp_path, hello=hello) as ship:
        before = _earlier_talk(ship)  # one message of the Captain's, so a lost one and a new one add up to the same
        queue = _model_down(ship)
        refused: list[str] = []

        def _keep_the_thread_row(action: int, table: str | None, *_rest: str | None) -> int:
            if (action, table) != (sqlite3.SQLITE_DELETE, "chat_threads"):
                return sqlite3.SQLITE_OK
            refused.append("the thread row")
            return sqlite3.SQLITE_DENY

        async def _a_failed_sweep_then_words() -> None:
            with _each_connection(ship.store, lambda conn: conn.set_authorizer(_keep_the_thread_row)):
                assert await _retention_sweep(ship.store) == 0
            assert refused, "premise: the sweep reached the second half of the removal"
            _row(ship, "captain", WORDS)

        ship.during = _a_failed_sweep_then_words

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*before, ("captain", WORDS)])
        assert queue.held_count() == 0
        assert (result["system"], result["response"]) == (True, "")
        assert _episodes(ship) == []
        assert ship.store.tombstones_for_participant(["test-agent"]) == []
