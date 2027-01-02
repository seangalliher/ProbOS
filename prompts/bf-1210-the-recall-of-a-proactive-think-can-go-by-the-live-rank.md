# BF-1210: the recall of a proactive think can go by the live rank

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02, repair round 2, after the whole review of round 1
**What round 2 changed:** findings 1 to 8 of that review. The promise is one recall tier with a direct message, not one call (1); the cost counts the memories of the last four hours (2); the trial reads a window of time (3); the rate of thinks is derived (4); the one test that holds a k is named (5); R1 is injected-only (6); a value in T-1 that nothing reads is gone (7); the setting's text names the attribute (8).
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2165, its Part A, group A1, the one line K3. The issue stays open; this change ticks that line.
**Dependencies:** AD-1457 and AD-1458 under it. AD-1459 and AD-1460 may be under it: no block needs them, and each SEARCH text stands once with them and without them (section 13 names the three trees). **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid, a line of AD-1460's tree.
**Number:** BF-1210, reserved to this lane by the orchestrator (section 14). No AD number is needed.
**Kind:** one slice. Two changed source files, two generated documents, one new and two changed test files. One new setting; at its default nothing changes. No dependency, table, route or model call. **Size:** 4 edit blocks, 2 tracker blocks, 1 new file (7 test functions, 16 cases).

Design: holds: the live trust score is already a parameter of the function that recalls (`_gather_context(agent, trust_score)`), so the live rank needs no new read, and one setting keeps today's recall until its cost has been seen. What `live` promises is the recall tier of a direct message (2.2), which the changed lines give; it does not promise each number of that call.

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

How much an agent recalls depends on its recall tier: the highest of its rank, the clearance of its post and the Captain's grants. For a proactive think, `ProactiveCognitiveLoop._gather_context` reads the rank with `getattr(agent, 'rank', None)` (`src/probos/proactive.py:2285`). No code sets that attribute, so the rank never counts there. A surgeon with trust 0.9 recalls at the tier `enhanced` in each proactive think, and at `oracle` when the Captain writes to it.

**K3 is still as the issue describes it.** The same defect was repaired for the direct path in May 2026 (BF-263) and for the chain's look-up gate in December (BF-1065). The proactive copy was left alone on purpose, because the repair changes what each proactive think recalls.

## 2. Decisions

### 2.1 The live rank is there already

The cycle (`_run_cycle`) reads the score from the trust network, makes the rank of it to ask whether the member may think at all, and passes both on (`:1414-1416`, `:1465`). `_think_for_agent` passes the score to `_gather_context` (`:1636`), its one call in `src/`. So the block that recalls has the score as a parameter. `Rank.from_trust(trust_score)` is arithmetic: no store, no look-up, and the same rank that the think itself is told (`"rank": rank.value`).

**Three copies compute the tier of a recall or a look-up:**

| Copy | The rank it takes |
|---|---|
| `_gather_context` in `src/probos/proactive.py` | the attribute that nobody sets. **Changed here** |
| `_recall_relevant_memories` in `src/probos/cognitive/cognitive_agent.py:12466-12479` | the live one, the attribute as a fallback (BF-263) |
| the preparation of the routed chain, same file, `:6800-6819` | the live one, from `_skill_standing` (BF-1065) |

Two more places ask for a tier for another purpose, the edges of the knowledge graph and clinical data. The first reads the same attribute, but no caller was found that asks it for a member (9a); the second asks the ACM and was not judged here.

### 2.2 What the live rank changes

| Trust | Rank | Tier by rank | k | Budget (characters of input) | Most memories of the weighted recall | Quality floors |
|---|---|---|---|---|---|---|
| under 0.5 | Ensign | `basic` | 3 | 1,500 | 3 | none. An Ensign has no proactive think |
| 0.5 | Lieutenant | `enhanced` | 5 | 4,000 | 10 | 0.35 and 0.40 |
| 0.7 | Commander | `full` | 8 | 6,000 | 16 | 0.35 and 0.40 |
| 0.85 | Senior | `oracle` | 10 | 8,000 | 20 | **none**, and the gate on anchors is 0.2 and not 0.3 |

"Most memories" is twice k, the cap of `recall_weighted` on its own result. It is not the cap of the prompt (see the cost). Today a member without a higher post or grant has the row of the Lieutenant. So in the loop the live rank can raise the tier and cannot lower it. The tier sets what is asked, not how many memories come back.

**What a think then shares with a direct message, and what not.** With `live` both take the rank of the live trust and combine it with the post and the grants by one rule, so at one trust they have **one tier**. Both take their budget, their floors and their gate on anchors from it. A proactive think also takes its k from it, always. A direct message does not always: with question-adaptive retrieval on, as in `config/system.yaml`, the weighted recall asks with k 5 for a factual question and with k 10 for a causal one at every tier, and with the tier's k for a question about time or people. The proactive path has no such step, and this change adds none. Where another text here compares a think with a direct message, it means this paragraph.

**Who can gain.** Of the 16 members that the default organization puts in posts, three have the clearance ORACLE (first officer, counselor, yeoman) and gain nothing. Four chiefs have FULL and gain as a Senior. Nine have ENHANCED and gain as a Commander or a Senior.

**The cost, at the tracked numbers.**

