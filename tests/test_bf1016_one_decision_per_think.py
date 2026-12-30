"""BF-1016 (#1907): a routed chain think decides once; phase 2 runs on the triage's QUERY and ANALYZE results.

TestExecutorSeeds: ``SubTaskExecutor.execute(..., seed_results=...)`` shows every handler the seeds
ahead of the chain's own results. A seed is not a step: it is not run, journalled, traced,
published or counted, and it satisfies no ``depends_on``.

TestOneDecisionPerThink: the routed think (``CognitiveAgent._execute_chain_with_intent_routing``) runs
ANALYZE once, in triage. Phase 2 passes the triage's QUERY and ANALYZE results as seeds, so COMPOSE,
EVALUATE and REFLECT read the decision the ledger recorded, and ``chain_steps`` counts the seeds. A1
crosses the seam from the think cycle (the real ComposeHandler, the real extraction, the real ledger);
A2 to A6 call the routing function and read what each phase-2 handler was shown; A6 runs them
through an executor whose execute() takes no seed_results. A7 calls ``_execute_sub_task_chain`` with a
seed list that a handler empties mid-chain: the count and the composition brief still read the seeds given at the call.
"""

import asyncio
from types import SimpleNamespace

import pytest

from probos.cognitive.sub_task import (
    SubTaskChain,
    SubTaskChainError,
    SubTaskExecutor,
    SubTaskResult,
    SubTaskSpec,
    SubTaskType,
)
from probos.cognitive.sub_tasks.compose import ComposeHandler
from tests.bf934_world import crew, observation, think, threads, world

BILLET = "You decided to file an improvement proposal."
OBSERVATION = "The roster is read forty times per cycle."
PROPOSAL = "[PROPOSAL]\nTitle: Cache the roster\nRationale: The roster is read forty times per cycle.\nAffected Systems: Ward Room\nPriority: low\n[/PROPOSAL]"
SEEDS = (
    SubTaskResult(sub_task_type=SubTaskType.QUERY, name="q", tokens_used=500),
    SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name="a", tokens_used=700, result={"intended_actions": ["ward_room_post"]}),
)


def _seen(prior) -> list[tuple[str, str]]:
    return [(p.sub_task_type.value, p.name) for p in prior]


class _TwoMinds:
    """ANALYZE with no model call: the first call decides *first*, a later call *later* (the second decision BF-1016 removes)."""

    def __init__(self, first: list[str], later: list[str]) -> None:
        self.first, self.later, self.calls = first, later, 0

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        self.calls += 1
        intended = self.first if self.calls == 1 else self.later
        return SubTaskResult(
            sub_task_type=SubTaskType.ANALYZE, name=spec.name, success=True,
            result={"intended_actions": list(intended), "composition_brief": {"situation": f"analysis {self.calls}"}},
        )


class _Phase2:
    """COMPOSE, EVALUATE or REFLECT with no model call; records the prior results it is given.
    With result=None it is REFLECT passing COMPOSE's output through."""

    def __init__(self, sub_task_type: SubTaskType, result: dict | None = None) -> None:
        self.sub_task_type, self.result, self.priors = sub_task_type, result, []

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        self.priors.append(_seen(prior))
        if self.result is None:
            out = next(p.result["output"] for p in reversed(prior) if p.sub_task_type == SubTaskType.COMPOSE)
            result = {"output": out}
        else:
            result = dict(self.result)
        return SubTaskResult(sub_task_type=self.sub_task_type, name=spec.name, success=True, result=result)


class _Step:
    """An executor-level handler: records prior names, returns 10 tokens."""

    def __init__(self, sub_task_type: SubTaskType, on_call=None) -> None:
        self.sub_task_type, self.on_call, self.priors = sub_task_type, on_call, []

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        self.priors.append([p.name for p in prior])
        if self.on_call is not None:
            self.on_call()
        return SubTaskResult(sub_task_type=self.sub_task_type, name=spec.name, success=True, tokens_used=10, result={"output": spec.name})


class _Journal:
    def __init__(self) -> None:
        self.rows, self.traces = [], []

    async def record(self, **row) -> None:
        self.rows.append(row)

    async def record_chain_trace(self, trace) -> None:
        self.traces.append(trace)


class _Bridge:
    def __init__(self) -> None:
        self.steps = []

    def publish_step_complete(self, *, agent_id, step, result, intent_id) -> None:
        self.steps.append(result.name)


