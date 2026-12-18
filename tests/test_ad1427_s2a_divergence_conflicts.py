"""AD-1427 S2a (#2075): an AD-554 notebook divergence held as a belief conflict in both agents' working memory.

Armed (``belief_revision.open_conflicts_enabled``), the proactive notebook path holds the conflict in the working
memory of both agents of each divergent pair before the divergence alert is checked, and each agent is shown it. Off
(the default) nothing is held, and the notebook path, the onboarding wire and the restore give what they gave before.
"""

from __future__ import annotations

import ast
import logging
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import yaml
from pydantic import ValidationError

from probos.agent_onboarding import AgentOnboardingService
from probos.bridge_alerts import BridgeAlertService, divergence_dedup_key
from probos.cognitive import divergence_conflicts as dc
from probos.cognitive import open_conflicts as oc
from probos.cognitive.agent_working_memory import AgentWorkingMemory
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.divergence_conflicts import (
    DivergenceConflicts,
    HeldReport,
    apply_held_conflicts_switch,
    build_divergence_conflicts,
)
from probos.cognitive.open_conflicts import ConflictClaim, HoldOutcome, conflict_id
from probos.config import BeliefRevisionConfig, PoolConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.knowledge.records_store import RecordsStore
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.startup import finalize as finalize_module
from probos.substrate.agent import BaseAgent
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState

_SRC = Path(__file__).absolute().parents[1] / "src" / "probos"  # absolute(): the public-text scan rejects the other method's name
_ANCHOR = "notebooks/Bones/warp-core.md"
_PEER = "notebooks/Reyes/warp-core.md"
_EZRI = "notebooks/Ezri/warp-core.md"
_NOTE = "Observation.\n[NOTEBOOK warp-core]injector alignment drifted three percent overnight tolerance exceeded[/NOTEBOOK]"
_KEY = "divergence:Bones:Reyes:warp-core"
_OUT = object()  # a key left out of a match


def _config(armed: bool) -> SystemConfig:
    return SystemConfig(belief_revision=BeliefRevisionConfig(open_conflicts_enabled=armed))


def _crew(agent_id: str, callsign: str, *, alive: bool = True, memory: Any = None) -> SimpleNamespace:
    return SimpleNamespace(
        id=agent_id, callsign=callsign, agent_type="crew", pool="crew", is_alive=alive,
        working_memory=AgentWorkingMemory(show_held_conflicts=True) if memory is None else memory,
    )


async def _registry(*agents: Any) -> AgentRegistry:
    registry = AgentRegistry()
    for agent in agents:
        await registry.register(agent)
    return registry


def _divergence(*matches: Any, topic: Any = "warp-core", agents: tuple[str, ...] = ("Bones", "Reyes")) -> dict[str, Any]:
    return {"divergence_detected": True, "divergence_topic": topic, "divergence_agents": list(agents), "divergence_matches": list(matches)}


def _match(path: Any = _PEER, callsign: Any = "Reyes") -> dict[str, Any]:
    return {k: v for k, v in {"path": path, "callsign": callsign, "similarity": 0.1}.items() if v is not _OUT}


def _held(*crew: SimpleNamespace) -> list[int]:
    return [len(member.working_memory.held_conflicts) for member in crew]


# --- the notebook seam: the AD-1426 S1 harness (test_ad1426_s1_belief_shadow.py:285-335) ---------------------------


def _seed_peer(root: Path) -> None:
    folder = root / "notebooks" / "Reyes"
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    front = {"author": "Reyes", "department": "engineering", "topic": "warp-core", "updated": now, "created": now,
             "classification": "department", "status": "draft"}
    body = "plasma conduit coolant flow nominal readings steady"
    (folder / "warp-core.md").write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


class _AlertCheck:
    """Stands in for ``BridgeAlertService`` at the seam: keeps each scan and what each memory held when it was checked."""

    def __init__(self, memories: list[AgentWorkingMemory]) -> None:
        self._memories = memories
        self.calls: list[dict[str, Any]] = []
        self.held_at_check: list[list[int]] = []

    def check_divergence(self, divergence_data: dict[str, Any]) -> list[Any]:
        self.calls.append(divergence_data)
        self.held_at_check.append([len(memory.held_conflicts) for memory in self._memories])
        return []

    def record_divergence_post(self, alert: Any, thread_id: str | None) -> None:
        raise AssertionError("this stand-in raises no alert, so no post is reported")


