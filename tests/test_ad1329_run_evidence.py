"""AD-1329 (#1531): real stores, the route, the CLI, and the one test that crosses parent, delegate and child."""

from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import probos.__main__ as cli
from probos.attachments.filesystem_store import FilesystemAttachmentStore
from probos.cognitive import run_evidence
from probos.cognitive.crew_executor import _build_execution_evidence
from probos.cognitive.run_evidence import RunEvidenceReader, open_read_only, reduce_stored_run
from probos.cognitive.run_reducer import RunGraph, ToolRow, reduce_run
from probos.config import SystemConfig
from probos.routers import traces as traces_router
from probos.routers.deps import get_runtime
from probos.storage.sqlite_factory import default_factory
from probos.substrate.event_log import EventLog
from probos.tools.executor import _retained_metadata, tool_call_scope
from probos.workforce import _SCHEMA as WORKFORCE_SCHEMA
from probos.workforce import WorkItem, WorkItemStore
from tests.test_ad1191_delegation_wire import _calls, _finding, _LLM, _parent, _runtime, _text, _use
from tests.test_ad1329_run_reducer import (
    CHILD_A,
    CHILD_B,
    PARENT,
    edges,
    fixture_blobs,
    fixture_evidence,
    gaps,
    kinds,
    pair,
    refs,
    trace_blob,
)


async def _write_rows(data: Path, rows: tuple[ToolRow, ...]) -> None:
    log = EventLog(db_path=data / "events.db")
    await log.start()
    try:
        for row in rows:
            assert await log.log(category="tool", event=row.event, data=dict(row.data)) == row.row_id
    finally:
        await log.stop()


async def _write_blobs(data: Path, blobs: tuple[bytes, ...], origin: str = "crew_trace") -> None:
    store = FilesystemAttachmentStore(data / "attachments")
    try:
        for blob in blobs:
            await store.write(
                content_hash=hashlib.sha256(blob).hexdigest(), blob=blob, mime="application/json", origin=origin,
            )
    finally:
        store.close()


