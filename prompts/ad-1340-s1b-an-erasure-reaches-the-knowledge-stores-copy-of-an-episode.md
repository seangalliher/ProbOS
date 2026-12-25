# AD-1340 S1b (#1568): an erasure reaches the knowledge store's copy of an episode

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25, v2, after round 1 of the review
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25, v3, after round 2 of the review
**Changes since v2:** contract text only (two P3 findings of round 2). R10 now says what stays after which failure, and the census says what it covers and names the #1927 test. Tracker texts Q-K1 and Q-K2 change by one sentence each; Q-1 to Q-22 do not change (section 0).
**Status:** Draft v3, for review round 3 (a delta round over text, section 8). The issue stays as it is after the merge (S2c, S2d and S3 to S5 follow).
**Base:** main `8a095fd020e1c443d06ca0e32b2a93e1494f3136`, read at `G:\tmp\read-main-3c85`. Every SEARCH block is meant to match exactly once on that main, on the call-turn batch head (`G:\tmp\gatewt-cb1d`) and on the #1927 slice 3 candidate (`G:\tmp\bld-loop3`). Blocks anchor on text; line numbers are a reading aid. v2 was read on main `3f860171c` (`G:\tmp\read-main-3f86`), where the three product files, `warm_boot.py` and the census test are unchanged (section 14). **The batch tree** below is that main with #1927 slice 3 and this slice on it (`G:\tmp\bld-s1b-v2`); v3 counted the tests there.
**Number:** AD-1340 is the number of #1568. No new number is allocated and no new issue is made.
**Slice label:** `S1b`. S1 was "archive and erase", and this is the part of its "erasure erases every copy" that it missed. S2a and S2b are merged; S2c, S2d and S3 to S5 already name other work in PROGRESS.md and DECISIONS.md. `S1b` is not used anywhere (section 15).
**Kind:** one slice, three commits (C0 contract, C1 the change with its tests, C2 trackers).
**Dependencies:** none in text. In meaning it completes #1927 slice 3: that slice keeps an *archived* episode from coming back at a start, this one an *erased* episode. Either order of merging works. One focused file, the last of F1 group 33, exists only on a base that holds that slice (section 7).
**Size:** three product files, one new test file (12 functions, 22 nodes), one number in an existing census test, two trackers.
**Severity:** High (recorded on #1568): a privacy control reports success and the episode comes back.
**Text:** all new text is ASCII and follows the request's rule on word stems and on the status words of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Commit subjects carry no `AD-` or `BF-` token.

**The Captain's standing rules (2026-12-22):**
- Never pipe long inline Python through PowerShell: save a `.py` file and run it.
- A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded and retried.
- Defender settings and exclusions are never changed.

`PY` below is `d:/ProbOS/.venv/Scripts/python.exe`. In PowerShell run `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

## 0. Changes since v2 and since v1

**Since v2.** Q-1 to Q-22, the tests, the mutation table and the red counts are v2's, letter for letter.

| What | Why | Where |
|---|---|---|
| R10 said that the index row stays, whichever late step failed | Round 2, finding 2. After a failed index cleanup the index rows stay, and the audit rows are not marked either, because that step is never reached. After a failed audit marking only the audit rows stay as they were | Section 3 (steps 5 and 6), section 10, R10; Q-K1 and Q-K2, one sentence each |
| The census was called complete and was not | Round 2, finding 1. The #1927 test builds a real store and hands it to a warm boot; `bf656_boot_log_hygiene` and four others build one too and were in the groups, but not in the row | Section 7 (group 33, two rows, what the census claims), sections 8, 13, 14 and 15 |

**Since v1.** No statement of the product code changes: v2 changes comments, docstrings, tracker text, the register and the focused commands. No test, mutant row, red count or block number changes, and every mutant's Old text still occurs once, so mutation and red-before results from the v1 tree stand.

| What | Why | Where |
|---|---|---|
| "Nothing in ProbOS reads the Git history after this slice" was false | Finding 1: `/rollback` with another label and an absolute path writes an erased copy back | Section 4, D5, R1, R9, sections 8, 10, 13, 15; Q-3, Q-4, Q-K1, Q-K2 |
| "A repeated request completes an erasure that failed at any step" was too strong | Finding 2: a cascade can no longer find an episode whose rows and copy are gone | D2, section 3, property 4, R10; Q-K2 |
| The register gains R11 and R12 | Findings 3 and 4 | Section 11, properties 1 and 4; Q-6 |
| "An erasure never reports success over a copy" was too wide | It is true of one scan and of one delete, not of every erasure (R2, R3, R12) | Q-3, two docstrings; Q-K2, the rule |
| Three test files with a double of the knowledge store join F1 as group 33 | Finding 5 | Sections 7 and 13 |

**Round 1, how each finding is taken:**

| # | Severity and reach | Taken as | Why |
|---|---|---|---|
| 1 | P2, injected only, no regression | R9; the false claims corrected | It needs a console command that names an artifact of one kind by the absolute path of another. The check on the destination is one line, but it brings a new test, two changed mutant rows and another full round, for a path no ordinary use takes |
| 2 | P2, injected only, no regression | R10; the claims corrected | The base does the same. Kept retry work is a design of its own |
| 3 | P2, injected only, no regression | R11 | No producer writes an attachment into a copy (section 14, `dream_adapter.py:372`). The blob is kept, not lost |
| 4 | P2, other wiring only, no regression | R12 | The vessel always has an episodic memory (`__main__.py:675-702`) |
| 5 | P3, ordinary | Group 33 | A coverage gap in this contract |

---

## 1. Problem and reach

`POST /api/security/forget` erases an episode's live row, its index rows and its archive rows. It does not know the knowledge store (`knowledge/erasure.py` has no reference to it, and `routers/security.py:121-127` does not pass it). The knowledge store keeps its own copy, `episodes/{id}.json`:

1. **Written** by the request pipeline (`runtime.py:6426`), directly after `episodic_memory.store(episode)`.
2. **Loaded at every start**, up to 1,000 of them (`warm_boot.py:220`), and handed to `EpisodicMemory.seed()` (`cognitive/episodic.py:1908`), which adds every id that is not live. An erased id is not live, so the episode the Captain erased is live again after the next start.
3. **Read while running** by the Oracle's operational tier (`oracle_service.py:1274`) and the tiered knowledge loader (`tiered_knowledge.py:156`, `:212`).
4. **Written back** by the console's `/rollback episode <id>` from the store's Git history (`store.py:1458`).

**Live numbers** (the 20:53Z comment on #1568, read on main `a3c1122f5`; not measured again here): 1,000 copies, 988 of them naming an episode that is in the archive (640 `team_info`, 221 `schedule_lookup`, 101 `scout_report`, 38 others).

**Reach:** ordinary. Every erasure of an episode of the request pipeline, on every vessel with the knowledge store on (the default). Nothing has to fail for it.

## 1a. What the code says against the request

| # | Premise | What I found | Effect |
|---|---|---|---|
| P1 | `erasure.py` never mentions the knowledge store, and the route does not pass it in. | Confirmed (`security.py:121-127`). | D1, D7 |
| P2 | `runtime.py` writes the copy at about `:6413` or `:6426`. | `:6426`, and it is the only call in `src`. **It ignores what `store()` answered** (`:6421`). `store()` answers `SKIPPED` or `DUPLICATE` at seven places (`episodic.py:2086-2214`), and the copy is written then too. | **A copy can be the only record of an episode**: never live, never archived, and live after the next start. A cascade that scans only the live store and the archive cannot find it. D3 |
| P3 | `seed()` skips only live ids; #1927 slice 3 adds the archived ones, not the erased ones. | Confirmed on both trees. | The delete of the file is what keeps an erased episode away. |
| P4 | `rollback_artifact` can write an earlier version back "when the file has two or more commits". | Wider than that. **The commit that records the delete counts as one.** A copy with a single version has two commits once its delete is committed, and `rollback_artifact` then writes that version back. | Every erased copy could be written back, not only one with several versions. D5 |
| P5 | Remove the copy on all three erase paths. | Confirmed: `forget_episode`, `forget_resource`, `forget_agent_memory`. They meet in `_erase_episode`, but the delete belongs **before** it (D2). | Two call sites, one for the single path and one for both cascades. |
| P6 | (not in the request) | `EvictionDisposition.ERASE` has a second caller, the probe cleanup (`memory_probes.py:83`). Its episodes go straight to `EpisodicMemory` and never have a copy. | None |
| P7 | (not in the request) | `test_ad1346_admission_file_write_census.py:184` pins the number of `unlink` calls in `src` at 75, in all three trees. A new delete makes it 76. | One number changes in that test (Q-22). This is the kind of pin that turned gates red this week. |

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | Who deletes the copy? | `KnowledgeStore.erase_episode(id)`, called by the erasure. The store owns its files; the erasure owns the order. |
| D2 | When? | **First**, before the attachments and before the live row and the archive rows. If the delete fails, the episode is whole: still live or archived, its attachments still there, and the request can be repeated. If the copy went last and its delete failed, a repeated *cascade* would find nothing, because the live and archive rows it matches on would be gone. This is about a delete that fails. It is no promise for every later failure: once the rows and the copy are gone, a repeated cascade finds nothing, and only an erasure by the episode's id finishes what is left (R10). |
| D3 | Do the cascades look at the copies? | Yes, as a third scan after the live store and the archive (P2). Without it, erasing an agent's memory would report success and leave copies that become live at the next start. |
| D4 | What if the delete or the scan fails? | The delete raises: the single path raises the original error (HTTP 500), a cascade erases the rest and raises `ErasureCascadeIncomplete` (HTTP 500), as for every other failure today. A copy that cannot be read does not end the scan; the scan names the file in one WARNING (never its content) and raises after the last one. Erasing by that file's id removes it. |
| D5 | What about `/rollback`? | A rollback asked for as `episode` never writes a copy that is not there now. The check is on the label given, not on where the path of another label leads (R9). One check, directly before the write, with no suspension in between, so an erasure during the rollback wins. No list of erased ids is kept: the absence of the file is the record, and it survives a restart. |
| D6 | How is the file found? | By the directory's listing, never by building a path from the id. The id comes from an HTTP body: `../agents/scout` would otherwise delete a file of another kind, `what?` would raise on Windows, and `EP-000` would delete the copy of `ep-000` there. |
| D7 | How does the route get the store? | `getattr(runtime, "_knowledge_store", None)`, taken only when it is a real `KnowledgeStore`. `routers/system.py:300` and both console commands read it by that name, and the `isinstance` rule is that of the two stores beside it (AD-1341 S3 and S4). |
| D8 | What does the answer say? | A copy-only episode counts as one erased episode (`deleted_count` 1, its id in `deleted_episode_ids`). With a live or archived record as well, the numbers are those of today. |
| D9 | The Git commit? | The delete schedules the usual commit with the text `Erase an episode copy`. It names no id. |

**Heavier or weaker designs rejected (ranked):**
1. A list of erased ids that `seed()`, the writer and `/rollback` consult: it would also cover a copy written during an erasure and a restored backup, but it is a new record of what the Captain asked to forget, with its own retention question. Not needed for the reach above.
2. The delete inside `_erase_episode` (one call site): a failure there comes after `began = True`, so another member of the same cascade could unlink an attachment that the surviving episode still names (T5).
3. The delete inside `EpisodicMemory`: the memory would need the knowledge store, and it would change the file that both candidates in flight change.
4. Filtering in `load_episodes` or warm boot: the text would stay on disk and in the Oracle's answers.
5. No longer writing the copies: this changes what a new or lost live store can be filled from.
6. A public `knowledge_store` property on the runtime: a fourth product file, and the one with the most pins, for one more reader.
7. Purging the Git history: destructive, the Captain's (section 4).

## 3. Operation order and commits

**What an erasure of one episode does after this change:**

| Step | Action | If it fails |
|---|---|---|
| 1 | Take the erasure lock; refuse if a Ship's Archive entry or a pending exit note cites the episode | nothing erased (unchanged) |
| 2 | **Delete the knowledge store's copy (new)** | nothing else erased; the error is raised |
| 3 | Collect the attachments and their owners, decide which go | the copy is gone, the live and archive records are whole; repeat the request |
| 4 | Unlink the attachments | as before |
| 5 | Erase the live row, the archive rows and the index rows | as before. While a live or an archive row is left, a repeated request finds the episode again. When only the index cleanup failed, the index rows stay and step 6 is not reached: a repeated cascade finds nothing and answers 200; an erasure by the episode's id does both (R10) |
| 6 | Mark the audit rows | as before. The records and the index rows are gone, and the audit rows still name the episode: a repeated cascade finds nothing and answers 200; an erasure by the episode's id marks them (R10) |

**Commits:**
1. **C0:** this file only. Subject: `Build prompt: an erasure reaches the knowledge store's copy of an episode (#1568)`
2. **C1:** Q-1 to Q-22. Apply Q-21 and Q-22 alone first and run the red-before:
   - `tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py`: **17 failed, 5 passed**.
   - `tests/test_ad1346_admission_file_write_census.py`: **1 failed** (`test_every_file_with_a_file_write_is_a_row_and_every_row_is_one`: 75 found, 76 expected), the rest passed.

   Then Q-1 to Q-20. Subject: `An erasure deletes the knowledge store's copy of an episode (#1568)`
3. **C2:** Q-K1, Q-K2, then `PY scripts/gen_ad_ledger.py`. Subject: `Trackers: an erasure reaches the knowledge store's copy (#1568)`

Each commit body ends with `Refs #1568.` and the Co-authored-by trailer. `git diff --check` before each commit. Stop on any unexpected file with more than 200 deletions. Add files by name, never `git add -A`.

**The Builder may not:** change any file not named above, change an existing test other than the one place of Q-22, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than the above; a mutant whose red count differs from its cell; a focused test that is red after C1; another existing test that would need a change; "Access is denied (os error 5)". **One exception:** if the `unlink` number on the then current main is no longer 75, Q-22 takes that number plus one.

## 4. Captain boundary and the live checks

**Inside the delegated envelope:** the delete of the working file. The Captain asked for the erasure, the issue's third decision says "erasure still deletes, everywhere", and the control gets stronger. No setting, default, permission or stored format changes and no dependency is added.

**What the Captain does:** restart the vessel onto the merged build. Nothing else.

**What stays the Captain's: the copies in the Git history.** An erased copy that was committed can still be read from `.git` in the knowledge store by anyone with access to the disk (`git show`). ProbOS itself has one way left to bring it back (R9, found by the review; v1 said there was none). `/rollback episode <id>` writes nothing, but the console's `/rollback agent <path>` or `/rollback qa <path>` does, when `<path>` is the absolute path of the erased copy without `.json`. That needs the console, the erased id and a copy that was committed. The file is then there again and the next start makes the episode live; an erasure by its id removes it again. The exact question, when he wants to take it up:

> Should the text of episode copies be removed from the knowledge store's Git history, and should new copies stop going into it?

| Rank | Option | What it gives up |
|---|---|---|
| 1 (recommended) | Stop committing `episodes/`, and once, with the vessel stopped and a backup taken, rewrite that repository without the directory | `/rollback episode`, which has no known use. Trust, routing, agents and skills keep their history. **Destructive and not reversible.** |
| 2 | Stop committing `episodes/`, keep the past | Text erased so far stays in the history |
| 3 | Leave it | Every erased copy that was ever committed stays readable on the disk, and through R9 until that is settled |

This does not hold up the merge or the use of this slice. The PR and the #1568 comment must say plainly that the history keeps the text and that R9 can still bring a copy back.

**Live checks by the orchestrator** (read-only, aggregates only, no episode text):
1. **Left over from earlier erasures.** Count the ids that have an `eviction_audit` row with disposition `erased` and still have a file in the knowledge store's `episodes` directory. Leave out ids that start with `_qtest_`. If the count is above 0, give the Captain the ids: an erasure by episode id removes each one, live or not. This slice does not go looking for them.
2. **After the first erasure on this build:** no file for the erased id, and after the next start no live row for it.

## 5. Tests

One new file and one number in an existing test. A real `EpisodicMemory` with a real archive and index files, a real `KnowledgeStore` on `tmp_path` and the real app's `POST /api/security/forget`. No test sleeps and no assertion compares a measured time. No test uses the default repository path, which is the Captain's own store.

`tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py`, 12 functions, 22 nodes: on the base **17 failed, 5 passed**.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_an_erased_episode_is_not_live_after_the_next_start` | 3 (episode, agent, resource) | red 3 | The defect: copy, erase, second run, warm boot. The erased id is not live. A copy that was never live is seeded, so warm boot really ran. |
| T2 | `test_an_erasure_reaches_the_copy_of_an_archived_episode` | 3 | red 3 | The episode is only in the archive. Its archive row and its copy both go. |
| T3 | `test_an_episode_that_only_the_knowledge_store_holds_is_erased` | 3 | red 3 | P2. The answer counts it as one episode and names it. |
| T4 | `test_a_copy_that_cannot_be_deleted_leaves_the_episode_whole` | 1 | red 1 | HTTP 500; the live row, the copy and the attachment are untouched; the repeated request erases all three. |
| T5 | `test_a_cascade_erases_the_rest_and_keeps_what_the_whole_episode_names` | 2 (first, second) | red 2 | One of two copies cannot be deleted. HTTP 500; the other episode is gone; the shared attachment stays until the repeated request. |
| T6 | `test_an_id_that_names_no_copy_deletes_nothing` | 3 | green 3 | `../agents/scout`, `what?`, `EP-000`: 200, nothing deleted. |
| T7 | `test_a_copy_that_cannot_be_read_is_reported_after_the_matches_are_erased` | 1 | red 1 | HTTP 500 after the match is erased; the WARNING names the file and not its text; an erasure by its id removes it; the cascade then answers 200. |
| T8 | `test_a_rollback_never_writes_an_erased_copy_back` | 2 (one version, two versions) | red 2 | P4. |
| T9 | `test_a_rollback_of_a_copy_that_is_there_still_works` | 1 | green | The existing use. |
| T10 | `test_an_erasure_during_a_rollback_wins` | 1 | red 1 | The copy goes while the rollback waits for Git; nothing is written. |
| T11 | `test_the_delete_is_committed_without_the_episodes_id` | 1 | red 1 | D9: the commit's text, and the file is no longer tracked. |
| T12 | `test_a_runtime_without_a_real_store_erases_as_before` | 1 | green | D7. |

**How the red counts follow from the code.** On the base the route never touches the copy.
- T1, T2: the file is still there; in T1 `seed()` adds the erased id.
- T3: the answer names no episode.
- T4, T5, T7: the first answer is 200 instead of 500.
- T8, T11: the copy is still there after the erasure.
- T10: the base writes the old version back and returns True.
- T6, T9 and T12 describe what the base does too.

T8 to T11 need Git (T9 and T10 included) and are skipped without it, as in `test_knowledge_store.py`. The counts assume Git is present.

**Existing test edited (Q-22):** `test_ad1346_admission_file_write_census.py`, the number of `unlink` calls, 75 to 76, with the reason beside it. It is a census, not a defect kept as a contract: `knowledge/store.py` already has its row there (`the knowledge repo, among them episode copies (D218)`), and the new delete is one of the ship's own.

## 6. Mutation table

Each Old text is on one line and occurs exactly once in its file after C1. Leading spaces are not part of the text.

One command for every row: `PY -m pytest tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py -q -n 0`.

Tags: **S** = `src/probos/knowledge/store.py`, **E** = `src/probos/knowledge/erasure.py`, **R** = `src/probos/routers/security.py`.

| Mutant | File | Old | New | Expected red |
|---|---|---|---|---|
| M1 the file is not deleted | S | `(episodes_dir / name).unlink(missing_ok=True)` | `pass` | T1 3, T2 3, T3 3, T4 1, T5 2, T7 1, T8 2, T11 1: 16 |
| M2 the id becomes a path | S | `if name not in _episode_copy_names(episodes_dir):` | `if False:` | T6 3: 3 |
| M3 no commit for the delete | S | `await self._schedule_commit("Erase an episode copy")` | `pass` | T11: 1 |
| M4 copies that cannot be read are passed over | S | `raise RuntimeError(f"episode_copies_unreadable:{unreadable}")` | `pass` | T7: 1 |
| M5 a rollback writes an erased copy back | S | `if artifact_type == "episode" and not file_path.is_file():` | `if False:` | T8 2, T10 1: 3 |
| M6 no episode copy can be rolled back | S | `if artifact_type == "episode" and not file_path.is_file():` | `if artifact_type == "episode":` | T9: 1 |
| M7 the single path leaves the copy | E | `copy_erased = await _erase_copy(self._knowledge_store, episode_id)  # AD-1340 S1b: first, so a failed delete stops this erasure` | `copy_erased = False` | T1, T2, T3 (episode) 3, T4 1, T7 1, T8 2, T11 1: 8 |
| M8 the cascades leave the copy | E | `copy_erased = await _erase_copy(self._knowledge_store, episode_id)  # AD-1340 S1b: before its erase begins` | `copy_erased = False` | T1, T2, T3 (agent, resource) 6, T5 2, T7 1: 9 |
| M9 the copies are not scanned | E | `copied, copy_error = await self._scan("knowledge-store", _episode_copies(self._knowledge_store), matches)` | `copied, copy_error = [], None` | T3 (agent, resource) 2, T7 1: 3 |
| M10 a failed scan of the copies is not raised | E | `enumeration_error = next((e for e in (live_error, archive_error, copy_error) if e is not None), None)` | `enumeration_error = next((e for e in (live_error, archive_error) if e is not None), None)` | T7: 1 |
| M11 a copy-only episode is not counted | E | `deleted_episodes = 1  # AD-1340 S1b: only the knowledge store still held it` | `pass` | T3 3: 3 |
| M12 a member whose copy stayed is not whole | E | `began = False` | `began = True` | T5, one node: 1 |
| M13 the route does not pass the store | R | `knowledge_store=copies if isinstance(copies, KnowledgeStore) else None,  # AD-1340 S1b: a real store, or none` | `knowledge_store=None,` | T1 3, T2 3, T3 3, T4 1, T5 2, T7 1, T8 2, T11 1: 16 |
| M14 anything passes for a store | R | the same Old text as M13 | `knowledge_store=copies,` | T12: 1 |
| N1 control | S | `log = logging.getLogger(__name__)` | `log = logging.getLogger(__name__)  # control` | 0 |
| N2 control | E | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

Why some cells read as they do:
- **M2 kills all three nodes on either platform.** `../agents/scout` deletes the agent's file. `what?` raises on Windows, and elsewhere the answer claims an erased episode. `EP-000` deletes `ep-000`'s copy on Windows, and elsewhere the answer claims an erased episode.
- **M12 kills the node in which the failing episode comes first in the cascade.** In the other node the attachment is decided in the failing episode's own turn, which never gets that far. Which of the two node names is red depends on the order in which ChromaDB lists the ids (expected: `first`); the count is 1 either way.
- **T10 is red under M5 only**: it deletes the file itself, so it does not depend on the erasure.
- **No row for "the copy is deleted last".** That is a move of lines, not one line. T4's untouched attachment and live row are what hold the order.

## 7. Focused commands

**F0, on the C1 tree in the index** (`PY -m pytest <files> -q -n 0`):
- `tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1340_s1_erasure.py tests/test_bf939_shared_attachment_ownership.py tests/test_bf939_forget_route.py tests/test_bf905_erasure_live_scan.py tests/test_erasure_manager.py tests/test_knowledge_store.py`

**F1, on the C1 tree in the index**, the groups below, one line at a time, **every one of them before the gate**. A name `x` stands for `tests/test_x.py`.

```text
01: ad1340_s1_erasure ad1340_s1_restore_reset ad1340_s2a_lookup_route ad1340_s2b_restore_route ad1340_s1_eviction
02: ad1341_s3_erasure_cascade ad1341_s4_exit_note_erasure ad1341_s4_stand_down ad1341_s5_continuous_promotion ad1293_turn_record_reaches_episode
03: bf868_erasure_declared_fields bf869_fused_frame_refs bf905_erasure_live_scan erasure_manager bf984_recall_gate_coverage
04: bf939_shared_attachment_ownership bf939_forget_route bf938_ad607_binding ad1340_s2b_eviction_locking ad1340_s2b_restore
05: bf875_mcp_inbound_auth ad686b_oracle_write_semantic ad1378_s0_turn_provenance ad1025b_path_anchoring ad1340_s1_archive_store
06: knowledge_store knowledge_store_git_recovery bf960_knowledge_flush_race commands_knowledge ad541f_eviction_audit
07: bf656_boot_log_hygiene bf907_trust_identity persistent_identity semantic_knowledge ad585_tiered_knowledge
08: ad1156_plan_mode_learning ad1360_s2b_direct_producer_guard ad1360_s2b_entry_chains bf938_episode_source_guard bf892_spawn_env_guard
09: bf1036_s2_skill_correction_reachable public_apis quality_hardening proactive distribution
10: ad686_oracle_semantic_tier bf675_oracle_tier5_sovereignty bf935_scout_report_display ad1138_records_semantic_index ad1302_s1_claim_currency
11: ad1192_owned_steps_finalization ad819_rebuild_episodic bf984_rebuild_binding bf902_fts_reconciliation bf813_denial_consumers
12: ward_room memory_architecture finalize participant_index issue1419_failed_start_rollback
13: ad1346_admission_store_census ad1346_admission_store_family_census ad1346_admission_file_write_census ad1346_admission_store_writes ad1346_admission_effect_census
14: ad1346_admission_service ad1346_admission_egress_census ad1346_admission_egress_sinks ad1346_admission_build_test_sink ad1346_admission_subprocess_plumbing
15: ad1346_admission_ticket_issue ad1346_admission_ticket_sinks ad1346_admission_ticket_offers ad1346_admission_tickets ad1346_identity_service
16: ad1270b_architecture_fitness ad1270b_seam_contracts ad1343_seam_registry ad1343_stop_seam_inventory layer_boundaries
17: ad1135_provider_setup ad1137_doctor ad1143_ablation_gating ad1154_approval_inbox ad1156_plan_mode_scope
18: ad1180_agentic_disposition ad1195_eventlog_pair_freeze ad1234_captain_card_contract ad1240_workspace_result_lifecycle ad1248_slice_b
19: ad1248_slice_c_one_shape ad1256_store_registry ad1265_backup_coverage ad1270e2g_crew_models ad1270f_shutdown_grace
20: ad1270a_startup_receipts ad1271_scaffolding_is_not_work ad1287_slot_qualification ad1288_s1_commission_chain ad1299_s1b_repair_evidence_store
21: ad1299_s2a_approval_chain ad1320_agentic_budget_awareness ad1326_procedure_challenger ad1328_s1_policy_evaluation ad1328_s2a_startup_and_doctor
22: ad1337_executor_seam ad1337_per_run ad1337_reflect_route ad1337_render_seam ad1337_secret_masking
23: ad1341_s1_promotion ad1341_s1_reset_and_erase ad1341_s2_inherited_label ad1341_s3_veto_store ad1341_s6_clean_slate
24: ad1341_s6_records_snapshot ad1355_birth_chamber_removed ad1374_s2b_session_trace ad1375_s1a_conclusions_and_census ad1378_s0_synth_tool
25: ad1378_s1_boundaries ad1378_s2_boundaries ad1378_s2_lesson_service ad1427_s2b3_episode_citations ad1428_s2_credit_census
26: ad1433_eventtype_declarations ad620_clearance_model ad680_public_runtime_api ad722_avatar_telemetry ad738g_kokoro_voice
27: ad738g_s3a_synthesizer_lipsync ad742a_vision_fast_tier ad747_conversation_config bf1030_process_timing_marker bf1073_challenge_tag_and_backlinks
28: bf791_bf792_bypass_egress bf810_811_consumers bf877_unapproved_design_is_refused bf908_crew_scope_token bf925_guard_names
29: bf927_boot_claims bf781_isolation_claims bf941_cold_start_detector bf949_notebook_reader_identity bf987_drain_prunes_finished_tasks
30: events phantom_api_precheck_kwargs bf926_config_readers codebase_index bf880_codebase_index_test_discovery
31: ad833_grounding_gate ad1270f_codebase_index_memo ad1270f_phantom_helper_memo ad1270f_impact_selector ad1270f_duration_scheduler
32: ci_shards ad1391_map_capture run_test_gate ad1391_selected_gate ad1391_selection_probe
33: api_system introspection_phase14d skill_agent bf1018_s3_seed_leaves_archived_episodes
```

Group 33: its first three files take about 31 seconds by the recorded file durations in `tests` (3.3, 0.0 and 27.4); the fourth has no recorded duration. **The fourth is the test of #1927 slice 3 and exists only on a base that holds that slice**, as the batch tree does. On a base without it, leave that one name out of the command and say so in the report.

Then `PY scripts/check_architecture_principles.py --check`.

**F2, on the C2 tree in the index:** `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py tests/test_bf1049_progress_entry_sections.py tests/test_codebase_index.py -q -n 0`.

**The census, from the test side.** Each row is one Grep over `tests/` (`test_*.py`), and where its files are run. "Main" is the count of v1 and v2, "batch" the count of v3 on the batch tree; a row with one number was counted on main only.

| Pattern | Files | Where |
|---|---|---|
| `ErasureManager`, `knowledge.erasure`, `knowledge/erasure`, `security/forget`, `_FORGET`, `exclusive_with_erasure`, `_one_erasure_at_a_time`, `erasure.py` | main 17, batch 18 (with this slice's new test) | F0 and groups 01 to 04, all |
| `routers[./]security`, `routers import security`, `ForgetRequest`, a glob of `routers` | 10 | groups 01, 02, 03, 04, 05, all |
| `KnowledgeStore`, `knowledge.store`, `knowledge/store`, `store_episode`, `load_episodes`, `_evict_episodes`, `WarmBootService`, `probos.warm_boot`, `commands_knowledge`, `cmd_rollback`, `rollback_artifact`, `/rollback` | main 35, batch 38 (with this slice's new test, the #1927 test, and the file-write census, whose new comment names the class) | F0 and groups 01, 03, 06 to 13 and 33, all |
| `rglob("*.py")` or `src_sources(` (tests that scan `src` or `tests` whole) | 98, of which 7 are helper modules and no tests | groups 01 to 05, 08, 10 and 13 to 29 |
| `evict_by_ids`, `EvictionDisposition` | main 21, batch 23 | 18 in F0 and groups 01 to 05, 11, 12 and 33. Left to the gate: `bf1129_s2...`, `bf1018_vessel_clock`, `bf1018_s2...`, `ad582_memory_probes`, `ad567d_dream_provenance`: they call the memory only, which this slice does not change |
| `knowledge_store`, anywhere in the file | main 47, batch 49 | 24 in F0 and F1 (the 22 of v2, this slice's new test and the #1927 test). Left to the gate: 25. In 23 of them the store is only ever `None`; `bf207_shutdown_episodic_integrity` and `self_mod` hold the words only in the name of a test |
| A real store is built: `KnowledgeStore(` as a whole word | main 9, batch 11 | F0 and F1, all: `ad1156_plan_mode_learning`, `ad541f_eviction_audit`, `bf1036_s2_skill_correction_reachable`, `bf656_boot_log_hygiene`, `bf960_knowledge_flush_race`, `knowledge_store`, `knowledge_store_git_recovery`, `persistent_identity`, `proactive`; on the batch tree also this slice's new test and `bf1018_s3_seed_leaves_archived_episodes` |
| A double stands for the store: `_knowledge_store =` with anything but `None`; `knowledge_store=` with a call or a name; `spec=KnowledgeStore`; `ks =`; `class _Fake...Knowledge...` and `class _Stub...Knowledge...` | main 12, batch 12 | F1, all: `ad585_tiered_knowledge`, `api_system`, `bf907_trust_identity`, `commands_knowledge`, `finalize`, `introspection_phase14d`, `issue1419_failed_start_rollback`, `memory_architecture`, `proactive`, `public_apis`, `semantic_knowledge`, `skill_agent`. Not doubles of this store: `issue1368_readiness` (the knowledge browser), `runtime_m365_wiring` and `identity_deterministic` (settings), `ontology_ops_comms_resources` (a list of sources) |
| A warm boot is built: `WarmBootService(` | main 2, batch 4 | `bf907_trust_identity` hands it a stub; `bf656_boot_log_hygiene`, this slice's new test and the #1927 test hand it a real store. F0 and F1, all |

**What the census claims.** On the batch tree F0 and F1 hold every test file that builds a `KnowledgeStore`, hands one or a double of one to `ErasureManager` or `WarmBootService`, runs a rollback, or posts to the forget route. The two rows of real stores and doubles name 22 different files (`proactive` is in both). To repeat it, search `tests/test_*.py` for `\bKnowledgeStore\(`, `WarmBootService\(`, `ErasureManager\(`, `rollback_artifact\(|cmd_rollback|"/rollback`, `security/forget|_FORGET`, and `knowledge_store|KnowledgeStore|_FakeKnowledge` for the doubles.

**What it does not claim.** Files that set the attribute to `None`, or only mention the store, are left to the gate. The last pattern above matches 59 files on the batch tree: 33 are in F0 or F1 and 26 are not (the 25 of the row above, and `issue1368_readiness`). None of the 26 holds the word `KnowledgeStore`. The orchestrator runs those 26 once before the gate; that result is its evidence and no criterion of this contract. A test that starts a whole runtime gets its store from `startup/cognitive_services.py:599` without naming it; such files were not searched for and are left to the gate as well.

**What could move, and why it should not:**

| Pin | Why it stays |
|---|---|
| File-write census: 75 `unlink` calls | **It moves**: Q-22 |
| The same census' file rows (`knowledge/erasure.py`, `knowledge/store.py`) | Both files are rows already; `os.listdir` and `is_file` are no writes |
| `test_ad1341_s3_erasure_cascade.py:296` (who builds `ErasureManager`), `test_ad1341_s4_exit_note_erasure.py:310` | The route stays the one builder; no citation reader is added |
| `test_ad1340_s1_erasure.py` R10 (files that name `EvictionDisposition.ERASE`) | None added |
| `test_ad1360_s2b_direct_producer_guard.py:30`, `test_bf938_episode_source_guard.py:39` | Both key on `load_episodes` and its `Episode(...)`. That function is not touched, and the new scan yields plain records, so there is no new `Episode(` in `src` |
| `test_bf905_erasure_live_scan.py:331` (order of the two scan errors), `test_bf939_shared_attachment_ownership.py:782` | The live error still comes first, then the archive's; the new one is third |
| `test_bf925_guard_names.py` | `_knowledge_store` is assigned in `runtime.py` |
| `srp-size` in `docs/development/architecture-baseline.yaml:768` | `KnowledgeStore` is recorded with both triggers; the count is not compared. `ErasureManager` has 15 methods and about 427 lines, is not recorded, and must stay at 15 and under 500: the new helpers are module functions |
| `docs/development/bf-mutation-corpus-v1.json:595` | Its text is one line of `cancel_pending_commit`, not touched |
| Every route test with a `MagicMock` runtime | D7's `isinstance` turns its `_knowledge_store` into none |

**Gate:** one canonical broad gate, run by the orchestrator after C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

1. On a runtime with an episodic memory (R12), after an erasure answers 200, no file in the knowledge store's `episodes` directory names an episode it erased, on each of the three paths, whether the episode was live, archived, both, or only a copy.
2. When the copy cannot be deleted, the answer is not 200, and that episode's live row, archive rows and attachments are as they were.
3. A cascade with one such episode still erases the others, and unlinks no attachment that the whole episode names.
4. When the delete of a copy failed, the same request, repeated, finds the episode and erases it. After a later failure an erasure by the episode's id finishes what is left (apart from R11); a repeated cascade does so only while a live row, an archive row or a copy still names the episode (R10).
5. No id from a request can delete a file other than `episodes/<that id>.json`.
6. After an erasure, `/rollback episode <id>` writes nothing, whatever the number of commits, also when the erasure happens while the rollback waits for Git.
7. `/rollback` of any other artifact, and of an episode copy that is there, works as before.
8. A copy that cannot be read is reported by name and never by content, and it does not keep a match from being erased.
9. The archive's and the exit notes' refusals still come before anything is deleted, and they cover copy-only matches too.
10. With no knowledge store, every path does what the base does.
11. The answer's numbers are those of the base for an episode that is live or archived.

**Round 3 is a delta round over text.** Round 2 confirmed the product code, R9, R11, R12 and the mechanism of R10. Properties to verify:

1. Q-1 to Q-22 equal those of v2; only the trackers and this file differ from the round 2 candidate.
2. Every sentence about the Git history, about `/rollback` and about repeating a request is true of the code: in the docstrings and comments of Q-3, Q-4, Q-6 and Q-18, in Q-K1 and Q-K2, and in sections 4, 8 and 10.
3. R9 to R12 describe what the code does, with the right reach, and each step named would settle its row.
4. The paragraph **What the census claims** in section 7 is true of the batch tree, and group 33 (four files) is green there.
5. Each Old text of the mutation table still occurs exactly once after C1.
6. The new text is ASCII and keeps the rules of the header's **Text** line.

**The consumer that must accept this change:** `WarmBootService.restore()` step 5 (`src/probos/warm_boot.py:217-225`): it must find no copy of an erased episode.

**Consumer trace:**

| Consumer | Before | After |
|---|---|---|
| `forget_episode` | copy stays | copy deleted first |
| `forget_agent_memory`, `forget_resource` | copy stays; copy-only episodes not seen | copies scanned and deleted |
| Warm boot, `seed()` | erased episode live again | no copy to load |
| Dream pass (Step 12) | archives the returned episode later | nothing returns. Archiving still leaves the copy (#1927 slice 3 decided that) |
| The archive and its restore route | the archive row goes, the copy does not | both go; a restore finds nothing, as today |
| Oracle, operational tier; tiered loader | read the copy | no copy. The tiered loader's own short-lived cache may still hold a snippet until it runs out (R4) |
| Console `/rollback episode` | could write the copy back | refused, with today's text "No previous version found" |
| Console `/rollback agent` and `/rollback qa`, given the absolute path of an erased copy | writes the copy back | unchanged: writes the copy back (R9) |
| Console `/knowledge history` | unchanged | shows the line `Erase an episode copy` |
| Capacity limit of the copies (`_evict_episodes`) | unchanged | unchanged; a copy it removed cannot be rolled back any more either |
| Probe cleanup (`memory_probes.py:83`) | no copies | no copies |

## 9. Implementation

### Q-1: `src/probos/knowledge/store.py` (base `:23`)

SEARCH:
```python
from pathlib import Path
from typing import Any, Awaitable, Callable, Literal, TypeVar
```
REPLACE:
```python
from pathlib import Path
from types import SimpleNamespace
from typing import Any, AsyncIterator, Awaitable, Callable, Literal, TypeVar
```

### Q-2: `src/probos/knowledge/store.py` (base `:103`)

SEARCH:
```python
class KnowledgeStore:
    """Git-backed persistent knowledge repository."""
```
REPLACE:
```python
def _episode_copy_names(episodes_dir: Path) -> list[str]:
    """AD-1340 S1b: the file names of the episode copies, sorted. No directory, no copies; another failure raises."""
    try:
        return sorted(name for name in os.listdir(episodes_dir) if name.endswith(".json"))
    except FileNotFoundError:
        return []


class KnowledgeStore:
    """Git-backed persistent knowledge repository."""
```

### Q-3: `src/probos/knowledge/store.py` (base `:216`)

SEARCH:
```python
    async def _evict_episodes(self) -> None:
        """Remove oldest episodes beyond max_episodes limit."""
```
REPLACE:
```python
    async def iter_episode_copies(self) -> AsyncIterator[SimpleNamespace]:
        """AD-1340 S1b (#1568): every episode copy, as a plain record of its JSON fields, for an erasure's scan.

        ``load_episodes`` is warm boot's best-effort read, with a limit. Here a copy that cannot be read is logged by
        file name and exception type (never its content), and after the last copy ``episode_copies_unreadable:<count>``
        is raised, so a scan never ends as complete over a copy it could not check. ``id`` is the file's name: it is
        what ``erase_episode`` deletes.
        """
        episodes_dir = self._repo_path / "episodes"
        unreadable = 0
        for name in _episode_copy_names(episodes_dir):
            try:
                fields = await self._read_json(episodes_dir / name)
                copy = SimpleNamespace(**{**fields, "id": Path(name).stem})
            except FileNotFoundError:
                continue  # it left the directory after the listing: no copy
            except Exception as exc:
                unreadable += 1
                log.warning(
                    "AD-1340: episode copy %s could not be read (%s); an erasure by agent or resource cannot match "
                    "it, an erasure by its episode id removes it",
                    name, type(exc).__name__,
                )
                continue
            yield copy
        if unreadable:
            raise RuntimeError(f"episode_copies_unreadable:{unreadable}")

    async def erase_episode(self, episode_id: str) -> bool:
        """AD-1340 S1b (#1568): delete the copy of one episode, for an AD-754 erasure; True when there was one.

        The copy is looked up in the directory's listing, so an id from a request never becomes a path: one with a
        separator, a character the file system refuses or another letter case names no copy here. A listing or a
        delete that fails raises, so the erasure that called this reports no success over a copy that the next warm
        boot would make live again. Earlier versions stay in this repository's Git history; a rollback asked for as
        ``episode`` writes none back (see ``rollback_artifact``).
        """
        episodes_dir = self._repo_path / "episodes"
        name = f"{episode_id}.json"
        if name not in _episode_copy_names(episodes_dir):
            return False
        (episodes_dir / name).unlink(missing_ok=True)
        await self._schedule_commit("Erase an episode copy")
        return True

    async def _evict_episodes(self) -> None:
        """Remove oldest episodes beyond max_episodes limit."""
```

### Q-4: `src/probos/knowledge/store.py` (base `:1507`)

SEARCH:
```python
        file_path.write_text(previous_content, encoding="utf-8")
```
REPLACE:
```python
        # AD-1340 S1b (#1568): an ``episode`` rollback writes back no copy that is not there now (erased or evicted).
        # The label given is checked, not where the path of another label leads (register R9 of the contract).
        # Nothing suspends between this check and the write, so an erasure during the Git reads above wins.
        if artifact_type == "episode" and not file_path.is_file():
            return False
        file_path.write_text(previous_content, encoding="utf-8")
```

### Q-5: `src/probos/knowledge/erasure.py` (base `:82`)

SEARCH:
```python
    ``enumeration_error`` is the first scan failure, the live scan's before the archive's (BF-905); the matches both
    scans found were erased all the same. The message carries counts only: no id and no content.
```
REPLACE:
```python
    ``enumeration_error`` is the first scan failure: the live scan's, then the archive's (BF-905), then the one over
    the knowledge store's copies (AD-1340 S1b). The matches the scans found were erased all the same. The message
    carries counts only: no id and no content.
```

### Q-6: `src/probos/knowledge/erasure.py` (base `:133`)

SEARCH:
```python
    async for episode in memory.iter_live_episodes():
        yield episode
```
REPLACE:
```python
    async for episode in memory.iter_live_episodes():
        yield episode


async def _episode_copies(store: Any | None) -> AsyncIterator[Any]:
    """AD-1340 S1b (#1568): every episode copy the knowledge store holds; no store, no copies.

    A copy can be the only record of an episode: the request pipeline also writes one when the live store refused the
    episode, and the next warm boot makes it live. So a cascade scans the copies beside the two stores. Without an
    episodic memory a cascade scans nothing, the copies included (register R12 of the contract).
    """
    if store is None:
        return
    async for copy in store.iter_episode_copies():
        yield copy


async def _erase_copy(store: Any | None, episode_id: str) -> bool:
    """AD-1340 S1b (#1568): delete the knowledge store's copy of one episode; True when there was one.

    Called before anything else of the episode goes. A failed delete raises and leaves the episode whole, so a
    repeated request still finds it. The other order would lose the live and archive rows a cascade matches on, and
    the copy left behind would be live after the next start. A module function, so ``ErasureManager`` stays within
    its 15-method SRP trigger.
    """
    return store is not None and await store.erase_episode(episode_id)
```

### Q-7: `src/probos/knowledge/erasure.py` (base `:310`)

SEARCH:
```python
        exit_note_citations: Mapping[str, tuple[str, ...]] | None = None,
```
REPLACE:
```python
        exit_note_citations: Mapping[str, tuple[str, ...]] | None = None,
        knowledge_store: Any | None = None,
```

### Q-8: `src/probos/knowledge/erasure.py` (base `:318`)

SEARCH:
```python
        self._archive_store = archive_store
```
REPLACE:
```python
        self._archive_store = archive_store
        # AD-1340 S1b: the knowledge store, whose episode copies an erasure deletes too; None has none
        self._knowledge_store = knowledge_store
```

### Q-9: `src/probos/knowledge/erasure.py` (base `:345`)

SEARCH:
```python
            _refuse_while_an_exit_note_cites(self._exit_note_citations, [episode_id])  # AD-1341 S4: before anything is erased
```
REPLACE:
```python
            _refuse_while_an_exit_note_cites(self._exit_note_citations, [episode_id])  # AD-1341 S4: before anything is erased
            copy_erased = await _erase_copy(self._knowledge_store, episode_id)  # AD-1340 S1b: first, so a failed delete stops this erasure
```

### Q-10: `src/probos/knowledge/erasure.py` (base `:352`)

SEARCH:
```python
            result = await self._erase_episode(episode_id, reason, unlink, kept)
```
REPLACE:
```python
            result = await self._erase_episode(episode_id, reason, unlink, kept, copy_erased)
```

### Q-11: `src/probos/knowledge/erasure.py` (base `:362`)

SEARCH:
```python
        self, episode_id: str, reason: str, unlink: set[str], kept: dict[str, list[str]],
    ) -> ErasureResult:
        """Unlink ``unlink``, erase the episode, then mark its audit rows; ``kept`` is reported (BF-939).
```
REPLACE:
```python
        self, episode_id: str, reason: str, unlink: set[str], kept: dict[str, list[str]], copy_erased: bool,
    ) -> ErasureResult:
        """Unlink ``unlink``, erase the episode, then mark its audit rows; ``kept`` is reported (BF-939).

        ``copy_erased`` says that the caller deleted the knowledge store's copy (AD-1340 S1b); an episode that only
        that copy held counts as erased.
```

### Q-12: `src/probos/knowledge/erasure.py` (base `:380`)

SEARCH:
```python
        if self._audit_log is not None:
            await self._audit_log.mark_deleted(episode_id)
```
REPLACE:
```python
        if copy_erased and not deleted_episodes:
            deleted_episodes = 1  # AD-1340 S1b: only the knowledge store still held it

        if self._audit_log is not None:
            await self._audit_log.mark_deleted(episode_id)
```

### Q-13: `src/probos/knowledge/erasure.py` (base `:454`)

SEARCH:
```python
        enumeration_error = live_error if live_error is not None else archive_error
```
REPLACE:
```python
        # AD-1340 S1b: a copy the knowledge store holds can be the only record of an episode, so it is scanned too
        copied, copy_error = await self._scan("knowledge-store", _episode_copies(self._knowledge_store), matches)
        enumeration_error = next((e for e in (live_error, archive_error, copy_error) if e is not None), None)
```

### Q-14: `src/probos/knowledge/erasure.py` (base `:463`)

SEARCH:
```python
        found = live + archived
```
REPLACE:
```python
        found = live + archived + copied
```

### Q-15: `src/probos/knowledge/erasure.py` (base `:519`)

SEARCH:
```python
                _refuse_while_an_exit_note_cites(self._exit_note_citations, [episode_id])
                attachment_ids = await self._attachment_ids_for_episode(episode_id)
```
REPLACE:
```python
                _refuse_while_an_exit_note_cites(self._exit_note_citations, [episode_id])
                copy_erased = await _erase_copy(self._knowledge_store, episode_id)  # AD-1340 S1b: before its erase begins
                attachment_ids = await self._attachment_ids_for_episode(episode_id)
```

### Q-16: `src/probos/knowledge/erasure.py` (base `:527`)

SEARCH:
```python
                result = await self._erase_episode(episode_id, "user_request", unlink, kept)
```
REPLACE:
```python
                result = await self._erase_episode(episode_id, "user_request", unlink, kept, copy_erased)
```

### Q-17: `src/probos/routers/security.py` (base `:30`)

SEARCH:
```python
from probos.knowledge.records_store import RecordsStore
```
REPLACE:
```python
from probos.knowledge.records_store import RecordsStore
from probos.knowledge.store import KnowledgeStore
```

### Q-18: `src/probos/routers/security.py` (base `:113`)

SEARCH:
```python
    A-4: overlapping erasure requests run one at a time, so a request can wait for one already running (a cascade
```
REPLACE:
```python
    AD-1340 S1b (#1568): the knowledge store's copy of each episode is deleted first. When that fails, that episode is
    left whole and the answer is a 500; ask again. Versions already in the knowledge store's Git history stay there.

    A-4: overlapping erasure requests run one at a time, so a request can wait for one already running (a cascade
```

### Q-19: `src/probos/routers/security.py` (base `:121`)

SEARCH:
```python
    manager = ErasureManager(
```
REPLACE:
```python
    copies = getattr(runtime, "_knowledge_store", None)  # AD-1340 S1b: as routers/system.py and the console read it
    manager = ErasureManager(
```

### Q-20: `src/probos/routers/security.py` (base `:125`)

SEARCH:
```python
        exit_note_citations=citations,  # AD-1341 S4 (D14): the pending notes' citations
```
REPLACE:
```python
        exit_note_citations=citations,  # AD-1341 S4 (D14): the pending notes' citations
        knowledge_store=copies if isinstance(copies, KnowledgeStore) else None,  # AD-1340 S1b: a real store, or none
```

### Q-21: `tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py` (new file)

```python
"""AD-1340 S1b (#1568): an erasure reaches the knowledge store's copy of an episode.

The request pipeline writes ``episodes/{id}.json`` into the knowledge store, and every start hands those copies to
``EpisodicMemory.seed()``. Before this slice an erasure left the copy, so the episode was live again after the next
start. Here a real memory with a real archive (the rig of ``test_ad1340_s1_eviction.py``), a real ``KnowledgeStore`` on
``tmp_path`` and the real app's ``POST /api/security/forget`` run together. Every test states its premise first. No
test sleeps, and none uses the default repository path.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import logging
import shutil
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from probos.api import create_app
from probos.config import KnowledgeConfig, SystemConfig
from probos.knowledge.store import KnowledgeStore
from probos.types import Episode, EpisodeStoreOutcome
from probos.warm_boot import WarmBootService
from tests.test_ad1340_s1_erasure import _Attachments
from tests.test_ad1340_s1_eviction import _archive_rows, _episode, _memory, _raw, _Rig
from tests.test_ad1340_s2a_lookup_route import _post, _runtime

requires_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not available")

_PATH = "/srv/pump.log"
_SHA = hashlib.sha256(b"ad1340 s1b: one photograph").hexdigest()
_FORMS = {
    "episode": {"episode_id": "ep-000"},
    "agent": {"agent_id": "agent-b"},
    "resource": {"resource_path": _PATH},
}
each_form = pytest.mark.parametrize("form", list(_FORMS))


def _subject(i: int = 0, *, attachment: bool = False) -> Episode:
    """An episode that all three forms match. ``_episode(1)`` and later ones, of agent-a, match none of them."""
    word = ("alpha", "bravo")[i]
    outcome: dict[str, Any] = {"intent": "report", "success": True}
    if attachment:
        outcome["attachment_refs"] = [_SHA]
    return dataclasses.replace(
        _episode(i), agent_ids=["agent-b"], outcomes=[outcome],
        user_input=f"{word} section filed the coolant readings under {_PATH}",
    )


async def _knowledge(root: Path, *, auto_commit: bool = False) -> KnowledgeStore:
    store = KnowledgeStore(KnowledgeConfig(
        enabled=True, repo_path=str(root / "knowledge"), auto_commit=auto_commit, commit_debounce_seconds=60.0,
    ))
    await store.initialize()
    return store


def _copies(store: KnowledgeStore) -> list[str]:
    return sorted(path.name for path in (store.repo_path / "episodes").iterdir())


async def _live(rig: _Rig, *episodes: Episode) -> None:
    for episode in episodes:
        assert await rig.em.store(episode) is EpisodeStoreOutcome.STORED


def _vessel(rig: _Rig, store: Any, attachments: Any = None) -> MagicMock:
    runtime = _runtime(rig.root, rig.em)
    runtime._knowledge_store = store
    runtime.attachment_store = attachments
    return runtime


@contextlib.asynccontextmanager
async def _client(runtime: MagicMock) -> AsyncIterator[httpx.AsyncClient]:
    """The real app; an unhandled app error is the 500 that a real caller receives."""
    transport = httpx.ASGITransport(app=create_app(runtime), raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def _forget(client: httpx.AsyncClient, body: dict[str, str]) -> httpx.Response:
    return await _post(client, "/api/security/forget", body)


async def _warm_boot(store: KnowledgeStore, rig: _Rig) -> None:
    await WarmBootService(
        knowledge_store=store,
        trust_network=SimpleNamespace(),
        hebbian_router=SimpleNamespace(),
        episodic_memory=rig.em,
        workflow_cache=None,
        config=SystemConfig(),
        register_designed_agent_fn=AsyncMock(),
        create_designed_pool_fn=AsyncMock(),
        add_skill_to_agents_fn=AsyncMock(),
        qa_reports={},
        pools={},
    ).restore()


def _deny_delete(patch: pytest.MonkeyPatch, name: str) -> None:
    """As Windows does while another process holds the file: a delete of this one name is refused."""
    real = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.name == name:
            raise PermissionError(13, "in use", str(self))
        real(self, missing_ok=missing_ok)

    patch.setattr(Path, "unlink", unlink)


# --- T1 to T3: every path, and every place the episode can be ------------------------------------------------------


@each_form
async def test_an_erased_episode_is_not_live_after_the_next_start(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    subject, control, copy_only = _subject(), _episode(1), _episode(2)
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, subject, control)
        for episode in (subject, control, copy_only):
            await store.store_episode(episode)
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])
        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert answer.json()["deleted_count"] == 1
        assert _raw(rig.em, ["ep-000"])["ids"] == []  # premise: the live row is gone

    async with _memory(tmp_path, "archive") as rig:  # the next start
        await _warm_boot(await _knowledge(tmp_path), rig)

        # ep-002 was never live before, so its presence shows that warm boot did seed
        assert sorted(_raw(rig.em, ["ep-000", "ep-001", "ep-002"])["ids"]) == ["ep-001", "ep-002"]


@each_form
async def test_an_erasure_reaches_the_copy_of_an_archived_episode(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        await store.store_episode(_subject())
        await store.store_episode(_episode(1))
        assert await rig.em.evict_by_ids(["ep-000"], reason="activation_decay") == 1
        assert _raw(rig.em, ["ep-000"])["ids"] == []  # premise: only in the archive ...
        assert [row["episode_id"] for row in _archive_rows(rig.root)] == ["ep-000"]
        assert _copies(store) == ["ep-000.json", "ep-001.json"]  # ... and in the knowledge store

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert _archive_rows(rig.root) == []
        assert _copies(store) == ["ep-001.json"]


@each_form
async def test_an_episode_that_only_the_knowledge_store_holds_is_erased(tmp_path: Path, form: str) -> None:
    store = await _knowledge(tmp_path)
    async with _memory(tmp_path, "archive") as rig:
        await store.store_episode(_subject())  # as the pipeline does when the live store refused the episode
        await store.store_episode(_episode(1))
        assert _raw(rig.em, ["ep-000"])["ids"] == [] and _archive_rows(rig.root) == []  # premise: nowhere else

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS[form])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert answer.json()["deleted_count"] == 1
        assert _copies(store) == ["ep-001.json"]


# --- T4, T5: a copy that cannot be deleted --------------------------------------------------------------------------


async def test_a_copy_that_cannot_be_deleted_leaves_the_episode_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    store, attachments = await _knowledge(tmp_path), _Attachments()
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject(attachment=True))
        await store.store_episode(_subject(attachment=True))
        async with _client(_vessel(rig, store, attachments)) as client:
            with monkeypatch.context() as patch:
                _deny_delete(patch, "ep-000.json")
                refused = await _forget(client, _FORMS["episode"])

            assert refused.status_code == 500
            assert _raw(rig.em, ["ep-000"])["ids"] == ["ep-000"]
            assert _copies(store) == ["ep-000.json"]
            assert attachments.unlinked == []

            answer = await _forget(client, _FORMS["episode"])

        assert answer.status_code == 200, answer.text
        assert _raw(rig.em, ["ep-000"])["ids"] == []
        assert _copies(store) == []
        assert attachments.unlinked == [_SHA]


@pytest.mark.parametrize("whole", ["ep-000", "ep-001"], ids=["first", "second"])
async def test_a_cascade_erases_the_rest_and_keeps_what_the_whole_episode_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, whole: str,
) -> None:
    """Both episodes match and name one attachment. Whichever stays whole still holds it, in either order."""
    store, attachments = await _knowledge(tmp_path), _Attachments()
    both = [_subject(0, attachment=True), _subject(1, attachment=True)]
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, *both)
        for episode in both:
            await store.store_episode(episode)
        async with _client(_vessel(rig, store, attachments)) as client:
            with monkeypatch.context() as patch:
                _deny_delete(patch, f"{whole}.json")
                partial = await _forget(client, _FORMS["agent"])

            assert partial.status_code == 500
            assert _raw(rig.em, ["ep-000", "ep-001"])["ids"] == [whole]
            assert _copies(store) == [f"{whole}.json"]
            assert attachments.unlinked == []

            answer = await _forget(client, _FORMS["agent"])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == [whole]
        assert _copies(store) == []
        assert attachments.unlinked == [_SHA]


# --- T6, T7: ids that name no copy, and a copy that cannot be read --------------------------------------------------


@pytest.mark.parametrize(
    "episode_id", ["../agents/scout", "what?", "EP-000"], ids=["separator", "refused-character", "letter-case"],
)
async def test_an_id_that_names_no_copy_deletes_nothing(tmp_path: Path, episode_id: str) -> None:
    store = await _knowledge(tmp_path)
    agent_file = store.repo_path / "agents" / "scout.json"
    agent_file.write_text("{}", encoding="utf-8")
    async with _memory(tmp_path, "archive") as rig:
        await store.store_episode(_subject())

        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, {"episode_id": episode_id})

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == []
        assert agent_file.is_file()
        assert _copies(store) == ["ep-000.json"]


async def test_a_copy_that_cannot_be_read_is_reported_after_the_matches_are_erased(
    tmp_path: Path, caplog: pytest.LogCaptureFixture,
) -> None:
    store = await _knowledge(tmp_path)
    (store.repo_path / "episodes" / "broken.json").write_text('{"user_input": "private words', encoding="utf-8")
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        await store.store_episode(_subject())
        async with _client(_vessel(rig, store)) as client:
            with caplog.at_level(logging.WARNING):
                incomplete = await _forget(client, _FORMS["agent"])

            assert incomplete.status_code == 500
            assert _raw(rig.em, ["ep-000"])["ids"] == []
            assert _copies(store) == ["broken.json"]
            named = [r.getMessage() for r in caplog.records if r.name == "probos.knowledge.store"]
            assert len(named) == 1 and "episode copy broken.json could not be read" in named[0]
            assert "private words" not in caplog.text

            by_id = await _forget(client, {"episode_id": "broken"})
            assert by_id.status_code == 200, by_id.text
            assert _copies(store) == []

            again = await _forget(client, _FORMS["agent"])
            assert again.status_code == 200, again.text


# --- T8 to T11: the Git history -------------------------------------------------------------------------------------


async def _commit_versions(store: KnowledgeStore, count: int) -> None:
    for version in range(count):
        await store.store_episode(dataclasses.replace(_subject(), reflection=f"version {version}"))
        await store.flush()


@requires_git
@pytest.mark.parametrize("versions", [1, 2], ids=["one-version", "two-versions"])
async def test_a_rollback_never_writes_an_erased_copy_back(tmp_path: Path, versions: int) -> None:
    """The commit of the delete is itself one of the file's commits, so one earlier version is enough to go back to."""
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, versions)
    async with _memory(tmp_path, "archive") as rig:
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS["episode"])
        assert answer.status_code == 200, answer.text
        assert _copies(store) == []
        await store.flush()
        assert len(await store.artifact_history("episode", "ep-000")) == versions + 1  # premise: there is a way back

        assert await store.rollback_artifact("episode", "ep-000") is False

        assert _copies(store) == []


@requires_git
async def test_a_rollback_of_a_copy_that_is_there_still_works(tmp_path: Path) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 2)
    path = store.repo_path / "episodes" / "ep-000.json"
    assert json.loads(path.read_text(encoding="utf-8"))["reflection"] == "version 1"  # premise

    assert await store.rollback_artifact("episode", "ep-000") is True

    assert json.loads(path.read_text(encoding="utf-8"))["reflection"] == "version 0"


@requires_git
async def test_an_erasure_during_a_rollback_wins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 2)
    real, shown = store._git_run, []  # test-only private access: the rollback's Git reads

    async def git_run(*args: str) -> Any:
        answer = await real(*args)
        if args[0] == "show":
            shown.append(answer.returncode)
            (store.repo_path / "episodes" / "ep-000.json").unlink()  # the copy goes while the rollback waits for Git
        return answer

    monkeypatch.setattr(store, "_git_run", git_run)

    assert await store.rollback_artifact("episode", "ep-000") is False

    assert shown == [0]  # premise: the rollback had an earlier version in hand
    assert _copies(store) == []


@requires_git
async def test_the_delete_is_committed_without_the_episodes_id(tmp_path: Path) -> None:
    store = await _knowledge(tmp_path, auto_commit=True)
    await _commit_versions(store, 1)
    assert "episodes/ep-000.json" in (await store._git_run("ls-files")).stdout  # premise: tracked
    async with _memory(tmp_path, "archive") as rig:
        async with _client(_vessel(rig, store)) as client:
            answer = await _forget(client, _FORMS["episode"])
        assert answer.status_code == 200, answer.text

        await store.flush()

        assert [commit["message"] for commit in await store.recent_commits(1)] == ["Erase an episode copy"]
        assert "episodes/ep-000.json" not in (await store._git_run("ls-files")).stdout


# --- T12: no real store ---------------------------------------------------------------------------------------------


async def test_a_runtime_without_a_real_store_erases_as_before(tmp_path: Path) -> None:
    async with _memory(tmp_path, "archive") as rig:
        await _live(rig, _subject())
        async with _client(_vessel(rig, MagicMock())) as client:
            answer = await _forget(client, _FORMS["episode"])

        assert answer.status_code == 200, answer.text
        assert answer.json()["deleted_episode_ids"] == ["ep-000"]
        assert _raw(rig.em, ["ep-000"])["ids"] == []
```

### Q-22: `tests/test_ad1346_admission_file_write_census.py` (base `:184`)

SEARCH:
```python
        "unlink": 75,
```
REPLACE:
```python
        # AD-1340 S1b (#1568) (knowledge/store.py): unlink +1 (KnowledgeStore.erase_episode deletes an erased episode's copy).
        "unlink": 76,
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**#1568 (YYYY-MM-DD), AD-1340 slice S1b -- an erasure also deletes the knowledge store's copy of an episode.**
- **Cause.** The knowledge store keeps its own copy of every episode of the request pipeline, and each start loads up to 1,000 of them into live memory. `POST /api/security/forget` erased the live row, the index rows and the archive rows and did not know that copy, so an erased episode was live again after the next start. `/rollback episode` could also write a copy back from the store's Git history.
- **Change.** All three forms of the erasure (episode, agent, resource) delete the copy first. If that fails, the episode is left whole and the answer is a 500, so the request can be repeated. The agent and resource forms also look through the copies themselves, because a copy can be the only record: the pipeline writes one even when live memory refused the episode. A copy that cannot be read is named in one warning and the answer is a 500 after the matches are erased; an erasure by its id removes it. `/rollback episode` no longer writes a copy that is not there. Restart; no UI change, no new setting. Tests: `tests/test_ad1340_s1b_erasure_reaches_the_knowledge_store.py`. Contract `prompts/ad-1340-s1b-an-erasure-reaches-the-knowledge-stores-copy-of-an-episode.md`.
- **Not in this slice.** The knowledge store's Git history keeps the text of erased copies that were committed. Removing it is destructive and is the Captain's decision. Until then `/rollback agent` or `/rollback qa`, given the absolute path of an erased copy, can still write it back. Copies left by erasures made before this build are not looked for; an erasure by episode id removes one. If an erasure by agent or resource fails after the records and the copy are gone (index rows left, or only unmarked audit rows), the same request finds nothing the second time; an erasure by the episode's id finishes it. The known limits are R1 to R12 of the contract.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### #1568 -- AD-1340 slice S1b: an erasure deletes the knowledge store's copy before anything else (YYYY-MM-DD, #1568)
- **The rule.** An erasure should answer with success only when no store that a start reads from still holds the episode. The knowledge store's `episodes/{id}.json` is such a store. A new place that keeps episodes and feeds live memory has to be added to the erasure in the same change. Where the code still falls short of the rule is listed as R1 to R12 in the contract.
- **The copy goes first.** When its delete fails, the episode is left whole, with its attachments, and a repeated request finds it. This is no promise for a later failure: once the records and the copy are gone, a repeated erasure by agent or resource finds nothing, and an erasure by the episode's id finishes what is left (index rows, unmarked audit rows). In the other order a cascade could not find it again: the rows it matches on would be gone, and the copy would be live after the next start.
- **The copies are scanned too.** The request pipeline writes a copy whether or not live memory took the episode, so a copy can be the only record. A copy that cannot be read makes the erasure report a failure, after the matches are erased.
- **An id is looked up, never turned into a path.** It comes from a request. The directory's listing decides whether there is a copy.
- **`/rollback episode` never writes a copy that is not there.** The commit that records the delete is itself one of the file's commits, so one earlier version was enough to bring it back. The missing file is the record of the erasure; no list of erased ids is kept. The check is on the label given: `/rollback agent` or `/rollback qa` with the absolute path of the copy still writes it back (R9 of the contract).
- **Rejected.** A list of erased ids, which is a new record of what the Captain asked to forget; filtering at the start, which leaves the text on disk and in the Oracle's answers; no longer writing the copies, which changes what a lost live store can be filled from. The text in the Git history is the Captain's decision.

```

## 10. PR paragraph

> **An erasure reaches the knowledge store's copy of an episode (Refs #1568, AD-1340 S1b).** The knowledge store keeps `episodes/{id}.json` for every episode of the request pipeline, and each start loads those copies into live memory. `POST /api/security/forget` did not know them, so an erased episode was live again after the next start. All three forms now delete the copy first: when that fails, the episode is left whole and the answer is a 500. The agent and resource forms also scan the copies, because the pipeline writes one even when live memory refused the episode, so a copy can be the only record. The file is found by the directory's listing, so an id from the request never becomes a path. `/rollback episode` no longer writes a copy that is not there; before, one earlier version was enough. With no knowledge store the route behaves as before. One census number moves (`unlink` calls in `src`: 75 to 76). **The knowledge store's Git history still holds the text of erased copies that were committed; removing it is destructive and is left to the Captain.** Until then the console can still write an erased copy back when `/rollback agent` or `/rollback qa` is given that copy's absolute path (R9). A failed delete of a copy can be repeated with the same request; after a failure later than that, an erasure by agent or resource may find nothing the second time while index rows or unmarked audit rows are left, and an erasure by the episode's id finishes it (R10). The known limits R1 to R12 are in the contract.

## 11. What this does not change

- `cognitive/episodic.py`, `seed()`, `warm_boot.py`, the archive and its restore route.
- When the pipeline writes a copy, what is in it, and its limit of 1,000.
- What a dream pass leaves behind: an archived episode keeps its copy (#1927 slice 3).
- `load_episodes()` and who reads through it.
- `/rollback` for trust, routing, agents, skills, workflows and QA; `artifact_history()` for all kinds.
- The refusals for Ship's Archive entries and exit notes, the attachment rules, the erasure lock, the audit rows.
- The erasure's answer for an episode that is live or archived: same fields, same numbers.
- The Git history.

**Known limits (register):**

| # | Limit | Reach | The step that would settle it |
|---|---|---|---|
| R1 | The Git history keeps committed copies | Ordinary for anyone who can read the disk; inside ProbOS only through R9 | The Captain's decision, section 4 |
| R2 | A copy that the pipeline writes just after an erasure of that same episode stays, and is live after the next start. The window is the write of one small file. | An erasure within milliseconds of the request's end | Hold the erasure lock around the pipeline's two writes. Not taken: every request would then wait for a running cascade |
| R3 | With the knowledge store switched off, or not started because its directory could not be made, the route has no store and its copies are not checked. A later start with the store on would load them. | The Captain's own setting, or a boot that logged that failure | Refuse the erasure while the setting is on and the store is missing |
| R4 | The tiered loader caches snippets for a short configured time and may show erased text until then | Minutes, in the running process only | Empty that cache after an erasure |
| R5 | A copy that is being written while a cascade reads it counts as one that cannot be read: a 500 after the matches are erased | Milliseconds | Ask again |
| R6 | A backup taken before the erasure brings every copy back when it is restored | As for every store | The list of erased ids (rejected design 1) |
| R7 | `/rollback` of an erased copy answers "No previous version found" | Text only | A text of its own |
| R8 | A copy whose JSON names another id than its file is erased by the file's name only | Only a file written by hand | None planned |
| R9 | `rollback_artifact` checks for the missing copy by the label given. `/rollback agent` or `/rollback qa` with the absolute path of an erased copy (without `.json`) writes it back, and the next start makes the episode live. An erasure by its id removes it again | P2, injected only: an absolute path as the identifier. Not a regression. Probe `erased_copy_destination.py` | Check the destination whatever the label (`rel_path` under `episodes/`), or refuse an identifier that leaves its kind's directory |
| R10 | When an erasure by agent or resource fails after the live row, the archive rows and the copy are gone, the same request finds nothing the second time and answers 200 with `deleted_count` 0. What is left depends on the step that failed. **A failed index cleanup:** the index rows, and the audit rows that name the episode are not marked, because that step is never reached. **A failed audit marking:** no index row, only those unmarked audit rows. In both cases the ERROR line of the first request names the episode's id, and an erasure by that id finishes the work | P2, injected only: one failed delete in the text index (index rows and unmarked audit rows stay), or one failed update of the audit log (unmarked audit rows stay). Not a regression, the base does the same. Probe `cascade_retry.py` for the first; round 2 ran both through the real route | Keep the ids whose erasure failed late, and take them up again in the next request |
| R11 | An erasure by episode id reads the attachment ids from the live and archive records only. An attachment that only the copy names is kept, and nothing names it any more. The two cascades unlink it, because their scan recorded it | P2, injected only: no producer writes an attachment into a copy. Not a regression. Probe `os_delete_refusal.py`, the copy-only state | Read the copy's attachment ids before its delete and add them to the decision; the delete stays the first change |
| R12 | On a runtime without an episodic memory an erasure by agent or resource scans nothing: it answers 200 with `deleted_count` 0 and leaves the copy, which a later start with a memory loads. An erasure by episode id deletes the copy there too | P2, other wiring only: `__main__.py:675-702` always supplies a memory. Not a regression. Probe `absent_memory.py` | Without a memory, skip only the live and archive scans and still scan the knowledge store |

R9 to R12 are findings 1 to 4 of review round 1 (2026-12-25; probes in `G:\tmp\review-s1b-r1b`). The orchestrator records them on #1568.

## 12. Tracking

| Tracker | Change |
|---|---|
| `PROGRESS.md` | Q-K1 |
| `DECISIONS.md` | Q-K2 |
| `docs/development/roadmap.md` | none: AD-1340 is an existing number |
| AD ledger | regenerated in C2 by `PY scripts/gen_ad_ledger.py` |
| #1568 | stays; the orchestrator records the merge, the register above, live check 1's count and the Captain's question of section 4 |

Both tracker blocks add their entry at the top. The candidates in flight add theirs at the same place, so whichever merges second takes main in first and keeps both entries.

## 13. Acceptance criteria

1. Red-before: the new file 17 failed and 5 passed; the census test 1 failed.
2. After C1 the new file passes with 22 nodes, and the census test passes whole.
3. Every mutant's red count equals its cell; the two controls are green.
4. F0, F1 (all 33 groups; the last file of group 33 only where the base holds #1927 slice 3) and F2 are green, and no existing test other than the one place of Q-22 was edited.
5. `PY scripts/check_architecture_principles.py --check` reports nothing new; `ErasureManager` still has 15 methods.
6. The broad gate is green on the final tree, with a receipt.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
8. The PR and the #1568 comment say that the Git history keeps the text, and name R9 and R10.

**Counts for the build script:** 24 blocks (Q-1 to Q-22, Q-K1, Q-K2): 23 SEARCH/REPLACE and 1 new file. By file: `store.py` 4, `erasure.py` 12, `security.py` 4, the new test 1, the census test 1, trackers 2. Paths per commit: C0 1, C1 5, C2 2 (plus generated ledger files when they change). New test functions 12, nodes 22. Existing tests edited 1. Mutants 14, controls 2. Red-before 17 of 22, and 1 in the census test. F0 groups 1 (8 files); F1 groups 33 (164 files; 163 on a base without #1927 slice 3). No two blocks overlap; any order gives the same file.

## 14. Verified Against Codebase (2026-12-24)

Read on main `8a095fd0` at `G:\tmp\read-main-3c85`:

```text
src/probos/knowledge/erasure.py
  303 __init__   320 forget_episode   345 the exit-note refusal   352 and 527 the two calls of _erase_episode
  361 _erase_episode   380 the audit step   426 _matching_ids   454 enumeration_error   463 found = live + archived
  484 _forget_all   515 began = False   518-520 the per-member checks and the attachment read   526 began = True
  15 methods in ErasureManager, class body from 302 to 728
src/probos/knowledge/store.py
  156 store_episode   168 the path of a copy   176 load_episodes (limit; a bad file is logged and skipped)
  216 _evict_episodes   252 the one unlink of a copy   1072 _schedule_commit   1458 rollback_artifact
  1486 "len(commits) < 2"   1507 the write   1554 _artifact_path   1636 _read_json
src/probos/routers/security.py
  96 the route   119-127 the archive, the citations and the manager
src/probos/runtime.py
  6421 await self.episodic_memory.store(episode)   (its answer is not used)
  6426 await self._knowledge_store.store_episode(episode)
src/probos/warm_boot.py
  220 load_episodes(limit=...)   222 seed(episodes)
src/probos/cognitive/episodic.py
  1908 seed   2086 2152 2165 2172 2198 2209 2214 the seven answers that are not STORED   3015 _erase_ids
src/probos/dream_adapter.py
  372 the pipeline's outcomes hold intent, success and status: a copy names no attachment
src/probos/config_models/knowledge.py
  285 enabled True   287 auto_commit True   289 max_episodes 1000
src/probos/experience/commands/commands_knowledge.py
  53 rollback_artifact(artifact_type, identifier)
scripts/check_architecture_principles.py
  187 SRP_MAX_BODY_LINES = 500   188 SRP_MAX_DIRECT_METHODS = 15
tests/test_ad1346_admission_file_write_census.py
  184 "unlink": 75   (the same line in all three trees)
```

**The three trees.** A Grep of each anchor line in `G:\tmp\gatewt-cb1d` and `G:\tmp\bld-loop3` gave the same hits at the same line numbers as on main, for `erasure.py`, `store.py`, `security.py`, the census line and the two tracker heads. Neither candidate changes the three product files.

**Executed while drafting:** read-only only: `gh issue view 1568 --comments`, one `git log` of main, `scripts/ad_ceiling.py` (ceiling AD-1435 from the commit subjects; no number is allocated here), Read, Grep and Glob over the three trees and the #1927 slice 3 contract, one web search. No pytest, no import of the package. Every count above is from reading.

**v2 (2026-12-25), read on main `3f860171c` at `G:\tmp\read-main-3f86`:**

```text
git diff --stat 8a095fd0 3f860171c over src/probos/knowledge, routers/security.py, warm_boot.py, cognitive/episodic.py
  and the census test: only cognitive/episodic.py differs, so the line numbers above hold for the rest
src/probos/knowledge/store.py
  1463 the path comes from the label and the identifier   1474 rel_path   1492 show   1507 the write
  1554-1571 _artifact_path: agent and qa put the identifier into a path, as episode does; skill checks the name;
  trust, routing and workflow ignore the identifier. An absolute identifier replaces everything before it (pathlib)
src/probos/knowledge/erasure.py
  346 the attachment read   444-445 no memory, no scan   589-590 no memory, no attachment ids
src/probos/cognitive/episodic.py (new line numbers)
  1984 seed   3017 _cleanup_sidecars   3054 the index failure is raised   3131 _erase_ids, which sweeps every
  requested id whether or not a row is left: this is why an erasure by id finishes the work of R10
src/probos/security/audit_log.py
  96 mark_deleted, which can raise
tests/test_ad1346_admission_file_write_census.py
  184 "unlink": 75
```

`PROGRESS.md:1` and `DECISIONS.md:11` still hold the SEARCH texts of Q-K1 and Q-K2 on that main.

**v3 (2026-12-25), read on the batch tree `G:\tmp\bld-s1b-v2`** (its line numbers, after C1):

```text
src/probos/knowledge/erasure.py
  406-410 evict_by_ids, which raises when the index cleanup failed   415-416 mark_deleted, reached only after it
  564 began = True   566-575 the ERROR line with the episode's id
src/probos/cognitive/episodic.py
  3075 the index failure is raised   3229 the strict index cleanup inside _erase_ids
src/probos/startup/cognitive_services.py
  599 the one KnowledgeStore( in src
tests/test_bf1018_s3_seed_leaves_archived_episodes.py
  186-199 _warm_boot takes a store   206 a real KnowledgeStore   221 restore()
tests/test_bf656_boot_log_hygiene.py
  116 a real KnowledgeStore   119-120 handed to WarmBootService   (F1 group 07 since v1)
```

## 15. Absence Verified (2026-12-24, extended 2026-12-25)

```text
CLAIM (v1): nothing in ProbOS reads an erased copy's text from Git after this slice
HOLDS: no. v1 drew it from the search for _git_run below, which shows who reads Git, not which labels can reach
       an episode's file. rollback_artifact does, under the labels agent and qa (R9)

CLAIM (v2): rollback_artifact is the only reader of a file's text from Git, and the console its only caller
RUN:   Grep  _git_run\(|\.repo_path|rollback_artifact|"show"|'show'   over src/probos/*.py
FOUND: "show" at store.py:1492 only; rollback_artifact at store.py:1458 and commands_knowledge.py:53, and in one
       comment and one docstring of store.py
HOLDS: yes, for these names

CLAIM (v3, replaces v2's, which was false on the batch tree): no test file outside F0 and F1 builds a
       KnowledgeStore, hands one or a double to ErasureManager or WarmBootService, runs a rollback, or posts to the
       forget route
RUN:   Grep over tests/test_*.py of the batch tree, with the six patterns listed in section 7
FOUND: KnowledgeStore( 11 files; WarmBootService( 4; the last pattern 59, of which 26 are outside. Every line of the
       26 was read: None in 23, a test's name in two, the knowledge browser in one, KnowledgeStore in none
HOLDS: yes, for these patterns. A MagicMock runtime also makes such an attribute by itself; D7 turns it into none.
       ad1198_peer_reset_gate posts the word "forget" to another route

CLAIM: erasure.py does not know the knowledge store
RUN:   read whole (729 lines)
FOUND: no store_episode, KnowledgeStore, knowledge_store or episodes/ path; the one "store_episode(" is a comment
HOLDS: yes

CLAIM: the pipeline is the only writer of a copy
RUN:   Grep  store_episode|load_episodes|delete_episode|rollback_artifact|"episodes"|episodes/   over src/probos/*.py
FOUND: writes: runtime.py:6426. The other store_episode names are episodic doubles and own helpers
       (crew_synth, device_service, image_gen_dispatch, rebuild_episodic, __main__), none of the knowledge store.
       reads: warm_boot.py:220, oracle_service.py:1274, tiered_knowledge.py:156 and :212
HOLDS: yes

CLAIM: only the forget route builds an ErasureManager
RUN:   Grep  ErasureManager|forget_episode|forget_resource|forget_agent_memory|EvictionDisposition\.ERASE   over src/probos
FOUND: routers/security.py:121; ERASE also in memory_probes.py:83
HOLDS: yes, and test_ad1341_s3_erasure_cascade.py:296 pins it

CLAIM: nothing but rollback_artifact brings a file of the knowledge store back from Git
RUN:   Grep  _git_run\(   over knowledge/store.py
FOUND: --version, init, config, add, read-tree HEAD (index only), commit, update-ref, reflog, cat-file, fsck,
       log, show (the rollback), rev-list. No checkout, restore, reset, stash or merge
HOLDS: yes, for this file. Other code that runs Git on that directory was not searched for

CLAIM: "AD-1340 S1b" is an unused label
RUN:   Grep  AD-1340 S1b|1340-s1b|1340 S6   over *.md, *.py, *.yaml, *.json of main
FOUND: nothing
HOLDS: yes

CLAIM: the new names are unused
RUN:   Grep  erase_episode|iter_mirrored|erase_mirror|episode_mirror   over *.py of main
FOUND: _erase_episode only (erasure.py, and one docstring in test_bf868_erasure_declared_fields.py)
HOLDS: yes for erase_episode
RUN:   Grep  iter_episode_copies|_episode_copies|_erase_copy|_episode_copy_names   over src/probos of main
FOUND: nothing
HOLDS: yes in src; tests/ was not searched for these four
```

**Not verified:**
- Anything by execution: no node, mutant count, focused group or `check_architecture_principles.py` run.
- The live numbers of section 1 (from the issue), whether the Captain has ever erased an episode, and live check 1's count.
- That ChromaDB lists `ep-000` before `ep-001` (M12's node name; its count does not depend on it).
- That `git log --follow` lists the delete and the add of T8's file as two commits; it follows from Git's documented behaviour and T8 asserts it as a premise.
- The time a scan of 1,000 copies takes. It is 1,000 small reads through the executor, once for each cascade and for a single erasure whose episode names an attachment.
- The import of `probos.knowledge.store` in `routers/security.py` was not executed; `runtime.py` imports the same module, and `test_layer_boundaries.py` lets routers import `knowledge`.
- No hash command was allowed.
- v2: findings 1 to 4 were confirmed by reading the code and the reviewer's scripts; nothing was run. That the three files of group 33 pass on the C1 tree was not run either.
- v2: whether an identifier with `..` can do what R9 describes. By reading, `git show` refuses such a path; the review's report names the absolute form only.
- v3: nothing was run. What stays after each failure of R10 follows from the code; the reviewer's run of both is taken from its report. The two rows of section 7 with one number were not counted again on the batch tree. That group 33 passes with its fourth file was not run.

## 16. Prior Art and Blind Spots

**Internal.** AD-1340's third decision is "erasure still deletes, everywhere"; BF-868 set that leaving a copy is the worse failure of the two; BF-905 set the pattern of this slice's scan (erase what was found, then raise); BF-939 set the "whole" member that still holds its attachments; #1927 slice 3 names this gap in its table. `docs/research/` was searched for erasure and forgetting: the hits are about memory decay and governed memory, not about copies that outlive a deletion.

**External** (one search; practitioner guides, not standards):
- Deletion has to reach replicas, indexes, queues and backups, and replay must not make the subject live again ([oneuptime](https://oneuptime.com/blog/post/2026-09-21-propagate-deletion-replicas-indexes-queues-backups/view)). **Adopted** as the rule in Q-K2.
- A list of deleted ids, applied again after every restore ([DEV Community](https://dev.to/authagonal/your-backup-quietly-resurrects-the-users-you-deleted-g8n)). **Not taken**: it is the answer to R2, R3 and R6, whose reach does not call for it. Kept in the register.
- Encrypt per subject and destroy the key, for stores that cannot be edited ([DEV Community](https://dev.to/norbertrosenwinkel/you-cant-delete-an-event-gdpr-says-you-must-crypto-shredding-is-the-truce-26ak)). **Not taken**: a key store for one local directory is heavier than no longer committing it (section 4, option 1).

`docs/research/reference-projects.md` was not examined: this is a repair of ProbOS's own stores.

**Blind spots found beyond the request:** copies that are the only record (P2, now in scope); the delete's own commit as the second version for a rollback (P4, now in scope); an id from the request that would become a path (D6, now in scope); the `unlink` census (P7, now in scope); leftovers of earlier erasures (live check 1); a store that is switched off (R3) and a restored backup (R6), both recorded only. **Missed by v1 and found by the review:** a rollback under another label (R9), a cascade that cannot find its own leftovers (R10), an attachment that only a copy names (R11), a runtime without a memory (R12).
