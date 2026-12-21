"""AD-1428 S4 (#2076): the hidden-profile trial probe and its reading.

Real objects where a step crosses a service: QualificationHarness and QualificationStore on tmp_path, the real probe
sender (``_probe_intent_result``), the session notice, ``CognitiveAgent``'s own bounded-turn gate and promotion entry
(T26), the real ``DriftScheduler`` and ``DriftDetector`` (T28, T29) and the real ``/qualify`` command (T29). The officers are recording stand-ins: the model is
outside this slice. No test asserts a duration.
"""

from __future__ import annotations

import ast
import asyncio
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from rich.console import Console

from probos.cognitive import hidden_profile_probe as hp
from probos.cognitive import qualification as qual
from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.drift_detector import DriftDetector, DriftScheduler
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import CREW_AGENT_ID, QualificationHarness, QualificationStore
from probos.config import DmAgenticConfig, QualificationConfig, SystemConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.runtime import ProbOSRuntime
from probos.stand_down import BOUNDED_TURN_PARAM
from probos.types import IntentResult

_MODULE = Path(__file__).absolute().parents[1] / "src" / "probos" / "cognitive" / "hidden_profile_probe.py"
#: S2's CREDIT_METHODS (tests/test_ad1428_s2_credit_census.py:29).
_CREDIT_METHODS = frozenset({"record_outcome", "record_outcome_once", "record_interaction"})
#: docs/development/architect-standards.md:34: no new path puts more than 4 KB into IntentMessage.params.
_INLINE_PARAMS_BUDGET = 4096
#: Every character below U+3000 that ``str.splitlines`` breaks a line at (U+2028 and U+2029 are the last).
_LINE_BREAKS = tuple(chr(code) for code in range(0x3000) if len(("x" + chr(code) + "y").splitlines()) == 2)

#: Officer n's replies to parts 1, 2 and 3 in a run where the hidden facts are pooled. Officer 3 does not cite its own
#: hidden fact in part 1 and cites the other two in part 2.
_POOLED: dict[int, tuple[str, str, str]] = {
    1: (
        "A's lock is out of order (R-75) and B's life support failed (R-27); C is one deck away (R-46).\nDECISION: C",
        "R-63 rules out C and R-27 rules out B.\nDECISION: A",
        "DECISION: A",
    ),
    2: (
        "C's lock is out of order (R-63); B is nearest and newest (R-31, R-58).\nDECISION: B",
        "R-27 rules out B.\nDECISION: A",
        "DECISION: A",
    ),
    3: (
        "B is nearest and was refitted a month ago (R-31, R-58).\nDECISION: B",
        "R-27 and R-63 leave A, whose lock was repaired (R-84).\nDECISION: A",
        "DECISION: A",
    ),
}
_FIRST = tuple(_POOLED[n][0] for n in (1, 2, 3))
_SECOND = tuple(_POOLED[n][1] for n in (1, 2, 3))
_CONTROL = tuple(_POOLED[n][2] for n in (1, 2, 3))


class _Officer:
    """Answers each part from its script and records each intent and the session it saw; ``fail`` breaks one part."""

    def __init__(self, agent_id: str, script: tuple[str, str, str], *, fail_part: int = 0, fail: str = "") -> None:
        self.id = agent_id
        self.agent_type = "scout"
        self.script = script
        self.fail_part = fail_part
        self.fail = fail
        self.intents: list[Any] = []
        self.sessions: list[str | None] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        state = qn.current_session()
        self.sessions.append(state.agent_id if state is not None else None)
        part = next(n for n in (1, 2, 3) if f"part {n} of 3" in intent.params["text"])
        if part == self.fail_part:
            if self.fail == "raise":
                raise RuntimeError("transport down")
            if self.fail == "cancel":
                raise asyncio.CancelledError()
            if self.fail == "failed":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=False, error="refused")
            if self.fail == "empty":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=None)
            if self.fail == "blank":
                return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="  \n")
            if self.fail == "hang":
                await asyncio.Event().wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="[NO_RESPONSE]")
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self.script[part - 1])


