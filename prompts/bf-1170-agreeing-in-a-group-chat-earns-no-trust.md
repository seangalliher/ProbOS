# BF-1170: agreeing in a group chat earns no trust

**Drafted by:** `claude-architect` (Opus 5.6), 2026-12-30; revised after the round 1 review of the candidate
**Status:** I ran no test and imported nothing: every line number and every expected result below comes from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2314 (epic #2310). How it ends, and what its first "Done when" line says beyond this change: section 9.
**Dependencies:** none. May ship in one batch with BF-1169 (#2313) and AD-1437 (#2315); no source or test file is shared. **Base:** commit `5b10cd0a26bf289d68df5bd47e90a23cb0b39359`, tree `83841b07e64d5f436ce621e67325c7904cc89742`. SEARCH texts anchor on text; `:N` is a reading aid.
**Number:** BF-1170, given by the orchestrator.
**Kind:** one YAML value, the hand-written census in one manifest, one new test file, one existing test file; no file under `src/`. **Size:** 1 edit block in `config/`, 2 in `docs/`, 3 in the tests, 2 tracker blocks, 1 new file of 2 test functions (3 cases).

Design: holds: the Pydantic default is already False (`config_models/experience.py:485`) and one guard reads the key (`routers/thread_fanout.py:1280`), so the YAML value decides whether AD-958 credits agreement. What a dream cycle later does with successful episodes does not depend on agreement and is not touched (2.3).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

When a group chat ends in agreement, AD-958 gives each contributor (at most four) a small positive trust outcome. The Captain decided on 2026-12-29 (decision 1 on #2076): "I don't want to penalize it but it also shouldn't be rewarded." `config/system.yaml:2552` still turns the credit on.

## 2. Decisions

### 2.1 Is the premise true, and how far does it reach

Yes.

| Question | Answer |
|---|---|
| Who reads the key | One guard, `routers/thread_fanout.py:1280` (`_record_conversation_trust`, called at `:1926`). With False it returns before any credit is computed |
| Whom AD-958 credits today | Up to `conversation_trust_max_outcomes` (4) distinct contributors of a converged chat, once per fan-out; task rooms are left out (`:1277`). For a chat without agreement AD-958 credits nobody. Another mechanism credits taking part, whatever was said (2.3) |
| Does AD-958's sibling path score anyone | No. AD-958c's correction observer (`:1323-1361`) only observes, and is off by default |
| Who else carries the key | The generated reference (`config-reference.md:943`) and `config-facade-baseline.yaml:2105` hold the Pydantic default; neither moves. `config-profiles.yaml:1067` lists it as an unclassified default-False flag; that row stays. The census at the top of that file counts how many such flags `config/system.yaml` turns on, so two of its numbers move (Q-2) |
| Which test waits for this | `tests/test_ad1428_s2_credit_census.py:42`, `:100-104`, `:272-277`: the one recorded exception, "until the Captain decides" |

**The vessel's own file.** The epic's notes say that `config/system.yaml` is kept as a local copy on some checkouts. The merge changes the tracked file; a vessel that reads another copy keeps crediting until that copy changes too. Section 9 asks for the check.

### 2.2 The repair

Ranked by correctness, safety, compatibility, fit, reversibility and cost:

1. **Chosen: set the shipped value to false** and record the decision where the census waits for it. One value; put back in one line if the Captain changes his mind.
2. Remove AD-958's code, its four settings and its tests. Correct in the end, but it touches `config_models/experience.py` (a waiting batch edits it), the config reference, the facade baseline and several test files, and the issue does not ask for it. Recorded in 2.3.
3. Also refuse the key at load time. It would forbid an experiment that the Captain has not forbidden, and an operator file that holds `true` would no longer boot.
4. Change the Pydantic default. Nothing to change: it is False.

Nothing that scores dissent is added.

### 2.3 Out of scope, recorded

- AD-958's code stays, unused by the shipped configuration. If #2076's epic ends without a use for it, removing it is a separate item.
- Other credits that follow a peer's vote (AD-426 endorsements, `ward_room_router.py`) are classed "peer-judgment" in the census and are not part of this decision.
- Scores already earned through agreement are not taken back: the Captain asked for no penalty.
- **Dream consolidation still credits taking part.** Each stored group reply is an episode with `success: True` for the agent that replied (`routers/thread_fanout.py:1207-1249`), and `_consolidate_trust` (`cognitive/dreaming.py:2763-2795`) records one positive outcome for an agent with more than one all-success episode among the recent ones; the filter before it (`_outcome_evidence`, `:90-102`) leaves out plan-mode episodes only. It rewards participation in any room, not agreement, so removing or changing it is a separate decision.

The item for the wave's follow-up issue:

> - [ ] **P3, ordinary reach: a dream cycle credits agents for group-chat replies, agreeing or not.** Each stored group reply is an episode with `success: True` (`routers/thread_fanout.py:1207-1249`); `_consolidate_trust` (`cognitive/dreaming.py:2763-2795`, called at `:436` and `:541`) gives an agent with more than one all-success episode among the recent ones (`replay_episode_count` 50) one positive outcome of weight `trust_boost` 0.1 per run (`config/system.yaml:221`, `:225`); only plan-mode episodes are left out (`:90-102`). Found by the round 1 review of #2314. Decide whether dream consolidation should credit group-reply episodes at all, under #2076.

### 2.4 Consumers and tests

`tests/test_ad958_conversation_trust.py`, `test_ad1130_outcome_only_room_trust.py`, `test_ad1428_s1_deliberation_shadow.py`, `test_ad933_group_chat_escalation.py`, `test_bf866_artifact_channel_seams.py` and `test_ad1270e2c_experience_models.py` set the flag themselves or read the default: none moves. The census file changes (T-2).

## 3. Implementation

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, Q-1, Q-2, T-1 and T-2, subject `BF-1170: agreeing in a group chat earns no trust (#2314)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json` (shared with the batch). Bodies end `Refs #2314.`

**No generator writes the text that C1 changes** (the ledger generator writes two files of C2). Q-2 is a hand edit: `check_config_profiles.py --update-baseline` rewrites only the list of unclassified flags, not the census.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a T-1 case that differs from section 5; an existing test outside T-2 that needs a change to pass; any file under `src/`; a measured count that differs from Q-2's (then write the measured number and report it; do not stop the batch for it).

### Q-1: `config/system.yaml` (one block, base `:2550-2552`)

SEARCH:
```yaml
  # Bounded (<= max_outcomes x small weight). Pydantic default False; enabled
  # here for the live system.
  conversation_trust_enabled: true
```
REPLACE:
```yaml
  # Bounded (<= max_outcomes x small weight). Off, as the Pydantic default: the
  # Captain decided on 2026-12-29 (#2314, decision 1 on #2076) that agreement is
  # neither penalized nor rewarded.
  conversation_trust_enabled: false
```

### Q-2: `docs/development/config-profiles.yaml` (two blocks, base `:15-17`, `:24-25`)

SEARCH:
```yaml
  measured_at_commit: AD-1379 slice 3a (issue 1945) adds communications.own_skills_context_enabled,
    default-False and not armed by config/system.yaml, to the counts of AD-1335 (issue 1557);
    every other count is unchanged (that entry measured 467, 247, 220, 86 and 161)
```
REPLACE:
```yaml
  measured_at_commit: BF-1170 (issue 2314) turns group_chat.conversation_trust_enabled off in
    config/system.yaml, which moves one flag from the armed count to the never-armed count of AD-1379
    slice 3a (issue 1945); every other count is unchanged (that entry measured 468, 248, 220, 86 and 162)
```

SEARCH:
```yaml
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 162
```
REPLACE:
```yaml
  default_false_armed_by_system_yaml: 85
  default_false_never_armed: 163
```

### T-1: new file `tests/test_bf1170_agreement_earns_no_trust.py`

```python
"""BF-1170 (#2314): the shipped configuration gives no agent AD-958's trust credit for a group chat, agreement or not.

The Captain's decision 1 on #2076 (2026-12-29): agreement is neither penalized nor rewarded. The setting under test
is the one config/system.yaml ships, read from the file. The chat is AD-958's harness: the real ``group_chat_fanout``
over a real ``ChatThreadStore``, ``IntentBus`` and ``TrustNetwork``; the replies are canned, so no model runs.
Does not prove: what an operator's own copy of the file says, or that no score moves later. The harness has no episodic
memory and runs no dream cycle, so dream consolidation of successful episodes (a credit for taking part, not for
agreeing) is not covered.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from probos.config import GroupChatConfig
from tests.test_ad958_conversation_trust import _build_env, _run

_SYSTEM_YAML = Path(__file__).absolute().parents[1] / "config" / "system.yaml"


def _shipped_value() -> bool:
    document = yaml.safe_load(_SYSTEM_YAML.read_text(encoding="utf-8"))
    return document["group_chat"]["conversation_trust_enabled"]


def test_the_shipped_configuration_does_not_credit_agreement() -> None:
    assert _shipped_value() is False


@pytest.mark.parametrize("agrees", [True, False], ids=["agreement", "no-agreement"])
async def test_a_group_chat_credits_nobody_for_the_conversation(tmp_path: Path, agrees: bool) -> None:
    """The conversation itself records no trust outcome; a later dream cycle is not part of this harness."""
    store, runtime, trust, ids = _build_env(
        tmp_path,
        gc=GroupChatConfig(conversation_trust_enabled=_shipped_value(), agent_reactivity_enabled=False),
        n=4, convergent=agrees,
    )
    before = {agent_id: trust.get_score(agent_id) for agent_id in ids}

    _thread, replies = await _run(store, runtime, ids)

    assert len(replies) == 4, "premise: all four spoke"
    assert {agent_id: trust.get_score(agent_id) for agent_id in ids} == before
    assert trust.get_recent_events() == []
```

### T-2: `tests/test_ad1428_s2_credit_census.py` (three blocks, base `:42`, `:100-104`, `:272-277`)

SEARCH:
```python
    "pending-captain": "rewards agreement; recorded as the one exception until the Captain decides",
```
REPLACE:
```python
    "turned-off": "would reward agreement; config/system.yaml keeps its flag off, as the Captain decided",
```

SEARCH:
```python
    (_THREAD_FANOUT, "record_outcome", ""): Row(1, "pending-captain",
        "AD-958 _record_conversation_trust: a converged group chat credits its distinct contributors, sorted and "
        "capped at conversation_trust_max_outcomes (default 4), which rewards agreement. config/system.yaml arms it. "
        "The Captain's decision 1 on #2076 (disarm conversation_trust_enabled, or keep it as a recorded exception) "
        "is pending; this row records the exception and decides nothing"),
```
REPLACE:
```python
    (_THREAD_FANOUT, "record_outcome", ""): Row(1, "turned-off",
        "AD-958 _record_conversation_trust: a converged group chat would credit its distinct contributors, sorted and "
        "capped at conversation_trust_max_outcomes (default 4), which rewards agreement. The Captain's decision 1 on "
        "#2076 (2026-12-29, #2314) turned it off: conversation_trust_enabled is false in config/system.yaml and in "
        "the model, so the call is not reached"),
```

SEARCH:
```python
def test_the_conversation_credit_is_the_one_recorded_exception_and_waits_on_the_captain() -> None:
    """C5: AD-958 is recorded, not decided: one pending-captain row, held by _record_conversation_trust."""
    pending = {key: row for key, row in CREDIT_CENSUS.items() if row.kind == "pending-captain"}
    assert list(pending) == [(_THREAD_FANOUT, "record_outcome", "")]
    reason = pending[(_THREAD_FANOUT, "record_outcome", "")].reason
    assert "#2076" in reason and "Captain" in reason and "AD-958" in reason
```
REPLACE:
```python
def test_the_conversation_credit_is_the_one_call_that_rewards_agreement_and_it_is_turned_off() -> None:
    """C5: AD-958 is decided (#2314): one turned-off row, held by _record_conversation_trust, and the shipped flag."""
    turned_off = {key: row for key, row in CREDIT_CENSUS.items() if row.kind == "turned-off"}
    assert list(turned_off) == [(_THREAD_FANOUT, "record_outcome", "")]
    reason = turned_off[(_THREAD_FANOUT, "record_outcome", "")].reason
    assert "#2076" in reason and "Captain" in reason and "AD-958" in reason
    shipped = (_REPO / "config" / "system.yaml").read_text(encoding="utf-8")
    assert shipped.count("\n  conversation_trust_enabled: false\n") == 1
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

**BF-1170 (YYYY-MM-DD), #2314 -- agreeing in a group chat earns no trust.**
- **Why.** AD-958 credited up to four contributors of a chat that ended in agreement. The Captain decided that agreement is neither penalized nor rewarded (decision 1 on #2076).
- **Change.** `group_chat.conversation_trust_enabled` is false in `config/system.yaml`, as it is in the model. Nothing that scores dissent is added.
- **Reach.** AD-958's credit for a group chat, and nothing else. Scores earned before stay. AD-958's code stays, unused by the shipped configuration. A dream cycle still credits agents for successful episodes, group replies among them, whether they agreed or not; that is a separate decision.
- **Shown by.** `tests/test_bf1170_agreement_earns_no_trust.py`; the credit census (`tests/test_ad1428_s2_credit_census.py`) has no open exception.

```

#### Q-GK2: `DECISIONS.md` (base `:11-12`, the top of Era V)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### BF-1170 -- agreement is neither penalized nor rewarded (YYYY-MM-DD, #2314)

**Decision.** The Captain's decision 1 on #2076 (2026-12-29): agreement is neither penalized nor rewarded. AD-958's credit for the agreement of a group chat is off in the shipped configuration, so a chat that ends in agreement credits none of its contributors for the agreement. Nothing that scores dissent is added, and scores already earned stay.

**Not covered.** A dream cycle credits agents with more than one successful episode, group replies among them (`_consolidate_trust`). That rewards taking part, not agreeing, and this change does not touch it.

**Rejected.** Removing AD-958's code in the same change (larger, and not asked for); refusing the key at load time (an operator file that holds it would not boot).

**Open.** Whether AD-958's unused code is removed; whether dream consolidation should credit group replies at all (under #2076).

```

**Ledger, after the batch's tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. The probe and the readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_bf1170_agreement_earns_no_trust.py -n 0 -q -rf` | 2 failed, 1 passed (section 5) |
| R2 | C1 | the same | 3 passed |
| R3 | C1 | section 6, each mutant alone | the Red column |
| R4 | C1 | G1 and G2 of section 7 | all pass |

In R1 the `agreement` case must fail on the comparison of scores, not on the premise line. If it passes on F0, the credit is not reached and the item has no defect: stop.

**One measurement (orchestrator).** On C1, count the default-False flags that `config/system.yaml` turns on and leaves off, with the walker the census names (`scripts/check_config_profiles.py`, `default_false_flags()`). Expected 85 and 163. I derived them from the recorded 86 and 162; I did not measure the base.

## 5. Tests

| T-1 case | On F0 |
|---|---|
| `test_the_shipped_configuration_does_not_credit_agreement` | **red** |
| `test_a_group_chat_credits_nobody_for_the_conversation[agreement]` | **red** |
| `test_a_group_chat_credits_nobody_for_the_conversation[no-agreement]` | green |

Two functions, 3 cases: 2 red, 1 green. T-2 changes one existing test and two rows; the census keeps its number of tests.

**Traced by reading.** `_build_env` and `_run` are AD-958's helpers (`tests/test_ad958_conversation_trust.py:221-251`); with the flag on and four identical replies every score rises (`:268-280`), which is the red reading, and with it off nothing is recorded (`:254-265`). Importing helpers from another test module is an existing pattern (`tests/test_ad1077_group_chat_coaching.py:22`). The two helpers are plain functions, so the import collects no test twice. `_build_env`'s runtime has no `episodic_memory` and no dreaming engine, so these cases speak for AD-958's credit and not for the dream path of 2.3.

**The shipped file as an input.** Existing tests read it too (`tests/test_ad1185_config_profiles.py:512`). On a checkout whose local copy says `true`, T-1 and T-2 go red: that copy contradicts the decision, and the message is right.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Each Old text stands once in its file after the blocks. Each mutant runs T-1's file and `test_ad1428_s2_credit_census`.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `config/system.yaml` | `conversation_trust_enabled: false` | `conversation_trust_enabled: true` | T-1's first case, `[agreement]`, and the census's C5 test |
| M2 | `src/probos/routers/thread_fanout.py` | `if not getattr(cfg, "conversation_trust_enabled", False):` | `if False:` | `[agreement]` |
| M3 | `tests/test_ad1428_s2_credit_census.py` | `"record_outcome", ""): Row(1, "turned-off",` | `"record_outcome", ""): Row(1, "own-measure",` | the census's C5 test |
| control | `config/system.yaml` | `# neither penalized nor rewarded.` | `# neither penalized nor rewarded (AD-958).` | none |

Three mutants and the control; none is slow. `[no-agreement]` is a guard for the "or not" of the issue's line: none of the three mutants turns it red, because AD-958's extractor returns nothing for a chat without agreement (`tests/test_ad958_conversation_trust.py:292-302`).

**Campaign of record:** one run, with C1's tree id and the sha256 of the changed files.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command.

| Group | Files |
|---|---|
| G1 the path and its readers | `test_bf1170_agreement_earns_no_trust`, `test_ad1428_s2_credit_census`, `test_ad958_conversation_trust`, `test_ad958c_peer_correction`, `test_ad1428_s1_deliberation_shadow`, `test_ad1130_outcome_only_room_trust`, `test_ad933_group_chat_escalation` |
| G2 readers of the shipped file and the manifest | `test_config`, `test_ad1185_config_profiles`, `test_ad1270e1_config_facade`, `test_ad1270e2c_experience_models`, `test_ad1270a_capability_truth`, `test_bf926_config_readers` |
| G3 ledger (C2) | `test_ad1184_ad_ledger` |

Seventy-nine files under `tests/` name `system.yaml`; I found none beside the census that asserts this key's shipped value. The broad gate runs them all.

**Repository checks:** with `--check`: `check_config_facade.py`, `check_config_profiles.py`, `gen_config_reference.py`, `gen_capability_truth.py`; `gen_ad_ledger.py --check` (C2).

**Reviewer's checklist (properties to verify).** (a) No file under `src/` changed. (b) The census still counts the AD-958 call: the row was reworded, not removed. (c) No text claims that AD-958 was deleted. (d) Q-2's numbers equal the measurement. (e) No text claims more than that AD-958's credit is off in the shipped configuration; the dream path is named as not covered.

## 8. Pull request paragraph

> **Agreeing in a group chat earns no trust (#2314).**
>
> A group chat that ended in agreement gave up to four contributors a small trust credit (AD-958). The Captain decided that agreement is neither penalized nor rewarded, so the shipped configuration now turns that credit off (BF-1170). Nothing that scores dissent is added, and scores earned before are kept. The census of credit calls (AD-1428) records the decision instead of an open exception, and a test runs one chat with agreement and one without on the shipped value: the conversation itself records no trust outcome in either. Not covered: a dream cycle still credits agents for successful episodes, group replies among them, whether they agreed or not. Refs #2314. Refs #2076.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

**How #2314 ends (the Architect's decision; the orchestrator reports it, and the Captain may overrule it).** Ranked by correctness against the Captain's intent, honesty and cost:

1. **Chosen: the orchestrator ends #2314 by hand after the merge, with the qualification in the comment.** The Captain decided about agreement, and every line of the issue's "Change" list is carried out. The first "Done when" line is wider than that decision; the comment says so and links the item that holds the rest.
2. Leave #2314 open for the rest. As honest, but the rest is not about agreement: the issue would wait on a question that belongs to #2076.
3. Turn the dream credit off here, so that the line holds as written. It would change what successful episodes earn everywhere, which nobody has decided.

Order: record the item of 2.3 in the follow-up issue, post the comment, then end #2314.

**For #2314:**

> Done by pull request [number], merge commit [commit].
>
> **Changed (BF-1170):** `group_chat.conversation_trust_enabled` is false in `config/system.yaml`; the credit census records your decision of 2026-12-29 that agreement is neither penalized nor rewarded.
>
> **Shown:** with the shipped value, neither a group chat with agreement nor one without gives its contributors the conversation's trust credit (AD-958).
>
> **Not met as written:** the first "Done when" line says that a group chat changes nobody's trust score. That now holds for the credit for agreeing. It does not hold for everything: a later dream cycle still gives a small credit to an agent with more than one successful episode, and each group reply counts as one, whether the agent agreed or not. That rewards taking part, not agreeing, and is recorded as a separate question in [follow-up issue].
>
> **Kept:** scores already earned, and AD-958's code, unused by the shipped configuration.
>
> **The vessel:** its own `config/system.yaml` was checked on [date]: the key reads [value]; it takes effect at the next start.

The Reality Stream epic's checklist line `- [ ] #2314` is ticked by the orchestrator after the merge. On #2076, record that its decision 1 is carried out by this pull request.

## 10. Acceptance criteria

- [ ] **Issue line 1, for the credit this item owns:** with the shipped configuration a group chat gives nobody AD-958's credit, whether it ends in agreement or not; a test asserts this (T-1). The line as written is wider and does not hold for the dream path (2.3); the comment of section 9 says so.
- [ ] **Issue line 2:** #2076's line "No path rewards an agent for agreeing or for dissenting" holds for this path with the shipped configuration (T-1, and T-2's C5).
- [ ] The dream-path item of 2.3 is in the follow-up issue, and the comment links it, before #2314 ends.
- [ ] R1 to R4 gave the named results; the mutation table held; Q-2's numbers were measured.
- [ ] `git diff --cached --stat` over C1 shows five paths, and none under `src/`.
- [ ] The repository checks of section 7 and G3 pass.
- [ ] No text from section 8, no comment of section 9 and no tracker block of 3.1 holds a stem the request names.
- [ ] One full broad gate on the merged tree of the batch, then the pull request.
- [ ] After the merge, the vessel's own configuration file is read for this key and the result is in the comment.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 8 SEARCH/REPLACE blocks (Q-1 one, Q-2 two, T-2 three, Q-GK1 one, Q-GK2 one); one new file beside this contract; date placeholders 2 in the tracker blocks; T-1 2 functions, 3 cases (2 red, 1 green); mutants 3 (M1 to M3), control 1, slow 0.

**What the Captain would notice:** after the next start, a group chat in which the crew agree no longer gives its contributors a trust credit for agreeing, and no "conversation" trust event is recorded. Scores can still rise a little at a later dream cycle for crew who reply in group chats, agreeing or not, as they do today. Existing scores stay.

## 11. What this does not change

AD-958's code, its setting fields and their Pydantic defaults, the generated config reference and the facade baseline, endorsement credit, crew-session credit, the dream cycle's credit for successful episodes, the deliberation metrics of AD-1428, and scores already recorded.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2026-12-30, tree `83841b07e64d5f436ce621e67325c7904cc89742`)

| Claim | Evidence |
|---|---|
| The shipped value and its comment | `config/system.yaml:2546-2552` |
| The model's default | `config_models/experience.py:485` |
| The one guard and its call | `routers/thread_fanout.py:1280`, `:1926` |
| The sibling observer only observes | `routers/thread_fanout.py:1323-1361` |
| The census rows and C5 | `tests/test_ad1428_s2_credit_census.py:42`, `:100-104`, `:272-283` |
| The manifest's census | `docs/development/config-profiles.yaml:14-25`; a test compares only `default_false` (`tests/test_ad1185_config_profiles.py:864-866`) |
| AD-958's helpers and both readings | `tests/test_ad958_conversation_trust.py:221-302` |
| Group replies are stored as successful episodes | `routers/thread_fanout.py:1182-1249` (`success: True` at `:1213`) |
| A dream run credits more than one successful episode; only plan-mode episodes are left out | `cognitive/dreaming.py:2763-2795`, `:90-102`; `config/system.yaml:221`, `:225` |

## 14. Absence Verified (2026-12-30, same tree)

| Claim | Run | Found | Holds |
|---|---|---|---|
| Nothing else in `src/` reads the key | Grep `conversation_trust_enabled` in `src`, `tests`, `config`, `docs`, `ui/src`, `scripts` | in `src`: the field, one comment, one docstring, the guard; the rest are the documents of 2.1, `roadmap.md:693` (history) and tests | yes |
| Nothing in `ui/src` names the key | the same search, `ui/src` | nothing | yes |
| No test asserts the shipped value is true | the same search, `tests` | the flags that tests set themselves, and the census | yes |

## 15. Prior Art and Blind Spots

No outside search: the Captain made the decision, and this contract only carries it out. AD-1428's census was written to hold this decision and is reused.

- **A vessel with its own file.** Named in 2.1 and section 9; the merge alone does not prove the live result.
- **The drop of a small positive drift.** Trust rises a little more slowly for crew who agree in groups. That is the decision's effect, not a side effect.
- **Agreement is not the only thing a group chat can earn.** The first version of this contract claimed that a group chat moves no score at all; the round 1 review found the dream path of 2.3, which T-1 cannot see.
