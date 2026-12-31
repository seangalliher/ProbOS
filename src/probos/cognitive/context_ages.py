"""AD-1444 (#2316): the age of each item in an agent's review context, and a line for a source that could not be read.

``ProactiveCognitiveLoop._gather_context`` puts Ward Room items, bridge alerts and system events into the context, and
two renderers of ``CognitiveAgent`` print them: the chain's situation blocks and the single-call review prompt. The loop
writes each age once, with ``add_ages``, and both renderers print what ``age_mark`` makes of it. An item without an age
and a context without a failed source are printed as they were before.

An age is wall-clock time as of the gather: how long ago the item was made, a stasis included. Neither an age nor the
line for a failed source says anything about how much of a source the agent has seen (#2312).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, Final, Literal

from probos.utils import format_duration

ContextSource = Literal["ward_room", "alerts", "events"]

#: The key of an item's age; a recalled memory in the same context uses it too.
AGE_KEY: Final = "age"
#: The context key that lists the sources whose read failed.
NOT_READ_KEY: Final = "sources_not_read"
#: What an item says when its own time cannot be used.
AGE_UNKNOWN: Final = "age unknown"
#: How far past now an item's time may be and still count as now.
CLOCK_SLACK_SECONDS: Final = 1.0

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
    seconds = float(value)
    return seconds if math.isfinite(seconds) and seconds > 0 else None


def item_age(made_at: object, now: float) -> str:
    """How long before ``now`` an item was made, such as ``4m 12s ago``; ``AGE_UNKNOWN`` when that cannot be said."""
    seconds = _wall_seconds(made_at)
    if seconds is None or seconds - now > CLOCK_SLACK_SECONDS:
        return AGE_UNKNOWN
    return f"{format_duration(now - seconds)} ago"


def add_ages(items: list[dict[str, Any]], made_at: Iterable[object], now: float) -> None:
    """Write each item's age into it. ``made_at`` holds the items' own times, in the same order."""
    for item, made in zip(items, made_at, strict=True):
        item[AGE_KEY] = item_age(made, now)


def age_mark(item: Mapping[str, Any]) -> str:
    """What a renderer prints for an item's age: `` [4m 12s ago]``, or nothing when the item carries none."""
    age = item.get(AGE_KEY)
    return f" [{age}]" if age else ""


def note_not_read(context: dict[str, Any], source: ContextSource) -> None:
    """Record in the context that the read of ``source`` failed."""
    context.setdefault(NOT_READ_KEY, []).append(source)


def not_read_lines(context_parts: Mapping[str, Any], source: ContextSource) -> list[str]:
    """The line a renderer prints under the heading of ``source``: one when its read failed, else none."""
    return [f"  {NOT_READ_LINES[source]}"] if source in context_parts.get(NOT_READ_KEY, ()) else []