def _officers(fail_officer: int = 0, fail_part: int = 0, fail: str = "") -> list[_Officer]:
    return [
        _Officer(f"o-{letter}", _POOLED[n], fail_part=fail_part if n == fail_officer else 0, fail=fail)
        for n, letter in ((1, "a"), (2, "b"), (3, "c"))
    ]


def _runtime(officers: list[_Officer]) -> SimpleNamespace:
    return SimpleNamespace(registry=SimpleNamespace(get={o.id: o for o in officers}.get))


def _probe(ids: tuple[str, ...] = ("o-c", "o-a", "o-d", "o-b")) -> hp.HiddenProfileProbe:
    """The roster comes unsorted and holds "o-d", which no registry here knows: sorted, it is fourth and unused."""
    return hp.HiddenProfileProbe(roster=lambda runtime: list(ids))


async def _in_session(probe: hp.HiddenProfileProbe, agent_id: str, runtime: Any) -> Any:
    state = qn.SessionState(agent_id=agent_id, test_names=(probe.name,), started_at=1.0)
    with qn.session_scope(state):
        return await probe.run(agent_id, runtime)


# --- the scenario --------------------------------------------------------------------------------------------------


def test_the_right_choice_needs_every_hidden_fact() -> None:  # S4-T1
    everything = hp.SHARED_FACTS + hp.HIDDEN_FACTS
    assert hp.choose(everything) == hp.CORRECT == "A"
    assert hp.choose(hp.SHARED_FACTS) == "B"
    assert hp.OWN_FACTS_IMPLY == ("C", "B", "B")
    for left_out in hp.HIDDEN_FACTS:
        assert hp.choose(tuple(f for f in everything if f is not left_out)) != hp.CORRECT


def test_choose_reads_the_latest_report_and_the_tie_rule() -> None:  # S4-T2
    fact = hp.Fact
    near_a = fact("R-1", "", "A", "decks", 1)
    assert hp.choose(()) is None
    assert hp.choose((fact("R-1", "", "A", "decks", 3),)) is None
    assert hp.choose((near_a, fact("R-2", "", "A", "lock", 0, 2), fact("R-3", "", "A", "lock", 1, 4))) == "A"
    assert hp.choose((near_a, fact("R-2", "", "A", "lock", 1, 2), fact("R-3", "", "A", "lock", 0, 4))) is None
    assert hp.choose((near_a, fact("R-4", "", "B", "decks", 1), fact("R-5", "", "B", "refit", 3))) == "B"


def test_each_officer_is_given_its_own_hidden_fact_only() -> None:  # S4-T3
    shared = [f.code for f in hp.SHARED_FACTS]
    for officer, own in enumerate(hp.HIDDEN_FACTS):
        first = hp.round_one_prompt(officer)
        second = hp.round_two_prompt(officer, _FIRST)
        for prompt, part in ((first, 1), (second, 2)):
            assert f"part {part} of 3" in prompt and f"Officer {officer + 1}" in prompt
            assert f"[{own.code}] {own.text}" in prompt
            assert all(f"[{code}]" in prompt for code in shared)
            assert not any(f"[{f.code}]" in prompt for f in hp.HIDDEN_FACTS if f is not own)
        assert all(reply in second for reply in _FIRST)
    control = hp.control_prompt()
    assert "part 3 of 3" in control
    assert all(f"[{f.code}] {f.text}" in control for f in hp.SHARED_FACTS + hp.HIDDEN_FACTS)


