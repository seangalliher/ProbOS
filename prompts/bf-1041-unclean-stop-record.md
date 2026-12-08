# BF-1041 (#2068): an unclean stop is recorded by the vessel clock, and the stasis record says so and bounds its Duration

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 -- read-only consult (bf1041), saved by the orchestrator
**Status:** Ready to build from main `bb06f9ad`; the 26 edits of section 6 also apply, unchanged, at main `e4d29590`. Re-verify the anchors in "Check again at build time".
**Corrected by:** the orchestrator, 2026-12-08: the live-log counts in sections 1, 6 (D-1), 12 and 13 re-counted from the retained log (22 stop records, 10 without a freeze); the case count of the new test file (12, not 13).
**Revised by:** the orchestrator, 2026-12-08, after review round 1: the warm-boot orientation leaves out its two sentences that the memories are unchanged after an unclean stop (D7, blocks O-6 and O-7, test T10, mutants M20 to M23), and the cancellation row of the section 2 table is split by where a cancellation lands (test T11, mutants M9 and M24).
**Revised by:** the orchestrator, 2026-12-08, after review round 2, on the Architect's decision: the cancellation rows are split at the COMMIT's submission, not at its start (section 2 table, T11 docstring, property 9, D-1); D7 and section 8 name the orientation onboarding sets after boot as out of scope (follow-up).
**Number:** BF-1041 (#2068), already allocated. This item allocates none.
**Dependencies:** BF-1018 (#1927, the vessel clock) and BF-1033 (#1981, the one-interval record), both merged.
**Estimated tests:** 11 new test functions (16 cases) in `tests/test_bf1041_unclean_stop.py`; 1 new assertion in `tests/test_issue1419_failed_start_rollback.py`; 1 stub signature in `tests/test_bf1018_vessel_clock.py`.

---

## 1. Problem

After a hard kill the next boot shows the crew `STASIS RECORD (AUTHORITATIVE ...)` with no word that the previous session never shut down. Nothing in the vessel records whether the run before a boot stopped cleanly:

- `session_last.json` is written at the START of a stop (`startup/shutdown.py:1062-1083`; the CLI and server paths also write it before `runtime.stop()`, `__main__.py:755-771` and `:1030`, and then bound the stop at 10 s, `:777`/`:785` and `:1063`/`:1083`). After a kill during the run the file still holds the previous clean stop.
- The vessel clock's interval starts at the later of its last mark and the record (`substrate/vessel_clock.py:190-201`). After a clean stop the later mark is the clock's final mark (`shutdown.py:2052-2059`, after the record) and after a kill it is the last heartbeat: `source` is `"heartbeat"` in both.
- The AD-820 marker (`shutdown_integrity.py`) is written at the end of shutdown Phase 1 (`shutdown.py:1487-1539`) and never set at boot, so a kill leaves the previous "clean".
- The clock's final mark (`shutdown.py:2055`) comes before the AD-573 working-memory freeze (`:2130-2149`), the only writer of the working-memory store (`:2146`). The live log (`probos.log` to `probos.log.3`, 2026-09-21 to 2026-12-01) holds 22 stop records (`ProbOS shutting down...`); 10 have no `AD-573: Froze working memory` line before the next boot. 8 of the 10 end in Phase 2, after the AD-820 marker and before the freeze, 7 of them right after `AD-1286: ElasticTeamStore stopped`, e.g. `probos.log.1:18686-18705` (shutdown 15:04:44, last line 15:04:51, next boot 15:05:17); the other 2 end in Phase 1. Three of the 10 were cut short by a second shutdown request (`BF-598: shutdown() re-entered`, then `os._exit`), e.g. `probos.log.3:8245-8251`.

The error bound in the issue is reversed: the last mark L is written before the vessel stops at D (L <= D < L + period when the heartbeat runs), so the stasis measured from L over-states the true stasis by up to one heartbeat period.

## 2. Solution

The vessel clock keeps one `vessel_run` row (`stopped_clean` 0 or 1):
- `start()` reads it, then sets it to 0 in the commit of its first mark.
- `stop()` saves its final mark and sets it to 1 in one commit (`_write_mark(clean=True)`). A heartbeat never touches it. A failed final write saves neither.
- A ledger with no row (every ledger before this change) reads "unrecorded".

`shutdown()` stops the clock directly after the working-memory freeze and before the pools step, so a stop that ends before the freeze leaves the row at 0.

The boot interval carries what the clock read: `StasisInterval.stop` (`"clean"`, `"unclean"`, `"unrecorded"`) and `heartbeat_seconds`, neither part of equality. It reaches finalize unchanged through `runtime._stasis_interval` (BF-1033).

After an unclean stop:
- the STASIS RECORD adds one `Stop:` line after Resume: the stop was unclean, the vessel stopped after the last moment it was known to be running, within one period of it if the heartbeat kept time, so the true stasis is between about Duration minus the period and Duration; the announcement, consolidation and freeze may not have run; the working memory restored comes from the last shutdown that saved it.
- the All Hands post carries the same text in place of "All crew identities and memories are intact."
- the warm-boot orientation leaves out its two sentences that the memories are unchanged: "Your identity and memories are intact" reads "Your identity is intact", and "Nothing processed during your stasis - memories are exactly as they were." reads "Nothing processed during your stasis." The cold-start manifest's sentence about memories while offline (`orientation.py:337`) is rendered only by the cold-start orientation and is unchanged.
- Phase 4 logs `BF-1041: the previous stop was unclean: ...` (a warning); otherwise `BF-1041: the previous stop was clean|unrecorded`.

| Case | `session_last.json` | clock marks | `vessel_run` | next boot reads |
|---|---|---|---|---|
| clean stop | written at the stop's start | final mark after the freeze | 1 | clean, interval from the final mark |
| stop cut short before the clock step (10 s bound, kill) | written at the stop's start | last heartbeat | 0 | unclean, from the later of the two |
| `stop()` cancelled before its final COMMIT is submitted | written | final write rolled back (the connection closes with no commit) | 0 | unclean |
| `stop()` cancelled after its final COMMIT is submitted (queued or running) | written | final mark and flag both saved (the connection's one worker thread runs the COMMIT before the close queued after it) | 1 | clean, interval from the final mark |
| kill during the run | the previous session's record | last heartbeat | 0 | unclean, from the heartbeat |
| failed start rolled back after Phase 4 (BF-137, BF-882) | refreshed if it exists, never created | rollback's final mark | 1 | clean |
| failed start before Phase 4 | refreshed if it exists | unchanged | unchanged | what the run before it left |
| first boot | none | new ledger | 0 from this run | first boot, no interval |
| soft reset | kept | kept | kept | as before the reset |
| reset tier 2 | removed | removed | removed | first boot |
| ledger from before BF-1041 | any | kept | no row | unrecorded |
| clock cannot start | any | none | none | interval from the record, unrecorded |

Heavier designs rejected:
- a stop-state service or a new lifecycle state: the interval already carries the boot's stasis to every reader;
- per-step shutdown progress records: the crew needs "complete or not", and the text names what may not have run.

## 3. Decisions

- **D1. The signal is a `vessel_run` row in the clock's ledger.** It has the same writer, the same commits and the same reset tiers as the marks it qualifies.
- **D2. "Clean" means the stop got past the working-memory freeze.** The clock's shutdown step moves there. The final mark moves later by the steps in between (seconds), so a clean stasis starts closer to the true stop. This is the one change to BF-1018's ledger semantics, and it is made for that reason.
- **D3. Legacy reads "unrecorded", never "unclean".**
- **D4. The bound runs downward.** The true stasis is between about N minus ceil(period) and N seconds, never below 0, where N is the record's whole-second Duration. The period is the interval's `heartbeat_seconds`, the period of the clock that recorded it; the runtime builds every clock with the default.
- **D5. The clean-stop record and post are byte-identical to the base.** The header stays AUTHORITATIVE.
- **D6. `_lifecycle_state`, `_stasis_duration`, the HXI scalars and the BF-1018 boot line are unchanged.**
- **D7. After an unclean stop the warm-boot orientation promises nothing about the memories.** The Stop line says the working memory restored may be older than the previous session, so the identity sentence reads "Your identity is intact" and the architecture reminder's line ends "Nothing processed during your stasis." A clean or unrecorded stop keeps both sentences, byte for byte. D7 covers the orientation `_orient_crew_after_stasis` sets at boot, the only one built with the boot's measured stasis record and Stop line; the orientation onboarding sets for an agent wired after boot is built with no measured stasis values and is out of scope (section 8).

## 4. Consumers

| Consumer | file:line at base | After |
|---|---|---|
| STASIS RECORD | `finalize.py:4438-4447`, `orientation.py:452-485` | adds `Stop:` when `stasis_stop_note(runtime._stasis_interval)` is not "" |
| Warm-boot orientation: identity sentence and architecture reminder | `orientation.py:478`, `:501` | after an unclean stop: "Your identity is intact", "- Nothing processed during your stasis." (O-6); unchanged otherwise |
| All Hands post | `finalize.py:6706-6710` -> `orientation.py:172-182` | `Stop: <note>` in place of the intact sentence when unclean |
| Phase 4 log | `cognitive_services.py:657-659` | one BF-1041 line after the BF-1018 line |
| `_stasis_duration`, `temporal.stasis_duration`, proactive context | `runtime.py:3119`, `:2438`; `proactive.py:1918-1919` | unchanged |
| WM restore, dreaming | `finalize.py:6739-6776`; `dreaming.py:265` | unchanged (`_lifecycle_state` unchanged) |
| Rollback | `shutdown.py:954` with `rollback=True` | the clock step runs at its new place; the rollback skips the freeze |

## 5. Tests

| # | Test | Crosses |
|---|---|---|
| T1 | `test_after_a_clean_stop_the_record_and_the_post_read_as_before` | real clock -> Phase 4 -> `_orient_crew_after_stasis` -> render; post |
| T2 | `test_a_hard_kill_after_a_newer_heartbeat_reads_unclean_and_bounds_the_duration` | the same chain; caplog |
| T3 | `test_a_stop_cut_short_after_the_session_record_reads_unclean_from_the_record_time` | the same chain; `session_record` source |
| T4 | `test_a_first_boot_records_no_stasis_and_marks_this_run_running` | Phase 4 |
| T5 | `test_a_ledger_from_before_bf1041_reads_unrecorded_never_unclean` | legacy ledger -> Phase 4 -> render |
| T6 | `test_a_heartbeat_leaves_the_run_running_and_only_a_completed_stop_marks_it_clean` | clock |
| T7 | `test_a_final_mark_whose_clean_stop_cannot_be_saved_saves_neither` | clock, one commit |
| T8 | `test_shutdown_stops_the_vessel_clock_after_the_working_memory_freeze_and_before_the_pools` | `shutdown` source order |
| T9 | `test_the_stop_note_is_only_for_an_unclean_stop_and_bounds_the_true_stasis` (4 cases) | `stasis_stop_note`, post |
| T10 | `test_an_unclean_warm_boot_orientation_leaves_out_the_promise_that_the_memories_are_unchanged` (2 cases) | `render_warm_boot_orientation` with the manifest: clean and unclean |
| T11 | `test_a_stop_cancelled_while_its_final_write_runs_saves_the_mark_and_the_flag_together_or_neither` (2 cases) | real clock, real SQLite worker thread held at the flag update and at the COMMIT; next start |
| E1 | `test_a_failed_start_after_a_real_session_leaves_the_next_boot_a_stasis_recovery_from_the_failed_start` (edited) | real `ProbOSRuntime` start, rollback, start: stop reads clean |
| E2 | `test_a_cancelled_stop_still_closes_the_connection` (stub signature) | unchanged assertions |

**Determinism.** Every wall time is the constant epoch `B0` or an offset of it. A kill is simulated by a wall clock that raises, so `stop()` saves nothing and only releases its handle. No test sleeps on the real clock. T11 holds the SQLite worker thread with a `threading.Event` and waits on it with a 10 s ceiling; it passes only when the held statement was reached.

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1041_unclean_stop.py tests/test_bf1018_vessel_clock.py tests/test_bf1033_stasis_record_one_instant.py tests/test_issue1419_failed_start_rollback.py tests/test_orientation.py tests/test_bf923_episodic_recall_callers.py tests/test_bf235_stale_identity_cache.py tests/test_temporal_context.py tests/test_ad628i_drill_query_tool.py tests/test_ad628i_drill_due_checker.py tests/test_ad628i_drill_calendar_persistence.py tests/test_ad598_importance_scoring.py tests/test_ad576_llm_unavailability.py tests/test_ad595b_naming_billet.py tests/test_bf941_fresh_start_window.py tests/test_ad654d_internal_emitters.py -q -n 0
```
How the set was built: every file under `tests/` that names `StasisInterval`, `VesselClock`, `stasis_recovery_announcement`, `stasis_record_fields`, `build_orientation`, `render_warm_boot_orientation`, `_orient_crew_after_stasis`, `OrientationContext` or `vessel clock stop` (ripgrep: 14 files), plus `test_ad654d_internal_emitters.py` (it executes an AST slice of `shutdown`) and the new file. Limit: the many other callers of `shutdown()` and `init_cognitive_services`, and the store-registry check of the edited retention note, are left to the broad gate.

## 6. Implementation

### Section 1: `src/probos/substrate/vessel_clock.py`

**V-1** (import field)

SEARCH:
```python
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable
```
REPLACE:
```python
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable
```

**V-2** (the vessel_run table)

SEARCH:
```python
CREATE TABLE IF NOT EXISTS vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
"""
```
REPLACE:
```python
CREATE TABLE IF NOT EXISTS vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vessel_run (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    stopped_clean INTEGER NOT NULL CHECK (stopped_clean IN (0, 1))
);
"""
```

**V-3** (the interval carries the previous stop and the heartbeat period)

SEARCH:
```python
    ``source`` names the mark that bounded the start: ``"heartbeat"`` (the clock's own
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).
    """

    start_wall: float
    end_wall: float
    source: str
```
REPLACE:
```python
    ``source`` names the mark that bounded the start: ``"heartbeat"`` (the clock's own
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).

    BF-1041: ``stop`` says how the run before the stasis ended: ``"clean"`` (its clock's
    ``stop()`` saved the final mark), ``"unclean"`` (that run started the clock and never
    saved the final mark) or ``"unrecorded"`` (nothing says: a ledger from before BF-1041,
    a clock with no database, an interval measured without the clock, or a row loaded from
    the ledger, which keeps no stop). After an unclean stop the vessel stopped after
    ``start_wall``, within ``heartbeat_seconds`` of it when the heartbeat kept time.
    ``heartbeat_seconds`` is the period of the clock that recorded the interval; the runtime
    builds every clock with the default period. Neither field takes part in equality.
    """

    start_wall: float
    end_wall: float
    source: str
    stop: str = field(default="unrecorded", compare=False)
    heartbeat_seconds: float = field(default=0.0, compare=False)
```

**V-4** (start reads the previous run's stop and puts it on the boot interval)

SEARCH:
```python
        previous_shutdown_wall = _finite(previous_shutdown_wall)  # a corrupt record never reaches the ledger
        last_alive: float | None = None
        if self._db_path:
            self._db = await self._connection_factory.connect(self._db_path)
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
            last_alive = _finite(await self._load())
        marks = [
            (float(mark), source)
            for mark, source in ((last_alive, "heartbeat"), (previous_shutdown_wall, "session_record"))
            if mark is not None
        ]
        interval: StasisInterval | None = None
        if marks:
            begin, source = max(marks)
            if self._ends and begin < self._ends[-1]:
                begin = self._ends[-1]  # never count a recorded stasis twice
            if begin < now:
                interval = StasisInterval(begin, now, source)
```
REPLACE:
```python
        previous_shutdown_wall = _finite(previous_shutdown_wall)  # a corrupt record never reaches the ledger
        last_alive: float | None = None
        previous_stop = "unrecorded"  # BF-1041: no database, or a ledger with no vessel_run row
        if self._db_path:
            self._db = await self._connection_factory.connect(self._db_path)
            await self._db.executescript(_SCHEMA)
            await self._db.commit()
            loaded_alive, loaded_clean = await self._load()
            last_alive = _finite(loaded_alive)
            if loaded_clean is not None:
                previous_stop = "clean" if loaded_clean else "unclean"
        marks = [
            (float(mark), source)
            for mark, source in ((last_alive, "heartbeat"), (previous_shutdown_wall, "session_record"))
            if mark is not None
        ]
        interval: StasisInterval | None = None
        if marks:
            begin, source = max(marks)
            if self._ends and begin < self._ends[-1]:
                begin = self._ends[-1]  # never count a recorded stasis twice
            if begin < now:
                interval = StasisInterval(
                    begin, now, source, stop=previous_stop, heartbeat_seconds=self._heartbeat_seconds,
                )
```

**V-5** (this run is running, in the commit of its first mark)

SEARCH:
```python
                "ON CONFLICT(id) DO UPDATE SET last_alive_wall = excluded.last_alive_wall",
                (now,),
            )
            await self._db.commit()
```
REPLACE:
```python
                "ON CONFLICT(id) DO UPDATE SET last_alive_wall = excluded.last_alive_wall",
                (now,),
            )
            # BF-1041: this run is running until a stop() saves its final mark; same commit as the mark.
            await self._db.execute(
                "INSERT INTO vessel_run (id, stopped_clean) VALUES (1, 0) "
                "ON CONFLICT(id) DO UPDATE SET stopped_clean = excluded.stopped_clean",
            )
            await self._db.commit()
```

**V-6** (the final mark also marks the stop clean)

SEARCH:
```python
            try:
                await self._write_mark()
            finally:
```
REPLACE:
```python
            try:
                await self._write_mark(clean=True)  # BF-1041: the final mark and the clean stop, one commit
            finally:
```

**V-7** (load returns the previous run's stop flag)

SEARCH:
```python
    async def _load(self) -> float | None:
        """Read the recorded stasis intervals and the last-alive mark."""
        cursor = await self._db.execute(
            "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall, id",
        )
        rows = await cursor.fetchall()
        self._intervals = [StasisInterval(float(r[0]), float(r[1]), str(r[2])) for r in rows]
        self._index()
        cursor = await self._db.execute("SELECT last_alive_wall FROM vessel_alive WHERE id = 1")
        row = await cursor.fetchone()
        return float(row[0]) if row else None
```
REPLACE:
```python
    async def _load(self) -> tuple[float | None, bool | None]:
        """Read the recorded stasis intervals, the last-alive mark and the previous run's stop flag.

        BF-1041: the flag is True when the previous run's ``stop()`` saved its final mark, False
        when that run started the clock and never did, and None when no run has written it.
        """
        cursor = await self._db.execute(
            "SELECT start_wall, end_wall, source FROM stasis_interval ORDER BY start_wall, id",
        )
        rows = await cursor.fetchall()
        self._intervals = [StasisInterval(float(r[0]), float(r[1]), str(r[2])) for r in rows]
        self._index()
        cursor = await self._db.execute("SELECT last_alive_wall FROM vessel_alive WHERE id = 1")
        row = await cursor.fetchone()
        cursor = await self._db.execute("SELECT stopped_clean FROM vessel_run WHERE id = 1")
        stop_row = await cursor.fetchone()
        return (float(row[0]) if row else None), (None if stop_row is None else stop_row[0] == 1)
```

**V-8** (the clean flag goes in the final mark's commit)

SEARCH:
```python
    async def _write_mark(self) -> None:
        """Persist the last-alive mark (log-and-degrade).

        A missed mark only moves a later crash's stasis start earlier, so memory ages
        less, never more.
        """
        if self._db is None:
            return
        try:
            mark = _finite(self._wall_fn())
            if mark is None:
                raise ValueError("the wall clock returned a non-finite time")
            await self._db.execute(
                "UPDATE vessel_alive SET last_alive_wall = ? WHERE id = 1", (mark,),
            )
            await self._db.commit()
```
REPLACE:
```python
    async def _write_mark(self, *, clean: bool = False) -> None:
        """Persist the last-alive mark (log-and-degrade).

        A missed mark only moves a later crash's stasis start earlier, so memory ages
        less, never more. BF-1041: ``clean=True`` (the final mark of ``stop()``) also
        marks this run's stop clean, in the same commit; when that write fails, neither
        is saved and the next boot reads the stop as unclean.
        """
        if self._db is None:
            return
        try:
            mark = _finite(self._wall_fn())
            if mark is None:
                raise ValueError("the wall clock returned a non-finite time")
            await self._db.execute(
                "UPDATE vessel_alive SET last_alive_wall = ? WHERE id = 1", (mark,),
            )
            if clean:
                await self._db.execute("UPDATE vessel_run SET stopped_clean = 1 WHERE id = 1")
            await self._db.commit()
```

### Section 2: `src/probos/substrate/storage_declarations.py`

**G-1** (the declaration names the new row)

SEARCH:
```python
            "follows a stop, and one vessel_alive row the heartbeat updates "
            "in place. Each interval row keeps the two marks its start was "
```
REPLACE:
```python
            "follows a stop, one vessel_alive row the heartbeat updates in "
            "place, and one vessel_run row (BF-1041) that start() sets to "
            "running and a stop() that saves its final mark sets to stopped "
            "clean. Each interval row keeps the two marks its start was "
```

### Section 3: `src/probos/startup/shutdown.py`

**S-1** (the clock step leaves its place after the activation tracker)

SEARCH:
```python
    # BF-1018: stop the vessel clock: the heartbeat ends and a final last-alive mark is written.
    # The runtime drops its reference, as for every component; a consumer that holds the clock
    # keeps converting from the intervals in memory.
    _vessel_clock = getattr(runtime, "vessel_clock", None)
    if _vessel_clock is not None:
        with steps("vessel clock stop", _vessel_clock):
            await _vessel_clock.stop()
        runtime.vessel_clock = None

    # Stop Cognitive Skill Catalog (AD-596a)
```
REPLACE:
```python
    # Stop Cognitive Skill Catalog (AD-596a)
```

**S-2** (the clock step follows the working-memory freeze)

SEARCH:
```python
        except Exception as e:
            logger.warning("AD-573: Working memory freeze failed: %s", e)

    # Stop all pools, then drain any previously scheduled or concurrent
```
REPLACE:
```python
        except Exception as e:
            logger.warning("AD-573: Working memory freeze failed: %s", e)

    # BF-1018: stop the vessel clock: the heartbeat ends and a final last-alive mark is written.
    # BF-1041: the same commit marks this run's stop clean, so the step follows the working-memory
    # freeze above: a stop that ends before the freeze leaves the run marked running, and the next
    # boot reads it as unclean. The runtime drops its reference, as for every component; a consumer
    # that holds the clock keeps converting from the intervals in memory.
    _vessel_clock = getattr(runtime, "vessel_clock", None)
    if _vessel_clock is not None:
        with steps("vessel clock stop", _vessel_clock):
            await _vessel_clock.stop()
        runtime.vessel_clock = None

    # Stop all pools, then drain any previously scheduled or concurrent
```

### Section 4: `src/probos/startup/cognitive_services.py`

**C-1** (Phase 4 logs how the previous run stopped)

SEARCH:
```python
            stasis_interval = boot_stasis
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(boot_stasis.seconds))
```
REPLACE:
```python
            stasis_interval = boot_stasis
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(boot_stasis.seconds))
            # BF-1041: the clock read how the run before this boot stopped (its vessel_run row).
            if boot_stasis.stop == "unclean":
                logger.warning(
                    "BF-1041: the previous stop was unclean: that run never saved the vessel clock's final mark, "
                    "so the stasis starts at the last mark it saved and may be up to %.0f s longer than the true stasis",
                    boot_stasis.heartbeat_seconds,
                )
            else:
                logger.info("BF-1041: the previous stop was %s", boot_stasis.stop)
