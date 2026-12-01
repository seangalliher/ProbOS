"""AD-1378 S2 L4b2b2, L4b2b3a and L4b2b3b1 (#1935): what a finished beat is to the lesson record, the pure functions of ``lesson_beats``
(contract section 5, A90, A93, A100 to A102, A115, A116, A122, A123, A128).

The heard material is S1's own: ``HeardPhrase`` built by ``segment`` from the fixture tracks of ``ad1378_hearing_tracks.json``
(its ``two_phrases`` track gives ``extra_phrases``), the ``ListenReply`` and ``ListenOutcome`` of the real modules, and the tool's
result as the real ``_Call.settle`` builds it, so a change of S1's shape fails here. The played material is S0's own: the
``PlayOutcome`` of the host client, the ``Note`` objects of a performed phrase (``_performed`` of S0's tests) and S0's own settlement
of a play for its take record. Every transition is the real ``LessonMachine``'s. What a beat measures is S1's own ``compare_attempt``
and S2's ``lesson_stats`` over those phrases; the notes she played are S0's ``Note`` objects or the ``PlayedNote`` objects rebuilt
from the record. The helpers at the top are shared with the service's tests.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import json
import math
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.host_client import PLAY_STATUSES, PlayOutcome, RecordingInfo
from probos.audio.expressive.phrase import Note
from probos.audio.expressive.protocol import SILENT_DBFS
from probos.audio.floor import FloorGrant
from probos.audio.hearing.compare import NoteRef, compare_attempt
from probos.audio.hearing.features import FrameTrack, HeardNote, HeardPhrase, segment
from probos.audio.hearing.listener import ListenOutcome
from probos.audio.hearing.protocol import ListenReply, RecordingFailed, RecordingWritten, ReplyAnalysis, ReplyWindow
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.skills.violin.lesson_beats import (
    EARLIER_CREW_SENTENCE,
    MEASURED_NOTE,
    METHOD,
    PlayedNote,
    first_beat_stored,
    heard_phrase,
    last_measured,
    lesson_next,
    listen_block,
    listen_event,
    measure,
    play_block,
    play_event,
    played_notes,
    with_failure,
    with_listen,
    with_play,
)
from probos.skills.violin.lesson_record import recording_ref
from probos.skills.violin.lesson_state import NEXT_SENTENCES, Event, LessonMachine, Transition
from probos.skills.violin.progress import lesson_stats
from probos.tools import hearing_tool

TRACKS = json.loads((Path(__file__).parent / "fixtures" / "ad1378_hearing_tracks.json").read_text(encoding="utf-8"))
LESSON = "lesson-20261201T030000Z-bbbbbbbb"
LABEL = "Twinkle, phrase 1"
AT = "2026-12-01T03:00:05Z"
SRC = Path(__file__).resolve().parents[1] / "src" / "probos"
# ListenOutcome.status: every one S1 reports other than ``ok`` (listener.LISTEN_STATUSES), and what the tool tells her for it.
FAILURES = (
    "busy", "muted", "shutdown", "timeout", "host_unavailable", "device_unavailable", "device_busy", "device_lost", "analysis_failed",
    "failed",
)


def frames_of(runs: list[list[Any]], hop_s: float = TRACKS["hop_s"]) -> FrameTrack:
    f0: list[Any] = []
    voiced: list[float] = []
    level: list[float] = []
    for count, hz, probability, rms in runs:
        f0 += [hz] * count
        voiced += [probability] * count
        level += [rms] * count
    return FrameTrack(hop_s, tuple(f0), tuple(voiced), tuple(level))


def heard_by(track: str) -> tuple[HeardPhrase, ...]:
    """The phrases S1's ``segment`` finds in a fixture track, uncapped."""
    data = TRACKS["tracks"][track]
    return segment(frames_of(data["runs"]), data["onsets_s"], gate_dbfs=TRACKS["gate_dbfs"])


def reply_of(track: str, recording: RecordingWritten | RecordingFailed | None) -> ListenReply:
    data = TRACKS["tracks"][track]
    return ListenReply(
        engine="librosa",
        engine_version="1.0.1",
        analysis=ReplyAnalysis("pyin+yin", 4096, 441, 44100, 175.0, 1760.0, 1.0),
        window=ReplyWindow(3.4, "phrase_end", 0.2, -71.3, -9.8, False, 0, TRACKS["gate_dbfs"]),
        frames=frames_of(data["runs"]),
        onsets_s=tuple(data["onsets_s"]),
        recording=recording,
    )


def listened(
    track: str = "open_a",
    *,
    recording: RecordingWritten | RecordingFailed | None = None,
    status: str = "ok",
    muted_during: bool = False,
    agent_id: str = "agent-ezri",
) -> SimpleNamespace:
    """What the listen hook hands ``complete_listen`` after one listen: ``outcome`` (S1's ``ListenOutcome``), ``phrases`` (the
    tool's own capped phrases, what her result reports) and ``result`` (the tool's output, built by the real ``_Call.settle``).
    A ``status`` other than ``ok`` is an outcome with no reply, and ``muted_during`` is S1's latch."""
    outcome = ListenOutcome(status) if status != "ok" else ListenOutcome("ok", reply=reply_of(track, recording), ended_by="phrase_end")
    call = hearing_tool._Call(
        agent_id=agent_id, control=SimpleNamespace(muted=lambda agent: False), enabled=True, listen_id="listen-1",
        input_label="Scarlett 2i2", input_read=True,
    )
    result, _ = call.settle(outcome, muted_during)
    phrases = hearing_tool._capped(heard_by(track))[0] if result["status"] == "heard" else ()
    return SimpleNamespace(outcome=outcome, result=result, phrases=phrases)


def machine_at(*events: str, retention: bool = False) -> LessonMachine:
    machine = LessonMachine(LESSON, retention=retention, phrase_label=LABEL)
    for kind in events:
        assert isinstance(machine.apply(Event(kind)), Transition)  # premise
    return machine


def transition_of(*events: str, then: str, **fields: Any) -> Transition:
    """The real machine's transition for ``then`` after ``events``."""
    machine = machine_at(*events)
    result = machine.apply(Event(then, at=AT, **fields))
    assert isinstance(result, Transition), result
    return result


def a_round(number: int = 1, **blocks: Any) -> dict[str, Any]:
    return {
        "round": number, "started_at": "2026-12-01T03:00:00Z", "ended_at": None, "completed": None, "closed_by": None,
        "events": [], **blocks,
    }


def a_record(*rounds: dict[str, Any], retention: dict[str, Any] | None = None, start_check: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "lesson_id": LESSON, "phrase_label": LABEL, "retention": retention, "start_check": start_check,
        "rounds": list(rounds) or [a_round()],
    }


def earlier_crews_check(*, lessons: int = 2, callsign: str | None = "Worf", **over: Any) -> dict[str, Any]:
    """A start check of a lesson on a phrase that only an earlier crew has had lessons on (``HistoryCheck.as_dict``'s keys)."""
    return {
        "ok": True, "findings": [], "previous": None, "lessons_on_phrase": 0, "retention_unavailable": None, "reconcile": {},
        "earlier_crews": {"lessons": lessons, "last_at": "2026-11-28T18:00:00Z", "last_date": "2026-11-28", "callsign": callsign},
        **over,
    }


REF = recording_ref(
    SimpleNamespace(recording_id="rec-20261201T030000Z-aaaaaaaa", kind="captain_instrument", seconds=0.01, sha256="ab" * 32,
                    removed_by_captain_at=None, pending_unlink=False)
)


# -- the machine event a finished listen is (A102) ----------------------------------------------------------------------------


def test_a_listen_is_a_beat_only_for_a_heard_result_an_ok_outcome_phrases_and_no_mute() -> None:
    good = listened()
    assert (good.result["status"], good.outcome.status, len(good.phrases)) == ("heard", "ok", 1)  # premise: the one that is a beat

    assert listen_event(good.outcome, good.result, good.phrases, muted=False, at=AT) == Event("listen_ok", at=AT)
    assert listen_event(good.outcome, good.result, good.phrases, muted=True, at=AT) == Event("muted_while_listening", at=AT)
    assert listen_event(good.outcome, good.result, (), muted=False, at=AT).kind == "listen_failed"  # heard, with no phrase to use
    assert listen_event(ListenOutcome("timeout"), good.result, good.phrases, muted=False, at=AT) == Event(
        "listen_failed", at=AT, status="timeout"
    )  # a heard result of an outcome that was not ok is no beat
    assert listen_event(good.outcome, {**good.result, "status": "nothing_heard"}, (), muted=False, at=AT).kind == "nothing_heard"


def test_the_tools_latch_is_muted_while_listening_whatever_phrases_and_outcome_say() -> None:
    latch = listened(recording=RecordingWritten("x.wav", 480, 44100, 1, 1500), muted_during=True)
    assert latch.outcome.status == "ok" and latch.result["reason"] == "muted_while_listening"  # premise: an ok outcome, a result without numbers
    # The very phrases the tool would have reported if it had not latched: phrases alone cannot tell, so the result decides.
    phrases = hearing_tool._capped(heard_by("open_a"))[0]
    assert phrases

    assert listen_event(latch.outcome, latch.result, phrases, muted=False, at=AT) == Event("muted_while_listening", at=AT)


def test_nothing_heard_is_its_own_event_and_carries_the_tools_reason() -> None:
    silent = listened("silence")
    assert (silent.outcome.status, silent.result["status"], silent.phrases) == ("ok", "nothing_heard", ())  # premise

    assert listen_event(silent.outcome, silent.result, silent.phrases, muted=False, at=AT) == Event(
        "nothing_heard", at=AT, reason="no_sound"
    )


@pytest.mark.parametrize("status", FAILURES)
def test_every_other_outcome_is_a_listen_failure_with_the_outcomes_status(status: str) -> None:
    refused = listened(status=status)
    assert refused.result["status"] == "not_listened"  # premise: the tool refused it

    event = listen_event(refused.outcome, refused.result, refused.phrases, muted=False, at=AT)

    if status == "muted":  # S1's kill on a mute: the tool says muted_while_listening, and so does the machine
        assert event == Event("muted_while_listening", at=AT)
    else:
        assert event == Event("listen_failed", at=AT, status=status, reason=refused.result["reason"])
    assert listen_event(refused.outcome, refused.result, refused.phrases, muted=True, at=AT).kind == "muted_while_listening"


