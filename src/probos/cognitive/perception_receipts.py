"""AD-1454 (#2325): a receipt of what a crew member's proactive think was given, in the journal's ward_room_reads table.

``ProactiveCognitiveLoop._think_for_agent`` hands over what its gather noted of each source (``SourceReading``, AD-1453)
once the think has ended. ``record`` writes one row for each source: when it was read and up to when, whether the read
failed, how many items were shown, how many were left out, and whether the list was full. The rows of the Ward Room's
channels come from the counter (``WardRoomReadShadow``, AD-1438), which ``record`` gives the columns that they share.

A receipt holds ids, times, counts and flags, and no title, text or author, so that an erase has nothing to take from it.
It does not say that the agent was shown all that was in a source: what stands behind a full list is not counted, and
``at_limit`` says that the list was full. It changes no prompt.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, Final, Protocol

from probos.cognitive.context_ages import ContextSource, SourceReading
from probos.cognitive.ward_room_read_shadow import READ_THOUGHT, read_row

if TYPE_CHECKING:
    from probos.ward_room.unread import ReadUpTo

logger = logging.getLogger(__name__)

#: The context key under which the gather puts the items of a source.
ITEM_KEYS: Final[Mapping[ContextSource, str]] = {
    "ward_room": "ward_room_activity", "alerts": "recent_alerts", "events": "recent_events",
}
#: The most items the gather takes of a source with one list. The Ward Room has a limit for each channel.
LIST_LIMITS: Final[Mapping[ContextSource, int]] = {"alerts": 5, "events": 10}


def _source_values(
    source: ContextSource, reading: SourceReading, context_parts: Mapping[str, Any], read: ReadUpTo | None, *,
    answered: bool,
) -> dict[str, Any]:
    """The columns of one source's row. ``read`` is what was read from the saved positions (BF-1174), or None.

    ``at_limit`` is None where this row cannot say whether the list was full: after a failed read, and for the Ward Room
    without saved positions, where the rows of its channels say what was missed.
    """
    gathered = len(context_parts.get(ITEM_KEYS[source], ()))
    waiting = len(read.left_out) if source == "ward_room" and read is not None else 0
    at_limit: int | None
    if reading.failed:
        at_limit = None
    elif source == "ward_room":
        at_limit = None if read is None else int(bool(read.floors))
    else:
        at_limit = int(gathered >= LIST_LIMITS[source])
    return {
        "source": source,
        "read_up_to": reading.read_up_to,
        "read_failed": int(reading.failed),
        "items": gathered + waiting,
        "shown": gathered if answered else 0,
        "left_out": waiting if answered else 0,
        "at_limit": at_limit,
    }


class ReceiptJournal(Protocol):
    """What the writer needs of the cognitive journal."""

    async def record_perception_receipts(self, rows: list[dict[str, Any]]) -> int:
        """Append the rows; returns how many were kept."""
        ...


class PerceptionReceipts:
    """Writes the receipt of each proactive think."""

    def __init__(self, *, journal: ReceiptJournal, clock: Callable[[], float] = time.time) -> None:
        self._journal = journal
        self._clock = clock
        self._failed = False

    async def record(
        self,
        agent_id: str,
        *,
        readings: Mapping[ContextSource, SourceReading],
        context_parts: Mapping[str, Any],
        read: ReadUpTo | None,
        outcome: str,
        cycle_id: str,
    ) -> dict[str, Any]:
        """Write one row for each of ``readings`` (at least one); returns the columns that the think's rows share.

        ``outcome`` is READ_THOUGHT or READ_FAILED of the counter; a think without an answer was shown nothing. An
        ``Exception`` of the write is contained: the first is logged at WARNING and later ones at DEBUG.
        """
        shared: dict[str, Any] = {"cycle_id": cycle_id, "read_at": next(iter(readings.values())).read_at}
        try:
            now = self._clock()
            answered = outcome == READ_THOUGHT
            rows = [
                read_row(
                    now, agent_id, "", outcome, **shared,
                    **_source_values(source, reading, context_parts, read, answered=answered),
                )
                for source, reading in readings.items()
            ]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not keep the rows")
        except Exception:
            log = logger.debug if self._failed else logger.warning
            self._failed = True
            log("AD-1454: the perception receipt of %s was not written; the think goes on", agent_id, exc_info=True)
        return shared
