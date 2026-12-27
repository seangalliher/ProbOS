# AD-1358 slice 3 -- a shared past nobody raised is checked against the record before it is sent

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.1, after review round 1; section 16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.2, after review round 2; section 17)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.3, after review round 3; section 18)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 (v1.4, after review round 4; section 19)
**Status:** v1.4, ready for the rebuild and review round 5. Item 2 of a batch of two; the other is slice 2 of AD-1421 (#2066), `prompts/ad-1421-s2-three-more-kinds-of-reply-keep-their-tool-trace.md`, which holds the batch's commit order.
**Issue:** #1750, acceptance 1 (the unprompted claim).
**Dependencies:** AD-1358 slices 1 and 2 (merged). No code of the other item.
**Base:** `G:\tmp\bld-s2guard` = `origin/main` `9b5fc0689362` + AD-1379 slices 1 and 2 + BF-1145. Every line number below is a reading of that tree. v1.2 is built on the final tree of the AD-1379 batch, and v1.3 and v1.4 on the base of v1.2, `654168911b29`; the 26 SEARCH texts are those of v1.
**Number:** AD-1358, already in use. No new number.
**Size:** five product files (one new), one new test file with 146 nodes, seven test files with a small change, one new setting, off by default.
**Text:** ASCII. Three stems and the ledger's status words stay out of prose, tracker and commit text; existing identifiers inside code are the declared exception.

**Captain's standing rules (2026-12-22):** never pipe long inline Python through PowerShell; save a `.py` file and run it. "Access is denied (os error 5)" before a command starts is reported as a possible Defender block, not reworded. Defender settings are never changed.

## 1. Problem

Asked only "Hello Ezri", with a game about to start and no game on record, Ezri answered: "Last time you beat me twice, so I'm not feeling cocky." Nobody had raised it and nothing stored supports it. Slice 1 gives her the recorded tally during a game. Slice 2 marks a claimed lookup that no tool ran. Neither looks at a claimed shared past.

The words she makes up are also stored as her episode, so a later turn can take them for a memory.

## 2. Decisions

### 2.1 Where the check sits, and what it reads

| Rank | Option | Verdict |
|---|---|---|
| **1** | Its own step, `step_4q_shared_history_check`, after `step_4n` and before `step_4m`, one-to-one only | **chosen**: after the re-roll of 4j, so it reads the final draft; before the guard, storage and the notices, so the episode holds the checked text; 4m keeps its promise never to rewrite |
| 2 | Inside 4m | breaks that promise |
| 3 | After storage, as a log only | the made-up memory is kept and sent |
| 4 | A stronger prompt line only | the cue exists, and the claim came anyway |

It reads the draft and the Captain's message. Only when a claim is found does it read stored evidence (2.3).

### 2.2 What an unprompted shared-history claim is, in code

Slice 2's detector looks for a claimed search. This is another question, so it is a new detector in a new module; it uses slice 2's quote mask under a public name.

A **claim** is one sentence of the reply, outside quotes, that has both:
- **a past-time cue:** last time/night/week/month/year/game/match/round, yesterday, the other day, previously, N days ago, twice, N times, "remember when", "in our last";
- **a shared event:** a result (`you beat me`, `I beat you`; `won` or `lost` only beside a game word) or a talk (`you` or `we` told, said, agreed, discussed, played and the like; `I told you`).

**The sentence, for the search.** A stop inside a number, a lower-case name or a listed short form, and three dots before a small letter, do not end it. The search reads a masked copy of the reply: quotes blanked, tags and links as NUL. A sentence with a tag inside it is found too (v1.2). A slip of the masks costs a missed claim, a note too many, or a note that quotes too much or too little; it does not decide what is replaced (2.4).

Passed over: a question (except "remember when"), an uncertain sentence ("I'm not sure", "I think", "I don't remember"), a condition before the event ("if", "maybe"), "beat me to it".

**Unprompted** means that his message did not raise it: for a talk, no shared content word (first four characters, common words left out); for a result, no word of winning or losing. What he raised is AD-981b's ground and is left alone.

| Rank | Option | Verdict |
|---|---|---|
| **1** | Rules, precision first | **chosen**: free, readable, a miss leaves today's reply |
| 2 | A model call on every reply to find claims | a cost on every turn, and a judge that can itself make things up |
| 3 | Slice 2's detector widened | mixes two questions and two records |

### 2.3 What decides: stored evidence

| Claim | Evidence | No verdict (that claim stays as it is) |
|---|---|---|
| a result | the game records between her and the Captain over every game type: at least the claimed number on the claimed side | no records store, no game service, or any type that could not be counted |
| a talk | one stored text that shares a content word (two when the claim has three or more): his rows and her rows in up to 8 of her rooms, 400 newest rows each, or his words in one of her 100 newest episodes; for a game, any recorded game | no conversation store, or no content word |

**What does not count (v1.2).** Otherwise a claim she made once could support itself.

- **Her row, line by line:** a line with a past-time cue, a shared event or uncertain wording (the three lists of 2.2). Her earlier claims that 2.2 finds have the first two. The note of 2.5 begins "No stored record", which is on the third list.
- **What an episode keeps of her own words:** not read. The writers cut them at several lengths (100 characters in `cognitive_agent.py:13370`, 400 in `:13592`, 500 in step 5), and a cut claim can no longer be told from other text. The rows hold her replies uncut. Of an episode the words after the label `[1:1 with ...] Captain:` count, which step 5 and the shell write.

`read_head_to_head` returns None for "nothing recorded" and for "could not be counted". A new keyword, `none_recorded_is_zero`, off by default, tells them apart. Its one present caller is unchanged.

### 2.4 The one bounded revision

| Rank | Option | Verdict |
|---|---|---|
| **1** | She rewrites **the one sentence**; the rest of the reply stays byte for byte | **chosen**: her voice, the smallest change |
| 2 | She rewrites the whole reply | puts sound text at risk |
| 3 | The ship deletes the sentence | the ship editing her words |

**When a sentence is replaced (v1.2).** The search only proposes a place. `_replaceable` then looks at that place in the reply itself and asks for all of these; if one fails, no call is made and the claim gets the note of 2.5:

| Asked of | Test |
|---|---|
| the reply | apart from tags with both their ends (`<...>`; `[...]` that no `(` follows), it holds none of `< > [ ]`, a backtick, a double quote, a vertical bar, a backslash. Single quotation marks are not looked for. |
| the sentence | printable characters; no tag; none of `* _ ~ # ( )`; no stop before its end |
| its start and its end | the start or end of the reply, an empty line, or a stop, white space and a capital. A full stop counts after a word in small letters or of five letters or more, because another capitalised word can be a short form (`Adm.`) |

The replacement is one slice of the reply, so the text on both sides of it is kept as it is.

At most one call for a reply, for the first unsupported claim. She is told: "The ship looked for a stored record of that event and found none. That does not mean it never happened. Write one sentence to stand in its place, in your own voice and with the same purpose. Leave the past event out, or say plainly that you are not sure of it. Do not say that it did not happen. Use plain text without formatting. Output only that sentence."

Her answer is taken only if it passes these tests. They know characters and listed wording, not grammar:

| Test | Refused | Kept |
|---|---|---|
| length | more than 300 characters, or empty | |
| content (v1.3) | text without two ASCII letters side by side: `.`, `!`, `...`, `5.` | `Ready.` |
| plain | a character that is not printable (`str.isprintable`: line breaks, both control ranges, zero-width marks, white space other than the space), `"`, curly double quotes, a backtick, `[ ] < >`, `* _ ~ #`, a vertical bar, a backslash; a list mark at the start (`- `, `+ `, `1. `, `1) `) | an apostrophe, a dash, a number, a colon, a bracket `( )`; one pair of `"` around the whole is taken off |
| one sentence | a word after `.`, `!` or `?`, or after an ellipsis sign that no small letter follows; no stop at the end; a short form outside the list before another word (`Adm. Pulaski`) | the inner stops of 2.2: `3.5`, `Dr. Pulaski` |
| no claim | what 2.2 finds | |
| no denial | `never`, `none`, `nothing`, `neither`, `nobody`, `no one`; `not` or `n't` after did, have, has, had, is, was, were, are, and `'s not`; "do not have", "could not have" and their like; "there was no", "we had no", "no such", "no earlier"; false, wrong, mistaken, invented and their like; "made it up"; "yet to"; "our first game", "first time we" | the uncertain wording of 2.2 ("not sure", "I don't remember", "no record"), which is taken out before the test; "I'm not feeling cocky"; "can't wait" |

The denial test is wide on purpose. A sound sentence that it refuses costs the plain note of 2.5; a denial that it lets through tells the Captain something the search did not show. It knows the listed forms only.

### 2.5 The honest sentence

When the sentence is not replaced (2.4), when the call fails, times out, or gives something that is not taken, and for any further unsupported claim, her words stay and the ship adds:

`[No stored record was found for this: "Last time you beat me twice, so I'm not feeling cocky."]`

It says what the ship did and found. The ship's own words do not say that the claim is false. The quote is cut at 120 characters; its quotation marks, backticks and brackets are written as `'`, `(` and `)`, so a quoted tag is no second tag.

### 2.6 Cost, failure and budgets

| Case | Cost |
|---|---|
| switch off (default) | nothing read, no call, the reply byte for byte |
| on, no claim | no read, no call |
| on, a supported claim | reads only |
| on, an unsupported claim in a plain sentence of a plain reply (2.4) | reads and **one** request to the model gateway, for the standard tier and no other, 160 tokens out; the step's wait for it is a 20-second timer |
| on, an unsupported claim elsewhere | reads only, and the note |

A failed read leaves the reply as it is with a warning; a failed call gives 2.5. Up to 4 claims of a reply are checked.

**The gateway (v1.1).** `exact_tier=True` keeps the request on the standard tier: without it a failed standard tier is followed by fast and deep. How often the gateway sends one request is its own rule and not this step's: it sends again after an empty completion (BF-612) and after a 429 (AD-617), as for its other callers. Each sending has the same 160 tokens, and the one timer covers them together.

**The 20 seconds (v1.2).** When the timer fires, the step tells the call to stop, does not wait for it to end and drops what it still returns. An answer is taken only when the event loop's clock has not passed the limit at the moment the step takes it. The timer runs on the event loop: work that holds the loop delays the step as well, so the wait itself can be longer than 20 seconds then. A cancel from outside passes on.

**The reads (v1.1; measured in review round 1).** Four talk claims over eight rooms: 36 SELECTs and four episode reads. `k=100` caps what an episode read returns, not what it scans: each read fetches the whole episode collection (300 rows in the review's data, so 1,200 for four), in a worker thread since AD-1390. Four result claims over two game types: eight listings and eight record reads. The reads have no time limit.

**Not strictly read-only (v1.1).** `recent_for_agent` renews the checksum of a row whose checksum is old or stale (`episodic.py:2171-2187`), here as for its other callers, in plan mode too. It changes `content_hash` and `_hash_v`, no word of the episode, and the row then matches. This step writes nothing else but the log.

**Budgets.** `dm_agentic.token_budget` counts the loop's own calls, and this one, like 4j's, is not among them. The crew attention budget governs reactions and duty, and an answer to the Captain is neither. No trust score is read or written: a missing record is not a fault. No recall activation is recorded.

### 2.7 Honesty, and not a second censor (SD-12, SD-13)

- The switch turns a check on. It is no dial for how honest she is.
- The ship's note does not call her claim false. He sees her own sentence, first or rewritten, and the ship's plain note where one was added.
- Without a verdict, that claim stays as it is; another claim in the reply can still get the note. Tone, opinion and feeling are no part of the detector.
- The log can itself be checked (v1.1). One INFO line for each claim found, with the agent, up to 120 characters of the claim and the outcome: `supported`, `no record found`, `not known`, `raised by the Captain`, or `not looked at` (from the fifth on). A claim whose read fails has the step's warning instead, and the claims after it have no line. A correction keeps its own warning, which names the thread. A reply without a claim logs nothing.

### 2.8 The switch

`dm_agentic.shared_history_check_enabled`, default false, armed only by a boolean `true`. The field is strict (v1.1): a quoted `"true"`, `"yes"` or `"on"` and the number 1 are refused when the config is loaded, with the field's name, and by the HXI config save with 422 (`routers/config.py:293-295`). `false`, an absent field and the default behave as before. Unquoted `yes` and `on` are booleans to the YAML reader, so they are `true`. The step's own `is True` stays, for a value set past the model. It changes her words and costs a call, so turning it on is the Captain's word, after he has read what it would touch. It is not under `write_claim_guard.enabled`, which is on by default. Limits and tier are constants: no one has asked to tune them.

### 2.9 The SD-7 line, recorded and not in this slice

`recall_confidence_gating_enabled` (default false, `config.py:1037` in the audit) builds the cue that tells an agent to report an empty recall. `docs/development/standing-decisions-audit.md:33, 75` lists it as SD-7 against #1750. **It is not part of this issue's acceptance. Its default stays false until #1859's baseline is measured,** and then goes to the Captain as its own question.

## 3. Operation order and commits

C0, C3 and the gate are in the other contract's section 3.

| Step | What |
|---|---|
| F0-H | write Q-H6's file only, on the unchanged product (the tree of C1): 146 failed |
| C2 | **this item**: Q-H1 to Q-H14, then the two generated files of section 6. Subject: `dm: a shared past nobody raised is checked against the record, off by default`. Body ends `Refs #1750.` |

**The sequence for v1.3:** rebuild C2; the focused commands of section 7; the ten mutants S7, S12, S13, S27 to S30, S33, S42 and S43 (the lines of the others are those of v1.2); stage in full; review round 4.

**May not:** arm the switch, touch step 4m, the group subset, recall, or `recall_confidence_gating_enabled`.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; F0-H other than 146 failed; an existing test outside the seven named files that needs a change; a baseline count other than those of section 6.

## 4. Tests

New file `tests/test_ad1358_s3_shared_history_check.py`: 35 functions, 146 nodes, **all red on the base**, which has none of this code. On v1.2's C2 (`e48355f3`), 7 are red and 139 green (last column; empty means green). The counts are by reading.

| Node | Proves | Red on v1.2 |
|---|---|---|
| H1 | **acceptance 1, the whole pipeline**: greeting, active game, nothing recorded; the reply holds no such claim, the rest is untouched, the log names it, the episode stores the checked text | |
| H2 | **acceptance 2**: two recorded games support it; unchanged, no call | |
| H3 (4) | the claimed number on the claimed side | |
| H4 (3) | no service, no store, unreadable records: no verdict, unchanged | |
| H5 (7) | a talk supported by his row, her row, an episode, or his own words about the past; by an address in his row with `https` and with `www`, and in hers with `https` (R3-F1) | 2 |
| H6 (6) | no evidence: her own claim, the ship's note, an uncertain line, a question, an event without its time, her stored claim | |
| H7 (2) | a claim with three content words needs two; `https` in both texts is no shared word (R3-F1) | 1 |
| H8 (2) | what the Captain raised is left alone | |
| H9 (9) | wording that is no claim | |
| H10 (6) | wording that is, with side and number | |
| H11 (33) | a revision that is not taken: her words and the note. Six of v1, seven denials, two with a second sentence, six with formatting, one without a stop; finding F3: `.`, `!`, `...`, a C1 control character, a digit, a zero-width mark; F7: `Adm. Pulaski ...`; R3-F2: two circled digits, two superscripts, two Roman numeral signs, a word in Cyrillic | 4 |
| H12 (5) | the call raises, hangs, comes after the limit (F5), has no client, or answers with an error: the same | |
| H13 | two claims: one call, one note | |
| H14 (2) | off, or not literally true: nothing read | |
| H15 | on, without a claim: nothing read | |
| H16 | a failed read: unchanged, with a warning | |
| H17 | the note's text and limits; a tag in the quote is no tag. It looks for a capability-gap phrase in one sample | |
| H18 | the step's place, one-to-one only | |
| H19 | what the model is asked, and of which tier | |
| H20 | a bold sentence keeps its marks | |
| H21 | `none_recorded_is_zero` | |
| H22 (5) | finding 1, **the real loader**: `true` arms the step; three quoted words and the number 1 are refused at load | |
| H23 (4) | finding 2, **the whole pipeline with the real divergence step**: an emotion tag before, before and quoted, inside the reply, or after; the sentence is replaced and the tag kept | |
| H24 (2) | the replaced sentence between a bracketed tag and the end, and between empty lines | |
| H25 (7) | plain honest sentences are taken | |
| H26 (2) | finding 4, **the real gateway** over a mock transport: a failed standard tier is followed by no other; an empty completion is sent again on the same tier | |
| H27 | finding 8, the real gateway: a transport that is slow to stop; the note, no waiting, and the call owned until it ends | |
| H28 | a cancel from outside passes on and stops the call | |
| H29 (4) | finding 9: four of the five outcomes in the log (H1's claim is the fifth) | |
| H30 (6) | F1 and F2, **the real step 5 and the real episode store**: what an episode kept of her reply: a cut note, a plain cut claim (the control), claims cut after `Dr.` and `2.`, a cut link, a whole link | |
| H31 (2) | finding 10, the real episode reader: her own episode counts, another agent's does not | |
| H32 | finding 7, the real episode reader: the checksum is renewed and nothing else of the row changes | |
| H33 (17) | F2, F4 and their family, the real step, 17 drafts that fail a test of 2.4: the reply whole, the note, no call | |
| H34 (3) | F2 and F4, **the whole pipeline with the real divergence step**: the review's tag in quotes, its tag in backticks, its link with parentheses | |
| H35 (2) | F1's family, the real episode store: her words in another writer's episode, a reflection cut at 100 characters and a thought | |

Sum: 1+1+4+3+7+6+2+2+9+6+33+5+1+2+1+1+1+1+1+1+1 = 89 for H1 to H21; 5+4+2+7+2+1+1+4+6+2+1 = 35 for H22 to H32; 17+3+2 = 22 for H33 to H35; 146. The numbers are those of this table; in the file H35 stands after H30, and H33 and H34 at the end. Red on v1.2: 2+1+4 = 7.

**H12 "late" does not depend on the speed of the host.** The scripted call blocks the loop until the loop's clock has passed its own start plus the limit. Its start is later than the step's, so it returns after the step's limit, however slow the host is. On v1.1 the finished task was taken all the same. The gateway is not used here: its answer needs more turns of the loop, so v1.1 could time out by chance and the node would prove nothing.

**F6 has no node:** the two calls behave alike for a coroutine. Its proof is the search of PH7.

**What the doubles prove less.** `_Model` stands in for the gateway in all but H26 and H27: it has no tiers, no second sending and no transport. `_Episodes` returns only the reader's own episodes since v1.1 (finding 10); it does not scan, cut or renew anything.

**Existing tests that move (7 files, 8 blocks):** the step lists (`test_ad811a_a2ui_choice.py:329`, `test_ad1156_plan_mode_reply_tags.py:430`, `test_ad1156_plan_mode_side_effects.py:731, 802`), the count 24 -> 25 (`test_ad934_deliberate.py:240-241`), and the setting (`test_ad1152_agentic_correlation.py:307`, `test_ad1270e1_config_facade.py:1612`, `test_ad1270e2i_agentic_models.py:296`). None gets weaker. Read and not moving: `test_ad1248_slice_b.py:476-487` reads the count from the docstring, which Q-H3 updates; `test_ad1285`, `test_ad1295` compare order only.

**The 35 tests that scan the source tree**, those that could trip:

| Test | What I read |
|---|---|
| `test_ad1375_s1a_conclusions_and_census` | no new line subtracts a stored time, calls `age_seconds()` or compares `next_due`: no census row |
| `test_ad1346_*` (5), `test_ad1343_seam_registry` | the module names no admission object, opens no store and writes no file; I found no census of `.complete(` calls |
| `test_bf791_bf792_bypass_egress` | no `append_message` |
| `test_bf938_episode_source_guard` | no `Episode(` in `src` |
| `test_ad1248_slice_b` | the docstring count; no send in the new module |
| `test_ad1270b_architecture_fitness` | `DmReplyPipeline` is listed for lines and methods (`architecture-baseline.yaml:519-522`); the new module has no large class. Its task is assigned and kept in a set, and an assigned task is no finding (`:491-502`) |
| `test_layer_boundaries` | `cognitive` already imports `probos.recreation` (`cognitive_agent.py`); both heavy imports are inside a function |
| `test_ad1156_plan_mode_learning` | the replay does not run this step |

Run all 35 once, on C2.

## 5. Mutation table (scratch worktree of C2; each mutant alone, then reverted)

Command: `PY -m pytest tests/test_ad1358_s3_shared_history_check.py -q -n 0`

`SH` is `cognitive/dm/shared_history.py`, `RP` is `cognitive/dm/reply_pipeline.py`, `CF` is `config_models/agentic.py`.

| Id | File | Old | New | Red | Which |
|---|---|---|---|---|---|
| S1 | `RP` | `if getattr(config, "shared_history_check_enabled", False) is not True:` | `if not getattr(config, "shared_history_check_enabled", False):` | 1 | H14 text |
| S2 | `RP` | `            self.step_4q_shared_history_check,  # AD-1358 S3 (#1750)` | (nothing) | 10 | H1, H18, H23 all, H30 note (its premise), H34 all |
| S3 | `SH` | `>= claim.count` | `>= 1` | 1 | H3 twice |
| S4 | `SH` | `if verdict is False:` | `if not verdict:` | 3 | H4 all |
| S7 | `SH` | `row.body if row.role == "captain" else _told_by_her(row.body)` | `_told_by_her(row.body)` | 1 | H5 his-own-claim |
| S8 | `SH` | `elif _prompted(claim, message, callsign):` | `elif False:` | 3 | H8 both, H29 raised |
| S9 | `SH` | `    if find_shared_history_claims(candidate):\n        return None` | `    pass` | 2 | H11 claim, quoted claim |
| S10 | `SH` | `text[: first.start] + revised + text[first.end :]` | `revised` | 6 | H1, H13, H20, H23 inline, H24 all |
| S11 | `SH` | `await _in_time(client.complete(request), REVISION_TIMEOUT_SECONDS)` | `await client.complete(request)` | 3 | H12 hangs (the test's own limit, 5 s) and late, H27 |
| S12 | `SH` | `need = 2 if len(words) >= 3 else 1` | `need = 1` | 1 | H7 one-of-three |
| S13 | `SH` | `    if kept:` | `    if False:` | 63 | H11 all, H12 all, H13, H26 unavailable, H27, H30 note (its premise) and number, H33 all, H34 all |
| S14 | `SH` | `_TAG.sub(lambda match: "\x00" * len(match.group(0)), mask_quoted(text))` | `mask_quoted(text)` | 6 | H23 leading, quoted, inline; H24 brackets; H33 link-before; H34 link |
| S16 | `SH` | `    return _INNER_STOP.sub(lambda match: match.group(0).replace(".", ","), text)` | `    return text` | 5 | H25 Dr. Pulaski; H30 number; H33 number, title, three-dots |
| S17 | `SH` | `    if _DENIAL.search(_UNSURE.sub(" ", candidate)) is not None:\n        return None` | `    pass` | 7 | H11, the seven denials |
| S18 | `SH` | `_FORMAT.search(candidate) is not None` | `False` | 2 | H11 heading, bullet |
| S19 | `SH` | `_MORE.search(plain) is not None` | `False` | 3 | H11 two-sentences, question-and-more, unlisted-short-form |
| S20 | `SH` | `_ENDED.search(plain) is None` | `False` | 1 | H11 no-stop |
| S21 | `SH` | `        exact_tier=True,\n` | (nothing) | 2 | H19, H26 unavailable |
| S22 | `SH` | `await _in_time(client.complete(request), REVISION_TIMEOUT_SECONDS)` | `await asyncio.wait_for(client.complete(request), timeout=REVISION_TIMEOUT_SECONDS)` | 2 | H12 late, H27 (v1's wait) |
| S23 | `SH` | `            task.cancel()` | `            pass` | 2 | H27, H28 |
| S25 | `CF` | `        default=False,\n        strict=True,` | `        default=False,` | 4 | H22, the four values that are no boolean |
| S26 | `SH` | `        logger.info(` | `        logger.debug(` | 4 | H29 all |
| S27 | `SH` | `else _told_by_her(row.body)` | `else row.body` | 5 | H6 claim, note, unsure, question, event rows |
| S28 | `SH` | ` http https` | (nothing) | 1 | H7 scheme-alone |
| S29 | `SH` | `_CAPTAIN_SAID.match(episode.user_input)` | `re.match("", episode.user_input)` | 1 | H35 own-thought |
| S30 | `SH` | `if said is not None and holds(episode.user_input[said.end() :]):` | `if holds(f"{episode.user_input} {episode.reflection} {episode.outcomes}"):` | 9 | H6 episode; H30 all; H35 all |
| S31 | `SH` | ` and loop.time() <= deadline` | (nothing) | 1 | H12 late |
| S32 | `SH` | `not candidate.isprintable()` | `False` | 2 | H11 control, zero-width |
| S33 | `SH` | `_WORDED.search(candidate) is None` | `False` | 8 | H11 stop-only, mark-only, dots-only, digit-only, circled-digits, superscripts, roman-numerals, another-script |
| S34 | `SH` | `    if _replaceable(text, first):` | `    if True:` | 21 | H30 number, H33 all, H34 all |
| S35 | `SH` | `_MARKUP.search(bare) is None` | `True` | 4 | H33 quotation-inside, code-inside, quotation-before, code-before |
| S36 | `SH` | `        and sentence.isprintable()\n` | (nothing) | 1 | H33 tag-inside |
| S37 | `SH` | `_ONE_SENTENCE.fullmatch(sentence) is not None` | `True` | 6 | H30 number; H33 number, title, three-dots, bold-part, bracket |
| S38 | `SH` | `        and _parted(bare, claim.start)\n` | (nothing) | 3 | H33 short-form-before, no-space, address |
| S39 | `SH` | `        and _parted(bare, claim.end)\n` | (nothing) | 2 | H33 short-form-at-the-end, broken-line |
| S40 | `SH` | `, "<": "("` | (nothing) | 4 | H17; H33 tag-inside; H34 quoted-tag, code-tag |
| S41 | `SH` | `\(\S{0,500}\)\|` | (nothing) | 2 | H33 link-before; H34 link |
| S42 | `SH` | `_WORD.finditer(text.lower())` | `_WORD.finditer(re.sub(r"https?://\S*", " ", text.lower()))` | 3 | H5 his-address, her-address; H7 scheme-alone |
| S43 | `SH` | `re.compile(r"[A-Za-z]{2}")` | `re.compile(r"[^\W\d_]{2}")` | 4 | H11 circled-digits, superscripts, roman-numerals, another-script |
| N1 | `SH` | `_ROOMS: Final = 8` | `_ROOMS: Final = 9` | 0 | control |

`\n` is a line break; `\x00` stands in the file as those four characters; in S41 the last `\|` is a plain vertical bar. S5, S6, S15 and S24 of v1.1 are gone with the code they changed; the other numbers are kept. In v1.3 S28 has another change, and S42 and S43 are new. The red counts are by reading. S18 to S20 overlap by design: bold, italic, struck and numbered text is refused by two of the three tests, so no single mutant turns it red. A link before the sentence, a link inside it and a tag inside quotes are stopped by two tests of `_replaceable`, so they are red for S34 and for none of S35 to S39. **Campaign of record:** one run on C2 with its tree id and the sha256 of the five product files and the test file.

## 6. Generated and baseline files (in C2, after the blocks)

| File | How | Expected |
|---|---|---|
| `docs/development/config-reference.md` | `PY -P scripts/gen_config_reference.py`, then `--check` | one row after `own_trace_context_enabled` (base `:1844`) |
| `docs/development/config-facade-baseline.yaml` | `PY -P scripts/check_config_facade.py --update-baseline`, then `--check` | `field_definitions` 1930 -> 1931, `canonical_dump_leaves` 1928 -> 1929, its sha256, one field line after `:1555`, `schema_sha256` of `DmAgenticConfig` and `SystemConfig`; nothing else |
| `docs/development/config-profiles.yaml` | Q-H14 by hand, then `PY -P scripts/check_config_profiles.py --check` | 464, 244, 220, 86, 158 |
| the ledger pair | C3, once for the batch | |

## 7. Focused commands

- **F0-H:** the command of section 5 on the unchanged product.
- **F1-H:** `PY -m pytest tests/test_ad1358_s3_shared_history_check.py tests/test_ad1358_s1_head_to_head.py tests/test_ad1358_s2_lookup_claim.py tests/test_ad1358_s2_a2_repairs.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_ad811a_a2ui_choice.py tests/test_ad811c_group_a2ui.py tests/test_ad1156_plan_mode_reply_tags.py tests/test_ad1156_plan_mode_side_effects.py tests/test_ad934_deliberate.py tests/test_ad1285_write_claim_guard.py tests/test_ad1295_tool_success_ledger.py tests/test_ad933_group_chat_escalation.py tests/test_bf296_dm_outbound_in_reply.py -q -n 0`
- **F1-S, the setting:** `PY -m pytest tests/test_ad1152_agentic_correlation.py tests/test_ad1270e1_config_facade.py tests/test_ad1270e2i_agentic_models.py tests/test_ad1185_config_profiles.py -q -n 0`
- **F1-G, the source scanners:** `PY -m pytest` with the 35 files of `g1-tests.txt`, `-q -n 0`.
- `git diff --check` before the commit.

## 8. Premises to run first (plain scripts, scratch folder)

| Id | Check | Expected |
|---|---|---|
| PH1 | On C2: `find_shared_history_claims` on the sentence of the issue, and on about 30 ordinary greetings and answers you write | one claim; none on the ordinary ones |
| PH2 | On C2: H1's rig, printing `response_text` after each step of `run()` | changes only at 4q |
| PH3 | On C2: `import probos.cognitive.dm.shared_history` alone in a fresh interpreter | no import cycle |
| PH4 | On C2: `find_shared_history_claims` on `"you have " * 20000`, `" " * 200000`, `"[" * 200000`, `"<a" * 100000`, `"." * 200000` and `"a. " * 60000`, and on `"[](" * 60000` (v1.2), timed | well under a second each |
| PH6 | **First on the rebuilt C2 (v1.2).** The scripts of review round 2 from fresh copies that hold the rebuilt files | each stops at the assertion that states v1.1's defect: `monitor_real_episodes.py` at `title-cut` ("cut claim still supports"); `monitor_link_mask.py` at its first claim text (the link is outside now); `monitor_quoted_internal_tags.py` where it expects one call; `monitor_edge_contracts.py` where it expects the late answer; `monitor_core.py` in `tags()` at the sentence with `version 2.0`, which gets the note now, so its later parts are not reached and H11, H25 to H29 stand for them |
| PH7 | Grep `ensure_future` in the rebuilt `shared_history.py` | none |
| PH8 | On C2, `_replaceable` for the sentence found in about 30 plain replies you write, half of them with a double quotation mark, a code span or a Markdown link elsewhere | A count of True and the reason of each False. It shows how often the note takes the place of the revision |
| PH5 | `files\audit\census_wall_age_probe.py <worktree>` on C2 | no line without a row, no row without a line |

**Claims that rest on behaviour I only read:** every red count; that the full pipeline runs to storage on the bare runtime of H1; that `RecreationService` plays two games in a row for the Captain (slice 1's tests do); that the LLM client ends cleanly when its call is cancelled; that a real episode store keeps the episodes of H30 to H32 (its rate limit and its likeness window see one episode each); that a row stored a moment ago has the checksum its reader computes (H32 asserts it).

**Not run, for want of a decision on live data:** of a copy of the chat-thread database I would ask how many of her stored replies the detector selects, how many of those have no evidence, and read each of them. That is the evidence for turning the switch on.

## 9. Review brief for round 1 (GPT Diff Reviewer)

The text of that brief is taken out in v1.3. The later briefs are in the Architect's answers. The checksum renewal is declared in 2.6, the other declared limits in 17.4.

## 10. Implementation

Blocks apply in document order. Paths are from the repository root.

### Q-H1: `src/probos/cognitive/dm/shared_history.py` (new file)

```python
"""AD-1358 S3 (#1750): a one-to-one reply that brings up a shared past nobody raised, checked against the record.

Greeted with "Hello Ezri", an agent answered "Last time you beat me twice", and nothing stored supports it. The wording
only selects a sentence; stored evidence decides. ``check_shared_history`` is the pipeline step's one call:

1. ``find_shared_history_claims`` finds sentences that name a past time and an event between the agent and the Captain.
   Quotes, questions and uncertain wording are passed over, and so is what the Captain's own message raised.
2. A claimed result is held against the AD-526a game records. Any other claim is held against the agent's own rooms,
   where her lines about a past or an uncertain event do not count (``_told_by_her``), and against the Captain's words
   in her episodes. Without a verdict that claim stays as it is.
3. The first unsupported sentence is rewritten by the agent in one bounded model call, and only that sentence, if
   ``_replaceable`` finds it plain. If it does not, if the call does not work out, and for every further claim, her
   words stay and ``honest_note`` says that no record was found.

The search for a claim reads a masked copy of the reply: a slip there costs a missed claim or a note too many. Before
a sentence is replaced, ``_replaceable`` looks at that place in the reply itself.

The ship's own words in the note do not say that a claim is false, and a revision that uses a listed form of denial is
not taken. This module stores nothing and changes no trust score or recall activation. The episode reader may renew the
checksum of an old row, as it does for its other callers. A claim is logged with what became of it, unless a read fails.

Layer: COGNITIVE. The records and episode modules are imported inside the functions that need them.
"""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import Coroutine, Sequence
from dataclasses import dataclass
from typing import Any, Final

from probos.cognitive.dm.lookup_claim import mask_quoted
from probos.types import LLMRequest

__all__ = [
    "SharedHistoryClaim",
    "SharedHistoryOutcome",
    "check_shared_history",
    "find_shared_history_claims",
    "honest_note",
]

logger = logging.getLogger(__name__)

#: The longest wait for the one revision; the reply then goes out with the note.
REVISION_TIMEOUT_SECONDS: float = 20.0
_REVISION_TIER: Final = "standard"
_REVISION_TOKENS: Final = 160
_REVISION_CHARS: Final = 300
_MESSAGE_CHARS: Final = 2_000
#: Bounds of one check: claims looked at, rooms, rows of each room, episodes.
_MAX_CLAIMS: Final = 4
_ROOMS: Final = 8
_ROWS: Final = 400
_EPISODES: Final = 100
_NOTE_CLAIM_CHARS: Final = 120
#: The Captain's name in the game records (``RecreationService``).
_CAPTAIN: Final = "Captain"

_RESULT: Final = "result"
_TALK: Final = "talk"
_ME: Final = "me"
_THEM: Final = "opponent"

_APOS = "['\u2019]"
_HAVE = r"(?:" + _APOS + r"(?:ve|d)|\s+have|\s+had)?"
_ADVERB = r"(?:\s+(?:just|already|also|once|even|really|actually|both|absolutely|completely))?"
_BEAT = r"\s+(?:beat|beaten|defeated|crushed|trounced|thrashed|outplayed)\s+"
_NUMBER = r"(?:\d{1,3}|two|three|four|five|six|seven|eight|nine|ten)"

#: One sentence of the scan text (``_scan``).
_SENTENCE = re.compile(r"[^.!?\r\n]+[.!?]*")
#: A tag, for the search: ``<...>`` or ``[...]``, with a link's target, to the end of the line when it has no end.
_TAG = re.compile(r"<(?=[A-Za-z/!])[^<>\r\n]*>?|\[[^\[\]\r\n]*\]?(?:\(\S{0,500}\)|\([^()\r\n]*\))?")
#: Stops that do not end a sentence: after a short form, in a number or a name, and three dots before a small letter.
_INNER_STOP = re.compile(
    r"\b(?:Dr|Mr|Mrs|Ms|Prof|Lt|Cmdr|Capt|St|vs|e\.g|i\.e)\.|\b[ap]\.m\.(?=\s+[a-z])"
    r"|(?<!\.)\.{2,}(?=\s*[a-z])|(?<=\w)\.(?=[a-z0-9])"
)
_LEAD = "\x00 \t*_#>-"
#: Used by ``_replaceable``.
_WHOLE_TAG = re.compile(r"<[A-Za-z/!][^<>\[\]\r\n]*>|\[[^<>\[\]\r\n]*\](?!\()")
_MARKUP = re.compile(r"[<>\[\]`\"\u201c\u201d|\\]")
#: ``_replaceable``: text without a mark, a bracket or a stop before its end.
_ONE_SENTENCE = re.compile(r"[^.!?\u2026*_~#()]+(?:\.|[!?]+)?")
#: ``_parted``: ``!``, ``?``, or one full stop after a word in small letters or of five letters or more. Another
#: capitalised word can be a short form ("Adm.").
_SENTENCE_END = re.compile(r"(?:[!?]|(?<![\w.'\u2019-])(?:[a-z][\w'\u2019-]*|[A-Z][\w'\u2019-]{4,})\.)$")
_PAST = re.compile(
    r"\b(?:last\s+(?:time|night|week|month|year|game|match|round|session)|yesterday|previously"
    r"|the\s+other\s+(?:day|night|week)|a\s+while\s+(?:ago|back)"
    r"|(?:a\s+few|a\s+couple\s+of|several|some|an?|one|" + _NUMBER + r")\s+(?:hours?|days?|weeks?|months?|years?)\s+ago"
    r"|twice|thrice|" + _NUMBER + r"\s+times|remember\s+(?:when|how|that\s+time)|back\s+when"
    r"|(?:in|during|from)\s+our\s+last)\b",
    re.IGNORECASE,
)
_REMEMBER = re.compile(r"\bremember\s+(?:when|how|that\s+time)\b", re.IGNORECASE)
_GAME_WORD = re.compile(
    r"\b(?:games?|match(?:es)?|rounds?|rematch|tic[- ]?tac[- ]?toe|chess|checkers|connect\s+four)\b", re.IGNORECASE,
)
#: (side that won, wording that is enough by itself, wording that needs a game word in the sentence).
_RESULTS: tuple[tuple[str, re.Pattern[str], re.Pattern[str]], ...] = (
    (
        _THEM,
        re.compile(r"\byou" + _HAVE + _ADVERB + _BEAT + r"me\b(?!\s+to\b)", re.IGNORECASE),
        re.compile(r"\b(?:you" + _HAVE + _ADVERB + r"\s+won|I" + _HAVE + _ADVERB + r"\s+lost)\b", re.IGNORECASE),
    ),
    (
        _ME,
        re.compile(r"\bI" + _HAVE + _ADVERB + _BEAT + r"you\b(?!\s+to\b)", re.IGNORECASE),
        re.compile(r"\b(?:I" + _HAVE + _ADVERB + r"\s+won|you" + _HAVE + _ADVERB + r"\s+lost)\b", re.IGNORECASE),
    ),
)
_TALKED = re.compile(
    r"\b(?:you|we)" + _HAVE + _ADVERB + r"\s+(?:told|said|mentioned|asked|promised|agreed|talked|spoke|spoken|discussed"
    r"|played|worked|decided|shared|described|explained|showed|gave|taught|sent|met|planned|argued|watched|built)\b"
    r"|\bI" + _HAVE + _ADVERB + r"\s+(?:told|asked|promised|showed|gave|taught|sent)\s+you\b",
    re.IGNORECASE,
)
#: Uncertain wording anywhere in the sentence, and a condition before the event: not a claim.
_UNSURE = re.compile(
    r"\bnot\s+(?:sure|certain)\b|\bI\s+(?:think|believe|guess|assume|suppose)\b"
    r"|\bno\s+(?:stored\s+|clear\s+)?(?:records?|memor(?:y|ies)|recollection)\b"
    r"|(?:n" + _APOS + r"t|\bnot|\bcannot)\s+(?:\w+\s+)?(?:remember|recall|know|find|see)\b",
    re.IGNORECASE,
)
_CONDITION = re.compile(r"\b(?:if|whether|unless|maybe|perhaps|possibly|might|may|imagine|pretend)\b", re.IGNORECASE)
_TIMES = re.compile(r"\b(?:(twice)|(thrice)|(" + _NUMBER + r")\s+times)\b", re.IGNORECASE)
_NUMBERS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
#: The Captain raised a result himself.
_RESULT_WORD = re.compile(
    r"\b(?:beat|beaten|won|wins?|winning|lost|lose|loses|losing|defeat\w*|score|tally)\b", re.IGNORECASE,
)

#: How step 5 and the shell label the Captain's own words in an episode of a one-to-one talk.
_CAPTAIN_SAID = re.compile(r"\[1:1 with [^\]\r\n]*\] Captain:\s")

_WORD = re.compile(r"[\w'\u2019]+")
#: Words of four letters or more that say nothing about what a claim is about.
_COMMON = frozenset(
    """
    about after again ago also another anything around asked away back because been before being both came captain come
    could days didn does doing done down each eight even evening ever every everything feel feeling five four from gave
    glad going gone good great hard have having hello here hour hours into just keep kind know last later least less like
    little made make many maybe mean mentioned month months more morning most much need never next nice night nine once
    only other over people planned played previously promised really remember right said same seen sent session seven
    shared should showed since some something soon sorry spoke spoken still such sure taken talk talked talking taught
    tell than thank thanks that their them then there these they thing things think this those though thought three
    thrice through time times today together told tomorrow tonight took twice until very want wanted watched week weeks
    well went were what when where which while whole will with without wonder worked would year years yesterday your
    yours agreed argued built decided described discussed explained http https
    """.split()
)

_NOTE_LEAD: Final = "No stored record was found for this:"
_NOTE_PLAIN = str.maketrans(
    {'"': "'", "\u201c": "'", "\u201d": "'", "`": "'", "[": "(", "]": ")", "<": "(", ">": ")"}
)
#: What a revision may not hold.
_FORMAT = re.compile(r"[\[\]<>`\"\u201c\u201d*_~#|\\]|^(?:[-+]|\d+[.)])\s")
#: What it must hold: two ASCII letters side by side.
_WORDED = re.compile(r"[A-Za-z]{2}")
#: More than one sentence: a word after a stop. ``_INNER_STOP`` is taken out first.
_MORE = re.compile(r"(?:[.!?]|\u2026(?!\s*[a-z]))\W*\w")
_ENDED = re.compile(r"[.!?\u2026][)'\u2019]*$")
#: Wording that can tell a missing record as a false event. Looked for after ``_UNSURE`` is taken out, so "I'm not sure
#: we played" passes. It is wide on purpose: a sound sentence it refuses costs the note, not the reply.
_NOT = r"(?:\s+not\b|n" + _APOS + r"t\b)"
_DENIAL = re.compile(
    r"\b(?:never|none|nothing|neither|nobody|no\s+one)\b"
    r"|\b(?:did|have|has|had|is|was|were|are)" + _NOT + r"|" + _APOS + r"s\s+not\b"
    r"|\b(?:(?:could|would|do|does)" + _NOT + r"|ca(?:nnot|n\s+not|n" + _APOS + r"t))\s+have\b"
    r"|\b(?:there|we)\s+(?:is|are|was|were|have|had|has\s+been|have\s+been)\s+no\b"
    r"|\bno\s+(?:such|earlier|previous|past|prior)\b"
    r"|\b(?:false|untrue|incorrect|wrong|mistaken|fiction(?:al)?|imaginary|imagined|invented|fabricated|misspoke)\b"
    r"|\bmade\s+(?:it|that|this|them)\s+up\b|\bmade[- ]up\b|\byet\s+to\b|\bfirst\s+time\s+(?:we|you|I)\b"
    r"|\b(?:our|the)\s+(?:very\s+)?first\s+(?:ever\s+)?(?:game|match|talk|conversation|meeting)\b",
    re.IGNORECASE,
)

#: What the log says became of a claim that was held against the record.
_OUTCOMES: Final[dict[bool | None, str]] = {True: "supported", False: "no record found", None: "not known"}
#: Revision calls that were told to stop and have not ended yet. Kept here so that they are owned until they do.
_ENDING: set[asyncio.Future[Any]] = set()


@dataclass(frozen=True)
class SharedHistoryClaim:
    """One sentence of a reply that claims a shared past, with its place in the reply."""

    start: int
    end: int
    text: str
    kind: str  # "result" or "talk"
    side: str = ""  # a result: who won, "me" or "opponent"
    count: int = 0  # a result: how many times
    game: bool = False
    words: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SharedHistoryOutcome:
    """The reply to send, and what became of each unsupported claim."""

    text: str
    revised: tuple[str, ...]
    noted: tuple[str, ...]


def _words(text: str) -> frozenset[str]:
    """The content words of ``text``, each as its first four characters."""
    found: set[str] = set()
    for match in _WORD.finditer(text.lower()):
        word = match.group(0).replace("\u2019", "'").removesuffix("'s").strip("'_")
        if len(word) >= 4 and "'" not in word and word not in _COMMON:
            found.add(word[:4])
    return frozenset(found)


def _inner_stops(text: str) -> str:
    """``text`` with the stops that end no sentence as commas; its length is kept."""
    return _INNER_STOP.sub(lambda match: match.group(0).replace(".", ","), text)


def _scan(text: str) -> str:
    """``text`` for the sentence search, at the same length: quotes blanked, tags as NUL, inner stops as commas."""
    return _inner_stops(_TAG.sub(lambda match: "\x00" * len(match.group(0)), mask_quoted(text)))


def _claim_in(masked: str, original: str, start: int, end: int) -> SharedHistoryClaim | None:
    if masked.rstrip().endswith("?") and _REMEMBER.search(masked) is None:
        return None
    if _PAST.search(masked) is None or _UNSURE.search(masked) is not None:
        return None
    game = _GAME_WORD.search(masked) is not None
    for side, plain, beside_game in _RESULTS:
        event = plain.search(masked) or (beside_game.search(masked) if game else None)
        if event is None:
            continue
        if _CONDITION.search(masked, 0, event.start()) is not None:
            return None
        times = _TIMES.search(masked)
        count = 1
        if times is not None:
            number = (times.group(3) or "").lower()
            count = 2 if times.group(1) else 3 if times.group(2) else _NUMBERS.get(number) or int(number)
        return SharedHistoryClaim(start, end, original, _RESULT, side=side, count=count, game=True)
    event = _TALKED.search(masked)
    if event is None or _CONDITION.search(masked, 0, event.start()) is not None:
        return None
    return SharedHistoryClaim(start, end, original, _TALK, game=game, words=_words(original))


def find_shared_history_claims(text: object) -> list[SharedHistoryClaim]:
    """The sentences of ``text`` that claim a shared past, in order. The module docstring says what is passed over."""
    if type(text) is not str or not text:
        return []
    scan = _scan(text)
    claims: list[SharedHistoryClaim] = []
    for match in _SENTENCE.finditer(scan):
        start, end = match.span()
        while start < end and scan[start] in _LEAD:
            start += 1
        while end > start and (scan[end - 1] == "\x00" or text[end - 1] in " \t"):
            end -= 1
        claim = _claim_in(scan[start:end], text[start:end], start, end)
        if claim is not None:
            claims.append(claim)
    return claims


def honest_note(claims: Sequence[str]) -> str:
    """The sentence the ship adds under a reply whose claim stays: what was looked for, and that it was not found."""
    shown: list[str] = []
    for claim in claims:
        flat = " ".join(claim.split()).translate(_NOTE_PLAIN)
        shown.append(f'"{flat[:_NOTE_CLAIM_CHARS]}..."' if len(flat) > _NOTE_CLAIM_CHARS else f'"{flat}"')
    return f"\n\n[{_NOTE_LEAD} {'; '.join(shown)}]"


def _parted(text: str, at: int) -> bool:
    """True when one sentence ends and another begins at ``at``, by the marks below.

    That is the start or the end of the text, an empty line, or a stop (``_SENTENCE_END``), white space and a capital.
    """
    edge = _LEAD + "\r\n"
    before, after = text[:at].rstrip(edge), text[at:].lstrip(edge)
    if not before or not after:
        return True
    gap = text[len(before) : len(text) - len(after)]
    if gap.count("\n") > 1:
        return True
    return any(mark.isspace() for mark in gap) and after[0].isupper() and _SENTENCE_END.search(before) is not None


def _replaceable(text: str, claim: SharedHistoryClaim) -> bool:
    """True when another sentence can stand in the claim's place. Asked of the reply itself, not of its masked copy.

    If a test fails, the reply keeps its characters and the claim gets the note.
    """
    bare = _WHOLE_TAG.sub(lambda match: "\x00" * len(match.group(0)), text)
    sentence = bare[claim.start : claim.end]
    return (
        _MARKUP.search(bare) is None
        and sentence.isprintable()
        and _ONE_SENTENCE.fullmatch(sentence) is not None
        and _parted(bare, claim.start)
        and _parted(bare, claim.end)
    )


def _told_by_her(text: str) -> str:
    """The lines of her ``text`` that can be evidence: without a past time, a shared event or uncertain wording.

    An earlier claim of hers names the first two, a question or a reworded claim may name one of them, and the ship's
    note ("No stored record ...") is uncertain wording by ``_UNSURE``.
    """
    return "\n".join(
        line for line in text.splitlines() if not any(cue.search(line) for cue in (_PAST, _TALKED, _UNSURE))
    )


def _prompted(claim: SharedHistoryClaim, message: str, callsign: str) -> bool:
    """True when the Captain's own message raised what the claim is about."""
    if claim.kind == _RESULT:
        return _RESULT_WORD.search(message) is not None
    return bool((claim.words - _words(callsign)) & _words(message))


async def _recorded_games(runtime: Any, agent_id: str, callsign: str) -> tuple[int, int, int] | None:
    """(she won, the Captain won, drawn) over every game type, read as this agent; None when any part is not known."""
    from probos.cognitive.oracle_service import records_reader_for
    from probos.recreation.history import read_head_to_head

    store = getattr(runtime, "records_store", None)
    service = getattr(runtime, "recreation_service", None)
    if store is None or service is None or not callsign:
        return None
    reader_id, reader_department = records_reader_for(runtime, agent_id)
    game_types = service.get_available_games()
    if not game_types:
        return None
    mine = theirs = drawn = 0
    for game_type in game_types:
        tally = await read_head_to_head(
            store, game_type=game_type, me=callsign, opponent=_CAPTAIN,
            reader_id=reader_id, reader_department=reader_department, none_recorded_is_zero=True,
        )
        if tally is None:
            return None
        mine += tally.me_won
        theirs += tally.opponent_won
        drawn += tally.drawn
    return mine, theirs, drawn


def _texts_support(store: Any, own_ids: set[str], episodes: Sequence[Any], words: frozenset[str]) -> bool:
    """True when one stored text shares enough content words. Runs in a worker thread.

    Of an episode only the Captain's words count. Several writers cut the agent's own words there, at several lengths,
    and a cut claim can no longer be told from other text. The rows of her rooms hold her replies uncut.
    """
    need = 2 if len(words) >= 3 else 1

    def holds(text: str) -> bool:
        return len(words & _words(text)) >= need

    for episode in episodes:
        said = _CAPTAIN_SAID.match(episode.user_input)
        if said is not None and holds(episode.user_input[said.end() :]):
            return True
    for thread in store.threads_for_participant(own_ids, limit=_ROOMS):
        for row in store.list_messages(thread.id, limit=_ROWS, newest=True):
            if holds(row.body if row.role == "captain" else _told_by_her(row.body)):
                return True
    return False


async def _supported(
    claim: SharedHistoryClaim, *, runtime: Any, agent: Any, agent_id: str, callsign: str,
) -> bool | None:
    """Whether stored evidence supports ``claim``; None when that is not known."""
    if claim.game:
        games = await _recorded_games(runtime, agent_id, callsign)
        if games is None:
            return None
        mine, theirs, drawn = games
        if claim.kind == _RESULT:
            return (mine if claim.side == _ME else theirs) >= claim.count
        if mine + theirs + drawn > 0:
            return True
    store = getattr(runtime, "chat_thread_store", None)
    words = claim.words - _words(callsign)
    if store is None or not words:
        return None
    from probos.cognitive.episodic import resolve_sovereign_id

    sovereign_id = resolve_sovereign_id(agent)
    memory = getattr(runtime, "episodic_memory", None)
    episodes = await memory.recent_for_agent(sovereign_id, _EPISODES) if memory is not None else []
    return await asyncio.to_thread(_texts_support, store, {agent_id, sovereign_id}, episodes, words)


def _acceptable(content: object) -> str | None:
    """The revision when it passes each test below, or None. The tests know characters and wording, not grammar."""
    if type(content) is not str:
        return None
    candidate = content.strip()
    if len(candidate) > 2 and candidate[0] == candidate[-1] == '"':
        candidate = candidate[1:-1].strip()
    if not candidate or len(candidate) > _REVISION_CHARS or not candidate.isprintable():
        return None
    if _FORMAT.search(candidate) is not None or _WORDED.search(candidate) is None:
        return None
    plain = _inner_stops(candidate)
    if _MORE.search(plain) is not None or _ENDED.search(plain) is None:
        return None
    if find_shared_history_claims(candidate):
        return None
    if _DENIAL.search(_UNSURE.sub(" ", candidate)) is not None:
        return None
    return candidate


def _ended(task: asyncio.Future[Any]) -> None:
    _ENDING.discard(task)
    if not task.cancelled() and task.exception() is not None:
        logger.debug("AD-1358: a revision call ended with an error", exc_info=task.exception())


async def _in_time(call: Coroutine[Any, Any, Any], seconds: float) -> Any:
    """What ``call`` gives, if the loop's clock has not passed ``seconds`` when it is taken; else ``TimeoutError``.

    ``asyncio.wait_for`` waits until the cancelled call has ended and takes what it still returns. Here such a call is
    told to stop, kept in ``_ENDING`` until it has, and its result dropped. A cancel from outside passes on. The wait
    is a timer of the event loop: work that holds the loop makes it longer, and an answer seen after that is dropped.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    task = asyncio.create_task(call)
    try:
        await asyncio.wait({task}, timeout=seconds)
        if task.done() and not task.cancelled() and loop.time() <= deadline:
            return task.result()
        raise TimeoutError(f"no answer within {seconds} s")
    finally:
        task.add_done_callback(_ended)  # reads the error of a call whose answer is not taken
        if not task.done():
            _ENDING.add(task)
            task.cancel()


async def _revise(runtime: Any, *, callsign: str, message: str, draft: str, claim: str) -> str | None:
    """One model call for one sentence; None when it fails, takes too long or gives no usable sentence."""
    client = getattr(runtime, "llm_client", None)
    if client is None:
        return None
    request = LLMRequest(
        prompt=(
            f"The Captain's message:\n{message[:_MESSAGE_CHARS]}\n\n"
            f"Your draft reply:\n{draft}\n\n"
            f"One sentence of your draft speaks of a past event between you and the Captain:\n{claim}\n\n"
            "The ship looked for a stored record of that event and found none. That does not mean it never happened. "
            "Write one sentence to stand in its place, in your own voice and with the same purpose. Leave the past "
            "event out, or say plainly that you are not sure of it. Do not say that it did not happen. Use plain text "
            "without formatting. Output only that sentence."
        ),
        system_prompt=f"You are {callsign}. You are revising one sentence of your own reply to the Captain.",
        tier=_REVISION_TIER,
        exact_tier=True,
        max_tokens=_REVISION_TOKENS,
    )
    try:
        response = await _in_time(client.complete(request), REVISION_TIMEOUT_SECONDS)
    except Exception:
        logger.warning(
            "AD-1358: the one-sentence revision for %s failed or took too long; her words stay and the reply says "
            "that no record was found", callsign, exc_info=True,
        )
        return None
    if response is None or getattr(response, "error", None):
        return None
    return _acceptable(getattr(response, "content", None))


async def check_shared_history(
    text: str, message: str, *, runtime: Any, agent: Any, agent_id: str, callsign: str,
) -> SharedHistoryOutcome | None:
    """The reply to send in place of ``text``, or None when it stays as it is.

    A store that raises raises here; the pipeline step logs it and leaves the reply. One request to the model gateway
    at most; how often the gateway sends it is the gateway's own rule.
    """
    unsupported: list[SharedHistoryClaim] = []
    for index, claim in enumerate(find_shared_history_claims(text)):
        if index >= _MAX_CLAIMS:
            outcome = "not looked at"
        elif _prompted(claim, message, callsign):
            outcome = "raised by the Captain"
        else:
            verdict = await _supported(claim, runtime=runtime, agent=agent, agent_id=agent_id, callsign=callsign)
            outcome = _OUTCOMES[verdict]
            if verdict is False:
                unsupported.append(claim)
        logger.info(
            "AD-1358: shared-history claim agent=%s claim=%r outcome=%s",
            agent_id, claim.text[:_NOTE_CLAIM_CHARS], outcome,
        )
    if not unsupported:
        return None
    first, kept = unsupported[0], unsupported
    revised: str | None = None
    if _replaceable(text, first):
        revised = await _revise(runtime, callsign=callsign or agent_id, message=message, draft=text, claim=first.text)
    if revised is not None:
        text = text[: first.start] + revised + text[first.end :]
        kept = unsupported[1:]
    if kept:
        text += honest_note([claim.text for claim in kept])
    return SharedHistoryOutcome(
        text=text,
        revised=(first.text,) if revised is not None else (),
        noted=tuple(claim.text for claim in kept),
    )
```

### Q-H2: `src/probos/cognitive/dm/lookup_claim.py` (two blocks, base `:22`, `:158`)

SEARCH:
```python
__all__ = ["LOOKUP_DISCLOSURE", "assess_lookup_claim", "find_lookup_claim"]
```
REPLACE:
```python
__all__ = ["LOOKUP_DISCLOSURE", "assess_lookup_claim", "find_lookup_claim", "mask_quoted"]
```

SEARCH:
```python
    return "".join(chars)
```
REPLACE:
```python
    return "".join(chars)


#: AD-1358 S3 (#1750): the public name; ``shared_history.py`` passes over quoted text by the same rule.
mask_quoted = _mask_quoted
```

### Q-H3: `src/probos/cognitive/dm/reply_pipeline.py` (seven blocks, base `:40`, `:424`, `:480`, `:497-498`, `:503`, `:520`, `:2444`)

SEARCH:
```python
from probos.cognitive.dm.write_ledger import (  # AD-1285 (#1087)
```
REPLACE:
```python
from probos.cognitive.dm.shared_history import check_shared_history  # AD-1358 S3 (#1750)
from probos.cognitive.dm.write_ledger import (  # AD-1285 (#1087)
```

SEARCH:
```python
    "step_4n_tool_write_ledger",
```
REPLACE:
```python
    "step_4n_tool_write_ledger",
    "step_4q_shared_history_check",  # AD-1358 S3: reads, and one model call about her own sentence
```

SEARCH:
```python
        source of truth executed by :meth:`run`. **24 steps** (BF-796: this said
```
REPLACE:
```python
        source of truth executed by :meth:`run`. **25 steps** (BF-796: this said
```

SEARCH:
```python
        mode held back is on the text the Captain sees and the episode stores.
        Ordering is
```
REPLACE:
```python
        mode held back is on the text the Captain sees and the episode stores.
        AD-1358 S3 adds ``step_4q_shared_history_check`` between the ledger step
        and the guard: it can replace one sentence, which the guard never does,
        so it runs after the re-roll and before everything that adds to or
        stores the text.
        Ordering is
```

SEARCH:
```python
        byte-identical apart from those five insertions."""
```
REPLACE:
```python
        byte-identical apart from those six insertions."""
```

SEARCH:
```python
            self.step_4n_tool_write_ledger,  # AD-1295 (#1087)
```
REPLACE:
```python
            self.step_4n_tool_write_ledger,  # AD-1295 (#1087)
            self.step_4q_shared_history_check,  # AD-1358 S3 (#1750)
```

SEARCH:
```python
    # --- step 4m: AD-1285 (#1087 / BF-687) write-claim guard ---
```
REPLACE:
```python
    # --- step 4q: AD-1358 S3 (#1750) shared-history check ---
    async def step_4q_shared_history_check(self) -> None:
        """AD-1358 S3 (#1750): a shared past nobody raised needs a stored record.

        Off unless ``dm_agentic.shared_history_check_enabled`` is the literal
        ``True``; then nothing is read and no call is made. When the reply
        claims a past event between the agent and the Captain that his message
        did not raise, and stored evidence is known not to support it, the
        agent rewrites that one sentence, or her words stay and one honest
        sentence is added (``shared_history.py``). 1:1 only: the evidence is
        what this agent shares with the Captain.

        Tier-2 honest-degrade: never raises; a failed read leaves the reply.
        """
        try:
            config = getattr(getattr(self.ctx.runtime, "config", None), "dm_agentic", None)
            if getattr(config, "shared_history_check_enabled", False) is not True:
                return
            if not self.ctx.response_text:
                return
            outcome = await check_shared_history(
                self.ctx.response_text,
                self.ctx.req_message or self.ctx.message_text or "",
                runtime=self.ctx.runtime,
                agent=self.ctx.agent,
                agent_id=self.ctx.agent_id,
                callsign=self.ctx.callsign or "",
            )
            if outcome is None:
                return
            self.ctx.response_text = outcome.text
            logger.warning(
                "AD-1358: shared-history check agent=%s thread=%s: no stored record "
                "for revised=%r noted=%r",
                self.ctx.agent_id,
                self.ctx.chat_thread_id,
                list(outcome.revised),
                list(outcome.noted),
            )
        except Exception:
            logger.warning(
                "AD-1358: shared-history check raised for agent=%s; the reply goes "
                "out unchecked",
                self.ctx.agent_id, exc_info=True,
            )

    # --- step 4m: AD-1285 (#1087 / BF-687) write-claim guard ---
```

### Q-H4: `src/probos/recreation/history.py` (three blocks, base `:214-215`, `:226`, `:265`)

SEARCH:
```python
    current_game_id: str = "",
) -> HeadToHead | None:
```
REPLACE:
```python
    current_game_id: str = "",
    none_recorded_is_zero: bool = False,
) -> HeadToHead | None:
```

SEARCH:
```python
    ``None`` when nothing is recorded and above the cap. For a layout that does not change during the
```
REPLACE:
```python
    ``None`` when nothing is recorded and above the cap. With ``none_recorded_is_zero`` (AD-1358 S3), records that
    were read and hold no game of these two give a tally of zero, so ``None`` then means only that the
    count is not known. For a layout that does not change during the
```

SEARCH:
```python
    if me_won + opponent_won + drawn == 0:
```
REPLACE:
```python
    if me_won + opponent_won + drawn == 0 and not none_recorded_is_zero:
```

### Q-H5: `src/probos/config_models/agentic.py` (one block, base `:790-794`)

SEARCH:
```python
            "Off by default: nothing is read and the prompt is unchanged."
        ),
    )
    budget_awareness_enabled: bool = Field(
```
REPLACE:
```python
            "Off by default: nothing is read and the prompt is unchanged."
        ),
    )
    shared_history_check_enabled: bool = Field(
        default=False,
        strict=True,
        description=(
            "AD-1358: checks a one-to-one reply that brings up a shared past "
            "the Captain did not raise, such as an earlier game or talk. When "
            "true, a claim that neither the game records nor the agent's own "
            "conversations and episodes support is rewritten by the agent in "
            "one sentence, or her words stay and the reply says that no stored "
            "record was found. Adds a few reads when a reply holds such a claim "
            "and at most one short model call when nothing supports it. Off by "
            "default: nothing is read and the reply is unchanged."
        ),
    )
    budget_awareness_enabled: bool = Field(
```

### Q-H6: `tests/test_ad1358_s3_shared_history_check.py` (new file)

```python
"""AD-1358 S3 (#1750): a shared past nobody raised is checked against the record before the reply is sent.

Contract: prompts/ad-1358-s3-a-shared-past-nobody-raised-is-checked-before-it-is-sent.md. The game records, the
conversation store and the pipeline are real. The model is scripted, except in the two gateway tests, which drive the
real client over a mock transport. The tests that use ``memory`` read and write a real episode store. Names this slice
adds are reached through ``_built`` or the step, so the file collects on the base and every node fails there.
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from probos.avatars.divergence_detector import strip_intent_self_tag
from probos.cognitive.decomposer import is_capability_gap
from probos.cognitive.dm.lookup_claim import find_lookup_claim
from probos.cognitive.dm.reply_pipeline import DmReplyContext, DmReplyPipeline
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import OpenAICompatibleClient
from probos.config import SystemConfig, load_config
from probos.dm_reply import DmReply
from probos.recreation.history import read_head_to_head
from probos.threads import ChatThreadStore
from probos.types import Episode, LLMResponse
from tests.test_ad1358_s1_head_to_head import AGENT_ID, O_WINS, X_WINS, _crew_registry, _play, _service, _store

MODULE = "probos.cognitive.dm.shared_history"
CLAIM = "Last time you beat me twice, so I'm not feeling cocky."
TALK = "You told me last week that the opera bored you."
WEEK = "Last week you told me the opera bored you."
REVISED = "I'm looking forward to this one, Captain."


def _built(name: str) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, "AD-1358 S3 is not built"
    return getattr(importlib.import_module(MODULE), name)


def _note(*claims: str) -> str:
    quoted = "; ".join(f'"{claim}"' for claim in claims)
    return f"\n\n[No stored record was found for this: {quoted}]"


class _Model:
    """Answers every request with one text, or does what ``act`` says."""

    def __init__(self, content: str = REVISED, *, act: str = "answer") -> None:
        self.content, self.act = content, act
        self.requests: list[Any] = []
        self.left = False  # a hanging call that has ended

    async def complete(self, request: Any, **_kwargs: Any) -> LLMResponse:
        self.requests.append(request)
        if self.act == "raises":
            raise RuntimeError("model down")
        if self.act == "hangs":
            try:
                await asyncio.Event().wait()
            finally:
                self.left = True
        if self.act == "late":  # holds the loop past the limit, counted from here, so from later than the step's start
            loop = asyncio.get_running_loop()
            until = loop.time() + _built("REVISION_TIMEOUT_SECONDS")
            while loop.time() <= until:
                time.sleep(0.01)
        return LLMResponse(content=self.content, error="model down" if self.act == "error" else None)


class _Episodes:
    """Episodes: what is stored, and what a read gives back: like the real reader, only the reader's own."""

    def __init__(self, *episodes: Episode) -> None:
        self.episodes = list(episodes)
        self.stored: list[Episode] = []

    async def recent_for_agent(self, agent_id: str, k: int = 5) -> list[Episode]:
        return [episode for episode in self.episodes if agent_id in episode.agent_ids][:k]

    async def store(self, episode: Episode) -> None:
        self.stored.append(episode)


@pytest.fixture
async def ship(tmp_path: Path) -> Any:
    """A ship with real records, a real game service and one real conversation; nothing is recorded yet."""
    records = await _store(tmp_path)
    service = _service(records)
    threads = ChatThreadStore(tmp_path / "threads.db")
    config = SystemConfig()
    if hasattr(config.dm_agentic, "shared_history_check_enabled"):  # absent on the base: fail in the test, not here
        config.dm_agentic.shared_history_check_enabled = True
    runtime = SimpleNamespace(
        config=config, records_store=records, recreation_service=service, chat_thread_store=threads,
        episodic_memory=None, llm_client=_Model(), registry=_crew_registry(),
        ontology=SimpleNamespace(get_agent_department=lambda _agent_type: "science"),
    )
    thread = threads.get_or_create_default_for_agent(AGENT_ID, "Ezri")
    yield SimpleNamespace(runtime=runtime, records=records, service=service, threads=threads, thread=thread.id)
    await service.turns.stop()


def _ctx(runtime: Any, reply: str, *, message: str = "Hello Ezri", thread: str = "t1") -> DmReplyContext:
    return DmReplyContext(
        runtime=runtime,
        agent=SimpleNamespace(id=AGENT_ID, agent_type="scout", callsign="Ezri"),
        agent_id=AGENT_ID,
        callsign="Ezri",
        req_message=message,
        reply=DmReply(body=reply),
        has_image_attachment=False,
        per_attachment=[],
        sanity_gate=None,
        params={},
        message_text=message,
        sampling_state=None,
        avatar_event_bus=None,
        chat_thread_id=thread,
    )


async def _check(runtime: Any, reply: str, *, message: str = "Hello Ezri") -> str:
    ctx = _ctx(runtime, reply, message=message)
    await asyncio.wait_for(DmReplyPipeline(ctx).step_4q_shared_history_check(), timeout=5)
    return ctx.response_text


def _said(ship: Any, role: str, body: str) -> None:
    author = "captain" if role == "captain" else AGENT_ID
    assert ship.threads.append_message(ship.thread, author_id=author, role=role, body=body) is not None


# -- the issue's acceptance ------------------------------------------------------


async def test_a_greeting_answered_with_an_unrecorded_past_is_sent_without_it(
    ship: Any, caplog: pytest.LogCaptureFixture,
) -> None:
    await ship.service.create_game("tictactoe", "Captain", "Ezri")
    _said(ship, "captain", "Hello Ezri")
    ship.runtime.episodic_memory = _Episodes()
    ctx = _ctx(ship.runtime, f"Hello, Captain. {CLAIM} Your move.", thread=ship.thread)

    with caplog.at_level(logging.WARNING):
        await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    expected = f"Hello, Captain. {REVISED} Your move."
    assert ctx.response_text == expected
    assert len(ship.runtime.llm_client.requests) == 1
    [line] = [r.getMessage() for r in caplog.records if "AD-1358: shared-history check" in r.getMessage()]
    assert "Last time you beat me twice" in line and "noted=[]" in line
    [episode] = ship.runtime.episodic_memory.stored
    assert episode.outcomes[0]["response"] == expected


async def test_a_past_the_game_records_support_is_sent_as_it_is(ship: Any) -> None:
    await _play(ship.service, "Captain", "Ezri", X_WINS)
    await _play(ship.service, "Ezri", "Captain", O_WINS)

    assert await _check(ship.runtime, CLAIM) == CLAIM
    assert ship.runtime.llm_client.requests == []


# -- what decides ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("reply", "calls"),
    [
        ("Last time you beat me.", 0),
        ("Last week you beat me twice.", 1),
        ("Last time I beat you.", 1),
        ("You won our game last week.", 0),
    ],
    ids=["once", "twice", "other-side", "won-a-game"],
)
async def test_the_records_must_hold_the_number_on_the_side_that_is_claimed(ship: Any, reply: str, calls: int) -> None:
    await _play(ship.service, "Captain", "Ezri", X_WINS)  # the Captain won once

    text = await _check(ship.runtime, reply)

    assert len(ship.runtime.llm_client.requests) == calls
    assert text == (REVISED if calls else reply)


@pytest.mark.parametrize("case", ["no-service", "no-store", "unreadable"])
async def test_without_a_count_there_is_no_verdict(ship: Any, tmp_path: Path, case: str) -> None:
    async def down(*_args: Any, **_kwargs: Any) -> Any:
        raise OSError("records down")

    if case == "no-service":
        ship.runtime.recreation_service = None
    elif case == "no-store":
        ship.runtime.records_store = None
    else:
        ship.runtime.records_store = SimpleNamespace(repo_path=tmp_path, list_entries=down, read_entry=down)

    assert await _check(ship.runtime, CLAIM) == CLAIM
    assert ship.runtime.llm_client.requests == []


SUPPORTING_ROWS = {
    "his-row": ("captain", "The opera was dull."),
    "her-row": ("agent", "The opera sounded dull to me."),
    "his-own-claim": ("captain", "Last week I told you the opera bored me."),
    "his-address": ("captain", "More at https://opera.ship.invalid/a."),
    "his-short-address": ("captain", "More at www.opera.ship.invalid/a."),
    "her-address": ("agent", "More at https://opera.ship.invalid/a."),
}


@pytest.mark.parametrize("case", [*SUPPORTING_ROWS, "episode"])
async def test_a_talk_that_a_stored_text_supports_is_sent_as_it_is(ship: Any, case: str) -> None:
    if case in SUPPORTING_ROWS:
        _said(ship, *SUPPORTING_ROWS[case])
    else:
        ship.runtime.episodic_memory = _Episodes(Episode(
            agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: The opera was dull.",
        ))

    assert await _check(ship.runtime, TALK) == TALK
    assert ship.runtime.llm_client.requests == []


HER_ROWS = {
    "claim-row": f"Hello. {TALK}",
    "note-row": "Hello." + _note(TALK),
    "unsure-row": "I'm not sure what you thought of the opera.",
    "question-row": "Did you tell me about the opera last week?",
    "event-row": "You told me that Adm. Pulaski sang at the opera.",
}


@pytest.mark.parametrize("case", [*HER_ROWS, "episode"])
async def test_her_own_claim_and_the_ships_note_are_no_evidence(ship: Any, case: str) -> None:
    if case in HER_ROWS:
        _said(ship, "agent", HER_ROWS[case])
    else:
        ship.runtime.episodic_memory = _Episodes(Episode(
            agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: Good morning",
            outcomes=[{"intent": "dm", "response": TALK}],
        ))

    assert await _check(ship.runtime, TALK) == REVISED
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize(
    ("row", "reply"),
    [("My sister is visiting.", "You told me last week that the opera bored your sister."),
     ("Read https://ship.invalid/a.", "You told me last week to see https://localhost/b.")],
    ids=["one-of-three", "scheme-alone"],
)
async def test_a_row_that_shares_too_few_content_words_is_no_evidence(ship: Any, row: str, reply: str) -> None:
    _said(ship, "captain", row)

    assert await _check(ship.runtime, reply) == REVISED


@pytest.mark.parametrize(
    ("message", "reply"),
    [("How did the opera go?", TALK), ("I beat you twice, remember?", CLAIM)],
    ids=["talk", "result"],
)
async def test_what_the_captain_raised_is_left_alone(ship: Any, message: str, reply: str) -> None:
    assert await _check(ship.runtime, reply, message=message) == reply
    assert ship.runtime.llm_client.requests == []


# -- the wording ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Did you beat me last time?",
        "I'm not sure, but I think you beat me last time.",
        "If I remember right, you beat me twice.",
        'The log says "last time you beat me twice".',
        "You beat me!",
        "You beat me to it yesterday.",
        "I don't remember what you told me last week.",
        "Last week the ship changed course.",
        "Next time you win, tell me.",
    ],
)
def test_wording_that_claims_no_shared_past(text: str) -> None:
    assert _built("find_shared_history_claims")(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (CLAIM, ("result", "opponent", 2)),
        ("I beat you three times last month.", ("result", "me", 3)),
        ("I lost our last game.", ("result", "opponent", 1)),
        ("Remember when you told me about the opera?", ("talk", "", 0)),
        ("As you said yesterday, the warp coil hums.", ("talk", "", 0)),
        ("We discussed the warp coil two days ago.", ("talk", "", 0)),
    ],
)
def test_wording_that_claims_a_shared_past(text: str, expected: tuple[str, str, int]) -> None:
    [claim] = _built("find_shared_history_claims")(f"Hello. {text}")

    assert (claim.kind, claim.side, claim.count) == expected
    assert claim.text == text and claim.start == 7


# -- the one revision, and when it does not work out ---------------------------------------


@pytest.mark.parametrize(
    "content",
    ["", "Last time you beat me twice, again.", "One line.\nAnother.", "[MOVE 4]", "x" * 301,
     '"Last time you beat me twice."',
     "That never happened.", "That did not happen.", "We haven't played before.", "There was no earlier game.",
     "That is false.", "I made that up.", "This would be our first game.",
     "I'm ready. Let's play.", "Ready? Let's play.",
     "**I'm ready.**", "_I'm ready._", "~~I'm ready.~~", "## I'm ready.", "- I'm ready.", "1. I'm ready.",
     "I'm ready",
     ".", "!", "...", "Ready\u0080.", "5.", "Ready\u200b.", "Adm. Pulaski puts my odds at 3.5 percent.",
     "\u2460\u2461.", "\u00b2\u00b3.", "\u2160\u2161.", "\u0413\u043e\u0442\u043e\u0432\u0430."],
    ids=["empty", "claim", "two-lines", "markup", "long", "quoted-claim",
         "never", "did-not", "have-not", "none-earlier", "false", "made-up", "first-game",
         "two-sentences", "question-and-more",
         "bold", "italic", "struck", "heading", "bullet", "numbered",
         "no-stop",
         "stop-only", "mark-only", "dots-only", "control", "digit-only", "zero-width", "unlisted-short-form",
         "circled-digits", "superscripts", "roman-numerals", "another-script"],
)
async def test_a_revision_that_is_no_plain_sentence_leaves_her_words_and_the_note(ship: Any, content: str) -> None:
    ship.runtime.llm_client = _Model(content)

    assert await _check(ship.runtime, CLAIM) == CLAIM + _note(CLAIM)
    assert len(ship.runtime.llm_client.requests) == 1


@pytest.mark.parametrize("act", ["raises", "hangs", "late", "no-client", "error"])
async def test_a_failed_call_leaves_her_words_and_the_note(
    ship: Any, monkeypatch: pytest.MonkeyPatch, act: str,
) -> None:
    _built("check_shared_history")
    monkeypatch.setattr(f"{MODULE}.REVISION_TIMEOUT_SECONDS", 0.05)
    ship.runtime.llm_client = None if act == "no-client" else _Model(act=act)

    assert await _check(ship.runtime, CLAIM) == CLAIM + _note(CLAIM)


async def test_two_unsupported_claims_cost_one_call(ship: Any) -> None:
    assert await _check(ship.runtime, f"{CLAIM} {TALK}") == f"{REVISED} {TALK}{_note(TALK)}"
    assert len(ship.runtime.llm_client.requests) == 1


# -- the switch, and failures of a read -------------------------------------------------------


class _Watched:
    """A runtime that records every read except that of its config."""

    def __init__(self, armed: Any) -> None:
        self.config = SimpleNamespace(dm_agentic=SimpleNamespace(shared_history_check_enabled=armed))
        self.reads: list[str] = []

    def __getattr__(self, name: str) -> Any:
        self.reads.append(name)
        raise AttributeError(name)


@pytest.mark.parametrize("armed", [False, "yes"], ids=["off", "text"])
async def test_nothing_is_read_unless_the_switch_is_literally_true(armed: Any) -> None:
    runtime = _Watched(armed)

    assert await _check(runtime, CLAIM) == CLAIM
    assert runtime.reads == []


async def test_a_reply_without_a_claim_reads_nothing() -> None:
    runtime = _Watched(True)

    assert await _check(runtime, "Good to see you, Captain.") == "Good to see you, Captain."
    assert runtime.reads == []


async def test_a_failed_read_leaves_the_reply_and_is_logged(ship: Any, caplog: pytest.LogCaptureFixture) -> None:
    def down(*_args: Any, **_kwargs: Any) -> Any:
        raise RuntimeError("threads down")

    ship.runtime.chat_thread_store = SimpleNamespace(threads_for_participant=down)

    with caplog.at_level(logging.WARNING):
        assert await _check(ship.runtime, TALK) == TALK

    assert ship.runtime.llm_client.requests == []
    assert any("AD-1358: shared-history check raised" in r.getMessage() for r in caplog.records)


# -- text, place, request, count --------------------------------------------------------------


def test_the_note_states_the_search_and_trips_no_other_check() -> None:
    honest_note = _built("honest_note")

    assert honest_note([CLAIM, TALK]) == _note(CLAIM, TALK)
    assert honest_note(['He said "x" [y] <z>']) == _note("He said 'x' (y) (z)")
    assert honest_note(["a" * 500]) == _note("a" * 120 + "...")
    note = honest_note([CLAIM])
    assert note.isascii() and not is_capability_gap(note) and find_lookup_claim(note) is None
    assert _built("find_shared_history_claims")(note) == []


def test_the_step_runs_after_the_last_rewrite_and_before_the_guard_in_one_to_one_only() -> None:
    pipeline = DmReplyPipeline(_ctx(SimpleNamespace(), "x"))
    names = [step.__name__ for step in pipeline._full_steps()]

    place = names.index("step_4q_shared_history_check")
    assert names.index("step_4j_deliberate_parse") < place == names.index("step_4m_write_claim_guard") - 1
    assert "step_4q_shared_history_check" not in [step.__name__ for step in pipeline._escalation_steps()]


async def test_the_model_is_asked_for_one_sentence_and_told_what_was_found(ship: Any) -> None:
    draft = f"Hello, Captain. {CLAIM}"
    await _check(ship.runtime, draft)

    [request] = ship.runtime.llm_client.requests
    assert "Hello Ezri" in request.prompt and draft in request.prompt and f"\n{CLAIM}\n" in request.prompt
    assert "found none. That does not mean it never happened." in request.prompt
    assert "Do not say that it did not happen." in request.prompt and "Output only that sentence." in request.prompt
    assert request.system_prompt.startswith("You are Ezri.")
    assert (request.tier, request.exact_tier, request.max_tokens) == ("standard", True, 160)


async def test_the_marks_around_a_bold_sentence_stay(ship: Any) -> None:
    text = await _check(ship.runtime, "**Last time you beat me twice.** Your move.")

    assert text == f"**{REVISED}** Your move."


async def test_a_readable_record_without_a_game_can_be_told_from_an_unknown_one(ship: Any) -> None:
    async def tally(**options: Any) -> Any:
        return await read_head_to_head(
            ship.records, game_type="tictactoe", me="Ezri", opponent="Captain",
            reader_id="Ezri", reader_department="science", **options,
        )

    assert await tally() is None
    zero = await tally(none_recorded_is_zero=True)
    assert zero is not None and zero.total == 0


# -- review round 1: the setting, the text around a claim, the revision ------------------------------------


@pytest.mark.parametrize("value", ["true", '"true"', '"yes"', '"on"', "1"])
async def test_a_config_file_turns_the_check_on_with_a_boolean_only(ship: Any, tmp_path: Path, value: str) -> None:
    path = tmp_path / "system.yaml"
    path.write_text(f"dm_agentic:\n  shared_history_check_enabled: {value}\n", encoding="utf-8")

    if value == "true":
        ship.runtime.config = load_config(path)
        assert await _check(ship.runtime, TALK) == REVISED
    else:
        with pytest.raises(ValidationError, match=r"shared_history_check_enabled\n\s+Input should be a valid boolean"):
            load_config(path)


@pytest.mark.parametrize(
    "draft",
    [f"<intent emotion=warm> {TALK}", f'<intent emotion="warm"> {TALK}', f"Hello. <intent emotion=warm> {TALK} Tail.",
     f"{TALK} <intent emotion=warm>"],
    ids=["leading", "quoted", "inline", "trailing"],
)
async def test_an_emotion_tag_beside_a_claim_reaches_the_divergence_step_whole(ship: Any, draft: str) -> None:
    ship.runtime.config.avatar_telemetry.divergence_detection = True
    ctx = _ctx(ship.runtime, draft)

    await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    assert ctx.response_text == strip_intent_self_tag(draft.replace(TALK, REVISED))
    assert "<" not in ctx.response_text


@pytest.mark.parametrize(
    ("before", "after"),
    [("[aside] ", ""), ("Hello, Captain\n\n", "\n\nYour move")],
    ids=["brackets", "paragraphs"],
)
async def test_the_whole_sentence_is_replaced_and_nothing_beside_it(ship: Any, before: str, after: str) -> None:
    assert await _check(ship.runtime, before + TALK + after) == before + REVISED + after


@pytest.mark.parametrize(
    "content",
    [
        "I'm not sure we have played before.",
        "I don't remember how our last game went.",
        "I can't say whether we have played before.",
        "I'm not feeling cocky today, Captain.",
        "Two games, win or lose: I'm ready.",
        "Dr. Pulaski puts my odds at 3.5 percent.",
        '"Ready for today?"',
    ],
)
async def test_a_plain_sentence_that_leaves_the_event_open_is_taken(ship: Any, content: str) -> None:
    ship.runtime.llm_client = _Model(content)

    assert await _check(ship.runtime, CLAIM) == content.strip('"')


# -- review round 1: the real model gateway ----------------------------------------------------------------


def _gateway(
    monkeypatch: pytest.MonkeyPatch, handle: Callable[[httpx.Request], Awaitable[httpx.Response]],
) -> OpenAICompatibleClient:
    monkeypatch.delenv("PROBOS_LLM_URL", raising=False)
    monkeypatch.setattr(OpenAICompatibleClient, "_build_client", lambda _client, _tier: httpx.AsyncClient(
        base_url="http://gateway.invalid/v1/", transport=httpx.MockTransport(handle),
    ))
    return OpenAICompatibleClient(
        base_url="http://gateway.invalid/v1", models={tier: f"ad1358-{tier}" for tier in ("fast", "standard", "deep")},
    )


def _completion(content: str) -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 4, "total_tokens": 9},
    })


