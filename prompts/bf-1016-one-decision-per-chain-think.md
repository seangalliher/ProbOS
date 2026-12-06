# BF-1016 S1 (#1907 slice 1 of 2): a routed chain think decides once; phase 2 runs on the triage's QUERY and ANALYZE results

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1016c), saved by the orchestrator
**Status:** Ready to build. **Base:** main `686be13b` (BF-1015 S3 merged). **Branch:** `feat/bf-1016-one-decision-20261206`.
**Number:** BF-1016 (#1907). No new number is allocated.
**Dependencies:** AD-643a (#283) routing, AD-632h `depends_on` scheduling, BF-934 S1 to S3 (the billet and the ledger), AD-1270 (the phase refresh). None is changed in contract.
**Estimated tests:** 14 test functions (16 cases; A6 added in Section 6.1, A7 in Section 6.3) in `tests/test_bf1016_one_decision_per_think.py`; five assertions edited in `tests/test_ad1270_boot_camp_repair_a1.py`; one keyword added to `tests/bf934_world.py`'s `crew()`.

---

## 1. Problem

On the communication path, a think runs QUERY and ANALYZE twice and the ledger settles against the first decision.

- Phase 1 runs `triage_steps` (`cognitive_agent.py:6534`, `:6541-6557`). Then `_extract_intended_actions` reads its ANALYZE (`:6563`), writes `observation["_intended_actions"]` (`:6565`), and `record_declared` writes the declared row (`:6603-6607`).
- Phase 2a runs `self._execute_sub_task_chain(full_chain, observation)` (`:6650-6651`). `full_chain` holds QUERY and ANALYZE again (`:6128-6159`), so a second ANALYZE decides.
- COMPOSE, EVALUATE and REFLECT read ANALYZE from their `prior_results` (`compose.py:147-149`, `:292-294`, `:312`; `evaluate.py:52-72`). Those are the second run's results.
- The settlement reads `metadata["intended_actions"]` (`action_accounting.py:137`), copied from `observation["_intended_actions"]` (`cognitive_agent.py:320-324`), which is the first decision.
- `execute_steps` (`:6535`) is used only as a truth test (`:6606`, `:6649`).
- AD-643a's DD-2 recorded the shortcut: "Triage re-executes on full chain path. Avoids modifying SubTaskExecutor" (`DECISIONS.md:8107`).

## 2. Solution

1. `SubTaskExecutor.execute`, `_execute_chain` and `_execute_steps` take a keyword-only `seed_results: Sequence[SubTaskResult] = ()`. `execute` freezes it once as a tuple. Each handler sees `[*seeds, *own results]` in the single-step branch and in the parallel-wave snapshot.
2. Seeds are not steps:
   - They are not run, not added to `completed` and not counted by the loop.
   - They are not journalled, traced or published to NATS.
   - They are not counted in SUB_TASK_CHAIN_COMPLETED or in `max_chain_steps`.
   - The chain timeout applies to the chain's own steps.
3. A seed whose name equals a step name, or appears in a step's `depends_on`, raises `SubTaskChainError`. It does so before any handler runs, before `chain_id` and outside the try/finally that emits the event.
4. The semaphore is acquired once per `execute`, as today. The oracle and Ward Room lookups call `execute` between the phases (`cognitive_agent.py:5955`, `:6018`), so the two phases do not share one acquisition.
5. In `cognitive_agent.py`:
   - `_execute_sub_task_chain(self, chain, observation, *, seed_results=())` passes the seeds to `execute`, and passes the keyword only when there are seeds (Section 6.1).
   - `seeds = tuple(seed_results)` once, before the chain runs; the keyword, the brief and both counts read `seeds` (Section 6.3).
   - `_composition_brief` reads `[*seeds, *results]`.
   - `chain_steps` in the decision dict, and in the BF-206 suppressed branch, is `len(chain.steps) + len(seeds)`.
   - Phase 2a builds `execute_chain` from `execute_steps`, with `full_chain`'s timeout, fallback and source, and passes `seed_results=triage_results`.
6. Unchanged:
   - the no-decision fallback (`:6571-6578`), the silent short-circuit, the non-communication single call and the external chain;
   - `record_declared`, skill loading, phases 2b and 2c, and `_re_reflect_with_feedback(full_chain, ...)`.
   - No new method on `CognitiveAgent` or `SubTaskExecutor`.

**Heavier designs rejected:**
- *Option B (keep the re-run; record and settle against the second decision).* It keeps the extra ANALYZE call and loads skills for a decision compose may not follow (crew acceptance point 2).
- *A cache of the triage's ANALYZE inside the handlers.* BF-934 S1's G1 rejected it as "a new cache in every chain". Seeds are an argument of one call and nothing is stored.
- *A results wrapper around the executor in the agent.* It would need private access to `_execute_steps`, or a second copy of its scheduling.

## 3. Decisions

- **(a) Seeds come first, in the caller's order.** The handlers search `prior_results` in two ways. Some take the latest match (`reversed(...)`, `compose.py:44`, `:62`; `evaluate.py:46`, `:54`). Others take the first match (`analyze.py:84-92`, `compose.py:458-467`). With seeds first, both kinds find the same results they find on the base, where triage's QUERY and ANALYZE are the first two results of the full chain.
- **(b) `chain_steps` counts the seeds.** A routed think's decision dict and `observation["_chain_metadata"]` keep 5, as today. No episode carries the chain fields for a routed think, before or after S1 (Section 6.2). Direct calls pass no seeds, so their count is unchanged (`tests/test_ad632g_cognitive_jit_integration.py:272`).
- **(c) The concatenation branch** (`cognitive_agent.py:6369-6376`) keeps reading the chain's own results. COMPOSE is a required step (`SubTaskSpec.required` defaults to True, `sub_task.py:81`). A failed required step raises (`sub_task.py:735-738`), so a completed phase-2 chain holds a successful COMPOSE.
- **(d) A clash raises.** `_execute_sub_task_chain` catches `SubTaskError` and returns None (`cognitive_agent.py:6310-6323`), so the think takes the single call. `_build_chain_for_intent`'s names do not clash today (`:6095-6157`).
- **(e) Lookups between the phases.** `_oracle_context` and `_ward_room_lookup_context` are written after triage (`:5975`, `:6034`). Compose renders both itself (`compose.py:500`, `:510`). Today the second thread-analysis ANALYZE also rendered `_oracle_context` (`analyze.py:133`). After S1 the composition brief comes from the triage ANALYZE, which ran before the lookup. Accepted: the lookup text still reaches compose.
- **(f) Telemetry.**
  - The phase-2 SUB_TASK_CHAIN_COMPLETED event counts 3 steps and their tokens; with the triage event, a routed think totals 5 steps instead of 7.
  - The phase-2 chain-trace rows run from `step_index` 0 under a new `chain_id`. The trace primary key is `(chain_id, step_index)` (`journal.py:89`).
  - A post-merge count of ANALYZE rows per `intent_id` reads one for a routed think.
- **(g) Split:** two slices. S2 makes compose read the normalised decision (see the PR's Refs note).

---

## Section 1: `src/probos/cognitive/sub_task.py`

Block 1.1 (imports, approx. `:16-18`)

SEARCH:
```
import time
import uuid
from dataclasses import dataclass, field
```
REPLACE:
```
import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
```

Block 1.2 (`execute` signature, approx. `:288-299`)

SEARCH:
```
        intent_id: str = "",
        journal: Any | None = None,
    ) -> list[SubTaskResult]:
        """Execute a sub-task chain sequentially.
```
REPLACE:
```
        intent_id: str = "",
        journal: Any | None = None,
        seed_results: Sequence[SubTaskResult] = (),
    ) -> list[SubTaskResult]:
        """Execute a sub-task chain sequentially.
```

Block 1.3 (`execute` body, approx. `:314-323`)

SEARCH:
```
        6. No nesting (handlers don't receive executor)
        """
        # AD-636: Limit concurrent chain executions globally
        async with self._chain_semaphore:
            return await self._execute_chain(
                chain, context,
                agent_id=agent_id, agent_type=agent_type,
                intent=intent, intent_id=intent_id,
                journal=journal,
            )
```
REPLACE:
```
        6. No nesting (handlers don't receive executor)

        BF-1016 (#1907): ``seed_results`` are results an earlier execution produced
        (the routed chain's triage QUERY and ANALYZE). Each handler sees them ahead of
        this chain's own results. They are not steps: they are not run, journalled,
        traced, published or counted, and they satisfy no ``depends_on``.
        """
        seeds = tuple(seed_results)  # BF-1016: read once, at the call
        # AD-636: Limit concurrent chain executions globally
        async with self._chain_semaphore:
            return await self._execute_chain(
                chain, context,
                agent_id=agent_id, agent_type=agent_type,
                intent=intent, intent_id=intent_id,
                journal=journal,
                seed_results=seeds,
            )
```

Block 1.4 (`_execute_chain` signature, approx. `:334-336`)

SEARCH:
```
        journal: Any | None = None,
    ) -> list[SubTaskResult]:
        """Inner chain execution (AD-636: separated for semaphore wrapping)."""
```
REPLACE:
```
        journal: Any | None = None,
        seed_results: Sequence[SubTaskResult] = (),
    ) -> list[SubTaskResult]:
        """Inner chain execution (AD-636: separated for semaphore wrapping)."""
```

Block 1.5 (the clash check, approx. `:350-355`)

SEARCH:
```
            raise SubTaskChainError(
                f"Chain has {len(chain.steps)} steps, max is {max_steps}"
            )

        chain_id = uuid.uuid4().hex[:8]
```
REPLACE:
```
            raise SubTaskChainError(
                f"Chain has {len(chain.steps)} steps, max is {max_steps}"
            )

        # BF-1016 (#1907): a seed is an earlier result, not a step of this chain.
        step_names = {spec.name for spec in chain.steps}
        depended_on = {dep for spec in chain.steps for dep in spec.depends_on}
        clashing = sorted({seed.name for seed in seed_results} & (step_names | depended_on))
        if clashing:
            raise SubTaskChainError(
                f"Seed results share a name with this chain's steps or dependencies: {clashing}"
            )

        chain_id = uuid.uuid4().hex[:8]
```

Block 1.6 (seeds into `_execute_steps`, approx. `:373-376`)

SEARCH:
```
                    journal=journal,
                    chain_start_time=chain_start,
                ),
```
REPLACE:
```
                    journal=journal,
                    chain_start_time=chain_start,
                    seed_results=seed_results,
                ),
```

Block 1.7 (`_execute_steps` signature, approx. `:414-417`)

SEARCH:
```
        journal: Any | None,
        chain_start_time: float,
    ) -> None:
        """AD-632h: Execute steps respecting dependencies. Independent steps run in parallel."""
```
REPLACE:
```
        journal: Any | None,
        chain_start_time: float,
        seed_results: Sequence[SubTaskResult] = (),
    ) -> None:
        """AD-632h: Execute steps respecting dependencies. Independent steps run in parallel."""
```

Block 1.8 (single-step branch, approx. `:431-432`)

SEARCH:
```
                result = await self._execute_single_step(
                    spec, step_index, context, list(results),
```
REPLACE:
```
                result = await self._execute_single_step(
                    spec, step_index, context, [*seed_results, *results],  # BF-1016: seeds first
```

Block 1.9 (parallel wave, approx. `:450`)

SEARCH:
```
                prior = list(results)  # Snapshot for all parallel handlers
```
REPLACE:
```
                prior = [*seed_results, *results]  # Snapshot for all parallel handlers (BF-1016: seeds first)
```

## Section 2: `src/probos/cognitive/cognitive_agent.py`

Block 2.1 (approx. `:16`)

SEARCH:
```
from collections.abc import Mapping
from dataclasses import dataclass, field
```
REPLACE:
```
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
```

Block 2.2 (approx. `:58`; the module is already imported here)

SEARCH:
```
from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY  # BF-688
```
REPLACE:
```
from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY, SubTaskResult  # BF-688; SubTaskResult: BF-1016
```

Block 2.3 (approx. `:6235-6244`)

SEARCH:
```
    async def _execute_sub_task_chain(
        self,
        chain,
        observation: dict,
    ) -> dict | None:
        """AD-632a: Execute a sub-task chain, falling back to None on failure.

        Returns a decision dict if the chain completes successfully, or None
        to signal the caller to fall through to single-call _decide_via_llm().
        """
```
REPLACE:
```
    async def _execute_sub_task_chain(
        self,
        chain,
        observation: dict,
        *,
        seed_results: Sequence[SubTaskResult] = (),
    ) -> dict | None:
        """AD-632a: Execute a sub-task chain, falling back to None on failure.

        Returns a decision dict if the chain completes successfully, or None
        to signal the caller to fall through to single-call _decide_via_llm().

        BF-1016 (#1907): ``seed_results`` are results of an earlier execution on this
        observation (AD-643a's triage). The handlers read them ahead of this chain's
        own results, and the decision counts them in ``chain_steps``.
        """
```

Block 2.4 (approx. `:6300-6311`)

SEARCH:
```
            results = await self._sub_task_executor.execute(
                chain,
                observation,
                agent_id=self.id,
                agent_type=self.agent_type,
                intent=observation.get("intent", ""),
                intent_id=observation.get("intent_id", ""),
                journal=self._cognitive_journal,
            )
        except Exception as exc:
            import asyncio as _asyncio
```
REPLACE:
```
            results = await self._sub_task_executor.execute(
                chain,
                observation,
                agent_id=self.id,
                agent_type=self.agent_type,
                intent=observation.get("intent", ""),
                intent_id=observation.get("intent_id", ""),
                journal=self._cognitive_journal,
                seed_results=seed_results,
            )
        except Exception as exc:
            import asyncio as _asyncio
```

(Block 2.4's REPLACE is superseded by Block 6.1: the keyword goes only with seeds.)

Block 2.5 (BF-206 branch, approx. `:6346-6348`)

SEARCH:
```
                    "chain_source": chain.source,
                    "chain_steps": len(chain.steps),
                    "_suppressed": True,
```
REPLACE:
```
                    "chain_source": chain.source,
                    "chain_steps": len(chain.steps) + len(seed_results),  # BF-1016: the seeded triage steps count
                    "_suppressed": True,
```

Block 2.6 (approx. `:6379-6383`)

SEARCH:
```
        _composition_brief = None
        for r in results:
            if r.sub_task_type == SubTaskType.ANALYZE and r.success and r.result:
```
REPLACE:
```
        _composition_brief = None
        for r in [*seed_results, *results]:  # BF-1016: the triage's ANALYZE when seeded
            if r.sub_task_type == SubTaskType.ANALYZE and r.success and r.result:
```

Block 2.7 (approx. `:6391`)

SEARCH:
```
            "chain_steps": len(chain.steps),  # AD-632g: step count for extraction
```
REPLACE:
```
            "chain_steps": len(chain.steps) + len(seed_results),  # AD-632g: step count for extraction; BF-1016: seeds count
```

Block 2.8 (phase 2a, approx. `:6650-6651`; `SubTaskChain` is imported in this function at `:6403`)

SEARCH:
```
            # Phase 2a: Execute full chain with skills loaded
            chain_result = await self._execute_sub_task_chain(full_chain, observation)
```
REPLACE:
```
            # Phase 2a (BF-1016, #1907): COMPOSE, EVALUATE and REFLECT run on the triage's own
            # QUERY and ANALYZE results, so the decision recorded above is the one compose reads.
            # Supersedes AD-643a DD-2 (the full chain ran QUERY and ANALYZE a second time).
            execute_chain = SubTaskChain(
                steps=execute_steps,
                chain_timeout_ms=full_chain.chain_timeout_ms,
                fallback=full_chain.fallback,
                source=full_chain.source,
            )
            chain_result = await self._execute_sub_task_chain(
                execute_chain, observation, seed_results=triage_results,
            )
```

## Section 3: `tests/bf934_world.py` (the shared harness)

Block 3.1 (approx. `:180-187`)

SEARCH:
```
async def crew(w: World, intended: list[str], answer: Callable[[Any], str]) -> tuple[Crew, Model]:
    """The real science officer (Kira): a real CognitiveAgent whose triage intends *intended* and whose model is *answer*."""
    model = Model(answer)
    agent = Crew(agent_id=w.ids["science_officer"], llm_client=model, runtime=w.rt)
    agent.callsign = "Kira"
    executor = SubTaskExecutor(config=w.rt.config.sub_task)  # enabled by default: AD-643a's routing runs, as it does on the ship
    executor.register_handler(SubTaskType.QUERY, Query())
    executor.register_handler(SubTaskType.ANALYZE, Analysis(intended))
```
REPLACE:
```
async def crew(
    w: World, intended: list[str], answer: Callable[[Any], str], *, analysis: Any = None,
) -> tuple[Crew, Model]:
    """The real science officer (Kira): a real CognitiveAgent whose triage intends *intended* and whose model is *answer*.

    *analysis*, when given, is the ANALYZE handler in place of ``Analysis(intended)`` (BF-1016: a double that counts its calls).
    """
    model = Model(answer)
    agent = Crew(agent_id=w.ids["science_officer"], llm_client=model, runtime=w.rt)
    agent.callsign = "Kira"
    executor = SubTaskExecutor(config=w.rt.config.sub_task)  # enabled by default: AD-643a's routing runs, as it does on the ship
    executor.register_handler(SubTaskType.QUERY, Query())
    executor.register_handler(SubTaskType.ANALYZE, analysis if analysis is not None else Analysis(intended))
```

## Section 4: Tests

### 4.1 New file `tests/test_bf1016_one_decision_per_think.py`

Async tests need no marker (`pyproject.toml:181`, `asyncio_mode = "auto"`). Imports: `asyncio`, `SimpleNamespace`, `pytest`; from `probos.cognitive.sub_task`: `SubTaskChain`, `SubTaskChainError`, `SubTaskExecutor`, `SubTaskResult`, `SubTaskSpec`, `SubTaskType`; `ComposeHandler` from `probos.cognitive.sub_tasks.compose`; `crew`, `observation`, `think`, `threads`, `world` from `tests.bf934_world`.

Doubles:
```python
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
```
`_executor(config=None)` returns `(executor, steps, emitted, bridge)`. It builds `SubTaskExecutor(config=config, emit_event_fn=lambda t, d: emitted.append(d), nats_bridge=bridge)` and registers `steps = {COMPOSE: _Step(COMPOSE), EVALUATE: _Step(EVALUATE), REFLECT: _Step(REFLECT)}`. `_spec(t, name, deps=())` builds a `SubTaskSpec(sub_task_type=t, name=name, depends_on=deps)`. Calls are `await executor.execute(chain, {}, agent_id="agent-1", journal=journal, seed_results=...)`.

`_routed(w, minds, evaluate)` builds the routed agent. It calls `crew(w, [], lambda r: "[NO_RESPONSE]", analysis=minds)` and registers `_Phase2(COMPOSE, {"output": OBSERVATION})`, *evaluate* and `_Phase2(REFLECT)`. It returns `(agent, compose, evaluate, reflect)`.

Proactive step names (`cognitive_agent.py:6131-6153`): `query-situation`, `analyze-situation`, `compose-observation`, `evaluate-observation`, `reflect-observation`. `TRIAGE = [("query", "query-situation"), ("analyze", "analyze-situation")]`.

| # | Test | Asserts |
|---|---|---|
| E1 | `TestExecutorSeeds::test_seeds_come_first_and_are_not_returned` | Chain `c` (COMPOSE), `e` (EVALUATE), `r` (REFLECT), no `depends_on`, `seed_results=list(SEEDS)`. Priors: `c` `[["q","a"]]`, `e` `[["q","a","c"]]`, `r` `[["q","a","c","e"]]`. Returned names `["c","e","r"]`. |
| E2 | `TestExecutorSeeds::test_a_parallel_wave_sees_the_seeds` | `c`; `e` and `r` each `depends_on=("c",)`. Seeds as E1. `e` and `r` priors are each `[["q","a","c"]]`. |
| E3 | `TestExecutorSeeds::test_seeds_are_not_journalled_traced_published_or_counted` | Chain as E1, `journal=_Journal()`. `[row["dag_node_id"].split(":", 2)[2] for row in journal.rows] == ["0:compose","1:evaluate","2:reflect"]`. `[t.step_name for t in journal.traces] == ["c","e","r"]`. `bridge.steps == ["c","e","r"]`. `len(emitted) == 1`, `emitted[0]["data"]["chain_steps"] == 3`, `emitted[0]["data"]["total_tokens"] == 30`. |
| E4 | `TestExecutorSeeds::test_max_chain_steps_counts_the_chains_own_steps` | Six COMPOSE steps `s0`..`s5` (no deps) with seeds return 6 results. Seven steps with no seeds raise `SubTaskChainError` matching `"max is 6"`. |
| E5 | `TestExecutorSeeds::test_a_clashing_seed_is_refused_before_any_step` (param `clash` in `"name"`, `"depends_on"`) | `config=SimpleNamespace(max_concurrent_chains=1, max_chain_steps=6)`. "name": steps `c`, `e`; seeds `q` and `SubTaskResult(COMPOSE, name="c")`. "depends_on": steps `c`, `e` with `depends_on=("a",)`; seeds as E1. Each raises `SubTaskChainError` matching `"share a name"`. Every `_Step.priors == []`, `emitted == []`, `journal.rows == []`. Then `await asyncio.wait_for(executor.execute(<chain c>, {}, agent_id="agent-1"), 5)` returns one result (the semaphore was released). |
| E6 | `TestExecutorSeeds::test_seeds_are_read_once_at_the_call` | `caller = list(SEEDS)`. `c`'s handler, on call, appends `SubTaskResult(QUERY, name="late")` to `caller`. `e` prior is `[["q","a","c"]]`. |
| E7 | `TestExecutorSeeds::test_no_seeds_leaves_prior_results_as_today` | Chain `c`, `e`, no seeds. Priors: `c` `[[]]`, `e` `[["c"]]`. |
| A1 | `TestOneDecisionPerThink::test_a_chain_think_runs_analyze_once_and_compose_reads_the_triage_decision` | See below. |
| A2 | `TestOneDecisionPerThink::test_phase_two_reads_the_triage_results_and_the_decision_counts_them` | See below. |
| A3 | `TestOneDecisionPerThink::test_a_suppressed_phase_two_counts_the_seeded_steps` | See below. |
| A4 | `TestOneDecisionPerThink::test_a_triage_without_a_decision_still_runs_the_whole_chain` | See below. |
| A5 | `TestOneDecisionPerThink::test_a_triage_without_a_communication_action_runs_no_phase_two` | See below. |

The agent tests in detail:

- **A1, the seam.**
  - Setup: `world(tmp_path, event_log=True)`; `minds = _TwoMinds(["ward_room_post", "proposal"], ["ward_room_post"])`; `crew(w, [], answer, analysis=minds)` with `answer = lambda r: f"{OBSERVATION}\n{PROPOSAL}" if BILLET in (r.system_prompt or "") else OBSERVATION`. Register the real `ComposeHandler(llm_client=model, runtime=None)`, `_Phase2(EVALUATE, {"recommendation": "approve"})` and `_Phase2(REFLECT)`. Run `await think(w, agent)`.
  - Assert `minds.calls == 1`.
  - Assert `len([r for r in model.requests if BILLET in (r.system_prompt or "")]) == 1`.
  - Assert `"[Proposal] Cache the roster" in await threads(w)`.
  - Assert the declared rows' `[row["data"]["intended"] for row in ...] == [["ward_room_post", "proposal"]]`, with path `"chain"`.
  - Assert the dropped rows `== []`. Rows are read as `list(reversed(await w.events.query_structured(category="intended_actions", event=<"declared" or "dropped">, limit=200)))`.
- **A2.**
  - Setup: `world(tmp_path)`; `minds = _TwoMinds(["ward_room_post"], ["silent"])`; `_routed(w, minds, _Phase2(EVALUATE, {"recommendation": "approve"}))`. Run `decision = await agent._execute_chain_with_intent_routing(observation())`.
  - Assert `minds.calls == 1`.
  - Assert the priors: `compose.priors == [TRIAGE]`; `evaluate.priors == [TRIAGE + [("compose", "compose-observation")]]`; `reflect.priors == [TRIAGE + [("compose", "compose-observation"), ("evaluate", "evaluate-observation")]]`.
  - Assert the decision: `llm_output == OBSERVATION`, `chain_steps == 5`, `_composition_brief == {"situation": "analysis 1"}`, `chain_source == "intent_trigger:proactive_think"`.
- **A3.** As A2, with `_Phase2(EVALUATE, {"recommendation": "suppress", "rejection_reason": "bf1016-test"})`. Assert `minds.calls == 1`, `decision["_suppressed"] is True`, `decision["_suppression_reason"] == "bf1016-test"` and `decision["chain_steps"] == 5`.
- **A4 (control).** `_TwoMinds([], ["ward_room_post"])`, as A2. Assert `minds.calls == 2` (the fallback reruns the full chain, unchanged) and `decision["chain_steps"] == 5`.
- **A5 (control).** `_TwoMinds(["notebook"], ["ward_room_post"])`, as A2. Assert the result `is None`, `minds.calls == 1` and `compose.priors == []`.

A1 crosses the seam from the think cycle: triage, the declared row, phase 2a, the real ComposeHandler, the action extraction and the ledger. The doubles are the model, QUERY, ANALYZE, EVALUATE and REFLECT. If A1 errors inside `ComposeHandler` for a cause other than its assertions, stop and report. Do not swap in a compose double without the Architect.

**B1, on the base (the new test file and Section 3 applied; Sections 1 and 2 not applied):**

| Test | On the base |
|---|---|
| E1-E3, E5, E6 | TypeError at the `execute(...)` call: unexpected keyword argument `seed_results` |
| E4 | TypeError at the first `execute` (the seeded call) |
| E7 | passes (control) |
| A1 | AssertionError at `minds.calls == 1` (2) |
| A2, A3 | AssertionError at `minds.calls == 1` (2) |
| A4, A5 | pass (controls) |

The five edited AD-1270 assertions (4.2) fail on the base: the routed path records two markers.

**Mutation table.** The Builder runs it once, on the final tree, as the campaign of record. Record the base sha and the sha256 of `sub_task.py` and `cognitive_agent.py`; a later change to either file means rerunning the mutants that touch it. Each "from" text below occurs once on the candidate tree, by construction of the blocks.

| M | Mutant (candidate text -> mutant) | Killed by |
|---|---|---|
| M1 | Block 1.8: `[*seed_results, *results],  # BF-1016: seeds first` -> `list(results),` | E1, A1, A2 |
| M2 | Block 1.9: `prior = [*seed_results, *results]` -> `prior = list(results)` | E2 |
| M3 | Block 1.8: `[*seed_results, *results],` -> `[*results, *seed_results],` | E1 |
| M4 | Insert `results.extend(seed_results)` as the first statement of `_execute_steps` | E1, E3 |
| M5 | `if len(chain.steps) > max_steps:` -> `if len(chain.steps) + len(seed_results) > max_steps:` | E4 |
| M6 | Delete Block 1.5's `if clashing:` statement | E5 |
| M7 | Move Block 1.5's four statements to the top of `_execute_steps` | E5 (`emitted` not empty) |
| M8 | Block 1.3: `seed_results=seeds,` -> `seed_results=seed_results,` | E6 |
| M9 | Block 2.6: `for r in [*seed_results, *results]:` -> `for r in results:` | A2 |
| M10 | Block 2.7: `len(chain.steps) + len(seed_results),  # AD-632g` -> `len(chain.steps),  # AD-632g` | A2 |
| M11 | Block 2.5: `len(chain.steps) + len(seed_results),  # BF-1016` -> `len(chain.steps),` | A3 |
| M12 | Block 2.8: `execute_chain, observation, seed_results=triage_results,` -> `execute_chain, observation,` | A1, A2 |
| M13 | Block 2.8 replaced by the base's `chain_result = await self._execute_sub_task_chain(full_chain, observation)` | A1, A2, A3, the 4.2 edits |

### 4.2 Edits to `tests/test_ad1270_boot_camp_repair_a1.py` (knowingly; they counted the second ANALYZE)

Each test keeps the assertions showing that phase 2 asked again (the Evaluate and Reflect bypass reasons, `:185`, `:189-191`, `:194-195`, `:216-217`, `:241-251`).

SEARCH:
```
    assert len(analysis.markers) == 2, "premise: triage and phase 2 both ran"
```
REPLACE:
```
    assert len(analysis.markers) == 1, "premise: BF-1016: ANALYZE ran once, in triage; the next line shows phase 2 ran"
```
SEARCH:
```
        assert analysis.markers == [True, None]
```
REPLACE:
```
        assert analysis.markers == [True]  # BF-1016: phase 2 runs no ANALYZE; its refresh shows below
```
SEARCH:
```
        assert analysis.markers == [True, True]
        assert evaluate.results[-1].get("bypass_reason") == "boot_camp"
```
REPLACE:
```
        assert analysis.markers == [True]  # BF-1016: phase 2 runs no ANALYZE
        assert evaluate.results[-1].get("bypass_reason") == "boot_camp"
```
SEARCH:
```
    assert analysis.markers == ([None] if entry == "direct" else [None, None])
```
REPLACE:
```
    assert analysis.markers == [None]  # BF-1016: the routed entry runs ANALYZE once, in triage
```
SEARCH:
```
    assert analysis.markers == [True, True], "premise: triage and phase 2a both ran relaxed"
```
REPLACE:
```
    assert analysis.markers == [True], "premise: triage ran relaxed (BF-1016: phase 2a runs no ANALYZE)"
```

### 4.3 Census, by search (re-run by the orchestrator)

```
rg -n -l "_execute_chain_with_intent_routing|_think_for_agent|bf934_world" tests
rg -n "register_handler\(SubTaskType\.ANALYZE" tests
rg -n "execute\s*=\s*AsyncMock|execute\.(await_count|call_count|call_args|await_args|assert_\w+)" tests
rg -n "async def execute\(self|def execute\(self, chain" tests src
rg -n "markers|\.calls\b|call_count|await_count" <each file from the first command>
rg -n "getsource\(\s*CognitiveAgent\.(_execute_sub_task_chain|_execute_chain_with_intent_routing)" tests
rg -n "\bchain_steps\b" tests src/probos
rg -n "_sub_task_executor\.execute\(|_executor\.execute\(" src/probos
```
The Architect's reading at `686be13b` found these, all checked and left unchanged except AD-1270:
- `test_ad1270_boot_camp_repair_a1.py:184, 188, 193, 215, 240` (edited, 4.2).
- `test_bf922_fallback_gate.py:162-166` (`await_count == 2`: triage plus phase 2, still two calls).
- `test_ad696_agentic_oracle_retrieval.py:189, 223` (the oracle helper only).
- `test_trigger_learning.py:331-437` (the re-reflect path).
- `test_ad632g_cognitive_jit_integration.py:272` (a direct call, 2 steps).
- `test_ad666_sensorium.py:96` (`*args, **kwargs`).
- `test_ad633_predictive_branching.py:482` (a speculation stub, not reached through the agent).
- `test_bf688_chain_priority_inheritance.py:121-148` (source scan for the priority key; unaffected).
- `test_ad643a_intent_routing.py:321-354` (source scans of strings Section 2 keeps).

### 4.4 Builder milestones (PowerShell, from the worktree root)

Each milestone starts with:
```
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
d:/ProbOS/.venv/Scripts/python.exe -c "import probos.cognitive.sub_task, probos.cognitive.cognitive_agent"
```
- **M1 (executor).** Section 1, plus the new file's doubles and `TestExecutorSeeds` (E1-E7).
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest "tests/test_bf1016_one_decision_per_think.py::TestExecutorSeeds" tests/test_ad632a_sub_task_foundation.py tests/test_ad632h_parallel_dispatch.py tests/test_ad632b_query_handler.py tests/test_ad632c_analyze_handler.py tests/test_ad632e_evaluate_reflect.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad641g_chain_nats_bridge.py tests/test_ad658_chain_harness_metrics.py tests/test_ad658a_chain_trace_token_split.py tests/test_bf183_subtask_retry.py tests/test_bf901_s2_journal_token_provenance.py tests/test_ad633_predictive_branching.py -q -n 0 -p no:randomly
```
- **M2 (agent seam).** Sections 2 and 3, `TestOneDecisionPerThink` (A1-A5) and the 4.2 edits.
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1016_one_decision_per_think.py tests/test_ad1270_boot_camp_repair_a1.py tests/test_ad1270_boot_camp_trust.py tests/test_ad1347_s4_chain_lookup.py tests/test_ad643a_intent_routing.py tests/test_bf934_s1_decision_routing.py tests/test_bf934_s2_secondary_gates.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf976_withdrawal_ledger.py tests/test_ad1360_s2a_producers.py tests/test_bf922_fallback_gate.py tests/test_bf922_output_grounding.py tests/test_bf921_counselor_event_delivery.py tests/test_bf206_confab_feedback.py tests/test_ad632f_activation_triggers.py tests/test_ad632g_cognitive_jit_integration.py tests/test_ad632d_compose_handler.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad666_sensorium.py tests/test_bf688_chain_priority_inheritance.py tests/test_ad644_phase1_duty_context.py tests/test_ad644_phase2_innate_faculties.py tests/test_trigger_learning.py tests/test_ad645_phase3_metacognitive.py tests/test_bf189_chain_memory_context.py tests/test_ad639_chain_tuning.py tests/test_ad1324_srp_layout.py tests/test_layer_boundaries.py -q -n 0 -p no:randomly
```
- **M3 (trackers).** Section 5, then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`), then `git diff --stat`.

Builder rules:
- Print no environment variable other than PYTHONPATH.
- Run no broad gate, and run nothing while another lane's broad gate holds the host.
- Do not commit. Stage by explicit path.

## Section 5: Trackers

- **PROGRESS.md**: a new head above line 3. Its first 120 characters do not contain shipped, closed, landed or staged.
  ```
  **BF-1016 S1 (<date>), #1907 -- open, slice 1 of 2: a routed chain think decides once, and compose reads the decision the ledger records.**
  - **The change.** Phase 2a of AD-643a's routing runs COMPOSE, EVALUATE and REFLECT on the triage's QUERY and ANALYZE results (SubTaskExecutor.execute(..., seed_results=...)) in place of running the full chain again. The declared row, the skills loaded for it, compose's billet and the settlement read one ANALYZE. AD-643a DD-2 is superseded.
  - **Cost.** One ANALYZE model call and one QUERY pass fewer per routed think with a communication action.
  - **Recorded limits.** Compose still tests the raw ANALYZE list for its proposal and speak_freely billets, so "Proposal" or a comma string is declared but gets no billet (slice 2). The triage's composition brief did not see an oracle or Ward Room lookup made between the phases; compose renders the lookup text itself. The phase-2 SUB_TASK_CHAIN_COMPLETED event counts its 3 steps. A triage with no decision still runs the full chain.
  - **Tests.** `tests/test_bf1016_one_decision_per_think.py`: a think whose ANALYZE would decide differently on a second call runs it once, compose files the triage's proposal and the ledger records no drop; executor tests for seeds. Three AD-1270 tests changed knowingly.
  - **Next.** Slice 2 (compose reads the normalised decision). After a restart on the merged main: recount no_block_executed on chain-path thinks per think, split by ANALYZE passes, with the boot commit noted; tell the crew the post-resume baseline (18 of 67) was inflated. Contract `prompts/bf-1016-one-decision-per-chain-think.md`.
  ```
- **DECISIONS.md**: above `### #1904 S3` (line 13):
  ```
  ### #1907 S1 -- BF-1016: a routed chain think decides once; phase 2 runs on the triage's results (<date>, #1907)

  - *Scope.* `cognitive/sub_task.py` (seed_results on execute) and `cognitive/cognitive_agent.py` (phase 2a, the decision dict). Contract `prompts/bf-1016-one-decision-per-chain-think.md`.
  - *Supersedes AD-643a DD-2* ("Triage re-executes on full chain path"). The DD-2 row stays as written; this log is append-only.
  - *Seeds are not steps.* Handlers see them first; they are not run, journalled, traced, published or counted, satisfy no depends_on, and a name clash raises before any step.
  - *Not a cache.* BF-934 S1's G1 rejected reusing the triage's ANALYZE as "a new cache in every chain". Seeds are an argument of one call; nothing is stored.
  - *chain_steps counts the seeds,* so a routed think's decision dict and observation["_chain_metadata"] keep 5. No episode carries the chain fields for a routed think, before or after S1 (Section 6.2).
  - *An unseeded call is the base call.* (Section 6.1.)
  - *Two corrections to the issue text* (recorded here and in the PR body; the issue body is not edited). (1) The issue says the second ANALYZE ran "with the triggered skills loaded". ANALYZE reads no _augmentation_skill_instructions (its readers are compose.py:378 and reflect.py:108, :196, :278), so the skills did not steer it; the two decisions differ by model variance and by lookup text written between the phases (analyze.py:133 renders _oracle_context). (2) The second ANALYZE was named before the ledger was built: BF-934 S1's G1 recorded compose's billet reading it.
  - *Not changed.* The no-decision path's full chain, the silent path, the single call, external chains, the re-reflect, record_declared, skill loading, compose.py.
  ```
- **docs/research/reference-projects.md**: on the LangGraph row, set *Last reviewed* to 2026-12-06 and add to *Where recorded*: "BF-1016 S1 (#1907) Prior Art, `prompts/bf-1016-one-decision-per-chain-think.md` (update_state with as_node records a node as the producer and resumes from its successors; the seeded phase-2 chain takes that shape without a checkpointer)".
- **roadmap.md:** no row. The Bug Tracker table lists open bugs left deliberately unrepaired (`roadmap.md:1139-1144`); the issue is the tracker.
- **Ledger pair:** `scripts/gen_ad_ledger.py` (not `--online`). Expected: `ad-ledger-snapshot.json` changes its `git` header; `open-ads-report.md` gains a BF-1016 allocated-open row (it has no BF-1016 row at this head); no other row changes state.
- **Commit subject** (the orchestrator commits): `#1907 S1: a routed chain think decides once; phase 2 runs on the triage's results`. **PR title:** the same. The PR body says `Refs #1907` and lists the tests changed knowingly (Section 4.2).

## Section 6: round 1 repair (2026-12-06, review of `64e41230`)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1016s1r1), saved by the orchestrator.

Round 1's first reviewer found two defects in C1 (`64e41230`); each is one item below. Findings from a later reviewer in this round go in 6.3, 6.4 and so on. Their mutants continue from M16. Line numbers are at `64e41230`.

### 6.1 Finding 1 (P2): an unseeded call passed `seed_results` to every executor

- **Defect.** `_execute_sub_task_chain` passed `seed_results=seed_results` to `execute` on every call (`cognitive_agent.py:6315`). An executor whose `execute` has the base signature raised TypeError on an unseeded call: the external chain (`:3936`) or the no-decision fallback (`:6585`). `:6317` caught it and the chain fell to the single call. Acceptance criterion 3 was false for such an executor.
- **Reach.** Injected only. ProbOS installs `SubTaskExecutor` (`startup/finalize.py:6307`, set at `:6344`), whose `execute` takes the keyword (`sub_task.py:299`).
- **Repair.** The keyword goes to `execute` only with seeds, so an unseeded call is the base call byte for byte. Rejected options:
  - catching the TypeError and calling again: it also catches one raised inside a handler and runs the chain twice;
  - inspecting the signature in `set_sub_task_executor`: more code for an injected-only reach;
  - recording it as a limit: criterion 3 would stay false.
- **Recorded limit.** An executor without the keyword cannot serve phase 2a. The seeded call raises, `:6317` logs it at error level and the think takes the single call. Running the full chain again would bring back the second decision S1 removes. This is not pinned by a test.

Block 6.1 (`cognitive_agent.py`, the `execute` call in `_execute_sub_task_chain`):

SEARCH:
```
        try:
            results = await self._sub_task_executor.execute(
                chain,
                observation,
                agent_id=self.id,
                agent_type=self.agent_type,
                intent=observation.get("intent", ""),
                intent_id=observation.get("intent_id", ""),
                journal=self._cognitive_journal,
                seed_results=seed_results,
            )
```
REPLACE:
```
        # BF-1016 (#1907): the keyword goes only with seeds, so an unseeded call is the base call
        # and an injected executor whose execute() predates seed_results still runs it.
        seed_kwargs = {"seed_results": seed_results} if seed_results else {}
        try:
            results = await self._sub_task_executor.execute(
                chain,
                observation,
                agent_id=self.id,
                agent_type=self.agent_type,
                intent=observation.get("intent", ""),
                intent_id=observation.get("intent_id", ""),
                journal=self._cognitive_journal,
                **seed_kwargs,
            )
```

**Test.** A6, `TestOneDecisionPerThink::test_an_executor_without_seed_results_still_runs_an_unseeded_chain`.
- Setup: A4's setup, then `agent.set_sub_task_executor(_BaseSignature(agent._sub_task_executor))`. `_BaseSignature` is a new test double: `enabled`, `can_execute`, and an `execute` with the base signature that delegates to the real executor.
- Asserts: `decision is not None`, `minds.calls == 2`, `compose.priors == [TRIAGE]`, `decision["chain_steps"] == 5`.

**B1, on `64e41230` with the test edits applied:**

| Test | On C1 |
|---|---|
| A6 | AssertionError at `decision is not None`: `_BaseSignature.execute` gets `seed_results=()`, TypeError, caught at `:6317`; `:6585` returns None |
| E1-E7, A1-A5 | pass (controls; the real executor takes the keyword) |

**Mutants:**

| M | Mutant (candidate text -> mutant) | Killed by |
|---|---|---|
| M14 | `seed_kwargs = {"seed_results": seed_results} if seed_results else {}` -> `seed_kwargs = {"seed_results": seed_results}` | A6 |
| M15 | delete the line `**seed_kwargs,` | A2 (`compose.priors == [TRIAGE]` reads `[]`), A1 |

`cognitive_agent.py`'s sha256 changes, so M9-M13 are rerun on the repaired tree. M1-M8 touch only `sub_task.py`, which is unchanged. The focused list is the 41 files of 4.4, unchanged.

### 6.2 Finding 2 (P3, text): no episode carries a routed think's chain fields

- **True.** The decision dict and `observation["_chain_metadata"]` (`:8027-8032`) keep `chain_steps == 5` for a routed think.
- **Untrue as written.** "A routed think's episode metadata keeps 5." `_chain_metadata` reaches an episode only in `_store_action_episode` (`:12913`), which returns early for `proactive_think` and `ward_room_notification` (`:12838-12842`). Those are the only routed intents (`:400-403`). Their dedicated writers (`proactive.py`, `ward_room/`) copy no chain field. This was so before S1 as well.
- **Corrected text.** Decision 3(b), Section 5's DECISIONS block and `DECISIONS.md`'s S1 entry.
- **Out of scope.** The omission predates S1 and is recorded on #2018. No source or test changes for this item.

Absence verified (2026-12-06, `64e41230`):
```
CLAIM: no dedicated episode writer copies a chain field
RUN:   Grep "sub_task_chain|chain_source|chain_steps" src/probos (excluding cognitive_agent.py)
FOUND: procedures.py:1406,1429,1432-1433,1479,1491; chain_optimizer.py:162-282; journal.py:67,443,453; chain_trace.py:24; sub_task.py; events.py:436,1119; journal_token_report.py; token_accounting_check.py:106; config_models/knowledge.py:19
HOLDS: yes (no proactive.py or ward_room/ hit)
```

### 6.3 Second reviewer, F2 (P3): the agent read the caller's seeds again after the chain ran

Line numbers in 6.3 and 6.4 are at `f0fce70b`.

- **Defect.** `SubTaskExecutor.execute` takes one tuple of the seeds at the call (`sub_task.py:323`, E6). `_execute_sub_task_chain` then read the caller's sequence again after the await: the BF-206 count (`cognitive_agent.py:6357`), the brief loop (`:6390`) and the decision count (`:6401`). A caller that changed its list while the chain ran got a count and a brief for inputs the handlers never saw. The reviewer's probe: `chain_steps` 1 for 3, and the brief None.
- **Reach.** Injected only. Handlers get a new list built from the executor's tuple, and the one seeded caller passes `triage_results`, a local of the routing function (`:6670`).
- **Repair.** One `seeds = tuple(seed_results)` before the execute call. The keyword, both counts and the brief read `seeds`. This supersedes Section 2's blocks 2.5 to 2.7 and 6.1's keyword line where they read `seed_results`. Rejected options:
  - a snapshot at the phase 2a call only: a later caller or an injected double reaches the re-read again;
  - typing the parameter as a tuple: nothing enforces it at run time;
  - recording it as a limit: four lines repair it.

Block 6.3a (`cognitive_agent.py`, before the execute call):

SEARCH:
```
        # BF-1016 (#1907): the keyword goes only with seeds, so an unseeded call is the base call
        # and an injected executor whose execute() predates seed_results still runs it.
        seed_kwargs = {"seed_results": seed_results} if seed_results else {}
```
REPLACE:
```
        # BF-1016 (#1907): the caller's seeds, read once before the chain runs; the keyword, both
        # counts and the brief read this tuple, never the caller's sequence again.
        seeds = tuple(seed_results)
        # BF-1016 (#1907): the keyword goes only with seeds, so an unseeded call is the base call
        # and an injected executor whose execute() predates seed_results still runs it.
        seed_kwargs = {"seed_results": seeds} if seeds else {}
```

Blocks 6.3b to 6.3d replace `len(seed_results)` with `len(seeds)` at `:6357` and `:6401`, and `[*seed_results, *results]` with `[*seeds, *results]` at `:6390`. Comments are unchanged.

**Test.** A7, `TestOneDecisionPerThink::test_the_agent_reads_the_seeds_once_at_the_call[approve|suppress]`.
- Setup: `crew(w, [], ...)`; the caller list is `[SEEDS[0], ANALYZE "a" with composition_brief {"situation": "triage"}]`; COMPOSE is `_Step(on_call=caller.clear)`; EVALUATE is `_Phase2` with `{"recommendation": evaluation}`; chain `c, e`; a direct call to `_execute_sub_task_chain(..., seed_results=caller)`.
- Asserts: `caller == []`, `compose.priors == [["q", "a"]]`, `chain_steps == 4`; suppress: `_suppressed is True`; approve: `_composition_brief == {"situation": "triage"}`.

**B1, on `f0fce70b` with the test edits applied:**

| Test | On C1r |
|---|---|
| A7[approve] | AssertionError at `chain_steps == 4` (2: `:6401` reads the emptied list) |
| A7[suppress] | AssertionError at `chain_steps == 4` (2: `:6357`) |
| E1-E7, A1-A6 | pass (controls) |

**Mutants** (each "from" text occurs once in `cognitive_agent.py` on the candidate tree):

| M | Mutant (candidate text -> mutant) | Killed by |
|---|---|---|
| M16 | `len(chain.steps) + len(seeds),  # AD-632g` -> `len(chain.steps) + len(seed_results),  # AD-632g` | A7[approve] |
| M17 | `len(chain.steps) + len(seeds),  # BF-1016` -> `len(chain.steps) + len(seed_results),  # BF-1016` | A7[suppress] |
| M18 | `for r in [*seeds, *results]:` -> `for r in [*seed_results, *results]:` | A7[approve] (brief None) |
| M19 | `seeds = tuple(seed_results)` -> `seeds = seed_results` | A7[approve], A7[suppress] |

Forwarding the caller's sequence in the keyword in place of `seeds` is equivalent, because the executor takes its own tuple (`sub_task.py:323`, E6). It is not a mutant.

`cognitive_agent.py`'s sha256 changes, so M9 to M15 are rerun. Their "from" texts now read `seeds` where they read `seed_results`:
- M9: `for r in [*seeds, *results]:` -> `for r in results:`
- M10: `len(chain.steps) + len(seeds),  # AD-632g` -> `len(chain.steps),  # AD-632g`
- M11: `len(chain.steps) + len(seeds),  # BF-1016` -> `len(chain.steps),`
- M14: `seed_kwargs = {"seed_results": seeds} if seeds else {}` -> `seed_kwargs = {"seed_results": seeds}`
- M12, M13 and M15 are unchanged.

M1 to M8 touch only `sub_task.py`, which is unchanged. The focused list is the 41 files of 4.4, unchanged.

### 6.4 Second reviewer, F3 (P3, text)

- The same claim as 6.2, plus one more place: Absence Verified, "chain_steps readers", named the `_chain_metadata` read as the reader of the decision value without saying that `_store_action_episode` returns first for both routed intents. That line is corrected.
- Checked at `f0fce70b` and true: this contract's Decision 3(b), Section 5's DECISIONS block, 6.2 and the 4.4 anchor list of consumers; `DECISIONS.md`'s S1 entry. `PROGRESS.md` says nothing about episodes.
- No source or test changes for this item.

## What This Does NOT Change

- `compose.py`, `evaluate.py`, `reflect.py`, `analyze.py`, `query.py` and `_extract_intended_actions`.
- `_re_reflect_with_feedback`, the no-decision fallback, the silent short-circuit, the non-communication single call, the external chain path, `record_declared`, `settle_intended_actions` and skill loading.
- `SubTaskChain`, `SubTaskSpec`, `SubTaskResult`, `validate_chain`, `_get_ready_steps`, the semaphore, events, config and `system.yaml`.
- `predictive_branching/executor.py:94` (it passes no `seed_results`; the default keeps it as it is).
- The format defect (compose reads the raw ANALYZE list) is slice 2 of #1907.

## Acceptance Criteria

1. A routed think whose ANALYZE would decide differently on a second call runs ANALYZE once. Compose reads the triage's decision, the proposal is filed and the ledger records no drop (A1).
2. COMPOSE, EVALUATE and REFLECT receive the triage's QUERY and ANALYZE ahead of their own results. The decision keeps `chain_steps == 5`, `chain_source` and the triage's composition brief (A2, A3).
3. Seeds reach every handler first and appear in no journal row, trace, NATS publish, event count or step limit. A clashing seed is refused before any step (E1-E6). With no seeds, the behaviour is as before, including for an executor whose execute() takes no seed_results (E7, A4, A5, A6).
4. B1 holds, M1-M13 are killed, and the 4.4 commands pass. Section 6's B1 holds and its mutants are killed.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, `686be13b`)

```
src/probos/cognitive/sub_task.py
  17-18: import uuid / from dataclasses import dataclass, field (no Sequence import)
  20: from typing import Any, Callable, Protocol, runtime_checkable
  81: required: bool = True
  82: depends_on: tuple[str, ...] = ()
  139: class SubTaskChainError(SubTaskError)
  288-298: async def execute(... journal: Any | None = None,) -> list[SubTaskResult]
  314-323: "6. No nesting ..." / async with self._chain_semaphore: / return await self._execute_chain(
  325-336: async def _execute_chain(...) / "Inner chain execution (AD-636: ...)"
  347-355: max_steps = 6 ... raise SubTaskChainError(... max is ...) / chain_id = uuid.uuid4().hex[:8]
  367-399: try: await asyncio.wait_for(self._execute_steps(... chain_start_time=chain_start,) ... finally: self._emit_chain_event(... chain_steps=len(chain.steps), total_tokens=...)
  403-417: async def _execute_steps(... chain_start_time: float,) -> None: / "AD-632h: Execute steps respecting dependencies..."
  418-422: completed: set[str] = set() ... while len(completed) < len(chain.steps):
  431-432: result = await self._execute_single_step( / spec, step_index, context, list(results),
  441-443, 492-494: self._publish_step_to_nats(...)
  450: prior = list(results)  # Snapshot for all parallel handlers
  510-521: _get_ready_steps: no depends_on -> all prior steps of the chain
  657-685: journal.record(... dag_node_id=f"st:{chain_id}:{step_index}:{type}")
  687-727: ChainExecutionTrace(... step_name=spec.name ...) / journal.record_chain_trace
  735-738: a failed required step raises SubTaskStepError
  755-771: SubTaskChainCompletedEvent(... chain_steps=chain_steps, total_tokens=total_tokens ...)
src/probos/cognitive/cognitive_agent.py
  16: from collections.abc import Mapping
  58: from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY  # BF-688
  320-324: metadata["intended_actions"] from observation["_intended_actions"]
  5955, 6018, 6301, 6549, 6752: self._sub_task_executor.execute(
  6042-6063: _extract_intended_actions (lower, strip, comma split)
  6103-6157: COMPOSE steps without depends_on; evaluate/reflect depends_on compose/evaluate names
  6235-6244: _execute_sub_task_chain(self, chain, observation: dict,) -> dict | None
  6300-6311: execute(... journal=self._cognitive_journal,) / except Exception as exc: / import asyncio as _asyncio
  6310-6323: SubTaskError -> return None
  6346-6348: "chain_source": chain.source, "chain_steps": len(chain.steps), "_suppressed": True,
  6379-6383: _composition_brief = None / for r in results: ANALYZE ... break
  6391: "chain_steps": len(chain.steps),  # AD-632g: step count for extraction
  6403: from probos.cognitive.sub_task import SubTaskChain, SubTaskType
  6534-6535: triage_steps / execute_steps
  6563-6565: intended_actions = ...; observation["_intended_actions"] = intended_actions
  6571-6578: no intended_actions -> self._execute_sub_task_chain(full_chain, observation)
  6603-6607: record_declared(... path="chain" if has_comm_action and execute_steps else "single_call")
  6650-6651: # Phase 2a: Execute full chain with skills loaded / chain_result = await self._execute_sub_task_chain(full_chain, observation)
  6703-6705: _re_reflect_with_feedback(full_chain, observation, chain_result)
  7982-7984, 8010-8015: _composition_brief and chain_steps consumers
src/probos/cognitive/sub_tasks/compose.py
  52, 148-149, 293-294, 312: intended_actions read raw from ANALYZE
  378: _augmentation_skill_instructions; 500: _oracle_context; 510: _ward_room_lookup_context
  625: ComposeHandler.__init__(self, *, llm_client, runtime)
src/probos/cognitive/sub_tasks/analyze.py:133: _oracle = context.get("_oracle_context", "")
src/probos/cognitive/action_accounting.py:106-124: record_declared data={"intended": tags, "path": path, ...}
src/probos/agent_work_tags.py:373-381: agent_work_service(None) -> None; instructions ""
tests/bf934_world.py:180-187: async def crew(w, intended, answer) ... register_handler(ANALYZE, Analysis(intended))
tests/test_ad1270_boot_camp_repair_a1.py:184, 188, 193, 215, 240 (the five edits)
pyproject.toml:181: asyncio_mode = "auto"
```

## Absence Verified (2026-12-06)

```
CLAIM: ANALYZE reads no skill instructions
RUN:   Grep "_augmentation_skill_instructions" src/probos
FOUND: cognitive_agent.py:3929, 4089, 4092, 6576, 6641, 11331, 11533; compose.py:378; reflect.py:108, 196, 278
HOLDS: yes (no analyze.py or query.py hit)

CLAIM: a phase-2 step depends on no triage step
RUN:   Grep "depends_on" src/probos/cognitive
FOUND (SubTaskSpec sites): cognitive_agent.py:6113, 6120, 6149, 6156 (compose/evaluate names); 6736 (re-reflect clears it)
HOLDS: yes

CLAIM: callers of SubTaskExecutor.execute
RUN:   Grep "sub_task_executor|_executor\.execute\(" src/probos
FOUND: cognitive_agent.py:5955, 6018, 6301, 6549, 6752; predictive_branching/executor.py:94
HOLDS: six callers, not five; :94 passes no agent_id (a TypeError against the real executor, caught at :95); predictive_branching is disabled (config/system.yaml:1968) and no src line calls speculation_executor.

CLAIM: no test calls _execute_chain or _execute_steps directly
RUN:   Grep "\._execute_chain\(|\._execute_steps\(|_get_ready_steps\(" tests
FOUND: test_ad632h_parallel_dispatch.py:210-259 (_get_ready_steps only)
HOLDS: yes

CLAIM: one context write in the handlers
RUN:   Grep "context\[...\]\s*=|context\.update|context\.pop|context\.setdefault" src/probos/cognitive/sub_tasks
FOUND: evaluate.py:456
HOLDS: yes

CLAIM: SUB_TASK_CHAIN_COMPLETED has no reader beyond persistence
RUN:   Grep "SUB_TASK_CHAIN_COMPLETED" src/probos
FOUND: event_persistence.py:410, events.py:436, 1114, sub_task.py:303, 755, 771
HOLDS: yes

CLAIM: chain_steps readers
RUN:   Grep "\bchain_steps\b" src/probos
FOUND: events.py:1119; cognitive_agent.py:6347, 6391, 6594, 8014; sub_task.py:393, 748, 764
HOLDS: one reader of the decision value (8014 -> _chain_metadata, read at 12896 in _store_action_episode, which returns first for both routed intents, so no episode stores it for a routed think; Section 6.2)

CLAIM: no source-scan test pins the phase-2a line
RUN:   Grep "Phase 2a|_execute_sub_task_chain\(full|second ANALYZE" tests
FOUND: none
HOLDS: yes
```
Not verified (read-only, no test run): the B1 outcomes and the mutant kills are by reading. Whether the real `ComposeHandler` runs in `bf934_world` without a further runtime attribute was not checked; A1's stop rule covers it.

## Prior Art and Blind Spots

- **Internal.**
  - AD-643a DD-2 (`DECISIONS.md:8107`): the shortcut, superseded here.
  - BF-934 S1 G1: the cache concern; met by an argument, not a cache.
  - AD-632h: `depends_on` scheduling, unchanged.
  - AD-696 and AD-1347 S4: the lookups between the phases (Decision e).
- **LangGraph** ([use time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel)): `update_state(..., as_node=...)` records a node as the producer of values, and execution resumes from its successors. Adapted: the seeds stand for the triage nodes' output and phase 2 starts at their successors. A checkpointer is rejected; one process, one turn.
- **Prefect** ([caching](https://docs.prefect.io/v3/concepts/caching)): a task with a stored result under its input key is skipped. Rejected: it is the input-keyed cache G1 declined.
- **Reference projects** (judged against 2026-12-06): LangGraph was reviewed 2026-10-16 with a 180-day interval, so not overdue; examined here, row update in Section 5. Hermes Agent (2026-06-06) is overdue and unrelated to this problem: considered, deferred.
- **Blind spots.**
  - Decision (e): the brief no longer reflects the lookup.
  - Decision (f): the telemetry shift. A post-merge recount must count ANALYZE per `intent_id`.
  - A clash falls through to the single call (Decision d).
  - The sixth `execute` caller is latent (Absence Verified); recorded as a comment on #489 (AD-633), with no new issue.
  - Crew acceptance point 5, readers of the decision on the chain path: `cognitive_agent.py:6563-6611`, `:6620`, `:6675`, `:320-324`; `action_accounting.py:137`; `:11666` read the triage list. `compose.py:52`, `:148`, `:293` and `evaluate.py:52-72` read ANALYZE from `prior_results`. That was the second ANALYZE before S1 and is the triage's after it, raw for compose (slice 2).
