# BF-1203: each entity of the semantic work store has one row in the text index

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, after review round 1 (the findings F1 to F5). The log line of a rebuild names its counts as those of the check (S-1.6, T-1, run R2); the promise of a repair says when it holds (2.4, 7, 8, 9, 15, Q-GK1); P6 says what the probe timed (2.1 and each place that uses it); the text that an erase leaves behind is #2376 now, and the block for #2333 has the docstring of `search` instead (9a). **One line of 2.4 (the bullet "The log") was corrected by the orchestrator, and not by the Architect, after review round 2 (F6): it now says that the INFO line is for a check and a rebuild that complete, and that a failure has the warning of the bullet above; the Architect's bridge was busy with another draft, and the reviewer gave the text.**
**Status:** drafted by reading. I ran no test and imported nothing: expected results and red cases come from reading. The behaviour of SQLite that the design rests on was run by the orchestrator in a scratch probe (P1 to P6, section 2.1). **Owning issue:** #2372. **This change ends it.**
**Dependencies:** AD-1448, AD-1452, AD-1455 and AD-1456 (the last two are candidates; T-2 and the report need them). **Read at:** the review tree of AD-1456's candidate, commit `c03d994a98356762b06441008c125ad13f2ea015`, tree `ac37b54555436c2e9354291c7f33fb778da431a5` (section 13). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid and names a line of that tree.
**Number:** BF-1203, reserved to this lane by the orchestrator (section 14). No AD number is needed.
**Kind:** one slice. One changed source file, one new and one changed test file, one generated document. No setting, dependency, table, route or trigger. **Size:** 8 edit blocks, 2 tracker blocks, 1 new file (8 test functions, 12 cases).

Design: holds: the probe shows that an FTS5 row is replaced when its rowid meets one (P4), that the upsert keeps that rowid (P3), and that a drop and a refill roll back together (P5), so one key and one transaction end the growth, and the old rows go by a rebuild whose SQL alone took 10 ms on 50,000 short rows (P6).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

The text index `entities_fts` of `src/probos/knowledge/semantic_store.py` gets a new row each time an entity is written, also for an entity that is there already. FTS5 replaces a row only where the new one has the same rowid, and `insert_entity` (`:269`) gives none. No statement removes a row.

- At every start `bootstrap_from_episodic` writes each classified episode again, and the sync writes each change of each connector again. So after n starts such an entity has n rows.
- Then `search` joins the index to `entities` and returns the entity n times. The route `GET /api/work/search` gives that list out as it is.
- A text that an entity no longer has stays in the index and still finds it.

## 2. Decisions

### 2.1 What the probe of the orchestrator showed (SQLite 3.50.4, Python 3.12.13; one host, one run, no bound)

| Probe | Result |
|---|---|
| P1 | three writes of one entity as today: 1 entity, 3 index rows, 3 hits |
| P2 | an `INSERT OR REPLACE` gives an entity a new rowid: 1 became 3 |
| P3 | an upsert keeps it |
| P4 | with the rowid of the entity, three writes leave 1 index row, and the old text finds nothing |
| P5 | drop, create, fill, an error and a rollback: the old index is back |
| P6, the SQL alone | one connection, no store, a file of 2,000 entities with short texts and 25 index rows each. **A delete by `id`:** 8.15 ms each, the mean of 200 in one transaction that was rolled back; `id` is not indexed there. For all 2,000 that is 16.3 s by multiplication. **On the file with 50,000 index rows:** the count of the index rows and the join 19.5 ms; drop, create, fill and commit 10 ms. **After the rebuild:** 200 pairs of upsert and replacement with one commit at the end 0.06 ms for each pair; the join alone 0.7 ms |

**What P6 does not say.** It is not the time of this change. The store commits once for each entity and hands each write to the executor, and its check has a third count, that of the entities. R2 measures the start, with the real store. No run measures the write of one entity, and nothing here rests on its time.

### 2.2 The key is the rowid of the entity

- **The entity is written by an upsert,** because a REPLACE would move it to another rowid (P2).
- **The index row is written from the entity's row,** with its rowid: `INSERT OR REPLACE INTO entities_fts (rowid, ...) SELECT rowid, ... FROM entities WHERE id = ?`. Now the REPLACE has a key to meet, and nothing is scanned.
- **The issue suggested a delete by `id` before the insert.** That reads the whole index for each entity, at every start. To skip entities that did not change does not help: a meeting gets its start and end, and a commitment its deadline, from the clock when the mapper gives none, so their payload differs each time.

### 2.3 One transaction for both writes

Today `run` commits each statement, and `insert_entity` calls it twice. The backend gets `run_all`, which takes a list of statements and applies all of them or none.

- **It replaces `run`,** which has no caller after this change (section 14).
- **How it begins.** The connection has the default isolation level of `sqlite3`, which opens a transaction before an `INSERT` and not before a `DROP`. So the method sends `BEGIN` itself. The connection as a context commits at the end and rolls back on an error.
- **The method `run_many` goes through it.** Today a link write that fails on its second row leaves an open transaction behind: the next write commits the first row, and the `BEGIN` of `run_all` would fail on it.
- **A cancelled caller.** `insert_entity` makes one call into the executor. If that has begun, it runs to its end in its thread; if not, nothing is written. This holds by reading; no case cancels a write.
- **An overlay with a backend of its own** has to add `run_all` to it, and that backend gets the statements of section 2.4. This repository has none (section 14). The SQL of the store was SQLite's before this change too.

### 2.4 The check at the start, and the rebuild

The constructor counts three things: the entities, the index rows, and the entities whose rowid holds their own `id` in the index. If the three are equal, the index is right. Otherwise it is dropped, created and filled from `entities`, in one transaction.

