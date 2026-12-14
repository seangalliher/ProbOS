"""BF-1061 (#2146): the Captain's capability switch stores the decision it shows.

Contract: prompts/bf-1061-capability-switch-tool-off-skill-on.md (D1-D7).
T1-T18 and T21 drive ``POST /api/agent/{id}/capabilities/set`` through
``create_app`` over the real ``ToolRegistry``, ``ToolPermissionStore``,
``CognitiveSkillCatalog`` and ``SkillGrantStore`` and assert the effective
outcome (``resolve_permission``, ``effective_entries_for_agent``) before the
stored rows. The stores are DB-less there, as in
``test_ad983b_capability_enablement``. T19, T20 and T23 call the route
function over on-disk stores and reopen them; T22 drives the helper on disk.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from probos.api_models import SetCapability
from probos.cognitive.skill_catalog import CognitiveSkillCatalog
from probos.cognitive.skill_grants import SkillGrantStore
from probos.config import AuthConfig
from probos.events import EventType
from probos.routers.agents import set_agent_capability
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolRegistry

_AGENT = "sci-1"
_URL = f"/api/agent/{_AGENT}/capabilities/set"
_RESPONSE_KEYS = {"agent_id", "kind", "id", "enabled", "grant_id"}

_SCIENCE_SKILL = """\
---
name: science-skill
description: A science department skill.
metadata:
  probos-department: science
  probos-min-rank: ensign
  probos-intents: "do_science"
---
# Science Skill
Body.
"""

_ENG_SKILL = """\
---
name: eng-skill
description: An engineering department skill.
metadata:
  probos-department: engineering
  probos-min-rank: ensign
  probos-intents: "do_engineering"
---
# Eng Skill
Body.
"""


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
        return "BF-1061 probe tool"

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


def _tool_registry(store: ToolPermissionStore) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(_StubTool("open_tool"))  # no matrix: READ for every rank
    registry.register(_StubTool("write_tool"), default_permissions={"ensign": "write"})
    registry.register(_StubTool("locked_tool"), default_permissions={"ensign": "none"})
    registry.set_permission_store(store)
    return registry


def _write_skills(root: Path) -> None:
    sci = root / "science-skill"
    sci.mkdir(parents=True)
    (sci / "SKILL.md").write_text(_SCIENCE_SKILL, encoding="utf-8")
    eng = root / "eng-skill"
    eng.mkdir(parents=True)
    (eng / "SKILL.md").write_text(_ENG_SKILL, encoding="utf-8")


def _rig(tmp_path: Path) -> Any:
    """A runtime holding the real registry, stores and catalog (DB-less stores)."""
    skills_dir = tmp_path / "skills"
    _write_skills(skills_dir)

    async def _setup() -> tuple[CognitiveSkillCatalog, SkillGrantStore, ToolPermissionStore]:
        catalog = CognitiveSkillCatalog(skills_dir=skills_dir, db_path=None)
        await catalog.start()
        skill_store = SkillGrantStore(db_path="")
        await skill_store.start()
        catalog.set_grant_store(skill_store)
        tool_store = ToolPermissionStore(db_path="")
        await tool_store.start()
        return catalog, skill_store, tool_store

    catalog, skill_store, tool_store = asyncio.run(_setup())
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist", pool="science")
    runtime = MagicMock()
    runtime.registry = MagicMock()
    runtime.registry.get = MagicMock(return_value=agent)
    runtime.tool_permission_store = tool_store
    runtime.tool_registry = _tool_registry(tool_store)
    runtime.cognitive_skill_catalog = catalog
    runtime.skill_grant_store = skill_store
    runtime.ontology = None
    runtime.trust_network = None
    runtime.emit_event = MagicMock()
    cfg = MagicMock()
    cfg.auth = AuthConfig()
    runtime.config = cfg
    return runtime


def _route_runtime(**services: Any) -> Any:
    """Only the attributes ``set_agent_capability`` reads, without a MagicMock (T19, T20, T23)."""
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist")
    return SimpleNamespace(
        registry=SimpleNamespace(get=lambda agent_id: agent if agent_id == _AGENT else None),
        emit_event=lambda *args, **kwargs: None,
        **services,
    )


def _client(runtime: Any, *, raise_server_exceptions: bool = True) -> TestClient:
    from probos.api import create_app

    return TestClient(create_app(runtime), raise_server_exceptions=raise_server_exceptions)


def _set(client: TestClient, kind: str, item: str, enabled: bool) -> dict[str, Any]:
    resp = client.post(_URL, json={"kind": kind, "id": item, "enabled": enabled})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == _RESPONSE_KEYS
    assert type(body["grant_id"]) is str
    assert body["enabled"] is enabled
    return body


def _seed_tool(
    runtime: Any,
    tool_id: str,
    permission: ToolPermission,
    *,
    restriction: bool,
    reason: str = "seeded",
    expires_at: float | None = None,
) -> Any:
    return asyncio.run(runtime.tool_permission_store.issue_grant(
        _AGENT, tool_id, permission,
        is_restriction=restriction, reason=reason, issued_by="captain",
        expires_at=expires_at,
    ))


def _seed_skill(runtime: Any, skill: str, *, restriction: bool) -> Any:
    return asyncio.run(runtime.skill_grant_store.issue_grant(
        _AGENT, skill, is_restriction=restriction, reason="seeded", issued_by="captain",
    ))


def _tool(runtime: Any, tool_id: str) -> ToolPermission:
    return runtime.tool_registry.resolve_permission(_AGENT, tool_id)


def _tool_rows(runtime: Any, tool_id: str) -> list[Any]:
    return runtime.tool_permission_store.get_active_grants_sync(_AGENT, tool_id)


def _skills(runtime: Any) -> set[str]:
    return {
        e.name for e in runtime.cognitive_skill_catalog.effective_entries_for_agent(
            _AGENT, department="science", min_rank="ensign",
        )
    }


def _skill_rows(runtime: Any, skill: str) -> list[Any]:
    return runtime.skill_grant_store.get_active_grants_sync(_AGENT, skill)


# ===================== tool Off (D1) =======================================

def test_tool_off_removes_read_for_all_access(tmp_path: Path) -> None:
    """T1."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]


