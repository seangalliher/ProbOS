# AD-628i S1 (#1928): the drill calendar keeps its drills across a restart and measures due times in vessel-active time

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07
**Status:** ready to apply. **Owning issue:** #1928 (AD-628i). The PR refers to it with `Refs #1928`; S2 and S3 remain, so the issue stays open after this PR (section 12).
**Base:** main `d7372763` (2026-12-07, BF-1018 merged). The orchestrator re-verifies every SEARCH at the real base before applying.
**Number:** AD-628i (letter reserved at `src/probos/cognitive/drill_calendar.py:3-4`). No other number.
**Dependencies:** BF-1018 (merged): `probos.substrate.vessel_clock.VesselClock`, `runtime.vessel_clock`.
**Estimated tests:** 13 collected (12 functions) in one new file; one census row in `tests/test_issue1419_failed_start_rollback.py` (2 more collected cases there: the `_ALL_STEPS` parameters of `:1500` and `:1519`); one System row in `tests/fixtures/ad1346_store_census.py` and two counts raised in `tests/test_ad1346_admission_store_census.py` (no new case); none removed.
**Line endings:** every touched file is `i/lf w/crlf` (`git ls-files --eol`); match after normalising. All new text is ASCII. The one exception is P-T6, whose SEARCH and REPLACE carry the em dash of `## Era V — Civilization`. No SEARCH includes `drill_calendar.py:1` (em dash) or `:94` (arrow).
**Scope:** S1 only: persistence, reload and the stasis-aware due time. One review round, one gate, no config change.
**Amended:** 2026-12-07, by the orchestrator, after review round 1 of the candidate (no design change). The comments and docstrings of `result_ref`, `SCHEMA_VERSION` and the store's retention note now state what the code checks. The stop test also asserts that the released connection refuses work, so M26 is killed (the test file is 355 lines). The M9, M22 and M26 rows state how each was measured. One blind-spot sentence on the crash window is corrected.

## 1. Interface (named first)

**S1, built here.**

| Item | Value |
|---|---|
| Domain owner | `probos.cognitive.drill_calendar.DrillCalendar` (AD-628d) |
| Store owner | `probos.cognitive.drill_calendar_store.DrillCalendarStore` (new), file `drill_calendar.db` under the data directory, declared as `cognitive.drill-calendar` |
| Constructors | `DrillCalendarStore(*, db_path: str, connection_factory: ConnectionFactory \| None = None)`; `DrillCalendar(qualification_harness, *, runtime=None, store: DrillCalendarStore \| None = None, clock: VesselClock \| None = None, wall_fn=time.time)` |
| Built at | `runtime.py:3698-3702`, inside `ProbOSRuntime.start` (`:2830`), when `self.skill_service is not None` (`:3657`) and `self._qualification_harness is not None` (`:3698`). The runtime holds `runtime.drill_calendar_store` and `runtime.drill_calendar` |
| Stopped by | `shutdown()` step `drill calendar store stop`, just before `qualification store stop` (`startup/shutdown.py:2015`) |

| `DrillCalendar` member | Sync/async | Contract |
|---|---|---|
| `schedule_drill(agent_id, qualification_test, scheduled_at, *, actor="unattributed") -> str` | sync (LIMDU calls it from sync code, `limdu.py:135-139`) | As AD-628d. Also sets `created_at = wall_fn()` and queues a `scheduled` row |
| `get_drill`, `list_drills_for_agent` | sync | Unchanged |
| `list_due_drills(*, before)` | sync | `status == "scheduled"` and `active_seconds_until_due(e, now_wall=before) <= 0` |
| `active_seconds_until_due(entry, *, now_wall) -> float` | sync | New. Wall rule when `self._clock is None or entry.created_at is None`; otherwise `(scheduled_at - created_at) - (to_active(now_wall) - to_active(created_at))` |
| `execute_drill(drill_id, *, actor="unattributed")` | async (as before) | Also sets `result_ref` and queues an `executed` row |
| `mark_missed(drill_id, *, reason="", actor="unattributed")` | sync (as before) | Also sets `reason` and queues a `missed` row |
| `load()` | async, new | Replays the store. Raises no `Exception`. Starts the store |
| `persistence` | property, new | `"unpersisted"` / `"intact"` / `"unknown"` |
| `confirmed_intact_at` | attribute, new | Wall time of the last `load()` that replayed the store |

`DrillEntry` gains three fields after `result`, each with a default: `created_at: float | None = None`, `result_ref: str | None = None`, `reason: str = ""`.

**S2 (next contract), named so S1 carries its inputs.**
- New `cognitive/drill_due_checker.py`, `DrillDueChecker`, owned by the runtime and started after the calendar loads.
- Constructor: `(calendar, *, clock, notify, interval_seconds, grace_seconds, wall_fn)`.
- Heartbeat attribute: `last_run_wall`.
- It calls `calendar.list_due_drills(before=)`, `calendar.active_seconds_until_due(entry, now_wall=)` (a drill is missed when `-remaining > grace_seconds`), `await calendar.execute_drill(id, actor="drill-due-checker")` or `calendar.mark_missed(id, reason=..., actor="drill-due-checker")`, and it reads `calendar.persistence` and `calendar.confirmed_intact_at`. `"unknown"` means: readiness unknown, plus an alert.
- Its durable `notified` / `miss_count` / first and last missed active times go into a schema-version-2 table keyed by `(drill_id, due_active)`, where `due_active = to_active(created_at) + (scheduled_at - created_at)`.
- `DrillCalendarStore.start()` migrates 1 -> 2: S2 widens the version check to `0 <= version <= SCHEMA_VERSION` and migrates each lower version in order.
- One digest after a resume. The count of drills excused by stasis comes from `clock.intervals()` against `scheduled_at`.

**S3 (after S2).**
- A read-only Training Officer tool. It reads `persistence`, `confirmed_intact_at`, `get_drill`, `list_drills_for_agent`, `active_seconds_until_due`, plus a new `DrillCalendar.drills()` snapshot (the 13th method; the limit is 15).
- With no drills it answers "no drills have been scheduled". With `persistence == "unknown"` it says that the calendar could not be read.
- Department and rank scoping as for the existing tools.

## 2. Problem

| Item | Evidence (main `d7372763`) | Defect |
|---|---|---|
| Drills live in memory only | `drill_calendar.py:3-4` ("In-memory ring; durable persistence is forcing-function letter AD-628i"), `:42` `self._drills: dict[str, DrillEntry] = {}` | A restart clears every scheduled drill |
| The one production scheduler | `limdu.py:129` `scheduled_at = time.time() + 86400.0`; `:135-139` `schedule_drill(agent_id=..., qualification_test=..., scheduled_at=...)`; `:143` `get_drill` | Sync callers: the API must stay sync |
| Due time is wall clock | `drill_calendar.py:83-88` `e.scheduled_at <= before` | A drill due during a stasis is overdue at resume |
| The runtime builds it without a store | `runtime.py:3698-3702` | Nothing to reload |

## 3. Solution

- **Store.** `DrillCalendarStore` writes one `drill_event` row per change through the `ConnectionFactory`.
  - Each row holds the drill's whole state, the actor, `wall`, and `active` (`clock.to_active(wall)`, NULL without a clock).
  - The module holds no UPDATE and no DELETE.
  - `PRAGMA user_version` holds the schema version (1).
  - `start()` reads the version and runs `PRAGMA quick_check` before any write.
  - `append()` is sync and queues the row; one stored writer task commits the queue in order; `flush()` waits for it; `stop()` flushes and releases the connection.
- **Calendar.**
  - `load()` replays the rows (the last row per drill wins) and continues drill ids after the highest `drill-N`.
  - The due rule measures active time from `created_at`.
  - Load failure (fail-safe): if the store cannot be read, has another version, fails `quick_check`, or holds a change record that does not replay, then `persistence` is `"unknown"` and nothing is written.
- **Runtime.** Builds the store, passes `self.vessel_clock`, awaits `load()`. `shutdown()` stops the store. Reset tier 2 removes `drill_calendar.db`, as it removes `vessel_clock.db`, `skills.db` and the crew.

Heavier designs rejected:
- A content-keyed upsert on `(agent, test, due)`: idempotent LIMDU re-seeding needs a re-seeder, and LIMDU is out of scope. The `scheduled`-row unique index already makes a replayed schedule fail visibly.
- A hash chain over rows: it guards against same-user processes outside ProbOS editing the file by hand, a case no supported actor reaches. `quick_check`, the version and the replay check cover corruption.
- Persisting `confirmed_intact_at`: the next successful load re-confirms the store.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #1928.`. Commit subjects carry no `AD-` or `BF-` token.

1. **Contract.** Subject: `Build prompt for the persistent drill calendar (#1928)`. Path: `prompts/ad-628i-s1-drill-calendar-persistence.md`.
2. **Apply** sections 6 and 7 with the oracle (no Builder), then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `The drill calendar keeps its drills across a restart and measures due times in vessel-active time`. Paths (10):
     - `src/probos/cognitive/drill_calendar_store.py`
     - `src/probos/cognitive/drill_calendar.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `src/probos/runtime.py`
     - `src/probos/startup/shutdown.py`
     - `src/probos/__main__.py`
     - `tests/test_ad628i_drill_calendar_persistence.py`
     - `tests/test_issue1419_failed_start_rollback.py`
     - `tests/fixtures/ad1346_store_census.py`
     - `tests/test_ad1346_admission_store_census.py`
   - **Trackers.** Subject: `Trackers: the persistent drill calendar; BF-1045 and BF-1046 complete (#1928)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`. The last two are regenerated by `scripts/gen_ad_ledger.py` after P-T1 to P-T6, then checked with `--check`; they are not blocks.
5. **Gate** (section 10), then the PR (section 12).

Tracker and commit text must not contain the substrings fix, clos or resolv, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN), in any case.

## 5. Application: may and may not

