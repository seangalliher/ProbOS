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

A COPY FROM BEFORE A TRANSFER (AD-1449, slice 2; ``probos.identity_instances``):

4. Each departure is also in the witness, a small file beside the data directory, which no snapshot of ProbOS holds. It is
   written before the ship's key signs. At each start the registry compares the two: a departure that the witness holds
   and identity.db does not is refused and written again, and the Captain gets an alert.
5. A transfer that was begun and has no certificate here is ``unfinished``. It is no departure. The identity is refused
   all the same, until the Captain lifts it (``AgentStopService.lift_stop``).
6. A transfer certificate for an identity born on this ship that reaches the registry is refused (2.) and raises an alert.
   Only a ship with peer admission armed hands one to its registry, and ``IdentityExchange.import_transfer_from`` refuses
   every certificate before that whose origin is not the sender's own ship: that is logged, without an alert.

WHAT ONE SHIP CANNOT SEE: a copy on another machine, or in another folder, that never makes contact with it; a restore of
the folder that holds both the data directory and the witness; a witness that is lost, because its folder does not outlast
the process; a copy of this whole ship that signs as this ship (its peers see that by the key history, AD-1198). A turn that
was running when the certificate was issued may still finish and post, with its tool calls refused. A departure has no end
yet: whoever builds the first caller of a transfer gives the Captain a way to cancel one that was never delivered, and takes
its entry out of the witness.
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
    unfinished: bool = False  # AD-1449: begun, and no certificate of it is known here; no column, never a row

    @property
    def how(self) -> str:
        """AD-1449: the words before "to <ship>" in a refusal."""
        return "has an unfinished transfer" if self.unfinished else "was transferred"


class IdentityDeparted(ValueError):
    """The ship was asked to attest an identity that was transferred to another ship; nothing was signed or written."""


class DepartureRecord(Protocol):
    """What the stop service asks of the identity registry. The two questions read memory only and never raise."""

    def departure_at(self, slot_id: str) -> IdentityDeparture | None:
        """The departure of the identity that holds ``slot_id``, or None."""
        ...

    def departed_slots(self) -> dict[str, IdentityDeparture]:
        """Every slot whose identity was transferred away, with its departure."""
        ...

    def end_unfinished(self, slot_id: str) -> None:
        """AD-1449: the Captain says that the unfinished transfer of ``slot_id``'s identity did not happen.

        Raises ``ValueError`` when there is none, a departure included, and the witness's own error when its entry
        cannot be taken out; the identity stays refused then.
        """
        ...
