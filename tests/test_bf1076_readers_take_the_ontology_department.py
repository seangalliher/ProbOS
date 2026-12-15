"""BF-1076 (#2143 J7): the workforce resources and the notebook reads take an agent's department from the ontology.

The Yeoman was the only agent class with a ``department`` attribute (``"Bridge"``), and both readers took the
attribute, so every other crew member registered with no department and read its own notebook as a reader of no
department. Real services throughout: the shipped ontology (``config/ontology`` copied under ``tmp_path``, so its
first boot writes there), a real ``RecordsStore`` on ``tmp_path``, the real
``ProactiveCognitiveLoop._build_self_monitoring_context``, the real ``ProbOSRuntime._register_workforce_resources``
over a real ``WorkItemStore``, and the real ``init_communication``. No agent stand-in carries a ``department``
attribute, because no agent class has one after this change.
"""

from __future__ import annotations

import dataclasses
import shutil
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.config import RecordsConfig, SystemConfig
from probos.crew_profile import Rank
from probos.knowledge.records_store import RecordsStore
from probos.ontology import VesselOntologyService
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.communication import init_communication
from probos.substrate.registry import AgentRegistry
from probos.workforce import WorkItemStore

_REPO = Path(__file__).absolute().parents[1]

#: The default crew: the 16 assignments of config/ontology/organization.yaml and the department of each post.
_CREW: dict[str, str] = {
    "architect": "bridge", "counselor": "bridge", "yeoman": "bridge",
    "engineering_officer": "engineering", "builder": "engineering",
    "scout": "science", "data_analyst": "science", "systems_analyst": "science", "research_specialist": "science",
    "diagnostician": "medical", "surgeon": "medical", "pharmacist": "medical", "pathologist": "medical",
    "security_officer": "security",
    "operations_officer": "operations", "training_officer": "operations",
}
_OUTSIDER = "infrastructure_probe"  # a registry entry with no ontology assignment


async def _ontology(tmp_path: Path) -> VesselOntologyService:
    """The shipped ontology, copied so that its first boot writes its instance id under ``tmp_path``."""
    shutil.copytree(_REPO / "config" / "ontology", tmp_path / "ontology")
    (tmp_path / "ontology-data").mkdir()
    service = VesselOntologyService(tmp_path / "ontology", data_dir=tmp_path / "ontology-data")
    await service.initialize()
    return service


class _RaisingOntology:
    def get_agent_department(self, agent_type: str) -> str:
        raise RuntimeError("ontology unavailable")


# -- The workforce resources ----------------------------------------------------------------------------------


class _Agent:
    """A registry entry as ``_register_workforce_resources`` reads it. No ``department`` attribute."""

    def __init__(self, agent_type: str, *, crew: bool = True) -> None:
        self.id = f"{agent_type}-1"
        self.agent_uuid = self.id
        self.agent_type = agent_type
        self.callsign = agent_type.title()
        if crew:
            self.personality = object()


class _Registry:
    def __init__(self, agents: list[_Agent]) -> None:
        self._agents = agents

    def all(self) -> list[_Agent]:
        return list(self._agents)


class _Trust:
    def get_score(self, agent_id: str) -> float:
        return 0.5


def _runtime(agents: list[_Agent]) -> ProbOSRuntime:
    """Only the inputs of the registration, as tests/test_bf331_workforce_resource_registration.py builds them."""
    runtime = object.__new__(ProbOSRuntime)
    runtime.work_item_store = None
    runtime.registry = _Registry(agents)
    runtime.config = SimpleNamespace(workforce=SimpleNamespace(default_capacity=1))
    runtime.trust_network = _Trust()
    return runtime


def _crew_and_outsider() -> list[_Agent]:
    return [_Agent(agent_type) for agent_type in _CREW] + [_Agent(_OUTSIDER, crew=False)]