- **May:** apply the 22 blocks of sections 6 and 7 with the oracle; run the focused command, the preflight checks, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `limdu.py`, `training_officer.py`, `qualification.py`, `vessel_clock.py`, `config/system.yaml` or any file not in section 4; add a settings field; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file;
  - a red preflight check (any new `srp-size`, `db-connect`, `unowned-task` or `layer-import` row, or an undeclared store);
  - `DrillCalendar` with more than 12 direct methods or `DrillCalendarStore` with more than 7;
  - a mutant marked killed below that survives;
  - a focused file over 5 minutes (a leaked aiosqlite worker).

## 6. Implementation

### Section 1: the store

CREATE: `src/probos/cognitive/drill_calendar_store.py`

```python
"""AD-628i (#1928): the drill calendar's store, an append-only change record.

``DrillCalendar`` (AD-628d) held its drills in memory only, so a restart cleared
them. This store keeps one ``drill_event`` row per change: a drill scheduled,
executed or marked missed. Each row holds the drill's whole state after the
change, the actor that made it and both clocks: ``wall`` and, when the calendar
holds the BF-1018 vessel clock, ``active``. ``DrillCalendar.load()`` replays the
rows at boot. Nothing here updates or deletes a row; the rows are the status
history.

The schema is versioned with ``PRAGMA user_version``. ``start()`` reads the
version and runs ``PRAGMA quick_check`` before it writes anything, and raises for
a file it cannot read as this version, so nothing is written into a store this
code does not understand. A later schema raises ``SCHEMA_VERSION`` and migrates
each lower version in ``start()``.

``append()`` is synchronous, because LIMDU schedules drills from synchronous
code; one writer task commits the queued rows in order. ``flush()`` waits for the
queue and ``stop()`` flushes, then releases the connection.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import astuple, dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from probos.protocols import ConnectionFactory

logger = logging.getLogger(__name__)

DRILL_CALENDAR_DB = "drill_calendar.db"
"""The store file under the data directory. Reset tier 2 removes it; a soft reset keeps it."""

SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of ``_SCHEMA``. ``start()`` takes 0 (a new file) or this value and raises for any other."""

_SCHEMA = """
CREATE TABLE IF NOT EXISTS drill_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    drill_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('scheduled', 'executed', 'missed')),
    agent_id TEXT NOT NULL,
    qualification_test TEXT NOT NULL,
    scheduled_at REAL NOT NULL,
    created_at REAL,
    result_ref TEXT,
    reason TEXT NOT NULL,
    actor TEXT NOT NULL,
    wall REAL NOT NULL,
    active REAL
);
CREATE UNIQUE INDEX IF NOT EXISTS drill_event_one_schedule ON drill_event (drill_id) WHERE kind = 'scheduled';
"""

_INSERT = (
    "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, "
    "created_at, result_ref, reason, actor, wall, active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_SELECT = (
    "SELECT drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
    "result_ref, reason, actor, wall, active FROM drill_event ORDER BY seq"
)


class DrillCalendarStoreError(RuntimeError):
    """The store holds something this code cannot read as a version-1 drill calendar."""


@dataclass(frozen=True)
class DrillEvent:
    """One change-record row: a drill's whole state after one change, its actor, and both clocks.

    The field order is the column order of ``_INSERT`` and ``_SELECT``.
    """

    drill_id: str
    kind: str
    agent_id: str
    qualification_test: str
    scheduled_at: float
    created_at: float | None
    result_ref: str | None
    reason: str
    actor: str
    wall: float
    active: float | None


class DrillCalendarStore:
    """AD-628i: the drill calendar's change record (``drill_calendar.db``), through the ``ConnectionFactory``."""

    def __init__(
        self,
        *,
        db_path: str,
        connection_factory: "ConnectionFactory | None" = None,
    ) -> None:
        if connection_factory is None:
            from probos.storage.sqlite_factory import default_factory

            connection_factory = default_factory
        self._db_path = db_path
        self._connection_factory = connection_factory
        self._db: Any = None
        self._pending: list[DrillEvent] = []
        self._writer: asyncio.Task[None] | None = None
        # True once a queued row could not be written or a row arrived while the store was not open.
        self.write_failed = False

    async def start(self) -> list[DrillEvent]:
        """Open the store and return its change record, oldest row first.

        Raises ``RuntimeError`` when the store is already open, and
        ``DrillCalendarStoreError`` when ``PRAGMA user_version`` is neither 0 nor
        ``SCHEMA_VERSION`` or ``PRAGMA quick_check`` answers anything but ``ok``. An error
        of the connection or of SQLite (a file that is not a database) propagates. Nothing
        is written before both checks pass; a file at version 0 then gets ``_SCHEMA`` and
        version ``SCHEMA_VERSION``.
        """
        if self._db is not None:
            raise RuntimeError("AD-628i: the drill calendar store is already open")
        self._db = await self._connection_factory.connect(self._db_path)
        version = await self._scalar("PRAGMA user_version")
        if version not in (0, SCHEMA_VERSION):
            raise DrillCalendarStoreError(
                f"AD-628i: drill calendar schema version {version!r}; this code reads 0 and {SCHEMA_VERSION}"
            )
        check = await self._scalar("PRAGMA quick_check")
        if check != "ok":
            raise DrillCalendarStoreError(f"AD-628i: drill calendar integrity check answered {check!r}")
        if version == 0:
            await self._db.executescript(_SCHEMA)
            await self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            await self._db.commit()
        cursor = await self._db.execute(_SELECT)
        rows = await cursor.fetchall()
        return [DrillEvent(*row) for row in rows]

    def append(self, event: DrillEvent) -> None:
        """Queue ``event``; the writer task commits queued rows in order.

        When the store is not open (``self._db is None``) the row is dropped, a warning is
        logged and ``write_failed`` is set. Starting a writer needs a running event loop.
        """
        if self._db is None:
            logger.warning("AD-628i: drill calendar row for %s dropped: the store is not open", event.drill_id)
            self.write_failed = True
            return
        self._pending.append(event)
        if self._writer is None or self._writer.done():
            self._writer = asyncio.get_running_loop().create_task(
                self._drain(), name="ad628i-drill-calendar-writer",
            )

    async def flush(self) -> None:
        """Wait until the writer has committed or dropped every queued row.

        Cancelling the caller leaves the writer running (``asyncio.shield``).
        """
        writer = self._writer
        if writer is not None and not writer.done():
            await asyncio.shield(writer)

    async def stop(self) -> None:
        """Flush, then release the connection. Safe before ``start()`` and twice."""
        try:
            await self.flush()
        finally:
            db, self._db = self._db, None  # a cancelled flush still releases the handle
            if db is not None:
                await db.close()

    async def _scalar(self, sql: str) -> Any:
        cursor = await self._db.execute(sql)
        row = await cursor.fetchone()
        return row[0] if row else None

    async def _drain(self) -> None:
        """Commit queued rows one at a time, in order (log-and-degrade).

        The first failed write is logged at error. Any failure sets ``write_failed`` and
        drops the queue, so the calendar's ``persistence`` reads ``"unknown"`` from then on.
        """
        while self._pending and self._db is not None:
            event = self._pending[0]
            try:
                await self._db.execute(_INSERT, astuple(event))
                await self._db.commit()
            except Exception:
                if not self.write_failed:
                    logger.error(
                        "AD-628i: the drill calendar could not write its change record; drill changes "
                        "from now on are kept in memory only",
                        exc_info=True,
                    )
                self.write_failed = True
                self._pending.clear()
                return
            self._pending.pop(0)
```

**P-DE-1** (`src/probos/cognitive/storage_declarations.py`; unique, the end of the file)

SEARCH:
```
            "does. Never read by default recall."
        ),
    ),
)
```
REPLACE:
```
            "does. Never read by default recall."
        ),
    ),
    StoreDeclaration(
        id="cognitive.drill-calendar",
        title="Drill calendar change record (AD-628i)",
        owner_module="probos.cognitive.drill_calendar_store",
        owner_symbol="DrillCalendarStore",
        canonical_path="drill_calendar.db",
        criticality=StoreCriticality.FEATURE_GATED,
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
        retention=StoreRetention.UNBOUNDED,
        backup="included",
        restore="point-in-time",
        retention_note=(
            "Append-only by design: one drill_event row per change (a drill scheduled, executed or "
            "marked missed), each holding the drill's whole state, its actor and both clocks. The rows "
            "are the status history, so the module holds no UPDATE and no DELETE FROM. Growth is one "
            "small row per change; LIMDU schedules one drill for each recent regression record "
            "whose skill maps to a registered test, in each recommendation."
        ),
        notes=(
            "Built only when the skill service and the qualification harness exist. Started by "
            "DrillCalendar.load() in ProbOSRuntime.start and stopped by shutdown() (step 'drill "
            "calendar store stop'). Schema version in PRAGMA user_version; a file this code cannot "
            "read is never written. Reset tier 2 removes it; a soft reset keeps it."
        ),
    ),
)
```

### Section 2: the calendar

**P-DC-1** (`src/probos/cognitive/drill_calendar.py`; lines 3-16)

SEARCH:
```
Layered on top of AD-477 QualificationHarness. In-memory ring; durable
persistence is forcing-function letter AD-628i.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:
    from probos.cognitive.qualification import QualificationHarness, TestResult


DrillStatus = Literal["scheduled", "executed", "missed"]
```
REPLACE:
```
Layered on top of AD-477 QualificationHarness. AD-628i (#1928): the calendar
persists through ``DrillCalendarStore``, an append-only change record that
``load()`` replays at boot, and measures each due time in vessel-active time on
the BF-1018 clock, so a stasis postpones a drill instead of making it overdue.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Callable, Literal, Sequence

from probos.cognitive.drill_calendar_store import DrillCalendarStoreError, DrillEvent

if TYPE_CHECKING:
    from probos.cognitive.drill_calendar_store import DrillCalendarStore
    from probos.cognitive.qualification import QualificationHarness, TestResult
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)

DrillStatus = Literal["scheduled", "executed", "missed"]
PersistenceState = Literal["unpersisted", "intact", "unknown"]
```

**P-DC-2** (`src/probos/cognitive/drill_calendar.py`; lines 26-43)

