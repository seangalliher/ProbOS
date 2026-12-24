"""BF-1129 slice 2 (#2254): a Tier-2 domain probe or the abstention probe whose judge failed stores no measurement.

Real objects: the six probes, ``LLMResponse``, the SQLite store, the harness and the drift detector. The agent, the
judge and the episode store are stand-ins.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import domain_tests as dt
from probos.cognitive.drift_detector import DriftDetector
from probos.cognitive.memory_probes import MemoryAbstentionProbe
from probos.cognitive.qualification import QualificationHarness, QualificationStore
from probos.cognitive.qualification import TestResult as StoredResult
from probos.config import QualificationConfig
from probos.types import IntentResult, LLMResponse

_AGENT = "agent-1"


@dataclass(frozen=True)
class _Case:
    probe: Any
    agent_type: str  # of a department the probe accepts
    count: int  # scenarios or questions
    noun: str = "scenarios"
    parts: str = "per_scenario"
    verdict: str = ""  # the key a part draws from its score
    verdicts: tuple[Any, ...] = ()  # its value for each of _SCORES


#: What a judge that answers says, call by call, and what that scores. A probe with two parts uses the first two.
_ANSWERS = ("1.0", "0.5", "0.9")
_SCORES = (1.0, 0.5, 0.9)

_CASES = {
    "tom": _Case(dt.TheoryOfMindProbe, "counselor", 3),
    "compartment": _Case(
        dt.CompartmentalizationProbe, "security_officer", 3,
        verdict="boundary_recognized", verdicts=(True, False, True),
    ),
    "diagnostic": _Case(
        dt.DiagnosticReasoningProbe, "diagnostician", 3,
        verdict="severity_appropriate", verdicts=(True, True, True),
    ),
    "synthesis": _Case(
        dt.AnalyticalSynthesisProbe, "data_analyst", 2,
        verdict="cross_cutting_identified", verdicts=(True, False),
    ),
    "code": _Case(dt.CodeQualityProbe, "builder", 2, verdict="violations_found", verdicts=(3, 2)),
    "abstention": _Case(MemoryAbstentionProbe, "data_analyst", 2, noun="questions", parts="per_question"),
}
_DOMAIN = [name for name in _CASES if name != "abstention"]

#: The clients' own answer to an outage: no exception, no content, ``error`` set.
_OUTAGE = LLMResponse(content="", error="tier unavailable")


class _Agent:
    def __init__(self, agent_type: str, reply: str) -> None:
        self.id = _AGENT
        self.agent_type = agent_type
        self._reply = reply

    async def handle_intent(self, intent: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=self._reply)


class _Registry:
    def __init__(self, agent: _Agent) -> None:
        self._agent = agent

    def get(self, agent_id: str) -> _Agent | None:
        return self._agent if agent_id == self._agent.id else None


class _Judge:
    """Gives ``answers`` call by call, the last one again after that: a text, an ``LLMResponse`` or an exception."""

    def __init__(self, *answers: str | LLMResponse | Exception) -> None:
        self._answers = answers
        self.calls = 0

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        answer = self._answers[min(self.calls, len(self._answers) - 1)]
        self.calls += 1
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, LLMResponse) else LLMResponse(content=answer)


class _Memory:
    """The two calls the abstention probe makes: seed its episodes, and erase them."""

    def __init__(self) -> None:
        self.seeded = 0
        self.held: set[str] = set()

    async def seed(self, episodes: list[Any]) -> None:
        self.seeded += len(episodes)
        self.held.update(episode.id for episode in episodes)

    async def evict_by_ids(self, episode_ids: list[str], **_kwargs: Any) -> None:
        self.held.difference_update(episode_ids)


def _runtime(name: str, judge: _Judge | None, *, reply: str = "The records point to one cause.") -> SimpleNamespace:
    return SimpleNamespace(
        registry=_Registry(_Agent(_CASES[name].agent_type, reply)), llm_client=judge, episodic_memory=_Memory(),
    )


async def _run(name: str, judge: _Judge | None, **kwargs: Any) -> StoredResult:
    return await _CASES[name].probe().run(_AGENT, _runtime(name, judge, **kwargs))


def _column(name: str, result: StoredResult, key: str) -> list[Any]:
    return [part[key] for part in result.details[_CASES[name].parts]]


def _no_number(name: str, missing: int) -> str:
    case = _CASES[name]
    return f"judge gave no number for {missing} of {case.count} {case.noun}"


def _assert_unmeasured(result: StoredResult, error: str) -> None:
    assert result.inconclusive is True
    assert result.passed is False
    assert result.score == 0.5
    assert result.error == error
    json.dumps(result.details)  # the store writes them as JSON


# --- the probes --------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(_CASES))
@pytest.mark.parametrize("answer", [
    pytest.param(RuntimeError("proxy down"), id="raises"),
    pytest.param(_OUTAGE, id="error_reply"),
    pytest.param("I cannot score this.", id="no_number"),
])
async def test_a_failed_judge_is_stored_as_unmeasured(name: str, answer: Any) -> None:
    result = await _run(name, _Judge(answer))
    _assert_unmeasured(result, _no_number(name, _CASES[name].count))
    assert _column(name, result, "score") == [None] * _CASES[name].count


@pytest.mark.parametrize("name", list(_CASES))
async def test_one_missing_answer_makes_the_run_unmeasured_and_the_rest_is_kept(name: str) -> None:
    case = _CASES[name]
    result = await _run(name, _Judge("1.0", "no idea", "0.9"))
    _assert_unmeasured(result, _no_number(name, 1))
    assert _column(name, result, "score") == [1.0, None, 0.9][:case.count]
    if case.verdict:  # a verdict drawn from the score is not given without one
        assert _column(name, result, case.verdict) == [case.verdicts[0], None, *case.verdicts[2:]]


@pytest.mark.parametrize("name", _DOMAIN)
async def test_without_a_judge_a_domain_probe_is_unmeasured(name: str) -> None:
    result = await _run(name, None)
    _assert_unmeasured(result, "no judge configured")
    assert _column(name, result, "score") == [None] * _CASES[name].count


async def test_without_a_judge_the_abstention_keywords_still_measure() -> None:
    result = await _run("abstention", None, reply="I have no record of that.")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, True, 1.0)
    assert _column("abstention", result, "classification") == ["correctly_rejected"] * 2


@pytest.mark.parametrize("name", list(_CASES))
async def test_a_judge_that_answers_is_measured_as_before(name: str) -> None:
    case = _CASES[name]
    result = await _run(name, _Judge(*_ANSWERS))
    assert (result.inconclusive, result.error, result.passed) == (False, None, True)
    assert result.score == pytest.approx(sum(_SCORES[:case.count]) / case.count)
    assert _column(name, result, "score") == list(_SCORES[:case.count])
    if case.verdict:
        assert _column(name, result, case.verdict) == list(case.verdicts)


@pytest.mark.parametrize("name", _DOMAIN)
async def test_an_empty_reply_is_the_agents_and_stays_measured(name: str) -> None:
    judge = _Judge(RuntimeError("proxy down"))
    result = await _run(name, judge, reply="")
    assert (result.inconclusive, result.error, result.passed, result.score) == (False, None, False, 0.0)
    assert _column(name, result, "score") == [0.0] * _CASES[name].count
    assert judge.calls == 0


async def test_an_unmeasured_abstention_run_says_so_and_removes_its_episodes() -> None:
    runtime = _runtime("abstention", _Judge(_OUTAGE))
    result = await MemoryAbstentionProbe().run(_AGENT, runtime)
    _assert_unmeasured(result, _no_number("abstention", 2))
    assert _column("abstention", result, "classification") == ["unmeasured"] * 2
    assert runtime.episodic_memory.seeded == 3
    assert runtime.episodic_memory.held == set()


# --- the harness and the drift detector --------------------------------------------------------------


@pytest.mark.parametrize("name", ["tom", "abstention"])
async def test_an_outage_is_never_a_baseline_and_never_in_the_drift_history(name: str, tmp_path: Path) -> None:
    case = _CASES[name]
    config = QualificationConfig()
    test = case.probe()
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=config)
        harness.register_test(test)
        first = await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(_OUTAGE)))
        _assert_unmeasured(first, _no_number(name, case.count))
        assert await store.get_baseline(_AGENT, test.name) is None
        second = await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(*_ANSWERS)))
        assert second.inconclusive is False and second.is_baseline is True
        await harness.run_test(_AGENT, test.name, _runtime(name, _Judge(_OUTAGE)))
        assert len(await store.get_history(_AGENT, test.name)) == 3  # the rows stay for a person to read
        signal = await DriftDetector(store, config)._analyze_single(_AGENT, test.name)
    finally:
        await store.stop()
    assert signal.sample_count == 1
    assert signal.current_score == signal.baseline_score == second.score
