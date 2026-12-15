# BF-1071: the speculation executor passes the agent id to the sub-task executor, and its stand-in keeps the real signature (#2143 J10)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1071 (allocated on #2143, comment 7721096983: highest in use BF-1068 by issue titles, BF-1067 by `prompts/`; next free BF-1072). `prompts/bf-107*` matches nothing on this base and `git log --all --grep=BF-1071` is empty (section 11).

**Base:** `d0cd7e786c1b` (main `20005080a7e6` plus wave 1: BF-1065, BF-1066, BF-1067). Wave 1 touches neither file below (`git diff --stat 20005080a7e6 HEAD`, section 10), so this slice applies to main with or without wave 1.

**Status:** ready to build. **Dependencies:** none. **Estimated tests:** in `tests/test_ad633_predictive_branching.py` 1 new function (1 case), 1 extended function (1 case) and the stand-in `_StubSubTaskExecutor` reshaped: the file goes from 35 functions / 35 cases to 36 / 36 (no parametrization in the file; section 11).

**Design decided** in the Architect's read-only consult of 2026-12-15 (#2143, comment 7719038986): design holds; pass `agent_id` and `agent_type` from `request.descriptor`. Inside the delegated envelope; nothing needs the Captain.

## 1. Problem

`#2143` item J10 (P3). `src/probos/cognitive/predictive_branching/executor.py:94`:

```python
            results = await self._executor.execute(request.chain, context or {})
```

`SubTaskExecutor.execute` (`src/probos/cognitive/sub_task.py:316-327`) takes `agent_id` as a required keyword-only argument (`:320-321`: `*,` then `agent_id: str,`). Binding the base call raises `TypeError` ("missing 1 required keyword-only argument: 'agent_id'") before the coroutine body runs, so no handler runs and the executor's `finally` (`sub_task.py:433-446`, the completion event) is never reached. `SpeculationExecutor.dispatch` catches it (`executor.py:95-100`), logs `AD-633b: speculative chain execute failed for %s; skipping` at WARNING and returns `None`. So every dispatch that passes the budget gate returns `None`, and the cache is never written by it.

The test suite never saw it: the stand-in `_StubSubTaskExecutor.execute(self, chain, context)` (`tests/test_ad633_predictive_branching.py:482`) accepts exactly the defective call, so `test_executor_dispatch_stores_in_cache` (`:547-568`) passes at the base. The stand-in pins the defect as the contract.

**Inert twice on this tree** (enumerations in section 11):
1. The feature is off: `config/system.yaml:1972-1973` (`predictive_branching:` / `enabled: false`) and the model default `PredictiveBranchingConfig.enabled: bool = False` (`src/probos/config_models/knowledge.py:439,447`); `_wire_predictive_branching` returns `False` before constructing anything when it is off (`src/probos/startup/finalize.py:3092-3094`). `predictive_branching` appears in no other file under `config/`.
2. No production code calls `dispatch` or `dispatch_anticipatory`: `runtime.speculation_executor` is assigned (`runtime.py:1428`, `finalize.py:3138`) and read nowhere in `src`; `dispatch_anticipatory` is called by no one; the only `self.dispatch(` is `executor.py:133` inside `dispatch_anticipatory`; the two policy seams are Protocols whose only implementations are the NoOp classes (`policy.py:22,33,43,52`) and are used nowhere in `src` outside the package's `__init__.py` re-exports.

**What changes on screen or on the vessel today:** nothing (both reasons above). **What a future enablement would see** (config on and a caller added): a speculative chain whose handlers run and whose payload is cached, budget consumption recorded from the chain's real tokens, and, when the sub-task executor has an event emitter, a completion event handed to that emitter whose payload names the predicted agent (the production wiring then wraps that payload a second time: F6); at the base the same setup gives one WARNING per dispatch and no result.

## 2. Solution

`dispatch` passes `agent_id=request.descriptor.agent_id` and `agent_type=request.descriptor.agent_type` (`PredictionDescriptor`, `engine.py:45-49`), the same pair the five chain callers in `cognitive_agent.py` pass for the agent itself (`:6007-6011`, `:6074-6078`, `:6363-6367`, `:6625-6629`, `:6839-6843`). The budget and the cache are already keyed by `request.descriptor.agent_id` (`executor.py:76-77,104-105,117-119`), so the chain's attribution now agrees with them.

The stand-in is reshaped to the real keyword signature and records who each chain ran as, and one new test dispatches through a REAL `SubTaskExecutor`, so a signature mismatch between `dispatch` and `execute` can no longer hide behind a stand-in.

The module docstring's claim that speculative chains are "tagged `source="speculation"`" is false at the base (nothing in `src`, `config` or `tests` applies it: section 11). It is reworded to say the tag is not applied; applying it is a follow-up (F1).

Rejected heavier designs (one line each):
- A new `agent_id`/`agent_type` argument on `dispatch`: a second source of identity that could disagree with the descriptor the budget and cache use; the descriptor already carries it.
- A `source` argument on `SubTaskExecutor.execute` for the speculation tag: changes a shared signature with six callers for a feature that is off; recorded as F1.
- Setting `request.chain.source = "speculation"` inside `dispatch`: mutates the caller's chain object (`SubTaskChain` is a mutable dataclass, `sub_task.py:131-137`); recorded as F1.

## 3. Decisions

