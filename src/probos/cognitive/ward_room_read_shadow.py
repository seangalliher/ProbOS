"""AD-1438 (#2311): how many Ward Room posts an agent's read marker passed without the agent being shown them.

``ProactiveCognitiveLoop._think_for_agent`` takes the agent's saved positions with ``positions`` before it gathers its
context and hands them to ``settle`` when the think has ended or was skipped. ``settle`` reads the positions again,
lists the items each marker passed, and writes one journal row per channel with something to say (``ward_room_reads``).
The Ward Room router tells it which posts it pushed to whom (``note_pushed``).

A post missed once and shown or pushed later is taken back by a row of its own, which carries the time of the row that
recorded the miss. A report over a window of time thus holds both or neither.

It changes no marker and no prompt. ``positions`` and ``settle`` contain every ``Exception``: the first is logged at
WARNING and later ones at DEBUG. What it remembers is in this process and bounded, and it follows the journal: a miss is
remembered, and a correction forgotten, only once the journal has kept the row.
"""

from __future__ import annotations

import logging
import time
from collections import Counter, OrderedDict
from collections.abc import Callable, Collection, Iterable, Mapping
from typing import TYPE_CHECKING, Any, Final

from probos.ward_room.unread import MAX_WINDOW_ITEMS, ResponseLog, awaiting_items

if TYPE_CHECKING:
    from probos.cognitive.journal import CognitiveJournal
    from probos.ward_room import WardRoomService

logger = logging.getLogger(__name__)

#: How a think ended: with an answer ([NO_RESPONSE] is one), before the loop asked the agent, or without an answer (a
#: think that the agent shed, AD-672, is one of these).
READ_THOUGHT: Final = "thought"
READ_SKIPPED: Final = "skipped"
READ_FAILED: Final = "failed"
#: The outcome of a row that takes misses back. Its time is that of the row that recorded them; its other counts are 0.
READ_RECOVERY: Final = "recovery"
#: Pushes, misses and corrections not yet written, kept in memory; past this the oldest of each is forgotten.
MAX_REMEMBERED: Final = 50_000
#: Corrected posts written with one think, so that its INSERT stays small after a time when the journal kept nothing.
MAX_CORRECTIONS: Final = 64

_COUNTS: Final = ("items", "shown", "left_out", "pushed", "missed", "recovered")


def read_row(at: float, agent_id: str, channel_id: str, outcome: str, **values: Any) -> dict[str, Any]:
    """One row for ``CognitiveJournal.record_ward_room_reads``; a count that is not given is 0.

    AD-1454: ``values`` can also hold columns of a perception receipt.
    """
    ids = {"at": at, "agent_id": agent_id, "channel_id": channel_id, "outcome": outcome}
    return {**ids, **dict.fromkeys(_COUNTS, 0), **values}


