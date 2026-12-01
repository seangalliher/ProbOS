"""AD-1378 S1 -- the hearing control: the Captain's mute, the listening indicator and the one owner of both events.

``HearingControl`` reads and changes the mute (``PerceptionProfile.hearing_muted``, held in the crew profile store, 5a) and
tracks one listen per agent from ``begin_listen`` to ``finish_listen``. It is the only emitter of ``hearing_mute_changed``
and ``hearing_listening_changed`` (Section 0); the routes and the tool never emit. Everything here runs on the event-loop
thread (P17), and no method awaits, so a read, a set and a write are one step to every other task.

The mute fails closed in both directions (5a-6). A mute is applied in memory first, the listen in flight is killed, and only
then is the profile written: if the write fails the agent stays muted until restart and ``durable`` says so. An unmute is
written first, and if the write fails the flag is put back to muted before anything can read it. A missing profile reads as
muted (5a-7).

A listen's ticket outlives its listening state (R11): ``end_listen`` ends the indicator when the device closes, and the
ticket, its killer and its mute latch live until ``finish_listen``. A mute at any point in between sets the latch, which an
unmute never clears, so numbers measured by a listen the Captain muted are never handed back.

This module reaches the crew profile only through ``ProfilePort`` and imports nothing from ``probos.crew_profile``.
"""

from __future__ import annotations

import datetime
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from probos.events import EventType

logger = logging.getLogger(__name__)

ENDED_BY = ("phrase_end", "max_seconds", "stop", "muted", "shutdown", "failed")


class ProfilePort(Protocol):
    """The crew profile store, as this module needs it (``ProfileStore`` satisfies it)."""

    def get(self, agent_id: str) -> Any | None: ...

    def update(self, profile: Any) -> None: ...


class ProfileMissingError(LookupError):
    """An unmute named an agent with no crew profile (5a-7)."""


class MuteNotSavedError(RuntimeError):
    """An unmute could not be written; the agent is still muted (5a-6)."""


@dataclass(frozen=True)
class HearingState:
    """One agent's hearing, as ``GET /api/hearing/state`` reports it. Times are epoch seconds."""

    agent_id: str
    muted: bool
    mute_changed_at: float
    mute_durable: bool
    problem: str | None
    listening: bool
    listen_id: str | None
    listen_started_at: float | None


@dataclass(frozen=True)
class MuteOutcome:
    """What ``set_muted`` did: ``changed`` is False for a repeat (or a mute with no profile), ``durable`` whether the
    profile was written (False for a mute applied only in memory), ``changed_at`` the time of the change, 0.0 if none."""

    changed: bool
    durable: bool
    changed_at: float


@dataclass(frozen=True)
class ListenTicket:
    """The right to one listen for one agent, from ``begin_listen`` to ``finish_listen``."""

    listen_id: str
    agent_id: str


@dataclass
class _Live:
    ticket: ListenTicket
    killer: Callable[[str], None]
    latched: bool = False
    ended: bool = False
    listening: bool = False
    input_label: str = ""
    channel: int = 0
    started_at: float = 0.0


