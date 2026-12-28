"""BF-1016 (#1907) slice 3: a chain think carries out what its triage decided.

Real: the think cycle, the extraction, the Ward Room, Ship's Records, the EventLog (tests/bf934_world.py) and the Compose, Evaluate and Reflect handlers. Doubles: the
triage and the model, which answers by the step whose system prompt it is shown. AD-639's trust bands are off: at the default trust they skip EVALUATE and REFLECT.
"""

from __future__ import annotations

import json
import logging

import pytest

from probos.cognitive.action_billets import NOTEBOOK_FORMAT
from probos.cognitive.sub_task import SubTaskChain, SubTaskResult, SubTaskSpec, SubTaskType
from probos.cognitive.sub_tasks.compose import ComposeHandler, _build_proactive_compose_prompt, composer_world_text
from probos.cognitive.sub_tasks.evaluate import EvaluateHandler
from probos.cognitive.sub_tasks.reflect import ReflectHandler
from probos.config import ChainTuningConfig
from tests.bf934_world import DECIDED, crew, observation, think, thinker, threads, world
from tests.test_bf934_s3_intended_actions_ledger import NOTEBOOK, _carried_out, _rows, _target

PROSE = "Loop B reads 41 C and needs a second reading."
APPROVE = json.dumps({"pass": True, "score": 0.9, "recommendation": "approve"})
SUPPRESS = json.dumps({"pass": False, "score": 0.1, "recommendation": "suppress"})
WITHDRAWAL = "[NO_RESPONSE]\n[WITHDRAWN] The evidence changed."
BOTH = ["ward_room_post", "notebook"]


def _mind(compose, *, reflect: str | None = None, evaluate: str = APPROVE):
    """COMPOSE answers *compose(system prompt)*; EVALUATE answers *evaluate*; REFLECT returns *reflect*, or the draft it was shown."""
    def answer(request) -> str:
        system = request.system_prompt or ""
        if "You are evaluating a draft proactive observation" in system:
            return evaluate
        if "reviewing your own draft proactive observation" in system:
            draft = request.prompt.split("## Your Draft Response\n\n", 1)[1].split("\n\n## Evaluation Verdict", 1)[0]
            return json.dumps({"output": draft if reflect is None else reflect, "revised": reflect is not None})
        return compose(system)
    return answer


async def _kira(w, intended: list[str], answer):
    """Kira with the three real phase-2 handlers on the model *answer*."""
    w.rt.config.chain_tuning = ChainTuningConfig(enabled=False)
    agent, model = await crew(w, intended, answer)
    for kind, handler in (
        (SubTaskType.COMPOSE, ComposeHandler), (SubTaskType.EVALUATE, EvaluateHandler), (SubTaskType.REFLECT, ReflectHandler),
    ):
        agent._sub_task_executor.register_handler(kind, handler(llm_client=model, runtime=None))
    return agent


async def _drops(w) -> list[tuple]:
    return [(r["data"]["action"], r["data"]["reason"], r["data"].get("withdrawal")) for r in await _rows(w, "dropped")]


def _analysis(intended: list[str]) -> SubTaskResult:
    return SubTaskResult(sub_task_type=SubTaskType.ANALYZE, name="a", result={"intended_actions": intended})


def _prompt(intended: list[str], **context) -> str:
    system, _ = _build_proactive_compose_prompt({"context": "ship status", **context}, [_analysis(intended)], "Kira", "science")
    return system


def _short(block: str) -> str:
    """The reply block with its thread id cut to the 8 characters the crew are shown."""
    full = block.split("]", 1)[0].split()[1]
    return block.replace(full, full[:8])


