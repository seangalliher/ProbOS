"""AD-1382 (#1948): orders carry a reason, an owner and a review date, and show when their premise is gone.

Contract: prompts/ad-1382-standing-orders-and-directives-carry-a-reason-an-owner-and-a-review-date.md. The stores, the
Ward Room, its router, the alert service, the tool registry and the agentic executor are the real ones; the model is a
stand-in.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import replace
from datetime import date, timedelta
from io import StringIO
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from rich.console import Console

from probos.api import _handle_slash_command
from probos.bridge_alerts import BridgeAlertService
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.standing_orders import get_department, standing_orders_dir
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import SystemConfig
from probos.crew_profile import Rank
from probos.directive_store import DirectiveStatus, DirectiveStore, DirectiveType, RuntimeDirective
from probos.experience.commands import commands_directives
from probos.order_reviews import NOTHING, ROWS_FILE, OrderReviews, load_rows, premise_holds, review_lines, section_keys
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.runtime import ProbOSRuntime
from probos.startup.shutdown import shutdown
from probos.tools import flag_order_tool as tool_module
from probos.tools.effect_tiers import TIER_CRITICAL, tool_tier
from probos.tools.flag_order_tool import TOOL_ID, FlagOrderTool, register_flag_order_tool
from probos.tools.permissions import ToolPermissionStore
from probos.tools.registry import ToolRegistry
from probos.types import LLMResponse
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter
from tests.test_ad1139_oracle_query_tool import _agentic_runtime
from tests.test_bf1047_shutdown_freeze import BareRuntime, _no_waits

NOW = 1_800_000_000.0
TODAY = date.fromtimestamp(NOW)
FULL = {"type": "dream_complete", "data": {"dream_type": "full"}}
TYPES = ("builder", "engineering_officer")
ROWS = """\
schema_version: 1
files:
  builder.md:
    owner: engineering_officer
    review: permanent
    premise: ["agent:builder"]
    sections:
      Keep Watch: A builder watches its own build.
  ship.md:
    owner: captain
    review: 2027-06-30
    sections:
      Keep Watch: Somebody has to.
      Old Tool:
        why: The tool was new.
        owner: engineering_officer
        premise: ["file:tools/old.py"]
