"""BF-1203 (#2372): an entity of the semantic work store has one row in the text index, under its own rowid.

A second connection plants each damaged file and reads the two tables, so the store is not its own only witness.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from probos.integrations.semantic_mapper import SemanticMapper
from probos.knowledge.semantic_store import SemanticStore, _SQLiteBackend
from probos.types import Task

_LOGGER = "probos.knowledge.semantic_store"
_REBUILT = "text index rebuilt"

#: How the store wrote ``e1`` again before BF-1203.
_OLD_WRITE = (
    "INSERT OR REPLACE INTO entities SELECT * FROM entities WHERE id = 'e1'",
    "INSERT OR REPLACE INTO entities_fts (id, content, payload) "
    "SELECT id, content, payload FROM entities WHERE id = 'e1'",
)


class _FailsAtTheEnd(_SQLiteBackend):
    """Sends what the store asks for, and then a statement that fails."""

    def run_all(self, statements: list[tuple[str, tuple]]) -> None:
        super().run_all([*statements, ("INSERT INTO no_such_table VALUES (1)", ())])


@contextmanager
def _opened(path: Path, backend: _SQLiteBackend | None = None) -> Iterator[SemanticStore]:
    store = SemanticStore(db_path=str(path), owner_id="captain", backend=backend)
    try:
        yield store
    finally:
        store.close()


def _task(entity_id: str, text: str, day: int = 1) -> Task:
    moment = datetime(2027, 1, day, tzinfo=timezone.utc)
    return Task(
        id=entity_id, entity_type="task", owner_id="captain", created_at=moment, modified_at=moment, content=text,
        title=f"title of {text}",
    )


def _sql(path: Path, *statements: str) -> None:
    connection = sqlite3.connect(path)
    try:
        for statement in statements:
            connection.execute(statement)
        connection.commit()
    finally:
        connection.close()


def _rows(path: Path, table: str) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(f"SELECT rowid, id, content, payload FROM {table} ORDER BY rowid").fetchall()
    finally:
        connection.close()


async def _hits(store: SemanticStore, word: str) -> list[str]:
    return [entity.id for entity in await store.search(word)]


# -- Writing -----------------------------------------------------------------------------------------------------------


async def test_an_entity_that_is_written_again_has_one_row_and_one_hit(tmp_path: Path) -> None:
    """Another entity comes in between, so a write that moves ``e1`` to another rowid shows."""
    path = tmp_path / "work.db"
    with _opened(path) as store:
        for entity_id, text in (("e1", "alpha"), ("e2", "gamma"), ("e1", "alpha"), ("e1", "alpha")):
            await store.insert_entity(_task(entity_id, text))
        assert await _hits(store, "alpha") == ["e1"]
    assert [row[1] for row in _rows(path, "entities")] == ["e1", "e2"]
    assert _rows(path, "entities_fts") == _rows(path, "entities")


async def test_a_changed_text_is_found_and_the_old_one_is_not(tmp_path: Path) -> None:
    newer = _task("e1", "beta", day=2)
    with _opened(tmp_path / "work.db") as store:
        await store.insert_entity(_task("e1", "alpha"))
        await store.insert_entity(newer)
        assert await _hits(store, "alpha") == []
        assert await _hits(store, "beta") == ["e1"]
        assert await store.query_tasks() == [newer]


async def test_a_failure_between_the_two_writes_leaves_both_as_they_were(tmp_path: Path) -> None:
    """The index is out of the way for one write, so the entity's statement passes and the one of the index fails."""
    path = tmp_path / "work.db"
    with _opened(path) as store:
        await store.insert_entity(_task("e1", "alpha"))
        before = (_rows(path, "entities"), _rows(path, "entities_fts"))
        _sql(path, "ALTER TABLE entities_fts RENAME TO out_of_the_way")
        with pytest.raises(sqlite3.OperationalError, match="entities_fts"):
            await store.insert_entity(_task("e1", "beta"))
        _sql(path, "ALTER TABLE out_of_the_way RENAME TO entities_fts")
        assert (_rows(path, "entities"), _rows(path, "entities_fts")) == before
        await store.insert_entity(_task("e1", "beta"))  # and the next write passes
        assert await _hits(store, "beta") == ["e1"]


