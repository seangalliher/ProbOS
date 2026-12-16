"""BF-1085 (#1876 T): the thread and project stores release their SQLite handle after every call.

``sqlite3.Connection.__exit__`` commits or rolls back and never shuts the connection. The connection sits in a
reference cycle, so only the cyclic collector frees it, and until then Windows keeps ``chat_threads.db`` from being
renamed or removed (BF-849 recorded the same behaviour for the backup service).

Every test that counts handles or renames runs with the collector paused: an automatic collection would free a leaked
connection and make the check pass against the leak.
"""
from __future__ import annotations

import ast
import gc
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

import probos.threads as threads_module
from probos.threads import ChatThreadStore, ProjectStore


@contextmanager
def _collector_paused() -> Iterator[None]:
    """Pause the cyclic collector for one test, then restore it and free whatever the test left behind."""
    was_enabled = gc.isenabled()
    gc.collect()
    gc.disable()
    try:
        yield
    finally:
        if was_enabled:
            gc.enable()
        gc.collect()


def _live_connections() -> int:
    """BF-849's rule: a ``sqlite3.Connection`` is live while ``execute("SELECT 1")`` does not raise."""
    live = 0
    for obj in gc.get_objects():
        if not isinstance(obj, sqlite3.Connection):
            continue
        try:
            obj.execute("SELECT 1")
        except sqlite3.Error:
            continue  # a shut connection raises ProgrammingError; so does one made by another thread
        live += 1
    return live


def _sweep(threads: ChatThreadStore, projects: ProjectStore) -> None:
    """One call of each shape the two stores serve: writes, reads, a delete and a row read after its block."""
    thread = threads.create_thread(title="Sweep", participants=["agent-a"])
    threads.append_message(thread.id, author_id="captain", role="captain", body="a first line")
    threads.get_thread(thread.id)
    threads.list_threads()
    threads.list_messages(thread.id)
    fresh = threads.create_thread(title="New thread", participants=["agent-a"])
    threads.maybe_auto_name(fresh.id, "Investigate the warp coil simulation.")
    project = projects.create_project(name="Sweep project")
    projects.get_project(project.id)
    projects.list_projects()
    projects.touch(project.id)
    threads.delete_thread(thread.id)


def test_a_sweep_of_store_calls_leaves_no_live_connection(tmp_path: Path) -> None:
    db = tmp_path / "chat_threads.db"
    with _collector_paused():
        threads = ChatThreadStore(db)
        projects = ProjectStore(db)
        before = _live_connections()

        _sweep(threads, projects)

        after = _live_connections()
    assert after <= before, f"the sweep left {after - before} connection(s) live after the calls returned"


@pytest.mark.skipif(
    sys.platform != "win32",
    reason="only Windows locks an open file against rename; the handle-count test covers every platform",
)
def test_the_database_can_be_renamed_right_after_use_on_windows(tmp_path: Path) -> None:
    # Premise: a rename of an untouched file works here, so a refusal below can only come from an open handle.
    probe = tmp_path / "premise.db"
    probe.write_bytes(b"premise")
    probe.rename(tmp_path / "premise_moved.db")
    assert not probe.exists(), "premise: a rename does not work at all here"

    db = tmp_path / "chat_threads.db"
    moved = tmp_path / "chat_threads_moved.db"
    with _collector_paused():
        threads = ChatThreadStore(db)
        projects = ProjectStore(db)
        _sweep(threads, projects)

        db.rename(moved)  # PermissionError while a connection is still open on the file

    assert moved.exists()
    assert not db.exists()


def test_a_failure_inside_a_transaction_writes_nothing_and_leaves_the_connection_released(tmp_path: Path) -> None:
    from probos.threads import _closing_connection

    store = ProjectStore(tmp_path / "chat_threads.db")
    captured: list[sqlite3.Connection] = []

    with pytest.raises(RuntimeError):
        with _closing_connection(store._connect) as conn:
            captured.append(conn)
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO projects (id, name, description, pinned_attachment_ids, archived, created_at, "
                "last_active_at) VALUES (?,?,?,?,?,?,?)",
                ("p-rolled-back", "Rolled back", "", "[]", 0, 1.0, 1.0),
            )
            # Premise: the write is visible inside its own transaction, so its absence below comes from the rollback.
            assert conn.execute("SELECT COUNT(*) FROM projects WHERE id = 'p-rolled-back'").fetchone()[0] == 1
            raise RuntimeError("an error inside the transaction")

    assert store.get_project("p-rolled-back") is None
    with pytest.raises(sqlite3.ProgrammingError):
        captured[0].execute("SELECT 1")


def _is_self_connect_call(node: ast.expr) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "_connect"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "self"
    )


def _is_helper_call(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_closing_connection"


def test_every_connection_site_of_the_two_stores_uses_the_closing_helper() -> None:
    tree = ast.parse(Path(threads_module.__file__).read_text(encoding="utf-8"))

    bare_sites = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.With)
        for item in node.items
        if _is_self_connect_call(item.context_expr)
    ]
    assert bare_sites == [], f"connection sites that bypass _closing_connection, at lines {bare_sites}"

    for class_name in ("ChatThreadStore", "ProjectStore"):
        store_class = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name)
        assert any(_is_helper_call(n) for n in ast.walk(store_class)), f"{class_name} never calls _closing_connection"


def test_a_row_read_inside_the_block_is_usable_after_it(tmp_path: Path) -> None:
    store = ChatThreadStore(tmp_path / "chat_threads.db")
    used = store.create_thread(title="Ezri", participants=["agent-ezri"])
    store.append_message(used.id, author_id="captain", role="captain", body="first turn")
    unused = store.create_thread(title="Ezri", participants=["agent-ezri"])

    # The message count is read from a row after the block that fetched it has ended.
    assert store.maybe_auto_name(used.id, "Investigate the warp coil simulation.") is None
    renamed = store.maybe_auto_name(unused.id, "Investigate the warp coil simulation.")
    assert renamed is not None
    assert renamed.title != "Ezri"
