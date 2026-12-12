# AD-628i S2 (#1928): a periodic check executes each due drill or marks it missed, and the Training Officer is told once per missed drill

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07
**Amended:** 2026-12-07, the Training Officer is told by one targeted Ward Room notification intent whose admission by the intent bus is the delivery receipt, beside an `inform` thread whose text names no agent, and each notice records the time read after delivery.
**Corrected:** 2026-12-07, review rounds 2 to 4 of the S2 candidate: statements the code does not support, none a change of behaviour. The notifier docstring makes no claim about a full queue (a full queue refuses an item whose priority is not above its worst resident's and sheds that resident for a higher one: `cognitive/queue.py:117-202`) and does not list the substrates that can admit an intent (the Delivery decision and the "Admitted but not read" blind spot likewise), and no text says a mention keeps the chain from choosing silence (ANALYZE can decide silence before COMPOSE) or that a reply wakes nobody (a reply that mentions an agent still dispatches the Ward Room's mention event, whatever the thread's mode: `ward_room/messages.py:256-296`). The orchestrator made these edits; the design is unchanged.
**Status:** ready to apply. **Owning issue:** #1928 (AD-628i). The PR refers to it with `Refs #1928`; S3 remains, so the issue stays active after this PR (section 12).
**Base:** S1's merge into main (contract read at S1's candidate head `6fdf8410`, tree `acac65ea`). The orchestrator re-verifies every SEARCH at the real base before applying.
**Number:** AD-628i (#1928). No other number.
**Dependencies:** S1 (`prompts/ad-628i-s1-drill-calendar-persistence.md`, merged first); BF-1018 (`runtime.vessel_clock`); BF-815 (`DispatchAdmission`); the Ward Room router's `ward_room_notification` intent.
**Estimated tests:** 26 collected (20 functions) in one new file; one census row in `tests/test_issue1419_failed_start_rollback.py` (2 more collected cases there: the `_ALL_STEPS` parameters of `:1501` and `:1520`); none removed.
**Line endings:** every touched file is `i/lf w/crlf`; match after normalising. All new text is ASCII. No SEARCH includes `drill_calendar.py:1` (em dash), `drill_calendar.py:184` (arrow), `commands_status.py:32` or `:44` (em dashes).
**Scope:** S2 only: the periodic check, its durable notices, the observation to the Training Officer, one digest after a resume, the readiness line, and S1's review findings F4 and F5. One review round, one gate, no config change.

## 1. Interface (named first)

**S2, built here.**

| Item | Value |
|---|---|
| Owner | `probos.cognitive.drill_due_checker.DrillDueChecker` (new): its loop task, its heartbeat (`last_run_wall`, `last_pass`) and the notice transition (the only writer of `drill_notice`) |
| Constructor | `DrillDueChecker(calendar, *, notify, store=None, clock=None, interval_seconds=CHECK_INTERVAL_SECONDS, grace_seconds=GRACE_SECONDS, wall_fn=time.time)` |
| Started by | `start_drill_due_checker(calendar, *, store, clock, ward_room, callsign_registry, intent_bus)` in `ProbOSRuntime.start`, right after `start_records_history_watch` (`runtime.py:3783-3788`); held as `runtime.drill_due_checker` (None without a calendar or when its start raised) |
| Stopped by | `shutdown()` step `drill due checker stop`, right after the records history watch stop (`startup/shutdown.py:1794-1802`), before `ward room stop` (`:1920`) and `drill calendar store stop` (`:2019`) |
| Notice channel | `training_officer_notify(ward_room, callsign_registry, intent_bus)`: an `inform` thread in the Training Officer's department channel, authored `system` / `Ship's Computer`, whose text names no agent; then one `notice_intent` to his agent through `intent_bus.dispatch_async`. True only when that dispatch is admitted |

| Member | Contract |
|---|---|
| `run_once() -> DrillPass` | One pass. Raises no `Exception`. Sets `last_run_wall` and `last_pass` at the end of each pass that is not cancelled |
| `start()` / `stop()` / `running` | The loop runs a pass at once, then waits `interval_seconds` on its stop event. `stop()` cancels a pass in progress; safe before `start()` and twice |
| `DrillPass` | `wall`, `persistence`, `executed`, `missed`, `failed`, `notified` (drill ids), `excused` (int), `message_sent` |
| `due_active_time(entry, clock)` | The vessel-active due time (the rule of `active_seconds_until_due`); wall `scheduled_at` without a clock or `created_at` |
| `stasis_moved(drills, clock)` | Drills with `created_at <= start_wall <= scheduled_at < end_wall` for some recorded interval |
| `miss_counts(drills, clock)` | `(agent_id, test) -> (count, first due, last due)` over status `missed` |
| `notice_intent(thread, agent_id)` | The router's `ward_room_notification` for an agent named in a thread just created; a test compares it with the router's |

Store (`DrillCalendarStore`, 9 methods): `SCHEMA_VERSION = 2`; `notices() -> dict[str, DrillNotice]`; `record_notice(notice) -> bool`. Calendar (`DrillCalendar`, 13 methods): `drills() -> list[DrillEntry]`. Reporter: `ShipReadinessReport.drill_check`, `ReadinessReporter.attach_drill_check(checker)`.

**S3 (next).** A read-only Training Officer tool. It reads `DrillCalendar.drills()`, `get_drill`, `list_drills_for_agent`, `active_seconds_until_due`, `persistence`, `confirmed_intact_at`, and `runtime.drill_due_checker.last_pass` / `last_run_wall`, with `miss_counts` and `due_active_time` from this module. It adds no calendar method (13 of 15). "No drills have been scheduled" when `drills()` is empty; "the calendar could not be read" when `persistence == "unknown"`.

## 2. Problem

| Item | Evidence (`6fdf8410`) | Defect |
|---|---|---|
| Nothing acts on a due drill | absence check A1: no call of `list_due_drills`, `execute_drill` or `mark_missed` in `src/` | A drill LIMDU schedules is never run and never reported |
| No notice record | `drill_calendar_store.py:40-56` (one table) | A miss cannot be reported once across restarts |
| S1 review F4 | `drill_calendar.py:108-110` `number.isdigit()` then `int(number)` | A stored id `drill-` plus a superscript two raises out of `load()` into `ProbOSRuntime.start` |
| S1 review F5 | `drill_calendar_store.py:134-137` | A version-0 file with a foreign `drill_event` gets the schema and version 1 before its SELECT fails |
| Readiness shows no drill state | `readiness_reporter.py:35-41`, `commands_status.py:31-63` | No last-run time, no "unknown" |

## 3. Solution

- **Pass.** With `persistence == "unknown"`: execute and mark nothing; tell the Training Officer once per run. Otherwise each drill `list_due_drills` returns is marked missed when `-active_seconds_until_due > grace_seconds`, else executed. A failed execution stays scheduled; its last error joins the reason when it is marked missed.
- **Notices.** Pending = status `missed` and no stored notice. One message per pass for all pending drills; the first message of a run is a digest until it is delivered and adds the `stasis_moved` count. After `notify` returns True, one `DrillNotice` per drill (`INSERT OR IGNORE`, after a `flush()` of the queued change rows), stamped with the wall time read after `notify` returned. At least once: a notice the store cannot write sets `write_failed`.
- **Channel.** An `inform` thread in the Training Officer's department channel whose text names no agent (every "@" is written "(at)"), so neither the router nor the Ward Room's mention dispatch wakes anyone. One `notice_intent`, the router's `ward_room_notification` for an agent named in a new thread, goes to his agent through `intent_bus.dispatch_async`. Delivered means its `DispatchAdmission` is admitted. A thread whose intent was not admitted is held in memory and gets the intent again when the next pass sends the same text.
- **Migration.** Version, `quick_check`, and for version 0 an empty `sqlite_master`, all before any write; then every later script plus the new version in one `BEGIN ... COMMIT`.
- **Readiness.** The last pass in the report; `/readiness` prints one drill line before its table.

Heavier designs rejected:
- A settings field for the grace or the interval: S1 changed no config; constants as BF-1009's.
- Stored miss counts or a composite `(drill_id, due_active)` key: a second source of truth and a float key that guards nothing.
- A second store file for notices: a second declaration, lifecycle and reset entry for one table.
- Importing `agent_work_runner` for the two Ship's Computer constants: it brings the work runner's dependencies into the cognitive layer; the two values are repeated with a comment.
- Carrying `max_responders` in the Ward Room's thread-created event so a capped `discuss` thread reaches only its named agent: a `ward_room/` change that also changes AD-1347's notices, and it still gives the checker no receipt.
- An acknowledgement from the Training Officer's chain as the receipt: his intake has no such protocol; bus admission is the receipt the router itself uses (BF-815).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #1928.`. Commit subjects carry no `AD-` or `BF-` token.

1. **Contract.** Subject: `Build prompt for the due-drill check (#1928)`. Path: `prompts/ad-628i-s2-drill-due-checker.md`.
2. **Apply** sections 6 and 7 with the oracle (no Builder), then run section 8.
3. **One Diff Reviewer round** (section 11).
4. **Commits.**
   - **Code.** Subject: `A periodic check executes each due drill or marks it missed and tells the Training Officer once per miss`. Paths (9):
     - `src/probos/cognitive/drill_calendar_store.py`
     - `src/probos/cognitive/drill_calendar.py`
     - `src/probos/cognitive/drill_due_checker.py`
     - `src/probos/cognitive/readiness_reporter.py`
     - `src/probos/experience/commands/commands_status.py`
     - `src/probos/runtime.py`
     - `src/probos/startup/shutdown.py`
     - `tests/test_ad628i_drill_due_checker.py`
     - `tests/test_issue1419_failed_start_rollback.py`
   - **Trackers.** Subject: `Trackers: the due-drill check (#1928)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`. The last two are regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then checked with `--check`; they are not blocks.
5. **Gate** (section 10), then the PR (section 12).

Tracker and commit text must not contain the substrings fix, clos or resolv, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED, OPEN), in any case.

**Files and blocks (22):**

| File | Blocks |
|---|---|
| `cognitive/drill_calendar_store.py` | P-ST-1 to P-ST-7 |
| `cognitive/drill_calendar.py` | P-CA-1 to P-CA-3 |
| `cognitive/drill_due_checker.py` | P-CK-1 (CREATE) |
| `runtime.py` | P-RT-1 |
| `startup/shutdown.py` | P-SD-1 |
| `cognitive/readiness_reporter.py` | P-RR-1 to P-RR-4 |
| `experience/commands/commands_status.py` | P-CS-1 |
| `tests/test_issue1419_failed_start_rollback.py` | P-T1419-1 |
| `tests/test_ad628i_drill_due_checker.py` | P-TEST-1 (CREATE) |
| `PROGRESS.md`, `DECISIONS.md` | P-T1, P-T2 |

## 5. Application: may and may not

- **May:** apply the 22 blocks of sections 6 and 7 with the oracle; run the focused command, the preflight checks, the mutation campaign, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `limdu.py`, `training_officer.py`, `qualification.py`, `vessel_clock.py`, `agent_work_runner.py`, any `ward_room/` file, `config/system.yaml`, `config.py` or any file not in section 4; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising;
  - a focused test red outside the new file;
  - a red preflight check (any new `srp-size`, `db-connect`, `unowned-task` or `layer-import` row, or a store-registry count change);
  - more direct methods than: `DrillCalendar` 13, `DrillCalendarStore` 9, `DrillDueChecker` 11, `ReadinessReporter` 6;
  - a mutant marked killed below that survives;
  - a focused file over 5 minutes (a leaked aiosqlite worker or loop task).

## 6. Implementation

### Section 1: the store

**P-ST-1** (`src/probos/cognitive/drill_calendar_store.py`; lines 11-15)

SEARCH:
```
The schema is versioned with ``PRAGMA user_version``. ``start()`` reads the
version and runs ``PRAGMA quick_check`` before it writes anything, and raises for
a file it cannot read as this version, so nothing is written into a store this
code does not understand. A later schema raises ``SCHEMA_VERSION`` and migrates
each lower version in ``start()``.
```
REPLACE:
```
The schema is versioned with ``PRAGMA user_version``. ``start()`` reads the
version, runs ``PRAGMA quick_check`` and, for a version-0 file, checks that it
holds no schema object, all before it writes anything; it raises for a file that
fails a check, so nothing is written into a store this code does not understand.
A file below ``SCHEMA_VERSION`` then gets the script of each later version and the
new version in one transaction. Version 2 (AD-628i S2) adds ``drill_notice``: one
row per missed drill whose notice was delivered, written only by
``DrillDueChecker``.
```

**P-ST-2** (lines 37-38)

SEARCH:
```
SCHEMA_VERSION = 1
"""``PRAGMA user_version`` of ``_SCHEMA``. ``start()`` takes 0 (a new file) or this value and raises for any other."""
```
REPLACE:
```
SCHEMA_VERSION = 2
"""``PRAGMA user_version`` after ``_MIGRATIONS``. ``start()`` takes 0 (a new file) to this value and raises for any other."""
```

**P-ST-3** (lines 62-65)

