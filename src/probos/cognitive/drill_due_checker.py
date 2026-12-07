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
    ``admitted`` True: the bus's delivery substrate (JetStream, his cognitive queue or a handler task) took the
    intent for his agent. That does not mean he has read it. It returns False for a refusal (``admitted`` False): a
    denial, a closed bus, no handler for his agent, the bus's cap on pending handler tasks, or a shutdown closing
    their registration. A full cognitive queue alone is not a refusal: the bus then runs a handler task.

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
