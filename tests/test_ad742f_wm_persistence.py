"""AD-742f: SQLite persistence for VisionWorkingMemory ring buffers."""
from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path

import pytest

from probos.perception.consumer import (
    _WORKING_MEMORIES,
    get_or_create_working_memory,
    reset_working_memories_for_tests,
    set_working_memory_store,
)
from probos.perception.working_memory import VisionObservation, VisionWorkingMemory
from probos.perception.wm_store import WorkingMemoryStore


@pytest.fixture(autouse=True)
def _reset_module_state():
    reset_working_memories_for_tests()
    yield
    reset_working_memories_for_tests()


def _make_obs(*, ts: float = 0.0, desc: str = "a frame", ref: str = "deadbeef") -> VisionObservation:
    return VisionObservation(
        timestamp=ts,
        attachment_ref=ref,
        description=desc,
        novelty_score=0.5,
        subject_identity="captain",
        session_id="sess-1",
    )


def test_store_init_creates_schema(tmp_path: Path) -> None:
    db_path = tmp_path / "wm.db"
    store = WorkingMemoryStore(db_path)
    assert store.available is True
    # Verify the table exists via PRAGMA table_info.
    with sqlite3.connect(db_path) as conn:
        cols = list(conn.execute("PRAGMA table_info(vision_observations)"))
    col_names = {row[1] for row in cols}
    assert {"agent_id", "timestamp", "attachment_ref", "description",
            "novelty_score", "subject_identity", "session_id"} <= col_names