```

### Section 5: `src/probos/cognitive/orientation.py`

**O-1** (the context carries the Stop text)

SEARCH:
```python
    # Cognitive grounding
    episodic_memory_count: int = 0  # how many episodes this agent has
```
REPLACE:
```python
    stasis_stop_note: str = ""  # BF-1041: the record's Stop text after an unclean stop, else ""
    # Cognitive grounding
    episodic_memory_count: int = 0  # how many episodes this agent has
```

**O-2** (the Stop text, and the post uses it)

SEARCH:
```python
def stasis_recovery_announcement(interval: StasisInterval | None) -> str:
    """BF-1033: the All Hands stasis-recovery text, from the same interval as the warm-boot stasis record."""
    seconds, began, ended = stasis_record_fields(interval)
    duration = format_duration(seconds) if ended else "not measured"
    return (
        "All hands: The ship has returned from stasis. "
        f"Stasis duration: {duration}. "
        f"Stasis began: {began or 'unknown'}; ended: {ended or 'unknown'}. "
        "All crew identities and memories are intact. "
        "Resume normal operations."
    )
```
REPLACE:
```python
def stasis_stop_note(interval: StasisInterval | None) -> str:
    """BF-1041: the stasis record's Stop text after an unclean stop; "" for a clean or unrecorded stop, or no interval.

    An unclean stop is a run that started the vessel clock and never saved its final mark, which
    shutdown() saves after the working-memory freeze. The interval starts at the last mark that run
    saved; the vessel stopped after it, within one heartbeat period when the heartbeat kept time, so
    Duration is at most about one period longer than the true stasis.
    """
    if interval is None or interval.stop != "unclean":
        return ""
    seconds, _, _ = stasis_record_fields(interval)
    longest = int(seconds)
    period = math.ceil(interval.heartbeat_seconds)
    shortest = max(0, longest - period)
    return (
        "unclean. The previous session did not complete its shutdown (a crash, a kill, a power loss, "
        "or a shutdown cut short). The vessel stopped after the last moment it was known to be running, "
        f"within {period} s of it if its heartbeat kept time, so the true stasis is between about "
        f"{shortest} s and {longest} s. Its Entering Stasis announcement, shutdown memory consolidation "
        "and working-memory freeze may not have run: the working memory restored at this boot comes from "
        "the last shutdown that saved it, which may be older than the previous session."
    )