SEARCH:
```
    scheduled_at: float
    status: DrillStatus = "scheduled"
    result: "TestResult | None" = None


class DrillCalendar:
    """AD-628d: in-memory drill scheduling layered on QualificationHarness."""

    def __init__(
        self,
        qualification_harness: "QualificationHarness",
        *,
        runtime: Any | None = None,
    ) -> None:
        self._harness = qualification_harness
        self._runtime = runtime
        self._drills: dict[str, DrillEntry] = {}
        self._next_id = 0
```
REPLACE:
```
    scheduled_at: float
    status: DrillStatus = "scheduled"
    result: "TestResult | None" = None
    # AD-628i: the wall time schedule_drill ran. The drill is due scheduled_at - created_at seconds
    # of vessel-active time after it; None (an entry built by hand) keeps the AD-628d wall rule.
    created_at: float | None = None
    # AD-628i: where an executed drill's result is stored: "<test>@<timestamp>", the test_name and
    # timestamp columns of qualification_results beside the drill's agent_id. A locator, not that
    # table's key. A reload restores this reference, not the TestResult object.
    result_ref: str | None = None
    reason: str = ""


class DrillCalendar:
    """AD-628d: drill scheduling layered on QualificationHarness; AD-628i: persisted, on vessel-active time."""

    def __init__(
        self,
        qualification_harness: "QualificationHarness",
        *,
        runtime: Any | None = None,
        store: "DrillCalendarStore | None" = None,
        clock: "VesselClock | None" = None,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        self._harness = qualification_harness
        self._runtime = runtime
        self._drills: dict[str, DrillEntry] = {}
        self._next_id = 0
        self._store = store
        self._clock = clock
        self._wall_fn = wall_fn
        self._loaded = False
        # Wall time of the last load() that read and replayed the store without an error.
        self.confirmed_intact_at: float | None = None

    @property
    def persistence(self) -> PersistenceState:
        """``"unpersisted"`` without a store. With one: ``"unknown"`` until ``load()`` has replayed it,
        after a ``load()`` that logged an error, and once a write has failed; else ``"intact"``.
        """
        if self._store is None:
            return "unpersisted"
        if not self._loaded or self._store.write_failed:
            return "unknown"
        return "intact"

    async def load(self) -> None:
        """Start the store and rebuild the calendar from its change record. Raises no ``Exception``.

        It returns at once when ``self._store is None`` or a load has already succeeded. When
        the store raises in ``start()`` (it cannot be opened or read, its ``user_version`` is
        neither 0 nor ``SCHEMA_VERSION``, or ``PRAGMA quick_check`` answers anything but
        ``ok``) or the replay raises (a ``scheduled`` row for a drill already seen, or another
        row for a drill not yet seen), the error is logged, no stored drill is loaded and
        ``persistence`` stays ``"unknown"``, so nothing is written to the store; drills
        scheduled from then on are kept in memory only.
        """
        if self._store is None or self._loaded:
            return
        try:
            events = await self._store.start()
            drills = _replay(events)
        except Exception:
            logger.error(
                "AD-628i: the drill calendar store could not be read; drills scheduled before this "
                "boot are unknown and new ones are kept in memory only",
                exc_info=True,
            )
            return
        for drill_id, entry in drills.items():
            self._drills[drill_id] = entry
            head, _, number = drill_id.rpartition("-")
            if head == "drill" and number.isdigit():
                self._next_id = max(self._next_id, int(number))
        self._loaded = True
        self.confirmed_intact_at = self._wall_fn()
        logger.info(
            "AD-628i: drill calendar loaded %d drills from %d change-record rows", len(drills), len(events),
        )
```

**P-DC-3** (`src/probos/cognitive/drill_calendar.py`; lines 53-90)

SEARCH:
```
    def schedule_drill(
        self,
        agent_id: str,
        qualification_test: str,
        scheduled_at: float,
    ) -> str:
        """Schedule a drill. Returns drill_id.

        Raises KeyError if qualification_test is not registered with the
        QualificationHarness (W93-3 hard-stop).
        """
        registered = self._registered_test_names()
        if qualification_test not in registered:
            raise KeyError(
                f"AD-628d: qualification_test {qualification_test!r} not registered "
                f"with QualificationHarness; cannot schedule drill"
            )
        self._next_id += 1
        drill_id = f"drill-{self._next_id}"
        entry = DrillEntry(
            drill_id=drill_id,
            agent_id=agent_id,
            qualification_test=qualification_test,
            scheduled_at=scheduled_at,
            status="scheduled",
            result=None,
        )
        self._drills[drill_id] = entry
        return drill_id

    def list_due_drills(self, *, before: float) -> list[DrillEntry]:
        """List SCHEDULED drills with scheduled_at <= before."""
        return [
            e for e in self._drills.values()
            if e.status == "scheduled" and e.scheduled_at <= before
        ]

    async def execute_drill(self, drill_id: str) -> DrillEntry:
```
REPLACE:
```
    def schedule_drill(
        self,
        agent_id: str,
        qualification_test: str,
        scheduled_at: float,
        *,
        actor: str = "unattributed",
    ) -> str:
        """Schedule a drill. Returns drill_id.

        Raises KeyError if qualification_test is not registered with the
        QualificationHarness (W93-3 hard-stop). AD-628i: ``scheduled_at`` is a wall
        time; the drill is due once ``scheduled_at`` minus the wall time of this call
        has passed in vessel-active time, and the change is recorded with ``actor``.
        """
        registered = self._registered_test_names()
        if qualification_test not in registered:
            raise KeyError(
                f"AD-628d: qualification_test {qualification_test!r} not registered "
                f"with QualificationHarness; cannot schedule drill"
            )
        self._next_id += 1
        drill_id = f"drill-{self._next_id}"
        entry = DrillEntry(
            drill_id=drill_id,
            agent_id=agent_id,
            qualification_test=qualification_test,
            scheduled_at=scheduled_at,
            status="scheduled",
            result=None,
            created_at=self._wall_fn(),
        )
        self._drills[drill_id] = entry
        self._record(entry, actor)
        return drill_id

    def list_due_drills(self, *, before: float) -> list[DrillEntry]:
        """List SCHEDULED drills due at wall time ``before`` (AD-628i: measured in vessel-active time)."""
        return [
            e for e in self._drills.values()
            if e.status == "scheduled" and self.active_seconds_until_due(e, now_wall=before) <= 0
        ]

    def active_seconds_until_due(self, entry: DrillEntry, *, now_wall: float) -> float:
        """Vessel-active seconds from ``now_wall`` until ``entry`` is due; zero or less means due.

        When ``self._clock is None or entry.created_at is None`` it returns
        ``entry.scheduled_at - now_wall``, the wall-time rule of AD-628d. Otherwise the drill
        is due ``scheduled_at - created_at`` seconds of vessel-active time after
        ``created_at``, so a stasis between the two moves the due time later by the stasis.
        """
        if self._clock is None or entry.created_at is None:
            return entry.scheduled_at - now_wall
        lead = entry.scheduled_at - entry.created_at
        return lead - (self._clock.to_active(now_wall) - self._clock.to_active(entry.created_at))

    async def execute_drill(self, drill_id: str, *, actor: str = "unattributed") -> DrillEntry:
```

**P-DC-4** (`src/probos/cognitive/drill_calendar.py`; lines 96-113)

SEARCH:
```
        entry = self._drills.get(drill_id)
        if entry is None:
            raise KeyError(f"AD-628d: unknown drill_id {drill_id!r}")
        result = await self._harness.run_test(
            entry.agent_id, entry.qualification_test, self._runtime,
        )
        updated = replace(entry, status="executed", result=result)
        self._drills[drill_id] = updated
        return updated

    def mark_missed(self, drill_id: str) -> DrillEntry:
        """Mark a drill as missed."""
        entry = self._drills.get(drill_id)
        if entry is None:
            raise KeyError(f"AD-628d: unknown drill_id {drill_id!r}")
        updated = replace(entry, status="missed")
        self._drills[drill_id] = updated
        return updated
```
REPLACE:
```
        entry = self._drills.get(drill_id)
        if entry is None:
            raise KeyError(f"AD-628d: unknown drill_id {drill_id!r}")
        result = await self._harness.run_test(
            entry.agent_id, entry.qualification_test, self._runtime,
        )
        updated = replace(entry, status="executed", result=result, result_ref=_result_ref(result))
        self._drills[drill_id] = updated
        self._record(updated, actor)
        return updated

    def mark_missed(self, drill_id: str, *, reason: str = "", actor: str = "unattributed") -> DrillEntry:
        """Mark a drill as missed, with ``reason``; AD-628i records the change with ``actor``."""
        entry = self._drills.get(drill_id)
        if entry is None:
            raise KeyError(f"AD-628d: unknown drill_id {drill_id!r}")
        updated = replace(entry, status="missed", reason=reason)
        self._drills[drill_id] = updated
        self._record(updated, actor)
        return updated
```

**P-DC-5** (`src/probos/cognitive/drill_calendar.py`; lines 118-119, the end of the file)

SEARCH:
```
    def list_drills_for_agent(self, agent_id: str) -> list[DrillEntry]:
        return [e for e in self._drills.values() if e.agent_id == agent_id]
```
REPLACE:
```
    def list_drills_for_agent(self, agent_id: str) -> list[DrillEntry]:
        return [e for e in self._drills.values() if e.agent_id == agent_id]

    def _record(self, entry: DrillEntry, actor: str) -> None:
        """Queue one change-record row holding ``entry`` as it is now, only when ``persistence`` is ``"intact"``."""
        if self._store is None or self.persistence != "intact":
            return
        wall = self._wall_fn()
        self._store.append(DrillEvent(
            drill_id=entry.drill_id,
            kind=entry.status,
            agent_id=entry.agent_id,
            qualification_test=entry.qualification_test,
            scheduled_at=entry.scheduled_at,
            created_at=entry.created_at,
            result_ref=entry.result_ref,
            reason=entry.reason,
            actor=actor,
            wall=wall,
            active=None if self._clock is None else self._clock.to_active(wall),
        ))


def _result_ref(result: "TestResult") -> str:
    """``<test name>@<timestamp>``: where ``result`` is stored in qualification_results beside its agent.

    A locator, not that table's key: the table's key is a uuid made at insert.
    """
    return f"{result.test_name}@{result.timestamp!r}"


def _replay(events: Sequence[DrillEvent]) -> dict[str, DrillEntry]:
    """Rebuild every drill from the change record, oldest row first; each row holds the drill's whole state.

    Raises ``DrillCalendarStoreError`` when a row's ``kind == "scheduled"`` and its drill was
    already seen, or its kind is another and its drill was not yet seen.
    """
    drills: dict[str, DrillEntry] = {}
    for event in events:
        seen = event.drill_id in drills
        if (event.kind == "scheduled") == seen:
            raise DrillCalendarStoreError(
                f"AD-628i: change-record row {event.kind!r} for drill {event.drill_id!r} "
                f"{'repeats its schedule' if seen else 'has no schedule before it'}"
            )
        drills[event.drill_id] = DrillEntry(
            drill_id=event.drill_id,
            agent_id=event.agent_id,
            qualification_test=event.qualification_test,
            scheduled_at=event.scheduled_at,
            status=event.kind,  # type: ignore[arg-type]
            result=None,
            created_at=event.created_at,
            result_ref=event.result_ref,
            reason=event.reason,
        )
    return drills
```