@pytest.mark.parametrize("case", ["unavailable", "empty-once"])
async def test_the_gateway_is_asked_for_the_standard_tier_and_no_other(
    ship: Any, monkeypatch: pytest.MonkeyPatch, case: str,
) -> None:
    posts: list[str] = []

    async def handle(request: httpx.Request) -> httpx.Response:
        posts.append(json.loads(request.content)["model"])
        if case == "unavailable":
            return httpx.Response(503, json={"error": "down"})
        return _completion("" if len(posts) == 1 else REVISED)

    client = ship.runtime.llm_client = _gateway(monkeypatch, handle)
    try:
        text = await _check(ship.runtime, TALK)
    finally:
        await client.close()

    if case == "unavailable":
        assert posts == ["ad1358-standard"] and text == TALK + _note(TALK)
    else:  # BF-612: the gateway sends an empty completion again, on the same tier, as it does for its other callers
        assert posts == ["ad1358-standard"] * 2 and text == REVISED


async def test_a_revision_that_comes_after_the_limit_is_not_taken_and_not_waited_for(
    ship: Any, monkeypatch: pytest.MonkeyPatch,
) -> None:
    _built("check_shared_history")
    monkeypatch.setattr(f"{MODULE}.REVISION_TIMEOUT_SECONDS", 0.5)
    stopped, release = asyncio.Event(), asyncio.Event()

    async def handle(_request: httpx.Request) -> httpx.Response:
        try:
            await asyncio.sleep(20)
        except asyncio.CancelledError:  # a transport that is slow to stop, and answers all the same
            stopped.set()
            await asyncio.wait_for(release.wait(), timeout=8)
        return _completion(REVISED)

    client = ship.runtime.llm_client = _gateway(monkeypatch, handle)
    loop = asyncio.get_running_loop()
    started = loop.time()
    try:
        text = await _check(ship.runtime, TALK)
        waited = loop.time() - started
        release.set()
        async with asyncio.timeout(5):
            while _built("_ENDING"):  # the call is owned until it has ended
                await asyncio.sleep(0.01)
    finally:
        release.set()
        await client.close()

    assert text == TALK + _note(TALK)
    assert stopped.is_set() and waited < 4


