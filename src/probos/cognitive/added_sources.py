"""AD-1459 (#2325): how much an agent added itself to what came with its think, for the receipt of that think.

Memories, look-ups, orders, notices of standing interests and what an agent's own ``perceive`` read go into the same
prompt as the posts and the thread, and only the code that adds them knows how many there are. ``AddedSources`` is the
record of one think. It is held in a context variable, because the lifecycle that adds them has no parameter for it. The
proactive loop opens it (``noting_added``) around its gather and the agent's turn, and each other cycle opens its own.
While receipts are off there is no record, and no count is kept.

It holds counts and one time. ``perception_receipts`` makes a row of each count that is not 0.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Final, Literal

AddedSource = Literal["memories", "lookups", "own", "orders", "notices"]

#: What ``CognitiveAgent.perceive`` makes of an intent. Another key comes from the agent's own ``perceive``.
BASE_KEYS: Final = frozenset({
    "intent", "params", "context", "intent_id", "correlation_id", "thread_id", "ttl_seconds", "created_at",
})
#: Where the recall puts what it found in the ship's records or its graph, and in another chat.
LOOKUP_KEYS: Final = ("_oracle_context", "_transcript_grounding")


@dataclass(frozen=True, slots=True)
class AddedSources:
    """What was added to one think. ``began_at`` is a time before the first of these sources was read."""

    began_at: float
    counts: dict[AddedSource, int] = field(default_factory=dict)


_ADDED: ContextVar[AddedSources | None] = ContextVar("probos_added_sources", default=None)


def current_added() -> AddedSources | None:
    """The record of the think that runs here, or None."""
    return _ADDED.get()


@contextmanager
def noting_added(added: AddedSources | None) -> Iterator[None]:
    """Count into ``added`` inside this block; with None, count nothing. The record from before is put back after it."""
    token = _ADDED.set(added)
    try:
        yield
    finally:
        _ADDED.reset(token)


def note_added(source: AddedSource, count: int) -> None:
    """Note how many items ``source`` gave. A think that is asked again notes them again, and the last count stands."""
    added = _ADDED.get()
    if added is not None:
        added.counts[source] = count


def note_perceived(observation: Mapping[str, Any], given_context: object) -> None:
    """Note whether the agent's own ``perceive`` put in a text, a list or a table, or changed the context."""
    if _ADDED.get() is None:
        return
    read = any(
        name not in BASE_KEYS and isinstance(value, (str, list, dict)) and bool(value)
        for name, value in observation.items()
    )
    note_added("own", int(read or observation.get("context") != given_context))


def note_recalled(observation: Mapping[str, Any]) -> None:
    """Note the memories and the look-ups that are handed to the decision."""
    if _ADDED.get() is None:
        return
    note_added("memories", len(observation.get("recent_memories") or ()))
    note_added("lookups", sum(1 for name in LOOKUP_KEYS if observation.get(name)))