SEARCH:
```
_SELECT = (
    "SELECT drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
    "result_ref, reason, actor, wall, active FROM drill_event ORDER BY seq"
)
```
REPLACE:
```
_SELECT = (
    "SELECT drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
    "result_ref, reason, actor, wall, active FROM drill_event ORDER BY seq"
)

# AD-628i S2, version 2: one row per missed drill whose notice was delivered; the first stored row wins.
_SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS drill_notice (
    drill_id TEXT PRIMARY KEY,
    due_active REAL NOT NULL,
    reason TEXT NOT NULL,
    notified_wall REAL NOT NULL,
    notified_active REAL
);
"""

# (version, script): a file at version v gets every script whose version is above v, in this order.
_MIGRATIONS: tuple[tuple[int, str], ...] = ((1, _SCHEMA), (2, _SCHEMA_V2))

_INSERT_NOTICE = (
    "INSERT OR IGNORE INTO drill_notice (drill_id, due_active, reason, notified_wall, notified_active) "
    "VALUES (?, ?, ?, ?, ?)"
)
_SELECT_NOTICES = "SELECT drill_id, due_active, reason, notified_wall, notified_active FROM drill_notice"
```

**P-ST-4** (lines 68-69)

SEARCH:
```
class DrillCalendarStoreError(RuntimeError):
    """The store holds something this code cannot read as a version-1 drill calendar."""
```
REPLACE:
```
class DrillCalendarStoreError(RuntimeError):
    """The store holds something this code cannot read as a drill calendar of version 0 to ``SCHEMA_VERSION``."""
```

**P-ST-5** (lines 87-92)

SEARCH:
```
    actor: str
    wall: float
    active: float | None


class DrillCalendarStore:
```
REPLACE:
```
    actor: str
    wall: float
    active: float | None


@dataclass(frozen=True)
class DrillNotice:
    """AD-628i S2: the notice of a missed drill was delivered (``DrillDueChecker``'s ``notify`` returned True).

    The field order is the column order of ``_INSERT_NOTICE`` and ``_SELECT_NOTICES``. ``due_active`` is the
    vessel-active time the drill came due (its wall ``scheduled_at`` when it has none); ``notified_wall`` is the
    wall time read once ``notify`` had returned True, and ``notified_active`` the vessel-active time of that
    reading (None without a clock).
    """

    drill_id: str
    due_active: float
    reason: str
    notified_wall: float
    notified_active: float | None


class DrillCalendarStore:
```

**P-ST-6** (lines 113-137)

SEARCH:
```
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
```
REPLACE:
```
    async def start(self) -> list[DrillEvent]:
        """Open the store, bring its schema to ``SCHEMA_VERSION`` and return its change record, oldest row first.

        Raises ``RuntimeError`` when the store is already open, and ``DrillCalendarStoreError`` when
        ``PRAGMA user_version`` is below 0 or above ``SCHEMA_VERSION``, when ``PRAGMA quick_check`` answers
        anything but ``ok``, or when the version is 0 and ``sqlite_master`` lists any schema object (a file this
        store did not create). An error of the connection or of SQLite (a file that is not a database)
        propagates. Nothing is written before these checks pass. A file below ``SCHEMA_VERSION`` then gets the
        script of each later version in ``_MIGRATIONS`` and ``SCHEMA_VERSION`` in one transaction, so a
        migration that raises commits nothing.
        """
        if self._db is not None:
            raise RuntimeError("AD-628i: the drill calendar store is already open")
        self._db = await self._connection_factory.connect(self._db_path)
        version = await self._scalar("PRAGMA user_version")
        if not 0 <= version <= SCHEMA_VERSION:
            raise DrillCalendarStoreError(
                f"AD-628i: drill calendar schema version {version!r}; this code reads 0 to {SCHEMA_VERSION}"
            )
        check = await self._scalar("PRAGMA quick_check")
        if check != "ok":
            raise DrillCalendarStoreError(f"AD-628i: drill calendar integrity check answered {check!r}")
        if version == 0:
            objects = await self._scalar("SELECT count(*) FROM sqlite_master")
            if objects:
                raise DrillCalendarStoreError(
                    f"AD-628i: the drill calendar file is at schema version 0 but holds {objects} schema objects"
                )
        if version < SCHEMA_VERSION:
            scripts = "".join(script for target, script in _MIGRATIONS if target > version)
            await self._db.executescript(f"BEGIN;\n{scripts}\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;\n")
```

**P-ST-7** (lines 176-179)

SEARCH:
```
    async def _scalar(self, sql: str) -> Any:
        cursor = await self._db.execute(sql)
        row = await cursor.fetchone()
        return row[0] if row else None
```
REPLACE:
```
    async def notices(self) -> dict[str, DrillNotice]:
        """AD-628i S2: the stored notices by drill id. Raises ``RuntimeError`` when the store is not open."""
        if self._db is None:
            raise RuntimeError("AD-628i: the drill calendar store is not open")
        cursor = await self._db.execute(_SELECT_NOTICES)
        rows = await cursor.fetchall()
        return {row[0]: DrillNotice(*row) for row in rows}

    async def record_notice(self, notice: DrillNotice) -> bool:
        """AD-628i S2: store ``notice`` after the queued change-record rows are committed (log-and-degrade).

        Returns True when the row was committed or a row for its drill was already stored (``INSERT OR IGNORE``).
        Returns False, writing nothing, when after the flush the store is not open or ``write_failed`` is set. A
        write that raises is logged at error, sets ``write_failed`` and returns False, so the calendar's
        ``persistence`` reads ``"unknown"`` from then on.
        """
        await self.flush()
        if self._db is None or self.write_failed:
            return False
        try:
            await self._db.execute(_INSERT_NOTICE, astuple(notice))
            await self._db.commit()
        except Exception:
            logger.error(
                "AD-628i: the drill calendar could not store the notice of drill %s", notice.drill_id, exc_info=True,
            )
            self.write_failed = True
            return False
        return True

    async def _scalar(self, sql: str) -> Any:
        cursor = await self._db.execute(sql)
        row = await cursor.fetchone()
        return row[0] if row else None
```

### Section 2: the calendar

**P-CA-1** (`src/probos/cognitive/drill_calendar.py`; lines 108-110)

SEARCH:
```
            head, _, number = drill_id.rpartition("-")
            if head == "drill" and number.isdigit():
                self._next_id = max(self._next_id, int(number))
```
REPLACE:
```
            head, _, number = drill_id.rpartition("-")
            # AD-628i S2: ASCII digits only; str.isdigit() is also True for characters int() refuses (a superscript two).
            if head == "drill" and number.isascii() and number.isdigit():
                self._next_id = max(self._next_id, int(number))
```

**P-CA-2** (lines 211-212)

SEARCH:
```
    def list_drills_for_agent(self, agent_id: str) -> list[DrillEntry]:
        return [e for e in self._drills.values() if e.agent_id == agent_id]
```
REPLACE:
```
    def list_drills_for_agent(self, agent_id: str) -> list[DrillEntry]:
        return [e for e in self._drills.values() if e.agent_id == agent_id]

    def drills(self) -> list[DrillEntry]:
        """AD-628i S2: every drill, in the order it was first scheduled or loaded."""
        return list(self._drills.values())
```

**P-CA-3** (lines 87-89)

SEARCH:
```
        the store raises in ``start()`` (it cannot be opened or read, its ``user_version`` is
        neither 0 nor ``SCHEMA_VERSION``, or ``PRAGMA quick_check`` answers anything but
        ``ok``) or the replay raises (a ``scheduled`` row for a drill already seen, or another
```
REPLACE:
```
        the store raises in ``start()`` (it cannot be opened or read, its ``user_version`` is
        below 0 or above ``SCHEMA_VERSION``, ``PRAGMA quick_check`` answers anything but ``ok``,
        a version-0 file already holds a schema object, or the migration to ``SCHEMA_VERSION``
        raises) or the replay raises (a ``scheduled`` row for a drill already seen, or another
```

### Section 3: the checker

**P-CK-1** (`src/probos/cognitive/drill_due_checker.py`, new)