"""


def _orders(tmp_path: Path, rows: str = ROWS) -> Path:
    """A small ship: three sections in two files, their rows, and the file that one of them rests on."""
    orders = tmp_path / "config" / "standing_orders"
    orders.mkdir(parents=True)
    (orders / "ship.md").write_text("# Ship\n\n## Keep Watch\nLook.\n\n## Old Tool\nUse it.\n", encoding="utf-8")
    (orders / "builder.md").write_text("# Builder\n\n## Keep Watch\nLook.\n", encoding="utf-8")
    (orders / ROWS_FILE).write_text(rows, encoding="utf-8")
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "old.py").write_text("", encoding="utf-8")
    return orders


def _store(tmp_path: Path) -> DirectiveStore:
    return DirectiveStore(db_path=str(tmp_path / "directives.db"))


def _reviews(tmp_path: Path, orders: Path, store: DirectiveStore, **given: Any) -> OrderReviews:
    values: dict[str, Any] = {"config": SystemConfig(), "agent_types": lambda: TYPES, "now": lambda: NOW, **given}
    return OrderReviews(store=store, orders_dir=orders, **values)


def _directive(store: DirectiveStore, content: str = "Report every hour.", **given: Any) -> RuntimeDirective:
    values: dict[str, Any] = {"target_agent_type": "builder", "target_department": None, **given}
    directive, _why = store.create_directive(
        issuer_type="captain", issuer_department=None, issuer_rank=Rank.SENIOR,
        directive_type=DirectiveType.CAPTAIN_ORDER, content=content, **values,
    )
    assert directive is not None
    return directive


def _held(store: DirectiveStore) -> list[dict[str, Any]]:
    return [directive.to_dict() for directive in store.all_directives(include_inactive=True)]


def _found(reviews: OrderReviews) -> list[tuple[str, str]]:
    return [(finding.kind, finding.key) for finding in reviews.findings()]


async def _typed(reviews: OrderReviews, args: str) -> str:
    out = StringIO()
    console = Console(file=out, force_terminal=False, no_color=True, width=400)
    await commands_directives.cmd_orders(SimpleNamespace(order_reviews=reviews), console, args)  # type: ignore[arg-type]
    return out.getvalue()


# --- the rows ------------------------------------------------------------------------------------------------------


def test_every_section_has_a_row_and_every_row_a_section() -> None:
    orders = standing_orders_dir()
    rows, keys = load_rows(orders), section_keys(orders)
    assert "ship.md#Import Conventions" in keys and len(keys) > 100  # the search finds sections
    assert len(set(keys)) == len(keys)
    assert sorted(set(keys) - set(rows)) == [], f"add a row to {ROWS_FILE} for each of these"
    assert sorted(set(rows) - set(keys)) == [], f"remove these rows from {ROWS_FILE}"
    assert {row.owner for row in rows.values() if row.owner != "captain" and get_department(row.owner) is None} == set()


@pytest.mark.parametrize(("old", "new"), [
    pytest.param("Somebody has to.", '""', id="no-reason"),
    pytest.param("2027-06-30", "next summer", id="no-date"),
    pytest.param("file:tools/old.py", "feeling:old", id="unknown-premise"),
    pytest.param("    owner: captain\n", "", id="no-owner"),
])
def test_a_row_must_say_why_and_when(tmp_path: Path, old: str, new: str) -> None:
    assert ROWS.count(old) == 1
    with pytest.raises((ValueError, KeyError)):
        load_rows(_orders(tmp_path, ROWS.replace(old, new)))


def test_a_section_and_its_row_that_do_not_meet_are_reported(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    reviews = _reviews(tmp_path, orders, _store(tmp_path))
    assert reviews.findings() == [] and review_lines([]) == [NOTHING]
    (orders / "ship.md").write_text("# Ship\n\n## Keep Watch\nLook.\n\n## New Tool\nUse it.\n", encoding="utf-8")
    assert _found(reviews) == [("premise", "ship.md#Old Tool"), ("missing", "ship.md#New Tool")]


def test_an_unreadable_row_file_is_said_and_the_rest_still_listed(tmp_path: Path) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    found = _found(_reviews(tmp_path, _orders(tmp_path, "files: ["), store))
    assert ("missing", ROWS_FILE) in found and ("missing", f"directive:{directive.id[:8]}") in found
    assert ("missing", "ship.md#Old Tool") in found


# --- the check -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("premise", "holds"), [
    ("file:tools/old.py", True), ("file:tools", True), ("file:tools/gone.py", False),
    ("setting:avatar_telemetry.divergence_detection", True), ("setting:avatar_telemetry.gone", False),
    ("setting:avatar_telemetry.divergence_detection.deeper", False),
    ("agent:builder", True), ("agent:gone", False),
])
def test_a_premise_is_a_named_thing_that_exists(tmp_path: Path, premise: str, holds: bool) -> None:
    _orders(tmp_path)
    assert premise_holds(premise, root=tmp_path, config=SystemConfig(), agent_types=TYPES) is holds


@pytest.mark.parametrize(("review", "due"), [
    pytest.param((TODAY + timedelta(days=1)).isoformat(), False, id="tomorrow"),
    pytest.param(TODAY.isoformat(), True, id="today"),
    pytest.param((TODAY - timedelta(days=1)).isoformat(), True, id="yesterday"),
    pytest.param("permanent", False, id="permanent"),
])
def test_an_order_is_due_on_its_review_date(tmp_path: Path, review: str, due: bool) -> None:
    store = _store(tmp_path)
    directive = _directive(store, reason="The dock is busy.", review=review)
    reviews = _reviews(tmp_path, _orders(tmp_path, ROWS.replace("2027-06-30", review)), store)
    keys = [f"directive:{directive.id[:8]}", "ship.md#Keep Watch", "ship.md#Old Tool"]
    assert _found(reviews) == ([("due", key) for key in keys] if due else [])


async def test_an_old_directive_is_missing_a_reason_until_somebody_gives_it(tmp_path: Path) -> None:
    store = _store(tmp_path)
    old = _directive(store).to_dict()
    del old["reason"], old["review"]  # as it was written before AD-1382
    store._conn.execute("UPDATE directives SET data = ?", (json.dumps(old),))
    reviews = _reviews(tmp_path, _orders(tmp_path), store)
    key = f"directive:{old['id'][:8]}"
    assert f"- missing: {key} (owner captain)" in await _typed(reviews, "review")
    assert "Usage:" in await _typed(reviews, f"why {key} someday The dock is busy.")
    assert _found(reviews) == [("missing", key)]
    assert "Recorded" in await _typed(reviews, f"why {key} 2027-09-01 The dock is busy [until autumn].")
    assert NOTHING in await _typed(reviews, "review")
    kept = store.get(old["id"])
    assert kept is not None and (kept.reason, kept.review) == ("The dock is busy [until autumn].", "2027-09-01")
    assert {name: value for name, value in kept.to_dict().items() if name not in ("reason", "review")} == old


async def test_the_list_prints_the_words_as_they_were_written(tmp_path: Path) -> None:
    store = _store(tmp_path)
    store.add_flag("ship.md#Old Tool", "builder", "It says [bold]use it[/bold] and [red].")
    listed = await _typed(_reviews(tmp_path, _orders(tmp_path), store), "review")
    assert "builder says: It says [bold]use it[/bold] and [red]." in listed


@pytest.mark.parametrize("said", [
    pytest.param("%%%%%%%%", id="wildcards"),
    pytest.param("________", id="any-eight"),
    pytest.param("5eed5ee", id="too-short"),
    pytest.param("d1948a00", id="two-directives"),
])
async def test_a_reason_is_refused_unless_it_names_one_directive(tmp_path: Path, said: str) -> None:
    store = _store(tmp_path)
    given = _directive(store)
    for start, last in (("d1948a00", 1), ("d1948a00", 2), ("5eed5eed", 3)):
        store.add(replace(given, id=f"{start}-0000-4000-8000-00000000000{last}"))
    before = _held(store)
    reviews = _reviews(tmp_path, _orders(tmp_path), store)

    assert store.explain(said, "The dock is busy.", "permanent") is None
    async with _client(reviews) as client:
        body = {"content": "Never report.", "reason": "The dock is busy.", "review": "permanent"}
        assert (await client.patch(f"/api/crew/directives/{quote(said)}", json=body)).status_code == 404
    assert "Not the id of one active directive" in await _typed(reviews, f"why {said} permanent The dock is busy.")
    assert _held(store) == before

    named = store.explain("5eed5eed", "The dock is busy.", "permanent")  # the same call, with an id that is one
    assert named is not None and named.id == "5eed5eed-0000-4000-8000-000000000003"


@pytest.mark.parametrize(("said", "taken"), [
    pytest.param("5EED5EED-0000-4000-8000-00000000000A", True, id="whole"),
    pytest.param("5EED5EED", True, id="start"),
    pytest.param("5eed5eed-0000-4000-8000-00000000000a", False, id="whole-in-small-letters"),
    pytest.param("5eed5eed", False, id="start-in-small-letters"),
])
def test_an_id_is_taken_in_the_case_it_is_stored_in(tmp_path: Path, said: str, taken: bool) -> None:
    store = _store(tmp_path)
    store.add(replace(_directive(store), id="5EED5EED-0000-4000-8000-00000000000A"))
    before = _held(store)
    named = store.explain(said, "The dock is busy.", "permanent")
    assert (named is not None and named.id == "5EED5EED-0000-4000-8000-00000000000A") is taken
    assert (_held(store) == before) is not taken


@pytest.mark.parametrize(("given", "kinds"), [
    pytest.param({"target_agent_type": "gone", "reason": "r", "review": "permanent"}, ["premise"], id="target-gone"),
    pytest.param({"target_agent_type": "*", "reason": "r", "review": "permanent"}, [], id="broadcast"),
    pytest.param({"reason": "r", "expires_at": NOW + 60}, [], id="lapses-by-itself"),
    pytest.param({"expires_at": NOW - 60}, [], id="already-lapsed"),
    pytest.param({"reason": "r"}, ["missing"], id="no-review-date"),
])
def test_what_a_directive_needs(tmp_path: Path, given: dict[str, Any], kinds: list[str]) -> None:
    store = _store(tmp_path)
    _directive(store, **given)
    assert [kind for kind, _key in _found(_reviews(tmp_path, _orders(tmp_path), store))] == kinds


async def test_a_check_changes_no_order(tmp_path: Path) -> None:
    store = _store(tmp_path)
    for target in ("builder", "gone"):
        _directive(store, f"Report to {target}.", target_agent_type=target)
    store.add_flag("ship.md#Old Tool", "builder", "The tool is gone.")
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()

    def _state() -> Any:
        return _held(store), {path.name: path.read_bytes() for path in orders.iterdir()}, store.open_flags()

    before = _state()
    reviews = _reviews(tmp_path, orders, store, alerts=BridgeAlertService(), deliver=AsyncMock(return_value=True))
    assert {kind for kind, _key in _found(reviews)} == {"premise", "flagged", "missing"}
    await reviews.on_event(FULL)
    assert _state() == before


# --- the schedule --------------------------------------------------------------------------------------------------


async def test_a_full_dream_alerts_once_for_each_new_finding(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _directive(store)  # no reason: on the list, and no alert
    posted: list[Any] = []

    async def _deliver(alert: Any) -> bool:
        posted.append(alert)
        return True

    reviews = _reviews(
        tmp_path, _orders(tmp_path), store, alerts=BridgeAlertService(cooldown_seconds=0), deliver=_deliver,
    )
    await reviews.on_event(FULL)
    assert posted == []
    (tmp_path / "tools" / "old.py").unlink()
    await reviews.on_event({"type": "dream_complete", "data": {"dream_type": "micro"}})
    assert posted == []
    await reviews.on_event(FULL)
    await reviews.on_event(FULL)
    assert len(posted) == 1
    assert "- premise: ship.md#Old Tool (owner engineering_officer): file:tools/old.py" in posted[0].detail
    assert "directive:" not in posted[0].detail
    store.add_flag("ship.md#Keep Watch", "builder", "Nobody is left to watch.")
    await reviews.on_event(FULL)
    assert len(posted) == 2 and "builder says: Nobody is left to watch." in posted[1].detail


async def test_another_finding_of_the_same_order_alerts_too(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ticks = count(1)
    monkeypatch.setattr("probos.directive_store.time", SimpleNamespace(time=lambda: float(next(ticks))))
    store = _store(tmp_path)
    orders = _orders(tmp_path, ROWS.replace('"file:tools/old.py"', '"file:tools/old.py", "file:tools/new.py"'))
    (tmp_path / "tools" / "new.py").write_text("", encoding="utf-8")
    deliver = AsyncMock(return_value=True)
    reviews = _reviews(tmp_path, orders, store, alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver)
    key = "ship.md#Old Tool"

    async def _alerts() -> int:
        """How many alerts were posted, after one more full dream."""
        await reviews.on_event(FULL)
        return deliver.await_count

    (tmp_path / "tools" / "old.py").unlink()
    assert await _alerts() == 1
    (tmp_path / "tools" / "new.py").unlink()
    assert await _alerts() == 2
    store.add_flag(key, "builder", "The tool is gone.")
    assert await _alerts() == 3
    store.add_flag(key, "builder", "The tool is still gone.")  # the open flag again, in other words
    assert await _alerts() == 3
    store.add_flag(key, "engineering_officer", "The tool is gone.")
    assert await _alerts() == 4
    assert store.settle_flags(key) == 2
    store.add_flag(key, "builder", "The tool is gone.")  # a new flag, though no dream saw the list without one
    assert await _alerts() == 5


async def test_an_alert_that_was_not_posted_is_raised_again(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()
    deliver = AsyncMock(side_effect=[False, True])
    reviews = _reviews(
        tmp_path, orders, _store(tmp_path), alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver,
    )
    for _dream in range(3):
        await reviews.on_event(FULL)
    assert deliver.await_count == 2


async def test_a_check_that_raises_is_one_warning(tmp_path: Path, caplog: Any) -> None:
    def _broken() -> Any:
        raise RuntimeError("no spawner")

    reviews = _reviews(tmp_path, _orders(tmp_path), _store(tmp_path), agent_types=_broken)
    with caplog.at_level(logging.WARNING, logger="probos.order_reviews"):
        await reviews.on_event(FULL)
    assert [record.levelno for record in caplog.records if record.name == "probos.order_reviews"] == [logging.WARNING]


async def test_ended_reviews_do_nothing_after_a_dream(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (tmp_path / "tools" / "old.py").unlink()
    deliver = AsyncMock(return_value=True)
    reviews = _reviews(
        tmp_path, orders, _store(tmp_path), alerts=BridgeAlertService(cooldown_seconds=0), deliver=deliver,
    )
    reviews.end()
    await reviews.on_event(FULL)
    assert deliver.await_count == 0
    assert _found(reviews) == [("premise", "ship.md#Old Tool")]  # there was something to report


# --- the flag ------------------------------------------------------------------------------------------------------


AGENT = SimpleNamespace(id="scotty-0", agent_type="builder")
AGENTS = SimpleNamespace(get=lambda agent_id: AGENT if agent_id == AGENT.id else None)
CALLSIGNS = SimpleNamespace(get_callsign=lambda kind: {"engineering_officer": "LaForge", "builder": "Scotty"}.get(kind, ""))
WHY = "tools/old.py was removed from the ship."


class _FlagLLM:
    """One ``flag_order`` call, then a final answer."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments={"order": "## Old Tool", "why": WHY}, id="flag-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="flagged", tokens_used=1, content_blocks=[TextBlock(text="flagged")])