async def _write_fixture(data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    await _write_rows(data, fixture_evidence().rows)
    await _write_blobs(data, fixture_blobs())


async def _write_items(data: Path, trace_ref: str | None = None, record: dict[str, Any] | None = None) -> None:
    """A CrewSession and its one child, in the product's own schema. ``record`` replaces the short execution record."""
    execution = record or {"status": "done", "output_summary": "done", "finished_at": 3.0, "tool_trace_ref": trace_ref}
    db = await default_factory.connect(str(data / "workforce.db"))
    try:
        await db.executescript(WORKFORCE_SCHEMA)
        for item_id, parent_id, work_type, metadata in (
            ("session", None, "crew_session", {}), ("kid", "session", "task", {"crew_execution": execution}),
        ):
            await db.execute(
                "INSERT INTO work_items (id, parent_id, work_type, created_at, updated_at, metadata) "
                "VALUES (?, ?, ?, 1.0, 1.0, ?)",
                (item_id, parent_id, work_type, json.dumps(metadata)),
            )
        await db.commit()
    finally:
        await db.close()


def _ref(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def _item_runs(graph: RunGraph) -> set[str | None]:
    return {node["run"] for node in kinds(graph, "ConversationItem")}


async def _reduce(data: Path, identity: str) -> RunGraph:
    root = data / "attachments"
    store = FilesystemAttachmentStore(root) if root.is_dir() else None
    try:
        return await reduce_stored_run(identity, data_dir=data, attachments=store)
    finally:
        if store is not None:
            store.close()


async def _write_contested(data: Path) -> tuple[str, str]:
    """One crew run and two traces that both hold its one call. The child's record names the first."""
    first, second = (trace_blob(("x1", "read_file", {"path": "a.txt"}, text)) for text in ("one", "two"))
    await _write_rows(data, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(data, (first, second))
    await _write_items(data, _ref(first))
    return _ref(first), _ref(second)


async def _same_on_every_entry(data: Path, entries: tuple[str, ...]) -> RunGraph:
    """The one graph that all these lookups of the same work give."""
    graphs = [await _reduce(data, identity) for identity in entries]
    for identity, graph in zip(entries, graphs, strict=True):
        assert (graph.nodes, graph.edges, graph.gaps) == (graphs[0].nodes, graphs[0].edges, graphs[0].gaps), identity
    return graphs[0]


# -- the reader ---------------------------------------------------------------------------------------------------


async def test_the_reader_gives_the_fixture_graph_from_real_stores(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, PARENT)

    assert graph.to_bytes() == reduce_run(fixture_evidence()).to_bytes()


async def test_a_trace_ref_finds_the_same_run(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, refs()[0])

    expected = reduce_run(fixture_evidence())
    assert (graph.nodes, graph.edges, graph.gaps) == (expected.nodes, expected.edges, expected.gaps)


async def test_a_child_run_names_its_parent_as_outside_the_graph(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    graph = await _reduce(tmp_path, CHILD_A)

    assert {node["run"] for node in graph.nodes} == {CHILD_A}
    assert gaps(graph) == {("parent_outside_graph", CHILD_A)}


async def test_a_crew_session_id_gives_its_children(tmp_path: Path) -> None:
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob,))
    await _write_items(tmp_path, _ref(blob))

    graph = await _reduce(tmp_path, "session")

    assert edges(graph, "task") == [("delegation:item:kid", f"inference:{CHILD_A}:0")]
    assert [node["run"] for node in kinds(graph, "ConversationItem")] == [CHILD_A, CHILD_A]
    assert gaps(graph) == set()


@pytest.mark.parametrize("count", [1, 2], ids=["one-trace", "two-traces"])
async def test_every_entry_gives_the_same_answer(tmp_path: Path, count: int) -> None:
    """A run id, each trace ref, the session and the child: one ownership rule and the same work items."""
    blobs = tuple(trace_blob(("x1", "read_file", {"path": "a.txt"}, text)) for text in ("one", "two")[:count])
    named = [_ref(blob) for blob in blobs]
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, blobs)
    await _write_items(tmp_path, named[0])

    graphs = {identity: await _reduce(tmp_path, identity) for identity in (CHILD_A, *named, "session", "kid")}

    ambiguous = {("trace_ambiguous", f"crew_trace/{ref}") for ref in named} | {("run_without_trace", CHILD_A)}
    first = graphs[CHILD_A]
    for identity, graph in graphs.items():
        assert (graph.nodes, graph.edges, graph.gaps) == (first.nodes, first.edges, first.gaps), identity
    assert gaps(first) == (set() if count == 1 else ambiguous)
    assert _item_runs(first) == {CHILD_A if count == 1 else None}
    session, kid = "delegation:item:session", "delegation:item:kid"
    assert edges(first, "spawn") == [(session, kid)]
    assert edges(first, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert edges(first, "result") == edges(first, "close") == [(kid, session)]


async def test_a_trace_two_runs_claim_is_linked_to_neither(tmp_path: Path) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    await _write_rows(tmp_path, (*pair(1, PARENT, "c1", "search", 0), *pair(3, CHILD_A, "c1", "search", 0)))
    await _write_blobs(tmp_path, (blob,))

    for identity in (PARENT, CHILD_A, _ref(blob)):
        graph = await _reduce(tmp_path, identity)
        assert ("trace_ambiguous", f"crew_trace/{_ref(blob)}") in gaps(graph), identity
        assert _item_runs(graph) == {None}, identity


async def test_a_trace_of_many_calls_finds_its_run_by_any_of_them(tmp_path: Path) -> None:
    blob = trace_blob(*((f"t{index:03d}", "search", {"n": index}, "ok") for index in range(501)))
    await _write_rows(tmp_path, pair(1, PARENT, "t500", "search", 0))
    await _write_blobs(tmp_path, (blob,))

    graph = await _reduce(tmp_path, _ref(blob))

    assert _item_runs(graph) == {PARENT}
    assert {code for code, _ in gaps(graph)} == {"tool_call_unrecorded"}


async def test_a_trace_finds_its_run_among_many_runs_that_share_a_call_id(tmp_path: Path) -> None:
    rows = [
        row for index in range(64) for row in (
            *pair(4 * index + 1, f"older{index}", "shared", "search", 0),
            *pair(4 * index + 3, f"older{index}", f"other{index}", "search", 0),
        )
    ]
    blob = trace_blob(("shared", "search", {}, "text"))
    await _write_rows(tmp_path, (*rows, *pair(257, "target", "shared", "search", 0)))
    await _write_blobs(tmp_path, (blob,))

    for identity in (_ref(blob), "target"):
        graph = await _reduce(tmp_path, identity)
        assert _item_runs(graph) == {"target"} and gaps(graph) == set(), identity


async def test_a_cut_owner_search_links_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    await _write_rows(tmp_path, (
        *pair(1, PARENT, "c1", "search", 0),
        *pair(3, CHILD_A, "c1", "search", 0), *pair(5, CHILD_A, "x1", "search", 0),
        *pair(7, CHILD_B, "c1", "search", 0), *pair(9, CHILD_B, "x2", "search", 0),
    ))
    await _write_blobs(tmp_path, (blob,))
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 2)  # the run's own two rows fit; the five pairs do not

    cut = {("limit_reached", "trace owners"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}")}
    by_run, by_ref = await _reduce(tmp_path, PARENT), await _reduce(tmp_path, _ref(blob))
    assert gaps(by_run) == cut | {("run_without_trace", PARENT)} and _item_runs(by_run) == {None}
    assert gaps(by_ref) == cut and _item_runs(by_ref) == {None}


async def test_a_cut_trace_search_links_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A trace at hand counts against the bound, so every entry reaches it at the same number of traces."""
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob, trace_blob(("z9", "search", {}, "later"))))
    await _write_items(tmp_path, _ref(blob))
    entries = (CHILD_A, _ref(blob), "session", "kid")

    monkeypatch.setattr(run_evidence, "MAX_TRACES", 1)
    cut = await _same_on_every_entry(tmp_path, entries)
    monkeypatch.setattr(run_evidence, "MAX_TRACES", 2)
    whole = await _same_on_every_entry(tmp_path, entries)

    assert gaps(cut) == {
        ("limit_reached", "attachments"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(cut) == {None}
    assert gaps(whole) == set() and _item_runs(whole) == {CHILD_A}


async def test_an_owner_search_without_a_claimant_says_it_proved_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    unproven = ("trace_owner_unproven", f"crew_trace/{_ref(blob)}")
    await _write_blobs(tmp_path, (blob,))

    no_rows = await _reduce(tmp_path, _ref(blob))
    assert gaps(no_rows) == {("store_unavailable", "events.db"), unproven}

    await _write_rows(tmp_path, (
        *pair(1, PARENT, "c1", "search", 0), *pair(3, PARENT, "x1", "search", 0), *pair(5, CHILD_A, "c1", "search", 0),
    ))
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 2)  # both pairs of the partial claimant; the owner is the third
    cut = await _reduce(tmp_path, _ref(blob))
    assert gaps(cut) == {("limit_reached", "trace owners"), unproven}
    assert _item_runs(cut) == {None}


@pytest.mark.parametrize("damage", [None, b"{", b"{}"], ids=["removed", "not-json", "not-a-trace"])
async def test_a_trace_that_cannot_be_read_withholds_the_owner(tmp_path: Path, damage: bytes | None) -> None:
    named, other = await _write_contested(tmp_path)
    file = tmp_path / "attachments" / f"{other}.json"
    if damage is None:
        file.unlink()
    else:
        file.write_bytes(damage)

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, named, "session", "kid"))

    assert gaps(graph) == {
        ("trace_unreadable", f"crew_trace/{other}"), ("trace_owner_unproven", f"crew_trace/{named}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(graph) == {None}


async def test_a_named_trace_that_is_gone_withholds_the_owner(tmp_path: Path) -> None:
    """The store removed blob and index entry. The child's record still says that the trace existed."""
    named, other = await _write_contested(tmp_path)
    store = FilesystemAttachmentStore(tmp_path / "attachments")
    try:
        assert await store.unlink(named)
    finally:
        store.close()

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, other, "session", "kid"))

    assert gaps(graph) == {
        ("trace_unreadable", f"crew_trace/{named}"), ("trace_owner_unproven", f"crew_trace/{other}"),
        ("run_without_trace", CHILD_A),
    }
    assert _item_runs(graph) == {None}