CREATE:
```
"""AD-628i (#1928) S2: the periodic due-drill check.

``DrillDueChecker`` makes one pass when it starts and then one every ``interval_seconds`` while the vessel runs.
A pass reads ``DrillCalendar.persistence`` first.

- ``"unknown"`` (the store could not be read, or a write failed): the pass executes and marks nothing, and the
  Training Officer is told once per run that drill readiness is unknown.
- Otherwise, for each drill ``list_due_drills`` returns (status ``scheduled``, due): when its overdue time,
  ``-active_seconds_until_due``, is above ``grace_seconds`` it is marked missed with a reason; otherwise it is
  executed. A drill whose execution raises stays scheduled, the next pass tries it again, and the last error is
  part of the reason when it is marked missed.

Due and overdue are vessel-active times (BF-1018), as ``DrillCalendar`` measures them, so a stasis moves a due
time later by its length: a stasis or a restart alone marks nothing missed. A drill overdue by more than the
grace before a stop is overdue by that much after it, and the first pass marks it missed.

A drill with status ``missed`` whose notice the store does not hold is pending, whoever marked it. A pass with
pending drills sends one message for all of them and, once ``notify`` returns True (the message was delivered,
in the sense ``training_officer_notify`` states), stores one ``DrillNotice`` per drill with the wall time read
after ``notify`` returned. The first message of a run is a digest, which adds how many drills a recorded stasis
moved later; it stays the digest until it is delivered, and none is owed once a pass finds nothing pending.
This checker is the only writer of notices, so each missed drill is reported once across restarts. A notice the
store cannot write sets ``write_failed`` (``persistence`` reads ``"unknown"`` from then on), and a later run may
send that message again: at least once, never silence.

Miss counts are not stored: ``miss_counts`` derives them from the missed drills, which the change record keeps.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Sequence

from probos.cognitive.drill_calendar_store import DrillNotice
from probos.types import IntentMessage

if TYPE_CHECKING:
    from probos.cognitive.drill_calendar import DrillCalendar, DrillEntry
    from probos.cognitive.drill_calendar_store import DrillCalendarStore
    from probos.substrate.vessel_clock import VesselClock

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = 300.0
"""Seconds between passes."""

GRACE_SECONDS = 3600.0
"""Vessel-active seconds a due drill may stay unexecuted before a pass marks it missed (twelve passes)."""

CHECKER_ACTOR = "drill-due-checker"
"""The actor of the change-record rows this checker causes."""

TRAINING_OFFICER_TYPE = "training_officer"
"""The agent type the notices go to (``cognitive/training_officer.py``, callsign Tucker)."""

SHIP_COMPUTER_ID = "system"
SHIP_COMPUTER_CALLSIGN = "Ship's Computer"
# The notice thread's author: the values of agent_work_runner.SHIP_COMPUTER_ID and SHIP_COMPUTER_CALLSIGN. That
# module is not imported here, because it brings the agent work runner's dependencies into the cognitive layer.

Notify = Callable[[str, str], Awaitable[bool]]
"""``notify(title, body)``: True only when the message was delivered, in the sense the notifier states."""


@dataclass
class DrillPass:
    """What one pass did.

    ``persistence`` is the calendar's at the start of the pass. ``excused`` is ``stasis_moved`` over every drill
    at that pass, and 0 for a pass that found the calendar ``"unknown"``.
    """

    wall: float
    persistence: str
    executed: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    notified: list[str] = field(default_factory=list)
    excused: int = 0
    message_sent: bool = False


def due_active_time(entry: DrillEntry, clock: VesselClock | None) -> float:
    """The vessel-active time ``entry`` comes due, by the rule of ``DrillCalendar.active_seconds_until_due``.

    Its wall ``scheduled_at`` when ``clock is None or entry.created_at is None``.
    """
    if clock is None or entry.created_at is None:
        return entry.scheduled_at
    return clock.to_active(entry.created_at) + (entry.scheduled_at - entry.created_at)


def stasis_moved(drills: Sequence[DrillEntry], clock: VesselClock | None) -> int:
    """How many drills a recorded stasis moved later.

    0 without a clock. Otherwise the drills with a ``created_at`` for which some recorded interval has
    ``created_at <= start_wall <= scheduled_at < end_wall``: the wall due time fell inside the stasis.
    """
    if clock is None:
        return 0
    intervals = clock.intervals()
    return sum(
        1 for e in drills
        if e.created_at is not None
        and any(e.created_at <= iv.start_wall <= e.scheduled_at < iv.end_wall for iv in intervals)
    )


def miss_counts(
    drills: Sequence[DrillEntry], clock: VesselClock | None,
) -> dict[tuple[str, str], tuple[int, float, float]]:
    """Per ``(agent_id, qualification_test)`` over drills with status ``missed``: count, first and last due time."""
    counts: dict[tuple[str, str], tuple[int, float, float]] = {}
    for e in drills:
        if e.status != "missed":
            continue
        due = due_active_time(e, clock)
        n, first, last = counts.get((e.agent_id, e.qualification_test), (0, due, due))
        counts[(e.agent_id, e.qualification_test)] = (n + 1, min(first, due), max(last, due))
    return counts


class DrillDueChecker:
    """AD-628i S2: executes due drills, marks lapsed ones missed, and tells the Training Officer (module docstring).

    Owns its loop task (``start`` and ``stop``), its heartbeat (``last_run_wall``, ``last_pass``) and the notice
    transition: it is the only writer of ``DrillNotice`` rows. ``store`` is the calendar's store; with None the
    notices are kept in memory.
    """

    def __init__(
        self,
        calendar: DrillCalendar,
        *,
        notify: Notify,
        store: DrillCalendarStore | None = None,
        clock: VesselClock | None = None,
        interval_seconds: float = CHECK_INTERVAL_SECONDS,
        grace_seconds: float = GRACE_SECONDS,
        wall_fn: Callable[[], float] = time.time,
    ) -> None:
        self._calendar = calendar
        self._notify = notify
        self._store = store
        self._clock = clock
        self._interval = float(interval_seconds)
        self._grace = float(grace_seconds)
        self._wall_fn = wall_fn
        self._notified: dict[str, DrillNotice] | None = None  # read from the store by the first report
        self._errors: dict[str, str] = {}  # drill id -> its last execution error, while it stays scheduled
        self._digest_owed = True  # the first message of a run is a digest until one is delivered
        self._unknown_told = False
        self._delivery_failed = False
        self._lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self.last_run_wall: float | None = None
        self.last_pass: DrillPass | None = None

    @property
    def running(self) -> bool:
        """True while the loop task runs."""
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        """Start the loop; its first pass runs at once. Does nothing while it runs."""
        if self.running:
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._loop(), name="ad628i-drill-due-checker")

    async def stop(self) -> None:
        """Stop the loop and wait for it; a pass in progress is cancelled. Safe before ``start()`` and twice."""
        self._stop.set()
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def run_once(self) -> DrillPass:
        """One pass (module docstring). Raises no ``Exception``: one is logged at warning and ends the pass.

        Sets ``last_run_wall`` and ``last_pass`` at the end of every pass that is not cancelled.
        """
        async with self._lock:
            now = self._wall_fn()
            done = DrillPass(wall=now, persistence=self._calendar.persistence)
            try:
                if done.persistence == "unknown":
                    await self._tell_unknown(done)
                else:
                    await self._act(now, done)
                    await self._report(done)
            except Exception:
                logger.warning("AD-628i: a drill due check pass failed; the next pass tries again", exc_info=True)
            self.last_run_wall = now
            self.last_pass = done
            return done

    async def _act(self, now: float, done: DrillPass) -> None:
        """Mark missed, or else execute, each drill ``list_due_drills(before=now)`` returns."""
        for entry in self._calendar.list_due_drills(before=now):
            overdue = -self._calendar.active_seconds_until_due(entry, now_wall=now)
            if overdue > self._grace:
                reason = (
                    f"not executed within {self._grace:.0f} s of vessel-active time after it came due "
                    f"(overdue by {overdue:.0f} s)"
                )
                error = self._errors.pop(entry.drill_id, None)
                if error is not None:
                    reason += f"; last attempt: {error}"
                self._calendar.mark_missed(entry.drill_id, reason=reason, actor=CHECKER_ACTOR)
                done.missed.append(entry.drill_id)
                continue
            try:
                await self._calendar.execute_drill(entry.drill_id, actor=CHECKER_ACTOR)
            except Exception as exc:
                if entry.drill_id not in self._errors:
                    logger.warning(
                        "AD-628i: drill %s could not be executed; it stays scheduled and the next pass tries again",
                        entry.drill_id,
                        exc_info=True,
                    )
                self._errors[entry.drill_id] = f"{type(exc).__name__}: {exc}"
                done.failed.append(entry.drill_id)
                continue
            self._errors.pop(entry.drill_id, None)
            done.executed.append(entry.drill_id)

    async def _report(self, done: DrillPass) -> None:
        """Send one message for the pending drills, then store one notice per drill (module docstring)."""
        drills = self._calendar.drills()
        done.excused = stasis_moved(drills, self._clock)
        if self._calendar.persistence == "unknown":
            return  # a write of this pass failed: no notice can be stored; the next pass says "unknown"
        if self._notified is None:
            self._notified = {} if self._store is None else await self._store.notices()
        pending = [e for e in drills if e.status == "missed" and e.drill_id not in self._notified]
        if not pending:
            self._digest_owed = False  # nothing pending: no digest is owed
            return
        title, body = self._message(pending, drills, first=self._digest_owed, excused=done.excused)
        if not await self._deliver(title, body):
            return
        accepted_at = self._wall_fn()
        self._digest_owed = False  # delivered: later messages are plain
        done.message_sent = True
        active = None if self._clock is None else self._clock.to_active(accepted_at)
        for entry in pending:
            due = due_active_time(entry, self._clock)
            notice = DrillNotice(entry.drill_id, due, entry.reason, accepted_at, active)
            if self._store is not None and not await self._store.record_notice(notice):
                return  # the store logged it and set write_failed: persistence reads "unknown" from now on
            self._notified[entry.drill_id] = notice
            done.notified.append(entry.drill_id)

    def _message(
        self, pending: list[DrillEntry], drills: list[DrillEntry], *, first: bool, excused: int,
    ) -> tuple[str, str]:
        """The title and body of one notice: each pending drill, then the miss counts of their agents and tests."""
        lines = ["The drill due check marked these drills missed:"]
        for e in pending:
            due = due_active_time(e, self._clock)
            lines.append(
                f"- {e.drill_id}: agent {e.agent_id}, test {e.qualification_test}, due at vessel-active time "
                f"{due:.0f}: {e.reason or 'no reason recorded'}"
            )
        lines.append("Misses so far, by agent and test:")
        keys = {(e.agent_id, e.qualification_test) for e in pending}
        for (agent, test), (count, first_due, last_due) in sorted(miss_counts(drills, self._clock).items()):
            if (agent, test) in keys:
                lines.append(
                    f"- {agent} / {test}: missed {count} time(s), first due at {first_due:.0f}, "
                    f"last due at {last_due:.0f}"
                )
        if not first:
            return f"Missed drills: {len(pending)}", "\n".join(lines)
        lines.append(
            f"{excused} drill(s) came due on the wall clock during a recorded stasis and were moved later by it; "
            "they are not missed."
        )
        return f"Drill digest after resume: {len(pending)} missed", "\n".join(lines)

    async def _deliver(self, title: str, body: str) -> bool:
        """True only when ``notify`` returned True; a False or an ``Exception`` is logged once until one does."""
        error: Exception | None = None
        try:
            accepted = await self._notify(title, body)
        except Exception as exc:
            accepted, error = False, exc
        if accepted is not True:
            if not self._delivery_failed:
                logger.warning(
                    "AD-628i: drill notice %r was not delivered; the next pass sends it again. Logged once until "
                    "a notice is delivered.",
                    title,
                    exc_info=error,
                )
            self._delivery_failed = True
            return False
        self._delivery_failed = False
        return True

    async def _tell_unknown(self, done: DrillPass) -> None:
        """Tell the Training Officer, once per run, that drill readiness is unknown."""
        if self._unknown_told:
            return
        if await self._deliver(
            "Drill readiness unknown",
            "The drill calendar could not be read or written, so no drill is executed or marked missed until a "
            "restart reads it. Drill readiness is unknown; the error is in the vessel log.",
        ):
            self._unknown_told = True
            done.message_sent = True

    async def _loop(self) -> None:
        while not self._stop.is_set():
            await self.run_once()
            try:
                await asyncio.wait_for(self._stop.wait(), self._interval)
            except TimeoutError:
                continue


def notice_intent(thread: Any, agent_id: str) -> IntentMessage:
    """The ``ward_room_notification`` the Ward Room router sends an agent named in a thread just created.

    ``thread`` is what ``create_thread`` returned. The intent, params, context and TTL are the ones the router
    builds (``ward_room_router.py``) for a ``ward_room_thread_created`` event of a thread with no posts, outside a
    direct-message channel, by an author who is not the Captain, for an agent the thread names
    (``was_mentioned``): the notice is addressed to that agent alone. The router sends nothing for an ``inform``
    thread, so the notice builds this intent itself; a test compares it with the router's intent for the same
    thread.
    """
    return IntentMessage(
        intent="ward_room_notification",
        params={
            "event_type": "ward_room_thread_created",
            "thread_id": thread.id,
            "channel_id": thread.channel_id,
            "channel_name": thread.channel_name,
            "title": thread.title,
            "author_id": thread.author_id,
            "author_callsign": thread.author_callsign,
            "was_mentioned": True,
            "is_captain": False,
            "is_dm_channel": False,
        },
        context=f"Thread: {thread.title}\n{thread.body}",
        target_agent_id=agent_id,
        ttl_seconds=30.0,
    )


def training_officer_notify(ward_room: Any, callsign_registry: Any, intent_bus: Any) -> Notify:
    """A ``notify`` that tells the Training Officer, as the Ship's Computer, through a Ward Room thread.

    It acts only when ``ward_room`` and ``intent_bus`` are not None; ``callsign_registry.get_callsign(
    "training_officer")`` is not empty; the registry's lookup of that callsign (``resolve``) returns a live
    ``agent_id`` and a ``department``; and, for a new thread, ``get_channel_by_department`` returns a channel.
    Otherwise it returns False and posts and sends nothing.

    The thread goes to that channel in ``inform`` mode. Every "@" of its text is written "(at)", so the thread
    names no agent: the Ward Room dispatches no mention, and the router, which skips ``inform`` threads, notifies
    nobody. The Training Officer is told by one ``notice_intent`` for that thread, sent to his agent through
    ``intent_bus.dispatch_async``. It returns True only when that call returns a ``DispatchAdmission`` with
    ``admitted`` True: the bus's delivery substrate took the intent for his agent (``DispatchAdmission``). That does
    not mean he has read it. It returns False for a refusal (``admitted`` False): a denial, a closed bus, no handler
    for his agent, the bus's cap on pending handler tasks, or a shutdown closing their registration.

    A thread whose intent was not admitted is held in memory with its title and body, one at a time: a later call
    with the same title and body sends the intent again for that thread instead of posting another, and a call
    with other text posts a new thread. An ``Exception`` of the Ward Room or the bus propagates to the checker,
    which logs it.
    """

    held: dict[str, Any] = {}  # "text": (title, body) and "thread" of the posted thread whose intent was not admitted

    async def notify(title: str, body: str) -> bool:
        if ward_room is None or intent_bus is None:
            return False
        callsign = callsign_registry.get_callsign(TRAINING_OFFICER_TYPE)
        if not callsign:
            return False
        resolved = callsign_registry.resolve(callsign)
        if not resolved or not resolved.get("agent_id") or not resolved.get("department"):
            return False
        if held.get("text") != (title, body):
            channel = await ward_room.get_channel_by_department(resolved["department"])
            if channel is None:
                return False
            thread = await ward_room.create_thread(
                channel_id=channel.id,
                author_id=SHIP_COMPUTER_ID,
                title=title[:200],
                body=f"For {callsign}: {body}".replace("@", "(at)"),
                author_callsign=SHIP_COMPUTER_CALLSIGN,
                thread_mode="inform",
            )
            held.update(text=(title, body), thread=thread)
        admission = await intent_bus.dispatch_async(notice_intent(held["thread"], resolved["agent_id"]))
        if admission is None or not admission.admitted:
            return False
        held.clear()
        return True

    return notify


async def start_drill_due_checker(
    calendar: DrillCalendar | None,
    *,
    store: DrillCalendarStore | None,
    clock: VesselClock | None,
    ward_room: Any,
    callsign_registry: Any,
    intent_bus: Any,
) -> DrillDueChecker | None:
    """AD-628i S2: build and start the checker. None when ``calendar`` is None or the start raised (logged).

    Log-and-degrade: a checker that does not start costs the drill check for this run, never the boot.
    """
    if calendar is None:
        return None
    try:
        checker = DrillDueChecker(
            calendar,
            notify=training_officer_notify(ward_room, callsign_registry, intent_bus),
            store=store,
            clock=clock,
        )
        await checker.start()
    except Exception:
        logger.warning(
            "AD-628i: the drill due check did not start; no drill is executed or marked missed this run",
            exc_info=True,
        )
        return None
    logger.info(
        "AD-628i: drill due check started (every %.0f s; grace %.0f s of vessel-active time)",
        CHECK_INTERVAL_SECONDS,
        GRACE_SECONDS,
    )
    return checker
```

### Section 4: runtime and shutdown

**P-RT-1** (`src/probos/runtime.py`; lines 3783-3788)

SEARCH:
```
        self.records_history_watch = await start_records_history_watch(
            self.config.records,
            self.data_dir,
            alerts=self.bridge_alerts,
            router=self.ward_room_router,
        )
```
REPLACE:
```
        self.records_history_watch = await start_records_history_watch(
            self.config.records,
            self.data_dir,
            alerts=self.bridge_alerts,
            router=self.ward_room_router,
        )

        # AD-628i S2 (#1928): the periodic due-drill check. It posts its notices to the Ward Room and tells the
        # Training Officer through the intent bus. None when there is no drill calendar or its start raised
        # (logged); shutdown() stops it before the Ward Room and the calendar's store.
        from probos.cognitive.drill_due_checker import start_drill_due_checker

        self.drill_due_checker = await start_drill_due_checker(
            self.drill_calendar,
            store=self.drill_calendar_store,
            clock=self.vessel_clock,
            ward_room=self.ward_room,
            callsign_registry=self.callsign_registry,
            intent_bus=self.intent_bus,
        )
        if self.drill_due_checker is not None and self.readiness_reporter is not None:
            self.readiness_reporter.attach_drill_check(self.drill_due_checker)
```

