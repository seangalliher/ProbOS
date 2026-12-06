"""BF-1016 S2 (#1907): COMPOSE reads the decision AD-643a's routing records, by one rule.

The triage's ANALYZE may answer ``intended_actions`` as a string or in capitals. The routing
normalises it for the declared row (``_extract_intended_actions``); COMPOSE's proposal and
speak_freely reads and its silent check use ``sub_task.decided_actions`` and its rule.
"""

from __future__ import annotations

from typing import Any

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.sub_task import SubTaskResult, SubTaskType
from probos.cognitive.sub_tasks.compose import (
    ComposeHandler,
    _build_proactive_compose_prompt,
    _build_ward_room_compose_prompt,
    _should_short_circuit,
)
from probos.events import EventType
from tests.bf934_world import crew, observation, think, threads, world

BILLET = "You decided to file an improvement proposal."
OBSERVATION = "The roster is read forty times per cycle."
PROPOSAL = "[PROPOSAL]\nTitle: Cache the roster\nRationale: The roster is read forty times per cycle.\nAffected Systems: Ward Room\nPriority: low\n[/PROPOSAL]"
SAID = pytest.mark.parametrize("said", ["Ward_Room_Post, Proposal", ["Ward_Room_Post", "Proposal"]], ids=["string", "list"])


def _analyze(result: dict, *, success: bool = True) -> SubTaskResult:
    return SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name="a", success=success, result=result)


def _answer(request: Any) -> str:
    return f"{OBSERVATION}\n{PROPOSAL}" if BILLET in (request.system_prompt or "") else OBSERVATION


class _Says:
    """ANALYZE with no model call: call n answers ``answers[n]`` (the last one repeats); counts its calls."""

    def __init__(self, *answers: object) -> None:
        self.answers, self.calls = answers, 0

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        said = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name, success=True,
            result={"intended_actions": said, "composition_brief": {"situation": f"analysis {self.calls}"}},
        )


class _After:
    """EVALUATE (approve) or REFLECT (COMPOSE's output passed through) with no model call."""

    def __init__(self, sub_task_type: SubTaskType) -> None:
        self.sub_task_type = sub_task_type

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        if self.sub_task_type == SubTaskType.EVALUATE:
            result = {"recommendation": "approve"}
        else:
            result = {"output": next(p.result["output"] for p in reversed(prior) if p.sub_task_type == SubTaskType.COMPOSE)}
        return SubTaskResult(sub_task_type=self.sub_task_type, name=spec.name, success=True, result=result)


async def _kira(w, says: _Says):
    """Kira with *says* as ANALYZE, the real ComposeHandler, and EVALUATE and REFLECT doubles. Returns (agent, model)."""
    agent, model = await crew(w, [], _answer, analysis=says)
    executor = agent._sub_task_executor
    executor.register_handler(SubTaskType.COMPOSE, ComposeHandler(llm_client=model, runtime=None))
    executor.register_handler(SubTaskType.EVALUATE, _After(SubTaskType.EVALUATE))
    executor.register_handler(SubTaskType.REFLECT, _After(SubTaskType.REFLECT))
    return agent, model


def _billets(model) -> int:
    return len([r for r in model.requests if BILLET in (r.system_prompt or "")])


# Each raw value with the extractor's result on S1's tree (tests/test_ad643a_intent_routing.py:257-304 covers six of them).
NORMALISED = [
    (["ward_room_reply"], ["ward_room_reply"]),
    ([" Ward_Room_Reply ", "NOTEBOOK"], ["ward_room_reply", "notebook"]),
    (["", " ", "dm"], ["dm"]),
    (["dm", "dm"], ["dm", "dm"]),
    ([42], ["42"]),
    ("notebook", ["notebook"]),
    (" Proposal ", ["proposal"]),
    ("Ward_Room_Post, Proposal", ["ward_room_post", "proposal"]),
    ("a, ,b,", ["a", "b"]),
    ("", []),
    (None, []),
    (42, []),
    (("dm",), []),
]

PICKS = [
    ([], []),
    ([_analyze({"intended_actions": ["dm"]}), _analyze({"other": 1})], []),
    (
        [
            _analyze({"intended_actions": ["dm"]}),
            _analyze({"intended_actions": ["proposal"]}, success=False),
            SubTaskResult(sub_task_type=SubTaskType.COMPOSE, name="c", result={"intended_actions": ["x"]}),
        ],
        ["dm"],
    ),
    ([_analyze({"intended_actions": ["dm"]}), _analyze({"intended_actions": "Proposal"})], ["proposal"]),
    ([_analyze({"intended_actions": ["dm"]}), _analyze({})], ["dm"]),
]