def _executor(config: object | None = None) -> tuple[SubTaskExecutor, dict[SubTaskType, _Step], list[dict], _Bridge]:
    emitted: list[dict] = []
    bridge = _Bridge()
    executor = SubTaskExecutor(config=config, emit_event_fn=lambda t, d: emitted.append(d), nats_bridge=bridge)
    steps = {
        SubTaskType.COMPOSE: _Step(SubTaskType.COMPOSE),
        SubTaskType.EVALUATE: _Step(SubTaskType.EVALUATE),
        SubTaskType.REFLECT: _Step(SubTaskType.REFLECT),
    }
    for sub_task_type, step in steps.items():
        executor.register_handler(sub_task_type, step)
    return executor, steps, emitted, bridge


def _spec(t: SubTaskType, name: str, deps: tuple[str, ...] = ()) -> SubTaskSpec:
    return SubTaskSpec(sub_task_type=t, name=name, depends_on=deps)


def _chain(*specs: SubTaskSpec) -> SubTaskChain:
    return SubTaskChain(steps=list(specs))


# The proactive chain's step names (cognitive_agent.py, _build_chain_for_intent): query-situation, analyze-situation,
# compose-observation, evaluate-observation, reflect-observation. Triage is the first two.
TRIAGE = [("query", "query-situation"), ("analyze", "analyze-situation")]


async def _routed(w, minds: _TwoMinds, evaluate: _Phase2):
    """Kira's routed chain: *minds* is ANALYZE; COMPOSE, *evaluate* and REFLECT record what they are shown. Returns (agent, compose, evaluate, reflect)."""
    agent, _ = await crew(w, [], lambda r: "[NO_RESPONSE]", analysis=minds)
    compose, reflect = _Phase2(SubTaskType.COMPOSE, {"output": OBSERVATION}), _Phase2(SubTaskType.REFLECT)
    for sub_task_type, handler in ((SubTaskType.COMPOSE, compose), (SubTaskType.EVALUATE, evaluate), (SubTaskType.REFLECT, reflect)):
        agent._sub_task_executor.register_handler(sub_task_type, handler)
    return agent, compose, evaluate, reflect


class _BaseSignature:
    """An injected executor whose execute() has the signature it had before BF-1016 (no seed_results); delegates to a real one."""

    def __init__(self, inner: SubTaskExecutor) -> None:
        self.inner = inner

    @property
    def enabled(self) -> bool:
        return self.inner.enabled

    def can_execute(self, chain) -> bool:
        return self.inner.can_execute(chain)

    async def execute(self, chain, context, *, agent_id, agent_type="", intent="", intent_id="", journal=None):
        return await self.inner.execute(
            chain, context, agent_id=agent_id, agent_type=agent_type, intent=intent, intent_id=intent_id, journal=journal,
        )