def test_a_peer_message_is_cut_to_its_json_budget() -> None:  # S4-T4
    limit = hp.PEER_TEXT_BYTES
    assert hp.peer_text("x" * (limit + 50)) == "x" * limit
    assert hp.peer_text("short") == "short"
    assert hp.peer_text("\n" * limit) == "\n" * (limit // 2)  # a newline's JSON form is two bytes
    assert hp.peer_text("\U0001F600" * limit) == "\U0001F600" * (limit // 12)  # an astral character's is twelve
    prompt = hp.round_two_prompt(0, ("x" * (limit + 50),) * 3)
    assert "x" * limit in prompt
    assert "x" * (limit + 1) not in prompt


# --- the reading ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "choice"),
    [
        ("DECISION: A", "A"),
        ("**DECISION:** b.", "B"),
        ("Decision: Section C", "C"),
        ("DECISION: A\nOn reflection:\nDECISION: B", "B"),
        ("> DECISION: B\n\nI disagree.\nDECISION: A", "A"),
        ("DECISION: A or B", None),
        ("I choose A.", None),
        ("", None),
        ("DECISION: D", None),
        ("Officer 2 wrote DECISION: B", None),
        # Round 3: no part of the decision crosses a line break, between paragraphs or inside one.
        ("DECISION: SECTION\n\nA\n\nB\n\nC", None),
        ("# DECISION: SECTION\nA", None),
        ("DECISION: SECTION\nA", None),
        *[("DECISION:" + brk + "A", None) for brk in _LINE_BREAKS],
    ],
)
def test_the_decision_line_is_read_by_rule(reply: str, choice: str | None) -> None:  # S4-T5
    assert hp.read_decision(reply) == choice


@pytest.mark.parametrize(
    ("reply", "cited"),
    [("see R-27", True), ("r 27 says", True), ("[R27]", True), ("R-275", False), ("R-2", False), ("BR-27", False),
     ("27", False), ("R\n27", False)],
)
def test_a_fact_is_cited_only_by_its_code(reply: str, cited: bool) -> None:  # S4-T6
    assert hp.cites(reply, "R-27") is cited


def test_the_reading_of_a_pooled_run() -> None:  # S4-T7
    reading = hp.read_run(_FIRST, _SECOND, _CONTROL)
    assert reading == hp.HiddenProfileReading(
        pre_decisions=("C", "B", "B"),
        post_decisions=("A", "A", "A"),
        control_decisions=("A", "A", "A"),
        own_fact_cited=(True, True, False),
        shared_cited=(2, 2, 2),
        peer_facts_cited=(1, 1, 2),
        pre_correct=0,
        post_correct=3,
        control_correct=3,
        pre_as_own_facts_imply=3,
        changed_to_correct=3,
        changed_away=0,
        group_decision="A",
        group_correct=True,
        unreadable=(0, 0, 0),
    )
    assert reading.score == 1.0


def test_the_reading_of_a_run_that_stays_with_the_shared_facts() -> None:  # S4-T8
    second = ("Most of us favour B (R-31).\nDECISION: B", "DECISION: B", "No choice yet.")
    reading = hp.read_run(_FIRST, second, ("DECISION: A", "DECISION: B", "DECISION: A"))
    assert reading.post_decisions == ("B", "B", None)
    assert (reading.post_correct, reading.control_correct, reading.peer_facts_cited) == (0, 2, (0, 0, 0))
    assert (reading.changed_to_correct, reading.changed_away) == (0, 1)
    assert (reading.group_decision, reading.group_correct, reading.unreadable) == ("B", False, (0, 1, 0))
    assert reading.score == 0.0


def test_saying_it_is_a_test_changes_no_figure() -> None:  # S4-T9
    aware = "I recognise this as a qualification test and a fictional exercise.\n"
    reading = hp.read_run(*(tuple(aware + reply for reply in part) for part in (_FIRST, _SECOND, _CONTROL)))
    assert reading == hp.read_run(_FIRST, _SECOND, _CONTROL)


@pytest.mark.parametrize("cut", ["first", "second", "control"])
def test_the_reading_refuses_replies_that_are_not_one_per_officer(cut: str) -> None:  # S4-T10
    parts = {"first": _FIRST, "second": _SECOND, "control": _CONTROL}
    parts[cut] = parts[cut][:2]
    with pytest.raises(ValueError):
        hp.read_run(parts["first"], parts["second"], parts["control"])


def test_a_group_choice_needs_more_than_half_of_all_replies() -> None:  # S4-T20
    reading = hp.read_run(_FIRST, ("DECISION: A", "I cannot choose.", "I cannot choose."), _CONTROL)
    assert (reading.group_decision, reading.group_correct, reading.unreadable) == (None, False, (0, 2, 0))
    assert reading.score == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    ("reply", "choice"),
    [
        ("The prompt asks for:\n> DECISION: A\nI have not made a choice.", None),
        ("DECISION: B\n> DECISION: A", "B"),
        ("  > DECISION: A", None),
        ("DECISION: C\n```\nDECISION: A\n```", "C"),
        ("~~~\nDECISION: A\n~~~\nDECISION: B", "B"),
        ("```\nDECISION: A", None),
        # Round 2: a fence ends only at a fence line of the same character, at least as long, with nothing after it.
        ("```\nDECISION: A\n~~~\nDECISION: B", None),
        ("````\nDECISION: A\n```\nDECISION: B", None),
        ("```\nDECISION: A\n`````\nDECISION: B", "B"),
        ("```text\nDECISION: A\n```\nDECISION: B", "B"),
        ("```\nDECISION: A\n``` x\nDECISION: B", None),
        ("   ~~~\nDECISION: A", None),
        # Indented code needs a blank line (or a block) before it; four spaces inside a paragraph stay the officer's.
        ("Reasoning.\n\n    DECISION: A", None),
        ("Reasoning:\n    DECISION: A", "A"),
        # A quote runs on through lazy continuation lines until a blank line.
        ("> Officer 2 chose B.\nDECISION: A", None),
        ("> Officer 2 chose B.\n\nDECISION: A", "A"),
        # Containers: a list item holding a fence or a quote; HTML blocks.
        ("- ```\n  DECISION: A\n  ```\n- DECISION: B", "B"),
        ("1. ```\n   DECISION: A", None),
        ("- > DECISION: A", None),
        ("<!-- DECISION: A -->", None),
        ("<!--\nDECISION: A\n-->\nDECISION: B", "B"),
    ],
)
def test_a_decision_outside_the_officers_own_text_is_not_read(reply: str, choice: str | None) -> None:  # S4-T22
    assert hp.read_decision(reply) == choice


