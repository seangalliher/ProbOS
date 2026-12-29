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
