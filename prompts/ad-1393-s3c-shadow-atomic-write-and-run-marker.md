# AD-1393 S3c (#1973): the shadow batch write lands whole per chunk or not at all, and each shadow row carries the run marker of the shadow that wrote it, which the replay keys on

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18 (oracle run; Revision 1 at the end)

**Status:** drafted; **oracle executed** (section 19, Revision 1). What the oracle could not run is listed in section 19, "Not run here". **Owning issue:** #1973 (AD-1393), a slice of epic #1972. The PR refers to it with `Refs #1973`. No new AD or BF number: this settles the two items of comment 7813806314 on #1973. **Base:** origin/main `4bc70487`. **Size:** about 120 source lines changed in 6 files, one new test file (16 functions, 34 cases), two S3b tests amended in place (Section 7; one gains two cases). **Build estimate:** 3 hours.

---

## 0. What S3a and S3b decided, cited and not re-decided

- S3a (`prompts/ad-1393-s3a-shadow-attention-policy.md`): the shadow table, `shadow_row`, the bounded buffer, `flush` counting `written` and `lost`, the setting `cognitive_journal.crew_attention_shadow` (false by default, `config_models/emergence.py:384`), the wiring in `_wire_crew_attention_shadow` (`startup/finalize.py:4488-4507`) and the retention and row cap in `prune` (`journal.py:483-500`). Unchanged here except as sections 6.1 to 6.4 state.
- S3b (`prompts/ad-1393-s3b-attention-replay-report.md`, round-three decision in comment 7814328277): `replay` (unchanged here), the read of the newest `MAX_REPLAY_ROWS` rows by time (selection unchanged here), `would_block_report` (unchanged), the boots from the vessel clock (BF-1018) and the four conditions under which the replay repeats the shadow's decisions. This slice keeps those four conditions for rows without a run marker and states a smaller set for rows with one (section 3, D3).
- Comment 7813806314 recorded both items and the decision to land them as one slice before the shadow week starts. Item 1's "Smallest correction" named a SAVEPOINT. The oracle measured that design and it is rejected (section 3, D1; section 19, P1).

## 1. Interface (named first)

| Symbol | Where | Change |
|---|---|---|
| `SHADOW_ROWS_PER_STATEMENT` (= 64) | `cognitive/journal.py` | new module constant |
| `CognitiveJournal.record_crew_attention_shadow(rows) -> int` | `cognitive/journal.py` | same signature; one INSERT statement and one commit per chunk of 64 rows; returns the rows of the chunks that committed |
| `CognitiveJournal.get_crew_attention_shadow_rows(until, *, limit)` | `cognitive/journal.py` | same signature and selection; rows returned in write order, with `run_id` |
| table `crew_attention_shadow` | `cognitive/journal.py` | 15th column `run_id TEXT NOT NULL DEFAULT ''`; `start()` adds it to a 14-column table |
| `SHADOW_COLUMNS` | `cognitive/crew_attention_policy.py` | gains `"run_id"` at the end |
| `shadow_row(..., run_id: str = "")` | `cognitive/crew_attention_policy.py` | new keyword; the row gains `run_id` |
| `CrewAttentionShadow(..., run_id: str \| None = None)`, `.run_id`, `MAX_RUN_ID_CHARS` (= 64) | `cognitive/crew_attention_shadow.py` | new keyword, property and constant |
| `replay_report(...)` | `cognitive/crew_attention_replay.py` | same signature; shadow rows replayed by run marker; report gains `run_ids` and `rows_without_run` |
| `GET /api/journal/crew-attention/replay` | `routers/journal.py` | docstring only; the response gains the two keys above through `replay_report` |
| log line of `_wire_crew_attention_shadow` | `startup/finalize.py` | names the run marker |

## 2. Problem

1. **Partial batch.** `record_crew_attention_shadow` (`journal.py:667-689`) writes the batch with one `executemany` and one commit. `executemany` runs one statement per row, so when row k raises, rows 1 to k-1 stay in the connection's pending transaction. The method returns 0 and `CrewAttentionShadow.flush` (`crew_attention_shadow.py:87-89`) counts the whole batch in `lost`, but the next commit by any writer on the same connection (`record`, `record_cycle_post` and the others, each `execute` then `commit`, for example `journal.py:657-663`) publishes those rows. The counters then disagree with the table and the S3b replay sees rows the shadow counted lost. Reach: a storage error midway (injected only; comment 7813806314).
2. **No run marker.** The table (`journal.py:233-253`) records no boot. The replay (`crew_attention_replay.py:128-147`) starts a new ledger at each boot the vessel clock recorded (`routers/journal.py:148-149`) and replays rows in time order (`journal.py:1326`). Its decisions repeat the shadow's only under four conditions (`routers/journal.py:121-124`): every boot recorded, every boot later than every row of the run before it, no row of a run missing before its last, and a wall clock that never stepped back.

## 3. Solution (the decisions; the conditions are stated here and in the docstrings only)

