# BF-1158: the journal rows of a chain's steps carry the cycle's correlation id

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2305.
**Dependencies:** none. **Base:** main `26bfcafee`, read at `G:\tmp\arch-oracle-1532`; main is now `e22afdef`, which differs from it by UI files, trackers and one contract. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1158, claimed on #2173 by the orchestrator. Nothing in the base tree names it.
**Kind:** one source file, one new test file. **Size:** 3 edit blocks in `src/probos/cognitive/sub_task.py`, 2 tracker blocks, 1 new file of 3 test functions (5 cases).

Design: holds: the chain executor's `context` is the observation `perceive` built, which already holds the id (`cognitive_agent.py:3269`, `:3311`), so both writes can read it with no signature change; the four single-call writers read the same key.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

A sub-task chain writes one journal row for each step that is not a QUERY (`sub_task.py:709`), and one more for an attempt that timed out and is tried again (`:637`). Neither call passes `correlation_id`, and `CognitiveJournal.record` defaults it to `""` (`journal.py:553`).

The attention budget's token share files a row under the cause of the cycle whose id the row carries, and a blank id under `unbound` (`journal.py:1220-1228`). So a chain's spend is never filed under its cause.

**Measured** by the orchestrator on a copy of the vessel's journal (`probe_corr_1193.py`, 4,232 rows): 4,180 rows with a chain-step `dag_node_id`, all with a blank id; 52 other rows, all with an id.

## 2. Decisions

### 2.1 Where the id lives, and how it reaches the two writes

| Step | Where |
|---|---|
| A cycle issues its id and binds it | `_run_cycle_bound_lifecycle`, `cognitive_agent.py:7987-7991` |
| The same variable is written as `cycle_causes.cycle_id` | `:7997-8006` |
| `perceive` takes the bound id and puts it in the observation as `correlation_id` | `:3260`, `:3269`, `:3311` |
| `decide` hands that observation to the chain | `:4139`, `:4166` |
| Each executor call in `cognitive_agent.py` passes the observation as `context` | `:6179`, `:6248`, `:6544`, `:6833`, `:7047` |
| The executor hands `context` unchanged to `_execute_single_step`, which makes both writes | `sub_task.py:354`, `:416`, `:480`, `:501` |

So the id at the write is the id `cycle_causes` holds. The write reads it: `context.get("correlation_id") or ""`.

| # | Option | |
|---|---|---|
| 1 | Read it from `context` at the two writes | **chosen**: the chain trace beside them reads six keys of the same dict (`:767-772`), and the single-call rows read this very key (`cognitive_agent.py:4074`, `:4114`, `:4784`, `:4992`) |
| 2 | A `correlation_id` parameter of `execute` | four signatures and five callers change to carry a value that is already there. An injected executor without the parameter would raise; `test_bf1016_one_decision_per_think.py:145` keeps such an executor working |
| 3 | `current_cycle_id()` at the write | equal inside a bound cycle, but blank when `perceive` ran outside one, although the observation has an id; and a second source beside the one the single-call rows use |

**Read `context`, not `step_context`.** The second holds only the keys a step declares (`:613-617`), so a step with `context_keys` would lose the id.

**No signature changes.** The callers, all of them:

| Caller | Passes | Its journal rows |
|---|---|---|
| `_execute_chain_with_intent_routing` (`cognitive_agent.py:6833`), triage | the observation | ANALYZE |
| `_execute_sub_task_chain` (`:6544`), phase 2, the full chain, an external chain | the observation | every step but QUERY |
| `_re_reflect_with_feedback` (`:7047`) | the observation | REFLECT |
| `_maybe_dispatch_oracle_lookup` (`:6179`), `_maybe_dispatch_ward_room_lookup` (`:6248`) | the observation | none: QUERY only |
| `SpeculationExecutor.dispatch` (`predictive_branching/executor.py:100`) | its own context or `{}`, and no journal | none |
| `_execute_steps` (`sub_task.py:479`, `:500`), the only callers of `_execute_single_step` in `src/` | `context` | as above |

**With no id** (the key is absent, or None) the row is written with a blank, as today. The `or ""` is needed: the column is `NOT NULL` (`journal.py:43`) and the statement is `INSERT OR IGNORE`, which skips a row that breaks such a constraint (sqlite.org, `lang_conflict.html`), so a None would lose the row without an error.

### 2.2 The other writers

