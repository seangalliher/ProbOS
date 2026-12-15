"""BF-1075 (#2143 J3): the department a composition uses follows the ontology.

``compose_instructions`` takes the department from the static map
``standing_orders._AGENT_DEPARTMENTS`` when its caller passes none, which every
crew composition does. The ontology puts ``architect`` on the Bridge (the First
Officer's post) while the map and its seed profile said science. These tests
read the shipped ontology, crew profiles and standing orders, and stand in only
for the module-level stores a composition consults.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml

from probos.cognitive import standing_orders
from probos.cognitive.standing_orders import compose_instructions, get_department
from probos.ontology import VesselOntologyService

_REPO = Path(__file__).resolve().parents[1]
_ORDERS = _REPO / "config" / "standing_orders"
_PROFILES = _ORDERS / "crew_profiles"

# One line of each section that moved from science.md into architect.md.
_MOVED = (
    "- Never reference an unverified method or attribute in a design proposal",
    "- Source budget: 2000 lines total across selected files",
)

_UNLISTED = "bf1075_unlisted_type"


@pytest.fixture(autouse=True)
def _the_repository_orders_alone(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The loader reads this repository's orders, and nothing another test wired into the module is in the way.

    The caches are cleared after each test too: T3 builds a personality block from a stand-in seed profile, and
    ``_build_personality_block`` is cached by (agent type, department, callsign), so it must not outlive the test.
    """
    monkeypatch.setattr(standing_orders, "_DEFAULT_ORDERS_DIR", _ORDERS)
    for name in ("_directive_store", "_skill_catalog", "_billet_registry", "_task_context", "_step_router"):
        monkeypatch.setattr(standing_orders, name, None)
    standing_orders.clear_cache()
    yield
    standing_orders.clear_cache()


def _assignments() -> dict[str, str | None]:
    """agent_type -> the ontology's department, for every assignment of the shipped ontology."""
    ontology = VesselOntologyService(_REPO / "config" / "ontology")  # no data_dir: the load writes nothing
    asyncio.run(ontology.initialize())
    return {a.agent_type: ontology.get_agent_department(a.agent_type) for a in ontology.get_all_assignments()}


class _Catalog:
    """Stands in for the skill catalog: records the department of each skill-list request."""

    def __init__(self) -> None:
        self.departments: list[str | None] = []

    def get_descriptions(
        self, department: str | None = None, agent_rank: str | None = None, *, agent_id: str | None = None,
    ) -> list[tuple[str, str, str]]:
        self.departments.append(department)
        return []


class _Directives:
    """Stands in for the directive store: records the department of each lookup."""

    def __init__(self) -> None:
        self.departments: list[str | None] = []

    def get_active_for_agent(self, agent_type: str, department: str | None) -> list[Any]:
        self.departments.append(department)
        return []


def _two_tiers(folder: Path) -> None:
    (folder / "bridge.md").write_text("MARKER-BF1075-BRIDGE", encoding="utf-8")
    (folder / "science.md").write_text("MARKER-BF1075-SCIENCE", encoding="utf-8")


def test_the_static_map_agrees_with_the_ontology_for_every_assignment() -> None:
    """T1: for every agent type the ontology assigns, the static map gives the same department."""
    assigned = _assignments()
    assert {"architect", "counselor", "scout"} <= set(assigned), "premise: the shipped ontology's assignments were read"

    disagree = {t: (get_department(t), d) for t, d in assigned.items() if get_department(t) != d}

    assert disagree == {}


def test_every_crew_profile_names_its_ontology_department() -> None:
    """T2: every seed profile of an assigned type names the ontology's department."""
    assigned = _assignments()
    seeds = {
        t: yaml.safe_load((_PROFILES / f"{t}.yaml").read_text(encoding="utf-8")) or {}
        for t in assigned
        if (_PROFILES / f"{t}.yaml").is_file()
    }
    assert "architect" in seeds, "premise: the architect's seed profile was read"

    disagree = {t: (s.get("department"), assigned[t]) for t, s in seeds.items() if s.get("department") != assigned[t]}

    assert disagree == {}


def test_the_architect_composition_reads_the_bridge_tier_and_hands_bridge_to_its_stores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T3: the seam. One department picks the tier file, the identity line, the directives and the skill list."""
    _two_tiers(tmp_path)
    catalog, directives = _Catalog(), _Directives()
    monkeypatch.setattr(standing_orders, "_skill_catalog", catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", directives)
    # A seed profile that still says science: the composed department must not come from it.
    monkeypatch.setattr(
        standing_orders, "load_seed_profile",
        lambda agent_type: {"callsign": "Number One", "display_name": "Architect", "role": "chief", "department": "science"},
    )

    composed = compose_instructions("architect", "", orders_dir=tmp_path)

    assert "## Bridge Department Protocols\n\nMARKER-BF1075-BRIDGE" in composed
    assert "MARKER-BF1075-SCIENCE" not in composed
    assert "department chief of Bridge department." in composed
    assert catalog.departments == ["bridge"]
    assert directives.departments == ["bridge"]


def test_the_architect_reads_the_bridge_protocols_and_keeps_the_moved_sections() -> None:
    """T4: the shipped orders. Bridge protocols, no Science protocols, and both moved sections in the personal tier."""
    composed = compose_instructions("architect", "")

    assert "## Bridge Department Protocols\n\n" in composed
    assert "Bridge officers have ship-wide cross-department authority" in composed
    assert "## Science Department Protocols" not in composed
    assert "department chief of Bridge department." in composed
    assert "## Personal Standing Orders\n\n" in composed, "premise: architect.md is composed"
    personal = composed.split("## Personal Standing Orders\n\n", 1)[1].split("\n\n---\n\n", 1)[0]
    assert [line for line in _MOVED if line not in personal] == []


@pytest.mark.parametrize("agent_type", ["scout", "data_analyst", "systems_analyst", "research_specialist"])
def test_the_science_crew_no_longer_read_the_architect_sections(agent_type: str) -> None:
    """T5: the two sections moved, not copied: the Science crew compose the Science tier without them."""
    composed = compose_instructions(agent_type, "")

    assert "## Science Department Protocols\n\n" in composed, "premise: the science tier is composed"
    assert [line for line in _MOVED if line in composed] == []


def test_a_type_the_map_and_the_ontology_both_lack_composes_no_department(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """T6: unchanged behaviour. No department tier, and the stores are asked with no department."""
    assert get_department(_UNLISTED) is None, "premise: the map lacks the type"
    assert _UNLISTED not in _assignments(), "premise: the ontology lacks the type"
    _two_tiers(tmp_path)
    catalog, directives = _Catalog(), _Directives()
    monkeypatch.setattr(standing_orders, "_skill_catalog", catalog)
    monkeypatch.setattr(standing_orders, "_directive_store", directives)

    composed = compose_instructions(_UNLISTED, "", orders_dir=tmp_path)

    assert "Department Protocols" not in composed
    assert "MARKER-BF1075" not in composed
    assert catalog.departments == [None]
    assert directives.departments == [None]