- **For one prompt, bounded by the code.** The query of a proactive think has the word "recent" in it. So each think first looks up at most 10 of the member's memories of the last four hours, at every one of these tiers. The weighted recall comes after that, and each of its memories that is not there yet is added to those, with no cap and no budget on the merged list. A prompt thus has at most 20 memories at `enhanced`, 26 at `full` and 30 at `oracle`. The look-up of the last four hours does not depend on the tier, so the setting can add no more than the weighted recall itself: **at most 16 memories for a Commander and 20 for a Senior.** A memory shows at most 510 characters of text, so these are at most 8,160 and 10,200 characters. Each has a header line too, and perhaps a line on its source; those lines were not counted.
- **For one prompt, estimated.** At four characters to a token, a rule of thumb, that text is about 2,000 and 2,550 tokens, without the other lines. The real number can be much lower: a memory that both look-ups find is shown once, the weighted recall of today is replaced and not added to, and the budget, which counts the whole input text of the weighted memories, stops that recall before its cap when they are long. A chain shows its memories twice, to ANALYZE and to COMPOSE, so there it is twice as much.
- **For one hour, estimated.** The interval of 120 s alone would give 30 thinks an hour. That is arithmetic on the interval and too high: the wait comes after the cycle, and the cycle itself waits between the members that think. With 16 members that all think, that is 15 waits of 7.5 s, so 232.5 s for one round, or about 15.5 thinks an hour for each. The time of the model and the cooldown after a post (300 s) lower it. No live rate was measured. The hourly cap on tokens (`llm_rate.per_agent_hourly_token_cap`) is 0 in the tracked configuration, which means none.
- **Not bounded here:** how many of the 13 are Commanders or Seniors now. That is live data, which I did not read.

**Three effects beside the tokens.**

- A Senior's recall has no quality floor, so weak memories come in with the good ones. The query of a proactive think is the same each time (the agent's type and "recent duty observations"), so this matters more here than in a direct message.
- Each memory that is recalled is recorded as used (`record_batch_access`), and that record takes part in what a dream prunes. This stays when the setting goes back.
- A receipt counts more memories, where receipts are on and AD-1459 is in the tree.

No privacy border moves: the recall stays in the member's own memories, and the block uses the tier only for the numbers above, not for the Oracle.

### 2.3 The options, ranked

| Option | Correct | Safe and in cost | Back out | Ruling |
|---|---|---|---|---|
| **B. The live rank behind a setting; the default is today's recall** | when on, the same tier as the direct path (2.2) | nothing is spent until the Captain sets it; the two attention ceilings that could hold it (AD-1395) are not built | one word in the configuration | **chosen** |
| A. The live rank at once | the same | up to 13 members can pay more in each proactive think from the next start on, and nobody has measured what it is worth | a revert | second. It is what B becomes if the trial is good |
| D. The live rank, but `full` at most | a rule that neither other path has | cheaper, and it keeps the quality floors | as B | not now. It can be a third word of the setting, if a trial shows that `oracle` brings weak memories |
| C. Only k, or only the budget | neither path asks so, and with only k the budget still cuts | cheaper | as B | rejected |
| E. B, and the k of a question's kind too, so that both calls are equal | a rule made for questions, on a query that is none: the step would call a surgeon's query factual and ask with k 5 at every tier, and would keep the tier's k for each type with the word "officer" in it | a lower k for some, and more code | as B | rejected |

B needs no decision of the Captain to be merged: its default preserves the behaviour, no control is weakened, and it goes back by a setting. **To switch it on is the Captain's,** because it spends more tokens.

**Why a word and not a flag:** D is a plausible third value. And the words avoid `off`, which YAML reads as false.

### 2.4 The rule (the full statement; other texts name only the act)

The setting `proactive_cognitive.recall_rank` is `unranked` (the default) or `live`.

- **`unranked`:** the rank is the agent's `rank` attribute, as before. A loop without a configuration does the same.
- **`live`:** the rank is that of the trust score with which the think runs. An attribute does not count.

In both, the clearance of the post and the grants are read as before, and the highest of the three wins.

### 2.5 What is left, and rejected

- **One helper for the three copies** is the second half of K3's direction and is **not** in this slice. It would edit `cognitive_agent.py`, which the whole stack edits, for no change in behaviour. It becomes small when `live` is the only rule: then all three are "rank of the live score, post, grants" and one function in `earned_agency.py` can take the three values. While two rules exist, a shared helper would need the setting as an argument.
- **A read of the trust network in the block** (as the direct path does): a second read of a number that the block was given, which could differ from the rank that the think is told.
- **A log line for each raised recall:** the receipts and the journal have the counts.

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1, S-2, T-1 to T-3 and the two generated documents, subject `BF-1210: the recall of a proactive think can go by the live rank (#2165)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2165.`

**Generated documents of C1, each once, in this order, after the blocks are applied and the new file is staged; then stage both:**

1. `PY scripts/gen_config_reference.py`. Expected: one new row, `recall_rank`.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: the new field and digests.

**Text that the stack and this contract both touch.** The blocks do not overlap.

| File | AD-1457 to AD-1460 | Here |
|---|---|---|
| `src/probos/proactive.py` | AD-1458 and AD-1459: `_think_for_agent` and the parts of `_gather_context` for the Ward Room, the alerts and the events | two lines of the memory part of `_gather_context`, which none of them changed |
| `src/probos/config.py` | AD-1457 and AD-1459: words in the description of `perception_receipts_enabled` | a new field below it; S-1's SEARCH has the brackets after that description and no word of it |
| `tests/test_ad1270e1_config_facade.py` | AD-1458: the count 1951; AD-1460: the same line, 1952 | the end of that line, which both left (T-3) |
| `tests/test_ad1152_agentic_correlation.py` | AD-1458 and AD-1460: a line each, elsewhere | below the line of AD-1454 |
| `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`, both trackers, the ledger pair | each | generate again on the final base |

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; a change in a generated document that this section does not name.

### S-1: `src/probos/config.py` (1 block)

S-1.1, the setting, as the last field of `ProactiveCognitiveConfig` (`:3318`).

SEARCH:
```python
        ),
    )


class ProactiveScanConfig(BaseModel):
```
REPLACE:
```python
        ),
    )
    recall_rank: Literal["unranked", "live"] = Field(
        default="unranked",
        description=(
            "BF-1210: whether a crew member's rank counts for how much it recalls for a proactive think. unranked: the "
            "rank is the agent's rank attribute, as before. Normally there is none, and the recall tier is then "
            "enhanced, or higher by the clearance of its post or a grant of the Captain. live: the rank is that of "
            "its trust at that think, as it is for the tier of a direct message. It gives full for a Commander and "
            "oracle for a Senior (the numbers are in memory.recall_tiers), and the highest of rank, post and "
            "grant wins. A higher tier can put more memories into the prompt of each proactive think of that member. "
            "It adds no model call."
        ),
    )


class ProactiveScanConfig(BaseModel):
```