class _BrokenRegistry:
    def all(self) -> list[Any]:
        raise RuntimeError("AD-1427 test: the registry read failed")


def _seam_runtime(records: RecordsStore, alerts: _AlertCheck) -> Any:
    rt = MagicMock(spec=ProbOSRuntime)
    records.write_notebook = AsyncMock(return_value=_ANCHOR)  # type: ignore[method-assign]
    records.check_notebook_similarity = AsyncMock(return_value={  # type: ignore[method-assign]
        "action": "write", "reason": "no_existing_entry", "existing_path": None, "existing_content": None,
        "similarity": 0.0, "revision": 0, "created_iso": None, "updated_iso": None, "existing_metrics": {},
    })
    rt._records_store = records  # the real AD-554 scan runs over the seeded peer notebook
    rt.config = SystemConfig()
    rt.ontology = MagicMock()
    rt.ontology.get_agent_department = MagicMock(return_value="medical")
    rt.ward_room = MagicMock()
    rt.ward_room.get_endorsements_for = AsyncMock(return_value=[])
    rt.trust_network = TrustNetwork()
    rt.ward_room_router = MagicMock()
    rt.ward_room_router.extract_endorsements = MagicMock(return_value=(None, []))
    rt.bridge_alerts = alerts
    return rt


def _author() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "bones-id"
    agent.callsign = "Bones"
    agent.agent_type = "medical"
    return agent


async def _run_seam(root: Path, *, armed: bool, broken: bool = False) -> tuple[Any, _AlertCheck, list[SimpleNamespace]]:
    from probos.proactive import ProactiveCognitiveLoop

    cfg = MagicMock()
    cfg.repo_path = str(root / "records")
    cfg.auto_commit = False
    (root / "records" / "notebooks").mkdir(parents=True, exist_ok=True)
    records = RecordsStore(cfg)
    _seed_peer(root / "records")
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    alerts = _AlertCheck([member.working_memory for member in crew])
    rt = _seam_runtime(records, alerts)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    if broken:
        loop.set_divergence_conflicts(DivergenceConflicts(registry=_BrokenRegistry()))  # type: ignore[arg-type]
    else:
        loop.set_divergence_conflicts(build_divergence_conflicts(_config(armed).belief_revision, registry=await _registry(*crew)))
    await loop._extract_and_execute_actions(_author(), _NOTE)
    return rt, alerts, crew


def _emitted(rt: Any) -> list[tuple[Any, ...]]:
    out = []
    for call in rt.emit_event.call_args_list:
        event = call.args[0] if call.args else None
        out.append((type(event).__name__, tuple(getattr(event, "agents", ()) or ()), getattr(event, "topic", None), getattr(event, "similarity", None)))
    return out


def _scan(call: dict[str, Any]) -> tuple[Any, ...]:
    return (tuple(call["divergence_agents"]), call["divergence_topic"], tuple(m["path"] for m in call["divergence_matches"]))


async def test_armed_the_notebook_seam_holds_the_pair_for_both_agents_before_the_alert_check_and_each_is_shown_it(
    tmp_path: Path,
) -> None:
    rt, alerts, (bones, reyes) = await _run_seam(tmp_path, armed=True)
    assert alerts.held_at_check == [[1, 1]]  # both held when check_divergence ran: S3's hold reads them there
    [mine] = bones.working_memory.held_conflicts.held()
    [theirs] = reyes.working_memory.held_conflicts.held()
    assert mine.conflict_id == conflict_id("bones-id", "warp-core", (_ANCHOR,), (_PEER,))
    assert theirs.conflict_id == conflict_id("reyes-id", "warp-core", (_PEER,), (_ANCHOR,))
    assert mine.own == ConflictClaim("notebook entry of Bones", "ship_records", (_ANCHOR,))
    assert mine.other == ConflictClaim("notebook entry of Reyes", "ship_records", (_PEER,))
    assert (theirs.own, theirs.other) == (mine.other, mine.own)
    assert mine.divergence_key == theirs.divergence_key == _KEY == divergence_dedup_key(alerts.calls[0])
    assert mine.settles_by == theirs.settles_by == dc.SETTLES_BY
    assert ("DivergenceDetectedEvent", ("Bones", "Reyes"), "warp-core") in [e[:3] for e in _emitted(rt)]
    shown = CognitiveAgent._sensorium_working_memory(SimpleNamespace(_working_memory=bones.working_memory), {})
    assert oc.HEADER in shown
    assert (
        f'[{mine.conflict_id}] warp-core: yours "notebook entry of Bones" (ship_records, 1 src) vs '
        f'"notebook entry of Reyes" (ship_records, 1 src); settles by: checking both entries\' sources (held '
    ) in shown


