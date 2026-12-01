"""AD-1378 S2 -- what a finished beat is to the lesson record, as pure functions (L4b2b2, L4b2b3a; contract section 5, A94, A100 to
A102, A110 to A122).

``lesson.py`` runs the lesson: its lock, its clock, the store and the order things happen in. This module holds what a finished
beat *means* for the record, as functions of plain dicts, the machine's ``Event`` and ``Transition`` and S1's own types: which
event a listen is (``listen_event``), the block a heard phrase becomes and how a repeat keeps the capture it replaces
(``listen_block``, ``with_listen``), where a failure goes (``with_failure``), the sentence an earlier crew's lessons put in
front of her first ``lesson.next`` (``first_beat_stored``, ``lesson_next``) and what a beat measures: the notes the record
holds rebuilt as S1's types (``played_notes``, ``heard_phrase``), the section 5 measured block (``measure``) and the last figure
a lesson holds (``last_measured``). Nothing here reads a clock, a mute or a file, and no function changes an argument. It imports
the machine, the three standard-library-only modules that measure (``probos.audio.hearing.compare`` and ``.features``, and
``probos.skills.violin.progress``, A111), and S1's other types for typing only, and nothing from the lesson service or the routers.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

from probos.audio.hearing.compare import compare_attempt
from probos.audio.hearing.features import HeardNote, HeardPhrase
from probos.skills.violin.lesson_state import Event, Transition
from probos.skills.violin.progress import lesson_stats

if TYPE_CHECKING:
    from probos.audio.floor import FloorGrant
    from probos.audio.hearing.compare import NoteRef
    from probos.audio.hearing.listener import ListenOutcome

# The keys of a round that hold a beat (section 5): a lesson that has none of them has stored nothing yet.
BEAT_KEYS = ("phrase", "model", "attempt", "retry")
# What a block keeps only for the capture that stands: an earlier capture is stored without them (A101).
REPEAT_KEYS = ("earlier", "repeats", "extra_phrases")
# D21-5 and A100: the crew's first sentence of a lesson on a phrase that only an earlier crew has had lessons on.
EARLIER_CREW_SENTENCE = (
    "{who} had {count} lesson{plural} on '{label}', the last on {date}. "
    "Those are records of an earlier crew, not your memories; this is your first lesson on it."
)
# Section 5's measured block: what measured it, and what its figures do not say.
METHOD = "probos.audio.hearing.compare v1"
MEASURED_NOTE = "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error."
# The beats of a round that hold a measurement, newest first within the round (A122): where each keeps it.
_MEASURED_AT = (("retry", "measured"), ("model", "attempt_vs_model"), ("attempt", "measured"))


@dataclass(frozen=True)
class PlayedNote:
    """One note she played, as a stored attempt or retry holds it: a MIDI number and when it started and how long it lasted, in
    seconds. It is S1's ``NoteRef`` (A90, A116): stored dicts do not satisfy the attribute protocol, so the notes are rebuilt."""

    pitch: int
    start_s: float
    dur_s: float


def listen_event(
    outcome: ListenOutcome | None,
    result: Mapping[str, Any] | None,
    phrases: Sequence[HeardPhrase] | None,
    *,
    muted: bool,
    at: str | None,
) -> Event:
    """The machine event a finished listen is (A102); ``muted`` is the one reading of the mute the completion made.

    A mute at the reading is ``muted_while_listening`` whatever else the listen was. A listen is a beat (``listen_ok``) only when
    the tool says ``heard``, the outcome is ``ok`` and a phrase of at least one note was heard: the tool's latch answers
    ``muted_while_listening`` before it builds anything, so the phrases alone cannot tell. The tool's own
    ``muted_while_listening`` is that event too, and ``nothing_heard`` is ``nothing_heard``. Everything else is ``listen_failed``,
    with the outcome's status when it is not ``ok``, else the tool's reason, else ``failed``. ``outcome`` and ``result`` may be
    ``None`` (a cancelled call, or S1 refusing before it listened). ``reason`` carries the tool's reason code where it has one.
    """
    answered = result if isinstance(result, Mapping) else {}
    status = answered.get("status")
    reason = answered.get("reason")
    reason = reason if isinstance(reason, str) and reason else None
    stopped = getattr(outcome, "status", None)
    if muted:
        return Event("muted_while_listening", at=at)
    if status == "heard" and stopped == "ok" and phrases:
        return Event("listen_ok", at=at)
    if reason == "muted_while_listening":
        return Event("muted_while_listening", at=at)
    if status == "nothing_heard":
        return Event("nothing_heard", at=at, reason=reason)
    failed = stopped if isinstance(stopped, str) and stopped and stopped != "ok" else reason or "failed"
    return Event("listen_failed", at=at, status=failed, reason=reason)