def test_a_cancelled_call_or_a_refusal_before_the_listen_has_no_result_or_no_outcome_and_still_has_an_event() -> None:
    cancelled = listen_event(ListenOutcome("cancelled"), None, (), muted=False, at=AT)
    assert cancelled == Event("listen_failed", at=AT, status="cancelled")
    assert listen_event(None, None, (), muted=False, at=AT) == Event("listen_failed", at=AT, status="failed")
    assert listen_event(None, None, None, muted=False, at=AT) == Event("listen_failed", at=AT, status="failed")
    refused = {"status": "not_listened", "reason": "not_in_conversation"}  # S1 refusing before it listened: no outcome at all
    assert listen_event(None, refused, (), muted=False, at=AT) == Event(
        "listen_failed", at=AT, status="not_in_conversation", reason="not_in_conversation"
    )
    assert listen_event(None, None, (), muted=True, at=AT).kind == "muted_while_listening"


def test_an_ok_outcome_with_a_result_that_is_not_heard_never_reports_the_status_ok_as_a_failure() -> None:
    odd = listen_event(ListenOutcome("ok"), {"status": "not_listened", "reason": "analysis_failed"}, (), muted=False, at=AT)
    assert odd == Event("listen_failed", at=AT, status="analysis_failed", reason="analysis_failed")
    assert listen_event(ListenOutcome("ok"), {"status": "heard"}, (), muted=False, at=AT).status == "failed"


def test_every_event_listen_event_makes_is_one_the_machine_accepts_in_every_listening_state() -> None:
    outcomes = [listened(), listened("silence"), listened(status="timeout"), listened(muted_during=True)]
    for events in ((), ("listen_ok",), ("listen_ok", "play_ok"), ("listen_ok", "play_ok", "listen_ok")):
        for item in outcomes:
            for muted in (False, True):
                event = listen_event(item.outcome, item.result, item.phrases, muted=muted, at=AT)
                result = machine_at(*events).apply(event)
                assert isinstance(result, Transition), (events, event)
                assert result.beat in ("phrase", "model") and result.beat_round == 1


# -- the block a heard phrase becomes (A90, A101) ---------------------------------------------------------------------------------


def test_a_block_holds_the_tools_figures_as_reported_and_every_field_of_every_note_unrounded() -> None:
    item = listened()
    real = item.phrases[0].notes[0]
    assert real.cents != round(real.cents) and real.pitch_hz != round(real.pitch_hz, 2)  # premise: S1 measured more than it reports
    assert item.result["phrases"][0]["notes"][0]["cents"] == round(real.cents)  # and the tool rounds what it reports to her
    notes = (real, HeardNote("B4", 71, -12.3456789, 493.883301, 0.0, 0.7, 0.4, -19.5, "energy", "frame"))
    phrases = (HeardPhrase(real.start_s, 1.1, notes), heard_by("open_a")[0])
    result = {**item.result, "listen_id": "listen-7", "input": "Scarlett 2i2"}
    floor = FloorGrant("capture", "agent-ezri", "idle", True)

    block = listen_block(result, phrases, floor, REF)

    assert list(block) == ["listen_id", "heard", "measured_with", "window", "floor", "recording", "repeats", "earlier", "extra_phrases"]
    assert block["listen_id"] == "listen-7"
    assert block["heard"] == [dataclasses.asdict(note) for note in notes]  # every field, as heard
    assert [HeardNote(**note) for note in block["heard"]] == list(notes)  # so ``HeardNote(**d)`` rebuilds it exactly
    assert (block["heard"][0]["cents"], block["heard"][0]["pitch_hz"]) == (real.cents, real.pitch_hz)  # not the tool's rounding
    assert {"pitch_spread_cents", "timed_by"} <= set(block["heard"][0])  # the two section 5's list lacks (A90)
    assert (block["measured_with"], block["window"]) == (result["measured_with"], result["window"])
    assert block["floor"] == {"tts": "idle", "tts_started_during": True}
    assert (block["recording"], block["repeats"], block["earlier"], block["extra_phrases"]) == (REF, 0, [], 1)


def test_a_block_counts_the_phrases_beyond_the_first_and_uses_the_first_phrases_notes() -> None:
    both = listened("two_phrases")
    assert len(both.phrases) == 2  # premise: S1's own segmentation found two phrases

    block = listen_block(both.result, both.phrases, None, REF)

    assert block["extra_phrases"] == 1
    assert [note["note"] for note in block["heard"]] == [note.note for note in both.phrases[0].notes]
    assert listen_block(listened().result, listened().phrases, None, REF)["extra_phrases"] == 0


def test_a_block_without_a_grant_records_a_null_floor_and_shares_nothing_with_its_inputs() -> None:
    item = listened()
    result = copy.deepcopy(item.result)
    ref = dict(REF)

    block = listen_block(result, item.phrases, None, ref)

    assert block["floor"] is None
    block["window"]["captured_s"] = 99.0
    block["measured_with"]["engine"] = "changed"
    block["recording"]["status"] = "removed"
    assert result["window"]["captured_s"] != 99.0 and result["measured_with"]["engine"] != "changed" and ref["status"] == "kept"


# -- storing a beat, and keeping what it replaces (A101) -------------------------------------------------------------------------


def test_a_heard_listen_is_stored_under_the_beat_and_the_round_of_its_transition() -> None:
    item = listened()
    block = listen_block(item.result, item.phrases, None, REF)
    first = with_listen(a_record(a_round(1)), transition_of(then="listen_ok"), block)
    assert first["rounds"][0]["phrase"] == block and "model" not in first["rounds"][0]

    older = {"listen_id": "listen-old"}
    two_rounds = a_record(a_round(1, phrase=older, closed_by="retry", completed=True), a_round(2))
    stored = with_listen(two_rounds, transition_of("listen_ok", "play_ok", "listen_ok", "play_ok", then="listen_ok"), block)

    assert stored["rounds"][0]["phrase"] == older  # round 1 is not touched
    assert stored["rounds"][1]["phrase"] == block  # the beat belongs to round 2, the round the transition names
    assert [item["round"] for item in stored["rounds"]] == [1, 2]


def test_the_model_beat_is_a_listen_too_stored_under_model_whether_awaiting_the_model_or_the_retry() -> None:
    item = listened()
    block = listen_block(item.result, item.phrases, None, REF)
    machine = machine_at("listen_ok", "play_ok")
    first = machine.apply(Event("listen_ok", at=AT))
    assert isinstance(first, Transition) and (first.beat, first.state, first.replaced) == ("model", "awaiting_retry", False)
    record = a_record(a_round(1, phrase={"listen_id": "listen-1"}, attempt={"take_id": "t"}))

    stored = with_listen(record, first, block)

    assert stored["rounds"][0]["model"] == block
    assert stored["rounds"][0]["phrase"] == {"listen_id": "listen-1"} and stored["rounds"][0]["attempt"] == {"take_id": "t"}
    again = machine.apply(Event("listen_ok", at=AT))  # he repeats the correction: awaiting_retry listens again
    assert isinstance(again, Transition) and (again.beat, again.state, again.replaced) == ("model", "awaiting_retry", True)
    repeated = with_listen(stored, again, listen_block(item.result, item.phrases, None, {**REF, "recording_id": "rec-2"}))
    assert repeated["rounds"][0]["model"]["repeats"] == 1
    assert [earlier["recording"]["recording_id"] for earlier in repeated["rounds"][0]["model"]["earlier"]] == [REF["recording_id"]]


def test_a_repeat_keeps_the_capture_it_replaces_in_a_flat_earlier_list_and_counts_it() -> None:
    item = listened()
    machine = machine_at("listen_ok")  # awaiting_attempt: a listen here is he repeating the phrase
    record = a_record(a_round(1))
    refs = [{**REF, "recording_id": f"rec-{n}"} for n in range(4)]
    blocks = [listen_block({**item.result, "listen_id": f"listen-{n}"}, item.phrases, None, refs[n]) for n in range(4)]
    stored = with_listen(record, transition_of(then="listen_ok"), blocks[0])
    assert stored["rounds"][0]["phrase"]["repeats"] == 0

    for n in (1, 2, 3):
        repeat = machine.apply(Event("listen_ok", at=AT))
        assert isinstance(repeat, Transition) and repeat.replaced and repeat.beat == "phrase"  # premise: the machine says repeat
        stored = with_listen(stored, repeat, blocks[n])

    phrase = stored["rounds"][0]["phrase"]
    assert (phrase["listen_id"], phrase["recording"]["recording_id"], phrase["repeats"]) == ("listen-3", "rec-3", 3)
    assert [earlier["listen_id"] for earlier in phrase["earlier"]] == ["listen-0", "listen-1", "listen-2"]  # oldest first, and flat
    assert [earlier["recording"]["recording_id"] for earlier in phrase["earlier"]] == ["rec-0", "rec-1", "rec-2"]
    for earlier in phrase["earlier"]:
        assert not {"earlier", "repeats", "extra_phrases"} & set(earlier)  # an earlier capture holds none of the repeat bookkeeping
        assert {"listen_id", "heard", "measured_with", "window", "floor", "recording"} <= set(earlier)


def test_the_extra_phrases_of_the_capture_that_stands_are_its_own_and_an_earlier_ones_are_dropped() -> None:
    one, two = listened(), listened("two_phrases")
    machine = machine_at("listen_ok")
    stored = with_listen(a_record(), transition_of(then="listen_ok"), listen_block(two.result, two.phrases, None, REF))
    assert stored["rounds"][0]["phrase"]["extra_phrases"] == 1  # premise

    repeat = machine.apply(Event("listen_ok", at=AT))
    stored = with_listen(stored, repeat, listen_block(one.result, one.phrases, None, REF))

    assert stored["rounds"][0]["phrase"]["extra_phrases"] == 0
    assert "extra_phrases" not in stored["rounds"][0]["phrase"]["earlier"][0]


def test_storing_a_beat_changes_no_argument_and_shares_no_part_of_the_record_with_the_result() -> None:
    item = listened()
    block = listen_block(item.result, item.phrases, None, REF)
    record = a_record(a_round(1))
    before_record, before_block = copy.deepcopy(record), copy.deepcopy(block)

    stored = with_listen(record, transition_of(then="listen_ok"), block)

    assert record == before_record and block == before_block  # nothing was changed in place
    stored["rounds"][0]["phrase"]["window"]["captured_s"] = 99.0
    stored["rounds"][0]["events"].append("x")
    assert block == before_block and record == before_record