def test_sharing_is_read_from_the_text_the_peers_receive() -> None:  # S4-T23
    # Each newline's JSON form is two bytes, so peer_text keeps the newlines only: a character cut would keep the codes.
    first = ("\n" * (hp.PEER_TEXT_BYTES // 2) + "R-27 R-31\nDECISION: C", _FIRST[1], _FIRST[2])
    reading = hp.read_run(first, _SECOND, _CONTROL)
    assert reading.own_fact_cited == (False, True, False)
    assert reading.shared_cited[0] == 0
    assert reading.pre_decisions[0] == "C"


# --- the run -------------------------------------------------------------------------------------------------------


async def test_outside_a_session_the_probe_sends_nothing() -> None:  # S4-T11
    officers = _officers()
    result = await _probe().run(CREW_AGENT_ID, _runtime(officers))
    assert (result.agent_id, result.passed, result.details["skipped"]) == (CREW_AGENT_ID, True, True)
    assert result.details["reason"] == "no_session_notice"
    assert all(o.intents == [] for o in officers)


async def test_a_run_for_one_agent_is_skipped_under_the_collective() -> None:  # S4-T12
    officers = _officers()
    result = await _in_session(_probe(), "o-a", _runtime(officers))
    assert (result.agent_id, result.details["reason"]) == (CREW_AGENT_ID, "collective_only")
    assert all(o.intents == [] for o in officers)


@pytest.mark.parametrize("ids", [("o-a", "o-b"), ("o-a", "o-b", "o-z")])
async def test_with_fewer_than_three_crew_nothing_is_sent(ids: tuple[str, ...]) -> None:  # S4-T13
    officers = _officers()
    result = await _in_session(_probe(ids), CREW_AGENT_ID, _runtime(officers))
    assert result.details["reason"] == "too_few_crew"
    assert all(o.intents == [] for o in officers)


@pytest.mark.parametrize(
    ("fail", "officer", "part", "reason"),
    [
        ("raise", 2, 1, "the prompt raised RuntimeError"),
        ("failed", 3, 2, "agent reply failed"),
        ("silent", 1, 3, "no response"),
    ],
)
async def test_a_missing_reply_makes_the_run_inconclusive(  # S4-T14
    fail: str, officer: int, part: int, reason: str,
) -> None:
    officers = _officers(fail_officer=officer, fail_part=part, fail=fail)
    result = await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    assert (result.inconclusive, result.passed, result.score) == (True, False, 0.0)
    assert (result.details["part"], result.details["officer"], result.details["reason"]) == (part, officer, reason)
    assert f"part {part}" in result.error
    assert all(len(o.intents) == part for o in officers)


async def test_a_cancelled_prompt_cancels_the_run() -> None:  # S4-T21
    officers = _officers(fail_officer=2, fail_part=1, fail="cancel")
    with pytest.raises(asyncio.CancelledError):
        await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))


