"""AD-1383 (#1949): at most one instance holds the right to act as one crew identity.

THE INVARIANT. At any time at most one instance holds the right to act as a given sovereign identity (one agent DID).
Several bodies that one ship runs for one crew member are one instance writing to one self (AD-1342). Two ships, or a
ship and a restored copy of it, are two instances.

ACTING is what others would take as that person's own: a turn (a reply, a post, a duty or proactive cycle, a
consultation, a tool call, work it claims or delegates) with everything the turn writes (posts, memories, evidence for
trust), and an attestation by the ship's key that names that person.

WHAT IS ENFORCED (slice 1: the origin of a transfer):

1. The departure is one row of ``identity_departures`` in identity.db, written in the transaction that writes the
   outgoing transfer certificate (``AgentIdentityRegistry.issue_transfer_certificate``). No certificate leaves the ship
   without it, and a crash leaves both or neither.
2. A departed identity gets no second certificate, refused before the ship's key signs, and no post
   (``reassign_slot``). An identity born on this ship is not imported (``import_transfer_certificate``).
3. Every seam that asks for the Captain's stop refuses a departed identity, while the ship runs and after a restart:
   ``probos.agent_stop.AgentStopService`` reads the departures through ``DepartureRecord``.

The identity is refused, not its post: a slot that somebody else gets works again. Nothing is ever deleted.

WHAT IS NOT ENFORCED YET (slice 2): a restored copy of a ship's data, also one from before a transfer; detection at run
time of two instances that act as one identity; the Captain's alert. A turn that was running when the certificate was
issued may still finish and post, with its tool calls refused. A departure has no end yet: whoever builds the first
caller of a transfer gives the Captain a way to cancel one that was never delivered.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Protocol

#: ``StopRecord.issued_by`` of the refusal a departure makes; the Captain's own orders say ``captain``.
IDENTITY_TRANSFER: Final = "identity_transfer"


@dataclass(frozen=True, slots=True)
class IdentityDeparture:
    """One crew identity that was transferred away: a row of ``identity_departures``, its fields in column order."""

    did: str
    agent_uuid: str
    departed_at: float
    target_instance_did: str
    certificate_hash: str


class IdentityDeparted(ValueError):
    """The ship was asked to attest an identity that was transferred to another ship; nothing was signed or written."""


class DepartureRecord(Protocol):
    """What the stop service asks of the identity registry. Memory only; never raises."""

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        """The departure of the identity that holds ``slot_id``, or None."""
        ...

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """Every slot whose identity was transferred away, with its departure."""
        ...