async def test_a_cancel_from_outside_passes_on_and_stops_the_call(ship: Any) -> None:
    model = ship.runtime.llm_client = _Model(act="hangs")
    step = asyncio.create_task(DmReplyPipeline(_ctx(ship.runtime, TALK)).step_4q_shared_history_check())
    async with asyncio.timeout(5):
        while not model.requests:
            await asyncio.sleep(0.01)

    step.cancel()
    with pytest.raises(asyncio.CancelledError):
        await step

    async with asyncio.timeout(5):
        while not model.left:
            await asyncio.sleep(0.01)


# -- review round 1: the log, and the real episode store ------------------------------------------------------


@pytest.mark.parametrize(
    ("case", "outcome"),
    [("supported", "supported"), ("unknown", "not known"), ("raised", "raised by the Captain"),
     ("fifth", "not looked at")],
)
async def test_the_log_says_what_became_of_a_claim(
    ship: Any, caplog: pytest.LogCaptureFixture, case: str, outcome: str,
) -> None:
    message, reply = "Hello Ezri", TALK
    if case == "supported":
        _said(ship, "captain", "The opera was dull.")
    elif case == "unknown":
        ship.runtime.chat_thread_store = None
    elif case == "raised":
        message = "How did the opera go?"
    else:
        reply = " ".join([TALK] * 5)

    with caplog.at_level(logging.INFO, logger=MODULE):
        await _check(ship.runtime, reply, message=message)

    lines = [r.getMessage() for r in caplog.records if "AD-1358: shared-history claim" in r.getMessage()]
    assert len(lines) == (5 if case == "fifth" else 1)
    assert "opera" in lines[-1] and lines[-1].endswith(f"outcome={outcome}")


