"""AD-1426 S1 (#2074): the belief-revision shadow ledger and the AD-554 divergence trigger.

The recorder writes the change ``contradict_entry`` would make for each divergent notebook pair and applies
nothing. Off (the default) builds nothing and creates no file.
"""

from __future__ import annotations

import ast
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import yaml

from probos.cognitive.belief_shadow import HOOK_CONTRADICT_ENTRY, BeliefShadowRecorder, build_belief_shadow
from probos.cognitive.belief_shadow_store import (
    BELIEF_SHADOW_DB,
    SCHEMA_VERSION,
    TRIGGER_AD554_DIVERGENCE,
    BeliefShadowRow,
    BeliefShadowStore,
)
from probos.config import BeliefRevisionConfig, ConfidenceConfig, SystemConfig
from probos.consensus.trust import TrustNetwork
from probos.knowledge.confidence_tracker import ConfidenceTracker
from probos.knowledge.records_store import RecordsStore
from probos.runtime import ProbOSRuntime
from probos.substrate.agent import BaseAgent

_COGNITIVE = Path(__file__).resolve().parents[1] / "src" / "probos" / "cognitive"
_ON = BeliefRevisionConfig(enabled=True)
_ANCHOR = "notebooks/Bones/warp-core.md"
_PEER = "notebooks/Reyes/warp-core.md"
_NOTE = "Observation.\n[NOTEBOOK warp-core]injector alignment drifted three percent overnight tolerance exceeded[/NOTEBOOK]"


def _records(root: Path, tracker: ConfidenceTracker | None = None) -> RecordsStore:
    cfg = MagicMock()
    cfg.repo_path = str(root)
    cfg.auto_commit = False
    (root / "notebooks").mkdir(parents=True, exist_ok=True)
    store = RecordsStore(cfg)
    if tracker is not None:
        store.set_confidence_tracker(tracker)
    return store