**P-SD-1** (`src/probos/startup/shutdown.py`; lines 1801-1804)

SEARCH:
```
            logger.warning("BF-1009: records_history_watch.stop() failed", exc_info=True)
        runtime.records_history_watch = None

    # AD-1270 (#1324): stop the working-memory cognition cycle before working memory is frozen below.
```
REPLACE:
```
            logger.warning("BF-1009: records_history_watch.stop() failed", exc_info=True)
        runtime.records_history_watch = None

    # AD-628i S2 (#1928): stop the drill due check before the Ward Room it posts to and the store it writes. A
    # pass in progress is cancelled; a drill it was executing stays scheduled.
    _drill_due_checker = getattr(runtime, "drill_due_checker", None)
    if _drill_due_checker is not None:
        with steps("drill due checker stop", _drill_due_checker):
            await _drill_due_checker.stop()
        runtime.drill_due_checker = None

    # AD-1270 (#1324): stop the working-memory cognition cycle before working memory is frozen below.
```

### Section 5: readiness

**P-RR-1** (`src/probos/cognitive/readiness_reporter.py`; lines 15-16)

SEARCH:
```
if TYPE_CHECKING:
    from probos.cognitive.skill_readiness import AgentSkillReadinessService
```
REPLACE:
```
if TYPE_CHECKING:
    from probos.cognitive.drill_due_checker import DrillDueChecker, DrillPass
    from probos.cognitive.skill_readiness import AgentSkillReadinessService
```

**P-RR-2** (lines 38-41)

SEARCH:
```
    captured_at: float
    departments: list[DepartmentReadinessReport] = field(default_factory=list)
    composite_score: float = 0.0
    c_rating: CRating = "C4"
```
REPLACE:
```
    captured_at: float
    departments: list[DepartmentReadinessReport] = field(default_factory=list)
    composite_score: float = 0.0
    c_rating: CRating = "C4"
    # AD-628i S2: the drill due check's last pass; None when no check is attached or it has made no pass.
    drill_check: DrillPass | None = None
```

**P-RR-3** (lines 65-68)

SEARCH:
```
        self._readiness = readiness_service
        self._ontology = ontology
        self._registry = agent_registry
        self._skill_registry = skill_registry
```
REPLACE:
```
        self._readiness = readiness_service
        self._ontology = ontology
        self._registry = agent_registry
        self._skill_registry = skill_registry
        self._drill_check: DrillDueChecker | None = None

    def attach_drill_check(self, drill_check: DrillDueChecker) -> None:
        """AD-628i S2: from now on ``compute_ship_readiness`` reports ``drill_check.last_pass``."""
        self._drill_check = drill_check
```

**P-RR-4** (lines 195-200)

SEARCH:
```
        return ShipReadinessReport(
            captured_at=captured_at,
            departments=reports,
            composite_score=composite,
            c_rating=c_rating,
        )
```
REPLACE:
```
        return ShipReadinessReport(
            captured_at=captured_at,
            departments=reports,
            composite_score=composite,
            c_rating=c_rating,
            drill_check=None if self._drill_check is None else self._drill_check.last_pass,
        )
```

**P-CS-1** (`src/probos/experience/commands/commands_status.py`; lines 37-42)

SEARCH:
```
    try:
        report = await reporter.compute_ship_readiness()
    except Exception:
        logger.warning("AD-628h: readiness report failed", exc_info=True)
        console.print("[red]Readiness report unavailable[/red]")
        return
```
REPLACE:
```
    try:
        report = await reporter.compute_ship_readiness()
    except Exception:
        logger.warning("AD-628h: readiness report failed", exc_info=True)
        console.print("[red]Readiness report unavailable[/red]")
        return
    # AD-628i S2: the drill due check's last pass, printed before the table, which stays the last thing printed.
    check = report.drill_check
    if check is None:
        console.print("Drill check: no pass recorded")
    else:
        from datetime import datetime

        when = datetime.fromtimestamp(check.wall).isoformat(sep=" ", timespec="seconds")
        if check.persistence == "unknown":
            console.print(
                f"[red]Drill readiness unknown: the drill calendar could not be read or written (checked {when})[/red]"
            )
        else:
            console.print(
                f"Drill check: last run {when}; {len(check.executed)} executed and {len(check.missed)} marked missed "
                f"in that pass; {check.excused} drills moved later by a recorded stasis (not missed)"
            )
```

### Section 6: census row

**P-T1419-1** (`tests/test_issue1419_failed_start_rollback.py`; lines 1180-1181)

SEARCH:
```
    ("proactive_loop", "proactive loop stop"),
    ("watch_manager", "watch manager stop"),
```
REPLACE:
```
    ("proactive_loop", "proactive loop stop"),
    ("watch_manager", "watch manager stop"),
    ("drill_due_checker", "drill due checker stop"),  # AD-628i S2: before the Ward Room it posts to and the store
```

### Section 7: trackers

**P-T1** (`PROGRESS.md`; the title, line 1). Replace `YYYY-MM-DD` with the UTC date of the tracker commit (P-T1 and P-T2); change no other text.

SEARCH:
```
# ProbOS Progress
```
REPLACE:
```
# ProbOS Progress

**AD-628i S2 (YYYY-MM-DD), #1928 -- a periodic check executes each due drill or marks it missed, and the Training Officer is told once per missed drill; S3 remains.**
- **Check.** New `cognitive/drill_due_checker.py` (`DrillDueChecker`), started by the runtime after finalization and stopped by `shutdown()` (step `drill due checker stop`, in the rollback census). One pass at start, then every 300 s. A due drill is executed; one overdue by more than 3600 s of vessel-active time is marked missed with a reason, and a failed execution stays scheduled with its error joining the reason. A stasis moves due times later, so a stasis or a restart alone marks nothing missed. With `persistence` `unknown` a pass executes and marks nothing, and the Training Officer is told once per run that drill readiness is unknown.
- **Notice.** One Ward Room thread per message, in the Training Officer's department channel, authored by the Ship's Computer in `inform` mode; its text names no agent (every `@` is written `(at)`), so no other agent is woken. The Training Officer is told by one `ward_room_notification` intent to his agent, built as the router builds it for an agent named in a new thread, and a message counts as delivered when the intent bus admits that intent. A message whose intent was not admitted is sent again for the same thread at the next pass. The first message of a run is a digest that counts the drills a recorded stasis moved later. Schema version 2 of `drill_calendar.db` adds `drill_notice`: one row per missed drill whose message was delivered, written only by the checker, so a miss is reported once across restarts. Miss counts and first and last due times are derived from the missed drills. The migration runs in one transaction.
- **Readiness.** `/readiness` prints the check's last pass before its table: the time, what the pass did and the drills a stasis moved later, or "drill readiness unknown".
- **Load guards.** `load()` reads only ASCII digits as a drill number, and `start()` refuses a version-0 file that already holds tables, before any write (the two S1 review findings on #1928). Guard: `tests/test_ad628i_drill_due_checker.py`. The Captain restarts the vessel after the merge. Contract `prompts/ad-628i-s2-drill-due-checker.md`.
```

**P-T2** (`DECISIONS.md`; line 13)

SEARCH:
```
### AD-628i S1 -- the drill calendar persists in its own append-only store and measures due times in vessel-active time (2026-12-07, #1928)
```
REPLACE:
```
### AD-628i S2 -- the due-drill check owns the missed transition and its notice; the Training Officer hears of each miss once (YYYY-MM-DD, #1928)

- **Owner.** `DrillDueChecker` (`cognitive/drill_due_checker.py`) owns its loop task, its heartbeat (`last_run_wall`, `last_pass`) and the notice transition: it is the only writer of `drill_notice`. The runtime holds it as `runtime.drill_due_checker`. Tests call `run_once()`; the loop only waits between passes.
- **Miss rule.** Missed when the vessel-active overdue time is above `GRACE_SECONDS` (3600, a module constant like BF-1009's interval; no settings field); otherwise executed. Rejected: a stasis state (S1: due times are vessel-active, so none comes due in a stasis) and a mark at resume for a drill due on an earlier boot (the active clock already leaves the stasis out).
- **Record.** `drill_notice` keyed by drill id. Rejected: S1's proposed `(drill_id, due_active)` key, a float key that guards nothing because drill ids are never reused and due times never change; and stored miss counts, a second source of truth beside the missed drills in `drill_event`.
- **Channel.** A Ward Room thread in the Training Officer's department channel, authored by the Ship's Computer as AD-1347's notices are, in `inform` mode, its text naming no agent (every `@` is written `(at)`), so neither the router nor the Ward Room's mention dispatch wakes anyone; the thread is durable and visible to the Captain. The Training Officer is told by one `ward_room_notification` intent sent to his agent through `intent_bus.dispatch_async`, built by `notice_intent` as the router builds it for an agent named in a new thread; a test compares the two. Rejected: a `discuss` thread with an `@` mention (the router also notifies every subscribed department peer, and the thread-created event carries no `max_responders`); the Ward Room's `@` mention dispatch alone (it reaches the agent as intent `mention`, which `CognitiveAgent` drops before cognition); a direct-message thread with the Training Officer (the router delivers it to him alone, but inside its own event handler, so the checker gets no receipt); working memory (in memory only; its salience gate can drop an entry without a word); a Bridge Alert (its `inform` thread reaches no agent).
- **Delivery.** Delivered means the intent bus admitted the notice intent for the Training Officer's agent (`DispatchAdmission.admitted`: the delivery substrate took it); it does not mean he read it. The notices are stored only after that, with the wall time read then. A thread whose intent was not admitted is kept in memory, and the next pass with the same message sends the intent again for it rather than posting another; a message with other text, or a restart, posts a new thread. At least once: a notice the store cannot write turns `persistence` to `unknown`, and a later run may repeat that message; silence is the failure the crew ruled out.
- **Migration.** Each later version's script and `PRAGMA user_version` run in one transaction, after the version, `quick_check` and, for version 0, an empty-schema check.

### AD-628i S1 -- the drill calendar persists in its own append-only store and measures due times in vessel-active time (2026-12-07, #1928)
```

## 7. Tests

**P-TEST-1** (`tests/test_ad628i_drill_due_checker.py`, new)

