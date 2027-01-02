# AD-1457: each other think leaves a receipt of the thread or the history that came with it

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, after review round 1 and after review round 2
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, repair round 4, as the brake of review round 3 decided: what the texts say of the stop, of a missing receipt and of the setting when it is off; two test cases and one mutant more; no statement under `src/` changes
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, repair round 5, as the brake of review round 4 decided: evidence lists of section 14 and three points of section 15
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, repair round 6, as the brake of review round 5 decided: what a failed write of the journal means, and a third finding for #2333
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01, repair round 7, as the brake of review round 6 decided: words on when a cause, a model call or a receipt is there, and the places that R3 names
**Status:** drafted by reading. I ran no test and imported nothing: expected results, line numbers and the red cases of the mutants come from reading. Section 4 is the orchestrator's to run. **Owning issue:** #2325 (part of the epic #2310). **This change does not end it:** it is slice S2 of three (section 2.1).
**Dependencies:** AD-1454 (slice S1) must be under it: 15 of its 49 edit blocks stand on that contract's text (section 3, the first table). AD-1451 to AD-1456 are in the base. **Read at:** the merged head `405c993177e00a1b661fd4e42ca9805a815231ab`, tree `4fad2e0fd06218b7b0f421ac6499281cd92b3d41`, in `G:\tmp\gatehead-b`, and for round 3 the stack on top of it, commit `c03d994a98356762b06441008c125ad13f2ea015`, tree `ac37b54555436c2e9354291c7f33fb778da431a5`, in `G:\tmp\bld-ad1456g`. Each of the 51 SEARCH texts stands once: those that round 3 added or changed were looked up in the stack, and the others were applied there by the build of round 2. **The builder records the tree id of the base it finds first.** That base is allowed if each SEARCH matches once there. SEARCH texts anchor on text; `:N` is a reading aid, a line of the merged head.
**Number:** AD-1457, from `scripts/ad_ceiling.py` (ceiling AD-1456). S3 takes no number here.
**Kind:** one slice. One new source module, fourteen changed ones, one hand-edited document, two generated documents, one new test file, two changed test files. No new setting, no new column, no new table, no new route. **Size:** 49 edit blocks, 2 tracker blocks, 2 new files (the test file has 23 test functions, 52 cases).

Design: holds: none of the three findings of review round 3 asks for a change of the mechanism. The journal and the writer are there before the first agent is made; the stop takes the writer away, waits up to 5 s for the writes that are under way, and then stops the journal (section 2.5, section 2.6). What failed was the text about it: one fact stood in many places, in other words each time, and each repair left some of them wrong. Section 2.5 now holds the full statement, and each other text gives a short form of it.

