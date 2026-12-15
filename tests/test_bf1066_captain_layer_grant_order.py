"""BF-1066 (#2143, G1): the Captain layer applies active tool grant rows in issue order.

Contract: prompts/bf-1066-captain-layer-grant-order.md. ``ToolPermissionStore``
returns active rows by ``issued_at``, ties in write order, in the running
process (``get_active_grants_sync``) and after a reopen (``_load_cache``), and
``ToolRegistry.resolve_permission`` applies them in that order, so the latest
Captain act decides the same way before and after a restart.

T1 drives the Personnel route over an on-disk store whose revoke fails. T2-T6
drive the store and the registry directly, with the store module's clock (and,
for ties, its id source) replaced, as ``tests/test_ad1241_mcp_offer_budget.py``
replaces the clock.
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import probos.tools.permissions as permissions_module
from probos.api_models import SetCapability
from probos.routers.agents import set_agent_capability
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolRegistry

_AGENT = "sci-1"
_TOOL = "open_tool"


class _StubTool:
    """A minimal ``Tool``: the route and the registry read only its metadata."""

    def __init__(self, tool_id: str) -> None:
        self._tool_id = tool_id

    @property
    def tool_id(self) -> str:
        return self._tool_id

    @property
    def name(self) -> str:
        return self._tool_id

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return "BF-1066 probe tool"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string"}

    async def invoke(
        self, params: dict[str, Any], context: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(output="unused")


def _registry(store: ToolPermissionStore) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(_StubTool(_TOOL))  # no matrix: READ for every rank
    registry.set_permission_store(store)
    return registry


def _level(store: ToolPermissionStore) -> ToolPermission:
    return _registry(store).resolve_permission(_AGENT, _TOOL)


def _ids(rows: list[Any]) -> list[str]:
    return [r.id for r in rows]


class _Clock:
    """Stands in for the ``time`` module inside ``probos.tools.permissions``."""

    def __init__(self, now: float) -> None:
        self.now = now

    def time(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> _Clock:
    fake = _Clock(1_000.0)
    monkeypatch.setattr(permissions_module, "time", fake)
    return fake


def _fixed_ids(monkeypatch: pytest.MonkeyPatch, *values: str) -> None:
    supply: Iterator[str] = iter(values)
    monkeypatch.setattr(
        permissions_module, "uuid", SimpleNamespace(uuid4=lambda: next(supply)),
    )


def _route_runtime(store: ToolPermissionStore) -> Any:
    """Only the attributes ``set_agent_capability`` reads for a tool switch."""
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist")
    return SimpleNamespace(
        registry=SimpleNamespace(get=lambda agent_id: agent if agent_id == _AGENT else None),
        emit_event=lambda *args, **kwargs: None,
        tool_permission_store=store,
        tool_registry=_registry(store),
    )


# ===================== G1 (a): the regression case =========================

async def test_off_with_a_failed_revoke_over_an_earlier_timed_write_grant_reads_none_after_a_reopen(
    tmp_path: Path,
) -> None:
    """T1: #2143 G1's regression case, through the route and a real reopen."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE,
            reason="certified", issued_by="captain", expires_at=time.time() + 3600.0,
        )
        assert _level(store) == ToolPermission.WRITE

        async def _failing_revoke(grant_id: str) -> bool:
            raise RuntimeError("BF-1066 probe: revoke failed")

        store.revoke_grant = _failing_revoke  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="revoke failed"):
            await set_agent_capability(
                _AGENT, SetCapability(kind="tool", id=_TOOL, enabled=False),
                _route_runtime(store),
            )
        assert _level(store) == ToolPermission.NONE
        rows = store.get_active_grants_sync(_AGENT, _TOOL)
        assert [(r.id == certified.id, r.is_restriction, r.permission) for r in rows] == [
            (True, False, ToolPermission.WRITE),
            (False, True, ToolPermission.NONE),
        ]
        off_id = rows[1].id
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off_id]
    finally:
        await reopened.stop()