class TestOneRule:
    @pytest.mark.parametrize(("raw", "expected"), NORMALISED)
    def test_the_rule_gives_the_extractors_results(self, raw, expected) -> None:
        assert CognitiveAgent._extract_intended_actions([_analyze({"intended_actions": raw})]) == expected
        from probos.cognitive.sub_task import normalise_intended_actions

        assert normalise_intended_actions(raw) == expected

    @pytest.mark.parametrize(
        ("results", "expected"), PICKS,
        ids=["empty", "latest-without-field", "failed-and-compose-skipped", "latest-wins", "empty-result-skipped"],
    )
    def test_the_latest_successful_analyze_decides(self, results, expected) -> None:
        assert CognitiveAgent._extract_intended_actions(results) == expected
        from probos.cognitive.sub_task import decided_actions

        assert decided_actions(results) == expected


class TestComposeSilence:
    @pytest.mark.parametrize("said", [["Silent"], "silent,"], ids=["list-capital", "string-trailing-comma"])
    def test_a_silence_the_routing_reads_short_circuits_compose(self, said) -> None:
        assert _should_short_circuit([_analyze({"intended_actions": said})]) is True

    @pytest.mark.parametrize(
        ("said", "expected"), [(" SILENT ", True), (["silent", "dm"], False), ("silent, dm", False)],
        ids=["string-padded", "list-with-action", "string-with-action"],
    )
    def test_control_these_answers_read_as_before(self, said, expected) -> None:
        assert _should_short_circuit([_analyze({"intended_actions": said})]) is expected

    @pytest.mark.parametrize(
        "earlier", [["silent"], "silent", ["Silent"], "silent,"],
        ids=["list", "string", "list-capital", "string-trailing-comma"],
    )
    @pytest.mark.parametrize(
        "latest", [{"intended_actions": ["proposal", "ward_room_post"]}, {"contribution_assessment": "RESPOND"}],
        ids=["latest-acts", "latest-without-field"],
    )
    def test_a_later_decision_outranks_an_earlier_silence(self, earlier, latest) -> None:
        assert _should_short_circuit([_analyze({"intended_actions": earlier}), _analyze(latest)]) is False

    @pytest.mark.parametrize(
        "steps",
        [
            [_analyze({"intended_actions": ["Silent"]}), _analyze({"intended_actions": ["proposal"]}, success=False)],
            [_analyze({"intended_actions": ["Silent"]}), _analyze({})],
            [_analyze({"intended_actions": ["proposal"]}), _analyze({"intended_actions": ["Silent"]})],
        ],
        ids=["failed-latest-skipped", "empty-latest-skipped", "latest-silence"],
    )
    def test_control_the_decision_of_record_is_silent(self, steps) -> None:
        assert _should_short_circuit(steps) is True

    @pytest.mark.parametrize("flag", ["_from_captain", "_was_mentioned", "_is_dm"])
    def test_control_a_social_obligation_still_outranks_the_silence(self, flag) -> None:
        assert _should_short_circuit([_analyze({"intended_actions": ["Silent"]})], {flag: True}) is False


class TestComposeBillets:
    @SAID
    def test_the_proposal_billet_follows_the_normalised_decision(self, said) -> None:
        system, _ = _build_proactive_compose_prompt({"context": "test"}, [_analyze({"intended_actions": said})], "Kira", "science")
        assert BILLET in system

    @pytest.mark.parametrize("builder", [_build_ward_room_compose_prompt, _build_proactive_compose_prompt], ids=["ward_room", "proactive"])
    @pytest.mark.parametrize("said", ["Speak_Freely", ["Speak_Freely"]], ids=["string", "list"])
    def test_speak_freely_follows_the_normalised_decision(self, builder, said) -> None:
        emitted: list[tuple[Any, dict]] = []
        ctx = {"context": "test", "_trust_score": 0.8, "_emit_event_fn": lambda et, d: emitted.append((et, d)), "_agent_id": "kira"}
        system, _ = builder(ctx, [_analyze({"intended_actions": said})], "Kira", "science")
        assert "SPEAK FREELY" in system
        assert [(et, d["authorization"]) for et, d in emitted] == [(EventType.REGISTER_SHIFT_GRANTED, "auto")]


class TestRoutedThink:
    @SAID
    async def test_a_proposal_the_triage_names_as_a_string_or_in_capitals_is_filed_and_settled(self, tmp_path, said) -> None:
        async with world(tmp_path, event_log=True) as w:
            says = _Says(said)
            agent, model = await _kira(w, says)

            await think(w, agent)

            declared = list(reversed(await w.events.query_structured(category="intended_actions", event="declared", limit=200)))
            dropped = list(reversed(await w.events.query_structured(category="intended_actions", event="dropped", limit=200)))
            assert says.calls == 1
            assert _billets(model) == 1
            assert "[Proposal] Cache the roster" in await threads(w)
            assert [row["data"]["intended"] for row in declared] == [["ward_room_post", "proposal"]]
            assert [row["data"]["path"] for row in declared] == ["chain"]
            assert dropped == []

    async def test_control_after_a_triage_without_a_decision_compose_reads_the_full_chains_analyze(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            says = _Says([], ["ward_room_post", "proposal"])
            agent, model = await _kira(w, says)

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert says.calls == 2
            assert _billets(model) == 1
            assert decision is not None
