"""BF-1070 (#2143 J4, H1, H2): the Service Record's rank, its skill and tool filters, and its skill count and mean.

J4: ``AgentCapitalService.get_consolidated_profile`` sent ``CrewProfile.rank`` as the record's rank. No code writes
that field after a profile is created (default ``ensign``), and the stored rank and department also filtered the
record's cognitive skills (block 7) and tools (block 8). The record now sends the rank the live trust score earns
(``Rank.from_trust``, as the roster does) and filters by the ontology's department and that rank, each falling back
to the profile store's value. H1, H2: the record's skill count and mean proficiency, and the roster's skill count,
leave suspended skills out (``SkillProfile.active_skills``), as ``SkillProfile.breadth`` and ``get_proficiency`` do.

Real here: ``AgentCapitalService`` (temporary SQLite), ``TrustNetwork``, ``ProfileStore`` (in memory),
``AgentRegistry``, ``CognitiveSkillCatalog`` over four SKILL.md files, ``ToolRegistry``, ``SkillRegistry`` and
``AgentSkillService`` (temporary SQLite), and the crew router driven in process through ``httpx.ASGITransport``.
Stand-ins: the runtime (a ``SimpleNamespace`` holding those services), the agent (a dataclass with the attributes the
registry and the roster read), the ontology (the one method the record's filter reads) and, in one test, a trust
network that answers a mock. Expected ranks, names and numbers are written out, not computed by the code under test.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.cognitive.skill_catalog import CognitiveSkillCatalog
from probos.consensus.trust import TrustNetwork
from probos.crew_profile import ProfileStore, Rank
from probos.earned_agency import agency_from_rank
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import (
    AgentSkillRecord,
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillProfile,
    SkillRegistry,
)
from probos.substrate.registry import AgentRegistry
from probos.tools.registry import ToolRegistry
from tests.test_ad885_acm_unified_lens import _StubTool

_AGENT = "crew-1"
_TYPE = "engineering_officer"  # in crew_utils._WARD_ROOM_CREW: the roster lists it without an ontology
_ABSENT = object()  # leaves a runtime attribute out, so the record's hasattr/getattr reads find nothing
_SKILLS = (
    ("bf1070-pcc", SkillCategory.PCC),
    ("bf1070-role-a", SkillCategory.ROLE),
    ("bf1070-role-b", SkillCategory.ROLE),
    ("bf1070-acquired", SkillCategory.ACQUIRED),
)


@dataclass
class _Agent:
    id: str
    agent_type: str
    pool: str = "crew"
    callsign: str = ""


class _Ontology:
    """The one ontology read the record's filters make. Raises when its answer is an exception."""

    def __init__(self, answer: Any) -> None:
        self._answer = answer

    def get_agent_department(self, agent_type: str) -> Any:
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer


def _write_skill(root: Path, name: str, *, department: str = "*", min_rank: str = "ensign") -> None:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\n"
        f"name: {name}\n"
        f"description: {name} of the BF-1070 tests\n"
        "metadata:\n"
        f'  probos-department: "{department}"\n'
        f'  probos-min-rank: "{min_rank}"\n'
        "---\n\nBody.\n",
        encoding="utf-8",
    )