# ===================== issue order in the running process ==================

_ROWS: dict[str, tuple[float, ToolPermission, bool]] = {
    "a": (1_000.0, ToolPermission.WRITE, False),  # a certification grant
    "b": (2_000.0, ToolPermission.NONE, True),    # a Personnel Off
    "c": (3_000.0, ToolPermission.READ, False),   # a later grant (a triage approval)
}


@pytest.mark.parametrize(
    "write_order", ["".join(p) for p in itertools.permutations("abc")],
)
async def test_every_write_order_of_the_same_rows_reads_the_same_level(
    clock: _Clock, write_order: str,
) -> None:
    """T2: issue order a, b, c gives WRITE, then NONE, then READ, whatever the write order."""
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        issued: dict[str, Any] = {}
        for key in write_order:
            stamp, permission, restriction = _ROWS[key]
            clock.now = stamp
            issued[key] = await store.issue_grant(
                _AGENT, _TOOL, permission, is_restriction=restriction, reason=key,
            )
        clock.now = 4_000.0
        assert _level(store) == ToolPermission.READ
        expected = [issued[key].id for key in "abc"]
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == expected
        assert _ids(store.get_active_grants_sync(_AGENT)) == expected
    finally:
        await store.stop()


# ===================== ties: write order, not id order =====================

async def test_rows_stamped_in_one_tick_reload_in_write_order(
    tmp_path: Path, clock: _Clock, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3: equal stamps reload in write order (rowid), not in id order or plan order."""
    _fixed_ids(monkeypatch, "b-certified", "a-off")
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE,
            reason="certified", expires_at=clock.now + 3600.0,
        )
        off = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        assert certified.issued_at == off.issued_at
        assert _level(store) == ToolPermission.NONE
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == ["b-certified", "a-off"]
    finally:
        await reopened.stop()


async def test_rows_stamped_in_one_tick_keep_write_order_in_process(
    clock: _Clock, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T4: equal stamps keep write order in the running process (a stable sort)."""
    _fixed_ids(monkeypatch, "b-certified", "a-off")
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        await store.issue_grant(_AGENT, _TOOL, ToolPermission.WRITE, reason="certified")
        await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        assert _level(store) == ToolPermission.NONE
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == ["b-certified", "a-off"]
    finally:
        await store.stop()


# ===================== the two paths agree =================================

async def test_a_clock_step_back_reads_by_stamp_in_process_and_after_a_reopen(
    tmp_path: Path, clock: _Clock,
) -> None:
    """T5: a row written later with an older stamp is applied first, on both paths."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    try:
        clock.now = 2_000.0
        off = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="off",
        )
        clock.now = 1_000.0  # the wall clock stepped back
        certified = await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.WRITE, reason="certified",
        )
        assert _level(store) == ToolPermission.NONE
        assert _ids(store.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off.id]
    finally:
        await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _level(reopened) == ToolPermission.NONE
        assert _ids(reopened.get_active_grants_sync(_AGENT, _TOOL)) == [certified.id, off.id]
    finally:
        await reopened.stop()
    # With no database, list_grants returns the cache as _load_cache built it.
    assert _ids(await reopened.list_grants()) == [certified.id, off.id]


# ===================== D1: the latest act decides ==========================

async def test_a_later_grant_lifts_an_earlier_off(clock: _Clock) -> None:
    """T6: a grant written after an Off lifts it (issue order, not 'a restriction wins')."""
    store = ToolPermissionStore(db_path="")
    await store.start()
    try:
        clock.now = 1_000.0
        await store.issue_grant(
            _AGENT, _TOOL, ToolPermission.NONE, is_restriction=True, reason="personnel off",
        )
        clock.now = 2_000.0
        await store.issue_grant(_AGENT, _TOOL, ToolPermission.READ, reason="triage approval")
        assert _level(store) == ToolPermission.READ
    finally:
        await store.stop()