### S-2: `src/probos/proactive.py` (1 block)

S-2.1, the rank of the recall (`:2284`).

SEARCH:
```python
                from probos.cognitive.episodic import resolve_recall_tier_params
                _rank = getattr(agent, 'rank', None)
                _billet_clearance = resolve_billet_clearance(
```
REPLACE:
```python
                from probos.cognitive.episodic import resolve_recall_tier_params
                _rank = getattr(agent, 'rank', None)
                if self._config is not None and self._config.recall_rank == "live":  # BF-1210 (#2165)
                    _rank = Rank.from_trust(trust_score)  # as CognitiveAgent._recall_relevant_memories has it (BF-263)
                _billet_clearance = resolve_billet_clearance(
```

### T-1: new file `tests/test_bf1210_proactive_recall_by_live_rank.py`

```python
"""BF-1210 (#2165, K3): with ``recall_rank: live`` a proactive think recalls by the rank of the member's trust.

The members have their posts of the default organization, through the real ontology. The memory is a stand-in that
returns as many episodes as it is asked for, so what it was asked and what reaches the agent can both be read.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from probos.config import ProactiveCognitiveConfig, SystemConfig
from probos.crew_profile import Rank
from probos.ontology import VesselOntologyService
from probos.proactive import ProactiveCognitiveLoop
from probos.types import Episode, IntentMessage, IntentResult, RecallScore
from tests.test_bf1020_s3_episode_sources import _Recaller
from tests.test_proactive import _make_loop, _make_mock_agent, _make_mock_runtime

_ONTOLOGY = Path(__file__).parents[1] / "config" / "ontology"
_ENHANCED, _FULL, _ORACLE = (5, 4000), (8, 6000), (10, 8000)  # k and the budget of a tier
_LIVE = ProactiveCognitiveConfig(recall_rank="live")

#: What a tier says to the memory. The other arguments of the call say who asks and what for.
_TIER_KEYS = (
    "k", "context_budget", "anchor_confidence_gate", "composite_score_floor", "max_recall_episodes",
    "recall_quality_floor",
)


async def _remembers(_agent_id: str, _query: str, *, k: int, **_asked_too: Any) -> list[RecallScore]:
    return [
        RecallScore(episode=Episode(id=f"ep-{n}", user_input=f"memory {n}"), composite_score=0.5) for n in range(k)
    ]


async def _ship(tmp_path: Path, agent_type: str, trust: float) -> SimpleNamespace:
    """One member at its post in the default organization, with the trust that it has now."""
    shutil.copytree(_ONTOLOGY, tmp_path / "ontology")
    ontology = VesselOntologyService(tmp_path / "ontology", data_dir=tmp_path / "ontology-data")
    await ontology.initialize()
    agent = _make_mock_agent(agent_type, f"{agent_type}-1")
    rt = _make_mock_runtime(agents=[agent], trust_scores={agent.id: trust})
    rt.ontology = ontology
    rt.config.memory = SystemConfig().memory
    rt.episodic_memory.count_for_agent = AsyncMock(return_value=50)
    rt.episodic_memory.recall_weighted = AsyncMock(side_effect=_remembers)
    post = ontology.get_post_for_agent(agent_type)
    assert post is not None
    return SimpleNamespace(agent=agent, rt=rt, clearance=post.clearance)


def _loop(ship: SimpleNamespace, config: ProactiveCognitiveConfig | None) -> ProactiveCognitiveLoop:
    loop = _make_loop()
    if config is not None:
        loop.set_config(config)
    loop.set_runtime(ship.rt)
    return loop


def _asked(ship: SimpleNamespace) -> dict[str, Any]:
    """What the one recall since the last reset asked the memory for."""
    recall = ship.rt.episodic_memory.recall_weighted
    recall.assert_awaited_once()
    return {key: recall.await_args.kwargs[key] for key in _TIER_KEYS}


async def _direct_message(ship: SimpleNamespace) -> None:
    """The same member, memory, posts and trust through the real recall of a direct message."""
    config = SystemConfig()
    config.question_adaptive.enabled = False  # its strategies bring a k of their own; compared is the tier's
    agent: Any = _Recaller.__new__(_Recaller)
    agent.id, agent.sovereign_id, agent.agent_type = ship.agent.id, ship.agent.id, ship.agent.agent_type
    agent._runtime = SimpleNamespace(
        config=config, episodic_memory=ship.rt.episodic_memory, ontology=ship.rt.ontology, registry=None,
        trust_network=ship.rt.trust_network,
    )
    agent._question_classifier = agent._retrieval_strategy_selector = agent._spreading_activation = None
    intent = IntentMessage(intent="direct_message", params={"text": "Hello there."}, target_agent_id=agent.id)
    await agent._recall_relevant_memories(intent, {"intent": "direct_message", "params": intent.params})


# -- live --------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("agent_type", "clearance", "trust", "tier"),
    [
        pytest.param("surgeon", "ENHANCED", 0.55, _ENHANCED, id="lieutenant"),
        pytest.param("surgeon", "ENHANCED", 0.7, _FULL, id="commander"),
        pytest.param("surgeon", "ENHANCED", 0.9, _ORACLE, id="senior"),
        pytest.param("diagnostician", "FULL", 0.9, _ORACLE, id="chief-senior"),
        pytest.param("counselor", "ORACLE", 0.55, _ORACLE, id="post-above-rank"),
    ],
)
async def test_live_the_higher_of_rank_and_post_sets_the_recall(
    tmp_path: Path, agent_type: str, clearance: str, trust: float, tier: tuple[int, int],
) -> None:
    ship = await _ship(tmp_path, agent_type, trust)
    assert ship.clearance == clearance  # the premise
    context = await _loop(ship, _LIVE)._gather_context(ship.agent, trust)
    asked = _asked(ship)
    assert (asked["k"], asked["context_budget"]) == tier
    assert len(context["recent_memories"]) == tier[0]


@pytest.mark.parametrize("trust", [0.55, 0.7, 0.9], ids=["lieutenant", "commander", "senior"])
async def test_live_a_think_and_a_direct_message_recall_at_one_tier(tmp_path: Path, trust: float) -> None:
    ship = await _ship(tmp_path, "surgeon", trust)
    await _loop(ship, _LIVE)._gather_context(ship.agent, trust)
    proactive = _asked(ship)
    ship.rt.episodic_memory.recall_weighted.reset_mock()
    await _direct_message(ship)
    assert proactive == _asked(ship)


async def test_live_a_real_cycle_hands_the_agent_the_memories_of_its_rank(tmp_path: Path) -> None:
    """From the trust network, through the cycle and the think, to the intent that the agent gets."""
    ship = await _ship(tmp_path, "surgeon", 0.9)
    ship.agent.handle_intent.return_value = IntentResult(
        intent_id="x", agent_id=ship.agent.id, success=True, result="[NO_RESPONSE]",
    )
    await _loop(ship, _LIVE)._run_cycle()
    ship.agent.handle_intent.assert_awaited_once()
    params = ship.agent.handle_intent.await_args.args[0].params
    assert params["rank"] == Rank.SENIOR.value  # the premise
    assert len(params["context_parts"]["recent_memories"]) == _ORACLE[0]


async def test_live_an_ensign_still_has_no_proactive_think_and_no_recall(tmp_path: Path) -> None:
    """So the tier under today's, which an Ensign's rank would give, is not met in the loop."""
    ship = await _ship(tmp_path, "surgeon", 0.4)
    await _loop(ship, _LIVE)._run_cycle()
    ship.agent.handle_intent.assert_not_called()
    ship.rt.episodic_memory.recall_weighted.assert_not_called()
    ship.rt.episodic_memory.recall_for_agent.assert_not_called()


# -- unranked ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "config",
    [None, ProactiveCognitiveConfig(), ProactiveCognitiveConfig(recall_rank="unranked")],
    ids=["no-config", "default", "named"],
)
async def test_unranked_a_senior_recalls_as_before(tmp_path: Path, config: ProactiveCognitiveConfig | None) -> None:
    ship = await _ship(tmp_path, "surgeon", 0.9)
    context = await _loop(ship, config)._gather_context(ship.agent, 0.9)
    assert _asked(ship) == {
        "k": 5, "context_budget": 4000, "anchor_confidence_gate": 0.3, "composite_score_floor": 0.35,
        "max_recall_episodes": 0, "recall_quality_floor": 0.40,
    }
    assert len(context["recent_memories"]) == 5


@pytest.mark.parametrize(
    ("recall_rank", "tier"), [("unranked", _ORACLE), ("live", _ENHANCED)], ids=["unranked", "live"],
)
async def test_a_rank_attribute_counts_only_while_unranked(
    tmp_path: Path, recall_rank: Any, tier: tuple[int, int],
) -> None:
    """No code sets the attribute. Here the test does, on a member whose trust makes it a Lieutenant."""
    ship = await _ship(tmp_path, "surgeon", 0.55)
    ship.agent.rank = Rank.SENIOR
    await _loop(ship, ProactiveCognitiveConfig(recall_rank=recall_rank))._gather_context(ship.agent, 0.55)
    asked = _asked(ship)
    assert (asked["k"], asked["context_budget"]) == tier


def test_the_setting_takes_two_words_and_is_unranked_by_default() -> None:
    assert SystemConfig().proactive_cognitive.recall_rank == "unranked"
    loaded = SystemConfig.model_validate({"proactive_cognitive": {"recall_rank": "live"}})
    assert loaded.proactive_cognitive.recall_rank == "live"
    for value in ("off", "senior", "", False, True):
        with pytest.raises(ValidationError):
            ProactiveCognitiveConfig(recall_rank=value)  # type: ignore[arg-type]
```