async def test_a_link_write_that_fails_halfway_leaves_no_link(tmp_path: Path) -> None:
    """The first link is written and the second cannot be. The next write then has nothing of it to commit."""
    with _opened(tmp_path / "work.db") as store:
        with pytest.raises(sqlite3.Error):
            await store.link_entities("e1", ["e2", object()], "about")  # type: ignore[list-item]
        await store.insert_entity(_task("e1", "alpha"))
        assert await store.get_linked_entity_ids("e1") == []


# -- The check at the start --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(_OLD_WRITE, id="older-version-wrote"),
        pytest.param(("DELETE FROM entities_fts WHERE id = 'e1'",), id="row-missing"),
        pytest.param(
            ("INSERT INTO entities_fts (id, content, payload) VALUES ('gone', 'alpha', '{}')",), id="row-of-no-entity",
        ),
        pytest.param(("UPDATE entities SET rowid = rowid + 100",), id="rowids-moved"),
        pytest.param(("UPDATE entities_fts SET id = 'e1' WHERE rowid = 2",), id="row-names-another"),
    ],
)
async def test_a_start_repairs_the_index(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, damage: tuple[str, ...],
) -> None:
    path = tmp_path / "work.db"
    with _opened(path) as store:
        await store.insert_entity(_task("e1", "alpha"))
        await store.insert_entity(_task("e2", "gamma"))
    _sql(path, *damage)
    assert _rows(path, "entities_fts") != _rows(path, "entities")  # the premise
    with caplog.at_level(logging.INFO, logger=_LOGGER), _opened(path) as store:
        assert await _hits(store, "alpha") == ["e1"]
        assert await _hits(store, "gamma") == ["e2"]
    assert _rows(path, "entities_fts") == _rows(path, "entities")
    assert f"{_REBUILT}; the check found 2 entities" in caplog.text


async def test_a_start_leaves_a_right_index_alone(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """A planted text shows it: a rebuild would take it away. The check compares no texts."""
    path = tmp_path / "work.db"
    with _opened(path) as store:
        await store.insert_entity(_task("e1", "alpha"))
    _sql(path, "UPDATE entities_fts SET content = 'sentinel' WHERE rowid = 1")
    with caplog.at_level(logging.INFO, logger=_LOGGER), _opened(path) as store:
        assert await _hits(store, "sentinel") == ["e1"]
    assert _REBUILT not in caplog.text


async def test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    path = tmp_path / "work.db"
    with _opened(path) as store:
        await store.insert_entity(_task("e1", "alpha"))
    _sql(path, *_OLD_WRITE)
    before = _rows(path, "entities_fts")
    assert len(before) == 2  # the premise
    with caplog.at_level(logging.WARNING, logger=_LOGGER), _opened(path, _FailsAtTheEnd(str(path))) as store:
        assert await _hits(store, "alpha") == ["e1", "e1"]
    assert _rows(path, "entities_fts") == before
    assert "could not be checked or rebuilt" in caplog.text
    with _opened(path) as store:
        assert await _hits(store, "alpha") == ["e1"]


async def test_two_starts_over_one_episodic_memory_leave_the_counts_equal(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    """The real mapper, which gives a meeting and a commitment new times at each start."""
    path = tmp_path / "work.db"
    documents = {
        "m1": "Meeting with the team about omega",
        "t1": "Finish the task about omega",
        "c1": "I promise an answer about omega",
        "x1": "omega and nothing else",
    }
    found = {"ids": list(documents), "documents": list(documents.values()), "metadatas": [{} for _ in documents]}
    episodic = SimpleNamespace(_collection=SimpleNamespace(get=lambda include: found))
    with caplog.at_level(logging.INFO, logger=_LOGGER):
        for _ in range(2):
            with _opened(path) as store:
                mapper = SemanticMapper(store=store, owner_id="captain", episodic_memory=episodic)
                assert await mapper.bootstrap_from_episodic(store) == 3
                assert sorted(await _hits(store, "omega")) == ["c1", "m1", "t1"]
            assert _rows(path, "entities_fts") == _rows(path, "entities")
    assert _REBUILT not in caplog.text