@pytest.mark.parametrize("case", ["damaged", "gone", "rewritten"])
async def test_an_index_that_lost_a_trace_hides_no_claim(tmp_path: Path, case: str) -> None:
    named, other = await _write_contested(tmp_path)
    whole = (await _reduce(tmp_path, CHILD_A)).to_bytes()
    index = tmp_path / "attachments" / ".index.json"
    if case == "gone":
        index.unlink()
    else:
        index.write_text("{", encoding="utf-8")
    if case == "rewritten":  # the next write makes the short index a valid file, and no later instance can tell
        await _write_blobs(tmp_path, (trace_blob(("z9", "search", {}, "later")),))
        assert len(json.loads(index.read_text(encoding="utf-8"))) == 1

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, named, other, "session", "kid"))

    assert graph.to_bytes() == whole
    assert gaps(graph) == {
        ("trace_ambiguous", f"crew_trace/{named}"), ("trace_ambiguous", f"crew_trace/{other}"),
        ("run_without_trace", CHILD_A),
    }


@pytest.mark.parametrize("case", ["older", "other-origin"])
async def test_a_trace_the_search_does_not_list_is_linked_to_no_run(tmp_path: Path, case: str) -> None:
    blob = trace_blob(("c1", "search", {}, "text"))
    rows = pair(1, PARENT, "c1", "search", 0)
    await _write_blobs(tmp_path, (blob,))
    if case == "older":
        later = time.time() + 3600
        rows = tuple(ToolRow(row.row_id, row.event, {**row.data, "timestamp": later}) for row in rows)
    else:
        await _write_blobs(tmp_path, (blob,), origin="chat_attachment")  # the index keeps the more durable origin
    await _write_rows(tmp_path, rows)

    by_run, by_ref = await _reduce(tmp_path, PARENT), await _reduce(tmp_path, _ref(blob))

    unlinked = {("run_without_trace", PARENT)}
    assert gaps(by_run) == unlinked
    assert gaps(by_ref) == unlinked | {
        ("trace_unlisted", f"crew_trace/{_ref(blob)}"), ("trace_owner_unproven", f"crew_trace/{_ref(blob)}"),
    }
    assert _item_runs(by_ref) == {None}


