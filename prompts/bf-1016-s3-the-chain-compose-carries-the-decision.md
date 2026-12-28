# BF-1016 slice 3 (#1907, with #1673 acceptance 5): the chain's compose step carries the decision

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** claude-architect (Opus 5.6), 2026-12-28 (round 1)

**One line.** COMPOSE is told what the triage decided and how to write it; REFLECT's rewrite cannot silently lose it; a withdrawal stands as COMPOSE wrote it; a reply to a short thread id reaches its thread; one log line says where a decided block was lost.

**Status:** ready to build. **Issue:** #1907 (BF-1016), slices 1 and 2 merged in PR #2086. **Depends on:** nothing unmerged except the base below.
**Base:** main `2c9d62f94`. Every SEARCH text and line number is of that tree.
**Tests:** one new file, 29 nodes (15 expected red on the base, 14 controls). No existing test needs an edit (searched, not run).
**Not run here.** This contract was drafted without running pytest or importing the package. Every red, green and mutant result below is an expectation for the Builder to confirm.

## 1. Problem

Live window from 2026-12-18 20:40:20Z (#1907 comments `8159765930`, `8160086321`): 26 of 32 chain thinks dropped a decided action; 1 of 20 single-call thinks did, and that was a withdrawal. By action on the chain: notebook 17 of 26, reply 11 of 12, DM 3 of 14, post 0 of 10.

The code has three places where a decided block is lost.

| # | Cause | Where |
|---|---|---|
| C1 | COMPOSE is not told the decision unless it is a proposal. It is told to "act on it" if something is noteworthy, and to look up tag syntax in its standing orders. | `compose.py` 280-290, 292-309. The user prompt carries the brief, not `intended_actions` (`_build_user_prompt`, 408, 423). |
| C2 | REFLECT's `output` replaces COMPOSE's draft with no comparison. Its prompt asks whether action tags are warranted. | `reflect.py` 563-575 and 231; `cognitive_agent.py` 6593-6595 |
| C3 | A reply addressed with a short thread id never finds its thread. The lookup passes `since=None`; the query is `created_at > ?`, and SQL compares nothing as greater than NULL. | `proactive.py` 4213; `ward_room/threads.py` 462 and 485 |

C3 matters because the chain's activity list shows the first 8 characters of a thread id (`cognitive_agent.py` 10196, 11975) and the standing orders tell the crew to use the id they see (`federation.md` 328-333). The refusal is logged at DEBUG only (4253) and the block is still stripped (4394), so the ledger says `no_block_executed`, as it does for a block that was never written.

**Why `ward_room_post` is never lost.** Text left after extraction becomes a new thread (`proactive.py` 1708-1710). Any prose satisfies it.

**What the live log can and cannot say.** All 32 chain thinks ran REFLECT's model call. Matched by hand on agent and time, REFLECT reported `revised=True` only for 16 of the 26 with a drop and `revised=False` only for 6; for the 6 without a drop, 2 and 3. So neither COMPOSE nor REFLECT alone accounts for the drops, and the log cannot divide them among C1 to C3: no draft is stored. Section 8's log line is there so that the next run can.

## 2. Return paths of the chain's final text

"Stands" means the step passes the block on unchanged. Test names are in Section 7; "existing" names a test file on the base.

| Step | Line | `[NOTEBOOK]`, `[REPLY]`, `[DM]` | `[PROPOSAL]` | `[NO_RESPONSE]` / `[WITHDRAWN]` | After this slice; test |
|---|---|---|---|---|---|
| Triage says `silent` alone | `cognitive_agent.py` 6831-6841 | none written | none | returns `[NO_RESPONSE]` | unchanged; existing `test_ad643a_intent_routing` |
| COMPOSE | `compose.py` 293 | not asked for (C1) | asked for (AD-651a) | `[WITHDRAWN]` never taught | the billet names the decision, the formats and the withdrawal; `test_a_decided_action_is_carried_out_across_the_chain` |
| EVALUATE, deterministic (BF-191, BF-204) | `evaluate.py` 479-497, then 6561-6581 | whole output becomes `[NO_RESPONSE]` | same | same | unchanged, a withdrawal included; `test_a_withdrawal_with_invented_ids_is_still_stopped` |
| EVALUATE, model says suppress | `evaluate.py` 653-658, then 6561-6581 | whole output becomes `[NO_RESPONSE]` | same | a withdrawal's reason is lost | unchanged, except that a withdrawal stands as written; `test_a_withdrawal_keeps_its_reason[evaluate]` |
| REFLECT approves, or is bypassed | `reflect.py` 421-491, 563 | stands | stands | stands | unchanged; same whole-path test |
| REFLECT rewrites | `reflect.py` 563-575 | lost if the rewrite omits it (C2) | same | a withdrawal is dropped, loses its sentence, or ends up as text inside a block | the draft is kept when a decided block is lost; a withdrawal stands as written; `test_a_rewrite_that_leaves_out_the_notebook_block_does_not_lose_it`, `test_a_withdrawal_keeps_its_reason[marker-only]`, `[inside-a-block]` |
| REFLECT silences | `reflect.py` 401-415, 563 | whole output becomes `[NO_RESPONSE]` | same | reason lost | silence stands; a withdrawal stands as written; `test_reflect_may_still_silence_a_draft`, `test_a_withdrawal_keeps_its_reason[reflect]` |
| REFLECT's `output` is not text (JSON `null`) | `reflect.py` 563-565 | lost | same | same | counts as a rewrite with no block; `test_the_draft_is_kept_only_for_a_decided_action_of_a_proactive_think[no-text]` |
| AD-643b re-reflect | `cognitive_agent.py` 7024-7030 | original kept if a block is lost (BF-934) | same | same | unchanged; existing `test_bf934_s2` group |
| Chain fails, single call answers | 6537-6550, then 12095 | `decision_billet` for a proposal or notebook; nothing for reply or DM alone | billet | billet teaches it | unchanged; existing `test_bf934_s1` |
| Extractor: reply | `proactive.py` 4251-4254 | short id refused (C3) | n/a | n/a | short id found; `test_a_reply_to_a_short_thread_id_reaches_its_thread` |
| Extractor: other refusals (cooldown, cap, locked, repeat) | 4260, 4265, 4281, 4296, 4328; DM 5106, 5124 | block stripped, not carried out | n/a | n/a | unchanged; the log line shows the block was in the output |

## 3. Options, ranked

1. **Chosen: C1, C2 and C3, plus one log line.** Each cause gets its smallest remedy. The text is built from the lines the single call already uses.
2. **The billet only.** Least new text. It leaves C2, where the prompt invites the rewrite to drop tags, and C3, where a correct reply is still refused.
3. **`decision_billet` whole in COMPOSE.** No new function. It repeats the proposal format beside the AD-651a paragraph (or changes that pinned paragraph), and it returns "" for a reply-only or DM-only decision, the two sets with no text today.
4. **Tell REFLECT to keep every block, or merge lost blocks into its rewrite.** The first relies on the model and adds text to two prompt branches. The second needs the extractor's patterns, which live in modules `cognitive_agent.py` cannot import (`_actions_lost` docstring).

**The withdrawal, ranked**

1. **Chosen: decide it once, from COMPOSE's draft, before either model verdict is read.** One value holds the scope (a decided `proactive_think`) and the test (a withdrawal line, no block). REFLECT's text is not compared, so no wording of it can matter.
2. **Compare REFLECT's text with the draft and keep the draft when they differ.** The same result: REFLECT is told to return an approved draft unchanged (`reflect.py` 242), and keeping the draft over an equal text gives the same text. It needs a second scope test and a rule for equality, neither of which any outcome depends on.
3. **Teach the withdrawal and leave its survival to a later slice.** The least code. EVALUATE and REFLECT may answer a withdrawal with silence, and the ledger then says `no_response`: Section 8 would count a withdrawal COMPOSE was taught to write as a drop.

Evidence for showing the format beside the decision: the single call does so and lost 1 notebook of 20; the chain names the same format only in the standing orders and lost 17 of 26. That is a comparison of two paths, not an experiment.

## 4. Decisions

- **D1. One source.** `compose_billet` and `decision_billet` share the heading, the opening, the notebook lines and the companion line. `decision_billet`'s output does not change.
- **D2. Scope of the billet.** It is added when the decision names `notebook`, `ward_room_reply` or `dm`. Any other decision leaves COMPOSE's prompt as it is.
- **D3. Place.** Directly before the AD-651a paragraph, which stays byte for byte. The billet names a decided proposal and gives no format for it.
- **D4. Withdrawal.** COMPOSE is taught the BF-976 line, for the whole decision: on this path a withdrawal without a valid proposal or notebook block silences the whole output. On a duty the sentence is left out, because the duty framing forbids `[NO_RESPONSE]` (`compose.py` 276).
- **D5. The kept draft.** On a `proactive_think` whose triage decided something, a REFLECT rewrite that loses a decided block is discarded for the draft, as BF-934 does for the re-reflect. An `output` that is not text counts as a rewrite with no block. REFLECT may still silence a draft that carries a block.
- **D6. A withdrawal stands as written.** On a `proactive_think` whose triage decided something, a draft that withdraws and carries no block is the chain's output, whatever REFLECT returns and whatever a model suppress verdict says. One value, `withdrawn`, is set before EVALUATE's verdict is read; the suppress check and the REFLECT branch both read it. The proactive loop settles such a text before it extracts or posts anything (`proactive.py` 1547-1549, 1623-1627), so nothing unreviewed is published. BF-191 and BF-204 still stop it.
- **D7. The short id.** `since=0.0`. The same `since=None` at `proactive.py` 3137 is left alone: changing it would switch on a suppression gate that reads no posts today (BF-934's L2).

**Limits, stated.** A kept draft loses REFLECT's other edits. REFLECT cannot overturn a withdrawal: a block it writes in place of one is not carried out. The block check is `_actions_lost`'s, which reads markers and, for a proposal only, whether the block can still be filed (its docstring). When the draft does not withdraw, or withdraws beside a block, a silence by EVALUATE or REFLECT is still recorded as `no_response` (BF-976 L2). A think whose triage gave no decision, an unseeded chain and a Ward Room notification are not guarded, a withdrawal draft included. The short-id lookup reads the 20 newest items of each channel, so an older thread is still not found.

**BF-922 grounding.** A chain's compose prompt feeds the same check, but only through `composer_world_text`, the user prompt without ANALYZE (`evaluate.py` 478, `compose.py` 586). The billet is in the system prompt, so it grounds nothing. It also writes only this module's constants, never the triage's own words.

## 5. Changes (commit 1)

Each SEARCH text stands once in its file. Added lines are ASCII.

### Section 1: `src/probos/cognitive/action_billets.py`

**1a**
```
SEARCH
shown to the call, so the billet repeats none of them: it names a decision only by the constants of this module (``BILLET_TAGS``).
REPLACE
shown to the call, so the billet repeats none of them: it names a decision only by the constants of this module (``BILLET_TAGS``).

``compose_billet`` (BF-1016, #1907) is COMPOSE's text for a decision that names a notebook entry, a reply or a DM, built from the same lines. A decided proposal is
named there and its format stays in the AD-651a paragraph that follows it.
```

**1b**
```
SEARCH
#: The heading of the billet; tests/bf934_world.py answers a prompt that carries it, as a model that obeys a decision it is shown.
REPLACE
#: The block the reply extractor reads (``ProactiveCognitiveLoop._extract_and_execute_replies``).
REPLY_FORMAT = (
    "```\n"
    "[REPLY thread_id]\n"
    "<your reply>\n"
    "[/REPLY]\n"
    "```\n"
)

#: The heading of the billet; tests/bf934_world.py answers a prompt that carries it, as a model that obeys a decision it is shown.
```

**1c**
```
SEARCH
BILLET_TAGS = (*_BLOCK_TAGS, *_COMPANION_TAGS)
REPLACE
BILLET_TAGS = (*_BLOCK_TAGS, *_COMPANION_TAGS)
_COMPOSE_TAGS = ("notebook", "ward_room_reply", "dm")  # BF-1016: a decision that names one of these gets ``compose_billet``
```

**1d**
```
SEARCH
def decision_billet(intended: Iterable[object] | None) -> str:
REPLACE
_NOTEBOOK_LINES = ("", "**You decided to write a notebook entry.** Use this format as a SEPARATE block:", NOTEBOOK_FORMAT.rstrip("\n"))


def _opening(named: list[str], withdraw: str) -> list[str]:
    """The heading, the decision and, when *withdraw* says what may be withdrawn, how to withdraw it (BF-976)."""
    decision = (
        "That decision stands for this turn, so the usual default of silence does not apply here: carry it out with the blocks below, "
        "after any observation text you also write."
    )
    if withdraw:
        decision += (
            f" If you find that the evidence no longer supports {withdraw}: write [NO_RESPONSE] on one line and, on the next, "
            f"{WITHDRAWN_MARKER} followed by one plain sentence on why. That withdrawal is recorded with its reason."
        )
    return [f"\n\n## {DECISION_HEADING}", f"Before this step you decided to take these actions: {', '.join(named)}.", decision]


def _companion_line(tags: list[str]) -> str:
    return f"You also decided: {', '.join(tags)}. Use the formats your standing orders give for them."


def compose_billet(intended: Iterable[object], *, may_withdraw: bool = True) -> str:
    """BF-1016 (#1907): the text that gives COMPOSE the triage's decision, or "" when it names no notebook entry, reply or DM.

    *may_withdraw* is False on a duty, whose framing forbids ``[NO_RESPONSE]``. As in ``decision_billet``, only constants of this module are written.
    """
    tags = list(dict.fromkeys(str(tag).strip().lower() for tag in intended))
    if not any(tag in tags for tag in _COMPOSE_TAGS):
        return ""
    lines = _opening([tag for tag in BILLET_TAGS if tag in tags], "the decision, withdraw all of it" if may_withdraw else "")
    if "notebook" in tags:
        lines += _NOTEBOOK_LINES
    if "ward_room_reply" in tags:
        lines += ["", "**You decided to reply in a thread.** Use this format as a SEPARATE block, with the id of the thread you answer:", REPLY_FORMAT.rstrip("\n")]
    others = [tag for tag in _COMPANION_TAGS if tag in tags and tag != "ward_room_reply"]
    if others:
        lines += ["", _companion_line(others)]
    lines += ["", "Text outside the blocks becomes a new post in your department's channel; it carries out no other action."]
    return "\n".join(lines)


def decision_billet(intended: Iterable[object] | None) -> str:
```

**1e**
```
SEARCH
    lines = [
        f"\n\n## {DECISION_HEADING}",
        f"Before this step you decided to take these actions: {', '.join(named)}.",
        "That decision stands for this turn, so the usual default of silence does not apply here: carry it out with the blocks below, "
        "after any observation text you also write. If you find that the evidence no longer supports an action, withdraw it: write "
        f"[NO_RESPONSE] on one line and, on the next, {WITHDRAWN_MARKER} followed by one plain sentence on why. That withdrawal is recorded with its reason.",
    ]
REPLACE
    lines = _opening(named, "an action, withdraw it")
```

**1f**
```
SEARCH
        lines += ["", "**You decided to write a notebook entry.** Use this format as a SEPARATE block:", NOTEBOOK_FORMAT.rstrip("\n")]
REPLACE
        lines += _NOTEBOOK_LINES
```

**1g**
```
SEARCH
        lines += ["", f"You also decided: {', '.join(companions)}. Use the formats your standing orders give for them."]
REPLACE
        lines += ["", _companion_line(companions)]
```

Apply 1e, 1f and 1g to the base text, not to the text 1d adds (1d's own lines differ from all three SEARCH texts, so the order does not matter).

### Section 2: `src/probos/cognitive/sub_tasks/compose.py`

**2a**
```
SEARCH
from probos.cognitive.crew_client import crew_client  # AD-1351
REPLACE
from probos.cognitive.action_billets import compose_billet  # BF-1016
from probos.cognitive.crew_client import crew_client  # AD-1351
```

**2b**
```
SEARCH
    intended = decided_actions(prior_results)  # BF-1016: the list the routing records
REPLACE
    intended = decided_actions(prior_results)  # BF-1016: the list the routing records
    system_prompt += compose_billet(intended, may_withdraw=not _active_duty)
```

### Section 3: `src/probos/cognitive/cognitive_agent.py`

**3a**
```
SEARCH
from probos.cognitive.action_billets import decision_billet  # BF-934
REPLACE
from probos.cognitive.action_billets import WITHDRAWN_MARKER, decision_billet  # BF-934; the marker: BF-1016
```

**3b**
```
SEARCH
# BF-922 (#1639): set on the observation while a single call answers for a chain
REPLACE
def _withdraws(text: object) -> bool:
    """BF-1016: *text* carries BF-976's withdrawal line and no action block."""
    return isinstance(text, str) and WITHDRAWN_MARKER in text and not _action_markers_in(text)


def _decision_lost(draft: object, rewrite: object, decided: Sequence[str]) -> list[str]:
    """BF-1016 (#1907): the *decided* actions whose block COMPOSE's *draft* carries and REFLECT's *rewrite* loses (``_actions_lost``), or [].

    A rewrite that is silence loses nothing here: REFLECT may silence a draft, and the ledger records ``no_response``."""
    if not isinstance(draft, str):
        return []
    text = rewrite if isinstance(rewrite, str) else ""  # REFLECT's "output" is whatever its JSON holds
    if "[NO_RESPONSE]" in text and not _action_markers_in(text):
        return []
    return [tag for tag in _actions_lost(draft, text) if tag in decided]


# BF-922 (#1639): set on the observation while a single call answers for a chain
```

**3c**
```
SEARCH
        for eval_r in evaluate_results:
            if eval_r.result.get("recommendation") == "suppress":
REPLACE
        # BF-1016 (#1907): the triage's decision and COMPOSE's draft. The decision is empty for any other intent and for an unseeded chain.
        decided = decided_actions(seeds) if observation.get("intent") == "proactive_think" else []
        draft = next(
            (r.result.get("output", "") for r in reversed(results) if r.sub_task_type == _SubTaskType.COMPOSE and r.success and r.result), "",
        )
        # A draft that withdraws the decision posts nothing and carries nothing out, so it stands as written: a model's suppress verdict and REFLECT do not replace it.
        withdrawn = bool(decided) and _withdraws(draft)
        for eval_r in evaluate_results:
            # BF-191 and BF-204 (``rejection_reason``) stop a withdrawal as they stop any output.
            if eval_r.result.get("recommendation") == "suppress" and not (withdrawn and "rejection_reason" not in eval_r.result):
```

**3d**
```
SEARCH
        if reflect_results:
            llm_output = reflect_results[-1].result.get("output", "")
            tier_used = reflect_results[-1].tier_used
REPLACE
        if reflect_results and not withdrawn:  # BF-1016: a withdrawal is COMPOSE's own text, the next branch
            llm_output = reflect_results[-1].result.get("output", "")
            tier_used = reflect_results[-1].tier_used
            lost = _decision_lost(draft, llm_output, decided)
            if lost:
                logger.warning(
                    "BF-1016: REFLECT for %s %s left out %s of the decision; the draft is kept",
                    self.agent_type, getattr(self, "callsign", "") or self.agent_type, lost,
                )
                llm_output, tier_used = draft, compose_results[-1].tier_used
```

**3e**
```
SEARCH
        # AD-645 Phase 3: Extract composition brief for metacognitive storage
REPLACE
        if decided:  # BF-1016: tells a block that was never written from one that was lost later or refused by the extractor
            logger.info(
                "BF-1016: think %s of %s decided %s; the draft carries %s; the output carries %s",
                observation.get("intent_id", ""), self.agent_type, intended_tags(decided),
                _action_markers_in(str(draft)), _action_markers_in(str(llm_output)),
            )

        # AD-645 Phase 3: Extract composition brief for metacognitive storage
```

The line holds an id, a type and tags from closed sets, never the model's text. It is written before the AD-643b re-reflect, and not at all when EVALUATE suppresses (BF-206 logs that).

### Section 4: `src/probos/proactive.py`

```
SEARCH
                    activity = await rt.ward_room.get_recent_activity(ch.id, limit=20, since=None)
REPLACE
                    # BF-1016 (#1907): 0.0, not None. The query is "created_at > since", which matches no row when since is NULL.
                    activity = await rt.ward_room.get_recent_activity(ch.id, limit=20, since=0.0)
```

## 6. What this does NOT change

ANALYZE and the triage; the AD-651a paragraph; the single call's prompt; EVALUATE's and REFLECT's prompts; BF-191, BF-204 and BF-922; the ledger's rows and reasons; the reply and DM gates; `_is_similar_to_recent_posts` (3137); Ward Room notification chains; configuration; the standing orders.

**License posture.** No dependency is added, removed or moved. No outside code is copied.

## 7. Tests (commit 1)

New file `tests/test_bf1016_s3_the_chain_compose_carries_the_decision.py`. Real: the think cycle, extraction, Ward Room, records, ledger, and the Compose, Evaluate and Reflect handlers. Doubles: the model and the triage. `chain_tuning` is switched off because the default trust of 0.5 is the low band, which bypasses EVALUATE and REFLECT. No new name is imported, so each red test fails at an assertion.

```python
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
```

### Expected red on the unchanged tree (15 nodes)

Copy only the test file onto the base, run it, and record these readings.

| Node | First failing assertion |
|---|---|
| `test_a_decided_action_is_carried_out_across_the_chain[notebook]`, `[reply]`, `[dm]` | `_drops(w) == []`: got the tag with `no_block_executed` |
| `test_a_rewrite_that_leaves_out_the_notebook_block_does_not_lose_it` | `_drops(w) == []`: notebook, `no_block_executed` |
| `test_a_withdrawal_keeps_its_reason[reflect]`, `[evaluate]` | the drops: `no_response` where `withdrawn` is expected |
| `test_a_withdrawal_keeps_its_reason[marker-only]` | the drops: `withdrawn` for both, with the reason `""` |
| `test_a_withdrawal_keeps_its_reason[inside-a-block]` | the drops: no row for the notebook, which was written, so the two `withdrawn` rows are not there |
| `test_the_billet_names_the_decision_before_the_proposal_format`, `test_a_duty_billet_offers_no_withdrawal` | the heading is not in the prompt |
| `test_the_draft_is_kept_only_for_a_decided_action_of_a_proactive_think[decided]`, `[no-text]`, `[block-beside-a-withdrawal]` | the rewrite is returned, on the tier `reflect` (for `[no-text]` it is `None`) |
| `test_one_line_says_what_the_draft_and_the_output_carried` | `[]`, no such line |
| `test_a_reply_to_a_short_thread_id_reaches_its_thread` | `_drops(w) == []`: reply, `no_block_executed` |

The other 14 nodes pass on both trees. An error or a failure elsewhere in a node is a stop: report it.

### Mutation table

One mutant at a time on the built tree; run the new file; restore. Control: the unmutated tree, 29 passed. Prefix for M1 to M13 and M15 to M18 `src/probos/cognitive/`. No node outside the last column goes red.

| # | File | Old | New | Must go red |
|---|---|---|---|---|
| M1 | `sub_tasks/compose.py` | `system_prompt += compose_billet(intended, may_withdraw=not _active_duty)` | `pass` | `...across_the_chain` (3), `...before_the_proposal_format`, `...duty_billet...` |
| M2 | `sub_tasks/compose.py` | `may_withdraw=not _active_duty` | `may_withdraw=True` | `...duty_billet...` |
| M3 | `action_billets.py` | `_COMPOSE_TAGS = ("notebook", "ward_room_reply", "dm")` | `_COMPOSE_TAGS = ("notebook",)` | `...across_the_chain[reply]`, `[dm]` |
| M4 | `action_billets.py` | `if "ward_room_reply" in tags:` | `if False:` | `...before_the_proposal_format` |
| M5 | `cognitive_agent.py` | `llm_output, tier_used = draft, compose_results[-1].tier_used` | `pass` | `...does_not_lose_it`, `...draft_is_kept...[decided]`, `[no-text]`, `[block-beside-a-withdrawal]` |
| M6 | `cognitive_agent.py` | `return [tag for tag in _actions_lost(draft, text) if tag in decided]` | `return _actions_lost(draft, text)` | `...draft_is_kept...[undecided]`, `[notification]` |
| M7 | `cognitive_agent.py` | `if "[NO_RESPONSE]" in text and not _action_markers_in(text):` | `if False:` | `test_reflect_may_still_silence_a_draft`, `...draft_is_kept...[silenced-block-beside-a-withdrawal]` |
| M8 | `cognitive_agent.py` | `== "suppress" and not (withdrawn and "rejection_reason" not in eval_r.result):` | `== "suppress":` | `...keeps_its_reason[evaluate]` |
| M9 | `cognitive_agent.py` | `not (withdrawn and "rejection_reason" not in eval_r.result)` | `not withdrawn` | `...invented_ids_is_still_stopped` |
| M10 | `cognitive_agent.py` | `decided = decided_actions(seeds) if observation.get("intent") == "proactive_think" else []` | `decided = decided_actions(seeds)` | `...draft_is_kept...[notification]`, `[notification-withdrawal]` |
| M11 | `cognitive_agent.py` | `if reflect_results and not withdrawn:` | `if reflect_results:` | `...keeps_its_reason` (4) |
| M12 | `cognitive_agent.py` | `WITHDRAWN_MARKER in text and not _action_markers_in(text)` | `WITHDRAWN_MARKER in text` | `...draft_is_kept...[silenced-block-beside-a-withdrawal]` |
| M13 | `cognitive_agent.py` | `_action_markers_in(str(draft)), _action_markers_in(str(llm_output)),` | `[], [],` | `test_one_line_says...` |
| M14 | `src/probos/proactive.py` | `limit=20, since=0.0)` | `limit=20, since=None)` | `...across_the_chain[reply]`, `test_a_reply_to_a_short_thread_id...` |
| M15 | `cognitive_agent.py` | `withdrawn = bool(decided) and _withdraws(draft)` | `withdrawn = _withdraws(draft)` | `...draft_is_kept...[unseeded-withdrawal]`, `[notification-withdrawal]` |
| M16 | `cognitive_agent.py` | `WITHDRAWN_MARKER in text and not _action_markers_in(text)` | `not _action_markers_in(text)` | `...draft_is_kept...[no-block]` |
| M17 | `cognitive_agent.py` | `text = rewrite if isinstance(rewrite, str) else ""` | `text = rewrite if isinstance(rewrite, str) else draft` | `...draft_is_kept...[no-text]` |
| M18 | `cognitive_agent.py` | `llm_output, tier_used = draft, compose_results[-1].tier_used` | `llm_output = draft` | `...draft_is_kept...[decided]`, `[no-text]`, `[block-beside-a-withdrawal]` |

### Focused groups (run on the base and on the head; record both counts)

1. The new file.
2. Decision and ledger: `test_bf934_s1*`, `test_bf934_s2*`, `test_bf934_s3*`, `test_bf976_withdrawal_ledger`, `test_bf1016_one_decision_per_think`, `test_bf1016_s2*`.
3. Compose: `test_ad651a_compose_billet`, `test_ad653_dynamic_register`, `test_bf213*`, `test_bf186*`, `test_ad632d*`, `test_ad644_phase1*`, `test_ad644_phase2*`, `test_ad645*`, `test_ad646b*`, `test_ad649*`, `test_ad650*`, `test_ad1347_s2*`, `test_ad1347_s4*`, `test_bf1020_s2*`, `test_ad1421_s3*`.
4. Evaluate, reflect, routing: `test_ad632e*`, `test_ad639*`, `test_ad643a*`, `test_ad696*`, `test_bf185*`, `test_bf187*`, `test_bf204*`, `test_bf206*`, `test_bf922*`, `test_ad1270*`, `test_bf1062_s3b*`, `test_bf1062_s4*`, `test_bf1065*`, `test_bf1078*`.
5. Extraction: `test_proactive_quality`, `test_ad437*`, `test_bf201*`, `test_bf237*`, `test_recreation_channels`.
6. Inventories keyed by name: `test_ad1343*`, `test_ad1346*`, `test_ad1302*`, `test_ad1428*`, `test_ad1156*`, `test_bf791*`.
7. Ledger (commit 2): `test_ad1184_ad_ledger`.

**Existing tests that pin what moves, none needing an edit:** `test_bf934_s1_decision_routing.py` 147-190 (the AD-651a paragraph and `decision_billet`'s text) and `test_bf976_withdrawal_ledger.py` 226-231 (the withdrawal sentence) hold because `decision_billet`'s output is the same string. `test_proactive_quality.py` 182-202 (the short id) mocks the call and asserts no `since`. An existing test that does need an edit is a hard stop.

### Reviewer's checklist (properties to verify)

1. `decision_billet` returns the same string as the base for every set in its tests.
2. The AD-651a paragraph is byte-identical and follows the billet.
3. The billet writes only constants of `action_billets.py`.
4. A decision outside `_COMPOSE_TAGS` leaves the prompt byte-identical.
5. BF-191 and BF-204 still stop every output, a withdrawal included.
6. A draft kept for its block has already passed EVALUATE: the block check runs after the suppress check. A withdrawal kept against a model's suppress verdict carries no block, and the proactive loop settles it before extraction.
7. `withdrawn` and the block check act only on a seeded `proactive_think` with a decision. An unseeded chain and a notification return REFLECT's output, for a withdrawal draft too.
8. The new log line holds no model text.
9. `proactive.py` 3137 is unchanged.
10. When `withdrawn` is true, REFLECT's text is not read.

## 8. Live check (the orchestrator, after the next restart)

Record the merge commit and the boot time. Collect at least 30 chain thinks. Then run `recount_1016.py --from <boot UTC>` on a fresh copy of the vessel's data and join on `intent_id` to the lines that start `BF-1016: think`.

**Compare**

| Count | Before | After |
|---|---|---|
| Chain thinks with a drop | 26 of 32 | read |
| By action: notebook, reply, DM, post | 17 of 26, 11 of 12, 3 of 14, 0 of 10 | read |
| Single-call thinks with a drop (control) | 1 of 20 | read |

**Put each remaining chain drop in one class.** Read the ledger row first: `by_design`, `withdrawn` and `no_response` settle the class. The log line decides only the rows left over.

| Class | How it is read | Meaning |
|---|---|---|
| not in the draft | tag absent from "the draft carries" | COMPOSE did not obey: C1 remains |
| lost after the draft | in the draft, absent from the output | C2 remains; should not occur |
| refused by the extractor | in the output, reason `no_block_executed` | a gate, or an id not found |
| declined by design | the row has `by_design` | explained |
| `withdrawn` | the row's reason | explained |
| `no_response` | the row's reason; a BF-206 line marks EVALUATE | silence by a step |

- **Success:** drops that are neither `withdrawn` nor by design fall to 10% of chain thinks or fewer.
- **Failure:** "not in the draft" holds for half of the chain thinks or more. The text did not work; do not add more text before reading the class counts.
- **Between:** report the largest class; it names the next step.

A think whose AD-643b re-reflect replaced the text is judged by the ledger, because the line is written before that step.

**#1673 acceptance 5.** This recount answers "intended against posted, by path" for notebooks, replies and DMs over a day or more of normal operation. It answers proposals only if the window declares enough of them; if fewer than five, say so and leave that half open. As recorded on #1673, count only the latest declared row for each agent, action and correlation id, report `withdrawn` apart, and list `[Proposal]` threads with no declared row.

**Tell the crew**, through the usual notice after the restart: the earlier count of 18 of 67 lost decisions was not mainly the double analysis. The writing step was not told what had been decided, a later step could drop a block, and a reply that used the short thread id never arrived. The step now receives the decision, and a decision can be withdrawn with a reason.

## 9. Trackers (commit 2)

Two commits: (1) source, test and this contract; (2) trackers and the regenerated ledger pair, which record line numbers of the final tree.

**`PROGRESS.md`**, directly after the `# ProbOS Progress` heading:

```
**BF-1016 S3 (2026-12-28), #1907 -- open until the live recount: the chain's compose step carries the decision.**
- **Why.** After slices 1 and 2, 26 of 32 chain thinks still dropped a decided action (the single call: 1 of 20). COMPOSE was told the decision only for a proposal; REFLECT's rewrite replaced the draft unchecked; a reply to a short thread id never found its thread (`since=None` in a `created_at > ?` query).
- **Change.** `compose_billet` gives COMPOSE the decision, the notebook and reply formats and the withdrawal line, from the lines the single call uses. A REFLECT rewrite that loses a decided block is discarded for the draft. A draft that withdraws the decision and carries no block stands as written. The short-id lookup passes 0.0.
- **Record.** One INFO line per decided chain think says which blocks the draft and the output carried.
- **Next.** After a restart on the merged main: the recount in Section 8 of the contract, against 26 of 32; it also answers #1673's acceptance 5 for notebooks, replies and DMs.
- **Contract.** `prompts/bf-1016-s3-the-chain-compose-carries-the-decision.md`. Tests: `tests/test_bf1016_s3_the_chain_compose_carries_the_decision.py`.
```

**`DECISIONS.md`**, directly under `## Era V`:

```
### #1907 S3 -- BF-1016: a decided block outlives the chain's self-critique (2026-12-28, #1907)
- **REFLECT may silence a draft, not quietly drop part of it.** On a proactive think, a rewrite that loses a decided block is discarded and the draft kept, as BF-934 already does for the re-reflect. The cost is REFLECT's other edits.
- **A withdrawal is decided once, from COMPOSE's draft.** On a decided proactive think, a draft that withdraws and carries no block posts nothing, so a suppress verdict or a rewrite could only erase or change its reason; neither replaces it. REFLECT's text is not compared with it. The two deterministic checks still apply.
- **One source for the decision's text.** COMPOSE and the single call share the lines in `action_billets.py`; the proposal paragraph stays where AD-651a put it.
```