CREATE:
```
"""AD-628i (#1928) S2: the periodic due-drill check executes a due drill or marks it missed, and the Training
Officer is told once per missed drill.

Every store lives in the test's own temporary directory: no test reads or writes the vessel's data directory.
Wall time is a settable function and each pass is called through ``run_once``; only the loop test starts the
task, on a calendar whose pass needs no I/O. The delivery tests build the real Ward Room, Ward Room router,
callsign registry and Training Officer intake.
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.cognitive import drill_calendar_store as store_module
from probos.cognitive import qualification
from probos.cognitive.drill_calendar import DrillCalendar
from probos.cognitive.drill_calendar_store import DRILL_CALENDAR_DB, DrillCalendarStore
from probos.cognitive.drill_due_checker import (
    CHECKER_ACTOR,
    GRACE_SECONDS,
    DrillDueChecker,
    DrillPass,
    notice_intent,
    start_drill_due_checker,
    training_officer_notify,
)
from probos.cognitive.readiness_reporter import ReadinessReporter
from probos.storage.sqlite_factory import default_factory
from probos.substrate.vessel_clock import VESSEL_CLOCK_DB, VesselClock
from probos.types import DispatchAdmission

HOUR = 3600.0
DAY = 86400.0
B0 = 1_800_000_000.0  # a set wall epoch, as in tests/test_ad628i_drill_calendar_persistence.py


class _Wall:
    """A settable wall clock."""

    def __init__(self, t: float) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


def _harness(wall: _Wall, *, error: Exception | None = None) -> Any:
    """A harness with one registered test, ``test_a``. ``run_test`` raises ``error`` when one is given."""
    harness = MagicMock()
    type(harness).registered_tests = property(lambda self: {"test_a": MagicMock()})
    if error is not None:
        harness.run_test = AsyncMock(side_effect=error)
    else:
        harness.run_test = AsyncMock(side_effect=lambda agent_id, test_name, runtime: qualification.TestResult(
            agent_id=agent_id, test_name=test_name, tier=1, score=0.9, passed=True,
            timestamp=wall.t, duration_ms=5.0,
        ))
    return harness


async def _calendar(
    db: Path, wall: _Wall, *, clock: VesselClock | None = None, factory: Any = None, error: Exception | None = None,
) -> tuple[DrillCalendar, DrillCalendarStore]:
    store = DrillCalendarStore(db_path=str(db), connection_factory=factory)
    calendar = DrillCalendar(_harness(wall, error=error), store=store, clock=clock, wall_fn=wall)
    await calendar.load()
    return calendar, store


def _checker(
    calendar: DrillCalendar, store: DrillCalendarStore | None, wall: _Wall, *,
    clock: VesselClock | None = None, notify: AsyncMock | None = None,
) -> tuple[DrillDueChecker, AsyncMock]:
    if notify is None:
        notify = AsyncMock(return_value=True)
    return DrillDueChecker(calendar, notify=notify, store=store, clock=clock, wall_fn=wall), notify


def _accepting(wall: _Wall, seconds: float) -> AsyncMock:
    """A ``notify`` that returns True after ``seconds`` of wall time, as a post and a dispatch take time."""

    async def accept(title: str, body: str) -> bool:
        wall.t += seconds
        return True

    return AsyncMock(side_effect=accept)


def _rows(db: Path, sql: str) -> list[tuple]:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def _write(db: Path, *statements: tuple[str, tuple]) -> None:
    conn = sqlite3.connect(str(db), timeout=5.0)
    try:
        for sql, params in statements:
            conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


class _Connection:
    """A real connection whose INSERT into ``drill_notice`` raises."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def execute(self, sql: str, *args: Any) -> Any:
        if sql.startswith("INSERT OR IGNORE INTO drill_notice"):
            raise sqlite3.OperationalError("disk I/O error (injected)")
        return await self._inner.execute(sql, *args)

    async def executescript(self, sql: str) -> Any:
        return await self._inner.executescript(sql)

    async def commit(self) -> None:
        await self._inner.commit()

    async def close(self) -> None:
        await self._inner.close()


class _NoticeFailingFactory:
    """A ``ConnectionFactory`` whose connections refuse the notice INSERT."""

    async def connect(self, db_path: str, *, read_only: bool = False) -> _Connection:
        return _Connection(await default_factory.connect(db_path))


class _Callsigns:
    """The two ``CallsignRegistry`` calls the notice and the Ward Room make, for one Training Officer."""

    def __init__(self, agent_id: str | None) -> None:
        self.agent_id = agent_id

    def get_callsign(self, agent_type: str) -> str:
        return "Tucker" if agent_type == "training_officer" else ""

    def resolve(self, callsign: str) -> dict[str, Any] | None:
        if callsign.lower() != "tucker":
            return None
        return {
            "callsign": "Tucker", "agent_type": "training_officer", "agent_id": self.agent_id,
            "display_name": "", "department": "operations",
        }


async def _crew(tmp_path: Path) -> SimpleNamespace:
    """The real Ward Room, Ward Room router and callsign registry, with the real Training Officer intake.

    Tucker is a real ``TrainingAgent`` whose cognitive lifecycle records instead of thinking. O'Brien (Operations,
    subscribed to Tucker's department channel with him) and Forge (Engineering) are stand-ins. The intent bus
    records every intent and admits it; a recording dispatcher stands for the Ward Room's mention dispatch. Every
    Ward Room event is recorded for ``_route``.
    """
    from probos.cognitive.training_officer import TrainingAgent
    from probos.config import SystemConfig
    from probos.crew_profile import CallsignRegistry
    from probos.ward_room.service import WardRoomService
    from probos.ward_room_router import WardRoomRouter

    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    await ward_room.start()
    officer = TrainingAgent(pool="training_officer", llm_client=MagicMock(), runtime=None)
    lifecycle = AsyncMock(return_value=MagicMock(name="result"))
    officer._run_cognitive_lifecycle = lifecycle  # records that cognition would start
    tucker = SimpleNamespace(
        id=officer.id, agent_type="training_officer", is_alive=True, handle_intent=officer.handle_intent,
    )
    obrien = SimpleNamespace(
        id="obrien-0000000000000", agent_type="operations_officer", is_alive=True, handle_intent=AsyncMock(),
    )
    forge = SimpleNamespace(id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock())
    agents = [tucker, obrien, forge]
    registry = MagicMock()
    registry.all.return_value = agents
    registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
    callsigns = CallsignRegistry()
    callsigns.load_from_profiles()
    callsigns.bind_registry(registry)
    sent: list[Any] = []

    async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
        sent.append(intent)
        return DispatchAdmission(True, route="queue")

    bus = MagicMock()
    bus.dispatch_async = dispatch_async
    dispatcher = MagicMock()
    dispatcher.dispatch = AsyncMock()
    ward_room.attach_dispatcher(dispatcher, callsigns)
    trust = MagicMock()
    trust.get_score.return_value = 0.95
    router = WardRoomRouter(
        ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
        callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
        config=SystemConfig(), notify_fn=None,
    )
    channel = await ward_room.get_channel_by_department(callsigns.resolve("Tucker")["department"])
    assert channel is not None  # made by WardRoomService.start
    for agent in (tucker, obrien):
        await ward_room.subscribe(agent.id, channel.id)
    await router.populate_membership_cache()
    return SimpleNamespace(
        ward_room=ward_room, router=router, callsigns=callsigns, bus=bus, sent=sent, events=events,
        dispatcher=dispatcher, lifecycle=lifecycle, officer=officer, tucker=tucker, obrien=obrien, forge=forge,
        channel=channel,
    )


async def _route(crew: SimpleNamespace) -> None:
    """Route every recorded thread-created event through the real router, as the runtime's event path does."""
    for event_type, data in list(crew.events):
        if event_type == "ward_room_thread_created":
            await crew.router.route_event_coalesced(event_type, data)
    crew.events.clear()


# --- the pass -----------------------------------------------------------------------------------------


async def test_a_due_drill_is_executed_by_a_pass_with_the_checker_as_its_actor(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)  # no lead: due at once
        checker, notify = _checker(calendar, store, wall)
        done = await checker.run_once()
        assert done.executed == [did] and done.missed == [] and done.persistence == "intact"
        assert calendar.get_drill(did).status == "executed"
        assert checker.last_run_wall == B0 and checker.last_pass is done
        notify.assert_not_awaited()
        await store.flush()
        assert _rows(db, "SELECT kind, actor FROM drill_event ORDER BY seq") == [
            ("scheduled", "unattributed"), ("executed", CHECKER_ACTOR),
        ]
    finally:
        await store.stop()


@pytest.mark.parametrize(("overdue", "status"), [(GRACE_SECONDS, "executed"), (GRACE_SECONDS + 1.0, "missed")])
async def test_a_drill_is_executed_up_to_the_grace_and_marked_missed_beyond_it(
    tmp_path: Path, overdue: float, status: str,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + overdue
        checker, _notify = _checker(calendar, store, wall)
        await checker.run_once()
        assert calendar.get_drill(did).status == status
    finally:
        await store.stop()


async def test_a_failed_execution_stays_scheduled_and_its_error_is_in_the_reason_when_it_lapses(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall, error=RuntimeError("agent-1 is not aboard"))
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        checker, notify = _checker(calendar, store, wall)
        with caplog.at_level(logging.WARNING, logger="probos.cognitive.drill_due_checker"):
            first = await checker.run_once()
            wall.t = B0 + 60.0
            second = await checker.run_once()
        assert first.failed == [did] == second.failed and calendar.get_drill(did).status == "scheduled"
        assert sum("could not be executed" in r.getMessage() for r in caplog.records) == 1
        notify.assert_not_awaited()
        wall.t = B0 + GRACE_SECONDS + 1.0
        await checker.run_once()
        entry = calendar.get_drill(did)
        assert entry.status == "missed"
        assert entry.reason.endswith("; last attempt: RuntimeError: agent-1 is not aboard")
        assert notify.await_count == 1
    finally:
        await store.stop()


# --- notices: once, durable, never silent -------------------------------------------------------------


async def test_a_missed_drill_is_reported_once_in_the_first_pass_digest_and_its_notice_is_stored(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 5.0
        checker, notify = _checker(calendar, store, wall, notify=_accepting(wall, 7.0))
        done = await checker.run_once()
        entry = calendar.get_drill(did)
        assert done.missed == [did] and done.notified == [did] and done.message_sent is True
        assert entry.status == "missed" and "(overdue by 3605 s)" in entry.reason
        title, body = notify.await_args.args
        assert title == "Drill digest after resume: 1 missed"
        assert f"- {did}: agent agent-1, test test_a, due at vessel-active time {B0:.0f}: {entry.reason}" in body
        assert "- agent-1 / test_a: missed 1 time(s)" in body
        await checker.run_once()
        assert notify.await_count == 1
    finally:
        await store.stop()
    # The notice carries the wall time read after notify returned, 7 s after the pass began.
    assert _rows(db, "SELECT drill_id, due_active, reason, notified_wall, notified_active FROM drill_notice") == [
        (did, B0, entry.reason, B0 + GRACE_SECONDS + 12.0, None),
    ]


async def test_a_reported_miss_is_not_reported_again_after_a_restart(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    did = calendar.schedule_drill("agent-1", "test_a", B0)
    wall.t = B0 + GRACE_SECONDS + 5.0
    checker, notify = _checker(calendar, store, wall)
    await checker.run_once()
    await store.stop()
    assert notify.await_count == 1

    wall.t += HOUR
    again, store2 = await _calendar(db, wall)
    try:
        checker2, notify2 = _checker(again, store2, wall)
        done = await checker2.run_once()
        assert again.get_drill(did).status == "missed"
        assert done.missed == [] and done.notified == [] and done.message_sent is False
        notify2.assert_not_awaited()
    finally:
        await store2.stop()


async def test_misses_without_a_notice_are_reported_in_one_digest_after_a_restart_with_their_counts(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    one = calendar.schedule_drill("agent-1", "test_a", B0)
    two = calendar.schedule_drill("agent-1", "test_a", B0 + HOUR)
    calendar.mark_missed(one, reason="r1", actor="by hand")
    calendar.mark_missed(two, reason="r2", actor="by hand")
    await store.stop()  # no notice stored: as a stop between the mark and the message

    again, store2 = await _calendar(db, wall)
    try:
        checker, notify = _checker(again, store2, wall)
        done = await checker.run_once()
        assert done.missed == [] and done.notified == [one, two] and notify.await_count == 1
        title, body = notify.await_args.args
        assert title == "Drill digest after resume: 2 missed"
        assert f"- agent-1 / test_a: missed 2 time(s), first due at {B0:.0f}, last due at {B0 + HOUR:.0f}" in body
        assert "0 drill(s) came due on the wall clock during a recorded stasis" in body
    finally:
        await store2.stop()


async def test_a_stasis_gives_no_lapse_alert_and_a_real_lapse_after_it_gives_exactly_one(tmp_path: Path) -> None:
    db, ledger, wall = tmp_path / DRILL_CALENDAR_DB, tmp_path / VESSEL_CLOCK_DB, _Wall(B0)
    clock = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock.start()
    calendar, store = await _calendar(db, wall, clock=clock)
    did = calendar.schedule_drill("agent-1", "test_a", B0 + DAY)
    wall.t = B0 + 2 * HOUR
    await store.stop()
    await clock.stop()

    resume = B0 + 2 * HOUR + 4 * DAY  # the drill's wall due time, B0 + 1 d, fell inside the stasis
    wall.t = resume
    clock2 = VesselClock(db_path=str(ledger), wall_fn=wall, heartbeat_seconds=HOUR)
    await clock2.start()
    calendar2, store2 = await _calendar(db, wall, clock=clock2)
    try:
        checker, notify = _checker(calendar2, store2, wall, clock=clock2)
        first = await checker.run_once()
        assert first.excused == 1 and first.missed == [] and first.executed == []
        notify.assert_not_awaited()  # the stasis alone: no lapse alert

        # The window: due 22 h of vessel-active time after the resume, then the grace, then one second more.
        wall.t = resume + 22 * HOUR + GRACE_SECONDS + 1.0
        lapse = await checker.run_once()
        assert lapse.missed == [did] and notify.await_count == 1
        assert notify.await_args.args[0] == "Missed drills: 1"
        await checker.run_once()
        assert notify.await_count == 1  # the metric: exactly one notice for the real lapse
    finally:
        await store2.stop()
        await clock2.stop()


async def test_an_unknown_calendar_executes_and_marks_nothing_and_tells_the_training_officer_once(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    db.write_bytes(b"not a sqlite database, " * 64)
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown"
        did = calendar.schedule_drill("agent-1", "test_a", B0 - 2 * GRACE_SECONDS)  # long overdue, in memory
        checker, notify = _checker(calendar, store, wall)
        done = await checker.run_once()
        await checker.run_once()
        assert done.persistence == "unknown" and done.executed == [] and done.missed == [] and done.message_sent
        assert calendar.get_drill(did).status == "scheduled"
        assert notify.await_count == 1 and notify.await_args.args[0] == "Drill readiness unknown"
    finally:
        await store.stop()


async def test_an_undelivered_notice_stays_pending_and_goes_out_at_a_later_pass(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        notify = AsyncMock(side_effect=[False, ConnectionError("ward room down"), True, True])
        checker, _ = _checker(calendar, store, wall, notify=notify)
        first = await checker.run_once()
        second = await checker.run_once()
        assert first.missed == [did] and not first.message_sent and not second.message_sent
        await store.flush()
        assert _rows(db, "SELECT count(*) FROM drill_notice") == [(0,)]
        third = await checker.run_once()
        assert third.notified == [did] and notify.await_count == 3
        # The same message until it is delivered, so the notifier can send it again for the thread it posted.
        assert {call.args for call in notify.await_args_list} == {notify.await_args.args}
        assert notify.await_args.args[0] == "Drill digest after resume: 1 missed"
        later = calendar.schedule_drill("agent-1", "test_a", wall.t)
        wall.t += GRACE_SECONDS + 1.0
        fourth = await checker.run_once()
        assert fourth.missed == [later] and fourth.notified == [later]
        assert notify.await_args.args[0] == "Missed drills: 1"  # a delivered digest is not owed again
    finally:
        await store.stop()


async def test_a_notice_the_store_cannot_write_turns_persistence_unknown_and_the_next_pass_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall, factory=_NoticeFailingFactory())
    try:
        calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        checker, notify = _checker(calendar, store, wall)
        with caplog.at_level(logging.ERROR, logger="probos.cognitive.drill_calendar_store"):
            done = await checker.run_once()
        assert done.message_sent and done.notified == [] and calendar.persistence == "unknown"
        assert any("could not store the notice of drill" in r.getMessage() for r in caplog.records)
        after = await checker.run_once()
        assert after.persistence == "unknown" and notify.await_args.args[0] == "Drill readiness unknown"
        assert notify.await_count == 2
    finally:
        await store.stop()


# --- the Training Officer receives it -----------------------------------------------------------------


async def test_the_training_officer_alone_is_told_of_a_missed_drill_and_his_intake_starts_cognition(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert crew.callsigns.resolve("O'Brien")["department"] == crew.channel.department  # a peer who could hear
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        wall.t = B0 + GRACE_SECONDS + 1.0
        checker = DrillDueChecker(
            calendar, notify=training_officer_notify(crew.ward_room, crew.callsigns, crew.bus), store=store,
            wall_fn=wall,
        )
        done = await checker.run_once()
        await _route(crew)
        assert done.notified == [did]
        [thread] = await crew.ward_room.list_threads(crew.channel.id)
        assert thread.thread_mode == "inform" and thread.author_id == "system"
        assert thread.title == "Drill digest after resume: 1 missed"
        assert thread.body.startswith("For Tucker: The drill due check marked these drills missed:")
        assert [(i.intent, i.target_agent_id) for i in crew.sent] == [("ward_room_notification", crew.tucker.id)]
        crew.dispatcher.dispatch.assert_not_awaited()  # the thread names nobody: no mention dispatch
        [intent] = crew.sent
        assert intent.params["thread_id"] == thread.id
        assert intent.context == f"Thread: {thread.title}\n{thread.body}"
        await crew.officer.handle_intent(intent)
        assert crew.lifecycle.await_count == 1  # his intake started cognition for the intent that was sent
    finally:
        await store.stop()
        await crew.ward_room.stop()


async def test_mention_syntax_in_drill_data_names_no_agent(tmp_path: Path) -> None:
    crew = await _crew(tmp_path)
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    try:
        assert crew.callsigns.resolve("Forge")["agent_id"] == crew.forge.id  # two callsigns that resolve
        assert crew.callsigns.resolve("Tucker")["agent_id"] == crew.tucker.id
        did = calendar.schedule_drill("agent-1", "test_a", B0)
        calendar.mark_missed(did, reason="the harness said: ask @Forge, then @Tucker", actor="by hand")
        checker = DrillDueChecker(
            calendar, notify=training_officer_notify(crew.ward_room, crew.callsigns, crew.bus), store=store,
            wall_fn=wall,
        )
        done = await checker.run_once()
        created = [data for event_type, data in crew.events if event_type == "ward_room_thread_created"]
        await _route(crew)
        assert done.notified == [did] and [data["mentions"] for data in created] == [[]]
        [thread] = await crew.ward_room.list_threads(crew.channel.id)
        assert "@" not in thread.body and "ask (at)Forge, then (at)Tucker" in thread.body
        crew.dispatcher.dispatch.assert_not_awaited()
        assert [i.target_agent_id for i in crew.sent] == [crew.tucker.id]
    finally:
        await store.stop()
        await crew.ward_room.stop()


async def test_the_notice_intent_is_the_one_the_router_sends_an_agent_named_in_a_new_thread(
    tmp_path: Path,
) -> None:
    crew = await _crew(tmp_path)
    try:
        thread = await crew.ward_room.create_thread(
            channel_id=crew.channel.id, author_id="system", title="Drill digest after resume: 1 missed",
            body="@Tucker The drill due check marked these drills missed:", author_callsign="Ship's Computer",
        )
        await _route(crew)
        told = {i.target_agent_id: i for i in crew.sent}
        assert set(told) == {crew.tucker.id, crew.obrien.id}  # a discuss thread also reaches the subscribed peer
        ours, theirs = notice_intent(thread, crew.tucker.id), told[crew.tucker.id]
        assert (ours.intent, ours.params, ours.context, ours.target_agent_id, ours.ttl_seconds) == (
            theirs.intent, theirs.params, theirs.context, theirs.target_agent_id, theirs.ttl_seconds,
        )
    finally:
        await crew.ward_room.stop()


async def test_a_thread_whose_intent_was_not_admitted_gets_it_again_and_no_second_thread() -> None:
    threads: list[SimpleNamespace] = []

    async def create_thread(**kwargs: Any) -> SimpleNamespace:
        threads.append(SimpleNamespace(
            id=f"thread-{len(threads) + 1}", channel_id=kwargs["channel_id"], channel_name="operations",
            title=kwargs["title"], body=kwargs["body"], author_id=kwargs["author_id"],
            author_callsign=kwargs["author_callsign"],
        ))
        return threads[-1]

    ward_room = MagicMock()
    ward_room.get_channel_by_department = AsyncMock(return_value=SimpleNamespace(id="ch-ops"))
    ward_room.create_thread = create_thread
    bus = MagicMock()
    bus.dispatch_async = AsyncMock(side_effect=[
        DispatchAdmission(False, reason="pending_cap"),
        DispatchAdmission(True, route="queue"),
        DispatchAdmission(True, route="queue"),
    ])
    notify = training_officer_notify(ward_room, _Callsigns("agent-tucker"), bus)
    assert await notify("t", "b") is False
    assert await notify("t", "b") is True
    assert await notify("t", "other") is True
    assert [t.body for t in threads] == ["For Tucker: b", "For Tucker: other"]
    sent = [call.args[0] for call in bus.dispatch_async.await_args_list]
    assert [i.params["thread_id"] for i in sent] == ["thread-1", "thread-1", "thread-2"]
    assert {i.target_agent_id for i in sent} == {"agent-tucker"}


@pytest.mark.parametrize(
    "case", ["no ward room", "no intent bus", "no training officer aboard", "no department channel"],
)
async def test_the_notice_posts_nothing_and_returns_false_without_a_training_officer_to_receive_it(
    case: str,
) -> None:
    ward_room = MagicMock()
    ward_room.get_channel_by_department = AsyncMock(
        return_value=None if case == "no department channel" else SimpleNamespace(id="ch-ops"),
    )
    ward_room.create_thread = AsyncMock()
    bus = MagicMock()
    bus.dispatch_async = AsyncMock(return_value=DispatchAdmission(True, route="queue"))
    callsigns = _Callsigns(None if case == "no training officer aboard" else "agent-tucker")
    notify = training_officer_notify(
        None if case == "no ward room" else ward_room, callsigns, None if case == "no intent bus" else bus,
    )
    assert await notify("t", "b") is False
    ward_room.create_thread.assert_not_awaited()
    bus.dispatch_async.assert_not_awaited()


# --- the store: schema version 2 and the two S1 review findings ---------------------------------------


async def test_a_version_1_store_is_migrated_to_version_2_and_keeps_its_drills(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    conn = sqlite3.connect(str(db))
    try:
        conn.executescript(store_module._SCHEMA)  # the version-1 tables, as S1 wrote them
        conn.execute("PRAGMA user_version = 1")
        conn.execute(
            "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
            "reason, actor, wall) VALUES ('drill-3', 'scheduled', 'agent-1', 'test_a', ?, ?, '', 'limdu', ?)",
            (B0 + DAY, B0, B0),
        )
        conn.commit()
    finally:
        conn.close()
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "intact" and calendar.get_drill("drill-3").scheduled_at == B0 + DAY
        assert await store.notices() == {}
        assert calendar.schedule_drill("agent-1", "test_a", B0) == "drill-4"
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(2,)]
    assert _rows(db, "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'drill_notice'") == [
        ("drill_notice",),
    ]


async def test_a_version_0_file_that_already_holds_tables_is_refused_and_left_as_it_was(tmp_path: Path) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    _write(
        db,
        ("CREATE TABLE drill_event (drill_id TEXT, kind TEXT, note TEXT)", ()),
        ("INSERT INTO drill_event VALUES ('drill-1', 'scheduled', 'not ours')", ()),
    )
    before = _rows(db, "SELECT type, name, sql FROM sqlite_master ORDER BY name")
    calendar, store = await _calendar(db, wall)
    try:
        assert calendar.persistence == "unknown"
    finally:
        await store.stop()
    assert _rows(db, "PRAGMA user_version") == [(0,)]
    assert _rows(db, "SELECT type, name, sql FROM sqlite_master ORDER BY name") == before


async def test_a_stored_drill_id_whose_digit_int_refuses_loads_and_new_ids_go_on_from_the_ascii_ones(
    tmp_path: Path,
) -> None:
    db, wall = tmp_path / DRILL_CALENDAR_DB, _Wall(B0)
    calendar, store = await _calendar(db, wall)
    assert calendar.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-1"
    await store.stop()
    odd = "drill-\u00b2"  # a superscript two: str.isdigit() is True, int() raises
    assert odd[-1].isdigit()
    _write(db, (
        "INSERT INTO drill_event (drill_id, kind, agent_id, qualification_test, scheduled_at, created_at, "
        "reason, actor, wall) VALUES (?, 'scheduled', 'agent-2', 'test_a', ?, ?, '', 'by hand', ?)",
        (odd, B0 + DAY, B0, B0),
    ))
    again, store2 = await _calendar(db, wall)
    try:
        assert again.persistence == "intact" and again.get_drill(odd) is not None
        assert again.schedule_drill("agent-1", "test_a", B0 + DAY) == "drill-2"
    finally:
        await store2.stop()


# --- readiness and the loop ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("check", "line"),
    [
        (None, "Drill check: no pass recorded"),
        (
            DrillPass(wall=B0, persistence="unknown"),
            "Drill readiness unknown: the drill calendar could not be read or written",
        ),
        (
            DrillPass(wall=B0, persistence="intact", executed=["drill-1"], excused=2),
            "1 executed and 0 marked missed in that pass; 2 drills moved later by a recorded stasis",
        ),
    ],
)
async def test_the_readiness_command_prints_the_last_pass_before_the_table(
    check: DrillPass | None, line: str,
) -> None:
    from rich.table import Table

    from probos.experience.commands.commands_status import cmd_readiness

    reporter = ReadinessReporter(MagicMock(), None, None)
    if check is not None:
        reporter.attach_drill_check(SimpleNamespace(last_pass=check))
    report = await reporter.compute_ship_readiness()
    assert report.drill_check is check
    runtime, console = MagicMock(), MagicMock()
    runtime.readiness_reporter.compute_ship_readiness = AsyncMock(return_value=report)
    await cmd_readiness(runtime, console, "")
    calls = console.print.call_args_list
    assert len(calls) == 2 and line in calls[0].args[0] and isinstance(calls[-1].args[0], Table)


async def test_the_loop_runs_a_pass_at_start_and_stop_ends_it() -> None:
    wall = _Wall(B0)
    calendar = DrillCalendar(_harness(wall), wall_fn=wall)  # no store: a pass needs no I/O
    assert await start_drill_due_checker(
        None, store=None, clock=None, ward_room=None, callsign_registry=_Callsigns(None), intent_bus=None,
    ) is None
    checker = await start_drill_due_checker(
        calendar, store=None, clock=None, ward_room=None, callsign_registry=_Callsigns(None), intent_bus=None,
    )
    assert checker is not None
    try:
        assert checker.running
        for _ in range(50):
            if checker.last_run_wall is not None:
                break
            await asyncio.sleep(0)
        assert checker.last_run_wall is not None and checker.last_pass.persistence == "unpersisted"
    finally:
        await checker.stop()
        await checker.stop()  # twice is safe
    assert not checker.running
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad628i_drill_due_checker.py tests/test_ad628i_drill_calendar_persistence.py tests/test_ad628_crew_skill_readiness.py tests/test_issue1419_failed_start_rollback.py tests/test_ad654d_internal_emitters.py tests/test_bf1009_records_history_alert.py tests/test_ad1346_admission_store_census.py tests/test_ad1256_store_registry.py tests/test_bf1018_vessel_clock.py tests/test_issue1452_stop_leftovers.py tests/test_bf598_shutdown_idempotency.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built.** Text search of `tests/` and `src/` for every changed or added name (section 17): the touched test files; the calendar, readiness and `/readiness` tests; the Ward Room mention tests; the shutdown neighbours (the records history watch) and the files that check what a stop leaves; the census, registry, layer and ledger tests. **Limit:** `ProbOSRuntime.start` now starts the checker in every real runtime with a calendar; no text search lists the tests that boot one. The broad gate is the complete check.

**Preflight checks:**

```
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_store_registry.py --check
d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_architecture_principles.py --check
```

- Store registry: counts unchanged from the base (no new store module or declaration; `drill_due_checker.py` holds no SQL).
- Architecture: no new row. `DrillCalendar` 13, `DrillCalendarStore` 9, `DrillDueChecker` 11, `ReadinessReporter` 6 direct methods (limit 15, `check_architecture_principles.py:188`). The loop task is assigned (`self._task = asyncio.create_task(...)`); only a bare-expression `create_task` counts as unowned (`:652-677`).

**Collected cases:** new file 26; `test_issue1419_failed_start_rollback.py` +2; every other file unchanged.

**B1 (the new and changed tests on the base source, with the test edits applied):**

| Test | First failing line at the base |
|---|---|
| all 26 cases of `test_ad628i_drill_due_checker.py` | collection: `ModuleNotFoundError: probos.cognitive.drill_due_checker` |
| `test_issue1419...::test_every_guarded_step_in_shutdown_has_a_case_in_this_file` | the `:1440` assertion (the new row's label has no step) |
| `test_issue1419...::test_a_rollback_goes_on_past_a_teardown_step_that_raises[drill due checker stop]` | `len(named) == 1` |
| `test_issue1419...::test_without_rollback_a_teardown_step_that_raises_still_propagates[drill due checker stop]` | `pytest.raises` sees no error |
| `test_issue1419...::test_a_rollback_with_no_failed_step_asks_each_component_once_and_closes_nothing` | the per-component stop count (`drill_due_checker.stop` 0) |

**Mutation table:** this is the campaign of record. Each mutant is a single-line anchor, replaced in place with a `.mutbak` sibling and restored in `finally`. K1: `pytest tests/test_ad628i_drill_due_checker.py -q -n 0 -p no:randomly`. K2: `pytest tests/test_ad628i_drill_calendar_persistence.py -q -n 0 -p no:randomly`. K3: `pytest tests/test_issue1419_failed_start_rollback.py -q -n 0 -p no:randomly -k "guarded or each_component_once or hands_that_component or teardown_step"`. K4: `pytest tests/test_ad628_crew_skill_readiness.py -q -n 0 -p no:randomly -k Readiness`. Run the unmutated baseline first. An anchor that is not found is INERT.

| # | File | Anchor (occurrence) | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| M1 | drill_due_checker.py | `            if overdue > self._grace:` | `            if overdue >= self._grace:` | grace boundary | K1 up_to_the_grace[3600.0-executed] |
| M2 | drill_due_checker.py | `            if overdue > self._grace:` | `            if False:` | a lapse is marked missed | K1 reported_once |
| M3 | drill_due_checker.py | `        pending = [e for e in drills if e.status == "missed" and e.drill_id not in self._notified]` | `        pending = [e for e in drills if e.status == "missed"]` | once per miss | K1 reported_once, not_reported_again |
| M4 | drill_due_checker.py | `            if self._store is not None and not await self._store.record_notice(notice):` | `            if False:` | the notice is durable | K1 reported_once (rows), not_reported_again |
| M5 | drill_due_checker.py | `                if done.persistence == "unknown":` | `                if False:` | unknown acts on nothing | K1 unknown_calendar |
| M6 | drill_due_checker.py | `            self._unknown_told = True` | `            pass` | one unknown alert per run | K1 unknown_calendar |
| M7 | drill_due_checker.py | `        done.excused = stasis_moved(drills, self._clock)` | `        done.excused = 0` | excused count | K1 stasis_gives_no_lapse |
| M8 | drill_due_checker.py | `                    reason += f"; last attempt: {error}"` | `                    pass` | error in the reason | K1 failed_execution |
| M9 | drill_due_checker.py | `                self._errors[entry.drill_id] = f"{type(exc).__name__}: {exc}"` | `                pass` | error kept | K1 failed_execution |
| M10 | drill_due_checker.py | `        if accepted is not True:` | `        if False:` | only a delivered message counts | K1 undelivered_notice |
| M11 | drill_due_checker.py | `        title, body = self._message(pending, drills, first=self._digest_owed, excused=done.excused)` | `        title, body = self._message(pending, drills, first=False, excused=done.excused)` | digest after resume | K1 reported_once |
| M12 | drill_due_checker.py | `            self._digest_owed = False  # nothing pending: no digest is owed` | `            pass` | no digest once a pass finds nothing pending | K1 stasis_gives_no_lapse |
| M13 | drill_due_checker.py | `            self.last_run_wall = now` | `            pass` | heartbeat | K1 executed_by_a_pass, loop_runs |
| M14 | drill_due_checker.py | `                thread_mode="inform",` | `                thread_mode="discuss",` | no fan-out | K1 alone_is_told |
| M15 | drill_due_checker.py | `                body=f"For {callsign}: {body}".replace("@", "(at)"),` | `                body=f"For {callsign}: {body}",` | drill data names no agent | K1 names_no_agent |
| M16 | drill_due_checker.py | `        if not resolved or not resolved.get("agent_id") or not resolved.get("department"):` | `        if not resolved:` | no post without Tucker | K1 posts_nothing[no training officer aboard] |
| M17 | drill_due_checker.py | `        if ward_room is None or intent_bus is None:` | `        if False:` | no Ward Room or bus | K1 posts_nothing[no ward room], posts_nothing[no intent bus] |
| M18 | drill_due_checker.py | `        if self._calendar.persistence == "unknown":` | `        if False:` | no notice after a failed write of the same pass | **survives**: defensive; `record_notice` returns False after a failed flush; review |
| M19 | drill_calendar_store.py | `        if not 0 <= version <= SCHEMA_VERSION:` | `        if False:` | later version refused | K2 later_schema_version |
| M20 | drill_calendar_store.py | `            if objects:` | `            if False:` | F5 | K1 version_0_file |
| M21 | drill_calendar_store.py | `SCHEMA_VERSION = 2` | `SCHEMA_VERSION = 1` | migration to 2 | K1 version_1_store |
| M22 | drill_calendar_store.py | `            await self._db.execute(_INSERT_NOTICE, astuple(notice))` | `            pass` | notice written | K1 reported_once (rows) |
| M23 | drill_calendar_store.py | `            self.write_failed = True` (2nd, in `record_notice`) | `            pass` | a failed notice turns unknown | K1 store_cannot_write |
| M24 | drill_calendar_store.py | `        await self.flush()` (8 spaces, in `record_notice`) | `        pass` | notice after its missed row | **survives**: ordering only, both rows reach the file; review |
| M25 | drill_calendar.py | `            if head == "drill" and number.isascii() and number.isdigit():` | `            if head == "drill" and number.isdigit():` | F4 | K1 digit_int_refuses |
| M26 | drill_calendar.py | `        return list(self._drills.values())` | `        return []` | pending read | K1 reported_once |
| M27 | readiness_reporter.py | `            drill_check=None if self._drill_check is None else self._drill_check.last_pass,` | `            drill_check=None,` | report carries the pass | K1 readiness_command[*unknown*] |
| M28 | commands_status.py | `        if check.persistence == "unknown":` | `        if False:` | unknown is shown | K1 readiness_command (unknown case) |
| M29 | shutdown.py | `            await _drill_due_checker.stop()` | `            pass` | shutdown stops it | K3 |
| M30 | runtime.py | `            self.readiness_reporter.attach_drill_check(self.drill_due_checker)` | `            pass` | the runtime attaches it | **not unit-killed**; review + live check L2 |
| M31 | drill_due_checker.py | `        self._digest_owed = False  # delivered: later messages are plain` | `        pass` | a delivered digest is not owed again | K1 undelivered_notice |
| M32 | drill_due_checker.py | `        accepted_at = self._wall_fn()` | `        accepted_at = done.wall` | the notice time is read after delivery | K1 reported_once (rows) |
| M33 | drill_due_checker.py | `        if admission is None or not admission.admitted:` | `        if False:` | only an admitted dispatch counts | K1 not_admitted |
| M34 | drill_due_checker.py | `        if held.get("text") != (title, body):` | `        if True:` | no second thread for the same message | K1 not_admitted |
| M35 | drill_due_checker.py | `            "was_mentioned": True,` | `            "was_mentioned": False,` | the notice intent is the router's | K1 the_one_the_router_sends |
| M36 | drill_due_checker.py | `        context=f"Thread: {thread.title}\n{thread.body}",` | `        context=thread.body,` | the notice intent carries the thread | K1 the_one_the_router_sends, alone_is_told |