@pytest.mark.parametrize(
    ("intended", "tag"), [(BOTH, "notebook"), (["ward_room_reply"], "ward_room_reply"), (["dm"], "dm")], ids=["notebook", "reply", "dm"],
)
async def test_a_decided_action_is_carried_out_across_the_chain(tmp_path, intended, tag):
    async with world(tmp_path, event_log=True) as w:
        block = await _target(w, tag)
        if tag == "ward_room_reply":
            block = _short(block)
        agent = await _kira(w, intended, _mind(lambda system: f"{PROSE}\n{block}" if DECIDED in system else PROSE))
        await think(w, agent)
        assert [r["data"]["path"] for r in await _rows(w, "declared")] == ["chain"]
        assert await _drops(w) == []
        assert await _carried_out(w, tag)


async def test_a_rewrite_that_leaves_out_the_notebook_block_does_not_lose_it(tmp_path):
    async with world(tmp_path, event_log=True) as w:
        await think(w, await _kira(w, BOTH, _mind(lambda system: f"{PROSE}\n{NOTEBOOK}", reflect="Loop B is worth a second look.")))
        assert await _drops(w) == []
        assert await _carried_out(w, "notebook")


async def test_reflect_may_still_silence_a_draft(tmp_path):
    async with world(tmp_path, event_log=True) as w:
        await think(w, await _kira(w, BOTH, _mind(lambda system: f"{PROSE}\n{NOTEBOOK}", reflect="[NO_RESPONSE]")))
        assert await _drops(w) == [("ward_room_post", "no_response", None), ("notebook", "no_response", None)]
        assert await threads(w) == []


@pytest.mark.parametrize("step", [
    {"reflect": "[NO_RESPONSE]"},
    {"evaluate": SUPPRESS},
    {"reflect": "[NO_RESPONSE]\n[WITHDRAWN]"},
    {"reflect": "[NOTEBOOK loop-b]\n[WITHDRAWN] The evidence changed.\n[/NOTEBOOK]"},
], ids=["reflect", "evaluate", "marker-only", "inside-a-block"])
async def test_a_withdrawal_keeps_its_reason(tmp_path, step):
    async with world(tmp_path, event_log=True) as w:
        await think(w, await _kira(w, BOTH, _mind(lambda system: WITHDRAWAL, **step)))
        assert await _drops(w) == [(tag, "withdrawn", "The evidence changed.") for tag in BOTH]
        assert await threads(w) == []


async def test_a_withdrawal_with_invented_ids_is_still_stopped(tmp_path):
    async with world(tmp_path, event_log=True) as w:
        invented = "[NO_RESPONSE]\n[WITHDRAWN] Posts deadbeef5678 and feedcafe1234 disagree."
        await think(w, await _kira(w, BOTH, _mind(lambda system: invented)))
        assert await _drops(w) == [(tag, "no_response", None) for tag in BOTH]


@pytest.mark.parametrize("intended", [
    ["ward_room_post"], ["endorse", "ward_room_post"], ["ward_room_post", "oracle_query"], ["ward_room_post", "frobnicate"],
])
def test_a_decision_the_billet_does_not_cover_leaves_the_prompt_as_it_was(intended):
    assert _prompt(intended) == _prompt([])


def test_a_proposal_without_the_other_blocks_gets_no_billet():
    assert DECIDED not in _prompt(["ward_room_post", "proposal"])


def test_the_billet_names_the_decision_before_the_proposal_format():
    system = _prompt(["proposal", "Notebook", "ward_room_reply", "ward_room_post", "frobnicate"])
    assert f"## {DECIDED}" in system
    billet, rest = system.split(f"## {DECIDED}", 1)[1].split("**You decided to file an improvement proposal.**", 1)
    assert "you decided to take these actions: proposal, notebook, ward_room_post, ward_room_reply." in billet
    assert NOTEBOOK_FORMAT in billet and "[REPLY thread_id]" in billet
    assert "You also decided: ward_room_post. Use the formats" in billet
    assert "withdraw all of it" in billet and "[WITHDRAWN]" in billet
    assert "frobnicate" not in system and "[PROPOSAL]" not in billet and "[PROPOSAL]" in rest


def test_a_duty_billet_offers_no_withdrawal():
    system = _prompt(BOTH, _active_duty={"duty_id": "coolant", "description": "Coolant check"})
    assert f"## {DECIDED}" in system
    assert "[WITHDRAWN]" not in system