- **No version marker.** The check also finds a file that an older version of the ship wrote to, and one whose rowids a `VACUUM` by hand has moved. No code of `src/` runs one (section 14).
- **A rebuild and not "keep the newest row of each id":** one insert for each entity, and the texts that nobody has any more go too.
- **It blocks the start,** because it runs in the constructor, on the thread of the event loop. P6 has the time of the SQL alone for one small file, and R2 measures the real store on such a file. The live file had 164.7 MB on 2026-08-24, so there I expect a longer wait; the line in the log says how long the check, or the check and the rebuild together, took. A second process that holds the file can add the wait of `sqlite3` for a lock.
- **A failure does not stop the start.** It is logged as a warning with its trace, and the index stays as it was. Until a later start repairs it, a search can repeat an entity or miss one: a write then replaces whatever row has its rowid.
- **The log** has one INFO line when the check and any rebuild complete: that the index is right, or that it was rebuilt, with the entities, the index rows and the right ones among them **that the check found**. When the check or the rebuild fails, it has the warning of the bullet above and no INFO line of the result. The check reads before the transaction of the rebuild, so the line does not say how many rows the fill wrote: another process can write in between, and the fill takes what is there then.

### 2.5 Limits, said as they are

- The file does not get smaller. SQLite uses the freed pages again.
- The check compares counts and ids, not texts. A text that is wrong under the right rowid stays until its entity is written again; a case holds that such a file is not rebuilt. The store itself writes both in one transaction.
- An entity whose episode was archived or erased stays in `entities`. That is as before, and it is no part of #2372 (#2376 has the erased one, section 9a).

### 2.6 Rejected, each heavier or weaker than this needs

- A hash of `id` as the rowid: two ids can meet, and one of them is then lost without a word.
- An index that reads its texts from `entities` (external content): each delete there needs the old values.
- A `DISTINCT` in `search`: it hides the growth and keeps the old texts.
- A table of its own that maps ids to rowids, or an integer key for `entities`: a migration, for a number that SQLite has already.
- A rebuild in the background: two writers of one index while the bootstrap runs, to save a wait whose SQL took 10 ms on the small file of P6.

## 3. Implementation