- **D1. Identity from the descriptor.** Both values come from `request.descriptor`; nothing new is read from `context`.
- **D2. `intent` is not passed.** `descriptor.intent_type` is the predicted intent, not one the agent acted on; passing it into `execute(intent=...)` would label journal rows and the completion event with a guess. Considered, deferred (F2).
- **D3. Error handling unchanged.** The `except Exception` at `executor.py:95-100` stays (Tier 2, log-and-degrade): a `SubTaskChainError` or `SubTaskStepError` from a real chain still gives `None`.
- **D4. The stand-in mirrors the full real signature** (`chain, context, *, agent_id, agent_type="", intent="", intent_id="", journal=None, seed_results=()`), so a later call that passes another real keyword is accepted as the real executor would accept it, and a call missing `agent_id` is refused as the real executor refuses it.

## 4. Consumers (by enumeration; section 11 shows the commands)

| Symbol changed | Consumer | Why it is exercised |
|---|---|---|
| `SpeculationExecutor.dispatch` (the `execute` call) | `tests/test_ad633_predictive_branching.py` `TestSpeculationExecutor` (`:500-595`) | the only tests that construct `SpeculationExecutor` (`:511,:533,:559,:580`); `:547` (`test_executor_dispatch_stores_in_cache`) goes red at the head with the base stand-in (`TypeError: ... got an unexpected keyword argument 'agent_id'`, caught, `assert None is not None`), hence the reshape |
| `_StubSubTaskExecutor` | same file `:532`, `:556` | its two constructions; `:544` reads `sub.called`, kept |
| `SubTaskExecutor.execute` (read, not changed) | the new test; `tests/test_ad632a_sub_task_foundation.py` | the new test reads `SUB_TASK_CHAIN_COMPLETED`'s `to_dict()` shape (`events.py:552-560`, `["data"]["agent_id"]`), the same shape `test_ad632a_sub_task_foundation.py:479-494` pins; added to the focused command as the owner of that shape |
| `PredictionDescriptor` (read, not changed) | `tests/test_ad633_predictive_branching.py` only (`_descriptor`, `:489-497`) | `tests/test_ad1270e2f_knowledge_models.py:101` names the config key only |
| `executor.py` module docstring | none | no test or script reads the file as text (section 11) |

Other stand-ins and callers of `execute` that pass a chain, checked and NOT affected (they drive `cognitive_agent.py`, not `dispatch`): `tests/test_bf1016_one_decision_per_think.py:158` (already keyword-only with `agent_id`); the 25 test files that construct a real `SubTaskExecutor(` (section 11) call `execute` directly or through `cognitive_agent.py`. `SpeculationExecutor` appears in no other test file.

## 5. Tests

File `tests/test_ad633_predictive_branching.py`. Base: 35 functions / 35 cases. Head: 36 / 36.

| Id | Test | Kind | Premise (read in the code it drives) | Base (test edits on base `src`) | Head |
|---|---|---|---|---|---|
| NEW-1 | `TestSpeculationExecutor::test_executor_dispatch_runs_a_real_sub_task_chain` | new | real `SubTaskExecutor()` (config `None`: semaphore 4, `max_steps` 6, `sub_task.py:255-261,384-386`); one ANALYZE step with no `context_keys`, so the handler gets the very dict `dispatch` passes (`:612-617`); handler returns `success=True`, `tokens_used=7`; no journal, so no journal row or trace (`:706,:736`); `_emit_chain_event` emits once in `finally` (`:433-446`) as `{"type", "data", "timestamp"}` (`events.py:552-560`); CHEAP tier with `agency_level=None` passes `try_reserve` (`budget.py:71-96`; estimate 50 tokens, `executor.py:177-185`, against 10 000); `cache.store` keeps the payload object and `lookup` returns it (`cache.py:97-104,136`) | RED: `AssertionError: assert None is not None` (binding fails with `TypeError` missing `agent_id`; `dispatch` returns `None`; handler never runs; no event) | GREEN |
| EXT-1 | `TestSpeculationExecutor::test_executor_dispatch_stores_in_cache` | extended (`:547`) | the reshaped stand-in refuses a call without `agent_id` as the real one does; adds `assert sub.calls == [{"agent_id": "a1", "agent_type": "t1"}]` (`_descriptor`, `:491-492`) | RED: `AssertionError: assert None is not None` (stand-in raises `TypeError` missing keyword-only `agent_id`; caught) | GREEN |
| - | `test_executor_budget_denied_returns_none` (`:523`) | unchanged | ZERO_COST is refused before `execute` (`budget.py:71-72`), `sub.called is False` | GREEN | GREEN |

**Red-first count:** with section 6's test edits on the base `src`: 36 cases, 2 red (NEW-1, EXT-1, both at `assert None is not None`), 34 green. The other 33 tests do not touch `execute`.

**Proves:** a dispatch through a real `SubTaskExecutor` runs its handler with the caller's context, returns and caches the payload with the chain's real tokens, and the executor attributes the chain to the descriptor's `agent_id` and `agent_type` in the completion event it hands to its emitter callback (the envelope shape that `test_ad632a_sub_task_foundation.py:479-494` pins). **Does not prove:** anything about a production caller (there is none), the journal path (dispatch passes no journal), the `source` tag (F1), what a runtime listener receives (production wires `runtime.emit_event`, which wraps the payload a second time: F6), or behaviour with the feature enabled on a vessel.

