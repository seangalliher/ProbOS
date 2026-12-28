# AD-1358 slice 4 -- in a room, her own take-back is no support for her claim

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Status:** v1.1 (section 15), ready for the build and review round 2. One item, no batch; it takes the next available gate.
**Issue:** #1750, its line "Also worth checking": is a claim that she took back in the next message still taken for a fact?
**Dependencies:** AD-1358 slices 1 to 3 (merged; slice 3 is PR #2288).
**Base:** `origin/main` `9ad98d9eb54397b85a44de993900e0c9cf1b9bcf`, read at `G:\tmp\x-retract`. Every line number is a reading of that tree.
**Number:** AD-1358 slice 4, already in use. No new number.
**Size:** one product file (3 blocks), one existing test file (1 block, 13 new nodes). No setting, event type, wire field or stored format.
**Text:** ASCII. Three stems and the ledger's status words stay out of prose, tracker and commit text; identifiers inside code are the declared exception.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded.

## 1. Problem

Slice 3 holds a claim about a shared past against stored evidence. A line of hers in one of her rooms counts as evidence when it has no past-time cue, no shared event and no uncertain wording (`_told_by_her`). A take-back such as "I was wrong about the opera, Captain." has none of the three and names the topic. So it supports the very claim it took back.

Executed by the orchestrator on the base (`r1750.probe.out.txt`): she claims a talk, takes it back in the next message, and claims it again. In all six wordings the claim was sent as it was, without a model request. The two controls of the probe told support from no support.

The claim of the first report ("you beat me twice") is not affected: game records alone decide a result (`shared_history.py:392-393`). The check is off by default.

## 2. Decisions

### 2.1 The rule

**The rows of a room are read in time order. Once a row that is not the Captain's claims a shared past on the same subject, only the Captain's rows after it count in that room. The row that holds the claim is left out whole.**

What is said after such a claim may only repeat it or take it back. The rule asks for the place of a line, not for its wording.

| Rank | Option | Verdict |
|---|---|---|
| **1** | The place in the room: after a claim, only his rows | **chosen**: holds for every wording; about ten lines in one function; reverts cleanly |
| 2 | A word list for take-backs | `_DENIAL` misses "my mistake", and it would drop each line of hers with "isn't" or "never" |
| 3 | Declare the gap | leaves an executed defect in the purpose of the check |
| 4 | None of her lines count | wrong for "I told you ...", where her line is the evidence; breaks `her-row` and `her-address` |

### 2.2 The terms, as the code has them

| Term | In code |
|---|---|
| claims a shared past | `find_shared_history_claims` finds it in the row; quotes, the ship's note, questions and uncertain sentences are passed over, as in a reply |
| on the same subject | the text of that claim, read by itself, shares as many content words as a supporting text needs (`holds`) |
| a row that is not the Captain's | `row.role != "captain"`. In a group room it can be another member's. The base already treats those rows like hers as evidence, so the rule treats them alike too |
| that room | the flag starts again for each room |

Not taken: a test of `author_id` for the flag. It would let another member's claim and take-back support hers.

### 2.3 Every row that is not his is searched for a claim, before any test of its words

This is the sketch of the consult. v1 first passed over a row that does not share the subject, on the premise that a claim cannot share more words than its row. **That premise is false.** `_words` lowercases a whole text before it takes the words, and `str.lower()` writes a capital sigma (U+03A3) as a final sigma (U+03C2) when a letter stands before it and none after it; marks such as a full stop or a backtick between them do not count. So a word at the start of a claim can have one form in the claim and another in its row (K13).

| Rank | Option | Verdict |
|---|---|---|
| **1** | The claim search runs before any whole-row test; his rows keep their test | **chosen**: the code asks what 2.1 says, of the claim's own text, and rests on no premise about parts and wholes |
| 2 | Search only once a line of hers would count, then her rows up to there | the same answers and cheaper, but a second pass over the rows; it is the next step if PK2 passes its line |
| 3 | `_words` lowercases each word by itself | cures this one cause, but the first test would still rest on the premise. It changes the claim's words, `_prompted` and the episode test of slice 3; for ASCII text nothing would change, for a dotted capital I (U+0130) the words would |
| 4 | 1 and 3 together | 3 adds nothing that 2.1 needs |
| 5 | Declare it | a stored row of ordinary text defeats the rule, and the repair is smaller than its description |

His rows need the test: without it, each of his rows would count, whatever it is about.

### 2.4 What it costs, and what stays

- **A claim that was supported when she made it stays supported** while that text is among the rows and episodes read: an earlier line, his row in another room or his words in an episode count as before.
- **Declared:** after an unsupported claim, a later true statement of hers on that subject does not count in that room. The cost is a rewrite of one sentence, or the note.
- **Declared:** a take-back still supports the claim if no detected claim stands before it in the rows read: the claim is in words the search does not find, in another room, or older than the 400 newest rows. The probe's "retraction alone" stays as it is.
- **Declared:** the Captain's own mention counts, also when he doubts the claim.
- **Declared:** the order is that of the stored times. Rows with the same time, or stored while the clock was set back, can stand in another order.
- **Declared, as on the base:** two texts share a word when `_words` gives both the same form. A word with a capital sigma right after a letter and a mark ("STF:" and the sigma, inside one sentence) has another form than the same word after a space. Such a claim is then not on the same subject by 2.2. In the same way a sound record can be missed.
- **Time:** each row that is not his is searched, up to 8 rooms of 400 rows for one claim, in the worker thread. PK2 measures it.

## 3. Operation order and commits

| Step | What |
|---|---|
| C0 | this contract. Subject: `prompts: the contract of AD-1358 slice 4`. Path: `prompts/ad-1358-s4-her-own-take-back-is-no-support-for-her-claim.md` |
| F0 | write U-2 only, on C0: 9 failed, 150 passed |
| C1 | U-1 and U-2. Subject: `dm: after her own claim in a room, only the Captain's words there support it`. Body ends `Refs #1750.` Paths: `src/probos/cognitive/dm/shared_history.py`, `tests/test_ad1358_s3_shared_history_check.py` |
| C2 | U-K1, U-K2 and the ledger pair by its generator. Subject: `trackers: AD-1358 slice 4`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` |

F0 in detail:

| Nodes | On C0 with U-2 |
|---|---|
| `test_what_follows_her_own_claim_in_a_room_is_no_evidence_for_it`, 8 | failed: `TALK` comes back, not `REVISED` |
| `test_a_claim_whose_word_has_another_form_in_its_row_still_counts_as_one`, 1 | failed at the comparison with `REVISED`: the draft comes back. A failure at its premise line is a hard stop |
| `test_a_room_still_supports_a_claim_through_other_rows`, 3 | passed |
| `test_a_claim_in_one_room_leaves_her_words_in_another_as_evidence`, 1 | passed |
| the 146 nodes of slice 3 | passed |

**F0-b, once:** the test file of v1.1 on the source file of v1 (staged tree `48e3c8825`): 1 failed (K13), 158 passed. It shows that K13 tells v1 from v1.1.

The probe file `tests/test_zz_probe_retract_bf741.py` is not part of the change and is in no commit.

**May not:** touch `_words`, `_told_by_her`, the wording patterns, `check_shared_history`, the episode part of `_texts_support`, a setting, or an existing test.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0 other than 9 failed, or a failure among the older nodes; an existing test that needs a change.

## 4. Tests

In `tests/test_ad1358_s3_shared_history_check.py`: 4 functions, 13 nodes, appended after the last test of the file. They use that file's `ship` rig: the real pipeline step and a real `ChatThreadStore`, with a scripted model. Rows are stored with `append_message_once` one second apart, because the store orders them by time alone.

| Node | Rows, oldest first | Proves | Base |
|---|---|---|---|
| K1 to K6 | her claim, then one of the probe's six take-backs | the take-back is no support | red |
| K7 `reworded` | her claim in other words, then a plain line | the rule is about any later line, and the first claim need not be the same sentence | red |
| K8 `one-row` | claim and take-back in one row | the row is left out whole | red |
| K9 `captain-after` | her claim, then his line | his words count after it | green |
| K10 `plain-before` | her plain line, then her claim | what she said before it counts | green |
| K11 `other-topic` | a claim on another subject; then such a claim and a plain line in one row | only a claim on the same subject counts | green |
| K12 | her plain line in one room; claim and take-back in a second room, which is read first | the flag ends with its room | green |
| K13 | "Good morning, Captain." and, without a space, a claim that starts with the star's name; then "I was wrong about" that star | the claim is judged by its own text, not by its row's words | red |

**K13 is real text.** The Struve catalogue of double stars writes its entries with a capital sigma and a number, and number 2398 is a nearby pair in Draco. A missing space after a full stop is a common slip. The test first asserts that the draft shares a word with the claim and none with the whole row, so it fails there if it can no longer tell the two apart. The test file writes the letter as `\u03a3`.

**Existing tests that move: none found.** Each test of the file that stores a row stores one row in one room (Grep `_said\(`: `:151, 226, 248, 266, 628`), so none depends on what follows a claim. `test_ad1156_plan_mode_side_effects.py:732` turns the check on for the reply "A plan.", which claims nothing.

## 5. Mutation table (scratch worktree of C1; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1358_s3_shared_history_check.py -q -n 0`

`SH` is `src/probos/cognitive/dm/shared_history.py`. H numbers are the nodes of slice 3's section 4, K numbers those of section 4 here.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| S7 | `SH` | `if holds(row.body):` | `if holds(_told_by_her(row.body)):` | 1 | H5 his-own-claim |
| S27 | `SH` | `holds(_told_by_her(row.body))` | `holds(row.body)` | 4 | H6 note, unsure, question, event rows |
| S44 | `SH` | `claimed = claimed or any(holds(claim.text) for claim in find_shared_history_claims(row.body))` | `claimed = False` | 9 | K1 to K8, K13 |
| S45 | `SH` | `if row.role == "captain":` | `if row.role == "captain" and not claimed:` | 1 | K9 |
| S46 | `SH` | `    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):\n        claimed = False` | `    claimed = False\n    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):` | 1 | K12 |
| S47 | `SH` | `any(holds(claim.text) for claim in find_shared_history_claims(row.body))` | `bool(find_shared_history_claims(row.body))` | 1 | K11 |
| S48 | `SH` | `            claimed = claimed or any(holds(claim.text) for claim in find_shared_history_claims(row.body))\n            if not claimed and holds(_told_by_her(row.body)):\n                return True` | `            if not claimed and holds(_told_by_her(row.body)):\n                return True\n            claimed = claimed or any(holds(claim.text) for claim in find_shared_history_claims(row.body))` | 1 | K8 |
| S49 | `SH` | `        claimed = False\n        for row in store.list_messages(thread.id, limit=_ROWS, newest=True):` | `        rows = store.list_messages(thread.id, limit=_ROWS, newest=True)\n        claimed = any(holds(c.text) for r in rows if r.role != "captain" for c in find_shared_history_claims(r.body))\n        for row in rows:` | 1 | K10 |
| S50 | `SH` | `claimed = claimed or any(` | `claimed = any(` | 8 | K1 to K7, K13 |
| S51 | `SH` | `                if holds(row.body):\n                    return True\n                continue` | `                return True` | 2 | H7 both |
| S52 | `SH` | `            claimed = claimed or any(` | `            if not holds(row.body):\n                continue\n            claimed = claimed or any(` | 1 | K13 |
| N1 | `SH` | `_ROOMS: Final = 8` | `_ROOMS: Final = 9` | 0 | control |

`\n` is a line break. S7 and S27 are slice 3's rows with their Old text on the new lines. S27 was 5 there: `claim-row` is held by the flag as well now, so it is no longer red for this mutant. S44 to S49 are the six of the consult; S50 (the flag lasts one row only), S51 (his rows count without a test) and S52 (the whole-row test of v1 is back) are added. The whole table runs again on v1.1. The other rows of slice 3's table keep their lines and need no rerun. The red counts are readings.

## 6. Generated files and focused commands

No generated or baseline file changes with C1. With C2: the ledger pair.

- **F0:** the command of section 5 on C0 with U-2 only.
- **F1:** the same command on C1: 159 passed.
- **F1-N:** `PY -m pytest tests/test_ad1358_s1_head_to_head.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad1358_s2_a2_repairs.py tests/test_ad1156_plan_mode_side_effects.py tests/test_ad986b_transcript_grounding.py -q -n 0` on C1.
- **F1-G:** `PY -m pytest` with the 35 files of `g1-tests.txt`, `-q -n 0`, once, on C1.
- `git diff --check` before each commit.

## 7. Premises to run first (plain scripts, scratch folder)

| Id | Check | Expected |
|---|---|---|
| PK1 | the probe `test_zz_probe_retract_bf741.py` on a scratch copy of C1, unchanged | `control-support` SENT AS IT IS, `control-none` REWRITTEN; the six claim+retraction REWRITTEN; the six alone SENT AS IT IS |
| PK2 | `_texts_support` of the base and of C1 on the same double: 8 rooms of 400 rows, each row 2,000 characters of ordinary sentences with the topic word in an uncertain sentence, so that nothing supports; timed. Three kinds of agent rows, each kind for itself: (a) as in round 1; (b) ordinary sentences without a word of the claim; (c) each sentence a claim on another subject | the same answer, False, for each kind; C1 is slower, because each row is searched for a claim. v1 took 3.994 s for (a), the base 1.319 s. By reading, (a) takes no longer than v1, (b) about as long as (a), and (c) is the slowest. Report the six times. Over 5 seconds for one claim in any kind comes back to the Architect, with option 2 of 2.3 as the next step |
| PK3 | the base's and C1's `_texts_support` on 20 rooms you write without a detected claim in a crew row | the same answer for each |
| PK4 | the reviewer's `projection_probe_v2.py`, a copy, with the tree of C1 as its argument, from a fresh folder | it prints `"support_returned": false` and then stops at its own line `assert actual is True`: the finding no longer reproduces |

All four run on v1.1. PK4 is the one to run first.

## 8. Implementation

Blocks apply in document order. Paths are from the repository root.

### U-1: `src/probos/cognitive/dm/shared_history.py` (three blocks, base `:10`, `:365`, `:376-379`)

SEARCH:
```python
   in her episodes. Without a verdict that claim stays as it is.
```
REPLACE:
```python
   in her episodes. In a room, once a claim on the same subject is found in a row that is not his, only his rows after
   it count. Without a verdict the claim under check stays as it is.
```

SEARCH:
```python
    and a cut claim can no longer be told from other text. The rows of her rooms hold her replies uncut.
```
REPLACE:
```python
    and a cut claim can no longer be told from other text. The rows of her rooms hold her replies uncut.

    The rows of a room are read in time order. Once ``find_shared_history_claims`` finds a claim that shares enough
    content words in a row that is not the Captain's, only his rows after it count there: a later line may only repeat
    that claim, or take it back. The row with the claim is left out whole.
```

SEARCH:
```python
    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):
        for row in store.list_messages(thread.id, limit=_ROWS, newest=True):
            if holds(row.body if row.role == "captain" else _told_by_her(row.body)):
                return True
```
REPLACE:
```python
    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):
        claimed = False
        for row in store.list_messages(thread.id, limit=_ROWS, newest=True):
            if row.role == "captain":
                if holds(row.body):
                    return True
                continue
            # Not after a test of the whole row: ``lower()`` can give a word another form there than in the claim.
            claimed = claimed or any(holds(claim.text) for claim in find_shared_history_claims(row.body))
            if not claimed and holds(_told_by_her(row.body)):
                return True
```

### U-2: `tests/test_ad1358_s3_shared_history_check.py` (one block, base `:781-782`, the end of the file)

The SEARCH is the last two lines of the last test. The new nodes stand after it, at the end of the file.

SEARCH:
```python
    assert ctx.response_text == strip_intent_self_tag(draft + _note(claim))
    assert ship.runtime.llm_client.requests == []
```
REPLACE:
```python
    assert ctx.response_text == strip_intent_self_tag(draft + _note(claim))
    assert ship.runtime.llm_client.requests == []


# -- slice 4: what follows her claim in a room is no evidence for it, unless the Captain said it ------------------
# Contract: prompts/ad-1358-s4-her-own-take-back-is-no-support-for-her-claim.md


PLAIN = "The opera sounded dull to me."
OTHER = "You told me last week that the warp coil hums."

#: Rows of one room, oldest first. Without the claim before it, each last line would support ``TALK``.
ECHOES = {
    "topic-only": [("agent", TALK), ("agent", "I was wrong about the opera, Captain.")],
    "never-told": [("agent", TALK), ("agent", "Sorry, I was wrong: you never told me the opera bored you.")],
    "take-it-back": [("agent", TALK), ("agent", "I take that back, the opera did not come up.")],
    "made-it-up": [("agent", TALK), ("agent", "I made that up. The opera bored you is something I invented.")],
    "mistake": [("agent", TALK), ("agent", "That was my mistake about the opera.")],
    "correction": [("agent", TALK), ("agent", "Correction: the opera was never discussed between us.")],
    "reworded": [("agent", "We talked about the opera yesterday."), ("agent", PLAIN)],
    "one-row": [("agent", f"{TALK}\nI was wrong about the opera, Captain.")],
}

STILL_EVIDENCE = {
    "captain-after": [("agent", TALK), ("captain", "The opera was dull.")],
    "plain-before": [("agent", PLAIN), ("agent", TALK)],
    "other-topic": [("agent", OTHER), ("agent", f"{OTHER}\n{PLAIN}")],
}


def _heard(ship: Any, rows: list[tuple[str, str]], *, room: str = "") -> None:
    """Stores ``rows`` in a room one second apart: the store orders the rows of a room by their time alone."""
    room = room or ship.thread
    start = ship.threads.get_thread(room).last_active_at
    for index, (role, body) in enumerate(rows, 1):
        stored = ship.threads.append_message_once(
            room, message_id=f"{room}:{index}", author_id="captain" if role == "captain" else AGENT_ID,
            role=role, body=body, created_at=start + index,
        )
        assert stored is not None and stored.body == body


@pytest.mark.parametrize("case", list(ECHOES))
async def test_what_follows_her_own_claim_in_a_room_is_no_evidence_for_it(ship: Any, case: str) -> None:
    _heard(ship, ECHOES[case])

    assert await _check(ship.runtime, TALK) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


async def test_a_claim_whose_word_has_another_form_in_its_row_still_counts_as_one(ship: Any) -> None:
    star = "\u03a32398"  # a double star of the Struve catalogue: a capital sigma and its number
    draft = f"You told me last week about {star}."
    row = f"Good morning, Captain.{star} is the double star you told me about last week."
    [claim] = _built("find_shared_history_claims")(row)
    words = _built("_words")
    # premise: ``lower()`` writes a final sigma in the row, so the draft shares its word with the claim alone
    assert words(draft) & words(claim.text) and not words(draft) & words(row)
    _heard(ship, [("agent", row), ("agent", f"I was wrong about {star}, Captain.")])

    assert await _check(ship.runtime, draft) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize("case", list(STILL_EVIDENCE))
async def test_a_room_still_supports_a_claim_through_other_rows(ship: Any, case: str) -> None:
    _heard(ship, STILL_EVIDENCE[case])

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []


async def test_a_claim_in_one_room_leaves_her_words_in_another_as_evidence(ship: Any) -> None:
    second = ship.threads.create_thread(title="Ezri, later", participants=[AGENT_ID]).id
    _heard(ship, [("agent", PLAIN)])
    _heard(ship, ECHOES["topic-only"], room=second)
    order = [thread.id for thread in ship.threads.threads_for_participant({AGENT_ID})]
    assert order == [second, ship.thread]  # premise: the room with the claim is read first

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []
```

### U-K1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C2)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1750 (YYYY-MM-DD), AD-1358 slice 4 -- in a room, what an agent says after a claim the check finds there no longer supports it.**
- **Why.** She claimed a talk, took it back in the next message and claimed it again. "I was wrong about the opera" names the topic, so the check of slice 3 took it for a record of the talk and let the claim through.
- **Change.** Once the check finds a claim on the same subject in a row that is not the Captain's, only the Captain's rows after it count in that room as a record of it. What she said before that row, his words, her other rooms and the episodes count as before.
- **Cost.** After a claim without a record, a later true statement of hers on that subject does not count in that room: she rewrites one sentence, or the reply gets the note.
- **As before.** A take-back still counts as a record when the check finds no claim before it in the rows it reads. The check stays off until the Captain turns it on. Game records alone decide a claimed result.
- **Contract.** `prompts/ad-1358-s4-her-own-take-back-is-no-support-for-her-claim.md`. Tests: `tests/test_ad1358_s3_shared_history_check.py`.

```

### U-K2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C2)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1750 -- AD-1358 slice 4: what follows a claim in a room is no record of it (YYYY-MM-DD, #1750)
- **The rule.** Rows are read in time order. After a row that is not the Captain's and in which the check finds a claim on the same subject, only the Captain's rows count in that room, because a later line may only repeat the claim or take it back. The claim is judged by its own words, not by those of its row.
- **The place decides, not the wording.** A list of take-back words would miss the next one and drop sound lines with "never" in them.
- **Accepted.** A true statement of hers after an unsupported claim does not count there. A take-back without a claim the search finds before it, in the rows read, still counts.
- **Rejected.** Leaving out all of her lines: for "I told you ..." her line is the record.

```

## 9. Verified Against Codebase (2026-12-27, `G:\tmp\x-retract`, commit `9ad98d9eb`)

| Claim | Evidence |
|---|---|
| The loop, its one condition and its docstring | `cognitive/dm/shared_history.py:361-380` |
| A line of hers counts without the three wordings | `shared_history.py:316-324` |
| What a claim is; what is passed over | `shared_history.py:234-273` |
| `need` is 1 for `TALK` (two content words, "oper" and "bore") | `shared_history.py:214-221, 367`; `_COMMON`, `:144-157` |
| Result claims are decided by the game records | `shared_history.py:387-393` |
| The function runs in a worker thread, called at one place | `shared_history.py:405` |
| Rows are ordered by `created_at` only, oldest first of the newest | `threads/__init__.py:1625-1630` |
| Rooms: last used first | `threads/__init__.py:1717-1730` |
| `append_message_once`: its parameters, the form of an id, and that a later time moves `last_active_at` | `threads/__init__.py:1429-1456, 1575-1580`; `:121` |
| An agent's row without a marker is stored byte for byte | `cognitive/dm/bypass_egress.py:153-157`; `threads/__init__.py:1485-1503` |
| `create_thread(title=, participants=)`, `get_thread` | `threads/__init__.py:301-311, 358-363` |
| Roles are `captain`, `agent`, `system` | `threads/__init__.py:1448` |
| The names U-2 uses | `tests/test_ad1358_s3_shared_history_check.py:37, 41, 43, 51, 96, 133` |
| 146 nodes in that file | slice 3's contract, section 4; not counted again |
| The ledger pair's paths | `git show --stat 9ad98d9eb^1` |

**Each SEARCH stands once** (Grep and reading of the whole block): `shared_history.py:10`, `:365`, `:376-379` (line 378 is the one match of `_told_by_her(row.body)`); the test file `:781-782` (line 781 is the one match of `strip_intent_self_tag(draft + _note(claim))`); `PROGRESS.md:1-2`; `DECISIONS.md:11-12`.

**For v1.1, read in the candidate of v1 (`G:\tmp\bld-gatea2n`):** `_words` lowercases the whole text (`shared_history.py:218`); a claim's text is cut out of its row (`:265-271`); no claim's edge parts a word, because quotes are blanked from quote mark to quote mark (`lookup_claim.py:57-58`) and the marks skipped at an edge hold no letter or number (`_LEAD`, `:83`), so lowercasing is the one cause I found; a capital letter after a full stop starts a new sentence (`_INNER_STOP`, `:79-82`).

**Run by the orchestrator, not by me:** the probe of section 1; v1's F0, F1, mutants and PK1 to PK3; the reviewer's probe on v1. **Read only, not run:** each count of v1.1, K13 with its full stop (the reviewer ran a backtick there), the times of PK2 on v1.1.

## 10. Absence Verified (2026-12-27)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No second caller or test of `_texts_support` or `_told_by_her` | Grep `_texts_support\|_told_by_her\|shared_history` in `*.py, *.yaml, *.toml, *.ts, *.tsx` | both names only in `shared_history.py` (`:9, 316, 361, 378, 405`) | yes |
| No existing test stores a second row in a room | Grep `_said\(\|append_message\|threads\.` in the test file | the definition and five calls, one in each test | yes |
| `_words` of this module has no test and no caller outside it | Grep `_words\b` in the module and in the slice's test file of v1's candidate; Grep `dm\.shared_history\|shared_history import\|_built\("_` in its `*.py` | four callers in the module (`_claim_in`, `_prompted`, `holds`, `_supported`); no test names it before K13 | yes |
| The new test names are free | Grep `PLAIN\|_heard`, then `\b(OTHER\|ECHOES\|STILL_EVIDENCE)\b`, in the test file | none | yes |

## 11. Prior Art and Blind Spots

- **Internal:** slice 3 (its section 17.4 declares that a line of hers in other words can support a later claim; this slice narrows that); BF-741 (its episode mark comes from the write ledger alone, so it does not cover a claim that was taken back); AD-986b (her own rooms as evidence).
- **External:** none searched: a rule about the order of rows in the ship's own store, inside a design whose prior art slice 3 recorded. `docs/research/reference-projects.md` was not examined; date used: 2026-12-27.
- **Blind spots looked at:** claim and take-back in one row (K8); two rooms (K12); another member's rows in a group room (2.2); rows with the same time (2.4); her words with the ship's note under them, where the words are still found as a claim and the note is not; the cost of the claim search on long rows (PK2). Missed in v1 and found by review round 1: a part of a text can have words that the whole does not (2.3, K13).
- **Considered, later:** a take-back that recall returns from an episode when the Captain asks about the topic. It is a recall question; one line on #1754.

## 12. Acceptance criteria

- [ ] The issue's question is answered by K1 to K8 and K13: a claim that the check finds in a room is not supported by what she says after it there.
- [ ] 13 new nodes pass; 9 were red before the change; the older nodes of the file pass unchanged.
- [ ] F0-b: K13 alone is red on the source of v1.
- [ ] Each mutant of section 5 has the stated count; the control has 0.
- [ ] PK1 to PK4 end as stated; no time of PK2 is over 5 seconds.
- [ ] No setting, generated file or existing test changes; no switch is armed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 4 `U-` headings in document order (U-1, U-2, U-K1, U-K2): 6 SEARCH/REPLACE blocks (`shared_history.py` 3, the test file 1, `PROGRESS.md` 1, `DECISIONS.md` 1), no new file besides this contract. Paths: C0 1, C1 2, C2 4. Placeholders: the date, twice. No block count differs from v1. Nodes 13, 9 red and 4 green on the base; the file has 159. Mutants 11, in the order of section 5 (1, 4, 9, 1, 1, 1, 1, 1, 8, 2, 1), controls 1.

## 13. PR paragraph, tracking, what this does not change

> **#1750, AD-1358 slice 4.** The check of a claimed shared past took an agent's own take-back for a record of the talk: she claimed it, said "I was wrong about the opera", claimed it again, and the claim was sent. Now, once the check finds a claim on the same subject in a row that is not the Captain's, only the Captain's rows after it count in that room. What stood before that row, his words, other rooms and episodes count as before, and so does a take-back with no claim found before it. After a claim without a record, a later true statement of hers on that subject does not count in that room. The check stays off by default. Refs #1750.

**Tracking.** U-K1, U-K2 and the ledger pair. After the merge: the line of section 11 on #1754, then the ending comment of the consult on #1750. Nothing of #1750 is left to build.

**No entry for #2066 here.** That its tool for reading older traces is an addition belongs on #1754 and in the contract of AD-1421 slice 3. An entry in this change would record a decision about code it does not touch.

**Not changed:** what a claim is, the three wordings, the revision and the note, the episode evidence, the game records, group and federated replies, recall, any setting.

## 14. Review brief (GPT Diff Reviewer; round 2 reads the delta from v1 and the properties below)

Verify these properties of C1. (1) In one room, after a row that is not the Captain's and in which `find_shared_history_claims` finds a claim whose own text shares enough content words with the claim under check, no later row counts unless its role is `captain`; the row with the claim does not count either. (2) A Captain's row that shares enough words counts wherever it stands. (3) A crew row before the first such claim counts exactly as on the base. (4) A claim on another subject, or in another room, takes no evidence away. (5) For rooms without such a claim, `_texts_support` gives the base's answer: the test of each row is then the base's own. (6) The episode part and `_words` are unchanged, and nothing is written. (7) The 9 nodes are red on the base for the stated reason and the 4 controls are green there. (8) The two docstrings and the tracker text say no more than the code does. (9) The finding of round 1: no test of a whole row stands before the claim search for a row that is not the Captain's, his rows still need enough shared words, and K13 is red on v1 and with S52. Section 2.2 states that another member's row counts like hers, 2.4 what still supports a claim and what the rule costs; report them only if the code does more or less than they say.

## 15. Revision 1 (v1.1, 2026-12-27, after review round 1)

Round 1 on v1 (staged tree `48e3c8825`): NOT READY, one P2, size findings 0. Decision `r1a2`: repair it.

- **R1-F1, a claim on the subject was passed over before it could count as one.** Reach: ordinary. Both rows are valid stored text and no fault is injected; it is rare, and the base gives the same wrong answer. The first test of v1's loop rested on a premise of 2.3 that is false. The test is gone for rows that are not the Captain's and stays for his.
- **The choice:** ask the claim itself, not change how words are read (2.3, ranks 3 and 4).

**What changed, by place:** the header; 2.2 (one row), 2.3, 2.4 (two entries); section 3 (F0, F0-b, "May not"); section 4 (K13); section 5 (S7, S44, S50, S51, S52); sections 6 and 7 (F1, PK2, PK4); U-1, all three blocks (two docstrings and the loop); U-2 (one test); U-K1 and U-K2 (they name the claim the check finds); sections 9 to 14.

**Unchanged:** the rule of 2.1, `_words`, the 12 nodes of v1, the four labels, the block counts, the paths and the commit subjects.

**Counts, v1 to v1.1, by reading:** functions 3 to 4; nodes 12 to 13; red on the base 8 to 9, controls 4; the file 158 to 159; F0 8 to 9 failed, 150 passed as before; F1-N, F1-G as before. Mutants 10 to 11: S7 and S51 have other text and the same counts, S44 goes from 8 to 9, S50 from 7 to 8, S52 is new with 1.

**The build** starts again from the base with this file; it is not a patch on v1's candidate.