@dataclass
class _Ship:
    acm: AgentCapitalService
    registry: AgentRegistry
    trust: TrustNetwork
    store: ProfileStore
    catalog: CognitiveSkillCatalog
    tools: ToolRegistry
    skills: AgentSkillService

    async def crew_member(
        self, *, alpha: int | None = None, beta: int | None = None,
        stored_rank: Rank | None = Rank.ENSIGN, registered: bool = True,
    ) -> None:
        """crew-1, an engineering officer, onboarded; its trust prior set when given. Unless ``stored_rank`` is None
        the profile store holds a crew profile for it at that rank, in department science."""
        await self.acm.onboard(_AGENT, _TYPE, "crew", "engineering")
        if alpha is not None and beta is not None:
            self.trust.create_with_prior(_AGENT, alpha, beta)
        if stored_rank is not None:
            self.store.get_or_create(
                _AGENT, _TYPE, "crew", callsign="Scotty", department="science", rank=stored_rank,
            )
        if registered:
            await self.registry.register(_Agent(_AGENT, _TYPE))

    def runtime(self, **overrides: Any) -> SimpleNamespace:
        """Every service the record reads; the ontology answers engineering. ``_ABSENT`` leaves one out."""
        attributes: dict[str, Any] = {
            "acm": self.acm,
            "registry": self.registry,
            "trust_network": self.trust,
            "profile_store": self.store,
            "ontology": _Ontology("engineering"),
            "cognitive_skill_catalog": self.catalog,
            "tool_registry": self.tools,
            "skill_service": self.skills,
        }
        attributes.update(overrides)
        return SimpleNamespace(**{name: value for name, value in attributes.items() if value is not _ABSENT})

    async def record(self, **overrides: Any) -> dict[str, Any]:
        return await self.acm.get_consolidated_profile(_AGENT, self.runtime(**overrides))


@pytest_asyncio.fixture
async def ship(tmp_path: Path):
    skills_dir = tmp_path / "skills"
    _write_skill(skills_dir, "all-note")
    _write_skill(skills_dir, "sci-note", department="science")
    _write_skill(skills_dir, "eng-note", department="engineering")
    _write_skill(skills_dir, "cmd-note", min_rank="commander")
    catalog = CognitiveSkillCatalog(skills_dir=skills_dir, db_path=None)
    await catalog.start()
    tools = ToolRegistry()
    tools.register(_StubTool("ship-wide"))
    tools.register(
        _StubTool("cmd-tool"),
        default_permissions={"ensign": "none", "lieutenant": "none", "commander": "read", "senior_officer": "read"},
    )
    tools.register(_StubTool("eng-tool"), department="engineering")
    tools.register(_StubTool("sci-tool"), department="science")
    skill_registry = SkillRegistry(db_path=str(tmp_path / "skill_registry.db"))
    await skill_registry.start()
    skills = AgentSkillService(db_path=str(tmp_path / "skills.db"), registry=skill_registry)
    await skills.start()
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    store = ProfileStore()  # in memory
    try:
        for skill_id, category in _SKILLS:
            await skill_registry.register_skill(SkillDefinition(skill_id=skill_id, name=skill_id, category=category))
        yield _Ship(
            acm=acm, registry=AgentRegistry(), trust=TrustNetwork(), store=store,
            catalog=catalog, tools=tools, skills=skills,
        )
    finally:
        store.close()
        await acm.stop()
        await skills.stop()
        await skill_registry.stop()


def _names(profile: dict[str, Any]) -> list[str]:
    return sorted(skill["name"] for skill in profile["cognitive_skills"])


def _client(runtime: SimpleNamespace) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# --- J4: the rank -------------------------------------------------------------------------------------------------

# (alpha, beta) of the Beta prior and the rank its score earns: 0.25, 0.5, 0.75, 0.9 against the inclusive
# thresholds 0.5 (lieutenant), 0.7 (commander) and 0.85 (senior), crew_profile.py Rank.from_trust.
_RANKS = [
    pytest.param(1, 3, "ensign", id="0.25-ensign"),
    pytest.param(1, 1, "lieutenant", id="0.5-lieutenant"),
    pytest.param(3, 1, "commander", id="0.75-commander"),
    pytest.param(9, 1, "senior_officer", id="0.9-senior"),
]


