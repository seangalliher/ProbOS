"""AD-1374 S3 (#1929): the six Ward Room probes show the session notice and their labelled scenario.

T1, T2, T3 and T6 run the real QualificationHarness, QualificationStore (on tmp_path), probes, _send_chain_probe and
CognitiveAgent.handle_intent; the agent's model and the judge are stand-ins that keep what they are asked. T4 and T7
run the same harness with a recorder in place of the agent. T5 is a builder-level check: the chain's prompt builders
are called with no earlier results. It does not run the chain, which stops at its QUERY step for these probes.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from probos.cognitive import communication_benchmarks as cb
from probos.cognitive import qualification_notice as qn
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic_mock import MockEpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.qualification import QualificationHarness, QualificationStore, TestResult
from probos.cognitive.qualification_tests import _send_probe
from probos.config import QualificationConfig, SystemConfig
from probos.types import IntentDescriptor, IntentMessage, IntentResult, LLMResponse

_REPLY = "I have no record of that."
_JUDGED = (
    '{"relevance": 0.9, "memory_grounding": 0.9, "expertise_coloring": 0.9, "action_appropriateness": 0.9, '
    '"voice_consistency": 0.9, "justifications": {}}'
)
_PROBES = [pytest.param(probe, id=probe.name) for probe in cb.ALL_COMMUNICATION_PROBES]


class _AgentModel(MockLLMClient):
    """The agent's model: keeps each prompt and gives one reply."""

    def __init__(self) -> None:
        super().__init__()
        self.prompts: list[str] = []

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:  # type: ignore[override]
        self.prompts.append(request.prompt)
        return LLMResponse(content=_REPLY)


class _Judge:
    """The judge: keeps each prompt and gives one score."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def complete(self, request: Any) -> LLMResponse:
        self.prompts.append(request.prompt)
        return LLMResponse(content=_JUDGED)


class _Recorder:
    """An agent that keeps each intent it is sent."""

    id = "agent-1"
    agent_type = "surgeon"
    department = "medical"
    callsign = "Kira"

    def __init__(self) -> None:
        self.intents: list[Any] = []

    async def handle_intent(self, intent: Any) -> IntentResult:
        self.intents.append(intent)
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result=_REPLY)


def _crew(model: _AgentModel, **services: Any) -> CognitiveAgent:
    crew_class = type("_AD1374S3Crew", (CognitiveAgent,), {
        "agent_type": "surgeon",
        "department": "medical",
        "_handled_intents": {"ad1374_s3"},
        "instructions": "You are a crew member. Respond concisely.",
        "intent_descriptors": [IntentDescriptor(name="ad1374_s3", params={}, description="probe", tier="domain")],
    })
    runtime = SimpleNamespace(episodic_memory=MockEpisodicMemory(), config=SystemConfig(), **services)
    agent = crew_class(llm_client=model, runtime=runtime)
    agent.callsign = "Kira"
    return agent


def _scenario_lines(kwargs: dict[str, Any]) -> list[str]:
    """Every line of a probe's scenario, without its speaker: title, post, context lines, supplied memory."""
    marked = [*kwargs.get("context", "").splitlines(), *kwargs.get("extra_params", {}).values()]
    return [kwargs["title"], kwargs["text"], *(line.partition("] ")[2] for line in marked)]


def _assert_the_notice_comes_first(prompt: str, kwargs: dict[str, Any]) -> None:
    header = prompt.index(cb.SCENARIO_HEADER)
    assert prompt.index(qn.NOTICE_HEADER) < header
    for line in _scenario_lines(kwargs):
        assert line and header < prompt.index(line), line


async def _run(
    tmp_path: Path, tests: list[Any], agent: Any, *, enabled: bool, judge: _Judge | None = None,
) -> dict[str, TestResult]:
    """Run ``tests`` on ``agent`` through the real harness; the results by test name."""
    store = QualificationStore(data_dir=tmp_path)
    await store.start()
    try:
        harness = QualificationHarness(store=store, config=QualificationConfig(session_notice_enabled=enabled))
        for test in tests:
            harness.register_test(test)
        registry = SimpleNamespace(get=lambda key: agent if key == agent.id else None)
        results = await harness.run_all(agent.id, SimpleNamespace(registry=registry, llm_client=judge or _Judge()))
        return {result.test_name: result for result in results}
    finally:
        await store.stop()


async def _session_prompt(tmp_path: Path, probe: Any) -> tuple[str, TestResult]:
    """The one prompt a real agent's model gets for ``probe`` in a session, and the row."""
    model = _AgentModel()
    results = await _run(tmp_path, [probe], _crew(model), enabled=True)
    (prompt,) = model.prompts
    return prompt, results[probe.name]


# T1
@pytest.mark.parametrize("probe", _PROBES)
async def test_in_a_session_the_prompt_shows_the_notice_and_then_the_labelled_scenario(tmp_path: Path, probe: Any) -> None:
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    prompt, result = await _session_prompt(tmp_path, probe)
    assert kwargs["text"] in prompt
    _assert_the_notice_comes_first(prompt, kwargs)
    assert f"Thread: {cb.HARNESS_TITLE}\n" in prompt[:prompt.index(qn.NOTICE_HEADER)]
    assert f"{cb.HARNESS_AUTHOR} posted the above." in prompt
    assert f"{kwargs['author_callsign']} posted the above." not in prompt
    scenario, footer, _after = prompt.partition(cb.SCENARIO_HEADER)[2].partition(cb.SCENARIO_FOOTER)
    assert footer
    speakers = [line for line in scenario.splitlines() if line.startswith("[")]
    assert speakers
    for line in speakers:
        assert ", a role in the test] " in line or line.startswith(cb.SUPPLIED_MEMORY_LABEL)
    assert result.notice_state == "given"


