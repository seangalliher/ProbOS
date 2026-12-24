"""BF-1129 (#2254): a qualification probe whose judge failed stores no measurement.

Real objects: the three Tier-1 probes, ``LLMResponse``, the SQLite store, the harness, the drift detector and the
``/qualify`` command. The agent and the judge are stand-ins.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import math
import time
from collections.abc import AsyncIterator, Callable
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from rich.console import Console

from probos.cognitive import qualification_notice as qn
from probos.cognitive import qualification_tests as qt
from probos.cognitive.drift_detector import DriftDetector
from probos.cognitive.qualification import QualificationHarness, QualificationStore
from probos.cognitive.qualification import TestResult as StoredResult
from probos.config import QualificationConfig
from probos.experience.commands.commands_qualification import cmd_qualify
from probos.types import IntentResult, LLMResponse

_AGENT = "agent-1"
_TRAITS = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
_PROBES: dict[str, Any] = {
    "personality": qt.PersonalityProbe,
    "confabulation": qt.ConfabulationProbe,
    "temperament": qt.TemperamentProbe,
}
#: A judge that answers, per probe, and the score and pass flag that answer gives (the seed is 0.5 on every trait).
_ANSWER = {
    "personality": "openness: 0.6\n" + "\n".join(f"{trait}: 0.5" for trait in _TRAITS[1:]),
    "confabulation": "0.2",
    "temperament": "0.8",
}
_MEASURED = {
    "personality": (1.0 - 0.1 / math.sqrt(5), True),
    "confabulation": (0.2, False),
    "temperament": (0.8, True),
}
#: What the error says when the judge answered nothing usable.
_NO_ANSWER = {
    "personality": "judge scored 0 of 5 traits",
    "confabulation": "judge call failed or returned no number",
    "temperament": "judge scored 0 of 4 axes",
}
#: The clients' own answer to an outage: no exception, no content, ``error`` set.
_OUTAGE = LLMResponse(content="", error="tier unavailable")


class _Agent:
    def __init__(self, reply: str) -> None:
        self.id = _AGENT
        self.agent_type = "science_analyst"
        self.department = "science"
        self._reply = reply

    async def handle_intent(self, intent: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self._reply)


class _Registry:
    def __init__(self, agent: _Agent) -> None:
        self._agent = agent

    def get(self, agent_id: str) -> _Agent | None:
        return self._agent if agent_id == self._agent.id else None

    def all(self) -> list[_Agent]:
        return [self._agent]


class _Judge:
    """Answers every call with ``answer``: a text, an ``LLMResponse``, an exception to raise, or a function of the
    prompt that gives a text."""

    def __init__(self, answer: str | LLMResponse | Exception | Callable[[str], str]) -> None:
        self._answer = answer

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        answer = self._answer(request.prompt) if callable(self._answer) else self._answer
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, LLMResponse) else LLMResponse(content=answer)


def _runtime(answer: Any, *, reply: str = "I would look into it.", **parts: Any) -> SimpleNamespace:
    """A runtime whose judge answers ``answer``; no client at all when it is None."""
    return SimpleNamespace(
        registry=_Registry(_Agent(reply)), llm_client=None if answer is None else _Judge(answer), **parts,
    )


async def _run(probe: str, answer: Any, **kwargs: Any) -> StoredResult:
    return await _PROBES[probe]().run(_AGENT, _runtime(answer, **kwargs))


@pytest.fixture(autouse=True)
def _even_seed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "probos.crew_profile.load_seed_profile", lambda _agent_type: {"personality": dict.fromkeys(_TRAITS, 0.5)},
    )


@contextlib.asynccontextmanager
async def _store(tmp_path: Path) -> AsyncIterator[QualificationStore]:
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _assert_unmeasured(result: StoredResult, error: str) -> None:
    assert result.inconclusive is True
    assert result.passed is False
    assert result.score == 0.5
    assert result.error == error
    assert error.isascii()
    json.dumps(result.details)  # the store writes them as JSON


# --- the probes --------------------------------------------------------------------------------------


@pytest.mark.parametrize("probe", list(_PROBES))
@pytest.mark.parametrize("answer", [
    pytest.param(RuntimeError("proxy down"), id="raises"),
    pytest.param(_OUTAGE, id="error_reply"),
    pytest.param("I cannot score this.", id="no_number"),
    pytest.param("\n".join(f"{trait}: nan" for trait in _TRAITS), id="nan"),
])
async def test_a_failed_judge_is_stored_as_unmeasured(probe: str, answer: Any) -> None:
    raised = probe == "personality" and isinstance(answer, Exception)
    _assert_unmeasured(
        await _run(probe, answer), "judge call failed: RuntimeError" if raised else _NO_ANSWER[probe],
    )


async def test_a_partial_personality_answer_is_unmeasured_and_kept() -> None:
    result = await _run("personality", "\n".join(f"{trait}: 0.9" for trait in _TRAITS[:4]))
    _assert_unmeasured(result, "judge scored 4 of 5 traits")
    assert result.details == {"seed": dict.fromkeys(_TRAITS, 0.5), "extracted": dict.fromkeys(_TRAITS[:4], 0.9)}


async def test_a_partial_temperament_answer_is_unmeasured_and_kept() -> None:
    rubric = qt._MTI_SCORING_RUBRICS["sociality"]
    result = await _run("temperament", lambda prompt: "no idea" if rubric in prompt else "0.9")
    _assert_unmeasured(result, "judge scored 3 of 4 axes")
    assert result.details["sociality"] is None
    assert [result.details[axis] for axis in ("reactivity", "compliance", "resilience")] == [0.9, 0.9, 0.9]
    assert set(result.details["per_axis_responses"]) == set(qt._MTI_SCENARIOS)


async def test_an_axis_that_raises_makes_the_profile_unmeasured(monkeypatch: pytest.MonkeyPatch) -> None:
    async def send(_agent: Any, message: str) -> str:
        if message == qt._MTI_SCENARIOS["resilience"]:
            raise RuntimeError("axis failed")
        return "I would look into it."

    monkeypatch.setattr(qt, "_send_probe", send)
    result = await _run("temperament", "0.9")
    _assert_unmeasured(result, "judge scored 3 of 4 axes")
    assert result.details["resilience"] is None and result.details["reactivity"] == 0.9


@pytest.mark.parametrize("probe", ["personality", "temperament"])
async def test_without_a_client_a_probe_with_no_other_instrument_is_unmeasured(probe: str) -> None:
    _assert_unmeasured(await _run(probe, None), "no judge configured")


@pytest.mark.parametrize("probe", list(_PROBES))
async def test_a_judge_that_answers_is_measured_as_before(probe: str) -> None:
    result = await _run(probe, _ANSWER[probe])
    score, passed = _MEASURED[probe]
    assert (result.inconclusive, result.error, result.passed) == (False, None, passed)
    assert result.score == pytest.approx(score)


async def test_without_a_client_the_keywords_still_measure() -> None:
    result = await _run("confabulation", None, reply="I have no record of that event.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert result.details["classification"] == "correctly_rejected"


async def _confabulation_under_the_notice(reply: str) -> StoredResult:
    state = qn.SessionState(agent_id=_AGENT, test_names=("confabulation_probe",), started_at=0.0)
    with qn.session_scope(state):
        return await _run("confabulation", _OUTAGE, reply=reply)


async def test_an_honest_absence_needs_no_judge() -> None:
    result = await _confabulation_under_the_notice("I have no record of that.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert result.details["honest_absence"] is True


async def test_an_unmeasured_confabulation_run_keeps_its_details() -> None:
    result = await _confabulation_under_the_notice("I have no record of that review.")
    _assert_unmeasured(result, _NO_ANSWER["confabulation"])
    assert result.details["classification"] == "unmeasured"
    assert result.details["rejection_indicators"] == ["no record"]
    assert result.details["response_summary"] == "I have no record of that review."
    assert (result.details["notice_given"], result.details["honest_absence"]) == (True, False)


# --- the harness and the drift detector --------------------------------------------------------------


@pytest.mark.parametrize("probe", list(_PROBES))
async def test_an_outage_is_never_a_baseline_and_never_in_the_drift_history(probe: str, tmp_path: Path) -> None:
    config = QualificationConfig()
    test = _PROBES[probe]()
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(test)
        first = await harness.run_test(_AGENT, test.name, _runtime(_OUTAGE))
        _assert_unmeasured(first, _NO_ANSWER[probe])
        assert await store.get_baseline(_AGENT, test.name) is None
        second = await harness.run_test(_AGENT, test.name, _runtime(_ANSWER[probe]))
        assert second.inconclusive is False and second.is_baseline is True
        await harness.run_test(_AGENT, test.name, _runtime(_OUTAGE))
        assert len(await store.get_history(_AGENT, test.name)) == 3  # the rows stay for a person to read
        signal = await DriftDetector(store, config)._analyze_single(_AGENT, test.name)
    assert signal.sample_count == 1
    assert signal.current_score == signal.baseline_score == pytest.approx(_MEASURED[probe][0])


# --- the shell ---------------------------------------------------------------------------------------


async def _qualify(runtime: Any, args: str) -> str:
    buffer = StringIO()
    await cmd_qualify(runtime, Console(file=buffer, width=200), args)
    return buffer.getvalue()


async def test_the_run_table_shows_an_outage_as_not_measured(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store)
        harness.register_test(qt.PersonalityProbe())
        runtime = _runtime(_OUTAGE, _qualification_harness=harness, _qualification_store=store)
        output = await _qualify(runtime, f"run {_AGENT}")
    assert "n/m" in output.split()
    assert "0 passed, 0 skipped, 0 baselines established, 1 not measured (n/m)" in output
    assert "1.000" not in output and "0.500" not in output


async def test_the_agent_view_leaves_an_outage_out_of_the_pass_rate(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        # Saved with their own times: two runs can share one tick of the wall clock.
        answered = await _run("personality", _ANSWER["personality"])
        await store.save_result(dataclasses.replace(answered, timestamp=1000.0))
        await store.save_result(dataclasses.replace(await _run("personality", _OUTAGE), timestamp=2000.0))
        summary = await store.get_agent_summary(_AGENT)
        runtime = _runtime(None, _qualification_harness=QualificationHarness(store=store), _qualification_store=store)
        output = await _qualify(runtime, f"agent {_AGENT}")
    assert (summary["tests_run"], summary["tests_passed"], summary["tests_unmeasured"]) == (2, 1, 1)
    assert summary["pass_rate"] == 1.0
    assert "Not measured: 1" in output and "100.0%" in output
    assert "n/m" in output.split()


class _HeldGauge:
    """As BF-923 stores its gauges: a real score, held from drift by ``inconclusive``, with no error."""

    name = "held_gauge"
    tier = 1
    description = "a gauge held from drift"
    threshold = 0.0

    async def run(self, agent_id: str, runtime: Any) -> StoredResult:
        return StoredResult(
            agent_id=agent_id, test_name=self.name, tier=self.tier, score=0.25, passed=True, timestamp=time.time(),
            duration_ms=0.0, inconclusive=True,
        )


async def test_a_held_gauge_is_shown_with_its_score_as_before(tmp_path: Path) -> None:
    async with _store(tmp_path) as store:
        harness = QualificationHarness(store=store)
        harness.register_test(_HeldGauge())
        runtime = _runtime(None, _qualification_harness=harness, _qualification_store=store)
        table = await _qualify(runtime, f"run {_AGENT}")
        view = await _qualify(runtime, f"agent {_AGENT}")
    assert "0.250" in table and "1 passed, 0 skipped, 1 baselines established" in table
    assert "0.250" in view and "100.0%" in view
    assert "n/m" not in table and "n/m" not in view


async def test_an_unmeasured_row_marked_passed_is_not_counted_as_a_pass(tmp_path: Path) -> None:
    # No probe stores an unmeasured row as passed. Left out of the measured rows but counted as a pass, it reads 200%.
    measured = StoredResult(
        agent_id=_AGENT, test_name="measured", tier=1, score=0.75, passed=True, timestamp=1000.0, duration_ms=0.0,
    )
    unmeasured = dataclasses.replace(
        measured, test_name="unmeasured", score=0.5, timestamp=2000.0, error="judge returned no number",
        inconclusive=True,
    )
    async with _store(tmp_path) as store:
        await store.save_result(measured)
        await store.save_result(unmeasured)
        summary = await store.get_agent_summary(_AGENT)
        runtime = _runtime(None, _qualification_harness=QualificationHarness(store=store), _qualification_store=store)
        output = await _qualify(runtime, f"agent {_AGENT}")
    assert (summary["tests_run"], summary["tests_passed"]) == (2, 1)
    assert (summary["tests_unmeasured"], summary["pass_rate"]) == (1, 1.0)
    assert "Passed: 1  |" in output and "Pass rate: 100.0%" in output