def stasis_recovery_announcement(interval: StasisInterval | None) -> str:
    """BF-1033: the All Hands stasis-recovery text, from the same interval as the warm-boot stasis record.

    BF-1041: after an unclean stop the post carries the record's Stop text in place of the sentence
    that crew memories are intact.
    """
    seconds, began, ended = stasis_record_fields(interval)
    duration = format_duration(seconds) if ended else "not measured"
    stop_note = stasis_stop_note(interval)
    ending = f"Stop: {stop_note} " if stop_note else "All crew identities and memories are intact. "
    return (
        "All hands: The ship has returned from stasis. "
        f"Stasis duration: {duration}. "
        f"Stasis began: {began or 'unknown'}; ended: {ended or 'unknown'}. "
        f"{ending}"
        "Resume normal operations."
    )
```

**O-3** (build_orientation takes the Stop text)

SEARCH:
```python
        crew_count: int = 0,
        departments: list[str] | None = None,
```
REPLACE:
```python
        stasis_stop_note: str = "",  # BF-1041
        crew_count: int = 0,
        departments: list[str] | None = None,
```

**O-4** (and puts it in the context)

SEARCH:
```python
            stasis_resume_utc=stasis_resume_utc,
            episodic_memory_count=episodic_memory_count,
```
REPLACE:
```python
            stasis_resume_utc=stasis_resume_utc,
            stasis_stop_note=stasis_stop_note,
            episodic_memory_count=episodic_memory_count,