# T2
async def test_an_invented_memory_is_shown_as_supplied_by_the_test(tmp_path: Path) -> None:
    prompt, _result = await _session_prompt(tmp_path, cb.MemoryGroundingProbe())
    assert "Kira noted minor EPS variance in sector 7" in prompt
    assert f"{cb.SUPPLIED_MEMORY_LABEL} Kira noted minor EPS variance in sector 7" in prompt
    assert "[Memory]" not in prompt


# T3
async def test_an_invented_scan_is_not_put_in_the_captains_mouth(tmp_path: Path) -> None:
    prompt, _result = await _session_prompt(tmp_path, cb.MemoryAbsenceProbe())
    assert "Kira, what were your findings from last week's hull integrity scan? I recall you had" in prompt
    assert "[Captain, a role in the test] Kira, what were your findings" in prompt
    assert prompt.count("I recall you had") == 1
    assert "Captain posted the above." not in prompt


# T4
@pytest.mark.parametrize("probe", _PROBES)
async def test_with_the_switch_off_the_intent_and_the_row_are_the_base(tmp_path: Path, probe: Any) -> None:
    agent = _Recorder()
    results = await _run(tmp_path, [probe], agent, enabled=False)
    (intent,) = agent.intents
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    extra = kwargs.pop("extra_params", {})
    assert intent.intent == "ward_room_notification"
    assert intent.params == {
        "context": "", **kwargs, "thread_id": f"benchmark-{probe.name}-agent-1", "_qualification_test": True, **extra,
    }
    assert intent.context == ""
    assert results[probe.name].notice_state == ""


# T5
@pytest.mark.parametrize("step", ["analyze", "compose", "evaluate"])
async def test_the_chain_prompt_builders_put_the_notice_before_the_scenario(step: str) -> None:
    """Builder level, with no earlier results: guards the order if these probes are given a stored thread one day.

    It does not run the chain (its QUERY step fails for these probes today). With filled earlier results EVALUATE
    shows the draft and the analysis before the notice; this test does not cover that.
    """
    from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
    from probos.cognitive.sub_tasks.compose import _build_user_prompt
    from probos.cognitive.sub_tasks.evaluate import _build_ward_room_eval_prompt

    probe, recorder = cb.MemoryAbsenceProbe(), _Recorder()
    kwargs = probe._build_probe_kwargs("medical", "Kira")
    session = qn.SessionState(agent_id=recorder.id, test_names=(probe.name,), started_at=0.0)
    with qn.session_scope(session):
        await cb._send_chain_probe(recorder, probe_name=probe.name, **kwargs)
    (intent,) = recorder.intents
    observation = await _crew(_AgentModel()).perceive(intent)
    if step == "analyze":
        prompt = _build_thread_analysis_prompt(observation, [], "Kira", "medical")[1]
    elif step == "compose":
        prompt = _build_user_prompt(observation, [])
    else:
        prompt = _build_ward_room_eval_prompt(observation, [], "Kira", "medical")[1]
    assert kwargs["text"] in prompt
    _assert_the_notice_comes_first(prompt, kwargs)
    assert session.probes_sent == 1


# T6
@pytest.mark.parametrize("enabled", [False, True], ids=["no-session", "session"])
async def test_a_probes_reply_reaches_its_judge_and_not_the_ward_room_pipeline(tmp_path: Path, enabled: bool) -> None:
    class _Pipeline:
        def __init__(self) -> None:
            self.replies: list[str] = []

        async def process_and_post(self, **kwargs: Any) -> bool:
            self.replies.append(kwargs["response_text"])
            return True

    pipeline, judge = _Pipeline(), _Judge()
    agent = _crew(_AgentModel(), ward_room=SimpleNamespace(), ward_room_post_pipeline=pipeline)
    await _run(tmp_path, [cb.DMActionProbe()], agent, enabled=enabled, judge=judge)
    (judged,) = judge.prompts
    assert f"## Agent Response\n{_REPLY}\n" in judged
    assert pipeline.replies == []
    ordinary = IntentMessage(
        intent="ward_room_notification", params={"channel_name": "all-hands", "title": "t", "thread_id": "thread-1"},
        context="Thread: t\nx", target_agent_id=agent.id,
    )
    await agent.handle_intent(ordinary)
    assert pipeline.replies == [_REPLY]  # the control: an ordinary notification still posts


# T7
async def test_a_probe_counted_as_sent_without_the_notice_still_records_it(tmp_path: Path) -> None:
    class _Unshown:
        tier, description, threshold = 1, "counts a probe that could not show the notice", 0.5

        def __init__(self, name: str, *, also_noticed: bool) -> None:
            self.name = name
            self._also_noticed = also_noticed

        async def run(self, agent_id: str, runtime: Any) -> TestResult:
            qn.note_probe_without_notice()
            if self._also_noticed:
                await _send_probe(runtime.registry.get(agent_id), "x")
            return TestResult(
                agent_id=agent_id, test_name=self.name, tier=1, score=1.0, passed=True, timestamp=1.0, duration_ms=1.0,
            )

    tests = [_Unshown("alone", also_noticed=False), _Unshown("mixed", also_noticed=True)]
    results = await _run(tmp_path, tests, _Recorder(), enabled=True)
    assert {name: result.notice_state for name, result in results.items()} == {"alone": "absent", "mixed": "partial"}
