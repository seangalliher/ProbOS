# BF-1043 (#2072): a direct_message from another agent is stored secondhand, graded agent_inference (confidence 0.5)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-08 -- read-only consult (bf1043), saved by the orchestrator
**Status:** Ready to build from main `e4d29590`. Slice 1 of 2. Re-verify the anchors in "Check again at build time".
**Number:** BF-1043 (#2072), already allocated. This item allocates none.
**Dependencies:** none (AD-541, AD-567b and AD-871 are merged).
**Estimated tests:** 5 new test functions (12 cases) in `tests/test_bf1043_dm_episode_source.py`. No existing test is edited.

---

## 1. Problem

`CognitiveAgent._store_action_episode` (`src/probos/cognitive/cognitive_agent.py:12813`) writes one episode per crew action. It sets `MemorySource.SECONDHAND` only when `params["from"]` names someone other than the agent and the intent is not `direct_message` (`:12875-12891`). So every `direct_message` that reaches it is stored DIRECT, whoever sent it.

The senders that reach this code (the Captain's `captain` and `hxi_profile` return at `:12838`; their own paths store the episode):

| `from` | Sender | File:line | Today | After |
|---|---|---|---|---|
| `yeoman` | the Yeoman agent's broadcast digest | `cognitive/yeoman.py:485-502` | direct | secondhand |
| `federation:<node>` | an agent of another ship | `federation/bridge.py:2010`, `:2028-2029` | direct | secondhand |
| `hxi` | the Captain's inline mention in the HXI chat | `routers/chat.py:615-616` | direct | direct |
| `channel` | a paired external channel | `channels/base.py:452-454` | direct | direct |
| `pacing_scheduler` | the ship's DM follow-up nudge | `cognitive/dm/pacing_scheduler.py:200-203` | direct | direct |
| none | a retry or replay of the copied params, or a qualification probe | `dm/reply_pipeline.py:686-687`, `startup/finalize.py:3391-3392`, `cognitive/qualification_tests.py:53-54` (returns at `:12827`) | direct | direct |

An agent sees the label in recall as `[direct | ...]` (`cognitive_agent.py:10592-10594`). The legend it reads says "[direct] = you experienced it, [secondhand] = you heard about it" (`:10565`, `:10574`). So the Yeoman's digest and a federation DM are recalled as the recipient's own experience.

The stored confidence is 1.0 for both labels today. `resolve_provenance` (`types.py:788-803`) back-fills `source_type` from `source` and keeps the caller's confidence when `source_type` is empty (`tests/test_ad871_provenance_envelope.py:136-137`), and no episode producer sets `source_type`.

A crew member's `[DM @callsign]` does not reach this code. It is posted to a Ward Room DM channel (`proactive.py:5151-5163`) and delivered as `ward_room_notification` (`ward_room_router.py:701-714`), which `_store_action_episode` skips (`:12833`). The sender's episode is its own thread (`ward_room/threads.py:587-610`, DIRECT); the recipient's is its own reply (`ward_room/messages.py:345-366`, DIRECT). Both are the author's own words, and this slice does not change them.

## 2. Solution

1. A module constant `_FIRST_HAND_DM_SENDERS = {"hxi", "channel", "pacing_scheduler"}` names the `direct_message` senders whose message the recipient records as its own experience.
2. The tagging condition becomes: a `from` is present, and the intent is not a `direct_message` from a first-hand sender. Inside it, the existing self check (`_my_ids`) still decides. For every intent other than `direct_message` the rule is AD-567b's, unchanged.
3. Every SECONDHAND action episode carries `source_type="agent_inference"`. `resolve_provenance` then derives confidence 0.5 at store time (`SOURCE_TYPE_CONFIDENCE`, `types.py:763-770`). A DIRECT action episode still carries `source_type=""` and is back-filled to `observation` at confidence 1.0, as today.

Rejected, each in one line:
- DIRECT with a content-level `source_type`: recall would still print `[direct]`.
- Two episodes per exchange (the peer's text and the agent's reply): doubles AD-430c's one record per action, and no reader needs the split.
- Detecting peers through the callsign registry or the agent registry: a sender it does not know would stay direct, and the hook would need runtime lookups.

## 3. Decisions

- **D1. The whole episode is SECONDHAND.** It holds the sender's text (`user_input`) and the agent's reply (`outcomes[0]["response"]`, `reflection`). A reply to hearsay is graded as hearsay.
- **D2. The grading is explicit.** `source_type="agent_inference"` makes the stored confidence 0.5. Without it the store keeps 1.0 under AD-871's back-fill rule.
- **D3. First-hand is a named set, scoped to `direct_message`.** A new sender is secondhand until it is listed. The direction of failure is toward the less trusted label.
- **D4. `channel` stays direct.** A paired channel sender can be the Captain or a visiting officer (`channels/base.py:432-435`), and the intent params do not carry the sender's identity.
- **D5. The missing-source default is slice 2.**

## 4. Consumers

Readers of `Episode.source` (ripgrep `\.source\b|get\("source"|getattr\(\w+, "source"` over `src/probos`, filtered to episodes), and what a peer DM episode gets from each after the change:

| Reader | file:line | After, for a peer DM episode |
|---|---|---|
| recall memory dict, then marker | `cognitive_agent.py:12207`, `:10592-10594` | `[secondhand \| unverified]` |
| retrieval practice | `retrieval_practice.py:213-218` | not selected (DIRECT only) |
| reconsolidation access path | `episodic.py:2550` | refused (DIRECT only) |
| storage gate utility | `storage_gate.py:170-172` | source term 0.8 in place of 0.5 (+0.06 to the score) |
| AD-607b provenance | `memory_security.py:129-131` | passes (`secondhand` is known) |
| AD-1360 correlation rule | `memory_security.py:138-143` | not judged (DIRECT only; the cutoff ships 0.0, `config_models/crew.py:164-172`) |
| social memory post | `social_memory.py:151-156` | "Source: secondhand" |
| QUERY metadata | `oracle_service.py:1076` | `"source": "secondhand"` |
| context manifest | `context_manifest.py:221` | `secondhand` |
| content hash | `episodic.py:1103` | includes `secondhand` (new episodes only) |
| reflection filters | `cognitive_agent.py:13018`, `guided_reminiscence.py:189`, `episodic.py:171` | unchanged (not reflection) |
| composite rerank confidence | `episodic.py:3459-3461` | 0.5, read only if `recall_rerank_enabled` is true and a confidence weight is set; both are off by default (`config.py:983-990`) |

Dreaming, consolidation and the Ward Room do not read `source` (ripgrep over `dreaming.py`, `episode_clustering.py`, `ward_room/`).

## 5. Tests

| # | Test | Cases |
|---|---|---|
| T1 | `test_a_direct_message_from_another_agent_is_stored_secondhand_at_confidence_half` | counselor <- yeoman, yeoman <- counselor, counselor <- federation (3) |
| T2 | `test_a_direct_message_from_a_first_hand_sender_stays_direct_at_full_confidence` | hxi, channel, pacing_scheduler, no sender (4) |
| T3 | `test_the_captains_direct_message_stores_no_action_episode_and_the_captains_mention_stays_direct` | captain, hxi_profile (2) |
| T4 | `test_an_agents_own_broadcast_echo_stays_direct` | 1 |
| T5 | `test_an_intent_other_than_a_direct_message_from_another_sender_is_secondhand_and_graded` | yeoman, hxi (2) |

5 functions, 12 cases. Each case runs the real `_store_action_episode` into a real `EpisodicMemory` on a temporary path and reads the episode back with `recall_by_intent`. That puts the store-time grading (`_episode_to_metadata` -> `resolve_provenance`) and the read (`_metadata_to_episode`) on the path. No LLM is called and nothing waits on the clock.

**Focused check.**
```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1043_dm_episode_source.py tests/test_cognitive_agent.py tests/test_ad1156_plan_mode_learning.py tests/test_ad566a_qualification_harness.py tests/test_bf938_episode_source_guard.py tests/test_bf938_ad607_recall_gate.py tests/test_ad871_provenance_envelope.py tests/test_ad567b_anchor_recall.py tests/test_ad1360_s1_cycle_trace.py -q -n 0
```
How the set was built: every file under `tests/` that names `_store_action_episode`, `TestActStoreHook`, `SECONDHAND`, `resolve_provenance`, `[Action: direct_message]` or the BF-938 source guard (ripgrep: 8 files), plus the new file. Limit: the many tests that build a `CognitiveAgent` or an `EpisodicMemory` without naming these are left to the broad gate.

## 6. Implementation

### Section 1: `src/probos/cognitive/cognitive_agent.py`

**C-1** (the first-hand senders)

SEARCH:
```python
# AD-632f: Intents eligible for multi-step sub-task chain activation.
_CHAIN_ELIGIBLE_INTENTS: frozenset[str] = frozenset({
```
REPLACE:
```python
# BF-1043: the direct_message senders whose message the recipient records as its
# own experience. "hxi" is the Captain's inline mention in the HXI chat,
# "channel" a paired external channel, "pacing_scheduler" the ship's DM
# follow-up nudge. "captain" and "hxi_profile" are not listed:
# _store_action_episode returns before tagging for them, and their own paths
# store the episode. Any other sender that is not the agent itself (another
# agent's type, a federation node) makes the episode SECONDHAND.
_FIRST_HAND_DM_SENDERS: frozenset[str] = frozenset({"hxi", "channel", "pacing_scheduler"})

# AD-632f: Intents eligible for multi-step sub-task chain activation.
_CHAIN_ELIGIBLE_INTENTS: frozenset[str] = frozenset({
```

**C-2** (a direct_message counts unless its sender is first-hand)

SEARCH:
```python
            # AD-567b: SECONDHAND source wiring
            # If this action was triggered by another agent's communication,
            # tag the resulting episode as secondhand.
            _source = MemorySource.DIRECT
            _trigger_from = params.get("from", "")
            if _trigger_from and intent.intent not in ("direct_message",):
                # Check if trigger agent is someone else
```
REPLACE:
```python
            # AD-567b: SECONDHAND source wiring
            # If this action was triggered by another agent's communication,
            # tag the resulting episode as secondhand.
            # BF-1043: a direct_message counts too, unless its sender is in
            # _FIRST_HAND_DM_SENDERS. A secondhand episode is graded
            # agent_inference, so the store derives confidence 0.5.
            _source = MemorySource.DIRECT
            _source_type = ""
            _trigger_from = params.get("from", "")
            if _trigger_from and not (
                intent.intent == "direct_message" and _trigger_from in _FIRST_HAND_DM_SENDERS
            ):
                # Check if trigger agent is someone else
```

**C-3** (the grading)

SEARCH:
```python
                if _trigger_from not in _my_ids:
                    _source = MemorySource.SECONDHAND
```
REPLACE:
```python
                if _trigger_from not in _my_ids:
                    _source = MemorySource.SECONDHAND
                    _source_type = "agent_inference"
```

**C-4** (the episode carries it)

SEARCH:
```python
                reflection=f"{callsign or self.agent_type} handled {intent.intent}: {result_text[:100]}",
                source=_source,
```
REPLACE:
```python
                reflection=f"{callsign or self.agent_type} handled {intent.intent}: {result_text[:100]}",
                source=_source,
                source_type=_source_type,  # BF-1043: "" (back-filled at store) unless secondhand
```

### Section 2: `tests/test_bf1043_dm_episode_source.py` (N-1, new file, full)

CREATE:
```python
"""BF-1043 (#2072): the episode an agent records for a direct_message carries who the message came from.

A message from another agent (the Yeoman's broadcast, an agent of another ship over federation, or any sender
that names an agent other than the recipient) is stored SECONDHAND with source_type agent_inference, so the store
derives confidence 0.5. A message from the Captain or from the ship's own DM nudge is stored as before: DIRECT,
back-filled to observation, confidence 1.0.

Every test runs the real CognitiveAgent._store_action_episode into a real EpisodicMemory on a temporary path and
reads the episode back with recall_by_intent, so the store-time grading (resolve_provenance, called by
_episode_to_metadata) and the read (_metadata_to_episode) are both on the path. No LLM is called and nothing
waits on the clock.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace

import pytest

from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.episodic import EpisodicMemory
from probos.types import Episode, IntentMessage

_TEXT = "the coolant loop read 12 degrees at 0400"


@pytest.fixture
async def memory(tmp_path: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=100, relevance_threshold=0.3)
    await store.start()
    yield store
    await store.stop()


@pytest.fixture(autouse=True)
def _every_agent_is_crew(monkeypatch: pytest.MonkeyPatch) -> None:
    # The hook stores only for crew agents; which agents are crew is not what these tests exercise.
    monkeypatch.setattr("probos.crew_utils.is_crew_agent", lambda agent, ontology: True)


def _agent(memory: EpisodicMemory, agent_type: str) -> CognitiveAgent:
    agent = CognitiveAgent.__new__(CognitiveAgent)  # the hook reads only the attributes set here
    agent.agent_type = agent_type
    agent.id = f"{agent_type}-0"
    agent._runtime = SimpleNamespace(
        episodic_memory=memory,
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    return agent


async def _record(memory: EpisodicMemory, agent: CognitiveAgent, intent_name: str, sender: str) -> list[Episode]:
    params: dict[str, str] = {"text": _TEXT}
    if sender:
        params["from"] = sender
    intent = IntentMessage(intent=intent_name, params=params, target_agent_id=agent.id)
    await agent._store_action_episode(intent, {"params": dict(params)}, {"success": True, "result": f"Noted: {_TEXT}"})
    return await memory.recall_by_intent(intent_name)


@pytest.mark.parametrize(
    ("recipient", "sender"),
    [
        ("counselor", "yeoman"),  # the Yeoman's broadcast names its sender by agent type
        ("yeoman", "counselor"),  # the other direction: a message naming the Counselor reaches the Yeoman
        ("counselor", "federation:uss-reliant"),  # the federation bridge names the sending ship
    ],
)
async def test_a_direct_message_from_another_agent_is_stored_secondhand_at_confidence_half(
    memory: EpisodicMemory, recipient: str, sender: str,
) -> None:
    [episode] = await _record(memory, _agent(memory, recipient), "direct_message", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
    assert episode.anchors is not None and episode.anchors.trigger_agent == sender


@pytest.mark.parametrize("sender", ["hxi", "channel", "pacing_scheduler", ""])
async def test_a_direct_message_from_a_first_hand_sender_stays_direct_at_full_confidence(
    memory: EpisodicMemory, sender: str,
) -> None:
    [episode] = await _record(memory, _agent(memory, "counselor"), "direct_message", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)


@pytest.mark.parametrize("sender", ["captain", "hxi_profile"])
async def test_the_captains_direct_message_stores_no_action_episode_and_the_captains_mention_stays_direct(
    memory: EpisodicMemory, sender: str,
) -> None:
    agent = _agent(memory, "counselor")

    # The shell and the HXI 1:1 store the Captain's DM on their own paths; this hook stores nothing for it.
    assert await _record(memory, agent, "direct_message", sender) == []

    [episode] = await _record(memory, agent, "direct_message", "hxi")
    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)
    assert episode.anchors is not None and episode.anchors.trigger_agent == "hxi"


async def test_an_agents_own_broadcast_echo_stays_direct(memory: EpisodicMemory) -> None:
    # A broadcast reaches its sender too; the sender's own type is one of its ids.
    [episode] = await _record(memory, _agent(memory, "yeoman"), "direct_message", "yeoman")

    assert (episode.source, episode.source_type, episode.confidence) == ("direct", "observation", 1.0)


@pytest.mark.parametrize("sender", ["yeoman", "hxi"])
async def test_an_intent_other_than_a_direct_message_from_another_sender_is_secondhand_and_graded(
    memory: EpisodicMemory, sender: str,
) -> None:
    # AD-567b's rule for every other intent: any sender other than the agent itself. The first-hand senders
    # apply to direct_message only.
    [episode] = await _record(memory, _agent(memory, "counselor"), "analyze", sender)

    assert (episode.source, episode.source_type, episode.confidence) == ("secondhand", "agent_inference", 0.5)
```

### Section 3: `PROGRESS.md`

**P-1** (the entry directly under the title line, which occurs once)

SEARCH:
```markdown
# ProbOS Progress
```
REPLACE:
```markdown
# ProbOS Progress

**BF-1043 (2026-12-08), #2072 -- a direct_message from another agent is stored secondhand and graded agent_inference (confidence 0.5).**
- **Cause.** `_store_action_episode` made an action episode SECONDHAND only when the intent was not `direct_message`, so a DM from another agent was recorded, and recalled as `[direct]`, as the recipient's own experience. On this path the agent senders are the Yeoman's broadcast digest (`from` "yeoman") and federation DMs (`from` "federation:<node>"). A crew member's `[DM @callsign]` travels the Ward Room DM channel and does not reach it.
- **Change.** A DM is SECONDHAND unless its sender is the agent itself or one of `_FIRST_HAND_DM_SENDERS` ("hxi", "channel", "pacing_scheduler"); "captain" and "hxi_profile" return before tagging, as before. Every SECONDHAND action episode carries `source_type` "agent_inference", so the store derives confidence 0.5; before, every episode stored without a `source_type` kept 1.0.
- **Unchanged.** The Captain's DMs (HXI 1:1, shell, inline mention), Ward Room episodes, dream reflections, cross-agent recall, and the default for a missing source (slice 2).
- **Tests.** `tests/test_bf1043_dm_episode_source.py`. Live check after the merge. Contract `prompts/bf-1043-dm-episode-source.md`.
```

### Section 4: `DECISIONS.md`

**D-1** (the decision directly under the Era V heading; the SEARCH is the ASCII part of the heading line, which occurs once)

SEARCH:
```markdown
Civilization (Phases 31-36)
```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1043 -- a DM from another agent is secondhand for the whole episode (2026-12-08, #2072)

- **Label.** The action episode for a DM holds the sender's text and the agent's reply in one record; the whole record is SECONDHAND when the sender is another agent. Rejected: DIRECT with a content-level source_type (recall would still print `[direct]`, which is what the agent reads); two episodes per exchange (doubles AD-430c's one record per action, and no reader needs the split).
- **Grading.** The episode carries source_type agent_inference, so the store derives confidence 0.5. Without it the store back-fills agent_inference and keeps 1.0 (AD-871's rule for an episode with no source_type). Today confidence is read only by the composite recall rerank, which is off and has no confidence weight by default.
- **Who is first-hand.** A named set of direct_message senders: the Captain's inline mention ("hxi"), a paired external channel ("channel"), the DM follow-up nudge ("pacing_scheduler"). Any other sender that is not the agent itself is secondhand, so a new sender is secondhand until it is listed. A channel DM can come from a visiting officer, and the channel path does not carry the sender's identity, so it stays direct.
- **Missing source.** Slice 2 decides the default for an empty or absent source.
```

After P-1 and D-1, regenerate the AD/BF ledger pair with `scripts/gen_ad_ledger.py` (not a block).

## 7. Mutation table

Each mutant is applied to the post-build source alone, and the focused check is run.

| # | Mutant | Killed by |
|---|---|---|
| M1 | C-2: the condition reverted to `_trigger_from and intent.intent not in ("direct_message",)` | T1 (3 cases) |
| M2 | C-2: `_trigger_from in _FIRST_HAND_DM_SENDERS` replaced by `False` | T2 hxi, channel, pacing_scheduler; T3 |
| M3 | C-1: "hxi" removed from the set | T2 hxi, T3 |
| M4 | C-1: "channel" removed | T2 channel |
| M5 | C-1: "pacing_scheduler" removed | T2 pacing_scheduler |
| M6 | C-3: `_source_type = "agent_inference"` deleted | T1, T5 (confidence 1.0) |
| M7 | C-4: `source_type=_source_type` deleted | T1, T5 |
| M8 | C-3: "agent_inference" becomes "observation" | T1, T5 (0.8) |
| M9 | C-2: `intent.intent == "direct_message" and` deleted | T5 hxi |
| M10 | C-2: `_trigger_from and` deleted | T2 no sender |
| M11 | the self check `_trigger_from not in _my_ids` replaced by `True` | T4 |

## 8. What This Does NOT Change

- The early return for `captain` and `hxi_profile` (`cognitive_agent.py:12838`) and the paths that store those DMs (`dm/reply_pipeline.py:2637-2656`, `experience/commands/session.py:174`).
- Ward Room episodes (`ward_room/threads.py:587`, `:632`; `ward_room/messages.py:345`, `:390`) and the skip of `ward_room_notification` and `proactive_think` (`cognitive_agent.py:12831-12834`).
- Dream reflections (`dreaming.py:3175`, `dream_wm_bridge.py:88`, `thought_store.py:114`) and cross-agent recall (`cross_agent_recall.py:183`, `cognitive_agent.py:12507-12508`).
- The default for an empty or absent source: `types.py:798`, `episodic.py:1103`, `:4450`, `:4455`, `:4468`, `:4690` (slice 2).
- `resolve_provenance`, `SOURCE_TYPE_CONFIDENCE`, `SOURCE_TO_SOURCE_TYPE`, `MemorySource`, `KNOWN_MEMORY_SOURCES`.
- The HXI, the content firewall, the drift check, the stasis record.
- The Yeoman's broadcast of its Captain digest to every `direct_message` subscriber (a separate defect, section 13).
- Registry counts at the base: `declarations=28, store modules=75, undeclared=47, baselined=47`, delta 0 each.
- Architecture counts: `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`, delta 0 each. One module constant is added to a file that is already counted; no method, connection or task.

## 9. Acceptance Criteria

1. Section 6 applies byte for byte at `e4d29590`; every `.py` parses.
2. The focused check (section 5) passes: T1-T5 (12 cases) and the 8 existing files unchanged.
3. M1-M11 are each killed by the test named in section 7.
4. One broad gate with a receipt (the orchestrator's).
5. After the merge, the live check in section 12 holds.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

Properties for the Diff Reviewer:
1. For `intent.intent == "direct_message"`, the episode is SECONDHAND exactly when `from` is non-empty, not in `_FIRST_HAND_DM_SENDERS`, and not one of the agent's ids (`sovereign_id or id`, `agent_type`, callsign, `id`).
2. For any other intent, the condition is the one at the base: `from` non-empty and not one of the agent's ids.
3. `_source_type` is "agent_inference" if and only if `_source` is SECONDHAND; otherwise it is "", and the stored DIRECT episode keeps `observation` and confidence 1.0.
4. `source=_source` is still a local name assigned only from `MemorySource` members (the BF-938 guard's `local` form).
5. No other `Episode(` construction, store path or reader is edited.

PR body (the orchestrator ends #2072 by hand after the live check):
```
BF-1043: a direct_message from another agent (the Yeoman's broadcast digest, a federation DM) is stored as a SECONDHAND episode with source_type agent_inference, so the store derives confidence 0.5. The Captain's DMs, the ship's DM nudge and a paired channel stay DIRECT at 1.0. Ward Room, reflection and cross-agent recall tagging are unchanged. The default for a missing source is slice 2.

Refs #2072
```

Tracking: `PROGRESS.md` (P-1), `DECISIONS.md` (D-1), the AD/BF ledger pair regenerated.

## 10. Verified Against Codebase (2026-12-08, base `e4d29590`)

- `src/probos/cognitive/cognitive_agent.py`:
  - `:399-403` `_CHAIN_ELIGIBLE_INTENTS` (C-1 anchor); `:10565`, `:10574` marker legend; `:10592-10594` marker; `:12204-12208` recall dict `source`.
  - `_store_action_episode` `:12813`: qualification return `:12827`; skips `:12831-12839`; `MemorySource` import `:12854`; tagging `:12875-12891`; `Episode(` `:12893`; `source=_source` `:12918`; `trigger_agent=params.get("from", "")` `:12923`; `should_store`/`store` `:12933-12934`.
  - callers `:8025`, `:8220`, `:8233`; `_build_episode_dag_summary` `:12527`.
- `src/probos/types.py`: `MemorySource` 517-523; `Episode.source` default `:707`; `source_type`/`confidence` 718-719; `SOURCE_TYPE_CONFIDENCE` 763-770; `SOURCE_TO_SOURCE_TYPE` 776-782; `DEFAULT_SOURCE_TYPE` `:785`; `resolve_provenance` 788-803.
- `src/probos/cognitive/episodic.py`:
  - hash 1080-1106; `should_store` 1976-2027; `store` `:2060`.
  - reconsolidation `:2550`; composite rerank 3459-3461.
  - `recall_by_intent` `:4259`; metadata 4450-4484 and promoted anchors 4510-4512; load 4615-4619 and `:4690`.
- `src/probos/config.py:983-990`; `src/probos/config_models/crew.py:164-172`.
- Readers: `memory_security.py:72-74`, 129-143; `storage_gate.py:170-172`; `retrieval_practice.py:213-218`; `social_memory.py:151-156`; `oracle_service.py:1076`; `context_manifest.py:221`; `guided_reminiscence.py:189`.
- Senders: `cognitive/yeoman.py:485-502`; `federation/bridge.py:2010-2013`, 2028-2029; `routers/chat.py:615-616`; `channels/base.py:432-435`, 452-454; `cognitive/dm/pacing_scheduler.py:200-203`.
- Crew DM path: `proactive.py:5151-5163`; `ward_room_router.py:701-714`; `ward_room/threads.py:587-610`; `ward_room/messages.py:345-366`.
- AD-567b intent: `prompts/archive/ad-567b-anchor-aware-recall.md:248-255`.
- Tests read:
  - `tests/test_ad871_provenance_envelope.py:33-42`, 78, 133-140.
  - `tests/test_ad1156_plan_mode_learning.py:431-450`.
  - `tests/test_bf938_episode_source_guard.py:31-59`, 95-115.
  - `tests/test_cognitive_agent.py:600-606`, 609-698.
- `pyproject.toml:181` (`asyncio_mode = "auto"`).

## 11. Absence Verified (2026-12-08)

- **A1. CLAIM:** only `direct_message` intents carry `params["from"]`.
  - RUN: ripgrep `"from":` and `\["from"\]\s*=` over `src/probos`.
  - FOUND: the DM senders in section 1 and `federation/bridge.py:2010`. The other hits are not intent params: `conn.py:101` (a log dict), `recreation/chess_engine.py` (move dicts), `proactive.py:2649` (a row dict), `cognitive/working_memory.py:148`.
  - HOLDS: yes. AD-567b's non-DM branch has no live producer; T5 pins its rule.
- **A2. CLAIM:** every `direct_message` construction is in section 1's table.
  - RUN: ripgrep `IntentMessage\(\s*"direct_message"|intent\s*=\s*['"]direct_message['"]\s*,\s*$` over `src/probos`.
  - FOUND: 16 in 15 files: after_action, channels/base, federation/bridge, experience/commands/session, cognitive_agent, dm/reply_pipeline, dm/pacing_scheduler, perception/observer, routers/agents, routers/chat (2), startup/finalize, stand_down, qualification_tests, routers/thread_fanout, yeoman.
  - HOLDS: yes.
- **A3. CLAIM:** no Episode producer sets `source_type`.
  - RUN: ripgrep `source_type=` over `src/probos`.
  - FOUND: task events and knowledge edges only (`ward_room/threads.py:524`, `ward_room/messages.py:272`, `proactive.py:3906`, `:3997`, `mesh/work_item_router.py:125`, `:147`, `recreation/turns.py:236`, `workforce.py:11413`, `activation/task_event.py`), and `episodic.py:4455` (the store's read).
  - HOLDS: yes. Every stored episode's confidence is 1.0 unless its producer set one.
- **A4. CLAIM:** no recall reads confidence by default.
  - RUN: ripgrep `recall_rerank|"confidence":` over `config/` and `src/probos/config.py`.
  - FOUND: `recall_rerank_enabled: bool = False` and weights without "confidence" (`config.py:983-990`); nothing in `config/system.yaml`.
  - HOLDS: yes.
- **A5. CLAIM:** no test reads the changed lines as text, and none asserts the source of a DM from a non-Captain sender.
  - RUN: ripgrep `direct_message",\)|SECONDHAND source wiring|_trigger_from|source=_source` over `tests`; ripgrep `"from": "(yeoman|federation|pacing_scheduler|hxi)"` over `tests`.
  - FOUND: nothing. `tests/test_cognitive_agent.py:601` sends `from` "test" and asserts only `result.success` (`:606`); `tests/test_ad1156_plan_mode_learning.py:438` sends `from` "channel", which stays direct.
  - HOLDS: yes.
- **A6. CLAIM:** the only stored SECONDHAND episodes come from `_store_action_episode`.
  - RUN: ripgrep `SECONDHAND|"secondhand"` over `src/probos`.
  - FOUND: `cognitive_agent.py:12891` (stored); `:12507` and `cross_agent_recall.py:78`, `:183` (recall results, not stored); `types.py:520`, `:778`.
  - HOLDS: yes.
- **A7. CLAIM:** nothing reads the Yeoman digest's `"to": "captain"`.
  - RUN: ripgrep `yeoman_digest|params.get\("to"\)` over `src/probos`.
  - FOUND: `yeoman.py:491` (the write) and the config field only.
  - HOLDS: yes. The broadcast reaches every subscriber (`mesh/intent.py:1360-1373`).

## 12. Check again at build time

- **Anchors.** Each SEARCH occurs once at the build base: `cognitive_agent.py` 399-400, 12875-12881, 12890-12891 and 12917-12918.
- **Guard.** `tests/test_bf938_episode_source_guard.py` still resolves `source=_source` as a local name (its `local` form expects {"direct", "secondhand"}).
- **Tracker anchors.** P-1 anchors on the title line of `PROGRESS.md` and D-1 on the ASCII part of the Era V heading of `DECISIONS.md`, each occurring once. Each new entry goes directly under its title or heading.
- **Live check (the Captain, after the merge):**
  1. Note the epoch time, then restart the vessel normally.
  2. In the HXI, send one 1:1 DM to a crew member A (the Captain DM). Then ask A in that 1:1 to send `[DM @B]` to crew member B (the DM between two agents), and wait for B's reply in the Ward Room DM channel.
  3. Copy `%LOCALAPPDATA%\ProbOS\data\chroma.sqlite3` to a temporary directory and read only the copy (`sqlite3.connect("file:<copy>?mode=ro", uri=True)` with `d:/ProbOS/.venv/Scripts/python.exe`):
     ```sql
     SELECT MAX(CASE WHEN m.key = 'timestamp' THEN m.float_value END) AS ts,
            MAX(CASE WHEN m.key = 'source' THEN m.string_value END) AS source,
            MAX(CASE WHEN m.key = 'source_type' THEN m.string_value END) AS source_type,
            MAX(CASE WHEN m.key = 'confidence' THEN m.float_value END) AS confidence,
            MAX(CASE WHEN m.key = 'anchor_trigger_type' THEN m.string_value END) AS trigger_type,
            MAX(CASE WHEN m.key = 'anchor_trigger_agent' THEN m.string_value END) AS trigger_agent,
            MAX(CASE WHEN m.key = 'user_input' THEN substr(m.string_value, 1, 70) END) AS user_input
     FROM embeddings e JOIN embedding_metadata m ON m.id = e.id
     GROUP BY e.id HAVING ts > <restart epoch> ORDER BY ts;
     ```
  4. Expected:
     - The Captain DM: a row `[1:1 with A] Captain: ...`, `direct`, `observation`, 1.0, trigger_agent `captain` (unchanged).
     - The crew DM: A's row `[Ward Room] ... A: [DM to @B]` and B's row `[Ward Room reply] ...`, both `direct`, `observation`, 1.0 (unchanged: the Ward Room path).
     - No `[Action: direct_message]` row has a crew member as trigger_agent.
  5. Any `[Action: direct_message]` row whose trigger_agent is `yeoman` or starts with `federation:` reads `secondhand`, `agent_inference`, 0.5. A crew member recalling it sees `[secondhand | unverified]`. If no such row appears in the session, report that: the peer case then rests on T1, and #2072 stays open until one appears or the Captain accepts the tests.
  6. Before the restart, if possible, record for slice 2: `SELECT COUNT(*) FROM embeddings e WHERE NOT EXISTS (SELECT 1 FROM embedding_metadata m WHERE m.id = e.id AND m.key = 'source');` and `SELECT string_value, COUNT(*) FROM embedding_metadata WHERE key = 'source' GROUP BY string_value;`.

## 13. Prior Art and Blind Spots

- **Internal prior work, absorbed.**
  - `docs/research/crew-belief-consistency.md` section 6: the finding this issue files. Its confidence figures (0.8 against 0.5) do not hold at the store (section 1). Its "peer Ward Room posts are SECONDHAND" holds for no stored episode (A1, and `cognitive_agent.py:12833`).
  - AD-541 (`MemorySource`), AD-567b (`prompts/archive/ad-567b-anchor-aware-recall.md:248-255`: "When ambiguous, default to DIRECT"; a named first-hand set keeps that for the ambiguous `channel`), AD-871 (graded envelope), BF-938 (the source guard). The Source Monitoring Framework is already the stated basis of `AnchorFrame` (`types.py:529-531`).
- **External prior art.** Not searched: a BF in ProbOS's own tagging plumbing with no outside analogue to adopt. `docs/research/reference-projects.md` was not consulted for the same reason.
- **Blind spot: crew DMs carry no secondhand record.** The recipient keeps only its own reply. A claim it restates there is stored as its own words. That is the claims-ledger problem (research section 6, rank 3), not this BF.
- **Blind spot: the Yeoman's Captain digest is broadcast to every `direct_message` subscriber** (`yeoman.py:485-502`; `"to": "captain"` is read by nothing, A7). Under this change the crew's copies read secondhand. The broadcast itself is a separate defect to file.
- **Blind spot: a channel DM can be a visiting officer's.** `channels/base.py:432-435` checks a paired DID, but `_handle_callsign_resolved` puts only `"from": "channel"` in the params. A follow-up can pass the sender's DID.
- **Blind spot: the AD-1360 correlation rule judges DIRECT episodes only.** Peer DM episodes leave its scope. The rule ships off (`correlation_cutoff` 0.0, `config_models/crew.py:164-172`), and the label they move to is the less trusted one.
- **Considered, deferred.** Rendering confidence in recall; a legend entry for labels other than direct and secondhand.

## 14. Later slices

**Slice 2: the missing-source default.** An empty or absent `source` today reads `direct` and back-fills `observation`:
- store `episodic.py:4450`, `:4455`, `:4468`;
- hash `:1103`;
- load `:4690`;
- `types.py:798`;
- the knowledge store's copy `knowledge/store.py:197`;
- AD-607i's redacted copy `memory_security.py:447`.

Slice 2 adds `MemorySource.UNKNOWN = "unknown"`, mapped to `agent_inference` with a derived confidence of 0.5. The store writes it for an empty source, and the read returns it for a row with no `source` key, so the label recall prints agrees with the source_type. Rows with a stored source keep it. Every row with a content hash has had a `source` key since 2026-03-31 (`154189c8`; hashes from 2026-04-04, `92b99a47`), so no stored hash changes and no migration is needed.

It updates the two BF-938 `_COMPUTED` entries that pin `metadata.get('source', 'direct')` and `data.get('source', 'direct')` (`tests/test_bf938_episode_source_guard.py:35-40`), and adds an AD-871 case for an empty source. The Episode dataclass default stays `direct`: the BF-938 `default` form expects it, and every producer that relies on it declares a first-hand record. Draft it after step 6 of the live check gives the count of rows without a `source` key.
