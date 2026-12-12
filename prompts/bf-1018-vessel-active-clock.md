# BF-1018 (#1927): stasis no longer ages crew memory: a vessel-active clock, with activation decay, both Step 12 age tiers and access-log retention measured on it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (re-verified at `374c7d61`; what changed is in section 19)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07 (re-verified at `c2174fbd`; section 19)
**Revised by:** the orchestrator (Copilot, Claude Sonnet 5.5), 2026-12-07 (repairs after review rounds 1, 2 and 3, after the first broad gate and after review round 5, on the Architect's decisions of consults `r1bf1018`, `r2bf1018`, `brakebf1018`, `gate1bf1018` and `consult-r5`, recorded on #1927; section 19)
**Status:** ready to build. **Owning issue:** #1927 (BF-1018). The PR refers to it with `Refs #1927` and does not close it: the issue's live check runs after the Captain restarts the vessel, and the restore is the Captain's decision (section 12).
**Base:** main `c2174fbdecbd8b8ea26d27e841c71ba76d34af4c` (2026-12-07). Drafted at `38e5de63` (2026-11-29), revised at `374c7d61` (2026-12-02); every cite was re-verified at `c2174fbd` (section 16, which gives the moved line numbers; section 1 keeps its `374c7d61` evidence). The orchestrator re-verifies every SEARCH at the real base before the Builder starts.
**Queue:** after batch B4a and slice C3 of #1905, ahead of AD-1394 (#1974) and AD-1393 S1 (#1973). Start line 2026-12-08 (#1927, comment 7269761348); on the critical path of AD-1378 (#1935).
**Number:** BF-1018. No other number. AD-628i (#1928) is the next contract, built on this one's merge.
**Dependencies:** none.
**Estimated tests:** 19 collected (16 functions) in one new file; one helper changed in `tests/test_ad567d_dream_provenance.py`; one census row added in `tests/test_issue1419_failed_start_rollback.py` (2 more collected cases there); one System row added in `tests/fixtures/ad1346_store_census.py` and two counts raised in `tests/test_ad1346_admission_store_census.py` (no new case); two tests in `tests/test_ad598_importance_scoring.py` set the clock of a tracker built without `__init__` (no new case); none removed.
**Line endings:** every touched file is `i/lf w/crlf`; match after normalising. All new text is ASCII. The only exception is P-T2, whose SEARCH and REPLACE carry the em dash of `## Era V — Civilization`.
**Scope:**
- Two slices: S1, the clock; S2, memory measured on it.
- Three Builder phases.
- One review round and one gate.
- No config change: `config/system.yaml` is untouched and no settings field is added.

## 1. Problem

| Item | Evidence (main `374c7d61`) | Defect |
|---|---|---|
| Activation decay is wall-clock | `cognitive/activation_tracker.py:137-141` and `:166-174`: `now = time.time()`, `age = now - t_access` | A stasis counts as time the memory went unused |
| Both Step 12 age tiers are wall-clock | `cognitive/dreaming.py:1670` `_standard_cutoff = time.time() - (self.config.prune_min_age_hours * 3600)`; `:1706`, the aggressive tier, the same way; both feed `get_episode_ids_older_than` (`episodic.py:3347-3361`, `$lt`) | After a 3 d 20 h stasis, 1,505 pre-stasis episodes were archived in 7 h (488 in the first pass); 1,027 after the previous restart (#1927) |
| Access-log retention is wall-clock | `activation_tracker.py:295` | A long stasis deletes access rows early, which lowers activation further |
| Stasis duration is inflated after a crash | `startup/cognitive_services.py:625` `stasis_duration = time.time() - previous_session["shutdown_time_utc"]`; `__main__.py:754-756` "session_last.json stays stale -> inflated stasis" | A crash leaves the previous clean record, so the computed stasis includes time the vessel was running |
| Working-memory restore is wall-clock | `startup/finalize.py:6686-6708` (AD-573; runs on `stasis_recovery` only) calls `AgentWorkingMemory.from_dict(state, stale_threshold_seconds=stale_hours * 3600)`; `cognitive/agent_working_memory.py:1005`, `:1010`, `:1028`, `:1062`: `age = now - ...timestamp` for entries, conclusions and named buffers | After a stop longer than `working_memory.stale_threshold_hours` (24, `config_models/cognition.py:287`) every restored entry is dropped, and the next freeze persists the loss. With the default configuration it is the age-based removal that every boot after a long stop reaches. Two other readers of working-memory age still read wall time and are not changed here (section 13): the 30 minute window of `get_active_conclusions`, and, only with `working_memory.cognition_enabled` (default false), the AD-670 metabolism decay |
| Nothing knows about stasis | Absence check A3 | The runtime holds `_stasis_duration` (`runtime.py:3096`); no memory consumer reads it |

## 2. Solution

- **S1, the clock.** New module `src/probos/substrate/vessel_clock.py`.
  - It records each stasis once, in an append-only ledger (`vessel_clock.db`, through the `ConnectionFactory`), and maps wall time to vessel-active time.
  - A stasis starts at the later of the clock's own last-alive mark and the session record's shutdown time. The mark is written by a heartbeat every 60 s and finally by `stop()`.
  - That one rule covers several stases in a row (one row each) and a crash that left a stale session record (the heartbeat bounds it).
  - Each row also keeps both marks the start was chosen from (`heartbeat_wall`, `session_shutdown_wall`), so the #1927 restart series reads a stop from the row alone (section 12).
  - The runtime owns the instance (`runtime.vessel_clock`); Phase 4 starts it once the session record has been read; shutdown stops it and drops the runtime's reference.
  - Declared in a new `src/probos/substrate/storage_declarations.py`.
- **S2, memory on the clock.**
  - `ActivationTracker` takes the clock (`clock=`). Activation (both formulas) converts every access time and `now` before computing an age.
  - A new `age_cutoff(seconds)` gives Step 12 its two wall-clock cutoffs, now measured in active age.
  - `cleanup_old_accesses` uses the same cutoff.
  - The wall-time source stays the tracker module's own `time.time()`, which `tests/test_ad1340_s2b_restore.py:644` monkeypatches.
  - Phase 4 takes the stasis duration from the clock, so the orientation reports the true stasis after a crash.
  - AD-573's working-memory restore measures entry age on the clock: `AgentWorkingMemory.from_dict` takes `clock=` (default `None`: wall time, as today) and `finalize.py` passes `runtime.vessel_clock`. Only the restore's keep or drop test reads it: the conclusion window and the metabolism decay stay on wall time (section 13).
  - Reset tier 2 deletes the ledger.
- **No migration.** Every stored time stays wall-clock: episodes, the access log, display, audit and logs. With an empty ledger every conversion returns the wall time it was given, which is why existing tests are unchanged.

Heavier designs rejected:
- (a) Subtracting stasis intervals inside each consumer: the same arithmetic with no owner. AD-628i, BF-1019 (#1930) and AD-1378 need it too.
- (b) Shifting stored access and creation times at resume: rewrites the access log (6.8 M rows, `storage_declarations.py:31-33`) and every episode's metadata on each boot, has to be idempotent across a crash in the middle of the shift, and makes stored times wrong for display and audit.
- An interim post-resume guard: the clock removes the cause (question 3 of the answer); a guard would only hide it.
- Detecting host suspend (the process sleeps with the machine) from a heartbeat gap: a gap cannot be told apart from an event-loop stall. It is recorded as a blind spot.

## 3. The clock contract (public API; AD-628i and BF-1019 build on it)

AD-1378 S2's lesson service merged without the clock. It reads only `runtime._stasis_duration`, as a "this boot followed a stasis" flag (`finalize.py:482`; `skills/violin/lesson.py:768-771`, `stasis_s > 0`). This change leaves the legacy session-record detector's classification and value as they were, and Phase 4 replaces the value with the clock's boot stasis only when the detector selected `stasis_recovery` and the clock recorded an interval. It does not guarantee a positive value. A record whose shutdown time is ahead of the wall clock keeps its negative duration (the later mark wins, so the clock records no interval). A record whose time is not finite keeps an infinite or `nan` duration unless the clock records an interval at this boot, whose duration then replaces it. The record is dropped, so that needs a finite heartbeat mark, and no interval is recorded when its start, the later of that mark and the end of the last recorded stasis, is at or after the boot time. The ledger can also record a stop the detector does not report, from the clock's own heartbeat mark: when the record cannot be read (the file is absent, not JSON, not a JSON object, has no `shutdown_time_utc`, or holds a value that is not a number; a JSON boolean counts as 1 or 0) the lifecycle stays `first_boot` and `_stasis_duration` stays 0.0, as before, and the recorded stasis only excludes memory ages.

**Module:** `probos.substrate.vessel_clock`, Substrate layer. It imports only the standard library and, lazily, `probos.storage.sqlite_factory.default_factory`.

**Injection:**
- Take a `VesselClock` in your constructor.
- The runtime's one instance is `runtime.vessel_clock`. Phase 4 starts it once the session record is read, before Phase 5 starts dreaming (`runtime.py:3282`). Shutdown stops it and drops the runtime's reference, as it does for every component (`shutdown.py:974-975`).
- Never construct a second persistent clock on the vessel's `data_dir`.
- After `stop()` the conversions keep working on the intervals in memory, for a consumer that holds the clock.

| Member | Returns | Contract |
|---|---|---|
| `to_active(wall_ts)` | `float` | `wall_ts` minus all recorded stasis before it. Non-decreasing; flat inside a stasis; identity on an empty ledger |
| `from_active(active_ts)` | `float` | The earliest wall time whose active time is `active_ts` |
| `active_now()` | `float` | Active time now. **Persist this** (not wall time) to measure a due time or an interval across restarts |
| `active_elapsed(since_wall, now_wall=None)` | `float` | Active seconds between two wall times, never negative |
| `wall_cutoff(active_seconds, now_wall=None)` | `float` | `t < c` holds exactly when `t` is more than `active_seconds` of active time old. Equals `now - s` on an empty ledger |
| `intervals()` | `tuple[StasisInterval, ...]` | Oldest first. `StasisInterval(start_wall, end_wall, source)` with `.seconds`; `source` is `"heartbeat"` or `"session_record"` |
| `boot_stasis` | `StasisInterval \| None` | What this boot recorded |
| `start(previous_shutdown_wall=)` / `stop()` | | Lifecycle owner only |

**Persisted state:**
- `stasis_interval` rows (append-only; no `DELETE` in the module): `id`, `start_wall`, `end_wall`, `source`, `heartbeat_wall` and `session_shutdown_wall` (the two marks the start was chosen from; NULL when absent), `recorded_at`.
- One `vessel_alive` row (`last_alive_wall`), updated in place.
- The #1927 pre-registration (comment 7252913898, sections 2 and 8) reads these table and column names and the boot log line `BF-1018: vessel-active clock recorded a stasis of`. Do not rename them. The line is logged only when the session record also reports a stasis (`stasis_recovery`) and the clock recorded an interval; a boot whose record cannot be read (the file is absent, not JSON, not a JSON object, has no `shutdown_time_utc`, or holds a value that is not a number; a JSON boolean counts as 1 or 0) writes the row, if the clock recorded one, without it.

**Not counted as stasis:**
- host suspend while the process lives.

**Recorded as stasis:**
- every stop, including a restart of a few minutes;
- the running time between the last persisted heartbeat and a crash: at most one heartbeat period (60 s) while marks are being written, longer after an event-loop stall, and back to the last good mark if writes were failing (`_mark_failing`). Memory then ages less than wall time, never more.

## 4. Operation order and commits

Stage explicit paths only; never `git add -A`. Before each commit run `git diff --cached --stat` and stop on any unexpected file. Every commit body ends with `Refs #1927.`

The orchestrator writes every commit message; the subjects below are suggestions and, by rule, carry no `AD-` or `BF-` token (the issue number goes in the body).

1. **The orchestrator commits this contract.**
   - Subject: `Build prompt for the vessel-active clock (#1927)`.
   - Path: `prompts/bf-1018-vessel-active-clock.md`.
2. **The Builder runs Phases 1-3 (section 9).** It stages the paths below and stops without committing.
3. **The orchestrator runs one Diff Reviewer round** (section 11).
4. **Commits:**
   - **Code.** Subject: `Memory ages on a vessel-active clock, so a stasis no longer archives pre-stasis episodes`. Paths (17):
     - `src/probos/substrate/vessel_clock.py`
     - `src/probos/substrate/storage_declarations.py`
     - `src/probos/storage/registry.py`
     - `src/probos/cognitive/activation_tracker.py`
     - `src/probos/cognitive/dreaming.py`
     - `src/probos/cognitive/agent_working_memory.py`
     - `src/probos/startup/cognitive_services.py`
     - `src/probos/startup/finalize.py`
     - `src/probos/runtime.py`
     - `src/probos/startup/shutdown.py`
     - `src/probos/__main__.py`
     - `tests/test_bf1018_vessel_clock.py`
     - `tests/test_ad567d_dream_provenance.py`
     - `tests/test_ad598_importance_scoring.py`
     - `tests/test_issue1419_failed_start_rollback.py`
     - `tests/fixtures/ad1346_store_census.py`
     - `tests/test_ad1346_admission_store_census.py`
   - **Trackers.** Subject: `Trackers: the vessel-active clock (#1927)`. Paths:
     - `PROGRESS.md`
     - `DECISIONS.md`
     - `docs/development/ad-ledger-snapshot.json`
     - `docs/development/open-ads-report.md`
5. **The main session gates** (section 10), then opens the PR (section 12).

Tracker and commit text must not contain the substrings fix, clos or resolv (note that "prefix" and "disclose" contain them). It must not contain any status word `scripts/gen_ad_ledger.py:127-131` matches, in any letter case: RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN.

## 5. Builder: may and may not

- **May:**
  - apply the P-items;
  - create the three CREATE files;
  - run the focused command (section 8), the Phase 1 subset, the mutation campaign, `check_store_registry.py --check`, `check_architecture_principles.py --check`, `gen_ad_ledger.py` (then with `--check`), `git diff --check` and `git diff --stat`;
  - remove an import, variable or function that this change made unused, and only that (AD-1359).
- **May not:**
  - edit `config/system.yaml`, or any file not named in section 4;
  - add a settings field;
  - read or write `%LOCALAPPDATA%\ProbOS\data`;
  - run the broad gate or the full suite;
  - commit or push;
  - add an AD or BF number;
  - edit `agentic_dispatch.py`, `proactive.py`, `cognitive_agent.py` or `skills/violin/*`;
  - remove dead code this change did not create (name it in the report instead).
- **Report** (AD-1359): one line for each reading you took where this contract left a detail implicit and no design choice was involved (the reading and the one you rejected), and one line for each piece of dead code you noticed and left. A gap that needs a design choice is a hard stop, not a reading.
- **Hard stops (report to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a CREATE file whose line count differs from section 9 after you have diffed it against the block;
  - a focused test red outside `tests/test_bf1018_vessel_clock.py` (paste the output), or red inside it after one honest attempt to make the code match the contract (never edit a test to pass);
  - `check_store_registry.py --check` or `check_architecture_principles.py --check` not green (any new `srp-size`, `db-connect`, `unowned-task` or `layer-import` row, or an undeclared store);
  - `ActivationTracker` with more than 15 direct methods;
  - any focused file taking over 5 minutes or hanging (that means a leaked aiosqlite worker);
  - a mutant that survives after you have checked that its anchor reaches the behaviour;
  - `gen_ad_ledger.py --check` failing.

## 6. Implementation

### Section 1 (S1): the clock

CREATE: `src/probos/substrate/vessel_clock.py`

```python
"""BF-1018 (#1927): the vessel-active clock, elapsed time that leaves out stasis.

Wall-clock time keeps running while the vessel is stopped. Memory decay and the
dream Step 12 age tiers (AD-567d, AD-593) measured it, so every stasis read as
time the crew left their memories unused, and the first dream cycles after a
long stop archived pre-stasis episodes in a burst. This clock records each
stasis once and maps a wall timestamp to vessel-active time::

    to_active(t) = t - (recorded stasis before t)

Stored timestamps stay wall-clock everywhere: episodes, the access log,
display, audit and logs. A consumer converts when it computes an age, so no
stored value is migrated, and an empty ledger is exactly wall-clock time.

The ledger is append-only. ``start()`` writes one ``stasis_interval`` row per
boot that follows a stop: from the later of the last-alive mark this clock
persisted (a heartbeat, or the final mark of a clean ``stop()``) and the
previous session record's shutdown time, to the boot time. The heartbeat
bounds what a crash leaves unknown to one period. Nothing here deletes a row.

Layer: Substrate. The module imports only the standard library and, lazily,
the default connection factory, so every layer may depend on it. Consumers get
the one instance by constructor injection; the runtime holds it as
``runtime.vessel_clock``.
"""

from __future__ import annotations

import asyncio
import bisect
import logging
import math
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory

logger = logging.getLogger(__name__)

VESSEL_CLOCK_DB = "vessel_clock.db"
"""The ledger file under the data directory. Reset tier 2 removes it with ``session_last.json``."""

DEFAULT_HEARTBEAT_SECONDS = 60.0
"""How often a running vessel persists its last-alive mark: the most a crash can leave unknown."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS stasis_interval (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_wall REAL NOT NULL,
    end_wall REAL NOT NULL,
    source TEXT NOT NULL,
    heartbeat_wall REAL,
    session_shutdown_wall REAL,
    recorded_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS vessel_alive (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_alive_wall REAL NOT NULL
);
"""


def _finite(value: float | None) -> float | None:
    """``value`` as a float, or None when it is missing or not finite: no ledger value is ever NaN or infinite."""
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class StasisInterval:
    """One recorded stasis: the vessel was not running from ``start_wall`` to ``end_wall``.

    ``source`` names the mark that bounded the start: ``"heartbeat"`` (the clock's own
    last-alive mark) or ``"session_record"`` (the shutdown time in ``session_last.json``).
    """

    start_wall: float
    end_wall: float
    source: str

    @property
    def seconds(self) -> float:
        return self.end_wall - self.start_wall


class VesselClock:
    """BF-1018: vessel-active time, shared by every consumer of elapsed time.

    ``db_path=""`` is the unpersisted mode: no database and no heartbeat. ``start()``
    still records the boot stasis it is given, in memory only.
    """

    def __init__(
        self,
        *,
        db_path: str = "",
        connection_factory: "ConnectionFactory | None" = None,
        heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        if not heartbeat_seconds > 0:
            raise ValueError("BF-1018: heartbeat_seconds must be positive")
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._connection_factory = connection_factory
        self._heartbeat_seconds = float(heartbeat_seconds)
        self._wall_fn = wall_fn
        self._db: Any = None
        self._started = False
        self._heartbeat_task: asyncio.Task[None] | None = None
        self._mark_failing = False
        self._boot_stasis: StasisInterval | None = None
        self._intervals: list[StasisInterval] = []
        self._starts: list[float] = []
        self._ends: list[float] = []
        self._active_starts: list[float] = []
        self._before: list[float] = [0.0]

    @property
    def boot_stasis(self) -> StasisInterval | None:
        """The stasis this boot recorded, or None (a first boot, or no gap to record)."""
        return self._boot_stasis

    def intervals(self) -> tuple[StasisInterval, ...]:
        """Every recorded stasis, oldest first."""
        return tuple(self._intervals)

    def to_active(self, wall_ts: float) -> float:
        """Vessel-active time of a wall timestamp: ``wall_ts`` less all stasis before it."""
        i = bisect.bisect_right(self._ends, wall_ts)
        stasis = self._before[i]
        if i < len(self._starts) and self._starts[i] < wall_ts:
            stasis += wall_ts - self._starts[i]  # inside a stasis: active time stood still
        return wall_ts - stasis

    def from_active(self, active_ts: float) -> float:
        """The earliest wall timestamp whose vessel-active time is ``active_ts``."""
        i = bisect.bisect_left(self._active_starts, active_ts)
        return active_ts + self._before[i]

    def active_now(self) -> float:
        """Vessel-active time now. Persist it to measure an interval across restarts."""
        return self.to_active(self._wall_fn())

    def active_elapsed(self, since_wall: float, now_wall: float | None = None) -> float:
        """Vessel-active seconds from ``since_wall`` to ``now_wall`` (default now); never negative."""
        now = self._wall_fn() if now_wall is None else now_wall
        return max(0.0, self.to_active(now) - self.to_active(since_wall))

    def wall_cutoff(self, active_seconds: float, now_wall: float | None = None) -> float:
        """The wall timestamp ``c`` with ``t < c`` exactly when ``t`` is more than ``active_seconds`` old.

        Age is vessel-active time at ``now_wall`` (default now). With an empty ledger ``c`` is
        ``now_wall - active_seconds``.
        """
        now = self._wall_fn() if now_wall is None else now_wall
        return self.from_active(self.to_active(now) - active_seconds)

    async def start(self, *, previous_shutdown_wall: float | None = None) -> StasisInterval | None:
        """Load the ledger, record this boot's stasis once, persist a mark and start the heartbeat.

        The stasis runs from the later of the persisted last-alive mark and
        ``previous_shutdown_wall`` to now, never from before the end of the last recorded
        stasis. With neither mark (a first boot), or with a start at or after now (the
        wall clock moved back), nothing is recorded. A non-finite mark is ignored and a
        non-finite wall time raises ``ValueError``, so no ledger value is ever NaN or infinite.
        A second call returns the first call's result. A database failure propagates; the
        caller decides how to degrade.
        """
        if self._started:
            return self._boot_stasis
        self._started = True
        now = _finite(self._wall_fn())
        if now is None:
            raise ValueError("BF-1018: the wall clock returned a non-finite time")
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
        if self._db is not None:
            if interval is not None:
                # Both marks the start was chosen from are kept, for audit and the #1927 restart series.
                await self._db.execute(
                    "INSERT INTO stasis_interval (start_wall, end_wall, source, heartbeat_wall, "
                    "session_shutdown_wall, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        interval.start_wall, interval.end_wall, interval.source, last_alive,
                        None if previous_shutdown_wall is None else float(previous_shutdown_wall), now,
                    ),
                )
            await self._db.execute(
                "INSERT INTO vessel_alive (id, last_alive_wall) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET last_alive_wall = excluded.last_alive_wall",
                (now,),
            )
            await self._db.commit()
            self._heartbeat_task = asyncio.create_task(
                self._heartbeat_loop(), name="bf1018-vessel-clock-heartbeat",
            )
        if interval is not None:
            self._intervals.append(interval)
            self._index()
        self._boot_stasis = interval
        return interval

    async def stop(self) -> None:
        """Stop the heartbeat, persist a final last-alive mark and close. Safe before start and twice."""
        task, self._heartbeat_task = self._heartbeat_task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._db is not None:
            try:
                await self._write_mark()
            finally:
                db, self._db = self._db, None  # a cancelled stop() (the shutdown bound) still closes the handle
                await db.close()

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

    def _index(self) -> None:
        """Rebuild the sorted lists that ``to_active`` and ``from_active`` bisect."""
        self._starts = [iv.start_wall for iv in self._intervals]
        self._ends = [iv.end_wall for iv in self._intervals]
        before = [0.0]
        for iv in self._intervals:
            before.append(before[-1] + iv.seconds)
        self._before = before
        self._active_starts = [s - b for s, b in zip(self._starts, before)]

    async def _heartbeat_loop(self) -> None:
        while True:
            await asyncio.sleep(self._heartbeat_seconds)
            await self._write_mark()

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
        except Exception:
            if not self._mark_failing:
                logger.warning(
                    "BF-1018: the vessel clock could not persist its last-alive mark; after a crash "
                    "the next boot would count part of this run as stasis",
                    exc_info=True,
                )
            self._mark_failing = True
            return
        self._mark_failing = False
```

CREATE: `src/probos/substrate/storage_declarations.py`

```python
"""BF-1018: store declarations owned by the substrate layer.

Data only -- no import of the stores declared here. See
``probos.storage.declarations`` for why these fields are inert.
"""

from __future__ import annotations

from probos.storage.declarations import (
    StoreCriticality,
    StoreDeclaration,
    StoreRetention,
)

STORE_DECLARATIONS: tuple[StoreDeclaration, ...] = (
    StoreDeclaration(
        id="substrate.vessel-clock",
        title="Vessel clock stasis ledger",
        owner_module="probos.substrate.vessel_clock",
        owner_symbol="VesselClock",
        canonical_path="vessel_clock.db",
        criticality=StoreCriticality.OPTIONAL,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only by design: one stasis_interval row per boot that "
            "follows a stop, and one vessel_alive row the heartbeat updates "
            "in place. Each interval row keeps the two marks its start was "
            "chosen from. Deleting an interval would make every earlier memory "
            "older in vessel-active time, so the module holds no DELETE FROM. "
            "Growth is one small row per restart."
        ),
        notes=(
            "Reset tier 2 (Recommissioning) removes the file with "
            "session_last.json; a soft reset keeps both. Started by Phase 4 "
            "(init_cognitive_services) and stopped by shutdown()."
        ),
    ),
)
```

**P-SR-1** (`src/probos/storage/registry.py`; unique)

SEARCH:
```
    "probos.security.storage_declarations",
    "probos.threads.storage_declarations",
```
REPLACE:
```
    "probos.security.storage_declarations",
    "probos.substrate.storage_declarations",
    "probos.threads.storage_declarations",
```

### Section 2 (S2): memory measured on the clock

**P-AT-1** (`src/probos/cognitive/activation_tracker.py`)

SEARCH:
```
import logging
import math
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)
```
REPLACE:
```
import logging
import math
import time
from typing import Any, Callable

from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)
```

**P-AT-2**

SEARCH:
```
        connection_factory: Callable[..., Any] | None = None,
        db_path: str = "",
    ) -> None:
        self._decay_d = decay_d
        self._access_max_age_days = access_max_age_days
        self._connection_factory = connection_factory
        self._db_path = db_path
        self._db: Any = None
```
REPLACE:
```
        connection_factory: Callable[..., Any] | None = None,
        db_path: str = "",
        clock: VesselClock | None = None,
    ) -> None:
        self._decay_d = decay_d
        self._access_max_age_days = access_max_age_days
        self._connection_factory = connection_factory
        self._db_path = db_path
        self._db: Any = None
        # BF-1018: ages are vessel-active time. Access times stay wall-clock in the log and are
        # converted when an age is computed. No clock is an empty ledger, which is wall time.
        self._clock = clock if clock is not None else VesselClock()
```

**P-AT-3** (`compute_activation`; unique because of the clamp comment)

SEARCH:
```
        if now is None:
            now = time.time()
        total = 0.0
        for t_access in access_times:
            age = now - t_access
            if age <= 0:
                age = 0.001  # Clamp to avoid log(inf)
```
REPLACE:
```
        if now is None:
            now = time.time()
        now_active = self._clock.to_active(now)  # BF-1018: a stasis is not time unused
        total = 0.0
        for t_access in access_times:
            age = now_active - self._clock.to_active(t_access)
            if age <= 0:
                age = 0.001  # Clamp to avoid log(inf)
```

**P-AT-4** (`compute_activation_with_importance`)

SEARCH:
```
        importance_factor = max(importance, 1) / 5.0
        effective_d = self._decay_d / importance_factor
        total = 0.0
        for t_access in access_times:
            age = now - t_access
```
REPLACE:
```
        importance_factor = max(importance, 1) / 5.0
        effective_d = self._decay_d / importance_factor
        now_active = self._clock.to_active(now)  # BF-1018: a stasis is not time unused
        total = 0.0
        for t_access in access_times:
            age = now_active - self._clock.to_active(t_access)
```

**P-AT-5** (adds the 15th direct method, which is the `srp-size` limit)

SEARCH:
```
    async def cleanup_old_accesses(self) -> int:
        """Remove access records older than access_max_age_days."""
        if not self._db:
            return 0
        cutoff = time.time() - (self._access_max_age_days * 86400)
```
REPLACE:
```
    def age_cutoff(self, min_age_seconds: float, now: float | None = None) -> float:
        """BF-1018: the wall timestamp before which a record is older than ``min_age_seconds``.

        The age is vessel-active time, so a stasis does not age a record into a prune tier.
        Dream Step 12 passes the result to ``get_episode_ids_older_than`` (a strict ``<``).
        """
        if now is None:
            now = time.time()
        return self._clock.wall_cutoff(min_age_seconds, now)

    async def cleanup_old_accesses(self) -> int:
        """Remove access records older than access_max_age_days (vessel-active age, BF-1018)."""
        if not self._db:
            return 0
        cutoff = self.age_cutoff(self._access_max_age_days * 86400)
```

**P-DR-1** (`src/probos/cognitive/dreaming.py`)

SEARCH:
```
                # --- Standard tier: episodes older than prune_min_age_hours ---
                _standard_cutoff = time.time() - (self.config.prune_min_age_hours * 3600)
```
REPLACE:
```
                # --- Standard tier: episodes older than prune_min_age_hours ---
                # BF-1018: vessel-active age, so a stasis does not age an episode into the tier.
                _standard_cutoff = self._activation_tracker.age_cutoff(self.config.prune_min_age_hours * 3600)
```

**P-DR-2**

SEARCH:
```
                if self.config.aggressive_prune_enabled:
                    _aggressive_cutoff = time.time() - (self.config.aggressive_prune_min_age_hours * 3600)
```
REPLACE:
```
                if self.config.aggressive_prune_enabled:
                    # BF-1018: vessel-active age, as in the standard tier.
                    _aggressive_cutoff = self._activation_tracker.age_cutoff(self.config.aggressive_prune_min_age_hours * 3600)
```

**P-T567-1** (`tests/test_ad567d_dream_provenance.py`, `TestDreamStep12._make_dreaming_engine`; unique). Why: these tests pass `AsyncMock()` trackers, and an `AsyncMock` child method returns a coroutine, which Step 12 would hand to `get_episode_ids_older_than`.

SEARCH:
```
        mock_em.get_episode_ids_older_than = AsyncMock(return_value=[])

        from probos.cognitive.dreaming import DreamingEngine
```
REPLACE:
```
        mock_em.get_episode_ids_older_than = AsyncMock(return_value=[])
        if tracker is not None:
            # BF-1018: age_cutoff is synchronous; an AsyncMock child would hand Step 12 a coroutine.
            tracker.age_cutoff = MagicMock(side_effect=lambda seconds: time.time() - seconds)

        from probos.cognitive.dreaming import DreamingEngine
```

**P-T598-1** (`tests/test_ad598_importance_scoring.py`; three pairs, each unique). Why: `TestActivationWithImportance` builds its tracker with `ActivationTracker.__new__` and sets only `_decay_d` and `_db`, so `compute_activation_with_importance` reads `self._clock` on an object whose `__init__` never ran (the first broad gate failed `test_high_importance_slower_decay` and `test_low_importance_faster_decay` with `AttributeError: 'ActivationTracker' object has no attribute '_clock'`). Both tests now set a `VesselClock()`: with no arguments it is the unpersisted mode (no database, no heartbeat) with an empty ledger, so it converts nothing, as `__init__` does when no clock is passed. The third `__new__` test, `test_importance_adjusted_pruning_threshold`, replaces `get_activations_batch` and never reads the clock, so it is left alone.

SEARCH:
```
import pytest

from probos.types import AnchorFrame, Episode
```
REPLACE:
```
import pytest

from probos.substrate.vessel_clock import VesselClock
from probos.types import AnchorFrame, Episode
```

**P-T598-2**

SEARCH:
```
        tracker._db = None

        now = time.time()
        access_times = [now - 3600]  # 1 hour ago
```
REPLACE:
```
        tracker._db = None
        tracker._clock = VesselClock()

        now = time.time()
        access_times = [now - 3600]  # 1 hour ago
```

**P-T598-3**

SEARCH:
```
        tracker._db = None

        now = time.time()
        access_times = [now - 3600]

        act_5 = tracker.compute_activation_with_importance(access_times, importance=5, now=now)
        act_1 = tracker.compute_activation_with_importance(access_times, importance=1, now=now)
```
REPLACE:
```
        tracker._db = None
        tracker._clock = VesselClock()

        now = time.time()
        access_times = [now - 3600]

        act_5 = tracker.compute_activation_with_importance(access_times, importance=5, now=now)
        act_1 = tracker.compute_activation_with_importance(access_times, importance=1, now=now)
```

**P-CS-1** (`src/probos/startup/cognitive_services.py`)

SEARCH:
```
from probos.startup.results import CognitiveServicesResult
from probos.substrate.identity import generate_pool_ids
from probos.utils import format_duration
```
REPLACE:
```
from probos.startup.results import CognitiveServicesResult
from probos.substrate.identity import generate_pool_ids
from probos.substrate.vessel_clock import VesselClock
from probos.utils import format_duration
```

**P-CS-2**

SEARCH:
```
    ontology: Any = None,  # BF-118: for OrientationService
    cycle_registry: "CycleIdResolver | None" = None,  # AD-1360 (#1828): the runtime's registry
) -> CognitiveServicesResult:
```
REPLACE:
```
    ontology: Any = None,  # BF-118: for OrientationService
    cycle_registry: "CycleIdResolver | None" = None,  # AD-1360 (#1828): the runtime's registry
    vessel_clock: VesselClock | None = None,  # BF-1018: the runtime's clock, started below
) -> CognitiveServicesResult:
```

**P-CS-3**

SEARCH:
```
    # AD-567d: Create and wire activation tracker
    activation_tracker = None
    if episodic_memory and config.dreaming.activation_enabled:
        try:
            from probos.cognitive.activation_tracker import ActivationTracker

            activation_tracker = ActivationTracker(
                decay_d=config.dreaming.activation_decay_d,
                access_max_age_days=config.dreaming.activation_access_max_age_days,
                db_path=str(data_dir / ACTIVATION_TRACKER_DB),
            )
```
REPLACE:
```
    # BF-1018: one vessel-active clock for every consumer of elapsed time. The runtime passes the
    # persistent one; a caller that passes none (a test) gets an unpersisted clock that opens no
    # database. It is started below, once the session record has been read.
    if vessel_clock is None:
        vessel_clock = VesselClock()

    # AD-567d: Create and wire activation tracker
    activation_tracker = None
    if episodic_memory and config.dreaming.activation_enabled:
        try:
            from probos.cognitive.activation_tracker import ActivationTracker

            activation_tracker = ActivationTracker(
                decay_d=config.dreaming.activation_decay_d,
                access_max_age_days=config.dreaming.activation_access_max_age_days,
                db_path=str(data_dir / ACTIVATION_TRACKER_DB),
                clock=vessel_clock,
            )
```

**P-CS-4**

SEARCH:
```
    except Exception:
        logger.warning("Failed to load session record for lifecycle detection", exc_info=True)

    # Initialize Ship's Records (AD-434)
```
REPLACE:
```
    except Exception:
        logger.warning("Failed to load session record for lifecycle detection", exc_info=True)

    # BF-1018: record this boot's stasis once. It starts at the later of the clock's last heartbeat
    # and the session record's shutdown time, so a crash that left a stale record no longer
    # inflates it; several stases in a row add one ledger row each.
    _recorded_shutdown = previous_session.get("shutdown_time_utc") if isinstance(previous_session, dict) else None
    try:
        boot_stasis = await vessel_clock.start(
            previous_shutdown_wall=float(_recorded_shutdown) if isinstance(_recorded_shutdown, (int, float)) else None,
        )
        if lifecycle_state == "stasis_recovery" and boot_stasis is not None:
            stasis_duration = boot_stasis.seconds
            logger.info("BF-1018: vessel-active clock recorded a stasis of %s", format_duration(stasis_duration))
    except Exception:
        logger.warning(
            "BF-1018: vessel clock failed to start; this boot's stasis is not excluded from memory ages, "
            "which may be partly wall-clock, and may never be recorded",
            exc_info=True,
        )

    # Initialize Ship's Records (AD-434)
```

**P-RT-1** (`src/probos/runtime.py`, `__init__`)

SEARCH:
```
        self._start_failed: bool = False
        self._stasis_duration: float = 0.0
        self._previous_session: dict | None = None
```
REPLACE:
```
        self._start_failed: bool = False
        self._stasis_duration: float = 0.0
        self._previous_session: dict | None = None
        # BF-1018: the vessel-active clock (substrate/vessel_clock.py); built and started at Phase 4.
        self.vessel_clock: Any = None
```

**P-RT-2** (`start()`, the Phase 4 call; unique)

SEARCH:
```
        cog = await init_cognitive_services(
            config=self.config,
            data_dir=self._data_dir,
```
REPLACE:
```
        # BF-1018: the vessel-active clock; Phase 4 starts it once the session record is read.
        from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock

        self.vessel_clock = VesselClock(db_path=str(self._data_dir / VESSEL_CLOCK_DB))
        cog = await init_cognitive_services(
            config=self.config,
            data_dir=self._data_dir,
            vessel_clock=self.vessel_clock,
```

**P-SD-1** (`src/probos/startup/shutdown.py`)

SEARCH:
```
    _activation_tracker = getattr(runtime, "_activation_tracker", None)
    if _activation_tracker is not None:
        with steps("activation tracker stop", _activation_tracker):
            await _activation_tracker.stop()
        runtime._activation_tracker = None
```
REPLACE:
```
    _activation_tracker = getattr(runtime, "_activation_tracker", None)
    if _activation_tracker is not None:
        with steps("activation tracker stop", _activation_tracker):
            await _activation_tracker.stop()
        runtime._activation_tracker = None

    # BF-1018: stop the vessel clock: the heartbeat ends and a final last-alive mark is written.
    # The runtime drops its reference, as for every component; a consumer that holds the clock
    # keeps converting from the intervals in memory.
    _vessel_clock = getattr(runtime, "vessel_clock", None)
    if _vessel_clock is not None:
        with steps("vessel clock stop", _vessel_clock):
            await _vessel_clock.stop()
        runtime.vessel_clock = None
```

**P-T1419-1** (`tests/test_issue1419_failed_start_rollback.py`, `_STOPPED_COMPONENTS`; unique). Why: `test_every_guarded_step_in_shutdown_has_a_case_in_this_file` (`:1435-1439`) requires every `with steps(...)` label in `shutdown()` to be listed, and the parametrized rollback cases (`:1499`, `:1518`) then exercise the new step like every other component stop.

SEARCH:
```
    ("_retrieval_practice_engine", "retrieval practice engine stop"),
    ("_activation_tracker", "activation tracker stop"),
    ("cognitive_skill_catalog", "cognitive skill catalog stop"),
```
REPLACE:
```
    ("_retrieval_practice_engine", "retrieval practice engine stop"),
    ("_activation_tracker", "activation tracker stop"),
    ("vessel_clock", "vessel clock stop"),  # BF-1018: after the tracker that converts on it
    ("cognitive_skill_catalog", "cognitive skill catalog stop"),
```

**P-SC-1** (`tests/fixtures/ad1346_store_census.py`, `STORE_WRITE_FILES`; unique). Why: the AD-1346 SQL-write scan (`:37-44`) finds the three write statements of `vessel_clock.py`, and WC1 (`tests/test_ad1346_admission_store_census.py:98-117`) fails until the file is a row. The clock's ledger is the ship's own record, with no agent author, so it is a `System(SHIP, ...)` row like `substrate/event_log.py`.

SEARCH:
```
    "src/probos/substrate/event_log.py": System(SHIP, "the event log"),
    "src/probos/tools/action_approvals.py": System(SHIP, "action approvals"),
```
REPLACE:
```
    "src/probos/substrate/event_log.py": System(SHIP, "the event log"),
    "src/probos/substrate/vessel_clock.py": System(SHIP, "the stasis ledger and the vessel's last-alive mark (BF-1018)"),
    "src/probos/tools/action_approvals.py": System(SHIP, "action approvals"),
```

**P-SC-2** (`tests/test_ad1346_admission_store_census.py`, WC1's counts; unique)

SEARCH:
```
    assert kinds == {"System": 66, "OutsideRuntime": 1}, kinds
    assert len(found) == 79 and len(scoped) == 12, (len(found), sorted(scoped))
```
REPLACE:
```
    assert kinds == {"System": 67, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py
    assert len(found) == 80 and len(scoped) == 12, (len(found), sorted(scoped))
```

**P-MN-1** (`src/probos/__main__.py`, `RESET_TIERS[2]`)

SEARCH:
```
            "session_last.json", "chroma.sqlite3", "cognitive_journal.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```
REPLACE:
```
            "session_last.json", "chroma.sqlite3", "cognitive_journal.db",
            # BF-1018: the stasis ledger goes with the session record it bounds (a soft reset keeps both)
            "vessel_clock.db",
            # AD-1340: archived episodes are nurture; a new crew must not inherit them
```

**P-MN-2** (`_file_purpose`)

SEARCH:
```
        "session_last.json": "Session record",
        "scheduled_tasks.db": "Scheduled tasks",
```
REPLACE:
```
        "session_last.json": "Session record",
        "vessel_clock.db": "Vessel clock stasis ledger",
        "scheduled_tasks.db": "Scheduled tasks",
```

**P-WM-0** (`src/probos/cognitive/agent_working_memory.py`; a type-only import, so the module gains no runtime dependency)

SEARCH:
```
if TYPE_CHECKING:
    from probos.cognitive.memory_metabolism import MemoryMetabolism, MetabolismReport
    from probos.config import PinnedKnowledgeConfig
```
REPLACE:
```
if TYPE_CHECKING:
    from probos.cognitive.memory_metabolism import MemoryMetabolism, MetabolismReport
    from probos.config import PinnedKnowledgeConfig
    from probos.substrate.vessel_clock import VesselClock
```

**P-WM-1** (`AgentWorkingMemory.from_dict` signature; unique)

SEARCH:
```
        data: dict[str, Any],
        *,
        stale_threshold_seconds: float = 86400.0,  # 24 hours default
    ) -> AgentWorkingMemory:
```
REPLACE:
```
        data: dict[str, Any],
        *,
        stale_threshold_seconds: float = 86400.0,  # 24 hours default
        clock: VesselClock | None = None,
    ) -> AgentWorkingMemory:
```

**P-WM-2** (the age helper and the first of three age sites; the wall-time source stays this module's `time.time()`, which `tests/test_ad669_conclusion_sharing.py:92` and `:103` monkeypatch)

SEARCH:
```
        Prunes entries older than stale_threshold_seconds.
        Active engagements are restored but may need revalidation
        against live services (e.g., games that expired during stasis).
        """
        now = time.time()
        wm = cls()

        def _restore_entries(entries: list[dict], target: deque) -> None:
            for raw in entries:
                age = now - raw.get("timestamp", 0)
```
REPLACE:
```
        Prunes entries older than stale_threshold_seconds. BF-1018: with ``clock`` the age is
        vessel-active time, so a stasis does not age an entry out; without one it is wall-clock
        time, as before.
        Active engagements are restored but may need revalidation
        against live services (e.g., games that expired during stasis).
        """
        now = time.time()
        wm = cls()

        def _age(timestamp: float) -> float:
            return now - timestamp if clock is None else clock.active_elapsed(timestamp, now)

        def _restore_entries(entries: list[dict], target: deque) -> None:
            for raw in entries:
                age = _age(raw.get("timestamp", 0))
```

**P-WM-3** (conclusions; unique)

SEARCH:
```
        for raw_conclusion in data.get("conclusions", []):
            age = now - raw_conclusion.get("timestamp", 0)
```
REPLACE:
```
        for raw_conclusion in data.get("conclusions", []):
            age = _age(raw_conclusion.get("timestamp", 0))
```

**P-WM-4** (named buffers; unique)

SEARCH:
```
            for raw in buffer_data.get("entries", []):
                age = now - raw.get("timestamp", 0)
```
REPLACE:
```
            for raw in buffer_data.get("entries", []):
                age = _age(raw.get("timestamp", 0))
```

**P-FN-1** (`src/probos/startup/finalize.py`, the AD-573 restore; unique). `runtime.vessel_clock` is set in `__init__` (P-RT-1) and started in Phase 4, before `finalize_startup` (`runtime.py:3739`).

SEARCH:
```
                    restored_wm = AgentWorkingMemory.from_dict(
                        state,
                        stale_threshold_seconds=stale_hours * 3600,
                    )
```
REPLACE:
```
                    restored_wm = AgentWorkingMemory.from_dict(
                        state,
                        stale_threshold_seconds=stale_hours * 3600,
                        clock=runtime.vessel_clock,  # BF-1018: a stasis does not age working memory
                    )
```

### Section 3: trackers

**P-T1** (`PROGRESS.md`). The new entry goes directly under the title, above whatever entry is newest at build time, so the SEARCH is the title line alone and holds on any later base (`# ProbOS Progress` occurs once, `PROGRESS.md:1`). Replace `YYYY-MM-DD` with the UTC date of the tracker commit, in P-T1 and P-T2 alike; change no other text.

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**BF-1018 (YYYY-MM-DD), #1927 -- stasis no longer ages crew memory: activation decay, both Step 12 age tiers, access-log retention and the working-memory restore's keep or drop test measure vessel-active time on a new shared clock.**
- **Clock.** New `substrate/vessel_clock.py` (`VesselClock`; store `vessel_clock.db`, declared as `substrate.vessel-clock`). One append-only ledger row per stasis, written at boot from the later of the clock's last heartbeat (every 60 s, and a final mark at stop) and the session record's shutdown time; the row keeps both marks. A crash's stale record no longer inflates the stasis, and several stases in a row add one row each. `to_active(t)` is `t` less the stasis recorded before it; stored times stay wall-clock, so nothing is migrated. The runtime holds the one instance as `runtime.vessel_clock`; consumers take it by injection (AD-628i's drill calendar and BF-1019's drift schedule are the next).
- **Memory.** `ActivationTracker` takes the clock. Activation (both formulas), the new `age_cutoff()` that gives Step 12 its standard and aggressive cutoffs, and access-log retention use vessel-active age. AD-573's working-memory restore decides which entries survive on vessel-active age too (the 30 minute conclusion window and the AD-670 metabolism decay, which is off by default, still read wall time). When the session record reports a stasis and the clock recorded one, the orientation's stasis duration is the clock's. Reset tier 2 removes the ledger; a soft reset keeps it.
- **Not in this change.** Recall ranking (recency weights, AD-873 strength age), AD-574 review times, the working memory's conclusion window and its AD-670 metabolism decay stay on wall-clock time and wait for a follow-up issue, as does a per-agent archive notice. The 2,532 episodes archived after the 2026-11-24 and 2026-11-28 resumes stay archived until the Captain decides the restore proposal on #1927. Guard: `tests/test_bf1018_vessel_clock.py`. The Captain restarts the vessel after the merge. Contract `prompts/bf-1018-vessel-active-clock.md`.
```

**P-T2** (`DECISIONS.md`). Directly under the era heading, above whatever entry is newest at build time; the SEARCH is the heading alone (it occurs once, `DECISIONS.md:11`).

SEARCH:
```
## Era V — Civilization (Phases 31-36)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### BF-1018 -- memory ages on vessel-active time: a stasis ledger, converted at read time (YYYY-MM-DD, #1927)

- **Decision.** Option (c) of #1927: one vessel-active clock, `probos.substrate.vessel_clock.VesselClock` (Substrate, so every layer may use it), shared by every consumer of elapsed time. It keeps an append-only ledger of stasis intervals and converts wall timestamps only when an age is computed. Option (a), subtracting intervals inside each consumer, is the same arithmetic with no owner, and AD-628i, BF-1019 and AD-1378 need it too. Option (b), shifting stored access and creation times at resume, rewrites the access log and every episode's metadata on each boot, has to be idempotent across a crash in the middle of the shift, and leaves stored times wrong for display and audit.
- **Ledger.** One row per boot that follows a stop, from the later of the clock's last-alive mark (heartbeat every 60 s; final mark at stop) and `session_last.json`'s shutdown time, never earlier than the end of the last recorded stasis. A crash is bounded by the last heartbeat. A first boot records nothing. Stases before this change are not reconstructed. Reset tier 2 removes the ledger; a soft reset keeps it. Host suspend while the process lives counts as active time: a heartbeat gap cannot be told apart from an event-loop stall.
- **Interim guard.** Not built. With the clock an episode's activation and tier eligibility right after resume equal those at shutdown, so the first passes after resume take what the next pass before the stop would have.
- **Restore.** Not run, and this change adds no restore code. The proposal and recommendation (keep the 2,532 archived; restore specific episodes on request through `restore_from_archive`) are on #1927 for the Captain.
- **Working memory.** AD-573's restore drops entries older than `working_memory.stale_threshold_hours`, and the next freeze persists the drop; with the default configuration it is the age-based removal that every boot after a long stop reaches. Its keep or drop test now measures that age on the clock. Two other readers of working-memory age still read wall time: the 30 minute window of `get_active_conclusions`, and, only with `working_memory.cognition_enabled` (default false), the AD-670 metabolism decay. They are left for a follow-up issue.
- **Restart series (#1927).** Each ledger row keeps both marks its start was chosen from (`heartbeat_wall`, `session_shutdown_wall`), so the pre-registered restart series reads a stop and its downtime from the row. The table and column names and the boot line `BF-1018: vessel-active clock recorded a stasis of` are what the series reads.
- **Scope.** Recall-ranking recency (`episodic.py:3454`, `:3926`, `:5044`), AD-873 strength age (`:2687`), AD-574 review times (`dreaming.py:1627`), the working-memory conclusion window and AD-670 decay (see Working memory) and a per-agent archive notice are left for follow-up issues. The recall-ranking items do not remove memory from recall; the AD-670 decay removes working-memory entries when `working_memory.cognition_enabled` is on.
```

## 7. Tests

CREATE: `tests/test_bf1018_vessel_clock.py`

```python
"""BF-1018 (#1927): a stasis does not age crew memory.

The vessel-active clock records each stasis once; the activation tracker and dream
Step 12 measure age on it. Every store lives under tmp_path: no test reads or
writes the vessel's data directory.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive.activation_tracker import ActivationTracker
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, StasisInterval, VesselClock
from probos.types import Episode

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch, so every expected value is exact


class _Wall:
    """A settable wall clock. ``crashed`` makes each read raise, as in a process that died."""

    def __init__(self, t: float) -> None:
        self.t = t
        self.crashed = False

    def __call__(self) -> float:
        if self.crashed:
            raise RuntimeError("the process is gone")
        return self.t


def _freeze_tracker_time(monkeypatch: pytest.MonkeyPatch, wall: _Wall) -> None:
    """The tracker reads wall time from its own module (the tests/test_ad1340_s2b_restore.py pattern)."""
    monkeypatch.setattr(
        "probos.cognitive.activation_tracker.time", SimpleNamespace(time=lambda: wall.t),
    )


async def _boot(
    ledger: Path, wall: _Wall, previous_shutdown: float | None, *, heartbeat: float = HOUR,
) -> VesselClock:
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=heartbeat)
    await clock.start(previous_shutdown_wall=previous_shutdown)
    return clock


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


# --- the clock ---------------------------------------------------------------------------------------


async def test_a_first_boot_records_no_stasis_and_maps_wall_time_to_itself(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    try:
        assert clock.boot_stasis is None and clock.intervals() == ()
        assert clock.to_active(B0 - 5 * DAY) == B0 - 5 * DAY
        assert clock.wall_cutoff(24 * HOUR, B0) == B0 - 24 * HOUR
    finally:
        await clock.stop()
    assert _rows(ledger, "SELECT count(*) FROM stasis_interval") == [(0,)]
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]


async def test_two_stases_in_a_row_add_one_interval_each_and_survive_a_reload(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    first_stop, first_resume = B0 + DAY, B0 + 5 * DAY
    second_stop = first_resume + 3 * HOUR
    second_resume = second_stop + 2 * DAY
    clock = await _boot(ledger, wall, None)
    wall.t = first_stop
    await clock.stop()
    wall.t = first_resume
    clock = await _boot(ledger, wall, first_stop)
    wall.t = second_stop
    await clock.stop()
    wall.t = second_resume
    clock = await _boot(ledger, wall, second_stop)
    try:
        assert clock.intervals() == (
            StasisInterval(first_stop, first_resume, "session_record"),
            StasisInterval(second_stop, second_resume, "session_record"),
        )
        assert clock.active_elapsed(B0, second_resume) == DAY + 3 * HOUR  # neither stasis counts
        assert clock.active_elapsed(first_resume, second_resume) == 3 * HOUR
    finally:
        await clock.stop()
    assert _rows(ledger, "SELECT start_wall, end_wall FROM stasis_interval ORDER BY id") == [
        (first_stop, first_resume), (second_stop, second_resume),
    ]
    reloaded = await _boot(ledger, wall, None)  # the same instant: nothing new to record
    try:
        assert reloaded.boot_stasis is None and len(reloaded.intervals()) == 2
    finally:
        await reloaded.stop()


async def test_a_resume_with_no_clean_shutdown_record_starts_at_the_last_heartbeat(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    stale_record = B0 - 2 * DAY  # written by an earlier clean stop; this run never rewrites it
    clock = await _boot(ledger, wall, stale_record, heartbeat=0.01)
    last_beat = B0 + 6 * HOUR
    wall.t = last_beat
    for _ in range(300):
        await asyncio.sleep(0.01)
        if _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_beat,)]:
            break
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(last_beat,)]  # the heartbeat wrote it
    wall.crashed = True  # the process dies: no final mark is written
    await clock.stop()  # releases the handle the dead process would have dropped
    wall.crashed = False

    wall.t = last_beat + 3 * DAY
    resumed = await _boot(ledger, wall, stale_record)
    try:
        assert resumed.boot_stasis == StasisInterval(last_beat, last_beat + 3 * DAY, "heartbeat")
        # Each row keeps both marks its start was chosen from (the first boot had no heartbeat yet).
        assert _rows(ledger, "SELECT heartbeat_wall, session_shutdown_wall FROM stasis_interval ORDER BY id") == [
            (None, stale_record), (last_beat, stale_record),
        ]
    finally:
        await resumed.stop()


async def test_a_clean_stop_bounds_the_next_stasis_when_the_session_record_is_missing(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = B0 + 5 * HOUR
    await clock.stop()  # the final mark
    wall.t = B0 + 5 * HOUR + 4 * DAY
    resumed = await _boot(ledger, wall, None)
    try:
        assert resumed.boot_stasis == StasisInterval(B0 + 5 * HOUR, B0 + 5 * HOUR + 4 * DAY, "heartbeat")
        assert _rows(ledger, "SELECT heartbeat_wall, session_shutdown_wall FROM stasis_interval") == [
            (B0 + 5 * HOUR, None),
        ]
    finally:
        await resumed.stop()


async def test_a_mark_never_reaches_into_a_recorded_stasis_or_past_now(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = B0 + HOUR
    await clock.stop()
    wall.t = B0 + 3 * DAY
    clock = await _boot(ledger, wall, B0 + HOUR)
    await clock.stop()
    conn = sqlite3.connect(str(ledger))
    conn.execute("DELETE FROM vessel_alive")  # arrange: a ledger whose mark was lost
    conn.commit()
    conn.close()

    wall.t = B0 + 5 * DAY
    clock = await _boot(ledger, wall, B0)  # a stale record from before the recorded stasis
    try:
        assert clock.boot_stasis == StasisInterval(B0 + 3 * DAY, B0 + 5 * DAY, "session_record")
    finally:
        await clock.stop()
    wall.t = B0 + 6 * DAY
    skewed = await _boot(ledger, wall, B0 + 7 * DAY)  # a record from the future: the wall clock moved back
    try:
        assert skewed.boot_stasis is None and len(skewed.intervals()) == 2
    finally:
        await skewed.stop()


async def test_the_unpersisted_clock_keeps_its_boot_stasis_in_memory_and_creates_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    clock = VesselClock(wall_fn=_Wall(B0))
    await clock.stop()  # safe before start
    assert await clock.start(previous_shutdown_wall=B0 - HOUR) == StasisInterval(B0 - HOUR, B0, "session_record")
    assert clock.to_active(B0) == B0 - HOUR
    await clock.stop()
    await clock.stop()
    assert list(tmp_path.iterdir()) == []


async def test_a_cancelled_stop_still_closes_the_connection(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = await _boot(ledger, wall, None)
    db = clock._db
    assert db is not None  # premise: the clock holds its connection
    in_final_write = asyncio.Event()

    async def stuck_write() -> None:  # a final mark write that never ends: the shutdown bound cancels the stop
        in_final_write.set()
        await asyncio.sleep(60)

    clock._write_mark = stuck_write
    stopping = asyncio.create_task(clock.stop())
    await asyncio.wait_for(in_final_write.wait(), 5)
    stopping.cancel()
    try:
        with pytest.raises(asyncio.CancelledError):
            await stopping
        assert clock._db is None
        with pytest.raises(ValueError):  # closed, not merely dropped
            await db.execute("SELECT 1")
    finally:
        with contextlib.suppress(Exception):
            await db.close()  # releases the worker if the stop did not


@pytest.mark.parametrize(
    ("supplied", "heartbeat", "rows", "active"),
    [
        pytest.param(float("-inf"), None, [], B0, id="supplied_minus_inf"),
        pytest.param(
            float("inf"), B0 - DAY, [(B0 - DAY, B0, B0 - DAY, None)], B0 - DAY, id="supplied_plus_inf_with_heartbeat",
        ),
        pytest.param(
            B0 - 2 * DAY, float("-inf"), [(B0 - 2 * DAY, B0, None, B0 - 2 * DAY)], B0 - 2 * DAY, id="heartbeat_minus_inf",
        ),
    ],
)
async def test_a_non_finite_mark_is_never_persisted(
    tmp_path: Path, supplied: float, heartbeat: float | None, rows: list[tuple], active: float,
) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    if heartbeat is not None:  # arrange: a ledger from an earlier run, its last-alive mark replaced
        earlier = await _boot(ledger, _Wall(B0 - 5 * DAY), None)
        await earlier.stop()
        conn = sqlite3.connect(str(ledger))
        conn.execute("UPDATE vessel_alive SET last_alive_wall = ?", (heartbeat,))
        conn.commit()
        conn.close()
    clock = await _boot(ledger, wall, supplied)
    try:
        assert clock.to_active(B0) == active
    finally:
        await clock.stop()
    sql = "SELECT start_wall, end_wall, heartbeat_wall, session_shutdown_wall FROM stasis_interval ORDER BY id"
    assert _rows(ledger, sql) == rows


async def test_a_non_finite_wall_time_is_refused_and_never_persisted(tmp_path: Path) -> None:
    ledger = tmp_path / VESSEL_CLOCK_DB
    broken = VesselClock(db_path=str(ledger), wall_fn=_Wall(float("nan")))
    try:
        with pytest.raises(ValueError):
            await broken.start()
        assert broken._db is None and not ledger.exists()  # refused before a connection opened
    finally:
        await broken.stop()
    wall = _Wall(B0)
    clock = await _boot(ledger, wall, None)
    wall.t = float("inf")
    await clock.stop()  # the final mark reads infinity: it is logged and not persisted
    assert _rows(ledger, "SELECT last_alive_wall FROM vessel_alive") == [(B0,)]


async def test_wall_cutoff_is_exactly_the_strict_vessel_active_age_boundary(tmp_path: Path) -> None:
    ledger, wall = tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    stops = (B0 + DAY, B0 + 5 * DAY + 3 * HOUR)
    resumes = (B0 + 5 * DAY, B0 + 7 * DAY)
    clock = await _boot(ledger, wall, None)
    for stop, resume in zip(stops, resumes):
        wall.t = stop
        await clock.stop()
        wall.t = resume
        clock = await _boot(ledger, wall, stop)
    now = resumes[-1] + 2 * HOUR
    try:
        assert len(clock.intervals()) == 2  # premise
        grid = [
            B0, stops[0] - HOUR, stops[0], stops[0] + HOUR, resumes[0], resumes[0] + 1.0,
            stops[1], stops[1] + DAY, resumes[1], now - HOUR, now,
        ]
        ages = [
            HOUR, 3 * HOUR, DAY,
            clock.to_active(now) - clock.to_active(stops[0]),  # lands exactly on a stasis start
            clock.to_active(now) - clock.to_active(stops[1]),
        ]
        for age in ages:
            cutoff = clock.wall_cutoff(age, now)
            for ts in grid:
                assert (ts < cutoff) == (clock.active_elapsed(ts, now) > age), (age, ts, cutoff)
    finally:
        await clock.stop()


# --- memory on the clock -----------------------------------------------------------------------------


async def test_a_four_day_stasis_leaves_activation_and_both_prune_tiers_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger, log = tmp_path / VESSEL_CLOCK_DB, tmp_path / "activation.db"
    shutdown = B0 + 10 * DAY
    # Formed and recalled once 9 days, 30 hours and 2 hours before the stop:
    # the aggressive tier, the standard tier, neither.
    formed = {"ep-old": shutdown - 9 * DAY, "ep-day": shutdown - 30 * HOUR, "ep-new": shutdown - 2 * HOUR}
    importance = {"ep-old": 8, "ep-day": 5, "ep-new": 2}
    ids = sorted(formed)
    clock = await _boot(ledger, wall, None)
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()

    async def measure() -> dict[str, object]:
        standard_cut = tracker.age_cutoff(24 * HOUR)
        aggressive_cut = tracker.age_cutoff(168 * HOUR)
        standard = sorted(e for e in ids if formed[e] < standard_cut)
        aggressive = sorted(e for e in ids if formed[e] < aggressive_cut)
        return {
            "activation": await tracker.get_activations_batch(ids),
            "weighted": {e: tracker.compute_activation_with_importance([formed[e]], importance[e]) for e in ids},
            "standard": standard,
            "aggressive": aggressive,
            "standard_low": await tracker.find_low_activation_episodes_with_importance(
                standard, importance, threshold=-2.0, max_prune_fraction=1.0,
            ),
            "aggressive_low": await tracker.find_low_activation_episodes(
                aggressive, threshold=0.0, max_prune_fraction=1.0,
            ),
        }

    for eid in ids:
        wall.t = formed[eid]
        await tracker.record_access(eid)
    wall.t = shutdown
    before = await measure()
    assert before["standard"] == ["ep-day", "ep-old"] and before["aggressive"] == ["ep-old"]  # premise
    assert before["aggressive_low"] == ["ep-old"]  # premise: the aggressive tier would take it
    await tracker.stop()
    await clock.stop()

    wall.t = shutdown + 4 * DAY
    clock = await _boot(ledger, wall, shutdown)
    tracker = ActivationTracker(db_path=str(log), clock=clock)
    await tracker.start()
    try:
        assert clock.boot_stasis == StasisInterval(shutdown, shutdown + 4 * DAY, "session_record")
        assert await measure() == before
        # Premise: on wall-clock time the same resume ages every episode, and the 2-hour one enters the standard tier.
        wall_only = ActivationTracker(db_path=str(log))
        await wall_only.start()
        try:
            aged = await wall_only.get_activations_batch(ids)
            assert all(aged[e] < before["activation"][e] for e in ids)
            assert formed["ep-new"] < wall_only.age_cutoff(24 * HOUR)
        finally:
            await wall_only.stop()
    finally:
        await tracker.stop()
        await clock.stop()


async def test_access_log_retention_counts_vessel_active_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger, log = tmp_path / VESSEL_CLOCK_DB, tmp_path / "activation.db"
    clock = await _boot(ledger, wall, None)
    tracker = ActivationTracker(db_path=str(log), access_max_age_days=1, clock=clock)
    await tracker.start()
    await tracker.record_access("ep-1")
    wall.t = B0 + 10 * HOUR
    await tracker.stop()
    await clock.stop()
    wall.t = B0 + 10 * HOUR + 3 * DAY
    clock = await _boot(ledger, wall, B0 + 10 * HOUR)
    tracker = ActivationTracker(db_path=str(log), access_max_age_days=1, clock=clock)
    await tracker.start()
    try:
        assert await tracker.cleanup_old_accesses() == 0  # 10 h of active age: kept
        wall.t += 15 * HOUR
        assert await tracker.cleanup_old_accesses() == 1  # 25 h of active age: past the one-day bound
    finally:
        await tracker.stop()
        await clock.stop()


async def test_dream_step_12_asks_for_the_vessel_active_cutoff_of_both_tiers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.dreaming import DreamingEngine
    from probos.config import DreamingConfig

    shutdown, resume = B0 + 10 * DAY, B0 + 14 * DAY
    wall = _Wall(B0)
    _freeze_tracker_time(monkeypatch, wall)
    ledger = tmp_path / VESSEL_CLOCK_DB
    clock = await _boot(ledger, wall, None)
    wall.t = shutdown
    await clock.stop()
    wall.t = resume
    clock = await _boot(ledger, wall, shutdown)
    tracker = ActivationTracker(db_path=str(tmp_path / "activation.db"), clock=clock)
    await tracker.start()
    config = DreamingConfig(activation_enabled=True, aggressive_prune_enabled=True)
    router = MagicMock()
    router.all_weights.return_value = {}
    router.get_weight.return_value = 0.5
    router.strengthen.return_value = None
    router.weaken.return_value = None
    trust = MagicMock()
    trust.raw_scores.return_value = {}
    trust.consolidate = AsyncMock(return_value=[])
    memory = AsyncMock()
    episode = Episode(
        user_input="before the stop", timestamp=shutdown - DAY, agent_ids=["agent-001"],
        source="direct", outcomes=[{"intent": "test_intent", "success": True}],
    )
    memory.recent = AsyncMock(return_value=[episode])
    memory.get_stats = AsyncMock(return_value={"total": 1})
    memory.evict_by_ids = AsyncMock(return_value=0)
    memory.get_episode_ids_older_than = AsyncMock(return_value=[])
    engine = DreamingEngine(
        router=router, trust_network=trust, episodic_memory=memory, config=config, activation_tracker=tracker,
    )
    try:
        await engine.dream_cycle()
    finally:
        await tracker.stop()
        await clock.stop()
    asked = [call.args[0] for call in memory.get_episode_ids_older_than.await_args_list]
    assert asked == [
        shutdown - config.prune_min_age_hours * HOUR,
        shutdown - config.aggressive_prune_min_age_hours * HOUR,
    ]


async def test_a_stasis_does_not_age_restored_working_memory_out(monkeypatch: pytest.MonkeyPatch) -> None:
    from probos.cognitive.agent_working_memory import AgentWorkingMemory

    wall = _Wall(B0)
    monkeypatch.setattr("probos.cognitive.agent_working_memory.time", SimpleNamespace(time=lambda: wall.t))
    shutdown = B0 - 4 * DAY
    clock = VesselClock(wall_fn=wall)
    await clock.start(previous_shutdown_wall=shutdown)  # unpersisted: one 4-day stasis, in memory only
    fresh, stale = shutdown - 2 * HOUR, shutdown - 30 * HOUR

    def entry(content: str, ts: float) -> dict[str, object]:
        return {"content": content, "category": "action", "source_pathway": "dm", "timestamp": ts}

    frozen = {
        "recent_actions": [entry("fresh action", fresh), entry("stale action", stale)],
        "conclusions": [
            {"thread_id": "t-fresh", "summary": "fresh conclusion", "timestamp": fresh},
            {"thread_id": "t-stale", "summary": "stale conclusion", "timestamp": stale},
        ],
        "named_buffers": {"duty": {"entries": [entry("fresh duty", fresh), entry("stale duty", stale)]}},
    }

    def kept(with_clock: VesselClock | None) -> list[str]:
        restored = AgentWorkingMemory.from_dict(frozen, stale_threshold_seconds=24 * HOUR, clock=with_clock).to_dict()
        return sorted(
            [e["content"] for e in restored["recent_actions"]]
            + [c["summary"] for c in restored["conclusions"]]
            + [e["content"] for e in restored["named_buffers"]["duty"]["entries"]]
        )

    try:
        # Two hours of active age at the stop: kept at all three sites; thirty hours: past the 24-hour bound.
        assert kept(clock) == ["fresh action", "fresh conclusion", "fresh duty"]
        assert kept(None) == []  # premise: on wall-clock time the 4-day stop drops every entry
    finally:
        await clock.stop()


async def test_phase_four_starts_the_runtime_clock_and_hands_it_to_the_tracker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from probos.cognitive.episodic import EpisodicMemory
    from probos.config import SystemConfig
    from probos.startup.cognitive_services import init_cognitive_services

    wall = _Wall(B0)
    ledger = tmp_path / VESSEL_CLOCK_DB
    earlier = await _boot(ledger, _Wall(B0 - 2 * DAY), None)  # the run that ended two days ago ...
    await earlier.stop()
    (tmp_path / "session_last.json").write_text(json.dumps({"shutdown_time_utc": B0 - 4 * DAY}))  # ... left this stale
    clock = VesselClock(db_path=str(ledger), wall_fn=wall)
    _freeze_tracker_time(monkeypatch, wall)
    em = EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0, eviction_disposition="archive")
    monkeypatch.setenv("PROBOS_SKIP_EPISODIC_MIGRATIONS", "1")
    config = SystemConfig()
    for section in (
        config.self_mod, config.knowledge, config.records, config.orientation,
        config.social_verification, config.consultation, config.expertise, config.archive,
    ):
        section.enabled = False
    config.dreaming.activation_enabled = True
    result = None
    try:
        result = await init_cognitive_services(
            config=config, data_dir=tmp_path, registry=object(), pools={}, llm_client=object(),
            trust_network=object(), hebbian_router=object(), episodic_memory=em, intent_bus=object(),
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
        assert result.lifecycle_state == "stasis_recovery"
        assert clock.boot_stasis is not None and clock.boot_stasis.source == "heartbeat"
        assert result.stasis_duration == 2 * DAY  # not the stale record's 4 days
        assert result.activation_tracker.age_cutoff(HOUR) == B0 - 2 * DAY - HOUR  # the tracker reads the started clock
    finally:
        if result is not None and result.activation_tracker is not None:
            await result.activation_tracker.stop()
        await clock.stop()
        await em.stop()


@pytest.mark.parametrize(("soft", "kept"), [(True, True), (False, False)])
def test_recommissioning_removes_the_ledger_with_the_session_record_and_a_soft_reset_keeps_both(
    tmp_path: Path, soft: bool, kept: bool,
) -> None:
    from probos.__main__ import _cmd_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / VESSEL_CLOCK_DB).write_bytes(b"")
    (data_dir / "session_last.json").write_text("{}")
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    args = argparse.Namespace(
        yes=True, soft=soft, full=False, dry_run=False, wipe_records=False, config=None, data_dir=data_dir,
    )
    config = MagicMock()
    config.knowledge.repo_path = str(knowledge)
    config.archive.enabled = False  # as tests/test_reset_integration.py: the tier loop, not the promotion
    with patch("probos.__main__._load_config_with_fallback", return_value=(config, None)):
        with patch("probos.__main__._default_data_dir", return_value=data_dir):
            assert _cmd_reset(args) == 0
    assert (data_dir / VESSEL_CLOCK_DB).exists() is kept
    assert (data_dir / "session_last.json").exists() is kept
```

| Done-when of #1927 | Test |
|---|---|
| A 4-day stasis leaves activation and both prune eligibilities unchanged | `test_a_four_day_stasis_...`, `test_dream_step_12_...` (Step 12 seam), `test_phase_four_...` (boot seam) |
| Two stases in a row | `test_two_stases_in_a_row_...`, `test_wall_cutoff_...` |
| A resume with no clean shutdown record | `test_a_resume_with_no_clean_shutdown_record_...`, `test_a_clean_stop_bounds_..._missing`, `test_phase_four_...` |
| Stasis does not age working memory (added 2026-12-02) | `test_a_stasis_does_not_age_restored_working_memory_out` (the `finalize.py` seam is M24: review only) |
| The shutdown step census accepts the new step | `tests/test_issue1419_failed_start_rollback.py` (P-T1419-1), in the focused command |

## 8. Checks and mutation table

**Focused command** (Builder, after each phase):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1018_vessel_clock.py tests/test_ad567d_dream_provenance.py tests/test_ad593_pruning_acceleration.py tests/test_ad1340_s2b_restore.py tests/test_ad1340_s1_erasure.py tests/test_ad1340_s1_eviction.py tests/test_ad1340_s2a_lookup_route.py tests/test_ad873_episode_decay.py tests/test_ad1156_plan_mode_learning.py tests/test_ad611_memory_graph.py tests/test_bf938_ad607_binding.py tests/test_ad600_transactive_memory.py tests/test_reset_integration.py tests/test_bf902_fts_reconciliation.py tests/test_ad1256_store_registry.py tests/test_ad1265_backup_coverage.py tests/test_issue1419_failed_start_rollback.py tests/test_bf598_shutdown_idempotency.py tests/test_bf141_session_record.py tests/test_temporal_context.py tests/test_agent_working_memory.py tests/test_bf125_working_memory_desync.py tests/test_bf127_crew_only_wm_persistence.py tests/test_ad669_conclusion_sharing.py tests/test_ad1270_working_memory_cognition.py tests/test_bf235_stale_identity_cache.py tests/test_ad1346_admission_store_census.py tests/test_bf1017_alert_persistence.py tests/test_ad1378_s2_config.py tests/test_ad1340_s1_restore_reset.py tests/test_ad598_importance_scoring.py tests/test_ad568d_cognitive_proprioception.py tests/test_ad645_phase3_metacognitive.py tests/test_ad1343_stop_crossing.py tests/test_dreaming.py tests/test_persistent_identity.py tests/test_skill_agent.py tests/test_task_scheduler.py tests/test_issue1452_stop_leftovers.py tests/test_ad1240_workspace_result_lifecycle.py -q -n 0 -p no:randomly
```

This is also the main session's consolidated focused check on the frozen candidate (`engineering-principles.md:47` form).

**How the focused set is built (added after the first broad gate).** The focused set is built by text search, not by imports. For each changed or added class, function and attribute owner, search `tests/` (and `src/`, `scripts/`) for its name as text. Read every hit that constructs, calls or fakes the owner, including `Cls.__new__`, `object.__new__(Cls)`, `MagicMock(spec=Cls)`, `SimpleNamespace` stand-ins and fakes assigned by hand to an attribute (`obj._x = fake`). The set is every touched test file, plus every file with a test that calls a changed member or reads the changed clock (found by that reading, A20a to A20c, and by the per-test call measurement of A20f), plus the files whose tests check what the changed shutdown step leaves behind or which branch of its guard runs (A20f names them). Files that reach a changed line only by building, starting or stopping a real runtime or clock run the new lines without checking them: A20f counts them (87 start and stop a real clock, 8 build one and call nothing else, 2 build and start one without stopping it; two of the 87 are in the command because their tests check the shutdown step) and leaves the rest to the broad gate. Hits that only mention the name (census rows, imports, mocks with no spec) are listed and excluded with a reason. Section 17, rows A20a to A20f, is that census for this change. This command is the quick check of the immediate consumers, not a complete one: a real runtime reaches the new lines through Phase 4 and the shutdown, so no text search can list every test that runs them, and the broad gate is the complete check. The first version of this command was built from the imports of the changed modules, which missed `tests/test_ad598_importance_scoring.py`: it imports `ActivationTracker` only inside its tests and builds it with `__new__`, so the first broad gate was the first run to execute it. The same census found two more files that call the changed `AgentWorkingMemory.from_dict` (A20b); the command holds them too. The per-test measurement (A20f) found five files whose tests read the clock through a real runtime and two whose tests check the shutdown step; the command holds those seven too.

**Preflight checks** (Builder, Phase 2 end):

```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check
```

The store registry must report one more declaration than base and the same undeclared/baselined counts.

**Mutation table:** run in Phase 3; this is the campaign of record. Each mutant is a single-line anchor, replaced in place with a `.mutbak` sibling and restored in `finally`. Kill command: `pytest tests/test_bf1018_vessel_clock.py -q -n 0 -p no:randomly`. Run the unmutated baseline first. An anchor that is not found is INERT, not killed.

| # | File | Anchor (occurrence) | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| M1 | activation_tracker.py | `            age = now_active - self._clock.to_active(t_access)` (1st) | `            age = now - t_access` | activation unchanged by stasis | four_day |
| M2 | activation_tracker.py | same line (2nd) | `            age = now - t_access` | importance formula too | four_day (`weighted`) |
| M3 | activation_tracker.py | `        return self._clock.wall_cutoff(min_age_seconds, now)` | `        return now - min_age_seconds` | tier cutoffs on active age | four_day, step_12, retention, phase_four |
| M4 | dreaming.py | `                _standard_cutoff = self._activation_tracker.age_cutoff(self.config.prune_min_age_hours * 3600)` | `                _standard_cutoff = time.time() - (self.config.prune_min_age_hours * 3600)` | Step 12 standard tier | step_12 |
| M5 | dreaming.py | the `_aggressive_cutoff = self._activation_tracker...` line | `time.time() - (...)` form | Step 12 aggressive tier | step_12 |
| M6 | activation_tracker.py | `        cutoff = self.age_cutoff(self._access_max_age_days * 86400)` | `        cutoff = time.time() - (self._access_max_age_days * 86400)` | retention | retention |
| M7 | vessel_clock.py | `            begin, source = max(marks)` | `            begin, source = min(marks)` | later mark wins (crash) | no_clean_shutdown, phase_four |
| M8 | vessel_clock.py | `                begin = self._ends[-1]  # never count a recorded stasis twice` | `                begin = begin  # never count a recorded stasis twice` | no double count | mark_never_reaches |
| M9 | vessel_clock.py | `            if begin < now:` | `            if True:` | no interval past now | mark_never_reaches (skew) |
| M10 | vessel_clock.py | `            stasis += wall_ts - self._starts[i]  # inside a stasis: active time stood still` | `            stasis += 0.0` | flat inside a stasis | wall_cutoff |
| M11 | vessel_clock.py | `        i = bisect.bisect_left(self._active_starts, active_ts)` | `bisect_right` | earliest-wall inverse | wall_cutoff |
| M12 | vessel_clock.py | `            await self._write_mark()` (2nd, in `_heartbeat_loop`) | `            pass` | heartbeat persists | no_clean_shutdown |
| M13 | vessel_clock.py | `            await self._write_mark()` (1st, in `stop`) | `            pass` | final mark at stop | clean_stop_..._missing |
| M14 | cognitive_services.py | `                clock=vessel_clock,` | `                clock=None,` | tracker gets the runtime clock | phase_four |
| M15 | cognitive_services.py | `            stasis_duration = boot_stasis.seconds` | `            stasis_duration = stasis_duration` | orientation stasis from the clock | phase_four |
| M16 | __main__.py | `            "vessel_clock.db",` | `            "vessel_clock.db.unused",` | tier 2 deletes the ledger | recommissioning[False] |
| M17 | runtime.py | `            vessel_clock=self.vessel_clock,` | removed | runtime passes the persistent clock | **not unit-killed**; review + live check L1 |
| M18 | shutdown.py | `            await _vessel_clock.stop()` | `            pass` | final mark and handle release | **not unit-killed**; review + live check L2 |
| M19 | vessel_clock.py | `                        interval.start_wall, interval.end_wall, interval.source, last_alive,` | `                        interval.start_wall, interval.end_wall, interval.source, None,` | the row keeps the heartbeat mark | no_clean_shutdown |
| M20 | vessel_clock.py | `                        None if previous_shutdown_wall is None else float(previous_shutdown_wall), now,` | `                        None, now,` | the row keeps the session mark | no_clean_shutdown |
| M21 | agent_working_memory.py | `            return now - timestamp if clock is None else clock.active_elapsed(timestamp, now)` | `            return now - timestamp` | working-memory age on the clock | working_memory |
| M22 | agent_working_memory.py | `            age = _age(raw_conclusion.get("timestamp", 0))` | `            age = now - raw_conclusion.get("timestamp", 0)` | conclusions too | working_memory |
| M23 | agent_working_memory.py | `                age = _age(raw.get("timestamp", 0))` (2nd, named buffers) | `                age = now - raw.get("timestamp", 0)` | named buffers too | working_memory |
| M24 | finalize.py | `                        clock=runtime.vessel_clock,  # BF-1018: a stasis does not age working memory` | removed | the restore gets the runtime clock | **not unit-killed**; review |
| M25 | vessel_clock.py | `            finally:` | `            except Exception:` | a cancelled stop still closes the handle | cancelled_stop |
| M26 | vessel_clock.py | `        previous_shutdown_wall = _finite(previous_shutdown_wall)  # a corrupt record never reaches the ledger` | removed | a supplied non-finite mark is dropped | non_finite_mark |
| M27 | vessel_clock.py | `            last_alive = _finite(await self._load())` | `            last_alive = await self._load()` | a loaded non-finite mark is dropped | non_finite_mark |
| M28 | vessel_clock.py | `            mark = _finite(self._wall_fn())` | `            mark = float(self._wall_fn())` | a heartbeat never writes a non-finite time | non_finite_wall_time |
| M29 | vessel_clock.py | `        now = _finite(self._wall_fn())` | `        now = float(self._wall_fn())` | `start()` refuses a non-finite wall time | non_finite_wall_time |

Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing test.

## 9. Builder phases (about 150 tool calls each at most; checkpoint after each operation)

**Phase 1 (S1, about 60 calls)**
1. **Preconditions.**
   - `git rev-parse HEAD`, and `git diff --stat HEAD` showing only this contract.
   - Each section 6 SEARCH matches exactly once.
   - Glob `tests/test_bf1018*` and `src/probos/substrate/vessel_clock.py` return nothing.
2. **CREATE `src/probos/substrate/vessel_clock.py`.**
   - Checkpoint: 296 lines (`wc -l`), parses, and exactly 14 direct methods in `VesselClock` (srp limit 15).
3. **CREATE `src/probos/substrate/storage_declarations.py`.**
   - Checkpoint: 41 lines, and its imports are only `__future__` and `probos.storage.declarations`.
4. **P-SR-1.**
   - Checkpoint: `git diff --stat` shows `storage/registry.py | 1 +`.
5. **CREATE `tests/test_bf1018_vessel_clock.py`.**
   - Checkpoint: `pytest --collect-only -q` lists 19.
6. **Run the clock subset:** `pytest tests/test_bf1018_vessel_clock.py -k "first_boot or two_stases or no_clean_shutdown or clean_stop or mark_never or unpersisted or wall_cutoff" -q -n 0 -p no:randomly`.
   - Expected: 7 passed.

**Phase 2 (S2, about 90 calls)**
1. Apply the P-items one at a time, each followed by `git diff --stat <file>` (expected insertions/deletions in brackets):
   - P-AT-1 (+2), P-AT-2 (+4), P-AT-3 (+2/-1), P-AT-4 (+2/-1), P-AT-5 (+11/-2);
   - P-DR-1 (+2/-1), P-DR-2 (+2/-1);
   - P-T567-1 (+3);
   - P-T598-1 (+1), P-T598-2 (+1), P-T598-3 (+1);
   - P-CS-1 (+1), P-CS-2 (+1), P-CS-3 (+7), P-CS-4 (+18);
   - P-RT-1 (+2), P-RT-2 (+5);
   - P-SD-1 (+9), P-T1419-1 (+1), P-SC-1 (+1), P-SC-2 (+2/-2);
   - P-MN-1 (+2), P-MN-2 (+1);
   - P-WM-0 (+1), P-WM-1 (+1), P-WM-2 (+7/-2), P-WM-3 (+1/-1), P-WM-4 (+1/-1);
   - P-FN-1 (+1).
2. **Check the tracker's method count:** `ActivationTracker` has exactly 15 direct methods.
3. **Run the focused command** (section 8). Expected: all green, with 19 passed in the new file.
4. **Run the preflight checks** (section 8).

**Phase 3 (mutation and trackers, about 60 calls)**
1. **Mutation campaign** M1-M16, M19-M23 and M25-M29 (section 8). Restore every file and confirm with `git diff --stat` that it matches the end of Phase 2.
2. **Trackers.** P-T1 and P-T2. Then `gen_ad_ledger.py`, then `gen_ad_ledger.py --check`, then `git diff --check`.
3. **Stage** the section 4 paths by name.
   - Checkpoint: `git diff --cached --stat` lists exactly 21 files (17 code, 4 trackers) and no file with more than 200 deletions.
4. **Stop** and report: the mutation table filled in, the focused output, the preflight output, and the readings and leftovers (section 5).

## 10. Gate (main session only)

One gate for the issue, after the review's findings are repaired.

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command (the consolidated focused check) on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label bf-1018` against the staged candidate, repair every cheap failure it reports, then make both commits locally (section 4).
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md` (`:163`, "not in effect" at `c2174fbd`). While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label bf-1018 --receipt logs/gates/bf-1018.receipt.json`, without `--workers` (the wrapper's default, 12, `run_test_gate.py:115`; **Gate workers**). Once it does, add `--select` as **Selected gate** says.
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge` (**Nightly merge freeze**); exit 3 means this PR waits.

Any change after the gate invalidates it. This change writes `PROGRESS.md`, `DECISIONS.md` and the ledger pair, so a move of main into any of them, or under `src/`, `tests/` or `scripts/`, after the gate means gating the merged head again (**Base move after a gate**).

## 11. Review (one round, `git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With an empty ledger every changed computation returns exactly what it returned before.
- `to_active` is non-decreasing and `wall_cutoff`'s `<` matches strict active age.
- `start()` writes the interval and the mark in one commit, and never overlaps a recorded interval.
- `stop()` is safe before `start()` and when called twice, and always closes the handle, also when the stop is cancelled in its final write (a non-daemon aiosqlite worker must not outlive shutdown, `shutdown.py:573-575`).
- No NaN or infinite value is persisted: a supplied or loaded mark is dropped, `start()` refuses a non-finite wall time, and a heartbeat skips one.
- The heartbeat task is stored and cancelled.
- No `DELETE` in `vessel_clock.py`; each new row's `heartbeat_wall` and `session_shutdown_wall` are the two marks `start()` chose between.
- The tracker and `AgentWorkingMemory.from_dict` still read wall time from their own module's `time.time()`; with `clock=None`, `from_dict` returns what it returned before.
- `finalize.py` passes `runtime.vessel_clock` to the AD-573 restore (M24 is not unit-killed).
- Every test that builds an owner of a changed name without its `__init__` (`Cls.__new__`, `object.__new__(Cls)`, `MagicMock(spec=Cls)`, `SimpleNamespace`, a fake set by hand on `_activation_tracker`) either sets what the changed code reads (`_clock` on a tracker) or never reaches a changed line; the census is section 17, A20a to A20f; the focused command holds the consumer files it names, and the files that only run the runtime lifecycle are counted in A20f and covered by the broad gate.
- Every `with steps(...)` in `shutdown()` is listed in the rollback census (`tests/test_issue1419_failed_start_rollback.py:1167-1219`), and the new step passes the object whose `stop()` it awaits.
- The consumers that must accept the change: dream Step 12 (`dreaming.py:1669-1739`); `runtime._stasis_duration` in the orientation (`finalize.py:4447`), the stasis announcement (`:6712-6717`), the status (`runtime.py:2433`), the proactive context (`proactive.py:1918-1919`) and the lesson service (`finalize.py:482`, which needs only `> 0`, and gets it when the session record reports a stasis and either the clock recorded an interval or the record's own value is positive); the AD-573 restore (`finalize.py:6753-6790`); the AD-1346 store census (`tests/test_ad1346_admission_store_census.py:98-117`), which must list `substrate/vessel_clock.py` as a System row; and AD-628i's drill calendar through the section 3 contract.
- Shutdown order at the base: the session record (`shutdown.py:1062-1083`), then BF-1017 S4's Bridge Alert `save_state()` (`:1698-1704`; not a `steps(...)` step, skipped in a rollback), then the activation tracker (`:2030-2034`), then the clock (P-SD-1). Nothing in between reads the clock; its final mark is the last of the three writes.

High-risk (memory lifecycle): also run the Copilot `Diff Reviewer`.

## 12. PR body

> BF-1018: crew memory ages on vessel-active time, so a stasis no longer ages pre-stasis episodes into Step 12's prune tiers (`Refs #1927`). New `VesselClock` (Substrate) with an append-only stasis ledger; `ActivationTracker`, both Step 12 age tiers, access-log retention and AD-573's working-memory restore (its keep or drop test) convert to active age; stored times stay wall-clock. Tests: `tests/test_bf1018_vessel_clock.py` (19). Review: <rounds and outcome>. Size findings: <n> (each named: deleted in round <k>, deleted without re-review, or filed). Gate: `bf-1018`, <full, without `--select` | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/bf-1018.receipt.json` (a selected run writes `bf-1018.selected.receipt.json`). **The Captain restarts the vessel after the merge.** Live checks after that restart: L1, `vessel_clock.db` exists in the data directory with one `vessel_alive` row and one `stasis_interval` row (the restart: `source` `session_record`, `heartbeat_wall` NULL, `session_shutdown_wall` equal to the record's `shutdown_time_utc`), and the boot log shows `BF-1018: vessel-active clock recorded a stasis of`. L2, after the next clean stop and start, the new row's `source` is `heartbeat` and its `start_wall` is within 60 s after its `session_shutdown_wall`; if that stop hit `__main__`'s 10 s `stop()` timeout (`__main__.py:777`, `:1063`) before the clock's step, a `session_record` row with `start_wall` equal to `session_shutdown_wall` is correct, and L2 waits for a stop that completes. L3, the archive rows in the first hour after resume (`episode_archive.db`, reasons `activation_decay*`) match ordinary running (2-5 per hour on 2026-11-29), not hundreds, and the crew's orientation counts still hold an hour after resume. The restore of the 2,532 archived episodes is the Captain's decision; the proposal is on #1927. #1927 stays open for L3 and that decision.
>
> 🤖 Generated with [Claude Code](https://claude.com/claude-code)

### What the build exposes for the restart series (#1927, comment 7252921589)

The Captain's three open questions there (who reads the vessel's data after each boot; that the commitment starts at 2026-11-29 08:08:39Z, on today's code first; the 24 h middle/long boundary) are about reading, not building. The build owes the series only this:
- **The row is the record.** Section 2 of the pre-registration says the row "records both" the clock's final mark and `shutdown_time_utc`. The 2026-11-29 schema did not; `heartbeat_wall` and `session_shutdown_wall` now make it true. The reader's clean-stop test and D then come from one row, even after the next shutdown has rewritten `session_last.json`.
- **Names are frozen.** The table and column names in section 3, and the log line, are what the pre-registration's section 8 queries; a rename would break a protocol that cannot change once a covered restart has happened.
- **The first post-merge boot** writes a `session_record` row with `heartbeat_wall` NULL (no mark exists yet), and its revision starts the "post" code segment (it changes `activation_tracker.py` and the Step 12 block). Nothing else to build.
- **The 24 h boundary** is `prune_min_age_hours`, which this change does not touch (no config change).
- **No read tool.** The series reads with `sqlite3` in `mode=ro` (its section 8); the build adds no reader and nothing that writes the data directory outside the runtime.

## 13. What this does not change

- **Working-memory readers of age, left for a follow-up issue.** Only the restore's keep or drop test (`AgentWorkingMemory.from_dict`) reads the clock. Two other readers still measure wall time:
  - `get_active_conclusions` and `render_conclusions`: a 30 minute window on `now - conclusion.timestamp`, so a conclusion the restore kept is not shown to sibling threads once it is older than that in wall time. At the base the same conclusion was hidden, or dropped by the 24 hour bound, so nothing gets worse;
  - `MemoryMetabolism.decay` (AD-670): a 3600 s half-life on `now - entry.timestamp`, so with `working_memory.cognition_enabled` (default false) the first metabolism tick after a restore can forget entries the restore kept.
  The entry age display (`WorkingMemoryEntry.age_seconds`) is a display time and stays on wall time too.
- **Recall ranking, left for a follow-up issue:**
  - recency weights (`episodic.py:3454`, `:3926`, `:5044`);
  - AD-873 strength age (`:2687`);
  - AD-574 review times (`dreaming.py:1627`);
  - AD-541c retrieval practice (`retrieval_practice.py:211`, `:297`);
  - the orientation's birth age (`orientation.py:216`).
  None of these removes memory from recall.
- **Unrelated `time.time()` uses in `dreaming.py`:** `:1809` (cycle id), `:1963`, `:2026`, `:2078`, `:2112`, `:2174`, `:2233`, `:2314`, `:2370`, `:2385`, `:2447`, `:2559` and `:3133` (degradation and lookback bookkeeping). Not memory age.
- **Display and audit times are not converted:** `record_access` stored times, `episode.timestamp`, working-memory entry timestamps, `session_last.json` and its writers (`shutdown.py:1049-1083`, `__main__.py:754-772`, `:1041`).
- **AD-1378 S2 (merged since the draft):** the lesson service, its recordings and its idle and maximum minutes stay as built. Its boot `reconcile()` closes every lesson left open regardless of age (`skills/violin/lesson.py:2008-2020` at `c2174fbd`), so a stasis ages nothing there; it reads `_stasis_duration` only as `> 0` (section 3).
- **Other files left alone:** `config/system.yaml`, `config.py`, `drill_calendar.py`, `limdu.py`, `training_officer.py` (AD-628i), `drift_detector.py` (BF-1019), `agentic_dispatch.py`, `proactive.py`, `cognitive_agent.py`, `bridge_alerts.py`, `bridge_alert_state.py`, `skill_framework.py`, `skills/nature.py`, `skills/violin/*`, `episodic.py` (its AD-1340 ERASE path builds an `ActivationTracker` only to delete rows, `episodic.py:1353-1357`, and needs no clock).
- **No restore code, no archive notice, no post-resume guard.**
- **Queue overlaps, checked against the files read on 2026-12-07 (base `c2174fbd`):**
  - Merged since `374c7d61` into files this change edits: BF-1017 S4 (#1909: `shutdown.py` `save_state()` at `:1698-1704`; `__main__.py` tier 3 `bridge_alert_state.json`), AD-1378 S2b (`finalize.py` lesson wiring and the skill nature ledger; `__main__.py` nature directories; `runtime.py` two read-only properties) and #1905 C3 (`finalize.py` identity-resolver default). Every SEARCH still matches once at `c2174fbd` (orchestrator's oracle, `oracle-rev3-main-c2174fbd.json`).
  - No open pull request (`gh pr list --state open`, 2026-12-07: none). AD-1394 and AD-1393 S1 build after this.
  - BF-1019 (#1930) consumes this clock: sequence it after this PR.
  - AD-628i comes next and edits the drill calendar block, now `runtime.py:3645-3730`, which is not touched here.

## 14. Tracking

- `PROGRESS.md` (P-T1).
- `DECISIONS.md` (P-T2: the clock choice, and the restore left to the Captain).
- The ledger pair (regenerated).
- `docs/development/roadmap.md`: no row. Its bug tracker holds no BF-1000 to BF-1017 rows (Absence A11).

## 15. Acceptance criteria

- The 19 new tests pass, and every focused file stays green.
- The preflight checks are green.
- M1-M16, M19-M23 and M25-M29 are KILLED; M17 and M18 are covered by review and live checks L1/L2, M24 by review.
- The PR body states `Size findings: <n>`.
- No file outside section 4 changed; `config/system.yaml` is untouched.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-07, main `c2174fbd`)

How: `git diff --stat 374c7d61 c2174fbd` over every file a block touches or a claim cites, then a re-read of each changed file at its cited range. Changed: `runtime.py` (+13: `_qual_skill_bridge` `:1219`, two properties `:2342-2352`), `startup/shutdown.py` (14 lines: docstring `:963-966`, `save_state()` `:1698-1704`), `__main__.py` (82 lines), `startup/finalize.py` (80 lines), `PROGRESS.md` and `DECISIONS.md` (94 commits), `engineering-principles.md` (+2/-1), `scripts/run_test_gate.py` (AD-1391). Unchanged, so their cites hold as at `374c7d61`: `activation_tracker.py`, `dreaming.py`, `episodic.py`, `cognitive_services.py`, `agent_working_memory.py`, `storage/registry.py`, `storage/declarations.py`, `sqlite_factory.py`, `config_models/cognition.py`, `check_architecture_principles.py`, `check_store_registry.py`, `gen_ad_ledger.py`, `architecture-baseline.yaml`, `tests/test_ad567d_dream_provenance.py`, `tests/test_issue1419_failed_start_rollback.py`, `tests/fixtures/ad1346_store_census.py`, `tests/test_ad1346_admission_store_census.py`, `tests/fixtures/runtime_lifecycle.py`. The orchestrator's oracle applied all 27 section 6 and 7 edits to `f27d46aa` and to `c2174fbd`; each SEARCH matched once. P-SC-1 and P-SC-2 are new in this revision and were checked by reading against the live files.

| Claim | Location at `c2174fbd` |
|---|---|
| Tracker imports, `__init__`, `connection_factory`; both formulas; batch `now`; retention; 14 direct methods | `cognitive/activation_tracker.py:18-25`, `:55-67`, `:135-143`, `:166-176`, `:215`, `:291-296` (file unchanged); P-AT-5's `age_cutoff` is the 15th, the limit |
| srp limits, db-connect, unowned-task, layer ranks; baselined rows | `scripts/check_architecture_principles.py:187-188`, `:191-192`, `:559-569`, `:651-677`, `:937-945`, `:1135-1139`; `architecture-baseline.yaml:50-53`, `:357-360`, `:536-539`, `:879-882` (unchanged) |
| Layer test | `tests/test_layer_boundaries.py:16-27`, `:164`: `storage` is not a mapped layer, so the clock's lazy `probos.storage.sqlite_factory` import is no violation |
| Step 12; strict `$lt`; eviction deletes access history; restore | `cognitive/dreaming.py:1669-1671`, `:1693`, `:1704-1707`, `:1729`, `:1627`; `episodic.py:3347-3361`, `:2883-2886`, `:3148-3191` (unchanged) |
| Lifecycle detection; tracker wiring | `startup/cognitive_services.py:612-631` (`:625` wall-clock stasis, `:627` the AD-502 line), `:342-358` (`ActivationTracker(` `:348`), `:796-823`, imports `:16-18`, signature `:236-238` (unchanged) |
| Runtime fields; Phase 4 call; Phase 5; finalize; drill calendar; status | `runtime.py:1603-1605`; `cog = await init_cognitive_services(` `:3071`; `:3108-3110` (`_stasis_duration` `:3109`); Phase 5 `:3282`; `finalize_startup` `:3752`; `tool_registry` `:3478`; drill calendar `:3645-3730`; status `:2433` |
| `_stasis_duration` readers | `finalize.py:482` (lessons, `> 0`), `:4447` (orientation), `:6713` (announcement); `proactive.py:1918-1919`; `runtime.py:2433` |
| AD-573 restore | `finalize.py:6753-6790` (`stale_hours` `:6761`, `from_dict` `:6772-6775`); `agent_working_memory.py:993-1078` (unchanged) |
| Shutdown | session record `startup/shutdown.py:1051-1085` (write `:1083`); drop-every-reference `:974-975`; Bridge Alert `save_state()` `:1698-1704` (no `steps(...)`, skipped in a rollback, `getattr` for an upgrade stop); tracker stop `:2030-2034`; `_cancel_knowledge_store_commit` `:890-908`; non-daemon worker `:574` |
| `stop()` timeout | `__main__.py:777`, `:1063` (`asyncio.wait_for(runtime.stop(...), timeout=10)`) |
| Shutdown step census | `tests/test_issue1419_failed_start_rollback.py:1167-1219`, `:1435-1439`, `:1499`, `:1518` (unchanged); `save_state()` needs no row |
| AD-1346 SQL-write census | `tests/fixtures/ad1346_store_census.py:37-44` (write starts), `:113` (`STORE_WRITE_FILES`), `:178` (`substrate/event_log.py`); `tests/test_ad1346_admission_store_census.py:98-117` (`:109` every file is a row; `:112` System 66; `:113` 79 files). The clock's CREATE holds three write strings (this contract's S1, `INSERT INTO stasis_interval`, `INSERT INTO vessel_alive`, `UPDATE vessel_alive SET`) |
| Other AD-1346 censuses not reached | file writes (`tests/test_ad1346_admission_file_write_census.py:167`, 78 files): the CREATE has no `open`, `write_text`, `unlink` or `mkdir`; store family (`test_ad1346_admission_store_family_census.py:127-201`): ChromaDB and JetStream only |
| `__main__` | stale-record comment `:757` (writer `:755-773`); second writer `:1034-1044`; `RESET_TIERS` `:2793`, tier 2 `:2808`, tier 3 `:2826`; `_file_purpose` `:2904` (session record `:2907`); `_cmd_reset` `:3101` |
| Reset-target readers | `tests/test_ad1340_s1_restore_reset.py:293-296`; `tests/test_ad1378_s2_config.py:87-89`, `:115-128` (`vessel_clock.db` lacks the `lesson-` prefix, so it is refused); `tests/test_ad1378_s2b_nature.py:835-838`; `tests/test_bf1017_alert_persistence.py:553` |
| BF-1017 shutdown test | `tests/test_bf1017_alert_persistence.py:494-544`: `shutdown()` on `BareRuntime`, no `vessel_clock`; P-SD-1's `getattr` skips |
| Lesson service | `skills/violin/lesson.py:768-771` (`_stasis_before`, `stasis_s > 0`), `:2008-2020` (`reconcile` closes every open lesson) |
| Declarations, registry, factory, backup, store-registry tests, test templates, source scans, monkeypatch | as at `374c7d61`: `storage/registry.py:62-63`; `storage/declarations.py:113-179`; `check_store_registry.py:28-57`; `sqlite_factory.py:12-42`; `clinical_notes_store.py:102-122`; `test_ad1265_backup_coverage.py:77-121`; `test_ad1256_store_registry.py:539-555`, `:623-626`; `test_ad1340_s1_erasure.py:1029-1102`; `test_ad593_pruning_acceleration.py:134-198`, `:282-283`; `test_ad567d_dream_provenance.py:385-418`; `test_reset_integration.py:35-60`; `test_bf902_fts_reconciliation.py:280-293`; `test_ad1340_s2b_restore.py:644` (all unchanged) |
| Gate and focused command | `engineering-principles.md:48`; `run_test_gate.py:115` (`DEFAULT_WORKERS`), `:1192-1228` (preflight specs); `orchestrator.agent.md:163` (Selected gate status: not in effect) |
| Status words; why subjects carry no token | `scripts/gen_ad_ledger.py:127-131`, `:41-44` |

## 17. Absence Verified (rerun 2026-12-07 at `c2174fbd`; A20a to A20e at `f18ca79e`, main when the build started; A20f at the candidate `860847e0` with the P-T598 repair)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | Nothing outside `drill_calendar.py` calls `list_due_drills`, `execute_drill` or `mark_missed` | Grep `DrillCalendar\|schedule_drill\|mark_missed\|list_due_drills\|execute_drill\|drill_calendar\|get_drill\|list_drills_for_agent` in `src/probos`, count | `drill_calendar.py` 7, `training_officer.py` 5, `limdu.py` 5, `runtime.py` 5 (`:3647`, `:3692`, `:3693`, `:3705`, `:3725`), `holodeck/scenarios.py` 1: same files and counts | yes (A2: `training_officer.py` unchanged) |
| A3 | No stasis reference in the memory or drill modules | Grep `(?i)stasis` in `src/probos/cognitive`, count | 7 files: `agent_working_memory` 4, `cognitive_agent` 1, `emergent_detector` 10, `orientation` 40, `source_governance` 9, `working_memory_cognition` 1, `working_memory_store` 1; none in `activation_tracker`, `dreaming`, `drill_calendar`, `limdu` | yes |
| A4 | No clock to reuse | Grep `vessel_clock\|VesselClock\|age_cutoff\|vessel-active\|active_time` in `src` | 0 | yes |
| A5 | Step 12 is the only decay eviction | Grep `evict_by_ids\(` in `src/probos` | `dreaming.py:1693,1729`; `knowledge/erasure.py:375`; `memory_probes.py:81`; def `episodic.py:3294` | yes |
| A6 | Only Step 12 asks for age candidates | Grep `get_episode_ids_older_than` | `dreaming.py:1671,1707`; def `episodic.py:3347`; log `:3363` | yes |
| A7 | No test patches the time of dreaming or cognitive_services | Grep `dreaming\.time\|cognitive_services\.time\|patch\(.*cognitive_services\|agent_working_memory\.time\|activation_tracker\.time` in `tests` | `test_ad1340_s2b_restore.py:644`; `test_ad669_conclusion_sharing.py:92,103` | yes |
| A8 | DreamingEngine gets a tracker in few places | Grep `activation_tracker=` in `tests` | `test_ad1156_plan_mode_learning.py:577`; `test_ad567d:416,574`; `test_ad873:452,479` | yes |
| A9 | Direct `init_cognitive_services` callers | Grep `init_cognitive_services\(` in `tests`, count | `test_ad1340_s1_erasure.py` 2, `test_ad600_transactive_memory.py` 1, `test_bf938_ad607_binding.py` 2 | yes |
| A10 | No name collision | Glob `tests/test_bf1018*`, `src/probos/substrate/*declaration*`, `src/probos/substrate/*clock*`, `prompts/bf-1018*` | none for each | yes |
| A11 | Roadmap holds no recent BF rows | Grep `BF-10[0-4][0-9]` in `roadmap.md`, count | 0 | yes |
| A12 | db-connect callees | `check_architecture_principles.py` unchanged since `374c7d61` (`:191-192`) | `{"sqlite3.connect","aiosqlite.connect"}` | yes |
| A13 | The only other `ActivationTracker` computes no age | Grep `ActivationTracker\(` in `src/probos` | `cognitive_services.py:348`; `episodic.py:1355` | yes |
| A14 | Code since `374c7d61` adds no wall-clock age over memory | `git diff --stat 374c7d61 c2174fbd -- src/probos` (37 files; none of `episodic`, `dreaming`, `activation_tracker`, `agent_working_memory`, `working_memory_store`, `cognitive_services`, `drill_calendar`, `drift_detector`, `skill_framework`); Grep `time\.time\(\)\|monotonic\(\|older_than\|max_age\|expire\|evict\|prune\|decay\|stasis\|timedelta\(` in `src/probos/skills`, `bridge_alert_state.py`, `cognitive/dm/earlier_lookup.py`, `tools/read_record_tool.py`; added lines of `proactive`, `oracle_service`, `records_store`, `semantic`, `ward_room_router`, `cognitive_agent`, `agentic_dispatch`, `bridge_alerts` grepped the same way | skills: lesson in-run expiry, `skill.py:270` row id, `qualification.py:180,191` timestamps, `skill.py:40` `decay_rate_days` (A16); `read_record_tool.py:156,225` latency; added lines: BF-1009 `started = time.time()` only | yes |
| A15 | Unconverted memory-age consumers are those in section 13 | as A3, plus `cognitive_agent.py:10372` (confabulation pattern, moved from `:10352`) | unchanged from 2026-12-02 | yes |
| A16 | Skill decay is dormant | Grep `check_decay\(` in `src/probos` | def `skill_framework.py:1514` only | yes |
| A17 | Bridge Alert state is wall-clock by design, not memory | `git diff 374c7d61 c2174fbd -- src/probos/bridge_alerts.py`, added lines with `wall\|_now\(\|clean_period` | `wall_clock` injection; `bridge_alert_state.encode/load(wall_now=..., mono_now=...)` | yes (not converted) |
| A18 | The new shutdown step needs no census row and is not between the tracker and the clock | Grep in `shutdown.py` | `save_state()` `:1698-1704` without `steps(...)`; tracker stop `:2030-2034`; `test_issue1419` unchanged | yes |
| A19 | The clock adds no write that the file-write census counts | Grep `mkdir\|write_text\|write_bytes\|open\(\|os\.replace\|unlink` in this contract's S1 CREATE text | none (hits only in section 7 tests) | yes |
| A20a | The only `ActivationTracker` built without its `__init__` is in `tests/test_ad598_importance_scoring.py`. A13 searched `ActivationTracker\(` in `src` and A8 the keyword `activation_tracker=` in `tests`: both too narrow | At `f18ca79e`: `git grep -n -E "ActivationTracker\.__new__\|object\.__new__\(ActivationTracker\|spec=ActivationTracker\|ActivationTracker\(" -- src tests scripts`; `git grep -n -i -E "activation_?tracker" -- tests` (95 hits in 30 files, 17 of them outside the first candidate's focused command); every hit read | `__new__`: `test_ad598_importance_scoring.py:253`, `:269`, `:286` (all in `TestActivationWithImportance`; `:253` and `:269` call `compute_activation_with_importance`, which reads `self._clock`, so P-T598-2 and P-T598-3 set it; `:286` replaces `get_activations_batch` and never reads it); no `object.__new__`, no `spec=`. Through `__init__`: `episodic.py:1355`, `cognitive_services.py:348`, `test_ad1340_s1_erasure.py:989,1037`, `test_ad1340_s1_eviction.py:94`, `test_ad1340_s2a_lookup_route.py:89`, `test_ad567d_dream_provenance.py:211`, `test_bf902_fts_reconciliation.py:192`, and the fake `_FakeActivationTracker` (`test_ad873_episode_decay.py:246,264`), all in the focused command. The 35 hits in the 17 outside files: 24 set `_activation_tracker = None` on an `EpisodicMemory` or `DreamingEngine` double (`test_ad1037_affect_capture.py:74`, `test_ad541c_retrieval_practice.py:446`, `test_ad584c_scoring_rebalance.py:282,306`, `test_ad590_composite_score_floor.py:73`, `test_ad591_quality_aware_budget.py:61`, `test_ad598_importance_scoring.py:116,145`, `test_ad605_enhanced_embedding.py:119,149,176,275,318,335,355`, `test_bf155_temporal_merge.py:329,353`, `test_dream_step_7e.py:115`, `test_dream_step_7f.py:76`, `test_fallback_learning.py:159`, `test_gap_dream_integration.py:28`, `test_trust_concurrency.py:229,275,308`); 2 set a mock tracker and assert only `record_batch_access` (`test_ad590_composite_score_floor.py:357` a `MagicMock`, `test_anchor_indexed_recall.py:494` an `AsyncMock`); 6 are the three local imports and three `__new__` lines of `test_ad598_importance_scoring.py`; 1 is a path string (`tests/fixtures/ad1346_store_census.py:140`); 1 is a parameter name of a fake (`test_ad1326_dreaming_challenger.py:144`); 1 is a docstring (`test_bf905_erasure_live_scan.py:7`: its `EpisodicMemory` is real, so any tracker comes from `__init__`). In the command, `test_ad611_memory_graph.py:65` sets `None` and `:272` an `AsyncMock` | yes with P-T598 (without it `:253` and `:269` failed in the first broad gate) |
| A20b | No `AgentWorkingMemory` or `VesselClock` is built without `__init__`. Every caller of the changed `AgentWorkingMemory.from_dict` is in the focused command | At `f18ca79e`: `git grep -n -E "AgentWorkingMemory\.__new__\|object\.__new__\(AgentWorkingMemory\|spec=AgentWorkingMemory" -- src tests scripts`; `git grep -n -E "VesselClock\|vessel_clock" -- src tests scripts`; `git grep -n -E "AgentWorkingMemory\.from_dict" -- src tests scripts` | 0; 0 (the class is new); 21 hits: `finalize.py:6772` and 20 test lines in 7 files (`test_ad1270_working_memory_cognition.py:615,616,669`, `test_ad568d_cognitive_proprioception.py:244`, `test_ad645_phase3_metacognitive.py:99,117,129,274`, `test_ad669_conclusion_sharing.py:198`, `test_agent_working_memory.py` 7 lines, `test_bf125_working_memory_desync.py:97,117,135`, `test_bf127_crew_only_wm_persistence.py:130`). None passes `clock=`: a test whose state holds a timestamped entry or conclusion computes its age on the `clock is None` branch of `_age`, and a test whose state holds none computes none (the empty-state and engagement-only tests of `test_agent_working_memory.py`). The first candidate's command lacked `test_ad568d_cognitive_proprioception.py` and `test_ad645_phase3_metacognitive.py` (5 lines); it holds them now | yes with the command of section 8 |
| A20c | No `DreamingEngine` built without its `__init__` reaches the changed lines of Step 12 | At `f18ca79e`: `git grep -n -E "DreamingEngine\.__new__\|object\.__new__\(DreamingEngine\|spec=DreamingEngine" -- src tests scripts` (18 hits in 11 files, all in `tests`), every hit read; Step 12 runs only under `if (self._activation_tracker and self.config.activation_enabled and self.episodic_memory)` (`dreaming.py:1642-1646`) | 8 hand-built engines set `_activation_tracker = None` in the same function (`test_ad541c_retrieval_practice.py:416`, `test_dream_step_7e.py:80`, `test_dream_step_7f.py:32`, `test_fallback_learning.py:123`, `test_gap_dream_integration.py:14`, `test_trust_concurrency.py:220,266,299`; the assignments are in A20a). 5 never set it and never reach Step 12: `test_ad598_importance_scoring.py:366,384` call `_get_importance_map` only, `test_bf907_trust_identity.py:896` calls `_consolidate_trust` only, `test_ad1341_s5_continuous_promotion.py:433` builds the engine for `dream_cycle()` and replaces `micro_dream`: two cycles run with `recent=[]` and return at `dreaming.py:500`, and one runs with one episode and a `_prune_weights` that raises `PastTheStep`, which ends it at Step 2, before Step 12; `:442` reads one attribute. 5 are `MagicMock(spec=DreamingEngine)`, with no engine code (`test_public_apis.py:239,251`, `test_reactive_proactive_triggers.py:595,603,614`). The engines built through `__init__` with a tracker are in the command (A8; no call passes the tracker positionally: an AST walk over `tests/` finds 59 `DreamingEngine(` calls and none with more than 18 positional arguments, the tracker being the 19th parameter) | yes |
| A20d | A runtime double without `vessel_clock` neither fails a test nor changes one that ran | At `f18ca79e`: the new code reads the attribute in two places, the AD-573 restore (P-FN-1, in `finalize_startup`, `finalize.py:6753-6790`) and the clock's stop step (P-SD-1, after the tracker stop, `shutdown.py:2029-2034`). `git grep -n -E "vessel_clock" -- tests` (A20b: 0); `git grep -n -E "finalize_startup\(" -- tests`; `git grep -l -E "stasis_recovery" -- tests`; `git grep -l -E "probos\.startup\.shutdown\|from probos\.startup import shutdown\|startup/shutdown\.py" -- tests`; `shutdown.py:697-702` | The restore runs only when `runtime._lifecycle_state == "stasis_recovery"` and `runtime.working_memory_store` is truthy, and reads `runtime.vessel_clock` inside `try` / `except Exception: logger.debug`, so a double without it skips the restore and fails nothing. `finalize_startup(` is named in 5 files and awaited in four: `test_ad1270a_startup_receipts.py:531` (as `finalize.finalize_startup`), `test_ad641d_deliberation.py:320`, `test_bf235_stale_identity_cache.py:122`, `test_new_crew_auto_welcome.py:225,301,367,430` (`test_bf908_crew_scope_token.py:951` scans the source text). Of the 10 files that name `stasis_recovery`, only `test_bf235_stale_identity_cache.py` awaits it (`:94` sets the state; the call at `:122` sits in `try` / `except Exception: pass`, and the test asserts only `clear_cache`); the other nine name the state for the orientation, the emergent detector, the cold-start detector or the boot camp. The stop step reads `getattr(runtime, "vessel_clock", None)`; `steps(...)` is `contextlib.nullcontext()` outside a rollback, so a double whose `vessel_clock` is truthy and whose `stop()` cannot be awaited raises there, and one without the attribute skips the step. 50 test files name `startup.shutdown`; the first broad gate ran them and only the two tracker tests failed (A20e lists the skipped cases; A20f splits them by the clock calls the hook saw) | yes. Production always sets the attribute (`runtime.py`, in `__init__` and at Phase 4); a coverage gap for the follow-up: a double without it skips the restore silently |
| A20e | No skipped test hides a hand-built consumer of the census | The first broad gate's JUnit (`logs/gates/20261207T144651.021387Z-bf1018-860847e04644-p43708-7022f7ba.xml`: 61,068 cases, 60,876 passed, 190 skipped in 52 files, 2 failed), its skipped files against the file sets of A20a to A20d | 0 skipped in the 30 files that name `activation_tracker` (`test_anchor_indexed_recall.py:129,139` skip where ChromaDB's ONNX model is unavailable, and its tracker test, `:487-502`, uses an `AsyncMock`), the 23 that name `AgentWorkingMemory`, the 11 with a hand-built `DreamingEngine` and the 10 that name `stasis_recovery`. Among the 50 files that name `startup.shutdown`: `test_ad1240_workspace_result_lifecycle.py` 12 and `test_ad1378_s2b_nature.py` 1 (a link needs a privilege this Windows host lacks), none about the clock. Among the 5 that name `finalize_startup(`: `test_ad641d_deliberation.py` 1 (BF-657, a `MagicMock` runtime that never enters the restore) | yes on the gate host |
| A20f | The tests that call a method of the new `VesselClock` are known by measurement, not by search; the focused command holds those that read the clock or check the changed shutdown step, and the broad gate runs the rest | At the candidate `860847e0` with the P-T598 repair: a pytest plugin (`clock_hook2.py` and its aggregator `reach_aggregate2.py`, the orchestrator's scratch in `G:\tmp\bf1018-probes\`, posted in comment 7489105375 of #1927 (2026-12-07) with the data `per_file.json`, `per_test.json` and `partition.json` of `G:\tmp\bf1018-reach-full\`) wraps `VesselClock.__init__`, `start`, `stop`, `to_active`, `from_active`, `active_now`, `active_elapsed`, `wall_cutoff`, `intervals` and `_heartbeat_loop` and counts each call under `PYTEST_CURRENT_TEST`, per process, so a background task is charged to its test. The whole suite ran once under it (12 workers, `--dist=loadfile`, direct `pytest`: a measurement, not the canonical gate). The aggregator asserts four positive controls: `stop` in `test_issue1452_stop_leftovers.py` and in `test_ad1240_workspace_result_lifecycle.py`, `start` in `test_bf1018_vessel_clock.py`, `to_active` in `test_ad598_importance_scoring.py`. The A20d files are split by the same data, and the four files of A20d that the command does not hold are searched for `clock`, `heartbeat`, `all_tasks`, `current_task`, `weakref`, `gc.collect` and `_background_tasks` | 61,068 tests: 60,878 passed, 190 skipped, 0 failed, in 22 min 26 s (the same total as the first broad gate; the two tests that failed there pass). 114 test files (939 tests) call a clock method. 12 are in the command (163 tests): `test_ad1340_s1_erasure.py`, `test_ad1340_s1_eviction.py`, `test_ad1340_s1_restore_reset.py`, `test_ad1340_s2a_lookup_route.py`, `test_ad1340_s2b_restore.py`, `test_ad567d_dream_provenance.py`, `test_ad598_importance_scoring.py`, `test_ad600_transactive_memory.py`, `test_bf1018_vessel_clock.py`, `test_bf902_fts_reconciliation.py`, `test_bf938_ad607_binding.py`, `test_issue1419_failed_start_rollback.py`. 102 are outside it (776 of those tests; 4,425 tests in the whole files, 4,957 s of summed test time): 87 start and stop a real clock and call nothing else (`__init__`, `start`, `stop`, `_heartbeat_loop`; none of them names `VesselClock` or `vessel_clock`, so production code built and started the clock, at Phase 4 (`runtime.py:3076`, `cognitive_services.py:348,647`), and stopped it in the shutdown step, `shutdown.py:2039-2043`); 8 build a clock and call nothing else (`test_ad1340_s2b_eviction_locking.py`, `test_ad1340_s2b_restore_route.py`, `test_ad1341_s3_erasure_cascade.py`, `test_ad1341_s4_exit_note_erasure.py`, `test_ad1341_s5_continuous_promotion.py`, `test_bf905_erasure_live_scan.py`, `test_bf939_forget_route.py`, `test_bf939_shared_attachment_ownership.py`); 2 build and start one without stopping it (`test_ad1360_s1_cycle_trace.py` and `test_bf938_mock_episodic_binding.py`, one test each); 5 read it through a real runtime, in 12 tests: `test_ad1343_stop_crossing.py` (1 test: `to_active`, `active_elapsed`), `test_dreaming.py` (4 dream cycles: `to_active`, `from_active`, `wall_cutoff`), `test_persistent_identity.py` (3), `test_skill_agent.py` (3) and `test_task_scheduler.py` (1), the last three calling `to_active` and `active_elapsed`. Of the 50 files of A20d: 1 is in the command (`test_issue1419_failed_start_rollback.py`), 43 call no clock method, and 6 start and stop a real clock. The command holds two of the six because their tests check the changed step. `test_issue1452_stop_leftovers.py`: `test_stop_leaves_no_lifecycle_task_thread_or_connection` (nothing a stop started survives it) and `test_stop_clears_the_standing_orders_globals_and_the_runtime_can_be_collected` (the stopped runtime is collectable). `test_ad1240_workspace_result_lifecycle.py`: `test_shutdown_without_a_store_runs_to_its_end_on_the_typed_unavailable_owner` runs `shutdown()` over a `BareRuntime`, which reads every unknown name as `None` (`tests/fixtures/runtime_lifecycle.py:571-574`), so the guard takes the no-clock branch; its real-clock test is `test_real_runtime_start_and_stop_run_the_store_lifecycle_end_to_end`. The other four start and stop a real clock around tests of the event-log drain order (`test_ad1195_durable_event_seam.py`), the grace waits of a stop (`test_ad1270f_shutdown_grace.py`), the identity facade (`test_ad1346_identity_service_boot.py`) and the telemetry start failures (`test_ad722b_5a_federation_telemetry_relay.py`). The search of those four finds a helper that lists live tasks by the name of the event writer or join task (`test_ad1195_durable_event_seam.py:230-231`), the `_ShutdownTrace` that records the log lines of `probos.startup.shutdown` and the sleeps of the stop task (`test_ad1270f_shutdown_grace.py:525-559`) and two dicts named `clock` that fake `time.monotonic` (`test_ad722b_5a_federation_telemetry_relay.py:1092,1424`). The new step logs nothing and adds no sleep to the stop task (`shutdown.py:2036-2043`; the only `asyncio.sleep` of `vessel_clock.py` is the heartbeat task's, `vessel_clock.py:268`) | yes: the command holds the touched files, the 12 above, the 5 that read the clock and the 2 that check the shutdown step. The other 95 files run the lifecycle lines without checking them, and the broad gate runs them (green in the first broad gate and in this run) |

## 18. Prior Art and Blind Spots (date used: 2026-11-29; rechecked 2026-12-02 and 2026-12-07)

The 2026-12-02 revision keeps the mechanism, so no new external search was run. `reference-projects.md` was rechecked against 2026-12-02: its memory rows (interval 180 days) were last reviewed 2026-10-17 to 2026-11-26, so none is overdue; no row edited.

- **Internal.**
  - `docs/research/warm-boot-fragmentation-design.md:52-68` uses "stasis" for a boot quiet window, a different notion. Nothing to absorb.
  - `source_governance.py:794-795` already tells the crew "Memories don't change during stasis" (`stasis_memory_evolution=False`); before this change the code contradicted it. Absorbed as the plain statement of the principle.
  - The Captain's decision that forgetting is recall decay sets the principle.
  - AD-1340's archive (`episode_archive.py:79-91`) makes "nothing is lost" true.
- **External.**
  - **Linux clocks.** `CLOCK_MONOTONIC` stops in suspend and `CLOCK_BOOTTIME` keeps counting; the reverted CLOCK_MONOTONIC_ACTIVE proposal derived suspend time by subtracting the two. Adopted: the same idea, "active = total minus recorded downtime", made durable across process restarts, which no OS clock survives. ([LKML](https://lkml.indiana.edu/2112.1/09523.html), [LKML 2018](https://lore.kernel.org/lkml/20180425065015.GA6222@amd/T/), [LWN](https://lwn.net/Articles/434239/))
  - **APScheduler.** `misfire_grace_time` and `coalesce` govern late runs after a restart. Absorbed for AD-628i S2 (grace in active time; drills are one-shot, so coalesce does not apply). Nothing for BF-1018. ([user guide](https://apscheduler.readthedocs.io/en/master/userguide.html), [API](https://apscheduler.readthedocs.io/en/master/api.html))
  - **Anki and FSRS.** Anki counts the actual time a card went unseen, and the "vacation" practice shifts due dates by the break. Rejected: humans forget during a vacation, while crew have no cognition in stasis (the Captain's constraint). The shift is option (b), rejected above. ([Anki FAQ](https://faqs.ankiweb.net/due-times-after-a-break.html), [forum](https://forums.ankiweb.net/t/vacation-with-fsrs-advancing-and-postponing-tips/43996.md))
  - **`reference-projects.md`.** No memory or scheduler row is overdue against 2026-11-29. MCP Apps (2026-04-08) and AG-UI (never) are overdue but unrelated: considered, deferred. No row edited.
- **Blind spots:**
  - **Host suspend** counts as active time (recorded in DECISIONS).
  - **A second runtime on the same data directory** (unsupported) would add a gap of at most 60 s.
  - **A heartbeat write failure** only makes the next crash's stasis start earlier, so memory ages less.
  - **A wall clock moving backwards** records nothing (tested).
  - **The first boot after the merge** seeds from the session record (a few minutes).
  - **Stases before the merge** are not reconstructed. They have already done their aging.
  - **AD-873 strength** now mixes active-time activation with wall-clock age (recall ranking only; follow-up issue).
  - **Working memory across a stop (2026-12-02).** Kept entries are now as old, in active time, as at the stop; the "Restored from stasis" marker (`agent_working_memory.py:1073-1078`) and the game revalidation (`finalize.py:6709-6717`) still tell the crew the world moved on. A stale world fact in working memory is the same risk a short restart has today.
  - **The lesson service's `stasis_s_at_boot`** is read once at wiring; a clock that failed to start leaves Phase 4's wall-clock value, as before.
  - **Skill proficiency decay (2026-12-07).** `check_decay` (`skill_framework.py:1514-1533`) ages proficiency on wall time, and AD-1378 S2b gives the violin skill `decay_rate_days=90` (`skills/violin/skill.py:40`). Nothing calls `check_decay` (A16), so no stasis ages a skill today. Whoever wires it takes the clock (`active_elapsed`). Considered, deferred.
  - **Bridge Alert state (2026-12-07).** BF-1017 S4 keeps alert times in wall time, so a stasis counts toward `resolve_clean_period` and the standing-divergence period. Alerts describe the world, which moves on during a stasis; this is not memory and is not converted (A17).
  - **reference-projects.md (2026-12-07).** The memory rows (180-day interval) were last reviewed 2026-10-17 to 2026-11-26, so none is overdue; AG-UI (never) is unrelated: considered, deferred. No row edited. No new external search: the mechanism is unchanged.

## 19. Review history (append-only)

### 2026-12-02: revision for base `374c7d61` (claude-architect)

Ruling recorded on #1927 (comment of 2026-12-02): BF-1018 builds after batch B4a and slice C3 of #1905, ahead of AD-1394 and AD-1393 S1. Every cite re-verified (section 16); every absence rerun (section 17).

| Block or section | Change | Why |
|---|---|---|
| P-T1, P-T2 | SEARCH is now the title line (`# ProbOS Progress`) and the era heading alone; entry dates are `YYYY-MM-DD`, set at the tracker commit; text adds working memory and the ledger's two marks | The 2026-11-29 anchors were the newest entries, which had moved (the oracle's two expected failures). A title anchor puts the entry in the same place on any base, so the moved-base rule is no longer needed |
| P-SD-1 | Adds `runtime.vessel_clock = None` after the stop | `shutdown()` drops the runtime's reference to every component (`shutdown.py:972-973`); a holder keeps converting |
| P-T1419-1 (new) | One census row in `_STOPPED_COMPONENTS` | `test_every_guarded_step_in_shutdown_has_a_case_in_this_file` requires every `with steps(...)` label. The census existed at `38e5de63`: the 2026-11-29 P-SD-1 would have turned a focused file red (a hard stop). Found on this re-verification |
| P-WM-0..4, P-FN-1 (new); test `test_a_stasis_does_not_age_restored_working_memory_out`; M21-M24 | AD-573's restore measures age on the clock | Scope decision: it is the one age-based removal every boot after a long stop reaches, and the next freeze persists it; by section 13's own rule (defer only what does not remove memory) it belongs here. Small: one keyword, one helper, three call sites, one call |
| `vessel_clock.py` CREATE (+6 lines, 277), storage declaration (+1, 41); two test asserts; M19-M20 | `stasis_interval` keeps `heartbeat_wall` and `session_shutdown_wall` | The #1927 pre-registration (section 2) says the row "records both"; the 2026-11-29 schema did not. Needed by the restart series the Captain's questions concern (section 12) |
| Sections 4, 5, 8-12, 15 | Commit subjects without `AD-`/`BF-` tokens; AD-1359 leftovers and readings in may/may not and the report; focused command adds six working-memory and finalize test files; gate without `--workers`, one gate for the issue; review properties for the new blocks and the `_stasis_duration` readers; `Size findings` in the PR body; L1/L2 read the new columns | Repository rules added since 2026-11-29, and the new blocks |
| Sections 1, 3, 13 | New Problem row (working memory); lesson-service note; cites moved by the `runtime.py` (+11), `__main__.py` (+55) and `finalize.py` additions | Re-verification |
| Unchanged | P-SR-1, P-AT-1..5, P-DR-1, P-DR-2, P-T567-1, P-CS-1..4, P-RT-1, P-RT-2, P-MN-1, P-MN-2; the rest of both CREATE files; the other 12 tests | All matched once at `374c7d61` (oracle) and their cited behaviour is unchanged (their files are unchanged) |

Not verified here: the 14 tests and the mutation table were not run at `374c7d61` (this call runs no tests); `pytest --collect-only` counts are by reading (13 functions, one parametrized twice; two more collected cases in `test_issue1419`). The new blocks (P-WM-*, P-FN-1, P-T1419-1) and the changed CREATE text were checked by reading against the live file, not by an oracle run: the orchestrator's oracle should be rerun on this text before the Builder starts.

### 2026-12-07: re-verification at base `c2174fbd` (claude-architect, read-only consult)

Re-verified at `c2174fbd`: every cite and absence rerun (sections 16 and 17, A16-A19 new). Changes: P-SC-1 and P-SC-2 add the AD-1346 store-census row and counts that the new SQL-writing module needs, a gap present at `374c7d61`; the focused command adds four consumers; section 10 follows the selected-gate, nightly-freeze and base-move rules; L2 accepts a `session_record` row after a timed-out stop; the moved cites are updated in sections 3, 11 and 13; no design change.

### 2026-12-07: repair after review round 1 (orchestrator, on the Architect's decisions of consult `r1bf1018`)

Two reviewers (`gpt-6.1-sol`) ran round 1 on the first committed candidate; both found it not ready. The Architect decided the repair; the decision is recorded on #1927. The embedded blocks and the committed code were changed together, and the orchestrator's oracle at the base reproduces the code files from the blocks.

| Block or section | Change | Why |
|---|---|---|
| `vessel_clock.py` CREATE (`stop`) | the final mark write and the release of the connection sit in `try` and `finally` | a stop cancelled by the 10 s shutdown bound left the connection and its worker open |
| `vessel_clock.py` CREATE (`_finite`, `start`, `_write_mark`) | a supplied or loaded mark that is not finite is dropped; `start()` refuses a non-finite wall time before it connects; a heartbeat skips one | a non-finite mark could be persisted in an append-only table and make every age infinite or NaN |
| P-CS-4 | the warning of a failed start says this boot's stasis is not excluded from memory ages, which may be partly wall-clock | a failed start after the ledger was loaded keeps the loaded history |
| Tests and M25-M29 | `test_a_cancelled_stop_still_closes_the_connection`, `test_a_non_finite_mark_is_never_persisted` (3 cases), `test_a_non_finite_wall_time_is_refused_and_never_persisted`; the Phase 4 test and the working-memory test freeze their wall clocks, and the Phase 4 test turns the archive off | each new test fails on the first candidate's `vessel_clock.py`; the two older tests read host time, and one left an archive connection open |
| Sections 1, 2, 3, 11, 13, 15 and the P-T1 and P-T2 text | only the restore's keep or drop test reads the clock; the conclusion window and the AD-670 decay stay on wall time and wait for a follow-up issue; the crash gap after the last heartbeat is counted as stasis; `_stasis_duration`, the boot line and the lesson service's flag change only when the session record also reports a stasis | two sentences were absence claims that the review refuted ("the one age-based removal", "positive on every recorded stasis"), and one was inverted against the code |

### 2026-12-07: repair after review round 2 (orchestrator, on the Architect's decisions of consult `r2bf1018`)

The same two reviewers ran the delta review of the round-1 repair; both found it not ready, on wording and one finding that the Architect decided to record. The decision is recorded on #1927. No source logic changed: one log text, and sentences. The oracle at the base reproduces the code files from the blocks again.

| Block or section | Change | Why |
|---|---|---|
| Section 9, step 3 | "14 passed" becomes "19 passed" | the new file collects 19 cases; the count was not updated with the others |
| Section 3 (lesson service) and section 11 (consumers) | the guard is stated branch by branch: the clock's boot stasis replaces `_stasis_duration` only when the detector selected `stasis_recovery` and the clock recorded an interval; a record ahead of the clock keeps its negative value, a non-finite one keeps an infinite or `nan` value unless the clock records an interval (which needs a finite heartbeat mark, since the record is dropped), and a record that is absent or cannot be read leaves `first_boot` and 0.0 | the first wording ("positive on every recorded stasis", then "positive whenever the record reports a stasis") was refuted twice by running the real Phase 4 |
| Section 3 (boot log line) | the line needs `stasis_recovery` and a recorded interval; the unreadable-record list is the same | the same guard |
| Section 11 (non-finite) | "No NaN or infinite value is persisted" (the words "or indexed" are gone) | every stored column is checked; an interval's length and the ledger's total are not: after a record of `-sys.float_info.max`, a later boot whose wall function returns 1e292 makes the total infinite (1e291 stays finite), while with a real wall clock, probed over four boots, the conversions of real timestamps stay finite (recorded for the follow-up, with absurd but finite session marks) |
| P-CS-4 and `cognitive_services.py` | the failed-start warning ends "and may never be recorded" instead of "until the next boot" | the next boot does not recover the missed interval after a connection, schema, after-load or non-finite-clock failure |
| P-T1 | "When the session record reports a stasis and the clock recorded one, the orientation's stasis duration is the clock's." | the earlier sentence ("now comes from the clock") had the same over-claim |

### 2026-12-07: repair after review round 3 (orchestrator, on the Architect's decision of consult `brakebf1018`)

The same two reviewers ran the delta review of the round-2 repair; both found it not ready, on sentences of that repair. The round-three brake asked for a decision, and the Architect decided on one contract-only repair and a delta review by one reviewer (recorded on #1927). No source, test, tracker or embedded block changed: the `src` and `tests` trees equal those of `deef1e31`, which ran the full chain.

| Block or section | Change | Why |
|---|---|---|
| Section 3 (lesson service) and the section 19 round-2 row on it | a non-finite record keeps its value "unless the clock records an interval at this boot", which needs a finite heartbeat mark (the record is dropped) and a start, the later of that mark and the end of the last recorded stasis, before the boot time | "unless the clock holds a heartbeat mark, which then bounds an interval" named the wrong condition: a heartbeat mark at or after the boot time records no interval, and one earlier than the end of the last recorded stasis does not bound the interval |
| Section 3 (lesson service and boot log line) and the section 19 round-2 row on it | "the file is absent" joins the unreadable-record list, and the boot log bullet gains "a JSON boolean counts as 1 or 0" | a vessel that crashed before any clean stop has a heartbeat but no `session_last.json`, so the clock records a stasis while the lifecycle stays `first_boot`; a boolean passes the detector's number test, so it is read as 1 or 0 |
| Section 19, round-2 row on section 11 | "overflow needs a wall function near 1e308" becomes the measured cases | after a record of `-sys.float_info.max`, a later boot at wall 1e292 gives an infinite total (1e291 stays finite); the boundary is not 1e308 |

### 2026-12-07: repair after the first broad gate (orchestrator, on the Architect's decision of consult `gate1bf1018`)

The first broad gate ran the committed candidate `860847e0`: 61,068 cases, 60,876 passed, 190 skipped, 2 failed. The two failures were `test_high_importance_slower_decay` and `test_low_importance_faster_decay` in `tests/test_ad598_importance_scoring.py` (`AttributeError: 'ActivationTracker' object has no attribute '_clock'`). The Architect decided a fifth and final round, scoped to this failure and recorded on #1927: a tests-only repair (no class-level `_clock` and no guard in the readers, since production builds the tracker through `__init__`, A13), one delta review by one fresh reviewer, and no new mutation campaign. The campaign of record is the one run on `deef1e31` (M1-M29: 26 killed; M17, M18 and M24 are the three that no unit test kills, by design). The `src` tree of the repaired candidate equals that of `deef1e31`.

| Block or section | Change | Why |
|---|---|---|
| P-T598-1 to P-T598-3 (new) | `tests/test_ad598_importance_scoring.py` imports `VesselClock` and sets `tracker._clock = VesselClock()` in the two tests that build the tracker with `ActivationTracker.__new__` and call `compute_activation_with_importance` | `ActivationTracker.__init__` sets `_clock`; a tracker built with `__new__` has none |
| Header (Revised by, Estimated tests), section 4 (Paths 16 to 17), section 9 (Phase 2 list; Phase 3 stat check 20 files to 21) | the new test file | the new blocks |
| Section 8 (focused command, 30 to 33 files, and the paragraph on how the set is built) | adds `tests/test_ad598_importance_scoring.py`, `tests/test_ad568d_cognitive_proprioception.py` and `tests/test_ad645_phase3_metacognitive.py`; the set is built by text search, not by imports | the first set came from the imports of the changed modules, which cannot see a local import, a `__new__` double or a fake set by hand, and four review rounds read the same set. The decision counted 31; A20b found two more callers of the changed `from_dict`, which the decision's rule (the files that reach a changed line) also covers; the next sub-entry narrows that rule |
| Section 11 | a property on every test that builds an owner without its `__init__` | review brief |
| Section 17, A20a to A20e (new) | the census, with the hits pasted | A8 and A13 used methods too narrow to find the miss |

Not changed: `src`, the new test file, the trackers, P-T567-1 and the mutation table. The oracle at `f18ca79e` reproduces the changed test file from P-T598-1 to P-T598-3.

### 2026-12-07: repair after review round 5 (orchestrator, on the Architect's decision of consult `consult-r5`)

The repair after the first broad gate went to review round 5, the final round: one fresh reviewer (`gpt-6.1-sol`), Size findings 0. It found the candidate not ready, on contract text only, and it verified the repair itself: 20 tests passed in `tests/test_ad598_importance_scoring.py`, the three SEARCH blocks reproduce that file byte for byte, a default `VesselClock()` opens nothing, and the third `__new__` test never reads the clock. The Architect decided the repair of the one P2 after a measurement it did not have (A20f) and ruled that no sixth round is needed, on the condition that the 40-file command runs once on the repaired tree (recorded in comment 7489105375 of #1927). No source line changed, and the test change is still the three lines of P-T598-1 to P-T598-3.

| Block or section | Change | Why |
|---|---|---|
| Section 8 (paragraph on how the set is built; focused command, 33 to 40 files) | the set is every touched test file, plus every file with a test that calls a changed member or reads the changed clock, plus the files whose tests check what the changed shutdown step leaves behind or which branch of its guard runs; the command is the quick check of the immediate consumers, not a complete one; adds `test_ad1343_stop_crossing.py`, `test_dreaming.py`, `test_persistent_identity.py`, `test_skill_agent.py`, `test_task_scheduler.py`, `test_issue1452_stop_leftovers.py` and `test_ad1240_workspace_result_lifecycle.py` | review finding 1 (P2): the sentence "every hit file whose code reaches a changed line" was false. `test_issue1452_stop_leftovers.py` awaits a real `VesselClock.stop()` and `test_ad1240_workspace_result_lifecycle.py` runs `shutdown()` over a `BareRuntime`; both run the new step at `shutdown.py:2036-2043` and were outside the command. The measurement of A20f shows why no rule of that kind can give a focused set: 102 test files call a clock method outside the command, and 87 of them only start and stop a real clock, as every real runtime does. The broad gate is the complete check |
| Section 11 (tests that build an owner without its `__init__`) | the focused command "holds every file that reaches one" becomes "holds the consumer files the census names"; the lifecycle files are counted in A20f and covered by the broad gate | the same finding |
| Section 17, A20b | a test whose state holds a timestamped entry or conclusion computes its age on the `clock is None` branch of `_age`; a test whose state holds none computes none | review finding 2 (P3): the first wording said each `from_dict` test runs that branch, and the empty-state and engagement-only tests of `test_agent_working_memory.py` compute no age |
| Section 17, A20c | `test_ad1341_s5_continuous_promotion.py:433` builds three engines, two that return at `dreaming.py:500` and one that ends at Step 2; no call passes the tracker positionally (an AST walk of `tests/`: 59 `DreamingEngine(` calls, none with more than 18 positional arguments, and the tracker is the 19th parameter) | review finding 2 (P3): the first wording said the test returns at `dreaming.py:500` |
| Section 17, A20e | 52 skipped files, not 51 | review finding 3 (P3): the path mapping of the JUnit had merged `tests/benchmarks` and `tests/research` into one; the intersections with the census sets are unchanged |
| Section 17, A20d and A20f (new) | A20d points to A20f for the split of its 50 files; A20f is the measurement of every clock call by test, with the 12 + 87 + 8 + 2 + 5 split and the reading of the six A20d files that start and stop a real clock | review finding 1; the data is posted in comment 7489105375 of #1927 |

The 40-file command passed on the repaired tree: 1,428 passed, 12 skipped in 11 min 25 s (direct `pytest`, `-n 0`). The whole suite under the clock hook: 60,878 passed, 190 skipped, 0 failed (A20f).

Not changed: `src`, the new test file, the trackers, P-T567-1 and the mutation table. The oracle at `f18ca79e` reproduces the changed test file from P-T598-1 to P-T598-3.

=== PROMPT END ===

Sources:
- [CLOCK_MONOTONIC after suspend (LKML)](https://lkml.indiana.edu/2112.1/09523.html)
- [timekeeping: Unify clock MONOTONIC and clock BOOTTIME (LKML 2018)](https://lore.kernel.org/lkml/20180425065015.GA6222@amd/T/)
- [LWN 434239](https://lwn.net/Articles/434239/)
- [APScheduler user guide](https://apscheduler.readthedocs.io/en/master/userguide.html)
- [APScheduler API reference](https://apscheduler.readthedocs.io/en/master/api.html)
- [Anki FAQ: due times after a break](https://faqs.ankiweb.net/due-times-after-a-break.html)
- [Vacation with FSRS (Anki forums)](https://forums.ankiweb.net/t/vacation-with-fsrs-advancing-and-postponing-tips/43996.md)