@pytest.mark.parametrize("case", ["no-store", "folder-gone"])
async def test_a_store_that_cannot_be_listed_proves_no_owner(tmp_path: Path, case: str) -> None:
    await _write_rows(tmp_path, pair(1, PARENT, "c1", "search", 0))
    store = FilesystemAttachmentStore(tmp_path / "attachments")
    try:
        (tmp_path / "attachments").rmdir()
        attachments = store if case == "folder-gone" else None
        evidence = await RunEvidenceReader(data_dir=tmp_path, attachments=attachments).collect(PARENT)
    finally:
        store.close()

    assert evidence.gaps == (("store_unavailable", "attachments"),)
    assert evidence.owners_known is False


async def test_the_store_names_the_blobs_its_index_does_not_hold(tmp_path: Path) -> None:
    kept, lost, undated = fixture_blobs()
    await _write_blobs(tmp_path, (kept, lost, undated))
    root = tmp_path / "attachments"
    index = json.loads((root / ".index.json").read_text(encoding="utf-8"))
    del index[_ref(lost)]
    index[_ref(undated)]["written_at"] = "unknown"
    (root / ".index.json").write_text(json.dumps(index), encoding="utf-8")
    (root / f"{'e' * 64}.png").write_bytes(b"another type")

    store = FilesystemAttachmentStore(root)
    try:
        named = await store.list_unindexed("application/json")
        listed = await store.list_by_origin("crew_trace")
    finally:
        store.close()

    assert {ref for ref, _ in named} == {_ref(lost), _ref(undated)}
    assert [ref for ref, _ in listed] == [_ref(kept)]