def _router(ward_room: WardRoomService) -> WardRoomRouter:
    return WardRoomRouter(
        ward_room=ward_room, registry=MagicMock(), intent_bus=MagicMock(), trust_network=MagicMock(), ontology=None,
        callsign_registry=CALLSIGNS, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(),
    )


async def test_an_agent_flags_an_order_in_its_turn_and_the_captain_sees_and_settles_it(tmp_path: Path) -> None:
    orders = _orders(tmp_path)
    (orders / "surgeon.md").write_text("# Surgeon\n\n## Old Tool\nAnother order.\n", encoding="utf-8")  # not hers
    (orders / ROWS_FILE).write_text(
        ROWS + "  surgeon.md:\n    owner: captain\n    review: permanent\n    sections:\n      Old Tool: Not hers.\n",
        encoding="utf-8",
    )
    reviews = _reviews(tmp_path, orders, _store(tmp_path))
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        assert register_flag_order_tool(
            registry, reviews=reviews, agents=AGENTS, callsigns=CALLSIGNS, router=_router(ward_room),
        )
        llm = _FlagLLM()
        await WorkItemAgenticExecutor(llm_client=llm).run(
            agent_id=AGENT.id, instructions="Work the task.", task_text="Build it with the old tool.",
            runtime=_agentic_runtime(tool_registry=registry, permission_store=permissions),
            department="engineering", rank="ensign", max_iterations=3, tier="standard",
        )
        assert [tool["function"]["name"] for tool in llm.requests[0].tools] == [TOOL_ID]
        assert "Flagged ship.md#Old Tool." in llm.requests[1].prompt and "The order stands." in llm.requests[1].prompt
        assert "It is posted under Improvement Proposals." in llm.requests[1].prompt

        channel = await ward_room.get_channel_by_name("Improvement Proposals")
        assert channel is not None
        [thread] = await ward_room.list_threads(channel.id)
        assert thread.title == "[Proposal] Look again at ship.md#Old Tool"
        assert WHY in thread.body and "Owner: @LaForge" in thread.body

        listed = await _typed(reviews, "review")
        assert f"- flagged: ship.md#Old Tool (owner engineering_officer): builder says: {WHY}" in listed
        assert "Flags settled: 0" in await _typed(reviews, "settle ship.md#Keep Watch")
        assert _found(reviews) == [("flagged", "ship.md#Old Tool")]
        assert "Flags settled: 1" in await _typed(reviews, "settle ship.md#Old Tool")
        assert reviews.findings() == []
    finally:
        await permissions.stop()
        await ward_room.stop()