async def test_off_the_same_seam_holds_nothing_and_emits_and_checks_what_armed_does(tmp_path: Path) -> None:
    armed_rt, armed_alerts, _ = await _run_seam(tmp_path / "armed", armed=True)
    off_rt, off_alerts, crew = await _run_seam(tmp_path / "off", armed=False)
    assert _held(*crew) == [0, 0]
    assert off_alerts.held_at_check == [[0, 0]]
    assert _emitted(off_rt) == _emitted(armed_rt) != []
    assert [_scan(call) for call in off_alerts.calls] == [_scan(call) for call in armed_alerts.calls] != []


async def test_a_holder_that_fails_inside_leaves_the_event_and_the_alert_check_as_when_off(tmp_path: Path, caplog: Any) -> None:
    off_rt, off_alerts, _ = await _run_seam(tmp_path / "off", armed=False)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.divergence_conflicts"):
        broken_rt, broken_alerts, crew = await _run_seam(tmp_path / "broken", armed=True, broken=True)
    assert "was not held in working memory" in caplog.text
    assert _held(*crew) == [0, 0]
    assert _emitted(broken_rt) == _emitted(off_rt) != []
    assert len(broken_alerts.calls) == len(off_alerts.calls) == 1


async def test_the_same_scan_again_is_unchanged_for_both_agents_and_the_report_says_so(tmp_path: Path) -> None:
    _, alerts, crew = await _run_seam(tmp_path, armed=True)
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(alerts.calls[0], anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.UNCHANGED))
    assert report.unchanged is True and report.divergence_key == _KEY
    assert (report.skipped, report.unmatched, report.refused, report.past_limit) == (0, 0, 0, 0)
    assert _held(*crew) == [1, 1]
    assert HeldReport().unchanged is False  # nothing held is not "unchanged"


