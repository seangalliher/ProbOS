"""AD-628d: Drill calendar — qualification-test scheduling queue.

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


@dataclass(frozen=True)
class DrillEntry:
    """AD-628d: a scheduled qualification drill."""

    drill_id: str
    agent_id: str
    qualification_test: str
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
        below 0 or above ``SCHEMA_VERSION``, ``PRAGMA quick_check`` answers anything but ``ok``,
        a version-0 file already holds a schema object, or the migration to ``SCHEMA_VERSION``
        raises) or the replay raises (a ``scheduled`` row for a drill already seen, or another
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
            # AD-628i S2: ASCII digits only; str.isdigit() is also True for characters int() refuses (a superscript two).
            if head == "drill" and number.isascii() and number.isdigit():
                self._next_id = max(self._next_id, int(number))
        self._loaded = True
        self.confirmed_intact_at = self._wall_fn()
        logger.info(
            "AD-628i: drill calendar loaded %d drills from %d change-record rows", len(drills), len(events),
        )

    def _registered_test_names(self) -> set[str]:
        # AD-477 QualificationHarness.registered_tests is a property returning
        # dict[str, QualificationTest].
        try:
            return set(self._harness.registered_tests.keys())
        except Exception:
            return set()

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
        """Execute the drill via QualificationHarness.run_test.

        AD-477 signature: run_test(agent_id, test_name, runtime). The
        qual_skill_bridge → SKILL_EXERCISED chain fires automatically.
        """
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

    def get_drill(self, drill_id: str) -> DrillEntry | None:
        return self._drills.get(drill_id)

    def list_drills_for_agent(self, agent_id: str) -> list[DrillEntry]:
        return [e for e in self._drills.values() if e.agent_id == agent_id]

    def drills(self) -> list[DrillEntry]:
        """AD-628i S2: every drill, in the order it was first scheduled or loaded."""
        return list(self._drills.values())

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