def listen_block(
    result: Mapping[str, Any],
    phrases: Sequence[HeardPhrase],
    floor: FloorGrant | None,
    ref: Mapping[str, Any],
    *,
    beat: str = "phrase",
    attempt_vs_model: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The block a heard listen stores under its beat (section 5, A90, A101): the tool's ``listen_id``, ``window`` and
    ``measured_with`` as it reported them, ``heard`` (every field of every note of the first of ``phrases``, which holds at least
    one, unrounded, so ``HeardNote(**note)`` rebuilds it), the floor's ``tts`` and ``tts_started_during`` (``None`` without a
    grant), the recording ``ref`` and ``extra_phrases``, the phrases heard besides the first. A first capture has no ``earlier``
    and no repeats. The block of the model beat (``beat="model"``) always ends with ``attempt_vs_model`` (A128): a copy of the
    measured block of her attempt against this model, or ``None`` when the round held no attempt notes to measure; the phrase
    beat's block has no such key."""
    block = {
        "listen_id": result.get("listen_id"),
        "heard": [asdict(note) for note in phrases[0].notes],
        "measured_with": copy.deepcopy(result.get("measured_with")),
        "window": copy.deepcopy(result.get("window")),
        "floor": None if floor is None else {"tts": floor.tts, "tts_started_during": floor.tts_started_during},
        "recording": dict(ref),
        "repeats": 0,
        "earlier": [],
        "extra_phrases": len(phrases) - 1,
    }
    if beat == "model":
        block["attempt_vs_model"] = None if attempt_vs_model is None else copy.deepcopy(dict(attempt_vs_model))
    return block


def with_listen(record: Mapping[str, Any], transition: Transition, block: Mapping[str, Any]) -> dict[str, Any]:
    """``record`` with a heard listen stored (A101): ``block`` goes under the beat the transition names (``phrase`` or ``model``),
    in the round that beat belongs to. When he repeated himself (``transition.replaced``) the block it replaces joins the flat
    ``earlier`` list of the new one, without its own ``earlier``, ``repeats`` and ``extra_phrases``, and ``repeats`` counts the
    list. Nothing is changed in place; a transition that is not a listen's ``listen_ok`` is a ``ValueError``."""
    if transition.event != "listen_ok" or transition.beat is None or transition.beat_round is None:
        raise ValueError("a heard listen is stored with the transition of a listen_ok")
    updated = copy.deepcopy(dict(record))
    item = _round(updated["rounds"], transition.beat_round)
    stored = copy.deepcopy(dict(block))
    previous = item.get(transition.beat)
    if transition.replaced and isinstance(previous, Mapping):
        earlier = [*(previous.get("earlier") or ()), {key: value for key, value in previous.items() if key not in REPEAT_KEYS}]
        stored.update(earlier=earlier, repeats=len(earlier))
    item[transition.beat] = stored
    return updated


def with_failure(record: Mapping[str, Any], transition: Transition) -> dict[str, Any]:
    """``record`` with the machine's failure entry appended, as it is, to the ``events`` of the round the beat belongs to (a
    failure changes no state, section 4). A taken beat's ``not_kept`` recording is its ref and never an entry here. Nothing is
    changed in place; a transition with no failure is a ``ValueError``."""
    if transition.failure is None or transition.beat_round is None:
        raise ValueError("a failure is stored with the transition of a failed listen")
    updated = copy.deepcopy(dict(record))
    item = _round(updated["rounds"], transition.beat_round)
    item["events"] = [*(item.get("events") or ()), copy.deepcopy(transition.failure)]
    return updated


def first_beat_stored(record: Mapping[str, Any]) -> bool:
    """Whether the lesson record holds a beat (A100): a ``phrase``, ``model``, ``attempt`` or ``retry`` block in any round, or a
    retention check that was measured."""
    retention = record.get("retention")
    if isinstance(retention, Mapping) and retention.get("status") == "measured":
        return True
    return any(
        isinstance(item, Mapping) and any(key in item for key in BEAT_KEYS) for item in record.get("rounds") or ()
    )


