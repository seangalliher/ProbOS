"""BF-930 / BF-932: timing lines for the spoken-reply path and the Captain-DM reply path (log-only).

These lines say where the time of one call went. They change no result, order, status or timeout of
what they measure. Durations are milliseconds between two readings of one monotonic clock
(``time.perf_counter``), never wall time. A failure while writing a line is dropped at DEBUG (Tier 1,
swallow: a measurement is never a reason for a reply to fail), and when the DEBUG note fails too (the
logger is what failed) that is dropped without a trace; ``asyncio.CancelledError`` is not an
``Exception`` and passes through.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_logger = logging.getLogger(__name__)  # for AD-1390's notes; the functions below take their caller's ``logger``


def ms_between(start: float, end: float) -> float:
    """Milliseconds from ``start`` to ``end``, two readings of the same monotonic clock; never negative."""
    return max(0.0, (end - start) * 1000.0)


def _note_dropped(logger: logging.Logger, message: str, *args: object) -> None:
    """The DEBUG note that a line was dropped, with the exception being handled.

    The logger is what failed, so it may fail here too. That is dropped without a trace (Tier 1, swallow):
    nothing is left to write to, and a note must never fail the reply it is about.
    """
    try:
        logger.debug(message, *args, exc_info=True)
    except Exception:
        pass


def emit_line(logger: logging.Logger, message: str, *args: object) -> bool:
    """Write ``message % args`` at INFO. Never raises; True when the line was written."""
    try:
        logger.info(message, *args)
        return True
    except Exception:
        _note_dropped(logger, "BF-930: a timing line failed and was dropped: %s", message)
        return False


class TurnStages:
    """AD-1390 (#1966): where one turn's time went, by named stage, with the event loop's lateness during each.

    ``late_ms`` returns the running total of the loop's lateness, or None when nothing measures it. Each lap takes the
    time since the previous one, so the stages leave no gap and add up to the total. A name that comes back adds up.
    """

    def __init__(
        self, turn_id: str, late_ms: Callable[[], float | None], clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self.turn_id = turn_id
        self.recalling = True  # until the turn's recall ends; a shared service's marks count only meanwhile
        self.done = False
        self._late_ms = late_ms
        self._clock = clock
        self._late_known = True
        self._spent: dict[str, list[float]] = {}  # name -> [milliseconds, of which the loop was late]
        self._started = self._at = clock()
        self._late_at = late_ms()

    def lap(self, name: str) -> None:
        now, late = self._clock(), self._late_ms()
        spent = self._spent.setdefault(name, [0.0, 0.0])
        spent[0] += ms_between(self._at, now)
        if late is None or self._late_at is None:
            self._late_known = False
        else:
            spent[1] += max(0.0, late - self._late_at)
        self._at, self._late_at = now, late

    def summary(self) -> tuple[float, str, str]:
        """The total in milliseconds, the loop's lateness, and ``name=ms/late`` for each stage in order."""

        def _late(value: float) -> str:
            return f"{value:.0f}" if self._late_known else "-"

        return (
            ms_between(self._started, self._at),
            _late(sum(late for _ms, late in self._spent.values())),
            " ".join(f"{name}={ms:.0f}/{_late(late)}" for name, (ms, late) in self._spent.items()),
        )


# The Captain-DM turn this context measures. A context variable, so the observation gets no key and a task started by
# the turn (the tool loop) marks the same turn; ``done`` stops the marks of a task that outlives it.
_TURN: ContextVar[TurnStages | None] = ContextVar("ad1390_turn_stages", default=None)


@contextmanager
def own_stages() -> Iterator[None]:
    """The scope of one cognitive cycle: it starts with no measurement, and the one around it is back at the end.

    A cycle that runs inside another's turn so marks and ends only its own stages.
    """
    outer = _TURN.get()
    _TURN.set(None)
    try:
        yield
    finally:
        _TURN.set(outer)


def begin_stages(
    turn_id: str, late_ms: Callable[[], float | None], clock: Callable[[], float] = time.perf_counter,
) -> None:
    """Start measuring the turn ``turn_id`` in this context. Never raises: on a failure the turn is not measured."""
    try:
        _TURN.set(TurnStages(turn_id, late_ms, clock))
    except Exception:
        _note_dropped(_logger, "AD-1390: a turn's stages could not begin; the turn is not measured")


def mark_stage(name: str, turn_id: str | None = None, *, ends_recall: bool = False) -> None:
    """The stage ``name`` ends here. Does nothing unless this context measures a turn.

    With a ``turn_id`` the mark counts only for that turn: another agent's turn that runs inside this one is not
    counted. Without one (a shared service) it counts while the turn's recall runs. Never raises: a failure ends the
    measurement of the turn.
    """
    turn = _TURN.get()
    if turn is None or turn.done:
        return
    if turn_id is None:
        if not turn.recalling:
            return
    elif turn_id != turn.turn_id:
        return
    try:
        turn.lap(name)
    except Exception:
        turn.done = True  # its later marks read nothing
        _note_dropped(_logger, "AD-1390: the stage %s failed; the turn is no longer measured", name)
    if ends_recall:
        turn.recalling = False


def write_stages(logger: logging.Logger, turn_id: str, agent_id: str) -> bool:
    """End the turn and write its one line; True when it was written. Never raises: a failure costs only the line."""
    turn = _TURN.get()
    if turn is None or turn.done or turn.turn_id != turn_id:
        return False
    turn.done = True  # nothing counts after this
    try:
        turn.lap("after")
        total_ms, late_ms, stages = turn.summary()
    except Exception:
        _note_dropped(_logger, "AD-1390: the stages of a turn failed and were not written")
        return False
    return emit_line(
        logger,
        "AD-1390: dm stages intent=%s agent=%s total_ms=%.0f late_ms=%s stages=%s",
        turn_id[:8], agent_id[:12], total_ms, late_ms, stages,
    )


class TimingLines:
    """The INFO timing lines of one component instance: at most ``max_lines`` per ``window_s``.

    A line the budget declines is counted, and the next line written ends with ``suppressed=N``, so a
    reader knows the log is not the whole story. ``max_lines`` of 0 or less sets no bound. Make one per
    owner (a store, a service), never a module-level one: its budget is state.
    """

    def __init__(
        self,
        logger: logging.Logger,
        *,
        max_lines: int = 12,
        window_s: float = 60.0,
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._logger = logger
        self._max_lines = max_lines
        self._window_s = window_s
        self._clock = clock
        self._written: deque[float] = deque()
        self._suppressed = 0

    def emit(self, message: str, *args: object) -> bool:
        """Write the line unless this window's budget is spent; True when it was written."""
        try:
            if self._max_lines > 0:
                now = self._clock()
                while self._written and now - self._written[0] >= self._window_s:
                    self._written.popleft()
                if len(self._written) >= self._max_lines:
                    self._suppressed += 1
                    return False
                self._written.append(now)
            if self._suppressed:
                message, args = message + " suppressed=%d", (*args, self._suppressed)
                self._suppressed = 0
        except Exception:
            _note_dropped(self._logger, "BF-930: a timing budget failed; the line was dropped: %s", message)
            return False
        return emit_line(self._logger, message, *args)