In the commands `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1, T-1, T-2 and the generated report, subject `BF-1203: each entity of the semantic work store has one row in the text index (#2372)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2372.`

**Generated documents of C1, in this order after the blocks are applied and the new file is staged:**

1. `PY scripts/check_store_registry.py --update-baseline`. **It changes nothing:** the module creates the same three tables. A diff other than line ends is a hard stop.
2. `PY scripts/check_store_traces.py --write`, which has to exit 0, then stage the report. **Three lines of it change,** by reading:
   - the row of `entities`: `replace 1` becomes `upsert 1`;
   - the row of `entities_fts`: `replace 1` becomes `drop 1, replace 1`;
   - the line on statements that are handed over in a name: 264 calls become 263, in 92 modules as before.

**What the trace scan (AD-1456) asks of each statement.** Nothing needs an answer, in a declaration or in the baseline:

| Statement | How the scan reads it | What it needs |
|---|---|---|
| the upsert of `entities` | `upsert` of a current state | nothing |
| the REPLACE of `entities_fts` | `replace` of a current state. The registry reads `CREATE VIRTUAL TABLE` too, so this table is one that code creates | nothing |
| the `DROP` of `entities_fts` | `drop` of a current state. It is none of the 3 drops of a table that no code creates; that count stays | nothing |
| the fill, `INSERT INTO ... SELECT` | no change: a plain insert | nothing |
| `BEGIN` and the count | no change | nothing |

The scan reads each string where it is written, so a statement in a list that goes to `run_all` is read like one that goes to `execute`. **One trap is avoided in S-1.2:** the registry sees a table in a constant only if the constant is one text. A schema that is joined with `+` under one name would lose its three tables. So the two texts are two constants, joined in the call.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test, other than the comment of T-2, that needs a change to pass; a change of the report that is not among the three above; any run that would touch the vessel's live data.

### S-1: `src/probos/knowledge/semantic_store.py` (7 blocks)

S-1.1, the clock for the two log lines (`:14`).

SEARCH:
```python
import threading
import uuid
```
REPLACE:
```python
import threading
import time
import uuid
```

S-1.2, the index table leaves the schema (`:46`).

SEARCH:
```python
CREATE VIRTUAL TABLE IF NOT EXISTS entities_fts USING fts5(
    id UNINDEXED,
    content,
    payload,
    tokenize = 'unicode61'
);

CREATE TABLE IF NOT EXISTS entity_links (
```
REPLACE:
```python
CREATE TABLE IF NOT EXISTS entity_links (
```

S-1.3, its own constant, and the statements (`:62`).

SEARCH:
```python
CREATE INDEX IF NOT EXISTS idx_links_target ON entity_links (target_id);
"""
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS idx_links_target ON entity_links (target_id);
"""

#: The text index (BF-1203). A row has the rowid of its entity: FTS5 replaces a row only where the rowids meet.
_INDEX_TABLE = """
CREATE VIRTUAL TABLE IF NOT EXISTS entities_fts USING fts5(
    id UNINDEXED,
    content,
    payload,
    tokenize = 'unicode61'
);
"""

#: An upsert, because a REPLACE would give the entity a new rowid.
_WRITE_ENTITY = """INSERT INTO entities
    (id, entity_type, owner_id, created_at, modified_at, content, payload)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(id) DO UPDATE SET
        entity_type = excluded.entity_type,
        owner_id = excluded.owner_id,
        created_at = excluded.created_at,
        modified_at = excluded.modified_at,
        content = excluded.content,
        payload = excluded.payload"""

_WRITE_INDEX = """INSERT OR REPLACE INTO entities_fts (rowid, id, content, payload)
    SELECT rowid, id, content, payload FROM entities WHERE id = ?"""

_FILL_INDEX = """INSERT INTO entities_fts (rowid, id, content, payload)
    SELECT rowid, id, content, payload FROM entities"""

#: The index is right when the three counts are equal.
_COUNT_INDEX = """SELECT
    (SELECT COUNT(*) FROM entities) AS entity_rows,
    (SELECT COUNT(*) FROM entities_fts) AS index_rows,
    (SELECT COUNT(*) FROM entities e JOIN entities_fts f ON f.rowid = e.rowid
        WHERE f.id = e.id) AS matched_rows"""
```

S-1.4, the protocol (`:78`).

SEARCH:
```python
    def run(self, sql: str, params: tuple = ()) -> None:
        """Execute a write statement and commit."""
        ...
```
REPLACE:
```python
    def run_all(self, statements: list[tuple[str, tuple]]) -> None:
        """Execute write statements in order as one transaction: all of them, or none when one fails."""
        ...
```

S-1.5, the SQLite backend (`:108`).

SEARCH:
```python
    def run(self, sql: str, params: tuple = ()) -> None:
        with self._lock:
            self._conn.execute(sql, params)
            self._conn.commit()

    def run_many(self, sql: str, params_seq: list[tuple]) -> None:
        with self._lock:
            self._conn.executemany(sql, params_seq)
            self._conn.commit()
```
REPLACE:
```python
    def run_all(self, statements: list[tuple[str, tuple]]) -> None:
        # The connection as a context commits at the end and rolls back on an error.
        with self._lock, self._conn:
            self._conn.execute("BEGIN")  # sqlite3 opens no transaction before a DROP
            for sql, params in statements:
                self._conn.execute(sql, params)

    def run_many(self, sql: str, params_seq: list[tuple]) -> None:
        self.run_all([(sql, params) for params in params_seq])
```

S-1.6, the check at the start (`:260`).

SEARCH:
```python
        self._backend.setup(_SCHEMA)
        logger.info(
            "SemanticStore initialised for owner=%s db=%s", owner_id, db_path
        )
```
REPLACE:
```python
        self._backend.setup(_SCHEMA + _INDEX_TABLE)
        self._repair_index()
        logger.info(
            "SemanticStore initialised for owner=%s db=%s", owner_id, db_path
        )

    def _repair_index(self) -> None:
        """Rebuild the text index unless each entity has its one row there, under its own rowid (BF-1203).

        It compares counts and ids, not texts. The constructor calls it, so the start waits for it. After a failure
        the index stays as it was, and a search can repeat an entity or miss one.
        """
        started = time.perf_counter()
        try:
            counts = self._backend.query(_COUNT_INDEX)[0]
            entities, rows, matched = counts["entity_rows"], counts["index_rows"], counts["matched_rows"]
            if entities == rows == matched:
                logger.info(
                    "SemanticStore: the text index is right for %d entities (%.0f ms)",
                    entities, (time.perf_counter() - started) * 1000,
                )
                return
            self._backend.run_all([("DROP TABLE entities_fts", ()), (_INDEX_TABLE, ()), (_FILL_INDEX, ())])
            logger.info(
                "SemanticStore: text index rebuilt; the check found %d entities, %d rows, %d of them right (%.0f ms)",
                entities, rows, matched, (time.perf_counter() - started) * 1000,
            )
        except Exception:  # the start goes on
            logger.warning(
                "SemanticStore: the text index could not be checked or rebuilt and stays as it was; until a later "
                "start repairs it, a search can repeat an entity or miss one",
                exc_info=True,
            )
```

S-1.7, the two writes (`:273`).

SEARCH:
```python
        await loop.run_in_executor(
            None,
            self._backend.run,
            """INSERT OR REPLACE INTO entities
               (id, entity_type, owner_id, created_at, modified_at, content, payload)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            row,
        )
        # Update FTS index
        await loop.run_in_executor(
            None,
            self._backend.run,
            """INSERT OR REPLACE INTO entities_fts (id, content, payload)
               VALUES (?, ?, ?)""",
            (entity.id, entity.content, row[-1]),
        )
```
REPLACE:
```python
        # One call and one transaction: a caller that is cancelled leaves both writes or neither.
        await loop.run_in_executor(
            None,
            self._backend.run_all,
            [(_WRITE_ENTITY, row), (_WRITE_INDEX, (entity.id,))],
        )
```

### T-1: new file `tests/test_bf1203_one_index_row_for_each_entity.py`

```python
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
```

### T-2: `tests/test_ad1455_each_table_has_a_kind.py` (1 block)

T-2.1, a comment that S-1.7 makes untrue (`:27-28`). The kind and the cases stay.

SEARCH:
```python
#: index ``entities_fts``, where ``INSERT OR REPLACE`` meets no unique key and adds a row.
```
REPLACE:
```python
#: index ``entities_fts``, whose rows are those of ``entities`` (BF-1203).
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1203 (YYYY-MM-DD), #2372 -- each entity of the semantic work store has one row in the text index.** Ends #2372.
- **What was wrong.** Each start wrote one more row into the text index for every entity, so a search returned an entity once for each start, and an old text still found it.
- **Now.** An index row has the rowid of its entity, and the two are written in one transaction. A start checks the index and rebuilds it if it is not right; the log says what the check found and how long it took, or warns that the repair did not complete.
- **Limit.** The file does not get smaller; its free pages are used again.
- **Shown by.** `tests/test_bf1203_one_index_row_for_each_entity.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1203 -- a row of the text index has the rowid of its entity (YYYY-MM-DD, #2372)

**Decision.** FTS5 replaces a row only where the rowids meet. The semantic work store writes an entity by an upsert, which keeps its rowid, and its index row under the same rowid, in one transaction.

**The start checks and repairs.** Three counts have to be equal: the entities, the index rows, and the entities whose rowid holds their own id in the index. Otherwise the index is dropped and filled again in one transaction. There is no version marker, so a file that an older version wrote to is repaired too. A repair that fails is logged and does not stop the start.

**Rejected.** A delete by id before each insert: that column is not indexed, so each start would read the index once for each entity. A DISTINCT in the search: it hides the growth.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1203_one_index_row_for_each_entity.py -n 0 -q -rf` | 11 failed, 1 passed (section 5) |
| R2 (**the time of a rebuild**) | C1 | the orchestrator's own script: the file of P6 (2,000 entities, 25 rows each), opened by the real `SemanticStore` twice, with the log at INFO | first the line `text index rebuilt; the check found 2000 entities, 50000 rows`, then `the text index is right for 2000 entities`; the two times go in the pull request (the first is the check and the rebuild together) |
| R3 | C1 | the command of R1 | 12 passed |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | `PY scripts/check_store_registry.py --update-baseline`, then `git diff --stat` of the baseline | no change |
| R6 | C1 | `PY -P scripts/check_store_registry.py --check` and `PY -P scripts/check_store_traces.py --check` | exit 0 twice; five counts of 0 |
| R7 | C1 | G1 to G5 of section 7 | all pass |
| R8 (**again before the gate**) | the merged tree that the gate gets | both commands of R6 | exit 0 twice |

**What each red case of R1 fails on first** (a reading, to be compared with the run; 1 + 1 + 1 + 1 + 5 + 1 + 1 = 11):

- **Three hits for one:** `test_an_entity_that_is_written_again_has_one_row_and_one_hit`.
- **The old text still finds `e1`:** `test_a_changed_text_is_found_and_the_old_one_is_not`.
- **The comparison with `before`:** `test_a_failure_between_the_two_writes_leaves_both_as_they_were`. The entity has the new text.
- **The last line, `['e2']` for an empty list:** `test_a_link_write_that_fails_halfway_leaves_no_link`.
- **The five cases of `test_a_start_repairs_the_index`:** `older-version-wrote` two hits for `alpha`; `row-missing` no hit for `alpha`; `row-names-another` `e1` for `gamma`; `row-of-no-entity` and `rowids-moved` the comparison of the two tables.
- **The warning that is not there:** `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on`.
- **Six hits at the second start:** `test_two_starts_over_one_episodic_memory_leave_the_counts_equal`.

**The one that passes on the base** is `test_a_start_leaves_a_right_index_alone`: the base rebuilds nothing. M12 shows what it holds.

A first failure other than the one named here, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_an_entity_that_is_written_again_has_one_row_and_one_hit` | 1 | **red** | the issue: one row and one hit, and the rowid stays |
| `test_a_changed_text_is_found_and_the_old_one_is_not` | 1 | **red** | the row is replaced, and the upsert takes times, text and payload over |
| `test_a_failure_between_the_two_writes_leaves_both_as_they_were` | 1 | **red** | one transaction, and the next write passes |
| `test_a_link_write_that_fails_halfway_leaves_no_link` | 1 | **red** | no open transaction is left for the next write |
| `test_a_start_repairs_the_index` (`older-version-wrote`, `row-missing`, `row-of-no-entity`, `rowids-moved`, `row-names-another`) | 5 | **red** | each of the three counts is needed; the line in the log |
| `test_a_start_leaves_a_right_index_alone` | 1 | green | no rebuild of a right file, and the limit of the check |
| `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on` | 1 | **red** | the rebuild is one transaction; a failure is logged; the next start repairs |
| `test_two_starts_over_one_episodic_memory_leave_the_counts_equal` | 1 | **red** | the real mapper, two starts, equal counts, and no rebuild at a new file or at the second start |

Eight functions, 12 cases: 11 red and 1 green on the base.

**Existing tests that change:** the comment of T-2 in `tests/test_ad1455_each_table_has_a_kind.py`, and no statement of any.

**Checked and left:**

- The whole report: `tests/test_ad1448_store_trace_report.py` compares it with the tree, so it passes with the new report only.
- The kinds: in `tests/test_ad1455_each_table_has_a_kind.py` a table that is no history has to have a changing verb (`drop` and `replace`, `upsert`), and the kind of `entities_fts` is the one that a reader decided. Both stay. The links keep their `INSERT OR IGNORE INTO`.
- The answers and the reading of the scan: `tests/test_ad1456_a_change_of_a_history_needs_an_answer.py` and `tests/test_ad1452_store_trace_reading.py` do not name this module or its tables.
- The registry: the baseline that `tests/test_ad1256_store_registry.py` compares does not change.
- The store, the mapper and the route: `tests/test_semantic_store.py`, `tests/test_semantic_mapper.py` and `tests/test_work_routers.py` do not name the backend or the index. The first two were read whole: they ask through the public methods.
- The stop: `tests/test_issue1452_stop_leftovers.py` counts the calls of `close` and the open connections, one each as before. `tests/test_issue1419_failed_start_rollback.py` puts stand-ins in the place of the store.
- The census: for `tests/test_ad1346_admission_store_census.py` the file still has a write statement at the start of a string, so its row stays.
- The architecture baseline names `_SQLiteBackend.__init__`, which does not change.

**What is not tested:** a cancelled write (section 2.3); the time of the check and the rebuild, which R2 and the log give; the time of the write of one entity; a lock held by another process; a full disk.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/knowledge/semantic_store.py` | `(_WRITE_ENTITY, row)` | `(_WRITE_ENTITY.split("ON CONFLICT")[0].replace("INSERT", "INSERT OR REPLACE"), row)` | `test_an_entity_that_is_written_again_has_one_row_and_one_hit`, `test_a_changed_text_is_found_and_the_old_one_is_not`, `test_two_starts_over_one_episodic_memory_leave_the_counts_equal` |
| M2 | `src/probos/knowledge/semantic_store.py` | `_WRITE_INDEX = """INSERT OR REPLACE INTO` | `_WRITE_INDEX = """INSERT INTO` | `test_an_entity_that_is_written_again_has_one_row_and_one_hit`, `test_a_changed_text_is_found_and_the_old_one_is_not`, `test_a_failure_between_the_two_writes_leaves_both_as_they_were`, `test_two_starts_over_one_episodic_memory_leave_the_counts_equal` |
| M3 | `src/probos/knowledge/semantic_store.py` | `content = excluded.content,` | `content = entities.content,` | `test_a_changed_text_is_found_and_the_old_one_is_not` |
| M4 | `src/probos/knowledge/semantic_store.py` | `payload = excluded.payload` | `payload = entities.payload` | `test_a_changed_text_is_found_and_the_old_one_is_not` |
| M5 | `src/probos/knowledge/semantic_store.py` | `self._conn.execute("BEGIN")` | `self._conn.execute("SELECT 1")` | `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on` |
| M6 | `src/probos/knowledge/semantic_store.py` | `with self._lock, self._conn:` | `with self._lock:` | `test_an_entity_that_is_written_again_has_one_row_and_one_hit`, `test_a_changed_text_is_found_and_the_old_one_is_not`, `test_a_failure_between_the_two_writes_leaves_both_as_they_were`, `test_a_link_write_that_fails_halfway_leaves_no_link`, `test_a_start_repairs_the_index`, `test_a_start_leaves_a_right_index_alone`, `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on`, `test_two_starts_over_one_episodic_memory_leave_the_counts_equal` |
| M7 | `src/probos/knowledge/semantic_store.py` | `self._backend.run_all,` | `lambda statements: [self._backend.run_all([one]) for one in statements],` | `test_a_failure_between_the_two_writes_leaves_both_as_they_were` |
| M8 | `src/probos/knowledge/semantic_store.py` | `self.run_all([(sql, params) for params in params_seq])` | `[self.run_all([(sql, params)]) for params in params_seq]` | `test_a_link_write_that_fails_halfway_leaves_no_link` |
| M9 | `src/probos/knowledge/semantic_store.py` | `if entities == rows == matched:` | `if entities == rows:` | `test_a_start_repairs_the_index` (`rowids-moved`, `row-names-another`) |
| M10 | `src/probos/knowledge/semantic_store.py` | `== rows == matched:` | `== matched:` | `test_a_start_repairs_the_index` (`older-version-wrote`, `row-of-no-entity`), `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on` |
| M11 | `src/probos/knowledge/semantic_store.py` | `WHERE f.id = e.id` | `WHERE 1` | `test_a_start_repairs_the_index` (`row-names-another`) |
| M12 | `src/probos/knowledge/semantic_store.py` | `if entities == rows` | `if False and entities == rows` | `test_a_start_leaves_a_right_index_alone`, `test_two_starts_over_one_episodic_memory_leave_the_counts_equal` |
| M13 | `src/probos/knowledge/semantic_store.py` | `self._repair_index()` | `pass` | `test_a_start_repairs_the_index`, `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on` |
| M14 | `src/probos/knowledge/semantic_store.py` | `SELECT rowid, id, content, payload FROM entities"""` | `SELECT rowid + 1, id, content, payload FROM entities"""` | `test_a_start_repairs_the_index` |
| M15 | `src/probos/knowledge/semantic_store.py` | `except Exception:  # the start goes on` | `except KeyError:  # the start goes on` | `test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on` |
| control | `src/probos/knowledge/semantic_store.py` | `"""Release database resources."""` | `"""Release the database resources."""` | `none` |

Fifteen mutants and the control; no two share an Old text (M9, M10 and M12 overlap in one line; each runs alone). In M6 nothing is committed, and the next `BEGIN` fails; one of its cases waits for a lock until `sqlite3` gives up. In M10 the one case of the rebuild that fails reds on the missing warning, because its one entity and its second row share a rowid. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of `src/probos/knowledge/semantic_store.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the store, the mapper and the route | `test_bf1203_one_index_row_for_each_entity`, `test_semantic_store`, `test_semantic_mapper`, `test_work_routers` |
| G2 the scan, the registry and the report | `test_ad1455_each_table_has_a_kind`, `test_ad1448_store_trace_report`, `test_ad1452_store_trace_reading`, `test_ad1456_a_change_of_a_history_needs_an_answer`, `test_ad1256_store_registry` |
| G3 a real start and stop, and the files of a backup | `test_issue1452_stop_leftovers`, `test_issue1419_failed_start_rollback`, `test_ad1265_backup_coverage` |
| G4 the census of write statements | `test_ad1346_admission_store_census`, `test_ad1346_admission_store_writes`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_file_write_census` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1270_dormant_classes`, `test_ad1343_seam_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_bf925_guard_names` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** By name and by path, Grep over `tests/` of the tree of the header: (a) `semantic_store`, `SemanticStore`, `semantic_work`, `entities_fts`, `semantic_mapper`, `SemanticMapper`, `_SQLiteBackend`, `_StoreBackend`: the files of G1 and G3, `test_ad1455_each_table_has_a_kind`, the table of the census in a helper file that G4 reads, and `test_ad686b_oracle_write_semantic`, which has the letters in the name of a test and nothing of this store; (b) `check_store_traces`, `store-trace-report`, `store-baseline`: the files of G2, and `test_run_test_gate`, which names the scripts as steps and reads no report; (c) the readers of every source file: G4 and G5, as in the groups of AD-1456.

**Repository checks:** `compileall`; with `--check`: `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`; `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the report is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) After any order of writes each entity has one index row, under its own rowid. (b) The two writes of an entity, the rows of a link write and the three statements of a rebuild are each one transaction, and no failure leaves one open. (c) The check is true exactly when the two tables have the same rowids with the same ids. (d) A file that an older version wrote to is right after the first start whose rebuild completes, and a rebuild that fails leaves it as it was. (e) No exception of the check or the rebuild leaves the constructor, and each is logged with its trace. (f) The registry still finds three tables in this module. (g) The report differs in three lines. (h) The upsert sets each column that the REPLACE set.

## 8. Pull request paragraph

> **Each entity of the semantic work store has one row in the text index.** At each start the ship writes the tasks, meetings and commitments that it finds in its memory into the work store again. The text index took a new row each time, because FTS5 replaces a row only under the same rowid and the store gave none. So a search returned an entity once for each start, and a text that it no longer had still found it (#2372).
>
> Now an index row has the rowid of its entity. The entity is written by an upsert, which keeps that rowid, and both writes are one transaction. At each start the store compares three counts and rebuilds the index if they differ. A rebuild that completes makes the index of an existing file right. One that fails leaves the index as it was and logs a warning; the ship starts, and the next start tries again. On a file with 2,000 entities and 50,000 index rows the check and the rebuild together took [read from R2] ms, and the check of the right file [read from R2] ms, on one host.
>
> A link write that fails halfway no longer leaves its first rows for the next write to commit. The backend protocol of the store has `run_all` in the place of `run`; an overlay with its own backend needs the new method.
>
> The file does not get smaller; SQLite uses the freed pages again. No setting, table or route changes.
>
> BF-1203.

The orchestrator adds GitHub's own keyword line, so that the merge ends #2372.

## 9. The ending comment for the owning issue (after the merge; fill the brackets from the runs)

> **Merged by pull request [number], merge commit [commit] (BF-1203). This issue is done.**
>
> - **One row for each entity.** Writing it again replaces its index row (`test_an_entity_that_is_written_again_has_one_row_and_one_hit`), and an old text no longer finds it (`test_a_changed_text_is_found_and_the_old_one_is_not`).
> - **Two starts over one memory** leave both tables with the same rows, through the real mapper (`test_two_starts_over_one_episodic_memory_leave_the_counts_equal`).
> - **A file that exists is repaired** at the first start whose rebuild completes (`test_a_start_repairs_the_index`, five sorts of damage). A rebuild that fails leaves the index as it was, and the next start tries again (`test_a_rebuild_that_fails_leaves_the_index_and_the_start_goes_on`).
>
> **Not as the issue suggested.** A delete by `id` before each insert reads the whole index, because FTS5 keeps no index on that column. In a probe of the SQL alone one such delete took 8.15 ms on average on a file with 50,000 index rows, and each start would need one for each entity it writes.
>
> **What happens at the next start of the ship.** The store checks the index of `semantic_work.db` while the start waits, and rebuilds it if the check finds a mismatch. The store then logs one of three lines, the first two at the level INFO:
>
> - "text index rebuilt; the check found ... entities, ... rows": the repair is complete, and a search of the work store returns each entity once. The line has the counts from before the rebuild, and the time of the check and the rebuild together; on a test file with 50,000 index rows that was [read from R2] ms.
> - "the text index is right": the check found nothing to repair. This is what a start after a complete repair says, unless something damaged the index in between; then it is rebuilt again.
> - A warning, "the text index could not be checked or rebuilt and stays as it was": the repair did not complete, for example because another process held the file. The ship runs, a search can still repeat an entity or miss one, and the next start tries again.
>
> **Nothing has to be set or run.** If the warning comes back at each start, its trace says why. The file does not get smaller, and the free space in it is used again.
>
> **Not a part of this:** an entity whose episode was erased or archived stays in the work store. The erased one is #2376.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

Two findings, both older than this change and not made worse by it. R1 has its own issue and keeps its number, so R2 is the one item of the block. (These are numbers of findings, not the runs of section 4.)

**R1 is #2376, and the block does not repeat it.** An erased episode keeps a copy of its text in the semantic work store (P2, ordinary reach). What its repair needs from this slice:

- **One transaction.** `run_all` takes the delete of the entity and the delete of its index rows together, so the two go or stay together, and a failure reaches the caller.
- **Every index row of that id.** On a file whose repair did not complete, rows of the entity can stand under other rowids. So the erase deletes from the index by `id`, which reads the whole index (P6); that is a cost for one erase, not for each write.
- **Also when the ship has no open store.** `run_all` belongs to an open backend, so the erase needs a way to the file without one. #2376 does not say this yet.
- **The check at the start is a second line only.** An index row that an erase missed has no entity, so the counts differ and the next start whose rebuild completes removes it (section 15). It does not remove an entity.

**R2 is recorded and not repaired here:** only a caller that injects a callback reaches it, and this repository has none (section 14).

```markdown
## From BF-1203 (#2372, one index row for each entity of the semantic work store)

- [ ] **R2, P3, injected-only reach, older than that change, by reading only: the docstring of `SemanticStore.search` promises another order than the code gives.** Lines of `src/probos/knowledge/semantic_store.py` in the tree with BF-1203. The docstring (`:444-447`) says that an injected `semantic_search_fn` is called first for a ranked list of ids, and that the keyword results are appended to it. The code asks the keyword index first (`:455-468`). Then it appends the entities that the callback names and the index did not give (`:472-486`), by an `IN` query without an order, so the rank of the callback is lost. The constructor call in `src/probos/runtime.py` passes no callback, so the ship does not reach it today. Smallest repair: the docstring says keyword results first, then the semantic additions in no promised order. (R1 of that contract is #2376.)
```

## 10. Acceptance criteria

- [ ] One entity has one index row and one hit, however often it is written (T-1, first two tests).
- [ ] The two writes are one transaction (T-1, `test_a_failure_between_the_two_writes_leaves_both_as_they_were`).
- [ ] A damaged file is repaired at the start, a right one is left alone, and a repair that fails does not stop the start (T-1, the second part).
- [ ] Two starts through the real mapper leave equal counts (T-1, the last test).
- [ ] The runs R1 to R8 of section 4 gave the named results; the mutation table held.
- [ ] The report differs in the three lines of section 3; `--update-baseline` changes nothing.
- [ ] `git diff --cached --stat` over C1 shows five paths.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] After the merge #2372 has the comment of section 9 and is ended, and #2333 has the block of section 9a (R2). R1 is #2376 and is not in it.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 10 SEARCH/REPLACE blocks: 8 edit blocks, which is what the script's verdict shows, and 2 trackers (Q-GK1 and Q-GK2, whose SEARCH heading has words after it). The edit blocks: 7 in `src/` (S-1), 1 in `tests/` (T-2). One new file beside this contract (T-1), which the verdict does not count as an edit block. The labels in order: S-1, T-1, T-2.

- **Paths:** five in C1, four in C2, nine in all. C1 is this contract; `src/probos/knowledge/semantic_store.py`; `tests/test_bf1203_one_index_row_for_each_entity.py` and `tests/test_ad1455_each_table_has_a_kind.py`; `docs/development/store-trace-report.md`.
- **Generated:** in C1 the baseline by `PY scripts/check_store_registry.py --update-baseline` (**no change**), and the report by `PY scripts/check_store_traces.py --write` after the new file is staged (**three lines change**). No config reference and no facade. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders 2, in the tracker blocks.
- **Answers:** 0 new, 0 changed. Counts of the trace report: none of its table of counts changes.
- **Tests:** T-1 8 functions, 12 cases (11 red, 1 green on the base); one existing file changes, in a comment; slow 0.
- **Mutants:** 15 (M1 to M15; each anchor is one line or a part of one, and no two share an Old text), control 1.
- **Focused groups:** 6 (G1 to G6), with 4, 5, 3, 4, 8 and 1 files.
- **Items for #2333:** 1 new (R2). R1 is #2376.

**Batching:** after AD-1455 and AD-1456, in the same gate or a later one. An item that adds a table or changes SQL goes before or after it, and both generators run again after the last.

## 11. What this does not change

The tables and their columns; the kind of each and the baseline of stores; `search`, its order and the optional semantic search; the mapper and what it takes for a task; the sync; the routes; `link_entities` for a write that passes; the backup and its inventory; what an erase reaches; any setting.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `c03d994a98356762b06441008c125ad13f2ea015`, tree `ac37b54555436c2e9354291c7f33fb778da431a5`)