def test_only_a_listen_ok_transition_is_stored_as_a_beat_and_only_a_failure_as_an_event() -> None:
    block = listen_block(listened().result, listened().phrases, None, REF)
    failure = transition_of(then="nothing_heard")
    assert failure.failure is not None
    with pytest.raises(ValueError):
        with_listen(a_record(), failure, block)
    with pytest.raises(ValueError):
        with_listen(a_record(), transition_of(then="captain_next_round"), block)
    with pytest.raises(ValueError):
        with_failure(a_record(), transition_of(then="listen_ok"))
    with pytest.raises(ValueError):
        with_listen(a_record(a_round(2)), transition_of(then="listen_ok"), block)  # the record has no round 1


def test_a_failure_is_appended_as_the_machine_made_it_to_the_events_of_its_round() -> None:
    record = a_record(a_round(1, events=[{"at": "earlier", "beat": "phrase", "status": "timeout", "reason": None, "recording": None}]))
    transition = transition_of(then="nothing_heard", reason="no_sound")

    stored = with_failure(record, transition)

    assert stored["rounds"][0]["events"][-1] == {
        "at": AT, "beat": "phrase", "status": "nothing_heard", "reason": "no_sound", "recording": None,
    }
    assert stored["rounds"][0]["events"][-1] == transition.failure  # appended as it is
    assert [event["status"] for event in stored["rounds"][0]["events"]] == ["timeout", "nothing_heard"]
    assert len(record["rounds"][0]["events"]) == 1  # the argument is not changed
    assert "phrase" not in stored["rounds"][0]  # a failure stores no beat


def test_a_failure_of_a_later_beat_goes_to_the_events_of_its_own_round() -> None:
    record = a_record(a_round(1, closed_by="retry", completed=True), a_round(2))
    machine = machine_at("listen_ok", "play_ok", "listen_ok", "play_ok")  # round 2, awaiting_phrase
    failure = machine.apply(Event("listen_failed", at=AT, status="timeout"))
    assert isinstance(failure, Transition) and failure.beat_round == 2

    stored = with_failure(record, failure)

    assert stored["rounds"][0]["events"] == [] and [event["status"] for event in stored["rounds"][1]["events"]] == ["timeout"]


# -- D21-5: what an earlier crew's lessons put in front of her first sentence (A93, A100) ------------------------------------------


def test_a_first_lesson_on_a_phrase_only_an_earlier_crew_has_had_is_told_of_it_until_a_beat_is_stored() -> None:
    record = a_record(start_check=earlier_crews_check(lessons=2, callsign="Worf"))
    sentence = NEXT_SENTENCES["awaiting_phrase"]

    told = lesson_next(record, sentence)

    assert told == (
        "An earlier crew's Worf had 2 lessons on 'Twinkle, phrase 1', the last on 2026-11-28. Those are records of an earlier crew, "
        "not your memories; this is your first lesson on it. " + sentence
    )  # joined with one space
    assert lesson_next(a_record(start_check=earlier_crews_check(lessons=1)), sentence).startswith(
        "An earlier crew's Worf had 1 lesson on 'Twinkle, phrase 1', the last on"
    )  # one lesson, not "1 lessons"
    assert lesson_next(a_record(start_check=earlier_crews_check(callsign=None)), sentence).startswith("An earlier crew had 2 lessons on ")
    assert lesson_next(a_record(start_check=earlier_crews_check(callsign="")), sentence).startswith("An earlier crew had 2 lessons on ")


@pytest.mark.parametrize(
    "case",
    [
        "this_crew_has_a_previous_lesson",
        "a_newer_record_could_not_be_read",
        "no_earlier_crew_lesson",
        "a_phrase_beat_is_stored",
        "a_model_beat_is_stored",
        "an_attempt_is_stored",
        "a_retry_is_stored",
        "retention_was_measured",
        "no_start_check",
    ],
)
def test_the_earlier_crew_sentence_is_dropped_when_any_of_its_conditions_fails(case: str) -> None:
    sentence = NEXT_SENTENCES["awaiting_phrase"]
    control = a_record(start_check=earlier_crews_check())
    assert lesson_next(control, sentence) != sentence  # premise: the same record, with its conditions all true, is told

    record = {
        "this_crew_has_a_previous_lesson": a_record(start_check=earlier_crews_check(previous={"lesson_id": "lesson-x"})),
        "a_newer_record_could_not_be_read": a_record(start_check=earlier_crews_check(retention_unavailable="a newer record was unreadable")),
        "no_earlier_crew_lesson": a_record(start_check=earlier_crews_check(lessons=0)),
        "a_phrase_beat_is_stored": a_record(a_round(1, phrase={"listen_id": "listen-1"}), start_check=earlier_crews_check()),
        "a_model_beat_is_stored": a_record(a_round(1, model={"listen_id": "listen-1"}), start_check=earlier_crews_check()),
        "an_attempt_is_stored": a_record(a_round(1, attempt={"take_id": "t"}), start_check=earlier_crews_check()),
        "a_retry_is_stored": a_record(a_round(1, retry={"take_id": "t"}), start_check=earlier_crews_check()),
        "retention_was_measured": a_record(retention={"status": "measured"}, start_check=earlier_crews_check()),
        "no_start_check": a_record(),
    }[case]

    assert lesson_next(record, sentence) == sentence


def test_a_retention_that_is_not_measured_or_a_round_with_only_events_does_not_count_as_a_stored_beat() -> None:
    sentence = NEXT_SENTENCES["awaiting_phrase"]
    for retention in ({"status": "skipped"}, {"status": "pending"}, {"status": "not_applicable", "reason": "first lesson of this crew"}, None):
        record = a_record(a_round(1, events=[{"status": "timeout"}]), retention=retention, start_check=earlier_crews_check())
        assert not first_beat_stored(record)
        assert lesson_next(record, sentence) != sentence
    assert first_beat_stored(a_record(a_round(1), a_round(2, retry={"take_id": "t"})))  # in any round
    assert first_beat_stored(a_record(retention={"status": "measured"}))
    assert not first_beat_stored({"rounds": []}) and not first_beat_stored({})


def test_the_earlier_crew_sentence_is_decided_on_the_record_it_is_given_so_a_caller_decides_before_its_own_move() -> None:
    sentence = NEXT_SENTENCES["awaiting_attempt"]
    before = a_record(start_check=earlier_crews_check())
    after = with_listen(before, transition_of(then="listen_ok"), listen_block(listened().result, listened().phrases, None, REF))

    assert lesson_next(before, sentence) != sentence  # the block that stores the first beat still carries the sentence ...
    assert lesson_next(after, sentence) == sentence  # ... and the next one does not


def test_the_earlier_crew_sentence_template_claims_no_capability_and_has_no_unfilled_slot() -> None:
    assert _CAPABILITY_GAP_RE.search("I cannot hear that.")  # premise: the probe finds a capability gap where there is one
    sentence = NEXT_SENTENCES["awaiting_phrase"]
    for lessons in (1, 2, 40):
        for callsign in ("Worf", None):
            told = lesson_next(a_record(start_check=earlier_crews_check(lessons=lessons, callsign=callsign)), sentence)
            assert not _CAPABILITY_GAP_RE.search(told), told
            assert "{" not in told and "<" not in told and "}" not in told
    assert not _CAPABILITY_GAP_RE.search(EARLIER_CREW_SENTENCE.format(who="An earlier crew", count=2, plural="s", label=LABEL, date="2026-11-28"))


# -- what a beat measures (A90, A116, A122, A128) ----------------------------------------------------------------------------------


def a_stored_attempt(*notes: tuple[int, float, float]) -> dict[str, Any]:
    """An attempt block as ``complete_play`` will store it: only the notes of it matter here (``{"pitch", "start_s", "dur_s"}``)."""
    return {"take_id": "take-a", "notes": [{"pitch": pitch, "start_s": start, "dur_s": dur} for pitch, start, dur in notes]}


# The two-note phrase S1 hears in the ``slurred`` track (A4 then B4), and what she plays of it: right, one note wrong, one missed,
# one extra, and a different tempo.
MODEL = heard_by("slurred")[0]
RIGHT = ((69, 0.0, 0.5), (71, 0.5, 0.5))
WRONG_PITCH = ((69, 0.0, 0.5), (72, 0.5, 0.5))
MISSED = ((69, 0.0, 0.5),)
EXTRA = ((69, 0.0, 0.5), (71, 0.5, 0.5), (74, 1.0, 0.5))
SLOW = ((69, 0.0, 0.5), (71, 0.62, 0.5))
AGAINST = {"lesson_id": LESSON, "round": 1, "beat": "model", "listen_id": "listen-2"}


def as_s0_notes(played: tuple[tuple[int, float, float], ...]) -> list[Note]:
    """The notes S0's own ``Note`` holds for a phrase she plays: what ``complete_play`` will measure before they are stored."""
    return [Note(pitch, index, 1.0, 80, start, dur) for index, (pitch, start, dur) in enumerate(played)]


def test_a_stored_attempt_is_rebuilt_as_note_refs_and_what_is_missing_is_no_notes() -> None:
    rebuilt = played_notes(a_stored_attempt(*WRONG_PITCH))

    assert rebuilt == (PlayedNote(69, 0.0, 0.5), PlayedNote(72, 0.5, 0.5))
    assert all(isinstance(note, NoteRef) for note in rebuilt)  # S1's protocol: stored dicts would not satisfy it
    assert (rebuilt[1].pitch, rebuilt[1].start_s, rebuilt[1].dur_s) == (72, 0.5, 0.5)
    with pytest.raises(dataclasses.FrozenInstanceError):
        rebuilt[0].pitch = 70  # type: ignore[misc]
    assert played_notes({"notes": []}) == played_notes({}) == played_notes({"notes": None}) == played_notes(None) == ()  # nothing to measure
    assert played_notes("not a block") == ()  # type: ignore[arg-type]
    with pytest.raises(KeyError):  # a note that lacks a figure is the caller's to guard against, never a guess
        played_notes({"notes": [{"pitch": 69, "start_s": 0.0}]})
    record = a_record(a_round(1, attempt=a_stored_attempt(*RIGHT)))
    assert played_notes(record["rounds"][0]["attempt"]) == (PlayedNote(69, 0.0, 0.5), PlayedNote(71, 0.5, 0.5))  # as the record holds it


@pytest.mark.parametrize(
    ("track", "which"), [("open_a", 0), ("rebowed", 0), ("slurred", 0), ("blip", 0), ("two_phrases", 0), ("two_phrases", 1)]
)
def test_a_stored_heard_list_rebuilds_the_phrase_s1_segmented_exactly(track: str, which: int) -> None:
    phrase = heard_by(track)[which]
    stored = json.loads(json.dumps([dataclasses.asdict(note) for note in phrase.notes]))  # as lesson.json holds it: through JSON

    rebuilt = heard_phrase(stored)

    assert rebuilt == phrase  # every note, and ``start_s`` and ``end_s`` as ``segment`` derives them (A90, A101)
    assert (rebuilt.start_s, rebuilt.end_s) == (phrase.notes[0].start_s, phrase.notes[-1].start_s + phrase.notes[-1].dur_s)
    assert all(isinstance(note, HeardNote) for note in rebuilt.notes) and rebuilt.notes == phrase.notes