class WardRoomReadShadow:
    """Counts, per agent and channel, what the read marker passed and what became of it."""

    def __init__(
        self, *, journal: CognitiveJournal, ward_room: WardRoomService, clock: Callable[[], float] = time.time,
    ) -> None:
        self._journal = journal
        self._ward_room = ward_room
        self._clock = clock
        # Each key is (agent, post). A miss is (channel, the time of the row that recorded it).
        self._pushed: OrderedDict[tuple[str, str], None] = OrderedDict()
        self._missed: OrderedDict[tuple[str, str], tuple[str, float]] = OrderedDict()
        self._recovered: OrderedDict[tuple[str, str], tuple[str, float]] = OrderedDict()  # taken back, not yet written
        self._failed = False

    def note_pushed(self, agent_id: str, post_ids: Iterable[str]) -> None:
        """The router's notice to ``agent_id`` was admitted and carried these posts."""
        for post_id in post_ids:
            if not post_id:
                continue
            key = (agent_id, post_id)
            self._recover(key)
            self._remember(self._pushed, key, None)

    async def positions(self, agent_id: str) -> dict[str, float] | None:
        """The agent's saved positions, or None when they could not be read (that think is then not counted)."""
        try:
            return await self._ward_room.get_last_seen(agent_id)
        except Exception:
            self._warn("the read positions of %s could not be taken", agent_id)
            return None

    async def settle(
        self,
        agent_id: str,
        before: dict[str, float],
        *,
        outcome: str,
        own: Callable[[], Collection[str]],
        shown: Collection[str],
        router: ResponseLog | None,
        left_out: Collection[str] = frozenset(),
        not_waiting: Collection[str] = frozenset(),
        floors: Mapping[str, tuple[float, str]] | None = None,
        receipt: Mapping[str, Any] | None = None,
    ) -> None:
        """Count what each marker passed since ``before``, and write the corrections that wait, of any agent.

        ``own`` gives the names the agent posts under. It is called in here, so that a lookup that raises costs the
        count and not the think. ``left_out`` holds the posts the agent was told it was not shown (BF-1174, #2312).

        The windows are listed here again, after the think, and by then retention may have deleted posts and the router
        forgotten answers. So BF-1174 also hands over what its own list held: ``not_waiting``, the posts that did not
        wait for the agent then, and ``floors``, channel id -> the time and id of the oldest item of a full list; the
        agent was told that nothing older was counted. Neither kind is counted. Any other post still is.

        ``receipt`` (AD-1454, #2325) holds the columns that the rows of this think's perception receipt share. Each row
        then also says where the marker stands now, and whether the list was full, here or in the gather (``floors``), so
        that older items were not counted. None, and a correction, leave those columns at their defaults.
        """
        try:
            for post_id in shown:
                self._recover((agent_id, post_id))
            names = own()
            now = self._clock()
            after = await self._ward_room.get_last_seen(agent_id)
            rows: list[dict[str, Any]] = []
            missed: dict[tuple[str, str], tuple[str, float]] = {}
            for channel_id, old in before.items():
                new = after.get(channel_id, old)
                if new <= old:
                    continue
                items = await self._ward_room.list_items_between(agent_id, channel_id, old, new)
                floor = (floors or {}).get(channel_id)
                waiting = [
                    item for item in awaiting_items(items, agent_id=agent_id, own=names, router=router)
                    if item["post_id"] not in not_waiting
                    and (floor is None or (item["created_at"], item["post_id"]) >= floor)
                ]
                if not waiting:
                    continue
                counts, unseen = self._tally(agent_id, waiting, shown, left_out)
                place = {} if receipt is None else {
                    **receipt, "read_up_to": new,
                    "at_limit": int(floor is not None or len(items) >= MAX_WINDOW_ITEMS),
                }
                rows.append(read_row(now, agent_id, channel_id, outcome, **counts, **place))
                missed.update({(agent_id, post_id): (channel_id, now) for post_id in unseen})
            await self._write(rows)
            for post, miss in missed.items():
                self._remember(self._missed, post, miss)
                if post in self._pushed:  # its notice went out while the rows were written
                    self._recover(post)
        except Exception:
            self._warn("the read counts of %s could not be settled", agent_id)

    async def _write(self, rows: list[dict[str, Any]]) -> None:
        """Write ``rows`` and the oldest corrections that wait, in one call. Raises unless the journal says that it kept
        every row; the corrections then wait again. After a cancellation they do not, because the rows may be there."""
        taken = [self._recovered.popitem(last=False) for _ in range(min(len(self._recovered), MAX_CORRECTIONS))]
        sums = Counter((agent_id, channel_id, at) for (agent_id, _post_id), (channel_id, at) in taken)
        rows = rows + [
            read_row(at, agent_id, channel_id, READ_RECOVERY, recovered=count)
            for (agent_id, channel_id, at), count in sums.items()
        ]
        if not rows:
            return
        try:
            if await self._journal.record_ward_room_reads(rows) != len(rows):
                raise RuntimeError("the journal did not confirm the rows")
        except Exception:
            for held in taken:
                self._remember(self._recovered, *held)
            raise

    def _tally(
        self, agent_id: str, waiting: list[dict[str, Any]], shown: Collection[str], left_out: Collection[str],
    ) -> tuple[dict[str, int], list[str]]:
        """The counts of one channel's waiting items, and the ids of the missed ones."""
        counts = {"items": len(waiting), "shown": 0, "left_out": 0, "pushed": 0, "missed": 0}
        unseen: list[str] = []
        for item in waiting:
            post_id = item["post_id"]
            if post_id in shown:
                counts["shown"] += 1
            elif post_id in left_out:
                counts["left_out"] += 1
            elif (agent_id, post_id) in self._pushed:
                counts["pushed"] += 1
            else:
                counts["missed"] += 1
                unseen.append(post_id)
        return counts, unseen

    def _recover(self, key: tuple[str, str]) -> None:
        miss = self._missed.pop(key, None)
        if miss is not None:
            self._remember(self._recovered, key, miss)

    @staticmethod
    def _remember(memory: OrderedDict[tuple[str, str], Any], key: tuple[str, str], value: Any) -> None:
        memory[key] = value
        if len(memory) > MAX_REMEMBERED:
            memory.popitem(last=False)

    def _warn(self, message: str, agent_id: str) -> None:
        log = logger.debug if self._failed else logger.warning
        self._failed = True
        log("AD-1438: " + message + "; the think goes on uncounted", agent_id, exc_info=True)