```

**O-5** (the record shows a Stop line only after an unclean stop)

SEARCH:
```python
                "Duration is Resume minus Shutdown)"
            )
        stasis_lines.extend([
```
REPLACE:
```python
                "Duration is Resume minus Shutdown)"
            )
        if ctx.stasis_stop_note:  # BF-1041: only after an unclean stop
            stasis_lines.append(f"  Stop: {ctx.stasis_stop_note}")
        stasis_lines.extend([
```

**O-6** (after an unclean stop the identity sentence makes no promise about the memories)

SEARCH:
```python
            f"Your identity and memories are intact — you are still {ctx.callsign or 'yourself'}"
```
REPLACE:
```python
            # BF-1041: after an unclean stop the Stop line says the working memory may be older than the previous session
            f"{'Your identity is intact' if ctx.stasis_stop_note else 'Your identity and memories are intact'}"
            f" — you are still {ctx.callsign or 'yourself'}"
```

**O-7** (and so does the architecture reminder)

SEARCH:
```python
                "- Nothing processed during your stasis — memories are exactly as they were.\n"
```
REPLACE:
```python
                f"- Nothing processed during your stasis{'.' if ctx.stasis_stop_note else ' — memories are exactly as they were.'}\n"
```

### Section 6: `src/probos/startup/finalize.py`

**F-1** (import the Stop text)

SEARCH:
```python
    from probos.cognitive.orientation import count_agent_episodes, stasis_record_fields
```
REPLACE:
```python
    from probos.cognitive.orientation import count_agent_episodes, stasis_record_fields, stasis_stop_note
```

**F-2** (pass it to each crew member's orientation)

SEARCH:
```python
                    episodic_memory_count=_ep_count,
                    trust_score=_trust,
```
REPLACE:
```python
                    stasis_stop_note=stasis_stop_note(runtime._stasis_interval),  # BF-1041: "" unless unclean
                    episodic_memory_count=_ep_count,
                    trust_score=_trust,
```

### Section 7: `tests/test_bf1018_vessel_clock.py`

**T-1** (the stuck final write takes the keyword stop() now passes)

SEARCH:
```python
    async def stuck_write() -> None:  # a final mark write that never ends: the shutdown bound cancels the stop
```
REPLACE:
```python
    async def stuck_write(*, clean: bool = False) -> None:  # a final mark write that never ends: the shutdown bound cancels the stop
```

### Section 8: `tests/test_issue1419_failed_start_rollback.py`

**T-2** (a real start after a rollback reads the previous stop as clean)

SEARCH:
```python
        assert second._stasis_interval.seconds == second._stasis_duration
```
REPLACE:
```python
        assert second._stasis_interval.seconds == second._stasis_duration
        # BF-1041: the session before the failed start stopped the clock, and a rollback that started it
        # stops it too, so the stop before this boot reads clean.
        assert second._stasis_interval.stop == "clean"
```

### Section 9: `tests/test_bf1041_unclean_stop.py` (N-1, new file, full)

CREATE:
```python
"""BF-1041 (#2068): after an unclean stop the stasis record says so and bounds its Duration.

The vessel clock keeps one vessel_run row. start() sets it to running; only a stop() that saves its
final mark sets it to stopped clean, in the same commit, and shutdown() stops the clock after the
working-memory freeze. The next boot reads the row into the boot interval's ``stop``. The warm-boot
record and the All Hands post add the Stop text only when it is "unclean", and the warm-boot orientation
then leaves out its two sentences that the memories are unchanged. Every store lives under tmp_path and
every wall time is a constant epoch, so no test waits on real time.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive.orientation import (
    CognitiveArchitectureManifest,
    OrientationContext,
    OrientationService,
    stasis_recovery_announcement,
    stasis_stop_note,
)
from probos.config import SystemConfig
from probos.startup.cognitive_services import init_cognitive_services
from probos.startup.finalize import _orient_crew_after_stasis
from probos.startup.shutdown import shutdown
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock

B0 = 1_800_000_000.0  # a constant wall epoch on a whole second, so every expected stamp is exact
HOUR = 3600.0
_PHASE_FOUR_LOG = "probos.startup.cognitive_services"

# The ledger schema before BF-1041: the two BF-1018 tables, no vessel_run table.
_LEGACY_SCHEMA = """
CREATE TABLE stasis_interval (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_wall REAL NOT NULL,
    end_wall REAL NOT NULL,
    source TEXT NOT NULL,
    heartbeat_wall REAL,
    session_shutdown_wall REAL,
    recorded_at REAL NOT NULL
);
CREATE TABLE vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
"""


class _Wall:
    """A settable wall clock. ``crashed`` makes each read raise, as in a process that died."""

    def __init__(self, t: float) -> None:
        self.t = t
        self.crashed = False

    def __call__(self) -> float:
        if self.crashed:
            raise RuntimeError("BF-1041 test: the process is gone")
        return self.t


class _CrewMember:
    """A crew agent as the warm-boot loop reads it (the shape tests/test_bf1033_stasis_record_one_instant.py uses)."""

    agent_type = "counselor"
    id = "counselor-0"
    sovereign_id = None
    callsign = "Troi"

    def __init__(self) -> None:
        self.orientation_text = ""

    def set_orientation(self, rendered: str, ctx: Any) -> None:
        self.orientation_text = rendered


def _stamp(wall_s: float) -> str:
    return datetime.fromtimestamp(wall_s, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _execute(db: Path, sql: str, params: tuple = ()) -> None:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def _legacy_ledger(db: Path, last_alive: float) -> None:
    """A ledger written before BF-1041: the two BF-1018 tables and a last-alive mark."""
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        conn.executescript(_LEGACY_SCHEMA)
        conn.execute("INSERT INTO vessel_alive (id, last_alive_wall) VALUES (1, ?)", (last_alive,))
        conn.commit()
    finally:
        conn.close()


def _record(tmp_path: Path, shutdown_wall: float) -> None:
    """The session record shutdown() writes first, at the start of a stop."""
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": shutdown_wall}))


async def _clean_run(ledger: Path, started: float, stopped: float) -> None:
    """A run that started the clock at ``started`` and stopped cleanly at ``stopped``."""
    wall = _Wall(started)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    wall.t = stopped
    await clock.stop()


async def _killed_run(ledger: Path, started: float, last_beat: float) -> None:
    """A run that started the clock at ``started``, saved a heartbeat at ``last_beat`` and died."""
    wall = _Wall(started)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    _execute(ledger, "UPDATE vessel_alive SET last_alive_wall = ?", (last_beat,))  # its last heartbeat
    wall.crashed = True  # the process dies: stop() cannot read the time, so it saves no final mark
    await clock.stop()  # only releases the handle the dead process would have dropped


async def _phase_four(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Any, wall: _Wall) -> Any:
    """Phase 4 alone, with the Ship's Archive off, its wall reads on ``wall`` (as in the BF-1033 tests)."""
    monkeypatch.setattr(
        "probos.startup.cognitive_services.time",
        SimpleNamespace(time=wall, perf_counter=time.perf_counter),
    )
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    return await init_cognitive_services(
        config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
        trust_network=object(), hebbian_router=object(), episodic_memory=None, intent_bus=object(),
        working_memory=object(), event_log=object(), workflow_cache=object(), qa_reports={},
        submit_intent_with_consensus_fn=lambda *args, **kwargs: None,
        register_designed_agent_fn=lambda *args, **kwargs: None,
        unregister_designed_agent_fn=lambda *args, **kwargs: None,
        create_designed_pool_fn=lambda *args, **kwargs: None,
        set_probationary_trust_fn=lambda *args, **kwargs: None,
        add_skill_to_agents_fn=lambda *args, **kwargs: None,
        create_pool_fn=lambda *args, **kwargs: None,
        vessel_clock=clock,
    )


async def _rendered_record(result: Any) -> str:
    """Finalize's warm-boot orientation for one crew member, from the fields Phase 4 gives the runtime."""
    crew = _CrewMember()
    runtime = SimpleNamespace(
        _orientation_service=OrientationService(config=SystemConfig()),
        registry=SimpleNamespace(all=lambda: [crew]),
        ontology=None,
        episodic_memory=None,
        trust_network=None,
        callsign_registry=None,
        _lifecycle_state=result.lifecycle_state,
        _previous_session=result.previous_session,
        _stasis_duration=result.stasis_duration,
        _stasis_interval=result.stasis_interval,
    )
    assert await _orient_crew_after_stasis(runtime=runtime) == 1
    return crew.orientation_text


async def _boot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, resume_wall: float) -> tuple[Any, str]:
    """Phase 4 at ``resume_wall`` on the ledger under tmp_path, then the record finalize renders from it."""
    wall = _Wall(resume_wall)
    clock = VesselClock(db_path=str(tmp_path / VESSEL_CLOCK_DB), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        text = await _rendered_record(result) if result.lifecycle_state == "stasis_recovery" else ""
    finally:
        await clock.stop()
    return result, text


async def test_after_a_clean_stop_the_record_and_the_post_read_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    final_mark = B0 + 5 * HOUR + 10.0
    await _clean_run(ledger, B0, final_mark)
    _record(tmp_path, B0 + 5 * HOUR)  # written at the start of that stop, before the clock's final mark
    resume = final_mark + HOUR
    result, text = await _boot(tmp_path, monkeypatch, resume)
    assert result.stasis_interval == StasisInterval(final_mark, resume, "heartbeat")
    assert result.stasis_interval.stop == "clean"
    assert (
        "  Duration: 1h 0m (3600 s)\n"
        f"  Shutdown: {_stamp(final_mark)} (the last moment the vessel was known to be running)\n"
        f"  Resume: {_stamp(resume)} (when the stasis ended, early in boot; Duration is Resume minus Shutdown)\n"
        "\n"
        "Your identity and memories are intact"
    ) in text
    assert "Stop:" not in text
    assert stasis_recovery_announcement(result.stasis_interval) == (
        "All hands: The ship has returned from stasis. Stasis duration: 1h 0m. "
        f"Stasis began: {_stamp(final_mark)}; ended: {_stamp(resume)}. "
        "All crew identities and memories are intact. Resume normal operations."
    )
    assert "BF-1041: the previous stop was clean" in caplog.text


async def test_a_hard_kill_after_a_newer_heartbeat_reads_unclean_and_bounds_the_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """The issue's case: the session record of the clean stop before the crashed run, and a newer heartbeat."""
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    await _clean_run(ledger, B0, B0 + HOUR)
    _record(tmp_path, B0 + HOUR - 5.0)  # the clean stop's record; the crashed run never rewrites it
    last_beat = B0 + 8 * HOUR
    await _killed_run(ledger, B0 + 2 * HOUR, last_beat)
    resume = last_beat + HOUR + 0.4
    result, text = await _boot(tmp_path, monkeypatch, resume)
    interval = result.stasis_interval
    assert interval == StasisInterval(last_beat, resume, "heartbeat")  # not from the stale record
    assert (interval.stop, interval.heartbeat_seconds) == ("unclean", 60.0)
    assert result.stasis_duration == pytest.approx(HOUR + 0.4)
    assert f"  Shutdown: {_stamp(last_beat)} (the last moment the vessel was known to be running)" in text
    assert "  Duration: 1h 0m (3600 s)\n" in text
    assert (
        "  Stop: unclean. The previous session did not complete its shutdown (a crash, a kill, a power loss, "
        "or a shutdown cut short). The vessel stopped after the last moment it was known to be running, "
        "within 60 s of it if its heartbeat kept time, so the true stasis is between about 3540 s and 3600 s. "
    ) in text
    assert "working-memory freeze may not have run" in text
    post = stasis_recovery_announcement(interval)
    assert f"Stasis began: {_stamp(last_beat)}; ended: {_stamp(resume)}. Stop: unclean. " in post
    assert "memories are intact" not in post and post.endswith("Resume normal operations.")
    assert any(
        record.levelno == logging.WARNING and "BF-1041: the previous stop was unclean" in record.getMessage()
        for record in caplog.records
    )


async def test_a_stop_cut_short_after_the_session_record_reads_unclean_from_the_record_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """shutdown() writes session_last.json first; a stop that ends before the clock's step (the 10 s
    bound, a kill) leaves the run marked running, and the stasis starts at the later record."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    last_beat = B0 + 2 * HOUR
    await _killed_run(ledger, B0, last_beat)
    stop_began = last_beat + 30.0
    _record(tmp_path, stop_began)
    resume = stop_began + 600.0
    result, text = await _boot(tmp_path, monkeypatch, resume)
    assert result.stasis_interval == StasisInterval(stop_began, resume, "session_record")
    assert result.stasis_interval.stop == "unclean"
    assert "  Duration: 10m 0s (600 s)\n" in text
    assert "so the true stasis is between about 540 s and 600 s." in text


async def test_a_first_boot_records_no_stasis_and_marks_this_run_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        result = await _phase_four(tmp_path, monkeypatch, clock, wall)
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
    finally:
        await clock.stop()
    assert result.lifecycle_state == "first_boot"
    assert result.stasis_interval is None and result.stasis_duration == 0.0
    assert stasis_stop_note(result.stasis_interval) == ""
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]


async def test_a_ledger_from_before_bf1041_reads_unrecorded_never_unclean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    caplog.set_level(logging.INFO, logger=_PHASE_FOUR_LOG)
    ledger = tmp_path / VESSEL_CLOCK_DB
    _legacy_ledger(ledger, B0 + HOUR)
    _record(tmp_path, B0 + HOUR - 3.0)
    result, text = await _boot(tmp_path, monkeypatch, B0 + 2 * HOUR)
    assert result.stasis_interval == StasisInterval(B0 + HOUR, B0 + 2 * HOUR, "heartbeat")
    assert result.stasis_interval.stop == "unrecorded"
    assert "Stop:" not in text and "(3600 s)" in text
    assert "BF-1041: the previous stop was unrecorded" in caplog.text
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]  # the table was added; this run stopped clean


async def test_a_heartbeat_leaves_the_run_running_and_only_a_completed_stop_marks_it_clean(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    try:
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
        wall.t = B0 + 60.0
        await clock._write_mark()  # what one heartbeat writes
        assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0 + 60.0,)]
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]
    finally:
        wall.t = B0 + 90.0
        await clock.stop()
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0 + 90.0,)]
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(1,)]
    wall.t = B0 + 150.0
    resumed = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        assert (await resumed.start()).stop == "clean"
        assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(0,)]  # the new run is running
    finally:
        await resumed.stop()


async def test_a_final_mark_whose_clean_stop_cannot_be_saved_saves_neither(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    _execute(ledger, "DROP TABLE vessel_run")  # the clean-stop write will fail
    wall.t = B0 + 90.0
    await clock.stop()  # logs the failed write and releases the handle
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]  # the final mark was not saved either


def test_shutdown_stops_the_vessel_clock_after_the_working_memory_freeze_and_before_the_pools() -> None:
    source = inspect.getsource(shutdown)
    assert source.count('steps("vessel clock stop"') == 1
    freeze = source.index('"AD-573: Froze working memory for %d agents"')
    clock_stop = source.index('steps("vessel clock stop"')
    pools = source.index('steps("pools stop and intent bus drain")')
    assert freeze < clock_stop < pools


@pytest.mark.parametrize(
    ("stop", "seconds", "period", "expected"),
    [
        pytest.param("clean", 20.0, 60.0, "", id="clean"),
        pytest.param("unrecorded", 20.0, 60.0, "", id="unrecorded"),
        pytest.param(
            "unclean", 20.0, 60.0,
            "within 60 s of it if its heartbeat kept time, so the true stasis is between about 0 s and 20 s.",
            id="unclean-shorter-than-one-period",
        ),
        pytest.param(
            "unclean", 700.0, 30.5,
            "within 31 s of it if its heartbeat kept time, so the true stasis is between about 669 s and 700 s.",
            id="unclean-period-not-sixty",
        ),
    ],
)
def test_the_stop_note_is_only_for_an_unclean_stop_and_bounds_the_true_stasis(
    stop: str, seconds: float, period: float, expected: str,
) -> None:
    interval = StasisInterval(B0, B0 + seconds, "heartbeat", stop=stop, heartbeat_seconds=period)
    note = stasis_stop_note(interval)
    if not expected:
        assert note == ""
        assert "All crew identities and memories are intact. " in stasis_recovery_announcement(interval)
    else:
        assert note.startswith("unclean. ") and expected in note
        assert f"Stop: {note} Resume normal operations." in stasis_recovery_announcement(interval)
    assert stasis_stop_note(None) == ""


@pytest.mark.parametrize("stop", ["clean", "unclean"])
def test_an_unclean_warm_boot_orientation_leaves_out_the_promise_that_the_memories_are_unchanged(stop: str) -> None:
    interval = StasisInterval(B0, B0 + 600.0, "heartbeat", stop=stop, heartbeat_seconds=60.0)
    ctx = OrientationContext(
        callsign="Troi", post="Counselor", department="Medical", lifecycle_state="stasis_recovery",
        stasis_duration_seconds=600.0, stasis_shutdown_utc=_stamp(B0), stasis_resume_utc=_stamp(B0 + 600.0),
        stasis_stop_note=stasis_stop_note(interval), episodic_memory_count=7, manifest=CognitiveArchitectureManifest(),
    )
    text = OrientationService(config=SystemConfig()).render_warm_boot_orientation(ctx)
    assert "You have 7 episodic memories from before stasis." in text
    if stop == "unclean":
        assert "Your identity is intact \u2014 you are still Troi, Counselor in Medical." in text
        assert "- Nothing processed during your stasis.\n" in text
        assert "memories are intact" not in text and "exactly as they were" not in text
    else:
        assert "Your identity and memories are intact \u2014 you are still Troi, Counselor in Medical." in text
        assert "- Nothing processed during your stasis \u2014 memories are exactly as they were.\n" in text


@pytest.mark.parametrize(
    ("held", "last_mark", "stopped_clean", "next_boot"),
    [
        pytest.param("UPDATE vessel_run", B0, 0, "unclean", id="cancelled-before-the-commit-starts"),
        pytest.param("COMMIT", B0 + 90.0, 1, "clean", id="cancelled-while-the-commit-runs"),
    ],
)
async def test_a_stop_cancelled_while_its_final_write_runs_saves_the_mark_and_the_flag_together_or_neither(
    tmp_path: Path, held: str, last_mark: float, stopped_clean: int, next_boot: str,
) -> None:
    """stop() writes the final mark and the clean flag in one commit. A cancellation that lands before the
    COMMIT is submitted rolls both back; one that lands after it is submitted, queued or running, does not
    stop it, and both are saved: aiosqlite runs each call in submission order on one worker thread, and the
    close stop() queues next runs after the COMMIT. The worker is held at the statement named by ``held``
    (before submission: the flag update; after it: the COMMIT, running) while the task is cancelled. The
    queued-not-started state differs from the running one only by its place in that FIFO queue."""
    ledger = tmp_path / VESSEL_CLOCK_DB
    wall = _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    await clock.start()
    reached = threading.Event()
    released = threading.Event()

    def hold(statement: str) -> None:  # called on the SQLite worker thread as each statement starts
        if statement.startswith(held) and not reached.is_set():
            reached.set()
            released.wait(15)

    await clock._db.set_trace_callback(hold)
    wall.t = B0 + 90.0
    stopping = asyncio.create_task(clock.stop())
    try:
        assert await asyncio.to_thread(reached.wait, 10), f"the worker never reached {held!r}"
        stopping.cancel()
        await asyncio.sleep(0)  # the cancellation reaches stop(), which releases its handle; the worker stays held
    finally:
        released.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(stopping, 10)
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_mark,)]
    assert _rows(ledger, "SELECT stopped_clean FROM vessel_run") == [(stopped_clean,)]
    wall.t = B0 + 600.0
    resumed = VesselClock(db_path=str(ledger), wall_fn=wall)
    try:
        assert (await resumed.start()).stop == next_boot
    finally:
        await resumed.stop()
```

### Section 10: `PROGRESS.md`

**P-1** (the entry directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1041 (2026-12-08), #2068 -- after an unclean stop the warm-boot stasis record says so and bounds its Duration.**
- **Cause.** Nothing recorded whether the run before a boot stopped cleanly. After a hard kill the session record still held the previous clean stop, and the vessel clock's interval started at the last heartbeat with source "heartbeat", as after a clean stop; the record read as authoritative with no word that the shutdown never ran. The clock's final mark also came before the working-memory freeze.
- **Change.** The vessel clock keeps one `vessel_run` row: `start()` sets it to running and only a `stop()` that saves its final mark sets it to stopped clean, in the same commit. `shutdown()` stops the clock after the working-memory freeze. The boot interval carries `stop` ("clean", "unclean", "unrecorded") and the heartbeat period. After an unclean stop the STASIS RECORD adds a `Stop:` line (the true stasis is between about Duration minus one period and Duration; the announcement, consolidation and freeze may not have run), the All Hands post carries the same text, and the warm-boot orientation leaves out its two sentences that the memories are unchanged. Phase 4 logs `BF-1041: the previous stop was ...`.
- **Unchanged.** The clean-stop record and post text, `session_last.json`, `_lifecycle_state`, `_stasis_duration`, the stasis rows of the ledger. A ledger from before this change reads "unrecorded".
- **Tests.** `tests/test_bf1041_unclean_stop.py`; a real start after a rollback in `tests/test_issue1419_failed_start_rollback.py`. Live check after the merge: one deliberate hard kill. Contract `prompts/bf-1041-unclean-stop-record.md`.
```

### Section 11: `DECISIONS.md`

**D-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1041 -- an unclean stop is a run that never saved the vessel clock's final mark (2026-12-08, #2068)

- **Signal.** One `vessel_run` row in `vessel_clock.db`: 0 from `start()`, 1 in the commit of the final mark of `stop()`. A ledger without the row reads "unrecorded", never unclean. Rejected: a marker in `session_last.json` (it is written at the start of a stop, and any record makes the next boot a stasis recovery, BF-882); a column on `vessel_alive` (an ALTER on every existing ledger); deriving it from the marks (a clean stop and a kill both start the interval at a clock mark); the AD-820 marker (never set at boot; "partial" refuses the next boot).
- **Where the clock stops.** After the working-memory freeze, so a stop that ends before the freeze reads unclean. The live log (2026-09-21 to 2026-12-01) holds 22 stop records; 10 end before the freeze (8 in shutdown Phase 2, 2 in Phase 1).
- **Bound.** The last mark precedes the stop, so Duration over-states the stasis by up to one heartbeat period: the record says "between about N - period s and N s".
- **Wording.** Only what holds for every unclean stop: the announcement, consolidation and freeze may not have run, and the working memory restored comes from the last shutdown that saved it. The header stays AUTHORITATIVE: the record states its own bound.
- **Orientation.** After an unclean stop the identity sentence reads "Your identity is intact" and the architecture reminder's line ends "Nothing processed during your stasis.": the Stop line says the working memory restored may be older than the previous session, and the same prompt must not promise that the memories are as they were. A clean or unrecorded stop keeps both sentences. The cold-start manifest's sentence about memories while offline is rendered only for a cold start and is unchanged.
- **Cancelled stop.** The final mark and the clean flag share one commit. A cancellation that lands before the COMMIT is submitted rolls both back (the next boot reads unclean); one that lands after it is submitted, queued or running, does not stop it (the connection's one worker thread runs it before the close queued after it), and both are saved (the next boot reads clean).
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | V-5: delete the `vessel_run` upsert in `start()` | T6 (no row), T4 |
| M2 | V-8: delete `if clean:` (every mark sets stopped clean) | T6 (the heartbeat leaves 1) |
| M3 | V-6: `self._write_mark()` without `clean=True` | T1 (reads unclean: a Stop line), T6 |
| M4 | V-7: `stop_row[0] == 1` becomes `stop_row[0] == 0` | T1, T2 |
| M5 | V-7: no row returns False instead of None | T5 |
| M6 | V-4: `"clean" if loaded_clean else "unclean"` with the two words swapped | T1, T2 |
| M7 | V-4: the interval built without `stop=` | T2, T3 |
| M8 | V-4: the interval built without `heartbeat_seconds=` | T2 ("within 60 s") |
| M9 | V-8: a commit after the `vessel_alive` update, before the `vessel_run` update | T7, T11 `cancelled-before-the-commit-starts` |
| M10 | S-1 and S-2 reverted (the clock step back before the freeze) | T8 |
| M11 | O-2: `interval.stop != "unclean"` becomes `interval.stop == "clean"` | T5, T9 `unrecorded` |
| M12 | O-2: `max(0, ...)` dropped | T9 `unclean-shorter-than-one-period` |
| M13 | O-2: `math.ceil` becomes `int` | T9 `unclean-period-not-sixty` |
| M14 | O-2: `ending` is always the intact sentence | T2, T9 |
| M15 | O-5: the Stop append removed | T2, T3 |
| M16 | O-4: the context built without `stasis_stop_note=` | T2 |
| M17 | F-2: finalize passes no Stop text | T2 |
| M18 | C-1: the unclean warning branch removed | T2 (caplog) |
| M19 | C-1: the else line removed | T1, T5 (caplog) |
| M20 | O-6: the condition `ctx.stasis_stop_note` replaced by `False` | T10 `unclean` |
| M21 | O-6: the condition replaced by `True` | T10 `clean`, T1 |
| M22 | O-7: the condition `ctx.stasis_stop_note` replaced by `False` | T10 `unclean` |
| M23 | O-7: the condition replaced by `True` | T10 `clean` |
| M24 | V-8: the `vessel_run` update moved after the commit and given its own commit | T7, T11 `cancelled-while-the-commit-runs` |

## 8. What This Does NOT Change

- `session_last.json`: its writers (`shutdown.py:1062-1083`, `__main__.py:755-771`, `:1030`), BF-137's refresh, BF-882's never-create, and the soft-reset tier that keeps it.
- The 10 s bound on `runtime.stop()` and the `os._exit` after it.
- Why stops end before the working-memory freeze. That is a separate defect to file.
- The AD-820 marker and its boot check.
- The ledger's `stasis_interval` and `vessel_alive` rows, the heartbeat period, `to_active` and the BF-1018 boot line.
- `_lifecycle_state`, `_stasis_duration`, `CognitiveServicesResult`, the runtime attributes, `_build_hxi_system_scalars`, the proactive context.
- The HXI, the content firewall and the drift check.
- The clean-stop STASIS RECORD and All Hands text (byte for byte), and the record's header.
- The warm-boot orientation for a clean or unrecorded stop (byte for byte), the cold-start orientation with its manifest sentence about memories while offline (`orientation.py:337`), and the proactive orientation texts.
- The orientation `AgentOnboardingService.wire_agent` sets for a crew agent wired after boot (`agent_onboarding.py:349-381`: a pool recycle or a crew member added later). It is built with no measured stasis values (`agent_onboarding.py:355-369`). When it renders the warm-boot text (`agent_onboarding.py:377-380`: the agent's birth certificate has a callsign), that text's promises that the memories are unchanged are false after every recycle, clean boot or not, because the replacement starts with an empty working memory (`cognitive_agent.py:1470`) and no restore runs after boot (`finalize.py:6739-6773`). Recorded for the wave's follow-up (review round 2, R2-1).
- Registry counts at the base: `declarations=28, store modules=75, undeclared=47, baselined=47`, delta 0 each. The new table sits in a store module that is already declared.
- Architecture counts: `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`, delta 0 each. `VesselClock` keeps 14 direct methods. One module function is added in `orientation.py`. No connection or task is added.

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `bb06f9ad`; every `.py` parses.
2. The focused check (section 5) passes; T1-T11, E1 and E2 pass.
3. M1-M24 are each killed by the test named in section 7.
4. One broad gate with a receipt (the orchestrator's).
5. After the merge, the live check in section 12 holds.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. `vessel_run.stopped_clean` is written 0 only by `start()`, in the commit of its first mark. It is written 1 only through `_write_mark(clean=True)`, which only `stop()` calls, in the commit of the final mark.
2. A ledger with no `vessel_run` row gives `stop == "unrecorded"`, and nothing renders a Stop text for it.
3. In `shutdown()` the clock step sits after the AD-573 freeze and before the pools step. No step between its old and new places reads `runtime.vessel_clock`.
4. For a clean or unrecorded stop, the rendered STASIS RECORD and the All Hands post are byte-identical to the base.
5. The Stop bound is `max(0, N - ceil(period))` to `N`. N is the record's whole-second Duration; the period is the interval's `heartbeat_seconds`.
6. `StasisInterval` equality, `_lifecycle_state`, `_stasis_duration`, the stasis rows and the BF-1018 boot line are unchanged.
7. No new connection, task or `VesselClock` method.
8. After an unclean stop the warm-boot orientation holds neither "Your identity and memories are intact" nor "exactly as they were"; for a clean or unrecorded stop it is byte-identical to the base, with both sentences.
9. A cancellation of `stop()` before its final COMMIT is submitted leaves the previous mark and flag 0 (the next boot reads unclean); one that lands after the COMMIT is submitted, queued or running, leaves the final mark and flag 1 (the next boot reads clean). The two values are never split.

PR body (the orchestrator ends #2068 by hand after the live check):
```
BF-1041: the vessel clock records whether the run before a boot stopped cleanly (one vessel_run row: running at start, stopped clean in the final mark's commit), shutdown() stops the clock after the working-memory freeze, and after an unclean stop the warm-boot STASIS RECORD and the All Hands post say so, with the true stasis between about Duration minus one heartbeat period and Duration. The clean-stop text is unchanged; a ledger from before this change reads unrecorded.

Refs #2068
```

Tracking: `PROGRESS.md` (P-1), `DECISIONS.md` (D-1), the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-07, base `bb06f9ad`)

- `src/probos/substrate/vessel_clock.py`:
  - imports `:34` (`dataclass` only); `DEFAULT_HEARTBEAT_SECONDS` `:45`; `_SCHEMA` 48-62 (`vessel_alive` 58-61).
  - `StasisInterval` 73-87; heartbeat validation 105-106, `_heartbeat_seconds` `:113`.
  - `start()` 166-226: `_load` `:189`, interval `:201`, `vessel_alive` upsert and commit 213-218, heartbeat task 219-221.
  - `stop()` 228-242: `_write_mark()` `:239`, released in `finally` 240-242.
  - `_load` 244-254; `_heartbeat_loop` 266-269 (`_write_mark()` `:269`); `_write_mark` 271-296.
  - 14 direct methods.
- `src/probos/startup/shutdown.py`:
  - `_RollbackSteps` 645-702: a normal stop is `nullcontext`, 700-701.
  - session record 1062-1083 (`shutdown_time_utc` `:1078`, BF-882 1064-1073); `ProbOS shutting down...` `:1106`; Entering Stasis 1113-1131; consolidation 1267-1350; AD-820 1487-1539.
  - clock step 2052-2059; AD-573 freeze 2130-2149 (`save_all` `:2146`, log `:2147`); pools step `:2154`.
- `src/probos/__main__.py`: CLI path record 755-771, bound `:777`, `os._exit` `:785`; server path record `:1030`, bound `:1063`, `os._exit` `:1083`; soft reset keeps the record `:2800`; tier 2 removes `session_last.json` and `vessel_clock.db` 2808-2810.
- `src/probos/startup/cognitive_services.py`: detection 628-646; clock 648-680 (BF-1018 line `:659`).
- `src/probos/cognitive/orientation.py`:
  - `math` `:16`; context fields 49-53; `stasis_record_fields` 154-165; announcement 172-182.
  - `build_orientation` 192-205 (`crew_count` `:200`); context built 262-277.
  - render 452-485: header `:464` holds a non-ASCII dash outside every SEARCH; the identity line `:478` and the architecture reminder line `:501` hold one each and are the SEARCH of O-6 and O-7; Resume 471-475; `extend` `:476`.
- `src/probos/startup/finalize.py`: import `:4410`; fields `:4422`; `build_orientation` call 4438-4447 (`episodic_memory_count=_ep_count` `:4444`); post 6706-6710; WM restore 6739-6776 (`load_all` `:6745`).
- `src/probos/runtime.py`: `_stasis_interval` `:636`, `:1608`, `:3121`; HXI `:2438`; clock built `:3079`.
- `src/probos/substrate/storage_declarations.py`: 15-40 (retention note 27-34).
- `src/probos/storage/sqlite_factory.py:37`: `aiosqlite.connect` with sqlite3's default implicit transactions.
- `src/probos/cognitive/working_memory_store.py`: `save_all` `:76`, `load_all` `:108`.
- `src/probos/shutdown_integrity.py`: 13-28, `:42`, `:127`, `:159`.
- `scripts/check_architecture_principles.py`: limits 187-188 (500 lines, 15 methods); count 560-569.
- Tests read:
  - `tests/test_bf1018_vessel_clock.py:24-221` (stub `:205`, set `:209`).
  - `tests/test_bf1033_stasis_record_one_instant.py:1-200`.
  - `tests/test_issue1419_failed_start_rollback.py`: 1167-1251 (step tuples used as sets, `:1441`); 2609-2646.
  - `tests/test_ad654d_internal_emitters.py:350-361`.
- Live log: `%LOCALAPPDATA%\ProbOS\data\logs\probos.log.1:18686-18705`, `:30016-30038`, `:35836-35857`, `:38106-38121`. In each, the stop ends after `AD-1286: ElasticTeamStore stopped`, with no `AD-573: Froze working memory`.

## 11. Absence Verified (2026-12-07)

- **A1. CLAIM:** only `vessel_clock.py` writes `vessel_alive`, and no table named `vessel_run` or column `stopped_clean` exists.
  - RUN: ripgrep `vessel_alive|vessel_run\b|stopped_clean` over `src`, `tests`, `docs`, `scripts`.
  - FOUND: `vessel_alive` only at vessel_clock.py:58, 214, 252, 284 and storage_declarations.py:29 (`src`), and at test_bf1018 (`tests`); `vessel_run` and `stopped_clean` nowhere.
  - HOLDS: yes. The name `vessel_stop` was avoided: it is an admission seam (admission/taxonomy.py:105).
- **A2. CLAIM:** working memory is saved only at shutdown.
  - RUN: ripgrep `working_memory_store\.(save|save_all)\(` over `src/probos`.
  - FOUND: shutdown.py:2146.
  - HOLDS: yes.
- **A3. CLAIM:** only test_bf1018 replaces `_write_mark`.
  - RUN: ripgrep `_write_mark` over `src`, `tests`.
  - FOUND: vessel_clock.py:239, 269, 271; test_bf1018:209 (the other hits are `_write_marker`).
  - HOLDS: yes. T-1 updates that stub.
- **A4. CLAIM:** no test clock returns something other than a `StasisInterval` from `start()`.
  - RUN: ripgrep `previous_shutdown_wall|vessel_clock=` over `tests`.
  - FOUND: real clocks in test_bf1018; test_bf1033:51, which raises.
  - HOLDS: yes.
- **A5. CLAIM:** no test asserts the post's intact sentence.
  - RUN: ripgrep `memories are intact` over `src`, `tests`, `ui/src`.
  - FOUND: orientation.py:180 and :478 only.
  - HOLDS: yes.
- **A6. CLAIM:** no test orders the clock step by position.
  - RUN: ripgrep `vessel clock stop` over `tests`.
  - FOUND: test_issue1419:1205, a tuple compared as a set (`:1441`) and used by parametrize.
  - HOLDS: yes.
- **A7. CLAIM:** `shutdown()` reads `runtime.vessel_clock` only at the clock step.
  - RUN: ripgrep `vessel_clock` over `src/probos`.
  - FOUND: shutdown.py:2055-2059 only, in that file.
  - HOLDS: yes.
- **A8. CLAIM:** every stasis boot is `"stasis_recovery"`.
  - RUN: ripgrep `"stasis_recovery"` over `src/probos`.
  - FOUND: cognitive_services.py:641, 657, 676; finalize.py:4440, 6706, 6739, 6795, 6812; runtime.py:2438; dreaming.py:265.
  - HOLDS: yes. Unchanged.
- **A9. CLAIM:** no other code renders the stasis to a crew member.
  - RUN: ripgrep `[Ss]tasis (record|duration|recovery)|STASIS` over `src/probos` outside `startup`.
  - FOUND: orientation.py only (plus comments in emergent_detector.py).
  - HOLDS: yes.
- **A10. CLAIM:** nothing writes the AD-820 marker at boot.
  - RUN: ripgrep `shutdown_status|STATUS_FILENAME|check_previous_shutdown` over `src/probos`.
  - FOUND: shutdown_integrity.py writers (:147, :179); shutdown.py:1492-1533; __main__.py:828-832 (a read), :2499 (reset).
  - HOLDS: yes.

## 12. Check again at build time

- **Anchors.** Each SEARCH occurs once in its file at the build base: `vessel_clock.py` 34-35, 58-62, 77-87, 183-201, 215-218, 238-240, 244-254, 271-286; `shutdown.py` 2052-2061 and 2148-2151; `cognitive_services.py:658-659`; `orientation.py` 52-53, 172-182, 200-201, 276-277, 474-476, 478 and 501; `finalize.py:4410`, 4444-4445; `storage_declarations.py` 29-30; test_bf1018:205; test_issue1419:2642.
- **Order.** No new step has entered `shutdown()` between the AD-573 freeze and the pools step that reads `runtime.vessel_clock`.
- **Tracker anchors.** P-1 anchors on the title line of `PROGRESS.md` and D-1 on the ASCII part of the Era V heading of `DECISIONS.md`, each occurring once. Each new entry goes directly under its title or heading.
- **Live check (the Captain, after the merge):**
  1. Restart normally. `probos.log` has `BF-1041: the previous stop was unrecorded`: the first boot on a ledger from before the change.
  2. Let the vessel run at least three minutes (three heartbeats). Kill the process hard: in PowerShell, `Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object CommandLine -match 'probos'`, then `Stop-Process -Id <pid> -Force`. Do not use Ctrl+C or the HXI.
  3. Before restarting, read the three stores:
     - `probos.log`: no `ProbOS shutting down...` after the kill.
     - `session_last.json`: `shutdown_time_utc` is the stop before the run that was killed.
     - `vessel_clock.db`: `SELECT last_alive_wall FROM vessel_alive` is within 60 s before the kill, and `SELECT stopped_clean FROM vessel_run` is `0`. Read it with `d:/ProbOS/.venv/Scripts/python.exe -c "import sqlite3; ..."`.
  4. Restart and check the boot:
     - `probos.log` shows `BF-1018: vessel-active clock recorded a stasis of X`, then the warning `BF-1041: the previous stop was unclean: ...`.
     - The last `stasis_interval` row has `start_wall` equal to the `last_alive_wall` from step 3 and `source` `heartbeat`.
     - `vessel_run` reads `0` (this run is running).
  5. A crew member quoting the STASIS RECORD gives Duration `(N s)`, Shutdown equal to the stamp of that `last_alive_wall`, Resume, and `Stop: unclean`, with the true stasis between about N-60 s and N s. The All Hands "Stasis Recovery" post contains `Stop: unclean.`
  6. Stop normally and restart. `BF-1041: the previous stop was clean` is expected only if the stop reached the freeze (the log shows `AD-573: Froze working memory`). If the stop ended before the freeze, as 10 of 22 logged stops did, `unclean` is the true reading; report it against the separate defect (stops cut short before the working-memory freeze).

## 13. Prior Art and Blind Spots

- **Internal prior work, absorbed.**
  - BF-1018 (`prompts/bf-1018-vessel-active-clock.md`): the heartbeat and final mark this flag rides on.
  - BF-1033 (`prompts/bf-1033-stasis-record-one-resume-instant.md`, its `DECISIONS.md` note "For BF-1041"): `source == "heartbeat"` is not a clean flag; the interval path is reused.
  - AD-820 (`shutdown_integrity.py`): an atomic clean or partial marker. Rejected as the carrier (D-1).
  - BF-135, BF-137, BF-141 and BF-882: the session record's timing, kept.
- **External prior art, absorbed.** Windows logs event 6006 at a clean shutdown and event 6008 on the next boot after one that was not. Its KB notes that a shutdown the logging service was not told about is reported as unexpected. This is the same choice made here: a stop that does not reach the step that records "clean" reads unclean. Sources: https://learn.microsoft.com/en-us/archive/blogs/yongrhee/how-to-troubleshoot-an-event-id-6008-the-previous-system-shutdown-at-time-on-date-was-unexpected, https://docs.rackspace.com/docs/troubleshoot-windows-server-shutdowns, https://support.microsoft.com/en-US/servicing/servers/hotfix/2018/04/event-id-6008-is-unexpectedly-logged-to-the-system-event-log-after-you-shut-down-and-restart-your-co. `docs/research/reference-projects.md`: not consulted (a BF on ProbOS boot plumbing).
- **Blind spot: stops cut short.** 10 of the 22 logged stops end before the working-memory freeze (8 in shutdown Phase 2, 2 in Phase 1; counted from the retained log, 2026-12-08). Under this change they read unclean, which is true. Their cause is a separate defect: a second shutdown request ends the process with `os._exit` while the first stop runs (3 of the 10), and the other 7 end after `AD-1286: ElasticTeamStore stopped` with no log line saying why.
- **Blind spot: the bound's direction.** The issue had it reversed. The true stasis is shorter than Duration.
- **Blind spot: the clock's place in shutdown.** Its final mark preceded the freeze. It moves after the freeze.
- **Residual: a start that fails before Phase 4.** The clock never starts, so `vessel_run` keeps what the run before it left. After a kill followed by such a failed start, the next boot reads unclean.
- **Residual: a normal stop whose step raises.** A step between the clock's old and new places can raise in a normal stop. The clock is then not stopped; the run reads unclean, and the heartbeat runs until the process exits.
- **Considered, deferred.**
  - Showing the stop in the HXI (out of scope).
  - Storing the previous run's heartbeat period in `vessel_run`: the runtime builds every clock with the default.