def test_a_list_that_is_not_a_heard_phrase_is_refused_and_the_rounded_fixture_notes_are_not_one() -> None:
    with pytest.raises(ValueError):
        heard_phrase([])  # a phrase holds at least one note
    note = dataclasses.asdict(MODEL.notes[0])
    with pytest.raises(TypeError):
        heard_phrase([{**note, "extra": 1}])  # a field S1's note does not have
    with pytest.raises(TypeError):
        heard_phrase([{key: value for key, value in note.items() if key != "timed_by"}])  # one it lacks
    # ``ad1378_s2_comparisons.json`` predates the two fields (A116): its heard notes are not ones ``HeardNote(**d)`` can rebuild.
    fixture = json.loads((Path(__file__).parent / "fixtures" / "ad1378_s2_comparisons.json").read_text(encoding="utf-8"))
    assert {"pitch_spread_cents", "timed_by"}.isdisjoint(fixture["phrase"]["heard"][0])  # premise
    with pytest.raises(TypeError):
        heard_phrase(fixture["phrase"]["heard"])


def test_a_measured_block_is_section_5s_and_the_same_for_s0_notes_and_for_notes_rebuilt_from_the_record() -> None:
    for played in (RIGHT, WRONG_PITCH, MISSED, EXTRA, SLOW):
        from_s0 = measure(MODEL, as_s0_notes(played), AGAINST)  # before the take is closed: S0's own objects
        from_record = measure(MODEL, played_notes(a_stored_attempt(*played)), AGAINST)  # later: rebuilt from what the record stored

        assert from_s0 == from_record
        assert list(from_s0) == ["against", "method", "comparison", "stats", "note"]  # section 5's keys, in its order
        comparison = compare_attempt(MODEL, as_s0_notes(played))  # S1's own answer, asked directly
        assert from_s0["comparison"] == comparison.as_record()  # unchanged: ``Comparison.as_record()``
        assert from_s0["stats"] == lesson_stats(MODEL.notes, as_s0_notes(played), comparison.as_record())
        assert list(from_s0["stats"]) == [
            "n_model", "wrong_notes", "missed", "extra", "note_errors", "note_accuracy", "median_abs_onset_ms", "max_abs_onset_ms",
            "tempo_ratio", "median_abs_ioi_error_pct", "median_abs_cents_incl_captain_intonation",
        ]
        assert json.loads(json.dumps(from_s0)) == from_s0  # plain JSON types only: it goes into lesson.json and a take record whole
    assert measure(MODEL, as_s0_notes(RIGHT), AGAINST)["against"] == AGAINST and measure(MODEL, as_s0_notes(RIGHT), AGAINST)["against"] is not AGAINST


def test_the_method_and_the_note_are_section_5s_words() -> None:
    block = measure(MODEL, as_s0_notes(RIGHT), AGAINST)

    assert block["method"] == METHOD == "probos.audio.hearing.compare v1"
    assert block["note"] == MEASURED_NOTE == "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error."


def test_a_measured_block_counts_the_wrong_the_missed_and_the_extra_note_and_the_tempo() -> None:
    def stats(played: tuple[tuple[int, float, float], ...]) -> dict[str, Any]:
        return measure(MODEL, as_s0_notes(played), AGAINST)["stats"]

    right, wrong, missed, extra, slow = stats(RIGHT), stats(WRONG_PITCH), stats(MISSED), stats(EXTRA), stats(SLOW)
    assert (right["n_model"], right["wrong_notes"], right["missed"], right["extra"], right["note_errors"], right["note_accuracy"]) == (2, 0, 0, 0, 0, 1.0)
    assert (wrong["wrong_notes"], wrong["missed"], wrong["extra"], wrong["note_errors"], wrong["note_accuracy"]) == (1, 0, 0, 1, 0.5)
    assert (missed["wrong_notes"], missed["missed"], missed["extra"], missed["note_errors"]) == (0, 1, 0, 1)
    assert (extra["wrong_notes"], extra["missed"], extra["extra"], extra["note_errors"]) == (0, 0, 1, 1)
    assert right["median_abs_onset_ms"] == pytest.approx(0.0, abs=1e-6) and slow["median_abs_onset_ms"] == pytest.approx(60.0, abs=1e-6)
    assert slow["note_errors"] == 0 and slow["tempo_ratio"] == pytest.approx(0.62 / 0.5)  # a slower line is no wrong note, only late ones


def test_measuring_changes_no_argument_and_the_block_shares_no_part_of_one() -> None:
    played, against = as_s0_notes(WRONG_PITCH), copy.deepcopy(AGAINST)
    before = (copy.deepcopy(MODEL), copy.deepcopy(played), copy.deepcopy(against))

    block = measure(MODEL, played, against)

    assert (MODEL, played, against) == before
    block["against"]["round"] = 99
    block["comparison"]["matched"].clear()
    assert against == AGAINST and measure(MODEL, played, against) == measure(MODEL, as_s0_notes(WRONG_PITCH), AGAINST)  # nor does a call keep any


def test_a_model_block_always_carries_attempt_vs_model_and_a_phrase_block_never_does() -> None:
    item = listened("slurred")
    figures = measure(item.phrases[0], as_s0_notes(WRONG_PITCH), AGAINST)

    phrase = listen_block(item.result, item.phrases, None, REF)
    model = listen_block(item.result, item.phrases, None, REF, beat="model", attempt_vs_model=figures)
    unmeasured = listen_block(item.result, item.phrases, None, REF, beat="model")

    assert "attempt_vs_model" not in phrase and list(phrase) == list(listen_block(item.result, item.phrases, None, REF, beat="phrase"))
    assert list(model) == [*phrase, "attempt_vs_model"]  # the last key of the block, after the repeat bookkeeping
    assert model["attempt_vs_model"] == figures and model["attempt_vs_model"] is not figures  # a copy: the block shares nothing with its input
    assert "attempt_vs_model" in unmeasured and unmeasured["attempt_vs_model"] is None  # A128: always there, None when there was nothing to measure
    assert {key: value for key, value in model.items() if key != "attempt_vs_model"} == phrase  # and every other field is the same
    machine = machine_at("listen_ok", "play_ok")
    stored = with_listen(a_record(a_round(1)), machine.apply(Event("listen_ok", at=AT)), model)
    assert stored["rounds"][0]["model"]["attempt_vs_model"] == figures


def stats_of(errors: Any, onset: Any, **more: Any) -> dict[str, Any]:
    return {"measured": {"stats": {"note_errors": errors, "median_abs_onset_ms": onset, **more}}}


def test_last_measured_is_the_newest_rounds_figures_and_within_a_round_the_retry_over_the_model_over_the_attempt() -> None:
    attempt, model, retry = stats_of(3, 40.0), {"attempt_vs_model": stats_of(2, 30.0)["measured"]}, stats_of(0, 10.0)
    assert last_measured(a_record(a_round(1))) is None and last_measured(a_record()) is None  # nothing measured yet

    only_attempt = last_measured(a_record(a_round(1, attempt=attempt)))
    assert only_attempt == {"round": 1, "beat": "attempt", "stats": attempt["measured"]["stats"]}
    with_model = last_measured(a_record(a_round(1, attempt=attempt, model=model)))
    assert (with_model["round"], with_model["beat"], with_model["stats"]["note_errors"]) == (1, "model", 2)
    with_retry = last_measured(a_record(a_round(1, attempt=attempt, model=model, retry=retry)))
    assert (with_retry["round"], with_retry["beat"], with_retry["stats"]["note_errors"]) == (1, "retry", 0)
    assert list(with_retry) == ["round", "beat", "stats"]
    assert last_measured(a_record(a_round(1, attempt=attempt, retry=retry))) == {"round": 1, "beat": "retry", "stats": retry["measured"]["stats"]}
    # A model block that measured nothing (``None``: no attempt notes) and an attempt or retry with no figures are passed over.
    assert last_measured(a_record(a_round(1, attempt=attempt, model={"attempt_vs_model": None}, retry={"measured": None}))) == only_attempt
    assert last_measured(a_record(a_round(1, attempt={"measured": None}, model={"attempt_vs_model": None}))) is None
    assert last_measured(a_record(a_round(1, attempt={"measured": {"stats": None}}))) is None


@pytest.mark.parametrize("bad", [[1, 2], "figures", 7, True], ids=["list", "string", "number", "boolean"])
def test_a_figures_block_that_is_no_mapping_is_no_figure_for_the_last_measured_figure_or_the_summary(bad: Any) -> None:
    attempt = stats_of(2, 30.0)
    bad_retry, bad_model = {"measured": {"stats": bad}}, {"attempt_vs_model": {"stats": bad}}

    skipped = last_measured(a_record(a_round(1, attempt=attempt, retry=bad_retry)))
    assert skipped == {"round": 1, "beat": "attempt", "stats": attempt["measured"]["stats"]}  # skipped, neither returned nor raised on
    assert last_measured(a_record(a_round(1, retry=bad_retry))) is None
    assert last_measured(a_record(a_round(1, attempt=attempt, model=bad_model))) == skipped
    assert last_measured(a_record(a_round(1, model=bad_model))) is None

    bad_rounds = (a_round(1, attempt={"measured": {"stats": bad}}), a_round(2, retry=bad_retry))
    summary = summary_after(*bad_rounds)
    assert (summary["first_attempt"], summary["best_retry"]) == (None, None)
    valid = summary_after(*bad_rounds, a_round(3, attempt=stats_of(1, 5.0, mark=3), retry=stats_of(0, 4.0, mark=3)))
    assert (valid["first_attempt"]["mark"], valid["best_retry"]["mark"]) == (3, 3)  # a bad block is no candidate


def test_last_measured_is_of_the_newest_round_that_holds_a_measurement_whatever_the_rounds_before_hold() -> None:
    first = a_round(1, attempt=stats_of(3, 40.0), retry=stats_of(1, 20.0), closed_by="retry", completed=True)
    second = a_round(2, attempt=stats_of(2, 35.0))
    third = a_round(3)  # the round that has just opened holds no figure yet

    figures = last_measured(a_record(first, second, third))

    assert (figures["round"], figures["beat"], figures["stats"]["note_errors"]) == (2, "attempt", 2)  # round 2's attempt beats round 1's retry
    assert last_measured(a_record(first, third))["round"] == 1 and last_measured(a_record(first, third))["beat"] == "retry"


