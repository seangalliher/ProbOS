# BF-1016 S2 (#1907 slice 2 of 2): compose reads the normalised decision

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 -- read-only consult (bf1016d), saved by the orchestrator
**Status:** Ready to build. **Base:** `64e41230` (S1 built, branch `feat/bf-1016-one-decision-20261206`); S2 is built stacked on it and batched with S1 (one PR, one gate).
**Number:** BF-1016 (#1907). No new number is allocated.
**Dependencies:** BF-1016 S1 (seeds), AD-643a (#283), AD-651a, AD-653, BF-934 S1 to S3. None is changed in contract.
**Estimated tests:** 8 test functions (32 cases) in the new `tests/test_bf1016_s2_compose_reads_the_decision.py`. Existing tests are not edited.

---

## 1. Problem

The routing normalises the triage's `intended_actions`; compose tests the raw value.

- `_extract_intended_actions` (`cognitive_agent.py:6042-6063`) reads the latest successful ANALYZE. It accepts a list or a comma-separated string, strips and lowercases each item and drops empty ones. The routing records the result (`:6570-6572`, `record_declared` `:6610-6614`).
- compose reads `analysis.get("intended_actions", [])` and tests it with `isinstance(intended, list) and "<tag>" in intended`. The reads: Ward Room speak_freely `compose.py:147-149`, proactive proposal billet `:292-294`, proactive speak_freely `:312`. The silent check is `:52-56` (an exact list, or a stripped lowercased string).
- So a triage answering `"Ward_Room_Post, Proposal"` or `["Ward_Room_Post", "Proposal"]` is declared as `ward_room_post, proposal` and runs phase 2a (`:6656`). Compose then gives no proposal billet, and the settlement records `proposal` as `no_block_executed` (`action_accounting.py:92`). `"Speak_Freely"` gets no register shift.

## 2. Solution

1. `sub_task.py` gains two public functions after `SubTaskResult`:
   - `normalise_intended_actions(raw)`: AD-643a's rule for one value, moved unchanged.
   - `decided_actions(results)`: the latest successful ANALYZE's value, normalised.
2. `CognitiveAgent._extract_intended_actions` returns `decided_actions(chain_results)`.
3. compose's four reads use them. The proposal and speak_freely checks read `decided_actions(prior_results)`; the silent check reads `normalise_intended_actions(r.get("intended_actions"))`.

Heavier designs rejected:
- *compose reads `context["_intended_actions"]` first.* The no-decision fallback sets the key to `[]` (`cognitive_agent.py:6572`, `:6578`), then runs the full chain (`:6585`), whose own ANALYZE decides; a key read would hide that decision. R2 pins it.
- *The rule in `action_accounting`.* compose would depend on the ledger module. `intended_tags` (`action_accounting.py:60-67`) dedupes, keeps registry tags and does not split commas. Merging the two rules would change the ledger.
- *A new module.* One more file for two functions.

## 3. Decisions

- **(a) Source.** compose reads its `prior_results`. On phase 2a the latest ANALYZE there is the triage's: seeds come first (S1), and `execute_steps` excludes ANALYZE (`cognitive_agent.py:6542`). So compose's list equals `observation["_intended_actions"]` by construction. A stale key cannot reach compose because compose does not read the key.
- **(b) Paths.** Chain-eligible intents are `ward_room_notification` and `proactive_think` (`cognitive_agent.py:400-403`), both routed (`:3963`). External chains (`:3936`) run after `decide()` pops the key (`:3841`); compose reads that chain's ANALYZE. The fallback full chain is the same.
- **(c) Home.** `probos.cognitive.sub_task`, which compose (`compose.py:20-25`) and the agent (`cognitive_agent.py:58`) import already. There is no new import edge, and a module-level function has no srp-size row.
- **(d) The silent check is in scope.** A list `["Silent"]` or `"silent,"` now short-circuits compose, as the routing's own silent check does (`cognitive_agent.py:6593`). The social-obligation guard before it (`compose.py:42`) is unchanged. The phase-2a path does not reach it with silence, because the routing returns first.
- **(e) evaluate.py is out of scope.** Its `_get_analysis_result` (`evaluate.py:52-57`) feeds `composition_brief` (`:72-73`); `intended` does not occur in the file.
- **(f) `compose._get_analysis_result` stays.** `_build_user_prompt` uses it for the brief (`compose.py:421-423`).
- **(g)** The `isinstance(intended, list)` guards go: `decided_actions` returns a list.

---

## Section 1: `src/probos/cognitive/sub_task.py`

Block 1.1 (approx. `:101-105`)

SEARCH:
```
    cached: bool = False                # BF-901: a client cache replay (the step row records it; spend excludes it)


@dataclass
class SubTaskChain:
```
REPLACE:
```
    cached: bool = False                # BF-901: a client cache replay (the step row records it; spend excludes it)


def normalise_intended_actions(raw: object) -> list[str]:
    """AD-643a's reading of one ANALYZE ``intended_actions`` value (moved here by BF-1016, #1907).

    A list gives its items; a string gives its comma-separated parts. Each is stripped and
    lowercased, and an empty one is left out. Another type gives ``[]``.
    """
    if isinstance(raw, list):
        return [str(a).strip().lower() for a in raw if str(a).strip()]
    if isinstance(raw, str):
        return [a.strip().lower() for a in raw.split(",") if a.strip()]
    return []


def decided_actions(results: Sequence[SubTaskResult]) -> list[str]:
    """The normalised decision of the latest successful ANALYZE with a non-empty result, or ``[]``.

    BF-1016 (#1907): AD-643a's routing records this list and COMPOSE's billets and silent check
    read it, so both read one decision by one rule. A failed ANALYZE, or one whose result is
    empty, is skipped and an earlier one decides; the deciding ANALYZE without
    ``intended_actions`` gives ``[]``, and no ANALYZE before it is consulted.
    """
    for step in reversed(results):
        if step.sub_task_type == SubTaskType.ANALYZE and step.success and step.result:
            return normalise_intended_actions(step.result.get("intended_actions"))
    return []


@dataclass
class SubTaskChain:
```
`Sequence` is imported at `:18`; `SubTaskType` is defined at `:60`.

## Section 2: `src/probos/cognitive/cognitive_agent.py`

Block 2.1 (`:58`)

SEARCH:
```
from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY, SubTaskResult  # BF-688; SubTaskResult: BF-1016
```
REPLACE:
```
from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY, SubTaskResult, decided_actions  # BF-688; the others: BF-1016
```

Block 2.2 (approx. `:6041-6063`)

SEARCH:
```
    @staticmethod
    def _extract_intended_actions(chain_results: list) -> list[str]:
        """AD-643a: Extract intended_actions from ANALYZE step results.

        Returns normalized list of action tags, or empty list if not found.
        Handles: list, comma-separated string, single string.
        """
        from probos.cognitive.sub_task import SubTaskType
        for r in reversed(chain_results):
            if r.sub_task_type == SubTaskType.ANALYZE and r.success and r.result:
                raw = r.result.get("intended_actions")
                if raw is None:
                    return []
                if isinstance(raw, list):
                    return [str(a).strip().lower() for a in raw if str(a).strip()]
                if isinstance(raw, str):
                    # Handle comma-separated or single value
                    if "," in raw:
                        return [a.strip().lower() for a in raw.split(",") if a.strip()]
                    stripped = raw.strip().lower()
                    return [stripped] if stripped else []
                return []
        return []
```
REPLACE:
```
    @staticmethod
    def _extract_intended_actions(chain_results: list) -> list[str]:
        """AD-643a: Extract intended_actions from ANALYZE step results.

        Returns normalized list of action tags, or empty list if not found.
        Handles: list, comma-separated string, single string.
        BF-1016 (#1907): the rule is ``sub_task.decided_actions``, which COMPOSE reads too.
        """
        return decided_actions(chain_results)
```

## Section 3: `src/probos/cognitive/sub_tasks/compose.py`

Apply in order. Each SEARCH below starts after a comment line that holds a non-ASCII dash; leave those comment lines as they are.

Block 3.1 (`:20-25`)

SEARCH:
```
from probos.cognitive.sub_task import (
    SubTaskResult,
    SubTaskSpec,
    SubTaskType,
    resolve_chain_priority,
)
```
REPLACE:
```
from probos.cognitive.sub_task import (
    SubTaskResult,
    SubTaskSpec,
    SubTaskType,
    decided_actions,
    normalise_intended_actions,
    resolve_chain_priority,
)
```

Block 3.2 (approx. `:51-56`)

SEARCH:
```
            # AD-643a: Also check intended_actions
            actions = r.get("intended_actions")
            if isinstance(actions, list) and actions == ["silent"]:
                return True
            if isinstance(actions, str) and actions.strip().lower() == "silent":
                return True
```
REPLACE:
```
            # AD-643a: Also check intended_actions, read by the routing's rule (BF-1016)
            if normalise_intended_actions(r.get("intended_actions")) == ["silent"]:
                return True
```

Block 3.3 (approx. `:147-149`, the Ward Room builder)

SEARCH:
```
    analysis = _get_analysis_result(prior_results)
    intended = analysis.get("intended_actions", [])
    if isinstance(intended, list) and "speak_freely" in intended:
```
REPLACE:
```
    if "speak_freely" in decided_actions(prior_results):  # BF-1016: the list the routing records
```

Block 3.4 (approx. `:292-294`, the proactive builder)

SEARCH:
```
    analysis = _get_analysis_result(prior_results)
    intended = analysis.get("intended_actions", [])
    if isinstance(intended, list) and "proposal" in intended:
```
REPLACE:
```
    intended = decided_actions(prior_results)  # BF-1016: the list the routing records
    if "proposal" in intended:
```

Block 3.5 (approx. `:312`)

SEARCH:
```
    if isinstance(intended, list) and "speak_freely" in intended:
        _trust = context.get("_trust_score", 0.5)
        _emit = context.get("_emit_event_fn")
        _agent_id = context.get("_agent_id", "")
        _comm_context = context.get("_communication_context", "department_discussion")
```
REPLACE:
```
    if "speak_freely" in intended:
        _trust = context.get("_trust_score", 0.5)
        _emit = context.get("_emit_event_fn")
        _agent_id = context.get("_agent_id", "")
        _comm_context = context.get("_communication_context", "department_discussion")
```

After Section 3, `analysis` is unused in both builders (their remaining lines `:150-194` and `:295-369` do not read it). `_get_analysis_result` is still used at `:421`.

## Section 4: Tests

### 4.1 New file `tests/test_bf1016_s2_compose_reads_the_decision.py`

Async tests need no marker (`asyncio_mode = "auto"`). The new functions are imported inside the tests that use them, so the module imports on S1's tree (B1).

```python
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
```

| # | Test | Crosses |
|---|---|---|
| N1 | `TestOneRule::test_the_rule_gives_the_extractors_results` (13) | the extractor and the moved rule give the table's values |
| N2 | `TestOneRule::test_the_latest_successful_analyze_decides` (5) | which result decides |
| C1 | `TestComposeSilence::test_a_silence_the_routing_reads_short_circuits_compose` (2) | compose's silent read |
| C2 | `TestComposeSilence::test_control_these_answers_read_as_before` (3) | control |
| P1 | `TestComposeBillets::test_the_proposal_billet_follows_the_normalised_decision` (2) | `compose.py:292-294` |
| F1 | `TestComposeBillets::test_speak_freely_follows_the_normalised_decision` (4) | `compose.py:147-149` and `:312`, the event and the text |
| R1 | `TestRoutedThink::test_a_proposal_the_triage_names_as_a_string_or_in_capitals_is_filed_and_settled` (2) | think cycle: triage, declared row, phase 2a, real ComposeHandler, extraction, ledger |
| R2 | `TestRoutedThink::test_control_after_a_triage_without_a_decision_compose_reads_the_full_chains_analyze` (1) | the fallback full chain (`cognitive_agent.py:6578-6585`) |

If R1 or R2 errors inside `ComposeHandler` for a cause other than its assertions, stop and report. Do not swap in a compose double without the Architect.

**B1, on S1's tree `64e41230` (the new test file applied; Sections 1 to 3 not applied):**

| Test | On S1's tree |
|---|---|
| N1 (13), N2 (5) | the extractor assertion passes, then ImportError at the local import |
| C1 `list-capital`, `string-trailing-comma` | AssertionError (`False is True`) |
| C2 (3) | pass (controls) |
| P1 `string`, `list` | AssertionError at `BILLET in system` |
| F1 (4) | AssertionError at `"SPEAK FREELY" in system` |
| R1 `string`, `list` | AssertionError at `_billets(model) == 1` (0) |
| R2 | passes (control) |

**Mutation table.** The Builder runs it once, on the final tree, as the campaign of record. Record the base sha and the sha256 of `sub_task.py`, `compose.py` and `cognitive_agent.py`; a later change to a file means rerunning the mutants that touch it. Each "from" text occurs once in its file on the candidate tree, by construction of the blocks.

| M | File | Mutant (candidate text -> mutant) | Killed by |
|---|---|---|---|
| M1 | sub_task.py | `return [str(a).strip().lower() for a in raw if str(a).strip()]` -> `return [str(a).strip() for a in raw if str(a).strip()]` | N1, P1 `list`, F1 `*-list`, R1 `list` |
| M2 | sub_task.py | `return [a.strip().lower() for a in raw.split(",") if a.strip()]` -> `return [raw.strip().lower()] if raw.strip() else []` | N1, C1 `string-trailing-comma`, P1 `string`, R1 `string` |
| M3 | sub_task.py | `and step.success and step.result:` -> `and step.result:` | N2 `failed-and-compose-skipped` |
| M4 | sub_task.py | `for step in reversed(results):` -> `for step in results:` | N2 `latest-without-field`, `latest-wins` |
| M5 | compose.py | `if "speak_freely" in decided_actions(prior_results):` -> `if "speak_freely" in _get_analysis_result(prior_results).get("intended_actions", []):` | F1 `ward_room-*` |
| M6 | compose.py | `intended = decided_actions(prior_results)` -> `intended = _get_analysis_result(prior_results).get("intended_actions", [])` | P1, F1 `proactive-*`, R1 |
| M7 | compose.py | `if "speak_freely" in intended:` -> `if "speak_freely" in _get_analysis_result(prior_results).get("intended_actions", []):` | F1 `proactive-*` |
| M8 | compose.py | `if normalise_intended_actions(r.get("intended_actions")) == ["silent"]:` -> `if r.get("intended_actions") == ["silent"]:` | C1, C2 `string-padded` |
| M9 | compose.py | `intended = decided_actions(prior_results)` -> `intended = context["_intended_actions"] if isinstance(context.get("_intended_actions"), list) else decided_actions(prior_results)` | R2 |
| M10 | cognitive_agent.py | `return decided_actions(chain_results)` -> `return []` | N1, N2, R1 |

### 4.2 Census, by search (re-run by the orchestrator)

```
rg -n '\.get\("intended_actions"|\["intended_actions"\]' src/probos
rg -n "intended" src/probos/cognitive/sub_tasks/evaluate.py
rg -n "_extract_intended_actions|_should_short_circuit|_get_analysis_result" src tests
rg -n 'Speak_Freely|"Proposal"|\["Silent|intended_actions"?\s*[=:]\s*"' tests
rg -n "getsource\([^)]*(compose|_build_proactive|_build_ward_room|_should_short|_extract_intended)" tests
rg -n "decided_actions|normalise_intended_actions" src tests
```
The Architect's reading at `64e41230`: the source reads are `compose.py:52`, `:148`, `:293` and `cognitive_agent.py:6051`, plus the ledger's `action_accounting.py:137` and the write at `cognitive_agent.py:324`. evaluate.py holds zero `intended` matches. The string-valued test inputs are `test_ad643a_intent_routing.py:271`, `:276`, `:481` (lowercase; unchanged results) and `test_bf934_s3_intended_actions_ledger.py:248`, `:254` (the ledger, untouched). The source scans are `test_bf213_proactive_action_vocabulary.py:125`, `:134`; they assert `"BF-213" not in source`, and the new text holds "BF-1016" only.

### 4.3 Builder milestones (PowerShell, from the worktree root)

Each milestone starts with:
```
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
d:/ProbOS/.venv/Scripts/python.exe -c "import probos.cognitive.sub_task, probos.cognitive.sub_tasks.compose, probos.cognitive.cognitive_agent"
```
- **M1 (rule and reads).** Sections 1 to 3 and 4.1.
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1016_s2_compose_reads_the_decision.py tests/test_bf1016_one_decision_per_think.py tests/test_ad643a_intent_routing.py tests/test_ad632d_compose_handler.py tests/test_ad651a_compose_billet.py tests/test_ad653_dynamic_register.py tests/test_ad645_composition_briefs.py tests/test_bf186_compose_standing_orders.py tests/test_bf187_bf188_dm_captain_delivery.py tests/test_bf213_proactive_action_vocabulary.py tests/test_bf934_s1_decision_routing.py tests/test_bf934_s2_secondary_gates.py tests/test_bf934_s3_intended_actions_ledger.py tests/test_bf976_withdrawal_ledger.py tests/test_ad632a_sub_task_foundation.py tests/test_ad632g_cognitive_jit_integration.py tests/test_ad1347_s4_chain_lookup.py tests/test_ad696_agentic_oracle_retrieval.py tests/test_ad1270_boot_camp_repair_a1.py tests/test_trigger_learning.py tests/test_bf688_chain_priority_inheritance.py tests/test_ad1324_srp_layout.py tests/test_layer_boundaries.py -q -n 0 -p no:randomly
```
- **M2 (trackers).** Section 5, then `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (not `--online`), then `git diff --stat`.

Builder rules:
- Print no environment variable other than PYTHONPATH.
- Run no broad gate, and run nothing while another lane's broad gate holds the host.
- Do not commit. Stage by explicit path.

## Section 5: Trackers

- **PROGRESS.md**: a new head above line 3 (S1's head). Its first 120 characters do not contain shipped, closed, landed or staged.
  ```
  **BF-1016 S2 (<date>), #1907 -- open, slice 2 of 2: compose reads the decision the routing records, by the routing's rule.**
  - **The change.** sub_task.py gains normalise_intended_actions and decided_actions (AD-643a's rule, moved from CognitiveAgent._extract_intended_actions, which now calls it). COMPOSE's proposal billet, both speak_freely register sites and its silent check read them, so "Proposal", "Speak_Freely" or a comma string gets the billet the declared row implies.
  - **Unchanged.** _extract_intended_actions's result for each input it accepts, the declared row, decision_billet, the settlement, evaluate.py.
  - **Tests.** `tests/test_bf1016_s2_compose_reads_the_decision.py`: a routed think whose triage answers "Ward_Room_Post, Proposal" (or the list in capitals) files the proposal and the ledger's dropped rows stay empty; the rule's table; compose's speak_freely and silent reads; the fallback full chain's compose reads its own ANALYZE.
  - **Next.** After a restart on the merged main: the recount named in S1's entry. Contract `prompts/bf-1016-s2-compose-reads-the-decision.md`.
  ```
- **DECISIONS.md**: above `### #1907 S1` (line 13):
  ```
  ### #1907 S2 -- BF-1016: compose reads the normalised decision (<date>, #1907)

  - *Scope.* `cognitive/sub_task.py` (normalise_intended_actions, decided_actions), `cognitive/cognitive_agent.py` (_extract_intended_actions calls decided_actions) and `cognitive/sub_tasks/compose.py` (four reads). Contract `prompts/bf-1016-s2-compose-reads-the-decision.md`.
  - *compose reads its prior results, not the observation key.* On phase 2a the latest ANALYZE there is the triage's (S1's seeds; execute_steps exclude ANALYZE), so compose's list equals observation["_intended_actions"] by construction. The key was rejected as compose's source: the no-decision fallback sets it to [] and then runs a full chain whose own ANALYZE decides.
  - *The rule lives in sub_task.py,* beside SubTaskResult, which compose and the agent import already. action_accounting.intended_tags is the ledger's filter (dedupe, registry tags, comma strings unsplit) and is unchanged.
  - *The silent check reads by the rule too,* so ["Silent"] or "silent," short-circuits compose on an external or fallback chain, as the routing's own silent check does.
  - *Not changed.* evaluate.py (it reads composition_brief), the ledger, decision_billet, the routing.
  ```
- **roadmap.md:** no row.
- **Ledger pair:** `scripts/gen_ad_ledger.py` (not `--online`). Expected: `ad-ledger-snapshot.json` changes its `git` header; no row changes state.
- **Commit subject** (the orchestrator commits): `#1907 S2: compose reads the normalised decision`. The batched PR says `Refs #1907`.

## Section 6: round 1 repair (2026-12-06)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06

Review round 1 (NOT READY) found two things.

1. **The silent check read every ANALYZE by the rule.** `_should_short_circuit` tested each successful non-empty ANALYZE, so an earlier ANALYZE's `["Silent"]` or `"silent,"` outranked a later decision. The routing reads only the decision of record (`cognitive_agent.py:6556`, `:6579`). Repair: compose tests the intended-actions silence once, as `decided_actions(prior_results) == ["silent"]`, after the social-obligation guard. `contribution_assessment` and `should_respond` are still read per ANALYZE. This block supersedes Section 3's silent-check REPLACE and Decision (d)'s wording. The import of `normalise_intended_actions` in compose.py goes, because it is unused.
   - Behaviour change, recorded: in a chain with two or more ANALYZE steps, an earlier exact `["silent"]` or `"silent"` no longer outranks a later successful non-empty ANALYZE that decides otherwise. src builds no such chain. Phase 2a holds the triage's ANALYZE only, and the fallback full chain starts fresh (`cognitive_agent.py:6570-6571`).
   - Known limit, out of scope: an earlier ANALYZE's `contribution_assessment == "SILENT"` or `should_respond is False` still outranks a later decision. Neither the issue nor this slice touches them, and src cannot reach the case.
2. **`decided_actions`'s docstring** now says "the latest successful ANALYZE with a non-empty result", in src and in Section 1's block.

New cases in `TestComposeSilence`: S1 `test_a_later_decision_outranks_an_earlier_silence` (8), S2 `test_control_the_decision_of_record_is_silent` (3), S3 `test_control_a_social_obligation_still_outranks_the_silence` (3). B1 on `4b54ab10`: S1 fails (8, `True is False`); S2 and S3 pass (controls).

Mutants: M8 is retired, because its anchor is gone. Added:

| M | File | Mutant | Killed by |
|---|---|---|---|
| M11 | compose.py | `            if r.get("should_respond") is False:` -> `            if r.get("should_respond") is False or r.get("intended_actions") == ["silent"]:` | S1 `latest-acts-list`, `latest-without-field-list` |
| M12 | compose.py | `    if decided_actions(prior_results) == ["silent"]:` -> `    if decided_actions(prior_results[:1]) == ["silent"]:` | S1 (8), S2 `latest-silence` |
| M13 | compose.py | same anchor -> `    if "silent" in decided_actions(prior_results):` | C2 `list-with-action`, `string-with-action` |
| M14 | compose.py | same anchor -> `    if False:` | C1 (2), S2 (3) |

compose.py and sub_task.py changed after the campaign of record, so M1 to M7, M9 and M11 to M14 are rerun. Acceptance criterion 4 reads "M1 to M7 and M9 to M14". Section 5's DECISIONS line on the silent check reads as amended in DECISIONS.md.

## What This Does NOT Change

- The ANALYZE handler's output (`analyze.py`), evaluate.py, reflect.py, query.py.
- `_extract_intended_actions`'s result for each input it accepts (N1, N2 and `tests/test_ad643a_intent_routing.py:257-304`).
- `record_declared`, `intended_tags`, `settle_intended_actions`, `decision_billet` (`cognitive_agent.py:11683`), the routing, skill loading, S1's seeds.
- compose's DM builder, `_build_user_prompt`, `_get_analysis_result` and the social-obligation guard (`compose.py:42`).

## Acceptance Criteria

1. A routed think whose triage answers `"Ward_Room_Post, Proposal"` or `["Ward_Room_Post", "Proposal"]` declares ward_room_post and proposal. Compose carries the proposal billet, the proposal is filed and the dropped rows stay empty (R1).
2. `"Speak_Freely"` or `["Speak_Freely"]` at trust 0.8 gets the register text and one REGISTER_SHIFT_GRANTED (auto) in the Ward Room and proactive builders (F1).
3. The moved rule gives the extractor's results (N1, N2). The fallback full chain's compose reads its own ANALYZE (R2).
4. B1 holds, M1 to M10 are killed, and the 4.3 commands pass.
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## Verified Against Codebase (2026-12-06, `64e41230`)

```
src/probos/cognitive/sub_tasks/compose.py
  20-25: from probos.cognitive.sub_task import ( SubTaskResult, SubTaskSpec, SubTaskType, resolve_chain_priority, )
  39: def _should_short_circuit(prior_results, context=None) -> bool:
  42: if context and (context.get("_from_captain") or context.get("_was_mentioned") or context.get("_is_dm")):
  51-56: actions = r.get("intended_actions") / list == ["silent"] / str .strip().lower() == "silent"
  60-65: def _get_analysis_result(prior_results) -> dict:  (latest successful ANALYZE)
  147-149: analysis = _get_analysis_result(...) / intended = analysis.get("intended_actions", []) / if isinstance(intended, list) and "speak_freely" in intended:
  292-294: same two lines / if isinstance(intended, list) and "proposal" in intended:
  296: "\n\n**You decided to file an improvement proposal.** Use this exact format "
  312-316: if isinstance(intended, list) and "speak_freely" in intended: / _trust / _emit / _agent_id / _comm_context
  421-423: analysis = _get_analysis_result(prior_results) / brief = analysis.get("composition_brief")
  606-610: _COMPOSITION_MODES: ward_room_response, dm_response, proactive_observation
  651: if _should_short_circuit(prior_results, context):
src/probos/cognitive/sub_tasks/evaluate.py
  52-57: def _get_analysis_result(...)  /  72-73: brief = analysis.get("composition_brief")
src/probos/cognitive/sub_task.py
  18: from collections.abc import Sequence
  60: class SubTaskType(str, Enum):
  87-101: class SubTaskResult ... cached: bool = False  # BF-901: a client cache replay ...
  105: class SubTaskChain:
src/probos/cognitive/cognitive_agent.py
  58: from probos.cognitive.sub_task import CHAIN_PRIORITY_KEY, SubTaskResult  # BF-688; SubTaskResult: BF-1016
  320-324: intended = observation.get("_intended_actions") ... metadata["intended_actions"] = intended_tags(intended)
  400-403: _CHAIN_ELIGIBLE_INTENTS = {"ward_room_notification", "proactive_think"}
  3841: observation.pop("_intended_actions", None)  (decide)
  3936: external chain -> _execute_sub_task_chain(chain, observation)
  3963: chain_result = await self._execute_chain_with_intent_routing(observation)
  6041-6063: @staticmethod _extract_intended_actions (body quoted in Block 2.2)
  6101-6106, 6137-6142: thread_analysis -> ward_room_response; situation_review -> proactive_observation
  6415: observation.pop("_intended_actions", None)  (routing)
  6541-6542: triage_steps / execute_steps split by QUERY, ANALYZE
  6570-6572: intended_actions = self._extract_intended_actions(triage_results); observation["_intended_actions"] = intended_actions
  6578-6585: no-decision fallback -> self._execute_sub_task_chain(full_chain, observation)
  6593: if intended_actions == ["silent"]:
  6610-6614: await record_declared(..., intended=intended_actions, ...)
  6656-6667: phase 2a, execute_chain with seed_results=triage_results
src/probos/cognitive/action_accounting.py
  56-57: def _normalised(...) dict.fromkeys(str(tag).strip().lower() ...)
  60-67: def intended_tags(...) registry tags only
  92: "no_block_executed"
tests/bf934_world.py
  180-195: async def crew(w, intended, answer, *, analysis=None) -> (Crew, Model)
  212: def observation()  /  220: async def think(...)  /  225: async def threads(...)
tests/test_bf1016_one_decision_per_think.py:244-262 (S1's A1, the R1 template)
tests/test_ad653_dynamic_register.py:72-137 (builder calls with minimal ctx)
```

## Absence Verified (2026-12-06)

```
CLAIM: the ANALYZE intended_actions reads in src are the extractor and compose's three
RUN:   rg -n '\.get\("intended_actions"|\["intended_actions"\]' src/probos
FOUND: action_accounting.py:137 (metadata), cognitive_agent.py:324 (write), :6051, compose.py:52, :148, :293
HOLDS: yes (compose.py:312 reuses :293's variable)

CLAIM: evaluate.py reads no intended_actions
RUN:   rg -n "intended" src/probos/cognitive/sub_tasks/   (evaluate.py lines)
FOUND: zero lines in evaluate.py
HOLDS: yes

CLAIM: the new names are free
RUN:   rg -n "decided_actions|normalise_intended_actions|normalised_intended_actions" --glob "*.py"
FOUND: zero
HOLDS: yes

CLAIM: existing tests do not pin compose's raw-only reading
RUN:   rg -n 'Speak_Freely|"Proposal"|\["Silent|\["SILENT"\]|intended_actions"?\s*[=:]\s*"' tests
FOUND: test_ad643a_intent_routing.py:271, :276, :481 (lowercase); test_bf934_s3_intended_actions_ledger.py:248, :254 (ledger)
HOLDS: yes

CLAIM: source scans of compose's builders do not read the changed lines
RUN:   rg -n "getsource\([^)]*(compose|_build_proactive|_build_ward_room|_should_short|_extract_intended)" tests
FOUND: test_bf213_proactive_action_vocabulary.py:125, :134 (assert "BF-213" not in source)
HOLDS: yes

CLAIM: callers of _extract_intended_actions
RUN:   rg -n "_extract_intended_actions" src tests
FOUND: cognitive_agent.py:6042, :6570; action_billets.py:74 (docstring, still true); test_ad643a_intent_routing.py:258-318
HOLDS: yes
```

## Prior Art and Blind Spots

- External prior art: not searched. This is internal plumbing: one rule moved so that two readers share it.
- Internal: BF-934 S1's G1 (compose read the second ANALYZE); AD-651a (proposal billet); AD-653 (speak_freely); S1 of this issue.
- Blind spots, decided:
  - duplicates stay (as in the extractor), and membership tests are unaffected;
  - unregistered tags reach compose unfiltered, and compose tests membership only;
  - the external and fallback chains gain the rule in compose's silent check (Decision (d));
  - the DM builder reads no decision.