def lesson_next(record: Mapping[str, Any], sentence: str) -> str:
    """``sentence`` with D21-5's sentence in front of it while it is true (A93, A100): this crew has had no lesson on the phrase,
    an earlier crew has, a newer record that could not be read does not put that in doubt, and the record holds no beat yet.
    The condition is read from ``record["start_check"]`` and the record's own beat blocks, so a caller decides it on the record
    as it was before its own change. Joined with one space; without a callsign the sentence opens "An earlier crew had"."""
    check = record.get("start_check")
    if not isinstance(check, Mapping) or check.get("previous") is not None or check.get("retention_unavailable") is not None:
        return sentence
    earlier = check.get("earlier_crews")
    if not isinstance(earlier, Mapping):
        return sentence
    count, date, label = earlier.get("lessons"), earlier.get("last_date"), record.get("phrase_label")
    if not (isinstance(count, int) and not isinstance(count, bool) and count >= 1):
        return sentence
    if not (isinstance(date, str) and date and isinstance(label, str) and label) or first_beat_stored(record):
        return sentence
    callsign = earlier.get("callsign")
    who = f"An earlier crew's {callsign}" if isinstance(callsign, str) and callsign else "An earlier crew"
    text = EARLIER_CREW_SENTENCE.format(who=who, count=count, plural="" if count == 1 else "s", label=label, date=date)
    return f"{text} {sentence}"


def played_notes(block: Mapping[str, Any] | None) -> tuple[PlayedNote, ...]:
    """The notes of a stored attempt or retry ``block`` (its ``notes``, each ``{"pitch", "start_s", "dur_s"}``) rebuilt as
    ``PlayedNote`` objects (A90, A116). A block that is missing or holds no notes gives ``()``; a note that lacks one of the three
    fields is a ``KeyError`` (and one that is not a mapping a ``TypeError``), which whoever measures guards against."""
    notes = block.get("notes") if isinstance(block, Mapping) else None
    return tuple(PlayedNote(note["pitch"], note["start_s"], note["dur_s"]) for note in notes or ())


def heard_phrase(heard: Sequence[Mapping[str, Any]]) -> HeardPhrase:
    """The phrase a stored ``heard`` list (a ``phrase`` or ``model`` block's: every field of each note, unrounded) was made from
    (A90, A101): each note comes back exactly through ``HeardNote(**note)``, and the phrase's ``start_s`` and ``end_s`` are
    derived as S1's ``segment`` derives them, from the first note's start and the last note's start plus its duration.
    ``ValueError`` for a list that holds no note; a note that is not one of S1's is a ``TypeError``."""
    notes = tuple(HeardNote(**note) for note in heard)
    if not notes:
        raise ValueError("a heard phrase holds at least one note")
    return HeardPhrase(notes[0].start_s, notes[-1].start_s + notes[-1].dur_s, notes)


def measure(model: HeardPhrase, played: Sequence[NoteRef], against: Mapping[str, Any]) -> dict[str, Any]:
    """Section 5's measured block of ``played`` against ``model`` (A116): ``against`` (the heard phrase it is measured against:
    ``{"lesson_id", "round", "beat", "listen_id"}``, copied), the ``method``, S1's comparison as its own record, the figures
    ``progress.lesson_stats`` makes of it, and the ``note`` on what they do not say. ``played`` is S0's ``Note`` objects or the
    ``PlayedNote`` objects ``played_notes`` rebuilds from the record: both give the same block. The one block goes into the
    lesson record and, for a take, into the take record. Nothing is changed in place."""
    comparison = compare_attempt(model, played).as_record()
    return {
        "against": copy.deepcopy(dict(against)),
        "method": METHOD,
        "comparison": comparison,
        "stats": lesson_stats(model.notes, played, comparison),
        "note": MEASURED_NOTE,
    }


def last_measured(record: Mapping[str, Any]) -> dict[str, Any] | None:
    """The last figures a lesson measured, for the snapshot (section 10, A122): ``{"round", "beat", "stats"}`` of the newest round
    that holds a measurement, which within a round is ``retry.measured``, else ``model.attempt_vs_model``, else
    ``attempt.measured`` (``beat`` names which); ``None`` when no round holds one. Derived from ``record`` alone, so nothing is
    kept, and the stats are a copy."""
    for item in reversed([item for item in record.get("rounds") or () if isinstance(item, Mapping)]):
        for beat, key in _MEASURED_AT:
            block = item.get(beat)
            measured = block.get(key) if isinstance(block, Mapping) else None
            stats = measured.get("stats") if isinstance(measured, Mapping) else None
            if isinstance(stats, Mapping):
                return {"round": item.get("round"), "beat": beat, "stats": copy.deepcopy(dict(stats))}
    return None


def _round(rounds: list[dict[str, Any]], number: int) -> dict[str, Any]:
    """The round of ``rounds`` numbered ``number``, which the caller has already copied."""
    for item in rounds:
        if item.get("round") == number:
            return item
    raise ValueError(f"the record has no round {number}")