def test_the_billet_is_not_part_of_what_the_grounding_check_counts():
    assert DECIDED not in composer_world_text({"context": "ship status"}, [_analysis(BOTH)])


class _Says:
    """A phase-2 step with no model call: it answers *output*, on a tier that carries the step's name."""

    def __init__(self, kind: SubTaskType, output: object) -> None:
        self.kind, self.output = kind, output

    async def __call__(self, spec, context, prior) -> SubTaskResult:
        return SubTaskResult(sub_task_type=self.kind, name=spec.name, result={"output": self.output}, tier_used=self.kind.value)


@pytest.mark.parametrize(("intent", "decided", "draft", "rewrite", "kept"), [
    ("proactive_think", BOTH, f"{PROSE}\n{NOTEBOOK}", PROSE, True),
    ("proactive_think", BOTH, f"{PROSE}\n{NOTEBOOK}", None, True),
    ("proactive_think", BOTH, f"{NOTEBOOK}\n[WITHDRAWN] The post.", "[WITHDRAWN] The post.", True),
    ("proactive_think", BOTH, f"{NOTEBOOK}\n[WITHDRAWN] The post.", "[NO_RESPONSE]", False),
    ("proactive_think", BOTH, PROSE, "Loop B is worth a second look.", False),
    ("proactive_think", ["ward_room_post"], f"{PROSE}\n{NOTEBOOK}", PROSE, False),
    ("proactive_think", [], WITHDRAWAL, PROSE, False),
    ("ward_room_notification", BOTH, f"{PROSE}\n{NOTEBOOK}", PROSE, False),
    ("ward_room_notification", BOTH, WITHDRAWAL, PROSE, False),
], ids=[
    "decided", "no-text", "block-beside-a-withdrawal", "silenced-block-beside-a-withdrawal", "no-block", "undecided", "unseeded-withdrawal",
    "notification", "notification-withdrawal",
])
async def test_the_draft_is_kept_only_for_a_decided_action_of_a_proactive_think(tmp_path, intent, decided, draft, rewrite, kept):
    async with world(tmp_path) as w:
        agent, _ = await crew(w, [], lambda request: "")
        chain = SubTaskChain(steps=[SubTaskSpec(SubTaskType.COMPOSE, "compose"), SubTaskSpec(SubTaskType.REFLECT, "reflect")])
        agent._sub_task_executor.register_handler(SubTaskType.COMPOSE, _Says(SubTaskType.COMPOSE, draft))
        agent._sub_task_executor.register_handler(SubTaskType.REFLECT, _Says(SubTaskType.REFLECT, rewrite))
        seeds = [_analysis(decided)] if decided else []
        decision = await agent._execute_sub_task_chain(chain, {**observation(), "intent": intent}, seed_results=seeds)
        assert (decision["llm_output"], decision["tier_used"]) == ((draft, "compose") if kept else (rewrite, "reflect"))


async def test_one_line_says_what_the_draft_and_the_output_carried(tmp_path, caplog):
    async with world(tmp_path, event_log=True) as w:
        agent = await _kira(w, BOTH, _mind(lambda system: f"{PROSE}\n{NOTEBOOK}"))
        with caplog.at_level(logging.INFO, logger="probos.cognitive.cognitive_agent"):
            await think(w, agent)
        (declared,) = await _rows(w, "declared")
        assert [r.getMessage() for r in caplog.records if r.getMessage().startswith("BF-1016: think ")] == [
            f"BF-1016: think {declared['data']['intent_id']} of science_officer decided {BOTH}; the draft carries ['notebook']; the output carries ['notebook']",
        ]


async def test_a_reply_to_a_short_thread_id_reaches_its_thread(tmp_path):
    async with world(tmp_path, event_log=True) as w:
        block = _short(await _target(w, "ward_room_reply"))
        await think(w, thinker(w, block, {"intended_actions": ["ward_room_reply"]}))
        assert await _drops(w) == []
        assert await _carried_out(w, "ward_room_reply")
