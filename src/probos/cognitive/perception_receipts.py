"""AD-1454 (#2325): a receipt of what a crew member's proactive think was given, in the journal's ward_room_reads table.

``ProactiveCognitiveLoop._think_for_agent`` hands over what its gather noted of each source (``SourceReading``, AD-1453)
once the think has ended. ``record`` writes one row for each source: when it was read and up to when, whether the read
failed, how many items were shown, how many were left out, and whether the list was full. The rows of the Ward Room's
channels come from the counter (``WardRoomReadShadow``, AD-1438), which ``record`` gives the columns that they share.

A receipt holds ids (of the agent, a channel, the cycle), times, counts, flags and labels, and no title, text or author,
so that an erase has nothing to take from it.
It does not say that the agent was shown all that was in a source: what stands behind a full list is not counted, and
``at_limit`` says that the list was full. It changes no prompt.

AD-1457: each other think (the answer to a Ward Room notice, a direct message, a game's move) has a row for what came with
it, which ``record_turn`` writes where the agent's cycle ends. Its source is the ``thread`` or the ``history``, or
``request`` when nothing came.

AD-1459: a receipt has one more row for each source that the agent added itself and that gave something: ``memories``,
``lookups``, ``own``, ``orders`` and ``notices`` (``added_sources``). They say how many and not which. ``label`` is equal
for two receipts that were shown the same items of a source (``items_label``), so the labels of a receipt, source by
source, are the fingerprint of the view.

Such a think has its receipt if the runtime still has the writer when it ends: ``ProbOSRuntime.start`` sets the writer
before the first agent is made, and ``shutdown`` takes it away, waits up to ``DRAIN_SECONDS`` for the writes that are
under way (``drain``) and then stops the journal. The cause of the think is a row of its own, written before and without
regard to the writer: a missing receipt says nothing about it.

A write that fails is a write that was not confirmed. It is logged and the think goes on. Its rows may be there all the
same: the writers of the journal share one connection and none of them rolls back, so the commit of another writer can
keep what this one could not commit.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Iterable, Mapping
from typing import TYPE_CHECKING, Any, Final, Protocol

from probos.cognitive.added_sources import AddedSources
from probos.cognitive.context_ages import ContextSource, SourceReading
from probos.cognitive.view_note import ViewNote, items_label
from probos.cognitive.ward_room_read_shadow import READ_FAILED, READ_THOUGHT, read_row
from probos.execution.workspace_results import await_result_task

if TYPE_CHECKING:
    from probos.cognitive.cycle_cause import CycleCause
    from probos.types import IntentResult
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
        "label": reading.label if answered else None,
    }


#: AD-1457: the longest that ``drain`` waits for the receipts that are being written, in seconds. It limits that one wait
#: and not the stop of the ship.
DRAIN_SECONDS: Final = 5.0


def _turn_values(cause: CycleCause, params: object, *, answered: bool) -> dict[str, Any]:
    """AD-1457: the columns of the row for what came with a think outside the proactive loop.

    ``left_out`` and ``at_limit`` are the sender's word (``ViewNote``). Without a note, or with one that does not fit the
    list that came, nothing is known of what was left out: 0 and None.
    """
    note = ViewNote.from_params(params)
    history = params.get("session_history") if type(params) is dict else None
    source, shown = "request", 1
    if cause.intent == "ward_room_notification" and note is not None:
        source, shown = "thread", note.shown
    elif cause.intent == "direct_message" and type(history) is list and history:
        source, shown = "history", len(history)
        if note is not None and note.shown != shown:  # the list was changed after the note was written
            note = None
    else:
        note = None
    behind = note.left_out if note is not None else 0
    return {
        "source": source,
        "read_up_to": note.read_at if note is not None else cause.intent_created_at or None,
        "items": shown + behind,
        "shown": shown if answered else 0,
        "left_out": behind if answered else 0,
        "at_limit": None if note is None or note.at_limit is None else int(note.at_limit),
        "label": note.label if note is not None and answered else None,
    }


def _added_values(added: AddedSources | None, *, answered: bool) -> list[dict[str, Any]]:
    """AD-1459: the columns of one row for each source that the agent added itself and that gave something."""
    if added is None:
        return []
    return [
        {"source": source, "read_up_to": added.began_at, "items": count, "shown": count if answered else 0}
        for source, count in added.counts.items() if count
    ]


class ReceiptJournal(Protocol):
    """What the writer needs of the cognitive journal."""

    async def record_perception_receipts(self, rows: list[dict[str, Any]]) -> int:
        """Append the rows; returns how many were confirmed."""
        ...


class PerceptionReceipts:
    """Writes the receipt of each think: ``record`` for the proactive loop, ``record_turn`` for every other cycle."""

    def __init__(self, *, journal: ReceiptJournal, clock: Callable[[], float] = time.time) -> None:
        self._journal = journal
        self._clock = clock
        self._failed = False
        self._writes: set[asyncio.Task[None]] = set()  # AD-1457: the turns' receipts that are being written, for ``drain``

    async def record(
        self,
        agent_id: str,
        *,
        readings: Mapping[ContextSource, SourceReading],
        context_parts: Mapping[str, Any],
        read: ReadUpTo | None,
        outcome: str,
        cycle_id: str,
        added: AddedSources | None = None,
    ) -> dict[str, Any]:
        """Write one row for each of ``readings`` (at least one) and, in the same statement, for each source in ``added``
        (AD-1459); returns the columns that the think's rows share.

        ``outcome`` is READ_THOUGHT or READ_FAILED of the counter; a think without an answer was shown nothing. An
        ``Exception`` of the write is contained: the first is logged at WARNING and later ones at DEBUG.
        """
        shared: dict[str, Any] = {"cycle_id": cycle_id, "read_at": next(iter(readings.values())).read_at}
        try:
            now = self._clock()
            answered = outcome == READ_THOUGHT
            values = [
                _source_values(source, reading, context_parts, read, answered=answered)
                for source, reading in readings.items()
            ]
            values += _added_values(added, answered=answered)
            rows = [read_row(now, agent_id, "", outcome, **shared, **columns) for columns in values]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not confirm the rows")
        except Exception:
            self._warn(agent_id)
        return shared

    async def record_turn(
        self,
        agent_id: str,
        *,
        cause: CycleCause,
        params: object,
        cycle_id: str,
        started_at: float,
        result: IntentResult | None,
        added: AddedSources | None = None,
    ) -> None:
        """AD-1457 (#2325): write the receipt of a cycle that ended: what came with it and what it ``added`` (AD-1459).
        A proactive think is left to ``record``.

        ``result`` is None when the cycle raised or was cancelled. An ``Exception`` of the write is contained, as in
        ``record``. A cancellation that lands here goes on only after the write is done.
        """
        if cause.intent == "proactive_think":
            return
        answered = result is not None and bool(result.success and result.result)
        write = self._write_turn(agent_id, cause, params, cycle_id, started_at, answered, added)
        task = asyncio.create_task(write, name="ad1457-turn-receipt")
        self._writes.add(task)
        task.add_done_callback(self._writes.discard)
        await await_result_task(task)

    async def drain(self) -> None:
        """AD-1457: wait for the turns' receipts that are being written, at most ``DRAIN_SECONDS``.

        ``shutdown`` calls it once the runtime no longer has the writer and before the journal stops. No turn adds a write
        then: a cycle looks the writer up and calls ``record_turn``, which adds the task, without an await in between. A
        write that takes longer is not cancelled: it may still be kept, or may fail when the journal stops, and is then
        logged as any other. This limits the one wait here; the stop of the journal waits for its SQL without a limit.
        """
        if self._writes:
            await asyncio.wait(self._writes, timeout=DRAIN_SECONDS)

    async def _write_turn(
        self, agent_id: str, cause: CycleCause, params: object, cycle_id: str, started_at: float, answered: bool,
        added: AddedSources | None,
    ) -> None:
        try:
            now, outcome = self._clock(), READ_THOUGHT if answered else READ_FAILED
            rows = [
                read_row(now, agent_id, "", outcome, cycle_id=cycle_id, read_at=started_at, **columns)
                for columns in (
                    _turn_values(cause, params, answered=answered),
                    *_added_values(added, answered=answered),
                )
            ]
            if await self._journal.record_perception_receipts(rows) != len(rows):
                raise RuntimeError("the journal did not confirm the rows of this turn")
        except Exception:
            self._warn(agent_id)

    def _warn(self, agent_id: str) -> None:
        """Log the exception that is handled now: the first at WARNING, later ones at DEBUG."""
        log = logger.debug if self._failed else logger.warning
        self._failed = True
        log("AD-1454: the perception receipt of %s was not confirmed; the think goes on", agent_id, exc_info=True)


def perception_receipts_of(runtime: object) -> PerceptionReceipts | None:
    """AD-1457: the runtime's writer, or None while receipts are off (a stand-in of another type is none)."""
    found = getattr(runtime, "perception_receipts", None)
    return found if isinstance(found, PerceptionReceipts) else None


def history_note(
    runtime: object, *, shown: int, left_out: int, at_limit: bool | None = None, ids: Iterable[object] | None = None,
) -> dict[str, Any]:
    """AD-1457: the parameter that says how a history was cut just now, or nothing while receipts are off.

    AD-1459: ``ids`` are those of the entries that are shown, or None when the sender has none.
    """
    if perception_receipts_of(runtime) is None:
        return {}
    label = None if ids is None else items_label(ids)
    return ViewNote(shown=shown, left_out=left_out, read_at=time.time(), at_limit=at_limit, label=label).as_param()
