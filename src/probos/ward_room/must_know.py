"""AD-1442 (#2336): which Ward Room threads everyone aboard must know, decided by code and never by a model.

The Captain's list is ``ward_room.must_know_kinds``. An item is a thread, and a post has the kinds of its thread. This
module reads no store and no setting: the caller hands it the thread's own columns and the list.

Each rule states what the poster of that kind writes. ``author_id == "captain"`` alone does not mean the Captain: code
posts bridge alerts, promotion notices, teaching messages and game challenges under it. The author is what the post
says it is; the Ward Room does not verify it (#2322).
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from probos.config_models.crew import MustKnowKind

#: The ship-wide channel, by name: its type, ``ship``, is shared with three other channels.
ALL_HANDS_CHANNEL = "All Hands"

_CAPTAIN_ID = "captain"
_SYSTEM_ID = "system"
_SHIP_CALLSIGN = "Ship's Computer"
#: As the Ward Room screen writes it. Code that posts for the Captain writes "captain", so letter case counts.
_CAPTAIN_CALLSIGN = "Captain"
_DM_CHANNEL_TYPE = "dm"
_ANNOUNCE_MODE = "announce"
#: The tags of ``WardRoomRouter.post_bridge_alert``. ``[INFO]`` does not notify the Captain and is not one of them.
_ALERT_TAGS = ("[ALERT] ", "[ADVISORY] ")
#: The start of AD-442's announcement of one member, and BF-102's thread for those who joined at a start.
_ONE_WELCOME = "Welcome Aboard \u2014 "
_START_WELCOME = "New Crew Aboard"


@dataclass(frozen=True)
class MustKnowItem:
    """The columns of one Ward Room thread, with its channel's name and type, that the rules read."""

    author_id: str
    author_callsign: str
    title: str
    thread_mode: str
    channel_name: str
    channel_type: str


def must_know_kinds_of(item: MustKnowItem) -> frozenset[MustKnowKind]:
    """Every kind that ``item`` is, listed or not; empty for a thread that is none.

    A thread can be several: an alert is as a rule in All Hands too. ``departure`` and ``major_decision`` are never
    returned, because no record says that a thread is one.
    """
    kinds: set[MustKnowKind] = set()
    if item.channel_name == ALL_HANDS_CHANNEL:
        kinds.add("all_hands")
    if _is_alert(item):
        kinds.add("alert")
    if _is_captain_announcement(item):
        kinds.add("captain_announcement")
    if _is_arrival(item):
        kinds.add("arrival")
    return frozenset(kinds)


def is_whole_ship(item: MustKnowItem, listed: Collection[MustKnowKind]) -> bool:
    """Whether everyone aboard must know ``item``: one of its kinds is in ``listed``, the Captain's list."""
    return not must_know_kinds_of(item).isdisjoint(listed)


def _is_alert(item: MustKnowItem) -> bool:
    """A bridge alert of severity ALERT or ADVISORY."""
    return (
        item.author_id == _CAPTAIN_ID
        and item.author_callsign == _SHIP_CALLSIGN
        and item.title.startswith(_ALERT_TAGS)
    )


def _is_captain_announcement(item: MustKnowItem) -> bool:
    """A thread the Captain opened for everyone: in All Hands, or marked ``announce`` outside a direct message."""
    return (
        item.author_id == _CAPTAIN_ID
        and item.author_callsign == _CAPTAIN_CALLSIGN
        and item.channel_type != _DM_CHANNEL_TYPE
        and (item.channel_name == ALL_HANDS_CHANNEL or item.thread_mode == _ANNOUNCE_MODE)
    )


def _is_arrival(item: MustKnowItem) -> bool:
    """The ship's word that a member joined: alone, or with others at a start."""
    return item.author_id == _SYSTEM_ID and (
        item.title.startswith(_ONE_WELCOME) or item.title == _START_WELCOME
    )