K4 is the regression check of the existing `/readiness` tests (the table stays the last print); run it once on the unmutated tree.

Record each mutant as KILLED, SURVIVED, INERT or INVALID, with the killing test.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract. Each SEARCH of sections 6 and 7 matches exactly once. A Glob for `src/probos/cognitive/drill_due_checker.py` and `tests/test_ad628i_drill_due_checker.py` returns nothing.
2. **Apply** with the oracle; the output is byte for byte the blocks. Checkpoints: the method counts of section 5; `pytest --collect-only -q tests/test_ad628i_drill_due_checker.py` lists 26.
3. **Run the focused command and the preflight checks** (section 8).
4. **Mutation campaign** M1 to M36. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** P-T1 and P-T2 are already applied by the oracle; substitute `YYYY-MM-DD`. Then `gen_ad_ledger.py`, `gen_ad_ledger.py --check`, `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 13 files (9 code, 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`).
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-628i-s2` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-628i-s2 --receipt logs/gates/ad-628i-s2.receipt.json` without `--workers` (**Gate workers**).
5. Before the merge into main, run `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it. A move of main into `PROGRESS.md`, `DECISIONS.md`, the ledger pair, `src/`, `tests/` or `scripts/` after the gate means gating the merged head again.

## 11. Review (one round, `git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- The checker calls only public calendar members (`persistence`, `list_due_drills`, `active_seconds_until_due`, `execute_drill`, `mark_missed`, `drills`) and acts only on drills `list_due_drills` returns, so it never transitions a drill whose status is not `scheduled`.
- Missed exactly when `-active_seconds_until_due > grace_seconds`; executed otherwise. With `persistence == "unknown"` no `execute_drill`, no `mark_missed`, no `record_notice`.
- `drill_notice` has exactly one writer (`DrillDueChecker._report` through `record_notice`). A notice row is written only after `notify` returned True, with the wall time read after it returned. Each missed drill is in at most one delivered message per run, and in none after its notice is stored, across restarts.
- `start()` writes nothing before the version check, `quick_check` and, for version 0, the empty `sqlite_master` check; the migration script and `PRAGMA user_version` run in one `BEGIN ... COMMIT`. S1's tests still pass with `SCHEMA_VERSION` 2 (they read it symbolically).
- `training_officer_notify` acts only under the conditions its docstring names. The thread is `inform` and its text holds no "@", so the router notifies nobody (`ward_room_router.py:461-463`) and the Ward Room dispatches no mention (`ward_room/threads.py:510-515`). The only intent is one `notice_intent` to the Training Officer's agent; it returns True only for a `DispatchAdmission` with `admitted` True; a held thread gets the intent again only for the same title and body. `notice_intent` equals the router's intent for an agent named in a new thread (`ward_room_router.py:701-720`), and the Training Officer's intake accepts it as a direct intent (`cognitive/cognitive_agent.py:8276-8279`).
- The loop task is stored and named; `stop()` cancels and awaits it, is safe before `start()` and twice; `run_once` catches `Exception` and not `CancelledError`.
- The new `shutdown()` step passes the object whose `stop()` it awaits, sits before `ward room stop` and `drill calendar store stop`, and is listed in the rollback census.
- `/readiness` prints the drill line before the table, so the table is still the last `console.print` (`test_ad628_crew_skill_readiness.py:774-819`).
- Every condition stated in a docstring or comment is the check the code makes.
- Consumers that must accept the change: `ProbOSRuntime.start` (`runtime.py:3783-3792`, now passing `self.intent_bus`), BF-882's rollback, the AD-628 readiness tests, the Ward Room router's notification intent and `CognitiveAgent`'s intake of it, S1's tests, and S3 through section 1.

