"""BF-1062 slice 1 (#2150): ``use_skill`` follows the Captain's per-agent skill switch.

The switch runs through the real route (``POST /api/agent/{id}/capabilities/set``,
the AD-983b rig) over a real ``SkillGrantStore``. The skill is then asked for
through a real ``ToolExecutor`` over a real ``ToolRegistry`` holding
``UseSkillTool`` and a real on-disk ``CognitiveSkillCatalog`` (the AD-1068
skill writer), so ``agent_id`` reaches the tool from the registry as on the loop
path. Each test asserts what ``use_skill`` returns first, then the stored rows.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from probos.tools.executor import ToolExecutor
from probos.tools.protocol import ToolResult
from probos.tools.registry import ToolRegistry
from probos.tools.use_skill_tool import UseSkillTool
from tests.test_ad983b_capability_enablement import _api_runtime
from tests.test_ad1068_use_skill_tool import _write_skill

_SCIENCE = {"department": "science", "rank": "ensign"}
_MEDICAL = {"department": "medical", "rank": "ensign"}


def _rig(
    tmp_path: Path, *extra: tuple[str, str | None, str | None],
) -> tuple[Any, TestClient, ToolExecutor]:
    """AD-983b's runtime (science-skill, eng-skill, real stores) plus extra skills.

    Extra skills are written first into the same skills folder; AD-983b's writer
    then adds its two skills and the catalog scans all of them.
    """
    from probos.api import create_app

    for name, department, min_rank in extra:
        _write_skill(tmp_path / "skills", name, department=department, min_rank=min_rank)
    runtime, _agent = _api_runtime(tmp_path)
    registry = ToolRegistry()
    registry.register(
        UseSkillTool(runtime=runtime), provider="AD-1068", tags=["use_skill", "skills"],
    )
    return runtime, TestClient(create_app(runtime)), ToolExecutor(registry=registry)


def _switch(client: TestClient, agent: str, skill: str, enabled: bool, reason: str) -> None:
    resp = client.post(
        f"/api/agent/{agent}/capabilities/set",
        json={"kind": "skill", "id": skill, "enabled": enabled, "reason": reason},
    )
    assert resp.status_code == 200, resp.text


def _use(executor: ToolExecutor, agent: str, name: str, ctx: dict[str, str]) -> dict[str, Any]:
    result: ToolResult = asyncio.run(
        executor.invoke(agent, "use_skill", {"name": name}, context=dict(ctx)),
    )
    assert result.error is None, result.error
    return result.output


def _rows(runtime: Any, agent: str) -> list[tuple[str, bool, str]]:
    return sorted(
        (g.skill_name, g.is_restriction, g.reason)
        for g in runtime.skill_grant_store.get_active_grants_sync(agent)
    )


def test_off_refuses_a_department_default_and_drops_it_from_available(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path, ("ship-wide", None, None))
    _switch(client, "sci-1", "science-skill", False, "off for this agent")

    out = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert out["found"] is False
    assert out["available"] == ["ship-wide"]
    assert _use(executor, "sci-1", "ship-wide", _SCIENCE)["found"] is True
    assert _rows(runtime, "sci-1") == [("science-skill", True, "off for this agent")]


def test_on_after_off_serves_a_skill_outside_the_department_again(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "first on")
    _switch(client, "sci-1", "eng-skill", False, "off")
    assert _use(executor, "sci-1", "eng-skill", _SCIENCE)["found"] is False
    _switch(client, "sci-1", "eng-skill", True, "on again")

    out = _use(executor, "sci-1", "eng-skill", _SCIENCE)
    assert out["found"] is True
    assert out["name"] == "eng-skill"
    assert "Eng Skill" in out["instructions"]
    assert _use(executor, "sci-1", "nope", _SCIENCE)["available"] == ["eng-skill", "science-skill"]
    assert _rows(runtime, "sci-1") == [("eng-skill", False, "on again")]


def test_an_agent_without_rows_is_answered_as_before_while_its_peer_is_switched_off(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path, ("ship-wide", None, None))
    _switch(client, "sci-1", "science-skill", False, "peer off")
    direct = UseSkillTool(runtime=runtime)

    # sci-2 holds no rows: its answer equals the unattributed (AD-1068) answer.
    for name in ("science-skill", "eng-skill", "nope", ""):
        unattributed = asyncio.run(direct.invoke({"name": name}, dict(_SCIENCE))).output
        assert _use(executor, "sci-2", name, _SCIENCE) == unattributed
    assert _use(executor, "sci-2", "science-skill", _SCIENCE)["found"] is True
    assert _use(executor, "sci-1", "science-skill", _SCIENCE)["found"] is False
    assert _rows(runtime, "sci-2") == []
    assert _rows(runtime, "sci-1") == [("science-skill", True, "peer off")]


def test_an_empty_default_set_still_falls_back_to_the_catalog_minus_the_restriction(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "med-1", "eng-skill", False, "not for medical")

    out = _use(executor, "med-1", "eng-skill", _MEDICAL)
    assert out["found"] is False
    assert out["available"] == ["science-skill"]
    assert _use(executor, "med-1", "science-skill", _MEDICAL)["found"] is True
    assert _rows(runtime, "med-1") == [("eng-skill", True, "not for medical")]


def test_a_rank_default_switched_off_is_refused(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path, ("lt-skill", "science", "lieutenant"))
    lieutenant = {"department": "science", "rank": "lieutenant"}
    assert _use(executor, "sci-1", "lt-skill", lieutenant)["found"] is True
    _switch(client, "sci-1", "lt-skill", False, "rank skill off")

    out = _use(executor, "sci-1", "lt-skill", lieutenant)
    assert out["found"] is False
    assert out["available"] == ["science-skill"]
    assert _rows(runtime, "sci-1") == [("lt-skill", True, "rank skill off")]


def test_a_skill_granted_outside_the_department_is_served_to_that_agent_only(
    tmp_path: Path,
) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "eng-skill", True, "cross-train")

    assert _use(executor, "sci-1", "eng-skill", _SCIENCE)["found"] is True
    peer = _use(executor, "sci-2", "eng-skill", _SCIENCE)
    assert peer["found"] is False
    assert peer["available"] == ["science-skill"]
    assert _rows(runtime, "sci-1") == [("eng-skill", False, "cross-train")]
    assert _rows(runtime, "sci-2") == []


def test_switching_off_every_default_does_not_open_the_whole_catalog(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "sci-1", "science-skill", False, "all off")

    own = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert own["found"] is False
    assert own["available"] == []
    other = _use(executor, "sci-1", "eng-skill", _SCIENCE)
    assert other["found"] is False
    assert other["available"] == []
    assert _rows(runtime, "sci-1") == [("science-skill", True, "all off")]


def test_a_grant_does_not_narrow_the_fallback_of_an_empty_default_set(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    _switch(client, "med-1", "eng-skill", True, "medical cross-train")

    assert _use(executor, "med-1", "science-skill", _MEDICAL)["found"] is True
    assert _use(executor, "med-1", "eng-skill", _MEDICAL)["found"] is True
    assert _use(executor, "med-1", "nope", _MEDICAL)["available"] == ["eng-skill", "science-skill"]
    assert _rows(runtime, "med-1") == [("eng-skill", False, "medical cross-train")]


def test_a_restriction_wins_over_a_grant_held_at_the_same_time(tmp_path: Path) -> None:
    runtime, client, executor = _rig(tmp_path)
    # Rows stored before BF-1061 can hold a grant and a restriction at once
    # (BF-1061 D4: read as before until the next switch); written directly.
    store = runtime.skill_grant_store
    asyncio.run(store.issue_grant("sci-1", "science-skill", reason="old on"))
    asyncio.run(store.issue_grant("sci-1", "science-skill", is_restriction=True, reason="old off"))

    out = _use(executor, "sci-1", "science-skill", _SCIENCE)
    assert out["found"] is False
    assert out["available"] == []
    assert _rows(runtime, "sci-1") == [
        ("science-skill", False, "old on"), ("science-skill", True, "old off"),
    ]

    # The next switch through the route supersedes both (BF-1061) and serves it.
    _switch(client, "sci-1", "science-skill", True, "on now")
    assert _use(executor, "sci-1", "science-skill", _SCIENCE)["found"] is True
    assert _rows(runtime, "sci-1") == [("science-skill", False, "on now")]