def test_append_persists_and_loads(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    obs = _make_obs(ts=time.time(), desc="captain at desk")
    store.append("agent-x", obs, capacity=8)
    wm = VisionWorkingMemory(capacity=8, store=store, agent_id="agent-x")
    entries = wm.entries()
    assert len(entries) == 1
    assert entries[0].description == "captain at desk"
    assert entries[0].subject_identity == "captain"


def test_load_respects_capacity_cap(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    for i in range(12):
        store.append("agent-x", _make_obs(ts=float(i), desc=f"frame {i}"), capacity=64)
    rows = store.load_for_agent("agent-x", capacity=8)
    assert len(rows) == 8
    # Newest 8 by timestamp (4..11), loaded oldest-first -> newest-last.
    assert [r.description for r in rows] == [f"frame {i}" for i in range(4, 12)]


def test_append_evicts_oldest_beyond_capacity(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    wm = VisionWorkingMemory(capacity=8, store=store, agent_id="agent-y")
    for i in range(12):
        wm.append(_make_obs(ts=float(i), desc=f"frame {i}"))
    # Construct a fresh WM and verify only the newest 8 are persisted.
    wm2 = VisionWorkingMemory(capacity=8, store=store, agent_id="agent-y")
    entries = wm2.entries()
    assert len(entries) == 8
    assert [e.description for e in entries] == [f"frame {i}" for i in range(4, 12)]


def test_clear_for_agent_isolated(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    store.append("agent-a", _make_obs(ts=1.0, desc="a-frame"), capacity=8)
    store.append("agent-b", _make_obs(ts=2.0, desc="b-frame"), capacity=8)
    store.clear_for_agent("agent-a")
    assert store.load_for_agent("agent-a", capacity=8) == []
    rows_b = store.load_for_agent("agent-b", capacity=8)
    assert len(rows_b) == 1
    assert rows_b[0].description == "b-frame"


def test_unavailable_store_honest_degrade(tmp_path: Path, caplog) -> None:
    # Construct store at a path under a NON-DIRECTORY existing file -> mkdir fails.
    blocker = tmp_path / "block.txt"
    blocker.write_text("not a directory")
    bad_path = blocker / "sub" / "wm.db"
    with caplog.at_level(logging.WARNING):
        store = WorkingMemoryStore(bad_path)
    assert store.available is False
    # A WM with an unavailable store still functions as in-memory ring.
    wm = VisionWorkingMemory(capacity=4, store=store, agent_id="agent-x")
    obs = _make_obs(ts=1.0)
    wm.append(obs)
    assert len(wm.entries()) == 1


def test_wm_without_store_in_memory_only(tmp_path: Path) -> None:
    wm = VisionWorkingMemory(capacity=4, store=None, agent_id="")
    wm.append(_make_obs(ts=1.0))
    wm.append(_make_obs(ts=2.0))
    assert len(wm.entries()) == 2
    # No .db files created anywhere.
    assert not any(p.suffix == ".db" for p in tmp_path.iterdir())


def test_ad731_invariant_no_image_bytes(tmp_path: Path) -> None:
    """Schema must store text refs only — no BLOB columns for image bytes."""
    db_path = tmp_path / "wm.db"
    WorkingMemoryStore(db_path)
    with sqlite3.connect(db_path) as conn:
        cols = list(conn.execute("PRAGMA table_info(vision_observations)"))
    # Each row: (cid, name, type, notnull, dflt_value, pk)
    for _cid, name, col_type, *_ in cols:
        assert col_type.upper() != "BLOB", (
            f"AD-731 violation: column {name} is BLOB"
        )


def test_consumer_factory_threads_store(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    set_working_memory_store(store)
    wm = get_or_create_working_memory("agent-x", capacity=4)
    assert wm._store is store
    assert wm._agent_id == "agent-x"


def test_factory_reset_clears_store_handle(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    set_working_memory_store(store)
    # Touch one WM so the registry is populated.
    get_or_create_working_memory("agent-x", capacity=4)
    reset_working_memories_for_tests()
    assert _WORKING_MEMORIES == {}
    # Subsequent factory call builds WM with store=None.
    wm = get_or_create_working_memory("agent-y", capacity=4)
    assert wm._store is None


# BF-1086 (#2171): the observation's two bindings in the ring store.

# The table as it stood before BF-1086 (seven data columns): the file an earlier build left on disk.
_SCHEMA_BEFORE_BF1086 = """
CREATE TABLE vision_observations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id        TEXT NOT NULL,
    timestamp       REAL NOT NULL,
    attachment_ref  TEXT NOT NULL,
    description     TEXT NOT NULL,
    novelty_score   REAL NOT NULL,
    subject_identity TEXT NOT NULL DEFAULT 'unknown',
    session_id      TEXT NOT NULL DEFAULT ''
);
CREATE INDEX idx_vision_observations_agent_ts
    ON vision_observations (agent_id, timestamp);
"""


def _bf1086_obs(
    *, ts: float, desc: str, sources: tuple[str, ...] | None, agents: tuple[str, ...] | None,
) -> VisionObservation:
    return VisionObservation(
        timestamp=ts,
        attachment_ref="deadbeef",
        description=desc,
        novelty_score=0.5,
        subject_identity="captain",
        session_id="sess-1",
        capture_sources=sources,
        bound_agent_ids=agents,
    )


def test_bf1086_the_bindings_round_trip(tmp_path: Path) -> None:
    store = WorkingMemoryStore(tmp_path / "wm.db")
    bound = _bf1086_obs(ts=1.0, desc="bound", sources=("screen",), agents=("e1",))
    unrecorded = _bf1086_obs(ts=2.0, desc="unrecorded", sources=None, agents=None)
    nobody = _bf1086_obs(ts=3.0, desc="nobody", sources=(), agents=())
    ring = VisionWorkingMemory(capacity=8, store=store, agent_id="agent-x")
    for obs in (bound, unrecorded, nobody):
        ring.append(obs)  # the ring mirrors each append to the store

    loaded = store.load_for_agent("agent-x", capacity=8)

    assert loaded == [bound, unrecorded, nobody]
    # () and None stay distinct: a binding of nobody is not "not recorded".
    assert loaded[1].capture_sources is None and loaded[1].bound_agent_ids is None
    assert loaded[2].capture_sources == () and loaded[2].bound_agent_ids == ()
    # A restarted process hydrates its ring from the same rows, bindings included (BF-620's source).
    assert VisionWorkingMemory(capacity=8, store=store, agent_id="agent-x").entries() == [bound, unrecorded, nobody]


def test_bf1086_an_existing_database_gains_the_columns_and_its_rows_load_unrecorded(tmp_path: Path) -> None:
    db_path = tmp_path / "wm.db"
    with sqlite3.connect(db_path) as conn:
        conn.executescript(_SCHEMA_BEFORE_BF1086)
        conn.execute(
            "INSERT INTO vision_observations "
            "(agent_id, timestamp, attachment_ref, description, novelty_score, subject_identity, session_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            ("agent-x", 1.0, "deadbeef", "an old row", 0.5, "captain", "sess-1"),
        )
        conn.commit()

    WorkingMemoryStore(db_path)
    store = WorkingMemoryStore(db_path)  # a second start: the migration must be idempotent

    with sqlite3.connect(db_path) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(vision_observations)")]
    assert store.available is True
    assert columns.count("capture_sources") == 1 and columns.count("bound_agent_ids") == 1
    loaded = store.load_for_agent("agent-x", capacity=8)
    assert [o.description for o in loaded] == ["an old row"]
    assert loaded[0].capture_sources is None and loaded[0].bound_agent_ids is None
    # The migrated table takes a bound row and returns it with its bindings, beside the old one.
    store.append("agent-x", _bf1086_obs(ts=2.0, desc="new", sources=("camera",), agents=("e1",)), capacity=8)
    loaded = store.load_for_agent("agent-x", capacity=8)
    assert [(o.description, o.capture_sources, o.bound_agent_ids) for o in loaded] == [
        ("an old row", None, None),
        ("new", ("camera",), ("e1",)),
    ]


def test_bf1086_a_row_whose_binding_cannot_be_read_is_not_loaded(tmp_path: Path, caplog) -> None:
    # A binding that cannot be read is skipped, never loaded as an unrestricted frame. Each case gets its own database.
    unreadable = (("bound_agent_ids", "{oops"), ("bound_agent_ids", "[1]"), ("capture_sources", "{oops"))
    for index, (column, raw) in enumerate(unreadable):
        db_path = tmp_path / f"wm-{index}.db"
        store = WorkingMemoryStore(db_path)
        store.append("agent-x", _make_obs(ts=1.0, desc="kept"), capacity=8)
        store.append("agent-x", _make_obs(ts=2.0, desc="unreadable"), capacity=8)
        with sqlite3.connect(db_path) as conn:
            conn.execute(f"UPDATE vision_observations SET {column} = ? WHERE description = ?", (raw, "unreadable"))
            conn.commit()
        caplog.clear()

        with caplog.at_level(logging.WARNING, logger="probos.perception.wm_store"):
            loaded = store.load_for_agent("agent-x", capacity=8)

        assert [o.description for o in loaded] == ["kept"], (column, raw)
        warned = [r for r in caplog.records if r.levelno == logging.WARNING and "unreadable binding" in r.getMessage()]
        assert len(warned) == 1, (column, raw)