def _inspect(path: Path) -> tuple[int, list[str]]:
    db = sqlite3.connect(path)
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        tables = sorted(r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'"))
    finally:
        db.close()
    return version, tables


def _a_row() -> BeliefShadowRow:
    return BeliefShadowRow(1.0, TRIGGER_AD554_DIVERGENCE, HOOK_CONTRADICT_ENTRY, "record", _ANCHOR, "Bones", None, None, None, (_PEER,))


def _divergence(*matches: dict[str, Any]) -> dict[str, Any]:
    return {"divergence_detected": True, "divergence_topic": "warp-core", "divergence_matches": list(matches)}


def _match(path: Any, callsign: str, similarity: float = 0.1) -> dict[str, Any]:
    # "content" and "frontmatter" stand for what the scan holds before it strips them; neither may be stored
    return {"path": path, "callsign": callsign, "similarity": similarity, "content": "SECRET-BODY", "frontmatter": {"k": "SECRET-FM"}}


async def _recorder(root: Path, records: RecordsStore | None, *, now: float = 1_000.0) -> tuple[BeliefShadowRecorder, BeliefShadowStore]:
    store = BeliefShadowStore(db_path=str(root / BELIEF_SHADOW_DB), retention_days=90, wall_fn=lambda: now)
    assert await store.start() is True
    return BeliefShadowRecorder(store=store, records_store=records, wall_fn=lambda: now), store


async def _stored(data_dir: Path) -> list[BeliefShadowRow]:
    reader = BeliefShadowStore(db_path=str(data_dir / BELIEF_SHADOW_DB), retention_days=90)
    assert await reader.start() is True  # a version-1 file: accepted, nothing written
    return await reader.read()


# --- the flag and the store -------------------------------------------------------------------------------------


async def test_off_is_the_default_and_builds_nothing(tmp_path: Path) -> None:
    assert SystemConfig().belief_revision.enabled is False
    assert await build_belief_shadow(BeliefRevisionConfig(), data_dir=tmp_path, records_store=None) is None
    assert list(tmp_path.iterdir()) == []


async def test_on_builds_a_recorder_over_a_new_version_1_file(tmp_path: Path) -> None:
    unstarted = BeliefShadowStore(db_path=str(tmp_path / "unstarted.db"), retention_days=90)
    assert await unstarted.append([_a_row()]) == 0
    assert await unstarted.read() == []
    assert not (tmp_path / "unstarted.db").exists()
    recorder = await build_belief_shadow(_ON, data_dir=tmp_path, records_store=None)
    assert isinstance(recorder, BeliefShadowRecorder)
    version, tables = _inspect(tmp_path / BELIEF_SHADOW_DB)
    assert version == SCHEMA_VERSION == 1
    assert "belief_shadow_event" in tables


async def test_a_file_of_another_version_is_refused_and_left_unwritten(tmp_path: Path) -> None:
    path = tmp_path / BELIEF_SHADOW_DB
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 7")
    db.commit()
    db.close()
    assert await build_belief_shadow(_ON, data_dir=tmp_path, records_store=None) is None
    assert _inspect(path) == (7, [])


async def test_a_versionless_file_holding_another_schema_is_refused(tmp_path: Path) -> None:
    path = tmp_path / BELIEF_SHADOW_DB
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE foreign_rows (x INTEGER)")
    db.commit()
    db.close()
    store = BeliefShadowStore(db_path=str(path), retention_days=90)
    assert await store.start() is False
    assert store.ready is False
    assert _inspect(path) == (0, ["foreign_rows"])


# --- the confidence preview -------------------------------------------------------------------------------------


def test_a_preview_is_the_next_change_and_changes_nothing() -> None:
    tracker = ConfidenceTracker(ConfidenceConfig())
    tracker.initialize_entry("notebooks/a.md")

    def snapshot() -> dict[str, tuple[float, int, int]]:
        return {k: (v.confidence, v.confirmations, v.contradictions) for k, v in tracker.get_all_entries().items()}

    before = snapshot()
    assert tracker.preview_contradict("notebooks/a.md") == pytest.approx(0.25)
    assert tracker.preview_confirm("notebooks/a.md") == pytest.approx(0.65)
    assert tracker.preview_contradict("notebooks/untracked.md") == pytest.approx(0.25)
    assert snapshot() == before  # no change, and no entry for the untracked path
    assert tracker.contradict("notebooks/a.md") == pytest.approx(0.25)
    assert tracker.preview_contradict("notebooks/a.md") == pytest.approx(0.0)
    assert tracker.contradict("notebooks/a.md") == pytest.approx(0.0)
    assert tracker.confirm("notebooks/a.md") == pytest.approx(0.15)
    off = ConfidenceTracker(ConfidenceConfig(enabled=False))
    assert off.preview_contradict("x") == off.preview_confirm("x") == 0.5
    assert off.would_auto_supersede(0.0) is False


async def test_the_records_preview_reads_the_bound_tracker_and_is_none_without_one(tmp_path: Path) -> None:
    assert _records(tmp_path / "bare").preview_confidence_change("notebooks/a.md", contradict=True) is None
    records = _records(tmp_path / "bound", ConfidenceTracker(ConfidenceConfig()))
    assert records.preview_confidence_change("notebooks/a.md", contradict=True) == (0.5, pytest.approx(0.25), False)
    assert records.preview_confidence_change("notebooks/a.md", contradict=False) == (0.5, pytest.approx(0.65), False)
    await records.contradict_entry("notebooks/a.md")
    assert records.preview_confidence_change("notebooks/a.md", contradict=True) == (pytest.approx(0.25), 0.0, True)


# --- the recorder -----------------------------------------------------------------------------------------------


async def test_a_divergence_records_both_directions_with_trigger_evidence_holder_and_time(tmp_path: Path) -> None:
    tracker = ConfidenceTracker(ConfidenceConfig())
    recorder, store = await _recorder(tmp_path, _records(tmp_path / "records", tracker))
    other = "notebooks/Keiko/warp-core.md"
    written = await recorder.record_divergence(
        _divergence(_match(_PEER, "Reyes", 0.1), _match(other, "Keiko", 0.2)), anchor_path=_ANCHOR, anchor_holder="Bones",
    )
    rows = await store.read()
    assert written == 4 == len(rows)
    assert {(r.target_id, r.holder, r.evidence_ids) for r in rows} == {
        (_ANCHOR, "Bones", (_PEER,)), (_PEER, "Reyes", (_ANCHOR,)), (_ANCHOR, "Bones", (other,)), (other, "Keiko", (_ANCHOR,)),
    }
    for r in rows:
        assert (r.recorded_wall, r.trigger_kind, r.hook, r.target_kind) == (1_000.0, TRIGGER_AD554_DIVERGENCE, HOOK_CONTRADICT_ENTRY, "record")
        assert (r.confidence_before, r.would_auto_supersede) == (0.5, False)
        assert r.confidence_would_be == pytest.approx(0.25)
        assert r.detail["topic"] == "warp-core"
    assert sorted(r.detail["pair_similarity"] for r in rows) == [0.1, 0.1, 0.2, 0.2]
    assert tracker.get_all_entries() == {}  # nothing applied: no entry created or changed
    raw = (tmp_path / BELIEF_SHADOW_DB).read_bytes()
    assert b"SECRET-BODY" not in raw and b"SECRET-FM" not in raw


async def test_no_divergence_and_unusable_matches_record_nothing(tmp_path: Path) -> None:
    recorder, store = await _recorder(tmp_path, None)
    not_flagged = {**_divergence(_match(_PEER, "Reyes")), "divergence_detected": False}
    assert await recorder.record_divergence(not_flagged, anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    for unusable in (_match(_ANCHOR, "Bones"), _match("", "Nobody"), _match(None, "NoPath")):
        assert await recorder.record_divergence(_divergence(unusable), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert await store.read() == []
    # without a tracker the figures are unknown (NULL), not invented
    assert await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 2
    assert {(r.confidence_before, r.confidence_would_be, r.would_auto_supersede) for r in await store.read()} == {(None, None, None)}


async def test_each_write_deletes_rows_older_than_the_window(tmp_path: Path) -> None:
    clock = {"now": 10 * 86400.0}
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"])
    assert await store.start()
    recorder = BeliefShadowRecorder(store=store, records_store=None, wall_fn=lambda: clock["now"])
    await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones")
    clock["now"] += 2 * 86400.0
    await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones")
    assert {r.recorded_wall for r in await store.read()} == {12 * 86400.0}


class _SwitchFactory:
    """A ConnectionFactory that refuses to connect once ``refuse`` is set."""

    def __init__(self) -> None:
        self.refuse = False

    async def connect(self, db_path: str) -> Any:
        if self.refuse:
            raise OSError("AD-1426 test: the disk is gone")
        from probos.storage.sqlite_factory import default_factory

        return await default_factory.connect(db_path)


async def test_a_failed_write_is_logged_and_reported_as_zero_never_raised(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    factory = _SwitchFactory()
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, connection_factory=factory)
    assert await store.start()
    recorder = BeliefShadowRecorder(store=store, records_store=None)
    factory.refuse = True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.append([_a_row()]) == 0
        assert await recorder.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert "rows were not recorded: the store could not be opened" in caplog.text
    factory.refuse = False
    broken = MagicMock(spec=RecordsStore)
    broken.preview_confidence_change.side_effect = RuntimeError("AD-1426 test: the tracker broke")
    failing = BeliefShadowRecorder(store=store, records_store=broken)
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow"):
        assert await failing.record_divergence(_divergence(_match(_PEER, "Reyes")), anchor_path=_ANCHOR, anchor_holder="Bones") == 0
    assert "was not recorded in the belief shadow ledger" in caplog.text
    assert await store.read() == []


class _CloseRaises:
    def __init__(self, db: Any) -> None:
        self._db = db

    def __getattr__(self, name: str) -> Any:
        return getattr(self._db, name)

    async def close(self) -> None:
        await self._db.close()
        raise OSError("AD-1426 test: close failed")


class _CloseRaisesFactory:
    async def connect(self, db_path: str) -> Any:
        from probos.storage.sqlite_factory import default_factory

        return _CloseRaises(await default_factory.connect(db_path))


async def test_a_connection_that_fails_to_close_does_not_stop_start(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, connection_factory=_CloseRaisesFactory())
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.start() is True
    assert store.ready and "did not close cleanly" in caplog.text


async def test_a_connection_that_fails_to_close_still_reports_the_committed_rows(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = BeliefShadowStore(db_path=str(tmp_path / BELIEF_SHADOW_DB), retention_days=90, wall_fn=lambda: 1.0, connection_factory=_CloseRaisesFactory())
    assert await store.start() is True
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.belief_shadow_store"):
        assert await store.append([_a_row()]) == 1
    assert "did not close cleanly" in caplog.text
    assert len(await _stored(tmp_path)) == 1


# --- the proactive notebook path (the seam) ---------------------------------------------------------------------


def _seed_peer(root: Path) -> None:
    folder = root / "notebooks" / "Reyes"
    folder.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    front = {"author": "Reyes", "department": "engineering", "topic": "warp-core", "updated": now, "created": now,
             "classification": "department", "status": "draft"}
    body = "plasma conduit coolant flow nominal readings steady"
    (folder / "warp-core.md").write_text(f"---\n{yaml.dump(front, sort_keys=False)}---\n\n{body}", encoding="utf-8")


def _agent() -> Any:
    agent = MagicMock(spec=BaseAgent)
    agent.id = "bones-id"
    agent.callsign = "Bones"
    agent.agent_type = "medical"
    return agent


def _seam_runtime(records: RecordsStore, trust: TrustNetwork) -> Any:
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
    rt.trust_network = trust
    rt.ward_room_router = MagicMock()
    rt.ward_room_router.extract_endorsements = MagicMock(return_value=(None, []))
    return rt


async def _run_seam(root: Path, *, armed: bool, trust: TrustNetwork) -> tuple[Any, BeliefShadowRecorder | None, ConfidenceTracker]:
    from probos.proactive import ProactiveCognitiveLoop

    tracker = ConfidenceTracker(ConfidenceConfig())
    records = _records(root / "records", tracker)
    _seed_peer(root / "records")
    (root / "data").mkdir()
    recorder = await build_belief_shadow(_ON if armed else BeliefRevisionConfig(), data_dir=root / "data", records_store=records)
    rt = _seam_runtime(records, trust)
    loop = ProactiveCognitiveLoop(interval=60)
    loop.set_runtime(rt)
    loop.set_belief_shadow(recorder)
    await loop._extract_and_execute_actions(_agent(), _NOTE)
    return rt, recorder, tracker


def _emitted(rt: Any) -> list[tuple[Any, ...]]:
    out = []
    for call in rt.emit_event.call_args_list:
        event = call.args[0] if call.args else None
        out.append((type(event).__name__, tuple(getattr(event, "agents", ()) or ()), getattr(event, "topic", None), getattr(event, "similarity", None)))
    return out


async def test_the_notebook_seam_records_the_divergence_and_moves_no_trust_and_no_confidence(tmp_path: Path) -> None:
    trust = TrustNetwork()
    for agent_id in ("bones-id", "reyes-id"):
        trust.create_with_prior(agent_id, 3.0, 2.0)
    raw_before, events_before = trust.raw_scores(), len(trust.get_recent_events())
    rt, recorder, tracker = await _run_seam(tmp_path, armed=True, trust=trust)
    assert recorder is not None
    assert ("DivergenceDetectedEvent", ("Bones", "Reyes"), "warp-core") in [e[:3] for e in _emitted(rt)]
    rows = await _stored(tmp_path / "data")
    assert {(r.target_id, r.holder, r.evidence_ids) for r in rows} == {(_ANCHOR, "Bones", (_PEER,)), (_PEER, "Reyes", (_ANCHOR,))}
    assert {(r.trigger_kind, r.confidence_before, r.would_auto_supersede) for r in rows} == {(TRIGGER_AD554_DIVERGENCE, 0.5, False)}
    assert trust.raw_scores() == raw_before  # Watchman rule 5
    assert len(trust.get_recent_events()) == events_before
    assert tracker.get_all_entries() == {}  # shadow: no confidence entry created or changed


async def test_off_the_same_seam_writes_no_file_and_emits_what_armed_emits(tmp_path: Path) -> None:
    armed_rt, _, _ = await _run_seam(tmp_path / "armed", armed=True, trust=TrustNetwork())
    off_rt, recorder, _ = await _run_seam(tmp_path / "off", armed=False, trust=TrustNetwork())
    assert recorder is None
    assert list((tmp_path / "off" / "data").iterdir()) == []
    assert _emitted(off_rt) == _emitted(armed_rt) != []
    keys = ("callsign", "topic_slug", "content", "department", "classification")  # metrics may hold per-run mock values
    written = [{k: rt._records_store.write_notebook.call_args.kwargs[k] for k in keys} for rt in (off_rt, armed_rt)]
    assert written[0] == written[1]


# --- trust neutrality and reset ---------------------------------------------------------------------------------


def test_the_new_modules_reach_no_trust_or_confidence_writer() -> None:
    writers = {"record_outcome", "record_outcome_once", "confirm_entry", "contradict_entry", "confirm", "contradict", "update_episode_metadata"}
    for name in ("belief_shadow.py", "belief_shadow_store.py"):
        tree = ast.parse((_COGNITIVE / name).read_text(encoding="utf-8"))
        modules = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        modules |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not any(m.startswith("probos.consensus") for m in modules), name
        called = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
        assert not called & writers, (name, called & writers)


def test_recommissioning_removes_the_ledger_and_a_soft_reset_keeps_it() -> None:
    from probos.__main__ import RESET_TIERS, _file_purpose

    assert BELIEF_SHADOW_DB in RESET_TIERS[2]["files"]
    assert BELIEF_SHADOW_DB not in RESET_TIERS[1]["files"]
    assert _file_purpose(BELIEF_SHADOW_DB) == "Belief revision shadow ledger"