def test_tool_off_removes_matrix_write_access(tmp_path: Path) -> None:
    """T2."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "write_tool") == ToolPermission.WRITE
    _set(client, "tool", "write_tool", False)
    assert _tool(rt, "write_tool") == ToolPermission.NONE


def test_tool_off_revokes_every_earlier_row(tmp_path: Path) -> None:
    """T3: commission and certification grants and an old cap are all superseded."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False, reason="commission")
    _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=False, reason="certified")
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True, reason="old off")
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]
    # The readers of raw grant rows (offered tools, triage precedent) see no grant.
    assert [
        g for g in rt.tool_permission_store.get_active_grants_sync(_AGENT)
        if not g.is_restriction
    ] == []


# ===================== tool On (D2) ========================================

def test_tool_off_then_on_restores_read(tmp_path: Path) -> None:
    """T4."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _set(client, "tool", "open_tool", False)
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_keeps_a_write_grant_and_lifts_a_cap(tmp_path: Path) -> None:
    """T5: On lifts the cap, keeps the WRITE grant and writes its own READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    certified = _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=False)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True, reason="cap")
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.WRITE
    assert body["grant_id"] != certified.id
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (certified.id, False, ToolPermission.WRITE),
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_twice_leaves_one_read_grant_where_the_base_gives_none(tmp_path: Path) -> None:
    """T6: each On writes its own row and supersedes the earlier READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "locked_tool") == ToolPermission.NONE
    first = _set(client, "tool", "locked_tool", True)
    second = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    assert second["grant_id"] != first["grant_id"]
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (second["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_supersedes_an_observe_grant(tmp_path: Path) -> None:
    """T7: a grant below READ is superseded by the On's READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "locked_tool", ToolPermission.OBSERVE, restriction=False)
    assert _tool(rt, "locked_tool") == ToolPermission.OBSERVE
    body = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_supersedes_an_expiring_read_grant(tmp_path: Path) -> None:
    """T8: a timed READ grant is superseded by the On's standing READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(
        rt, "locked_tool", ToolPermission.READ, restriction=False,
        expires_at=time.time() + 3600.0,
    )
    body = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission, r.expires_at) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ, None),
    ]


def test_tool_on_lifts_a_write_cap_and_keeps_a_full_grant(tmp_path: Path) -> None:
    """T21: a restriction above READ is lifted too; a grant above READ is kept."""
    rt = _rig(tmp_path)
    client = _client(rt)
    full = _seed_tool(rt, "open_tool", ToolPermission.FULL, restriction=False, reason="certified")
    _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=True, reason="console cap")
    assert _tool(rt, "open_tool") == ToolPermission.WRITE
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.FULL
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (full.id, False, ToolPermission.FULL),
        (body["grant_id"], False, ToolPermission.READ),
    ]


# ===================== skills (D2, D3, D7) =================================

def test_skill_off_then_on_returns_a_default_skill_to_the_effective_set(tmp_path: Path) -> None:
    """T9: the issue's second defect, a department-default skill."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert "science-skill" in _skills(rt)
    off = _set(client, "skill", "science-skill", False)
    assert "science-skill" not in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (off["grant_id"], True),
    ]
    on = _set(client, "skill", "science-skill", True)
    assert "science-skill" in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (on["grant_id"], False),
    ]