async def test_an_item_nobody_holds_is_a_gap(tmp_path: Path) -> None:
    await _write_rows(tmp_path, pair(1, PARENT, "c1", "search", 0, item="gone"))
    await _write_blobs(tmp_path, (trace_blob(("c1", "search", {}, "text")),))
    await _write_items(tmp_path)

    graph = await _reduce(tmp_path, PARENT)

    assert gaps(graph) == {("work_item_unrecorded", "gone")}
    assert kinds(graph, "Delegation") == []


async def test_a_deleted_parent_item_is_a_gap_on_every_entry(tmp_path: Path) -> None:
    """The real store deletes the session. The child still records it as its parent, and every lookup says it is absent."""
    blob = trace_blob(("x1", "read_file", {"path": "a.txt"}, "one"))
    record = _build_execution_evidence(
        parent_id="session", child=WorkItem(id="kid", parent_id="session"), thread_id="thread", status="done",
        stopped_reason="complete", output="", tool_trace_ref=_ref(blob), artifact_refs=[], actual_tokens=0,
        started_at=1.0, finished_at=3.0, blocked_dependency_ids=[],
    )
    assert len(record) == 14 and record["output_summary"] == ""
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_blobs(tmp_path, (blob,))
    await _write_items(tmp_path, record=record)
    work = WorkItemStore(db_path=str(tmp_path / "workforce.db"), tick_interval=1000)
    await work.start()
    try:
        assert await work.delete_work_item("session")
    finally:
        await work.stop()

    graph = await _same_on_every_entry(tmp_path, (CHILD_A, _ref(blob), "kid", "session"))

    kid = "delegation:item:kid"
    assert gaps(graph) == {("parent_item_outside_graph", kid)}
    assert edges(graph, "task") == [(kid, f"inference:{CHILD_A}:0")]
    assert {edge["type"] for edge in graph.edges} == {"task"}, "no edge to a parent that is not there"
    assert _item_runs(graph) == {CHILD_A}


async def test_a_reached_item_limit_is_a_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    await _write_rows(tmp_path, pair(1, CHILD_A, "x1", "read_file", 0, item="kid"))
    await _write_items(tmp_path)
    monkeypatch.setattr(run_evidence, "MAX_ITEMS", 1)

    graph = await _reduce(tmp_path, CHILD_A)

    assert ("limit_reached", "workforce.db") in gaps(graph)
    assert [node["id"] for node in kinds(graph, "Delegation")] == ["delegation:item:kid"]


async def test_no_stored_byte_changes(tmp_path: Path) -> None:
    await _write_fixture(tmp_path)

    def snapshot() -> dict[str, bytes]:
        sidecars = ("-wal", "-shm")  # any reader of a WAL database may create these (BF-906)
        return {
            str(path.relative_to(tmp_path)): path.read_bytes()
            for path in tmp_path.rglob("*") if path.is_file() and not path.name.endswith(sidecars)
        }

    before = snapshot()
    for identity in (PARENT, refs()[0], "no-such-run"):
        await _reduce(tmp_path, identity)

    assert snapshot() == before and len(before) >= 4


async def test_the_readers_connection_refuses_a_write(tmp_path: Path) -> None:
    await _write_rows(tmp_path, fixture_evidence().rows)
    connection = await open_read_only(str(tmp_path / "events.db"))
    try:
        with pytest.raises(sqlite3.OperationalError):
            await connection.execute("DELETE FROM events")
    finally:
        await connection.close()


async def test_missing_stores_are_gaps_and_nothing_is_created(tmp_path: Path) -> None:
    graph = await _reduce(tmp_path, PARENT)

    assert gaps(graph) == {
        ("no_evidence", PARENT), ("store_unavailable", "events.db"), ("store_unavailable", "workforce.db"),
    }
    assert list(tmp_path.iterdir()) == []