def _tool(reviews: OrderReviews, router: Any = None) -> FlagOrderTool:
    return FlagOrderTool(reviews=reviews, agents=AGENTS, callsigns=CALLSIGNS, router=router)


async def test_a_flag_stays_on_the_list_when_the_post_is_refused(tmp_path: Path) -> None:
    reviews = _reviews(tmp_path, _orders(tmp_path), _store(tmp_path))
    context = {"agent_id": AGENT.id, "permission": "write"}
    answers = [{"success": False, "error": "Proposal already filed"}, RuntimeError("down")]
    router = SimpleNamespace(handle_propose_improvement=AsyncMock(side_effect=answers))
    for tool in (_tool(reviews, router), _tool(reviews, router), _tool(reviews)):
        result = await tool.invoke({"order": "Old Tool", "why": WHY}, context)
        assert result.error is None and "It was not posted to the Ward Room" in result.output
        assert _found(reviews) == [("flagged", "ship.md#Old Tool")]  # one flag, however often it is sent


@pytest.mark.parametrize(("change", "named"), [
    pytest.param({}, True, id="in-force"),
    pytest.param({"target_agent_type": "*", "target_department": "engineering"}, True, id="for-her-department"),
    pytest.param({"status": DirectiveStatus.PENDING_APPROVAL}, False, id="pending"),
    pytest.param({"expires_at": NOW - 1}, False, id="lapsed"),
    pytest.param({"target_agent_type": "surgeon"}, False, id="for-another-agent"),
    pytest.param({"target_department": "medical"}, False, id="for-another-department"),
])
def test_only_a_directive_in_force_for_the_agent_can_be_named(tmp_path: Path, change: dict[str, Any], named: bool) -> None:
    store = _store(tmp_path)
    directive = replace(_directive(store), **change)
    store.add(directive)
    matches = _reviews(tmp_path, _orders(tmp_path), store).match("report  EVERY hour", "builder")
    assert matches == ([(f"directive:{directive.id[:8]}", "captain")] if named else [])


