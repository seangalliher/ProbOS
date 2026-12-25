# BF-1023 (#1956), slice 2 (the server half): a call greeting the Captain spoke over is not saved

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24, v2 after review round 1, v3 after review round 2
**Status:** Draft v3, for review round 3. Second of the two slices of the batch "ambient vision and the late call greeting" (the first is `prompts/bf-1026-s1-a-grant-or-revoke-of-ambient-vision-takes-effect-live.md`, #1960).
**Base:** the merged head of the first slice, `64f12d266b474a753459e8062c12cf2b6c4c789c` (its tip `f690f7d7c` plus two merges of main; those merges change no file this slice names except the two trackers). Every SEARCH block matches exactly once there. Blocks anchor on text; the line numbers are that tip's and a reading aid only.
**Number:** BF-1023 is the number of #1956. This is a parent-backed slice of that issue. The UI half merged as #2198; this is the half that issue leaves to the main lane. No new number is allocated and no new issue is made.
**Kind:** one slice, three commits (C0 contract, C1 change and tests, C2 trackers).
**Dependencies:** the first contract's three commits. Build this slice SECOND, on the base above.
**Size:** two product files (about 45 added lines in the route, 16 in the thread store), one new test file (10 functions, 18 nodes), two trackers.
**Text:** all new text is ASCII. No added prose line of the product, the tests, the trackers, the commits or the PR may hold the stems `fix`, `clos` or `resolv`, or a status word of `_STATUS_PATTERNS` in `scripts/gen_ad_ledger.py`. Write "call greeting". (Q-5 calls the existing helper `_closing_connection`; that is code, not prose, and `tests/test_bf1085_thread_store_handles.py:145` requires it.)

**The Captain's standing rules (2026-12-22):**
1. Never pipe long inline Python through PowerShell. Save a `.py` file and run it.
2. A command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block. It is not reworded or retried in another form. Defender settings and exclusions are never changed.

---

## 1. Problem and reach

When the Captain starts a voice call, the HXI sends a turn with `system_trigger: true` (`ui/src/components/profile/ProfileChatTab.tsx:1464`, the only sender) and the member writes a greeting. The model takes seconds. If the Captain speaks first, the greeting answers nothing and comes late. The UI half drops its own copy (`:1469`). By reading, on the base, the server does not:

- `routers/agents.py:3966` appends the reply of every turn, a greeting included. The transcript then shows a greeting after the Captain's words, and a speaker that reads the transcript may say it aloud.
- Before that, `DmReplyPipeline.step_5_episodic_store` (`cognitive/dm/reply_pipeline.py:2579`) stores an episode of the greeting. It is the only episode writer for this route, so the member remembers a greeting nobody heard.
- Earlier still, when the model gave no text, `_hold_degraded_turn` puts the greeting in the AD-1230 hold queue and answers "(holding that ...". While it is held, `_decline_while_holding` turns away the Captain's next message in that thread.

The client already ignores an answer with `system: true` (`ProfileChatTab.tsx:1473`), as the `/personality` and `/mode` commands send it.

**Reach:** ordinary use: speaking within the first seconds of a call. **Severity: P3**: a stray line in the transcript and a false memory. In the seldom case of a held greeting, the next message is turned away.

## 1a. Review rounds 1 and 2 (NOT READY): the findings and their repair

| # | Finding | Decision | Changed here |
|---|---|---|---|
| 1 (P3, ordinary) | v1 looked for the Captain among the newest 50 rows of ALL authors. 50 later rows, or a clock that ran backwards, pushed his words out of view: the greeting was saved and remembered, or held, and his next message was turned away. | The window is gone. The store counts the Captain's messages of the thread exactly (new read `count_messages`, Q-5); the route compares the count at the start with the count at each check. | D1 and its ranking, D7; Q-1, Q-2, Q-5; new T7 and T8; mutants M5, M12 to M14; new F1 groups for the store; sections 4, 7, 11; the trackers |
| 2 (P3, injected only) | The warning of a failed read promised that the greeting is kept; a later good read could still drop it. | The line names the thread and the check that has no result, and says nothing about the outcome. A failed count decides nothing by itself. One line per failed count, so one turn can log up to two. | D5, property (e); Q-1; T5 rewritten (3 nodes, with the log); mutants M4, M8, M9, M11 |
| 3 (P3, text) | "Every writer runs on the one event loop" is false: a promoted agent report is appended through `asyncio.to_thread` (`cognitive/turn_promotion.py:1262`, `:1467`). | The premise is only about the writers of the CAPTAIN's rows, and those are listed in section 15. | D2, section 15 |
| 4 (round 2, P3, ordinary but seldom; a regression of the round-1 repair) | "The Captain's count only grows while a thread survives" is false on the base. `purge_thread` and `delete_thread` delete the messages and the thread row as separate commits. A message saved between the two makes the second one fail its foreign key: the thread survives, its history is gone, the Captain's count falls from 2 to 1 although he spoke, and the greeting is saved or held. | Make the premise true: each of the two methods runs in one transaction. A message can no longer come between, and a removal that fails puts the messages back. The detector stays as it is. | D1, D8 (new); Q-5 (docstring), Q-7, Q-8 (new); T9, T10 (new); M15, M16 (new) and the red counts of M1, M3, M6, M10; sections 3 to 8, 11 to 16; the trackers |

**Reach of finding 4.** The code default keeps transcripts forever (`config.py:1062`, 0 days), but the shipped `config/system.yaml:140` sets 90 days, so the reaper runs, at boot and then once an hour (`transcript_reaper.py:85-103`). Four things must meet: a call started in an unpinned thread that has been quiet for 90 days; an hourly sweep that reaches this thread in the seconds the greeting takes; the Captain speaking in those seconds; and his message saved between two consecutive statements of the worker. Each is ordinary, none is injected; together they are very seldom. A promoted agent report, saved from its own thread, can fall into the same gap, also in `delete_thread`. The same gap costs more than the greeting: the history of a living thread is lost, the tombstone says a living room was purged, and the rest of the sweep is skipped. It is repaired because the round-1 repair made the route depend on it, and because it takes two lines.

Round 2 also named two tree-wide readers that F1 left out; they are in F1ai.

After round 1: the F1 groups now hold the omitted readers of `routers/agents.py` and every direct or tree-wide reader of `threads/__init__.py` (six new groups). What round 1 verified is unchanged: properties (c), (d), (f), (g), the wire answer, and the one sender of `system_trigger`.

## 2. Decisions

| # | Question | Chosen, and why |
|---|---|---|
| D1 | How does the route know that the Captain spoke? | It notes how many messages the Captain has in the thread when the greeting turn begins, and asks later whether there are more. Ranked below. |
| D2 | When does it ask? | Twice. Right after the send, before the hold queue, the reply steps and the episode; and again right before the save, because the reply steps can ask the model once more. No wait lies between the second check and the append. Every writer of a CAPTAIN's row runs on the event loop (section 15), so none of them can slip in between. Other writers may use a thread (a promoted agent report does); their rows do not count. |
| D3 | Can the episode be skipped by the same condition? | Yes: the first check returns before the reply steps run. It adds no defect: the Captain's own turn stores its own episode, and nothing reads an episode of a greeting that was not saved. |
| D4 | What does the route answer? | An empty text with `system: true`, the thread id and title. The client ignores it. An empty text also keeps any other reader from showing it. |
| D5 | A count fails | That check has no result and decides nothing; a warning names the thread and does not predict the outcome. A failed count at the start leaves nothing to compare with, so no later count is made and the greeting is kept. A failed later count leaves the decision to the next check; when none is left, the greeting is kept. A failure is not evidence that the Captain spoke. |
| D6 | Which turns are affected? | Only `system_trigger is True` with a thread. An ordinary turn counts nothing: two questions asked at once both keep their answers. |
| D7 | Which rows count? | `role == "captain"` only, in the SQL. A system row or a member's row never counts, however many there are. A work item dispatched to the member in this thread is a Captain's row (`cognitive_agent.py:2437`) and does count. |
| D8 | What makes the count reliable while a thread is being removed? | `purge_thread` and `delete_thread` each run in one `BEGIN IMMEDIATE` transaction (Q-7, Q-8), so a thread and its messages go together or not at all. Ranked below. |

**D1 ranked:**

| Rank | Design | Exact when busy, and with odd clocks? | Counts per greeting | Cost and surface |
|---|---|---|---|---|
| 1 (chosen) | **The store counts the thread's rows of one role; more than before means he spoke** | Yes, both, with D8. There is one INSERT of a message and no UPDATE, and after Q-7 and Q-8 each of the three DELETEs shares one transaction with the DELETE of its thread (section 15). So in a thread that exists the count only grows, whoever writes in between. No clock and no order is used. | 3 uninterrupted, 2 when dropped early, 0 for other turns | One read method of one statement. The route already runs the same kind of count on ordinary turns (`maybe_auto_name`, `threads/__init__.py:1049`). It walks the thread's index entries, so its cost grows with the thread; no body is loaded. |
| 2 | A marker (the newest Captain row's rowid) at the start, then "is there a later one?" | Yes | 3 / 2 / 0 | Two statements or two methods. It leans on SQLite's implicit rowid: the table's key is text, the schema names no sequence and no code reads a rowid today. Same answer as rank 1, more to explain. |
| 3 | A counter in the route, one per thread, for turns that begin there | Exact for this route only. It misses the Captain's rows from `POST /api/threads/{id}/messages` (`routers/threads.py:535`), `routers/chat.py` and a dispatched work item. | none | New process state that somebody has to own and prune. |
| 4 | Read every row of the thread each time | Yes | 3 / 2 / 0 | No new method, but it loads and decodes every body and its metadata, three times, on the event loop. |
| 5 | v1: ids among the newest 50 rows | **No** (finding 1). A larger window only moves the limit. | 3 / 2 / 0 | - |
| 6 | Compare `created_at` with a clock reading at the start | No: two writes can carry the same clock value, and a clock can run backwards. | 3 / 2 / 0 | - |
| 7 | The client cancels the turn or sends a token | - | - | Needs `ui/`, which is the HXI lane's, and a second request that can be late itself. |

**D8 ranked (finding 4):**

| Rank | Design | Forced case (a message between the two DELETEs) | Other cases | Counts per greeting | Surface |
|---|---|---|---|---|---|
| 1 (chosen) | **Each removal is one transaction** | Exact. The message waits for the lock and then finds no thread. | Exact also when the removal itself fails: the rollback puts the messages back. The history and the tombstone are right too. | 3 / 2 / 0, unchanged | One line in each of two methods. `delete_project` (base `:1867`) and most other multi-statement writes of this file already start this way. No test pin moves (section 7). |
| 2 | The route keeps the SET of the Captain's message ids and looks for an id outside it | Exact | Not exact when his new message is itself deleted by the first DELETE and a crew row then keeps the thread alive. The history is still lost and the tombstone still wrong. | 3 / 2 / 0 reads, each building every id of his in the thread on the event loop (grows with the thread; not measured. A count over 50,000 rows took 17.6 ms in round 2) | A new read method in place of the count, and a set held per turn |
| 3 | Another comparison of the count: `now != before`, or `now < before` read as speech | Not exact: a thread with ONE earlier message of his goes 1, 0, 1, which looks unchanged (T10 has this shape). | It also drops a greeting nobody spoke over when a crew row falls into the gap. | 3 / 2 / 0 | None |
| 4 | Keep the code and record the limit | Not exact | - | 3 / 2 / 0 | None. Rejected: the round-1 repair brought the dependence in, and repairing it costs two lines. |

What rank 1 does, by reading:
- **The transaction.** `_closing_connection` already commits an unfinished transaction on a normal exit and rolls it back on an error (`tests/test_bf1085_thread_store_handles.py:107` pins the rollback), so no second `try` is needed. `BEGIN IMMEDIATE` takes the write lock before the first statement.
- **A concurrent append** (`append_message_once`, also `BEGIN IMMEDIATE`) waits up to SQLite's default of 5 seconds, as it does on the base for the one long DELETE. Then it finds no thread and returns None: the removed-thread case of section 11. If the append comes first, the removal waits and then deletes that message with the thread.
- **The reaper.** One commit per thread in place of three. If the lock is not free within 5 seconds, that sweep logs its warning and deletes nothing more; the next one tries again, as on the base.
- **The tombstone.** It is still written first, now inside the same transaction. A crash leaves the thread whole or gone with a tombstone, so "never deletes without a trace" holds, and a purge that fails no longer leaves a tombstone of a living thread.
- **The third DELETE** (`delete_project`, base `:1886`) is already inside `BEGIN IMMEDIATE` with its thread rows, so it needs no change.

One check only, at the save, was rejected in v1 and stays rejected: the episode of an unheard greeting is stored by then, and a greeting without text is already held.

Left out, as the UI half considered and did not build them: the 30-minute setting and a server-side recency guard.

## 3. Operation order and commits

`PY` is `d:/ProbOS/.venv/Scripts/python.exe`. Work in the Builder's own worktree, on the base named above. In PowerShell set `$env:PYTHONPATH = (Resolve-Path .\src).Path` first.

1. **C0.** Commit this file alone. Subject: `Build prompt for a call greeting the Captain spoke over (#1956)`.
2. **C1.** Apply Q-6 (the test file) first and run it on the base: expect **14 failed, 4 passed** (section 5). Then apply Q-1 to Q-5, Q-7 and Q-8, stage the three paths, and run F1. Subject: `A call greeting is not saved once the Captain has spoken (#1956)`. Paths: `src/probos/routers/agents.py`, `src/probos/threads/__init__.py`, `tests/test_bf1023_late_call_greeting.py`.
3. **Mutants** (section 6) in a detached scratch worktree of C1.
4. **C2.** Apply Q-K1 and Q-K2 with the build date in place of `YYYY-MM-DD`. Run `PY scripts/gen_ad_ledger.py`, then F2. Subject: `Trackers: a call greeting the Captain spoke over (#1956)`. Paths: `PROGRESS.md`, `DECISIONS.md`, and the two generated ledger files only when the script changed them.

Before each commit: explicit paths only, `git diff --cached --stat`, and a stop on any file with more than 200 deletions. Each commit body says in one or two sentences what changed and ends with `Refs #1956.`

**The Builder may not:** change any file not named above, change an existing test, touch `ui/`, touch GitHub, run the broad gate, or push.

**Hard stops:** a SEARCH block that does not match exactly once; a red-before result other than 14 failed and 4 passed; a mutant whose red count differs from its cell; a focused test that is red after C1; an existing test that would need a change; "Access is denied (os error 5)".

## 4. Captain boundary and consumers

No part of this slice needs the Captain. It ends the server half of a behaviour the UI half already has. No control is weakened: the stop check, the authorization of the send and the hold rules run as before. The new store method reads; it writes nothing and shows no message text. Which threads are removed, when, and what a removal leaves behind stay as they are: the retention setting, the pinned rooms and the tombstone do not change. Only a removal that was cut in half can no longer happen.

| Consumer | What it must accept |
|---|---|
| `ProfileChatTab.tsx:1473` | `system: true` and an empty text. It returns on either. |
| `agent_chat`'s `finally` | An early return. It ends the sampling bracket and the owned-steps records on every way out. |
| The AD-1230 hold queue | Gets no greeting once the Captain spoke. |
| The transcript, and the readers of its append event | One row fewer. No event is sent for a row that was not saved. |
| BF-932 timing line | Written before the first check. For a greeting turn `thread_ms` now holds the first count as well. |
| `ChatThreadStore` and its three test subclasses (`tests/fixtures/`) | One more method that nothing else calls. |
| `TranscriptReaper.sweep_once` (`threads/transcript_reaper.py:119`) and `DELETE /api/threads/{id}` (`routers/threads.py:431`), the callers of the two removals | The same return values. A removal that fails still raises, now with nothing deleted. |

Licence posture: no dependency, no copied code.

## 5. Tests

New file `tests/test_bf1023_late_call_greeting.py`: the real route handler, the real `AgentChatRequest`, `ChatThreadStore` (a database in a temp directory), reply pipeline, sanity gate and hold queue. The bus and the episode store are the recording stand-ins of `_route_runtime` in `tests/test_ad1156_plan_execute_mode.py`; the bus answers by what was said and can let something happen while a turn is being answered.

| Id | Test function | Nodes | On the base | Claim |
|---|---|---|---|---|
| T1 | `test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_generated` | 2 | red 2 | In an empty thread and in one with earlier talk: no greeting row, no greeting episode, the Captain's own turn complete, `system: true` with an empty text. |
| T2 | `test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_finished` | 1 | red 1 | The Captain's row that arrives in the reply steps also counts. |
| T3 | `test_a_greeting_nobody_spoke_over_is_saved` | 3 | green | Control: in an empty thread, after earlier talk, and when a system row arrives meanwhile, the greeting is saved, answered and remembered. |
| T4 | `test_two_questions_at_once_both_keep_their_answers` | 1 | green | Control: ordinary turns are untouched. |
| T5 | `test_a_count_that_fails_decides_nothing_and_says_so` | 3 | red 3 | Fails at the start: kept, 1 line. Fails at both checks: kept, 2 lines. Fails at the first check only: dropped by the second, 1 line. Each line names the thread and speaks of the check, not of the outcome. |
| T6 | `test_a_greeting_the_model_could_not_answer_is_not_held_once_the_captain_spoke` | 1 | red 1 | Nothing is put in the hold queue and no "holding" row is saved. |
| T7 | `test_a_busy_thread_does_not_hide_the_captains_words` | 2 | red 2 | Finding 1: his words, then 60 crew rows. With a reply and with no text: no greeting row, no episode, nothing held. |
| T8 | `test_the_store_counts_one_role_of_one_thread_whatever_the_clock_says` | 1 | red 1 | The store alone, with a clock that runs backwards: 60 earlier crew rows, a Captain's row in another thread, then one here; an unknown thread counts 0. |
| T9 | `test_no_message_slips_into_the_removal_of_a_thread` | 2 | red 2 | Finding 4, the probe's interleaving on the real store: a trace callback holds the removal at the start of its second DELETE while a second writer tries to save the Captain's words. By the real reaper and by `delete_thread`: that writer is locked out, the thread goes whole, and a later message finds no thread. |
| T10 | `test_a_removal_that_fails_half_way_does_not_hide_the_captains_words` | 2 | red 2 | Finding 4 through the route: while the greeting is made, the real reaper deletes the messages and is refused the thread row (a SQLite authorizer); then the Captain speaks. With a reply and with no text: his earlier words are still there, no greeting row, no episode, nothing held, no tombstone. |

10 functions, 18 nodes. **Red-before: 14 failed, 4 passed** (T1 2, T2 1, T5 3, T6 1, T7 2, T8 1, T9 2, T10 2; green are T3's three nodes and T4).

Where each red node stops on the base: T1 and T2 at the first `_rows` (the greeting row is there); T5 at `ship.store.count_messages` (the method does not exist); T6 at `held_count()` (1 where 0 is expected); T7 with a reply at `_rows`, with no text at `held_count()`; T8 at the first `count_messages`; T9 by the reaper at `answers` (`["saved"]`), by `delete_thread` at the call itself (`IntegrityError`, the foreign key); T10 at `_rows` in both nodes (the earlier talk is gone, and a greeting or a "holding" row is there). None fails at import.

T7 is the test v1 lacked: on v1's code both nodes are red (mutant M12 puts such a window back). T9 and T10 are the tests v2 lacked: on v2's code their four nodes are red and the other 14 green (mutants M15 and M16 put v2's removals back).

T9 needs no timing: the second writer's connections have a busy timeout of 0, so it is locked out at once where the vessel's writer would wait. T10's thread holds ONE earlier message of the Captain, so on v2 the count reads 1 before and 1 after, which no comparison of two numbers can tell apart.

Existing tests: none needs a change.

## 6. Mutation table

One command for every row: `PY -m pytest tests/test_bf1023_late_call_greeting.py -q -n 0`.

**In `src/probos/routers/agents.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M1 a greeting notes nothing | `if thread is not None and req.system_trigger is True else None` | `if False else None` | T1 2, T2, T5 3, T6, T7 2, T10 2: 11 |
| M2 every turn is treated as a greeting | `if thread is not None and req.system_trigger is True else None` | `if thread is not None else None` | T4: 1 |
| M3 no check after the send | `if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: before the hold and the reply steps` | `if False:` | T1 2, T5 both checks, T5 first check only, T6, T7 2, T10 2: 9 |
| M4 no check before the save | `if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: again, the reply steps can wait` | `if False:` | T2, T5 both checks, T5 first check only: 3 |
| M5 any Captain message counts | `now is not None and now > before` | `now is not None and now > 0` | T3 earlier talk: 1 |
| M6 the wrong author is counted | `return store.count_messages(thread_id, role="captain")` | `return store.count_messages(thread_id, role="system")` | T1 2, T2, T3 system row, T5 first check only, T6, T7 2, T10 2: 10 |
| M7 a failed count reads as zero | `return None  # BF-1023: unknown, not zero` | `return 0` | T5 at the start: 1 |
| M8 a missing first count is not expected | `if before is None:` | `if False:` | T1 2, T4, T5 at the start, T6: 5 |
| M9 a failed later count reads as speech | `now is not None and now > before` | `now is None or now > before` | T5 both checks: 1 |
| M10 the answer is not marked for the HXI | `"agentId": agent_id, "system": True,` | `"agentId": agent_id, "system": False,` | T1 2, T2, T5 first check only, T7 2, T10 2: 8 |
| M11 the warning promises an outcome | `"greeting has no result",` | `"greeting is kept",` | T5 3: 3 |
| N1 control | `logger = logging.getLogger(__name__)` | `logger = logging.getLogger(__name__)  # control` | 0 |

**In `src/probos/threads/__init__.py`:**

| Mutant | Old | New | Expected red |
|---|---|---|---|
| M12 only the newest 50 rows are looked at | `"SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND role = ?"` | `"SELECT COUNT(*) AS n FROM (SELECT role FROM chat_thread_messages WHERE thread_id = ? ORDER BY created_at DESC LIMIT 50) WHERE role = ?"` | T7 2, T8: 3 |
| M13 a row of any author counts | `"SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND role = ?"` | `"SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND ? IS NOT NULL"` | T3 system row, T8: 2 |
| M14 a row of any thread counts | `"SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND role = ?"` | `"SELECT COUNT(*) AS n FROM chat_thread_messages WHERE ? IS NOT NULL AND role = ?"` | T8: 1 |
| M15 a purge is not one transaction | `conn.execute("BEGIN IMMEDIATE")  # BF-1023: tombstone, messages and thread, all or nothing` | `pass` | T9 by the reaper, T10 2: 3 |
| M16 a deletion is not one transaction | `conn.execute("BEGIN IMMEDIATE")  # BF-1023: the messages and the thread go together` | `pass` | T9 by `delete_thread`: 1 |
| N2 control | `return int(row["n"])` | `return int(row["n"])  # control` | 0 |

16 mutants, 2 controls. Each Old text occurs exactly once in its file after C1 (the comment behind each `BEGIN IMMEDIATE` is what makes M15 and M16 unique; the plain call occurs many times).

Why the less obvious cells hold:
- **M3.** The check before the save becomes the second count. The rows of T1, T7 and T10 are still right (that check drops the greeting), but its episode exists; T6, and T7 and T10 without text, are held. T5 both checks logs one line, not two. T5 first check only fails on the one check left, so the greeting is saved.
- **M4.** T5 both checks logs one line. T5 first check only has no second check, so the greeting is saved.
- **M8.** T1, T4 and T6 fail through an ordinary turn, which has no first count (`None` compared with a number). T7 and T10 have no ordinary turn.
- **M9.** T5 first check only stays green: the greeting is dropped one check earlier, with the same rows, answer and single line.
- **M12.** In T8 the clock runs backwards, so the newest message has the oldest time and is outside the window. T10's thread holds three rows, so a window of 50 hides nothing there.
- **M13, M14.** T10 has one thread and compares two counts of it, so an inflated count still grows by one. T9 counts after its only thread is gone: 0 either way.
- **M15.** T10's first DELETE stays, so the earlier talk is gone at `_rows`. T9 by `delete_thread` does not call `purge_thread`.
- **Not a mutant:** `BEGIN` in place of `BEGIN IMMEDIATE`. The first statement of each method is a write and takes the same lock, so no test can tell them apart. `IMMEDIATE` is this file's convention.

Campaign of record: the orchestrator's, on C1, with the C1 tree id and the sha256 of the two product files and the test file. A Builder whose files match does not repeat it.

## 7. Focused commands

**F1**, on the staged C1 tree, one group at a time:

- **F1a, this slice and the thread wiring:** `PY -m pytest tests/test_bf1023_late_call_greeting.py tests/test_ad791a_chat_threads_wiring.py tests/test_ad1378_s0_route_provenance.py tests/test_ad1230_deferred_turns.py tests/test_ad794_auto_name.py -q -n 0`
- **F1b, plan mode on the route:** `PY -m pytest tests/test_ad1156_plan_execute_mode.py tests/test_ad1156_plan_mode_reply_tags.py tests/test_ad1156_plan_mode_scope.py tests/test_ad1156_plan_mode_side_effects.py tests/test_ad809_personality.py -q -n 0`
- **F1c, reply path timing and degrade:** `PY -m pytest tests/test_bf932_reply_path_timing.py tests/test_bf932_s1_scene_refresh_background.py tests/test_dm_camera_hook_deadline.py tests/test_bf289_agent_chat_empty_classification.py tests/test_bf714_degrade_diagnosis.py -q -n 0`
- **F1d, turn provenance:** `PY -m pytest tests/test_ad1378_s0_e2e.py tests/test_ad1378_s0_turn_provenance.py tests/test_ad1378_s0_entry_points.py tests/test_ad1203_turn_provenance.py tests/test_ad1357_context_manifest.py -q -n 0`
- **F1e, DM content:** `PY -m pytest tests/test_ad724_dm_hardening.py tests/test_ad730_agent_chat_vision.py tests/test_ad732_vision_tier.py tests/test_ad720d2_vision_capable.py tests/test_agents_router_game_move.py -q -n 0`
- **F1f, identity and refusals:** `PY -m pytest tests/test_project_context_injection.py tests/test_bf138_sovereign_id_completion.py tests/test_bf813_denial_consumers.py tests/test_bf790_denial_is_not_silence.py tests/test_bf771_intent_authorization.py -q -n 0`
- **F1g, owned steps and sessions:** `PY -m pytest tests/test_ad1192_owned_steps_dm.py tests/test_ad1198_transfer_recheck.py tests/test_ad1198_fork_recovery_gate.py tests/test_ad1161_captain_session.py tests/test_ad1248_slice_a_crossing.py -q -n 0`
- **F1h, router text pins:** `PY -m pytest tests/test_bf791_bf792_bypass_egress.py tests/test_ad636_llm_priority_scheduling.py tests/test_ad722b4_fleet_telemetry.py tests/test_ad1259_one_source_of_truth.py tests/test_ad1358_s2_lookup_claim.py -q -n 0`
- **F1i, the first slice and the other router switches:** `PY -m pytest tests/test_ad982a_vision_overrides.py tests/test_ad720d_2_1_vision_approval.py tests/test_bf1026_ambient_vision_live.py tests/test_ad1007_capability_gate.py tests/test_bf1061_capability_switch_effect.py -q -n 0`
- **F1j, architecture and stop seams:** `PY -m pytest tests/test_ad1270b_architecture_fitness.py tests/test_layer_boundaries.py tests/test_ad1343_seam_registry.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1343_stop_crossing.py -q -n 0`
- **F1k, admission censuses, one:** `PY -m pytest tests/test_ad1346_admission_service.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_egress_census.py tests/test_ad1346_admission_store_census.py tests/test_ad1346_admission_file_write_census.py -q -n 0`
- **F1l, admission censuses, two:** `PY -m pytest tests/test_ad1346_admission_store_writes.py tests/test_ad1346_admission_store_family_census.py tests/test_ad1346_admission_tickets.py tests/test_ad1346_admission_ticket_issue.py tests/test_ad1346_admission_ticket_sinks.py -q -n 0`
- **F1m, admission censuses, three:** `PY -m pytest tests/test_ad1346_admission_egress_sinks.py tests/test_ad1346_admission_build_test_sink.py tests/test_ad1346_admission_subprocess_plumbing.py tests/test_ad1346_admission_shadow_routing.py tests/test_ad1346_identity_service.py -q -n 0`
- **F1n, episode producers:** `PY -m pytest tests/test_ad1360_s2b_direct_producer_guard.py tests/test_ad1360_s2b_entry_chains.py tests/test_ad1360_s2a_producers.py tests/test_bf938_episode_source_guard.py tests/test_ad1375_s1a_conclusions_and_census.py -q -n 0`
- **F1o, seam and store registries:** `PY -m pytest tests/test_ad1270b_seam_contracts.py tests/test_ad1270_dormant_classes.py tests/test_bf926_config_readers.py tests/test_ad1256_store_registry.py tests/test_ad1248_slice_b.py -q -n 0`
- **F1p, one-shape and event censuses:** `PY -m pytest tests/test_ad1248_slice_c_one_shape.py tests/test_ad1428_s2_credit_census.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_bf925_guard_names.py tests/test_ad1433_eventtype_declarations.py -q -n 0`
- **F1q, violin boundaries and claims:** `PY -m pytest tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s2_boundaries.py tests/test_ad1378_s2_lesson_service.py tests/test_ad1302_s1_claim_currency.py -q -n 0`
- **F1r, public surfaces:** `PY -m pytest tests/test_ad620_clearance_model.py tests/test_ad680_public_runtime_api.py tests/test_ad722_avatar_telemetry.py tests/test_bf810_811_consumers.py tests/test_bf908_crew_scope_token.py -q -n 0`
- **F1s, source scans, one:** `PY -m pytest tests/test_ad1156_plan_mode_learning.py tests/test_ad1180_agentic_disposition.py tests/test_ad1234_captain_card_contract.py tests/test_ad1265_backup_coverage.py tests/test_ad1270a_startup_receipts.py -q -n 0`
- **F1t, source scans, two:** `PY -m pytest tests/test_ad1271_scaffolding_is_not_work.py tests/test_ad1287_slot_qualification.py tests/test_ad1288_s1_commission_chain.py tests/test_ad1299_s1b_repair_evidence_store.py tests/test_ad1299_s2a_approval_chain.py -q -n 0`
- **F1u, source scans, three:** `PY -m pytest tests/test_ad1320_agentic_budget_awareness.py tests/test_ad1326_procedure_challenger.py tests/test_ad1328_s1_policy_evaluation.py tests/test_ad1328_s2a_startup_and_doctor.py tests/test_ad1337_executor_seam.py -q -n 0`
- **F1v, source scans, four:** `PY -m pytest tests/test_ad1337_per_run.py tests/test_ad1337_reflect_route.py tests/test_ad1337_render_seam.py tests/test_ad1337_secret_masking.py tests/test_ad1340_s1_erasure.py -q -n 0`
- **F1w, source scans, five:** `PY -m pytest tests/test_ad1340_s2b_restore_route.py tests/test_ad1341_s1_promotion.py tests/test_ad1341_s1_reset_and_erase.py tests/test_ad1341_s2_inherited_label.py tests/test_ad1341_s3_erasure_cascade.py -q -n 0`
- **F1x, source scans, six:** `PY -m pytest tests/test_ad1341_s3_veto_store.py tests/test_ad1341_s4_exit_note_erasure.py tests/test_ad1341_s5_continuous_promotion.py tests/test_ad1341_s6_clean_slate.py tests/test_ad1341_s6_records_snapshot.py -q -n 0`
- **F1y, source scans, seven:** `PY -m pytest tests/test_ad1374_s2b_session_trace.py tests/test_ad1427_s2b3_episode_citations.py tests/test_ad738g_kokoro_voice.py tests/test_bf1030_process_timing_marker.py tests/test_bf1073_challenge_tag_and_backlinks.py -q -n 0`
- **F1z, source scans, eight:** `PY -m pytest tests/test_bf875_mcp_inbound_auth.py tests/test_bf877_unapproved_design_is_refused.py tests/test_bf892_spawn_env_guard.py tests/test_bf927_boot_claims.py tests/test_bf941_cold_start_detector.py -q -n 0`
- **F1aa, source scans, nine:** `PY -m pytest tests/test_bf949_notebook_reader_identity.py tests/test_bf984_recall_gate_coverage.py tests/test_bf987_drain_prunes_finished_tasks.py tests/test_ad1135_provider_setup.py tests/test_ad1137_doctor.py -q -n 0`
- **F1ab, source scans, ten:** `PY -m pytest tests/test_ad1240_workspace_result_lifecycle.py tests/test_bf781_isolation_claims.py tests/test_ad1197_envelope_wiring.py tests/test_ad685c_phantom_type_shape.py tests/test_ad685d_phantom_field_name.py -q -n 0`
- **F1ac (new), the thread store's own tests and pins:** `PY -m pytest tests/test_ad791_chat_threads.py tests/test_bf1085_thread_store_handles.py tests/test_ad1275_sink_side_composition.py tests/test_ad1274_report_off_loop.py tests/test_ad933_group_chat_escalation.py -q -n 0`
- **F1ad (new), more readers of the thread store, and one tree scan:** `PY -m pytest tests/test_bf802_adapter_egress.py tests/test_ad986d_transcript_retention.py tests/test_ad791g_main_chat_thread.py tests/test_ad792_sidebar.py tests/test_ad1355_birth_chamber_removed.py -q -n 0`
- **F1ae (new), the readers v1 omitted:** `PY -m pytest tests/test_ad742a_vision_fast_tier.py tests/test_ad1344_constitution_write_refusal.py tests/test_bf911_protected_config_write_refusal.py tests/test_bf626_ws_safe_close.py tests/test_events.py -q -n 0`
- **F1af (new), shared census and memo fixtures:** `PY -m pytest tests/test_ad1346_admission_ticket_offers.py tests/test_ad1346_admission_shadow_recorder.py tests/test_phantom_api_precheck_kwargs.py tests/test_ad1270f_phantom_helper_memo.py tests/test_ad1270f_codebase_index_memo.py -q -n 0`
- **F1ag (new), CodebaseIndex on the real source, one:** `PY -m pytest tests/test_ad1270e2e_operations_models.py tests/test_ad1270e2f_knowledge_models.py tests/test_ad1270e2g_crew_models.py tests/test_ad1270e2h_emergence_models.py tests/test_ad1270e2i_agentic_models.py -q -n 0`
- **F1ah (new), CodebaseIndex on the real source, two, and a scan of `tests/`:** `PY -m pytest tests/test_codebase_index.py tests/test_bf_codebase_index_config_models.py tests/test_bf880_codebase_index_test_discovery.py tests/test_medical_team.py tests/test_ad1270f_shutdown_grace.py -q -n 0`
- **F1ai (new in v3), the two tree-wide readers round 2 named, and callers of `delete_thread`:** `PY -m pytest tests/test_ad747_conversation_config.py tests/test_ad1270_night_orders_recall.py tests/test_ad1124_crew_session_contract.py tests/test_ad1125_room_bound_execution.py tests/test_ad1132_crew_session_api.py -q -n 0`
- **F1aj (new in v3), another caller, the project half of the same database, and the reaper's wiring:** `PY -m pytest tests/test_distribution.py tests/test_project_crud.py tests/test_project_pin.py tests/test_project_touch.py tests/test_bf753_browser_wiring_keeps_the_workbench.py -q -n 0`

The other direct tests of the two removals are in F1a (`test_ad791a_chat_threads_wiring.py`), F1b (`test_ad1156_plan_mode_scope.py`), F1d (`test_ad1378_s0_turn_provenance.py`), F1ac (`test_ad791_chat_threads.py`, `test_bf1085_thread_store_handles.py`) and F1ad (`test_ad986d_transcript_retention.py`). No test reads `threads/transcript_reaper.py` by its path; the tree-wide scans do, and this slice does not change it.

Then `PY scripts/check_architecture_principles.py` on the staged tree.

**F2**, on the staged C2 tree: `PY scripts/gen_ad_ledger.py --check`, then `PY -m pytest tests/test_ad1184_ad_ledger.py tests/test_standing_orders_layout.py -q -n 0`. `git diff --check` before each commit.

**What could move, and why it should not:**

| Pin | Reading |
|---|---|
| `test_ad1343_stop_seam_inventory.py` (no wait between the stop check and `shadow_at`; the check comes before the thread and the send) and `tests/fixtures/ad1343_seam_registry.py` | The new route lines come after both. The registry is keyed by function and call name; no such call is added. |
| `test_ad1230_deferred_turns.py:576` (`_held_notice = _decline_while_holding(` before `runtime.intent_bus.send(`) | Order unchanged. |
| `test_bf714_degrade_diagnosis.py:212` (counts of the degrade and hold calls in the file) | The new code and comments do not write those call texts. Keep it so. |
| `test_ad1378_s0_turn_provenance.py` (census of `captain_conversation` and of the utterance name) | The new names do not hold that text. |
| `test_ad1203_turn_provenance.py`, `test_ad791a_chat_threads_wiring.py:447` (the append and its metadata) | Not touched. |
| `test_bf791_bf792_bypass_egress.py:351-360` (the store as the one sink; the modules that append to a thread) | No new append and no new INSERT. |
| `tests/fixtures/ad1346_store_census.py` (AD-1346: each scope that holds a string which starts as an SQL write) | The new method holds one SELECT. Its docstring starts with "BF-1023". No row is needed. `BEGIN IMMEDIATE` is not one of the census's write statements (`:37-42`), and the rows of `delete_thread` and `purge_thread` (`:292-293`) keep their scope names and stay true. |
| `test_bf1085_thread_store_handles.py:145` (each connection site uses the shared helper) | Q-5 uses it; Q-7 and Q-8 keep it. |
| `test_ad986d_transcript_retention.py:68-101` and `:304` (a purge leaves a tombstone, a missing thread returns False, a deletion leaves none, a store error is reported as 0) | Same results and return values. |
| `test_ad1256_store_registry.py` | No new table, file or store. |
| `test_ad1360_s2b_direct_producer_guard.py` | No new episode or intent. |
| `srp-size` in `docs/development/architecture-baseline.yaml` | `ChatThreadStore` (`:949`) is already recorded with both triggers, `lines` and `methods`; one more method changes neither. `routers/agents.py` has no class row; the three new names are functions. |

**Gate:** one canonical broad gate for the whole batch, run by the orchestrator after this slice's C2, with `--receipt`, after `--preflight-only`.

## 8. Review brief

Properties to verify:

- (a) When a Captain message was added to the thread between the start of a greeting turn and its save, no greeting row is added, however many other rows were added after it and whatever their clock values.
- (b) When it was added before the model answered, no greeting episode is stored and nothing goes into the hold queue, under the same conditions.
- (c) When no Captain message was added, the greeting turn behaves exactly as before: row, episode, answer.
- (d) An ordinary turn makes no new count and is never dropped.
- (e) Per count: one that fails logs one line that names the thread and says that this check has no result. It never drops a greeting and makes no promise about the turn. Per turn: when it fails at the start, the greeting is kept, with one line; when both later counts fail, it is kept, with two lines; when only the first of the two fails, the second decides, with one line.
- (f) No wait lies between the second check and `append_message`.
- (g) An early return still ends the sampling bracket and the owned-steps records.
- (h) A thread and its messages are removed together or not at all, by `purge_thread` and by `delete_thread`: no message can be saved between the two DELETEs, and a removal that fails leaves the messages, the thread and no tombstone.

(a) and (b) hold for a thread that still exists, also when a removal of it was tried meanwhile, and assume that the counts they need succeed; (e) governs the rest, and section 11 the removed thread.

**The consumer that must accept this change:** `ProfileChatTab.tsx:1473` (the answer) and the transcript (one row fewer).

Accepted limits: section 11. Out of scope: everything there.

Findings: give severity, reach (ordinary, or injected only), whether it is a regression, and a size tag. Do not run the broad gate, change files or touch Defender settings.

## 9. Implementation

### Q-1: `src/probos/routers/agents.py` (base `:2949`)

SEARCH:
```python
    meta.update(context_manifest_metadata(result))
    return meta
```

REPLACE:
```python
    meta.update(context_manifest_metadata(result))
    return meta


def _captain_message_count(store: Any, thread_id: str) -> int | None:
    """BF-1023 (#1956): how many messages the Captain has in the thread; None when the store gives no count."""
    try:
        return store.count_messages(thread_id, role="captain")
    except Exception:
        logger.warning(
            "BF-1023: could not count the Captain's messages in thread=%s; this check for words spoken over the call "
            "greeting has no result",
            thread_id, exc_info=True,
        )
        return None  # BF-1023: unknown, not zero


def _captain_spoke_since(store: Any, thread: Any, before: int | None) -> bool:
    """BF-1023: whether the Captain wrote in the thread after ``before`` was counted. False when a count is missing."""
    if before is None:
        return False
    now = _captain_message_count(store, thread.id)
    return now is not None and now > before


def _unheard_greeting(agent_id: str, callsign: str, thread: Any) -> dict[str, Any]:
    """BF-1023: the answer to a call greeting the Captain spoke over. ``system`` tells the HXI to show and say nothing."""
    logger.info("BF-1023: the Captain spoke before the call greeting of agent=%s was ready; it is not saved", agent_id)
    return {
        "response": "", "callsign": callsign, "agentId": agent_id, "system": True,
        "thread_id": thread.id, "title": thread.title,
    }
```

### Q-2: `src/probos/routers/agents.py` (base `:3218`)

SEARCH:
```python
    _t_thread = time.perf_counter()  # BF-932: log-only; the thread-store calls above run synchronously on the event loop
```

REPLACE:
```python
    # BF-1023 (#1956): a call greeting notes how many messages the Captain had in the thread when it began.
    _said_before = (
        _captain_message_count(_thread_store, thread.id)
        if thread is not None and req.system_trigger is True else None
    )

    _t_thread = time.perf_counter()  # BF-932: log-only; the thread-store calls above run synchronously on the event loop
```

### Q-3: `src/probos/routers/agents.py` (base `:3805`)

SEARCH:
```python
    response_text = ""
    if _held_notice:
```

REPLACE:
```python
    if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: before the hold and the reply steps
        return _unheard_greeting(agent_id, callsign, thread)

    response_text = ""
    if _held_notice:
```

### Q-4: `src/probos/routers/agents.py` (base `:3939`)

SEARCH:
```python
    response = pipeline.build_response()
    # AD-791a: append the agent's reply to the thread message log and
```

REPLACE:
```python
    response = pipeline.build_response()
    if _captain_spoke_since(_thread_store, thread, _said_before):  # BF-1023: again, the reply steps can wait
        return _unheard_greeting(agent_id, callsign, thread)
    # AD-791a: append the agent's reply to the thread message log and
```

### Q-5: `src/probos/threads/__init__.py` (base `:1626`)

SEARCH:
```python
    # AD-792: search + recents helpers for the sidebar.

    def search_threads(self, query: str, *, limit: int = 50) -> list[ChatThread]:
```

REPLACE:
```python
    def count_messages(self, thread_id: str, *, role: str) -> int:
        """BF-1023 (#1956): how many messages of ``role`` the thread holds; 0 for a thread that does not exist.

        Messages are only added, and they are removed only together with their thread, in one transaction. So in a
        thread that exists a larger count means a new message, whatever the clock says and however many rows of other
        authors came after it.
        """
        with _closing_connection(self._connect) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM chat_thread_messages WHERE thread_id = ? AND role = ?",
                (thread_id, role),
            ).fetchone()
        return int(row["n"])

    # AD-792: search + recents helpers for the sidebar.

    def search_threads(self, query: str, *, limit: int = 50) -> list[ChatThread]:
```

### Q-6: `tests/test_bf1023_late_call_greeting.py` (new file)

```python
"""BF-1023 slice 2 (#1956): a call greeting the Captain spoke over is not saved, remembered or held.

The route handler, the request, the thread store, the reply steps, the sanity gate and the hold queue are real. The
bus answers by what was said, and lets something else happen while one turn is being answered.
"""
from __future__ import annotations

import itertools
import logging
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from probos.api_models import AgentChatRequest
from probos.cognitive.deferred_turns import DeferredTurnQueue
from probos.routers.agents import agent_chat
from probos.threads import ChatThreadStore
from probos.threads.transcript_reaper import TranscriptReaper
from probos.types import IntentMessage, IntentResult
from tests.test_ad1156_plan_execute_mode import _route_runtime

GREETING = "The Captain has just started a call with you. Greet them in one short line."
HELLO = "Good morning, Captain. It is good to hear your voice."
WORDS = "Please tell me about your favourite kind of music."
ANSWER = "Quiet violin pieces are the ones that stay with me longest."
SECOND = "And which book would you take on a long voyage?"
SECOND_ANSWER = "A heavy atlas, because every page can start a new story."
EARLIER = [("captain", "How is the garden doing this week?"), ("agent", "The tomatoes are taller than I am.")]
NOTE = "A quiet system note."
CHATTER = [("agent", f"Crew note {number}.") for number in range(60)]


@contextmanager
def _ship(tmp_path: Path, *, hello: str = HELLO) -> Iterator[SimpleNamespace]:
    """One member with one conversation. ``during`` runs once, while the ``slow`` turn is being answered."""
    runtime = _route_runtime(tmp_path, modes=False)
    runtime.registry.get.return_value.sovereign_id = "bf1023-agent"
    runtime.deferred_turn_queue = None
    runtime.cycle_registry = None
    replies = {GREETING: hello, WORDS: ANSWER, SECOND: SECOND_ANSWER}
    store = runtime.chat_thread_store
    ship = SimpleNamespace(
        runtime=runtime, store=store, slow=GREETING, during=None,
        thread_id=store.get_or_create_default_for_agent("test-agent", "Ezri").id,
    )

    async def _send(intent: IntentMessage, **_kwargs: Any) -> IntentResult:
        said = intent.params["captain_message"]
        during = ship.during
        if said == ship.slow and during is not None:
            ship.during = None
            await during()
        return IntentResult(intent_id=intent.id, agent_id="test-agent", success=True, result=replies[said])

    runtime.intent_bus.send = AsyncMock(side_effect=_send)
    with patch("probos.routers.agents.is_crew_agent", return_value=True):
        yield ship


async def _say(ship: SimpleNamespace, message: str) -> dict[str, Any]:
    """One turn through the route: the HXI's trigger for a call greeting, or the Captain's own words."""
    request = AgentChatRequest(message=message, system_trigger=message == GREETING)
    return await agent_chat("test-agent", request, ship.runtime)


def _row(ship: SimpleNamespace, role: str, body: str) -> None:
    author = "test-agent" if role == "agent" else role
    ship.store.append_message(ship.thread_id, author_id=author, role=role, body=body)


async def _rows_arrive(ship: SimpleNamespace, rows: list[tuple[str, str]]) -> None:
    for role, body in rows:
        _row(ship, role, body)


def _earlier_talk(ship: SimpleNamespace) -> list[tuple[str, str]]:
    for role, body in EARLIER:
        _row(ship, role, body)
    return list(EARLIER)


def _rows(ship: SimpleNamespace) -> list[tuple[str, str]]:
    """The transcript as sorted (role, body) pairs: two rows may carry the same clock value."""
    return sorted((row.role, row.body) for row in ship.store.list_messages(ship.thread_id))


def _episodes(ship: SimpleNamespace) -> list[str]:
    """What was said in each turn the member remembers."""
    stored = ship.runtime.episodic_memory.store.await_args_list
    return [call.args[0].user_input.partition("Captain: ")[2] for call in stored]


def _model_down(ship: SimpleNamespace) -> DeferredTurnQueue:
    """The model is reported down, and turns without a reply may be held for it."""
    queue = DeferredTurnQueue(dispatch=AsyncMock(return_value=""), post=MagicMock(), is_healthy=lambda: False)
    ship.runtime.deferred_turn_queue = queue
    ship.runtime.llm_client.get_health_status.return_value = {
        "overall": "degraded",
        "tiers": {"standard": {"status": "unreachable", "endpoint_cooldown_remaining_seconds": 5.0}},
    }
    return queue


@contextmanager
def _each_connection(store: ChatThreadStore, prepare: Callable[[sqlite3.Connection], object]) -> Iterator[None]:
    """Prepare every connection the store makes for its own use, in whichever thread it makes it."""
    connect = store._connect

    def _prepared() -> sqlite3.Connection:
        conn = connect()
        prepare(conn)
        return conn

    with patch.object(store, "_connect", _prepared):
        yield


async def _retention_sweep(store: ChatThreadStore) -> int:
    """The vessel's own retention sweep, three days from now with a limit of one day: every thread is old enough."""
    return await TranscriptReaper(store, retention_days=1, clock=lambda: time.time() + 3 * 86400).sweep_once()


@pytest.mark.parametrize("talked", [False, True], ids=["empty_thread", "earlier_talk"])
async def test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_generated(
    tmp_path: Path, talked: bool,
) -> None:
    with _ship(tmp_path) as ship:
        before = _earlier_talk(ship) if talked else []
        ship.during = lambda: _say(ship, WORDS)

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*before, ("captain", WORDS), ("agent", ANSWER)])
        assert (result["system"], result["response"], result["thread_id"]) == (True, "", ship.thread_id)
        assert _episodes(ship) == [WORDS]


async def test_a_greeting_is_dropped_when_the_captain_speaks_while_it_is_finished(tmp_path: Path) -> None:
    with _ship(tmp_path) as ship:
        # The last reply steps are running when the Captain's row arrives.
        agent = ship.runtime.registry.get.return_value
        agent.mark_reply_emitted.side_effect = lambda: _row(ship, "captain", WORDS)

        result = await _say(ship, GREETING)

        assert _rows(ship) == [("captain", WORDS)]
        assert (result["system"], result["response"]) == (True, "")


@pytest.mark.parametrize("situation", ["empty_thread", "earlier_talk", "system_row"])
async def test_a_greeting_nobody_spoke_over_is_saved(tmp_path: Path, situation: str) -> None:
    with _ship(tmp_path) as ship:
        others = _earlier_talk(ship) if situation == "earlier_talk" else []
        if situation == "system_row":
            others = [("system", NOTE)]
            ship.during = lambda: _rows_arrive(ship, [("system", NOTE)])

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*others, ("agent", HELLO)])
        assert result["response"] == HELLO
        assert "system" not in result
        assert _episodes(ship) == [GREETING]


async def test_two_questions_at_once_both_keep_their_answers(tmp_path: Path) -> None:
    with _ship(tmp_path) as ship:
        ship.slow = WORDS
        ship.during = lambda: _say(ship, SECOND)

        result = await _say(ship, WORDS)

        assert result["response"] == ANSWER
        assert _rows(ship) == sorted([
            ("captain", WORDS), ("agent", ANSWER), ("captain", SECOND), ("agent", SECOND_ANSWER),
        ])


@pytest.mark.parametrize(
    ("failing", "saved"),
    [({1}, True), ({2, 3}, True), ({2}, False)],
    ids=["at_the_start", "both_checks", "first_check_only"],
)
async def test_a_count_that_fails_decides_nothing_and_says_so(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, failing: set[int], saved: bool,
) -> None:
    """A greeting turn counts at its start (1), after the model answered (2) and before the save (3)."""
    with _ship(tmp_path) as ship:
        before = _earlier_talk(ship)
        count = ship.store.count_messages
        calls: list[str] = []

        def _counts(thread_id: str, **kwargs: Any) -> int:
            calls.append(thread_id)
            if len(calls) in failing:
                raise OSError("the store did not answer")
            return count(thread_id, **kwargs)

        ship.during = lambda: _rows_arrive(ship, [("captain", WORDS)])
        caplog.set_level(logging.WARNING, logger="probos.routers.agents")
        with patch.object(ship.store, "count_messages", side_effect=_counts):
            result = await _say(ship, GREETING)

        greeting = [("agent", HELLO)] if saved else []
        assert _rows(ship) == sorted([*before, ("captain", WORDS), *greeting])
        assert result.get("system", False) is not saved
        lines = [record.getMessage() for record in caplog.records if "BF-1023: could not" in record.getMessage()]
        assert len(lines) == len(failing)
        assert all(ship.thread_id in line and line.endswith("has no result") for line in lines)


async def test_a_greeting_the_model_could_not_answer_is_not_held_once_the_captain_spoke(tmp_path: Path) -> None:
    with _ship(tmp_path, hello="") as ship:
        queue = _model_down(ship)
        ship.during = lambda: _say(ship, WORDS)

        await _say(ship, GREETING)

        assert queue.held_count() == 0
        assert _rows(ship) == sorted([("captain", WORDS), ("agent", ANSWER)])


@pytest.mark.parametrize("hello", [HELLO, ""], ids=["with_a_reply", "with_no_text"])
async def test_a_busy_thread_does_not_hide_the_captains_words(tmp_path: Path, hello: str) -> None:
    with _ship(tmp_path, hello=hello) as ship:
        queue = _model_down(ship)
        ship.during = lambda: _rows_arrive(ship, [("captain", WORDS), *CHATTER])

        result = await _say(ship, GREETING)

        assert queue.held_count() == 0
        assert _rows(ship) == sorted([("captain", WORDS), *CHATTER])
        assert (result["system"], result["response"]) == (True, "")
        assert _episodes(ship) == []


def test_the_store_counts_one_role_of_one_thread_whatever_the_clock_says(tmp_path: Path) -> None:
    ticks = itertools.count(1000.0, -1.0)  # a clock that runs backwards: the newest row carries the oldest time
    store = ChatThreadStore(tmp_path / "threads.db", clock=lambda: next(ticks))
    here = store.create_thread(title="Here", participants=["test-agent"]).id
    elsewhere = store.create_thread(title="Elsewhere", participants=["test-agent"]).id
    for role, body in CHATTER:
        store.append_message(here, author_id="test-agent", role=role, body=body)
    store.append_message(elsewhere, author_id="captain", role="captain", body=WORDS)
    assert store.count_messages(here, role="captain") == 0

    store.append_message(here, author_id="captain", role="captain", body=WORDS)

    assert store.count_messages(here, role="captain") == 1
    assert store.count_messages(here, role="agent") == len(CHATTER)
    assert store.count_messages("no-such-thread", role="captain") == 0


@pytest.mark.parametrize("by", ["the_reaper", "delete_thread"])
async def test_no_message_slips_into_the_removal_of_a_thread(tmp_path: Path, by: str) -> None:
    store = ChatThreadStore(tmp_path / "threads.db")
    other = ChatThreadStore(tmp_path / "threads.db")  # a second writer of the same file
    thread_id = store.create_thread(title="Quiet", participants=["test-agent"]).id
    store.append_message(thread_id, author_id="captain", role="captain", body=SECOND)
    answers: list[str] = []

    def _speak_before_the_thread_goes(statement: str) -> None:
        # SQLite reports a statement as it starts: the messages are deleted by now, the thread row is not.
        if not statement.startswith("DELETE FROM chat_threads WHERE"):
            return
        try:
            other.append_message(thread_id, author_id="captain", role="captain", body=WORDS)
        except sqlite3.OperationalError as error:
            answers.append(str(error))
        else:
            answers.append("saved")

    with (
        # The vessel's writer would wait for the lock; this one gives up at once, so the test needs no timing.
        _each_connection(other, lambda conn: conn.execute("PRAGMA busy_timeout = 0")),
        _each_connection(store, lambda conn: conn.set_trace_callback(_speak_before_the_thread_goes)),
    ):
        removed = await _retention_sweep(store) if by == "the_reaper" else store.delete_thread(thread_id)

    assert answers == ["database is locked"]
    assert removed == 1
    assert store.get_thread(thread_id) is None
    assert store.count_messages(thread_id, role="captain") == 0
    assert other.append_message(thread_id, author_id="captain", role="captain", body=WORDS) is None


@pytest.mark.parametrize("hello", [HELLO, ""], ids=["with_a_reply", "with_no_text"])
async def test_a_removal_that_fails_half_way_does_not_hide_the_captains_words(tmp_path: Path, hello: str) -> None:
    with _ship(tmp_path, hello=hello) as ship:
        before = _earlier_talk(ship)  # one message of the Captain's, so a lost one and a new one add up to the same
        queue = _model_down(ship)
        refused: list[str] = []

        def _keep_the_thread_row(action: int, table: str | None, *_rest: str | None) -> int:
            if (action, table) != (sqlite3.SQLITE_DELETE, "chat_threads"):
                return sqlite3.SQLITE_OK
            refused.append("the thread row")
            return sqlite3.SQLITE_DENY

        async def _a_failed_sweep_then_words() -> None:
            with _each_connection(ship.store, lambda conn: conn.set_authorizer(_keep_the_thread_row)):
                assert await _retention_sweep(ship.store) == 0
            assert refused, "premise: the sweep reached the second half of the removal"
            _row(ship, "captain", WORDS)

        ship.during = _a_failed_sweep_then_words

        result = await _say(ship, GREETING)

        assert _rows(ship) == sorted([*before, ("captain", WORDS)])
        assert queue.held_count() == 0
        assert (result["system"], result["response"]) == (True, "")
        assert _episodes(ship) == []
        assert ship.store.tombstones_for_participant(["test-agent"]) == []
```

### Q-7: `src/probos/threads/__init__.py` (base `:1063`)

SEARCH:
```python
    def delete_thread(self, thread_id: str) -> bool:
        with _closing_connection(self._connect) as conn:
```

REPLACE:
```python
    def delete_thread(self, thread_id: str) -> bool:
        with _closing_connection(self._connect) as conn:
            conn.execute("BEGIN IMMEDIATE")  # BF-1023: the messages and the thread go together
```

### Q-8: `src/probos/threads/__init__.py` (base `:1088`)

SEARCH:
```python
            # Tombstone first (so a crash mid-purge never deletes without a trace).
```

REPLACE:
```python
            conn.execute("BEGIN IMMEDIATE")  # BF-1023: tombstone, messages and thread, all or nothing
            # Tombstone first (so a crash mid-purge never deletes without a trace).
```

### Q-K1: `PROGRESS.md`

SEARCH:
```markdown
# ProbOS Progress

```

REPLACE:
```markdown
# ProbOS Progress

**#1956 (YYYY-MM-DD), BF-1023 slice 2 -- a call greeting the Captain spoke over is not saved.**
- **Cause.** The member's greeting at the start of a call takes seconds. When the Captain spoke first, the HXI dropped its own copy, but the vessel still saved the greeting in the transcript, stored it as a memory, and could hold it for a model that was down, which turned away the Captain's next message.
- **Change.** A greeting turn counts the Captain's messages in the thread at its start and again after the model answered and right before the save (a new exact count in the thread store). If there are more, nothing is saved and the answer is marked `system`, which the HXI already ignores. Ordinary turns are untouched. So that the count can be trusted, the thread store now removes a thread and its messages in one transaction, in the retention sweep and in a deletion by hand; before, a message saved between the two steps left a thread without its history. Tests: `tests/test_bf1023_late_call_greeting.py`. Contract `prompts/bf-1023-s2-a-call-greeting-the-captain-spoke-over-is-not-saved.md`.
- **Not in this slice.** A 1:1 with no talk on screen still greets, and there is no setting for the 30 minutes. If the Captain speaks in the last moment, while the reply is being finished, the member may still remember the greeting. The live check of #1956 is still to pass.

```

### Q-K2: `DECISIONS.md`

SEARCH:
```markdown
Civilization (Phases 31-36)

```

REPLACE:
```markdown
Civilization (Phases 31-36)

### #1956 -- BF-1023 slice 2: a greeting gives way to the Captain, also on the vessel (YYYY-MM-DD, #1956)
- **The rule.** A turn the HXI started on its own is saved only when the Captain said nothing in that thread since it began. The question is asked before the reply has any effect (the hold queue, the memory) and again right before the save.
- **Why a count.** Messages are only added, and they go only with their thread, so the number of the Captain's messages in a thread only grows while it exists. A larger number means that he spoke, whatever the clock says and however many crew rows came after his. The first draft looked at the newest 50 rows; review showed that a busy thread pushes his words out of that view.
- **A thread goes whole or not at all.** The retention sweep and the deletion of a thread removed the messages and the thread row as separate steps. A message saved between them kept the thread and lost its history, and the count fell. Each removal is now one transaction, so the count holds and so does the history.
- **When in doubt, keep.** A count that fails is not evidence that the Captain spoke. That check has no result, a warning says so, and the next check decides; when none is left, the greeting is kept.
- **Rejected.** One check at the save: the memory of the greeting exists by then, and a held greeting already turns away the Captain's next message. A counter in the route: it misses the Captain's rows that other routes write. A cancel sent by the HXI: a second request that can be late itself.

```

## 10. PR paragraph

> **A late call greeting is not saved (slice 2, the server half).** If the Captain speaks before a member's call greeting is ready, the vessel no longer writes that greeting into the transcript, stores it as a memory or holds it for a model that is down. The route compares an exact count of his messages in the thread, so a busy thread cannot hide them, and the thread store now removes a thread and its messages in one transaction, so a retention sweep cannot either. The answer is marked `system`, which the HXI already ignores. Ordinary turns are untouched, and a count that fails never drops a greeting. The issue stays with the Captain for the live check. Refs #1956.

## 11. What this does not change

- **A greeting the Captain spoke over in the last moment may still be remembered.** If his message arrives while the reply steps run, the episode and the working-memory line may exist already; only the row is held back. The same holds when the first check has no result and the second one drops the greeting. Moving the episode after the save would change every DM, so it stays.
- The model call itself: it runs to its end, and its journal and token rows stay. A tool that ran for the greeting keeps its effect.
- A greeting that was already in the hold queue before the Captain spoke, or that was handed to a longer run (AD-1165), can still be posted later by the replay in `startup/finalize.py:3400-3500`.
- A thread that is removed while its greeting is made: the count is 0, the greeting counts as not spoken over, and the append finds no thread, so no row is saved; the greeting may be remembered or held, as on the base. A message of the Captain's that was saved just before the removal goes with the thread, and one that comes after it is not saved, also as on the base (section 12, neighbour 2).
- Which threads the retention sweep picks, how often it runs, its limits and its tombstones. A sweep that meets an error still skips the rest of its list.
- The cost of a count grows with the thread. Round 2's reviewer measured a median of 17.6 ms at 50,000 rows. It is one statement, on greeting turns only.
- `list_messages` and all its callers.
- A call in a 1:1 with no talk on screen still greets.
- The 30-minute setting and a server-side recency guard.
- `/personality`, `/mode`, group calls, and every file under `ui/`.
- The Captain speaking but the HXI sending nothing yet (speech still being written down): the vessel only knows messages that arrived.

## 12. Tracking

`PROGRESS.md` and `DECISIONS.md` (Q-K1, Q-K2). `docs/development/roadmap.md`: no row. The orchestrator notes on #1956 by hand: what was built, the gate evidence, the live check, and these two neighbours (no new issue):

| # | Neighbour | Severity, reach | Anchors |
|---|---|---|---|
| 1 | A greeting held for a model that is down turns away the Captain's next message until it is answered, although nobody asked for it. This slice covers the case where he speaks before it is held; not the case where he speaks after. | P3, seldom (a model outage at the start of a call). Read, not run. | `routers/agents.py`: `_decline_while_holding` (`:2753`), `_hold_degraded_turn` (`:2806`); `cognitive/deferred_turns.py:171` |
| 2 | The retention sweep lists the old threads first and removes them one by one, without asking again whether a thread is still old. A message saved after the list was made and before the removal goes with its thread. Q-8 neither causes nor widens this. | P3, very seldom (a thread quiet for 90 days that is used again during the sweep). Read, not run. | `threads/__init__.py`: `purge_threads_older_than` (`:1107`), `purge_thread` (`:1073`) |

Live check for the Captain, after a restart onto the merged build: start a call and speak at once; the transcript shows his words and the answer, and no greeting. Start a call and stay silent; the greeting is there.

## 13. Acceptance criteria

1. Q-1 to Q-8 applied on the base; the red-before run gave 14 failed, 4 passed; F1 and F2 are green.
2. Each mutant's red count equals its cell; both controls are 0.
3. No existing test, census, fixture or baseline file changed.
4. Three commits with the subjects of section 3, each ending `Refs #1956.`
5. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
6. The batch's one broad gate is green on the final tree, with its receipt.

**Counts for the build script:** 10 blocks (Q-1, Q-2, Q-3, Q-4, Q-5, Q-6, Q-7, Q-8, Q-K1, Q-K2): 9 SEARCH/REPLACE and 1 new file. Paths per commit: C0 1, C1 3, C2 2 (plus generated ledger files when they change). New test functions 10, nodes 18. Existing tests edited 0. Mutants 16, controls 2. Red-before 14 failed, 4 passed. F1 groups 36, files 180.

## 14. Verified Against Codebase (2026-12-24)

v2, by Read and Grep in `G:\tmp\bld-vis1` (the first slice's tip, `f690f7d7c`):

```
src/probos/routers/agents.py
  67: logger = logging.getLogger(__name__)   (once)
  2753: def _decline_while_holding       2806: def _hold_degraded_turn
  2949: meta.update(context_manifest_metadata(result))   (once)
  3119, 3205: the route's two appends of a Captain's row (/personality, the Captain's turn)
  3218: _t_thread = time.perf_counter()  # BF-932: log-only; the thread-store calls above ...   (once)
  3805: response_text = ""   (once, beside "if _held_notice:")
  3939: response = pipeline.build_response()   (once)
  3966: _thread_store.append_message(..., role="agent", ...)
src/probos/threads/__init__.py
  68-78: chat_thread_messages: id TEXT PRIMARY KEY; index (thread_id, created_at)
  247: _closing_connection       287: _connect
  1049-1054: maybe_auto_name's SELECT COUNT(*) AS n ... WHERE thread_id = ?   (the shape Q-5 follows)
  1395: append_message           1416: append_message_once (created_at from the store's clock)
  1549: the one INSERT           1586-1624: list_messages; newest=True limits the rows of ALL authors (finding 1)
  1626, 1628: # AD-792: search + recents helpers for the sidebar. / def search_threads   (each once)
src/probos/cognitive/turn_promotion.py: 1262 asyncio.to_thread, 1467 append_message_once(role="agent")   (finding 3)
docs/development/architecture-baseline.yaml: 948-952 srp-size, probos.threads::ChatThreadStore, triggers lines and methods
tests/fixtures/ad1346_store_census.py: 37-75 matches strings that START as an SQL write; 210, 278-296 the store's rows, by scope name
tests/test_bf1085_thread_store_handles.py: 145-159 every connection site uses _closing_connection
tests/test_ad1156_plan_execute_mode.py: 698-733 _route_runtime builds a real ChatThreadStore
pyproject.toml: 194 asyncio_mode = "auto"
```

v3, by Read and Grep in `G:\tmp\bld-vis2` (detached at `64f12d266`, with v2 staged; the numbers below are the base's, from `git show 64f12d266:src/probos/threads/__init__.py`, or unchanged by v2):

```
src/probos/threads/__init__.py
  76: FOREIGN KEY (thread_id) REFERENCES chat_threads (id), no ON DELETE action
  247-259: _closing_connection: "with conn" inside, so an unfinished transaction is committed or rolled back
  287-291: _connect: isolation_level=None, foreign_keys = ON, SQLite's default busy timeout
  1063: def delete_thread (once)   1064-1069: two DELETEs, no transaction
  1073: def purge_thread           1088: # Tombstone first (...)   (once)   1089-1104: INSERT, two DELETEs, no transaction
  1107-1132: purge_threads_older_than lists, then purges one by one
  1515-1572: append_message_once: BEGIN IMMEDIATE, then None when the thread does not exist
  1864-1922 (with v2; base 13 lines earlier): delete_project, BEGIN IMMEDIATE around both DELETEs
src/probos/threads/transcript_reaper.py: 85-103 the loop, 107-139 sweep_once (an executor thread; an error is logged and gives 0)
src/probos/config.py: 1062 transcript_retention_days = 0, 1063 the interval, 3600   config/system.yaml: 140, 90 days
src/probos/startup/finalize.py: 1145-1172 starts the reaper only when the days are above 0
src/probos/routers/threads.py: 429-431 delete_thread, an async handler that calls the store on the event loop
tests/test_bf1085_thread_store_handles.py: 107-128 an error inside _closing_connection rolls the transaction back
tests/fixtures/ad1346_store_census.py: 37-42 the write statements, 292-293 the rows of the two removals
tests/test_ad747_conversation_config.py: 65-76, tests/test_ad1270_night_orders_recall.py: 373-380   tree-wide readers
git diff --stat f690f7d7c 64f12d266 -- src tests scripts: ward_room/messages.py, ward_room/service.py, ward_room_router.py, one test
```

Read for v1 at main `b09c9e5be` and unchanged on the tip (`git diff --stat` shows none of these files; `routers/agents.py` gained 20 lines, all above the blocks):

```
src/probos/cognitive/dm/reply_pipeline.py
  658: step_1 can ask the model again (a wait)
  2579-2659: step_5 stores the episode; user_input "[1:1 with X] Captain: <req_message>"
  2705-2719: step_8 calls agent.mark_reply_emitted()
src/probos/cognitive/deferred_turns.py: 141 constructor, 171 offer, 208 held_count
src/probos/api_models.py:180 AgentChatRequest (system_trigger)
ui/src/components/profile/ProfileChatTab.tsx: 1464 the trigger, 1469 the UI half's drop, 1473 ignores "system": true
```

**Executed while drafting:** v1: read-only commands only. v2: file reads, Grep, `git log`, `git diff --stat`, `git status`, `ls`, and `grep` on a saved search result. No pytest and no import of the package. A scratch script that would have listed the readers of the two files (`G:\tmp\scratch-probes\vis2rev\scan.py`) was written but NOT run: the bridge refused it. The F1 list comes from Grep. Every count above is from reading the test code in Q-6. v3: file reads, Grep, `git log`, `git diff --stat`, `git show`, `gh issue view` and `gh issue list`. No script, no pytest and no import of the package; the red counts are read from the test code. The probes of rounds 1 and 2 are the reviewer's, not this author's.

## 15. Absence Verified (2026-12-24)

```
CLAIM: the new names are free
RUN:   grep _captain_message_count|count_messages in routers/agents.py, threads/__init__.py and tests/test_*.py; def count_messages in src/probos
FOUND: no such definition; one test name that merely contains the text "count" beside "captain_message"
HOLDS: yes

CLAIM: a message row is never changed, and AFTER Q-7 and Q-8 it is removed only with its whole thread
RUN:   grep chat_thread_messages in src (all .py), and UPDATE chat_thread_messages in threads/__init__.py; read of the scope of
       each DELETE; round 2's reviewer repeated the list with an AST scan
FOUND: one INSERT (:1549); DELETE at :1066 (delete_thread), :1102 (purge_thread), :1886 (delete_project), each by thread; no UPDATE.
       On the base only the third shares a transaction with the DELETE of its thread (v2 claimed this for all three: finding 4)
HOLDS: with Q-7 and Q-8, by reading: the count of one role in a thread that exists only grows

CLAIM: no other code removes a thread, and none but the two store classes writes chat_threads.db
RUN:   grep purge_thread, purge_threads_older_than, delete_thread and chat_threads.db in src and tests
FOUND: purge_thread <- purge_threads_older_than <- transcript_reaper.py:121; delete_thread <- routers/threads.py:431;
       runtime.py:807 and :813 build the two stores on that file
HOLDS: yes

CLAIM: every writer of a Captain's row runs on the event loop
RUN:   grep .append_message( , append_message_once( and role="captain" in src; grep to_thread|run_in_executor in those files
FOUND: routers/agents.py:3119, :3205; cognitive/commands/mode_command.py:241; routers/chat.py:192, :549, :607, :784;
       routers/threads.py:535 (role from the request); cognitive/cognitive_agent.py:2437 (in an async handler).
       The routers and the command modules hold no to_thread and no executor. The to_thread writers are turn_promotion.py:1262
       and promoted_report_delivery.py:167, both role="agent".
HOLDS: by reading

CLAIM: the DM route counts no messages through this method today, so the test's failing counts are the new ones
RUN:   grep count_messages in src/probos (v2, on the base; v3, on the tree with v2 staged)
FOUND: no match on the base; with v2 the method and its one caller in the route
HOLDS: yes

CLAIM: the HXI has one sender of system_trigger: true
RUN:   grep system_trigger in ui/src (v1); round 1 repeated it over ui/src, src and scripts
FOUND: ProfileChatTab.tsx:1464 (the other matches are tests and comments)
HOLDS: yes

CLAIM: for an HXI DM only the reply pipeline stores an episode
RUN:   read of cognitive_agent.py:13187 (skips hxi_profile) and grep episodic_memory.store in the reply pipeline (v1)
FOUND: reply_pipeline.py step_5 alone
HOLDS: by reading

CLAIM: F1 holds every test that reads routers/agents.py, threads/__init__.py or threads/transcript_reaper.py as text, as AST or
       through CodebaseIndex
RUN:   grep over tests for the two paths, getsource, __file__, rglob, glob and os.walk over src, git ls-files, CodebaseIndex( and the shared census fixtures
FOUND: the files of section 7. Left out after a look: tests that only NAME routers/agents.py in a comment or docstring
       (ad1031, ad733c1, ad948, ad978, bf1052, bf266, bf632, bf863, wave171), test_bf1049 (indexes a temp tree), and
       test_ad1270f_impact_selector (lists tracked names, reads no source). v3 went through the whole list again after round 2
       found two omissions (F1ai) and found no third
HOLDS: by reading; a scan written in a shape these patterns miss would only show in the broad gate
```

**Not verified:** anything by execution, so also not that SQLite's trace callback and authorizer act in T9 and T10 as read here (round 2's probe shows the trace half; `tests/test_ad1326_procedure_challenger.py:1652` uses an authorizer the same way). Which retention setting the live vessel runs with. Whether a speaker that reads the transcript spoke a late greeting on the live vessel.

## 16. Prior Art and Blind Spots

- **Internal.** AD-1062 (the call greeting and `system_trigger`), AD-809 (an answer marked `system`), AD-1230 (the hold queue), AD-794 (`maybe_auto_name`, the count this one copies), AD-1063 (why a limited read misleads on a long thread) and #2198 (the UI half: `callGreetingRecency.ts`). This slice reuses the `system` mark, so the HXI needs no change.
- **External.** Not searched: this is ordering between two turns of one ProbOS route, with no outside analogue worth the time. `docs/research/reference-projects.md` was not examined in this run; any overdue row stays "considered, deferred".
- **Blind spots looked at.** A busy thread and a clock that runs backwards (T7, T8, from round 1); the hold queue (T6, T7); a wait in the reply steps (T2, D2); a system row that arrives meanwhile (T3); two ordinary turns at once (T4); counts that fail once or twice (T5); a thread whose removal is overtaken by a message or fails half way (T9, T10, from round 2); a thread removed meanwhile (section 11); a purge of a thread that was just used again (section 12); the sampling bracket on an early return (section 4).