def test_skill_on_off_on_for_a_skill_outside_the_defaults(tmp_path: Path) -> None:
    """T10."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert "eng-skill" not in _skills(rt)
    _set(client, "skill", "eng-skill", True)
    assert "eng-skill" in _skills(rt)
    off = _set(client, "skill", "eng-skill", False)
    assert "eng-skill" not in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "eng-skill")] == [
        (off["grant_id"], True),
    ]
    on = _set(client, "skill", "eng-skill", True)
    assert "eng-skill" in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "eng-skill")] == [
        (on["grant_id"], False),
    ]


# ===================== rows already stored (D4) ============================

def test_stored_read_restriction_shows_off_at_read_then_on_holds_one_grant(
    tmp_path: Path,
) -> None:
    """T11 (C1): an old Off reads as before; the next On supersedes it."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(
        rt, "open_tool", ToolPermission.READ, restriction=True,
        reason="Captain disabled capability",
    )
    assert _tool(rt, "open_tool") == ToolPermission.READ
    resp = client.get(f"/api/agent/{_AGENT}/capabilities")
    assert resp.status_code == 200, resp.text
    assert [
        (t["id"], t["granted"], t["source"], t["permission"]) for t in resp.json()["tools"]
    ] == [("open_tool", False, "restriction", "read")]
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_stored_read_restriction_then_off_removes_access(tmp_path: Path) -> None:
    """T12 (C1)."""
    rt = _rig(tmp_path)
    client = _client(rt)
    old = _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True)
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]
    assert old.id not in {r.id for r in rows}


def test_stored_stacked_tool_rows_collapse_on_the_next_off(tmp_path: Path) -> None:
    """T13 (C2): an old Off then On lists two rows; the next Off leaves one."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "write_tool", ToolPermission.READ, restriction=True)
    _seed_tool(rt, "write_tool", ToolPermission.READ, restriction=False)
    assert _tool(rt, "write_tool") == ToolPermission.READ
    before = client.get(f"/api/agent/{_AGENT}/capabilities").json()["tools"]
    assert sorted(
        (t["granted"], t["permission"]) for t in before if t["id"] == "write_tool"
    ) == [(False, "read"), (True, "read")]
    _set(client, "tool", "write_tool", False)
    assert _tool(rt, "write_tool") == ToolPermission.NONE
    after = client.get(f"/api/agent/{_AGENT}/capabilities").json()["tools"]
    assert [
        (t["granted"], t["source"], t["permission"]) for t in after if t["id"] == "write_tool"
    ] == [(False, "restriction", "none")]


def test_stored_stacked_skill_rows_on_returns_the_skill_to_the_effective_set(
    tmp_path: Path,
) -> None:
    """T14 (C3): an old Off then On left the skill out; the next On writes one grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_skill(rt, "science-skill", restriction=True)
    old_grant = _seed_skill(rt, "science-skill", restriction=False)
    assert "science-skill" not in _skills(rt)
    before = client.get(f"/api/agent/{_AGENT}/capabilities").json()["skills"]
    assert [
        (s["granted"], s["source"]) for s in before if s["id"] == "science-skill"
    ] == [(False, "restriction")]
    body = _set(client, "skill", "science-skill", True)
    assert "science-skill" in _skills(rt)
    assert body["grant_id"] != old_grant.id
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (body["grant_id"], False),
    ]
    after = client.get(f"/api/agent/{_AGENT}/capabilities").json()["skills"]
    assert [
        (s["granted"], s["source"]) for s in after if s["id"] == "science-skill"
    ] == [(True, "grant")]