## 6. Implementation

Each SEARCH occurs exactly once in its base file. Both files are `i/lf w/crlf`; keep LF.

### Section 1: `src/probos/cognitive/predictive_branching/executor.py`

**P-EXE-1** (`:3-6`, module docstring)

SEARCH:
```python
Speculative chains are tagged ``source="speculation"`` so AD-632 token
attribution can route them to the speculation budget pool. Emits
PREDICTION_ERROR_RECORDED (AD-633h) when a previously-cached prediction is
later observed to diverge from the agent's actual decision.
```

REPLACE:
```python
Each speculative chain runs as the agent its descriptor names: ``dispatch``
passes the descriptor's ``agent_id`` and ``agent_type`` to
``SubTaskExecutor.execute`` (BF-1071), which requires the first. The
``source="speculation"`` tag meant for AD-632 token attribution is not applied:
``execute`` takes no source argument, and this module leaves ``chain.source``
as the caller built it. Emits PREDICTION_ERROR_RECORDED (AD-633h) when a
previously-cached prediction is later observed to diverge from the agent's
actual decision.
```

**P-EXE-2** (`:93-95`, the `execute` call)

SEARCH:
```python
        try:
            results = await self._executor.execute(request.chain, context or {})
        except Exception:
```

REPLACE:
```python
        try:
            # BF-1071: execute() requires agent_id; the chain runs as the agent the
            # prediction is for, as every chain caller in cognitive_agent.py passes it.
            results = await self._executor.execute(
                request.chain,
                context or {},
                agent_id=request.descriptor.agent_id,
                agent_type=request.descriptor.agent_type,
            )
        except Exception:
```

### Section 2: `tests/test_ad633_predictive_branching.py`

**P-TST-1** (`:1-8`, module docstring counts)

SEARCH:
```python
"""AD-633 v1: Predictive Cognitive Branching — 35 focused tests.

Test classes:
  A. TestPredictionEngine          — 8 tests (engine.py)
  B. TestSpeculationCache          — 7 tests (cache.py)
  C. TestSpeculationBudget         — 6 tests (budget.py)
  D. TestAccuracyTracker           — 4 tests (accuracy.py)
  E. TestSpeculationExecutor       — 4 tests (executor.py)
```

REPLACE:
```python
"""AD-633 v1: Predictive Cognitive Branching — 36 focused tests.

Test classes:
  A. TestPredictionEngine          — 8 tests (engine.py)
  B. TestSpeculationCache          — 7 tests (cache.py)
  C. TestSpeculationBudget         — 6 tests (budget.py)
  D. TestAccuracyTracker           — 4 tests (accuracy.py)
  E. TestSpeculationExecutor       — 5 tests (executor.py; BF-1071 adds one)
```

