"""BF-1052 (#2135): the crew record carries the agency level the agent's live trust score earns.

``AgentCapitalService.get_consolidated_profile`` added ``agency_level`` only ``if agent and hasattr(agent, 'rank')``.
No agent has a ``rank`` attribute (BF-263: ``cognitive_agent.py`` says ``self.rank`` is never set on agents), so the
key was never sent: the crew record (``GET /api/crew/{id}/record``) and the ACM profile route never carried it, and
the Service Record's "Earned agency" row showed a dash for every crew member. The level is now derived from the live
trust score, as the agent profile route (``routers/agents.py``) and the proactive loop derive it.

Why a double could not find this: a ``MagicMock`` agent has every attribute, ``rank`` included, so a test built on one
takes the ``hasattr`` branch and passes while no real agent ever does. Here the agents are real ``BaseAgent``
subclasses in a real ``AgentRegistry``, the scores come from a real ``TrustNetwork``, the profile from a real
``AgentCapitalService`` on a temporary SQLite directory, and the routes are driven in process through
``httpx.ASGITransport``. Faked: only the runtime, a plain container holding the services the code under test reads.
The expected levels are written out, not computed by the code under test.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore, Rank
from probos.earned_agency import agency_from_rank
from probos.routers import acm as acm_router
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.substrate.agent import BaseAgent
from probos.substrate.registry import AgentRegistry


class _Crew(BaseAgent):
    """A real agent. ``BaseAgent`` sets no ``rank`` attribute, and neither does this subclass."""

    agent_type = "scout"

    async def perceive(self, intent: dict[str, Any]) -> Any:
        return {}

    async def decide(self, observation: Any) -> Any:
        return {}

    async def act(self, plan: Any) -> Any:
        return {"success": True}

    async def report(self, result: Any) -> dict[str, Any]:
        return result


class _Ship:
    """The real services. ``runtime`` hands the profile only the attributes a test names."""

    def __init__(self, acm: AgentCapitalService) -> None:
        self.acm = acm
        self.registry = AgentRegistry()
        self.trust = TrustNetwork()

    async def crew_member(
        self, agent_id: str, *, alpha: float | None = None, beta: float | None = None, registered: bool = True,
    ) -> _Crew:
        agent = _Crew(agent_id=agent_id, pool="crew")
        assert not hasattr(agent, "rank"), "premise: a real agent has no rank attribute (BF-263)"
        await self.acm.onboard(agent_id, agent.agent_type, "crew", "science")
        if alpha is not None and beta is not None:
            self.trust.create_with_prior(agent_id, alpha, beta)
        if registered:
            await self.registry.register(agent)
        return agent

    def runtime(self, **extra: Any) -> SimpleNamespace:
        return SimpleNamespace(acm=self.acm, registry=self.registry, trust_network=self.trust, **extra)


@pytest_asyncio.fixture
async def ship(tmp_path: Any):
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    try:
        yield _Ship(acm)
    finally:
        await acm.stop()


# (alpha, beta) of the Beta prior, the score it gives, and the level that score earns. The thresholds are 0.5
# (lieutenant), 0.7 (commander) and 0.85 (senior), each inclusive (crew_profile.py, Rank.from_trust). 0.49996 is
# shown as trust 0.5 (4 places) and still earns the ensign's level: the level is read from the raw score.
_LEVELS = [
    pytest.param(1, 3, 0.25, "reactive", id="0.25-ensign"),
    pytest.param(49, 51, 0.49, "reactive", id="0.49-below-lieutenant"),
    pytest.param(49996, 50004, 0.49996, "reactive", id="0.49996-shown-as-0.5"),
    pytest.param(1, 1, 0.5, "suggestive", id="0.5-lieutenant"),
    pytest.param(69, 31, 0.69, "suggestive", id="0.69-below-commander"),
    pytest.param(7, 3, 0.7, "autonomous", id="0.7-commander"),
    pytest.param(84, 16, 0.84, "autonomous", id="0.84-below-senior"),
    pytest.param(17, 3, 0.85, "unrestricted", id="0.85-senior"),
    pytest.param(9, 1, 0.9, "unrestricted", id="0.9-senior"),
]


@pytest.mark.parametrize(("alpha", "beta", "score", "level"), _LEVELS)
async def test_the_profile_carries_the_agency_level_the_live_trust_score_earns(
    ship: _Ship, alpha: int, beta: int, score: float, level: str,
) -> None:
    await ship.crew_member("crew-1", alpha=alpha, beta=beta)
    assert ship.trust.get_score("crew-1") == score, "premise: the real network gives exactly this score"

    profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime())

    assert profile["trust"] == round(score, 4)
    assert profile["agency_level"] == level
    assert profile["agency_level"] == agency_from_rank(Rank.from_trust(score)).value  # the issue's acceptance 1


async def test_each_crew_member_gets_the_agency_level_of_its_own_score(ship: _Ship) -> None:
    await ship.crew_member("crew-low", alpha=1, beta=3)
    await ship.crew_member("crew-high", alpha=9, beta=1)
    runtime = ship.runtime()

    low = await ship.acm.get_consolidated_profile("crew-low", runtime)
    high = await ship.acm.get_consolidated_profile("crew-high", runtime)

    assert (low["trust"], low["agency_level"]) == (0.25, "reactive")
    assert (high["trust"], high["agency_level"]) == (0.9, "unrestricted")


async def test_a_crew_member_the_registry_does_not_hold_gets_no_agency_level(ship: _Ship) -> None:
    await ship.crew_member("crew-gone", alpha=9, beta=1, registered=False)

    profile = await ship.acm.get_consolidated_profile("crew-gone", ship.runtime())

    assert profile["trust"] == 0.9, "premise: the score is still read and shown"
    assert "agency_level" not in profile


async def test_without_a_trust_network_the_profile_has_no_trust_and_no_agency_level(ship: _Ship) -> None:
    await ship.crew_member("crew-1")

    profile = await ship.acm.get_consolidated_profile("crew-1", SimpleNamespace(acm=ship.acm, registry=ship.registry))

    assert profile["lifecycle_state"] == "probationary"
    assert "trust" not in profile
    assert "agency_level" not in profile


async def test_the_agency_level_follows_the_trust_score_and_not_the_stored_rank(ship: _Ship) -> None:
    await ship.crew_member("crew-1", alpha=9, beta=1)
    store = ProfileStore()  # in memory
    try:
        store.get_or_create("crew-1", "scout", "crew", callsign="Wesley", department="science", rank=Rank.ENSIGN)
        profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime(profile_store=store))
    finally:
        store.close()

    # BF-1070 (#2143 J4): the record's rank is the one the live score earns, not the stored ensign, so it and the
    # agency level now agree.
    assert profile["rank"] == "senior_officer"
    assert profile["agency_level"] == "unrestricted"


@pytest.mark.parametrize(
    "route", ["/api/crew/crew-1/record", "/api/acm/agents/crew-1/profile"], ids=["crew-record", "acm-profile"],
)
async def test_both_routes_that_send_the_profile_carry_the_agency_level(ship: _Ship, route: str) -> None:
    await ship.crew_member("crew-1", alpha=3, beta=1)
    runtime = ship.runtime()
    app = FastAPI()
    app.include_router(crew_router.router)
    app.include_router(acm_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(route)

    assert response.status_code == 200
    body = response.json()
    assert body["agent_id"] == "crew-1"
    assert (body["trust"], body["agency_level"]) == (0.75, "autonomous")


async def test_a_rank_attribute_on_an_agent_is_not_read(ship: _Ship) -> None:
    agent = await ship.crew_member("crew-1", alpha=9, beta=1)
    setattr(agent, "rank", Rank.ENSIGN)  # the base read this: an ensign's level would be "reactive"

    profile = await ship.acm.get_consolidated_profile("crew-1", ship.runtime())

    assert profile["agency_level"] == "unrestricted"