# ===================== the live event (D5) =================================

def test_live_event_names_the_decision_row_and_the_revoked_rows(tmp_path: Path) -> None:
    """T15: the payload of the live (not persisted) event."""
    rt = _rig(tmp_path)
    client = _client(rt)
    seeded = _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False)
    off = _set(client, "tool", "open_tool", False)
    on = _set(client, "tool", "open_tool", True)
    payloads = [
        c.args[1] for c in rt.emit_event.call_args_list
        if c.args and c.args[0] == EventType.CAPABILITY_ACCESS_RESOLVED
    ]
    assert [p["resolution"] for p in payloads] == ["captain_restricted", "captain_granted"]
    assert payloads[0]["grant_id"] == off["grant_id"]
    assert payloads[0]["revoked_grant_ids"] == [seeded.id]
    assert payloads[1]["grant_id"] == on["grant_id"]
    assert payloads[1]["revoked_grant_ids"] == [off["grant_id"]]


# ===================== write order (D3) ====================================

def test_tool_off_writes_the_restriction_before_revoking(tmp_path: Path) -> None:
    """T16: a failed revoke answers 500 and leaves the tool off."""
    rt = _rig(tmp_path)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False)

    async def _failing_revoke(grant_id: str) -> bool:
        raise RuntimeError("BF-1061 probe: revoke failed")

    rt.tool_permission_store.revoke_grant = _failing_revoke
    client = _client(rt, raise_server_exceptions=False)
    resp = client.post(_URL, json={"kind": "tool", "id": "open_tool", "enabled": False})
    assert resp.status_code == 500
    assert _tool(rt, "open_tool") == ToolPermission.NONE


def test_skill_off_writes_the_restriction_before_revoking(tmp_path: Path) -> None:
    """T17: a failed revoke answers 500 and leaves the skill off."""
    rt = _rig(tmp_path)
    _seed_skill(rt, "eng-skill", restriction=False)
    assert "eng-skill" in _skills(rt)

    async def _failing_revoke(grant_id: str) -> bool:
        raise RuntimeError("BF-1061 probe: revoke failed")

    rt.skill_grant_store.revoke_grant = _failing_revoke
    client = _client(rt, raise_server_exceptions=False)
    resp = client.post(_URL, json={"kind": "skill", "id": "eng-skill", "enabled": False})
    assert resp.status_code == 500
    assert "eng-skill" not in _skills(rt)


# ===================== guard ===============================================

def test_unknown_tool_is_404_and_writes_nothing(tmp_path: Path) -> None:
    """T18."""
    rt = _rig(tmp_path)
    client = _client(rt)
    resp = client.post(_URL, json={"kind": "tool", "id": "ghost_tool", "enabled": False})
    assert resp.status_code == 404
    assert rt.tool_permission_store.get_active_grants_sync(_AGENT) == []


# ===================== on disk: the durable record (D5) ====================