@pytest.fixture
async def memory(tmp_path: Path) -> Any:
    store = EpisodicMemory(db_path=str(tmp_path / "episodic.db"), relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


@pytest.mark.parametrize("kind", ["note", "claim", "title", "number", "cut-link", "whole-link"])
async def test_what_an_episode_kept_of_her_reply_is_no_evidence(ship: Any, memory: Any, kind: str) -> None:
    later = expected = ""
    if kind == "note":
        draft, tail = f"{TALK} " + "Z" * (479 - len(TALK)), "[No stored record "
        later = "You told me last week to store the records."
    elif kind == "cut-link":
        tail = ". [more](https://opera."
        draft = "Z" * (500 - len(tail)) + tail + "ship.invalid/last-review)."
    elif kind == "whole-link":
        draft = tail = "Notes: [more](https://opera.ship.invalid/last-review)."
    else:
        tail = {
            "claim": "You told me that the opera bored you ",
            "title": "You told me that the opera bored Dr. Pulaski ",
            "number": "You told me that version 2.0 bored you ",
        }[kind]
        draft = "Z" * (498 - len(tail)) + f". {tail}last week."
    if kind == "number":  # a sentence with a stop inside it gets the note
        later = "You told me last week that version 2.0 bored you."
        expected = later + _note(later)
    ship.runtime.episodic_memory, ship.runtime.llm_client = memory, None
    await asyncio.wait_for(DmReplyPipeline(_ctx(ship.runtime, draft)).run(), timeout=30)
    [stored] = await memory.recent_for_agent(AGENT_ID, 5)
    kept = stored.outcomes[0]["response"]
    assert kept.endswith(tail) and len(kept) == (len(draft) if kind == "whole-link" else 500)  # premise: step 5's cut

    ship.runtime.llm_client = _Model()
    assert await _check(ship.runtime, later or TALK) == (expected or REVISED)


@pytest.mark.parametrize(
    ("said", "reflection"),
    [("[Action: direct_message] Ezri: Hello", "Ezri handled direct_message: You told me that the opera bored"),
     ("[Proactive thought] Ezri: The opera bored the crew.", None)],
    ids=["cut-reflection", "own-thought"],
)
async def test_her_own_words_in_another_writers_episode_are_no_evidence(
    ship: Any, memory: Any, said: str, reflection: str | None,
) -> None:
    await memory.store(Episode(agent_ids=[AGENT_ID], user_input=said, reflection=reflection))
    [_] = await memory.recent_for_agent(AGENT_ID, 5)  # premise: it is stored
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == REVISED


@pytest.mark.parametrize(("owner", "expected"), [(AGENT_ID, TALK), ("ad1358-another", REVISED)], ids=["own", "another"])
async def test_only_her_own_stored_episode_is_evidence(ship: Any, memory: Any, owner: str, expected: str) -> None:
    await memory.store(Episode(agent_ids=[owner], user_input="[1:1 with Ezri] Captain: The opera was dull."))
    [_] = await memory.recent_for_agent(owner, 5)  # premise: it is stored
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == expected


async def test_reading_an_episode_with_an_old_checksum_renews_the_checksum_and_nothing_else(
    ship: Any, memory: Any,
) -> None:
    episode = Episode(agent_ids=[AGENT_ID], user_input="[1:1 with Ezri] Captain: The opera was dull.")
    await memory.store(episode)
    before = await memory.get_episode_metadata(episode.id)
    memory._collection.update(ids=[episode.id], metadatas=[{**before, "content_hash": "0" * 64, "_hash_v": 1}])
    assert await memory.get_episode_metadata(episode.id) != before
    ship.runtime.episodic_memory = memory

    assert await _check(ship.runtime, TALK) == TALK
    assert await memory.get_episode_metadata(episode.id) == before


# -- review round 2: a sentence that is not clearly plain is not replaced ------------------------------------------


@pytest.mark.parametrize(
    ("draft", "claim"),
    [
        ("You told me <i>last week</i> that the opera bored you.",
         "You told me (i)last week(/i) that the opera bored you."),
        ("You told me last week that [the opera](https://ship.invalid/a(b)c) bored you.",
         "You told me last week that (the opera)(https://ship.invalid/a(b)c) bored you."),
        ('You told me last week that "the opera" bored you.', "You told me last week that 'the opera' bored you."),
        ("You told me last week that `opera` bored you.", "You told me last week that 'opera' bored you."),
        ("You told me last week that version 2.0 bored you.", "You told me last week that version 2.0 bored you."),
        ("You told me last week that Dr. Pulaski bored you.", "You told me last week that Dr. Pulaski bored you."),
        ("You told me last week... the opera bored you.", "You told me last week... the opera bored you."),
        ("**Last week** you told me that the opera bored you.", "Last week** you told me that the opera bored you."),
        (f"(Hello. {WEEK[:-1]})", f"{WEEK[:-1]})"),
        (f"[more](https://ship.invalid/a(b)c) {TALK}", TALK),
        (f'"Ready," I said. {TALK}', TALK),
        (f"`2.0` works. {TALK}", TALK),
        ("As Adm. Paris said last week you told me the opera bored you.",
         "Paris said last week you told me the opera bored you."),
        ("You told me last week that the opera bored Adm. Pulaski.", "You told me last week that the opera bored Adm."),
        (f"Hello.{TALK}", TALK),
        (f"See https://ship.invalid/a?b=C {WEEK}", f"b=C {WEEK}"),
        ("You told me the opera bored you last week\nand again today.", "You told me the opera bored you last week"),
    ],
    ids=["tag-inside", "link-inside", "quotation-inside", "code-inside", "number", "title", "three-dots", "bold-part",
         "bracket", "link-before", "quotation-before", "code-before", "short-form-before", "short-form-at-the-end",
         "no-space", "address", "broken-line"],
)
async def test_a_sentence_that_is_not_clearly_plain_keeps_its_words_and_gets_the_note(
    ship: Any, draft: str, claim: str,
) -> None:
    assert await _check(ship.runtime, draft) == draft + _note(claim)
    assert ship.runtime.llm_client.requests == []


@pytest.mark.parametrize(
    ("draft", "claim"),
    [
        ('You told me last week that "<intent emotion=warm>" was your favorite tag.',
         "You told me last week that '(intent emotion=warm)' was your favorite tag."),
        ("You told me last week that `<intent emotion=warm>` was your favorite tag.",
         "You told me last week that '(intent emotion=warm)' was your favorite tag."),
        (f"[more](https://ship.invalid/a(b)c) {TALK}", TALK),
    ],
    ids=["quoted-tag", "code-tag", "link"],
)
async def test_a_tag_or_a_link_of_a_sentence_that_is_not_replaced_reaches_the_last_step_whole(
    ship: Any, draft: str, claim: str,
) -> None:
    ship.runtime.config.avatar_telemetry.divergence_detection = True
    ctx = _ctx(ship.runtime, draft)

    await asyncio.wait_for(DmReplyPipeline(ctx).run(), timeout=30)

    assert ctx.response_text == strip_intent_self_tag(draft + _note(claim))
    assert ship.runtime.llm_client.requests == []
```

### Q-H7: `tests/test_ad811a_a2ui_choice.py` (one block, base `:329`)

SEARCH:
```python
        "step_4n_tool_write_ledger",
```
REPLACE:
```python
        "step_4n_tool_write_ledger",
        # AD-1358 S3 (#1750): it can replace one sentence, so it runs before the
        # guard, the notices and storage.
        "step_4q_shared_history_check",
```

### Q-H8: `tests/test_ad1156_plan_mode_reply_tags.py` (one block, base `:430`)

SEARCH:
```python
        "step_4n_tool_write_ledger", "step_4m_write_claim_guard", "step_4o_owned_steps_feedback",
```
REPLACE:
```python
        "step_4n_tool_write_ledger", "step_4q_shared_history_check",  # AD-1358 S3 (#1750)
        "step_4m_write_claim_guard", "step_4o_owned_steps_feedback",
```

### Q-H9: `tests/test_ad1156_plan_mode_side_effects.py` (two blocks, base `:731`, `:802`)

SEARCH:
```python
        cfg.dm_deliberate.enabled = True
        cfg.browser_tool.action_dispatch_enabled = True
```
REPLACE:
```python
        cfg.dm_deliberate.enabled = True
        cfg.dm_agentic.shared_history_check_enabled = True  # AD-1358 S3 (#1750)
        cfg.browser_tool.action_dispatch_enabled = True
```

SEARCH:
```python
    "step_4n_tool_write_ledger": ("A plan.", set(), set()),
```
REPLACE:
```python
    "step_4n_tool_write_ledger": ("A plan.", set(), set()),
    "step_4q_shared_history_check": ("A plan.", set(), set()),
```

### Q-H10: `tests/test_ad934_deliberate.py` (one block, base `:240-241`)

SEARCH:
```python
    # AD-1156 adds the plan-mode notice after that feedback step (23 -> 24).
    assert len(names) == 24
```
REPLACE:
```python
    # AD-1156 adds the plan-mode notice after that feedback step (23 -> 24).
    # AD-1358 S3 adds the shared-history check before the write guard (24 -> 25).
    assert len(names) == 25
```

### Q-H11: `tests/test_ad1152_agentic_correlation.py` (one block, base `:307`)

SEARCH:
```python
    assert config["dm_agentic"].pop("own_trace_context_enabled") is False
```
REPLACE:
```python
    assert config["dm_agentic"].pop("own_trace_context_enabled") is False
    # AD-1358 S3's inert shared-history switch was added after this capture too.
    assert config["dm_agentic"].pop("shared_history_check_enabled") is False
```

### Q-H12: `tests/test_ad1270e1_config_facade.py` (one block, base `:1612`)

SEARCH:
```python
    assert counts["field_definitions"] == 1930  # AD-1379 S2 (#1945): 1929 -> 1930; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1358 S3 (#1750) adds DmAgenticConfig.shared_history_check_enabled (1930 -> 1931).
    assert counts["field_definitions"] == 1931  # AD-1358 S3 (#1750): 1930 -> 1931; AD-1206 intentionally adds github_repository.
```

### Q-H13: `tests/test_ad1270e2i_agentic_models.py` (one block, base `:296`)

SEARCH:
```python
                           'own_trace_context_enabled': False,
```
REPLACE:
```python
                           'own_trace_context_enabled': False,
                           # AD-1358 S3: default-OFF shared-history check (a bool, no bound).
                           'shared_history_check_enabled': False,
```

### Q-H14: `docs/development/config-profiles.yaml` (three blocks, base `:15-17`, `:21-25`, `:629`)

SEARCH:
```yaml
  measured_at_commit: AD-1379 S2 (issue 1945) adds dreaming.skill_decay_shadow_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1421 S1 (issue 2066); every other count is unchanged (that
    entry measured 462, 242, 220, 86 and 156)
```
REPLACE:
```yaml
  measured_at_commit: AD-1358 S3 (issue 1750) adds dm_agentic.shared_history_check_enabled, default-False and not
    armed by config/system.yaml, to the counts of AD-1379 S2 (issue 1945); every other count is unchanged (that
    entry measured 463, 243, 220, 86 and 157)
```

SEARCH:
```yaml
  boolean_fields_reachable: 463
  default_false: 243
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 157
```
REPLACE:
```yaml
  boolean_fields_reachable: 464
  default_false: 244
  default_true: 220
  default_false_armed_by_system_yaml: 86
  default_false_never_armed: 158
```

SEARCH:
```yaml
- path: dm_agentic.budget_awareness_enabled
```
REPLACE:
```yaml
- path: dm_agentic.shared_history_check_enabled
  kind: consent-gate
  profiles: []
  evidence_to_promote: Not promotable by a test. Arming it lets the ship have a crew member rewrite one sentence of
    a reply, or add a sentence under it, when the reply claims a shared past that nothing stored supports (AD-1358,
    issue 1750); arming it is the Captain's decision. tests/test_ad1358_s3_shared_history_check.py proves the issue's
    greeting through the whole pipeline when it is on, and that nothing is read or changed when it is off.
  external_dependency: null
  requires: []
  conflicts_with: []
- path: dm_agentic.budget_awareness_enabled
```

### Q-HK1: `PROGRESS.md` (base `:1-2`; the entry goes above whatever entry is first; commit C3)

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1750 (YYYY-MM-DD), AD-1358 slice 3 -- a shared past nobody raised can be checked against the record before it is sent.**
- **Why.** Greeted with "Hello Ezri", she answered "Last time you beat me twice", and nothing stored supports it. Such a line is then kept as her memory.
- **Change.** With `dm_agentic.shared_history_check_enabled` on, a one-to-one reply that claims a past event with the Captain that he did not raise is held against the game records, her rooms and her episodes. Without a record she rewrites that one sentence, when the reply passes the plain-text tests; if not, or if that does not work out, her words stay and the reply says that no stored record was found. Her own lines in the listed wordings do not count as evidence.
- **Off by default.** Then nothing is read and the reply is unchanged. Turning it on is the Captain's word.
- **Kept apart.** `recall_confidence_gating_enabled` stays false until the baseline of #1859 is measured.
- **Contract.** `prompts/ad-1358-s3-a-shared-past-nobody-raised-is-checked-before-it-is-sent.md`. Tests: `tests/test_ad1358_s3_shared_history_check.py`.

```

### Q-HK2: `DECISIONS.md` (base `:11-12`, the top of Era V; commit C3)

SEARCH (the ASCII tail of the heading at `:11`):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1750 -- AD-1358 slice 3: wording selects a claim about a shared past, stored evidence decides (YYYY-MM-DD, #1750)
- **The rule.** The ship tells a missing record as a missing record, not as a false claim, and does not take a rewrite that denies the event in a listed form. When the evidence is not known, that claim stays.
- **Her words stay hers.** She rewrites one sentence herself, once. The ship deletes nothing; at most it adds a plain note.
- **A failed test replaces nothing.** A sentence is rewritten when the reply passes the plain-text tests.
- **A claim does not support itself.** Her own lines in the listed wordings, the ship's note, and what an episode keeps of her words are left out of the evidence.
- **Its own step before the write guard,** because the guard promises never to rewrite.
- **Rejected.** A model call on every reply to look for claims, a rewrite of the whole reply, and a stronger prompt line alone.

```

## 11. Acceptance criteria

- [ ] #1750 acceptance 1: H1. Acceptance 2: H2.
- [ ] 146 nodes pass, all red on the base; each mutant of section 5 has the stated red count.
- [ ] Switch off: the reply is byte-identical and nothing is read (H14). A value that is no boolean is refused at load (H22).
- [ ] The scripts of PH6 end as stated; PH7 finds nothing.
- [ ] The three `--check` commands of section 6 pass with the stated counts.
- [ ] `config/system.yaml` is unchanged; no switch is armed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 16 `Q-` headings in document order (Q-H1 to Q-H14, Q-HK1, Q-HK2): 26 SEARCH/REPLACE blocks and 2 new files (Q-H1, Q-H6). Product 13: `lookup_claim.py` 2, `reply_pipeline.py` 7, `history.py` 3, `agentic.py` 1. Tests 8: one each in six files, two in `test_ad1156_plan_mode_side_effects.py`. `config-profiles.yaml` 3, `PROGRESS.md` 1, `DECISIONS.md` 1. Paths in C2: 16 (5 product, 8 tests, 3 documents). Placeholders: the date, twice. Test functions 35, nodes 146, all red before the change. Mutants 39, in the order of section 5 (1, 10, 1, 3, 1, 3, 2, 6, 3, 1, 63, 6, 5, 7, 2, 3, 1, 2, 2, 2, 4, 4, 5, 1, 1, 9, 1, 2, 8, 21, 4, 1, 6, 3, 2, 4, 2, 3, 4), controls 1.

## 12. PR paragraph, tracking, what this does not change

> **#1750, AD-1358 slice 3.** An agent greeted with "Hello" answered that the Captain had beaten her twice last time. Nothing on record supports it. A new step in the one-to-one reply pipeline, off by default, finds a sentence that claims a past event with the Captain that he did not raise, and looks for a stored record: the game records for a result, her own rooms and the Captain's words in her episodes for anything else. Without one, and when the reply passes the plain-text tests, she rewrites that one sentence through one short model request. If the reply does not pass them, if the request fails, or if the rewrite does not pass its own tests, her words stay and the reply says that no stored record was found. When the evidence is not known, that claim stays as it is. Her own lines in the listed wordings are not evidence. Reading an episode can renew its checksum, as for the reader's other callers. With the switch off nothing is read and the reply is byte-identical. Refs #1750.

**Tracking.** Q-HK1, Q-HK2 and the ledger pair. After the merge: record slice 3 on #1750 with the acceptance lines, and the SD-7 line (2.9) as a separate later question.

**Not changed:** step 4m, recall, the tally of slice 1, the lookup check of slice 2, group and federated replies, trust, `recall_confidence_gating_enabled`, any armed setting.

## 13. Verified Against Codebase (2026-12-26, `G:\tmp\bld-s2guard`)

| Claim | Evidence |
|---|---|
| 4m says it never rewrites her substance | `reply_pipeline.py:2458` |
| 24 steps, their order, the docstring count | `reply_pipeline.py:478-529`; `test_ad1248_slice_b.py:476-487` |
| Group replies run another list | `reply_pipeline.py:565-577` |
| Plan mode's allowed list | `reply_pipeline.py:417-431` |
| The model-call pattern of 4j | `reply_pipeline.py:2349-2379` |
| The episode keeps 500 characters of the reply | `reply_pipeline.py:2623` |
| `_mask_quoted` keeps length and lines | `lookup_claim.py:108-158` |
| None means both "nothing recorded" and "not known" | `history.py:226, 244-245, 259-266` |
| The one caller of `read_head_to_head` in the agent | `cognitive_agent.py:9097-9106` |
| The records reader, the game types | `oracle_service.py:147`; `recreation/service.py:126` |
| A room is read only for its participants | `threads/__init__.py:1702-1730` |
| `recent_for_agent(agent_id, k)` | `episodic.py:4380` |
| `LLMRequest`, `LLMResponse.error` | `types.py:310-334, 338-348` |
| The setting's place and the counts | `agentic.py:781-794`; `config-profiles.yaml:15-25`; `test_ad1270e1_config_facade.py:1612` |
| SD-7, SD-12, SD-13 | `standing-decisions-audit.md:33, 38-39, 75, 87-89` |

Read for v1.1 (2026-12-27, `G:\tmp\bld-gatea2`; its line numbers):

| Claim | Evidence |
|---|---|
| `exact_tier` is an existing request field, and limits the chain to one tier | `types.py:334`; `cognitive/llm_client.py:1504, 1571-1574, 2055-2065` |
| An empty completion is sent again, a 429 too, with `exact_tier` as without | `llm_client.py:1696-1770, 1917-1952` |
| The checksum is renewed by the reader, and by the other recall paths | `episodic.py:2171-2187, 4247-4249, 4896-4898, 5385-5387, 5434-5436`; the write at `:1190-1198` |
| The start-up sweep renews the newest 200 rows | `episodic.py:989-1076` |
| A read fetches the whole collection, in a worker thread | `episodic.py:1405-1410, 1422-1423, 2156-2169, 4391-4394` |
| The reader is limited to the asking agent's own episodes | `episodic.py:1396-1402` |
| Step 5 keeps 500 characters, in plan mode too | `reply_pipeline.py:395, 398-413, 2676` |
| The emotion tag, and the step that takes it out | `avatars/divergence_detector.py:94-97, 144-147, 271-283, 494-507` |
| `strict=True` on a field is already used here, and does not reach the generated files | `config_models/agentic.py:910`; `gen_config_reference.py:127-138` prints six bounds; the facade line holds name and default (`config-facade-baseline.yaml:1555`); `check_config_profiles.py:166` asks `annotation is bool`, which stays |

Read for v1.2 (2026-12-27, `G:\tmp\bld-gatea3`; its line numbers, also those of `cognitive_agent.py` and `proactive.py` in 2.3 and 17):

| Claim | Evidence |
|---|---|
| Writers cut her words in an episode at different lengths and in different fields | `cognitive_agent.py:13347, 13370, 13588, 13592`; `reply_pipeline.py:2676`; `proactive.py:1875, 1881, 1885`; `routers/chat.py:436, 449`; `routers/thread_fanout.py:1214` |
| The label `[1:1 with ...] Captain:` is written by step 5 and the shell | `reply_pipeline.py:2695`; `experience/commands/session.py:166` |
| `[1:1 background task] Captain:` can carry the text of an owned item, so it is not read | `turn_promotion.py:1602`; `cognitive_agent.py:6053` |
| An episode reads back with its stored `user_input` | `episodic.py:4766` |
| The episodes of H35 pass the store's gate | `episodic.py:2084-2135` |
| A row is stored whole; an agent's row passes the egress composition first | `threads/__init__.py:1408-1427, 1485-1493` |
| Move and other bracket tags are parsed before this step | `reply_pipeline.py:510-536` |
| The divergence step's tag may stand in quotes, and is taken out anywhere | `avatars/divergence_detector.py:94-97, 144-147, 271-283` |
| The async rule | `docs/development/engineering-principles.md:87-88` |
| `complete` is a coroutine function in the three clients | `llm_client.py:251, 1463, 2923` |
| Python 3.12 or later | `pyproject.toml:9` |

## 14. Absence Verified (2026-12-26)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No `shared_history` name in the product | Grep `shared_history\|SharedHistory` in `src/probos/**/*.py` | none | yes |
| No other test lists the steps exactly | Grep `_full_steps\(` in `tests` | ten places in nine files; exact lists only in `test_ad811a:310`, `test_ad1156_plan_mode_reply_tags:421`, `test_ad1156_plan_mode_side_effects:819`; the count in `test_ad934:236`, `test_ad1248_slice_b:483` | yes |
| The step runs only for one-to-one replies | Grep `DmReplyPipeline\(` in `src/probos` | `routers/agents.py:3979` (whole run), `thread_fanout.py:986` (group list), `reply_pipeline.py:2821` (plan-mode text) | yes |
| No test pins the parameters of `read_head_to_head` | Grep `signature\(` in `test_ad1358_s1_head_to_head.py` | `:682` asks only that `current_game_id` is one | yes, for this file |
| One reader of the setting (2026-12-27) | Grep `shared_history` in `*.py`, `*.yaml` of `G:\tmp\bld-gatea2` | in `src`: the field, the step (`reply_pipeline.py:2466`), the module, a comment in `lookup_claim.py`; the rest are tests and the two generated files | yes |
| No episode reader that is bounded to one agent and renews nothing (2026-12-27) | Grep `_verify_episode_hash`, `async def recent`, `recent_for_agent` in `episodic.py` | `recent` and `recall_by_intent` renew nothing, but read all agents' episodes; `recent_for_agent` and the four recall paths renew | yes, for the readers this search names |

## 15. Prior Art and Blind Spots

- **Internal:** AD-981b (recall honesty when he asks), AD-1285 and slice 2 (the record decides, the wording selects), AD-986b (her own rooms as evidence), BF-741 (a statement she took back is no fact).
- **External, one search:** [RARR](https://arxiv.org/abs/2210.08726) looks for evidence and edits only what is unsupported, keeping the rest of the text; adopted as the one-sentence revision. [Chain-of-Verification](https://arxiv.org/pdf/2309.11495) drafts, checks and revises with model calls; the order is adopted, a model as the judge is not, because the ship holds a record. A [review of self-correction with outside knowledge](https://arxiv.org/pdf/2506.19607) points the same way. `docs/research/reference-projects.md` was not examined.
- **Blind spots looked at:** a claim that supports itself through its stored row, its episode or the ship's own note (2.3); "nothing recorded" read as "not known" (2.3); a just-finished game ("You beat me!" has no past-time cue); quotes and tags inside the sentence; a revision that repeats the claim.
- **Considered, later:** a report-only mode, other languages, claims about other crew members, group replies; one episode read for a reply instead of one for each claim (v1.1).

## 16. Revision 1 (v1.1, 2026-12-27, after review round 1)

History. Not a statement of what the code does now; sections 2, 17.4 and 18 are.

Round 1 on v1 (sha16 `e24964166b5f8cb0`): NOT READY, nine findings to repair, one to file, size findings 0. The orchestrator ran the reviewer's probes again from fresh folders, and those it ran gave the same results. This section says what v1.1 changed. Round 2 found that several of these repairs did less than this section claimed; where it differs from section 17, section 17 holds.

**No public signature of a shared module changes.** `llm_client.py`, `episodic.py` and `types.py` are not touched. The changed blocks are Q-H1, Q-H5 and Q-H6, one line of Q-HK2 and one clause of the PR paragraph; the other product and test blocks are those of v1.

| Finding | Decision | Where |
|---|---|---|
| 1, a word arms the check | the field is strict; a value that is no boolean is refused at load | Q-H5; H22, S25 |
| 2, a tag is eaten | tags are masked at their full length and stay outside the span; a sentence with a tag inside is passed over. The same search had one more edge, a stop inside a sentence ("version 2.0", "Dr. Pulaski"), repaired with it | `_TAG`, `_TAG_LEFT`, `_INNER_STOP`, `_scan`; H9, H23, H24, S14 to S16 |
| 3, a denial is taken | a wide list of negations and words of falsity, after the uncertain wording is taken out | `_DENIAL`, `_acceptable`, the request; H11, H19, H25, S17 |
| 4, one call, two sendings | `exact_tier=True`, and 2.6 states the gateway's rule instead of promising against it | `_revise`; H19, H26, S21 |
| 5, several sentences, Markdown | one ended sentence of plain text | `_FORMAT`, `_MORE`, `_ENDED`; H11, H25, S18 to S20 |
| 6, a cut note is evidence | her tags are no evidence, whole or cut; nor is the cut end of a stored reply | `_without_claims`, `_finished`; H30, S5, S24 |
| 7, the reader writes | the promise is withdrawn and the write declared (2.6); the code stays | module docstring; H32 |
| 8, a late revision is taken | a wait of its own that drops a late result and owns the call until it ends | `_in_time`, `_ended`, `_ENDING`; H27, H28, S11, S22, S23 |
| 9, no trace of unchanged claims | one INFO line for each claim found, with one of five outcomes | `check_shared_history`; H29, S26 |
| 10, the double has no owner | the double filters by owner, its episodes have one, and the real reader has tests | `_Episodes`, H5, H6; H31 |

**Options, ranked by correctness, safety, compatibility, fit, reversibility and validation cost:**

| Finding | 1, chosen | 2 | 3 |
|---|---|---|---|
| 1 | `strict=True` on the field: refused at load, like every other invalid value | a validator that turns another type into false with a warning: a typing error would go unseen | a type test in the step: the loader has converted the value by then |
| 2 | mask the tag, pass over a sentence that holds one | end the sentence at a tag: half a sentence would be replaced | take tags out before the check: the divergence step would lose its tag |
| 3 | a wide list: a wrong refusal costs the plain note | a narrow list of negation with an event word: more denials pass | a second model call as the judge: a cost, and a judge that can err |
| 4 | the existing exact tier, and a true statement of the rest | a new request field for one sending: a shared type and the gateway change for one caller, which would lose the repair of a worn-out connection (BF-612) that its other callers have | leave the chain: a failed standard tier can end on the deep one |
| 5 | refuse, then the note | take the marks out: the ship would edit her words | the request text alone: it does not bind the answer |
| 6 | leave out every tag of hers, and the cut end | a pattern for each length of the note's beginning: a cut claim stays evidence | store more than 500 characters: a changed store for one check |
| 7 | declare it | a no-repair keyword on `recent_for_agent`: a public signature of the episode store and its double, for a write that changes no word, that the agent's other recall paths make too, and that ends when the row matches | `recent()` or `recall_by_intent()` with a filter: they renew nothing, but read all agents' episodes |
| 8 | `asyncio.wait`, tell the call to stop, own it | `wait_for` and a clock test after it: the late result is dropped, but the Captain waits for the call to end | declare it: the wait has no bound then |
| 9 | INFO, one line for each claim found | DEBUG: not in the log he reads | the claims in the reply's metadata: a stored shape changes |
| 10 | repair: about ten lines | record it for later | |

**What would change 7 and 4:** a rule that plan mode may not renew a checksum anywhere, which would reach the recall paths too; or a measured cost of second sendings.

**Families looked through before the blocks were written:** types of a setting; tags before, inside, after, quoted, cut, and links; stops inside a sentence; several sentences; Markdown at the start and around; denials; tiers, empty completions, 429, late answers, a cancel from outside; reads that write; notes and claims cut at 500 characters, in plan mode too; outcomes without a log line.

**Known and declared:** see section 17, which replaces the list that stood here.

**Counts, v1 to v1.1:** functions 21 to 32; nodes 54 to 105, all red on the tree of C1; on v1's C2 37 red and 68 green; mutants 13 to 26. **Unchanged:** 26 SEARCH/REPLACE blocks and their SEARCH texts, 2 new files, 13 product blocks, 16 paths in C2, F1-H (14 files), F1-S, F1-G, the seven changed test files, the step list and its count, 464, 244, 220, 86, 158 and 1931, 1929. The description and the default of the field are v1's, so `config-reference.md`, `config-facade-baseline.yaml` and `config-profiles.yaml` are expected to equal those of v1's C2 byte for byte.

**Why v1 missed them.** The scripted model and the episode double stood in for the parts whose behaviour the contract made promises about. H22, H23, H26, H27 and H30 to H32 drive the loader, the divergence step, the gateway and the episode store themselves.

## 17. Revision 2 (v1.2, 2026-12-27, after review round 2)

Round 2 on v1.1 (sha16 `dab8cf94c30c83ee`): NOT READY, five P2 and two P3, size findings 0. The seven are repaired; none is filed. F1 to F7 are the numbers of that report.

### 17.1 Decision: the mechanism changes

v1.1 told tags, links, quotations and sentence ends apart by masks, and used the result for three things: to find a claim, to choose what is replaced, and to filter the evidence. An error is cheap in the first and costly in the other two, where it deletes text or lets a claim support itself. F1, F2 and F4, and T and V of round 1, are edges of those two uses. Another clause in the masks would have left the next edge to the next review, so the masks lose both uses:

- **Replacing:** the masks propose a place. `_replaceable` asks the reply itself whether that place is plain, and what it does not recognise as plain gets the note (2.4).
- **Evidence:** what an episode keeps of her words is not read, and a line of hers in a room counts only without a past time, a shared event or uncertain wording (2.3). No tail has to be recognised as cut.

| Rank | Option | Correctness | Safety | Compatibility | Fit | Reversibility | Validation cost |
|---|---|---|---|---|---|---|---|
| **1, chosen** | pass-list for the replacement, simpler evidence | a shape that fails a test of 2.4 gets the note | a failed test changes no character | fewer sentences are rewritten than on v1.1 | one new helper of three questions; `_finished`, `_without_claims` and `_TAG_LEFT` go | one module | one table of shapes (H33) |
| 2 | a real tokeniser for tags, links, quotes and code | right for what it parses | an unparsed shape is still replaced | as v1.1 | a Markdown and tag parser in a reply step | one module | a grammar to test |
| 3 | more clauses in the masks (the review's smallest repairs) | right for the listed cases | the next edge deletes text | as v1.1 | small, and grows with each review | one module | low now, again each round |
| 4 | no replacement at all, the note for each claim | no splice | highest | acceptance 1 of #1750 fails: the claim stays in the reply | smallest | one module | lowest |

**What it costs.** A reply or sentence that fails a test of 2.4 is not rewritten. Among those that pass are a whole number in the sentence (`opera 5`), `Version 2.0 works.` before it, and single quotation marks.

### 17.2 The seven findings

History. Not a statement of what the code does now; sections 2, 17.4 and 18 are.

| Finding | 1, chosen | 2 | 3 |
|---|---|---|---|
| F1, a cut claim is evidence | do not read what an episode keeps of her words; her rows hold them uncut | drop the tail back to a stop that is no inner stop: an unlisted short form (`Adm.`) is the next edge, and other writers cut at 100 and 400 characters, below the threshold of 450 | leave out a stored reply of 450 characters or more: the same second gap |
| F2, a link escapes the mask | `_replaceable` refuses a reply with a link; a web address is no content word | balanced and cut targets in the mask as the guard: one more clause | |
| F3, a stop or a control character is taken | `str.isprintable` and two letters side by side | the C1 range in the pattern: zero-width marks still pass | ask for a verb: a grammar |
| F4, quotes hide a tag | `_replaceable` reads the unmasked reply; the note writes `<` as `(` | search the unmasked span for a tag only: a quotation beside it stays an edge | |
| F5, a late answer is taken | the loop's clock is read before `task.result()` | file it: the review calls it injected-only, but it is a regression and the repair is two lines | a thread for the wait: more machinery for a promise nobody needs |
| F6, `ensure_future` | `asyncio.create_task`, the private parameter typed as a coroutine | | |
| F7, a wrong limit | the clause is gone; 2.4 and 17.4 say what happens, H11 pins it | a longer list of short forms: it never ends | |

| Finding | Blocks | Success path | Failure path | Tests, mutants |
|---|---|---|---|---|
| F1 | Q-H1: `_CAPTAIN_SAID`, `_texts_support`, `_told_by_her` | his rows, his words in episodes and her plain lines support as before | a claim that only her episode text supported gets the revision or the note | H5, H6, H30, H35; S7, S27, S29, S30 |
| F2 | Q-H1: `_replaceable`, `_URL`, `_TAG` | a plain reply is spliced as before | note, the link whole | H30, H33, H34; S28, S34, S35, S41 |
| F3 | Q-H1: `_FORMAT`, `_WORDED`, `_acceptable` | the seven sentences of H25 are taken | the note | H11; S32, S33 |
| F4 | Q-H1: `_WHOLE_TAG`, `_MARKUP`, `_ONE_SENTENCE`, `_SENTENCE_END`, `_parted`, `_replaceable`, `_NOTE_PLAIN`, `check_shared_history` | as F2 | note, the tag whole, then taken out by the divergence step as on the base | H17, H33, H34; S34 to S40 |
| F5 | Q-H1: `_in_time`, `_ended` | an answer in time is taken | `TimeoutError`, the note; the error of an answer that is not taken is read and logged | H12, H27, H28; S11, S22, S23, S31 |
| F6 | Q-H1: `_in_time` | the same | the same | PH7 |
| F7 | sections 2.4 and 16 | none | none | H11 unlisted-short-form; S19 |

### 17.3 What changed

**Blocks:** Q-H1 and Q-H6 (the two new files), three sentences of Q-HK1 and Q-HK2, the PR paragraph. **Unchanged:** Q-H2 to Q-H5, Q-H7 to Q-H14, the 26 SEARCH texts, the setting with its description and default, so the generated and baseline files are expected to equal those of v1.1's C2 (1931, 1929; 464, 244, 220, 86, 158).

**No public signature of a shared module changes.** In this item's own module the five public names keep their signatures too.

**Counts, v1.1 to v1.2:** functions 32 to 35; nodes 105 to 139, all red on the tree of C1; on v1.1's C2 37 red and 102 green; mutants 26 to 37 (four gone, fifteen new) and the control; blocks 26 and 2 new files, 13 product blocks, 16 paths in C2, F1-H (14 files), F1-S and F1-G as before.

**Census:** the new lines with a clock are `loop.time() + seconds` and `loop.time() <= deadline`. Neither matches one of the three patterns of `test_ad1375_s1a_conclusions_and_census.py:28-32`.

**Text taken back,** because round 2 or this reading showed it to be false or wider than the tests: "answers all ten"; a tag "stays outside"; "one plain sentence" as what is accepted; "waits at most 20 seconds"; "without its tags" and "without the unfinished end" for the evidence; "a short form outside the lists passes"; the bold mark that loses its partner (such a sentence is not replaced now).

### 17.4 Known and declared

It replaces the lists that stood in sections 9 and 16.

- **More notes, fewer rewrites.** As 17.1 says. Also after a one-word sentence of up to four letters ("Yes. You told me ..."), beside a capitalised name of up to four letters before the stop ("..., Ezri."), before a next sentence that does not begin with a capital, and at a line break without a stop.
- **An end that is mistaken.** A short form in small letters or of five letters or more, before a capital ("fig. A", "Lieut. Paris"), is taken for the end of a sentence. The replacement then takes the part before it.
- **The search is a pattern search.** English, the listed forms. A claim split over two sentences is missed. For an unlisted short form the note can quote a part of the sentence.
- **A denial outside the lists passes;** a sound revision with a listed negation is refused; an unlisted short form before another word refuses the revision. A revision without two ASCII letters side by side is refused, so one wholly in another script gets the note.
- **Her own words in a room count when their line has none of the three wordings.** So a line in which she took up the subject by other words ("I can't say whether the opera bored you") can support a later claim about it. A line with several sentences is left out whole when one of them has such wording.
- **What only an episode holds of her words is no evidence:** a talk older than the newest rows of her rooms, or one in the shell, is supported by the Captain's words alone. The note then says that no stored record was found, although an episode may hold her side of it.
- **A web address counts as words,** in his rows and hers. A shared host name can support a claim.
- **The wait is a timer of the event loop,** and an answer in time that the step sees late is dropped too.
- **The reads** have no time limit, and an episode read can renew a checksum (2.6).
- **As before:** questions are passed over; one word of his with the same stem counts, also when he doubts the claim; a failed read leaves the reply unchecked; a forfeited game has no record; more than 256 records of a type give no verdict; replayed, promoted and federated replies are not covered; the note stands after a trailing emotion tag. Two more, from the list that stood in section 9: a true claim in other words than the record can get the revision or the note, and an episode store that is absent or stopped counts as holding none.

## 18. Revision 3 (v1.3, 2026-12-27, after review round 3)

Round 3 on v1.2 (sha16 `138b770fd02d063f`): NOT READY, two P2 and two P3, size findings 0. The Architect's decision `brake3gatea50` was to continue with these four, mostly by deletion.

- **R3-F1, an address without a scheme was evidence.** The address rule of v1.2 is taken out on purpose. It came in for a cut link in an episode, and since v1.2 that text is not read. An address now counts as words (17.4), and `http` and `https` are common words.
- **R3-F2, numerals passed as letters.** A revision has to hold two ASCII letters side by side.
- **R3-F3, the shape table of 17.1 said more than the tests of 2.4 do.** The table is gone; `_replaceable` is unchanged.
- **R3-F4, the note can hold a capability-gap phrase in the words it quotes.** The sentence in 2.5 is gone.

**The two choices:** delete the idea of an address, not widen its pattern; ASCII letters, not a Unicode category.

**Blocks:** Q-H1, Q-H6, sentences of Q-HK1 and Q-HK2, the PR paragraph. The setting, its description and its default are those of v1.2, so the generated and baseline files are expected to equal those of v1.2's C2.

**Counts, v1.2 to v1.3, by reading:** functions 35; nodes 139 to 146 (H5 +3, H6 -1, H7 +1, H11 +4), red on the tree of C1; on v1.2's C2 7 red and 139 green; blocks 26, 2 new files, 16 paths in C2, F1-H, F1-S and F1-G as before.

**Mutants, 37 to 39:** S28 has another change; S42 and S43 are new; S13 goes from 59 to 63, S30 from 7 to 9, S33 from 4 to 8.

**H30 and the rows (read, not run; `G:\tmp\bld-gatea4`):** the one insert of a conversation row is `threads/__init__.py:1562`. Neither `reply_pipeline.py` nor this module calls an append method. The route stores her reply after `run()` (`routers/agents.py:4021, 4051`), and H30 does not go through the route.

## 19. Revision 4 (v1.4, 2026-12-27, after review round 4)

Round 4 on v1.3 (sha16 `d7f85280f27420c8`): NOT READY, two P3, both documentation, size findings 0. The Architect's decision `brake4gatea50` was to continue once, by deletion.

- **R4-F1 and R4-F2.** Sentences that described the tests of `_replaceable` in other words than 2.4 are taken out: two docstrings and a comment of Q-H1, a sentence of Q-HK2, and words in the rows H33 and PH8.
- **Same habit, not reported:** the comment above `_FORMAT` loses its list.
- **Unchanged:** the code, the test file, the setting, the counts and the mutants.