(The dashes in these lines are the file's existing U+2014 characters; copy them from the file.)

**P-TST-2** (`:37-39`, imports)

SEARCH:
```python
    compute_signature,
)
from probos.config import PredictiveBranchingConfig, SystemConfig
```

REPLACE:
```python
    compute_signature,
)
from probos.cognitive.sub_task import (
    SubTaskChain,
    SubTaskExecutor,
    SubTaskResult,
    SubTaskSpec,
    SubTaskType,
)
from probos.config import PredictiveBranchingConfig, SystemConfig
from probos.events import EventType
```

**P-TST-3** (`:472`, class E header)

SEARCH:
```python
# Class E — TestSpeculationExecutor (4 tests)
```

REPLACE:
```python
# Class E — TestSpeculationExecutor (5 tests)
```

**P-TST-4** (`:476-486`, the stand-in)

SEARCH:
```python
class _StubSubTaskExecutor:
    def __init__(self, results: list[Any] | None = None, raises: bool = False) -> None:
        self.results = results or []
        self.raises = raises
        self.called = False

    async def execute(self, chain: Any, context: dict[str, Any]) -> list[Any]:
        self.called = True
        if self.raises:
            raise RuntimeError("execute boom")
        return self.results
```

REPLACE:
```python
class _StubSubTaskExecutor:
    """Stands in for ``SubTaskExecutor``; ``execute`` keeps the real signature (BF-1071).

    The earlier stand-in took ``(chain, context)`` only, so it accepted the call the
    real executor refuses for want of ``agent_id``. ``calls`` records who each chain
    ran as.
    """

    def __init__(self, results: list[Any] | None = None, raises: bool = False) -> None:
        self.results = results or []
        self.raises = raises
        self.called = False
        self.calls: list[dict[str, str]] = []

    async def execute(
        self,
        chain: Any,
        context: dict[str, Any],
        *,
        agent_id: str,
        agent_type: str = "",
        intent: str = "",
        intent_id: str = "",
        journal: Any | None = None,
        seed_results: Any = (),
    ) -> list[Any]:
        self.called = True
        self.calls.append({"agent_id": agent_id, "agent_type": agent_type})
        if self.raises:
            raise RuntimeError("execute boom")
        return self.results
```

**P-TST-5** (`:556-570`, EXT-1 and NEW-1; NEW-1 goes between `:568` and `:570`)

SEARCH:
```python
        sub = _StubSubTaskExecutor(
            results=[SimpleNamespace(tokens_used=42)]
        )
        ex = SpeculationExecutor(
            sub_task_executor=sub, cache=cache, budget=budget, accuracy_tracker=tracker
        )
        descriptor = _descriptor()
        result = await ex.dispatch(
            SpeculationRequest(descriptor=descriptor, chain=SimpleNamespace(steps=[]))
        )
        assert result is not None
        assert result["tokens_used"] == 42
        assert cache.lookup(descriptor.signature) is not None

    def test_executor_record_outcome_error_emits_event(self) -> None:
```

REPLACE:
```python
        sub = _StubSubTaskExecutor(
            results=[SimpleNamespace(tokens_used=42)]
        )
        ex = SpeculationExecutor(
            sub_task_executor=sub, cache=cache, budget=budget, accuracy_tracker=tracker
        )
        descriptor = _descriptor()
        result = await ex.dispatch(
            SpeculationRequest(descriptor=descriptor, chain=SimpleNamespace(steps=[]))
        )
        assert result is not None
        assert result["tokens_used"] == 42
        assert cache.lookup(descriptor.signature) is not None
        # BF-1071: the chain ran as the descriptor's agent.
        assert sub.calls == [{"agent_id": "a1", "agent_type": "t1"}]

    @pytest.mark.asyncio
    async def test_executor_dispatch_runs_a_real_sub_task_chain(self) -> None:
        """BF-1071: dispatch through a real SubTaskExecutor runs the handler and names the agent.

        Before BF-1071 the call lacked ``agent_id``: binding it raised TypeError,
        dispatch logged a warning and returned None, and the handler never ran.
        The completion event is read as the executor hands it to its emitter
        callback (the envelope that test_ad632a_sub_task_foundation pins); the
        runtime's own emitter wraps it a second time (#2143 F6).
        """
        seen: list[dict[str, Any]] = []

        async def analyze(
            spec: SubTaskSpec, context: dict, prior_results: list[SubTaskResult]
        ) -> SubTaskResult:
            seen.append(dict(context))
            return SubTaskResult(
                sub_task_type=spec.sub_task_type,
                name=spec.name,
                result={"ok": True},
                tokens_used=7,
            )

        events: list[tuple[Any, dict[str, Any]]] = []
        sub = SubTaskExecutor(
            emit_event_fn=lambda event_type, payload: events.append((event_type, payload))
        )
        sub.register_handler(SubTaskType.ANALYZE, analyze)
        cache = SpeculationCache(max_entries=4, ttl_seconds=60.0)
        budget = SpeculationBudget(
            tokens_per_window=10_000,
            window_seconds=300.0,
            flush_rate_threshold=0.30,
            flush_rate_window_seconds=3600.0,
        )
        ex = SpeculationExecutor(
            sub_task_executor=sub,
            cache=cache,
            budget=budget,
            accuracy_tracker=AccuracyTracker(ring_size=10),
        )
        descriptor = _descriptor()
        chain = SubTaskChain(
            steps=[SubTaskSpec(sub_task_type=SubTaskType.ANALYZE, name="analyze-speculative")]
        )

        payload = await ex.dispatch(
            SpeculationRequest(descriptor=descriptor, chain=chain),
            context={"thread_id": "th-1"},
        )

        assert payload is not None
        assert seen == [{"thread_id": "th-1"}]
        assert [r.result for r in payload["results"]] == [{"ok": True}]
        assert payload["tokens_used"] == 7
        assert cache.lookup(descriptor.signature) is payload
        completed = [p for et, p in events if et == EventType.SUB_TASK_CHAIN_COMPLETED]
        assert len(completed) == 1
        assert completed[0]["data"]["agent_id"] == "a1"
        assert completed[0]["data"]["agent_type"] == "t1"
        assert completed[0]["data"]["success"] is True

    def test_executor_record_outcome_error_emits_event(self) -> None:
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-EXE-2: the call back to `results = await self._executor.execute(request.chain, context or {})` | NEW-1 (`assert None is not None`: real executor, `TypeError` missing `agent_id`); EXT-1 (`assert None is not None`: stand-in refuses the same way) |
| M2 | P-EXE-2: delete the line `                agent_type=request.descriptor.agent_type,` | NEW-1 (`'' == 't1'` on `completed[0]["data"]["agent_type"]`: the real default is `""`, `sub_task.py:322`); EXT-1 (`[{'agent_id': 'a1', 'agent_type': ''}] == [{... 't1'}]`) |
| M3 | P-EXE-2: `agent_id=request.descriptor.agent_id` -> `agent_id=request.descriptor.agent_type` | NEW-1 (`'t1' == 'a1'`); EXT-1 |
| M4 | P-EXE-2: `agent_type=request.descriptor.agent_type` -> `agent_type=request.descriptor.intent_type` | NEW-1 (`'foo' == 't1'`; `_descriptor` intent is `"foo"`, `:489,:493`); EXT-1 |
| M5 | P-EXE-2: `context or {},` -> `{},` | NEW-1 (`[{}] == [{'thread_id': 'th-1'}]` on `seen`; ANALYZE with no `context_keys` gets the dict unfiltered, `sub_task.py:612-617`). EXT-1 does not kill it (it passes no context) |

**Equivalent:** none known. **Totals:** 5 to kill. Killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `d0cd7e786c1b`, with the sha256 of `executor.py` and of the test file; a Builder whose files match does not repeat it. Test set: `tests/test_ad633_predictive_branching.py`.

## 8. What This Does NOT Change

- `SubTaskExecutor` and every other caller of `execute` (`cognitive_agent.py`, five sites).
- `dispatch`'s budget gate, cache store, token sums, `record_outcome`, `dispatch_anticipatory`, the `except Exception` at `executor.py:95-100`.
- `_wire_predictive_branching`, the config (still off), the policy seams, the AD-633d prefetch in `cognitive_agent.py:4061-4130`.
- No event type, schema, config field, API shape, store or `src` import is added.

## 9. Acceptance Criteria

1. Section 6 applies to base `d0cd7e786c1b`: every SEARCH once. After the build `git status` shows only the two files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (section 6's test edits on the base `src`): 36 cases, 2 red (NEW-1, EXT-1, both `assert None is not None`), 34 green.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M5 (section 7).
5. `uvx ruff check src/probos/cognitive/predictive_branching/executor.py tests/test_ad633_predictive_branching.py` is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans by AST rule (`check_architecture_principles.py:559-564`, `end_lineno - lineno + 1`, direct method children; `srp-size` scans `src` only, `:1031-1036`): `SpeculationExecutor` 171 lines / 6 methods at the base (`executor.py:35-205`) -> 178 / 6 at the head; limits 500 / 15 (`:187-188`); not in `docs/development/architecture-baseline.yaml`. The test classes are not scanned for size; the test file gains no `getsource`/`read_text` (the source-text markers, `:249`).
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_ad633_predictive_branching.py tests/test_ad632a_sub_task_foundation.py -q -n 0
```

Expected: 36 cases in the first file, all green; the base count of the second unchanged.

## 10. Verified Against Codebase (2026-12-15, `d0cd7e786c1b`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                            d0cd7e786c1b18b573025bce89f48e7e769a7a17
git diff --stat 20005080a7e6 HEAD                             18 files; neither executor.py nor test_ad633 among them
git log -1 -- src/probos/cognitive/predictive_branching/executor.py   82016e01 (2026-05-06): unchanged since
git ls-files --eol (the two files)                            i/lf w/crlf
Read executor.py:1-206
  3:  Speculative chains are tagged ``source="speculation"`` so AD-632 token
  35: class SpeculationExecutor:            94: results = await self._executor.execute(request.chain, context or {})
  95-100: except Exception: logger.warning("AD-633b: speculative chain execute failed ...") return None
  76-77, 104-105, 117-119: budget and cache keyed by request.descriptor.agent_id
  133: return await self.dispatch(request, agency_level=agency_level)      205: return 0 (last line of the class)
Read sub_task.py:60-822
  131-137: @dataclass class SubTaskChain (mutable; source: str = "")
  243-261: __init__(config=None, emit_event_fn=None, nats_bridge=None); semaphore 4 without config
  316-327: async def execute(self, chain, context, *, agent_id: str, agent_type: str = "", intent, intent_id, journal, seed_results)
  384-386: max_steps 6 without config     433-446: finally -> _emit_chain_event(agent_id, agent_type, ..., source=chain.source)
  612-617: context filtered only when spec.context_keys     706, 736: journal row and trace only when journal is not None
  819: self._emit_event_fn(EventType.SUB_TASK_CHAIN_COMPLETED, event.to_dict())
Read engine.py:44-56     45: class PredictionDescriptor   48: agent_id: str   49: agent_type: str   50: intent_type: str
Read budget.py:62-106    71-72 ZERO_COST False; 78-80 STANDARD needs agency; CHEAP reserves against the window
Read cache.py:97-104, 107-136   store keeps payload; lookup returns entry.payload
grep -n "class SubTaskChainCompletedEvent|SUB_TASK_CHAIN_COMPLETED =" src/probos/events.py
  436: SUB_TASK_CHAIN_COMPLETED = "sub_task_chain_completed"      1121: class SubTaskChainCompletedEvent(BaseEvent):  (1126 agent_id, 1127 agent_type)
grep -n "def to_dict" src/probos/events.py     552-560: {"type", "data": asdict minus event_type/timestamp, "timestamp"}
grep -n "emit_event_fn=|SUB_TASK_CHAIN_COMPLETED" tests/test_ad632a_sub_task_foundation.py
  481: executor = SubTaskExecutor(emit_event_fn=emitter)      493-494: event_data["data"]["success"], ["data"]["source"]
grep -n "agent_type=self\.agent_type" src/probos/cognitive/cognitive_agent.py
  6011, 6078, 6367, 6629, 6843 (the five execute calls at 6007, 6074, 6363, 6625, 6839, each with agent_id=self.id)
Read tests/test_ad633_predictive_branching.py:1-44, 470-660
  1: 35 focused tests   8: E ... 4 tests   472: Class E (4 tests)   476-486 stand-in   482: async def execute(self, chain, context)
  489-497 _descriptor (a1, t1, "foo", CHEAP, sig_xyz)   523-544 budget-denied   547-568 stores-in-cache   570 record_outcome
grep -n "predictive_branching" config/      system.yaml:1972 predictive_branching:   1973 enabled: false
grep -n "class PredictiveBranchingConfig|enabled: bool" src/probos/config_models/knowledge.py   439, 447: enabled: bool = False
Read finalize.py:3083-3153   3092-3094 off -> return False; 3138 the only SpeculationExecutor( in src
Read scripts/check_architecture_principles.py:155-194, 555-575, 1022-1039   srp-size rule and scope
grep -n "predictive_branching|SpeculationExecutor" docs/development/architecture-baseline.yaml scripts/   nothing
gh issue view 2143 --json body (section J, J10)    gh issue view 2143 --comments (7719038986, 7721096983)
```

## 11. Absence Verified (2026-12-15)

```
CLAIM: no production code calls dispatch or dispatch_anticipatory
RUN:   Grep "speculation_executor|dispatch_anticipatory|SpeculationRequest\(|\.dispatch\(\s*(SpeculationRequest|request)" src/ config/ tests/
FOUND: src: runtime.py:1428 (= None), finalize.py:3138 (assignment), executor.py:128 (def), executor.py:133 (inside dispatch_anticipatory);
       tests: test_ad633:518,538,564,637,646; test_ad1316_governed_effect_broker:1134,1447 (broker.dispatch, another class)
RUN:   Grep "\.dispatch\(" src/
FOUND: config.py:3451 (docstring), work_item_router.py:167, proactive.py:3926,4017, workforce.py:11426, recreation/service.py:267,
       recreation/turns.py:554 (each a dispatcher of task events), tools/executor.py:897 (broker), engine.py:12 (docstring), executor.py:133
HOLDS: yes; runtime.speculation_executor is never read in src, and SpeculationExecutor( is constructed only at finalize.py:3138

CLAIM: the policy seams have no implementation but the NoOp classes, and no src user
RUN:   Grep "IdleSpeculationPolicy|PreplayHook" src/
FOUND: predictive_branching/__init__.py:25-41 (re-exports), policy.py:6,9 (docstring), 22, 33 (Protocols), 43, 52 (NoOps), budget.py:75 and executor.py:26 (comments)
HOLDS: yes

CLAIM: predictive branching is off in every shipped config
RUN:   Grep "predictive_branching" config/;  Grep "enabled: bool" knowledge.py
FOUND: system.yaml:1972-1973 enabled: false only; knowledge.py:447 default False
HOLDS: yes for the repository; the vessel's own config under %LOCALAPPDATA% was not read (section 12, probe 4)

CLAIM: nothing applies the source="speculation" tag (the docstring claim is false)
RUN:   Grep "source\s*=\s*[\"']speculation|[\"']speculation[\"']" src/ tests/ config/
FOUND: executor.py:3 (the docstring) only
HOLDS: yes

CLAIM: SpeculationExecutor and the stand-in are exercised only by test_ad633
RUN:   Grep "SpeculationExecutor|SpeculationRequest|speculation_executor|dispatch_anticipatory" src/ tests/ config/
FOUND: tests: test_ad633_predictive_branching.py only (8, 35, 36, 472, 500, 511, 518, 533, 538, 559, 564, 580, 637, 646)
RUN:   Grep "PredictionDescriptor|predictive_branching|speculation_cache|_speculation_prefetch" tests/ (count)
FOUND: test_ad633 (15), test_ad1270e2f_knowledge_models:101 (config key name), fixtures/file_durations.json:525 (a duration hint)
HOLDS: yes

CLAIM: the only test stand-ins of execute taking a chain are test_ad633:482 and test_bf1016:158
RUN:   Grep "def execute\(\s*self,\s*chain" src/ tests/
FOUND: test_ad633_predictive_branching.py:482 (positional only: the defect), test_bf1016_one_decision_per_think.py:158 (keyword agent_id already)
RUN:   Grep -c "SubTaskExecutor\(" tests/
FOUND: 25 files (65 hits; test_ad633's 2 are _StubSubTaskExecutor); none constructs SpeculationExecutor
HOLDS: yes

CLAIM: every production caller of SubTaskExecutor.execute passes agent_id and agent_type
RUN:   Grep "(_sub_task_executor|sub_task_executor|_executor)\.execute\(" src/ -A3
FOUND: cognitive_agent.py:6007, 6074, 6363, 6625, 6839 (agent_id=self.id, agent_type=self.agent_type); executor.py:94 (the defect);
       renderer.py:419 and runtime.py:6265 are dag_executor.execute (another class)
HOLDS: yes

CLAIM: no test or script reads executor.py as text
RUN:   Grep "predictive_branching[/\\.]executor|speculative chain execute|AD-633b" tests/ scripts/ src/ config/
FOUND: src only (imports, docstrings, the log strings)
HOLDS: yes

CLAIM: the test file has 35 functions and no parametrization at the base
RUN:   Grep "def test_" tests/test_ad633_predictive_branching.py (35 hits: 8+7+6+4+4+3+2+1 by class);  Grep -c "parametrize" (0)
HOLDS: yes

CLAIM: BF-1071 is unused
RUN:   Glob prompts/bf-107*;  git log --all --oneline -i --grep=BF-1071
FOUND: nothing; nothing
HOLDS: yes
```

**Not verified:** no test was run (by instruction). The red-first count and every killer in section 7 are predictions from the code read. `check_architecture_principles.py --check` and `check_store_registry.py --check` could not be run here (the bridge refused the interpreter command); the spans in section 9 are from reading `executor.py` line numbers against the script's AST rule, not from an AST run. No change touches a store.

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: 3.12 and the worktree's own `src`. Failure means the run measures another tree.
2. Red-first: section 6's test edits on the base `src`, `pytest tests/test_ad633_predictive_branching.py -q -n 0`: 2 failed (NEW-1, EXT-1, both at `assert None is not None`), 34 passed. NEW-1 failing at any later line (`seen`, the event, the cache) means a premise of section 5 is wrong and the test does not prove J10: report it.
3. Head with only Section 1 applied (the base stand-in): `test_executor_dispatch_stores_in_cache` fails with `assert None is not None` after a caught `TypeError: ... unexpected keyword argument 'agent_id'`. This confirms the stand-in pinned the defect; if it passes, the stand-in did not and the consult's premise is wrong.
4. Optional, read-only: the vessel's config under `%LOCALAPPDATA%\ProbOS` for `predictive_branching`. `enabled: true` there would make the first inert reason false (the second, no caller of `dispatch`, still holds), and the PROGRESS line "The Captain sees" must then say so.
5. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: both clean. A `srp-size` finding on `SpeculationExecutor` would contradict section 9's 178 / 6.

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: this is ProbOS plumbing on its own executor signature, with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for the same reason. Internal precedent applied: the five `cognitive_agent.py` callers of `execute`, and BF-1062 slice 3b's round-2 review, which first ran `dispatch` on real objects and recorded J10.

**Blind spots:**
- Once a caller exists, a speculative chain takes a slot of the sub-task executor's global semaphore (4 by default, `sub_task.py:255-261`) shared with operational chains. As designed by AD-636, newly reachable; F3.
- `dispatch` passes no journal, so a speculative chain's LLM steps write no journal row or chain trace (`sub_task.py:706,736`); token spend is visible only to `SpeculationBudget`. F4.
- A speculative chain's completion event is indistinguishable from an operational one unless the caller sets `chain.source` (F1).
- A real chain's `SubTaskChainError` (missing handler, too many steps) or `SubTaskStepError` still returns `None` with a WARNING (D3); unchanged, now reachable.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 2 slice C: the speculation call passes the agent id (Refs #2143)` (this file).
2. `#2143: the speculation executor runs its chain as the descriptor's agent, tested through a real sub-task executor (Refs #2143)` (`src/probos/cognitive/predictive_branching/executor.py`, `tests/test_ad633_predictive_branching.py`).
3. `#2143: the tracker entries of wave 2 slice C (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1071 (2026-12-15), #2143 J10 -- the speculation executor passes the agent id to the sub-task executor.**
- **Cause.** `SpeculationExecutor.dispatch` called `SubTaskExecutor.execute(chain, context)` without `agent_id`, which `execute` takes as a required keyword-only argument, so every dispatch past the budget gate raised `TypeError` before a handler ran, logged a warning and returned `None`. The test stand-in took `(chain, context)` only, so the suite passed over it.
- **Change.** `dispatch` passes `agent_id` and `agent_type` from the request's descriptor, as the five chain callers in `cognitive_agent.py` pass the agent's own. The stand-in keeps the real signature and records each call, and a new test dispatches through a real `SubTaskExecutor`: the handler runs, the payload is cached, and the completion event the executor hands to its emitter names the agent. The module docstring no longer claims a `source="speculation"` tag that nothing applies. Contract `prompts/bf-1071-speculation-call-agent-id.md`.
- **The Captain sees.** Nothing: predictive branching is off (`config/system.yaml` sets `predictive_branching.enabled: false`, and the model default is false) and no production code calls `dispatch`. A future enablement that adds a caller gets speculative chains that run and are cached, instead of one warning per dispatch and no result.
- **Recorded, not done.** The `source="speculation"` tag; passing the predicted intent; the shared chain semaphore and the missing journal rows once a caller exists; the completion event that production wiring wraps a second time before a runtime listener sees it (an older defect of the shared executor, not of this change).
- Tests `tests/test_ad633_predictive_branching.py` (36; 36 collected): one new, one extended, the stand-in reshaped.
```

DECISIONS.md entry:
```
### BF-1071 -- a speculative chain runs as the agent its prediction names (2026-12-15, #2143 J10)
- **The rule.** `SpeculationExecutor.dispatch` passes `request.descriptor.agent_id` and `request.descriptor.agent_type` to `SubTaskExecutor.execute`. The budget and the cache were already keyed by the descriptor's agent; the chain's attribution now agrees with them.
- **Why.** `execute` requires `agent_id`; without it no speculative chain could run. The descriptor is the one record of whom the prediction is for, so no new parameter is needed.
- **Rejected.** A new identity argument on `dispatch` (a second source that could disagree with the descriptor the budget and cache use); a `source` argument on `execute` for the speculation tag (a change to a shared signature for a feature that is off; recorded as a follow-up); passing the predicted intent as `intent` (it would label journal rows and events with a guess).
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 2 slice C: the speculation call passes the agent id` (no `BF-` token). Body: `Refs #2143`, what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** The `source="speculation"` tag the module once promised: `execute` takes no source argument and `chain.source` is the caller's (`sub_task.py:137,445`). Either the future caller builds its chains with `source="speculation"`, or `dispatch` copies the chain with it (`dataclasses.replace`). Decide with the first caller.
- **F2 (P4).** Whether a speculative chain should carry `intent=descriptor.intent_type` (D2).
- **F3 (P4).** Speculative chains share the global chain semaphore with operational chains (AD-636); consider a separate cap when a caller lands.
- **F4 (P4).** No journal is passed, so speculative LLM steps are absent from the cognitive journal and chain traces.
- **F5 (P3, existing gap).** No production caller of `dispatch` exists (AD-633f/g seams are NoOps); J10 matters only once one does.
- **F6 (P3, older than this change, ordinary reach, latent; found by review round 1).** `SubTaskExecutor._emit_chain_event` (`cognitive/sub_task.py:819`) calls `self._emit_event_fn(EventType.SUB_TASK_CHAIN_COMPLETED, event.to_dict())`, and `to_dict()` is already the envelope `{"type", "data", "timestamp"}` (`events.py:552-560`); production wires `emit_event_fn=runtime.emit_event` (`startup/finalize.py:6327`), whose `_emit_event` (`runtime.py:1969-1990`) wraps its `data` argument in a second envelope, so a runtime listener sees `data.data.agent_id` where `data.agent_id` is declared. It is reached by every operational sub-task chain (`CognitiveAgent._execute_sub_task_chain`, `cognitive_agent.py:6363`), not only by speculation, and it is reproduced on the base. No reader of the nested fields was found (a search of `src/`, `ui/src/`, `config/` and `scripts/` for `sub_task_chain_completed|SubTaskChainCompleted|chain_completed` finds the type, the emitter and `event_persistence.py:410`, where the type sits in `GRANDFATHERED`, the members with no declared persistence class (`:119`, `:472`); it is not routed (`is_routed` is false), so `DurableEventRouter.offer` returns before it (`substrate/durable_events.py:219`) and the router writes no row for it); `tests/test_ad632a_sub_task_foundation.py:479-494` and this contract's new test pin the callback argument as the envelope. A repair (hand the typed event to the emitter, which `runtime.emit_event` accepts, or hand the fields) changes the shape that runtime listeners see and that pin, so it needs its own contract; search open and closed issues for an existing one before promoting it; promote it to its own issue when a consumer starts reading `agent_id`, `success` or `total_tokens` from the event, or when the type is declared durable (the rows it then writes would carry the shape it has by then). Decided by the Architect (the bridge, read-only, 2026-12-15 04:12Z, on a premise that review round 2 corrected: the consult took the type to be persisted): record it as a follow-up, change no code here, and limit the claims of this change to the event as the executor hands it to its emitter. The decision stands: the defect is older than this change, nothing reads the fields, and a repair changes a shared event shape for runtime listeners and a pinned test.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to `d0cd7e786c1b` as 7 edits in 2 files; every SEARCH occurs once (it applies to main `20005080a7e6` as well, with the same result).
- Red-first (the test edits on the base `src`): 2 failed, 34 passed of 36: the new test and the extended one, both at `assert None is not None`, because the missing `agent_id` raises a `TypeError` that `dispatch` catches (`SubTaskExecutor.execute() missing 1 required keyword-only argument: 'agent_id'` for the new test, `_StubSubTaskExecutor.execute() ...` for the extended one); all 36 pass at the head.
- The campaign: control 77 cases over the two killer files; M1 to M5 are all killed, and every named killer failed.
- The focused command (2 files) passes: 77 passed.
- Static checks on the stacked head (the bridge refused them during drafting): the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, as at the parent; no new pyflakes finding; the ledger is current.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: scoped claims and one follow-up; no design change)

1. **F1 (P3, ordinary reach, older than this change; decided by the Architect, comment on #2143).** The completion event reaches runtime listeners wrapped twice: the claims of this contract are limited to what the new test proves, the event as the executor hands it to its emitter callback (section 1, section 5 "Proves" and "Does not prove", the new test's docstring and the PROGRESS entry), and the defect is recorded as follow-up F6 with its evidence. No production code changes: a repair changes the shape that runtime listeners see and a pinned test, so it needs its own contract.
2. **Verification limit.** The reviewer ran no pytest because another lane's gate was running; the red-first count, the mutants and the focused command above are the author's measurements.

**Unchanged:** section 6's `src` block, every other test change, the mutation table, the acceptance criteria and the numbers of Revision 1.

## Revision 3 (2026-12-15, by the orchestrator, after review round 2: one storage claim corrected; no design change)

1. **R2-F1 (P3, ordinary reach, found by the reviewer by execution; a fault of Revision 2's text, not of the code).** F6 and Revision 2 called the type persisted and said stored rows hold the nested shape. `event_persistence.py:410` is the type's entry in `GRANDFATHERED` (`:119`), the members with no declared persistence class (`:472`: `persistence_of` gives `None`); `is_routed` is false for it, so `DurableEventRouter.offer` returns before it (`substrate/durable_events.py:219`, the routes being the routed values, `:59`) and the router writes no row for it. The reviewer's offline replay (the real executor, the runtime's emitter methods, the default router with a recording sink) offered and wrote nothing for the type, and one row for a durable type used as the control. F6 now says so and drops the migration requirement it had built on stored rows. The Architect's decision stands (record F6 as a follow-up, change no code, limit the claims): the defect is older than this change, nothing reads the fields, and a repair changes the shape runtime listeners see and a pinned test. The consult took the type to be persisted; this is recorded in F6 and on #2143.
2. **Verification limit.** The round 2 reviewer, like the round 1 reviewer, ran no pytest because another lane's gate was running; the red-first count, the mutants and the focused command stay the author's measurements.

**Unchanged:** section 6's `src` block, every test change, the mutation table, the acceptance criteria, the numbers of Revision 1 and, in Revision 2, everything except the stored rows.