async def test_a_later_scan_with_fewer_peers_reports_its_own_key_and_an_unchanged_entry_keeps_the_key_that_added_it() -> None:
    """Review round 1: S3 reads each scan's report; an entry's key is the key of the scan that added or renewed it."""
    bones, ezri, reyes = _crew("bones-id", "Bones"), _crew("ezri-id", "Ezri"), _crew("reyes-id", "Reyes")
    holder = DivergenceConflicts(registry=await _registry(bones, ezri, reyes))
    wide = "divergence:Bones:Ezri:Reyes:warp-core"
    first = holder.hold_from_divergence(
        _divergence(_match(path=_EZRI, callsign="Ezri"), _match(), agents=("Bones", "Ezri", "Reyes")),
        anchor_path=_ANCHOR, anchor_holder="Bones",
    )
    assert first.divergence_key == wide
    assert [outcome for _, outcome in first.outcomes] == [HoldOutcome.ADDED] * 4
    # Ezri's entry now agrees with Bones: the next scan finds Reyes only, and its alert has the two-agent key.
    second = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert second.divergence_key == _KEY != wide
    assert second.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.UNCHANGED))
    assert second.unchanged is True  # what S3 reads for this scan's alert
    [theirs] = reyes.working_memory.held_conflicts.held()
    assert theirs.divergence_key == wide  # S1's unchanged hold keeps the stored key
    assert [entry.divergence_key for entry in bones.working_memory.held_conflicts.held()] == [wide, wide]
    assert _held(bones, ezri, reyes) == [2, 1, 1]  # this slice lets go of no pair: settling is slice 2b's
    reyes.working_memory.held_conflicts.settle(theirs.conflict_id, kept="own")
    third = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert third.outcomes == (("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.RENEWED))
    assert third.unchanged is False
    [renewed] = reyes.working_memory.held_conflicts.held()
    assert renewed.conflict_id == theirs.conflict_id and renewed.divergence_key == _KEY  # renewed: this scan's key


# --- the shared key: the base's formula (bridge_alerts.py:884-892) ----------------------------------------------------


@pytest.mark.parametrize(("data", "expected"), [
    ({"divergence_topic": "warp-core", "divergence_agents": ["Reyes", "Bones"]}, "divergence:Bones:Reyes:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Reyes", "Bones", "Reyes", "Ezri"]}, "divergence:Bones:Ezri:Reyes:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Bones"]}, "divergence:unknown:warp-core"),
    ({"divergence_topic": "warp-core", "divergence_agents": ["Bones", "Bones"]}, "divergence:Bones:warp-core"),
    ({"divergence_agents": ["Bones", "Reyes"]}, "divergence:Bones:Reyes:unknown"),
    ({"divergence_topic": "", "divergence_agents": []}, "divergence:unknown:"),
], ids=["two", "four-with-a-repeat", "one", "one-twice", "no-topic-key", "empty-topic-no-agents"])
def test_the_key_is_the_key_check_divergence_gives_the_alert(data: dict[str, Any], expected: str) -> None:
    assert divergence_dedup_key(data) == expected
    [alert] = BridgeAlertService().check_divergence({"divergence_detected": True, **data})
    assert alert.dedup_key == expected