**Ledger.** Regenerate: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`. Check: the same with `--check`. It is expected to move line numbers in `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md` and no count.

**Repository checks**

| Check | Touched? | Why |
|---|---|---|
| `gen_ad_ledger.py --check` | yes, commit 2 | the tracker lines move |
| `compileall` | runs over the changed files | expected to pass |
| `gen_config_reference.py`, `check_config_facade.py`, `check_config_profiles.py` | no | no configuration field, reader or profile changes |
| `check_store_registry.py` | no | no store, table or file is added |
| `check_seam_contracts.py`, `check_architecture_principles.py` | run them | one new import, between two `cognitive` modules, of a module that imports only the standard library |

## 10. Text for GitHub

**Pull request paragraph**

> BF-1016 slice 3 (#1907; #1673 acceptance 5). On the chain path a think could decide a notebook entry, a reply or a DM and lose it in three places: the writing step was told the decision only for a proposal, the self-critique step could rewrite the draft without the block, and a reply that used the short thread id never found its thread. The writing step now receives the decision and the formats from the same source as the single call. A rewrite that loses a decided block is discarded in favour of the draft, and a withdrawal with no block beside it reaches the ledger as the writing step wrote it. The self-critique may still silence any other draft, and the two deterministic output checks still stop any output. The short id now reaches its thread. One log line per think says which blocks the draft and the output carried. Tests run the whole path, from decision to ledger. They use a stub model, so whether the live models follow the text is shown only by the vessel's next run.

**Issue text for #1907 (post after the merge; the issue stays open for the recount)**

> Slice 3 is merged. What changed: the chain's writing step is told what the triage decided and how to write it; a rewrite cannot silently lose a decided block; a withdrawal keeps its reason; a reply to a short thread id arrives; a log line shows where a block was lost. What was proven: with a stub model, a decided notebook entry, reply and DM each go from decision to execution with no drop in the ledger, and the same tests show the drop on the code before this slice. What only the vessel's next run shows: whether the live models follow the text. After the restart I will repeat the recount over at least 30 chain thinks and compare it with 26 of 32 on the chain and 1 of 20 on the single call, with each remaining drop put in a named class. The same recount answers acceptance 5 of #1673 for notebooks, replies and DMs, and for proposals if enough are declared.

**Final text for #1907 (post with the recount, if it meets Section 8's success line)**

> Recount after slice 3, from boot at BOOT_TIME on COMMIT: DROPS of THINKS chain thinks dropped a decided action, against 26 of 32 before; the single call dropped SINGLE_DROPS of SINGLE_THINKS, against 1 of 20. Remaining chain drops by class: CLASS_COUNTS. The done-when of this issue is met.

## 11. Builder milestones and acceptance

1. Copy the test file onto the base; record the red and green readings.
2. Apply Sections 1 to 4; run group 1, then groups 2 to 6.
3. Run the mutation table with its control.
4. Commit 1. Then trackers, ledger, group 7, commit 2.

**Host time.** No measurement exists for this set. Record the wall time of groups 1 to 7 and of the 18 mutants as a reading; the mutants run one small file each.

**Acceptance criteria**
- [ ] The 15 red nodes fail on the base at the assertions named; all 29 pass on the head.
- [ ] Every mutant turns its named nodes red; the control is green.
- [ ] Groups 2 to 6 have the same counts on base and head.
- [ ] No existing test is edited.
- [ ] The ledger check passes after commit 2.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Verified Against Codebase (2026-12-28)

By Read or Grep on `G:\tmp\gatewt-ad1351s2ad1333s1` (`8f181a835`). `git diff --stat 8f181a835 2c9d62f94 -- src tests` prints nothing, so the lines are those of the base.

| File | Lines | What stands there |
|---|---|---|
| `action_billets.py` | 7, 29, 38, 40-44, 47, 68, 84-90, 94, 97 | the docstring's last sentence, the constants, `decision_billet`, each SEARCH text |
| `sub_tasks/compose.py` | 19, 240, 258, 276, 286, 293, 294-309, 408, 423, 586 | the import, the builder, the duty and free-form framing, `intended`, AD-651a, the brief, `composer_world_text` |
| `sub_tasks/evaluate.py` | 261, 477-497, 504, 533, 555, 653-658 | the prompt's first words, the deterministic check, the bypasses, the model verdict (no `rejection_reason`) |
| `output_grounding.py` | 24, 31, 52-60 | the id pattern, the threshold of 2, `rejection_reason` in the result |
| `sub_tasks/reflect.py` | 210, 227-231, 244, 253-258, 401-415, 421-491, 563-575 | the prompt, the draft's place in it, the suppress rule, the bypasses, the replacement |
| `cognitive_agent.py` | 16, 36, 37, 62, 469-492, 495 | `Sequence`, `intended_tags`, the billet import, `decided_actions`, the markers, `_actions_lost`, the anchor of 3b |
| `cognitive_agent.py` | 6413-6428, 6493, 6556-6581, 6593-6598, 6608 | the trust band, `seeds`, the suppress check, the REFLECT and COMPOSE branches (the first line of 3d's SEARCH stands once in the file), the anchor of 3e |
| `cognitive_agent.py` | 6810, 6831-6841, 6848, 6904-6906, 7024-7030, 12095 | the routing, `record_declared`, phase 2a, the re-reflect guard, the single call's billet |
| `proactive.py` | 1547-1549, 1623-1627, 1708-1711, 3137, 4201-4221, 4251-4254, 4394 | the silence gate, the settlement, the post, the two `since=None`, the reply path |
| `ward_room/threads.py` | 460-464, 482-487, 574 | `created_at > ?`, `thread_id` in both item kinds, `uuid4` ids |
| `sub_task.py` | 73-101, 117, 131-137 | the dataclasses, `decided_actions` |
| `action_accounting.py` | 53, 60, 70-103, 106, 127 | the reasons, `intended_tags`, the `withdrawal` key, the rows |
| `tests/bf934_world.py` | 38, 72-85, 180-232 | `DECIDED`, `Analysis`, `crew`, `thinker`, `observation`, `think`, `threads` |

**Not verified here:** any test result, and the texts the crew actually posted in the window.

### Absence verified (2026-12-28)

| Claim | Search on that tree | Found | Holds |
|---|---|---|---|
| One function builds the proactive compose prompt | `_build_proactive_compose_prompt` in `*.py` | `compose.py` 240 and the mode table at 614; the rest are tests | yes |
| No other reader of `decided_actions` | `decided_actions\(` in `*.py` | `sub_task.py` 117; `cognitive_agent.py` 6262; `compose.py` 48, 148, 293; one test file | yes |
| `decision_billet` has one caller | `decision_billet` in `*.py` | `cognitive_agent.py` 12095; the rest are its module and tests | yes |
| No test pins "Refer to your standing orders" | that phrase in `*.py` | `compose.py` 286 only | yes |
| The new names are free | `REPLY_FORMAT\|compose_billet\|_decision_lost\|_withdraws\b` in `*.py` | none | yes |
| `withdrawn` is a free name in the module 3c changes | `\bwithdrawn\b` in `cognitive_agent.py` | none | yes |
| One branch turns REFLECT's result into a chain's output, apart from the re-reflect | `if reflect_results\|elif compose_results` in `*.py` | `cognitive_agent.py` 6593, 6596; `test_ad632e_evaluate_reflect.py` 566-605, which holds its own copy of the branch | yes |
| No test pins the source text of the chain's two checks | `eval_r\b\|reflect_results\b\|evaluate_results\b` in `tests/`, and `getsource` of `_execute_sub_task_chain` | the local copies in `test_ad632e_evaluate_reflect.py`; `test_bf688_chain_priority_inheritance.py` 125, which asserts only the priority lines | yes |
| One of the three chain calls passes seeds | `_execute_sub_task_chain\(` in `src/` | `cognitive_agent.py` 4122 and 6823 without, 6904 with; 6434 is the definition | yes |
| Only the deterministic check puts `rejection_reason` in an EVALUATE result | `rejection_reason` in `src/probos/` | `output_grounding.py` 59, and the reader in `cognitive_agent.py`; every other hit belongs to a procedure, an event or a fallback record | yes |
| No test pins `since=None` for the Ward Room | `since=None\|since is None` in `tests/` | eight lines in six files, none of them a Ward Room read | yes |
| `proactive.py` passes `since=None` in two places | `since=None` in that file | 3137, 4213 | yes |
| The standing orders do not teach the withdrawal line | `WITHDRAWN` in `config/` | none | yes |

## 13. Prior art and blind spots

**Internal.** BF-934's re-reflect guard and `_actions_lost` are reused. BF-976's withdrawal line is reused.

**External** (two searches). No source found tests a deterministic check that a self-revision keeps a required block.

| Source | Decision |
|---|---|
| [Lost in the Middle](https://arxiv.org/abs/2307.03172v3): position in a long context changes use of retrieved evidence | A plausible reason to put the format beside the decision; it is not evidence about format instructions |
| [LLM amplifies self-bias in self-refinement](https://arxiv.org/pdf/2402.11436) | Supports a decision in code over another instruction to REFLECT |
| [Let Me Speak Freely?](https://arxiv.org/html/2408.02442v3): strict output formats can cost quality | Considered: the free text stays free; no structured output is imposed |

`docs/research/reference-projects.md` needs no row change: no listed project was examined.

**Blind spots, considered and deferred** (for the orchestrator to record if wanted): `_is_similar_to_recent_posts` compares against nothing because of its `since=None`; a refused reply is logged only at DEBUG, so the ledger cannot name the gate; a chain that fails gives the single call no text for a reply-only or DM-only decision.