### T-2: `tests/test_ad1152_agentic_correlation.py` (1 block)

T-2.1, `:298`. This test holds the dump of all defaults.

SEARCH:
```python
    assert config["proactive_cognitive"].pop("perception_receipts_enabled") is False
```
REPLACE:
```python
    assert config["proactive_cognitive"].pop("perception_receipts_enabled") is False
    # BF-1210 (#2165) adds the rank that a proactive recall goes by, after this capture. The default is as before.
    assert config["proactive_cognitive"].pop("recall_rank") == "unranked"
```

### T-3: `tests/test_ad1270e1_config_facade.py` (1 block)

T-3.1, `:1626`, **the end of the line** that counts all settings, from the two spaces before its comment. The number before it is 1951 without AD-1460 and 1952 with it, so the block adds one and does not name it.

SEARCH:
```python
  # AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
 + 1  # AD-1206 intentionally adds github_repository.
    # The one more is BF-1210 (#2165): ProactiveCognitiveConfig.recall_rank.
```

### 3.1 Trackers (C2)

#### Q-GK1: `PROGRESS.md` (above whatever entry is first)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**BF-1210 (YYYY-MM-DD), #2165 -- the recall of a proactive think can go by the live rank.** The line K3 of #2165; the issue stays open.
- **What was wrong.** A crew member's rank counted for how much it recalls in a direct message, and never in a proactive think, because that path read an attribute that no code sets.
- **Now.** With `proactive_cognitive.recall_rank: live` a proactive think takes its recall tier from the live rank, as a direct message does. The default, `unranked`, is the recall as it was.
- **For the Captain.** On, a Commander or a Senior whose post has a lower clearance can get more memories in each proactive prompt, which costs tokens.
- **Shown by.** `tests/test_bf1210_proactive_recall_by_live_rank.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1210 -- a proactive recall goes by the live rank only when the Captain sets it (YYYY-MM-DD, #2165)

**Decision.** The live rank comes from the trust score that the think already runs with. It counts behind `proactive_cognitive.recall_rank: live`; the default keeps the recall as it was.

**Why not at once.** A Commander or a Senior can then get more memories in the prompt of each proactive think, and a Senior's recall has no quality floor. No ceiling on attention is enforced yet (AD-1395), and nobody has measured what the memories are worth.

**Rejected.** Only k or only the budget: a third rule that no other path has. **Put off.** A cap at the full tier, as a third word of the setting, if a trial shows weak memories; one helper for the three copies of the tier, when one rule is left.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

Every run has `PROBOS_NATS_ENABLED` unset or `false`.

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | the base plus T-1's file | `PY -m pytest tests/test_bf1210_proactive_recall_by_live_rank.py -n 0 -q -rf` | 8 failed, 8 passed (section 5) |
| R2 | C1 | the same | 16 passed |
| R3 | C1 | `PY -m pytest tests/test_ad1152_agentic_correlation.py tests/test_ad1270e1_config_facade.py -n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |

**What each red case of R1 fails on first** (a reading; 3 + 2 + 1 + 1 + 1 = 8). The base ignores the unknown setting.

- **`test_live_the_higher_of_rank_and_post_sets_the_recall`:** `AssertionError` on k and budget. The cases `commander` and `senior` have (5, 4000); `chief-senior` has (8, 6000).
- **`test_live_a_think_and_a_direct_message_recall_at_one_tier`** (`commander`, `senior`): `AssertionError` on the two dictionaries; the proactive one has k 5.
- **`test_live_a_real_cycle_hands_the_agent_the_memories_of_its_rank`:** `AssertionError`, 5 memories for 10. The line marked "the premise" passes.
- **`test_a_rank_attribute_counts_only_while_unranked`** (`live`): `AssertionError`, (10, 8000) for (5, 4000).
- **`test_the_setting_takes_two_words_and_is_unranked_by_default`:** `AttributeError`.

A first failure of another kind, a failed line marked "the premise", a recall that was not awaited once, or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect. An exception inside the recall is swallowed by `_gather_context` and logged at debug, so run such a case again with `--log-level=DEBUG`.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_live_the_higher_of_rank_and_post_sets_the_recall` (`lieutenant`, `commander`, `senior`, `chief-senior`, `post-above-rank`) | 5 | `commander`, `senior`, `chief-senior` **red**, two green | 2.2, 2.4; the memories reach the context |
| `test_live_a_think_and_a_direct_message_recall_at_one_tier` (`lieutenant`, `commander`, `senior`) | 3 | `commander`, `senior` **red**, one green | the six numbers of the tier are those of the direct path, where question-adaptive retrieval is off so that the tier's k is seen (2.2) |
| `test_live_a_real_cycle_hands_the_agent_the_memories_of_its_rank` | 1 | **red** | the whole way from the trust network to the intent |
| `test_live_an_ensign_still_has_no_proactive_think_and_no_recall` | 1 | green | no tier is lowered in the loop |
| `test_unranked_a_senior_recalls_as_before` (`no-config`, `default`, `named`) | 3 | green | today's recall while unranked |
| `test_a_rank_attribute_counts_only_while_unranked` (`unranked`, `live`) | 2 | `live` **red**, one green | 2.4 |
| `test_the_setting_takes_two_words_and_is_unranked_by_default` | 1 | **red** | 2.3 |

Seven functions, 16 cases: 8 red and 8 green on the base.

**Existing tests that change:** T-2 and T-3. Each lists or counts all settings; no case goes.

**Checked and left:**

- **What existing tests expect of the proactive recall stays valid, because the default stays `unranked`.** One holds a k: `tests/test_proactive.py:523` asks that the fallback `recent_for_agent` is called with `k=5`. It stays as it is. Section 14 has the searches. The files `tests/test_ad590_composite_score_floor.py` and `tests/test_ad591_quality_aware_budget.py` read `proactive.py` as text and ask that the call passes its keywords; the call does not change.
- **No existing loop is `live`.** Grep over `tests/`: `set_config(` is called on a loop in two files (the real class in `tests/test_ad1441_s1_dream_credit_off_and_counted.py`, a `MagicMock` in `tests/test_graduated_zones.py`), and a loop's `_config` is otherwise None or a `MagicMock`, whose `recall_rank` is not that word. Where a test makes a loop by `__new__` without `_config` and then gathers (`tests/test_proactive.py`, and the slices 1 and 2 of BF-1020), the runtime has no memory, so the block does not run.
- The tier itself: `tests/test_ad620_clearance_model.py`, `tests/test_ad622_clearance_grants.py`, `tests/test_memory_architecture.py`. No function of `earned_agency.py` or `episodic.py` changes.
- `tests/test_ad1185_config_profiles.py` lists flags that are true or false; this setting is a word.

**What is not tested:** the hand-over of the setting at the start of the ship (`startup/finalize.py:4921` passes `config.proactive_cognitive` to the loop, by reading); a real memory with weak episodes; the merge with the memories of the last four hours, which this change leaves alone (T-1's memory gives no list for that look-up); the k of a direct question while question-adaptive retrieval is on; what a model does with more memories; the tokens of a think.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/proactive.py` | `self._config.recall_rank == "live"` | `self._config.recall_rank != "live"` | `test_live_the_higher_of_rank_and_post_sets_the_recall` (`commander`, `senior`, `chief-senior`), `test_live_a_think_and_a_direct_message_recall_at_one_tier` (`commander`, `senior`), `test_live_a_real_cycle_hands_the_agent_the_memories_of_its_rank`, `test_unranked_a_senior_recalls_as_before` (`default`, `named`), `test_a_rank_attribute_counts_only_while_unranked` |
| M2 | `src/probos/proactive.py` | `Rank.from_trust(trust_score)  # as Cog` | `Rank.SENIOR  # as Cog` | `test_live_the_higher_of_rank_and_post_sets_the_recall` (`lieutenant`, `commander`), `test_live_a_think_and_a_direct_message_recall_at_one_tier` (`lieutenant`, `commander`), `test_a_rank_attribute_counts_only_while_unranked` (`live`) |
| M3 | `src/probos/proactive.py` | `self._config is not None and self._config.recall_rank` | `self._config.recall_rank` | `test_unranked_a_senior_recalls_as_before` (`no-config`) |
| M4 | `src/probos/proactive.py` | `_rank = Rank.from_trust(` | `_rank = _rank or Rank.from_trust(` | `test_a_rank_attribute_counts_only_while_unranked` (`live`) |
| M5 | `src/probos/config.py` | `default="unranked",` | `default="live",` | `test_unranked_a_senior_recalls_as_before` (`default`), `test_the_setting_takes_two_words_and_is_unranked_by_default` |
| M6 | `src/probos/config.py` | `recall_rank: Literal["unranked", "live"]` | `recall_rank: str` | `test_the_setting_takes_two_words_and_is_unranked_by_default` |
| control | `src/probos/proactive.py` | `# BF-1210 (#2165)` | `# BF-1210 (#2165), K3` | `none` |

Six mutants and the control; no two share an Old text. M1, M3 and the control share a line, as do M2 and M4; each runs alone. In M3 the exception is swallowed and the memory is not asked at all. The Red column is a reading: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the two source files and T-1's file.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the change and the proactive recall | `test_bf1210_proactive_recall_by_live_rank`, `test_proactive`, `test_ad1427_s2b3_episode_citations`, `test_bf1020_s3_episode_sources`, `test_ad657_trace_exemplars`, `test_bf923_episodic_recall_callers`, `test_ad590_composite_score_floor`, `test_ad591_quality_aware_budget` |
| G2 the tiers and the other two copies | `test_ad620_clearance_model`, `test_ad622_clearance_grants`, `test_ad619_counselor_awareness`, `test_memory_architecture`, `test_bf1065_routed_chain_standing_and_skill_data`, `test_bf984_recall_gate_coverage` |
| G3 the setting | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers` |
| G4 the proactive think and its receipts | `test_ad1438_ward_room_read_shadow`, `test_bf1174_saved_read_position`, `test_ad1444_context_ages`, `test_ad1454_perception_receipts`, `test_ad1457_turn_receipts`, `test_ad1458_reply_check` |
| G5 scans of the whole tree | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1343_seam_registry`, `test_ad1428_s2_credit_census`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad1448_store_trace_report`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the choice covers.** Grep over `tests/` of AD-1460's tree, by name: `_gather_context\(` (25 files; G1 has those whose memory returns something that the test then reads, and G4 those on the receipts and ages), `effective_recall_tier|resolve_recall_tier_params|recall_tier_from_rank` (G2), `ProactiveCognitiveConfig|ward_room_read_positions` (9 files; those that list, count or load settings are in G3 and G4); by path: `proactive\.py` in tests that read the source (the two of AD-590 and AD-591, and the scans of G5). Where AD-1459 is in the base, G4 also takes `test_ad1459_labels_and_added_sources`. The broad gate runs the rest.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, stop and say which.

**Reviewer's checklist (properties to verify).** (a) With `unranked`, or without a configuration, the six numbers of the recall are what they were, also for an agent with a `rank` attribute. (b) With `live` the tier is that of `_recall_relevant_memories` for the same member, post, grants and trust, and the six numbers are those of that tier; the k of a direct message can be another (2.2). (c) The rank of the recall is the rank that the same think is told. (d) No trust is read, written or changed by this. (e) No other use of the tier exists in the block, so nothing but the amount and the floors of the member's own recall changes. (f) Each text on the setting agrees with section 2.4.

## 8. Pull request paragraph

> **A proactive think can recall by the crew member's live rank.** How much a member recalls goes by the highest of its rank, its post's clearance and the Captain's grants. In a direct message the rank is that of its trust now. In a proactive think the rank was read from an attribute that no code sets, so it never counted: a surgeon with trust 0.9 recalled at the tier `enhanced` (k 5, a budget of 4,000 characters), and at `oracle` (a budget of 8,000) when the Captain wrote to it (#2165, K3).
>
> With `proactive_cognitive.recall_rank: live` a think takes its tier from the live rank, as a direct message does: `full` for a Commander (k 8, 6,000) and `oracle` for a Senior (k 10, 8,000), if the post or a grant does not give more. The two calls can still differ in k, because a direct question can bring its own. The default, `unranked`, keeps the recall as it was.
>
> **Cost when on.** Only a Commander or a Senior whose post and grants give less than its rank can get more. The setting adds at most 16 memories to a Commander's prompt and 20 to a Senior's, of up to 510 characters of text each: by a rule of thumb about 2,000 and 2,550 tokens, and twice that in a chain. Up to 10 memories of the last four hours are in the prompt with either setting. No model call is added. A Senior's recall has no quality floor, as in a direct message.
>
> **To try it:** let the ship run for a full day and keep the answer of `GET /api/journal/crew-attention?hours=24`. Set the word in `config/system.yaml`, restart, let it run for another full day, and ask again. Under `agents` the answer has each member's tokens and cycles of those 24 hours by class. A proactive think is in `duty` or `free` (`free` has the moves of games too), so compare the tokens for each cycle of these two, and whether those members' posts say more. To go back, remove the line and restart.
>
> BF-1210, the line K3 of #2165. Refs #2165.

## 9. The comment for the owning issue

The orchestrator ticks the line K3 of group A1 in the body of #2165 after the merge and appends this to it, and nothing more:

> **Done by BF-1210** (pull request [number], merge commit [commit]): with `proactive_cognitive.recall_rank: live` a proactive think takes its recall tier from the live rank, as a direct message does. The default `unranked` keeps today's recall; to switch it on is the Captain's, because it costs tokens. The three copies are not joined: that is worth doing when one rule is left.

## 9a. For #2333

One finding, older than this change and not changed here.

```markdown
## From BF-1210 (#2165, the recall of a proactive think by live rank)

- [ ] **R1, P3, injected-only, by reading only: the gate on knowledge-graph edges reads a member's rank from an attribute that no code sets.** `_wire_edge_classification` in `src/probos/startup/finalize.py` (search `rank_holder = getattr(agent, "rank", None)`, AD-692, on in `config/system.yaml`) passes None for the rank of a member. No caller in `src/` was found that asks for a member: the Oracle's graph query asks as the system (`ORACLE_SYSTEM_AGENT_ID`), which gets `oracle` before that line, and the other readers of edges name nobody, so nothing is held back from them. A write asks for its `source_agent`, and the two writers are services (`dream_step10` and `edge_backfill`), not members. The day a caller names a member, a Commander or a Senior would read edges at the tier of its post and its grants only, and an Ensign without a post would read at `enhanced` where its rank gives `basic`. Smallest repair: the rank of the live trust score, as BF-263 and BF-1065 have it, together with the first such caller.
```

## 10. Acceptance criteria

- [ ] With `live`, a member whose rank is above its post asks the memory at the tier of its rank, which is the tier of a direct message to it (T-1, first two tests).
- [ ] The real cycle hands those memories to the agent (T-1, third test).
- [ ] With the default, the recall is as before (T-1, `test_unranked_a_senior_recalls_as_before`).
- [ ] The runs R1 to R5 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows eight paths; `config/system.yaml` is not among them.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] After the merge the line K3 of #2165 is ticked with the text of section 9, and #2333 has the block of section 9a.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 6 SEARCH/REPLACE blocks: 4 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 2 in `src/` (S-1 one, S-2 one), 2 in `tests/` (T-2 one, T-3 one). One new file beside this contract (T-1), which is not counted as an edit block. The labels in order: S-1, S-2, T-1, T-2, T-3.

- **Paths:** eight in C1, four in C2, 12 in all. C1 is this contract; `src/probos/config.py`, `src/probos/proactive.py`; `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`; `tests/test_bf1210_proactive_recall_by_live_rank.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1270e1_config_facade.py`.
- **Generated:** 2 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **T-3's SEARCH is the end of a line** and begins with two spaces; its REPLACE begins with one. If the script strips the outer spaces, the result is the same expression.
- **Tests:** T-1 7 functions, 16 cases (8 red, 8 green on the base); two existing test files change, by one block each; slow 0.
- **Mutants:** 6 (M1 to M6), control 1.
- **Focused groups:** 6 (G1 to G6), with 8, 6, 7, 6, 10 and 1 files.
- **Items for #2333:** 1 new (R1).

**Batching:** on top of the last ready head of the stack, and it can share its gate. What both edit is in the table of section 3.

## 11. What this does not change

Who thinks, how often, and what a duty asks; trust, rank and how either is earned; the tiers, their numbers and `memory.recall_tiers`; the clearances of the posts and the grants; the recall of a direct message or a Ward Room notice; the look-up gate of the chain; the Oracle; the exemplars of dream patterns; the gate on edges (9a); receipts and the attention shadow; `config/system.yaml`.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01)

Each SEARCH text was read in three trees, by `git show` with the ref and the path, or in the work tree: **AD-1458**, commit `df7ccfd81f7402420d4923a38c870f3a8ee4fa77`, tree `c4f7c3ffbf126c21118b939b6b38f63dd85cbf84`; **AD-1459, its second review**, commit `dad32c826522b80745cdb6e5b678d9c2c376f688`, tree `e7abbc780f9d7761fd4299a6bdcd57748153c9ba`; **AD-1460, its first review**, commit `8585ae168ba4b8dbb424512e15653407fbdaf3ba`, tree `307e44cde07546fbe244ab2269fd09744fd67509` (work tree `G:\tmp\bld-ad1460a`). Lines are those of the last. Round 2 read the code again in the tree of its candidate, `0f7f3fc3282147bbc79d0867381320e94ccc37bb`; there the lines of `proactive.py` after S-2 stand two lower.

| Claim | Evidence (file: search string) |
|---|---|
| The anchor of S-2 | `proactive.py`: `import resolve_recall_tier_params`, then `_rank = getattr(agent, 'rank', None)`, at `:2276`, `:2284` and `:2284` of the three trees |
| The anchor of S-1 | `config.py`: `class ProactiveScanConfig(BaseModel):` at `:3320`, `:3322` and `:3322`, with the two brackets above it |
| The anchor of T-2 | `test_ad1152_agentic_correlation.py:298` in the three trees |
| The anchor of T-3 | `test_ad1270e1_config_facade.py:1625`, `:1625` (1951) and `:1626` (1952); once in the file |
| The score is read once and passed on | `proactive.py:1414-1416`, `:1465`, `:1636`, `:2185` |
| An Ensign has no proactive think | `proactive.py:1416`; `earned_agency.py`: `return rank != Rank.ENSIGN` |
| `Rank` is imported in the module | `proactive.py:58` |
| The block uses the tier for its numbers only | `proactive.py`: `_recall_tier` stands at `:2295` and `:2300` |
| The tier is the highest of three, and `enhanced` without a rank | `earned_agency.py:103-131` |
| The thresholds 0.5, 0.7 and 0.85 | `config.py:220-222`; `crew_profile.py:43-52` |
| The numbers of the tiers | `config.py:1115-1156`; the same in `config/system.yaml:181-217` |
| At most twice k memories from the weighted recall, and its three stops | `episodic.py:5199-5224` |
| The word "recent" in the query means the last four hours | `source_governance.py:674`, `:704-707`; the query at `proactive.py:2351` |
| Up to 10 memories of that look-up, whatever the tier; the weighted ones are added after them, without a cap | `proactive.py:2366-2376`, `:2437-2444`; `episodic.py:5438`; by reading the lines from there to the list that the agent gets (`:2504`) |
| The budget is scaled once, and that can only shorten the weighted list | `proactive.py:2404-2427` |
| 510 characters, and input or reflection | `proactive.py:2479-2480`; `cognitive_agent.py:11117` |
| The chain shows the memories twice | `tests/test_bf1020_s3_episode_sources.py:446`: `assert analyzed == composed` |
| A recall is recorded as use, and a dream reads it | `episodic.py:5226-5233`; `dreaming.py:1684` |
| The query of a proactive think does not change | `proactive.py:2350-2351` |
| The posts, their clearances and the 16 members | `config/ontology/organization.yaml`: `clearance:` and `- agent_type:` |
| Interval 120 s, cooldown 300 s, no hourly cap | `config/system.yaml:1036-1037`, `:2060`; the time of a post is kept at `proactive.py:1951` |
| The wait of 120 s comes after the cycle; 7.5 s between members that think, if 16 are eligible | `proactive.py:1331-1332`, `:1400-1404`, `:1479-1481`; `config/system.yaml:1101-1102` |
| The start hands the configuration to the loop | `startup/finalize.py:4921` |
| The direct path | `cognitive_agent.py:12466-12491` |
| The setting's model has no rule on unknown names, so the base ignores it | `config.py:3222-3319`: no `model_config` |
| The direct path's own k comes only from a strategy that T-1 turns off; factual 5, causal 10, the other two keep the tier's | `cognitive_agent.py:12346-12352`, `:12556-12560`; `question_classifier.py:52-76` (the words, "officer" among them), `:79-116`; on in `config/system.yaml:2024-2026` |
| A strategy's own budget is not used there | `_ad602_strategy` in `src/probos`: its method, its k and its weights are read; the call has the tier's budget (`cognitive_agent.py:12572`) |
| Tokens and cycles of a window, by member and class | `routers/journal.py:225-240`; `journal.py:1433-1456`; `crew_attention_metrics.py:84-105`; the classes of a think and of a game's move at `cycle_cause.py:124-131` |
| Totals by intent are of the rows still held, so they do not serve the trial | `journal.py:1375-1389`; `runtime.py:4401-4415`; `config/system.yaml:1849-1853` |

**Names that are kept although a rule of the format would avoid their letters:** `resolve_recall_tier_params` and `resolve_billet_clearance` in S-2 and in the texts about it, and `_resolve_tier` and the word of a GitHub search in section 14. No other.

## 14. Absence Verified (2027-01-01, in AD-1460's tree unless said)

| Claim | Search | Found | Holds |
|---|---|---|---|
| No code of `src/` sets `rank` on an agent | `"rank"\|self\.rank\b\|\.rank = \|setattr\(.*rank` in `substrate/`, `startup/`, `agents/`, `agent_onboarding.py`, `runtime.py`, `cognitive_agent.py`, `crew_profile.py`, `acm.py` | keys of dictionaries, the field of a crew profile, two comments and a log line that say the same (BF-263), and two reads; no write on an agent | yes, for these places; `DECISIONS.md:1952` says it of all agents |
| The tier is computed in five places | `effective_recall_tier\(` in `src/probos` | the three of 2.1, `finalize.py:1977`, `clinical_telemetry.py:336`, and the definition | yes |
| One call of `_gather_context`, one of `_think_for_agent` | each name with `\(` in `src/probos` | `proactive.py:1636`, `:1465`, and the definitions | yes |
| One existing test holds a k of the proactive recall, and it is the k of today | `resolve_recall_tier_params\|context_budget"?\]?\s*==\|kwargs\[.k.\]\|recall_weighted.*(k\|context_budget)` and `assert_(called\|awaited)[a-z_]*with\(.*\bk=` in `tests` | the first: the tiers themselves (`test_memory_architecture.py`), direct calls of the memory, stand-ins that take any k, and the keywords of AD-590 and AD-591 (all 63 lines in 24 files were read). The second: 4 lines, of which `test_proactive.py:523` is on this path | yes, for these forms; the broad gate is the proof |
| No caller asks the gate on edges for a member | `requester_agent_id`, `_query_graph\(`, `\.find_edges\(`, `\.get_edge\(`, `\.traverse\(`, `\.add_edge\(`, `KnowledgeEdge\(` in `src/probos` | `oracle_service.py:920-922` asks as the system; `nl_graph_query.py`, `relationship_inference.py`, `graph_snapshot.py`, `finalize.py:1774` and the Oracle's expansion name nobody; the writers are `relationship_inference.py:262-274` and `backfill.py:71-81`, `:353`, each under a service's name; the other uses of the name are of clinical data, the counselor's routes and the standing interests | yes, for `src/`; the overlay was not read |
| No setting of this name exists | `recall_rank\|rank_source` in `src/probos`, `docs/research`, `DECISIONS.md` | none | yes |
| No other issue has this | `gh issue list --state all --search "proactive recall tier rank"`, and `"edge classification resolver rank"` | #2165 for the first; nothing on the gate of edges for the second | yes, as far as the search of GitHub goes |
| #2333 does not have R1 | the body and comments of #2333 for `_resolve_tier`, `edge_classif`, `AD-692`, `agent.rank`, `recall_tier` | none | yes |
| The number is free | `git log --all --grep=BF-1210`; Glob `prompts/bf-1210*`; Grep `BF-1210` in the trackers and `prompts/` of the draft tree | one mention, in the contract of BF-1203, that it is reserved to this lane | yes; the orchestrator's enumeration is of 01:58Z |

**Not verified:** I ran nothing. The live ranks, and so the real cost, were not read. The commercial overlay was not read.

## 15. Prior Art and Blind Spots

**Inside.** BF-263 and BF-1065 are the same repair in the other two copies, both without a setting: a direct message is rare and the look-up gate recalls nothing by itself, while this path runs all day. `docs/research/clearance-system-design.md` (the source of AD-620) lists the rank of a proactive recall as coming from `Rank.from_trust()`, so the live rank is what the design meant. AD-1395 (#1975) is where a ceiling on tokens belongs; this change adds none.

**Outside.** No web search: this is one wrong read in ProbOS's own rule.

**Blind spots, and what was decided:**

- **The rank can change during a think.** The recall goes by the score with which the think began, as does everything else that the think is told.
- **The live rank could lower a tier** if something other than the loop called the function for an Ensign. Nothing in `src/` does, and the direct path treats an Ensign in the same way.
- **A trial tells nothing if no member is high enough.** Before the Captain switches it on, a look at the crew's trust says whether anybody would gain (2.2).
- **More memories can make a member repeat itself** rather than say more. The trial's question in section 8 asks for that, not only for the tokens.
