"""AD-1378 S2 -- the lesson port: what the tools and the lesson service say to each other.

The hearing and synth tools may not import ``probos.skills.violin`` (S1's boundary test), so the types and the pinned sentences
that cross between them and the lesson service live here. This module imports nothing from the skill, the routers or any
package of this repository but ``probos.audio.recordings``, which imports only the standard library: the beat ticket holds the
store's ``Reservation`` (contract A38, A77, D-L4-1). L4b2a holds the one type the service's controls answer with; L4b2b1 adds
the beat ticket, the feedback block, the take fields and the sentences her tools are offered with, L4b2b3a lets the feedback
carry the measured block of the call that measures (A110) and L4b2b3b2 adds the ``LessonPort`` protocol, which names the five
calls the tools make of the service, now that both completions exist (A77, A129).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from probos.audio.recordings import Reservation

BeatKind = Literal["listen", "play"]

# D22-1: what a lesson tool's offered definition carries while a lesson is open for her in the run's conversation (it is appended
# to the description, so it opens with a space). D22-2: the ``recording_note`` of every ``lesson`` block is the same sentence.
LESSON_OPEN_NOTE = (
    " A lesson the Captain started is open in this conversation. During it, his instrument input that you listen to and the "
    "phrases you play are recorded, and the recordings are kept until the Captain deletes them; the lesson record keeps the "
    "measured figures."
)
# D22-1: it replaces ``LESSON_OPEN_NOTE`` while the Captain has muted hearing.
LESSON_PAUSED_NOTE = (
    " A lesson the Captain started is open in this conversation and paused, because he muted hearing: nothing is listened to "
    "or recorded until he unmutes it."
)


@dataclass(frozen=True)
class LessonRefusal:
    """A lesson call the service refused, with the plain sentence the Captain or the agent is shown.

    ``code`` is stable and read by machines: the routes map it to an HTTP status (L5) and the tools to a reason. ``message`` is
    for people.
    """

    code: str
    message: str


@dataclass(frozen=True)
class BeatTicket:
    """The one beat of the open lesson a tool call was bound to (D12, A88): the lesson and the round it belongs to, the beat it
    is for, whether it is a ``listen`` or a ``play``, and the recording the service reserved for it. The service owns the
    reservation from the moment it hands this out until it commits or discards it; the tool writes only to
    ``reservation.path`` and gives the ticket back to the service when its job ends, whatever the outcome."""

    lesson_id: str
    round: int
    beat: str
    kind: BeatKind
    reservation: Reservation


@dataclass(frozen=True)
class LessonFeedback:
    """What the service says to a tool about its call, for the ``lesson`` block of the tool's result (D12, D22-2): the plain
    sentence about what comes next, whether this call's audio was recorded and, for the calls that measure something her tool
    reports, the measured block (section 5, A110): the listen of the model beat (her attempt against the model), the play of the
    attempt (against the phrase she heard), the play of the retry (against the model) and the play of the retention check
    (against the previous lesson's last model heard, else its last phrase, which the start carried in memory, when the lesson
    carries one). Every other call carries none."""

    next_sentence: str
    recorded: bool
    measured: Mapping[str, Any] | None = None

    def as_result(self) -> dict[str, Any]:
        """The ``lesson`` block: ``next``, ``records_audio`` (always true inside a lesson), ``recorded`` (this call, and a field
        of this block only, A86) and the pinned ``recording_note``; then ``measured`` (a deep copy of the whole measured block,
        its ``note`` included), only when there is one, so every other block is the same as it was without the field (A110)."""
        block: dict[str, Any] = {
            "next": self.next_sentence,
            "records_audio": True,
            "recorded": self.recorded,
            "recording_note": LESSON_OPEN_NOTE,
        }
        if self.measured is not None:
            block["measured"] = copy.deepcopy(dict(self.measured))
        return block


@dataclass(frozen=True)
class TakeLessonFields:
    """What a take record holds of the lesson it was played in (contract section 5, A78), given to ``close_take`` as ``lesson=``:
    ``round`` is ``{"lesson_id", "round", "beat"}``, ``session`` is the lesson id, ``measured`` the measured block and
    ``recording`` the recording ref (``None`` when there is none)."""

    round: Mapping[str, Any]
    session: str
    measured: Mapping[str, Any] | None
    recording: Mapping[str, Any] | None


class LessonPort(Protocol):
    """The lesson service as her tools see it (contract section 9, A77, A129): the five calls the hearing and synth tools make
    of it, which ``LessonService`` implements. A tool may not import the skill, and S0's and S1's own types are not this module's
    to import, so what the calls take of them is typed ``Any`` and named here. ``outcome`` is S1's ``ListenOutcome``
    (``complete_listen``) or S0's ``PlayOutcome`` (``complete_play``), and ``None`` for a call that was cancelled or refused
    before it ran; ``phrases`` is the tuple of S1's ``HeardPhrase`` the listen reports; ``result`` is the listen tool's output
    mapping (or ``None``); ``floor`` is the tool's ``FloorGrant`` (or ``None``: no grant is recorded); ``take`` is S0's ``Take``
    (``None`` when ``open_take`` failed) and ``phrase`` is S0's ``Phrase`` she played.

    A tool completes the ticket it was handed exactly once, on every exit, and adds what it is answered to its result (the
    ``lesson`` block, ``LessonFeedback.as_result``). Without a lesson open for her in the conversation, ``begin_beat`` and
    ``observe_muted`` answer ``None`` and the tool runs as it did before lessons."""

    async def begin_beat(self, agent_id: str, thread_id: str, kind: BeatKind) -> BeatTicket | LessonRefusal | None:
        """Bind a tool call to a beat of the lesson open for ``agent_id`` in the conversation ``thread_id``: ``None`` when there
        is none, a ``LessonRefusal`` or the ``BeatTicket`` whose reservation the tool writes its recording to."""

    async def observe_muted(self, agent_id: str, thread_id: str) -> LessonFeedback | None:
        """The ``lesson`` block of a muted call (the lesson is paused), or ``None`` outside the lesson open for her here."""

    def offer_note(self, agent_id: str, thread_id: str) -> str | None:
        """The sentence her lesson tools are offered with while a lesson is open for her here (synchronous, no I/O), or
        ``None``."""

    async def complete_listen(
        self, ticket: BeatTicket, *, outcome: Any, phrases: Any, result: Any, floor: Any = None
    ) -> LessonFeedback:
        """Complete the listen ``ticket`` was handed out for, whatever became of it: the ``lesson`` block for the result."""

    async def complete_play(
        self, ticket: BeatTicket, *, take: Any, phrase: Any, outcome: Any
    ) -> tuple[TakeLessonFields | None, LessonFeedback]:
        """Complete the play ``ticket`` was handed out for, whatever became of it: the fields of the lesson for
        ``close_take(lesson=)`` (``None`` with no take and for a stale ticket) and the ``lesson`` block."""
