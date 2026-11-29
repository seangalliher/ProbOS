"""AD-1378 S2 L1: the lesson state machine (pure). Contract section 4 of prompts/ad-1378-s2-the-lesson-loop.md."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.skills.violin import lesson_state
from probos.skills.violin.lesson_state import (
    ENDED_BY,
    EVENT_KINDS,
    LESSON_STATES,
    NEXT_SENTENCES,
    Event,
    LessonMachine,
    Refusal,
    Transition,
)

PHRASE = "Twinkle, phrase 1"
RETENTION_SENTENCE = (
    "First play 'Twinkle, phrase 1' from memory, as you learned it last time (the retention check). "
    "The Captain can skip it."
)
PHRASE_SENTENCE = "It's the Captain's turn to play the phrase. Listen first."
UNLABELLED_RETENTION_SENTENCE = (
    "First play the phrase from memory, as you learned it last time (the retention check). "
    "The Captain can skip it."
)
MODEL_SENTENCE = "The Captain plays the correction next. Listen first."

# Events that bring a fresh machine to each state.
PATH_TO = {
    "awaiting_phrase": (),
    "awaiting_attempt": ("listen_ok",),
    "awaiting_model": ("listen_ok", "play_ok"),
    "awaiting_retry": ("listen_ok", "play_ok", "listen_ok"),
}


def _machine(*, retention: bool = False, state: str | None = None) -> LessonMachine:
    machine = LessonMachine("lesson-20261129T200000Z-abcd1234", retention=retention, phrase_label=PHRASE)
    for event in PATH_TO.get(state or "", ()):
        assert isinstance(machine.apply(event), Transition)
    assert state is None or machine.state == state
    return machine


def _apply(machine: LessonMachine, *events: str) -> list[Transition]:
    results = []
    for event in events:
        result = machine.apply(event)
        assert isinstance(result, Transition), result
        results.append(result)
    return results


def _every_event(kind: str) -> Event:
    return Event(kind, status="timeout") if kind.endswith("_failed") else Event(kind)


class _Record:
    """What the service does with a transition for a repeatable beat (a stand-in for the L4 service)."""

    def __init__(self) -> None:
        self.beats: dict[tuple[int | None, str | None], dict] = {}

    def store(self, transition: Transition, capture: str) -> None:
        key = (transition.beat_round, transition.beat)
        beat = self.beats.setdefault(key, {"capture": None, "repeats": 0, "earlier": []})
        if transition.replaced:
            beat["earlier"].append(beat["capture"])
            beat["repeats"] += 1
        beat["capture"] = capture


def test_four_beats_in_order() -> None:
    machine = _machine()
    assert (machine.state, machine.round) == ("awaiting_phrase", 1)

    steps = _apply(machine, "listen_ok", "play_ok", "listen_ok", "play_ok")

    assert [(step.previous, step.state) for step in steps] == [
        ("awaiting_phrase", "awaiting_attempt"),
        ("awaiting_attempt", "awaiting_model"),
        ("awaiting_model", "awaiting_retry"),
        ("awaiting_retry", "awaiting_phrase"),
    ]
    assert [step.beat for step in steps] == ["phrase", "attempt", "model", "retry"]
    assert [step.beat_round for step in steps] == [1, 1, 1, 1]
    assert [step.round for step in steps] == [1, 1, 1, 2]
    assert [step.round_closed for step in steps] == [None, None, None, "retry"]
    assert not any(step.replaced for step in steps)
    assert (machine.state, machine.round) == ("awaiting_phrase", 2)

    _apply(machine, "listen_ok", "play_ok", "listen_ok", "play_ok")
    assert (machine.state, machine.round) == ("awaiting_phrase", 3)


def test_out_of_turn_play_refused() -> None:
    machine = _machine()
    for event in ("play", "play_ok"):
        assert machine.apply(event) == Refusal("out_of_turn", PHRASE_SENTENCE, "awaiting_phrase", event)
    assert (machine.state, machine.round) == ("awaiting_phrase", 1)

    _apply(machine, "listen_ok", "play_ok")
    for event in ("play", "play_ok"):
        assert machine.apply(event) == Refusal("out_of_turn", MODEL_SENTENCE, "awaiting_model", event)
    assert (machine.state, machine.round) == ("awaiting_model", 1)


def test_out_of_turn_listen_refused() -> None:
    machine = _machine(retention=True)
    for event in ("listen", "listen_ok"):
        assert machine.apply(event) == Refusal("out_of_turn", RETENTION_SENTENCE, "retention_check", event)
    assert (machine.state, machine.round) == ("retention_check", 0)

    machine.apply("captain_end")
    for event in ("listen", "play", "listen_ok", "play_ok"):
        refusal = machine.apply(event)
        assert (refusal.code, refusal.state, refusal.event) == ("lesson_closed", "closed", event)


def test_retention_check_comes_first() -> None:
    machine = _machine(retention=True)
    assert (machine.state, machine.round) == ("retention_check", 0)
    assert machine.apply("listen").code == "out_of_turn"
    assert machine.apply("listen_ok").code == "out_of_turn"
    assert machine.state == "retention_check"

    call = machine.apply("play")
    assert (call.beat, call.beat_round, call.state) == ("retention", 0, "retention_check")
    done = machine.apply("play_ok")
    assert (done.beat, done.beat_round, done.retention) == ("retention", 0, "measured")
    assert (done.previous, done.state, done.round, machine.round) == ("retention_check", "awaiting_phrase", 1, 1)

    assert (_machine().state, _machine().round) == ("awaiting_phrase", 1)


def test_skip_retention() -> None:
    machine = _machine(retention=True)
    skipped = machine.apply("captain_skip_retention")
    assert isinstance(skipped, Transition)
    assert (skipped.previous, skipped.state, skipped.round) == ("retention_check", "awaiting_phrase", 1)
    assert (skipped.retention, skipped.round_closed, skipped.beat) == ("skipped", None, None)

    again = machine.apply("captain_skip_retention")
    assert (again.code, again.state) == ("out_of_turn", "awaiting_phrase")
    assert _machine().apply("captain_skip_retention").code == "out_of_turn"


def test_next_round_in_retention_check_moves_on_without_it() -> None:
    machine = _machine(retention=True)
    moved = machine.apply("captain_next_round")
    assert isinstance(moved, Transition)
    assert (moved.state, moved.round, moved.retention, moved.round_closed) == ("awaiting_phrase", 1, "skipped", None)


def test_repeat_phrase_replaces_and_keeps_earlier() -> None:
    machine, record = _machine(), _Record()
    first, second, third = (machine.apply("listen_ok") for _ in range(3))
    for step, capture in zip((first, second, third), ("take-1", "take-2", "take-3")):
        record.store(step, capture)

    assert (first.replaced, second.replaced, third.replaced) == (False, True, True)
    assert (second.beat, second.beat_round, second.state, second.round) == ("phrase", 1, "awaiting_attempt", 1)
    assert record.beats[(1, "phrase")] == {"capture": "take-3", "repeats": 2, "earlier": ["take-1", "take-2"]}
    answer = machine.apply("play_ok")
    assert (answer.state, answer.beat, answer.replaced) == ("awaiting_model", "attempt", False)


def test_repeat_model_replaces_and_keeps_earlier() -> None:
    machine, record = _machine(state="awaiting_model"), _Record()
    first = machine.apply("listen_ok")
    second = machine.apply("listen_ok")
    third = machine.apply("listen_ok")
    for step, capture in zip((first, second, third), ("take-1", "take-2", "take-3")):
        record.store(step, capture)

    assert (first.state, first.replaced) == ("awaiting_retry", False)
    assert (second.replaced, third.replaced) == (True, True)
    assert (second.beat, second.beat_round, second.state, second.round) == ("model", 1, "awaiting_retry", 1)
    assert record.beats[(1, "model")] == {"capture": "take-3", "repeats": 2, "earlier": ["take-1", "take-2"]}
    answer = machine.apply("play_ok")
    assert (answer.state, answer.round, answer.beat, answer.round_closed) == ("awaiting_phrase", 2, "retry", "retry")


FAILURES_BY_STATE = [
    # (state, failure event, the beat it belongs to)
    ("awaiting_phrase", "listen_failed", "phrase"),
    ("awaiting_phrase", "nothing_heard", "phrase"),
    ("awaiting_phrase", "muted_while_listening", "phrase"),
    ("awaiting_attempt", "listen_failed", "phrase"),
    ("awaiting_attempt", "play_failed", "attempt"),
    ("awaiting_model", "listen_failed", "model"),
    ("awaiting_model", "nothing_heard", "model"),
    ("awaiting_model", "muted_while_listening", "model"),
    ("awaiting_retry", "listen_failed", "model"),
    ("awaiting_retry", "play_failed", "retry"),
    ("retention_check", "play_failed", "retention"),
]


@pytest.mark.parametrize(("state", "kind", "beat"), FAILURES_BY_STATE)
def test_failures_change_no_state(state: str, kind: str, beat: str) -> None:
    machine = _machine(retention=state == "retention_check", state=state)
    round_before = machine.round
    ref = {"recording_id": None, "status": "not_kept", "reason": "write_failed"}
    event = Event(kind, at="2026-11-29T20:01:02Z", status="host", reason="the host stopped", recording=ref)

    result = machine.apply(event)

    assert isinstance(result, Transition)
    assert (machine.state, machine.round) == (state, round_before)
    assert (result.previous, result.state, result.round, result.beat, result.beat_round) == (
        state, state, round_before, beat, round_before,
    )
    assert not result.replaced and result.round_closed is None and result.ended_by is None
    status = "host" if kind.endswith("_failed") else kind
    assert result.failure == {
        "at": "2026-11-29T20:01:02Z",
        "beat": beat,
        "status": status,
        "reason": "the host stopped",
        "recording": ref,
    }
    assert list(result.failure) == ["at", "beat", "status", "reason", "recording"]
    assert result.failure["recording"] is not ref


def test_failure_without_recording_or_reason_is_null() -> None:
    result = _machine().apply(Event("nothing_heard", at="2026-11-29T20:01:02Z"))
    assert result.failure == {
        "at": "2026-11-29T20:01:02Z",
        "beat": "phrase",
        "status": "nothing_heard",
        "reason": None,
        "recording": None,
    }


@pytest.mark.parametrize(
    ("state", "kind"),
    [
        ("retention_check", "listen_failed"),
        ("retention_check", "nothing_heard"),
        ("awaiting_phrase", "play_failed"),
        ("awaiting_model", "play_failed"),
    ],
)
def test_failure_out_of_turn_is_refused(state: str, kind: str) -> None:
    machine = _machine(retention=state == "retention_check", state=state)
    result = machine.apply(_every_event(kind))
    assert isinstance(result, Refusal) and result.code == "out_of_turn"
    assert machine.state == state


def test_next_round_closes_incomplete() -> None:
    machine = _machine(state="awaiting_model")
    moved = machine.apply("captain_next_round")
    assert isinstance(moved, Transition)
    assert (moved.previous, moved.state, moved.round) == ("awaiting_model", "awaiting_phrase", 2)
    assert (moved.round_closed, moved.retention, moved.ended_by, moved.beat) == ("captain", None, None, None)
    assert (machine.state, machine.round) == ("awaiting_phrase", 2)

    for state in ("awaiting_phrase", "awaiting_attempt", "awaiting_retry"):
        step = _machine(state=state).apply("captain_next_round")
        assert (step.state, step.round, step.round_closed) == ("awaiting_phrase", 2, "captain")


def test_end_closes_open_round() -> None:
    for event, ended_by in (("captain_end", "captain"), ("expired", "expired"), ("restart", "restart")):
        machine = _machine(state="awaiting_retry")
        closed = machine.apply(event)
        assert isinstance(closed, Transition)
        assert (closed.previous, closed.state, closed.round) == ("awaiting_retry", "closed", 1)
        assert (closed.round_closed, closed.ended_by) == ("lesson_end", ended_by)
        assert (machine.state, machine.ended_by) == ("closed", ended_by)
        for kind in EVENT_KINDS:
            refusal = machine.apply(_every_event(kind))
            assert (refusal.code, refusal.state) == ("lesson_closed", "closed")
        assert machine.ended_by == ended_by

    waiting = _machine(retention=True).apply("captain_end")
    assert (waiting.state, waiting.round_closed, waiting.ended_by) == ("closed", None, "captain")
    assert _machine().ended_by is None


def test_next_sentences_pinned() -> None:
    assert NEXT_SENTENCES == {
        "retention_check": (
            "First play '<phrase>' from memory, as you learned it last time (the retention check). "
            "The Captain can skip it."
        ),
        "awaiting_phrase": "It's the Captain's turn to play the phrase. Listen first.",
        "awaiting_attempt": "The Captain has played the phrase. Now play the whole phrase back, as you heard it.",
        "awaiting_model": "The Captain plays the correction next. Listen first.",
        "awaiting_retry": (
            "The Captain has played the correction. Now play the whole phrase again, with his correction."
        ),
        "closed": "This lesson has ended, so nothing more is recorded in it.",
    }
    assert set(NEXT_SENTENCES) == set(LESSON_STATES)
    assert LESSON_STATES == (
        "retention_check", "awaiting_phrase", "awaiting_attempt", "awaiting_model", "awaiting_retry", "closed",
    )
    assert ENDED_BY == ("captain", "expired", "restart")
    for sentence in NEXT_SENTENCES.values():
        assert not _CAPABILITY_GAP_RE.search(sentence), sentence


def test_next_sentence_follows_the_state_and_fills_the_phrase() -> None:
    machine = _machine(retention=True)
    assert machine.next_sentence == RETENTION_SENTENCE
    _apply(machine, "play_ok")
    assert machine.next_sentence == PHRASE_SENTENCE
    _apply(machine, "listen_ok", "play_ok")
    assert machine.next_sentence == MODEL_SENTENCE
    unlabeled = LessonMachine("lesson-x", retention=True)
    assert unlabeled.next_sentence == UNLABELLED_RETENTION_SENTENCE
    assert "<phrase>" not in _machine(retention=True).next_sentence


def test_the_retention_sentence_names_the_phrase_with_or_without_a_label() -> None:
    labelled = LessonMachine("lesson-x", retention=True, phrase_label=PHRASE)
    unlabelled = LessonMachine("lesson-x", retention=True)
    assert labelled.next_sentence.startswith("First play 'Twinkle, phrase 1' from memory")
    assert unlabelled.next_sentence.startswith("First play the phrase from memory")
    assert unlabelled.next_sentence == (
        "First play the phrase from memory, as you learned it last time (the retention check). "
        "The Captain can skip it."
    )
    assert "'" not in unlabelled.next_sentence


def _machine_in(state: str, phrase_label: str | None) -> LessonMachine:
    machine = LessonMachine("lesson-x", retention=state == "retention_check", phrase_label=phrase_label)
    for event in PATH_TO.get(state, ()):
        assert isinstance(machine.apply(event), Transition)
    if state == "closed":
        assert isinstance(machine.apply("captain_end"), Transition)
    assert machine.state == state
    return machine


@pytest.mark.parametrize("phrase_label", [PHRASE, None])
@pytest.mark.parametrize("state", LESSON_STATES)
def test_no_sentence_carries_an_unfilled_slot(state: str, phrase_label: str | None) -> None:
    # only what is said to the agent: `next_sentence` and a refusal's sentence. A transition's other strings (a
    # failure's reason, a recording ref's `<path>`) are metadata, not sentences.
    assert "<" not in (phrase_label or "") and ">" not in (phrase_label or "")
    machine = _machine_in(state, phrase_label)
    sentences = [machine.next_sentence]
    refusals = 0
    for kind in EVENT_KINDS:
        result = _machine_in(state, phrase_label).apply(_every_event(kind))
        refusals += isinstance(result, Refusal)
        if isinstance(result, Refusal):
            sentences.append(result.sentence)
    assert refusals, "no event was refused in this state, so the refusal sentences were not exercised"
    assert all(sentences)
    for sentence in sentences:
        assert "<" not in sentence and ">" not in sentence, sentence
        assert not _CAPABILITY_GAP_RE.search(sentence), sentence


ALLOWED = {
    ("retention_check", "play"): "retention",
    ("awaiting_phrase", "listen"): "phrase",
    ("awaiting_attempt", "play"): "attempt",
    ("awaiting_attempt", "listen"): "phrase",
    ("awaiting_model", "listen"): "model",
    ("awaiting_retry", "play"): "retry",
    ("awaiting_retry", "listen"): "model",
}


@pytest.mark.parametrize("state", ["retention_check", *PATH_TO])
@pytest.mark.parametrize("call", ["listen", "play"])
def test_calls_are_bound_to_a_beat_or_refused(state: str, call: str) -> None:
    machine = _machine(retention=state == "retention_check", state=state)
    round_before = machine.round
    result = machine.apply(call)
    if (state, call) in ALLOWED:
        assert isinstance(result, Transition)
        assert (result.beat, result.beat_round, result.state, result.round) == (
            ALLOWED[(state, call)], round_before, state, round_before,
        )
        assert result.failure is None and not result.replaced
    else:
        assert isinstance(result, Refusal) and result.code == "out_of_turn"
    assert (machine.state, machine.round) == (state, round_before)


def test_unknown_event_and_failure_without_status_are_rejected() -> None:
    machine = _machine()
    with pytest.raises(ValueError):
        machine.apply("dance")
    with pytest.raises(ValueError):
        Event("dance")
    for kind in ("listen_failed", "play_failed"):
        with pytest.raises(ValueError):
            Event(kind)
        with pytest.raises(ValueError):
            Event(kind, status="")
    assert (machine.state, machine.round) == ("awaiting_phrase", 1)


def test_machine_is_deterministic() -> None:
    script = [
        Event("listen_ok"), Event("listen_failed", at="t1", status="timeout"), Event("play_ok"),
        Event("play"), Event("captain_next_round"), Event("listen_ok"), Event("expired"), Event("listen"),
    ]
    first, second = _machine(), _machine()
    assert [first.apply(event) for event in script] == [second.apply(event) for event in script]
    assert (first.state, first.round, first.ended_by) == ("closed", 2, "expired")


def _imported_modules(module) -> set[str]:
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import"
            names.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call):
            called = getattr(node.func, "id", getattr(node.func, "attr", ""))
            assert called not in {"__import__", "import_module"}, "a dynamic import"
    return names


def test_module_imports_stdlib_only() -> None:
    assert _imported_modules(lesson_state) <= set(sys.stdlib_module_names)


def test_module_reads_no_clock_no_randomness_no_files() -> None:
    forbidden = {"time", "datetime", "random", "secrets", "asyncio", "threading", "os", "pathlib", "io", "logging"}
    assert not _imported_modules(lesson_state) & forbidden
