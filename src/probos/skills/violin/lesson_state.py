"""AD-1378 S2 — the lesson state machine (pure, standard library only).

A round is four beats: the Captain plays a phrase and she listens, she answers the whole phrase, he plays the
correction and she listens, and she answers again. ``LessonMachine`` holds only that order. It reads no clock, no mute
and no file: the lesson service clocks it (``Event.at``), checks the mute before it asks (a pause is not a state) and
keeps the record, applying what each ``Transition`` says. A call out of turn is a ``Refusal`` that carries a plain
sentence about what comes next. Contract: section 4 of ``prompts/ad-1378-s2-the-lesson-loop.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

LESSON_STATES = (
    "retention_check",
    "awaiting_phrase",
    "awaiting_attempt",
    "awaiting_model",
    "awaiting_retry",
    "closed",
)
ENDED_BY = ("captain", "expired", "restart")

# A tool call asks to listen or to play; it then completes or fails. The Captain's controls and the clock's
# expiry end or move the lesson without a tool call.
ATTEMPTS = ("listen", "play")
COMPLETIONS = ("listen_ok", "play_ok")
FAILURES = ("listen_failed", "nothing_heard", "muted_while_listening", "play_failed")
CONTROLS = ("captain_skip_retention", "captain_next_round", "captain_end", "expired", "restart")
EVENT_KINDS = ATTEMPTS + COMPLETIONS + FAILURES + CONTROLS

PHRASE_SLOT = "<phrase>"
UNLABELLED_PHRASE = "the phrase"
# What `lesson.next` says in each state, which is also what a call out of turn is refused with. The contract pins
# all six. The retention sentence holds the slot; `_fill_slot` turns it into text, so none reaches the agent.
NEXT_SENTENCES: dict[str, str] = {
    "retention_check": (
        "First play '<phrase>' from memory, as you learned it last time (the retention check). "
        "The Captain can skip it."
    ),
    "awaiting_phrase": "It's the Captain's turn to play the phrase. Listen first.",
    "awaiting_attempt": "The Captain has played the phrase. Now play the whole phrase back, as you heard it.",
    "awaiting_model": "The Captain plays the correction next. Listen first.",
    "awaiting_retry": "The Captain has played the correction. Now play the whole phrase again, with his correction.",
    "closed": "This lesson has ended, so nothing more is recorded in it.",
}


def _fill_slot(sentence: str, phrase_label: str | None) -> str:
    """The sentence as text: the slot becomes ``'<label>'`` with a label and ``the phrase`` (no quotes) without."""
    if phrase_label is None:
        return sentence.replace(f"'{PHRASE_SLOT}'", UNLABELLED_PHRASE).replace(PHRASE_SLOT, UNLABELLED_PHRASE)
    return sentence.replace(PHRASE_SLOT, phrase_label)


# (state, call) -> the beat that call is for. A pair that is absent is out of turn in that state.
_BEAT = {
    ("retention_check", "play"): "retention",
    ("awaiting_phrase", "listen"): "phrase",
    ("awaiting_attempt", "play"): "attempt",
    ("awaiting_attempt", "listen"): "phrase",
    ("awaiting_model", "listen"): "model",
    ("awaiting_retry", "play"): "retry",
    ("awaiting_retry", "listen"): "model",
}
# (state, call) -> the state its completion leads to. The same state means he repeated himself.
_AFTER = {
    ("retention_check", "play"): "awaiting_phrase",
    ("awaiting_phrase", "listen"): "awaiting_attempt",
    ("awaiting_attempt", "play"): "awaiting_model",
    ("awaiting_attempt", "listen"): "awaiting_attempt",
    ("awaiting_model", "listen"): "awaiting_retry",
    ("awaiting_retry", "play"): "awaiting_phrase",
    ("awaiting_retry", "listen"): "awaiting_retry",
}
_FAILED_CALL = {
    "listen_failed": "listen",
    "nothing_heard": "listen",
    "muted_while_listening": "listen",
    "play_failed": "play",
}
_ENDED_BY = {"captain_end": "captain", "expired": "expired", "restart": "restart"}


@dataclass(frozen=True)
class Event:
    """One thing that happened to the lesson.

    ``at`` is the caller's clock reading, copied into a failure entry. ``status`` is required for
    ``listen_failed`` and ``play_failed`` (the tool's outcome); ``reason`` and ``recording`` (a recording ref or
    ``None``) are copied into a failure entry. A ``listen_ok`` means a phrase of at least one note was heard: a
    listen that heard nothing is ``nothing_heard``.
    """

    kind: str
    at: str | None = None
    status: str | None = None
    reason: str | None = None
    recording: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.kind not in EVENT_KINDS:
            raise ValueError(f"unknown lesson event {self.kind!r}")
        if self.kind in ("listen_failed", "play_failed") and not (isinstance(self.status, str) and self.status):
            raise ValueError(f"{self.kind} needs the status of the call that failed")


@dataclass(frozen=True)
class Transition:
    """What the machine did with an event, for the service to apply to the record.

    ``previous`` and ``state`` are the states before and after; ``round`` is the round after (0 during the
    retention check). ``beat`` is the beat the event stored, or for an allowed call the beat it is for, and
    ``beat_round`` the round that beat belongs to; ``replaced`` says he repeated himself, so the beat replaces
    the earlier capture, which the service keeps. ``round_closed`` is how the open round ended (``retry``,
    ``captain`` or ``lesson_end``). ``retention`` is ``measured`` or ``skipped`` when the event settled the
    retention check. ``ended_by`` is set when the lesson closed. ``failure`` is the entry to append to the
    round's ``events``: ``{"at", "beat", "status", "reason", "recording"}``.
    """

    event: str
    previous: str
    state: str
    round: int
    beat: str | None = None
    beat_round: int | None = None
    replaced: bool = False
    round_closed: str | None = None
    retention: str | None = None
    ended_by: str | None = None
    failure: dict[str, Any] | None = None


@dataclass(frozen=True)
class Refusal:
    """An event the state does not allow. ``code`` is ``out_of_turn`` or ``lesson_closed``; ``sentence`` is
    the state's ``lesson.next`` sentence. The state is unchanged."""

    code: str
    sentence: str
    state: str
    event: str


