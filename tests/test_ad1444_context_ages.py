"""AD-1444 (#2316): the review prompt says how old each item is, and names a source that could not be read.

Real objects: WardRoomService, ProactiveCognitiveLoop, BridgeAlertService, EventLog and a CognitiveAgent. Not real: the
runtime and its ontology (small stand-ins), ``time.time`` (a controlled clock) and the agent's model (it records each
prompt), all from the rig of tests/test_ad1438_ward_room_read_shadow.py. A read that must fail is patched to raise, and
``_prompts`` empties the single call's own time header. Each item's time is written, not waited for, so nothing sleeps.
The loop's switch is set directly, so that on a tree without the change a case goes red on the prompt and not on a
missing method.
"""

from __future__ import annotations

import ast
import inspect
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from probos.bridge_alerts import AlertSeverity, BridgeAlert, BridgeAlertService
from probos.cognitive.sub_tasks.analyze import _build_situation_review_prompt
from probos.config import ProactiveCognitiveConfig
from probos.proactive import ProactiveCognitiveLoop
from probos.startup.finalize import finalize_startup
from probos.substrate.event_log import EventLog
from tests.test_ad1438_ward_room_read_shadow import DEPARTMENT, Ship, one_slot_agent, open_ship
from tests.test_bf925_event_log_window import _write_at

NOW = 1_800_000_000.0
POST_AGE, ALERT_AGE, EVENT_AGE = 252.0, 65.0, 7200.0
MARKS = (" [4m 12s ago]", " [1m 5s ago]", " [2h 0m ago]")
NO_MARKS = ("", "", "")

# source: (the chain's heading, the single call's heading, the line for a failed read)
SOURCES = {
    "ward-room": (
        "Recent Ward Room discussion:", "Recent Ward Room discussion in your department:",
        "[The Ward Room could not be read in full just now. Posts may be missing here.]",
    ),
    "alerts": (
        "Recent bridge alerts:", "Recent bridge alerts:",
        "[The bridge alerts could not be read just now. Alerts may be missing here.]",
    ),
    "events": (
        "Recent system events:", "Recent system events:",
        "[The system events could not be read just now. Events may be missing here.]",
    ),
}


def _ages() -> ModuleType:
    """The module of this change, imported late so that a tree without it fails case by case."""
    from probos.cognitive import context_ages

    return context_ages


def _utc_text(at: float) -> str:
    return datetime.fromtimestamp(at, tz=timezone.utc).isoformat()


def _alerts(at: float) -> BridgeAlertService:
    """A real alert service that holds one alert made at ``at``."""
    service = BridgeAlertService()
    service._record(BridgeAlert(
        id="alert-1", severity=AlertSeverity.ADVISORY, source="trust_network", alert_type="trust_drop",
        title="Trust drop", detail="detail", department=None, dedup_key="trust:1", timestamp=at,
    ))
    return service


@asynccontextmanager
async def _stocked_ship(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, ages: bool,
) -> AsyncIterator[tuple[Ship, Any]]:
    """A ship with one post, one alert and one event of known ages, a real agent, and the agent's recording model."""
    log = EventLog(db_path=tmp_path / "events.db")
    await log.start()
    try:
        async with open_ship(tmp_path, monkeypatch, counting=False) as ship:
            made = await ship.thread(DEPARTMENT, "Relay")
            ship.clock.now = made.created_at + POST_AGE
            await _write_at(log, ship.clock.now - EVENT_AGE)
            ship.runtime.event_log = log
            ship.runtime.bridge_alerts = _alerts(ship.clock.now - ALERT_AGE)
            ship.loop._context_ages = ages
            ship.agent, llm = one_slot_agent()
            yield ship, llm
    finally:
        await log.stop()


async def _gather(ship: Ship) -> dict[str, Any]:
    return await ship.loop._gather_context(ship.agent, 0.9)