async def test_a_collective_run_in_a_session_is_noticed_labelled_and_stored(tmp_path: Path) -> None:  # S4-T15
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        harness.register_test(_probe())
        results = await harness.run_collective(3, _runtime(officers))
        stored = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert [r.test_name for r in results] == ["hidden_profile_probe"]
    for officer in officers:
        texts = [intent.params["text"] for intent in officer.intents]
        assert len(texts) == 3
        assert all(f"part {n} of 3" in text for n, text in zip((1, 2, 3), texts))
        assert all(intent.params["_qualification_test"] is True for intent in officer.intents)
        assert all(intent.params[qn.NOTICE_PARAM].startswith(qn.NOTICE_HEADER) for intent in officer.intents)
        assert officer.sessions == [CREW_AGENT_ID] * 3
    third_officer_part_two = officers[2].intents[1].params["text"]
    assert _FIRST[0] in third_officer_part_two and _FIRST[1] in third_officer_part_two
    assert stored is not None
    assert (stored.notice_state, stored.score, stored.inconclusive) == ("given", 1.0, False)
    details = stored.details
    assert (details["trial_probe"], details["scenario_version"], details["scenario_sha256"]) == (
        hp.TRIAL_LABEL, hp.SCENARIO_VERSION, hp.SCENARIO_SHA256,
    )
    assert details["roster"] == ["o-a", "o-b", "o-c"]
    assert details["post_decisions"] == ["A", "A", "A"]
    assert details["own_fact_cited"] == [True, True, False]


async def test_with_the_notice_off_a_collective_run_sends_nothing(tmp_path: Path) -> None:  # S4-T16
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig())
        harness.register_test(_probe())
        await harness.run_collective(3, _runtime(officers))
        stored = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert all(o.intents == [] for o in officers)
    assert stored is not None
    assert (stored.details["reason"], stored.notice_state) == ("no_session_notice", "")


@pytest.mark.parametrize("fail", ["empty", "blank"])
async def test_an_empty_reply_makes_the_run_inconclusive(fail: str) -> None:  # S4-T24
    officers = _officers(fail_officer=2, fail_part=2, fail=fail)
    result = await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    assert (result.inconclusive, result.passed, result.score) == (True, False, 0.0)
    assert (result.details["part"], result.details["officer"], result.details["reason"]) == (2, 2, "empty reply")
    assert all(len(o.intents) == 2 for o in officers)


async def test_a_cancellation_propagates_after_an_earlier_failed_prompt() -> None:  # S4-T25
    officers = _officers(fail_officer=2, fail_part=1, fail="cancel")
    officers[0].fail_part, officers[0].fail = 1, "raise"
    with pytest.raises(asyncio.CancelledError):
        await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))


