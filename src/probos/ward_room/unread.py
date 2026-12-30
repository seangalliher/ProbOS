"""AD-1438 (#2311): which items of a channel still wait for an agent."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from typing import Any, Final, Protocol

#: The most items ``WardRoomService.list_items_between`` lists for one channel: the newest of its window.
MAX_WINDOW_ITEMS: Final = 500


class ResponseLog(Protocol):
    """What the Ward Room router remembers of the threads an agent answered (BF-198; it forgets after 600 s)."""

    def has_agent_responded(self, agent_id: str, thread_id: str) -> bool: ...


def awaiting_items(
    items: Iterable[dict[str, Any]], *, agent_id: str, own: Collection[str], router: ResponseLog | None,
) -> list[dict[str, Any]]:
    """The items of ``WardRoomService.list_items_between`` the agent has neither written nor answered, in their order.

    ``own`` holds the names the agent posts under (BF-032). An item is answered when the agent posted in its thread
    after it, or when ``router`` remembers a response of the agent in that thread.
    """
    waiting: list[dict[str, Any]] = []
    for item in items:
        if item["deleted"] or item["answered"]:
            continue
        if item["author_id"] in own or item["author"] in own:
            continue
        if router is not None and router.has_agent_responded(agent_id, item["thread_id"]):
            continue
        waiting.append(item)
    return waiting


#: BF-1174 (#2312): the line under an ``inform`` notice in an agent's context.
NO_REPLY_NEEDED = "[notice: no reply needed]"


def left_out_notice(count: int, channel_name: str, oldest_age: str, *, in_part: bool = False) -> str:
    """BF-1174 (#2312): what an agent is told of the unread posts its context does not show.

    ``in_part``: the list was full (``MAX_WINDOW_ITEMS``), so ``count`` is a lower bound and ``oldest_age`` is the age of
    the oldest item in the list.
    """
    noun = "post is" if count == 1 else "posts are"
    if in_part:
        return (
            f"[not shown: at least {count:,} more unread {noun} in {channel_name}; only the newest {MAX_WINDOW_ITEMS:,} "
            f"items were counted, back to {oldest_age} ago.]"
        )
    return f"[not shown: {count:,} more unread {noun} in {channel_name}; the oldest was made {oldest_age} ago.]"


@dataclass(frozen=True)
class ReadUpTo:
    """BF-1174 (#2312): what one gather read. The think saves ``positions``; the rest is for the counter (AD-1438), which
    lists the channels again after the think, when the Ward Room and the router may have changed.

    ``positions``: channel id -> the newest item's time. ``left_out``: the posts the agent was told it was not shown.
    ``not_waiting``: the listed items that were the agent's own, answered or deleted. ``floors``: channel id -> the
    oldest item's time and id, only where the list was full; the agent was told that nothing older was counted.
    """

    positions: dict[str, float] = field(default_factory=dict)
    left_out: frozenset[str] = frozenset()
    not_waiting: frozenset[str] = frozenset()
    floors: dict[str, tuple[float, str]] = field(default_factory=dict)