@pytest.mark.parametrize(("alpha", "beta", "rank"), _RANKS)
async def test_the_record_shows_the_rank_the_live_trust_score_earns(
    ship: _Ship, alpha: int, beta: int, rank: str,
) -> None:
    """Fixture: the profile store holds crew-1 at ensign, the CrewProfile default that no code updates."""
    await ship.crew_member(alpha=alpha, beta=beta)

    profile = await ship.record()

    assert profile["rank"] == rank
    # The rank and block 4's agency level come from the same score, so they agree.
    assert profile["agency_level"] == agency_from_rank(Rank(rank)).value


async def test_a_crew_member_with_no_crew_profile_gets_the_live_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds no profile for crew-1; its trust score is 0.9."""
    await ship.crew_member(alpha=9, beta=1, stored_rank=None)

    profile = await ship.record()

    assert "callsign" not in profile, "premise: block 2 found no crew profile"
    assert profile["rank"] == "senior_officer"


async def test_without_a_trust_network_the_record_keeps_the_profile_store_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at commander; the runtime has no trust network."""
    await ship.crew_member(stored_rank=Rank.COMMANDER)

    profile = await ship.record(trust_network=_ABSENT)

    assert "trust" not in profile, "premise: block 3 read no score"
    assert profile["rank"] == "commander"
    assert "cmd-note" in _names(profile) and "cmd-tool" in profile["tools"]  # the stored rank still filters


async def test_a_trust_score_that_is_not_a_number_keeps_the_profile_store_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at commander, the registry does not hold it, and the trust network
    answers a MagicMock. ``round`` accepts a mock, so block 3 does not raise; with no registered agent block 4 is
    skipped. The rank must not be read off the mock."""
    assert isinstance(round(MagicMock(), 4), MagicMock), "premise: format_trust accepts a mock"
    await ship.crew_member(stored_rank=Rank.COMMANDER, registered=False)

    profile = await ship.record(trust_network=SimpleNamespace(get_score=lambda agent_id: MagicMock()))

    assert "agency_level" not in profile, "premise: block 4 did not run"
    assert profile["rank"] == "commander"


# --- J4: the skill and tool filters -------------------------------------------------------------------------------


async def test_the_record_skills_and_tools_follow_the_live_rank(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 at ensign; its trust score is 0.75 (commander)."""
    await ship.crew_member(alpha=3, beta=1)

    profile = await ship.record()

    assert "cmd-note" in _names(profile)  # probos-min-rank: commander
    assert "cmd-tool" in profile["tools"]  # the rank matrix grants read from commander


async def test_the_record_skills_and_tools_follow_the_ontology_department(ship: _Ship) -> None:
    """Fixture: the profile store holds crew-1 in science at ensign; the ontology answers engineering; trust 0.25."""
    await ship.crew_member(alpha=1, beta=3)

    profile = await ship.record()

    assert _names(profile) == ["all-note", "eng-note"]
    assert set(profile["tools"]) == {"ship-wide", "eng-tool"}
    assert profile["department"] == "science"  # the record still shows the profile store's department


_NO_ONTOLOGY_ANSWER = [
    pytest.param({"ontology": _ABSENT}, True, id="no-ontology"),
    pytest.param({"ontology": _Ontology(None)}, True, id="none"),
    pytest.param({"ontology": _Ontology(MagicMock())}, True, id="not-a-string"),
    pytest.param({"ontology": _Ontology(RuntimeError("ontology down"))}, True, id="raises"),
    pytest.param({}, False, id="not-registered"),
]


@pytest.mark.parametrize(("overrides", "registered"), _NO_ONTOLOGY_ANSWER)
async def test_without_an_ontology_answer_the_filters_keep_the_profile_store_department(
    ship: _Ship, overrides: dict[str, Any], registered: bool,
) -> None:
    """Fixture: the profile store holds crew-1 in science at ensign; trust 0.25. The ontology gives no department."""
    await ship.crew_member(alpha=1, beta=3, registered=registered)

    profile = await ship.record(**overrides)

    assert _names(profile) == ["all-note", "sci-note"]
    assert set(profile["tools"]) == {"ship-wide", "sci-tool"}