@pytest.mark.parametrize(("params", "permission", "error"), [
    pytest.param({"order": "No Such Order", "why": WHY}, "write", tool_module.UNKNOWN_ORDER, id="unknown"),
    pytest.param(
        {"order": "Keep Watch", "why": WHY}, "write",
        tool_module.SHARED_NAME + "builder.md#Keep Watch; ship.md#Keep Watch", id="shared",
    ),
    pytest.param({"order": " ", "why": WHY}, "write", tool_module.INVALID_ORDER, id="no-order"),
    pytest.param({"order": "Old Tool", "why": "gone"}, "write", tool_module.INVALID_WHY, id="short"),
    pytest.param({"order": "Old Tool", "why": WHY, "revoke": True}, "write", tool_module.UNKNOWN_PARAMETER, id="extra"),
    pytest.param(["Old Tool", WHY], "write", tool_module.UNKNOWN_PARAMETER, id="no-object"),
    pytest.param({"order": "Old Tool", "why": WHY}, "read", tool_module.NO_WRITE, id="read-only"),
])
async def test_a_flag_that_is_refused_stores_nothing(
    tmp_path: Path, params: Any, permission: str, error: str,
) -> None:
    store = _store(tmp_path)
    _directive(store, "Rest on Sunday.", expires_at=1.0)  # lapsed, and still marked active
    before = _held(store)
    result = await _tool(_reviews(tmp_path, _orders(tmp_path), store)).invoke(
        params, {"agent_id": AGENT.id, "permission": permission},
    )
    assert result.error == error
    assert store.open_flags() == [] and _held(store) == before