**What round 7 changed** (the finding F17 of review round 6, and the brake's own pass over the claims; words only): F17: some texts said that a cause, a model call or a receipt is there in a case where section 2.5 says that there may be none. The texts that the brake named now name the act of writing, carry a condition or refer to section 2.5 (2.5, 2.6, T-1, Q-GK1, Q-GK2, 5, 8, 9, 10 and 15; the searches are in 14). R3 no longer says of all its texts that they only understate what is kept. The two tracker places are out of it, because they are reworded here, and two places that leave a case out are in it (9a).

**What round 6 changed** (the findings F15 and F16 of review round 5): F15: a failed write is one that was not confirmed, so its row may be there all the same, and so may the cause of a think when the cancellation landed in that write (2.5, with the search in 14). The texts that say a failed write leaves no row are recorded for #2333 as R3 (9a, and named in 8 and 9). F16: one statement of the header about round 5 was not so, and is gone. The count of the items for #2333 in section 10 (2, now 3) was changed by the orchestrator, with the Architect's own replacement text, because that line lay outside the places that the decision named.

**What round 5 changed** (the findings F11, F12 and F14 of review round 4, and C1 to C5 of the brake's own pass over the claims; words of sections 14 and 15 only): F11: what becomes of a turn that outlives its time to live, at the bus and for a peer's request (15). F12, C4: what the stop of the journal waits for, and that section 2.5 says when such a turn has its cause (15). F14, C2, C5: the readers of the journal are all named, with their lines in the candidate of round 4 (14). C1: four direct calls of the seam in tests, not three (14). C3: the search for what makes an agent finds the calls through a handed function too (14). No conclusion of section 14 changed.

**What round 4 changed** (the findings F11, F12 and F13 of review round 3; words, two test cases and one mutant): F11: a receipt depends on the writer and a cause on the journal, so a missing receipt says nothing about the cause (2.5, and a case between the two in T-1). F12: the 5 s limit one wait and not the stop of the ship, and a write that takes longer may still be kept (2.5, 2.6, 2.7). F13: the journal opens early with receipts off too, and the model calls of the start then count for the hourly token limit of an agent (2.5, 2.7, 8, 9, and a case with receipts off in T-1). Three test functions have a name that fits all their cases.

**What round 3 changed** (the findings F1, F2, F10 and F11 of round 2): F1: the journal opens before the first agent is made, and the scheduled check of the crew starts again where it always did (2.5, S-11, S-13 to S-15, T-3). F2: the writer knows its writes, and the stop waits for them, at most 5 s (2.6, S-2.4, S-2.6, S-2.7, S-12.1). F10: the order of the start, the wait of the stop and the check that is cancelled have a test each, and the first two hold the ship at the place in question (T-1, section 4). F11: each public text was to name when there is a receipt and when there is a cause; round 4 corrected those texts.

**What round 1 changed** (its findings F1 to F9): F1, F2: the writer no longer hangs on the proactive loop, and the scheduled check of the crew stops before the journal (2.5, 2.6, S-5, S-12). F3, F9: the note stops where the turn perceives its intent (2.4, S-1, S-3.6). F4: the setting no longer requires the loop (2.5, D-1). F6, F7: two sentences said more than is so (2.3, 2.6, S-7.2, Q-GK2). F8: no second cut of the list (S-9.1, 2.7). F5 is recorded for #2333 (9a).

**Captain's standing rules (2026-12-22), for every command in this item:** never pipe long inline Python through PowerShell (a script is a file, run as a file); a command that fails with "Access is denied (os error 5)" before it starts is reported as a possible Defender block, not reworded, and Defender settings are never changed.

## 1. Problem

With AD-1454 a proactive think leaves a receipt: what it was shown of the Ward Room, the alerts and the events. A think that somebody else sets off leaves none. Those are the answers to Ward Room notices, direct messages, group chats and the moves of a game, and reactions were most of the model calls when they were last counted (#1972).

Each of these thinks gets a part of something longer, and the cut is made before the think starts:

- a notice carries the opening of its thread and the last 5 replies (`_CONTEXT_REPLIES` in `src/probos/ward_room_router.py`);
- a chat on the agent's page carries the last 10 entries of the history (`req.history[-10:]` in `src/probos/routers/agents.py`);
- a group chat carries the last 20 messages (`_FANOUT_HISTORY_LIMIT` in `src/probos/routers/thread_fanout.py`).

How much was left out is known in that place and forgotten there. The ship cannot say afterwards what an agent had in front of it when it answered, and a receipt for the smaller part of the thinks misleads for as long as the larger part has none.

## 2. Decisions

### 2.1 The slices that are left of #2325

"Done when" lines: (1) every think writes a receipt, off by default and unchanged when off; (2) a receipt names each source, its position and what was left out; (3) the #2311 count from receipts alone; (4) equal views have equal fingerprints; (5) erasing an item leaves nothing of it in a receipt.

| Slice | Scope | "Done when" lines | Shown by |
|---|---|---|---|
| S1 (AD-1454, before this) | proactive thinks: the Ward Room, the alerts, the events | 3, whole; 1, 2 and 5 for these thinks | its own test file |
| **S2, this one (AD-1457)** | each other think: the thread or the history that came with it, or that it was a request alone | **1, whole,** with a census of the places that start a think; 2 and 5 for these thinks and sources. 3 stays whole | T-1 |
| S3, the last (no number yet) | The sections that an agent adds itself, as sources, by count: recalled memories, orders, notices from standing interests; the reads that single agents make in their own `perceive`. One column for the newest item that each source held | 2, whole; 4, whole; 5 for them | one case for each section; equal and unequal views; one cycle followed by its id from its receipt to its cause, its model call and its post |

**S2 is one slice and fits one gate.** It is one write in one place. The three notes of section 2.4 are about ten lines each. Cut further, it would say of some thinks what was left out and of others that nothing is known, with the same setting.

**S3 ends the issue.** It is a review of its own. AD-1454 proposes that S2 and S3 share a gate; that stays possible, and nothing here needs it.

**Two corrections to AD-1454's plan, from the code:**

- It says that one direct call of `_run_cognitive_lifecycle` passes the seam by. The call is there (in `_run_recreation_turn`), and it does not pass it by: that method has one caller, `_run_cognitive_lifecycle`, for a game's move, so it runs inside the cycle that is bound already. The census of T-1 pins all five calls.
- It names three other thinks: a notice, a direct message and a chat turn. In the code the last two are one intent, `direct_message`, and there are more kinds (a game's move, a design request, a medical alert and others). The seam covers them all.

**The fingerprint line, read honestly.** This slice brings none and does not get nearer to one. `read_up_to` is a time here and not a position in the source: two thinks that were shown the same thread have different times. S3 needs the newest item of each source, and for a thread and a history that is one id or time, which the places of section 2.4 have in hand when they write the note. It is computed when a receipt is read, is not stored, and is a label and no proof.

### 2.2 Which paths build a view, and which are in

A search for `IntentMessage(` in `src/probos` (section 13) gave the starts. The lifecycle has one entrance for all of them: `_run_cycle_bound_lifecycle`, called in two places of `_handle_admitted_intent`.

| Start | Where | What comes with it | Its receipt |
|---|---|---|---|
| a Ward Room notice | `ward_room_router.py:806` | the opening and the last 5 replies | `thread`, with what was left out |
| a chat on the agent's page | `routers/agents.py:3792` | the last 10 entries that the browser sent | `history`, with what was left out |
| a group chat, each round | `routers/thread_fanout.py:859` | the last 20 messages of the room | `history`, with what was left out |
| the retry of a reply, a held turn that is played again | `dm/reply_pipeline.py:695`, `startup/finalize.py:3449` | the params of the turn before; a held turn can gain later messages | `history`; the note goes along, and is dropped when the list grew |
| a chat in the shell | `experience/commands/session.py:103` | the whole session | `history`; what was left out is not known |
| a direct message from another part of the ship | `routers/chat.py:267` and `:622`, `channels/base.py:467`, `dm/pacing_scheduler.py:199`, `perception/observer.py:195`, `after_action.py:419`, `stand_down.py:478`, `cognitive/cognitive_agent.py:2517`, `cognitive/qualification_tests.py:67`, `federation/bridge.py:2098` | no history | `request` |
| a notice that no router made | `drill_due_checker.py:339`, `cognitive/communication_benchmarks.py:259` | the text in the intent | `request` |
| a game's move, a design request, a build, a medical alert, a skill that another agent asks for | their own modules | the params | `request` |
| a proactive think | `proactive.py:1679` | three sources | AD-1454's rows; **this slice writes nothing for it** |

**Not thinks, so no receipt:** an intent that is refused by a stop, by BF-239's check or by AD-672 before the lifecycle; a skill handler that runs instead of it; `compound_step_replay`, which has no lifecycle; the tool agents under `src/probos/agents/` that call `perceive` and `decide` of their own class and are no `CognitiveAgent`; model calls outside a cycle (dreams, the loops of the builder).

**What waits for S3:** what the agent adds itself. Recalled memories, orders and working memory are put together inside the lifecycle, and some agents (the diagnostician, the scout, the counselor, the architect, the builder and others) read sources of their own in `perceive`. No receipt names them yet, and the route's text says that.

### 2.3 What a receipt is here

**One row in `ward_room_reads` for each think,** with AD-1454's columns and its writer. `channel_id` is empty, so the report of #2311 does not count it (its query takes rows with a channel), and line 3 stays as it is (T-1: `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take`).

| Column | `thread` | `history` | `request` |
|---|---|---|---|
| `items` | the opening and each reply stored | what was shown and what the sender counted as left out | 1 |
| `shown` | the opening and the last replies | the entries in the list | 1 |
| `left_out` | the earlier replies | what the sender counted; 0 when it said nothing | 0 |
| `at_limit` | 0: the replies were counted | 1 when the store's own list was full; NULL when nobody can say | NULL |
| `read_up_to`, the position | when the router read the thread | when the history was cut; without a note, when the request was made | when the request was made |

- **For each of them** `cycle_id` is the bound cycle, `read_at` is the start of the cycle, `read_failed` is 0, `pushed`, `missed` and `recovered` are 0, and `outcome` is `thought` or `failed`.
- **A notice whose thread was gone when the router looked has no note, so its receipt says `request`.** That can happen: the event of a new thread names its channel, and when the thread is erased before the event is handled, the router still sends the notice, without the thread's text. No failed read is claimed, because the router does not say that one failed.
- **`request` makes line 1 whole.** Without a word for "nothing came with it", a think without a history would leave no row, and then a missing receipt could also mean that. What a missing one means now stands at the end of section 2.5.
- **Without an answer `shown` and `left_out` are 0,** as in AD-1454. [NO_RESPONSE] is an answer: the agent read and kept silent.
- **0 left out with `at_limit` NULL means "not known",** and the route's text says so.
- **What set the think off is not repeated.** The notice's thread, post and author stand in `cycle_causes` under the same cycle id (AD-1393). A thread id in the receipt would be a second copy.
- **`read_up_to` is before `read_at`.** A notice can wait up to 120 s behind a Captain's post (BF-188) before it goes out, and then in a queue. Both times are kept, so the wait can be read.

### 2.4 The sender's note

What was left out is known only where the cut is made, in another component than the one that knows the cycle. So the sender adds one parameter to the intent, `_view_note`: how many items it shows, how many it left out, when it read them, and whether its own list was full.

- **It is there only while receipts are on** (T-1: `test_off_a_notice_is_what_it_was`, and the off arms of the two chat cases).
- **It stops where the turn perceives its intent.** `CognitiveAgent.perceive` makes the observation from the intent, and takes the note out there (`without_note`). The intent keeps it, and the receipt is written from the intent. So what is built from the observation does not hold it: no prompt, the general one for other requests included (T-1: `test_no_prompt_changes_with_the_note`), and not the key under which a decision is kept when `cognitive.decision_cache_enabled` is on. The note has a time, so with it in the key two equal requests would be two model calls (T-1: `test_the_note_costs_no_model_call_where_decisions_are_kept`). Without a note the observation has the same object as before.
- **Why there and not in the key alone.** The key and the general prompt are two readers of the same dictionary, and a third one would have to know the name again. Both were found by review. The branch of `perceive` that takes a plain dictionary is left as it is: the lifecycle behind this seam hands `perceive` the intent itself.
- **It is checked by type when the receipt is written** (T-1: `test_a_note_that_is_not_whole_is_not_taken`), because it crosses a queue as JSON.
- **A note that does not fit its list is dropped.** A held turn is played again with the messages that came in the meantime; the number shown then differs from the note's, and the receipt says "not known" and not something false.
- **Who could misstate it.** A caller that builds an intent itself could send a wrong count, for its own request only. The federation bridge passes on only the names that it knows. Accepted: a receipt is a record and no proof.

**Rejected:** counting lines in the context text. It is text made for a model, and it changes.

### 2.5 The switch: AD-1454's own

The setting is `proactive_cognitive.perception_receipts_enabled`, off by default. **The Captain sets one setting for both slices.** A second one would let half a record look whole, and the issue's first line says "every think". Its text is changed to say so. Its place in `proactive_cognitive` is now narrower than what it does; a move would break the setting of whoever has it, and was not taken.

**The journal opens before the first agent is made, and the writer is there with it.** AD-1454 makes the writer inside the step that starts the proactive loop, and the journal itself opened late, in the communication phase (Phase 7). By then agents had been able to think for most of the start:

| What sets a think off before Phase 7 | Since when | Does it reach a `CognitiveAgent`? |
|---|---|---|
| the vitals monitor | its first pulse, one interval (5 s by default) after its pool is made in Phase 2 | yes: `medical_alert` goes to the Diagnostician, when a limit is broken |
| a request of a peer over NATS | the moment an agent is wired in Phase 2, when NATS is connected | yes: the subscription calls `handle_intent` |
| the scheduled check of the crew | the end of Phase 4, when a check is due | yes: it calls `handle_intent` |
| the scout's daily task | 60 s after Phase 5, when a scout channel is set | yes, when the plan made from `/scout` names the scout's intent, and only in a start that lasts that long |
| a stored task that is due | the first statements of Phase 7, before the journal | yes, when the plan made from its text names an intent of such an agent |

How long that time is on the vessel was not measured; it is the whole start but its first and last parts. So `start` now opens the journal right after Phase 1, sets `perception_receipts` in the next statement, and makes the first agent after both (S-11.2; T-1: `test_a_think_while_the_fleet_is_built_is_in_the_journal`, which holds the start at the Diagnostician's pool until one whole turn has ended). Only Phase 2 and later make agents (section 14), so this holds for a producer that nobody has listed, and the case of round 2, a think that begins before the writer is there and ends after it, cannot come up any more.

- **It holds with the setting off too.** A think that ran before the end of the communication phase now has its cause and its model calls recorded as those of a later think are; before, both were lost. The same file is opened by the same class, earlier; its prune loop starts where it did. The scheduled check starts where it did, and the move of its start that round 1 brought is gone.
- **If the start fails, the journal is stopped with everything else:** it is put on the runtime before it is started, as AD-1343 does with the stop record.

| Receipts | Start | Stop |
|---|---|---|
| off | the journal is open before the fleet, and there is no writer; a think of the start writes its cause and its model calls, and no receipt | the scheduled check stops, there is no writer to wait for, the journal stops |
| on | the same, and the receipt | the scheduled check stops, and a turn of it that is cancelled writes its receipt first; the writer goes; the stop waits up to 5 s for the writes that are under way; the journal stops |

**What the rows of the start change, with receipts on or off.** They count in the one place where the ship itself acts on the journal's model calls: the hourly token limit of an agent, `llm_rate.per_agent_hourly_token_cap`. It is 0, which is off, by default and in `config/system.yaml`. Where it is set, `_is_over_token_budget` in `src/probos/proactive.py` sums what the agent spent in the last hour from the journal, and an agent at the limit skips its proactive thinks. The calls of the start were missing in that sum, and those that the journal records are in it now, so such an agent can skip a proactive think that it would have had before. The limit counted too little; it is stricter now, and no control is weaker. The other readers of the model calls and the causes are routes that somebody opens and the check of `probos doctor`, and their totals hold the rows of the start too (section 14 lists them all). The chain traces gain nothing: the part that writes them is made in the last phase of the start, and the journal was on the runtime before that already. So the diagnostic context, and the summary that a clinical member gets in a proactive think, read what they read before.

**The stop takes the writer away first.** `shutdown` stops the scheduled check before the journal, so that a check which is cancelled within a turn still writes that turn's receipt (T-1: `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels`). Then it takes the writer off the runtime, waits up to 5 s for the writes that are under way (section 2.6), and stops the journal. The stop of the check moves with the setting off too; a second order for the setting alone would be two copies of the block.

**What stays outside: a think that ends after the stop took the writer away.** The queues and the proactive loop are stopped earlier, and the scheduled check just before. A chat turn, a turn in a group chat and a peer's request run in no queue, and nothing waits for them, before this change or after it; a check that was started by hand is the same. Such a think ends with its answer and has no receipt, and that is not logged as a failed write. Its cause does not depend on the writer; the point on causes below says when it has one (T-1: `test_a_turn_that_outlives_the_writer_logs_no_failed_write`, a case for each). To hold the ship until each turn has ended is a change of the whole stop, and no part of this slice.

**The full statement, in one place.** Each other text gives a short form that agrees with it: S-2.1, S-2.4, S-2.6, S-5.4, S-6.1, S-7.2, D-1, the docstrings of T-1, Q-GK1, Q-GK2, and sections 2.6, 2.7, 7 to 11 and 15. A text that says a row is written names the act. A text that says a row is there carries the conditions below or refers to them.

- **A receipt.** A think outside the proactive loop has a receipt if the runtime still has the writer when the think ends: the start sets the writer before the first agent is made, and the stop of the ship takes it away just before it stops the journal. There may be none when its write fails, which is logged, or when the process is killed before the write is done. There is none when receipts or `cognitive_journal.enabled` are off.
- **A cause.** It is a row of its own under the same cycle, written just before and without regard to the writer, for a think that ended or raised while the journal was open. There is none when the think was cancelled while it ran (AD-1393) or ended after the journal stopped. There may be none when that write failed, which is logged at DEBUG, or when the cancellation landed in that write. A think that ends during the stop can have a cause and no receipt, so a missing receipt says nothing about the cause.
- **A failed write is a write that was not confirmed.** The journal's writers share one connection and its open transaction, and none of them rolls back. So a row whose INSERT ran and whose own commit failed can still be kept: another writer's commit that comes after that INSERT can store it. A short form may say that a failed write leaves no row, or set "kept" against "fails". It then leaves this case out and understates what is kept. No text may take a logged failure as proof that the row is missing.
- **The wait of the stop.** The stop waits up to 5 s for receipts that are being written, then goes on. This limits that one wait and not the stop. With receipts on, a turn that the stop cancels (that of the scheduled check, for one) first finishes the write of its receipt, and the stop of the journal waits for SQL that is under way; neither has a limit of its own. A write that takes longer than the 5 s may still be kept, or may fail when the journal stops, which is logged.
- **Off.** There is no receipt and no wait for one, and prompts, replies and the parameters of intents are what they were. The journal opens early all the same, so it gains the rows of the start, and their tokens count for the hourly limit named above. The scheduled check stops before the journal.

**A profile may turn receipts on with the loop off.** The manifest of the settings said that this one requires `proactive_cognitive.enabled`, and the profile loader and `scripts/check_config_profiles.py` refuse a configuration that breaks such a rule. The rule goes, for this setting only (D-1; T-1: `test_a_profile_may_keep_receipts_while_the_loop_is_off`).

### 2.6 Cancellation

A turn is cancelled as a matter of course: its time to live runs out, the Captain stops the agent, the ship stops. The receipt is written in the `finally` of the cycle, in a task that the turn owns, and `await_result_task` (BF-1180) lets the cancellation through only after the write is done. So a turn that is cancelled while the writer is there is not kept from its receipt, and the cancellation goes on (T-1: `test_a_cancelled_turn_keeps_its_receipt`, for a cancellation during the think and one between the INSERT and its commit).

**Whether the cause has a row depends on when.** A cycle that is cancelled while its lifecycle runs has none in `cycle_causes`: AD-1393 decided that, and this slice leaves it. Such a receipt says what was given and not what set it off. The cause is written before the receipt, so a cycle that is cancelled later, in the write of its receipt, can have its cause as well (section 2.5). The test finds no cause in its first case and one in its second.

**The stop of the ship waits up to 5 s for the writes that are under way.** The writer keeps the tasks of its writes, and `drain` waits for them, at most `DRAIN_SECONDS` (5 s, as in the bus's own wait). `shutdown` calls it after it took the writer off the runtime. From then on no cycle can add a write: a cycle looks the writer up and hands it the row without an await in between, and the proactive loop, which holds the writer itself, was stopped earlier and uses `record`. So `drain` needs no state "stopped" and no second answer for a late caller. It covers whoever started the turn, a chat, a group chat, a peer or a check (T-1: `test_a_receipt_that_is_being_written_is_kept_by_the_stop`). A write that takes longer ends this wait and is left alone (T-1: `test_the_drain_waits_only_so_long_for_a_write_that_hangs`): it may still be kept, or may fail when the journal stops, with the warning of a failed write.

**This is no limit for the stop, and no text may say that it is.** Two waits beside it have none of their own: the one for a turn that the stop cancels, which finishes the write of its receipt first, and `CognitiveJournal.stop`, which waits for the SQL that is under way. `shutdown` awaited the scheduled check and the journal without a limit before this slice too. How long a write can take was not measured. The journal's connection is made without a timeout of its own, so the library's default for a lock holds (5 s for one try, by its documentation); a disk that does not answer can take longer.

### 2.7 What it costs

| | On, for each think outside the loop | Off |
|---|---|---|
| Writes | one INSERT and its commit (T-1: `test_a_receipt_costs_a_turn_one_write_and_nothing_when_off`, which compares the statements of both arms) | none (the same test) |
| Reads, model calls | none, also where decisions are kept (section 2.4) | none |
| Time | the write is awaited before the reply goes back. Not measured | small work without an await, a clock, a log line or a write (by reading): at the end of a cycle one attribute and its type; in the router a flag for each event and for each thread, and an empty dictionary for each notice; in the chat two counts of a list that is there, and a call that returns an empty dictionary; in a group chat the same for each round, and an empty update for each member; in `perceive` one look for the note |
| Size | one row; AD-1454's `test_a_receipt_stays_small` holds the average of three such rows under 600 bytes | none |
| The intent | one parameter of four values, where a cut is made | none |
| The stop of the ship | one wait of up to 5 s, and only while a receipt is being written; besides, a turn that the stop cancels finishes the write of its receipt first, and that has no limit of its own (section 2.6) | no wait for a receipt |
| The start | the journal opens earlier, with the same statements; a think of the start writes its journal rows, which were lost before, and its receipt | the same, without the receipt |
| The hourly token limit, where one is set | the model calls of the start count (section 2.5) | the same |
| Retention | the table's own: 14 days of operation and a cap on rows | |

### 2.8 Erasure and sovereignty

A receipt holds the agent's id, a cycle id, times, counts, flags and set words, and no title, text, author, thread id or post id. So an erase has nothing to take from it (T-1: the chain test of section 2.3, which erases the thread after the think). No crew tool reads the table (section 14).

### 2.9 Rejected, each heavier than the issue needs

- A writer for each path: nine places instead of one, and a tenth start would be forgotten.
- A receipt written before the think: its outcome is not known then, and a second write would be needed.
- A row for the trigger beside the row for the thread: `cycle_causes` has it.
- A column for the thread's id: section 2.3.
- A second setting: section 2.5.
- A count of what the browser did not send: a second read of the store for each chat. The receipt says "not known".
- A scheduler that knows of receipts and waits for the writer: a new argument and a new state of its own, for one producer of five.
- A stopped journal that tells its writers that it stopped: a new answer for each of its methods. The writer that is taken away first says the same.
- A list in memory of the receipts that come before the journal: a bound, a second life of the writer, and the same again for the causes, which the writer does not write. It also keeps the loss of the model calls. The journal that opens first needs none of it.
- The writer published at the place where the journal opened, and the stored tasks started after it: that covers one producer more, and leaves the vitals monitor, a peer and the scheduled check.
- The limit of the start, only described: the think of a medical alert is ordinary, and the issue says "every think".
- A `stop` of the writer with a state "stopped": section 2.6 says why the order alone is enough.
- A stop of the ship that lets no turn begin and waits for each one: it belongs to no slice of receipts.
- A journal that opens early only while receipts are on: two orders of the start, each with tests of its own, and with receipts off the hourly token limit would go on counting too little.
- A limit for the whole stop, or for each wait in it: #2325 asks for none, and the stop had none before. The test of a disk that does not answer would only pin that there is none.

## 3. Implementation

In the commands, `PY` is `d:/ProbOS/.venv/Scripts/python.exe`. The venv's editable install points at `D:\ProbOS\src`, so every run first sets `$env:PYTHONPATH` to the candidate's own `src`.

**Two commits.** C1: this contract, S-1 to S-15, D-1, T-1, T-2, T-3 and the two generated documents, subject `AD-1457: each other think leaves a receipt of what came with it (#2325)`. C2: `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`. Bodies end `Refs #2325.`

**Generated documents of C1, each once, in this order, after the blocks are applied and the new files are staged; then stage both:**

1. `PY scripts/gen_config_reference.py`. Expected: the changed text of `perception_receipts_enabled`, and no new row.
2. `PY scripts/check_config_facade.py --update-baseline`. Expected: digests only, because one description changes. No count moves.

**The manifest `docs/development/config-profiles.yaml` is edited by hand (D-1), and no command writes it here.** `scripts/check_config_profiles.py --update-baseline` writes only its list of settings without a class, which does not change. Neither generator above reads the manifest (searched in both scripts), so the dependency that D-1 takes out moves no generated document. `PY scripts/check_config_profiles.py --check` must pass.

Anything else in one of the two diffs is a stop. **No store document changes:** this slice adds no SQL, no column and no table. `PY scripts/check_store_traces.py --check` must pass without a new report.

**The text that AD-1454 and this contract both edit.** AD-1454 is in the base. If its text is changed again there, only the block named here needs its SEARCH text again.

| Block here | File, line of the merged head | AD-1454's block | What changes |
|---|---|---|---|
| S-2.1 to S-2.7 | `src/probos/cognitive/perception_receipts.py`, whole | S-3, the new file | two more methods of the writer, and what they need |
| S-5.2 | `src/probos/startup/finalize.py` `:4938` | S-6.3 | the loop takes the writer that is on the runtime |
| S-5.4 | the same file, `:4590-4591` | S-6.2 | a log line, and a public function after it |
| S-6.1 | `src/probos/config.py` `:3305-3307` | S-5.2 | the description |
| S-7.1, S-7.2 | `src/probos/routers/journal.py` `:130`, `:136` | S-7.2 | the docstring |
| S-8.1 | `src/probos/cognitive/journal.py` `:295` | S-1.1 | a comment |
| D-1 | `docs/development/config-profiles.yaml` `:191-199` | D-1 | the evidence text and the dependency |
| T-2 | `tests/test_ad1454_perception_receipts.py` `:670` | T-1, the new file | one expected argument |

The other blocks (S-3, S-4, S-5.1, S-5.3, S-9 to S-15, T-3) stand on text that AD-1454 does not change. AD-1451 changed `cognitive_agent.py` and `runtime.py`, and AD-1455 and AD-1456 changed `src/probos/cognitive/storage_declarations.py`, in other places; their text is in the base.

**Hard stops (to the Architect):** a SEARCH that does not match exactly once; a case that differs from section 5; an existing test outside T-2 and T-3 that needs a change to pass; an import cycle; a change in a generated document that this section does not name.

### S-1: new file `src/probos/cognitive/view_note.py`

```python
"""AD-1457 (#2325): what the sender of a turn says about the view that it hands on: two counts, a time and a flag.

A Ward Room notice carries the last replies of its thread, and a chat turn the last entries of its history. What was left
out is known only where the cut is made, and the receipt is written where the think ends (``perception_receipts``). The
note goes from the one to the other in the intent's parameters. It is there only while receipts are on, and it holds no
text and no id. ``CognitiveAgent.perceive`` takes it out of what the turn thinks about (``without_note``), so that no
prompt and no key of a kept decision changes with it.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Final

#: The parameter of an intent that carries the note.
VIEW_NOTE_PARAM: Final = "_view_note"


@dataclass(frozen=True)
class ViewNote:
    """What was handed on of a thread or a history. ``at_limit`` is None when the sender cannot say."""

    shown: int
    left_out: int
    read_at: float
    at_limit: bool | None

    def as_param(self) -> dict[str, Any]:
        """The note as one parameter of an intent, in values that JSON can carry."""
        return {VIEW_NOTE_PARAM: asdict(self)}

    @classmethod
    def from_params(cls, params: object) -> ViewNote | None:
        """The note in ``params``, or None when there is none or a value of it is not of its type."""
        raw = params.get(VIEW_NOTE_PARAM) if type(params) is dict else None
        if type(raw) is not dict:
            return None
        shown, left_out = raw.get("shown"), raw.get("left_out")
        read_at, at_limit = raw.get("read_at"), raw.get("at_limit")
        if type(shown) is not int or type(left_out) is not int or min(shown, left_out) < 0:
            return None
        if type(read_at) is not float or not math.isfinite(read_at):
            return None
        if at_limit is not None and type(at_limit) is not bool:
            return None
        return cls(shown, left_out, read_at, at_limit)


def without_note(params: Any) -> Any:
    """The parameters of an intent without the note: the same object when it has none, else a copy."""
    if type(params) is not dict or VIEW_NOTE_PARAM not in params:
        return params
    return {name: value for name, value in params.items() if name != VIEW_NOTE_PARAM}
```

### S-2: `src/probos/cognitive/perception_receipts.py` (7 blocks; all stand on AD-1454's new file)

S-2.1, the module's text (base `:10-11`).

SEARCH:
```python
``at_limit`` says that the list was full. It changes no prompt.
"""
```
REPLACE:
```python
``at_limit`` says that the list was full. It changes no prompt.

AD-1457: each other think (the answer to a Ward Room notice, a direct message, a game's move) has one row, which
``record_turn`` writes where the agent's cycle ends. Its source is the ``thread`` or the ``history`` that came with it, or
``request`` when nothing did. What the agent adds itself (memories, orders, its own reads) is not named.

Such a think has its receipt if the runtime still has the writer when it ends: ``ProbOSRuntime.start`` sets the writer
before the first agent is made, and ``shutdown`` takes it away, waits up to ``DRAIN_SECONDS`` for the writes that are
under way (``drain``) and then stops the journal. A write that fails leaves no receipt and is logged. The cause of the
think is a row of its own, written before and without regard to the writer: a missing receipt says nothing about it.
"""
```

S-2.2, an import (base `:15`).

SEARCH:
```python
import logging
import time
from collections.abc import Callable, Mapping
```
REPLACE:
```python
import asyncio
import logging
import time
from collections.abc import Callable, Mapping
```

S-2.3, the other imports (base `:20-24`).

SEARCH:
```python
from probos.cognitive.ward_room_read_shadow import READ_THOUGHT, read_row

if TYPE_CHECKING:
    from probos.ward_room.unread import ReadUpTo
```
REPLACE:
```python
from probos.cognitive.view_note import ViewNote
from probos.cognitive.ward_room_read_shadow import READ_FAILED, READ_THOUGHT, read_row
from probos.execution.workspace_results import await_result_task

if TYPE_CHECKING:
    from probos.cognitive.cycle_cause import CycleCause
    from probos.types import IntentResult
    from probos.ward_room.unread import ReadUpTo
```

S-2.4, the bound of the wait, and the columns of a turn's row (base `:65`).

SEARCH:
```python
class ReceiptJournal(Protocol):
```
REPLACE:
```python
#: AD-1457: the longest that ``drain`` waits for the receipts that are being written, in seconds. It limits that one wait
#: and not the stop of the ship.
DRAIN_SECONDS: Final = 5.0


def _turn_values(cause: CycleCause, params: object, *, answered: bool) -> dict[str, Any]:
    """AD-1457: the columns of the one row of a think outside the proactive loop.

    ``left_out`` and ``at_limit`` are the sender's word (``ViewNote``). Without a note, or with one that does not fit the
    list that came, nothing is known of what was left out: 0 and None.
    """
    note = ViewNote.from_params(params)
    history = params.get("session_history") if type(params) is dict else None
    source, shown = "request", 1
    if cause.intent == "ward_room_notification" and note is not None:
        source, shown = "thread", note.shown
    elif cause.intent == "direct_message" and type(history) is list and history:
        source, shown = "history", len(history)
        if note is not None and note.shown != shown:  # the list was changed after the note was written
            note = None
    else:
        note = None
    behind = note.left_out if note is not None else 0
    return {
        "source": source,
        "read_up_to": note.read_at if note is not None else cause.intent_created_at or None,
        "items": shown + behind,
        "shown": shown if answered else 0,
        "left_out": behind if answered else 0,
        "at_limit": None if note is None or note.at_limit is None else int(note.at_limit),
    }


class ReceiptJournal(Protocol):
```

S-2.5, the class (base `:74`).

SEARCH:
```python
    """Writes the receipt of each proactive think."""
```
REPLACE:
```python
    """Writes the receipt of each think: ``record`` for the proactive loop, ``record_turn`` for every other cycle."""
```

S-2.6, the turn's receipt, and the two functions that the other components use (base `:109-113`).

SEARCH:
```python
        except Exception:
            log = logger.debug if self._failed else logger.warning
            self._failed = True
            log("AD-1454: the perception receipt of %s was not written; the think goes on", agent_id, exc_info=True)
        return shared
```
REPLACE:
```python
        except Exception:
            self._warn(agent_id)
        return shared

    async def record_turn(
        self,
        agent_id: str,
        *,
        cause: CycleCause,
        params: object,
        cycle_id: str,
        started_at: float,
        result: IntentResult | None,
    ) -> None:
        """AD-1457 (#2325): write the one row of a cycle that ended; a proactive think is left to ``record``.

        ``result`` is None when the cycle raised or was cancelled. An ``Exception`` of the write is contained, as in
        ``record``. A cancellation that lands here goes on only after the write is done.
        """
        if cause.intent == "proactive_think":
            return
        answered = result is not None and bool(result.success and result.result)
        write = self._write_turn(agent_id, cause, params, cycle_id, started_at, answered)
        task = asyncio.create_task(write, name="ad1457-turn-receipt")
        self._writes.add(task)
        task.add_done_callback(self._writes.discard)
        await await_result_task(task)

    async def drain(self) -> None:
        """AD-1457: wait for the turns' receipts that are being written, at most ``DRAIN_SECONDS``.

        ``shutdown`` calls it once the runtime no longer has the writer and before the journal stops. No turn adds a write
        then: a cycle looks the writer up and calls ``record_turn``, which adds the task, without an await in between. A
        write that takes longer is not cancelled: it may still be kept, or may fail when the journal stops, and is then
        logged as any other. This limits the one wait here; the stop of the journal waits for its SQL without a limit.
        """
        if self._writes:
            await asyncio.wait(self._writes, timeout=DRAIN_SECONDS)

    async def _write_turn(
        self, agent_id: str, cause: CycleCause, params: object, cycle_id: str, started_at: float, answered: bool,
    ) -> None:
        try:
            row = read_row(
                self._clock(), agent_id, "", READ_THOUGHT if answered else READ_FAILED, cycle_id=cycle_id,
                read_at=started_at, **_turn_values(cause, params, answered=answered),
            )
            if await self._journal.record_perception_receipts([row]) != 1:
                raise RuntimeError("the journal did not keep the row")
        except Exception:
            self._warn(agent_id)

    def _warn(self, agent_id: str) -> None:
        """Log the exception that is handled now: the first at WARNING, later ones at DEBUG."""
        log = logger.debug if self._failed else logger.warning
        self._failed = True
        log("AD-1454: the perception receipt of %s was not written; the think goes on", agent_id, exc_info=True)


def perception_receipts_of(runtime: object) -> PerceptionReceipts | None:
    """AD-1457: the runtime's writer, or None while receipts are off (a stand-in of another type is none)."""
    found = getattr(runtime, "perception_receipts", None)
    return found if isinstance(found, PerceptionReceipts) else None


def history_note(runtime: object, *, shown: int, left_out: int, at_limit: bool | None = None) -> dict[str, Any]:
    """AD-1457: the parameter that says how a history was cut just now, or nothing while receipts are off."""
    if perception_receipts_of(runtime) is None:
        return {}
    return ViewNote(shown=shown, left_out=left_out, read_at=time.time(), at_limit=at_limit).as_param()
```

S-2.7, the writes that are under way, in the constructor (base `:78-79`).

SEARCH:
```python
        self._clock = clock
        self._failed = False
```
REPLACE:
```python
        self._clock = clock
        self._failed = False
        self._writes: set[asyncio.Task[None]] = set()  # AD-1457: the turns' receipts that are being written, for ``drain``
```

### S-3: `src/probos/cognitive/cognitive_agent.py` (6 blocks)

S-3.1, the docstring of `_run_cycle_bound_lifecycle`, where it speaks of a cancellation (base `:8032-8033`).

SEARCH:
```python
        row, and nothing is awaited after the cancellation. A cancellation that lands while the row is being written
        still goes on and may leave that row, which is true of the cycle (the lifecycle had returned or raised). The
```
REPLACE:
```python
        row; with receipts off nothing is awaited after the cancellation. A cancellation that lands while the row is
        written still goes on and may leave that row, which is true of the cycle (the lifecycle had returned or raised). The
```

S-3.2, the end of that docstring (base `:8036`).

SEARCH:
```python
        injected getter or clock; nothing is bound then, no lifecycle runs, and the exception goes on.
```
REPLACE:
```python
        injected getter or clock; nothing is bound then, no lifecycle runs, and the exception goes on.

        AD-1457 (#2325): while ``runtime.perception_receipts`` is there, the cycle then leaves the receipt of what came
        with it, also after a raise or a cancellation, which goes on once that write is done. The journal and the writer
        are there before the first agent is made. The writer is looked up at the end, because the stop of the ship takes
        it away before the journal stops: a cycle that ends after that writes no receipt.
```

S-3.3, what the end needs, before the bind (base `:8039`).

SEARCH:
```python
        cause = classify_cause(intent)
```
REPLACE:
```python
        cause = classify_cause(intent)
        # AD-1457: imported at use, because it loads the Ward Room's package.
        from probos.cognitive.perception_receipts import perception_receipts_of

        result: IntentResult | None = None
```

S-3.4, the receipt (base `:8058-8060`).

SEARCH:
```python
            return result
        finally:
            unbind_cycle(token)
```
REPLACE:
```python
            return result
        finally:
            unbind_cycle(token)
            receipts = perception_receipts_of(getattr(self, "_runtime", None))
            if receipts is not None:  # AD-1457
                await receipts.record_turn(
                    self.id, cause=cause, params=getattr(intent, "params", None), cycle_id=cycle_id,
                    started_at=started_at, result=result,
                )
```

S-3.5, an import (base `:41`).

SEARCH:
```python
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
```
REPLACE:
```python
from probos.cognitive.cycle_cause import OUTCOME_ERROR, classify_cause, cycle_outcome, record_cycle_cause  # AD-1393 S1a
from probos.cognitive.view_note import without_note  # AD-1457
```

S-3.6, in `perceive`, where the observation is made from the intent (base `:3286-3287`).

SEARCH:
```python
                "intent": intent.intent,
                "params": intent.params,
```
REPLACE:
```python
                "intent": intent.intent,
                "params": without_note(intent.params),  # AD-1457: how a list was cut is for the receipt alone
```

### S-4: `src/probos/ward_room_router.py` (10 blocks)

S-4.1, an import (base `:18`).

SEARCH:
```python
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, observe_attention  # AD-1393 S3a
```
REPLACE:
```python
from probos.cognitive.crew_attention_shadow import ATTENTION_SEAM_WARD_ROOM, observe_attention  # AD-1393 S3a
from probos.cognitive.view_note import ViewNote
```

S-4.2, the class default, for a router that a test makes without its constructor (base `:96`).

SEARCH:
```python
    _read_shadow: "WardRoomReadShadow | None" = None
```
REPLACE:
```python
    _read_shadow: "WardRoomReadShadow | None" = None
    # AD-1457 (#2325): True while perception receipts are on: a notice then says how its thread was cut.
    _note_views: bool = False
```

S-4.3, the parameter (base `:116-117`).

SEARCH:
```python
        read_shadow: "WardRoomReadShadow | None" = None,
    ) -> None:
```
REPLACE:
```python
        read_shadow: "WardRoomReadShadow | None" = None,
        note_views: bool = False,
    ) -> None:
```

S-4.4 (base `:133`).

SEARCH:
```python
        self._read_shadow = read_shadow
```
REPLACE:
```python
        self._read_shadow = read_shadow
        self._note_views = note_views
```

S-4.5, the time before the thread is read, in either of the two places that read it (base `:524`).

SEARCH:
```python
        # --- Get channel info ---
```
REPLACE:
```python
        thread_read_at = time.time() if self._note_views else 0.0  # AD-1457: before either read of the thread
        # --- Get channel info ---
```

S-4.6 (base `:619-620`).

SEARCH:
```python
        thread_context = ""
        if thread_id:
```
REPLACE:
```python
        thread_context = ""
        view: ViewNote | None = None
        if thread_id:
```

S-4.7, the note (base `:637`).

SEARCH:
```python
                notice = earlier_replies_notice(len(recent_posts), total)
```
REPLACE:
```python
                if self._note_views:  # AD-1457: the opening and these replies are shown; each stored reply is counted
                    view = ViewNote(
                        shown=1 + len(recent_posts),
                        left_out=total - len(recent_posts),
                        read_at=thread_read_at,
                        at_limit=False if type(stored) is int else None,
                    )
                notice = earlier_replies_notice(len(recent_posts), total)
```

S-4.8, handed on (base `:700`).

SEARCH:
```python
                responder_cap=responder_cap,
```
REPLACE:
```python
                responder_cap=responder_cap, view=view,
```

S-4.9 (base `:713-714`).

SEARCH:
```python
        *, responder_cap: int = 0,
    ):
```
REPLACE:
```python
        *, responder_cap: int = 0, view: ViewNote | None = None,
    ):
```

S-4.10, into the notice (base `:819`).

SEARCH:
```python
                    "trigger_post_id": trigger_post_id,  # AD-1393 S1b (#1973)
```
REPLACE:
```python
                    "trigger_post_id": trigger_post_id,  # AD-1393 S1b (#1973)
                    **({} if view is None else view.as_param()),  # AD-1457
```

### S-5: `src/probos/startup/finalize.py` (4 blocks)

S-5.1, the writer that `start` put on the runtime, taken before the loop and outside its condition (base `:4848`).

SEARCH:
```python
    _ward_room_reads = _wire_ward_room_read_shadow(runtime=runtime, config=config)
```
REPLACE:
```python
    _ward_room_reads = _wire_ward_room_read_shadow(runtime=runtime, config=config)
    # AD-1457 (#2325): the writer that the runtime has since its journal is open (``publish_perception_receipts``). None
    # (the default setting) writes no receipt. The loop and the router below take the same one as the agents' cycles.
    from probos.cognitive.perception_receipts import perception_receipts_of

    _receipts = perception_receipts_of(runtime)
```

S-5.2 (base `:4938`; stands on AD-1454's S-6.3).

SEARCH:
```python
        proactive_loop.set_perception_receipts(_wire_perception_receipts(runtime=runtime, config=config))
```
REPLACE:
```python
        proactive_loop.set_perception_receipts(_receipts)
```

S-5.3, the router (base `:6139`).

SEARCH:
```python
            read_shadow=_ward_room_reads,  # AD-1438: None (the default setting) is told nothing
```
REPLACE:
```python
            read_shadow=_ward_room_reads,  # AD-1438: None (the default setting) is told nothing
            note_views=_receipts is not None,  # AD-1457: a notice then says how its thread was cut
```

S-5.4, the log line, and the function that `start` calls (base `:4590-4591`; stands on AD-1454's S-6.2).

SEARCH:
```python
    logger.info("AD-1454: each proactive think leaves a perception receipt (/api/journal/perception-receipts)")
    return PerceptionReceipts(journal=journal)
```
REPLACE:
```python
    logger.info("AD-1454: thinks leave perception receipts from now on (/api/journal/perception-receipts)")
    return PerceptionReceipts(journal=journal)


def publish_perception_receipts(*, runtime: Any, config: "SystemConfig") -> None:
    """AD-1457 (#2325): put the writer of receipts on the runtime, or None while the setting is off.

    ``ProbOSRuntime.start`` calls this right after it opened the journal and before it makes the first agent.
    ``shutdown`` takes the writer away and waits for the writes that are under way, at most ``DRAIN_SECONDS``, before it
    stops the journal. An agent's cycle, the chat routes, the proactive loop and the Ward Room's router take it from there.
    """
    runtime.perception_receipts = _wire_perception_receipts(runtime=runtime, config=config)
```

### S-6: `src/probos/config.py` (1 block)

S-6.1, the description (base `:3305-3307`; stands on AD-1454's S-5.2).

SEARCH:
```python
            "AD-1454: when on, each proactive think of a crew member leaves a receipt in the cognitive journal's "
            "ward_room_reads table: for the Ward Room, the bridge alerts and the system events, when each was read, "
            "whether the read failed, and how many items were shown and left out. Ids, times and counts, never text. "
```
REPLACE:
```python
            "AD-1454: when on, thinks of the agents leave receipts in the cognitive journal's ward_room_reads table. A "
            "proactive think has a row for the Ward Room, the bridge alerts and the system events: when each was read, "
            "whether the read failed, and how many items were shown and left out. AD-1457: a think outside the "
            "proactive loop (the answer to a Ward Room notice, a direct message, a game's move) has one row, for the "
            "thread or the history that came with it, or for the request alone. It has that row if the ship still has "
            "the writer of receipts when the think ends: the writer is there before the first agent is made, and the "
            "stop of the ship takes it away just before it stops the journal. A write that fails is logged and leaves "
            "none. Ids, times and counts, never text. "
```

### S-7: `src/probos/routers/journal.py` (2 blocks)

S-7.1 (base `:130`; stands on AD-1454's S-7.2).

SEARCH:
```python
    """AD-1454 (#2325): what each proactive think of the last ``hours`` (1 to 168, default 24) was given, newest first.
```
REPLACE:
```python
    """AD-1454 (#2325): the receipts of thinks of the last ``hours`` (1 to 168, default 24), newest first.
```

S-7.2 (base `:136`; stands on the same block).

SEARCH:
```python
    ``correlation_id`` of the journal's model calls.
```
REPLACE:
```python
    ``correlation_id`` of the journal's model calls.

    AD-1457: a think outside the proactive loop has one row. Its ``source`` is ``thread`` (a Ward Room notice: the opening
    and the last replies), ``history`` (a direct message or a chat) or ``request`` (nothing came with it). ``read_up_to``
    is then when that was read, or when the request was made, and ``read_at`` when the think began. ``left_out`` is 0 with
    a null ``at_limit`` when nobody counted what was left out. Memories and orders are not named.

    With receipts on, such a think has its receipt if the ship still has the writer of receipts when it ends: the writer
    is there before the first agent is made, and the stop of the ship takes it away just before it stops the journal. A
    write that fails leaves no receipt and is logged. What set a think off is a row of its own in ``cycle_causes`` under
    the same ``cycle_id``, written before and without regard to the writer. There is none when the think was cancelled
    while it ran, when it ended after the journal stopped, or when that write failed. So a missing receipt says nothing
    about the cause.
```

### S-8: `src/probos/cognitive/journal.py` (1 block)

S-8.1, a comment (base `:295`; stands on AD-1454's S-1.1).

SEARCH:
```python
# and one of three words; no text of a post, an alert or an event. ``start`` adds them to a new table and to an older one.
```
REPLACE:
```python
# and one of six words (AD-1457); no text of anything that was read. ``start`` adds them to a new table and an older one.
```

### S-9: `src/probos/routers/agents.py` (1 block)

S-9.1 (base `:3755-3756`).

SEARCH:
```python
        "session_history": req.history[-10:] if req.history else [],
    }
```
REPLACE:
```python
        "session_history": req.history[-10:] if req.history else [],
    }
    # AD-1457 (#2325): what this cut left out, for the receipt of the turn. What the browser did not send is not known.
    from probos.cognitive.perception_receipts import history_note

    _params.update(history_note(
        runtime, shown=min(10, len(req.history)), left_out=max(0, len(req.history) - 10),
    ))
```

### S-10: `src/probos/routers/thread_fanout.py` (4 blocks)

S-10.1, the store's limit gets a name (base `:74`).

SEARCH:
```python
_FANOUT_HISTORY_LIMIT = 20
```
REPLACE:
```python
_FANOUT_HISTORY_LIMIT = 20
# The most messages of a room that one read takes, as before AD-1457, which needs to know when the list was full.
_FANOUT_PRIOR_LIMIT = 1000
```

S-10.2 (base `:206-207`).

SEARCH:
```python
        prior = store.list_messages(thread_id, limit=1000, before=before)
    recent = prior[-_FANOUT_HISTORY_LIMIT:]
```
REPLACE:
```python
        prior = store.list_messages(thread_id, limit=_FANOUT_PRIOR_LIMIT, before=before)
    recent = prior[-_FANOUT_HISTORY_LIMIT:]
```

S-10.3, the note of the round (base `:604-608`).

SEARCH:
```python
    # on cascade rounds so the window includes the just-persisted replies.
    prior = store.list_messages(thread_id, limit=1000, before=before)
    session_history = _build_session_history(
        runtime, store, thread_id, before, prior=prior
    )
```
REPLACE:
```python
    # on cascade rounds so the window includes the just-persisted replies.
    prior = store.list_messages(thread_id, limit=_FANOUT_PRIOR_LIMIT, before=before)
    session_history = _build_session_history(
        runtime, store, thread_id, before, prior=prior
    )
    # AD-1457 (#2325): what the cut left out, for the receipt of each turn of this round.
    from probos.cognitive.perception_receipts import history_note

    _view = history_note(
        runtime, shown=len(session_history),
        left_out=len(prior) - len(session_history),
        at_limit=len(prior) >= _FANOUT_PRIOR_LIMIT,
    )
```

S-10.4 (base `:791-792`).

SEARCH:
```python
            "room_outputs": room_outputs,  # BF-651
        }
```
REPLACE:
```python
            "room_outputs": room_outputs,  # BF-651
        }
        params.update(_view)  # AD-1457
```

### S-11: `src/probos/runtime.py` (3 blocks)

S-11.1, the attribute (base `:1215`).

SEARCH:
```python
        self.cognitive_journal: CognitiveJournal | None = None
```
REPLACE:
```python
        self.cognitive_journal: CognitiveJournal | None = None
        self.perception_receipts: Any = None  # AD-1457: PerceptionReceipts | None, set once the journal is open
```

S-11.2, the journal and the writer, before the first agent (base `:2957-2959`). The journal is put on the runtime before it is started, so that a start that fails there stops it too.

SEARCH:
```python
        self.durable_events.bind_loop(self._dispatch_loop)

        # Phase 1b: NATS event bus (AD-637)
```
REPLACE:
```python
        self.durable_events.bind_loop(self._dispatch_loop)

        # AD-1457 (#2325): the cognitive journal (AD-431) opens before the first agent is made (Phase 2), and the writer
        # of receipts is set with it. A think during this start finds both, whoever sets it off: the vitals monitor, a
        # peer's request, a stored task, the crew's own check.
        if self.config.cognitive_journal.enabled:
            from probos.cognitive.journal import CognitiveJournal

            self.cognitive_journal = CognitiveJournal(db_path=str(self._data_dir / "cognitive_journal.db"))
            await self.cognitive_journal.start()
            logger.info("cognitive-journal started")
        from probos.startup.finalize import publish_perception_receipts

        publish_perception_receipts(runtime=self, config=self.config)

        # Phase 1b: NATS event bus (AD-637)
```

S-11.3, the old assignment goes: the result of that phase no longer carries the journal (S-13.2, S-14.2; base `:3600-3601`).

SEARCH:
```python
        self.tool_permission_store = comm.tool_permission_store
        self.cognitive_journal = comm.cognitive_journal
```
REPLACE:
```python
        self.tool_permission_store = comm.tool_permission_store
```

### S-12: `src/probos/startup/shutdown.py` (2 blocks)

S-12.1, the scheduler stops before the journal; then the writer goes, and its writes are waited for (base `:2078-2079`). The wait stands outside the guards `with steps(...)`: a test pins the whole list of their labels, and `drain` holds no call that raises by itself.

SEARCH:
```python
    # Stop Cognitive Journal (AD-431)
    if runtime.cognitive_journal:
```
REPLACE:
```python
    # Stop Drift Scheduler (AD-566c) -- before the qualification store and (AD-1457, #2325) before the journal: a check that
    # is cancelled within a crew member's turn still writes the receipt of that turn.
    drift_sched = getattr(runtime, "_drift_scheduler", None)
    if drift_sched is not None:
        with steps("drift scheduler stop", drift_sched):
            await drift_sched.stop()
        runtime._drift_scheduler = None

    # Stop Cognitive Journal (AD-431). The writer of receipts goes first (AD-1457): a turn that still runs finds none at
    # its end. Then the receipts that are being written are waited for: no queue holds a chat or a peer's request.
    from probos.cognitive.perception_receipts import perception_receipts_of

    receipts = perception_receipts_of(runtime)
    runtime.perception_receipts = None
    if receipts is not None:
        await receipts.drain()  # bounded, and it raises nothing of its own
    if runtime.cognitive_journal:
```

S-12.2, its old place (base `:2163-2169`). The comment line above it stays, and the new line goes on from it.

SEARCH:
```python
    drift_sched = getattr(runtime, "_drift_scheduler", None)
    if drift_sched is not None:
        with steps("drift scheduler stop", drift_sched):
            await drift_sched.stop()
        runtime._drift_scheduler = None

    # AD-628i: stop the drill calendar's store: the queued change-record rows are committed, then the
```
REPLACE:
```python
    # -- done further up (AD-1457), before the journal stops.

    # AD-628i: stop the drill calendar's store: the queued change-record rows are committed, then the
```

### S-13: `src/probos/startup/communication.py` (2 blocks)

S-13.1, the journal is no longer opened here; its prune loop starts where it did (base `:798-812`).

SEARCH:
```python
    # --- Cognitive Journal (AD-431) ---
    cognitive_journal = None
    if config.cognitive_journal.enabled:
        from probos.cognitive.journal import CognitiveJournal

        cognitive_journal = CognitiveJournal(
            db_path=str(data_dir / "cognitive_journal.db"),
        )
        await cognitive_journal.start()
        _journal_task = asyncio.create_task(
            journal_prune_loop_fn(), name="cognitive-journal-prune-loop"
        )
        if background_register is not None:
            background_register(_journal_task)
        logger.info("cognitive-journal started")
```
REPLACE:
```python
    # --- Cognitive Journal (AD-431): its prune loop. ``ProbOSRuntime.start`` opens it before the first agent (AD-1457) ---
    if config.cognitive_journal.enabled:
        _journal_task = asyncio.create_task(
            journal_prune_loop_fn(), name="cognitive-journal-prune-loop"
        )
        if background_register is not None:
            background_register(_journal_task)
```

S-13.2, the result no longer carries it (base `:1090-1091`).

SEARCH:
```python
        bridge_alerts=bridge_alerts,
        cognitive_journal=cognitive_journal,
```
REPLACE:
```python
        bridge_alerts=bridge_alerts,
```

### S-14: `src/probos/startup/results.py` (2 blocks)

S-14.1, the import for the type (base `:39-40`).

SEARCH:
```python
    from probos.cognitive.journal import CognitiveJournal
    from probos.knowledge.edges import SQLiteKnowledgeEdgeStore
```
REPLACE:
```python
    from probos.knowledge.edges import SQLiteKnowledgeEdgeStore
```

S-14.2, the field of `CommunicationResult` (base `:185-186`).

SEARCH:
```python
    cognitive_journal: "CognitiveJournal | None"
    knowledge_edges: "SQLiteKnowledgeEdgeStore | None"  # AD-687
```
REPLACE:
```python
    knowledge_edges: "SQLiteKnowledgeEdgeStore | None"  # AD-687
```

### S-15: `src/probos/cognitive/storage_declarations.py` (1 block)

S-15.1, who starts the journal's store (base `:100`).

SEARCH:
```python
        lifecycle_owner="probos.startup.communication.init_communication_services",
```
REPLACE:
```python
        lifecycle_owner="probos.runtime.ProbOSRuntime.start",
```

### D-1: `docs/development/config-profiles.yaml` (1 block, by hand)

Base `:191-199`; stands on AD-1454's D-1. The dependency on the loop goes: it was true of S1 alone. The loop is still what makes proactive thinks, and with it off there are none to record.

SEARCH:
```yaml
  evidence_to_promote: Not promotable by a test. Arming it keeps a record of what each crew member was
    shown in each proactive think. That is one write for each think and, where
    ward_room_read_positions is off, the reads and the write of that counter too. Whether the record
    is worth its size on the running ship is for the Captain, who reads it on issue 2325.
    tests/test_ad1454_perception_receipts.py shows that nothing is written and no prompt changes while
    it is off, and what each think leaves while it is on.
  external_dependency: null
  requires:
  - proactive_cognitive.enabled
```
REPLACE:
```yaml
  evidence_to_promote: Not promotable by a test. Arming it keeps a record of what each agent was given in
    each think that ends while the ship has the writer of receipts. The writer is there before the first
    agent is made, and the stop of the ship takes it away just before it stops the cognitive journal.
    That is one write for each think and, for a proactive think where ward_room_read_positions is off,
    the reads and the write of that counter too. Whether the record is worth its size on the running
    ship is for the Captain, who reads it on issue 2325. tests/test_ad1454_perception_receipts.py shows
    that no receipt is written and no prompt changes while it is off, and what each proactive think
    leaves while it is on. tests/test_ad1457_turn_receipts.py shows the same for thinks outside the
    proactive loop, also on a ship with proactive_cognitive.enabled off.
  external_dependency: null
  requires: []
```

### T-1: new file `tests/test_ad1457_turn_receipts.py`

```python
"""AD-1457 (#2325): each think outside the proactive loop leaves one receipt of what came with it, and no text in it.

Real objects: CognitiveJournal, CognitiveAgent.handle_intent, WardRoomService, WardRoomRouter, the chat route of an agent,
the group chat and the journal's route; one whole start and stop of the ship, a start that is broken off, with receipts on
and with them off, and the real stop on a bare runtime. The lifecycle of the agent is replaced by one that answers, so no
model runs.
"""

from __future__ import annotations

import ast
import asyncio
import functools
import inspect
import json
import logging
import re
import time
from collections import Counter
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import aiosqlite
import pytest
import yaml

from probos.cognitive import perception_receipts as receipts_module
from probos.cognitive.cognitive_agent import _DECISION_CACHES, CognitiveAgent
from probos.cognitive.journal import CognitiveJournal
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.sub_tasks.analyze import _build_thread_analysis_prompt
from probos.config import MemoryConfig, NatsConfig, SystemConfig
from probos.config_profiles import ProfileConflictError, load_profile
from probos.cycle_trace import current_cycle_id
from probos.mesh.intent import IntentBus
from probos.routers import thread_fanout
from probos.runtime import ProbOSRuntime
from probos.startup import finalize as finalize_module
from probos.startup import shutdown as shutdown_module
from probos.types import IntentMessage, IntentResult
from probos.ward_room_router import WardRoomRouter
from tests import test_bf864_decision_cache_key as cache_rig
from tests import test_bf1020_s4_notification_replies as notice_rig
from tests import test_temporal_context as prompt_rig
from tests.fixtures.runtime_lifecycle import BareRuntime
from tests.test_ad914_group_chat_fanout import _build_env
from tests.test_ad1393_s1a_cycle_causes import _AGENT, _agent, _intent, _wr
from tests.test_ad1454_perception_receipts import _committed, _receipts
from tests.test_api_profile import client, mock_agent, mock_runtime  # noqa: F401
from tests.test_bf1020_s4_notification_replies import (
    OPENING,
    TITLE,
    _crew,
    _notice_to_tucker,
    _replies,
    _stop_started_services,  # noqa: F401
)

WRITER = "probos.cognitive.perception_receipts"
SRC = Path(finalize_module.__file__).parents[1]
WRITTEN = 1_798_000_000.0
#: A sender's note as it stands in the parameters of an intent.
NOTE: dict[str, Any] = {"shown": 6, "left_out": 3, "read_at": 1_797_999_000.5, "at_limit": False}
HISTORY = [{"role": "captain", "text": f"turn {number}"} for number in range(4)]


@asynccontextmanager
async def _journal(tmp_path: Path) -> AsyncIterator[CognitiveJournal]:
    store = CognitiveJournal(db_path=str(tmp_path / "cognitive_journal.db"))
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _turn_on(runtime: Any, journal: Any, **clock: Any) -> None:
    """Put the writer on the runtime, as the startup does."""
    from probos.cognitive.perception_receipts import PerceptionReceipts

    runtime.perception_receipts = PerceptionReceipts(journal=journal, **clock)


def _dm(history: list[dict[str, str]], **note: Any) -> IntentMessage:
    """A direct message with a history; ``note`` holds what differs from NOTE, and without it there is none."""
    noted = {"_view_note": {**NOTE, **note}} if note else {}
    return _intent("direct_message", text="status?", session_history=history, **noted)


async def _turn(agent: Any, intent: IntentMessage, ending: Exception | tuple[bool, str] = (True, "Reported.")) -> Any:
    """One whole turn through ``handle_intent``; the lifecycle ends as ``ending`` says."""
    async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
        if isinstance(ending, Exception):
            raise ending
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=ending[0], result=ending[1])

    agent._handled_intents = {*agent._handled_intents, intent.intent}
    with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
        return await agent.handle_intent(intent)


async def _rows(journal: CognitiveJournal) -> list[dict[str, Any]]:
    cursor = await journal._db.execute("SELECT * FROM ward_room_reads ORDER BY rowid")
    return [dict(row) for row in await cursor.fetchall()]


async def _until(reached: asyncio.Event, turn: asyncio.Task[Any]) -> None:
    """Wait for the event, or for the turn's end, which then comes too early."""
    waiter = asyncio.create_task(reached.wait())
    try:
        await asyncio.wait({turn, waiter}, timeout=30, return_when=asyncio.FIRST_COMPLETED)
    finally:
        waiter.cancel()
    assert reached.is_set(), "the turn ended without the write of a receipt"


def _real_ship(data_dir: Path, monkeypatch: pytest.MonkeyPatch, *, receipts: bool = True) -> ProbOSRuntime:
    """A whole runtime, not started, with the proactive loop off. Its crew's own check is due at once."""
    monkeypatch.setenv("PROBOS_NATS_ENABLED", "false")
    monkeypatch.setenv("PROBOS_DATA_DIR", str(data_dir))  # for what does not take the runtime's data_dir
    monkeypatch.setattr(ProbOSRuntime, "is_cold_start", property(lambda self: False))  # a new crew is not checked
    config = SystemConfig()
    config.nats = NatsConfig()  # built now: SystemConfig's own default read the environment at its import
    config.memory = MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0)
    config.onboarding.naming_ceremony = False
    config.proactive_cognitive.enabled = False
    config.proactive_cognitive.perception_receipts_enabled = receipts
    config.qa.enabled = False
    config.archive.enabled = False  # an empty archive path is not under data_dir
    config.qualification.drift_check_auto_run = True
    config.qualification.drift_check_settle_seconds = 0.001
    config.qualification.drift_check_tiers = [1]
    config.qualification.test_timeout_seconds = 600.0
    assert config.nats.enabled is False, "premise: this start contacts no broker"
    return ProbOSRuntime(config=config, data_dir=data_dir, llm_client=MockLLMClient())


def _bare_ship(tmp_path: Path, agent: Any, journal: CognitiveJournal) -> Any:
    """The runtime double that the real shutdown runs on, with the journal, the writer and the agent."""
    config = SystemConfig(memory=MemoryConfig(shutdown_write_grace_s=0.0, shutdown_dispatch_grace_s=0.0))
    vessel: Any = BareRuntime(tmp_path / "data", config=config)
    vessel.cognitive_journal = journal
    vessel.cycle_registry = agent._runtime.cycle_registry
    _turn_on(vessel, journal)
    agent._runtime = vessel
    return vessel


async def _noticed(crew: SimpleNamespace, replies: int) -> Any:
    """A new thread with ``replies`` replies and then one of the Captain; returns the notice that Tucker gets."""
    thread = await crew.ward_room.create_thread(crew.channel.id, "captain", TITLE, OPENING, author_callsign="Captain")
    await _replies(crew, thread.id, replies)
    await crew.ward_room.create_post(thread.id, "captain", "Loop 1 again, please.", author_callsign="Captain")
    return await _notice_to_tucker(crew)


@pytest.mark.parametrize(("intent", "source", "counts", "at_limit", "noted"), [
    pytest.param(_wr(is_captain=True, _view_note=NOTE), "thread", (9, 6, 3), 0, True, id="notice"),
    pytest.param(_wr(is_captain=True), "request", (1, 1, 0), None, False, id="notice-without-a-note"),
    pytest.param(
        _dm(HISTORY, shown=4, left_out=15, at_limit=None), "history", (19, 4, 15), None, True, id="direct-message",
    ),
    pytest.param(_dm(HISTORY, shown=4, left_out=16, at_limit=True), "history", (20, 4, 16), 1, True, id="list-full"),
    pytest.param(_dm(HISTORY), "history", (4, 4, 0), None, False, id="direct-message-without-a-note"),
    pytest.param(_dm(HISTORY, shown=2), "history", (4, 4, 0), None, False, id="history-that-grew"),
    pytest.param(_dm([], shown=0, left_out=0), "request", (1, 1, 0), None, False, id="first-message"),
    pytest.param(
        _intent("move_required", game_id="g1", thread_id="thread-game"), "request", (1, 1, 0), None, False,
        id="game-move",
    ),
    pytest.param(_intent("design_feature", feature="a gauge"), "request", (1, 1, 0), None, False, id="other-request"),
    pytest.param(
        _wr(is_captain=True, _view_note={**NOTE, "shown": "6"}), "request", (1, 1, 0), None, False,
        id="malformed-note",
    ),
])
async def test_a_turn_writes_one_row_that_says_what_it_was_given(
    tmp_path: Path, intent: IntentMessage, source: str, counts: tuple[int, int, int], at_limit: int | None, noted: bool,
) -> None:
    """Every column. The cycle and its start are those of the row that says why the cycle ran (AD-1393)."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal, clock=lambda: WRITTEN)
        result = await _turn(agent, intent)
        (row,) = await _rows(journal)
        cursor = await journal._db.execute("SELECT * FROM cycle_causes")
        (cause,) = [dict(found) for found in await cursor.fetchall()]
        items, shown, left_out = counts
        assert row == {
            "at": WRITTEN, "agent_id": _AGENT, "channel_id": "", "outcome": "thought", "items": items, "shown": shown,
            "left_out": left_out, "pushed": 0, "missed": 0, "recovered": 0, "source": source,
            "cycle_id": result.metadata["correlation_id"], "read_at": cause["started_at"],
            "read_up_to": NOTE["read_at"] if noted else intent.created_at.timestamp(), "read_failed": 0,
            "at_limit": at_limit,
        }
        assert row["cycle_id"] == cause["cycle_id"] and row["cycle_id"]


async def test_a_proactive_think_is_left_to_the_loop(tmp_path: Path) -> None:
    """AD-1454 writes its rows after the gather; here there would be a second receipt for one think."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        await _turn(agent, _intent("proactive_think", duty=None))
        assert await _rows(journal) == []


def test_every_start_of_a_think_passes_the_seam_that_writes_the_receipt() -> None:
    """Each call of the lifecycle in the whole source, and the one place that starts a proactive think.

    ``_run_recreation_turn`` calls the lifecycle again, and only the lifecycle calls it: it runs inside a bound cycle.
    A new row here is a think that starts outside the seam, and then it leaves no receipt.
    """
    names = {"_run_cycle_bound_lifecycle", "_run_cognitive_lifecycle", "_run_recreation_turn"}
    found: Counter[tuple[str, str, str]] = Counter()
    proactive: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        place = path.relative_to(SRC).as_posix()
        if re.search(r'\bintent="proactive_think"', text):
            proactive.add(place)
        if not any(name in text for name in names):
            continue
        for owner in ast.walk(ast.parse(text)):
            if isinstance(owner, ast.FunctionDef | ast.AsyncFunctionDef):
                for node in ast.walk(owner):
                    if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in names:
                        found[place, owner.name, node.func.attr] += 1
    agent = "cognitive/cognitive_agent.py"
    assert found == {
        (agent, "_handle_admitted_intent", "_run_cycle_bound_lifecycle"): 2,
        (agent, "_run_cycle_bound_lifecycle", "_run_cognitive_lifecycle"): 1,
        (agent, "_run_cognitive_lifecycle", "_run_recreation_turn"): 1,
        (agent, "_run_recreation_turn", "_run_cognitive_lifecycle"): 1,
    }
    assert proactive == {"proactive.py"}


@pytest.mark.parametrize(("ending", "expected"), [
    pytest.param((True, "[NO_RESPONSE]"), ("thought", 9, 6, 3), id="no-response"),
    pytest.param((True, ""), ("failed", 9, 0, 0), id="no-text"),
    pytest.param((False, "Reported."), ("failed", 9, 0, 0), id="not-a-success"),
    pytest.param(ValueError("the think broke"), ("failed", 9, 0, 0), id="raises"),
])
async def test_a_turn_without_an_answer_was_shown_nothing(
    tmp_path: Path, ending: Exception | tuple[bool, str], expected: tuple[str, int, int, int],
) -> None:
    """[NO_RESPONSE] is an answer: the agent read the thread and kept silent. An exception goes on to the caller."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        turn = _turn(agent, _wr(is_captain=True, _view_note=NOTE), ending)
        if isinstance(ending, Exception):
            with pytest.raises(ValueError, match="the think broke"):
                await turn
        else:
            await turn
        (row,) = await _rows(journal)
        assert (row["outcome"], row["items"], row["shown"], row["left_out"]) == expected


@pytest.mark.parametrize(("when", "expected"), [
    pytest.param("while-it-runs", ("failed", 9, 0, 0), id="while-it-runs"),
    pytest.param("in-the-write", ("thought", 9, 6, 1), id="in-the-write"),
])
async def test_a_cancelled_turn_keeps_its_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, when: str, expected: tuple[str, int, int, int],
) -> None:
    """The turn is cancelled during the think, or between the receipt's INSERT and its commit (the second commit of a
    turn; the first is the cause's). The cancellation still ends the turn, and a second connection sees the row. The last
    number is the count of causes: the earlier cancellation leaves none (AD-1393), the later one came after it."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        reached, go = asyncio.Event(), asyncio.Event()
        commit = journal._db.commit
        commits: list[int] = []

        async def _held_commit() -> None:
            commits.append(1)
            if when == "in-the-write" and len(commits) == 2:
                reached.set()
                await go.wait()
            await commit()

        async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
            if when == "while-it-runs":
                reached.set()
                await asyncio.Event().wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

        monkeypatch.setattr(journal._db, "commit", _held_commit)
        with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
            task = asyncio.create_task(agent.handle_intent(_wr(is_captain=True, _view_note=NOTE)))
            waiter = asyncio.create_task(reached.wait())
            try:
                await asyncio.wait({task, waiter}, timeout=30, return_when=asyncio.FIRST_COMPLETED)
                assert reached.is_set(), "the turn ended without the write of a receipt"
                task.cancel()
                if when == "in-the-write":
                    for _ in range(20):  # the cancellation lands while the commit waits
                        await asyncio.sleep(0)
                    assert not task.done(), "the turn did not wait for the receipt"
            finally:
                go.set()
                waiter.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        cursor = await journal._db.execute("SELECT cycle_id FROM cycle_causes")
        causes = len(list(await cursor.fetchall()))
        found = [(row["outcome"], row["items"], row["shown"], causes) for row in await _committed(tmp_path)]
        assert found == [expected]


@pytest.mark.parametrize(("receipts_on", "receipt"), [
    pytest.param(True, ("request", "thought"), id="receipts-on"),
    pytest.param(False, None, id="receipts-off"),
])
async def test_a_think_while_the_fleet_is_built_is_in_the_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, receipts_on: bool, receipt: tuple[str, str] | None,
) -> None:
    """The order of the start, without a clock. The real start waits at the pool of the Diagnostician, the first agent that
    the vitals monitor can call, until one whole answer to an alert has ended. Then the start is broken off, so nothing
    that comes later in it can have written the rows. The cause is there with receipts on and off, the receipt only with
    them on."""
    data_dir = tmp_path / "data"
    vessel = _real_ship(data_dir, monkeypatch, receipts=receipts_on)

    async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any, **_named: Any) -> IntentResult:
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    make_pool = vessel.create_pool
    answers: list[IntentResult] = []

    async def _create_pool(name: str, *rest: Any, **named: Any) -> Any:
        pool = await make_pool(name, *rest, **named)
        if name == "medical_diagnostician":
            alert = IntentMessage(intent="medical_alert", params={"severity": "warning", "metric": "pool_health"})
            answers.extend(await vessel.intent_bus.broadcast(alert, timeout=60))
            raise RuntimeError("the start ends here")
        return pool

    monkeypatch.setattr(CognitiveAgent, "_run_cognitive_lifecycle", _lifecycle)
    monkeypatch.setattr(vessel, "create_pool", _create_pool)
    with pytest.raises(RuntimeError, match="the start ends here"):
        await vessel.start()  # a start that fails stops what it had started
    assert [answer.result for answer in answers] == ["Reported."], "premise: one member answered the alert"
    cycle = answers[0].metadata["correlation_id"]
    assert (data_dir / "cognitive_journal.db").exists(), "the journal was not open while the fleet was built"
    receipts = {row["cycle_id"]: (row["source"], row["outcome"]) for row in await _committed(data_dir)}
    async with aiosqlite.connect(data_dir / "cognitive_journal.db") as other:
        cursor = await other.execute("SELECT cycle_id, intent FROM cycle_causes")
        causes = {row[0]: row[1] for row in await cursor.fetchall()}
    assert causes.get(cycle) == "medical_alert"
    assert receipts.get(cycle) == receipt


async def test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """A whole start and stop. The second turn of the scheduled check waits until the stop cancels it, so the stop cannot
    come before it. Both turns leave a receipt, and the stop logs no failed write. Of the start this says nothing: the
    settling time only makes the check due at once."""
    data_dir = tmp_path / "data"
    lifecycle = CognitiveAgent._run_cognitive_lifecycle
    turns: list[str | None] = []
    second = asyncio.Event()

    async def _lifecycle(self: Any, intent: IntentMessage, *rest: Any, **named: Any) -> IntentResult | None:
        if not intent.params.get("_qualification_test"):
            return await lifecycle(self, intent, *rest, **named)
        turns.append(current_cycle_id())
        if len(turns) > 1:
            second.set()
            await asyncio.Event().wait()
        return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

    monkeypatch.setattr(CognitiveAgent, "_run_cognitive_lifecycle", _lifecycle)
    vessel = _real_ship(data_dir, monkeypatch)
    try:
        await vessel.start()
        await asyncio.wait_for(second.wait(), timeout=90)
    finally:
        await vessel.stop()
    rows = {row["cycle_id"]: (row["source"], row["outcome"]) for row in await _committed(data_dir)}
    assert [rows.get(turn) for turn in turns[:2]] == [("request", "thought"), ("request", "failed")]
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


@pytest.mark.parametrize(("ends", "expected"), [
    pytest.param("after-the-journal", [], id="after-the-journal"),
    pytest.param("before-the-journal", ["direct_message"], id="before-the-journal"),
])
async def test_a_turn_that_outlives_the_writer_logs_no_failed_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, ends: str, expected: list[str],
) -> None:
    """The real shutdown, while a turn that it does not know still runs: the turn then ends with its answer. It has no
    receipt, and that is not logged as a write that failed. The stop takes the writer away first and the journal later: a
    turn that ends in between can still have its cause, so a missing receipt says nothing about the cause."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        vessel = _bare_ship(tmp_path, agent, journal)
        begun, go = asyncio.Event(), asyncio.Event()
        stop = journal.stop
        between: list[tuple[bool, bool]] = []

        async def _lifecycle(self: Any, intent: IntentMessage, *_rest: Any) -> IntentResult:
            begun.set()
            await go.wait()
            return IntentResult(intent_id=intent.id, agent_id=self.id, success=True, result="Reported.")

        async def _stop() -> None:
            """The stop has come to the journal: the turn ends now, and only then the journal stops. What is noted here
            is asserted below, because the stop may contain what its steps raise."""
            go.set()
            await asyncio.wait({task}, timeout=30)
            between.append((vessel.perception_receipts is None, task.done()))
            await stop()

        if ends == "before-the-journal":
            monkeypatch.setattr(journal, "stop", _stop)
        agent._handled_intents = {*agent._handled_intents, "direct_message"}
        with patch.object(type(agent), "_run_cognitive_lifecycle", _lifecycle):
            task = asyncio.create_task(agent.handle_intent(_dm(HISTORY)))
            try:
                await asyncio.wait_for(begun.wait(), timeout=30)
                await shutdown_module.shutdown(vessel, reason="test")
                assert vessel.cognitive_journal is None, "premise: the journal was stopped"
            finally:
                go.set()
                result = await task
        if ends == "before-the-journal":
            assert between == [(True, True)], "the turn did not end between the writer and the journal"
    assert result.result == "Reported."
    assert await _committed(tmp_path) == []
    async with aiosqlite.connect(tmp_path / "cognitive_journal.db") as other:
        cursor = await other.execute("SELECT intent FROM cycle_causes")
        assert [row[0] for row in await cursor.fetchall()] == expected
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


async def test_a_receipt_that_is_being_written_is_kept_by_the_stop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any,
) -> None:
    """The real shutdown, while a chat turn that no queue holds is between its receipt's INSERT and the commit (the second
    commit of the turn; the first is the cause's). The stop waits for it and stops the journal after it."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        vessel = _bare_ship(tmp_path, agent, journal)
        writing, go, stopping = asyncio.Event(), asyncio.Event(), asyncio.Event()
        order: list[str] = []
        commits: list[int] = []
        commit, drain, stop = journal._db.commit, vessel.perception_receipts.drain, journal.stop

        async def _held_commit() -> None:
            commits.append(1)
            held = len(commits) == 2
            if held:
                writing.set()
                await go.wait()
            await commit()
            if held:
                order.append("receipt")

        async def _drain() -> None:
            order.append("drain")
            stopping.set()
            await drain()

        async def _stop() -> None:
            order.append("journal")
            stopping.set()
            await stop()

        monkeypatch.setattr(journal._db, "commit", _held_commit)
        monkeypatch.setattr(vessel.perception_receipts, "drain", _drain)
        monkeypatch.setattr(journal, "stop", _stop)
        turn = asyncio.create_task(_turn(agent, _dm(HISTORY)))
        ending: asyncio.Task[None] | None = None
        try:
            await _until(writing, turn)
            ending = asyncio.create_task(shutdown_module.shutdown(vessel, reason="test"))
            await asyncio.wait_for(stopping.wait(), timeout=30)
            for _ in range(20):  # a stop that does not wait comes to the journal in these
                await asyncio.sleep(0)
            assert order == ["drain"], "the stop did not wait for the receipt"
        finally:
            go.set()
            result = await turn
            if ending is not None:
                await ending
        assert order == ["drain", "receipt", "journal"]
    assert result.result == "Reported."
    assert [(row["source"], row["outcome"]) for row in await _committed(tmp_path)] == [("history", "thought")]
    assert [record.getMessage() for record in caplog.records if record.name == WRITER] == []


async def test_the_drain_waits_only_so_long_for_a_write_that_hangs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A journal that does not answer. ``drain`` ends at its limit and leaves the write alone, which then still ends; a
    write that ended is not waited for again. This is the limit of ``drain`` and not one of the ship's stop."""
    monkeypatch.setattr(receipts_module, "DRAIN_SECONDS", 0.01)
    writing, go = asyncio.Event(), asyncio.Event()

    async def _hangs(rows: list[dict[str, Any]]) -> int:
        writing.set()
        await go.wait()
        return len(rows)

    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, SimpleNamespace(record_perception_receipts=_hangs))
        writer = agent._runtime.perception_receipts
        turn = asyncio.create_task(_turn(agent, _dm(HISTORY)))
        try:
            await _until(writing, turn)
            await asyncio.wait_for(writer.drain(), timeout=10)
            assert not turn.done(), "premise: the write still hangs"
        finally:
            go.set()
            result = await turn
        assert result.result == "Reported."
        assert writer._writes == set()


async def test_a_receipt_costs_a_turn_one_write_and_nothing_when_off(tmp_path: Path) -> None:
    """The statements that one direct message sends to the journal, off and then on."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        sent: list[str] = []
        await journal._db.set_trace_callback(sent.append)
        counts: list[Counter[str]] = []
        in_table: list[int] = []
        for on in (False, True):
            if on:
                _turn_on(agent._runtime, journal)
            sent.clear()
            await _turn(agent, _dm(HISTORY, shown=4))
            counts.append(Counter(text.split()[0] for text in sent))
            in_table.append(sum("ward_room_reads" in text for text in sent))
        off, on_counts = counts
        assert off["INSERT"] == 1, "premise: the cause of the cycle is written in both arms"
        assert on_counts - off == Counter(BEGIN=1, INSERT=1, COMMIT=1)
        assert off - on_counts == Counter()
        assert in_table == [0, 1]


async def test_a_stand_in_for_the_writer_is_not_called(tmp_path: Path) -> None:
    """Many tests give an agent a mock for its runtime, and each attribute of a mock is there."""
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        stand_in = agent._runtime.perception_receipts = MagicMock()
        result = await _turn(agent, _wr(is_captain=True, _view_note=NOTE))
        assert result.result == "Reported."
        assert stand_in.mock_calls == [] and await _rows(journal) == []


@pytest.mark.parametrize("failure", ["raises", "kept-nothing"])
async def test_a_receipt_that_cannot_be_written_changes_no_turn_and_warns_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, failure: str,
) -> None:
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        _turn_on(agent._runtime, journal)
        broken = AsyncMock(side_effect=RuntimeError("no store")) if failure == "raises" else AsyncMock(return_value=0)
        monkeypatch.setattr(journal, "record_perception_receipts", broken)
        with caplog.at_level(logging.DEBUG, logger=WRITER):
            results = [await _turn(agent, _dm(HISTORY)) for _ in range(2)]
        assert [result.result for result in results] == ["Reported.", "Reported."]
        assert [record.levelno for record in caplog.records if record.name == WRITER] == [logging.WARNING, logging.DEBUG]


@pytest.mark.parametrize(("replies", "shown", "left_out"), [
    pytest.param(0, 2, 0, id="whole-thread"),
    pytest.param(7, 6, 3, id="long-thread"),
])
async def test_a_notice_says_what_it_shows_of_its_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, replies: int, shown: int, left_out: int,
) -> None:
    """The opening and at most five replies are shown. The Captain's reply comes after ``replies`` others."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    before = time.time()
    notice = await _noticed(crew, replies)
    note = dict(notice.params["_view_note"])
    assert before <= note.pop("read_at") <= time.time()
    assert note == {"shown": shown, "left_out": left_out, "at_limit": False}


async def test_off_a_notice_is_what_it_was(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Two threads of the same length, the second with the notes on: one parameter more, and the same line in the text."""
    crew = await _crew(tmp_path, monkeypatch)
    off = await _noticed(crew, 7)
    crew.router._note_views = True
    on = await _noticed(crew, 7)
    assert "_view_note" not in off.params
    assert set(on.params) == {*off.params, "_view_note"}
    assert on.context.split("\n")[2] == off.context.split("\n")[2]


async def test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole chain: the router's notice, the queue's JSON, the agent's turn, the journal, the route, and the Captain's
    erase of the thread. The report of #2311 does not count the row."""
    monkeypatch.setattr(notice_rig, "WardRoomRouter", functools.partial(WardRoomRouter, note_views=True))
    crew = await _crew(tmp_path, monkeypatch)
    notice = await _noticed(crew, 7)
    received = IntentBus._deserialize_intent(json.loads(json.dumps(IntentBus._serialize_intent(notice))))
    async with _journal(tmp_path) as journal:
        agent = _agent(journal)
        agent.id = crew.tucker.id
        _turn_on(agent._runtime, journal, clock=lambda: time.time() - 1)
        result = await _turn(agent, received)
        vessel = SimpleNamespace(cognitive_journal=journal, config=SystemConfig())
        body = (await _receipts(vessel)).json()
        (row,) = body["receipts"]
        assert (row["agent_id"], row["cycle_id"]) == (crew.tucker.id, result.metadata["correlation_id"])
        assert (row["source"], row["items"], row["shown"], row["left_out"], row["at_limit"]) == ("thread", 9, 6, 3, 0)
        assert row["read_up_to"] == notice.params["_view_note"]["read_at"]
        assert body["without_receipt"] == []
        assert await journal.get_ward_room_read_totals(0.0, time.time()) == []

        thread_id = notice.params["thread_id"]
        crew.ward_room._threads._archive_dir = tmp_path / "archive"
        report = await crew.ward_room.erase_record("thread", thread_id)
        assert report is not None and report.threads == 1, "premise: it was erased"
        assert await _rows(journal) == [row]
        for word in (thread_id, TITLE, OPENING, "Loop", "captain", crew.obrien.id):
            assert word not in repr(row)


@pytest.mark.parametrize(("sent", "shown", "left_out"), [
    pytest.param(25, 10, 15, id="cut"), pytest.param(2, 2, 0, id="whole"),
])
def test_the_chat_route_says_what_its_cut_left_out(
    client: Any, mock_runtime: Any, sent: int, shown: int, left_out: int,  # noqa: F811
) -> None:
    """The same request twice, off and then on."""
    history = [{"role": "user", "text": f"turn {number}"} for number in range(sent)]

    def _posted() -> dict[str, Any]:
        answer = client.post("/api/agent/agent-123/chat", json={"message": "status?", "history": history})
        assert answer.status_code == 200
        params: dict[str, Any] = mock_runtime.intent_bus.send.call_args[0][0].params
        assert len(params["session_history"]) == shown, "premise: the route's own cut"
        return params

    assert "_view_note" not in _posted()
    _turn_on(mock_runtime, CognitiveJournal(db_path=None))
    before = time.time()
    note = dict(_posted()["_view_note"])
    assert before <= note.pop("read_at") <= time.time()
    assert note == {"shown": shown, "left_out": left_out, "at_limit": None}


@pytest.mark.parametrize(("case", "at_limit"), [
    pytest.param("whole-list", False, id="whole-list"),
    pytest.param("list-full", True, id="list-full"),
    pytest.param("off", None, id="off"),
])
async def test_the_group_chat_says_what_its_cut_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, at_limit: bool | None,
) -> None:
    """25 messages before the Captain's question. In ``list-full`` the store's list takes no more than those."""
    if case == "list-full":
        monkeypatch.setattr(thread_fanout, "_FANOUT_PRIOR_LIMIT", 25, raising=False)
    members = {"scout1": "scout", "counselor1": "counselor"}
    store, runtime, _received = _build_env(tmp_path, agents=members, subscribe=[])
    if case != "off":
        _turn_on(runtime, CognitiveJournal(db_path=None))
    seen: list[dict[str, Any]] = []

    async def _declines(intent: IntentMessage) -> IntentResult:
        seen.append(intent.params)
        return IntentResult(
            intent_id=intent.id, agent_id=intent.target_agent_id or "", success=True, result="[NO_RESPONSE]",
        )

    for agent_id in members:
        runtime.intent_bus.subscribe(agent_id, _declines, intent_names=["direct_message"])
    room = store.create_thread(title="room", participants=list(members))
    for number in range(25):
        store.append_message(room.id, author_id="captain", role="captain", body=f"turn {number}")
    asked = store.append_message(room.id, author_id="captain", role="captain", body="status?")
    before = time.time()
    await thread_fanout.group_chat_fanout(runtime, room.id, captain_body="status?", captain_msg=asked)
    assert seen and all(len(params["session_history"]) == 20 for params in seen), "premise: the room's own cut"
    if case == "off":
        assert all("_view_note" not in params for params in seen)
        return
    for params in seen:
        note = dict(params["_view_note"])
        assert before <= note.pop("read_at") <= time.time()
        assert note == {"shown": 20, "left_out": 5, "at_limit": at_limit}


@pytest.mark.parametrize("value", [
    pytest.param("6 of 9", id="text"),
    pytest.param({}, id="empty"),
    pytest.param({**NOTE, "shown": True}, id="shown-is-a-boolean"),
    pytest.param({**NOTE, "left_out": -1}, id="negative"),
    pytest.param({**NOTE, "left_out": "3"}, id="left-out-is-text"),
    pytest.param({**NOTE, "read_at": float("nan")}, id="not-a-number"),
    pytest.param({**NOTE, "read_at": 1_797_999_000}, id="time-is-a-whole-number"),
    pytest.param({**NOTE, "at_limit": 1}, id="flag-is-a-number"),
])
def test_a_note_that_is_not_whole_is_not_taken(value: Any) -> None:
    from probos.cognitive.view_note import ViewNote

    whole = ViewNote.from_params({"_view_note": NOTE})
    assert whole is not None and whole.as_param() == {"_view_note": NOTE}, "premise: a whole one is taken"
    assert ViewNote.from_params({"_view_note": value}) is None


def test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router() -> None:
    """The runtime's writer is taken in a step of its own, before the step that depends on the loop's setting. That
    the runtime has it by then is shown by the test of the fleet above."""
    tree = ast.parse(inspect.getsource(finalize_module.finalize_startup))
    steps = tree.body[0].body
    texts = [ast.unparse(step) for step in steps]
    made = texts.index("_receipts = perception_receipts_of(runtime)")
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    given = [node for node in calls if getattr(node.func, "attr", None) == "set_perception_receipts"]
    assert [ast.unparse(node.args[0]) for node in given] == ["_receipts"]
    (loop_step,) = [at for at, step in enumerate(steps) if any(node is given[0] for node in ast.walk(step))]
    assert made < loop_step
    routers = [node for node in calls if getattr(node.func, "id", None) == "WardRoomRouter"]
    values = [ast.unparse(word.value) for node in routers for word in node.keywords if word.arg == "note_views"]
    assert values == ["_receipts is not None"]


@pytest.mark.parametrize("kind", ["notice", "direct-message", "other-request"])
async def test_no_prompt_changes_with_the_note(kind: str) -> None:
    """What ``perceive`` makes of an intent with the note and without it, and the message to the model that comes of it;
    for a notice also the prompt of the chain's first step. Without a note the parameters are the same object."""
    agent = prompt_rig.TestTemporalInjectionPoints()._make_agent(_build_temporal_context=lambda: "")
    intent, params = {
        "notice": ("ward_room_notification", {
            "channel_name": "test", "author_callsign": "Worf", "title": TITLE, "author_id": "agent-1",
        }),
        "direct-message": ("direct_message", {"text": "status?", "session_history": HISTORY}),
        "other-request": ("design_feature", {"feature": "a gauge"}),
    }[kind]
    noted = {**params, "_view_note": NOTE}
    seen = [(await agent.perceive(IntentMessage(intent=intent, params=given)))["params"] for given in (params, noted)]
    assert seen[0] is params and seen[1] == params
    assert "_view_note" in noted, "premise: the intent's own parameters keep the note for the receipt"
    texts = [await agent._build_user_message({"intent": intent, "params": given}) for given in seen]
    assert texts[0] and texts[0] == texts[1]
    if kind == "notice":
        contexts = [{"context": OPENING, "params": given} for given in seen]
        first, second = [_build_thread_analysis_prompt(context, [], "Tucker", "Operations") for context in contexts]
        assert OPENING in first[1] and first == second


async def test_the_note_costs_no_model_call_where_decisions_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    """Two equal requests with decisions kept: the second is answered without the model, also when each has a note of its
    own time."""
    monkeypatch.setitem(_DECISION_CACHES, "bf864_probe", {})
    for noted in (False, True):
        agent, llm = cache_rig._agent(cache_enabled=True)
        kept: list[bool] = []
        for read_at in (1.0, 2.0):
            note = {"_view_note": {**NOTE, "read_at": read_at}} if noted else {}
            params = {"q": f"noted {noted}", "session_history": HISTORY, **note}
            observed = await agent.perceive(IntentMessage(intent="bf864_probe_intent", params=params))
            kept.append(bool((await agent.decide(observed)).get("cached")))
        assert (kept, llm.call_count) == ([False, True], 1)


def test_a_profile_may_keep_receipts_while_the_loop_is_off(tmp_path: Path) -> None:
    """The real loader with the real manifest. The ages of AD-1444 show that such a rule still holds elsewhere."""
    for name, setting in (("ages", "context_ages_enabled"), ("receipts", "perception_receipts_enabled")):
        document = {
            "profile": {"id": name, "version": 1, "description": "The loop is off.", "arm": "experiment"},
            "overrides": {"proactive_cognitive": {"enabled": False, setting: True}},
        }
        (tmp_path / f"{name}.yaml").write_text(yaml.safe_dump(document), encoding="utf-8")
    with pytest.raises(ProfileConflictError, match="requires proactive_cognitive.enabled"):
        load_profile("ages", profile_dir=tmp_path)
    loaded = load_profile("receipts", profile_dir=tmp_path).proactive_cognitive
    assert (loaded.enabled, loaded.perception_receipts_enabled) == (False, True)
```

### T-2: `tests/test_ad1454_perception_receipts.py` (1 block)

Base `:670`; stands on AD-1454's own new file. The loop is still given the writer before it starts; the writer is taken from the runtime in an earlier step, which T-1 pins.

SEARCH:
```python
    assert ast.unparse(given[0].args[0]) == "_wire_perception_receipts(runtime=runtime, config=config)"
```
REPLACE:
```python
    # AD-1457 (#2325): the runtime's own writer, which the other thinks have too when the loop is off.
    assert ast.unparse(given[0].args[0]) == "_receipts"
```

### T-3: `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` (1 block)

Base `:391-400`, the body of `test_the_journal_starts_before_the_shadow_is_wired`. The rule that it holds (the journal starts before the shadow is wired) stays, and is stricter now: the journal starts before the fleet. It looked for the start of the journal in `init_communication`, where it no longer is.

SEARCH:
```python
    # Rule d: init_communication starts the journal (whose start() adds run_id) and finalize_startup wires the shadow;
    # ProbOSRuntime.start awaits the first before the second. Read from the syntax trees, as S3a's wiring test does.
    communication_at = _awaited_lines(ProbOSRuntime.start, "init_communication")
    finalize_at = _awaited_lines(ProbOSRuntime.start, "finalize_startup")
    assert len(communication_at) == 1 and len(finalize_at) == 1 and communication_at[0] < finalize_at[0]
    tree = ast.parse(textwrap.dedent(inspect.getsource(communication.init_communication)))
    starts = [n for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
              and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == "start"
              and getattr(n.value.func.value, "id", None) == "cognitive_journal"]
    assert len(starts) == 1
```
REPLACE:
```python
    # Rule d: ProbOSRuntime.start starts the journal (whose start() adds run_id) before finalize_startup wires the shadow.
    # AD-1457 (#2325): it starts before the first agent is made, and no longer in init_communication. Read from the
    # syntax trees, as S3a's wiring test does.
    def _journal_starts(function: Any) -> list[int]:
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Await) and isinstance(n.value, ast.Call)
                and ast.unparse(n.value.func).endswith("cognitive_journal.start")]

    journal_at = _journal_starts(ProbOSRuntime.start)
    fleet_at = _awaited_lines(ProbOSRuntime.start, "create_agent_fleet")
    finalize_at = _awaited_lines(ProbOSRuntime.start, "finalize_startup")
    assert len(journal_at) == len(fleet_at) == len(finalize_at) == 1 and journal_at < fleet_at < finalize_at
    assert _journal_starts(communication.init_communication) == []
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

**AD-1457 (YYYY-MM-DD), #2325 -- each other think leaves a receipt too: the thread or the history that came with it.** Slice S2 of three; #2325 stays open.
- **Why.** With AD-1454 only proactive thinks had a receipt. Answers to Ward Room notices, direct messages and group chats had none, and what was cut from their thread or history was forgotten.
- **Change.** One row in `ward_room_reads` where an agent's cycle ends: a thread, a history, or the request alone, how much was shown and left out, when it was read, and the cycle. The sender of a notice or a chat says in one parameter what it cut. Times and counts, never text.
- **Setting.** The same: `proactive_cognitive.perception_receipts_enabled`, off by default. It changes no prompt and no kept decision. It now also works where the proactive loop is off, and a profile may say so.
- **The start, with the setting on or off.** The cognitive journal now opens before the first agent is made. The cause and the model calls of a think early in the start were lost before. They are now recorded as those of a later think are, and so is its receipt with the setting on. The calls that are recorded count for the hourly token limit of an agent (`llm_rate.per_agent_hourly_token_cap`, 0 and so off by default): where one is set, a crew member that reaches it with them skips proactive thinks until enough of them are more than an hour old.
- **The stop.** The scheduled qualification check of the crew stops before the journal, with the setting on or off. With it on, the stop then waits up to 5 s for receipts that are being written. That limits this one wait and not the stop: a turn that the stop cancels first finishes the write of its receipt, and the stop of the journal waits for SQL that is under way, both without a limit of their own.
- **Read it at** `GET /api/journal/perception-receipts`, with the other receipts.
- **Cost.** One write for each think, before its reply goes back. A cancelled turn waits for that write.
- **Limits.** The stop takes the writer of receipts away just before it stops the journal, so a think that ends later (a chat, a peer's request) has no receipt. A write that fails is logged and may leave none; one that takes longer than the 5 s may still be kept or may fail. The cause is a row of its own, written before and without regard to the writer, so a missing receipt says nothing about it. A think that was cancelled while it ran has no cause, and it can have a receipt. Memories, orders and the reads that an agent makes itself are not named. What a browser did not send is not known. No fingerprint and no proof.
- **Left on the issue.** S3, the last: those sources, and a label that is equal for equal views.
- **Shown by.** `tests/test_ad1457_turn_receipts.py`.

```

#### Q-GK2: `DECISIONS.md` (the top of Era V)

SEARCH (the ASCII tail of the heading):
```markdown
Civilization (Phases 31-36)

```
REPLACE:
```markdown
Civilization (Phases 31-36)

### AD-1457 -- the receipt of a think is written where its cycle ends, for each way it can start (YYYY-MM-DD, #2325)

**Decision.** A think outside the proactive loop leaves one row in `ward_room_reads`, written by the method that binds the cycle's id and records its cause. That method stands around each start of a think; a test lists the calls. There is no writer for each path, no second table and no second setting.

**A think with nothing before it has a receipt too.** Its source is `request`. So with receipts on a missing one does not mean that there was nothing to say: the think ended after the stop of the ship had taken the writer away, or its write failed, which is logged, or the process was killed before. It says nothing about the cause, which is a row of its own, written before and without regard to the writer. A notice whose thread was gone when the router looked is a `request` too.

**What was left out is the sender's word.** The router, the chat route and the group chat cut a thread or a history before the think starts, so each of them says in one parameter of the intent what it cut, only while receipts are on. Without that word, or when it does not fit the list, the receipt says that it is not known. That parameter stops where the turn perceives its intent, so no prompt and no key of a kept decision holds it.

**A cancellation does not keep a think from its receipt while the writer is there.** It goes on after the write is done. A think that was cancelled while it ran still has no row for its cause (AD-1393); one that is cancelled later can have both.

**The journal opens before the first agent is made, and the writer with it.** It opened in the communication phase, when the vitals monitor, a peer's request, a stored task or the crew's own check could already have set off a think. Now none of them can come before it, with the setting on or off. So the model calls of the start are recorded as later ones are, with the setting off too, and those that are recorded count for the hourly token limit of an agent where one is set; that limit counted too little before.

**The stop is not limited, and a missing receipt is no missing cause.** The order is: the crew's own check, the writer, the writes that are under way, the journal. The stop waits up to 5 s for those writes, then goes on. This limits that one wait and not the stop: a turn that the stop cancels first finishes the write of its receipt, and the stop of the journal waits for SQL that is under way, neither with a limit of its own. A write that takes longer than the 5 s may still be kept, or may fail when the journal stops, which is logged. A think that ends between the writer and the journal can have its cause and has no receipt; one that ends after both has neither. The stop does not wait for such a turn, and did not before.

**Rejected.** A journal that opens early only while receipts are on: two orders of the start, and a token limit that goes on counting too little when they are off. A list in memory of receipts that come before the journal: it needs a bound, and the causes and the model calls stay lost. A stop that waits for each turn. The thread's id in the receipt, because the cycle's cause has it; a second read that counts what a browser did not send; counts read out of the text of a prompt.

```

**Ledger, after the tracker blocks:** `PY scripts/gen_ad_ledger.py`, then `PY scripts/gen_ad_ledger.py --check`.

## 4. Runs and readings

| Run | Tree | Command | Expected |
|---|---|---|---|
| R1 (the probe) | F0: the base plus T-1's file | `PY -m pytest tests/test_ad1457_turn_receipts.py -n 0 -q -rf` | 47 failed, 5 passed (section 5) |
| R2 | C1 | the same; then `PY scripts/check_store_traces.py --check` and `PY scripts/check_config_profiles.py --check` | 52 passed; exit 0 twice, with no new report |
| R3 | C1 | `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1438_ward_room_read_shadow.py`, `tests/test_ad1393_s1a_cycle_causes.py`, `tests/test_ad1360_s1_cycle_trace.py`, `tests/test_bf1020_s4_notification_replies.py`, `tests/test_ad914_group_chat_fanout.py`, `tests/test_api_profile.py`, `tests/test_bf864_decision_cache_key.py`, `tests/test_ad1185_config_profiles.py`, `tests/test_bf1019_drift_scheduler_first_check.py`, `tests/test_issue1419_failed_start_rollback.py`, `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py`, `-n 0 -q` | all pass |
| R4 | C1 | section 6, each mutant alone, with T-1's file | the Red column |
| R5 | C1 | G1 to G5 of section 7 | all pass |
| R6 (the order of the start) | C1 in a scratch copy, with one block moved (below) | `test_a_think_while_the_fleet_is_built_is_in_the_journal` alone, and `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py` | both cases of the first fail with "the journal was not open while the fleet was built"; of the second, `test_the_journal_starts_before_the_shadow_is_wired` alone fails |

Every run here has `PROBOS_NATS_ENABLED` unset or `false`.

**What each red case of R1 fails on first** (a reading, to be compared with the run; 15 + 3 + 4 + 14 + 8 + 1 + 2 = 47):

- **`ValueError`, 15 cases:** there is no row to take, in `test_a_turn_writes_one_row_that_says_what_it_was_given` (10) and `test_a_turn_without_an_answer_was_shown_nothing` (4); and the startup has no such step, in `test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router` (1).
- **`TypeError`, 3 cases:** the router does not take `note_views`, in `test_a_notice_says_what_it_shows_of_its_thread` (2) and the chain test (1).
- **`KeyError`, 4 cases:** no `_view_note`, in the chat route (2) and the group chat (2, `whole-list` and `list-full`).
- **`AssertionError`, 14 cases:** the cancelled turn (2), the cost (1), the write that fails (2, nothing was logged), the notice when off and on (1), the think while the fleet is built (2, with receipts on and off, each "the journal was not open while the fleet was built"), the turn that outlives the writer (1, `before-the-journal`, "the turn did not end between the writer and the journal": the stop of the base leaves the writer on the runtime), the ordinary stop (1, no receipt of either turn), the kept decision (1, two model calls with a note), and the prompts (3, the note is still in what was perceived).
- **`ModuleNotFoundError`, 8 cases:** `test_a_note_that_is_not_whole_is_not_taken`.
- **`ProfileConflictError`, 1 case:** `test_a_profile_may_keep_receipts_while_the_loop_is_off`, at the second profile.
- **`AttributeError`, 2 cases:** AD-1454's writer has no `drain` (`test_a_receipt_that_is_being_written_is_kept_by_the_stop`), and its module no `DRAIN_SECONDS` (`test_the_drain_waits_only_so_long_for_a_write_that_hangs`).

The five that pass say what is so today and has to stay: a proactive think has no second receipt, the census, the stand-in, the group chat when off, and a turn that ends after the journal stopped (`after-the-journal`).

**R6, the order of the start, alone.** In a scratch copy of C1, in `src/probos/runtime.py`, cut the lines that S-11.2 adds (from `# AD-1457 (#2325): the cognitive journal (AD-431) opens before` to `publish_perception_receipts(runtime=self, config=self.config)`) and put them directly above the comment `# Phase 3: Fleet Organization (AD-517)`, which comes after the fleet was made. Nothing else differs, and the first test must then fail as the table says. It has no clock: the start itself waits for the turn, and is broken off before it can come to the moved lines.

**The parts of the stop, each alone,** are mutants of section 6: M42 (the check is not stopped before the journal), M43 (the writer is not taken away), M46 (the writes are not waited for). Each reddens one test and no other, by reading. A run of this file on the candidate of an earlier round shows none of this, because more than one thing differs there.

A first failure other than the one named here, a failed line marked "premise", or an error while the file is imported, says nothing about the change: stop, and bring the output to the Architect.

## 5. Tests

| T-1 function | Cases | On the base | What it holds |
|---|---|---|---|
| `test_a_turn_writes_one_row_that_says_what_it_was_given` (`notice`, `notice-without-a-note`, `direct-message`, `list-full`, `direct-message-without-a-note`, `history-that-grew`, `first-message`, `game-move`, `other-request`, `malformed-note`) | 10 | **red** | issue lines 1 and 2: each column, for each kind of start |
| `test_a_proactive_think_is_left_to_the_loop` | 1 | green | no second receipt |
| `test_every_start_of_a_think_passes_the_seam_that_writes_the_receipt` | 1 | green | issue line 1, whole: the census |
| `test_a_turn_without_an_answer_was_shown_nothing` (`no-response`, `no-text`, `not-a-success`, `raises`) | 4 | **red** | issue line 1 for a think that fails |
| `test_a_cancelled_turn_keeps_its_receipt` (`while-it-runs`, `in-the-write`) | 2 | **red** | 2.6, with the count of causes in each case |
| `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-on`, `receipts-off`) | 2 | **red** | 2.5, the order of the start, with receipts on and off: the start is held until one whole turn has ended; the cause is there in both cases, the receipt in the first alone |
| `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels` | 1 | **red** | 2.5, the order of the stop: the check before the writer, on a whole ship |
| `test_a_turn_that_outlives_the_writer_logs_no_failed_write` (`after-the-journal`, `before-the-journal`) | 2 | 1 **red**, `after-the-journal` green | 2.5: the real stop, with a turn that it does not know. Neither has a receipt; the second finds its cause, because the test lets the turn end before the journal's stop begins |
| `test_a_receipt_that_is_being_written_is_kept_by_the_stop` | 1 | **red** | 2.6: the stop waits for a write of a chat turn |
| `test_the_drain_waits_only_so_long_for_a_write_that_hangs` | 1 | **red** | 2.6: the limit of that wait, and of that alone |
| `test_a_receipt_costs_a_turn_one_write_and_nothing_when_off` | 1 | **red** | 2.7, both arms |
| `test_a_stand_in_for_the_writer_is_not_called` | 1 | green | a mock runtime turns nothing on |
| `test_a_receipt_that_cannot_be_written_changes_no_turn_and_warns_once` (`raises`, `kept-nothing`) | 2 | **red** | log and go on |
| `test_a_notice_says_what_it_shows_of_its_thread` (`whole-thread`, `long-thread`) | 2 | **red** | issue line 2, the router's cut |
| `test_off_a_notice_is_what_it_was` | 1 | **red** | issue line 1, off; the red part is the arm that is on |
| `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` | 1 | **red** | the whole chain, issue line 5, and that line 3's report is unchanged |
| `test_the_chat_route_says_what_its_cut_left_out` (`cut`, `whole`) | 2 | **red** | issue line 2, the chat's cut, off and on |
| `test_the_group_chat_says_what_its_cut_left_out` (`whole-list`, `list-full`, `off`) | 3 | 2 **red**, `off` green | issue line 2, the room's cut |
| `test_a_note_that_is_not_whole_is_not_taken` (`text`, `empty`, `shown-is-a-boolean`, `negative`, `left-out-is-text`, `not-a-number`, `time-is-a-whole-number`, `flag-is-a-number`) | 8 | **red** | the note's check |
| `test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router` | 1 | **red** | the wiring, with the loop on or off |
| `test_no_prompt_changes_with_the_note` (`notice`, `direct-message`, `other-request`) | 3 | **red** | 2.4: `perceive` takes the note out, no prompt holds it, and without one the parameters are the same object |
| `test_the_note_costs_no_model_call_where_decisions_are_kept` | 1 | **red** | 2.4: the key of a kept decision |
| `test_a_profile_may_keep_receipts_while_the_loop_is_off` | 1 | **red** | 2.5: the real loader and the real manifest |

Twenty-three functions, 52 cases: 47 red and 5 green on the base.

**Existing tests that change:** T-2, one line; T-3, the body of one test, because the journal starts at another place.

**Existing tests that were checked and stay** (searches in section 13):

| Test | Why it stays |
|---|---|
| the other 47 cases of `tests/test_ad1454_perception_receipts.py` | they drive the loop, whose agent is a stand-in without this seam. The one on a write that fails pins the levels of the log and not its text, which stays too |
| `tests/test_ad1374_s3_ward_room_probes_carry_the_notice.py` | it compares all params of an intent; the notes are off there |
| `tests/test_bf190_bf191_route_evaluate.py`, `tests/test_ad616_router_hot_path.py` | they search the source of `route_event` and `_route_to_agents`. The first wants no `now = time.time()` in `route_event`; the new line is `thread_read_at = time.time() if`, which does not hold that text |
| `tests/test_ad1360_s1_cycle_trace.py`, `tests/test_ad1360_s2a_producers.py`, `tests/test_ad1393_s1b_cycle_posts.py` | they call the seam directly, with a runtime that has no writer |
| `tests/test_ad1393_s1a_cycle_causes.py` | its case of a cancelled cycle cancels it while it runs and looks at `cycle_causes`, which still gets no row |
| `tests/test_ad1230_deferred_turns.py`, `tests/test_ad1192_owned_steps_dm.py`, `tests/test_ad730_4_directed_federated_vision_dm.py` | they compare params that they build themselves, without the chat route's note, or with receipts off |
| `tests/test_ad1438_ward_room_read_shadow.py`, `tests/test_bf1174_saved_read_position.py`, `tests/test_ad1444_context_ages.py`, `tests/test_ad1393_s3a_shadow_attention_policy.py` | they read calls out of `finalize_startup` by name; those calls stay |
| `tests/test_ad1448_store_trace_report.py` | no SQL changes |
| `tests/test_bf1019_drift_scheduler_first_check.py` | it reads `runtime.py` and wants exactly one call of `DriftScheduler`, with the store and the clock; this slice does not touch it |
| `tests/test_issue1419_failed_start_rollback.py`, `tests/test_issue1452_stop_leftovers.py` | they look for the step "drift scheduler stop" and its component by name; both stay. The first also compares the labels of all `with steps(...)` of `shutdown` with its own list, which is why the wait for the writes has none |
| `tests/test_ad1187_agent_work_pull.py`, `tests/test_ad1400_sa_the_oracle_reads_the_eventlog.py`, `tests/test_bf1017_alert_persistence.py`, `tests/test_bf1076_readers_take_the_ontology_department.py` | they call `init_communication` themselves, with the journal off, and take no journal from what it returns |
| `tests/test_bf864_decision_cache_key.py` | the key itself does not change; what it is made of has no note |
| `tests/test_ad1185_config_profiles.py` | it pins no number of dependencies, and takes its own manifests for its rules |

**What is not tested:** the router and the proactive loop on a whole ship (their wiring is read from its source, and the chain from the router to the route runs with real parts); a real pulse of the vitals monitor, a real peer, a stored task and the scout during the start (the alert is sent by the test through the ship's own bus; the others come after the same point); the chat in the shell and the other starts without a note, which are the cases `direct-message-without-a-note` and `other-request`; that a held turn's history grows, which AD-1230's tests hold and `history-that-grew` takes as given; the time of a write; a real stop on a disk that does not answer, because there is no limit there to show (section 2.6); the hourly token limit with rows of the start, because the sum and the skip are code that this slice does not touch and `tests/test_ad617b_per_agent_token_budget.py` holds, and the model calls that it sums are not made in T-1, where the lifecycle is replaced.

## 6. Mutation table (scratch worktree of C1; each mutant alone, then reverted; each runs T-1's file)

Each Old text stands once in its file after the blocks, and is one line or a part of one. In the Red column a test without a case list means all its cases. All red names are in T-1's file. A mutant that was not applied is reported as inert and is not counted.

| # | File | Old | New | Red |
|---|---|---|---|---|
| M1 | `src/probos/cognitive/perception_receipts.py` | `source, shown = "thread", note.shown` | `source, shown = "request", note.shown` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`notice`), `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M2 | `src/probos/cognitive/perception_receipts.py` | `source, shown = "history", len(history)` | `source, shown = "history", 1` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`direct-message`, `list-full`, `direct-message-without-a-note`, `history-that-grew`) |
| M3 | `src/probos/cognitive/perception_receipts.py` | `if note is not None and note.shown != shown:` | `if False:` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`history-that-grew`) |
| M4 | `src/probos/cognitive/perception_receipts.py` | `and type(history) is list and history:` | `and type(history) is list:` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`first-message`) |
| M5 | `src/probos/cognitive/perception_receipts.py` | `"items": shown + behind,` | `"items": shown,` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`notice`, `direct-message`, `list-full`), `test_a_turn_without_an_answer_was_shown_nothing`, `test_a_cancelled_turn_keeps_its_receipt`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M6 | `src/probos/cognitive/perception_receipts.py` | `"shown": shown if answered else 0,` | `"shown": shown,` | `test_a_turn_without_an_answer_was_shown_nothing` (`no-text`, `not-a-success`, `raises`), `test_a_cancelled_turn_keeps_its_receipt` (`while-it-runs`) |
| M7 | `src/probos/cognitive/perception_receipts.py` | `"left_out": behind if answered else 0,` | `"left_out": behind,` | `test_a_turn_without_an_answer_was_shown_nothing` (`no-text`, `not-a-success`, `raises`) |
| M8 | `src/probos/cognitive/perception_receipts.py` | `note.read_at if note is not None else cause.intent_created_at or None` | `cause.intent_created_at or None` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`notice`, `direct-message`, `list-full`), `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M9 | `src/probos/cognitive/perception_receipts.py` | `else int(note.at_limit)` | `else 0` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`list-full`) |
| M10 | `src/probos/cognitive/perception_receipts.py` | `None if note is None or note.at_limit is None` | `0 if note is None or note.at_limit is None` | `test_a_turn_writes_one_row_that_says_what_it_was_given` (`notice-without-a-note`, `direct-message`, `direct-message-without-a-note`, `history-that-grew`, `first-message`, `game-move`, `other-request`, `malformed-note`) |
| M11 | `src/probos/cognitive/perception_receipts.py` | `if cause.intent == "proactive_think":` | `if False:` | `test_a_proactive_think_is_left_to_the_loop` |
| M12 | `src/probos/cognitive/perception_receipts.py` | `bool(result.success and result.result)` | `True` | `test_a_turn_without_an_answer_was_shown_nothing` (`no-text`, `not-a-success`) |
| M13 | `src/probos/cognitive/perception_receipts.py` | `await await_result_task(task)` | `await task` | `test_a_cancelled_turn_keeps_its_receipt` (`in-the-write`) |
| M14 | `src/probos/cognitive/perception_receipts.py` | `raise RuntimeError("the journal did not keep the row")` | `pass` | `test_a_receipt_that_cannot_be_written_changes_no_turn_and_warns_once` (`kept-nothing`) |
| M15 | `src/probos/cognitive/perception_receipts.py` | `return found if isinstance(found, PerceptionReceipts) else None` | `return found` | `test_a_stand_in_for_the_writer_is_not_called` |
| M16 | `src/probos/cognitive/perception_receipts.py` | `if perception_receipts_of(runtime) is None:` | `if False:` | `test_the_chat_route_says_what_its_cut_left_out`, `test_the_group_chat_says_what_its_cut_left_out` (`off`) |
| M17 | `src/probos/cognitive/perception_receipts.py` | `read_at=started_at, **_turn_values(` | `read_at=self._clock(), **_turn_values(` | `test_a_turn_writes_one_row_that_says_what_it_was_given` |
| M18 | `src/probos/cognitive/view_note.py` | `if type(shown) is not int or` | `if False or` | `test_a_note_that_is_not_whole_is_not_taken` (`shown-is-a-boolean`), `test_a_turn_writes_one_row_that_says_what_it_was_given` (`malformed-note`) |
| M19 | `src/probos/cognitive/view_note.py` | `type(left_out) is not int` | `False` | `test_a_note_that_is_not_whole_is_not_taken` (`left-out-is-text`) |
| M20 | `src/probos/cognitive/view_note.py` | `min(shown, left_out) < 0` | `False` | `test_a_note_that_is_not_whole_is_not_taken` (`negative`) |
| M21 | `src/probos/cognitive/view_note.py` | `if type(read_at) is not float or` | `if False or` | `test_a_note_that_is_not_whole_is_not_taken` (`time-is-a-whole-number`) |
| M22 | `src/probos/cognitive/view_note.py` | `not math.isfinite(read_at)` | `False` | `test_a_note_that_is_not_whole_is_not_taken` (`not-a-number`) |
| M23 | `src/probos/cognitive/view_note.py` | `type(at_limit) is not bool` | `False` | `test_a_note_that_is_not_whole_is_not_taken` (`flag-is-a-number`) |
| M24 | `src/probos/cognitive/cognitive_agent.py` | `if receipts is not None:  # AD-1457` | `if False:` | `test_a_turn_writes_one_row_that_says_what_it_was_given`, `test_a_turn_without_an_answer_was_shown_nothing`, `test_a_cancelled_turn_keeps_its_receipt`, `test_a_receipt_costs_a_turn_one_write_and_nothing_when_off`, `test_a_receipt_that_cannot_be_written_changes_no_turn_and_warns_once`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take`, `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-on`), `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels`, `test_a_receipt_that_is_being_written_is_kept_by_the_stop`, `test_the_drain_waits_only_so_long_for_a_write_that_hangs` |
| M25 | `src/probos/cognitive/cognitive_agent.py` | `started_at=started_at, result=result,` | `started_at=started_at, result=None,` | `test_a_turn_writes_one_row_that_says_what_it_was_given`, `test_a_turn_without_an_answer_was_shown_nothing` (`no-response`), `test_a_cancelled_turn_keeps_its_receipt` (`in-the-write`), `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take`, `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-on`), `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels`, `test_a_receipt_that_is_being_written_is_kept_by_the_stop` |
| M26 | `src/probos/ward_room_router.py` | `left_out=total - len(recent_posts),` | `left_out=0,` | `test_a_notice_says_what_it_shows_of_its_thread` (`long-thread`), `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M27 | `src/probos/ward_room_router.py` | `shown=1 + len(recent_posts),` | `shown=len(recent_posts),` | `test_a_notice_says_what_it_shows_of_its_thread`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M28 | `src/probos/ward_room_router.py` | `at_limit=False if type(stored) is int else None,` | `at_limit=None,` | `test_a_notice_says_what_it_shows_of_its_thread`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M29 | `src/probos/ward_room_router.py` | `responder_cap=responder_cap, view=view,` | `responder_cap=responder_cap,` | `test_a_notice_says_what_it_shows_of_its_thread`, `test_off_a_notice_is_what_it_was`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M30 | `src/probos/ward_room_router.py` | `if self._note_views:  # AD-1457` | `if True:  # AD-1457` | `test_off_a_notice_is_what_it_was` |
| M31 | `src/probos/ward_room_router.py` | `thread_read_at = time.time() if self._note_views else 0.0` | `thread_read_at = 0.0` | `test_a_notice_says_what_it_shows_of_its_thread` |
| M32 | `src/probos/ward_room_router.py` | `self._note_views = note_views` | `self._note_views = False` | `test_a_notice_says_what_it_shows_of_its_thread`, `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take` |
| M33 | `src/probos/routers/agents.py` | `left_out=max(0, len(req.history) - 10),` | `left_out=0,` | `test_the_chat_route_says_what_its_cut_left_out` (`cut`) |
| M34 | `src/probos/routers/thread_fanout.py` | `left_out=len(prior) - len(session_history),` | `left_out=0,` | `test_the_group_chat_says_what_its_cut_left_out` (`whole-list`, `list-full`) |
| M35 | `src/probos/routers/thread_fanout.py` | `at_limit=len(prior) >= _FANOUT_PRIOR_LIMIT,` | `at_limit=False,` | `test_the_group_chat_says_what_its_cut_left_out` (`list-full`) |
| M36 | `src/probos/routers/thread_fanout.py` | `params.update(_view)` | `pass` | `test_the_group_chat_says_what_its_cut_left_out` (`whole-list`, `list-full`) |
| M37 | `src/probos/startup/finalize.py` | `runtime.perception_receipts = _wire_perception_receipts(runtime=runtime, config=config)` | `runtime.perception_receipts = None` | `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-on`), `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels` |
| M38 | `src/probos/startup/finalize.py` | `note_views=_receipts is not None,` | `note_views=False,` | `test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router` |
| M39 | `src/probos/startup/finalize.py` | `proactive_loop.set_perception_receipts(_receipts)` | `proactive_loop.set_perception_receipts(None)` | `test_startup_builds_one_writer_for_the_loop_the_agents_and_the_router` |
| M40 | `src/probos/cognitive/cognitive_agent.py` | `"params": without_note(intent.params),` | `"params": intent.params,` | `test_no_prompt_changes_with_the_note`, `test_the_note_costs_no_model_call_where_decisions_are_kept` |
| M41 | `src/probos/cognitive/view_note.py` | `if type(params) is not dict or VIEW_NOTE_PARAM not in params:` | `if False:` | `test_no_prompt_changes_with_the_note` |
| M42 | `src/probos/startup/shutdown.py` | `await drift_sched.stop()` | `pass` | `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels` |
| M43 | `src/probos/startup/shutdown.py` | `runtime.perception_receipts = None` | `pass` | `test_a_turn_that_outlives_the_writer_logs_no_failed_write` |
| M44 | `src/probos/routers/agents.py` | `shown=min(10, len(req.history)),` | `shown=len(req.history),` | `test_the_chat_route_says_what_its_cut_left_out` (`cut`) |
| M45 | `src/probos/cognitive/perception_receipts.py` | `self._writes.add(task)` | `pass` | `test_a_receipt_that_is_being_written_is_kept_by_the_stop` |
| M46 | `src/probos/startup/shutdown.py` | `await receipts.drain()` | `pass` | `test_a_receipt_that_is_being_written_is_kept_by_the_stop` |
| M47 | `src/probos/cognitive/perception_receipts.py` | `timeout=DRAIN_SECONDS` | `timeout=None` | `test_the_drain_waits_only_so_long_for_a_write_that_hangs` |
| M48 | `src/probos/runtime.py` | `await self.cognitive_journal.start()` | `pass` | `test_a_think_while_the_fleet_is_built_is_in_the_journal`, `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels` |
| M49 | `src/probos/runtime.py` | `publish_perception_receipts(runtime=self, config=self.config)` | `pass` | `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-on`), `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels` |
| M50 | `src/probos/cognitive/perception_receipts.py` | `task.add_done_callback(self._writes.discard)` | `pass` | `test_the_drain_waits_only_so_long_for_a_write_that_hangs` |
| M51 | `src/probos/runtime.py` | `if self.config.cognitive_journal.enabled:` | `if self.config.cognitive_journal.enabled and self.config.proactive_cognitive.perception_receipts_enabled:` | `test_a_think_while_the_fleet_is_built_is_in_the_journal` (`receipts-off`) |
| control | `src/probos/cognitive/view_note.py` | `#: The parameter of an intent that carries the note.` | `#: The name under which the note stands.` | `none` |

Fifty-one mutants and the control; no two have the same Old text. Some share a line (M9 and M10; M18 to M20; M21 and M22; M33 and M44), which is why each is applied alone. The Red column is a reading, and names what was found, not all that could go red: a mutant that also reddens another case is reported to the Architect with its output and is not edited into the table by the Builder.

**Campaign of record:** one run, with C1's tree id and the sha256 of the fifteen source files, D-1's file and T-1's file. The order of the start has no mutant of one line; run R6 of section 4 shows it. S-13.2, S-14 and S-15 take out a name or change a label and have no mutant.

## 7. Focused groups and checks

One process at a time (`-n 0`), each group a command, with `PROBOS_NATS_ENABLED` unset or `false`.

| Group | Files |
|---|---|
| G1 the change and the cycle | `test_ad1457_turn_receipts`, `test_ad1454_perception_receipts`, `test_ad1438_ward_room_read_shadow`, `test_ad1393_s1a_cycle_causes`, `test_ad1393_s1b_cycle_posts`, `test_ad1360_s1_cycle_trace`, `test_ad1360_s2a_producers`, `test_ad1360_s2b_entry_chains`, `test_bf239_ward_room_engagement_tracking`, `test_cognitive_agent`, `test_cognitive_agent_dm_game`, `test_cognitive_agent_skills`, `test_temporal_context`, `test_ad1357_context_manifest`, `test_bf1016_one_decision_per_think`, `test_cognitive_journal`, `test_bf864_decision_cache_key`, `test_ad492_cognitive_correlation_ids`, `test_bf698_thread_provenance`, `test_ad1393_s3c_shadow_atomic_write_and_run` |
| G2 the router | `test_bf1020_s4_notification_replies`, `test_ad616_router_hot_path`, `test_bf190_bf191_route_evaluate`, `test_bf193_parallel_captain_dispatch`, `test_ad629_reply_gate`, `test_bf156_dm_delivery`, `test_bf157_mention_response`, `test_ad1393_s3a_shadow_attention_policy`, `test_ad1346_admission_shadow_routing`, `test_ad1343_agent_stop`, `test_ad1374_s3_ward_room_probes_carry_the_notice`, `test_bf1072_ward_room_cap_mentions_mode`, `test_ad623_dm_convergence`, `test_ad621_channel_visibility`, `test_bf234_ward_room_dispatch_dedup`, `test_bf198_router_proactive_dedup`, `test_ward_room_dms`, `test_ward_room_agents` |
| G3 the chat and the group chat | `test_api_profile`, `test_agents_router_game_move`, `test_ad914_group_chat_fanout`, `test_ad915_turn_taking_facilitator`, `test_ad916_chat_file_sharing`, `test_ad933_group_chat_escalation`, `test_ad933a_group_episode`, `test_ad935_group_reactivity`, `test_ad961_cascade_extend`, `test_ad977_group_recall`, `test_ad978_group_perception`, `test_ad948_group_intent_tag_strip`, `test_bf1074_fanout_log_level_announce_name_queue_order`, `test_bf1093_captain_turn_converged_chat`, `test_bf1096_broadcast_cascade_every_member`, `test_bf790_fanout_denial_not_retried`, `test_ad1428_s3_independent_convergence`, `test_ad1230_deferred_turns`, `test_ad791a_chat_threads_wiring`, `test_bf289_agent_chat_empty_classification`, `test_ad1192_owned_steps_dm`, `test_session_mode`, `test_ad1378_s0_turn_provenance`, `test_ad730_4_directed_federated_vision_dm` |
| G4 the setting, the startup, the stop and the scheduled check | `test_config`, `test_ad1270e1_config_facade`, `test_ad1270e2_config_models`, `test_ad1152_agentic_correlation`, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_bf926_config_readers`, `test_ad1273_agent_rehydration`, `test_ad1278_audit_durability`, `test_ad1270a_startup_receipts`, `test_ad1444_context_ages`, `test_ad1453_source_readings`, `test_bf1174_saved_read_position`, `test_ad1427_s2a_divergence_conflicts`, `test_bf1019_drift_scheduler_first_check`, `test_ad566c_drift_detection`, `test_ad566d_domain_tests`, `test_ad566e_collective_tests`, `test_qualify_command`, `test_bf990_qualification_drift_alert_edge`, `test_issue1419_failed_start_rollback`, `test_issue1452_stop_leftovers`, `test_bf598_shutdown_idempotency`, `test_bf602_ward_room_shutdown_quiesce`, `test_bf296_shutdown_phase_ordering`, `test_bf291_shutdown_field_absence`, `test_bf207_shutdown_episodic_integrity`, `test_ad825_drain_shutdown`, `test_ad824_shutdown_hygiene`, `test_ad1270f_shutdown_grace`, `test_ad654d_internal_emitters`, `test_bf1041_unclean_stop`, `test_ad1451_continuity_checks`, `test_ad1187_agent_work_pull`, `test_ad1400_sa_the_oracle_reads_the_eventlog`, `test_bf1017_alert_persistence`, `test_bf1076_readers_take_the_ontology_department`, `test_bf331_workforce_resource_registration`, `test_ad1346_identity_service_boot`, `test_ad1346_admission_shadow_boot`, `test_cognitive_skill_catalog`, `test_bf1180_retention_counts_the_time_the_ship_ran`, `test_ad1240_workspace_result_lifecycle`, `test_persistent_tasks`, `test_scheduler_heartbeat`, `test_intent`, `test_bf296_intent_bus_close`, `test_ad1292_send_loopback_suppression`, `test_medical_team` |
| G5 scans of the whole tree, and tests that read a changed file by path | `test_layer_boundaries`, `test_ad1270b_architecture_fitness`, `test_ad1270b_seam_contracts`, `test_ad1346_admission_file_write_census`, `test_ad1346_admission_store_census`, `test_ad1346_admission_store_family_census`, `test_ad1346_admission_effect_census`, `test_ad1346_admission_egress_census`, `test_ad1346_admission_ticket_issue`, `test_ad1346_admission_service`, `test_ad1343_seam_registry`, `test_ad1343_stop_seam_inventory`, `test_ad1360_s2b_direct_producer_guard`, `test_ad1433_eventtype_declarations`, `test_bf925_guard_names`, `test_bf925_silent_guards`, `test_ad680_public_runtime_api`, `test_ad1337_secret_masking`, `test_ad1448_store_trace_report`, `test_ad1256_store_registry`, `test_phantom_api_precheck_kwargs`, `test_phantom_api_precheck_method_calls`, `test_ad1156_plan_mode_learning`, `test_ad1156_plan_mode_scope`, `test_ad1248_slice_b`, `test_ad1248_slice_a_crossing`, `test_ad1428_s2_credit_census`, `test_ad1427_s2b3_episode_citations`, `test_bf922_output_grounding`, `test_bf868_erasure_declared_fields`, `test_bf798_cache_replays_no_provenance`, `test_bf791_bf792_bypass_egress`, `test_bf932_reply_path_timing`, `test_bf632_dm_recall_query`, `test_ad1204_approval_resumes_the_turn`, `test_ad1203_turn_provenance`, `test_ad1195_eventlog_pair_freeze`, `test_ad1031_camera_bid`, `test_ad828_startup_incomplete`, `test_ad1346_admission_build_test_sink`, `test_ad1346_admission_subprocess_plumbing`, `test_ad1337_executor_seam`, `test_ad1337_reflect_route`, `test_bf908_crew_scope_token`, `test_ad722b_5a_federation_telemetry_relay`, `test_ad1375_s1b_recall_and_practice`, `test_ad959_shutdown_light_consolidation`, `test_ad654a_async_dispatch`, `test_ad738g_s2_kokoro_prewarm`, `test_bf918_attachment_io`, `test_bf918_tts_latency`, `test_ad521_swe_pipeline_separation` |
| G6 ledger (C2) | `test_ad1184_ad_ledger` |

**What the search for the groups covers.** Grep over `tests/`, listing files. (1) By path and by name of a document: `ward_room_router\.py|thread_fanout\.py|routers/agents\.py|cognitive_agent\.py|config-profiles|perception_receipts`: 88 files in the merged head. Some of them name `cognitive_agent.py` in a docstring or in a patch target; G5 is a choice of those that read the source, not the full set, and the broad gate runs the rest. (2) By source text: `getsource\(.*(WardRoomRouter|route_event|finalize_startup)`: eleven files, all read for section 5 or in a group. (3) By name of the seam: `_run_cycle_bound_lifecycle`: three files, all in G1. (4) By file name, for the router, the Ward Room and the group chat. (5) For the repairs of round 1, by name: `DriftScheduler|_drift_scheduler` and `_compute_cache_key|\.perceive\(`; and by path or source text: the tests that read `runtime.py` or `shutdown.py`. (6) For the repairs of round 2, in the stack: `init_communication\b|cognitive-journal|CommunicationResult\(`, eleven files: three take the name in a text or a table only (two of AD-1346's tests and a file of its table), one is the shared helper of `tests/fixtures/runtime_lifecycle.py`, and the other seven are in G1 and G4; `PersistentTaskStore|drain_pending_tasks`, `ProbOSRuntime\.start` and `medical_alert`, of which the nearest are in G4 and the rest are for the broad gate. One more test of the second kind, AD-731a's on the automatic answer to a hub conflict, is left to the broad gate, because its file name has a letter group that this contract does not use.

**Repository checks:** `compileall`; with `--check` or no argument, as each takes it: `scripts/gen_config_reference.py`, `scripts/check_config_facade.py`, `scripts/check_config_profiles.py`, `scripts/gen_capability_truth.py`, `scripts/check_architecture_principles.py`, `scripts/check_seam_contracts.py`, `scripts/check_store_registry.py`, `scripts/check_store_traces.py`, `scripts/check_dormant_classes.py`; `gen_ad_ledger.py --check` (C2). If a generated document other than the two of section 3 is out of date, or one of the two after its own command ran, stop and say which.

**Reviewer's checklist (properties to verify).** (a) With the setting off, an intent has the parameters that it had, `perceive` passes on the same object, no receipt is written, and nothing new is awaited at the end of a cycle; the journal opens early and the scheduled check stops before it all the same, and the texts say what follows from that. (b) With it on, each cycle that is no proactive think and ends before the stop takes the writer away writes one row, and a proactive think writes none here. (c) The row is written for a return, an exception and a cancellation, and the exception or the cancellation then goes on unchanged. (d) The cycle's id is put back before the write, so nothing that the write raises can leave it bound. (e) A write that fails changes no reply, and is logged once at WARNING. (f) No column and no value of the note holds a text, a name, or the id of a thread or a post. (g) `left_out` comes from the component that made the cut, and a note that does not fit its list is not taken. (h) The note is in the intent and not in what `perceive` returns, so no prompt and no key of a kept decision has it. (i) The rows have no channel, so the report of #2311 is unchanged. (j) The journal opens and the writer is set before any agent is made, in the one method that starts the ship; the loop, the agents and the router depend on the same writer. At the stop the order is the scheduled check, the writer, its writes, the journal. The 5 s limit the wait for the writes alone: this slice promises no limit for the stop, so a stop without one is a finding only where a text denies it. Between the look for the writer and the entry of the write in its set there is no await, so no write can begin after the wait did. A start that fails after the journal opened stops it. (k) The group chat's reads take the same 1,000 messages as before. (l) No text says that an agent saw everything, or that memories and orders are in a receipt. (m) Each text on the start, the stop, a missing receipt, a cause or the setting when it is off agrees with the full statement in section 2.5, and none takes a missing receipt for a missing cause.

## 8. Pull request paragraph

> **Each think can now leave a receipt of what came with it, whoever set it off.** AD-1454 did this for proactive thinks. With the same setting on, `proactive_cognitive.perception_receipts_enabled`, the answer to a Ward Room notice, a direct message, a turn in a group chat or a game's move now leaves one row in the cognitive journal: the thread or the history that came with it, or the request alone, how many items were shown and left out, when they were read, and the cycle.
>
> The row is written in the one method that stands around each think, and a test lists each call of it. The router, the chat route and the group chat say in one parameter of the intent how they cut the thread or the history. Where nobody knows what was left out, the receipt says so.
>
> Off by default. On, each think makes one write before its reply goes back, and a cancelled turn waits for that write. The setting adds no read and no model call to these thinks, and it changes no prompt. Receipts no longer need the proactive loop.
>
> **What changes with the setting on or off:** the cognitive journal now opens before the first agent is made. The cause and the model calls of a think early in the start (a medical alert, a peer's request, a stored task) were lost before. They are now recorded as those of a later think are, and so is its receipt with the setting on. The calls that are recorded count: where an operator has set an hourly token limit for each agent (`llm_rate.per_agent_hourly_token_cap`, 0 and so off by default), a crew member that reaches it with them skips proactive thinks until enough of them are more than an hour old. And the scheduled qualification check of the crew is now stopped before the journal.
>
> **The stop, with the setting on:** it waits up to 5 s for receipts that are being written, then goes on. This limits that one wait and not the stop. A turn that the stop cancels first finishes the write of its receipt, and the stop of the journal waits for SQL that is under way; neither has a limit of its own. A write that takes longer than the 5 s may still be kept, or may fail when the journal stops, which is logged.
>
> **What has no receipt:** a think that ends after the stop took the writer of receipts away, just before it stops the journal, such as a chat turn or a peer's request; and one whose write fails, which is logged. The cause of a think is a row of its own, written before and without regard to the writer, so a missing receipt says nothing about it.
>
> Rows hold times, counts and a cycle id, never a text and no id of a thread. What set a think off is in the journal under the same cycle, except for a think that was cancelled while it ran, that ended after the journal stopped, or whose cause could not be written. Memories, orders and the sources that an agent reads itself are not named yet.
>
> Three findings are recorded on #2333 and not repaired here: a room with more than 1,000 messages shows old ones (older than this change), a note with a count beyond 64 bits would lose its receipt (no sender makes one), and some texts say that a failed write of the journal leaves no row, although another write can still keep it.
>
> AD-1457, slice S2 of three of #2325, which stays open. Refs #2325.

## 9. The comment for the owning issue (after the merge; fill the brackets from the runs)

> **Progress: slice S2 is merged** by pull request [number], merge commit [commit] (AD-1457). This issue stays open for one more slice.
>
> - **"Every think writes a receipt, off by default and byte-identical when off": met, with the edges named here.** Each start of a think passes one method, which writes the receipt, and a test lists the calls of it in the whole source. A think that fails or is cancelled has one too, and so has a think while the ship still starts. Four edges: a proactive think that could read none of its three sources has no row, as AD-1454 decided; a think that ends after the stop of the ship took the writer of receipts away, just before it stops the journal (a chat turn, a turn in a group chat, a peer's request, a check that was started by hand), has no receipt, and it can still have its cause, which does not depend on the writer; a write that fails is logged and not tried again, and one that takes longer than the 5 s that the stop waits for it may be kept or may fail; and a process that is killed loses what was not yet written. With the setting off there is no receipt, and prompts, replies and the parameters of intents are what they were. **The journal is not byte-identical when off:** it opens earlier, so the causes and the model calls of the thinks early in the start are now recorded as later ones are, and the recorded calls count for the hourly token limit of an agent where one is set. The scheduled check also stops earlier, before the journal.
> - **"A receipt names each source, its position and what was left out": met for the thread of a notice and the history of a chat.** The position is the time at which it was read. Where nobody counts what was left out (a chat in the shell, and what a browser did not send), the receipt says that it is not known. Recalled memories, orders, notices and the reads that single agents make themselves are S3.
> - **"The #2311 count can be computed from receipts alone": stays met.** The new rows have no channel, and the count does not take them.
> - **"Two views built from the same state carry the same fingerprint": not built.** S3 needs the newest item of each source for it, and for a thread and a history that is at hand where the cut is made. It will be a label that is computed when a receipt is read, and no proof.
> - **"Erasing an item leaves no content from it in any receipt": met for these receipts,** tested with the Captain's own erase of a thread after the think.
>
> [read from R1] of the [read from R2] new cases failed before the change, and each of [read from R4] mutants turned the named tests red.
>
> **Cost.** One write for each think, awaited before the reply goes back; no read and no model call. The time was not measured. A turn that is cancelled waits for that write, also when the stop of the ship cancels it. The stop waits up to 5 s for receipts that are being written; this limits that one wait and not the stop.
>
> **Corrected on the way:** the plan said that one call of the lifecycle passes the seam by. It runs inside a cycle that is bound already, so there is no such gap. The journal opened late in the start, so thinks before it (a medical alert, a peer's request, a stored task, the scheduled check of the crew) left no cause and no model calls; it now opens before the first agent is made. The scheduled check stopped after the journal; it now stops before it.
>
> **Recorded on #2333:** R1, a room with more than 1,000 messages shows old ones; R2, a note with a count beyond 64 bits would lose its receipt; R3, some texts say that a failed write of the journal leaves no row, although another write can still keep it.
>
> **What is left:** S3, the sources that an agent adds itself, the label for equal views, and a test that follows one cycle from its receipt to its post. It ends this issue.
>
> **For the Captain: one setting, not urgent, and the same as before.** `proactive_cognitive.perception_receipts_enabled: true` in `config/system.yaml`, then a restart. The setting changes no prompt and no reply. One thing changes with the update itself, with the setting on or off: model calls that crew members make early in the start of the ship are now recorded as later ones are, and the recorded ones count. If you have set an hourly token limit for each agent (`llm_rate.per_agent_hourly_token_cap`; it is 0, which is off, in `config/system.yaml`), a crew member that reaches it with those calls skips proactive thinks until enough of them are more than an hour old. Before, those calls were not counted. To see the receipts, send a crew member a message, or post in the Ward Room, and open `GET /api/journal/perception-receipts`: the newest rows have the source `thread`, `history` or `request`, and say how much of it was shown and left out. If the setting is on already, they come after the restart without more.

The orchestrator then writes the remaining slice (S3) at the top of #2325.

## 9a. The section for #2333 (the orchestrator appends the block below to its body)

**Why these are recorded and not repaired here.** R1 is older than this slice, and a repair changes what the members of a room are shown, which this slice must not do. R2 needs a note that no sender makes. R3 is about words: the way in which the journal writes is older than this slice, and S3 extends the same receipts. Searches of the issues in all states on 2027-01-01 (`gh issue list --search`): `list_messages oldest` and `_view_note` found none; `group chat history old messages 1000` found #1754 alone, by its title a list of findings of another wave, which was not opened. For R3, `"leaves no receipt"` and `record_ward_room_reads` found none; `"pending transaction" journal` found #1935 alone, by its title another subject, which was not opened; `"another writer" commit row journal` found #2325, whose comment on review round 5 is the source of R3, and #1523, #1595, #1754 and #1820, where each place with "another writer" is about something else. No item in the body or the comments of #2333 is about these texts.

```markdown
## From AD-1457 (#2325, receipts of the other thinks)

- [ ] **R1, P3, ordinary reach in a long-lived room, by reading only: past 1,000 messages a group chat shows its members old messages and not the newest.** `_fan_one_round` in `src/probos/routers/thread_fanout.py` reads `store.list_messages(thread_id, limit=_FANOUT_PRIOR_LIMIT, before=before)` and shows the last 20 of the list. `list_messages` in `src/probos/threads/__init__.py` (search `newest: bool`) gives the OLDEST rows up to the limit unless `newest=True` is asked for. So in a room with more than 1,000 stored messages each member is shown messages 981 to 1,000, and the facilitator and the check for convergence read the same window. Reach: a room with more than 1,000 messages; whether the vessel has one was not looked at. With receipts on, such a turn has `at_limit` 1, and then what was not counted is newer, not older. Smallest repair: `newest=True` in the two reads, after checking that the list still comes oldest first. Case: a room with one message more than the limit; the newest one before the question is in the history that a member gets.
- [ ] **R2, P2, reached only by an injected note, by reading only: a count beyond a signed 64-bit number loses the receipt of that think.** `ViewNote.from_params` in `src/probos/cognitive/view_note.py` (search `min(shown, left_out) < 0`) takes any whole number that is not negative. `_turn_values` in `src/probos/cognitive/perception_receipts.py` (search `"items": shown + behind,`) hands it to the INSERT, and SQLite refuses it, so the write fails: one warning, no row, and the reply unchanged. Reach: a caller that builds an intent itself; the router, the chat route and the group chat count lists that they hold. Smallest repair: take no note whose two counts add up to more than 2**63 - 1; the receipt then says that it is not known. Case: such a note gives a row with `at_limit` null.
- [ ] **R3, P3, ordinary reach for a cause at the stop of the ship, by reading only: some texts say that a failed write of the journal leaves no row, but another writer's commit can keep it.** The writers of `src/probos/cognitive/journal.py` do an INSERT and then a commit on one shared connection, and none of them rolls back. So a row whose own commit failed can be stored by a later commit of another writer. Places, three texts: the docstring of `src/probos/cognitive/perception_receipts.py` (search `A write that fails leaves no receipt`); the setting's description in `src/probos/config.py` (search `A write that fails is logged and leaves`) with its generated copy in `docs/development/config-reference.md`; and the docstring of the route in `src/probos/routers/journal.py` (search `write that fails leaves no receipt` for the receipt and `or when that write failed` for the cause). Two log lines that are older say it too: `was not written; the think goes on` in `perception_receipts.py` and `the Ward Room read counts were not recorded` in `journal.py`. So do the error text `the journal did not keep the row` and the docstring `returns how many were kept` in the first of these two modules. Two places more, both P3, leave a case out: the docstring of `_run_cycle_bound_lifecycle` in `src/probos/cognitive/cognitive_agent.py` (search `the cycle then leaves the receipt of what came`) names no failed write (reach: a fault, or a write that takes longer than the 5 s wait of the stop); and the docstring of the route in `src/probos/routers/journal.py` (search `There is none when the think was cancelled`) lists when there is no cause, without a cancellation that lands in the write of the cause (reach: such a cancellation). Reach of the others: for a cause, a think whose row is being written while the ship stops, when another write of the journal commits in between; for a receipt, a write that takes longer than the 5 s wait of the stop, or a fault. Smallest repair: "may leave none" or "was not confirmed", as AD-1458 words it, and the missing case named in the two places more, in S3 of #2325, which extends the same receipts. Case: none; the words are the repair.
```

## 10. Acceptance criteria

- [ ] **Issue line 1, whole:** each start of a think passes the seam (T-1: `test_every_start_of_a_think_passes_the_seam_that_writes_the_receipt`), which writes one row (T-1: `test_a_turn_writes_one_row_that_says_what_it_was_given`, `test_a_turn_without_an_answer_was_shown_nothing`, `test_a_cancelled_turn_keeps_its_receipt`), and nothing when off (T-1: `test_a_receipt_costs_a_turn_one_write_and_nothing_when_off`, `test_off_a_notice_is_what_it_was`).
- [ ] **Issue line 2, for a thread and a history** (T-1: `test_a_notice_says_what_it_shows_of_its_thread`, `test_the_chat_route_says_what_its_cut_left_out`, `test_the_group_chat_says_what_its_cut_left_out`).
- [ ] **Issue lines 3 and 5, for these receipts** (T-1: `test_a_notice_leaves_a_receipt_that_the_captain_reads_and_an_erase_has_nothing_to_take`).
- [ ] **Issue line 4 is not met by this slice,** and no text says otherwise.
- [ ] No prompt changes and no model call is added (T-1: `test_no_prompt_changes_with_the_note`, `test_the_note_costs_no_model_call_where_decisions_are_kept`).
- [ ] In the test, a think while the ship starts has its cause with receipts on and off, and its receipt with them on (T-1: `test_a_think_while_the_fleet_is_built_is_in_the_journal`; run R6).
- [ ] The stop waits for the receipts that are being written, and `drain` for no more than its 5 s; a think that ends after the writer went has no receipt and no log line of a failed write, and it can have its cause (section 2.5). No limit of the whole stop is asked for (T-1: `test_an_ordinary_stop_keeps_the_receipt_of_the_check_that_it_cancels`, `test_a_receipt_that_is_being_written_is_kept_by_the_stop`, `test_the_drain_waits_only_so_long_for_a_write_that_hangs`, `test_a_turn_that_outlives_the_writer_logs_no_failed_write`).
- [ ] A profile may turn receipts on with the loop off (T-1: `test_a_profile_may_keep_receipts_while_the_loop_is_off`).
- [ ] Each text on the start, the stop, a missing receipt, a cause or the setting when it is off agrees with the full statement in section 2.5.
- [ ] The runs R1 to R6 of section 4 gave the named results; the mutation table held.
- [ ] `git diff --cached --stat` over C1 shows 22 paths: this contract, fifteen under `src/`, three under `docs/`, three under `tests/`. `config/system.yaml` is not among them.
- [ ] The two generated documents hold what section 3 names and nothing else new, and the trace report is unchanged.
- [ ] The repository checks of section 7 and G6 pass.
- [ ] One full broad gate on the merged tree, then the pull request.
- [ ] #2325 stays open, with the comment of section 9, and #2333 has the block of section 9a.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Counts for the build script:** 51 SEARCH/REPLACE blocks: 49 edit blocks and 2 trackers (Q-GK1, Q-GK2). The edit blocks: 46 in `src/` (S-2 seven, S-3 six, S-4 ten, S-5 four, S-6 one, S-7 two, S-8 one, S-9 one, S-10 four, S-11 three, S-12 two, S-13 two, S-14 two, S-15 one), 1 in `docs/` (D-1), 2 in `tests/` (T-2, T-3). Two new files beside this contract (S-1, T-1), which the script's verdict does not count as edit blocks.

- **Paths:** 22 in C1, four in C2, 26 in all. C1 is this contract; `src/probos/cognitive/view_note.py`, `src/probos/cognitive/perception_receipts.py`, `src/probos/cognitive/cognitive_agent.py`, `src/probos/ward_room_router.py`, `src/probos/startup/finalize.py`, `src/probos/config.py`, `src/probos/routers/journal.py`, `src/probos/cognitive/journal.py`, `src/probos/routers/agents.py`, `src/probos/routers/thread_fanout.py`, `src/probos/runtime.py`, `src/probos/startup/shutdown.py`, `src/probos/startup/communication.py`, `src/probos/startup/results.py`, `src/probos/cognitive/storage_declarations.py`; `docs/development/config-profiles.yaml`, `docs/development/config-reference.md`, `docs/development/config-facade-baseline.yaml`; `tests/test_ad1457_turn_receipts.py`, `tests/test_ad1454_perception_receipts.py`, `tests/test_ad1393_s3c_shadow_atomic_write_and_run.py`.
- **Generated:** 2 in C1, each by its command of section 3 in this order: `docs/development/config-reference.md` (`PY scripts/gen_config_reference.py`), `docs/development/config-facade-baseline.yaml` (`PY scripts/check_config_facade.py --update-baseline`; digests only). The store baseline and `docs/development/store-trace-report.md` do not change. In C2 `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`, by `PY scripts/gen_ad_ledger.py`. Date placeholders: 2, one in each tracker block.
- **Tests:** T-1 23 functions, 52 cases (47 red, 5 green on the base); two existing test files change, by one block each; slow 0.
- **Mutants:** 51 (M1 to M51; each Old text is one line or a part of one, and no two are the same), control 1.
- **Focused groups:** 6 (G1 to G6), with 20, 18, 24, 49, 52 and 1 files.
- **Items for #2333:** 3 (R1, R2 and R3 of section 9a).

**Batching:** it goes on top of the stack of AD-1455 and AD-1456, which stands on the merged head of section 13. It can share a gate with S3, or have its own. With those two it shares the trackers, the ledger pair and `src/probos/cognitive/storage_declarations.py`, where S-15 changes one line of the journal's entry and its text was looked up in the stack. AD-1452 is in the base. BF-1203, in draft, edits `src/probos/cognitive/semantic_store.py` among its sources, and that is no path here.

## 11. What this does not change

What a notice, a chat or a group chat shows; the limits of 5, 10, 20 and 1,000; each prompt; who answers, and when; the proactive loop and its receipts, but for a proactive think that an hourly token limit, where one is set, now skips because the calls of the start count (section 2.5); the counter of #2311 and its report; the cause of a cycle; the schema of the journal; retention; the erase; tools; trust; the screens; `config/system.yaml`; when the scheduled check is due, when it starts, whom it asks and what it asks (only the moment of its stop moves); the phases of the start and what each does, but for the opening of the journal; which turns the stop of the ship waits for (it gains a wait of up to 5 s for writes of receipts, and has no limit as a whole, as before); the key of a kept decision.

## 12. License posture

No dependency, lock file, model or vendored code moves. `THIRD_PARTY_LICENSES` is unaffected.

## 13. Verified Against Codebase (2027-01-01, commit `405c993177e00a1b661fd4e42ca9805a815231ab`, tree `4fad2e0fd06218b7b0f421ac6499281cd92b3d41`)

Read with Read and Grep in `G:\tmp\gatehead-b`, the merged head, which has AD-1451 to AD-1454. Each SEARCH text of section 3 was looked up there, and each stands once. Against AD-1454's candidate, where round 1 was read, S-3.1 to S-3.4 stand 13 lines lower (AD-1451 added lines above them); the other 33 SEARCH texts of round 1 have the lines that they had. Rows marked s1 are text of AD-1454. The rows below the one on a second thread came with round 2. The rows marked r3 were read for round 3 in the stack, commit `c03d994a98356762b06441008c125ad13f2ea015`, or in the candidate of round 2 on it, tree `9adcd7088ffc17ce8c46b14e460a30599188d6d5`; of `runtime.py` before the Phase 7 both hold the same lines.

| Claim | Evidence (file: search string) |
|---|---|
| The lifecycle is called in two places, and the seam in two | Grep `_run_recreation_turn\|_run_cognitive_lifecycle\b\|_run_cycle_bound_lifecycle` in `src/probos`: calls in `src/probos/cognitive/cognitive_agent.py` at `:8046`, `:8085`, `:8592`, `:8774`, `:8799`, and none in another file |
| The seam's order: id, cause, journal, start, bind, lifecycle, cause written, `finally` | s1 `src/probos/cognitive/cognitive_agent.py`: `async def _run_cycle_bound_lifecycle(` to `unbind_cycle(token)` |
| The starts of a think | Grep `IntentMessage\(` in `src/probos`; the table of section 2.2 has the ones that reach a crew agent's lifecycle |
| One place starts a proactive think | Grep `intent\s*=\s*"proactive_think"`: `src/probos/proactive.py` `:1680` |
| The agents that call `perceive` of their own are no `CognitiveAgent` | Grep `self\.perceive\(` and `^class \w+\(` in `src/probos/agents`: each caller's class has the base `BaseAgent` or `HeartbeatAgent` |
| The cause carries the intent, its time and the trigger's ids; the time is 0.0 when it cannot be read | `src/probos/cognitive/cycle_cause.py`: `intent_created_at`; `tests/test_ad1393_s1a_cycle_causes.py`: `intent_created_at == 0.0` |
| The writer, its clock, its log text and its journal | s1 `src/probos/cognitive/perception_receipts.py`: `class PerceptionReceipts:`, `class ReceiptJournal(Protocol):` |
| A row's missing counts are 0, and its missing receipt columns take set values | s1 `src/probos/cognitive/ward_room_read_shadow.py`: `dict.fromkeys(_COUNTS, 0)`; s1 `src/probos/cognitive/journal.py`: `rows = [{**_RECEIPT_DEFAULTS, **row} for row in rows]` |
| The report of #2311 takes rows with a channel only | s1 `src/probos/cognitive/journal.py`: `WHERE at >= ? AND at < ? AND channel_id != ''` |
| The route splits by `read_at` | s1 `src/probos/routers/journal.py`: `[row for row in found if row["read_at"] is not None]` |
| A notice shows the opening and the last 5 replies, and counts the rest from the stored total | `src/probos/ward_room_router.py`: `recent_posts = replies[-_CONTEXT_REPLIES:]`, `stored = thread_detail.get("total_post_count")` |
| The thread is read in one of two places | the same file: `thread_detail = await self._ward_room.get_thread(thread_id)`, after `# --- Get channel info ---` in both |
| A notice can wait 120 s | the same file: `self._captain_delivery_done.wait(), timeout=120.0` |
| The chat's cut | `src/probos/routers/agents.py`: `"session_history": req.history[-10:] if req.history else [],`; `src/probos/api_models.py`: `history: list[dict[str, str]] = []` |
| A held turn carries the same params | `src/probos/routers/agents.py`: `runtime, agent_id=agent_id, thread=thread, params=_params` |
| The room's cut and its two reads | `src/probos/routers/thread_fanout.py`: `recent = prior[-_FANOUT_HISTORY_LIMIT:]`, `limit=1000, before=before` twice |
| An intent crosses the queue as JSON with its params whole | `src/probos/mesh/intent.py`: `def _serialize_intent(`, `def _deserialize_intent(` |
| The federation bridge drops names that it does not know | `src/probos/federation/bridge.py`: `_DIRECTED_PARAM_KEYS` |
| The shared wait that outlasts a cancellation | `src/probos/execution/workspace_results.py`: `async def await_result_task(` |
| The startup makes the counter before the loop's step, and the router after it | s1 `src/probos/startup/finalize.py`: `_ward_room_reads = _wire_ward_room_read_shadow(`, `if config.proactive_cognitive.enabled and runtime.ward_room:`, `read_shadow=_ward_room_reads,` |
| A service is put on the runtime in the same way | the same file: `runtime.crew_attention_shadow = shadow` |
| The stand-ins of T-1 | `tests/test_ad1393_s1a_cycle_causes.py`: `def _agent(`, `def _wr(`; `tests/test_bf1020_s4_notification_replies.py`: `async def _crew(`, `async def _notice_to_tucker(`; `tests/test_ad914_group_chat_fanout.py`: `def _build_env(`; `tests/test_api_profile.py`: `def mock_runtime(`; `tests/test_temporal_context.py`: `class TestTemporalInjectionPoints:`; s1 `tests/test_ad1454_perception_receipts.py`: `async def _receipts(`, `async def _committed(` |
| A second thread of the same crew is notified too: the router's cooldown starts only when a reply is posted | `src/probos/ward_room_router.py`: `self._cooldowns[agent_id] = time.time()`, in `update_cooldown` alone |
| The scheduler starts before the journal is there, and the startup's last phase comes after both | `src/probos/runtime.py`: `await self._drift_scheduler.start()` at `:3348`, `self.cognitive_journal = comm.cognitive_journal` at `:3601`, `finalize_startup` called at `:3912` |
| The stop takes the journal first and the scheduler later | `src/probos/startup/shutdown.py`: `await runtime.cognitive_journal.stop()` at `:2081`, `await drift_sched.stop()` at `:2166` |
| The stop of the scheduler cancels the check and waits for it; without a task it does nothing | `src/probos/cognitive/drift_detector.py`: `if self._task and not self._task.done():`, `await self._task` |
| The check asks each member straight through `handle_intent`, and its look comes again when there was nobody to ask | `src/probos/cognitive/qualification_tests.py`: `return await agent.handle_intent(intent)`; `src/probos/cognitive/drift_detector.py`: `async def _run_loop(` |
| The key of a kept decision and the general prompt both hold all parameters of the observation | `src/probos/cognitive/cognitive_agent.py`: `_CACHE_KEY_FIELDS`, `parts.append(f"Parameters: {own}")` |
| The lifecycle hands `perceive` the intent itself | the same file: Grep `await self\.perceive\(` |
| The rule of a profile, and the manifest it comes from | `src/probos/config_profiles.py`: `is on but requires`, `rules = read_manifest_rules(manifest_path)`; `docs/development/config-profiles.yaml`: `- path: proactive_cognitive.perception_receipts_enabled` |
| A notice can go out without the thread | `src/probos/ward_room_router.py`: the event's own `channel_id`, then `_route_to_agents` also when `get_thread` gave nothing |
| A stopped journal writes nothing and says 0 | `src/probos/cognitive/journal.py`: `async def record_perception_receipts(`, which goes through `record_ward_room_reads`: `if not self._db or not self._has_ward_room_reads or not rows:` |
| r3: the vitals monitor is made in Phase 2, waits one interval, and its alert goes to the Diagnostician alone | `src/probos/startup/agent_fleet.py`: `"medical_vitals", "vitals_monitor", target_size=1,`; `src/probos/substrate/heartbeat.py` `:57-66`; `src/probos/agents/medical/vitals_monitor.py` `:402-407`; Grep `medical_alert` in `src/probos`: `_handled_intents = {"medical_alert", "diagnose_system"}` in `src/probos/agents/medical/diagnostician.py`, a `CognitiveAgent` |
| r3: a stored task that is due is looked at once the store starts, and goes through the plan of a text | `src/probos/startup/communication.py`: the store is made with `data_dir / "scheduled_tasks.db"` and started before `# --- Cognitive Journal (AD-431) ---`; `src/probos/persistent_tasks.py`: `async def _tick_loop(`; `src/probos/runtime.py`: `async def process_natural_language(` |
| r3: the scout's task waits 60 s and needs a channel | `src/probos/startup/dreaming.py` `:320-333`; `src/probos/cognitive/scout.py`: `class ScoutAgent(CognitiveAgent)` |
| r3: an agent is subscribed while its pool is made, and a peer's request calls its handler | `src/probos/agent_onboarding.py`: `agent.handle_intent,`; `src/probos/mesh/intent.py` `:482-501` and `:577-601` |
| r3: a send outside the queue awaits the handler itself, and nothing registers it | `src/probos/mesh/intent.py`: `await asyncio.wait_for(handler(intent), timeout=intent.ttl_seconds)`; `src/probos/routers/agents.py` and `src/probos/routers/thread_fanout.py`: `intent_bus.send(` |
| r3: the bus's own wait covers the tasks that it registers, and comes after the journal's stop | `src/probos/startup/shutdown.py`: `drain_pending_tasks(timeout_seconds=5.0)` |
| r3: the proactive loop is stopped before the journal | `src/probos/startup/shutdown.py` `:1816`, `:2078` |
| r3: a start that fails runs the whole stop | `src/probos/runtime.py`: `@rollback_on_failed_start`; `src/probos/startup/rollback.py` |
| r3: a component is put on the runtime and then started, before any agent | `src/probos/runtime.py`: `self.agent_stops = AgentStopService(`, `await self.agent_stops.start()` |
| r3: the labels of the stop's guards are pinned as a whole | `tests/test_issue1419_failed_start_rollback.py` `:1438`, `:1445` |
| r4, read in the candidate of round 3: the cause is written before the look for the writer, through the journal that the cycle took at its begin | `src/probos/cognitive/cognitive_agent.py`: `await record_cycle_cause(` twice, then `receipts = perception_receipts_of(`; `journal = getattr(getattr(self, "_runtime", None), "cognitive_journal", None)` before the bind |
| r4: the writer goes, then the wait, then the journal | `src/probos/startup/shutdown.py`: `runtime.perception_receipts = None`, `await receipts.drain()`, `await runtime.cognitive_journal.stop()` |
| r4: neither the stop of the check nor that of the journal has a limit | `src/probos/cognitive/drift_detector.py`: `await self._task`; `src/probos/cognitive/journal.py`: `async def stop(`, which awaits the connection's own end |
| r4: the hourly token limit sums the journal's rows of the last hour, and a member at it is passed over | `src/probos/proactive.py`: `async def _is_over_token_budget(`, `tokens_used = await journal.get_token_usage_since(agent_id, since)`, `proactive think skipped (token budget exhausted)` |
| r4: that limit is 0 by default and in the repository's settings | `src/probos/config_models/knowledge.py`: `per_agent_hourly_token_cap: int = 0`; `config/system.yaml`: `per_agent_hourly_token_cap: 0` |
| r4, in the stack without this slice: the journal is on the runtime before the part that writes chain traces is made | `src/probos/runtime.py` `:3601`, and `finalize_startup` at `:3912`; `src/probos/startup/finalize.py`: `executor = SubTaskExecutor(`, `_agent.set_sub_task_executor(executor)` |
| The names that hold a letter group this contract avoids | `tests/fixtures/runtime_lifecycle.py`, imported by T-1 as `tests.fixtures.runtime_lifecycle`; `test_bf296_intent_bus_close`, an existing file in G4 |

## 14. Absence Verified (2027-01-01)

```
CLAIM: no other call starts the lifecycle of a crew agent
RUN:   Grep, src/probos, pattern: _run_recreation_turn|_run_cognitive_lifecycle\b|_run_cycle_bound_lifecycle|
       self\.perceive\(|self\.decide\(
FOUND: the five calls of section 13 and the two inside the lifecycle; the tool agents under agents/, no CognitiveAgent;
       the spine's organs, the admission service and the attention faculty, which have methods of these names
HOLDS: yes; T-1's census repeats it for the three names of the lifecycle

CLAIM: the new names are free
RUN:   Grep, *.py of the branch tree, pattern: _view_note|VIEW_NOTE|ViewNote|_note_views|history_note|
       perception_receipts_of|record_turn|_FANOUT_PRIOR_LIMIT|_turn_values
FOUND: two test names in BF-1012's file that contain history_note
HOLDS: yes
RUN:   Grep, s1, ward_room_router.py and thread_fanout.py, pattern: \b_?view\b
FOUND: one log text, "group-view cleanup" and "view=%s"
HOLDS: yes, `view` and `_view` are free there; `_receipts` is no other name in finalize.py

CLAIM: no crew tool reads the table
RUN:   Grep, src/probos/tools, case ignored, pattern: ward_room_reads|perception|journal (AD-1454's own search)
FOUND: the PRAGMA journal_mode and one comment
HOLDS: yes, for a tool of the ship

CLAIM: no existing test compares all params of a notice or a chat made by the changed code with receipts on
RUN:   Grep, tests (router, ward_room, fanout, chat, dm, profile, intent), pattern: params ==|\.params\b.* == \{
FOUND: AD-1374 S3 (a probe's intent), AD-1192 and AD-730.4 (params that the test builds), test_intent.py (a copy)
HOLDS: yes, for these files; with receipts off nothing is added

CLAIM: no test reads the seam's statements from its source
RUN:   Grep, tests, pattern: finalbody|_run_cycle_bound_lifecycle
FOUND: other functions for the first; four direct calls for the second, in three files (AD-1360 S1, AD-1360 S2a twice,
       AD-1393 S1b), and none reads its source
HOLDS: yes

CLAIM: the names of round 2 are free
RUN:   Grep, src/probos of the merged head, pattern: without_note|publish_perception_receipts|runtime\.perception_receipts
FOUND: none
HOLDS: yes, in src; two test files have without_note inside the name of a test

CLAIM: no agent is made before the fleet, so none before the journal
RUN:   Grep, src/probos of the r4 candidate, pattern: create_pool\(|create_pool_fn\(|_spawn_red_team\(|
       spawn_red_team_fn\(|spawner\.spawn|registry\.register\(
FOUND: startup/agent_fleet.py (Phase 2); startup/cognitive_services.py, which start calls after it; startup/finalize.py
       (:207, :3064, :5673); cognitive/self_mod.py and self_mod_manager.py, for self-made agents; substrate/pool.py,
       substrate/spawner.py, and the definitions in runtime.py. The other hits register tools and other things that are
       no agents
HOLDS: yes, for agents made by these names. Between S-11.2's lines and create_agent_fleet stand NATS, the onboarding and
       identity services and the shadow admission, and none of them makes an agent

CLAIM: nothing but runtime.py takes the journal from the communication phase
RUN:   Grep, src/probos of the stack, pattern: comm\.cognitive_journal|cognitive_journal=
FOUND: runtime.py:3601, and communication.py:1091, which puts it in; a comment in backup_inventory.py
RUN:   Grep, tests of the stack, pattern: init_communication\b|cognitive-journal|CommunicationResult\(
FOUND: eleven files, listed in section 7 (6); none takes a journal from the result, and T-3's reads the source
HOLDS: yes

CLAIM: no test pins the log lines that S-5.4 and S-11.2 touch
RUN:   Grep, tests, patterns: leaves a perception receipt ; cognitive-journal started
FOUND: none
HOLDS: yes

CLAIM: the names of round 3 are free where they are used
RUN:   Grep, startup/shutdown.py of the stack, pattern: \breceipts\b ; Read, perception_receipts.py of the r2 candidate, whole
FOUND: none; no _writes, drain or DRAIN_SECONDS
HOLDS: yes

CLAIM: no generated document has the dependency that D-1 takes out
RUN:   Grep, scripts, pattern: config-profiles|config_profiles
FOUND: check_config_profiles.py reads the manifest; gen_config_reference.py names it in a comment; check_config_facade.py
       reads the script's source and not the manifest; run_test_gate.py runs the check; two lists of paths
HOLDS: yes

CLAIM: the hourly token limit is the one place where the ship itself acts on the journal's model calls or causes
RUN:   Grep, src/probos of the r4 candidate, pattern: FROM (chain_traces|journal|cycle_causes|cycle_posts|
       causal_templates|optimization_\w+|ward_room_reads)\b|JOIN (cycle_causes|journal)\b
FOUND: SELECTs in cognitive/journal.py and in cognitive/journal_token_report.py (the check of probos doctor)
RUN:   Grep, the r4 candidate, for a call of each method of the journal that holds such a SELECT
FOUND: get_token_usage_since: proactive.py:1190, the limit
       get_conversation_counts: routers/journal.py:276 alone (:278 is the Ward Room's own method of that name)
       get_multi_turn_activity_counts: routers/journal.py:251 alone
       get_stats, get_token_usage, get_decision_points, get_crew_attention_counts, get_ward_room_read_totals,
       get_perception_rows: routers/journal.py; get_reasoning_chain: routers/agents.py:4115, and recent_for_agent in the
       journal, whose name other parts call on the episodic memory and none on the journal
       get_crew_attention_shadow_rows, get_crew_attention_cycle_rows: routers/journal.py:230, which picks one of the two
       and awaits it at :231 (the replay of the attention policy, a route that changes nothing)
       get_pending_optimization_proposals: chain_optimizer.py:310, which looks for an equal proposal; it reads no model
       call and no cause. get_optimization_proposal, get_recent_optimization_decisions: no caller in src
       get_recent_chain_traces, get_recent_causal_templates: the next claim
       get_token_usage_by: routers/journal.py:60, and cognitive/eps/capacity.py, whose summary only EPSCoordinator.report
       asks for; the one user of that coordinator, cognitive/pre_flight.py, calls check_budgets, which returns []
RUN:   Grep, scripts, pattern: the names above and cognitive_journal\.db
FOUND: none
HOLDS: yes, for src and scripts; the prune also counts and deletes rows, by age and number, as before

CLAIM: the early journal gains no chain trace and no causal template, which other parts read by themselves
RUN:   Grep, src/probos, pattern: get_recent_chain_traces|get_recent_causal_templates
FOUND: diagnostic_context.py:257, clinical_telemetry.py:196 (the summary of a clinical member's proactive think),
       chain_optimizer.py:264, optimization_counselor.py:194, causal_reasoning.py:401, and two routes
RUN:   Grep, src/probos, pattern: record_chain_trace|ChainExecutionTrace\(|SubTaskExecutor\(|set_sub_task_executor|
       causal_reasoner =|record_causal_template
FOUND: the one writer of traces is sub_task.py:778, in SubTaskExecutor, which finalize.py makes and hands out; the one
       writer of templates is counselor.py, and only when the runtime has the reasoner, which finalize.py sets
HOLDS: yes. finalize_startup is the last phase; the journal was on the runtime before it without this slice too

CLAIM: the journal's writers share one connection and none rolls back
RUN:   Grep, src/probos/cognitive/journal.py of the r5 candidate, case ignored, pattern:
       rollback|savepoint|isolation_level|\.connect\(|_db\.commit\(
FOUND: one connect (:329); commits at :347, :401, :444, :463, :617, :673, :719, :756, :777, :805, :829, :966, :1059,
       :1128; the one other hit is a docstring (:788) that says its method issues no ROLLBACK and no SAVEPOINT
HOLDS: yes. The same docstring (:790-793) says that a later commit by another writer may publish the rows of a failed
       commit, and that SQLite may itself roll back the whole transaction after some errors, so "can be kept" and not "is"

CLAIM: the texts that speak of a cause, a model call or a receipt were looked up by class for a row that is said to be
       there where section 2.5 says that there may be none (round 7)
RUN:   Grep, this contract after the changes of round 7 and before this entry, four patterns:
       (1) \b(its|the|no|a|both|their|of) causes?\b
       (2) has both|have both|always|guarantee|not lost|in it now|will be there|keeps?|is kept|has one too|
           has a receipt|a receipt too|leaves (a|one)|writes (its|a|one|that)|one row
       (3) model calls|journal rows|its rows|the rows of the start|calls of the start
       (4) is there|are there|finds both|gains?|hold the rows|is recorded|stored|still writes|can have|may leave
FOUND: changed in round 7: 2.5 (the point on the setting off, the token limit, what stays outside, the full statement),
       2.6 (two places), T-1 (one docstring), Q-GK1 (two), Q-GK2 (four), 5, 8, 9 (two), 10 (two), 15 (the start)
       left, they name the act of writing: 2.5 (the table of start and stop, the stop), 2.7 (the start), S-2 (the
       docstring of record_turn), S-12, the decision of Q-GK2, the heading of Q-GK1, 7 (b), 8 (the first paragraph),
       10 (issue line 1), 15 (a turn inside another)
       left, the conditions stand in the same paragraph or it names 2.5: 2.5 (the full statement), 2.7 (the token limit),
       S-2.1, S-6.1, S-7.2, D-1, Q-GK1 (the limits), Q-GK2 (a think with nothing before it), 9 (the first line), 11,
       15 (the token limit in the start, the stop, a cause that is being written)
       left, recorded in R3: S-3 (the docstring of the seam)
       left, they say what a test asserts: docstrings of T-1, 5 (the think while the fleet is built)
       left, they speak of the journal and the writer, of the base or of a rejected design: S-11.2, 2.9, Q-GK2
       (rejected), 9 (corrected on the way)
       left, they say of no row that it is there: the other hits (the header, 1, 2.1 to 2.4, 4, 9a, 13, 14, and code)
RUN:   Grep, tests/test_ad1457_turn_receipts.py of the r6 candidate, pattern: cause|receipt|kept|keeps
FOUND: one text of this class, in the docstring at :401-403, changed in round 7; the others name the act, or say what
       the test asserts (:273-275, :328, :366, :449-450)
HOLDS: each hit was read. This is no proof that no such text is left

CLAIM: the number is free
RUN:   scripts/ad_ceiling.py
FOUND: CEILING AD-1456 (the draft's file name), NEXT AD-1457
HOLDS: yes
```

**Not verified:** I ran nothing, so each result above is a reading. By its own text `check_architecture_principles.py` ranks no import into or out of `routers`, `execution` or the router's module, so no row of its baseline should move; it was not run. How long a commit of the journal takes on the vessel was not measured, and no live data was read. That the scheduled check finds a member to ask as soon as it starts, and how long the two real starts of T-1 take, are readings too, and so is how long the start of the vessel is, which decided nothing here: the journal now opens before the first agent, however long the rest takes. The searches of this section that name no tree were run on the trees of round 1 and not again, except those for SEARCH texts, for the calls of section 2.2 (all but `routers/chat.py:267`) and for the groups.

**If the build fails,** the first search: `grep -n "_wire_perception_receipts\|set_perception_receipts\|_ward_room_reads" src/probos/startup/finalize.py` in the base that was found. The merged head shows five lines. If a real start of T-1 or T-3 fails, the first search is `grep -n "self.cognitive_journal = \|publish_perception_receipts(\|await create_agent_fleet(" src/probos/runtime.py` in C1: below the attribute of the constructor it must show the journal, the writer and the fleet, in this order, and nothing after them.

**Existing names that hold one of the letter groups this contract avoids:** `tests.fixtures.runtime_lifecycle`, and its path; `test_bf296_intent_bus_close`, in G4.

## 15. Prior Art and Blind Spots

**Inside.** AD-1454 (the writer, the columns and the route), AD-1393 (the cycle's cause, which makes a second copy of the trigger needless), AD-1360 (the cycle's id and the seam), BF-1020 S4 (the line that tells a reader how many replies were left out; the note carries the same count), BF-1180 (the shared wait), AD-1230 (held turns, which is why a note can be out of date). `docs/research/reference-projects.md`: considered, deferred; this slice is plumbing between parts of the ship.

**Outside.** No new search: AD-1454's two (the OpenTelemetry conventions, which mark message text as opt-in, and Provena, which hashes each addition to a context) cover this slice, and its decisions hold here: no text, and no hash.

**Blind spots, and what was decided:**

- **A receipt of a notice says what the router handed over.** The chain may cut it again when a prompt is over its limit. S3 should look, as AD-1454 says.
- **A notice can be old when it is read.** `read_up_to` and `read_at` are both there, so the time between can be seen. Nothing acts on it.
- **A turn that outlives its time to live.** Where the bus awaits the agent itself, it cancels the turn. If the runtime still has the writer when the cycle ends, section 2.5 says when there is a receipt. Its outcome is `failed` when the cancellation came before an answer, and `thought` when the answer was there and the cancellation landed in the write of the cause or of the receipt. The sender is told that no answer came in both cases. A peer's request over NATS is not cancelled here: the sender's wait ends, and the turn goes on to its own end.
- **A long turn that becomes a task** (AD-1165) ends its cycle when it is handed over; the receipt is written then, and the work that goes on has no second one.
- **A turn that runs inside another** binds a cycle of its own and leaves a receipt of its own.
- **The ship's start.** The journal is open before the first agent is made, so the cause of a think of the start is recorded as a later one's is, and its receipt with receipts on; section 2.5 says when each is there. Its model calls count for the hourly token limit of an agent, where one is set. If the journal cannot open, the start fails, as it did before, only earlier.
- **The ship's stop.** A turn that ends after the writer was taken away has no receipt and no warning of a failed write; whether it has its cause is said in section 2.5 and in the next point. That is an ordinary event: a chat turn, a turn in a group chat or a peer's request run in no queue, and the stop waits for none of them; a check that was started by hand is the same. A receipt that is being written at that moment is waited for, up to 5 s. One that takes longer may still be kept, or may fail when the journal stops; that is logged (the first at WARNING), and the turn ends as it would. The 5 s limit that wait and not the stop (section 2.6).
- **A cause that is being written when the journal stops.** The stop does not wait for the turn. The stop of the journal does wait for the SQL that was queued before it, so a cause whose commit is queued by then can still be kept. A commit that the turn asks for after that fails, with a line at DEBUG, and the cause can be lost, as before this change. Such a turn has no receipt either, because the writer went first.
- **`request` for a notice without a note** hides that a thread was there. It happens for the two parts of section 2.2 that make a notice themselves, and for a thread that was erased before its event was handled. The cycle's cause has the thread's id where they give one.
- **The setting's name** says `proactive_cognitive`, and its effect is wider now. Its text says so; a move was rejected in section 2.5.
- **Volume.** Each answer is now a row, under the table's own cap and age. Reactions were most of the calls when they were last counted (#1972), so most rows will be theirs.
