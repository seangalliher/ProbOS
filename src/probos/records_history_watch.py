"""BF-1009: tell the Captain when Ship's Records' git history stops.

BF-957 made a stalled records history detectable (``probos doctor``) and logged it once; the live history then
stayed stopped for eleven weeks, because nothing reached the Captain. This watch reads the doctor's readings
(``probos.knowledge.records_git_reading``) at start and every ``RECHECK_INTERVAL_S`` while the vessel runs, and keeps
at most one Bridge alert (AD-410) for them, deduplicated and suppressible through AD-580:

- **Raised once per level.** A warn reading raises ``records_history:attention`` (ADVISORY) and a stale lock
  ``records_history:stopped`` (ALERT). While the level holds, later rechecks deliver nothing. A change of level
  resolves the old key and raises the new one.
- **Raised means posted.** A key counts as raised only when ``WardRoomRouter.deliver_bridge_alert`` returns True
  (the Ward Room thread was created). A refused or failed delivery is logged once and asked again at the next
  recheck. The router reports a post as refused only when ``create_thread`` raised, which it does only when its
  commit did not complete; a commit that raised can leave the thread pending on the Ward Room's shared connection,
  where a later commit stores it, and the next recheck then posts the alert a second time.
- **Resolved by itself.** A complete reading under every threshold resolves the raised key through AD-580's
  ``resolve_alert``. A recurrence is raised again once AD-580 stops suppressing the key, one
  ``resolve_clean_period`` after the previous raise: AD-580's guard against a flapping alert.
- **The Captain's suppression holds.** A muted or dismissed key is not raised. The watch asks
  ``BridgeAlertService.is_suppressed`` first, which records no detection, so a lasting condition does not keep a
  resolved key suppressed for as long as it lasts.
- **Unavailable is not an alarm.** A reading that raised or timed out raises and resolves nothing, and so does a
  repository that is disabled, has auto_commit off, does not exist yet, or is not a git repository
  (``locate_records_repo``). A reading with a part unread may raise from the parts it read, but never resolves and
  never lowers the raised level: a part not read is no evidence of recovery.
- **It repairs nothing.** It removes no lock and commits no backlog (BF-957, decision 4).
- **A restart raises again.** The raised key lives in memory, so after a restart a level that still holds is raised
  once more: one Ward Room thread and one Captain notification per boot. The Captain's mute, dismissal and mark-done
  outlive the restart (``BridgeAlertService``'s state file, BF-1017 S4), and the watch asks ``is_suppressed`` first.
- **No time bound on a delivery.** The delivery is awaited inside the recheck lock, so a Ward Room call that never
  returns holds the lock, and no later recheck runs until ``stop`` cancels it. The Ward Room's connection sets
  ``busy_timeout`` to 5000 ms (``WardRoomService.start``), so a write lock held elsewhere raises instead of waiting
  without end. A bound would cancel a post whose commit may still complete and count it as not posted, and the next
  recheck would post it a second time.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Protocol

from probos.bridge_alerts import RECORDS_HISTORY_KEYS
from probos.knowledge.records_git_reading import (
    LEVEL_FAIL,
    LEVEL_OK,
    RecordsGitReading,
    locate_records_repo,
    read_records_git,
)

if TYPE_CHECKING:
    from probos.bridge_alerts import BridgeAlert

logger = logging.getLogger(__name__)

#: Seconds between rechecks. A lock is stale after ``records.git_lock_stale_minutes`` (10 by default), so a stale lock
#: is reported within about twenty minutes of the git process that left it.
RECHECK_INTERVAL_S = 600.0
#: Seconds one reading may take: two git commands of at most 15 s each, and the stat calls.
READ_BOUND_S = 40.0


class RecordsHistoryAlerts(Protocol):
    """The three ``BridgeAlertService`` methods the watch calls."""

    def is_suppressed(self, dedup_key: str) -> bool: ...

    def check_records_history(self, reading: RecordsGitReading) -> list[BridgeAlert]: ...

    def resolve_alert(self, dedup_key: str) -> None: ...


class BridgeAlertDelivery(Protocol):
    """``WardRoomRouter.deliver_bridge_alert``: True when the Ward Room thread was created."""

    async def deliver_bridge_alert(self, alert: BridgeAlert) -> bool: ...


class RecordsHistoryWatch:
    """Reads Ship's Records' git history at start and every ``interval_seconds``, and keeps one alert for it.

    Owns its task (``start`` and ``stop``) and one piece of state: the key it raised and has not resolved.
    ``alerts`` and ``deliver`` are given together or not at all; without them it still reads, for the boot summary
    (``last_reading``).
    """

    def __init__(
        self,
        records: Any,
        data_dir: Path,
        *,
        alerts: RecordsHistoryAlerts | None = None,
        deliver: Callable[[BridgeAlert], Awaitable[bool]] | None = None,
        interval_seconds: float = RECHECK_INTERVAL_S,
        read_bound_seconds: float = READ_BOUND_S,
    ) -> None:
        if (alerts is None) != (deliver is None):
            raise ValueError("BF-1009: alerts and deliver are given together or not at all")
        self._records = records
        self._data_dir = Path(data_dir)
        self._alerts = alerts
        self._deliver = deliver
        self._interval = float(interval_seconds)
        self._read_bound = float(read_bound_seconds)
        self._raised: str | None = None
        self._last: RecordsGitReading | None = None
        self._read_failed = False
        self._delivery_failed = False
        self._first_done = asyncio.Event()
        self._stop = asyncio.Event()
        self._recheck_lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None

    @property
    def last_reading(self) -> RecordsGitReading | None:
        """The latest reading; None before the first, after a failed one, or when the repository is not read."""
        return self._last

    @property
    def read_failed(self) -> bool:
        """True when the latest recheck could not read the repository (an exception or the time bound)."""
        return self._read_failed

    @property
    def raised_key(self) -> str | None:
        """The dedup key this watch raised and has not resolved, or None."""
        return self._raised

    @property
    def running(self) -> bool:
        """True while the loop runs."""
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        """Start the loop; its first recheck runs at once. Idempotent."""
        if self.running:
            return
        self._stop.clear()
        self._task = asyncio.create_task(self._loop(), name="bf1009-records-history-watch")

    async def stop(self) -> None:
        """Stop the loop and wait for it. Idempotent. A reading already in its thread finishes there."""
        self._stop.set()
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def wait_first_reading(self, timeout: float) -> bool:
        """Wait at most ``timeout`` seconds for the first reading to be stored or to fail; True when it has.

        Its alert may still be on its way: the boot shows the reading without waiting for the Ward Room.
        """
        try:
            await asyncio.wait_for(self._first_done.wait(), timeout)
        except TimeoutError:
            return False
        return True

    async def recheck(self) -> RecordsGitReading | None:
        """Read once, then raise, keep or resolve the alert (module docstring). Never raises an ``Exception``."""
        async with self._recheck_lock:
            try:
                try:
                    reading = await asyncio.wait_for(asyncio.to_thread(self._read), self._read_bound)
                except Exception as exc:  # BF-1009: log and degrade; an unread history raises and resolves nothing
                    self._last = None
                    if not self._read_failed:
                        logger.warning(
                            "BF-1009: Ship's Records history could not be read (%s); no alert is raised or resolved "
                            "until it can be. Logged once until a reading succeeds.",
                            type(exc).__name__,
                            exc_info=True,
                        )
                    self._read_failed = True
                    return None
                self._read_failed = False
                self._last = reading
                self._first_done.set()  # the reading is stored; the boot need not wait for its delivery
                await self._apply(reading)
                return reading
            except Exception:  # BF-1009: log and degrade; the next recheck asks again
                logger.warning("BF-1009: the records-history alert could not be raised or resolved", exc_info=True)
                return self._last
            finally:
                self._first_done.set()

    def _read(self) -> RecordsGitReading | None:
        where = locate_records_repo(self._records, self._data_dir)
        if where.skip:
            return None
        return read_records_git(where.repo, self._records)

    async def _apply(self, reading: RecordsGitReading | None) -> None:
        if reading is None or self._alerts is None or self._deliver is None:
            return  # the repository is not read, or there is nothing to alert through
        level = reading.alert_level
        if level == LEVEL_OK:
            if reading.complete:
                self._resolve("the readings are back under their thresholds")
            return  # a part not read resolves nothing
        key = RECORDS_HISTORY_KEYS[level]
        if key == self._raised:
            return  # raised once; it stays raised while the level holds
        if not reading.complete and self._raised == RECORDS_HISTORY_KEYS[LEVEL_FAIL]:
            return  # a part not read is no evidence of recovery: an incomplete reading never lowers the level
        self._resolve(f"the reading's level is now {level}")
        if self._alerts.is_suppressed(key):
            return  # muted, dismissed, or held by AD-580's clean period; asked again at the next recheck
        for alert in self._alerts.check_records_history(reading):
            error: Exception | None = None
            try:
                accepted = await self._deliver(alert)
            except Exception as exc:  # BF-1009: log and degrade; the router raises only before it posts
                accepted, error = False, exc
            if accepted is not True:  # only a posted thread counts as raised; the next recheck asks again
                if not self._delivery_failed:
                    logger.warning(
                        "BF-1009: Bridge alert %s was not posted to the Ward Room; it is asked again at the next "
                        "recheck. Logged once until a delivery is accepted.",
                        alert.dedup_key,
                        exc_info=error,
                    )
                self._delivery_failed = True
                return
            self._delivery_failed = False
            self._raised = alert.dedup_key
            logger.warning("BF-1009: Bridge alert raised: %s (%s)", alert.title, reading.repo)

    def _resolve(self, why: str) -> None:
        if self._raised is None or self._alerts is None:
            return
        key, self._raised = self._raised, None
        self._alerts.resolve_alert(key)
        logger.info("BF-1009: Bridge alert %s resolved: %s", key, why)

    async def _loop(self) -> None:
        while not self._stop.is_set():
            await self.recheck()
            try:
                await asyncio.wait_for(self._stop.wait(), self._interval)
            except TimeoutError:
                continue


async def start_records_history_watch(
    records: Any,
    data_dir: Path,
    *,
    alerts: RecordsHistoryAlerts | None,
    router: BridgeAlertDelivery | None,
) -> RecordsHistoryWatch | None:
    """BF-1009: start the watch when Ship's Records keeps a history (records enabled, auto_commit on).

    It alerts when Bridge Alerts and the Ward Room router are both wired, and otherwise only reads, for the boot
    summary. Log-and-degrade: a failed start costs the alert and the boot line, never the boot.
    """
    if not (records.enabled and records.auto_commit):
        return None
    wired = alerts is not None and router is not None
    try:
        watch = RecordsHistoryWatch(
            records,
            data_dir,
            alerts=alerts if wired else None,
            deliver=router.deliver_bridge_alert if wired and router is not None else None,
        )
        await watch.start()
    except Exception:
        logger.warning(
            "BF-1009: the Ship's Records history watch did not start; a stalled history raises no alert this run",
            exc_info=True,
        )
        return None
    logger.info(
        "BF-1009: Ship's Records history watch started (every %.0f s; alerts %s)",
        RECHECK_INTERVAL_S,
        "on" if wired else "off",
    )
    return watch