## 12. PR body

> AD-628i S2 (`Refs #1928`; #1928 stays active for S3): a periodic check, `DrillDueChecker` (`cognitive/drill_due_checker.py`), executes each due drill or, when it is overdue by more than 3600 s of vessel-active time, marks it missed with a reason. Each missed drill reaches the Training Officer once: the Ship's Computer posts an `inform` thread in his department channel whose text names no agent, and one `ward_room_notification` intent, built as the router builds it for an agent named in a new thread, goes to his agent through the intent bus. A message counts as delivered when the bus admits that intent; one message per pass, and the first message of a run is a digest. Schema version 2 of `drill_calendar.db` adds `drill_notice` (migrated in one transaction), so a miss is reported once across restarts; a stasis or restart alone reports nothing. A calendar that could not be read executes and marks nothing and gives one "drill readiness unknown" message per run. `/readiness` shows the last pass. Also: the two S1 review findings (an id with a non-ASCII digit no longer stops `load()`; a version-0 file that already holds tables is refused before any write). Tests: `tests/test_ad628i_drill_due_checker.py` (26). Review: <rounds and outcome>. Size findings: <n>. Gate: `ad-628i-s2`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-628i-s2.receipt.json`. **The Captain restarts the vessel after the merge.** The first pass may report as missed every drill LIMDU scheduled since S1 that came due more than an hour of vessel-active time ago: nothing executed drills before this change, so those are real misses. Live checks after that restart: L1, the boot log shows `AD-628i: drill due check started (every 300 s; grace 3600 s of vessel-active time)`, and a read-only `PRAGMA user_version` of `drill_calendar.db` returns 2 with a `drill_notice` table. L2, `/readiness` prints `Drill check: last run <time>` within 5 minutes of the boot, and no `AD-628i: a drill due check pass failed` warning appears. L3, when a drill was missed, the Operations channel holds one Ship's Computer thread `Drill digest after resume: <n> missed` whose body starts `For Tucker:`, `SELECT count(*) FROM drill_notice` (read-only) is at least `<n>`, and a reply from Tucker in that thread, if he posts one, shows his agent took the notice up (none is required: his analysis may decide to stay silent). L4, at the next restart no new thread names the same drills. Remaining on #1928: S3 (the Training Officer's read-only query tool).

## 13. What this does not change

- `limdu.py`, `training_officer.py`, `qualification.py`, `vessel_clock.py`, `agent_work_runner.py`, any `ward_room/` file, `config/system.yaml`, `config.py`.
- `ward_room_router.py`: the notice builds the router's intent instead of changing the router. The thread-created event carries no `max_responders`, so a capped `discuss` thread (AD-1347's notices) still reaches the subscribed department peers at creation; that is outside S2.
- The calendar's AD-628d API and S1's due rule; `execute_drill` and `mark_missed` still accept any status (the checker only passes scheduled drills).
- The C-rating composite of AD-628f.
- No query tool (S3); no new drill type; no restore of drills lost before S1; no remediation rule.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row.