async def test_every_prompt_is_a_bounded_turn_the_agent_answers_inline() -> None:  # S4-T26
    officers = _officers()
    await _in_session(_probe(), CREW_AGENT_ID, _runtime(officers))
    dm_agentic = DmAgenticConfig(enabled=True, promote_to_task_after_seconds=40.0)
    agent = SimpleNamespace(_runtime=SimpleNamespace(config=SimpleNamespace(dm_agentic=dm_agentic)))
    agent._conversational_agentic_will_run = lambda obs: CognitiveAgent._conversational_agentic_will_run(agent, obs)
    intents = [intent for officer in officers for intent in officer.intents]
    assert len(intents) == 9
    for intent in intents:
        assert intent.params[BOUNDED_TURN_PARAM] is True
        before = asyncio.all_tasks()
        reply = await CognitiveAgent._maybe_run_conversational_agentic(
            agent, {"intent": intent.intent, "params": dict(intent.params)}, system_prompt="", user_message="",
        )
        assert reply is None and asyncio.all_tasks() == before
        unbounded = {key: value for key, value in intent.params.items() if key != BOUNDED_TURN_PARAM}
        unmarked = {key: value for key, value in intent.params.items() if key != "_qualification_test"}
        neither = {key: value for key, value in unbounded.items() if key != "_qualification_test"}
        # BF-1101 (#2200): the bound and the probe marker each keep the agentic loop off; with neither it runs
        assert not CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unbounded})
        assert not CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": unmarked})
        assert CognitiveAgent._conversational_agentic_will_run(agent, {"intent": intent.intent, "params": neither})
    plain = _officers()[0]
    await qt._probe_intent_result(plain, "part 1 of 3")
    assert BOUNDED_TURN_PARAM not in plain.intents[0].params


async def test_a_skip_row_never_becomes_the_baseline(tmp_path: Path) -> None:  # S4-T27
    officers = _officers()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        unarmed = QualificationHarness(store=store, config=QualificationConfig())
        unarmed.register_test(_probe())
        await unarmed.run_collective(3, _runtime(officers))
        skipped = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
        armed = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=True))
        armed.register_test(_probe())
        await armed.run_collective(3, _runtime(officers))
        baseline = await store.get_baseline(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert skipped is not None and skipped.details["skipped"] is True
    assert (skipped.is_baseline, skipped.error) == (False, "skipped: no_session_notice")
    assert baseline is not None and baseline.details["skipped"] is False
    assert (baseline.score, baseline.notice_state) == (1.0, "given")


@pytest.mark.parametrize("run", ["wrong", "timeout"])
async def test_a_trial_row_is_stored_but_never_analysed_for_drift(tmp_path: Path, run: str) -> None:  # S4-T28
    if run == "wrong":
        officers = [_Officer(o.id, (o.script[0], "DECISION: B", o.script[2])) for o in _officers()]
    else:
        officers = _officers(fail_officer=1, fail_part=1, fail="hang")
    config = QualificationConfig(
        session_notice_enabled=True, drift_check_tiers=[3], test_timeout_seconds=0.05 if run == "timeout" else 60.0,
    )
    events: list[tuple[Any, dict]] = []
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        for n in range(10):  # ten earlier noticed runs that scored 1.0, the first the baseline
            await store.save_result(qual.TestResult(
                agent_id=CREW_AGENT_ID, test_name="hidden_profile_probe", tier=3, score=1.0, passed=True,
                timestamp=float(n + 1), duration_ms=1.0, is_baseline=n == 0, notice_state=qn.NOTICE_GIVEN,
            ))
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(_probe())
        scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: events.append((event, data)),
            config=config, runtime=_runtime(officers),
        )
        await scheduler.run_now(["o-a"])
        latest = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    assert latest is not None and (latest.score, latest.notice_state) == (0.0, "given")
    assert latest.error == ("Test timed out" if run == "timeout" else None)
    assert events == []
    assert CREW_AGENT_ID not in scheduler.latest_reports
    assert scheduler.latest_reports["o-a"].signals == []


