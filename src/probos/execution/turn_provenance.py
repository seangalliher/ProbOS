"""AD-1378 S0 (#1935): which turn is the Captain's own conversation.

``CAPTAIN_CONVERSATION_AGENT`` is a positive marker. It holds the id of the agent the
Captain addressed, and it is set only where the Captain's own words are sent to that
agent, around the ``intent_bus.send(...)`` call alone (``captain_conversation``). A run
that reads the marker equal to its own agent id is a Captain conversation turn; every
other producer -- a timer, a camera, a work item, an external channel, a cascade round,
a retry, a turn resumed from another task -- never sets it and so fails closed.

It holds the agent id, not a bool, so an inline agent-to-agent send made inside a
Captain turn is refused: the receiving agent's id does not match.

It is its own module rather than part of ``command_escalation`` because it is about the
provenance of a turn, not about the escalation of a command.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Final

__all__ = ["CAPTAIN_CONVERSATION_AGENT", "CAPTAIN_UTTERANCE_PARAM", "captain_conversation"]

# The route's note to its own replay: ``agent_chat`` sets it only for a Captain utterance (not a system trigger such as
# the call-open greeting), and only ``_wire_deferred_turns._dispatch`` reads it, to mark a held turn when it is replayed.
# The tool and the offer never read it (they read the ContextVar alone), and planting it anywhere else has no effect:
# only the route feeds the replay queue.
CAPTAIN_UTTERANCE_PARAM: Final[str] = "captain_utterance"

CAPTAIN_CONVERSATION_AGENT: Final[ContextVar[str | None]] = ContextVar(
    "probos_captain_conversation_agent", default=None
)


@contextmanager
def captain_conversation(agent_id: str | None) -> Iterator[None]:
    """Mark the enclosed send as the Captain's words to ``agent_id``; does nothing unless it is a non-empty ``str``."""
    if not isinstance(agent_id, str) or not agent_id:
        yield
        return
    token = CAPTAIN_CONVERSATION_AGENT.set(agent_id)
    try:
        yield
    finally:
        CAPTAIN_CONVERSATION_AGENT.reset(token)