def test_the_tool_is_gated_withheld_in_plan_mode_and_critical(tmp_path: Path) -> None:
    assert TOOL_ID == "flag_order" and TOOL_ID in _GATED_TOOL_IDS and TOOL_ID not in PLAN_MODE_TOOL_IDS
    assert tool_tier(TOOL_ID, reads_confined=True) == TIER_CRITICAL
    tool = _tool(_reviews(tmp_path, _orders(tmp_path), _store(tmp_path)))
    texts = [tool.description, tool_module.UNKNOWN_ORDER, tool_module.SHARED_NAME, tool_module.NO_WRITE]
    assert [text for text in texts if _CAPABILITY_GAP_RE.search(text)] == []
    registry = ToolRegistry()
    given: dict[str, Any] = {"reviews": MagicMock(), "agents": AGENTS, "callsigns": CALLSIGNS, "router": None}
    assert register_flag_order_tool(registry, **given) and not register_flag_order_tool(registry, **given)
    assert not register_flag_order_tool(None, **given)


# --- the API and the issuers ---------------------------------------------------------------------------------------


def _client(reviews: OrderReviews) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    runtime = SimpleNamespace(order_reviews=reviews, directive_store=reviews.store)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_the_route_lists_and_the_patch_gives_a_reason(tmp_path: Path) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    async with _client(_reviews(tmp_path, _orders(tmp_path), store)) as client:
        listed = (await client.get("/api/crew/orders/review")).json()
        assert listed["count"] == 1
        assert (listed["orders"][0]["order"], listed["orders"][0]["kind"]) == (f"directive:{directive.id[:8]}", "missing")
        patched = await client.patch(
            f"/api/crew/directives/{directive.id}", json={"reason": "The dock is busy.", "review": "permanent"},
        )
        assert patched.status_code == 200
        assert (patched.json()["reason"], patched.json()["content"]) == ("The dock is busy.", "Report every hour.")
        body = {"content": "Report daily.", "reason": "The dock is quiet.", "review": "permanent"}
        both = (await client.patch(f"/api/crew/directives/{directive.id[:8]}", json=body)).json()
        assert {name: both[name] for name in body} == body and both["id"] == directive.id
        assert (await client.get("/api/crew/orders/review")).json() == {"orders": [], "count": 0}


