"""AD-1393 S1b (#1973): which cognitive cycle made each Ward Room post and thread, kept in the cognitive journal.

The Ward Room's two writers (``MessageStore.create_post``, ``ThreadManager.create_thread``) put the id bound where a post
or thread is made on its created event as ``cycle_id`` (``cycle_trace.current_cycle_id()``: a cognitive cycle's, a
finished cycle's bound again by ``cycle_scope``, an HXI entry id, or "" outside all of them). This module holds two parts:

* ``cycle_post_row`` maps such an event to a ``CyclePost``, or None for any other event. It checks each value it
  reads from the event by exact type (a subclass or a mock of one is not one) and calls ``now()`` (the clock) when
  the event's time is missing or unusable. It does not check the dicts' keys: ``dict.get`` may run a stored key's
  ``__eq__`` (a str subclass equal in value to a name it looks up, for one), which may raise or do I/O; the
  listener's ``try`` contains an Exception from it, not work it has already done.
* ``cycle_post_listener`` returns the runtime event listener that writes the row through
  ``CognitiveJournal.record_cycle_post``. It raises no Exception; a cancellation goes on.

The row holds the id it was given, never a guess; "" is untagged. A routing task can inherit a poster's context, so a
system notice may carry that poster's id under another author: AD-1393 S2 counts a post as a cycle's only when its
``author_id`` is the cycle's agent. Measurement only: this module's code changes no post, thread or notification.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Final

from probos.cognitive.cycle_cause import MAX_ID_CHARS
from probos.cognitive.journal import CognitiveJournal
from probos.events import EventType

logger = logging.getLogger(__name__)

KIND_POST: Final = "post"
KIND_THREAD: Final = "thread"
#: The events a row is made from; the Ward Room emits them after its commit.
CYCLE_POST_EVENT_TYPES: Final = (EventType.WARD_ROOM_POST_CREATED.value, EventType.WARD_ROOM_THREAD_CREATED.value)


@dataclass(frozen=True)
class CyclePost:
    """One Ward Room post or thread and the id bound where it was made ("" = untagged)."""

    post_id: str
    kind: str
    cycle_id: str = ""
    thread_id: str = ""
    parent_id: str = ""
    author_id: str = ""
    created_at: float = 0.0


def _text(value: object) -> str:
    return value[:MAX_ID_CHARS] if type(value) is str else ""


def _seconds(value: object) -> float | None:
    """``value`` as seconds when it is exactly an int or a float (a bool is not) and finite; else None. An int too large
    for a float is None too: ``float`` and ``math.isfinite`` raise OverflowError on it."""
    if type(value) is not int and type(value) is not float:
        return None
    try:
        seconds = float(value)
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) else None


def cycle_post_row(event: object, *, now: Callable[[], float] = time.time) -> CyclePost | None:
    """The row of a post-created or thread-created event; None for any other event or one without its id.

    ``event`` is the runtime's event dict (``{"type", "data", "timestamp"}``, the same over NATS and in memory). A post's
    row is keyed by the post id, a thread's by the thread id. ``created_at`` is the event's ``timestamp`` when it is a
    finite int or float that converts (a bool is not), else ``now()``. Ids are cut to ``MAX_ID_CHARS``; a non-str id is
    "". Each value read from the event is checked by exact type (a ``dict`` event and data, a ``str`` type and ids):
    a subclass or a mock of one is not one. The dicts' keys are not checked: ``dict.get`` may run a stored key's
    ``__eq__`` (a str subclass equal in value to a name it looks up, for one), which may raise or do I/O;
    ``cycle_post_listener`` builds the row inside its ``try``, which contains an Exception from it, not work already
    done.
    """
    if type(event) is not dict:
        return None
    data = event.get("data")
    if type(data) is not dict:
        return None
    event_type = event.get("type")
    if type(event_type) is not str:
        return None
    if event_type == EventType.WARD_ROOM_POST_CREATED.value:
        kind, post_id, parent_id = KIND_POST, _text(data.get("post_id")), _text(data.get("parent_id"))
    elif event_type == EventType.WARD_ROOM_THREAD_CREATED.value:
        kind, post_id, parent_id = KIND_THREAD, _text(data.get("thread_id")), ""
    else:
        return None
    if not post_id.strip():
        return None
    seconds = _seconds(event.get("timestamp"))
    created_at = now() if seconds is None else seconds
    return CyclePost(
        post_id=post_id,
        kind=kind,
        cycle_id=_text(data.get("cycle_id")),
        thread_id=_text(data.get("thread_id")),
        parent_id=parent_id,
        author_id=_text(data.get("author_id")),
        created_at=created_at,
    )


def cycle_post_listener(journal: CognitiveJournal) -> Callable[[Any], Awaitable[None]]:
    """The runtime event listener for ``CYCLE_POST_EVENT_TYPES``: one ``cycle_posts`` row per event, through ``journal``.

    A coroutine function, so the runtime's in-memory path runs it as a task it holds (BF-639) and its NATS path awaits
    it. Raises no Exception: the row is built and written inside one ``try``, an event that is not a row is passed over,
    and a failure is logged at DEBUG; AD-1393 S2's recording coverage (rows against the posts and threads made) shows
    any loss. A cancellation goes on; one that lands after the INSERT is queued on aiosqlite's thread may still leave
    the row, which is true of the post (its event follows the Ward Room's commit).
    """

    async def on_ward_room_record(event: Any) -> None:
        post_id = ""
        try:
            row = cycle_post_row(event)
            if row is None:
                return
            post_id = row.post_id
            await journal.record_cycle_post(row)
        except Exception:
            logger.debug("AD-1393 S1b: post %s was not recorded", post_id or "(unread event)", exc_info=True)

    return on_ward_room_record
