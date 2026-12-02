"""AD-1378 S2 -- what a finished beat is to the lesson record, as pure functions (L4b2b2, L4b2b3a, L4b2b3b1, L4b2b4;
contract section 5, A91, A94, A100 to A102, A110 to A124).

``lesson.py`` runs the lesson: its lock, its clock, the store and the order things happen in. This module holds what a finished
beat *means* for the record, as functions of plain dicts, the machine's ``Event`` and ``Transition`` and S0's and S1's own types:
which event a listen is (``listen_event``), the block a heard phrase becomes and how a repeat keeps the capture it replaces
(``listen_block``, ``with_listen``), which event a play is, by S0's own test of a silent one (``play_event``), the block a played
beat becomes and where it goes, with the verdict of a retry and the summary of the rounds (``play_block``, ``with_play``), where a
failure goes (``with_failure``), the sentence an earlier crew's lessons put in front of her first ``lesson.next``
(``first_beat_stored``, ``lesson_next``) and what a beat measures: the notes the record holds rebuilt as S1's types
(``played_notes``, ``heard_phrase``), the section 5 measured block (``measure``) and the last figure a lesson holds
(``last_measured``). The retention check's play is a beat like the others, but no round holds it: its block goes into the
record's ``retention`` block and its failures into that block's ``events`` (A91). Nothing here reads a clock, a mute or a file,
and no function changes an argument. It imports the machine, the four standard-library-only modules that measure and judge
(``probos.audio.hearing.compare`` and ``.features``, ``probos.skills.violin.progress`` and, for the level under which a play is
silent, ``probos.audio.expressive.protocol``, A111), and S0's and S1's other types for typing only, and nothing from the lesson
service or the routers.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Any

from probos.audio.expressive.protocol import SILENT_DBFS
from probos.audio.hearing.compare import compare_attempt
from probos.audio.hearing.features import HeardNote, HeardPhrase
from probos.skills.violin.lesson_state import Event, Transition
from probos.skills.violin.progress import lesson_stats

if TYPE_CHECKING:
    from probos.audio.expressive.host_client import PlayOutcome
    from probos.audio.floor import FloorGrant
    from probos.audio.hearing.compare import NoteRef
    from probos.audio.hearing.listener import ListenOutcome

# The keys of a round that hold a beat (section 5): a lesson that has none of them has stored nothing yet.
BEAT_KEYS = ("phrase", "model", "attempt", "retry")
# The beats she plays (section 4): the retention check's, which no round holds, and the attempt and the retry of a round.
PLAYED_BEATS = ("retention", "attempt", "retry")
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


def play_event(outcome: PlayOutcome | None, *, muted: bool, at: str | None) -> Event:
    """The machine event a finished play is (A115); ``muted`` is the one reading of the mute the completion made.

    A mute at the reading is ``play_failed`` with the status ``muted`` whatever else the play was. A play is a beat (``play_ok``)
    only when the host says ``played`` and the phrase is not silent, by S0's own test (``synth_phrase_tool``'s ``_settle``): a peak
    below ``SILENT_DBFS`` is ``silent``, and a peak the host did not measure is a played phrase, so the lesson and the take record
    agree. Everything else is ``play_failed``, with the status of ``outcome`` when that is a non-empty text (``busy``, ``timeout``
    and the rest of S0's ``PLAY_STATUSES``) and otherwise ``failed``, which is also what no ``outcome`` is (a cancelled call, or S0
    refusing before it played). ``reason`` is always ``None``: ``PlayOutcome.detail`` is never written, because a host's sentence
    can name a file. Never raises."""
    status = getattr(outcome, "status", None)
    if muted:
        return Event("play_failed", at=at, status="muted")
    if status == "played":
        peak = getattr(outcome, "peak_dbfs", None)
        silent = isinstance(peak, (int, float)) and peak < SILENT_DBFS
        return Event("play_failed", at=at, status="silent") if silent else Event("play_ok", at=at)
    return Event("play_failed", at=at, status=status if isinstance(status, str) and status else "failed")


def play_block(
    *,
    beat: str,
    take_id: str | None,
    record: str | None,
    notes: Sequence[NoteRef],
    measured: Mapping[str, Any] | None,
    recording: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """The block a played beat stores under its ``beat``: the ``retention`` check's play, or the ``attempt`` or the ``retry`` of a
    round (section 5, A90, A116; ``ValueError`` for any other): the take's ``take_id`` and the path of its ``record`` as they are
    (``None`` for a play that had no take, or whose record path could not be made), her ``notes`` as ``{"pitch", "start_s",
    "dur_s"}`` (what ``played_notes`` rebuilds, whether they are S0's ``Note`` objects or the ones the record holds) and copies of
    the ``measured`` block and the ``recording`` ref (``None`` for what the beat did not make). The attempt also holds
    ``remarks_take_id``, the take whose bound messages are the Captain's remarks on it (D13): its own. Nothing is changed in
    place."""
    if beat not in PLAYED_BEATS:
        raise ValueError(f"a played beat is stored as the retention, the attempt or the retry, not {beat!r}")
    block: dict[str, Any] = {
        "take_id": take_id,
        "record": record,
        "notes": [{"pitch": note.pitch, "start_s": note.start_s, "dur_s": note.dur_s} for note in notes],
        "measured": None if measured is None else copy.deepcopy(dict(measured)),
        "recording": None if recording is None else copy.deepcopy(dict(recording)),
    }
    if beat == "attempt":
        block["remarks_take_id"] = take_id
    return block


def with_play(
    record: Mapping[str, Any], transition: Transition, block: Mapping[str, Any], *, verdict: Mapping[str, Any] | None
) -> dict[str, Any]:
    """``record`` with a played beat stored (A123): ``block`` goes under the beat the transition names. A round's ``attempt`` or
    ``retry`` goes into the round that beat belongs to (for a retry, the round it has just closed); a retry also sets that round's
    ``verdict`` to a copy of ``verdict`` (``None`` when its take has no record to bind one to) and an attempt leaves the verdict
    alone. The ``summary`` then has its ``first_attempt`` (the figures of the lowest-numbered round whose attempt was measured) and
    its ``best_retry`` (the retry with the fewest ``note_errors``, then the smallest ``median_abs_onset_ms``, a figure that is
    missing counting last, then the lowest round) recomputed from the rounds, each a copy of the figures or ``None``, and keeps
    every other key. The ``retention`` check's beat (A124) is merged into the record's ``retention`` block, which keeps what it
    holds (``previous_lesson_id``, ``against``, ``given`` and the ``events`` of earlier failures) and takes the ``status`` the
    transition says, ``measured``; the verdict is ignored, as for the attempt, and the rounds and the ``summary`` are left as they
    are. Nothing is changed in place; a transition that is not the ``play_ok`` of the retention check, the attempt or the retry is
    a ``ValueError``, and so is a record whose ``retention`` is no mapping when the beat is the retention check's."""
    if transition.event != "play_ok" or transition.beat not in PLAYED_BEATS or transition.beat_round is None:
        raise ValueError(
            "a played beat is stored with the transition of a play_ok for the retention check, the attempt or the retry"
        )
    updated = copy.deepcopy(dict(record))
    if transition.beat == "retention":
        updated["retention"] = {**_retention(updated), **copy.deepcopy(dict(block)), "status": transition.retention}
        return updated
    item = _round(updated["rounds"], transition.beat_round)
    item[transition.beat] = copy.deepcopy(dict(block))
    if transition.beat == "retry":
        item["verdict"] = None if verdict is None else copy.deepcopy(dict(verdict))
    summary = updated.get("summary")
    updated["summary"] = {**(summary if isinstance(summary, Mapping) else {}), **_summary_of(updated["rounds"])}
    return updated


def with_failure(record: Mapping[str, Any], transition: Transition) -> dict[str, Any]:
    """``record`` with the machine's failure entry appended, as it is, to the ``events`` of the round the beat belongs to, or, for
    the retention check's play, which no round holds, to the ``events`` of the record's ``retention`` block (a failure changes no
    state, section 4; A91). A taken beat's ``not_kept`` recording is its ref and never an entry here. Nothing is changed in place;
    a transition with no failure is a ``ValueError``, and so is a record that lacks the round, or for a retention failure the
    ``retention`` mapping, the entry belongs in."""
    if transition.failure is None or transition.beat_round is None:
        raise ValueError("a failure is stored with the transition of a failed listen or play")
    updated = copy.deepcopy(dict(record))
    if transition.beat == "retention":
        retention = _retention(updated)
        updated["retention"] = {**retention, "events": [*(retention.get("events") or ()), copy.deepcopy(transition.failure)]}
        return updated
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
    ``attempt.measured`` (``beat`` names which). When no round holds one, the retention check's figure is it, as ``{"round": 0,
    "beat": "retention", "stats"}`` (round 0 is the retention stage, and a round's figure always wins); ``None`` when there is
    none. Derived from ``record`` alone, so nothing is kept, and the stats are a copy."""
    for item in reversed([item for item in record.get("rounds") or () if isinstance(item, Mapping)]):
        for beat, key in _MEASURED_AT:
            stats = _stats_in(item, beat, key)
            if stats is not None:
                return {"round": item.get("round"), "beat": beat, "stats": copy.deepcopy(dict(stats))}
    stats = _stats_in(record, "retention", "measured")
    return None if stats is None else {"round": 0, "beat": "retention", "stats": copy.deepcopy(dict(stats))}


def _stats_in(item: Mapping[str, Any], beat: str, key: str) -> Mapping[str, Any] | None:
    """The figures (``stats``) of the measured block that the ``beat`` block of a round (or, for ``retention``, of the record) keeps
    under ``key``, when it holds some."""
    block = item.get(beat)
    measured = block.get(key) if isinstance(block, Mapping) else None
    stats = measured.get("stats") if isinstance(measured, Mapping) else None
    return stats if isinstance(stats, Mapping) else None


def _measured_rounds(rounds: Sequence[Any], beat: str) -> list[tuple[int, Mapping[str, Any]]]:
    """``(round number, figures)`` of each round that holds measured figures in its ``beat`` block (the attempt or the retry)."""
    found = []
    for item in rounds:
        if not isinstance(item, Mapping):
            continue
        number, stats = item.get("round"), _stats_in(item, beat, "measured")
        if isinstance(number, int) and not isinstance(number, bool) and stats is not None:
            found.append((number, stats))
    return found


def _lowest_first(figure: Any) -> tuple[int, int | float]:
    """The place of one figure in an ordering where the lower is better and a figure that is missing, or is no number, counts last."""
    if isinstance(figure, (int, float)) and not isinstance(figure, bool) and figure == figure:  # a NaN is no figure
        return 0, figure
    return 1, 0


def _retry_rank(found: tuple[int, Mapping[str, Any]]) -> tuple[tuple[int, int | float], tuple[int, int | float], int]:
    """What the retries are ordered by (A123): the ``note_errors`` of one, then its ``median_abs_onset_ms``, then its round."""
    number, stats = found
    return _lowest_first(stats.get("note_errors")), _lowest_first(stats.get("median_abs_onset_ms")), number


def _summary_of(rounds: Sequence[Any]) -> dict[str, dict[str, Any] | None]:
    """The two figures a lesson's ``summary`` keeps of its rounds (A123), each a copy of the stats or ``None``: ``first_attempt``
    is the figures of the lowest-numbered round whose attempt was measured, and ``best_retry`` those of the retry that comes first
    by ``_retry_rank``."""
    first = min(_measured_rounds(rounds, "attempt"), key=lambda found: found[0], default=None)
    best = min(_measured_rounds(rounds, "retry"), key=_retry_rank, default=None)
    return {
        "first_attempt": None if first is None else copy.deepcopy(dict(first[1])),
        "best_retry": None if best is None else copy.deepcopy(dict(best[1])),
    }


def _round(rounds: list[dict[str, Any]], number: int) -> dict[str, Any]:
    """The round of ``rounds`` numbered ``number``, which the caller has already copied."""
    for item in rounds:
        if item.get("round") == number:
            return item
    raise ValueError(f"the record has no round {number}")


def _retention(record: Mapping[str, Any]) -> Mapping[str, Any]:
    """The retention block of ``record`` (the check's own, which no round holds), which the caller has already copied."""
    block = record.get("retention")
    if not isinstance(block, Mapping):
        raise ValueError("the record has no retention block")
    return block