class LessonMachine:
    """The beats of one lesson, in order. Deterministic: it never reads a clock.

    ``retention`` puts the retention check first (round 0), as when a previous lesson on the phrase exists and the
    Captain left the box on. ``phrase_label`` fills the retention sentence's ``<phrase>`` slot as ``'<label>'``;
    without it the sentence says ``the phrase``, so no sentence a call returns holds an unfilled slot.
    """

    def __init__(self, lesson_id: str, *, retention: bool, phrase_label: str | None = None) -> None:
        self.lesson_id = lesson_id
        self._phrase_label = phrase_label
        self._state = "retention_check" if retention else "awaiting_phrase"
        self._round = 0 if retention else 1
        self._ended_by: str | None = None

    @property
    def state(self) -> str:
        return self._state

    @property
    def round(self) -> int:
        return self._round

    @property
    def ended_by(self) -> str | None:
        return self._ended_by

    @property
    def next_sentence(self) -> str:
        return _fill_slot(NEXT_SENTENCES[self._state], self._phrase_label)

    def apply(self, event: Event | str) -> Transition | Refusal:
        """Apply one event: the new ``Transition``, or a ``Refusal`` that changes nothing."""
        ev = event if isinstance(event, Event) else Event(event)
        if self._state == "closed":
            return self._refuse(ev)
        if ev.kind in ATTEMPTS:
            return self._attempt(ev)
        if ev.kind in COMPLETIONS:
            return self._completed(ev)
        if ev.kind in FAILURES:
            return self._failed(ev)
        if ev.kind == "captain_skip_retention":
            return self._skip_retention(ev)
        if ev.kind == "captain_next_round":
            return self._next_round(ev)
        return self._end(ev)

    def _attempt(self, ev: Event) -> Transition | Refusal:
        beat = _BEAT.get((self._state, ev.kind))
        if beat is None:
            return self._refuse(ev)
        return self._transition(ev, state=self._state, round=self._round, beat=beat, beat_round=self._round)

    def _completed(self, ev: Event) -> Transition | Refusal:
        key = (self._state, ev.kind.removesuffix("_ok"))
        after = _AFTER.get(key)
        if after is None:
            return self._refuse(ev)
        finishes_round = key == ("awaiting_retry", "play")
        settles_retention = self._state == "retention_check"
        round_after = self._round + 1 if finishes_round else (1 if settles_retention else self._round)
        return self._transition(
            ev,
            state=after,
            round=round_after,
            beat=_BEAT[key],
            beat_round=self._round,
            replaced=after == self._state,
            round_closed="retry" if finishes_round else None,
            retention="measured" if settles_retention else None,
        )

    def _failed(self, ev: Event) -> Transition | Refusal:
        beat = _BEAT.get((self._state, _FAILED_CALL[ev.kind]))
        if beat is None:
            return self._refuse(ev)
        entry = {
            "at": ev.at,
            "beat": beat,
            "status": ev.status if ev.kind in ("listen_failed", "play_failed") else ev.kind,
            "reason": ev.reason,
            "recording": None if ev.recording is None else dict(ev.recording),
        }
        return self._transition(
            ev, state=self._state, round=self._round, beat=beat, beat_round=self._round, failure=entry
        )

    def _skip_retention(self, ev: Event) -> Transition | Refusal:
        if self._state != "retention_check":
            return self._refuse(ev)
        return self._transition(ev, state="awaiting_phrase", round=1, retention="skipped")

    def _next_round(self, ev: Event) -> Transition | Refusal:
        if self._state == "retention_check":
            # No round is open yet, so "next round" can only mean moving on without the check.
            return self._skip_retention(ev)
        return self._transition(
            ev, state="awaiting_phrase", round=self._round + 1, round_closed="captain"
        )

    def _end(self, ev: Event) -> Transition | Refusal:
        return self._transition(
            ev,
            state="closed",
            round=self._round,
            round_closed=None if self._state == "retention_check" else "lesson_end",
            ended_by=_ENDED_BY[ev.kind],
        )

    def _refuse(self, ev: Event) -> Refusal:
        code = "lesson_closed" if self._state == "closed" else "out_of_turn"
        return Refusal(code=code, sentence=self.next_sentence, state=self._state, event=ev.kind)

    def _transition(self, ev: Event, *, state: str, round: int, **effects: Any) -> Transition:
        transition = Transition(event=ev.kind, previous=self._state, state=state, round=round, **effects)
        self._state = state
        self._round = round
        if transition.ended_by is not None:
            self._ended_by = transition.ended_by
        return transition