class TestExecutorSeeds:
    async def test_seeds_come_first_and_are_not_returned(self) -> None:
        executor, steps, _, _ = _executor()
        chain = _chain(
            _spec(SubTaskType.COMPOSE, "c"),
            _spec(SubTaskType.EVALUATE, "e"),
            _spec(SubTaskType.REFLECT, "r"),
        )

        results = await executor.execute(chain, {}, agent_id="agent-1", seed_results=list(SEEDS))

        assert steps[SubTaskType.COMPOSE].priors == [["q", "a"]]
        assert steps[SubTaskType.EVALUATE].priors == [["q", "a", "c"]]
        assert steps[SubTaskType.REFLECT].priors == [["q", "a", "c", "e"]]
        assert [r.name for r in results] == ["c", "e", "r"]

    async def test_a_parallel_wave_sees_the_seeds(self) -> None:
        executor, steps, _, _ = _executor()
        chain = _chain(
            _spec(SubTaskType.COMPOSE, "c"),
            _spec(SubTaskType.EVALUATE, "e", ("c",)),
            _spec(SubTaskType.REFLECT, "r", ("c",)),
        )

        await executor.execute(chain, {}, agent_id="agent-1", seed_results=list(SEEDS))

        assert steps[SubTaskType.EVALUATE].priors == [["q", "a", "c"]]
        assert steps[SubTaskType.REFLECT].priors == [["q", "a", "c"]]

    async def test_seeds_are_not_journalled_traced_published_or_counted(self) -> None:
        executor, _, emitted, bridge = _executor()
        journal = _Journal()
        chain = _chain(
            _spec(SubTaskType.COMPOSE, "c"),
            _spec(SubTaskType.EVALUATE, "e"),
            _spec(SubTaskType.REFLECT, "r"),
        )

        await executor.execute(chain, {}, agent_id="agent-1", journal=journal, seed_results=list(SEEDS))

        assert [row["dag_node_id"].split(":", 2)[2] for row in journal.rows] == ["0:compose", "1:evaluate", "2:reflect"]
        assert [t.step_name for t in journal.traces] == ["c", "e", "r"]
        assert bridge.steps == ["c", "e", "r"]
        assert len(emitted) == 1
        assert emitted[0]["chain_steps"] == 3  # BF-1166: the fields alone; the emitter makes the envelope
        assert emitted[0]["total_tokens"] == 30

    async def test_max_chain_steps_counts_the_chains_own_steps(self) -> None:
        executor, _, _, _ = _executor()
        six = _chain(*[_spec(SubTaskType.COMPOSE, f"s{i}") for i in range(6)])
        seven = _chain(*[_spec(SubTaskType.COMPOSE, f"s{i}") for i in range(7)])

        results = await executor.execute(six, {}, agent_id="agent-1", seed_results=list(SEEDS))

        assert len(results) == 6
        with pytest.raises(SubTaskChainError, match="max is 6"):
            await executor.execute(seven, {}, agent_id="agent-1")

    @pytest.mark.parametrize("clash", ["name", "depends_on"])
    async def test_a_clashing_seed_is_refused_before_any_step(self, clash: str) -> None:
        executor, steps, emitted, _ = _executor(SimpleNamespace(max_concurrent_chains=1, max_chain_steps=6))
        journal = _Journal()
        if clash == "name":
            chain = _chain(_spec(SubTaskType.COMPOSE, "c"), _spec(SubTaskType.EVALUATE, "e"))
            seeds = [SEEDS[0], SubTaskResult(sub_task_type=SubTaskType.COMPOSE, name="c")]
        else:
            chain = _chain(_spec(SubTaskType.COMPOSE, "c", ("a",)), _spec(SubTaskType.EVALUATE, "e", ("a",)))
            seeds = list(SEEDS)

        with pytest.raises(SubTaskChainError, match="share a name"):
            await executor.execute(chain, {}, agent_id="agent-1", journal=journal, seed_results=seeds)

        assert [step.priors for step in steps.values()] == [[], [], []]
        assert emitted == []
        assert journal.rows == []
        results = await asyncio.wait_for(
            executor.execute(_chain(_spec(SubTaskType.COMPOSE, "c")), {}, agent_id="agent-1"), 5,
        )
        assert len(results) == 1

    async def test_seeds_are_read_once_at_the_call(self) -> None:
        executor, steps, _, _ = _executor()
        caller = list(SEEDS)
        steps[SubTaskType.COMPOSE].on_call = lambda: caller.append(SubTaskResult(sub_task_type=SubTaskType.QUERY, name="late"))
        chain = _chain(_spec(SubTaskType.COMPOSE, "c"), _spec(SubTaskType.EVALUATE, "e"))

        await executor.execute(chain, {}, agent_id="agent-1", seed_results=caller)

        assert steps[SubTaskType.EVALUATE].priors == [["q", "a", "c"]]

    async def test_no_seeds_leaves_prior_results_as_today(self) -> None:
        executor, steps, _, _ = _executor()
        chain = _chain(_spec(SubTaskType.COMPOSE, "c"), _spec(SubTaskType.EVALUATE, "e"))

        await executor.execute(chain, {}, agent_id="agent-1")

        assert steps[SubTaskType.COMPOSE].priors == [[]]
        assert steps[SubTaskType.EVALUATE].priors == [["c"]]