### Section 3: runtime, shutdown, reset

**P-RT-1** (`src/probos/runtime.py`; lines 3653-3655)

SEARCH:
```
        self.skill_readiness_service = None
        self.drill_calendar = None
        self.readiness_reporter = None
```
REPLACE:
```
        self.skill_readiness_service = None
        self.drill_calendar = None
        self.drill_calendar_store = None  # AD-628i: the calendar's change record; shutdown() stops it
        self.readiness_reporter = None
```

**P-RT-2** (`src/probos/runtime.py`; lines 3698-3702)

SEARCH:
```
            if self._qualification_harness is not None:
                from probos.cognitive.drill_calendar import DrillCalendar
                self.drill_calendar = DrillCalendar(
                    self._qualification_harness, runtime=self,
                )
```
REPLACE:
```
            if self._qualification_harness is not None:
                from probos.cognitive.drill_calendar import DrillCalendar
                from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB, DrillCalendarStore

                # AD-628i: the calendar reloads its drills from its own store and measures due times on the
                # vessel-active clock. load() raises no Exception: a store it cannot read leaves the calendar
                # in memory with persistence "unknown", and the error is logged.
                self.drill_calendar_store = DrillCalendarStore(
                    db_path=str(self._data_dir / DRILL_CALENDAR_DB),
                )
                self.drill_calendar = DrillCalendar(
                    self._qualification_harness, runtime=self,
                    store=self.drill_calendar_store, clock=self.vessel_clock,
                )
                await self.drill_calendar.load()
```

**P-SD-1** (`src/probos/startup/shutdown.py`; lines 2015-2016)

SEARCH:
```
    # Stop Qualification Store (AD-566a)
    qual_store = getattr(runtime, "_qualification_store", None)
```
REPLACE:
```
    # AD-628i: stop the drill calendar's store: the queued change-record rows are committed, then the
    # handle is released. The calendar and LIMDU keep their in-memory drills.
    _drill_calendar_store = getattr(runtime, "drill_calendar_store", None)
    if _drill_calendar_store is not None:
        with steps("drill calendar store stop", _drill_calendar_store):
            await _drill_calendar_store.stop()
        runtime.drill_calendar_store = None

    # Stop Qualification Store (AD-566a)
    qual_store = getattr(runtime, "_qualification_store", None)
```

**P-MN-1** (`src/probos/__main__.py`; lines 2809-2810)

SEARCH:
```
            # BF-1018: the stasis ledger goes with the session record it bounds (a soft reset keeps both)
            "vessel_clock.db",
```
REPLACE:
```
            # BF-1018: the stasis ledger goes with the session record it bounds (a soft reset keeps both)
            "vessel_clock.db",
            # AD-628i: the drill calendar measures due times on that ledger, and its drills are the old crew's
            "drill_calendar.db",
```

**P-MN-2** (`src/probos/__main__.py`; line 2910)

SEARCH:
```
        "vessel_clock.db": "Vessel clock stasis ledger",
```
REPLACE:
```
        "vessel_clock.db": "Vessel clock stasis ledger",
        "drill_calendar.db": "Drill calendar change record",
```

### Section 4: census rows

**P-T1419-1** (`tests/test_issue1419_failed_start_rollback.py`; lines 1199-1200)

SEARCH:
```
    ("_drift_scheduler", "drift scheduler stop"),
    ("_qualification_store", "qualification store stop"),
```
REPLACE:
```
    ("_drift_scheduler", "drift scheduler stop"),
    ("drill_calendar_store", "drill calendar store stop"),  # AD-628i: its queued rows, then its handle
    ("_qualification_store", "qualification store stop"),
```

**P-CF-1** (`tests/fixtures/ad1346_store_census.py`; line 116)

SEARCH:
```
    "src/probos/cognitive/counselor.py": System(SHIP, "cognitive profiles and assessments, keyed by the agent assessed (D239)"),
```
REPLACE:
```
    "src/probos/cognitive/counselor.py": System(SHIP, "cognitive profiles and assessments, keyed by the agent assessed (D239)"),
    "src/probos/cognitive/drill_calendar_store.py": System(SHIP, "the drill calendar's change record: each drill scheduled, executed or marked missed (AD-628i)"),
```

**P-T1346-1** (`tests/test_ad1346_admission_store_census.py`; lines 112-113)

SEARCH:
```
    assert kinds == {"System": 67, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py
    assert len(found) == 80 and len(scoped) == 12, (len(found), sorted(scoped))
```
REPLACE:
```
    assert kinds == {"System": 68, "OutsideRuntime": 1}, kinds  # BF-1018: substrate/vessel_clock.py; AD-628i: cognitive/drill_calendar_store.py
    assert len(found) == 81 and len(scoped) == 12, (len(found), sorted(scoped))
```

### Section 5: trackers

