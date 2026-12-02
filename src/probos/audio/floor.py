"""AD-1378 S2 (L2): the audio floor, one lock over her phrases, the captures and her speech.

Two things must never overlap in the Captain's headphones or on his input: her
instrument playing a phrase (``play``) and an input being captured (``capture``).
Her spoken voice shares the same headphones, so a hold also waits while the HXI
says an utterance is sounding. One ``AudioFloor`` serves both tools, lesson or not
(S2 contract sections 3 D10 and D11, and 8).

* ``hold(kind, agent_id=...)`` claims the floor at once or raises ``FloorBusy``
  (no queue). It then waits, for at most ``tts_wait_s``, while a speech lease is
  active, and yields a ``FloorGrant`` that says what that wait found.
* The HXI posts each utterance's start and end (``tts_started``, ``tts_ended``).
  A lease runs from the start to the end, or until ``expected_s`` plus
  ``TTS_LEASE_PAD_S`` (``TTS_LEASE_DEFAULT_S`` when the length is unknown, never
  more than ``TTS_LEASE_MAX_S``), so a lost end signal cannot hold the floor.
* If no signal has ever arrived (an old HXI, a closed tab) a hold proceeds at once
  and says ``no_signal``: the floor never waits for a signal that never came.

Standard library only; it imports no skill, no router and no other probos module.
Everything runs on the event loop and does no I/O. The waits use an
``asyncio.Event`` and the loop's timers, never a polling loop.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

#: A lease outlasts the utterance's announced length by this much (seconds).
TTS_LEASE_PAD_S = 2.0
#: The lease length when the HXI does not know the utterance's length (seconds).
TTS_LEASE_DEFAULT_S = 30.0
#: No lease lasts longer than this, whatever the HXI announced (seconds).
TTS_LEASE_MAX_S = 90.0
#: How long a hold waits for a speech lease by default (``lessons.tts_wait_seconds``).
TTS_WAIT_DEFAULT_S = 20.0

#: The two kinds of hold: her instrument plays, or an input is captured.
FLOOR_KINDS = ("play", "capture")

#: ``FloorGrant.tts``: what the speech wait found.
TTS_IDLE = "idle"
TTS_LEASE_TIMED_OUT = "lease_timed_out"
TTS_NO_SIGNAL = "no_signal"


class FloorBusy(Exception):
    """The floor is held, so a second hold is refused at once (there is no queue)."""

    def __init__(self, held_kind: str) -> None:
        super().__init__(f"the audio floor is held for {held_kind!r}")
        self.held_kind = held_kind


@dataclass
class FloorGrant:
    """What a hold was granted, and what speech did around it.

    ``tts``: ``idle`` (no speech lease was active, or it ended while the hold
    waited), ``lease_timed_out`` (the hold waited ``tts_wait_s`` and proceeded with a
    lease still active), or ``no_signal`` (the HXI has never posted a speech signal).
    ``tts_started_during`` becomes true when an utterance starts at any moment from
    the floor's claim (the speech wait included) until its release; the floor sets it,
    so a grant is read after the hold, not copied before.
    """

    kind: str
    agent_id: str | None
    tts: str
    tts_started_during: bool = False


@dataclass
class _Lease:
    utterance_id: str
    agent_id: str | None
    deadline: float


def _lease_seconds(expected_s: Any) -> float:
    """The lease length for an announced utterance length (``None`` or unusable: the default)."""
    if (
        isinstance(expected_s, bool)
        or not isinstance(expected_s, (int, float))
        or not math.isfinite(expected_s)
        or expected_s < 0
    ):
        return TTS_LEASE_DEFAULT_S
    return min(TTS_LEASE_MAX_S, expected_s + TTS_LEASE_PAD_S)


class AudioFloor:
    """The one floor lock, with the HXI's speech lease. Use it on the event loop thread."""

    def __init__(
        self,
        *,
        tts_wait_s: float = TTS_WAIT_DEFAULT_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not tts_wait_s >= 0:
            raise ValueError(f"tts_wait_s must be zero or more, got {tts_wait_s!r}")
        self._tts_wait_s = float(tts_wait_s)
        self._clock = clock
        self._held: str | None = None
        self._held_by: str | None = None
        self._grant: FloorGrant | None = None
        self._waiting_for_speech = False
        self._leases: dict[str, _Lease] = {}
        self._signal_seen = False
        # Set while no lease is active; hold waits on it instead of polling.
        self._idle = asyncio.Event()
        self._idle.set()

    @property
    def held(self) -> str | None:
        """The kind of the current hold (claimed from entry, even while it waits for speech), or ``None``."""
        return self._held

    @property
    def signal_seen(self) -> bool:
        """True once the HXI has posted a speech start; it never goes back to False."""
        return self._signal_seen

    def snapshot(self) -> dict[str, Any]:
        """A JSON-ready view of the floor, for status and diagnostics."""
        self._active_until()
        now = self._clock()
        return {
            "held": self._held,
            "held_by": self._held_by,
            "waiting_for_speech": self._waiting_for_speech,
            "signal_seen": self._signal_seen,
            "tts_wait_s": self._tts_wait_s,
            "leases": [
                {
                    "utterance_id": lease.utterance_id,
                    "agent_id": lease.agent_id,
                    "remaining_s": round(max(0.0, lease.deadline - now), 3),
                }
                for lease in self._leases.values()
            ],
        }

    def tts_started(self, *, utterance_id: str, agent_id: str | None, expected_s: float | None) -> None:
        """An utterance began sounding. Never raises. Restarting a known id renews its lease."""
        if not isinstance(utterance_id, str) or not utterance_id:
            logger.warning("Audio floor: a speech start without an utterance id was ignored; no lease was opened")
            return
        self._active_until()  # drop expired leases, so a client that never posts an end cannot grow the table
        self._leases[utterance_id] = _Lease(
            utterance_id=utterance_id,
            agent_id=agent_id if isinstance(agent_id, str) else None,
            deadline=self._clock() + _lease_seconds(expected_s),
        )
        self._signal_seen = True
        self._idle.clear()
        if self._grant is not None:
            self._grant.tts_started_during = True

    def tts_ended(self, *, utterance_id: str) -> None:
        """An utterance stopped sounding. Never raises; an unknown (or already expired) id is ignored."""
        if not isinstance(utterance_id, str) or self._leases.pop(utterance_id, None) is None:
            return
        self._active_until()

    @asynccontextmanager
    async def hold(self, kind: str, *, agent_id: str | None) -> AsyncIterator[FloorGrant]:
        """Hold the floor for ``kind`` (``play`` or ``capture``).

        Raises ``FloorBusy`` at once when the floor is held. The floor is claimed
        before the speech wait, so nothing else can slip in while this hold waits.
        Leaving the block, by return, error or cancellation, releases it.
        """
        if kind not in FLOOR_KINDS:
            raise ValueError(f"unknown floor kind {kind!r}; expected one of {FLOOR_KINDS}")
        if self._held is not None:
            raise FloorBusy(self._held)
        grant = FloorGrant(kind=kind, agent_id=agent_id, tts=TTS_IDLE)
        self._held, self._held_by, self._grant = kind, agent_id, grant
        self._waiting_for_speech = True
        try:
            grant.tts = await self._speech_state()
            self._waiting_for_speech = False
            yield grant
        finally:
            self._held = self._held_by = self._grant = None
            self._waiting_for_speech = False

    async def _speech_state(self) -> str:
        if not self._signal_seen:
            return TTS_NO_SIGNAL
        started = self._clock()
        budget_end = started + self._tts_wait_s
        while True:
            latest = self._active_until()
            if latest is None:
                return TTS_IDLE
            now = self._clock()
            remaining = budget_end - now
            if remaining <= 0:
                logger.warning(
                    "Audio floor: a %s hold proceeded after waiting %.1f s with a speech lease still active; "
                    "the HXI's end signal may be missing, so her voice may overlap this call",
                    self._held,
                    now - started,
                )
                return TTS_LEASE_TIMED_OUT
            try:
                await asyncio.wait_for(self._idle.wait(), timeout=min(remaining, latest - now))
            except TimeoutError:
                pass

    def _active_until(self) -> float | None:
        """Drop expired leases; return the latest deadline left, or ``None`` when the speech has stopped."""
        now = self._clock()
        for utterance_id in [u for u, lease in self._leases.items() if lease.deadline <= now]:
            del self._leases[utterance_id]
        if not self._leases:
            self._idle.set()
            return None
        return max(lease.deadline for lease in self._leases.values())
