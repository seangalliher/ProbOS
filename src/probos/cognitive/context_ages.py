"""AD-1444 (#2316): the age of each item in an agent's review context, and a line for a source that could not be read.

``ProactiveCognitiveLoop._gather_context`` puts Ward Room items, bridge alerts and system events into the context, and
two renderers of ``CognitiveAgent`` print them: the chain's situation blocks and the single-call review prompt. The loop
writes each age once, with ``add_ages``, and both renderers print what ``age_mark`` makes of it. An item without an age
and a context without a failed source are printed as they were before.

An age is wall-clock time as of the gather: how long ago the item was made, a stasis included. When a recorded stop of
the ship overlaps it by a second or more, the age also says how long the ship ran since then (AD-1453), so that a stop
does not read as neglect.

``SourceReadings`` keeps, for each agent and source, when the last reading was taken that an answered think had. The line
for a failed source says how old that reading is. Neither an age nor a reading says anything about how much of a source
the agent has seen (#2312).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final, Literal

from probos.cognitive.view_note import items_label
from probos.substrate.vessel_clock import VesselClock, active_age
from probos.utils import format_duration

ContextSource = Literal["ward_room", "alerts", "events"]

#: The key of an item's age; a recalled memory in the same context uses it too.
AGE_KEY: Final = "age"
#: The context key that holds, for each source whose read failed, how old the agent's last reading of it is.
NOT_READ_KEY: Final = "sources_not_read"
#: AD-1453: the context key that carries the readings from the gather to the think, which takes it out again.
READINGS_KEY: Final = "_source_readings"
#: What an item says when its own time cannot be used.
AGE_UNKNOWN: Final = "age unknown"
#: AD-1453: what the line of a failed source says when no answered think of the agent had a reading.
NO_READING: Final = "none since the ship started"
#: How far past now an item's time may be and still count as now.
CLOCK_SLACK_SECONDS: Final = 1.0
#: Less stopped time than this inside an age is not told.
SHORTEST_STOP_SECONDS: Final = 1.0

#: The Ward Room is several reads, and what an earlier one gave stays when a later one fails.
NOT_READ_LINES: Final[Mapping[ContextSource, str]] = {
    "ward_room": "[The Ward Room could not be read in full just now. Posts may be missing here.]",
    "alerts": "[The bridge alerts could not be read just now. Alerts may be missing here.]",
    "events": "[The system events could not be read just now. Events may be missing here.]",
}


def _wall_seconds(value: object) -> float | None:
    """An item's time as seconds since the epoch, or None when it cannot be used.

    An event's time is ISO 8601 text. Text without an offset is refused, because it would be read as local time.
    A time read from text then passes the same check as a number.
    """
    if isinstance(value, str):
        try:
            moment = datetime.fromisoformat(value)
        except ValueError:
            return None
        value = moment.timestamp() if moment.tzinfo is not None else None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        seconds = float(value)
    except OverflowError:  # AD-1453: an integer that no float can hold
        return None
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def _to_the_second(seconds: float) -> str:
    """An hour or more with the part that ``format_duration`` leaves out, such as ``1h 0m 30s``."""
    return f"{format_duration(seconds)} {format_duration(seconds % (60 if seconds < 86400 else 3600))}"


def item_age(made_at: object, now: float, clock: VesselClock | None = None) -> str:
    """How long before ``now`` an item was made, such as ``4m 12s ago``; ``AGE_UNKNOWN`` when that cannot be said.

    AD-1453: when the stops that ``clock`` recorded overlap that time by ``SHORTEST_STOP_SECONDS`` or more, it also says
    how long the ship ran since then. Two numbers that would read the same are told to the second.
    """
    seconds = _wall_seconds(made_at)
    if seconds is None or seconds - now > CLOCK_SLACK_SECONDS:
        return AGE_UNKNOWN
    age = now - seconds
    ran = active_age(clock, seconds, now)
    if age - ran < SHORTEST_STOP_SECONDS:
        return f"{format_duration(age)} ago"
    shown, ran_shown = format_duration(age), format_duration(ran)
    if shown == ran_shown:  # an hour or more, and the stop is in the part that both leave out
        shown, ran_shown = _to_the_second(age), _to_the_second(ran)
    return f"{shown} ago; the ship ran {ran_shown} of that"


def add_ages(
    items: list[dict[str, Any]], made_at: Iterable[object], now: float, clock: VesselClock | None = None,
) -> None:
    """Write each item's age into it. ``made_at`` holds the items' own times, in the same order."""
    for item, made in zip(items, made_at, strict=True):
        item[AGE_KEY] = item_age(made, now, clock)


def age_mark(item: Mapping[str, Any]) -> str:
    """What a renderer prints for an item's age: `` [4m 12s ago]``, or nothing when the item carries none."""
    age = item.get(AGE_KEY)
    return f" [{age}]" if age else ""


@dataclass(frozen=True, slots=True)
class SourceReading:
    """AD-1453 (#2316): one reading of one source, for one agent's think.

    ``read_at`` is wall-clock time, taken before the gather read its first source. ``read_up_to`` is when the newest
    reading without an error was taken: this one or, when this one ``failed``, the last one that an answered think of
    this agent had; None when there is none since the ship started. It says when the source was read. It does not say
    that the agent was shown all that was in it.
    """

    read_at: float
    failed: bool
    read_up_to: float | None
    label: str | None = None  # AD-1459: of the items that the gather took (``items_label``); None if failed or no ids


class SourceReadings:
    """AD-1453: for each agent and source, when the last reading was taken that an answered think had.

    Kept in memory for one run of the ship, so no stop of the ship lies between two of its times.
    """

    def __init__(self) -> None:
        self._had: dict[tuple[str, ContextSource], float] = {}

    def note(
        self, context: dict[str, Any], agent_id: str, source: ContextSource, read_at: float, *, failed: bool,
        ids: Iterable[object] | None = None,
    ) -> None:
        """Put one reading into the context and, when it failed, how old the agent's last one is.

        AD-1459: ``ids`` are those of the items that the gather took of the source, or None while receipts are off.
        Without ids there is no label. A reading that failed has none either, whatever ``ids`` holds.
        """
        up_to = self._had.get((agent_id, source)) if failed else read_at
        label = None if failed or ids is None else items_label(ids)
        context.setdefault(READINGS_KEY, {})[source] = SourceReading(read_at, failed, up_to, label)
        if failed:
            last = NO_READING if up_to is None else item_age(up_to, read_at)
            if up_to is not None and up_to > read_at:  # one clock made both, so it was set back; no slack here
                last = AGE_UNKNOWN
            context.setdefault(NOT_READ_KEY, {})[source] = last

    def keep(self, agent_id: str, readings: Mapping[ContextSource, SourceReading]) -> None:
        """An answered think had ``readings``: remember when each of them was taken that did not fail."""
        for source, reading in readings.items():
            if not reading.failed:
                self._had[agent_id, source] = reading.read_at


def not_read_lines(context_parts: Mapping[str, Any], source: ContextSource) -> list[str]:
    """The line a renderer prints under the heading of ``source``: one when its read failed, else none.

    AD-1453: it also says how old the agent's last reading of that source is.
    """
    not_read = context_parts.get(NOT_READ_KEY, {})
    if source not in not_read:
        return []
    return [f"  {NOT_READ_LINES[source]} [Your last reading here without an error: {not_read[source]}.]"]
