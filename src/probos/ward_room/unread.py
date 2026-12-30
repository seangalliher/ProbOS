"""AD-1438 (#2311): which items of a channel still wait for an agent."""

from __future__ import annotations

from collections.abc import Collection, Iterable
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