# --- inputs (rule e) ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("scan", [
    {"divergence_detected": False, "divergence_topic": "warp-core", "divergence_matches": [_match()]},
    {"divergence_topic": "warp-core", "divergence_matches": [_match()]},
    None,
    ["divergence_detected"],
    {"divergence_detected": True, "divergence_topic": "warp-core", "divergence_matches": 5},
], ids=["not-detected", "no-flag", "none", "a-list", "matches-not-iterable"])
async def test_no_divergence_or_an_unreadable_scan_gives_an_empty_report_and_holds_nothing(scan: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    assert holder.hold_from_divergence(scan, anchor_path=_ANCHOR, anchor_holder="Bones") == HeldReport()
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize("match", [
    None, _PEER, 7, _match(path=_OUT), _match(path=""), _match(path="   "), _match(path=3), _match(path=_ANCHOR),
    _match(path=f"  {_ANCHOR} "), _match(callsign=""), _match(callsign=None), _match(callsign=" bones "),
], ids=[
    "none", "a-str", "an-int", "no-path", "empty-path", "blank-path", "int-path", "the-anchor-path",
    "the-anchor-path-padded", "empty-callsign", "none-callsign", "the-anchor-holder",
])
async def test_a_match_that_is_not_a_usable_pair_is_skipped_and_holds_nothing(match: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(_divergence(match), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert (report.outcomes, report.skipped, report.unmatched, report.refused, report.past_limit) == ((), 1, 0, 0, 0)
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize(("anchor_path", "anchor_holder"), [
    ("", "Bones"), (None, "Bones"), (_ANCHOR, "  "), (_ANCHOR, 5),
], ids=["empty-path", "none-path", "blank-holder", "int-holder"])
async def test_an_unusable_anchor_skips_every_pair(anchor_path: Any, anchor_holder: Any) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(
        _divergence(_match(), _match(path="notebooks/Reyes/other.md")), anchor_path=anchor_path, anchor_holder=anchor_holder,
    )
    assert (report.outcomes, report.skipped) == ((), 2)
    assert _held(*crew) == [0, 0]


@pytest.mark.parametrize("peer_side", ["absent", "not-alive", "no-working-memory", "two-agents"])
async def test_a_side_whose_callsign_names_no_single_live_agent_with_working_memory_is_unmatched(peer_side: str) -> None:
    bones = _crew("bones-id", "Bones")
    others = {
        "absent": [],
        "not-alive": [_crew("reyes-id", "Reyes", alive=False)],
        "no-working-memory": [_crew("reyes-id", "Reyes", memory=SimpleNamespace(held_conflicts=None))],
        "two-agents": [_crew("reyes-id", "Reyes"), _crew("reyes-2", " REYES ")],
    }[peer_side]
    holder = DivergenceConflicts(registry=await _registry(bones, *others))
    report = holder.hold_from_divergence(_divergence(_match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (("bones-id", HoldOutcome.ADDED),)
    assert (report.unmatched, report.skipped, report.refused) == (1, 0, 0)
    assert all(len(o.working_memory.held_conflicts) == 0 for o in others if isinstance(o.working_memory, AgentWorkingMemory))


@pytest.mark.parametrize(("topic", "path"), [
    (None, _PEER), ("", _PEER), ("   ", _PEER), (7, _PEER), ("warp-core", "notebooks/Reyes/" + "x" * 300 + ".md"),
], ids=["topic-none", "topic-empty", "topic-blank", "topic-int", "path-too-long"])
async def test_a_side_whose_hold_raises_value_error_is_refused_and_stores_nothing(topic: Any, path: str) -> None:
    crew = [_crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")]
    holder = DivergenceConflicts(registry=await _registry(*crew))
    report = holder.hold_from_divergence(_divergence(_match(path=path), topic=topic), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert (report.outcomes, report.refused, report.skipped, report.unmatched) == ((), 2, 0, 0)
    assert _held(*crew) == [0, 0]


async def test_a_key_longer_than_the_stored_limit_is_left_off_and_the_topic_is_cut_to_the_stored_limit() -> None:
    bones, reyes = _crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")
    holder = DivergenceConflicts(registry=await _registry(bones, reyes))
    topic = "t" * 600
    report = holder.hold_from_divergence(_divergence(_match(), topic=topic), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.divergence_key == f"divergence:Bones:Reyes:{topic}"
    assert len(report.divergence_key) > oc.MAX_DIVERGENCE_KEY_CHARS
    assert [outcome for _, outcome in report.outcomes] == [HoldOutcome.ADDED, HoldOutcome.ADDED]
    [entry] = bones.working_memory.held_conflicts.held()
    assert entry.divergence_key is None and entry.topic == "t" * oc.MAX_TOPIC_CHARS


async def test_a_repeated_match_is_unchanged_and_a_full_store_reports_full_without_raising() -> None:
    bones, reyes = _crew("bones-id", "Bones"), _crew("reyes-id", "Reyes")
    for index in range(oc.MAX_ENTRIES):
        reyes.working_memory.held_conflicts.hold("reyes-id", f"topic {index}", ConflictClaim("a"), ConflictClaim("b"))
    holder = DivergenceConflicts(registry=await _registry(bones, reyes))
    report = holder.hold_from_divergence(_divergence(_match(), _match()), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert report.outcomes == (
        ("bones-id", HoldOutcome.ADDED), ("reyes-id", HoldOutcome.FULL),
        ("bones-id", HoldOutcome.UNCHANGED), ("reyes-id", HoldOutcome.FULL),
    )
    assert _held(bones, reyes) == [1, oc.MAX_ENTRIES]


# --- bounds (rules f and g): 240 agents and 40 matches, four times the sizes expected -------------------------------


async def test_at_four_times_the_expected_size_one_registry_read_and_two_holds_per_pair_up_to_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    crew = [_crew(f"id-{index}", f"Crew{index}") for index in range(240)]
    registry = await _registry(*crew)
    reads: list[int] = []
    holds: list[int] = []
    read_all = registry.all
    original_hold = oc.HeldConflicts.hold

    def counting_all() -> list[Any]:
        reads.append(1)
        return read_all()

    def counting_hold(self: Any, *args: Any, **kwargs: Any) -> Any:
        holds.append(1)
        return original_hold(self, *args, **kwargs)

    monkeypatch.setattr(registry, "all", counting_all)
    monkeypatch.setattr(oc.HeldConflicts, "hold", counting_hold)
    matches = [_match(path=f"notebooks/Crew{index}/warp-core.md", callsign=f"Crew{index}") for index in range(1, 41)]
    report = DivergenceConflicts(registry=registry).hold_from_divergence(
        _divergence(*matches, agents=tuple(f"Crew{index}" for index in range(41))),
        anchor_path="notebooks/Crew0/warp-core.md", anchor_holder="Crew0",
    )
    assert len(reads) == 1
    assert len(holds) == 2 * dc.MAX_PAIRS == 64
    assert report.past_limit == 40 - dc.MAX_PAIRS
    assert len(crew[0].working_memory.held_conflicts) == oc.MAX_ENTRIES  # the anchor's store fills at its limit
    assert sum(outcome is HoldOutcome.FULL for _, outcome in report.outcomes) == dc.MAX_PAIRS - oc.MAX_ENTRIES


# --- the switch: the wire site, the restore site and the startup order ----------------------------------------------


class _MindedScout(BaseAgent):
    """A crew agent whose working memory is built as ``cognitive_agent.py:1571`` builds it, with no config."""

    agent_type = "scout"

    def __init__(self, pool: str = "default", **kwargs: Any) -> None:
        super().__init__(pool, **kwargs)
        self._working_memory = AgentWorkingMemory()

    @property
    def working_memory(self) -> AgentWorkingMemory:
        return self._working_memory

    async def perceive(self, intent: Any) -> dict[str, Any]:
        return {}

    async def decide(self, observation: Any) -> dict[str, Any]:
        return {}

    async def act(self, decision: Any) -> dict[str, Any]:
        return {"success": True}

    async def report(self, result: Any) -> Any:
        return result

    async def handle_intent(self, intent: Any) -> None:
        return None


def _pool(config: SystemConfig) -> tuple[ResourcePool, AgentOnboardingService, AgentRegistry]:
    """The AD-1273 harness (test_ad1273_agent_rehydration.py:103-160): a real pool, spawner and onboarding service."""
    config.onboarding.enabled = False
    config.onboarding.naming_ceremony = False
    config.orientation.enabled = False
    registry = AgentRegistry()
    spawner = AgentSpawner(registry)
    spawner.register_template("scout", _MindedScout)
    trust = MagicMock()
    trust.get_score.return_value = 0.5
    callsigns = MagicMock()
    callsigns.get_callsign.return_value = ""
    onboarding = AgentOnboardingService(
        callsign_registry=callsigns, capability_registry=MagicMock(), gossip=MagicMock(),
        intent_bus=IntentBus(SignalManager()), trust_network=trust, event_log=MagicMock(log=AsyncMock()),
        identity_registry=None, ontology=None, event_emitter=MagicMock(), config=config, llm_client=None,
        registry=registry, ward_room=None, acm=None,
    )
    pool = ResourcePool(
        name="scouts", agent_type="scout", spawner=spawner, registry=registry,
        config=PoolConfig(default_pool_size=1, min_pool_size=1, max_pool_size=4), target_size=1,
        on_agent_spawned=onboarding.wire_agent, on_agent_removing=onboarding.unwire_agent,
    )
    return pool, onboarding, registry


@pytest.mark.parametrize("armed", [True, False])
async def test_wire_agent_sets_the_switch_at_boot_and_on_the_recycled_replacement(armed: bool) -> None:
    pool, onboarding, registry = _pool(_config(armed))
    await pool.start()
    try:
        [agent] = registry.get_by_pool("scouts")
        assert agent.working_memory.show_held_conflicts is False  # built with no config
        await onboarding.wire_agent(agent)  # the boot path: create_pool wires after pool.start (runtime.py:2762-2768)
        assert agent.working_memory.show_held_conflicts is armed
        agent.state = AgentState.DEGRADED
        await pool.check_health()  # the recycle path wires the replacement through on_agent_spawned
        replacement = registry.get(agent.id)
        assert replacement is not None and replacement is not agent
        assert replacement.working_memory is not agent.working_memory
        assert replacement.working_memory.show_held_conflicts is armed
    finally:
        await pool.stop()


def test_the_switch_reads_no_config_for_an_agent_without_working_memory_and_arms_only_on_true() -> None:
    no_config: Any = SimpleNamespace()  # reading belief_revision from it raises AttributeError
    assert apply_held_conflicts_switch(MagicMock(), no_config) is False
    assert apply_held_conflicts_switch(SimpleNamespace(), no_config) is False
    agent = SimpleNamespace(working_memory=AgentWorkingMemory())
    assert apply_held_conflicts_switch(agent, MagicMock()) is True  # its flag is a MagicMock: truthy, not True
    assert agent.working_memory.show_held_conflicts is False
    assert apply_held_conflicts_switch(agent, _config(True)) is True
    assert agent.working_memory.show_held_conflicts is True


async def test_after_the_stasis_restore_the_switch_is_set_from_the_flag(caplog: Any) -> None:
    old = AgentWorkingMemory(show_held_conflicts=True)
    old.held_conflicts.hold("bones-id", "warp-core", ConflictClaim("x", source_ids=(_ANCHOR,)), ConflictClaim("y", source_ids=(_PEER,)))
    restored = AgentWorkingMemory.from_dict(old.to_dict(), stale_threshold_seconds=86400.0)
    assert restored.show_held_conflicts is False and len(restored.held_conflicts) == 1  # from_dict builds it off
    plain = SimpleNamespace(id="plain", callsign="", agent_type="plain", pool="plain", is_alive=True)  # no working memory
    runtime = SimpleNamespace(registry=await _registry(_crew("bones-id", "Bones", memory=restored), plain))
    assert finalize_module._apply_held_conflicts_switch(runtime=runtime, config=_config(True)) == 1
    assert restored.show_held_conflicts is True
    assert finalize_module._apply_held_conflicts_switch(runtime=runtime, config=_config(False)) == 1
    assert restored.show_held_conflicts is False
    with caplog.at_level(logging.WARNING, logger="probos.startup.finalize"):
        assert finalize_module._apply_held_conflicts_switch(runtime=SimpleNamespace(), config=_config(True)) == 0
    assert "the held-conflict switch was not set" in caplog.text


def _calls_in_finalize_startup() -> list[tuple[int, str, str]]:
    """``(line, owner name, callee name)`` for every call inside ``finalize_startup``, parsed from bytes."""
    tree = ast.parse((_SRC / "startup" / "finalize.py").read_bytes())
    target = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "finalize_startup")
    calls: list[tuple[int, str, str]] = []
    for node in ast.walk(target):
        if isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute):
                calls.append((node.lineno, func.value.id if isinstance(func.value, ast.Name) else "", func.attr))
            elif isinstance(func, ast.Name):
                calls.append((node.lineno, "", func.id))
    return sorted(calls)


def test_startup_sets_the_switch_after_the_restore_and_attaches_the_holder_before_the_loop_starts() -> None:
    """Source scan of production source (a shared contract), parsed from bytes."""
    calls = _calls_in_finalize_startup()
    switches = [line for line, _, name in calls if name == "_apply_held_conflicts_switch"]
    restores = [line for line, _, name in calls if name == "from_dict"]
    cognition = [line for line, _, name in calls if name == "_start_working_memory_cognition"]
    attaches = [line for line, _, name in calls if name == "set_divergence_conflicts"]
    starts = [line for line, owner, name in calls if (owner, name) == ("proactive_loop", "start")]
    assert (len(switches), len(cognition), len(attaches), len(starts)) == (1, 1, 1, 1) and restores
    assert max(restores) < switches[0] < cognition[0]
    assert attaches[0] < starts[0]


def test_the_flag_is_off_by_default_builds_nothing_off_and_refuses_a_non_boolean() -> None:
    assert SystemConfig().belief_revision.open_conflicts_enabled is False
    assert build_divergence_conflicts(BeliefRevisionConfig(), registry=AgentRegistry()) is None
    armed = build_divergence_conflicts(BeliefRevisionConfig(open_conflicts_enabled=True), registry=AgentRegistry())
    assert isinstance(armed, DivergenceConflicts)
    with pytest.raises(ValidationError):
        BeliefRevisionConfig(open_conflicts_enabled="maybe")