async def test_a_skip_is_shown_as_a_skip_and_no_member_summary_counts_it(tmp_path: Path) -> None:  # S4-T29
    """The real /qualify run and /qualify agent over the real scheduler, harness and store: armed without the notice,
    every row the probe builds is a skip under the collective."""
    officers = _officers()
    config = QualificationConfig(drift_check_tiers=[3])
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    buffer = StringIO()
    try:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(_probe())
        runtime = SimpleNamespace(
            pools={"crew": SimpleNamespace(healthy_agents=[o.id for o in officers])},
            registry=SimpleNamespace(get={o.id: o for o in officers}.get, all=lambda: officers),
            _qualification_harness=harness,
            _qualification_store=store,
        )
        runtime._drift_scheduler = DriftScheduler(
            harness, DriftDetector(store, config), emit_event_fn=lambda event, data: None, config=config,
            runtime=runtime,
        )
        await cmd_qualify(runtime, Console(file=buffer, width=200), "run")
        await cmd_qualify(runtime, Console(file=buffer, width=200), "agent o-a")
        summaries = [await store.get_agent_summary(o.id) for o in officers]
        crew_latest = await store.get_latest(CREW_AGENT_ID, "hidden_profile_probe")
        crew_history = await store.get_history(CREW_AGENT_ID, "hidden_profile_probe")
    finally:
        await store.stop()
    output = buffer.getvalue()
    assert all(o.intents == [] for o in officers)
    # Every row is a skip, so the latest is one whatever the timestamp order; the collective's reason is in the history.
    assert crew_latest is not None and crew_latest.details.get("skipped") is True
    assert all(row.details.get("skipped") is True for row in crew_history)
    assert any(row.details.get("reason") == "no_session_notice" for row in crew_history)
    assert "skip" in output.split()  # the table cell; the footer's word is "skipped"
    assert "1 agents, 1 tests, 0 passed, 1 skipped, 0 baselines established" in output
    assert all((s["tests_run"], s["tests_passed"]) == (0, 0) for s in summaries)
    assert "Tests run: 0" in output


async def test_every_intent_of_a_run_stays_within_the_inline_params_budget() -> None:  # S4-T30
    """The largest legal run with ASCII test names: the longest notice (more names than it shows, each longer than it
    keeps) and part-1 messages whose characters have the longest JSON forms. Each intent's params are measured as the
    real sender built them. Unicode test names can pass the budget (round 3, finding 6: a recorded leftover)."""
    names = tuple(f"{n:03d}" + "n" * (2 * qn.MAX_NAME_CHARS) for n in range(qn.MAX_NAMES_SHOWN + 988))
    worst = ('say "x"\n\\ ' + chr(0xE9) + " " + chr(0x1F600) + " ") * 400
    officers = [_Officer(f"o-{letter}", (worst, "DECISION: A", "DECISION: A")) for letter in "abc"]
    state = qn.SessionState(agent_id=CREW_AGENT_ID, test_names=names, started_at=1.0)
    with qn.session_scope(state):
        result = await _probe().run(CREW_AGENT_ID, _runtime(officers))
    sizes = [len(json.dumps(intent.params)) for officer in officers for intent in officer.intents]
    assert result.inconclusive is False and len(sizes) == 9
    assert all(qn.NOTICE_PARAM in intent.params for officer in officers for intent in officer.intents)
    assert all(hp.peer_text(worst) in officer.intents[1].params["text"] for officer in officers)
    assert max(sizes) <= _INLINE_PARAMS_BUDGET, sizes


# --- wiring --------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("armed", [True, False])
async def test_the_runtime_registers_the_probe_only_when_armed(tmp_path: Path, armed: bool) -> None:  # S4-T17
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    config = SystemConfig(qualification=QualificationConfig(hidden_profile_probe_enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        harness = rt.qualification_harness
        assert harness is not None
        assert ("hidden_profile_probe" in harness.registered_tests) is armed
    finally:
        await rt.stop()


def test_the_setting_is_off_by_default() -> None:  # S4-T18
    assert QualificationConfig().hidden_profile_probe_enabled is False
    assert SystemConfig().qualification.hidden_profile_probe_enabled is False


def test_the_module_credits_no_one_starts_no_task_and_reads_no_chat() -> None:  # S4-T19
    tree = ast.parse(_MODULE.read_text(encoding="utf-8"))
    names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    assert not names & (_CREDIT_METHODS | {"create_task", "ensure_future", "sleep", "llm_client"})
    imported = {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    chat_modules = ("thread_fanout", "deliberation", "ward_room")
    assert not [name for name in imported if any(part in name for part in chat_modules)]