async def test_each_crew_member_is_registered_with_the_ontology_department(tmp_path: Path) -> None:
    """The per-type table of the contract: each resource and its department skill carry the ontology's id."""
    ontology = await _ontology(tmp_path)
    assert {agent_type: ontology.get_agent_department(agent_type) for agent_type in _CREW} == _CREW  # premise
    assert ontology.get_agent_department(_OUTSIDER) is None  # premise
    store = WorkItemStore(db_path=":memory:", tick_interval=1000)

    await _runtime(_crew_and_outsider())._register_workforce_resources(store, ontology=ontology)

    for agent_type, department in _CREW.items():
        resource = store.get_resource(f"{agent_type}-1")
        assert resource.department == department, agent_type
        assert resource.characteristics == [
            {"skill": agent_type, "proficiency": 1.0},
            {"skill": department, "proficiency": 1.0},
            {"skill": "trust", "proficiency": 0.5},
        ], agent_type
    outsider = store.get_resource(f"{_OUTSIDER}-1")
    assert outsider.department == ""
    assert outsider.characteristics == [
        {"skill": _OUTSIDER, "proficiency": 1.0}, {"skill": "trust", "proficiency": 0.5},
    ]
    # The workforce view: the snapshot the HXI reads, and the department filter of GET /api/workforce/resources.
    shown = {row["agent_type"]: row["department"] for row in store.snapshot()["resources"]}
    assert shown == {**_CREW, _OUTSIDER: ""}
    bridge = sorted(resource.agent_type for resource in store.list_resources(department="bridge"))
    assert bridge == ["architect", "counselor", "yeoman"]
    assert store.list_resources(department="Bridge") == []


@pytest.mark.parametrize("ontology", [None, _RaisingOntology()], ids=["no-ontology", "ontology-raises"])
async def test_without_an_ontology_answer_no_resource_has_a_department(ontology: Any) -> None:
    """D1: "" for every agent; the stand-in runtime has no ``ontology`` attribute, so no second source is read."""
    store = WorkItemStore(db_path=":memory:", tick_interval=1000)
    runtime = _runtime(_crew_and_outsider())
    if ontology is None:
        await runtime._register_workforce_resources(store)
    else:
        await runtime._register_workforce_resources(store, ontology=ontology)
    for agent in _crew_and_outsider():
        resource = store.get_resource(agent.id)
        assert resource.department == "", agent.agent_type
        assert [entry["skill"] for entry in resource.characteristics] == [agent.agent_type, "trust"], agent.agent_type


async def test_startup_registers_the_resources_with_the_ontology_it_built(tmp_path: Path) -> None:
    """The real init_communication: one registration, after the ontology exists, handed that ontology."""
    config = SystemConfig()
    config.workforce.enabled = True
    config.workforce.tick_interval_seconds = 1000
    for section in (
        "persistent_tasks", "ward_room", "assignments", "cognitive_journal", "knowledge_edges", "skill_requests",
    ):
        getattr(config, section).enabled = False
    calls: list[tuple[Any, Any, str | None]] = []

    async def register(store: Any, ontology: Any = None) -> None:
        answer = ontology.get_agent_department("yeoman") if ontology is not None else None
        calls.append((store, ontology, answer))

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    comm = await init_communication(
        config=config, data_dir=tmp_path, checkpoint_dir=tmp_path / "checkpoints",
        registry=AgentRegistry(), identity_registry=None, episodic_memory=None, hebbian_router=None,
        emit_event_fn=lambda *args, **kwargs: None, process_natural_language_fn=unused,
        register_workforce_resources_fn=register, journal_prune_loop_fn=unused,
        event_log_reader=None, event_log_audit_sink=None,
    )
    try:
        assert comm.work_item_store is not None and comm.ontology is not None  # premise: both were built
        assert calls == [(comm.work_item_store, comm.ontology, "bridge")]
    finally:
        for item in reversed(dataclasses.fields(comm)):
            stop = getattr(getattr(comm, item.name), "stop", None)
            if callable(stop):
                await stop()


# -- The notebook reads (the access-control input) -------------------------------------------------------------


class _Recording:
    """The real store; each read and search records the reader department it was given."""

    def __init__(self, store: RecordsStore) -> None:
        self._store = store
        self.calls: list[tuple[str, str, str]] = []

    async def list_entries(self, *args: Any, **kwargs: Any) -> list[dict]:
        return await self._store.list_entries(*args, **kwargs)

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> Any:
        self.calls.append(("read_entry", path, reader_department))
        return await self._store.read_entry(path, reader_id, reader_department)

    async def search(self, query: str, scope: str = "ship", **kwargs: Any) -> list[dict]:
        self.calls.append(("search", query, kwargs.get("reader_department", "")))
        return await self._store.search(query, scope, **kwargs)


async def _store(tmp_path: Path) -> RecordsStore:
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await store.initialize()
    return store