**D1. The write: one multi-row INSERT statement per chunk of 64 rows, then a commit; no SAVEPOINT and no ROLLBACK.**
- SQLite backs out the rows of a statement that fails: the ABORT conflict algorithm undoes the statement's own changes and keeps the transaction (lang_conflict.html); after SQLITE_FULL, SQLITE_IOERR, SQLITE_BUSY or SQLITE_NOMEM it undoes the statement or rolls back the whole transaction (lang_transaction.html, "Response To Errors Within A Transaction"). A chunk whose INSERT raised therefore leaves none of its rows behind, and this method touches no other writer's row. Measured (section 19, P3): a NOT NULL failure on the second row of a three-row INSERT, and a trigger raising ABORT on the second row, each leave zero rows of the statement, and a row another writer had pending is committed afterwards.
- The method returns the rows of the chunks whose INSERT and commit both returned. The first chunk that raises ends the write; later chunks are not tried (a storage error tends to repeat). So `written` and `lost` agree with the table, with two exceptions stated in the docstring: a chunk whose **commit** raised leaves its rows in the transaction, where a later commit by another writer may publish them uncounted; and a **cancellation** is not caught (an INSERT already queued on aiosqlite's thread may still run). Neither is new: both hold for today's single commit.
- Chunk size 64: 15 bound values a row, 960 a statement, under 999, the default limit before SQLite 3.32.0 (32,766 from 3.32.0; this host's Python bundles 3.50.4, section 19 P5). Measured cost (P6): up to 64 rows, one statement and one commit, as today; 10,000 rows (the buffer's bound, `crew_attention_shadow.py:39`), 157 statements and commits in 0.46 s against 0.03 s for one `executemany`; 40,000 rows (4x), 625 and 1.33 s: linear. Each chunk awaits aiosqlite, so the loop gives the event loop a turn per chunk (rule j).
- **Rejected: the SAVEPOINT of comment 7813806314.** The journal shares one aiosqlite connection among coroutines, and any other coroutine runs at each `await`. Measured with a real journal and one `record_cycle_post` started just before the write (P1): with no failure, the other writer's COMMIT lands between `SAVEPOINT` and `RELEASE`, commits the whole batch and removes the savepoint, so `RELEASE` raises "no such savepoint" and the method returns 0 with all 3 rows visible; with a failure on row 2, the same COMMIT publishes row 1 and `ROLLBACK TO` raises, leaving 1 row visible. A savepoint is not atomic across awaits on a shared connection; one statement is (it runs as one aiosqlite call). Also rejected: a second connection for the shadow (a second writer on the file, SQLITE_BUSY between them under the journal's rollback-journal mode); one statement for the whole batch through `json_each` (one bound value, but the column conversion moves into SQL and NaN handling depends on the SQLite build's JSON5 support).

**D2. The marker: a per-shadow run id written on each row.**
- `CrewAttentionShadow.__init__` takes `run_id: str | None = None`; None takes `uuid.uuid4().hex` (32 hex digits). An explicit value must be a `str` of 1 to `MAX_RUN_ID_CHARS` (64) characters, else ValueError. Every row the shadow buffers is built with it (`shadow_row(..., run_id=self._run_id)`), and the buffer is made in the same `__init__`, so no row of a shadow exists before its marker.
- The startup builds one shadow per boot: `finalize_startup` calls `_wire_crew_attention_shadow` once (S3a test `test_startup_wires_the_shadow_before_the_proactive_loop_starts_and_hands_it_to_the_router`, `len(wiring) == 1`), and the shadow's online ledger is made in the same `__init__` (`crew_attention_shadow.py:56`). So the rows of one marker are the rows one online ledger decided. Construction in `_wire_crew_attention_shadow` is unchanged (`CrewAttentionShadow(journal=journal)`); the log line names the marker so the Captain can match runs with boots.
- Restart: a new process builds a new shadow with a new marker. A clock that steps back does not change the marker, and the replay follows write order within a run (D3). A boot that records no marker: a build without this slice, writing to a table that has the column, writes `''` (the column default); such rows are "without a marker". A boot that builds two shadows (not done by the startup) gives two markers; the replay treats them as two runs, which is what the two online ledgers were.
- **Rejected:** a ledger checkpoint row at each boot (a second row kind in the table, and the replay would still have to order rows around it); the vessel clock's interval ids (the clock is a separate service and the dependence on it is what this removes); a runtime-wide boot id (none exists: the only one is `admission/recorder.py:164`, private to that recorder).

**D3. The replay keys on the marker; the read returns write order.**
- `get_crew_attention_shadow_rows` keeps S3b's selection (the newest `limit` rows by `at`, ties by rowid, with `at` before `until`) and returns them ordered by rowid, with `run_id`. For this table (no INTEGER PRIMARY KEY), SQLite gives a new row one more than the largest rowid present (autoinc.html), so rowid order is write order; within one flush it is buffer order (P3: a 500-row VALUES list keeps its order) and the buffer is in `observe` order.
- `replay_report` groups shadow rows by marker (`_run_of(row)`: `run_id` when it is a `str`, else `''`). Each marker's rows, in the order read, are replayed by `replay` on a ledger of their own (one `replay` call per marker, so one ledger is alive at a time); `boots` do not apply to them. Rows without a marker, and every cycle row, are replayed in one call with `boots`, as S3b did. `would_block_report` is order-independent except for the agreement, and `recorded` is built in the same grouped order, so the pairs and the recorded decisions stay aligned.
- New report keys: `run_ids` (distinct markers among the rows read) and `rows_without_run`. `restarts` and `first_restart` now count the boots inside the span of the rows without a marker (for a read with no marked row, the same values as before).
- **When the replay repeats the shadow's decisions, at the shadow's parameters.** A run: from its first row, when that row is among the rows read and no row of the run is missing before its last (a buffer drop, a write the shadow counted lost, a prune or the read's cut removes rows). The marker removes conditions 1, 2 and 4 of S3b for marked rows; condition 3 (no missing row) remains, and D1 makes the `lost` count agree with the table so a reviewer can see it. Rows without a marker: S3b's four conditions, unchanged. These conditions are stated here and in `replay_report`'s docstring; the router's docstring, the trackers and the PR point there.
- Measured (P8, after applying): replay of 50,000 rows with 1, 7 and 50,000 markers, and of 200,000 rows (4x `MAX_REPLAY_ROWS`), section 19.

**D4. The column reaches an existing table.** `start()` reads `PRAGMA table_info(crew_attention_shadow)` after the idempotent CREATE and runs `ALTER TABLE crew_attention_shadow ADD COLUMN run_id TEXT NOT NULL DEFAULT ''` when the column is absent. A 14-column table from S3a gains it at the end, where the new CREATE has it, so both tables have the column order of `SHADOW_COLUMNS` (M1). A failure is logged at WARNING and the journal goes on starting (log-and-degrade): a table still without the column makes the shadow's writes return 0 (counted `lost`) and the shadow read return None (`available: false`), and touches nothing else. The setting off (the default) builds no shadow, so nothing writes the column; the migration runs at every journal start whatever the setting, because the schema does (`journal.py:327`). Rows written before the column read back with `run_id = ''`.

**D5. Failure semantics (question 3).**
| Case | What happens | Test |
|---|---|---|
| the journal is not started | the write returns 0, counted `lost` (S3a, unchanged) | S3a `test_flush_writes_the_rows_and_a_full_buffer_drops_its_oldest` |
| a chunk's INSERT raises | none of its rows remain; the write returns the rows of earlier chunks | A1, A2 |
| a chunk's commit raises | returns the rows of earlier chunks; this chunk's rows may be published later (docstring) | A4 |
| cancelled during a write | CancelledError propagates; the batch is not counted | A5 |
| the migration raises | WARNING; writes return 0, the read returns None | M2 |
| `uuid.uuid4()` raises (no randomness source) | the construction raises, as any construction failure in `_wire_crew_attention_shadow` does today; setting off, no construction | not tested (os.urandom) |
| two shadows on one journal at once | rows interleave by rowid; each marker replays on its own ledger | R1 |
| a second `CognitiveJournal` on the same file | a second connection; rows interleave by rowid, each with its shadow's marker (R1's logic); SQLITE_BUSY between the two connections is counted `lost` | not tested (not built by the startup) |

**D6. Inputs (rule e).**
| Parameter | Value | Result | Test |
|---|---|---|---|
| `CrewAttentionShadow(run_id=)` | None | a new uuid4 hex | M3 |
| | `""`, 65 characters, `7`, `7.5`, NaN, infinity, `10**30`, `True`, `b"r"` | ValueError | I1 |
| | 64 characters | accepted | I1 |
| `record_crew_attention_shadow` row | `at` NaN | SQLite binds NaN as NULL; NOT NULL refuses the chunk: 0 rows | I2 |
| | `at` infinity | stored | I2 |
| | `cost_tokens` `10**30` | sqlite3 refuses to bind it (OverflowError): 0 rows | I2 |
| | `run_id` of 100,000 characters, or `""` | stored | I2 |
| | no `run_id` key | KeyError inside the chunk's `try`: 0 rows | I2 |
| `replay_report` row `run_id` | None, `7`, `b"r"`, `""`, a missing key | a row without a marker | I3 |

**What the Captain sees and does after the merge (question 4).** Nothing is armed: the setting stays false (`emergence.py:384`) and `config/system.yaml` is not touched. At the next journal start the table gains the column (no row changes). Decision 6 of the review packet stands: turn `cognitive_journal.crew_attention_shadow` on in `config/system.yaml` at the restart after this slice merges, so the week's rows carry markers. Read-only checks once armed: the vessel log line `AD-1393 S3a: the shadow attention policy is on (run <32 hex>)`; `sqlite3 -readonly <data>/cognitive_journal.db "SELECT run_id, COUNT(*), MIN(at), MAX(at) FROM crew_attention_shadow GROUP BY run_id"` (one group per boot since arming); and `GET /api/journal/crew-attention/replay?hours=168` with `run_ids`, `rows_without_run` and `agreement`, read beside the shadow's `lost` and `dropped` counts.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #1973.`. Subjects follow `#1973: <text> (Refs #1973)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the shadow chunk write and the run marker`. Path: `prompts/ad-1393-s3c-shadow-atomic-write-and-run-marker.md`.
2. **Apply** section 6, then the tests of section 7, then section 8.
3. **Review** (section 11).
4. **Commits.**
   - **Code.** Text: `The crew attention shadow writes each chunk whole or not at all, and each row carries its run marker`. Paths (8):
     - `src/probos/cognitive/journal.py`
     - `src/probos/cognitive/crew_attention_policy.py`
     - `src/probos/cognitive/crew_attention_shadow.py`
     - `src/probos/cognitive/crew_attention_replay.py`
     - `src/probos/routers/journal.py`
     - `src/probos/startup/finalize.py`
     - `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` (new)
     - `tests/test_ad1393_s3b_attention_replay_report.py`
   - **Trackers.** Text: `Trackers: the shadow chunk write and the run marker`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case. New source and test text avoids the three substrings too (no "prefix", "fixture", "disclose"; the test helper `_Wrapped` passes attribute reads through `__getattr__` and names no connection method that holds "clos"). Write "pending transaction", not the ledger word.

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `ui/`, `src/probos/config_models/`, `cognitive/cycle_cause.py`, `proactive.py`, `ward_room_router.py`, `storage_declarations.py`, `tests/test_ad1393_s3a_shadow_attention_policy.py`, or any file not in section 4. Do not read or write `%LOCALAPPDATA%\ProbOS\data`.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising CRLF;
  - a focused test red outside the new file, other than the amended S3b test before its block is applied;
  - a red preflight check;
  - a premise of section 19 that does not hold on the build host: P3's zero rows after a failing statement, or `SHADOW_ROWS_PER_STATEMENT * 15` above the host's variable limit (P5);
  - the AD-1346 store census (`tests/test_ad1346_admission_store_census.py`) red: the INSERT text must stay a string constant inside `record_crew_attention_shadow`;
  - a mutant marked KILLED below that survives.

## 6. Implementation

### Section 1: the journal (`src/probos/cognitive/journal.py`)

**1a. The table and the write's constants.** SEARCH:

```python
    cost_tokens        INTEGER NOT NULL DEFAULT 0,
    params             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_at ON crew_attention_shadow(at);
CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_thread ON crew_attention_shadow(thread_id);
"""
```

REPLACE:

```python
    cost_tokens        INTEGER NOT NULL DEFAULT 0,
    params             TEXT NOT NULL DEFAULT '',
    run_id             TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_at ON crew_attention_shadow(at);
CREATE INDEX IF NOT EXISTS idx_crew_attention_shadow_thread ON crew_attention_shadow(thread_id);
"""

# AD-1393 S3c (#1973): run_id, the marker of the shadow that wrote the row ('' on a row written without one). A table
# AD-1393 S3a created has 14 columns; start() adds this one at the end, where the CREATE above has it.
_MIGRATION_CREW_ATTENTION_SHADOW_RUN = "ALTER TABLE crew_attention_shadow ADD COLUMN run_id TEXT NOT NULL DEFAULT ''"
#: AD-1393 S3c: the columns of the shadow write, in table order (``crew_attention_policy.SHADOW_COLUMNS`` names the same).
_SHADOW_WRITE_COLUMNS = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params", "run_id",
)
_SHADOW_ROW_PLACEHOLDERS = "(" + ", ".join("?" * len(_SHADOW_WRITE_COLUMNS)) + ")"
#: AD-1393 S3c: rows in one INSERT statement of the shadow write. 15 bound values a row, 960 a statement: under 999, the
#: default limit on bound values of SQLite before 3.32.0 (32,766 from 3.32.0).
SHADOW_ROWS_PER_STATEMENT = 64
```

**1b. The migration in `start()`.** SEARCH:

```python
        # AD-1393 S3a: the shadow attention policy's decisions (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CREW_ATTENTION_SHADOW)
        await self._db.commit()
```

REPLACE:

```python
        # AD-1393 S3a: the shadow attention policy's decisions (idempotent CREATE; a journal from before it gains the table).
        await self._db.executescript(_SCHEMA_CREW_ATTENTION_SHADOW)
        # AD-1393 S3c: the run marker, added to a table S3a created. Log-and-degrade: on a failure the journal goes on
        # starting, and a table still without the column makes the shadow's writes return 0 and its read None.
        try:
            cursor = await self._db.execute("PRAGMA table_info(crew_attention_shadow)")
            if "run_id" not in {row[1] for row in await cursor.fetchall()}:
                await self._db.execute(_MIGRATION_CREW_ATTENTION_SHADOW_RUN)
        except Exception:
            logger.warning("AD-1393 S3c: adding run_id to crew_attention_shadow failed", exc_info=True)
        await self._db.commit()
```

**1c. The write.** SEARCH (the whole method, `journal.py:667-689`):

```python
    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        """AD-1393 S3a (#1973): append the shadow attention policy's buffered rows; returns how many were written.

        Each row is a dict holding the table's 14 columns (``crew_attention_policy.shadow_row``). One ``executemany`` and
        one commit. Returns 0 without a started journal or without rows, and 0 (logged at DEBUG) when the write raises an
        Exception.
        """
        if not self._db or not rows:
            return 0
        try:
            await self._db.executemany(
                """INSERT INTO crew_attention_shadow
                   (at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                    duty_id, decision, reason, cost_tokens, params)
                   VALUES (:at, :seam, :agent_id, :cause, :sub_kind, :intent_id, :thread_id, :trigger_post_id,
                           :trigger_author_id, :duty_id, :decision, :reason, :cost_tokens, :params)""",
                rows,
            )
            await self._db.commit()
        except Exception:
            logger.debug("AD-1393 S3a: crew attention shadow record failed", exc_info=True)
            return 0
        return len(rows)
```

REPLACE:

```python
    async def record_crew_attention_shadow(self, rows: list[dict[str, Any]]) -> int:
        """AD-1393 S3a (#1973): append the shadow attention policy's buffered rows, in order; returns how many were
        written.

        Each row is a dict holding the table's 15 columns (``crew_attention_policy.shadow_row``). AD-1393 S3c: the rows
        go in chunks of ``SHADOW_ROWS_PER_STATEMENT``, each one INSERT statement and then a commit, and the return
        counts the rows of the chunks whose INSERT and commit both returned. The first chunk that raises an Exception
        ends the write (logged at DEBUG); later chunks are not tried. This method issues no ROLLBACK and no SAVEPOINT:
        other writers share the connection's transaction. SQLite backs out the rows of a statement that fails (its
        ABORT conflict algorithm; after SQLITE_FULL, SQLITE_IOERR, SQLITE_BUSY or SQLITE_NOMEM it may roll back the
        whole transaction instead), so a chunk whose INSERT raised leaves none of its rows behind. A chunk whose commit
        raised leaves its rows in the pending transaction, where a later commit by another writer may publish them,
        uncounted. A cancellation is not caught; an INSERT already queued on aiosqlite's thread may still run. Returns
        0 without a started journal or without rows.
        """
        if not self._db or not rows:
            return 0
        head = "INSERT INTO crew_attention_shadow (" + ", ".join(_SHADOW_WRITE_COLUMNS) + ") VALUES "
        written = 0
        for first in range(0, len(rows), SHADOW_ROWS_PER_STATEMENT):
            chunk = rows[first:first + SHADOW_ROWS_PER_STATEMENT]
            try:
                values = [row[column] for row in chunk for column in _SHADOW_WRITE_COLUMNS]
                await self._db.execute(head + ", ".join([_SHADOW_ROW_PLACEHOLDERS] * len(chunk)), values)
                await self._db.commit()
            except Exception:
                logger.debug(
                    "AD-1393 S3c: crew attention shadow record failed after %d of %d rows", written, len(rows),
                    exc_info=True,
                )
                return written
            written += len(chunk)
        return written
```

**1d. The read.** SEARCH:

```python
        """AD-1393 S3b (#1973): the newest ``limit`` ``crew_attention_shadow`` rows with ``at`` before ``until``, of any
        age the journal keeps, returned oldest first (ties in write order). One SELECT; None without a started journal
        or when it raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                          duty_id, decision, reason, cost_tokens, params
                   FROM crew_attention_shadow
                   WHERE at < ?
                   ORDER BY at DESC, rowid DESC
                   LIMIT ?""",
                (until, limit),
            )
            return [dict(row) for row in reversed(await cursor.fetchall())]
```

REPLACE:

```python
        """AD-1393 S3b (#1973): the newest ``limit`` ``crew_attention_shadow`` rows by ``at`` (ties by write order) with
        ``at`` before ``until``, of any age the journal keeps. AD-1393 S3c: returned in write order (rowid), each with
        its ``run_id``. One SELECT; None without a started journal or when it raises (logged at DEBUG)."""
        if not self._db:
            return None
        try:
            cursor = await self._db.execute(
                """SELECT at, seam, agent_id, cause, sub_kind, intent_id, thread_id, trigger_post_id, trigger_author_id,
                          duty_id, decision, reason, cost_tokens, params, run_id
                   FROM (SELECT rowid AS seq, * FROM crew_attention_shadow
                         WHERE at < ?
                         ORDER BY at DESC, rowid DESC
                         LIMIT ?)
                   ORDER BY seq""",
                (until, limit),
            )
            return [dict(row) for row in await cursor.fetchall()]
```

### Section 2: the row (`src/probos/cognitive/crew_attention_policy.py`)

**2a.** SEARCH:

```python
#: The columns of a ``crew_attention_shadow`` row, in table order.
SHADOW_COLUMNS: Final = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params",
)
```

REPLACE:

```python
#: The columns of a ``crew_attention_shadow`` row, in table order; ``run_id`` is AD-1393 S3c's run marker.
SHADOW_COLUMNS: Final = (
    "at", "seam", "agent_id", "cause", "sub_kind", "intent_id", "thread_id", "trigger_post_id", "trigger_author_id",
    "duty_id", "decision", "reason", "cost_tokens", "params", "run_id",
)
```

**2b.** SEARCH:

```python
def shadow_row(would_be: WouldBe, decision: Decision, *, seam: str, params_version: str) -> dict[str, Any]:
    """The ``crew_attention_shadow`` row of one decision (``SHADOW_COLUMNS``)."""
    return {
        "at": would_be.at, "seam": seam, "agent_id": would_be.agent_id, "cause": would_be.cause,
        "sub_kind": would_be.sub_kind, "intent_id": would_be.intent_id, "thread_id": would_be.thread_id,
        "trigger_post_id": would_be.trigger_post_id, "trigger_author_id": would_be.trigger_author_id,
        "duty_id": would_be.duty_id, "decision": decision.decision, "reason": decision.reason,
        "cost_tokens": decision.cost_tokens, "params": params_version,
    }
```

REPLACE:

```python
def shadow_row(
    would_be: WouldBe, decision: Decision, *, seam: str, params_version: str, run_id: str = "",
) -> dict[str, Any]:
    """The ``crew_attention_shadow`` row of one decision (``SHADOW_COLUMNS``); ``run_id`` is the marker of the shadow
    that made it (AD-1393 S3c), '' for a row without one."""
    return {
        "at": would_be.at, "seam": seam, "agent_id": would_be.agent_id, "cause": would_be.cause,
        "sub_kind": would_be.sub_kind, "intent_id": would_be.intent_id, "thread_id": would_be.thread_id,
        "trigger_post_id": would_be.trigger_post_id, "trigger_author_id": would_be.trigger_author_id,
        "duty_id": would_be.duty_id, "decision": decision.decision, "reason": decision.reason,
        "cost_tokens": decision.cost_tokens, "params": params_version, "run_id": run_id,
    }
```

### Section 3: the shadow (`src/probos/cognitive/crew_attention_shadow.py`)

**3a. Docstring.** SEARCH:

```python
result to act on. It contains every ``Exception``: each is counted in ``failures``, the first logged at WARNING and later
ones at DEBUG. ``run`` writes the buffer through the journal every ``FLUSH_INTERVAL_SECONDS``; a write the journal does
not complete is counted in ``lost``, and rows still buffered when the task is cancelled at shutdown are not written.
"""
```

REPLACE:

```python
result to act on. It contains every ``Exception``: each is counted in ``failures``, the first logged at WARNING and later
ones at DEBUG. ``run`` writes the buffer through the journal every ``FLUSH_INTERVAL_SECONDS``; rows the journal does not
report written are counted in ``lost``, and rows still buffered when the task is cancelled at shutdown are not written.
AD-1393 S3c: each row carries the shadow's ``run_id``, a new ``uuid4`` hex for a shadow built without one, which the
replay keys on (``crew_attention_replay.replay_report``).
"""
```

**3b. Import.** SEARCH:

```python
import asyncio
import logging
import time
from collections import deque
```

REPLACE:

```python
import asyncio
import logging
import time
import uuid
from collections import deque
```

**3c. Constant.** SEARCH:

```python
#: Rows waiting for the next flush; past this the oldest is dropped (counted in ``dropped``).
MAX_BUFFERED_ROWS: Final = 10_000
```

REPLACE:

```python
#: Rows waiting for the next flush; past this the oldest is dropped (counted in ``dropped``).
MAX_BUFFERED_ROWS: Final = 10_000
#: AD-1393 S3c: the longest run marker a shadow takes; its own is 32 hex digits.
MAX_RUN_ID_CHARS: Final = 64
```

**3d. Constructor.** SEARCH:

```python
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._journal = journal
```

REPLACE:

```python
        clock: Callable[[], float] = time.time,
        run_id: str | None = None,
    ) -> None:
        """``run_id`` None takes a new ``uuid.uuid4().hex`` (AD-1393 S3c). Raises ValueError for a ``run_id`` that is
        not a str of 1 to ``MAX_RUN_ID_CHARS`` characters."""
        if run_id is None:
            run_id = uuid.uuid4().hex
        if type(run_id) is not str or not 0 < len(run_id) <= MAX_RUN_ID_CHARS:
            raise ValueError(f"run_id must be a str of 1 to {MAX_RUN_ID_CHARS} characters, not {run_id!r:.80}")
        self._run_id = run_id
        self._journal = journal
```

**3e. The row.** SEARCH:

```python
            self._buffer.append(shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION))
```

REPLACE:

```python
            self._buffer.append(
                shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION, run_id=self._run_id)
            )
```

**3f. Property.** SEARCH:

```python
    def stats(self) -> dict[str, int]:
        """Counts since start: observed, dropped, failures, written, lost, and the rows buffered now."""
```

REPLACE:

```python
    @property
    def run_id(self) -> str:
        """The marker on each row this shadow buffers (AD-1393 S3c)."""
        return self._run_id

    def stats(self) -> dict[str, int]:
        """Counts since start: observed, dropped, failures, written, lost, and the rows buffered now."""
```

### Section 4: the replay (`src/probos/cognitive/crew_attention_replay.py`)

SEARCH (the whole of `replay_report`, `:128-147`):

```python
def replay_report(
    rows: Sequence[Mapping[str, Any]], params: ShadowParams, *, source: str, measured: bool, since: float,
    limit: int = MAX_REPLAY_ROWS, boots: Sequence[float] = (),
) -> dict[str, Any]:
    """The replay of ``rows`` (shadow rows for ``SOURCE_SHADOW``, else cycle rows, oldest first, read with ``limit``) at
    ``params``, with a new ledger at the first row and at each of ``boots`` after it, and its report; shadow rows also
    give the agreement with the decisions they recorded. ``replay_start`` is the first row's time (None without rows);
    ``truncated`` is True when ``limit`` rows were read, so older rows the replay did not see may exist; ``restarts``
    counts the boots after the first row and up to the last, and ``first_restart`` is the earliest of them."""
    if source == SOURCE_SHADOW:
        would_bes = [would_be_from_row(row) for row in rows]
        recorded: list[str] | None = [row["decision"] for row in rows if row["at"] >= since]
    else:
        would_bes = [would_be_from_cycle(row, measured=measured) for row in rows]
        recorded = None
    inside = sorted(b for b in boots if would_bes and would_bes[0].at < b <= would_bes[-1].at)
    report = would_block_report(replay(would_bes, params, since=since, boots=boots), recorded=recorded)
    return {"rows_read": len(rows), "truncated": len(rows) >= limit,
            "replay_start": would_bes[0].at if would_bes else None, "restarts": len(inside),
            "first_restart": inside[0] if inside else None, **report}
```

REPLACE:

```python
def _run_of(row: Mapping[str, Any]) -> str:
    """A shadow row's run marker (AD-1393 S3c): its ``run_id`` when that is a str, else '' (a row without one)."""
    marker = row.get("run_id", "")
    return marker if type(marker) is str else ""


def replay_report(
    rows: Sequence[Mapping[str, Any]], params: ShadowParams, *, source: str, measured: bool, since: float,
    limit: int = MAX_REPLAY_ROWS, boots: Sequence[float] = (),
) -> dict[str, Any]:
    """The replay of ``rows`` (shadow rows for ``SOURCE_SHADOW``, else cycle rows, in the order read, read with
    ``limit``) at ``params``, and its report; shadow rows also give the agreement with the decisions they recorded.

    AD-1393 S3c: shadow rows are replayed by run marker. The rows of each marker (``run_ids`` counts the markers), in
    the order given, are replayed on a ledger of their own that starts empty at the first of them; ``boots`` do not
    apply to them. The rows without one (``rows_without_run``: '' or not a str), and all cycle rows, are replayed on
    one ledger as S3b did: new at the first such row and again at each of ``boots`` after it. ``restarts`` counts the
    boots after the first row without a marker and up to the last such row, and ``first_restart`` is the earliest.
    ``replay_start`` is the first row's time (None without rows); ``truncated`` is True when ``limit`` rows were read,
    so older rows the replay did not see may exist.

    When the replay repeats the shadow's decisions, at the shadow's parameters. A run's: from its first row, when that
    row is among the rows read and no row of the run is missing before its last (a buffer drop, a write the shadow
    counted lost, a prune or the read's cut removes rows). Rows without a marker (S3b's conditions): from the first
    restart on, or from ``replay_start`` when that row is its run's first, while every boot is recorded, every boot is
    later than every row of the run before it (a row at a boot's time is replayed on the new ledger), no row of a run
    is missing before its last and the wall clock never stepped back.
    """
    shadow = source == SOURCE_SHADOW
    groups: dict[str, list[int]] = {}
    if shadow:
        would_bes = [would_be_from_row(row) for row in rows]
        for index, row in enumerate(rows):
            groups.setdefault(_run_of(row), []).append(index)
    else:
        would_bes = [would_be_from_cycle(row, measured=measured) for row in rows]
        if rows:
            groups[""] = list(range(len(rows)))
    pairs: list[tuple[WouldBe, Decision]] = []
    recorded: list[str] = []
    for marker, indexes in groups.items():
        pairs.extend(replay([would_bes[i] for i in indexes], params, since=since, boots=() if marker else boots))
        recorded.extend(rows[i]["decision"] for i in indexes if shadow and rows[i]["at"] >= since)
    unmarked = [would_bes[i] for i in groups.get("", [])]
    inside = sorted(b for b in boots if unmarked and unmarked[0].at < b <= unmarked[-1].at)
    report = would_block_report(pairs, recorded=recorded if shadow else None)
    return {"rows_read": len(rows), "truncated": len(rows) >= limit,
            "replay_start": would_bes[0].at if would_bes else None,
            "run_ids": sum(1 for marker in groups if marker), "rows_without_run": len(unmarked),
            "restarts": len(inside), "first_restart": inside[0] if inside else None, **report}
```

### Section 5: the route's docstring (`src/probos/routers/journal.py`)

SEARCH:

```python
    ``params`` is a JSON object of ``ShadowParams`` overrides. The replay reads the newest ``MAX_REPLAY_ROWS`` rows
    before the window's end, of any age the journal keeps (``truncated`` says the read was cut, so older rows were not
    seen), and runs the ledger from the first (``replay_start``), starting it empty again at each boot the vessel clock
    recorded (the end of each stasis, BF-1018; ``restarts``, ``first_restart``), as the online shadow's ledger does.
    From the first restart on, or from ``replay_start`` when that row is its run's first, the shadow's decisions are
    repeated at its parameters while every boot is recorded, every boot is later than every row of the run before it
    (a row at a boot's time is replayed on the new ledger), no row of a run is missing before its last and the wall
    clock never stepped back (rows are replayed in time order). 422 for a parameter set ``ShadowParams`` refuses or
    ``measured`` with ``shadow``; ``available`` is False without a started journal or when its read raises an
    Exception. Changes nothing.
    """
```

REPLACE:

```python
    ``params`` is a JSON object of ``ShadowParams`` overrides. The replay reads the newest ``MAX_REPLAY_ROWS`` rows
    before the window's end, of any age the journal keeps (``truncated`` says the read was cut, so older rows were not
    seen), and ``replay_report`` replays them: shadow rows by run marker (AD-1393 S3c; ``run_ids``,
    ``rows_without_run``), and rows without one with the boots the vessel clock recorded (the end of each stasis,
    BF-1018; ``restarts``, ``first_restart``). When the shadow's decisions are repeated is stated in ``replay_report``'s
    docstring. 422 for a parameter set ``ShadowParams`` refuses or ``measured`` with ``shadow``; ``available`` is False
    without a started journal or when its read raises an Exception. Changes nothing.
    """
```

### Section 6: the log line (`src/probos/startup/finalize.py`)

SEARCH:

```python
    logger.info("AD-1393 S3a: the shadow attention policy is on; it records decisions and changes no dispatch")
    return shadow
```

REPLACE:

```python
    logger.info(
        "AD-1393 S3a: the shadow attention policy is on (run %s); it records decisions and changes no dispatch",
        shadow.run_id,
    )
    return shadow
```

### Section 7: the S3b read test, amended in place (`tests/test_ad1393_s3b_attention_replay_report.py`)

The test writes one batch out of time order, as a clock that steps back writes it. The selection is unchanged (`limited` still holds the two newest by time); the order is now write order. SEARCH:

```python
    assert [r["agent_id"] for r in read] == ["early", "first", "second", "late"]
    # The limit keeps the newest rows, so a cut drops the oldest and never the end of the window.
    assert [r["agent_id"] for r in limited] == ["second", "late"]
```

REPLACE:

```python
    # AD-1393 S3c: rows come back in write order, the order the replay follows within a run; this batch was written
    # out of time order, as a clock that steps back writes it.
    assert [r["agent_id"] for r in read] == ["late", "first", "second", "early"]
    # The limit still keeps the newest rows by time, so a cut drops the oldest and never the end of the window.
    assert [r["agent_id"] for r in limited] == ["late", "second"]
```

**7b. Import** (for 7c; the file is CRLF, match after normalising). SEARCH:

```python
import pytest
from fastapi import FastAPI
```

REPLACE:

```python
import aiosqlite
import pytest
from fastapi import FastAPI
```

**7c. The saturated-history end-to-end test** (`:387-427`, added by Revision 1). Real shadows now write their markers, so at the base's expectations the `complete` and `cut` cases report `restarts` 0 (the boots apply to no marked row) and `boot_unrecorded` agrees 147 of 147 (the marker removes condition 1): the oracle ran it red on those three lines (section 19). The test keeps S3b's two boot cases by blanking the markers, as a build before S3c wrote its rows. SEARCH (head):

```python
@pytest.mark.parametrize("history", ["complete", "boot_unrecorded", "cut"])
async def test_a_saturated_history_longer_than_a_day_is_repeated_from_each_recorded_boot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, history: str,
) -> None:
    # 294 reactions of a1, 590 s apart over 48 hours, each in a new thread: 52,000 tokens each against a refill of
    # 174,000 an hour, so a1's bucket never refills to its burst, and a ledger that starts anywhere but where the
    # shadow's started never meets the shadow's decisions again. The vessel stops after the 150th (its last heartbeat
    # 30 s before that row: an unclean stop) and boots 100 s before the 151st, with a new shadow and an empty ledger.
    _pin_clock(monkeypatch)
```

REPLACE:

```python
@pytest.mark.parametrize("history", ["complete", "boot_unrecorded", "cut", "unmarked", "unmarked_boot_unrecorded"])
async def test_a_saturated_history_longer_than_a_day_is_repeated_from_each_run_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, history: str,
) -> None:
    # 294 reactions of a1, 590 s apart over 48 hours, each in a new thread: 52,000 tokens each against a refill of
    # 174,000 an hour, so a1's bucket never refills to its burst, and a ledger that starts anywhere but where the
    # shadow's started never meets the shadow's decisions again. The vessel stops after the 150th (its last heartbeat
    # 30 s before that row: an unclean stop) and boots 100 s before the 151st, with a new shadow and an empty ledger.
    # AD-1393 S3c: each shadow writes its own run marker; the two "unmarked" cases blank the markers, as a build before
    # S3c wrote its rows, so those rows are replayed from the boots the vessel clock recorded (S3b's cases).
    _pin_clock(monkeypatch)
```

SEARCH (tail):

```python
            assert await shadow.flush() == last - first
        async with _client(journal, None if history == "boot_unrecorded" else clock) as client:
            body = (await client.get(REPLAY, params={"hours": 24, "source": "shadow"})).json()
    assert body["evaluated"] == 147
    if history == "complete":
        # Both runs are read from their first rows and the boot is recorded: every decision is repeated.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (294, False, at[0])
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
        assert body["reasons"] == {"reaction": 84, "reaction_bucket": 63}
    elif history == "boot_unrecorded":
        # No vessel clock: the replay carries the first run's ledger into the second, and they part.
        assert (body["rows_read"], body["truncated"], body["restarts"], body["first_restart"]) == (294, False, 0, None)
        assert body["agreement"] == {"compared": 147, "same": 73, "share": 0.4966}
    else:
        # The newest 200 rows: the first run is read from its 95th row, so its three rows in the window may part;
        # from the boot on every decision is repeated.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (200, True, at[94])
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 144, "share": 0.9796}
```

REPLACE:

```python
            assert await shadow.flush() == last - first
        if history.startswith("unmarked"):
            async with aiosqlite.connect(str(tmp_path / "cognitive_journal.db")) as db:
                await db.execute("UPDATE crew_attention_shadow SET run_id = ''")
                await db.commit()
        async with _client(journal, None if history.endswith("boot_unrecorded") else clock) as client:
            body = (await client.get(REPLAY, params={"hours": 24, "source": "shadow"})).json()
    assert body["evaluated"] == 147
    if history.startswith("unmarked"):
        assert (body["run_ids"], body["rows_without_run"]) == (0, 294)
    else:
        assert (body["run_ids"], body["rows_without_run"], body["restarts"], body["first_restart"]) == (2, 0, 0, None)
    if history in ("complete", "boot_unrecorded"):
        # Both runs are read from their first rows and each starts its own ledger there: every decision is repeated,
        # whether the vessel clock recorded the boot or not.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (294, False, at[0])
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
        assert body["reasons"] == {"reaction": 84, "reaction_bucket": 63}
    elif history == "unmarked":
        # Rows without a marker and the boot recorded: every decision is repeated.
        assert (body["restarts"], body["first_restart"]) == (1, boot)
        assert body["agreement"] == {"compared": 147, "same": 147, "share": 1.0}
    elif history == "unmarked_boot_unrecorded":
        # Rows without a marker and no vessel clock: the replay carries the first run's ledger into the second, and
        # they part.
        assert (body["rows_read"], body["truncated"], body["restarts"], body["first_restart"]) == (294, False, 0, None)
        assert body["agreement"] == {"compared": 147, "same": 73, "share": 0.4966}
    else:
        # The newest 200 rows: the first run is read from its 95th row, so its three rows in the window may part; the
        # second run is read from its first row.
        assert (body["rows_read"], body["truncated"], body["replay_start"]) == (200, True, at[94])
        assert body["agreement"] == {"compared": 147, "same": 144, "share": 0.9796}
```

### Section 8: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1393 S3c (YYYY-MM-DD), #1973 -- the crew attention shadow writes each chunk of its batch whole or not at all, and each shadow row carries the run marker of the shadow that wrote it; the replay keys on it.**
- **Change.** `CognitiveJournal.record_crew_attention_shadow` writes chunks of 64 rows, each one INSERT statement and a commit, and returns the rows of the chunks that committed, so the shadow's `written` and `lost` counts agree with the table. The table gains `run_id` (start() adds it to an existing table); `CrewAttentionShadow` writes a new uuid4 marker on each row; the shadow read returns write order; `replay_report` replays each marker's rows on their own ledger and reports `run_ids` and `rows_without_run`. Conditions: the contract's section 3 and the docstrings of `record_crew_attention_shadow` and `replay_report`. Contract `prompts/ad-1393-s3c-shadow-atomic-write-and-run-marker.md`.
- **The Captain sees.** Nothing while `cognitive_journal.crew_attention_shadow` is off (the default). Armed and restarted, the vessel log names the run: `AD-1393 S3a: the shadow attention policy is on (run ...)`.
- **Next on #1973.** The packet's decision 6: arm the shadow at the restart after this merge, then the week of shadow data and its review.
- Tests `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` (16 functions, 34 cases, new); two S3b tests amended in place (write order; the saturated-history test gains two cases for rows without a marker).

```

**P-T2** (`DECISIONS.md`, at the head of Era V). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1393 S3c -- the shadow write lands per chunk or not at all; shadow rows carry a run marker (YYYY-MM-DD, #1973)
- **The rule.** The shadow batch goes in chunks of 64 rows, each one INSERT statement and a commit; a failing statement leaves none of its rows, so the shadow's counts agree with the table. Each row carries the run marker of the shadow that wrote it (a new uuid4 per shadow, one shadow per startup), and the replay starts each marker's ledger at its first row, in write order. Conditions: the contract's section 3 and the docstrings of `record_crew_attention_shadow` and `replay_report`.
- **Why.** Item 1 and item 2 of comment 7813806314 on #1973, merged before the shadow week starts so its rows carry the marker.
- **Rejected.** A SAVEPOINT around the batch: the journal's connection is shared across awaits, and the oracle measured another writer's commit landing inside the savepoint in both the success and the failure case. A ledger checkpoint row per boot, and keying on the vessel clock's intervals.

```

## 7. Tests (new file, full text: `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py`)

```python
"""AD-1393 S3c (#1973): the shadow batch write lands whole per chunk or not at all, and each shadow row carries the run
marker of the shadow that wrote it, which the replay keys on.

A tests write through a real ``CognitiveJournal`` on ``tmp_path``; the storage failure is a trigger that raises ABORT
inside SQLite, created through a second connection. M tests the marker and the table's migration, R the replay of rows
read back through the journal's own read, W the wiring and the startup order, I the inputs. Where a test counts or
refuses calls, ``_Wrapped`` wraps a real aiosqlite connection. No LLM runs, no test waits on time, no live data is
read, and no test reads the clock.
"""

from __future__ import annotations

import ast
import asyncio
import inspect
import logging
import re
import sqlite3
import textwrap
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import aiosqlite
import pytest

from probos.cognitive import journal as journal_module
from probos.cognitive.crew_attention_policy import SHADOW_COLUMNS, Decision, ShadowParams, WouldBe, shadow_row
from probos.cognitive.crew_attention_replay import replay_report
from probos.cognitive.crew_attention_shadow import MAX_RUN_ID_CHARS, CrewAttentionShadow
from probos.cognitive.journal import SHADOW_ROWS_PER_STATEMENT, CognitiveJournal
from probos.config import SystemConfig
from probos.runtime import ProbOSRuntime
from probos.startup import communication
from probos.startup.finalize import _wire_crew_attention_shadow
from probos.types import IntentMessage

P = ShadowParams()
INSERT = "INSERT INTO crew_attention_shadow"

# The table as AD-1393 S3a created it (journal.py at 4bc70487, lines 234-249): 14 columns, no run_id.
S3A_TABLE = """
CREATE TABLE crew_attention_shadow (
    at REAL NOT NULL, seam TEXT NOT NULL, agent_id TEXT NOT NULL, cause TEXT NOT NULL,
    sub_kind TEXT NOT NULL DEFAULT '', intent_id TEXT NOT NULL DEFAULT '', thread_id TEXT NOT NULL DEFAULT '',
    trigger_post_id TEXT NOT NULL DEFAULT '', trigger_author_id TEXT NOT NULL DEFAULT '',
    duty_id TEXT NOT NULL DEFAULT '', decision TEXT NOT NULL, reason TEXT NOT NULL,
    cost_tokens INTEGER NOT NULL DEFAULT 0, params TEXT NOT NULL DEFAULT ''
)
"""
# A storage failure inside one statement: SQLite raises ABORT when the row for agent 'boom' is inserted.
BOOM = ("CREATE TRIGGER shadow_boom BEFORE INSERT ON crew_attention_shadow WHEN NEW.agent_id = 'boom' "
        "BEGIN SELECT RAISE(ABORT, 'injected storage failure'); END")


def _path(where: Path) -> str:
    return str(where / "cognitive_journal.db")


@asynccontextmanager
async def _journal(where: Path, factory: Any = None) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=_path(where), connection_factory=factory)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


async def _sql(where: Path, *statements: str) -> None:
    async with aiosqlite.connect(_path(where)) as db:
        for statement in statements:
            await db.execute(statement)
        await db.commit()


async def _count(where: Path, table: str) -> int:
    async with aiosqlite.connect(_path(where)) as db:
        row = await (await db.execute(f"SELECT COUNT(*) FROM {table}")).fetchone()
    return int(row[0])


async def _columns(where: Path) -> tuple[str, ...]:
    async with aiosqlite.connect(_path(where)) as db:
        rows = await (await db.execute("PRAGMA table_info(crew_attention_shadow)")).fetchall()
    return tuple(row[1] for row in rows)


def _notice(agent: str, *, thread: str = "t1") -> IntentMessage:
    return IntentMessage(intent="ward_room_notification", target_agent_id=agent, params={
        "thread_id": thread, "author_id": "a0", "is_captain": False, "was_mentioned": False,
        "is_dm_channel": False, "trigger_post_id": "p1",
    })


def _row(n: int, *, agent: str = "a1", run: str = "r") -> dict[str, Any]:
    return shadow_row(WouldBe(at=float(n), agent_id=agent, cause="duty"), Decision("admit", "duty", "duty", 1),
                      seam="proactive", params_version="p", run_id=run)


def _post(n: int) -> SimpleNamespace:
    return SimpleNamespace(post_id=f"post{n}", kind="post", cycle_id="c", thread_id="t", parent_id="", author_id="a",
                           created_at=1.0)


class _Wrapped:
    """A real aiosqlite connection that counts shadow INSERTs and commits. An execute whose SQL starts with one of
    ``refuse`` raises; one that starts with one of ``hold`` waits on an event nobody sets; the next ``failing_commits``
    commits raise."""

    def __init__(self, db: Any, *, refuse: tuple[str, ...] = (), hold: tuple[str, ...] = (),
                 failing_commits: int = 0) -> None:
        vars(self).update(db=db, refuse=refuse, hold=hold, failing_commits=failing_commits, inserts=0, commits=0)

    def __getattr__(self, name: str) -> Any:
        return getattr(vars(self)["db"], name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(vars(self)["db"], name, value)

    def execute(self, sql: str, *args: Any) -> Any:
        state = vars(self)
        text = sql.lstrip()
        if text.startswith(INSERT):
            state["inserts"] += 1
        if text.startswith(state["refuse"]):
            raise sqlite3.OperationalError("refused by the test")
        if text.startswith(state["hold"]):
            return asyncio.Event().wait()
        return state["db"].execute(sql, *args)

    async def commit(self) -> None:
        state = vars(self)
        state["commits"] += 1
        if state["failing_commits"]:
            state["failing_commits"] -= 1
            raise sqlite3.OperationalError("database is locked")
        await state["db"].commit()


class _Factory:
    def __init__(self, **options: Any) -> None:
        self.options = options
        self.connection: _Wrapped | None = None

    async def connect(self, db_path: str, *, read_only: bool = False) -> Any:
        self.connection = _Wrapped(await aiosqlite.connect(db_path), **self.options)
        return self.connection


# -- A: the write lands per chunk or not at all ----------------------------------------------------------------------


@pytest.mark.parametrize("fail", [False, True])
async def test_a_batch_lands_whole_or_not_at_all_beside_an_interleaved_writer(tmp_path: Path, fail: bool) -> None:
    # Another coroutine's write starts at the shadow write's first await and commits while the write is in flight.
    async with _journal(tmp_path) as journal:
        await _sql(tmp_path, BOOM)
        rows = [_row(1), _row(2, agent="boom" if fail else "a2"), _row(3)]
        other = asyncio.create_task(journal.record_cycle_post(_post(1)))
        returned = await journal.record_crew_attention_shadow(rows)
        await other
        await journal.record_cycle_post(_post(2))  # an unrelated commit after the write
    seen = (returned, await _count(tmp_path, "crew_attention_shadow"), await _count(tmp_path, "cycle_posts"))
    assert seen == ((0, 0, 2) if fail else (3, 3, 2))


async def test_the_shadow_counts_agree_with_the_table_when_a_later_chunk_fails(tmp_path: Path) -> None:
    times = iter(float(n) for n in range(1, 1000))
    agents = [f"a{n}" for n in range(SHADOW_ROWS_PER_STATEMENT)] + ["boom"] + [f"b{n}" for n in range(64)]
    async with _journal(tmp_path) as journal:
        await _sql(tmp_path, BOOM)
        shadow = CrewAttentionShadow(journal=journal, clock=lambda: next(times), run_id="r")
        for agent in agents:  # 129 rows: chunk 1 lands, chunk 2 holds 'boom', chunk 3 is not tried
            shadow.observe(_notice(agent, thread=f"t-{agent}"), seam="ward_room")
        written = await shadow.flush()
        await journal.record_cycle_post(_post(1))
    stats = shadow.stats()
    assert (written, stats["written"], stats["lost"]) == (64, 64, 65)
    assert await _count(tmp_path, "crew_attention_shadow") == stats["written"]


@pytest.mark.parametrize(("rows", "statements"), [(1, 1), (64, 1), (65, 2), (129, 3), (10_000, 157)])
async def test_a_write_makes_one_insert_and_one_commit_per_chunk(tmp_path: Path, rows: int, statements: int) -> None:
    factory = _Factory()
    async with _journal(tmp_path, factory) as journal:
        connection = factory.connection
        vars(connection).update(inserts=0, commits=0)
        written = await journal.record_crew_attention_shadow([_row(n) for n in range(rows)])
        counts = (vars(connection)["inserts"], vars(connection)["commits"])
    assert (written, counts) == (rows, (statements, statements))
    assert await _count(tmp_path, "crew_attention_shadow") == rows


async def test_a_commit_that_raises_ends_the_write_and_is_not_counted(tmp_path: Path) -> None:
    factory = _Factory()
    async with _journal(tmp_path, factory) as journal:
        connection = factory.connection
        vars(connection).update(inserts=0, commits=0, failing_commits=1)
        written = await journal.record_crew_attention_shadow([_row(n) for n in range(SHADOW_ROWS_PER_STATEMENT + 1)])
        counts = (vars(connection)["inserts"], vars(connection)["commits"])
    assert (written, counts) == (0, (1, 1))


async def test_a_cancelled_write_raises_cancelled_error(tmp_path: Path) -> None:
    factory = _Factory(hold=(INSERT,))
    async with _journal(tmp_path, factory) as journal:
        task = asyncio.create_task(journal.record_crew_attention_shadow([_row(1)]))
        for _ in range(3):
            await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task


# -- M: the marker and the migration --------------------------------------------------------------------------------


async def test_a_new_table_and_an_s3a_table_both_end_in_run_id(tmp_path: Path) -> None:
    fresh, old = tmp_path / "fresh", tmp_path / "old"
    fresh.mkdir()
    old.mkdir()
    async with _journal(fresh):
        pass
    await _sql(old, S3A_TABLE, "INSERT INTO crew_attention_shadow (at, seam, agent_id, cause, decision, reason) "
                               "VALUES (1.0, 'proactive', 'a1', 'duty', 'admit', 'duty')")
    for _ in range(2):  # the second start finds the column and adds nothing
        async with _journal(old) as journal:
            read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert await _columns(fresh) == SHADOW_COLUMNS == await _columns(old)
    assert [(r["agent_id"], r["run_id"]) for r in read] == [("a1", "")]
    assert set(read[0]) == set(SHADOW_COLUMNS)


async def test_a_migration_that_raises_is_logged_and_the_journal_starts(tmp_path: Path, caplog: Any) -> None:
    await _sql(tmp_path, S3A_TABLE)
    factory = _Factory(refuse=("ALTER TABLE crew_attention_shadow",))
    with caplog.at_level(logging.WARNING, logger=journal_module.__name__):
        async with _journal(tmp_path, factory) as journal:
            await journal.record(entry_id="e1", timestamp=1.0, agent_id="a1")
            written = await journal.record_crew_attention_shadow([_row(1)])
            read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert (await _count(tmp_path, "journal"), written, read) == (1, 0, None)
    assert [r.levelno for r in caplog.records if "AD-1393 S3c" in r.getMessage()] == [logging.WARNING]


async def test_each_shadow_writes_its_own_run_id_on_every_row(tmp_path: Path) -> None:
    times = iter([1.0, 2.0, 3.0])
    async with _journal(tmp_path) as journal:
        first = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        second = CrewAttentionShadow(journal=journal, clock=lambda: next(times))
        first.observe(_notice("a1"), seam="ward_room")
        second.observe(_notice("a2"), seam="ward_room")
        first.observe(_notice("a3", thread="t3"), seam="proactive")
        await first.flush()
        await second.flush()
        read = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    assert re.fullmatch("[0-9a-f]{32}", first.run_id) and first.run_id != second.run_id
    assert [(r["agent_id"], r["run_id"]) for r in read] == [
        ("a1", first.run_id), ("a3", first.run_id), ("a2", second.run_id),
    ]


# -- I: inputs -------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("bad", ["", "x" * (MAX_RUN_ID_CHARS + 1), 7, 7.5, float("nan"), float("inf"), 10**30, True,
                                 b"r"])
def test_a_shadow_refuses_a_run_id_that_is_not_a_short_str(bad: Any) -> None:
    with pytest.raises(ValueError):
        CrewAttentionShadow(journal=CognitiveJournal(db_path=None), run_id=bad)
    longest = "x" * MAX_RUN_ID_CHARS
    assert CrewAttentionShadow(journal=CognitiveJournal(db_path=None), run_id=longest).run_id == longest


_CHANGES: dict[str, tuple[Callable[[dict[str, Any]], dict[str, Any]], int]] = {
    "nan_at": (lambda r: {**r, "at": float("nan")}, 0),  # bound as NULL: NOT NULL refuses the statement
    "inf_at": (lambda r: {**r, "at": float("inf")}, 2),
    "huge_cost": (lambda r: {**r, "cost_tokens": 10**30}, 0),  # sqlite3 refuses to bind it
    "long_run_id": (lambda r: {**r, "run_id": "r" * 100_000}, 2),
    "empty_run_id": (lambda r: {**r, "run_id": ""}, 2),
    "no_run_id": (lambda r: {k: v for k, v in r.items() if k != "run_id"}, 0),
}


@pytest.mark.parametrize("name", sorted(_CHANGES))
async def test_a_chunk_with_an_unusual_value_lands_whole_or_not_at_all(tmp_path: Path, name: str) -> None:
    change, expected = _CHANGES[name]
    async with _journal(tmp_path) as journal:
        written = await journal.record_crew_attention_shadow([_row(1), change(_row(2))])
        await journal.record_cycle_post(_post(1))
    assert (written, await _count(tmp_path, "crew_attention_shadow")) == (expected, expected)


def test_a_row_whose_run_id_is_not_a_str_replays_as_a_row_without_one() -> None:
    rows = [{**_row(n, agent=f"a{n}"), "run_id": marker} for n, marker in enumerate([None, 7, b"r", "", "r1"])]
    rows.append({k: v for k, v in _row(9, agent="a9").items() if k != "run_id"})
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert (report["run_ids"], report["rows_without_run"], report["evaluated"]) == (1, 5, 6)


# -- R: the replay of rows read back --------------------------------------------------------------------------------


async def test_two_shadows_writing_at_once_are_replayed_on_their_own_ledgers(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        first = CrewAttentionShadow(journal=journal, clock=iter([1.0, 3.0]).__next__, run_id="run-a")
        second = CrewAttentionShadow(journal=journal, clock=iter([2.0]).__next__, run_id="run-b")
        first.observe(_notice("a1"), seam="ward_room")
        await first.flush()
        second.observe(_notice("a1"), seam="ward_room")  # its own ledger is empty: admitted
        await second.flush()
        first.observe(_notice("a1"), seam="ward_room")  # a second reply in t1 within 600 s on first's ledger
        await first.flush()
        rows = await journal.get_crew_attention_shadow_rows(10.0, limit=10)
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert [(r["run_id"], r["decision"]) for r in rows] == [("run-a", "admit"), ("run-b", "admit"), ("run-a", "defer")]
    assert (report["run_ids"], report["rows_without_run"]) == (2, 0)
    assert report["agreement"] == {"compared": 3, "same": 3, "share": 1.0}


async def test_a_run_whose_clock_steps_back_is_replayed_in_write_order(tmp_path: Path) -> None:
    async with _journal(tmp_path) as journal:
        shadow = CrewAttentionShadow(journal=journal, clock=iter([100.0, 50.0]).__next__, run_id="r")
        shadow.observe(_notice("a1"), seam="ward_room")
        shadow.observe(_notice("a1"), seam="ward_room")
        await shadow.flush()
        rows = await journal.get_crew_attention_shadow_rows(1000.0, limit=10)
    report = replay_report(rows, P, source="shadow", measured=False, since=0.0)
    assert [(r["at"], r["decision"]) for r in rows] == [(100.0, "admit"), (50.0, "defer")]
    assert report["agreement"] == {"compared": 2, "same": 2, "share": 1.0}


def test_rows_without_a_marker_restart_at_boots_and_marked_rows_do_not() -> None:
    def row(at: float, word: str, *, agent: str, thread: str, run: str = "") -> dict[str, Any]:
        return shadow_row(WouldBe(at=at, agent_id=agent, cause="reaction", thread_id=thread), Decision(word, "x"),
                          seam="ward_room", params_version="provisional-1", run_id=run)

    unmarked = [row(5.0, "admit", agent="a2", thread="u"), row(15.0, "admit", agent="a2", thread="u"),
                row(16.0, "defer", agent="a2", thread="u")]
    marked = [row(30.0, "admit", agent="a1", thread="t", run="r1"), row(31.0, "defer", agent="a1", thread="t", run="r1")]
    # Boots at 10.0 and 12.0 fall inside the unmarked rows: a new ledger at 15.0. The boot at 30.5 falls between the
    # marked rows and is not a restart of run r1.
    report = replay_report([*unmarked, *marked], P, source="shadow", measured=False, since=10.0,
                           boots=(10.0, 12.0, 30.5))
    assert (report["run_ids"], report["rows_without_run"]) == (1, 3)
    assert (report["restarts"], report["first_restart"]) == (2, 10.0)
    assert report["agreement"] == {"compared": 4, "same": 4, "share": 1.0}
    cycle = {"cycle_id": "c", "agent_id": "a1", "cause": "duty", "sub_kind": "", "intent_id": "",
             "trigger_thread_id": "", "trigger_post_id": "", "trigger_author_id": "", "duty_id": "", "started_at": 1.0,
             "tokens": 0}
    cycles = replay_report([cycle], P, source="cycles", measured=False, since=0.0)
    assert (cycles["run_ids"], cycles["rows_without_run"], cycles["agreement"]) == (0, 1, None)


# -- W: the wiring and the startup order ----------------------------------------------------------------------------


async def test_the_wired_shadow_writes_its_run_id_and_logs_it(tmp_path: Path, caplog: Any) -> None:
    config = SystemConfig()
    config.cognitive_journal.crew_attention_shadow = True
    spawned: list[asyncio.Task[Any]] = []
    with caplog.at_level(logging.INFO, logger="probos.startup.finalize"):
        async with _journal(tmp_path) as journal:
            runtime = SimpleNamespace(
                cognitive_journal=journal,
                _spawn_background=lambda coro, name: spawned.append(asyncio.create_task(coro, name=name)),
            )
            shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
            for task in spawned:
                task.cancel()
            await asyncio.gather(*spawned, return_exceptions=True)
            shadow.observe(_notice("a1"), seam="ward_room")
            await shadow.flush()
            read = await journal.get_crew_attention_shadow_rows(float("inf"), limit=10)
    assert re.fullmatch("[0-9a-f]{32}", shadow.run_id)
    assert [r["run_id"] for r in read] == [shadow.run_id]
    assert [r.getMessage().count(shadow.run_id) for r in caplog.records if r.name == "probos.startup.finalize"
            and "AD-1393 S3a" in r.getMessage()] == [1]


def _awaited_lines(function: Any, callee: str) -> list[int]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
            and getattr(n.value.func, "id", None) == callee]


def test_the_journal_starts_before_the_shadow_is_wired() -> None:
    # Rule d: init_communication starts the journal (whose start() adds run_id) and finalize_startup wires the shadow;
    # ProbOSRuntime.start awaits the first before the second. Read from the syntax trees, as S3a's wiring test does.
    communication_at = _awaited_lines(ProbOSRuntime.start, "init_communication")
    finalize_at = _awaited_lines(ProbOSRuntime.start, "finalize_startup")
    assert len(communication_at) == 1 and len(finalize_at) == 1 and communication_at[0] < finalize_at[0]
    tree = ast.parse(textwrap.dedent(inspect.getsource(communication.init_communication)))
    starts = [n for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
              and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "start"
              and getattr(n.value.func.value, "id", None) == "cognitive_journal"]
    assert len(starts) == 1
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1393_s3c_shadow_atomic_write_and_run.py tests/test_ad1393_s3a_shadow_attention_policy.py tests/test_ad1393_s3b_attention_replay_report.py tests/test_ad1393_s2a_crew_attention_metrics.py tests/test_ad1393_s2b_crew_attention_conversation.py tests/test_ad1393_s1a_cycle_causes.py tests/test_ad1393_s1b_cycle_posts.py tests/test_cognitive_journal.py tests/test_ad700b_journal_level_tag.py tests/test_bf901_s2_journal_token_provenance.py tests/test_ad658a_chain_trace_token_split.py tests/test_database_retention.py tests/test_ad1346_admission_store_census.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (rule i): the new file; every AD-1393 file that starts a real `CognitiveJournal` or reads its shadow rows (S1a, S1b, S2a, S2b, S3a, S3b); the journal's own files that start it on a temporary database (`test_cognitive_journal.py`, AD-700b, BF-901 S2, AD-658a, retention), because `start()` gains the migration; the AD-1346 store census, which scans `src` for SQL write statements (section 17, A7); the ledger check.

| File that scans `src` or pins what this changes (rule i) | Changes? | Why |
|---|---|---|
| `test_ad1346_admission_store_census.py` | no | it lists files with a SQL write string (`assert len(found) == 82`, `:113`); `journal.py` is a file row (`tests/fixtures/ad1346_store_census.py:120`) and the INSERT string stays a constant inside `record_crew_attention_shadow`; no file is added |
| `test_ad1393_s3a_shadow_attention_policy.py` | no | `:218` `tuple(row) == SHADOW_COLUMNS`: both gain `run_id` at the end; `:453` one wiring call (unchanged) |
| `test_ad1393_s3b_attention_replay_report.py` | yes (Section 7) | `:203` and `:205` pinned time order for a batch written out of time order; `:387-427` pinned the boots-only replay of rows that real shadows now mark (7c) |
| `test_ad1152_agentic_correlation.py`, `test_ad1270e*` | no | they name the setting only (`:399`); no config change |

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1393-s3c`. The nine checks (`run_test_gate.py:1226-1257`):

| Check | Expected |
|---|---|
| import origin | unchanged |
| config reference, config profiles, config facade | unchanged: no `config_models` change |
| AD ledger | green after `gen_ad_ledger.py` |
| seam contracts | unchanged: no seam names a touched symbol (section 17, A6) |
| architecture fitness | no new row: `CognitiveJournal` gains no method (its srp row `architecture-baseline.yaml:579-581` carries a trigger, not a size); `CrewAttentionShadow` gains one property; no `connect` and no `create_task` added |
| store registry | unchanged: the journal is a declared store (`cognitive/storage_declarations.py:68-73`); a column is not a table, so rule 11 (`check_store_registry.py:55-57`, baselined modules only) does not apply and the declaration's fields do not change |
| compile | green |

**Collected cases:** new file 34 (16 functions: A1 2, A3 5, I1 9, I2 6); the S3b file 33 (31 at the base: 7c adds two cases); every other file unchanged in count. Focused command: 355 passed in the oracle (section 19).

**B1, red on base** (the new test file against the base source): collection fails, because the file imports `SHADOW_ROWS_PER_STATEMENT` and `MAX_RUN_ID_CHARS`, which do not exist at the base. Section 19 records the run.

**Mutation table.** Each mutant replaces one line in place (after normalising CRLF), with a `.mutbak` sibling restored in `finally`. K1: the new file; K2: K1 plus `tests/test_ad1393_s3a_shadow_attention_policy.py tests/test_ad1393_s3b_attention_replay_report.py`. Each run is bounded at 60 s and classified from its summary line (a run with failures that does not exit within 60 s after printing them is KILLED). Run the unmutated baseline first. An anchor not found once is INERT.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| J1 | journal.py | `SHADOW_ROWS_PER_STATEMENT = 64` | `SHADOW_ROWS_PER_STATEMENT = 10_000` | the chunk under the bound-value limit | A3 |
| J2 | journal.py | `            chunk = rows[first:first + SHADOW_ROWS_PER_STATEMENT]` | `            chunk = rows` | one chunk per slice | A3 |
| J3 | journal.py | `                await self._db.execute(head + ", ".join([_SHADOW_ROW_PLACEHOLDERS] * len(chunk)), values)` | `                await self._db.executemany(head + _SHADOW_ROW_PLACEHOLDERS, [values[k:k + 15] for k in range(0, len(values), 15)])` | **item 1: one statement per chunk (the base's shape)** | A1[True] |
| J4 | journal.py | `                return written` | `                continue` | the first failing chunk ends the write | A2 |
| J5 | journal.py | `                await self._db.execute(_MIGRATION_CREW_ATTENTION_SHADOW_RUN)` | `                pass` | **D4: an S3a table gains the column** | M1 |
| J6 | journal.py | `            logger.warning("AD-1393 S3c: adding run_id to crew_attention_shadow failed", exc_info=True)` | `            raise` | log-and-degrade | M2 |
| J7 | journal.py | `                   ORDER BY seq""",` | `                   ORDER BY at, seq""",` | **D3: write order** | R2 |
| J8 | journal.py | `                          duty_id, decision, reason, cost_tokens, params, run_id` | `                          duty_id, decision, reason, cost_tokens, params` | the read carries the marker | R1, M1, M3 |
| P1 | crew_attention_policy.py | `    "duty_id", "decision", "reason", "cost_tokens", "params", "run_id",` | `    "duty_id", "decision", "reason", "cost_tokens", "params",` | the row's columns | M1, K2 (S3a `:218`) |
| P2 | crew_attention_policy.py | `        "cost_tokens": decision.cost_tokens, "params": params_version, "run_id": run_id,` | `        "cost_tokens": decision.cost_tokens, "params": params_version, "run_id": "",` | the row carries the marker | R1, M3 |
| S1 | crew_attention_shadow.py | `            run_id = uuid.uuid4().hex` | `            run_id = "run"` | a new marker per shadow | M3, W1 |
| S2 | crew_attention_shadow.py | `        if type(run_id) is not str or not 0 < len(run_id) <= MAX_RUN_ID_CHARS:` | `        if False:` | input refusal | I1 |
| S3 | crew_attention_shadow.py | `                shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION, run_id=self._run_id)` | `                shadow_row(would_be, decision, seam=seam, params_version=PARAMS_VERSION)` | the shadow writes its marker | R1, M3, W1 |
| R1 | crew_attention_replay.py | `            groups.setdefault(_run_of(row), []).append(index)` | `            groups.setdefault("", []).append(index)` | **D3: a ledger per marker** | R1 |
| R2 | crew_attention_replay.py | `        pairs.extend(replay([would_bes[i] for i in indexes], params, since=since, boots=() if marker else boots))` | `        pairs.extend(replay([would_bes[i] for i in indexes], params, since=since, boots=boots))` | boots do not restart a run | R3 |
| R3 | crew_attention_replay.py | `    unmarked = [would_bes[i] for i in groups.get("", [])]` | `    unmarked = would_bes` | restarts over rows without a marker | R3 |
| R4 | crew_attention_replay.py | `    return marker if type(marker) is str else ""` | `    return marker` | a non-str marker is none | I3 |
| F1 | finalize.py | `        shadow.run_id,` | `        "",` | the log names the run | W1 |

Not in the table, with the reason: the run_id line of the CREATE statement is equivalent while the migration stays (start() adds the column to a table created without it, and M1 sees the same order); the `if rows:` line for cycle rows has no observable effect (an empty group replays nothing); the docstrings.

**Operation counts (rule f).** A3 counts INSERT statements and commits through `_Wrapped`: one each for 1 and 64 rows, two for 65, three for 129, 157 for 10,000. A4 counts one INSERT and one commit when the first commit raises (the second chunk is not tried).

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of section 6 matches exactly once. A Glob for `tests/test_ad1393_s3c*` returns nothing; a Grep for `SHADOW_ROWS_PER_STATEMENT|MAX_RUN_ID_CHARS|_run_of|rows_without_run` in `src` returns nothing.
2. **Apply.** Checkpoint: `pytest --collect-only -q tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` lists 34.
3. **Focused command and preflight** (section 8).
4. **Mutation campaign** J1 to J8, P1, P2, S1 to S3, R1 to R4, F1 (18 rows): section 19 is the campaign of record for the files produced by applying sections 6 and 7 verbatim to `4bc70487` (no hash could be taken in the oracle). If the Builder's diff of a source file in the table holds any change beyond those blocks (a merge of main counts), rerun the rows naming that file. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 12 files (8 code and test; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1393-s3c` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1393-s3c --receipt logs/gates/ad-1393-s3c.receipt.json` without `--workers`.
5. Before the merge into main, `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- `record_crew_attention_shadow` issues one `execute` (one INSERT statement) and one `commit` per chunk of at most 64 rows, inside one `try`; a raised Exception returns the rows of earlier chunks and tries no later chunk; nothing issues ROLLBACK or SAVEPOINT. The INSERT text starts with a string constant inside the method (the AD-1346 store census).
- No other writer's pending row is discarded by the shadow write (A1[True] commits the interleaved post).
- `start()` adds `run_id` only when `PRAGMA table_info` lacks it; a failure logs a WARNING and start() goes on; the setting off builds no shadow (`_wire_crew_attention_shadow` unchanged except its log line).
- The shadow read keeps S3b's selection (newest by `at`, ties by rowid, `at < until`, `LIMIT`) and returns rowid order with `run_id`.
- `replay_report` for rows without a marker, and for every cycle row, gives the same decisions, `restarts` and `first_restart` as at the base; `replay` and `would_block_report` are unchanged.
- Every condition stated in a docstring, comment, tracker and the PR text is the check the code makes (rule a): no "never", "only", "every" or "cannot" without a cited line; the conditions of D1 and D3 appear in the contract and the two docstrings, and the trackers and PR point there.
- The consumers that must accept the change: `CrewAttentionShadow.flush` (counts from the return value); `journal_crew_attention_replay` (the route) and any reader of its JSON (added keys only; no reader in `ui/src`, section 17 A2); `prune` (unchanged, `at`-based); the AD-1346 store census; S3a's and S3b's tests.

## 12. PR body

> AD-1393 S3c (`Refs #1973`). Two items of comment 7813806314 on #1973, taken before the shadow week starts. (1) The crew attention shadow's batch write goes in chunks of 64 rows, each one INSERT statement and one commit, so a storage error leaves none of the failing chunk's rows behind and the shadow's `written` and `lost` counts agree with the table. A SAVEPOINT was measured and rejected: the journal's connection is shared across awaits and another writer's commit lands inside it. (2) `crew_attention_shadow` gains `run_id` (added to an existing table at journal start); each shadow writes a new uuid4 marker on its rows; the shadow read returns write order; the replay starts each marker's ledger at its first row and reports `run_ids` and `rows_without_run`. Conditions: section 3 of `prompts/ad-1393-s3c-shadow-atomic-write-and-run-marker.md` and the docstrings of `record_crew_attention_shadow` and `replay_report`. Tests: `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` (16 functions, 34 cases); two S3b tests amended in place: the read test for write order, and the saturated-history test, which now shows both runs repeated with or without the recorded boot and keeps S3b's boot cases for rows without a marker (two cases added). Review: <rounds and outcome>. Gate: `ad-1393-s3c`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-1393-s3c.receipt.json`. **The shadow stays off after the merge (`cognitive_journal.crew_attention_shadow`, default false). Next: the Captain arms it at the following restart (packet decision 6).** Live check once armed: the vessel log line `AD-1393 S3a: the shadow attention policy is on (run ...)`.

## 13. What this does not change

- `replay`, `would_block_report`, `activity_report`, the S2a and S2b metrics, `prune`'s retention and row cap.
- The online policy, its parameters (`PARAMS_VERSION` stays `provisional-1`) and the two seams (`observe_attention`).
- `config/system.yaml`, `config_models/`, every profile: nothing arms the shadow. No new setting.
- `ui/`, the event registry, `storage_declarations.py`.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (no BF).
- #1973: the orchestrator ticks the two checklist items of comment 7813806314 by editing that comment after the merge, and adds a note naming this contract.

## 15. Acceptance criteria

- The 34 new cases pass and every focused file stays green.
- **Item 1:** a failure inside a chunk leaves none of its rows for a later commit, and an interleaved writer's row is committed (A1; J3 killed); the shadow's counts equal the table's rows (A2; J4 killed); one INSERT and one commit per chunk (A3; J1, J2 killed).
- **Item 2:** an S3a table and a new table both end in `run_id` (M1; J5 killed); each shadow's rows carry its marker (M3, W1; S1, S3, P2 killed); the replay repeats two interleaved runs and a run whose clock stepped back (R1, R2; R1, J7 killed); boots restart only rows without a marker (R3; R2, R3 killed).
- **S3b's boot cases** still pass end-to-end for rows without a marker (Section 7c, `unmarked` and `unmarked_boot_unrecorded`).
- The preflight is green.
- J1 to J8, P1, P2, S1 to S3, R1 to R4 and F1 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-18, origin/main `4bc70487`)

```
git rev-parse HEAD
  4bc7048788d8eb4b4ece7b99c29c5adbc946786c
Grep "crew_attention_shadow|ADD COLUMN|async def record_cycle_post|async def start" src/probos/cognitive/journal.py
  119-132: the AD-660b, AD-658a and BF-901 ALTER TABLE lists
  234: CREATE TABLE IF NOT EXISTS crew_attention_shadow (   (247: cost_tokens, 248: params, 249: ")")
  251-252: the two indexes on at and thread_id
  267: async def start(self) -> None:
  326-328: the S3a executescript and the commit
  483-500: prune's retention and row cap for crew_attention_shadow (DELETE ... WHERE at < ?; ORDER BY at ASC LIMIT ?)
  646: async def record_cycle_post   (657-663: execute, then await self._db.commit())
  667-689: record_crew_attention_shadow (executemany 677, commit 685, return 0 at 688)
  1312-1333: get_crew_attention_shadow_rows (ORDER BY at DESC, rowid DESC at 1326; reversed at 1330)
Read src/probos/cognitive/journal.py:12-17
  import sqlite3; from typing import Any (no Final import; the new constant is a plain int)
Grep "SHADOW_COLUMNS|def shadow_row|def would_be_from_row" src/probos/cognitive/crew_attention_policy.py
  56: SHADOW_COLUMNS: Final = (      283: def shadow_row(      294: def would_be_from_row(
Read src/probos/cognitive/crew_attention_shadow.py
  39: MAX_BUFFERED_ROWS: Final = 10_000     56: self._ledger = AttentionLedger(self._params)
  58: self._buffer: deque[...] = deque()   74: self._buffer.append(shadow_row(...))   87: written = await self._journal.record_crew_attention_shadow(rows)
Read src/probos/cognitive/crew_attention_replay.py:59-147
  59-76: replay (unchanged)   128-147: replay_report
Read src/probos/routers/journal.py:104-152
  117-126: the docstring with the four conditions   144: read = journal.get_crew_attention_shadow_rows ...   149: boots = [interval.end_wall ...]
Read src/probos/startup/finalize.py:4488-4507, 4689-4692
  4503: shadow = CrewAttentionShadow(journal=journal)   4506: logger.info("AD-1393 S3a: the shadow attention policy is on; ...")
  4692: _attention_shadow = _wire_crew_attention_shadow(runtime=runtime, config=config)
Grep "await init_communication\(|await finalize_startup\(" src/probos/runtime.py
  3406: comm = await init_communication(     3801: fin = await finalize_startup(runtime=self, config=self.config)   (both in start, 2836-3963)
Read src/probos/startup/communication.py:714-722
  716: if config.cognitive_journal.enabled:   722: await cognitive_journal.start()
Grep "def connect|aiosqlite.connect" src/probos/storage/sqlite_factory.py
  18: async def connect(...)   37: conn = await aiosqlite.connect(target, uri=read_only)   (no journal_mode or isolation_level set)
Read d:/ProbOS/.venv/pyvenv.cfg
  version_info = 3.12.13
Grep "id=\"cognitive.journal\"" src/probos/cognitive/storage_declarations.py
  69: id="cognitive.journal",  71: owner_module="probos.cognitive.journal",  75: lifecycle_owner=...init_communication_services
Grep "journal" docs/development/architecture-baseline.yaml
  579: key: probos.cognitive.journal::CognitiveJournal   580-581: triggers: - lines
Read scripts/run_test_gate.py:1226-1257
  the nine PhaseSpec checks: import-origin, config-reference, config-profiles, config-facade, ad-ledger, seam-contracts, architecture-fitness, store-registry, compile
Read scripts/gen_ad_ledger.py:126-132
  the status patterns: RETIRED|ABANDONED|WITHDRAWN, SUPERSEDED, DEFERRED|POSTPONED, CLOSED|SHIPPED|STAGED|LANDED, OPEN
Read tests/test_ad1393_s3b_attention_replay_report.py:196-206
  203: ["early", "first", "second", "late"]   205: ["second", "late"]   206: set(read[0]) == set(rows[0])
Read tests/test_ad1393_s3a_shadow_attention_policy.py:212-219, 438-454
  218: assert tuple(row) == policy_module.SHADOW_COLUMNS ...   453: assert len(wiring) == 1 and len(starts) == 1
Grep "journal.py" tests/fixtures/ad1346_store_census.py; Read tests/test_ad1346_admission_store_census.py:98-116
  120: "src/probos/cognitive/journal.py": System(SHIP, ...)   113: assert len(found) == 82 and len(scoped) == 12
Grep "self._boot_id" src/probos
  admission/recorder.py:164: self._boot_id = uuid.uuid4().hex   (private to that recorder)
```

## 17. Absence Verified (2026-12-18 at `4bc70487`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | nothing in `src` reads or writes `crew_attention_shadow` beyond the journal, the route's read call and doc mentions | Grep `crew_attention_shadow` in `src/probos` | journal.py (schema 234-252, prune 483-497, write 667-678, read 1312-1324); routers/journal.py:144 (the read); config_models/emergence.py:384-388 (the setting); proactive.py:34,1474 and ward_room_router.py:18,25,80,99 (the seam, not the table); finalize.py (wiring); policy/shadow/replay docstrings | yes |
| A2 | no UI code reads the replay route's JSON | Grep `crew-attention\|crew_attention\|rows_read\|first_restart` in `ui/src` | no matches | yes; outside `src`/`tests`, `crew-attention/replay` appears only in `prompts/ad-1393-s3b-...`, `PROGRESS.md`, `DECISIONS.md` |
| A3 | no test pins the finalize log text | Grep `changes no dispatch` in `tests` | no matches | yes |
| A4 | the journal issues no ROLLBACK or SAVEPOINT today | Grep `ROLLBACK\|rollback\|SAVEPOINT\|in_transaction` in `cognitive/journal.py` | no matches | yes |
| A5 | `SHADOW_COLUMNS` has one test consumer and no other `src` consumer | Grep `SHADOW_COLUMNS` in `tests` and `src` | tests/test_ad1393_s3a_shadow_attention_policy.py:218; src: crew_attention_policy.py:56 only | yes |
| A6 | no seam contract or script names a touched symbol | Grep `crew_attention\|record_crew\|replay_report` in `config/**`, `scripts/**`, `docs/development/*seam*` | no files | yes |
| A7 | no test reads the touched modules as source text, other than the census path | Grep `cognitive/journal\.py\|crew_attention_(replay\|policy\|shadow)\.py\|getsource\(CognitiveJournal` in `tests` | tests/fixtures/ad1346_store_census.py:120 only | yes |
| A8 | no runtime-wide boot id exists to reuse | Grep `self\.(boot_id\|_boot_id\|session_id\|instance_id\|run_id\|boot_uuid)\s*[:=]` in `src/probos` | admission/recorder.py:164 (private), tools/browser/session.py:111 (a browser session) | yes |
| A9 | no listed reference project concerns SQLite batch writes or run markers | Read `docs/research/reference-projects.md` tables | agent harnesses, memory systems, protocols | yes; no row examined or updated |

## 18. Prior Art and Blind Spots (date used: 2026-12-18)

- **systemd-journald `_BOOT_ID`** ([systemd.journal-fields(7)](https://man7.org/linux/man-pages/man7/systemd.journal-fields.7.html), [journalctl(1)](https://man.archlinux.org/man/journalctl.1)): each journal entry carries the 128-bit boot id it was written in, and `journalctl -b <id>` selects a boot by matching that field rather than inferring boots from timestamps. **Adopted**: the same shape at the shadow's scale (a marker on every row, the replay matching on it).
- **OpenTelemetry `service.instance.id`** ([service semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/service/)): a per-instance id that may change at a restart; the example value is a UUID. **Adopted** as the precedent for a uuid4 per shadow construction, not persisted.
- **SQLite error response** ([lang_transaction.html](https://www3.sqlite.org/lang_transaction.html), [result codes](https://www.sqlite.org/rescode.html)): after SQLITE_FULL, SQLITE_IOERR, SQLITE_BUSY or SQLITE_NOMEM SQLite undoes the statement or may roll back the transaction; the docs warn the response may change between versions. **Absorbed** into the docstring's wording (no claim that other writers' rows survive a SQLite-initiated rollback) and into the hard stop on P3.
- **Internal:** S3a's and S3b's contracts (section 0); comment 7813806314; the journal's additive-migration pattern (`journal.py:119-132`, `_migrate_ad700b` at `:330`), adapted to a `PRAGMA table_info` check like AD-700b's. `docs/research/` holds no study of journal write atomicity (checked: the attention-budget research is about policy, not storage).
- **External search scope:** three searches (the boot-id field, SQLite's error response, the instance-id convention). The rest is ProbOS plumbing with no outside analogue. `reference-projects.md`: no relevant row (A9); overdue rows considered, none relevant.
- **Blind spots named:** (1) a savepoint on a shared async connection is not atomic (measured, D1); (2) a failed commit leaves rows a later writer may publish (stated, A4 tests the return); (3) a downgrade to a build without the column writes `''` rows after marked ones (they replay as rows without a marker); (4) retention and the row cap delete a run's oldest rows first, which is condition 3 for that run; (5) `rowid` order is write order only while the largest rowid stays below 2^63-1 (autoinc.html); (6) a run whose first row predates the read's cut is replayed from a non-empty online ledger (`truncated` says so).
- **Considered, out of scope:** persisting the marker across a restart (a restart starts a new online ledger, so a new marker is the truth); an index on `run_id` (no query filters on it).

## 19. Oracle (executed results, 2026-12-18)

**Where.** Oracle tree `G:\tmp\arch-oracle-1973f1`, detached at `4bc70487`, clean before the run. Probes in `G:\tmp\arch-probe-1973f1` (`test_probe_s3c_decisions.py` before applying, `test_probe_s3c_applied.py` after). Interpreter `d:/ProbOS/.venv` (CPython 3.12.13, bundled SQLite 3.50.4). Every run: `d:/ProbOS/.venv/Scripts/pytest.exe -o pythonpath=G:/tmp/arch-oracle-1973f1/src -o addopts= -n 0 -q -p no:cacheprovider -p no:randomly --rootdir G:/tmp/arch-oracle-1973f1 <files>`; the import path in each traceback was the oracle's `src`.

**Application.** Every SEARCH of sections 6 and 7 (17 blocks in Revision 0, plus 7b and the two 7c blocks of Revision 1) was applied with an exact-match edit that refuses a SEARCH found zero times or more than once; each matched once. The new test file was written from section 7's block. P-T1 and P-T2: each SEARCH matched once in the oracle's `PROGRESS.md` and `DECISIONS.md`.

**B1, red on base.** The new test file against the base source: `ImportError: cannot import name 'MAX_RUN_ID_CHARS' from 'probos.cognitive.crew_attention_shadow'`, 1 error at collection.

**New file.** 34 passed in 5.77 s.

**Focused command, first run:** 3 failed, 350 passed. The three were the S3b saturated-history test (`:387-427`) at `complete`, `boot_unrecorded` and `cut`: `assert (0, None) == (1, 1799915470.0)` for restarts, and `same: 147` against the pinned `73` for `boot_unrecorded`. Revision 1 (below) amends that test (7b, 7c). **Second run, after Revision 1:** 355 passed in 20.39 s. The S3b file alone: 33 passed.

**Decision probes (before applying; P1, P3, P5, P6, P7).**

| Probe | What | Result |
|---|---|---|
| P1 | the comment's SAVEPOINT design (SAVEPOINT, executemany, RELEASE, commit; ROLLBACK TO and RELEASE on error) on a real journal, one `record_cycle_post` task started just before the write | no failure: `returned 0, shadow_rows 3, posts 2` and `RELEASE` raised `no such savepoint`; failure on row 2: `returned 0, shadow_rows 1, posts 2` and `ROLLBACK TO` raised `no such savepoint` |
| P1 | the chunk design, same scenario | no failure: `returned 3, shadow_rows 3, posts 2`; failure on row 2: `returned 0, shadow_rows 0, posts 2` |
| P1 (applied) | the applied `record_crew_attention_shadow`, same scenario, failure by trigger | `returned 3, 3, 2` and `returned 0, 0, 2` |
| P3 | raw aiosqlite: a pending row of another writer, then `INSERT ... VALUES (1), (NULL), (3)` into a NOT NULL column | `IntegrityError: NOT NULL constraint failed`; `in_transaction` True; after commit the table holds `[100]` (the other writer's row only) |
| P3 | a trigger raising ABORT on the second row of a three-row INSERT | 0 rows of the statement after commit |
| P3 | a 500-row VALUES list written in descending order | rowid order equals the VALUES order |
| P5 | limits and inputs | `sqlite_version 3.50.4`, variable limit 32,766, compound-select limit 500 (a multi-row VALUES of 64 rows is under both); NaN into `REAL NOT NULL`: IntegrityError; infinity stored; `10**30` into INTEGER: OverflowError at bind; a 1,000,000-character text stored; a float into a TEXT column stored as text; TEXT affinity keeps a bytes value as a blob and stores `7` as `'7'` |
| P6 | cost per write (counted calls, then time) | base `executemany`: 1 call and 1 commit at every size; 0.028 s at 10,000 rows, 0.110 s at 40,000. Chunk design: (statements, commits) = (1, 1) at 1 and 64 rows, (2, 2) at 65, (157, 157) at 10,000 in 0.460 s, (625, 625) at 40,000 in 1.332 s |
| P7 | a dict of ledgers, one per marker, 50,000 rows (the design rejected in D3) | 1 marker 1.2 MiB peak; 7 markers 2.1 MiB; 50,000 markers 168.7 MiB, 2.39 s |

**Growth on the applied tree (P8; rule g).**

| Measure | Result |
|---|---|
| `replay_report`, 50,000 rows, 1 / 7 / 50,000 markers | 0.95 s 18.8 MiB / 1.08 s 18.2 MiB / 2.02 s 23.7 MiB (one ledger alive at a time) |
| `replay_report`, 200,000 rows (4x `MAX_REPLAY_ROWS`), 1 / 7 markers | 5.63 s 71.9 MiB / 5.84 s 71.6 MiB; the route reads at most `MAX_REPLAY_ROWS` |
| `replay_report`, 50,000 rows without a marker key, two boots | 0.27 s |
| `get_crew_attention_shadow_rows(inf, limit=50_000)` from a 50,000-row and a 200,000-row table | 0.24 s and 0.26 s, 50,000 rows each |

**Mutation campaign of record** (K2: the new file, the S3a file and the S3b file; each run bounded at 60 s; every run exited within it). Baseline: 100 passed in 5.64 s.

| # | Result | Failing tests (K2) |
|---|---|---|
| J1 | KILLED | A2; A3[65-2], A3[129-3], A3[10000-157]; A4 |
| J2 | KILLED | A2; A3[65-2], A3[129-3], A3[10000-157]; S3b 7c (5 cases) |
| J3 | KILLED | **A1[True]**; A3 (5 cases, `_Wrapped` counts no executemany as an INSERT); A4; I2[nan_at], I2[huge_cost] |
| J4 | KILLED | A2; A4 |
| J5 | KILLED | M1; M2 |
| J6 | KILLED | M2 |
| J7 | KILLED | M3; R2; S3b read test |
| J8 | KILLED | M1; M2; M3; R1; W1; S3b read test; S3b 7c (`complete`, `boot_unrecorded`, `cut`) |
| P1 | KILLED | M1; S3a `test_a_would_be_from_a_router_notice_round_trips_through_its_row` |
| P2 | KILLED | M3; R1; R3; W1; S3b 7c (3 cases) |
| S1 | KILLED | M3; W1; S3b 7c (3 cases) |
| S2 | KILLED | I1 (9 cases) |
| S3 | KILLED | M3; R1; W1; S3b 7c (3 cases) |
| R1 | KILLED | I3; R1; R3; S3b 7c (3 cases) |
| R2 | KILLED | R3 |
| R3 | KILLED | I3; R1; R3; S3b 7c (3 cases) |
| R4 | KILLED | I3 |
| F1 | KILLED | W1 |
| E1 (equivalent, not in the table) | survived, as stated in section 8 | the CREATE without its `run_id` line: 100 passed (start() adds the column) |

Each mutant was applied with an exact-match edit and restored the same way. After the campaign the focused command ran again: 355 passed in 18.66 s.

**Text scans.** The new test file holds none of fix, clos, resolv in any case. The contract's build-written text (REPLACE blocks, P-T1, P-T2, PR body) holds no ledger status word after Revision 1.

**Not run here, with the reason; the orchestrator runs these after the build:**
- The preflight (`run_test_gate.py --preflight-only`), `gen_ad_ledger.py` then `--check`, `check_store_registry.py --check`, `check_architecture_principles.py --check`, the compile check: the bridge denies `python.exe` other than `scripts/ad_ceiling.py`. Section 8 states each check's expected result from the code.
- `git diff --stat` and `git diff --check` on the oracle: the bridge denies `git -C`. Restoration after the campaign rests on the second focused run (355 passed, every killer above in it) and on each restore being an exact-match edit of the mutant line.
- sha256 of the mutated files: no hashing command is allowed. The campaign is of record for the files produced by applying sections 6 and 7 verbatim to `4bc70487` (section 9, step 4).
- The broad gate; a real `ProbOSRuntime.start` (W2 reads the syntax trees, as S3a's wiring test does).
- The case of a second `CognitiveJournal` on the same file and of `uuid.uuid4()` raising (D5).

## Revision 1, 2026-12-18 (after the oracle run of section 19; the decisions are the Architect's)

1. **The S3b saturated-history test is amended in place (Section 7, 7b and 7c).** It wrote its rows through real shadows and pinned the boots-only replay: with markers, its `boot_unrecorded` case now agrees 147 of 147, and `restarts` counts only rows without a marker. Deleting or skipping it would drop S3b's only end-to-end boot test, so it gains two cases that blank the markers (as a pre-S3c build wrote its rows) and keep S3b's two boot expectations; the three original cases now assert the marked result. Renamed `..._repeated_from_each_run_start`. Section 0's "not re-decided" holds: S3b's boot logic is unchanged and still tested end-to-end.
2. **Ledger status words removed** from build-written text: "landed" in P-T2's "Why" and in the PR body.
3. **Section 9, step 4:** the campaign of record is tied to applying sections 6 and 7 verbatim, because no file hash could be taken here.