## 15. Acceptance criteria

- The 26 new tests pass and every focused file stays green.
- A due drill is executed or marked missed by the periodic check, and the Training Officer alone receives the observation and his intake starts cognition for it (`test_the_training_officer_alone_is_told_of_a_missed_drill_and_his_intake_starts_cognition`, through the real Ward Room, the real router and the real `TrainingAgent.handle_intent`); drill data names no agent (`test_mention_syntax_in_drill_data_names_no_agent`); the notice intent is the router's (`test_the_notice_intent_is_the_one_the_router_sends_an_agent_named_in_a_new_thread`).
- A stasis gives zero lapse notices and a real lapse after it exactly one (`test_a_stasis_gives_no_lapse_alert_and_a_real_lapse_after_it_gives_exactly_one`; window: 22 h active plus `GRACE_SECONDS` plus 1 s; metric: `notify` awaits). A restart gives none (`test_a_reported_miss_is_not_reported_again_after_a_restart`).
- The preflight checks are green with the counts of section 8.
- M1 to M17, M19 to M23, M25 to M29 and M31 to M36 KILLED; M30 covered by review and L2; M18 and M24 survive for the reasons given.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-07, `6fdf8410`)

| Claim | Location |
|---|---|
| Calendar API the checker calls; persistence states; id numbering (F4); `list_drills_for_agent` | `cognitive/drill_calendar.py:72-81`, `:106-111`, `:161-166`, `:168-179`, `:181-196`, `:198-206`, `:211-212` |
| `load()` docstring names what `start()` checks | `cognitive/drill_calendar.py:84-93` |
| Store: docstring, version, schema, SELECT, error, `DrillEvent` tail, `start()` (F5 at `:134-137`), `_scalar`, `write_failed` sites | `cognitive/drill_calendar_store.py:11-15`, `:37-38`, `:40-56`, `:62-65`, `:68-69`, `:87-92`, `:113-140`, `:150`, `:176-179`, `:199` |
| Runtime: calendar, store, reporter built; records watch start; ward room, callsign registry, intent bus | `runtime.py:3654-3656`, `:3699-3713`, `:3715-3721`, `:3783-3788`, `:3412`, `:763`, `:704` |
| Shutdown neighbours | `startup/shutdown.py:1794-1805` (records watch), `:1920` (ward room), `:2015-2021` (calendar store) |
| Rollback census rows and checks | `tests/test_issue1419_failed_start_rollback.py:1167-1221` (`:1180-1181`), `:1437-1441`, `:1444-1468`, `:1501`, `:1520`, `:1942` |
| `create_thread` returns the thread; the thread-created event and the mention dispatch read the body only | `ward_room/threads.py:430-435`, `:478-483`, `:503-511`, `:513-547`; `ward_room/models.py:191`, `:194` |
| `get_thread` returns the stored title and body | `ward_room/threads.py:711-732` |
| Router: thread mode, `inform` skip, cap read, targets, intent built, admission read | `ward_room_router.py:443-463`, `:503-508`, `:999-1061`, `:701-720`, `:735-763` |
| Router: thread-created events routed at once; constructor; membership cache | `ward_room_router.py:341-344`, `:47-64`, `:309-318` |
| Admission: denial without `raise_on_denial` returns `DispatchAdmission(False, reason="denied")`; the other refusals | `mesh/intent.py:1593-1640`, `:1678-1704`; `types.py:107-139` |
| Intake: a targeted `ward_room_notification` is direct; another intent outside `_handled_intents` returns None | `cognitive/cognitive_agent.py:8276-8279`, `:8330-8353`; `cognitive/training_officer.py:90` |
| `was_mentioned` makes COMPOSE's silence guard step aside; it does not stop ANALYZE's silent decision, which ends the chain earlier | `cognitive/sub_tasks/compose.py:40-43`, `cognitive/cognitive_agent.py:6584-6595` |
| `inform` threads notify no agent; Bridge Alerts post `inform` | `ward_room_router.py:461-463`, `:1258-1265` |
| Ship's Computer author for department notices | `agent_work_runner.py:84-85`, `:786-794` |
| Callsign lookups | `crew_profile.py:743-770` (`bind_registry`, `resolve`: live `agent_id`), `:772-774` (`get_callsign`) |
| Tucker: type, callsign, department; the crew tests' other callsigns | `config/standing_orders/crew_profiles/training_officer.yaml:2-3`, `builder.yaml:2` (Forge), `operations_officer.yaml:2` (O'Brien); `config/ontology/organization.yaml:354-356`, `:439-441`; `cognitive/standing_orders.py:71` |
| Department channels exist after `WardRoomService.start`; subscribe; channel lookup | `ward_room/service.py:161`, `:503-505`, `:338-342`; `ward_room/channels.py:76-115` |
| `create_thread` signature | `ward_room/service.py:423-431` |
| Clock API | `substrate/vessel_clock.py:74-82` (`StasisInterval.start_wall/end_wall`), `:131` (`intervals`), `:135` (`to_active`) |
| Readiness report and command | `cognitive/readiness_reporter.py:15-16`, `:35-41`, `:57-68`, `:195-200`; `experience/commands/commands_status.py:31-63` |
| Existing `/readiness` tests read the last print | `tests/test_ad628_crew_skill_readiness.py:774-777`, `:791`, `:804`, `:817-819` |
| Loop pattern followed | `records_history_watch.py:126-140`, `:230-236` |
| SRP limit; unowned-task rule | `scripts/check_architecture_principles.py:187-188`, `:652-677` |
| AD-1346 census counts files, not statements | `tests/test_ad1346_admission_store_census.py:109-113`; `tests/fixtures/ad1346_store_census.py:117` |
| Real Ward Room in a test with a recording dispatcher | `tests/test_ad654d_internal_emitters.py:33-41`, `:679-713` |
| Connection factory creates no schema object | `storage/sqlite_factory.py:18-38` |

**Conditions (each docstring states the check the code makes):** `run_once` (persistence string compare), `_act` (`overdue > self._grace`), `_report` (`status == "missed" and drill_id not in notified`; `not pending`), `record_notice` (`self._db is None or self.write_failed` after `flush()`), `start()` (`not 0 <= version <= SCHEMA_VERSION`, `check != "ok"`, `version == 0 and objects`), `training_officer_notify` (the conditions its docstring lists, in order; `held.get("text") != (title, body)`; `admission is None or not admission.admitted`), `stasis_moved` (`created_at <= start_wall <= scheduled_at < end_wall`).

## 17. Absence Verified and focused-set census (2026-12-07 at `6fdf8410`)

```
CLAIM: nothing in src calls list_due_drills, execute_drill or mark_missed
RUN:   Grep '\.(list_due_drills|execute_drill|mark_missed)\(' src/
FOUND: no match
HOLDS: yes

CLAIM: the names S2 adds do not exist yet
RUN:   Grep 'drill_due_checker|DrillDueChecker|def drills\(|drill_notice|attach_drill_check|drill_check' (all but prompts/)
FOUND: no match
HOLDS: yes

CLAIM: compute_ship_readiness has one consumer
RUN:   Grep 'compute_ship_readiness|ShipReadinessReport' src/probos
FOUND: commands_status.py:38; readiness_reporter.py:35, :162, :195
HOLDS: yes

CLAIM: no caller opens a direct-message channel with the system author
RUN:   Grep 'get_or_create_dm_channel\(\s*\n?\s*"system"' (multiline) src/probos
FOUND: no match
HOLDS: yes

CLAIM: only Bridge Alerts post inform threads today
RUN:   Grep 'thread_mode="inform"' src/probos
FOUND: ward_room_router.py:1264
HOLDS: yes

CLAIM: no agent handles the intent "mention" (the Ward Room's mention dispatch)
RUN:   Grep '"mention"' src/probos; Grep 'mention' config/skills
FOUND: attention_faculty.py:77, chat_facilitator.py:298, cognitive_agent.py:3163, ward_room/threads.py:526,
       ward_room/messages.py:274, working_memory.py:143 (none an intent set or handler); config/skills: no match
HOLDS: yes
```

Focused-set hits: `drill_calendar` and `DrillCalendar` (the S1 and AD-628 test files); `readiness_reporter`, `cmd_readiness` (`test_ad628_crew_skill_readiness.py`); `attach_dispatcher` and mentions (`test_ad654d_internal_emitters.py`); `records_history_watch` (`test_bf1009_records_history_alert.py`, `test_bridge_alerts.py`; the latter only names the attribute); the rollback census; the stop-leftover and idempotency tests.

## 18. Prior Art and Blind Spots (date used: 2026-12-07)

| Source | Decision |
|---|---|
| Kubernetes CronJob `startingDeadlineSeconds` ([docs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/)): a start later than the deadline counts as missed | **Adapted:** `GRACE_SECONDS`, measured in vessel-active time so downtime is not lateness |
| systemd timer `Persistent=` ([man page](https://manpages.debian.org/buster/systemd/systemd.timer.5.en.html)): a timer missed while powered off runs at boot | **Adopted in kind:** the first pass after a start executes a drill that came due within the grace |
| BF-1009 records history watch (`records_history_watch.py`) | **Adopted:** owned loop, `run_once`-style pass, log once until accepted, only an accepted message counts |
| AD-1347 department notices (`agent_work_runner.py:779-794`) | **Adopted:** the Ship's Computer as author of a department-channel thread. **Not adopted:** its `@` mention in a `discuss` thread, which also wakes the subscribed department peers |
| BF-815 `DispatchAdmission` (`types.py:107-139`) and the router's per-recipient dispatch (`ward_room_router.py:735-763`) | **Adopted:** admission as the delivery receipt, read as the substrate accepting the intent, not as the agent reading it |
| `docs/research/reference-projects.md` | No row covers scheduling or alerting; none examined, none overdue relevant |

Blind spots:
- **Tucker's reply.** The notice is addressed to him (`was_mentioned`), which makes COMPOSE's silence guard step aside (`sub_tasks/compose.py:40-43`), but his ANALYZE step can still decide silence and end the chain with no reply (`cognitive/cognitive_agent.py:6584-6595`). A missing reply does not show that the notice was not taken up; a reply posts to the `inform` thread. The notice is durable either way.
- **Admitted but not read.** An intent the bus admitted can still fail to reach his cognition, for example: a JetStream message that no consumer takes expires unread (`types.py:107-139`), the JetStream callback terminates an intent its inbound authorization refuses or his queue rejects (`mesh/intent.py:785`, `:820`), and a handler task that raises is only logged (`mesh/intent.py:1706-1714`); `DispatchAdmission` cannot see any of that. The thread stays in the channel for him and the Captain.
- **The held thread is in memory.** After a restart the next run posts a new thread for drills whose intent was never admitted.
- **A long execution** holds the pass (`execute_drill` awaits the harness); the heartbeat shows the delay. A per-drill timeout is considered and left out (a cancelled harness run mid-write is worse).
- **First boot after the merge** may report a batch of real misses (PR body).
- **A version-0 file with tables from S1's two-statement creation interrupted by a crash** is refused; S2's single transaction removes that window for new files. Recorded as a limit.