async def _self_monitoring(records: Any, ontology: Any, *, pending: str | None = None) -> dict[str, Any]:
    """LaForge's self-monitoring context at trust 0.75 (the notebook tier), in BF-949's runtime shape."""
    agent = SimpleNamespace(
        id="id-LaForge", agent_type="engineering_officer", callsign="LaForge", rank=Rank.COMMANDER,
        sovereign_id="id-LaForge",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=records, trust_network=trust, ontology=ontology,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
    )
    loop = ProactiveCognitiveLoop(interval=120.0, cooldown=300.0)
    if pending is not None:
        loop._pending_notebook_reads[agent.id] = pending
    return await loop._build_self_monitoring_context(agent, "LaForge", runtime)


_OWN = "notebooks/LaForge/warp-coil.md"


async def test_every_notebook_read_names_the_ontology_department(tmp_path: Path) -> None:
    """The index preview, the read-back pull and the queued read all pass LaForge's department, engineering."""
    ontology = await _ontology(tmp_path)
    store = await _store(tmp_path)
    await store.write_notebook("LaForge", "warp-coil", "engineering notes on the warp coil", department="engineering")
    records = _Recording(store)

    result = await _self_monitoring(records, ontology, pending="warp-coil")

    assert records.calls == [
        ("read_entry", _OWN, "engineering"),  # the index preview
        ("search", "engineering", "engineering"),  # the read-back pull, which ran only for the Yeoman before
        ("read_entry", _OWN, "engineering"),  # the queued [READ_NOTEBOOK] read
    ]
    assert result["notebook_content"]["topic"] == "warp-coil"


#: name: (author, classification, department); every note sits in LaForge's own notebook directory.
_NOTES: dict[str, tuple[str, str, str]] = {
    "own-log": ("LaForge", "private", "engineering"),
    "handover": ("Barclay", "department", "engineering"),
    "loose-note": ("Barclay", "department", ""),
    "sickbay-note": ("Bones", "department", "medical"),
    "barclay-private": ("Barclay", "private", "engineering"),
}


@pytest.mark.parametrize(("topic", "before", "after"), [
    pytest.param("own-log", True, True, id="own-note"),
    pytest.param("handover", False, True, id="colleague-department-note"),
    pytest.param("loose-note", True, False, id="department-note-without-a-department"),
    pytest.param("sickbay-note", False, False, id="other-department-note"),
    pytest.param("barclay-private", False, False, id="colleague-private-note"),
])
async def test_a_queued_read_admits_what_the_department_rule_admits(
    tmp_path: Path, topic: str, before: bool, after: bool,
) -> None:
    """What LaForge's queued read returned with the department "" (before) and returns with the ontology's (after)."""
    ontology = await _ontology(tmp_path)
    store = await _store(tmp_path)
    for name, (author, classification, department) in _NOTES.items():
        await store.write_entry(
            author=author, path=f"notebooks/LaForge/{name}.md", content=f"engineering {name.upper()}-MARK",
            message=f"test note {name}", classification=classification, department=department, topic=name,
        )
    path = f"notebooks/LaForge/{topic}.md"
    marker = f"{topic.upper()}-MARK"
    # Before: the base passed LaForge's department as "" (no attribute), so this is what its read returned.
    assert (await store.read_entry(path, reader_id="LaForge", reader_department="") is not None) is before

    result = await _self_monitoring(store, ontology, pending=topic)

    shown = result.get("notebook_content") or {}
    assert (shown.get("topic") == topic and marker in shown.get("snippet", "")) is after
    if not after:
        assert marker not in repr(result)  # neither the queued read nor the pull showed it


@pytest.mark.parametrize("ontology", [None, _RaisingOntology()], ids=["no-ontology", "ontology-raises"])
async def test_without_an_ontology_department_the_reads_name_none(tmp_path: Path, ontology: Any) -> None:
    """D1: "" as every reader but the Yeoman had; no pull, and the own note is still read."""
    store = await _store(tmp_path)
    await store.write_notebook("LaForge", "warp-coil", "engineering notes on the warp coil", department="engineering")
    records = _Recording(store)

    result = await _self_monitoring(records, ontology, pending="warp-coil")

    assert records.calls == [("read_entry", _OWN, ""), ("read_entry", _OWN, "")]
    assert result["notebook_content"]["topic"] == "warp-coil"