Read in the work tree `G:\tmp\bld-ad1456g`. By `git show` of `refs/tmp/ad1456-review-r4b` the commit has this tree and the parent `3825685a8789799992820332afcc722e7f8bf04e` (AD-1455's candidate). By `git diff --stat` against main (`e11d2bb746aa697d598869aa718977ab29a7dc8c`), `src/probos/knowledge` and the mapper are the same there, so S-1 applies to main as well. **The builder checks each anchor again on the final base.**

| Claim | Evidence (file: search string) |
|---|---|
| The index write has no rowid, and each statement commits | `src/probos/knowledge/semantic_store.py`: `INSERT OR REPLACE INTO entities_fts (id, content, payload)`; `def run(` with `self._conn.commit()` |
| The search joins the two tables without DISTINCT | the same: `JOIN entities_fts fts ON fts.id = e.id` |
| The connection has the default isolation level, and is used from other threads | the same: `sqlite3.connect(db_path, check_same_thread=False)` |
| A count can be read by its name | the same: `row_factory = sqlite3.Row` |
| The bootstrap writes each classified episode, and swallows a failed write | `src/probos/integrations/semantic_mapper.py`: `await store.insert_entity(entity)`, then `failed to insert ` |
| The sync writes each change again | the same: `await self._store.insert_entity(entity)`, `datetime(2000, 1, 1` |
| A meeting and a commitment get times of now | `src/probos/types.py`: `start_time: datetime = field(default_factory=`, `deadline: datetime = field(default_factory=`; `_make_entity_from_episode` in the mapper gives neither |
| The store is made at each start, with no guard around the constructor | `src/probos/runtime.py`: `self._semantic_store = SemanticStore(`; the `try` below it is around the bootstrap. So a failure of the check that left the constructor would stop the start, and S-1.6 keeps it in |
| The route returns the list as it is | `src/probos/routers/work.py`: `results = await store.search(query)` |
| The three tables have their kinds, and the index is a current state | `docs/development/store-baseline.yaml`: `- module: probos.knowledge.semantic_store` |
| A virtual table counts as created | `scripts/check_store_registry.py`: `_TABLE_NAME_RE = re.compile(`, with `(?:VIRTUAL\s+)?` |
| A constant is read only if it is one text | the same: `(a) a named constant bound to a schema literal`, and `isinstance(node, ast.Constant)` in `_sql_of` |
| Only a history, a table that no code creates and one in a variable need an answer | `scripts/check_store_traces.py`: `def _asking(`; `def orphan_changes(` asks `kinds_of`, which is not empty for this table |
| The verbs, and a string in a list is read | the same: `_CHANGES: tuple` (`replace`, `upsert`, `drop`); `def _texts(`, which goes down into each child |
| 264 handed-over calls, 4 of them here, 3 after the change | `docs/development/store-trace-report.md`: `264 calls of execute`. Here today: `setup`, `run`, `run_many`, `query`. After: `setup`, `run_all`, `query`; `execute("BEGIN")` has its text |
| What a row in the report is today | the same: `entities_fts` and `entities`, each `replace 1` |
| The live file | `src/probos/infrastructure/backup_inventory.py:136`: `semantic_work.db     164.7 MB, semantic_work=378,893`. The comment gives the number under the stem of the file. No table has that name and the comment does not say what was counted, so nothing here rests on it; the size is what 2.4 uses |
| The census keeps its row | `SQL_WRITE_STARTS` has `INSERT\s+(?:OR\s+[A-Z]+\s+)?INTO`, at the start of a string: `_WRITE_ENTITY` has it |
| Tests run without a mark for asyncio | `pyproject.toml`: `asyncio_mode = "auto"` |
| **Revision, read in `G:\tmp\bld-bf1203a`:** the counts are read before the transaction of the rebuild | `semantic_store.py:303`: `counts = self._backend.query(_COUNT_INDEX)[0]`; `:311`: `self._backend.run_all([("DROP TABLE entities_fts"` |
| What P6 timed | the probe script of the orchestrator, `probe-fts-2372.py`: `:104` a sample of 200 ids; `:105-110` the deletes and the rollback; `:111-115` the count and the join; `:116-121` the rebuild; `:124-128` the pairs, with one commit after the loop; `:130-132` the join alone |
| The search asks the keyword index first | `semantic_store.py:441-495`: `# Keyword search via FTS5`, then `keyword_entities.append(e)` after the query with `WHERE id IN` |

**From what I know of Python 3.12 and SQLite, not from this code,** each with what shows it: a connection as a context commits, or rolls back on an exception (T-1, third test; M6); `BEGIN` by hand is allowed at the default isolation level, and the inserts after it open no second transaction (T-1, first test); an FTS5 table can be renamed by another connection (T-1, third test); `UPDATE` can set the rowid of a table whose key is a text (T-1, `rowids-moved`); a call that the executor has begun is not stopped by a cancelled caller (not tested).

## 14. Absence Verified (2027-01-01)

```
CLAIM: no other code of src/ or tests/ calls run of this backend
RUN:   Grep, src, pattern: _backend\.run\b|_backend\.run\(|\.run_many\b|_StoreBackend|run_all\b; and tests, pattern:
       _SQLiteBackend|_StoreBackend
FOUND: src: the two calls in insert_entity, the one of run_many, the protocol and the constructor; run_all only in
       qualification, another class. tests: none
HOLDS: yes, for this repository

CLAIM: this repository has no second backend of the store
RUN:   Grep, src and tests, pattern: _StoreBackend; and src, tests, scripts, tools, cowork, desktop, pattern: SemanticStore\(
FOUND: _SQLiteBackend only; the constructor is called in runtime.py and three test files, without backend
HOLDS: yes; the commercial overlay was not read

CLAIM: nothing else names the index or writes to these tables
RUN:   Grep, src, pattern: semantic_store|SemanticStore|semantic_work|entities_fts
FOUND: entities_fts in semantic_store.py only; the others are the mapper, the runtime, the route, the stop and a comment in the
       backup inventory
HOLDS: yes

CLAIM: no code of src/ runs VACUUM
RUN:   Grep, src/probos, pattern: VACUUM
FOUND: none
HOLDS: yes

CLAIM: the erase of an episode does not reach the semantic work store
RUN:   Grep, src/probos/cognitive/episodic.py, pattern: semantic_work|semantic work|SemanticStore|AD-750; the same over __main__.py
FOUND: none in either
HOLDS: yes, with the list of the claim before

CLAIM: no document but the generated report repeats the statements of this store as current
RUN:   Grep, *.yaml, *.json, *.md, *.py of the whole tree, pattern: entities_fts|meets no unique key|semantic_store\.py
FOUND: the report, the baseline, the comment that T-2 changes, and contracts of earlier items
HOLDS: yes

CLAIM: no other issue is about this, and #2333 has nothing of it
RUN:   gh issue list --state all --search, with: entities_fts; semantic store duplicate full-text; erase episode copy
       semantic_work; semantic work layer erased episode text stays; and the body of #2333 for semantic_store, entities_fts
       and semantic work
FOUND: #2372 for the first two; nothing on this store for the others; none in #2333
HOLDS: yes, as far as the search of GitHub goes
LATER: (2027-01-01) #2376 was filed at 22:18:49Z, after this search, for the erased text. The orchestrator searched the issues
       of every state before it, with: semantic_work erase; semantic_work.db erase; entities_fts erase, and found nothing

CLAIM: no code of this repository gives the store a semantic_search_fn (added in the revision of 2027-01-01)
RUN:   Grep, the whole built tree of review round 1, *.py, pattern: SemanticStore\(|semantic_search_fn
FOUND: semantic_search_fn in semantic_store.py only; the constructor is called in runtime.py (db_path and owner_id) and in
       four test files, one of them T-1's, none with it
HOLDS: yes; the commercial overlay was not read

CLAIM: the number is free
RUN:   git log --all --grep=BF-1203; gh issue list --state all --search "BF-1203"; Glob prompts/bf-1*.md; Grep for BF-12 in
       docs/development/roadmap.md of the draft tree; and BF headings in PROGRESS.md and DECISIONS.md of the base
FOUND: no commit, no issue with it in the title, no file, no line; the headings go to BF-1213 without BF-1203
HOLDS: yes; the orchestrator's enumeration of 21:41Z has BF-1216 as the highest in use and BF-1203 as reserved to this lane
```

**Not verified:** I ran nothing. That the two statements with a rowid pass through the driver as written here is P3, P4 and P5 for their shape and R3 for this text. The live file was not read.

**Existing names that hold one of the letter groups this contract avoids:** `close` (the method of the store, of its backend and of a connection) and `LogCaptureFixture` (pytest's type, in T-1), and no other.

## 15. Prior Art and Blind Spots

**Inside.** The text index of the episodes (`episode_fts` in `src/probos/cognitive/episodic.py`) is another table with its own rules and was not taken as a pattern. AD-750 made this store; AD-1455 found the growth while it read the statements.

**Outside.** No web search was made: this is a defect in one file, and the probe asked SQLite itself.

**Blind spots, and what was decided:**

- **The upsert must come first.** The rowid as the key, with the REPLACE of today, would be as wrong as before (P2). M1 holds it.
- **The guard against one leftover can fail on another.** A `BEGIN` fails if an earlier write left a transaction open, and `run_many` did. So it goes through the same method.
- **Going back to an older version and forward again** damages the file once more, and the next start of this version whose rebuild completes repairs it (case `older-version-wrote`).
- **An erase that will delete from `entities`** (#2376, section 9a) has to take its index rows in the same transaction. If it misses one, the check finds it, and the next start whose rebuild completes removes it.