| Writer | Carries the id? | Here |
|---|---|---|
| `cognitive_agent.py:4065`, `:4103`, `:4769`, `:4972` (cache hit, procedure replay, agentic turn, single call) | yes | no change |
| `sub_task.py:637`, `:709` | no | **this item** |
| `sub_task.py:775`, `record_chain_trace` | the `chain_traces` table has no column for a cycle id (`journal.py:61-91`) | recorded, no change |

A trace of a model step can still be joined to its cycle: its `chain_id` and `step_index` stand in the journal row's `dag_node_id` (`st:<chain_id>:<step_index>:<type>`, `sub_task.py:707`), and that row now has the id. A QUERY step's trace has no journal row. A column would be a schema change that no reader asks for.

### 2.3 The rows already written

| # | Option | |
|---|---|---|
| 1 | Neither a backfill nor a fallback | **chosen**: the seven-day run starts after this change, and the journal drops rows older than 14 days (`journal.py:394`) |
| 2 | A fallback in the query (join on `intent_id`, the agent and the cycle's time range) | a second meaning of `unbound` in the one query the baseline trusts, kept for rows that are gone in two weeks |
| 3 | A backfill of the stored rows | rewrites production rows with ids inferred from the same join; that would be the Captain's call ("an irreversible or destructive production-data operation"), and nothing needs it |

**What the baseline week needs:** the vessel runs a commit that holds this change, and the report's window starts at or after the first boot on it. A window that reaches back further counts the old rows as `unbound`. The route serves at most 168 hours (`crew_attention_metrics.py:39`), so a seven-day window fits.

### 2.4 Consumers

| Reader of a journal row's id | What changes |
|---|---|
| `get_crew_attention_counts` (`journal.py:1218-1230`), `GET /api/journal/crew-attention` | a chain's rows move from `unbound` to their cycle's cause, or to `untagged` when the cycle has no cause row (cancelled, or still running). Calls and tokens in total stay; `chains` now counts those cycles |
| `get_crew_attention_cycle_rows` (`:1381-1382`), the replay report | a cycle's `tokens` now include its chain's steps, so a replay with measured cost can decide differently. That is what the field says it holds |
| `get_reasoning_chain`, `get_decision_points` (`SELECT *`), two API routes | the field shows an id where it was blank |

No reader in `src/` relies on a blank to recognise a chain row; `dag_node_id` does that. The UI and `config/` do not read the field. No existing test pins a blank id on a chain row: the tests that count `unbound` (`test_ad1393_s2a_crew_attention_metrics.py:216-221`, `:365-367`) write their own rows with `journal.record`.

### 2.5 One slice

It holds in one. Nothing keeps #2305 open after the merge; the baseline week belongs to #1973.

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, `src/probos/cognitive/sub_task.py`, the new test. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Seven paths. Bodies end `Refs #2305.`

C1's subject: `chain steps: their journal rows carry the cycle's correlation id (#2305)`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test that needs a change; any second file under `src/`.

### Q-1: `src/probos/cognitive/sub_task.py` (three blocks, base `:342`, `:648-649`, `:724-725`)

SEARCH:
```python
        5. Journal recording with dag_node_id
        6. No nesting (handlers don't receive executor)
```
REPLACE:
```python
        5. Journal recording with dag_node_id and the context's AD-492 ``correlation_id`` ("" when it has none; BF-1158)
        6. No nesting (handlers don't receive executor)
```

SEARCH:
```python
                            success=False,
                            dag_node_id=timeout_dag_id,
```
REPLACE:
```python
                            success=False,
                            dag_node_id=timeout_dag_id,
                            correlation_id=context.get("correlation_id") or "",  # BF-1158: the lost attempt's cycle
```

SEARCH:
```python
                    success=result.success,
                    dag_node_id=dag_node_id,
```
REPLACE:
```python
                    success=result.success,
                    dag_node_id=dag_node_id,
                    # The whole context, not step_context: a step that declares context_keys is not shown the id.
                    correlation_id=context.get("correlation_id") or "",  # BF-1158: the step's cycle
```

### T-1: new file `tests/test_bf1158_chain_step_journal_rows.py`

```python
"""BF-1158 (#2305): the journal rows of a chain's steps carry the correlation id of the cycle that ran them.

The contract is ``prompts/bf-1158-chain-step-journal-rows-carry-the-cycles-correlation-id.md``. Every test writes through
the real ``SubTaskExecutor`` into a real ``CognitiveJournal`` on ``tmp_path`` and reads through the journal's own readers.

The first test crosses the whole seam: a real ``CognitiveAgent`` takes an intent through ``handle_intent``, which issues
the cycle's id, writes its cause and runs the routed chain. Stand-ins, named: the handlers (``_Step`` and ``bf934_world``'s
``Query``: no model call) and that world's runtime. The other two call the executor, whose first attempt times out:
``_SlowOnce`` never answers its first call, and ``asyncio.sleep`` does not wait (BF-183's 2 s back-off).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.sub_task import SubTaskChain, SubTaskExecutor, SubTaskResult, SubTaskSpec, SubTaskType
from probos.types import IntentMessage
from tests.bf934_world import crew, observation, world

CYCLE_ID = "bf1158cycle0"
STEP_TOKENS = 10
REPLY = "The coolant loop is within limits."
WARD_ROOM = {
    "thread_id": "thread-bf1158", "channel_name": "general", "author_id": "agent-other", "event_type": "ward_room_post_created",
    "is_captain": False, "was_mentioned": False, "is_dm_channel": False,
}


@pytest.fixture
async def journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


class _Step:
    """A handler with no model call: it answers *result* and charges ``STEP_TOKENS``."""

    def __init__(self, sub_task_type: SubTaskType, result: dict[str, Any]) -> None:
        self.sub_task_type, self.result = sub_task_type, result

    async def __call__(self, spec: SubTaskSpec, context: dict, prior: list[SubTaskResult]) -> SubTaskResult:
        return SubTaskResult(
            sub_task_type=self.sub_task_type, name=spec.name, success=True, tier_used="standard",
            tokens_used=STEP_TOKENS, result=dict(self.result),
        )


@pytest.mark.parametrize(
    ("intent", "params", "action", "cause"),
    [
        pytest.param("ward_room_notification", WARD_ROOM, "ward_room_reply", "reaction", id="ward-room"),
        pytest.param("proactive_think", observation()["params"], "ward_room_post", "free", id="free-think"),
    ],
)
async def test_a_chains_spend_is_filed_under_its_cycles_cause(
    tmp_path: Path, journal: CognitiveJournal, intent: str, params: dict[str, Any], action: str, cause: str,
) -> None:
    async with world(tmp_path) as w:
        w.rt.cognitive_journal = journal
        analyze = _Step(SubTaskType.ANALYZE, {"intended_actions": [action]})
        agent, _model = await crew(w, [], lambda _request: "[NO_RESPONSE]", analysis=analyze)
        for kind, result in (
            (SubTaskType.COMPOSE, {"output": REPLY}),
            (SubTaskType.EVALUATE, {"recommendation": "approve"}),
            (SubTaskType.REFLECT, {"output": REPLY}),
        ):
            agent._sub_task_executor.register_handler(kind, _Step(kind, result))

        await agent.handle_intent(IntentMessage(intent=intent, params=dict(params), target_agent_id=agent.id))

        rows = await journal.get_reasoning_chain(agent.id, limit=50)
        kinds = sorted(row["dag_node_id"].rsplit(":", 1)[-1] for row in rows)
        assert kinds == ["analyze", "compose", "evaluate", "reflect"]  # premise: triage and phase 2 ran, and no single call
        until = time.time() + 1.0
        cycles = await journal.get_crew_attention_cycle_rows(until, limit=5)
        assert cycles is not None and [cycle["cause"] for cycle in cycles] == [cause]  # premise: the cycle has its cause row
        assert {row["correlation_id"] for row in rows} == {cycles[0]["cycle_id"]}
        assert cycles[0]["tokens"] == 4 * STEP_TOKENS
        counts = await journal.get_crew_attention_counts(0.0, until)
        assert counts is not None
        assert [(row["cls"], row["calls"], row["tokens"], row["chains"]) for row in counts["tokens"]] == [
            (cause, 4, 4 * STEP_TOKENS, 1),
        ]


class _SlowOnce:
    """A handler whose first call never returns; it records the keys of each context it is shown."""

    def __init__(self) -> None:
        self.contexts: list[list[str]] = []

    async def __call__(self, spec: SubTaskSpec, context: dict, prior: list[SubTaskResult]) -> SubTaskResult:
        self.contexts.append(sorted(context))
        if len(self.contexts) == 1:
            await asyncio.Event().wait()
        return SubTaskResult(sub_task_type=spec.sub_task_type, name=spec.name, success=True, result={"output": REPLY})


async def _timed_out_then_answered(
    journal: CognitiveJournal, monkeypatch: pytest.MonkeyPatch, carried: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The two rows of a step that timed out once and then answered: the lost attempt's and the step's."""
    real_sleep = asyncio.sleep

    async def _no_backoff(delay: float, result: Any = None) -> Any:
        await real_sleep(0)
        return result

    monkeypatch.setattr(asyncio, "sleep", _no_backoff)
    handler = _SlowOnce()
    executor = SubTaskExecutor()
    executor.register_handler(SubTaskType.COMPOSE, handler)
    chain = SubTaskChain(
        steps=[SubTaskSpec(sub_task_type=SubTaskType.COMPOSE, name="compose", context_keys=("context",), timeout_ms=50)],
        chain_timeout_ms=60_000, source="test",
    )
    await executor.execute(
        chain, {"context": "Thread text.", **carried}, agent_id="agent-bf1158", agent_type="science_officer",
        intent="ward_room_notification", intent_id="intent-bf1158", journal=journal,
    )
    assert handler.contexts == [["context"], ["context"]]  # premise: tried twice, and the step is not shown the id
    rows = await journal.get_reasoning_chain("agent-bf1158", limit=50)
    assert len(rows) == 2, rows
    [attempt] = [row for row in rows if row["dag_node_id"].endswith(":timeout")]
    [step] = [row for row in rows if not row["dag_node_id"].endswith(":timeout")]
    return attempt, step


async def test_the_step_row_and_the_timeout_row_carry_the_cycles_id(
    journal: CognitiveJournal, monkeypatch: pytest.MonkeyPatch,
) -> None:
    attempt, step = await _timed_out_then_answered(journal, monkeypatch, {"correlation_id": CYCLE_ID})

    assert (attempt["correlation_id"], step["correlation_id"]) == (CYCLE_ID, CYCLE_ID)


@pytest.mark.parametrize("carried", [{}, {"correlation_id": None}], ids=["absent", "none"])
async def test_a_chain_without_an_id_keeps_both_rows_with_a_blank(
    journal: CognitiveJournal, monkeypatch: pytest.MonkeyPatch, carried: dict[str, Any],
) -> None:
    attempt, step = await _timed_out_then_answered(journal, monkeypatch, carried)

    assert (attempt["correlation_id"], step["correlation_id"]) == ("", "")
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (base `:1-2`; above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1158 (YYYY-MM-DD), #2305 -- the journal rows of a chain's steps carry the cycle's correlation id.**
- **Why.** In a copy of the vessel's journal, 4,180 of 4,232 rows came from chain steps, and every one had a blank id. The attention budget's token share files a blank id under `unbound`, so a chain's spend was never filed under its cause.
- **Change.** The step's row and the row of a timed-out attempt take the id from the observation the chain runs on. With no id the row keeps a blank.
- **Old rows** stay blank and age out after 14 days. A baseline window starts at or after the first boot on this change.
- **Shown by.** `tests/test_bf1158_chain_step_journal_rows.py`.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1158 -- a chain's journal rows take the cycle's id from the observation (YYYY-MM-DD, #2305)

**Decision.** The chain executor reads `correlation_id` from the context it is given, which is the observation `perceive` built, as the single-call rows do. No signature changes.

**Rejected.** A parameter of `execute` (four signatures and five callers for a value that is already there), and the context variable of AD-1360 (a second source for the same row).

**The rows already written** are not rewritten, and the token-share query gets no second join: they age out after 14 days.

```

No roadmap line, as for the BF-115x items before it. **Ledger, after both:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1158_chain_step_journal_rows.py -n 0 -q -rf` | 3 failed, 2 passed (section 5) |
| R2 | C1 | the same | 5 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

T-1 imports nothing that this change adds, so F0 needs no block of Q-1.

In R1 the red cases must fail on their id assertion, not on a premise. An `AssertionError` on a line marked `premise` is a hard stop: the chain did not run as section 2.1 says.

**After the vessel next runs this change** (not part of the gate; read-only, on a copy, by whoever starts the baseline week), with the first boot's time for the `?`:

`SELECT COUNT(*) FROM journal WHERE dag_node_id LIKE 'st:%' AND correlation_id = '' AND timestamp >= ?`

Expected: 0. As a control, the same query without the `correlation_id` term must be above 0.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_a_chains_spend_is_filed_under_its_cycles_cause` (2) | **red** |
| `test_the_step_row_and_the_timeout_row_carry_the_cycles_id` | **red** |
| `test_a_chain_without_an_id_keeps_both_rows_with_a_blank` (2) | passes: it pins what stays |

Three functions, 5 cases: 3 red, 2 green. The first crosses the seam from `handle_intent` to the two readers of section 2.4 that use the id; the second pins both writes and that the id is read from the whole context; the third pins the blank.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after Q-1. A function in Red goes red in at least one case. Each mutant runs T-1's file.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the step's cycle` | `correlation_id="",  # BF-1158: the step's cycle` | `test_a_chains_spend_is_filed_under_its_cycles_cause`, `test_the_step_row_and_the_timeout_row_carry_the_cycles_id` |
| M2 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the lost attempt's cycle` | `correlation_id="",  # BF-1158: the lost attempt's cycle` | `test_the_step_row_and_the_timeout_row_carry_the_cycles_id` |
| M3 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the step's cycle` | `correlation_id=step_context.get("correlation_id") or "",  # BF-1158: the step's cycle` | `test_the_step_row_and_the_timeout_row_carry_the_cycles_id` |
| M4 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the lost attempt's cycle` | `correlation_id=step_context.get("correlation_id") or "",  # BF-1158: the lost attempt's cycle` | `test_the_step_row_and_the_timeout_row_carry_the_cycles_id` |
| M5 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the step's cycle` | `correlation_id=context.get("correlation_id"),  # BF-1158: the step's cycle` | `test_a_chain_without_an_id_keeps_both_rows_with_a_blank` |
| M6 | `src/probos/cognitive/sub_task.py` | `correlation_id=context.get("correlation_id") or "",  # BF-1158: the lost attempt's cycle` | `correlation_id=context.get("correlation_id"),  # BF-1158: the lost attempt's cycle` | `test_a_chain_without_an_id_keeps_both_rows_with_a_blank` |
| control | `src/probos/cognitive/sub_task.py` | `5. Journal recording with dag_node_id` | `5. Journal recording, with dag_node_id` | none |

Six mutants and the control; none is slow. M3 leaves the first test green, because no model step of the two production chains declares `context_keys` (`cognitive_agent.py:6306-6376`).

**Campaign of record:** one run, with C1's tree id and the sha256 of `sub_task.py` and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 chain and journal | `test_bf1158_chain_step_journal_rows`, `test_bf901_s2_journal_token_provenance`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s2a_crew_attention_metrics`, `test_ad1393_s3b_attention_replay_report`, `test_ad492_cognitive_correlation_ids`, `test_cognitive_journal`, `test_bf1016_one_decision_per_think`, `test_bf183_subtask_retry`, `test_ad632a_sub_task_foundation`, `test_ad632b_query_handler`, `test_ad632c_analyze_handler`, `test_ad632h_parallel_dispatch`, `test_ad633_predictive_branching`, `test_ad658_chain_harness_metrics`, `test_ad658a_chain_trace_token_split` |
| G2 censuses | `test_ad1360_s2b_direct_producer_guard`, `test_bf987_drain_prunes_finished_tasks`, `test_ad1270b_architecture_fitness`, `test_layer_boundaries`, `test_ad1248_slice_c_one_shape`, `test_ad1270e2g_crew_models`, `test_ad1270f_shutdown_grace`, `test_bf1030_process_timing_marker` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

**Census: what could flag the change.** One source file changes, by two keyword arguments named `correlation_id`, two `.get` calls and comments. No existing test or registry should move; if one wants a change, stop.

| Check | Why it stays |
|---|---|
| `docs/development/architecture-baseline.yaml:657-660` | the only entry in `docs/development/` that names `SubTaskExecutor` for its size: the class is over the 500-line limit already, and the entry holds the trigger, not a count. No method is added |
| `test_ad1360_s2b_direct_producer_guard.py` | the one tree scan found that looks for a `correlation_id` keyword; it reads `Episode(` calls (`:70-82`), and `sub_task.py` has none |
| `test_bf987_drain_prunes_finished_tasks.py` | it scans files with `gather(`, so it reads `sub_task.py`; it judges `while` loops, and none changes |
| Scans that look for `.get` (`test_ad1179_schema_vocabulary_guards.py:134`, `:200`; `test_ad1378_s0_turn_provenance.py:468`; `test_ad1346_admission_ticket_issue.py:594`; `test_bf892_spawn_env_guard.py:224`) | they look for `params`, one named constant, files that name `CURRENT_TICKET`, and `os.environ` |
| `test_bf901_s2_journal_token_provenance.py:304-305` | its docstring cites line numbers of `sub_task.py` that are out of date on the base too; it asserts none |
| Fakes of `journal.record` in tests that run a chain (`test_bf1016_one_decision_per_think.py:94`, and mocks) | they take any keyword |
| Tests that scan `tests/` (`test_ad1248_slice_c_one_shape.py:251`, `test_ad1270e2g_crew_models.py:718`, `test_ad1270f_shutdown_grace.py:902`, `:1069`, `test_bf1030_process_timing_marker.py:91`) | T-1's file adds no such mark, key set or config read |

The other tests that read every file under `src/probos` were found by search and not opened one by one (section 14): recorded, not verified. The broad gate runs them.

**Repository checks:** `compileall`; `scripts/check_architecture_principles.py --check`; `scripts/check_seam_contracts.py --check`; `scripts/check_store_registry.py --check`; `gen_ad_ledger.py --check` (C2). No configuration field changes, so the config generators do not move.

**Reviewer's checklist (properties to verify).** (a) Both `journal.record` calls in `sub_task.py` pass the id, and no signature changed. (b) The id is read from `context`, not `step_context`. (c) An absent or None id gives a blank and never loses the row. (d) The read stands inside each write's own `try`, so it cannot fail a step. (e) The id the rows carry is the one `cycle_causes` holds for that cycle. (f) No existing test changed.

Declared, not findings: the old rows stay blank; `chain_traces` has no cycle id; a cycle with no cause row shows as `untagged`.

## 8. Pull request paragraph

> **BF-1158 (#2305): the journal rows of a chain's steps carry the cycle's correlation id.** A sub-task chain writes a journal row for each model step, and one for an attempt that timed out and is tried again. Neither row carried the id of its cycle, so the attention budget's token share put a chain's spend under `unbound` instead of the cause of the cycle. In a copy of the vessel's journal, 4,180 of 4,232 rows were chain steps, all with a blank id. Both rows now take the id from the observation the chain runs on, where `perceive` puts it and where the single-call rows already read it. No signature changes. A chain with no id still writes its rows with a blank. Rows already written stay as they are and age out after 14 days, so a baseline window has to start at or after the first boot on this change. Refs #2305.

## 9. Comment for #2305 (after the merge; fill the brackets from the runs)

> BF-1158 is merged in [commit]. **Changed:** the row of each chain step and the row of a timed-out attempt carry the correlation id of their cycle, read from the observation the chain runs on. With no id the rows keep a blank. **Proven:** a real agent took a Ward Room notification and a free think through the real chain into a real journal; all four rows carried the cycle's id, and the token share filed them under `reaction` and `free` with nothing in `unbound`. The same cases failed before the change ([3] of [5]), and each of [6] mutants turned the named test red. **Not proven here:** the figures of the vessel's own journal; it has to run this commit first. **For the baseline week (#1973):** start the window at or after the first boot on this change. Older chain rows stay blank and age out after 14 days. **Not changed:** the `chain_traces` table has no column for the cycle; a trace of a model step can be joined through the journal row that holds its chain id.

## 10. Acceptance criteria

- [ ] R1 to R4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 and C2 shows the seven paths, and one under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from sections 8 and 9, and no tracker block of 3.1, holds a stem the request names.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 5 SEARCH/REPLACE blocks (Q-1 three, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2; T-1 3 functions, 5 cases (3 red, 2 green); mutants 6, control 1, slow 0.

## 11. What this does not change

`journal.py` and its queries, `cognitive_agent.py`, the executor's and the handlers' signatures, `chain_traces`, `cycle_causes`, the retention, the rows already stored, #1193's own join on `intent_id`, and which steps write a row (a step that skips the model still writes one).

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-29, `G:\tmp\arch-oracle-1532`)

| Claim | Evidence |
|---|---|
| The two writes pass no id; the step's `dag_node_id` | `sub_task.py:637-650`, `:707-728` |
| `context` reaches the writes unchanged; `step_context` is the filtered copy | `:354`, `:416`, `:480`, `:501`, `:612-617` |
| The trace beside the write reads the same `context` | `:767-772` |
| The id's default, the column, the insert | `journal.py:553`, `:43`, `:563-570` |
| The cycle's id: issued, bound, recorded | `cognitive_agent.py:7987-8006` |
| `perceive` takes it and puts it in both observation forms | `:3260`, `:3269`, `:3311` |
| Each override of `perceive` in a `CognitiveAgent` subclass that I found calls `super().perceive` | Grep `await super\(\)\.perceive`: `diagnostician`, `organizer_agents`, `productivity_agents`, `web_agents`, `agent_designer`'s template, `architect`, `builder`, `counselor`, `scout` |
| Both chain intents go through the same routing | `:463-465`, `:4152-4166`, `:6306-6376` |
| The token share, the cycle rows | `journal.py:1218-1230`, `:1378-1386` |
| A replay uses the row's tokens only when measured | `crew_attention_replay.py:49-56` |
| `prune` keeps 14 days by default | `journal.py:394-409` |
| What `bf934_world` gives T-1: a real agent and executor, no `ward_room_post_pipeline`, so nothing is posted | `tests/bf934_world.py:158-195`; `cognitive_agent.py:7945-7948` |
| The timeout test's shape | `test_bf901_s2_journal_token_provenance.py:286-331` |
| The size rule compares keys and triggers | `check_architecture_principles.py:558-583`; `architecture-baseline.yaml:657-660` |
| `INSERT OR IGNORE` skips a row that breaks `NOT NULL` | sqlite.org `lang_conflict.html`, read 2026-12-29: "skips the one row that contains the constraint violation" |

## 14. Absence Verified (2026-12-29, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| `sub_task.py` never names a correlation or cycle id | Grep `correlation\|cycle_id` in the file | none | yes |
| The journal's writers are the six of 2.2 | Grep `journal\.record\(` and `entry_id=` in `src/` | four in `cognitive_agent.py`, two in `sub_task.py`; the other `entry_id=` hits are arguments of the context manifest | yes |
| One caller of `record_chain_trace` | Grep `record_chain_trace\(` in `src/` | the definition and `sub_task.py:775` | yes |
| The executor's callers are the six of 2.1 | Grep `_executor\.execute\(` in `src/` | five in `cognitive_agent.py`, one in `predictive_branching/executor.py`; the two `dag_executor` hits are another class | yes |
| Nothing in `src/` builds a speculative request yet | Grep `SpeculationRequest\(` in `src/` | none | yes |
| Only `journal.py` reads the column in SQL | Grep `correlation_id` in `journal.py`; the per-file count over `src/` | `:1220`, `:1227`, `:1228`, `:1382`; `journal_token_report.py`, the token check, `crew_attention_*.py` and `routers/journal.py` hold no hit | yes |
| The UI and the configuration do not read it | Grep `correlation` in `ui/src`, `correlation_id` in `config/` | the first ten UI hits are a setting's name, audio and a metric's title; a Grep of `correlation_id` over `ui/src` and `config/`: none | yes |
| No test pins a blank id on a chain row | Grep `correlation_id.*== ""` and `unbound` in the journal, AD-492, AD-1393, AD-632, AD-658, BF-901, BF-1016 and BF-183 tests | an episode's default (`test_ad492...:197`) and rows the tests write themselves | yes, for those files |
| No allowlist names `sub_task.py` | Grep `sub_task\.py` in `tests/`, `scripts/`, `config/`, `docs/development/` (code and data files) | two comments in `test_bf901_s2...` | yes |
| Tests that scan the tree | Grep `rglob\("\*\.py"\)` in `tests/` | every hit listed; I opened the ones named in section 7 | partly: see section 7 |

## 15. Prior Art and Blind Spots

No outside search on the design: this is plumbing inside one repository. AD-492 made the id and gave it to the single-call rows; AD-632a's chain rows came with `intent_id` and `dag_node_id` only; AD-1360 bound the id to the cycle; AD-1393 S1a's own test joined rows it wrote by hand with the bound id (`test_ad1393_s1a_cycle_causes.py:433`), so both halves passed while the chain between them was open. T-1's first test is the one that crosses it.

- **`calls` is not a count of model calls.** A step that skips the model writes a row with no tokens. Recorded in the `q1193` answer; the token share is not affected.
- **`untagged` can grow a little**: a cancelled cycle's chain rows had no id and now have one with no cause row. That is what the class means (`crew_attention_metrics.py:9-11`).
- **A cycle id on `chain_traces`**: considered, deferred; no reader asks for it.
