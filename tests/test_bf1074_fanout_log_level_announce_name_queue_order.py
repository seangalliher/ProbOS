"""BF-1074 (#2143 slice C): the fan-out's lost-vocabulary and failed-scan lines log at WARNING; a work notice writes a
member with no callsign by its plain slot id; a full cognitive queue sheds the newest item of the lowest priority.

Contract: prompts/bf-1074-fanout-log-level-dead-handler-announce-name-queue-comment-imports.md (section 5). The fan-out
cases run _assemble_speaker_signals over slice 2b's room (tests/test_bf1057_s2b_handoff_parsers.py) with the real
registry over the default crew. The notice cases drive a real AgentWorkRunner over stand-in services that record what
it posts; the item's provenance is read by the real read_agent_work, and the posted body is read back by the Ward
Room's own mention reader. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest

from probos.agent_work import AgentWorkNotice, read_agent_work
from probos.agent_work_runner import AgentWorkRunner
from probos.callsign_grammar import find_mentions
from probos.cognitive.queue import AgentCognitiveQueue
from probos.routers import thread_fanout
from probos.types import Priority
from probos.workforce import AGENT_WORK_METADATA_KEY
from tests.test_bf1057_s2b_handoff_parsers import _CountingCallsigns, _mentioned

_FANOUT_LOGGER = thread_fanout.__name__
_CALLSIGNS = {"forge-1": "Forge", "pulaski-1": "Pulaski"}
_KNOWN = tuple(_CALLSIGNS.values())
_BARE = "operations_officer-0"  # a member with no callsign: callsign_of gives its slot id back, as finalize's does
_ITEM_ID = "wi-00001-abc"


def _records(caplog: Any, start: str) -> list[logging.LogRecord]:
    """The records of the fan-out's logger whose message starts with ``start`` (``caplog`` is pytest's log capture)."""
    return [r for r in caplog.records if r.name == _FANOUT_LOGGER and r.getMessage().startswith(start)]


def test_a_failed_roster_read_logs_a_warning(caplog: Any) -> None:
    """F2 (thread_fanout.py:250): a raising roster read loses multi-word names from the hard-include set, a visible
    degradation: one WARNING with the exception, and @Tucker is still read."""
    caplog.set_level(logging.DEBUG, logger=_FANOUT_LOGGER)
    assert _mentioned(_CountingCallsigns(fail=True), "@Tucker hi", ["bones1", "tucker1"]) == {
        "bones1": False, "tucker1": True,
    }
    [record] = _records(caplog, "BF-1057: callsign vocabulary unavailable")
    assert record.levelno == logging.WARNING
    assert record.exc_info is not None and record.exc_info[0] is RuntimeError


def test_a_failed_mention_parse_logs_a_warning_and_keeps_the_leading_names(
    caplog: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2 (thread_fanout.py:258): a raising mention scan drops its names from the hard-include set: one WARNING with
    the exception. The leading run is read before the scan, so @Tucker stays hard-included."""

    def _raise(*_args: Any, **_kwargs: Any) -> list[str]:
        raise ValueError("scan failed")

    monkeypatch.setattr(thread_fanout, "find_mentions", _raise)
    caplog.set_level(logging.DEBUG, logger=_FANOUT_LOGGER)
    assert _mentioned(_CountingCallsigns(), "@Tucker hi", ["bones1", "tucker1"]) == {"bones1": False, "tucker1": True}
    [record] = _records(caplog, "AD-915: mention parse failed")
    assert record.levelno == logging.WARNING
    assert record.exc_info is not None and record.exc_info[0] is ValueError


@pytest.mark.parametrize(("slot_id", "callsign", "expected"), [
    ("forge-1", "Forge", "@Forge"),
    (_BARE, _BARE, _BARE),
])
def test_member_mention_writes_a_callsign_with_an_at_and_a_slot_id_plain(
    slot_id: str, callsign: str, expected: str,
) -> None:
    """F11: ``@callsign`` for a named member; the plain slot id when callsign_of gave the slot id back."""
    from probos.agent_work_runner import member_mention  # imported here so the other cases collect without it

    assert member_mention(slot_id, callsign) == expected


def _item() -> SimpleNamespace:
    """An open department request asked in Ward Room thread th-1, in the shape read_agent_work accepts."""
    provenance = {
        "version": 1, "kind": "request", "requester": "pulaski-1", "depth": 1, "department": "engineering",
        "tool_id": "event_log_query", "reason": "audit", "origin": {"channel": "ward_room", "thread_id": "th-1"},
    }
    return SimpleNamespace(
        id=_ITEM_ID, status="open", title="Coolant log", assigned_to=None,
        metadata={AGENT_WORK_METADATA_KEY: provenance},
    )