async def _prompts(ship: Ship, parts: dict[str, Any]) -> tuple[str, str]:
    """The chain's analysis prompt and the single-call prompt for one gathered context."""
    agent = ship.agent
    agent._build_temporal_context = lambda: ""  # that header reads the real clock
    observation = {
        "context": "", "_agent_type": "engineering_officer", "_agent_rank": None, "_skill_profile": None,
        **agent._build_situation_awareness(parts),
    }
    _system, chain = _build_situation_review_prompt(observation, [], "Scotty", "engineering")
    single = await agent._build_user_message({
        "intent": "proactive_think",
        "params": {"context_parts": parts, "trust_score": 0.7, "agency_level": "suggestive", "duty": None},
    })
    return chain, single


def _blocks(parts: dict[str, Any], marks: tuple[str, str, str]) -> tuple[list[str], list[str]]:
    """The three sections as the chain and as the single call print them; with ``NO_MARKS``, today's text."""
    post, alert, event = marks
    (item,) = parts["ward_room_activity"]
    line = f"  - [thread] thread:{item['thread_id'][:8]} post:{item['post_id'][:8]}{post} peer: {item['body']}"
    shared = [
        f"Recent bridge alerts:\n  - [advisory]{alert} Trust drop (from trust_network)",
        f"Recent system events:\n  - [test]{event} backdated",
    ]
    chain_heading, single_heading, _failed = SOURCES["ward-room"]
    return [f"{chain_heading}\n{line}", *shared], [f"{single_heading}\n{line}", *shared]