# --- H1, H2: active skills ----------------------------------------------------------------------------------------


def test_active_skills_leaves_out_suspended_skills_and_all_skills_keeps_them() -> None:
    pcc = AgentSkillRecord(agent_id="a", skill_id="p", proficiency=ProficiencyLevel.FOLLOW)
    role = AgentSkillRecord(agent_id="a", skill_id="r", proficiency=ProficiencyLevel.APPLY, suspended=True)
    acquired = AgentSkillRecord(agent_id="a", skill_id="q", proficiency=ProficiencyLevel.ADVISE)
    profile = SkillProfile(agent_id="a", pccs=[pcc], role_skills=[role], acquired_skills=[acquired])

    assert profile.active_skills == [pcc, acquired]
    assert profile.all_skills == [pcc, role, acquired]  # enrollment, commissioning and the violin skill read this
    assert SkillProfile(agent_id="a").active_skills == []


async def _hold_four_skills(ship: _Ship, *, suspended: tuple[str, ...]) -> None:
    """crew-1 holds four skills at levels 1, 3, 5 and 2, one per list plus a second role skill; ``suspended`` are
    suspended through the Captain's path (AD-902)."""
    for skill_id, level in (
        ("bf1070-pcc", ProficiencyLevel.FOLLOW),
        ("bf1070-role-a", ProficiencyLevel.APPLY),
        ("bf1070-acquired", ProficiencyLevel.ADVISE),
        ("bf1070-role-b", ProficiencyLevel.ASSIST),
    ):
        await ship.skills.acquire_skill(_AGENT, skill_id, proficiency=level)
    for skill_id in suspended:
        assert await ship.skills.suspend_skill(_AGENT, skill_id, suspended=True) is not None


async def _record_and_roster(ship: _Ship) -> tuple[dict[str, Any], dict[str, Any]]:
    """The record route's body and crew-1's roster entry. No ontology: the roster lists crew-1 by the crew set."""
    async with _client(ship.runtime(ontology=_ABSENT)) as client:
        record = await client.get(f"/api/crew/{_AGENT}/record")
        roster = await client.get("/api/crew/roster")
    assert record.status_code == 200 and roster.status_code == 200
    mine = [entry for entry in roster.json()["crew"] if entry["agent_id"] == _AGENT]
    assert len(mine) == 1, "premise: the roster lists crew-1 once"
    return record.json(), mine[0]


async def test_the_record_and_the_roster_count_and_average_only_active_skills(ship: _Ship) -> None:
    """Fixture: crew-1 holds skills at levels 1, 3, 5 and 2; the one at 2 is suspended (the Captain's "remove")."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=("bf1070-role-b",))

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 3
    assert record["avg_proficiency"] == pytest.approx((1 + 3 + 5) / 3 / 7)
    assert roster["skill_count"] == 3


async def test_a_crew_member_whose_skills_are_all_suspended_counts_zero_and_has_no_mean(ship: _Ship) -> None:
    """Fixture: crew-1 holds four skills, every one suspended."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=tuple(skill_id for skill_id, _ in _SKILLS))

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 0
    assert "avg_proficiency" not in record  # no active skill: nothing to average
    assert roster["skill_count"] == 0


async def test_a_reinstated_skill_counts_again(ship: _Ship) -> None:
    """Fixture: crew-1's skill at level 2 is suspended and then reinstated (AD-902's PATCH path)."""
    await ship.crew_member(alpha=1, beta=3)
    await _hold_four_skills(ship, suspended=("bf1070-role-b",))
    assert await ship.skills.suspend_skill(_AGENT, "bf1070-role-b", suspended=False) is not None

    record, roster = await _record_and_roster(ship)

    assert record["skill_count"] == 4 and roster["skill_count"] == 4
    assert record["avg_proficiency"] == pytest.approx((1 + 3 + 5 + 2) / 4 / 7)