class _WardRoom:
    """Records what the runner posts; the department channel always exists."""

    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []
        self.threads: list[dict[str, Any]] = []

    async def create_post(self, **kwargs: Any) -> None:
        self.posts.append(kwargs)

    async def get_channel_by_department(self, department: str) -> SimpleNamespace:
        return SimpleNamespace(id=f"ch-{department}")

    async def create_thread(self, **kwargs: Any) -> None:
        self.threads.append(kwargs)


def _runner(
    item: SimpleNamespace, *, recipients: tuple[str, ...] = (), notices: tuple[AgentWorkNotice, ...] = (),
) -> tuple[AgentWorkRunner, _WardRoom]:
    members = tuple(SimpleNamespace(slot_id=slot, department="engineering") for slot in ("forge-1", _BARE, "pulaski-1"))
    service = SimpleNamespace(
        eligible_members=lambda tool_id: members,
        crew_member=lambda key: next((m for m in members if m.slot_id == key), None),
        notice_recipients=AsyncMock(return_value=recipients),
        terminal_notices_due=AsyncMock(return_value=notices),
        claim_notice=AsyncMock(return_value=True),
    )
    store = SimpleNamespace(get_work_item=AsyncMock(return_value=item), claim_work_notice=AsyncMock(return_value=True))
    ward_room = _WardRoom()
    runner = AgentWorkRunner(
        service=service, store=store, ward_room=ward_room, tools=object(), requests=object(), parking=object(),
        executor=object(), runtime=None, agents=object(), callsign_of=lambda slot: _CALLSIGNS.get(slot, slot),
    )
    return runner, ward_room


async def test_the_activation_notice_writes_a_member_without_a_callsign_by_slot_id() -> None:
    """F11 (_announce): the named member keeps @Forge, the member with no callsign is written plain, the requester is
    not told its own request; the Ward Room's mention reader then finds only the real callsign."""
    item = _item()
    runner, ward_room = _runner(item)
    assert await runner._announce(item, read_agent_work(item)) == 2
    [thread] = ward_room.threads
    assert thread["body"].split(" Pulaski asks ")[0] == f"@Forge {_BARE}"
    assert find_mentions(thread["body"], _KNOWN) == ["Forge"]
    assert thread["max_responders"] == 2


async def test_a_decline_notice_writes_a_recipient_without_a_callsign_by_slot_id() -> None:
    """F11 (decline): the requester keeps @Pulaski and a watcher with no callsign is written plain, in the thread
    the work was asked in; the reply to the decliner names both as before."""
    item = _item()
    runner, ward_room = _runner(item, recipients=("pulaski-1", _BARE))
    assert await runner.decline("forge-1", _ITEM_ID, "on the warp core") == (
        "declined", f"you declined work item wi-00001; Pulaski, {_BARE} were told",
    )
    [post] = ward_room.posts
    assert post["thread_id"] == "th-1"
    assert post["body"] == f'@Pulaski {_BARE} Forge declined work item wi-00001 ("Coolant log"): on the warp core'
    assert find_mentions(post["body"], _KNOWN) == ["Pulaski"]


async def test_an_outcome_notice_writes_a_recipient_without_a_callsign_by_slot_id() -> None:
    """F11 (deliver_due_notices): one post names every recipient told; the one with no callsign is written plain."""
    item = _item()
    notices = tuple(AgentWorkNotice(_ITEM_ID, recipient, "failed") for recipient in ("pulaski-1", _BARE))
    runner, ward_room = _runner(item, notices=notices)
    assert await runner.deliver_due_notices() == 2
    [post] = ward_room.posts
    assert post["body"] == f'@Pulaski {_BARE} Agent work wi-00001 ("Coolant log") failed before it produced a result.'
    assert find_mentions(post["body"], _KNOWN) == ["Pulaski"]


def test_a_full_queue_sheds_the_newest_item_of_the_lowest_priority() -> None:
    """B2 (queue.py:133-169): of the lowest-priority items the one with the largest enqueued_at goes, and an arrival
    of equal priority is refused (:151), so the older LOW item keeps its place. enqueued_at is set by hand: two
    back-to-back time.monotonic() reads can be equal, and on a tie the first in the queue goes instead."""
    queue = AgentCognitiveQueue(agent_id="queue-agent-1", handler=AsyncMock(), max_size=3)
    for name, priority in (("low-old", Priority.LOW), ("normal", Priority.NORMAL), ("low-new", Priority.LOW)):
        assert queue.enqueue(SimpleNamespace(intent=name), priority) is True
    for stamp, queued in enumerate(queue._queue, start=1):
        queued.enqueued_at = float(stamp)
    assert queue.enqueue(SimpleNamespace(intent="critical"), Priority.CRITICAL) is True
    assert queue.enqueue(SimpleNamespace(intent="low-late"), Priority.LOW) is False
    drained: list[str] = []
    while (item := queue._dequeue()) is not None:
        drained.append(item.intent.intent)
    assert drained == ["critical", "normal", "low-old"]