def test_last_measured_hands_out_a_copy_and_reads_only_the_record() -> None:
    record = a_record(a_round(1, attempt=stats_of(3, 40.0, tempo_ratio=1.1)))
    before = copy.deepcopy(record)

    figures = last_measured(record)
    figures["stats"]["note_errors"] = 99

    assert record == before  # nothing was changed in the record, and no state is kept elsewhere: the same call answers the same
    assert last_measured(record)["stats"]["note_errors"] == 3 and last_measured(record) == last_measured(copy.deepcopy(record))


def hxi_measured_problem(item: Any) -> bool:
    """``isMeasured`` of ``lessonsApi.ts`` as the service tests port it: ``round`` a number, ``beat`` a string, ``stats`` an object whose
    ``note_errors`` and ``median_abs_onset_ms`` are each a number or null (or absent)."""
    def number(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float("inf")

    stats = item.get("stats") if isinstance(item, dict) else None
    return not (
        isinstance(item, dict) and number(item.get("round")) and isinstance(item.get("beat"), str) and isinstance(stats, dict)
        and all(key not in stats or stats[key] is None or number(stats[key]) for key in ("note_errors", "median_abs_onset_ms"))
    )


def test_what_a_real_measurement_gives_the_snapshot_passes_the_hxis_field_rules_whether_a_figure_is_null_or_not() -> None:
    assert hxi_measured_problem({"round": 1, "beat": "attempt", "stats": {"note_errors": "3"}})  # premise: the port refuses what it should
    assert hxi_measured_problem({"round": "1", "beat": "attempt", "stats": {}}) and hxi_measured_problem({"round": 1, "beat": 2, "stats": {}})
    for played in (RIGHT, WRONG_PITCH, MISSED, EXTRA, SLOW):
        measured = measure(MODEL, as_s0_notes(played), AGAINST)
        for beat, key in (("attempt", "measured"), ("model", "attempt_vs_model"), ("retry", "measured")):
            figures = last_measured(a_record(a_round(1, **{beat: {key: measured}})))
            assert figures is not None and figures["beat"] == beat and not hxi_measured_problem(figures)
    one_matched = measure(MODEL, as_s0_notes(MISSED), AGAINST)  # one matched note: the figures that need two are null
    assert one_matched["stats"]["median_abs_ioi_error_pct"] is None and one_matched["stats"]["tempo_ratio"] is None
    nothing_matched = measure(MODEL, [], AGAINST)  # nothing played at all: no onset to take a median of
    assert nothing_matched["stats"]["median_abs_onset_ms"] is None and nothing_matched["stats"]["note_errors"] == 2
    for measured in (one_matched, nothing_matched):
        figures = last_measured(a_record(a_round(1, attempt={"measured": measured})))
        assert figures is not None and not hxi_measured_problem(figures)


# -- the play beat: its event, its block and where it is stored (A115, A116, A123) ---------------------------------------------------

DETAIL = "no space left on C:\\Users\\Captain\\lesson-recordings\\rec.wav"  # a host's sentence can name a file: the lesson never writes it
PLAY_BEATS = {"retention_check": "retention", "awaiting_attempt": "attempt", "awaiting_retry": "retry"}  # state -> the beat a play is for


def a_play(status: str = "played", peak_dbfs: float | None = -14.2, **more: Any) -> PlayOutcome:
    """The ``PlayOutcome`` S0's client answers: a played phrase with a peak unless said otherwise, and a detail that names a file."""
    return PlayOutcome(status, played_s=4.25, peak_dbfs=peak_dbfs, detail=DETAIL, **more)


def a_machine_asked_to_play(state: str) -> LessonMachine:
    events = {"retention_check": (), "awaiting_attempt": ("listen_ok",), "awaiting_retry": ("listen_ok", "play_ok", "listen_ok")}[state]
    machine = machine_at(*events, retention=state == "retention_check")
    assert machine.state == state  # premise
    return machine


@pytest.mark.parametrize(
    ("outcome", "muted", "kind", "status"),
    [
        pytest.param(a_play(), False, "play_ok", None, id="played"),
        pytest.param(a_play(peak_dbfs=None), False, "play_ok", None, id="played_with_no_peak_measured"),
        pytest.param(a_play(peak_dbfs=0.0), False, "play_ok", None, id="played_at_full_scale"),
        pytest.param(a_play(peak_dbfs=-70.0), False, "play_ok", None, id="played_at_the_silence_level_itself"),
        pytest.param(a_play(peak_dbfs=-70.0001), False, "play_failed", "silent", id="played_just_under_the_silence_level"),
        pytest.param(a_play(peak_dbfs=float("-inf")), False, "play_failed", "silent", id="played_with_no_signal_at_all"),
        pytest.param(a_play(peak_dbfs=float("nan")), False, "play_ok", None, id="played_with_a_peak_that_is_not_a_number"),
        pytest.param(a_play(peak_dbfs=-80), False, "play_failed", "silent", id="played_with_an_integer_peak_under_the_silence_level"),
        pytest.param(a_play(peak_dbfs=-70), False, "play_ok", None, id="played_with_an_integer_peak_at_the_silence_level"),
        pytest.param(a_play(peak_dbfs=0), False, "play_ok", None, id="played_with_an_integer_peak_at_full_scale"),
        pytest.param(a_play("busy", None), False, "play_failed", "busy", id="busy"),
        pytest.param(None, False, "play_failed", "failed", id="no_outcome"),
        pytest.param(a_play(), True, "play_failed", "muted", id="muted_after_a_played_phrase"),
        pytest.param(a_play(peak_dbfs=-90.0), True, "play_failed", "muted", id="muted_after_a_silent_one"),
        pytest.param(a_play("timeout", None), True, "play_failed", "muted", id="muted_after_a_timeout"),
        pytest.param(None, True, "play_failed", "muted", id="muted_with_no_outcome"),
    ],
)
def test_a_play_is_a_beat_only_when_it_was_played_not_silent_and_not_muted(
    outcome: PlayOutcome | None, muted: bool, kind: str, status: str | None
) -> None:
    event = play_event(outcome, muted=muted, at=AT)

    assert (event.kind, event.status, event.at) == (kind, status, AT)
    assert event.reason is None and event.recording is None  # PlayOutcome.detail is never written, and no ref rides an event


@pytest.mark.parametrize("state", list(PLAY_BEATS))
@pytest.mark.parametrize("status", PLAY_STATUSES)
def test_every_status_s0_reports_is_an_event_the_machine_accepts_wherever_a_play_is_asked_for(status: str, state: str) -> None:
    outcome = a_play(status, peak_dbfs=-14.2 if status == "played" else None, recording=RecordingInfo(error="write_failed", detail=DETAIL))
    assert "no space left" in repr(outcome)  # premise: the outcome holds the host's sentence, so its absence below means something
    event = play_event(outcome, muted=False, at=AT)
    machine = a_machine_asked_to_play(state)

    transition = machine.apply(event)

    assert isinstance(transition, Transition)  # the machine takes it: a refusal would be a play the lesson could not record
    assert (event.kind, event.status) == (("play_ok", None) if status == "played" else ("play_failed", status))
    assert (event.reason, event.recording) == (None, None) and "no space left" not in repr(event)  # a host's sentence can name a file
    assert transition.beat == PLAY_BEATS[state]
    if status == "played":
        assert transition.failure is None and machine.state != state
    else:  # a failure changes no state: it is one entry in the round's events, with S0's own status and no reason
        assert machine.state == state
        assert transition.failure == {"at": AT, "beat": PLAY_BEATS[state], "status": status, "reason": None, "recording": None}


async def test_a_play_is_silent_exactly_where_s0s_own_settlement_says_so_so_the_lesson_and_the_take_record_agree() -> None:
    from probos.tools.synth_phrase_tool import _settle
    from tests.test_ad1378_s0_practice_record import HOST, _performed

    assert SILENT_DBFS == -70.0  # premise: the boundary of the cases above is S0's
    phrase, _, performance = _performed()
    peaks = [
        None, 0.0, -14.2, -69.9999, math.nextafter(SILENT_DBFS, math.inf), SILENT_DBFS, math.nextafter(SILENT_DBFS, -math.inf), -70.0001, -120.0,
        float("-inf"), -80, -70, -60, 0,
    ]
    seen = set()
    for status in PLAY_STATUSES:
        for peak in peaks:
            outcome = a_play(status, peak_dbfs=peak)
            answer, _ = await _settle(None, None, phrase, performance, HOST, outcome)  # with no take: nothing is written, the answer is made
            event = play_event(outcome, muted=False, at=AT)
            assert (event.kind == "play_ok") == (answer["status"] == "played"), (status, peak)
            if event.kind == "play_failed":
                assert answer["status"] == "not_played" and event.status == answer["reason"], (status, peak)
            seen.add((event.kind, event.status))
    assert seen == {("play_ok", None), ("play_failed", "silent"), *(("play_failed", status) for status in PLAY_STATUSES if status != "played")}


@pytest.mark.parametrize(
    "outcome",
    [
        None, SimpleNamespace(), SimpleNamespace(status=None), SimpleNamespace(status=""), SimpleNamespace(status=5),
        SimpleNamespace(status=["played"]), object(),
    ],
    ids=["none", "no_status", "status_none", "status_empty", "status_number", "status_list", "not_an_outcome"],
)
def test_no_outcome_or_a_status_that_is_not_text_is_a_failed_play_and_the_mute_still_wins(outcome: Any) -> None:
    event = play_event(outcome, muted=False, at=AT)

    assert (event.kind, event.status, event.reason) == ("play_failed", "failed", None)
    assert play_event(outcome, muted=True, at=None) == Event("play_failed", status="muted")


def test_a_played_phrase_whose_peak_is_missing_or_no_number_is_never_a_reason_to_raise() -> None:
    for peak in ("loud", [1.0], object()):  # S0's decode never lets these through: the event is still total
        assert play_event(SimpleNamespace(status="played", peak_dbfs=peak), muted=False, at=AT).kind in ("play_ok", "play_failed")
    assert play_event(SimpleNamespace(status="played"), muted=False, at=AT).kind == "play_ok"  # an outcome with no peak at all


def a_played(beat: str, stats: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    """The block of a played ``beat`` as ``complete_play`` will store it, with ``stats`` as the figures it measured."""
    measured = None if stats is None else {"stats": stats}
    fields = {"take_id": f"take-{beat}", "record": f"creative/Ezri/music-take-{beat}.md", "notes": as_s0_notes(RIGHT), "measured": measured, "recording": REF}
    return play_block(beat=beat, **{**fields, **over})


def test_a_played_blocks_keys_are_section_5s_for_each_beat_and_the_attempt_alone_holds_remarks_take_id() -> None:
    measured = measure(MODEL, as_s0_notes(WRONG_PITCH), AGAINST)
    made = {
        "take_id": "take-a", "record": "creative/Ezri/music-take-20261201T030000Z-aaaaaaaa.md", "notes": as_s0_notes(WRONG_PITCH),
        "measured": measured, "recording": REF,
    }

    attempt, retry = play_block(beat="attempt", **made), play_block(beat="retry", **made)

    assert list(attempt) == ["take_id", "record", "notes", "measured", "recording", "remarks_take_id"]
    assert list(retry) == ["take_id", "record", "notes", "measured", "recording"]  # the retry's verdict is the round's, not the block's
    assert attempt["remarks_take_id"] == attempt["take_id"] == "take-a"  # the take whose bound messages are his remarks on it: its own
    assert {key: value for key, value in attempt.items() if key != "remarks_take_id"} == retry
    assert attempt["notes"] == [{"pitch": 69, "start_s": 0.0, "dur_s": 0.5}, {"pitch": 72, "start_s": 0.5, "dur_s": 0.5}]
    assert (attempt["measured"], attempt["recording"], attempt["record"]) == (measured, REF, made["record"])
    assert json.loads(json.dumps(attempt)) == attempt  # plain JSON types only: it goes into lesson.json whole


def test_a_play_that_had_no_take_no_figures_or_no_recording_stores_none_for_each() -> None:
    nothing = {"take_id": None, "record": None, "notes": (), "measured": None, "recording": None}

    assert play_block(beat="retry", **nothing) == {"take_id": None, "record": None, "notes": [], "measured": None, "recording": None}
    attempt = play_block(beat="attempt", **nothing)
    assert attempt["remarks_take_id"] is None and list(attempt)[-1] == "remarks_take_id"


@pytest.mark.parametrize("beat", ["phrase", "model", "", "Attempt", "Retention"])
def test_only_the_retention_the_attempt_and_the_retry_have_a_played_block(beat: str) -> None:
    # L4b2b4 (A124): the retention check's play has a block too, so "retention" is no longer refused here (its block is pinned below).
    with pytest.raises(ValueError):
        play_block(beat=beat, take_id="take-a", record=None, notes=(), measured=None, recording=None)


def test_a_played_block_shares_nothing_with_what_it_was_made_from_and_changes_none_of_it() -> None:
    measured, recording, notes = measure(MODEL, as_s0_notes(WRONG_PITCH), AGAINST), copy.deepcopy(REF), as_s0_notes(WRONG_PITCH)
    before = (copy.deepcopy(measured), copy.deepcopy(recording), copy.deepcopy(notes))

    block = play_block(beat="retry", take_id="take-b", record="creative/x.md", notes=notes, measured=measured, recording=recording)

    assert (measured, recording, notes) == before
    measured["stats"]["note_errors"], recording["status"] = 99, "removed"  # a change made afterwards to what it was made from
    assert block["measured"]["stats"]["note_errors"] == before[0]["stats"]["note_errors"] and block["recording"] == before[1]
    block["measured"]["comparison"]["matched"].clear()  # and a change made to the block
    block["recording"]["status"] = "pending_unlink"
    block["notes"].clear()
    assert (measured["comparison"], notes) == (before[0]["comparison"], before[2])


@pytest.mark.parametrize(
    "kind", ["s0_note", "played_note", "any_object_with_the_three_fields"]
)
def test_the_notes_of_a_block_are_the_same_whatever_note_ref_they_were_made_from(kind: str) -> None:
    s0 = as_s0_notes(WRONG_PITCH)
    made = {
        "s0_note": s0,
        "played_note": [PlayedNote(note.pitch, note.start_s, note.dur_s) for note in s0],
        "any_object_with_the_three_fields": [SimpleNamespace(pitch=note.pitch, start_s=note.start_s, dur_s=note.dur_s, more=1) for note in s0],
    }[kind]

    block = play_block(beat="attempt", take_id="take-a", record=None, notes=made, measured=None, recording=None)

    assert block["notes"] == [{"pitch": 69, "start_s": 0.0, "dur_s": 0.5}, {"pitch": 72, "start_s": 0.5, "dur_s": 0.5}]  # three fields, no more
    assert played_notes(block) == (PlayedNote(69, 0.0, 0.5), PlayedNote(72, 0.5, 0.5))


@pytest.mark.parametrize(
    ("track", "which"), [("open_a", 0), ("rebowed", 0), ("slurred", 0), ("blip", 0), ("two_phrases", 0), ("two_phrases", 1)]
)
def test_notes_stored_in_a_played_block_read_back_and_measure_as_s0s_own_notes_do(track: str, which: int) -> None:
    from tests.test_ad1378_s0_practice_record import _performed

    phrase, _, _ = _performed()
    s0_notes = phrase.notes  # what S0's take measured: the ``Note`` objects of the phrase it performed
    model = heard_by(track)[which]
    assert isinstance(s0_notes[0], Note) and len(s0_notes) == 5  # premise
    direct = measure(model, s0_notes, AGAINST)
    assert direct["stats"]["n_model"] == len(model.notes) and direct["stats"]["note_errors"] > 0  # premise: a measurement with something in it

    block = play_block(beat="attempt", take_id="take-a", record=None, notes=s0_notes, measured=direct, recording=None)
    stored = json.loads(json.dumps(block))  # as lesson.json holds it, and as a later completion reads it
    rebuilt = played_notes(stored)

    assert [(note.pitch, note.start_s, note.dur_s) for note in rebuilt] == [(note.pitch, note.start_s, note.dur_s) for note in s0_notes]
    assert measure(model, rebuilt, AGAINST) == direct == stored["measured"]  # the same block, from the notes the record holds


def a_play_ok(beat: str, round_: int) -> Transition:
    """The machine's ``play_ok`` for ``beat`` of ``round_``: the retry closes its round and opens the next."""
    if beat == "attempt":
        return Transition("play_ok", "awaiting_attempt", "awaiting_model", round_, beat="attempt", beat_round=round_)
    return Transition("play_ok", "awaiting_retry", "awaiting_phrase", round_ + 1, beat="retry", beat_round=round_, round_closed="retry")


def test_a_played_attempt_is_stored_under_attempt_in_the_round_of_its_transition_and_leaves_the_verdict_alone() -> None:
    assert a_play_ok("attempt", 1) == transition_of("listen_ok", then="play_ok")  # premise: the machine's own transition
    transition = transition_of("listen_ok", then="play_ok")
    record = {**a_record(a_round(1, phrase={"listen_id": "listen-1"}), a_round(2)), "summary": {"rounds_completed": 0}}
    figures = measure(MODEL, as_s0_notes(WRONG_PITCH), AGAINST)
    block = play_block(beat="attempt", take_id="take-a", record="creative/x.md", notes=as_s0_notes(WRONG_PITCH), measured=figures, recording=REF)

    stored = with_play(record, transition, block, verdict={"take_id": "take-a", "status": "pending"})

    assert stored["rounds"][0]["attempt"] == block and stored["rounds"][0]["attempt"] is not block
    assert stored["rounds"][0]["phrase"] == {"listen_id": "listen-1"} and stored["rounds"][1] == record["rounds"][1]  # nothing else moved
    assert "verdict" not in stored["rounds"][0]  # only a retry has a verdict: the attempt's take is the remarks', not the round's
    assert stored["summary"] == {"rounds_completed": 0, "first_attempt": block["measured"]["stats"], "best_retry": None}


def test_a_played_retry_is_stored_in_the_round_it_closed_with_the_verdict_it_is_given_as_a_copy() -> None:
    assert a_play_ok("retry", 1) == transition_of("listen_ok", "play_ok", "listen_ok", then="play_ok")  # premise: the machine's own
    transition = transition_of("listen_ok", "play_ok", "listen_ok", then="play_ok")
    assert (transition.beat, transition.beat_round, transition.round) == ("retry", 1, 2)  # premise: it belongs to round 1, and round 2 opens
    closed = a_round(1, attempt=stats_of(1, 20.0), ended_at=AT, completed=True, closed_by="retry")
    record = a_record(closed, a_round(2))
    block = a_played("retry", {"note_errors": 0, "median_abs_onset_ms": 5.0})
    verdict = {"take_id": "take-retry", "status": "pending"}

    stored = with_play(record, transition, block, verdict=verdict)

    first, second = stored["rounds"]
    assert first["retry"] == block and first["verdict"] == verdict and first["verdict"] is not verdict
    assert (first["closed_by"], first["completed"]) == ("retry", True)  # the round the retry closed is the one it goes into
    assert "retry" not in second and "verdict" not in second  # and not the round it opened
    verdict["status"] = "bound"
    assert first["verdict"]["status"] == "pending"  # a copy: the caller's later change does not reach the record
    assert stored["summary"]["best_retry"] == {"note_errors": 0, "median_abs_onset_ms": 5.0}


def test_a_retry_whose_take_has_no_record_stores_a_verdict_of_none_and_not_none_of_the_keys() -> None:
    stored = with_play(a_record(a_round(1), a_round(2)), a_play_ok("retry", 1), a_played("retry", record=None), verdict=None)

    assert "verdict" in stored["rounds"][0] and stored["rounds"][0]["verdict"] is None  # the key is there: a verdict without a path is not pending
    assert stored["rounds"][0]["retry"]["record"] is None


@pytest.mark.parametrize(
    "transition",
    [
        pytest.param(transition_of(then="listen_ok"), id="a_listen"),
        pytest.param(transition_of("listen_ok", then="play_failed", status="busy"), id="a_failed_play"),
        pytest.param(transition_of("listen_ok", then="captain_next_round"), id="a_control"),
        pytest.param(Transition("play_ok", "awaiting_attempt", "awaiting_model", 1, beat="attempt", beat_round=None), id="no_round"),
        pytest.param(Transition("play_ok", "awaiting_attempt", "awaiting_model", 1, beat=None, beat_round=1), id="no_beat"),
        pytest.param(Transition("play_ok", "awaiting_phrase", "awaiting_attempt", 1, beat="phrase", beat_round=1), id="the_phrase_beat"),
    ],
)
def test_only_the_play_ok_of_the_attempt_or_the_retry_is_stored_as_a_played_beat(transition: Transition) -> None:
    record = a_record(a_round(1), a_round(2))
    before = copy.deepcopy(record)

    with pytest.raises(ValueError):
        with_play(record, transition, a_played("attempt"), verdict=None)

    assert record == before


PREVIOUS = "lesson-20261130T180000Z-aaaaaaaa"
PENDING = {  # the retention block a lesson holds while its check is open (A91): the events are the check's own, no round holds them
    "status": "pending", "previous_lesson_id": PREVIOUS, "against": {"lesson_id": PREVIOUS, "round": 1, "beat": "model"},
    "given": "phrase label only", "events": [],
}


def a_check(*events: dict[str, Any], **retention: Any) -> dict[str, Any]:
    """A record in its retention check: the pending block, holding the failures given, and no round (round 0 is no round)."""
    return {
        "lesson_id": LESSON, "phrase_label": LABEL, "start_check": None, "rounds": [],
        "retention": {**PENDING, "events": list(events), **retention},
        "summary": {"rounds_completed": 0, "first_attempt": None, "best_retry": None},
    }


def a_retention_play(kind: str = "play_ok", **fields: Any) -> Transition:
    """The real machine's transition for the retention check's play: its ``play_ok`` (round 1 opens, ``retention`` is ``measured``) or a
    failure (the check stays open, in round 0)."""
    result = machine_at(retention=True).apply(Event(kind, at=AT, **fields))
    assert isinstance(result, Transition) and (result.beat, result.beat_round) == ("retention", 0)  # premise
    return result


A_FAILURE = {"at": "earlier", "beat": "retention", "status": "busy", "reason": None, "recording": None}


def test_a_played_retention_block_holds_a_plays_keys_and_no_remarks_take_id() -> None:
    measured = measure(MODEL, as_s0_notes(WRONG_PITCH), AGAINST)
    made = {
        "take_id": "take-r", "record": "creative/Ezri/music-take-20261201T030000Z-aaaaaaaa.md", "notes": as_s0_notes(WRONG_PITCH),
        "measured": measured, "recording": REF,
    }

    block = play_block(beat="retention", **made)

    assert list(block) == ["take_id", "record", "notes", "measured", "recording"]  # a retry's keys: the attempt's remarks and a round's verdict are not the check's
    assert block == play_block(beat="retry", **made) and "remarks_take_id" not in block
    assert (block["measured"], block["recording"]) == (measured, REF) and block["measured"] is not measured
    assert json.loads(json.dumps(block)) == block  # plain JSON types only: it goes into lesson.json whole
    nothing = play_block(beat="retention", take_id=None, record=None, notes=(), measured=None, recording=None)
    assert nothing == {"take_id": None, "record": None, "notes": [], "measured": None, "recording": None}  # a play with no take, no figure and no file


def test_a_play_of_the_retention_check_is_merged_into_the_retention_block_and_into_no_round() -> None:
    # L4b2b4 (A124) replaces "is no round's beat and is refused": the retention check's play_ok is stored now, in the retention block.
    transition = a_retention_play()
    assert (transition.state, transition.round, transition.retention) == ("awaiting_phrase", 1, "measured")  # premise
    figures = measure(MODEL, as_s0_notes(RIGHT), AGAINST)
    block = play_block(beat="retention", take_id="take-r", record="creative/x.md", notes=as_s0_notes(RIGHT), measured=figures, recording=REF)
    # a round that holds a measured attempt, and a summary that does not say so yet: only the attempt's and the retry's play makes it follow
    record = {**a_check(A_FAILURE), "rounds": [a_round(1, attempt=stats_of(2, 30.0))]}
    before = copy.deepcopy((record, block))

    stored = with_play(record, transition, block, verdict={"take_id": "take-r", "status": "pending"})

    assert stored["retention"] == {**PENDING, "status": "measured", "events": [A_FAILURE], **block}  # what the block held is kept, with the beat and the transition's status
    assert list(stored["retention"]) == [*PENDING, *block]  # the status keeps its place
    assert (stored["rounds"], stored["summary"]) == (record["rounds"], record["summary"]) and stored["summary"]["first_attempt"] is None
    assert "verdict" not in stored["retention"] and all("verdict" not in item for item in stored["rounds"])  # ignored, as for the attempt
    assert {key: value for key, value in stored.items() if key != "retention"} == {key: value for key, value in record.items() if key != "retention"}
    assert (record, block) == before  # nothing is changed in place
    stored["retention"]["measured"]["stats"]["note_errors"] = 99
    stored["retention"]["notes"].clear()
    stored["retention"]["events"].append("x")
    assert (record, block) == before  # and nothing is shared with the result
    assert with_play(a_check(), transition, block, verdict=None)["rounds"] == []  # the beat needs no round: round 0 is none


@pytest.mark.parametrize("retention", [None, "pending", ["pending"], 7], ids=["none", "text", "list", "number"])
def test_a_record_with_no_retention_block_takes_neither_the_retention_play_nor_its_failure(retention: Any) -> None:
    record = {**a_check(), "retention": retention}
    block = play_block(beat="retention", take_id=None, record=None, notes=(), measured=None, recording=None)
    before = copy.deepcopy(record)

    with pytest.raises(ValueError):
        with_play(record, a_retention_play(), block, verdict=None)
    with pytest.raises(ValueError):
        with_failure(record, a_retention_play("play_failed", status="busy"))

    assert record == before
    without = {key: value for key, value in a_check().items() if key != "retention"}  # a record with no such key at all
    with pytest.raises(ValueError):
        with_play(without, a_retention_play(), block, verdict=None)
    with pytest.raises(ValueError):
        with_failure(without, a_retention_play("play_failed", status="busy"))


def test_a_failure_of_the_retention_check_is_appended_to_the_retention_blocks_events_and_to_no_round() -> None:
    record = a_check(A_FAILURE)
    transition = a_retention_play("play_failed", status="timeout")
    assert (transition.state, transition.round, transition.failure["status"]) == ("retention_check", 0, "timeout")  # premise: the check stays open
    snapshot = copy.deepcopy(transition.failure)  # what the machine said, before anything is stored
    before = copy.deepcopy(record)  # and the argument as it was: ``a_check(A_FAILURE)`` would share the entry it is compared on

    stored = with_failure(record, transition)

    assert stored["retention"] == {**PENDING, "events": [A_FAILURE, transition.failure]} and stored["retention"]["events"][-1] == transition.failure  # appended as it is
    assert stored["rounds"] == [] and stored["retention"]["status"] == "pending"  # no round 0 is made, and the check is as pending as it was
    assert record == a_check(A_FAILURE)  # the argument is not changed
    entry = stored["retention"]["events"][-1]
    assert entry == snapshot  # premise: the entry says what the machine said
    entry["status"], entry["extra"] = "busy", True  # a change of the stored entry ...
    assert (entry["status"], entry["extra"]) == ("busy", True) and transition.failure == snapshot  # ... is none of the machine's failure: the entry is a copy of it
    stored["retention"]["events"][0]["status"] = "timeout"  # and a change of an earlier entry ...
    assert record == before  # ... reaches nothing the argument holds
    bare = {**record, "retention": {key: value for key, value in PENDING.items() if key != "events"}}  # a block with no list counts as an empty one
    assert with_failure(bare, transition)["retention"]["events"] == [transition.failure]
    stored["retention"]["events"].clear()
    assert with_failure(record, transition)["retention"]["events"] == [A_FAILURE, transition.failure]  # nothing is shared with the result
    # every other beat still goes to the events of its own round, and leaves the check's events alone
    other = with_failure({**a_check(A_FAILURE), "rounds": [a_round(1)]}, transition_of(then="nothing_heard"))
    assert [event["status"] for event in other["rounds"][0]["events"]] == ["nothing_heard"] and other["retention"]["events"] == [A_FAILURE]


def test_last_measured_falls_back_to_the_retention_check_while_no_round_holds_a_figure_and_a_rounds_figure_always_wins() -> None:
    retention = {"status": "measured", "measured": {"stats": {"note_errors": 4, "median_abs_onset_ms": 55.0}}}
    checked = {**a_check(), "retention": retention}
    expected = {"round": 0, "beat": "retention", "stats": retention["measured"]["stats"]}
    assert last_measured(checked) == expected and list(last_measured(checked)) == ["round", "beat", "stats"]  # round 0 is the retention stage
    assert last_measured({**checked, "rounds": [a_round(1)]}) == expected  # a round that holds no figure yet is not one
    assert last_measured({**checked, "rounds": [a_round(1, model={"attempt_vs_model": None}, attempt={"measured": None})]}) == expected
    assert last_measured({**checked, "rounds": [a_round(1, attempt=stats_of(3, 40.0))]}) == {"round": 1, "beat": "attempt", "stats": {"note_errors": 3, "median_abs_onset_ms": 40.0}}
    assert last_measured({**checked, "rounds": [a_round(1, closed_by="retry", retry=stats_of(1, 9.0)), a_round(2)]})["beat"] == "retry"  # whatever an earlier round measured
    for none in (None, "measured", {"status": "pending"}, {"status": "measured", "measured": None}, {"measured": {"stats": None}}, {"measured": {"stats": [4]}}):
        assert last_measured({**checked, "retention": none}) is None  # no figure, or not a mapping of them: there is none to show
    assert last_measured({key: value for key, value in checked.items() if key != "retention"}) is None  # and a record with no retention block at all
    shown = last_measured(checked)
    shown["stats"]["note_errors"] = 99
    assert checked["retention"]["measured"]["stats"]["note_errors"] == 4 and last_measured(checked) == expected  # a copy, and nothing is kept


def test_the_retention_figure_the_snapshot_shows_passes_the_hxis_field_rules_as_round_0() -> None:
    for played in (RIGHT, WRONG_PITCH, MISSED):
        figures = last_measured({**a_check(), "retention": {"status": "measured", "measured": measure(MODEL, as_s0_notes(played), AGAINST)}})
        assert figures is not None and figures["round"] == 0 and not hxi_measured_problem(figures)  # isMeasured takes any number, 0 included


def test_storing_a_played_beat_changes_no_argument_and_shares_no_part_of_the_record_with_the_result() -> None:
    record = {**a_record(a_round(1, attempt=stats_of(2, 30.0)), a_round(2)), "summary": {"rounds_completed": 1, "first_attempt": None, "best_retry": None}}
    block, verdict = a_played("retry", {"note_errors": 0, "median_abs_onset_ms": 5.0}), {"take_id": "take-retry", "status": "pending"}
    before = (copy.deepcopy(record), copy.deepcopy(block), copy.deepcopy(verdict))

    stored = with_play(record, a_play_ok("retry", 1), block, verdict=verdict)

    assert (record, block, verdict) == before
    stored["rounds"][0]["attempt"]["measured"]["stats"]["note_errors"] = 99  # a change of the result reaches nothing it was made from
    stored["rounds"][0]["retry"]["notes"].clear()
    stored["rounds"][0]["verdict"]["status"] = "none"
    stored["summary"]["first_attempt"]["note_errors"] = 98
    assert (record, block, verdict) == before
    assert with_play(record, a_play_ok("retry", 1), block, verdict=verdict)["rounds"][0]["attempt"]["measured"]["stats"]["note_errors"] == 2


def summary_after(*rounds: dict[str, Any]) -> dict[str, Any]:
    """The ``summary`` of ``rounds`` once one more play is stored: an unmeasured attempt, in a round of its own that holds nothing."""
    record = {**a_record(*rounds, a_round(99)), "summary": {"rounds_completed": 0}}
    return with_play(record, a_play_ok("attempt", 99), a_played("attempt"), verdict=None)["summary"]


def test_the_summary_first_attempt_is_the_figures_of_the_lowest_round_whose_attempt_was_measured_whatever_the_order_of_the_rounds() -> None:
    rounds = [
        a_round(3, attempt=stats_of(0, 5.0, mark=3)), a_round(2, attempt=stats_of(2, 35.0, mark=2)), a_round(1, attempt={"measured": None}),
        a_round(4, retry=stats_of(0, 1.0)),
    ]  # out of order on purpose: round 1's attempt has no figures, so round 2's are the first there are

    assert summary_after(*rounds)["first_attempt"] == {"note_errors": 2, "median_abs_onset_ms": 35.0, "mark": 2}
    assert summary_after(*rounds, a_round(0, attempt=stats_of(9, 90.0, mark=0)))["first_attempt"]["mark"] == 0  # the lowest number, not the first listed
    assert summary_after(a_round(1), a_round(2, retry=stats_of(1, 1.0)))["first_attempt"] is None  # no attempt measured, no first attempt


# round -> (note_errors, median_abs_onset_ms) of its retry; the round whose figures are the best; why
BEST_RETRY = [
    pytest.param({1: (3, 40.0), 2: (1, 90.0), 3: (2, 5.0)}, 2, id="the_fewest_note_errors_whatever_the_onset"),
    pytest.param({1: (1, 40.0), 2: (1, 30.0), 3: (1, 50.0)}, 2, id="the_same_errors_then_the_smallest_onset_error"),
    pytest.param({1: (1, 40.0), 2: (1, 40.0)}, 1, id="a_full_tie_goes_to_the_lowest_round"),
    pytest.param({3: (2, 20.0), 1: (2, 20.0), 2: (2, 20.0)}, 1, id="a_full_tie_goes_to_the_lowest_round_wherever_it_is_listed"),
    pytest.param({1: (None, 10.0), 2: (3, 90.0)}, 2, id="a_missing_error_count_sorts_last"),
    pytest.param({1: (1, None), 2: (1, 90.0)}, 2, id="a_missing_onset_error_sorts_last_among_the_same_errors"),
    pytest.param({1: (None, None), 2: (None, None)}, 1, id="nothing_to_order_by_goes_to_the_lowest_round"),
    pytest.param({1: (2, None), 2: (None, 1.0)}, 1, id="a_count_beats_an_onset_error"),
    pytest.param({1: ("many", 5.0), 2: (True, 1.0), 3: (4, 9.0), 4: (float("nan"), 0.0)}, 3, id="a_figure_that_is_no_number_sorts_last_and_raises_nothing"),
    pytest.param({1: (10**400, 5.0), 2: (3, 9.0), 3: (float("inf"), 0.0)}, 2, id="a_number_too_big_for_a_float_is_still_ordered"),
    pytest.param({1: (float("nan"), 0.0), 2: (3, 9.0)}, 2, id="a_nan_error_count_listed_first_sorts_last"),
    pytest.param({1: (1, float("nan")), 2: (1, 90.0)}, 2, id="a_nan_onset_error_listed_first_sorts_last_among_the_same_errors"),
    pytest.param({1: (0, 20.0)}, 1, id="the_only_retry"),
]


@pytest.mark.parametrize(("retries", "best"), BEST_RETRY)
def test_the_summary_best_retry_is_the_fewest_note_errors_then_the_smallest_onset_error_then_the_lowest_round(
    retries: dict[int, tuple[Any, Any]], best: int
) -> None:
    rounds = [a_round(number, retry=stats_of(errors, onset, mark=number)) for number, (errors, onset) in retries.items()]

    chosen = summary_after(*rounds)["best_retry"]

    assert chosen is not None and chosen["mark"] == best
    assert summary_after(a_round(1, attempt=stats_of(0, 1.0)))["best_retry"] is None  # no retry measured, no best retry
    assert summary_after(a_round(1, retry={"measured": None}), a_round(2, retry={"measured": {"stats": None}}))["best_retry"] is None


def test_a_round_with_no_usable_number_is_not_a_candidate_and_raises_nothing() -> None:
    def candidate(number: Any, errors: int, onset: float) -> dict[str, Any]:
        return a_round(number, attempt=stats_of(errors, onset, mark=number), retry=stats_of(errors, onset, mark=number))

    odd = [candidate("1", 0, 1.0), candidate(None, 0, 1.0), candidate(True, 0, 1.0), candidate(5, 3, 3.0)]
    record = {**a_record(*odd, a_round(99), "not a round", None), "summary": {}}  # the garbage follows the round the play is stored in

    summary = with_play(record, a_play_ok("attempt", 99), a_played("attempt"), verdict=None)["summary"]

    assert (summary["first_attempt"]["mark"], summary["best_retry"]["mark"]) == (5, 5)  # the one round that has a number


def test_the_summary_keeps_every_other_key_and_recomputes_the_two_it_holds_a_stale_figure_of() -> None:
    summary = {"rounds_completed": 3, "first_attempt": {"stale": True}, "best_retry": {"stale": True}, "another": "kept"}
    record = {**a_record(a_round(1)), "summary": summary}
    block = a_played("attempt", {"note_errors": 1, "median_abs_onset_ms": 9.0})

    stored = with_play(record, a_play_ok("attempt", 1), block, verdict=None)["summary"]

    assert stored == {"rounds_completed": 3, "first_attempt": {"note_errors": 1, "median_abs_onset_ms": 9.0}, "best_retry": None, "another": "kept"}
    assert list(stored) == ["rounds_completed", "first_attempt", "best_retry", "another"]  # where each key was
    without = with_play(a_record(a_round(1)), a_play_ok("attempt", 1), block, verdict=None)["summary"]
    assert without == {"first_attempt": {"note_errors": 1, "median_abs_onset_ms": 9.0}, "best_retry": None}  # a record with none gets the two
    assert with_play({**a_record(a_round(1)), "summary": None}, a_play_ok("attempt", 1), block, verdict=None)["summary"] == without
    assert summary == {"rounds_completed": 3, "first_attempt": {"stale": True}, "best_retry": {"stale": True}, "another": "kept"}  # not changed in place


def test_the_summary_hands_out_copies_of_the_figures_and_the_figures_of_the_new_beat_count() -> None:
    record = a_record(a_round(1, attempt=stats_of(3, 40.0)), a_round(2))
    block = a_played("attempt", {"note_errors": 1, "median_abs_onset_ms": 9.0})

    stored = with_play(record, a_play_ok("attempt", 2), block, verdict=None)

    assert stored["summary"]["first_attempt"] == {"note_errors": 3, "median_abs_onset_ms": 40.0}  # round 1 is first; round 2's figures are not
    stored["summary"]["first_attempt"]["note_errors"] = 99
    assert stored["rounds"][0]["attempt"]["measured"]["stats"]["note_errors"] == 3  # the summary's figures are a copy of the round's own
    retried = with_play(stored, a_play_ok("retry", 2), a_played("retry", {"note_errors": 0, "median_abs_onset_ms": 1.0}), verdict=None)
    assert retried["summary"]["best_retry"] == {"note_errors": 0, "median_abs_onset_ms": 1.0}  # the beat just stored is among the rounds read
    retried["summary"]["best_retry"]["note_errors"] = 98
    assert retried["rounds"][1]["retry"]["measured"]["stats"]["note_errors"] == 0


# -- the module's own contract (A94) -------------------------------------------------------------------------------------------


def _impurities(source: str) -> dict[str, list[str]]:
    """What a pure module of functions and frozen dataclasses must not have: an import that reads a clock, a file, a task or a
    log, anything async, and a class that is not a frozen dataclass."""
    tree = ast.parse(source)
    imported = {
        alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
    } | {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    return {
        "imports": sorted(imported & {"os", "io", "time", "datetime", "asyncio", "threading", "pathlib", "random", "secrets", "logging"}),
        "async": [type(node).__name__ for node in ast.walk(tree) if isinstance(node, (ast.AsyncFunctionDef, ast.Await))],
        "classes": [node.name for node in tree.body if isinstance(node, ast.ClassDef) and not _is_frozen_dataclass(node)],
    }


def test_the_module_reads_no_clock_mute_file_or_task_and_has_no_class_but_a_frozen_dataclass() -> None:
    sample = "import time\nasync def f():\n    await g()\n@dataclass\nclass A: ...\n@dataclass(frozen=True)\nclass B: ...\nclass C: ...\n"
    assert _impurities(sample) == {"imports": ["time"], "async": ["AsyncFunctionDef", "Await"], "classes": ["A", "C"]}  # premise

    source = (SRC / "skills" / "violin" / "lesson_beats.py").read_text(encoding="utf-8")
    assert _impurities(source) == {"imports": [], "async": [], "classes": []}
    tree = ast.parse(source)
    # L4b2b3a (A94, A116, A122): the four functions that rebuild what the record holds and measure it join the listen beat's.
    # L4b2b3b1 (A115, A123): the three of the play beat (its event, its block and where it is stored) follow the listen beat's three.
    assert [node.name for node in tree.body if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")] == [
        "listen_event", "listen_block", "with_listen", "play_event", "play_block", "with_play", "with_failure", "first_beat_stored",
        "lesson_next", "played_notes", "heard_phrase", "measure", "last_measured",
    ]


def _is_frozen_dataclass(node: ast.ClassDef) -> bool:
    return any(
        isinstance(item, ast.Call) and getattr(item.func, "id", "") == "dataclass"
        and any(kw.arg == "frozen" and getattr(kw.value, "value", False) is True for kw in item.keywords)
        for item in node.decorator_list
    )