async def test_a_file_that_is_no_database_is_a_gap(tmp_path: Path) -> None:
    (tmp_path / "events.db").write_bytes(b"not a database, and long enough to be read as a header " * 4)

    graph = await _reduce(tmp_path, PARENT)

    assert ("store_unavailable", "events.db") in gaps(graph)


async def test_a_reached_limit_is_a_gap(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    await _write_fixture(tmp_path)
    monkeypatch.setattr(run_evidence, "MAX_ROWS", 3)

    graph = await _reduce(tmp_path, PARENT)

    assert graph.found
    assert ("limit_reached", "events.db") in gaps(graph)


# -- the links a row gains ----------------------------------------------------------------------------------------


def _row_data(run: str) -> dict[str, Any]:
    return _retained_metadata({"agent_id": "agent", "tool_id": "search", "context": {"_agentic_run_id": run}})


def test_a_row_without_a_scope_has_the_keys_it_always_had() -> None:
    assert set(_row_data("run")) == {
        "invocation_id", "agent_id", "tool_id", "thread_id", "work_item_id", "run_id", "iteration",
    }


def test_a_delegated_scope_names_its_call_and_its_parent() -> None:
    with tool_call_scope("outer", "call-1", delegated=False):
        with tool_call_scope("inner", "call-2", delegated=True):
            data = _row_data("inner")
        restored = _row_data("outer")

    assert (data["tool_call_id"], data["parent_run_id"], data["parent_tool_call_id"]) == ("call-2", "outer", "call-1")
    assert restored["tool_call_id"] == "call-1" and "parent_run_id" not in restored


def test_an_enclosing_scope_is_no_parent_for_a_run_that_was_not_delegated() -> None:
    with tool_call_scope("outer", "call-1", delegated=False), tool_call_scope("inner", "call-2", delegated=False):
        data = _row_data("inner")

    assert data["tool_call_id"] == "call-2" and "parent_run_id" not in data


def test_a_stale_scope_names_nothing_for_another_run() -> None:
    with tool_call_scope("outer", "call-1", delegated=False):
        data = _row_data("another")

    assert "tool_call_id" not in data and "parent_run_id" not in data


async def test_a_real_parent_and_child_join_from_model_call_to_graph(tmp_path: Path) -> None:
    """Producer to consumer: the loop, ``delegate_task``, the durable hooks, both stores, the reader, the reducer."""
    task = {"task": "child task", "to": "Child"}
    llm = _LLM([
        _calls(_use("publish_finding", _finding("One"), "own-1"), _use("publish_finding", _finding("Two"), "own-2")),
        _calls(_use("delegate_task", task, "ask-1")),
        _calls(_use("publish_finding", _finding("Three"), "kid-1")),
        RuntimeError("the child's provider failed"),
        _calls(_use("delegate_task", task, "ask-2")),
        _calls(_use("publish_finding", _finding("Four"), "kid-2")),
        _text("child answer"),
        _text("parent completed"),
    ])
    runtime = _runtime(tmp_path / "ship", llm)
    data = tmp_path / "data"
    data.mkdir()
    runtime.attachment_store = FilesystemAttachmentStore(data / "attachments")
    runtime.event_log = EventLog(db_path=data / "events.db")
    await runtime.event_log.start()
    try:
        outcome = await _parent(runtime, llm)
    finally:
        await runtime.event_log.stop()
        runtime.attachment_store.close()
    assert not llm.responses and outcome.tool_trace_ref

    graph = await _reduce(data, outcome.tool_trace_ref)

    calls = {node["call_id"]: node["id"] for node in kinds(graph, "ToolCall")}
    assert set(calls) == {"own-1", "own-2", "ask-1", "ask-2", "kid-1", "kid-2"}
    first, second = f"delegation:{calls['ask-1']}", f"delegation:{calls['ask-2']}"
    assert [node["status"] for node in graph.nodes if node["id"] == first] == ["error"]
    assert edges(graph, "retry") == [(first, second)]
    runs = {node["call_id"]: node["run"] for node in kinds(graph, "ToolCall")}
    assert set(edges(graph, "task")) == {
        (first, f"inference:{runs['kid-1']}:{_iteration(graph, 'kid-1')}"),
        (second, f"inference:{runs['kid-2']}:{_iteration(graph, 'kid-2')}"),
    }
    assert len(set(runs.values())) == 3
    assert len(kinds(graph, "ConversationItem")) == 12
    assert gaps(graph) == set()


def _iteration(graph: RunGraph, call_id: str) -> int:
    [inference] = [node["inference"] for node in kinds(graph, "ToolCall") if node["call_id"] == call_id]
    return int(inference.rsplit(":", 1)[1])


# -- the route ----------------------------------------------------------------------------------------------------


def _client(data: Path, *, token: str = "") -> TestClient:
    app = FastAPI()
    app.include_router(traces_router.router)
    root = data / "attachments"
    runtime = SimpleNamespace(
        data_dir=data, config=SystemConfig(auth={"crew_scope_token": token}),
        attachment_store=FilesystemAttachmentStore(root) if root.is_dir() else None,
    )
    app.dependency_overrides[get_runtime] = lambda: runtime
    return TestClient(app)


def test_the_route_answers_the_reducers_bytes(tmp_path: Path) -> None:
    asyncio.run(_write_fixture(tmp_path))

    response = _client(tmp_path).get(f"/api/traces/runs/{PARENT}")

    assert response.status_code == 200
    assert response.content == reduce_run(fixture_evidence()).to_bytes()
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-type"].startswith("application/json")


def test_the_route_says_what_it_did_not_find(tmp_path: Path) -> None:
    response = _client(tmp_path).get("/api/traces/runs/no-such-run")

    assert response.status_code == 404
    assert "no_evidence" in {gap["code"] for gap in response.json()["gaps"]}


def test_the_route_refuses_a_bad_id_and_hides_a_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(tmp_path)
    assert client.get("/api/traces/runs/a%20b").status_code == 400

    async def broken(*args: Any, **kwargs: Any) -> RunGraph:
        raise RuntimeError("private detail")

    monkeypatch.setattr(traces_router, "reduce_stored_run", broken)
    response = client.get(f"/api/traces/runs/{PARENT}")
    assert response.status_code == 500 and "private detail" not in response.text


def test_the_route_needs_the_crew_token_when_one_is_set(tmp_path: Path) -> None:
    client = _client(tmp_path, token="secret")

    assert client.get(f"/api/traces/runs/{PARENT}").status_code == 401
    allowed = client.get(f"/api/traces/runs/{PARENT}", headers={"Authorization": "Bearer secret"})
    assert allowed.status_code == 404


# -- the CLI ------------------------------------------------------------------------------------------------------


def _run_cli(monkeypatch: pytest.MonkeyPatch, *argv: str) -> int:
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setattr(asyncio, "set_event_loop_policy", lambda policy: None)
    monkeypatch.setattr(cli, "_load_config_with_fallback", lambda path: (SystemConfig(), None))
    monkeypatch.setattr("sys.argv", ["probos", *argv])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    return int(exited.value.code or 0)


def test_the_cli_prints_the_route_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    asyncio.run(_write_fixture(tmp_path))

    code = _run_cli(monkeypatch, "trace", "reduce", PARENT, "--data-dir", str(tmp_path))

    assert code == 0
    assert capsysbinary.readouterr().out == _client(tmp_path).get(f"/api/traces/runs/{PARENT}").content


def test_the_cli_exit_codes_for_nothing_found_and_a_bad_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("PROBOS_DATA_DIR", str(tmp_path))

    assert _run_cli(monkeypatch, "trace", "reduce", "no-such-run") == 1
    assert json.loads(capsys.readouterr().out)["nodes"] == []
    assert _run_cli(monkeypatch, "trace", "reduce", "a b") == 2
    assert capsys.readouterr().out == ""
    assert list(tmp_path.iterdir()) == []