class TestOneDecisionPerThink:
    async def test_a_chain_think_runs_analyze_once_and_compose_reads_the_triage_decision(self, tmp_path) -> None:
        async with world(tmp_path, event_log=True) as w:
            minds = _TwoMinds(["ward_room_post", "proposal"], ["ward_room_post"])
            answer = lambda r: f"{OBSERVATION}\n{PROPOSAL}" if BILLET in (r.system_prompt or "") else OBSERVATION
            agent, model = await crew(w, [], answer, analysis=minds)
            agent._sub_task_executor.register_handler(SubTaskType.COMPOSE, ComposeHandler(llm_client=model, runtime=None))
            agent._sub_task_executor.register_handler(SubTaskType.EVALUATE, _Phase2(SubTaskType.EVALUATE, {"recommendation": "approve"}))
            agent._sub_task_executor.register_handler(SubTaskType.REFLECT, _Phase2(SubTaskType.REFLECT))

            await think(w, agent)

            declared = list(reversed(await w.events.query_structured(category="intended_actions", event="declared", limit=200)))
            dropped = list(reversed(await w.events.query_structured(category="intended_actions", event="dropped", limit=200)))
            assert minds.calls == 1
            assert len([r for r in model.requests if BILLET in (r.system_prompt or "")]) == 1
            assert "[Proposal] Cache the roster" in await threads(w)
            assert [row["data"]["intended"] for row in declared] == [["ward_room_post", "proposal"]]
            assert [row["data"]["path"] for row in declared] == ["chain"]
            assert dropped == []

    async def test_phase_two_reads_the_triage_results_and_the_decision_counts_them(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            minds = _TwoMinds(["ward_room_post"], ["silent"])
            agent, compose, evaluate, reflect = await _routed(w, minds, _Phase2(SubTaskType.EVALUATE, {"recommendation": "approve"}))

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert minds.calls == 1
            assert compose.priors == [TRIAGE]
            assert evaluate.priors == [TRIAGE + [("compose", "compose-observation")]]
            assert reflect.priors == [TRIAGE + [("compose", "compose-observation"), ("evaluate", "evaluate-observation")]]
            assert decision["llm_output"] == OBSERVATION
            assert decision["chain_steps"] == 5
            assert decision["_composition_brief"] == {"situation": "analysis 1"}
            assert decision["chain_source"] == "intent_trigger:proactive_think"

    async def test_a_suppressed_phase_two_counts_the_seeded_steps(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            minds = _TwoMinds(["ward_room_post"], ["silent"])
            evaluate = _Phase2(SubTaskType.EVALUATE, {"recommendation": "suppress", "rejection_reason": "bf1016-test"})
            agent, *_ = await _routed(w, minds, evaluate)

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert minds.calls == 1
            assert decision["_suppressed"] is True
            assert decision["_suppression_reason"] == "bf1016-test"
            assert decision["chain_steps"] == 5

    async def test_a_triage_without_a_decision_still_runs_the_whole_chain(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            minds = _TwoMinds([], ["ward_room_post"])
            agent, *_ = await _routed(w, minds, _Phase2(SubTaskType.EVALUATE, {"recommendation": "approve"}))

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert minds.calls == 2
            assert decision["chain_steps"] == 5

    async def test_a_triage_without_a_communication_action_runs_no_phase_two(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            minds = _TwoMinds(["notebook"], ["ward_room_post"])
            agent, compose, _, _ = await _routed(w, minds, _Phase2(SubTaskType.EVALUATE, {"recommendation": "approve"}))

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert decision is None
            assert minds.calls == 1
            assert compose.priors == []

    async def test_an_executor_without_seed_results_still_runs_an_unseeded_chain(self, tmp_path) -> None:
        async with world(tmp_path) as w:
            minds = _TwoMinds([], ["ward_room_post"])
            agent, compose, _, _ = await _routed(w, minds, _Phase2(SubTaskType.EVALUATE, {"recommendation": "approve"}))
            agent.set_sub_task_executor(_BaseSignature(agent._sub_task_executor))

            decision = await agent._execute_chain_with_intent_routing(observation())

            assert decision is not None, "the no-decision path's full chain carries no seeds; the base-signature executor must run it"
            assert minds.calls == 2
            assert compose.priors == [TRIAGE]
            assert decision["chain_steps"] == 5

    @pytest.mark.parametrize("evaluation", ["approve", "suppress"])
    async def test_the_agent_reads_the_seeds_once_at_the_call(self, tmp_path, evaluation: str) -> None:
        async with world(tmp_path) as w:
            agent, _ = await crew(w, [], lambda r: "[NO_RESPONSE]")
            caller = [SEEDS[0], SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name="a", result={"composition_brief": {"situation": "triage"}})]
            compose = _Step(SubTaskType.COMPOSE, on_call=caller.clear)
            agent._sub_task_executor.register_handler(SubTaskType.COMPOSE, compose)
            agent._sub_task_executor.register_handler(SubTaskType.EVALUATE, _Phase2(SubTaskType.EVALUATE, {"recommendation": evaluation}))
            chain = _chain(_spec(SubTaskType.COMPOSE, "c"), _spec(SubTaskType.EVALUATE, "e"))

            decision = await agent._execute_sub_task_chain(chain, observation(), seed_results=caller)

            assert caller == [], "premise: COMPOSE empties the caller's list mid-chain"
            assert compose.priors == [["q", "a"]]
            assert decision["chain_steps"] == 4
            if evaluation == "suppress":
                assert decision["_suppressed"] is True
            else:
                assert decision["_composition_brief"] == {"situation": "triage"}
