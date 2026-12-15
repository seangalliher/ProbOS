"""BF-1050 (#2129): the crew record carries the skill count and the mean proficiency of the real skill profile.

``AgentCapitalService.get_consolidated_profile`` read ``total_skills`` and ``avg_proficiency`` off the skill profile.
``SkillProfile`` has neither, the AttributeError was swallowed at debug level, and the one test of the block handed
the ACM a MagicMock that had both, so no crew member's record ever carried either field.

Real here: ``SkillRegistry`` and ``AgentSkillService`` on temporary SQLite files, ``AgentCapitalService``,
``AgentRegistry``, the crew router (``/api/crew/{id}/record`` and ``/api/crew/roster``) driven in process through
``httpx.ASGITransport``, and the JSON encoding of the response. Faked: the runtime (a dataclass with the three
attributes the route and the ACM read), the agents (stubs that carry only the attributes the registry and the route
read, as in ``tests/test_ad892_crew_record_api.py``) and, in the two failure tests only, a skill service that raises
or that returns a profile without ``active_skills``. Nothing faked sits between the real profile and the number in the
response, so a read of an attribute the real profile lacks cannot pass here. BF-1070 (#2143 H1, H2): the count and
the mean leave suspended skills out, as ``SkillProfile.breadth`` does, on the record and the roster alike.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import (
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillRegistry,
)
from probos.substrate.registry import AgentRegistry

# agent-1 holds four skills at levels 1, 3, 5 and 2; the last one is suspended, so it is neither counted nor averaged
# (BF-1070, #2143 H2): a mean level of 3 of a scale that tops out at 7. Written out, so a test that read the divisor
# from the module could not catch a changed one.
_AGENT_1_MEAN = (1 + 3 + 5) / 3 / 7


@dataclass
class _Agent:
    id: str
    agent_type: str
    pool: str = "crew"
    callsign: str = ""


@dataclass
class _Runtime:
    acm: Any
    registry: Any
    skill_service: Any


class _SkillStoreDown:
    """A skill service whose store fails: a fault the real service cannot be made to raise through its API."""

    async def get_profile(self, agent_id: str) -> Any:
        raise RuntimeError("the skill store is down")


class _ProfileWithoutSkills:
    """A skill service whose profile has no ``active_skills``: what the ACM would meet if it read a wrong name."""

    async def get_profile(self, agent_id: str) -> Any:
        return SimpleNamespace(agent_id=agent_id)


@dataclass
class _World:
    acm: AgentCapitalService
    service: AgentSkillService
    agents: AgentRegistry

    def runtime(self, skill_service: Any = None) -> _Runtime:
        """The runtime stand-in; it carries the real skill service unless the test hands in another."""
        return _Runtime(acm=self.acm, registry=self.agents, skill_service=skill_service or self.service)


def _client_for(runtime: _Runtime) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _finite_number_or_absent(body: dict[str, Any], key: str) -> bool:
    """The Service Record accepts these two fields only as a finite number or not at all: no null, NaN or text."""
    if key not in body:
        return True
    return type(body[key]) in (int, float) and math.isfinite(body[key])


@pytest_asyncio.fixture
async def world(tmp_path: Any):
    registry = SkillRegistry(db_path=str(tmp_path / "skill_registry.db"))
    await registry.start()
    service = AgentSkillService(db_path=str(tmp_path / "skills.db"), registry=registry)
    await service.start()
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    try:
        for skill_id, category in (
            ("bf1050-pcc", SkillCategory.PCC),
            ("bf1050-role-a", SkillCategory.ROLE),
            ("bf1050-role-b", SkillCategory.ROLE),
            ("bf1050-acquired", SkillCategory.ACQUIRED),
        ):
            await registry.register_skill(SkillDefinition(skill_id=skill_id, name=skill_id, category=category))
        # agent-1: four skills, one from the PCC list, two from the role list and one acquired; one is suspended.
        await service.acquire_skill("agent-1", "bf1050-pcc", proficiency=ProficiencyLevel.FOLLOW)
        await service.acquire_skill("agent-1", "bf1050-role-a", proficiency=ProficiencyLevel.APPLY)
        await service.acquire_skill("agent-1", "bf1050-acquired", proficiency=ProficiencyLevel.ADVISE)
        await service.acquire_skill("agent-1", "bf1050-role-b", proficiency=ProficiencyLevel.ASSIST)
        await service.suspend_skill("agent-1", "bf1050-role-b", suspended=True)
        # agent-2: one skill, at the top of the scale. agent-3: none.
        await service.acquire_skill("agent-2", "bf1050-pcc", proficiency=ProficiencyLevel.SHAPE)
        agents = AgentRegistry()
        for agent_id, agent_type, department in (
            ("agent-1", "builder", "engineering"),
            ("agent-2", "scout", "science"),
            ("agent-3", "architect", "engineering"),
        ):
            await agents.register(_Agent(agent_id, agent_type))
            await acm.onboard(agent_id, agent_type, "crew", department)
        yield _World(acm=acm, service=service, agents=agents)
    finally:
        await acm.stop()
        await service.stop()
        await registry.stop()


@pytest.mark.asyncio
async def test_the_record_route_sends_the_count_and_the_mean_level_of_the_real_skill_profile(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        first = await client.get("/api/crew/agent-1/record")
        second = await client.get("/api/crew/agent-2/record")
    assert first.status_code == 200 and second.status_code == 200
    one, two = first.json(), second.json()

    # Four skills held, from all three lists, one of them suspended: the three active ones count, as in the roster
    # (BF-1070, #2143 H1, H2).
    assert one["skill_count"] == 3 and type(one["skill_count"]) is int
    assert type(one["avg_proficiency"]) is float
    assert one["avg_proficiency"] == pytest.approx(_AGENT_1_MEAN)
    # One skill at the top of the scale: the bar is full, and not fuller.
    assert two["skill_count"] == 1
    assert two["avg_proficiency"] == pytest.approx(1.0)
    for body in (one, two):
        assert _finite_number_or_absent(body, "skill_count")
        assert _finite_number_or_absent(body, "avg_proficiency")


@pytest.mark.asyncio
async def test_the_record_route_sends_a_zero_count_and_no_mean_for_an_agent_with_no_skills(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        response = await client.get("/api/crew/agent-3/record")
    body = response.json()
    assert response.status_code == 200
    # The service answered and holds no skill for this agent: a true zero. The mean of nothing does not exist, so the
    # key is left out (a 0 would draw an empty bar that claims zero proficiency; a null would fail the UI's guard).
    assert body["skill_count"] == 0 and type(body["skill_count"]) is int
    assert "avg_proficiency" not in body
    assert body["lifecycle_state"] == "probationary"


@pytest.mark.asyncio
async def test_the_record_and_the_roster_report_the_same_skill_count_for_every_agent(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        roster = {e["agent_id"]: e for e in (await client.get("/api/crew/roster")).json()["crew"]}
        records = {a: (await client.get(f"/api/crew/{a}/record")).json() for a in ("agent-1", "agent-2", "agent-3")}
    record_counts = {a: record["skill_count"] for a, record in records.items()}
    # agent-1's suspended skill counts on neither surface (BF-1070, #2143 H1).
    assert record_counts == {"agent-1": 3, "agent-2": 1, "agent-3": 0}
    assert {a: roster[a]["skill_count"] for a in records} == record_counts


@pytest.mark.asyncio
async def test_a_failed_skill_profile_fetch_leaves_both_fields_out_and_logs_a_warning(world: _World, caplog) -> None:
    caplog.set_level(logging.WARNING, logger="probos.acm")
    async with _client_for(world.runtime(_SkillStoreDown())) as client:
        response = await client.get("/api/crew/agent-1/record")
    body = response.json()
    # The rest of the record is served, and a failed read is not a count of zero.
    assert response.status_code == 200
    assert body["lifecycle_state"] == "probationary"
    assert "skill_count" not in body and "avg_proficiency" not in body
    warnings = [r for r in caplog.records if r.name == "probos.acm" and r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "agent-1" in warnings[0].getMessage() and "skill_count" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None and warnings[0].exc_info[0] is RuntimeError


@pytest.mark.asyncio
async def test_a_profile_without_the_attributes_the_acm_reads_is_an_error_and_not_a_quiet_omission(
    world: _World,
) -> None:
    runtime = SimpleNamespace(skill_service=_ProfileWithoutSkills())
    with pytest.raises(AttributeError, match="active_skills"):  # BF-1070: the attribute block 5 reads
        await world.acm.get_consolidated_profile("agent-1", runtime)


@pytest.mark.asyncio
@pytest.mark.parametrize("attributes", [{}, {"skill_service": None}], ids=["no-attribute", "none"])
async def test_without_a_skill_service_the_record_carries_neither_field(
    world: _World, attributes: dict[str, Any],
) -> None:
    profile = await world.acm.get_consolidated_profile("agent-1", SimpleNamespace(**attributes))
    assert profile["lifecycle_state"] == "probationary"
    assert "skill_count" not in profile and "avg_proficiency" not in profile
