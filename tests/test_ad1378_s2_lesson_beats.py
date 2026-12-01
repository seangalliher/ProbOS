"""AD-1378 S2 L4b2b2 and L4b2b3a (#1935): what a finished beat is to the lesson record, the pure functions of ``lesson_beats`` (contract
section 5, A90, A93, A100 to A102, A116, A122, A128).

The heard material is S1's own: ``HeardPhrase`` built by ``segment`` from the fixture tracks of ``ad1378_hearing_tracks.json``
(its ``two_phrases`` track gives ``extra_phrases``), the ``ListenReply`` and ``ListenOutcome`` of the real modules, and the tool's
result as the real ``_Call.settle`` builds it, so a change of S1's shape fails here. Every transition is the real
``LessonMachine``'s. What a beat measures is S1's own ``compare_attempt`` and S2's ``lesson_stats`` over those phrases; the notes she
played are S0's ``Note`` objects or the ``PlayedNote`` objects rebuilt from the record. The helpers at the top are shared with the
service's tests.
"""

from __future__ import annotations

import ast
import copy
import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.audio.expressive.phrase import Note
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
    played_notes,
    with_failure,
    with_listen,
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
    assert [node.name for node in tree.body if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")] == [
        "listen_event", "listen_block", "with_listen", "with_failure", "first_beat_stored", "lesson_next",
        "played_notes", "heard_phrase", "measure", "last_measured",
    ]


def _is_frozen_dataclass(node: ast.ClassDef) -> bool:
    return any(
        isinstance(item, ast.Call) and getattr(item.func, "id", "") == "dataclass"
        and any(kw.arg == "frozen" and getattr(kw.value, "value", False) is True for kw in item.keywords)
        for item in node.decorator_list
    )