def iso_z(epoch_s: float) -> str:
    """Epoch seconds as ISO-8601 UTC with a ``Z``, whole seconds (the form of every time this module emits)."""
    return datetime.datetime.fromtimestamp(epoch_s, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _listening_payload(live: _Live, listening: bool, ended_by: str | None) -> dict[str, Any]:
    return {
        "agent_id": live.ticket.agent_id,
        "listen_id": live.ticket.listen_id,
        "listening": listening,
        "input_label": live.input_label,
        "channel": live.channel,
        "started_at": iso_z(live.started_at),
        "ended_by": ended_by,
    }


def _guarded(emit: Callable[[EventType, dict[str, Any]], None]) -> Callable[[EventType, dict[str, Any]], None]:
    """An emitter that never raises: a mute that has been applied must not turn into an error for a failed event."""

    def send(event: EventType, data: dict[str, Any]) -> None:
        try:
            emit(event, data)
        except Exception:  # tier 2: log and continue, the privacy state is already in force
            logger.error("AD-1378 S1: the %s event could not be emitted", event.value, exc_info=True)

    return send


class HearingControl:
    """The mute, the listen tickets and the two hearing events (see the module docstring)."""

    def __init__(
        self,
        emit: Callable[[EventType, dict[str, Any]], None],
        *,
        profiles: ProfilePort,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._emit = _guarded(emit)
        self._profiles = profiles
        self._clock = clock
        self._live: dict[str, _Live] = {}  # by listen id
        self._by_agent: dict[str, str] = {}  # agent id -> the listen id of its ticket
        self._unsaved: set[str] = set()  # agents whose mute is in force in memory but was not written
        self._reported_missing: set[str] = set()

    def muted(self, agent_id: str) -> bool:
        return self._is_muted(agent_id)

    def state(self, agent_id: str) -> HearingState:
        profile = self._profiles.get(agent_id)
        live = self._live.get(self._by_agent.get(agent_id, ""))
        listening = live is not None and live.listening
        return HearingState(
            agent_id=agent_id,
            muted=self._is_muted(agent_id),
            mute_changed_at=getattr(getattr(profile, "perception", None), "hearing_mute_changed_at", 0.0),
            mute_durable=agent_id not in self._unsaved,
            problem="profile_missing" if getattr(profile, "perception", None) is None else None,
            listening=listening,
            listen_id=live.ticket.listen_id if live is not None and listening else None,
            listen_started_at=live.started_at if live is not None and listening else None,
        )

    def set_muted(self, agent_id: str, muted: bool) -> MuteOutcome:
        """Mute or unmute ``agent_id`` (5a-6). Raises ``ProfileMissingError`` for an unmute with no profile and
        ``MuteNotSavedError`` for an unmute that could not be written; a mute never raises."""
        profile = self._profiles.get(agent_id)
        perception = getattr(profile, "perception", None)
        if perception is None:
            if not muted:
                raise ProfileMissingError(agent_id)
            return MuteOutcome(changed=False, durable=False, changed_at=0.0)
        if muted:
            return self._mute(agent_id, profile)
        return self._unmute(agent_id, profile)

    def begin_listen(self, agent_id: str, *, killer: Callable[[str], None]) -> ListenTicket | Literal["muted", "busy"]:
        """Take the ticket for one listen, or answer ``"muted"`` or ``"busy"``. No await: the mute re-check and the
        registration are one step."""
        if self._is_muted(agent_id):
            return "muted"
        if agent_id in self._by_agent:
            return "busy"
        ticket = ListenTicket(listen_id=uuid.uuid4().hex, agent_id=agent_id)
        self._live[ticket.listen_id] = _Live(ticket, killer)
        self._by_agent[agent_id] = ticket.listen_id
        return ticket

    def mark_listening(self, listen_id: str, *, input_label: str, channel: int, started_at: float) -> None:
        """The worker's ``listening`` line: the input is open. Ignored for an ended or unknown listen, and after the first."""
        live = self._live.get(listen_id)
        if live is None or live.ended or live.listening:
            return
        live.listening, live.input_label, live.channel, live.started_at = True, input_label, channel, started_at
        self._emit(EventType.HEARING_LISTENING_CHANGED, _listening_payload(live, True, None))

    def end_listen(self, listen_id: str, ended_by: str) -> None:
        """End the listening state (the device is closed or the listen is over); idempotent. The ticket lives on."""
        live = self._live.get(listen_id)
        if live is None or live.ended:
            return
        live.ended = True
        if live.listening:
            live.listening = False
            self._emit(
                EventType.HEARING_LISTENING_CHANGED,
                _listening_payload(live, False, ended_by if ended_by in ENDED_BY else "failed"),
            )

    def finish_listen(self, listen_id: str) -> bool:
        """Release the ticket and its killer and return its mute latch (R11); False for a second call or an unknown id.
        Emits nothing."""
        live = self._live.pop(listen_id, None)
        if live is None:
            return False
        if self._by_agent.get(live.ticket.agent_id) == listen_id:
            del self._by_agent[live.ticket.agent_id]
        return live.latched

    def close(self) -> None:
        """Shutdown: kill every live ticket's listen and end its listening state. Never changes a mute."""
        for live in list(self._live.values()):
            self._kill(live, "shutdown")
            self.end_listen(live.ticket.listen_id, "shutdown")

    def _is_muted(self, agent_id: str) -> bool:
        """The only mute read (5a-1, 5a-7): muted unless the profile says exactly ``False``, and muted with no profile."""
        perception = getattr(self._profiles.get(agent_id), "perception", None)
        if perception is None:
            if agent_id not in self._reported_missing:
                self._reported_missing.add(agent_id)
                logger.warning("AD-1378 S1: %s has no crew profile, so hearing reads as muted for it", agent_id)
            return True
        return getattr(perception, "hearing_muted", True) is not False

    def _mute(self, agent_id: str, profile: Any) -> MuteOutcome:
        perception = profile.perception
        if perception.hearing_muted is not False:
            return MuteOutcome(False, agent_id not in self._unsaved, perception.hearing_mute_changed_at)
        now = self._clock()
        perception.hearing_muted, perception.hearing_mute_changed_at = True, now
        live = self._live.get(self._by_agent.get(agent_id, ""))
        if live is not None:
            live.latched = True
            self._kill(live, "muted")
            self.end_listen(live.ticket.listen_id, "muted")
        durable = True
        try:
            self._profiles.update(profile)
        except Exception:  # tier 2: the mute stays in force in memory; the answer says it is not durable
            durable = False
            self._unsaved.add(agent_id)
            logger.error(
                "AD-1378 S1: the mute of %s is in force but was not written; hearing stays muted until the vessel restarts",
                agent_id, exc_info=True,
            )
        else:
            self._unsaved.discard(agent_id)
        self._emit(
            EventType.HEARING_MUTE_CHANGED,
            {"agent_id": agent_id, "muted": True, "changed_at": iso_z(now), "durable": durable},
        )
        return MuteOutcome(True, durable, now)

    def _unmute(self, agent_id: str, profile: Any) -> MuteOutcome:
        perception = profile.perception
        if perception.hearing_muted is False:
            return MuteOutcome(False, True, perception.hearing_mute_changed_at)
        changed_before = perception.hearing_mute_changed_at
        now = self._clock()
        perception.hearing_muted, perception.hearing_mute_changed_at = False, now
        try:
            self._profiles.update(profile)
        except Exception as exc:  # tier 2: back to muted before any await, so nothing reads the interim
            perception.hearing_muted, perception.hearing_mute_changed_at = True, changed_before
            logger.error("AD-1378 S1: the unmute of %s was not written; it stays muted", agent_id, exc_info=True)
            raise MuteNotSavedError(agent_id) from exc
        self._unsaved.discard(agent_id)
        self._emit(
            EventType.HEARING_MUTE_CHANGED,
            {"agent_id": agent_id, "muted": False, "changed_at": iso_z(now), "durable": True},
        )
        return MuteOutcome(True, True, now)

    def _kill(self, live: _Live, reason: str) -> None:
        try:
            live.killer(reason)
        except Exception:  # tier 2: the latch still discards what the listen measured
            logger.error("AD-1378 S1: the killer of listen %s failed (%s)", live.ticket.listen_id, reason, exc_info=True)