async def test_tool_off_holds_after_a_restart(tmp_path: Path) -> None:
    """T19: the Off and the revocation are on disk, not only in the cache."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="commission")
    runtime = _route_runtime(tool_permission_store=store, tool_registry=_tool_registry(store))
    out = await set_agent_capability(
        _AGENT, SetCapability(kind="tool", id="open_tool", enabled=False), runtime,
    )
    await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        registry = _tool_registry(reopened)
        assert registry.resolve_permission(_AGENT, "open_tool") == ToolPermission.NONE
        rows = reopened.get_active_grants_sync(_AGENT, "open_tool")
        assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
            (out["grant_id"], True, ToolPermission.NONE),
        ]
    finally:
        await reopened.stop()


async def test_tool_on_writes_a_reasoned_row_that_survives_a_restart(tmp_path: Path) -> None:
    """T20 (F1): the On's own row carries the Captain's reason; the stacked rows are revoked on disk."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    old_off = await store.issue_grant(
        _AGENT, "open_tool", ToolPermission.READ, is_restriction=True,
        reason="Captain disabled capability", issued_by="captain",
    )
    old_on = await store.issue_grant(
        _AGENT, "open_tool", ToolPermission.READ,
        reason="Captain enabled capability", issued_by="captain",
    )
    runtime = _route_runtime(tool_permission_store=store, tool_registry=_tool_registry(store))
    out = await set_agent_capability(
        _AGENT,
        SetCapability(kind="tool", id="open_tool", enabled=True, reason="BF-1061 restore"),
        runtime,
    )
    await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _tool_registry(reopened).resolve_permission(_AGENT, "open_tool") == ToolPermission.READ
        rows = {g.id: g for g in await reopened.list_grants(active_only=False)}
        assert set(rows) == {old_off.id, old_on.id, out["grant_id"]}
        decision = rows[out["grant_id"]]
        assert (
            decision.is_restriction, decision.permission, decision.reason,
            decision.issued_by, decision.revoked,
        ) == (False, ToolPermission.READ, "BF-1061 restore", "captain", False)
        for old in (old_off, old_on):
            assert (rows[old.id].revoked, rows[old.id].reason) == (True, old.reason)
            assert rows[old.id].revoked_at is not None
    finally:
        await reopened.stop()


async def test_revoke_superseded_skips_a_row_already_revoked_on_disk(tmp_path: Path) -> None:
    """T22 (F4): with an on-disk store, a row revoked first is not reported; a live row is."""
    from probos.routers.agents import _revoke_superseded

    store = ToolPermissionStore(db_path=str(tmp_path / "tool_access.db"))
    await store.start()
    try:
        gone = await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="first")
        live = await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="second")
        assert await store.revoke_grant(gone.id) is True
        assert await _revoke_superseded(store, [gone, live]) == [live.id]
        assert store.get_active_grants_sync(_AGENT, "open_tool") == []
    finally:
        await store.stop()


async def test_skill_on_writes_a_reasoned_row_that_survives_a_restart(tmp_path: Path) -> None:
    """T23 (F1): the skill On's own row carries the reason; the stacked rows are revoked on disk."""
    db = str(tmp_path / "skill_grants.db")
    store = SkillGrantStore(db_path=db)
    await store.start()
    old_off = await store.issue_grant(
        _AGENT, "science-skill", is_restriction=True,
        reason="Captain disabled capability", issued_by="captain",
    )
    old_on = await store.issue_grant(
        _AGENT, "science-skill", reason="Captain enabled capability", issued_by="captain",
    )
    out = await set_agent_capability(
        _AGENT,
        SetCapability(kind="skill", id="science-skill", enabled=True, reason="BF-1061 restore"),
        _route_runtime(skill_grant_store=store),
    )
    await store.stop()

    reopened = SkillGrantStore(db_path=db)
    await reopened.start()
    try:
        active = reopened.get_active_grants_sync(_AGENT, "science-skill")
        assert [(g.id, g.is_restriction, g.reason) for g in active] == [
            (out["grant_id"], False, "BF-1061 restore"),
        ]
        rows = {g.id: g for g in await reopened.list_grants(active_only=False)}
        assert set(rows) == {old_off.id, old_on.id, out["grant_id"]}
        for old in (old_off, old_on):
            assert (rows[old.id].revoked, rows[old.id].reason) == (True, old.reason)
    finally:
        await reopened.stop()