@pytest.mark.parametrize("body", [{"reason": "The dock is busy."}, {"reason": "The dock is busy.", "review": "someday"}])
async def test_a_patch_needs_both_parts_of_a_reason(tmp_path: Path, body: dict[str, Any]) -> None:
    store = _store(tmp_path)
    directive = _directive(store)
    async with _client(_reviews(tmp_path, _orders(tmp_path), store)) as client:
        assert (await client.patch(f"/api/crew/directives/{directive.id}", json=body)).status_code == 400
    kept = store.get(directive.id)
    assert kept is not None and kept.reason == ""


def test_the_counselors_guidance_says_why(tmp_path: Path) -> None:
    store = _store(tmp_path)
    counselor = SimpleNamespace(_directive_store=store, MAX_ACTIVE_DIRECTIVES_PER_AGENT=3)
    assert CounselorAgent._issue_guidance_directive(counselor, "builder", "Rest first.") is True  # type: ignore[arg-type]
    [directive] = store.all_directives()
    assert directive.issued_by == "counselor" and "Counselor" in directive.reason and directive.expires_at is not None


# --- the vessel ----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("rollback", [pytest.param(False, id="stop"), pytest.param(True, id="failed-start")])
async def test_a_stop_lets_the_reviews_go_before_their_store(tmp_path: Path, caplog: Any, rollback: bool) -> None:
    store = _store(tmp_path)
    reviews = _reviews(tmp_path, _orders(tmp_path), store)
    runtime: Any = BareRuntime(tmp_path / "data", config=_no_waits(), started=not rollback)
    runtime.directive_store = store
    runtime.order_reviews, runtime.order_reviews_listener = reviews, reviews.on_event
    runtime._event_listeners = [(runtime.order_reviews_listener, None), (print, None)]
    flags_at_removal: list[Any] = []

    def _remove(listener: Any) -> None:
        flags_at_removal.append(store.open_flags())  # raises once the store is gone
        ProbOSRuntime.remove_event_listener(runtime, listener)

    runtime.remove_event_listener = _remove
    await shutdown(runtime, reason="test", rollback=rollback)
    assert flags_at_removal == [[]]
    assert runtime._event_listeners == [(print, None)]
    assert (runtime.order_reviews, runtime.order_reviews_listener) == (None, None)
    with pytest.raises(sqlite3.ProgrammingError):
        store.open_flags()
    with caplog.at_level(logging.WARNING, logger="probos.order_reviews"):
        await reviews.on_event(FULL)  # what a NATS subscription that is still there would call
    assert [record for record in caplog.records if record.name == "probos.order_reviews"] == []


async def test_a_started_vessel_shows_the_first_broken_premise(tmp_path: Path) -> None:
    rt = ProbOSRuntime(config=SystemConfig(), data_dir=tmp_path)
    try:
        await rt.start()
        reviews = rt.order_reviews
        assert reviews is not None and rt.tool_registry.get(TOOL_ID) is not None
        broken = [finding.key for finding in reviews.findings() if finding.kind == "premise"]
        # Real, on the day this was written: these orders speak to an agent type that the ship does not have.
        assert broken == ["emergent_detector.md#Your Personality", "emergent_detector.md#Your Standards"]
        answer = await _handle_slash_command("/orders review", rt)
        assert "- premise: emergent_detector.md#Your Standards" in answer["response"]
        listening = [kinds for listener, kinds in rt._event_listeners if listener is rt.order_reviews_listener]
        assert listening == [frozenset({"dream_complete"})]
    finally:
        await rt.stop()
    assert (rt.order_reviews, rt.order_reviews_listener) == (None, None)
    assert [listener for listener, _kinds in rt._event_listeners if listener == reviews.on_event] == []