**P-T1** (`PROGRESS.md`; the title, line 1). Replace `YYYY-MM-DD` with the UTC date of the tracker commit (P-T1 and P-T6); change no other text.

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-628i S1 (YYYY-MM-DD), #1928 -- the drill calendar keeps its drills across a restart and measures each due time in vessel-active time; S2 and S3 remain.**
- **Store.** New `cognitive/drill_calendar_store.py` (`DrillCalendarStore`; store `drill_calendar.db`, declared as `cognitive.drill-calendar`, through the `ConnectionFactory`). One append-only `drill_event` row per change (scheduled, executed, missed), holding the drill's whole state, the actor, the wall time and the vessel-active time; schema version 1 in `PRAGMA user_version`. `DrillCalendar.load()` replays it at boot, and drill ids go on after the highest stored one. One writer task commits queued rows in order, so LIMDU's synchronous `schedule_drill` call is unchanged.
- **Due time.** A drill is due once `scheduled_at` minus the wall time it was scheduled has passed in vessel-active time on `runtime.vessel_clock` (BF-1018). A stasis postpones it by the stasis, so no drill comes due during one and no stasis state is needed. Without a clock the AD-628d wall rule applies.
- **Fails safe.** A store that cannot be read, a schema version other than 0 or 1, a failed `PRAGMA quick_check` or a change record that does not replay leaves `persistence` at `unknown`, logs an error, loads no stored drill and writes nothing; the calendar goes on in memory. A failed write does the same from then on. `confirmed_intact_at` holds the wall time of the last load that replayed the store. The runtime starts the store in `start()` and `shutdown()` stops it (step `drill calendar store stop`, in the rollback census). Reset tier 2 removes the file; a soft reset keeps it.
- **Remaining.** S2: the periodic check that executes a due drill or marks it missed, its durable notices and miss counts, and one digest to the Training Officer after a resume. S3: the Training Officer's read-only query tool and its "no drills have been scheduled" answer. Guard: `tests/test_ad628i_drill_calendar_persistence.py`. The Captain restarts the vessel after the merge. Contract `prompts/ad-628i-s1-drill-calendar-persistence.md`.
```

**P-T2** (`PROGRESS.md`; line 37)

SEARCH:
```
**BF-1045 (2026-12-06), #2087 -- open: the test map capture runs its passes under the wrapper's interpreter, python.exe by default, without a window.**
```
REPLACE:
```
**BF-1045 (2026-12-06), #2087 -- the test map capture runs its passes under the wrapper's interpreter, python.exe by default, without a window.**
```

**P-T3** (`PROGRESS.md`; line 42)

SEARCH:
```
- **Next.** The next scheduled night's map outcome, recorded on #1968. Night 1's PermissionError: a test-side race on the TEMP volume, repaired as BF-1046 (#2088) in the same batch. Contract `prompts/bf-1045-nightly-capture-console-python.md`.
```
REPLACE:
```
- **Outcome.** The night of 2026-12-07 captured the nightly's first map (#1968, comment 7477348772); #2087 is complete. Night 1's PermissionError: a test-side race on the TEMP volume, repaired as BF-1046 (#2088) in the same batch. Contract `prompts/bf-1045-nightly-capture-console-python.md`.
```

**P-T4** (`PROGRESS.md`; line 44)

SEARCH:
```
**BF-1046 (2026-12-06), #2088 -- open: the concurrent-probe test treats a release file it cannot open yet as not released yet.**
```
REPLACE:
```
**BF-1046 (2026-12-06), #2088 -- the concurrent-probe test treats a release file it cannot read yet as not released yet.**
```

**P-T5** (`PROGRESS.md`; line 50)

SEARCH:
```
- **Next.** The next scheduled night's map, recorded on #1968, #2087 and #2088. Contract `prompts/bf-1046-released-probe-sharing-violation.md`.
```
REPLACE:
```
- **Outcome.** The night of 2026-12-07 captured the nightly's first map (#1968, comment 7477348772); #2088 is complete. Contract `prompts/bf-1046-released-probe-sharing-violation.md`.
```

**P-T6** (`DECISIONS.md`; the era heading, line 11)

SEARCH:
```
## Era V — Civilization (Phases 31-36)
```
REPLACE:
```
## Era V — Civilization (Phases 31-36)

### AD-628i S1 -- the drill calendar persists in its own append-only store and measures due times in vessel-active time (YYYY-MM-DD, #1928)

- **Owner.** `DrillCalendar` (`cognitive/drill_calendar.py`) stays the domain owner; its AD-628d API is kept, with keyword-only additions. The new `DrillCalendarStore` (`cognitive/drill_calendar_store.py`) owns the file and its lifecycle. The runtime holds both (`runtime.drill_calendar`, `runtime.drill_calendar_store`), so the store's connection sits one attribute deep, where BF-882's last-resort release reaches it when its stop fails in a startup rollback.
- **Due time.** Stored: `scheduled_at` (wall, as LIMDU passes it) and `created_at` (wall time of the schedule call). Rule: due when vessel-active time since `created_at` reaches `scheduled_at - created_at`. Rejected: an active timestamp fixed at schedule time, which is wrong when a drill scheduled with no clock is later read with one; wall time alone, which counts a stasis. Both stored values are wall-clock, as BF-1018 requires, and with an empty ledger the rule is the AD-628d one.
- **Stasis state.** None. With due times in vessel-active time a drill cannot come due during a stasis, so the crew's proposed `excused_stasis` reduces to "not due yet". A drill already overdue before the stop is still overdue at resume, and S2 decides it. S2's readiness report counts the drills whose wall `scheduled_at` fell inside a recorded stasis from the clock's ledger, with no state of its own.
- **Missing file.** Read as a first boot (a new, empty, intact store). It cannot be told apart from a deleted file without a second record; a tier 2 reset deletes it on purpose. Recorded as a limit.
- **Integrity.** Schema version and `PRAGMA quick_check`, both checked before any write, and a replay check: each drill's first row is its schedule and no drill is scheduled twice (also a unique index). No hash chain: the only writers that could edit the file by hand are same-user processes outside ProbOS.
- **Split.** S1 writes every column it creates. S2 adds its notices and miss counts in schema version 2 (a new table, migrated in `start()`); S3 only reads.
```

## 7. Tests

CREATE: `tests/test_ad628i_drill_calendar_persistence.py`

```python
"""AD-628i (#1928) S1: the drill calendar keeps its drills across a restart and measures due times in vessel-active time.

Every store lives in the test's own temporary directory: no test reads or writes the
vessel's data directory. Wall time is a settable function, so every expected value is exact.
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.cognitive import qualification
from probos.cognitive.drill_calendar import DrillCalendar
from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB, SCHEMA_VERSION, DrillCalendarStore, DrillEvent
from probos.storage.sqlite_factory import default_factory
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a fixed wall epoch, as in tests/test_bf1018_vessel_clock.py


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _harness(wall: _Wall) -> Any:
    """A harness with one registered test, ``test_a``, whose result carries the wall time of the run."""
    harness = MagicMock()
    type(harness).registered_tests = property(lambda self: {"test_a": MagicMock()})
    harness.run_test = AsyncMock(side_effect=lambda agent_id, test_name, runtime: qualification.TestResult(
        agent_id=agent_id, test_name=test_name, tier=1, score=0.9, passed=True,
        timestamp=wall.t, duration_ms=5.0,
    ))
    return harness


async def _calendar(
    db: Path, wall: _Wall, *, clock: VesselClock | None = None, factory: Any = None,
) -> tuple[DrillCalendar, DrillCalendarStore]:
    store = DrillCalendarStore(db_path=str(db), connection_factory=factory)
    calendar = DrillCalendar(_harness(wall), store=store, clock=clock, wall_fn=wall)
    await calendar.load()
    return calendar, store


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


class _Connection:
    """A real connection that answers ``PRAGMA quick_check`` with ``check`` and, with ``fail_inserts``, fails every INSERT."""

    def __init__(self, inner: Any, *, check: str, fail_inserts: bool) -> None:
        self._inner = inner
        self._check = check
        self._fail_inserts = fail_inserts
        self.inserts = 0

    async def execute(self, sql: str, *args: Any) -> Any:
        if sql == "PRAGMA quick_check":
            cursor = MagicMock()
            cursor.fetchone = AsyncMock(return_value=(self._check,))
            return cursor
        if sql.startswith("INSERT"):
            self.inserts += 1
            if self._fail_inserts:
                raise sqlite3.OperationalError("disk I/O error (injected)")
        return await self._inner.execute(sql, *args)

    async def executescript(self, sql: str) -> Any:
        return await self._inner.executescript(sql)

    async def commit(self) -> None:
        await self._inner.commit()

    async def close(self) -> None:
        await self._inner.close()


class _Factory:
    """A ``ConnectionFactory`` that wraps each real connection in a ``_Connection`` and keeps the last one."""

    def __init__(self, *, check: str = "ok", fail_inserts: bool = False) -> None:
        self.check = check
        self.fail_inserts = fail_inserts
        self.connection: _Connection | None = None

    async def connect(self, db_path: str, *, read_only: bool = False) -> _Connection:
        inner = await default_factory.connect(db_path)
        self.connection = _Connection(inner, check=self.check, fail_inserts=self.fail_inserts)
        return self.connection


# --- persistence --------------------------------------------------------------------------------------


async def test_a_drill_scheduled_before_a_restart_is_present_after_it_with_its_status(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    # LIMDU's call as limdu.py makes it: keywords, and a wall time 24 h out
    kept = calendar.schedule_drill(agent_id="agent-1", qualification_test="test_a", scheduled_at=B0 + DAY)
    run = calendar.schedule_drill("agent-2", "test_a", B0, actor="training-officer")
    lapsed = calendar.schedule_drill("agent-3", "test_a", B0)
    wall.t = B0 + 60.0
    await calendar.execute_drill(run)
    calendar.mark_missed(lapsed, reason="not run in its window", actor="drill-check")
    await store.stop()  # stop() commits the queued rows: no flush() before it
    assert calendar.persistence == "intact"

    wall.t = B0 + HOUR
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "intact" and again.confirmed_intact_at == B0 + HOUR
        assert again.get_drill(kept) == calendar.get_drill(kept)
        assert again.get_drill(kept).status == "scheduled" and again.get_drill(kept).created_at == B0
        executed = again.get_drill(run)
        assert executed.status == "executed" and executed.result is None
        assert executed.result_ref == f"test_a@{B0 + 60.0!r}" == calendar.get_drill(run).result_ref
        missed = again.get_drill(lapsed)
        assert missed.status == "missed" and missed.reason == "not run in its window"
        assert again.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-4"  # ids go on after the highest stored
    finally:
        await store2.stop()


async def test_the_change_record_keeps_each_change_with_its_actor_and_both_clocks(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    wall.t = B0 + 10.0
    calendar.mark_missed(did, reason="r", actor="drill-check")
    await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    assert _rows(db, "SELECT drill_id, kind, actor, reason, wall, active FROM drill_event ORDER BY seq") == [
        (did, "scheduled", "unattributed", "", B0, None),  # no clock: no active time
        (did, "missed", "drill-check", "r", B0 + 10.0, None),
    ]


# --- the due time on the vessel-active clock ---------------------------------------------------------


async def test_a_drill_due_during_a_four_day_stasis_is_neither_due_nor_missed_at_resume_and_comes_due_after_its_active_interval(
    tmp_path: Path,
) -> None:
    db, ledger, wall = tmp_path / DRILL_CALENDAR_DB, tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start()
    calendar, store = await _calendar(db, wall, clock=clock)
    did = calendar.schedule_drill(agent_id="agent-1", qualification_test="test_a", scheduled_at=B0 + DAY)
    wall.t = B0 + 2 * HOUR
    await store.stop()
    await clock.stop()  # the final last-alive mark: B0 + 2 h

    resume = B0 + 2 * HOUR + 4 * DAY
    wall.t = resume
    clock2 = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock2.start()
    calendar2, store2 = await _calendar(db, wall, clock=clock2)
    try:
        assert [(iv.start_wall, iv.end_wall) for iv in clock2.intervals()] == [(B0 + 2 * HOUR, resume)]
        entry = calendar2.get_drill(did)
        assert entry.status == "scheduled" and entry.scheduled_at < resume  # the AD-628d wall rule: due at resume
        assert calendar2.list_due_drills(before=resume) == []
        assert calendar2.active_seconds_until_due(entry, now_wall=resume) == 22 * HOUR
        assert calendar2.list_due_drills(before=resume + 22 * HOUR - 1.0) == []
        assert [e.drill_id for e in calendar2.list_due_drills(before=resume + 22 * HOUR)] == [did]
        wall.t = resume + HOUR
        calendar2.mark_missed(did, reason="checked after resume")
        await store2.flush()
        assert _rows(db, "SELECT wall, active FROM drill_event ORDER BY seq") == [
            (B0, B0),  # scheduled on the first clock, with an empty ledger
            (resume + HOUR, B0 + 3 * HOUR),  # 4 d of stasis left out
        ]
    finally:
        await store2.stop()
        await clock2.stop()


def test_without_a_clock_a_drill_is_due_at_its_wall_time_as_in_ad628d() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    assert calendar.persistence == "unpersisted"
    assert calendar.list_due_drills(before=B0 + DAY - 1.0) == []
    assert [e.drill_id for e in calendar.list_due_drills(before=B0 + DAY)] == [did]


# --- a store the calendar cannot read is never written -----------------------------------------------


async def test_a_store_that_is_not_a_database_leaves_the_calendar_unknown_in_memory_and_the_file_untouched(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    garbage = b"not a sqlite database, " * 64
    db.write_bytes(garbage)
    with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar"):
        calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown" and calendar.confirmed_intact_at is None
        assert any("drill calendar store could not be read" in r.getMessage() for r in caplog.records)
        did = calendar.schedule_drill("agent-1", "test_a", B0)  # LIMDU's path still works, in memory
        assert calendar.get_drill(did) is not None
    finally:
        await store.stop()
    assert db.read_bytes() == garbage


async def test_a_store_of_a_later_schema_version_is_refused_and_never_written(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    _first, store = await _calendar(db, wall)
    await store.stop()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
        conn.commit()
    finally:
        conn.close()
    later, store2 = await _calendar(db, wall)
    try:
        assert later.persistence == "unknown"
        later.schedule_drill("agent-1", "test_a", B0)
        await store2.flush()
    finally:
        await store2.stop()
    assert _rows(db, "SELECT count(*) FROM drill_event") == [(0,)]
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION + 1,)]


async def test_a_change_record_row_without_its_schedule_fails_the_whole_load(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0)
    await store.stop()
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(
            "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, reason, actor, wall) "
            "VALUES ('drill-9', 'missed', 'agent-9', 'test_a', ?, '', 'by hand', ?)",
            (B0, B0),
        )
        conn.commit()
    finally:
        conn.close()
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "unknown"
        assert again.get_drill(did) is None  # no stored drill is loaded
    finally:
        await store2.stop()


async def test_a_store_whose_integrity_check_fails_is_refused_and_never_written(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    factory = _Factory(check="*** in database main ***\nPage 3: btreeInitPage() returns error code 11")
    calendar, store = await _calendar(db, wall, factory=factory)
    try:
        assert calendar.persistence == "unknown"
        calendar.schedule_drill("agent-1", "test_a", B0)
        await store.flush()
        assert factory.connection is not None and factory.connection.inserts == 0
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(0,)]  # no schema was written


async def test_a_failed_write_turns_persistence_unknown_and_the_calendar_writes_no_more(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    factory = _Factory(fail_inserts=True)
    with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar_store"):
        calendar, store = await _calendar(db, wall, factory=factory)
        try:
            assert calendar.persistence == "intact"
            first = calendar.schedule_drill("agent-1", "test_a", B0)
            await store.flush()
            assert calendar.persistence == "unknown"
            calendar.schedule_drill("agent-2", "test_a", B0)
            await store.flush()
            assert factory.connection is not None and factory.connection.inserts == 1
            assert calendar.get_drill(first) is not None
        finally:
            await store.stop()
    assert sum("could not write its change record" in r.getMessage() for r in caplog.records) == 1


async def test_a_new_store_is_intact_and_empty_and_records_when_it_was_confirmed(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "intact" and calendar.confirmed_intact_at == B0
        assert calendar.list_drills_for_agent("agent-1") == [] and calendar.list_due_drills(before=B0) == []
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(SCHEMA_VERSION,)]
    assert _rows(db, "SELECT count(*) FROM drill_event") == [(0,)]


async def test_the_store_stop_is_safe_before_start_and_twice_and_a_row_after_it_is_dropped(tmp_path: Path) -> None:
    store = DrillCalendarStore(db_path=str(tmp_path / DRILL_CALENDAR_DB))
    await store.stop()
    assert await store.start() == []
    handle = store._db
    await store.stop()
    with pytest.raises(ValueError):  # the released connection refuses work
        await handle.execute("SELECT 1")
    await store.stop()
    assert store.write_failed is False
    store.append(DrillEvent("drill-1", "scheduled", "agent-1", "test_a", B0, B0, None, "", "unattributed", B0, None))
    assert store.write_failed is True


# --- reset --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("soft", "kept"), [(True, True), (False, False)])
def test_recommissioning_removes_the_drill_calendar_and_a_soft_reset_keeps_it(
    tmp_path: Path, soft: bool, kept: bool,
) -> None:
    from probos.__main__ import _cmd_reset

    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / DRILL_CALENDAR_DB).write_bytes(b"")
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    args = argparse.Namespace(
        yes=True, soft=soft, full=False, dry_run=False, wipe_records=False, config=None, data_dir=data_dir,
    )
    config = MagicMock()
    config.knowledge.repo_path = str(knowledge)
    config.archive.enabled = False  # as tests/test_bf1018_vessel_clock.py: the tier loop, not the promotion
    with patch("probos.__main__._load_config_with_fallback", return_value=(config, None)):
        with patch("probos.__main__._default_data_dir", return_value=data_dir):
            assert _cmd_reset(args) == 0
    assert (data_dir / DRILL_CALENDAR_DB).exists() is kept
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad628i_drill_calendar_persistence.py tests/test_ad628_crew_skill_readiness.py tests/test_issue1419_failed_start_rollback.py tests/test_ad1346_admission_store_census.py tests/test_ad1256_store_registry.py tests/test_ad1265_backup_coverage.py tests/test_bf1018_vessel_clock.py tests/test_reset_integration.py tests/test_bf902_fts_reconciliation.py tests/test_bf1017_alert_persistence.py tests/test_ad1340_s1_restore_reset.py tests/test_ad1341_s6_clean_slate.py tests/test_ad1341_s1_reset_and_erase.py tests/test_ad1341_s6_nature_description.py tests/test_ad1341_s6_records_snapshot.py tests/test_ad1378_s2_config.py tests/test_ad1378_s2b_nature.py tests/test_proactive.py tests/test_identity_deterministic.py tests/test_distribution.py tests/test_issue1452_stop_leftovers.py tests/test_ad1240_workspace_result_lifecycle.py tests/test_bf598_shutdown_idempotency.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built.** By text search of `tests/`, `src/` and `scripts/` for every changed or added name, and by reading each hit that constructs, calls or fakes the owner. Section 17 rows C1 to C8 list the hits. The set holds:
- every touched test file;
- every file that names the calendar, LIMDU or the reset table;
- the files whose tests check what a stop leaves behind;
- the census and registry tests, the layer test and the ledger test.

Five files that name `_file_purpose` or call `_cmd_reset(` were not read hit by hit, so they are in the set rather than excluded with a reason.

**Limit of this command.** `ProbOSRuntime.start` now builds and loads the store in every real runtime that has a skill service and a qualification harness (`runtime.py:3657`, `:3698`), and `shutdown()` stops it. No text search can list the tests that boot a real runtime, and no per-test measurement was taken (unlike BF-1018's A20f). This command is the quick check of the immediate consumers; the broad gate is the complete check.

**Preflight checks:**

```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check
```

- Expected store registry output: one declaration and one store module more than the base, with undeclared and baselined unchanged. The base line, measured by the gate preflight on main `d7372763`, is `declarations=27, store modules=74, undeclared=47, baselined=47` (it counts the vessel clock's store); after this change it is `declarations=28, store modules=75, undeclared=47, baselined=47`.
- Expected architecture output: no new row. Baselines are `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`. `DrillCalendar` has 12 direct methods and `DrillCalendarStore` 7, against a limit of 15 (`check_architecture_principles.py:188`). The writer task is assigned (`self._writer = ...`), and only a bare-expression `create_task` counts as unowned (`:652-677`).

**Collected cases:**
- new file: 13;
- `test_issue1419_failed_start_rollback.py`: +2;
- every other file: unchanged.

**B1 (each new or changed test on the base source, with the test edits applied):**

| Test | First failing line at the base |
|---|---|
| all 13 cases of `test_ad628i_drill_calendar_persistence.py` | collection: `:20` `ModuleNotFoundError: probos.cognitive.drill_calendar_store` |
| `test_issue1419...::test_every_guarded_step_in_shutdown_has_a_case_in_this_file` | `:1440` (the new row's label has no step) |
| `test_issue1419...::test_a_rollback_goes_on_past_a_teardown_step_that_raises[drill calendar store stop]` | `:1514` `len(named) == 1` |
| `test_issue1419...::test_without_rollback_a_teardown_step_that_raises_still_propagates[drill calendar store stop]` | `:1527` (`pytest.raises` sees no error) |
| `test_issue1419...::test_a_rollback_with_no_failed_step_asks_each_component_once_and_closes_nothing` | `:1942` (`drill_calendar_store.stop` count 0) |
| `test_ad1346_admission_store_census.py::test_every_file_with_a_sql_write_statement_is_a_row_and_every_row_is_one` | `:110` (the new row names a file with no SQL write) |

**Mutation table:** this is the campaign of record. Each mutant is a single-line anchor, replaced in place with a `.mutbak` sibling and restored in `finally`. Kill command (K1): `pytest tests/test_ad628i_drill_calendar_persistence.py -q -n 0 -p no:randomly`. Kill command (K2): `pytest tests/test_issue1419_failed_start_rollback.py -q -n 0 -p no:randomly -k "guarded or each_component_once or hands_that_component or teardown_step"`. Run the unmutated baseline first. An anchor that is not found is INERT.

| # | File | Anchor (occurrence) | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| M1 | drill_calendar.py | `        return lead - (self._clock.to_active(now_wall) - self._clock.to_active(entry.created_at))` | `        return entry.scheduled_at - now_wall` | due time on active time | K1 four_day |
| M2 | drill_calendar.py | `        if self._clock is None or entry.created_at is None:` | `        if True:` | same | K1 four_day |
| M3 | drill_calendar.py | `                self._next_id = max(self._next_id, int(number))` | `                pass` | ids go on after a reload | K1 restart (`drill-4`) |
| M4 | drill_calendar.py | `        if self._store is None or self.persistence != "intact":` | `        if self._store is None:` | no write to an unread store | K1 later_schema_version |
| M5 | drill_calendar_store.py | `        if version not in (0, SCHEMA_VERSION):` | `        if False:` | version refused | K1 later_schema_version |
| M6 | drill_calendar_store.py | `        if check != "ok":` | `        if False:` | integrity check | K1 integrity_check |
| M7 | drill_calendar.py | `        if (event.kind == "scheduled") == seen:` | `        if False:` | replay check | K1 without_its_schedule |
| M8 | drill_calendar_store.py | `                self.write_failed = True` (16 spaces, in `_drain`) | `                pass` | a failed write is reported | K1 failed_write |
| M9 | drill_calendar_store.py | `            self._pending.pop(0)` | `            pass` | each row written once | K1 restart (run with `-k restart`: a whole-file run then hangs in a later case) |
| M10 | drill_calendar_store.py | `            await self.flush()` | `            pass` | stop commits the queue | K1 restart |
| M11 | drill_calendar.py | `        self._record(entry, actor)` | `        pass` | schedule recorded | K1 restart |
| M12 | drill_calendar.py | `        self._record(updated, actor)` (1st, `execute_drill`) | `        pass` | execution recorded | K1 restart |
| M13 | drill_calendar.py | `        self._record(updated, actor)` (2nd, `mark_missed`) | `        pass` | miss recorded | K1 restart, change_record |
| M14 | drill_calendar.py | `            active=None if self._clock is None else self._clock.to_active(wall),` | `            active=None,` | both clocks logged | K1 four_day |
| M15 | drill_calendar.py | `            status=event.kind,  # type: ignore[arg-type]` | `            status="scheduled",` | status restored | K1 restart |
| M16 | drill_calendar.py | `        self.confirmed_intact_at = self._wall_fn()` | `        pass` | confirmation time | K1 restart, new_store |
| M17 | drill_calendar.py | `        if not self._loaded or self._store.write_failed:` | `        if not self._loaded:` | unknown after a failed write | K1 failed_write |
| M18 | drill_calendar.py | `        updated = replace(entry, status="executed", result=result, result_ref=_result_ref(result))` | `        updated = replace(entry, status="executed", result=result)` | result reference kept | K1 restart |
| M19 | drill_calendar.py | `        updated = replace(entry, status="missed", reason=reason)` | `        updated = replace(entry, status="missed")` | reason kept | K1 restart, change_record |
| M20 | drill_calendar.py | `            created_at=self._wall_fn(),` | `            created_at=None,` | measured from the schedule call | K1 four_day |
| M21 | drill_calendar_store.py | `        if self._db is None:` | `        if False:` | a row after stop is dropped and reported | K1 stop_is_safe |
| M22 | __main__.py | `            "drill_calendar.db",` | `            "drill_calendar.db.unused",` | tier 2 removes the store | K1 recommissioning (the `[False-False]` case) |
| M23 | shutdown.py | `            await _drill_calendar_store.stop()` | `            pass` | shutdown stops the store | K2 |
| M24 | runtime.py | `                await self.drill_calendar.load()` | `                pass` | the runtime loads the calendar | **not unit-killed**; review + live check L1 |
| M25 | runtime.py | `                    store=self.drill_calendar_store, clock=self.vessel_clock,` | `                    store=self.drill_calendar_store,` | the runtime passes its clock | **not unit-killed**; review + live check L3 |
| M26 | drill_calendar_store.py | `                await db.close()` | `                pass` | the handle is released (`tests/test_issue1452_stop_leftovers.py` does not catch this mutant: aiosqlite finalises an unreferenced connection) | K1 stop_is_safe |
| M27 | drill_calendar_store.py | `            await asyncio.shield(writer)` | `            await writer` | a cancelled flush leaves the writer running | **survives**: no test cancels a flush; review |

Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing test.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of sections 6 and 7 matches exactly once. A Glob for `src/probos/cognitive/drill_calendar_store.py` and `tests/test_ad628i*` returns nothing.
2. **Apply** with the oracle. The output is byte for byte the blocks. Checkpoints:
   - `drill_calendar_store.py` is 202 lines and the test file 355 lines;
   - `DrillCalendar` has 12 direct methods and `DrillCalendarStore` 7;
   - `pytest --collect-only -q tests/test_ad628i_drill_calendar_persistence.py` lists 13.
3. **Run the focused command and the preflight checks** (section 8).
4. **Mutation campaign** M1 to M23 and M26 to M27. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** P-T1 to P-T6 are already applied by the oracle; substitute `YYYY-MM-DD`. Then run `gen_ad_ledger.py`, then `gen_ad_ledger.py --check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 14 files (10 code, 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-628i-s1` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-628i-s1 --receipt logs/gates/ad-628i-s1.receipt.json` without `--workers` (**Gate workers**).
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits. The nightly needs the machine quiet from 07:50Z to 09:15Z.

Any change after the gate invalidates it. A move of main into `PROGRESS.md`, `DECISIONS.md`, the ledger pair, `src/`, `tests/` or `scripts/` after the gate means gating the merged head again.

## 11. Review (one round, `git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- `schedule_drill`, `get_drill`, `list_drills_for_agent` and `mark_missed` stay synchronous, and every AD-628d call form is still valid, including LIMDU's keyword call (`limdu.py:135-139`).
- With `clock=None` and no store, every AD-628d result is what it was. `list_due_drills` reduces to `scheduled_at <= before` when `self._clock is None or entry.created_at is None`.
- `active_seconds_until_due` reads both times through `to_active`; it does not use `active_elapsed`, whose `max(0, ...)` would change the comparison. On an empty ledger it equals `scheduled_at - now_wall`.
- Nothing is written to the store unless `persistence == "intact"`:
  - `start()` issues no write before the version check and `quick_check` pass;
  - a load failure or a write failure leaves `persistence` at `"unknown"`.
- `drill_calendar_store.py` holds no UPDATE and no DELETE. Each row holds the whole entry, the actor, `wall` and `active`, and `active` is NULL exactly when the calendar has no clock.
- The writer task is stored and named. `flush()` awaits it through `asyncio.shield`. `stop()` releases the connection in `finally`, is safe before `start()` and when called twice, and leaves no running task when not cancelled (a non-daemon aiosqlite worker must not outlive shutdown).
- `load()` raises no `Exception`, and the runtime's start does not depend on the store.
- The new `shutdown()` step passes the object whose `stop()` it awaits, and it is listed in the rollback census (`tests/test_issue1419_failed_start_rollback.py:1167-1221`).
- The declaration's `owner_module` and `owner_symbol` resolve, and the AD-1346 census row and counts match the one new SQL-write file.
- Tier 2 lists `drill_calendar.db`, and tier 1 does not.
- Every condition stated in a docstring or comment is the check the code makes (section 16, "Conditions").
- The consumers that must accept the change:
  - LIMDU (`limdu.py:128-145`);
  - the AD-628d tests (`tests/test_ad628_crew_skill_readiness.py:330-410`; `:364` writes `cal._drills[d2]` directly, which still holds `DrillEntry` values);
  - `ProbOSRuntime.start` (`runtime.py:3698-3736`: LIMDU is wired after `load()`);
  - BF-882's rollback (a connection one attribute deep);
  - the store registry and the AD-1346 census;
  - and S2/S3 through section 1.

## 12. PR body

> AD-628i S1 (`Refs #1928`; #1928 stays open for S2 and S3): the drill calendar keeps its drills across a restart in a new append-only store, `drill_calendar.db` (`DrillCalendarStore`, through the `ConnectionFactory`, declared as `cognitive.drill-calendar`), and measures each due time in vessel-active time on `runtime.vessel_clock`, so a drill scheduled before a stasis is postponed by the stasis instead of coming due during it. A store the calendar cannot read leaves it in memory with `persistence` `unknown`, logged, and is never written. BF-1045 and BF-1046 tracker entries now read complete (both issues done on 2026-12-07). Tests: `tests/test_ad628i_drill_calendar_persistence.py` (13). Review: <rounds and outcome>. Size findings: <n> (each named: deleted in round <k>, deleted without re-review, or filed). Gate: `ad-628i-s1`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-628i-s1.receipt.json`. **The Captain restarts the vessel after the merge.** Live checks after that restart: L1, the data directory holds `drill_calendar.db` with `PRAGMA user_version` 1, the boot log shows `AD-628i: drill calendar loaded <n> drills from <m> change-record rows`, and no `AD-628i: the drill calendar store could not be read`. L2, at the next restart the same line reports at least the same `<n>` and `<m>`. L3, once LIMDU schedules a drill, `SELECT drill_id, kind, actor, wall, active FROM drill_event` (read-only) shows its row with `active` not NULL. Remaining on #1928: S2 (the periodic check, missed-drill observations to the Training Officer, one digest after a resume) and S3 (the lapse check Tucker runs from his tools, or "no drills have been scheduled").

## 13. What this does not change

- `limdu.py` (its remediation rules and its call), `training_officer.py`, `qualification.py`, `vessel_clock.py`, `holodeck/scenarios.py`, `config/system.yaml`, `config.py`.
- AD-628d's transitions: `execute_drill` and `mark_missed` still accept a drill in any status. S2 checks the status before it calls them.
- No periodic check, no missed-drill observation, no notice or miss count, no digest (S2); no query tool (S3).
- No restore of drills lost in earlier restarts; no new drill type.
- The Training Officer's `schedule_drill` intent (`training_officer.py:30-32`, `:73`, `:92`) has no handler that calls the calendar. Nothing here wires one; it is named for S3.

## 14. Tracking

- `PROGRESS.md` (P-T1 to P-T5), `DECISIONS.md` (P-T6), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row.

## 15. Acceptance criteria

- The 13 new tests pass and every focused file stays green.
- A drill scheduled before a restart is present after it (restart test); a drill due during a simulated 4-day stasis is neither due nor missed at resume and comes due after the vessel-active interval (four_day test, on the BF-1018 clock).
- The preflight checks are green with the counts of section 8.
- M1 to M23 and M26 KILLED; M24 and M25 are covered by review and the live checks; M27 survives for the reason given.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-07, main `d7372763`)

| Claim | Location |
|---|---|
| Calendar module, letter reserved, in-memory dict, wall rule, sync API | `cognitive/drill_calendar.py:3-4`, `:16`, `:19-28`, `:34-43`, `:53-81`, `:83-88`, `:90-104` (`:94` holds a non-ASCII arrow), `:106-113`, `:115-119` |
| LIMDU's call | `cognitive/limdu.py:24` (TYPE_CHECKING import), `:55`, `:61`, `:129` `scheduled_at = time.time() + 86400.0`, `:135-139`, `:143` |
| Runtime: clock, harness, calendar, LIMDU wiring, data dir, start | `runtime.py:1606-1607`, `:3074-3080`, `:3174-3186`, `:3652-3656`, `:3657`, `:3698-3702`, `:3712-3736`, `:670`, `async def start` `:2830` (next method `:3895`) |
| A failed clock start leaves `runtime.vessel_clock` set | `startup/cognitive_services.py:645-658` |
| Clock API | `substrate/vessel_clock.py:298-304` (`to_active`), `:329-389` (`start`), `:391-405` (`stop`) |
| Shutdown neighbours | `startup/shutdown.py:2015-2021` (qualification store), `:2029-2043` (tracker, clock) |
| Rollback census and its checks | `tests/test_issue1419_failed_start_rollback.py:1167-1220`, `:1249`, `:1327-1328`, `:1436-1440`, `:1443-1467`, `:1500-1528`, `:1941` |
| `BareRuntime` reads unknown names as None | `tests/fixtures/runtime_lifecycle.py:571-574` (per BF-1018 section 17, A20f) |
| AD-1346 census | `tests/fixtures/ad1346_store_census.py:37-44`, `:113-117`, `:179`; `tests/test_ad1346_admission_store_census.py:106-113` |
| Registry rules | `scripts/check_store_registry.py:183-195`, `:252-256`, `:498-526`, `:1234-1253` |
| Cognitive declarations end | `src/probos/cognitive/storage_declarations.py:263-290` |
| Architecture limits; assigned `create_task` is not unowned | `scripts/check_architecture_principles.py:187-188`, `:651-677`; `broad_create_task` report-only `:501`, `:662`, `:668`, `:1071` |
| Reset tiers and purposes | `__main__.py:2793-2832`, `:2809-2810`, `:2906-2910` |
| TestResult key fields; results table; `run_test` | `cognitive/qualification.py:70-92`, `:123-135`, `:404-406` |
| Connection protocol and factory | `protocols.py:325-369`; `storage/sqlite_factory.py:18-42` |
| AD-628d tests | `tests/test_ad628_crew_skill_readiness.py:322-327`, `:330-410`, `:364`, `:848-852` |
| asyncio mode | `pyproject.toml:181` `asyncio_mode = "auto"` |
| Line endings | `git ls-files --eol`: all ten edited files `i/lf w/crlf` |
| Ledger status words | `scripts/gen_ad_ledger.py:126-132`, head window `:139` |
| Tracker anchors | `PROGRESS.md:1`, `:37`, `:42`, `:44`, `:50`; `DECISIONS.md:11` |
| Issues | `gh issue view`: #2087 closed 2026-12-07T09:22:18Z, #2088 closed 2026-12-07T09:22:20Z, #1928 open; #1968 comment `issuecomment-7477348772` exists |

**Conditions, as the code checks them:**

| Statement | Check |
|---|---|
| `persistence` is `"unpersisted"` | `self._store is None` |
| `persistence` is `"unknown"` | `not self._loaded or self._store.write_failed` |
| `load()` does nothing | `self._store is None or self._loaded` |
| `load()` fails safe | `except Exception` around `self._store.start()` and `_replay(events)` |
| an id continues the count | `head == "drill" and number.isdigit()` after `drill_id.rpartition("-")` |
| a row is queued | not (`self._store is None or self.persistence != "intact"`) |
| the wall rule applies | `self._clock is None or entry.created_at is None` |
| a drill is listed as due | `e.status == "scheduled" and self.active_seconds_until_due(e, now_wall=before) <= 0` |
| replay refuses a row | `(event.kind == "scheduled") == (event.drill_id in drills)` |
| `start()` refuses a second call | `self._db is not None` |
| `start()` refuses a version | `version not in (0, SCHEMA_VERSION)` |
| `start()` refuses an integrity answer | `check != "ok"` |
| `start()` writes the schema | `version == 0` |
| `append()` drops a row | `self._db is None` |
| a new writer starts | `self._writer is None or self._writer.done()` |
| `flush()` waits | `writer is not None and not writer.done()` |
| `stop()` releases | `db is not None`, in `finally` |
| the writer loops | `self._pending and self._db is not None` |
| the first write error is logged | `not self.write_failed` |
| the shutdown step runs | `getattr(runtime, "drill_calendar_store", None) is not None` |
| the runtime builds the store | `self.skill_service is not None` (`runtime.py:3657`) and `self._qualification_harness is not None` (`:3698`) |

## 17. Absence Verified and focused-set census (2026-12-07 at `d7372763`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | Nothing outside the module calls `list_due_drills`, `execute_drill` or `mark_missed` | Grep `DrillCalendar\|drill_calendar\|schedule_drill\|list_due_drills\|execute_drill\|mark_missed\|get_drill\|list_drills_for_agent\|DrillEntry`, whole repo except `prompts/` | src: `drill_calendar.py`; `limdu.py:24,44,55,61,128,135,143` (`schedule_drill`, `get_drill`); `runtime.py:3654,3699,3700,3712,3732`; `training_officer.py:4,30,55,73,92` (docstring and intent strings); `holodeck/scenarios.py:26` (docstring); `config/ontology/organization.yaml:363` (summary). tests: only `test_ad628_crew_skill_readiness.py` | yes |
| A2 | No calendar is built without `__init__` or faked | Same grep in `tests/` | `test_ad628_crew_skill_readiness.py:13` (import), `:334`-`:408` and `:635`-`:741` (`DrillCalendar(harness)` through `__init__`), `:851` (`rt.drill_calendar = None` on `ProbOSRuntime.__new__`). No `__new__`, no `spec=`, no `DrillEntry(` | yes |
| A3 | Names are free | Glob `src/probos/cognitive/*drill*`, `tests/*628i*`, `tests/*drill*`, `prompts/*628i*` | only `drill_calendar.py` | yes |
| A4 | No script names a drill | Grep `-i drill` in `scripts/` | none | yes |
| A5 | No census counts tasks or task names | Grep `broad_create_task`; Grep `bf1018-vessel-clock-heartbeat` | report-only at `check_architecture_principles.py:1071`; the name only in `vessel_clock.py` and its prompt | yes |
| A6 | `__main__` names no drill file before this change | Grep `drill` in `__main__.py` | none | yes |
| A7 | No reset test pins tier 2 by count | Grep `RESET_TIERS` in `tests/` | membership asserts only: `test_ad1340_s1_restore_reset.py:293-296`, `test_ad1378_s2b_nature.py:835-838`, `test_ad1378_s2_config.py:118-128`, `test_bf1017_alert_persistence.py:553`, `test_bf902_fts_reconciliation.py:291-292`, `test_reset_integration.py:229` | yes |
| A8 | No production code or test reads `drill_calendar_store` before this change | covered by A1's pattern (`drill_calendar` matches it) | none | yes |

| # | Census search | Hits | In the command |
|---|---|---|---|
| C1 | `DrillCalendar`, `DrillEntry`, `drill_calendar`, and each calendar method, in `tests/` | A2 | `test_ad628_crew_skill_readiness.py` |
| C2 | the same in `src/` | A1. LIMDU calls only `schedule_drill` and `get_drill`; the runtime constructs | covered by C1 (LIMDU's tests are in that file, `:629-750`) |
| C3 | the same in `scripts/` | none | -- |
| C4 | `RESET_TIERS` in `tests/` | A7 | all six files, plus `test_bf1018_vessel_clock.py` (its tier 2 test) |
| C5 | `_file_purpose\|_cmd_reset\(` in `tests/` | 12 files: `test_reset_integration.py`, `test_proactive.py`, `test_identity_deterministic.py`, `test_distribution.py`, `test_bf902_fts_reconciliation.py`, `test_bf1018_vessel_clock.py`, `test_bf1017_alert_persistence.py`, `test_ad1341_s6_clean_slate.py`, `test_ad1341_s6_nature_description.py`, `test_ad1341_s6_records_snapshot.py`, `test_ad1341_s1_reset_and_erase.py`, `test_ad1340_s1_restore_reset.py` | all 12 (five not read hit by hit, so kept rather than excluded) |
| C6 | shutdown step census | `_STOPPED_COMPONENTS` and `_guarded_steps()` in `test_issue1419_failed_start_rollback.py` | yes |
| C7 | the store census and registry | `test_ad1346_admission_store_census.py`, `test_ad1256_store_registry.py`, `test_ad1265_backup_coverage.py` | yes |
| C8 | what a stop leaves behind (a real runtime now opens the store) | `test_issue1452_stop_leftovers.py`, `test_ad1240_workspace_result_lifecycle.py`, `test_bf598_shutdown_idempotency.py` (BF-1018's A20f named the first two as the files that check the stop) | yes; every other real-runtime file goes to the broad gate |

## 18. Prior Art and Blind Spots (date used: 2026-12-07)

- **Internal.**
  - BF-1018 section 18 already took APScheduler's `misfire_grace_time` for AD-628i S2 (grace in active time; drills are one-shot, so `coalesce` does not apply). Kept for S2.
  - `docs/research/` holds no study of drill scheduling or its persistence (a grep for drill, lapse or missed found only unrelated uses).
  - `docs/research/reference-projects.md` has no scheduler or SQLite row; no row was examined or edited.
- **External.**
  - **APScheduler persistent job stores.** They keep jobs across restarts and decide late runs with a grace measured from the scheduled time. Adopted for S2's missed rule (grace in vessel-active seconds); S1 only stores what that rule needs. ([user guide](https://apscheduler.readthedocs.io/en/master/userguide.html), [API](https://apscheduler.readthedocs.io/en/master/api.html))
  - **`PRAGMA user_version` migrations.** Read the version, apply each higher step, record the new version. Adopted. `start()` sets the version after the schema script; a crash between them leaves version 0 with the table present, and the next boot repeats the idempotent `CREATE ... IF NOT EXISTS` and sets it. ([SQLite pragmas](https://www.sqlite.org/pragma.html), [rusqlite_migration](https://docs.rs/crate/rusqlite_migration/2.6.0/source/src/lib.rs))
  - **Append-only change record (event sourcing).** Adopted in its simplest form: each row is a full snapshot, so replay is "the last row wins" and needs no reducer.
- **Blind spots.**
  - A crash before the writer has committed a change loses it. The writer commits queued rows one at a time, in order, so a change waits for the changes queued before it.
  - A missing file reads as a first boot (DECISIONS).
  - Deleting `vessel_clock.db` alone, outside a reset, makes drills scheduled before a stasis come due early by the stasis.
  - Host suspend while the process lives counts as active time (BF-1018).
  - Drills loaded after a schedule made before `load()` would replace same-id entries. The runtime awaits `load()` right after construction, so nothing schedules first.
  - LIMDU re-seeding is not idempotent by content (out of scope).
  - `confirmed_intact_at` is held in memory only.
  - The Training Officer's `schedule_drill` intent reaches no calendar call (section 13).