def _break(ship: Ship, monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    """Make the read of one source raise."""
    broken = RuntimeError("database is locked")
    if source == "ward-room":
        monkeypatch.setattr(ship.ward_room, "list_channels", AsyncMock(side_effect=broken))
    elif source == "alerts":
        monkeypatch.setattr(ship.runtime.bridge_alerts, "get_recent_alerts", MagicMock(side_effect=broken))
    else:
        monkeypatch.setattr(ship.runtime.event_log, "query", AsyncMock(side_effect=broken))


@pytest.mark.parametrize(("ages", "saved"), [
    pytest.param(False, False, id="off"),
    pytest.param(True, False, id="on"),
    pytest.param(True, True, id="on-from-the-saved-position"),
])
async def test_the_gathered_ages_reach_both_prompts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ages: bool, saved: bool,
) -> None:
    """From the stored rows to the prompt that the model gets. Off, each section is exactly today's."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=ages) as (ship, llm):
        ship.loop._from_saved_position = saved
        parts = await _gather(ship)
        chain_blocks, single_blocks = _blocks(parts, MARKS if ages else NO_MARKS)
        chain, _single = await _prompts(ship, parts)
        for block in chain_blocks:
            assert block in chain
        await ship.think()
        ((asked, _snapshot),) = llm.calls
        for block in single_blocks:
            assert block in asked


async def test_on_adds_the_marks_and_nothing_else(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        await _gather(ship)  # the first gather may note things in the agent's working memory
        before = await _prompts(ship, await _gather(ship))
        ship.loop._context_ages = True
        after = await _prompts(ship, await _gather(ship))
        assert after != before
        for mark in MARKS:
            after = (after[0].replace(mark, ""), after[1].replace(mark, ""))
        assert after == before


async def test_an_item_whose_time_is_not_known_says_so(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.runtime.bridge_alerts = _alerts(0.0)
        for prompt in await _prompts(ship, await _gather(ship)):
            assert "  - [advisory] [age unknown] Trust drop (from trust_network)" in prompt


@pytest.mark.parametrize(("made_at", "expected"), [
    pytest.param(NOW - 252, "4m 12s ago", id="number"),
    pytest.param(_utc_text(NOW - 252), "4m 12s ago", id="iso-offset"),
    pytest.param(_utc_text(NOW - 252).replace("+00:00", "Z"), "4m 12s ago", id="iso-z"),
    pytest.param(NOW + 0.5, "0s ago", id="within-a-second"),
])
def test_an_age_is_now_minus_the_items_own_time(made_at: object, expected: str) -> None:
    assert _ages().item_age(made_at, NOW) == expected


@pytest.mark.parametrize("made_at", [
    pytest.param(None, id="missing"),
    pytest.param(0.0, id="zero"),
    pytest.param("1970-01-01T00:00:00+00:00", id="iso-zero"),
    pytest.param(math.nan, id="not-finite"),
    pytest.param("yesterday", id="not-a-time"),
    pytest.param(_utc_text(NOW - 864_000).replace("+00:00", ""), id="no-offset"),
    pytest.param(NOW + 2, id="later-than-now"),
    pytest.param(True, id="boolean"),
])
def test_a_time_that_cannot_be_used_gives_no_number(made_at: object) -> None:
    assert _ages().item_age(made_at, NOW) == "age unknown"


@pytest.mark.parametrize("source", list(SOURCES))
async def test_a_source_that_could_not_be_read_is_named_under_its_heading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str,
) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        _break(ship, monkeypatch, source)
        chain, single = await _prompts(ship, await _gather(ship))
        chain_heading, single_heading, line = SOURCES[source]
        assert f"{chain_heading}\n  {line}" in chain
        assert f"{single_heading}\n  {line}" in single
        assert (chain.count("could not be read"), single.count("could not be read")) == (1, 1)


@pytest.mark.parametrize("source", list(SOURCES))
async def test_off_a_failed_read_prints_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    async with _stocked_ship(tmp_path, monkeypatch, ages=False) as (ship, _llm):
        _break(ship, monkeypatch, source)
        chain, single = await _prompts(ship, await _gather(ship))
        chain_heading, single_heading, _line = SOURCES[source]
        assert chain_heading not in chain and single_heading not in single
        assert "could not be read" not in chain + single


@pytest.mark.parametrize(("saved", "kept"), [
    pytest.param(False, True, id="one-cooldown-back"),
    pytest.param(True, False, id="from-the-saved-position"),
])
async def test_a_ward_room_read_that_fails_half_way_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, saved: bool, kept: bool,
) -> None:
    """The department is read and All Hands is not: what was read stays where the gather keeps it, beside the line."""
    async with _stocked_ship(tmp_path, monkeypatch, ages=True) as (ship, _llm):
        ship.loop._from_saved_position = saved
        await ship.thread("All Hands", "Notice")
        real = ship.ward_room.get_recent_activity

        async def half(channel_id: str, since: float, limit: int = 10) -> list[dict[str, Any]]:
            if channel_id == ship.channels["All Hands"].id:
                raise RuntimeError("database is locked")
            return await real(channel_id, since=since, limit=limit)

        monkeypatch.setattr(ship.ward_room, "get_recent_activity", half)
        chain_heading, single_heading, line = SOURCES["ward-room"]
        chain, single = await _prompts(ship, await _gather(ship))
        for prompt, heading in ((chain, chain_heading), (single, single_heading)):
            assert f"{heading}\n  {line}" in prompt
            assert (" [4m 13s ago] peer: " in prompt) is kept


def test_the_setting_is_off_and_takes_only_a_boolean() -> None:
    assert ProactiveCognitiveConfig().context_ages_enabled is False
    for value in (1, "yes", None):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(context_ages_enabled=value)


def test_startup_passes_the_setting_to_the_loop_before_it_starts() -> None:
    loop = ProactiveCognitiveLoop()
    assert loop._context_ages is False
    loop.set_context_ages(True)
    assert loop._context_ages is True
    calls = [node for node in ast.walk(ast.parse(inspect.getsource(finalize_startup))) if isinstance(node, ast.Call)]
    switch = [node for node in calls if getattr(node.func, "attr", None) == "set_context_ages"]
    starts = [
        node for node in calls
        if getattr(node.func, "attr", None) == "start" and getattr(node.func.value, "id", None) == "proactive_loop"
    ]
    assert len(switch) == 1 and switch[0].lineno < starts[0].lineno
    assert ast.unparse(switch[0].args[0]) == "config.proactive_cognitive.context_ages_enabled"
